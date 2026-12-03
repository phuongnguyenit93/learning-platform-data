# Khởi tạo bộ cấp phát, bộ lập lịch và các dịch vụ runtime cần thiết

Khi một chương trình bắt đầu chạy, việc tạo tiến trình và nạp mã mới chỉ là bước đầu. Trước khi ứng dụng có thể xử lý công việc, môi trường thực thi thường phải chuẩn bị những thành phần nền tảng: nơi cấp phát và quản lý bộ nhớ, cơ chế điều phối công việc, đồng hồ và bộ định thời, xử lý lỗi, I/O, đồng bộ, cấu hình và những dịch vụ mà các thành phần khác phụ thuộc.

Quá trình chuẩn bị đó thường được gọi là **khởi tạo runtime (runtime initialization hoặc runtime bootstrap)**. Nó thiết lập trạng thái ban đầu để các phần còn lại của chương trình có thể hoạt động theo những quy tắc nhất quán. Một lỗi trong giai đoạn này có thể khiến chương trình chưa kịp vào logic nghiệp vụ đã dừng, treo, tiêu thụ tài nguyên sai cách hoặc báo trạng thái sẵn sàng quá sớm.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không gắn với một language cụ thể. Các ví dụ mô tả trách nhiệm và trình tự kiến trúc có thể xuất hiện trong ứng dụng native, máy ảo thực thi mã trung gian, engine nhúng, dịch vụ nền, trình duyệt hoặc hệ thống nhúng.

## 1. Runtime bootstrap là gì?

**Bootstrap** là quá trình đưa một hệ thống từ trạng thái ban đầu tối thiểu đến trạng thái đủ điều kiện thực thi công việc. Ở cấp chương trình, runtime bootstrap có thể bao gồm:

- Xác lập trạng thái tiến trình hoặc instance runtime.
- Thiết lập bộ cấp phát và những vùng nhớ nền tảng.
- Chuẩn bị cơ chế luồng, đồng bộ và bộ lập lịch tác vụ.
- Khởi tạo dịch vụ nền như đồng hồ, timer, I/O, xử lý lỗi, logging và quản lý module.
- Nạp cấu hình và đăng ký những thành phần cần thiết.
- Kiểm tra các phụ thuộc bắt buộc và công bố trạng thái sẵn sàng.

Không phải runtime nào cũng có tất cả thành phần trên. Một chương trình nhỏ có thể chỉ cần bộ cấp phát và vài dịch vụ hệ thống; một engine lớn có thể có heap riêng, scheduler tác vụ, event loop, bộ quản lý module, GC, cache mã và nhiều dịch vụ khác. Một chương trình bare-metal có thể phải tự thiết lập gần như toàn bộ hạ tầng mà hệ điều hành đa nhiệm thường cung cấp.

**Runtime initialization không đồng nghĩa với toàn bộ quá trình boot máy tính.** Firmware và bootloader chuẩn bị máy; hệ điều hành khởi tạo kernel và dịch vụ hệ thống; bộ nạp tạo môi trường tiến trình; runtime sau đó thiết lập những dịch vụ mà chương trình hoặc engine của nó cần. Các tầng có thể phối hợp nhưng có phạm vi khác nhau.

~~~mermaid
flowchart TD
    H["Phần cứng và firmware"] --> O["Hệ điều hành / môi trường host"]
    O --> P["Tạo tiến trình và nạp chương trình"]
    P --> R["Runtime bootstrap"]
    R --> M["Bộ nhớ và bộ cấp phát"]
    R --> S["Luồng, đồng bộ và scheduler"]
    R --> V["Timer, I/O, lỗi, logging, module..."]
    M --> A["Khởi tạo ứng dụng"]
    S --> A
    V --> A
    A --> READY["Đủ điều kiện nhận công việc"]
~~~

Sơ đồ cho thấy các tầng trách nhiệm ở mức khái niệm. Trong một số thiết kế, runtime được liên kết vào ứng dụng; trong thiết kế khác, host khởi tạo engine như một thư viện hoặc dịch vụ. Không nhất thiết tồn tại một tiến trình riêng mang tên “runtime”.

## 2. Vì sao phải khởi tạo theo thứ tự?

Các dịch vụ runtime thường **phụ thuộc lẫn nhau**. Một scheduler cần cấp phát cấu trúc cho hàng đợi; một bộ logging có thể cần buffer; timer cần đồng hồ; I/O bất đồng bộ có thể cần scheduler để đánh thức tác vụ; bộ quản lý module có thể cần allocator và xử lý lỗi.

Nếu khởi tạo sai thứ tự, một dịch vụ có thể gọi thành phần chưa sẵn sàng. Ví dụ:

- Scheduler tạo worker thread trước khi bộ cấp phát thread-local hoặc cấu trúc đồng bộ được thiết lập.
- Logging phát sinh một đối tượng động trước khi allocator hoạt động.
- Timer đăng ký callback vào event loop chưa được tạo.
- Bộ quản lý module nạp thành phần cần gọi host API chưa đăng ký.
- Một dịch vụ báo ready khi các phụ thuộc bắt buộc vẫn đang khởi tạo.

Do đó, runtime thường xây dựng **đồ thị phụ thuộc** thay vì chỉ gọi các hàm khởi tạo theo thứ tự tùy ý.

~~~mermaid
flowchart TD
    C["Cấu hình tối thiểu / trạng thái nền"]
    M["Bộ cấp phát và vùng nhớ"]
    E["Xử lý lỗi và logging tối thiểu"]
    T["Primitive luồng và đồng bộ"]
    S["Scheduler / event loop"]
    K["Clock và timer"]
    I["Dịch vụ I/O"]
    L["Loader / module registry"]
    A["Khởi tạo ứng dụng"]
    C --> M
    C --> E
    M --> T
    E --> T
    T --> S
    M --> S
    C --> K
    S --> K
    S --> I
    K --> I
    M --> L
    E --> L
    I --> A
    K --> A
    L --> A
