# Vai trò của bộ cấp phát hệ thống và bộ cấp phát trong runtime

## 1. Vì sao chương trình cần bộ cấp phát bộ nhớ?

Khi một chương trình chạy, nó cần vùng nhớ để lưu đối tượng, buffer, cấu trúc dữ liệu, trạng thái của luồng, dữ liệu đọc từ file và kết quả xử lý. Một số vùng nhớ có kích thước và thời gian sống xác định từ trước; nhiều vùng khác chỉ được biết khi chương trình đang chạy. Chương trình vì vậy cần cơ chế **cấp phát (allocation)** và **thu hồi (deallocation/reclamation)** bộ nhớ.

Nếu mỗi thành phần tự yêu cầu hệ điều hành cấp một vùng nhớ riêng cho từng đối tượng nhỏ, chi phí quản lý có thể rất lớn. Ngược lại, nếu một bộ cấp phát gom nhiều yêu cầu nhỏ vào các vùng lớn, nó có thể tái sử dụng bộ nhớ nhanh hơn và giảm số lần phải tương tác với hệ điều hành. Runtime còn có thể chọn cách quản lý phù hợp với loại đối tượng, vòng đời và mô hình thực thi của chương trình.

Bài học thuộc chương **Cấp phát bộ nhớ** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là phân biệt **bộ cấp phát hệ thống/native allocator** với **bộ cấp phát chuyên biệt trong runtime**, đồng thời hiểu lớp quản lý bộ nhớ ảo của hệ điều hành nằm bên dưới hai cơ chế đó.

### Những khái niệm nền tảng

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Allocation** | Yêu cầu một vùng nhớ có kích thước và alignment phù hợp |
| **Deallocation** | Trả vùng nhớ về bộ cấp phát để tái sử dụng hoặc thu hồi |
| **Allocator** | Thành phần quản lý các vùng nhớ và đáp ứng yêu cầu cấp phát/thu hồi |
| **Native/system allocator** | Bộ cấp phát tổng quát của môi trường nền tảng, thường phục vụ ứng dụng và runtime |
| **Runtime allocator** | Bộ cấp phát do runtime quản lý hoặc chuyên biệt hóa theo loại đối tượng/mô hình thực thi |
| **Virtual memory manager** | Cơ chế OS quản lý không gian địa chỉ ảo, ánh xạ trang, quyền và tài nguyên bộ nhớ vật lý |
| **Heap** | Vùng/miền bộ nhớ dùng cho cấp phát động theo mô hình của runtime hoặc allocator |
| **Arena/pool** | Vùng hoặc nhóm vùng được quản lý theo chiến lược cấp phát và vòng đời nhất định |

**Lưu ý về thuật ngữ:** tài liệu khác nhau có thể gọi `malloc` là system allocator, gọi heap của OS là system heap, hoặc gọi bộ cấp phát trang của kernel là system allocator. Trong bài này, **system/native allocator** chỉ bộ cấp phát tổng quát mà ứng dụng/runtime có thể yêu cầu cấp phát block; **OS virtual memory manager** là lớp thấp hơn quản lý trang và ánh xạ địa chỉ. Cách phân biệt này giúp tránh đồng nhất việc cấp một object 48 byte với việc cấp một trang bộ nhớ vật lý.

## 2. Ba tầng thường phối hợp khi cấp phát

Trong nhiều hệ thống, đường đi có thể gồm ba tầng:

1. **Runtime allocator:** đáp ứng yêu cầu tạo đối tượng hoặc vùng nhớ theo đặc điểm của runtime.
2. **System/native allocator:** cung cấp các block bộ nhớ tổng quát, tái sử dụng các vùng đã thu hồi và xin thêm vùng lớn khi cần.
3. **OS virtual memory manager:** quản lý vùng địa chỉ ảo, trang, quyền truy cập và việc gắn các trang với bộ nhớ vật lý hoặc backing store.

~~~mermaid
flowchart TD
    A["Ứng dụng / thành phần runtime"] --> B["Runtime allocator"]
    B -->|"Block có sẵn"| A
    B -->|"Cần thêm vùng"| C["System / native allocator"]
    C -->|"Block có sẵn trong heap"| B
    C -->|"Cần thêm pages"| D["OS virtual memory manager"]
    D --> E["Virtual mappings / physical frames"]
    E --> D
    D --> C
~~~

Đây là **mô hình phân tầng phổ biến**, không phải cấu trúc bắt buộc. Một runtime có thể bỏ qua native allocator và trực tiếp yêu cầu OS cấp vùng trang; runtime khác dùng chính system allocator cho hầu hết đối tượng; một hệ thống nhúng có thể quản lý một vùng RAM tĩnh mà không có virtual memory như desktop OS.

### 2.1. Block, page và frame không giống nhau

| Đơn vị | Lớp quản lý | Ví dụ |
|---|---|---|
| **Object/block** | Runtime allocator hoặc native allocator | Một đối tượng 64 byte, buffer 2 KiB |
| **Arena/region** | Allocator/runtime | Một vùng nhiều block có thể thu hồi cùng nhau |
| **Virtual page** | OS virtual memory manager | Một đơn vị ánh xạ trong page table |
| **Physical frame** | Kernel và hệ thống bộ nhớ | Một khung trang RAM vật lý |

Một yêu cầu 64 byte thường được phục vụ từ một block trong heap đã có, không cần gọi kernel để lấy riêng một trang. Bộ cấp phát có thể lấy một vùng gồm nhiều trang rồi chia nhỏ thành nhiều block. Ngược lại, một yêu cầu rất lớn có thể được xử lý bằng mapping riêng để tránh làm phân mảnh heap chung.

