# Ảo hóa bộ nhớ, bảng trang lồng nhau và chi phí dịch địa chỉ

## Vì sao ảo hóa bộ nhớ cần thêm một tầng dịch?

Mỗi tiến trình thường sử dụng **địa chỉ ảo (virtual address)**. Hệ điều hành ánh xạ địa chỉ ảo sang địa chỉ vật lý mà tiến trình có thể sử dụng, đồng thời bảo vệ không gian địa chỉ giữa các tiến trình. Cơ chế này cho phép chương trình dùng không gian địa chỉ riêng mà không cần biết vị trí thực của dữ liệu trong RAM.

Trong máy ảo, hệ điều hành khách (*guest OS*) cũng cần thực hiện chức năng đó. Guest tin rằng nó đang quản lý một vùng bộ nhớ vật lý riêng, nhưng vùng bộ nhớ mà guest nhìn thấy thực chất chỉ là một phần tài nguyên do hypervisor cấp. Hypervisor phải ánh xạ vùng địa chỉ vật lý của guest sang RAM vật lý của máy chủ.

Vì vậy, truy cập bộ nhớ trong VM thường có hai tầng dịch:

1. Guest OS dịch địa chỉ ảo của tiến trình sang địa chỉ vật lý guest.
2. Hypervisor và phần cứng dịch địa chỉ vật lý guest sang địa chỉ vật lý của máy chủ.

Cơ chế này được gọi là **nested paging**, **two-dimensional paging** hoặc **second-level address translation** tùy tài liệu và nền tảng. Intel triển khai hỗ trợ phần cứng phổ biến bằng **Extended Page Tables (EPT)**; AMD dùng **Nested Page Tables (NPT)**, còn thường được gọi là Rapid Virtualization Indexing (RVI) trong tài liệu AMD.

Hai tầng dịch giúp guest OS tiếp tục quản lý bộ nhớ theo mô hình thông thường, trong khi hypervisor giữ quyền kiểm soát RAM vật lý. Đổi lại, CPU có thể phải thực hiện thêm công việc khi dịch địa chỉ, đặc biệt khi TLB không chứa ánh xạ cần thiết. Hiểu cơ chế này giúp giải thích vì sao một VM có đủ vCPU và RAM cấu hình vẫn có thể chậm do page walk, cache miss, memory pressure hoặc truy cập NUMA từ xa.

## Ba loại địa chỉ cần phân biệt

Khi đọc tài liệu về ảo hóa bộ nhớ, cần phân biệt ba loại địa chỉ:

| Ký hiệu | Tên | Ý nghĩa |
|---|---|---|
| GVA | Guest Virtual Address | Địa chỉ ảo mà tiến trình bên trong guest sử dụng |
| GPA | Guest Physical Address | Địa chỉ vật lý trong không gian bộ nhớ mà guest OS nhìn thấy |
| HPA | Host Physical Address | Địa chỉ RAM vật lý thực trên máy chủ |

Có thể mô tả đường đi như sau:

~~~mermaid
flowchart LR
    A["GVA<br/>Địa chỉ ảo của tiến trình"] -->|"Bảng trang guest"| B["GPA<br/>Địa chỉ vật lý guest"]
    B -->|"EPT / NPT"| C["HPA<br/>Địa chỉ RAM máy chủ"]
    C --> D["RAM vật lý"]
~~~

Ví dụ, một tiến trình trong guest truy cập GVA 0x4000. Guest page table có thể ánh xạ trang chứa địa chỉ đó đến GPA 0xA000. Sau đó EPT/NPT ánh xạ GPA 0xA000 đến HPA 0x12000. Các địa chỉ chỉ minh họa quan hệ ánh xạ; giá trị thật phụ thuộc hệ thống và kích thước trang.

Điều quan trọng là **GPA không phải địa chỉ RAM vật lý thật**. Guest OS có thể xem GPA như địa chỉ vật lý của máy tính riêng, nhưng hypervisor vẫn quyết định GPA nào được ánh xạ tới HPA nào, với quyền đọc/ghi/thực thi nào.

## Ôn lại bộ nhớ ảo và bảng trang của guest

### Địa chỉ ảo và phân trang

Một chương trình thường tạo địa chỉ ảo. Bộ quản lý bộ nhớ của hệ điều hành sử dụng bảng trang (*page table*) để ánh xạ các trang ảo sang khung trang vật lý (*page frame*).

Địa chỉ ảo được chia thành:

- **Page number:** chỉ số trang dùng để tra cứu bảng trang.
- **Page offset:** vị trí byte bên trong trang.

Với trang 4 KiB, offset cần 12 bit vì \(2^{12}=4096\). Phần còn lại của địa chỉ dùng để xác định trang ảo và các cấp bảng trang.

Bảng trang cũng lưu thuộc tính bảo vệ, chẳng hạn trang có thể đọc, ghi hoặc thực thi hay không; trang có hiện diện trong bộ nhớ hay không; và một số bit trạng thái khác. Nếu ánh xạ không hợp lệ hoặc quyền truy cập bị vi phạm, CPU phát sinh page fault để hệ điều hành xử lý.

### Bảng trang nhiều cấp

