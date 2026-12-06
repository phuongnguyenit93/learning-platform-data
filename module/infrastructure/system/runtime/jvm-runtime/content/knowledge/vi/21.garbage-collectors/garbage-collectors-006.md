# Đối tượng humongous và áp lực phân vùng trong G1

Garbage-First (G1) chia Java heap thành nhiều vùng nhớ có kích thước bằng nhau gọi là **region**. Cách tổ chức này giúp G1 chọn tập region cần thu gom thay vì phải xử lý toàn bộ heap trong mỗi collection. Tuy nhiên, object lớn tạo ra một trường hợp đặc biệt: nếu kích thước object bằng hoặc lớn hơn một nửa region, G1 xem nó là **humongous object**.

Humongous object được cấp phát theo cách riêng trong vùng old generation và cần một dãy region liên tiếp đủ chỗ chứa object. Vì vậy, tổng số region còn trống chưa chắc bảo đảm một allocation lớn thành công. Heap có thể còn nhiều free region nhưng bị chia thành các đoạn rời rạc; đây là áp lực do phân mảnh ngoài. Ngoài ra, phần trống còn lại ở region cuối cùng của một humongous object tạo ra phân mảnh trong.

Bài học này giải thích mô hình region của G1, ngưỡng humongous, cách cấp phát qua nhiều region, tác động đến GC và latency, cách đọc log/JFR/heap evidence, cùng các lựa chọn thiết kế và tuning để giảm áp lực phân vùng.

## 1. G1 tổ chức heap theo region

G1 không chia heap thành một Eden liên tục, một Survivor liên tục và một Old Generation liên tục như cách mô tả của các collector thế hệ cổ điển. Thay vào đó, heap được chia thành các region có kích thước bằng nhau. Tại từng thời điểm, mỗi region có vai trò như Eden, Survivor, Old, Humongous hoặc Free.

~~~mermaid
flowchart TD
    H["G1 heap"] --> R["Các region cùng kích thước"]
    R --> E["Eden regions"]
    R --> S["Survivor regions"]
    R --> O["Old regions"]
    R --> U["Humongous regions"]
    R --> F["Free regions"]
~~~

Region size được chọn khi JVM khởi động. HotSpot thường chọn theo ergonomics dựa trên heap size, trong khoảng 1 MiB đến 32 MiB và là lũy thừa của hai. Mục tiêu là có số lượng region đủ để G1 quản lý heap ở mức hạt phù hợp; một mục tiêu thường được dùng trong ergonomics là xấp xỉ vài nghìn region.

Có thể đặt region size tường minh bằng:

~~~bash
-XX:G1HeapRegionSize=4m
~~~

Tham số này là cấu hình khởi động. Muốn đổi region size cần khởi động lại JVM. Không nên đặt chỉ dựa trên một lần quan sát vì thay đổi kích thước region đồng thời thay đổi ngưỡng humongous, số region trong heap và mức lãng phí do làm tròn allocation.

### 1.1. Vai trò của region

G1 chọn region vào collection set theo mục tiêu thời gian pause và lợi ích thu hồi dự kiến. Một số khái niệm:

- **Eden:** region nhận allocation của object mới trong young generation.
- **Survivor:** region chứa object sống sót qua young collection.
- **Old:** region chứa object đã được promote hoặc được cấp phát trực tiếp theo cơ chế đặc biệt.
- **Humongous:** region được dành cho một object lớn đạt ngưỡng humongous.
- **Free:** region chưa chứa object đang được quản lý như một vùng đã cấp phát.

Vai trò region thay đổi theo chu kỳ GC. Một region từng là Eden có thể trở thành Free sau evacuation; một region Free có thể được dùng làm Survivor hoặc Old ở collection tiếp theo.

### 1.2. Region size không phải object size

Region là đơn vị quản lý heap, không phải giới hạn kích thước object. Object có thể nhỏ hơn, bằng hoặc lớn hơn region. Khi object vượt ngưỡng humongous, G1 dùng một hoặc nhiều region liên tiếp để chứa nó.

## 2. Humongous object là gì?

Trong G1, một object được xem là humongous khi kích thước của nó **lớn hơn hoặc bằng 50% kích thước region**. Kích thước object được tính theo footprint trong heap, bao gồm header và phần căn chỉnh, không chỉ số byte payload mà lập trình viên khai báo.

Ví dụ nếu region size là 4 MiB, ngưỡng humongous là:

```text
threshold = 0.5 * 4 MiB = 2 MiB
```

Object có footprint từ 2 MiB trở lên thuộc nhóm humongous. Một mảng `byte[]` có payload xấp xỉ 2 MiB có thể vượt ngưỡng sau khi cộng object header và alignment; cần xét footprint thực tế.

### 2.1. Các loại object thường tạo áp lực humongous

- Mảng byte lớn dùng để giữ toàn bộ file hoặc request body.
- Mảng char lớn dùng để giữ văn bản đã decode.
- Mảng object lớn hoặc cấu trúc dữ liệu dạng bảng.
- Buffer lớn được tạo cho serialization, compression hoặc image processing.
- Snapshot, batch hoặc cache entry chứa payload rất lớn.
- Các bản sao tạm thời được tạo trong quá trình encode/decode.

