# Read barrier, write barrier, card table và remembered set

Garbage collector không chỉ cần biết object nào còn reachable từ stack và static field. Nó còn phải theo dõi các reference được tạo hoặc thay đổi trong lúc ứng dụng đang chạy. Ví dụ, một object thuộc old generation có thể trỏ đến object mới ở young generation; một vùng heap đang được thu gom có thể nhận reference từ vùng khác; hoặc một collector concurrent có thể đang đánh dấu object trong khi ứng dụng ghi đè một field reference.

JVM sử dụng các **GC barrier** để duy trì thông tin mà collector cần khi chương trình đọc hoặc ghi reference. Write barrier thường chạy quanh thao tác ghi reference để ghi nhận thay đổi, đánh dấu card hoặc bảo toàn snapshot marking. Read barrier (load barrier) có thể chạy khi ứng dụng đọc reference để kiểm tra, sửa hoặc chuyển hướng reference trong collector concurrent có di chuyển object. **Card table** là cấu trúc đánh dấu các vùng heap có thể chứa reference cần xem xét; **remembered set** lưu thông tin về các reference đi vào một vùng hoặc region được thu gom.

Các cơ chế này là chi tiết triển khai của GC và phụ thuộc collector/JDK. Chúng không phải API đồng bộ Java và không thay thế `volatile`, `synchronized`, CAS hay các quy tắc happens-before của Java Memory Model.

## 1. Vì sao GC cần barrier?

### 1.1 Heap thay đổi trong lúc ứng dụng chạy

Giả sử một object cũ đang sống lâu và được giữ trong cache. Sau đó ứng dụng gán một object mới vào field của object cũ:

```java
final class Parent {
    Child child;
}

Parent cachedParent = longLivedParent;
cachedParent.child = new Child();
```

`cachedParent` có thể thuộc old generation, còn `Child` vừa được cấp phát trong young generation. Nếu GC thu gom young generation mà chỉ quét stack và young objects, nó có thể bỏ sót reference từ old object đến young object. Khi đó collector có nguy cơ thu hồi `Child` dù ứng dụng vẫn truy cập được nó qua `cachedParent.child`.

GC cần một cách hiệu quả để biết những vùng old heap nào có thể chứa reference đến vùng đang thu gom. Quét toàn bộ old generation ở mỗi young collection có thể quá tốn kém. Write barrier và remembered set giúp giới hạn công việc quét vào các vùng đã thay đổi hoặc có liên quan.

### 1.2 Concurrent marking cũng phải theo dõi thay đổi

Với concurrent collector, GC có thể đánh dấu object trong lúc Java thread tiếp tục chạy. Giữa hai lần collector quan sát một object, ứng dụng có thể ghi đè reference:

```java
parent.child = oldChild;
// Concurrent marking đang diễn ra.
parent.child = newChild;
```

Nếu collector chỉ nhìn giá trị sau cùng, nó có thể mất dấu một object cần được xem là reachable theo snapshot tại thời điểm bắt đầu marking. Một pre-write barrier có thể ghi nhận reference cũ trước khi bị ghi đè, tùy thuật toán marking.

### 1.3 Barrier là phần phối hợp giữa application code và collector

Compiler/JVM có thể chèn các thao tác phụ trợ vào đường đọc/ghi reference. Ở source Java, lập trình viên chỉ thấy phép gán hoặc đọc field bình thường; ở mức mã máy, thao tác đó có thể đi kèm kiểm tra, ghi card, enqueue reference hoặc gọi slow path.

```mermaid
flowchart TD
    A[Java code đọc/ghi reference] --> B{Collector cần theo dõi thao tác nào?}
    B --> C[Write barrier]
    B --> D[Read / load barrier]
    C --> E[Theo dõi reference cũ/mới hoặc dirty card]
    D --> F[Kiểm tra/remap/forward reference]
    E --> G[Remembered set hoặc marking metadata]
    F --> H[Reference hợp lệ để tiếp tục]
```

Không phải collector nào cũng dùng cả read barrier lẫn write barrier cho mọi thao tác. Một số collector chủ yếu dựa vào write barrier; collector di chuyển object concurrent có thể dùng load barrier ở đường đọc reference.

## 2. Write barrier là gì?

### 2.1 Barrier quanh thao tác ghi reference

