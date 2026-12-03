# Lỗi trang do truy cập hợp lệ và lỗi truy cập không hợp lệ

## 1. Page fault không phải lúc nào cũng là lỗi chương trình

Khi CPU thực hiện lệnh đọc, ghi hoặc lấy lệnh từ bộ nhớ, địa chỉ mà chương trình sử dụng thường là **địa chỉ ảo (virtual address)**. Phần cứng quản lý bộ nhớ (**MMU**) phối hợp với hệ điều hành để kiểm tra ánh xạ, quyền truy cập và tìm trang vật lý tương ứng. Nếu không thể hoàn tất truy cập ngay bằng trạng thái ánh xạ hiện tại, CPU có thể phát sinh một **page fault (lỗi trang)** để hệ điều hành xử lý.

Tên gọi “fault” dễ khiến người học nghĩ rằng chương trình đã làm sai. Thực tế, page fault có thể là một phần bình thường của cơ chế **demand paging**, nạp dữ liệu khi cần, copy-on-write hoặc mở rộng stack. Hệ điều hành xử lý xong, CPU thử lại chính lệnh gây fault và chương trình tiếp tục như bình thường. Chỉ khi truy cập không thể được chấp nhận hoặc không thể khôi phục, hệ điều hành mới báo lỗi cho chương trình hoặc kết thúc tiến trình.

Bài học thuộc chương **Bố trí bộ nhớ** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là phân biệt **truy cập hợp lệ nhưng trang chưa sẵn sàng trong RAM** với **truy cập không hợp lệ hoặc vi phạm quyền**, cách MMU và kernel xử lý, và những dấu hiệu có thể quan sát khi chương trình chạy.

| Khái niệm | Ý nghĩa |
|---|---|
| **Virtual address** | Địa chỉ mà lệnh chương trình sử dụng trong không gian địa chỉ ảo |
| **Physical page/frame** | Trang/khung trang trong bộ nhớ vật lý |
| **Page table** | Cấu trúc ánh xạ địa chỉ ảo sang trang vật lý cùng thông tin trạng thái/quyền |
| **MMU** | Phần cứng thực hiện dịch địa chỉ và kiểm tra quyền truy cập bộ nhớ |
| **TLB** | Bộ nhớ đệm các bản dịch địa chỉ để tăng tốc truy cập |
| **Page fault** | Exception/trap phát sinh khi phần cứng không thể hoàn tất một truy cập bộ nhớ theo trạng thái ánh xạ hiện tại |
| **Valid page fault** | Fault mà hệ điều hành có thể xử lý hợp lệ, chẳng hạn nạp trang hoặc tạo bản sao khi ghi |
| **Invalid access/protection fault** | Truy cập không thuộc vùng hợp lệ hoặc vi phạm quyền, không thể được chấp nhận theo hợp đồng bộ nhớ |

**Page fault là sự kiện ở tầng phần cứng/hệ điều hành; lỗi truy cập bộ nhớ là kết quả ở tầng chương trình.** Hai khái niệm có liên quan nhưng không đồng nhất.

## 2. CPU kiểm tra truy cập bộ nhớ như thế nào?

### 2.1. Địa chỉ ảo và ánh xạ trang

Mỗi tiến trình thường có một **không gian địa chỉ ảo** riêng. Khi một lệnh truy cập địa chỉ, CPU/MMU cần xác định địa chỉ đó thuộc trang ảo nào, trang đã được ánh xạ tới frame vật lý nào và thao tác hiện tại có quyền thực hiện hay không.

Địa chỉ ảo thường được chia thành:

- **Virtual page number (VPN):** phần xác định trang ảo.
- **Page offset:** vị trí byte bên trong trang.

Ví dụ với kích thước trang giả định 4 KiB:

~~~text
Virtual address
+--------------------------+----------------+
| Virtual page number      | Page offset    |
+--------------------------+----------------+
             |                     |
             v                     v
        Page table             Giữ nguyên
             |
             v
        Physical frame
+--------------------------+----------------+
| Physical frame number    | Page offset    |
+--------------------------+----------------+
~~~

Kích thước 4 KiB là phổ biến trên nhiều hệ thống nhưng không phải duy nhất. CPU/OS có thể hỗ trợ nhiều page size, gồm huge page hoặc large page. Sơ đồ chỉ minh họa nguyên tắc dịch địa chỉ.

### 2.2. Page table entry chứa thông tin gì?

Một **page table entry (PTE)** có thể chứa:

