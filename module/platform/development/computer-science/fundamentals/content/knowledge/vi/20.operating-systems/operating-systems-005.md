# Không gian địa chỉ, bộ nhớ ảo và bảo vệ bộ nhớ

Khi hai chương trình cùng sử dụng địa chỉ có dạng 0x1000, điều đó **không có nghĩa chúng đang đọc cùng một ô RAM vật lý**. Trong một hệ điều hành hiện đại, mỗi tiến trình thường nhìn thấy **không gian địa chỉ ảo** riêng. CPU và hệ điều hành phối hợp ánh xạ địa chỉ mà chương trình sử dụng tới dữ liệu thực tế, đồng thời kiểm tra quyền đọc, ghi và thực thi.

Cơ chế ấy là nền tảng cho nhiều khả năng quan trọng: nhiều ứng dụng chạy cùng lúc mà không tùy tiện đọc dữ liệu của nhau; chỉ nạp những phần tệp khi thực sự cần; chia sẻ thư viện và dữ liệu có kiểm soát; tạo tiến trình con hiệu quả bằng copy-on-write; và xử lý các trường hợp thiếu RAM. Nó cũng giải thích tại sao **trang nhớ bị lỗi (page fault)** không nhất thiết có nghĩa ổ đĩa hỏng, tại sao có thể cấp phát một vùng địa chỉ lớn mà chưa chiếm từng ấy RAM, và tại sao một chương trình có lỗi con trỏ có thể bị hệ điều hành chấm dứt.

Bài thuộc chương **Hệ điều hành** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung gắn tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với cách chương trình vận hành trên hệ điều hành, phần cứng, mạng, cơ sở dữ liệu và những ứng dụng thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **địa chỉ ảo**, **địa chỉ vật lý**, **không gian địa chỉ tiến trình** và **dữ liệu được cấp phát**.
2. Giải thích tại sao nhiều tiến trình có thể sử dụng **cùng giá trị địa chỉ ảo** nhưng truy cập những vùng nhớ khác nhau.
3. Mô tả sự phối hợp giữa CPU, **MMU**, **TLB**, **bảng trang** và hệ điều hành.
4. Tách địa chỉ thành **số trang ảo** và **độ dời trong trang** để thực hiện phép dịch địa chỉ đơn giản.
5. Hiểu cách bảng trang biểu diễn ánh xạ, trạng thái hiện diện và **quyền truy cập**.
6. Phân biệt **TLB miss** với **page fault**, và **page fault hợp lệ** với **vi phạm bảo vệ**.
7. Mô tả cơ chế **demand paging**, **demand-zero**, **copy-on-write** và **file-backed mapping**.
8. Phân biệt **virtual size, committed memory, resident set, page cache** và **swap**.
9. Giải thích các quyền **read/write/execute**, cách ly user/kernel, guard page và những nguyên tắc như W^X.
10. Hiểu **ASLR** là một lớp giảm thiểu rủi ro, không phải bảo đảm an toàn tuyệt đối.
11. Nêu vai trò của **mmap**, bộ cấp phát động, stack, heap và thời gian sống của đối tượng.
12. Phân tích chi phí page fault, TLB miss, thay thế trang và tình trạng thrashing.
13. Hiểu rủi ro khi nhiều luồng chia sẻ không gian địa chỉ, trong khi tiến trình khác thường được cách ly.
14. Phân tích ảnh hưởng của bộ nhớ ảo tới database, máy chủ web và xử lý dữ liệu lớn.
15. Đọc lỗi liên quan bộ nhớ và chọn cách đo/kiểm thử phù hợp, không chỉ phỏng đoán từ lượng RAM hiển thị.

## 2. Vì sao chương trình cần một không gian địa chỉ?

Xét hai tiến trình:

~~~text
Tiến trình A: dùng địa chỉ ảo 0x1000 để đọc biến riêng
Tiến trình B: dùng địa chỉ ảo 0x1000 để đọc biến riêng
~~~

Cùng giá trị địa chỉ **0x1000**, nhưng hai tiến trình có thể được ánh xạ tới hai vùng RAM vật lý khác nhau. Trong nhiều hệ điều hành, việc bảo vệ và ánh xạ được quản lý theo **ngữ cảnh địa chỉ của tiến trình**.

Nếu ứng dụng được phép sử dụng trực tiếp mọi địa chỉ vật lý, một lỗi trong chương trình A có thể ghi đè dữ liệu của B hoặc của kernel. Hệ thống đa nhiệm khó vừa an toàn vừa linh hoạt.

Không gian địa chỉ ảo giúp hệ điều hành:

- **Cách ly:** mỗi tiến trình nhìn thấy những ánh xạ được cấp quyền cho mình.
- **Linh hoạt bố trí:** chương trình không phải biết vị trí RAM vật lý cố định.
- **Bảo vệ:** trang có quyền đọc, ghi và thực thi khác nhau.
- **Chia sẻ có kiểm soát:** một trang vật lý có thể được ánh xạ vào nhiều không gian địa chỉ.
- **Nạp theo nhu cầu:** không nhất thiết phải đưa mọi byte của tệp vào RAM ngay khi mở.
- **Quản lý bộ nhớ hữu hạn:** thu hồi trang, dùng file-backed mapping hoặc swap khi thích hợp.

Đây là các khả năng thường gặp, **không phải lời hứa hệ điều hành luôn có RAM đủ cho mọi phép cấp phát**.

## 3. Địa chỉ ảo và địa chỉ vật lý

**Địa chỉ ảo (virtual address)** là giá trị địa chỉ mà một tiến trình sử dụng theo mô hình máy. **Địa chỉ vật lý (physical address)** xác định vị trí trong không gian địa chỉ vật lý mà phần cứng có thể truy cập, thường liên quan tới DRAM nhưng không nhất thiết mọi địa chỉ vật lý đều là RAM thông thường.

~~~mermaid
flowchart LR
    A["Tiến trình A: VA 0x1000"] --> MAPA["Ánh xạ của A"]
    B["Tiến trình B: VA 0x1000"] --> MAPB["Ánh xạ của B"]
    MAPA --> PA["Khung vật lý số 21"]
    MAPB --> PB["Khung vật lý số 87"]
~~~

Sơ đồ biểu diễn **hai ánh xạ độc lập**. Số khung chỉ là ví dụ, không phải địa chỉ thật của một máy.

### 3.1. Địa chỉ là số, nhưng ý nghĩa còn phụ thuộc ngữ cảnh

Một địa chỉ ảo chỉ có thể được diễn giải đầy đủ khi biết:

- Không gian địa chỉ/tiến trình đang thực thi.
- Ánh xạ còn hợp lệ hay đã thay đổi.
- Quyền truy cập được yêu cầu.
- Chế độ đặc quyền và những cơ chế bảo vệ liên quan.
- Kiến trúc CPU và cấu hình quản lý bộ nhớ.

**Cùng một con số địa chỉ không đồng nghĩa cùng một đối tượng hay vùng RAM.**

### 3.2. Ánh xạ không nhất thiết tồn tại

Một địa chỉ ảo có thể:

- Được ánh xạ tới một trang vật lý hợp lệ.
- Được dự trữ nhưng chưa có trang vật lý tương ứng.
- Là một phần ánh xạ tệp cần nạp khi được truy cập.
- Không thuộc vùng hợp lệ nào.
- Có ánh xạ nhưng thao tác hiện tại **không đủ quyền**.

Do đó, truy cập một địa chỉ có thể thành công, gây page fault hợp lệ hoặc bị từ chối.

## 4. Phân biệt địa chỉ, ô nhớ và đối tượng

Hãy nhìn ví dụ Python:

~~~python
scores = [70, 80, 90]
alias = scores
alias.append(100)

print(scores)  # [70, 80, 90, 100]
~~~

Hai tên Python **scores** và **alias** cùng tham chiếu một list. Đây là **chia sẻ đối tượng** ở cấp ngôn ngữ.

Nó **không phải** một ví dụ về hai tiến trình khác nhau cùng ánh xạ một trang RAM. Hai khái niệm nằm ở hai tầng:

| Tầng | Khái niệm | Ý nghĩa |
| --- | --- | --- |
| Ngôn ngữ | Tên, tham chiếu, object identity | Những tên nào trỏ tới đối tượng nào? |
| Runtime | Cấp phát và quản lý vùng nhớ | Đối tượng được đặt và giải phóng ra sao? |
| Hệ điều hành | Không gian địa chỉ ảo | Trang ảo nào được ánh xạ và cấp quyền? |
| Phần cứng | Địa chỉ vật lý và cache | CPU/thiết bị thực sự truy cập dữ liệu ở đâu? |

**Không dùng id() trong Python làm bằng chứng tổng quát về địa chỉ RAM vật lý.** Ý nghĩa và cách hiện thực id() phụ thuộc runtime; kể cả một địa chỉ máy ảo cũng không tự là địa chỉ vật lý.

## 5. Tiến trình và luồng nhìn bộ nhớ như thế nào?

Một **tiến trình (process)** thường có không gian địa chỉ ảo riêng. Các **luồng (threads)** trong cùng một tiến trình thông thường chia sẻ không gian địa chỉ của tiến trình đó, nhưng có ngữ cảnh thực thi và stack riêng.

~~~text
Tiến trình A
├── Không gian địa chỉ A
│   ├── Mã, heap, ánh xạ tệp
│   ├── Stack của thread A1
│   └── Stack của thread A2
└── Hai thread có thể truy cập dữ liệu dùng chung

Tiến trình B
└── Không gian địa chỉ B, cách ly với A theo chính sách OS
~~~

### 5.1. Riêng địa chỉ không đồng nghĩa tuyệt đối không chia sẻ

Hệ điều hành có thể ánh xạ cùng một trang vật lý vào hai tiến trình khi được cho phép, ví dụ **thư viện chia sẻ**, **shared memory** hoặc **file-backed mapping**.

### 5.2. Shared address space không làm chương trình tự thread-safe

Hai thread có thể đọc–sửa–ghi cùng một biến:

~~~text
Thread 1 đọc counter = 5
Thread 2 đọc counter = 5
Thread 1 ghi 6
Thread 2 ghi 6
Kết quả cuối có thể là 6 thay vì 7
~~~

Bộ nhớ ảo bảo vệ **quyền truy cập tới trang**, không tự làm mọi thao tác nghiệp vụ giữa các thread thành nguyên tử. Vẫn cần lock, atomic operation hoặc mô hình đồng bộ thích hợp.

### 5.3. Cách ly còn phụ thuộc quyền

Mô hình tiến trình riêng làm một tiến trình thường không thể tùy tiện đọc bộ nhớ tiến trình khác. Nhưng hệ điều hành có các cơ chế có kiểm soát cho debug, truy cập tiến trình, shared mapping và các đặc quyền quản trị. **Cách ly không có nghĩa tuyệt đối không thể trao đổi dữ liệu**.

