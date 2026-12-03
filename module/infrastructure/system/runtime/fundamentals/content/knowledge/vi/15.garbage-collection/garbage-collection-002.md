# Tập gốc, đồ thị tham chiếu và khả năng tiếp cận dữ liệu

Một đối tượng trong bộ nhớ có thể không còn được chương trình sử dụng trực tiếp, nhưng vẫn chưa được thu gom vì một đối tượng khác còn giữ tham chiếu tới nó. Ngược lại, nhiều đối tượng có thể tham chiếu vòng tròn lẫn nhau mà vẫn không còn cách nào để chương trình tiếp cận chúng. Để quyết định vùng nhớ nào còn cần thiết, bộ thu gom rác (garbage collector — GC) thường xem xét **tập gốc**, **đồ thị tham chiếu** và **khả năng tiếp cận** (reachability).

Bài thuộc chương **Thu gom rác** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung trong quá trình thực thi, không thuộc riêng một ngôn ngữ. Vì vậy, bài mô tả nguyên lý quản lý bộ nhớ có GC nói chung: đối tượng được xem là còn sống khi có đường tham chiếu mạnh từ một nguồn gốc mà runtime công nhận. Cách xác định root và loại tham chiếu cụ thể phụ thuộc thiết kế runtime.

Sau bài học, bạn có thể:

- Giải thích root set là gì và những nguồn nào có thể trở thành gốc.
- Mô hình hóa các đối tượng và tham chiếu thành một đồ thị có hướng.
- Phân biệt đối tượng reachable, unreachable và đối tượng chỉ còn được tham chiếu yếu.
- Hiểu vì sao chu trình tham chiếu không ngăn được tracing GC thu hồi một nhóm đối tượng không còn reachable.
- Mô tả cách GC lần theo đồ thị từ root set và vai trò của metadata/stack map.
- Nhận diện vì sao dữ liệu không còn hữu ích vẫn có thể bị giữ lại bởi một root ngoài ý muốn.
- Hiểu các khó khăn khi đồ thị tham chiếu thay đổi đồng thời với quá trình thu gom.

## 1. Tập gốc (root set) là gì?

**Tập gốc** (root set) là tập các tham chiếu hoặc vị trí tham chiếu mà GC xem là điểm bắt đầu để xác định những đối tượng trong vùng nhớ được quản lý còn có thể được sử dụng. Một root thường nằm ngoài heap đối tượng đang được truy vết, hoặc là một handle được runtime đăng ký để giữ đối tượng sống.

Hình dung root set như những điểm xuất phát của một hành trình: GC bắt đầu từ các điểm đó, lần theo những tham chiếu mạnh và đánh dấu những đối tượng có thể đi tới.

### 1.1. Các nguồn root thường gặp

Tùy runtime, root set có thể bao gồm:

- **Thanh ghi CPU:** các thanh ghi tại thời điểm dừng hoặc điểm kiểm tra có thể chứa tham chiếu tới đối tượng.
- **Stack của các luồng:** biến cục bộ hoặc giá trị tạm còn sống trong khung gọi hàm.
- **Biến toàn cục và dữ liệu tĩnh:** các vị trí lưu tham chiếu có vòng đời gắn với tiến trình/runtime.
- **Handle do runtime quản lý:** tham chiếu được đăng ký trong bảng handle hoặc vùng root chuyên dụng.
- **Trạng thái luồng và tác vụ:** dữ liệu của continuation, task đang chờ, callback hoặc cấu trúc lập lịch có thể giữ đối tượng.
- **Thread-local storage:** tham chiếu gắn với luồng và còn hiệu lực theo quy tắc runtime.
- **Cấu trúc nội bộ của runtime:** bảng quản lý, registry, đối tượng đang được xử lý hoặc handle pin có tham chiếu được runtime theo dõi.

Danh sách này mang tính khái quát. Một runtime có thể có thêm nguồn root riêng hoặc không sử dụng một số loại trên. Không phải mọi giá trị số nguyên nằm trong thanh ghi/stack đều là tham chiếu; GC cần cách nhận diện theo hợp đồng của môi trường.

### 1.2. Root không nhất thiết là một đối tượng trên heap

Root có thể là một vị trí lưu địa chỉ hoặc handle trỏ tới đối tượng. Ví dụ:

~~~text
Biến cục bộ trong stack ───────┐
Thanh ghi CPU ─────────────────┤
Biến toàn cục ─────────────────┼──► Đối tượng trên heap
Handle của runtime ────────────┘
~~~

Các vị trí bên trái là nguồn tham chiếu; đối tượng bên phải là node được GC quản lý. Nếu một root trỏ tới đối tượng A, GC có thể tiếp tục lần theo các tham chiếu mạnh mà A giữ tới những đối tượng khác.

### 1.3. Root set có thể thay đổi theo thời gian

Khi một hàm bắt đầu hoặc kết thúc, biến cục bộ được tạo hoặc hết thời gian sống. Khi một luồng kết thúc, stack của nó không còn là nguồn root hoạt động. Khi ứng dụng đăng ký hoặc bỏ một handle, tập root cũng thay đổi.

