# Hàng rào đọc, hàng rào ghi và phối hợp với mã ứng dụng

Một bộ thu gom rác (garbage collector, GC) cần biết đối tượng nào còn được chương trình sử dụng. Với tracing GC, collector lần theo các tham chiếu bắt đầu từ những gốc sống (roots) để xác định đối tượng còn reachable. Nhưng khi ứng dụng vẫn đang chạy, mã ứng dụng có thể tạo, thay thế hoặc xóa tham chiếu ngay trong lúc collector đang duyệt đồ thị đối tượng. Nếu collector không quan sát được những thay đổi đó, nó có thể bỏ sót một đối tượng còn sống hoặc tiếp tục dùng một địa chỉ đã được di chuyển.

**Read barrier (hàng rào đọc)** và **write barrier (hàng rào ghi)** là các cơ chế phối hợp giữa mã ứng dụng và GC tại thời điểm chương trình đọc hoặc ghi tham chiếu. Chúng giúp collector duy trì các bất biến của thuật toán khi ứng dụng tiếp tục thay đổi dữ liệu, hoặc giúp truy cập đúng đối tượng khi GC đang di chuyển vùng nhớ.

Bài học thuộc chương **Thu gom rác** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các cơ chế được trình bày ở mức kiến trúc runtime và tracing GC; không phải mọi collector đều dùng cả read barrier lẫn write barrier, và cách triển khai cụ thể phụ thuộc thuật toán, compiler, kiến trúc CPU và môi trường thực thi.

## 1. Vì sao GC cần phối hợp với mã ứng dụng?

GC và mã ứng dụng có hai mục tiêu diễn ra đồng thời:

- **Mutator (bên thay đổi dữ liệu):** chương trình tiếp tục đọc, tạo, thay đổi và bỏ các tham chiếu giữa đối tượng.
- **Collector (bên thu gom):** runtime xác định đối tượng còn sống, đánh dấu, di chuyển hoặc thu hồi vùng nhớ.

Nếu collector dừng toàn bộ ứng dụng trong suốt quá trình quét, nó có thể nhìn thấy một đồ thị đối tượng ổn định. Cách này được gọi khái quát là stop-the-world collection. Tuy nhiên, dừng ứng dụng quá lâu có thể làm tăng độ trễ và ảnh hưởng khả năng phản hồi.

Một số GC vì vậy thực hiện một phần công việc đồng thời với ứng dụng. Khi mutator thay đổi tham chiếu trong lúc collector đang đánh dấu hoặc di chuyển đối tượng, runtime cần cơ chế ghi nhận hoặc điều chỉnh các truy cập đó. Read/write barriers là một phần của cơ chế phối hợp này.

~~~mermaid
sequenceDiagram
    participant M as Mã ứng dụng (Mutator)
    participant B as Read/Write Barrier
    participant G as Garbage Collector
    M->>B: Đọc hoặc ghi tham chiếu
    B->>B: Kiểm tra điều kiện cần xử lý
    B-->>M: Cho phép tiếp tục hoặc thực hiện slow path
    G->>G: Đánh dấu / quét / di chuyển đối tượng
    B->>G: Ghi nhận tham chiếu hoặc vùng nhớ cần xử lý
    G-->>B: Cập nhật trạng thái GC
~~~

Sơ đồ mô tả tương tác khái quát. Barrier có thể chạy hoàn toàn inline trong mã máy, ghi vào buffer cục bộ của luồng, gọi một routine runtime hoặc phối hợp qua metadata. Không nhất thiết mỗi lần đọc/ghi đều phải gọi một hàm GC đầy đủ.

## 2. Đồ thị đối tượng và thuật ngữ cần biết

Tracing GC xem các đối tượng và tham chiếu như một đồ thị:

- **Object:** vùng dữ liệu được runtime quản lý.
- **Reference / edge:** quan hệ từ một đối tượng tới đối tượng khác.
- **Root:** tham chiếu bắt đầu từ nơi GC xem là gốc sống, chẳng hạn stack, thanh ghi đã được mô tả, biến toàn cục hoặc handle được đăng ký.
- **Mutator:** luồng thực thi ứng dụng làm thay đổi đồ thị.
- **Marking:** quá trình xác định đối tượng reachable.
- **Sweeping / reclamation:** quá trình thu hồi đối tượng không còn sống.
- **Relocation / compaction:** di chuyển đối tượng và cập nhật các tham chiếu cần thiết.

Một mô hình thường dùng để giải thích marking là **tri-color abstraction**:

| Màu | Ý nghĩa |
| --- | --- |
| **White** | Đối tượng chưa được phát hiện là sống trong chu kỳ đánh dấu hiện tại. |
| **Gray** | Đối tượng đã được phát hiện, nhưng các tham chiếu đi ra từ nó chưa được quét hết. |
| **Black** | Đối tượng đã được quét; các tham chiếu đi ra từ nó đã được xử lý theo thuật toán. |

Collector thường bắt đầu với các root, đưa đối tượng được tìm thấy vào gray, rồi quét các tham chiếu của chúng. Sau khi quét xong, đối tượng trở thành black. Những đối tượng còn white khi kết thúc marking có thể được xem là không reachable và đủ điều kiện thu hồi, nếu các pha khác của thuật toán cũng đã hoàn tất.

