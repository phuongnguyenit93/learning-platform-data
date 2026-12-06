# Tính nhất quán của việc đánh dấu khi ứng dụng vẫn thay đổi tham chiếu

Trong một garbage collection (GC) có pha đánh dấu đồng thời, JVM phải xác định object nào còn sống trong khi các Java thread vẫn tiếp tục tạo object, thay đổi field và nối hoặc tháo các cạnh trong object graph. Nếu collector chỉ quét heap một lần mà không phối hợp với những thay đổi đó, nó có thể bỏ sót object còn được ứng dụng giữ hoặc giữ lại object đã không còn cần thiết.

GC giải quyết vấn đề này bằng một **giao thức duy trì tính nhất quán của đồ thị tham chiếu**. Collector bắt đầu từ các GC roots, đánh dấu những object có thể truy cập, còn ứng dụng (mutator) tiếp tục thay đổi đồ thị. Các **write barrier** được chèn vào đường ghi tham chiếu để ghi nhận những thay đổi có thể ảnh hưởng tới kết quả đánh dấu. Tùy collector, barrier có thể ghi lại tham chiếu cũ trước khi ghi, tham chiếu mới sau khi ghi, hoặc phối hợp nhiều loại barrier.

Hai chiến lược nền tảng thường được dùng để giải thích vấn đề là **Snapshot-At-The-Beginning (SATB)** và **incremental update**. Chúng bảo vệ những bất biến khác nhau và có trade-off khác nhau. Hiểu chúng giúp đọc GC log, giải thích floating garbage, phân biệt write barrier của marking với remembered set, và tránh nhầm lẫn khi so sánh G1, CMS, Shenandoah hoặc ZGC.

## 1. Vì sao marking cần nhất quán khi ứng dụng vẫn chạy?

Heap có thể được mô hình hóa như một đồ thị có hướng:

- Mỗi object là một đỉnh.
- Mỗi field tham chiếu hoặc phần tử reference trong array là một cạnh.
- GC roots như stack local đang sống, static reference, JNI handle và các root runtime khác là điểm bắt đầu.
- Object còn sống nếu có thể đi tới nó từ một root theo quy tắc reachability của collector.

Với stop-the-world marking, collector tạm dừng các mutator trong lúc duyệt đồ thị nên các cạnh không thay đổi đồng thời. Với concurrent marking, collector và mutator chạy chồng lấp. Một thread ứng dụng có thể thay đổi cạnh ngay sau khi collector đã quét object chứa cạnh đó.

Ví dụ:

~~~java
final class Node {
    Node next;
}

Node root = new Node();
Node oldTarget = new Node();
Node newTarget = new Node();

root.next = oldTarget;

// Trong khi GC đang đánh dấu:
root.next = newTarget;
~~~

Collector có thể quét root trước hoặc sau phép gán. Kết quả quan sát khác nhau tùy thời điểm. Nếu không có protocol, collector có thể kết luận sai về khả năng truy cập của oldTarget hoặc newTarget.

Vấn đề không phải Java reference assignment tự nó không an toàn. Vấn đề là collector đang xây dựng một bức ảnh logic về reachability trong khi object graph tiếp tục thay đổi.

### 1.1. Mutator và collector

Trong thuật ngữ GC:

- **Mutator** là phần chương trình ứng dụng thay đổi heap, thường là Java application threads.
- **Collector** là phần runtime thực hiện đánh dấu, quét, sao chép, di chuyển hoặc thu hồi object.
- **Write barrier** là đoạn logic được thực hiện quanh một thao tác ghi tham chiếu để collector nhận biết thay đổi cần theo dõi.
- **Read/load barrier** là đoạn logic trên đường đọc tham chiếu, được một số collector dùng cho marking, forwarding hoặc relocation.

Barrier không nhất thiết là một lời gọi method Java. HotSpot thường chèn barrier vào mã đã biên dịch hoặc xử lý qua runtime/interpreter; nó có thể là vài instruction máy, một thao tác atomic hoặc một nhánh tới slow path.

## 2. Mô hình tri-color marking

Một mô hình phổ biến để giải thích concurrent marking là **tri-color abstraction**. Collector chia object thành ba nhóm logic:

| Màu | Ý nghĩa |
|---|---|
| White | Chưa được đánh dấu; có thể bị thu hồi nếu vẫn trắng khi chu kỳ kết thúc |
| Gray | Đã được phát hiện là reachable nhưng các cạnh đi ra chưa được quét hết |
| Black | Đã được đánh dấu và các cạnh đi ra đã được quét |

Ban đầu, các object thường được xem là white. Collector tìm GC roots, đưa các object được tham chiếu trực tiếp vào gray work queue. Sau đó, collector lặp lại: lấy một object gray, quét các field reference của nó, đưa các target white sang gray, rồi đánh dấu object đã quét thành black.