Write barrier là công việc phụ trợ mà JVM thực hiện khi Java code ghi một reference vào field, array element hoặc vị trí heap được collector quản lý. Tùy thuật toán, barrier có thể:

- Ghi nhận giá trị reference cũ trước khi bị ghi đè.
- Đánh dấu card chứa object nguồn vừa thay đổi.
- Ghi nhận reference mới hoặc đưa thông tin vào hàng đợi xử lý.
- Cập nhật metadata cần thiết để concurrent marking/relocation duy trì tính đúng đắn.

Một write barrier có thể gồm pre-write barrier, post-write barrier hoặc cả hai. Tên gọi mô tả thời điểm tương đối với phép store; mục tiêu cụ thể phụ thuộc collector.

### 2.2 Pre-write barrier

Pre-write barrier chạy trước khi reference cũ bị ghi đè. Một ví dụ quan trọng là SATB (Snapshot-At-The-Beginning) pre-barrier trong G1 concurrent marking. Khi ứng dụng thay đổi một field reference, barrier có thể ghi lại old value vào buffer nếu marking đang hoạt động.

```text
old = object.field
SATB_pre_barrier(old)   // Ghi nhận old reference nếu cần
object.field = newValue
```

Mục đích là bảo toàn góc nhìn snapshot của heap tại thời điểm bắt đầu marking. Nếu `old` còn thuộc snapshot live graph, collector vẫn có thể xử lý nó dù ứng dụng đã thay field bằng `newValue`.

Pre-barrier không có nghĩa mọi collector đều log old reference. Incremental-update marking và các collector khác có thể dùng chiến lược khác để bảo đảm không bỏ sót object sống.

### 2.3 Post-write barrier

Post-write barrier chạy sau phép ghi reference. Một công việc phổ biến là đánh dấu card chứa object nguồn để collector biết vùng heap đó đã có thay đổi:

```text
object.field = newValue
post_write_barrier(addressOf(object.field))
```

Nếu object nguồn ở old generation và reference mới trỏ đến young object, card mark cho phép collector biết vùng old heap đó có thể chứa old-to-young reference. Khi young GC diễn ra, collector có thể quét các card liên quan thay vì quét toàn bộ old generation.

Trong G1, card marking cũng góp phần xây dựng remembered set cho các region. Đây là lý do post-write barrier và card table thường được nhắc cùng nhau.

### 2.4 Pseudocode minh họa một phép ghi có hai barrier

```text
storeReference(source, slot, newValue):
    oldValue = load(slot)

    if SATB_marking_is_active:
        if oldValue != null:
            enqueue_old_reference(oldValue)  // pre-write barrier

    store(slot, newValue)

    if source_region_may_reference_other_relevant_region:
        mark_card(addressOf(slot))            // post-write barrier
```

Đây là pseudocode để giải thích ý tưởng, không phải mã nguồn thực tế của G1 hoặc một collector cụ thể. JVM có thể gộp, bỏ qua hoặc tối ưu barrier khi chứng minh không cần thiết. Một số đường store dùng fast path ngắn và chỉ gọi slow path khi metadata cần xử lý.

## 3. SATB và incremental update

### 3.1 Snapshot-At-The-Beginning (SATB)

SATB định nghĩa một snapshot logic của object graph tại thời điểm bắt đầu concurrent marking. Mục tiêu là bảo đảm object reachable trong snapshot không bị bỏ sót chỉ vì ứng dụng thay đổi reference trong lúc marking.

Một pre-write barrier có thể ghi lại reference cũ trước khi store ghi đè nó. Collector sau đó xử lý các reference đã log để tiếp tục marking theo snapshot semantics.

Ví dụ:

```text
Trước khi marking:   root -> A -> B
Ứng dụng thay đổi:   A.child = C
Heap hiện tại:       root -> A -> C
Snapshot cần giữ:    root -> A -> B
```

Nếu không ghi nhận reference cũ `B`, collector có thể không thấy `B` dù nó thuộc snapshot ban đầu. SATB pre-barrier giúp bảo toàn đường reachability đó trong quá trình marking.

SATB có thể giữ lại một số object đã trở nên không còn reachable trong heap hiện tại cho đến khi chu kỳ marking kết thúc. Đây là hệ quả của snapshot semantics, không nhất thiết là memory leak.

