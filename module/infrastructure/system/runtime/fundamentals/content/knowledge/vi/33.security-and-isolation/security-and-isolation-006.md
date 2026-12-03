# Bảo vệ vùng nhớ bằng quyền truy cập và tách vùng ghi với vùng thực thi

Một chương trình khi chạy thường sử dụng nhiều vùng nhớ cho những mục đích khác nhau: mã lệnh, dữ liệu chỉ đọc, dữ liệu có thể thay đổi, stack, heap, thư viện được nạp và vùng chia sẻ với thành phần khác. Nếu mọi vùng đều có thể đọc, ghi và thực thi tùy ý, một lỗi ghi tràn hoặc một con trỏ sai có thể biến dữ liệu thành mã lệnh, sửa mã đang chạy hoặc truy cập vùng nhớ không thuộc thành phần đó.

Hệ điều hành và phần cứng bộ nhớ cung cấp cơ chế đặt **quyền truy cập vùng nhớ** (*memory protection*). Runtime và loader sử dụng các cơ chế này để giới hạn thao tác được phép trên từng mapping hoặc trang nhớ. Những quyền thường gặp là đọc, ghi và thực thi. Một nguyên tắc quan trọng là **W^X (Write XOR Execute)**: một vùng nhớ không nên đồng thời có quyền ghi và quyền thực thi. Mã được thực thi nên nằm trong vùng không thể ghi; vùng dữ liệu có thể ghi không nên được CPU xem là mã có thể thực thi.

Memory protection giúp giới hạn hậu quả của lỗi và tấn công, nhưng không tự chứng minh chương trình đúng. Quyền thường được áp dụng theo trang nhớ, trong khi nhiều object nhỏ cùng nằm trên một trang. Ranh giới process cũng không đồng nghĩa mọi module trong cùng process được cô lập hoàn toàn. Runtime cần kết hợp quyền trang, phân tách address space, kiểm soát vòng đời mapping, xác minh mã và các cơ chế cô lập khác.

Bài học thuộc chương **Bảo mật và cô lập** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là cách bảo vệ vùng nhớ bằng quyền truy cập và tách vùng ghi khỏi vùng thực thi, bao gồm cả trường hợp runtime tạo mã động như JIT.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích memory protection và vai trò của virtual address space.
2. Phân biệt quyền đọc, ghi và thực thi ở mức trang nhớ.
3. Mô tả vai trò của MMU, page table và protection fault.
4. Giải thích ranh giới cô lập giữa process và giới hạn của cô lập trong cùng process.
5. Trình bày nguyên tắc W^X và cơ chế NX/DEP.
6. Phân biệt mapping mã, dữ liệu chỉ đọc, dữ liệu ghi được, stack và heap.
7. Mô tả cách loader chuyển trang mã từ writable sang executable/read-only.
8. Giải thích vòng đời tạo mã JIT và các yêu cầu đồng bộ/cache.
9. Nhận diện rủi ro của mapping kép trỏ tới cùng trang vật lý.
10. Hiểu cách shared memory, guard page và read-only mapping hỗ trợ bảo vệ.
11. Phân biệt protection fault với lỗi logic hoặc lỗi quyền ở tầng ứng dụng.
12. Thiết kế kiểm thử để xác minh quyền trang và W^X trong runtime.

## 1. Memory protection là gì?

**Memory protection** là cơ chế giới hạn những thao tác mà một thành phần được phép thực hiện trên vùng nhớ. Runtime có thể yêu cầu hệ điều hành tạo mapping với quyền cụ thể; phần cứng và kernel kiểm tra quyền khi CPU truy cập địa chỉ.

Một vùng nhớ có thể được phép:
- Đọc dữ liệu.
- Ghi hoặc thay đổi dữ liệu.
- Thực thi instruction từ vùng đó.
- Truy cập ở user mode hoặc chỉ ở supervisor/kernel mode.
- Chia sẻ với process khác theo một chế độ được kiểm soát.

Không phải hệ thống nào cũng cung cấp mọi tổ hợp quyền độc lập. Chi tiết phụ thuộc CPU, MMU, hệ điều hành và ABI.

### 1.1. Vì sao cần bảo vệ vùng nhớ?

Memory protection giúp:
- Ngăn process đọc hoặc ghi vùng nhớ riêng của process khác.
- Ngăn chương trình vô tình ghi lên code hoặc dữ liệu chỉ đọc.
- Hạn chế việc thực thi dữ liệu đầu vào như thể đó là mã lệnh.
- Phát hiện truy cập ngoài vùng đã cấp phát ở một số ranh giới.
- Tách dữ liệu và mã theo mục đích.
- Giảm hậu quả khi có lỗi con trỏ hoặc memory corruption.
- Tạo nền tảng cho sandbox và privilege separation.

### 1.2. Quyền truy cập là một lớp phòng vệ

Quyền trang có thể chặn một thao tác không được phép, nhưng không ngăn mọi lỗi:
- Một buffer overflow có thể ghi sang object khác nằm cùng trang.
- Một lỗi logic có thể sửa dữ liệu hợp lệ nhưng sai nghiệp vụ.
- Mã độc đã chạy với quyền hợp lệ có thể lạm dụng các API được cấp.
- Một process có thể bị chiếm quyền điều khiển dù address space vẫn được bảo vệ khỏi process khác.

Vì vậy, memory protection cần kết hợp với bounds checking, type safety, sandboxing, privilege separation và kiểm soát input.

### 1.3. Phân biệt ba loại ranh giới

| Ranh giới | Cơ chế chính | Điều được bảo vệ |
| --- | --- | --- |
| Trang nhớ | R/W/X và privilege bit trong mapping/page table. | Những thao tác CPU được phép trên trang. |
| Process/address space | Address space riêng và kiểm soát truy cập kernel. | Bộ nhớ của process khác. |
| Thành phần trong cùng process | API, handle, type/ownership checks, sandbox hoặc process riêng. | Quyền và tài nguyên logic giữa module/plugin. |

Trang nhớ không phải ranh giới object. Process isolation cũng không tự tạo sandbox cho mọi thư viện được nạp vào process.

## 2. Virtual address space và memory mapping

Một process thường nhìn thấy một **virtual address space** riêng. Địa chỉ mà instruction sử dụng là địa chỉ ảo; MMU và page table ánh xạ nó tới trang vật lý hoặc trạng thái backing phù hợp.

### 2.1. Địa chỉ ảo và địa chỉ vật lý

