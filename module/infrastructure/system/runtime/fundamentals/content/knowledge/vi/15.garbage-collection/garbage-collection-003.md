# Đánh dấu, quét và xác định vùng có thể thu hồi

## 1. Vì sao cần xác định vùng nhớ còn sống?

Trong lúc chạy, chương trình tạo ra nhiều đối tượng và vùng dữ liệu. Có vùng vẫn cần thiết vì chương trình còn có thể truy cập; có vùng đã hết vai trò nhưng không còn được giải phóng tường minh. Nếu chỉ cấp phát mà không thu hồi, bộ nhớ sẽ tăng dần cho đến khi hệ thống thiếu tài nguyên.

**Garbage collection (GC, thu gom rác)** là cơ chế tự động hoặc bán tự động xác định những đối tượng không còn được chương trình sử dụng theo một mô hình quản lý nhất định, rồi thu hồi vùng lưu trữ tương ứng. Một họ cơ chế phổ biến là **tracing garbage collection**: bắt đầu từ các tham chiếu gốc (roots), lần theo những tham chiếu tới đối tượng khác để tìm vùng còn có thể truy cập. Các đối tượng không được đánh dấu là còn sống có thể được thu hồi.

Bài thuộc chương **Thu gom rác** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. GC có thể nằm trong runtime, môi trường ứng dụng, hệ điều hành hoặc một bộ quản lý bộ nhớ chuyên dụng; không phải mọi chương trình hay mọi vùng nhớ đều được quản lý bằng GC.

Sau bài này, người học có thể:

- Giải thích vì sao GC phải bắt đầu từ roots và theo dấu đồ thị tham chiếu.
- Phân biệt đối tượng reachable, unreachable và đối tượng đang chờ xử lý đặc biệt.
- Mô tả hai giai đoạn mark và sweep.
- Hiểu cách GC lưu dấu đánh dấu, duyệt worklist và xử lý chu trình tham chiếu.
- Phân biệt tham chiếu mạnh, tham chiếu yếu và các cơ chế tương tự.
- Giải thích fragmentation trong mark-sweep và vai trò của compaction.
- Hiểu những vấn đề khi đánh dấu tăng dần hoặc đồng thời với chương trình.
- Nhận diện giới hạn của GC đối với native memory, tài nguyên ngoài bộ nhớ và dữ liệu không được GC quản lý.

## 2. GC dựa trên khả năng truy cập

Tracing GC thường dựa trên nguyên tắc **có thể truy cập (reachability)**. Một đối tượng được xem là còn sống nếu chương trình có thể đi tới nó bằng một chuỗi tham chiếu bắt đầu từ một tập điểm gốc được runtime công nhận.

Ví dụ, biến đang được sử dụng trỏ tới đối tượng A; A trỏ tới B; B trỏ tới C. Khi A còn được truy cập từ root, cả B và C cũng có thể được truy cập thông qua chuỗi tham chiếu đó. Nếu không còn đường đi nào từ bất kỳ root hợp lệ nào tới một đối tượng, đối tượng đó có thể trở thành ứng viên thu hồi.

~~~mermaid
flowchart TD
    R["Roots"]
    A["Đối tượng A"]
    B["Đối tượng B"]
    C["Đối tượng C"]
    D["Đối tượng D"]
    E["Đối tượng E"]
    R --> A
    A --> B
    B --> C
    R --> D
    E -.->|"không có đường từ root"| X["Không reachable"]
~~~

Trong sơ đồ, A, B, C và D reachable từ roots; E không có đường đi từ root nên có thể được thu hồi nếu không có quy tắc đặc biệt khác áp dụng. Một đối tượng không cần được truy cập thường xuyên mới được coi là reachable: chỉ cần còn đường tham chiếu mạnh hợp lệ theo mô hình GC.

**Reachable không có nghĩa là chắc chắn sẽ được dùng lại.** Một đối tượng có thể reachable nhưng chương trình không còn nhu cầu nghiệp vụ đối với nó vì vẫn giữ một tham chiếu không cần thiết. GC không thể tự suy ra ý định của chương trình; nó chỉ áp dụng quy tắc reachability và các quy tắc quản lý bổ sung.

## 3. Roots: điểm bắt đầu của quá trình đánh dấu

GC không thể bắt đầu bằng cách đoán đối tượng nào chương trình đang cần. Nó cần tập **GC roots** — những vị trí hoặc cấu trúc mà runtime xem là nguồn tham chiếu ban đầu.

Tùy môi trường, roots có thể bao gồm:

- Các biến cục bộ đang sống trong stack của luồng.
- Những thanh ghi chứa tham chiếu tại điểm an toàn (safepoint).
- Biến toàn cục hoặc dữ liệu tĩnh có thể giữ tham chiếu.
- Handle do runtime hoặc native interface đăng ký.
- Các đối tượng được runtime giữ trong bảng quản lý đặc biệt.
- Một số tham chiếu trong stack native hoặc cấu trúc của hệ thống nhúng.

Không phải mọi địa chỉ xuất hiện trong stack hoặc mọi vùng nhớ đều mặc nhiên là root. Runtime cần biết vị trí nào có thể chứa tham chiếu hợp lệ, và cách xác định phụ thuộc GC precise, conservative hoặc cơ chế handle của nền tảng.

### 3.1. Root set thay đổi theo luồng thực thi

Khi một luồng đang chạy, tập biến và thanh ghi có thể giữ tham chiếu thay đổi theo từng lệnh. GC thường cần một trạng thái nhất quán để quét roots. Một số runtime tạm dừng các luồng tại safepoint, nơi chúng có thể cung cấp thông tin tham chiếu chính xác. Cách khác dùng handshake, stack map hoặc cơ chế phối hợp tương đương.

Nếu runtime quét một trạng thái đang thay đổi mà không có giao thức đồng bộ, nó có thể bỏ sót một tham chiếu mới được tạo hoặc đọc một vị trí không còn chứa tham chiếu. Vì vậy, xác định roots là một phần quan trọng của tính đúng đắn, không chỉ là bước khởi đầu tiện lợi.

