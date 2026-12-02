# Địa chỉ ảo, địa chỉ vật lý và mục đích của không gian địa chỉ

Khi một chương trình đọc một biến hoặc gọi một hàm, CPU cần biết dữ liệu hay mã lệnh nằm ở đâu trong bộ nhớ. Tuy nhiên, chương trình thường làm việc với **địa chỉ ảo** (*virtual address*), trong khi phần cứng bộ nhớ truy cập RAM thông qua **địa chỉ vật lý** (*physical address*). Đơn vị quản lý bộ nhớ của CPU, phối hợp với hệ điều hành, chuyển đổi giữa hai loại địa chỉ này.

Cơ chế đó tạo nên **không gian địa chỉ ảo** (*virtual address space*) cho mỗi tiến trình. Nó giúp chương trình có một mô hình bộ nhớ riêng, dễ tổ chức và được bảo vệ khỏi các tiến trình khác. Nhờ vậy, nhiều chương trình có thể chạy đồng thời dù cùng sử dụng những giá trị địa chỉ ảo giống nhau.

Bài này thuộc chương **Bộ nhớ ảo** trong lộ trình nền tảng hệ thống máy tính. Trọng tâm là phân biệt địa chỉ ảo với địa chỉ vật lý, hiểu cách phân trang ánh xạ địa chỉ và giải thích vì sao hệ điều hành cần không gian địa chỉ riêng cho từng tiến trình.

## 1. Địa chỉ bộ nhớ là gì?

Địa chỉ là một giá trị dùng để xác định vị trí trong một không gian địa chỉ. Trong hệ thống máy tính hiện đại, bộ nhớ thường được **đánh địa chỉ theo byte** (*byte-addressable*): mỗi địa chỉ trỏ tới một byte. Một biến gồm nhiều byte chiếm một dải địa chỉ liên tiếp theo cách biểu diễn của chương trình.

Ví dụ, nếu một vùng dữ liệu bắt đầu tại địa chỉ 0x1000 và dài 4 byte, các byte của vùng đó có thể nằm tại 0x1000, 0x1001, 0x1002 và 0x1003.

Một địa chỉ cần được hiểu cùng với **không gian địa chỉ** mà nó thuộc về. Giá trị 0x1000 tự nó không nói rằng byte đó nằm ở RAM tại vị trí vật lý nào. Nó có thể là:

- Một địa chỉ ảo mà lệnh của tiến trình đang sử dụng.
- Một địa chỉ vật lý sau khi phần cứng đã dịch địa chỉ.
- Một địa chỉ trong không gian địa chỉ khác, chẳng hạn không gian địa chỉ của thiết bị hoặc một tiến trình khác.

Vì thế, không nên coi mọi con số địa chỉ nhìn thấy trong debugger, con trỏ hoặc tài liệu phần cứng là cùng một loại địa chỉ.

## 2. Địa chỉ ảo và địa chỉ vật lý

**Địa chỉ ảo** là địa chỉ mà mã lệnh đang chạy trong một không gian địa chỉ ảo sử dụng để truy cập bộ nhớ. Con trỏ trong chương trình thông thường chứa một giá trị địa chỉ ảo. CPU tạo ra địa chỉ này khi thực hiện các thao tác như đọc một biến, ghi một phần tử mảng hoặc lấy lệnh tiếp theo.

**Địa chỉ vật lý** là địa chỉ trong không gian địa chỉ vật lý mà phần cứng dùng để xác định vị trí truy cập ở tầng bộ nhớ. Với truy cập RAM thông thường, địa chỉ vật lý xác định vị trí trong bộ nhớ chính. Một số vùng địa chỉ vật lý cũng có thể được dành cho thiết bị hoặc vùng thanh ghi ánh xạ bộ nhớ (*memory-mapped I/O*), tùy kiến trúc và nền tảng.