Không phải mọi object lớn trong ứng dụng đều chắc chắn là humongous. Phải so kích thước object với region size của JVM đang chạy.

### 2.2. Vì sao ngưỡng là một nửa region?

Nếu object chiếm ít nhất nửa region, phần còn lại của region khó được dùng hiệu quả cho object khác theo cách cấp phát thông thường. G1 xử lý object này bằng humongous region để quản lý một object lớn như một allocation riêng.

Ngưỡng 50% là quy tắc của G1, không phải quy tắc chung của mọi collector hay mọi JVM.

## 3. Humongous object dùng các region liên tiếp

Humongous object được cấp phát trực tiếp vào old generation theo cơ chế riêng. G1 cần một dãy region liên tiếp đủ chứa toàn bộ object:

- Region đầu tiên được đánh dấu là **Humongous Start**.
- Các region tiếp theo, nếu cần, được đánh dấu là **Humongous Continuation**.
- Một object có thể chiếm một region nếu kích thước nằm từ nửa region đến hết region.
- Object lớn hơn region sẽ trải qua nhiều region liên tiếp.

~~~mermaid
flowchart LR
    A["Humongous Start"] --> B["Humongous Continuation"]
    B --> C["Humongous Continuation"]
    C --> D["Phần trống cuối region"]
~~~

Sơ đồ biểu diễn object chiếm ba region liên tiếp. Phần cuối region cuối cùng có thể không đủ lớn để chứa một object khác và trở thành phần dung lượng lãng phí trong allocation đó.

### 3.1. Tính số region cần thiết

Với object có footprint `S` và region size `R`, số region cần thiết xấp xỉ:

```text
N = ceil(S / R)
```

Ví dụ:

- Region size: 2 MiB.
- Object footprint: 5 MiB.
- Số region cần: `ceil(5 / 2) = 3`.
- Dung lượng được dành: 6 MiB.
- Phần trống cuối dãy: khoảng 1 MiB.

Đây là phép tính minh họa; footprint thực tế và alignment có thể làm kết quả lệch một ít.

### 3.2. Ví dụ object nằm ngay dưới và trên ngưỡng

Giả sử region size là 4 MiB:

| Object footprint | So với ngưỡng 2 MiB | Cách phân loại |
|---:|---|---|
| 1,5 MiB | Nhỏ hơn 50% | Không humongous |
| 1,9 MiB | Nhỏ hơn 50% | Không humongous |
| 2,1 MiB | Lớn hơn hoặc bằng 50% | Humongous |
| 3,8 MiB | Lớn hơn hoặc bằng 50% | Humongous |
| 5 MiB | Lớn hơn hoặc bằng 50% | Humongous, cần hai region |

Object 2,1 MiB chỉ cần một region 4 MiB nhưng vẫn được phân loại humongous. Object 5 MiB cần hai region liên tiếp.

## 4. Hai dạng phân mảnh cần phân biệt

Áp lực region đến từ cả phân mảnh trong và phân mảnh ngoài.

### 4.1. Phân mảnh trong (internal fragmentation)

Phân mảnh trong là phần dung lượng còn thừa bên trong các region đã được dành cho humongous object. Ví dụ object 5 MiB cần ba region 2 MiB, tổng dung lượng dành là 6 MiB; khoảng 1 MiB cuối cùng không thể dùng cho allocation khác trong dãy đó.

Với object chỉ nhỉnh hơn một nửa region, phần lãng phí trong region có thể gần một nửa region. Khi có hàng nghìn object nằm sát ngưỡng, lượng dung lượng bị dành nhưng không chứa payload có thể đáng kể.

### 4.2. Phân mảnh ngoài (external fragmentation)

Phân mảnh ngoài xảy ra khi free regions tồn tại nhưng không tạo thành một dãy liên tiếp đủ dài cho object tiếp theo.

Ví dụ heap còn sáu free regions nhưng phân bố như sau:

~~~text
Index:   0 1 2 3 4 5 6 7 8 9
State:   F H F F H F H F F H
~~~

Có sáu region Free, nhưng dãy Free liên tiếp dài nhất chỉ là hai region. Một object cần ba region liên tiếp có thể không được cấp phát dù tổng free capacity là 12 MiB nếu mỗi region 2 MiB.

### 4.3. Tổng free heap không nói hết khả năng cấp phát

Hai trạng thái sau có cùng số free regions nhưng khả năng cấp phát khác nhau:

~~~text
Trạng thái A: F F F F H H H H
Trạng thái B: F H F H F H F H
~~~

Nếu cần bốn region liên tiếp, trạng thái A có thể đáp ứng; trạng thái B không có dãy đủ dài. Vì thế, chỉ nhìn phần trăm heap used hoặc tổng free heap là chưa đủ để kết luận G1 có thể cấp phát humongous object.

## 5. Tác động của humongous allocation đến G1

Humongous allocation tạo áp lực lên old generation và cấu trúc region. Tùy trạng thái heap, nó có thể:

- Tiêu thụ nhiều region trong một lần cấp phát.
- Làm giảm số region Free và khả năng tạo dãy liên tiếp.
- Tăng phần dung lượng lãng phí ở region cuối cùng.
- Kích hoạt hoặc thúc đẩy chu kỳ concurrent marking khi occupancy vượt ngưỡng khởi động.
- Làm tăng tần suất collection hoặc tạo áp lực dẫn tới Full GC nếu không thu hồi được region cần thiết.
- Tạo pause hoặc allocation latency bất thường khi G1 phải tìm cách thu hồi đủ vùng.

### 5.1. Humongous allocation có thể kích hoạt concurrent marking

G1 theo dõi occupancy và có thể bắt đầu concurrent marking khi heap occupancy đạt ngưỡng khởi động (IHOP), bao gồm trường hợp humongous allocation làm occupancy tăng nhanh. Với adaptive IHOP, ngưỡng hiệu lực có thể được JVM điều chỉnh theo hành vi ứng dụng.

Concurrent marking giúp xác định object nào còn sống trong old generation để chuẩn bị thu hồi. Nó không đồng nghĩa mọi humongous allocation đều gây một Full GC hoặc một pause lớn ngay lập tức.

### 5.2. Khi không có đủ region liên tiếp

Nếu không tìm được dãy region liên tiếp đủ dài, G1 có thể thử thu hồi thêm vùng qua collection phù hợp. Kết quả phụ thuộc live set, trạng thái marking, region layout và JDK:

1. Collection có thể giải phóng các region chứa object đã chết.
2. Một số JDK/configuration có thể eager reclaim một số humongous object đã xác định là không còn reachable trong young collection.
3. Concurrent marking và cleanup có thể thu hồi thêm old/humongous regions.
4. Nếu vẫn không đáp ứng allocation, JVM có thể đi đến Full GC hoặc báo lỗi cấp phát.

Không nên dựa vào eager reclaim như một bảo đảm cho mọi object hay mọi phiên bản. Hãy đọc log và tài liệu collector đúng JDK.

### 5.3. Humongous object và evacuation

G1 ưu tiên evacuation theo region và pause target. Humongous regions được xử lý đặc biệt vì một object có thể trải qua nhiều region; không nên giả định chúng được di chuyển giống object nhỏ trong Eden/Survivor ở mọi young/mixed pause.

Các phiên bản G1 có thể cải thiện cách xử lý humongous object. Khi cần hiểu chính xác một pause hoặc Full GC, hãy xem GC log của phiên bản đang chạy thay vì suy luận chỉ từ tên region.

### 5.4. Object chết không nhất thiết được thu hồi ngay

Một humongous object không còn được ứng dụng sử dụng có thể vẫn chưa được thu hồi cho đến khi collector xác định được nó không còn reachable và hoàn tất cơ chế reclaim phù hợp. Việc gán biến thành `null` không lập tức trả region về Free.

Nếu object vẫn được giữ bởi static field, cache, queue, thread-local hoặc request context, nó vẫn live và tiếp tục chiếm humongous regions.

## 6. Vì sao allocation pattern quan trọng?

Hai ứng dụng cùng có heap size và tổng số byte allocation giống nhau vẫn có thể tạo áp lực G1 khác nhau:

- Ứng dụng A tạo nhiều object nhỏ, phần lớn chết trong young generation.
- Ứng dụng B tạo các mảng lớn vượt ngưỡng humongous, mỗi mảng chiếm một hay nhiều old regions.

G1 có thể xử lý allocation nhỏ bằng TLAB và young collection tương đối hiệu quả. Humongous allocation bỏ qua đường allocation thông thường của Eden và yêu cầu một dãy region liên tiếp trong old generation.

### 6.1. Các pattern thường gây áp lực

**Đọc toàn bộ file vào một mảng**

~~~java
byte[] content = Files.readAllBytes(path);
process(content);
~~~

Nếu file lớn, `content` có thể trở thành humongous object. Nếu đồng thời nhiều request đọc file, nhiều dãy region sẽ bị dành cùng lúc.

**Tạo nhiều bản sao**

~~~java
byte[] compressed = compress(content);
byte[] encoded = Base64.getEncoder().encode(compressed);
~~~

Mỗi bước có thể tạo thêm mảng lớn. Trong lúc các bản sao cùng reachable, live humongous footprint tăng mạnh.

**Buffer theo batch không giới hạn**

~~~java
List<byte[]> batches = new ArrayList<>();
while (hasMoreData()) {
    batches.add(readNextLargeBatch());
}
~~~

Nếu batch lớn và được giữ đến cuối job, old/humongous regions có thể bị chiếm lâu.

### 6.2. Object lớn nhưng sống ngắn

Object sống ngắn vẫn có thể tạo áp lực vì allocation cần region liên tiếp ngay tại thời điểm tạo. Nếu allocation rate cao, G1 phải liên tục tìm và thu hồi các region phù hợp. Điều này có thể làm GC hoạt động thường xuyên dù sau mỗi chu kỳ phần lớn object đã chết.

### 6.3. Object lớn và sống lâu

Object sống lâu giữ các humongous regions qua nhiều chu kỳ. Nếu nhiều object lớn có vòng đời khác nhau, các dãy region được giải phóng ở các thời điểm khác nhau và có thể tạo layout khó cấp phát cho object lớn tiếp theo.

