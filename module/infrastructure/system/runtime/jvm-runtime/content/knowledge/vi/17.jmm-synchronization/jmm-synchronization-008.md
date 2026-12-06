# Khóa trong HotSpot và thay đổi triển khai theo phiên bản

Từ góc nhìn Java, `synchronized` có một hợp đồng ngữ nghĩa ổn định: tại một thời điểm chỉ một thread sở hữu monitor của cùng object; monitor có tính tái nhập; thao tác unlock tạo quan hệ happens-before với lần lock thành công tiếp theo trên cùng monitor. Tuy nhiên, cách HotSpot hiện thực hợp đồng đó đã thay đổi qua nhiều phiên bản JDK.

Trong HotSpot, khóa không phải lúc nào cũng là một cấu trúc monitor đầy đủ được cấp phát ngay khi chương trình đi vào `synchronized`. JVM có thể dùng đường khóa nhẹ cho trường hợp không tranh chấp, rồi chuyển sang monitor được inflate khi cần quản lý contention, wait/notify hoặc trạng thái phức tạp hơn. Cách mã hóa trạng thái khóa trong object header và cấu trúc theo dõi khóa của thread cũng đã thay đổi.

Bài học này phân biệt **ngữ nghĩa monitor của Java** với **cơ chế locking nội bộ của HotSpot**, giải thích biased locking, legacy stack locking, lightweight locking, monitor inflation và những thay đổi quan trọng từ JDK 15 đến JDK 24. Đây là kiến thức triển khai HotSpot; các JVM khác có thể dùng cơ chế khác mà vẫn tuân thủ cùng đặc tả Java.

## 1. Hợp đồng khóa của Java không phụ thuộc cách HotSpot hiện thực

Mỗi object Java có thể được dùng làm monitor. Một thread đi vào vùng `synchronized` phải sở hữu monitor tương ứng; khi rời vùng đó, monitor được giải phóng, kể cả khi thoát do exception.

~~~java
final class Inventory {
    private final Object lock = new Object();
    private int quantity;

    void add(int amount) {
        synchronized (lock) {
            quantity += amount;
        }
    }

    int currentQuantity() {
        synchronized (lock) {
            return quantity;
        }
    }
}
~~~

Hai method dùng cùng object lock nên các thao tác đọc/ghi quantity được tuần tự hóa theo monitor đó. Nếu chúng dùng hai object lock khác nhau, hai vùng synchronized không loại trừ lẫn nhau.

### 1.1. Những bảo đảm ngữ nghĩa cần giữ

- **Mutual exclusion:** tại một thời điểm, chỉ một thread sở hữu monitor của một object.
- **Reentrancy:** thread đang sở hữu monitor có thể vào lại vùng synchronized khác dùng cùng monitor. JVM theo dõi số lần vào lồng nhau và chỉ giải phóng monitor sau lần thoát tương ứng cuối cùng.
- **Visibility:** thao tác unlock monitor happens-before mọi lần lock thành công tiếp theo trên cùng monitor theo Java Memory Model.
- **Exception safety:** monitor được giải phóng khi luồng điều khiển rời synchronized block hoặc method, kể cả do exception.
- **Wait/notify:** thread sở hữu monitor mới được gọi `wait`, `notify` hoặc `notifyAll` trên object đó. `wait` tạm nhả monitor và phải lấy lại monitor trước khi trở về.

Các bảo đảm này không thay đổi khi HotSpot đổi thuật toán khóa từ biased locking sang lightweight locking. Tối ưu hóa có thể thay cách thực hiện nhưng không được làm thay đổi kết quả mà chương trình Java quan sát được.

### 1.2. Bytecode thể hiện synchronized như thế nào?

Với synchronized block, compiler thường sinh các instruction `monitorenter` và `monitorexit`. Compiler cũng phải tạo đường exception để bảo đảm monitor được thoát nếu code trong block ném exception.

~~~java
void update() {
    synchronized (lock) {
        state++;
    }
}
~~~

Với synchronized instance method hoặc static method, class file thường đánh dấu method bằng cờ `ACC_SYNCHRONIZED`. JVM tự thực hiện việc lấy và nhả monitor khi method được gọi và kết thúc.

Dùng `javap` để xem class file:

~~~shell
javac -g -d out src/com/example/Inventory.java
javap -classpath out -c -p -v com.example.Inventory
~~~

Bytecode cho biết chương trình có dùng monitor, nhưng không cho biết HotSpot sẽ chọn fast path, inflate monitor hay dùng dạng lightweight lock nào ở runtime. Đó là quyết định của JVM theo phiên bản, cấu hình và trạng thái thực thi.

## 2. HotSpot quản lý trạng thái khóa ở đâu?

HotSpot cần biết object đang không bị khóa, đang được khóa theo đường nhẹ hay đã gắn với một monitor đầy đủ. Một phần thông tin trạng thái có thể được mã hóa trong **mark word** của object header; phần khác nằm trong cấu trúc nội bộ gắn với thread hoặc monitor.

