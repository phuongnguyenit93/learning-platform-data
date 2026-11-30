# TLB, TLB miss và ảnh hưởng của chuyển ngữ cảnh

Trong module **Computer Science System Foundations**, bộ nhớ ảo giúp mỗi tiến trình có không gian địa chỉ riêng, hỗ trợ bảo vệ bộ nhớ và cho phép hệ điều hành quản lý RAM linh hoạt. Khi CPU thực hiện một lệnh đọc hoặc ghi bộ nhớ, địa chỉ ảo mà chương trình tạo ra cần được dịch sang địa chỉ vật lý. Nếu phải tra cứu bảng trang trong RAM cho mọi lần truy cập, chi phí dịch địa chỉ sẽ rất lớn. CPU vì vậy sử dụng **Translation Lookaside Buffer (TLB)** để lưu tạm các phép ánh xạ địa chỉ vừa dùng.

TLB có ảnh hưởng trực tiếp đến hiệu năng bộ nhớ. Khi địa chỉ cần dùng đã có trong TLB, CPU có thể lấy kết quả dịch nhanh. Khi xảy ra **TLB miss**, phần cứng hoặc phần mềm phải tra cứu bảng trang để tìm ánh xạ. Chuyển ngữ cảnh giữa các tiến trình có thể làm thay đổi không gian địa chỉ đang hoạt động và ảnh hưởng đến các mục TLB được giữ lại. Tuy nhiên, không phải mọi lần chuyển ngữ cảnh đều xóa toàn bộ TLB: hệ thống hiện đại có thể gắn nhãn mục TLB bằng định danh không gian địa chỉ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của TLB trong quá trình dịch địa chỉ ảo sang địa chỉ vật lý.
- Mô tả cấu trúc khái quát của một mục TLB và cách TLB được tra cứu.
- Phân biệt TLB hit, TLB miss và page fault.
- Giải thích page-table walk và chi phí của một lần TLB miss.
- Tính TLB reach theo số mục và kích thước trang trong một ví dụ đơn giản.
- Phân biệt chuyển ngữ cảnh giữa các luồng cùng tiến trình với chuyển giữa các không gian địa chỉ khác nhau.
- Trình bày vai trò của ASID/PCID, TLB invalidation và TLB shootdown.
- Phân tích ảnh hưởng của kích thước trang và locality đến tỷ lệ TLB miss.
- Đọc một số bộ đếm hiệu năng để điều tra áp lực TLB và chi phí chuyển ngữ cảnh.

## 1. Vì sao cần dịch địa chỉ?

Chương trình thường dùng **địa chỉ ảo** (*virtual address*) trong các lệnh tải và lưu. Mỗi tiến trình có một không gian địa chỉ ảo riêng, do hệ điều hành và phần cứng quản lý. Hai tiến trình có thể cùng dùng một giá trị địa chỉ ảo, nhưng địa chỉ đó có thể ánh xạ đến các vùng RAM vật lý khác nhau.

Đơn vị quản lý phổ biến là **trang** (*page*) trong không gian địa chỉ ảo và **khung trang** (*page frame*) trong RAM vật lý. Bảng trang (*page table*) lưu thông tin ánh xạ giữa số trang ảo và số khung trang vật lý, cùng các thuộc tính như quyền đọc, ghi, thực thi và trạng thái hiện diện.

Một địa chỉ ảo có thể được chia thành hai phần:

- **Virtual Page Number (VPN):** số hiệu trang ảo.
- **Page offset:** vị trí byte bên trong trang.

Khi dịch địa chỉ, phần cứng tìm khung trang vật lý tương ứng với VPN. Offset được giữ nguyên để xác định byte trong khung trang đó.

```text
Địa chỉ ảo
+--------------------------+------------------+
| Virtual Page Number      | Page offset      |
+--------------------------+------------------+
              |
              v
       Bảng trang / TLB
              |
              v
Địa chỉ vật lý
+--------------------------+------------------+
| Physical Frame Number    | Page offset      |
+--------------------------+------------------+
```