Virtual memory cho phép:
- Mỗi process có không gian địa chỉ logic riêng.
- Cùng một địa chỉ ảo ở hai process có thể trỏ tới các trang vật lý khác nhau.
- Một trang vật lý có thể được map vào nhiều process nếu được chia sẻ.
- Trang chưa có backing vật lý có thể được cấp khi truy cập theo cơ chế demand paging.
- Quyền truy cập được thiết lập theo mapping.

Do đó, pointer của process này không phải địa chỉ có thể tùy tiện dùng trong process khác. Hai process có thể có layout hoàn toàn khác nhau.

### 2.2. Memory mapping

Một mapping mô tả một dải địa chỉ ảo cùng nguồn backing và quyền truy cập. Nguồn backing có thể là:
- Anonymous memory do runtime hoặc hệ điều hành cấp.
- File hoặc shared library.
- Shared memory object.
- Vùng thiết bị được map.
- Vùng được tạo bởi allocator hoặc runtime subsystem.

Một mapping có thể được tách, mở rộng, thu hẹp hoặc đổi quyền theo API và giới hạn của hệ điều hành.

### 2.3. Page granularity

Quyền memory protection thường áp dụng theo **page** (trang nhớ), không theo từng field hoặc từng object nhỏ. Page size phụ thuộc kiến trúc và cấu hình hệ thống.

Ví dụ, nhiều object heap có thể cùng nằm trên một page writable. Đặt page read-only sẽ ảnh hưởng tất cả object trên trang đó. Runtime cần bố trí dữ liệu hoặc dùng cơ chế kiểm tra ở cấp object nếu cần ranh giới nhỏ hơn.

### 2.4. Page table

Page table lưu ánh xạ từ virtual page tới physical page hoặc backing state, cùng các thuộc tính như:
- Present/valid.
- Read/write permission.
- User/supervisor permission.
- Execute permission hoặc execute-disable.
- Cache và memory attributes.
- Accessed/dirty state trên một số kiến trúc.

Cấu trúc cụ thể phụ thuộc kiến trúc CPU và hệ điều hành. Runtime thông thường không tự quản lý page table trực tiếp; nó yêu cầu kernel qua các API mapping/protection.

### 2.5. MMU

**Memory Management Unit (MMU)** là phần cứng thực hiện dịch địa chỉ và kiểm tra một số quyền truy cập. Khi CPU thực hiện load, store hoặc instruction fetch, MMU dùng page table và trạng thái liên quan để xác định thao tác có hợp lệ không.

Nếu truy cập vi phạm quyền hoặc không có mapping hợp lệ, CPU phát sinh exception/trap để kernel xử lý. Hệ điều hành có thể cấp trang, báo lỗi cho process hoặc kết thúc process tùy nguyên nhân và policy.

```mermaid
flowchart TD
    A["CPU phát sinh load / store / instruction fetch"] --> B["Virtual address"]
    B --> C["MMU tra TLB / page table"]
    C --> D{"Mapping và quyền hợp lệ?"}
    D -->|Có| E["Thực hiện truy cập"]
    D -->|Không| F["Protection/page fault"]
    F --> G["Kernel xử lý"]
    G --> H["Cấp trang, đổi trạng thái hoặc báo lỗi"]
```

## 3. Quyền đọc, ghi và thực thi

Ba quyền cơ bản thường được biểu diễn là Read, Write và Execute. Chúng mô tả các loại truy cập mà một mapping cho phép.

### 3.1. Read (R)

Read cho phép đọc byte/dữ liệu trong vùng nhớ. Ví dụ:
- Hằng số.
- Bảng tra cứu.
- Code page nếu kiến trúc/API cho phép đọc code.
- Dữ liệu đầu vào được map read-only.

Một vùng read-only giúp phát hiện lỗi ghi ngoài ý muốn. Tuy nhiên, read-only ở page level không ngăn process thay đổi bản sao dữ liệu khác hoặc gọi API hợp lệ để cập nhật trạng thái ở nơi khác.

### 3.2. Write (W)

Write cho phép thay đổi nội dung vùng nhớ. Ví dụ:
- Heap object đang được cập nhật.
- Stack frame.
- Buffer I/O.
- Trạng thái runtime.
- Vùng nhớ tạm để tạo code trước khi chuyển sang trạng thái thực thi.

Writable không có nghĩa mọi code trong process đều nên ghi được. Runtime nên giới hạn vùng writable theo nhu cầu và không để dữ liệu không tin cậy ghi vào vùng chứa code đang thực thi.

### 3.3. Execute (X)

Execute cho phép CPU lấy instruction từ vùng nhớ đó. Một trang code thường cần execute permission. Dữ liệu thông thường không cần quyền này.

Nếu một vùng chứa input hoặc buffer dữ liệu có thể thực thi, attacker có thể tìm cách ghi payload vào đó rồi chuyển điều khiển tới payload nếu có thêm lỗ hổng điều khiển luồng. NX/DEP và W^X làm khó hoặc ngăn đường tấn công này.

### 3.4. Tổ hợp quyền

Các tổ hợp khái niệm thường gặp:

| Quyền | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| R | Đọc được | Hằng số, bảng dữ liệu. |
| RW | Đọc và ghi | Heap, stack, mutable state. |
| RX | Đọc và thực thi | Code page đã được nạp hoặc JIT code đã hoàn tất. |
| RWE | Đọc, ghi và thực thi | Mapping có thể vừa sửa vừa chạy; cần tránh theo W^X. |
| Không có quyền | Không cho phép truy cập thông thường | Guard page hoặc vùng đã thu hồi. |

Đây là mô hình khái niệm. Một số kiến trúc/API có cách biểu diễn khác, chẳng hạn quyền đọc có thể được ngầm bao hàm bởi quyền khác hoặc execute-only có thể không được hỗ trợ.

### 3.5. Quyền user và supervisor

Ngoài R/W/X, page table có thể phân biệt truy cập từ user mode và supervisor/kernel mode. Một process ở user mode không được truy cập trang chỉ dành cho kernel. Kernel có thể có quyền cao hơn nhưng vẫn phải tuân thủ cơ chế bảo vệ của nền tảng.

Privilege level và page permission phối hợp để ngăn chương trình thông thường truy cập trực tiếp vùng nhớ kernel.

## 4. W^X: tách vùng ghi và vùng thực thi

**W^X (Write XOR Execute)** là nguyên tắc một vùng nhớ không đồng thời có quyền ghi và quyền thực thi. Mục tiêu là ngăn dữ liệu có thể bị sửa tùy ý trở thành instruction có thể chạy trực tiếp.

### 4.1. Vì sao cần W^X?

