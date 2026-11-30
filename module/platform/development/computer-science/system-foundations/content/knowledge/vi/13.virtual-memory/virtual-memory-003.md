# Bảng trang nhiều cấp và chi phí quản lý không gian địa chỉ

Mỗi tiến trình nhìn thấy một không gian địa chỉ ảo rộng và liên tục, nhưng RAM vật lý không nhất thiết có một vùng liên tục tương ứng. Hệ điều hành và phần cứng quản lý bộ nhớ phải ánh xạ từng trang ảo đến trang vật lý, kiểm soát quyền truy cập và xử lý trường hợp trang chưa có trong RAM.

Nếu dùng một bảng ánh xạ phẳng cho mọi trang có thể có trong không gian địa chỉ, riêng metadata ánh xạ đã có thể tiêu tốn lượng bộ nhớ rất lớn, kể cả khi tiến trình chỉ dùng một vài vùng nhỏ. **Bảng trang nhiều cấp (multi-level page table)** giải quyết vấn đề này bằng cách chia bảng ánh xạ thành nhiều tầng: chỉ những nhánh cần thiết mới phải cấp phát. Đổi lại, khi tra cứu một địa chỉ chưa có trong TLB, phần cứng có thể phải đi qua nhiều cấp bảng trang; hệ điều hành cũng phải quản lý việc cấp phát, thu hồi, bảo vệ và đồng bộ các cấu trúc này.

Bài học phân tích cách phân tách địa chỉ ảo qua các cấp bảng trang, vai trò của TLB và page walk, chi phí bộ nhớ và thời gian dịch địa chỉ, cùng những đánh đổi khi dùng huge pages hoặc thay đổi ánh xạ. Đây là một mắt xích quan trọng để hiểu hiệu năng CPU, bộ nhớ, tiến trình, ảo hóa và các hệ thống chạy nhiều ứng dụng đồng thời.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao hệ điều hành cần bảng trang để ánh xạ địa chỉ ảo sang địa chỉ vật lý.
2. Mô tả cách bảng trang nhiều cấp phân tách địa chỉ thành các chỉ số và offset.
3. Tính số bit chỉ số, số entry và dung lượng metadata trong một ví dụ kiến trúc cụ thể.
4. Phân biệt TLB miss với page fault và giải thích vai trò của page-table walk.
5. Phân tích chi phí bộ nhớ, độ trễ và công việc quản lý khi không gian địa chỉ lớn hoặc thưa.
6. Giải thích ảnh hưởng của context switch, TLB invalidation và thay đổi ánh xạ.
7. So sánh trang cơ sở với huge pages, nhận diện lợi ích và chi phí của từng lựa chọn.
8. Dùng công cụ Linux để quan sát mức sử dụng bộ nhớ và metadata bảng trang của tiến trình.

## 1. Vì sao cần bảng trang?

### 1.1. Địa chỉ ảo và địa chỉ vật lý

CPU thường phát sinh **địa chỉ ảo (virtual address)** khi thực hiện lệnh tải hoặc lưu dữ liệu. Địa chỉ này thuộc không gian địa chỉ của tiến trình đang chạy. Bộ quản lý bộ nhớ (MMU) phối hợp với hệ điều hành để dịch địa chỉ ảo thành **địa chỉ vật lý (physical address)** trong RAM.

Việc dịch địa chỉ cho phép:

- Mỗi tiến trình có không gian địa chỉ riêng, giúp cô lập bộ nhớ.
- Các vùng địa chỉ ảo liên tục có thể ánh xạ đến các trang vật lý nằm rải rác.
- Nhiều tiến trình có thể ánh xạ cùng một trang vật lý khi cần chia sẻ.
- Hệ điều hành có thể thay đổi vị trí trang, thu hồi trang hoặc đưa trang ra thiết bị lưu trữ mà không cần ứng dụng tự quản lý địa chỉ vật lý.
- Quyền đọc, ghi và thực thi được kiểm soát ở mức trang.

Không gian địa chỉ ảo là một mô hình logic. Một tiến trình có thể có vùng địa chỉ được dành trước nhưng chưa có trang vật lý tương ứng; trang có thể chỉ được cấp phát khi tiến trình thực sự truy cập.

### 1.2. Trang và offset

Bộ nhớ ảo thường được chia thành các **trang (page)** có kích thước cố định. RAM vật lý được chia thành các **khung trang (page frame)** có kích thước tương ứng.

Nếu kích thước trang là \(4\ \text{KiB} = 4096\) byte, số bit cần để xác định vị trí byte bên trong trang là:

\[
\log_2(4096)=12\ \text{bit}
\]

Vì vậy, địa chỉ ảo có thể được chia thành:

- **Virtual page number (VPN):** số hiệu trang ảo.
- **Page offset:** vị trí byte bên trong trang.

~~~text
Ví dụ địa chỉ ảo với trang 4 KiB:

┌───────────────────────────────┬────────────────┐
│ Virtual Page Number (VPN)     │ Page offset    │
│ các bit địa chỉ phía trên     │ 12 bit thấp    │
└───────────────────────────────┴────────────────┘
                                        0..4095
~~~

Bảng trang ánh xạ VPN sang số hiệu khung trang vật lý (PFN). Offset được giữ nguyên khi dịch:

\[
\text{Physical Address}
=
\text{PFN}\times\text{Page Size}+\text{Offset}
\]

Ví dụ, nếu trang ảo được ánh xạ tới khung vật lý số 0x12345 và offset là 0x078, địa chỉ vật lý được ghép từ số hiệu khung và offset theo kích thước trang. Phần cứng thực hiện phép dịch theo định dạng bảng trang của kiến trúc.

### 1.3. Page table entry (PTE)

Mỗi mục trong bảng trang gọi là **page table entry (PTE)**. Một PTE thường chứa:

- Số hiệu khung trang vật lý hoặc địa chỉ của bảng trang cấp dưới.
- Bit present/valid cho biết mục có ánh xạ hợp lệ hay không.
- Quyền đọc/ghi/thực thi hoặc các cờ bảo vệ tương ứng.
- Bit user/supervisor để phân biệt quyền truy cập user và kernel.
- Bit NX (no-execute) trên kiến trúc hỗ trợ để cấm thực thi trang dữ liệu.
- Bit accessed và dirty hoặc thông tin trạng thái tương đương.
- Một số bit dành cho phần mềm hoặc tính năng riêng của kiến trúc.

Định dạng PTE, số bit và ý nghĩa của cờ phụ thuộc kiến trúc CPU. Hệ điều hành sử dụng các bit này để thực hiện bảo vệ bộ nhớ, demand paging, copy-on-write và quản lý trạng thái trang.

## 2. Bảng trang một cấp và giới hạn của nó

### 2.1. Bảng trang phẳng

Cách đơn giản nhất là có một bảng gồm một entry cho mỗi trang ảo có thể biểu diễn. CPU dùng VPN làm chỉ số trực tiếp vào bảng.

Nếu không gian địa chỉ ảo có \(V\) bit và kích thước trang là \(2^p\) byte, số trang ảo có thể có là:

\[
N_{\text{pages}}=2^{V-p}
\]

Nếu mỗi PTE chiếm \(E\) byte, dung lượng bảng trang phẳng là:

\[
M_{\text{page table}}=2^{V-p}\times E
\]

### 2.2. Ví dụ: không gian địa chỉ ảo 48 bit

Giả sử:

- Địa chỉ ảo có 48 bit.
- Kích thước trang là 4 KiB, tương ứng offset 12 bit.
- Mỗi PTE có kích thước 8 byte.

Số bit VPN:

\[
48-12=36\ \text{bit}
\]

Số trang ảo có thể có:

\[
2^{36}=68.719.476.736\ \text{trang}
\]

Dung lượng bảng phẳng:

\[
2^{36}\times 8 = 2^{39}\ \text{byte}=512\ \text{GiB}
\]

Phép tính này giả định một không gian địa chỉ ảo đầy đủ 48 bit, tức có đủ \(2^{48}\) địa chỉ có thể ánh xạ. Trên x86-64 dùng bốn cấp paging, địa chỉ 48 bit là địa chỉ canonical: chúng nằm trong hai nửa thấp và cao, giữa hai nửa có khoảng địa chỉ không canonical; hệ điều hành thường dành nửa thấp cho user space. Vì vậy, con số 512 GiB là ví dụ lý thuyết cho bảng phẳng bao phủ toàn bộ dải 48 bit, không phải lượng bảng trang mà một tiến trình Linux thông thường thực sự cấp phát. Bảng trang nhiều cấp cũng chỉ cấp các nhánh cần thiết, nên metadata thực tế nhỏ hơn rất nhiều.

Một bảng như vậy là quá lớn nếu phải cấp phát đầy đủ cho mỗi tiến trình, trong khi một ứng dụng thông thường chỉ sử dụng một phần rất nhỏ không gian địa chỉ.

### 2.3. Không gian địa chỉ thường thưa

Một tiến trình có thể có:

- Vùng mã chương trình ở một khoảng địa chỉ.
- Heap ở một khoảng khác.
- Stack gần phía cao của không gian địa chỉ.
- Các thư viện chia sẻ được ánh xạ ở những vị trí riêng.
- Vùng mmap cho tệp, bộ nhớ chia sẻ hoặc vùng dành trước.
- Các khoảng trống lớn giữa các vùng.

Các vùng trống này không cần PTE ánh xạ tới trang vật lý. Nếu bảng trang phẳng vẫn cấp phát entry cho mọi trang có thể có, phần lớn metadata sẽ bị lãng phí.

Đây là động lực chính của bảng trang nhiều cấp: **chỉ tạo các bảng cấp thấp cho những vùng địa chỉ thực sự cần ánh xạ**.

## 3. Bảng trang nhiều cấp hoạt động ra sao?

### 3.1. Ý tưởng phân cấp

Thay vì một bảng lớn, hệ thống chia chỉ số VPN thành nhiều phần. Cấp trên trỏ đến các bảng cấp dưới; bảng cấp thấp nhất chứa ánh xạ đến khung trang vật lý.

~~~text
Địa chỉ ảo
    │
    ▼
┌───────────────────┐
│ Bảng trang cấp 1  │
└─────────┬─────────┘
          │ chọn nhánh
          ▼
┌───────────────────┐
│ Bảng trang cấp 2  │
└─────────┬─────────┘
          │ chọn nhánh
          ▼
┌───────────────────┐
│ Bảng trang cấp 3  │
└─────────┬─────────┘
          │ chọn nhánh
          ▼
┌───────────────────┐
│ Bảng trang cấp 4  │
└─────────┬─────────┘
          │ PTE
          ▼
     Khung trang vật lý
          │
          ▼
      Byte trong trang
~~~

Mỗi cấp dùng một phần bit địa chỉ để chọn entry tương ứng. Entry ở cấp trên có thể trỏ đến bảng cấp dưới; entry ở cấp cuối có thể chứa số hiệu khung trang vật lý và cờ bảo vệ.

Nếu một vùng địa chỉ chưa được sử dụng, hệ điều hành có thể không cấp phát các bảng cấp dưới cho vùng đó. Nhờ vậy, metadata tăng theo các vùng đã ánh xạ thay vì toàn bộ không gian địa chỉ tiềm năng.

### 3.2. Ví dụ x86-64 với bốn cấp

Trên x86-64 với chế độ phân trang bốn cấp và địa chỉ ảo canonical 48 bit, địa chỉ ảo được chia như sau khi dùng trang cơ sở 4 KiB:

| Trường | Bit | Số bit | Vai trò |
| --- | --- | ---: | --- |
| PML4 index | 47–39 | 9 | Chọn entry trong bảng cấp 4 |
| PDPT index | 38–30 | 9 | Chọn entry trong Page Directory Pointer Table |
| PD index | 29–21 | 9 | Chọn entry trong Page Directory |
| PT index | 20–12 | 9 | Chọn entry trong Page Table |
| Page offset | 11–0 | 12 | Chọn byte trong trang 4 KiB |

