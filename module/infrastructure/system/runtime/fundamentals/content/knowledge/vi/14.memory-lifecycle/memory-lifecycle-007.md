# Tham chiếu mạnh, tham chiếu yếu và quan hệ giữ dữ liệu sống

> **Chương:** Vòng đời bộ nhớ  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học giải thích cách một tham chiếu ảnh hưởng đến vòng đời dữ liệu, cách runtime xác định đối tượng còn có thể truy cập hay không, và vì sao tham chiếu mạnh, tham chiếu yếu, ownership cùng các quan hệ phụ thuộc có thể làm dữ liệu tiếp tục tồn tại hoặc được thu hồi.

## 1. Vì sao một tham chiếu có thể giữ dữ liệu sống?

Một đối tượng có thể được tạo ra trong một hàm, sau đó được lưu vào cache, danh sách, callback hoặc một cấu trúc dùng chung. Khi hàm ban đầu kết thúc, đối tượng vẫn có thể cần thiết vì một thành phần khác còn sử dụng nó.

Ngược lại, một đối tượng có thể không còn cần thiết về mặt nghiệp vụ nhưng vẫn tồn tại vì một cấu trúc nào đó còn giữ tham chiếu đến nó. Ví dụ:

- Cache giữ mọi kết quả đã từng đọc và không bao giờ loại bỏ.
- Event listener giữ tham chiếu đến thành phần giao diện đã đóng.
- Một registry toàn cục giữ handler và toàn bộ dữ liệu mà handler tham chiếu.
- Hai đối tượng tham chiếu lẫn nhau, trong khi hệ thống quản lý bộ nhớ chỉ đếm số tham chiếu.
- Một tác vụ nền giữ tham chiếu đến request context sau khi request đã kết thúc.

Vì vậy, khi khảo sát vòng đời bộ nhớ, không chỉ hỏi **đối tượng được tạo ở đâu** mà còn phải hỏi **những ai đang giữ đường truy cập đến nó**.

Trong nhiều runtime có garbage collector theo kiểu tracing, một tham chiếu mạnh có thể làm đối tượng trở nên reachable từ một gốc (root), khiến collector giữ đối tượng sống. Một tham chiếu yếu thường cho phép quan sát đối tượng mà không tự tạo ra đường giữ sống. Nhưng chi tiết chính xác phụ thuộc mô hình quản lý bộ nhớ.

Sau bài học, bạn cần có khả năng:

1. Giải thích object graph, root và reachability.
2. Phân biệt tham chiếu mạnh, tham chiếu yếu và các biến thể phụ thuộc runtime.
3. Nhận diện vì sao một đối tượng vẫn sống dù không còn được sử dụng về mặt nghiệp vụ.
4. Phân biệt reachability với ownership, scope và thời điểm thu hồi.
5. Phân tích chu trình tham chiếu, cache, listener, callback và các dạng giữ dữ liệu ngoài ý muốn.
6. Chọn cách quản lý tham chiếu phù hợp với tracing GC, reference counting, ownership hoặc quản lý thủ công.

## 2. Tham chiếu và đối tượng

**Đối tượng (object)** là một vùng dữ liệu hoặc thực thể runtime có trạng thái và vòng đời. **Tham chiếu (reference)** là cách một thành phần chỉ đến hoặc truy cập đối tượng đó.

Tùy môi trường, tham chiếu có thể được biểu diễn bằng địa chỉ, con trỏ, handle, index hoặc một cấu trúc gián tiếp. Không phải mọi tham chiếu đều là địa chỉ bộ nhớ thô.

~~~text
biến A ---- tham chiếu ----> đối tượng X
                                  |
                                  +-- dữ liệu
                                  +-- trạng thái
                                  +-- tham chiếu đến Y
~~~

Một tham chiếu có thể được lưu ở:

- Thanh ghi hoặc stack frame của luồng.
- Biến toàn cục hoặc vùng dữ liệu của module.
- Trường của một đối tượng khác.
- Phần tử trong mảng, danh sách, map hoặc cache.
- Queue, task, callback, event listener hoặc cấu trúc của runtime.
- Bảng handle hoặc metadata quản lý đối tượng.

Khi một tham chiếu được sao chép, thường có thêm một đường truy cập đến cùng đối tượng, không nhất thiết tạo ra một bản sao đối tượng mới.

### 2.1. Hai biến có thể cùng tham chiếu một đối tượng

~~~text
a = tạo_đối_tượng()
b = a
~~~

Sau phép gán, a và b có thể cùng trỏ đến một đối tượng. Nếu đối tượng có thể thay đổi, sửa qua a có thể được nhìn thấy khi đọc qua b. Đây là **aliasing**.

Điều này quan trọng với vòng đời: nếu b vẫn giữ tham chiếu sau khi a rời khỏi phạm vi, đối tượng vẫn có thể còn sống.

### 2.2. Tham chiếu không nhất thiết giữ sống theo mọi mô hình

Trong tracing GC, một tham chiếu mạnh thường được lần theo khi collector duyệt object graph. Trong reference counting, tham chiếu có thể làm tăng bộ đếm. Trong mô hình ownership, một tham chiếu mượn không nhất thiết chuyển quyền sở hữu. Với con trỏ thô trong môi trường quản lý thủ công, sự tồn tại của con trỏ không tự bảo đảm vùng nhớ còn hợp lệ.

Do đó, từ "tham chiếu" chỉ mô tả cách truy cập; tác động lên vòng đời phải xem semantics của runtime.

## 3. Object graph và đường đi từ root

Trong một runtime tracing GC, collector cần xác định đối tượng nào còn reachable. Nó thường bắt đầu từ một tập điểm xuất phát được gọi là **GC roots**, rồi lần theo những tham chiếu mạnh mà runtime xem là có ý nghĩa.

Root có thể gồm:

- Biến cục bộ đang sống trong stack frame hoặc thanh ghi được runtime ghi nhận.
- Biến toàn cục và dữ liệu static đang hoạt động.
- Handle được runtime giữ.
- Trạng thái của task, thread, scheduler hoặc callback đang được giữ.
- Các đối tượng nền tảng/runtime quy định là root.