Nếu một trang vừa writable vừa executable:
1. Chương trình hoặc attacker có thể ghi byte tùy ý vào trang.
2. CPU có thể fetch và thực thi chính các byte đó.
3. Một lỗi ghi có thể biến thành khả năng chèn mã thực thi.
4. Buffer dữ liệu có thể trở thành nơi chứa payload.

W^X tách hai vai trò:
- Trang đang được ghi/sinh mã: writable nhưng không executable.
- Trang mã đã hoàn tất: executable nhưng không writable.

### 4.2. W^X không có nghĩa code không bao giờ thay đổi

Code có thể được cập nhật theo một vòng đời có kiểm soát:
1. Cấp hoặc map vùng nhớ writable, non-executable.
2. Ghi nội dung mã đã được tạo hoặc nạp.
3. Hoàn tất relocation/patch cần thiết.
4. Đồng bộ instruction cache nếu kiến trúc yêu cầu.
5. Chuyển quyền sang executable và bỏ write.
6. Chỉ sau khi code hoàn chỉnh mới cho thread thực thi.

Điểm quan trọng là không để cùng một trang vừa writable vừa executable trong lúc hoạt động bình thường.

### 4.3. NX và DEP

**NX (No-eXecute)** là thuộc tính phần cứng/page table ngăn instruction fetch từ một trang. **DEP (Data Execution Prevention)** là tên gọi thường dùng cho chính sách hệ điều hành tận dụng NX hoặc cơ chế tương đương để ngăn thực thi dữ liệu.

NX/DEP giúp stack, heap và các vùng dữ liệu không thể thực thi instruction theo mapping thông thường. Nó là nền tảng hỗ trợ W^X, nhưng không thay thế các biện pháp bảo vệ khác.

### 4.4. W^X và NX/DEP khác nhau thế nào?

- NX/DEP nói về việc ngăn thực thi từ trang không được đánh dấu executable.
- W^X nói về chính sách tránh một vùng vừa writable vừa executable.
- Có thể bật NX cho heap nhưng vẫn có mapping RWX ở nơi khác; khi đó chính sách W^X chưa được bảo đảm.
- W^X thường cần kiểm soát cả quá trình cấp phát, đổi quyền và mapping alias.

### 4.5. W^X theo page và alias

Một hệ thống có thể tạo hai virtual mapping khác nhau cùng trỏ tới một trang vật lý:
- Mapping A có quyền RW.
- Mapping B có quyền RX.

Nhìn riêng từng virtual mapping, không mapping nào đồng thời RWX. Nhưng cùng nội dung vật lý vẫn có thể bị ghi qua A trong lúc được thực thi qua B. Đây là lý do kiểm tra W^X chỉ theo từng virtual mapping có thể chưa đủ.

Chính sách nghiêm ngặt cần xét các alias cùng backing page, hoặc yêu cầu không ghi khi code đang có thể được thực thi, hoặc không cho phép dual mapping trong threat model tương ứng.

```mermaid
flowchart LR
    A["Writable data mapping (RW)"] --> P["Same physical page"]
    P --> B["Executable mapping (RX)"]
    C["Write through A"] --> P
    P --> D["CPU may fetch code through B"]
    E["Alias coordination / strict policy"] -.-> A
```

## 5. Bố trí quyền cho các vùng nhớ thường gặp

Runtime và loader thường phân tách các loại vùng nhớ theo mục đích. Cách bố trí thực tế thay đổi theo hệ điều hành, kiến trúc, compiler và runtime.

### 5.1. Code/text segment

Vùng code chứa instruction đã được nạp. Sau khi hoàn tất relocation hoặc patch cần thiết, vùng này thường được đặt read-execute (RX), không writable.

Code page có thể được chia sẻ giữa nhiều process nếu cùng dùng một thư viện hoặc executable image, trong khi dữ liệu riêng của từng process nằm ở mapping khác.

### 5.2. Read-only data

Vùng dữ liệu chỉ đọc có thể chứa:
- Hằng số.
- String literal.
- Bảng tra cứu bất biến.
- Metadata đã được chuẩn hóa và không cần thay đổi.
- Bảng relocation đã hoàn tất trong một số layout.

Đặt read-only giúp phát hiện ghi nhầm và giảm khả năng sửa cấu trúc điều khiển.

### 5.3. Writable data

Vùng dữ liệu có thể ghi chứa trạng thái thay đổi:
- Global mutable data.
- Static storage.
- Runtime state.
- Bảng dữ liệu cần cập nhật.
- Buffer và allocator metadata.

Không nên đánh dấu toàn bộ vùng dữ liệu writable-executable chỉ vì runtime có một số code generation feature.

### 5.4. Heap

Heap thường chứa object và buffer được cấp phát động. Heap pages thường writable và non-executable. Runtime có thể chia heap thành nhiều vùng theo generation, size class, allocator hoặc loại object.

Quyền page không thay thế kiểm tra bounds ở cấp object. Một buffer overflow từ object này sang object khác cùng page có thể không gây protection fault.

### 5.5. Stack

Stack chứa frame, local state, return information và dữ liệu phục vụ lời gọi. Stack thường writable và non-executable.

Một số hệ thống đặt guard page cạnh stack để phát hiện stack growth vượt giới hạn. Guard page thường không có quyền truy cập; chạm vào nó tạo fault để hệ điều hành/runtime xử lý.

### 5.6. Shared library

Loader có thể map code segment của shared library RX và data segment theo quyền cần thiết. Global data có thể writable; read-only constants có thể R; relocation-sensitive data có thể được bảo vệ sau khi relocation hoàn tất.

### 5.7. Vùng nhớ đặc biệt

Một số runtime dùng:
- JIT code cache.
- Trampoline hoặc stub region.
- Signal/exception handling page.
- Guard page.
- Shared memory.
- Memory-mapped file.
- Device memory.
- Stack riêng cho thread hoặc fiber.

Mỗi vùng cần quyền tối thiểu theo chức năng và vòng đời.

## 6. Loader và quá trình thiết lập quyền

Loader chịu trách nhiệm nạp executable hoặc shared library, tạo mapping và chuẩn bị code/data cho runtime.

### 6.1. Phân đoạn theo quyền

Artifact có thể có các segment/section khác nhau:
- Code/text.
- Read-only data.
- Writable data.
- Relocation metadata.
- Debug hoặc symbol metadata.

Loader dùng thông tin artifact và policy để map từng vùng với quyền thích hợp. Metadata không đáng tin cần được validate trước khi dùng để tạo mapping.

### 6.2. Relocation trước khi khóa quyền

Một số relocation cần ghi địa chỉ hoặc giá trị đã resolve vào vùng dữ liệu/mã. Loader có thể cần giai đoạn mapping writable trước khi chuyển sang quyền cuối cùng. Trình tự cụ thể phụ thuộc loader, ABI và hardening policy.