Ở mức khái niệm, có thể hình dung ba tình trạng:

~~~text
Object chưa khóa
    |
    | thread vào synchronized
    v
Khóa nhẹ / fast-locked
    |
    | contention hoặc cần trạng thái monitor đầy đủ
    v
Monitor được inflate (ObjectMonitor)
    |
    | hết owner và không còn cần monitor
    v
Có thể deflate theo chính sách JVM
~~~

Sơ đồ chỉ mô tả các trạng thái logic thường gặp. Chi tiết mã hóa, đường chuyển trạng thái và thời điểm inflate/deflate thay đổi theo locking mode và phiên bản HotSpot.

### 2.1. Mark word

Trong nhiều cấu hình HotSpot, mark word là một phần của object header. Nó có thể chứa hoặc mã hóa thông tin như:

- Trạng thái khóa.
- Identity hash code khi đã được tạo.
- Tuổi object phục vụ một số collector generational.
- Thông tin liên quan biased locking trong các phiên bản từng hỗ trợ cơ chế đó.
- Trạng thái hoặc tham chiếu liên quan tới monitor đã inflate, tùy locking mode và layout.

Không nên coi một sơ đồ bit của mark word là API ổn định. Bố cục object header phụ thuộc kiến trúc, compressed class pointers, collector, locking mode và phiên bản HotSpot. Các dự án thay đổi object header như compact object headers cũng khiến việc suy luận dựa trên offset cố định càng không phù hợp.

### 2.2. ObjectMonitor

Khi cần monitor đầy đủ, HotSpot có thể **inflate** trạng thái khóa của object thành một cấu trúc nội bộ thường gọi là `ObjectMonitor`. Cấu trúc này quản lý owner, số lần tái nhập và các thread chờ hoặc cạnh tranh monitor.

Một monitor được inflate có thể cần cho các tình huống như:

- Có nhiều thread tranh chấp cùng monitor.
- Thread gọi `Object.wait()`, cần đưa vào wait set và tạm nhả monitor.
- Runtime cần một biểu diễn monitor ổn định cho thao tác hoặc trạng thái phức tạp.
- Một số tương tác với identity hash code hoặc các yêu cầu runtime khác khiến đường khóa nhẹ không còn phù hợp.

Không phải mọi lần vào synchronized đều tạo ObjectMonitor. HotSpot cố gắng giữ trường hợp không tranh chấp trên đường nhanh khi có thể.

## 3. Đường khóa nhẹ và legacy stack locking

Trước lightweight locking mới, HotSpot dùng cơ chế thường được gọi là **stack locking** hoặc legacy lightweight locking cho nhiều trường hợp không tranh chấp. Ý tưởng là lưu một bản sao header đã dịch chuyển (displaced header) trong lock record trên stack của thread, rồi cập nhật mark word của object để liên kết với lock record đó.

Ở mức khái niệm:

1. Thread tạo hoặc dùng lock record trong stack frame.
2. Thread đọc mark word hiện tại của object.
3. Nếu object đang ở trạng thái trung lập phù hợp, thread dùng thao tác compare-and-set để đặt trạng thái khóa và liên kết với lock record.
4. Khi thoát synchronized, thread khôi phục header đã lưu theo giao thức tương ứng.
5. Nếu đường nhanh thất bại do contention hoặc trạng thái không phù hợp, runtime có thể đi qua slow path và inflate monitor.

Cơ chế này giảm chi phí so với việc luôn tạo monitor đầy đủ, nhưng việc dùng mark word để trỏ tới lock record trên stack làm object header phải biểu diễn thêm trạng thái khóa và quan hệ với thread.

### 3.1. Tái nhập trong legacy locking

Java cho phép synchronized lồng nhau trên cùng object. HotSpot phải nhận diện thread hiện tại đã sở hữu lock để không tự chặn chính nó. Cơ chế legacy cần theo dõi các lần vào lồng nhau và khôi phục trạng thái đúng khi thoát.

Điều này là chi tiết implementation. Từ góc nhìn Java, điều quan trọng là monitor tái nhập: nếu một method synchronized gọi method synchronized khác trên cùng receiver, lời gọi thứ hai vẫn tiếp tục trong cùng thread.

~~~java
final class ReentrantExample {
    synchronized void outer() {
        inner();
    }

    synchronized void inner() {
        // Cùng thread vào lại monitor của this.
    }
}
~~~

Không cần tự thêm một lock khác chỉ để tránh reentrancy; chính ngữ nghĩa monitor đã hỗ trợ tình huống này.

## 4. Biased locking: tối ưu cho object thường được một thread khóa

HotSpot từng có **biased locking** để tối ưu các object thường xuyên được khóa bởi cùng một thread và ít hoặc không có contention. Thay vì thực hiện thao tác khóa thông thường mỗi lần, object có thể được bias về một thread. Các lần vào lại của thread đó có thể đi qua đường rất rẻ.

