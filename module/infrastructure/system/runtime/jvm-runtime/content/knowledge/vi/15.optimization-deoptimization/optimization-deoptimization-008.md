# Ảnh hưởng của nạp lớp mới, hồ sơ thay đổi và nhánh hiếm

## 1. Vì sao mã JIT đã tối ưu vẫn có thể phải quay lui?

JIT compiler không biết trước mọi kiểu object, nhánh điều kiện và hành vi mà ứng dụng sẽ gặp trong suốt vòng đời. Nó quan sát chương trình chạy, thu thập profile rồi tối ưu dựa trên những gì đã thấy. Ví dụ:

- Một lời gọi interface nhiều lần chỉ nhận object của `CardPayment`.
- Một nhánh `if (request.isAdmin())` gần như luôn nhận `false`.
- Một lớp hiện chỉ có một implementation cụ thể trong class hierarchy mà compiler nhìn thấy.

Từ profile đó, compiler có thể inline lời gọi, bỏ một số nhánh kiểm tra hoặc tối ưu đường chạy phổ biến. Đây là **speculative optimization**: tối ưu dựa trên giả định có bằng chứng từ workload hiện tại và có cơ chế bảo vệ giả định.

Khi ứng dụng nạp thêm một lớp làm thay đổi class hierarchy, khi kiểu receiver thực tế khác profile cũ, hoặc khi một nhánh hiếm bất ngờ được chạy, giả định tối ưu có thể không còn đúng. JVM phải bảo toàn ngữ nghĩa Java. Nó có thể vô hiệu hóa mã biên dịch phụ thuộc giả định, thực hiện **deoptimization** tại điểm cần thiết, cập nhật profile và biên dịch lại bằng chiến lược phù hợp hơn.

Không phải mọi lần nạp lớp, thay đổi counter hay đi vào nhánh hiếm đều gây deoptimization. Deoptimization chỉ xảy ra khi mã đã tối ưu có dependency hoặc guard cần được xử lý, và đường thực thi thực tế làm giả định tương ứng không còn hợp lệ.

## 2. JIT dựa vào profile để tối ưu như thế nào?

Trong HotSpot, phương thức thường bắt đầu được thực thi bằng interpreter hoặc mức biên dịch thấp. Runtime thu thập thông tin về số lần gọi, vòng lặp, kiểu receiver, nhánh và một số hành vi khác. Khi phương thức đủ nóng, JIT có thể biên dịch nó ở mức tối ưu hơn.

Profile thường giúp compiler trả lời các câu hỏi:

- Phương thức nào được gọi thường xuyên?
- Lời gọi virtual/interface thường nhận kiểu receiver nào?
- Nhánh nào thường được chọn và nhánh nào hiếm?
- Vòng lặp chạy bao nhiêu lần và có đường thoát nào ít gặp?
- Kiểu dữ liệu hoặc giá trị nào thường xuất hiện tại một điểm trong bytecode?

HotSpot có tiered compilation. C1 thường hỗ trợ biên dịch nhanh và thu thập profile; C2 có thể dùng profile để thực hiện các tối ưu hóa sâu hơn. Cấu hình và compiler thực tế phụ thuộc phiên bản, nền tảng và tùy chọn JVM.

### 2.1. Profile kiểu receiver

Với lời gọi virtual hoặc interface, compiler có thể quan sát kiểu object thực tế ở điểm gọi:

```java
interface Payment {
    int charge(int amount);
}

class CardPayment implements Payment {
    public int charge(int amount) {
        return amount + 1;
    }
}

static int process(Payment payment, int amount) {
    return payment.charge(amount);
}
```

Nếu `process()` thường xuyên chỉ nhận `CardPayment`, profile có thể trở thành *monomorphic* (một kiểu receiver phổ biến). JIT có thể tạo guard kiểm tra receiver rồi inline phần thân `CardPayment.charge()`.

Nếu hai kiểu receiver thường gặp, profile có thể là *bimorphic*. Compiler có thể tạo một số nhánh kiểm tra kiểu và inline các target tương ứng. Nếu rất nhiều kiểu xuất hiện, profile có thể trở thành *megamorphic* và việc inline theo kiểu cụ thể khó hiệu quả hơn.

Đây là cách mô tả hành vi profile ở mức khái niệm. Ngưỡng và chiến lược thực tế phụ thuộc compiler, mức biên dịch và phiên bản HotSpot.