Sau khi hoàn tất các ghi cần thiết, vùng code nên chuyển sang RX và các vùng dữ liệu có thể chuyển sang R khi không còn cần ghi.

### 6.3. RELRO và bảo vệ dữ liệu liên kết

Một số nền tảng hỗ trợ chính sách như **RELRO (Relocation Read-Only)**: dữ liệu liên quan relocation được ghi trong giai đoạn load, sau đó chuyển thành read-only để giảm khả năng bị sửa bảng liên kết lúc chạy.

RELRO là một ví dụ về nguyên tắc giảm quyền sau khi khởi tạo. Nó bổ sung cho W^X bằng cách bảo vệ dữ liệu điều khiển liên kết.

### 6.4. Thứ tự nạp an toàn

Một quy trình khái quát:
1. Kiểm tra header, segment và kích thước.
2. Tạo mapping với quyền ban đầu tối thiểu cần thiết.
3. Nạp dữ liệu và thực hiện relocation.
4. Xác minh các entry/section quan trọng.
5. Chuyển code sang RX.
6. Chuyển dữ liệu bất biến sang R.
7. Giữ dữ liệu cần cập nhật ở RW.
8. Chỉ công bố module cho thread khác sau khi trạng thái đã hoàn chỉnh.

### 6.5. Không tin quyền do artifact tự yêu cầu một cách mù quáng

Artifact có thể khai báo segment cần quyền nào, nhưng loader cần áp dụng policy bảo mật. Một module không nên tự yêu cầu RWX chỉ vì định dạng của nó cho phép ghi flag đó. Runtime có thể từ chối mapping nguy hiểm hoặc yêu cầu cơ chế JIT được cấp quyền rõ ràng.

## 7. JIT và mã được tạo khi chạy

JIT compiler tạo instruction trong lúc process đang hoạt động. Vì vậy, runtime cần ghi code vào memory rồi cho CPU thực thi. Đây là tình huống phải xử lý W^X cẩn thận.

### 7.1. Vòng đời JIT code

Một vòng đời khái niệm:
1. Chọn function hoặc code region cần biên dịch.
2. Cấp code buffer writable và non-executable.
3. Sinh instruction và metadata.
4. Kiểm tra kích thước, relocation và target.
5. Đồng bộ instruction cache theo yêu cầu kiến trúc.
6. Chuyển trang sang read-execute.
7. Công bố entry point sau khi code hoàn chỉnh.
8. Theo dõi reference tới code để không giải phóng khi còn thread đang chạy.

```mermaid
flowchart TD
    A["JIT cần tạo code"] --> B["Allocate RW, non-X memory"]
    B --> C["Emit code and metadata"]
    C --> D["Validate and finalize"]
    D --> E["Instruction cache synchronization"]
    E --> F["Change permission to RX"]
    F --> G["Publish entry point"]
    G --> H["Execute"]
    H --> I["Retire after no active users"]
```

### 7.2. Không công bố code chưa hoàn chỉnh

Nếu thread khác gọi entry point trong khi JIT còn ghi instruction, CPU có thể thực thi byte chưa hoàn chỉnh. Runtime cần:
- Chỉ publish pointer sau khi code hoàn tất.
- Dùng synchronization/memory ordering khi chia sẻ entry point.
- Đảm bảo page permission đã đổi xong.
- Đảm bảo instruction cache coherent hoặc đã được flush theo kiến trúc.
- Giữ code memory sống tới khi mọi thread rời code region.

### 7.3. Chuyển quyền RW sang RX

Cách đơn giản là:
- Tạo mapping RW, NX.
- Ghi code.
- Chuyển mapping thành RX, bỏ W.
- Sau đó thực thi.

Khi cần sửa code, runtime có thể dừng hoặc đồng bộ các thread liên quan, chuyển về RW/NX, cập nhật, đồng bộ cache và chuyển lại RX. Thời gian vùng code không executable cần được quản lý để không làm thread khác fetch instruction trong giai đoạn đó.

### 7.4. Dual mapping

Một số JIT dùng hai virtual mapping của cùng backing memory:
- Một mapping writable để emitter ghi.
- Một mapping executable để thread chạy.

Cách này tránh đổi quyền mapping mỗi lần, nhưng tạo alias. Nếu emitter ghi qua RW mapping trong lúc CPU thực thi cùng trang qua RX mapping, nội dung code có thể thay đổi trong khi chạy. Strict W^X policy có thể không chấp nhận mô hình này, hoặc yêu cầu quản lý alias và execution quiescence nghiêm ngặt.

### 7.5. Instruction cache

Trên một số kiến trúc, ghi dữ liệu vào vùng nhớ rồi thực thi nó cần thao tác đồng bộ instruction cache. Data cache và instruction cache có thể không tự đồng bộ theo cách mà JIT giả định.

Runtime phải dùng API/hướng dẫn nền tảng phù hợp để đảm bảo CPU nhìn thấy instruction mới. Không nên tự giả định thao tác đổi page permission luôn đồng thời flush instruction cache.

### 7.6. JIT code retirement

Khi code variant bị invalidated hoặc function không còn dùng:
- Ngừng publish entry mới.
- Chuyển các call site sang code khác hoặc generic path.
- Chờ active frame/thread rời code cũ.
- Thu hồi metadata liên quan.
- Unmap code page hoặc đưa về pool theo policy.

Giải phóng code memory khi thread vẫn đang thực thi có thể gây crash hoặc thực thi nội dung đã được tái sử dụng.

## 8. Permission transition và đồng bộ

Thay đổi quyền memory mapping là một thao tác quản lý tài nguyên có thể ảnh hưởng nhiều thread.

### 8.1. Chuyển RW sang RX

Khi đổi quyền:
- Xác định đúng page range và alignment.
- Đảm bảo không có thread ghi đồng thời.
- Đảm bảo code đã hoàn chỉnh.
- Gọi API bảo vệ mapping của nền tảng.
- Xử lý lỗi nếu kernel từ chối.
- Đồng bộ instruction cache nếu cần.
- Publish code entry sau khi hoàn tất.

### 8.2. Chuyển RX sang RW

Sửa code đang được thực thi nguy hiểm hơn:
- Thread khác có thể đang ở trong code page.
- Instruction fetch có thể diễn ra đồng thời với ghi.
- Một thread có thể thấy instruction cũ, thread khác thấy instruction mới.
- Branch target hoặc relocation có thể tạm thời không nhất quán.

Cần cơ chế stop-the-world, safepoint, quiescence, versioned code hoặc chiến lược patch an toàn phù hợp runtime. Không nên đơn giản bật W rồi sửa code trong khi các thread khác tiếp tục chạy.