Ví dụ, với trang 4 KiB, offset cần 12 bit vì \(2^{12} = 4096\) byte. Các bit còn lại của địa chỉ ảo xác định VPN. Bảng trang ánh xạ VPN sang số khung trang vật lý; offset 12 bit được ghép với số khung trang để tạo địa chỉ vật lý.

## 2. TLB là gì?

**Translation Lookaside Buffer (TLB)** là bộ nhớ đệm phần cứng lưu các kết quả dịch địa chỉ gần đây. TLB thường nằm trong hoặc gần MMU (*Memory Management Unit*) và được tra cứu trong quá trình CPU truy cập bộ nhớ.

Một mục TLB (*TLB entry*) thường chứa các thông tin khái quát như:

- VPN hoặc một phần tag dùng để nhận diện trang ảo.
- Số khung trang vật lý tương ứng (PFN).
- Định danh không gian địa chỉ như ASID hoặc PCID nếu kiến trúc hỗ trợ.
- Quyền truy cập: đọc, ghi, thực thi, user/supervisor và các thuộc tính liên quan.
- Kích thước trang hoặc thông tin nhận diện loại trang.
- Một số trạng thái phụ thuộc kiến trúc.

TLB không lưu toàn bộ nội dung trang dữ liệu. Nó lưu thông tin để dịch địa chỉ và kiểm tra quyền. Dữ liệu thực tế vẫn nằm trong cache dữ liệu, RAM hoặc cấp lưu trữ khác.

### TLB hit

Khi CPU cần dịch một địa chỉ ảo, phần cứng tra TLB bằng VPN và định danh không gian địa chỉ phù hợp. Nếu tìm thấy mục hợp lệ và quyền truy cập cho phép, đó là **TLB hit**. PFN được lấy ra, ghép với page offset và tạo địa chỉ vật lý.

TLB hit giúp tránh việc phải đi qua các cấp bảng trang cho lần truy cập đó. Tuy nhiên, sau khi dịch địa chỉ, CPU vẫn cần lấy dữ liệu hoặc lệnh từ cache/bộ nhớ. TLB hit không đồng nghĩa data cache hit.

### TLB miss

Nếu không có mục phù hợp trong TLB, đó là **TLB miss**. CPU cần tìm ánh xạ trong bảng trang hoặc gọi cơ chế xử lý tương ứng của kiến trúc. Nếu bảng trang chứa một ánh xạ hợp lệ, mục có thể được nạp vào TLB rồi thao tác bộ nhớ được tiếp tục.

TLB miss là một lần tra cứu translation cache không tìm thấy mục cần thiết. Nó không tự động có nghĩa trang không tồn tại trong RAM, cũng không đồng nghĩa phải đọc dữ liệu từ SSD.

## 3. TLB hoạt động trong đường truy cập bộ nhớ

Một luồng truy cập bộ nhớ khái quát:

1. CPU tạo địa chỉ ảo từ lệnh và trạng thái thanh ghi.
2. MMU tách VPN và offset, sau đó tra TLB.
3. Nếu TLB hit, MMU lấy PFN và kiểm tra quyền truy cập.
4. Nếu TLB miss, hệ thống thực hiện page-table walk hoặc cơ chế xử lý TLB miss của kiến trúc.
5. Nếu tìm thấy ánh xạ hợp lệ, TLB được cập nhật và truy cập bộ nhớ tiếp tục.
6. Nếu ánh xạ không hợp lệ hoặc quyền truy cập bị vi phạm, CPU phát sinh page fault/exception để kernel xử lý.
7. Khi có địa chỉ vật lý hợp lệ, hệ thống tiếp tục truy cập cache hoặc RAM.

```mermaid
flowchart TD
    A[CPU tạo địa chỉ ảo] --> B[MMU tra TLB]
    B -->|Hit| C[Kiểm tra quyền và lấy PFN]
    B -->|Miss| D[Tra cứu bảng trang]
    D -->|Ánh xạ hợp lệ| E[Cập nhật TLB]
    E --> C
    D -->|Không hiện diện hoặc vi phạm quyền| F[Page fault / exception]
    C -->|Quyền hợp lệ| J[Truy cập cache hoặc RAM]
    C -->|Vi phạm quyền| F
    F --> G[Kernel xử lý]
    G -->|Khôi phục được| H[Thử lại lệnh]
    G -->|Không thể khôi phục| I[Báo lỗi / kết thúc tiến trình]
```