## 6. Không gian địa chỉ có những vùng nào?

Một không gian địa chỉ tiến trình thường có thể chứa:

~~~text
Không gian địa chỉ ảo (mô hình, không theo địa chỉ cố định)
+-----------------------------------------------+
| Các vùng mã thực thi / thư viện được ánh xạ    |
+-----------------------------------------------+
| Dữ liệu tĩnh và dữ liệu runtime                |
+-----------------------------------------------+
| Heap và các vùng cấp phát động                 |
+-----------------------------------------------+
| Ánh xạ file, shared memory và các vùng khác    |
+-----------------------------------------------+
| Stack thực thi của một hoặc nhiều thread       |
+-----------------------------------------------+
| Các khoảng chưa ánh xạ, guard pages            |
+-----------------------------------------------+
~~~

**Không có thứ tự địa chỉ duy nhất** áp dụng cho mọi OS/CPU/runtime. Cách bố trí có thể thay đổi vì ASLR, cấu hình hệ thống, loader, bộ cấp phát và nhiều yếu tố khác.

### 6.1. Vùng mã

Vùng chứa mã thực thi có thể được ánh xạ từ tệp chương trình hoặc thư viện, với quyền phù hợp.

### 6.2. Vùng dữ liệu

Dữ liệu toàn cục/tĩnh và các vùng quản lý khác có thể được ánh xạ với quyền khác nhau.

### 6.3. Heap

Heap là khái niệm cấp phát động, thường được runtime hoặc allocator quản lý. Nó **không phải heap data structure** dùng cho hàng đợi ưu tiên.

### 6.4. Stack

Stack quản lý trạng thái lời gọi và dữ liệu liên quan theo cơ chế runtime. Không nên khẳng định mọi biến local nằm trên native stack: trình biên dịch có thể dùng thanh ghi, còn Python lưu các đối tượng theo quy tắc quản lý runtime.

### 6.5. Vùng chưa ánh xạ

Không gian địa chỉ có thể chứa khoảng trống; đọc/ghi tại đó có thể gây lỗi truy cập. **Có địa chỉ số học** không có nghĩa **địa chỉ đó hợp lệ để sử dụng**.

## 7. Trang ảo và khung trang vật lý

Bộ nhớ ảo thường được tổ chức theo **trang (page)**. RAM thường được quản lý theo những **khung trang vật lý (page frames)** có kích thước tương ứng.

Một trang có thể là 4 KiB trong nhiều cấu hình, nhưng kiến trúc và OS có thể hỗ trợ nhiều cỡ khác, ví dụ trang lớn hoặc huge pages.

Nếu dùng kích thước trang \(P=4096\) byte:

\[
VPN=\left\lfloor\frac{VA}{P}\right\rfloor,\qquad
offset=VA\bmod P.
\]

Trong đó:

- **VA:** địa chỉ ảo.
- **VPN:** virtual page number.
- **offset:** độ dời bên trong trang.
- **PFN:** physical frame number được ánh xạ tới VPN.

Khi có ánh xạ hợp lệ và quyền phù hợp:

\[
PA=PFN\times P+offset.
\]

### 7.1. Ví dụ tính tay

Cho:

- Kích thước trang \(P=4096\) byte.
- Địa chỉ ảo \(VA=10\,000\).
- Trang ảo số 2 ánh xạ tới khung vật lý số 7.

Ta có:

\[
VPN=\lfloor10000/4096\rfloor=2,
\]

\[
offset=10000-2\times4096=1808,
\]

\[
PA=7\times4096+1808=30480.
\]

**Độ dời được giữ nguyên**, còn số trang ảo được thay bằng số khung vật lý tương ứng.

### 7.2. Ví dụ truy cập không hợp lệ

Nếu trang ảo số 2 **không có ánh xạ hợp lệ**, hoặc chỉ được cấp quyền đọc trong khi CPU yêu cầu ghi, phép tính địa chỉ không thể được dùng như một thao tác truy cập thành công. Cơ chế quản lý bộ nhớ sẽ tạo sự kiện lỗi/bảo vệ để xử lý.

## 8. Bảng trang (page table) là gì?

**Bảng trang** lưu thông tin ánh xạ và quyền giữa trang ảo với khung vật lý hoặc trạng thái quản lý liên quan.

Một bảng khái niệm:

| VPN | Ánh xạ/Trạng thái | Quyền | Ý nghĩa |
| ---: | --- | --- | --- |
| 0 | PFN 12 | R–X | Trang mã được phép đọc/thực thi |
| 1 | PFN 21 | R–W | Trang dữ liệu được phép đọc/ghi |
| 2 | Chưa hiện diện | Theo chính sách vùng | Có thể cần xử lý page fault |
| 3 | Không được ánh xạ | — | Địa chỉ không hợp lệ |
| 4 | PFN 21 | R–W | Ví dụ hai VPN có thể cùng trỏ một PFN |

Đây **không phải định dạng PTE cố định** cho x86, ARM hay một hệ điều hành cụ thể. Bảng thật có thể chứa hoặc kết hợp nhiều bit như present, writable, execute restrictions, user/supervisor, accessed/dirty và các thông tin do OS duy trì.

### 8.1. Vì sao bảng trang không đơn giản là một mảng khổng lồ?

Không gian địa chỉ 64-bit có khả năng biểu diễn rất nhiều giá trị. Dành một entry vật lý cho **mọi trang có thể tồn tại** sẽ lãng phí nghiêm trọng.

Nhiều hệ thống dùng **bảng trang nhiều cấp**, chỉ cấp các cấu trúc cần thiết, hoặc cơ chế dịch địa chỉ khác theo kiến trúc.

### 8.2. Bảng trang là cấu trúc dữ liệu của hệ thống

Ở góc độ khoa học máy tính, đây là bài toán **ánh xạ khóa → giá trị/trạng thái** với ràng buộc tốc độ truy cập, bộ nhớ metadata và thay đổi đồng thời. Cách thiết kế bảng trang kết nối trực tiếp với **cấu trúc dữ liệu và độ phức tạp**.

## 9. MMU và TLB: ai thực hiện dịch địa chỉ?

**Memory Management Unit (MMU)** là thành phần phần cứng tham gia dịch địa chỉ và kiểm tra quyền bộ nhớ theo kiến trúc.

**Translation Lookaside Buffer (TLB)** là cache cho thông tin dịch địa chỉ.

~~~mermaid
flowchart TD
    CPU["CPU dùng VA để đọc/ghi/thực thi"] --> TLB{"Có bản dịch hợp lệ trong TLB?"}
    TLB -->|Hit| CHECK["Kiểm tra quyền/thuộc tính"]
    TLB -->|Miss| WALK["Tra cấu trúc bảng trang"]
    WALK --> VALID{"Ánh xạ và quyền hợp lệ?"}
    VALID -->|Có| FILL["Có thể cập nhật TLB"]
    FILL --> CHECK
    VALID -->|Không| FAULT["Sự kiện page fault / protection"]
    CHECK --> RAM["Truy cập bộ nhớ theo ánh xạ"]
~~~

Sơ đồ giản lược. TLB hit cũng gắn với thông tin thuộc tính và quyền; chi tiết kiểm tra/trạng thái phụ thuộc CPU và OS.

### 9.1. TLB hit

Nếu bản dịch phù hợp đang có trong TLB, phần cứng thường tránh phải đọc cấu trúc bảng trang nhiều cấp cho lần dịch ấy.

### 9.2. TLB miss

Không có bản dịch phù hợp trong cache TLB. Phần cứng hoặc phần mềm hệ thống thực hiện đường tìm thông tin dịch địa chỉ.

**TLB miss không đồng nghĩa page fault**, càng không đồng nghĩa phải đọc SSD.

### 9.3. Page fault

Phần cứng nhận thấy một điều kiện cần OS/runtime xử lý, như trang chưa hiện diện hoặc quyền không phù hợp. Một số page fault **được xử lý thành công** rồi lệnh được thử lại; một số dẫn đến lỗi cho tiến trình.

## 10. Dịch địa chỉ một cách có kiểm soát

Thuật toán mô phỏng ở mức giản lược:

~~~python
PAGE_SIZE = 4096

def translate_address(virtual_address, page_table, access):
    if type(virtual_address) is not int or virtual_address < 0:
        raise ValueError("Dia chi ao phai la so nguyen khong am")

    if access not in ("read", "write", "execute"):
        raise ValueError("Kieu truy cap khong hop le")

    vpn, offset = divmod(virtual_address, PAGE_SIZE)
    entry = page_table.get(vpn)

    if entry is None:
        raise MemoryError("Trang khong co anh xa trong mo hinh")

    frame, permissions = entry
    if access not in permissions:
        raise PermissionError("Truy cap vuot quyen trang")

    return frame * PAGE_SIZE + offset


table = {
    2: (7, {"read", "write"}),
    3: (9, {"read", "execute"}),
}

print(translate_address(10000, table, "read"))  # 30480
~~~

### 10.1. Những giả định của mô hình

- Kích thước trang cố định.
- Bảng trang dùng dictionary đơn giản.
- Mọi trang có entry đều được coi là đã hiện diện.
- Quyền được mô tả bằng các chuỗi.
- Không có TLB, chế độ đặc quyền hoặc file-backed mapping.
- Không mô phỏng cách OS xử lý page fault hợp lệ.

**Đây là mô phỏng để hiểu công thức**, không phải bản triển khai MMU, page table hoặc quản lý bộ nhớ ảo của hệ điều hành.

### 10.2. Vì sao code mô phỏng vẫn có ích?

Nó tách ba ý tưởng thành những bước có thể kiểm thử:

1. Chia địa chỉ thành VPN và offset.
2. Tìm ánh xạ và kiểm tra quyền.
3. Ghép PFN và offset để tạo địa chỉ vật lý.

Bài tập nhỏ này dùng **toán chia lấy dư và cấu trúc dictionary** để minh họa một cơ chế hệ thống.

## 11. Page fault không phải lúc nào cũng là lỗi nghiêm trọng

**Page fault** là sự kiện phát sinh khi truy cập bộ nhớ không thể hoàn tất ngay bằng ánh xạ/trạng thái hiện tại.

Các tình huống khác nhau:

| Tình huống | Có thể được OS xử lý? | Có nhất thiết đọc ổ đĩa? |
| --- | --- | --- |
| Cần cấp một trang toàn số 0 | Có | Không |
| Một trang tệp chưa có trong RAM | Có | Có thể cần I/O |
| Ghi vào trang copy-on-write | Có | Không nhất thiết |
| Trang nằm ở swap | Có nếu tài nguyên/thiết bị cho phép | Có thể cần đọc |
| Đọc địa chỉ không ánh xạ | Thường không hợp lệ | Không |
| Ghi trang chỉ đọc ngoài chính sách | Thường bị từ chối | Không |
| Thực thi trang bị cấm execute | Thường bị từ chối | Không |

