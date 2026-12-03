# Không gian địa chỉ ảo và quan hệ với bộ nhớ vật lý

Khi một chương trình đọc hoặc ghi một địa chỉ, địa chỉ mà nó sử dụng thường không phải là vị trí trực tiếp của byte trong RAM. Trên hệ thống có hỗ trợ bộ nhớ ảo, chương trình làm việc trong **không gian địa chỉ ảo** của ngữ cảnh thực thi; phần cứng quản lý bộ nhớ và hệ điều hành phối hợp ánh xạ địa chỉ ảo tới **bộ nhớ vật lý** hoặc xác định rằng truy cập cần được xử lý thêm.

Sự tách biệt này giúp các tiến trình có không gian địa chỉ riêng, bảo vệ bộ nhớ, chia sẻ có kiểm soát và sử dụng bộ nhớ linh hoạt hơn dung lượng RAM đang được cấp trực tiếp. Nó cũng giải thích vì sao cùng một địa chỉ ảo có thể mang ý nghĩa khác nhau ở hai tiến trình.

Bài học thuộc chương **Bố trí bộ nhớ** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các khái niệm địa chỉ, ánh xạ, phân trang và bảo vệ bộ nhớ là nền tảng của môi trường thực thi trên nhiều loại hệ thống; chi tiết triển khai tùy CPU, MMU và hệ điều hành.

## 1. Ba khái niệm địa chỉ cần phân biệt

### 1.1. Địa chỉ ảo (virtual address)

**Địa chỉ ảo** là địa chỉ mà mã đang thực thi sử dụng trong không gian địa chỉ của nó. Trên hệ thống có phân trang và MMU, CPU phát sinh địa chỉ ảo; phần cứng dịch địa chỉ này thông qua cấu trúc ánh xạ do hệ điều hành quản lý.

Một tiến trình có thể nhìn thấy các vùng địa chỉ như mã chương trình, dữ liệu, heap, stack, thư viện và vùng ánh xạ tệp. Đó là cách bố trí logic mà tiến trình có thể truy cập theo quyền được cấp.

### 1.2. Địa chỉ vật lý (physical address)

**Địa chỉ vật lý** xác định vị trí trong không gian địa chỉ vật lý của hệ thống, thường gắn với RAM hoặc vùng thiết bị được ánh xạ vào không gian địa chỉ phần cứng. Bộ điều khiển bộ nhớ và các thành phần phần cứng sử dụng địa chỉ vật lý theo kiến trúc của máy.

Ứng dụng user space thông thường không tự chọn địa chỉ vật lý để đọc/ghi RAM. Hệ điều hành và MMU quản lý việc ánh xạ, quyền truy cập và cô lập.

### 1.3. Địa chỉ logic và con trỏ

Trong tài liệu kiến trúc hoặc hệ thống, từ **địa chỉ logic** đôi khi được dùng theo nghĩa khác nhau, chẳng hạn địa chỉ do CPU tạo trước một bước dịch hoặc địa chỉ theo mô hình phân đoạn. Không nên mặc định “logical address” luôn là từ đồng nghĩa hoàn toàn với virtual address nếu đang đọc tài liệu của một kiến trúc cụ thể.

**Con trỏ (pointer)** là giá trị mà chương trình dùng để tham chiếu một vị trí hoặc đối tượng theo mô hình thực thi của nó. Trên hệ thống có bộ nhớ ảo, một con trỏ trong tiến trình user space thường biểu diễn địa chỉ ảo; nó không phải địa chỉ vật lý và cũng không thể được dùng nguyên trạng ở một tiến trình khác.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Virtual address | Chương trình đang tham chiếu vị trí nào trong không gian của nó? | `0x00403ABC` trong tiến trình A |
| Physical address | Vị trí tương ứng nằm ở đâu trong không gian địa chỉ vật lý? | Một địa chỉ trong RAM sau khi dịch |
| Pointer | Giá trị nào được chương trình dùng để tham chiếu dữ liệu? | Một con trỏ có giá trị biểu diễn địa chỉ ảo |
| File offset | Byte nằm ở đâu trong tệp lưu trữ? | Offset `0x1200` tính từ đầu tệp |

**File offset, virtual address và physical address là các hệ quy chiếu khác nhau.** Một vùng nhớ được ánh xạ từ tệp có thể có offset trong tệp, địa chỉ ảo trong tiến trình và vị trí vật lý hiện tại; không thể thay thế các giá trị này cho nhau.

## 2. Vì sao cần không gian địa chỉ ảo?

Nếu mọi chương trình phải tự chọn vị trí RAM vật lý, hệ điều hành sẽ khó cô lập các chương trình, quản lý việc nạp và dỡ mã, chia sẻ thư viện hoặc chạy nhiều ứng dụng cùng lúc. Bộ nhớ ảo cung cấp một lớp địa chỉ riêng cho mỗi ngữ cảnh thực thi.

Những lợi ích quan trọng:

- **Cô lập:** tiến trình A không mặc nhiên đọc/ghi vùng riêng của tiến trình B.
- **Đơn giản hóa bố trí:** chương trình có thể dùng cùng kiểu địa chỉ ảo trong các lần chạy dù vị trí vật lý thay đổi.
- **Chia sẻ có kiểm soát:** nhiều tiến trình có thể ánh xạ cùng trang vật lý, chẳng hạn trang mã thư viện chỉ đọc.
- **Bảo vệ:** mỗi vùng có thể có quyền đọc, ghi, thực thi và thuộc tính khác.
- **Sử dụng bộ nhớ linh hoạt:** chỉ một phần không gian địa chỉ cần được ánh xạ vào RAM tại một thời điểm; một số vùng có thể được nạp khi cần hoặc được hỗ trợ bởi lưu trữ.
- **Hỗ trợ ánh xạ tài nguyên:** tệp, bộ nhớ chia sẻ hoặc một số vùng thiết bị có thể được đưa vào không gian địa chỉ theo cơ chế của hệ thống.

Không gian địa chỉ ảo **không có nghĩa máy tính có lượng RAM vật lý tương đương toàn bộ không gian đó**. Nó là không gian địa chỉ logic được hệ thống quản lý; các vùng có thể chưa được cấp RAM, được ánh xạ theo yêu cầu, hoặc không hợp lệ.

## 3. Ánh xạ địa chỉ ảo tới địa chỉ vật lý

Trên hệ thống phân trang phổ biến, không gian địa chỉ được chia thành các khối có kích thước cố định gọi là **page (trang)**. RAM vật lý được chia thành các khối tương ứng gọi là **frame (khung trang)**. Kích thước trang thường là lũy thừa của hai; 4 KiB là một kích thước thường gặp nhưng không phải duy nhất.

Địa chỉ ảo được chia thành hai phần khái niệm:

- **Virtual page number (VPN):** xác định trang ảo.
- **Page offset:** xác định byte bên trong trang.

Bảng trang ánh xạ VPN sang số hiệu frame vật lý (PFN) cùng các thuộc tính truy cập. Offset bên trong trang được giữ nguyên khi dịch.

```mermaid
flowchart LR
    A["Virtual address"] --> B["VPN + page offset"]
    B --> C["Page table lookup"]
    C --> D["Physical frame number"]
    D --> E["Physical frame + cùng page offset"]
    E --> F["Physical address"]
```

### 3.1. Ví dụ số với trang 4 KiB

Giả sử một hệ thống minh họa dùng trang 4 KiB, tức (2^{12}) byte. Khi đó 12 bit thấp của địa chỉ là page offset; các bit còn lại xác định VPN.

Xét địa chỉ ảo:

```text
Virtual address = 0x00403ABC
Page size       = 0x1000 (4 KiB)

VPN             = 0x403
Page offset     = 0xABC
```

Giả sử bảng trang ánh xạ VPN `0x403` tới frame vật lý `0x1A2B`. Địa chỉ vật lý tương ứng:

```text
Physical frame base = 0x01A2B000
Page offset         = 0x00000ABC
Physical address    = 0x01A2BABC
```

Đây là phép tính minh họa. Hệ thống thực tế có thể dùng kích thước trang khác, nhiều cấp bảng trang, trang lớn hoặc cơ chế dịch bổ sung. Điều quan trọng là **offset bên trong trang được giữ nguyên, còn trang ảo được ánh xạ tới frame vật lý theo bảng trang**.

### 3.2. Một trang ảo có thể chưa có frame vật lý

Không phải mọi địa chỉ ảo hợp lệ đều đã có frame RAM thường trú. Một vùng có thể được khai báo nhưng chưa được cấp trang vật lý cho đến khi chương trình truy cập. Hệ điều hành có thể cấp trang mới, nạp nội dung từ tệp hoặc xử lý theo chính sách khác.

Ngược lại, một trang ảo có thể không được ánh xạ hoặc không có quyền phù hợp. Truy cập tới đó sẽ dẫn tới ngoại lệ phần cứng và cơ chế xử lý lỗi truy cập bộ nhớ.

## 4. MMU: phần cứng dịch địa chỉ và kiểm tra quyền

**Memory Management Unit (MMU)** là phần cứng hỗ trợ dịch địa chỉ và áp dụng các thuộc tính bảo vệ bộ nhớ. CPU tạo địa chỉ theo ngữ cảnh thực thi; MMU sử dụng cấu trúc ánh xạ do hệ điều hành thiết lập để xác định đích và quyền truy cập.

MMU thường tham gia:

- Dịch địa chỉ ảo sang địa chỉ vật lý.
- Kiểm tra trang có hiện diện hoặc được ánh xạ hợp lệ không.
- Kiểm tra quyền đọc, ghi, thực thi và một số thuộc tính khác.
- Áp dụng ranh giới giữa user mode và kernel mode.
- Phát sinh page fault hoặc ngoại lệ khi ánh xạ/quyền không đáp ứng.

Không phải mọi CPU hay thiết bị đều có MMU theo cùng cách. Một số vi điều khiển dùng **MPU (Memory Protection Unit)** để chia vùng và kiểm soát quyền nhưng không cung cấp cơ chế dịch địa chỉ ảo đầy đủ. Một hệ thống bare metal có thể truy cập bộ nhớ theo bản đồ địa chỉ cố định mà không có không gian địa chỉ ảo kiểu tiến trình.