Các bước cụ thể phụ thuộc kiến trúc CPU. Một số kiến trúc dùng phần cứng tự đi qua bảng trang (*hardware page-table walker*); một số kiến trúc hoặc cấu hình có thể dùng phần mềm xử lý TLB miss. Sơ đồ mô tả ý tưởng chung.

## 4. TLB miss khác page fault như thế nào?

Đây là hai sự kiện thường bị nhầm lẫn:

| Sự kiện | Ý nghĩa | Hành động thường gặp |
|---|---|---|
| TLB hit | Tìm thấy ánh xạ hợp lệ trong TLB | Dùng PFN trong TLB để tiếp tục truy cập |
| TLB miss | Không tìm thấy ánh xạ trong TLB | Tra cứu bảng trang; nếu ánh xạ hợp lệ thì nạp vào TLB |
| Page fault | Truy cập cần xử lý bởi kernel do trang chưa hiện diện, quyền không phù hợp hoặc điều kiện kiến trúc khác | Kernel có thể nạp trang, xử lý copy-on-write, báo lỗi hoặc từ chối truy cập |

Một TLB miss có thể được giải quyết hoàn toàn bằng page-table walk mà không tạo page fault. Ngược lại, page fault xảy ra khi việc dịch hoặc kiểm tra quyền cho thấy cần kernel can thiệp.

### Minor và major page fault

Trên các hệ điều hành như Linux, page fault có thể được xử lý mà không cần đọc dữ liệu từ thiết bị lưu trữ, ví dụ trang đã có trong page cache, cấp phát trang zero-fill hoặc copy-on-write. Đây thường được gọi là **minor page fault**.

Nếu xử lý page fault cần chờ đọc dữ liệu từ thiết bị lưu trữ, ví dụ nạp một trang từ file hoặc swap, nó có thể được tính là **major page fault**. Major fault thường tốn thời gian lớn hơn vì có I/O, nhưng định nghĩa và cách đếm cụ thể phụ thuộc hệ điều hành.

Do đó:

- TLB miss không đồng nghĩa page fault.
- Page fault không phải lúc nào cũng cần đọc đĩa.
- TLB miss và page fault đều khác cache miss của dữ liệu.

Phân biệt ba loại sự kiện này rất quan trọng khi phân tích hiệu năng. Một chương trình có nhiều TLB miss có thể chậm do page-table walk dù dữ liệu vẫn nằm trong RAM; một chương trình có major page fault có thể chậm chủ yếu do I/O lưu trữ.

## 5. Page-table walk và chi phí của TLB miss

Khi TLB miss, phần cứng cần tìm mục bảng trang tương ứng. Với bảng trang nhiều cấp, một lần dịch có thể cần đọc nhiều mục bảng trang theo từng cấp. Ví dụ, một kiến trúc dùng bảng trang bốn cấp có thể cần tra các mục ở bốn cấp trước khi lấy được số khung trang cuối cùng.

Các mục bảng trang thường nằm trong bộ nhớ chính nhưng bản thân chúng cũng có thể được cache. CPU có thể có page-walk cache hoặc tận dụng cache thông thường để giữ các mục bảng trang đã truy cập. Vì vậy, không phải TLB miss nào cũng tạo đúng một số lần đọc RAM cố định.

Chi phí một TLB miss phụ thuộc vào:

- Số cấp bảng trang và cấu trúc page-table walk của kiến trúc.
- Các mục bảng trang có trong cache hay không.
- Số lượng page walker và khả năng xử lý nhiều miss song song.
- Áp lực trên TLB, page-walk cache và cache dữ liệu.
- Loại trang và trạng thái ánh xạ.
- Có phát sinh page fault hay không.

Nếu page-table walk hoàn tất nhanh, chi phí miss có thể tương đối nhỏ. Nếu các mục bảng trang đều gây cache miss, một lần dịch có thể cần nhiều truy cập bộ nhớ, làm CPU phải chờ lâu hơn đáng kể.

## 6. TLB reach và working set

