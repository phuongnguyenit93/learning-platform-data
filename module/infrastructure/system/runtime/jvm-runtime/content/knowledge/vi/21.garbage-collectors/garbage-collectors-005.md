# Chu kỳ đánh dấu, young collection và mixed collection của G1

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích heap dạng region và cách G1 phân loại Eden, Survivor, Old và Humongous regions.
- Mô tả một young collection và vì sao đây là pha evacuation stop-the-world (STW).
- Trình bày vai trò của concurrent marking trong việc xác định old regions có nhiều rác để thu hồi.
- Giải thích các pha chính của chu kỳ marking: concurrent start, concurrent root region scan, concurrent mark, remark và cleanup.
- Phân biệt young collection với mixed collection và hiểu cách G1 chọn old regions vào collection set.
- Giải thích remembered set, card table, write barrier và SATB trong hoạt động của G1.
- Đọc GC log để nhận diện young pause, concurrent marking cycle, remark, cleanup và mixed pause.
- Phân tích quan hệ giữa pause-time target, allocation rate, live set, evacuation reserve và khả năng thu hồi old generation.

## 1. G1 tổ chức heap theo region

G1 (Garbage-First) là garbage collector hướng tới cân bằng throughput và pause time. Thay vì chia heap thành một vùng young và một vùng old có kích thước cố định, G1 chia Java heap thành nhiều **region** có kích thước bằng nhau. Region là đơn vị quản lý chính để G1 lựa chọn nơi cấp phát, đánh dấu và thu hồi.

Ở một thời điểm, các region được phân loại theo vai trò:

- **Eden:** nơi cấp phát phần lớn object mới.
- **Survivor:** giữ object sống sót qua một hoặc nhiều young collection.
- **Old:** giữ object đã sống đủ lâu hoặc được promote từ young generation.
- **Humongous:** dùng cho object rất lớn, thường có kích thước lớn hơn hoặc bằng một nửa region; object chiếm một dãy region liền kề.
- **Free:** region chưa được sử dụng và sẵn sàng cho allocation hoặc mục đích runtime khác.

Các vùng Eden, Survivor và Old là phân loại logic trên các region; chúng không phải những dải địa chỉ liên tục cố định như cách hình dung generational heap truyền thống.

```mermaid
flowchart TB
    H[Java heap cua G1] --> R1[Region 1: Eden]
    H --> R2[Region 2: Eden]
    H --> R3[Region 3: Survivor]
    H --> R4[Region 4: Old]
    H --> R5[Region 5: Old]
    H --> R6[Region 6..n: Free / Humongous]
    R1 -->|Young collection| S[Evacuation]
    R2 -->|Young collection| S
    R3 -->|Young collection| S
    S -->|Con con song sot| R3
    S -->|Promote| R4
    S -->|Thu hoi region cu| F[Free regions]
```

Sơ đồ minh họa cách region có thể đổi vai trò qua collection; nó không mô tả một layout cố định hay mọi object đều đi qua cùng một số tuổi.

### 1.1. Vì sao region giúp G1 linh hoạt?

G1 có thể chọn một nhóm region để thu gom thay vì phải thu gom toàn bộ old generation trong mỗi lần collection. Nó ước lượng lượng dữ liệu sống và chi phí xử lý ở từng region để ưu tiên region có thể thu hồi nhiều bộ nhớ với chi phí phù hợp.

Tên “Garbage-First” nói đến chiến lược ưu tiên những old regions có tỷ lệ rác cao khi chọn mixed collection. G1 vẫn phải đáp ứng nhu cầu thu hồi young generation và bảo đảm đủ region trống cho allocation/evacuation.

### 1.2. Region size và object humongous

G1 chọn region size khi khởi tạo heap, thường là một giá trị lũy thừa của hai trong phạm vi được JVM hỗ trợ. Có thể xem thông tin cấu hình và region trong GC log. Không nên giả định region luôn có một kích thước cố định giữa các ứng dụng hoặc JDK.

Object có kích thước từ khoảng một nửa region trở lên thường được xem là humongous. G1 cấp phát nó trong một dãy humongous regions liền kề. Những object này có thể tạo áp lực phân mảnh và làm thay đổi khả năng tìm được vùng trống phù hợp; cần xem log humongous allocation khi có dấu hiệu bất thường.