Không gian địa chỉ ảo hiện đại thường rất lớn. Nếu dùng một bảng trang phẳng chứa mục cho mọi trang, cấu trúc này sẽ tiêu tốn bộ nhớ ngay cả khi tiến trình chỉ sử dụng một phần nhỏ không gian địa chỉ. Bảng trang nhiều cấp chỉ cần tạo các bảng con cho vùng địa chỉ đang dùng.

Trên x86-64 với cấu hình phân trang bốn cấp phổ biến, địa chỉ tuyến tính được chia thành các chỉ số để tra cứu PML4, PDPT, PD và PT, cùng offset. Cấu hình năm cấp cũng tồn tại trên các CPU và hệ điều hành hỗ trợ. Không phải mọi kiến trúc đều dùng đúng tên hoặc số cấp này.

~~~mermaid
flowchart TD
    VA["Địa chỉ ảo guest"] --> L4["Cấp 4: PML4"]
    L4 --> L3["Cấp 3: PDPT"]
    L3 --> L2["Cấp 2: Page Directory"]
    L2 --> L1["Cấp 1: Page Table"]
    L1 --> PF["Khung trang guest (GPA)"]
~~~

Khi tra cứu thành công, guest OS có được GPA tương ứng. Trong máy vật lý không ảo hóa, GPA ở đây tương đương địa chỉ vật lý mà phần cứng sử dụng. Trong VM, GPA còn cần được dịch qua tầng EPT/NPT để đến HPA.

## Second-level address translation: EPT và NPT

### EPT/NPT làm nhiệm vụ gì?

EPT/NPT là các bảng trang do hypervisor thiết lập để ánh xạ GPA sang HPA. CPU kiểm tra bảng này khi truy cập RAM từ guest. Hypervisor có thể thay đổi ánh xạ để cấp phát, thu hồi hoặc bảo vệ bộ nhớ của VM.

Các bảng EPT/NPT lưu thông tin như:

- HPA tương ứng với GPA;
- trang có được đọc, ghi hoặc thực thi hay không;
- thuộc tính bộ nhớ và một số trạng thái truy cập;
- các bit hỗ trợ theo dõi trang đã truy cập hoặc đã bị ghi, nếu phần cứng hỗ trợ và hypervisor sử dụng.

EPT/NPT tạo thêm một ranh giới bảo vệ. Ngay cả khi guest OS có lỗi hoặc cố truy cập GPA ngoài vùng được cấp, phần cứng vẫn kiểm tra ánh xạ tầng hai trước khi cho phép truy cập HPA. Guest không thể tự sửa EPT/NPT để chiếm RAM của VM khác.

### Intel EPT và AMD NPT

| Cơ chế | Nền tảng | Vai trò |
|---|---|---|
| EPT | Intel VT-x | Dịch GPA sang HPA bằng bảng trang tầng hai |
| NPT / RVI | AMD-V | Dịch GPA sang HPA bằng bảng trang lồng nhau |
| Shadow page tables | Cơ chế phần mềm do hypervisor duy trì | Tạo bảng ánh xạ hiệu lực từ GVA đến HPA thay cho việc dựa trực tiếp vào nested paging |

EPT và NPT khác nhau ở chi tiết kiến trúc và cách cấu hình, nhưng cùng giải quyết bài toán: guest có bảng trang riêng, còn hypervisor kiểm soát ánh xạ cuối cùng đến RAM vật lý.

### Quyền truy cập được kiểm tra qua cả hai tầng

Một truy cập bộ nhớ phải thỏa mãn quyền ở cả bảng trang guest và bảng trang tầng hai. Chẳng hạn, nếu guest cho phép ghi vào GPA nhưng EPT chỉ cho phép đọc, CPU vẫn phải chặn thao tác ghi. Tầng hai có thể siết quyền hơn guest; nó không thể được dùng để mở rộng quyền mà guest đã từ chối.

Điều này quan trọng cho cách ly VM và bảo vệ bộ nhớ hypervisor. EPT/NPT cũng hỗ trợ quyền thực thi, giúp hypervisor ngăn thực thi mã từ một số vùng bộ nhớ guest tùy chính sách.

## Một lần truy cập bộ nhớ diễn ra thế nào?

Giả sử một luồng trong VM đọc dữ liệu tại GVA chưa có trong TLB. CPU cần tìm ánh xạ trước khi đọc dữ liệu.

Một luồng khái niệm:

1. CPU kiểm tra TLB để tìm ánh xạ GVA tương ứng.
2. Nếu TLB miss, phần cứng bắt đầu page walk trên bảng trang guest.
3. Các mục bảng trang guest được đọc. Vì địa chỉ dùng để truy cập những mục này là GPA, mỗi lần đọc mục bảng trang guest cũng phải được dịch qua EPT/NPT.
4. Khi tìm được GPA của trang dữ liệu, CPU tiếp tục dịch GPA sang HPA qua EPT/NPT.
5. CPU kiểm tra quyền truy cập và thực hiện thao tác đọc tại HPA.
6. Ánh xạ có thể được lưu trong TLB hoặc các bộ đệm dịch địa chỉ để những lần truy cập sau nhanh hơn.

