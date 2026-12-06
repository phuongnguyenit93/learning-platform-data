# Cấp phát ngoài TLAB và xử lý đối tượng lớn theo bộ thu gom

JVM thường cấp phát object mới trong **Thread-Local Allocation Buffer (TLAB)**, một vùng nhỏ của Eden được dành riêng cho từng thread. Nhờ có TLAB, nhiều lần cấp phát có thể chỉ cần tăng con trỏ trong vùng nhớ riêng của thread, không phải tranh chấp một con trỏ cấp phát dùng chung.

Khi object không còn vừa với phần TLAB còn trống, JVM có thể cấp phát lại TLAB hoặc chuyển sang đường cấp phát ngoài TLAB. Đường ngoài TLAB dùng cơ chế cấp phát chung và có thể phải thực hiện thêm công việc runtime. Một object đi qua đường này không nhất thiết là object lớn theo chính sách của garbage collector.

Đối tượng lớn còn là khái niệm riêng của từng collector. Ví dụ, G1 xem object có kích thước từ một nửa region trở lên là **humongous object**. G1 dành một hoặc nhiều region liên tiếp cho object đó và quản lý chúng theo chính sách riêng. Một object có thể nằm ngoài TLAB nhưng vẫn nhỏ hơn ngưỡng humongous; ngược lại, object vượt ngưỡng humongous sẽ không được đặt trong TLAB thông thường.

Bài học phân biệt hai khái niệm này, giải thích TLAB refill và slow allocation, cách G1 cấp phát humongous object, sự khác nhau giữa các collector, các nguyên nhân gây phân mảnh hoặc allocation failure và cách quan sát bằng GC log, JFR, jcmd cùng heap dump.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của TLAB và đường cấp phát nhanh trong JVM.
2. Mô tả điều gì xảy ra khi object không vừa với TLAB còn trống.
3. Phân biệt allocation outside TLAB, TLAB refill, slow allocation và humongous allocation.
4. Giải thích cách G1 cấp phát object chiếm từ một nửa region trở lên.
5. Phân tích chi phí region liên tiếp, phần dư cuối region và phân mảnh khi cấp phát object lớn.
6. Nhận diện cách các collector khác xử lý object lớn mà không áp dụng máy móc quy tắc của G1.
7. Đọc các chỉ số TLAB, humongous region và allocation failure trong GC log.
8. Dùng JFR, jcmd và heap dump để tìm class hoặc call path tạo object lớn.
9. Chọn cách giảm áp lực cấp phát, tránh giữ mảng lớn và kiểm soát memory footprint.
10. Đánh giá tuning TLAB và collector bằng phép đo có kiểm soát.

## 1. TLAB trong mô hình cấp phát bộ nhớ

### 1.1. Vì sao JVM dùng TLAB?

Ứng dụng Java thường tạo nhiều object ngắn hạn: DTO, iterator, wrapper, node, request context và object trung gian. Nếu mọi thread đều phải tranh chấp cùng một vùng cấp phát cho từng object, chi phí đồng bộ hoặc thao tác nguyên tử có thể tăng khi tải cao.

HotSpot giảm tranh chấp bằng cách dành một vùng nhỏ trong Eden cho từng thread. Vùng đó được gọi là Thread-Local Allocation Buffer.

~~~text
Eden của heap

+-----------------------+-----------------------+----------------------+
| TLAB của Thread A     | TLAB của Thread B     | Shared Eden          |
|                       |                       | / vùng chưa cấp phát |
| [object][object] ---> | [object] --------->   |                      |
|        top A          |       top B           |                      |
+-----------------------+-----------------------+----------------------+
~~~

Mỗi thread có con trỏ top riêng trong TLAB của nó. Khi tạo object đủ nhỏ và còn chỗ, thread có thể cấp phát bằng cách kiểm tra giới hạn rồi tăng top. Đường nhanh này thường không cần khóa toàn cục.

TLAB là vùng cấp phát cho mutator thread, tức thread đang thực thi code ứng dụng. Nó không phải một heap riêng và không thay đổi khả năng các thread khác đọc object sau khi tham chiếu được chia sẻ.

### 1.2. Đường cấp phát nhanh

Một lần cấp phát trong TLAB có thể được mô tả khái quát:

1. JVM xác định kích thước object cần cấp phát, bao gồm header, field, array length nếu có và alignment.
2. Thread đọc con trỏ top hiện tại của TLAB.
3. JVM kiểm tra vùng TLAB còn đủ chỗ hay không.
4. Nếu đủ, JVM tăng top thêm kích thước object.
5. Object được khởi tạo về giá trị mặc định theo ngữ nghĩa Java trước khi chương trình sử dụng.

~~~mermaid
flowchart TD
    A["Thread yêu cầu tạo object"] --> B["Tính kích thước đã căn chỉnh"]
    B --> C{"TLAB còn đủ chỗ?"}
    C -->|Có| D["Tăng top trong TLAB"]
    D --> E["Object được khởi tạo"]
    E --> F["Trả reference cho code Java"]
    C -->|Không| G["Đi vào slow path"]
    G --> H["Thử refill TLAB hoặc cấp phát ngoài TLAB"]
~~~

Đây là mô hình khái quát. JIT có thể inline hoặc tối ưu một số bước cấp phát; collector và phiên bản HotSpot quyết định chi tiết của slow path.

### 1.3. TLAB không phải vùng heap riêng biệt

TLAB là một đoạn không gian được cấp riêng từ heap, thường nằm trong Eden của collector generational. Object được tạo trong TLAB vẫn là object heap bình thường:

- Có header và dữ liệu object.
- Có thể được các thread khác truy cập sau khi reference được chia sẻ đúng cách.
- Được garbage collector theo dõi và thu hồi theo quy tắc của collector.
- Không có vòng đời riêng chỉ vì được tạo trong TLAB.

Khi một TLAB hết chỗ hoặc thread kết thúc, phần chưa sử dụng có thể được thu hồi lại cho vùng cấp phát chung hoặc được tính là waste theo cách quản lý của JVM.

### 1.4. TLAB giúp giảm contention, không làm object miễn phí

Dù cấp phát trong TLAB rất nhanh, object vẫn có chi phí:

