# Sao chép, nén vùng nhớ và thay đổi vị trí dữ liệu

## 1. Vì sao bộ thu gom rác cần di chuyển dữ liệu?

Trong runtime có garbage collection (GC), object được tạo trong heap và có thể tồn tại qua nhiều giai đoạn thực thi. Theo thời gian, một số object hết khả năng được sử dụng, trong khi những object khác vẫn còn sống. Nếu chỉ đánh dấu object chết rồi để nguyên các object sống tại vị trí cũ, heap có thể xuất hiện nhiều khoảng trống nhỏ xen giữa các vùng đang dùng. Tổng dung lượng trống có thể lớn nhưng khó đáp ứng một yêu cầu cần block liên tục đủ lớn.

Một số garbage collector giải quyết vấn đề bằng cách **sao chép (copying)** hoặc **di chuyển và nén (moving/compacting)** các object còn sống về một vùng gọn hơn. Những khoảng trống do object chết để lại được gom thành vùng liên tục, giúp allocator cấp phát object mới dễ dàng hơn. Việc di chuyển cũng có thể cải thiện locality: những object thường được truy cập gần nhau có cơ hội nằm gần nhau hơn trong bộ nhớ.

Bài học thuộc chương **Thu gom rác** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Ta tập trung vào nguyên lý di chuyển object, cách tìm và cập nhật mọi tham chiếu, các chiến lược copying/compacting, chi phí thực thi và những điều kiện khiến một object không thể di chuyển an toàn.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Live object** | Object còn được xem là có thể truy cập từ các GC roots theo quy tắc của collector |
| **Copying collector** | Collector chuyển object còn sống từ vùng nguồn sang vùng đích |
| **Moving GC** | GC có thể thay đổi địa chỉ object trong heap |
| **Compaction** | Sắp xếp lại object sống để gom các khoảng trống thành vùng liên tục |
| **Evacuation** | Di chuyển object sống ra khỏi một vùng/region được chọn |
| **Forwarding pointer** | Thông tin giúp tìm địa chỉ mới của object đã được di chuyển |
| **Root/reference update** | Cập nhật tham chiếu để trỏ tới vị trí mới |
| **Pinning** | Giữ object ở vị trí ổn định, không cho collector di chuyển trong một khoảng thời gian |

**Di chuyển object trong GC là thay đổi vị trí logic của object trong heap và cập nhật các tham chiếu liên quan.** Nó không đồng nghĩa với việc hệ điều hành chuyển một trang vật lý sang vị trí khác, cũng không nhất thiết làm thay đổi địa chỉ ảo của toàn bộ vùng heap.

## 2. GC cần xác định object nào còn sống trước khi di chuyển

### 2.1. Reachability và GC roots

Trước khi chọn object để sao chép hoặc nén, collector cần xác định object nào còn sống. Với tracing GC, quá trình này thường bắt đầu từ **GC roots**, chẳng hạn:

- Tham chiếu trong stack của các thread đang được runtime quản lý.
- Thanh ghi có thể chứa tham chiếu tại safe point hoặc trạng thái được runtime ghi nhận.
- Global/static references.
- Handle hoặc vùng tham chiếu được runtime đăng ký.
- Một số vùng nhớ đặc biệt mà collector xem là root.

Collector lần theo các tham chiếu từ roots để tìm object có thể truy cập. Object không reachable theo mô hình GC có thể được coi là không còn sống và không cần sao chép sang vùng đích.

### 2.2. Đánh dấu trước, di chuyển sau

Một số thuật toán tách quá trình thành hai pha:

1. **Mark:** duyệt object graph để đánh dấu object sống.
2. **Move/compact:** chọn object sống, tính vị trí mới, di chuyển payload và cập nhật tham chiếu.

Một số copying collector kết hợp việc phát hiện object sống với quá trình sao chép: khi một object được gặp lần đầu từ root hoặc từ object đã sao chép, collector sao chép nó sang vùng đích rồi tiếp tục quét các tham chiếu bên trong.

Vì vậy không phải mọi collector đều cần một bitmap mark độc lập trước khi copy. Điểm chung là collector phải có cách phân biệt object sống với vùng không còn cần thiết.

### 2.3. Object graph minh họa

~~~mermaid
flowchart TD
    R["GC root"] --> A["Object A"]
    A --> B["Object B"]
    A --> C["Object C"]
    C --> D["Object D"]
    X["Object X"] -. "không reachable" .- Y["Không có đường từ root"]
~~~

Trong ví dụ, A, B, C và D còn reachable nên cần được giữ lại. Object X không có đường đi từ root nên có thể được thu hồi. Collector không cần bảo toàn vị trí của X; nó chỉ cần bảo đảm các object sống được chuyển và tham chiếu được cập nhật đúng.