## 2. Young collection của G1

### 2.1. Khi nào young collection xảy ra?

Object mới thường được cấp phát vào Eden regions. Khi Eden regions đã được sử dụng đến mức cần thu hồi, G1 thực hiện một **young collection** để xử lý các Eden và Survivor regions thuộc collection set.

Young collection của G1 là một pha evacuation STW:

1. JVM đưa các application thread đến safepoint.
2. G1 xác định các root và reference liên quan đến collection set.
3. GC worker tìm object còn sống trong Eden/Survivor regions được chọn.
4. Object sống được copy sang Survivor hoặc Old regions phù hợp.
5. Các source regions đã evacuation thành công được thu hồi và trở thành free regions.
6. JVM resume application threads.

G1 có thể dùng nhiều GC worker song song trong pause. Vì vậy young collection là STW nhưng phần evacuation thường được thực hiện parallel.

### 2.2. Object sống sót được chuyển đi đâu?

Object còn sống sau young collection có thể:

- Được copy sang Survivor region nếu vẫn còn trong giai đoạn sống ở young generation.
- Được promote sang Old region khi đạt điều kiện tuổi hoặc khi chính sách/capacity của G1 yêu cầu.
- Được xử lý theo quy tắc đặc biệt nếu là humongous object.

Tuổi object và ngưỡng tenuring được runtime điều chỉnh theo trạng thái heap và chính sách collector. Không nên giả định mọi object sống qua một số lần young GC cố định sẽ luôn được promote đúng tại một tuổi cố định.

### 2.3. Collection set

**Collection set (CSet)** là tập region được chọn để thu gom trong một pause. Với young collection, CSet chủ yếu gồm Eden và Survivor regions cần evacuation. G1 thu thập các reference đi vào các region đó để xác định object sống cần copy.

Old regions không được chọn vào một young-only collection thông thường. Chúng có thể được đưa vào CSet ở mixed collection sau khi marking cung cấp thông tin về lượng dữ liệu sống trong old generation.

### 2.4. Vì sao young collection cần remembered set?

Object trong old region có thể trỏ đến object trong young region. Nếu G1 chỉ quét roots trực tiếp và object bên trong CSet, nó có thể bỏ sót reference bắt đầu từ old region.

G1 duy trì **remembered set (RSet)** cho region để ghi nhận các reference từ region khác đi vào region đó. Trong young collection, remembered set giúp tìm các old-to-young references mà không cần quét toàn bộ old generation ở mỗi pause.

Remembered set được xây dựng/cập nhật bằng card table, write barrier và các hoạt động refinement. Đây là dữ liệu phụ trợ để tìm incoming references; nó không phải danh sách object sống hoàn chỉnh và không thay thế marking.

## 3. Concurrent marking: xác định old regions có thể thu hồi

Young collection thu hồi object chết ở young regions. Để chọn old regions cho mixed collection, G1 cần ước lượng object nào còn sống trong old generation. Công việc đó được thực hiện qua một chu kỳ concurrent marking.

### 3.1. Khi nào G1 khởi động marking cycle?

G1 bắt đầu chu kỳ marking khi occupancy của old generation và chính sách dự báo cho thấy cần đánh dấu để chuẩn bị thu hồi old regions. Ngưỡng khởi động được điều khiển bởi cơ chế adaptive IHOP (Initiating Heap Occupancy Percent) trong các JDK hiện đại.

`-XX:InitiatingHeapOccupancyPercent` có thể ảnh hưởng ngưỡng ban đầu/điều kiện khởi động trong các cấu hình liên quan, nhưng khi adaptive IHOP hoạt động, G1 điều chỉnh ngưỡng dựa trên dữ liệu runtime. Không nên xem một con số cố định là thời điểm chính xác mà marking luôn bắt đầu.

### 3.2. Initial mark / Concurrent Start

Trong G1, initial mark thường được kết hợp với một young collection. GC log có thể hiển thị dạng `Pause Young (Concurrent Start)` hoặc tên tương tự tùy phiên bản.

Đây vẫn là một pause STW. G1 thiết lập trạng thái ban đầu cần thiết cho concurrent marking và bắt đầu chu kỳ đánh dấu. Kết hợp initial mark với young pause giúp tránh phải tạo một pause riêng chỉ cho bước này.