Vì vậy, GC cần quan sát root tại một trạng thái nhất quán. Một số runtime phối hợp dừng luồng tại safepoint; một số dùng handshake, snapshot hoặc kỹ thuật khác. Cách thực hiện phụ thuộc runtime và thuật toán GC.

## 2. Đồ thị tham chiếu là gì?

GC có thể mô hình hóa các đối tượng trong heap thành một **đồ thị có hướng** (directed graph):

- Mỗi **node** biểu diễn một đối tượng hoặc vùng dữ liệu được quản lý.
- Mỗi **edge** biểu diễn một tham chiếu từ đối tượng này tới đối tượng khác.
- Root set chứa các cạnh xuất phát từ những nguồn gốc bên ngoài tập node đang truy vết.

Nếu đối tượng A có trường tham chiếu tới B, đồ thị có cạnh A → B. Nếu B giữ tham chiếu tới C, ta có B → C.

### 2.1. Ví dụ đồ thị đơn giản

~~~mermaid
flowchart LR
    R1["Root: biến cục bộ"] --> A["Đối tượng A"]
    A --> B["Đối tượng B"]
    A --> C["Đối tượng C"]
    B --> D["Đối tượng D"]
    C --> D
~~~

Trong ví dụ này, A, B, C và D đều có thể tiếp cận từ root. D được hai đường tham chiếu khác nhau dẫn tới, nhưng chỉ cần một đường tham chiếu mạnh còn tồn tại là đủ để D reachable.

### 2.2. Một đối tượng có thể giữ nhiều tham chiếu

Một đối tượng có thể giữ tham chiếu tới nhiều đối tượng khác; nhiều đối tượng cũng có thể cùng trỏ tới một đối tượng. Đồ thị không nhất thiết là cây:

- Một node có thể có nhiều cạnh đi ra.
- Một node có thể có nhiều cạnh đi vào.
- Có thể tồn tại chu trình.
- Có thể có nhiều root cùng trỏ tới một node.

Đây là lý do GC tracing thường làm việc trên đồ thị tổng quát thay vì giả định dữ liệu luôn có cấu trúc cây.

### 2.3. Tham chiếu không phải lúc nào cũng là cạnh mạnh

Không phải mọi loại tham chiếu đều có ý nghĩa “giữ đối tượng sống”. Runtime có thể phân biệt:

- **Strong reference:** nếu reachable từ root qua loại cạnh này, đối tượng được giữ sống theo quy tắc tracing.
- **Weak reference:** cho phép quan sát đối tượng nếu nó còn sống, nhưng bản thân tham chiếu yếu không giữ đối tượng sống.
- **Special/conditional reference:** một số runtime có soft reference, ephemeron hoặc cơ chế đặc biệt với quy tắc xử lý riêng.

Khi dựng đồ thị để phân tích GC, cần xác định **loại cạnh nào được tính trong quá trình truy vết mạnh**. Nếu coi mọi cạnh là mạnh, ta có thể kết luận sai rằng đối tượng luôn còn sống.

## 3. Reachability: khả năng tiếp cận từ root

Một đối tượng được xem là **reachable** nếu tồn tại ít nhất một đường đi từ một root tới đối tượng đó, chỉ đi qua các tham chiếu mà thuật toán GC đang xem là giữ sống.

Nếu không tồn tại đường đi như vậy, đối tượng là **unreachable** theo góc nhìn của phép truy vết. Với tracing GC, đối tượng unreachable có thể được xem là ứng viên thu hồi, sau khi các quy tắc đặc biệt như finalization hoặc weak-reference processing được áp dụng.

### 3.1. Reachable không có nghĩa đang được dùng ngay

Một đối tượng có thể reachable dù chương trình không truy cập nó trong thời gian dài. Chỉ cần một root hoặc một đối tượng reachable khác còn giữ tham chiếu mạnh tới nó, GC vẫn phải xem nó là còn sống.

Ví dụ:

~~~text
Biến toàn cục "cache"
        │
        ▼
Đối tượng Cache
        │
        ├──► Mục dữ liệu A
        ├──► Mục dữ liệu B
        └──► Mục dữ liệu C
~~~

Nếu ứng dụng không còn cần mục B nhưng cache vẫn giữ tham chiếu mạnh tới B, B vẫn reachable. GC không thể tự suy luận rằng “người dùng đã không mở mục này trong một giờ nên hãy xóa nó”. Chính sách loại bỏ cache phải do ứng dụng hoặc thành phần quản lý cache thực hiện.

### 3.2. Unreachable không nhất thiết được thu hồi ngay lập tức

Khi một đối tượng trở thành unreachable, nó không nhất thiết bị giải phóng ngay trong cùng thao tác làm mất tham chiếu. GC có thể chỉ kiểm tra reachability ở chu kỳ sau hoặc theo lịch kích hoạt của runtime.

Thời điểm thu hồi còn phụ thuộc:

- Chính sách kích hoạt GC.
- Loại heap và thế hệ đối tượng.
- Áp lực bộ nhớ.
- Chiến lược concurrent/incremental collection.
- Quy tắc finalization hoặc xử lý tham chiếu yếu.

