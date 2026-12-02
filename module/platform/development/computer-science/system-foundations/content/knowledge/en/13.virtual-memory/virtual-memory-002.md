# MMU, phân trang và dịch địa chỉ qua bảng trang

## 1. Vì sao cần dịch địa chỉ?

Một chương trình thường truy cập bộ nhớ bằng các địa chỉ mà nó nhìn thấy trong không gian địa chỉ của chính mình. Tuy nhiên, dữ liệu và mã lệnh thực tế nằm trong RAM tại những vị trí vật lý do hệ điều hành và phần cứng quản lý. Nếu mỗi chương trình phải tự biết vị trí vật lý của mọi vùng nhớ, việc chạy nhiều chương trình đồng thời, di chuyển chương trình trong RAM và bảo vệ vùng nhớ giữa các tiến trình sẽ rất khó.

**Bộ nhớ ảo** (virtual memory) tạo cho mỗi tiến trình một không gian địa chỉ riêng. CPU phát sinh địa chỉ ảo khi thực thi lệnh; phần cứng quản lý bộ nhớ sẽ dịch địa chỉ đó thành địa chỉ vật lý trước khi truy cập RAM. Cơ chế này cho phép các tiến trình dùng cùng một địa chỉ ảo nhưng ánh xạ đến những vùng vật lý khác nhau, đồng thời cho phép một vùng ảo được ánh xạ đến trang vật lý ở bất kỳ vị trí phù hợp nào.

Thành phần phần cứng thực hiện dịch địa chỉ là **MMU** (Memory Management Unit). MMU sử dụng các cấu trúc dữ liệu do hệ điều hành thiết lập, chủ yếu là **bảng trang** (page table), và thường có bộ nhớ đệm chuyên dụng tên là **TLB** (Translation Lookaside Buffer) để tăng tốc.

Trong Computer Science System Foundations, MMU và phân trang nối kiến thức về địa chỉ nhị phân, CPU, thanh ghi, RAM và hệ điều hành. Khi hiểu đường đi của một địa chỉ từ CPU qua TLB và bảng trang, ta có thể giải thích vì sao có TLB miss, page fault, lỗi truy cập bộ nhớ, cũng như chi phí hiệu năng khi làm việc với bộ nhớ ảo.

## 2. Địa chỉ ảo và địa chỉ vật lý

**Địa chỉ ảo** (virtual address, VA) là địa chỉ mà lệnh máy và chương trình sử dụng trong không gian địa chỉ của tiến trình. **Địa chỉ vật lý** (physical address, PA) là địa chỉ mà hệ thống bộ nhớ dùng để truy cập RAM sau khi dịch.

Ví dụ, hai tiến trình có thể cùng truy cập địa chỉ ảo `0x00401000`. Với tiến trình A, địa chỉ này có thể ánh xạ tới khung trang vật lý thứ 20; với tiến trình B, nó có thể ánh xạ đến khung trang vật lý thứ 900. Mỗi tiến trình có bảng trang riêng nên cùng một VA không nhất thiết trỏ đến cùng một vùng RAM.

Một địa chỉ ảo không phải là một vị trí RAM cố định. Nó là tên của một vị trí trong không gian địa chỉ mà MMU diễn giải theo bảng trang đang hoạt động. Hệ điều hành quản lý ánh xạ này khi tạo tiến trình, cấp phát vùng nhớ, nạp chương trình, ánh xạ tệp hoặc thu hồi tài nguyên.

### 2.1. Không gian địa chỉ riêng

Không gian địa chỉ ảo của một tiến trình thường chứa các vùng như:

- Mã chương trình và thư viện được ánh xạ.
- Dữ liệu toàn cục và vùng dữ liệu tĩnh.
- Heap, thường được dùng cho cấp phát động.
- Stack của luồng.
- Các vùng ánh xạ tệp hoặc vùng nhớ dùng chung.
- Những vùng dành riêng cho nhân hệ điều hành, nếu kiến trúc và cấu hình cho phép chúng xuất hiện trong cùng không gian địa chỉ.

