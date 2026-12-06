# Quan sát quyết định biên dịch bằng log, JFR và công cụ chẩn đoán

JVM không nhất thiết biên dịch mọi phương thức Java ngay khi ứng dụng khởi động. Trong một runtime có JIT, mã thường bắt đầu được thực thi bằng interpreter; các bộ đếm và dữ liệu profiling được thu thập dần. Khi một phương thức hoặc vòng lặp đủ nóng, JVM có thể đưa nó vào hàng đợi biên dịch, chọn compiler và mức tối ưu phù hợp. Sau đó, mã đã biên dịch có thể tiếp tục được thay thế, mất hiệu lực hoặc deoptimize khi các giả định runtime không còn đúng.

Muốn giải thích vì sao một phương thức được biên dịch, vì sao một lời gọi được inline, vì sao một đoạn code bị deoptimize hoặc vì sao hiệu năng thay đổi sau warm-up, cần ghép nhiều nguồn bằng chứng: compilation log, JFR, thông tin code cache, compiler queue và hành vi thực thi dưới workload. Một dòng log riêng lẻ hiếm khi đủ để kết luận.

Bài học này thuộc chương **Thông dịch và JIT** của module RUNTIME_JVM_RUNTIME. Trọng tâm là quan sát quyết định của JIT trên HotSpot bằng công cụ phù hợp, đọc các dấu hiệu quan trọng và xây dựng quy trình điều tra có thể lặp lại.

Sau bài học, bạn có thể:

- Giải thích interpreter, tiered compilation, C1/C2 và on-stack replacement (OSR).
- Thu thập và đọc output từ `PrintCompilation`, `PrintInlining` và `LogCompilation`.
- Dùng Java Flight Recorder để quan sát compilation, compiler phase, deoptimization và code cache khi runtime hỗ trợ.
- Dùng `jcmd` để kiểm tra compiler queue, code cache, flags và trạng thái JVM.
- Phân biệt sự kiện biên dịch với mẫu CPU/execution và với hiệu năng thực tế.
- Nhận diện các dấu hiệu như compile nhiều lần, deoptimization, code cache pressure và compiler queue backlog.
- Thiết kế một lần quan sát có workload, warm-up, cửa sổ ghi và điều kiện runtime được kiểm soát.

## 1. JIT đưa ra quyết định gì?

JIT (Just-In-Time compiler) biên dịch bytecode thành mã máy trong lúc ứng dụng đang chạy. Quyết định biên dịch phụ thuộc vào dữ liệu runtime, chính sách của JVM, compiler đang dùng và tài nguyên hiện có.

Trong HotSpot, các yếu tố thường ảnh hưởng gồm:

- **Invocation count:** số lần một phương thức được gọi.
- **Back-edge count:** số lần luồng điều khiển quay lại trong vòng lặp.
- **Profiling data:** kiểu receiver, nhánh thường đi qua, tần suất gọi và các thông tin thực thi khác.
- **Compilation policy:** chính sách chọn thời điểm và mức biên dịch.
- **Compiler queue:** khối lượng công việc đang chờ compiler thread xử lý.
- **Code cache:** dung lượng dành cho mã máy đã biên dịch và metadata liên quan.
- **Runtime assumptions:** giả định về kiểu, class hierarchy, nhánh hoặc giá trị thường gặp mà mã tối ưu dựa vào.

Vì vậy, “phương thức được gọi nhiều” không phải điều kiện duy nhất. Một phương thức có thể chưa được biên dịch nếu không đủ nóng, compiler queue đang bận, compilation bị giới hạn hoặc JVM chọn cách khác. Ngược lại, một vòng lặp chạy lâu có thể được biên dịch giữa lúc đang chạy bằng OSR dù phương thức chưa quay lại từ đầu.

### 1.1. Interpreter và tiered compilation trên HotSpot

Ở cấu hình HotSpot phổ biến có tiered compilation, một phương thức có thể đi qua các mức thực thi sau:

| Mức | Ý nghĩa khái quát |
|---|---|
| Level 0 | Thực thi bằng interpreter. |
| Level 1 | Biên dịch bằng C1 với tối ưu cơ bản, ít hoặc không dùng profiling tùy đường biên dịch. |
| Level 2 | C1 với mức profiling hạn chế. |
| Level 3 | C1 với profiling đầy đủ hơn. |
| Level 4 | Biên dịch tối ưu bằng C2 khi compiler này có mặt và được sử dụng. |

Đây là cách diễn giải các mức tier thường thấy trong HotSpot, không phải mô hình bắt buộc của mọi JVM. JVM có thể chạy với tiered compilation tắt, dùng compiler khác hoặc có cấu hình riêng. Một số bản build/VM mode có thể không cung cấp cùng tập compiler.

Ý tưởng của tiered compilation là cân bằng thời gian khởi động và chất lượng mã máy. C1 có thể tạo mã nhanh hơn để biên dịch, đồng thời thu thập profiling. C2 thường tốn thời gian biên dịch hơn nhưng có thể dùng dữ liệu đó để tối ưu mạnh hơn.