- Cần không gian heap.
- Cần khởi tạo trạng thái mặc định.
- Có thể tạo thêm reference và làm tăng lượng dữ liệu GC phải quét.
- Có thể làm tăng allocation rate và tần suất young GC.
- Có thể sống lâu, được promote hoặc giữ lại bởi cache.

Nếu ứng dụng tạo hàng trăm triệu object nhỏ mỗi giây, đường cấp phát nhanh vẫn có thể tạo áp lực lớn lên heap và GC. TLAB giảm chi phí mỗi lần cấp phát, không loại bỏ chi phí vòng đời object.

## 2. Khi object không vừa TLAB

### 2.1. TLAB hết chỗ

Giả sử TLAB còn 64 byte nhưng ứng dụng cần tạo object có kích thước sau alignment là 96 byte. Object không thể được đặt vào phần còn trống của TLAB.

JVM đi vào slow path. Tùy kích thước object và chính sách runtime, JVM có thể:

- Thu hồi hoặc retire TLAB hiện tại.
- Cấp một TLAB mới nếu thread còn phù hợp với chính sách cấp phát bằng TLAB.
- Cấp object trực tiếp ngoài TLAB nếu object không phù hợp với TLAB hoặc refill không có lợi.
- Yêu cầu collector/runtime xử lý allocation failure nếu heap không đủ chỗ.

Không phải mọi lần TLAB hết chỗ đều dẫn đến allocation outside TLAB. Một lần hết chỗ có thể chỉ kích hoạt refill, sau đó object tiếp tục được cấp phát trong TLAB mới.

### 2.2. TLAB refill

Khi TLAB cũ gần hết hoặc không đủ chỗ cho object tiếp theo, JVM có thể retire TLAB và yêu cầu vùng mới từ Eden.

~~~text
Trước refill:

TLAB Thread A
+-------------------------------------------+
| object | object | object | unused tail    |
+-------------------------------------------+
                         top                 end

Sau khi retire và cấp vùng mới:

TLAB cũ được trả lại / tính phần waste
                 |
                 v
TLAB mới của Thread A
+-------------------------------------------+
|                                           |
+-------------------------------------------+
top mới
~~~

Phần đuôi chưa dùng của TLAB cũ là một nguồn TLAB waste. Nếu refill quá thường xuyên hoặc TLAB được cấp lớn hơn nhu cầu thực tế, tổng phần dư có thể tăng.

### 2.3. Allocation outside TLAB

Nếu object không phù hợp với TLAB hoặc JVM quyết định không refill cho lần cấp phát đó, object có thể được cấp phát qua đường ngoài TLAB.

Đường này thường phải dùng cơ chế cấp phát chung của heap/collector thay vì con trỏ riêng của thread. Nó có thể cần thao tác đồng bộ hoặc nguyên tử, kiểm tra không gian còn lại, gọi runtime slow path và phối hợp với GC nếu thiếu chỗ.

Allocation outside TLAB có thể xuất hiện vì nhiều lý do:

- Object lớn hơn kích thước TLAB mà JVM sẵn sàng cấp.
- TLAB hiện tại không còn đủ chỗ và refill không được chọn.
- TLAB bị tắt hoặc không khả dụng cho thread/context đó.
- Chính sách allocation của JVM/collector chọn đường ngoài TLAB.
- Cấp phát đặc biệt cần runtime xử lý.

Vì vậy, thống kê outside TLAB không đồng nghĩa tất cả object được ghi nhận đều là humongous object.

### 2.4. Slow allocation không phải tên khác của humongous allocation

Cần tách ba khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| TLAB refill | Cấp một vùng TLAB mới cho thread sau khi vùng cũ không còn phù hợp |
| Allocation outside TLAB | Object được cấp phát qua đường ngoài TLAB thay vì bump pointer riêng |
| Humongous allocation trong G1 | Object đạt ngưỡng kích thước đặc biệt của G1 và cần các region liên tiếp |

Một object 200 KB có thể nằm ngoài TLAB nhưng vẫn nhỏ hơn ngưỡng humongous nếu G1 region là 4 MB. Một object vài MB có thể là humongous với cùng region size. Ngưỡng TLAB và ngưỡng humongous được xác định bởi hai chính sách khác nhau.

### 2.5. Sơ đồ quyết định khái quát

~~~mermaid
flowchart TD
    A["Yêu cầu cấp phát object"] --> B["Tính size sau alignment"]
    B --> C{"Vừa TLAB hiện tại?"}
    C -->|Có| D["Cấp phát trong TLAB"]
    C -->|Không| E{"Có thể refill TLAB hợp lý?"}
    E -->|Có| F["Retire TLAB cũ và cấp TLAB mới"]
    F --> G{"Object vừa TLAB mới?"}
    G -->|Có| D
    G -->|Không| H["Cấp phát ngoài TLAB"]
    E -->|Không| H
    H --> I["Đường cấp phát chung / collector slow path"]
    I --> J{"Collector có ngưỡng large-object riêng?"}
    J -->|Có| K["Áp dụng chính sách object lớn"]
    J -->|Không| L["Áp dụng đường cấp phát của collector"]
    D --> M["Object được khởi tạo và sử dụng"]
    K --> M
    L --> M
~~~

Sơ đồ mô tả ý tưởng. JVM không bắt buộc triển khai mọi nhánh đúng theo thứ tự này; một số kiểm tra có thể được gộp hoặc thực hiện ở runtime stub.

## 3. Kích thước object và hai loại ngưỡng

### 3.1. Kích thước dùng cho quyết định cấp phát

Kích thước object không chỉ bằng tổng field trong source. JVM phải xét:

- Mark word và class metadata pointer trong header.
- Array length nếu object là array.
- Instance fields.
- Reference width.
- Padding và object alignment.
- Layout do VM và phiên bản hiện tại quyết định.

Với array lớn, kích thước phần tử thường chiếm phần lớn tổng size. Ví dụ một byte array có kích thước xấp xỉ header cộng số byte phần tử và padding; một object array còn phụ thuộc compressed oops.

### 3.2. Ngưỡng phù hợp với TLAB