**TLB reach** là lượng không gian địa chỉ có thể được bao phủ bởi các mục TLB trong một cấu hình đơn giản. Nếu TLB có \(E\) mục và mỗi mục ánh xạ một trang kích thước \(P\), reach lý thuyết là:

\[
TLB\ reach = E \times P
\]

Ví dụ, một TLB có 64 mục ánh xạ trang 4 KiB:

\[
64 \times 4\ KiB = 256\ KiB
\]

Trong trường hợp lý tưởng, 64 mục đó có thể bao phủ 256 KiB không gian địa chỉ. Nếu chương trình thường xuyên truy cập một working set lớn hơn nhiều và thiếu locality, TLB có thể phải thay thế mục liên tục, làm tỷ lệ miss tăng.

TLB reach thực tế phức tạp hơn công thức đơn giản vì:

- CPU có thể có nhiều cấp TLB với dung lượng và độ trễ khác nhau.
- Instruction TLB và data TLB có thể tách riêng.
- Các mục có thể ánh xạ nhiều kích thước trang khác nhau.
- TLB có thể có associativity và chính sách thay thế; xung đột ánh xạ làm miss xảy ra dù tổng working set chưa vượt dung lượng danh nghĩa.
- ASID/PCID và các thuộc tính khác ảnh hưởng đến cách các mục cùng tồn tại.

Vì vậy, reach là công cụ tư duy để hiểu mức bao phủ, không phải bảo đảm rằng mọi truy cập trong vùng đó đều hit.

### Ví dụ về locality

Một chương trình duyệt tuần tự mảng lớn có thể truy cập nhiều byte trên cùng một trang trước khi chuyển sang trang tiếp theo. Trong khi đó, một chương trình truy cập ngẫu nhiên một phần tử ở mỗi trang có thể tạo áp lực TLB cao hơn dù số byte dữ liệu thực sự đọc không lớn.

Ví dụ với trang 4 KiB:

- Duyệt tuần tự 4 KiB dữ liệu thường chỉ cần một lần dịch cho trang đó rồi nhiều lần truy cập byte/word trong cùng trang.
- Truy cập ngẫu nhiên một địa chỉ ở mỗi trang trong hàng nghìn trang có thể làm working set dịch vượt TLB reach và gây nhiều TLB miss.

Do đó, locality theo trang quan trọng bên cạnh locality theo cache line.

## 7. Kích thước trang ảnh hưởng TLB như thế nào?

Kích thước trang lớn giúp một TLB entry bao phủ nhiều byte hơn. Ví dụ, một entry ánh xạ trang 2 MiB có reach lớn gấp 512 lần một entry ánh xạ trang 4 KiB:

\[
\frac{2\ MiB}{4\ KiB} = 512
\]

Trang lớn có thể giảm số mục TLB cần thiết cho một working set lớn, giảm số lần page-table walk và giảm kích thước bảng trang. Trên một số workload, huge pages có thể cải thiện hiệu năng rõ rệt.

Tuy nhiên, trang lớn có các đánh đổi:

- Có thể gây lãng phí bộ nhớ nếu ứng dụng chỉ dùng một phần nhỏ của trang.
- Cấp phát vùng vật lý liên tục lớn có thể khó hơn khi RAM bị phân mảnh.
- Thay đổi quyền hoặc chia sẻ một phần vùng nhớ có thể cần quản lý cẩn thận hơn.
- Không phải mọi workload đều có locality phù hợp để hưởng lợi.
- Việc dùng huge pages có thể ảnh hưởng đến reclaim, NUMA placement và hành vi hệ thống.

Hệ điều hành có thể hỗ trợ huge pages tĩnh hoặc Transparent Huge Pages (THP), tùy nền tảng và cấu hình. Không nên bật trang lớn chỉ vì muốn giảm TLB miss; cần đo trên workload thực tế.

## 8. Chuyển ngữ cảnh và không gian địa chỉ

**Context switch** là việc scheduler chuyển CPU từ một luồng đang chạy sang luồng khác. Kernel phải lưu trạng thái cần thiết của luồng cũ và khôi phục trạng thái của luồng mới. Một chuyển ngữ cảnh có thể xảy ra giữa hai luồng cùng tiến trình hoặc giữa hai tiến trình khác nhau.