~~~mermaid
flowchart TD
    A["GC roots"] --> B["Đưa object được root tham chiếu vào gray"]
    B --> C["Lấy một object gray"]
    C --> D["Quét các field reference"]
    D --> E{"Có target white?"}
    E -- "Có" --> F["Đưa target sang gray"]
    F --> D
    E -- "Không" --> G["Đánh dấu object hiện tại black"]
    G --> H{"Còn gray object?"}
    H -- "Có" --> C
    H -- "Không" --> I["Kết thúc marking theo protocol"]
~~~

Trong đồ thị ổn định, khi gray queue rỗng và mọi nguồn công việc đã được xử lý, collector đã khám phá tập object reachable theo snapshot/semantics của chu kỳ.

### 2.1. Bất biến black-to-white

Một cách diễn đạt quan trọng của tri-color marking là tránh để tồn tại cạnh từ một object black tới một object white mà collector không còn đường khám phá target đó.

Tại sao? Object black đã được quét. Nếu mutator thêm một cạnh từ black tới white sau khi black được quét, collector có thể không quét lại black và cũng không biết target white mới được tham chiếu. Target đó có nguy cơ bị thu hồi dù ứng dụng vẫn truy cập được nó.

Có hai cách kinh điển để duy trì tính đúng:

1. **Incremental update:** khi mutator tạo cạnh mới từ black tới white, ghi nhận target hoặc làm cho object chứa cạnh được quét lại.
2. **SATB:** bảo vệ snapshot ban đầu bằng cách ghi nhận tham chiếu cũ bị loại bỏ, để object reachable tại thời điểm snapshot không bị bỏ sót.

Hai cách này không đơn giản là hai tên gọi cho cùng một barrier. Chúng định nghĩa snapshot hoặc bất biến marking khác nhau.

## 3. Tình huống lỗi nếu không có write barrier

Giả sử ban đầu đồ thị là:

~~~text
Root
  |
  v
A (gray)
  |
  v
B (white)
~~~

Collector lấy A ra khỏi gray queue và quét nó. B được phát hiện, chuyển sang gray. Sau đó collector hoàn tất quét A và chuyển A thành black.

Một chuỗi thay đổi nguy hiểm khác có thể xảy ra:

1. A đã được quét và trở thành black.
2. A chưa trỏ tới C.
3. Mutator gán A.next = C.
4. C vẫn white.
5. Nếu collector không ghi nhận phép gán và không quét lại A, C có thể vẫn trắng khi marking kết thúc.

~~~mermaid
flowchart LR
    R["Root"] --> A["A: black"]
    A -. "cạnh mới không được ghi nhận" .-> C["C: white"]
~~~

C vẫn được ứng dụng truy cập qua Root → A → C, nhưng collector không biết cạnh mới. Đây là ví dụ vi phạm bất biến black-to-white.

Một write barrier kiểu incremental update có thể nhận biết phép ghi này và đưa C vào hàng đợi đánh dấu hoặc làm cho A cần được quét lại.

### 3.1. Một race khác: xóa cạnh trước khi collector quét

Ban đầu:

~~~text
Root -> A -> B
~~~

Nếu mutator xóa cạnh A → B trước khi collector quét A, collector có thể không bao giờ thấy B. Điều này có thể đúng nếu semantics muốn thu hồi object không còn reachable sau thay đổi. Nhưng nếu collector đang xây dựng snapshot tại thời điểm bắt đầu marking, B đã reachable tại snapshot và phải được xem là sống trong chu kỳ hiện tại.

SATB giải quyết tình huống này bằng cách ghi nhận tham chiếu cũ B trước khi nó bị ghi đè. Collector tiếp tục đánh dấu B dù cạnh trong heap hiện tại đã bị xóa.

## 4. Snapshot-At-The-Beginning (SATB)

SATB định nghĩa tập object cần giữ sống theo một snapshot logic của đồ thị tại thời điểm bắt đầu marking. Khi mutator thay đổi field tham chiếu, barrier ghi nhận **giá trị tham chiếu cũ** trước khi ghi đè. Collector sau đó xử lý các tham chiếu cũ này như nguồn công việc đánh dấu.

Ví dụ:

~~~java
Node old = owner.next;

// SATB pre-write barrier ghi nhận old nếu cần.
owner.next = replacement;
~~~

Nếu old đã reachable tại snapshot ban đầu, collector cần tiếp tục xem nó là live trong chu kỳ hiện tại, dù ứng dụng đã bỏ cạnh tới nó. Vì vậy, barrier trước khi ghi có thể đưa old vào SATB buffer.

### 4.1. SATB bảo vệ snapshot, không nhất thiết phản ánh heap cuối chu kỳ