TLAB có kích thước được JVM chọn theo chính sách runtime. TLAB có thể được điều chỉnh theo allocation rate và hành vi của thread. Object lớn hơn phần dung lượng TLAB mà JVM sẵn sàng cấp có thể đi qua đường ngoài TLAB.

Không có một kích thước TLAB cố định đúng cho mọi thread hoặc mọi ứng dụng. Nó phụ thuộc heap, allocation behavior, JVM flags và chính sách adaptive sizing.

### 3.3. Ngưỡng large-object của collector

Collector có thể định nghĩa riêng thế nào là object lớn. Với G1, ngưỡng humongous là object có kích thước bằng hoặc lớn hơn một nửa kích thước region.

Ví dụ, nếu region size là 4 MB thì object có kích thước từ 2 MB trở lên được xem là humongous theo quy tắc G1. Kích thước cần xét là kích thước object mà JVM cấp phát, không chỉ số byte payload do ứng dụng yêu cầu.

Region size của G1 được chọn tự động theo heap và có thể được điều khiển bằng flag phù hợp. Region thường là lũy thừa của hai và nằm trong khoảng do HotSpot hỗ trợ; hãy xem giá trị thực tế thay vì giả định luôn là 1 MB hoặc 4 MB.

### 3.4. Hai ngưỡng độc lập

~~~text
Kích thước object tăng dần -------------------------------------->

| nhỏ, vừa TLAB | ngoài TLAB nhưng không humongous | G1 humongous |
                 ^                                  ^
                 |                                  |
        TLAB capacity/policy               1/2 G1 region size
~~~

Ví dụ minh họa với G1 region 4 MB:

| Kích thước object sau alignment | Khả năng xử lý |
|---:|---|
| 1 KB | Thường có thể cấp trong TLAB nếu còn chỗ |
| 64 KB | Có thể trong hoặc ngoài TLAB tùy TLAB size/policy |
| 200 KB | Có thể ngoài TLAB nhưng chưa phải humongous |
| 1.5 MB | Vẫn dưới ngưỡng humongous 2 MB |
| 2 MB hoặc lớn hơn | Humongous theo ngưỡng G1 minh họa |

Các con số trên chỉ minh họa sự độc lập của hai ngưỡng. Không thể kết luận đường cấp phát chỉ từ kích thước payload mà không biết object header, alignment và cấu hình JVM.

## 4. G1 xử lý humongous object

### 4.1. Region của G1

G1 chia heap thành nhiều region có kích thước tương đương nhau. Các region có thể đóng vai trò Eden, Survivor, Old hoặc Humongous tùy trạng thái và chính sách collector.

Object nhỏ thường được cấp trong TLAB thuộc Eden. Object humongous cần ít nhất một nửa region, nên G1 dành một chuỗi region liên tiếp đủ chứa toàn bộ object.

### 4.2. Ngưỡng humongous

Theo chính sách G1, object có kích thước lớn hơn hoặc bằng 50% kích thước region là humongous.

Ví dụ:

~~~text
G1 region size = 4 MB
Humongous threshold = 2 MB

Object size:
    1.9 MB  -> không humongous theo ngưỡng này
    2.0 MB  -> humongous
    5.5 MB  -> cần nhiều region liên tiếp
~~~

Ngưỡng này được tính dựa trên kích thước object theo layout JVM. Với array, phần header và alignment cũng được tính vào tổng kích thước.

### 4.3. Cấp phát các region liên tiếp

Một object humongous chiếm một hoặc nhiều region liền kề:

~~~text
Heap regions:

+--------+--------+--------+--------+--------+--------+
| Eden   | Free   | H-start| H-cont | H-cont | Free   |
|        |        | Object | Object | Object |        |
+--------+--------+--------+--------+--------+--------+
                   <------ one humongous object ------>
~~~

Region đầu tiên được đánh dấu là humongous start, các region tiếp theo là humongous continuation theo cách mô tả nội bộ của G1.

G1 cần tìm đủ số region liên tiếp. Tổng số region free có thể đủ về số lượng nhưng nếu bị phân tán thành nhiều đoạn nhỏ thì vẫn không đáp ứng được một humongous allocation lớn.

### 4.4. Phần dư ở region cuối

Object humongous có thể không lấp đầy region cuối cùng. Phần còn lại trong region đó có thể không được dùng cho object khác theo cách cấp phát thông thường.

Ví dụ object cần 2.3 region:

~~~text
Region 1             Region 2             Region 3
+----------------+   +----------------+   +----------------+
| Object         |   | Object         |   | Object | Waste |
|                |   |                |   |        |       |
+----------------+   +----------------+   +----------------+
                                              ^
                                    phần cuối không dùng
~~~

Phần dư này tạo internal fragmentation. Nếu ứng dụng thường xuyên tạo các object có kích thước ngay trên ngưỡng humongous nhưng không tận dụng hết region cuối, lượng heap bị lãng phí có thể đáng kể.

### 4.5. Humongous object và old generation

Trong G1, humongous object được cấp phát trực tiếp vào các humongous region thuộc phần old generation của heap. Chúng không đi qua chu trình TLAB Eden thông thường như object nhỏ.

Việc cấp phát trực tiếp này có thể làm tăng old occupancy ngay cả khi ứng dụng tạo object chỉ tồn tại ngắn. Nếu object chết sớm, G1 cần nhận diện và thu hồi các humongous region theo chính sách collector.

Trong các pha evacuation thông thường, G1 không di chuyển humongous object giống cách di chuyển object nhỏ giữa các region. Vì vậy, việc thu hồi humongous object chết và khả năng tạo đoạn region liên tiếp có vai trò quan trọng; Full GC có thể dùng cơ chế compact khác khi cần.

### 4.6. Reclaim humongous object

G1 có thể thu hồi một số humongous object chết trong quá trình xử lý GC phù hợp, bao gồm cơ chế eager reclaim trong các trường hợp đủ điều kiện. Object còn reachable phải tiếp tục được giữ.

Nếu object lớn được giữ bởi cache, static field, thread local hoặc queue, các region của nó không thể được thu hồi. Cần phân tích GC root và đường tham chiếu thay vì chỉ nhìn số lượng allocation.