### 3.2. Native handle và vùng nhớ ngoài heap

Một đối tượng được giữ qua native code hoặc API hệ thống có thể cần handle được đăng ký để GC biết rằng đối tượng vẫn còn được sử dụng. Nếu native code chỉ giữ một địa chỉ mà GC không nhận diện, collector có thể thu hồi đối tượng trong khi native code vẫn dùng nó.

Ngược lại, nếu handle được giữ mãi mà không nhả, đối tượng có thể luôn reachable và gây retention. Việc đăng ký và hủy đăng ký handle phải tuân thủ lifetime của thao tác native.

## 4. Đồ thị tham chiếu của các đối tượng

Có thể mô hình hóa các đối tượng như **đỉnh (nodes)** trong đồ thị; tham chiếu từ một đối tượng tới đối tượng khác là **cạnh (edges)**. Roots là những điểm bắt đầu bên ngoài hoặc ở ranh giới đồ thị.

~~~mermaid
flowchart TD
    R1["Root: biến cục bộ"]
    R2["Root: biến toàn cục"]
    A["Object A"]
    B["Object B"]
    C["Object C"]
    D["Object D"]
    E["Object E"]
    F["Object F"]
    R1 --> A
    A --> B
    B --> C
    R2 --> D
    D --> B
    E --> F
    F --> E
~~~

Trong ví dụ:

- A, B, C reachable từ root R1.
- D reachable từ root R2; B có thể được nhiều đối tượng tham chiếu.
- E và F tham chiếu lẫn nhau nhưng không có đường đi từ root.

Một chu trình tham chiếu như E ↔ F không làm hai đối tượng tự trở thành reachable. Tracing GC có thể xác định cả hai không reachable dù chúng vẫn tham chiếu lẫn nhau. Đây là khác biệt quan trọng so với việc chỉ đếm số tham chiếu đơn giản.

### 4.1. Một đối tượng có nhiều đường tham chiếu

Một đối tượng có thể được tham chiếu từ nhiều nơi. Khi một đường tham chiếu bị xóa, đối tượng vẫn còn sống nếu còn ít nhất một đường đi mạnh từ root. GC không cần biết đường nào là “chính”; chỉ cần xác định có đường đi hay không.

### 4.2. Tham chiếu không phải lúc nào cũng là cạnh giữ sống

Một số runtime phân biệt tham chiếu mạnh với tham chiếu yếu hoặc tham chiếu đặc biệt. Tham chiếu yếu thường không giữ đối tượng sống theo cùng quy tắc với tham chiếu mạnh. Do đó, không phải mọi trường có vẻ chứa địa chỉ đối tượng đều được xem là cạnh reachability mạnh.

## 5. Giai đoạn Mark: đánh dấu đối tượng reachable

Trong mark-sweep, **mark phase** đi từ roots và đánh dấu mọi đối tượng có thể tới được. Dấu đánh dấu có thể là một bit trong metadata, một bit trong bitmap riêng, màu trạng thái hoặc cấu trúc dữ liệu khác.

Quy trình khái quát:

1. Chuẩn bị trạng thái đánh dấu cho chu kỳ GC.
2. Đưa những đối tượng được tham chiếu trực tiếp từ roots vào worklist.
3. Lấy một đối tượng từ worklist và duyệt các tham chiếu mạnh của nó.
4. Với mỗi đối tượng đích chưa được đánh dấu, đánh dấu nó và đưa vào worklist.
5. Tiếp tục cho đến khi không còn đối tượng nào cần duyệt.

~~~mermaid
flowchart TD
    A["Bắt đầu mark"]
    B["Đưa tham chiếu từ roots vào worklist"]
    C{"Worklist còn phần tử?"}
    D["Lấy một object"]
    E["Duyệt các tham chiếu mạnh"]
    F{"Đối tượng đích đã mark?"}
    G["Đánh dấu và thêm vào worklist"]
    H["Kết thúc mark"]
    A --> B --> C
    C -->|"Có"| D --> E --> F
    F -->|"Chưa"| G --> C
    F -->|"Rồi"| C
    C -->|"Không"| H
~~~

Việc đánh dấu trước khi đưa vào worklist giúp tránh thêm cùng một đối tượng nhiều lần khi có nhiều đường tham chiếu hoặc chu trình. Khi worklist rỗng, mọi đối tượng reachable theo đồ thị đã duyệt đều được đánh dấu.

### 5.1. Worklist và cách duyệt

Worklist có thể được triển khai như stack, queue hoặc cấu trúc khác. Nếu dùng stack, quá trình giống depth-first traversal; nếu dùng queue, nó giống breadth-first traversal. Thứ tự duyệt không thay đổi tập reachable cuối cùng nếu thuật toán và tập tham chiếu được quan sát nhất quán.

Đối với heap rất lớn, worklist có thể cần bộ nhớ đáng kể. Một số collector dùng mark stack giới hạn, bitmap, pointer reversal hoặc kỹ thuật khác để giảm bộ nhớ phụ. Đây là lựa chọn triển khai, không làm thay đổi ý tưởng reachability.

### 5.2. Mark bit và metadata

Collector có thể lưu dấu bằng:

- Một bit hoặc vài bit trong header của mỗi đối tượng.
- Bitmap bên ngoài, mỗi bit tương ứng một đơn vị vùng heap.
- Bảng hoặc side metadata tách khỏi payload.
- Trạng thái màu trong thuật toán tri-color.

Mark bit cần được reset hoặc phân biệt theo chu kỳ. Có thể xóa toàn bộ bitmap trước khi mark, đổi epoch/generation của mark state hoặc dùng cách khác. Nếu dấu cũ không được xử lý đúng, đối tượng unreachable có thể bị xem nhầm là còn sống.

## 6. Giai đoạn Sweep: thu hồi đối tượng không được đánh dấu

