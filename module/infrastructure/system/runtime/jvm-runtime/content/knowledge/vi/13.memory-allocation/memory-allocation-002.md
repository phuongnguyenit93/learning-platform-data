# Thread-Local Allocation Buffer và cấp phát theo con trỏ tăng dần

Trong một ứng dụng Java nhiều luồng, việc tạo object diễn ra liên tục. Nếu mỗi lần cấp phát đều phải tranh quyền trên một con trỏ heap dùng chung, chi phí đồng bộ có thể trở thành nút thắt. HotSpot giảm chi phí này bằng **Thread-Local Allocation Buffer (TLAB)**: mỗi Java thread được cấp một vùng nhỏ trong heap để tự cấp phát object bằng thao tác tăng con trỏ.

Cơ chế cấp phát nhanh bên trong TLAB thường dựa trên **bump pointer**. JVM giữ vị trí đầu vùng còn trống, kiểm tra object mới có vừa vùng hay không, rồi dịch con trỏ lên theo kích thước object đã căn chỉnh. Đường đi nhanh này thường chỉ cần vài phép kiểm tra và phép toán, không phải lấy khóa hoặc cập nhật một con trỏ cấp phát dùng chung cho mọi thread.

TLAB là chi tiết triển khai của HotSpot, không phải yêu cầu bắt buộc của Java Language Specification hay JVMS. Hiểu cơ chế này giúp giải thích vì sao tạo object nhỏ thường rẻ, vì sao nhiều thread có thể cấp phát với ít tranh chấp, và vì sao TLAB refill hoặc cấp phát ngoài TLAB vẫn có chi phí riêng.

## 1. Cấp phát object trong heap

Khi mã Java thực hiện:

~~~java
Order order = new Order(42);
~~~

JVM cần tìm một vùng nhớ đủ lớn cho object, thiết lập header và trạng thái field mặc định, sau đó chạy constructor. Kích thước cần cấp phát phụ thuộc vào object layout: header, instance field, dữ liệu array nếu có và padding theo alignment.

Đặc tả Java bảo đảm field của object có giá trị mặc định trước khi chương trình sử dụng chúng. Với HotSpot, cơ chế cấp phát phải bảo đảm vùng nhớ được khởi tạo đúng yêu cầu; chiến lược zeroing và cách kết hợp với TLAB là chi tiết triển khai.

Một cách nhìn tổng quát:

~~~mermaid
flowchart TD
    A["Bytecode new / đường cấp phát của JIT"] --> B["Tính kích thước object đã căn chỉnh"]
    B --> C{"Có vùng cấp phát nhanh?"}
    C -- "Có TLAB và còn chỗ" --> D["Cấp phát bằng bump pointer"]
    C -- "Không" --> E["Slow path"]
    E --> F{"Có thể refill TLAB?"}
    F -- "Có" --> G["Lấy TLAB mới từ heap"]
    G --> D
    F -- "Không hoặc object không phù hợp" --> H["Cấp phát ngoài TLAB / xử lý GC"]
    D --> I["Thiết lập header và field mặc định"]
    H --> I
    I --> J["Chạy constructor và tiếp tục chương trình"]
~~~

Đây là luồng khái niệm. Thứ tự chi tiết giữa zeroing, thiết lập header và các bước runtime có thể được tối ưu hoặc thay đổi theo collector, compiler và phiên bản JVM.

## 2. Bump-pointer allocation là gì?

Bump pointer là kỹ thuật cấp phát tuyến tính trong một vùng nhớ liên tục. JVM theo dõi ba vị trí khái niệm:

- **start:** đầu vùng được cấp phát cho allocator.
- **top:** vị trí bắt đầu của phần chưa sử dụng.
- **end:** giới hạn vùng được phép cấp phát.

Khi cần một object có kích thước đã căn chỉnh là size, allocator kiểm tra còn đủ chỗ hay không. Nếu còn, vùng từ top tới top + size được dành cho object mới và top được tăng lên.

Pseudocode đơn giản:

~~~text
allocate(size):
    alignedSize = alignUp(size, objectAlignment)

    if alignedSize <= end - top:
        objectAddress = top
        top = top + alignedSize
        initialize(objectAddress, alignedSize)
        return objectAddress

    return slowPath(alignedSize)
~~~

Trong code thực tế, JVM cần kiểm tra tràn số, xử lý giới hạn vùng, thiết lập object header và phối hợp với GC. Pseudocode chỉ thể hiện nguyên lý: cấp phát bằng cách tiến con trỏ thay vì tìm một block trống bất kỳ.

### 2.1. Vì sao bump pointer nhanh?

Với một vùng đã được dành riêng cho thread, đường cấp phát thông thường có thể gồm:

1. Tính hoặc lấy kích thước object.
2. Căn chỉnh kích thước theo quy tắc heap.
3. Kiểm tra top còn nhỏ hơn giới hạn vùng đủ xa hay không.
4. Ghi địa chỉ bắt đầu object và tăng top.
5. Thiết lập trạng thái object cần thiết.

Không cần tìm kiếm danh sách block trống và không cần mọi thread cùng cập nhật một con trỏ toàn cục. Đây là một lý do cấp phát object nhỏ trong Java thường rẻ hơn điều người đọc suy ra từ việc tạo một object ở mức source code.

Bump pointer không tự nó bảo đảm không có chi phí đồng bộ trong mọi tình huống. Khi hết vùng, refill hoặc cấp phát trên slow path có thể phải phối hợp với heap allocator và GC.

### 2.2. Căn chỉnh kích thước trước khi tăng con trỏ

Nếu object cần 21 byte nhưng alignment là 8 byte, vùng cấp phát có thể cần được làm tròn lên 24 byte. Khoảng chênh lệch là padding và không thể dùng cho object tiếp theo theo cách cấp phát tuyến tính thông thường.

Công thức khái niệm:

~~~text
alignedSize = ceil(objectSize / alignment) * alignment
~~~

Kích thước object thực tế phụ thuộc header, field layout, compressed references, array length và implementation. Không nên dùng một con số header cố định để tính chính xác cho mọi JDK.

## 3. TLAB là gì và hoạt động ra sao?

TLAB là một vùng cấp phát nhỏ được HotSpot dành riêng cho một Java thread. Trong các collector generational như Serial, Parallel và G1, TLAB thường được lấy từ vùng Eden của young generation.

Mỗi thread có con trỏ cấp phát riêng bên trong TLAB. Khi thread tạo object phù hợp và TLAB còn đủ chỗ, thread có thể cấp phát object mà không cần tranh chấp con trỏ Eden dùng chung.

~~~text
Eden
+----------------------------------------------------------------+
| TLAB của thread A | TLAB của thread B | TLAB của thread C | ... |
+----------------------------------------------------------------+

TLAB của thread B
+------------------------------------------------+
| Object 1 | Object 2 | Object 3 | vùng còn trống |
+------------------------------------------------+
                                      ^
                                      top
~~~

TLAB không phải một heap riêng và cũng không phải một object Java thuộc lớp ThreadLocal. Nó là vùng nhớ heap mà JVM quản lý như bộ đệm cấp phát của thread. Tên “Thread-Local” mô tả quyền sử dụng vùng cấp phát, không phải API java.lang.ThreadLocal.

### 3.1. Đường cấp phát nhanh trong TLAB

Giả sử thread B đang có TLAB với top và end:

1. Thread yêu cầu tạo object.
2. JVM hoặc mã JIT xác định kích thước object.
3. Đường fast path kiểm tra vùng còn đủ chỗ.
4. Nếu đủ, địa chỉ top được dùng cho object mới.
5. top tiến lên một khoảng bằng kích thước đã căn chỉnh.
6. JVM hoàn tất khởi tạo object và chạy constructor.

Các thread khác không dùng con trỏ top của thread B. Đây là điểm làm giảm contention khi nhiều thread cùng tạo object nhỏ.

### 3.2. TLAB không làm object trở thành thread-local

Object được cấp phát trong TLAB không mặc nhiên chỉ được thread đó sử dụng. Sau khi tạo, ứng dụng có thể:

- Trả object về caller.
- Lưu object vào field dùng chung.
- Đưa object vào queue hoặc collection.
- Gửi object sang thread khác.

TLAB chỉ là cơ chế cấp phát ban đầu. Quy tắc visibility, safe publication và đồng bộ khi chia sẻ object vẫn tuân theo Java Memory Model. Không thể bỏ synchronized hoặc volatile chỉ vì object được tạo từ TLAB.

## 4. TLAB refill và slow path

TLAB có kích thước hữu hạn. Khi top tiến gần end, object tiếp theo có thể không còn vừa vùng hiện tại. JVM cần chuyển sang slow path.

Một số hành động có thể xảy ra:

- Retire TLAB hiện tại.
- Yêu cầu một TLAB mới từ vùng heap phù hợp.
- Cập nhật thống kê refill và phần dung lượng không dùng hết.
- Nếu không thể cấp TLAB mới, thử cấp phát qua đường dùng chung hoặc kích hoạt xử lý GC.
- Nếu heap không thể đáp ứng, có thể phát sinh OutOfMemoryError.

Luồng khái niệm:

~~~mermaid
flowchart TD
    A["Yêu cầu cấp phát"] --> B{"Object vừa TLAB hiện tại?"}
    B -- "Có" --> C["Bump pointer fast path"]
    B -- "Không" --> D["TLAB refill slow path"]
    D --> E["Retire TLAB cũ"]
    E --> F{"Heap có thể cấp TLAB mới?"}
    F -- "Có" --> G["Thiết lập TLAB mới"]
    G --> C
    F -- "Không" --> H["Thử shared allocation / GC"]
    H --> I{"Cấp phát thành công?"}
    I -- "Có" --> J["Tiếp tục thực thi"]
    I -- "Không" --> K["OutOfMemoryError"]
~~~

Một số chi tiết như thời điểm GC, chính sách refill, kích thước TLAB và đường cấp phát ngoài TLAB phụ thuộc collector cùng phiên bản HotSpot.

### 4.1. Phần cuối TLAB chưa sử dụng

Khi TLAB được retire, phần từ top tới end có thể chưa được sử dụng. Phần này là một dạng waste của TLAB. JVM cần quản lý vùng này sao cho heap vẫn có thể được GC và các thành phần runtime duyệt an toàn.

Nếu refill quá thường xuyên với TLAB nhỏ, chi phí slow path tăng. Nếu TLAB quá lớn so với tốc độ cấp phát của thread, phần cuối có thể bị bỏ phí khi thread ngừng cấp phát hoặc kết thúc. HotSpot sử dụng chính sách sizing và các giới hạn waste để cân bằng hai phía.

Không nên cộng tổng kích thước TLAB đã cấp rồi coi toàn bộ là object sống. TLAB là vùng heap dành cho cấp phát; một phần có thể chưa được dùng làm object.

### 4.2. Thread kết thúc

Khi thread kết thúc hoặc ngừng dùng TLAB, JVM cần retire buffer và quản lý phần còn lại. TLAB không tồn tại như một vùng bộ nhớ độc lập mãi mãi sau khi thread kết thúc; vùng heap đó vẫn thuộc vòng đời quản lý của collector.

## 5. Cấp phát ngoài TLAB

Không phải mọi object đều được cấp phát trong TLAB. Một object có thể đi qua đường cấp phát ngoài TLAB khi:

- Object quá lớn so với giới hạn hoặc chính sách TLAB hiện tại.
- TLAB không thể refill tại thời điểm yêu cầu.
- Runtime hoặc collector chọn một đường cấp phát đặc biệt.
- Một số loại allocation có yêu cầu xử lý riêng.

Trong đường ngoài TLAB, HotSpot có thể dùng allocator chia sẻ hoặc đường cấp phát đặc thù của collector. Đường này có thể có chi phí phối hợp cao hơn fast path, nhưng không có nghĩa mọi object ngoài TLAB đều là lỗi hoặc luôn gây GC.

Với collector G1, các object rất lớn so với region có thể được xử lý như **humongous objects** và cấp phát vào một hoặc nhiều humongous regions. Ngưỡng và chi tiết quản lý phụ thuộc kích thước region cùng quy tắc của G1. Đây là đường riêng của collector, không nên suy rộng thành hành vi của mọi JVM.