### 8.3. TLB và page permission update

CPU có thể cache translation và permission trong TLB. Khi kernel thay đổi mapping hoặc quyền, hệ thống cần đảm bảo các bản dịch cũ không tiếp tục được dùng trái với policy. Kernel chịu trách nhiệm thực hiện cơ chế invalidation cần thiết theo kiến trúc, bao gồm phối hợp giữa CPU nếu mapping được chia sẻ.

Runtime nên dùng API hệ điều hành được hỗ trợ, không tự thao tác page table hoặc giả định thay đổi permission có hiệu lực theo một trình tự không được bảo đảm.

### 8.4. Lỗi khi đổi quyền

Nếu thao tác chuyển quyền thất bại, runtime không nên công bố code entry như thể đã thành công. Cần:
- Giữ code ở trạng thái không thể thực thi.
- Cleanup hoặc quarantine buffer.
- Ghi nhận lỗi và nguyên nhân.
- Không tiếp tục với assumption rằng mapping đã có quyền mới.
- Có fallback an toàn hoặc từ chối tính năng JIT.

## 9. Process isolation và vùng nhớ chia sẻ

Mỗi process thường có address space riêng. Đây là một ranh giới quan trọng để giảm khả năng một lỗi ghi của process này trực tiếp làm hỏng dữ liệu process khác.

### 9.1. Address space riêng

Kernel quản lý page table hoặc context tương ứng cho từng process. Khi chuyển process, CPU sử dụng address space mapping thích hợp. Process không thể truy cập tùy ý địa chỉ ảo của process khác nếu không có cơ chế chia sẻ hoặc quyền đặc biệt.

### 9.2. Shared memory

Shared memory cho phép nhiều process map cùng một vùng backing vào address space riêng của chúng. Mỗi process có thể thấy vùng nhớ tại địa chỉ ảo khác nhau.

Quyền mapping có thể khác nhau giữa process:
- Producer có mapping RW.
- Consumer có mapping R.
- Một process khác không được map vùng đó.

Đây là cách giới hạn quyền theo vai trò, nhưng cần đồng bộ dữ liệu, lifetime và protocol. Process có quyền RW vẫn có thể ghi dữ liệu sai khiến consumer bị ảnh hưởng.

### 9.3. Copy-on-write

Copy-on-write (COW) cho phép nhiều mapping ban đầu chia sẻ cùng trang chỉ đọc. Khi một bên ghi, kernel tạo bản sao riêng cho process đó theo cơ chế nền tảng.

COW có thể hỗ trợ fork, snapshot hoặc tối ưu memory sharing. Nó không có nghĩa hai process có thể cùng ghi một bản dữ liệu và tự động hợp nhất thay đổi.

### 9.4. Process boundary mạnh hơn module boundary

Hai thư viện trong cùng process thường chia sẻ address space và có thể truy cập vùng nhớ process theo quyền mapping. Nếu plugin không đáng tin, chỉ dùng API wrapper không tạo ra memory isolation cứng.

Chạy plugin trong process riêng, sandbox hoặc môi trường cô lập khác có thể giảm phạm vi ảnh hưởng. Đổi lại, giao tiếp phải qua IPC và cần xử lý serialization, latency, authentication và lifecycle.

## 10. Guard page và vùng nhớ chỉ đọc

Runtime có thể dùng quyền trang để tạo ranh giới phát hiện lỗi hoặc bảo vệ dữ liệu bất biến.

### 10.1. Guard page

Guard page là trang được đặt không truy cập hoặc có cơ chế guard đặc biệt. Nó có thể được đặt:
- Cuối stack để phát hiện stack overflow.
- Giữa hai vùng cấp phát nhạy cảm.
- Cạnh vùng buffer trong allocator debug.
- Trước/sau vùng mapping để phát hiện truy cập ngoài giới hạn.

Guard page chỉ phát hiện truy cập vượt tới trang bảo vệ. Nếu overflow vẫn nằm trong cùng page hoặc ghi sang object lân cận trước guard page, lỗi có thể không bị phát hiện.

### 10.2. Read-only mapping

Dữ liệu bất biến có thể được chuyển sang read-only sau khi khởi tạo. Điều này:
- Ngăn ghi ngoài ý muốn.
- Hạn chế sửa metadata hoặc bảng tra cứu.
- Có thể cho phép chia sẻ page giữa process.
- Giúp lỗi ghi lộ ra tại vị trí vi phạm.

Nếu cần cập nhật, runtime có thể tạo generation mới hoặc dùng cơ chế copy-on-write thay vì mở lại quyền ghi trên dữ liệu đang được nhiều thread sử dụng.

### 10.3. Guard page không thay bounds checking

Bounds checking xác minh index hoặc length theo object semantics. Guard page bảo vệ ranh giới mapping/page. Hai cơ chế bổ sung nhau; không thể thay thế lẫn nhau.

## 11. Bảo vệ dữ liệu điều khiển và metadata

Code không phải vùng duy nhất cần bảo vệ. Các dữ liệu ảnh hưởng tới luồng điều khiển cũng cần hạn chế ghi.

Ví dụ:
- Function pointer table.
- Dispatch table.
- Vtable hoặc interface table.
- Relocation/GOT-like data.
- Callback registry.
- JIT entry table.
- Runtime type descriptor.
- Permission policy và capability table.

Nếu attacker có thể ghi vào dữ liệu điều khiển, họ có thể chuyển hướng thực thi dù code page đã RX.

### 11.1. Read-only sau khởi tạo

Một số bảng có thể được tạo trong giai đoạn load rồi chuyển sang read-only. Nếu cần cập nhật, runtime có thể tạo bảng mới rồi thay reference bằng một thao tác đồng bộ, sau đó thu hồi bảng cũ khi không còn reader.

### 11.2. RELRO và immutable metadata

RELRO là ví dụ cụ thể về việc chuyển dữ liệu liên quan relocation sang read-only sau khi loader hoàn tất ghi. Runtime có thể áp dụng nguyên tắc tương tự cho metadata hoặc dispatch table nếu semantics cho phép.

### 11.3. Mutable metadata cần kiểm soát

Không phải metadata nào cũng bất biến. Type registry, JIT cache hoặc plugin registry có thể thay đổi. Cần:
- Ownership rõ.
- Synchronization.
- Version/generation.
- Validation khi cập nhật.
- Invalidation cache.
- Lifetime đủ dài cho reader đang hoạt động.

## 12. Các cơ chế bảo vệ bổ sung

W^X và page permission là một phần của phòng vệ nhiều lớp.