Sau khi mark hoàn tất, **sweep phase** quét các vùng heap mà collector quản lý:

- Đối tượng đã đánh dấu: được giữ lại; dấu có thể được xóa hoặc cập nhật cho chu kỳ sau.
- Đối tượng chưa được đánh dấu: được xem là unreachable theo snapshot/quy tắc của chu kỳ và có thể được đưa về cấu trúc vùng trống.

~~~text
Trước mark:
+---------+---------+---------+---------+---------+
| Object A| Object B| Object C| Object D| Object E|
+---------+---------+---------+---------+---------+

Sau mark:
+---------+---------+---------+---------+---------+
| A mark  | B mark  | C       | D mark  | E       |
+---------+---------+---------+---------+---------+

Sau sweep:
+---------+---------+---------+---------+---------+
| A sống  | B sống  | free    | D sống  | free    |
+---------+---------+---------+---------+---------+
~~~

Ví dụ minh họa: C và E không được đánh dấu nên có thể được thu hồi. A, B và D được giữ lại. Collector có thể gộp các vùng trống liền kề hoặc đưa chúng vào free list/size class tùy thiết kế.

**Sweep không nhất thiết xóa byte của đối tượng.** Nó thường thay đổi metadata để allocator biết vùng đó có thể tái sử dụng. Nếu cần xóa dữ liệu nhạy cảm, đó là một yêu cầu bảo mật riêng và không nên giả định GC mặc định thực hiện.

## 7. Mark-sweep xử lý chu trình tham chiếu

Reference counting đơn giản có thể gặp khó với chu trình: hai đối tượng tham chiếu lẫn nhau, bộ đếm của mỗi đối tượng vẫn lớn hơn 0 dù không còn đường từ chương trình tới chúng. Tracing mark-sweep xử lý được trường hợp này vì bắt đầu từ roots thay vì chỉ nhìn số lượng tham chiếu trực tiếp.

~~~mermaid
flowchart LR
    R["Roots"] --> A["Object A"]
    B["Object B"] --> C["Object C"]
    C --> B
    A -.->|"không có cạnh tới chu trình"| X["Chu trình B ↔ C"]
~~~

Trong sơ đồ, B và C tham chiếu lẫn nhau nhưng không được nối từ root. Cả hai có thể được thu hồi trong sweep. Nếu một root hoặc một đối tượng reachable tham chiếu tới B, thì B và C sẽ trở thành reachable và được giữ lại.

Điều này không có nghĩa mark-sweep tự hiểu đối tượng nào “không còn ý nghĩa nghiệp vụ”. Nếu một cấu trúc toàn cục vô tình giữ tham chiếu đến chu trình, toàn bộ chu trình vẫn reachable và không được thu hồi.

## 8. Strong reference, weak reference và tham chiếu đặc biệt

### 8.1. Strong reference

Strong reference là tham chiếu giữ đối tượng reachable theo quy tắc cơ bản của collector. Khi một root hoặc đối tượng reachable giữ strong reference tới một đối tượng khác, đường đi đó làm đối tượng đích được đánh dấu.

### 8.2. Weak reference

Weak reference cho phép quan sát hoặc tìm một đối tượng mà không giữ đối tượng đó sống theo quy tắc strong reachability. Nếu đối tượng chỉ còn được tham chiếu yếu và không có đường strong từ roots, collector có thể thu hồi đối tượng. Sau đó, weak reference có thể được làm rỗng hoặc báo rằng đối tượng không còn tồn tại.

Weak reference hữu ích cho cache, bảng tra cứu phụ hoặc metadata không nên kéo dài lifetime của đối tượng chính. Tuy nhiên, việc đọc qua weak reference thường cần kiểm tra hoặc nâng cấp nó thành tham chiếu mạnh tạm thời theo API để tránh đối tượng biến mất giữa lúc kiểm tra và sử dụng.

### 8.3. Finalization và reference queue

Một số môi trường có finalizer, cleanup callback hoặc reference queue để thông báo khi đối tượng gần được thu hồi hoặc đã trở nên không reachable theo một trạng thái nhất định. Cơ chế này có thể làm phức tạp reachability:

- Đối tượng có finalizer có thể được đưa vào hàng đợi để xử lý trước khi thu hồi.
- Finalizer có thể làm đối tượng reachable trở lại nếu nó lưu tham chiếu vào root hoặc cấu trúc sống.
- Thứ tự finalization giữa các đối tượng phụ thuộc runtime và có thể không xác định.
- Không phải mọi finalizer đều được đảm bảo chạy khi tiến trình kết thúc hoặc hệ thống mất nguồn.

Vì vậy, finalizer không nên là cơ chế duy nhất để đóng file, socket, khóa hay tài nguyên cần giải phóng đúng thời điểm. Với tài nguyên ngoài bộ nhớ, nên dùng cleanup tường minh hoặc cơ chế quản lý tài nguyên có hợp đồng rõ ràng.

### 8.4. Ephemeron và cấu trúc tham chiếu đặc biệt

Một số runtime hỗ trợ **ephemeron** hoặc cấu trúc tương tự cho bảng yếu, nơi giá trị chỉ được giữ sống khi khóa thỏa điều kiện reachability. Cơ chế này giải quyết một số vấn đề mà weak reference đơn giản không thể mô tả chính xác, nhất là khi giá trị lại tham chiếu ngược tới khóa.

Đây là chi tiết nâng cao và không có trong mọi collector. Khi dùng weak map hoặc cache có khóa/giá trị tham chiếu lẫn nhau, cần đọc rõ semantics của runtime.

## 9. Khi nào đối tượng được xem là có thể thu hồi?

Một đối tượng chưa được mark trong một chu kỳ mark-sweep có thể được xem là unreachable và trở thành ứng viên thu hồi. Nhưng cần phân biệt:

