# Đọc sơ đồ bộ nhớ của tiến trình và giải thích các nhóm số liệu

Khi một chương trình chạy, nó không chỉ chiếm một vùng RAM duy nhất. Hệ điều hành cấp cho tiến trình một **không gian địa chỉ ảo**; bên trong không gian đó có nhiều vùng ánh xạ với mục đích và nguồn dữ liệu khác nhau. Một phần chứa mã lệnh, một phần chứa dữ liệu tĩnh, heap, stack của các luồng, thư viện dùng chung, vùng ánh xạ tệp và những vùng phục vụ runtime hoặc hệ điều hành.

Các công cụ giám sát có thể hiển thị hàng loạt con số như **Virtual Size (VSZ/VSS), Resident Set Size (RSS), Working Set, Private Bytes, PSS, USS, Commit, Swap và Page Faults**. Những con số này đo các khía cạnh khác nhau. Nếu chỉ nhìn một số rồi kết luận “ứng dụng đang dùng từng ấy RAM” hoặc “bị rò rỉ bộ nhớ”, ta rất dễ chẩn đoán sai.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Mục tiêu là đọc được sơ đồ bộ nhớ của process, hiểu mỗi vùng đại diện cho điều gì, diễn giải đúng các nhóm số liệu và liên hệ chúng với hành vi của ứng dụng, runtime, hệ điều hành và phần cứng.

## 1. Bắt đầu từ không gian địa chỉ của tiến trình

Một process thông thường không truy cập RAM vật lý bằng cách tự chọn địa chỉ vật lý. Nó làm việc với **địa chỉ ảo (virtual address)** trong không gian địa chỉ mà hệ điều hành thiết lập và bảo vệ.

Khi CPU thực hiện lệnh đọc hoặc ghi bộ nhớ, phần cứng quản lý bộ nhớ (MMU) và các cấu trúc ánh xạ do OS quản lý giúp chuyển địa chỉ ảo thành vị trí vật lý hoặc xác định rằng trang cần được nạp/cấp phát. Cơ chế này tạo ra sự cô lập: hai process có thể cùng dùng một địa chỉ ảo nhưng ánh xạ tới những trang vật lý khác nhau.

~~~mermaid
flowchart TD
    P["Process A<br/>Virtual address space"] --> T["Page tables / mapping"]
    T --> R["RAM physical pages"]
    Q["Process B<br/>Virtual address space"] --> U["Page tables / mapping"]
    U --> R
    T -.->|"Có thể ánh xạ trang dùng chung"| R
    U -.->|"Có thể ánh xạ cùng trang"| R
~~~

Sơ đồ minh họa hai không gian địa chỉ riêng có thể cùng ánh xạ tới một trang vật lý dùng chung, chẳng hạn trang mã của thư viện dùng chung hoặc shared memory. Những vùng khác của mỗi process có thể ánh xạ tới các trang riêng.

**Virtual memory không đồng nghĩa với RAM đã sử dụng.** Một vùng địa chỉ ảo có thể đã được reserve hoặc map nhưng chưa có trang vật lý tương ứng trong RAM. Ngược lại, một trang có thể đang resident trong RAM vì được truy cập gần đây, dù ứng dụng không còn giữ nhiều object logic trong heap.

## 2. Sơ đồ bộ nhớ của một process thường gồm những vùng nào?

Sơ đồ khái niệm dưới đây mô tả một process ứng dụng thông thường. Địa chỉ thấp/cao và cách sắp xếp thực tế phụ thuộc hệ điều hành, kiến trúc, loader và runtime; hình không phải bản đồ địa chỉ cố định.

~~~mermaid
flowchart TB
    subgraph VA["Không gian địa chỉ ảo của một process (minh họa)"]
        direction TB
        K["Vùng dành cho kernel / vùng không gian không được process truy cập"]
        ST["Stack của các thread<br/>frame, biến cục bộ, return state"]
        MM["Memory mappings<br/>file mapping, shared memory, anonymous mapping"]
        SH["Shared libraries / runtime modules"]
        HP["Heap / vùng cấp phát động<br/>allocator, object, buffer"]
        DS["Data và BSS<br/>biến tĩnh / dữ liệu toàn cục"]
        RO["Read-only data<br/>hằng số, bảng dữ liệu"]
        TX["Text / code<br/>chỉ thị máy"]
        G["Guard pages / vùng bảo vệ"]
        K --- ST --- MM --- SH --- HP --- DS --- RO --- TX --- G
    end
~~~

Sơ đồ chỉ nêu những nhóm thường gặp; thứ tự thực tế có thể khác và có thể có nhiều vùng cùng loại nằm xen kẽ.

### 2.1. Text / code segment

Vùng chứa chỉ thị máy của executable hoặc module được nạp. Các trang code thường được ánh xạ với quyền đọc và thực thi; nhiều process có thể dùng chung trang mã của cùng một executable hoặc thư viện nếu nội dung không thay đổi.

Code segment không nhất thiết được đọc toàn bộ vào RAM ngay khi process khởi chạy. OS có thể dùng demand paging: trang chỉ được đưa vào khi thực sự được truy cập.

### 2.2. Read-only data

Chứa các dữ liệu chỉ đọc như hằng số, bảng tra cứu hoặc literal được bố trí trong image. Tùy định dạng và nền tảng, một phần dữ liệu có thể được gộp với vùng code hoặc mapping khác.

### 2.3. Data và BSS

- **Data segment:** thường chứa biến toàn cục hoặc biến tĩnh đã có giá trị khởi tạo khác 0 trong image.
- **BSS:** thường đại diện cho vùng biến toàn cục/tĩnh được khởi tạo bằng 0 hoặc không có dữ liệu khởi tạo tường minh; loader thiết lập trạng thái ban đầu phù hợp.