SATB không cố gắng làm cho marking luôn khớp chính xác với đồ thị hiện tại sau mọi phép ghi. Nó bảo vệ một snapshot logic ở đầu chu kỳ. Do đó, một object đã reachable tại snapshot nhưng sau đó không còn reachable vẫn có thể được giữ lại tới chu kỳ GC tiếp theo.

Hiện tượng này gọi là **floating garbage**: object không còn cần thiết theo trạng thái heap mới, nhưng vẫn được giữ trong chu kỳ hiện tại vì thuộc snapshot cần bảo vệ.

Floating garbage là trade-off có chủ đích. Nó tránh phải hoàn tác hoặc tính lại toàn bộ marking mỗi khi mutator xóa cạnh. Object có thể được thu hồi ở chu kỳ sau nếu tiếp tục không reachable.

### 4.2. Ví dụ SATB theo thời gian

~~~text
t0: Snapshot bắt đầu
    Root -> A -> B
    B reachable tại snapshot

t1: Collector quét A hoặc đang chuẩn bị quét A

t2: Mutator ghi A.next = C
    Pre-write barrier ghi nhận old reference B

t3: Heap hiện tại
    Root -> A -> C
    B không còn được ứng dụng tham chiếu qua A

t4: Collector xử lý SATB buffer
    B vẫn được đánh dấu sống cho chu kỳ này

t5: Chu kỳ sau
    Nếu B vẫn không reachable, nó có thể được thu hồi
~~~

SATB cho phép ứng dụng thay đổi reference mà collector vẫn giữ được tập sống theo snapshot.

### 4.3. Pre-write barrier

Barrier SATB thường được gọi là pre-write barrier hoặc pre-barrier vì nó quan sát giá trị cũ trước khi field bị ghi đè. Pseudocode khái niệm:

~~~text
oldValue = load(field)

if concurrentMarkingIsActive:
    if oldValue != null:
        enqueueSATB(oldValue)

store(field, newValue)
~~~

Đây là pseudocode giải thích semantics, không phải chuỗi instruction chính xác của HotSpot. Implementation có thể dùng thread-local buffer, fast path ít nhánh, lọc object đã đánh dấu hoặc slow path khi buffer đầy.

Barrier không nhất thiết enqueue mọi old reference. Collector có thể tối ưu để chỉ ghi nhận những giá trị có thể cần thiết theo trạng thái marking và chính sách của nó.

### 4.4. SATB không có nghĩa giữ mọi object từng được tham chiếu

Barrier ghi nhận tham chiếu cũ theo protocol trong chu kỳ marking, không phải lưu mọi reference từng xuất hiện trong suốt vòng đời ứng dụng. Khi chu kỳ kết thúc, buffer được xử lý và snapshot semantics không tiếp tục giữ object mãi mãi.

SATB buffer thường là buffer tạm thời theo thread hoặc cơ chế tương đương. Collector hợp nhất hoặc xử lý các entry đó trong quá trình concurrent marking.

## 5. Incremental update

Incremental update tập trung duy trì bất biến rằng collector không bỏ sót cạnh mới từ vùng đã quét tới object chưa đánh dấu. Khi mutator tạo hoặc thay đổi một reference, barrier có thể ghi nhận **giá trị mới** hoặc object chứa field vừa thay đổi.

Một dạng pseudocode:

~~~text
store(field, newValue)

if concurrentMarkingIsActive:
    if ownerIsBlack && newValueIsWhite:
        enqueue(newValue)
~~~

Barrier có thể trực tiếp đưa target mới vào marking queue. Một biến thể khác ghi nhận object/card bị thay đổi để collector quét lại sau. Chi tiết phụ thuộc collector.

### 5.1. Incremental update theo tri-color

Ban đầu:

~~~text
Root -> A (black)
A.next = null
C = white
~~~

Mutator thực hiện:

~~~java
A.next = C;
~~~

Post-write barrier phát hiện cạnh mới từ A black tới C white và ghi nhận C. Collector đưa C vào gray queue, sau đó quét các cạnh của C.

~~~mermaid
flowchart TD
    A["A đã black"] --> B["Mutator ghi A.next = C"]
    B --> C["Post-write barrier kiểm tra cạnh mới"]
    C --> D{"C còn white?"}
    D -- "Có" --> E["Đưa C vào gray queue"]
    D -- "Không" --> F["Không cần enqueue C"]
    E --> G["Collector quét C"]
    G --> H["C trở thành black"]
~~~

Khi target mới được đưa vào marking, collector tránh bỏ sót object reachable qua cạnh mới.

### 5.2. SATB và incremental update khác nhau ở đâu?