~~~mermaid
flowchart TD
    A["CPU nhận GVA"] --> B{"TLB hit?"}
    B -->|"Có"| C["Lấy ánh xạ đã lưu"]
    B -->|"Không"| D["Page walk bảng trang guest"]
    D --> E["Mỗi lần đọc PTE guest cần dịch GPA qua EPT/NPT"]
    E --> F["Tìm GPA của trang dữ liệu"]
    F --> G["Dịch GPA sang HPA"]
    G --> H["Kiểm tra quyền và truy cập RAM"]
    C --> H
    H --> I["Cập nhật / sử dụng TLB và bộ đệm dịch"]
~~~

Sơ đồ lược giản để thể hiện quan hệ phụ thuộc. CPU thực tế có thể dùng page-walk cache, cache dữ liệu và các tối ưu phần cứng để tránh phải đọc lại mọi cấp bảng trang từ RAM.

### Vì sao nested page walk có thể tốn kém?

Trong hệ thống không ảo hóa, khi TLB miss, CPU phải đọc các cấp bảng trang để tìm địa chỉ vật lý. Trong VM có EPT/NPT, mỗi lần phần cứng đọc một mục bảng trang guest, địa chỉ của mục đó là GPA và cần dịch qua tầng hai.

Vì thế, một page walk guest có thể kéo theo nhiều lần tra cứu EPT/NPT. Với bảng trang nhiều cấp ở cả hai tầng, số lần tham chiếu bộ nhớ trong trường hợp không có cache có thể tăng đáng kể so với page walk một tầng. Không nên suy ra một con số cố định cho mọi CPU: số cấp, kích thước trang, TLB, page-walk cache, cache CPU và cách phần cứng triển khai đều ảnh hưởng.

Ví dụ, nếu guest dùng bảng trang bốn cấp và EPT cũng dùng bốn cấp, việc đọc từng mục của bảng trang guest có thể cần một lần dịch EPT riêng. Các bộ đệm dịch và cache thường giữ lại kết quả trung gian, nên truy cập thực tế không nhất thiết phải thực hiện toàn bộ chuỗi tra cứu từ đầu ở mỗi lần TLB miss.

Chi phí lớn nhất thường xuất hiện khi workload có nhiều TLB miss, working set lớn, truy cập bộ nhớ không có tính cục bộ hoặc thường xuyên thay đổi ánh xạ. Nếu TLB hit, CPU có thể dùng ánh xạ đã dịch và tránh phần lớn chi phí page walk.

## TLB và các bộ đệm dịch địa chỉ

### TLB là gì?

**Translation Lookaside Buffer (TLB)** là bộ nhớ đệm nhỏ, tốc độ cao lưu các ánh xạ địa chỉ gần đây. TLB giúp CPU không phải tra cứu toàn bộ bảng trang cho mọi lần truy cập.

Trong VM, phần cứng cần đảm bảo ánh xạ được gắn với đúng ngữ cảnh. Cùng một GVA có thể ánh xạ đến GPA khác nhau trong hai VM; cùng một GPA có thể ánh xạ đến HPA khác nhau giữa các VM. Vì vậy, TLB phải phân biệt không gian địa chỉ và ngữ cảnh ảo hóa.

Các cơ chế như **Address Space ID (ASID)**, **Process-Context ID (PCID)** hoặc **Virtual Processor ID (VPID)** giúp gắn mục TLB với ngữ cảnh phù hợp tùy kiến trúc. Khi chuyển tiến trình hoặc VM, CPU có thể giữ lại một số mục đã gắn tag thay vì xóa toàn bộ TLB, nếu phần cứng và hypervisor dùng đúng cơ chế.

### TLB hit và TLB miss

- **TLB hit:** tìm thấy ánh xạ cần thiết; CPU có thể tiếp tục kiểm tra quyền và truy cập dữ liệu nhanh.
- **TLB miss:** không có ánh xạ phù hợp; phần cứng cần thực hiện page walk hoặc dùng cơ chế xử lý tương ứng.
- **Page fault:** ánh xạ không tồn tại, trang chưa hiện diện hoặc quyền truy cập bị vi phạm; hệ điều hành/hypervisor phải xử lý. TLB miss không đồng nghĩa page fault.

Sự khác nhau này rất quan trọng. Một TLB miss thường chỉ là thiếu mục cache và có thể được xử lý tự động bằng page walk. Page fault là sự kiện về tính hợp lệ hoặc trạng thái của ánh xạ, có thể cần can thiệp của kernel hoặc hypervisor.

### Page-walk cache

CPU có thể lưu các kết quả trung gian khi tra cứu các cấp bảng trang. Bộ đệm này thường được gọi là page-walk cache hoặc paging-structure cache. Nếu lần truy cập tiếp theo dùng chung các cấp bảng trang, CPU có thể bỏ qua một số lần đọc bộ nhớ.

Các bộ đệm này giảm chi phí nested page walk, nhưng không loại bỏ mọi độ trễ. Khi workload chuyển sang vùng địa chỉ mới hoặc bảng trang thay đổi, một phần dữ liệu cache có thể không còn hữu ích.

### Invalidation và TLB shootdown

Khi hệ điều hành hoặc hypervisor thay đổi ánh xạ, mục TLB cũ có thể không còn đúng. CPU phải vô hiệu hóa các mục liên quan hoặc dùng cơ chế generation/tag để tránh dùng ánh xạ cũ.