Cơ chế này có lợi trong một số workload cũ, đặc biệt khi nhiều thư viện dùng synchronized cho cấu trúc dữ liệu thường chỉ được một thread truy cập. Nhưng biased locking cũng có chi phí quản lý bias, revocation và rebiasing khi object bắt đầu được dùng bởi thread khác.

### 4.1. Bias, revoke và rebias

Có thể hình dung:

- Object được bias về thread A.
- Thread A tiếp tục khóa object đó mà không cần đi qua cùng đường CAS như một lần khóa thông thường.
- Nếu thread B cần khóa object, JVM phải xử lý việc bias không còn phù hợp.
- Runtime có thể revoke bias của object hoặc áp dụng chính sách rebias/revoke cho nhóm object dựa trên hành vi quan sát.

Việc thu hồi bias có thể cần phối hợp với trạng thái thread và runtime, vì vậy không phải lúc nào cũng rẻ. Nếu workload có nhiều thread dùng cùng object hoặc object đổi owner thường xuyên, lợi ích của biased locking giảm.

### 4.2. Thay đổi qua JDK 15 và JDK 18

| Phiên bản | Thay đổi liên quan biased locking |
|---|---|
| Các JDK trước 15 | HotSpot có biased locking; trong nhiều cấu hình nó được bật mặc định sau giai đoạn startup delay |
| JDK 15 | JEP 374 tắt biased locking theo mặc định và deprecate các cờ liên quan |
| JDK 15–17 | Một số cờ cũ vẫn có thể được nhận diện để phục vụ migration/thử nghiệm, nhưng không nên dựa vào cơ chế này cho cấu hình mới |
| JDK 18 | Các tùy chọn biased-locking liên quan bị obsolete; JVM cảnh báo khi dùng và bỏ qua chúng |

Từ JDK 15, không nên thêm `-XX:+UseBiasedLocking` như một tuning mặc định. Từ JDK 18, các cờ biased-locking bị obsolete và không còn là cách hợp lệ để bật lại hành vi cũ. Hãy xem release notes của đúng vendor/JDK nếu một ứng dụng cũ vẫn truyền các cờ này.

Lý do thay đổi không phải vì semantics của synchronized đã đổi. Đây là quyết định triển khai nhằm giảm độ phức tạp và chi phí của một tối ưu hóa không còn đem lại lợi ích đủ rộng trên workload hiện đại.

## 5. Lightweight locking mới trong HotSpot

HotSpot giới thiệu một cơ chế khóa nhanh thay thế legacy stack locking từ JDK 21. Cơ chế này thường được gọi là **lightweight locking** và dùng một cấu trúc **LockStack** gắn với thread để theo dõi object mà thread đang giữ khóa nhẹ.

Khác biệt cốt lõi so với legacy stack locking:

- Legacy stack locking đặt một tham chiếu tới lock record trên stack vào mark word.
- Lightweight locking mới đánh dấu trạng thái fast-locked trong header bằng thao tác CAS, đồng thời ghi tham chiếu object vào LockStack của thread.
- Khi mở khóa, runtime dùng trạng thái object và LockStack để xác nhận, xử lý reentrancy và cập nhật trạng thái.
- Nếu đường khóa nhẹ không thể xử lý tình huống, runtime đi qua slow path và có thể inflate monitor.

Đây vẫn là chi tiết HotSpot. Không được giả định JVM khác dùng LockStack hoặc có cùng định dạng mark word.

### 5.1. Vì sao đổi sang LockStack?

Legacy stack locking dùng object header để lưu liên kết tới lock record trên stack. Cách này làm mark word phải thay đổi theo địa chỉ stack và làm tăng độ phức tạp của các thao tác khác cũng cần dùng header.

Lightweight locking mới giữ thông tin sở hữu khóa ở cấu trúc theo thread, còn header chủ yếu biểu diễn trạng thái fast-locked. Điều này giúp đơn giản hóa một số tương tác của object header và hỗ trợ các hướng phát triển runtime khác.

Mô tả này là mô hình khái niệm; implementation thực tế còn có CAS, retry, kiểm tra trạng thái, xử lý monitor inflation và các tối ưu phụ thuộc kiến trúc.

### 5.2. LockStack không phải Java stack

LockStack là cấu trúc nội bộ HotSpot theo thread để theo dõi các object đang được lightweight-locked. Nó không phải local variable array, operand stack hoặc call stack Java được mô tả trong JVMS.

Cũng không phải API `ThreadLocal` mà ứng dụng có thể truy cập. Ứng dụng không nên dựa vào kích thước, bố cục hoặc nội dung LockStack như một hợp đồng tương thích.

## 6. Mốc thay đổi LockingMode từ JDK 21 đến JDK 24