| Tiêu chí | SATB | Incremental update |
|---|---|---|
| Semantics chính | Giữ snapshot logic tại đầu chu kỳ | Theo dõi thay đổi để duy trì bất biến đồ thị trong quá trình đánh dấu |
| Giá trị thường được ghi nhận | Reference cũ trước khi ghi đè | Reference mới sau khi ghi, hoặc object/card chứa cạnh mới |
| Barrier thường gọi | Pre-write barrier | Post-write barrier |
| Khi ứng dụng xóa cạnh | Có thể giữ object cũ sống tới chu kỳ sau | Không nhất thiết giữ object chỉ vì cạnh cũ từng tồn tại |
| Floating garbage | Có thể giữ lại theo snapshot | Phụ thuộc protocol; không có cùng snapshot retention semantics |
| Ví dụ collector | G1 dùng SATB cho concurrent marking | Các thuật toán incremental-update cổ điển; CMS có cơ chế dựa trên modified objects |

Đây là phân biệt khái niệm. Collector thực tế có thể dùng nhiều barrier cho các mục tiêu khác nhau, và một thuật toán không nhất thiết chỉ có đúng một loại write barrier.

## 6. G1: SATB marking và remembered-set barrier

G1 là collector generational, region-based và có các pha concurrent marking. Trong chu kỳ concurrent marking, G1 dùng SATB để bảo vệ snapshot logic của object graph.

Khi ứng dụng ghi một field tham chiếu, G1 có thể cần hai loại công việc khác nhau:

1. **SATB pre-barrier:** ghi nhận old reference để không bỏ sót object sống theo snapshot.
2. **Card-table/post-write barrier:** ghi nhận vùng heap bị sửa đổi, đặc biệt để duy trì thông tin reference giữa các region cho remembered sets.

Hai barrier có mục tiêu khác nhau. Không nên gọi tất cả là SATB barrier.

### 6.1. SATB pre-barrier của G1

Khi concurrent marking đang hoạt động, nếu field sắp bị ghi đè chứa một reference cũ khác null và reference đó cần được ghi nhận, pre-barrier thêm nó vào SATB buffer. Thread-local buffer giảm contention; khi đầy, entry có thể được chuyển tới cấu trúc mà GC worker xử lý.

Pseudocode:

~~~text
old = field

if SATB marking active and old != null:
    record old in thread-local SATB buffer

field = newValue
~~~

Collector xử lý các entry này để hoàn tất snapshot marking. Đây là lý do một object đã bị ứng dụng bỏ tham chiếu vẫn có thể được tính là live trong chu kỳ hiện tại.

### 6.2. Post-write barrier và card table

G1 chia heap thành region. Remembered set của region giúp collector biết những reference từ region khác trỏ vào region đó. Khi một field được ghi, post-write barrier có thể đánh dấu card chứa field là dirty. Các refinement thread xử lý card để cập nhật remembered-set metadata.

Ví dụ:

~~~text
Region A chứa object Owner
Owner.target -> object trong Region B

Mutator đổi Owner.target
    |
    v
Post-write barrier đánh dấu card của Region A
    |
    v
Concurrent refinement xử lý card
    |
    v
Remembered set của Region B được cập nhật
~~~

Mục tiêu là hỗ trợ thu gom chọn lọc region mà vẫn tìm được incoming references từ ngoài region. Đây là bài toán remembered set/cross-region reference, khác với SATB snapshot marking.

### 6.3. Một phép ghi có thể cần cả hai mục tiêu

Một phép gán reference trong G1 có thể kích hoạt pre-barrier cho SATB và post-barrier cho card marking. Một số fast path có thể bỏ qua công việc khi không cần, chẳng hạn marking không hoạt động hoặc reference không tạo ra cross-region edge cần ghi nhận.

Vì vậy, khi đọc về G1 write barrier, hãy hỏi barrier đang phục vụ:
- Snapshot marking?
- Remembered set?
- Cả hai?

Tách mục tiêu sẽ tránh nhầm lẫn giữa old-value logging và card-table tracking.

## 7. Generational GC và remembered set là một bài toán khác

Một generational collector thường thu gom young generation mà không quét toàn bộ old generation mỗi lần. Nhưng object trong old generation có thể trỏ tới object trẻ. Nếu collector chỉ quét young roots và bỏ qua old generation, object trẻ còn được giữ bởi old object có thể bị thu hồi sai.

Remembered set hoặc card table ghi nhận những vùng có thể chứa old-to-young references. Khi young GC chạy, collector quét các vùng được ghi nhận để tìm incoming reference vào young generation.

Ví dụ:

~~~text
Old object O  ----->  Young object Y

Young GC:
  - Không quét toàn bộ old generation.
  - Dùng remembered set/card table để biết vùng chứa O cần được quét.
  - Phát hiện Y còn reachable.
~~~