| Thông tin | Vai trò |
|---|---|
| **Present/valid state** | Cho biết trang có đang được ánh xạ theo trạng thái phần cứng yêu cầu hay không |
| **Physical frame number** | Frame vật lý tương ứng nếu có ánh xạ hiện diện |
| **Read/write permission** | Kiểm soát thao tác đọc/ghi theo quyền được cấu hình |
| **Execute permission** | Kiểm soát khả năng lấy lệnh từ trang, ví dụ cơ chế NX/XN trên kiến trúc hỗ trợ |
| **User/supervisor permission** | Phân biệt quyền truy cập từ chế độ người dùng và kernel |
| **Accessed/dirty state** | Ghi nhận trang đã được truy cập hoặc ghi, tùy kiến trúc |
| **Software-defined bits/metadata** | Có thể được OS dùng để quản lý trạng thái trang khi phần cứng cho phép |

PTE không chỉ nói “địa chỉ này có tồn tại hay không”. Nó còn tham gia kiểm soát quyền, trạng thái hiện diện và các thuộc tính bộ nhớ.

### 2.3. TLB miss không đồng nghĩa page fault

**TLB** lưu những bản dịch địa chỉ gần đây. Nếu địa chỉ cần truy cập không có trong TLB, CPU có thể thực hiện page-table walk để tìm PTE. Nếu PTE hợp lệ và quyền phù hợp, truy cập tiếp tục mà **không cần page fault** trên nhiều kiến trúc có page-table walk bằng phần cứng.

Chỉ khi quá trình dịch/kiểm tra phát hiện trạng thái không thể xử lý trực tiếp theo quy tắc phần cứng, CPU mới phát sinh page fault hoặc exception tương ứng. Một số kiến trúc có cơ chế xử lý TLB miss riêng, nhưng **TLB miss là cache miss của bản dịch**, còn **page fault là exception cần xử lý ánh xạ/quyền**.

## 3. Hai nhóm tình huống cần phân biệt

Một cách nhìn hữu ích là tách hai câu hỏi:

1. **Địa chỉ và thao tác có hợp lệ trong không gian địa chỉ của tiến trình không?**
2. **Trang đã hiện diện và sẵn sàng trong bộ nhớ vật lý chưa?**

| Tình huống | Vùng địa chỉ/quyền | Trang vật lý hiện diện? | Kết quả thường gặp |
|---|---|---|---|
| Trang đã ánh xạ và có quyền | Hợp lệ | Có | Truy cập tiếp tục, thường không fault |
| Trang hợp lệ nhưng chưa được nạp | Hợp lệ | Chưa | Page fault có thể được kernel xử lý rồi retry |
| Trang hợp lệ theo copy-on-write, nhưng PTE hiện read-only | Ghi được phép theo mapping logic | Có thể có trang dùng chung | Fault để kernel tạo bản sao và cập nhật mapping |
| Địa chỉ không thuộc vùng mapping hợp lệ | Không hợp lệ | Không có mapping hợp lệ | Fault không thể phục hồi, báo lỗi truy cập |
| Trang có mapping nhưng thao tác vi phạm quyền | Không hợp lệ với thao tác đó | Có thể có | Protection fault, thường báo lỗi |

Điểm cốt lõi: **valid/invalid nói về quyền và hợp đồng mapping; present/not-present nói về trạng thái ánh xạ vật lý hiện tại**. Một địa chỉ có thể hợp lệ dù trang chưa nằm trong RAM; ngược lại, một trang có thể đang ở RAM nhưng tiến trình vẫn không được phép ghi hoặc thực thi nó.

## 4. Page fault do truy cập hợp lệ (valid/handled page fault)

### 4.1. Demand paging: trang hợp lệ nhưng chưa ở RAM

Với **demand paging**, hệ điều hành không nhất thiết nạp mọi trang của chương trình vào RAM ngay khi khởi chạy. Nó có thể thiết lập vùng địa chỉ hợp lệ và chỉ nạp nội dung khi chương trình lần đầu truy cập trang đó.

Ví dụ, một ứng dụng có vùng ánh xạ file lớn. Khi chương trình chưa đọc một trang nào đó, nội dung trang có thể chưa được đưa vào RAM. Lần đầu truy cập tạo page fault; kernel kiểm tra mapping, lấy dữ liệu cần thiết và cập nhật page table. Sau đó CPU thực hiện lại lệnh đọc.

~~~mermaid
sequenceDiagram
    participant CPU
    participant K as Kernel
    participant M as Memory / backing store
    CPU->>CPU: Truy cập virtual page chưa resident
    CPU->>K: Page fault
    K->>K: Kiểm tra mapping và quyền
    K->>M: Cấp frame hoặc đọc nội dung trang nếu cần
    M-->>K: Trang đã sẵn sàng
    K->>K: Cập nhật page table / TLB state
    K-->>CPU: Trở về từ fault
    CPU->>CPU: Retry lệnh gây fault