Trong các bản HotSpot có hỗ trợ, cờ `-XX:LockingMode` cho phép chọn cách hiện thực monitor. Các giá trị lịch sử liên quan gồm:

| Giá trị | Tên mode | Ý nghĩa |
|---:|---|---|
| 0 | `LM_MONITOR` | Dùng monitor đầy đủ làm đường chính, không phải lightweight fast path |
| 1 | `LM_LEGACY` | Cơ chế legacy stack locking |
| 2 | `LM_LIGHTWEIGHT` | Cơ chế lightweight locking mới với LockStack |

Lịch sử mặc định trên HotSpot:

| JDK | Trạng thái |
|---|---|
| JDK 21 | Lightweight locking được đưa vào dưới dạng cơ chế thay thế; `LM_LEGACY` vẫn là mặc định |
| JDK 22 | Có thể chọn lightweight locking bằng `-XX:LockingMode=2` trên build hỗ trợ; legacy vẫn là mặc định |
| JDK 23 | Mặc định chuyển từ `LM_LEGACY` sang `LM_LIGHTWEIGHT` |
| JDK 24 | `LockingMode`, `LM_LEGACY` và `LM_MONITOR` bị deprecate; lightweight locking là hướng triển khai mặc định và được dự kiến là mode duy nhất trong tương lai |

Đây là lịch sử của HotSpot, không phải cam kết về mọi vendor hoặc mọi bản backport. Một bản JDK phân phối có thể backport thay đổi hoặc có cờ khác. Luôn kiểm tra giá trị thực tế của runtime đang chạy.

### 6.1. Kiểm tra locking mode

Trên HotSpot, có thể kiểm tra cờ:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Hoặc với tiến trình đang chạy:

~~~shell
jcmd <pid> VM.flags -all
~~~

Tìm `LockingMode` nếu runtime cung cấp cờ này. Trong các bản mới, cờ hoặc mode cũ có thể bị deprecated, obsolete hoặc không còn được hỗ trợ. Không đưa `-XX:LockingMode=1` vào cấu hình dài hạn chỉ vì muốn khôi phục legacy behavior trên một bản JDK thử nghiệm.

Nếu cần so sánh hai implementation, hãy thực hiện trong môi trường benchmark tách biệt, dùng đúng build hỗ trợ cả hai mode và ghi rõ JDK, CPU, collector, workload cùng cờ. Không áp dụng kết quả từ JDK 21 trực tiếp cho JDK 24.

## 7. Monitor inflation và deflation

Khóa nhẹ phù hợp với trường hợp uncontended hoặc trạng thái đơn giản. Khi nhiều thread tranh cùng monitor, hoặc cần wait set, HotSpot có thể **inflate** object thành ObjectMonitor.

Một mô hình đơn giản:

~~~mermaid
flowchart TD
    A["Thread vào synchronized"] --> B{"Khóa nhẹ thành công?"}
    B -- "Có" --> C["Giữ lightweight lock"]
    C --> D["Thoát synchronized"]
    D --> E["Mở khóa fast path"]
    B -- "Không" --> F["Slow path"]
    F --> G{"Có thể retry/spin?"}
    G -- "Có" --> B
    G -- "Không" --> H["Inflate ObjectMonitor"]
    H --> I["Quản lý owner và thread cạnh tranh"]
    I --> J["Monitor được nhả"]
    J --> K["Có thể deflate khi đủ điều kiện"]
~~~

Inflation là cách chuyển sang cấu trúc monitor đầy đủ để xử lý trạng thái phức tạp. Nó không có nghĩa chương trình đã deadlock hoặc có lỗi. Một monitor có thể được inflate rồi tiếp tục hoạt động bình thường.

### 7.1. Contention

Contention xuất hiện khi thread cần monitor nhưng monitor đang do thread khác sở hữu. Thread chờ có thể bị block hoặc được runtime quản lý theo chính sách nội bộ.

Một thread ở trạng thái `BLOCKED` trong thread dump thường đang chờ vào monitor. Nếu thấy nhiều thread cùng chờ một object, hãy tìm owner và stack của owner để xác định critical section nào giữ khóa lâu.

Không phải mọi lần monitor được inflate đều dẫn đến thời gian chờ dài. Một số đường runtime có thể inflate vì cần cấu trúc monitor đầy đủ ngay cả khi contention không kéo dài.

### 7.2. wait/notify cần monitor đầy đủ

`Object.wait()` đặt thread vào wait set của monitor và tạm giải phóng monitor. Khi được notify hoặc thức dậy theo một nguyên nhân khác, thread phải cạnh tranh lại và lấy monitor trước khi `wait` trở về.

~~~java
final class JobSignal {
    private boolean ready;

    synchronized void awaitReady() throws InterruptedException {
        while (!ready) {
            wait();
        }
    }

    synchronized void markReady() {
        ready = true;
        notifyAll();
    }
}
~~~