Các vùng này là cách tổ chức logic. Chúng không nhất thiết nằm liên tiếp trong RAM vật lý. Một vùng ảo liên tục có thể được ánh xạ đến nhiều khung trang vật lý nằm rải rác; một số trang có thể chưa được nạp vào RAM cho đến khi chương trình truy cập.

Không gian địa chỉ riêng giúp cách ly tiến trình. Một tiến trình thông thường không thể tùy ý đọc hoặc ghi bộ nhớ của tiến trình khác, vì bảng trang và quyền truy cập được hệ điều hành kiểm soát. Bộ nhớ dùng chung vẫn có thể được tạo khi hệ điều hành chủ động ánh xạ cùng các trang vật lý vào không gian ảo của nhiều tiến trình.

## 3. Phân trang và khung trang

**Phân trang** (paging) chia không gian địa chỉ ảo thành các khối có kích thước cố định gọi là **trang** (page). RAM vật lý cũng được chia thành các khối cùng kích thước gọi là **khung trang** (page frame hoặc frame).

Khi một trang ảo được ánh xạ vào RAM, bảng trang lưu thông tin khung trang vật lý tương ứng. Vì trang và khung trang có cùng kích thước, MMU có thể giữ nguyên phần độ lệch bên trong trang khi dịch địa chỉ.

Kích thước trang phổ biến là 4 KiB trên nhiều kiến trúc, nhưng kiến trúc có thể hỗ trợ các kích thước lớn hơn như 2 MiB hoặc 1 GiB. Kích thước cụ thể và cách chọn trang phụ thuộc ISA, MMU, hệ điều hành và cấu hình phần cứng.

### 3.1. Tách địa chỉ thành số trang và độ lệch

Với trang 4 KiB:

~~~text
4 KiB = 4096 byte = 2^12 byte
~~~

Do đó, 12 bit thấp của địa chỉ là **độ lệch trong trang** (page offset). Các bit còn lại tạo thành **số trang ảo** (virtual page number, VPN).

~~~text
Địa chỉ ảo
+--------------------------+----------------+
| Số trang ảo (VPN)        | Page offset    |
+--------------------------+----------------+
| Các bit địa chỉ phía cao | 12 bit thấp    |
+--------------------------+----------------+
~~~

Khi dịch thành công, MMU thay VPN bằng số khung trang vật lý (physical frame number, PFN), còn page offset được giữ nguyên:

~~~text
Địa chỉ vật lý
+--------------------------+----------------+
| Số khung trang (PFN)     | Page offset    |
+--------------------------+----------------+
| Vị trí khung trong RAM   | 12 bit thấp    |
+--------------------------+----------------+
~~~

Với kích thước trang là lũy thừa của hai, phép tách này tương ứng với thao tác chia địa chỉ cho kích thước trang để lấy VPN và lấy phần dư để lấy offset.

### 3.2. Ví dụ dịch một địa chỉ

Giả sử hệ thống dùng trang 4 KiB và bảng trang ánh xạ:

~~~text
VPN 0x12345  ->  PFN 0x00ABC
~~~

CPU phát sinh địa chỉ ảo:

~~~text
VA = 0x12345ABC
~~~

Ta tách địa chỉ:

- VPN = `0x12345` (các bit phía trên).
- Offset = `0xABC` (12 bit thấp).

MMU tra bảng trang và tìm được PFN `0x00ABC`. Địa chỉ vật lý là:

~~~text
PA = PFN × 4096 + offset
   = 0x00ABC000 + 0xABC
   = 0x00ABCABC
~~~

Offset được giữ nguyên vì vị trí byte bên trong trang không thay đổi khi trang ảo được đặt vào một khung vật lý. Phần thay đổi là số trang ảo được thay bằng số khung trang.

## 4. Bảng trang (page table)

**Bảng trang** là cấu trúc dữ liệu ánh xạ số trang ảo sang số khung trang vật lý và lưu các thuộc tính kiểm soát truy cập. Hệ điều hành tạo và cập nhật bảng trang; MMU đọc bảng trang khi cần dịch một địa chỉ mà TLB chưa lưu.

Một mục bảng trang gọi là **PTE** (Page Table Entry). Tùy kiến trúc, PTE có thể chứa:

- Số khung trang vật lý hoặc thông tin ánh xạ tương ứng.
- Bit hợp lệ/hiện diện (valid/present).
- Quyền đọc, ghi và thực thi (R/W/X).
- Quyền truy cập ở chế độ người dùng hoặc đặc quyền.
- Bit accessed/referenced cho biết trang đã được truy cập.
- Bit dirty cho biết trang đã bị ghi.
- Các thuộc tính cache, chia sẻ hoặc thuộc tính kiến trúc khác.

Không phải kiến trúc nào cũng dùng cùng định dạng PTE hoặc cùng tên bit. Một số trường có thể được phần cứng cập nhật, một số do hệ điều hành quản lý; ý nghĩa chính xác phải theo kiến trúc cụ thể.

MMU cũng cần biết vị trí bảng trang gốc của không gian địa chỉ hiện hành. CPU thường có một thanh ghi kiến trúc chứa địa chỉ hoặc thông tin định vị cấu trúc gốc này; hệ điều hành cập nhật nó khi chuyển không gian địa chỉ. Ví dụ, x86 dùng thanh ghi CR3, còn RISC-V dùng thanh ghi satp. Tên và cách mã hóa phụ thuộc ISA.

### 4.1. PTE và quyền truy cập

Giả sử một PTE mô tả:

~~~text
PFN = 0x00ABC
Present = 1
Read = 1
Write = 0
Execute = 1
User = 1
~~~

Trang này đang hiện diện trong bộ nhớ, có thể đọc và thực thi ở chế độ người dùng, nhưng không được ghi theo cấu hình giả định. Nếu chương trình cố ghi vào trang, MMU phát hiện vi phạm quyền và báo ngoại lệ cho CPU. Hệ điều hành có thể xử lý ngoại lệ, chẳng hạn báo lỗi bảo vệ bộ nhớ cho tiến trình.

Quyền truy cập có thể khác nhau theo vùng. Trang mã thường được phép đọc và thực thi nhưng không cho ghi; trang dữ liệu có thể được đọc và ghi nhưng không cho thực thi. Cách đặt quyền phù hợp giúp hạn chế việc sửa mã hoặc thực thi dữ liệu ngoài ý muốn.

### 4.2. Trang không hiện diện

Một PTE không hiện diện trong RAM không nhất thiết có nghĩa địa chỉ đó chưa từng được cấp phát. Hệ điều hành có thể đánh dấu một trang hợp lệ về mặt không gian ảo nhưng hiện chưa có trong RAM. Khi tiến trình truy cập, MMU phát sinh page fault để hệ điều hành quyết định cần nạp trang từ tệp, đưa trang từ vùng swap vào RAM, cấp một trang mới hoặc từ chối truy cập.

Ngược lại, địa chỉ không thuộc vùng ảo hợp lệ của tiến trình có thể dẫn đến lỗi truy cập không hợp lệ. Hệ điều hành thường phân biệt trường hợp trang hợp lệ nhưng chưa hiện diện với trường hợp địa chỉ không được phép sử dụng.

## 5. MMU dịch địa chỉ như thế nào?

MMU nằm trên đường truy cập bộ nhớ của CPU. Ở mức khái quát, quá trình dịch địa chỉ ảo qua phân trang diễn ra như sau:

1. CPU tạo địa chỉ ảo khi thực thi một lệnh tải, lưu hoặc lấy lệnh.
2. MMU tách địa chỉ thành VPN và offset.
3. MMU tra TLB để tìm bản dịch đã lưu.
4. Nếu TLB hit, MMU lấy PFN và quyền tương ứng, sau đó ghép PFN với offset để tạo địa chỉ vật lý.
5. Nếu TLB miss, phần cứng thực hiện page-table walk để đọc các cấp bảng trang trong bộ nhớ.
6. Nếu tìm thấy ánh xạ hợp lệ và quyền phù hợp, bản dịch được đưa vào TLB rồi tiếp tục truy cập bộ nhớ.
7. Nếu không có ánh xạ hợp lệ hoặc quyền không cho phép thao tác, CPU nhận một ngoại lệ như page fault hoặc protection fault để hệ điều hành xử lý.