Do đó, chương trình không nên dựa vào việc đối tượng unreachable sẽ được thu hồi ngay ở lệnh kế tiếp.

### 3.3. Reachability là tiêu chí kỹ thuật, không phải ý nghĩa nghiệp vụ

GC trả lời câu hỏi: **runtime còn có đường tham chiếu giữ sống đối tượng không?** GC không trả lời trực tiếp:

- Người dùng còn cần dữ liệu đó không?
- Cache có nên loại bỏ mục này không?
- Kết nối mạng đã nên đóng chưa?
- Giao dịch nghiệp vụ đã hoàn tất chưa?
- Một tệp tạm có thể xóa chưa?

Những quyết định này thuộc logic ứng dụng và quản lý tài nguyên. Một đối tượng không còn hữu ích nhưng vẫn reachable có thể tạo ra memory leak ở góc nhìn ứng dụng, dù GC hoạt động đúng.

## 4. Thuật toán lần theo đồ thị từ root

Một tracing GC thường bắt đầu từ root set và duyệt theo các cạnh mạnh. Khi gặp một đối tượng chưa được đánh dấu, GC đánh dấu nó rồi đưa vào danh sách cần quét. Quá trình tiếp tục cho tới khi không còn đối tượng reachable nào chưa được xử lý.

### 4.1. Các bước khái niệm

1. Xác định root set theo trạng thái nhất quán mà runtime yêu cầu.
2. Đưa các đối tượng được root tham chiếu mạnh vào tập cần xử lý.
3. Lấy một đối tượng ra khỏi tập, đọc các tham chiếu mạnh mà nó giữ.
4. Đánh dấu và thêm những đối tượng chưa được thăm vào tập cần xử lý.
5. Lặp lại đến khi tập xử lý rỗng.
6. Những đối tượng không được đánh dấu có thể được xử lý như unreachable theo chính sách GC.

~~~mermaid
flowchart TD
    A["Bắt đầu chu kỳ tracing"] --> B["Thu thập root set"]
    B --> C["Đánh dấu đối tượng được root trỏ tới"]
    C --> D["Đưa đối tượng vào worklist"]
    D --> E{"Worklist còn node?"}
    E -- "Có" --> F["Lấy một node và duyệt strong references"]
    F --> G["Đánh dấu node đích chưa thăm"]
    G --> D
    E -- "Không" --> H["Các node chưa đánh dấu là unreachable"]
    H --> I["Sweep / reclaim theo chính sách GC"]
~~~

### 4.2. Mã giả mark/tracing

Mã giả sau minh họa một cách duyệt đồ thị:

~~~text
mark_from_roots(roots):
    worklist = empty_stack()

    for root in roots:
        for object in strong_targets(root):
            if not object.marked:
                object.marked = true
                worklist.push(object)

    while not worklist.empty():
        current = worklist.pop()

        for target in strong_references(current):
            if not target.marked:
                target.marked = true
                worklist.push(target)

    return all_objects_with_marked_state()
~~~

Đây là mã giả độc lập với ngôn ngữ. Triển khai thực tế có thể dùng stack, queue, bitmap, pointer reversal hoặc cấu trúc khác; cũng cần xử lý đồng bộ khi nhiều worker cùng đánh dấu. strong_targets và strong_references chỉ trả về cạnh được tính là giữ sống theo quy tắc của runtime.

### 4.3. Độ phức tạp trực quan

Nếu mỗi node và cạnh reachable được xét một số lần hữu hạn, quá trình tracing cơ bản có chi phí tỷ lệ với số node và cạnh cần duyệt, thường được mô tả là \(O(V + E)\) cho phần đồ thị được quét, với:

- \(V\): số node/đối tượng được xét.
- \(E\): số cạnh/tham chiếu được xét.

Đây là mô hình độ phức tạp của phép duyệt đồ thị. Tổng thời gian GC còn bao gồm dừng luồng, quét root, đồng bộ, xử lý finalization, sweep/compact và các chi phí nền tảng khác.

## 5. Đối tượng unreachable và chu trình tham chiếu

Một câu hỏi quan trọng là: nếu hai đối tượng tham chiếu lẫn nhau, GC có thể thu hồi chúng không?

### 5.1. Chu trình vẫn reachable

~~~mermaid
flowchart LR
    R["Root"] --> A["A"]
    A --> B["B"]
    B --> C["C"]
    C --> A
~~~

Trong đồ thị này, A, B và C tạo thành một chu trình, nhưng root vẫn có đường đi tới A, rồi tới B và C. Cả ba đối tượng đều reachable nên tracing GC phải giữ chúng sống.

### 5.2. Chu trình không còn root

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
    R["Root set"] -. "Không có cạnh tới chu trình" .-> X["Các đối tượng khác"]
~~~

Nếu không có bất kỳ đường tham chiếu mạnh nào từ root tới A, B hoặc C, cả chu trình đều unreachable. Tracing GC có thể thu hồi toàn bộ nhóm đối tượng này, dù chúng vẫn tham chiếu lẫn nhau.

### 5.3. Vì sao reference counting gặp khó với chu trình?