Tập root và cách quét phụ thuộc collector, runtime và trạng thái thực thi.

~~~mermaid
flowchart TD
    R["GC roots"] --> A["Đối tượng A"]
    R --> B["Đối tượng B"]
    A --> C["Đối tượng C"]
    C --> D["Đối tượng D"]
    B --> E["Đối tượng E"]
    X["Đối tượng X"] --> Y["Đối tượng Y"]
    Y --> X
~~~

Trong sơ đồ:

- A, B, C, D và E có đường tham chiếu mạnh từ root nên reachable.
- X và Y tham chiếu lẫn nhau nhưng không có đường mạnh từ root. Với tracing GC có khả năng thu gom chu trình, cả hai vẫn có thể được thu hồi.

### 3.1. Reachable và unreachable

- **Reachable:** có thể đi đến đối tượng từ root theo những loại cạnh mà collector xem là giữ sống.
- **Unreachable:** không có đường hợp lệ từ root đến đối tượng theo quy tắc collector.

Unreachable không có nghĩa bộ nhớ được giải phóng ngay lập tức. Collector có thể chạy sau, theo lịch hoặc theo ngưỡng áp lực bộ nhớ. Một số runtime còn có finalization, reference queue hoặc các pha xử lý bổ sung.

### 3.2. Đường tham chiếu gián tiếp

Một đối tượng không cần được giữ trực tiếp bởi biến toàn cục để sống lâu. Chỉ cần một chuỗi tham chiếu mạnh:

~~~text
Root
  -> GlobalRegistry
       -> ListenerList
            -> Callback
                 -> ViewModel
                      -> LargeCache
~~~

Nếu GlobalRegistry sống suốt tiến trình và không loại callback, toàn bộ chuỗi phía sau có thể giữ dữ liệu sống. Khi điều tra, cần tìm đường từ root đến đối tượng thay vì chỉ tìm nơi tạo đối tượng.

## 4. Tham chiếu mạnh (strong reference)

Trong runtime có semantics strong/weak, **tham chiếu mạnh** là tham chiếu được tính vào quy tắc giữ đối tượng sống. Trong tracing GC, nếu một đối tượng reachable qua đường mạnh từ root, collector không được thu hồi nó trong lần xác định reachability đó.

Ví dụ:

~~~text
root -> cache -> entry -> response
~~~

Nếu cache là root-reachable và mọi cạnh trên đều là strong, response tiếp tục reachable dù ứng dụng không còn cần nó.

### 4.1. Khi nào cần tham chiếu mạnh?

- Đối tượng phải tồn tại trong khi một thành phần đang sử dụng.
- Một cấu trúc dữ liệu sở hữu các phần tử của nó.
- Task cần giữ request context đến khi hoàn tất.
- Một session cần giữ trạng thái trong suốt phiên.
- Một cache chủ động giữ các giá trị để tái sử dụng.

Strong reference là cơ chế bình thường để bảo đảm dữ liệu cần thiết còn truy cập được. Vấn đề xuất hiện khi thời gian giữ tham chiếu dài hơn thời gian dữ liệu cần thiết.

### 4.2. Tham chiếu mạnh không nhất thiết là ownership

Một thành phần có thể giữ strong reference đến đối tượng mà nó không sở hữu về mặt nghiệp vụ. Ví dụ, listener registry giữ callback do một màn hình đăng ký. Registry có khả năng giữ callback sống, nhưng không nhất thiết là owner chịu trách nhiệm quyết định vòng đời màn hình.

**Khả năng giữ sống** và **trách nhiệm sở hữu** là hai câu hỏi khác nhau:

- Reachability hỏi: đối tượng còn đường truy cập mạnh không?
- Ownership hỏi: ai chịu trách nhiệm tạo, kết thúc, giải phóng hoặc quản lý quyền sử dụng?

Thiết kế tốt cần xác định cả hai.

## 5. Tham chiếu yếu (weak reference)

**Tham chiếu yếu (weak reference)** cho phép một thành phần giữ khả năng quan sát hoặc tìm đến đối tượng mà không tạo một đường giữ sống mạnh trong mô hình hỗ trợ weak references.

Nếu không còn strong path nào giữ đối tượng, collector có thể thu hồi đối tượng dù vẫn còn weak reference trỏ đến nó. Khi đó weak reference trở thành rỗng, cleared hoặc không còn nâng cấp được thành tham chiếu mạnh.

~~~mermaid
flowchart TD
    R["GC root"] --> A["Đối tượng A"]
    A -. strong .-> B["Đối tượng B"]
    W["Weak holder"] -. weak .-> B
    B --> C["Đối tượng C"]
~~~

Trong ví dụ, A giữ B sống qua cạnh mạnh. Weak holder có thể quan sát B nhưng bản thân cạnh yếu không giữ B sống. Nếu cạnh A → B bị bỏ và không còn đường mạnh khác, B cùng những đối tượng chỉ reachable từ B có thể trở thành ứng viên thu hồi.

### 5.1. Đọc weak reference

Một API weak reference thường có thao tác lấy đối tượng nếu nó vẫn còn sống:

~~~text
target = weak_ref.get()

nếu target tồn tại:
    sử_dụng(target)
ngược_lại:
    xử_lý_trường_hợp_đã_thu_hồi()
~~~

Trong một số runtime, get() tạo ra strong reference tạm thời hoặc handle mạnh để bảo đảm đối tượng không bị thu hồi trong lúc sử dụng. Một số mô hình cung cấp thao tác upgrade/lock tương đương.

Không nên giả định mọi weak API có cùng semantics. Cần đọc hợp đồng về atomicity, thời điểm clear và khả năng nâng cấp.

### 5.2. Weak reference không phải cách thay thế ownership