Đây là một dạng write barrier để duy trì thông tin liên vùng. Nó không đồng nhất với barrier SATB hoặc incremental-update marking, dù implementation có thể dùng cùng một lần ghi để cập nhật nhiều cấu trúc.

### 7.1. So sánh ba mục tiêu barrier

| Mục tiêu | Câu hỏi collector cần trả lời | Dữ liệu thường ghi nhận |
|---|---|---|
| SATB marking | Object nào reachable tại snapshot ban đầu? | Reference cũ bị ghi đè |
| Incremental update marking | Cạnh mới nào có thể nối black tới white? | Reference mới hoặc object bị thay đổi |
| Remembered set/card marking | Vùng nào có reference đi vào vùng đang được thu gom? | Card/region bị ghi tham chiếu |

Trong một collector cụ thể, các barrier có thể được kết hợp, tối ưu hoặc triển khai bằng các đường code khác nhau. Cần đọc tài liệu đúng collector thay vì suy ra semantics chỉ từ tên write barrier.

## 8. Marking termination và xử lý buffer

Concurrent marking thường không thể kết thúc chỉ bằng việc collector worker queue tạm thời rỗng. Mutator vẫn có thể đang giữ các SATB buffer chưa được xử lý hoặc đang thay đổi reference.

Collector cần một protocol để đảm bảo tất cả nguồn công việc liên quan đã được xử lý. Tùy collector, protocol có thể gồm:

- Drain marking work queues.
- Xử lý SATB buffers của các mutator.
- Đồng bộ các worker và kiểm tra work mới được tạo.
- Thực hiện một pha remark/final marking ngắn, thường có safepoint trong G1.
- Hoàn tất việc xác định live set và cập nhật trạng thái marking.

### 8.1. Remark trong G1

G1 concurrent marking thường có pha remark để hoàn tất marking sau khi concurrent work gần kết thúc. Ở pha này, JVM xử lý các thông tin còn lại do mutator tạo ra, bao gồm SATB buffers và các công việc đánh dấu chưa hoàn tất theo protocol.

Remark thường là một pha stop-the-world. Thời gian remark phụ thuộc vào lượng công việc còn lại, số reference cần xử lý, số buffer, live graph và cấu hình runtime.

Không nên kết luận remark chậm chỉ do SATB barrier. Có thể còn nhiều nguyên nhân như live object graph lớn, reference processing, class unloading hoặc các công việc cuối chu kỳ khác.

### 8.2. Floating garbage là trade-off của SATB

Do snapshot semantics, object đã reachable lúc bắt đầu marking có thể tiếp tục được tính là live dù ứng dụng xóa cạnh sau đó. Đây là floating garbage.

Ví dụ:

~~~text
Snapshot:
Root -> A -> B

Trong lúc marking:
A.next = null

SATB:
B vẫn được giữ trong live set của chu kỳ hiện tại

Chu kỳ sau:
Nếu không còn root nào trỏ tới B, B có thể được thu hồi
~~~

Floating garbage không phải memory leak. Nó là object được giữ tạm thời do thuật toán bảo vệ snapshot. Leak là tình huống object không còn cần thiết về mặt nghiệp vụ nhưng vẫn được giữ bởi các đường tham chiếu còn tồn tại qua nhiều chu kỳ.

## 9. Read barrier và concurrent relocation

Một số collector concurrent không chỉ đánh dấu mà còn di chuyển object trong khi ứng dụng tiếp tục chạy. Khi object được chuyển từ vị trí cũ sang vị trí mới, một reference mà mutator đang đọc có thể cần được chuyển hướng tới bản copy mới.

Một **load/read barrier** có thể kiểm tra reference khi đọc và xử lý forwarding hoặc trạng thái relocation. Đây là mục tiêu khác với write barrier dùng cho marking consistency.

Ví dụ khái niệm:

~~~text
Mutator đọc reference R
    |
    v
Load barrier kiểm tra trạng thái R
    |
    +-- R còn hợp lệ --> dùng object
    |
    +-- R đã được chuyển --> theo forwarding metadata tới object mới
~~~

Shenandoah và ZGC dùng các dạng barrier để hỗ trợ concurrent operations; chi tiết khác nhau đáng kể giữa hai collector và giữa các phiên bản. Không nên suy ra rằng load barrier của một collector chính là SATB pre-barrier của G1.

### 9.1. Tách marking barrier khỏi relocation barrier

| Barrier | Mục tiêu |
|---|---|
| SATB pre-write barrier | Giữ snapshot marking bằng old reference |
| Incremental-update post-write barrier | Ghi nhận cạnh mới có thể làm bỏ sót object |
| Card-table post-write barrier | Cập nhật vùng reference có thể cần quét cho remembered set |
| Load/read barrier | Xử lý reference khi đọc, có thể phục vụ relocation hoặc marking tùy collector |