### 3.3. Concurrent root region scan

Sau initial mark, G1 quét các root regions, thường liên quan đến Survivor regions, để tìm object được tham chiếu từ những vùng này vào old generation. Đây là pha concurrent: application threads tiếp tục chạy trong khi GC worker xử lý.

G1 cần hoàn thành root region scan trước khi một số pha tiếp theo của marking kết thúc/đạt yêu cầu. Nếu pha này bị chậm, chu kỳ marking có thể kéo dài.

### 3.4. Concurrent marking

G1 duyệt object graph để xác định các object reachable theo snapshot logic tại thời điểm bắt đầu marking. Trong lúc đó, application vẫn có thể thay đổi reference và tạo object mới.

G1 dùng SATB (Snapshot-at-the-Beginning) barrier để ghi nhận reference bị ghi đè trong quá trình marking. Điều này giúp collector không bỏ sót object mà snapshot ban đầu cần coi là reachable.

Vì SATB có thể giữ lại một số object đã trở nên unreachable sau snapshot, một số object rác có thể chỉ được thu hồi ở chu kỳ sau. Hiện tượng này thường được gọi là floating garbage. Đây là trade-off để marking concurrent vẫn đúng khi mutator tiếp tục thay đổi object graph.

### 3.5. Remark

Sau concurrent marking, G1 cần hoàn tất các công việc còn lại, xử lý SATB buffers và đạt trạng thái nhất quán cho kết quả marking. Pha **Remark** là STW.

Trong pause này, G1 xử lý các reference được ghi nhận trong lúc concurrent marking, hoàn tất việc đánh dấu và cập nhật thông tin cần thiết. Thời gian remark phụ thuộc số reference/buffer cần xử lý, object graph và trạng thái runtime.

### 3.6. Cleanup

Sau remark, G1 thực hiện cleanup để hoàn tất bookkeeping của chu kỳ marking, xác định các region có thể thu hồi và cập nhật thông tin phục vụ mixed collection. Cleanup có thể có phần STW ngắn và phần công việc khác; cách thể hiện chi tiết phụ thuộc JDK.

Cleanup không có nghĩa G1 lập tức thu hồi toàn bộ old generation. Nó chuẩn bị dữ liệu để G1 lựa chọn old regions trong các mixed collection tiếp theo.

## 4. Các pha chính của marking cycle

```mermaid
flowchart TD
    A[Old occupancy / IHOP trigger] --> B[Initial Mark: STW, thuong piggyback Young Pause]
    B --> C[Concurrent Root Region Scan]
    C --> D[Concurrent Mark]
    D --> E[Remark: STW]
    E --> F[Cleanup: bookkeeping va xep hang regions]
    F --> G{Con old regions phu hop?}
    G -->|Co| H[Mixed Collections]
    H --> G
    G -->|Khong| I[Tiep tuc cac Young Collections]
```

Đây là luồng khái niệm. G1 có thể xen kẽ young pauses, concurrent refinement và các hoạt động runtime khác; chu kỳ cụ thể thay đổi theo workload, JDK và cấu hình.

| Pha | Chế độ điển hình | Mục đích |
|---|---|---|
| Initial mark / Concurrent Start | STW, thường gắn với young pause | Thiết lập snapshot/marking state ban đầu |
| Concurrent root region scan | Concurrent | Quét roots từ các vùng liên quan, đặc biệt Survivor regions |
| Concurrent mark | Concurrent | Duyệt object graph và đánh dấu object reachable theo SATB |
| Remark | STW | Hoàn tất marking và xử lý dữ liệu barrier còn lại |
| Cleanup | Có thể gồm bước STW ngắn và bookkeeping | Hoàn tất thông tin region, chuẩn bị lựa chọn mixed collection |
| Mixed collection | STW, evacuation thường parallel | Thu gom young regions và một tập old regions được chọn |

## 5. Mixed collection của G1

### 5.1. Mixed collection là gì?

Sau khi marking cycle hoàn tất và G1 có thông tin về old regions, collector có thể thực hiện **mixed collection**. Mỗi mixed pause thường thu gom:

- Các Eden regions cần thu gom.
- Các Survivor regions hiện tại cần xử lý.
- Một tập old regions được chọn vì có thể thu hồi đủ lượng bộ nhớ với chi phí pause phù hợp.