## 3. Vấn đề khi mutator thay đổi đồ thị trong lúc marking

Giả sử collector đã quét đối tượng A và tô A thành black. Trong lúc đó, ứng dụng ghi một tham chiếu từ A tới đối tượng B vẫn đang white.

~~~mermaid
flowchart LR
    A["A: Black"] -->|"Ứng dụng vừa ghi"| B["B: White"]
    C["Collector đã quét A"] -.-> A
    D["B chưa được phát hiện"] -.-> B
~~~

Nếu collector dựa vào bất biến rằng black object không trỏ tới white object, tham chiếu mới từ A tới B đã phá vỡ bất biến. Nếu không có cơ chế ghi nhận, B có thể vẫn white khi marking kết thúc dù ứng dụng đang giữ nó qua A.

Một tình huống khác: collector chưa quét một đối tượng A, ứng dụng thay thế tham chiếu duy nhất từ A tới B bằng tham chiếu tới C. Nếu thuật toán muốn bảo toàn đồ thị tại thời điểm bắt đầu marking, việc xóa cạnh A tới B có thể khiến collector bỏ sót B.

Các thuật toán concurrent/incremental GC dùng những quy tắc khác nhau để xử lý thay đổi đồ thị. Write barrier giúp collector quan sát những thay đổi cần thiết; read barrier có thể giúp duy trì tính đúng đắn khi ứng dụng tải tham chiếu, đặc biệt trong các collector di chuyển đối tượng đồng thời.

## 4. Write barrier là gì?

**Write barrier** là thao tác được thực hiện khi mã ứng dụng ghi một tham chiếu vào vị trí có thể được GC quản lý. Barrier bổ sung công việc để collector biết rằng đồ thị tham chiếu đã thay đổi hoặc cần quét lại một vùng liên quan.

Một phép ghi thông thường:

~~~text
object.field = new_object
~~~

Có thể được runtime/compiler biến thành dạng khái niệm:

~~~text
old_value = object.field
object.field = new_object
write_barrier(object, old_value, new_object)
~~~

Thứ tự chính xác của thao tác barrier phụ thuộc thuật toán. Một số barrier chạy trước khi ghi để ghi nhận giá trị cũ; một số chạy sau khi ghi để ghi nhận giá trị mới; một số kết hợp cả hai.

Write barrier không nhất thiết sao chép đối tượng hoặc ngăn phép ghi. Mục tiêu của nó là giữ cho GC có đủ thông tin để tiếp tục marking, duy trì remembered set hoặc cập nhật các tham chiếu khi cần.

## 5. Incremental-update write barrier

Một chiến lược phổ biến là **incremental update**. Collector cố gắng duy trì bất biến rằng một đối tượng black đã được quét không được phép trỏ tới một đối tượng white chưa được phát hiện.

Khi mutator ghi tham chiếu từ black object tới white object, write barrier có thể đánh dấu đối tượng đích là gray hoặc đưa nó vào hàng đợi cần quét.

~~~text
function write_barrier_incremental_update(source, new_target):
    if marking_is_active
       and color(source) == BLACK
       and color(new_target) == WHITE:
        shade_gray(new_target)

function store_reference(source, slot, new_target):
    slot = new_target
    write_barrier_incremental_update(source, new_target)
~~~

Đây là pseudocode mô tả ý tưởng; một collector thực tế có thể kiểm tra metadata, dùng thread-local buffer hoặc trì hoãn thao tác shade. Một số triển khai thực hiện barrier trước hoặc sau store, với thứ tự bộ nhớ phù hợp.

Sau barrier, B không còn bị bỏ qua: nó được đưa vào gray work queue và collector sẽ quét các tham chiếu của B. Nhờ đó, một đối tượng mới được nối vào phần đồ thị đã quét vẫn được phát hiện.

## 6. Snapshot-at-the-beginning (SATB) write barrier

Một chiến lược khác là **Snapshot-at-the-beginning (SATB)**. Ý tưởng là bảo toàn những đối tượng có thể reachable trong đồ thị tại thời điểm bắt đầu chu kỳ marking, dù ứng dụng thay đổi hoặc xóa các tham chiếu trong khi collector đang chạy.

Với SATB, barrier thường ghi nhận **giá trị tham chiếu cũ** trước khi nó bị ghi đè. Giá trị cũ được đưa vào một buffer hoặc hàng đợi để collector có thể tiếp tục đánh dấu đối tượng mà snapshot ban đầu đã trỏ tới.

~~~text
function write_barrier_satb(old_target):
    if marking_is_active and old_target is not null:
        enqueue_satb_buffer(old_target)

function store_reference(source, slot, new_target):
    old_target = slot
    write_barrier_satb(old_target)
    slot = new_target
~~~

Ví dụ:

~~~mermaid
flowchart TD
    A["Trước khi ghi: A trỏ tới B"] --> B["Collector bắt đầu marking"]
    B --> C["Ứng dụng thay A.reference từ B sang C"]
    C --> D["SATB barrier ghi nhận tham chiếu cũ B"]
    D --> E["Collector vẫn quét B theo snapshot ban đầu"]
    C --> F["Ứng dụng tiếp tục sử dụng C"]
~~~

SATB giúp collector bảo toàn những đối tượng reachable tại snapshot ban đầu. Nó có thể đánh dấu dư một số đối tượng đã không còn được ứng dụng cần ở thời điểm hiện tại; các đối tượng đó thường chỉ được thu hồi ở chu kỳ sau.