Trong reference counting đơn giản, mỗi đối tượng theo dõi số tham chiếu tới nó. Một chu trình A → B → C → A có thể khiến mỗi đối tượng vẫn có số tham chiếu nội bộ lớn hơn 0, dù không có root nào còn đi tới nhóm.

Do đó, reference counting thuần túy không tự thu hồi được mọi chu trình. Một số runtime kết hợp reference counting với cycle detector, tracing GC hoặc cơ chế khác. Đây là khác biệt quan trọng giữa **đếm số tham chiếu trực tiếp** và **xác định reachability từ root**.

## 6. Tham chiếu mạnh, tham chiếu yếu và các loại cạnh đặc biệt

Reachability cần được hiểu theo loại tham chiếu mà GC công nhận. Nếu một đối tượng chỉ còn được giữ bởi weak reference, nó thường không được xem là reachable qua đường mạnh.

### 6.1. Strong reference

Strong reference là cạnh giữ đối tượng sống theo quy tắc truy vết. Nếu root trỏ mạnh tới A, A trỏ mạnh tới B và B trỏ mạnh tới C, cả ba có thể reachable.

~~~text
Root ──strong──► A ──strong──► B ──strong──► C
~~~

### 6.2. Weak reference

Weak reference cho phép một thành phần quan sát đối tượng mà không ngăn GC thu hồi nó. Nếu chỉ còn weak reference trỏ tới đối tượng và không còn đường strong nào từ root, GC có thể thu hồi đối tượng; weak reference sau đó được xử lý theo hợp đồng runtime, chẳng hạn được xóa hoặc trở thành rỗng.

~~~mermaid
flowchart LR
    R["Root"] --> A["Đối tượng A"]
    A -. "weak reference" .-> B["Đối tượng B"]
~~~

Trong ví dụ, A không giữ B sống qua cạnh yếu. Nếu B không có đường strong nào khác từ root, B có thể trở thành unreachable.

Weak reference hữu ích cho cache, registry hoặc cấu trúc phụ trợ không nên kéo dài vòng đời đối tượng. Tuy nhiên, khi sử dụng, chương trình phải kiểm tra đối tượng còn tồn tại trước khi thao tác; không được giả định weak reference luôn trỏ tới một đối tượng hợp lệ.

### 6.3. Soft reference và các cơ chế đặc biệt

Một số runtime có loại tham chiếu mềm (soft reference) hoặc cơ chế tham chiếu có điều kiện. Chính sách có thể cho phép giữ đối tượng lâu hơn weak reference thông thường, nhưng quyết định thu hồi phụ thuộc runtime và áp lực bộ nhớ.

Không nên coi soft reference là một hợp đồng cache có TTL hoặc giới hạn dung lượng. Nếu ứng dụng cần cache có chính sách rõ ràng, nên tự quản lý kích thước, thời hạn và eviction.

### 6.4. Ephemeron

Một số runtime hỗ trợ **ephemeron** để xử lý quan hệ key/value mà giá trị có thể tham chiếu ngược tới key. Với cấu trúc dạng weak-key map thông thường, việc xác định value có làm key sống lại hay không có thể gây vòng phụ thuộc. Ephemeron cung cấp quy tắc xử lý đặc biệt để giá trị chỉ được xem là giữ sống theo điều kiện key đã reachable độc lập.

Đây là cơ chế nâng cao và không có trong mọi runtime. Khi làm việc với weak-key collection hoặc cache gắn vòng đời với key, cần hiểu semantics cụ thể của nền tảng.

## 7. Runtime xác định root chính xác như thế nào?

GC cần phân biệt tham chiếu thật với dữ liệu thường. Một số runtime có metadata chính xác; một số môi trường dùng cách quét bảo thủ hơn.

### 7.1. Precise root scanning

Trong **precise GC**, runtime có thông tin để biết vị trí nào trên stack, thanh ghi hoặc cấu trúc quản lý chứa tham chiếu được theo dõi. Metadata có thể được tạo bởi compiler hoặc runtime.

Thông tin này giúp:

- Không coi mọi số nguyên giống địa chỉ là tham chiếu.
- Biết vị trí cần quét và có thể cập nhật khi đối tượng di chuyển.
- Xác định những giá trị tạm còn sống tại safepoint.

Một số runtime dùng stack map hoặc metadata tương đương. Cơ chế này liên hệ với safepoint: luồng phải ở trạng thái mà runtime có thể diễn giải stack/register đúng cách.

### 7.2. Conservative scanning

Trong **conservative GC**, runtime có thể quét các vùng bộ nhớ và xem một giá trị có hình dạng giống địa chỉ hợp lệ là ứng viên tham chiếu. Cách này có thể hỗ trợ mã không cung cấp metadata chính xác, nhưng có rủi ro giữ lại đối tượng không cần thiết.

Ví dụ một số nguyên tình cờ có giá trị nằm trong vùng địa chỉ của heap có thể bị hiểu nhầm là con trỏ. Khi đó, đối tượng bị giữ sống lâu hơn dù chương trình không thực sự tham chiếu tới nó.

Đây thường là **false retention** hơn là thu hồi nhầm đối tượng. Chi tiết phụ thuộc thuật toán và cách quét.