~~~text
Địa chỉ ảo 48 bit (4-level paging, trang 4 KiB)

  47       39 38       30 29       21 20       12 11        0
┌────────────┬────────────┬────────────┬────────────┬──────────┐
│ PML4 index │ PDPT index │  PD index  │  PT index  │  Offset  │
│   9 bit    │   9 bit    │   9 bit    │   9 bit    │  12 bit  │
└────────────┴────────────┴────────────┴────────────┴──────────┘
~~~

Mỗi bảng có 512 entry vì:

\[
2^9=512
\]

Nếu mỗi entry dài 8 byte, kích thước một bảng là:

\[
512\times 8=4096\ \text{byte}=4\ \text{KiB}
\]

Như vậy, mỗi bảng trang vừa đúng một trang 4 KiB trong ví dụ này. Một entry ở PML4 trỏ đến bảng PDPT; entry PDPT trỏ đến bảng PD; entry PD trỏ đến bảng PT; entry PT ánh xạ trang ảo sang khung vật lý.

Tên gọi và số cấp phụ thuộc chế độ paging. Kiến trúc x86-64 có thể hỗ trợ năm cấp (LA57) để mở rộng không gian địa chỉ ảo; các kiến trúc ARM, RISC-V và các chế độ khác có cách chia bit, số cấp và kích thước trang riêng.

### 3.3. Tra cứu một địa chỉ

Giả sử CPU truy cập một địa chỉ ảo VA. Với bốn cấp trên x86-64:

1. Dùng PML4 index để chọn entry từ bảng gốc.
2. Đọc địa chỉ bảng PDPT từ entry cấp 1.
3. Dùng PDPT index để chọn entry cấp 2.
4. Tiếp tục tới PD và PT.
5. Entry cuối cung cấp số hiệu khung vật lý cùng cờ quyền.
6. Ghép PFN với page offset để tạo địa chỉ vật lý.

~~~mermaid
flowchart TD
    A["Virtual address"] --> B["PML4 index"]
    B --> C["PDPT entry"]
    C --> D["PD index"]
    D --> E["PD entry"]
    E --> F["PT index"]
    F --> G["PTE: PFN + flags"]
    G --> H["PFN + offset = physical address"]
~~~

Phần cứng thường có page-table walker để thực hiện quá trình đọc các entry này khi cần. Các entry có thể được cache trong những cấu trúc chuyên biệt, nên một lần dịch không nhất thiết phải đọc RAM vật lý ở mọi cấp.

### 3.4. Trang lớn có thể kết thúc page walk sớm

Trong một số kiến trúc, entry ở cấp cao hơn có thể ánh xạ trực tiếp một trang lớn thay vì trỏ đến bảng cấp dưới. Ví dụ trên x86-64:

- Entry ở cấp PD có thể ánh xạ trang 2 MiB.
- Entry ở cấp PDPT có thể ánh xạ trang 1 GiB nếu phần cứng và cấu hình hỗ trợ.

Khi gặp entry ánh xạ trang lớn, quá trình dịch kết thúc sớm hơn và offset có số bit lớn hơn. Đây là cơ sở phần cứng cho huge pages.

## 4. TLB và page-table walk

### 4.1. Vì sao cần TLB?

Nếu mỗi lần CPU truy cập dữ liệu đều phải đọc bốn cấp bảng trang, chi phí dịch địa chỉ sẽ rất lớn. **TLB (Translation Lookaside Buffer)** là cache chuyên lưu các ánh xạ gần đây từ địa chỉ ảo sang địa chỉ vật lý cùng thông tin quyền.

Luồng khái quát:

~~~text
CPU phát địa chỉ ảo
        │
        ▼
      TLB lookup
        │
   ┌────┴────┐
   │         │
 TLB hit   TLB miss
   │         │
   ▼         ▼
Lấy PFN   Page-table walk
từ TLB       │
   │         ▼
   │     Kiểm tra PTE
   │         │
   └────┬────┘
        ▼
Kiểm tra quyền và truy cập bộ nhớ
~~~

- **TLB hit:** tìm thấy ánh xạ phù hợp; CPU có thể dùng PFN mà không phải đi lại toàn bộ bảng trang.
- **TLB miss:** không có ánh xạ trong TLB; phần cứng hoặc phần mềm phải thực hiện page-table walk để tìm ánh xạ.
- **Page fault:** ngoại lệ xảy ra khi ánh xạ không hiện diện, quyền truy cập bị vi phạm hoặc cần xử lý đặc biệt. TLB miss không đồng nghĩa page fault.

### 4.2. TLB miss khác page fault

Đây là điểm cần phân biệt rõ:

| Sự kiện | Ý nghĩa | Hành động thường gặp |
| --- | --- | --- |
| **TLB hit** | TLB có ánh xạ và quyền phù hợp | Dùng kết quả dịch đã cache |
| **TLB miss, PTE hợp lệ** | Ánh xạ tồn tại nhưng chưa có trong TLB | Page-table walker đọc bảng trang, sau đó cập nhật TLB |
| **Page fault do trang chưa present** | Trang chưa có ánh xạ hiện diện trong RAM hoặc cần xử lý demand paging | Kernel cấp phát trang, đọc từ file/swap hoặc báo lỗi nếu không hợp lệ |
| **Page fault do vi phạm quyền** | Truy cập không được phép, ví dụ ghi vào trang chỉ đọc | Kernel có thể xử lý trường hợp hợp lệ như COW, hoặc kết thúc tiến trình nếu truy cập trái phép |

Trên Linux, page fault có thể được phân loại thành minor và major theo việc có cần I/O để đưa dữ liệu vào hay không. Minor fault thường được xử lý mà không phải đọc dữ liệu từ thiết bị lưu trữ; major fault cần I/O, chẳng hạn đọc trang file-backed hoặc swap. Cách phân loại cụ thể phụ thuộc hệ điều hành và ngữ cảnh.