### 2.2. Profile nhánh

Với đoạn mã:

```java
static int calculate(boolean premium, int amount) {
    if (premium) {
        return amount * 2;
    }
    return amount;
}
```

Nếu profile cho thấy `premium == false` gần như luôn đúng, JIT có thể ưu tiên đường phổ biến và xem nhánh `premium == true` là hiếm. Compiler có thể bố trí mã máy để đường phổ biến chạy thuận lợi hơn, đồng thời đặt uncommon trap hoặc đường xử lý riêng cho nhánh ít gặp.

Profile là dữ liệu quan sát từ các lần chạy trước. Nó không phải cam kết rằng dữ liệu đầu vào trong tương lai sẽ có phân bố giống hệt.

## 3. Nạp lớp mới có thể làm thay đổi giả định class hierarchy

### 3.1. Class hierarchy analysis (CHA)

**Class hierarchy analysis (CHA)** cho phép compiler phân tích cây kế thừa hiện có để suy luận về target của lời gọi virtual/interface. Nếu trong phạm vi mà JVM đang xét chỉ có một implementation có thể phù hợp, compiler có thể tối ưu lời gọi như một lời gọi trực tiếp hoặc inline nó.

Ví dụ, ban đầu ứng dụng chỉ nạp:

```java
interface Formatter {
    String format(int value);
}

class DecimalFormatter implements Formatter {
    public String format(int value) {
        return "value=" + value;
    }
}

static String render(Formatter formatter, int value) {
    return formatter.format(value);
}
```

Nếu compiler có thể chứng minh target hiện tại là duy nhất trong hierarchy liên quan, mã biên dịch của `render()` có thể phụ thuộc vào giả định đó. Sau này, ứng dụng nạp một implementation khác:

```java
class HexFormatter implements Formatter {
    public String format(int value) {
        return "0x" + Integer.toHexString(value);
    }
}
```

Nếu `HexFormatter` được định nghĩa với cùng định nghĩa `Formatter` trong class-loader namespace tương ứng, class hierarchy đã thay đổi. Một compiled method phụ thuộc vào giả định CHA có thể bị invalidation. HotSpot theo dõi các dependency liên quan; khi dependency không còn đúng, compiled code có thể bị đánh dấu không còn được dùng cho các lần vào mới và các frame đang hoạt động cần được deoptimize khi thích hợp.

### 3.2. Không phải cứ nạp một class là mọi mã JIT bị hủy

Một class mới chỉ ảnh hưởng đến compiled code có dependency liên quan. Ví dụ:

- Nạp một lớp không liên quan đến hierarchy của target thường không làm vô hiệu hóa phương thức khác.
- Nạp subclass mới có thể ảnh hưởng đến phương thức đã tối ưu dựa trên giả định hierarchy đóng hoặc target duy nhất.
- Nếu lời gọi đã có dispatch tổng quát và không dựa vào giả định bị phá vỡ, nó có thể tiếp tục chạy mà không cần deoptimize.
- Một lớp có cùng tên nhưng được defining loader khác định nghĩa là kiểu khác; nó không tự động trở thành subclass/implementation của kiểu cùng tên ở loader khác.

Vì vậy, khi thấy log class loading gần thời điểm compilation thay đổi, cần xác định lớp mới có tham gia đúng hierarchy và có dependency nào bị invalidated hay không. Quan hệ thời gian đơn thuần chưa chứng minh quan hệ nhân quả.

### 3.3. Ví dụ plugin và class-loader identity

Giả sử host định nghĩa `Formatter` bằng application class loader. Plugin cần triển khai chính interface đó để truyền object về host. Plugin loader phải nhìn thấy cùng định nghĩa `Formatter` do parent cung cấp.

Nếu plugin đóng gói một bản `Formatter` riêng và tự định nghĩa nó bằng child loader, `PluginFormatter` triển khai bản interface riêng. Nó không phải implementation của `Formatter` mà host đang dùng. Khi đó, lỗi có thể là `ClassCastException` hoặc `LinkageError`, chứ không phải một thay đổi hợp lệ trong cùng class hierarchy.

Để phân tích ảnh hưởng của class loading đến JIT, hãy xác nhận cả tên lớp và defining loader của interface, superclass và implementation.

## 4. Guard và dependency bảo vệ tối ưu hóa