### 5.1. TLAB và PLAB khác nhau

Hai thuật ngữ dễ nhầm:

| Cơ chế | Ai sử dụng? | Mục đích |
|---|---|---|
| TLAB (Thread-Local Allocation Buffer) | Java application thread / mutator | Cấp phát object mới trong lúc ứng dụng chạy |
| PLAB (Promotion-Local Allocation Buffer) | GC worker trong collector có hỗ trợ | Cấp phát object được sao chép hoặc promote trong quá trình GC |

Cả hai đều có thể dùng ý tưởng bump pointer trong một vùng được dành riêng, nhưng phục vụ các giai đoạn khác nhau. TLAB giảm contention khi ứng dụng tạo object; PLAB giúp các GC worker cấp phát object di chuyển hiệu quả hơn.

## 6. TLAB và Eden trong generational GC

Trong các collector generational, phần lớn object mới thường được cấp phát trong young generation, đặc biệt là Eden. TLAB thường được cắt ra từ vùng Eden để mỗi thread có một buffer riêng.

~~~text
Young generation
+------------------------------------------------------------+
|                         Eden                               |
| +----------------+ +----------------+ +----------------+   |
| | TLAB thread A  | | TLAB thread B  | | shared area     |   |
| +----------------+ +----------------+ +----------------+   |
|                                                            |
| Survivor spaces (collector-dependent layout)              |
+------------------------------------------------------------+
~~~

Khi Eden hoặc vùng cấp phát không còn đủ chỗ, GC có thể được kích hoạt. Trong young collection, object sống sót có thể được sao chép sang survivor region/space hoặc được promote tùy collector và tuổi object.

TLAB không quyết định object sống bao lâu. Nó chỉ ảnh hưởng tới cách object được cấp phát. Vòng đời object vẫn phụ thuộc reachability và chính sách GC.

### 6.1. Allocation rate và GC frequency

Một ứng dụng có allocation rate cao có thể tạo nhiều object ngắn hạn. Nếu phần lớn object chết trước lần young GC tiếp theo, collector có thể thu hồi chúng với chi phí tương đối thấp.

Cần phân biệt:

- **Allocation rate:** lượng byte được cấp phát trong một đơn vị thời gian.
- **Live set:** lượng object còn sống tại thời điểm quan sát.
- **Promotion rate:** tốc độ object được đưa lên vùng già hơn, với collector generational.
- **GC frequency:** tần suất các chu kỳ thu gom.

TLAB có thể giúp tăng tốc allocation rate mà không đồng nghĩa live set tăng. Ngược lại, một ứng dụng cấp phát không nhiều nhưng giữ object lâu có thể gặp vấn đề heap retention.

## 7. TLAB sizing và các yếu tố ảnh hưởng

HotSpot có thể điều chỉnh kích thước TLAB theo hành vi cấp phát của thread và trạng thái heap. Mục tiêu là giảm số lần refill nhưng cũng hạn chế phần vùng bị bỏ phí.

Các yếu tố ảnh hưởng gồm:

- Số lượng thread cấp phát đồng thời.
- Tốc độ và kích thước object mà từng thread tạo.
- Dung lượng Eden hoặc vùng heap phù hợp.
- Collector và chính sách cấp phát.
- Tỷ lệ TLAB refill, phần waste và allocation ngoài TLAB.
- Thời điểm thread kết thúc hoặc ngừng cấp phát.

Không có một kích thước TLAB tối ưu cho mọi ứng dụng. Một thread xử lý nhiều object nhỏ liên tục có thể hưởng lợi từ buffer lớn hơn; một thread chỉ thỉnh thoảng tạo object có thể để lại phần cuối buffer chưa dùng.

### 7.1. Các cờ HotSpot liên quan

Có thể gặp các cờ sau trong một số phiên bản HotSpot:

| Cờ | Ý nghĩa khái quát |
|---|---|
| UseTLAB | Bật hoặc tắt cơ chế TLAB |
| TLABSize | Giá trị sizing ban đầu hoặc mục tiêu theo implementation |
| MinTLABSize | Kích thước TLAB nhỏ nhất theo chính sách HotSpot |
| ResizeTLAB | Cho phép JVM điều chỉnh kích thước TLAB động |
| TLABWasteTargetPercent | Mục tiêu waste được dùng trong chính sách sizing |

Tên, khả năng điều chỉnh, giá trị mặc định và trạng thái diagnostic của cờ có thể thay đổi theo phiên bản JDK. Hãy kiểm tra runtime thực tế:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Hoặc với tiến trình đang chạy:

~~~shell
jcmd <pid> VM.flags -all
~~~

Tìm các cờ có tên chứa TLAB. Không nên sao chép giá trị từ một máy khác mà chưa xác nhận collector, heap size và phiên bản JDK.

### 7.2. Có nên tắt TLAB?

Có thể thử -XX:-UseTLAB trong một phép đo có kiểm soát để so sánh đường cấp phát. Tuy nhiên, tắt TLAB thường làm tăng contention hoặc chi phí cấp phát trong workload nhiều thread.

Không nên tắt TLAB trong production chỉ vì thấy phần waste trong log. Trước hết hãy xác định waste có đáng kể so với allocation throughput, thời gian GC và latency tổng thể hay không.

## 8. Escape analysis và allocation elimination

TLAB tối ưu việc cấp phát object thực sự được materialize trong heap. Nhưng JIT có thể phân tích xem object có thoát khỏi phạm vi sử dụng hay không.

Ví dụ:

~~~java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
~~~

Nếu JIT inline và phân tích được toàn bộ đường dùng, object Point có thể không cần tồn tại như một object heap thực sự. Các field có thể được thay bằng giá trị scalar trong mã máy đã tối ưu. Kỹ thuật này liên quan tới escape analysis và scalar replacement.

Điều đó không có nghĩa JVM luôn cấp phát object trên Java stack. “Stack allocation” là cách nói dễ gây hiểu nhầm; HotSpot thường loại bỏ object allocation hoặc thay object bằng các giá trị scalar khi có thể.

Nếu object được trả về, lưu vào field dùng chung, đặt vào collection hoặc truyền tới nơi JIT không thể phân tích, object có thể escape và cần allocation thực sự. Khi đó TLAB có thể phục vụ allocation nếu object phù hợp.

## 9. Đo TLAB và allocation trên HotSpot

Không thể kết luận TLAB đang là bottleneck chỉ bằng cách nhìn source code có nhiều new. Cần quan sát cả lượng cấp phát, refill, waste, allocation ngoài TLAB và thời gian GC.

### 9.1. Unified logging

Trên JDK 9 trở lên, có thể bật log liên quan TLAB:

~~~shell
java -Xlog:gc+tlab=debug -jar service.jar
~~~

Để ghi chi tiết hơn trong môi trường thử nghiệm:

~~~shell
java -Xlog:gc+tlab=trace:file=tlab.log:time,uptime,level,tags -jar service.jar
~~~

Mức trace có thể tạo output lớn. Chỉ bật trong thời gian điều tra và dùng file output có kiểm soát. Nội dung thống kê và mức chi tiết phụ thuộc JDK, collector và phiên bản HotSpot.

Log có thể cung cấp số liệu về refill, waste, số lần cấp phát hoặc thống kê TLAB theo GC. Hãy đọc tên cột và ý nghĩa theo phiên bản runtime đang dùng; không nên giả định mọi JDK in cùng một định dạng.

### 9.2. Java Flight Recorder

JFR có thể ghi nhận các event cấp phát. Tùy JDK và recording configuration, các event như sau có thể khả dụng:

- jdk.ObjectAllocationInNewTLAB
- jdk.ObjectAllocationOutsideTLAB
- jdk.ObjectAllocationSample

Ví dụ ghi recording ngắn:

~~~shell
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
~~~

Đọc tóm tắt:

~~~shell
jfr summary allocation.jfr
~~~

Lọc một số event nếu chúng có trong recording:

~~~shell
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB allocation.jfr
~~~