Tên gọi và ranh giới cụ thể phụ thuộc định dạng executable và toolchain. Không phải mọi runtime đều hiển thị chúng thành những mapping riêng dễ nhận diện.

### 2.4. Heap

Heap là vùng hoặc tập vùng phục vụ cấp phát động. Runtime allocator có thể lấy vùng từ OS rồi chia thành những block nhỏ cho object, buffer và cấu trúc dữ liệu.

Một process có thể có nhiều heap hoặc nhiều arena. Heap logic của runtime không nhất thiết tương ứng một mapping duy nhất trong sơ đồ OS. Allocator có thể giữ lại vùng đã lấy từ OS để tái sử dụng, ngay cả khi object ứng dụng đã được giải phóng.

### 2.5. Stack của các thread

Mỗi OS thread thường có stack riêng để lưu frame gọi hàm, biến cục bộ, địa chỉ quay về và trạng thái thực thi cần thiết. Thread mới có thể làm tăng lượng địa chỉ ảo được dành cho stack và có thể làm tăng lượng RAM resident khi stack được chạm tới.

Stack thường có giới hạn và có thể có guard page để phát hiện truy cập vượt phạm vi. Kích thước stack được reserve không nhất thiết bằng lượng RAM đang resident.

### 2.6. Memory mappings

OS có thể ánh xạ tệp, thư viện, shared memory hoặc vùng anonymous vào không gian địa chỉ. Mapping có thể private hoặc shared, read-only hoặc writable, file-backed hoặc anonymous.

Một mapping tệp lớn không có nghĩa toàn bộ tệp đã được đọc vào RAM. Chỉ những trang được truy cập mới có thể trở thành resident; các trang cũng có thể bị thu hồi khỏi RAM khi hệ thống cần bộ nhớ.

### 2.7. Shared libraries và runtime modules

Thư viện dùng chung thường được nạp thành các mapping riêng. Phần code read-only có thể được nhiều process chia sẻ cùng trang vật lý; dữ liệu writable thường cần trạng thái riêng cho từng process, trừ khi có cơ chế chia sẻ rõ ràng.

Runtime cũng có thể được liên kết tĩnh vào executable, nạp động như thư viện, hoặc nằm trong một host process. Vì vậy, không thấy mapping mang tên “runtime” không chứng minh chương trình không có runtime.

### 2.8. Guard pages và vùng bảo vệ

Một số vùng địa chỉ được để không truy cập hoặc đặt quyền đặc biệt nhằm phát hiện stack overflow, truy cập sai hoặc bảo vệ ranh giới. Chúng có thể xuất hiện trong sơ đồ virtual memory nhưng không tương ứng với lượng RAM vật lý lớn đang dùng.

## 3. Đọc sơ đồ theo địa chỉ, quyền và backing

Một bản memory map thường có nhiều cột. Cách hiển thị khác nhau giữa công cụ và OS, nhưng các thông tin thường cần đọc gồm:

| Trường | Ý nghĩa | Câu hỏi khi xem |
| --- | --- | --- |
| **Address range** | Khoảng địa chỉ ảo bắt đầu và kết thúc của mapping. | Vùng nào nằm ở đâu? Có overlap bất thường không? |
| **Size** | Kích thước vùng địa chỉ hoặc mapping. | Đây là virtual size hay resident size? |
| **Permissions** | Quyền đọc, ghi, thực thi hoặc chia sẻ. | Vì sao vùng này writable/executable? |
| **Private / shared** | Cách mapping hoặc trang được chia sẻ theo định nghĩa công cụ. | Có bao nhiêu phần thực sự dùng riêng? |
| **Backing / path** | Tệp hoặc đối tượng làm nguồn cho mapping; có thể là anonymous. | Vùng này đến từ executable, thư viện, file hay cấp phát động? |
| **Offset** | Vị trí trong file backing nếu có. | Mapping đang đại diện cho phần nào của file? |
| **Resident / dirty** | Trạng thái trang đang ở RAM hoặc đã được ghi thay đổi. | Vùng nào đang chiếm RAM thật, vùng nào cần ghi lại? |

Ví dụ một memory map Linux có thể có dòng tương tự:

~~~text
7f1200000000-7f1200200000 rw-p 00000000 00:00 0
7f1201000000-7f1201100000 r--p 00000000 08:01 12345 /usr/lib/example.so
7f1201100000-7f1201180000 r-xp 00100000 08:01 12345 /usr/lib/example.so
7f1201180000-7f12011a0000 rw-p 00180000 08:01 12345 /usr/lib/example.so
~~~

Đây là ví dụ minh họa, không phải output của một máy cụ thể. Trong /proc/PID/maps:

- Cột đầu là khoảng địa chỉ ảo.
- Các ký tự quyền thường biểu thị read/write/execute và private/shared mapping.
- Có offset, thông tin thiết bị/inode và đường dẫn nếu mapping dựa trên tệp.
- Mapping anonymous có thể không có đường dẫn tệp.

Không nên suy luận một mapping rw-p là heap của ứng dụng chỉ từ quyền. Nó có thể là arena allocator, anonymous mapping, stack, buffer hoặc vùng dữ liệu khác. Cần kết hợp địa chỉ, kích thước, backing, thông tin smaps và hoạt động runtime.

## 4. Virtual size (VSZ/VSS) là gì?

**Virtual Size** hoặc **Virtual Memory Size** mô tả tổng kích thước không gian địa chỉ ảo được tính theo quy tắc của công cụ. Trên Linux, VSZ thường dùng cho tổng vùng địa chỉ ảo của process; VSS là cách gọi phổ biến ở một số công cụ/định nghĩa khác.

Virtual size có thể bao gồm:

- Các vùng code/data được ánh xạ.
- Heap và anonymous mappings.
- Stack đã reserve.
- Shared libraries.
- Memory-mapped files.
- Vùng địa chỉ đã reserve nhưng chưa resident.
- Những vùng mapping khác tùy OS.

Vì vậy, VSZ lớn **không có nghĩa** process đang chiếm cùng lượng RAM vật lý.

Ví dụ, process có thể reserve một vùng địa chỉ ảo vài gigabyte để dùng dần, nhưng hiện mới chạm một phần nhỏ. Trên hệ 64-bit, không gian địa chỉ rộng khiến việc reserve vùng lớn thường ít phản ánh trực tiếp áp lực RAM.

### 4.1. Khi nào VSZ hữu ích?

VSZ có thể giúp nhận ra:

- Process tạo nhiều mapping hoặc reserve vùng địa chỉ rất lớn.
- Heap/stack/arena có xu hướng mở rộng.
- Số lượng thư viện hoặc file mapping tăng.
- Không gian địa chỉ gần giới hạn của kiến trúc hoặc giới hạn process.

Nhưng VSZ không đủ để trả lời “máy cần thêm bao nhiêu RAM vì process này?”. Để đánh giá áp lực RAM, cần xem resident/working set, private memory, commit và tình trạng hệ thống.

## 5. RSS: những trang đang resident trong RAM

**Resident Set Size (RSS)** là tổng lượng trang của process hiện đang resident trong RAM theo định nghĩa công cụ. RSS thường bao gồm trang private và trang shared mà process ánh xạ.

Điểm quan trọng: nếu hai process cùng ánh xạ một trang thư viện dùng chung, RSS của mỗi process có thể tính toàn bộ trang đó. Khi cộng RSS của hai process, cùng một trang vật lý có thể bị đếm nhiều lần.

RSS hữu ích để trả lời gần đúng: **“Bao nhiêu trang đang ở RAM và được ánh xạ vào process này?”** Nhưng nó không phải lúc nào cũng là lượng RAM riêng mà process độc quyền sử dụng.

RSS có thể tăng khi:

- Process chạm thêm các trang code hoặc data.
- Heap cấp phát và sử dụng thêm trang.
- Stack của thread tăng resident.
- Mapping tệp được đọc nhiều hơn.
- Shared library hoặc shared memory được truy cập.
- Runtime tạo cache hoặc giữ object.
- OS thay đổi trạng thái resident của các trang.

RSS có thể giảm khi trang bị reclaim, mapping bị unmap, memory được giải phóng hoặc process ngừng giữ vùng đó. Tuy nhiên, allocator có thể giữ vùng đã lấy từ OS nên giải phóng object không nhất thiết làm RSS giảm ngay.

## 6. PSS và USS: chia sẻ RAM được tính như thế nào?

Để tránh đếm toàn bộ trang shared cho từng process, một số công cụ cung cấp:

- **PSS (Proportional Set Size):** trang shared được chia tỷ lệ giữa những process đang chia sẻ nó; trang private được tính đầy đủ cho process.
- **USS (Unique Set Size):** phần resident memory riêng của process, không được chia sẻ với process khác theo định nghĩa công cụ; thường tương ứng các trang private resident.

Ví dụ có một trang vật lý 4 KiB được ba process cùng ánh xạ. Mỗi process có thể có RSS tính 4 KiB cho trang đó, nhưng PSS phân bổ khoảng 4/3 KiB cho mỗi process. Khi cộng PSS của các process cùng hệ thống, cách tính này giúp tránh đếm trùng trang shared, với điều kiện các số liệu được lấy đồng thời và theo cùng định nghĩa.

| Chỉ số | Trang private resident | Trang shared resident | Ý nghĩa |
| --- | --- | --- | --- |
| **RSS** | Tính đầy đủ | Thường tính đầy đủ cho từng process | Kích thước resident được ánh xạ vào process. |
| **PSS** | Tính đầy đủ | Chia theo tỷ lệ số process chia sẻ | Ước lượng phần resident được phân bổ cho process. |
| **USS** | Tính đầy đủ | Không tính phần shared | Ước lượng resident memory riêng của process. |

Các định nghĩa chi tiết có thể khác theo công cụ. PSS và USS không có sẵn ở mọi nền tảng hoặc mọi API. USS cũng không có nghĩa toàn bộ bộ nhớ riêng đã commit; nó thường tập trung vào phần resident riêng.

### 6.1. Ví dụ cộng số liệu

Giả sử process A và B cùng ánh xạ một thư viện có 20 MiB trang shared; mỗi process còn có 30 MiB trang private resident.

- RSS của A: khoảng 50 MiB.
- RSS của B: khoảng 50 MiB.
- Tổng RSS: khoảng 100 MiB.
- Nếu chỉ có A và B chia sẻ phần 20 MiB, PSS của mỗi process xấp xỉ 30 + 10 = 40 MiB.
- Tổng PSS xấp xỉ 80 MiB.
- USS của mỗi process xấp xỉ 30 MiB.

Con số thực tế phụ thuộc trang nào shared, số process ánh xạ, trạng thái resident và cách công cụ tính. Ví dụ chỉ minh họa lý do **tổng RSS có thể lớn hơn lượng trang vật lý duy nhất**.

## 7. Working Set, Private Bytes và Commit trên Windows

Windows sử dụng một số thuật ngữ khác. Khi xem Task Manager, Resource Monitor, Performance Monitor hoặc công cụ phân tích memory map, cần hiểu cột đang đo gì.

