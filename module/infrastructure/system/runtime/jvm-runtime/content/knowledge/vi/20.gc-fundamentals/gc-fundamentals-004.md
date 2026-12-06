# Đánh dấu, quét, sao chép và dồn bộ nhớ

Garbage Collector (GC) thu hồi vùng nhớ của những object không còn reachable từ các điểm gốc của chương trình. Để làm được việc đó, collector cần xác định object nào còn sống, sau đó thu hồi hoặc tái sử dụng vùng nhớ của object không còn được sử dụng. Các thuật toán nền tảng thường được mô tả bằng bốn thao tác: **đánh dấu (mark)**, **quét (sweep)**, **sao chép (copy/evacuate)** và **dồn bộ nhớ (compact)**.

Đây là những kỹ thuật có thể kết hợp trong một collector:

- **Mark-sweep:** đánh dấu object còn sống, sau đó quét và thu hồi vùng của object không còn sống. Object sống thường giữ nguyên vị trí.
- **Copying:** xác định object sống rồi sao chép chúng sang vùng đích, đồng thời cập nhật các tham chiếu. Vùng nguồn có thể được tái sử dụng sau khi hoàn tất.
- **Mark-compact:** đánh dấu object sống, tính vị trí mới, di chuyển object sống để gom chúng thành vùng liên tục và cập nhật tham chiếu.

Không có một thuật toán duy nhất được mọi JVM dùng cho toàn bộ heap. Collector hiện đại có thể chia heap thành generation hoặc region, kết hợp marking, evacuation, relocation và compaction ở các pha khác nhau. Hiểu các thuật toán cơ bản giúp đọc GC log, giải thích fragmentation, dự đoán chi phí theo lượng dữ liệu còn sống và hiểu vì sao một collector chọn cách di chuyển object.

## 1. GC bắt đầu từ reachability

GC không đơn giản đếm số biến trỏ đến một object. Với tracing collector, JVM lần theo đồ thị tham chiếu bắt đầu từ các **GC roots** để xác định object còn reachable.

Các GC roots thường gồm:

- Tham chiếu trong stack frame của các thread đang hoạt động, khi giá trị còn live.
- Static reference của class đang được giữ sống.
- JNI global reference.
- Một số tham chiếu nội bộ JVM, thread và runtime structure.

Object có thể được truy cập qua field của object khác, phần tử array, collection hoặc chuỗi object dài. Nếu tồn tại đường đi strong-reference hợp lệ từ GC root đến object, object đó được xem là reachable theo phép tracing thông thường.

~~~mermaid
flowchart TD
    R1["GC root: local reference"] --> A["Object A"]
    R2["GC root: static field"] --> B["Object B"]
    A --> C["Object C"]
    C --> D["Object D"]
    B --> E["Object E"]
    X["Object X"] --> Y["Object Y"]
    Y --> X
~~~

Trong sơ đồ, A, C, D, B và E reachable từ roots. X và Y tham chiếu lẫn nhau nhưng không có đường đi từ root, nên chu trình đó vẫn có thể được thu gom. Đây là khác biệt quan trọng giữa tracing GC và cách quản lý chỉ dựa trên reference counting.

### 1.1. Object sống và object không còn reachable

~~~java
class Node {
    Node next;
}

Node first = new Node();
Node second = new Node();
first.next = second;
second.next = first;

first = null;
second = null;
~~~

Hai Node tham chiếu lẫn nhau, nhưng sau khi các root reference bị bỏ, nếu không còn đường nào khác đến chu trình thì cả hai không còn reachable. Collector có thể thu hồi chúng dù mỗi object vẫn có incoming reference từ object kia.

Ngược lại:

~~~java
static Node cached;

void create() {
    Node node = new Node();
    cached = node;
}
~~~

Khi phương thức kết thúc, local variable không còn hoạt động, nhưng static field vẫn giữ object reachable. Object không thể được thu hồi chỉ vì biến cục bộ đã ra khỏi scope.

### 1.2. Reference đặc biệt

Java có strong, soft, weak và phantom references với semantics khác nhau. Không nên xem mọi cạnh trong object graph đều có sức giữ object như strong reference. Collector và API reference processing xử lý soft/weak/phantom reference theo các quy tắc riêng.

Khi phân tích heap dump, hãy xác định công cụ đang tính đường đi qua loại reference nào. Một đường weak reference hiển thị trong graph không đồng nghĩa referent được giữ sống như một strong reference.

## 2. Pha đánh dấu (mark)

Trong thuật toán tracing, **marking** xác định những object reachable. Cách khái niệm đơn giản:

1. Bắt đầu từ tập GC roots.
2. Đánh dấu từng object được tìm thấy.
3. Duyệt các reference field và array element của object đó.
4. Tiếp tục cho đến khi không còn object mới để duyệt.
5. Những object được đánh dấu là live đối với snapshot/pha marking; object không được đánh dấu có thể là ứng viên thu hồi.