~~~

Đây là **một đồ thị minh họa**, không phải thứ tự cố định. Ví dụ, một event loop đơn luồng có thể được khởi tạo trước dịch vụ timer; một logger tối thiểu có thể hoạt động bằng buffer tĩnh trước allocator; một runtime có thể dùng scheduler của OS thay vì scheduler riêng. Thiết kế phải nêu rõ phụ thuộc nào là bắt buộc và phụ thuộc nào có thể được khởi tạo lười.

## 3. Các giai đoạn khởi tạo tổng quát

Một cách phân chia hữu ích là chia bootstrap thành các giai đoạn:

| Giai đoạn | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **0. Trạng thái tối thiểu** | Có thể thực hiện một số thao tác không phụ thuộc dịch vụ động. | Entry point, dữ liệu tĩnh, vùng nhớ ban đầu, ghi lỗi tối thiểu. |
| **1. Nền tảng bộ nhớ** | Cho phép các thành phần cấp phát và quản lý vùng nhớ theo quy ước. | Allocator, heap, arena, metadata, giới hạn bộ nhớ. |
| **2. Primitive thực thi** | Có nền tảng cho luồng, khóa, sự kiện và đồng bộ. | Thread abstraction, mutex, condition/event, atomic. |
| **3. Điều phối** | Cho phép đưa công việc vào hàng đợi và thực hiện theo chính sách. | Scheduler, worker pool, event loop, task queue. |
| **4. Dịch vụ runtime** | Bật các tiện ích mà engine và ứng dụng cần. | Clock, timer, I/O, logging đầy đủ, loader, signal/error services. |
| **5. Ứng dụng và phụ thuộc** | Thiết lập cấu hình, module, kết nối và trạng thái nghiệp vụ. | Đọc cấu hình, tạo thành phần, kết nối dữ liệu, preload tùy chọn. |
| **6. Readiness** | Xác nhận instance đáp ứng điều kiện nhận công việc. | Health/readiness checks, mở cổng, đăng ký với bộ điều phối. |

Không phải mọi runtime đều cần tuần tự đi qua đúng bảy giai đoạn. Một số dịch vụ có thể chạy song song sau khi phụ thuộc đã sẵn sàng. Một số được tạo lười ở lần sử dụng đầu tiên. Bảng này giúp xác định **điều kiện trước và sau**, không phải áp đặt cách triển khai duy nhất.

## 4. Trạng thái tối thiểu trước khi allocator sẵn sàng

Một câu hỏi thường gặp là: **nếu allocator cần bộ nhớ để khởi tạo chính nó, nó lấy bộ nhớ ban đầu từ đâu?**

Runtime thường cần một vùng nhớ ban đầu hoặc một cơ chế cấp phát nền thấp hơn. Nguồn đó có thể là:

- Vùng dữ liệu tĩnh được dành sẵn trong executable hoặc image.
- Stack và dữ liệu ban đầu của tiến trình do bộ nạp thiết lập.
- Một vùng nhớ được OS cấp qua cơ chế hệ thống.
- Vùng nhớ do host cung cấp cho engine nhúng.
- Vùng RAM cố định hoặc vùng do firmware cấp trong hệ thống nhúng.

Từ vùng nhớ nền này, allocator có thể xây dựng metadata, free list, arena hoặc cấu trúc quản lý khác. Vì vậy, **allocator không nhất thiết phải tự cấp phát mọi thứ ngay từ byte đầu tiên**. Một bootstrap allocator tối giản có thể cấp phát một chiều, giới hạn chức năng, hoặc chỉ sử dụng vùng nhớ đã dành sẵn cho tới khi allocator đầy đủ được khởi tạo.

### 4.1. Bootstrap allocator và allocator đầy đủ

~~~mermaid
flowchart TD
    B["Vùng nhớ ban đầu<br/>static / stack / host / OS"]
    BA["Bootstrap allocator tối giản"]
    META["Tạo metadata và cấu trúc heap"]
    FA["Allocator đầy đủ"]
    S["Các dịch vụ runtime khác"]
    B --> BA --> META --> FA --> S
~~~

Một số runtime không cần hai allocator riêng; chúng có thể khởi tạo allocator chính trực tiếp từ vùng nhớ đã được cung cấp. Khái niệm bootstrap allocator giúp giải thích **vấn đề phụ thuộc vòng** khi chính quá trình khởi tạo cũng cần bộ nhớ.

Các quy tắc cần xác định:

- Vùng nhớ ban đầu có kích thước và quyền truy cập nào?
- Thành phần nào được phép sử dụng nó?
- Có được phép giải phóng từng khối hay chỉ cấp phát tới hết vùng?
- Khi chuyển sang allocator chính, những khối đã cấp phát có còn hợp lệ không?
- Có cần chuyển dữ liệu hoặc metadata giữa hai cơ chế không?
- Nếu không thể khởi tạo allocator đầy đủ, runtime báo lỗi và dừng theo cách nào?

Một lỗi thiết kế nguy hiểm là để một đối tượng được cấp từ bootstrap allocator bị giải phóng bằng allocator chính không tương thích, hoặc để hai allocator cùng quản lý một vùng nhớ mà không có quy ước ownership rõ ràng.

## 5. Khởi tạo bộ cấp phát (memory allocator)

**Bộ cấp phát bộ nhớ** là thành phần quản lý việc yêu cầu, chia vùng, tái sử dụng và giải phóng bộ nhớ cho chương trình hoặc runtime. Nó thường cung cấp một giao diện để các thành phần khác yêu cầu vùng nhớ với kích thước và căn chỉnh phù hợp.

Allocator có thể quản lý:

- **Heap:** vùng nhớ phục vụ các đối tượng có vòng đời không gắn chặt với một lời gọi hàm.
- **Arena/region:** vùng nhớ cấp phát theo nhóm và có thể thu hồi cả vùng cùng lúc.
- **Pool:** nhóm khối có kích thước hoặc đặc tính định trước, giúp tái sử dụng.
- **Thread-local cache:** vùng hoặc cache riêng theo luồng để giảm tranh chấp.
- **Metadata:** cấu trúc ghi nhận khối đang dùng, khối rỗi, kích thước, căn chỉnh và trạng thái.
- **Giới hạn và thống kê:** lượng bộ nhớ đã cấp, quota, high-water mark và thông tin lỗi.

### 5.1. Những việc allocator cần làm khi khởi tạo

Một trình tự khả dĩ:

1. Nhận vùng nhớ nền từ OS, host hoặc cấu hình runtime.
2. Kiểm tra kích thước, căn chỉnh, phạm vi địa chỉ và giới hạn.
3. Thiết lập metadata tối thiểu để phân chia và theo dõi các vùng.
4. Tạo heap, arena hoặc pool theo chính sách.
5. Chuẩn bị khóa hoặc cơ chế đồng bộ nếu allocator được chia sẻ giữa nhiều luồng.
6. Khởi tạo cache theo luồng nếu kiến trúc có hỗ trợ; bước này có thể phải đợi thread subsystem.
7. Đăng ký allocator vào runtime service registry để các thành phần khác sử dụng.
8. Công bố trạng thái sẵn sàng và các chỉ số ban đầu.

Không phải allocator nào cũng có mọi bước. Một allocator đơn luồng có thể không cần khóa; allocator dùng vùng nhớ tĩnh có thể không yêu cầu OS; một runtime dùng GC có thể quản lý heap theo cách khác allocator tổng quát.

### 5.2. Căn chỉnh, kích thước và ownership

Allocator phải tôn trọng **alignment** mà đối tượng hoặc phần cứng yêu cầu. Nếu trả vùng nhớ không đủ căn chỉnh, một số thao tác có thể sai, chậm hoặc gây lỗi trên nền tảng cụ thể. Kích thước cấp phát cũng cần được kiểm tra tràn số khi cộng metadata, padding và kích thước payload.

Ownership là câu hỏi quan trọng: **ai có trách nhiệm giải phóng vùng nhớ và bằng cơ chế nào?** Một runtime có thể sử dụng quy ước cấp phát/giải phóng rõ ràng, reference counting, garbage collection, region lifetime hoặc kết hợp. Dù dùng cơ chế nào, giai đoạn bootstrap cần bảo đảm allocator và các dịch vụ quản lý lifetime không mâu thuẫn.

### 5.3. Allocator dùng chung và allocator theo luồng

Allocator dùng chung có thể cần khóa để nhiều luồng cùng truy cập an toàn, nhưng khóa tạo tranh chấp khi tải cao. Một số thiết kế sử dụng cache hoặc pool theo luồng, rồi gom hoặc trả vùng nhớ về heap chung. Khi đó, allocator cần được phối hợp với thread lifecycle: tạo cache cho luồng mới, xử lý luồng kết thúc, và không giải phóng vùng nhớ vẫn còn được luồng khác sử dụng.

### 5.4. Khi allocator khởi tạo thất bại

Nguyên nhân có thể là thiếu vùng nhớ, giới hạn quota, kích thước/căn chỉnh không hợp lệ, metadata không thể tạo, hoặc cơ chế OS/host từ chối cấp phát. Runtime cần có cách báo lỗi tối thiểu không phụ thuộc chính allocator đang lỗi, chẳng hạn mã lỗi cố định, buffer tĩnh hoặc log host.

**Không nên tiếp tục khởi tạo scheduler và dịch vụ tạo nhiều đối tượng nếu allocator thiết yếu chưa hoạt động.** Tùy sản phẩm, runtime có thể dừng hoàn toàn, chạy ở chế độ hạn chế hoặc thử lại có giới hạn.

## 6. Khởi tạo primitive luồng và đồng bộ

Trước khi một scheduler đa luồng hoạt động, runtime cần biết cách tạo hoặc sử dụng các đơn vị thực thi nền. Hệ điều hành thường cung cấp **OS thread** và primitive đồng bộ; runtime có thể bọc chúng bằng API riêng hoặc dùng một mô hình khác.

Các thành phần thường gặp:

- **Thread abstraction:** cách tạo, đặt tên, theo dõi và kết thúc luồng.
- **Mutex/lock:** bảo vệ trạng thái chia sẻ.
- **Condition variable/event/semaphore:** cho phép chờ một điều kiện hoặc tín hiệu.
- **Atomic operation:** cập nhật trạng thái đồng thời theo quy tắc bộ nhớ phù hợp.
- **Thread-local storage:** trạng thái riêng của từng luồng, như allocator cache hoặc thông tin chẩn đoán.
- **Thread registration:** đăng ký luồng với runtime, profiler, GC hoặc scheduler nếu cần.

Không phải mọi runtime đều tự tạo OS thread. Một event loop đơn luồng có thể sử dụng luồng host hiện tại. Một engine nhúng có thể nhận executor từ ứng dụng chủ. Một runtime bare-metal có thể dùng cơ chế ngắt hoặc lịch do chính firmware kiểm soát.

### 6.1. Phải xác định ai sở hữu luồng

Khi runtime được nhúng trong host, có thể host tạo thread rồi gọi vào engine. Nếu runtime tự tạo thread mà không biết vòng đời host, nó có thể tiếp tục chạy sau khi host yêu cầu dừng. Vì vậy, cần xác định:

- Ai tạo luồng?
- Ai có quyền dừng và join luồng?
- Scheduler được phép dùng bao nhiêu luồng?
- Luồng nào được gắn với allocator cache hoặc trạng thái runtime?
- Có callback nào được gọi trên thread host mà không được phép chặn?
- Khi shutdown, ai bảo đảm luồng không còn truy cập vùng nhớ sắp giải phóng?

### 6.2. Trình tự khởi tạo đồng bộ