Việc reclaim còn phụ thuộc phiên bản G1, trạng thái marking, loại object và điều kiện collector. Không nên giả định mọi humongous object chết sẽ được thu hồi ngay trong young collection kế tiếp.

## 5. Vì sao humongous allocation gây áp lực cho G1?

### 5.1. Cần một đoạn region liên tiếp

Một allocation humongous cần một chuỗi region liền nhau. Ví dụ object cần 5 region nhưng heap chỉ còn các đoạn free dài tối đa 3 region, G1 không thể cấp phát dù tổng số region free cộng lại lớn hơn 5.

Đây là một dạng fragmentation ở cấp region.

~~~text
Trạng thái A: đủ tổng region nhưng không đủ liên tiếp

[Free][Used][Free][Used][Free][Free][Used][Free][Free]

Object cần 4 region liên tiếp:
Không có đoạn nào đủ dài.

Trạng thái B: có đoạn liên tiếp

[Used][Free][Free][Free][Free][Used][Free][Used]

Object cần 4 region:
Có thể cấp vào đoạn liên tiếp.
~~~

G1 có thể thực hiện collection để thu hồi vùng, nhưng nếu không tạo được đoạn liên tiếp phù hợp, allocation vẫn có thể thất bại hoặc cần Full GC.

### 5.2. Humongous allocation có thể kích hoạt GC sớm

Nếu không đủ region liên tiếp, G1 có thể thử thu hồi humongous object chết hoặc kích hoạt chu kỳ GC phù hợp để tìm không gian. Trong một số tình huống, ứng dụng có thể thấy GC diễn ra ngay tại thời điểm tạo array lớn.

Điều này làm request latency tăng bất thường dù allocation chỉ xuất hiện ở một nhánh hiếm.

### 5.3. Full GC và allocation failure

Khi không thể cấp phát object sau các nỗ lực thu hồi phù hợp, JVM có thể đi tới Full GC. Nếu vẫn không đủ không gian, ứng dụng có thể nhận OutOfMemoryError: Java heap space.

Một số log G1 có thể thể hiện:

- Humongous allocation.
- Humongous regions trước/sau GC.
- Evacuation failure.
- To-space exhausted.
- Full GC.
- Allocation failure.

Tên và mức chi tiết log phụ thuộc JDK và cấu hình logging.

### 5.4. Object lớn còn có chi phí khởi tạo

Array mới phải có phần tử ở trạng thái mặc định theo ngữ nghĩa Java. Với byte array hoặc primitive array lớn, JVM cần bảo đảm nội dung ban đầu là zero. Việc ghi/zero hàng MB dữ liệu có thể tạo chi phí CPU và memory bandwidth đáng kể.

JIT có thể tối ưu một số trường hợp khi chứng minh được giá trị sẽ bị ghi đè trước khi đọc, nhưng không nên giả định mọi array lớn được cấp phát mà không có chi phí khởi tạo.

## 6. Các collector khác xử lý object lớn như thế nào?

### 6.1. Không có ngưỡng humongous chung cho mọi JVM

Khái niệm humongous object với ngưỡng một nửa region là quy tắc cụ thể của G1. Không nên áp dụng ngưỡng đó cho Serial GC, Parallel GC, Shenandoah hoặc ZGC.

Mỗi collector có mô hình heap và chính sách cấp phát khác nhau:

| Collector | Mô hình liên quan | Điều cần kiểm tra với object lớn |
|---|---|---|
| Serial GC | Heap generational với các vùng thế hệ | Đường cấp phát và promotion theo kích thước, trạng thái old/young |
| Parallel GC | Heap generational, tối ưu throughput | Cấp phát trực tiếp, promotion và khả năng cấp phát trong old/young |
| G1 | Heap chia region; humongous object dùng region liên tiếp | Ngưỡng 1/2 region, số humongous regions, đoạn region liên tiếp |
| Shenandoah | Heap chia region và concurrent evacuation | Chính sách xử lý object lớn, region spanning và fragmentation theo phiên bản |
| ZGC | Quản lý heap bằng page/region theo thiết kế ZGC | Phân loại page cho object size và áp lực cấp phát theo phiên bản |

Bảng này chỉ nêu cách tiếp cận ở mức khái quát. Tên vùng, ngưỡng và đường cấp phát cụ thể có thể thay đổi theo JDK, collector mode và implementation.

### 6.2. Serial và Parallel GC

Serial và Parallel GC dùng mô hình generational truyền thống. Object thường được cấp phát trong Eden/TLAB khi phù hợp. Những object lớn hoặc không phù hợp với TLAB có thể đi qua đường cấp phát chung hoặc đường cấp phát đặc biệt tùy collector.

Không có một ngưỡng humongous theo region giống G1. Khi phân tích, cần xem allocation failure, Eden/old occupancy, promotion failure và GC log của collector đang dùng.

### 6.3. Shenandoah

Shenandoah chia heap thành region và hỗ trợ concurrent evacuation. Cách quản lý object lớn có thể khác G1; không dùng ngưỡng 50% G1 region để suy luận humongous behavior của Shenandoah.

Khi điều tra, kiểm tra log và tài liệu đúng phiên bản Shenandoah, tập trung vào allocation failure, evacuation, region usage và fragmentation.

### 6.4. ZGC

ZGC sử dụng page-based heap management và có cơ chế xử lý object theo kích thước page phù hợp. Các chi tiết về small, medium, large pages và cách cấp phát có thể thay đổi theo thế hệ ZGC và phiên bản JDK.

Không nên áp dụng khái niệm G1 humongous region vào ZGC. Dùng GC log, JFR và tài liệu tương ứng với ZGC mode đang chạy.

### 6.5. Cùng một object có thể có chi phí khác nhau giữa collector

Một array 8 MB có thể được xử lý theo các đường cấp phát và cách chiếm heap khác nhau tùy collector. Điều này ảnh hưởng:

- Latency tại thời điểm allocation.
- Internal/external fragmentation.
- Thời điểm object được thu hồi.
- Khả năng cấp phát các object tiếp theo.
- Heap occupancy và chu kỳ GC.

Nếu ứng dụng có nhiều object lớn, nên benchmark với collector mục tiêu thay vì suy ra từ kết quả trên một collector khác.

