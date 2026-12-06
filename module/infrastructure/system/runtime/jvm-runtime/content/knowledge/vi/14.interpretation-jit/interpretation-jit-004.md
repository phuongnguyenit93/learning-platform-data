# Tiered compilation và quá trình đi tới trạng thái chạy ổn định

Một phương thức Java không nhất thiết được biên dịch thành mã máy tối ưu ngay khi ứng dụng khởi động. Trên HotSpot, mã thường bắt đầu được thực thi bằng interpreter. Trong khi chạy, JVM thu thập thông tin về tần suất gọi, vòng lặp, kiểu đối tượng và các nhánh thường gặp. Khi một phương thức hoặc vòng lặp đủ nóng, JVM có thể biên dịch nó bằng JIT compiler. Với **tiered compilation**, quá trình này đi qua nhiều mức biên dịch để cân bằng thời gian khởi động, chi phí profiling và hiệu năng lâu dài.

Vì vậy, một ứng dụng Java thường trải qua giai đoạn warmup trước khi hành vi hiệu năng tiến gần trạng thái ổn định. Trong thời gian này, lớp vẫn có thể được nạp, mã được biên dịch, profile được cập nhật, mã máy được thay thế và một số phương thức có thể bị deoptimize rồi biên dịch lại. Hiểu chu trình đó giúp thiết kế benchmark đúng, giải thích vì sao độ trễ ban đầu khác với độ trễ sau warmup và chẩn đoán trường hợp JIT chưa tối ưu được mã như kỳ vọng.

## Mục tiêu

Sau bài học, bạn có thể:

- Mô tả đường đi từ interpreter đến mã máy được JIT biên dịch.
- Giải thích vai trò của các mức tier trong HotSpot và sự khác nhau giữa C1 với C2.
- Nhận biết profiling, ngưỡng biên dịch và các yếu tố làm phương thức trở nên hot.
- Giải thích On-Stack Replacement (OSR), speculative optimization và deoptimization.
- Phân biệt warmup với trạng thái chạy ổn định và hiểu vì sao không có một thời gian warmup cố định cho mọi ứng dụng.
- Dùng log biên dịch, JFR và công cụ chẩn đoán HotSpot để quan sát hoạt động JIT.
- Thiết kế benchmark Java có warmup và measurement đáng tin cậy.

## 1. Từ bytecode đến mã máy

Trình biên dịch Java thường chuyển mã nguồn thành bytecode trong class file. Khi ứng dụng chạy, JVM nạp và liên kết lớp, sau đó thực thi bytecode. Trên HotSpot, interpreter có thể bắt đầu thực hiện phương thức ngay mà không cần chờ toàn bộ phương thức được biên dịch thành mã máy.

Khi chương trình chạy, JVM quan sát hành vi thực tế. Nếu một phương thức được gọi thường xuyên hoặc một vòng lặp chạy nhiều lần, JVM có thể quyết định biên dịch phần mã đó. Mã máy được tạo có thể thực thi nhanh hơn interpreter vì JVM có thêm thông tin về kiểu và đường đi thường gặp.

Luồng khái quát:

~~~text
Java source
    |
    v
javac -> class file / bytecode
    |
    v
Class loading and linking
    |
    v
Interpreter executes bytecode
    |
    +--> collect runtime profiles
    |
    v
Hot method / hot loop
    |
    v
JIT compilation (C1 / C2)
    |
    v
Compiled machine code in code cache
    |
    v
Faster execution, with possible deoptimization/recompilation
~~~

Không phải mọi phương thức đều được biên dịch. Một phương thức hiếm khi được gọi có thể tiếp tục chạy bằng interpreter vì chi phí biên dịch và lưu mã máy không đáng với số lần sử dụng.

JIT là quá trình biên dịch động trong lúc chương trình đang chạy. Nó khác với javac: javac tạo bytecode độc lập với kiến trúc CPU, còn JIT tạo mã máy phù hợp với runtime và kiến trúc đang thực thi.

## 2. Vì sao HotSpot dùng tiered compilation?

HotSpot thường dùng hai compiler chính:

- **C1 (Client Compiler):** biên dịch tương đối nhanh, tạo mã máy tốt hơn interpreter với chi phí biên dịch thấp. C1 cũng có thể chèn instrumentation để thu thập profile.
- **C2 (Server Compiler):** dành nhiều công sức hơn cho tối ưu hóa, sử dụng profile runtime để tạo mã máy có hiệu năng cao cho các đoạn code nóng.