## 3. Copying collector: sao chép object sống sang vùng mới

### 3.1. Ý tưởng hai vùng nhớ

Một mô hình copying kinh điển là **semispace collector**. Heap được chia thành hai vùng có kích thước tương đương:

- **From-space:** vùng đang chứa object được cấp phát.
- **To-space:** vùng trống dùng để nhận object còn sống.

Khi cần thu gom, collector duyệt roots và object graph, sao chép object sống từ from-space sang to-space. Sau khi hoàn tất, hai vùng đổi vai trò: to-space trở thành vùng đang sử dụng, còn from-space cũ trở thành vùng trống cho chu kỳ tiếp theo.

~~~mermaid
flowchart TD
    A["Trước GC"] --> B["From-space: object sống + object chết"]
    A --> C["To-space: trống"]
    B --> D["Copy object sống"]
    D --> C
    C --> E["Sau GC: object sống nằm gọn trong vùng mới"]
    B --> F["From-space cũ được thu hồi"]
~~~

Mô hình này giúp cấp phát sau GC rất đơn giản: runtime có thể dùng **bump pointer** trong vùng đích, đặt object mới ngay sau object sống cuối cùng. Không cần tìm free block rời rạc cho từng allocation.

### 3.2. Bump-pointer allocation sau khi copy

Khi to-space đã chứa các object sống, collector hoặc allocator có thể giữ một con trỏ `free` tới vị trí tiếp theo:

~~~text
allocate(size):
    start = align_up(free, alignment)
    end = start + size
    if end > to_space_limit:
        request_collection_or_more_space()
    free = end
    return start
~~~

Đây là giả mã. Trong vùng đã được chuẩn bị, cấp phát chỉ cần căn chỉnh và tăng con trỏ, thường có chi phí thấp. Tuy nhiên, nếu object mới làm vùng đích đầy, runtime vẫn cần GC hoặc xin thêm heap.

### 3.3. Chi phí và giới hạn của semispace

Ưu điểm:

- Object sống được đặt liên tục, giảm external fragmentation trong vùng được copy.
- Cấp phát mới đơn giản và nhanh.
- Không cần quản lý free list phức tạp cho vùng to-space.
- Collector có thể quét object sống theo thứ tự và cập nhật tham chiếu trong cùng quá trình.

Đánh đổi:

- Cần vùng đích đủ lớn để chứa object sống.
- Mô hình hai vùng có thể cần reserve dung lượng lớn, dù không phải mọi triển khai luôn giữ hai vùng vật lý resident.
- Mỗi chu kỳ phải đọc/ghi payload object sống; object sống nhiều thì chi phí copy cao.
- Tất cả tham chiếu liên quan phải được tìm và cập nhật.
- Object cần địa chỉ ổn định phải được xử lý bằng pinning, handle hoặc cơ chế khác.

Semispace là một thuật toán nền tảng để hiểu copying GC; collector thực tế có thể chỉ copy một phần heap, dùng nhiều region hoặc kết hợp với chiến lược khác.

## 4. Quy trình copying: roots, scan và forwarding pointer

### 4.1. Sao chép một object

Khi collector gặp tham chiếu tới object trong from-space:

1. Kiểm tra object đã được copy chưa.
2. Nếu chưa, cấp vị trí trong to-space.
3. Sao chép header và payload cần thiết.
4. Ghi nhận forwarding information tại object cũ hoặc trong metadata phụ.
5. Trả về địa chỉ mới để cập nhật tham chiếu.
6. Quét các trường bên trong object mới để tìm thêm tham chiếu.

Nếu collector gặp lại một tham chiếu khác tới cùng object cũ, forwarding information giúp nó dùng lại địa chỉ mới thay vì copy object lần nữa.

### 4.2. Forwarding pointer

**Forwarding pointer** là dấu hiệu hoặc metadata cho biết object đã được chuyển tới đâu. Có thể hình dung:

~~~text
From-space:
    old object A
        forwarding → new address A'

To-space:
    A' = bản sao mới của object A
~~~

Forwarding information có thể được lưu trong header object cũ, side table hoặc cấu trúc riêng tùy collector. Không phải mọi thuật toán đều ghi đè header theo cùng một cách; object header cũng có thể chứa lock state, hash code, type metadata hoặc thông tin GC khác.

### 4.3. Cheney-style scanning

Một copying collector có thể dùng thuật toán quét theo hàng đợi với hai con trỏ:

- `scan`: vị trí object đã copy tiếp theo cần quét tham chiếu.
- `free`: vị trí tiếp theo còn trống để copy object mới.

Collector copy các roots trước, rồi lặp khi `scan < free`: quét object tại `scan`, copy những object mà nó tham chiếu nếu chưa được chuyển, cập nhật các trường tham chiếu và tăng `scan` qua object vừa quét. Khi `scan == free`, mọi object reachable đã được xử lý.