## 7. TLAB và PLAB: hai loại allocation buffer khác nhau

### 7.1. TLAB dành cho thread ứng dụng

TLAB là buffer dành cho mutator thread để cấp phát object Java mới. Nó giúp giảm contention trên đường cấp phát của ứng dụng.

### 7.2. PLAB dành cho công việc của GC

PLAB (Promotion Local Allocation Buffer) là buffer cục bộ mà GC worker có thể dùng khi copy hoặc promote object trong một số collector/pha GC.

Ví dụ, trong quá trình evacuation hoặc promotion, nhiều GC worker cần cấp phát vùng đích cho object được di chuyển. PLAB giúp giảm tranh chấp giữa các worker.

| Buffer | Ai sử dụng? | Mục đích |
|---|---|---|
| TLAB | Java application/mutator thread | Cấp phát object mới từ code ứng dụng |
| PLAB | GC worker | Cấp phát vùng đích cho object được copy/promote trong GC |

Không nên nhầm allocation outside TLAB với PLAB. Một object do ứng dụng tạo ngoài TLAB không phải vì nó được cấp phát trong PLAB. PLAB thuộc hoạt động nội bộ của collector.

## 8. Đọc TLAB statistics trong GC log

### 8.1. Bật log TLAB

Trên HotSpot có unified logging, có thể dùng:

~~~bash
java -Xlog:gc+tlab=debug -jar app.jar
~~~

Nếu cần chi tiết hơn và runtime hỗ trợ:

~~~bash
java -Xlog:gc+tlab=trace -jar app.jar
~~~

Mức log và tag được hỗ trợ phụ thuộc bản JDK. Dùng lệnh sau để kiểm tra tag và level:

~~~bash
java -Xlog:help
~~~

Có thể kết hợp với GC log tổng quát:

~~~bash
java -Xlog:gc*=info,gc+tlab=debug:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Log TLAB thường cung cấp thông tin như số lần refill, số slow allocation, dung lượng được dùng và phần waste. Định dạng cụ thể thay đổi theo phiên bản.

### 8.2. Ý nghĩa các chỉ số

| Chỉ số | Cách hiểu |
|---|---|
| TLAB refills | Số lần thread cần vùng TLAB mới |
| Slow allocations | Số lần allocation phải đi qua slow path thay vì đường nhanh |
| TLAB waste | Phần dung lượng TLAB đã cấp nhưng không được dùng |
| TLAB capacity | Dung lượng TLAB đã cấp hoặc thống kê tổng dung lượng |
| TLAB used | Dung lượng thực sự được dùng cho object |
| Retired TLAB | Vùng TLAB đã được thread kết thúc sử dụng |

Tên field và cách tổng hợp thay đổi theo JDK. Hãy đọc header của log và tài liệu đúng phiên bản trước khi viết parser hoặc so sánh số liệu.

### 8.3. Nhiều refill có phải luôn xấu?

Không. Nhiều refill có thể phản ánh allocation rate cao hoặc TLAB size nhỏ. Nhưng tăng TLAB size không tự động cải thiện hiệu năng.

TLAB lớn hơn có thể:

- Giảm tần suất refill.
- Giảm số lần slow path do hết vùng.
- Tăng phần tail waste nếu thread dừng hoặc allocation pattern thay đổi.
- Chiếm nhiều không gian Eden hơn trong lúc thread còn giữ TLAB.
- Ảnh hưởng thời điểm GC có thể thu hồi phần vùng đã retire.

Cần xem refill cùng waste, allocation rate, thread count và GC frequency.

### 8.4. Nhiều slow allocation cần được phân loại

Slow allocation có thể đến từ object lớn, TLAB không đủ chỗ, TLAB refill thất bại hoặc chính sách runtime. Không nên kết luận ngay rằng tất cả slow allocation đều là humongous.

Để phân loại:

1. Xem JFR allocation theo class và kích thước.
2. Xác định các class/array có size lớn.
3. Đối chiếu TLAB log.
4. Với G1, xem số humongous regions và log humongous.
5. So sánh thời điểm slow allocation với GC pause và allocation failure.

## 9. Quan sát object lớn bằng JFR

### 9.1. Allocation sampling

JFR có thể ghi nhận hoạt động allocation theo class và stack trace. Event sampling thường hữu ích để xác định call path tạo nhiều object mà không cần ghi mọi allocation với overhead cao.

Một recording mẫu:

~~~bash
jcmd PID JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
~~~

Sau khi recording hoàn tất, có thể xem các event liên quan allocation:

~~~bash
jfr print --events jdk.ObjectAllocationSample allocation.jfr
~~~

Event và cấu hình recording có thể khác theo JDK. Kiểm tra metadata của recording hoặc danh sách event trong JDK đang dùng.

### 9.2. Event liên quan TLAB

Một số bản JDK/JFR cung cấp các event như:

- jdk.ObjectAllocationInNewTLAB.
- jdk.ObjectAllocationOutsideTLAB.
- jdk.ObjectAllocationSample.

Hai event InNewTLAB và OutsideTLAB có mức hỗ trợ, trạng thái deprecated hoặc cách cấu hình phụ thuộc phiên bản. Không nên giả định chúng luôn được bật hoặc tồn tại trên mọi JDK.

Có thể xem metadata của recording bằng:

~~~bash
jfr metadata --input allocation.jfr
~~~

Hoặc dùng Java Mission Control để xem event, stack trace, class, thread và kích thước allocation.

### 9.3. Tìm call path tạo array lớn

Khi phát hiện byte[] hoặc Object[] lớn, cần tìm stack trace nơi nó được tạo:

~~~java
byte[] payload = new byte[requestSize];
~~~

Các nguồn thường gặp:

- Đọc toàn bộ file vào bộ nhớ.
- Serialize một object graph lớn thành byte array.
- Buffer toàn bộ response trước khi gửi.
- Gom tất cả message vào một collection.
- Tạo bản sao array khi resize hoặc copy.
- Decompress dữ liệu mà không giới hạn kích thước.
- Parse JSON/XML thành cây object lớn.

JFR giúp xác định call path và tần suất. Heap dump giúp xác định object lớn nào vẫn còn sống và ai đang giữ nó.