Nếu chỉ chờ C2 biên dịch, ứng dụng có thể mất nhiều thời gian trước khi đạt hiệu năng tốt. Nếu chỉ dùng C1, chi phí biên dịch thấp hơn nhưng có thể bỏ lỡ một số tối ưu sâu mà C2 thực hiện được.

Tiered compilation kết hợp các mức biên dịch: mã bắt đầu ở interpreter, sau đó có thể được biên dịch nhanh bằng C1 và tiếp tục được biên dịch ở mức tối ưu hơn khi JVM có đủ profile. Nhờ đó, JVM vừa có thể cải thiện hiệu năng sớm, vừa dành chi phí tối ưu hóa cao cho những phương thức thực sự quan trọng.

Đây là cơ chế của HotSpot. JVM khác có thể dùng compiler, tier hoặc chính sách profiling khác; không nên coi các mức tier dưới đây là quy định của đặc tả Java.

## 3. Các mức tier phổ biến của HotSpot

Trong mô hình tiered compilation truyền thống của HotSpot, có thể gặp các mức sau:

| Tier | Cách thực thi/biên dịch | Đặc điểm |
|---:|---|---|
| 0 | Interpreter | Thực thi bytecode và thu thập một số bộ đếm runtime |
| 1 | C1, simple | Biên dịch nhanh, ít hoặc không thu thập profile chi tiết |
| 2 | C1, limited profiling | Biên dịch C1 với mức profiling hạn chế |
| 3 | C1, full profiling | Biên dịch C1 với instrumentation/profile phong phú hơn |
| 4 | C2 | Biên dịch tối ưu dựa trên profile và các giả định runtime |

Các mức 1, 2 và 3 đều là mã máy do C1 tạo, nhưng khác nhau về lượng thông tin profiling và mục tiêu sử dụng. Tier 4 thường là mã máy do C2 tạo. Một phương thức không bắt buộc phải đi qua mọi mức theo một trình tự cố định; quyết định phụ thuộc chính sách biên dịch, trạng thái profile, hàng đợi compiler và cờ JVM.

### 3.1. Tier 0: interpreter

Interpreter đọc và thực thi bytecode. Đây là cách bắt đầu nhanh vì JVM không phải đợi compiler tạo mã máy trước khi phương thức chạy.

Trong quá trình thực thi, JVM có thể cập nhật bộ đếm invocation và backedge. Những dữ liệu này giúp nhận diện phương thức được gọi nhiều lần hoặc vòng lặp chạy thường xuyên.

### 3.2. Tier 1: C1 biên dịch nhanh

Tier 1 tạo mã máy bằng C1 với mục tiêu giảm chi phí biên dịch. Mức này có thể hữu ích cho phương thức cần thoát khỏi interpreter sớm nhưng chưa cần profile chi tiết để tối ưu sâu.

### 3.3. Tier 2 và tier 3: C1 có profiling

Ở các mức này, C1 có thể chèn instrumentation để thu thập dữ liệu về kiểu receiver tại call site, nhánh thường được chọn và hành vi vòng lặp. Tier 3 thường cung cấp profile đầy đủ hơn tier 2.

Profile giúp compiler cấp cao hơn biết đường đi nào phổ biến và kiểu nào thường xuất hiện. Dữ liệu này không phải cam kết rằng hành vi tương lai sẽ giống hệt quá khứ; JIT vẫn phải xử lý trường hợp giả định bị phá vỡ.

### 3.4. Tier 4: C2 tối ưu

Khi phương thức đủ nóng và profile phù hợp, C2 có thể biên dịch nó ở tier 4. C2 có thể áp dụng các tối ưu hóa như inlining, constant folding, dead-code elimination, escape analysis, loại bỏ kiểm tra dư thừa và tối ưu vòng lặp.

Mã C2 có thể nhanh hơn đáng kể với workload phù hợp, nhưng chi phí biên dịch và bộ nhớ code cache cao hơn. Không phải mọi phương thức đều có lợi khi được biên dịch lên tier 4.

## 4. Khi nào một phương thức được coi là hot?

HotSpot không chỉ nhìn vào một bộ đếm duy nhất. Chính sách biên dịch có thể sử dụng:

- **Invocation counter:** số lần phương thức được gọi.
- **Backedge counter:** số lần luồng điều khiển quay ngược trong bytecode, thường gắn với vòng lặp.
- **Profiling data:** kiểu receiver, nhánh, call site và hành vi thực thi đã quan sát.
- **Trạng thái biên dịch:** phương thức đang ở tier nào, có đang nằm trong hàng đợi compiler hay đã có mã máy.

Khi bộ đếm hoặc điều kiện chính sách đạt ngưỡng, JVM có thể đưa phương thức vào hàng đợi biên dịch. Compiler thread xử lý công việc đó bất đồng bộ trong lúc các luồng ứng dụng tiếp tục chạy bằng interpreter hoặc phiên bản mã máy đã có.

### 4.1. Ngưỡng biên dịch không phải một hằng số áp dụng cho mọi phương thức

Các ngưỡng phụ thuộc tier, profile, loại phương thức, mức tải compiler và chính sách thích nghi của JVM. Những cờ như CompileThreshold có thể xuất hiện trong HotSpot, nhưng không nên xem một giá trị đơn lẻ là số lần gọi chính xác mà mọi phương thức phải đạt trước khi biên dịch.

Với tiered compilation, ngưỡng và chính sách có thể điều chỉnh theo dữ liệu runtime. Một phương thức có thể được biên dịch ở tier thấp trước, sau đó được nâng cấp khi có thêm profile. Một phương thức khác có thể không bao giờ đạt điều kiện để biên dịch.

### 4.2. Phương thức và vòng lặp nóng là hai trường hợp khác nhau

Một phương thức có thể được gọi rất nhiều lần dù mỗi lần thực thi ngắn. Một phương thức khác có thể chỉ được gọi một lần nhưng chứa vòng lặp dài. Cả invocation count lẫn backedge count đều quan trọng.

Điều này dẫn đến một kỹ thuật riêng là On-Stack Replacement, giúp chuyển một vòng lặp đang chạy từ interpreter sang mã máy đã biên dịch mà không cần chờ lần gọi phương thức tiếp theo.

## 5. On-Stack Replacement (OSR)

**OSR** cho phép JVM thay thế phần thực thi đang diễn ra trong một stack frame bằng phiên bản mã đã biên dịch tại một điểm chuyển tiếp tương ứng. Cơ chế này đặc biệt hữu ích khi một phương thức có vòng lặp dài: nếu JVM chỉ biên dịch cho lần gọi kế tiếp, vòng lặp hiện tại có thể đã chạy rất lâu trước khi phương thức được gọi lại.

Ví dụ:

~~~java
public long calculate(long limit) {
    long total = 0;
    for (long i = 0; i < limit; i++) {
        total += (i * 31) % 17;
    }
    return total;
}
~~~

Nếu calculate được gọi một lần với limit rất lớn, backedge counter có thể khiến vòng lặp trở nên nóng. JVM có thể biên dịch một OSR entry point rồi chuyển luồng đang chạy vào mã máy tại vị trí vòng lặp tương ứng.

### 5.1. OSR khác biên dịch thông thường

| Biên dịch thông thường | OSR |
|---|---|
| Mã máy được dùng khi phương thức được gọi trong tương lai | Mã máy có thể tiếp quản một stack frame đang chạy |
| Đi vào từ entry point thông thường của phương thức | Đi vào tại một OSR entry point tương ứng với vị trí bytecode |
| Hữu ích cho phương thức được gọi lặp lại | Hữu ích cho vòng lặp dài trong một lần gọi |

OSR không có nghĩa JVM biên dịch lại toàn bộ chương trình. Nó tạo một phiên bản mã có điểm vào phù hợp và chuyển trạng thái thực thi của frame hiện tại sang phiên bản đó.

### 5.2. OSR cũng có thể xuất hiện ở nhiều tier

JVM có thể biên dịch OSR ở một tier và sau đó nâng cấp khi profile đầy đủ hơn. Vì vậy, khi đọc log compilation, cần phân biệt compilation thông thường với OSR compilation; cùng một phương thức có thể xuất hiện nhiều dòng ở các tier hoặc entry point khác nhau.

## 6. Profiling giúp JIT hiểu hành vi chương trình

Mã nguồn chỉ cho biết các khả năng mà chương trình có thể thực hiện. Profile runtime cho biết những khả năng nào thực sự xảy ra thường xuyên trong workload đang chạy.

Một số loại thông tin có thể được thu thập:

- Kiểu thực tế của đối tượng tại call site.
- Nhánh điều kiện nào được chọn thường xuyên.
- Phương thức nào thường được gọi từ một vị trí.
- Vòng lặp có chạy nhiều lần hay không.
- Một số đường code hiếm khi xảy ra.

Ví dụ:

~~~java
interface Formatter {
    String format(Object value);
}

String render(Formatter formatter, Object value) {
    return formatter.format(value);
}
~~~

Nếu call site trong workload gần như luôn nhận cùng một lớp Formatter, JIT có thể dùng profile để tối ưu lời gọi. Nếu sau đó nhiều lớp Formatter mới xuất hiện, giả định ban đầu có thể không còn đúng.

## 7. Các tối ưu hóa JIT thường gặp

### 7.1. Inlining

Inlining thay thế lời gọi phương thức bằng phần thân của phương thức được gọi, nếu compiler đánh giá việc đó có lợi và đáp ứng điều kiện.

~~~java
int square(int value) {
    return value * value;
}

int score(int value) {
    return square(value) + 10;
}
~~~

Nếu square được inline vào score, compiler có thể tối ưu biểu thức thành phép nhân và cộng trực tiếp. Inlining cũng giúp compiler nhìn thấy nhiều mã hơn để áp dụng constant folding, loại bỏ mã chết và các tối ưu khác.

Inlining không phải lúc nào cũng xảy ra. Kích thước phương thức, độ sâu call tree, profile, giới hạn compiler và trạng thái code cache đều có thể ảnh hưởng quyết định.

### 7.2. Type speculation và guarded optimization

Nếu profile cho thấy một call site hầu như chỉ nhận một kiểu cụ thể, JIT có thể tạo mã tối ưu dựa trên giả định đó và đặt guard để kiểm tra giả định khi chạy.

Ví dụ, lời gọi interface có thể được tối ưu theo kiểu receiver thường gặp. Nếu receiver khác xuất hiện, guard có thể thất bại và JVM đi vào uncommon trap hoặc đường xử lý phù hợp.

Đây là tối ưu mang tính suy đoán (speculative optimization). JIT không cần giả định hành vi quan sát trong quá khứ luôn đúng; nó có thể tạo mã nhanh cho trường hợp phổ biến và giữ cơ chế phục hồi khi gặp trường hợp hiếm.

### 7.3. Escape analysis và scalar replacement

Escape analysis phân tích một object có thoát khỏi phạm vi sử dụng cục bộ hay không. Nếu compiler chứng minh object không cần tồn tại như một object heap độc lập, một số tối ưu có thể loại bỏ cấp phát hoặc thay object bằng các giá trị riêng lẻ (scalar replacement).

Ví dụ:

~~~java
class Point {
    int x;
    int y;
}

int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

Nếu Point không thoát khỏi phương thức và các điều kiện tối ưu phù hợp, JIT có thể không cần cấp phát object Point thật trên heap. Tuy nhiên, đây là khả năng tối ưu phụ thuộc compiler và ngữ cảnh; không nên giả định mọi object cục bộ đều được loại bỏ.

### 7.4. Các tối ưu hóa khác

JIT còn có thể thực hiện:

- Constant folding: tính trước biểu thức có giá trị không đổi.
- Dead-code elimination: loại bỏ kết quả hoặc nhánh không thể ảnh hưởng đến hành vi quan sát được.
- Loop optimizations: tối ưu vòng lặp, điều kiện và truy cập mảng.
- Range-check elimination: loại bỏ một số kiểm tra biên khi compiler chứng minh chúng không cần thiết.
- Lock elimination hoặc lock coarsening trong những trường hợp có thể chứng minh an toàn.
- Intrinsics: thay một số lời gọi thư viện bằng chuỗi mã máy được JVM tối ưu đặc biệt.

Các tối ưu hóa cụ thể phụ thuộc phiên bản, kiến trúc, compiler và profile runtime.

## 8. Deoptimization: khi giả định tối ưu không còn đúng

JIT có thể tạo mã máy dựa trên các giả định được profile hỗ trợ. Khi một giả định không còn đúng, JVM có thể **deoptimize**: rời khỏi mã máy đã tối ưu và quay về interpreter hoặc một phiên bản mã phù hợp hơn.

Ví dụ, một call site từng chỉ thấy một kiểu receiver. JIT inline phương thức dựa trên kiểu đó. Sau này, một kiểu receiver khác xuất hiện và guard không còn đúng. JVM cần khôi phục trạng thái thực thi để tiếp tục với đường code tổng quát hơn.