Một TLB miss được xử lý thành công có thể rất rẻ so với major page fault. Không nên dùng số page fault như đại diện trực tiếp cho số TLB miss.

### 4.3. Chi phí page-table walk

Với bảng trang bốn cấp, một TLB miss có thể yêu cầu kiểm tra tối đa bốn cấp entry cho trang cơ sở, nếu không có cache cấu trúc bảng trang và không gặp ánh xạ trang lớn. Các lần đọc này có thể được hỗ trợ bởi cache CPU và page-walk cache.

Độ trễ thực tế phụ thuộc:

- Số cấp bảng trang.
- Entry có nằm trong cache hay không.
- Mức tải bộ nhớ và độ trễ RAM.
- Tỷ lệ TLB hit/miss.
- Kích thước trang và locality của workload.
- Hỗ trợ phần cứng như page-walk cache, nested translation và các tối ưu của CPU.

Do đó, không thể chỉ lấy số cấp rồi nhân với latency RAM để suy ra thời gian page walk thực tế. Đó chỉ là mô hình trên giấy khi bỏ qua cache và các cơ chế song song.

## 5. Chi phí bộ nhớ của bảng trang nhiều cấp

### 5.1. Bảng trang chỉ cấp phát cho nhánh được dùng

Với bảng trang phẳng, dung lượng metadata gắn với toàn bộ số trang ảo có thể biểu diễn. Với bảng nhiều cấp, một vùng địa chỉ thưa chỉ cần các bảng trên đường dẫn tới những vùng được ánh xạ.

Ví dụ tiến trình có ba vùng:

~~~text
Không gian địa chỉ ảo
┌────────────────────────────────────┐
│ Khoảng trống lớn                    │
├────────────────────────────────────┤
│ Stack: đã ánh xạ một số trang       │
├────────────────────────────────────┤
│ Khoảng trống lớn                    │
├────────────────────────────────────┤
│ Shared library: một số vùng        │
├────────────────────────────────────┤
│ Khoảng trống                        │
├────────────────────────────────────┤
│ Code + Data + Heap                  │
└────────────────────────────────────┘
~~~

Hệ điều hành có thể chỉ cấp phát các bảng PT cho những nhánh chứa code, data, heap, stack hoặc thư viện. Những vùng trống lớn không cần tạo hàng triệu PTE rỗng ở cấp cuối.

### 5.2. Tính số bảng trang trong một ví dụ

Với cấu hình minh họa x86-64 bốn cấp:

- Một bảng cấp có 512 entry.
- Mỗi entry trỏ tới tối đa 512 entry ở cấp tiếp theo.
- Một bảng PT ánh xạ 512 trang 4 KiB.
- Một bảng PT vì thế bao phủ \(512\times 4\ \text{KiB}=2\ \text{MiB}\) không gian ảo.

Giả sử một tiến trình ánh xạ liên tục 1 GiB bằng trang 4 KiB:

\[
\frac{1\ \text{GiB}}{4\ \text{KiB}} = 262.144\ \text{trang}
\]

Số bảng PT cần ở cấp cuối:

\[
\frac{262.144}{512}=512\ \text{bảng PT}
\]

Mỗi bảng PT có dung lượng 4 KiB:

\[
512\times 4\ \text{KiB}=2\ \text{MiB}
\]

Ngoài ra còn các bảng ở cấp cao hơn để trỏ tới 512 bảng PT đó. Với một vùng 1 GiB liên tục và căn chỉnh thuận lợi, phần metadata cấp cao chỉ thêm một số ít trang bảng, xấp xỉ vài KiB. Vì vậy, riêng các bảng PT cấp cuối đã chiếm khoảng 2 MiB cho vùng dữ liệu 1 GiB.

Đây là phép tính cho trường hợp 4 KiB pages, vùng liên tục và cách căn chỉnh thuận lợi; số bảng cấp cao thực tế phụ thuộc vị trí bắt đầu/kết thúc vùng và các vùng khác trong tiến trình.

### 5.3. Vùng địa chỉ thưa có thể tiết kiệm nhiều hơn

Giả sử tiến trình dành trước một vùng địa chỉ 1 TiB nhưng chỉ chạm một trang 4 KiB ở một số vị trí. Vùng địa chỉ ảo được dành trước không đồng nghĩa mọi trang đã được cấp RAM hoặc đã có PTE cấp cuối. Bảng trang nhiều cấp chỉ cần cấp các nhánh tương ứng với vùng thực sự được ánh xạ/commit theo semantics của hệ điều hành.

Tuy nhiên, nếu các trang đã dùng nằm rải rác qua rất nhiều vùng lớn khác nhau, hệ điều hành có thể phải tạo nhiều bảng trung gian dù số byte dữ liệu thực tế nhỏ. Vì vậy, **chi phí bảng trang phụ thuộc cả số trang và cách phân bố địa chỉ**, không chỉ tổng dung lượng dữ liệu.

### 5.4. Chi phí không chỉ là dung lượng PTE

Ngoài số byte bảng trang, hệ điều hành còn chịu chi phí:

- Cấp phát và giải phóng các trang chứa cấu trúc bảng.
- Khởi tạo hoặc sao chép các bảng khi tạo tiến trình.
- Cập nhật PTE khi mmap, munmap, page fault hoặc thay đổi quyền.
- Đồng bộ bảng trang giữa các CPU và xử lý TLB invalidation.
- Theo dõi trạng thái trang, reverse mapping và các metadata bộ nhớ khác.
- Đi qua nhiều cấp khi page walk không được TLB/cache hỗ trợ.

Bảng trang là một phần của chi phí quản lý bộ nhớ ảo; tổng metadata còn gồm cấu trúc quản lý vùng nhớ, frame allocator, reverse mapping, dữ liệu của allocator và thông tin của kernel.

## 6. Chi phí thời gian và TLB locality

### 6.1. TLB reach

**TLB reach** là tổng dung lượng bộ nhớ ảo mà TLB có thể bao phủ bằng các entry hiện có, với giả định kích thước trang tương ứng.