### 12.1. ASLR

Address Space Layout Randomization (ASLR) làm thay đổi vị trí mapping của một số vùng giữa các lần chạy hoặc process. Nó làm khó việc đoán địa chỉ cố định của code/data trong một số kiểu tấn công.

ASLR không ngăn truy cập trái phép nếu attacker đã có primitive đọc/ghi đủ mạnh; nó chủ yếu làm giảm tính dự đoán của layout.

### 12.2. Control-flow protection

Các cơ chế như control-flow integrity hoặc hardware control-flow enforcement có thể giới hạn một số kiểu chuyển điều khiển tới target không hợp lệ. Chúng bổ sung cho W^X: code page không writable vẫn có thể bị gọi sai nếu dữ liệu điều khiển bị hỏng.

### 12.3. Stack canary và shadow stack

Stack canary có thể phát hiện một số dạng ghi tràn làm thay đổi vùng bảo vệ trên stack. Shadow stack hoặc cơ chế tương đương bảo vệ return address theo nền tảng.

Các biện pháp này không thay memory permission; chúng nhắm tới những lớp lỗi khác nhau.

### 12.4. Sandbox và privilege separation

Sandbox có thể giới hạn syscall, filesystem, network hoặc tài nguyên. Privilege separation chia ứng dụng thành process có quyền khác nhau, ví dụ process parse dữ liệu không tin cậy chạy với quyền thấp.

Memory protection giới hạn truy cập địa chỉ; sandbox và privilege separation giới hạn những hành động rộng hơn.

### 12.5. Defense in depth

Một thiết kế có thể kết hợp:
- Address space isolation.
- R/W/X page permission.
- W^X và NX/DEP.
- ASLR.
- Read-only metadata.
- Bounds/type checks.
- Control-flow protection.
- Process sandbox.
- Least privilege.
- Secure loader và code signing.

Không có một cơ chế đơn lẻ bảo vệ toàn bộ runtime.

## 13. API hệ điều hành và quyền mapping

Runtime thường yêu cầu kernel thay đổi mapping bằng các API memory management. Tên API khác nhau giữa nền tảng, nhưng khái niệm chung gồm:
- Reserve/allocate virtual address range.
- Map file hoặc shared memory.
- Commit/decommit page.
- Thay đổi protection.
- Unmap/release mapping.
- Flush hoặc synchronize instruction cache nếu cần.

### 13.1. Allocate và protect

Một runtime có thể cấp vùng memory RW, sau đó đổi sang RX khi code generation hoàn tất. API thường yêu cầu địa chỉ và kích thước phù hợp page granularity.

### 13.2. Protect không phải lúc nào cũng thành công

Việc đổi quyền có thể thất bại do:
- Mapping không hợp lệ.
- Range không đúng alignment.
- Policy hệ điều hành chặn executable memory.
- Resource limit.
- Code signing hoặc entitlement requirement.
- Sandbox không cấp quyền.
- Nền tảng yêu cầu API JIT chuyên biệt.

Runtime cần xử lý lỗi thay vì giả định mọi mapping có thể đổi thành executable.

### 13.3. Executable memory policy

Một số nền tảng giới hạn việc tạo executable memory hoặc yêu cầu entitlement, signing, hardened runtime mode hoặc API riêng. Chính sách này có thể khác theo thiết bị, OS version và phân phối ứng dụng.

JIT cần được thiết kế theo policy triển khai, không chỉ theo khả năng kỹ thuật của CPU.

### 13.4. Không tự sửa page table

Trong ứng dụng thông thường, runtime phải dùng API được hệ điều hành cung cấp. Tự sửa page table hoặc phụ thuộc vào chi tiết MMU không được hỗ trợ sẽ phá vỡ kernel isolation và không portable.

## 14. Rủi ro và giới hạn của W^X

W^X giảm khả năng thực thi dữ liệu bị sửa, nhưng không ngăn mọi cách chiếm quyền điều khiển.

### 14.1. Code reuse attack

Attacker có thể tận dụng instruction sequence đã có trong executable page mà không cần ghi code mới. Các kỹ thuật code reuse cho thấy NX/W^X cần kết hợp với control-flow protection, ASLR và memory safety.

### 14.2. Writable control data

Nếu function pointer, callback table hoặc return state bị sửa, process có thể chuyển điều khiển tới code hợp lệ nhưng sai mục đích. Bảo vệ code page không tự bảo vệ mọi dữ liệu điều khiển.

### 14.3. JIT spraying và input-driven code generation

Nếu JIT tạo instruction từ input không được kiểm soát, attacker có thể tác động nội dung code được sinh. W^X chỉ phân tách thời điểm ghi và thực thi; nó không chứng minh code được sinh là an toàn.

Runtime cần validate input, giới hạn code generation surface và kiểm soát quyền gọi entry point.

### 14.4. Mapping alias

Hai mapping có quyền khác nhau nhưng cùng backing page có thể làm suy yếu mục tiêu W^X nếu ghi và thực thi diễn ra đồng thời. Cần xét quyền trên backing memory và thời điểm thực thi, không chỉ nhìn từng virtual mapping độc lập.

### 14.5. Same-process plugin

Plugin native không tin cậy có thể dùng API hợp lệ để yêu cầu memory mapping hoặc ghi vào vùng process được phép. W^X không phải sandbox cho plugin. Dùng process isolation nếu cần ranh giới bảo mật mạnh.

### 14.6. Kernel và driver

Memory protection của user process không ngăn lỗi trong kernel hoặc driver có quyền cao. Lỗi ở tầng đó có thể vượt qua ranh giới process. Cần cập nhật hệ điều hành, giảm driver surface và dùng privilege separation.

## 15. Chẩn đoán protection fault

Khi process đọc, ghi hoặc thực thi vùng nhớ không có quyền, CPU có thể tạo page fault hoặc protection exception. Kernel quyết định cách xử lý.

### 15.1. Những nguyên nhân thường gặp

- Dereference null hoặc invalid pointer.
- Use-after-free.
- Buffer overflow tới guard page.
- Ghi vào read-only mapping.
- Thực thi từ non-executable page.
- Truy cập user address từ ngữ cảnh không phù hợp.
- Mapping đã bị unmap.
- JIT publish code trước khi đổi quyền hoàn tất.
- Thread sử dụng pointer sau khi module unload.

### 15.2. Page fault không luôn là lỗi

Page fault có thể là cơ chế bình thường:
- Demand paging khi trang chưa resident.
- Copy-on-write khi process ghi vào trang đang chia sẻ.
- Stack growth theo policy.
- Memory-mapped file page-in.