~~~mermaid
flowchart TD
    A["Tập GC roots"] --> B["Đưa root object vào worklist"]
    B --> C["Lấy một object chưa duyệt"]
    C --> D["Đánh dấu object"]
    D --> E["Duyệt các reference của object"]
    E --> F{"Có object mới reachable?"}
    F -- "Có" --> B
    F -- "Không" --> G["Kết thúc khi worklist rỗng"]
    G --> H["Tập object đã mark là live"]
~~~

Marking có thể được triển khai bằng mark bit trong object header hoặc bitmap/metadata riêng. Cấu trúc chính xác phụ thuộc collector và JVM.

### 2.1. Ví dụ mark một object graph

Giả sử có đồ thị:

~~~mermaid
flowchart TD
    R["Root"] --> A["A"]
    A --> B["B"]
    A --> C["C"]
    C --> D["D"]
    X["X"] --> Y["Y"]
    Y --> X
~~~

Quá trình tracing bắt đầu từ Root:

1. Đánh dấu A.
2. Từ A, phát hiện và đánh dấu B, C.
3. Từ C, phát hiện và đánh dấu D.
4. Không còn reference mới cần duyệt.

Bốn object A, B, C, D được đánh dấu. X và Y không được đánh dấu vì không reachable từ Root. Nếu không có root khác giữ chúng, chúng là ứng viên thu hồi.

### 2.2. Tri-color marking

Một mô hình thường dùng để giải thích marking là **tri-color abstraction**:

- **White:** object chưa được đánh dấu hoặc chưa được xử lý.
- **Gray:** object đã được phát hiện nhưng các reference của nó chưa được duyệt hết.
- **Black:** object đã được đánh dấu và các reference của nó đã được duyệt.

Ban đầu các object được xem là white. GC roots được đưa vào gray. Collector lấy một object gray, quét reference của nó, chuyển các object mới phát hiện thành gray rồi chuyển object hiện tại thành black. Khi không còn gray object, quá trình marking hoàn tất theo snapshot/invariant mà collector duy trì.

~~~mermaid
flowchart LR
    W["White<br/>chưa phát hiện"] --> G["Gray<br/>đã phát hiện, chưa quét hết"]
    G --> B["Black<br/>đã quét reference"]
    B -. "không quay lại white trong một chu kỳ mark chuẩn" .-> B
~~~

Tri-color là mô hình tư duy, không bắt buộc collector phải lưu đúng ba màu bằng ba giá trị riêng. Nó giúp giải thích vấn đề khi marking diễn ra đồng thời với ứng dụng.

### 2.3. Concurrent marking và write barrier

Nếu ứng dụng tiếp tục thay đổi object graph trong khi GC đang marking, đồ thị có thể thay đổi ngay khi collector duyệt. Ví dụ, một object black được ứng dụng cập nhật để trỏ đến object white chưa được GC phát hiện. Nếu collector không ghi nhận thay đổi, object white có thể bị phân loại nhầm là garbage.

Concurrent collector dùng **barrier** để duy trì invariant marking. Tùy thuật toán, barrier có thể ghi nhận reference cũ trước khi bị ghi đè (SATB - snapshot-at-the-beginning), ghi nhận reference mới hoặc đánh dấu vùng cần quét lại (incremental update), hoặc kết hợp các cơ chế khác.

~~~mermaid
sequenceDiagram
    participant GC as Concurrent GC
    participant App as Application thread
    participant Obj as Object graph
    GC->>Obj: Đang quét các reference
    App->>Obj: Thay đổi một reference field
    App->>GC: Write barrier ghi nhận thay đổi
    GC->>GC: Duy trì marking invariant
    GC->>Obj: Tiếp tục hoặc quét lại phần cần thiết
~~~

Barrier có thể tạo overhead cho thao tác ghi reference, nhưng cho phép GC thực hiện một phần công việc song song với ứng dụng. Chi tiết barrier và invariant khác nhau giữa collector và phiên bản JDK.

## 3. Quét và thu hồi (sweep)

Sau khi xác định object sống, thuật toán **mark-sweep** quét vùng heap để tìm các vùng thuộc object không được đánh dấu. Những vùng này được đưa trở lại tập vùng trống hoặc cấu trúc quản lý free space.

Các bước khái niệm:

1. Mark object reachable.
2. Duyệt các vùng heap hoặc allocation structure.
3. Giữ lại object đã mark.
4. Thu hồi vùng của object không được mark.
5. Cập nhật free list hoặc metadata để allocation có thể tái sử dụng vùng trống.

~~~mermaid
flowchart TD
    A["Heap trước GC"] --> B["Mark reachable objects"]
    B --> C["Sweep các vùng heap"]
    C --> D["Giữ object đã mark"]
    C --> E["Thu hồi vùng object không mark"]
    E --> F["Free list / free blocks"]
    D --> G["Heap sau mark-sweep"]
    F --> G
~~~

### 3.1. Mark-sweep không di chuyển object sống

Ưu điểm của mark-sweep là không phải di chuyển tất cả object còn sống và cập nhật mọi reference đến chúng. Object giữ nguyên địa chỉ/vị trí trong heap theo pha sweep thông thường.

Điều này có lợi khi:

- Di chuyển object tốn kém hoặc không phù hợp với mục tiêu collector.
- Muốn thu hồi các vùng rải rác mà vẫn giữ nguyên vị trí object sống.
- Cần tránh chi phí cập nhật reference hàng loạt trong pha đó.