Trên máy nhiều lõi, cùng một không gian địa chỉ có thể được sử dụng bởi nhiều lõi. Việc yêu cầu các lõi loại bỏ mục TLB liên quan thường được gọi là **TLB shootdown**. Quá trình đồng bộ và gửi thông báo giữa các lõi có thể tốn thời gian, nhất là khi ánh xạ thay đổi thường xuyên.

Trong môi trường ảo hóa còn có ánh xạ tầng hai. Thay đổi EPT/NPT có thể cần invalidation tương ứng theo cơ chế phần cứng như INVEPT/INVLPGA tùy nền tảng. Hypervisor phải đảm bảo không lõi nào tiếp tục dùng bản dịch cũ sau khi thay đổi quyền hoặc thu hồi vùng RAM.

## Shadow page tables và nested paging

Trước khi CPU hỗ trợ EPT/NPT rộng rãi, hypervisor thường dùng **shadow page tables** để tạo ánh xạ mà phần cứng có thể sử dụng trực tiếp.

### Shadow page tables hoạt động ra sao?

Guest OS vẫn duy trì bảng trang của riêng nó, nhưng hypervisor theo dõi các thay đổi và xây dựng bảng trang bóng ánh xạ GVA trực tiếp đến HPA. CPU dùng bảng trang bóng để dịch địa chỉ. Hypervisor cần đảm bảo bảng bóng luôn phản ánh đúng ánh xạ và quyền mà guest yêu cầu, đồng thời không cho guest vượt ranh giới bộ nhớ được cấp.

Một cách triển khai có thể đánh dấu các trang chứa bảng trang guest ở chế độ khiến thao tác cập nhật tạo trap/VM exit. Hypervisor quan sát thay đổi rồi cập nhật bảng bóng. Cách làm này có thể tạo chi phí đáng kể khi guest thay đổi bảng trang thường xuyên.

### So sánh shadow paging và nested paging

| Tiêu chí | Shadow page tables | EPT/NPT |
|---|---|---|
| Ánh xạ phần cứng dùng | Bảng bóng GVA → HPA | Guest page table GVA → GPA, rồi EPT/NPT GPA → HPA |
| Theo dõi thay đổi của guest | Hypervisor phải giám sát và đồng bộ bảng bóng | Phần cứng hỗ trợ dịch hai tầng; hypervisor quản lý bảng tầng hai |
| Chi phí chính | Trap/VM exit khi guest sửa bảng trang, duy trì bảng bóng | Nested page walk khi TLB miss và quản lý bảng tầng hai |
| Hỗ trợ phần cứng | Có thể dùng trên nền tảng thiếu nested paging | Cần CPU hỗ trợ EPT/NPT |
| Đặc điểm | Có thể hiệu quả với một số workload nhưng quản lý phức tạp | Giảm nhiều chi phí đồng bộ shadow table, thường phù hợp CPU hiện đại |

Nested paging không có nghĩa là không còn chi phí dịch địa chỉ. Nó chuyển phần lớn công việc ánh xạ hai tầng cho phần cứng, nhưng TLB miss vẫn có thể đắt hơn một lần dịch đơn tầng.

## Phân biệt page fault của guest và EPT/NPT violation

Trong VM, một truy cập bộ nhớ có thể thất bại ở hai tầng khác nhau.

### Guest page fault

Guest page fault xảy ra khi bảng trang do guest OS quản lý không có ánh xạ hợp lệ hoặc quyền truy cập trong guest bị vi phạm. Ví dụ:

- tiến trình truy cập địa chỉ chưa được ánh xạ;
- trang đã bị đưa ra swap và cần được nạp lại;
- tiến trình ghi vào trang chỉ đọc;
- tiến trình thực thi mã từ vùng không được phép thực thi.

Trong cấu hình thông thường, CPU báo page fault cho guest OS xử lý. Guest kernel có thể cấp phát trang, nạp dữ liệu, copy-on-write hoặc gửi tín hiệu lỗi cho tiến trình. Không phải guest page fault nào cũng khiến hypervisor phải xử lý.

### EPT violation hoặc NPT fault

EPT violation xảy ra khi GPA không có ánh xạ tầng hai phù hợp hoặc thao tác đọc/ghi/thực thi vi phạm quyền EPT. Đây là vấn đề ở ranh giới do hypervisor quản lý. CPU thường tạo VM exit để hypervisor xử lý.

Hypervisor có thể:

- cấp phát hoặc ánh xạ trang host phù hợp;
- điều chỉnh quyền nếu truy cập hợp lệ theo chính sách;
- xử lý cơ chế theo dõi dirty page hoặc copy-on-write;
- từ chối truy cập nếu guest vượt phạm vi được cấp;
- báo lỗi hoặc kết thúc VM trong trường hợp cấu hình sai hay vi phạm nghiêm trọng.

EPT violation không nhất thiết có nghĩa VM độc hại. Nó có thể xuất hiện trong cơ chế hợp lệ như cấp phát bộ nhớ theo nhu cầu, copy-on-write hoặc theo dõi truy cập; một số nền tảng cũng có thể dùng thay đổi ánh xạ tầng hai trong quy trình reclaim bộ nhớ. Cần xem nguyên nhân, địa chỉ, quyền truy cập và log hypervisor trước khi kết luận.