### 11.1. Major và minor fault

Trong một số hệ điều hành/công cụ đo, **major fault** và **minor fault** phân biệt đường xử lý cần I/O lưu trữ so với không cần theo tiêu chí của công cụ đó. Không nên coi thuật ngữ của một hệ điều hành là chuẩn biểu diễn giống hệt trên mọi nền tảng.

### 11.2. Một fault hợp lệ có thể bị xem là cơ chế bình thường

Ví dụ khi chương trình lần đầu sử dụng một trang bộ nhớ đã được cấp một cách logic, hệ điều hành có thể cấp trang vật lý mới và đặt nội dung ban đầu thích hợp. Lệnh truy cập sau đó được tiếp tục.

### 11.3. Một fault bất hợp lệ là lỗi chương trình hoặc vi phạm quyền

Nếu mã cố truy cập NULL, địa chỉ treo hoặc vùng không có quyền, OS thường chuyển thành lỗi/trạng thái ngoại lệ cho tiến trình (ví dụ **SIGSEGV** ở một số hệ Unix). Chi tiết tín hiệu hoặc exception khác nhau theo hệ điều hành.

## 12. Demand paging: chỉ nạp khi cần

**Demand paging** là chiến lược nạp/cấp trang khi được truy cập thay vì đưa toàn bộ dữ liệu tiềm năng vào RAM từ đầu.

Ví dụ người dùng mở một chương trình có tệp thực thi lớn:

1. Hệ điều hành thiết lập ánh xạ tệp thực thi và thư viện.
2. Một số trang mã chưa được nạp vào RAM.
3. CPU truy cập tới một trang chưa hiện diện.
4. OS xử lý sự kiện và lấy trang cần thiết từ tệp hoặc nguồn thích hợp.
5. Lệnh có thể tiếp tục khi trang sẵn sàng.

~~~mermaid
flowchart TD
    A["Ứng dụng truy cập trang ảo"] --> B{"Trang đã có thể dùng?"}
    B -->|Có| C["Tiếp tục thực thi"]
    B -->|Chưa| D["Page fault hợp lệ"]
    D --> E["OS tìm nguồn / cấp khung nhớ"]
    E --> F["Nạp hoặc khởi tạo trang"]
    F --> G["Cập nhật ánh xạ"]
    G --> C
~~~

### 12.1. Lợi ích

- Giảm lượng I/O nạp trước đối với phần mã/dữ liệu không dùng.
- Có thể khởi động ứng dụng mà chưa nạp toàn bộ tệp.
- Cho phép ánh xạ tệp lớn và chỉ truy cập những vùng cần thiết.

### 12.2. Chi phí

Lần truy cập đầu có thể chậm do page fault và I/O. Nếu ứng dụng truy cập ngẫu nhiên rất nhiều trang trong tệp lớn, số lỗi trang và chi phí đọc thiết bị có thể đáng kể.

**Nạp theo nhu cầu cải thiện tính linh hoạt nhưng không biến truy cập dữ liệu chưa có thành miễn phí.**

## 13. Demand-zero: cấp trang mới và bảo mật dữ liệu

Khi một chương trình yêu cầu vùng nhớ mới, hệ điều hành thường cần bảo đảm dữ liệu của tiến trình trước **không vô tình bị lộ** qua trang tái sử dụng.

Một cơ chế phổ biến là cung cấp trang có nội dung **được khởi tạo về 0** theo hợp đồng của loại ánh xạ/cấp phát đó.

### 13.1. Vì sao quan trọng?

Nếu RAM vừa được dùng bởi tiến trình A được cấp cho B mà không có cơ chế khử nội dung phù hợp, B có thể đọc dữ liệu của A. Đây là vấn đề bảo vệ và riêng tư.

### 13.2. Không đánh đồng mọi vùng nhớ với zero-initialized

Trong C, một số phép cấp phát hoặc biến **không tự được khởi tạo bằng 0**, tùy loại đối tượng và API. Không được suy rằng mọi biến local hoặc buffer từ mọi allocator đều có dữ liệu ban đầu bằng 0.

### 13.3. Cấp phát logic chưa chắc đã dùng RAM ngay

Một vùng địa chỉ có thể được dự trữ và hứa hẹn sử dụng theo chính sách OS trước khi mọi trang vật lý được cấp. Việc truy cập thực sự có thể gây page fault hợp lệ để hoàn tất cấp trang.

## 14. Copy-on-write: chia sẻ trước, sao chép khi ghi

**Copy-on-write (COW)** giúp nhiều ngữ cảnh chia sẻ dữ liệu khi chỉ đọc, nhưng tạo bản riêng khi một bên cần ghi theo chính sách.

Ví dụ hai tiến trình có trang nội dung ban đầu như nhau:

~~~text
Trước khi ghi:

Tiến trình A: VA 0x2000 ---+
                           +--> Trang vật lý P
Tiến trình B: VA 0x2000 ---+

Khi B ghi (COW):

A: VA 0x2000 -----------> Trang vật lý P
B: VA 0x2000 -----------> Trang vật lý Q (bản sao đã sửa)
~~~

### 14.1. Các bước khái niệm

1. Ban đầu hai ánh xạ dùng chung trang theo chế độ COW.
2. Một tiến trình cố ghi.
3. Truy cập ghi kích hoạt cơ chế fault/COW.
4. OS cấp khung mới và sao chép nội dung cần thiết.
5. Ánh xạ của tiến trình ghi chuyển tới bản riêng, với quyền phù hợp.
6. Truy cập ghi được thử lại hoặc hoàn tất theo cơ chế hệ thống.

### 14.2. Khi nào COW hữu ích?

- Tạo tiến trình con bằng mô hình giống **fork** trong hệ điều hành Unix-like.
- Quản lý các ánh xạ riêng của tệp.
- Tối ưu một số thao tác chụp trạng thái/chia sẻ dữ liệu.

### 14.3. COW không phải đồng bộ chia sẻ ghi

Nếu hai tiến trình có bản COW riêng, thay đổi của B **không tự xuất hiện** trong bản riêng của A. Cần phân biệt COW với shared-memory mapping cho phép nhiều bên nhìn thấy cùng những thay đổi.

## 15. File-backed mapping và page cache

**File-backed mapping** ánh xạ nội dung của tệp vào không gian địa chỉ để chương trình có thể đọc/ghi theo cách truy cập bộ nhớ, phụ thuộc API và quyền.

~~~mermaid
flowchart TD
    FILE["Tệp trên thiết bị lưu trữ"] --> CACHE["Trang cache/buffer trong RAM"]
    CACHE --> MAPA["Ánh xạ ảo của tiến trình A"]
    CACHE --> MAPB["Ánh xạ ảo của tiến trình B"]
~~~

Sơ đồ chỉ mô tả trường hợp nhiều tiến trình có thể dùng chung các trang phù hợp; **không phải mọi ánh xạ đều dùng cùng trang có thể ghi**.

### 15.1. Page cache của OS khác cache CPU

- **Cache CPU:** giữ cache line dữ liệu/lệnh gần CPU để giảm truy cập RAM.
- **Page cache:** dùng RAM để giữ nội dung tệp/trang phục vụ I/O, giảm số lần đọc thiết bị.

Một thao tác đọc tệp có thể không cần đọc SSD nếu trang tệp đã nằm trong page cache.

### 15.2. Shared và private mapping

Theo API/nền tảng cụ thể, một ánh xạ có thể có:

- **Shared:** những thay đổi được chia sẻ/đồng bộ theo quy tắc ánh xạ và hệ điều hành.
- **Private:** thay đổi có thể sử dụng COW và không ghi ngược tệp như một thay đổi shared.

Không nên suy ra **mọi thay đổi qua mmap tự động được ghi bền vững ngay xuống ổ đĩa**.

### 15.3. Tệp bị thay đổi khi đang ánh xạ

Nếu tiến trình khác đổi kích thước hoặc ghi vào tệp trong khi nó được ánh xạ, hành vi quan sát được và nguy cơ lỗi phụ thuộc OS/API, đồng bộ và phạm vi truy cập. Với dữ liệu cần nhất quán, phải có **hợp đồng về phiên bản và đồng bộ**.

## 16. Quyền đọc, ghi và thực thi

Bộ nhớ ảo thường có các thuộc tính bảo vệ như:

- **R – Read:** đọc dữ liệu.
- **W – Write:** thay đổi dữ liệu.
- **X – Execute:** thực thi lệnh nằm trong trang.
- **User/Supervisor:** hạn chế truy cập theo chế độ đặc quyền.
- Những thuộc tính khác tùy ISA/OS.

Ví dụ bố trí mục đích:

| Vùng | Quyền điển hình | Lý do |
| --- | --- | --- |
| Mã ứng dụng | R–X | Cho phép thực thi, không cho ghi tùy ý |
| Dữ liệu có thể thay đổi | R–W | Đọc/ghi, không thực thi |
| Dữ liệu hằng | R– | Không ghi hoặc thực thi theo cấu hình |
| Vùng chưa ánh xạ | Không có | Truy cập cần bị từ chối |
| Guard page | Không truy cập thông thường | Phát hiện vượt vùng/stack tùy thiết kế |

**Đây là chính sách điển hình, không phải quyền cố định của mọi vùng trong mọi hệ điều hành.**

### 16.1. Vì sao cấm ghi mã?

Nếu một tiến trình có lỗi ghi ngoài phạm vi hoặc bị khai thác, giới hạn quyền ghi vào vùng mã có thể giảm khả năng thay đổi trực tiếp các chỉ thị đang thực thi.

### 16.2. Vì sao cấm thực thi dữ liệu?

Nếu dữ liệu không có quyền execute, phần cứng có thể từ chối việc nhảy để thực thi bytes trong vùng đó. Đây là một lớp giảm thiểu rủi ro với một số kiểu khai thác.

### 16.3. Quyền ở trang không thay thế kiểm tra nghiệp vụ

Một API có thể được phép đọc RAM chứa thông tin người học nhưng vẫn phải kiểm tra **người dùng hiện tại có quyền xem hồ sơ ấy không**. Bảo vệ bộ nhớ ở tầng OS không tự triển khai phân quyền dữ liệu ứng dụng.

## 17. Nguyên tắc W^X và các trường hợp đặc biệt

**W^X (Write XOR Execute)** là nguyên tắc cố tránh một vùng nhớ vừa **được ghi** vừa **được thực thi** cùng lúc theo chính sách bảo vệ.