Chỉ một số fault là protection violation hoặc truy cập không thể phục hồi. Cần phân biệt fault được kernel xử lý trong suốt với fault được chuyển thành signal/exception hoặc process termination.

### 15.3. Thông tin cần thu thập

- Faulting address.
- Loại truy cập: read, write hay instruction fetch.
- Mapping và quyền tại thời điểm lỗi.
- Process/thread identity.
- Instruction pointer và stack trace.
- Module/build identity.
- JIT code generation ID nếu liên quan.
- Mapping lifecycle và permission transition log.
- Thông tin sanitizer hoặc crash dump.

Không nên ghi toàn bộ memory contents nếu có secret hoặc dữ liệu cá nhân. Thu thập địa chỉ, loại truy cập và metadata đủ để điều tra trước.

### 15.4. Phân biệt lỗi ứng dụng và policy

Một protection fault có thể cho thấy bug, nhưng cũng có thể là policy đang hoạt động đúng: ví dụ code cố ghi vào read-only page. Điều tra cần xác định thao tác nào đã yêu cầu quyền sai và vì sao mapping được thiết lập như vậy.

## 16. Thiết kế và kiểm thử memory protection

Kiểm thử cần xác minh cả mapping ban đầu, transition và hành vi khi có truy cập vi phạm.

### 16.1. Kiểm thử quyền trang

- Code page có thể execute nhưng không writable.
- Heap/stack không executable theo policy.
- Read-only data không thể bị ghi.
- Guard page gây fault khi truy cập.
- Mapping đã unmap không còn được sử dụng.
- Shared mapping có quyền đúng theo từng process.
- Permission transition thất bại được xử lý an toàn.

### 16.2. Kiểm thử W^X

- Không tạo mapping đồng thời writable và executable nếu policy cấm.
- JIT code chỉ publish sau khi hoàn tất ghi và chuyển quyền.
- Permission của code cache được kiểm tra sau compile.
- Dual mapping được phát hiện hoặc bị policy từ chối theo cấu hình.
- Không ghi vào code page đang có thread thực thi.
- Code retirement chờ active frame kết thúc.

### 16.3. Kiểm thử loader

- Segment flags được validate.
- Code được chuyển sang RX sau relocation.
- Read-only data được bảo vệ.
- RELRO hoặc cơ chế tương đương được áp dụng khi cấu hình hỗ trợ.
- Module yêu cầu RWX bị từ chối hoặc xử lý theo policy rõ ràng.
- Loader cleanup mapping khi load thất bại giữa chừng.

### 16.4. Kiểm thử process isolation

- Process A không đọc/ghi vùng riêng của process B.
- Shared memory chỉ được map cho process được cấp quyền.
- Mapping read-only ở consumer không thể bị consumer ghi.
- Process bị dừng không làm hỏng address space riêng của process khác.
- IPC boundary validate message thay vì tin shared state mù quáng.

### 16.5. Kiểm thử JIT và concurrency

- Nhiều thread gọi code mới chỉ sau khi publish.
- Instruction cache được đồng bộ theo yêu cầu kiến trúc.
- Permission change được phối hợp với thread đang chạy.
- Invalidation không giải phóng code còn active.
- JIT allocation/protection API bị từ chối được xử lý.
- Shutdown trong lúc compile không để lại executable mapping mồ côi.

### 16.6. Kiểm thử bằng công cụ

Có thể dùng:
- OS memory map inspection.
- Debugger và crash dump.
- Sanitizer hoặc memory checker.
- Runtime counters cho RW/RX/RWX mapping.
- JIT code cache diagnostics.
- System security policy audit.
- Integration test chạy trên từng OS/architecture được hỗ trợ.

Test trên một hệ điều hành không chứng minh mọi nền tảng có cùng semantics. Cần ghi rõ giới hạn và policy của từng target.

## 17. Ví dụ tổng hợp: runtime có JIT và plugin

Giả sử một process chạy runtime có JIT compiler và nạp plugin. Runtime cần bảo vệ code, data và ranh giới plugin.

### 17.1. Mapping khi khởi động

- Executable code và shared library text được map RX.
- Constant metadata được map R nếu không cần cập nhật.
- Heap và stack được map RW, NX.
- JIT code cache ban đầu chưa executable.
- Guard page được đặt cạnh stack hoặc vùng allocator cần bảo vệ.

### 17.2. Khi JIT tạo function

1. Runtime cấp code buffer RW/NX.
2. JIT sinh instruction và relocation.
3. Runtime kiểm tra kích thước, target và metadata.
4. Runtime đồng bộ instruction cache nếu cần.
5. Runtime chuyển buffer sang RX.
6. Runtime publish entry point sau barrier/synchronization.
7. Worker có thể gọi function mới.

### 17.3. Khi unload plugin

1. Ngừng nhận công việc mới từ plugin.
2. Unregister callback và subscription.
3. Chờ method/frame đang chạy hoàn tất.
4. Invalidate inline cache hoặc dispatch entry.
5. Thu hồi JIT code phụ thuộc plugin khi không còn active user.
6. Giải phóng metadata và resource.
7. Unmap module theo đúng lifetime.

### 17.4. Sơ đồ quyền theo mục đích

```mermaid
flowchart TB
    subgraph P["Process address space"]
        C["Code / shared library: RX"]
        D["Constants / immutable metadata: R"]
        H["Heap / stack / mutable data: RW, NX"]
        J["JIT generation buffer: RW, NX"]
        X["JIT finalized code: RX"]
        G["Guard page: no access"]
    end
    J -->|Finalize and change protection| X
```