### 7.3. Thanh ghi và safepoint

Tham chiếu có thể đang nằm trong thanh ghi CPU chứ không nằm trên stack. Nếu GC di chuyển đối tượng, runtime phải biết vị trí tham chiếu để cập nhật hoặc có cách bảo đảm giá trị được khôi phục đúng.

Một số runtime phối hợp luồng tới safepoint, lưu trạng thái cần thiết và dùng metadata để xác định root. Runtime khác có thể dùng handshake hoặc kỹ thuật tương đương. Không phải mọi GC đều có cùng giao thức, nhưng **trạng thái root phải được quan sát nhất quán**.

## 8. Đồ thị thay đổi trong khi chương trình vẫn chạy

Nếu ứng dụng tiếp tục tạo, xóa hoặc thay đổi tham chiếu trong lúc GC đang truy vết, đồ thị không còn đứng yên. Đây là thách thức của concurrent hoặc incremental GC.

### 8.1. Mutator là gì?

Trong thuật ngữ GC, **mutator** là phần chương trình ứng dụng đang thay đổi trạng thái đối tượng. GC là thành phần quan sát/truy vết và thu hồi. Hai bên có thể chạy tuần tự hoặc đồng thời tùy thuật toán.

Nếu GC đang quét A trong khi mutator đổi tham chiếu từ A sang B, runtime phải bảo đảm GC không bỏ sót một đối tượng cần giữ sống.

### 8.2. Stop-the-world tracing

Một cách đơn giản về mặt khái niệm là tạm dừng các luồng mutator trong một khoảng, chụp root và truy vết đồ thị khi không có thay đổi ứng dụng. Điều này giúp thuật toán dễ bảo đảm tính nhất quán, nhưng có thể tạo khoảng dừng đáng kể nếu heap lớn.

Không phải mọi GC đều dừng toàn bộ ứng dụng cho toàn bộ chu kỳ. Một số chỉ dừng ở những pha ngắn.

### 8.3. Concurrent/incremental tracing

Một số GC cho mutator tiếp tục chạy trong khi GC truy vết. Khi đó, runtime có thể dùng **write barrier** hoặc **read barrier** để ghi nhận các thay đổi tham chiếu và bảo đảm đối tượng cần thiết không bị bỏ sót.

Ví dụ khái niệm:

~~~text
GC đang quét đồ thị
        │
        ▼
Mutator ghi thay đổi một tham chiếu
        │
        ▼
Barrier ghi nhận cạnh/đối tượng liên quan
        │
        ▼
GC xử lý thông tin thay đổi để duy trì bất biến thuật toán
~~~

Write barrier không phải một thuật toán duy nhất. Có nhiều chiến lược như snapshot-at-the-beginning, incremental update hoặc remembered set; mỗi chiến lược duy trì bất biến khác nhau.

### 8.4. Vì sao không thể chỉ quét một lần rồi kết luận?

Nếu GC quét A, rồi mutator tạo thêm tham chiếu mạnh từ A tới B sau khi A đã được quét, GC có thể không thấy B nếu không có cơ chế ghi nhận thay đổi. Nếu B bị thu hồi trong khi chương trình vẫn cần nó, tính đúng đắn bị phá vỡ.

Do đó, thuật toán concurrent phải quy định:

- Tham chiếu thay đổi được quan sát khi nào?
- Đối tượng mới tạo được đánh dấu ra sao?
- Các cạnh bị xóa có cần được ghi nhận không?
- Khi nào cần một pha đồng bộ cuối?
- Khi nào có thể kết luận tập reachable đã ổn định?

## 9. Root set, thế hệ GC và remembered set

Một số GC chia heap thành các vùng hoặc thế hệ dựa trên tuổi đối tượng. Ví dụ, đối tượng mới có thể được đặt ở vùng trẻ; đối tượng sống lâu được chuyển sang vùng già.

### 9.1. Thu gom thế hệ

Giả thuyết thường dùng trong generational GC là nhiều đối tượng có vòng đời ngắn. Vì vậy, GC có thể thu gom vùng trẻ thường xuyên hơn, tránh quét toàn bộ heap trong mọi chu kỳ.

Nhưng nếu đối tượng ở vùng già giữ tham chiếu tới đối tượng trẻ, chỉ quét root bên ngoài vùng trẻ là chưa đủ. GC cần biết các tham chiếu từ vùng già vào vùng đang thu gom.

### 9.2. Remembered set và card table

**Remembered set** ghi nhận những vùng hoặc vị trí có thể chứa tham chiếu từ khu vực không được quét tới khu vực đang thu gom. Một số triển khai dùng card table hoặc write barrier để theo dõi thay đổi.

~~~mermaid
flowchart LR
    R["Root set"] --> Y["Đối tượng trẻ"]
    O["Đối tượng già"] --> Y
    O -. "Được ghi nhận trong remembered set" .-> RS["Remembered set"]
    RS --> Y
~~~

Sơ đồ minh họa rằng root set không phải nguồn duy nhất có thể dẫn tới đối tượng trẻ khi GC chỉ thu gom một vùng. Các tham chiếu từ vùng già cũng cần được tính theo cơ chế của collector.