Ý tưởng:

~~~text
Trang mã:    đọc + thực thi, không ghi
Trang dữ liệu: đọc + ghi, không thực thi
~~~

### 17.1. Lợi ích

Giảm khả năng biến dữ liệu do chương trình ghi thành mã máy được thực thi ngay, hỗ trợ bảo vệ trước một số loại lỗi và khai thác.

### 17.2. JIT cần làm gì?

Runtime có JIT có thể cần **tạo mã máy ở thời gian chạy**. Một hướng là ghi mã vào vùng có quyền ghi, sau đó chuyển sang quyền thực thi theo API và chính sách OS; cũng có thiết kế khác cho môi trường nhiều luồng và phần cứng.

Không nên dùng JIT làm lý do để cấp quyền **RWX rộng và kéo dài** cho mọi dữ liệu.

### 17.3. W^X không phải bảo đảm tuyệt đối

Nó không tự chặn mọi lỗi điều khiển luồng, việc tái sử dụng đoạn mã hợp lệ hoặc lỗi logic. Cần kết hợp với an toàn bộ nhớ, ASLR, kiểm soát quyền và các lớp bảo vệ khác.

## 18. Phân tách user mode và kernel mode

CPU và hệ điều hành thường hỗ trợ **chế độ thực thi với mức đặc quyền khác nhau**.

- **User mode:** nơi ứng dụng thông thường chạy với quyền hạn chế.
- **Kernel/supervisor mode:** nơi mã hệ điều hành thực hiện những thao tác có đặc quyền.

### 18.1. System call

Khi ứng dụng muốn mở tệp hoặc tạo socket, nó dùng giao diện hệ thống thay vì tự ý điều khiển phần cứng:

~~~mermaid
flowchart TD
    APP["Ứng dụng trong user mode"] --> CALL["System call / giao diện OS"]
    CALL --> CHECK["Kernel xác minh và xử lý"]
    CHECK --> FILE["Filesystem / driver / bộ nhớ"]
    FILE --> RETURN["Trả kết quả hoặc lỗi"]
    RETURN --> APP
~~~

### 18.2. Bảo vệ trang user/kernel

Những trang thuộc kernel có thể được ánh xạ/quản lý theo cách đặc biệt nhưng không cho mã user mode truy cập trực tiếp theo quy tắc bảo vệ. Chi tiết về bố trí và cơ chế tách ánh xạ kernel phụ thuộc kiến trúc và phiên bản OS.

### 18.3. Lỗi trong kernel có hậu quả rộng

Một lỗi ghi vùng nhớ trong ứng dụng thường có thể chỉ ảnh hưởng tiến trình ấy, nếu hệ thống bảo vệ hoạt động đúng. Lỗi trong mã kernel/driver có đặc quyền cao có thể ảnh hưởng toàn bộ hệ thống.

Điều này giải thích vai trò của **ranh giới đặc quyền và kiểm tra địa chỉ khi chuyển dữ liệu từ ứng dụng vào kernel**.

## 19. ASLR: làm ngẫu nhiên bố trí địa chỉ

**Address Space Layout Randomization (ASLR)** thay đổi một số vị trí ánh xạ trong không gian địa chỉ giữa các lần chạy hoặc theo các quy tắc ngẫu nhiên hóa của hệ thống.

Ví dụ cùng một chương trình có thể nạp thư viện vào các vị trí ảo khác nhau ở hai lần khởi chạy.

### 19.1. Mục đích

Một số cuộc tấn công cần biết trước địa chỉ của hàm, vùng mã hoặc đối tượng. Ngẫu nhiên hóa làm việc dự đoán địa chỉ khó hơn và hỗ trợ các biện pháp bảo vệ khác.

### 19.2. Những giới hạn

- Mức ngẫu nhiên hóa phụ thuộc nền tảng, cấu hình và kích thước không gian địa chỉ.
- Rò rỉ thông tin có thể làm lộ một số địa chỉ.
- Không sửa được lỗi đọc/ghi ngoài phạm vi.
- Không thay thế phân quyền, W^X hoặc kiểm thử bảo mật.

**ASLR là lớp giảm thiểu rủi ro, không phải bằng chứng hệ thống không còn lỗ hổng.**

### 19.3. Tác động tới gỡ lỗi

Vị trí địa chỉ khác nhau giữa các lần chạy có thể làm việc so sánh địa chỉ tuyệt đối khó hơn. Công cụ gỡ lỗi thường dựa vào **symbol, offset, stack trace và thông tin ánh xạ** thay vì giả định các địa chỉ cố định.

## 20. Guard page và bảo vệ stack

Một **guard page** là trang được thiết lập để phát hiện một số loại truy cập không hợp lệ, thường bằng cách để không ánh xạ hoặc không cấp quyền truy cập thông thường.

### 20.1. Dùng gần stack

Một số runtime/OS dùng guard page gần biên stack để phát hiện khi việc sử dụng stack tiến quá giới hạn. Khi chạm vùng ấy, hệ thống có thể phát sinh sự kiện lỗi hoặc có chính sách mở rộng stack phù hợp.

### 20.2. Đệ quy sâu

~~~python
def descend(n):
    if n == 0:
        return 0
    return 1 + descend(n - 1)

# descend(100000) có thể vượt giới hạn đệ quy/runtime.
~~~

Một chuỗi đệ quy quá sâu tạo nhiều ngữ cảnh gọi. Trong CPython, thường có **RecursionError** khi vượt giới hạn Python; một số mã native hoặc môi trường khác còn có nguy cơ vượt native stack.

### 20.3. Guard page không tự thay thế kiểm tra ranh giới

Một lỗi ghi có thể đi ra ngoài phạm vi một object nhưng **vẫn nằm trong trang được phép ghi**. Phần cứng không biết ranh giới logic của từng phần tử mảng nếu chỉ bảo vệ ở mức trang.

Do đó cần **kiểm tra chỉ số, an toàn bộ nhớ và công cụ kiểm thử**, không chỉ guard page.

## 21. Cấp phát bộ nhớ: reserve, commit và sử dụng thực tế

Một chương trình yêu cầu bộ nhớ thông qua runtime, allocator hoặc API hệ điều hành. Có nhiều bước khái niệm không nhất thiết diễn ra cùng lúc:

1. **Reserve/address range:** dành một khoảng địa chỉ ảo để vùng ấy không được gán cho mục đích khác.
2. **Commit/backing:** thiết lập cam kết hoặc cơ chế cấp tài nguyên phù hợp theo chính sách OS.
3. **Make resident:** đặt các trang vật lý cần thiết trong RAM.
4. **Touch/use:** CPU thực sự đọc hoặc ghi dữ liệu, có thể kích hoạt demand paging.
5. **Release:** bỏ ánh xạ, giảm tham chiếu hoặc trả tài nguyên theo hợp đồng.

Những tên gọi **reserve** và **commit** xuất hiện rõ trong một số API nền tảng, nhưng ý nghĩa và chính sách cấp phát cụ thể **không giống hệt giữa Windows, Linux và các runtime**.

### 21.1. Mã chỉ dự trữ địa chỉ chưa chắc tiêu thụ từng ấy RAM

Một tiến trình có thể có vùng địa chỉ ảo rất lớn nhưng chỉ một phần trang đã được cấp và cư trú. Vì vậy **virtual size không bằng resident set size**.

### 21.2. Bộ cấp phát của ngôn ngữ có tầng riêng

Ví dụ:

~~~python
values = [0] * 1000
~~~

Python tạo một list và quản lý đối tượng theo runtime. Nó **không trực tiếp tương đương** một yêu cầu OS cấp đúng 1000 trang, cũng không bảo đảm mỗi phần tử dùng bộ nhớ của một số nguyên máy liền kề như mảng C.

### 21.3. Bộ nhớ được giải phóng chưa chắc về OS ngay

Allocator có thể giữ vùng nhớ để tái sử dụng cho những lần cấp phát sau. Do đó sau khi xóa object, **RSS của tiến trình không nhất thiết giảm tức thì**. Phải phân biệt:

- Đối tượng không còn dùng được theo ngôn ngữ.
- Bộ cấp phát có thể tái sử dụng khối.
- Hệ điều hành đã thu hồi trang vật lý.

## 22. Virtual size, resident set, shared và swap

Khi công cụ theo dõi tài nguyên báo một tiến trình “dùng bộ nhớ”, cần hỏi nó đang đo chỉ số gì.

| Chỉ số khái niệm | Câu hỏi trả lời | Điều không thể tự suy ra |
| --- | --- | --- |
| **Virtual size** | Tổng vùng địa chỉ ảo được ánh xạ/dự trữ theo công cụ | Không bằng toàn bộ RAM đã dùng |
| **Resident set (RSS)** | Những trang của tiến trình đang cư trú trong RAM theo cách đếm | Không phải mọi trang đều thuộc riêng tiến trình |
| **Private memory** | Dữ liệu không được chia sẻ theo chính sách đo | Không đồng nghĩa tất cả sẽ tồn tại mãi |
| **Shared pages** | Trang có thể được nhiều tiến trình ánh xạ | Không thể cộng RSS mọi tiến trình để tính chính xác RAM toàn máy |
| **Committed memory** | Tài nguyên được hệ thống hứa/cam kết theo chính sách | Cách tính tùy OS |
| **Swap usage** | Trang/dữ liệu liên quan đến cơ chế swap | Không trực tiếp chứng minh mọi lần truy cập đang chậm |

### 22.1. Vì sao cộng RSS nhiều tiến trình có thể sai?

Các tiến trình cùng dùng thư viện hoặc file-backed page có thể được tính trong RSS của nhiều tiến trình. Cộng trực tiếp có thể **đếm lặp những trang vật lý chia sẻ**.

### 22.2. RSS thấp chưa chắc hiệu năng tốt

Một tiến trình truy cập nhiều trang tệp nhưng liên tục phải nạp lại do cache bị thu hồi có thể có RSS không quá lớn mà vẫn **chịu I/O đắt**.

### 22.3. Cần xem cả hệ thống

Muốn kết luận thiếu RAM, hãy quan sát **memory pressure**, số page fault cần I/O, hoạt động swap và mức chờ tài nguyên, không chỉ một con số virtual size.

## 23. Swapping và áp lực bộ nhớ

**Swap** là cơ chế cho phép hệ thống chuyển hoặc lưu những trang/dữ liệu phù hợp sang vùng lưu trữ khác khi quản lý bộ nhớ, tùy OS và cấu hình.

### 23.1. Vì sao hệ điều hành cần thu hồi trang?

RAM hữu hạn. Khi nhiều tiến trình cần trang hơn khả năng có sẵn, OS có thể:

- Thu hồi các trang file-backed sạch và nạp lại khi cần.
- Ghi lại các trang bẩn theo chính sách.
- Chuyển những trang phù hợp sang swap.
- Nén trang trong một số môi trường.
- Giới hạn hoặc chấm dứt tiến trình theo chính sách khi thiếu tài nguyên.

### 23.2. Swap không phải RAM vật lý tương đương

Thiết bị lưu trữ thường có độ trễ khác đáng kể so với RAM. Chương trình truy cập trang phải lấy lại từ swap có thể chờ lâu.

### 23.3. Ví dụ một vòng lặp truy cập trang

~~~text
Tập dữ liệu đang hoạt động: rất lớn
RAM khả dụng: nhỏ hơn tập dữ liệu
Chương trình liên tục truy cập các trang đã bị thu hồi
→ Nạp lại / thu hồi trang liên tục
→ Nhiều thời gian chờ I/O hơn thời gian xử lý hữu ích
~~~

Tình trạng nghiêm trọng này thường được gọi là **thrashing**.

### 23.4. Không có swap không đồng nghĩa không thiếu RAM

Một hệ thống không cấu hình swap vẫn có thể thiếu bộ nhớ và buộc thu hồi cache, từ chối cấp phát hoặc chấm dứt tiến trình. Ngược lại, một hệ thống có swap không nhất thiết đang thrashing.

## 24. Thay thế trang và tập làm việc (working set)

Một hệ điều hành phải quyết định **trang nào nên giữ trong RAM** khi không đủ không gian cho tất cả dữ liệu có thể truy cập.

**Working set** là tập trang mà chương trình tích cực dùng trong một khoảng hoạt động/thời gian được xét.

### 24.1. Hai hiện tượng cục bộ

- **Temporal locality:** trang vừa truy cập có khả năng được dùng lại sớm.
- **Spatial locality:** địa chỉ lân cận thường được dùng gần nhau.

Chính sách thay thế trang cố tận dụng các đặc tính này.

### 24.2. FIFO, LRU và clock

| Ý tưởng | Cách chọn ứng viên | Đánh đổi |
| --- | --- | --- |
| **FIFO** | Trang được đưa vào sớm nhất | Đơn giản nhưng không hiểu mức dùng gần đây |
| **LRU lý tưởng** | Trang lâu nhất chưa được truy cập | Cần theo dõi thứ tự truy cập, chi phí metadata |
| **Clock/second-chance** | Dùng thông tin truy cập gần đây và vòng quét | Xấp xỉ tính cục bộ với chi phí thực tế phù hợp |
| **Chính sách OS hiện đại** | Nhiều danh sách, tín hiệu truy cập và mục tiêu khác | Phụ thuộc kernel và workload |

Không nên khẳng định OS thực tế “chỉ dùng LRU chính xác” nếu không xét phiên bản và thiết kế kernel.

### 24.3. Trang sạch và trang bẩn

- **Clean page:** có thể bỏ khỏi RAM và tái tạo/nạp lại từ nguồn phù hợp mà không cần ghi phần thay đổi chưa lưu.
- **Dirty page:** có thay đổi cần được xử lý theo chính sách ghi lại trước khi có thể thu hồi theo cách đó.

Thu hồi trang bẩn có thể phát sinh thêm I/O ghi.

## 25. Bài toán FIFO và hiện tượng Belady

Một ví dụ kinh điển cho thấy **nhiều khung RAM hơn không luôn làm giảm số page fault trong mọi thuật toán thay thế trang**.

Chuỗi tham chiếu trang:

~~~text
1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5
~~~

Với thuật toán **FIFO** kinh điển, không xét các cơ chế cache khác:

| Số khung | Số lỗi trang FIFO |
| ---: | ---: |
| 3 | 9 |
| 4 | 10 |

Hiện tượng **tăng số khung nhưng tăng lỗi trang** trong một số chuỗi tham chiếu gọi là **Belady's anomaly**.

### 25.1. Vì sao xảy ra?

FIFO loại trang theo **thời điểm đưa vào**, không theo mức độ quan trọng hay tính cục bộ truy cập hiện tại. Một cách thay đổi số khung có thể làm thứ tự thay trang bất lợi.

### 25.2. Không suy rộng sai

Đây là ví dụ cho **một thuật toán thay trang cụ thể**, không phải định luật rằng thêm RAM làm chương trình chậm hơn. Nhiều chính sách khác có đặc tính khác và hệ điều hành thực tế còn có nhiều tầng cache.

## 26. Mô phỏng FIFO page replacement bằng Python

Đoạn mã sau mô phỏng một bộ nhớ chỉ có **capacity khung** và một chuỗi VPN cần truy cập.

~~~python
from collections import deque

def count_fifo_faults(reference_pages, capacity):
    if type(capacity) is not int or capacity <= 0:
        raise ValueError("capacity phai la so nguyen duong")

    frames = set()
    arrival_order = deque()
    faults = 0

    for page in reference_pages:
        if page in frames:
            continue

        faults += 1
        if len(frames) == capacity:
            victim = arrival_order.popleft()
            frames.remove(victim)

        frames.add(page)
        arrival_order.append(page)

    return faults


references = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]
print(count_fifo_faults(references, 3))  # 9
print(count_fifo_faults(references, 4))  # 10
~~~

### 26.1. Tại sao dùng set và deque?

- **set:** kiểm tra một trang có trong tập khung hay không, trung bình O(1) trong mô hình hash thông dụng.
- **deque:** lấy trang nhập sớm nhất ở đầu với chi phí O(1) theo mô hình cấu trúc dữ liệu.

Với n lượt truy cập, mô hình giả định hash operation trung bình O(1) cho thời gian **O(n)** và không gian **O(capacity)**.

### 26.2. Giới hạn mô phỏng

- Không phân biệt trang sạch/bẩn.
- Không có chi phí I/O, TLB, quyền truy cập hay page cache.
- Không có nhiều tiến trình cạnh tranh RAM.
- Không có prefetch, huge page hoặc dữ liệu thực tế.
- Dùng VPN như khóa nguyên trừu tượng.

Mã giúp hiểu **quy tắc thay thế**, không mô phỏng trọn vẹn virtual memory manager.

## 27. TLB miss, page fault và cache miss: ba sự kiện khác nhau

Những thuật ngữ này thường bị trộn, nhưng đại diện cho **những tầng khác nhau**:

| Sự kiện | Cần tìm lại điều gì? | Có buộc đọc SSD? |
| --- | --- | --- |
| **TLB miss** | Bản dịch VA→PA | Không |
| **CPU cache miss** | Cache line dữ liệu/lệnh | Không nhất thiết; thường tới tầng nhớ khác |
| **Page fault** | Xử lý trạng thái/quyền trang không sẵn ngay | Tùy loại fault |
| **File/page-cache miss** | Nội dung tệp chưa trong cache RAM | Có thể yêu cầu đọc lưu trữ |

### 27.1. Chuỗi có thể xảy ra

~~~text
CPU cần địa chỉ ảo
  -> TLB miss
  -> Tra bảng trang hợp lệ trong RAM
  -> Dịch ra địa chỉ vật lý
  -> CPU cache miss
  -> Lấy cache line từ RAM
  -> Đọc thành công
~~~

Trong ví dụ trên **không có page fault**, dù đã có hai kiểu cache miss.

### 27.2. Một chuỗi khác

~~~text
CPU truy cập VA
  -> Trang file-backed chưa hiện diện
  -> Page fault hợp lệ
  -> OS đọc trang tệp vào RAM
  -> Cập nhật ánh xạ
  -> Truy cập được tiếp tục
~~~

Thời gian của ví dụ thứ hai có thể chịu **độ trễ lưu trữ**.

### 27.3. Khi cần tối ưu

- TLB miss nhiều: xem bố trí bộ nhớ, working set và huge pages khi phù hợp.
- CPU cache miss nhiều: xem tính cục bộ và cấu trúc dữ liệu.
- Major page faults nhiều: xem áp lực RAM, file I/O và chiến lược nạp.
- Protection faults: xem tính đúng và quyền của thao tác.

Không thể sửa mọi vấn đề bằng cách tăng RAM hoặc tăng cache CPU.

## 28. Trang lớn (huge pages) và đánh đổi

Nhiều kiến trúc hỗ trợ **nhiều kích thước trang**. Trang lớn có thể giúp một bản dịch TLB bao phủ nhiều byte hơn, giảm áp lực TLB cho tập dữ liệu lớn.

### 28.1. Lợi ích tiềm năng

- Giảm số ánh xạ cần cho cùng kích thước vùng.
- Giảm số entry TLB cần để bao phủ một dải nhớ lớn.
- Có thể giảm chi phí một số thao tác quản lý trang.

### 28.2. Chi phí tiềm năng

- **Lãng phí nội bộ:** cấp trang lớn dù chỉ dùng một phần nhỏ.
- Khó tạo/giữ khối trang lớn liên tục theo chính sách hệ thống.
- Chi phí COW, dirty tracking hoặc thu hồi có thể khác.
- Không có lợi nếu workload nhỏ hoặc truy cập thưa.

### 28.3. Không bật huge pages theo cảm tính

Một database hoặc bộ xử lý mảng lớn có thể hưởng lợi, nhưng cần **benchmark và kiểm tra hỗ trợ của hệ điều hành/ứng dụng**. Các chế độ huge page tự động và thủ công có hành vi khác nhau theo nền tảng.

## 29. Phân mảnh bộ nhớ: nội bộ và bên ngoài

**Fragmentation** là tình trạng bộ nhớ bị dùng không hiệu quả do cách cấp phát.

### 29.1. Internal fragmentation

Nếu một vùng cần 1 byte nhưng đơn vị cấp phát tối thiểu là một trang 4096 byte, phần chưa sử dụng trong đơn vị được cấp có thể được xem là lãng phí nội bộ ở mức mô hình ấy.

Không nên suy ra **mỗi object 1 byte trong Python tiêu thụ nguyên một trang riêng**, vì allocator có thể đặt nhiều object vào chung các trang.

### 29.2. External fragmentation

Các khoảng trống riêng lẻ có thể đủ tổng dung lượng nhưng không tạo thành một khối liên tục phù hợp với yêu cầu cấp phát.

### 29.3. Bộ nhớ ảo giúp, nhưng không loại bỏ mọi phân mảnh

Paging cho phép vùng ảo liên tục được ánh xạ vào nhiều khung vật lý không liền nhau, giảm yêu cầu liên tục vật lý của nhiều phép cấp phát. Tuy nhiên vẫn có phân mảnh ở allocator, trang lớn và những loại cấp phát cần tính liên tục.

## 30. Shared memory và truyền dữ liệu giữa tiến trình

Hai tiến trình cách ly vẫn có thể **chia sẻ có kiểm soát** một vùng bộ nhớ.