Primitive đồng bộ thường phải sẵn sàng trước khi tạo nhiều worker. Nếu scheduler dùng mutex hoặc condition để quản lý hàng đợi, những primitive này cần được kiểm tra trước. Nếu allocator cần khóa, thứ tự giữa allocator và synchronization phải được giải quyết bằng cơ chế nền tối thiểu hoặc bằng allocator không khóa ở giai đoạn đầu.

**Không nên giả định có thể dùng mọi API thread ngay từ entry point.** Runtime phải chỉ rõ API nào được phép gọi trong giai đoạn bootstrap, API nào chỉ hợp lệ sau khi thread subsystem hoàn tất.

## 7. Khởi tạo bộ lập lịch (scheduler)

**Bộ lập lịch** quyết định công việc nào được thực hiện, khi nào được đưa vào thực thi và theo chính sách nào. Từ “scheduler” có thể chỉ nhiều tầng khác nhau:

1. **OS scheduler:** bộ lập lịch của hệ điều hành, phân chia thời gian CPU giữa các luồng hệ thống.
2. **Runtime task scheduler:** bộ lập lịch của runtime, quản lý task, job, coroutine hoặc công việc nhẹ bên trên một hay nhiều OS thread.
3. **Event loop:** cơ chế nhận và dispatch sự kiện/callback, có thể hoạt động trên một thread hoặc kết hợp nhiều thread.
4. **Application scheduler:** logic riêng của ứng dụng để quyết định thứ tự nghiệp vụ hoặc phân phối công việc.

Các tầng này có thể cùng tồn tại. Runtime task scheduler không thay thế OS scheduler: cuối cùng các OS thread vẫn cần được hệ điều hành lập lịch trên CPU. Một runtime có thể dùng scheduler của OS trực tiếp và không có task scheduler riêng.

### 7.1. Các cấu trúc cần chuẩn bị

Một scheduler có thể cần:

- Hàng đợi công việc (global queue hoặc local queue theo worker).
- Metadata của task, trạng thái và ưu tiên.
- Worker thread hoặc executor được host cung cấp.
- Cơ chế đánh thức worker khi có công việc mới.
- Bộ định thời hoặc timer queue cho tác vụ trì hoãn.
- Chính sách giới hạn đồng thời, backpressure và fairness.
- Cơ chế hủy, timeout và xử lý lỗi của task.
- Thống kê số task đang chờ, đang chạy và đã hoàn thành.

### 7.2. Trình tự khởi tạo scheduler

Một trình tự an toàn thường là:

1. Xác nhận allocator và primitive đồng bộ cần thiết đã sẵn sàng.
2. Tạo cấu trúc hàng đợi và trạng thái scheduler.
3. Thiết lập chính sách số worker, giới hạn và ưu tiên.
4. Tạo worker thread hoặc liên kết executor host.
5. Khởi tạo cơ chế wake-up, timer và xử lý shutdown nếu chúng thuộc scheduler.
6. Kiểm tra worker đã đăng ký và có thể nhận tín hiệu.
7. Chỉ sau đó mới cho phép nhận task bình thường hoặc công bố scheduler ready.

Có thiết kế tạo worker trước nhưng giữ chúng ở trạng thái chờ cho tới khi tất cả dịch vụ phụ thuộc đã sẵn sàng. Điều này tránh worker thực thi task quá sớm trong khi runtime vẫn đang khởi tạo.

### 7.3. Không khởi chạy công việc quá sớm

Giả sử scheduler bắt đầu chạy ngay sau khi tạo worker. Một task khởi tạo module có thể được lấy ra trước khi module registry hoặc host API đã đăng ký xong. Kết quả là lỗi phụ thuộc khó tái hiện vì thứ tự thread thay đổi theo thời điểm.

Giải pháp kiến trúc có thể là **bootstrap barrier** hoặc trạng thái scheduler rõ ràng: **CREATED**, **INITIALIZING**, **READY**, **STOPPING**, **STOPPED**. Chỉ task được phép trong giai đoạn bootstrap mới có thể chạy trước trạng thái READY. Các trạng thái này là ví dụ; tên và số lượng trạng thái tùy thiết kế.

## 8. Scheduler và allocator phụ thuộc lẫn nhau như thế nào?

Hai thành phần này thường tạo thành quan hệ phụ thuộc hai chiều:

- Allocator cần thread subsystem để tạo cache theo luồng hoặc xử lý đồng thời.
- Scheduler cần allocator để tạo queue, task, worker metadata và stack phụ trợ.
- Khi worker bắt đầu chạy, nó có thể cần allocator thread-local.
- Khi worker kết thúc, scheduler phải bảo đảm các task và vùng nhớ liên quan được thu hồi đúng cách.

Để phá vòng phụ thuộc, có thể dùng một số chiến lược:

| Chiến lược | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| **Bootstrap allocator** | Dùng vùng nhớ tối giản để tạo cấu trúc ban đầu, sau đó bật allocator đầy đủ. | Cần quản lý chuyển tiếp và lifetime rõ ràng. |
| **Allocator không phụ thuộc scheduler** | Allocator nền hoạt động bằng cơ chế đơn giản hoặc khóa của OS. | Có thể chưa tối ưu cho tải đồng thời. |
| **Scheduler bootstrap đơn luồng** | Khởi tạo dịch vụ tuần tự trên thread hiện tại, bật worker pool sau. | Giai đoạn đầu chưa tận dụng song song. |
| **Host-provided executor** | Runtime dùng scheduler/allocator mà host đã cung cấp. | Phải thỏa thuận rõ ownership, thread safety và shutdown. |
| **Khởi tạo lazy có kiểm soát** | Chỉ tạo cache hoặc worker bổ sung khi thành phần đã đủ điều kiện. | Cần xử lý chi phí và lỗi ở lần dùng đầu. |

Không có chiến lược nào phù hợp cho mọi runtime. Điều quan trọng là vẽ ra **đồ thị phụ thuộc thực**, tìm chu trình, xác định primitive tối thiểu và nêu rõ điểm chuyển từ bootstrap sang hoạt động đầy đủ.