| Tiêu chí | Địa chỉ ảo | Địa chỉ vật lý |
|---|---|---|
| Ai thường sử dụng? | Mã lệnh của tiến trình, trình biên dịch, runtime và hệ điều hành | Phần cứng bộ nhớ và các thành phần hệ thống cần địa chỉ vật lý |
| Phạm vi | Thuộc một không gian địa chỉ ảo cụ thể | Thuộc không gian địa chỉ vật lý của hệ thống |
| Cách ánh xạ | Được dịch thông qua cấu trúc ánh xạ bộ nhớ và MMU | Xác định vị trí đích sau khi dịch |
| Có thể trùng giá trị giữa các tiến trình? | Có; cùng một giá trị có thể mang ý nghĩa khác trong mỗi tiến trình | Một địa chỉ vật lý tại một thời điểm xác định chỉ định một vị trí trong không gian vật lý |
| Chương trình có cần biết trực tiếp? | Có, thông qua con trỏ và địa chỉ trong không gian của nó | Thường không cần biết trong ứng dụng thông thường |

Một chương trình có thể dùng địa chỉ ảo 0x400000 mà không cần biết dữ liệu tương ứng đang ở khung trang vật lý nào. Hệ điều hành và phần cứng đảm nhiệm việc ánh xạ.

## 3. Không gian địa chỉ ảo của một tiến trình

**Không gian địa chỉ ảo** là tập hợp các địa chỉ ảo mà một tiến trình có thể sử dụng theo kiến trúc CPU và cấu hình hệ điều hành. Nó tạo ra một mô hình bộ nhớ riêng cho tiến trình. Các vùng địa chỉ có thể được ánh xạ tới RAM, tới nội dung tệp, tới vùng dùng chung, tới thiết bị hoặc chưa được ánh xạ.

Một bố cục tiến trình thường có các vùng có mục đích khác nhau:

- **Vùng mã lệnh (*text/code*):** chứa mã máy của chương trình; thường được ánh xạ với quyền đọc và thực thi.
- **Vùng dữ liệu (*data* và *BSS*):** chứa biến toàn cục và biến tĩnh. data thường chứa dữ liệu đã khởi tạo khác 0; BSS dành cho dữ liệu được khởi tạo bằng 0 theo quy ước của định dạng chương trình.
- **Heap:** vùng cấp phát động, ví dụ bộ nhớ được yêu cầu qua malloc trong C hoặc cơ chế cấp phát tương ứng trong runtime.
- **Vùng ánh xạ (*memory mappings*):** có thể chứa thư viện dùng chung, tệp được ánh xạ vào bộ nhớ hoặc các vùng ẩn danh được cấp phát.
- **Stack:** chứa khung lời gọi hàm, biến cục bộ và thông tin phục vụ điều khiển chương trình. Mỗi luồng thường có stack riêng.

Sơ đồ dưới đây chỉ minh họa các vùng khái niệm. Vị trí, chiều phát triển, khoảng trống và cách bố trí cụ thể phụ thuộc hệ điều hành, kiến trúc, trình nạp và cơ chế bảo mật như ASLR.

~~~mermaid
flowchart TB
    TOP["Vùng địa chỉ ảo cao hơn"]
    STACK["Stack của luồng"]
    GAP["Khoảng chưa ánh xạ / vùng dự phòng"]
    MAP["Thư viện dùng chung và memory mappings"]
    HEAP["Heap"]
    DATA["Data và BSS"]
    TEXT["Mã lệnh (text)"]
    BOTTOM["Vùng địa chỉ ảo thấp hơn"]
    TOP --> STACK --> GAP --> MAP --> HEAP --> DATA --> TEXT --> BOTTOM
~~~

Không phải mọi địa chỉ trong không gian ảo đều có thể truy cập. Một tiến trình chỉ được phép sử dụng các vùng đã được ánh xạ hợp lệ và thỏa điều kiện bảo vệ. Việc truy cập một vùng không được ánh xạ hoặc truy cập sai quyền có thể gây ra lỗi trang (*page fault*) và cuối cùng dẫn tới lỗi chương trình nếu hệ điều hành không thể xử lý hợp lệ.

## 4. Vì sao cần không gian địa chỉ riêng?

Không gian địa chỉ ảo mang lại nhiều lợi ích quan trọng.

### Cách ly và bảo vệ tiến trình

Mỗi tiến trình có các ánh xạ và quyền truy cập bộ nhớ riêng. Một tiến trình thông thường không thể tùy ý đọc hoặc ghi dữ liệu riêng của tiến trình khác chỉ bằng cách đoán một địa chỉ. MMU kiểm tra ánh xạ và quyền truy cập trước khi cho phép thao tác bộ nhớ hoàn tất.