Luôn kiểm tra predicate trong vòng `while`, vì wait có thể thức dậy giả hoặc một thread khác có thể thay đổi điều kiện trước khi thread này lấy lại monitor. Việc dùng wait/notify không nên được suy ra từ fast-lock path đơn giản; runtime cần quản lý wait set và trạng thái monitor tương ứng.

### 7.3. Deflation

Sau khi monitor không còn cần thiết, HotSpot có thể deflate monitor và trả object về trạng thái khóa nhẹ hoặc trạng thái không khóa theo implementation. Deflation có thể được thực hiện theo chính sách runtime và thời điểm an toàn.

Không nên giả định monitor sẽ deflate ngay khi synchronized block kết thúc. Nếu quan sát số monitor inflated ở một thời điểm, đó là snapshot của trạng thái runtime, không nhất thiết là số lock đang bị contention tại đúng thời điểm đó.

## 8. JIT có thể loại bỏ hoặc gộp khóa

Ngoài cơ chế locking trong runtime, JIT compiler có thể tối ưu các synchronized operation khi chứng minh được điều đó vẫn bảo toàn semantics.

### 8.1. Lock elimination

Nếu object chỉ được dùng trong phạm vi một thread và không escape, JIT có thể chứng minh không có thread khác truy cập monitor đó. Trong trường hợp phù hợp, compiler có thể loại bỏ lock/unlock không cần thiết.

~~~java
static int compute(int value) {
    StringBuilder builder = new StringBuilder();

    synchronized (builder) {
        builder.append(value);
        builder.append(':');
    }

    return builder.length();
}
~~~

Nếu builder không thoát khỏi method và JIT chứng minh không thể được thread khác quan sát, lock có thể bị loại bỏ. Đây là ví dụ minh họa khả năng tối ưu, không bảo đảm mọi compiler hoặc mọi lần chạy sẽ loại bỏ khóa.

### 8.2. Lock coarsening

Nếu cùng một object được khóa trong các vùng liền kề và không có điểm cần quan sát việc nhả khóa ở giữa, JIT có thể gộp các vùng đó để giảm số lần lock/unlock.

Tối ưu này có thể giảm overhead nhưng cũng làm critical section dài hơn. Compiler chỉ được áp dụng khi bảo toàn ngữ nghĩa đồng bộ và thứ tự quan sát được của chương trình.

### 8.3. Không nên tự thay đổi code để ép JIT

Không thêm synchronized vô nghĩa để “giúp JIT tối ưu”, cũng không xóa synchronized chỉ vì benchmark nhỏ cho thấy lock nhanh. Hãy thiết kế đúng tính nguyên tử, visibility và invariant trước; JIT có thể tối ưu khi chứng minh được đường thực thi an toàn.

## 9. JDK 24 và virtual threads: synchronized không còn pin carrier trong trường hợp monitor thông thường

Khi virtual threads được giới thiệu trong JDK 21, một giới hạn quan trọng là virtual thread có thể bị **pin** vào carrier platform thread nếu thực hiện blocking operation trong synchronized block/method. Carrier bị giữ lại trong thời gian chờ, làm giảm số carrier có thể chạy virtual thread khác.

JEP 491 được tích hợp trong JDK 24 và thay đổi cách HotSpot đồng bộ để virtual thread có thể unmount khi block trong synchronized construct. Khi virtual thread nhả CPU trong lúc chờ monitor hoặc chờ thao tác phù hợp, carrier có thể được dùng cho virtual thread khác.

| Phiên bản | Hành vi liên quan synchronized và virtual thread |
|---|---|
| JDK 21–23 | Blocking khi đang giữ monitor hoặc chờ vào synchronized có thể pin virtual thread vào carrier |
| JDK 24 trở lên | JEP 491 loại bỏ phần lớn pinning do Java monitor; virtual thread có thể unmount trong các trường hợp monitor được hỗ trợ |

Điều này **không** loại bỏ monitor contention. Nếu thread A giữ monitor trong lúc gọi network, thread B vẫn phải chờ cùng monitor. JEP 491 giúp carrier không bị giữ chỉ vì virtual thread bị block trong monitor, nhưng không làm critical section ngắn hơn và không tăng khả năng nhiều thread cùng vào vùng synchronized.

### 9.1. Pinning còn lại

JDK 24 loại bỏ vấn đề pinning gắn với Java monitor theo JEP 491, nhưng không có nghĩa mọi blocking operation đều có thể unmount virtual thread. Native/foreign call và một số đường I/O hoặc runtime đặc thù vẫn có thể giữ carrier tùy phiên bản và nền tảng.

Khi điều tra virtual thread, hãy dùng JFR event và tài liệu của JDK mục tiêu thay vì tiếp tục áp dụng máy móc lời khuyên trước JDK 24 rằng mọi blocking operation trong synchronized đều pin carrier.

### 9.2. Có cần thay synchronized bằng ReentrantLock sau JDK 24?