## 9. Những dịch vụ runtime thường được khởi tạo

Bộ cấp phát và scheduler là nền tảng quan trọng, nhưng runtime còn có thể cần các dịch vụ khác.

| Dịch vụ | Vai trò | Phụ thuộc có thể có |
| --- | --- | --- |
| **Clock / time source** | Lấy thời gian hiện tại hoặc thời gian đơn điệu để đo khoảng thời gian. | OS, host hoặc bộ đếm phần cứng. |
| **Timer service** | Đánh thức tác vụ tại thời điểm hoặc sau khoảng trễ. | Clock, scheduler/event loop. |
| **I/O service** | Quản lý thao tác tệp, mạng, thiết bị và I/O bất đồng bộ. | OS API, scheduler, buffer allocator. |
| **Logging / diagnostics** | Ghi sự kiện, lỗi, trace và số liệu. | Buffer, clock, sink hoặc host logger. |
| **Error / exception handling** | Chuẩn hóa báo lỗi, unwind hoặc truyền lỗi qua ranh giới. | Metadata, stack/frame, cơ chế nền tảng. |
| **Module / loader service** | Nạp module, phân giải phụ thuộc, quản lý symbol hoặc plugin. | Allocator, filesystem/host API, error service. |
| **Configuration service** | Cung cấp cấu hình hiệu lực, biến môi trường và feature flag. | Nguồn cấu hình, parser, bảo mật. |
| **Signal / event service** | Nhận tín hiệu và sự kiện từ host/OS, chuyển tới thành phần phù hợp. | Thread, event loop, OS callback. |
| **Metrics / profiler** | Theo dõi CPU, bộ nhớ, task, latency và hoạt động runtime. | Clock, buffer, sampling và quyền quan sát. |
| **Security / capability service** | Quản lý quyền, sandbox và năng lực được host cấp. | Host policy, OS security, module loader. |

Các dịch vụ này không nhất thiết được bật cùng lúc. Một runtime nhúng có thể nhận logger, clock hoặc I/O service từ host. Một chương trình native nhỏ có thể gọi API OS trực tiếp. Một runtime có thể không có exception unwinding hoặc profiler tích hợp.

### 9.1. Clock và timer không phải một thứ

Clock cung cấp mốc thời gian; timer service sử dụng clock để quản lý các sự kiện cần kích hoạt sau một khoảng hoặc tại một thời điểm. Khi khởi tạo, cần phân biệt:

- **Wall-clock time:** thời gian lịch, có thể bị điều chỉnh.
- **Monotonic clock:** thời gian tăng theo một chiều dùng để đo duration/timeout; không nên giả định nó có mốc lịch.
- **Timer resolution:** độ phân giải và độ chính xác mà nền tảng có thể cung cấp.
- **Timer dispatch:** cách sự kiện timer được chuyển tới callback/task.

Nếu timeout được tính bằng wall-clock có thể bị ảnh hưởng khi đồng hồ hệ thống thay đổi. Runtime nên dùng nguồn thời gian phù hợp với mục đích và tài liệu hóa giới hạn.

### 9.2. Logging và xử lý lỗi ở giai đoạn sớm

Một lỗi trong allocator hoặc scheduler có thể xảy ra trước khi logger đầy đủ sẵn sàng. Do đó, runtime thường cần **đường báo lỗi tối thiểu**: mã lỗi cố định, buffer tĩnh, ghi ra host hoặc cơ chế dừng an toàn.

Sau khi logging và diagnostics đầy đủ được khởi tạo, thông tin chi tiết hơn có thể được ghi. Nhưng không nên để lỗi bootstrap im lặng chỉ vì logger chưa có. Cũng cần tránh logger gọi ngược allocator/scheduler đang lỗi, tạo vòng lặp hoặc deadlock.

## 10. Khởi tạo dịch vụ theo dependency graph

Mỗi dịch vụ nên mô tả ít nhất bốn điều:

1. **Preconditions:** điều gì phải sẵn sàng trước khi gọi initializer?
2. **Initialization action:** initializer tạo, đăng ký hoặc kiểm tra tài nguyên nào?
3. **Postconditions:** sau khi thành công, thành phần bảo đảm điều gì?
4. **Failure/cleanup:** nếu thất bại giữa chừng, tài nguyên nào phải được thu hồi và trạng thái nào được công bố?

Ví dụ:

| Dịch vụ | Điều kiện trước | Điều kiện sau thành công |
| --- | --- | --- |
| Allocator | Vùng nhớ nền hợp lệ; error path tối thiểu. | Có thể cấp phát/giải phóng theo hợp đồng đã định. |
| Thread primitives | Allocator hoặc vùng metadata nền; host thread API sẵn có. | Mutex/event/TLS cần thiết có thể sử dụng. |
| Scheduler | Allocator, thread primitives, policy. | Có thể nhận và dispatch task theo trạng thái được công bố. |
| Timer | Clock, scheduler hoặc event loop. | Có thể đăng ký và dispatch timer. |
| I/O service | OS/host I/O API, buffer, executor. | Có thể thực hiện loại I/O được công bố. |
| Module loader | Allocator, error handling, module policy. | Có thể nạp/phân giải module theo hợp đồng. |
| Application services | Các runtime service bắt buộc. | Logic nghiệp vụ có thể bắt đầu theo điều kiện của ứng dụng. |

Một registry có thể ghi trạng thái của từng dịch vụ, nhưng registry cũng phải được khởi tạo bằng cơ chế nền đơn giản. Không nên tạo một hệ thống quản lý phụ thuộc quá phức tạp đến mức nó lại cần toàn bộ runtime chưa sẵn sàng.

## 11. Khởi tạo tuần tự, song song và lazy initialization

### 11.1. Khởi tạo tuần tự