### Bảng so sánh

| Tình huống | Tầng phát hiện | Thành phần thường xử lý |
|---|---|---|
| GVA chưa được guest ánh xạ | Guest page table | Guest OS |
| Guest ghi vào trang chỉ đọc theo chính sách guest | Guest page table | Guest OS hoặc tiến trình nhận lỗi |
| GPA chưa có ánh xạ HPA | EPT/NPT | Hypervisor |
| Guest truy cập GPA ngoài vùng được cấp | EPT/NPT | Hypervisor từ chối hoặc xử lý theo chính sách |
| Guest page table bị thay đổi nhưng shadow table chưa cập nhật | Shadow paging | Hypervisor đồng bộ bảng bóng |

## Các nguồn chi phí dịch địa chỉ trong VM

Chi phí dịch địa chỉ không chỉ đến từ một phép tra cứu EPT. Nhiều yếu tố kết hợp:

### 1. TLB miss và nested page walk

TLB miss yêu cầu phần cứng tra cứu bảng trang. Với nested paging, việc đọc các mục bảng trang guest còn cần dịch địa chỉ tầng hai. Workload có working set lớn hơn phạm vi TLB hoặc truy cập ngẫu nhiên có thể tạo nhiều miss hơn.

### 2. Cache miss trong quá trình page walk

Các mục bảng trang nằm trong bộ nhớ. Nếu cache CPU không chứa chúng, page walker phải truy cập cache cấp thấp hoặc RAM. Độ trễ RAM cao hơn nhiều so với TLB hit, nên một page walk lạnh có thể gây đình trệ pipeline.

### 3. Page fault và VM exit

Khi trang chưa được cấp hoặc ánh xạ tầng hai chưa tồn tại, hypervisor có thể phải xử lý VM exit, cấp phát RAM hoặc cập nhật bảng trang. Việc chuyển quyền điều khiển, xử lý và quay lại guest tạo thêm độ trễ.

### 4. Thay đổi ánh xạ và invalidation

Guest OS và hypervisor có thể thường xuyên tạo/hủy mapping, thay đổi quyền hoặc di chuyển trang. TLB invalidation và đồng bộ giữa nhiều lõi có thể tạo chi phí.

### 5. Áp lực bộ nhớ và paging

Nếu guest thiếu RAM, guest OS có thể swap trang ra đĩa. Nếu host cũng thiếu RAM, hypervisor/host có thể thu hồi hoặc paging các trang backing cho VM. Khi cả hai tầng cùng paging, dữ liệu có thể bị chuyển qua lại giữa RAM và storage, gây độ trễ lớn.

### 6. Truy cập NUMA từ xa

Trên máy chủ NUMA, vCPU có thể chạy ở một node trong khi trang RAM backing VM nằm ở node khác. Truy cập bộ nhớ từ xa thường có độ trễ cao hơn và băng thông khác so với truy cập RAM cục bộ. Vấn đề này không phải bản thân page walk, nhưng làm mọi lần truy cập RAM — kể cả truy cập bảng trang — chậm hơn.

## Bộ nhớ lớn (huge pages) giúp giảm chi phí thế nào?

### Trang lớn là gì?

Trang cơ bản trên nhiều hệ thống là 4 KiB. CPU và hệ điều hành còn hỗ trợ các trang lớn như 2 MiB hoặc 1 GiB trên một số cấu hình x86-64. Kích thước và hỗ trợ thực tế tùy kiến trúc, hệ điều hành và hypervisor.

Trang lớn giúp một mục TLB đại diện cho vùng bộ nhớ rộng hơn. Ví dụ, một mục ánh xạ trang 2 MiB bao phủ số byte gấp 512 lần trang 4 KiB. Vì vậy, cùng một working set có thể cần ít mục TLB hơn.

### Lợi ích đối với nested paging

Nếu guest dùng trang lớn và EPT/NPT cũng có thể ánh xạ vùng HPA liên tục bằng trang lớn, phần cứng có thể bỏ qua một số cấp bảng trang thấp. Điều này giảm số mục bảng trang phải đọc và giảm áp lực lên TLB/page-walk cache.

Lợi ích có thể gồm:

- tăng TLB reach, tức tổng dung lượng bộ nhớ được bao phủ bởi các mục TLB;
- giảm số lần TLB miss với workload có working set lớn;
- giảm số cấp page walk trong một số trường hợp;
- giảm metadata bảng trang và chi phí quản lý mapping;
- cải thiện hiệu năng workload nhạy với độ trễ bộ nhớ.

### Trade-off của huge pages

Huge pages không phải lúc nào cũng tốt hơn:

- cấp phát vùng liên tục lớn có thể khó khi RAM bị phân mảnh;
- một tiến trình chỉ dùng một phần nhỏ trang lớn vẫn có thể chiếm cả vùng cấp phát;
- copy-on-write, memory sharing hoặc ballooning có thể cần chia tách trang lớn;
- quyền bảo vệ ở phạm vi nhỏ có thể khó biểu diễn hơn;
- dùng quá nhiều huge pages có thể làm giảm tính linh hoạt của bộ nhớ.