~~~mermaid
flowchart LR
    A["Tiến trình A: vùng VA riêng"] --> S["Trang vật lý dùng chung"]
    B["Tiến trình B: vùng VA riêng"] --> S
~~~

### 30.1. Shared mapping không đồng nghĩa an toàn đồng thời

Nếu A và B cùng cập nhật một biến trong shared memory, có thể gặp race condition. Cần giao thức đồng bộ như semaphore, mutex, atomic operation hoặc message passing tùy nền tảng.

### 30.2. Shared memory khác gửi thông điệp

- **Shared memory:** dữ liệu có thể được truy cập trực tiếp qua ánh xạ của nhiều tiến trình; cần quản lý tính nhất quán.
- **Message passing:** trao đổi dữ liệu qua kênh/giao diện có hợp đồng chuyển giao; có thể phải sao chép hoặc tuần tự hóa.

Không có phương án nào luôn tốt nhất. Shared memory có thể tránh một số bản sao nhưng tăng độ phức tạp đồng bộ và quản lý vòng đời.

### 30.3. Quyền và vòng đời

Việc một tiến trình có thể mở vùng dùng chung phụ thuộc quyền. Hệ thống cần định nghĩa ai tạo, ai được phép truy cập, khi nào thu hồi và cách phát hiện dữ liệu hỏng.

## 31. fork, exec và copy-on-write trong một tiến trình con

Trên một số hệ điều hành Unix-like, **fork** tạo một tiến trình con có trạng thái địa chỉ ban đầu phù hợp với tiến trình cha. Một phần trang có thể được chia sẻ bằng **copy-on-write** để tránh sao chép toàn bộ dữ liệu ngay lập tức.

~~~text
Trước fork:
Parent -> các trang hiện có

Sau fork:
Parent -> trang P (COW)
Child  -> trang P (COW)

Child ghi trang:
Parent -> trang P
Child  -> bản sao trang Q
~~~

### 31.1. fork không đồng nghĩa sao chép mọi byte RAM ngay lập tức

COW có thể trì hoãn chi phí sao chép cho tới khi có ghi. Tuy vậy việc tạo tiến trình vẫn có chi phí metadata, tài nguyên và xử lý hệ thống.

### 31.2. exec là bước khác

**exec** theo họ API Unix-like thay hình ảnh chương trình đang chạy trong một tiến trình bằng một chương trình khác theo hợp đồng hệ thống. Nó không phải đơn giản là “chạy thêm một hàm trong cùng chương trình”.

### 31.3. Không áp dụng y nguyên cho mọi hệ điều hành

Windows và các môi trường khác có mô hình tạo tiến trình/API riêng. Cần dùng tài liệu đúng nền tảng khi thiết kế code đa hệ điều hành.

## 32. mmap trong Python: truy cập tệp theo ánh xạ

Python cung cấp mô-đun **mmap** trên các hệ điều hành được hỗ trợ, cho phép ánh xạ tệp vào không gian địa chỉ.

Ví dụ đọc một tệp không rỗng, với những giả định rõ ràng:

~~~python
import mmap
from pathlib import Path

def read_prefix_with_mmap(path: str | Path, limit: int = 64) -> bytes:
    if type(limit) is not int or limit < 0:
        raise ValueError("limit phai khong am")

    with open(path, "rb") as stream:
        if stream.seek(0, 2) == 0:
            return b""

        stream.seek(0)
        with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
            return mapped[:limit]
~~~

Đoạn mã cần môi trường Python có hỗ trợ **mmap** và tệp có kiểu/đặc điểm được API chấp nhận.

### 32.1. Một số điều đáng chú ý

- **mmap** không có nghĩa toàn bộ tệp được nạp ngay vào RAM.
- Truy cập trang có thể gây page fault/nạp theo nhu cầu.
- Hành vi khi tệp bị sửa/cắt ngắn đồng thời cần được kiểm soát.
- Mapping cần được đóng/giải phóng theo vòng đời.
- Bảo vệ của mapping cần tương thích với quyền tệp và OS.

### 32.2. Khi nào có thể dùng mmap?

- Đọc ngẫu nhiên nhiều vùng của tệp.
- Chia sẻ dữ liệu theo cơ chế có kiểm soát.
- Làm việc với tệp lớn theo phương thức truy cập phù hợp.

Nhưng mmap **không tự nhanh hơn read() cho mọi workload**. Chi phí page fault, tính cục bộ, kiểu truy cập và buffering đều quan trọng.

## 33. An toàn bộ nhớ: lỗi con trỏ khác lỗi phân quyền trang

Trong một số ngôn ngữ cho phép truy cập bộ nhớ trực tiếp, lỗi như **out-of-bounds**, **use-after-free** hoặc **dangling pointer** có thể dẫn đến hành vi không xác định, rò rỉ dữ liệu hoặc hỏng trạng thái.

### 33.1. Ví dụ C nguy hiểm

~~~c
int* invalid_pointer(void) {
    int local_value = 42;
    return &local_value; /* Địa chỉ đối tượng hết lifetime sau return. */
}
~~~

Sau khi hàm trả về, đối tượng có thời gian sống tự động đã kết thúc. Truy cập qua con trỏ đó là không hợp lệ theo quy tắc ngôn ngữ.

Một phương án khác là trả **giá trị**:

~~~c
int valid_value(void) {
    int local_value = 42;
    return local_value;
}
~~~

### 33.2. Vì sao OS không thể phát hiện mọi lỗi object?

Bảo vệ theo trang thường có độ hạt **một trang lớn hơn nhiều object**. Một phép ghi vượt giới hạn của mảng nhỏ có thể vẫn nằm trong trang được cấp quyền R–W. Phần cứng thấy quyền trang hợp lệ nhưng chương trình vẫn bị lỗi logic/bộ nhớ.

### 33.3. Cần nhiều lớp bảo vệ

- Ngôn ngữ và cấu trúc dữ liệu an toàn bộ nhớ khi phù hợp.
- Kiểm tra giới hạn mảng và lifetime.
- Công cụ như sanitizer trong môi trường phù hợp.
- Kiểm thử trường hợp biên.
- ASLR, W^X và các ranh giới bảo vệ hệ điều hành.

**Bảo vệ bộ nhớ ảo không thay thế an toàn bộ nhớ ở cấp object.**

## 34. TLB trên nhiều lõi và việc thay đổi ánh xạ

Khi OS đổi quyền hoặc ánh xạ trang, thông tin dịch địa chỉ đã cache trong các TLB có thể trở nên cũ.

### 34.1. Vấn đề nhất quán bản dịch

Giả sử một trang trước đây R–W, nay bị thu hồi quyền ghi. Nếu một lõi vẫn dùng bản dịch cũ mà không tuân theo cơ chế làm mất hiệu lực phù hợp, quy tắc bảo vệ có thể bị vi phạm.

### 34.2. TLB invalidation và shootdown

CPU/OS có những cơ chế để bảo đảm bản dịch cũ được xử lý khi cần. Trong hệ thống nhiều lõi, việc phối hợp vô hiệu hóa bản dịch trên các lõi liên quan thường được gọi là **TLB shootdown**.

Đây có thể là một loại chi phí khi chương trình hoặc kernel **thường xuyên đổi ánh xạ/quyền trang**.

### 34.3. Không lập trình dựa vào chi tiết kiến trúc nếu không cần

Một ứng dụng Python hoặc backend thông thường nên dùng các API bộ nhớ có hợp đồng đúng. Chi tiết thanh ghi điều khiển TLB và thứ tự hàng rào bộ nhớ là nội dung chuyên sâu của kiến trúc hệ thống/OS kernel, không nên tự thay thế bằng giả định trong mã ứng dụng.

## 35. NUMA: bộ nhớ vật lý không phải lúc nào cũng xa như nhau

Trong các máy nhiều CPU socket hoặc hệ thống có kiến trúc phức tạp, **Non-Uniform Memory Access (NUMA)** có nghĩa một lõi có thể truy cập một số vùng RAM nhanh hơn hoặc với băng thông tốt hơn các vùng khác.

### 35.1. Bộ nhớ ảo che khuất vị trí vật lý

Ứng dụng có thể thấy một không gian địa chỉ liên tục về logic, nhưng các trang vật lý có thể được cấp trên nhiều NUMA node với độ trễ khác nhau.

### 35.2. Tác động hiệu năng

Một chương trình đa luồng xử lý dữ liệu lớn có thể bị ảnh hưởng bởi vị trí đặt thread và trang nhớ. OS có chính sách cấp phát và lập lịch phù hợp, nhưng workload chuyên biệt có thể cần đo locality giữa CPU node và memory node.

### 35.3. Không tối ưu NUMA cho mọi script

Một chương trình nhỏ hoặc workload chủ yếu chờ I/O có thể không nhận lợi ích đáng kể. Hãy đo trước khi thêm chính sách affinity và memory placement phức tạp.

## 36. DMA, IOMMU và quyền thiết bị

Thiết bị như card mạng hoặc bộ điều khiển lưu trữ có thể dùng **DMA** để chuyển dữ liệu giữa thiết bị và RAM mà CPU không chép từng byte.

Điều này tạo một câu hỏi bảo mật: **thiết bị được phép truy cập những vùng RAM nào?**

**IOMMU (Input/Output Memory Management Unit)** trong các hệ thống phù hợp có thể hỗ trợ dịch địa chỉ và hạn chế phạm vi truy cập DMA của thiết bị theo cấu hình OS.

### 36.1. Vì sao không đủ chỉ bảo vệ tiến trình bằng page table CPU?

Bảng trang dùng cho CPU không tự áp đặt cùng cách kiểm tra cho mọi yêu cầu DMA của mọi thiết bị. Cần các cơ chế bảo vệ ở đường I/O tương ứng.

### 36.2. IOMMU là một lớp, không phải phép bảo đảm tuyệt đối

Cách sử dụng, hỗ trợ driver, chính sách và phần cứng quyết định mức bảo vệ. Kernel/driver vẫn cần lập trình đúng để tránh cấp phép sai hoặc quản lý bộ đệm sai.

## 37. Mã ứng dụng, runtime và lỗi thiếu bộ nhớ

Ví dụ Python tạo một list rất lớn:

~~~python
def make_flags(count):
    if type(count) is not int or count < 0:
        raise ValueError("count phai la so nguyen khong am")
    return [False] * count
~~~

**Không nên gọi với count cực lớn trên hệ thống đang sử dụng**, vì một phép cấp phát như vậy có thể làm cạn bộ nhớ hoặc bị OS/runtime từ chối.

### 37.1. Những kết quả có thể xảy ra

Tùy hệ thống và thời điểm, chương trình có thể:

- Cấp phát thành công.
- Nhận **MemoryError** hoặc lỗi từ allocator.
- Bị OS giới hạn/chấm dứt khi áp lực bộ nhớ quá lớn.
- Gây ảnh hưởng tới hiệu năng chung vì swap/thrashing.

Không có bảo đảm rằng mọi trường hợp thiếu bộ nhớ luôn được chuyển thành một exception Python có thể xử lý nhẹ nhàng.

### 37.2. Overcommit

Một số hệ điều hành có chính sách **overcommit** cho phép hứa hẹn nhiều bộ nhớ logic hơn khả năng RAM/swap thực bảo đảm tại thời điểm đó. Vì vậy **cấp phát trả thành công không phải bảo đảm mọi trang sẽ luôn có thể trở thành cư trú khi được chạm tới**.

### 37.3. Giới hạn tài nguyên

Máy chủ có thể áp dụng giới hạn bộ nhớ qua cơ chế OS/container/cgroup hoặc dịch vụ quản lý. Một tiến trình bị kill vì vượt giới hạn riêng có thể xảy ra ngay cả khi toàn máy còn RAM.

## 38. Virtual memory và database

Một DBMS dùng bộ nhớ cho nhiều loại dữ liệu:

- Bộ đệm trang dữ liệu/chỉ mục.
- Trạng thái truy vấn và cấu trúc tính toán.
- Cache metadata.
- Các vùng mapping và thư viện.
- Bộ đệm ghi, WAL hoặc thành phần liên quan theo hệ thống.

### 38.1. Page cache và buffer pool

Một DBMS có thể tự quản lý **buffer pool**, trong khi OS cũng quản lý page cache tùy cách I/O được triển khai. Điều này có thể tạo những tương tác về dung lượng bộ nhớ và đường đọc/ghi.

Không nên giả định mọi DBMS dùng cùng một chiến lược cache hay luôn đi qua page cache như nhau.

### 38.2. Thiếu RAM ảnh hưởng tới query như thế nào?

Nếu tập chỉ mục và trang dữ liệu nóng không vừa trong RAM:

- Truy vấn có thể cần thêm I/O.
- Lập kế hoạch thực thi có thể tạo dữ liệu tạm trên ổ.
- Cache miss và pressure tăng.
- Throughput và latency thay đổi.

### 38.3. Tách vấn đề đúng tầng

Một query chậm có thể do **thiếu chỉ mục, thứ tự join, thống kê kém hoặc lock**; tăng RAM không thay thế tối ưu thuật toán truy vấn. Ngược lại, truy vấn tốt vẫn có thể chậm khi RAM quá ít để giữ working set cần thiết.

## 39. Trường hợp thực tế: server đọc tệp lớn

Giả sử một API mở tệp 8 GiB và trả về một phần nhỏ cho client.

### Cách làm không phù hợp

~~~python
def get_prefix_bad(path, size=1024):
    with open(path, "rb") as stream:
        data = stream.read()    # Có thể yêu cầu rất nhiều RAM.
    return data[:size]
~~~

Hàm có thể nạp toàn bộ tệp vào một đối tượng bytes dù chỉ cần 1024 byte.

### Cách phù hợp hơn

~~~python
def get_prefix(path, size=1024):
    if type(size) is not int or size < 0:
        raise ValueError("size phai khong am")
    with open(path, "rb") as stream:
        return stream.read(size)
~~~

### 39.1. So sánh chi phí

Với tệp N byte, số byte cần trả k nhỏ hơn nhiều N:

- Cách đầu có thể giữ O(N) dữ liệu trong không gian ứng dụng.
- Cách sau có thể chỉ tạo kết quả O(k) trong ứng dụng theo API đọc.
- Chi phí OS page cache và thiết bị còn phụ thuộc môi trường.

### 39.2. Bảo vệ endpoint

Ngoài việc đọc đúng k byte, API cần kiểm soát:

- Quyền đọc tệp.
- Giới hạn k để tránh yêu cầu rất lớn.
- Thời gian và số request đồng thời.
- Đường dẫn đầu vào, tránh truy cập file ngoài phạm vi cho phép.
- Phiên bản tệp nếu dữ liệu thay đổi trong lúc yêu cầu đang chạy.

Bộ nhớ ảo bảo vệ tiến trình nhưng **không thực thi hộ chính sách truy cập tệp hoặc logic API**.

## 40. Tối ưu và quan sát: đo gì trước?

Khi chẩn đoán ứng dụng dùng RAM cao hoặc chạy chậm, hãy đặt câu hỏi cụ thể.

| Hiện tượng | Phép quan sát hữu ích | Không nên kết luận vội |
| --- | --- | --- |
| Virtual size lớn | Mapping, reserve, allocator | “Đã chiếm từng ấy RAM” |
| RSS tăng | Private/shared, object retention, cache | “Chắc chắn rò rỉ bộ nhớ” |
| Major page faults nhiều | File I/O, swap, working set | “CPU quá yếu” |
| TLB misses nhiều | Bố cục, huge pages, số trang truy cập | “SSD chậm” |
| Swap hoạt động mạnh | RAM khả dụng, memory pressure, page churn | “Chỉ cần tăng xung CPU” |
| Segmentation fault | Địa chỉ, quyền, lifetime, out-of-bounds | “Ổ đĩa hỏng” |
| OOM kill | Giới hạn OS/container, committed/resident, áp lực | “Lúc cấp phát đã phải thất bại” |
| Nhiều thread không nhanh | Lock, NUMA, băng thông RAM, workload | “Thêm luồng luôn tăng tốc” |

### 40.1. Những nhóm số liệu nên phân biệt

- **Process memory:** virtual, resident, private/shared, allocations.
- **Paging:** minor/major faults, swap in/out, reclaim.
- **CPU/memory subsystem:** cache misses, TLB misses, memory bandwidth.
- **I/O:** độ trễ, throughput, queue, file reads/writes.
- **Ứng dụng:** số đối tượng, batch size, request latency, phân bố công việc.

### 40.2. Tìm đường đi tới hạn

Một request chậm 300 ms vì truy vấn DB/ổ lưu trữ, trong khi giải mã JSON mất 2 ms, thì tối ưu JSON còn 1 ms thường không thay đổi trải nghiệm đáng kể. Cần **đo thời gian từng chặng và tính đến cache nóng/lạnh**.

### 40.3. Kiểm thử với điều kiện biên

- Input lớn nhưng chỉ cần đọc một phần nhỏ.
- Số thread lớn và đối tượng dùng chung.
- Đọc ngẫu nhiên trên nhiều trang.
- Bộ nhớ bị giới hạn trong container.
- Tệp bị rút ngắn/thay đổi khi mapping.
- Khi hết bộ nhớ hoặc lỗi page fault.
- Nhiều tiến trình cùng chia sẻ vùng nhớ.

## 41. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “Cùng địa chỉ ảo là cùng địa chỉ vật lý” | Ánh xạ phụ thuộc tiến trình | Cùng VA có thể ánh xạ PFN khác |
| “Địa chỉ ảo lớn nghĩa dùng nhiều RAM” | Có reserve và demand paging | Xem RSS/commit/pressure |
| “Page fault là lỗi RAM hỏng” | Có fault hợp lệ như COW và demand-zero | Phân loại nguyên nhân |
| “TLB miss phải đọc SSD” | Dịch địa chỉ có thể tra RAM | TLB khác file/page cache |
| “Có trang ảo là luôn có RAM” | Trang có thể chưa cư trú | Có demand paging |
| “Trang chỉ đọc không thể chia sẻ” | Nhiều tiến trình có thể cùng đọc | Shared mapping có kiểm soát |
| “COW là mọi thay đổi tự đồng bộ” | Khi ghi có bản sao riêng | Phân biệt shared với private |
| “Cùng một tiến trình thì mọi thread an toàn” | Có race trên object mutable | Cần đồng bộ |
| “W^X loại bỏ mọi lỗ hổng” | Lỗi logic/điều khiển khác vẫn tồn tại | Defense in depth |
| “ASLR sửa lỗi con trỏ” | Chỉ ngẫu nhiên hóa bố trí | Sửa lỗi bộ nhớ ở cấp object |
| “Guard page bắt mọi overflow” | Lỗi có thể nằm trong trang vẫn được phép | Cần bounds checking |
| “mmap luôn nhanh hơn read” | Phụ thuộc access pattern và fault | Benchmark workload |
| “Giải phóng object là RSS giảm ngay” | Allocator có thể giữ vùng nhớ | Phân biệt allocator và OS |
| “Không có swap là không thiếu RAM” | OS vẫn có thể OOM | Xem pressure và giới hạn |
| “Thêm RAM luôn giảm page faults về 0” | Minor faults có thể là bình thường | Không nhắm tới mọi fault |
| “Mọi OS dùng LRU chính xác” | Chính sách thực khác nhau | Xem kernel/phiên bản |
| “Huge page luôn tốt” | Có internal fragmentation và chi phí COW | Đo theo workload |
| “Cấp phát thành công là không thể OOM sau đó” | Có overcommit và giới hạn | Xem chính sách hệ thống |
| “Bảo vệ trang bảo vệ từng phần tử mảng” | Đơn vị bảo vệ thường là trang | Cần an toàn bộ nhớ cấp ngôn ngữ |

## 42. Bài tập vận dụng

### Bài 1 — Cùng địa chỉ, khác tiến trình

Tiến trình A và B đều truy cập VA 0x4000. Vì sao hai địa chỉ có thể ứng với dữ liệu vật lý khác nhau?

### Bài 2 — Tách VPN và offset

Với trang 4096 byte, VA=10000 và VPN=2 ánh xạ tới PFN=7, hãy tính offset và địa chỉ vật lý.

### Bài 3 — Quyền truy cập

Một trang có quyền read + execute, không có write. Nêu kết quả khái niệm khi đọc, ghi và thực thi trên trang, giả định mọi thuộc tính khác cho phép.

### Bài 4 — TLB miss khác page fault

Hãy mô tả tình huống CPU không tìm thấy bản dịch trong TLB nhưng trang vẫn hiện diện và hợp lệ. Có cần đọc SSD không?

### Bài 5 — Demand-zero

Vì sao OS không được cấp trực tiếp một trang RAM cũ chứa dữ liệu bí mật của tiến trình A cho tiến trình B rồi để B đọc tùy ý?

### Bài 6 — Copy-on-write

Parent và child có cùng trang vật lý P sau fork bằng COW. Khi child ghi, có những bước khái niệm nào và parent nhìn thấy dữ liệu nào?

### Bài 7 — Page fault hợp lệ

Nêu ba trường hợp page fault có thể được xử lý thành công và một trường hợp dẫn đến lỗi truy cập.

### Bài 8 — Virtual size và RSS