## 3. Vai trò của bộ cấp phát hệ thống/native allocator

### 3.1. Cung cấp giao diện cấp phát tổng quát

System/native allocator thường cung cấp khả năng:

- Cấp một block theo kích thước và alignment yêu cầu.
- Thu hồi block khi bên gọi không còn sử dụng.
- Quản lý block trống để tái sử dụng.
- Mở rộng heap hoặc xin thêm vùng bộ nhớ từ OS.
- Hỗ trợ nhiều thread cùng cấp phát/thu hồi.
- Áp dụng chính sách cho block nhỏ, vừa và lớn.

Trong môi trường native, ví dụ quen thuộc là họ hàm `malloc`/`free` hoặc giao diện heap do OS cung cấp. Các API cụ thể không giống nhau trên mọi nền tảng; một allocator cũng có thể là thành phần của thư viện runtime chuẩn, không nhất thiết là một dịch vụ kernel riêng.

### 3.2. Quản lý heap tổng quát

Allocator tổng quát cần phục vụ nhiều loại yêu cầu mà không biết đầy đủ ý nghĩa nghiệp vụ của từng đối tượng. Một ứng dụng có thể yêu cầu block cho chuỗi, buffer mạng, node của cây, cấu trúc cache hoặc metadata. Allocator chủ yếu biết **kích thước, alignment, trạng thái sử dụng và quy tắc thu hồi**, chứ không biết đối tượng đại diện cho điều gì.

Một block được cấp có thể gồm:

- Phần payload mà bên gọi được phép sử dụng.
- Metadata quản lý như size class, trạng thái hoặc liên kết free list.
- Padding để đáp ứng alignment.
- Khoảng bảo vệ hoặc metadata phụ tùy allocator.

Metadata có thể nằm ngay trước payload, trong bảng riêng, hoặc được suy ra từ địa chỉ và vùng quản lý. Không phải allocator nào cũng đặt header ngay trước mỗi block.

### 3.3. Tái sử dụng block đã thu hồi

Khi ứng dụng gọi deallocate, native allocator thường đánh dấu block là có thể tái sử dụng. Nó có thể:

- Đưa block vào free list hoặc bin tương ứng.
- Gộp các block trống liền kề nếu chiến lược hỗ trợ coalescing.
- Giữ block trong cache theo thread hoặc arena.
- Chuyển block về cấu trúc quản lý trung tâm.
- Trả một số vùng lớn về OS khi đủ điều kiện.

**Deallocate không đồng nghĩa lập tức trả RAM cho hệ điều hành.** Block có thể vẫn nằm trong heap của process để phục vụ yêu cầu sau. Điều này giúp cấp phát lần tiếp theo nhanh hơn, nhưng khiến bộ nhớ resident của process không giảm ngay sau khi ứng dụng giải phóng đối tượng.

## 4. Vai trò của bộ quản lý bộ nhớ ảo của hệ điều hành

OS virtual memory manager nằm dưới native allocator và chịu trách nhiệm về **không gian địa chỉ ảo và các trang**. Nó có thể:

- Dành một vùng địa chỉ ảo cho process.
- Commit hoặc cấp backing theo mô hình hệ điều hành.
- Ánh xạ trang ảo tới frame vật lý hoặc file/backing store.
- Đặt quyền đọc, ghi, thực thi và bảo vệ vùng nhớ.
- Thu hồi, chia sẻ hoặc chuyển trang theo chính sách bộ nhớ.
- Xử lý page fault khi trang hợp lệ chưa resident hoặc khi cần thực hiện cơ chế như copy-on-write.

### 4.1. Xin vùng nhớ từ OS có chi phí lớn hơn cấp block có sẵn

Một lời gọi cấp phát block nhỏ có thể chỉ cập nhật free list trong user space. Khi allocator cần thêm vùng trang, nó phải sử dụng API hệ thống, chuyển vào kernel và yêu cầu thay đổi mapping hoặc trạng thái bộ nhớ. Thao tác đó thường có chi phí cao hơn cấp một block đã có sẵn trong heap.

Trên nhiều hệ thống Unix-like, allocator có thể dùng cơ chế như `mmap` hoặc `brk` để quản lý vùng heap/mapping. Trên Windows, có thể gặp các API như `VirtualAlloc` cho quản lý vùng địa chỉ/commit và các API heap như `HeapAlloc`. Những API này có vai trò và độ hạt khác nhau; không nên coi chúng là những tên khác nhau của cùng một thao tác.

### 4.2. Reserve, commit và resident

Trong một số OS, cần phân biệt:

- **Reserve:** dành một dải địa chỉ ảo để sử dụng về sau.
- **Commit:** cam kết cung cấp backing theo mô hình quản lý bộ nhớ của OS; không nhất thiết mọi trang đã có trong RAM ngay.
- **Resident:** trang hiện đang có mặt trong bộ nhớ vật lý.

Các thuật ngữ và cam kết cụ thể phụ thuộc hệ điều hành. Một vùng virtual address lớn không nhất thiết tiêu thụ cùng lượng RAM vật lý ngay lập tức. Khi chương trình chạm vào trang, demand paging có thể làm trang trở thành resident.

### 4.3. OS không biết vòng đời object ở mức ứng dụng