Một collector có thể kết hợp nhiều loại barrier. Khi đọc tài liệu hoặc profiler output, hãy xác định barrier được nói tới thuộc giai đoạn nào.

## 10. Write barrier ảnh hưởng hiệu năng như thế nào?

Write barrier nằm trên đường ghi reference, nên có thể ảnh hưởng throughput của ứng dụng. Nhưng chi phí thực tế phụ thuộc workload và collector.

Các yếu tố:

- Số lượng reference writes mỗi giây.
- Tỷ lệ ghi vào object trong vùng cần marking.
- Tỷ lệ reference cũ khác null cần ghi SATB.
- Tỷ lệ dirty card và chi phí refinement.
- Buffer overflow và slow path.
- Số worker GC và mức CPU cạnh tranh với mutator.
- Layout object graph và locality.

### 10.1. Buffer theo thread giảm contention

Thay vì mỗi phép ghi gọi một cấu trúc global có lock, runtime có thể ghi entry vào buffer cục bộ của thread. Khi buffer đầy, một slow path chuyển nó cho collector xử lý.

Cách này giảm đồng bộ ở fast path nhưng không loại bỏ chi phí. Nếu ứng dụng thay đổi rất nhiều reference, buffer có thể đầy thường xuyên và tạo thêm công việc cho GC worker.

### 10.2. Barrier có thể được tối ưu theo trạng thái

Nếu concurrent marking không hoạt động, SATB pre-barrier có thể chỉ cần một nhánh nhanh để bỏ qua phần ghi nhận old reference. Nếu reference cũ null, không có object cũ để enqueue. Nếu một card đã dirty, post-barrier có thể tránh ghi lặp lại trong một số trường hợp.

Các tối ưu cụ thể phụ thuộc compiler, collector và phiên bản HotSpot. Đừng dùng một pseudocode đơn giản để suy ra số instruction hoặc chi phí chính xác của barrier.

### 10.3. Không nên tránh ghi reference bằng mọi giá

Một thiết kế giảm số reference writes có thể giảm barrier traffic, nhưng không nên làm code khó hiểu hoặc thay đổi semantics chỉ để giảm GC overhead chưa được đo. Hãy profile trước để xác định barrier/refinement có phải bottleneck hay không.

## 11. Quan sát concurrent marking trong GC log

Bật unified GC logging trên HotSpot JDK 9 trở lên:

~~~shell
java -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Với G1, log có thể cho thấy các pha như concurrent marking, remark và cleanup. Tên phase và chi tiết thay đổi theo JDK. Ví dụ minh họa:

~~~text
[info][gc] GC(42) Concurrent Mark Cycle
[info][gc] GC(42) Pause Remark
[info][gc] GC(42) Pause Cleanup
[info][gc] GC(42) Concurrent Mark Cycle 180.000ms
~~~

Đây chỉ là dạng rút gọn minh họa. Log thực tế có thể in nhiều worker, phase duration, heap occupancy và thông tin SATB/refinement tùy mức log.

### 11.1. Các câu hỏi khi đọc log

- Concurrent mark cycle bắt đầu và kết thúc lúc nào?
- Remark pause kéo dài bao lâu?
- Cleanup có tạo pause đáng kể không?
- Có young GC xen giữa concurrent marking không?
- Có dấu hiệu concurrent cycle bị khởi động lại hoặc chuyển sang một chế độ khác không?
- Allocation rate và heap occupancy thay đổi thế nào trong chu kỳ?
- CPU dành cho GC worker có cạnh tranh với application thread không?

GC log thường không in từng SATB entry hoặc từng barrier invocation. Muốn phân tích chi phí barrier, cần kết hợp JFR, profiler hoặc thông tin runtime cụ thể.

### 11.2. Ghi log chi tiết hơn

Có thể tăng mức log cho nhóm GC trong môi trường điều tra:

~~~shell
java -Xlog:gc*=debug:file=gc-debug.log:time,uptime,level,tags -jar service.jar
~~~

Dùng java -Xlog:help để kiểm tra tag và level hợp lệ của JDK. Debug/trace có thể tạo log lớn và overhead; không bật vô thời hạn trên production nếu chưa đánh giá tác động.

## 12. Dùng JFR và profiler để quan sát tác động

JFR giúp ghép GC phase, CPU load, allocation và thread activity trong một timeline.

Bắt đầu recording:

~~~shell
jcmd <pid> JFR.start name=gc-marking settings=profile duration=120s filename=gc-marking.jfr
~~~

Đọc tóm tắt và metadata:

~~~shell
jfr summary gc-marking.jfr
jfr metadata gc-marking.jfr
~~~

Các event GC có thể gồm những event như jdk.GarbageCollection, jdk.GCPhasePause, jdk.GCPhaseConcurrent hoặc event liên quan allocation và CPU. Tên event và mức chi tiết tùy JDK/settings; hãy kiểm tra metadata trước khi lọc.