Nếu một đối tượng bắt buộc phải tồn tại để hoàn thành công việc, không nên chỉ giữ weak reference rồi hy vọng nó còn sống. Thành phần sử dụng cần có strong reference/lease/ownership trong suốt khoảng thời gian thao tác.

Weak reference phù hợp khi đối tượng là tùy chọn: nếu còn sống thì dùng, nếu đã được thu hồi thì có thể tạo lại hoặc bỏ qua.

### 5.3. Weak reference không tự làm dữ liệu biến mất đúng lúc

Weak reference chỉ không giữ đối tượng sống theo semantics tương ứng. Nó không quy định collector chạy lúc nào, không xóa dữ liệu ngay và không đóng tài nguyên ngoài bộ nhớ. Nếu đối tượng giữ socket, file hoặc đăng ký hệ thống, vẫn cần cleanup theo cơ chế phù hợp.

## 6. Các loại tham chiếu và semantics phụ thuộc runtime

Không phải mọi nền tảng đều có cùng bộ loại tham chiếu. Một số runtime chỉ cung cấp strong và weak; một số có thêm soft, phantom-like, unowned hoặc non-owning handles.

| Loại | Tác động thường gặp đến vòng đời | Cách sử dụng thường gặp | Lưu ý |
|---|---|---|---|
| **Strong** | Có thể giữ đối tượng reachable/sống | Quan hệ sở hữu hoặc sử dụng bắt buộc | Phải tránh giữ lâu ngoài nhu cầu |
| **Weak** | Không giữ đối tượng sống trong tracing GC | Cache tùy chọn, listener/owner liên kết lỏng | Phải xử lý trường hợp target đã biến mất |
| **Soft** | Một số runtime giữ đối tượng đến khi có áp lực bộ nhớ | Cache có thể bị thu hồi | Chính sách phụ thuộc runtime; không nên dùng làm cache policy duy nhất |
| **Phantom-like** | Không cho truy cập payload theo cách weak get thông thường; hỗ trợ thông báo/cleanup sau điều kiện vòng đời nhất định | Theo dõi thu hồi hoặc phối hợp tài nguyên | Thời điểm và finalization semantics rất đặc thù |
| **Unowned/unsafe non-owning** | Không giữ sống và có thể không kiểm tra target còn hợp lệ | Liên kết vòng đời được bảo đảm từ nơi khác | Dùng sai có thể gây truy cập bộ nhớ không hợp lệ |

Tên gọi và hành vi cụ thể không phổ quát. Chẳng hạn, soft references có chính sách rất khác nhau giữa các môi trường; phantom references là khái niệm đặc thù ở một số nền tảng. Bài học dùng chúng để so sánh, không giả định runtime nào cũng hỗ trợ.

## 7. Strong path, weak edge và object graph

Một object graph có thể có nhiều loại cạnh. Khi xác định reachability, collector chỉ xem những cạnh được định nghĩa là giữ sống.

~~~mermaid
flowchart LR
    ROOT["Root"] --> A["A"]
    A --> B["B"]
    B -. weak .-> C["C"]
    ROOT --> D["D"]
    D --> C
    C --> E["E"]
~~~

Trong sơ đồ:

- C reachable qua D → C nếu cạnh đó là strong.
- Cạnh B ⇢ C là weak, không tự giữ C sống.
- Nếu D → C bị loại bỏ và không có strong path khác, C và E có thể trở thành unreachable.

### 7.1. Chỉ một đường mạnh cũng đủ giữ sống

Một đối tượng có thể có hàng trăm weak references nhưng chỉ cần một strong path từ root là vẫn reachable. Vì vậy, chuyển một cạnh từ strong sang weak không giúp thu hồi nếu còn đường mạnh khác.

### 7.2. Weak reference có thể giữ metadata

Weak holder vẫn là một đối tượng sống. Nó có thể giữ metadata, khóa tra cứu hoặc callback xử lý khi target biến mất. Nếu holder được lưu trong registry toàn cục mà không được dọn, số lượng weak entries vẫn có thể tăng dù target đã bị thu hồi.

Do đó, weak reference giảm khả năng giữ target sống nhưng không tự quản lý dung lượng của cấu trúc chứa weak references.

### 7.3. Một đối tượng được giữ sống qua chuỗi dài

Khi thấy đối tượng lớn còn sống, hãy lần ngược đường tham chiếu:

1. Tìm root hoặc owner đang sống.
2. Tìm container giữ tham chiếu.
3. Tiếp tục theo từng trường/entry đến target.
4. Xác định cạnh nào thật sự strong.
5. Hỏi vì sao container vẫn giữ cạnh đó.
6. Xác định thời điểm và thao tác có thể loại bỏ cạnh.

Đây là cách đọc heap graph hoặc memory snapshot hiệu quả hơn việc chỉ nhìn kích thước đối tượng.

## 8. Chu trình tham chiếu

Hai hoặc nhiều đối tượng có thể tham chiếu lẫn nhau:

~~~mermaid
flowchart LR
    A["Đối tượng A"] --> B["Đối tượng B"]
    B --> A
~~~

Chu trình không nhất thiết là lỗi. Ví dụ, hai đối tượng mô tả quan hệ cha-con hoặc hai node của một đồ thị có thể cần tham chiếu hai chiều.

Vấn đề vòng đời phụ thuộc mô hình quản lý bộ nhớ:

- **Tracing GC:** nếu chu trình không reachable từ root, collector có thể thu hồi toàn bộ chu trình.
- **Reference counting thuần:** mỗi đối tượng có thể còn count do tham chiếu từ đối tượng kia; chu trình có thể không được giải phóng nếu không có cycle collector hoặc cơ chế phá vòng.
- **Ownership model:** hệ thống có thể yêu cầu một chiều sở hữu mạnh và chiều còn lại là borrow/weak/non-owning để tránh vòng ownership.
- **Quản lý thủ công:** người thiết kế phải xác định thời điểm phá liên kết và giải phóng.

### 8.1. Chu trình không đồng nghĩa memory leak trong mọi GC