## 7. Object chứa reference và remembered sets

Một humongous object có thể là mảng primitive như `byte[]`, hoặc mảng/object structure chứa reference như `Object[]`. Loại object có reference tạo thêm công việc theo dõi quan hệ tham chiếu giữa các region.

G1 dùng remembered sets và card information để theo dõi một số reference đi qua ranh giới region, giúp collection không phải quét toàn bộ heap. Với object lớn chứa nhiều reference, số lượng reference và pattern ghi có thể làm tăng chi phí remembered-set/card processing.

Phân biệt:

- Mảng primitive lớn chủ yếu tạo áp lực dung lượng và contiguous region allocation.
- Mảng object lớn vừa chiếm region vừa có thể chứa rất nhiều reference cần theo dõi.
- Object graph giữ các mảng lớn live có thể khiến humongous regions không được thu hồi.

Không nên kết luận mọi humongous object đều tạo remembered-set overhead giống nhau. Loại field, cách object được ghi và JDK/collector ảnh hưởng đến chi phí thực tế.

## 8. Đọc GC log để nhận diện humongous pressure

GC log là nguồn bằng chứng quan trọng vì nó cho thấy region counts, collection phases và thời điểm allocation/GC. Trên JDK 9+, unified logging được cấu hình bằng `-Xlog`.

### 8.1. Bật GC và heap logging

Ví dụ:

~~~bash
java \
  -Xlog:gc*,gc+heap=debug:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

Log chi tiết hơn về region có thể tạo lượng output lớn. Chỉ bật mức trace khi cần điều tra ngắn hạn và đã đánh giá dung lượng.

Trên JDK 8, cú pháp thường gặp:

~~~bash
java \
  -XX:+PrintGCDetails \
  -XX:+PrintGCTimeStamps \
  -Xloggc:gc.log \
  -jar service.jar
~~~

Option logging thay đổi giữa JDK và vendor. Xác minh flag trên runtime thực tế trước khi dùng.

### 8.2. Tìm số lượng humongous regions

Trong G1 GC log, có thể gặp dòng dạng:

~~~text
[gc,heap] GC(42) Humongous regions: 18->12
~~~

Đây là ví dụ minh họa. Nó cho thấy số humongous regions giảm từ 18 xuống 12 trong collection được ghi nhận. Đừng đọc con số này như số object: một object có thể chiếm nhiều region.

Theo dõi:

- Humongous regions trước/sau collection.
- Old regions và Free regions.
- Heap occupancy và heap after-GC.
- Concurrent marking start/remark/cleanup.
- Allocation failure, evacuation failure hoặc Full GC.
- Pause duration và các phase chiếm thời gian.

### 8.3. Region count và free capacity

Ví dụ log tổng quan:

~~~text
[gc,heap] GC(42) Eden regions: 8->0(10)
[gc,heap] GC(42) Survivor regions: 1->2(2)
[gc,heap] GC(42) Old regions: 120->123
[gc,heap] GC(42) Humongous regions: 18->12
~~~

Các số liệu trên chỉ minh họa. Hãy xem xu hướng qua nhiều collection. Humongous regions giảm sau GC là dấu hiệu có vùng được reclaim; nếu chúng tăng liên tục và không giảm sau collection, cần điều tra allocation và reachability.

### 8.4. Dấu hiệu cần chú ý

- Humongous region count tăng nhanh trong workload.
- Free regions giảm dù heap used tổng thể chưa đạt max.
- Concurrent marking bắt đầu thường xuyên do occupancy tăng nhanh.
- Allocation stall hoặc GC pause trùng với burst object lớn.
- Full GC xuất hiện sau các lần humongous allocation thất bại.
- Heap after-GC tăng qua nhiều chu kỳ, cho thấy live data có thể đang tăng.

Một dấu hiệu riêng lẻ chưa đủ kết luận fragmentation. Hãy ghép region count, allocation stack, live set và thời điểm triệu chứng.

## 9. Dùng jstat, jcmd và JFR

Các công cụ khác giúp bổ sung thông tin cho GC log.

### 9.1. jstat

~~~bash
jstat -gcutil <pid> 1000 20
~~~

`jstat` giúp theo dõi utilization và GC counters theo thời gian. Nó không hiển thị đầy đủ contiguous free region layout hoặc object nào là humongous. Dùng để nhận diện xu hướng, không dùng làm bằng chứng duy nhất về fragmentation.

### 9.2. jcmd heap information

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
~~~

Các lệnh này giúp xem heap summary và JVM flags. Kiểm tra `G1HeapRegionSize`, collector đang dùng và các tham số liên quan. Command output phụ thuộc JDK; có thể xem:

~~~bash
jcmd <pid> help
~~~

### 9.3. Class histogram

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histogram giúp nhận diện class có nhiều instance hoặc shallow bytes lớn, ví dụ `byte[]`, `char[]` hoặc class chứa payload. Histogram không cho biết từng array có vượt ngưỡng humongous hay không nếu không có phân bố kích thước; nó cũng không chỉ ra object nào đang giữ array.