Mixed collection vẫn là STW evacuation pause. G1 có thể dùng nhiều GC worker để copy object sống từ các region được chọn. Nó không có nghĩa toàn bộ old generation được thu gom trong một lần.

### 5.2. G1 chọn old regions như thế nào?

G1 ước lượng lượng dữ liệu sống và lượng rác trong từng old region. Region có tỷ lệ rác cao thường có tiềm năng thu hồi nhiều bộ nhớ với chi phí copy object sống thấp hơn.

Việc chọn còn chịu ảnh hưởng bởi:

- Mục tiêu pause time.
- Dự đoán thời gian xử lý region và remembered set.
- Số region có thể đưa vào CSet.
- Heap headroom và nhu cầu free regions cho allocation/evacuation.
- Chính sách mixed collection và các ngưỡng cấu hình.

Do đó, “Garbage-First” không đơn giản là chọn region có ít object sống nhất rồi thu gom hết. G1 cân nhắc lợi ích thu hồi và chi phí xử lý trong giới hạn pause mục tiêu.

### 5.3. Mixed collection diễn ra qua nhiều pause

G1 thường thu gom old regions theo một chuỗi mixed pauses, mỗi pause lấy một phần CSet. Sau mỗi pause, region được evacuation thành công trở thành free region; object sống được copy sang region khác.

Khi không còn old regions phù hợp hoặc lợi ích thu hồi không còn đáp ứng chính sách, G1 có thể kết thúc chuỗi mixed collection và tiếp tục các young collection thông thường cho đến chu kỳ marking tiếp theo.

### 5.4. Vì sao không thu gom toàn bộ old generation ngay?

Nếu đưa quá nhiều old regions vào một CSet, pause có thể vượt mục tiêu do lượng object sống cần copy, remembered set lớn hoặc công việc xử lý reference tăng. Chia thành nhiều mixed pauses giúp G1 kiểm soát pause tốt hơn, dù tổng công việc thu gom old generation có thể kéo dài qua nhiều chu kỳ.

## 6. Collection set, remembered set và card table

### 6.1. Collection set quyết định vùng được evacuation

Trong một pause, G1 tạo CSet gồm các region sẽ được xử lý. Young pause chọn vùng young; mixed pause bổ sung một số old regions. Object sống trong CSet cần được copy ra vùng đích.

Việc copy cần biết mọi reference từ bên ngoài CSet đi vào các object trong CSet. Đây là nơi remembered set có vai trò quan trọng.

### 6.2. Card table

G1 dùng card table để chia heap thành các card nhỏ và theo dõi khu vực có reference bị ghi thay đổi. Khi application ghi reference, write barrier có thể đánh dấu card tương ứng là dirty. GC refinement threads xử lý dirty cards và cập nhật remembered sets.

Quy trình khái niệm:

1. Mutator ghi một field reference.
2. Write barrier đánh dấu card liên quan.
3. Refinement xử lý card và xác định reference cross-region.
4. Remembered set của region đích được cập nhật.
5. Khi region đích vào CSet, G1 dùng RSet để tìm incoming references cần xét.

RSet không phải danh sách chính xác mọi reference theo từng object trong mọi thời điểm; nó là cấu trúc theo dõi cross-region references với các cơ chế xử lý và lọc phù hợp.

### 6.3. Remembered set lớn có thể làm pause tốn thời gian

Nếu region có nhiều incoming references hoặc nhiều card cần xử lý, chi phí quét remembered set trong evacuation pause có thể tăng. Điều này có thể khiến một pause dù chỉ thu gom một số region vẫn kéo dài.

GC log chi tiết có thể cho thấy thời gian xử lý remembered sets, scan roots, object copy và các pha khác. Hãy đọc phase breakdown thay vì chỉ nhìn dòng tổng pause.

## 7. SATB và tính đúng đắn của concurrent marking

### 7.1. Snapshot-at-the-Beginning

SATB coi tập object reachable tại thời điểm bắt đầu marking là snapshot logic cần bảo toàn cho chu kỳ đó. Trong lúc ứng dụng chạy, một field có thể bị đổi từ reference cũ sang reference mới.

Nếu GC chỉ nhìn reference hiện tại sau khi field đã thay đổi, nó có thể bỏ lỡ object thuộc snapshot ban đầu. SATB pre-write barrier ghi nhận reference cũ khi cần, để GC vẫn xử lý object đó.