Trong tracing collector, collector đánh dấu từ root chứ không chỉ đếm số tham chiếu. Một chu trình không có strong path từ root vẫn có thể bị thu gom.

~~~mermaid
flowchart TD
    R["GC roots"] --> A["A"]
    A --> B["B"]
    B --> A
    X["X"] --> Y["Y"]
    Y --> X
~~~

Ở đây A/B reachable từ root nên sống. X/Y chỉ giữ nhau và không có đường từ root; tracing GC có thể thu hồi X/Y.

### 8.2. Chu trình trong reference counting

Trong reference counting thuần, mỗi đối tượng tăng bộ đếm khi nhận tham chiếu sở hữu và giảm khi tham chiếu bị bỏ. Nếu A và B cùng giữ nhau, bộ đếm có thể không về 0 dù bên ngoài không còn ai dùng chúng.

Các giải pháp có thể gồm:

- Dùng weak reference ở một chiều của quan hệ.
- Có cycle detector hoặc collector bổ sung.
- Thiết kế ownership theo cây/đồ thị có hướng rõ.
- Chủ động phá liên kết khi kết thúc phiên.

Không nên kết luận mọi runtime dùng reference counting đều không thu gom được chu trình; nhiều hệ thống kết hợp bộ đếm với cycle collector hoặc cơ chế khác.

## 9. Weak map, weak key và ephemeron-like semantics

Một use case phổ biến của weak reference là gắn metadata với đối tượng mà không muốn metadata làm đối tượng đó sống lâu hơn.

Ví dụ, một công cụ phân tích muốn lưu thông tin phụ cho mỗi đối tượng:

~~~text
metadata_by_object[object] = metadata
~~~

Nếu map giữ key mạnh, object có thể không bao giờ được thu hồi chỉ vì metadata map vẫn còn. Một **weak-key map** có thể cho phép key không bị giữ sống bởi map.

### 9.1. Weak-key map không phải map thường với weak pointer đơn giản

Khi key bị thu hồi, entry cần được loại bỏ hoặc trở nên không còn quan sát được. Nhưng value có thể tham chiếu ngược lại key. Khi đó nếu value được giữ mạnh bởi map, quan hệ có thể vô tình giữ key sống tùy semantics triển khai.

Một số runtime dùng **ephemeron-like semantics** để xử lý quan hệ key-value yếu một cách phù hợp: value chỉ được xem là reachable thông qua entry khi key đã reachable độc lập theo quy tắc collector. Chi tiết thuật toán và API phụ thuộc runtime.

~~~mermaid
flowchart TD
    M["Weak-key map"] -. weak key .-> K["Key object"]
    M --> V["Value / metadata"]
    V --> K
    R["Root độc lập"] --> K
~~~

Sơ đồ nhấn mạnh tình huống value tham chiếu ngược key. Nếu không có semantics phù hợp, đường M → V → K có thể làm key sống ngoài ý muốn. Weak map/ephemeron được thiết kế để xử lý loại quan hệ này theo quy tắc riêng.

### 9.2. Khi nào dùng weak-key map?

- Metadata gắn với đối tượng mà không muốn thay đổi vòng đời đối tượng.
- Cache theo identity đối tượng.
- Bảng phụ trợ của debugger/profiler.
- Lưu thông tin bổ sung cho node hoặc component mà owner thực sự nằm nơi khác.

Không dùng weak-key map cho dữ liệu nghiệp vụ bắt buộc phải tồn tại. Khi key biến mất, entry có thể biến mất theo; dữ liệu cần lưu bền vững phải có owner rõ ràng.

## 10. Cache và memory retention

Cache thường cố ý giữ dữ liệu sống để tăng tốc. Nhưng nếu không có chính sách giới hạn, cache có thể trở thành nguồn memory retention.

### 10.1. Cache mạnh

Cache mạnh giữ strong reference đến entry:

~~~text
GlobalCache -> Key -> CachedValue
~~~

Khi GlobalCache sống suốt tiến trình, CachedValue có thể tiếp tục reachable. Cần chính sách:

- Giới hạn số entry hoặc tổng byte.
- TTL hoặc thời gian không được truy cập.
- LRU/LFU hoặc chính sách thay thế.
- Invalidation khi dữ liệu gốc thay đổi.
- Xóa cache khi phiên/tenant kết thúc.

### 10.2. Weak cache

Weak cache không giữ target sống chỉ vì cache đang tham chiếu yếu đến nó. Điều này hữu ích khi cache chỉ là tối ưu: nếu đối tượng còn sống thì tái sử dụng, nếu đã thu hồi thì tạo lại.

Nhược điểm:

- Hit rate phụ thuộc hoạt động của collector và áp lực bộ nhớ.
- Entry có thể biến mất bất kỳ lúc nào theo semantics.
- Không phù hợp khi cần đảm bảo dữ liệu luôn có sẵn.
- Metadata/entry của cache vẫn cần được dọn và giới hạn.

### 10.3. Soft cache

Một số runtime có soft references với chính sách giữ đối tượng đến khi có áp lực bộ nhớ. Đây không phải một TTL hoặc LRU thay thế. Hành vi phụ thuộc collector, runtime và áp lực bộ nhớ; có thể khó dự đoán và không phù hợp với yêu cầu cache có latency/hit rate ổn định.

Với cache production, thường nên dùng cache có giới hạn dung lượng và chính sách eviction rõ ràng. Weak/soft reference có thể là một phần của thiết kế khi semantics phù hợp, nhưng không thay thế chính sách cache.

## 11. Listener, callback và registry gây giữ dữ liệu ngoài ý muốn

Một listener registry thường giữ tham chiếu đến callback để gọi khi có sự kiện. Callback có thể giữ tham chiếu đến đối tượng đăng ký:

~~~text
GlobalEventBus
    -> ListenerList
        -> Callback
            -> UIComponent
                -> ViewModel
                    -> DataCache
~~~

Nếu UIComponent đã đóng nhưng không hủy đăng ký, GlobalEventBus có thể tiếp tục giữ toàn bộ chuỗi dữ liệu sống.