### 3.2 Incremental update

Incremental-update marking theo dõi các reference mới được tạo trong khi marking diễn ra, hoặc đánh dấu lại object nguồn/đích theo quy tắc của collector. Mục tiêu là bảo đảm collector không bỏ sót một object mới trở nên reachable do thay đổi reference.

Ví dụ khái quát:

```text
Collector đã quét A.
Ứng dụng ghi A.child = B trong lúc marking.
Barrier ghi nhận thay đổi hoặc đánh dấu A/B để collector quét bổ sung.
```

SATB và incremental update khác nhau ở cách bảo toàn tính đúng đắn của marking:

| Khía cạnh | SATB | Incremental update |
|---|---|---|
| Góc nhìn | Snapshot object graph tại thời điểm bắt đầu. | Theo dõi thay đổi để cập nhật tập object cần đánh dấu. |
| Barrier điển hình | Pre-write barrier ghi nhận old reference. | Barrier ghi nhận new reference hoặc object nguồn cần scan lại. |
| Hệ quả có thể thấy | Object đã bị xóa khỏi graph hiện tại vẫn có thể được giữ đến hết chu kỳ. | Object mới được liên kết trong lúc marking được đưa vào quá trình scan. |
| Collector | G1 sử dụng SATB cho concurrent marking. | Là chiến lược được dùng trong một số thuật toán/collector; chi tiết phụ thuộc implementation. |

Không nên coi SATB là write barrier duy nhất hoặc mặc định của mọi JVM. Cần đọc tài liệu collector cụ thể.

## 4. Card table là gì?

### 4.1 Chia heap thành các card logic

Card table là cấu trúc metadata ánh xạ các địa chỉ heap sang những vùng nhỏ gọi là **card**. Khi một phép ghi reference làm thay đổi vùng heap, write barrier đánh dấu card tương ứng là dirty (bẩn).

```mermaid
flowchart TD
    H[Heap address space] --> C[Chia thành các card logic]
    C --> C1[Card 0]
    C --> C2[Card 1]
    C --> C3[Card 2]
    C --> C4[Card ...]
    C2 --> D[Card table entry được đánh dấu dirty]
    D --> R[GC/refinement xử lý card]
```

Card table không lưu trực tiếp toàn bộ object reference. Nó đánh dấu vùng heap có thể chứa reference cần được kiểm tra. Collector quét vùng card đó để tìm reference thực tế.

### 4.2 Vì sao đánh dấu theo card?

Nếu mỗi lần ghi reference phải cập nhật một cấu trúc chính xác theo từng object/field, chi phí metadata có thể lớn. Card table dùng độ phân giải thô hơn:

- Một entry đại diện cho một vùng địa chỉ heap.
- Write barrier tính card index từ địa chỉ slot vừa ghi.
- Entry được đánh dấu dirty hoặc cập nhật trạng thái tương ứng.
- GC/refinement quét card để xác định reference thực tế.

Trong một số HotSpot collector, card table được triển khai như mảng byte/metadata với một entry cho mỗi card; kích thước card và cách mã hóa trạng thái là chi tiết implementation, không phải hợp đồng Java. Không nên hard-code giả định card luôn có một kích thước cố định cho mọi JVM.

### 4.3 Dirty card có thể chứa false positive

Một card dirty chỉ cho biết vùng đó cần xem xét. Nó không chứng minh chắc chắn có reference đến generation/region đang được thu gom. Card có thể bị đánh dấu do một store nhưng sau đó reference bị xóa, hoặc reference mới không thuộc vùng GC quan tâm.

Collector quét card và kiểm tra các field reference thực tế. Vì card là đơn vị thô, có thể có công việc thừa nhưng đổi lại chi phí ghi metadata thấp hơn theo từng field.

### 4.4 Dirty card queue và refinement

Trong collector như G1, card vừa bị đánh dấu có thể được đưa vào cơ chế queue để xử lý sau. Concurrent refinement threads có thể quét dirty card và cập nhật remembered set của region đích. Một số card được xử lý trong lúc ứng dụng chạy; các card còn pending có thể được xử lý trong pha GC cần thiết.

```mermaid
flowchart LR
    A[Java reference store] --> B[Post-write barrier]
    B --> C[Mark card dirty]
    C --> D[Dirty card queue]
    D --> E[Concurrent refinement]
    E --> F[Scan references in card]
    F --> G[Update target region remembered set]
```