Điểm quan trọng đối với TLB là: **chuyển ngữ cảnh có đổi không gian địa chỉ hay không?**

### Chuyển giữa hai luồng cùng tiến trình

Các luồng thuộc cùng một tiến trình thường chia sẻ không gian địa chỉ ảo. Khi scheduler chuyển từ thread A sang thread B trong cùng tiến trình, page table gốc có thể vẫn giữ nguyên. Vì vậy, các mục TLB của không gian địa chỉ đó vẫn có thể sử dụng được.

Chuyển luồng vẫn có chi phí như lưu/khôi phục thanh ghi, scheduler, thay đổi cache working set và các cấu trúc vi kiến trúc khác. Nhưng nó thường không cần làm mất toàn bộ các phép ánh xạ TLB của tiến trình.

### Chuyển giữa hai tiến trình

Hai tiến trình thường có không gian địa chỉ riêng và bảng trang riêng. Khi chuyển từ tiến trình A sang tiến trình B, kernel cần thiết lập ngữ cảnh bộ nhớ phù hợp, chẳng hạn cập nhật thanh ghi gốc bảng trang hoặc trạng thái MMU. Nếu TLB không phân biệt được các không gian địa chỉ, những mục của A không thể được dùng nhầm cho B; hệ thống có thể phải invalidation/flush các mục liên quan.

Nếu phải xóa nhiều mục TLB, lần truy cập bộ nhớ đầu tiên sau chuyển tiến trình có thể gặp nhiều miss hơn. Khi đó CPU phải thực hiện page-table walk để nạp lại mục cần thiết. Hiện tượng này đôi khi được gọi là **TLB coldness** sau context switch.

```mermaid
flowchart TD
    A[Thread A đang chạy trong Process P] --> B{Scheduler chuyển sang?}
    B -->|Thread B cùng Process P| C[Cùng không gian địa chỉ]
    C --> D[Thường có thể giữ lại TLB entries]
    B -->|Thread C thuộc Process Q| E[Không gian địa chỉ khác]
    E --> F[Đổi page-table context]
    F --> G[Flush/invalidate hoặc dùng ASID/PCID]
    G --> H[TLB miss có thể tăng khi truy cập lại]
```

Không nên kết luận rằng mọi process switch đều xóa toàn bộ TLB. Hành vi phụ thuộc kiến trúc, cơ chế định danh không gian địa chỉ, chính sách kernel và các biện pháp bảo mật đang bật.

## 9. ASID và PCID: giữ mục TLB qua chuyển ngữ cảnh

Một cách tránh phải xóa toàn bộ TLB mỗi khi đổi tiến trình là gắn **định danh không gian địa chỉ** vào các mục TLB.

- **ASID** (*Address Space Identifier*) là tên gọi phổ biến cho định danh không gian địa chỉ trên nhiều kiến trúc, chẳng hạn ARM.
- **PCID** (*Process-Context Identifier*) là cơ chế tương ứng trên một số bộ xử lý x86 hỗ trợ tính năng này.

Khi TLB entry mang ASID/PCID, phần cứng có thể phân biệt cùng một VPN thuộc các không gian địa chỉ khác nhau. Khi chuyển từ tiến trình A sang B, CPU thay đổi định danh hiện hành; các mục của A có thể vẫn nằm trong TLB nhưng không được dùng cho B. Nếu quay lại A và các mục chưa bị thay thế hoặc invalidation, chúng có thể được tái sử dụng.

Lợi ích:

- Giảm nhu cầu flush toàn bộ TLB khi chuyển giữa các tiến trình.
- Giữ lại phép dịch hữu ích khi một tiến trình được chạy lại.
- Giảm TLB miss và chi phí page-table walk sau một số lần context switch.

ASID/PCID có không gian định danh hữu hạn. Khi hệ thống cần tái sử dụng một ID, kernel phải bảo đảm các mục cũ mang ID đó không bị hiểu nhầm là ánh xạ mới. Điều này có thể cần flush hoặc invalidation có chọn lọc.

ASID/PCID không loại bỏ mọi TLB miss. Mục có thể bị thay thế do dung lượng hạn chế, mapping có thể thay đổi, và TLB vẫn có thể lạnh khi luồng chạy trên một lõi khác có TLB riêng.