Ví dụ:

~~~shell
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCPhaseConcurrent gc-marking.jfr
~~~

JFR không nhất thiết ghi riêng từng write barrier. Nó có thể cho biết GC phase dài, CPU cạnh tranh, allocation rate hoặc thread nào tiêu thụ CPU. Để xác định barrier traffic cụ thể, có thể cần profiler sampling, hardware counters hoặc build/runtime diagnostic phù hợp.

### 12.1. Khi nào nghi ngờ barrier overhead?

Một số dấu hiệu cần kiểm tra:

- Workload có số lượng reference writes rất cao.
- CPU tăng trong concurrent marking dù live set không tăng tương ứng.
- GC worker và mutator cùng tiêu thụ CPU đáng kể.
- Remark hoặc refinement work tăng theo tần suất cập nhật object graph.
- Thay đổi cấu trúc dữ liệu làm giảm pointer mutation và cải thiện throughput trong benchmark lặp lại.

Những dấu hiệu này không đủ để kết luận barrier là nguyên nhân. Có thể chi phí đến từ object allocation, cache miss, card refinement, reference processing hoặc logic ứng dụng khác.

## 13. Ví dụ thực tế: cache thay thế tham chiếu liên tục

Giả sử ứng dụng có cache cập nhật value theo key:

~~~java
final class Entry {
    volatile Object value;
}

void refresh(Entry entry, Object replacement) {
    entry.value = replacement;
}
~~~

Nếu cache refresh hàng triệu lần mỗi giây trong lúc concurrent marking, mỗi phép ghi có thể đi qua write barrier. Với SATB, old reference có thể được ghi nhận nếu cần để bảo vệ snapshot. Với remembered set, card chứa field có thể được đánh dấu dirty nếu phép ghi tạo cạnh liên vùng.

Một hướng điều tra:

1. Đo tần suất refresh và số reference writes.
2. Thu GC log để xác định thời điểm concurrent mark và remark.
3. Dùng JFR để đối chiếu GC phase, CPU và allocation.
4. Kiểm tra cache có thay object không cần thiết hay chỉ cập nhật một field primitive.
5. Nếu semantics cho phép, giảm churn bằng cách tránh tạo object mới liên tục hoặc gộp cập nhật.
6. Benchmark lại throughput, latency, allocation và GC trên cùng workload.

Không nên thay volatile bằng plain field để tránh barrier. Volatile giải quyết visibility/order của Java Memory Model; write barrier của GC là cơ chế runtime khác. Xóa volatile có thể tạo data race mà không loại bỏ đúng chi phí GC.

### 13.1. Reference mutation và object lifetime là hai chuyện khác nhau

Một cache có thể thay reference liên tục nhưng live set vẫn ổn định nếu object cũ nhanh chóng không còn reachable. Ngược lại, cache có thể ít thay đổi reference nhưng giữ một object graph rất lớn lâu dài.

Vì vậy, hãy đo cả:

- Reference mutation rate.
- Allocation rate.
- Live set và retained heap.
- GC marking/refinement work.
- CPU và request latency.

Không dùng số lượng write barrier như đại diện trực tiếp cho memory leak.

## 14. Phân biệt marking inconsistency với memory leak

Một object được giữ lại trong một chu kỳ SATB vì snapshot semantics không tự động là leak. Memory leak thường xảy ra khi ứng dụng giữ reference tới object lâu hơn vòng đời nghiệp vụ dự kiến.

| Hiện tượng | Đặc điểm |
|---|---|
| Floating garbage do SATB | Object bị bỏ tham chiếu sau snapshot nhưng được giữ tới chu kỳ hiện tại; có thể thu hồi ở chu kỳ sau |
| Object còn reachable thật | Có đường tham chiếu từ GC root trong heap hiện tại |
| Memory leak | Object không còn cần thiết nhưng vẫn reachable qua cache, listener, ThreadLocal, static field hoặc object graph |
| Marking bug | Collector bỏ sót object reachable hoặc thu hồi sai; đây là lỗi correctness nghiêm trọng, không phải hành vi bình thường |

Nếu heap occupancy tăng qua nhiều chu kỳ, hãy dùng heap dump, dominator tree và GC log để xác định retained object. Không quy mọi object sống qua một chu kỳ concurrent marking cho floating garbage.

## 15. Quy trình phân tích marking consistency

Khi cần giải thích concurrent marking hoặc nghi ngờ GC bỏ sót/thừa object, hãy đi theo các bước:

1. **Xác định collector và JDK:** G1, Shenandoah, ZGC hay collector khác; ghi vendor/version và flags.
2. **Xác định pha marking:** concurrent mark, remark/final mark hay cleanup.
3. **Xác định barrier semantics:** SATB, incremental update, remembered set hay load barrier.
4. **Vẽ đồ thị tham chiếu nhỏ:** xác định root, object đã quét, object chưa quét và cạnh bị thay đổi.
5. **Xác định thời điểm ghi:** field bị ghi trước hay sau khi object chứa field được quét?
6. **Theo dõi old và new reference:** SATB cần quan tâm old value; incremental update cần quan tâm edge mới.
7. **Kiểm tra buffer/queue completion:** collector đã xử lý hết work được ghi nhận chưa?
8. **Đọc GC log:** thời lượng concurrent mark, remark, cleanup và các pha liên quan.
9. **Ghép JFR/profiler:** CPU, allocation, GC workers và latency cùng timeline.
10. **Đo workload mutation:** tần suất ghi reference, card dirty và object churn.
11. **Phân biệt floating garbage với leak:** quan sát qua nhiều chu kỳ và kiểm tra reachability trong heap dump.
12. **Chỉ tuning khi có bằng chứng:** thay đổi workload, collector hoặc cấu hình rồi đo lại cùng điều kiện.

Nếu nghi ngờ lỗi correctness của collector, cần một reproducer tối thiểu và báo cáo theo đúng quy trình của vendor/JDK. Không dùng một lần heap dump hoặc một dòng log để kết luận GC đã thu hồi sai object.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Concurrent marking nhìn thấy heap bất biến | Mutator vẫn thay đổi reference; barrier duy trì semantics marking |
| SATB ghi nhận reference mới | SATB thường ghi nhận old reference trước khi field bị ghi đè |
| Incremental update ghi nhận old reference | Nó tập trung vào cạnh mới hoặc object bị thay đổi để tránh black-to-white |
| SATB và remembered set là một | SATB bảo vệ snapshot marking; remembered set tìm incoming references vào vùng được thu gom |
| Mọi write barrier đều là method call Java | Barrier thường được chèn ở runtime/JIT và có fast path |
| Floating garbage là memory leak | Floating garbage có thể được thu hồi ở chu kỳ sau |
| G1 chỉ có một write barrier | G1 có các barrier cho SATB và card/remembered-set tracking |
| Load barrier giống SATB pre-barrier | Load barrier xử lý tham chiếu khi đọc, thường phục vụ mục tiêu khác như relocation |
| Không thấy SATB event trong GC log nghĩa là không có barrier | Log thường không ghi từng barrier invocation |
| Reference write nhiều chắc chắn gây GC pause dài | Cần đo barrier/refinement CPU, marking work và latency |
| Xóa volatile giúp giảm GC barrier đúng cách | Volatile và GC write barrier phục vụ hai hợp đồng khác nhau |
| Object sống qua một chu kỳ là leak | Có thể là snapshot retention; cần kiểm tra qua nhiều chu kỳ và reachability |

## 17. Ghi nhớ

- Concurrent marking diễn ra trong khi mutator vẫn thay đổi object graph; collector cần protocol để không bỏ sót object reachable.
- Tri-color marking dùng white, gray và black; bất biến black-to-white giúp giải thích nguy cơ bỏ sót cạnh mới.
- SATB bảo vệ snapshot logic bằng cách ghi nhận old reference trước khi field bị ghi đè.
- SATB có thể giữ floating garbage tới chu kỳ sau; đây là trade-off, không tự động là leak.
- Incremental update ghi nhận cạnh mới hoặc object bị thay đổi để collector tiếp tục khám phá object chưa đánh dấu.
- G1 dùng SATB pre-barrier cho concurrent marking và post-write/card barrier cho remembered-set tracking.
- Remembered set giải quyết incoming references giữa vùng/young-old; nó không đồng nhất với marking snapshot.
- Read/load barrier là một cơ chế khác, có thể hỗ trợ relocation hoặc thao tác tham chiếu khi đọc.
- Remark/final marking hoàn tất các work buffer và queue theo protocol của collector.
- GC log và JFR cho biết phase, duration, CPU và allocation; chúng thường không ghi từng barrier operation.
- Phân tích đúng cần xác định collector, JDK, barrier semantics và timeline thay đổi reference.
- Đo mutation rate, allocation, live set, GC phase và latency trước khi tối ưu cấu trúc dữ liệu.

Khi ứng dụng vẫn thay đổi tham chiếu trong lúc GC đánh dấu, hãy hỏi collector đang bảo vệ snapshot ban đầu hay đang theo dõi cạnh mới. SATB và incremental update trả lời hai bài toán khác nhau; remembered set và load barrier lại phục vụ những mục tiêu riêng. Tách đúng các cơ chế này sẽ giúp đọc GC log và giải thích object sống sót mà không nhầm floating garbage với memory leak.