Nhưng việc không di chuyển object cũng có một nhược điểm lớn: **fragmentation**.

### 3.2. Fragmentation (phân mảnh)

Sau nhiều chu kỳ cấp phát và thu hồi, heap có thể chứa nhiều khoảng trống nhỏ xen giữa các object sống:

~~~text
Trước GC:
[A][dead][B][dead][dead][C][dead][D]

Sau mark-sweep:
[A][free][B][free][free][C][free][D]
~~~

Tổng dung lượng free có thể đủ lớn, nhưng không có block liên tục đủ lớn cho một object/array mới. Đây là **external fragmentation**.

Ví dụ, heap còn tổng cộng 20 MiB free nhưng bị chia thành nhiều block 1 MiB. Một array cần block liên tục 8 MiB có thể không được cấp phát từ vùng đó dù tổng free lớn hơn nhu cầu. JVM có thể thử GC/compaction, dùng vùng khác hoặc cuối cùng ném OutOfMemoryError tùy tình huống.

### 3.3. Free list và allocation

Mark-sweep thường cần cấu trúc để tìm block trống phù hợp, chẳng hạn free list hoặc các bin theo kích thước. Allocation có thể cần tìm block, tách block lớn hoặc gộp các block liền kề.

Điều này khác với bump-pointer allocation trong vùng đã được làm trống liên tục:

~~~text
Bump pointer:
[object][object][object][free................]
                           ^
                           next allocation
~~~

Khi có vùng liên tục, cấp phát có thể chỉ cần tăng con trỏ đến vị trí tiếp theo. Khi heap phân mảnh, quản lý block có thể phức tạp hơn. Một collector có thể dùng mark-sweep ở một vùng nhưng compaction hoặc evacuation ở vùng khác để giảm fragmentation.

## 4. Sao chép (copying) và evacuation

Thuật toán copying chia không gian thành vùng nguồn và vùng đích. Collector xác định object sống trong vùng nguồn, sao chép chúng sang vùng đích và cập nhật các reference để trỏ đến vị trí mới. Sau khi hoàn tất, vùng nguồn có thể được tái sử dụng.

Mô hình semi-space cổ điển chia vùng thành hai nửa:

- **From-space:** vùng đang chứa object trước collection.
- **To-space:** vùng nhận các object còn sống.

Sau khi copy xong, vai trò hai vùng có thể đổi cho chu kỳ sau.

~~~mermaid
flowchart LR
    subgraph F["From-space"]
      A["A live"]
      X["X dead"]
      B["B live"]
      Y["Y dead"]
    end
    F --> C["Copy live objects"]
    C --> D
    subgraph T["To-space"]
      D["A'"]
      E["B'"]
    end
    C --> R["Cập nhật references"]
    R --> S["Tái sử dụng from-space"]
~~~

### 4.1. Các bước của copying collector

1. Xác định các object reachable trong vùng được thu gom.
2. Khi gặp object sống, cấp phát vị trí tương ứng ở vùng đích.
3. Sao chép nội dung object sang vị trí mới.
4. Ghi nhận forwarding information để biết object cũ chuyển đến đâu.
5. Cập nhật các reference từ roots và object khác để trỏ đến bản sao.
6. Khi mọi reference cần thiết đã được cập nhật, tái sử dụng vùng nguồn.

### 4.2. Forwarding pointer

Khi object được di chuyển, collector cần biết địa chỉ mới của object đó. Một kỹ thuật là ghi forwarding pointer hoặc forwarding address tại vị trí cũ, hoặc lưu thông tin chuyển vị trí trong metadata riêng.

Ví dụ:

~~~text
Trước:
reference R ---> Object A tại địa chỉ 0x1000

Sau khi copy:
Object A cũ 0x1000 ---> forwarding address 0x8000
Object A mới tại 0x8000
reference R ---------> 0x8000
~~~

Đây là sơ đồ khái niệm; collector cụ thể có thể lưu forwarding information theo cách khác. Mục tiêu là mọi reference hợp lệ sau relocation đều trỏ đến vị trí mới.

### 4.3. Vì sao copying có thể nhanh?

Nếu tỷ lệ object sống thấp, collector chỉ phải copy một phần nhỏ của vùng nguồn. Việc cấp phát trong to-space thường đơn giản bằng bump pointer vì object được đặt liên tiếp.

Chi phí copying phụ thuộc mạnh vào:

- Tổng số byte của object sống cần di chuyển.
- Số lượng reference cần quét/cập nhật.
- Chi phí scan roots và remembered sets nếu có.
- Tỷ lệ sống sót (survival ratio).
- Khả năng song song hóa và băng thông bộ nhớ.

Copying không miễn phí: nếu phần lớn heap sống, lượng dữ liệu cần copy có thể rất lớn.

### 4.4. Chi phí không gian

Semi-space cổ điển cần một vùng đích đủ lớn để chứa object sống. Nếu chia heap thành hai nửa bằng nhau, tại một thời điểm chỉ một nửa là vùng chứa object trước collection, nửa kia làm vùng đích. Đây là trade-off không gian của mô hình cổ điển.