Ví dụ, nếu tiến trình A và tiến trình B đều có con trỏ mang giá trị 0x700000, điều đó không có nghĩa là chúng cùng truy cập một byte vật lý. Mỗi tiến trình có thể có bảng trang khác nhau, do đó địa chỉ ảo ấy có thể ánh xạ tới hai khung trang vật lý khác nhau. Quyền đọc, ghi và thực thi cũng có thể khác nhau.

### Che giấu bố trí RAM và hỗ trợ di chuyển

Chương trình có thể được nạp tại các vị trí vật lý khác nhau mà vẫn dùng cùng bố cục địa chỉ ảo. Hệ điều hành thay đổi ánh xạ để liên kết địa chỉ ảo với nơi dữ liệu thực sự nằm. Chương trình không cần tự tính vị trí RAM của từng biến.

Điều này cũng giúp hệ điều hành bố trí các trang vật lý không liên tiếp trong khi vẫn trình bày cho tiến trình một vùng địa chỉ ảo liên tục.

### Hỗ trợ dùng chung bộ nhớ

Hai hoặc nhiều tiến trình có thể ánh xạ các địa chỉ ảo khác nhau tới cùng một trang vật lý. Cách này được dùng cho thư viện dùng chung, vùng bộ nhớ chia sẻ giữa các tiến trình và một số cơ chế tối ưu khi tạo tiến trình.

Với cơ chế *copy-on-write* (COW), các tiến trình ban đầu có thể cùng tham chiếu trang chỉ đọc. Khi một tiến trình cần ghi, hệ điều hành tạo một bản sao riêng khi cần thiết và cập nhật ánh xạ. Nhờ vậy, hệ thống tránh sao chép dữ liệu ngay từ đầu khi chưa có thay đổi.

### Cấp phát linh hoạt và hỗ trợ bộ nhớ lớn hơn RAM đang dùng

Không gian địa chỉ có thể lớn và thưa: chỉ một phần các vùng địa chỉ được ánh xạ hoặc đang cư trú trong RAM tại một thời điểm. Hệ điều hành có thể nạp trang khi cần, thu hồi trang ít được dùng hoặc dùng tệp làm nơi lưu nội dung trang. Đây là một phần của cơ chế bộ nhớ ảo và phân trang theo nhu cầu (*demand paging*).

Điều đó **không có nghĩa** máy tính có thể truy cập vô hạn bộ nhớ hoặc mọi byte trong không gian ảo đều đang nằm trên RAM. Dung lượng có thể sử dụng bị giới hạn bởi kiến trúc, cấu hình hệ điều hành, tài nguyên lưu trữ và chính sách cấp phát.

## 5. Phân trang: chia địa chỉ thành số trang và độ lệch

Một cách triển khai phổ biến của bộ nhớ ảo là **phân trang** (*paging*). Không gian địa chỉ ảo được chia thành các khối có kích thước cố định gọi là **trang** (*page*). Bộ nhớ vật lý được chia thành các khối cùng kích thước gọi là **khung trang** (*page frame* hoặc *frame*).

Trang ảo và khung trang có cùng kích thước, nên một trang có thể được ánh xạ tới một khung trang vật lý. Các trang của cùng một tiến trình không bắt buộc nằm trong những khung liên tiếp.

Địa chỉ ảo được chia thành hai phần:

\[
\text{VA}=(\text{VPN},\text{offset})
\]

Trong đó:

- **VPN** (*virtual page number*): số hiệu trang ảo.
- **Offset**: độ lệch byte bên trong trang.

Khi trang có kích thước \(2^k\) byte, offset chiếm \(k\) bit thấp của địa chỉ. Những bit còn lại tạo thành VPN trong mô hình địa chỉ đơn giản.

Sau khi tra cứu ánh xạ, phần cứng lấy **PFN** (*physical frame number*) của khung trang tương ứng. Địa chỉ vật lý được tạo bằng cách ghép PFN với cùng offset:

\[
\text{PA}=(\text{PFN},\text{offset})
\]

Offset không đổi trong quá trình dịch vì byte cần truy cập vẫn nằm ở cùng vị trí tương đối bên trong trang.

~~~mermaid
flowchart LR
    VA["Địa chỉ ảo"] --> SPLIT["Tách VPN và offset"]
    SPLIT --> VPN["VPN"]
    SPLIT --> OFF["Offset"]
    VPN --> PT["Tra bảng trang"]
    PT --> PFN["PFN"]
    PFN --> JOIN["Ghép PFN với offset"]
    OFF --> JOIN
    JOIN --> PA["Địa chỉ vật lý"]