### 9.4. Phân biệt allocation volume và retained memory

Một class có allocation volume cao chưa chắc giữ heap lâu. Ví dụ nhiều byte[] ngắn hạn có thể gây GC pressure nhưng không làm retained heap tăng.

Ngược lại, chỉ một số ít array lớn được cache có thể giữ phần lớn heap.

Cần phân biệt:

- Allocation rate: tốc độ tạo object theo thời gian.
- Allocation volume: tổng dung lượng được cấp phát.
- Live set: object còn sống tại một thời điểm.
- Retained size: dung lượng chỉ có thể được thu hồi nếu một object/root cụ thể không còn giữ tham chiếu.

JFR phù hợp để xem hoạt động allocation; heap dump và dominator tree phù hợp để tìm object đang giữ heap.

## 10. Điều tra humongous allocation với G1

### 10.1. Xem region size và flags

Dùng:

~~~bash
jcmd PID VM.flags
jcmd PID VM.info
~~~

Tìm flag G1HeapRegionSize nếu được hiển thị. Có thể xem flags đầy đủ:

~~~bash
jcmd PID VM.flags -all
~~~

Region size được JVM chọn theo heap và ergonomic policy nếu không được chỉ định rõ. Khi so sánh hai môi trường, ghi lại region size của từng tiến trình.

### 10.2. Bật GC log cho G1

Ví dụ:

~~~bash
java -Xlog:gc*=info,gc+heap=debug,gc+humongous=debug -jar app.jar
~~~

Tag gc+humongous có thể không tồn tại hoặc khác mức chi tiết ở một số bản JDK. Nếu JVM từ chối tag, xem java -Xlog:help và dùng log GC/heap phù hợp với phiên bản.

Các thông tin cần tìm:

- Humongous regions trước và sau collection.
- Thời điểm humongous allocation.
- Region free và old occupancy.
- Concurrent marking cycle.
- Evacuation failure hoặc Full GC.
- Allocation failure và thời gian pause.

### 10.3. Xem heap summary

Với tiến trình đang chạy:

~~~bash
jcmd PID GC.heap_info
~~~

Lệnh cho thông tin heap tổng quát. Nó không nhất thiết phân tách mọi loại region chi tiết; kết hợp GC log để hiểu humongous usage.

Có thể dùng heap histogram:

~~~bash
jcmd PID GC.class_histogram
~~~

Histogram cho số lượng và tổng shallow size theo class. Một số cách gọi có thể gây tác động đáng kể lên tiến trình; hãy cân nhắc môi trường production và phiên bản JDK trước khi chạy.

### 10.4. Phân tích heap dump

Heap dump giúp xác định:

- Những array lớn nhất.
- Class nào giữ reference tới array.
- Đường tham chiếu từ GC root.
- Object nào có retained size lớn.
- Array có được chia sẻ giữa nhiều thành phần không.
- Cache, queue hoặc ThreadLocal nào đang giữ dữ liệu.

Không phải heap dump nào cũng hiển thị nhãn "humongous" trực tiếp. Có thể phải suy ra từ kích thước object và region size của G1 tại thời điểm dump.

## 11. Các kiểu lỗi liên quan object lớn

### 11.1. OutOfMemoryError: Java heap space

Xảy ra khi JVM không thể cấp phát object trên Java heap sau các nỗ lực phù hợp. Nguyên nhân có thể là:

- Heap thực sự không đủ cho live set và allocation mới.
- Object lớn không thể được cấp phát.
- Humongous allocation cần region liên tiếp nhưng không tìm được.
- Object graph bị giữ lâu hoặc leak.
- Allocation rate vượt khả năng thu hồi của GC.

Không thể kết luận chỉ tăng -Xmx là đủ. Nếu object bị giữ bởi static cache hoặc queue không giới hạn, heap lớn hơn chỉ trì hoãn lỗi.

### 11.2. GC overhead limit exceeded

Thông báo này xuất hiện khi JVM dành phần lớn thời gian cho GC nhưng thu hồi được rất ít heap theo tiêu chí của runtime. Nó có thể liên quan live set quá lớn, allocation rate cao hoặc heap quá nhỏ.

Đây không phải lỗi riêng của TLAB hay humongous allocation. Cần xem GC log, live set và allocation profile.

### 11.3. Evacuation failure và to-space exhausted

Trong collector có evacuation, GC cần vùng đích để di chuyển object sống. Nếu không đủ không gian đích, có thể xảy ra evacuation failure hoặc to-space exhausted.

Đây là vấn đề không gian và khả năng di chuyển object trong GC, khác với việc một object không vừa TLAB khi mutator cấp phát.

### 11.4. Requested array size exceeds VM limit

Khi yêu cầu array vượt giới hạn kích thước mà JVM hỗ trợ, JVM có thể ném OutOfMemoryError với thông báo Requested array size exceeds VM limit. Đây là giới hạn kích thước array, khác với trường hợp heap còn ít dung lượng.

Giảm kích thước mỗi array, chia dữ liệu thành chunk hoặc dùng streaming có thể giải quyết nếu thiết kế cho phép.

### 11.5. Một request tạo array rất lớn

Ví dụ:

~~~java
byte[] data = new byte[contentLength];
~~~

Nếu contentLength đến từ request bên ngoài mà không có giới hạn, một request có thể yêu cầu cấp phát array rất lớn. Rủi ro gồm:

- Humongous allocation trên G1.
- Tăng old occupancy.
- Pause hoặc GC cycle bất thường.
- OOME khi nhiều request đồng thời.
- DoS bằng cách gửi kích thước dữ liệu lớn.

Nên kiểm tra kích thước trước khi cấp phát và giới hạn concurrency cho các request xử lý payload lớn.

## 12. Chiến lược giảm áp lực object lớn

### 12.1. Chunking: chia dữ liệu thành phần nhỏ

Thay vì giữ một array rất lớn, có thể chia dữ liệu thành các chunk:

~~~java
static final int CHUNK_SIZE = 256 * 1024;

List<byte[]> chunks = new ArrayList<>();

while (hasMoreData()) {
    byte[] chunk = readNextChunk(CHUNK_SIZE);
    chunks.add(chunk);
}
~~~