- **Unreachable:** không có đường strong reachability từ roots theo trạng thái được collector quan sát.
- **Eligible for reclamation:** đáp ứng điều kiện để collector thu hồi trong chu kỳ hiện tại, xét thêm finalization, weak references, pinning hoặc chính sách runtime.
- **Reclaimed:** vùng lưu trữ đã thực sự được trả lại cho allocator/GC heap.
- **Reusable:** allocator có thể dùng vùng đó cho allocation khác; không nhất thiết RAM đã được trả ngay về OS.

Không phải đối tượng unreachable nào cũng được giải phóng ngay tại thời điểm nó mất tham chiếu cuối cùng. GC có thể chạy theo chu kỳ, theo ngưỡng cấp phát hoặc khi hệ thống cần bộ nhớ. Các bước finalization, xử lý weak reference và đồng bộ có thể trì hoãn thời điểm reclaim.

### 9.1. Đối tượng được giữ sống ngoài dự kiến

Một đối tượng có thể không còn cần về mặt nghiệp vụ nhưng vẫn reachable vì:

- Biến toàn cục hoặc cache giữ tham chiếu lâu hơn dự kiến.
- Listener/callback chưa được hủy đăng ký.
- Queue giữ các công việc đã hoàn tất.
- Thread-local hoặc task context còn giữ dữ liệu.
- Native handle hoặc registry chưa được nhả.
- Một closure, event hoặc cấu trúc giám sát giữ lại toàn bộ đồ thị đối tượng.

Đây thường được gọi là **memory retention** hoặc logical leak: collector hoạt động đúng theo reachability, nhưng ứng dụng giữ tham chiếu quá lâu.

## 10. Mark-sweep và vấn đề phân mảnh

Mark-sweep cơ bản thu hồi các đối tượng unreachable nhưng thường không di chuyển những đối tượng còn sống. Vì vậy, sau nhiều chu kỳ, heap có thể gồm các khối sống và trống xen kẽ.

~~~text
Heap sau nhiều lần cấp phát/thu hồi:
+------+-------+------+-------+------+-------+
| Sống | Trống | Sống | Trống | Sống | Trống |
+------+-------+------+-------+------+-------+

Tổng vùng trống có thể lớn,
nhưng bị chia thành nhiều khoảng rời rạc.
~~~

Đây là **external fragmentation**. Tổng dung lượng trống có thể đủ cho một yêu cầu nhưng không có khối liên tục đủ lớn. Một allocator có thể gộp các vùng trống kề nhau, nhưng không thể gộp qua đối tượng còn sống.

### 10.1. Free list và tái sử dụng

Trong sweep, vùng được thu hồi có thể được đưa vào free list hoặc nhóm kích thước để phục vụ allocation tiếp theo. Cơ chế này liên kết GC với allocator:

1. Mark xác định đối tượng reachable.
2. Sweep xác định vùng không còn cần giữ.
3. Metadata vùng được cập nhật thành free.
4. Allocator ghi nhận khối trong free list/bin/pool.
5. Allocation mới có thể nhận lại khối đó.

Việc đưa vào free list không có nghĩa dữ liệu cũ đã bị xóa hoặc trang RAM đã được trả về OS.

### 10.2. Mark-compact và copying collector

Để giảm phân mảnh, một số collector có thể di chuyển đối tượng còn sống:

- **Mark-compact:** đánh dấu đối tượng sống rồi di chuyển chúng để gom thành vùng liên tục, sau đó cập nhật tham chiếu.
- **Copying collector:** sao chép đối tượng sống từ vùng nguồn sang vùng đích, bỏ lại vùng nguồn để tái sử dụng.

Những cách này khác mark-sweep không di chuyển. Chúng có thể cải thiện locality và giảm fragmentation, nhưng cần cập nhật tham chiếu, hỗ trợ pinning hoặc có quy tắc cho địa chỉ ổn định. Không phải mọi đối tượng đều có thể di chuyển tự do nếu native code hoặc thiết bị giữ địa chỉ cố định.

## 11. Tính đúng đắn của mark: precise và conservative

Để đánh dấu chính xác, collector cần biết vị trí nào chứa tham chiếu tới đối tượng.

### 11.1. Precise tracing

Một **precise collector** có metadata đủ để phân biệt tham chiếu với dữ liệu thông thường. Metadata có thể đến từ stack map, layout mô tả đối tượng, bảng kiểu hoặc quy ước của runtime.

Ưu điểm là collector có thể đánh dấu đúng những tham chiếu được nhận diện, tránh xem một số nguyên tình cờ giống địa chỉ như con trỏ. Đổi lại, compiler/runtime phải cung cấp metadata đúng ở các điểm GC có thể chạy.

### 11.2. Conservative tracing

Một **conservative collector** có thể quét một số vùng máy và xem giá trị có hình dạng giống địa chỉ heap là ứng viên tham chiếu. Cách này hữu ích khi khó có metadata chính xác cho native stack hoặc mã đã biên dịch theo quy ước khác.

Đánh đổi là một số nguyên tình cờ giống địa chỉ có thể khiến đối tượng bị giữ sống dù không có tham chiếu thực sự. Điều này tạo false positive retention. Conservative tracing thường tránh thu hồi nhầm đối tượng đang được tham chiếu, nhưng có thể bỏ lỡ cơ hội thu hồi một số vùng.

| Thuộc tính | Precise tracing | Conservative tracing |
| --- | --- | --- |
| Nhận diện tham chiếu | Dựa vào metadata/layout đã biết. | Dựa vào giá trị có vẻ giống địa chỉ. |
| False positive | Thấp nếu metadata chính xác. | Có thể giữ nhầm đối tượng. |
| Yêu cầu tích hợp | Compiler/runtime cần phối hợp cung cấp metadata. | Có thể thuận tiện hơn với một số mã native. |
| Rủi ro | Metadata sai có thể làm bỏ sót tham chiếu. | Dữ liệu số tình cờ giống pointer có thể giữ đối tượng lâu. |

## 12. Stop-the-world, incremental và concurrent marking