### 9.3. Remembered set không thay thế root set

Root set mô tả điểm xuất phát từ các nguồn bên ngoài heap/miền đang truy vết. Remembered set giúp ghi nhận những cạnh đi qua ranh giới vùng hoặc thế hệ mà thuật toán không quét toàn bộ. Chúng phục vụ các mục đích liên quan nhưng không đồng nghĩa.

## 10. Đối tượng bị giữ sống ngoài ý muốn

Một đối tượng có thể không còn hữu ích với ứng dụng nhưng vẫn reachable do một tham chiếu còn sót. Đây là nguyên nhân phổ biến của memory retention và một số dạng memory leak trong môi trường có GC.

### 10.1. Cache không có giới hạn

Một cache toàn cục giữ tất cả mục đã từng đọc. Mỗi mục vẫn reachable từ root cache, kể cả khi không còn được dùng.

Giải pháp có thể gồm:

- Giới hạn số mục hoặc dung lượng.
- TTL hoặc chính sách eviction.
- Weak reference khi semantics phù hợp.
- Xóa mục khi phiên/người dùng kết thúc.
- Theo dõi kích thước cache và hit ratio.

Weak reference không thay thế chính sách cache nếu cần giới hạn dung lượng hoặc thời hạn rõ ràng.

### 10.2. Listener, callback và đăng ký sự kiện

Một registry toàn cục có thể giữ callback; callback giữ đối tượng giao diện hoặc phiên; đối tượng đó giữ tiếp nhiều dữ liệu. Nếu không hủy đăng ký khi thành phần kết thúc, toàn bộ đồ thị vẫn reachable.

~~~mermaid
flowchart TD
    R["Root: event registry"] --> L["Listener"]
    L --> C["Callback / closure"]
    C --> UI["Đối tượng giao diện"]
    UI --> D["Dữ liệu phiên"]
~~~

Khi màn hình hoặc phiên đã đóng, cần bỏ listener hoặc xóa tham chiếu trong registry. Nếu không, GC không thể biết rằng nhóm đối tượng không còn cần thiết.

### 10.3. Luồng, task và continuation còn giữ dữ liệu

Một task đang chờ, continuation hoặc callback có thể giữ tham chiếu tới nhiều đối tượng. Nếu task bị quên trong hàng đợi hoặc không bao giờ hoàn tất, đồ thị của nó vẫn reachable từ scheduler/registry.

Cần kiểm tra:

- Tác vụ có bị mắc kẹt trong hàng đợi không?
- Callback có được gỡ khi hủy không?
- Timeout có giải phóng tham chiếu không?
- Thread-local có giữ dữ liệu sau khi công việc kết thúc không?
- Future/promise đã hoàn tất nhưng vẫn được giữ trong registry không?

### 10.4. Đồ thị cha giữ con

Một đối tượng gốc có thể giữ một collection lớn; một đối tượng con giữ nhiều đối tượng khác. Chỉ cần root vẫn trỏ tới collection, toàn bộ nhánh reachable có thể tiếp tục sống.

Khi điều tra, nên lần ngược từ một đối tượng bị giữ tới **đường tham chiếu mạnh dẫn về root**. Đối tượng trực tiếp có thể không phải nơi gây lỗi; nguồn giữ tham chiếu ở xa hơn mới là nguyên nhân.

## 11. Reachability và tài nguyên ngoài heap

GC quản lý các đối tượng/vùng nhớ thuộc phạm vi heap mà runtime hỗ trợ. Nhưng ứng dụng còn sử dụng nhiều tài nguyên khác:

- Tệp và socket.
- Kết nối cơ sở dữ liệu.
- Khóa hoặc giao dịch.
- Bộ nhớ native ngoài heap do ứng dụng/runtime tự quản lý hoặc theo dõi qua wrapper.
- Handle thiết bị hoặc tài nguyên hệ điều hành.

Một đối tượng wrapper có thể unreachable và được GC thu hồi, nhưng việc đóng tài nguyên bên ngoài không nhất thiết xảy ra đúng lúc hoặc tự động. Điều này phụ thuộc finalizer, cleaner hoặc cơ chế riêng của runtime; không nên dựa vào GC để giải phóng tài nguyên cần đóng đúng thời điểm.

### 11.1. Tách vòng đời đối tượng và vòng đời tài nguyên

Ví dụ, một đối tượng giữ socket:

~~~text
Root → Đối tượng kết nối → Socket/handle hệ điều hành
~~~

Khi đối tượng kết nối không còn reachable, GC có thể thu hồi bộ nhớ đối tượng. Nhưng socket cần được đóng theo API và chính sách của ứng dụng. Nếu chờ GC mới đóng, số kết nối có thể vượt giới hạn trước khi chu kỳ thu gom xảy ra.

### 11.2. Finalization không phải cơ chế quản lý tài nguyên chính

Một số runtime có finalizer hoặc callback được gọi khi đối tượng sắp được thu hồi. Thời điểm thực thi có thể không xác định, thứ tự giữa các đối tượng có thể khó dự đoán, và finalizer có thể làm phức tạp reachability nếu giữ lại đối tượng.