Kernel quản lý trang và mapping, nhưng thường không biết một block 40 byte đang chứa object nào, object đó còn được tham chiếu hay không, hoặc có thể giải phóng sau request nào. Việc quản lý vòng đời object thuộc runtime/allocator/ứng dụng.

Đó là lý do hai lớp cần phối hợp: allocator quản lý block nhỏ và vòng đời logic; OS quản lý mapping và trang ở mức thấp hơn.

## 5. Vai trò của bộ cấp phát trong runtime

Runtime có thể biết nhiều hơn native allocator về cấu trúc và vòng đời đối tượng. Nó có thể sử dụng hiểu biết đó để tổ chức cấp phát phù hợp.

### 5.1. Tạo đối tượng theo mô hình runtime

Runtime allocator có thể phải:

- Cấp phát object với header chứa type, size hoặc trạng thái quản lý.
- Thiết lập metadata phục vụ garbage collector hoặc reference tracking.
- Bảo đảm alignment theo kiểu dữ liệu hoặc ABI.
- Tạo vùng cho closure, continuation, task, coroutine hoặc stack nhẹ.
- Quản lý object có vòng đời theo request, frame, transaction hoặc module.
- Hỗ trợ finalization, destructor hoặc cơ chế thu hồi riêng.

Một đối tượng managed có thể chứa metadata mà native allocator không hiểu. Runtime có thể cấp phát một vùng lớn từ native allocator rồi chia thành nhiều object managed bên trong.

### 5.2. Chọn chiến lược theo vòng đời

Một runtime có thể dùng nhiều chiến lược đồng thời:

| Chiến lược | Phù hợp khi | Cách thu hồi |
|---|---|---|
| **Bump-pointer allocator** | Cấp phát nhanh nhiều object có vòng đời gần nhau | Đặt lại con trỏ khi thu hồi cả vùng/phase |
| **Arena/region allocator** | Nhiều object được tạo và kết thúc theo một phạm vi chung | Giải phóng cả arena hoặc region |
| **Object pool** | Có nhiều object cùng kích thước hoặc loại cố định | Đưa object về pool để tái sử dụng |
| **Size-class allocator** | Cần phục vụ nhiều block nhỏ với kích thước gần nhau | Trả block về nhóm kích thước tương ứng |
| **Garbage-collected heap** | Runtime theo dõi object sống qua reachability hoặc quy tắc GC | Collector thu hồi object không còn reachable theo mô hình |
| **Stack/region theo task** | Dữ liệu có vòng đời gắn với lời gọi hoặc task | Thu hồi khi frame/task kết thúc theo thiết kế |

Không phải mọi runtime đều dùng garbage collection. Một số runtime dùng ownership/explicit free; một số kết hợp GC cho object và allocator thủ công cho buffer lớn hoặc tài nguyên ngoài heap.

### 5.3. Runtime allocator có thể gọi system allocator

Ví dụ, runtime cần tạo một triệu object nhỏ. Thay vì gọi native allocator một triệu lần, nó có thể:

1. Xin một vùng lớn từ native allocator.
2. Chia vùng đó thành các slot hoặc block nhỏ.
3. Cấp object từ các slot bằng thao tác user-space nhanh.
4. Khi object hết vòng đời, tái sử dụng slot hoặc thu hồi theo GC/arena.
5. Khi một vùng lớn không còn cần, trả một phần về native allocator; native allocator có thể tiếp tục giữ hoặc trả trang về OS.

Nhờ đó, runtime kiểm soát được chi phí và vòng đời object, còn native allocator/OS xử lý những vùng nền tảng lớn hơn.

## 6. Đường đi của một yêu cầu cấp phát

Giả sử một thành phần cần tạo buffer 128 byte:

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime allocator
    participant S as System/native allocator
    participant O as OS memory manager
    A->>R: allocate(128, alignment)
    R->>R: Kiểm tra pool/arena/size class
    alt Có block phù hợp
        R-->>A: Trả block từ vùng có sẵn
    else Runtime cần thêm vùng
        R->>S: Yêu cầu vùng lớn hơn
        S->>S: Tìm block trống hoặc mở rộng heap
        alt Native heap còn block phù hợp
            S-->>R: Trả vùng đã quản lý
        else Cần thêm pages
            S->>O: Yêu cầu mapping/commit
            O-->>S: Vùng địa chỉ và backing theo OS
            S-->>R: Vùng mới
        end
        R-->>A: Block 128 byte
    end
~~~

Đây là ví dụ có cả ba tầng. Trong thực tế, runtime có thể gọi thẳng OS, native allocator có thể xin nhiều trang một lần, hoặc một lần cấp phát có thể được phục vụ hoàn toàn từ thread cache mà không đi qua các tầng bên dưới.

### 6.1. Đường đi của giải phóng

~~~text
Ứng dụng không còn dùng object
          |
          v
Runtime deallocate / GC reclaim
          |
          v
Slot/block trở lại pool hoặc arena
          |
          v
Runtime trả vùng lớn cho native allocator (khi phù hợp)
          |
          v
Native allocator tái sử dụng hoặc release mapping
          |
          v
OS cập nhật mapping/backing và quản lý trang
~~~

Các tầng có chính sách thu hồi riêng. Object có thể đã chết ở runtime nhưng trang vẫn thuộc arena; arena có thể đã trả vùng cho native allocator nhưng native allocator vẫn giữ page trong heap; native allocator chỉ release mapping khi thấy có lợi và OS cho phép.

## 7. Các kỹ thuật phổ biến của native allocator

### 7.1. Free list