~~~

## 6. Ví dụ dịch một địa chỉ ảo sang địa chỉ vật lý

Giả sử hệ thống dùng trang có kích thước **4 KiB**:

\[
4\text{ KiB}=4096\text{ byte}=2^{12}\text{ byte}=0x1000.
\]

Do đó offset chiếm 12 bit thấp. Xét địa chỉ ảo:

~~~text
VA = 0x00012345
~~~

Ta tách địa chỉ:

~~~text
VPN    = 0x12
offset = 0x345
~~~

Giả sử bảng trang của tiến trình cho biết trang ảo 0x12 đang ánh xạ tới khung trang vật lý 0x2A. Khi đó:

~~~text
PFN    = 0x2A
offset = 0x345
PA     = 0x2A345
~~~

Có thể kiểm tra bằng công thức:

\[
\begin{aligned}
\text{PA}
&=\text{PFN}\times\text{page size}+\text{offset}\\
&=0x2A\times0x1000+0x345\\
&=0x2A345.
\end{aligned}
\]

Đây là ví dụ minh họa cho một ánh xạ hợp lệ. Trong hệ thống thật, PFN và quyền truy cập được lấy từ cấu trúc bảng trang do hệ điều hành quản lý; chương trình không tự chọn PFN.

### Nhiều trang ảo có thể nằm ở các khung vật lý rời rạc

Giả sử ba trang ảo liên tiếp của một tiến trình được ánh xạ như sau:

| Trang ảo (VPN) | Khung vật lý (PFN) | Nhận xét |
|---:|---:|---|
| 0x10 | 0x08 | Khung vật lý thứ nhất |
| 0x11 | 0x2A | Khung không liền kề |
| 0x12 | 0x05 | Khung ở vị trí khác |

Đối với chương trình, các địa chỉ ảo trong ba trang vẫn liên tiếp. Phần cứng dịch từng địa chỉ thông qua ánh xạ tương ứng. Nhờ đó, hệ điều hành không cần tìm một vùng RAM vật lý liên tục đủ lớn cho toàn bộ vùng ảo của tiến trình.

## 7. Bảng trang và MMU thực hiện việc dịch như thế nào?

**Bảng trang** (*page table*) là cấu trúc dữ liệu mô tả cách các trang ảo ánh xạ tới khung trang vật lý và các thuộc tính bảo vệ đi kèm. Hệ điều hành tạo lập, cập nhật cấu trúc này; phần cứng dùng nó để dịch địa chỉ khi tiến trình truy cập bộ nhớ.

Một mục bảng trang (*page-table entry*, PTE) thường chứa hoặc dẫn tới các thông tin như:

- Số hiệu khung trang vật lý hoặc thông tin về trang.
- Bit hiện diện/hợp lệ, cho biết trang có đang được ánh xạ theo cách có thể truy cập hay không.
- Quyền đọc, ghi và thực thi.
- Thông tin đặc quyền, chẳng hạn trang chỉ được truy cập ở chế độ kernel.
- Các bit trạng thái phục vụ quản lý như đã được truy cập hoặc đã bị ghi, tùy kiến trúc.

**MMU** (*Memory Management Unit*) là đơn vị phần cứng quản lý việc dịch địa chỉ và kiểm tra quyền. Với cơ chế phân trang, luồng xử lý khái quát như sau:

1. CPU tạo địa chỉ ảo từ lệnh đang thực thi.
2. MMU kiểm tra **TLB** (*Translation Lookaside Buffer*), bộ nhớ đệm nhỏ lưu các bản dịch địa chỉ gần đây.
3. Nếu TLB có mục phù hợp và quyền truy cập hợp lệ, MMU dùng PFN đã lưu để tạo địa chỉ vật lý.
4. Nếu TLB không có mục phù hợp, phần cứng thực hiện *page-table walk* (duyệt bảng trang) để tìm ánh xạ. Bản dịch có thể được đưa vào TLB để dùng lại.
5. Nếu không có ánh xạ hợp lệ hoặc quyền truy cập bị vi phạm, CPU phát sinh ngoại lệ liên quan tới bộ nhớ, thường được gọi là *page fault*.