~~~mermaid
flowchart TD
    A["CPU phát sinh địa chỉ ảo"] --> B["MMU tách VPN và offset"]
    B --> C{"TLB hit?"}
    C -->|Có| D["Lấy PFN và quyền từ TLB"]
    C -->|Không| E["Page-table walk"]
    E --> F{"Ánh xạ hợp lệ và đủ quyền?"}
    F -->|Có| G["Cập nhật TLB"]
    G --> D
    F -->|Không| H["Phát sinh ngoại lệ"]
    H --> I["Hệ điều hành xử lý page fault"]
    D --> J["Ghép PFN với offset"]
    J --> K["Truy cập địa chỉ vật lý"]
    I --> L["Tiếp tục hoặc báo lỗi tiến trình"]
~~~

Đây là mô hình khái niệm. Chi tiết triển khai có thể khác giữa kiến trúc; ví dụ, một số hệ thống có page walker phần cứng, một số kiến trúc hỗ trợ nhiều kiểu trang hoặc nhiều giai đoạn dịch địa chỉ.

## 6. TLB: bộ nhớ đệm cho bản dịch địa chỉ

Nếu CPU phải đọc bảng trang trong RAM cho mỗi lần truy cập bộ nhớ, chi phí dịch địa chỉ sẽ rất lớn. **TLB** là bộ nhớ đệm nhỏ và nhanh lưu các bản dịch địa chỉ ảo gần đây cùng thuộc tính liên quan. TLB giúp giảm số lần phải thực hiện page-table walk.

### 6.1. TLB hit và TLB miss

- **TLB hit** xảy ra khi bản dịch cần thiết đã có trong TLB. MMU có thể lấy PFN và quyền truy cập nhanh.
- **TLB miss** xảy ra khi không tìm thấy bản dịch trong TLB. Phần cứng hoặc cơ chế của kiến trúc cần tra bảng trang để tìm bản dịch.

TLB miss không đồng nghĩa với page fault. Nếu bảng trang có ánh xạ hợp lệ và quyền phù hợp, page-table walk thành công, bản dịch được nạp vào TLB rồi lệnh tiếp tục. Page fault xảy ra khi việc dịch hoặc kiểm tra quyền phát hiện tình huống cần hệ điều hành xử lý.

TLB thường được tổ chức thành một hoặc nhiều cấp, có thể tách riêng cho lệnh và dữ liệu, hoặc có các cấu trúc dùng chung. Chi tiết phụ thuộc CPU.

### 6.2. Vì sao TLB có hiệu quả?

Chương trình thường có **tính cục bộ** (locality): trong một khoảng thời gian, nó truy cập lặp lại một tập nhỏ các trang. Ví dụ, vòng lặp duyệt một mảng có thể truy cập liên tục nhiều phần tử nằm trong cùng một vài trang. Khi các bản dịch tương ứng còn trong TLB, phần lớn truy cập tránh được page-table walk.

Hiệu quả của TLB phụ thuộc kích thước TLB, kích thước trang, số tiến trình hoạt động, mẫu truy cập bộ nhớ và cách CPU quản lý ngữ cảnh. Một chương trình truy cập ngẫu nhiên trên tập trang lớn có thể gây nhiều TLB miss hơn chương trình có locality tốt.

### 6.3. ASID/PCID và chuyển ngữ cảnh

Khi chuyển từ tiến trình này sang tiến trình khác, hệ điều hành có thể thay đổi bảng trang gốc mà MMU sử dụng. Nếu TLB chỉ lưu VPN mà không phân biệt không gian địa chỉ, bản dịch của tiến trình cũ có thể bị dùng nhầm cho tiến trình mới.

Một số kiến trúc hỗ trợ **ASID** (Address Space Identifier) hoặc **PCID** (Process-Context Identifier) để gắn định danh không gian địa chỉ vào bản dịch trong TLB. Nhờ vậy, nhiều bản dịch thuộc các tiến trình khác nhau có thể cùng tồn tại mà vẫn phân biệt được. Nếu không có cơ chế định danh phù hợp, hệ điều hành cần vô hiệu hóa (flush) các mục TLB liên quan khi thay đổi bảng trang hoặc ngữ cảnh.