**Free list** là cấu trúc liên kết các block trống. Khi có yêu cầu cấp phát, allocator tìm block phù hợp, có thể tách block lớn thành phần được cấp và phần còn trống. Khi block được trả lại, nó được đưa về danh sách tương ứng.

Ưu điểm là tái sử dụng vùng nhớ đã có. Hạn chế là tìm block, tách/gộp và quản lý nhiều kích thước có thể tốn chi phí; free list đơn giản cũng có thể bị phân mảnh.

### 7.2. Bins và size classes

Allocator có thể nhóm block theo kích thước gần nhau:

~~~text
Bin 16 byte:  [slot][slot][slot]...
Bin 32 byte:  [slot][slot][slot]...
Bin 64 byte:  [slot][slot][slot]...
Bin 128 byte: [slot][slot]...
~~~

Yêu cầu 50 byte có thể được làm tròn lên size class 64 byte. Điều đó giúp tìm slot nhanh, nhưng tạo **internal fragmentation**: một phần dung lượng trong block không được payload sử dụng.

### 7.3. Coalescing và splitting

- **Splitting:** tách block lớn thành block nhỏ hơn để phục vụ yêu cầu.
- **Coalescing:** gộp các block trống liền kề thành block lớn hơn.

Coalescing có thể giảm external fragmentation, nhưng cần metadata và thao tác quản lý. Một số allocator dùng page/size class cố định nên không gộp từng block theo cách truyền thống.

### 7.4. Arena và thread cache

Allocator đa luồng có thể chia heap thành nhiều **arena** hoặc giữ cache cục bộ theo thread. Cấp phát trong cache của thread thường tránh khóa toàn cục, tăng throughput khi nhiều thread hoạt động.

Đổi lại, block trống có thể bị giữ ở cache của một thread trong khi thread khác cần bộ nhớ; việc chuyển block giữa cache/arena cần cơ chế cân bằng. Số arena và kích thước cache cũng có thể làm tăng memory retention.

### 7.5. Cấp phát block lớn

Yêu cầu rất lớn có thể được phục vụ bằng một mapping riêng thay vì lấy từ heap chung. Khi giải phóng, allocator có thể unmap vùng đó để trả địa chỉ/backing cho OS. Ngưỡng “lớn” và chính sách này phụ thuộc allocator, kích thước trang và cấu hình.

## 8. Các chiến lược của runtime allocator

### 8.1. Bump-pointer allocation

Một vùng arena có thể có con trỏ hiện tại. Cấp phát chỉ cần căn chỉnh con trỏ, trả địa chỉ đó rồi tăng con trỏ theo kích thước:

~~~text
allocate(size, alignment):
    start = align_up(cursor, alignment)
    end = start + size
    if end > arena_limit:
        request_new_arena()
    cursor = end
    return start
~~~

Đây là giả mã. Trong trường hợp arena đã có đủ dung lượng, thao tác có thể rất nhanh và ít metadata cho từng block. Nhưng thu hồi từng object riêng lẻ không đơn giản; chiến lược này phù hợp khi nhiều object có vòng đời chung và có thể giải phóng cả vùng.

### 8.2. Arena/region allocation

Arena gom nhiều object vào một vùng có vòng đời chung, ví dụ:

- Tất cả object được tạo trong một request.
- Dữ liệu tạm trong một lần phân tích file.
- Các cấu trúc chỉ tồn tại trong một transaction.
- Metadata của một compilation phase.

Khi phase kết thúc, runtime giải phóng cả arena thay vì thu hồi từng object. Điều này giảm bookkeeping, nhưng chỉ an toàn nếu không còn tham chiếu tới object trong vùng sau khi arena bị giải phóng.

### 8.3. Object pool

Pool quản lý các slot cho object cùng loại/kích thước. Khi object được thu hồi, slot trở lại pool; lần tạo sau có thể lấy lại slot đó.

Pool hữu ích khi:

- Có tần suất tạo/hủy object cao.
- Kích thước object tương đối ổn định.
- Muốn giới hạn số lượng object đồng thời.
- Cần giảm chi phí gọi allocator tổng quát.

Pool cần quản lý trạng thái slot để tránh double return, dùng lại object khi còn tham chiếu hoặc rò rỉ slot.

### 8.4. Garbage-collected heap

Một số runtime quản lý object bằng **garbage collection (GC)**. Ứng dụng tạo object; runtime ghi nhận hoặc có khả năng tìm các tham chiếu; collector xác định object nào còn reachable từ root theo mô hình GC và thu hồi object không còn được giữ sống.

Một số collector dùng các kỹ thuật:

- **Bump allocation:** cấp object nhanh trong vùng hiện hành.
- **Generational collection:** phân nhóm object theo tuổi hoặc khả năng sống sót.
- **Mark-sweep:** đánh dấu object còn reachable rồi thu hồi vùng không còn sống.
- **Copying/compacting:** di chuyển object sống sang vùng khác để thu hồi hoặc giảm phân mảnh.

Đây là các họ kỹ thuật phổ biến; một runtime có thể kết hợp nhiều chiến lược. GC chỉ quản lý những vùng/object thuộc phạm vi mà collector hiểu. Tài nguyên như socket, file, GPU buffer hoặc native memory có thể cần đóng/giải phóng tường minh hoặc dùng cơ chế finalization riêng.

## 9. Ai sở hữu bộ nhớ và ai có trách nhiệm giải phóng?

Một thiết kế allocator tốt cần quy định rõ **ownership**:

- Ai nhận block và có quyền ghi?
- Ai được phép giải phóng?
- Có thể chia sẻ tham chiếu giữa nhiều thành phần không?
- Khi nào block không còn được sử dụng?
- Nếu object được tạo bởi allocator A, có thể giải phóng bằng allocator B không?

### 9.1. Phải ghép đúng cặp cấp phát/giải phóng

Không nên cấp phát từ một allocator rồi giải phóng bằng allocator khác nếu ABI/API không cho phép:

~~~text
memory = allocator_A.allocate(size)
allocator_B.deallocate(memory)  // Sai nếu hai allocator không chia sẻ hợp đồng
~~~

Hai allocator có thể dùng metadata, heap, alignment hoặc cơ chế quản lý khác nhau. Giải phóng sai nơi có thể gây heap corruption, crash hoặc rò rỉ.

Ở ranh giới thư viện/plugin, một cách thiết kế an toàn là để **chính module tạo object cung cấp hàm hủy object**, hoặc thống nhất allocator và ABI rõ ràng. Điều này đặc biệt quan trọng khi hai module dùng các bản runtime/native allocator khác nhau.

### 9.2. Deallocation và object destruction khác nhau

**Destructor/finalization** xử lý tài nguyên hoặc hành vi kết thúc của object; **deallocation** trả vùng nhớ về allocator. Hai việc có liên quan nhưng không phải lúc nào cũng là một thao tác.

Ví dụ, một object có thể cần đóng file handle trước khi vùng nhớ chứa object được tái sử dụng. GC có thể thu hồi vùng nhớ sau khi object không còn reachable, nhưng việc đóng tài nguyên bên ngoài không nên phụ thuộc vào thời điểm GC chạy không xác định.

### 9.3. Vòng đời của bộ nhớ

~~~mermaid
stateDiagram-v2
    [*] --> Free
    Free --> Allocated: Cấp phát
    Allocated --> InUse: Bên gọi sử dụng
    InUse --> Reclaimed: Deallocate / GC reclaim
    Reclaimed --> Free: Sẵn sàng tái sử dụng
    Free --> Released: Allocator trả vùng lớn về OS
    Released --> [*]
~~~

Sơ đồ là mô hình đơn giản. Trong thực tế, object có thể có trạng thái pending finalization, quarantined, cached, pinned hoặc chuyển giữa các arena; một vùng nhớ có thể được giữ lại thay vì trả OS ngay.

## 10. Fragmentation: vì sao có bộ nhớ trống nhưng vẫn không cấp được?

### 10.1. Internal fragmentation

**Internal fragmentation** xảy ra khi block được cấp lớn hơn payload cần dùng. Ví dụ allocator làm tròn yêu cầu 50 byte lên size class 64 byte; 14 byte còn lại không được payload sử dụng.

Nguyên nhân có thể là:

- Làm tròn theo size class.
- Alignment.
- Header/metadata hoặc guard space.
- Cấp phát theo trang/slot cố định.

### 10.2. External fragmentation

**External fragmentation** xảy ra khi tổng dung lượng trống đủ lớn nhưng bị chia thành nhiều vùng rời rạc, không có block liền mạch đủ lớn cho yêu cầu cần contiguous memory.

Ví dụ:

~~~text
Heap:
| used 32K | free 16K | used 8K | free 16K | used 32K |

Tổng free = 32K
Yêu cầu contiguous = 24K
Kết quả: không có block trống liền mạch 24K
~~~

Một allocator có thể giảm hiện tượng này bằng coalescing, compaction hoặc chính sách size class; mỗi kỹ thuật có giới hạn và chi phí riêng. Managed runtime có thể di chuyển object khi GC compacting, nhưng điều đó chỉ khả thi nếu runtime kiểm soát tham chiếu và cập nhật được chúng.

### 10.3. Memory retention

Ngay cả khi không có object sống trong một vùng, allocator có thể giữ vùng đó trong cache hoặc arena để phục vụ lần cấp phát sau. Bộ nhớ này được gọi là **retained/held memory** theo cách quan sát của allocator. Nó không nhất thiết là leak.

Phân biệt:

- **Leak:** bộ nhớ không còn cần thiết nhưng không được thu hồi hoặc không thể truy cập để giải phóng theo thiết kế.
- **Retention/cache:** bộ nhớ đã rảnh ở tầng object/block nhưng allocator chủ động giữ lại để tái sử dụng.
- **Fragmentation:** bộ nhớ trống tồn tại nhưng bố trí làm giảm khả năng phục vụ yêu cầu mới.

Nhìn thấy RSS của process không giảm sau `free` chưa đủ để kết luận memory leak.

## 11. Cấp phát đa luồng và khả năng mở rộng

Trong ứng dụng đa luồng, nhiều thread có thể đồng thời yêu cầu cấp phát và giải phóng. Nếu mọi thao tác phải dùng một khóa toàn cục, allocator có thể trở thành điểm tranh chấp.

### 11.1. Khóa toàn cục

Một allocator đơn giản có thể khóa heap trong mỗi thao tác:

~~~text
allocate(size):
    lock(heap_lock)
    block = find_or_create_block(size)
    unlock(heap_lock)
    return block
~~~

Thiết kế này dễ hiểu và bảo đảm cấu trúc heap nhất quán, nhưng nhiều thread có thể phải chờ cùng một khóa. Khi tần suất allocation cao, lock contention làm giảm throughput.

### 11.2. Thread-local cache và nhiều arena

Allocator hiệu năng cao thường dùng một số kỹ thuật:

- **Thread-local cache:** giữ block trống gần thread để tái sử dụng nhanh.
- **Multiple arenas:** chia heap thành nhiều vùng quản lý để giảm khóa chung.
- **Per-CPU/per-thread data:** giảm truy cập cấu trúc chia sẻ.
- **Remote free queues:** thread này giải phóng block do thread khác cấp phát bằng cách chuyển thông tin về arena/owner phù hợp.
- **Batch transfer:** chuyển nhiều block giữa cache cục bộ và cấu trúc trung tâm cùng lúc.

Những kỹ thuật này giảm contention nhưng có thể tăng memory retention, phân mảnh giữa arena và độ phức tạp khi thu hồi.

### 11.3. Cross-thread free

Một object có thể được cấp phát bởi thread A nhưng giải phóng bởi thread B. Allocator cần biết block thuộc arena/cache nào và chuyển nó về đúng nơi quản lý. Nếu thiết kế không tối ưu, cross-thread free có thể cần khóa hoặc hàng đợi trung gian.

Điều này cũng cho thấy **ownership ở tầng ứng dụng** và **ownership ở tầng allocator** không nhất thiết giống nhau. Thread B có thể là bên gọi deallocate, nhưng allocator vẫn phải đưa block về đúng heap/arena.

## 12. Alignment, metadata và an toàn bộ nhớ

### 12.1. Alignment của block

Allocator phải trả địa chỉ đáp ứng alignment được yêu cầu. Nếu payload bắt đầu sau header, allocator cần tính toán sao cho địa chỉ payload vẫn căn chỉnh, có thể bằng cách thêm padding hoặc lưu offset để tìm metadata.

Một allocator phục vụ nhiều loại object có thể dùng alignment mặc định cho yêu cầu phổ biến và hỗ trợ API riêng cho alignment lớn.

### 12.2. Metadata allocator

Allocator có thể lưu:

- Kích thước block hoặc size class.
- Trạng thái allocated/free.
- Liên kết free list.
- Arena/owner hoặc thread cache.
- Canary, checksum hoặc metadata kiểm tra.
- Thông tin thống kê và profiling.

Nếu metadata bị ghi đè, allocator có thể mất khả năng quản lý heap và crash ở một thao tác cấp phát/giải phóng sau đó, dù lỗi ghi tràn xảy ra từ trước.

### 12.3. Các lỗi phổ biến

| Lỗi | Ý nghĩa | Hậu quả có thể gặp |
|---|---|---|
| **Use-after-free** | Tiếp tục dùng block sau khi đã trả về allocator | Đọc dữ liệu cũ, ghi đè object khác, crash |
| **Double free** | Giải phóng cùng block nhiều lần | Corrupt free list/metadata, crash hoặc lỗ hổng |
| **Invalid free** | Trả con trỏ không thuộc allocator hoặc không phải đầu block hợp lệ | Heap corruption |
| **Buffer overflow** | Ghi vượt payload | Ghi đè object lân cận hoặc metadata |
| **Mismatched allocator** | Cấp phát và giải phóng qua allocator không tương thích | Corruption, leak hoặc crash |
| **Alignment violation** | Dùng địa chỉ không đáp ứng yêu cầu | Lỗi, hành vi không xác định hoặc truy cập chậm tùy nền tảng |

### 12.4. Hardening của allocator

Một số allocator/runtime có thể dùng:

- Canary hoặc cookie kiểm tra metadata.
- Quarantine để trì hoãn tái sử dụng block vừa free.
- Guard pages cho vùng đặc biệt.
- Randomization hoặc layout khó dự đoán hơn.
- Kiểm tra trạng thái block và phát hiện double free.
- Tách vùng object theo kích thước/loại để hạn chế ảnh hưởng khi corruption.

Các biện pháp này giảm rủi ro hoặc hỗ trợ phát hiện lỗi, nhưng không thay thế ownership đúng, kiểm tra biên và kiểm thử an toàn bộ nhớ.

## 13. Khi nào cấp phát thất bại?

Không phải mọi yêu cầu cấp phát đều thành công. Nguyên nhân có thể gồm:

- Không đủ bộ nhớ vật lý hoặc backing theo chính sách OS.
- Process chạm giới hạn address space, commit limit hoặc resource quota.
- Heap bị phân mảnh và không có block phù hợp.
- Runtime đạt giới hạn heap hoặc giới hạn số object.
- Không thể xin thêm mapping/page từ OS.
- Yêu cầu kích thước quá lớn hoặc phép tính kích thước bị overflow.
- Hệ thống áp dụng overcommit, sau đó không thể đáp ứng nhu cầu thực tế.

### 13.1. Allocation failure và out-of-memory

Allocator có thể báo thất bại bằng null, error code, exception hoặc cơ chế riêng. Runtime có thể:

- Thử thu hồi object không còn dùng (nếu có GC).
- Yêu cầu allocator giải phóng cache/arena.
- Thử cấp lại sau khi reclaim.
- Báo lỗi cho ứng dụng.
- Dừng process nếu không thể tiếp tục an toàn.

Không nên giả định mọi runtime đều tự động chạy GC khi allocation thất bại, hoặc mọi OS đều kết thúc process theo cùng một cách.

### 13.2. Overcommit và lỗi xuất hiện muộn

Một số hệ điều hành cho phép cấp phát hoặc commit ảo vượt quá RAM vật lý hiện có theo chính sách overcommit. Điều đó có nghĩa lời gọi cấp phát ban đầu có thể thành công, nhưng khi chương trình thực sự chạm vào các trang, hệ thống có thể không tìm được backing cần thiết. Kết quả có thể là lỗi cấp trang, OOM handling hoặc cơ chế kết thúc process tùy OS.