Các dịch vụ được khởi tạo theo thứ tự đã định. Cách này dễ hiểu, dễ gỡ lỗi và phù hợp với các thành phần có phụ thuộc chặt. Đổi lại, startup có thể dài hơn nếu nhiều dịch vụ độc lập có thể khởi tạo song song.

### 11.2. Khởi tạo song song

Khi dependency graph cho thấy hai dịch vụ không phụ thuộc nhau, runtime có thể khởi tạo chúng đồng thời. Ví dụ, đọc một số cấu hình và chuẩn bị nguồn clock có thể tiến hành song song nếu không chia sẻ trạng thái chưa an toàn.

Cần xử lý:

- Một initializer thất bại trong khi initializer khác vẫn đang chạy.
- Tài nguyên chung có cần đồng bộ không.
- Trình tự công bố trạng thái READY.
- Hủy và thu hồi các dịch vụ đã thành công nếu toàn bootstrap thất bại.
- Log và trace có đủ thông tin để dựng lại thứ tự thực tế không.

### 11.3. Lazy initialization

Một dịch vụ được tạo ở lần sử dụng đầu thay vì trong bootstrap. Cách này giảm startup cost và tránh tạo những thành phần không dùng tới. Tuy nhiên, request đầu tiên có thể chịu chi phí tạo dịch vụ; đồng thời nhiều thread cùng yêu cầu lần đầu có thể tạo trùng hoặc race condition nếu không có cơ chế đồng bộ.

Lazy initialization phù hợp khi dịch vụ không bắt buộc cho readiness và có thể tạo an toàn, có giới hạn, có cách xử lý lỗi rõ ràng. Không nên dùng lazy init cho tài nguyên thiết yếu nếu việc tạo trễ khiến trạng thái hệ thống không thể dự đoán.

## 12. Vòng đời trạng thái của một dịch vụ runtime

Một dịch vụ có thể có vòng đời trạng thái như sau:

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: bắt đầu bootstrap
    Initializing --> Ready: postconditions đạt
    Initializing --> Failed: lỗi khởi tạo
    Failed --> Initializing: retry có kiểm soát
    Failed --> Stopped: từ bỏ
    Ready --> Stopping: yêu cầu shutdown
    Stopping --> Stopped: đã dừng và thu hồi
    Stopped --> [*]
~~~

Đây là mô hình trạng thái minh họa. Có runtime không retry; có runtime hỗ trợ reinitialize; một số dịch vụ có trạng thái DEGRADED hoặc PARTIAL. Điều quan trọng là **không công bố READY trước khi postconditions được đáp ứng**, và không cho thành phần khác sử dụng một dịch vụ đã ở STOPPING.

Nếu có retry, cần xác định lỗi nào có thể thử lại, thời gian chờ, số lần tối đa và điều kiện tài nguyên đã được thu hồi trước khi thử. Retry vô hạn trong bootstrap có thể khiến tiến trình tồn tại nhưng không bao giờ phục vụ.

## 13. Xử lý thất bại và rollback khi bootstrap dở dang

Khởi tạo không phải lúc nào cũng thành công toàn bộ. Ví dụ, allocator và scheduler đã khởi tạo, nhưng timer service không thể đăng ký với host. Runtime phải biết xử lý các tài nguyên đã tạo.

Một chiến lược phổ biến là **ghi nhận từng bước đã thành công** và hủy theo thứ tự ngược phụ thuộc:

~~~mermaid
flowchart TD
    A["Khởi tạo allocator"] --> B["Khởi tạo đồng bộ"]
    B --> C["Khởi tạo scheduler"]
    C --> D["Khởi tạo timer"]
    D --> E["Khởi tạo I/O"]
    E --> F["Bootstrap hoàn tất"]
    D -.->|"Nếu thất bại"| X["Đánh dấu bootstrap FAILED"]
    E -.->|"Nếu thất bại"| X
    X --> R1["Dừng I/O/timer nếu đã tạo"]
    R1 --> R2["Dừng scheduler và join worker"]
    R2 --> R3["Thu hồi primitive đồng bộ"]
    R3 --> R4["Giải phóng vùng nhớ runtime"]
    R4 --> Z["Báo lỗi qua đường tối thiểu"]
~~~

Sơ đồ minh họa nguyên tắc cleanup ngược. Thứ tự thật phải tuân theo quan hệ sử dụng: **không giải phóng allocator khi worker vẫn có thể cấp phát**, không hủy mutex khi thread còn chờ, và không đóng logger trước khi các bước cleanup cần ghi log đã hoàn tất.

### 13.1. Phân biệt rollback và shutdown bình thường

- **Rollback bootstrap:** hủy các tài nguyên được tạo trong lần khởi tạo chưa hoàn thành, đưa runtime về trạng thái thất bại hoặc có thể thử lại.
- **Shutdown bình thường:** ngừng nhận công việc mới, drain hoặc hủy task theo chính sách, dừng worker, flush dữ liệu và giải phóng tài nguyên theo thứ tự.
- **Crash/force termination:** cleanup trong ứng dụng có thể không chạy; OS thường thu hồi tài nguyên tiến trình nhưng không bảo đảm side effect bên ngoài đã được hoàn tác.

Một runtime tốt xác định rõ dịch vụ nào có cleanup idempotent, dịch vụ nào chỉ hủy một lần, và ai sở hữu tài nguyên được host cấp.

## 14. Một ví dụ bootstrap bằng giả mã

Đoạn dưới đây mô tả **ý tưởng điều phối**, không thuộc một ngôn ngữ lập trình cụ thể và không phải API thực tế:

~~~text
function bootstrap_runtime(host):
    state = create_minimal_bootstrap_state()

    if not initialize_minimal_error_path(state, host):
        return FATAL_BOOTSTRAP_ERROR

    if not initialize_allocator(state, host.memory_provider):
        report_minimal_error("allocator initialization failed")
        return FATAL_BOOTSTRAP_ERROR
    state.mark_ready("allocator")

    if not initialize_thread_primitives(state, host.thread_provider):
        goto rollback
    state.mark_ready("thread_primitives")

    if not initialize_scheduler(state, host.executor):
        goto rollback
    state.mark_ready("scheduler")

    if not initialize_clock_and_timers(state, host.clock):
        goto rollback
    state.mark_ready("timers")

    if not initialize_io_services(state, host.io_provider):
        goto rollback
    state.mark_ready("io")

    if not initialize_module_services(state, host.module_policy):
        goto rollback
    state.mark_ready("modules")

    if not validate_runtime_postconditions(state):
        goto rollback

    state.publish_runtime_ready()
    return SUCCESS

rollback:
    state.prevent_new_tasks()
    state.stop_io_and_timers_if_ready()
    state.stop_scheduler_and_join_workers()
    state.destroy_thread_primitives_if_ready()
    state.destroy_allocator_if_ready()
    report_minimal_error("runtime bootstrap failed")
    return FAILURE
~~~

Trong triển khai thật, nhãn rollback chỉ là ký hiệu luồng điều khiển. Có thể dùng stack cleanup, scope guard, transaction-like initializer hoặc cơ chế khác. Điểm quan trọng là mỗi initializer phải biết **đã tạo những tài nguyên nào** để cleanup đúng phần, kể cả khi lỗi xảy ra giữa chừng.

Ví dụ trên cũng giả định timer phụ thuộc scheduler, I/O phụ thuộc scheduler và allocator. Một runtime khác có thể không có những phụ thuộc đó hoặc dùng dịch vụ host.

## 15. Khởi tạo runtime trong các kiểu môi trường

| Bối cảnh | Thành phần runtime có thể tự khởi tạo | Thành phần có thể do host/OS cung cấp |
| --- | --- | --- |
| **Ứng dụng native thông thường** | Allocator, logging, thư viện, thread pool, timer hoặc dịch vụ riêng. | Process, virtual memory, OS thread, file/network API. |
| **VM thực thi bytecode** | Heap VM, interpreter/JIT, call frames, GC, module registry, scheduler tác vụ. | Tiến trình host, bộ nhớ, thread, file/network và clock của OS. |
| **Engine nhúng trong ứng dụng chủ** | Trạng thái VM, allocator nội bộ, module registry và task coordination nếu được cấu hình. | Allocator, executor, logger, clock hoặc I/O được host truyền vào. |
| **Trình duyệt / môi trường sandbox** | Engine thực thi, heap, task/event scheduling, module state. | API host, sandbox, tiến trình và dịch vụ của trình duyệt/OS. |
| **Dịch vụ server** | Pool worker, connection pool, cache, timer, metrics, module services. | Process/container runtime, OS, network stack, storage và dịch vụ ngoài. |
| **Hệ thống nhúng/bare-metal** | Heap/pool tĩnh, scheduler, timer, driver service, error path. | Firmware, bootloader và một phần khởi tạo phần cứng. |

**Một thành phần được cung cấp từ host vẫn có thể được runtime đăng ký và kiểm tra trong bootstrap.** Ví dụ host đưa vào một executor đã chạy; runtime cần xác nhận executor đáp ứng hợp đồng và đăng ký callback, chứ không nhất thiết tạo scheduler mới.

## 16. Những lỗi thiết kế thường gặp

### 16.1. Khởi tạo vòng (circular initialization)

A cần B để khởi tạo, B lại gọi A trước khi A READY. Kết quả có thể là deadlock, đọc trạng thái chưa hoàn chỉnh hoặc gọi initializer lặp. Cần phân tích dependency graph, chia interface tối thiểu hoặc dùng hai pha: tạo cấu trúc trước, kích hoạt sau.

### 16.2. Dùng allocator chưa sẵn sàng

Logger hoặc error handler cấp phát động trong khi allocator chưa hoạt động, rồi lỗi không thể được báo. Cần một error path tối thiểu và giới hạn rõ API nào được gọi ở giai đoạn đầu.

### 16.3. Worker chạy trước khi runtime READY

Scheduler nhận task quá sớm, worker truy cập service chưa khởi tạo hoặc cấu hình chưa được công bố. Cần bootstrap barrier, queue chưa dispatch hoặc phân loại task bootstrap và task thường.

### 16.4. Khởi tạo đồng thời nhưng thiếu đồng bộ

Hai thread cùng khởi tạo singleton/service, tạo trùng tài nguyên hoặc ghi đè trạng thái. Cần state machine, primitive đồng bộ và quy tắc thread-safety rõ ràng.

### 16.5. Cleanup sai thứ tự

Allocator bị hủy trước worker, logger bị đóng khi cleanup còn cần log, timer bị giải phóng khi callback còn trong hàng đợi. Cần cleanup ngược dependency graph, drain callback và join worker trước khi thu hồi nền tảng.

### 16.6. Công bố readiness quá sớm

Health check chỉ xác nhận process tồn tại, nhưng scheduler chưa dispatch được hoặc I/O thiết yếu chưa hoạt động. Readiness cần dựa trên postconditions thực tế của dịch vụ, không chỉ một cờ khởi động.

### 16.7. Retry vô hạn hoặc không phân loại lỗi

Thiếu cấu hình vĩnh viễn nhưng runtime cứ thử lại; hoặc lỗi tạm thời bị coi là fatal. Cần phân biệt lỗi có thể thử lại, lỗi cấu hình, lỗi tài nguyên và lỗi nội bộ; đặt giới hạn, backoff và quan sát rõ ràng.

## 17. Quan sát và chẩn đoán bootstrap

Khi startup chậm, treo hoặc thất bại, hãy ghi mốc cho từng dịch vụ thay vì chỉ ghi “runtime starting”.

Một log sự kiện tối thiểu có thể gồm:

~~~text
timestamp | component | event | duration | result | dependency
t0        | runtime   | bootstrap_started | -      | -       | -
t1        | allocator | initialize        | 12 ms  | ready   | memory_provider
t2        | threads   | initialize        | 3 ms   | ready   | allocator
t3        | scheduler | initialize        | 28 ms  | ready   | threads
t4        | timers    | initialize        | 2 ms   | ready   | clock,scheduler
t5        | io        | initialize        | 41 ms  | ready   | scheduler
t6        | runtime   | bootstrap_ready   | total  | success | all_required
~~~

Đây là dữ liệu giả định. Log thực tế nên dùng clock phù hợp để đo duration; tránh phụ thuộc wall-clock có thể bị điều chỉnh. Mỗi sự kiện cần có định danh instance/runtime để ghép với trace và metrics.

### 17.1. Chỉ số nên có

- Tổng thời gian bootstrap và thời gian của từng initializer.
- Số lượng và dung lượng vùng nhớ bootstrap/heap/pool.
- Số worker đã tạo, số worker đang hoạt động và lỗi tạo thread.
- Số task chờ trước/sau khi scheduler READY.
- Số timer, callback và I/O request được đăng ký.
- Số lần retry, lỗi phụ thuộc và thời gian chờ.
- Thời điểm initialized, ready và bắt đầu nhận công việc.
- Trạng thái cleanup nếu bootstrap thất bại.

### 17.2. Bảng chẩn đoán nhanh

| Triệu chứng | Nơi kiểm tra đầu tiên | Khả năng cần xem xét |
| --- | --- | --- |
| Dừng ngay sau process start | Bootstrap log, error path tối thiểu | Entry point, cấu hình, allocator hoặc dịch vụ nền đầu tiên. |
| Treo khi khởi tạo scheduler | Dependency graph, lock/thread trace | Deadlock, worker chưa đăng ký, allocator lock hoặc executor host. |
| Lỗi cấp phát khi tạo worker | Allocator metrics, thread stack/metadata | Thiếu quota, căn chỉnh, stack size hoặc vòng phụ thuộc. |
| Worker chạy nhưng task không tiến triển | Queue, wake-up, scheduler state | Scheduler chưa dispatch, timer/event không đánh thức, task bị block. |
| Timer đăng ký được nhưng không chạy | Clock source, timer queue, event loop | Clock không đúng, scheduler chưa sẵn sàng, callback bị kẹt. |
| I/O khởi tạo chậm | Network/filesystem trace, dependency health | DNS, TLS, quyền, kết nối downstream hoặc retry. |
| Runtime báo ready nhưng request đầu lỗi | Readiness contract và app initialization | Thiếu service nghiệp vụ hoặc lazy init chưa xử lý. |
| Shutdown treo | Task/worker state, callback và resource ownership | Chờ worker, callback còn pending, khóa hoặc tài nguyên chưa đóng. |

## 18. Bảo đảm an toàn trong giai đoạn bootstrap

Bootstrap chạy ở thời điểm hệ thống chưa đầy đủ, vì vậy các quy tắc bảo vệ càng quan trọng:

- **Giới hạn quyền:** chỉ yêu cầu quyền OS/host cần thiết; không mở quyền rộng chỉ để tiện khởi tạo.
- **Kiểm tra đầu vào:** xác thực kích thước vùng nhớ, cấu hình, số worker, queue limit và tham số timer trước khi sử dụng.
- **Không để trạng thái dở dang lộ ra:** dịch vụ chưa READY không được công bố như thể có thể sử dụng.
- **Giữ ownership rõ:** xác định ai sở hữu thread, buffer, handle, callback và module.
- **Hạn chế side effect:** bootstrap không nên gửi thông báo, thực hiện giao dịch hoặc ghi dữ liệu nghiệp vụ thật ngoài dự kiến.
- **Có đường lỗi độc lập:** lỗi allocator/logger không được khiến runtime mất hoàn toàn khả năng báo nguyên nhân.
- **Giới hạn retry và tài nguyên:** tránh tạo vòng lặp tiêu thụ CPU/RAM vô hạn khi phụ thuộc không sẵn sàng.
- **Bảo vệ thứ tự shutdown:** không giải phóng nền tảng khi còn tác vụ có thể sử dụng chúng.

Với runtime chạy mã không tin cậy, cần xác định sandbox/capability trước khi cho mã đó thực thi. Việc khởi tạo VM không tự động bảo đảm chương trình được cách ly an toàn; quyền truy cập cuối cùng còn phụ thuộc host và OS.

## 19. Ghi nhớ

**Runtime bootstrap** đưa chương trình từ trạng thái ban đầu tới trạng thái đủ nền tảng để thực thi. Bộ cấp phát cung cấp cách quản lý bộ nhớ; primitive luồng và đồng bộ tạo nền cho thực thi đồng thời; scheduler điều phối task; các dịch vụ như clock, timer, I/O, logging, loader và xử lý lỗi hỗ trợ hoạt động của runtime và ứng dụng.

Ba nguyên tắc cần giữ:

1. **Khởi tạo theo phụ thuộc:** mỗi dịch vụ cần nêu preconditions, postconditions, lỗi và cleanup; tránh vòng phụ thuộc và công bố READY quá sớm.
2. **Phân biệt trách nhiệm:** OS scheduler lập lịch luồng hệ thống; runtime scheduler điều phối task ở cấp runtime; allocator quản lý vùng nhớ của nó; các dịch vụ khác có thể do host cung cấp.
3. **Thiết kế cả đường thất bại:** bootstrap có thể dừng giữa chừng, nên phải biết dừng worker, hủy timer, thu hồi tài nguyên và báo lỗi theo thứ tự an toàn.

Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình. Khi hiểu được cách allocator, scheduler và các dịch vụ nền được tạo ra, ta có thể giải thích vì sao chương trình cần thời gian khởi động, vì sao một dịch vụ có thể chưa sẵn sàng dù process đã tồn tại, và cách chẩn đoán lỗi xảy ra trước khi logic ứng dụng bắt đầu.