Một số cách lấy live histogram có thể gây GC hoặc quét heap và ảnh hưởng pause. Đánh giá impact trước khi chạy trên production.

### 9.4. Java Flight Recorder

JFR có thể giúp tìm allocation stack và tương quan với GC:

~~~bash
jcmd <pid> JFR.start name=g1-large-allocation settings=profile duration=120s filename=g1-large-allocation.jfr
~~~

Trong JMC, xem:

- Allocation events/samples theo class và stack.
- Object allocation outside TLAB nếu recording có event này.
- GC events, GC phases và heap summary.
- Thread execution samples quanh thời điểm allocation burst.
- Correlation giữa allocation, GC pause và request latency.

Event allocation có thể được sample hoặc chịu threshold. Không phải recording nào cũng ghi mọi allocation; hãy kiểm tra settings và event coverage.

## 10. Heap dump và phân tích object graph

Khi cần xác định object nào đang giữ humongous allocation, heap dump có thể giúp phân tích:

- Histogram theo class.
- Kích thước instance.
- Dominator tree.
- Path to GC Roots.
- Reference chain từ cache, static field, queue hoặc thread-local.

Ví dụ tạo heap dump:

~~~bash
jcmd <pid> GC.heap_dump /secure-diagnostics/g1-heap.hprof
~~~

Heap dump có thể gây pause, Full GC tùy command/options/JDK và tạo file rất lớn. Kiểm tra help của command, dung lượng đĩa và cửa sổ vận hành trước khi chạy.

### 10.1. Histogram không đủ để chứng minh humongous object

Histogram có thể cho biết có nhiều `byte[]` với tổng shallow bytes lớn, nhưng không cho biết phân bố kích thước của từng array. Với region 4 MiB, 1.024 array 64 KiB và 32 array 2 MiB có payload xấp xỉ 64 MiB trong cả hai trường hợp; nhóm array 2 MiB có thể vượt ngưỡng humongous sau khi tính header/alignment, còn nhóm array 64 KiB thì không. Vì vậy tổng byte giống nhau vẫn có thể tạo áp lực region rất khác nhau.

Để tìm humongous object, cần xem instance size hoặc allocation stack/size distribution bằng công cụ phù hợp. MAT có thể hỗ trợ xem kích thước từng instance và đường giữ object.

### 10.2. Shallow size và retained size

- **Shallow size:** kích thước bản thân object.
- **Retained size:** lượng heap có thể được thu hồi nếu object/dominator không còn giữ các object phụ thuộc.

Một mảng lớn có shallow size cao có thể là humongous object. Nhưng nếu nó được giữ bởi cache hoặc session, retained graph có thể lớn hơn nhiều. Xác định cả object size lẫn đường reachability để phân biệt allocation burst với retention.

### 10.3. Bảo vệ heap dump

Heap dump có thể chứa payload, token, session, dữ liệu cá nhân và nội dung cache. Lưu ở nơi có quyền truy cập hạn chế, mã hóa khi chuyển/lưu, đặt retention và không chia sẻ rộng rãi.

## 11. Quy trình điều tra humongous allocation

Một quy trình có thể lặp lại:

1. Xác nhận JVM đang dùng G1 và lấy region size thực tế.
2. Xác định thời điểm latency, allocation stall hoặc GC bất thường.
3. Bật/thu thập GC log với heap/region information phù hợp.
4. Theo dõi humongous regions, old regions và free regions qua nhiều collection.
5. Dùng JFR để tìm class và stack allocation lớn.
6. Kiểm tra object size distribution; histogram chỉ là bước sàng lọc.
7. Nếu cần, tạo heap dump và tìm dominator/path to GC roots.
8. Xác định object sống ngắn hay sống lâu, một object hay nhiều object đồng thời.
9. Thử thay đổi thiết kế hoặc region size trong môi trường đại diện.
10. So sánh throughput, tail latency, GC pause, allocation và memory footprint.

### 11.1. Ví dụ: API nhận request body lớn

Một API nhận file upload. Mỗi request đọc toàn bộ body vào `byte[]`, tạo bản sao để tính checksum và giữ object trong async queue.

Giả sử:

- Region size là 4 MiB.
- Mỗi request tạo một array 6 MiB.
- Một request tạo thêm bản sao 6 MiB.
- Có 30 request đang xử lý đồng thời.

Chỉ riêng hai array lớn cho mỗi request đã có thể giữ khoảng 360 MiB payload, chưa tính object overhead và các buffer khác. Mỗi array cần hai region 4 MiB; nhiều allocation đồng thời có thể làm tăng humongous regions và giảm free contiguous runs.

Hướng điều tra:

- GC log có humongous region count tăng theo upload burst không?
- JFR có allocation stack từ body buffering/checksum không?
- Queue giữ các array bao lâu?
- Request timeout có làm queue tiếp tục giữ payload không?
- Sau GC, humongous region count có giảm không?

Hướng thiết kế:

- Stream upload tới storage thay vì giữ toàn bộ body trong heap.
- Tính checksum theo chunk.
- Truyền reference tới file/object storage thay vì bản sao byte array.
- Giới hạn số upload đồng thời và queue capacity.
- Đặt giới hạn kích thước request.