Nếu một TLB có 64 entry cho trang 4 KiB, dung lượng ánh xạ lý thuyết là:

\[
64\times 4\ \text{KiB}=256\ \text{KiB}
\]

Nếu workload thường xuyên truy cập một tập dữ liệu lớn hơn nhiều, các ánh xạ có thể bị thay thế liên tục, làm tăng TLB miss. TLB thực tế thường có nhiều cấp, nhiều loại entry và có thể tách instruction/data; số entry và chính sách thay thế phụ thuộc CPU.

### 6.2. Locality và working set

Một chương trình có **locality** tốt thường truy cập một tập trang nhỏ trong một khoảng thời gian, rồi chuyển sang tập khác. Nếu working set vừa với khả năng bao phủ của TLB, tỷ lệ TLB hit có thể cao.

Ví dụ duyệt một mảng liên tục thường có locality không gian tốt: nhiều phần tử liên tiếp nằm trong cùng trang hoặc các trang kế cận. Ngược lại, truy cập ngẫu nhiên vào hàng triệu đối tượng phân tán có thể khiến TLB miss tăng.

Điều này kết nối với kiến trúc bộ nhớ:

- Cache CPU lưu cache line chứa dữ liệu.
- TLB lưu ánh xạ trang.
- Page table giữ cấu trúc ánh xạ đầy đủ.
- RAM giữ trang vật lý.
- Thiết bị lưu trữ có thể giữ nội dung của trang chưa resident.

Cache hit không tự động bảo đảm TLB hit; một lần truy cập có thể cần dịch địa chỉ trước khi xác định cache line vật lý, tùy kiến trúc và loại cache.

### 6.3. Page-walk cache

Một số CPU có cache riêng cho các entry trung gian của bảng trang. Nếu nhiều địa chỉ dùng chung các nhánh cấp cao, các entry này có thể được tái sử dụng và giảm số lần phải truy cập bộ nhớ khi page walk.

Ví dụ, nhiều trang trong cùng một vùng 2 MiB dùng chung các entry PML4, PDPT và PD; chỉ PT index khác nhau. Các cấu trúc cache dịch địa chỉ có thể tận dụng tính chia sẻ đó. Cơ chế và tên gọi cụ thể tùy vi kiến trúc.

## 7. Context switch và thay đổi bảng trang

### 7.1. Chuyển giữa các tiến trình

Khi CPU chuyển từ tiến trình A sang tiến trình B, hệ điều hành phải khôi phục trạng thái thực thi và đảm bảo CPU dùng đúng không gian địa chỉ của B. Trên x86, thanh ghi CR3 liên quan đến địa chỉ gốc của cấu trúc bảng trang (và có thể chứa thông tin PCID tùy chế độ).

Nếu mỗi tiến trình có bảng trang riêng, việc chuyển đổi có thể yêu cầu thay đổi root page table. Điều này có thể ảnh hưởng TLB: các ánh xạ của tiến trình trước không được dùng nhầm cho tiến trình sau.

Một số CPU hỗ trợ **ASID (Address Space Identifier)** hoặc **PCID (Process-Context Identifier)** để gắn nhãn TLB entry theo không gian địa chỉ. Nhờ đó, một số lần chuyển tiến trình có thể giữ lại TLB entry hợp lệ thay vì xóa toàn bộ. Tuy nhiên, khi ánh xạ thay đổi hoặc trang bị thu hồi, hệ điều hành vẫn phải đảm bảo các entry cũ không được sử dụng sai.

### 7.2. TLB invalidation và shootdown

Khi kernel thay đổi một PTE, CPU khác có thể vẫn giữ ánh xạ cũ trong TLB. Nếu tiếp tục dùng entry đó, CPU có thể truy cập sai khung trang hoặc bỏ qua quyền mới.

Vì vậy, hệ điều hành phải **invalidate** các entry liên quan. Nếu nhiều lõi có thể đang dùng cùng không gian địa chỉ, kernel có thể phải gửi yêu cầu invalidation tới các lõi khác, thường được gọi là **TLB shootdown**.

Một lần thay đổi mapping có thể gồm:

1. Cập nhật PTE hoặc cấu trúc bảng trang.
2. Xác định CPU nào có thể giữ entry cũ.
3. Gửi yêu cầu invalidation hoặc dùng cơ chế đồng bộ phù hợp.
4. Đợi các CPU liên quan xác nhận khi cần.
5. Chỉ sau khi đảm bảo an toàn mới tái sử dụng trang vật lý hoặc tiếp tục thao tác phụ thuộc.

TLB shootdown có thể tốn chi phí do gửi thông điệp giữa các lõi và chờ đồng bộ. Vì vậy, các hệ thống có nhiều luồng và nhiều mapping thay đổi thường xuyên có thể chịu overhead đáng kể.

### 7.3. Tạo tiến trình và copy-on-write

Khi fork một tiến trình trên hệ Unix/Linux, kernel có thể tạo không gian địa chỉ con với ngữ nghĩa độc lập nhưng ban đầu chia sẻ các trang vật lý theo cơ chế copy-on-write. Kernel vẫn cần tạo hoặc điều chỉnh metadata bảng trang cho tiến trình con, đánh dấu quyền phù hợp và xử lý TLB khi cần.

COW tránh sao chép ngay toàn bộ dữ liệu, nhưng **không làm chi phí fork bằng không**. Tiến trình có nhiều vùng ánh xạ và nhiều PTE có thể cần nhiều công việc sao chép/cập nhật bảng trang. Khi một bên ghi, kernel xử lý page fault COW, cấp phát trang mới, sao chép nội dung và cập nhật ánh xạ.

Điều này giải thích vì sao fork một tiến trình có không gian địa chỉ lớn với nhiều mapping có thể tốn thời gian dù phần lớn trang dữ liệu chưa bị sao chép.

## 8. Huge pages: giảm chi phí bảng trang và TLB

### 8.1. Trang lớn là gì?