### 11.1. Cách phòng tránh

- Hủy đăng ký khi component kết thúc vòng đời.
- Dùng subscription handle có scope và tự cleanup.
- Dùng weak listener nếu API và semantics phù hợp.
- Tránh callback giữ closure capture quá nhiều dữ liệu.
- Kiểm tra callback đã xếp hàng khi component bị hủy.
- Đặt owner rõ ràng cho registry và subscriber.

### 11.2. Weak listener không giải quyết mọi lỗi

Weak listener có thể tránh việc event bus giữ subscriber sống. Nhưng nếu callback đã được lấy ra khỏi registry và đưa vào queue dưới dạng strong reference, nó vẫn có thể giữ subscriber sống cho đến khi được xử lý hoặc hủy.

Ngoài ra, callback có thể truy cập một tài nguyên đã bị đóng nếu vòng đời không được đồng bộ. Weak reference ngăn giữ sống, không thay thế cancellation hoặc lifecycle coordination.

## 12. Ownership, borrowing và reachability

**Ownership** mô tả ai chịu trách nhiệm quản lý vòng đời hoặc quyền giải phóng tài nguyên. **Borrowing** mô tả quyền sử dụng tạm thời mà không nhất thiết nhận ownership. **Reachability** mô tả có đường truy cập đến đối tượng theo semantics runtime.

| Khái niệm | Trọng tâm | Câu hỏi |
|---|---|---|
| Strong reference | Giữ sống trong mô hình strong/weak | Có đường mạnh nào còn tồn tại không? |
| Weak reference | Quan sát mà không giữ sống | Target có còn tồn tại không? |
| Ownership | Trách nhiệm quản lý vòng đời | Ai quyết định khi nào kết thúc/giải phóng? |
| Borrow | Quyền sử dụng tạm thời | Tham chiếu còn hợp lệ trong khoảng nào? |
| Scope | Phạm vi tên hoặc khối thực thi | Tên có thể được dùng ở đâu? |
| Lifetime | Khoảng thời gian dữ liệu hợp lệ | Dữ liệu tồn tại đến khi nào? |

Một biến rời khỏi scope không nhất thiết làm đối tượng được thu hồi nếu còn strong reference khác. Một weak reference còn nằm trong scope cũng không nhất thiết giữ đối tượng sống. Một borrow không nên vượt lifetime của owner dù địa chỉ vẫn còn tình cờ đọc được.

### 12.1. Mô hình ownership đơn nhất và chia sẻ

Một số hệ thống yêu cầu một owner chính và các borrow có thời hạn. Khi cần chia sẻ ownership, chúng có thể dùng reference counting hoặc shared ownership. Weak reference thường được dùng để tạo liên kết không sở hữu, tránh vòng strong ownership.

Ví dụ:

~~~text
Parent --strong/owns--> Child
Child  --weak/non-owning--> Parent
~~~

Quan hệ này có thể giữ Child sống trong khi Parent sở hữu nó, nhưng Child không tự giữ Parent sống thông qua chiều ngược lại.

### 12.2. Không trộn semantics giữa các runtime

Một weak pointer trong hệ thống ownership có thể trở thành không hợp lệ và cần upgrade/lock. Một weak reference trong tracing GC có thể được clear khi collector xử lý. Một con trỏ raw không phải weak reference an toàn chỉ vì nó không tăng reference count.

Khi dùng API, cần hiểu:

- Có kiểm tra target còn sống không?
- Việc upgrade có nguyên tử không?
- Target có được giữ mạnh trong lúc dùng không?
- Khi nào weak reference được clear?
- Có callback/queue thông báo khi target biến mất không?

## 13. Finalization, cleanup và phantom-like references

Khi một đối tượng không còn reachable, một số runtime có thể hỗ trợ finalizer, destructor, cleanup callback hoặc reference queue. Các cơ chế này không đồng nhất.

### 13.1. Finalizer không phải destructor xác định thời điểm

Trong một số GC, finalizer có thể được gọi sau khi đối tượng trở nên đủ điều kiện thu hồi. Nhưng thời điểm gọi có thể không xác định, có thể trì hoãn hoặc không chạy nếu tiến trình kết thúc bất thường.

Do đó, không nên dựa vào finalizer để:

- Đóng socket/file đúng hạn.
- Trả lock hoặc transaction.
- Hoàn tất ghi dữ liệu quan trọng.
- Giải phóng tài nguyên cần được trả ngay.

Các tài nguyên cần thời điểm cleanup rõ ràng nên dùng close/dispose/RAII/scope guard hoặc cơ chế ownership xác định của runtime.

### 13.2. Resurrection

Một số mô hình finalization có thể cho phép đối tượng được đưa trở lại vùng reachable trong lúc finalizer chạy, ví dụ finalizer lưu tham chiếu đối tượng vào một biến toàn cục. Hiện tượng này thường được gọi là **resurrection**.

Resurrection làm vòng đời phức tạp:

- Đối tượng có thể sống lại nhưng trạng thái có thể đã dở dang.
- Finalizer không nhất thiết chạy lần thứ hai.
- Tài nguyên phụ thuộc có thể đã được đóng hoặc không còn hợp lệ.
- Collector có thể cần thêm chu kỳ để xác định đối tượng có thể thu hồi.

Không nên thiết kế logic nghiệp vụ dựa trên resurrection.

### 13.3. Phantom-like references và cleanup queue

Một số runtime cung cấp tham chiếu dạng phantom hoặc cơ chế queue thông báo khi đối tượng đã đi qua một giai đoạn nhất định của vòng đời. Cơ chế này thường không cho phép lấy lại đối tượng để dùng như weak get thông thường.

Mục tiêu có thể là phát hiện đối tượng sắp/đã được thu hồi để cập nhật metadata hoặc phối hợp cleanup tài nguyên ngoài. Thời điểm, thứ tự với finalizer và điều kiện enqueue là đặc thù của runtime.