Không cần thay hàng loạt. Trên JDK 24, synchronized vẫn giữ ngữ nghĩa monitor quen thuộc và không còn gây loại pinning monitor đã được JEP 491 xử lý.

ReentrantLock vẫn có giá trị khi cần timeout khi lấy lock, nhiều Condition, fairness tùy chọn, hoặc khả năng lock/unlock linh hoạt ngoài cấu trúc lexical. Chọn abstraction theo yêu cầu đồng bộ và khả năng đọc hiểu; không chọn chỉ dựa trên một giả định cũ về virtual-thread pinning.

## 10. Dùng synchronized đúng cách bất kể locking mode

Một số nguyên tắc thiết kế vẫn quan trọng trên mọi phiên bản:

- Dùng private final lock object nếu không cần monitor của chính instance.
- Không khóa trên String literal, object wrapper hoặc object công khai mà code bên ngoài có thể lấy được.
- Giữ critical section ngắn và tránh gọi network, database hoặc callback không kiểm soát khi đang giữ monitor.
- Dùng cùng một monitor cho dữ liệu cần được bảo vệ bởi cùng invariant.
- Dùng `while` quanh `wait()` và cập nhật predicate trong cùng giao thức monitor.
- Không dùng `Thread.sleep()` bên trong synchronized để chờ điều kiện; sleep không nhả monitor.
- Không giả định `volatile` thay thế được mutual exclusion khi có read-modify-write hoặc invariant nhiều field.
- Không giữ lock trong khi gọi code bên ngoài nếu có thể tạo lock-order cycle hoặc callback quay ngược vào object.

Ví dụ không nên khóa trên String literal:

~~~java
synchronized ("inventory") {
    // Code có thể tranh cùng monitor với thành phần khác cũng dùng literal này.
}
~~~

String literal có thể được chia sẻ/intern, nên code không liên quan có thể vô tình dùng cùng object làm monitor. Dùng lock riêng:

~~~java
private final Object inventoryLock = new Object();

void updateInventory() {
    synchronized (inventoryLock) {
        // Cập nhật trạng thái được bảo vệ.
    }
}
~~~

## 11. Chẩn đoán monitor contention trong HotSpot

Khi ứng dụng chậm, cần phân biệt monitor contention với CPU bottleneck, I/O chậm, GC pause và lock khác trong thư viện concurrent.

### 11.1. Thread dump

Lấy thread dump:

~~~shell
jcmd <pid> Thread.print -l
~~~

Tìm:

- Thread ở trạng thái `BLOCKED`.
- Dòng `waiting to lock` hoặc `locked`.
- Object monitor mà nhiều thread đang chờ.
- Stack của thread sở hữu lock.
- Critical section giữ monitor quá lâu hoặc gọi dependency bên ngoài.

Một thread ở `WAITING` hoặc `TIMED_WAITING` không tự động là monitor contention. Nó có thể đang park trong queue, chờ condition hoặc ngủ theo timeout.

### 11.2. Java Flight Recorder

JFR có thể ghi nhận sự kiện liên quan monitor, tùy JDK và recording settings:

- `jdk.JavaMonitorEnter`: thời gian chờ để vào monitor khi event được ghi.
- `jdk.JavaMonitorWait`: hoạt động chờ qua `Object.wait()`.
- Thread CPU load và execution samples để đối chiếu thời gian CPU.
- Virtual-thread pinning event trên các phiên bản có hỗ trợ.

Tạo recording:

~~~shell
jcmd <pid> JFR.start name=monitor-diagnosis settings=profile duration=120s filename=monitor-diagnosis.jfr
~~~

Sau khi hoàn tất:

~~~shell
jfr summary monitor-diagnosis.jfr
jfr metadata monitor-diagnosis.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait monitor-diagnosis.jfr
~~~

Tên event và việc chúng có được bật hay không phụ thuộc phiên bản JDK và settings. Hãy kiểm tra metadata trước khi giả định file recording có đầy đủ sự kiện. JFR thường ghi sự kiện monitor contention theo ngưỡng hoặc cấu hình; không phải mọi lần vào synchronized nhanh đều tạo event.

### 11.3. Unified logging

HotSpot có thể cung cấp log liên quan monitor inflation/deflation:

~~~shell
java -Xlog:monitorinflation=info -jar service.jar
~~~

Nếu cần chi tiết hơn, có thể thử mức debug hoặc trace trong môi trường kiểm soát:

~~~shell
java -Xlog:monitorinflation=debug -jar service.jar
~~~

Mức log và thông điệp có thể thay đổi theo JDK. Trace có thể tạo output lớn và ảnh hưởng phép đo. Chỉ bật trong khoảng điều tra ngắn và so sánh với trạng thái mặc định.

### 11.4. Kiểm tra cờ runtime

~~~shell
jcmd <pid> VM.flags -all
java -XX:+PrintFlagsFinal -version
~~~