~~~text
copy(root references)

scan = to_space_start
free = end_of_copied_roots

while scan < free:
    object = object_at(scan)
    for each reference in object:
        if reference points into from_space:
            reference = copy_or_get_forwarded_object(reference)
    scan = next_object(scan)
~~~

Đây là mô hình thuật toán, không phải mã thực thi hoàn chỉnh. Nó minh họa cách collector duyệt object graph mà không cần đệ quy sâu trên call stack của chính collector.

## 5. Cập nhật tham chiếu sau khi object di chuyển

### 5.1. Vì sao phải cập nhật tất cả tham chiếu?

Giả sử object A được chuyển từ địa chỉ `0x1000` sang `0x8000`. Nếu một root hoặc object khác vẫn giữ con trỏ `0x1000`, lần truy cập sau có thể đọc vùng from-space đã được thu hồi hoặc tái sử dụng. Vì vậy collector phải tìm và cập nhật **mọi tham chiếu có thể được dùng để truy cập object**.

Các nơi có thể chứa tham chiếu:

- Stack và register của các thread.
- Global/static roots.
- Trường tham chiếu trong các object sống.
- Handle table và runtime metadata.
- Vùng native hoặc foreign memory nếu collector quản lý/đăng ký chúng.
- Các cấu trúc nội bộ của runtime như queue, scheduler, continuation hoặc exception state.

### 5.2. Cập nhật root references

Nếu một root trỏ tới object đã di chuyển, collector đổi root sang địa chỉ mới:

~~~text
Before:
    root_A → 0x1000
    object A at 0x1000

After:
    root_A → 0x8000
    object A at 0x8000
~~~

Các register có thể chứa pointer cần được runtime/collector nhận diện. Một số runtime dừng thread tại **safepoint**, lưu trạng thái register và cung cấp stack map để collector biết vị trí nào thật sự là tham chiếu. Nếu không biết tham chiếu nằm ở đâu, moving GC không thể an toàn cập nhật nó theo cách thông thường.

### 5.3. Cập nhật tham chiếu bên trong heap

Sau khi copy object A, collector quét các trường tham chiếu của A. Nếu A trỏ tới B và B cũng di chuyển, trường đó phải được đổi từ địa chỉ cũ của B sang địa chỉ mới. Quá trình tiếp tục tới khi mọi object sống và tham chiếu của chúng được xử lý.

~~~mermaid
flowchart LR
    R["Root"] --> A["A cũ"]
    A --> B["B cũ"]
    A --> C["C cũ"]
    R -. "cập nhật" .-> A2["A mới"]
    A2 --> B2["B mới"]
    A2 --> C2["C mới"]
~~~

Đồ thị sau GC phải giữ nguyên quan hệ tham chiếu logic trước GC, dù địa chỉ vật lý/ảo của object trong heap đã thay đổi.

## 6. Precise GC, conservative GC và khả năng di chuyển

### 6.1. Precise tracing

**Precise GC** có metadata đủ chính xác để phân biệt pointer/reference với số nguyên hoặc dữ liệu thông thường. Runtime có thể cung cấp stack maps, object layout descriptors hoặc metadata kiểu để collector biết:

- Vị trí nào trong stack/register là reference.
- Trường nào trong object là reference.
- Kích thước và layout của object.
- Những vùng nào cần được quét như roots.

Khi biết chính xác vị trí tham chiếu, collector có thể cập nhật chúng sau khi object di chuyển.

### 6.2. Conservative scanning

**Conservative GC** có thể xem một số giá trị có hình dạng giống địa chỉ trong stack/register/heap như pointer tiềm năng. Điều này giúp quản lý mã native hoặc môi trường thiếu metadata chính xác, nhưng một số số nguyên tình cờ giống địa chỉ có thể bị hiểu nhầm là tham chiếu.

Nếu collector không chắc một giá trị có phải pointer tới object hay không, nó không thể tùy tiện sửa giá trị đó thành địa chỉ mới. Vì vậy conservative collector thường khó hoặc không thể di chuyển những object có thể được tham chiếu từ vùng quét không chính xác; một số thiết kế dùng pinning hoặc chỉ thu gom không di chuyển.

### 6.3. Vì sao metadata chính xác quan trọng?

Moving GC cần làm hai việc: xác định object sống và cập nhật mọi đường truy cập tới object đó. **Biết object sống thôi chưa đủ**; collector còn phải biết chính xác các tham chiếu đang trỏ tới object. Đây là lý do precise stack maps, handle và quy tắc pointer của runtime rất quan trọng với collector có di chuyển.

## 7. Mark-compact: đánh dấu rồi nén object sống

### 7.1. Khác với copying collector