Với tài nguyên cần giải phóng kịp thời, nên dùng cơ chế đóng/giải phóng tường minh, scope hoặc owner rõ ràng theo API. GC nên được xem là cơ chế thu hồi bộ nhớ, không phải bộ quản lý mọi tài nguyên.

## 12. Các chiến lược GC và cách chúng sử dụng reachability

Reachability là nền tảng của nhiều tracing collector, nhưng bước xử lý sau khi đánh dấu có thể khác nhau.

| Chiến lược | Cách sử dụng thông tin reachability | Đặc điểm khái quát |
|---|---|---|
| **Mark-sweep** | Đánh dấu đối tượng reachable, quét vùng heap và thu hồi đối tượng chưa đánh dấu | Có thể để lại khoảng trống rời rạc |
| **Mark-compact** | Đánh dấu rồi di chuyển/compact đối tượng còn sống | Giảm phân mảnh, cần cập nhật tham chiếu |
| **Copying collector** | Sao chép đối tượng reachable sang vùng đích, bỏ vùng cũ | Có thể cấp phát nhanh trong vùng mới, cần không gian dự phòng |
| **Generational collector** | Truy vết vùng đang thu gom cùng root/remembered set phù hợp | Tận dụng giả thuyết nhiều đối tượng sống ngắn |
| **Concurrent/incremental collector** | Truy vết từng phần hoặc đồng thời, dùng barrier để theo dõi thay đổi | Giảm một số khoảng dừng nhưng tăng độ phức tạp |

Không phải tất cả collector đều có cùng bước mark/sweep, nhưng các thuật toán tracing cần bảo đảm không bỏ sót đối tượng còn sống theo quy tắc tham chiếu của chúng.

## 13. Cách đọc đồ thị tham chiếu khi điều tra memory leak

Một heap snapshot hoặc công cụ phân tích có thể hiển thị đường giữ tham chiếu (retaining path) từ root tới đối tượng. Đây là cách hữu ích để tìm nguồn giữ dữ liệu.

### 13.1. Đọc retaining path

Ví dụ:

~~~text
Root: GlobalRegistry
    └── Map
         └── Session-42
              └── Callback
                   └── LargeBuffer (64 MiB)
~~~

Nếu LargeBuffer không còn cần thiết, câu hỏi không chỉ là “vì sao GC chưa chạy?” mà là “vì sao GlobalRegistry vẫn giữ Session-42 và callback?”. Có thể cần xóa entry hoặc unregister callback khi phiên kết thúc.

### 13.2. Dominator và retained size

Một số công cụ dùng khái niệm **dominator**: node A chi phối node B nếu mọi đường đi từ root tới B đều đi qua A. Nếu loại bỏ tham chiếu giữ A và không còn đường nào khác, B cùng các node phụ thuộc có thể trở thành unreachable.

**Retained size** ước lượng lượng bộ nhớ có thể được giải phóng nếu một node và những node chỉ được giữ thông qua nó không còn reachable. Cách tính cụ thể phụ thuộc công cụ và mô hình heap.

Dominator/retained size giúp ưu tiên nguồn giữ lớn, nhưng không tự chứng minh đối tượng đó là lỗi. Một cache lớn có thể là chủ đích; cần đối chiếu với yêu cầu nghiệp vụ và chính sách giới hạn.

### 13.3. Quy trình điều tra

1. Xác định loại đối tượng hoặc vùng nhớ đang tăng.
2. Chụp heap snapshot ở thời điểm có thể so sánh.
3. Xem số lượng instance, shallow size và retained size.
4. Tìm retaining path từ root tới các đối tượng đáng chú ý.
5. Xác định tham chiếu nào không còn cần thiết và vì sao nó vẫn được giữ.
6. Sửa vòng đời cache/listener/task/registry hoặc handle.
7. Đo lại sau cùng một workload và kiểm tra xu hướng bộ nhớ qua nhiều chu kỳ.

Không nên xóa tham chiếu chỉ để giảm số đo nếu ứng dụng vẫn cần dữ liệu đó. Phải bảo đảm thay đổi không làm hỏng logic hoặc tạo lỗi truy cập đối tượng đã hết vòng đời.

## 14. Ví dụ tổng hợp: hai nhóm đối tượng và một root ngoài ý muốn

Giả sử một dịch vụ có root toàn cục là SessionRegistry. Registry giữ các phiên đang hoạt động. Mỗi phiên giữ callback; callback giữ một bộ đệm dữ liệu.

~~~mermaid
flowchart TD
    R["Root: SessionRegistry"] --> S1["Session A"]
    R --> S2["Session B"]
    S1 --> C1["Callback A"]
    C1 --> B1["Buffer A"]
    S2 --> C2["Callback B"]
    C2 --> B2["Buffer B"]
    B2 --> X["Metadata B"]
~~~

Khi Session A kết thúc, ứng dụng xóa nó khỏi registry và hủy callback. Nếu không còn root hoặc đường strong nào khác, Session A, Callback A và Buffer A có thể trở thành unreachable.