Một thuật toán mark-sweep cần quan sát đồ thị tham chiếu nhất quán. Nếu ứng dụng vẫn sửa tham chiếu trong khi collector đánh dấu, có thể xuất hiện vấn đề: collector đã đi qua một đối tượng, rồi ứng dụng tạo một cạnh mới tới đối tượng khác mà collector chưa đánh dấu.

### 12.1. Stop-the-world

Một cách đơn giản là tạm dừng các luồng ứng dụng tại safepoint trong một khoảng thời gian, rồi quét roots và/hoặc thực hiện các phần GC cần trạng thái nhất quán. Cách này được gọi là **stop-the-world (STW)**.

Ưu điểm là thuật toán có thể quan sát trạng thái ít thay đổi hơn và dễ bảo đảm tính đúng đắn. Nhược điểm là ứng dụng không tiến triển trong thời gian tạm dừng; pause dài có thể ảnh hưởng độ trễ.

Không phải mọi GC đều dừng toàn bộ công việc trong toàn bộ chu kỳ. Một collector có thể dùng STW cho một số pha ngắn và thực hiện phần khác đồng thời.

### 12.2. Incremental marking

**Incremental marking** chia công việc đánh dấu thành nhiều đoạn nhỏ, xen kẽ với thực thi ứng dụng. Điều này có thể giới hạn thời gian mỗi lần tạm dừng, nhưng cần bảo đảm các thay đổi tham chiếu trong lúc xen kẽ không làm bỏ sót đối tượng sống.

Runtime có thể dùng write barrier để ghi nhận những thay đổi có ảnh hưởng đến đồ thị. Khi GC tiếp tục, nó xử lý lại các vùng hoặc cạnh đã thay đổi theo thuật toán.

### 12.3. Concurrent marking

**Concurrent marking** cho phép collector đánh dấu trong khi một số luồng ứng dụng vẫn chạy. Điều này giảm thời gian tạm dừng dài nhưng tăng độ phức tạp đồng bộ. Collector và ứng dụng có thể cùng đọc/ghi metadata hoặc đồ thị tham chiếu; write barrier và các quy tắc phối hợp là cần thiết.

~~~mermaid
sequenceDiagram
    participant A as Luồng ứng dụng
    participant G as GC
    A->>G: Safepoint / bắt đầu chu kỳ
    G->>G: Quét roots và mark ban đầu
    G-->>A: Cho ứng dụng tiếp tục
    A->>A: Tạo / xóa / thay đổi tham chiếu
    A->>G: Write barrier ghi nhận thay đổi
    G->>G: Xử lý lại đối tượng/cạnh liên quan
    G->>G: Hoàn tất mark theo giao thức
    G->>G: Sweep hoặc chuyển sang pha thu hồi
~~~

Sơ đồ chỉ mô tả một mô hình khái quát. Các collector có thể dùng nhiều pha STW và concurrent, nhiều loại barrier và quy tắc khác nhau. Concurrent không có nghĩa hoàn toàn không có pause.

## 13. Write barrier và thuật toán tri-color

Một mô hình phổ biến để giải thích concurrent/incremental marking là **tri-color abstraction**:

- **White:** đối tượng chưa được đánh dấu; có thể là ứng viên thu hồi nếu vẫn trắng khi kết thúc mark.
- **Gray:** đã được đánh dấu nhưng các tham chiếu của nó chưa được duyệt hết.
- **Black:** đã được đánh dấu và đã duyệt các tham chiếu mạnh.

Thuật toán tiến triển bằng cách lấy đối tượng gray, duyệt cạnh, chuyển các đối tượng white được tìm thấy thành gray, rồi chuyển đối tượng hiện tại thành black. Khi không còn gray, quá trình mark cơ bản hoàn tất nếu không còn thay đổi cần xử lý.

### 13.1. Vì sao cần write barrier?

Giả sử A đã được đánh dấu black và B vẫn white. Trong lúc GC chạy, ứng dụng ghi một tham chiếu mới từ A tới B. Nếu collector không ghi nhận thay đổi, B có thể vẫn trắng khi sweep và bị thu hồi dù chương trình vừa tạo đường truy cập tới B.

**Write barrier** là đoạn logic được thực thi khi ứng dụng thay đổi tham chiếu, để collector duy trì bất biến đánh dấu hoặc ghi nhận cạnh/đối tượng cần quét lại.

~~~text
Trước thay đổi:
Root -> A (black)
B      (white, chưa reachable theo dấu hiện tại)

Ứng dụng ghi:
A.reference = B

Write barrier:
ghi nhận A/B hoặc đưa B vào hàng đợi theo thuật toán GC

Kết quả:
B được xử lý để không bị sweep nhầm.
~~~

Các chiến lược barrier có thể bảo vệ những bất biến khác nhau:

- **Incremental update:** ghi nhận tham chiếu mới để đối tượng đích được đánh dấu.
- **Snapshot-at-the-beginning (SATB):** bảo tồn thông tin về cạnh tồn tại tại thời điểm bắt đầu snapshot, thường ghi nhận tham chiếu cũ khi bị xóa.
- **Card marking:** đánh dấu vùng nhớ/card có tham chiếu bị thay đổi để quét lại một phần thay vì toàn heap.

Đây là các họ kỹ thuật, không phải một thuật toán duy nhất. Cách barrier chính xác phụ thuộc collector và mô hình đồng thời.

## 14. Tham chiếu yếu được xử lý khi nào?

Weak reference thường không được dùng để đánh dấu đối tượng như strong reference. Tuy nhiên, collector cần xử lý weak reference sau khi biết tập đối tượng reachable:

1. Mark strong references từ roots.
2. Xác định đối tượng chỉ còn được tham chiếu yếu.
3. Xóa, làm rỗng hoặc đưa weak reference vào queue theo hợp đồng runtime.
4. Thu hồi đối tượng nếu không còn cơ chế đặc biệt giữ sống.