~~~mermaid
flowchart TD
    CPU["CPU tạo địa chỉ ảo"] --> TLB["Tra cứu TLB"]
    TLB --> HIT{"Có bản dịch hợp lệ?"}
    HIT -->|Có| CHECK["Kiểm tra quyền"]
    HIT -->|Không| WALK["Duyệt bảng trang"]
    WALK --> FOUND{"Có ánh xạ hợp lệ?"}
    FOUND -->|Có| FILL["Cập nhật TLB"]
    FILL --> CHECK
    FOUND -->|Không| FAULT["Page fault / ngoại lệ"]
    CHECK --> ALLOW{"Được phép truy cập?"}
    ALLOW -->|Có| PHYS["Tạo địa chỉ vật lý"]
    ALLOW -->|Không| FAULT
    PHYS --> MEM["Truy cập bộ nhớ"]
~~~

Một **TLB miss không đồng nghĩa với page fault**. TLB miss chỉ cho biết bản dịch chưa có trong bộ nhớ đệm TLB; bảng trang vẫn có thể chứa ánh xạ hợp lệ. Page fault xảy ra khi việc dịch hoặc kiểm tra quyền phát hiện một tình huống cần xử lý đặc biệt.

Khi có page fault, hệ điều hành có thể:

- Nạp nội dung trang từ tệp hoặc vùng lưu trữ hỗ trợ nếu đây là trang hợp lệ nhưng chưa cư trú trong RAM.
- Cấp phát một trang vật lý mới và thiết lập ánh xạ, ví dụ cho một vùng bộ nhớ được cấp phát theo nhu cầu.
- Thực hiện sao chép trang khi ghi nếu ánh xạ đang dùng copy-on-write.
- Từ chối truy cập và kết thúc tiến trình hoặc chuyển lỗi tới chương trình nếu địa chỉ không hợp lệ hay vi phạm quyền.

Vì vậy, page fault **không phải lúc nào cũng là lỗi chương trình**. Một số page fault là cơ chế bình thường để hệ điều hành nạp hoặc chuẩn bị trang. Kết quả xử lý phụ thuộc nguyên nhân gây fault và chính sách của hệ điều hành.

## 8. Bảng trang nhiều cấp và lý do cần TLB

Nếu dùng một bảng trang phẳng cho toàn bộ không gian địa chỉ lớn, cấu trúc này có thể chiếm nhiều bộ nhớ, kể cả khi tiến trình chỉ sử dụng một số vùng nhỏ. Hệ thống thường dùng **bảng trang nhiều cấp** (*multi-level page table*) hoặc các cấu trúc tương tự để chỉ cần tạo những nhánh phục vụ các vùng đang được ánh xạ.

Ở mô hình nhiều cấp, các bit của VPN được chia thành các phần chỉ mục. Phần cứng dùng từng phần để đi qua các cấp bảng cho đến khi tìm được mục cuối chứa PFN và thuộc tính trang. Số cấp và cách chia bit phụ thuộc kiến trúc CPU.

Ví dụ khái niệm:

~~~mermaid
flowchart TD
    VA["Địa chỉ ảo: VPN + offset"] --> L1["Chỉ mục cấp 1"]
    L1 --> L2["Bảng trang cấp 2"]
    L2 --> L3["Bảng trang cấp cuối"]
    L3 --> PTE["PTE: PFN + quyền"]
    PTE --> PA["Địa chỉ vật lý: PFN + offset"]
~~~

Việc duyệt bảng trang có thể cần nhiều lần đọc bộ nhớ. **TLB** giảm chi phí này bằng cách lưu lại một số bản dịch gần đây. Nếu chương trình thường truy cập một tập trang nhỏ trong một khoảng thời gian, nhiều lần truy cập có thể tìm thấy bản dịch trong TLB và tránh phải duyệt bảng trang từ đầu.

Khi hệ điều hành thay đổi ánh xạ, các mục TLB liên quan phải được cập nhật hoặc vô hiệu hóa theo quy tắc của kiến trúc. Nếu không, CPU có thể dùng bản dịch cũ. Việc chuyển giữa các tiến trình cũng cần bảo đảm bản dịch thuộc đúng không gian địa chỉ; một số kiến trúc hỗ trợ mã định danh không gian địa chỉ để giảm việc phải xóa toàn bộ TLB ở mỗi lần chuyển.