### 7.2. Floating garbage

Vì snapshot logic có thể giữ lại object đã trở nên unreachable sau thời điểm bắt đầu marking, GC có thể coi một số object là sống trong chu kỳ hiện tại dù chúng đã thành rác ở trạng thái hiện tại. Chúng được thu hồi ở chu kỳ sau nếu không còn reachable.

Điều này không phải memory leak. Nó là hệ quả của thuật toán concurrent marking và giúp giảm yêu cầu phải dừng application trong suốt quá trình duyệt object graph.

### 7.3. SATB và remembered set giải quyết vấn đề khác nhau

- SATB hỗ trợ tính đúng đắn của concurrent marking khi reference bị thay đổi.
- Remembered set ghi nhận cross-region references để G1 có thể thu gom một nhóm region mà không quét toàn heap.
- Card table và refinement hỗ trợ cập nhật remembered set khi mutator ghi reference.

Các cơ chế có thể cùng xuất hiện trong một chu kỳ nhưng không thể thay thế ý nghĩa của nhau.

## 8. Điều gì xảy ra nếu evacuation không đủ chỗ?

Evacuation cần region trống để copy object sống ra khỏi CSet. G1 phải duy trì đủ free regions và reserve cho nhu cầu này.

Nếu object sống cần copy nhiều hơn dự kiến hoặc không còn đủ vùng đích phù hợp, có thể xảy ra evacuation failure. G1 có thể phải xử lý tình huống bằng cách giữ lại một phần object/region chưa evacuation hoàn chỉnh và thực hiện các hoạt động phục hồi; trong tình huống nghiêm trọng, Full GC có thể xuất hiện.

Các nguyên nhân cần xem xét:

- Live set tăng nhanh.
- Heap gần đầy, free regions hoặc evacuation reserve không đủ.
- Allocation rate cao trong khi concurrent marking/mixed cycle không theo kịp.
- Humongous allocation gây áp lực tìm dãy region liền kề.
- Mixed collection chọn quá nhiều công việc so với khả năng dự báo hoặc heap state thay đổi.

Không nên giải quyết ngay bằng cách tăng heap hoặc chỉnh mọi ngưỡng mixed. Trước hết, đọc log để xác định loại failure, occupancy trước/sau, live set, humongous allocation và tốc độ cấp phát.

## 9. Đọc GC log của G1

### 9.1. Bật log

Trên JDK 9 trở lên, có thể bật log GC và phase:

```bash
java -Xlog:gc*,gc+phases=debug,gc+heap=info:file=g1.log:time,uptime,level,tags -jar application.jar
```

Mức `debug` cho phase có thể tạo log khá chi tiết. Hãy cân nhắc dung lượng và overhead ghi log trong môi trường production.

### 9.2. Nhận diện young collection

Một dòng log G1 có thể có dạng:

```text
[info][gc] GC(10) Pause Young (Normal) (G1 Evacuation Pause) 512M->190M(2048M) 9.5ms
```

Ý nghĩa khái quát:

- `Pause Young`: một young collection pause.
- `G1 Evacuation Pause`: G1 đang evacuation các region được chọn.
- `512M->190M`: occupancy trước và sau event theo cách log của phiên bản đó.
- `2048M`: heap capacity tại thời điểm ghi.
- `9.5ms`: thời gian pause.

Đây là log minh họa. Format chi tiết thay đổi theo JDK và logging configuration.

### 9.3. Nhận diện concurrent start và marking cycle

Initial mark thường được kết hợp với một young pause. Log có thể hiển thị:

```text
[info][gc] GC(20) Pause Young (Concurrent Start) (G1 Evacuation Pause) 700M->250M(2048M) 12.0ms
[info][gc] GC(21) Concurrent Mark Cycle
```

Dòng `Concurrent Start` cho biết young pause này đồng thời khởi động marking cycle. Nó vẫn là pause STW. Dòng sau đánh dấu chu kỳ concurrent marking bắt đầu; các pha concurrent tiếp theo không có nghĩa application dừng suốt chu kỳ.

### 9.4. Nhận diện các pha marking

Một số dòng log có thể trông như sau:

```text
[info][gc] GC(21) Concurrent Scan Root Regions 4.2ms
[info][gc] GC(21) Concurrent Mark 82.1ms
[info][gc] GC(21) Pause Remark 300M->300M(2048M) 2.8ms
[info][gc] GC(21) Pause Cleanup 300M->300M(2048M) 1.1ms
[info][gc] GC(21) Concurrent Mark Cycle 103.7ms
```

Các tên pha và thời gian chỉ minh họa cách nhận diện. `Concurrent Scan Root Regions` và `Concurrent Mark` là concurrent work; `Pause Remark` và một số cleanup step là pause STW. Tổng `Concurrent Mark Cycle` không phải tổng STW time.

### 9.5. Nhận diện mixed collection

Mixed pause có thể được ghi:

```text
[info][gc] GC(30) Pause Young (Mixed) (G1 Evacuation Pause) 900M->520M(2048M) 18.4ms
```

`Pause Young (Mixed)` biểu thị pause evacuation có young regions và một số old regions trong CSet. Nó không có nghĩa toàn bộ old generation đã được thu gom.

### 9.6. Xem phase breakdown

Khi một mixed pause dài, bật phase logging để tìm thời gian nằm ở:

- Scan remembered sets.
- Scan roots và object references.
- Copy/evacuate object.
- Code root processing nếu có.
- Termination và cân bằng công việc giữa GC workers.
- Các bước cleanup hoặc cập nhật metadata.

Tên phase cụ thể thay đổi theo JDK. Mục tiêu là tìm bước chi phối pause thay vì chỉ tăng pause target.

## 10. Theo dõi chu kỳ G1 bằng JFR và công cụ JDK

### 10.1. Java Flight Recorder

JFR có thể ghi GC pause, GC phase, heap summary, allocation, CPU và thread events. Bắt đầu recording:

```bash
jcmd <pid> JFR.start name=g1-cycle settings=profile duration=120s filename=g1-cycle.jfr
```

Mở file trong Java Mission Control và đối chiếu:

- Thời điểm young pause và mixed pause.
- Khoảng thời gian concurrent marking cycle.
- Allocation rate và các class tạo nhiều object.
- CPU load của application và GC threads.
- Pause duration và tương quan với latency.

Tên event, trường dữ liệu và mức ghi phụ thuộc JDK/settings. JFR bổ sung timeline và CPU context; GC log thường dễ đọc chi tiết chuỗi pha G1 hơn.

### 10.2. `jcmd` và heap information