**Mark-compact** thường gồm ba ý tưởng:

1. Mark object reachable.
2. Tính vị trí đích mới để dồn object sống về một phía hoặc một vùng.
3. Di chuyển object và cập nhật tham chiếu.

Khác với semispace, mark-compact có thể nén các object sống ngay trong cùng vùng heap hoặc trong một vùng được chọn, không nhất thiết cần một to-space có kích thước bằng from-space.

~~~text
Before:
| A live | gap | B live | C dead | gap | D live | gap |

After:
| A live | B live | D live |             free             |
~~~

Vị trí các object sống được sắp xếp lại để phần trống tập trung thành một vùng liên tục.

### 7.2. Tính địa chỉ mới

Sau mark, collector có thể duyệt object theo thứ tự địa chỉ và tính vị trí đích bằng một con trỏ `destination`:

~~~text
destination = heap_start

for each live object in address order:
    destination = align_up(destination, object_alignment)
    record new_address(object) = destination
    destination += object_size(object)
~~~

Sau khi tính địa chỉ mới, collector phải cập nhật tham chiếu và di chuyển payload. Tùy thuật toán, nó có thể cần pass riêng để:

- Ghi forwarding address hoặc relocation map.
- Điều chỉnh roots và các trường reference.
- Copy object theo thứ tự an toàn.
- Cập nhật free-space boundary và metadata allocator.

### 7.3. Ưu điểm và chi phí

Ưu điểm:

- Gom external fragmentation thành vùng trống liên tục.
- Không nhất thiết phải dành hai vùng heap bằng nhau.
- Có thể nén một region hoặc generation được chọn.
- Cấp phát sau compact có thể dùng bump pointer.

Đánh đổi:

- Cần quét heap để đánh dấu và tính vị trí mới.
- Cần metadata hoặc nhiều lượt quét để cập nhật references.
- Copy object sống có thể tạo lượng memory bandwidth lớn.
- Pause time có thể dài nếu phải dừng nhiều thread và di chuyển nhiều dữ liệu.
- Object pinned hoặc không thể di chuyển có thể tạo lỗ trống còn sót lại.

## 8. Evacuation collector và region-based heap

Không phải collector nào cũng nén toàn bộ heap. Một số GC chia heap thành các **region** hoặc page/space nhỏ rồi chọn một số vùng để evacuation.

### 8.1. Vì sao chỉ di chuyển một số region?

Nếu một region có tỷ lệ object chết cao, việc copy các object sống ra khỏi đó có thể thu hồi cả region. Collector có thể ưu tiên region có:

- Tỷ lệ object sống thấp.
- Lượng garbage có thể thu hồi lớn.
- Chi phí copy dự kiến chấp nhận được.
- Vị trí phù hợp với mục tiêu cân bằng heap hoặc generation.

Sau khi evacuation thành công, region nguồn có thể được tái sử dụng như vùng trống. Region khác có thể chưa cần di chuyển.

### 8.2. So sánh semispace, mark-compact và evacuation

| Chiến lược | Phạm vi di chuyển | Cách tổ chức thường gặp | Đánh đổi chính |
|---|---|---|---|
| **Semispace copying** | Toàn bộ object sống trong vùng nguồn | Hai vùng from/to đổi vai trò | Dễ cấp phát, nhưng cần vùng đích và copy lượng live data |
| **Mark-compact** | Object sống trong vùng được nén | Mark, tính địa chỉ mới, update và move | Có thể nén tại chỗ nhưng cần nhiều lượt xử lý |
| **Region evacuation** | Object sống của một số region được chọn | Copy live objects sang region khác | Thu hồi region hiệu quả, nhưng cần đủ vùng đích và quản lý references |

Một collector thực tế có thể kết hợp các chiến lược: copying cho young generation, evacuation cho một nhóm region và compact cho vùng khác khi cần.

## 9. Generational GC và sao chép object trẻ

### 9.1. Giả thuyết về tuổi object

Nhiều workload có đặc điểm object mới tạo thường chết sớm; chỉ một phần nhỏ sống lâu. Đây là **generational hypothesis**. Collector có thể chia heap thành các vùng/generation, chẳng hạn young và old generation.

Object mới được cấp trong vùng trẻ. Khi vùng trẻ đầy, collector thu gom vùng đó và copy object còn sống sang survivor space hoặc promotion destination. Object sống qua nhiều chu kỳ có thể được promote sang vùng già.

### 9.2. Copy và promotion

~~~mermaid
flowchart TD
    A["Allocation: young generation"] --> B["Minor collection"]
    B --> C{"Object còn sống?"}
    C -->|"Không"| D["Thu hồi vùng cũ"]
    C -->|"Có, còn trẻ"| E["Copy sang survivor space"]
    C -->|"Sống lâu/đạt ngưỡng"| F["Promote sang old generation"]
    E --> G["Tiếp tục vòng đời"]
    F --> H["Old generation collector"]