Collector thực tế có thể dùng nursery, survivor spaces hoặc region evacuation thay vì chia toàn bộ heap thành hai nửa cố định. Không nên áp dụng tỷ lệ semi-space cổ điển cho mọi collector hiện đại.

## 5. Dồn bộ nhớ (compaction)

**Compaction** di chuyển các object sống để gom chúng thành vùng liên tục, giảm khoảng trống xen kẽ. Sau khi di chuyển, các reference đến object phải được cập nhật để trỏ đến vị trí mới.

Một thuật toán mark-compact thường gồm:

1. Mark: xác định object sống.
2. Compute addresses: tính vị trí đích mới cho object sống.
3. Adjust references: cập nhật roots và object references theo vị trí mới.
4. Move: di chuyển object đến vị trí đích.
5. Reclaim tail: phần không gian phía sau vùng object sống trở thành vùng trống liên tục.

~~~mermaid
flowchart TD
    A["Heap có object sống và khoảng trống"] --> B["Mark object sống"]
    B --> C["Tính địa chỉ đích"]
    C --> D["Điều chỉnh reference"]
    D --> E["Di chuyển object"]
    E --> F["Gom free space thành vùng liên tục"]
~~~

### 5.1. Ví dụ mark-compact

~~~text
Trước:
[A][free][B][free][free][C][free][D]

Sau mark:
[A][free][B][free][free][C][free][D]
 (A, B, C, D là live)

Sau compact:
[A][B][C][D][free................]
~~~

Sau compact, vùng trống nằm liên tục ở cuối vùng heap được compact. Allocation có thể sử dụng bump pointer trong vùng đó, giảm vấn đề external fragmentation.

### 5.2. Điều chỉnh reference là phần bắt buộc

Nếu chỉ copy object đến địa chỉ mới mà không cập nhật reference, field của object khác, array element, static field hoặc stack root vẫn có thể trỏ đến vị trí cũ. Vì vậy relocation cần phối hợp:

- Xác định địa chỉ mới của từng object sống.
- Cập nhật root references.
- Quét và cập nhật reference fields trong object sống.
- Xử lý reference đặc biệt và các cấu trúc runtime theo semantics.

Việc cập nhật reference có thể cần metadata forwarding hoặc bảng ánh xạ cũ-sang-mới. Chi tiết phụ thuộc collector.

### 5.3. Compaction và copying khác nhau thế nào?

Hai kỹ thuật đều có thể di chuyển object sống và cập nhật reference, nhưng mục tiêu bố trí vùng nhớ khác nhau:

- Copying chuyển object sống từ một vùng nguồn sang vùng đích khác, thường bỏ toàn bộ vùng nguồn sau collection.
- Compaction gom object sống trong cùng vùng/heap range để tạo khoảng trống liên tục.

Trong một số collector, evacuation là một dạng copying theo region và cũng giúp compact các region được chọn. Các thuật ngữ có thể được dùng khác nhau theo implementation; cần xem vùng nguồn/đích và mục tiêu cụ thể.

## 6. So sánh bốn thao tác nền tảng

| Kỹ thuật | Xác định object sống | Di chuyển object sống? | Thu hồi vùng chết | Fragmentation |
|---|---|---|---|---|
| Mark | Có | Không nhất thiết | Chưa, chỉ phân loại | Không tự giải quyết |
| Mark-sweep | Có | Thường không | Có, tạo các block trống | Có thể còn phân mảnh |
| Copying | Có | Có, sang vùng đích | Tái sử dụng vùng nguồn | Giảm fragmentation trong vùng đích |
| Mark-compact | Có | Có, gom vào vùng liên tục | Có | Giảm external fragmentation |

Marking là bước xác định liveness, không phải một chiến lược thu hồi hoàn chỉnh. Mark-sweep và mark-compact đều dùng marking nhưng khác cách tái sử dụng vùng nhớ. Copying cũng phải xác định liveness trước khi quyết định object nào được chuyển.

## 7. Trade-off về thời gian và bộ nhớ

Không có thuật toán tốt nhất trong mọi workload. Chi phí phụ thuộc live set, allocation rate, object graph và mục tiêu latency/throughput.

### 7.1. Mark-sweep

Ưu điểm:

- Không phải di chuyển object sống trong pha sweep thông thường.
- Có thể thu hồi vùng chết rải rác.
- Tránh chi phí cập nhật mọi reference do relocation.

Nhược điểm:

- Có thể tạo external fragmentation.
- Quản lý free blocks phức tạp hơn bump-pointer allocation.
- Marking vẫn phải duyệt object graph reachable.

### 7.2. Copying

Ưu điểm:

- Allocation ở vùng đích liên tục, đơn giản.
- Vùng nguồn có thể được tái sử dụng toàn bộ.
- Hiệu quả khi phần lớn object trong vùng được thu gom đã chết.

Nhược điểm:

- Phải có không gian đích đủ lớn.
- Phải copy object sống và cập nhật reference.
- Khi survival ratio cao, chi phí copy tăng.
- Có thể thất bại evacuation nếu không đủ vùng đích và cần đường xử lý dự phòng.