Việc xử lý bất đồng bộ giúp phân tán chi phí barrier/refinement, nhưng nếu ứng dụng ghi reference quá nhanh hoặc refinement không theo kịp, queue/card backlog có thể tăng và collector phải làm thêm việc ở các pha GC.

## 5. Remembered set là gì?

### 5.1 Lưu thông tin về incoming references

Remembered set (RSet) ghi nhận những vùng bên ngoài một vùng heap/region có thể chứa reference trỏ vào vùng đó. Khi collector chỉ thu gom một phần heap, nó cần tìm các incoming reference từ vùng không được thu gom để xác định object bên trong collection set còn reachable hay không.

Trong generational GC, ví dụ quan trọng là reference từ old generation sang young generation. Trong region-based collector như G1, RSet của một region ghi nhận các nguồn bên ngoài region có thể trỏ vào nó, không chỉ giới hạn ở old-to-young.

### 5.2 Old-to-young reference

Giả sử old object `Parent` trỏ đến young object `Child`:

```text
Old generation                  Young generation
┌───────────────────┐           ┌──────────────────┐
│ Parent            │ ────────> │ Child            │
│ field: child      │           │                  │
└───────────────────┘           └──────────────────┘
```

Khi young GC xảy ra, collector cần tính `Child` là live nếu `Parent` còn reachable. Vì không muốn quét toàn bộ old generation ở mỗi young GC, collector dùng remembered set/card table để tìm các vùng old có thể chứa reference đến young objects.

### 5.3 RSet của G1 theo region

G1 chia heap thành nhiều region. Một collection có thể chỉ chọn một tập region, gọi là collection set. Với mỗi region cần thu gom, G1 phải biết reference nào từ các region bên ngoài có thể trỏ vào region đó.

RSet của region đích lưu thông tin về các card/nguồn bên ngoài có thể chứa incoming references. Trong quá trình collection, G1 dùng thông tin đó như một phần của root scanning để tìm các reference đi vào collection set.

```mermaid
flowchart TD
    subgraph R1[Region A - ngoài collection set]
        A[Object A]
    end
    subgraph R2[Region B - collection set]
        B[Object B]
    end
    subgraph R3[Region C - ngoài collection set]
        C[Object C]
    end
    A --> B
    C --> B
    RSET[RSet của Region B] -. ghi nhận card nguồn ở A và C .-> R2
```

Sơ đồ minh họa hai nguồn bên ngoài có reference vào Region B. RSet giúp collector tìm các vùng nguồn liên quan mà không quét mọi region trong heap.

### 5.4 RSet không nhất thiết lưu từng reference chính xác

RSet thường dựa trên card hoặc cấu trúc metadata có độ phân giải phù hợp. Nó có thể ghi nhận card nguồn có khả năng chứa reference vào region đích; trong lúc collection, collector quét card để xác định reference thực tế.

Do đó:

- Card table là cấu trúc đánh dấu vùng heap đã thay đổi.
- Remembered set là thông tin phục vụ tìm incoming references vào vùng/region được quan tâm.
- Dirty card queue/refinement là cơ chế xử lý card đã thay đổi và cập nhật remembered set.

Ba khái niệm liên quan nhưng không đồng nghĩa.

## 6. Card table và remembered set phối hợp trong G1

### 6.1 Một phép ghi reference

Khi Java code ghi reference vào field:

1. Store ghi giá trị reference mới.
2. Post-write barrier xác định card chứa field vừa thay đổi.
3. Card được đánh dấu dirty nếu cần.
4. Card có thể được đưa vào queue để refinement xử lý.
5. Refinement scan card và xác định các reference đi vào region khác.
6. RSet của region đích được cập nhật để phục vụ collection tương lai.

Một số bước có thể được trì hoãn, gộp hoặc xử lý ở pha khác tùy trạng thái GC. Đây là mô hình khái quát của G1, không phải thứ tự lệnh máy bắt buộc cho mọi store.

### 6.2 Vì sao remembered set có thể lớn?

RSet cần lưu thông tin về incoming references giữa các region. Workload tạo nhiều reference cross-region có thể làm RSet tăng và cần thêm metadata/CPU để cập nhật, quét và refinement.