Khi hệ điều hành thay đổi ánh xạ trang, nó cũng phải bảo đảm các bản dịch cũ không tiếp tục được sử dụng trên CPU. Trên hệ thống đa lõi, việc này có thể cần cơ chế TLB shootdown để yêu cầu các lõi khác vô hiệu hóa mục TLB liên quan.

## 7. Bảng trang nhiều cấp

Nếu dùng một bảng trang phẳng cho toàn bộ không gian địa chỉ ảo, bảng có thể rất lớn ngay cả khi tiến trình chỉ sử dụng một số vùng nhỏ. **Bảng trang nhiều cấp** (multi-level page table) chia việc tra cứu thành nhiều bước. Mỗi cấp chứa con trỏ đến bảng ở cấp tiếp theo; chỉ những nhánh cần thiết mới phải được tạo.

Ví dụ minh họa một kiến trúc giả định dùng địa chỉ ảo 32 bit và trang 4 KiB:

- 12 bit thấp là page offset.
- 20 bit còn lại là VPN.
- VPN được chia thành hai chỉ số, mỗi chỉ số 10 bit.
- Mỗi bảng cấp có 1024 mục; nếu mỗi mục 4 byte, một bảng chiếm 4096 byte, đúng một trang.

~~~text
Địa chỉ ảo 32 bit
+------------------+------------------+----------------+
| Chỉ số cấp 1     | Chỉ số cấp 2     | Page offset    |
| 10 bit           | 10 bit           | 12 bit         |
+------------------+------------------+----------------+
~~~

MMU dùng chỉ số cấp 1 để chọn một mục trong bảng gốc. Mục đó dẫn đến bảng cấp 2. MMU dùng chỉ số cấp 2 để chọn PTE, lấy PFN rồi ghép với offset.

Với VA `0x12345ABC` ở ví dụ trước:

- VPN là `0x12345`.
- Chỉ số cấp 1 là `0x48`.
- Chỉ số cấp 2 là `0x345`.
- Offset là `0xABC`.

~~~mermaid
flowchart TD
    A["Thanh ghi gốc bảng trang"] --> B["Bảng cấp 1"]
    B -->|Chỉ số cấp 1| C["Con trỏ bảng cấp 2"]
    C --> D["Bảng cấp 2"]
    D -->|Chỉ số cấp 2| E["PTE: PFN và quyền"]
    E --> F["Ghép PFN với page offset"]
    F --> G["Địa chỉ vật lý"]
~~~

Ví dụ 10-10-12 chỉ minh họa cách chia trường địa chỉ; nó không phải cấu trúc chung cho mọi CPU. Kiến trúc 64 bit thường có nhiều cấp bảng trang hơn, độ rộng địa chỉ ảo được triển khai có thể nhỏ hơn độ rộng thanh ghi, và cách phân chia bit phụ thuộc ISA cùng cấu hình MMU.

### 7.1. Đánh đổi của bảng trang nhiều cấp

Bảng nhiều cấp tiết kiệm bộ nhớ khi không gian địa chỉ thưa vì các bảng con chỉ được tạo khi cần. Tuy nhiên, một lần page-table walk có thể phải đọc nhiều cấp bảng trang, làm tăng số lần truy cập bộ nhớ khi TLB miss. TLB giảm chi phí này bằng cách lưu lại bản dịch đã dùng gần đây.

Một số hệ thống dùng bảng trang đảo (inverted page table), bảng băm hoặc cấu trúc khác để quản lý ánh xạ. Bài học này tập trung vào mô hình bảng trang nhiều cấp phổ biến, nhưng nguyên tắc chung vẫn là MMU cần một cấu trúc ánh xạ từ địa chỉ ảo sang địa chỉ vật lý cùng quyền truy cập.

## 8. Page fault và vai trò của hệ điều hành

**Page fault** là ngoại lệ xảy ra khi CPU/MMU không thể hoàn tất truy cập trang theo ánh xạ và quyền hiện tại. Khi đó, CPU chuyển điều khiển sang trình xử lý ngoại lệ của hệ điều hành. Hệ điều hành xem địa chỉ gây lỗi, loại truy cập (đọc, ghi hay thực thi), trạng thái vùng nhớ và thông tin PTE để quyết định bước tiếp theo.