JIT cần bảo đảm một tối ưu hóa dựa trên giả định không làm thay đổi hành vi chương trình. Có hai cơ chế khái quát thường gặp:

- **Guard trong mã máy:** kiểm tra một điều kiện tại runtime, ví dụ receiver có đúng kiểu được dự đoán không. Nếu guard đúng, chạy đường tối ưu; nếu sai, chuyển sang đường xử lý khác hoặc uncommon trap.
- **Dependency được runtime theo dõi:** compiled code khai báo nó dựa vào một thuộc tính runtime, ví dụ hierarchy hiện tại chỉ có một target phù hợp. Khi thuộc tính đó thay đổi do class loading, JVM có thể invalidated compiled code liên quan.

Guard và dependency có cách xử lý khác nhau. Guard thường phát hiện điều kiện không còn đúng ngay tại điểm thực thi. Dependency có thể bị invalidated khi runtime nhận biết một thay đổi cấu trúc, trước cả khi đường gọi cụ thể được chạy lại.

Không phải mọi tối ưu hóa đều cần guard riêng. Một số tối ưu hóa được chứng minh an toàn theo ngữ nghĩa bytecode hoặc dựa trên thuộc tính không thể thay đổi.

## 5. Hồ sơ runtime thay đổi như thế nào?

Profile có thể thay đổi trong vòng đời ứng dụng vì workload thực tế thay đổi:

- Tỷ lệ kiểu receiver thay đổi khi plugin, implementation hoặc tenant mới xuất hiện.
- Một nhánh trước đây hiếm trở nên phổ biến sau khi bật tính năng mới.
- Dữ liệu đầu vào thay đổi về kích thước, phân bố hoặc giá trị.
- Một phương thức trước đây chỉ chạy khi khởi động nay trở thành đường nóng.
- Một endpoint hoặc loại request mới bắt đầu tạo tải đáng kể.

JIT không nhất thiết deoptimize ngay khi một counter thay đổi. Profile thường được cập nhật dần; compiler có thể sử dụng dữ liệu đó ở lần biên dịch sau. Deoptimization cần có một sự kiện làm guard hoặc dependency của mã hiện tại không còn đúng, hoặc runtime quyết định phải quay về trạng thái khác để tiếp tục an toàn.

### 5.1. Monomorphic chuyển thành polymorphic

Một call site ban đầu chỉ thấy `CardPayment`, sau đó bắt đầu thấy `WalletPayment` và `BankTransferPayment`. Profile có thể chuyển từ monomorphic sang polymorphic rồi megamorphic.

Hậu quả có thể gồm:

- Guard kiểu cũ không còn đúng với mọi receiver.
- Một lần gọi nhận kiểu ngoài dự đoán có thể đi qua uncommon trap hoặc đường dispatch tổng quát.
- Mã biên dịch cũ có thể bị deoptimize hoặc được thay bằng compilation khác tùy cách tối ưu ban đầu.
- Compilation mới có thể dùng nhiều target, inline ít hơn hoặc giữ lời gọi interface tổng quát.

Điều này không nhất thiết là regression. Nếu workload thực sự đa hình, mã tổng quát hơn có thể là lựa chọn phù hợp và ổn định hơn.

### 5.2. Branch profile thay đổi

Một nhánh hiếm có thể trở nên phổ biến khi cấu hình, dữ liệu hoặc trạng thái hệ thống thay đổi. Nếu mã tối ưu đã đặt nhánh đó trong đường uncommon, lần đầu đi vào nhánh có thể gây deoptimization. Sau khi profile được cập nhật, compiler có thể biên dịch lại và đưa nhánh này vào đường chạy thông thường.

Không phải mọi nhánh hiếm đều được đặt thành uncommon trap. Compiler có thể chỉ bố trí code layout hoặc dự đoán nhánh mà không cần deoptimization. Việc có trap hay không phụ thuộc profile, loại tối ưu hóa và phiên bản compiler.

## 6. Nhánh hiếm và uncommon trap

**Uncommon trap** là cơ chế HotSpot dùng khi một đường thực thi được xem là hiếm trong compiled code nhưng thực tế lại xảy ra. Thay vì giữ một đường mã tối ưu riêng cho tình huống ít gặp, compiler có thể chuyển tình huống đó sang runtime xử lý bằng cách deoptimize tại bytecode index tương ứng.

Một số tình huống có thể liên quan đến uncommon trap:

- Receiver có kiểu khác kiểu đã được speculative inline.
- Một nhánh được profile là rất hiếm bất ngờ được thực hiện.
- Một điều kiện kiểm tra kiểu hoặc giá trị không còn thỏa giả định tối ưu.
- Một đường xử lý đặc biệt mà compiler đã tách khỏi đường nóng.

Tên trap reason cụ thể phụ thuộc HotSpot và phiên bản. Không nên gán mọi exception hoặc mọi nhánh `else` thành uncommon trap.

### 6.1. Ví dụ nhánh hiếm

```java
static int compute(boolean exceptionalMode, int value) {
    if (exceptionalMode) {
        return slowFallback(value);
    }
    return value * 3 + 1;
}

static int slowFallback(int value) {
    // Mô phỏng đường ít gặp có thêm công việc.
    return Math.abs(value) + 100;
}
```

Nếu `compute(false, value)` được gọi rất nhiều lần và `exceptionalMode == true` hầu như không xuất hiện, JIT có thể tối ưu đường phổ biến. Nếu nhánh `true` sau đó xuất hiện và compiler đã đặt đường đó trong uncommon path, runtime có thể deoptimize ở điểm tương ứng rồi tiếp tục thực thi nhánh bằng interpreter hoặc một dạng mã ít tối ưu hơn.

Sau khi nhánh này được ghi nhận trong profile, compiler có thể biên dịch lại với thông tin mới. Kết quả có thể là nhánh được đưa vào compiled code, hoặc được giữ ở một đường riêng nhưng không còn dựa trên giả định cũ.

Ví dụ này mô tả khả năng, không bảo đảm một JDK cụ thể sẽ tạo uncommon trap cho đoạn mã. JIT có thể chọn một chiến lược khác.

### 6.2. Uncommon trap không đồng nghĩa với exception

Exception là cơ chế ngôn ngữ/runtime để xử lý điều kiện lỗi hoặc tình huống đặc biệt theo ngữ nghĩa Java. Uncommon trap là cơ chế tối ưu hóa của JIT để rời khỏi compiled code khi một giả định hoặc đường hiếm cần được xử lý theo cách tổng quát hơn.

Một exception có thể được xử lý trực tiếp trong compiled code mà không deoptimize toàn bộ phương thức. Ngược lại, một uncommon trap có thể xảy ra mà không có exception nào được ném ra cho ứng dụng.

## 7. Deoptimization diễn ra như thế nào?

Khi compiled code không còn phù hợp với trạng thái runtime, HotSpot cần chuyển việc thực thi về trạng thái Java có thể tiếp tục an toàn. Quá trình khái quát:

1. **Phát hiện:** guard thất bại, uncommon trap xảy ra hoặc dependency của compiled method bị invalidated.
2. **Xác định điểm tiếp tục:** JVM biết bytecode index (BCI) tương ứng và metadata của compiled code.
3. **Tái dựng frame:** JVM tái dựng interpreter frame, local variables, operand stack và trạng thái logic cần thiết.
4. **Materialize nếu cần:** object đã được scalar replace có thể được dựng lại nếu trạng thái cần một object có thể quan sát.
5. **Tiếp tục:** luồng tiếp tục ở interpreter hoặc một dạng thực thi khác theo trạng thái được tái dựng.
6. **Cập nhật profile:** runtime ghi nhận sự kiện hoặc đường chạy mới để compiler có thêm dữ liệu.
7. **Biên dịch lại khi phù hợp:** phương thức có thể được biên dịch lại với giả định hoặc chiến lược khác.

```mermaid
flowchart TD
    A[Profile va hierarchy hien tai] --> B[JIT tao compiled code toi uu]
    B --> C[Ung dung tiep tuc chay]
    C --> D{Gia dinh con dung?}
    D -->|Co| C
    D -->|Khong| E[Guard fail / dependency invalid / uncommon trap]
    E --> F[Deoptimization]
    F --> G[Tai dung Java frames va trang thai]
    G --> H[Tiep tuc bang interpreter hoac code it toi uu]
    H --> I[Cap nhat profile]
    I --> J{Du du lieu va du dieu kien compile?}
    J -->|Co| K[Recompile voi profile moi]
    K --> C
    J -->|Chua| H
```