Cần chọn kích thước trang dựa trên workload và nền tảng. Cơ sở dữ liệu hoặc VM có vùng bộ nhớ lớn, truy cập ổn định có thể hưởng lợi; workload nhỏ, phân mảnh hoặc cần cấp phát linh hoạt có thể không.

## Memory overcommit, ballooning và host paging

### Memory overcommit

Hypervisor có thể cấu hình tổng RAM cho các VM lớn hơn lượng RAM vật lý. Đây là **memory overcommit**. Cách này tận dụng thực tế nhiều VM không dùng hết RAM cùng lúc, nhưng tạo rủi ro khi nhu cầu tăng đồng thời.

Ví dụ, host có 64 GiB RAM nhưng tổng cấu hình cho các VM là 100 GiB. Điều đó không có nghĩa 100 GiB dữ liệu luôn nằm trong RAM; hypervisor phải dựa trên mức sử dụng, chính sách reclaim và các cơ chế bộ nhớ để đáp ứng.

### Ballooning

**Ballooning** dùng driver bên trong guest để phối hợp thu hồi một phần bộ nhớ. Khi hypervisor cần RAM, nó yêu cầu balloon driver trong guest chiếm các trang mà guest có thể nhả. Guest OS xem các trang đó như bộ nhớ đang được sử dụng và có thể thu hồi cache hoặc swap các trang khác để đáp ứng yêu cầu.

Ballooning cho phép hypervisor thu hồi RAM mà guest OS vẫn tham gia quản lý bộ nhớ của chính nó. Tuy nhiên, nếu guest đã chịu áp lực bộ nhớ, ballooning có thể khiến guest phải swap hoặc làm ứng dụng chậm.

### Host paging và double paging

Nếu host không đủ RAM, nó có thể paging các trang backing VM ra storage. Guest OS cũng có thể swap trang riêng của nó ra đĩa ảo. Khi cả hai tầng cùng swap, một lần truy cập dữ liệu có thể cần host nạp trang chứa dữ liệu VM trước, rồi guest mới đọc trang dữ liệu bên trong. Tình huống này đôi khi được gọi là **double paging** và có thể làm hiệu năng suy giảm mạnh.

Không phải mọi hypervisor đều dùng host paging giống nhau; một số nền tảng có cơ chế reclaim, compression, ballooning hoặc reservation riêng. Điều quan trọng là giám sát cả áp lực RAM ở host lẫn guest, không chỉ nhìn số RAM cấu hình.

### Memory sharing và deduplication

Một số nền tảng có thể chia sẻ các trang có nội dung giống nhau giữa VM bằng cơ chế copy-on-write. Điều này giảm lượng RAM cần dùng khi nhiều VM có trang giống nhau, chẳng hạn cùng hệ điều hành hoặc thư viện.

Khi một VM ghi vào trang đang chia sẻ, hypervisor tạo bản riêng để giữ cách ly. Memory sharing có chi phí quét/so sánh và có thể tạo các cân nhắc bảo mật do quan sát thời gian hoặc tranh chấp tài nguyên. Vì vậy, chính sách chia sẻ trang tùy thuộc nền tảng và yêu cầu bảo mật.

## NUMA và vị trí đặt bộ nhớ của VM

Máy chủ nhiều socket thường có kiến trúc **NUMA (Non-Uniform Memory Access)**. Mỗi node NUMA có CPU và RAM cục bộ; CPU truy cập RAM ở node khác qua liên kết giữa các socket, thường có độ trễ cao hơn.

Trong môi trường ảo hóa, hypervisor có thể cố gắng đặt vCPU và RAM của VM gần nhau. Nếu vCPU chạy trên node 0 nhưng phần lớn trang backing nằm ở node 1, các lần truy cập bộ nhớ có thể đi qua liên kết NUMA và chậm hơn.

Một số khái niệm liên quan:

- **vNUMA:** topology NUMA ảo được trình bày cho guest để guest OS có thể lập lịch và phân bổ bộ nhớ theo cấu trúc gần đúng của host.
- **NUMA locality:** mức độ vCPU truy cập RAM cục bộ so với RAM từ node khác.
- **Memory affinity:** chính sách ưu tiên đặt bộ nhớ gần CPU hoặc node cụ thể.
- **CPU pinning:** ràng buộc vCPU vào CPU vật lý; có thể giúp workload nhạy độ trễ nhưng làm giảm linh hoạt lập lịch.

vNUMA chỉ hữu ích nếu topology guest trình bày phù hợp với cách hypervisor đặt tài nguyên. Cấu hình vNUMA không hợp lý có thể khiến guest phân bổ bộ nhớ sai node hoặc làm tăng truy cập từ xa.

## Nested virtualization có giống nested paging không?

Hai thuật ngữ có chữ “nested” nhưng chỉ hai khái niệm khác nhau:

- **Nested paging:** dịch địa chỉ hai tầng trong một VM: GVA → GPA → HPA.
- **Nested virtualization:** chạy một hypervisor bên trong một VM, để hypervisor cấp hai (L1) có thể tạo VM cấp ba (L2).