### 7.3. Mark-compact

Ưu điểm:

- Tạo vùng trống liên tục.
- Giảm external fragmentation.
- Hỗ trợ allocation tuần tự sau khi compact.

Nhược điểm:

- Tính địa chỉ mới và cập nhật reference tốn công.
- Di chuyển object có thể làm tăng memory bandwidth và pause.
- Compaction trên vùng lớn có thể có chi phí đáng kể.

### 7.4. Tại sao live set quan trọng?

Giả sử một vùng 1 GiB có:

- 100 MiB object sống, 924 MiB object chết: copying chỉ cần di chuyển khoảng 100 MiB object sống (chưa tính metadata/reference work).
- 900 MiB object sống, 124 MiB object chết: copying phải di chuyển lượng dữ liệu lớn hơn nhiều.

Các con số chỉ minh họa. Collector còn phải xử lý roots, reference graph, remembered sets và đồng bộ thread. Nhưng ví dụ cho thấy survival ratio ảnh hưởng trực tiếp đến chi phí evacuation/copy.

## 8. Generational GC và giả thuyết object lifetime

Nhiều collector tận dụng **generational hypothesis**: phần lớn object mới tạo có vòng đời ngắn; một phần nhỏ sống lâu và tiếp tục được giữ qua nhiều chu kỳ.

Heap có thể được tổ chức thành:

- **Young generation:** vùng nhận phần lớn object mới tạo.
- **Old generation:** vùng chứa object sống lâu hơn hoặc được promote.

Trong thiết kế generational cổ điển:

- Young collection thường dùng copying/evacuation vì nhiều object trẻ chết nhanh.
- Old generation có thể dùng mark-sweep hoặc mark-compact vì tỷ lệ object sống thường cao hơn.

~~~mermaid
flowchart TD
    A["Object mới được cấp phát"] --> B["Young generation"]
    B --> C{"Còn reachable sau collection?"}
    C -- "Không" --> D["Thu hồi"]
    C -- "Có" --> E["Copy/promote theo tuổi và chính sách"]
    E --> F["Survivor / Old generation"]
    F --> G["Old collection khi cần"]
~~~

Đây là mô hình generational cổ điển. Collector hiện đại có thể dùng region, age threshold và cơ chế promotion khác nhau; không nên giả định mọi JVM có hai vùng Eden/Survivor/Old giống nhau.

### 8.1. Remembered set và reference từ vùng khác

Khi chỉ thu gom young generation, object trong old generation có thể tham chiếu object trẻ. Collector không muốn quét toàn bộ old generation mỗi lần young GC. Vì vậy, một số collector theo dõi các reference từ vùng ngoài collection set vào vùng đang thu gom bằng remembered set hoặc card table.

Write barrier có thể ghi nhận vùng heap bị thay đổi khi ứng dụng ghi reference. Khi young collection chạy, collector quét roots và các vùng được ghi nhận để tìm object trẻ còn reachable.

### 8.2. Promotion và survivor

Object sống qua một hoặc nhiều young collection có thể được chuyển sang vùng survivor hoặc promoted sang old generation. Tuổi object, dung lượng survivor và chính sách collector ảnh hưởng quyết định này.

Promotion quá nhanh hoặc old generation thiếu chỗ có thể làm tăng áp lực old collection. Nếu một workload giữ nhiều object lâu hơn dự kiến, generational hypothesis có thể kém phù hợp và chi phí GC thay đổi.

## 9. Region-based collection và evacuation

Một số collector hiện đại chia heap thành nhiều region thay vì quản lý một vùng young/old liên tục duy nhất. Collector có thể chọn một tập region để thu gom, đánh dấu object sống trong đó rồi evacuate object còn sống sang region khác.

G1 là ví dụ về region-based collector:

- Heap chia thành các region.
- Region có thể đóng vai trò Eden, Survivor hoặc Old theo trạng thái hiện tại.
- Collection set gồm các region được chọn.
- Object sống trong region được evacuate sang region đích.
- Region nguồn được tái sử dụng sau khi evacuation hoàn tất.

Evacuation giúp thu hồi region và giảm fragmentation. Nếu không đủ region đích để di chuyển object sống, có thể xảy ra evacuation failure và collector cần xử lý dự phòng.

Không nên gọi mọi hoạt động G1 là “copy toàn bộ heap”. G1 thu gom các region được chọn theo chính sách và có các pha concurrent marking, mixed collection hoặc full compaction tùy tình huống.

## 10. Concurrent marking và concurrent relocation

Collector hiện đại có thể thực hiện một phần marking hoặc relocation song song với application threads để giảm thời gian dừng. Tuy nhiên, khi ứng dụng tiếp tục chạy, object graph thay đổi nên collector cần barrier và protocol đồng bộ.

### 10.1. Concurrent marking

Concurrent marking quét object graph trong lúc application vẫn thực thi. Write barrier duy trì invariant để object mới được liên kết không bị bỏ sót hoặc object đã được xác định live không bị thu hồi sai.