### 1.2. Không phải mọi method đều cần JIT

Một ứng dụng có nhiều phương thức chỉ chạy một lần hoặc rất ít lần. Chi phí biên dịch chúng có thể lớn hơn lợi ích. JVM thường tập trung vào đường code nóng, trong khi các đường hiếm vẫn có thể tiếp tục chạy bằng interpreter hoặc mức biên dịch thấp.

Do đó, số lượng class/method trong ứng dụng không bằng số method đã được JIT biên dịch. Cũng không nên kết luận JIT “bỏ sót” một method chỉ vì không thấy nó trong compilation log của một cửa sổ ghi ngắn.

## 2. OSR: biên dịch khi vòng lặp đang chạy

On-stack replacement (OSR) cho phép JVM chuyển một frame đang thực thi bằng interpreter hoặc mã ở mức thấp sang mã đã biên dịch tại một điểm tương ứng, thường là điểm quay lại trong vòng lặp.

Ví dụ:

```java
static long calculate(int limit) {
    long result = 0;
    for (int i = 0; i < limit; i++) {
        result += mix(i);
    }
    return result;
}

static int mix(int value) {
    return (value * 31) ^ (value >>> 2);
}
```

Nếu `calculate()` được gọi với một giới hạn lớn, vòng lặp có thể chạy đủ lâu để trở thành nóng ngay trong lần gọi đầu tiên. JVM có thể biên dịch một phiên bản OSR và chuyển frame hiện tại sang mã đó, thay vì chờ method kết thúc rồi mới dùng bản biên dịch ở lần gọi kế tiếp.

Trong `PrintCompilation`, OSR thường được đánh dấu bằng `%` ở dòng biên dịch; cách trình bày chính xác tùy phiên bản. Một method có thể có cả bản OSR và bản entry thông thường. Không nên đếm hai dòng này như hai method Java khác nhau.

## 3. Chuẩn bị workload để quan sát

Log JIT chỉ có ý nghĩa khi gắn với một workload xác định. Trước khi bật chẩn đoán, hãy ghi lại:

- JDK vendor, version, build và kiến trúc CPU.
- JVM đang chạy là HotSpot hay implementation khác.
- Các JVM flags liên quan đến compiler, tiering, code cache và recording.
- Cách ứng dụng được khởi chạy, classpath/module path và container limits.
- Workload, dữ liệu đầu vào, concurrency, thời gian warm-up và cửa sổ đo.
- Trạng thái tải nền, GC, CPU throttling và các giới hạn của môi trường.

Đảm bảo công cụ đang attach đúng PID. `java` trong terminal có thể khác JDK của service; `jcmd` nên đến từ JDK tương thích và chạy với quyền truy cập tiến trình phù hợp.

Kiểm tra runtime:

```bash
java -version
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
```

`VM.command_line` giúp xác nhận các đối số JVM mà tiến trình ghi nhận. Khi cần xem flags hiện hành trên HotSpot:

```bash
jcmd <pid> VM.flags -all
```

Để kiểm tra lệnh chẩn đoán mà chính JVM hỗ trợ:

```bash
jcmd <pid> help
```

Đừng mặc định mọi lệnh hoặc flag HotSpot có mặt trong mọi JDK build.

## 4. `PrintCompilation`: xem các lần biên dịch theo thời gian

`-XX:+PrintCompilation` yêu cầu HotSpot in thông tin khi compiler biên dịch method hoặc OSR entry. Đây là điểm bắt đầu nhanh để biết method nào được biên dịch và ở mức nào.

Chạy ứng dụng với log:

```bash
java -XX:+PrintCompilation -jar app.jar
```

Nếu cần lưu ra file, chuyển stdout/stderr theo shell của môi trường hoặc dùng cơ chế log của service. Hãy lưu cả phần output trước và sau thời điểm workload đạt trạng thái ổn định.

Một dòng minh họa có thể có dạng:

```text
  125   42       3       com.acme.Calc::mix (18 bytes)
  132   57 %     4       com.acme.Calc::calculate @ 8 (44 bytes)
  145   63       4       com.acme.Calc::mix (18 bytes)
```

Các cột và ký hiệu có thể thay đổi theo JDK. Thường có thể đọc:

- **Timestamp/elapsed:** thời điểm tương đối của sự kiện trong tiến trình.
- **Compile ID:** định danh lần biên dịch.
- **Marker:** có thể đánh dấu OSR, method synchronized hoặc trạng thái đặc biệt.
- **Compilation level:** mức tier nếu tiered compilation được dùng.
- **Method:** class, tên method và đôi khi descriptor.
- **Bytecode size / OSR BCI:** kích thước bytecode hoặc bytecode index của điểm OSR.

### 4.1. Dòng biên dịch nói được điều gì?