JVM có metadata để ánh xạ vị trí mã máy về trạng thái bytecode. Vì thế, việc deoptimize không làm chương trình bắt đầu lại từ đầu; nó tiếp tục từ trạng thái logic tương ứng.

### 7.1. Compiled method bị invalidated

Trong HotSpot, compiled method (thường được gọi là `nmethod`) có thể được đánh dấu *not entrant* khi không nên cho các lần gọi mới đi vào nữa. Các frame đang hoạt động có thể cần deoptimization để rời khỏi mã không còn hợp lệ. Code không nhất thiết bị xóa khỏi code cache ngay lập tức; JVM phải bảo đảm không còn frame hoặc tham chiếu runtime cần đến nó trước khi thu hồi.

Thông báo `made not entrant` trong compilation log là một dấu hiệu mã biên dịch không còn được dùng cho entry mới. Nó không tự cho biết nguyên nhân là class loading, uncommon trap, invalidation hay một quyết định quản lý mã khác. Cần đối chiếu log chi tiết hoặc JFR.

### 7.2. Recompilation không phải lúc nào cũng xảy ra ngay

Sau deoptimization, JVM có thể tiếp tục interpreter để thu thập thêm profile. Phương thức chỉ được biên dịch lại khi đủ điều kiện và có lợi theo heuristic. Nếu profile tiếp tục biến động, compiler có thể chọn code tổng quát hơn hoặc trì hoãn compilation để tránh churn.

## 8. Tác động hiệu năng khi class loading hoặc profile thay đổi

Deoptimization thường là chi phí chuyển trạng thái, không nhất thiết là lỗi. Nhưng nếu xảy ra thường xuyên trên đường nóng, nó có thể ảnh hưởng:

- **Latency:** request đầu tiên đi qua nhánh hiếm hoặc kiểu mới có thể chậm hơn do trap, tái dựng frame và thực thi interpreter.
- **CPU:** interpreter và recompilation tiêu tốn CPU; code cache và compiler thread có thêm công việc.
- **Throughput:** nhiều lần deoptimization/recompilation có thể làm giảm thời gian chạy trong mã tối ưu.
- **Warm-up:** ứng dụng có thể mất thêm thời gian ổn định sau khi plugin, tenant hoặc workload mới xuất hiện.
- **Code cache:** nhiều phiên bản compiled method có thể làm tăng áp lực code cache trong một số tình huống.

Một lần deoptimization hiếm khi không đáng lo nếu ứng dụng vẫn đạt latency và throughput mục tiêu. Dấu hiệu cần điều tra là trap lặp lại liên tục, compilation churn, nhiều phương thức nóng bị invalidated hoặc latency tăng đúng lúc workload thay đổi.

## 9. Tình huống thực tế

### 9.1. Plugin mới được nạp sau khi ứng dụng đã warm up

Một ứng dụng xử lý payment. Ban đầu chỉ có `CardPayment`; JIT tối ưu đường gọi dựa trên receiver type và/hoặc class hierarchy hiện tại. Sau khi triển khai plugin `WalletPayment`, ứng dụng nạp lớp mới.

Các khả năng:

1. Nếu compiled code phụ thuộc CHA vào target duy nhất và lớp mới làm dependency không còn đúng, HotSpot có thể invalidated compiled method.
2. Nếu code dùng type guard cho `CardPayment`, lần đầu nhận `WalletPayment` có thể thất bại guard và đi vào uncommon trap.
3. Nếu compiled code vốn đã dùng dispatch tổng quát, có thể không cần deoptimization.
4. Nếu plugin định nghĩa bản `Payment` khác do loader khác, nó có thể không thuộc hierarchy mà host đang dùng và gây lỗi type/linkage thay vì thay đổi profile hợp lệ.

Khi điều tra, ghi lại thời điểm plugin được nạp, defining loader của interface/implementation, compilation log và deoptimization event. So sánh latency trước/sau khi plugin được kích hoạt.

### 9.2. Một nhánh hiếm trở thành nhánh phổ biến

Một API thường xử lý request hợp lệ. Trong nhiều giờ, nhánh fallback gần như không chạy. Sau một đợt thay đổi dữ liệu, phần lớn request đi vào fallback.

Nếu JIT đã tối ưu dựa trên profile cũ, các lần vào fallback đầu tiên có thể gây uncommon trap. Profile sau đó phản ánh tỷ lệ mới và compilation tiếp theo có thể tổ chức lại code. Trong giai đoạn chuyển tiếp, latency có thể tăng dù code không có lỗi logic.