Một chu kỳ concurrent marking có thể có các pha dừng ngắn để khởi tạo hoặc hoàn tất công việc, xen giữa các khoảng concurrent. Tên và thứ tự phase phụ thuộc collector.

### 10.2. Concurrent relocation

Một số collector có thể di chuyển object trong lúc ứng dụng chạy, nhưng điều này cần cơ chế bảo đảm reference luôn được diễn giải đúng:

- Load barrier có thể kiểm tra hoặc sửa reference khi ứng dụng đọc.
- Forwarding metadata cho biết object đã được di chuyển đến đâu.
- Relocation set xác định object/region cần chuyển.
- Collector hoàn tất cập nhật hoặc sửa reference theo protocol riêng.

ZGC là ví dụ về collector dùng relocation và barrier để hỗ trợ việc di chuyển object với thời gian dừng ngắn. Cơ chế chính xác thay đổi theo thế hệ ZGC và JDK; không nên khái quát mọi collector concurrent đều dùng cùng một barrier.

Concurrent không có nghĩa hoàn toàn không pause. Các collector vẫn có thể cần safepoint hoặc pause ngắn cho một số pha.

## 11. Allocation sau sweep hoặc compact

Sau mark-sweep, free space có thể nằm rải rác. Allocation phải tìm block phù hợp và có thể cần tách/gộp free block.

Sau copying hoặc compact, vùng đích/vùng trống có thể liên tục. Bump-pointer allocation trở nên đơn giản:

~~~text
Heap sau compact:
[A][B][C][D][free.....................]
               ^
               allocation pointer

Cấp phát object E:
[A][B][C][D][E][free...................]
                  ^
                  allocation pointer
~~~

HotSpot có thể dùng Thread-Local Allocation Buffer (TLAB) để giảm contention khi nhiều thread cấp phát object. Mỗi thread nhận một vùng nhỏ và cấp phát tuần tự trong vùng đó. TLAB là tối ưu allocation; nó không thay thế thuật toán GC mark/sweep/copy/compact.

## 12. Ví dụ tính live set và lượng phải di chuyển

Giả sử một vùng heap có 6 object:

| Object | Shallow size | Reachable từ GC roots? |
|---|---:|---|
| A | 16 KiB | Có |
| B | 32 KiB | Có |
| C | 64 KiB | Không |
| D | 16 KiB | Có |
| E | 128 KiB | Không |
| F | 32 KiB | Có |

Tổng vùng đang dùng:

~~~text
16 + 32 + 64 + 16 + 128 + 32 = 288 KiB
~~~

Live set:

~~~text
16 + 32 + 16 + 32 = 96 KiB
~~~

Garbage có thể thu hồi:

~~~text
64 + 128 = 192 KiB
~~~

Nếu dùng mark-sweep, collector giữ A, B, D, F tại vị trí hiện tại và thu hồi vùng C, E. Vùng trống có thể nằm ở nhiều khoảng khác nhau.

Nếu dùng copying, collector cần copy khoảng 96 KiB object sống sang vùng đích và cập nhật reference. Vùng nguồn sau đó có thể được tái sử dụng.

Nếu dùng mark-compact, collector tính địa chỉ đích cho A, B, D, F, di chuyển chúng để gom lại, rồi tạo một vùng trống liên tục tương đương phần còn lại (bỏ qua alignment/metadata).

Đây là phép tính đơn giản theo shallow size. Trong JVM thực tế còn có object header, alignment, array layout, metadata và chi phí quản lý vùng nhớ.

## 13. Đọc GC log để nhận biết thuật toán

GC log giúp hiểu collector đã làm gì, nhưng không phải mọi dòng log đều ghi rõ thuật toán ở mức mark/copy/compact. Cần biết collector và JDK đang dùng.

Trên HotSpot có unified logging:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Kiểm tra cấu hình GC:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Một số câu hỏi khi đọc log:

1. Collection là young, mixed hay full?
2. Collector có evacuation/copying không?
3. Có concurrent marking phase nào?
4. Heap used trước và sau collection thay đổi bao nhiêu?
5. Có evacuation failure hoặc allocation failure không?
6. Pause time và concurrent cycle time ra sao?
7. Live data sau collection có tăng qua nhiều chu kỳ không?

Tên phase và format khác theo collector/JDK. Không nên tìm một chuỗi log cố định rồi kết luận thuật toán mà không xem tag và collector.

### 13.1. Mark-sweep và fragmentation trong log

Nếu heap có nhiều free space nhưng allocation vẫn thất bại, hãy xem:

- Có external fragmentation không?
- Có yêu cầu block liên tục lớn không?
- Collector có thể compact hoặc chuyển sang full GC không?
- Heap max có đủ lớn không?
- Native memory hoặc metaspace có phải vùng bị thiếu thay vì Java heap không?

Tổng free bytes không luôn đồng nghĩa có thể cấp phát một object lớn.

### 13.2. Evacuation failure

Trong copying/evacuation, collector cần vùng đích để đặt object sống. Nếu không đủ không gian hoặc không thể cấp phát region phù hợp, evacuation có thể thất bại một phần. Collector có thể phải dùng đường xử lý dự phòng, giữ object tại chỗ hoặc thực hiện collection/compaction nặng hơn tùy implementation.