## 5. Page table: cấu trúc ánh xạ trang

**Page table (bảng trang)** lưu thông tin để dịch trang ảo sang frame vật lý và kiểm soát quyền. Trong hệ thống có nhiều tiến trình, mỗi không gian địa chỉ có thể có bộ cấu trúc bảng trang riêng hoặc chia sẻ một số phần theo thiết kế kernel.

Một mục bảng trang (page table entry, PTE) thường có thông tin như:

- Số hiệu frame vật lý hoặc thông tin ánh xạ tương ứng.
- Bit present/valid hoặc trạng thái hiện diện.
- Quyền đọc/ghi/thực thi.
- Phạm vi user/kernel hoặc quyền đặc quyền.
- Trạng thái accessed/referenced và dirty/modified trên một số kiến trúc.
- Thuộc tính cache, chia sẻ hoặc bảo vệ đặc thù.

### 5.1. Bảng trang nhiều cấp

Không gian địa chỉ lớn có thể cần bảng trang rất lớn. Một cách phổ biến là dùng **page table nhiều cấp**: các bit của VPN chọn mục ở cấp trên, rồi tiếp tục chọn bảng con cho đến PTE cuối.

```mermaid
flowchart TD
    A["Virtual address: các trường chỉ mục + offset"] --> B["Page table level 1"]
    B --> C["Page table level 2"]
    C --> D["Page table level 3"]
    D --> E["Page table entry"]
    E --> F["Physical frame number + permissions"]
    F --> G["Physical address"]
```

Số cấp, cách chia bit và tên gọi phụ thuộc kiến trúc CPU. Không nên mặc định mọi máy đều có đúng ba hoặc bốn cấp.

### 5.2. Quyền trong page table

Ánh xạ không chỉ trả lời “trang nằm ở đâu?” mà còn “được phép làm gì?”:

| Quyền/thuộc tính | Ý nghĩa khái quát |
| --- | --- |
| Read | Được đọc dữ liệu |
| Write | Được ghi dữ liệu |
| Execute | Được lấy chỉ dẫn từ vùng đó để thực thi |
| User / supervisor | Xác định mức đặc quyền được phép truy cập |
| Present/valid | Mục ánh xạ có trạng thái hợp lệ/hiện diện theo quy ước kiến trúc |
| Accessed/dirty | Hỗ trợ theo dõi việc trang đã được truy cập hoặc ghi |

Ví dụ, vùng mã chương trình thường được ánh xạ đọc và thực thi nhưng không ghi trong vận hành thông thường; vùng dữ liệu có thể đọc/ghi nhưng không thực thi. Đây là một phần của nguyên tắc **W^X** trên hệ thống áp dụng chính sách đó.

## 6. TLB: bộ nhớ đệm kết quả dịch địa chỉ

Nếu mỗi lần truy cập bộ nhớ đều phải đi qua nhiều cấp bảng trang, chi phí dịch có thể lớn. CPU thường dùng **Translation Lookaside Buffer (TLB)** để lưu tạm các ánh xạ trang ảo đã được tra cứu gần đây.

Quy trình đơn giản:

1. CPU phát sinh địa chỉ ảo.
2. MMU kiểm tra TLB.
3. Nếu **TLB hit**, ánh xạ và thuộc tính cần thiết có sẵn; quá trình dịch tiếp tục nhanh hơn.
4. Nếu **TLB miss**, phần cứng hoặc cơ chế được kiến trúc hỗ trợ tra bảng trang để lấy ánh xạ.
5. Kết quả có thể được đưa vào TLB để sử dụng ở lần sau.

```mermaid
flowchart TD
    A["CPU tạo virtual address"] --> B{"TLB hit?"}
    B -->|Có| C["Lấy frame và quyền từ TLB"]
    B -->|Không| D["Tra page table"]
    D --> E{"Ánh xạ hợp lệ và đủ quyền?"}
    E -->|Có| F["Cập nhật TLB"]
    E -->|Không| G["Phát sinh page fault / protection fault"]
    F --> H["Truy cập bộ nhớ vật lý"]
    C --> H
```

TLB là cache cho **dịch địa chỉ**, không phải cache dữ liệu ứng dụng. TLB miss cũng không đồng nghĩa page fault: nếu bảng trang có ánh xạ hợp lệ, hệ thống có thể tra bảng và tiếp tục. Page fault xảy ra khi truy cập cần sự can thiệp của hệ điều hành, chẳng hạn trang chưa hiện diện hoặc quyền không cho phép.

Khi hệ điều hành thay đổi ánh xạ, quyền hoặc không gian địa chỉ, các mục TLB liên quan có thể cần được vô hiệu hóa hoặc cập nhật. Cơ chế đồng bộ TLB đặc biệt quan trọng trên hệ thống nhiều CPU.

## 7. Page fault: khi truy cập cần được xử lý thêm