Một số tình huống thường gặp:

| Tình huống | Hành vi có thể xảy ra |
|---|---|
| Trang thuộc vùng ảo hợp lệ nhưng chưa được nạp vào RAM | Hệ điều hành cấp khung trang hoặc nạp dữ liệu từ tệp/swap, cập nhật PTE rồi cho phép tiếp tục |
| Truy cập lần đầu vào vùng cấp phát theo cơ chế demand-zero | Hệ điều hành cấp trang mới và khởi tạo nội dung theo quy tắc của vùng nhớ |
| Trang đã có trong RAM nhưng thao tác vi phạm quyền | Hệ điều hành từ chối thao tác và có thể gửi tín hiệu/lỗi cho tiến trình |
| Địa chỉ không thuộc vùng ảo hợp lệ | Hệ điều hành thường báo lỗi truy cập bộ nhớ cho tiến trình |
| Copy-on-write page được ghi lần đầu | Hệ điều hành tạo bản sao riêng, cập nhật ánh xạ rồi tiếp tục lệnh ghi |

Page fault không phải lúc nào cũng là lỗi chương trình. Demand paging và copy-on-write chủ động dựa vào page fault để cấp phát hoặc tách trang đúng thời điểm. Tuy nhiên, truy cập vào địa chỉ không hợp lệ hoặc vi phạm quyền thường là lỗi cần báo cho ứng dụng.

### 8.1. Chu trình xử lý page fault

Một cách xử lý điển hình:

1. CPU phát sinh truy cập địa chỉ ảo và MMU phát hiện trang không hiện diện hoặc quyền không phù hợp.
2. CPU lưu thông tin cần thiết và chuyển tới trình xử lý ngoại lệ của hệ điều hành.
3. Hệ điều hành xác định địa chỉ thuộc vùng nhớ hợp lệ hay không và nguyên nhân gây fault.
4. Nếu có thể xử lý, hệ điều hành tìm hoặc cấp một khung trang, nạp dữ liệu nếu cần và cập nhật bảng trang.
5. Hệ điều hành làm mất hiệu lực bản dịch cũ trong TLB khi cần.
6. Lệnh gây fault được tiếp tục thực hiện; nếu không thể xử lý, hệ điều hành báo lỗi cho tiến trình.

Nếu phải nạp trang từ thiết bị lưu trữ, độ trễ có thể lớn hơn rất nhiều so với truy cập RAM. Một chương trình gây page fault liên tục có thể giảm hiệu năng nghiêm trọng.

## 9. Quyền truy cập, bảo vệ và chia sẻ bộ nhớ

Bảng trang không chỉ dịch địa chỉ; nó còn là cơ chế bảo vệ bộ nhớ. MMU kiểm tra quyền của PTE trước khi cho phép thao tác:

- **Read**: đọc dữ liệu từ trang.
- **Write**: thay đổi nội dung trang.
- **Execute**: lấy lệnh từ trang để thực thi.
- **User/Supervisor**: giới hạn chế độ đặc quyền được truy cập.

Các cơ chế này giúp ngăn chương trình người dùng ghi vào vùng nhớ nhân hoặc thực thi dữ liệu ở trang được đánh dấu không cho phép thực thi. Hệ điều hành kết hợp chúng với các cơ chế bảo vệ khác để cô lập tiến trình.

### 9.1. Copy-on-write

Khi tạo tiến trình con bằng cơ chế như `fork()` trên Unix, hệ điều hành có thể cho tiến trình cha và con cùng tham chiếu đến các trang vật lý ban đầu, đồng thời đánh dấu các trang phù hợp là chỉ đọc. Khi một bên cố ghi, page fault xảy ra; hệ điều hành tạo bản sao của trang cho bên ghi, cập nhật bảng trang và tiếp tục thao tác. Cơ chế này gọi là **copy-on-write (COW)**.

COW tránh sao chép ngay toàn bộ vùng nhớ khi tạo tiến trình, vì nhiều trang có thể không bao giờ bị sửa. Nó tiết kiệm thời gian và bộ nhớ trong các trường hợp phù hợp, nhưng cần cập nhật quyền, ánh xạ và TLB đúng cách.