Để phân biệt deoptimization với sự cố hệ thống khác, hãy so sánh số trap/compilation, branch frequency, GC pause, I/O và tải CPU cùng thời điểm.

### 9.3. Type profile trở nên megamorphic

Một điểm gọi ban đầu nhận một hoặc hai kiểu receiver, sau đó có thêm nhiều implementation. Compiler có thể không còn inline được target như trước. Mã mới có thể dùng interface dispatch tổng quát hơn. Đây là sự thay đổi đặc tính workload; không nhất thiết phải sửa code nếu chi phí dispatch vẫn nằm trong ngân sách hiệu năng.

## 10. Quan sát class loading, compilation và deoptimization

### 10.1. Theo dõi class loading

Trên JDK 9 trở lên, unified logging có thể ghi lại lớp được nạp:

```bash
java -Xlog:class+load=info -jar app.jar
```

Log giúp xác định lớp nào được nạp và thời điểm tương đối. Nó không tự chứng minh lớp đó đã invalidated một compiled method. Cần đối chiếu tên lớp, loader, hierarchy và log compilation.

### 10.2. Theo dõi compilation và inlining trên HotSpot

Các cờ chẩn đoán HotSpot thường dùng:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     -jar app.jar
```

- `PrintCompilation` hiển thị phương thức được biên dịch và một số thay đổi trạng thái compilation.
- `PrintInlining` hiển thị quyết định inline và lý do từ chối trong nhiều trường hợp.

Các cờ này có thể tạo lượng log lớn và định dạng thay đổi theo JDK. Chúng hữu ích khi tái hiện có kiểm soát; không nên bật vô thời hạn trên hệ thống có lưu lượng lớn nếu chưa đánh giá overhead.

### 10.3. Ghi compilation log để phân tích sâu

Trên HotSpot hỗ trợ:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=jit.xml \
     -jar app.jar
```

Tệp log XML có thể được phân tích bằng JITWatch để xem compilation task, inline decision, uncommon trap và một số thông tin liên quan. JITWatch là công cụ ngoài JDK; schema và chi tiết log phụ thuộc phiên bản HotSpot.

### 10.4. Dùng JFR

Với HotSpot có hỗ trợ Java Flight Recorder:

```bash
jcmd 24680 JFR.start name=jit-change settings=profile duration=120s filename=jit-change.jfr
```

Thay PID bằng tiến trình thật. Mở file bằng Java Mission Control và kiểm tra các sự kiện compilation, deoptimization, class loading và execution sample nếu recording template/phiên bản có cung cấp chúng. Event cụ thể và mức chi tiết phụ thuộc JDK; có thể xem metadata event của recording để xác nhận event được ghi.

JFR giúp đối chiếu thời điểm sự kiện theo trục thời gian. Tuy nhiên, một recording thiếu event deoptimization không chứng minh chắc chắn không có deoptimization: recording có thể không bật event tương ứng hoặc phiên bản không cung cấp event đó.

### 10.5. Kiểm tra tiến trình bằng `jcmd`

```bash
jcmd -l
jcmd 24680 Compiler.queue
jcmd 24680 Compiler.codecache
jcmd 24680 VM.flags -all
```

Các diagnostic command có sẵn phụ thuộc phiên bản và JVM implementation. Dùng:

```bash
jcmd 24680 help
```

để xem lệnh mà tiến trình hỗ trợ. `Compiler.queue` và `Compiler.codecache` có thể giúp hiểu hàng đợi compiler và tình trạng code cache; chúng không thay thế log sự kiện deoptimization.

## 11. Thí nghiệm có kiểm soát

Mục tiêu của thí nghiệm là quan sát sự thay đổi profile khi một kiểu receiver hoặc nhánh mới xuất hiện. Không nên dùng `System.out.println()` trong vòng lặp nóng vì I/O có thể lấn át chi phí JIT.

Ví dụ một điểm gọi interface:

```java
interface Rule {
    int apply(int value);
}

class FastRule implements Rule {
    public int apply(int value) {
        return value + 1;
    }
}

class SpecialRule implements Rule {
    public int apply(int value) {
        return value * 10;
    }
}

public class ProfileChangeDemo {
    static int evaluate(Rule rule, int value) {
        return rule.apply(value);
    }

    public static void main(String[] args) throws Exception {
        Rule fast = new FastRule();

        long sum = 0;
        for (int i = 0; i < 2_000_000; i++) {
            sum += evaluate(fast, i);
        }

        // Nạp và tạo implementation mới sau giai đoạn warm-up.
        Class<?> type = Class.forName("SpecialRule");
        Rule special = (Rule) type.getDeclaredConstructor().newInstance();

        for (int i = 0; i < 100_000; i++) {
            sum += evaluate(special, i);
        }

        System.out.println(sum);
    }
}
```

Đặt các lớp trong cùng class loader để `SpecialRule` triển khai đúng định nghĩa `Rule` mà `ProfileChangeDemo` sử dụng. Nếu chạy trong package có tên, hãy điều chỉnh tên truyền cho `Class.forName()` cho đầy đủ.

Đây là thí nghiệm định hướng, không bảo đảm mọi HotSpot build sẽ tạo cùng một chuỗi deoptimization. Compiler có thể chọn không compile `evaluate()` ở mức tối ưu, dùng dispatch tổng quát hoặc xử lý kiểu mới mà không trap. Để tăng khả năng quan sát, hãy chạy nhiều fork, giữ workload ổn định và thu compilation/JFR log.

### 11.1. Thí nghiệm branch profile

```java
public class RareBranchDemo {
    static int choose(boolean rare, int value) {
        if (rare) {
            return value * 17 + 3;
        }
        return value + 1;
    }

    public static void main(String[] args) {
        long sum = 0;

        // Warm-up với nhánh hiếm không được chọn.
        for (int i = 0; i < 3_000_000; i++) {
            sum += choose(false, i);
        }

        // Sau warm-up mới đưa nhánh hiếm vào workload.
        for (int i = 0; i < 100_000; i++) {
            sum += choose(true, i);
        }

        System.out.println(sum);
    }
}
```

Theo dõi compilation log và JFR để xem runtime có deoptimize hoặc biên dịch lại hay không. Nếu không thấy uncommon trap, điều đó vẫn phù hợp: compiler có thể giữ cả hai nhánh trong mã hoặc không tạo speculative optimization cho ví dụ này.

## 12. Phân biệt deoptimization với các hiện tượng khác

| Hiện tượng | Điều xảy ra | Dấu hiệu cần tìm |
|---|---|---|
| Deoptimization | Rời khỏi compiled code và tái dựng trạng thái Java để tiếp tục an toàn | JFR deoptimization event nếu có; uncommon trap/LogCompilation; thay đổi trạng thái nmethod |
| Recompilation | Compiler tạo phiên bản mã mới dựa trên profile/chiến lược hiện tại | Compilation log, compilation level và method entry mới |
| Class loading | JVM định nghĩa một lớp mới | Class loading log, class loader và module |
| Class unloading | Lớp được thu hồi khi defining loader không còn reachable và GC hỗ trợ unloading | Class unloading log, class loader statistics |
| Exception | Chương trình ném hoặc xử lý exception theo ngữ nghĩa Java | Exception stack trace và exception event |
| OSR (On-Stack Replacement) | Chuyển một vòng lặp đang chạy từ interpreter/mức biên dịch này sang compiled code khác | Compilation log có OSR entry; không đồng nghĩa deoptimization |
| GC | Thu hồi object không còn reachable | GC log, pause/phase và heap metrics |

Các hiện tượng có thể xảy ra gần nhau. Ví dụ, class loading có thể invalidated code, deoptimization có thể diễn ra, rồi compilation mới xuất hiện. Cần dùng timestamp và method identity để dựng lại chuỗi sự kiện.

## 13. Quy trình điều tra khi hiệu năng thay đổi sau deploy