## 10. TLB invalidation và TLB shootdown

TLB cache các ánh xạ nên khi bảng trang thay đổi, mục TLB cũ có thể trở nên không còn đúng. Ví dụ:

- Kernel unmap một vùng địa chỉ.
- Một trang được chuyển sang khung vật lý khác.
- Quyền truy cập của trang thay đổi từ ghi được sang chỉ đọc.
- Copy-on-write thay đổi ánh xạ sau một lần ghi.
- Một tiến trình giải phóng vùng nhớ hoặc thay đổi mapping file.

Kernel phải bảo đảm CPU không tiếp tục dùng ánh xạ cũ sau khi thay đổi có hiệu lực. Nó có thể phát lệnh invalidation cục bộ hoặc theo phạm vi phù hợp.

### Vì sao cần shootdown trên nhiều lõi?

Các luồng của một tiến trình có thể chạy đồng thời trên nhiều CPU core, và các lõi có thể giữ bản sao TLB của cùng một không gian địa chỉ. Nếu một lõi thay đổi page table nhưng lõi khác vẫn giữ mục cũ, lõi kia có thể truy cập sai khung trang hoặc dùng quyền cũ.

**TLB shootdown** là quá trình phối hợp để các lõi liên quan invalidation những mục TLB đã lỗi thời. Kernel có thể gửi inter-processor interrupt (IPI) hoặc dùng cơ chế đồng bộ tương ứng để yêu cầu lõi khác xóa mục cần thiết và xác nhận hoàn tất.

Shootdown có chi phí do giao tiếp giữa các lõi, đồng bộ và chờ xác nhận. Vì vậy, thay đổi mapping trên nhiều lõi có thể tốn thời gian hơn chỉ cập nhật một mục bảng trang. Kernel thường tìm cách giới hạn phạm vi invalidation và tránh thay đổi mapping không cần thiết.

## 11. Context switch còn ảnh hưởng đến những gì?

TLB là một phần của chi phí chuyển ngữ cảnh. Các tác động khác có thể gồm:

- **Thanh ghi CPU:** lưu trạng thái luồng cũ và khôi phục trạng thái luồng mới.
- **Cache dữ liệu và lệnh:** working set mới có thể không nằm trong cache, làm tăng cache miss.
- **Branch predictor:** lịch sử nhánh của workload trước có thể ít hữu ích cho workload mới; mức độ chia sẻ và cách xử lý phụ thuộc CPU.
- **TLB:** các mục phù hợp có thể bị giữ lại, thay thế hoặc invalidation tùy việc đổi không gian địa chỉ và cơ chế tagging.
- **Scheduler và kernel bookkeeping:** cập nhật trạng thái luồng, hàng đợi chạy, timer và accounting.
- **NUMA locality:** luồng có thể được chạy trên node khác với nơi dữ liệu được cấp phát, làm tăng độ trễ truy cập bộ nhớ.

Do đó, một context switch không có chi phí cố định. Chuyển giữa hai luồng cùng tiến trình có thể khác đáng kể so với chuyển giữa hai tiến trình có working set lớn và bảng trang khác nhau. Chi phí cũng thay đổi theo cache warmth, CPU, kernel và workload.

## 12. Ví dụ phân tích tác động của TLB

Giả sử một chương trình truy cập ngẫu nhiên một phần tử ở mỗi trang 4 KiB trong vùng nhớ 64 MiB. Số trang của vùng nhớ là:

\[
\frac{64\ MiB}{4\ KiB} = 16.384\ trang
\]

Giả sử TLB data có 1.024 mục ánh xạ trang 4 KiB. TLB reach danh nghĩa là:

\[
1.024 \times 4\ KiB = 4\ MiB
\]

Working set gồm 16.384 trang lớn hơn nhiều so với reach 4 MiB. Nếu truy cập ngẫu nhiên và ít tái sử dụng trang trước khi mục bị thay thế, chương trình có thể gặp tỷ lệ TLB miss cao.