Thứ tự chi tiết có thể khác, đặc biệt khi có finalization, ephemeron hoặc nhiều thế hệ collector. Một weak reference có thể được dọn trước khi đối tượng được giải phóng vật lý; không nên suy ra thời điểm chính xác từ một lần chạy.

### 14.1. Cache dùng weak reference

Một cache có thể giữ weak reference tới đối tượng để không ngăn GC thu hồi dữ liệu khi ứng dụng không còn nơi nào khác sử dụng. Khi truy xuất cache, chương trình kiểm tra weak reference còn nâng cấp được thành strong reference hay không. Nếu không, cache loại bỏ mục cũ và có thể tạo lại dữ liệu.

Weak cache giúp tránh retention nhưng không bảo đảm đối tượng sẽ còn sống đến lần truy cập kế tiếp. Nếu dữ liệu cần được giữ chắc chắn trong một khoảng xử lý, phải dùng strong reference hoặc cơ chế pin/handle phù hợp trong thời gian đó.

## 15. GC và tài nguyên ngoài vùng nhớ

GC chủ yếu quản lý khả năng thu hồi vùng lưu trữ/đối tượng theo mô hình của nó. Nó không tự hiểu rằng một file, socket, khóa, transaction hoặc thiết bị cần được đóng ngay khi đối tượng không còn reachable.

Ví dụ, một đối tượng giữ handle tới file. Khi đối tượng trở nên unreachable, GC có thể thu hồi bộ nhớ của đối tượng trong một chu kỳ sau. Nhưng nếu việc đóng file chỉ nằm trong finalizer không được bảo đảm thời điểm, số handle mở có thể vượt giới hạn trước khi GC chạy.

Vì vậy:

- Dùng cleanup tường minh hoặc cơ chế scope/resource management cho tài nguyên cần giải phóng đúng thời điểm.
- Dùng finalizer như biện pháp dự phòng nếu runtime hỗ trợ, không phải đường chính.
- Không dựa vào GC để commit/rollback giao dịch hoặc bảo đảm dữ liệu được flush.
- Phân biệt heap do GC quản lý với native memory, GPU memory, shared memory và tài nguyên thiết bị.

Một đối tượng được GC thu hồi có thể chỉ giải phóng wrapper nhỏ, trong khi native memory lớn bên ngoài vẫn cần API release riêng. Runtime có thể theo dõi native allocation để kích hoạt GC hoặc cleanup, nhưng điều đó phụ thuộc implementation.

## 16. GC không tự sửa memory retention

Nếu ứng dụng giữ một tham chiếu mạnh tới đối tượng, tracing GC phải xem đối tượng đó là reachable. Vì thế, một cache không giới hạn, danh sách listener không dọn hoặc queue tích lũy có thể khiến bộ nhớ tăng dù collector chạy thường xuyên.

Những mẫu retention thường gặp:

- Cache không có giới hạn hoặc chính sách eviction.
- Listener/event handler không được unregister.
- Map toàn cục giữ đối tượng theo khóa không còn dùng.
- Task đã hoàn thành nhưng closure/context vẫn còn trong queue.
- Thread-local giữ buffer lớn sau khi tải giảm.
- Registry hoặc native handle giữ tham chiếu mạnh ngoài dự kiến.

### 16.1. Leak trong hệ thống có GC

Trong hệ thống GC, từ “memory leak” thường chỉ tình trạng bộ nhớ vẫn bị giữ bởi tham chiếu reachable nhưng không còn cần về mặt nghiệp vụ. Đây khác với leak trong quản lý thủ công, nơi vùng đã cấp không được release và không còn đường truy cập để trả lại.

Để chẩn đoán, cần xem object graph và đường tham chiếu từ roots tới đối tượng tăng bất thường, không chỉ xem tổng heap. Một root path cho biết thành phần nào đang giữ đối tượng sống.

## 17. Hiệu năng và thời điểm chạy GC

GC tiêu tốn CPU và có thể ảnh hưởng latency. Chi phí phụ thuộc:

- Tổng kích thước heap và số đối tượng cần duyệt.
- Số lượng roots và số cạnh tham chiếu.
- Tỷ lệ đối tượng sống so với đối tượng có thể thu hồi.
- Cách tổ chức metadata và locality của object graph.
- Tần suất allocation và tốc độ tạo rác.
- Chính sách STW, incremental hoặc concurrent.
- Số luồng và mức thay đổi đồ thị tham chiếu.

Một chu kỳ mark-sweep có thể tốn thời gian gần tỷ lệ với số đối tượng và tham chiếu phải duyệt, cộng chi phí quét vùng heap. Chi phí thực tế phụ thuộc cấu trúc heap và thuật toán; không nên xem một độ phức tạp lý thuyết đơn giản là thời gian cố định.

### 17.1. GC chạy khi nào?

Collector có thể được kích hoạt khi:

- Heap vượt ngưỡng sử dụng.
- Tỷ lệ allocation đạt một ngưỡng.
- Allocation không tìm được vùng phù hợp.
- Một vùng/thế hệ cần được thu gom.
- Ứng dụng hoặc runtime yêu cầu một chu kỳ theo API.
- Bộ giám sát quyết định chạy theo chính sách.

Một lời gọi yêu cầu GC không nhất thiết đồng nghĩa collector chạy ngay hoặc thu hồi được một lượng bộ nhớ cụ thể. Runtime có thể bỏ qua, trì hoãn hoặc chỉ chạy một phần chu kỳ.

### 17.2. Pause time và throughput

GC thường cân bằng nhiều mục tiêu:

- **Throughput:** tỷ lệ thời gian CPU dành cho ứng dụng thay vì collector.
- **Pause time:** thời gian ứng dụng bị tạm dừng.
- **Footprint:** lượng bộ nhớ mà heap/collector giữ.
- **Latency:** thời gian phản hồi của yêu cầu, nhất là các phân vị p95/p99.