~~~

Fault này **không phải lỗi logic của chương trình**. Nó là cách hệ điều hành nạp dữ liệu theo nhu cầu.

### 4.2. Demand-zero page: trang mới được cấp và khởi tạo bằng 0

Một vùng nhớ ảo có thể được cấp phát hợp lệ nhưng chưa có frame vật lý riêng. Khi chương trình lần đầu đọc hoặc ghi trang, kernel có thể:

1. Cấp một frame vật lý mới.
2. Thiết lập nội dung ban đầu theo quy tắc, thường là các byte bằng 0 đối với anonymous zero-fill memory.
3. Cập nhật PTE để ánh xạ trang.
4. Cho lệnh truy cập được thử lại.

Một số hệ thống có thể dùng **zero page dùng chung chỉ đọc** cho thao tác đọc đầu tiên, rồi tạo frame riêng khi có ghi. Chi tiết phụ thuộc OS và chính sách bộ nhớ.

### 4.3. File-backed mapping

Một vùng địa chỉ có thể ánh xạ tới file. Trang được đọc từ file khi cần, thay vì phải nạp toàn bộ file vào RAM lúc gọi API mapping. Điều này thường gặp khi:

- Nạp executable và shared library.
- Dùng memory-mapped file để truy cập dữ liệu.
- Chia sẻ vùng file giữa các tiến trình theo chính sách hệ thống.

Nếu trang đã có trong page cache, fault có thể được xử lý mà không cần đọc thiết bị lưu trữ. Nếu dữ liệu chưa có trong RAM, hệ điều hành có thể phải thực hiện I/O để nạp trang.

### 4.4. Trang được đưa ra swap rồi truy cập lại

Khi áp lực bộ nhớ tăng, một số hệ điều hành có thể đưa trang anonymous ít được sử dụng sang **swap/backing store**. Mapping logic vẫn được duy trì, nhưng nội dung không còn ở frame RAM ban đầu.

Khi chương trình truy cập lại, page fault cho phép kernel nhận diện trạng thái, đọc nội dung từ swap vào frame mới, cập nhật mapping và tiếp tục lệnh. Đây là truy cập hợp lệ nhưng có thể rất chậm do I/O.

Swap không bắt buộc có trên mọi OS hoặc mọi cấu hình. Hệ thống có thể dùng những cơ chế quản lý bộ nhớ khác; khái niệm quan trọng là **trang có thể hợp lệ dù nội dung phải được khôi phục từ nơi lưu trữ khác**.

### 4.5. Copy-on-write (COW)

**Copy-on-write** cho phép nhiều mapping tạm thời chia sẻ cùng một trang vật lý, thường được đánh dấu chỉ đọc để phát hiện lần ghi đầu tiên. Khi một tiến trình ghi, CPU phát sinh protection page fault. Kernel xác định đây là mapping COW hợp lệ, cấp một frame mới, sao chép nội dung và cho tiến trình ghi vào bản riêng.

~~~mermaid
flowchart TD
    A["Process A và B cùng ánh xạ trang P"] --> B["PTE đánh dấu read-only/COW"]
    B --> C["Process A đọc P: truy cập bình thường"]
    B --> D["Process B ghi P: page fault"]
    D --> E["Kernel cấp frame Q và copy P sang Q"]
    E --> F["B ánh xạ Q với quyền ghi"]
    F --> G["A vẫn dùng P; B sửa Q"]
~~~

Đây là một page fault được **xử lý thành công**, mặc dù phần cứng ban đầu phát hiện thao tác ghi vào trang read-only. Kernel dựa vào metadata mapping để biết quyền ghi được trì hoãn bởi COW, không phải một vi phạm thực sự.

### 4.6. Stack growth và guard mechanism

Một số OS/runtime quản lý stack theo kiểu cấp phát tăng dần. Khi thread sử dụng thêm vùng stack vượt qua ranh giới hiện tại, truy cập có thể chạm **guard page** hoặc vùng chưa commit. Nếu địa chỉ nằm trong giới hạn mở rộng hợp lệ, kernel có thể cấp thêm trang và tiếp tục.

Nhưng guard page cũng có thể được dùng để phát hiện **stack overflow**. Nếu truy cập vượt quá giới hạn cho phép, hệ thống không mở rộng thêm mà báo lỗi. Vì vậy không thể kết luận mọi fault gần stack đều là lỗi hoặc mọi fault ở guard page đều được tự động phục hồi; cần xét chính sách stack của OS/runtime.