1. **Xác định thời điểm:** ghi lại thời gian deploy, nạp plugin, thay đổi dữ liệu và lúc latency/throughput đổi.
2. **Thu class loading log:** tìm lớp mới, defining loader và thời điểm định nghĩa.
3. **Thu compilation log:** xác định phương thức nóng, mức biên dịch, inline decision và dấu hiệu `made not entrant`.
4. **Thu JFR:** kiểm tra class loading, compilation, deoptimization event nếu có, execution samples, CPU và allocation.
5. **Đối chiếu dependency:** xác định compiled method có phụ thuộc CHA hoặc type profile bị thay đổi hay không.
6. **Kiểm tra profile mới:** receiver type, branch frequency và workload có còn giống giai đoạn warm-up không.
7. **Tách chi phí chuyển tiếp:** đo latency trong giai đoạn đầu sau deploy và sau khi runtime ổn định.
8. **Tái hiện bằng workload đại diện:** giữ JDK, flags, heap, dữ liệu và số luồng; thay đổi từng yếu tố một.
9. **Chọn cách xử lý:** có thể điều chỉnh rollout/warm-up, sửa kiến trúc call site, giảm biến động implementation hoặc chấp nhận dispatch tổng quát nếu chi phí hợp lý.
10. **Xác nhận bằng số liệu:** so sánh p50/p95/p99, throughput, CPU, compilation activity và số deoptimization theo cùng khoảng tải.

Không nên tắt JIT hoặc ép mọi phương thức chạy interpreter chỉ vì thấy một vài lần deoptimization. Cơ chế này là một phần bình thường của runtime thích nghi; cần xác định tần suất và chi phí thực tế trước khi thay đổi cấu hình.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Nạp bất kỳ lớp mới nào cũng deoptimize toàn JVM | Chỉ compiled code có dependency bị ảnh hưởng mới cần invalidation/deoptimization |
| Profile đổi một chút là JIT lập tức biên dịch lại | Profile được cập nhật dần; compiler dùng heuristic và deoptimization cần điều kiện cụ thể |
| Một nhánh hiếm luôn tạo uncommon trap | Compiler có thể giữ nhánh trong code hoặc chọn chiến lược khác |
| Uncommon trap là exception | Trap là cơ chế tối ưu hóa; nó có thể xảy ra mà không ném exception cho ứng dụng |
| Deoptimization làm chạy lại phương thức từ đầu | JVM tái dựng frame và tiếp tục tại trạng thái bytecode tương ứng |
| `made not entrant` luôn có nghĩa class loading phá CHA | Đây chỉ là dấu hiệu entry không còn được dùng; cần log khác để xác định nguyên nhân |
| Deoptimization luôn là lỗi hiệu năng | Một số lần deoptimization là bình thường; vấn đề là tần suất và tác động trên đường nóng |
| Nạp lớp cùng tên luôn làm thay đổi hierarchy | Class identity gồm cả defining loader; hai lớp cùng tên ở loader khác nhau là hai kiểu riêng |
| Exception nào trong compiled code cũng deoptimize | Exception có thể được xử lý trong compiled code; không phải mọi exception đều yêu cầu deoptimization |
| OSR và deoptimization là một | OSR đưa vòng lặp đang chạy vào compiled code; deoptimization rời compiled code để khôi phục trạng thái Java |

## 15. Tự kiểm tra kiến thức

1. JIT dùng type profile và branch profile để tối ưu những gì?
2. Monomorphic, bimorphic và megamorphic call site khác nhau như thế nào?
3. CHA có thể tạo giả định nào về target của lời gọi virtual/interface?
4. Vì sao một class mới chỉ invalidated một số compiled method thay vì toàn bộ JVM?
5. Phân biệt guard trong mã máy với dependency được runtime theo dõi.
6. Điều gì có thể xảy ra khi nhánh hiếm bất ngờ trở thành nhánh phổ biến?
7. Uncommon trap khác exception như thế nào?
8. JVM tái dựng interpreter frame và tiếp tục chương trình sau deoptimization ra sao?
9. `made not entrant` cho biết điều gì và không cho biết điều gì?
10. Cần kết hợp class loading log, compilation log và JFR thế nào để điều tra latency tăng sau deploy?

## 16. Ghi nhớ

JIT tối ưu dựa trên profile và các giả định có thể kiểm tra. Nạp một lớp mới có thể làm thay đổi class hierarchy và invalidated compiled code phụ thuộc CHA; profile receiver hoặc branch thay đổi có thể làm guard thất bại hoặc khiến một nhánh từng được xem là hiếm xuất hiện thường xuyên. Uncommon trap và deoptimization cho phép JVM tái dựng trạng thái Java, cập nhật profile rồi biên dịch lại khi phù hợp. Khi hiệu năng đổi sau deploy, hãy đối chiếu class loading, compilation, deoptimization và workload theo cùng trục thời gian; đừng xem mọi lần deoptimization là lỗi hoặc mọi lần nạp lớp là nguyên nhân.