Trong nested virtualization, việc dịch địa chỉ có thể có thêm một tầng logic nữa. CPU và hypervisor phải phối hợp để ánh xạ bộ nhớ của L2 qua môi trường L1 rồi đến RAM host. Phần cứng hiện đại có thể hỗ trợ một số cơ chế tối ưu, nhưng nested virtualization thường phức tạp hơn và có thêm chi phí so với VM thông thường.

Ví dụ, một nhà phát triển có thể chạy KVM trong một VM để thử nghiệm tạo VM con. Đây là nested virtualization. Còn EPT/NPT mà VM đó dùng để dịch địa chỉ guest sang host là nested paging.

## Ước lượng ảnh hưởng đến hiệu năng

Có thể dùng mô hình đơn giản để hiểu chi phí trung bình của dịch địa chỉ:

\[
T_{\text{avg}} \approx T_{\text{hit}} +
r_{\text{miss}}\times T_{\text{walk}}
\]

Trong đó:

- \(T_{\text{hit}}\) là chi phí truy cập khi TLB hit;
- \(r_{\text{miss}}\) là tỷ lệ TLB miss;
- \(T_{\text{walk}}\) là chi phí page walk trung bình khi miss.

Mô hình này giản lược vì một số page walk có thể chồng lấp, được cache hoặc bị ảnh hưởng bởi page fault. Trong VM, \(T_{\text{walk}}\) có thể cao hơn do nested translation.

Ví dụ minh họa: giả sử một workload có TLB hit cost 1 đơn vị, tỷ lệ miss 5% và page-walk cost trung bình 20 đơn vị. Chi phí trung bình theo mô hình là:

\[
T_{\text{avg}} \approx 1 + 0.05 \times 20 = 2
\]

Nếu huge pages và locality tốt làm tỷ lệ miss giảm còn 1%, với cùng chi phí walk giả định:

\[
T_{\text{avg}} \approx 1 + 0.01 \times 20 = 1.2
\]

Các con số chỉ dùng để minh họa phép tính, không đại diện benchmark của một CPU cụ thể. Tỷ lệ TLB miss, chi phí walk và khả năng chồng lấp cần được đo trên hệ thống thực.

Ngoài dịch địa chỉ, thời gian truy cập còn chịu ảnh hưởng của cache data, độ trễ RAM, NUMA, contention, I/O và việc guest/host paging. Do đó, không nên kết luận một VM chậm chỉ vì có hai tầng dịch.

## Đo lường và chẩn đoán chi phí bộ nhớ ảo hóa

### Những gì cần quan sát

Khi VM có hiệu năng bộ nhớ thấp, nên kiểm tra theo nhiều tầng:

| Tầng | Chỉ số hoặc dấu hiệu | Câu hỏi cần trả lời |
|---|---|---|
| Guest OS | Page fault, swap-in/swap-out, working set, memory pressure | Guest có thiếu RAM hoặc truy cập trang không hiện diện không? |
| CPU | TLB miss, page-walk cycles, cache miss, stall cycles | CPU mất thời gian dịch địa chỉ hay chờ dữ liệu? |
| Hypervisor | Ballooning, host paging, memory reservation, EPT/NPT faults | Hypervisor có đang thu hồi RAM hoặc xử lý nhiều lỗi ánh xạ không? |
| Host | RAM khả dụng, swap, NUMA locality, memory bandwidth | Host có quá tải hoặc đặt bộ nhớ xa vCPU không? |
| Ứng dụng | Latency, throughput, working set, pattern truy cập | Workload có truy cập ngẫu nhiên hoặc working set quá lớn không? |

### Công cụ quan sát trên Linux

Một số lệnh có thể hỗ trợ khảo sát:

~~~bash
# Xem thông tin bộ nhớ và swap của host/guest
free -h
vmstat 1

# Xem topology CPU và NUMA
lscpu
numactl --hardware

# Xem thống kê NUMA của hệ thống
numastat

# Xem một số bộ đếm hiệu năng CPU (tùy CPU/kernel và quyền)
perf stat -e cycles,instructions,cache-misses,page-faults -- ./workload
~~~

Các bộ đếm TLB/page-walk cụ thể khác nhau theo thế hệ CPU và tên sự kiện của perf. Có thể cần tra danh sách sự kiện mà CPU đang hỗ trợ trước khi dùng. Với host chạy KVM, một số phiên bản perf có nhóm sự kiện ảo hóa như perf kvm stat, nhưng khả năng quan sát phụ thuộc kernel, cấu hình và quyền.

Trong guest, free và vmstat chỉ cho thấy góc nhìn của guest. Cần đối chiếu với công cụ quản trị hypervisor để biết host có đang ballooning, swap hoặc overcommit hay không.

### Một quy trình kiểm tra có kiểm soát

1. Chạy cùng workload trên host và trong VM với dữ liệu đầu vào tương đương.
2. Đo thời gian thực thi, throughput và độ trễ; lặp lại để giảm ảnh hưởng nhiễu.
3. Theo dõi RAM, swap, page fault và tải CPU ở cả host lẫn guest.
4. Kiểm tra TLB miss/page-walk events nếu phần cứng và công cụ hỗ trợ.
5. Kiểm tra NUMA locality, ballooning và host paging.
6. Thay đổi một yếu tố mỗi lần, chẳng hạn kích thước trang, mức RAM cấp cho VM hoặc mức overcommit.
7. Đo lại và so sánh kết quả, đồng thời xác minh workload vẫn cho ra dữ liệu đúng.