**Huge page** là trang có kích thước lớn hơn trang cơ sở. Trên x86-64 phổ biến, kích thước có thể gồm:

- Trang cơ sở 4 KiB.
- Trang lớn 2 MiB.
- Trang lớn 1 GiB nếu CPU và kernel hỗ trợ/cấu hình.

Tên gọi và kích thước hỗ trợ khác nhau theo kiến trúc.

Một trang 2 MiB chứa:

\[
\frac{2\ \text{MiB}}{4\ \text{KiB}}=512
\]

trang cơ sở. Một TLB entry cho 2 MiB có thể bao phủ lượng dữ liệu tương đương 512 entry 4 KiB, nếu cùng số entry và cấu hình hỗ trợ.

### 8.2. Lợi ích

Huge pages có thể:

- Giảm số PTE cần quản lý cho cùng dung lượng dữ liệu.
- Giảm số bảng trang cấp thấp cần cấp phát.
- Tăng TLB reach, giảm TLB miss.
- Giảm số bước/chi phí dịch địa chỉ trong workload phù hợp.
- Giảm một phần overhead quản lý mapping cho vùng dữ liệu lớn và liên tục.

Ví dụ ánh xạ 1 GiB:

| Cách ánh xạ | Số trang cần dùng |
| --- | ---: |
| 4 KiB pages | 262.144 |
| 2 MiB pages | 512 |
| 1 GiB page | 1 |

Bảng cho thấy số lượng mapping giảm mạnh. Trong thực tế, khả năng dùng trang 1 GiB phụ thuộc CPU, kernel, căn chỉnh địa chỉ và vùng RAM phù hợp.

### 8.3. Chi phí và đánh đổi

Huge pages không luôn tốt hơn:

- **Internal fragmentation:** ứng dụng chỉ dùng một phần trang lớn nhưng vẫn phải quản lý cả đơn vị lớn.
- **Yêu cầu căn chỉnh:** vùng ảo và vùng vật lý phải đáp ứng điều kiện căn chỉnh/kích thước.
- **Cấp phát liên tục:** trang lớn có thể cần vùng vật lý liên tục đủ lớn, khó cấp phát khi RAM phân mảnh.
- **Memory pressure:** giữ trang lớn có thể làm giảm linh hoạt trong thu hồi/cấp phát trang nhỏ.
- **COW và copy:** ghi vào một vùng huge page có thể dẫn tới sao chép hoặc tách mapping với chi phí lớn hơn, tùy kernel.
- **Quản trị:** cấu hình huge pages tĩnh có thể cần đặt trước dung lượng, làm RAM không sẵn sàng cho workload khác.

### 8.4. Transparent Huge Pages

Linux có cơ chế **Transparent Huge Pages (THP)** cho phép kernel tự động thử dùng trang lớn cho một số vùng mà ứng dụng không cần quản lý trực tiếp. Kernel có thể gộp trang cơ sở thành huge page hoặc tách huge page thành trang nhỏ khi cần.

THP giúp giảm công sức cấu hình nhưng không bảo đảm mọi vùng đều được ánh xạ bằng huge page. Kết quả phụ thuộc chính sách kernel, mức phân mảnh, workload, kích thước vùng và khả năng cấp phát. Một số workload nhạy với latency có thể cần đo kỹ vì việc compaction hoặc split/merge có thể tạo độ trễ đột biến.

## 9. Các loại page fault liên quan đến quản lý ánh xạ

Page fault là một ngoại lệ mà CPU phát ra khi thao tác bộ nhớ không thể hoàn tất theo mapping/quyền hiện tại. Kernel kiểm tra nguyên nhân và quyết định có thể xử lý hay phải báo lỗi.

| Trường hợp | Nguyên nhân | Hành động có thể xảy ra |
| --- | --- | --- |
| **Demand-zero fault** | Trang hợp lệ về logic nhưng chưa có trang vật lý | Cấp phát trang mới, thường khởi tạo bằng zero |
| **File-backed fault** | Trang của tệp chưa resident trong RAM | Đọc dữ liệu tệp vào page cache/trang tương ứng |
| **Swap-in fault** | Trang đã được đưa ra swap | Đọc trang từ swap vào RAM |
| **Copy-on-write fault** | Trang đang được chia sẻ chỉ đọc, tiến trình cần ghi | Cấp phát trang riêng, sao chép dữ liệu, cập nhật PTE |
| **Protection fault** | Truy cập vi phạm quyền | Gửi tín hiệu/lỗi cho tiến trình hoặc xử lý trường hợp đặc biệt hợp lệ |
| **Invalid address fault** | Địa chỉ không thuộc vùng hợp lệ của tiến trình | Thường báo lỗi truy cập bộ nhớ |

Không phải mọi page fault đều là lỗi chương trình. Demand paging và COW là cơ chế bình thường. Ngược lại, truy cập con trỏ sai hoặc ghi vào vùng chỉ đọc có thể dẫn đến lỗi như segmentation fault trên Linux.

### 9.1. Từ page fault đến thay đổi bảng trang

Ví dụ tiến trình lần đầu đọc một trang trong vùng file-backed:

1. CPU phát sinh địa chỉ ảo.
2. Page table cho biết trang chưa present.
3. CPU phát page fault và chuyển điều khiển sang kernel.
4. Kernel kiểm tra địa chỉ có thuộc vùng mapping hợp lệ không.
5. Nếu hợp lệ, kernel tìm hoặc nạp nội dung trang từ page cache/thiết bị lưu trữ.
6. Kernel cập nhật PTE để ánh xạ trang vật lý.
7. Lệnh gây fault được tiếp tục thực hiện.

Nếu địa chỉ không hợp lệ hoặc quyền bị vi phạm, kernel có thể gửi tín hiệu cho tiến trình thay vì khôi phục thực thi.

## 10. Quan sát chi phí bảng trang trên Linux

Các công cụ dưới đây giúp quan sát kích thước trang, không gian địa chỉ, bộ nhớ resident và metadata bảng trang. Kết quả phụ thuộc kernel, quyền truy cập và phiên bản.