Nếu thấy một method được biên dịch ở level 3 rồi level 4, có thể suy ra HotSpot đã dùng một mức biên dịch thấp hơn trước khi tạo bản tối ưu hơn. Hãy đối chiếu compile ID và thời điểm để biết đó là các phiên bản biên dịch của cùng method hay các OSR entry khác nhau.

Nếu thấy method chỉ được biên dịch ở level thấp trong thời gian ghi, chưa thể kết luận JVM không bao giờ nâng nó lên level cao. Có thể cửa sổ quan sát kết thúc trước khi đủ profiling, workload không đủ nóng, hoặc compiler/policy không chọn nâng cấp.

### 4.2. `made not entrant` và `made zombie`

Output có thể chứa trạng thái như:

```text
... made not entrant
... made zombie
```

- **Made not entrant:** bản mã máy không còn được chọn cho các lần vào mới. Các frame đang chạy trong bản mã đó có thể vẫn tiếp tục cho đến khi thoát hoặc được xử lý theo cơ chế runtime.
- **Made zombie:** bản mã không còn được dùng bởi frame đang hoạt động và có thể được thu hồi theo cơ chế quản lý code cache.

Một method trở thành not entrant không tự động chứng minh có bug. Có thể JVM đã deoptimize do giả định không còn hợp lệ, thay bản cũ bằng bản mới, thay đổi class hierarchy hoặc quản lý vòng đời mã biên dịch.

### 4.3. Giới hạn của `PrintCompilation`

`PrintCompilation` hữu ích cho timeline nhưng không giải thích đầy đủ vì sao compiler chọn inline một callee, vì sao một nhánh bị loại hoặc vì sao deoptimization xảy ra. Nó cũng không cho biết trực tiếp method đó chiếm bao nhiêu CPU trong workload. Để xem quyết định inline và dữ liệu chi tiết hơn, hãy kết hợp `PrintInlining`, `LogCompilation` hoặc JFR.

## 5. `PrintInlining`: tìm hiểu quyết định inline

Inlining là tối ưu hóa trong đó compiler chèn phần thân của callee vào caller tại điểm gọi. Điều này có thể giảm overhead lời gọi và mở ra các tối ưu tiếp theo như constant folding, dead-code elimination hoặc scalar replacement.

Trên HotSpot, có thể bật:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     -jar app.jar
```

`PrintInlining` thường in quyết định inline ở các điểm gọi trong quá trình biên dịch. Một số thông điệp thường gặp có thể chỉ ra:

- Callee được inline vì điểm gọi đủ nóng hoặc callee đủ nhỏ.
- Callee quá lớn hoặc vượt giới hạn chính sách inline.
- Điểm gọi chưa đủ nóng hoặc chưa có profile phù hợp.
- Điểm gọi đa hình với nhiều kiểu receiver.
- Compiler không inline được vì đặc tính bytecode, exception handling, native method hoặc giới hạn khác.

Thông điệp chính xác phụ thuộc compiler/JDK và không phải một API ổn định. Hãy đọc nó như bằng chứng về quyết định tại lần biên dịch đó, không phải cam kết rằng cùng quyết định sẽ xảy ra ở mọi workload.

### 5.1. Monomorphic, polymorphic và megamorphic call site

Một call site có thể có một kiểu receiver thường gặp (monomorphic), một số ít kiểu (polymorphic), hoặc nhiều kiểu đa dạng (megamorphic). Khi profile cho thấy một kiểu receiver áp đảo, JIT có thể speculative inline implementation đó và thêm guard để kiểm tra giả định.

Ví dụ:

```java
interface PriceRule {
    long price(long base);
}

final class RegularRule implements PriceRule {
    public long price(long base) {
        return base;
    }
}

static long total(PriceRule rule, long base) {
    return rule.price(base);
}
```

Nếu call site trong workload chủ yếu nhận `RegularRule`, compiler có thể inline `RegularRule.price()` sau khi đặt guard hoặc dùng giả định class hierarchy phù hợp. Nếu sau đó nhiều implementation khác xuất hiện, giả định có thể không còn đúng và mã đã tối ưu có thể bị deoptimize hoặc biên dịch lại với profile mới.

### 5.2. Không inline không đồng nghĩa với chậm

Inlining có thể giúp tối ưu nhưng không phải lúc nào cũng có lợi. Inline quá nhiều làm tăng kích thước mã máy, gây áp lực code cache và instruction cache. Một method nhỏ nhưng ít được gọi có thể không đáng inline. Đừng ép inline hoặc ngăn inline chỉ dựa trên một dòng log; cần đo bằng benchmark đại diện.

## 6. `LogCompilation`: lưu chi tiết quá trình biên dịch

`-XX:+LogCompilation` yêu cầu HotSpot ghi log chi tiết hơn về hoạt động compiler, thường ở định dạng XML. Có thể chỉ định file:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=hotspot-compilation.xml \
     -jar app.jar
```

Log có thể chứa thông tin về:

- Yêu cầu biên dịch, compile ID và compiler level.
- Method, bytecode và OSR entry.
- Profile hoặc dữ liệu liên quan đến quyết định tối ưu.
- Các nhánh inline và lý do compiler chấp nhận/từ chối.
- Uncommon traps, deoptimization và các giả định runtime.
- Thời gian hoặc trạng thái của các phase biên dịch, tùy phiên bản.

Định dạng log là chi tiết triển khai HotSpot, không phải định dạng chuẩn của JVMS. File có thể lớn và có thể làm tăng overhead hoặc I/O. Hãy giới hạn thời gian ghi, lưu vào đĩa đủ dung lượng và tránh bật liên tục trên production nếu chưa đánh giá tác động.

### 6.1. Phân tích bằng JITWatch

JITWatch là công cụ bên ngoài OpenJDK giúp phân tích HotSpot compilation log và liên hệ bytecode với quyết định inline/biên dịch. Nó không phải thành phần bắt buộc của JDK và cần phiên bản tương thích với định dạng log.

Quy trình khái quát:

1. Thu thập `hotspot-compilation.xml` từ một workload có thể tái hiện.
2. Nạp log vào JITWatch.
3. Chọn class/method cần điều tra.
4. Đối chiếu bytecode, compile level, inline tree và các lần biên dịch lại.
5. Kiểm tra giả định runtime hoặc lý do từ chối inline tại call site.
6. So sánh với CPU samples và latency của cùng workload.

Không xem một quyết định inline riêng lẻ là bằng chứng hiệu năng. Cần xác định method đó có nằm trên đường nóng hay không và thay đổi có làm cải thiện kết quả đo hay không.

## 7. Java Flight Recorder quan sát JIT trong bối cảnh runtime

Java Flight Recorder (JFR) ghi lại sự kiện runtime theo thời gian. So với compilation log tập trung vào compiler, JFR giúp liên hệ compilation với CPU samples, thread activity, GC, allocation, lock contention và các sự kiện khác trong cùng một recording.

Các sự kiện JFR liên quan đến compiler có thể gồm:

| Event | Nội dung có thể quan sát |
|---|---|
| `jdk.Compilation` | Một lần biên dịch method, compiler, compile level, trạng thái thành công và thông tin thời gian/size nếu runtime cung cấp. |
| `jdk.CompilerPhase` | Thông tin về phase của compiler; mức chi tiết tùy cấu hình và phiên bản. |
| `jdk.CompilerInlining` | Một số bản runtime có event mô tả quyết định inline hoặc thông tin callee/caller. |
| `jdk.Deoptimization` | Sự kiện deoptimization và thông tin reason/action khi được ghi. |
| `jdk.CodeCacheFull` | Dấu hiệu code cache hết hoặc không còn đủ chỗ cho hoạt động biên dịch. |
| `jdk.SweepCodeCache` / `jdk.CodeCacheStatistics` | Thông tin sweep hoặc trạng thái code cache nếu runtime cung cấp. |

Tên event, field và cấu hình mặc định có thể khác theo JDK vendor/build. Không phải mọi event đều bật trong mọi recording profile. Dùng `jfr metadata` trên file hoặc kiểm tra event list của runtime để xác nhận event có sẵn.

### 7.1. Bắt đầu recording từ tiến trình đang chạy

Với JDK có JFR và quyền attach phù hợp:

```bash
jcmd <pid> JFR.start name=jit-observe settings=profile duration=90s filename=jit-observe.jfr
```

Kiểm tra recording:

```bash
jcmd <pid> JFR.check
```

Nếu không dùng duration, có thể dừng thủ công:

```bash
jcmd <pid> JFR.stop name=jit-observe filename=jit-observe.jfr
```

Tùy chọn và khả năng của JFR thay đổi theo JDK. Hãy chạy `jcmd <pid> help JFR.start` hoặc `jcmd <pid> help JFR.stop` trên đúng runtime để xác nhận cú pháp. Với tiến trình mới, có thể khởi động recording từ command line:

```bash
java -XX:StartFlightRecording=filename=jit-observe.jfr,settings=profile,dumponexit=true -jar app.jar
```

`profile` thường ghi nhiều dữ liệu hơn `default`; recording vẫn có overhead và có thể chứa thông tin nhạy cảm như class/method names, stack traces hoặc dữ liệu môi trường. Cần tuân theo chính sách lưu trữ và truy cập dữ liệu của hệ thống.

### 7.2. Đọc recording

Tóm tắt file:

```bash
jfr summary jit-observe.jfr
```

In một số event compiler nếu có:

```bash
jfr print --events jdk.Compilation,jdk.Deoptimization,jdk.CodeCacheFull jit-observe.jfr
```

Nếu muốn xem thêm event phase hoặc inlining, kiểm tra metadata trước:

```bash
jfr metadata jit-observe.jfr
```

Sau đó chỉ định event thực sự có trong recording/runtime. `jfr print` không thể hiển thị một event chưa được ghi hoặc không tồn tại trong JDK đang dùng.