## 5. Kernel xử lý một valid page fault như thế nào?

Một đường xử lý khái quát:

1. **CPU phát hiện điều kiện fault:** ghi nhận địa chỉ gây lỗi, loại truy cập (đọc/ghi/lấy lệnh), mức đặc quyền và trạng thái kiến trúc cần thiết.
2. **Chuyển vào kernel:** CPU chuyển tới exception handler của hệ điều hành.
3. **Tìm vùng địa chỉ quản lý:** kernel kiểm tra địa chỉ thuộc vùng mapping nào của tiến trình, vùng đó có được phép truy cập theo loại thao tác hay không.
4. **Xác định lý do chưa thể truy cập:** demand paging, demand-zero, COW, swap-in, file-backed page, stack growth hoặc nguyên nhân khác.
5. **Chuẩn bị trang:** cấp frame, đọc dữ liệu từ backing store, tạo bản sao hoặc thực hiện thao tác cần thiết.
6. **Cập nhật mapping và quyền:** cập nhật page table/PTE, trạng thái quản lý trang và xử lý TLB coherence/invalidation theo yêu cầu.
7. **Trở về và retry:** khôi phục trạng thái để CPU thử lại lệnh gây fault.

Kernel có thể phải chờ I/O hoặc đồng bộ với thread khác trong quá trình này. Vì vậy valid page fault có thể có độ trễ rất khác nhau: cấp một trang zero-fill có thể rẻ hơn nhiều so với đọc trang từ thiết bị lưu trữ.

### 5.1. Khi nhiều thread cùng fault một trang

Hai thread có thể đồng thời truy cập cùng một trang chưa resident. Kernel cần đồng bộ để tránh nạp hoặc cấp trang trùng lặp, cập nhật PTE không nhất quán hoặc làm hỏng trạng thái backing store. Một thread có thể thực hiện I/O; thread còn lại chờ kết quả rồi tiếp tục khi trang đã sẵn sàng.

### 5.2. Retry không có nghĩa mọi fault đều được thử lại

CPU thường tiếp tục thực hiện lại lệnh gây fault **khi handler khôi phục được điều kiện truy cập**. Nếu địa chỉ sai hoặc quyền không cho phép, kernel không thể chỉ cập nhật PTE để lệnh chạy tiếp. Nó chuyển lỗi tới cơ chế xử lý của process hoặc kết thúc tiến trình theo chính sách.

## 6. Truy cập không hợp lệ và protection fault

### 6.1. Địa chỉ không thuộc vùng mapping hợp lệ

Một truy cập có thể fault vì địa chỉ không nằm trong bất kỳ vùng địa chỉ ảo nào mà tiến trình được phép dùng. Ví dụ:

- Dereference một con trỏ null nếu vùng địa chỉ tương ứng không được ánh xạ.
- Truy cập địa chỉ tùy ý không thuộc vùng đã cấp phát hoặc mapping.
- Sử dụng con trỏ đã bị hỏng, tính toán địa chỉ sai hoặc vượt quá vùng mapping.
- Truy cập một vùng đã được unmap.

Kernel kiểm tra metadata quản lý vùng nhớ. Nếu không có vùng hợp lệ để đáp ứng truy cập, nó không thể cấp trang chỉ dựa trên việc CPU yêu cầu địa chỉ đó.

### 6.2. Có mapping nhưng sai quyền

Địa chỉ có thể đang ánh xạ tới trang vật lý nhưng thao tác không được phép:

| Mapping/quyền | Truy cập | Kết quả có thể xảy ra |
|---|---|---|
| Read-only | Ghi | Protection fault |
| Non-executable (NX/XN) | Lấy lệnh để thực thi | Execute fault |
| User-accessible | Kernel-only page từ user mode | Protection fault |
| Không có quyền đọc | Đọc | Protection fault |
| COW read-only nhưng mapping logic cho phép ghi | Ghi | Fault được kernel xử lý bằng copy-on-write |

Trường hợp COW cho thấy **cùng một dấu hiệu phần cứng có thể là cơ chế hợp lệ hoặc lỗi thực sự**, tùy metadata và chính sách mapping.

### 6.3. Guard page và truy cập vượt giới hạn

Guard page là vùng được cố ý đặt không truy cập để phát hiện việc chạm tới ranh giới. Nó thường được dùng quanh stack, vùng bảo vệ hoặc vùng cấp phát. Truy cập vào guard page có thể:

- Kích hoạt mở rộng stack nếu nằm trong vùng và quy tắc cho phép.
- Được runtime/OS dùng để phát hiện stack overflow.
- Báo lỗi nếu truy cập vượt giới hạn hoặc không có handler phục hồi phù hợp.

Không nên nhầm guard page với một trang dữ liệu thông thường chưa resident. Guard page có chủ đích bảo vệ ranh giới.

## 7. Invalid memory access không phải lúc nào cũng tạo page fault

Đây là một điểm rất quan trọng khi debug: **CPU/MMU kiểm soát quyền ở mức trang, không hiểu mọi ranh giới object của chương trình**.

Giả sử một mảng có 16 byte nằm giữa một trang RAM đã ánh xạ và có quyền đọc/ghi. Chương trình truy cập byte thứ 17, nằm ngoài mảng nhưng vẫn trong cùng trang được phép. Phần cứng có thể cho truy cập đó đi qua mà **không phát sinh page fault**. Hậu quả vẫn có thể là đọc nhầm hoặc ghi đè dữ liệu lân cận.

~~~text
Một page đã được map và cho phép đọc/ghi:
+---------------------------------------------------+
| Mảng hợp lệ: 16 byte | vùng kế bên trong cùng page |
+---------------------------------------------------+
  offset 0..15          offset 16...
       ^                     ^
       |                     |
   trong object          ngoài object
   hợp lệ                sai logic, nhưng có thể
                         vẫn trong page được phép
~~~

Điều đó giải thích:

- **Out-of-bounds access** ở mức object có thể không tạo page fault.
- **Use-after-free** có thể vẫn truy cập được nếu trang chứa object chưa bị unmap hoặc bảo vệ.
- Hai đối tượng nằm chung một page có thể bị ghi đè lẫn nhau mà MMU không phát hiện.
- Công cụ như AddressSanitizer hoặc allocator có red zone/guard mechanism có thể phát hiện lỗi ở mức chi tiết hơn page table.

Ngược lại, một truy cập sai logic nhưng tình cờ trúng trang không ánh xạ hoặc không có quyền có thể tạo page fault. Vì thế page fault không phải công cụ phát hiện mọi lỗi an toàn bộ nhớ.

## 8. Từ page fault đến lỗi mà ứng dụng quan sát được

### 8.1. Kernel có thể phục hồi hoặc báo lỗi

Sau khi nhận page fault, kernel phân loại nguyên nhân:

~~~mermaid
flowchart TD
    A["CPU phát sinh page fault"] --> B["Kernel kiểm tra địa chỉ, mapping và quyền"]
    B --> C{"Có thể xử lý hợp lệ?"}
    C -->|"Có"| D["Nạp/cấp/copy trang, cập nhật PTE"]
    D --> E["Retry lệnh; chương trình tiếp tục"]
    C -->|"Không"| F["Chuyển lỗi cho process hoặc kết thúc"]
    F --> G["Signal / exception / error status tùy OS"]
~~~

Một invalid access thường dẫn tới **memory protection exception** ở tầng OS. Ứng dụng có thể nhận signal, exception, mã lỗi hoặc bị kết thúc; tên và cách xử lý tùy nền tảng.

### 8.2. Ví dụ trên Unix-like: SIGSEGV và SIGBUS

Trên nhiều hệ Unix-like:

- **SIGSEGV** thường được dùng khi process thực hiện truy cập bộ nhớ không hợp lệ hoặc vi phạm quyền.
- **SIGBUS** có thể xuất hiện trong một số trường hợp truy cập mapping không thể đáp ứng, alignment hoặc lỗi liên quan tới đối tượng được ánh xạ, tùy hệ thống.

Tên signal không phải phân loại phần cứng portable cho mọi OS. Một page fault được xử lý thành công thường **không gửi SIGSEGV**; nó chỉ được kernel xử lý rồi trả về.

### 8.3. Ví dụ trên Windows

Trên Windows, vi phạm truy cập bộ nhớ thường được biểu diễn qua **access violation exception** hoặc exception liên quan tới guard page. Cơ chế structured exception handling và cách runtime chuyển lỗi tới ứng dụng phụ thuộc loại exception và môi trường.

Không nên đồng nhất tên lỗi giữa các OS. Điều chung là **phần cứng phát hiện truy cập không thể hoàn tất, kernel/runtime quyết định có phục hồi được hay phải báo lỗi**.

## 9. Minor fault và major fault

Một số hệ điều hành, đặc biệt trong công cụ quan sát trên Linux, phân biệt page fault theo việc có cần I/O lưu trữ hay không:

| Loại thường gọi | Ý nghĩa khái quát | Chi phí thường gặp |
|---|---|---|
| **Minor page fault** | Kernel xử lý được mà không cần đọc trang từ thiết bị lưu trữ, ví dụ mapping đã có trong page cache, cấp trang zero-fill hoặc một số thao tác COW | Thường thấp hơn, nhưng vẫn có chi phí kernel và quản lý mapping |
| **Major page fault** | Cần chờ I/O để đọc dữ liệu trang từ backing store theo cách phân loại của OS/công cụ | Có thể cao hơn nhiều do độ trễ lưu trữ |

Tên gọi và cách thống kê phụ thuộc OS. Trong Linux, `minor` và `major` là cách phân loại quen thuộc trong thống kê process; không nên giả định mọi hệ điều hành dùng cùng định nghĩa hoặc bộ đếm.

**Minor/major không phải valid/invalid.** Đây là hai trục khác nhau:

- Valid/invalid nói về việc truy cập có thể được chấp nhận theo mapping và quyền không.
- Minor/major nói về chi phí/đường xử lý trang theo việc có cần I/O lưu trữ hay không trong mô hình thống kê tương ứng.

Một fault hợp lệ có thể là minor hoặc major. Một invalid access thường không được phân loại như một lần nạp trang thành công.

## 10. Các ví dụ page fault thường gặp

### 10.1. Lần đầu chạm vào vùng nhớ vừa cấp phát

Một ứng dụng yêu cầu vùng anonymous memory lớn. API có thể xác nhận vùng địa chỉ ảo và thiết lập mapping logic, nhưng chưa cấp frame vật lý riêng cho mọi trang. Khi chương trình ghi vào từng trang, các page fault được xử lý bằng cách cấp trang và khởi tạo nội dung theo quy tắc.

Điều này giúp hệ thống không phải cấp và xóa nội dung vật lý cho toàn bộ vùng nhớ nếu ứng dụng chỉ dùng một phần.

### 10.2. Đọc file qua memory mapping

Một chương trình ánh xạ file dữ liệu vào không gian địa chỉ. Lệnh đọc một offset có thể fault nếu trang tương ứng chưa resident. Kernel lấy nội dung từ page cache hoặc đọc từ file, rồi cập nhật mapping. Những lần đọc tiếp theo có thể được phục vụ nhanh hơn khi trang còn trong RAM.

Nếu file bị thu ngắn trong lúc mapping hoặc backing object gặp lỗi, việc truy cập có thể không còn phục hồi theo đường bình thường; kết quả cụ thể tùy OS.

### 10.3. Ghi vào trang copy-on-write

Sau một thao tác tạo process có cơ chế COW, hai process có thể chia sẻ các trang chưa bị ghi. Khi một process ghi vào một trang, fault giúp kernel tách bản sao để thay đổi của process đó không ảnh hưởng process còn lại.

### 10.4. Truy cập con trỏ đã unmap

Ứng dụng giữ một địa chỉ sau khi vùng mapping đã bị giải phóng. Lần truy cập tiếp theo có thể gặp địa chỉ không còn mapping hợp lệ và dẫn tới protection/access violation. Đây thường là lỗi vòng đời tài nguyên trong chương trình, không phải demand paging.

### 10.5. Ghi vào vùng chỉ đọc

Một vùng dữ liệu hằng hoặc mapping read-only đang ở RAM. Khi chương trình cố ghi, CPU phát hiện quyền ghi không được cho phép. Kernel không thể đổi quyền chỉ để đáp ứng lệnh sai, nên báo lỗi cho tiến trình, trừ khi metadata cho thấy đó là cơ chế đặc biệt như COW.

## 11. Hiệu năng: page fault hợp lệ vẫn có thể rất đắt

Page fault được xử lý thành công không có nghĩa chi phí bằng 0. Tùy loại:

- **Demand-zero:** có thể cần cấp frame, xóa/khởi tạo trang và cập nhật page table.
- **COW:** cần cấp frame mới, sao chép nội dung và cập nhật mapping.
- **File-backed page:** có thể phải chờ page cache hoặc I/O thiết bị lưu trữ.
- **Swap-in:** có thể phải đọc dữ liệu từ swap.
- **Stack growth:** cần cấp thêm trang và điều chỉnh mapping.

### 11.1. Working set và locality

**Working set** là tập trang mà chương trình thường xuyên sử dụng trong một giai đoạn. Nếu RAM đủ để giữ working set, phần lớn truy cập có thể được phục vụ mà không phải nạp trang từ storage. Nếu working set lớn hơn tài nguyên RAM khả dụng, hệ thống có thể liên tục thu hồi và nạp lại trang.