~~~sh
# Kích thước trang cơ sở của hệ thống
getconf PAGE_SIZE

# PID của một tiến trình, ví dụ 1234
cat /proc/1234/status | grep -E 'VmSize|VmRSS|VmPTE|Threads'

# Thông tin chi tiết các vùng ánh xạ
cat /proc/1234/smaps_rollup

# Xem các vùng ánh xạ và quyền truy cập
cat /proc/1234/maps
~~~

Ý nghĩa một số trường trong /proc/PID/status:

- **VmSize:** tổng kích thước không gian địa chỉ ảo được báo cáo cho tiến trình.
- **VmRSS:** dung lượng trang đang resident trong RAM theo cách kernel báo cáo.
- **VmPTE:** dung lượng bộ nhớ dùng cho page table entries theo thống kê của kernel.
- **Threads:** số luồng của tiến trình.

Các giá trị này không hoàn toàn tương đương nhau. VmSize có thể lớn hơn nhiều VmRSS vì nhiều vùng địa chỉ chưa được resident. VmPTE cho thấy một phần metadata bảng trang, không phải toàn bộ overhead quản lý bộ nhớ.

### 10.1. Đọc kết quả cẩn thận

Nếu một tiến trình có VmSize rất lớn nhưng VmRSS nhỏ, điều đó không nhất thiết là lỗi: tiến trình có thể dành trước vùng địa chỉ lớn, ánh xạ tệp hoặc có vùng chưa được chạm tới.

Nếu VmPTE tăng mạnh khi workload chạm vào nhiều trang rải rác, đó có thể là dấu hiệu số bảng trang cần quản lý tăng. Tuy nhiên, cần xem kích thước mapping, phân bố địa chỉ, huge pages và các cấu trúc khác trước khi kết luận.

Không nên so VmPTE giữa hai kernel hoặc kiến trúc khác nhau mà không xét cách tính và cấu trúc bảng trang. Đây là chỉ số chẩn đoán, không phải thước đo trực tiếp hiệu năng.

## 11. Các yếu tố quyết định chi phí quản lý không gian địa chỉ

| Yếu tố | Tác động đến chi phí | Hướng phân tích |
| --- | --- | --- |
| **Kích thước không gian địa chỉ được ánh xạ** | Nhiều vùng mapping hơn có thể cần nhiều bảng trang hơn | Phân biệt vùng reserved với trang đã thực sự được ánh xạ/chạm tới |
| **Mức độ phân tán của mapping** | Nhiều nhánh địa chỉ xa nhau có thể cần thêm bảng trung gian | Xem số lượng và vị trí các vùng mapping |
| **Kích thước trang** | Trang nhỏ tăng số PTE; trang lớn giảm metadata nhưng tăng fragmentation | Đánh giá working set và kích thước dữ liệu |
| **TLB reach và locality** | Working set vượt khả năng bao phủ có thể tăng TLB miss | Đo TLB miss và kiểu truy cập |
| **Số luồng/lõi cùng dùng address space** | Mapping thay đổi có thể cần đồng bộ TLB trên nhiều lõi | Đo chi phí shootdown và tần suất thay đổi mapping |
| **Fork/COW** | Nhiều mapping có thể làm tăng chi phí metadata và xử lý COW | Xem tần suất fork, số trang ghi sau fork |
| **Huge pages** | Có thể giảm PTE/TLB miss nhưng tăng yêu cầu cấp phát và fragmentation | Đo cả throughput lẫn tail latency |
| **Ảo hóa** | Có thể thêm một lớp dịch địa chỉ khách–máy chủ | Xem EPT/NPT, nested TLB và cấu hình hypervisor |

### 11.1. Dịch địa chỉ trong máy ảo

Trong máy ảo, guest process dùng địa chỉ ảo của tiến trình; guest OS dịch sang địa chỉ vật lý guest. Hypervisor và phần cứng còn phải dịch địa chỉ vật lý guest sang địa chỉ vật lý host (machine physical address).

~~~text
Guest virtual address
        │
        ▼
Guest page tables
        │
        ▼
Guest physical address
        │
        ▼
Nested page tables (EPT/NPT)
        │
        ▼
Host machine physical address
~~~

Cơ chế như Intel EPT hoặc AMD NPT cho phép phần cứng hỗ trợ dịch hai tầng. Nếu không có cache phù hợp, một lần dịch có thể cần nhiều lần truy cập cấu trúc bảng trang hơn so với môi trường không ảo hóa. CPU hiện đại có TLB và các tối ưu cho nested translation để giảm chi phí; mức overhead phụ thuộc workload và phần cứng.

## 12. Quy trình phân tích một vấn đề hiệu năng liên quan bảng trang

Khi ứng dụng chậm hoặc sử dụng nhiều bộ nhớ, không nên mặc định nguyên nhân là bảng trang. Hãy đi theo các câu hỏi:

1. **Ứng dụng có thật sự dùng nhiều trang không?** Phân biệt VmSize, VmRSS, page cache và bộ nhớ được dành trước.
2. **Working set có locality tốt không?** Truy cập tuần tự hay ngẫu nhiên, tập trang có vượt TLB reach không?
3. **Có nhiều TLB miss không?** Dùng performance counter phù hợp nếu nền tảng hỗ trợ.
4. **Có page fault loại nào?** Minor, major, demand-zero, COW hay protection fault?
5. **Mapping thay đổi thường xuyên không?** mmap/munmap, fork, COW, cấp phát và thu hồi có thể làm tăng chi phí.
6. **Huge pages có phù hợp không?** Đánh giá mức tiết kiệm TLB/PTE so với fragmentation và latency do compaction.
7. **Có ảnh hưởng từ ảo hóa/NUMA không?** Nested translation và vị trí RAM có thể làm tăng chi phí truy cập.

Một phép đo tốt cần dùng workload đại diện, lặp lại đủ lần và xem phân vị latency. Tối ưu một con số như TLB miss mà không kiểm tra thời gian ứng dụng có thể không tạo ra lợi ích thực tế.