Incremental update và SATB là hai cách duy trì tính đúng đắn khác nhau. Không nên trộn giả định của hai thuật toán khi phân tích một collector cụ thể. Có hệ thống dùng biến thể hoặc kết hợp nhiều cơ chế.

## 7. Card marking và remembered set

Một ứng dụng có thể có heap lớn với rất nhiều đối tượng. Nếu mỗi lần ghi tham chiếu đều phải đưa đối tượng đích vào một hàng đợi chi tiết, chi phí có thể cao. **Card marking** là kỹ thuật ghi nhận vùng bộ nhớ bị thay đổi theo đơn vị lớn hơn đối tượng.

Heap được chia thành các vùng nhỏ gọi là card. Khi ứng dụng ghi một tham chiếu vào một card, write barrier đánh dấu card đó là dirty. Sau đó collector quét các card bẩn để tìm những tham chiếu cần xử lý.

~~~mermaid
flowchart TB
    H["Heap chia thành các card"]
    H --> C1["Card 1: sạch"]
    H --> C2["Card 2: bẩn"]
    H --> C3["Card 3: sạch"]
    C2 --> S["Collector quét các slot tham chiếu trong card bẩn"]
    S --> R["Cập nhật remembered set / đánh dấu đối tượng đích"]
~~~

Card marking thường được dùng trong GC phân thế hệ hoặc collector theo vùng:

- Heap được chia thành vùng già và vùng trẻ, hoặc các region có vai trò khác nhau.
- Một đối tượng ở vùng già có thể giữ tham chiếu tới đối tượng ở vùng trẻ.
- Nếu collector thu gom vùng trẻ mà chỉ quét các root bên ngoài, nó có thể bỏ sót tham chiếu xuất phát từ vùng già.
- Write barrier đánh dấu card hoặc ghi vào remembered set khi phát sinh tham chiếu liên thế hệ/liên vùng.
- Khi thu gom vùng trẻ, collector quét các card/entry đã ghi nhận để tìm những đối tượng trẻ còn được giữ.

### 7.1. Remembered set

**Remembered set** là cấu trúc lưu thông tin về các tham chiếu hoặc vùng có thể chứa tham chiếu đi qua ranh giới mà collector cần quan tâm, chẳng hạn từ old generation sang young generation.

Remembered set có thể lưu địa chỉ slot chính xác, vùng/card bẩn hoặc metadata theo region. Cách lưu ảnh hưởng độ chính xác và chi phí:

- Lưu chính xác từng slot có thể giảm công việc quét nhưng tốn metadata/cập nhật.
- Lưu theo card rẻ hơn khi ghi, nhưng collector có thể phải quét thêm những slot không thực sự chứa tham chiếu liên thế hệ.

### 7.2. Card marking không phải lúc nào cũng là marking đối tượng

Trong card marking, barrier có thể chỉ đặt một bit hoặc trạng thái dirty cho card. Nó không nhất thiết đánh dấu ngay đối tượng đích là live. Collector sẽ đọc lại card sau đó để tìm các tham chiếu cần thiết.

Đây là cách chuyển chi phí từ mỗi phép ghi sang một pha quét có kiểm soát, thường hữu ích khi số lần ghi lớn và nhiều ghi xảy ra trong cùng một card.

## 8. Read barrier là gì?

**Read barrier** là thao tác được thực hiện khi mã ứng dụng đọc một tham chiếu từ vị trí có thể chịu ảnh hưởng bởi GC. Khác với write barrier, read barrier chạy ở đường tải tham chiếu (load path).

Read barrier có thể được dùng để:

- Kiểm tra một đối tượng đã được di chuyển hay chưa.
- Theo con trỏ chuyển tiếp (forwarding pointer) tới vị trí mới của đối tượng.
- Đánh dấu hoặc ghi nhận đối tượng khi thuật toán cần theo dõi thao tác đọc.
- Duy trì tính nhất quán khi collector di chuyển hoặc đánh dấu đồng thời với mutator.

Không phải mọi GC đều cần read barrier. Một collector không di chuyển đối tượng có thể không cần read barrier để xử lý relocation; một collector khác có thể chỉ dùng read barrier ở một số vùng hoặc giai đoạn.

Ví dụ khái niệm:

~~~text
function read_reference(slot):
    value = load(slot)
    return read_barrier(value)
~~~

Barrier có thể chỉ kiểm tra một bit nhanh rồi trả về giá trị ban đầu, hoặc chạy slow path để đọc forwarding metadata và trả về tham chiếu đã được cập nhật.

## 9. Read barrier và forwarding pointer khi di chuyển đối tượng

Một collector có compacting hoặc concurrent relocation có thể di chuyển đối tượng từ vị trí cũ sang vị trí mới để giảm phân mảnh hoặc tổ chức lại heap.

Giả sử đối tượng X được chuyển từ địa chỉ cũ sang địa chỉ mới. Trong khi quá trình cập nhật mọi tham chiếu chưa hoàn tất, một luồng ứng dụng có thể vẫn đọc slot chứa địa chỉ cũ. Runtime cần cách bảo đảm luồng đó tiếp cận đúng đối tượng.