Hiện tượng **thrashing** xảy ra khi hệ thống dành quá nhiều thời gian di chuyển trang giữa RAM và backing store thay vì thực hiện công việc hữu ích. Nó có thể làm latency tăng mạnh và throughput giảm.

### 11.2. Một số dấu hiệu áp lực bộ nhớ

- Major fault hoặc I/O liên quan đến paging tăng.
- Thời gian chờ storage tăng trong khi CPU utilization không tương xứng với tải.
- Tiến trình bị thu hồi trang hoặc working set biến động mạnh.
- Request có latency đột biến khi chạm vùng dữ liệu lớn lần đầu.
- Nhiều process cùng tranh chấp RAM và hệ thống bắt đầu reclaim/swap.

Không nên kết luận chỉ từ tổng số page fault. Một ứng dụng có thể có nhiều minor faults lúc khởi động nhưng vẫn hoạt động tốt; một số ít major faults có thể gây độ trễ lớn nếu nằm trên đường xử lý request nhạy cảm.

## 12. Chẩn đoán page fault và lỗi truy cập bộ nhớ

### 12.1. Các câu hỏi đầu tiên

Khi thấy page fault hoặc crash, hãy xác định:

1. **Địa chỉ nào gây fault?** Nó nằm trong vùng code, heap, stack, file mapping hay vùng khác?
2. **Loại truy cập là gì?** Đọc dữ liệu, ghi dữ liệu hay lấy lệnh để thực thi?
3. **Mapping có hợp lệ không?** Vùng địa chỉ có tồn tại và cho phép thao tác đó không?
4. **Trang chỉ chưa resident hay thực sự sai quyền?**
5. **Fault được xử lý rồi retry hay chuyển thành lỗi ứng dụng?**
6. **Có I/O lưu trữ, COW, demand-zero hoặc stack growth không?**

### 12.2. Quan sát trên Linux

Trên Linux, một số công cụ và nguồn thông tin có thể hỗ trợ:

~~~bash
cat /proc/<PID>/maps
cat /proc/<PID>/status
vmstat 1
pidstat -r -p <PID> 1
perf stat -e page-faults,minor-faults,major-faults -- <command>
~~~

- `/proc/<PID>/maps` cho biết các vùng địa chỉ được map cùng quyền cơ bản.
- `/proc/<PID>/status` có các bộ đếm fault trong những trường tương ứng.
- `vmstat` hỗ trợ quan sát hoạt động bộ nhớ và paging toàn hệ thống.
- `pidstat -r` hiển thị một số chỉ số bộ nhớ/fault theo process.
- `perf stat` có thể thu thập page fault events nếu kernel và quyền truy cập cho phép.

Các lệnh trên là **ví dụ Linux**; tên trường, event và quyền quan sát tùy kernel/cấu hình. Khi chẩn đoán crash, cần thêm core dump, signal/exception context, stack trace, bản đồ memory mapping và symbol phù hợp.

### 12.3. Phân biệt lỗi logic với lỗi ở mức trang

Một out-of-bounds access có thể không fault nếu địa chỉ vẫn nằm trong trang được map và có quyền. Để phát hiện lỗi ở mức object, có thể cần:

- Sanitizer hoặc instrumentation ở build/test.
- Debug allocator có red zone hoặc guard page.
- Kiểm tra bounds và ownership trong thiết kế dữ liệu.
- Theo dõi vòng đời allocation/free/unmap.
- Kiểm thử trên nhiều cấu hình và mức tối ưu.

Page table chỉ cung cấp bảo vệ theo đơn vị trang; nó không thay thế các quy tắc an toàn bộ nhớ ở mức object.

## 13. Các biện pháp giảm rủi ro và cải thiện hiệu năng

### 13.1. Dùng mapping và quyền đúng mục đích

Không cấp quyền ghi hoặc thực thi rộng hơn nhu cầu. Phân biệt vùng code, read-only data, writable data và vùng guard. Cơ chế **W^X** (vùng nhớ không đồng thời writable và executable trong chính sách phù hợp) có thể giảm một số rủi ro ghi dữ liệu rồi thực thi như mã.

### 13.2. Quản lý vòng đời bộ nhớ

- Không sử dụng con trỏ sau khi free hoặc unmap.
- Xác định rõ owner và thời điểm giải phóng mapping.
- Đồng bộ nếu nhiều thread chia sẻ vùng nhớ có thể bị unmap hoặc thay đổi quyền.
- Kiểm tra kích thước và offset trước khi truy cập vùng mapping.
- Dùng API cấp phát/ánh xạ phù hợp và xử lý lỗi trả về.

### 13.3. Giảm page fault tốn kém trên đường xử lý nhạy cảm