Khi thấy thông báo evacuation failure, kiểm tra live set, heap occupancy, region availability, allocation rate và cấu hình heap. Không chỉ tăng heap mà không xác định vì sao vùng đích bị thiếu.

## 14. Quan sát heap và object graph

### 14.1. Heap info và histogram

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

Heap info cho biết trạng thái tổng quan của heap. Class histogram giúp thấy số instance và shallow heap theo class. Histogram không trực tiếp cho biết object nào giữ object khác.

### 14.2. Heap dump và dominator tree

Tạo heap dump trên HotSpot:

~~~bash
jcmd <pid> GC.heap_dump ./heap.hprof
~~~

Trong Eclipse MAT hoặc công cụ tương đương:

- Xem Histogram để tìm class có nhiều instance.
- Xem Dominator Tree để tìm object giữ phần lớn heap.
- Xem Path to GC Roots để biết vì sao object vẫn reachable.
- So sánh retained heap giữa các lần snapshot để tìm xu hướng retention.

Heap dump mô tả object graph tại thời điểm chụp. Nó không phải ảnh chụp đầy đủ mọi native allocation hoặc toàn bộ memory do process sử dụng.

### 14.3. JFR và allocation

JFR có thể ghi nhận allocation samples, GC events, heap summaries và thread activity tùy recording settings. Dùng JFR để tìm nơi tạo object; dùng heap dump để tìm object còn sống và đường giữ chúng. Hai công cụ trả lời các câu hỏi khác nhau.

## 15. Mark-sweep, copying và compaction trong các collector hiện đại

Các thuật toán cơ bản là khối xây dựng, không nhất thiết xuất hiện thành một chu kỳ nguyên khối trong mọi collector.

| Collector/kiểu thiết kế | Kỹ thuật thường gặp ở mức khái quát |
|---|---|
| Serial/Parallel GC | Young generation copying/evacuation; old generation có thể dùng mark-compact |
| G1 | Region-based evacuation; concurrent marking và mixed collection; full GC có thể compact |
| ZGC | Concurrent marking/relocation với barriers; thiết kế relocation thay đổi theo JDK |
| Shenandoah | Concurrent marking và evacuation/compaction với barriers |

Bảng chỉ mô tả ở mức khái quát. Pha và chi tiết cụ thể thay đổi theo phiên bản JDK, collector mode và cấu hình. Đừng suy ra mọi collection event của một collector đều dùng cùng thuật toán.

### 15.1. Stop-the-world và concurrent

Marking, copying hoặc compaction có thể được thực hiện trong pha stop-the-world, concurrent hoặc kết hợp:

- **Stop-the-world:** application threads dừng trong pha cần trạng thái nhất quán; dễ quản lý một số bước nhưng tạo pause.
- **Concurrent:** GC chạy đồng thời với ứng dụng; giảm một phần pause nhưng cần barrier, đồng bộ và thêm CPU/memory bandwidth.
- **Hybrid:** một số pha concurrent, một số pha pause ngắn để bắt đầu/kết thúc hoặc xử lý phần cần đồng bộ.

Concurrent collector không loại bỏ chi phí GC; nó chuyển một phần chi phí từ pause sang CPU overhead, barriers và memory bandwidth.

## 16. Fragmentation, compaction và allocation failure

Fragmentation có thể xảy ra khi object sống giữ các vùng nằm xen kẽ với vùng đã thu hồi. Compaction giảm external fragmentation bằng cách gom object sống.

Tuy nhiên, compaction cũng có chi phí:

- Tính địa chỉ mới cho object sống.
- Di chuyển dữ liệu object.
- Cập nhật reference.
- Duy trì tính đúng đắn trong lúc di chuyển.
- Có thể tạo pause đáng kể nếu pha không concurrent.

Không phải lúc nào compaction cũng là lựa chọn tối ưu. Nếu live set rất lớn, lượng dữ liệu phải di chuyển cũng lớn. Nếu vùng heap không bị phân mảnh đáng kể, sweep hoặc evacuation có thể phù hợp hơn.

Allocation failure có thể do nhiều nguyên nhân:

- Heap đã gần hết chỗ do live set lớn.
- Không có block/region phù hợp do fragmentation.
- Evacuation destination không đủ.
- Object/array yêu cầu vùng liên tục lớn.
- Giới hạn heap hoặc container memory quá thấp.
- Native memory hoặc metaspace hết chỗ, dù Java heap còn.

Phân biệt loại lỗi và vùng nhớ trước khi thay đổi cấu hình.

## 17. Thí nghiệm tư duy: cùng live set, khác cách thu hồi

Giả sử heap có các object sống A, C, E và object chết B, D, F:

~~~text
Heap:
[A][B][C][D][E][F]

Live:
 A     C     E
~~~

Sau mark-sweep:

~~~text
[A][free][C][free][E][free]
~~~

Sau copying:

~~~text
From-space: [A][B][C][D][E][F]
To-space:   [A'][C'][E'][free...]
~~~

Sau mark-compact:

~~~text
[A][C][E][free................]
~~~

Cả ba có thể thu hồi B, D, F. Nhưng:

- Mark-sweep giữ vị trí object sống và để lại các khoảng trống rải rác.
- Copying chuyển object sống sang vùng đích rồi tái sử dụng vùng nguồn.
- Mark-compact di chuyển object sống để gom vùng trống vào một khu vực liên tục.

Đó là khác biệt về bố trí heap sau collection, không phải khác biệt về định nghĩa object nào còn reachable.

## 18. Các yếu tố ảnh hưởng hiệu quả của thuật toán

| Yếu tố | Tác động |
|---|---|
| Live set lớn | Tăng công việc marking; copying/compaction phải xử lý nhiều object sống |
| Allocation rate cao | Tăng tần suất collection hoặc áp lực vùng cấp phát |
| Object graph nhiều reference | Tăng chi phí scan và cập nhật reference |
| Survival ratio cao ở young gen | Tăng lượng object cần copy/promote |
| Object lớn | Có thể cần vùng liên tục hoặc đường cấp phát đặc biệt |
| Heap fragmentation | Làm khó tìm block/region phù hợp; có thể cần compaction |
| Số thread cao | Tăng root scanning và đồng bộ; có thể tăng song song hóa |
| Concurrent workload | Cần barrier và duy trì marking/relocation invariant |
| Memory bandwidth | Ảnh hưởng tốc độ copy, scan và compact |

Tối ưu GC cần nhìn đồng thời allocation rate, live set, pause, CPU, throughput và giới hạn bộ nhớ. Chỉ nhìn tần suất GC không đủ để chọn collector.

## 19. Quy trình thực hành phân tích một chu kỳ GC

1. Ghi nhận JDK, collector và JVM flags.
2. Bật GC unified logging với timestamp và uptime.
3. Chạy workload đại diện đủ lâu để có nhiều chu kỳ GC.
4. Xác định loại collection và các phase được log.
5. So sánh heap used trước/sau, live data và thời gian pause.
6. Nếu nghi fragmentation, kiểm tra free region/block và evacuation result.
7. Nếu nghi retention, lấy heap dump và xem dominator/GC roots.
8. Nếu nghi allocation churn, dùng JFR allocation events.
9. Thay một cấu hình hoặc thay đổi workload có mục tiêu.
10. Đo lại cùng workload và so sánh latency, throughput, CPU, memory và GC.

Ví dụ lệnh khởi chạy:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Các log có thể chứa thông tin nhạy cảm về đường dẫn, class hoặc workload; tuân thủ chính sách dữ liệu khi chia sẻ file chẩn đoán.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| GC thu gom object không còn biến trỏ trực tiếp | GC tracing xét mọi đường reachable từ roots, kể cả qua nhiều object |
| Hai object tham chiếu vòng tròn sẽ không bao giờ được thu gom | Chu trình không reachable từ root vẫn có thể được thu gom |
| Marking đã giải phóng bộ nhớ | Marking xác định object sống; sweep/copy/compact mới tái sử dụng vùng nhớ |
| Mark-sweep luôn gom free space liên tục | Object sống thường giữ nguyên vị trí nên external fragmentation có thể còn |
| Copying không cần cập nhật reference | Object di chuyển nên reference đến vị trí cũ phải được xử lý |
| Compaction chỉ xóa object chết | Compaction còn di chuyển object sống và cập nhật reference |
| Copying luôn nhanh hơn mark-sweep | Chi phí copy tăng theo live set và survival ratio |
| Tổng free heap lớn nghĩa là cấp phát object lớn luôn thành công | Fragmentation có thể khiến không có block liên tục phù hợp |
| Mọi collector đều dùng semi-space hai nửa | Collector hiện đại có thể dùng generation, region và evacuation set |
| Concurrent GC không có pause | Concurrent collector vẫn có thể có pause ngắn hoặc pha đồng bộ |
| Heap dump cho biết toàn bộ process memory | Heap dump chủ yếu mô tả Java heap; native memory cần công cụ khác |
| Allocation rate cao đồng nghĩa memory leak | Object có thể được tạo nhiều nhưng chết nhanh; leak liên quan retention không mong muốn |

## Ghi nhớ

GC tracing bắt đầu từ GC roots và lần theo object references để xác định object reachable. Marking đánh dấu object sống; mark-sweep quét và thu hồi vùng chết nhưng có thể để lại fragmentation. Copying chuyển object sống sang vùng đích, cập nhật references rồi tái sử dụng vùng nguồn; nó hiệu quả khi survival ratio thấp nhưng cần không gian đích và tốn chi phí di chuyển object sống. Mark-compact tính địa chỉ mới, cập nhật references và gom object sống thành vùng liên tục, giảm fragmentation nhưng có thể tốn thời gian và memory bandwidth.

Collector thực tế kết hợp các kỹ thuật theo generation, region và các pha concurrent/stop-the-world. Khi đọc GC log, hãy xác định collector, loại collection, live set, lượng dữ liệu phải di chuyển, evacuation result và pause. Dùng JFR để xem allocation, heap dump cùng dominator tree để tìm object được giữ sống, và theo dõi native memory riêng khi heap không giải thích được mức sử dụng bộ nhớ của process.