Một kỹ thuật là **forwarding pointer**: vùng hoặc header của đối tượng cũ chứa thông tin chỉ tới vị trí mới. Read barrier kiểm tra và đi theo con trỏ chuyển tiếp.

~~~mermaid
flowchart LR
    S["Slot tham chiếu"] --> O["Địa chỉ cũ của X"]
    O --> F["Forwarding pointer"]
    F --> N["Địa chỉ mới của X"]
    N --> V["Đối tượng X đang được sử dụng"]
~~~

Pseudocode minh họa:

~~~text
function read_barrier(reference):
    if reference is null:
        return null

    if reference.is_forwarded:
        return reference.forwarding_target

    return reference
~~~

Đây là mô hình đơn giản. Triển khai thực tế phải xử lý race khi nhiều luồng cùng đọc hoặc di chuyển đối tượng, đảm bảo forwarding metadata được công bố đúng thứ tự và tránh trả về vùng cũ đã bị tái sử dụng.

### 9.1. Self-healing reference

Một số thiết kế không chỉ trả về địa chỉ mới mà còn cập nhật lại slot chứa tham chiếu cũ. Lần đọc sau có thể truy cập trực tiếp địa chỉ mới, giảm chi phí đi qua forwarding pointer.

Quá trình cập nhật slot này thường được gọi là self-healing. Nó cũng là một thao tác ghi tham chiếu, vì vậy có thể cần phối hợp với quy tắc write barrier hoặc cơ chế đồng bộ của collector.

### 9.2. Read barrier trong concurrent relocation

Khi collector di chuyển đối tượng trong lúc ứng dụng chạy, cần xác định:

- Đối tượng nào đã được chuyển?
- Đối tượng nào vẫn ở vị trí cũ?
- Luồng ứng dụng có thể đang giữ địa chỉ cũ trong thanh ghi hoặc biến cục bộ không?
- Khi đọc slot, làm sao biết phải dùng địa chỉ nào?
- Khi ghi tham chiếu mới, làm sao tránh tái đưa địa chỉ cũ vào đồ thị?

Read barrier giúp xử lý đường tải; write barrier hoặc cơ chế cập nhật tham chiếu giúp xử lý đường ghi. Một collector có thể dùng thêm handshake, pinning hoặc pha đồng bộ để hoàn tất relocation an toàn.

## 10. Kết hợp read barrier và write barrier

Read barrier và write barrier giải quyết các điểm khác nhau trong tương tác giữa mutator và collector:

| Cơ chế | Thời điểm | Mục tiêu thường gặp |
| --- | --- | --- |
| **Write barrier** | Khi ghi/thay thế tham chiếu | Ghi nhận thay đổi đồ thị, bảo toàn snapshot, duy trì marking invariant hoặc nhớ tham chiếu liên vùng. |
| **Read barrier** | Khi đọc/tải tham chiếu | Đảm bảo tham chiếu được dùng là hợp lệ, theo forwarding pointer, hoặc hỗ trợ thuật toán marking/relocation. |
| **Safepoint / handshake** | Tại điểm phối hợp được xác định | Cho collector quan sát hoặc cập nhật trạng thái luồng một cách an toàn. |

Một collector có thể chỉ cần write barrier cho concurrent marking; một collector di chuyển đối tượng đồng thời có thể cần read barrier; một thiết kế khác dùng cả hai. Việc có barrier nào phụ thuộc thuật toán và bảo đảm mà runtime chọn.

~~~mermaid
flowchart TD
    A["Mã ứng dụng truy cập tham chiếu"] --> B{"Thao tác nào?"}
    B -- "Đọc" --> C["Read barrier"]
    C --> D["Resolve forwarding / kiểm tra trạng thái / trả tham chiếu"]
    B -- "Ghi" --> E["Write barrier"]
    E --> F["Ghi nhận old/new reference hoặc dirty card"]
    D --> G["Tiếp tục công việc ứng dụng"]
    F --> G
    F --> H["Collector xử lý metadata / queue / remembered set"]
~~~

## 11. Phối hợp với mutator: safepoint và handshake

Barrier xử lý những thay đổi ở điểm đọc/ghi tham chiếu, nhưng collector còn cần quan sát các root và trạng thái thực thi của luồng.

### 11.1. Safepoint

**Safepoint** là điểm mà runtime có thể tạm dừng một luồng ứng dụng và biết cách quan sát trạng thái của nó an toàn. Tại đó, runtime có thể xác định các tham chiếu sống trong stack/register theo metadata do compiler hoặc runtime cung cấp.

Safepoint có thể được đặt tại:

- Điểm gọi hàm hoặc điểm quay về được compiler lựa chọn.
- Vòng lặp có polling check.
- Điểm cấp phát bộ nhớ.
- Điểm chuyển trạng thái hoặc gọi runtime.
- Những vị trí khác mà runtime bảo đảm trạng thái có thể được quét/cập nhật.

Không phải mọi lệnh máy đều là safepoint. Nếu GC cần di chuyển đối tượng, runtime phải biết cách cập nhật hoặc xử lý các tham chiếu đang nằm trong thanh ghi và stack.

### 11.2. Stop-the-world và concurrent phases

Một collector có thể dừng các mutator trong một khoảng ngắn để:

- Chụp hoặc quét roots.
- Thiết lập trạng thái marking.
- Hoàn tất một pha cập nhật tham chiếu.
- Xác nhận không còn luồng nào giữ địa chỉ cũ trước khi thu hồi vùng di chuyển.