Đây là cơ chế nâng cao. Không nên dùng nếu một API close/dispose xác định có thể đáp ứng yêu cầu đơn giản hơn.

## 14. Reference counting và tracing GC: khác biệt về giữ sống

Hai họ cơ chế phổ biến có cách xác định vòng đời khác nhau.

| Tiêu chí | Reference counting | Tracing GC |
|---|---|---|
| Cách theo dõi | Đếm các tham chiếu sở hữu/được tính | Duyệt từ roots qua các cạnh giữ sống |
| Thu hồi thường gặp | Khi bộ đếm về 0 | Khi đối tượng không reachable theo quy tắc collector |
| Chu trình | Có thể giữ nhau sống nếu không có cycle collector | Có thể thu gom chu trình không reachable |
| Chi phí | Cập nhật bộ đếm khi tham chiếu thay đổi | Chi phí quét/đánh dấu/di chuyển tùy collector |
| Weak reference | Không làm tăng strong count theo semantics | Không tạo cạnh strong khi collector duyệt |
| Thời điểm giải phóng | Có thể gần thời điểm count về 0, nhưng destructor/cleanup vẫn có quy tắc riêng | Thường không xác định chính xác thời điểm collector chạy |

### 14.1. Reference counting

Mô hình đơn giản:

~~~text
strong_count(object) = số tham chiếu sở hữu đang được tính

khi tạo strong reference:
    tăng count

khi bỏ strong reference:
    giảm count

nếu count == 0:
    thu hồi object theo cơ chế
~~~

Weak reference thường không làm tăng strong count. Khi strong count về 0, weak handle có thể được đánh dấu hết hiệu lực. Một số implementation cần control block tồn tại lâu hơn đối tượng để theo dõi weak handles.

### 14.2. Tracing GC

Tracing collector có thể đánh dấu đối tượng bắt đầu từ roots và lần theo cạnh mạnh. Những đối tượng không được đánh dấu có thể được thu hồi theo pha của collector. Cạnh weak thường được xử lý riêng, chẳng hạn clear nếu target không còn reachable theo quy tắc.

Một tham chiếu mạnh trong trường dữ liệu có thể giữ toàn bộ đồ thị phía sau sống. Vì vậy, một entry nhỏ trong registry có thể giữ một lượng lớn bộ nhớ gián tiếp.

### 14.3. Runtime lai

Một runtime có thể kết hợp reference counting với tracing cycle collector, hoặc dùng tracing GC cho object nhưng quản lý thủ công tài nguyên ngoài heap. Không nên ép mọi runtime vào một trong hai mô hình thuần túy.

## 15. Memory leak và retention do tham chiếu

Memory leak theo nghĩa thực tế thường xảy ra khi bộ nhớ không còn cần cho mục đích ứng dụng nhưng vẫn bị giữ hoặc không được trả về theo kỳ vọng.

Trong GC runtime, đối tượng vẫn reachable nên collector không thể thu hồi dù logic nghiệp vụ đã quên nó. Đây thường được gọi là **unintended retention** hoặc memory leak do tham chiếu.

Các nguồn phổ biến:

| Nguồn giữ | Ví dụ | Cách khắc phục |
|---|---|---|
| Global registry | Handler không bao giờ bị xóa | Hủy đăng ký, giới hạn registry |
| Cache không giới hạn | Mỗi key mới được giữ mãi | TTL, LRU, size/byte cap |
| Listener | Component đã đóng vẫn được event bus giữ | Unsubscribe, scoped subscription |
| Task queue | Task bị treo giữ context và payload lớn | Timeout, cancellation, queue bounds |
| Closure capture | Callback giữ toàn bộ đối tượng bên ngoài | Capture tối thiểu, weak/non-owning capture khi đúng semantics |
| Thread-local state | Worker tái sử dụng giữ context request cũ | Reset TLS/context khi task kết thúc |
| Static collection | Danh sách toàn cục tích lũy dữ liệu | Xóa theo vòng đời và chính sách retention |

### 15.1. Memory leak không nhất thiết là mất mọi tham chiếu

Trong GC, leak thường có thể quan sát được qua một strong path vẫn tồn tại. Đối tượng không mất dấu; nó được giữ quá lâu. Ngược lại, trong quản lý thủ công, mất mọi con trỏ đến vùng cấp phát mà không giải phóng cũng có thể gây leak dù không còn cách truy cập.

Hai tình huống khác nhau:

- **Unintended retention:** vẫn còn đường tham chiếu nhưng không còn cần.
- **Lost allocation:** vùng nhớ đã cấp phát nhưng không còn handle/con trỏ để giải phóng.

### 15.2. Cách điều tra

1. Chụp heap snapshot ở các thời điểm tương đương sau khi tải đã ổn định.
2. So sánh số lượng và tổng kích thước của loại đối tượng tăng liên tục.
3. Chọn một đối tượng đại diện và xem retaining path.
4. Tìm root gần nhất và container đang giữ tham chiếu.
5. Xác định entry/lifecycle nào đáng lẽ phải được xóa.
6. Kiểm tra weak/strong semantics của đường tham chiếu.
7. Lặp lại workload sau khi sửa và so sánh memory retained.

Không nên chỉ dựa vào tổng heap size sau một lần chạy. GC có thể chưa chạy, allocator có thể giữ vùng đã thu hồi để tái sử dụng và bộ nhớ resident có thể không giảm ngay.

## 16. Đồng thời và race khi dùng weak reference

Weak reference thường tạo ra một câu hỏi: target có thể biến mất giữa lúc kiểm tra và lúc sử dụng không?

Ví dụ không an toàn theo một số mô hình:

~~~text
nếu weak_ref.is_alive():
    target = weak_ref.get()
    target.use()
~~~

Nếu is_alive() và get() là hai thao tác riêng, target có thể bị thu hồi giữa chúng. Một API an toàn hơn thường cung cấp thao tác upgrade/lock để lấy strong reference tạm thời theo một bước nguyên tử hoặc theo hợp đồng bảo đảm.