~~~

Promotion không nhất thiết chỉ dựa vào số lần sống sót; runtime có thể xét tuổi, kích thước object, khả năng chứa của survivor space hoặc chính sách thích nghi.

### 9.3. Remembered set và write barrier

Nếu object ở old generation trỏ tới object ở young generation, minor collection không thể chỉ quét roots bên ngoài và young heap rồi bỏ qua toàn bộ old heap. Nó cần biết các **old-to-young references**.

Runtime có thể dùng **write barrier** khi một trường reference được ghi để ghi nhận vùng/đối tượng có thể chứa tham chiếu liên thế hệ. **Remembered set/card table** lưu thông tin giúp collector quét phần old heap liên quan thay vì quét toàn bộ.

Điều này cho phép young collection nhanh hơn, nhưng thêm chi phí ở các thao tác ghi reference và metadata.

## 10. Moving GC ảnh hưởng thế nào tới địa chỉ và object identity?

### 10.1. Địa chỉ thay đổi nhưng identity logic được giữ

Sau khi di chuyển, object có thể có địa chỉ mới nhưng vẫn là **cùng một object logic**. Các tham chiếu hợp lệ phải được cập nhật để chương trình tiếp tục quan sát cùng trạng thái, không phải một bản sao độc lập.

Một số runtime duy trì object identity bằng metadata, object header, handle hoặc các quy tắc runtime khác. Không nên dùng địa chỉ bộ nhớ làm identity ổn định nếu runtime có thể di chuyển object.

### 10.2. Hash code và metadata gắn với object

Nếu hash code được tính từ địa chỉ, việc object di chuyển có thể làm thay đổi hash và phá cấu trúc hash table. Runtime có thể:

- Lưu hash code ổn định trong object metadata.
- Dùng ID/identity hash độc lập với địa chỉ.
- Tính hash theo quy tắc không phụ thuộc vị trí.

Tương tự, lock state, type metadata, age hoặc GC flags trong object header cần được bảo toàn khi copy. Copying collector phải tuân thủ layout và quy tắc header của runtime.

### 10.3. Pointer arithmetic và interior pointers

Một số mã giữ pointer tới bên trong object, không chỉ pointer tới đầu object. Ví dụ, một buffer có con trỏ tới byte thứ 12. Nếu object di chuyển, collector phải cập nhật pointer nội bộ theo cùng offset hoặc runtime phải dùng handle/metadata để khôi phục.

Các runtime có precise GC có thể hỗ trợ interior pointer theo quy tắc cụ thể. Conservative collector hoặc mã native tùy ý tính toán pointer có thể làm moving GC khó an toàn hơn.

## 11. Pinning: giữ object ở vị trí ổn định

### 11.1. Vì sao cần pin?

Một số thành phần bên ngoài runtime cần địa chỉ ổn định:

- API native nhận raw pointer và giữ nó trong lúc thực hiện I/O.
- Thiết bị hoặc driver truy cập buffer qua địa chỉ đã đăng ký.
- FFI/API hệ điều hành yêu cầu vùng nhớ không di chuyển trong khoảng gọi.
- Mã native giữ con trỏ tới trường bên trong object managed.

Nếu GC di chuyển object trong lúc bên ngoài vẫn giữ địa chỉ cũ, mã native có thể đọc/ghi vùng nhớ sai. **Pinning** ngăn collector di chuyển object trong khoảng thời gian được bảo vệ.

### 11.2. Chi phí của pinning

Object pinned có thể tạo ra:

- Lỗ trống trong vùng heap đang được compact.
- Khó khăn khi evacuation region chứa object pinned.
- Fragmentation hoặc giảm hiệu quả nén.
- Chi phí theo dõi thời gian pin và bảo đảm unpin.
- Rủi ro object bị giữ pinned quá lâu làm giảm hiệu quả GC.

Pinning nên có phạm vi ngắn, rõ ràng và được giải phóng ngay khi API native không còn cần địa chỉ. Một số runtime có pinned heap hoặc vùng riêng để hạn chế ảnh hưởng tới heap di động.

### 11.3. Handle thay cho raw pointer

Một giải pháp khác là dùng **handle/indirection**:

~~~text
Native code giữ:
    handle = 0x42

Runtime handle table:
    handle 0x42 → current object address

Sau GC:
    object moved
    handle 0x42 → new address
~~~

Native code giữ handle ổn định; runtime cập nhật entry để trỏ tới object mới. Khi cần truy cập, mã native gọi API lấy địa chỉ tạm hoặc thao tác thông qua handle. Cách này tránh để raw pointer sống lâu hơn khoảng pin được bảo đảm.