Ví dụ:

- Một object graph lớn phân tán qua nhiều region.
- Nhiều object cũ liên tục cập nhật reference đến object ở region khác.
- Cache hoặc registry có cấu trúc reference chéo phức tạp.
- Ứng dụng có nhiều object array chứa reference đến các vùng khác nhau.

RSet lớn không tự động chứng minh memory leak. Nó phản ánh chi phí theo dõi quan hệ reference giữa các vùng; cần xem GC log và workload trước khi kết luận.

### 6.3 Chi phí barrier và refinement

Write barrier thêm công việc trên đường ghi reference. Nếu store diễn ra rất thường xuyên, chi phí barrier và card marking có thể ảnh hưởng throughput. Refinement threads cũng tiêu thụ CPU để quét card và cập nhật RSet.

Collector phải cân bằng chi phí ghi thêm metadata với chi phí quét heap ở mỗi collection. Barrier thường là fast path ngắn; phần công việc nặng có thể được trì hoãn sang queue/refinement hoặc GC pause.

## 7. Read barrier (load barrier) là gì?

### 7.1 Barrier trên đường đọc reference

Read barrier hoặc **load barrier** là thao tác phụ trợ được thực hiện khi Java code tải một object reference từ field, array hoặc vị trí heap. Tùy collector, barrier có thể:

- Kiểm tra metadata gắn với reference hoặc object.
- Phát hiện object đã được di chuyển và cần theo forwarding pointer.
- Remap reference về địa chỉ hiện tại.
- Hỗ trợ collector duy trì tính nhất quán trong lúc evacuation/relocation concurrent.
- Thực hiện một slow path hiếm khi fast path phát hiện trạng thái đặc biệt.

Không phải collector nào cũng chèn load barrier vào mọi lần đọc reference. Đây là một chiến lược quan trọng ở một số concurrent moving collector như ZGC hoặc Shenandoah; chi tiết thay đổi theo phiên bản và chế độ collector.

### 7.2 Vì sao collector cần load barrier?

Một concurrent moving collector có thể di chuyển object trong lúc ứng dụng vẫn chạy. Một thread có thể giữ reference đến object cũ hoặc đọc reference từ field chưa được remap. Load barrier giúp runtime xử lý tình huống đó khi reference được sử dụng.

```text
Java code: value = holder.field

Load barrier:
    kiểm tra reference/metadata
    nếu object đã forward hoặc cần remap:
        lấy địa chỉ/identity hiện tại
    trả reference hợp lệ cho Java code
```

Pseudocode chỉ thể hiện ý tưởng. Cách mã hóa forwarding state, pointer metadata và slow path phụ thuộc collector.

### 7.3 ZGC và colored pointers/load barriers

ZGC sử dụng pointer metadata (thường được mô tả qua colored pointers) và load barriers để hỗ trợ các pha marking, relocation và remapping concurrent. Khi Java code tải reference, barrier có thể kiểm tra trạng thái pointer; nếu cần, runtime xử lý remap hoặc forwarding để cung cấp reference hợp lệ.

Chi tiết bit layout, pointer coloring, barrier fast path và các pha relocation thay đổi giữa các thế hệ ZGC/JDK. Không nên ghi cứng một sơ đồ bit hoặc giả định mọi bản ZGC có cùng chế độ pointer.

### 7.4 Shenandoah và forwarding pointers

Shenandoah cũng dùng load barriers và forwarding metadata để hỗ trợ concurrent evacuation/relocation. Khi object được di chuyển, forwarding information cho phép các thread tìm object mới và tiếp tục sử dụng reference đúng.

Tên gọi và chi tiết barrier path phụ thuộc phiên bản Shenandoah. Ý tưởng chung là read barrier giúp xử lý reference trong lúc object có thể đang được di chuyển concurrent.

### 7.5 Read barrier có chi phí gì?

Load barrier nằm trên đường đọc reference, có thể được thực hiện rất thường xuyên. Collector cần giữ fast path rẻ, thường bằng kiểm tra nhanh metadata và chỉ đi vào slow path khi trạng thái yêu cầu xử lý thêm.

Các chi phí có thể gồm:

- Thêm lệnh kiểm tra khi tải reference.
- Branch hoặc conditional operation trên hot path.
- Slow-path call khi cần remap/forward.
- Register pressure và code size tăng.
- Tương tác với cache và metadata pointer.