~~~text
target = weak_ref.upgrade()

nếu target tồn tại:
    target.use()  // target được giữ sống trong phạm vi strong handle
~~~

Tên API chỉ minh họa; cần dùng đúng thao tác mà runtime cung cấp.

### 16.1. Weak callback và queue

Một callback được lưu trong queue có thể đã được chuyển từ weak reference sang strong reference khi dispatcher lấy nó ra. Nếu owner kết thúc ngay sau đó, callback vẫn có thể chạy. Cần xác định cancellation và lifecycle semantics cho callback đang chờ hoặc đang chạy.

### 16.2. Không dùng weak reference thay cho synchronization

Weak reference giải quyết một phần vấn đề giữ sống. Nó không bảo vệ trạng thái mutable khỏi race condition, không đảm bảo thứ tự và không thay thế lock, atomic operation, message passing hoặc ownership transfer.

## 17. Chọn strong hay weak reference

| Câu hỏi | Nếu câu trả lời là Có | Hướng cân nhắc |
|---|---|---|
| Thành phần cần đối tượng tồn tại để hoàn thành công việc? | Có | Strong reference/ownership/lease trong suốt thao tác |
| Đối tượng chỉ là cache tùy chọn, có thể tạo lại? | Có | Weak cache có thể phù hợp |
| Registry không nên quyết định vòng đời subscriber? | Có | Weak listener hoặc explicit unsubscribe |
| Quan hệ hai chiều dễ tạo vòng ownership? | Có | Một chiều strong/owning, chiều kia weak/borrow nếu hợp đồng cho phép |
| Dữ liệu phải được giữ đến một deadline? | Có | Strong ownership và chính sách hết hạn rõ, không dựa vào weak/soft |
| Tài nguyên cần đóng đúng thời điểm? | Có | Cleanup xác định; không dựa vào GC hoặc weak references |
| Đối tượng được dùng ngay sau khi lấy từ weak handle? | Có | Upgrade thành strong handle trước khi dùng |

### 17.1. Weak không phải lựa chọn mặc định tốt hơn

Nếu mọi nơi đều dùng weak reference, đối tượng có thể biến mất giữa quá trình xử lý, dẫn đến logic phức tạp và lỗi "đã thu hồi". Strong reference là lựa chọn đúng khi thành phần thực sự cần giữ đối tượng sống.

Mục tiêu là đặt **độ mạnh của tham chiếu khớp với hợp đồng vòng đời**, không phải giảm strong reference càng nhiều càng tốt.

### 17.2. Dùng explicit lifecycle khi cần kết thúc xác định

Với session, transaction, subscription, file hoặc socket, nên có API đóng/hủy rõ ràng. Tham chiếu yếu có thể hỗ trợ tránh giữ object ngoài ý muốn, nhưng không thay thế thao tác kết thúc nghiệp vụ.

## 18. Tình huống thực tế: listener giữ một màn hình đã đóng

Một ứng dụng có EventBus sống suốt vòng đời tiến trình. Màn hình A đăng ký listener để nhận sự kiện cập nhật. Listener capture ViewModel, còn ViewModel giữ dữ liệu màn hình và cache ảnh.

~~~mermaid
flowchart TD
    ROOT["Application root"] --> BUS["EventBus"]
    BUS --> LIST["Listener registry"]
    LIST --> CB["Callback"]
    CB --> VM["ViewModel A"]
    VM --> DATA["State và cache ảnh"]
    SCREEN["Màn hình A"] -. owner lifecycle .-> VM
~~~

Khi người dùng đóng màn hình, UI không còn hiển thị nhưng EventBus vẫn giữ callback. Vì callback giữ ViewModel, ViewModel và cache ảnh tiếp tục reachable.

### Phân tích

1. Đối tượng lớn còn sống không nhất thiết do GC hoạt động sai.
2. Retaining path bắt đầu từ Application root qua EventBus và listener registry.
3. Cạnh giữ sống là callback → ViewModel → cache.
4. Màn hình kết thúc nhưng đăng ký chưa được hủy.
5. Cần đồng bộ lifecycle với subscription.

### Cách sửa

- Hủy subscription khi màn hình hoặc ViewModel kết thúc.
- Dùng subscription handle có cleanup theo scope.
- Nếu phù hợp, dùng weak listener để registry không giữ subscriber sống.
- Nếu callback đã được xếp hàng, kiểm tra cancellation trước khi thực thi.
- Đo lại heap snapshot sau khi mở/đóng màn hình lặp nhiều lần.

Weak listener không tự đóng cache hay tài nguyên của ViewModel. Nếu ViewModel còn strong reference từ task, cache hoặc registry khác, nó vẫn sống.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| “Đối tượng ra khỏi scope là được thu hồi.” | Nó có thể còn strong path từ cache, callback, task hoặc root khác. |
| “Chỉ biến toàn cục mới giữ đối tượng sống.” | Một chuỗi tham chiếu gián tiếp từ root cũng đủ. |
| “Weak reference là tham chiếu bị lỗi.” | Nó là cơ chế có semantics riêng, cho phép quan sát mà không giữ target sống trong mô hình hỗ trợ. |
| “Có weak reference thì target sẽ được thu hồi ngay.” | Thời điểm thu hồi phụ thuộc collector/runtime và các strong path còn lại. |
| “Chuyển một cạnh thành weak là giải quyết mọi retention.” | Có thể còn strong path khác; cần xem toàn bộ retaining graph. |
| “Chu trình tham chiếu luôn gây leak.” | Tracing GC có thể thu gom chu trình không reachable; reference counting thuần có thể gặp vấn đề. |
| “Weak reference giải quyết ownership.” | Nó chỉ thay đổi tác động giữ sống; ownership và cleanup vẫn cần xác định. |
| “Soft reference là cache có TTL.” | Chính sách soft reference phụ thuộc runtime và áp lực bộ nhớ, không tương đương TTL/LRU. |
| “Finalizer bảo đảm tài nguyên sẽ được đóng đúng lúc.” | Finalization có thể trì hoãn hoặc không chạy khi kết thúc bất thường. |
| “Kiểm tra weak reference còn sống rồi dùng là luôn an toàn.” | Cần thao tác upgrade/lock có semantics phù hợp để tránh race. |
| “GC runtime không có memory leak.” | Đối tượng còn reachable nhưng không còn cần vẫn gây memory retention. |
| “Weak listener làm component được cleanup.” | Nó không thay thế lifecycle, cancellation và đóng tài nguyên. |