## 9. Hai tiến trình có cùng địa chỉ ảo nhưng khác địa chỉ vật lý

Giả sử tiến trình A và B đều đọc địa chỉ ảo 0x00401000. Bảng trang có thể ánh xạ như sau:

| Tiến trình | Địa chỉ ảo | Trang ảo | Khung vật lý |
|---|---|---:|---:|
| A | 0x00401000 | 0x401 | 0x120 |
| B | 0x00401000 | 0x401 | 0x8C0 |

Với trang 4 KiB trong ví dụ, hai tiến trình dùng cùng offset trong trang nhưng truy cập hai khung vật lý khác nhau. Cùng một giá trị con trỏ vì thế có thể chỉ tới hai nội dung hoàn toàn khác nhau.

Ngược lại, nếu hệ điều hành muốn chia sẻ một vùng dữ liệu, nó có thể ánh xạ cùng khung vật lý vào hai không gian địa chỉ. Khi đó địa chỉ ảo của hai tiến trình thậm chí có thể khác nhau nhưng cùng tham chiếu một dữ liệu vật lý.

Điểm cốt lõi là **ánh xạ**, chứ không phải giá trị số của địa chỉ ảo, quyết định byte vật lý nào được truy cập.

## 10. Quyền truy cập: đọc, ghi và thực thi

Không gian địa chỉ ảo còn là nền tảng để áp dụng bảo vệ bộ nhớ. Các mục ánh xạ thường gắn với quyền truy cập, chẳng hạn:

- **Read:** cho phép đọc nội dung.
- **Write:** cho phép thay đổi nội dung.
- **Execute:** cho phép CPU lấy và thực thi lệnh từ vùng đó.
- **User/Supervisor:** quy định vùng có thể được truy cập từ chế độ người dùng hay chỉ ở chế độ đặc quyền.

Ví dụ, vùng mã lệnh thường được ánh xạ để đọc và thực thi nhưng không cho ghi; vùng dữ liệu có thể cho đọc và ghi nhưng không cho thực thi. Cách đặt quyền cụ thể phụ thuộc hệ điều hành và kiến trúc.

Các quyền này hỗ trợ nguyên tắc đặc quyền tối thiểu: một lỗi ghi nhầm vào vùng mã lệnh hoặc truy cập dữ liệu kernel từ user mode có thể bị phần cứng chặn. Chúng cũng góp phần giảm khả năng khai thác lỗi bộ nhớ.

## 11. Phân biệt các khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Không nên nhầm với |
|---|---|---|
| Không gian địa chỉ ảo | Tập địa chỉ ảo và các vùng được tiến trình sử dụng | Toàn bộ RAM vật lý |
| Trang (*page*) | Khối cố định trong không gian địa chỉ ảo | Khung trang vật lý |
| Khung trang (*frame*) | Khối vật lý có kích thước bằng trang | Một biến hoặc một tiến trình |
| Bảng trang (*page table*) | Cấu trúc lưu ánh xạ và thuộc tính trang | TLB |
| TLB | Bộ nhớ đệm bản dịch địa chỉ | Bảng trang đầy đủ |
| TLB miss | Không tìm thấy bản dịch trong TLB | Page fault |
| Page fault | Ngoại lệ khi ánh xạ hoặc quyền truy cập cần xử lý | Luôn là lỗi nghiêm trọng của ứng dụng |
| Địa chỉ vật lý | Địa chỉ sau bước dịch | Địa chỉ mà con trỏ ứng dụng mặc nhiên chứa |

Một nhầm lẫn khác là cho rằng không gian địa chỉ ảo càng rộng thì máy tính có lượng RAM tương ứng. Độ rộng địa chỉ mô tả khả năng biểu diễn địa chỉ theo kiến trúc; số bit được triển khai, vùng địa chỉ hợp lệ, giới hạn của hệ điều hành và lượng RAM lắp đặt là các yếu tố khác nhau. Một kiến trúc 64 bit không có nghĩa mọi tiến trình đều được cấp toàn bộ \(2^{64}\) byte.

## 12. Tình huống thực tế: con trỏ của chương trình được dịch ra sao?

Giả sử một chương trình có con trỏ p trỏ tới một phần tử trong mảng. Khi CPU thực hiện lệnh đọc nội dung tại p, quá trình khái quát là:

1. Chương trình cung cấp giá trị con trỏ trong không gian địa chỉ ảo của tiến trình.
2. CPU tạo địa chỉ ảo cần đọc, có thể gồm cả phép tính địa chỉ dựa trên thanh ghi và độ lệch.
3. MMU tra TLB hoặc bảng trang để tìm khung vật lý và kiểm tra quyền đọc.
4. Nếu ánh xạ hợp lệ, phần cứng tạo địa chỉ vật lý và truy cập dữ liệu.
5. Nếu trang chưa sẵn sàng hoặc quyền không phù hợp, ngoại lệ được chuyển cho hệ điều hành để xử lý.

Đoạn mã C sau minh họa cách chương trình sử dụng con trỏ mà không phải tự biết khung trang vật lý:

~~~c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int *p = malloc(4 * sizeof *p);
    if (p == NULL) {
        return 1;
    }

    p[0] = 10;
    p[1] = 20;
    printf("%d\n", p[0] + p[1]);

    free(p);
    return 0;
}
~~~

Trong ví dụ, p là con trỏ được chương trình dùng trong không gian địa chỉ ảo. malloc yêu cầu runtime và hệ điều hành cung cấp vùng nhớ phù hợp; các trang vật lý hỗ trợ vùng đó có thể được cấp phát hoặc đưa vào RAM theo cơ chế của hệ thống. Mã C không cần tính PFN hay ghép địa chỉ vật lý.

## 13. Những giới hạn cần nhớ

Không gian địa chỉ ảo là một lớp trừu tượng mạnh, nhưng không loại bỏ các giới hạn phần cứng và hệ điều hành:

- Dịch địa chỉ và kiểm tra quyền có chi phí; TLB giúp giảm chi phí thường gặp.
- Bảng trang cần bộ nhớ để lưu ánh xạ, và hệ điều hành phải quản lý chúng khi cấp phát, thu hồi hoặc thay đổi quyền.
- Nếu hệ thống thiếu RAM, việc nạp và đưa trang ra vùng lưu trữ có thể làm tăng độ trễ đáng kể.
- Truy cập không hợp lệ hoặc vi phạm quyền vẫn có thể làm chương trình lỗi.
- Kích thước trang lớn có thể giảm chi phí quản lý và tăng hiệu quả TLB trong một số trường hợp, nhưng cũng có thể làm tăng lãng phí do cấp phát theo khối lớn.
- Không phải mọi địa chỉ vật lý đều tương ứng với RAM khả dụng cho ứng dụng; một số vùng có ý nghĩa phần cứng đặc biệt.

Khi phân tích hiệu năng, cần phân biệt thời gian truy cập khi TLB hit, chi phí page-table walk khi TLB miss và chi phí xử lý page fault. Đây là ba tình huống có mức chi phí rất khác nhau.

## 14. Cách suy luận khi gặp một bài toán dịch địa chỉ

Khi được cung cấp địa chỉ ảo, kích thước trang và bảng ánh xạ, hãy làm theo trình tự:

1. **Xác định kích thước trang.** Nếu trang có kích thước \(2^k\) byte, offset có \(k\) bit.
2. **Tách địa chỉ ảo.** Các bit thấp tạo offset; phần còn lại là VPN.
3. **Tra ánh xạ.** Tìm VPN trong bảng trang để lấy PFN và kiểm tra trạng thái/quyền.
4. **Tạo địa chỉ vật lý.** Ghép PFN với offset hoặc tính \(\text{PFN}\times\text{page size}+\text{offset}\).
5. **Xét trường hợp không hợp lệ.** Nếu không có ánh xạ hoặc quyền không cho phép, không được tự tạo địa chỉ vật lý; cần xét cơ chế page fault.

**Ghi nhớ:** Chương trình dùng địa chỉ ảo trong không gian địa chỉ của chính nó. MMU dịch địa chỉ ảo thành địa chỉ vật lý dựa trên bảng trang và quyền truy cập; TLB lưu các bản dịch thường dùng để tăng tốc. Cách tổ chức này tạo ra sự cách ly, bảo vệ, chia sẻ và linh hoạt trong cấp phát bộ nhớ, đồng thời cho phép hệ điều hành quản lý RAM mà không buộc mỗi chương trình phải biết bố trí vật lý thực tế.