| Thuật ngữ thường gặp | Ý nghĩa tổng quát | Không nên nhầm với |
| --- | --- | --- |
| **Working Set** | Các trang của process hiện đang resident trong RAM theo định nghĩa Windows. Có thể gồm trang private và shareable. | Tổng virtual address space hoặc private memory. |
| **Working Set – Private** | Phần working set riêng của process theo bộ đếm/công cụ. | Tổng private committed bytes. |
| **Private Bytes** | Bộ nhớ private đã commit cho process theo định nghĩa bộ đếm Windows. | Lượng RAM hiện đang resident. |
| **Commit Size / Private Commit** | Một cách hiển thị lượng bộ nhớ đã commit, tùy công cụ. | RAM vật lý hiện dùng. |
| **Virtual Size** | Không gian địa chỉ ảo được dùng hoặc dành theo định nghĩa công cụ. | Working Set. |

Tên cột có thể khác giữa các phiên bản Windows và công cụ. Cần đọc mô tả counter cụ thể trước khi so sánh số liệu giữa hai nguồn.

Một process có Private Bytes cao nhưng Working Set thấp có thể có nhiều vùng private đã commit nhưng hiện không resident trong RAM. Ngược lại, Working Set có thể tăng do các trang file-backed hoặc shared được truy cập, trong khi Private Bytes ít thay đổi.

## 8. Commit, reserve và resident là ba khái niệm khác nhau

Một vùng nhớ ảo có thể trải qua các trạng thái khác nhau:

1. **Reserve:** dành một khoảng địa chỉ ảo để dùng sau; chưa nhất thiết có backing vật lý hoặc commit.
2. **Commit:** hệ điều hành chấp nhận cam kết cung cấp backing cho vùng nhớ theo mô hình quản lý của nó. Backing có thể là RAM hoặc pagefile/nguồn tương đương.
3. **Resident:** trang hiện có mặt trong RAM vật lý.

Một trang đã commit không nhất thiết đang resident. Một vùng đã reserve chưa nhất thiết đã commit. Vì vậy, các số liệu commit và RSS không thể thay thế cho nhau.

~~~mermaid
flowchart TD
    A["Virtual address range"]
    A --> B["Reserved"]
    B --> C["Committed"]
    C --> D["Resident in RAM khi được nạp/chạm"]
    D --> E["Có thể bị reclaim / page out"]
    E --> F["Có thể được nạp lại khi truy cập"]
~~~

Đây là mô hình khái quát; thuật ngữ và cơ chế cụ thể phụ thuộc OS. Một số nền tảng có cơ chế commit khác Linux overcommit, và không nên áp dụng tên counter của Windows trực tiếp cho Linux hoặc ngược lại.

### 8.1. Vì sao commit quan trọng?

Commit giúp hiểu **cam kết tài nguyên bộ nhớ** và nguy cơ hệ thống không thể đáp ứng thêm allocation, ngay cả khi RSS hiện tại chưa lớn. Nếu commit charge tăng gần giới hạn hệ thống, process có thể gặp lỗi cấp phát hoặc hệ thống chịu áp lực pagefile/backing.

Trên Linux, overcommit và cgroup memory accounting có mô hình khác Windows commit. Khi đọc số liệu, phải phân biệt:

- Bộ nhớ ảo được ánh xạ.
- Bộ nhớ đã được chạm và resident.
- Bộ nhớ anonymous/file-backed.
- Swap.
- Giới hạn memory của container/cgroup.
- Commit accounting nếu công cụ/OS cung cấp.

## 9. Page fault: khi truy cập trang không resident

**Page fault** xảy ra khi CPU truy cập địa chỉ mà trạng thái ánh xạ/trang yêu cầu OS xử lý. Page fault không tự động là lỗi chương trình. Nhiều page fault là một phần bình thường của virtual memory.

Hai nhóm thường gặp trên Linux:

- **Minor (soft) fault:** OS xử lý mà không cần đọc dữ liệu từ thiết bị lưu trữ, ví dụ trang đã có trong RAM hoặc cần thiết lập mapping/COW.
- **Major (hard) fault:** cần thao tác I/O để lấy trang từ backing store, chẳng hạn đọc file hoặc swap.

Trên nền tảng khác, cách phân loại và counter có thể khác. Một page fault có thể là hợp lệ và nhanh; số lượng lớn major faults có thể báo hiệu áp lực I/O hoặc working set không nằm vừa trong RAM.

### 9.1. Copy-on-write cũng có thể tạo page fault

Sau fork-like process creation, parent và child có thể cùng ánh xạ trang theo copy-on-write. Khi một bên ghi, OS xử lý fault, tạo bản sao trang và cập nhật mapping. Đây là hành vi dự kiến, không tự động là lỗi hoặc leak.

### 9.2. Page fault và memory leak khác nhau

- Page fault đo sự kiện truy cập trang cần OS can thiệp.
- Memory leak là tài nguyên bộ nhớ không còn cần nhưng vẫn bị giữ/không được thu hồi theo thiết kế.
- High page fault rate có thể do working set lớn, truy cập ngẫu nhiên, file mapping hoặc COW.
- Memory leak có thể làm RSS/commit tăng dần nhưng không nhất thiết tạo major page faults ngay.

Cần đọc nhiều chỉ số cùng lúc và quan sát theo thời gian.

## 10. Swap và pagefile

**Swap/pagefile** là nơi hệ điều hành có thể lưu một số trang bộ nhớ khi không giữ chúng trong RAM vật lý, theo cơ chế quản lý của nền tảng. Khi process truy cập lại trang đã bị đưa ra ngoài RAM, OS có thể cần đọc trang trở lại.

Swap không đồng nghĩa với “bộ nhớ process đang dùng” và cũng không nhất thiết là dấu hiệu lỗi. Một số trang ít được dùng có thể được đưa ra ngoài RAM để dành chỗ cho trang nóng hơn. Tuy nhiên, hoạt động swap-in/swap-out liên tục có thể làm hiệu năng suy giảm mạnh.

Cần phân biệt:

- **Swap used:** dung lượng swap/pagefile đang được sử dụng theo counter.
- **Swap I/O:** tốc độ đọc/ghi trang ra/vào swap.
- **RSS:** trang hiện resident của process.
- **Commit:** cam kết bộ nhớ theo mô hình OS.
- **Memory pressure:** tình trạng hệ thống thiếu khả năng đáp ứng nhu cầu bộ nhớ, có thể dẫn tới reclaim, swap hoặc kill process.

Một process có RSS giảm trong khi swap tăng không nhất thiết đã giải phóng dữ liệu logic. Có thể trang chỉ bị page out. Ngược lại, swap used cao nhưng không có swap I/O đáng kể có thể là các trang lạnh đã nằm trong swap từ lâu.

## 11. Heap của runtime và số liệu của OS

Runtime allocator thường quản lý bộ nhớ ở một tầng cao hơn OS. Khi ứng dụng yêu cầu object hoặc buffer, allocator có thể lấy block từ pool/arena đã có sẵn. Khi object được giải phóng, block có thể quay lại pool thay vì trả ngay cho OS.

~~~mermaid
flowchart TD
    A["Ứng dụng yêu cầu object"]
    R["Runtime allocator"]
    P["Pool / arena / free lists"]
    O["OS virtual memory / mappings"]
    H["RAM physical pages"]
    A --> R
    R -->|"Có block sẵn"| P
    R -->|"Cần thêm vùng"| O
    O --> H
    A -->|"Giải phóng object"| R
    R -->|"Tái sử dụng block"| P
~~~

Điều này tạo ra nhiều số liệu khác nhau:

- **Live bytes:** lượng dữ liệu object còn được ứng dụng/runtime giữ sống.
- **Allocated bytes:** lượng bộ nhớ allocator đã cấp cho các block đang dùng, có thể gồm overhead.
- **Reserved bytes:** vùng allocator giữ sẵn để cấp phát về sau.
- **Committed bytes:** vùng đã được OS cam kết backing theo mô hình nền tảng.
- **Resident bytes:** phần trang hiện có trong RAM.

Các con số này không bằng nhau. Ví dụ, live object giảm sau khi GC hoặc ứng dụng giải phóng dữ liệu, nhưng allocator vẫn giữ arena để tái sử dụng. Khi đó, live bytes giảm trong khi RSS có thể gần như không đổi.

### 11.1. Garbage collection và RSS

Runtime có garbage collector có thể thu hồi object không còn reachable. Nhưng GC không nhất thiết trả toàn bộ trang heap về OS ngay lập tức. Nó có thể giữ heap để giảm chi phí cấp phát trong tương lai, compact object hoặc tái sử dụng vùng trống.

Do đó:

- Heap used giảm là tín hiệu dữ liệu sống đã giảm.
- Heap committed/reserved có thể vẫn cao.
- RSS có thể không giảm ngay.
- Nếu memory pressure tăng, runtime hoặc OS có thể có cơ chế thu hồi/release thêm vùng.
- Nếu live heap tăng đều qua nhiều chu kỳ workload tương đương, cần kiểm tra retention, cache và leak.

Không nên đánh giá GC chỉ bằng RSS sau một lần thu gom.

## 12. Shared memory và file-backed memory

Một process có thể ánh xạ dữ liệu từ tệp hoặc vùng nhớ được chia sẻ. Những vùng này cần được phân biệt với heap riêng.

### 12.1. File-backed mapping

File-backed mapping liên kết một khoảng địa chỉ ảo với nội dung tệp. Khi process đọc một trang, OS có thể đưa trang file vào page cache và ánh xạ nó vào process. Nhiều process đọc cùng tệp có thể dùng chung trang vật lý.

Nếu process sửa mapping theo chế độ private copy-on-write, thay đổi có thể tạo trang riêng thay vì ghi vào tệp. Mapping shared writable có quy tắc khác và có thể làm thay đổi dữ liệu được chia sẻ hoặc file backing theo API.

### 12.2. Shared memory

Shared memory cho phép nhiều process ánh xạ cùng vùng nhớ vật lý hoặc đối tượng chia sẻ. Nó hữu ích cho IPC hiệu năng cao nhưng cần đồng bộ và quy tắc ownership rõ ràng.

### 12.3. Vì sao file mapping làm RSS tăng?

Một file mapping lớn có thể có virtual size lớn ngay cả khi chưa đọc toàn bộ. Khi ứng dụng truy cập nhiều trang, RSS có thể tăng. Nếu trang là file-backed và có thể được chia sẻ, PSS sẽ phân bổ phần dùng chung; RSS từng process có thể tính cả trang shared.

Khi phân tích memory, cần xem mapping nào là anonymous, file-backed, private hay shared, thay vì quy mọi vùng tăng lên thành heap leak.

## 13. Thread stack và ảnh hưởng tới memory footprint

Mỗi thread OS thường cần stack. Khi số lượng thread tăng, process có thể tăng virtual size đáng kể vì mỗi stack có một vùng địa chỉ được dành trước. Lượng RAM resident tăng tùy mức stack thực sự được sử dụng.

Ví dụ, 200 thread có stack reservation 1 MiB mỗi thread có thể làm virtual address reservation tăng xấp xỉ 200 MiB, nhưng không có nghĩa 200 MiB RAM vật lý đã được sử dụng. Một số hệ thống commit stack theo cách riêng; cần đọc counter đúng nền tảng.

Các dấu hiệu cần quan sát:

- Số thread tăng liên tục.
- Virtual size tăng theo số thread.
- RSS tăng khi thread chạm thêm stack page.
- Stack overflow hoặc lỗi tạo thread khi vượt giới hạn.
- Worker pool có số thread lớn hơn nhu cầu thực tế.

Task/coroutine không nhất thiết có stack OS riêng cho mỗi task. Một runtime có thể lưu continuation/frame trong heap hoặc dùng stackful coroutine với vùng stack riêng. Do đó, cần phân biệt **thread count** và **task count**.