### 7.3. Bắt đầu từ JFR profile hay custom configuration?

`settings=profile` là điểm bắt đầu thuận tiện để thu thập nhiều sự kiện phục vụ phân tích hiệu năng. Nếu cần tập trung vào JIT, có thể tạo hoặc điều chỉnh JFC configuration để bật event compiler cụ thể, đặt threshold phù hợp và bật stack trace nếu event hỗ trợ.

Không nên bật tất cả event ở mức chi tiết cao một cách mặc định. Event quá dày có thể tạo file lớn và ảnh hưởng đến workload. Ghi đủ dữ liệu để trả lời câu hỏi cụ thể, rồi lặp lại với cấu hình chi tiết hơn nếu cần.

## 8. Phân biệt compilation event với execution sample

Hai loại dữ liệu thường bị nhầm:

- **Compilation event:** cho biết compiler đã biên dịch một method hoặc OSR entry.
- **Execution sample:** cho biết một thread đang ở method/stack nào tại thời điểm lấy mẫu.

Một method có thể được biên dịch nhưng gần như không chạy sau đó. Một method có thể chiếm nhiều CPU nhưng chưa được biên dịch ở mức tối ưu trong cửa sổ quan sát. Một compilation event cũng không cho biết method đó nhanh hơn bao nhiêu.

Khi đọc JFR, hãy kết hợp:

1. `jdk.Compilation` để biết method nào được biên dịch và ở level nào.
2. CPU/execution samples để biết code nào tiêu tốn CPU.
3. Deoptimization và compiler events để biết mã tối ưu có bị mất hiệu lực hay không.
4. GC, allocation, thread park và lock events để loại trừ các nguyên nhân khác.
5. Latency/throughput metrics của ứng dụng để xác nhận tác động thực tế.

## 9. Deoptimization: khi mã tối ưu không còn phù hợp

JIT có thể tối ưu dựa trên giả định được hỗ trợ bởi profile hoặc class hierarchy. Khi runtime phát hiện giả định không còn đúng, JVM có thể deoptimize: rời mã máy tối ưu và quay lại interpreter hoặc mức thực thi khác, sau đó có thể profiling và biên dịch lại.

Các tình huống thường gặp:

- Một call site từng monomorphic nay nhận thêm kiểu receiver.
- Class hierarchy thay đổi vì một class mới được nạp, làm giả định về kiểu không còn đúng.
- Một nhánh hiếm xảy ra, dù trước đó compiler đã tối ưu dựa trên nhánh thường gặp.
- Guard/speculation liên quan đến null, kiểu, range hoặc điều kiện runtime thất bại.
- Uncommon path được thực thi và cần quay lại đường xử lý tổng quát.

Trong JFR hoặc compilation log, reason/action có thể cho biết nhóm nguyên nhân. Tên reason là chi tiết HotSpot và có thể khác theo JDK. Hãy xem deoptimization cùng stack trace, compile ID, method, call site và thời điểm workload thay đổi.

### 9.1. Deoptimization không nhất thiết là lỗi ứng dụng

Deoptimization là cơ chế bảo toàn ngữ nghĩa khi giả định tối ưu không còn đúng. Một vài sự kiện deoptimization có thể hoàn toàn bình thường. Điều đáng điều tra là tần suất, thời điểm và tác động: một đường nóng liên tục deoptimize rồi compile lại có thể gây CPU overhead hoặc latency biến động.

### 9.2. Tìm vòng lặp compile/deoptimize

Khi một method liên tục được biên dịch lại:

- Đối chiếu compile ID và compile level theo timeline.
- Tìm deoptimization/uncommon trap ở cùng method hoặc call site.
- Xác định workload có thay đổi kiểu receiver hoặc phân bố dữ liệu không.
- Kiểm tra class loading có làm thay đổi class hierarchy assumptions không.
- Kiểm tra có nhiều phiên bản class/loader hoặc agent instrumentation tham gia không.
- So sánh CPU, throughput và tail latency trước/sau sự kiện.

Đừng chỉ tăng threshold hoặc tắt tiered compilation để làm log “yên”. Trước tiên cần hiểu giả định nào bị invalidated và nó có thực sự gây vấn đề đo được hay không.

## 10. Code cache và compiler queue

Mã máy do JIT sinh ra được lưu trong code cache. Code cache có giới hạn; khi áp lực tăng, JVM phải quản lý các nmethod cũ, sweep hoặc từ chối/giảm hoạt động biên dịch trong một số tình huống.

Các dấu hiệu cần chú ý:

- Event hoặc log báo code cache gần đầy/đầy.
- Số lượng compiled methods tăng nhanh.
- Nhiều method chuyển sang not entrant hoặc bị sweep.
- Compilation bị trì hoãn hoặc không tiếp tục như kỳ vọng.
- Hiệu năng giảm sau thời gian chạy dài dù heap không có áp lực rõ ràng.

Trên HotSpot, có thể kiểm tra code cache bằng `jcmd` nếu lệnh có sẵn:

```bash
jcmd <pid> Compiler.codecache
jcmd <pid> Compiler.codelist
```

Để xem các lệnh thực sự được runtime hỗ trợ:

```bash
jcmd <pid> help Compiler
```

Compiler queue phản ánh công việc biên dịch đang chờ. Nếu queue tích tụ, method nóng có thể chưa được biên dịch kịp; điều này có thể làm kéo dài giai đoạn warm-up hoặc khiến ứng dụng chạy lâu hơn ở tier thấp. Tên lệnh chẩn đoán queue có thể khác theo build; kiểm tra `jcmd <pid> help` trước khi dùng.

### 10.1. Kiểm tra code cache flags

Có thể xem flags hiện hành:

```bash
jcmd <pid> VM.flags -all
```

Một số flag HotSpot liên quan có thể gồm `ReservedCodeCacheSize`, `InitialCodeCacheSize`, `UseCodeCacheFlushing` và `TieredCompilation`. Giá trị, loại flag và khả năng thay đổi phụ thuộc JDK. Đừng điều chỉnh kích thước code cache trước khi có bằng chứng nó là nút thắt.

### 10.2. Không nhầm code cache với Java heap

Code cache là vùng native memory do JVM quản lý, không phải object heap. Tăng `-Xmx` không trực tiếp tăng code cache. Khi container gần giới hạn memory, cần tính cả heap, Metaspace, code cache, thread stacks và các native allocations khác.

## 11. Các công cụ chẩn đoán JIT khác

### 11.1. `jcmd`

`jcmd` là công cụ attach để gửi diagnostic commands đến một JVM đang chạy. Các lệnh hữu ích có thể gồm:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> Compiler.codecache
jcmd <pid> Compiler.codelist
jcmd <pid> Compiler.queue
```

Không phải mọi JDK đều cung cấp tất cả các lệnh trên. Luôn kiểm tra:

```bash
jcmd <pid> help
```

Các lệnh này cung cấp snapshot tại thời điểm truy vấn, không thay thế timeline liên tục của JFR hoặc compilation log.

### 11.2. `PrintTieredEvents`

Một số HotSpot build cung cấp `-XX:+PrintTieredEvents` để in thông tin về các sự kiện liên quan đến tiered compilation. Đây là output chẩn đoán chi tiết và có thể rất lớn. Chỉ dùng khi cần điều tra quyết định chuyển tier và đã kiểm tra flag trên đúng runtime.

### 11.3. `PrintAssembly` và disassembler

Nếu cần xem mã máy đã sinh, HotSpot có thể hỗ trợ `-XX:+PrintAssembly` trong các build có disassembler phù hợp, thường là thư viện `hsdis`. Đây là mức phân tích thấp, output phụ thuộc CPU, compiler và build. Không bắt đầu bằng assembly khi chưa biết method nóng hoặc compile ID; trước tiên dùng JFR/compilation log để thu hẹp phạm vi.

### 11.4. Compiler directives

HotSpot có cơ chế compiler directives để điều chỉnh hành vi biên dịch cho method cụ thể trong một số tình huống. Đây là công cụ nâng cao, có thể thay đổi hành vi runtime và làm kết quả benchmark khó so sánh. Chỉ dùng khi đã có giả thuyết, ghi rõ directives và so sánh với cấu hình mặc định.

## 12. Quy trình điều tra quyết định biên dịch

Một quy trình có thể lặp lại:

1. **Đặt câu hỏi cụ thể.** Ví dụ: “Vì sao method X không lên C2?”, “Vì sao call site Y không inline?” hoặc “Vì sao có nhiều deoptimization sau khi plugin được nạp?”.
2. **Xác nhận runtime.** Ghi JDK vendor/build, VM mode, flags, PID và compiler configuration.
3. **Tạo workload đại diện.** Dùng cùng dữ liệu, concurrency và nhịp request; xác định giai đoạn warm-up và steady state.
4. **Bắt timeline tổng quan.** Dùng `PrintCompilation` hoặc JFR để tìm method, compile level, OSR và thời điểm.
5. **Thu thập chi tiết có mục tiêu.** Nếu cần inline tree, dùng `PrintInlining`/`LogCompilation`; nếu cần correlation, dùng JFR events.
6. **Kiểm tra trạng thái compiler.** Dùng `jcmd` để xem queue, code cache và flags nếu runtime hỗ trợ.
7. **Đối chiếu execution.** So sánh compilation với CPU samples, GC, allocation, thread activity và metrics ứng dụng.
8. **Đưa ra giả thuyết.** Ví dụ: call site đa hình làm mất inline; code cache pressure trì hoãn compilation; hoặc workload chưa đủ nóng.
9. **Thử một thay đổi có kiểm soát.** Thay đổi workload, dữ liệu hoặc một flag có mục đích; giữ các điều kiện khác cố định.
10. **Đo lại.** So sánh latency, throughput, CPU, warm-up duration và độ ổn định, không chỉ so số dòng compilation log.

## 13. Ví dụ thực hành: quan sát một method nóng

Tạo chương trình nhỏ:

```java
public class JitObservation {
    static long calculate(int limit) {
        long result = 0;
        for (int i = 0; i < limit; i++) {
            result += mix(i);
        }
        return result;
    }