Plugin vẫn nằm trong cùng process nên không được cô lập cứng chỉ nhờ các mapping này. Nếu plugin không đáng tin, cần process riêng hoặc sandbox với quyền giới hạn.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Memory protection chỉ là giới hạn dung lượng RAM." | Nó chủ yếu kiểm soát truy cập địa chỉ và quyền trên mapping/page. |
| "Pointer là địa chỉ vật lý." | Pointer thông thường biểu diễn virtual address trong address space hiện tại. |
| "Mỗi object có quyền R/W/X riêng." | Quyền thường áp dụng theo page; nhiều object có thể cùng nằm trên một page. |
| "NX và W^X là một khái niệm." | NX chặn execute trên trang; W^X là policy tránh đồng thời write và execute. |
| "Heap không executable nghĩa không thể chạy mã do attacker kiểm soát." | Attacker có thể lạm dụng code reuse hoặc dữ liệu điều khiển; cần nhiều lớp bảo vệ. |
| "Chuyển RW sang RX là đủ cho mọi JIT." | Còn cần đồng bộ instruction cache, thread, publish và lifetime code. |
| "Dual mapping RW/RX luôn tuân thủ W^X." | Hai alias có thể trỏ cùng backing page; cần xét khả năng ghi trong lúc thực thi. |
| "Page protection ngăn mọi buffer overflow." | Overflow sang object khác cùng page có thể không tạo protection fault. |
| "Read-only mapping không bao giờ thay đổi." | Runtime có thể tạo generation mới, copy-on-write hoặc thay mapping theo policy. |
| "Process isolation bảo vệ các plugin trong cùng process." | Native plugin cùng process thường chia sẻ address space; cần process boundary nếu cần cô lập mạnh. |
| "Mọi page fault đều là crash." | Demand paging và copy-on-write có thể tạo fault được kernel xử lý bình thường. |
| "JIT code đã được đánh dấu RX thì chắc chắn an toàn." | W^X chỉ kiểm soát quyền mapping; nội dung code và nguồn input vẫn cần validation. |
| "Permission change có hiệu lực giống nhau trên mọi CPU." | Cache, TLB, instruction synchronization và API semantics phụ thuộc nền tảng. |
| "W^X ngăn mọi control-flow hijack." | Code reuse và writable control data vẫn là rủi ro; cần CFI và các biện pháp bổ sung. |

## 19. Bài tập tự kiểm tra

### Bài 1. Chọn quyền cho vùng nhớ

Một runtime có code, constant table, heap và stack.

- Quyền phù hợp thường dùng cho từng vùng là gì?
- Vì sao heap và stack thường không cần execute?
- Điều gì có thể xảy ra nếu code page vẫn writable?

**Gợi ý:** Code RX, constants R, heap/stack RW và NX theo policy. RWX làm tăng khả năng sửa rồi thực thi nội dung tùy ý.

### Bài 2. Hiểu page granularity

Hai object khác nhau nằm trên cùng một page. Runtime muốn đặt object A read-only nhưng object B vẫn writable.

- Vì sao đổi quyền page không giải quyết trực tiếp được?
- Có thể dùng thiết kế nào?
- Guard page có giúp bảo vệ ranh giới object không?

**Gợi ý:** Quyền page áp dụng cho cả trang. Tách object sang page riêng, copy-on-write hoặc dùng kiểm tra ở cấp object; guard page chỉ bảo vệ ranh giới page.

### Bài 3. W^X và JIT

JIT tạo code bằng cách ghi vào buffer rồi thực thi.

- Vì sao buffer ban đầu nên RW/NX?
- Khi nào chuyển sang RX?
- Cần đồng bộ gì trước khi publish entry point?

**Gợi ý:** Ghi code khi không executable; validate và hoàn tất relocation, đồng bộ instruction cache theo kiến trúc, đổi quyền RX rồi publish bằng synchronization phù hợp.

### Bài 4. Dual mapping

Một JIT map cùng trang vật lý thành RW ở địa chỉ A và RX ở địa chỉ B.

- Vì sao kiểm tra từng mapping có thể chưa đủ?
- Race nào có thể xảy ra?
- Chính sách nghiêm ngặt có thể chọn cách nào?

**Gợi ý:** Ghi qua A vẫn thay nội dung CPU fetch qua B. Có thể cấm alias, bảo đảm không execute trong lúc ghi hoặc dùng cơ chế code update có quiescence.

### Bài 5. Process isolation và shared memory

Process A và B cùng map một vùng shared memory. A có RW, B có R.

- Quyền khác nhau có thể đạt được như thế nào?
- B có thể tin mọi dữ liệu A ghi không?
- Cần kiểm tra gì ở protocol chia sẻ?

**Gợi ý:** Mỗi process có mapping và permission riêng. B vẫn phải validate schema, length, sequence và synchronization vì A có thể ghi dữ liệu sai.

### Bài 6. Protection fault

Một process crash khi ghi vào địa chỉ hợp lệ về mặt số học nhưng mapping là read-only.

- Đây là lỗi gì?
- Cần thu thập thông tin nào?
- Vì sao địa chỉ nằm trong mapping chưa đủ để kết luận truy cập hợp lệ?

**Gợi ý:** Write protection fault. Thu faulting address, access type, page permission, instruction pointer, stack và mapping lifecycle. Quyền ghi cũng là điều kiện bắt buộc.

### Bài 7. Loader và relocation

Loader cần ghi relocation vào vùng code trước khi chương trình chạy.

- Vì sao không nên giữ code RWX suốt process lifetime?
- Có thể tổ chức các giai đoạn permission nào?
- Dữ liệu relocation có thể được bảo vệ sau khi load ra sao?

**Gợi ý:** Dùng quyền ghi tạm thời trong load, hoàn tất relocation rồi chuyển code sang RX; dữ liệu liên kết có thể chuyển R theo RELRO hoặc cơ chế tương đương.

### Bài 8. Kiểm thử JIT retirement

JIT invalidates một code variant trong khi worker thread có thể vẫn đang chạy function đó.

- Vì sao không thể unmap ngay?
- Cần theo dõi trạng thái nào?
- Khi nào được thu hồi code page?

**Gợi ý:** Thread đang thực thi có thể fetch instruction từ page. Theo dõi active frame/reference/epoch; chỉ unmap sau khi mọi borrower rời code và entry mới đã được publish.

## Ghi nhớ

- Memory protection giới hạn thao tác trên virtual memory mapping; quyền thường được áp dụng theo page.
- MMU và page table phối hợp kiểm tra địa chỉ, quyền truy cập và privilege level.
- Read, Write và Execute là các quyền cơ bản; không phải mọi kiến trúc hỗ trợ mọi tổ hợp độc lập.
- W^X yêu cầu vùng nhớ không đồng thời writable và executable; NX/DEP ngăn thực thi từ vùng dữ liệu theo mapping.
- Code thường được map RX, dữ liệu bất biến R, heap/stack RW và non-executable.
- Loader có thể ghi relocation trong giai đoạn chuẩn bị rồi chuyển code hoặc metadata sang read-only.
- JIT cần ghi code trong vùng RW/NX, hoàn tất và đồng bộ instruction cache, chuyển sang RX rồi mới publish.
- Dual mapping phải được xem xét theo backing page và khả năng ghi trong lúc thực thi, không chỉ theo từng virtual mapping.
- Process address space tạo ranh giới mạnh hơn module boundary; plugin native cùng process không được cô lập cứng.
- Guard page phát hiện một số truy cập vượt page; nó không thay thế bounds checking ở cấp object.
- W^X không ngăn mọi code reuse, control-flow hijack hoặc lỗi trong dữ liệu điều khiển; cần defense in depth.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