### 8.1. Deoptimization không đồng nghĩa ứng dụng bị lỗi

Deoptimization là cơ chế runtime hợp lệ. JVM có thể:

1. Phát hiện guard hoặc giả định tối ưu không còn đúng.
2. Chuyển tới điểm deoptimization.
3. Tái tạo trạng thái interpreter từ trạng thái của mã máy đã biên dịch.
4. Tiếp tục thực thi bytecode hoặc một phiên bản mã ít tối ưu hơn.
5. Thu thập thêm profile và có thể biên dịch lại sau đó.

Quá trình này giúp JIT tối ưu mạnh cho trường hợp phổ biến mà vẫn giữ đúng ngữ nghĩa Java khi hành vi thay đổi.

### 8.2. Một số nguyên nhân deoptimization

- Kiểu receiver mới xuất hiện và làm mất giả định monomorphic.
- Một lớp con mới được nạp khiến giả định về class hierarchy không còn đúng.
- Một nhánh hiếm gặp được thực thi và đi vào uncommon trap.
- Guard hoặc điều kiện được compiler dùng để tối ưu không còn thỏa mãn.
- Một số thay đổi trạng thái runtime làm mã máy cũ không còn phù hợp.

Không phải mọi lần deoptimization đều dẫn đến hiệu năng xấu. Một lần deopt có thể là sự kiện bình thường khi profile thay đổi. Điều cần quan tâm là tần suất, nguyên nhân và tác động đến workload.

### 8.3. Recompilation sau deoptimization

Sau khi quay về interpreter, JVM có thể thu thập profile mới. Nếu phương thức tiếp tục nóng, compiler có thể tạo phiên bản mã mới phù hợp hơn với hành vi đã quan sát.

Do đó, một phương thức có thể được biên dịch nhiều lần trong vòng đời tiến trình. Khi phân tích log, đừng giả định một phương thức chỉ có duy nhất một bản mã máy.

## 9. Code cache lưu mã máy đã biên dịch

Mã máy do JIT tạo được lưu trong **code cache** của JVM. Đây là vùng bộ nhớ native dành cho mã đã biên dịch và một số cấu trúc liên quan.

Code cache có dung lượng hữu hạn. Nếu code cache gần đầy hoặc đầy, JVM có thể gặp khó khăn khi lưu thêm mã biên dịch. Trên HotSpot, log có thể cho thấy thông báo về code cache đầy và compiler bị tạm dừng hoặc bị vô hiệu hóa theo điều kiện runtime.

Hệ quả có thể gồm:

- Phương thức nóng không được biên dịch hoặc nâng cấp đúng lúc.
- Một số mã đã biên dịch bị loại bỏ để giải phóng chỗ, tùy chính sách.
- Hiệu năng có thể giảm hoặc biến động khi workload tạo ra quá nhiều mã máy.

Không nên tăng code cache một cách mù quáng. Trước tiên, hãy kiểm tra số lượng mã được biên dịch, kích thước code cache, mức sử dụng và nguyên nhân tạo ra nhiều phiên bản mã. Với HotSpot, có thể xem thông tin code cache bằng công cụ chẩn đoán mà phiên bản JDK hỗ trợ, chẳng hạn lệnh Compiler.codecache của jcmd.

## 10. Warmup và trạng thái chạy ổn định

**Warmup** là giai đoạn đầu của workload khi JVM và ứng dụng đang tích lũy trạng thái cần thiết để chạy hiệu quả hơn. Trong giai đoạn này có thể xảy ra:

- Nạp lớp, liên kết và initialization.
- Interpreter thực thi các phương thức lần đầu.
- Bộ đếm và profile runtime được thu thập.
- C1 và C2 biên dịch các phương thức nóng.
- OSR đưa vòng lặp đang chạy vào mã máy.
- JIT inline và tối ưu dựa trên profile.
- Một số mã bị deoptimize và biên dịch lại khi profile thay đổi.
- Cache dữ liệu, kết nối và cấu trúc nội bộ của ứng dụng được làm nóng.

Vì vậy, độ trễ của request đầu tiên thường không đại diện cho độ trễ sau khi ứng dụng đã chạy ổn định.

### 10.1. Không có một thời gian warmup cố định

Thời gian warmup phụ thuộc:

- Kích thước và cấu trúc ứng dụng.
- Số lượng lớp và phương thức được sử dụng.
- Workload có lặp lại ổn định hay thay đổi liên tục.
- Tần suất gọi và độ dài vòng lặp.
- Số compiler thread và tải CPU.
- Code cache và bộ nhớ khả dụng.
- GC, I/O, cache ứng dụng và các tác vụ nền.

Một service có thể đạt trạng thái ổn định sau một số lượng request; một workload khác cần vài phút hoặc lâu hơn. Có workload không có một trạng thái ổn định rõ ràng vì traffic và dữ liệu thay đổi liên tục.

### 10.2. Thế nào là trạng thái chạy ổn định?

Trong thực hành benchmark, trạng thái ổn định (steady state) là giai đoạn mà các đại lượng quan tâm như throughput, latency, allocation rate và hoạt động biên dịch không còn biến động mạnh chỉ vì warmup ban đầu.

Không nhất thiết mọi phương thức đều đã lên tier 4. Một ứng dụng có thể chạy ổn định với nhiều phương thức vẫn ở interpreter hoặc C1 vì chúng không đủ nóng để cần C2.

Trạng thái ổn định cũng không có nghĩa hiệu năng hoàn toàn bất biến. GC, tải hệ thống, thay đổi dữ liệu, cache miss, deoptimization và các tác vụ nền vẫn có thể làm latency dao động.

### 10.3. Workload warmup phải giống workload đo

Nếu warmup chỉ gọi một nhánh hoặc dùng một kiểu dữ liệu, profile JIT có thể tối ưu theo hành vi đó. Khi measurement dùng nhánh hoặc kiểu khác, profile không còn đại diện và có thể gây deoptimization hoặc kết quả benchmark lệch.

Hãy dùng dữ liệu, phân bố kiểu và đường code gần với workload thực tế. Nếu ứng dụng có nhiều nhóm request khác nhau, benchmark nên đại diện cho các nhóm quan trọng thay vì chỉ lặp một trường hợp thuận lợi.

## 11. Benchmark Java đúng cách với JMH

Đo thời gian bằng vòng lặp tự viết và System.nanoTime thường dễ mắc sai lầm vì JIT có thể loại bỏ mã chết, constant-fold biểu thức, inline phương thức hoặc tối ưu toàn bộ vòng lặp. Ngoài ra, lần đo đầu còn chịu ảnh hưởng warmup, GC, CPU frequency scaling và các hoạt động nền.

**Java Microbenchmark Harness (JMH)** là công cụ phù hợp để viết microbenchmark Java. JMH quản lý warmup, measurement, fork và một số cơ chế tránh tối ưu sai mục tiêu.

### 11.1. Ví dụ benchmark

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class CalculationBenchmark {
    private long input = 1234567L;

    @Benchmark
    public long calculate() {
        return work(input);
    }

    private long work(long value) {
        long result = 0;
        for (int i = 0; i < 100; i++) {
            result += (value + i) % 97;
        }
        return result;
    }
}
~~~

Đây là ví dụ cấu trúc. Trong dự án thật, cần thêm JMH dependencies và cấu hình build phù hợp. JMH sẽ chạy các fork JVM riêng, thực hiện warmup iterations rồi mới thu thập measurement iterations.

### 11.2. Vì sao cần fork?

Fork tạo tiến trình JVM riêng cho mỗi lần thử. Điều này giúp hạn chế ảnh hưởng của profile, code cache và trạng thái JIT từ benchmark trước lên benchmark sau. Nó cũng giúp kết quả phản ánh biến thiên giữa các lần khởi chạy độc lập.

### 11.3. Những điều cần tránh

- Không tự đo một lần rồi kết luận từ lần chạy đầu.
- Không benchmark một vòng lặp mà kết quả không được sử dụng; JIT có thể loại bỏ công việc.
- Không chỉ warmup bằng một dữ liệu cố định nếu production có nhiều kiểu dữ liệu hoặc nhánh.
- Không so sánh hai phiên bản với JDK, heap settings hoặc môi trường CPU khác nhau mà không ghi nhận.
- Không chạy benchmark đồng thời với workload nặng khác nếu mục tiêu là đo riêng phần code.
- Không xem một microbenchmark là đại diện đầy đủ cho hiệu năng của toàn service.

## 12. Quan sát hoạt động JIT trên HotSpot

Khi hiệu năng bất thường, cần xác định phương thức có được biên dịch không, được biên dịch ở tier nào, có OSR hay deoptimization hay không.