- Nạp trước dữ liệu thiết yếu nếu latency lần đầu là vấn đề.
- Chọn kích thước working set và cache hợp lý.
- Tránh cấp phát/chạm vào vùng nhớ quá lớn mà không cần.
- Giữ locality, xử lý dữ liệu theo batch phù hợp.
- Đo major/minor faults và I/O trước khi thay đổi chính sách memory.
- Cân nhắc prefetch hoặc lock/pin memory chỉ khi có yêu cầu và hiểu chi phí hệ thống.

Không nên cố loại bỏ mọi page fault. Demand paging giúp sử dụng RAM hiệu quả; mục tiêu là tránh **fault bất ngờ hoặc I/O paging trên đường xử lý cần độ trễ thấp**.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Page fault luôn là bug.” | Nhiều fault là bình thường: demand paging, demand-zero, COW, swap-in hoặc file mapping. |
| “Trang chưa ở RAM nghĩa là địa chỉ không hợp lệ.” | Mapping có thể hợp lệ dù trang chưa resident. |
| “Trang đang ở RAM thì mọi truy cập đều hợp lệ.” | Quyền đọc/ghi/thực thi và mức đặc quyền vẫn được kiểm tra. |
| “TLB miss chính là page fault.” | TLB miss có thể được xử lý bằng page-table walk mà không phát sinh page fault. |
| “Mọi truy cập ngoài mảng đều tạo fault.” | MMU kiểm tra theo trang; truy cập ngoài object nhưng trong trang hợp lệ có thể không bị phát hiện. |
| “Use-after-free luôn gây crash ngay.” | Trang có thể vẫn mapped; lỗi có thể âm thầm làm sai dữ liệu hoặc chỉ xuất hiện về sau. |
| “COW fault là truy cập sai quyền.” | PTE có thể read-only để trì hoãn copy; kernel xử lý fault theo metadata COW. |
| “Major fault và invalid fault là một.” | Major/minor mô tả đường xử lý/I/O theo công cụ; valid/invalid nói về mapping và quyền. |
| “Page fault luôn phải đọc đĩa.” | Demand-zero, COW và nhiều minor faults không cần đọc storage. |
| “SIGSEGV là tên của page fault phần cứng.” | SIGSEGV là cơ chế báo lỗi ở tầng OS cho process trong một số hệ Unix-like; page fault là exception ở tầng phần cứng. |
| “Kernel sẽ tự cấp trang cho bất kỳ địa chỉ nào.” | Kernel chỉ phục hồi nếu địa chỉ và thao tác phù hợp với vùng mapping/quy tắc cho phép. |

## 15. Tổng hợp: phân loại một lần truy cập gây fault

~~~mermaid
flowchart TD
    A["CPU truy cập virtual address"] --> B["MMU/TLB kiểm tra dịch địa chỉ và quyền"]
    B --> C{"Có thể hoàn tất ngay?"}
    C -->|"Có"| D["Truy cập tiếp tục"]
    C -->|"Không"| E["Page fault / exception"]
    E --> F["Kernel tìm mapping và kiểm tra loại truy cập"]
    F --> G{"Địa chỉ + quyền hợp lệ?"}
    G -->|"Không"| H["Báo lỗi truy cập / kết thúc theo OS"]
    G -->|"Có"| I{"Vì sao chưa truy cập được?"}
    I --> J["Demand paging / file / swap"]
    I --> K["Demand-zero / stack growth"]
    I --> L["Copy-on-write"]
    J --> M["Chuẩn bị frame và cập nhật mapping"]
    K --> M
    L --> M
    M --> N["Retry lệnh"]
    N --> D
~~~

Khi phân tích page fault, hãy tách **tính hợp lệ của vùng địa chỉ và quyền thao tác** khỏi **trạng thái resident của trang**. Nếu vùng hợp lệ, kernel có thể nạp, cấp hoặc copy trang rồi cho CPU retry. Nếu địa chỉ không có mapping hoặc thao tác vi phạm quyền, lỗi sẽ được chuyển tới chương trình theo cơ chế OS.

Điểm quan trọng cuối cùng là page fault chỉ phát hiện những vấn đề mà cơ chế trang và quyền có thể quan sát. Nó không hiểu toàn bộ ranh giới mảng, object hay vòng đời con trỏ của chương trình. Hiểu được ranh giới đó giúp phân biệt page fault bình thường với lỗi bộ nhớ thực sự, chẩn đoán đúng nguyên nhân và đánh giá hiệu năng của runtime phần mềm nói chung, độc lập với ngôn ngữ lập trình.