Các cờ như `LockingMode` có thể chỉ tồn tại hoặc có ý nghĩa trên một số bản HotSpot. Trên JDK mới, mode cũ có thể deprecated hoặc obsolete. Đừng giả định một cờ có mặt trên mọi JVM chỉ vì nó xuất hiện trong tài liệu của một phiên bản cụ thể.

## 12. Ví dụ điều tra: nhiều request chờ cùng một monitor

Giả sử một service có method:

~~~java
final class ReportCache {
    private final Object lock = new Object();
    private Report cached;

    Report getReport() {
        synchronized (lock) {
            if (cached == null) {
                cached = loadFromRemoteService();
            }
            return cached;
        }
    }
}
~~~

Nếu `loadFromRemoteService()` mất vài giây, mọi thread khác cần lock đều phải chờ. JDK 24 có thể giúp virtual thread đang chờ monitor nhả carrier, nhưng các request vẫn bị tuần tự hóa bởi cùng lock.

Một hướng điều tra:

1. Lấy thread dump khi latency tăng và xác định thread đang giữ monitor.
2. Kiểm tra stack của owner xem có đang chờ network hoặc database trong synchronized không.
3. Dùng JFR để đo monitor enter duration và thời gian I/O trong cùng khoảng.
4. Xác định có thể tải dữ liệu bên ngoài lock hay không.
5. Nếu cần tránh nhiều thread cùng tải, dùng trạng thái in-flight hoặc Future để phối hợp một lần tải, rồi publish kết quả bằng cơ chế đồng bộ rõ ràng.
6. Benchmark lại throughput, p95/p99 và số lần tải trùng lặp.

Một cấu trúc có thể tách I/O khỏi critical section:

~~~java
final class ReportCache {
    private final Object lock = new Object();
    private Report cached;

    Report getReport() {
        synchronized (lock) {
            if (cached != null) {
                return cached;
            }
        }

        Report loaded = loadFromRemoteService();

        synchronized (lock) {
            if (cached == null) {
                cached = loaded;
            }
            return cached;
        }
    }

    private Report loadFromRemoteService() {
        // I/O nằm ngoài monitor.
        return new Report();
    }
}
~~~

Ví dụ này tránh giữ monitor trong lúc I/O, nhưng có thể cho phép nhiều thread cùng tải report đồng thời. Nếu việc tải trùng lặp không chấp nhận được, cần một giao thức single-flight hoặc cache loader. Tối ưu lock phải giữ đúng semantics nghiệp vụ, không chỉ làm thời gian giữ monitor ngắn hơn.

## 13. So sánh synchronized và ReentrantLock

| Tiêu chí | synchronized | ReentrantLock |
|---|---|---|
| Ngữ nghĩa mutual exclusion | Monitor của object | Lock object riêng |
| Reentrant | Có | Có |
| Unlock | Tự động khi thoát block/method | Phải gọi unlock trong finally |
| Timeout khi lấy lock | Không có API timeout trực tiếp | Có `tryLock(timeout, unit)` |
| Chờ có thể interrupt khi lấy lock | Chờ vào monitor không có API interruptible tương đương | `lockInterruptibly()` |
| Nhiều condition | Mỗi monitor có wait set của nó | Có thể tạo nhiều Condition |
| Fairness tùy chọn | Không có tùy chọn fairness | Có constructor hỗ trợ fairness |
| Tối ưu JIT/HotSpot | JVM nhận biết monitor semantics trực tiếp | Có tối ưu riêng trong thư viện/JIT, nhưng cấu trúc khác |

Không có quy tắc rằng ReentrantLock luôn nhanh hơn synchronized. HotSpot tối ưu monitor không tranh chấp rất tốt; ReentrantLock cung cấp nhiều tính năng điều khiển hơn nhưng có thêm trạng thái và protocol. Hãy chọn theo yêu cầu đồng bộ trước, sau đó benchmark trên workload thực tế.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| synchronized luôn tạo ObjectMonitor ngay khi vào block | HotSpot có thể dùng đường khóa nhẹ và chỉ inflate khi cần |
| Mark word có bố cục cố định trên mọi JDK | Header và trạng thái khóa phụ thuộc phiên bản, kiến trúc, cờ và implementation |
| Biased locking vẫn là mặc định trên JDK mới | JDK 15 tắt mặc định/deprecate; JDK 18 obsolete các cờ liên quan |
| Lightweight locking mới giống legacy stack locking | Cơ chế mới dùng LockStack theo thread thay cho việc đặt stack lock-record pointer vào mark word |
| JDK 23 thay đổi ngữ nghĩa synchronized | JDK 23 đổi mặc định implementation sang LM_LIGHTWEIGHT, không đổi semantics |
| Monitor inflation đồng nghĩa deadlock | Inflation là chuyển sang cấu trúc monitor đầy đủ, có thể xảy ra trong vận hành bình thường |
| JDK 24 làm synchronized không còn contention | JEP 491 xử lý pinning của virtual thread do monitor, không bỏ mutual exclusion |
| Sau JDK 24 không còn bất kỳ pinning nào | Native/foreign call và một số đường runtime vẫn có thể pin tùy JDK/platform |
| ReentrantLock luôn nhanh hơn synchronized | Hiệu năng phụ thuộc workload, contention, compiler và yêu cầu API |
| Thread ở BLOCKED luôn là nguyên nhân gốc | Cần tìm owner và stack đang giữ monitor để biết critical section nào tạo chờ |