Vì vậy **thành công khi xin vùng địa chỉ không luôn bảo đảm toàn bộ vùng sẽ resident và có thể sử dụng đồng thời trong mọi điều kiện**.

### 13.3. Tính kích thước an toàn

Một lỗi thường gặp là phép tính `count * element_size` bị tràn số trước khi gọi allocator. Khi đó chương trình có thể yêu cầu vùng nhỏ hơn dự kiến rồi ghi vượt biên.

Nên kiểm tra:

~~~text
if count > MAX_SIZE / element_size:
    báo kích thước không hợp lệ
else:
    total = count * element_size
    allocate(total)
~~~

Đây là giả mã kiểm tra overflow. Cần dùng kiểu số và phép kiểm tra phù hợp với giới hạn của môi trường.

## 14. Đo lường: allocated bytes không giống RSS

Khi điều tra bộ nhớ, cần phân biệt các số liệu:

| Chỉ số | Ý nghĩa |
|---|---|
| **Requested/allocated bytes** | Dung lượng payload ứng dụng yêu cầu hoặc đang sở hữu theo allocator |
| **Allocator usable/active bytes** | Dung lượng block/slot allocator thực sự dành cho các allocation |
| **Reserved virtual address** | Dải địa chỉ ảo được dành trước |
| **Committed memory** | Dung lượng được cam kết backing theo quy tắc OS |
| **Resident Set Size (RSS)** | Trang hiện đang resident trong RAM cho process theo cách thống kê OS |
| **Private/shared pages** | Phân loại trang riêng hoặc chia sẻ theo công cụ/OS |
| **Retained/free bytes** | Bộ nhớ allocator giữ lại để tái sử dụng |
| **Peak usage** | Mức sử dụng cao nhất trong khoảng đo |

Các số liệu không nhất thiết cộng lại theo một công thức đơn giản; định nghĩa có thể khác giữa công cụ. Ví dụ, allocator có thể báo 100 MB block trống đang giữ, trong khi ứng dụng chỉ có 30 MB object sống. RSS có thể vẫn cao vì các trang chưa được trả OS hoặc vẫn resident.

### 14.1. Phân biệt leak, fragmentation và cache

- **Leak:** allocation vẫn được xem là sống hoặc không còn đường giải phóng, khiến bộ nhớ tăng theo thời gian.
- **Fragmentation:** có nhiều vùng trống nhưng không được dùng hiệu quả cho yêu cầu mới.
- **Allocator cache/retention:** block đã free nhưng allocator giữ lại.
- **Working set growth:** ứng dụng thật sự cần nhiều dữ liệu sống hơn khi tải tăng.

Để kết luận, cần theo dõi **allocation/free rate, số object sống, heap size, retained bytes, RSS và thời gian**. Một ảnh chụp bộ nhớ tại một thời điểm thường chưa đủ.

### 14.2. Công cụ quan sát

Tùy hệ điều hành và allocator, có thể dùng:

- Thống kê nội bộ của allocator/runtime.
- Heap profiler hoặc allocation tracing.
- Debugger và memory snapshot.
- OS metrics về virtual memory, commit và RSS.
- Công cụ kiểm tra lỗi như AddressSanitizer, Valgrind hoặc công cụ tương ứng.

Trên Linux, một số nguồn quan sát thường gặp:

~~~bash
cat /proc/<PID>/status
cat /proc/<PID>/smaps
~~~

Các tệp này cung cấp thông tin về vùng nhớ và mức sử dụng theo mapping. Chi tiết trường và quyền đọc phụ thuộc kernel. Công cụ heap profiler có thể cho biết call site nào cấp phát nhiều, nhưng cần hiểu overhead profiling và chạy trên workload đại diện.

## 15. Ví dụ tổng hợp: runtime quản lý object trong một dịch vụ

Giả sử một dịch vụ nhận request và tạo nhiều object tạm để phân tích dữ liệu:

1. Runtime nhận request và tạo một **request arena**.
2. Parser tạo nhiều object nhỏ từ arena bằng bump-pointer allocation.
3. Một buffer lớn được yêu cầu qua native allocator hoặc mapping riêng.
4. Các object được sử dụng để tính kết quả.
5. Khi request hoàn tất, runtime giải phóng cả arena.
6. Buffer lớn được trả về allocator tương ứng.
7. Native allocator có thể giữ block để tái sử dụng hoặc trả mapping về OS nếu phù hợp.

~~~mermaid
flowchart TD
    A["Request bắt đầu"] --> B["Runtime tạo request arena"]
    B --> C["Parser cấp object nhỏ từ arena"]
    C --> D["Tạo buffer lớn qua native allocator"]
    D --> E["Xử lý và tạo kết quả"]
    E --> F["Request kết thúc"]
    F --> G["Reset/release request arena"]
    F --> H["Deallocate buffer lớn"]
    G --> I["Runtime tái sử dụng hoặc trả arena"]
    H --> J["Native allocator tái sử dụng hoặc release"]
    I --> K["OS nhận mapping/page nếu được trả"]
    J --> K
~~~

Lợi ích của request arena là giảm chi phí thu hồi từng object nhỏ. Rủi ro là nếu một object từ arena bị giữ tham chiếu sau khi request kết thúc, tham chiếu đó trở thành dangling. Thiết kế phải bảo đảm không có dữ liệu sống vượt quá vòng đời arena.