### 12.1. PrintCompilation

HotSpot có cờ:

~~~bash
java -XX:+PrintCompilation -jar service.jar
~~~

Cờ này in các sự kiện biên dịch trong lúc chạy. Output có thể cho thấy phương thức, tier, thời điểm biên dịch, trạng thái OSR hoặc các dấu hiệu liên quan đến việc mã được thay thế.

Định dạng output phụ thuộc phiên bản JDK. Hãy dùng nó để định hướng điều tra và đối chiếu với tài liệu đúng phiên bản, không parse log bằng giả định cố định nếu chưa kiểm tra format.

### 12.2. PrintInlining

Để xem quyết định inlining trên HotSpot, có thể dùng cờ diagnostic:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -jar service.jar
~~~

Output giúp nhận diện phương thức nào được inline và lý do một số lời gọi không được inline. Đây là log chi tiết, có thể rất lớn; nên giới hạn trong một workload hoặc thời gian điều tra cụ thể.

### 12.3. jcmd và các lệnh compiler

Với tiến trình HotSpot, trước tiên xem các lệnh mà runtime hỗ trợ:

~~~bash
jcmd <pid> help
~~~

Một số phiên bản HotSpot cung cấp các lệnh liên quan:

~~~bash
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
~~~

Compiler.queue có thể giúp xem công việc đang chờ biên dịch; Compiler.codecache cung cấp thông tin vùng lưu mã máy. Tên và khả năng hỗ trợ phụ thuộc JDK, vì vậy luôn kiểm tra danh sách lệnh của tiến trình thực tế.

### 12.4. Java Flight Recorder

JFR có thể ghi các sự kiện compiler và runtime, tùy profile và phiên bản JDK. Trên HotSpot có JFR:

~~~bash
jcmd <pid> JFR.start name=jit settings=profile duration=60s filename=jit-recording.jfr
~~~

Sau khi recording hoàn tất, mở file bằng JDK Mission Control. Tùy phiên bản, có thể xem các sự kiện như:

- jdk.Compilation: thông tin về hoạt động biên dịch.
- jdk.CompilerPhase: một số giai đoạn của compiler nếu recording có bật event tương ứng.
- jdk.Deoptimization: sự kiện deoptimization nếu runtime và cấu hình recording cung cấp.

JFR giúp đặt sự kiện JIT vào ngữ cảnh thời gian của ứng dụng, chẳng hạn CPU load, thread activity, allocation và GC. Tên event, trường dữ liệu và mức chi tiết thay đổi theo JDK; hãy kiểm tra event có thực sự xuất hiện trong recording.

## 13. Điều chỉnh tiered compilation để thử nghiệm

HotSpot cung cấp một số cờ để khảo sát hành vi biên dịch:

| Cờ | Mục đích |
|---|---|
| -XX:+TieredCompilation | Bật tiered compilation nếu runtime hỗ trợ |
| -XX:-TieredCompilation | Tắt tiered compilation |
| -XX:TieredStopAtLevel=n | Giới hạn mức tier cao nhất mà tiered policy được phép dùng |
| -Xint | Chạy theo chế độ interpreter, không dùng JIT compilation thông thường |
| -Xcomp | Yêu cầu JVM biên dịch phương thức trước khi thực thi theo chế độ thử nghiệm của HotSpot |

Ví dụ khảo sát:

~~~bash
java -XX:TieredStopAtLevel=1 -jar service.jar
java -XX:TieredStopAtLevel=4 -jar service.jar
java -Xint -jar service.jar
~~~

Những cờ này hữu ích để so sánh hoặc chẩn đoán, nhưng không nên dùng tùy tiện trong production. -Xint và -Xcomp làm thay đổi đáng kể cách chương trình chạy; kết quả của chúng không đại diện cho cấu hình mặc định.

TieredStopAtLevel là cờ HotSpot và ý nghĩa của từng mức phụ thuộc tiered policy của phiên bản đang dùng. Đừng dùng các giá trị này như một API portable giữa các JVM.

## 14. Quy trình điều tra khi ứng dụng không đạt hiệu năng ổn định

Khi một service có latency ban đầu cao hoặc hiệu năng dao động sau warmup, có thể tiến hành:

1. **Ghi nhận runtime:** JDK, JVM vendor/name/version, kiến trúc, heap settings, GC và các cờ compiler.
2. **Xác định workload:** request nào được dùng trong warmup, request nào trong measurement, dữ liệu và phân bố kiểu có đại diện hay không.
3. **Quan sát compilation:** dùng PrintCompilation hoặc JFR để xác định phương thức nóng, tier và thời điểm biên dịch.
4. **Kiểm tra profiling và inlining:** dùng PrintInlining hoặc compiler events để hiểu vì sao một đường code được hoặc không được tối ưu.
5. **Tìm OSR và deoptimization:** xem phương thức có được biên dịch khi vòng lặp đang chạy hay có giả định tối ưu thường xuyên bị phá vỡ không.
6. **Kiểm tra code cache:** xác định vùng mã máy có đầy hoặc có dấu hiệu compiler bị hạn chế không.
7. **Đo bằng JMH hoặc workload service:** tách warmup khỏi measurement và chạy nhiều fork nếu là microbenchmark.
8. **Đối chiếu GC và hệ thống:** JIT không phải nguyên nhân duy nhất của latency; GC, I/O, lock contention, CPU throttling và tải nền cũng có thể ảnh hưởng.
9. **Thay đổi từng yếu tố:** chỉ điều chỉnh cờ sau khi có bằng chứng và so sánh trên cùng môi trường.

Một phương thức không được biên dịch không nhất thiết là lỗi. Có thể phương thức chưa đủ nóng, không có lợi khi biên dịch, bị giới hạn bởi compiler policy hoặc không nằm trên đường code quan trọng.

## 15. Những nhầm lẫn thường gặp

1. **“JVM biên dịch toàn bộ ứng dụng ngay khi khởi động.”** Không đúng. Nhiều phương thức bắt đầu bằng interpreter; chỉ các đoạn phù hợp mới được JIT biên dịch.
2. **“Mọi phương thức đều phải lên tier 4.”** Không đúng. Phương thức ít dùng có thể không cần C2.
3. **“Tier 1, 2, 3 và 4 là các mức tối ưu hóa của javac.”** Không đúng. Đây là các mức trong tiered compilation của HotSpot runtime.
4. **“Một phương thức chỉ được biên dịch một lần.”** Không đúng. Nó có thể được biên dịch ở nhiều tier, có OSR version, deoptimize và biên dịch lại.
5. **“Deoptimization nghĩa là chương trình bị lỗi.”** Không đúng. Đây là cơ chế phục hồi hợp lệ khi giả định tối ưu không còn đúng.
6. **“Warmup đủ 10 giây là mọi ứng dụng đã ổn định.”** Không có thời gian chung. Warmup phụ thuộc workload, code, JDK và môi trường.
7. **“JIT chỉ tối ưu dựa trên mã nguồn.”** Không đúng. Profile runtime về kiểu, nhánh và tần suất thực thi có vai trò quan trọng.
8. **“Inlining luôn làm chương trình nhanh hơn.”** Không phải lúc nào cũng vậy. Inlining có giới hạn và có thể làm code cache hoặc instruction footprint tăng.
9. **“Tắt JIT là cách đo tốc độ interpreter trong production.”** Chỉ phù hợp cho thử nghiệm có kiểm soát; cấu hình đó khác xa runtime thông thường.
10. **“Một microbenchmark nhanh hơn đồng nghĩa service nhanh hơn.”** Không nhất thiết. Hiệu năng service còn phụ thuộc allocation, GC, I/O, concurrency, cache và phân bố request.

## Kết luận

Tiered compilation cho phép HotSpot bắt đầu thực thi nhanh bằng interpreter, dùng C1 để biên dịch sớm và thu thập profile, rồi dùng C2 để tối ưu các phương thức thực sự nóng. Invocation counter, backedge counter và profile runtime giúp JVM quyết định thời điểm biên dịch. OSR đưa vòng lặp đang chạy vào mã máy; speculative optimization có thể tăng tốc đường phổ biến, còn deoptimization giúp JVM quay về trạng thái thực thi an toàn khi giả định không còn đúng.

Warmup là quá trình tích lũy profile, biên dịch và ổn định trạng thái runtime, không phải một khoảng thời gian cố định. Để đánh giá hiệu năng, hãy dùng workload đại diện, tách warmup khỏi measurement, dùng JMH cho microbenchmark và quan sát compiler bằng log hoặc JFR. Kết hợp dữ liệu JIT với GC, thread và hệ thống sẽ giúp giải thích chính xác hơn vì sao ứng dụng đạt hoặc chưa đạt trạng thái chạy ổn định.