Đổi lại, collector có thể di chuyển object concurrent và giảm thời gian pause toàn ứng dụng. Đây là trade-off giữa chi phí nhỏ trên thao tác đọc và khả năng thực hiện GC concurrent.

## 8. Phân biệt read barrier, write barrier và Java volatile

| Cơ chế | Được kích hoạt bởi | Mục tiêu | Có phải API đồng bộ Java không? |
|---|---|---|---|
| Read/load barrier | Đọc reference từ heap | Kiểm tra/remap/forward reference cho collector. | Không. |
| Write barrier | Ghi reference vào heap | Ghi nhận old/new reference, card marking hoặc hỗ trợ marking. | Không. |
| `volatile` read/write | Truy cập field volatile theo code Java | Cung cấp visibility và ordering theo JMM. | Có. |
| CAS/atomic RMW | Cập nhật nguyên tử theo API | Bảo đảm atomicity và memory effects theo API. | Có, qua API concurrency. |

Một field có thể vừa là field reference được GC theo dõi vừa được ứng dụng khai báo `volatile`. Khi đó, JVM phải bảo toàn cả semantics của JMM lẫn yêu cầu của GC barrier. Hai cơ chế phục vụ hai hợp đồng khác nhau.

Không được dựa vào GC write barrier để công bố dữ liệu cho thread khác. Cũng không được cho rằng khai báo `volatile` sẽ loại bỏ card marking hoặc SATB barrier mà collector cần.

## 9. Barrier được JVM tối ưu như thế nào?

### 9.1 Barrier fast path và slow path

Một barrier thường được thiết kế với fast path ngắn cho trường hợp phổ biến và slow path cho trạng thái đặc biệt. Ví dụ card marking có thể chỉ cần tính card index và cập nhật một byte/entry; khi queue đầy hoặc cần xử lý thêm, runtime có thể dùng đường slow path.

JIT có thể inline một phần barrier stub, loại bỏ barrier không cần thiết khi chứng minh an toàn hoặc gộp các thao tác metadata. Cách triển khai phụ thuộc collector, tier compiler, kiến trúc CPU và JDK.

### 9.2 Array store và field store

Barrier cần áp dụng cho các phép ghi reference mà collector phải theo dõi. Với array chứa reference, một lần ghi phần tử cũng có thể làm thay đổi cross-generation hoặc cross-region edge. Store primitive như `int` không tạo object reference edge và thường không cần cùng loại reference barrier.

Một số phép store có thể được kiểm tra theo kiểu, null hoặc array-store semantics trước khi barrier chạy. Không nên suy luận thứ tự mã máy từ pseudocode đơn giản; JVM phải bảo toàn exception và GC correctness.

### 9.3 Null reference

Ghi `null` cũng có thể làm mất một edge trong object graph. Với SATB, giá trị cũ có thể cần được log trước khi bị thay bằng `null`; với card marking, vùng nguồn có thể được đánh dấu để remembered set được cập nhật/loại bỏ thông tin cũ khi refinement scan.

Không phải mọi store null đều cần cùng công việc như store reference mới. Collector có thể tối ưu dựa trên giá trị và trạng thái GC.

## 10. Các tình huống thường gặp

| Hiện tượng | Cơ chế liên quan | Hướng điều tra |
|---|---|---|
| Young GC phải quét nhiều old data | Old-to-young references hoặc remembered set rộng. | Kiểm tra card/refinement và cấu trúc object graph. |
| G1 refinement CPU cao | Nhiều dirty cards hoặc card queue backlog. | Đối chiếu GC log, workload reference writes và thread CPU. |
| RSet metadata/processing tốn kém | Nhiều cross-region references. | Kiểm tra region topology, live graph và collector log. |
| Concurrent marking giữ object lâu hơn mong đợi | SATB ghi nhận old references theo snapshot. | Xem thời điểm marking và chu kỳ GC; không kết luận leak từ một chu kỳ. |
| ZGC/Shenandoah có load-barrier activity | Reference cần remap/forward trong concurrent relocation. | Xem JFR/GC log theo JDK và collector đang chạy. |
| Throughput giảm khi cập nhật nhiều field reference | Write barrier/card marking traffic tăng. | Profile hot stores và đánh giá cấu trúc dữ liệu. |
| Pause tăng do GC root scan | Stack roots hoặc metadata/scan workload lớn. | Đối chiếu safepoint/GC log và thread state. |