Một chương trình reserve vùng địa chỉ 16 GiB nhưng chỉ chạm tới 64 MiB dữ liệu. Vì sao không thể kết luận nó chiếm 16 GiB RAM vật lý?

### Bài 9 — FIFO và Belady

Với chuỗi trang 1,2,3,4,1,2,5,1,2,3,4,5, FIFO dùng ba khung có bao nhiêu lỗi, bốn khung có bao nhiêu lỗi? Điều đó minh họa hiện tượng gì?

### Bài 10 — Swap và thrashing

Vì sao chương trình nhiều RAM ảo nhưng working set lớn hơn RAM vật lý có thể chậm nghiêm trọng dù CPU không tính toán nhiều?

### Bài 11 — W^X

Giải thích mục đích W^X và nêu một trường hợp runtime có thể cần thay đổi quyền trang khi hoạt động.

### Bài 12 — ASLR

ASLR làm gì? Vì sao nó không thay thế sửa lỗi out-of-bounds hay use-after-free?

### Bài 13 — Guard page

Vì sao guard page có thể phát hiện truy cập vượt biên stack nhưng không bảo đảm bắt mọi thao tác vượt ranh giới một mảng nhỏ?

### Bài 14 — Shared memory

Hai tiến trình cùng truy cập một vùng shared memory. Bộ nhớ ảo có tự bảo đảm việc tăng một counter không bị lost update không?

### Bài 15 — mmap

Một chương trình mmap tệp 20 GiB nhưng chỉ đọc 4 KiB đầu. Có cần toàn bộ 20 GiB cư trú RAM không? Cần lưu ý điều gì khi tệp đổi kích thước?

### Bài 16 — C và Python

Vì sao trả con trỏ tới một biến local tự động trong C là nguy hiểm nhưng trả một list Python có thể hợp lệ?

### Bài 17 — Huge pages

Nêu một lợi ích và hai đánh đổi của huge pages.

### Bài 18 — TLB shootdown

Vì sao nhiều lõi CPU phải phối hợp khi OS thay đổi quyền của một ánh xạ trang đang được cache?

### Bài 19 — OOM và overcommit

Vì sao một phép cấp phát có thể trả thành công ban đầu nhưng khi chương trình thật sự chạm nhiều trang về sau vẫn có thể bị thiếu bộ nhớ?

### Bài 20 — Cải thiện API đọc tệp

API chỉ cần trả 1024 byte đầu của tệp 8 GiB. Vì sao đọc toàn bộ file vào một bytes object là không phù hợp? Nêu một cách làm tốt hơn.

## 43. Gợi ý lời giải

**Bài 1.** Mỗi tiến trình thường có bảng ánh xạ/ngữ cảnh địa chỉ riêng; cùng VA có thể dịch thành những PFN khác nhau hoặc không hợp lệ ở một tiến trình.

**Bài 2.** VPN=2, offset=10000−2×4096=1808, PA=7×4096+1808=**30480**, với giả định ánh xạ và quyền hợp lệ.

**Bài 3.** Đọc được; ghi không được phép và có thể gây protection fault; thực thi được theo quyền trang nếu mọi ràng buộc khác cũng cho phép.

**Bài 4.** Bản dịch không có trong TLB nhưng bảng trang hợp lệ đang có ở RAM. CPU/OS tra bảng trang và có thể điền TLB; **không bắt buộc đọc SSD**.

**Bài 5.** Nếu cấp trang chưa làm sạch theo cơ chế bảo vệ phù hợp, B có thể đọc dữ liệu của A. OS cần bảo đảm nội dung ban đầu theo hợp đồng (ví dụ trang zeroed) trước khi cung cấp cho B.

**Bài 6.** Ghi tạo fault COW, OS cấp trang mới và sao chép nội dung, sửa ánh xạ của child rồi cho phép ghi. Parent tiếp tục nhìn thấy dữ liệu ở trang P không bị thay đổi bởi ghi riêng ấy.

**Bài 7.** Demand-zero, nạp trang file-backed hợp lệ, và COW là ba ví dụ có thể xử lý thành công. Truy cập địa chỉ không ánh xạ hoặc ghi trang chỉ đọc ngoài chính sách có thể bị từ chối.

**Bài 8.** Reserve địa chỉ không đồng nghĩa mỗi trang có RAM vật lý cư trú. Phải xem trang đã được commit/touch theo chính sách nào và chỉ số RSS, memory pressure.

**Bài 9.** Ba khung: **9 lỗi**, bốn khung: **10 lỗi** theo mô hình FIFO chuẩn. Đây là **Belady's anomaly**.

**Bài 10.** OS có thể phải thu hồi rồi nạp lại trang liên tục; thời gian chờ lưu trữ/swap tăng khiến công việc hữu ích giảm. Đó là thrashing.

**Bài 11.** W^X hạn chế trang vừa writable vừa executable. Một JIT có thể cần ghi mã rồi chuyển sang quyền thực thi theo cơ chế bảo vệ phù hợp.

**Bài 12.** ASLR ngẫu nhiên hóa một phần bố trí địa chỉ để giảm khả năng dự đoán địa chỉ. Nó không sửa bản chất việc ghi ngoài giới hạn hay dùng vùng nhớ hết lifetime.

**Bài 13.** Guard page bảo vệ theo trang. Một truy cập vượt một mảng nhỏ nhưng vẫn trong trang R–W có thể không kích hoạt lỗi quyền; cần bounds checking và an toàn bộ nhớ cấp object.

**Bài 14.** Không. Shared memory cho phép chia sẻ dữ liệu nhưng không tự làm thao tác đọc–tăng–ghi nguyên tử. Cần đồng bộ hoặc atomic operation phù hợp.

**Bài 15.** Không; các trang có thể được nạp theo nhu cầu khi truy cập. Nếu tệp bị rút ngắn/thay đổi đồng thời, ứng dụng phải xét hành vi API/OS và bảo vệ phiên bản dữ liệu.

**Bài 16.** Local tự động C hết lifetime khi hàm trả; con trỏ trỏ tới đó không còn hợp lệ để dereference. Trong Python, list do runtime quản lý có thể sống khi được caller giữ tham chiếu.

**Bài 17.** Lợi ích: một entry TLB có thể bao phủ vùng lớn, giảm áp lực dịch địa chỉ. Đánh đổi: lãng phí bộ nhớ trong trang lớn, khó cấp phát hoặc chi phí COW/thu hồi.

**Bài 18.** Các lõi có thể giữ bản dịch cũ trong TLB. Khi đổi quyền, OS/hardware cần bảo đảm thông tin cũ được vô hiệu hóa hoặc đồng bộ theo kiến trúc, nếu không quyền mới không được tuân thủ đúng.

**Bài 19.** Hệ thống có thể cho reserve/overcommit hoặc trì hoãn cấp trang vật lý; khi nhiều trang được chạm tới, tài nguyên thực có thể không đủ, dẫn tới lỗi/giới hạn/OOM kill tùy hệ thống.

**Bài 20.** Đọc toàn bộ file có thể cấp phát O(N) bộ nhớ cho N=8 GiB dù chỉ cần k=1024 byte. Dùng **stream.read(1024)** chỉ tạo dữ liệu ứng dụng theo lượng cần đọc và giảm áp lực RAM.

## 44. Checklist trước khi kết luận về bộ nhớ ảo

### Địa chỉ và ánh xạ

- [ ] Đã phân biệt địa chỉ ảo và địa chỉ vật lý?
- [ ] Có hiểu cùng VA ở hai tiến trình có thể khác PFN?
- [ ] Biết tính VPN, offset và PA khi có bảng ánh xạ?
- [ ] Có phân biệt MMU, TLB và bảng trang?
- [ ] Đã phân biệt TLB miss với page fault?

### Bảo vệ

- [ ] Có biết quyền R/W/X và các mức đặc quyền?
- [ ] Có phân biệt user/kernel?
- [ ] Hiểu W^X, ASLR và guard page là các lớp bảo vệ bổ sung?
- [ ] Không kỳ vọng trang bảo vệ phát hiện mọi lỗi object?
- [ ] Có xét quyền truy cập bộ nhớ dùng chung và DMA?

### Cấp phát và hiệu năng

- [ ] Đã phân biệt reserve/commit/resident theo nền tảng?
- [ ] Có biết working set, swap và thrashing?
- [ ] Có phân biệt private/shared pages và RSS?
- [ ] Hiểu COW và file-backed mapping?
- [ ] Có biết trang lớn là đánh đổi, không luôn tối ưu?
- [ ] Có đo TLB/cache misses và major faults đúng ngữ cảnh?
- [ ] Có tránh nạp toàn bộ tệp khi chỉ cần một phần nhỏ?

### Hệ thống thực

- [ ] Có xác định quyền và đồng bộ đối với shared memory?
- [ ] Có kiểm soát bộ nhớ đầu vào rất lớn và giới hạn container?
- [ ] Có hiểu vì sao cấp phát thành công không bảo đảm không OOM?
- [ ] Có phân biệt lỗi ứng dụng, protection fault và lỗi lưu trữ?
- [ ] Có dùng benchmark, trace và kiểm thử thay cho suy đoán?

## 45. Tổng kết

**Không gian địa chỉ ảo** cho mỗi tiến trình một cách nhìn có cấu trúc và được kiểm soát về bộ nhớ. **MMU**, **TLB** và **bảng trang** hỗ trợ dịch địa chỉ ảo tới địa chỉ vật lý, trong khi hệ điều hành quản lý những ánh xạ, quyền truy cập và các sự kiện như page fault.

**Page fault không luôn là lỗi**: demand paging, demand-zero và copy-on-write có thể dùng fault như một phần bình thường của quản lý bộ nhớ. Ngược lại, truy cập vùng không hợp lệ hoặc trái quyền có thể bị OS từ chối. Quyền R/W/X, tách user/kernel, W^X, ASLR và guard page là những lớp bảo vệ quan trọng, nhưng **không thay thế kiểm tra ranh giới, quản lý lifetime và phân quyền nghiệp vụ**.

Hiệu năng còn phụ thuộc working set, TLB, cache, thuật toán thay trang, swap và cách ứng dụng cấp phát/truy cập dữ liệu. **Virtual size không bằng RAM thực dùng; nhiều page fault không có nghĩa tất cả là đọc SSD; và thêm RAM không tự sửa lỗi thuật toán hay lỗi quyền.**

Khi phân tích một chương trình, hãy hỏi: **“Địa chỉ này thuộc không gian nào, ánh xạ tới đâu, thao tác có được phép không, trang hiện ở đâu, và chi phí nào phát sinh nếu phải lấy hoặc tạo trang ấy?”** Trả lời đúng những câu hỏi này là nền tảng để hiểu bảo vệ bộ nhớ và tối ưu hệ thống thực tế.