### 11.2. Ví dụ: cache các mảng lớn

Cache giữ nhiều `byte[]` lớn trong static map. Humongous region count tăng rồi giữ ở mức cao, dù GC vẫn chạy.

Đây có thể là retention có chủ ý hoặc cache không có giới hạn. Kiểm tra:

- Cache maximum size và eviction policy.
- TTL có thực sự xóa entry không?
- Có reference khác giữ array sau eviction không?
- Cache có tạo bản sao không?
- Object có được dùng đồng thời bởi nhiều request không?

Tăng heap chỉ trì hoãn thời điểm cạn vùng nếu cache tiếp tục tăng không giới hạn.

## 12. Giảm áp lực bằng thay đổi allocation pattern

Biện pháp hiệu quả nhất thường là giảm số lượng và thời gian sống của object lớn.

### 12.1. Streaming thay vì materialize toàn bộ

Thay vì:

~~~java
byte[] data = Files.readAllBytes(path);
process(data);
~~~

Có thể đọc theo chunk:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    byte[] buffer = new byte[64 * 1024];
    int count;
    while ((count = input.read(buffer)) >= 0) {
        process(buffer, count);
    }
}
~~~

Ví dụ dùng buffer 64 KiB, nhỏ hơn ngưỡng humongous trong nhiều cấu hình G1 phổ biến. Kích thước buffer cần đo theo workload; không phải một con số cố định cho mọi ứng dụng.

### 12.2. Chia object lớn thành chunk

Thay một mảng rất lớn bằng nhiều chunk nhỏ có thể giảm nhu cầu một dãy region liên tiếp:

~~~java
List<byte[]> chunks = new ArrayList<>();
while (hasMoreData()) {
    chunks.add(readChunk(64 * 1024));
}
~~~

Chunking giảm contiguous allocation size nhưng không tự giảm tổng live bytes. Nếu giữ tất cả chunk trong một collection lâu dài, tổng heap vẫn bị chiếm và object graph có thể lớn. Cần kết hợp streaming, backpressure và release chunk sau khi xử lý.

### 12.3. Tránh copy không cần thiết

Các thao tác như `clone()`, `Arrays.copyOf()`, `ByteArrayOutputStream.toByteArray()` hoặc encode/decode có thể tạo thêm mảng lớn. Kiểm tra call path để giảm:

- Bản sao tạm thời.
- Buffer trung gian.
- Chuyển đổi String/byte[] nhiều lần.
- Serialization nhiều lượt.
- Giữ cả input lẫn output khi không cần.

### 12.4. Giới hạn concurrency và backpressure

Nếu một request tạo hai humongous arrays, giảm số request lớn xử lý đồng thời có thể giảm peak region pressure. Dùng bounded queue, semaphore, request size limit và backpressure.

Giảm concurrency có thể giảm throughput tối đa, vì vậy cần đo trade-off thay vì đặt giới hạn quá thấp.

### 12.5. Pooling có thể giúp hoặc làm tệ hơn

Pool large buffer có thể giảm allocation churn, nhưng pool giữ buffer sống lâu hơn và làm tăng old/humongous footprint. Pool không giới hạn có thể giữ hết heap.

Nếu dùng pool:

- Đặt giới hạn tổng bytes, không chỉ số lượng item.
- Có eviction và lifecycle rõ ràng.
- Không trả cùng buffer cho hai consumer đồng thời.
- Xóa reference sau khi release.
- Đo retained heap và humongous regions trước/sau.

Đừng thêm object pooling theo phản xạ khi chưa có allocation profile.

## 13. Điều chỉnh G1HeapRegionSize

Thay đổi region size làm thay đổi ngưỡng humongous:

```text
threshold = 0.5 * regionSize
```

Ví dụ object footprint 1,5 MiB:

| Region size | Ngưỡng humongous | Phân loại object 1,5 MiB |
|---:|---:|---|
| 2 MiB | 1 MiB | Humongous |
| 4 MiB | 2 MiB | Không humongous |
| 8 MiB | 4 MiB | Không humongous |

Tăng region size có thể đưa một số object ra khỏi nhóm humongous. Nhưng đây không phải tối ưu miễn phí.

### 13.1. Lợi ích có thể có

- Ngưỡng humongous cao hơn.
- Một số object trước đây cần humongous region có thể được cấp phát như object thường.
- Object lớn có thể cần ít region hơn.
- Giảm số lượng region phải quản lý trong một số workload.

### 13.2. Chi phí và trade-off

- Số region tổng thể giảm, làm collection set granularity thô hơn.
- Object nhỏ có thể làm lãng phí nhiều dung lượng trong region tùy allocation pattern.
- Object vẫn vượt ngưỡng sẽ tiếp tục là humongous và có thể lãng phí nhiều hơn ở region cuối.
- Evacuation và pause behavior có thể thay đổi.
- Region size lớn không giải quyết object graph bị giữ sống hoặc allocation burst quá lớn.

### 13.3. Khi nào nên thử?

Thử tăng region size khi:

- Có nhiều object nằm ngay trên ngưỡng humongous hiện tại.
- Humongous region pressure là vấn đề được log/JFR xác nhận.
- Workload có object size distribution tương đối ổn định.
- Có môi trường benchmark/canary để so sánh.