Các event allocation không nhất thiết được bật trong mọi recording profile hoặc có mặt với cùng cách ghi nhận ở mọi phiên bản. Hãy kiểm tra danh sách event và settings của JDK mục tiêu. Event dạng sample không phải bản ghi đầy đủ của mọi allocation.

### 9.3. JFR trả lời câu hỏi nào?

JFR có thể giúp xác định:

- Class nào thường xuất hiện trong allocation event.
- Stack nào gắn với allocation.
- Có allocation trong TLAB hoặc ngoài TLAB hay không, nếu event tương ứng được bật.
- Allocation tập trung ở một vài method hay phân tán khắp ứng dụng.
- Thời điểm allocation tăng có trùng với GC pause hoặc latency spike không.

JFR không thay thế GC log hoặc heap dump. JFR cung cấp dữ liệu sự kiện theo thời gian; heap dump cho thấy object đang sống và đường tham chiếu tại thời điểm dump.

### 9.4. Kiểm tra cờ và trạng thái VM

Đọc cờ của tiến trình:

~~~shell
jcmd <pid> VM.flags
jcmd <pid> VM.flags -all
~~~

Kiểm tra phiên bản runtime:

~~~shell
java -version
~~~

Nếu cần kiểm tra TLAB behavior, hãy ghi lại ít nhất JDK vendor/version, collector, heap size, số thread và workload. Những thông tin này cần thiết để diễn giải số liệu refill và waste.

## 10. Đọc thống kê TLAB một cách thận trọng

Khi đọc thống kê TLAB, cần phân biệt các khái niệm thường xuất hiện:

| Chỉ số | Cách hiểu |
|---|---|
| TLAB allocation | Dữ liệu được cấp phát qua buffer của thread |
| Refill count | Số lần thread cần buffer mới hoặc refill |
| Refill waste | Phần còn lại bị bỏ khi buffer cũ được retire để lấy buffer khác |
| GC waste | Phần TLAB chưa sử dụng tại thời điểm GC hoặc khi buffer được xử lý theo chính sách collector |
| Allocation outside TLAB | Object đi qua đường cấp phát không dùng TLAB |
| Slow allocation | Yêu cầu phải đi qua đường xử lý chậm thay vì fast path |

Tên và cách tính các cột thống kê có thể khác giữa các bản HotSpot. Không cộng các loại waste một cách máy móc nếu chưa biết chúng có chồng lấn hay không.

Một số cách diễn giải:

- Refill quá nhiều có thể cho thấy TLAB nhỏ so với tốc độ cấp phát của thread.
- Waste cao có thể do TLAB lớn, thread có workload ngắn hoặc thread dừng cấp phát giữa buffer.
- Allocation ngoài TLAB tăng có thể liên quan object lớn hoặc chính sách cấp phát của runtime.
- Refill và waste tăng không tự động chứng minh cần tăng TLAB; cần đối chiếu throughput, CPU, GC và latency.

## 11. Ví dụ workload nhiều object nhỏ

Giả sử một dịch vụ xử lý message. Mỗi message tạo một số object tạm:

~~~java
final class ParsedMessage {
    final int id;
    final String type;
    final byte[] payload;

    ParsedMessage(int id, String type, byte[] payload) {
        this.id = id;
        this.type = type;
        this.payload = payload;
    }
}

static long processBatch(int count) {
    long checksum = 0;

    for (int i = 0; i < count; i++) {
        ParsedMessage message =
            new ParsedMessage(i, "event", new byte[128]);

        checksum += message.id + message.payload.length;
    }

    return checksum;
}
~~~

Trong workload này, mỗi vòng lặp tạo một ParsedMessage và một byte array. Nếu object chỉ được dùng trong method và không escape, JIT có thể tối ưu một số allocation tùy khả năng phân tích. Nếu object được đưa vào queue hoặc cache, chúng có thể tồn tại trong heap.

TLAB có thể phục vụ các allocation nhỏ, nhưng kết quả thực tế còn phụ thuộc JIT, collector, allocation rate và kích thước buffer. Không thể nhìn số dòng new để suy ra số object cuối cùng được cấp phát.

### 11.1. Khi nào cần quan tâm TLAB?