Kích thước chunk cần được chọn theo workload và collector. Chia chunk không tự động giảm tổng bộ nhớ nếu vẫn giữ tất cả chunk cùng lúc; lợi ích rõ nhất khi có thể xử lý rồi giải phóng từng phần.

### 12.2. Streaming thay vì buffer toàn bộ

Ví dụ xử lý file:

~~~java
try (InputStream input = Files.newInputStream(path);
     OutputStream output = Files.newOutputStream(target)) {

    byte[] buffer = new byte[64 * 1024];
    int read;

    while ((read = input.read(buffer)) != -1) {
        output.write(buffer, 0, read);
    }
}
~~~

Streaming giữ một buffer giới hạn thay vì tạo array bằng kích thước toàn file. Đây thường là cách tốt cho file, network payload và serialization lớn.

### 12.3. Giới hạn kích thước đầu vào

Với HTTP request hoặc message, cần giới hạn:

- Content-Length tối đa.
- Tổng bytes thực đọc, kể cả khi header không đáng tin.
- Kích thước giải nén sau decompression.
- Số phần tử khi parse collection.
- Độ sâu hoặc số node khi parse cấu trúc lồng nhau.
- Số request payload lớn được xử lý đồng thời.

Giới hạn ở nhiều tầng giúp tránh một request nhỏ nén thành dữ liệu rất lớn hoặc một message khai báo kích thước sai.

### 12.4. Tái sử dụng buffer có kiểm soát

Buffer reuse có thể giảm allocation rate nếu object được tái sử dụng trong phạm vi an toàn. Tuy nhiên, pool có thể giữ buffer lớn lâu hơn cần thiết và làm tăng live set.

Nguyên tắc:

- Giới hạn số lượng và kích thước buffer trong pool.
- Tránh giữ buffer lớn sau một request hiếm.
- Xóa hoặc thay thế buffer vượt ngưỡng retention.
- Không chia sẻ buffer mutable giữa nhiều thread nếu thiếu đồng bộ.
- Đo retained heap và allocation rate trước/sau khi thêm pool.

Object pooling không phải tối ưu mặc định cho mọi object Java. Tạo object nhỏ trong TLAB thường rẻ; pool có thể làm tăng phức tạp và thời gian sống của object.

### 12.5. DirectByteBuffer và bộ nhớ ngoài heap

DirectByteBuffer có thể hữu ích cho I/O native hoặc thư viện yêu cầu buffer ngoài heap:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
~~~

Nó giảm một số bước copy trong một số đường I/O, nhưng không làm biến mất chi phí bộ nhớ. Direct memory có giới hạn riêng, thường liên quan MaxDirectMemorySize và quản lý native memory. Reference Java tới buffer vẫn nằm trên heap; vùng dữ liệu backing nằm ngoài heap.

Nếu chuyển một array lớn thành direct buffer mà không quản lý vòng đời, ứng dụng có thể chuyển từ Java heap pressure sang native memory pressure. Cần theo dõi cả hai.

## 13. Tuning TLAB và collector

### 13.1. Xem flags trước khi thay đổi

Các flags liên quan TLAB có thể gồm:

- UseTLAB.
- ResizeTLAB.
- TLABSize.
- MinTLABSize.
- TLABWasteTargetPercent.
- TLABRefillWasteFraction.

Không phải mọi flag đều có mặt hoặc có cùng ý nghĩa trên mọi JDK/vendor. Hãy kiểm tra:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Với tiến trình đang chạy:

~~~bash
jcmd PID VM.flags -all
~~~

### 13.2. Khi nào nên điều chỉnh TLAB?

Chỉ xem xét tuning nếu dữ liệu cho thấy:

- Refill rate cao gây slow path đáng kể.
- TLAB waste lớn so với allocation volume.
- Nhiều thread tạo object nhỏ với pattern ổn định.
- Có chênh lệch rõ trong profile giữa các thread.

Không nên tăng TLAB size chỉ vì thấy nhiều refill. TLAB lớn có thể giảm refill nhưng làm waste tăng và giữ nhiều Eden space trong các thread ít hoạt động.

### 13.3. Tắt TLAB để chẩn đoán

Có thể so sánh trong môi trường thử nghiệm:

~~~bash
java -XX:-UseTLAB -jar app.jar
~~~

Việc tắt TLAB thường làm thay đổi đường cấp phát và contention; đây là thí nghiệm chẩn đoán, không phải khuyến nghị production. So sánh cùng workload, cùng JDK và cùng heap constraints.

### 13.4. Chọn region size của G1

Có thể xem hoặc thử region size với flag:

~~~bash
java -XX:G1HeapRegionSize=4m -jar app.jar
~~~

Kích thước region ảnh hưởng ngưỡng humongous vì ngưỡng bằng một nửa region. Region lớn hơn làm ngưỡng humongous tăng, nhưng cũng thay đổi số region tổng thể và các chính sách GC khác.

Không nên tăng region size chỉ để đẩy một array ra khỏi humongous category. Cần đánh giá:

- Kích thước và tần suất object lớn.
- Số region free và khả năng liên tiếp.
- Internal fragmentation ở region cuối.
- Heap size và live set.
- Pause time, throughput và concurrent GC CPU.
- Hành vi của workload sau thay đổi.

### 13.5. Đánh giá trước/sau tuning

Dùng cùng bộ workload và ghi nhận:

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Allocation rate (MB/s) | Đo | Đo |
| TLAB refills/s | Đo | Đo |
| Slow allocations/s | Đo | Đo |
| TLAB waste (%) | Đo | Đo |
| Humongous regions | Đo | Đo |
| Young GC frequency | Đo | Đo |
| Full GC count/time | Đo | Đo |
| p95/p99 latency | Đo | Đo |
| Peak heap occupancy | Đo | Đo |

Không đánh giá chỉ dựa vào số lần refill hoặc kích thước object. Mục tiêu cuối là giảm chi phí runtime mà vẫn giữ latency, throughput và memory headroom phù hợp.

## 14. Quy trình chẩn đoán allocation ngoài TLAB và object lớn

### Bước 1: Xác nhận JVM và collector

Thu thập:

~~~bash
java -version
jcmd PID VM.flags
jcmd PID VM.info
~~~