Không tăng region size chỉ vì heap used cao. Nếu object lớn hơn nhiều lần region size hoặc sống lâu do cache, tăng region size có thể không giải quyết nguyên nhân.

### 13.4. Cấu hình thử nghiệm

~~~bash
java -XX:+UseG1GC -XX:G1HeapRegionSize=4m -Xms4g -Xmx4g -jar service.jar
~~~

Ví dụ này đặt region size 4 MiB để thử nghiệm. Chọn giá trị theo heap size, object distribution và tài liệu JDK; không sao chép trực tiếp vào production.

## 14. Heap size, reserve và các flag liên quan

### 14.1. Tăng heap

Tăng `-Xmx` có thể tạo thêm region và tăng khả năng đáp ứng allocation. Tuy nhiên:

- Không loại bỏ internal fragmentation.
- Không bảo đảm có dãy region liên tiếp nếu layout vẫn phân mảnh.
- Có thể chỉ trì hoãn vấn đề nếu live set tăng không giới hạn.
- Tăng memory footprint của process và có thể vượt container limit.
- Có thể làm thời gian GC hoặc chi phí xử lý heap tăng.

Khi tăng heap, tính cả native memory, thread stacks, direct buffers, metaspace và giới hạn container.

### 14.2. G1ReservePercent

`-XX:G1ReservePercent` dành một phần heap làm reserve để hỗ trợ evacuation/to-space needs. Nó liên quan đến khả năng có vùng trống cho GC di chuyển object trong collection.

Reserve không phải một kho region liên tiếp chuyên dụng bảo đảm mọi humongous allocation thành công. Tăng reserve có thể giảm phần heap ứng dụng được phép sử dụng và không giải quyết thiết kế tạo object lớn.

### 14.3. InitiatingHeapOccupancyPercent và adaptive IHOP

IHOP điều khiển/ngưỡng liên quan đến lúc G1 bắt đầu concurrent marking. Trên các bản hỗ trợ adaptive IHOP, JVM có thể tự điều chỉnh ngưỡng theo hành vi heap.

Điều chỉnh IHOP có thể giúp marking bắt đầu sớm hơn để thu hồi old regions trước khi cạn vùng, nhưng không tạo ra contiguous free run nếu live objects vẫn chiếm các region xen kẽ. Không dùng IHOP như giải pháp trực tiếp cho mọi humongous allocation failure.

### 14.4. Không có một flag sửa được mọi fragmentation

Region pressure phụ thuộc đồng thời:

- Object size distribution.
- Allocation rate.
- Object lifetime/live set.
- Region size.
- Layout của free regions.
- Tần suất và hiệu quả marking/cleanup.
- Concurrency và workload burst.

Chọn flag trước khi xác định yếu tố chi phối thường chỉ làm thay đổi triệu chứng.

## 15. So sánh G1 với collector khác

G1 là collector region-based, có pause-time goal và xử lý humongous object bằng các region liên tiếp. Các collector khác có chiến lược quản lý object lớn khác nhau.

Nếu workload chủ yếu tạo object rất lớn và có latency requirement đặc biệt, có thể đánh giá ZGC hoặc Shenandoah tùy JDK/vendor. Tuy nhiên:

- Không phải collector nào cũng loại bỏ chi phí cấp phát/copy object lớn.
- Native memory, allocation rate và live set vẫn cần kiểm soát.
- Việc đổi collector ảnh hưởng throughput, CPU, memory footprint và vận hành.
- Cần benchmark với đúng workload và JDK.

Không chuyển collector chỉ dựa trên một dòng humongous regions trong GC log.

## 16. Kịch bản thực hành: đọc region pressure

Giả sử service dùng G1 và latency tăng trong lúc xử lý batch lớn. Một cách điều tra:

### Bước 1: Xác nhận runtime

~~~bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Xác nhận G1 đang hoạt động, heap size và region size. Ghi lại JDK vendor/version và container memory limit.

### Bước 2: Đọc GC log

Tìm:

- Humongous regions trước/sau collection.
- Free/Old/Eden regions.
- Concurrent marking start và cleanup.
- Allocation failure hoặc Full GC.
- Pause duration và GC phase.

Đặt các mốc thời gian cạnh request latency và batch start/end.

### Bước 3: Tìm allocation stack

Dùng JFR với settings phù hợp. Trong JMC:

- Chọn time range batch.
- Lọc allocation events/sample.
- Nhóm theo class và stack.
- Xác định method tạo mảng/buffer lớn.
- Đối chiếu với GC events trong cùng range.

### Bước 4: Xác định lifetime

Nếu object chết nhanh, tìm allocation burst và khả năng giảm copy/concurrency. Nếu object sống lâu, tìm cache/queue/static reference và Path to GC Roots.

### Bước 5: Chọn biện pháp

Ưu tiên thử streaming/chunking, giới hạn concurrency, giảm copy hoặc giới hạn cache. Chỉ thử đổi region size/heap/GC flags sau khi có baseline.

### Bước 6: Đo lại

So sánh:

- Humongous regions peak và sau GC.
- Free regions và khả năng đáp ứng allocation.
- GC pause count/duration.
- Allocation rate và live set.
- p95/p99 latency.
- Throughput và process/container memory.

## 17. Đánh giá trước và sau thay đổi

Một thử nghiệm tốt giữ workload tương đương và thay một biến mỗi lần.

| Nhóm đo | Trước thay đổi | Sau thay đổi |
|---|---|---|
| Humongous regions | Peak, trend, post-GC | Peak và mức giảm sau GC |
| Region availability | Free regions và allocation failure | Free regions và dấu hiệu contiguous pressure |
| GC | Pause, Full GC, concurrent cycle | Pause và tần suất collection |
| Allocation | Bytes/s, class, stack | Allocation rate và size distribution |
| Memory | Heap after-GC, process RSS | Live set và native footprint |
| Service | Throughput, p95/p99, errors | Latency và error rate |

Không chỉ nhìn humongous region count giảm. Nếu đổi region size làm object không còn được phân loại humongous nhưng tổng heap waste tăng hoặc latency xấu hơn, thay đổi đó chưa chắc tốt.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Object lớn hơn một region mới là humongous | Ngưỡng bắt đầu từ 50% region size |
| Mọi object trên 50% region cần nhiều region | Object từ nửa đến một region vẫn có thể chiếm một humongous region |
| Humongous regions count bằng số object | Một object có thể chiếm nhiều region |
| Tổng free heap đủ lớn thì allocation lớn chắc chắn thành công | Cần một dãy free regions liên tiếp đủ dài |
| Heap còn trống nhưng humongous allocation thất bại là vô lý | Có thể do external fragmentation hoặc region run không đủ |
| Phần trống cuối region có thể cấp cho object khác | Phần đó là internal waste của allocation humongous |
| Gán biến thành null giải phóng region ngay | GC cần xác định object unreachable và reclaim theo chu kỳ |
| Mọi humongous object đều sống lâu | Object có thể chết nhanh nhưng vẫn gây allocation pressure |
| Mọi humongous object đều được evacuate như Eden | Humongous regions được G1 xử lý đặc biệt |
| Histogram cho biết chính xác object nào humongous | Cần kích thước từng instance và region threshold |
| Tăng heap luôn giải quyết fragmentation | Heap lớn hơn có thể trì hoãn nhưng không sửa allocation/lifetime pattern |
| Tăng G1ReservePercent tạo contiguous run cho object lớn | Reserve chủ yếu phục vụ evacuation/to-space, không bảo đảm humongous allocation |
| Tăng region size luôn tốt | Ngưỡng cao hơn nhưng granularity thô và internal waste có thể tăng |
| Pooling luôn giảm GC | Pool giữ object sống lâu và có thể tăng humongous footprint |
| Một GC log line đủ chứng minh nguyên nhân | Cần xu hướng, allocation stack, live set và tương quan workload |

## 19. Checklist vận hành

- [ ] Xác nhận collector thực tế là G1.
- [ ] Ghi nhận G1 region size và ngưỡng humongous tương ứng.
- [ ] Theo dõi humongous regions qua nhiều GC, không chỉ một snapshot.
- [ ] Đối chiếu free regions, old occupancy và concurrent marking.
- [ ] Ghép GC log với request latency và workload.
- [ ] Dùng JFR để tìm allocation class/stack trong khoảng lỗi.
- [ ] Phân biệt object sống ngắn với object bị giữ lâu.
- [ ] Dùng heap dump khi cần tìm dominator và Path to GC Roots.
- [ ] Đánh giá disk, pause và dữ liệu nhạy cảm trước heap dump.
- [ ] Thử streaming, chunking, giảm copy và backpressure trước tuning sâu.
- [ ] Đo cả throughput, tail latency, heap và native memory.
- [ ] Chỉ thay region size/GC flags sau thử nghiệm có baseline.

## Ghi nhớ

Trong G1, object có footprint bằng hoặc lớn hơn một nửa region size là humongous object. Nó được cấp phát theo cơ chế riêng trong old generation và cần một dãy region liên tiếp đủ chứa object. Một object có thể chiếm một hoặc nhiều region; region cuối có thể còn phần trống không dùng được cho allocation khác.

Phân mảnh trong là phần trống bên trong các region đã dành cho object; phân mảnh ngoài là tình trạng tổng free regions còn đủ nhưng không có dãy liên tiếp đủ dài. Vì vậy heap used/free tổng thể không mô tả đầy đủ khả năng cấp phát humongous object. Humongous allocations có thể làm tăng old-region pressure, thúc đẩy concurrent marking, tăng GC activity và dẫn đến allocation failure/Full GC khi không thu hồi được vùng phù hợp.

Hãy xác nhận region size, đọc humongous-region counts trong GC log, dùng JFR để tìm allocation stack và dùng heap dump khi cần biết object nào đang được giữ. Ưu tiên streaming, chunking, giảm copy, giới hạn concurrency và cache trước khi đổi GC flags. Tăng region size có thể nâng ngưỡng humongous nhưng cũng thay đổi granularity và internal waste; mọi tuning phải được đo bằng workload đại diện và các chỉ số latency, throughput, live set, region pressure cùng memory footprint.