Sau đó collector có thể chạy đồng thời với ứng dụng và dựa vào barriers để duy trì bất biến. Một số pha cuối vẫn có thể cần dừng ngắn để hoàn tất.

### 11.3. Thread handshake

Thay vì yêu cầu mọi luồng dừng cùng một thời điểm toàn cục, runtime có thể dùng handshake để phối hợp từng luồng. Mỗi luồng phản hồi tại một điểm an toàn, cho phép collector hoặc runtime thực hiện công việc cần thiết với trạng thái của luồng đó.

Safepoint và handshake là cơ chế phối hợp luồng; chúng không đồng nghĩa với read/write barrier. Chúng bổ sung cho nhau trong việc quan sát roots, cập nhật tham chiếu và bảo đảm collector không đụng vào trạng thái đang thay đổi ngoài quy tắc.

## 12. Root scanning và tham chiếu trong thanh ghi/stack

GC không thể chỉ quét heap. Một đối tượng có thể còn sống vì được tham chiếu từ:

- Stack của luồng.
- Thanh ghi CPU được compiler/runtime mô tả.
- Biến toàn cục hoặc vùng dữ liệu tĩnh.
- Handle table hoặc root registry.
- Một số vùng nhớ native đã được đăng ký với runtime.

Collector cần biết vị trí nào chứa tham chiếu có ý nghĩa. Với GC chính xác (precise GC), compiler/runtime có thể cung cấp stack maps hoặc metadata để phân biệt pointer/reference với dữ liệu số thông thường.

Nếu ứng dụng hoặc mã native giấu một tham chiếu trong vùng nhớ mà GC không biết, collector có thể không nhận ra đối tượng còn sống. Khi tích hợp native code, runtime thường cung cấp handle, pinning hoặc API đăng ký root để giữ đối tượng an toàn.

Read/write barrier không thay thế root scanning. Barrier xử lý tham chiếu ở các điểm truy cập; root scanning xác định những tham chiếu đang giữ đối tượng sống từ các gốc.

## 13. Compiler và runtime chèn barrier như thế nào?

Mã ứng dụng thường không tự gọi barrier cho mọi thao tác. Compiler, JIT hoặc runtime có thể tự động chèn logic vào các điểm tải/ghi tham chiếu mà GC quản lý.

Ví dụ trước khi chèn barrier:

~~~text
child = parent.child
parent.child = new_child
~~~

Mã sau khi compiler/runtime xử lý có thể tương đương về mặt khái niệm:

~~~text
child = gc_read_barrier(parent.child)
old_child = parent.child
parent.child = new_child
gc_write_barrier(parent, old_child, new_child)
~~~

Mã thực tế có thể dùng inline fast path, bit kiểm tra, thread-local buffer, card table hoặc lệnh atomic. Barrier có thể bị loại bỏ ở một số vị trí nếu compiler chứng minh thao tác không cần thiết và vẫn bảo toàn bất biến GC.

### 13.1. Mọi đường ghi tham chiếu cần được xem xét

Nếu một trường có thể chứa tham chiếu được GC quản lý, các đường ghi có thể bao gồm:

- Gán trực tiếp một trường.
- Ghi vào phần tử mảng hoặc buffer chứa reference.
- Sao chép một vùng chứa nhiều tham chiếu.
- Ghi qua native interface hoặc FFI.
- Cập nhật bảng, queue hoặc cấu trúc dữ liệu runtime.
- Ghi trong mã JIT-generated hoặc mã máy được tạo động.

Nếu một đường ghi bỏ qua barrier trong khi thuật toán yêu cầu barrier, collector có thể không phát hiện thay đổi. Vì vậy runtime cần kiểm soát cách compiler, thư viện native và ứng dụng tương tác với vùng nhớ được quản lý.

### 13.2. Bulk copy và vùng nhớ native

Một phép sao chép khối dữ liệu có thể chứa nhiều tham chiếu. Nếu chỉ dùng lệnh copy byte thông thường mà không thực hiện barrier cần thiết, GC có thể bỏ sót các reference mới hoặc mất thông tin về reference cũ.

Runtime có thể cung cấp API copy reference-aware, hoặc compiler/runtime có thể chèn xử lý theo từng vùng/card. Mã native cần dùng giao diện được quy định thay vì tự sao chép vùng chứa reference mà không thông báo cho GC.

## 14. Tương tác với native code, FFI và handle

Một chương trình có thể gọi thư viện native hoặc giao tiếp với thành phần bên ngoài runtime. Điều này tạo ra một ranh giới cần quản lý rõ:

- Native code có thể giữ địa chỉ đối tượng trong thời gian dài.
- GC có thể di chuyển đối tượng trong khi native code vẫn giữ địa chỉ cũ.
- Native code có thể tạo tham chiếu mới hoặc ghi vào vùng nhớ chứa reference.
- Collector có thể không quét được vùng nhớ native nếu vùng đó chưa đăng ký.

Một số cơ chế thường dùng:

| Cơ chế | Mục đích |
| --- | --- |
| **Handle** | Native code giữ một định danh gián tiếp; runtime có thể cập nhật địa chỉ đối tượng khi di chuyển. |
| **Pinned object** | Yêu cầu runtime không di chuyển đối tượng trong một khoảng thời gian xác định. |
| **Registered root** | Đăng ký vùng chứa reference để collector quét theo quy tắc. |
| **Reference-aware API** | Thực hiện ghi/copy tham chiếu và barrier cần thiết. |