## 11. Quan sát bằng GC log và JFR

### 11.1 Bật GC logging

Trên JDK 9 trở lên, có thể bật Unified Logging:

```bash
java \
  -Xlog:gc*,gc+remset=debug,gc+refine=debug:file=gc.log:time,uptime,level,tags \
  -jar app.jar
```

Tag chi tiết có thể khác theo collector và build. Dùng `java -Xlog:help` trên đúng runtime để kiểm tra tag được hỗ trợ. Không giả định mọi bản JDK đều phát ra cùng field hoặc cùng mức chi tiết.

Với G1, các log liên quan đến remembered set/refinement có thể giúp xem số lượng card được xử lý, refinement activity và chi phí liên quan. Tên tag cụ thể và format thay đổi theo phiên bản.

### 11.2 Những gì nên tìm

- Tần suất young/mixed/full collection.
- Thời gian pause và phần thời gian ở các pha liên quan remembered set.
- Số lượng region/card hoặc metadata liên quan RSet nếu log cung cấp.
- Refinement activity và dấu hiệu backlog.
- Humongous regions và old region occupancy nếu workload có object lớn.
- Với concurrent collector, các pha marking/relocation/remap và load-barrier-related events nếu runtime ghi nhận.

### 11.3 JFR

Java Flight Recorder có thể giúp liên hệ GC event với CPU sample, allocation, thread state và pause. Bắt đầu recording:

```bash
jcmd <pid> JFR.start name=gc-analysis settings=profile duration=60s filename=gc-analysis.jfr
```

Xem event metadata để biết recording/JDK hiện tại có event nào:

```bash
jfr summary gc-analysis.jfr
jfr metadata gc-analysis.jfr
```

Không phải mọi collector đều phát event chi tiết riêng cho từng read/write barrier. Nếu không có event trực tiếp, dùng GC log, CPU profile và workload analysis để suy ra chi phí barrier/refinement.

### 11.4 Heap dump không trực tiếp hiển thị card table

Heap dump hữu ích để hiểu object graph, dominator và reference chain. Nó thường không phải công cụ trực tiếp để xem card table hoặc remembered set nội bộ của collector. Dùng GC log, diagnostic command, JFR và công cụ chuyên sâu phù hợp với JVM để phân tích metadata GC.

## 12. Phân tích một ví dụ old-to-young reference

Giả sử một service có cache sống lâu:

```java
final class CacheEntry {
    Object payload;
}

final class Cache {
    private final CacheEntry[] entries = new CacheEntry[10_000];

    void replace(int index, Object payload) {
        entries[index].payload = payload;
    }
}
```

Cache và `CacheEntry` có thể sống lâu; payload mới được tạo trong young generation. Mỗi lần `replace()` ghi một reference mới vào old object, collector có thể cần write barrier để ghi nhận vùng nguồn.

Khi young GC chạy:

1. GC quét các roots trực tiếp từ thread/static/runtime.
2. GC lấy thông tin remembered set/card liên quan đến vùng young được thu gom.
3. Các card nguồn được quét để tìm old-to-young references còn tồn tại.
4. Payload còn được tham chiếu được giữ lại; payload không còn reachable có thể được thu hồi.

Nếu ứng dụng cập nhật hàng triệu entry mỗi giây, card marking/refinement có thể tạo thêm CPU traffic. Nhưng giải pháp không phải xóa barrier: barrier là một phần đảm bảo correctness. Hãy đo cấu trúc dữ liệu, tần suất cập nhật và chi phí GC trước khi thay đổi thiết kế.