Nếu cùng dữ liệu được truy cập tuần tự, mỗi lần nạp một cache line có thể tận dụng nhiều byte trong cùng trang trước khi chuyển sang trang kế tiếp. Số lần dịch cần thiết trên mỗi byte hữu ích có thể thấp hơn. Nếu nền tảng hỗ trợ trang 2 MiB và ứng dụng có thể dùng chúng hiệu quả, số trang logic cho 64 MiB chỉ còn 32 trang; áp lực TLB có thể giảm đáng kể.

Đây là ví dụ định tính. Kết quả thực tế phụ thuộc số cấp TLB, associativity, page size, pattern truy cập, prefetch, cache và cách kernel cấp phát trang.

## 13. Quan sát và đo TLB trên Linux

Có thể kết hợp bộ đếm phần cứng, bộ đếm kernel và thông tin tiến trình để điều tra.

### Xem kích thước trang cơ bản

```bash
getconf PAGESIZE
```

Lệnh trả về kích thước trang cơ bản mà tiến trình sử dụng theo môi trường. Hệ thống có thể hỗ trợ thêm huge pages với kích thước khác.

### Xem thống kê hiệu năng

Trên Linux, `perf stat` có thể đo context switch, page fault và một số sự kiện TLB nếu CPU/kernel hỗ trợ:

```bash
perf stat -e context-switches,page-faults,dTLB-load-misses,iTLB-load-misses ./program
```

Tên event và khả năng hỗ trợ phụ thuộc CPU, kernel và phiên bản `perf`. Nếu event không tồn tại, dùng `perf list` để xem các sự kiện khả dụng. Một số CPU cung cấp event riêng cho page walk hoặc TLB miss theo cấp.

Khi phân tích kết quả:

- Nhiều `context-switches` có thể phản ánh scheduler hoạt động nhiều, nhưng không tự chứng minh TLB là bottleneck.
- Nhiều `dTLB-load-misses` gợi ý áp lực dịch địa chỉ dữ liệu; cần so với tổng load và thời gian chạy.
- `page-faults` bao gồm các loại fault khác nhau; không phải mọi fault đều gây I/O.
- TLB miss cao nhưng latency thấp có thể được che giấu bởi page walker song song hoặc locality khác.
- Một workload có thể chậm do cache miss, NUMA hoặc I/O dù TLB miss không cao.

Nên đo nhiều lần với workload giống nhau, có warm-up, và thay đổi một yếu tố tại một thời điểm. Công cụ profiling có overhead; cần tách phép đo chẩn đoán khỏi phép đo hiệu năng cuối cùng khi cần độ chính xác cao.

## 14. Các cách giảm áp lực TLB

Không phải lúc nào cũng cần tối ưu TLB. Nếu profiling cho thấy TLB miss có ảnh hưởng đáng kể, có thể cân nhắc:

1. **Tăng locality theo trang:** tổ chức dữ liệu để các lần truy cập gần nhau dùng chung trang trước khi chuyển sang trang khác.
2. **Giảm pointer chasing ngẫu nhiên:** dùng cấu trúc dữ liệu liên tục hoặc bố trí theo cụm nếu phù hợp với thuật toán.
3. **Dùng huge pages có chọn lọc:** tăng TLB reach cho vùng dữ liệu lớn, ổn định và được truy cập thường xuyên.
4. **Giảm số không gian địa chỉ thay đổi liên tục:** tránh tạo quá nhiều tiến trình ngắn hạn nếu workload có thể dùng mô hình luồng phù hợp, nhưng vẫn phải cân nhắc cô lập và độ tin cậy.
5. **Giữ locality CPU/NUMA:** hạn chế di chuyển luồng và dữ liệu không cần thiết giữa các node khi điều đó làm tăng chi phí dịch địa chỉ và truy cập bộ nhớ.
6. **Tránh invalidation quá rộng:** thiết kế và sử dụng mapping phù hợp để giảm thay đổi page table không cần thiết.

Các cách này có đánh đổi. Cấu trúc dữ liệu liên tục có thể không phù hợp mọi thuật toán; huge pages có thể gây lãng phí RAM; giảm số tiến trình có thể làm thay đổi mô hình cách ly. Hãy xác định bottleneck trước khi điều chỉnh.

## 15. Những nhầm lẫn thường gặp