### 9.2. Bộ nhớ dùng chung

Hệ điều hành có thể ánh xạ cùng một khung trang vật lý vào không gian địa chỉ của nhiều tiến trình. Mỗi tiến trình có thể nhìn thấy trang đó ở một địa chỉ ảo khác nhau, nhưng các địa chỉ ảo cùng trỏ đến dữ liệu vật lý chung.

Shared memory giúp trao đổi dữ liệu nhanh giữa các tiến trình, nhưng đòi hỏi cơ chế đồng bộ như mutex, semaphore hoặc atomic operation nếu nhiều bên cùng truy cập và có ghi. MMU cung cấp ánh xạ và quyền truy cập; nó không tự giải quyết tranh chấp dữ liệu ở mức ứng dụng.

## 10. Trang lớn và ảnh hưởng hiệu năng

Ngoài trang cơ sở, một số kiến trúc hỗ trợ **huge page** hoặc **large page**, tức trang có kích thước lớn hơn. Ví dụ, hệ thống có thể hỗ trợ trang 2 MiB hoặc 1 GiB bên cạnh trang 4 KiB, tùy kiến trúc và chế độ.

Trang lớn có thể:

- Giảm số lượng PTE cần quản lý cho cùng một vùng nhớ.
- Tăng lượng bộ nhớ được bao phủ bởi một mục TLB, giúp giảm TLB miss trong workload phù hợp.
- Giảm số cấp hoặc số bước tra cứu trong một số cấu hình.

Đổi lại, trang lớn có thể gây lãng phí RAM khi ứng dụng chỉ sử dụng một phần nhỏ của trang, làm việc cấp phát và thu hồi linh hoạt khó hơn, hoặc tạo phân mảnh bộ nhớ vật lý. Vì vậy, huge page hữu ích với một số workload lớn và có locality tốt, nhưng không phải lựa chọn tối ưu cho mọi chương trình.

Hiệu năng bộ nhớ ảo phụ thuộc nhiều yếu tố: tỷ lệ TLB hit, số cấp bảng trang, cache của CPU, locality, kích thước trang, số lần page fault và việc hệ thống có phải đọc dữ liệu từ lưu trữ hay không. Một lần TLB miss thường tốn thêm công việc tra bảng trang; một page fault phải nạp dữ liệu từ SSD/HDD có thể đắt hơn nhiều.

## 11. Ví dụ tổng hợp: đọc một phần tử trong mảng

Giả sử một tiến trình có mảng nằm trong vùng heap. CPU thực thi lệnh đọc phần tử thứ `i`. Trình biên dịch tạo địa chỉ ảo của phần tử từ địa chỉ cơ sở và độ lệch. MMU nhận địa chỉ ảo đó, tách VPN và offset, rồi tra TLB.

Nếu TLB hit, MMU lấy PFN và quyền đọc, ghép với offset để tạo địa chỉ vật lý. Bộ nhớ cache hoặc RAM trả dữ liệu cho CPU. Nếu TLB miss, MMU tra bảng trang; nếu PTE hợp lệ, bản dịch được đưa vào TLB. Nếu trang chưa hiện diện, page fault xảy ra và hệ điều hành có thể nạp trang chứa phần tử đó vào RAM.

~~~mermaid
sequenceDiagram
    participant P as Chương trình
    participant C as CPU
    participant M as MMU / TLB
    participant O as Hệ điều hành
    participant R as RAM
    P->>C: Đọc phần tử mảng tại VA
    C->>M: Yêu cầu dịch VA
    M->>M: Tra TLB, nếu miss thì tra bảng trang
    alt Ánh xạ hợp lệ
        M->>R: Truy cập địa chỉ vật lý
        R-->>C: Trả dữ liệu
    else Trang chưa hiện diện
        M->>O: Page fault
        O->>R: Cấp/nạp khung trang và cập nhật PTE
        O-->>C: Tiếp tục lệnh
        C->>M: Thử dịch lại VA
        M->>R: Truy cập địa chỉ vật lý
        R-->>C: Trả dữ liệu
    end