Pinning có thể làm giảm khả năng compact hoặc tạo phân mảnh nếu giữ quá lâu. Handle và registered roots cũng có chi phí quản lý; cần tuân thủ lifetime và quy tắc unregister.

## 15. GC barrier khác CPU memory fence như thế nào?

Tên gọi "barrier" xuất hiện trong nhiều lĩnh vực, nhưng **GC barrier** và **CPU memory fence** không đồng nghĩa.

| Khái niệm | Mục đích |
| --- | --- |
| **GC read/write barrier** | Giữ bất biến của thuật toán GC, ghi nhận thay đổi đồ thị hoặc điều chỉnh tham chiếu khi đọc/ghi. |
| **Memory fence / memory barrier của CPU** | Giới hạn thứ tự quan sát các thao tác bộ nhớ giữa CPU/core theo memory model. |
| **Mutex / synchronization primitive** | Phối hợp truy cập đồng thời và bảo vệ trạng thái dùng chung giữa các luồng. |

GC barrier có thể cần atomic operation hoặc memory ordering để publish metadata đúng thứ tự. Tuy nhiên, bản thân GC barrier là logic phối hợp với collector; nó không tự thay thế mutex hay bảo đảm dữ liệu ứng dụng không có data race.

Ví dụ, write barrier có thể ghi một card thành dirty sau khi tham chiếu mới đã được lưu. Runtime phải đảm bảo collector không nhìn thấy trạng thái dirty trước khi tham chiếu mới được công bố theo cách làm sai thuật toán. Cách đạt bảo đảm đó phụ thuộc memory model, compiler và kiến trúc; có thể cần ordering hoặc primitive atomic.

Ngược lại, một memory fence đơn thuần không tự ghi đối tượng vào remembered set, không đánh dấu đối tượng gray và không giải quyết forwarding pointer. Hai cơ chế có thể phối hợp nhưng giải quyết hai lớp vấn đề khác nhau.

## 16. Barrier không làm dữ liệu ứng dụng tự thread-safe

Read/write barrier phục vụ GC, không thay thế đồng bộ nghiệp vụ. Ví dụ, hai luồng cùng cập nhật một trường số dư vẫn có thể gây race condition dù mọi thao tác ghi reference đều đi qua GC write barrier.

Cần phân biệt:

- **GC correctness:** collector không thu hồi nhầm đối tượng sống, không bỏ sót tham chiếu cần thiết và không để mutator dùng địa chỉ cũ sai quy tắc.
- **Application correctness:** dữ liệu nghiệp vụ được đọc/ghi theo đúng thứ tự và quy tắc đồng bộ.
- **Memory safety:** thao tác không vượt phạm vi, không dùng đối tượng đã hết lifetime và không vi phạm quyền truy cập.

Một GC barrier có thể giúp duy trì GC correctness nhưng không tự bảo đảm hai mục tiêu còn lại.

## 17. Chi phí hiệu năng của read/write barriers

Barrier thường nằm trên đường đọc/ghi tham chiếu, vì vậy chi phí nhỏ lặp lại rất nhiều lần có thể ảnh hưởng hiệu năng.

Các nguồn chi phí:

- Kiểm tra trạng thái marking hoặc relocation.
- Đọc metadata của đối tượng.
- Ghi vào buffer hoặc card table.
- Atomic operation hoặc memory ordering.
- Slow path khi buffer đầy hoặc phát hiện đối tượng cần xử lý.
- Cache miss do truy cập metadata.
- Công việc collector phải xử lý sau barrier.

### 17.1. Fast path và slow path

Một thiết kế thường giữ đường phổ biến ngắn:

~~~text
function read_barrier(reference):
    if fast_condition_says_no_work(reference):
        return reference
    return slow_path_resolve(reference)
~~~

Write barrier cũng có thể dùng fast path để kiểm tra marking state hoặc card state, chỉ gọi slow path khi cần enqueue hoặc flush buffer.

### 17.2. Thread-local buffers

Thay vì mỗi lần ghi tham chiếu đều cập nhật một cấu trúc toàn cục có khóa, runtime có thể ghi entry vào buffer riêng của luồng. Khi buffer đầy hoặc đến safepoint, nội dung được chuyển cho collector.

Cách này giảm contention nhưng tăng yêu cầu quản lý buffer, flush và bảo đảm collector nhìn thấy dữ liệu trước khi kết thúc pha cần thiết.

### 17.3. Đánh đổi giữa chi phí mutator và collector

Barrier rẻ hơn trên đường ứng dụng có thể khiến collector phải quét thêm dữ liệu; barrier chính xác hơn có thể tốn công cập nhật ở mỗi thao tác ghi. Thiết kế thường cân bằng:

- Tần suất đọc/ghi tham chiếu.
- Kích thước heap và số đối tượng.
- Mức độ đồng thời của mutator và collector.
- Mục tiêu latency và throughput.
- Chi phí metadata và mức độ chính xác của remembered set.

Không có một loại barrier tối ưu cho mọi workload.

## 18. Ví dụ: cập nhật tham chiếu trong GC phân thế hệ