    static int mix(int value) {
        return (value * 31) ^ (value >>> 2);
    }

    public static void main(String[] args) {
        long checksum = 0;
        for (int round = 0; round < 200; round++) {
            checksum += calculate(100_000);
        }
        System.out.println(checksum);
    }
}
```

Biên dịch:

```bash
javac JitObservation.java
```

### Bước 1: Xem timeline compilation

```bash
java -XX:+PrintCompilation JitObservation
```

Tìm các dòng của `calculate` và `mix`. Quan sát compile level, compile ID và dấu OSR nếu có. Không giả định output phải khớp từng dòng giữa các JDK hoặc máy khác nhau.

### Bước 2: Xem inline decision

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     JitObservation
```

Tìm call site `calculate -> mix`. Nếu `mix` được inline, compiler có thể tối ưu thêm biểu thức trong vòng lặp. Nếu không inline, đọc lý do log đưa ra và kiểm tra kích thước/profile/compile tier.

### Bước 3: Lưu compilation log

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=jit-observation.xml \
     JitObservation
```

Mở log bằng JITWatch nếu có. Đối chiếu compile ID và inline tree với output `PrintCompilation`.

### Bước 4: Thu JFR

```bash
java -XX:StartFlightRecording=filename=jit-observation.jfr,settings=profile,dumponexit=true \
     JitObservation