**Page fault** là ngoại lệ xảy ra khi CPU/MMU không thể hoàn tất truy cập theo trạng thái ánh xạ hiện tại và cần chuyển quyền điều khiển tới cơ chế xử lý của hệ điều hành. Page fault **không phải lúc nào cũng là lỗi nghiêm trọng**.

Các trường hợp thường gặp:

- **Demand paging:** trang hợp lệ nhưng chưa được nạp vào RAM; hệ điều hành cấp frame và nạp nội dung khi cần.
- **Copy-on-write (COW):** nhiều tiến trình cùng tham chiếu trang chỉ đọc; khi một bên ghi, page fault có thể kích hoạt việc tạo bản sao riêng.
- **Memory-mapped file:** trang tương ứng với một phần tệp chưa được đưa vào RAM; hệ điều hành có thể nạp dữ liệu từ tệp.
- **Stack growth:** một số hệ thống cho phép mở rộng vùng stack khi truy cập tới vùng kế tiếp hợp lệ.
- **Truy cập không hợp lệ:** địa chỉ không được ánh xạ hoặc vi phạm quyền; hệ điều hành có thể báo lỗi cho tiến trình hoặc chấm dứt thao tác.

### 7.1. Đường xử lý page fault

1. CPU phát hiện truy cập không thể hoàn tất và phát sinh ngoại lệ.
2. Kernel nhận quyền điều khiển và xác định địa chỉ, kiểu truy cập, ngữ cảnh gây lỗi.
3. Kernel kiểm tra vùng địa chỉ có hợp lệ và thao tác có được phép không.
4. Nếu có thể phục hồi, kernel cấp frame, nạp dữ liệu, tạo bản sao hoặc cập nhật quyền/ánh xạ.
5. Kernel cập nhật bảng trang và trạng thái dịch địa chỉ cần thiết.
6. Lệnh gây fault có thể được thực thi lại; nếu lỗi không thể phục hồi, hệ điều hành báo lỗi hoặc kết thúc tiến trình theo chính sách.

### 7.2. Page fault không đồng nghĩa truy cập sai

| Trường hợp | Có thể phục hồi? | Ví dụ |
| --- | --- | --- |
| Trang hợp lệ nhưng chưa được nạp | Có | Demand paging |
| Ghi vào trang COW | Có | Tạo bản sao riêng trước khi ghi |
| Trang của tệp chưa resident | Có, nếu thao tác và tệp hợp lệ | Memory-mapped file |
| Truy cập địa chỉ không ánh xạ | Thường không theo ngữ cảnh hiện tại | Dereference con trỏ sai |
| Ghi vào vùng chỉ đọc | Không, trừ khi cơ chế đặc biệt cho phép thay đổi quyền | Ghi nhầm vào mã hoặc dữ liệu chỉ đọc |
| Thực thi vùng không có quyền execute | Thường không | Nhảy vào dữ liệu không được phép thực thi |

Một chương trình có thể có page fault hợp lệ trong hoạt động bình thường. Nhưng page fault liên tục do thiếu RAM hoặc truy cập trang từ lưu trữ có thể làm giảm hiệu năng đáng kể.

## 8. Không gian địa chỉ của nhiều tiến trình

Mỗi tiến trình có thể có không gian địa chỉ riêng. Vì vậy, cùng một địa chỉ ảo không nhất thiết trỏ tới cùng một dữ liệu trong hai tiến trình.

Ví dụ:

| Tiến trình | Virtual address | Ánh xạ vật lý |
| --- | --- | --- |
| A | `0x40000000` | Frame `0x1200` |
| B | `0x40000000` | Frame `0x8A10` |

Tiến trình A và B đều có thể dùng địa chỉ ảo `0x40000000`, nhưng dữ liệu phía sau có thể khác nhau. Điều này giúp mỗi tiến trình có cảm giác sở hữu không gian địa chỉ riêng và giảm khả năng vô tình ghi đè bộ nhớ của nhau.

### 8.1. Chia sẻ một trang vật lý

Không gian địa chỉ riêng không có nghĩa mọi trang đều phải khác nhau. Hệ điều hành có thể ánh xạ cùng một frame vật lý vào nhiều tiến trình:

- Trang mã thư viện dùng chung, thường chỉ đọc và thực thi.
- Vùng shared memory để các tiến trình trao đổi dữ liệu.
- Trang được chia sẻ theo cơ chế copy-on-write sau khi tạo tiến trình.

Sơ đồ:

```mermaid
flowchart LR
    A["Virtual address space A<br/>VA 0x50000000"] --> P["Physical frame 0x1200"]
    B["Virtual address space B<br/>VA 0x70000000"] --> P
    P --> D["Cùng một vùng dữ liệu vật lý"]
```

Hai tiến trình có thể ánh xạ cùng frame ở hai địa chỉ ảo khác nhau. Vì thế, cấu trúc dữ liệu shared memory thường dùng offset tương đối thay vì lưu con trỏ ảo của một tiến trình.

### 8.2. Copy-on-write