Không nên thay đổi đồng thời nhiều thông số rồi kết luận nguyên nhân. Hiệu năng bộ nhớ có thể phụ thuộc cache, CPU frequency, NUMA, I/O và tải của các VM khác.

## Các cách giảm chi phí dịch địa chỉ

### Giảm TLB miss

- dùng working set phù hợp với bộ nhớ;
- cải thiện tính cục bộ không gian và thời gian trong chương trình;
- tránh cấu trúc dữ liệu quá phân mảnh khi workload nhạy với TLB;
- cân nhắc huge pages cho vùng bộ nhớ lớn và ổn định;
- tránh thay đổi mapping không cần thiết.

### Giảm page fault và VM exit

- cấp đủ RAM cho workload;
- tránh overcommit quá mức;
- theo dõi ballooning và host paging;
- dùng driver và guest tools phù hợp;
- hạn chế thao tác tạo/hủy mapping liên tục nếu có thể;
- cấu hình reservation cho VM quan trọng khi nền tảng hỗ trợ và có đủ tài nguyên.

### Cải thiện locality

- đặt vCPU và RAM gần cùng NUMA node khi phù hợp;
- dùng vNUMA đúng với topology host;
- tránh pinning quá cứng nếu làm scheduler mất khả năng cân bằng;
- theo dõi băng thông bộ nhớ và contention giữa VM.

### Cân nhắc huge pages và memory reservation

Huge pages có thể tăng TLB reach và giảm page walk, nhưng cần RAM liên tục và có thể làm giảm tính linh hoạt. Memory reservation giúp bảo đảm một phần RAM cho VM, nhưng giảm lượng tài nguyên host có thể chia sẻ cho VM khác. Hãy chọn dựa trên yêu cầu độ trễ, tính ổn định của working set và khả năng cấp phát thực tế.

## Những hiểu lầm thường gặp

- **“GPA là địa chỉ RAM vật lý thật.”** GPA chỉ là địa chỉ vật lý trong góc nhìn của guest; EPT/NPT mới ánh xạ GPA sang HPA.
- **“Nested paging nghĩa là chạy hypervisor trong hypervisor.”** Nested paging là dịch địa chỉ hai tầng; nested virtualization mới là chạy một hypervisor bên trong VM.
- **“Mỗi lần TLB miss đều là page fault.”** TLB miss thường được xử lý bằng page walk; page fault xảy ra khi ánh xạ không hiện diện hoặc quyền truy cập không hợp lệ.
- **“EPT/NPT loại bỏ mọi chi phí dịch địa chỉ.”** EPT/NPT chuyển việc dịch hai tầng cho phần cứng, nhưng TLB miss vẫn có thể cần nested page walk.
- **“Mọi EPT violation đều là tấn công.”** Violation có thể xuất hiện trong cấp phát theo nhu cầu, copy-on-write hoặc cơ chế quản lý bộ nhớ hợp lệ; cần xem ngữ cảnh.
- **“Cấp thêm RAM cấu hình luôn làm VM nhanh hơn.”** Nếu host thiếu RAM hoặc overcommit quá cao, thêm RAM cho VM có thể làm áp lực host tăng.
- **“Huge pages luôn tốt hơn trang 4 KiB.”** Trang lớn có trade-off về phân mảnh, cấp phát, copy-on-write và tính linh hoạt.
- **“Guest báo còn nhiều RAM nghĩa là host cũng còn nhiều RAM.”** Guest không nhất thiết nhìn thấy áp lực bộ nhớ ở host; cần kiểm tra cả hai tầng.
- **“Chỉ cần xem page fault trong guest để chẩn đoán.”** Cần xem thêm TLB miss, EPT/NPT fault, ballooning, host paging và NUMA locality.

## Ghi nhớ

Trong VM, địa chỉ bộ nhớ thường được dịch qua hai tầng: **GVA → GPA** bằng bảng trang của guest OS và **GPA → HPA** bằng EPT/NPT do hypervisor quản lý. Cơ chế này cho phép guest quản lý không gian địa chỉ như một máy riêng trong khi hypervisor vẫn kiểm soát RAM vật lý và ranh giới cách ly.

Khi TLB hit, CPU có thể dùng ánh xạ đã cache. Khi TLB miss, page walk guest có thể kéo theo các lần dịch EPT/NPT bổ sung; page-walk cache và cache CPU giúp giảm chi phí. Guest page fault được guest OS xử lý trong trường hợp thông thường, còn EPT/NPT violation thường gây VM exit để hypervisor xử lý. Shadow page tables là cách tiếp cận khác, trong đó hypervisor duy trì ánh xạ bóng GVA→HPA.

Hiệu năng còn phụ thuộc huge pages, TLB reach, memory overcommit, ballooning, host paging và NUMA locality. Để chẩn đoán cần quan sát đồng thời guest, hypervisor và host; đo workload thực tế; sau đó điều chỉnh một yếu tố mỗi lần. Hiểu các tầng dịch và chi phí của chúng giúp giải thích độ trễ bộ nhớ, khả năng mở rộng và hiệu năng của hệ thống ảo hóa.