## 14. Đọc số liệu trong một tình huống cụ thể

Giả sử một process có các số liệu minh họa sau:

| Chỉ số | Lúc T0 | Sau 10 phút |
| --- | ---: | ---: |
| Virtual size | 2.400 MiB | 3.100 MiB |
| RSS | 420 MiB | 680 MiB |
| PSS | 310 MiB | 470 MiB |
| USS | 190 MiB | 350 MiB |
| Runtime live heap | 120 MiB | 135 MiB |
| Runtime reserved heap | 300 MiB | 520 MiB |
| Thread count | 24 | 40 |
| Swap resident/usage attributed | 0 MiB | 0 MiB |

Đây là dữ liệu giả định. Một cách đọc có căn cứ:

- Virtual size tăng 700 MiB: có thêm mapping hoặc vùng địa chỉ được reserve/commit theo cách công cụ tính.
- RSS tăng 260 MiB: nhiều trang hơn đang resident.
- PSS và USS cũng tăng đáng kể: phần resident được phân bổ và phần private resident đều tăng.
- Live heap chỉ tăng 15 MiB: object sống của runtime không giải thích toàn bộ mức tăng RSS.
- Reserved heap tăng 220 MiB: allocator giữ thêm vùng để phục vụ cấp phát.
- Thread count tăng 16: stack và dữ liệu theo thread có thể góp phần.
- Không có swap được báo: hiện chưa thấy phần memory này được chuyển ra swap theo counter đang dùng.

**Chưa thể kết luận memory leak.** Cần xem mapping nào tăng, allocator arena nào tăng, thread được tạo bởi thành phần nào, cache có giới hạn không, và số liệu có giảm sau khi tải kết thúc hoặc workload lặp lại hay không.

## 15. Đọc xu hướng theo thời gian thay vì một ảnh chụp

Một snapshot chỉ cho biết trạng thái tại một thời điểm. Chẩn đoán cần chuỗi số liệu theo thời gian, gắn với tải và sự kiện ứng dụng.

| Mẫu quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| RSS tăng lúc khởi động rồi ổn định | Nạp code/data, cache ban đầu, allocator arena hoặc lazy initialization. |
| Live heap và USS cùng tăng qua mỗi chu kỳ | Object retention, cache không giới hạn hoặc leak. |
| Live heap giảm nhưng RSS không giảm | Allocator giữ arena, GC chưa trả trang hoặc page residency còn cao. |
| VSZ tăng nhưng RSS gần như không đổi | Reserve/mapping lớn nhưng chưa được chạm hoặc phần lớn chưa resident. |
| RSS tăng nhưng PSS ít đổi | Có thể tăng trang shared; cần xem mapping và số process cùng chia sẻ. |
| Thread count và VSZ tăng đồng thời | Thread creation, stack reservation hoặc worker leak. |
| Major faults và swap I/O tăng | Áp lực RAM, working set không nằm vừa hoặc truy cập mapping lạnh. |
| Anonymous private memory tăng liên tục | Heap/allocator, anonymous mapping hoặc vùng private khác; cần phân loại mapping. |
| File-backed RSS tăng khi đọc dữ liệu | Page cache/file mapping trở nên resident; không nhất thiết là heap leak. |

Nên đánh dấu các mốc: process start, deployment, tải tăng, cache warm-up, GC, thread pool resize, file mapping, restart và shutdown. Khi thấy đường biểu diễn thay đổi, đối chiếu với những sự kiện này.

## 16. Phân biệt memory leak, cache growth và allocator retention

Ba hiện tượng này có thể làm memory metrics tăng nhưng nguyên nhân và cách xử lý khác nhau.

### 16.1. Memory leak hoặc object retention ngoài ý muốn

Dữ liệu không còn cần nhưng vẫn được giữ bởi reference, registry, queue, callback, cache hoặc handle. Live heap hoặc private memory có thể tăng qua những chu kỳ workload tương đương mà không quay về mức nền.

Cần kiểm tra object retention, reference graph, allocation profile, queue backlog, listener/subscription và tài nguyên native.

### 16.2. Cache growth có chủ đích

Cache giữ dữ liệu để giảm latency hoặc I/O. Nó có thể tăng tới một giới hạn rồi ổn định, hoặc có chính sách TTL/eviction. Nếu không có giới hạn, cache có thể tạo memory growth không kiểm soát dù không phải leak theo nghĩa mất tham chiếu.

Cần xem cache size, hit/miss, eviction, TTL, cardinality và memory budget.

### 16.3. Allocator retention

Object đã được giải phóng nhưng allocator giữ block hoặc arena để tái sử dụng. Runtime live bytes giảm nhưng RSS không giảm tương ứng. Đây có thể là hành vi tối ưu bình thường; tuy nhiên, allocator retention quá lớn hoặc phân mảnh có thể làm footprint vượt ngân sách.

Cần xem allocated/free/reserved/committed metrics của allocator, fragmentation và khả năng trả vùng về OS.

| Dấu hiệu | Leak/retention | Cache growth | Allocator retention |
| --- | --- | --- | --- |
| Live object | Có thể tăng | Tăng theo cache entries | Có thể giảm |
| Cache metrics | Không nhất thiết | Thường tăng tương ứng | Không nhất thiết |
| Free blocks trong allocator | Có thể ít | Có thể ít nếu cache giữ object | Có thể tăng |
| RSS | Có thể tăng | Có thể tăng | Có thể giữ cao |
| Khi workload dừng | Thường vẫn giữ ngoài ý muốn | Có thể giữ theo TTL/eviction | Vẫn giữ arena để tái sử dụng |
| Hướng điều tra | Reference/retention graph | Cache policy và cardinality | Allocator stats và fragmentation |