Nếu Session B kết thúc nhưng registry quên xóa entry, toàn bộ nhánh B vẫn reachable. GC tiếp tục giữ Buffer B và Metadata B. Từ góc nhìn GC, hành vi này đúng; lỗi nằm ở vòng đời tham chiếu của ứng dụng.

### 14.1. Các câu hỏi kiểm tra

**Câu 1.** A và B tham chiếu lẫn nhau nhưng không có root nào trỏ tới chúng. Tracing GC có thể thu hồi cả hai không?

Có. Chu trình không tự giữ sống đối tượng nếu không có đường strong từ root tới chu trình.

**Câu 2.** Một đối tượng chỉ còn weak reference. Nó có chắc chắn được thu hồi ngay không?

Không. Nó không được giữ sống bởi weak reference, nhưng thời điểm GC chạy và xử lý weak reference phụ thuộc runtime.

**Câu 3.** Một cache giữ đối tượng mà ứng dụng không còn dùng. Đây có phải GC bug?

Không nhất thiết. Nếu cache còn tham chiếu mạnh từ root, đối tượng vẫn reachable. Cần xem chính sách eviction hoặc việc xóa entry.

**Câu 4.** GC đã thu hồi wrapper của socket. Có thể giả định socket đã đóng?

Không. Vòng đời tài nguyên hệ điều hành cần cơ chế đóng tường minh theo hợp đồng.

**Câu 5.** Vì sao một số nguyên tình cờ giống địa chỉ có thể làm đối tượng không được thu hồi trong conservative GC?

Vì collector có thể coi giá trị đó là tham chiếu ứng viên và giữ đối tượng để tránh thu hồi nhầm.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Đối tượng không còn được dùng thì GC tự biết và xóa.” | GC thường dựa trên reachability từ root, không hiểu ý nghĩa nghiệp vụ. |
| “Root set chỉ gồm biến toàn cục.” | Root có thể đến từ stack, thanh ghi, handle, task, thread-local và cấu trúc runtime. |
| “Đồ thị đối tượng luôn là cây.” | Có thể có nhiều cạnh vào/ra, nhiều root và chu trình. |
| “Hai đối tượng tham chiếu vòng nhau sẽ không bao giờ được GC.” | Tracing GC có thể thu hồi chu trình nếu không có đường strong từ root. |
| “Weak reference giữ đối tượng sống như strong reference.” | Weak reference không giữ đối tượng sống theo quy tắc weak-reference thông thường. |
| “Unreachable nghĩa là được giải phóng ngay.” | Thời điểm thu gom phụ thuộc lịch và chính sách GC. |
| “GC chỉ cần quét heap là đủ.” | GC còn cần xác định root và xử lý thay đổi đồ thị, đặc biệt trong collector đồng thời/thế hệ. |
| “Một heap snapshot cho biết chính xác đối tượng nào là lỗi.” | Snapshot cho thấy cấu trúc giữ tham chiếu; cần đối chiếu với ý nghĩa và vòng đời ứng dụng. |
| “GC đóng tệp và socket ngay khi wrapper unreachable.” | Thu hồi bộ nhớ và đóng tài nguyên ngoài heap là hai việc khác nhau. |
| “Một root còn tồn tại nghĩa là đối tượng vẫn hữu ích.” | Reachable là trạng thái kỹ thuật; ứng dụng có thể vô tình giữ dữ liệu không còn cần. |

## 16. Ghi nhớ và áp dụng

Khi muốn hiểu vì sao một đối tượng còn sống hoặc bị thu hồi, hãy lần lượt hỏi:

1. **Root set gồm những gì?** Stack, thanh ghi, biến toàn cục, handle, task, thread-local hay registry nào đang giữ tham chiếu?
2. **Đường tham chiếu nào được tính là strong?** Có weak reference hoặc cơ chế đặc biệt cần xử lý riêng không?
3. **Có đường đi từ root tới đối tượng không?** Nếu có, đối tượng reachable; nếu không, nó có thể trở thành ứng viên thu hồi.
4. **Đồ thị có thay đổi đồng thời không?** Runtime dùng safepoint, barrier, remembered set hoặc snapshot nào để giữ tính nhất quán?
5. **Đối tượng còn reachable vì lý do nghiệp vụ nào?** Cache, callback, listener, task hay registry có cần xóa tham chiếu không?

**Root set** xác định điểm xuất phát; **đồ thị tham chiếu** mô tả quan hệ giữa các đối tượng; **reachability** cho biết đối tượng nào còn có đường strong từ root. Tracing GC dựa vào ba khái niệm này để nhận diện đối tượng còn sống, kể cả khi có chu trình, và tìm những đối tượng không còn được giữ.

Trong **RUNTIME_FUNDAMENTALS**, hiểu đúng reachability giúp phân biệt hoạt động bình thường của GC với việc ứng dụng giữ dữ liệu ngoài ý muốn. Nó cũng làm rõ giới hạn của GC: runtime có thể thu hồi bộ nhớ không còn reachable, nhưng ứng dụng vẫn phải quản lý vòng đời cache, callback, tác vụ và tài nguyên bên ngoài một cách có chủ đích — độc lập với ngôn ngữ lập trình.