## 20. Bài tập vận dụng

### Bài 1 — Tìm đường giữ sống

Cho đồ thị:

~~~text
GlobalRoot -> Registry -> Listener -> Callback -> Component -> ImageCache
WeakObserver - - weak - -> Component
~~~

Component đã bị đóng nhưng vẫn còn trong heap. Hãy:

1. Chỉ ra retaining path mạnh.
2. Giải thích vì sao WeakObserver không giữ Component sống.
3. Nêu thao tác cần thực hiện để loại bỏ retaining path.
4. Vì sao xóa WeakObserver không giải quyết vấn đề?

**Đáp án định hướng:** Strong path bắt đầu ở GlobalRoot. Cần hủy listener hoặc loại callback khỏi registry; WeakObserver không tạo strong path nên không phải nguyên nhân giữ Component.

### Bài 2 — Chu trình và mô hình quản lý bộ nhớ

Hai đối tượng A và B tham chiếu mạnh lẫn nhau, không còn root bên ngoài.

- Tracing GC có thể xử lý ra sao?
- Reference counting thuần có thể gặp vấn đề gì?
- Đề xuất cách thiết kế quan hệ hai chiều với ownership một chiều.

### Bài 3 — Weak-key map và tham chiếu ngược

Một weak-key map giữ key yếu nhưng value lại tham chiếu mạnh đến key. Hãy giải thích vì sao một map thông thường có thể vô tình giữ key sống. Nêu vai trò của ephemeron-like semantics và vì sao không nên tự giả định mọi weak map đều có cùng hành vi.

### Bài 4 — Cache mạnh hay cache yếu?

Một cache lưu kết quả tính toán đắt tiền, có thể tạo lại nhưng việc tạo lại mất 2 giây. So sánh:

- Strong cache có giới hạn dung lượng và eviction.
- Weak cache.
- Soft reference cache trong runtime có hỗ trợ.

Đề xuất tiêu chí lựa chọn theo hit rate, latency, memory budget và khả năng tạo lại.

### Bài 5 — Weak reference và race

Một luồng kiểm tra weak reference còn sống, rồi một luồng khác làm mất strong owner trước khi luồng thứ nhất gọi get(). Hãy mô tả race và đề xuất cách dùng thao tác upgrade/lock hoặc strong handle tạm thời.

### Bài 6 — Phân biệt retention và lost allocation

Cho hai tình huống:

- A: cache toàn cục vẫn giữ đối tượng không còn cần.
- B: chương trình cấp phát vùng nhớ thủ công rồi mất con trỏ mà không giải phóng.

Phân biệt unintended retention với lost allocation. Nêu công cụ hoặc dữ liệu phù hợp để điều tra từng trường hợp.

### Bài 7 — Finalization và tài nguyên

Một đối tượng sở hữu socket và chỉ đóng socket trong finalizer. Hãy giải thích các rủi ro về thời điểm, shutdown bất thường và resurrection. Đề xuất một hợp đồng cleanup xác định.

## 21. Checklist khảo sát quan hệ giữ dữ liệu sống

Khi điều tra vòng đời một đối tượng hoặc thiết kế API tham chiếu, hãy hỏi:

1. **Đối tượng được tạo ở đâu và ai sở hữu?** Vòng đời nghiệp vụ là gì?
2. **Root nào có thể giữ đối tượng sống?** Stack, global, handle, task, queue hay runtime registry?
3. **Retaining path hiện tại là gì?** Có thể lần từ root qua container và callback đến đối tượng không?
4. **Cạnh nào là strong, weak hoặc non-owning?** Semantics có đúng với runtime này không?
5. **Đối tượng còn cần thiết không?** Nếu không, thành phần nào phải xóa tham chiếu?
6. **Có chu trình không?** Runtime là tracing GC, reference counting, hybrid hay ownership-based?
7. **Weak target được lấy an toàn thế nào?** Có thao tác upgrade/lock giữ strong handle tạm thời không?
8. **Cache có giới hạn không?** TTL, eviction, byte cap và invalidation đã rõ chưa?
9. **Listener/callback có lifecycle không?** Hủy đăng ký, queue và cancellation được xử lý ra sao?
10. **Weak map xử lý value tham chiếu ngược key thế nào?** Có ephemeron semantics không?
11. **Finalization có bị dùng để đóng tài nguyên quan trọng không?** Có close/dispose xác định không?
12. **Dữ liệu có bị giữ bởi task/worker không?** Request context và callback đã kết thúc chưa?
13. **Có thể quan sát retaining path không?** Heap snapshot, allocation profile và số lượng entry có sẵn không?
14. **Đã kiểm tra sau khi workload kết thúc chưa?** Đối tượng còn sống có thực sự cần thiết hay chỉ chưa được cleanup?

Tham chiếu mạnh, tham chiếu yếu và ownership mô tả những khía cạnh khác nhau của vòng đời bộ nhớ. Một đối tượng còn sống khi runtime có lý do giữ nó theo mô hình quản lý bộ nhớ; trong tracing GC, lý do đó thường thể hiện qua đường tham chiếu mạnh từ root. Weak reference giúp quan sát mà không tự giữ target sống, nhưng không thay thế ownership, cancellation hay cleanup xác định. Khi hiểu rõ **object graph, retaining path, semantics tham chiếu và vòng đời nghiệp vụ**, ta có thể ngăn memory retention và thiết kế quan hệ dữ liệu an toàn trên nhiều loại runtime.