## 15. Quy trình kiểm tra khóa khi nâng cấp JDK

Khi nâng cấp từ JDK cũ sang JDK mới, đặc biệt từ JDK 8/11/17 sang JDK 21/23/24, hãy kiểm tra:

1. **Ghi lại runtime chính xác:** vendor, version, build, kiến trúc, collector và cờ JVM.
2. **Kiểm tra cờ cũ:** loại bỏ các cờ biased-locking đã deprecated/obsolete; kiểm tra `LockingMode` nếu có.
3. **Đo workload đại diện:** throughput, p95/p99, CPU và thời gian chờ monitor.
4. **Thu thread dump/JFR:** xác định monitor nào có contention và thread nào giữ khóa.
5. **So sánh cùng điều kiện:** cùng dữ liệu, tải, CPU quota, heap và thời gian warmup.
6. **Kiểm tra virtual threads:** nếu dùng JDK 21–23, xác định blocking trong synchronized có pin carrier hay không; trên JDK 24+, xác minh phần pinning monitor đã được xử lý nhưng vẫn kiểm tra native/foreign call.
7. **Đọc release notes của vendor:** không giả định mọi bản phân phối có cùng backport hoặc cùng cờ.
8. **Không tuning theo một snapshot:** lấy nhiều recording hoặc thread dump và kiểm tra xu hướng.
9. **Giữ semantics:** không thay đổi lock object, phạm vi critical section hoặc thứ tự truy cập chỉ để khớp một implementation cũ.

## 16. Ghi nhớ

- Java quy định semantics của monitor; HotSpot được tự do thay đổi cơ chế nội bộ miễn bảo toàn semantics.
- `synchronized` cung cấp mutual exclusion, reentrancy, visibility và happens-before.
- HotSpot có thể dùng mark word, lock record, LockStack và ObjectMonitor tùy locking mode.
- Legacy stack locking dùng lock record trên stack và liên kết trạng thái object qua mark word.
- Biased locking từng tối ưu object chủ yếu được một thread khóa; JDK 15 tắt mặc định/deprecate, JDK 18 obsolete các cờ liên quan.
- Lightweight locking mới xuất hiện trong HotSpot từ JDK 21; JDK 23 chuyển mặc định sang `LM_LIGHTWEIGHT`.
- JDK 24 deprecate `LockingMode` cùng các mode legacy/monitor cũ và định hướng dùng lightweight locking.
- Monitor inflation chuyển object sang cấu trúc ObjectMonitor khi cần contention hoặc wait/notify; inflation không tự động là lỗi.
- JIT có thể loại bỏ hoặc gộp một số khóa khi chứng minh được điều đó an toàn.
- JEP 491 trong JDK 24 cho phép virtual thread block trong synchronized mà không giữ carrier theo cơ chế pinning monitor cũ; monitor contention vẫn tồn tại.
- Dùng thread dump, JFR, unified logging và VM.flags để phân tích trên đúng JDK.
- Không thay synchronized hàng loạt hoặc chỉnh cờ locking chỉ dựa trên một giả định về hiệu năng.

Khi một service có nhiều thread chờ monitor, hãy tìm object lock và thread owner trước khi thay đổi cơ chế khóa. Khi nâng cấp JDK, phân biệt thay đổi implementation của HotSpot với semantics Java sẽ giúp đánh giá đúng tác động của biased locking, lightweight locking, inflation và virtual threads.

## Tài liệu phiên bản tham khảo

- JEP 374 — Disable and Deprecate Biased Locking: https://openjdk.org/jeps/374
- JDK 15 Release Notes — Disabled Biased-locking and Deprecated Biased-locking Flags: https://www.oracle.com/java/technologies/javase/15-relnote-issues.html
- JDK 18 Release Notes — Obsoleted Biased-Locking options: https://www.oracle.com/java/technologies/javase/18-relnote-issues.html
- JDK 23 Release Notes — Change LockingMode Default from LM_LEGACY to LM_LIGHTWEIGHT: https://www.oracle.com/java/technologies/javase/23-relnote-issues.html
- JDK 24 Release Notes — Deprecate LockingMode and legacy modes: https://www.oracle.com/java/technologies/javase/24-relnote-issues.html
- JEP 491 — Synchronize Virtual Threads without Pinning: https://openjdk.org/jeps/491