Tối ưu một mục tiêu có thể làm mục tiêu khác xấu đi. Collector concurrent có thể giảm pause dài nhưng dùng thêm CPU và bộ nhớ metadata; collector đơn giản có thể có throughput tốt nhưng pause lớn.

## 18. Các biến thể và sự kết hợp với mark-sweep

Mark-sweep là thuật toán nền tảng, nhưng nhiều runtime kết hợp với kỹ thuật khác:

| Kỹ thuật | Ý tưởng | Quan hệ với mark-sweep |
| --- | --- | --- |
| **Generational GC** | Thu gom các nhóm tuổi khác nhau; giả định nhiều đối tượng chết sớm. | Có thể dùng mark-sweep hoặc thuật toán khác trong một thế hệ; cần theo dõi tham chiếu từ thế hệ cũ sang mới. |
| **Incremental GC** | Chia công việc thành nhiều đoạn nhỏ. | Mark/sweep có thể được thực hiện từng phần, cần barrier và trạng thái trung gian. |
| **Concurrent GC** | Collector chạy song song với ứng dụng ở một số pha. | Marking/sweeping cần đồng bộ với thay đổi của ứng dụng. |
| **Mark-compact** | Đánh dấu rồi di chuyển đối tượng sống để gom vùng. | Thay bước sweep đơn thuần bằng compact hoặc kết hợp cả hai. |
| **Copying GC** | Sao chép đối tượng sống sang vùng đích. | Dựa trên reachability nhưng dùng cách thu hồi vùng nguồn khác. |
| **Reference counting** | Theo dõi số tham chiếu tới từng đối tượng. | Không phải tracing mark-sweep; có thể kết hợp với tracing để xử lý chu trình. |

Không nên gọi mọi GC là mark-sweep. Các thuật toán khác nhau về cách xác định đối tượng sống, cách thu hồi, di chuyển và chi phí.

## 19. Giới hạn và tình huống đặc biệt

### 19.1. Pinning và đối tượng không thể di chuyển

Một số đối tượng cần địa chỉ ổn định vì native code, DMA, thiết bị hoặc giao thức hệ thống đang giữ địa chỉ. Runtime có thể pin đối tượng hoặc vùng nhớ, khiến collector không di chuyển nó trong một khoảng thời gian. Pinning có thể làm giảm khả năng compact và tăng fragmentation.

Pinning không nhất thiết ngăn thu hồi vĩnh viễn; khi mọi yêu cầu pin được nhả và không còn đường reachable, đối tượng có thể được xử lý theo quy tắc GC.

### 19.2. Finalizer làm đối tượng sống lại

Một finalizer có thể lưu tham chiếu của đối tượng vào một biến toàn cục hoặc cấu trúc khác. Khi đó, đối tượng có thể trở nên reachable trở lại. Một số runtime cho phép hiện tượng resurrection; một số giới hạn hoặc có quy tắc riêng.

Điều này khiến GC cần quy định finalization chạy một lần hay nhiều lần, khi nào object được đánh dấu lại và lúc nào storage được thu hồi. Do semantics phức tạp, finalizer không phù hợp để điều khiển logic nghiệp vụ quan trọng.

### 19.3. Native memory và vùng không được quét

Một vùng native memory có thể không nằm trong heap mà GC quét. Nếu đối tượng native giữ con trỏ tới đối tượng managed, runtime cần handle/pin/registration phù hợp để GC không bỏ sót tham chiếu. Ngược lại, nếu native code giữ tài nguyên mà GC không quản lý, ứng dụng phải giải phóng bằng API riêng.

## 20. Chẩn đoán khi bộ nhớ tăng dù có GC

Khi heap tăng hoặc collector chạy thường xuyên, hãy phân biệt:

| Dấu hiệu | Khả năng cần kiểm tra |
| --- | --- |
| Nhiều đối tượng unreachable nhưng heap chưa giảm | Chưa đến chu kỳ sweep, allocator giữ vùng để tái sử dụng hoặc chưa trả trang về OS. |
| Heap sau GC vẫn tăng qua từng chu kỳ | Object retention, cache/listener/queue giữ tham chiếu hoặc workload có tập dữ liệu sống tăng. |
| Một nhóm đối tượng chiếm tỷ lệ lớn | Đường tham chiếu từ roots, cấu trúc dữ liệu giữ lâu hoặc kích thước payload. |
| Pause GC dài | Heap lớn, nhiều roots/edges, object graph khó duyệt hoặc pha STW kéo dài. |
| CPU tăng do GC | Allocation rate cao, nhiều đối tượng ngắn hạn, marking/sweeping tốn công hoặc concurrent collector cạnh tranh CPU. |
| Native memory tăng nhưng heap ổn định | Native allocation, GPU/shared memory hoặc handle ngoài GC heap không được giải phóng. |
| Weak cache giữ mục cũ | Semantics weak reference/queue chưa được xử lý hoặc cấu trúc phụ còn giữ strong reference. |

### Quy trình điều tra

1. Xác định loại bộ nhớ đang tăng: managed heap, native memory, stack, mapped region hay tài nguyên ngoài RAM.
2. So sánh heap trước và sau GC hoàn tất, không chỉ nhìn một thời điểm.
3. Xem số lượng và kích thước đối tượng theo loại.
4. Tìm root path tới các đối tượng chiếm nhiều bộ nhớ.
5. Kiểm tra cache, listener, queue, thread-local, closure và native handle.
6. Xem allocation rate, pause time, throughput và số chu kỳ GC.
7. Kiểm tra finalization, weak references, pinning và native registration nếu có.

Một heap dump hoặc snapshot đồ thị đối tượng có thể giúp tìm root path, nhưng cần lưu ý việc chụp snapshot có thể tạm dừng ứng dụng, làm tăng bộ nhớ hoặc chứa dữ liệu nhạy cảm.

## 21. Ví dụ xuyên suốt: xác định đối tượng có thể thu hồi

Giả sử runtime đang quản lý các đối tượng:

~~~text
Root từ stack -> Session A -> Request B -> Buffer C
Root toàn cục -> Cache D
Object E <-> Object F
~~~

Kết quả mark:

- Session A reachable từ stack.
- Request B reachable qua Session A.
- Buffer C reachable qua Request B.
- Cache D reachable từ root toàn cục.
- E và F chỉ tham chiếu lẫn nhau, không có đường strong từ roots.

Trong sweep, E và F có thể được thu hồi nếu không có finalization/weak-reference rule giữ chúng lại. A, B, C và D được giữ. Nếu ứng dụng quên xóa Cache D khỏi biến toàn cục dù không còn cần, D vẫn reachable và không được thu hồi.

~~~mermaid
flowchart TD
    R1["Root: stack"] --> A["Session A"]
    A --> B["Request B"]
    B --> C["Buffer C"]
    R2["Root: global"] --> D["Cache D"]
    E["Object E"] <--> F["Object F"]
    E --> X["Không có đường từ root"]
~~~

Ví dụ này cho thấy GC không dựa trên tên biến hay ý định nghiệp vụ. Nó dựa trên các đường tham chiếu mà runtime nhận diện tại chu kỳ thu gom.

## 22. Những nhầm lẫn thường gặp

**“GC giải phóng đối tượng ngay khi không còn dùng.”** Không. GC thường chạy theo chu kỳ hoặc ngưỡng; unreachable chỉ có nghĩa đối tượng đủ điều kiện theo reachability, không đảm bảo thu hồi ngay.

**“Đối tượng không được dùng gần đây là rác.”** Không. Nếu còn đường strong reference từ root, đối tượng vẫn reachable.

**“Hai đối tượng tham chiếu lẫn nhau thì GC không thể thu hồi.”** Không. Tracing GC có thể thu hồi cả chu trình nếu không có đường từ roots.

**“Weak reference giữ đối tượng sống như strong reference.”** Không. Weak reference thường không tạo cạnh giữ sống theo quy tắc mark cơ bản.

**“Sweep xóa sạch byte cũ.”** Không. Sweep thường cập nhật metadata và trả vùng về allocator; zeroing là chính sách riêng.

**“GC luôn trả RAM về hệ điều hành ngay.”** Không. Vùng có thể được giữ trong heap để tái sử dụng; RSS có thể không giảm ngay.

**“GC tự đóng file và socket đúng lúc.”** Không. GC quản lý đối tượng/bộ nhớ theo semantics của nó; tài nguyên ngoài bộ nhớ cần cleanup tường minh hoặc API chuyên biệt.

**“Concurrent GC không có pause.”** Không. Nhiều collector vẫn cần safepoint hoặc các pha tạm dừng ngắn.

**“Heap tăng chứng minh GC bị lỗi.”** Không. Ứng dụng có thể giữ đối tượng reachable ngoài dự kiến hoặc allocation rate tăng; cần xem root path và native memory.

## 23. Tình huống tự kiểm tra

**Tình huống A — Chuỗi tham chiếu.** Root trỏ tới A, A trỏ B, B trỏ C. C có reachable không? **Có.** Có đường tham chiếu mạnh từ root qua A và B tới C.

**Tình huống B — Chu trình biệt lập.** X trỏ Y và Y trỏ X nhưng không có root nào trỏ tới X hoặc Y. Mark-sweep có thể thu hồi chúng không? **Có.** Cả hai không reachable từ roots dù có tham chiếu lẫn nhau.

**Tình huống C — Nhiều đường tham chiếu.** Hai root cùng trỏ tới một đối tượng. Một root bị xóa. Đối tượng có được thu hồi ngay không? **Không**, vì root còn lại vẫn giữ nó reachable.

**Tình huống D — Weak reference.** Một đối tượng chỉ còn weak reference và không có đường strong nào. Collector có thể làm gì? **Có thể thu hồi đối tượng và làm weak reference rỗng/đưa vào queue theo hợp đồng runtime.**

**Tình huống E — Memory retention.** Heap sau GC vẫn chứa một cache lớn được tham chiếu từ biến toàn cục. Đây có nhất thiết là lỗi collector? **Không.** Theo reachability, cache vẫn sống; ứng dụng cần eviction hoặc xóa tham chiếu khi không còn cần.

**Tình huống F — Native code giữ địa chỉ.** Native code lưu con trỏ tới đối tượng managed nhưng không đăng ký handle/pin theo yêu cầu runtime. Rủi ro gì? **GC có thể không nhận ra tham chiếu và thu hồi/di chuyển đối tượng**, khiến con trỏ native mất hiệu lực.

**Tình huống G — Sweep và RAM.** Sau sweep, heap có nhiều vùng free nhưng RSS không giảm. Có mâu thuẫn không? **Không.** Allocator có thể giữ các trang để tái sử dụng thay vì trả ngay cho OS.

**Tình huống H — File handle.** Đối tượng wrapper file trở nên unreachable. Có thể dựa vào GC để đóng file ngay không? **Không.** Thời điểm GC không xác định; nên đóng tường minh bằng cơ chế quản lý tài nguyên.

## 24. Ghi nhớ

Tracing GC xác định vùng có thể thu hồi bằng cách bắt đầu từ **roots**, lần theo các **strong references** và đánh dấu toàn bộ đối tượng reachable. Trong **mark phase**, collector duyệt đồ thị và ghi dấu đối tượng còn sống; trong **sweep phase**, nó quét heap, đưa những vùng không được đánh dấu về allocator để tái sử dụng. Chu trình tham chiếu biệt lập vẫn có thể được thu hồi vì không có đường từ roots.

Để hiểu đúng kết quả, cần phân biệt unreachable, eligible for reclamation, reclaimed và reusable; đồng thời xét weak references, finalization, pinning, native handles và thay đổi tham chiếu trong lúc GC chạy. Mark-sweep cơ bản có thể gây fragmentation và không tự giải phóng tài nguyên ngoài heap. GC là cơ chế quản lý vòng đời bộ nhớ trong runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