Ghi lại vendor, JDK version, collector, heap size, region size nếu dùng G1 và các flags TLAB.

### Bước 2: Bật GC/TLAB log

Ví dụ:

~~~bash
java -Xlog:gc*=info,gc+tlab=debug -jar app.jar
~~~

Nếu dùng G1 và tag humongous được hỗ trợ, bổ sung mức log phù hợp. Không bật trace toàn bộ trong thời gian dài trên production nếu chưa đánh giá lượng log và overhead.

### Bước 3: Thu JFR trong một khoảng đại diện

~~~bash
jcmd PID JFR.start name=alloc settings=profile duration=60s filename=alloc.jfr
~~~

Xem allocation sample và stack trace để xác định class cùng call path tạo nhiều dữ liệu.

### Bước 4: Đối chiếu kích thước object

Với class cụ thể, dùng JOL hoặc phân tích class layout để ước lượng size. Với array, tính header, length, element size và alignment.

Không lấy riêng kích thước payload làm kích thước object.

### Bước 5: Xác định object có sống lâu không

Nếu allocation rate cao nhưng heap sau GC thấp, vấn đề có thể là churn. Nếu heap sau GC tăng, tìm retained object qua heap dump và GC root path.

### Bước 6: Với G1, kiểm tra humongous regions

Đối chiếu region size, ngưỡng một nửa region, số humongous regions và thời điểm allocation failure. Xác định có đủ region liên tiếp hay không.

### Bước 7: Chọn thay đổi phù hợp

- Churn cao: giảm object tạm hoặc tránh copy.
- Array lớn ngắn hạn: streaming/chunking, giới hạn concurrency.
- Array lớn bị giữ lâu: sửa cache/queue/reference retention.
- TLAB refill/waste bất hợp lý: xem lại allocation pattern và tuning sau khi đo.
- Humongous fragmentation: xem lại kích thước payload, region policy và collector.
- Direct memory pressure: theo dõi MaxDirectMemorySize và vòng đời buffer.

### Bước 8: Xác minh bằng cùng workload

Chạy lại recording và GC log sau thay đổi. So sánh allocation rate, live set, humongous region count, pause, throughput và tail latency.

## 15. Những nhầm lẫn cần tránh

1. **Cho rằng allocation outside TLAB đồng nghĩa humongous object.** Outside TLAB chỉ mô tả đường cấp phát; humongous là phân loại riêng của G1.
2. **Cho rằng mọi TLAB allocation failure đều tạo slow allocation cuối cùng.** JVM có thể refill TLAB rồi tiếp tục cấp phát trong vùng mới.
3. **Cho rằng TLAB là heap riêng của thread.** TLAB là một đoạn heap được dành riêng cho allocation của thread.
4. **Cho rằng object ngoài TLAB luôn được cấp thẳng vào old generation.** Vị trí và chính sách phụ thuộc collector; không có quy tắc chung như vậy.
5. **Cho rằng ngưỡng humongous áp dụng cho mọi collector.** Ngưỡng một nửa region là quy tắc G1.
6. **Cho rằng G1 chỉ cần tổng region free đủ là cấp được humongous object.** G1 cần một chuỗi region liên tiếp.
7. **Cho rằng vùng dư cuối humongous object có thể luôn dùng cho object khác.** Phần dư có thể gây internal fragmentation.
8. **Cho rằng mọi humongous object đều được thu hồi ngay trong GC tiếp theo.** Reclaim phụ thuộc reachability, pha GC và điều kiện collector.
9. **Cho rằng nhiều TLAB refill luôn là vấn đề.** Cần xem cả waste, allocation rate và chi phí slow path.
10. **Cho rằng tăng TLAB size luôn tăng throughput.** TLAB lớn có thể làm waste tăng và chiếm Eden lâu hơn.
11. **Cho rằng tắt TLAB là cách tối ưu production.** Đây chủ yếu là phép thử so sánh đường cấp phát.
12. **Cho rằng PLAB và TLAB giống nhau.** TLAB phục vụ mutator; PLAB phục vụ GC worker trong một số pha copy/promotion.
13. **Cho rằng object lớn chỉ tốn dung lượng heap.** Zeroing, memory bandwidth, GC scan và fragmentation cũng có thể đáng kể.
14. **Cho rằng direct buffer không cần quản lý memory.** Dữ liệu backing nằm ngoài heap nhưng vẫn tiêu thụ native memory.
15. **Cho rằng allocation rate cao đồng nghĩa memory leak.** Allocation churn và retained memory là hai vấn đề khác nhau.
16. **Cho rằng heap dump luôn hiển thị humongous label.** Thường phải đối chiếu object size với region size và GC log.
17. **Cho rằng tăng -Xmx luôn giải quyết humongous allocation failure.** Nếu thiếu region liên tiếp hoặc object bị giữ lâu, tăng heap có thể chỉ trì hoãn vấn đề.
18. **Cho rằng một kết quả JFR sample là tổng allocation chính xác.** Sampling là dữ liệu ước lượng; cần hiểu event và weighting trước khi ngoại suy.

## Kết luận

TLAB giúp thread ứng dụng cấp phát object nhỏ bằng cách tăng con trỏ trong vùng heap riêng, giảm tranh chấp trên đường cấp phát chung. Khi object không vừa TLAB, JVM có thể refill hoặc cấp phát ngoài TLAB qua slow path. Outside TLAB là mô tả đường cấp phát, không phải phân loại kích thước object.

Với G1, object có kích thước từ một nửa region trở lên là humongous và cần một chuỗi region liên tiếp. Cơ chế này có thể gây internal fragmentation ở region cuối, khó cấp phát khi region free bị phân tán và kích hoạt GC khi thiếu đoạn liên tiếp. Các collector khác có chính sách object lớn riêng, vì vậy không áp dụng ngưỡng G1 cho mọi JVM.

Khi điều tra, hãy kết hợp GC/TLAB log, JFR allocation stack trace, region statistics, jcmd và heap dump. Phân biệt allocation churn với retained memory, đo kích thước object thực tế và chọn giải pháp như streaming, chunking, giới hạn payload hoặc điều chỉnh collector sau khi benchmark.