~~~

Ví dụ cho thấy một lệnh đọc đơn giản ở cấp ngôn ngữ có thể cần nhiều bước phần cứng và hệ điều hành. Khi dữ liệu và bản dịch đã nằm trong cache/TLB, truy cập thường nhanh; khi có TLB miss hoặc page fault, chi phí tăng lên.

## 12. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu chính xác |
|---|---|
| Địa chỉ ảo chính là địa chỉ RAM | Địa chỉ ảo được MMU dịch theo bảng trang trước khi truy cập bộ nhớ vật lý |
| Mỗi tiến trình có vùng RAM liên tục | Không gian ảo có thể ánh xạ đến các khung vật lý rải rác |
| TLB miss đồng nghĩa với page fault | TLB miss chỉ có nghĩa bản dịch chưa nằm trong TLB; page-table walk có thể tìm thấy ánh xạ hợp lệ |
| Page fault luôn là lỗi chương trình | Demand paging và copy-on-write dùng page fault như một cơ chế bình thường |
| Bảng trang chỉ lưu số khung vật lý | PTE còn có bit hiện diện, quyền truy cập và thuộc tính khác |
| Trang ảo và khung vật lý có kích thước khác nhau | Trong phân trang thông thường, page và frame tương ứng có cùng kích thước |
| Chỉ cần xóa một mục TLB trên một lõi khi đổi ánh xạ | Hệ thống đa lõi cần bảo đảm các bản dịch cũ trên mọi lõi liên quan được vô hiệu hóa |
| Trang lớn luôn nhanh hơn | Trang lớn giảm áp lực TLB trong một số workload nhưng có thể tăng lãng phí và phân mảnh |

## 13. Tự kiểm tra

1. MMU làm nhiệm vụ gì và bảng trang do thành phần nào quản lý?
2. Với trang 4 KiB, bao nhiêu bit thấp của địa chỉ là page offset? Vì sao?
3. Nếu VA là `0x12345ABC` và PTE ánh xạ VPN `0x12345` tới PFN `0x00ABC`, PA là bao nhiêu?
4. TLB miss khác page fault như thế nào?
5. Vì sao bảng trang nhiều cấp tiết kiệm bộ nhớ cho không gian địa chỉ thưa?
6. Khi nào page fault có thể được xử lý bình thường, và khi nào nó trở thành lỗi của tiến trình?
7. ASID/PCID giúp ích gì khi chuyển ngữ cảnh?
8. Huge page có lợi ích và đánh đổi nào?

**Gợi ý trả lời:** MMU dịch VA sang PA và kiểm tra quyền, còn hệ điều hành tạo/quản lý bảng trang; trang 4 KiB có `2^12` byte nên cần 12 bit offset; PA của ví dụ là `0x00ABCABC`; TLB miss dẫn tới tra bảng trang còn page fault là ngoại lệ khi ánh xạ hoặc quyền không thể đáp ứng; bảng nhiều cấp chỉ cần tạo các nhánh được dùng; demand paging và COW có thể xử lý page fault, còn địa chỉ không hợp lệ hoặc vi phạm quyền thường bị báo lỗi; ASID/PCID phân biệt bản dịch thuộc từng không gian địa chỉ; huge page tăng TLB reach nhưng có thể lãng phí và gây phân mảnh.

## 14. Kết luận

MMU dịch địa chỉ ảo thành địa chỉ vật lý bằng thông tin trong bảng trang. Phân trang chia địa chỉ thành VPN và offset; PTE ánh xạ VPN tới PFN và lưu quyền truy cập; bảng trang nhiều cấp giúp quản lý không gian địa chỉ lớn mà không cần một bảng phẳng khổng lồ. TLB lưu các bản dịch gần đây để tăng tốc, còn page fault đưa quyền quyết định về hệ điều hành khi trang chưa hiện diện hoặc truy cập vi phạm quy tắc. Nắm được mối quan hệ giữa các thành phần này giúp giải thích cơ chế cách ly tiến trình, chia sẻ bộ nhớ và ảnh hưởng của bộ nhớ ảo đến hiệu năng hệ thống.