Không nên kết luận từ RSS đơn lẻ. Cần kết hợp số liệu runtime, mapping OS và hành vi qua nhiều chu kỳ.

## 17. Memory fragmentation và chênh lệch giữa used/reserved

**Fragmentation** xảy ra khi bộ nhớ rảnh bị chia thành những vùng không thuận tiện cho yêu cầu cấp phát. Có thể phân biệt:

- **Internal fragmentation:** block được cấp lớn hơn lượng dữ liệu thực sự cần, phần dư nằm bên trong block.
- **External fragmentation:** tổng vùng rảnh đủ lớn nhưng bị chia thành nhiều mảnh, không có mảnh liên tục phù hợp yêu cầu.
- **Allocator overhead:** metadata, alignment, free list và cấu trúc quản lý làm tăng kích thước.
- **Page-level fragmentation:** cách cấp phát/thu hồi trang OS và bố trí vùng ảnh hưởng hiệu quả sử dụng.

Một allocator có thể báo tổng free bytes cao nhưng vẫn không đáp ứng một yêu cầu vùng liên tục lớn. Ngược lại, heap reserved lớn không nhất thiết lãng phí nếu vùng đó được tái sử dụng hiệu quả.

Khi phân tích, hãy phân biệt:

- Bytes ứng dụng thực sự dùng.
- Bytes allocator đã cấp cho block.
- Bytes allocator giữ lại.
- Bytes OS đã commit.
- Bytes resident trong RAM.

## 18. Đọc bộ nhớ trong container và môi trường giới hạn tài nguyên

Trong container hoặc môi trường quản lý tài nguyên, process có thể nhìn thấy virtual memory và RSS riêng, nhưng giới hạn thực tế còn phụ thuộc **cgroup/container memory accounting** hoặc cơ chế tương đương.

Một container có thể bị giới hạn memory thấp hơn RAM vật lý của máy host. Khi đó:

- Process RSS riêng lẻ chưa phản ánh đầy đủ memory charge của cgroup.
- Page cache/file-backed memory có thể được tính vào giới hạn container theo chính sách nền tảng.
- Shared pages có thể được tính theo quy tắc accounting của cgroup.
- Container có thể bị OOM kill dù host vẫn còn RAM.
- Một process có thể không phải process duy nhất dùng memory trong cgroup.

Cần xem cả process metrics và container-level metrics: current usage, limit, peak, memory events, reclaim, OOM counters và swap policy. Tên counter thay đổi theo phiên bản và nền tảng.

**Không cộng RSS của tất cả process rồi so thẳng với container limit** nếu không hiểu cách tính shared pages và page cache. Số liệu accounting ở cấp cgroup thường là góc nhìn phù hợp hơn cho câu hỏi “container còn bao nhiêu ngân sách bộ nhớ?”.

## 19. Cách thu thập số liệu trên một số nền tảng

Các lệnh dưới đây là ví dụ quan sát trên hệ thống mà người vận hành có quyền truy cập. Tên công cụ và khả năng có thể khác theo phiên bản OS.

### 19.1. Linux

~~~bash
# Tổng quan process: VSZ, RSS, số thread
ps -o pid,ppid,comm,vsz,rss,nlwp -p 1234

# Các vùng địa chỉ ảo và quyền mapping
cat /proc/1234/maps

# Thống kê chi tiết theo mapping, gồm RSS/PSS và private/shared
cat /proc/1234/smaps

# Bản tổng hợp một số chỉ số của process
cat /proc/1234/smaps_rollup

# Tổng quan bộ nhớ hệ thống
free -h
~~~

Cách sử dụng:

- **ps** cho snapshot tổng quan; đơn vị và cột cần được xác minh theo công cụ.
- **maps** giúp phân loại mapping theo địa chỉ, quyền và backing.
- **smaps** cung cấp số liệu chi tiết theo mapping, thường hữu ích để tìm vùng RSS/PSS/private tăng.
- **smaps_rollup** tổng hợp các vùng nếu kernel hỗ trợ.
- **free** cho góc nhìn toàn hệ thống, không thay thế số liệu process.

Đọc /proc cần quyền phù hợp và PID đúng namespace/container. Số liệu có thể thay đổi ngay trong lúc đọc vì process vẫn đang chạy.

### 19.2. Windows

Có thể bắt đầu bằng Task Manager hoặc Resource Monitor để xem:

- Working Set.
- Private Working Set hoặc memory riêng nếu công cụ cung cấp.
- Commit Size.
- Handle count và thread count.
- Biến động memory theo thời gian.

Performance Monitor có các counter theo process và hệ thống. Công cụ phân tích mapping như VMMap có thể giúp phân rã private data, heap, stack, image, mapped file và shareable pages. Cần kiểm tra định nghĩa counter của phiên bản công cụ đang dùng.

### 19.3. macOS và nền tảng khác

Activity Monitor và các công cụ hệ thống có thể cung cấp memory footprint, resident/physical footprint, compressed memory, swap và vùng mapping tùy phiên bản. Các thuật ngữ không nhất thiết tương đương trực tiếp với RSS/PSS/USS của Linux.

**Không so sánh hai nền tảng bằng cách chỉ ghép tên cột.** Trước hết phải xác định counter đang tính trang nào, shared memory ra sao và đơn vị/chu kỳ lấy mẫu thế nào.

## 20. Quy trình đọc sơ đồ bộ nhớ có hệ thống

Khi nhận một báo cáo memory map hoặc ảnh chụp công cụ giám sát, có thể đi theo trình tự:

1. **Xác định đối tượng:** PID/process, container, host, thời điểm và phiên bản chương trình.
2. **Xác định loại số liệu:** virtual, resident, private, shared, commit, swap hay runtime heap.
3. **Đọc tổng quan:** VSZ/VSS, RSS/Working Set, PSS/USS hoặc counter tương đương.
4. **Phân rã mapping:** code, data, heap, stack, shared libraries, file mapping, anonymous mapping.
5. **Xem backing và quyền:** file-backed hay anonymous, private hay shared, read/write/execute.
6. **Đối chiếu runtime:** live heap, allocator reserved/committed, GC, cache, object retention và thread count.
7. **Xem xu hướng:** so sánh nhiều snapshot dưới workload tương đương.
8. **Kiểm tra áp lực hệ thống:** available memory, swap I/O, page faults, container limit và OOM events.
9. **Đưa ra giả thuyết có bằng chứng:** chỉ rõ vùng/chỉ số tăng và nguyên nhân cần xác minh.
10. **Kiểm tra lại sau can thiệp:** thay đổi cache, worker, allocator hoặc workload rồi đo cùng cách.

### 20.1. Mẫu ghi nhận một lần phân tích

~~~text
Process / PID:
Host / container:
OS / architecture:
Application / runtime version:
Timestamp and workload:

Virtual address metrics:
  VSZ / VSS:
  Mapping count:
  Largest mappings:

Resident metrics:
  RSS / Working Set:
  PSS:
  USS / Private Working Set:

Commit and paging:
  Private Bytes / Commit:
  Swap:
  Minor / Major page faults:

Runtime metrics:
  Live heap:
  Allocated bytes:
  Reserved / committed heap:
  Cache size:
  Thread count:

Observed trend:
  Regions increasing:
  Regions stable/decreasing:
  Events correlated:

Hypothesis:
Evidence:
What remains unverified:
~~~

Mẫu này giúp tránh trộn số liệu OS với số liệu allocator/runtime và làm cho kết luận có thể so sánh giữa các lần đo.

## 21. Những nhầm lẫn cần tránh

**“VSZ bằng RAM đang sử dụng.”** Không. VSZ/VSS mô tả không gian địa chỉ ảo theo công cụ; nhiều vùng chưa resident.

**“RSS là lượng RAM process độc quyền dùng.”** Không. RSS có thể tính toàn bộ trang shared cho từng process.

**“Tổng RSS của mọi process bằng RAM vật lý đã dùng.”** Không. Shared pages có thể bị đếm nhiều lần; còn có kernel, page cache và các phần hệ thống khác.

**“PSS và USS có ở mọi OS.”** Không. Đây là các số liệu có định nghĩa và mức hỗ trợ tùy nền tảng/công cụ.

**“Heap used giảm thì RSS phải giảm.”** Không. Allocator có thể giữ arena, OS có thể giữ trang resident hoặc runtime chưa trả vùng cho OS.

**“Page fault là lỗi truy cập bộ nhớ.”** Không. Page fault là cơ chế bình thường của virtual memory; cần phân biệt loại và nguyên nhân.

**“Swap used cao chắc chắn đang swap liên tục.”** Không. Cần xem swap I/O và xu hướng theo thời gian.

**“Thread stack reservation là lượng RAM đã dùng.”** Không. Vùng địa chỉ dành cho stack và trang stack resident là hai đại lượng khác nhau.

**“Memory map có vùng anonymous nghĩa là heap.”** Không. Anonymous mapping có thể là heap arena, stack, shared memory, buffer hoặc vùng khác.

**“Container có limit 1 GiB thì RSS các process phải cộng đúng 1 GiB.”** Không. Cgroup accounting, page cache và shared pages có quy tắc riêng.

**“Một snapshot RSS tăng chứng minh leak.”** Không. Cần phân tích live object, cache, allocator retention, mapping, thread và xu hướng dưới workload tương đương.

## 22. Ghi nhớ

Sơ đồ bộ nhớ của process mô tả **không gian địa chỉ ảo và các mapping**: code, dữ liệu tĩnh, heap, stack, thư viện, file mapping, shared memory và vùng bảo vệ. Các vùng này có thể được cấp phát, reserve, commit và nạp vào RAM theo những thời điểm khác nhau.

Các chỉ số quan trọng trả lời những câu hỏi khác nhau:

- **VSZ/VSS:** process có bao nhiêu không gian địa chỉ ảo theo định nghĩa công cụ?
- **RSS/Working Set:** bao nhiêu trang hiện resident trong RAM?
- **PSS:** phần resident được phân bổ theo tỷ lệ chia sẻ là bao nhiêu?
- **USS/Private Working Set:** phần resident riêng của process là bao nhiêu?
- **Commit/Private Bytes:** bao nhiêu bộ nhớ đã được cam kết hoặc cấp riêng theo mô hình OS?
- **Swap/Page Faults:** trang có bị đưa ra ngoài RAM hoặc cần OS xử lý khi truy cập không?
- **Runtime heap metrics:** ứng dụng còn giữ bao nhiêu object, allocator đã cấp hoặc giữ lại bao nhiêu vùng?

Ba nguyên tắc khi chẩn đoán:

1. **Không đồng nhất địa chỉ ảo với RAM vật lý.** Mapping lớn không nhất thiết resident lớn.
2. **Không cộng hoặc so sánh các chỉ số khác định nghĩa.** Shared pages, commit và page cache làm số liệu khác nhau giữa process, container và host.
3. **Đọc cùng lúc sơ đồ, số liệu runtime và xu hướng theo thời gian.** Chỉ khi đối chiếu mapping, allocator, object sống, thread, workload và áp lực hệ thống mới có thể phân biệt warm-up, cache growth, allocator retention, paging và memory leak.

Cách đọc này áp dụng cho process và runtime của phần mềm nói chung. Nó không phụ thuộc ngôn ngữ lập trình, bởi hệ điều hành và runtime đều phải quản lý những vùng nhớ, trang và tài nguyên thực thi để chương trình hoạt động.