Giả sử heap có hai vùng:

- **Young generation:** chứa các đối tượng mới tạo.
- **Old generation:** chứa các đối tượng đã tồn tại qua một hoặc nhiều chu kỳ thu gom trẻ.

Một đối tượng old có thể giữ tham chiếu tới đối tượng young. Khi collector chỉ thu gom young generation, nó cần biết các tham chiếu đi từ old sang young.

~~~text
old_object.child = young_object

write_barrier:
    card = card_for_address(old_object.child_slot)
    mark_card_dirty(card)

minor_collection:
    scan_roots()
    scan_dirty_cards()
    mark_young_objects_reachable_from_those_slots()
    collect_unreachable_young_objects()
~~~

Nếu bỏ write barrier, một tham chiếu old-to-young có thể không được quét trong minor collection. Collector có thể kết luận nhầm rằng young object không còn sống và thu hồi nó.

Card marking chỉ là một cách triển khai. Một collector khác có thể ghi trực tiếp slot vào remembered set hoặc dùng vùng/region metadata.

## 19. Ví dụ: đọc tham chiếu khi object đang được di chuyển

Giả sử collector đang compact một vùng heap:

1. Đối tượng X ở vị trí cũ được sao chép sang vị trí mới.
2. Metadata ở vị trí cũ được cập nhật để trỏ tới bản mới.
3. Một luồng ứng dụng đọc trường chứa tham chiếu cũ tới X.
4. Read barrier nhận ra X đã được forward.
5. Barrier trả về địa chỉ mới; có thể cập nhật lại slot để lần đọc sau nhanh hơn.

~~~text
old_reference = object.field
resolved_reference = read_barrier(old_reference)

use(resolved_reference)
~~~

Không có read barrier hoặc cơ chế đồng bộ tương đương, ứng dụng có thể tiếp tục truy cập vùng cũ sau khi collector đã chuyển đối tượng hoặc tái sử dụng vùng đó.

## 20. Những lỗi thường gặp khi phối hợp barrier và mã ứng dụng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Đối tượng bị thu hồi dù ứng dụng còn giữ | Một đường ghi reference bỏ qua write barrier cần thiết | Kiểm tra native code, bulk copy, FFI và mã sinh động. |
| Minor GC thu hồi nhầm đối tượng trẻ | Thiếu old-to-young remembered set/card marking | Kiểm tra barrier ở các phép ghi từ vùng già. |
| Heap giữ đối tượng lâu hơn cần thiết | SATB giữ thêm đối tượng của snapshot, buffer/remembered set chưa xử lý hoặc root còn tồn tại | Kiểm tra pha marking và thời điểm buffer được quét. |
| Crash sau concurrent relocation | Tham chiếu cũ chưa được resolve hoặc native code giữ địa chỉ không được pin/handle | Kiểm tra read barrier, forwarding metadata và FFI contract. |
| Lỗi chỉ xuất hiện khi chạy đồng thời | Ordering hoặc đồng bộ barrier không đúng | Kiểm tra atomic operations, publication và memory model. |
| Latency tăng khi ghi nhiều reference | Barrier slow path, card dirtying hoặc buffer flush quá thường xuyên | Profile barrier và collector work. |
| Lỗi sau bulk copy | Vùng chứa reference được sao chép mà không có API/barrier phù hợp | Dùng thao tác copy reference-aware của runtime. |
| Collector không thấy object trên native stack | Native root chưa được đăng ký hoặc handle không còn hợp lệ | Kiểm tra root registration, handle lifetime và pinning. |

Khi điều tra, cần biết collector dùng thuật toán gì, barrier nào được yêu cầu và mọi đường truy cập tham chiếu có đi qua cơ chế đó không. Chỉ quan sát một phép gán trong mã nguồn chưa đủ nếu compiler, JIT hoặc native library có thể biến đổi cách truy cập.

## 21. Cách ứng dụng phối hợp đúng với GC

Ở cấp ứng dụng và tích hợp hệ thống, cần tuân thủ các nguyên tắc:

1. **Dùng API quản lý tham chiếu được runtime công bố.** Không tự ghi vào metadata hoặc vùng nhớ quản lý nội bộ của GC.
2. **Không bỏ qua barrier trên vùng chứa reference.** Với native code hoặc bulk operation, dùng API reference-aware hoặc đăng ký cơ chế phù hợp.
3. **Giữ roots hiển thị với collector.** Dùng handle hoặc root registration khi giữ đối tượng qua ranh giới native.
4. **Tuân thủ pinning contract.** Không giả định đối tượng sẽ đứng yên nếu runtime có thể di chuyển nó.
5. **Không lưu địa chỉ cũ vượt lifetime.** Nếu collector có thể relocate, dùng handle hoặc cơ chế cập nhật tham chiếu.
6. **Phối hợp tại safepoint/handshake.** Không ngăn luồng phản hồi vô thời hạn nếu runtime cần trạng thái của nó để tiến hành GC.
7. **Phân biệt GC barrier với đồng bộ ứng dụng.** Vẫn dùng mutex, atomic hoặc message passing cho dữ liệu chia sẻ.
8. **Không giả định mọi collector giống nhau.** Đọc hợp đồng của runtime/collector thực tế trước khi dùng native interface hoặc cơ chế tối ưu thấp tầng.