## 12. Di chuyển object trong GC đồng thời và đa luồng

### 12.1. Stop-the-world compaction

Một cách đơn giản để bảo đảm không có thread truy cập object trong lúc di chuyển là tạm dừng các mutator threads tại safepoint. Collector thực hiện mark/copy/compact, cập nhật references rồi cho thread tiếp tục.

Ưu điểm là quy trình dễ lập luận hơn vì object graph không bị thay đổi đồng thời trong pha di chuyển. Đổi lại, pause time có thể dài nếu heap lớn hoặc lượng live data nhiều.

### 12.2. Concurrent moving collector

Collector đồng thời có thể di chuyển object trong khi ứng dụng vẫn chạy một phần thời gian. Điều này giảm pause dài nhưng làm bài toán phức tạp:

- Mutator có thể đọc tham chiếu cũ trong lúc object đang chuyển.
- Mutator có thể ghi thêm reference vào object sau khi collector đã quét.
- Object có thể bị copy trong khi một thread khác đang truy cập.
- Collector phải duy trì tính nhất quán giữa old/new address và object graph.

Các kỹ thuật như **read barrier**, **write barrier**, forwarding pointer, load barrier hoặc handshake/safepoint được dùng tùy thiết kế. Một số collector dùng trạng thái chuyển tiếp để mọi lần đọc đều có thể được điều hướng tới địa chỉ hiện tại.

### 12.3. Read barrier và write barrier

- **Read barrier:** chạy khi chương trình đọc một tham chiếu, giúp phát hiện tham chiếu tới object đã di chuyển và chuyển hướng tới địa chỉ mới nếu cần.
- **Write barrier:** chạy khi chương trình ghi một tham chiếu, giúp collector nhận biết thay đổi object graph hoặc ghi nhận quan hệ giữa các vùng/generation.

Barrier có thể là một số lệnh kiểm tra được chèn vào mã truy cập object, thao tác runtime hoặc cơ chế phần cứng hỗ trợ. Chúng tăng chi phí trên đường truy cập, nhưng cho phép collector làm việc đồng thời hoặc thu gom một phần heap.

### 12.4. Không phải mọi concurrent GC đều moving

Concurrent marking có thể chỉ đánh dấu object và không di chuyển chúng. Moving/compacting concurrently đòi hỏi cơ chế bổ sung để đảm bảo tham chiếu luôn hợp lệ. Cần phân biệt **concurrent marking**, **concurrent sweeping** và **concurrent compaction/evacuation**; chúng không phải cùng một thao tác.

## 13. Chi phí và lợi ích của việc di chuyển/nén

| Khía cạnh | Lợi ích có thể có | Chi phí/đánh đổi |
|---|---|---|
| **External fragmentation** | Gom vùng trống thành block lớn liên tục | Cần di chuyển object sống và cập nhật reference |
| **Allocation** | Bump-pointer allocation đơn giản sau khi nén | Collector phải tạo vùng đích và có thể cần thêm heap |
| **Cache locality** | Object được sắp xếp gần nhau hơn trong một số workload | Copy lớn tiêu thụ memory bandwidth; thứ tự mới chưa chắc tối ưu mọi truy cập |
| **Memory footprint** | Thu hồi vùng trống và giảm phân mảnh | Copying semispace có thể cần vùng dự phòng đáng kể |
| **Pause time** | Evacuation chọn vùng có nhiều garbage có thể thu hồi nhanh | Di chuyển nhiều live bytes có thể gây pause dài |
| **Pointer stability** | Runtime kiểm soát địa chỉ và có thể tối ưu heap | Raw pointers, FFI và native code cần handle/pinning |
| **Concurrency** | Concurrent evacuation có thể giảm pause dài | Barrier và đồng bộ làm tăng chi phí mỗi truy cập |

Di chuyển không phải lúc nào cũng cải thiện cache locality. Nếu collector copy object theo thứ tự không phù hợp với mẫu truy cập thực tế, locality có thể không đổi hoặc xấu đi. Lợi ích chắc chắn hơn của compaction là giảm external fragmentation trong vùng được nén.

## 14. Khi nào object không thể hoặc không nên di chuyển?

Một object có thể không di chuyển được trong một số trường hợp:

- Đang pinned cho một API native hoặc thiết bị.
- Có raw pointer bên ngoài heap mà collector không thể tìm và cập nhật.
- Nằm trong vùng native memory không do moving collector quản lý.
- Runtime không có metadata chính xác để xác định các tham chiếu.
- ABI hoặc API công khai yêu cầu địa chỉ ổn định.
- Object đang ở trạng thái đồng bộ đặc biệt mà thuật toán collector không hỗ trợ di chuyển tại thời điểm đó.

Collector có thể:

- Để object pinned ở vị trí cũ và nén các object khác xung quanh.
- Dành pinned object vào vùng heap riêng.
- Dùng handle hoặc indirection để thay raw pointer.
- Chọn non-moving space cho một số loại object.
- Trì hoãn evacuation tới chu kỳ sau.

Việc không di chuyển một object không có nghĩa object đó không thể được GC thu hồi. Khi object không còn được sử dụng và không còn bị pin/giữ bởi root, runtime vẫn có thể thu hồi theo quy tắc phù hợp.

## 15. Moving GC và bộ nhớ native/FFI

### 15.1. Raw pointer qua ranh giới runtime

Giả sử runtime đưa địa chỉ object managed cho thư viện native:

~~~text
managed_object = create_object()
native_call(pointer_to(managed_object))
~~~

Nếu native library giữ pointer sau khi hàm trả về, trong khi GC có thể di chuyển object, pointer có thể trở nên lỗi thời. Runtime cần một hợp đồng rõ:

- Pin object trong toàn bộ thời gian native sử dụng.
- Chỉ cho phép pointer tồn tại trong phạm vi lời gọi đồng bộ.
- Dùng handle mà native code truy cập qua API.
- Copy dữ liệu sang native buffer có ownership riêng.

### 15.2. Callback và dữ liệu giữ lâu

Một native API có thể đăng ký callback và giữ context pointer để gọi lại sau. Khi đó pin trong một lời gọi ngắn là chưa đủ; lifetime của context phải kéo dài tới khi callback được hủy hoặc hoàn tất. Có thể dùng native allocation, stable handle hoặc vùng pinned được quản lý rõ ràng.

### 15.3. Buffer và tài nguyên bên ngoài

Một số runtime cho phép tạo pinned buffer hoặc direct/native buffer để I/O tránh copy. Những buffer này có thể không thuộc heap di động thông thường, hoặc được GC quản lý qua wrapper nhưng payload nằm ở native memory. Khi giải phóng, cần đóng đúng tài nguyên native và không dựa duy nhất vào việc object wrapper trở nên unreachable.

## 16. Quan sát và chẩn đoán moving GC

Khi GC di chuyển/nén, các chỉ số hữu ích có thể gồm:

| Chỉ số | Ý nghĩa |
|---|---|
| **Live bytes** | Dung lượng object sống được giữ lại sau collection |
| **Copied/evacuated bytes** | Dung lượng payload đã được di chuyển |
| **Regions/space reclaimed** | Số vùng hoặc dung lượng được thu hồi |
| **Promotion bytes** | Dung lượng object được chuyển sang generation/space khác |
| **Pause duration** | Thời gian ứng dụng bị dừng cho các pha GC |
| **Concurrent GC CPU time** | CPU dùng cho collector trong lúc ứng dụng chạy |
| **Allocation rate** | Tốc độ tạo object mới |
| **Pinned bytes/objects** | Dung lượng hoặc số object bị giữ ở địa chỉ ổn định |
| **Fragmentation/usable free space** | Mức độ vùng trống có thể phục vụ allocation |

### 16.1. Đọc log GC

Log GC có thể cho biết:

- Lý do collection bắt đầu.
- Generation/region nào được thu gom.
- Heap trước và sau collection.
- Số byte sống, số byte copy và dung lượng thu hồi.
- Pause time và thời gian concurrent phase.
- Số object promote hoặc bị pin nếu runtime có thống kê.

Không phải runtime nào cũng cung cấp mọi chỉ số. Tên metric và cách tính khác nhau; cần đối chiếu tài liệu của collector cụ thể.

### 16.2. Dấu hiệu cần điều tra

- Pause tăng khi live set lớn: có thể lượng dữ liệu phải copy/compact tăng.
- Allocation chậm sau GC: vùng đích thiếu, fragmentation còn lại hoặc phải xin thêm heap.
- Heap tăng dù object chết nhiều: có thể nhiều object pinned, retained hoặc collector chưa thu hồi được region.
- CPU tăng dù pause ngắn: concurrent marking/evacuation hoặc barrier có thể tiêu tốn CPU nền.
- Lỗi chỉ xuất hiện khi gọi native API: cần kiểm tra raw pointer, pinning và lifetime.
- Crash khi GC chạy: có thể có reference không được cập nhật, stack map sai hoặc native pointer không hợp lệ.

### 16.3. Phân biệt compaction với paging

GC compaction di chuyển object trong heap và cập nhật references theo mô hình runtime. **Paging** của OS quản lý ánh xạ virtual page và physical frame. OS có thể chuyển trang hoặc đổi mapping mà không làm thay đổi pointer ảo của chương trình; GC có thể đổi địa chỉ object trong heap dù các trang ảo của process vẫn ở cùng vị trí.

Hai cơ chế có thể cùng hoạt động nhưng giải quyết bài toán khác nhau:

- GC quản lý vòng đời object và cấu trúc heap.
- OS quản lý địa chỉ ảo, quyền, trang vật lý và backing.

## 17. Ví dụ tổng hợp: compact một heap nhỏ

Giả sử heap có các object A, B, C, D, E. A, C và E còn reachable; B và D không còn được sử dụng:

~~~text
Before:
| A live | B dead | C live | D dead | E live | free |
~~~

Collector đánh dấu A, C, E là live. Với mark-compact, nó có thể tính vị trí đích:

~~~text
After:
| A live | C live | E live |          free          |
~~~

Các bước logic:

1. Quét roots và đánh dấu A, C, E.
2. Duyệt heap theo thứ tự để tính địa chỉ đích cho từng object sống.
3. Ghi forwarding information hoặc relocation map.
4. Cập nhật root references và các trường tham chiếu để dùng địa chỉ mới.
5. Di chuyển payload theo thứ tự an toàn.
6. Cập nhật metadata heap và đặt free pointer sau object sống cuối cùng.

Nếu root trước đó trỏ tới C cũ, sau collection nó phải trỏ tới C mới. Nếu A chứa tham chiếu tới E, trường đó cũng phải được cập nhật. Nếu bỏ qua một tham chiếu đang được dùng, chương trình có thể truy cập vùng nhớ cũ đã bị tái sử dụng.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Copying GC sao chép mọi object trong heap.” | Nó chỉ giữ/copy object còn sống theo mô hình reachability; object chết được bỏ qua. |
| “Compaction chỉ xóa object chết.” | Compaction còn di chuyển object sống và cập nhật references để gom khoảng trống. |
| “Chỉ cần copy payload là xong.” | Phải xử lý object header, roots, heap references, handles và metadata liên quan. |
| “Object đổi địa chỉ nghĩa là object identity đổi.” | Địa chỉ có thể đổi trong khi object logic vẫn là cùng object. |
| “Mọi pointer tự cập nhật sau GC.” | Chỉ các tham chiếu mà runtime/collector nhận diện và quản lý mới được cập nhật theo hợp đồng. |
| “Con trỏ native luôn an toàn khi GC di chuyển.” | Raw pointer cần pinning, handle, copy hoặc lifetime giới hạn. |
| “GC compaction giống OS paging.” | GC sắp xếp object và cập nhật reference; OS paging quản lý ánh xạ trang. |
| “Pinned object vẫn được di chuyển khi compact.” | Pinning thường yêu cầu giữ địa chỉ ổn định trong khoảng pin. |
| “Concurrent marking đồng nghĩa concurrent compaction.” | Marking và moving/compaction là các pha khác nhau, có yêu cầu đồng bộ khác nhau. |
| “Moving GC luôn nhanh hơn non-moving GC.” | Copying/compaction có chi phí copy, barrier, pause và vùng dự phòng; lựa chọn phụ thuộc workload. |
| “Heap nhỏ sau GC nghĩa RSS sẽ giảm ngay.” | Allocator/OS có thể giữ mapping và trang resident để tái sử dụng. |
| “GC có thể tự sửa mọi raw pointer trong mã native.” | Collector chỉ cập nhật được references nằm trong phạm vi nó biết hoặc được đăng ký/pin theo giao thức. |

## 19. Cách tư duy về sao chép và nén vùng nhớ

~~~text
        XÁC ĐỊNH ROOTS
              |
       TÌM OBJECT CÒN SỐNG
              |
    CHỌN OBJECT/REGION CẦN DI CHUYỂN
              |
      TÍNH ĐỊA CHỈ ĐÍCH MỚI
              |
       COPY / EVACUATE OBJECT
              |
     CẬP NHẬT ROOTS VÀ REFERENCES
              |
      THU HỒI VÙNG NGUỒN CŨ
              |
    CẤP PHÁT TỪ VÙNG TRỐNG LIÊN TỤC
~~~

Copying collector chuyển object sống sang vùng đích; mark-compact dồn object sống để gom khoảng trống; region evacuation chỉ di chuyển những vùng được chọn. Cả ba đều phải bảo toàn object graph bằng cách cập nhật tham chiếu và xử lý những địa chỉ mà runtime không thể tự do thay đổi.

Khi đánh giá một moving GC, hãy hỏi **collector xác định live object thế nào, tìm reference ở đâu, object được chuyển theo đơn vị nào, ai cập nhật địa chỉ, raw pointer được bảo vệ ra sao và chi phí copy/compact ảnh hưởng tới pause time như thế nào**. Nắm được những câu hỏi này giúp hiểu cách runtime tái tổ chức heap, giảm fragmentation và duy trì tính đúng đắn của chương trình mà không phụ thuộc vào một ngôn ngữ lập trình cụ thể.