Với copy-on-write, hai tiến trình ban đầu có thể cùng tham chiếu các trang chỉ đọc. Khi một tiến trình ghi vào trang, hệ điều hành xử lý page fault, tạo bản sao riêng cho tiến trình đó và cho phép ghi lên bản sao. Tiến trình còn lại tiếp tục dùng trang ban đầu.

COW giúp giảm sao chép dữ liệu ngay khi tạo tiến trình hoặc khi nhiều thành phần dùng chung nội dung chỉ đọc. Việc sao chép chỉ xảy ra khi có thao tác ghi cần tách riêng.

## 9. Memory mapping: ánh xạ tệp và tài nguyên vào không gian địa chỉ

**Memory mapping** là cơ chế ánh xạ một vùng tài nguyên vào không gian địa chỉ ảo. Một trường hợp phổ biến là ánh xạ nội dung tệp để chương trình truy cập như dữ liệu trong bộ nhớ.

Lợi ích có thể gồm:

- Truy cập dữ liệu theo offset mà không cần tự đọc toàn bộ tệp vào một buffer riêng.
- Hệ điều hành có thể nạp các trang khi chúng được truy cập.
- Nhiều tiến trình có thể chia sẻ trang từ cùng tệp theo quyền và chế độ ánh xạ.
- Có thể dùng vùng ánh xạ làm cơ sở cho shared memory hoặc giao tiếp dữ liệu.

Nhưng memory mapping không làm cho tệp trở thành RAM riêng của tiến trình. Truy cập vẫn chịu ảnh hưởng của page fault, quyền, kích thước tệp, lỗi I/O và chính sách lưu trữ.

### 9.1. Ánh xạ riêng và ánh xạ chia sẻ

- **Private mapping:** thay đổi của tiến trình thường được giữ riêng theo ngữ nghĩa COW; không nhất thiết ghi ngược vào tệp gốc.
- **Shared mapping:** thay đổi có thể được quan sát bởi các mapping khác và/hoặc ghi lại vào đối tượng nền theo quy tắc của hệ thống.

Tên API và chi tiết đồng bộ dữ liệu khác nhau giữa các hệ điều hành. Không nên suy ra rằng thay đổi đã xuất hiện trong bộ nhớ là đã bền vững trên thiết bị lưu trữ.

## 10. Bố trí không gian địa chỉ của một tiến trình

Một tiến trình có thể có nhiều vùng ảo phục vụ mục đích khác nhau. Mô hình khái niệm:

```text
Địa chỉ ảo cao
+----------------------------------+
| Vùng stack / các stack thread    |
| (thường tăng theo hướng riêng)   |
+----------------------------------+
| Vùng ánh xạ thư viện / file      |
| Shared memory / vùng ánh xạ khác |
+----------------------------------+
|                                  |
| Khoảng trống địa chỉ             |
|                                  |
+----------------------------------+
| Heap / vùng cấp phát động        |
+----------------------------------+
| Data: biến toàn cục có khởi tạo  |
+----------------------------------+
| BSS: dữ liệu toàn cục zero-init  |
+----------------------------------+
| Text: mã chương trình            |
+----------------------------------+
Địa chỉ ảo thấp
```

Đây chỉ là hình dung thường gặp ở một số hệ thống user space. Vị trí, hướng tăng của stack/heap, vùng thư viện, ASLR, guard page và cách chia vùng phụ thuộc OS, kiến trúc và executable format. Không phải tiến trình nào cũng có đúng các vùng hoặc thứ tự trên.

### 10.1. Text/code segment

Chứa mã thực thi hoặc các vùng mã được ánh xạ từ executable/thư viện. Thường được bảo vệ để tránh ghi ngoài ý muốn; nhiều tiến trình có thể chia sẻ các trang mã giống nhau.

### 10.2. Data và BSS

Các vùng dữ liệu toàn cục hoặc tĩnh có thể được phân thành vùng đã khởi tạo và vùng zero-initialized theo định dạng/ABI. Loader chuẩn bị trạng thái ban đầu phù hợp trước khi ứng dụng chạy.

### 10.3. Heap

Heap là vùng mà bộ cấp phát của chương trình/runtime dùng để quản lý dữ liệu có vòng đời động. Heap logic của allocator không nhất thiết tương ứng một vùng vật lý liên tục; allocator có thể lấy các vùng ảo lớn từ hệ điều hành rồi chia nhỏ thành block.

### 10.4. Stack

Stack thường giữ trạng thái lời gọi, biến cục bộ và thông tin tiếp tục thực thi. Mỗi luồng hệ điều hành thường có stack riêng; user-level thread hoặc coroutine cũng có thể có stack/continuation riêng tùy runtime. Vùng stack có thể có guard page để phát hiện truy cập vượt giới hạn.

## 11. Phân biệt cấp phát bộ nhớ và ánh xạ bộ nhớ

Một lời gọi cấp phát như “cấp 1 MB” ở mức ứng dụng không nhất thiết dẫn tới đúng một lần hệ điều hành cấp 1 MB RAM vật lý.

Có thể có nhiều lớp:

1. Ứng dụng yêu cầu một vùng dữ liệu.
2. Bộ cấp phát của runtime tìm block trống trong heap đã quản lý.
3. Nếu chưa đủ, allocator có thể yêu cầu thêm vùng địa chỉ ảo từ hệ điều hành.
4. Trang vật lý có thể được cấp hoặc nạp theo cơ chế của hệ thống, đôi khi chỉ khi chương trình thực sự chạm tới trang.
5. Allocator quản lý block nhỏ hơn bên trong vùng đã nhận.

Vì vậy cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Application allocation | Vùng dữ liệu mà logic ứng dụng yêu cầu |
| Allocator block | Block mà bộ cấp phát runtime quản lý |
| Virtual memory region | Vùng địa chỉ ảo được đặt trước hoặc ánh xạ |
| Resident page | Trang hiện đang có mặt trong RAM vật lý theo trạng thái hệ thống |
| Physical frame | Đơn vị trang trong bộ nhớ vật lý |

Một vùng địa chỉ ảo lớn chưa chắc đã tiêu thụ lượng RAM vật lý tương ứng. Ngược lại, allocator có thể giữ các trang đã từng dùng dù ứng dụng đã giải phóng block, để tái sử dụng trong tương lai.

## 12. Bảo vệ bộ nhớ và lỗi truy cập

MMU và page table giúp kiểm soát quyền truy cập. Một địa chỉ ảo có thể tồn tại nhưng thao tác vẫn bị từ chối nếu quyền không phù hợp.

Ví dụ:

- Đọc một vùng không được ánh xạ.
- Ghi vào trang chỉ đọc.
- Thực thi dữ liệu ở vùng không có quyền execute.
- User mode truy cập vùng chỉ dành cho kernel/supervisor.
- Truy cập vượt giới hạn của vùng được cấp phát.

Hệ điều hành có thể chuyển lỗi thành signal, exception, mã lỗi hoặc chấm dứt tiến trình theo nền tảng. Một số lỗi do phần cứng phát hiện, số khác do allocator hoặc runtime kiểm tra trước khi truy cập.

### 12.1. Guard page

**Guard page** là trang hoặc vùng địa chỉ được đặt quyền không cho truy cập nhằm phát hiện vượt giới hạn hoặc tạo khoảng cách bảo vệ giữa các vùng. Khi chương trình truy cập vào guard page, MMU phát sinh fault để hệ thống xử lý.

Guard page thường hữu ích quanh stack hoặc vùng bộ nhớ nhạy cảm. Tuy nhiên, nó không thay thế kiểm tra giới hạn trong ứng dụng và không bảo vệ mọi lỗi truy cập.

### 12.2. ASLR và bố trí địa chỉ

**Address Space Layout Randomization (ASLR)** thay đổi vị trí một số vùng trong không gian địa chỉ giữa các lần chạy nhằm làm khó việc dự đoán địa chỉ. ASLR có thể áp dụng cho executable, thư viện, stack, heap hoặc vùng ánh xạ tùy nền tảng.

ASLR hoạt động cùng cơ chế ánh xạ và bảo vệ bộ nhớ. Nó không làm cho mọi con trỏ trở thành an toàn và không thay thế kiểm tra lỗi bộ nhớ; nó chỉ thay đổi bố trí để giảm tính dự đoán của địa chỉ.

## 13. Hiệu năng: locality, TLB và áp lực bộ nhớ

Hiệu năng bộ nhớ không chỉ phụ thuộc lượng RAM mà còn vào cách chương trình truy cập:

- **Spatial locality:** sau khi truy cập một vị trí, chương trình có xu hướng truy cập vị trí gần đó.
- **Temporal locality:** chương trình có xu hướng dùng lại dữ liệu vừa truy cập.
- **TLB locality:** tập trang ảo đang được dùng có thể vừa với TLB hay không.
- **Page fault frequency:** truy cập bao nhiêu lần phải đi qua xử lý fault.
- **Working set:** tập trang mà chương trình thường cần trong một khoảng thời gian.

Nếu working set vượt khả năng giữ trong RAM hoặc hệ thống liên tục phải nạp/đẩy trang, chương trình có thể gặp **thrashing**: phần lớn thời gian dành cho việc di chuyển trang thay vì công việc hữu ích.

Một số yếu tố cần đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Resident Set Size (RSS) | Lượng trang resident gắn với tiến trình theo cách đo của OS |
| Virtual size | Kích thước không gian địa chỉ được dùng/đặt trước theo định nghĩa công cụ |
| Page fault | Số lần phát sinh fault; cần phân biệt major/minor theo nền tảng |
| TLB miss | Lần dịch địa chỉ không tìm thấy mục trong TLB |
| Working set | Tập trang hoạt động trong khoảng quan sát |
| Swap/page-in/page-out | Hoạt động đưa trang vào/ra RAM khi hệ thống hỗ trợ |

Không nên so sánh các chỉ số giữa công cụ hoặc hệ điều hành mà không đọc định nghĩa. RSS, virtual size và lượng bộ nhớ ứng dụng yêu cầu là các đại lượng khác nhau.

## 14. Trường hợp không có bộ nhớ ảo kiểu tiến trình

Không phải mọi chương trình đều chạy trên máy tính có MMU và page table:

- **Bare metal:** firmware có thể dùng bản đồ địa chỉ vật lý cố định, truy cập RAM và thanh ghi thiết bị theo địa chỉ được quy định.
- **Vi điều khiển có MPU nhưng không có MMU:** hệ thống có thể chia vùng và kiểm tra quyền nhưng không dịch một không gian địa chỉ ảo đầy đủ.
- **RTOS:** một số nền tảng có MMU, một số chỉ có MPU hoặc không có cơ chế dịch địa chỉ; mô hình bộ nhớ tùy thiết bị.
- **Máy ảo:** hệ điều hành khách có không gian địa chỉ ảo riêng; lớp ảo hóa còn có thể dịch địa chỉ vật lý khách sang địa chỉ vật lý máy chủ.

Trong môi trường ảo hóa, có thể có nhiều tầng địa chỉ:

```text
Địa chỉ ảo của tiến trình
    -> địa chỉ vật lý khách (guest physical)
    -> địa chỉ vật lý máy chủ (host/system physical)
```

Một số kiến trúc dùng cơ chế dịch phần cứng lồng nhau để hỗ trợ việc này. Không nên nhầm địa chỉ vật lý khách với vị trí RAM vật lý cuối cùng của máy chủ.

## 15. Ví dụ xuyên suốt: hai tiến trình cùng dùng một thư viện

Giả sử hai tiến trình A và B cùng sử dụng thư viện xử lý dữ liệu:

1. Loader ánh xạ các vùng mã thư viện vào không gian địa chỉ của A và B.
2. Hai tiến trình có thể thấy thư viện ở các địa chỉ ảo khác nhau do ASLR hoặc cách bố trí khác nhau.
3. Nếu các trang mã giống nhau và có quyền phù hợp, hệ điều hành có thể ánh xạ cùng các frame vật lý cho cả hai tiến trình.
4. Dữ liệu thay đổi riêng của mỗi tiến trình nằm ở các vùng riêng.
5. Nếu thư viện cần trạng thái dùng chung, hệ thống phải dùng cơ chế chia sẻ rõ ràng thay vì giả định mọi biến của thư viện tự động được chia sẻ.

| Thành phần | Tiến trình A | Tiến trình B | Có thể dùng chung? |
| --- | --- | --- | --- |
| Mã thư viện chỉ đọc | VA A | VA B | Có thể cùng frame vật lý |
| Biến toàn cục có thể ghi | VA riêng A | VA riêng B | Thông thường là riêng |
| Vùng shared memory | Mapping A | Mapping B | Có, nếu cùng ánh xạ vùng |
| Heap ứng dụng | Heap A | Heap B | Không mặc nhiên dùng chung |
| Stack luồng | Stack A | Stack B | Riêng theo luồng/ngữ cảnh |

Ví dụ này cho thấy **không gian địa chỉ riêng và chia sẻ vật lý có thể cùng tồn tại**. Cô lập được xác định bởi ánh xạ và quyền, không chỉ bởi việc hai tiến trình có cùng hay khác địa chỉ ảo.

## 16. Chẩn đoán sự cố liên quan tới bộ nhớ

| Triệu chứng | Lớp cần kiểm tra | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Segmentation/protection fault | Địa chỉ ảo, quyền trang, con trỏ | Địa chỉ nào bị truy cập? Đọc, ghi hay thực thi? Vùng đó có hợp lệ không? |
| Out of memory | Virtual memory, RAM, quota, allocator | Hết không gian ảo, hết RAM, vượt giới hạn tiến trình hay allocator không tìm được block? |
| RSS tăng liên tục | Heap, mapping, cache, page residency | Ứng dụng còn giữ block? Có mapping/handle chưa đóng? Có cache được giữ chủ đích? |
| Startup chậm khi nạp dữ liệu | Page fault, file mapping, I/O | Có nhiều trang phải nạp từ lưu trữ? Có khởi tạo toàn bộ working set? |
| Hiệu năng giảm mạnh theo tải | Working set, TLB, paging, cache locality | Có thrashing, TLB miss tăng hoặc truy cập dữ liệu phân tán? |
| Tiến trình khác không đọc được con trỏ chia sẻ | Không gian địa chỉ riêng | Có dùng địa chỉ ảo của tiến trình gửi thay vì offset/handle chung? |
| Lỗi chỉ xảy ra khi ASLR bật | Giả định địa chỉ cố định hoặc lỗi bộ nhớ | Có hard-code địa chỉ, relocation sai hoặc lỗi khác bị bộc lộ do bố trí thay đổi? |
| Shared mapping thấy dữ liệu cũ | Mapping, đồng bộ, cache/coherence, flush | Dữ liệu đã được công bố đúng thứ tự? Cơ chế chia sẻ và đồng bộ có đúng không? |

Quy trình phân tích:

1. Xác định tiến trình và địa chỉ ảo gây vấn đề.
2. Xác định vùng địa chỉ chứa địa chỉ đó: mã, dữ liệu, heap, stack, mapping hay thiết bị.
3. Xem quyền truy cập và loại thao tác gây fault.
4. Xác định trang có resident, được ánh xạ từ tệp hay được chia sẻ không.
5. Phân biệt lỗi địa chỉ, lỗi quyền, thiếu tài nguyên và lỗi do allocator.
6. Quan sát RSS, virtual size, page fault, working set và hoạt động paging theo công cụ của hệ điều hành.
7. Kiểm tra xem địa chỉ được dùng trong đúng tiến trình/ngữ cảnh hay bị chuyển nhầm giữa các tiến trình.

Không nên kết luận “RAM đầy” chỉ từ một lỗi cấp phát hoặc “con trỏ sai” chỉ từ một page fault. Cần xác định lớp nào từ chối truy cập và vì sao.

## 17. Những nhầm lẫn thường gặp

**“Địa chỉ ảo chính là địa chỉ RAM.”** Không đúng trên hệ thống có MMU. Địa chỉ ảo được dịch sang địa chỉ vật lý theo ánh xạ của ngữ cảnh thực thi.

**“Một địa chỉ ảo giống nhau luôn trỏ tới cùng dữ liệu.”** Không đúng. Hai tiến trình có thể dùng cùng địa chỉ ảo nhưng ánh xạ tới frame vật lý khác nhau.

**“Page fault luôn là lỗi chương trình.”** Không đúng. Demand paging, copy-on-write và memory mapping có thể tạo page fault hợp lệ rồi tiếp tục thực thi.

**“TLB miss đồng nghĩa page fault.”** Không đúng. TLB miss có thể chỉ cần tra page table; page fault cần xử lý vì ánh xạ/trạng thái/quyền không cho phép hoàn tất truy cập ngay.

**“Cấp phát 1 MB nghĩa là dùng ngay 1 MB RAM vật lý.”** Không nhất thiết. Có thể chỉ đặt trước vùng địa chỉ ảo; trang vật lý được cấp hoặc nạp khi truy cập tùy hệ thống.

**“Hai tiến trình cùng ánh xạ một địa chỉ ảo thì chia sẻ bộ nhớ.”** Không đúng. Phải xem chúng có ánh xạ tới cùng frame hoặc cùng đối tượng nền hay không.

**“Mọi hệ thống đều có MMU và virtual memory.”** Không đúng. Firmware, bare metal và một số vi điều khiển có mô hình địa chỉ khác; có thể dùng MPU hoặc bản đồ địa chỉ cố định.

## 18. Tự kiểm tra

**Câu 1.** Chương trình đọc địa chỉ ảo `0x00403ABC` trên hệ thống trang 4 KiB. Page offset là bao nhiêu?

**Trả lời:** `0xABC`, vì 4 KiB bằng `0x1000`, nên 12 bit thấp là offset trong trang.

**Câu 2.** Hai tiến trình cùng truy cập virtual address `0x40000000`. Có chắc chúng đọc cùng dữ liệu không?

**Trả lời:** Không. Mỗi tiến trình có bảng ánh xạ riêng; địa chỉ có thể trỏ tới các frame vật lý khác nhau.

**Câu 3.** Một lần truy cập gây TLB miss nhưng PTE hợp lệ và trang đang resident. Có nhất thiết xảy ra page fault không?

**Trả lời:** Không. Hệ thống có thể tra page table, nạp mục vào TLB rồi tiếp tục.

**Câu 4.** Khi tiến trình ghi vào trang copy-on-write, vì sao có thể phát sinh page fault dù địa chỉ vẫn hợp lệ?

**Trả lời:** Trang ban đầu có thể đang được ánh xạ chỉ đọc để chia sẻ. Fault cho phép hệ điều hành tạo bản sao riêng và cập nhật quyền trước khi tiếp tục ghi.

**Câu 5.** Một con trỏ ảo của tiến trình A được lưu vào shared memory. Tiến trình B có thể dùng nguyên con trỏ đó không?

**Trả lời:** Không bảo đảm. Vùng shared memory có thể được ánh xạ tại base khác trong B. Nên lưu offset tương đối hoặc một định danh theo giao thức chung.

**Câu 6.** Một ứng dụng đặt trước vùng địa chỉ ảo lớn nhưng chỉ chạm vào một phần nhỏ. Có nhất thiết toàn bộ vùng đó chiếm RAM vật lý không?

**Trả lời:** Không. Việc cấp frame và đưa trang vào RAM phụ thuộc cách ánh xạ và chính sách demand paging của hệ thống.

**Ghi nhớ:** **Không gian địa chỉ ảo** là góc nhìn địa chỉ của tiến trình hoặc ngữ cảnh thực thi; **bộ nhớ vật lý** là không gian tài nguyên mà phần cứng sử dụng. MMU và page table ánh xạ trang ảo sang frame, TLB lưu kết quả dịch, còn page fault cho phép hệ điều hành xử lý trang chưa sẵn sàng hoặc truy cập vi phạm. Hiểu sự tách biệt này giúp giải thích cô lập tiến trình, chia sẻ bộ nhớ, cấp phát, hiệu năng và lỗi truy cập trong runtime của chương trình/phần mềm nói chung.