## 13. Bài tập tự kiểm tra

### Bài 1: tính số bit offset

Một hệ thống dùng trang 16 KiB. Cần bao nhiêu bit để biểu diễn offset trong trang?

**Gợi ý:**

\[
16\ \text{KiB}=16.384=2^{14}\ \text{byte}
\]

Vì vậy offset cần 14 bit.

### Bài 2: dung lượng bảng trang phẳng

Một không gian địa chỉ ảo có 40 bit, trang 4 KiB và mỗi PTE 8 byte. Nếu dùng bảng phẳng, dung lượng bảng là bao nhiêu?

**Gợi ý:**

\[
N=2^{40-12}=2^{28}\ \text{entry}
\]

\[
M=2^{28}\times 8=2^{31}\ \text{byte}=2\ \text{GiB}
\]

### Bài 3: số bảng PT cho 1 GiB

Với trang 4 KiB, mỗi bảng PT có 512 entry. Cần bao nhiêu bảng PT để ánh xạ 1 GiB bằng trang cơ sở?

**Gợi ý:**

\[
\frac{1\ \text{GiB}}{4\ \text{KiB}}=262.144\ \text{trang}
\]

\[
\frac{262.144}{512}=512\ \text{bảng PT}
\]

Riêng các bảng PT cấp cuối chiếm 512 × 4 KiB = 2 MiB.

### Bài 4: TLB reach

Một TLB có 128 entry, mỗi entry ánh xạ một trang 4 KiB. TLB reach lý thuyết là bao nhiêu?

**Gợi ý:**

\[
128\times 4\ \text{KiB}=512\ \text{KiB}
\]

Giá trị thực tế còn phụ thuộc TLB nhiều cấp, loại trang và cách phân chia entry.

### Bài 5: phân biệt TLB miss và page fault

CPU truy cập một trang có PTE present và quyền hợp lệ nhưng địa chỉ dịch chưa có trong TLB. Đây là sự kiện gì?

**Gợi ý:** TLB miss. Page-table walker có thể đọc PTE, nạp mapping vào TLB và tiếp tục lệnh. Không nhất thiết xảy ra page fault.

### Bài 6: huge pages

Một workload thường xuyên truy cập ngẫu nhiên một vùng dữ liệu 8 GiB. Huge pages có thể mang lại lợi ích gì và rủi ro nào?

**Gợi ý:** Có thể tăng TLB reach, giảm số PTE và page-table walk. Rủi ro gồm fragmentation, yêu cầu căn chỉnh/cấp phát trang lớn, internal fragmentation và chi phí split/compaction. Cần đo thực tế.

### Bài 7: context switch và TLB

Hai tiến trình dùng bảng trang riêng. Vì sao hệ điều hành cần quản lý TLB khi chuyển CPU từ tiến trình A sang B?

**Gợi ý:** TLB có thể chứa mapping của A. Nếu dùng nhầm mapping đó khi B chạy, CPU có thể truy cập sai trang hoặc quyền. ASID/PCID cho phép gắn nhãn entry; khi mapping thay đổi vẫn cần invalidation thích hợp.

### Bài 8: quan sát Linux

Một tiến trình có VmSize 20 GiB, VmRSS 300 MiB và VmPTE 5 MiB. Có thể kết luận tiến trình đang chiếm 20 GiB RAM không?

**Gợi ý:** Không. VmSize mô tả không gian địa chỉ ảo; VmRSS gần với lượng trang resident. VmPTE là một phần metadata bảng trang. Cần phân tích mapping, page cache và trạng thái bộ nhớ để hiểu mức sử dụng thực.

## 14. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Virtual address / physical address** | Địa chỉ ảo của tiến trình / địa chỉ trong bộ nhớ vật lý |
| **Page / page frame** | Trang ảo / khung trang vật lý |
| **VPN / PFN** | Số hiệu trang ảo / số hiệu khung trang |
| **Page table** | Cấu trúc ánh xạ địa chỉ ảo sang địa chỉ vật lý và quyền |
| **PTE** | Entry trong bảng trang, chứa PFN hoặc địa chỉ bảng cấp dưới cùng các cờ |
| **Multi-level page table** | Bảng trang phân cấp nhiều tầng |
| **Page-table walk** | Quá trình đọc các cấp bảng trang để tìm mapping |
| **TLB** | Cache ánh xạ địa chỉ ảo sang vật lý |
| **TLB miss** | Không tìm thấy mapping trong TLB |
| **Page fault** | Ngoại lệ khi ánh xạ/truy cập bộ nhớ cần kernel xử lý |
| **TLB shootdown** | Yêu cầu invalidation TLB trên các CPU có thể giữ mapping cũ |
| **ASID / PCID** | Định danh address space gắn với translation cache entry |
| **Huge page** | Trang có kích thước lớn hơn trang cơ sở |
| **THP** | Cơ chế Linux quản lý transparent huge pages |
| **COW** | Copy-on-write; chỉ sao chép trang khi có bên cần sửa |
| **NUMA** | Kiến trúc bộ nhớ có chi phí truy cập phụ thuộc vị trí CPU |
| **EPT / NPT** | Cơ chế dịch địa chỉ lồng nhau trong ảo hóa phần cứng |
| **VmPTE** | Thống kê bộ nhớ bảng trang của tiến trình trên Linux |

Bảng trang nhiều cấp giúp quản lý không gian địa chỉ lớn và thưa mà không cần cấp phát một bảng phẳng khổng lồ. Đổi lại, hệ thống phải duy trì các cấp metadata, xử lý page walk khi TLB miss và đồng bộ các bản dịch khi mapping thay đổi. Khi phân tích hiệu năng, hãy xem đồng thời **dung lượng bảng trang, TLB reach, locality, page fault, huge pages và chi phí invalidation**; một tối ưu chỉ có ý nghĩa khi cải thiện workload thực tế mà vẫn giữ đúng quyền truy cập và tính cô lập của tiến trình.