## 16. Chọn system allocator hay runtime allocator?

Không phải lúc nào cũng cần tự xây allocator chuyên biệt. Bộ cấp phát tổng quát thường là lựa chọn hợp lý khi:

- Cần quản lý nhiều kích thước và vòng đời khác nhau.
- Không có workload đặc biệt đã được đo.
- Muốn tận dụng allocator được kiểm thử và tối ưu cho nền tảng.
- Đối tượng cần được cấp phát/giải phóng độc lập.

Runtime allocator chuyên biệt có thể phù hợp khi:

- Có rất nhiều object cùng kích thước hoặc cùng vòng đời.
- Cần latency ổn định hoặc giảm lock contention.
- Có GC hoặc metadata riêng để theo dõi object.
- Có thể giải phóng theo arena/phase/request.
- Có yêu cầu kiểm soát giới hạn bộ nhớ hoặc locality.

| Câu hỏi thiết kế | Hướng cân nhắc |
|---|---|
| Object có vòng đời độc lập không? | Allocator tổng quát hoặc managed heap có thể phù hợp |
| Nhiều object chết cùng thời điểm? | Arena/region có thể giảm chi phí thu hồi |
| Nhiều object cùng kích thước? | Pool/size class có thể hiệu quả |
| Cấp phát đa luồng gây contention? | Thread cache, nhiều arena hoặc allocator concurrency-aware |
| Có yêu cầu tương tác ABI/native? | Thống nhất allocator và quy tắc ownership ở ranh giới |
| Cần kiểm soát độ trễ? | Đo worst-case, page fault, reclaim và chính sách allocator |
| Bộ nhớ tăng nhưng không rõ leak? | Đo object sống, retained heap, RSS và fragmentation riêng biệt |

**Tối ưu allocator chỉ nên thực hiện sau khi đo.** Allocator tự viết có thể tạo thêm lỗi ownership, alignment, fragmentation, concurrency và bảo mật; lợi ích của nó phải được chứng minh bằng workload thực tế.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mỗi lần malloc đều gọi kernel xin RAM.” | Native allocator thường tái sử dụng heap; chỉ khi cần vùng lớn hơn mới yêu cầu OS. |
| “Runtime allocator và system allocator là một.” | Runtime allocator có thể chuyên biệt hóa hoặc nằm phía trên native allocator; quan hệ tùy runtime. |
| “OS cấp phát từng object của ứng dụng.” | OS chủ yếu quản lý mapping/trang; allocator user-space chia vùng lớn thành block nhỏ. |
| “Free là trả RAM ngay cho OS.” | Block thường được giữ lại để tái sử dụng; chỉ một số vùng phù hợp mới được release. |
| “RSS phải giảm ngay sau khi object được giải phóng.” | Allocator cache, arena, page residency và mapping có thể giữ RSS cao. |
| “GC loại bỏ mọi vấn đề bộ nhớ.” | GC không tự xử lý mọi tài nguyên ngoài heap, fragmentation hoặc object còn reachable nhưng không cần về nghiệp vụ. |
| “Arena cho phép giải phóng từng object tùy ý.” | Arena thường tối ưu thu hồi cả vùng; tham chiếu sống vượt vòng đời arena là lỗi. |
| “Nhiều thread cùng malloc chắc chắn phải chờ một khóa.” | Allocator hiện đại có thể dùng thread cache, nhiều arena và cơ chế giảm contention. |
| “Có bộ nhớ trống nghĩa là luôn cấp được block lớn.” | External fragmentation có thể khiến không có vùng liên tục phù hợp. |
| “Cấp phát thành công nghĩa trang đã ở RAM.” | Vùng địa chỉ có thể được reserve/commit nhưng trang chỉ resident khi được chạm tới. |
| “Object do module A tạo có thể free ở module B.” | Chỉ an toàn khi hai bên dùng chung allocator và ABI theo hợp đồng. |
| “Bộ nhớ không trả về OS là memory leak.” | Có thể là retention/cache; cần đo object sống và allocator state để phân biệt. |

## 18. Tổng hợp: phân công trách nhiệm giữa các bộ cấp phát

~~~text
        ỨNG DỤNG / RUNTIME
                |
       Tạo object hoặc buffer
                |
        Runtime allocator
     (object, GC, arena, pool)
                |
        Native/system allocator
       (block tổng quát, heap)
                |
      OS virtual memory manager
    (address space, page, permission)
                |
       RAM / backing store
~~~

**Bộ cấp phát trong runtime** hiểu vòng đời và đặc điểm của object, nên có thể dùng pool, arena, bump allocation hoặc GC để phục vụ nhu cầu chuyên biệt. **Bộ cấp phát hệ thống/native** cung cấp block tổng quát, tái sử dụng heap và mở rộng vùng nhớ khi cần. **Bộ quản lý bộ nhớ ảo của OS** quản lý địa chỉ, trang, quyền và backing ở cấp thấp hơn.

Ba tầng có thể kết hợp hoặc được rút gọn tùy hệ thống. Khi điều tra memory growth hoặc allocation latency, hãy hỏi **object được cấp ở tầng nào, block được lấy từ đâu, ai sở hữu và giải phóng, vùng đã free có được tái sử dụng hay trả OS, và số liệu đang quan sát là heap hay RSS**. Phân biệt đúng các trách nhiệm này giúp thiết kế allocator phù hợp, tránh lỗi ownership và đánh giá chính xác việc sử dụng bộ nhớ trong runtime phần mềm nói chung, độc lập với ngôn ngữ lập trình.