## 13. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Write barrier chỉ phục vụ GC generational. | Nó còn có thể hỗ trợ concurrent marking, relocation và các invariant khác của collector. |
| Read barrier là Java `volatile` read. | Read barrier là thao tác nội bộ của GC khi tải reference; volatile là memory access mode theo JMM. |
| Card table lưu toàn bộ reference. | Card table đánh dấu vùng heap cần quét; reference thực tế được tìm khi scan card. |
| Remembered set và card table là một cấu trúc. | Card table ghi nhận vùng bẩn; remembered set ghi nhận nguồn có thể trỏ vào region đích. |
| Dirty card chắc chắn chứa old-to-young pointer. | Dirty card chỉ là dấu hiệu cần kiểm tra; có thể là false positive. |
| SATB pre-barrier ghi reference mới. | SATB pre-barrier thường ghi nhận old reference trước khi bị ghi đè. |
| G1 RSet chỉ lưu old-to-young edges. | G1 RSet theo region có thể ghi nhận incoming references từ các region khác, không chỉ old-to-young. |
| GC barrier tạo happens-before cho ứng dụng. | Barrier phục vụ invariant GC; ứng dụng vẫn phải dùng synchronization theo JMM. |
| Mọi collector dùng cả read và write barrier giống nhau. | Barrier strategy phụ thuộc collector, thuật toán và JDK. |
| RSet lớn đồng nghĩa memory leak. | Nó có thể phản ánh nhiều cross-region edges hoặc workload reference mutation; cần thêm bằng chứng. |

## 14. Quy trình điều tra chi phí barrier và remembered set

1. Xác định collector và JDK thực tế đang chạy.
2. Thu thập GC log với tag phù hợp cho collector; không áp dụng tag của G1 cho collector khác nếu không được hỗ trợ.
3. Xác định vấn đề nằm ở pause, concurrent CPU, refinement backlog, RSet processing hay load-barrier hot path.
4. Dùng JFR/CPU profile để tìm thread và method có chi phí liên quan.
5. Với old-to-young pressure, kiểm tra cache/registry sống lâu thường xuyên nhận object mới.
6. Với cross-region pressure, xem object graph và cách reference phân bố giữa region.
7. Với concurrent moving collector, kiểm tra các pha relocation/remap và mức hoạt động load barrier theo tài liệu JDK.
8. Dùng heap dump để hiểu object graph/retention, nhưng không coi nó là bản dump trực tiếp của card table/RSet.
9. Thay đổi workload/data layout khi có bằng chứng; không tắt barrier cần thiết hoặc thay đổi memory mode để cố né GC barrier.
10. Đo lại throughput, pause, GC CPU, refinement và tail latency bằng workload đại diện.

## 15. Những điểm cần ghi nhớ

- GC barrier là thao tác phụ trợ do JVM/compiler thực hiện quanh một số lần đọc/ghi reference để bảo toàn invariant của collector.
- Write barrier có thể gồm pre-write và post-write work; pre-barrier có thể ghi nhận old reference, post-barrier có thể đánh dấu card.
- SATB giữ snapshot logic bằng cách ghi nhận reference cũ trước khi bị ghi đè; incremental update theo dõi reference mới hoặc object cần scan lại.
- Card table chia heap thành các card logic và đánh dấu vùng có thay đổi; dirty card không đồng nghĩa chắc chắn có reference cần giữ.
- Dirty card queue/refinement xử lý card đã thay đổi và có thể cập nhật remembered set.
- Remembered set ghi nhận các nguồn bên ngoài có thể trỏ vào vùng/region đang được thu gom; nó giúp tránh quét toàn bộ heap.
- Generational GC dùng remembered information để tìm old-to-young references; G1 dùng RSet theo region để tìm incoming references từ ngoài collection set.
- Read/load barrier chạy khi đọc reference và có thể kiểm tra/remap/forward reference trong concurrent moving collector như ZGC hoặc Shenandoah.
- Card table, remembered set và barrier là các khái niệm liên quan nhưng không đồng nghĩa; chi tiết triển khai phụ thuộc collector/JDK.
- GC barriers không phải Java synchronization actions, không tạo happens-before và không thay thế volatile/lock/CAS.
- Dùng GC log và JFR/CPU profile để quan sát refinement/collector activity; heap dump phù hợp để hiểu object graph và retention.

Khi phân tích một GC pause hoặc chi phí GC cao, hãy xác định collector đang cần theo dõi thay đổi reference nào. Write barrier có thể ghi nhận reference cũ hoặc đánh dấu card; refinement biến card thành thông tin remembered set; read barrier có thể giúp collector concurrent xử lý reference đã di chuyển. Phân biệt đúng ba lớp này giúp giải thích vì sao GC không phải lúc nào cũng quét toàn bộ heap và vì sao các collector khác nhau có chi phí đọc/ghi reference khác nhau.