Ứng dụng thông thường thường không cần tự viết read/write barrier. Trách nhiệm chính của nó là dùng đúng API, không che giấu tham chiếu khỏi GC và không vi phạm hợp đồng về lifetime/relocation.

## 22. Những ngộ nhận thường gặp

**“Write barrier là khóa mọi phép ghi trong lúc GC chạy.”** Không. Nó thường ghi nhận thay đổi hoặc duy trì invariant; không nhất thiết khóa mutator.

**“Read barrier và write barrier làm cùng một việc.”** Không. Một cơ chế chạy khi tải tham chiếu; cơ chế kia chạy khi lưu/thay thế tham chiếu. Mục tiêu cụ thể tùy thuật toán.

**“Mọi GC đều cần cả read barrier và write barrier.”** Không. Nhu cầu phụ thuộc concurrent marking, generational collection, relocation và cách collector phối hợp với mutator.

**“Card marking đánh dấu ngay đối tượng đích là sống.”** Không nhất thiết. Nó thường đánh dấu vùng ghi bị thay đổi để collector quét sau.

**“SATB và incremental update giống nhau.”** Không. SATB thường ghi nhận tham chiếu cũ để bảo toàn snapshot ban đầu; incremental update thường ghi nhận tham chiếu mới để duy trì marking invariant.

**“Read barrier chỉ là kiểm tra con trỏ null.”** Không. Nó có thể resolve forwarding pointer, hỗ trợ marking hoặc thực hiện công việc khác theo thuật toán.

**“GC barrier là CPU memory fence.”** Không. GC barrier duy trì logic của collector; memory fence kiểm soát thứ tự quan sát thao tác bộ nhớ. Một triển khai có thể cần cả hai.

**“GC barrier làm ứng dụng không còn race condition.”** Không. Nó không thay thế đồng bộ dữ liệu nghiệp vụ giữa các luồng.

**“Native code có thể giữ raw pointer mãi nếu đã lấy được một lần.”** Không nếu collector có thể di chuyển hoặc thu hồi đối tượng. Cần handle, pinning hoặc cơ chế lifetime được runtime hỗ trợ.

## 23. Câu hỏi tự kiểm tra

**Tình huống 1.** Collector đã quét A thành black. Ứng dụng ghi từ A một tham chiếu tới B đang white. Với incremental-update barrier, cần làm gì?

Barrier cần ghi nhận B, thường bằng cách shade B thành gray hoặc đưa B vào hàng đợi để collector quét các tham chiếu của nó. Như vậy collector không bỏ sót B chỉ vì A đã được quét trước đó.

**Tình huống 2.** Với SATB, ứng dụng ghi đè tham chiếu cũ từ A tới B bằng tham chiếu mới tới C. Barrier thường ghi nhận giá trị nào?

Barrier thường ghi nhận **tham chiếu cũ B** trước khi bị ghi đè, để collector bảo toàn các đối tượng reachable trong snapshot tại thời điểm bắt đầu marking.

**Tình huống 3.** Một đối tượng old được cập nhật để trỏ tới đối tượng young. Vì sao generational GC cần write barrier?

Nếu minor collection chỉ quét roots và young generation, nó có thể không thấy tham chiếu bắt đầu từ old object. Barrier ghi nhận card/slot old-to-young để collector quét và giữ đối tượng trẻ còn được tham chiếu.

**Tình huống 4.** Collector di chuyển X nhưng một slot vẫn chứa địa chỉ cũ. Read barrier có thể giúp gì?

Read barrier kiểm tra forwarding metadata, resolve địa chỉ cũ thành địa chỉ mới và có thể self-heal slot để lần truy cập sau dùng địa chỉ mới.

**Tình huống 5.** Một thư viện native giữ raw pointer tới đối tượng do GC quản lý qua nhiều lần gọi. Rủi ro là gì?

GC có thể di chuyển hoặc thu hồi đối tượng trong khi native code vẫn giữ địa chỉ cũ. Cần dùng handle, pinning hoặc root registration theo hợp đồng của runtime.

**Tình huống 6.** Write barrier của GC đã chạy. Hai luồng vẫn cùng ghi trường số dư mà không có khóa. Có an toàn không?

Không thể kết luận là an toàn. GC barrier chỉ phối hợp với collector; dữ liệu nghiệp vụ vẫn cần cơ chế đồng bộ phù hợp để tránh race condition.

## Tổng kết

Read barrier và write barrier là cơ chế nối hoạt động của mutator với thuật toán GC. **Write barrier** ghi nhận thay đổi khi ứng dụng lưu tham chiếu, chẳng hạn tham chiếu cũ theo SATB, tham chiếu mới theo incremental update hoặc vùng bẩn theo card marking. **Read barrier** xử lý tham chiếu khi ứng dụng tải nó, thường để resolve forwarding pointer hoặc hỗ trợ marking/relocation đồng thời.

Barrier cần phối hợp với root scanning, safepoint/handshake, compiler và các giao diện native để collector nhìn thấy đầy đủ tham chiếu và không để ứng dụng dùng địa chỉ đã hết hiệu lực. GC barrier cũng khác CPU memory fence và cơ chế khóa dữ liệu: nó duy trì tính đúng đắn của collector, còn ứng dụng vẫn phải tuân thủ quy tắc đồng bộ và ownership của chính dữ liệu mình.