**Cho rằng TLB lưu dữ liệu của chương trình.** TLB lưu phép dịch địa chỉ và quyền truy cập; dữ liệu được lưu trong cache hoặc RAM.

**Cho rằng TLB miss luôn tạo page fault.** Nếu bảng trang có ánh xạ hợp lệ, page-table walk có thể cập nhật TLB và tiếp tục mà không cần xử lý page fault.

**Cho rằng page fault luôn đọc đĩa.** Minor fault có thể được xử lý bằng dữ liệu đã có trong RAM hoặc thao tác ánh xạ; major fault mới thường cần I/O lưu trữ.

**Cho rằng context switch luôn flush toàn bộ TLB.** Chuyển giữa luồng cùng tiến trình thường giữ nguyên không gian địa chỉ; ASID/PCID còn cho phép giữ mục của nhiều tiến trình.

**Cho rằng ASID/PCID loại bỏ mọi TLB miss.** Mục vẫn có thể bị thay thế, invalidation hoặc không tồn tại trên lõi hiện tại.

**Cho rằng tăng page size luôn tăng hiệu năng.** Trang lớn có thể giảm TLB pressure nhưng có thể lãng phí bộ nhớ và làm thay đổi khả năng cấp phát/reclaim.

**Cho rằng nhiều context switch đồng nghĩa TLB là nguyên nhân chính.** Cần xem bộ đếm TLB miss, page fault, cache miss, thời gian scheduler và workload trước khi kết luận.

## 16. Quy trình phân tích TLB và chuyển ngữ cảnh

Khi một chương trình chậm sau chuyển tiến trình hoặc có nhiều TLB miss, hãy lần theo các bước:

1. **Xác định loại truy cập:** dữ liệu hay lệnh; vùng nhớ có locality theo trang hay truy cập ngẫu nhiên?
2. **Xác định page size:** trang cơ bản hay huge page; working set chiếm bao nhiêu trang?
3. **Đo TLB:** lấy số lần truy cập và miss nếu phần cứng cung cấp event phù hợp.
4. **Phân biệt fault:** kiểm tra page fault và phân loại minor/major nếu hệ điều hành cung cấp.
5. **Xem kiểu context switch:** chuyển giữa thread cùng tiến trình hay giữa các process có page table khác nhau?
6. **Kiểm tra tagging và invalidation:** kiến trúc có ASID/PCID không; có dấu hiệu TLB shootdown hoặc thay đổi mapping thường xuyên không?
7. **Đối chiếu các nguyên nhân khác:** cache miss, NUMA, scheduler, I/O và giới hạn CPU.
8. **Thử một thay đổi có kiểm soát:** cải thiện locality hoặc thử huge pages nếu phù hợp, sau đó đo lại cùng workload.

Phân tích theo trình tự này giúp tách chi phí dịch địa chỉ khỏi chi phí page fault, cache miss và scheduler. Một chương trình có thể gặp nhiều TLB miss nhưng vẫn chạy tốt nếu miss được xử lý nhanh và có thể chồng lấp; ngược lại, một số ít miss có page-table walk dài cũng có thể ảnh hưởng rõ đến latency.

## Ghi nhớ

TLB là bộ nhớ đệm phần cứng lưu các ánh xạ từ trang ảo sang khung trang vật lý cùng quyền truy cập. TLB hit giúp dịch nhanh; TLB miss cần page-table walk hoặc cơ chế xử lý tương ứng. TLB miss không đồng nghĩa page fault, và page fault không nhất thiết phải đọc đĩa. TLB reach phụ thuộc số mục và kích thước trang; locality theo trang và huge pages có thể ảnh hưởng đến tỷ lệ miss. Chuyển giữa các luồng cùng tiến trình thường giữ nguyên không gian địa chỉ, còn chuyển giữa các tiến trình có thể cần đổi ngữ cảnh bộ nhớ. ASID/PCID giúp giữ mục TLB của nhiều không gian địa chỉ; invalidation và shootdown bảo đảm các ánh xạ cũ không được dùng sau khi page table thay đổi. Khi chẩn đoán, cần đo TLB miss, page fault và context switch cùng các chỉ số cache, NUMA và I/O trước khi chọn cách tối ưu.