Một số dấu hiệu đáng điều tra:

- Allocation throughput cao và nhiều thread cùng tạo object.
- GC log cho thấy thống kê TLAB refill/waste bất thường.
- JFR ghi nhận allocation ngoài TLAB đáng kể.
- Latency tăng trùng với slow allocation hoặc GC.
- Thay đổi số thread làm allocation throughput thay đổi mạnh dù workload tương tự.

Nếu ứng dụng chủ yếu chờ database hoặc network, TLAB thường không phải ưu tiên đầu tiên. Hãy xác định bottleneck bằng profiling trước khi điều chỉnh allocator.

## 12. Tối ưu allocation theo hướng đúng

Một số hướng cải thiện thường hữu ích hơn việc chỉnh cờ TLAB ngay lập tức:

1. **Giảm allocation không cần thiết:** tránh tạo object tạm lặp lại nếu có cách biểu diễn đơn giản hơn mà vẫn giữ code rõ ràng.
2. **Giảm boxing trong hot path:** dùng primitive khi dữ liệu và API phù hợp.
3. **Tái sử dụng buffer có kiểm soát:** chỉ reuse khi ownership, concurrency và lifecycle rõ ràng.
4. **Tránh object graph quá phân mảnh:** cân nhắc array hoặc cấu trúc dữ liệu liên tục cho workload xử lý số lượng lớn phần tử.
5. **Đo allocation theo thread và method:** dùng JFR hoặc profiler để tìm nguồn cấp phát chính.
6. **Kiểm tra escape analysis:** tránh giả định object source-level luôn materialize trong heap.
7. **Chỉ tuning TLAB sau khi có số liệu:** thay đổi một cờ mỗi lần và benchmark lại cùng workload.

Không phải cứ giảm số object là hiệu năng sẽ tốt hơn. Pooling object có thể giữ object sống lâu, làm tăng retained heap, tạo contention và khiến GC phải xử lý object lớn tuổi hơn. Đối với object nhỏ, ngắn hạn, cấp phát nhanh trong TLAB rồi để GC thu hồi đôi khi rẻ hơn pooling.

### 12.1. Vì sao object pooling có thể phản tác dụng?

Object pool có vẻ giúp tránh allocation, nhưng có thể tạo thêm chi phí:

- Đồng bộ khi nhiều thread lấy và trả object.
- Object giữ lại lâu hơn, tăng live set và promotion.
- Trạng thái object cần reset cẩn thận để tránh rò rỉ dữ liệu.
- Pool có thể giữ tham chiếu tới graph lớn dù object không còn cần thiết.
- Tăng độ phức tạp và rủi ro dùng lại object khi vẫn còn caller giữ tham chiếu.

Chỉ dùng pool khi có bằng chứng đo được rằng chi phí allocation hoặc khởi tạo object là đáng kể và pool thực sự cải thiện workload. Không nên pool mọi object nhỏ chỉ vì chúng được cấp phát thường xuyên.

## 13. Phân biệt TLAB với các vùng nhớ khác

| Thành phần | Mục đích |
|---|---|
| TLAB | Buffer heap riêng cho thread để cấp phát object của ứng dụng |
| Eden | Vùng young generation thường dùng cho object mới trong generational GC |
| Shared allocation area | Đường cấp phát dùng chung khi allocation không đi qua TLAB |
| PLAB | Buffer cho GC worker khi copy/promote object |
| Java stack | Frame và dữ liệu thực thi của thread |
| ThreadLocal | API Java lưu giá trị gắn với thread; không phải TLAB |
| Metaspace | Class metadata trong native memory của HotSpot |
| Code cache | Mã máy native do JIT tạo và lưu trong HotSpot |

TLAB nằm trong heap và thường được cấp từ Eden ở các collector generational. Java stack, Metaspace và code cache là những vùng hoặc cấu trúc có mục đích khác. Không nên đọc TLAB waste như Metaspace waste hoặc stack usage.

## 14. Quy trình điều tra TLAB trong một ứng dụng

Khi nghi ngờ allocation path ảnh hưởng hiệu năng, có thể thực hiện:

1. **Ghi nhận runtime:** JDK vendor/version, collector, heap size, cờ TLAB và kiến trúc.
2. **Đo workload cơ sở:** throughput, latency percentile, CPU, allocation rate và GC pause.
3. **Lấy JFR:** tìm class/method cấp phát nhiều và event allocation trong/ngoài TLAB nếu có.
4. **Bật GC/TLAB logging có thời hạn:** xem refill, waste và thống kê theo thread/GC nếu runtime cung cấp.
5. **Phân loại object:** object nhỏ, array lớn, wrapper, object escape và object sống lâu.
6. **Kiểm tra slow path:** đối chiếu allocation ngoài TLAB, GC trigger và latency spike.
7. **Thử một thay đổi có mục tiêu:** giảm allocation, đổi representation hoặc thay cờ TLAB trong môi trường thử nghiệm.
8. **Benchmark lại:** giữ JDK, heap, collector, dữ liệu và tải tương đương.
9. **Đánh giá kết quả:** xem throughput, p95/p99 latency, allocation rate, GC và live set cùng nhau.

Một thử nghiệm so sánh UseTLAB bật/tắt chỉ có ý nghĩa nếu workload thực sự tạo nhiều object, số thread đủ đại diện và môi trường ổn định. Nếu chỉ chạy một microbenchmark ngắn, JIT warmup và escape analysis có thể làm kết quả không đại diện cho production.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| TLAB là một heap riêng | TLAB là vùng buffer được dành từ heap hiện tại |
| TLAB chính là ThreadLocal | Đây là cơ chế allocator nội bộ JVM, không phải API Java |
| Mọi object đều được cấp phát trong TLAB | Object lớn hoặc một số đường cấp phát có thể đi ngoài TLAB |
| Bump pointer phải tìm block trống | Nó cấp phát tuyến tính bằng cách tăng con trỏ trong vùng đã dành |
| TLAB loại bỏ mọi đồng bộ | Fast path giảm contention; refill và slow path vẫn cần phối hợp |
| Object tạo trong TLAB chỉ thuộc thread đó | Object có thể được chia sẻ; TLAB chỉ là nơi cấp phát |
| TLAB lớn luôn tốt hơn | TLAB lớn giảm refill nhưng có thể tăng phần không dùng hết |
| TLAB waste đồng nghĩa object bị leak | Waste là vùng buffer chưa dùng, không phải object còn sống |
| Mọi boxing đều tạo object heap | Cache và JIT optimization có thể tránh một số allocation |
| Tắt TLAB luôn giúp GC tốt hơn | Tắt TLAB có thể làm tăng contention và chi phí allocation |

## 16. Ghi nhớ

- Bump pointer cấp phát object bằng cách tăng con trỏ trong một vùng liên tục đã dành.
- TLAB là buffer heap riêng cho từng Java thread, thường được lấy từ Eden trong các collector generational của HotSpot.
- Fast path trong TLAB giảm nhu cầu đồng bộ trên con trỏ cấp phát dùng chung.
- Khi TLAB hết chỗ, JVM đi qua refill hoặc slow path; một số object được cấp phát ngoài TLAB.
- Kích thước object đã căn chỉnh gồm header, field/array data và padding theo implementation.
- TLAB không phải ThreadLocal, Java stack hay heap riêng.
- Object được tạo trong TLAB vẫn có thể được chia sẻ giữa thread; Java Memory Model tiếp tục áp dụng.
- Escape analysis có thể loại bỏ một số allocation; điều này không có nghĩa object được chuyển sang Java stack.
- TLAB sizing cân bằng refill cost với waste; hãy đọc cờ và log của đúng JDK trước khi tuning.
- Dùng unified logging, JFR, jcmd và JMH để phân tích allocation trên workload đại diện.

Khi một ứng dụng tạo rất nhiều object, hãy đo allocation rate và đường cấp phát trước khi thay đổi cờ JVM. TLAB và bump pointer giải thích vì sao allocation nhỏ có thể rất nhanh; số liệu refill, waste, allocation ngoài TLAB và GC sẽ cho biết cơ chế đó có thực sự liên quan đến bottleneck đang gặp hay không.