Một số lệnh hữu ích:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jcmd <pid> Thread.print -l
```

- `GC.heap_info` cho biết thông tin heap tại thời điểm truy vấn.
- `VM.flags` giúp ghi nhận các tùy chọn runtime liên quan G1.
- `Thread.print -l` giúp quan sát thread state/stack khi ứng dụng có pause hoặc contention bất thường.

Đây là snapshot và không thay thế GC log liên tục. Dùng đúng cú pháp theo JDK đang chạy bằng `jcmd <pid> help`.

## 11. Những chỉ số quan trọng khi đánh giá G1

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Young pause frequency | Ứng dụng cấp phát nhanh đến mức nào và Eden được thu hồi thường xuyên ra sao? |
| Young pause duration | Evacuation, roots và remembered set tốn bao lâu? |
| Concurrent marking duration | G1 mất bao lâu để xác định old regions có thể thu hồi? |
| Remark/Cleanup pause | Hoàn tất marking và bookkeeping có tạo pause đáng kể không? |
| Mixed pause duration | Chọn old regions và evacuation có nằm trong pause target không? |
| Old occupancy sau mixed | Mixed collections có thu hồi đủ old space không? |
| Free regions / evacuation reserve | Có đủ chỗ để copy object sống và phục vụ allocation không? |
| Allocation rate | Ứng dụng có cấp phát nhanh hơn tốc độ GC thu hồi không? |
| Humongous allocation | Object lớn có gây áp lực region liên tục hoặc Full GC không? |
| GC worker CPU | GC đang tiêu thụ bao nhiêu CPU và có bị quota giới hạn không? |

Không nên tối ưu dựa trên một chỉ số riêng lẻ. Ví dụ, pause ngắn hơn nhưng old occupancy tăng liên tục có thể báo hiệu G1 chưa thu hồi đủ old space; concurrent cycle dài nhưng CPU còn dư có thể chấp nhận được nếu latency đáp ứng mục tiêu.

## 12. Các tham số G1 thường gặp và cách hiểu

G1 có nhiều ergonomic policy tự điều chỉnh theo workload. Chỉ nên thay tham số sau khi đã đọc log và có giả thuyết rõ.

| Tùy chọn | Vai trò khái quát | Lưu ý |
|---|---|---|
| `-XX:MaxGCPauseMillis` | Mục tiêu pause time mềm cho G1 | Không phải hard upper bound; collector có thể vượt mục tiêu |
| `-XX:InitiatingHeapOccupancyPercent` | Ngưỡng occupancy khởi đầu liên quan marking | Adaptive IHOP có thể điều chỉnh ngưỡng trong runtime |
| `-XX:G1HeapRegionSize` | Định kích thước region | Thường để JVM tự chọn trừ khi có lý do đo đạc cụ thể |
| `-XX:G1MixedGCLiveThresholdPercent` | Giới hạn live percentage để region đủ điều kiện cho mixed collection | Tác động đến tập old regions có thể được chọn |
| `-XX:G1HeapWastePercent` | Ngưỡng waste/thu hồi liên quan việc tiếp tục mixed collection | Có thể ảnh hưởng thời điểm kết thúc mixed phase |
| `-XX:G1MixedGCCountTarget` | Mục tiêu số mixed collections trong chuỗi sau marking | Là policy target, không phải cam kết chính xác |
| `-XX:G1OldCSetRegionThresholdPercent` | Giới hạn tỷ lệ old regions trong collection set | Ảnh hưởng khối lượng old work mỗi mixed pause |

Tên, giá trị mặc định, khả năng thay đổi và cách diễn giải một số flags có thể thay đổi theo JDK. Hãy kiểm tra `java -XX:+PrintFlagsFinal -version` hoặc `jcmd <pid> VM.flags` trên đúng runtime. Không sao chép một bộ flags từ hệ thống khác mà không đo lại.

## 13. Các vấn đề thường gặp trong G1

### 13.1. Young pauses quá thường xuyên

Nguyên nhân có thể là allocation rate cao, Eden nhỏ theo workload hoặc nhiều object sống sót. Hãy xem allocation profile, B/op, young pause frequency và survivor/promotion behavior. Tăng heap có thể giảm tần suất trong một số trường hợp nhưng không giải quyết allocation churn.

### 13.2. Concurrent marking không theo kịp

Nếu old generation tăng nhanh trong khi marking cycle kéo dài, G1 có thể thiếu thời gian chuẩn bị mixed collection. Kiểm tra CPU quota, concurrent worker activity, allocation rate, live set và IHOP behavior. Một workload CPU-bound có thể làm concurrent GC thiếu CPU dù máy có nhiều core danh nghĩa.

### 13.3. Mixed pauses dài

Mixed pause có thể kéo dài do CSet chứa nhiều old regions, live data cần copy nhiều, remembered sets lớn hoặc worker mất cân bằng. Đọc phase breakdown để xác định scan RS, object copy hay bước khác chi phối thời gian.

### 13.4. Old occupancy không giảm đủ

Nếu mixed collections diễn ra nhưng old occupancy vẫn cao, có thể:

- Old regions có tỷ lệ live data cao nên ít đủ điều kiện thu gom.
- Mỗi mixed pause chỉ chọn số old regions nhỏ do pause target.
- Object graph có nhiều reference khiến chi phí evacuation cao.
- Allocation/promotion mới bù lại lượng bộ nhớ vừa thu hồi.
- Concurrent marking hoặc mixed sequence chưa hoàn tất.

Phân biệt live set thực sự lớn với garbage chưa được chọn. Heap dump có thể giúp phân tích object còn sống; GC log giúp thấy tiến trình thu hồi qua các pause.

### 13.5. Humongous allocation và evacuation pressure

Object lớn có thể cần dãy region liền kề. Nếu allocation humongous thường xuyên, G1 có thể gặp áp lực tìm vùng phù hợp, occupancy tăng nhanh hoặc kích hoạt collection bất thường. Dùng GC log có chi tiết humongous allocation và JFR allocation profile để tìm class/call path tạo object lớn.

## 14. Quy trình đọc một marking cycle thực tế

Khi điều tra G1, thực hiện theo trình tự:

1. **Xác nhận runtime:** ghi JDK version, collector, heap size, region size và flags thực tế.
2. **Tìm young pauses:** đếm tần suất, duration và occupancy trước/sau.
3. **Tìm concurrent start:** xác định young pause nào khởi động marking cycle.
4. **Theo dõi marking phases:** root region scan, concurrent mark, remark và cleanup.
5. **Xác định kết quả marking:** xem old regions được đánh giá và có đủ điều kiện cho mixed collection không.
6. **Theo dõi mixed pauses:** ghi số old regions được chọn, pause duration và occupancy sau mỗi pause.
7. **Đối chiếu remembered set:** kiểm tra thời gian scan/refinement nếu mixed pause dài.
8. **Kiểm tra headroom:** xem free regions, humongous allocation, evacuation failure và allocation rate.
9. **Đối chiếu CPU/latency:** dùng JFR, OS/container metrics và request latency để hiểu trade-off.
10. **Thay một yếu tố có kiểm soát:** đo lại trên cùng workload trước khi giữ thay đổi.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| G1 chia heap thành young và old thành hai dải cố định | G1 chia heap thành region; mỗi region được gán vai trò theo thời điểm |
| Young collection của G1 là concurrent | Young evacuation pause là STW; GC workers có thể chạy parallel |
| Concurrent marking dừng ứng dụng suốt chu kỳ | Concurrent phases chạy trong khi application tiếp tục; initial mark/remark và một số bước khác vẫn STW |
| Mixed collection thu gom toàn bộ old generation | Mỗi mixed pause chọn một tập old regions cùng với young regions |
| Remark và cleanup giống concurrent mark | Remark là STW; cleanup hoàn tất bookkeeping và có thể gồm pause ngắn |
| Remembered set là danh sách object sống | RSet theo dõi cross-region references để tìm incoming references vào region |
| SATB và remembered set là một cơ chế | SATB hỗ trợ concurrent marking; RSet hỗ trợ collection theo region |
| Floating garbage là memory leak | Object được giữ theo snapshot marking và có thể thu hồi ở chu kỳ sau |
| `MaxGCPauseMillis` bảo đảm pause không vượt ngưỡng | Đây là mục tiêu mềm, G1 có thể vượt |
| Concurrent marking cycle duration chính là STW time | Cycle gồm concurrent phases và các pause; cần cộng riêng thời gian STW |

## 16. Tự kiểm tra sau bài học

1. Vì sao G1 dùng region thay cho hai dải young/old cố định?
2. Young collection của G1 chọn những region nào và vì sao nó là STW?
3. Object sống sau young collection có thể được chuyển sang đâu?
4. Vì sao G1 cần remembered set khi thu gom một nhóm region?
5. Initial mark được kết hợp với young pause như thế nào?
6. Nêu thứ tự và mục đích của root region scan, concurrent mark, remark và cleanup.
7. SATB ghi nhận reference bị ghi đè nhằm bảo vệ invariant nào?
8. Floating garbage là gì và vì sao nó không tự động là memory leak?
9. Mixed collection khác young collection ở thành phần collection set như thế nào?
10. Những yếu tố nào ảnh hưởng việc G1 chọn old regions vào mixed collection?
11. Vì sao một mixed pause có thể dài dù chỉ thu gom một số old regions?
12. Khi GC log cho thấy concurrent marking cycle dài, cần đối chiếu thêm những chỉ số nào?

## Ghi nhớ

G1 chia heap thành region và thu gom theo collection set. Young collection là STW evacuation pause, xử lý Eden/Survivor regions và copy object sống sang Survivor hoặc Old regions. Concurrent marking xác định object reachable theo SATB snapshot; chu kỳ gồm initial mark thường piggyback trên young pause, concurrent root region scan, concurrent mark, remark STW và cleanup. Kết quả marking giúp G1 chọn old regions có tiềm năng thu hồi cho mixed collection. Mixed pause vẫn là STW evacuation, gồm young regions và một tập old regions được chọn theo live data, remembered set, pause target và heap headroom; nó không thu gom toàn bộ old generation trong một lần. Khi phân tích, tách young/mixed pause khỏi concurrent cycle duration, đọc phase breakdown, remembered set, allocation rate, live set và free-region reserve trước khi điều chỉnh G1 flags.