```

Sau khi chạy:

```bash
jfr summary jit-observation.jfr
jfr print --events jdk.Compilation,jdk.Deoptimization jit-observation.jfr
```

Nếu event không có trong recording, kiểm tra `jfr metadata` và cấu hình event của runtime. Đối chiếu compilation timeline với CPU samples và thời gian thực thi của chương trình.

### Bước 5: So sánh warm-up và steady state

Chạy lại với dữ liệu và số vòng khác nhau. Ghi thời gian từng batch để thấy giai đoạn đầu và giai đoạn ổn định. Chương trình demo giúp quan sát cơ chế nhưng không phải benchmark chuẩn; phép đo có thể chịu ảnh hưởng bởi process startup, JIT, GC, CPU frequency và hệ thống nền.

Với benchmark hiệu năng nghiêm túc, dùng JMH để quản lý warm-up iterations, measurement iterations, forks và dead-code elimination. Tránh tự viết vòng lặp đo thời gian rồi kết luận từ một lần chạy.

## 14. Đọc một số tình huống thường gặp

| Quan sát | Giả thuyết cần kiểm tra | Bằng chứng bổ sung |
|---|---|---|
| Method chỉ xuất hiện ở level thấp | Chưa đủ nóng, profile chưa đủ, tiered policy hoặc compiler không nâng cấp. | Workload duration, compile log, tiered events, compiler queue. |
| Method có OSR compile nhưng không có entry compile tương ứng | Vòng lặp nóng trong một invocation dài; method có thể chưa được gọi lại đủ nhiều. | Dấu OSR, bytecode index, số lần gọi và timeline. |
| Callee không inline | Quá lớn, call site đa hình, chưa đủ nóng hoặc compiler constraint. | `PrintInlining`, `LogCompilation`, receiver profile. |
| Method liên tục not entrant/deoptimize | Giả định speculative bị invalidated hoặc bản compile bị thay thế. | Deoptimization reason, class loading, compile IDs và workload changes. |
| Compilation queue tăng | Compiler không xử lý kịp yêu cầu hoặc có burst compilation. | Queue snapshot, compiler threads, CPU saturation và warm-up. |
| Code cache gần đầy | Quá nhiều mã biên dịch hoặc cache pressure. | `Compiler.codecache`, `jdk.CodeCacheFull`, flags và compiled method count. |
| CPU cao trong compiler threads | JIT đang biên dịch nhiều hoặc tối ưu phức tạp. | JFR thread samples, compilation events, compiler phase durations. |
| Startup chậm nhưng steady state tốt | Warm-up/compilation cost hoặc class loading ban đầu. | JFR startup recording, compilation timeline, class loading và GC. |

Đây là các giả thuyết điều tra, không phải kết luận tự động. Luôn đối chiếu với metrics ứng dụng và điều kiện môi trường.

## 15. Các lỗi diễn giải thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Method được biên dịch nghĩa là method đang tốn CPU. | Compilation event chỉ cho biết biên dịch; cần execution samples để biết method có nóng hay không. |
| Không thấy method trong log nghĩa là JVM không biên dịch nó. | Có thể log bắt đầu muộn, kết thúc sớm, output bị lọc hoặc runtime dùng compiler khác. |
| Level 4 luôn tốt hơn trong mọi tình huống. | Level cao thường tối ưu mạnh hơn nhưng có chi phí compile, code size và assumptions; cần đo. |
| `made not entrant` là lỗi ứng dụng. | Nó là trạng thái quản lý nmethod; cần xem lý do, tần suất và tác động. |
| Mọi deoptimization đều là bất thường. | Deoptimization là cơ chế hợp lệ; chỉ đáng lo khi tần suất hoặc chi phí ảnh hưởng workload. |
| Inlining luôn làm nhanh hơn. | Inline quá mức có thể tăng code size và áp lực instruction/code cache. |
| JFR ghi mọi quyết định compiler mặc định. | Event và field phụ thuộc JDK, profile và cấu hình recording. |
| `PrintCompilation` giải thích vì sao inline thất bại. | Dùng `PrintInlining` hoặc `LogCompilation` để xem chi tiết hơn. |
| Tăng `-Xmx` giải quyết code cache full. | Code cache là vùng khác Java heap; cần kiểm tra cấu hình và trạng thái code cache. |
| Một lần benchmark là đủ để đánh giá thay đổi JIT. | Cần warm-up, nhiều forks/iterations và workload đại diện; JMH phù hợp cho benchmark JVM. |

## 16. Checklist thu thập bằng chứng JIT

Trước khi kết luận về một quyết định biên dịch, hãy kiểm tra:

1. Đúng PID, JDK vendor/build và HotSpot/VM implementation chưa?
2. Đã lưu command line và flags thực tế chưa?
3. Workload có tái hiện đường code cần quan sát không?
4. Recording bao phủ cả warm-up lẫn steady state chưa?
5. `PrintCompilation` có compile ID, tier và OSR marker cần thiết không?
6. Đã dùng `PrintInlining`/`LogCompilation` khi câu hỏi liên quan đến inline chưa?
7. JFR có event compiler/deoptimization cần thiết và đúng khoảng thời gian không?
8. Đã kiểm tra `jcmd` compiler queue/code cache nếu nghi ngờ áp lực compiler chưa?
9. Đã phân biệt compilation events với CPU samples và application metrics chưa?
10. Có baseline và lần đo lại với một thay đổi duy nhất chưa?

## 17. Tự kiểm tra

**Tình huống 1:** `PrintCompilation` cho thấy một method có dòng OSR. Điều đó nói lên điều gì?

**Gợi ý:** JVM đã biên dịch một entry để chuyển frame đang chạy, thường tại vòng lặp nóng, sang mã đã biên dịch. Đây không nhất thiết là bản entry thông thường của method.

**Tình huống 2:** `PrintCompilation` cho thấy method đã compile level 4. Có thể kết luận method đó chiếm phần lớn CPU không?

**Gợi ý:** Không. Cần CPU/execution samples hoặc profiler để xác định mức sử dụng thực tế.

**Tình huống 3:** `PrintInlining` báo callee quá lớn. Có nên ép inline ngay không?

**Gợi ý:** Không. Kiểm tra call site có nóng và quan trọng không, đo tác động code size/CPU, rồi mới cân nhắc directive.

**Tình huống 4:** Một method bị deoptimize sau khi plugin class mới được nạp. Giả thuyết nào cần kiểm tra?

**Gợi ý:** JIT có thể đã dựa trên class hierarchy hoặc kiểu receiver trước đó; việc nạp class mới có thể invalidated một giả định speculative.

**Tình huống 5:** JFR có `jdk.Compilation` nhưng không có `jdk.CompilerInlining`. Điều đó có nghĩa không có inlining?

**Gợi ý:** Không. Event inlining có thể không được hỗ trợ hoặc không được bật trong recording; kiểm tra metadata, settings và dùng `PrintInlining`/`LogCompilation` khi cần.

**Tình huống 6:** Code cache báo đầy trong khi Java heap còn nhiều chỗ. Vì sao?

**Gợi ý:** Code cache là vùng native memory riêng cho mã máy JIT, không phải một phần của Java heap.

**Tình huống 7:** Tăng thời gian warm-up làm benchmark nhanh hơn. Có thể kết luận ứng dụng production sẽ nhanh hơn tương ứng không?

**Gợi ý:** Không. Cần workload, fork, concurrency, môi trường và thời gian sống của tiến trình giống production; JMH giúp đo có kiểm soát.

## Kết luận

Quyết định JIT cần được đọc như một chuỗi sự kiện theo thời gian: method trở nên nóng, được đưa vào compiler, có thể được inline và tối ưu, rồi có thể bị deoptimize hoặc thay thế khi giả định runtime đổi khác. `PrintCompilation` cho timeline, `PrintInlining` và `LogCompilation` giải thích sâu hơn về compiler, JFR đặt các sự kiện đó trong bối cảnh CPU/GC/thread, còn `jcmd` cung cấp snapshot về queue, flags và code cache. Chỉ khi ghép các nguồn này với workload và metrics ứng dụng mới có thể kết luận một quyết định biên dịch có ảnh hưởng thực tế đến hiệu năng hay không.
