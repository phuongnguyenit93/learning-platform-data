# Phân biệt bộ nhớ ảo, RSS, cache trang và bộ nhớ thực sự sẵn có

Khi một máy Linux còn rất ít RAM được báo là free, điều đó chưa chắc có nghĩa hệ thống sắp hết bộ nhớ. Kernel thường dùng RAM nhàn rỗi để lưu dữ liệu tệp đã đọc, metadata và các trang có thể thu hồi. Khi ứng dụng cần RAM, một phần cache sạch có thể được giải phóng để cấp trang cho tiến trình. Ngược lại, một tiến trình có vùng địa chỉ ảo rất lớn chưa chắc đang chiếm nhiều RAM vật lý, vì nhiều vùng chỉ được ánh xạ hoặc dành chỗ mà chưa có trang vật lý tương ứng.

Để đọc số liệu bộ nhớ đúng, cần phân biệt ít nhất bốn khái niệm:

- **Bộ nhớ ảo (virtual memory/address space):** không gian địa chỉ mà tiến trình nhìn thấy và dùng để tham chiếu code, dữ liệu, stack, heap, thư viện và các vùng ánh xạ.
- **RSS (Resident Set Size):** lượng trang của một tiến trình hiện đang cư trú trong RAM vật lý.
- **Page cache (cache trang):** RAM kernel dùng để lưu nội dung tệp và hỗ trợ I/O; một phần có thể thu hồi khi cần.
- **MemAvailable (bộ nhớ ước tính có thể sử dụng):** ước lượng của Linux về lượng RAM có thể cấp cho ứng dụng mới mà không cần swap đáng kể, có xét đến cache và một số vùng có thể thu hồi.

Các chỉ số này mô tả những góc nhìn khác nhau. Không thể lấy VIRT làm RAM đã dùng, không thể cộng RSS của mọi tiến trình để suy ra chính xác RAM toàn máy, và không nên xem page cache là bộ nhớ bị lãng phí. Bài học dùng Linux làm ví dụ chính, vì Linux cung cấp nhiều số liệu qua /proc và các công cụ quen thuộc; tên gọi và cách tính trên hệ điều hành khác có thể khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích không gian địa chỉ ảo và cách MMU/page table ánh xạ địa chỉ ảo sang RAM vật lý.
2. Phân biệt VIRT/VSZ với RSS và hiểu vì sao vùng địa chỉ lớn không đồng nghĩa RAM lớn.
3. Giải thích RSS gồm các loại trang cư trú nào và vì sao trang dùng chung có thể bị đếm lặp giữa nhiều tiến trình.
4. Phân biệt RSS, PSS và bộ nhớ riêng của tiến trình ở mức khái niệm.
5. Mô tả page cache, trang sạch/trang bẩn và khả năng thu hồi bộ nhớ.
6. Phân biệt page cache với CPU cache và các loại cache khác.
7. Đọc MemFree, Cached, Buffers, SReclaimable, Swap và MemAvailable trong /proc/meminfo.
8. Giải thích vì sao RAM free thấp vẫn có thể là trạng thái bình thường.
9. Nhận diện memory pressure, page fault, swap activity và nguy cơ OOM.
10. Dùng free, ps, /proc/PID/status, smaps_rollup và vmstat để điều tra bộ nhớ.
11. Phân biệt số liệu bộ nhớ của host với giới hạn bộ nhớ trong container/cgroup.
12. Xây dựng quy trình chẩn đoán khi máy hoặc một tiến trình có vẻ dùng quá nhiều RAM.

## 1. Vì sao có nhiều chỉ số bộ nhớ?

### 1.1. Một máy tính, nhiều góc nhìn

Hệ điều hành phải trả lời các câu hỏi khác nhau:

- Tiến trình có thể tham chiếu đến những địa chỉ nào?
- Bao nhiêu trang của tiến trình đang thực sự nằm trong RAM?
- Bao nhiêu RAM đang chứa dữ liệu tệp có thể dùng lại?
- Bao nhiêu RAM có thể cấp thêm ngay hoặc sau khi thu hồi cache?
- Hệ thống có đang phải đẩy trang ra swap hoặc đọc lại trang từ đĩa không?
- Một container có đang gần chạm giới hạn bộ nhớ dù host còn RAM không?

Mỗi câu hỏi cần một chỉ số riêng. Ví dụ VIRT trả lời gần với câu hỏi về phạm vi địa chỉ ảo; RSS mô tả trang đang cư trú của một tiến trình; MemAvailable mô tả ước lượng toàn hệ thống. Các số liệu không thể thay thế cho nhau.

### 1.2. Bảng phân biệt nhanh

| Chỉ số/khái niệm | Phạm vi | Ý nghĩa | Không có nghĩa là |
| --- | --- | --- | --- |
| Virtual address space / VIRT / VSZ | Một tiến trình | Kích thước vùng địa chỉ ảo đã ánh xạ hoặc dành chỗ theo cách công cụ báo cáo | RAM vật lý đang dùng |
| RSS | Một tiến trình | Trang hiện cư trú trong RAM và được tính cho tiến trình | Lượng RAM riêng biệt mà tiến trình sở hữu độc quyền |
| PSS | Một tiến trình | RSS có chia tỷ lệ cho các trang dùng chung | Một chỉ số toàn máy có thể cộng mọi loại tài nguyên |
| Page cache | Toàn hệ thống | Trang RAM lưu nội dung tệp để tăng tốc I/O | RAM chắc chắn không thể cấp cho ứng dụng |
| MemFree | Toàn hệ thống | Trang RAM hiện không được sử dụng | Tổng lượng RAM có thể cấp thêm |
| MemAvailable | Toàn hệ thống | Ước lượng RAM có thể cấp thêm mà không cần swap đáng kể | Bảo đảm cấp phát thành công mọi yêu cầu |
| Swap used | Toàn hệ thống hoặc tiến trình tùy công cụ | Dung lượng swap đang chứa trang đã bị đẩy khỏi RAM | Tổng lượng RAM đang sử dụng |

### 1.3. RAM trống thấp không tự động là lỗi

Kernel tận dụng RAM nhàn rỗi làm cache để giảm số lần đọc từ thiết bị lưu trữ. Nếu dữ liệu được đọc lại, cache giúp truy cập nhanh hơn. Nếu ứng dụng cần RAM, kernel có thể thu hồi một số trang cache phù hợp.

Vì vậy, trên một máy hoạt động tốt, MemFree có thể thấp trong khi MemAvailable vẫn còn nhiều. Cần xem đồng thời MemAvailable, swap-in/swap-out, page fault, OOM events, độ trễ ứng dụng và giới hạn cgroup trước khi kết luận hệ thống thiếu RAM.

## 2. Bộ nhớ ảo và không gian địa chỉ tiến trình

### 2.1. Địa chỉ ảo là gì?

Chương trình thường thao tác với **địa chỉ ảo (virtual address)**. Mỗi tiến trình có một không gian địa chỉ riêng theo mô hình bảo vệ của hệ điều hành. Khi CPU thực hiện lệnh đọc/ghi bộ nhớ, MMU (Memory Management Unit) và page table hỗ trợ dịch địa chỉ ảo thành địa chỉ vật lý hoặc xác định rằng trang chưa có mapping hợp lệ.

~~~text
Tiến trình A                         RAM vật lý
Địa chỉ ảo                           Khung trang
┌───────────────┐                    ┌───────────────┐
│ 0x1000        │ ── page table ───> │ Frame 42      │
│ 0x2000        │ ── page table ───> │ Frame 17      │
│ 0x3000        │ ── chưa resident   │ chưa có frame │
└───────────────┘                    └───────────────┘

Tiến trình B có page table riêng.
Cùng một địa chỉ ảo ở A và B không nhất thiết trỏ tới cùng dữ liệu.
~~~

Địa chỉ ảo giúp:

- Cách ly bộ nhớ giữa các tiến trình.
- Cấp phát vùng nhớ liên tục về mặt logic dù RAM vật lý phân tán.
- Ánh xạ tệp và thư viện vào không gian địa chỉ.
- Hỗ trợ demand paging và swap.
- Áp dụng quyền đọc/ghi/thực thi theo từng vùng.

### 2.2. Các vùng thường gặp trong address space

Một tiến trình native thường có các mapping như:

~~~text
Địa chỉ ảo cao
┌────────────────────────────────────┐
│ Stack                              │
├────────────────────────────────────┤
│ Shared libraries / mmap regions    │
├────────────────────────────────────┤
│ Heap                               │
├────────────────────────────────────┤
│ BSS                                │
├────────────────────────────────────┤
│ Data                               │
├────────────────────────────────────┤
│ Text / executable code             │
└────────────────────────────────────┘
Địa chỉ ảo thấp
~~~

Sơ đồ chỉ mang tính khái quát. Thứ tự và vị trí thực tế phụ thuộc kiến trúc, ABI, ASLR, linker, runtime và các mapping do ứng dụng tạo. Stack của nhiều luồng có thể có các mapping riêng; shared libraries và file mapping có thể nằm ở những vị trí khác nhau.

### 2.3. Ánh xạ không đồng nghĩa đã chiếm RAM

Một tiến trình có thể dành trước một vùng địa chỉ lớn nhưng chưa truy cập các trang đó. Ví dụ, ứng dụng dùng mmap để tạo một vùng địa chỉ ảo 4 GiB; điều này không có nghĩa 4 GiB RAM vật lý được cấp ngay.

Một số trang chỉ được cấp khi tiến trình chạm tới chúng. Đây là demand paging. Với vùng file mapping, trang có thể được đọc từ file khi truy cập. Với vùng anonymous, kernel có thể cấp trang zero-filled khi cần. Các chi tiết cấp phát phụ thuộc hệ điều hành và chính sách overcommit.

### 2.4. VIRT và VSZ trên Linux

Các công cụ như ps và top thường hiển thị VIRT hoặc VSZ. Trên Linux, chúng gần với tổng kích thước không gian địa chỉ ảo mà tiến trình có mapping hoặc được tính vào virtual memory size.

VIRT/VSZ có thể bao gồm:

- Code và dữ liệu của executable.
- Heap và stack.
- Shared libraries.
- File mapping qua mmap.
- Vùng địa chỉ được reserve nhưng chưa resident.
- Mapping chia sẻ với tiến trình khác.

Do đó, VIRT/VSZ không cho biết lượng RAM vật lý mà tiến trình đang dùng. Một tiến trình có VIRT vài chục GiB nhưng RSS chỉ vài trăm MiB là điều có thể xảy ra, chẳng hạn khi nó reserve vùng địa chỉ lớn hoặc map file mà chỉ chạm vào một phần.

### 2.5. Virtual memory không chỉ là swap

Trong giao tiếp thông thường, đôi khi người ta dùng “virtual memory” để chỉ RAM cộng swap hoặc page file. Trong kiến trúc hệ điều hành, virtual memory rộng hơn: đó là cơ chế địa chỉ hóa, ánh xạ, bảo vệ và quản lý trang. Swap chỉ là một trong các cơ chế hỗ trợ giữ nội dung của một số trang không resident trong RAM.

Một tiến trình có thể có address space lớn dù swap bằng 0. Ngược lại, hệ thống có thể dùng swap trong khi tổng VIRT của các tiến trình không quá lớn.

## 3. RSS: trang của tiến trình đang nằm trong RAM

### 3.1. RSS là gì?

**Resident Set Size (RSS)** là lượng bộ nhớ vật lý hiện đang cư trú trong RAM được tính cho một tiến trình. RSS phản ánh những trang đang resident, thay vì toàn bộ không gian địa chỉ mà tiến trình có thể sử dụng.

RSS thường bao gồm các loại trang resident như:

- Trang anonymous: heap, stack và dữ liệu không gắn trực tiếp với file.
- Trang file-backed: executable, shared library và file được mmap.
- Trang shared memory: vùng bộ nhớ chia sẻ đang resident.

Trên Linux, /proc/PID/status có các trường như VmRSS, RssAnon, RssFile và RssShmem. Các số liệu tổng hợp trong status có thể không chính xác tuyệt đối tại mọi thời điểm do cách kernel cập nhật theo hướng tối ưu hiệu năng; khi cần phân tích chi tiết hơn, dùng smaps hoặc smaps_rollup.

### 3.2. RSS không phải bộ nhớ độc quyền

Giả sử hai tiến trình cùng nạp một thư viện shared library. Các trang code của thư viện có thể được hai tiến trình cùng ánh xạ và cùng sử dụng trong RAM.

~~~text
Process A RSS ─────┐
                   ├── cùng tham chiếu một physical page
Process B RSS ─────┘

Nếu cộng RSS(A) + RSS(B), physical page dùng chung có thể bị đếm hai lần.
~~~

Vì thế, tổng RSS của mọi tiến trình có thể lớn hơn RAM vật lý thực sự được sử dụng. Không nên cộng cột RSS của ps để kết luận máy đang tiêu thụ bao nhiêu RAM duy nhất.

### 3.3. RssAnon, RssFile và RssShmem

Trên Linux, /proc/PID/status có thể cung cấp ba thành phần:

- **RssAnon:** trang anonymous resident, thường gồm heap và stack.
- **RssFile:** trang file-backed resident, ví dụ executable, thư viện và file mapping.
- **RssShmem:** trang shared memory resident, tùy loại mapping và cách kernel phân loại.

Ba trường này giúp hiểu RSS được tạo từ đâu. Chúng không phải lúc nào cũng cộng khớp hoàn toàn với VmRSS do thời điểm cập nhật và cách kernel tính số liệu.

### 3.4. PSS: chia tỷ lệ trang dùng chung

**Proportional Set Size (PSS)** phân bổ một phần của trang dùng chung cho mỗi tiến trình đang chia sẻ trang đó. Ví dụ một physical page được ba tiến trình map, mỗi tiến trình nhận khoảng một phần ba dung lượng trang trong PSS.

~~~text
Một vùng shared gồm 3 trang, tổng 12 KiB
Process A map vùng: PSS tính khoảng 4 KiB
Process B map vùng: PSS tính khoảng 4 KiB
Process C map vùng: PSS tính khoảng 4 KiB

Tổng PSS phân bổ cho trang = 12 KiB
~~~

PSS hữu ích hơn RSS khi muốn ước tính phần resident memory được phân bổ cho từng tiến trình mà tránh đếm trùng toàn bộ shared pages. PSS vẫn là chỉ số kế toán; nó không phản ánh mọi chi phí kernel, cache toàn máy hay giới hạn cgroup.

### 3.5. USS và bộ nhớ riêng

Một số công cụ như smem còn hiển thị **USS (Unique Set Size)**, gần với tổng trang resident chỉ được tiến trình đó sử dụng. USS có ích khi ước lượng bộ nhớ có thể giải phóng nếu tiến trình kết thúc, nhưng cách phân loại phụ thuộc công cụ và loại mapping.

Có thể nhớ:

- RSS: tất cả trang resident được tính cho tiến trình, kể cả shared.
- PSS: chia tỷ lệ phần shared giữa các tiến trình.
- USS: phần resident riêng, không chia sẻ theo định nghĩa công cụ.

Không có chỉ số đơn lẻ nào luôn trả lời mọi câu hỏi về bộ nhớ.

## 4. Page cache là gì?

### 4.1. Kernel dùng RAM để cache dữ liệu tệp

Khi ứng dụng đọc một file, kernel có thể giữ các trang dữ liệu vừa đọc trong RAM. Lần đọc tiếp theo có thể được phục vụ từ page cache thay vì phải đọc lại từ SSD/HDD.

**Page cache** là cache ở cấp kernel cho nội dung file. Nó giúp:

- Giảm I/O vật lý lặp lại.
- Tăng tốc đọc tệp.
- Hỗ trợ file-backed mmap.
- Cho phép gom và trì hoãn ghi dữ liệu theo cơ chế writeback.
- Tận dụng RAM nhàn rỗi để tăng hiệu năng I/O.

Ví dụ, khi đọc một file log 2 GiB, kernel có thể đưa một phần hoặc phần lớn các trang file vào RAM. Dữ liệu này có thể vẫn được giữ lại sau khi ứng dụng đóng file để lần đọc sau nhanh hơn.

### 4.2. Page cache không đồng nghĩa RSS

Page cache và RSS là hai góc nhìn khác nhau:

- Page cache tính các trang dữ liệu file được kernel giữ trong bộ nhớ.
- RSS tính các trang resident được ánh xạ và tính cho một tiến trình cụ thể.

Nếu một file được đọc bằng read(), dữ liệu có thể nằm trong page cache mà không nhất thiết xuất hiện trong RSS của tiến trình như một mapping file. Nếu file được mmap(), các trang file resident được ánh xạ vào tiến trình và có thể xuất hiện trong RSS/RssFile.

Một trang vật lý có thể vừa là trang page cache vừa được ánh xạ vào một hoặc nhiều tiến trình. Vì vậy, không cộng page cache với tổng RSS như thể chúng luôn là hai tập trang tách biệt.

### 4.3. Trang sạch và trang bẩn

Page cache có thể gồm:

- **Clean page:** nội dung trong RAM khớp với dữ liệu trên backing storage. Kernel thường có thể loại bỏ trang này và đọc lại từ file khi cần.
- **Dirty page:** nội dung trong RAM đã thay đổi và chưa được ghi lại đầy đủ xuống backing storage. Kernel cần writeback trước khi có thể loại bỏ an toàn trong nhiều trường hợp.

~~~text
File trên storage
       │
       │ read
       ▼
Page cache (clean)
       │
       │ ứng dụng sửa dữ liệu qua mapping/write
       ▼
Page cache (dirty)
       │
       │ writeback
       ▼
Storage được cập nhật
~~~

Dirty page không thể được loại bỏ đơn giản như clean page nếu dữ liệu cần được bảo toàn. Kernel có thể ghi chúng xuống storage rồi mới thu hồi.

### 4.4. Cache có thể thu hồi nhưng không phải luôn miễn phí

Page cache sạch thường có thể được thu hồi tương đối nhanh. Nhưng thu hồi cache có thể gây I/O đọc lại sau đó, làm giảm hiệu năng. Trang bẩn cần writeback; metadata, slab và các vùng kernel khác cũng có điều kiện thu hồi riêng.

Vì vậy, “reclaimable” không có nghĩa là “hoàn toàn miễn phí và luôn có thể thu hồi ngay lập tức”. MemAvailable là ước lượng có xét đến các yếu tố này, không phải phép cộng đơn giản tất cả cache.

### 4.5. Page cache khác CPU cache

| Loại cache | Nằm ở đâu | Lưu gì | Mục tiêu |
| --- | --- | --- | --- |
| Page cache | RAM do kernel quản lý | Trang dữ liệu file | Giảm I/O storage |
| L1/L2/L3 CPU cache | Trong/gần CPU | Cache line từ RAM | Giảm độ trễ truy cập bộ nhớ |
| Application cache | Trong RAM của tiến trình hoặc dịch vụ | Kết quả/dữ liệu ứng dụng | Tránh tính toán hoặc truy vấn lặp |
| DNS cache | Trong resolver/client/server | Kết quả phân giải tên | Giảm truy vấn DNS |

Khi công cụ báo buff/cache, thông thường nó nói về bộ nhớ kernel dùng cho cache và buffer, không phải tổng dung lượng L1/L2/L3 của CPU.

## 5. MemFree, Cached và MemAvailable trên Linux

### 5.1. MemFree

MemFree trong /proc/meminfo là lượng RAM hiện không được sử dụng. Nó là một số liệu hữu ích nhưng không phản ánh đầy đủ khả năng cấp phát thêm vì kernel có thể thu hồi một số cache và vùng reclaimable khác.

Nếu MemFree thấp, chưa thể kết luận máy sắp hết RAM. Cần kiểm tra MemAvailable và các dấu hiệu áp lực bộ nhớ.

### 5.2. Cached và Buffers

Trong /proc/meminfo:

- **Cached:** bộ nhớ được dùng làm page cache theo cách kernel báo cáo; một số loại bộ nhớ được thống kê riêng.
- **Buffers:** bộ nhớ dùng cho buffer của block device và một số metadata liên quan.
- **SReclaimable:** một phần slab kernel có thể thu hồi trong điều kiện phù hợp.
- **Shmem:** bộ nhớ shared memory/tmpfs theo cách kernel thống kê.

Các trường này có quy tắc kế toán riêng và không nên tự cộng trừ một cách máy móc. Công cụ free thường tổng hợp thành cột buff/cache.

### 5.3. MemAvailable

**MemAvailable** là ước lượng của kernel Linux về lượng bộ nhớ có thể cấp cho tiến trình mới mà không cần swap đáng kể. Ước lượng này xét đến free pages, một phần page cache, slab có thể thu hồi và các watermark/bảo lưu bộ nhớ của kernel.

MemAvailable hữu ích hơn MemFree khi đánh giá máy còn bao nhiêu RAM có thể dùng. Tuy nhiên:

- Đây là ước lượng, không phải cam kết mọi allocation đều thành công.
- Một allocation lớn, liên tục hoặc yêu cầu đặc biệt có thể thất bại dù MemAvailable còn đáng kể.
- Fragmentation, NUMA locality, cgroup limits, kernel reserves và loại allocation ảnh hưởng khả năng cấp phát.
- MemAvailable là số liệu toàn host; một container có thể chạm giới hạn cgroup dù host còn nhiều.

### 5.4. Ví dụ output free

~~~text
               total        used        free      shared  buff/cache   available
Mem:            16Gi        5.0Gi       1.0Gi       0.5Gi       10Gi        10Gi
Swap:            4Gi        0.0Ki       4.0Gi
~~~

Đây là số liệu minh họa, không phải kết quả đo trên một máy cụ thể.

Cách đọc:

- MemFree khoảng 1 GiB, nhưng không có nghĩa chỉ còn 1 GiB RAM để ứng dụng dùng.
- buff/cache khoảng 10 GiB, một phần có thể được thu hồi.
- available khoảng 10 GiB cho biết kernel ước tính còn nhiều RAM có thể cấp.
- Swap chưa được dùng trong ví dụ; điều này không tự chứng minh hệ thống chưa từng có memory pressure.

Cột used của free được công cụ tổng hợp theo định nghĩa của phiên bản procps; không nên đồng nhất nó với MemAvailable. Cột available là ước lượng riêng lấy từ thông tin kernel. Khi điều tra, ưu tiên đọc available cùng các trường /proc/meminfo thay vì dựa vào một con số used đơn lẻ.

### 5.5. Xem /proc/meminfo

~~~sh
cat /proc/meminfo
~~~

Các trường thường đáng chú ý:

~~~text
MemTotal
MemFree
MemAvailable
Buffers
Cached
SwapCached
Active
Inactive
Dirty
Writeback
AnonPages
Mapped
Shmem
Slab
SReclaimable
SUnreclaim
SwapTotal
SwapFree
~~~

Ý nghĩa khái quát:

- AnonPages: trang anonymous được ánh xạ vào user space.
- Mapped: trang file-backed được ánh xạ.
- Active/Inactive: nhóm trang theo trạng thái hoạt động trong cơ chế quản lý/reclaim của kernel.
- Dirty/Writeback: trang cần hoặc đang được ghi xuống backing storage.
- Slab: bộ nhớ kernel cho cấu trúc dữ liệu; gồm phần có thể và không thể thu hồi.
- SwapCached: trang đang có bản sao liên quan trong swap cache.

Các trường thay đổi theo phiên bản kernel. Đọc tài liệu kernel tương ứng nếu cần diễn giải chính xác từng trường.

## 6. Swap và page fault

### 6.1. Swap là gì?

Swap là vùng lưu trữ mà kernel có thể dùng để giữ một số trang anonymous đã bị đẩy khỏi RAM khi cần giải phóng bộ nhớ. Trên Linux, swap có thể là partition hoặc file swap.

Swap giúp hệ thống xử lý áp lực bộ nhớ vượt quá RAM vật lý sẵn có, nhưng truy cập storage thường chậm hơn RAM rất nhiều. Nếu hệ thống liên tục swap-in và swap-out, ứng dụng có thể chậm rõ rệt.

Không phải mọi trang file-backed đều cần ghi vào swap: trang file sạch có thể được đọc lại từ file gốc khi cần. Trang anonymous không có file backing tương ứng có thể cần swap để giữ nội dung.

### 6.2. Swap used không tự động là sự cố

Một máy có thể có một số trang ít được dùng đã được chuyển ra swap trong quá khứ, trong khi hiện tại vẫn còn MemAvailable và không có swap activity đáng kể. Vì vậy, chỉ nhìn Swap used không đủ kết luận máy đang thrashing.

Cần xem hoạt động theo thời gian như swap-in/swap-out, page fault, độ trễ và mức sử dụng RAM.

### 6.3. Minor và major page fault

Khi tiến trình truy cập một trang chưa có mapping resident phù hợp, CPU tạo page fault để kernel xử lý. Page fault không nhất thiết là lỗi chương trình.

- **Minor fault:** kernel xử lý mà không cần đọc dữ liệu từ storage, ví dụ hoàn tất mapping, copy-on-write hoặc cấp trang zero-filled.
- **Major fault:** cần I/O để đưa nội dung trang từ storage hoặc swap vào RAM.

Một số lượng minor fault lớn có thể bình thường khi ứng dụng khởi động hoặc cấp phát bộ nhớ. Major fault cũng không luôn là lỗi, nhưng nhiều major fault trên đường xử lý nóng có thể làm tăng latency.

### 6.4. Copy-on-write

Sau fork trên Linux, parent và child có thể ban đầu cùng tham chiếu các trang vật lý với cơ chế copy-on-write. Khi một tiến trình ghi vào trang được chia sẻ theo COW, kernel tạo bản sao riêng theo nhu cầu.

Điều này giải thích vì sao:

- VIRT của hai tiến trình có thể lớn.
- RSS của mỗi tiến trình có thể tính các trang theo cách khiến tổng bị đếm trùng.
- PSS có thể phản ánh chia sẻ hợp lý hơn.
- Sau khi ghi nhiều trang, lượng anonymous resident thực tế có thể tăng.

## 7. Memory pressure và thu hồi bộ nhớ

### 7.1. Kernel thu hồi trang như thế nào?

Khi ứng dụng cần thêm trang vật lý, kernel có thể:

- Dùng trang free.
- Thu hồi clean file-backed pages vì có thể đọc lại từ file.
- Ghi dirty pages xuống backing storage rồi thu hồi khi phù hợp.
- Thu hồi một số slab cache có thể reclaim.
- Swap một số anonymous pages nếu chính sách và điều kiện cho phép.

Quá trình reclaim có chi phí CPU và I/O. Nếu workload liên tục cần những trang vừa bị thu hồi, hệ thống có thể phải đọc lại chúng, gây churn.

### 7.2. Memory pressure

Memory pressure xuất hiện khi nhu cầu bộ nhớ cạnh tranh với khả năng cung cấp RAM và reclaim. Dấu hiệu có thể gồm:

- MemAvailable giảm thấp trong thời gian kéo dài.
- Swap-in/swap-out tăng liên tục.
- Major page fault tăng trên ứng dụng quan trọng.
- Thời gian reclaim/writeback tăng.
- Latency ứng dụng tăng hoặc throughput giảm.
- Kernel ghi nhận OOM kill hoặc cgroup memory events.

Không nên dựa vào một ngưỡng MemFree cố định cho mọi máy. Một máy database có cache lớn có thể hoạt động tốt với MemFree thấp; một máy khác có MemAvailable thấp và swap churn có thể đang gặp vấn đề nghiêm trọng.

### 7.3. OOM killer

Khi kernel không thể đáp ứng nhu cầu bộ nhớ sau các nỗ lực reclaim và các điều kiện liên quan, hệ thống có thể kích hoạt Out-Of-Memory (OOM) handling. Linux có thể chọn một tiến trình để kết thúc nhằm giải phóng bộ nhớ.

Trong container/cgroup, cgroup có thể đạt memory.max và kích hoạt OOM trong phạm vi cgroup dù host vẫn còn RAM. Do đó cần phân biệt host OOM với cgroup OOM.

### 7.4. Cache pressure và writeback

Nếu workload ghi nhiều dữ liệu, Dirty và Writeback có thể tăng. Kernel phải đẩy dữ liệu xuống storage. Nếu thiết bị ghi chậm hơn tốc độ tạo dirty pages, ứng dụng có thể bị throttle hoặc chờ writeback.

Trong trường hợp này, tăng RAM không phải lúc nào cũng giải quyết được nguyên nhân gốc; cần xem tốc độ ghi, latency storage, filesystem và cách ứng dụng batch dữ liệu.

## 8. Quan sát bộ nhớ của một tiến trình trên Linux

### 8.1. ps và top

~~~sh
ps -eo pid,comm,vsz,rss,%mem --sort=-rss | head
~~~

- VSZ: virtual memory size, thường hiển thị KiB.
- RSS: resident set size, thường hiển thị KiB.
- %MEM: tỷ lệ RSS theo tổng RAM mà công cụ dùng làm mẫu số.

Đây là cách tìm nhanh tiến trình có RSS lớn. Nhưng RSS có thể tính shared pages cho nhiều tiến trình, nên không phải phép đo bộ nhớ độc quyền.

Với top, có thể bật các cột VIRT, RES, SHR và xem từng tiến trình. RES gần với RSS; SHR là ước lượng phần shared theo cách top báo cáo, không phải phép tính PSS chuẩn xác cho mọi trường hợp.

### 8.2. /proc/PID/status

~~~sh
cat /proc/1234/status
~~~

Thay 1234 bằng PID thực tế. Các trường đáng chú ý:

~~~text
VmPeak
VmSize
VmHWM
VmRSS
RssAnon
RssFile
RssShmem
VmData
VmStk
VmExe
VmLib
VmSwap
~~~

- VmSize: kích thước address space theo cách kernel báo cáo.
- VmRSS: RSS hiện tại.
- VmHWM: high-water mark của RSS.
- VmPeak: high-water mark của VmSize.
- VmSwap: phần swap được tính cho tiến trình.
- RssAnon/RssFile/RssShmem: thành phần RSS theo loại trang.

Đơn vị thường được hiển thị là kB theo quy ước của procfs. Các giá trị tổng hợp như VmRSS có thể không chính xác tuyệt đối do cách kernel tối ưu việc cập nhật.

### 8.3. /proc/PID/smaps_rollup

~~~sh
cat /proc/1234/smaps_rollup
~~~

smaps_rollup tổng hợp thông tin từ các mapping của tiến trình. Có thể thấy các trường như:

- Rss.
- Pss.
- Pss_Anon, Pss_File, Pss_Shmem trên kernel hỗ trợ.
- Shared_Clean, Shared_Dirty.
- Private_Clean, Private_Dirty.
- Anonymous.
- Swap và SwapPss trên kernel hỗ trợ.

smaps_rollup thường phù hợp hơn status khi cần ước lượng PSS và phân tích trang chia sẻ. Việc đọc smaps có chi phí hơn các trường tổng hợp nhẹ; không nên poll quá dày trên hàng nghìn tiến trình trong hệ thống bận.

### 8.4. /proc/PID/maps

~~~sh
cat /proc/1234/maps
~~~

maps liệt kê các vùng địa chỉ ảo, quyền truy cập và backing file nếu có. Nó giúp xác định tiến trình đang map:

- Executable.
- Shared libraries.
- Heap.
- Stack.
- File mapping.
- Anonymous mapping.

maps mô tả mapping, không phải toàn bộ nội dung trang đang resident. Để xem RSS/PSS của từng mapping, dùng smaps hoặc tổng hợp smaps_rollup.

## 9. Quan sát bộ nhớ toàn hệ thống

### 9.1. free -h

~~~sh
free -h
~~~

Đây là công cụ nhanh để xem total, used, free, shared, buff/cache, available và swap. Khi đánh giá RAM còn có thể cấp, tập trung vào available thay vì chỉ free.

### 9.2. vmstat

~~~sh
vmstat 1
~~~

vmstat hiển thị số liệu theo chu kỳ, giúp xem xu hướng:

- free: lượng RAM free.
- buff/cache: tùy phiên bản/cách hiển thị, các vùng buffer/cache.
- si/so: hoạt động swap-in/swap-out.
- bi/bo: block input/output.
- r: số tiến trình runnable.
- b: số tiến trình blocked.
- wa: thời gian CPU chờ I/O trong cách tính của công cụ.

Dòng đầu tiên của vmstat thường là trung bình kể từ lúc boot trên một số nền tảng; các dòng tiếp theo mới phản ánh khoảng lấy mẫu. Cần đọc man page của phiên bản đang dùng để hiểu đơn vị và cách tính.

### 9.3. sar và pidstat

Nếu sysstat được cài:

~~~sh
sar -r 1
pidstat -r -p 1234 1
~~~

sar giúp theo dõi memory toàn hệ thống theo thời gian. pidstat có thể hiển thị hoạt động bộ nhớ của tiến trình theo chu kỳ. Các công cụ này hữu ích để xác định memory tăng dần, đột biến hay chỉ cao trong một thời điểm.

### 9.4. OOM logs

Trên Linux dùng systemd, có thể xem log kernel:

~~~sh
journalctl -k
dmesg -T
~~~

Tìm thông báo liên quan OOM killer, memory cgroup, allocation failure hoặc reclaim. Quyền truy cập và cách lưu log phụ thuộc cấu hình hệ thống.

## 10. Bộ nhớ trong container và cgroup

### 10.1. Host còn RAM không có nghĩa container còn quota

Container Linux thường dựa trên cgroup để giới hạn và kế toán tài nguyên. Một container có thể bị giới hạn memory.max ở mức 2 GiB dù host có 64 GiB RAM.

Nếu cgroup đã dùng gần 2 GiB, tiến trình trong container có thể bị reclaim hoặc OOM trong cgroup. Lúc này MemAvailable trên host vẫn có thể cao.

### 10.2. Cgroup v2

Trên hệ thống dùng cgroup v2, các file phổ biến:

~~~sh
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

- memory.current: lượng memory hiện được tính cho cgroup.
- memory.max: giới hạn cứng; giá trị max có thể biểu thị không đặt giới hạn.
- memory.high: ngưỡng gây reclaim/throttle mạnh hơn theo chính sách cgroup.
- memory.stat: phân rã theo các loại memory như anon, file, kernel và các thành phần khác tùy kernel.
- memory.events: bộ đếm sự kiện như high, max, oom và oom_kill tùy phiên bản.

Đường dẫn thực tế của cgroup tiến trình có thể nằm sâu hơn dưới /sys/fs/cgroup; cần xác định cgroup của PID qua /proc/PID/cgroup thay vì giả định mọi container dùng root cgroup.

### 10.3. Cgroup memory không đồng nhất RSS

memory.current có thể tính nhiều loại bộ nhớ thuộc cgroup, bao gồm anonymous memory và file cache được tính cho cgroup, cùng một số thành phần kernel theo phiên bản. Vì vậy, memory.current không phải chỉ số RSS của một tiến trình.

Trong memory.stat, trường anon và file giúp hiểu phần nào đang chiếm quota. File cache có thể thu hồi theo điều kiện nhưng vẫn có thể được tính vào cgroup memory usage. Một cgroup có thể bị giới hạn dù một phần usage là cache có khả năng reclaim.

### 10.4. Container và OOM

Khi cgroup chạm memory.max, kernel có thể thử reclaim trong cgroup rồi kích hoạt cgroup OOM nếu không thể đáp ứng. memory.events và log kernel giúp xác định sự kiện này.

Không nên kết luận host hết RAM chỉ vì một container báo OOMKilled. Cũng không nên kết luận container an toàn chỉ vì host MemAvailable còn cao.

## 11. Ví dụ chẩn đoán thực tế

### 11.1. Tình huống A: MemFree thấp nhưng MemAvailable cao

Giả sử:

~~~text
MemTotal:       16 GiB
MemFree:         0.8 GiB
Cached:          7.0 GiB
SReclaimable:    1.2 GiB
MemAvailable:    8.5 GiB
SwapFree:        4.0 GiB
~~~

Các số liệu minh họa. MemFree thấp nhưng MemAvailable còn 8.5 GiB. Kernel đang dùng RAM làm cache và có thể thu hồi một phần. Nếu swap activity thấp, latency bình thường và không có OOM events, đây thường không phải dấu hiệu thiếu RAM nghiêm trọng.

### 11.2. Tình huống B: VIRT lớn nhưng RSS nhỏ

Một tiến trình hiển thị:

~~~text
VSZ:  20 GiB
RSS:  300 MiB
PSS:  220 MiB
~~~

Tiến trình có address space lớn nhưng chỉ một phần nhỏ đang resident. Có thể nó reserve vùng địa chỉ, mmap file lớn nhưng chỉ chạm một phần, hoặc có shared mappings. Không nên kết luận tiến trình đang chiếm 20 GiB RAM.

### 11.3. Tình huống C: Tổng RSS lớn hơn RAM

Giả sử mười tiến trình cùng dùng chung một thư viện có 100 MiB trang resident. Mỗi tiến trình RSS có thể tính phần trang đó vào RSS của mình. Khi cộng RSS, 100 MiB này có thể xuất hiện nhiều lần.

Dùng PSS hoặc công cụ phân tích mapping để ước lượng phần chia sẻ; xem MemAvailable và /proc/meminfo để hiểu tình trạng toàn hệ thống.

### 11.4. Tình huống D: Host khỏe nhưng container OOM

Host có 20 GiB MemAvailable, nhưng container có memory.max 1 GiB và memory.current gần 1 GiB. Container vẫn có thể bị OOM vì quota riêng đã hết. Kiểm tra memory.stat, memory.events và giới hạn của cgroup để tìm nguồn tiêu thụ.

## 12. Quy trình điều tra khi thấy “RAM gần đầy”

Một quy trình thực tế:

1. **Xác định phạm vi:** host, container, VM hay một tiến trình cụ thể.
2. **Xem toàn hệ thống:** free -h và /proc/meminfo; tập trung MemAvailable, SwapFree, Dirty, Writeback và cache.
3. **Xem xu hướng:** vmstat 1 hoặc sar -r; tìm swap-in/out, free giảm liên tục và I/O tăng.
4. **Tìm tiến trình lớn:** ps sort theo RSS; không cộng RSS để tính RAM duy nhất.
5. **Phân tích tiến trình:** đọc /proc/PID/status và smaps_rollup; so RSS/PSS, anonymous/file-backed và swap.
6. **Kiểm tra mapping:** dùng /proc/PID/maps hoặc smaps để tìm file mapping, heap, shared libraries và vùng bất thường.
7. **Nếu chạy container:** xác định cgroup qua /proc/PID/cgroup; xem memory.current, memory.max, memory.stat và memory.events.
8. **Kiểm tra kernel log:** tìm OOM kill, allocation failure hoặc cảnh báo reclaim.
9. **Đối chiếu ứng dụng:** kiểm tra leak, cache không giới hạn, queue tăng, buffer tích lũy và workload thay đổi.
10. **Thay đổi có đo lường:** điều chỉnh cache limit, concurrency hoặc memory limit rồi theo dõi trước/sau.

### 12.1. Chọn chỉ số theo câu hỏi

| Câu hỏi | Chỉ số nên xem trước |
| --- | --- |
| Tiến trình có vùng địa chỉ lớn không? | VIRT/VSZ, VmSize, maps |
| Tiến trình có bao nhiêu trang đang resident? | RSS, VmRSS, smaps_rollup |
| Bộ nhớ chia sẻ giữa tiến trình ra sao? | PSS, Shared/Private fields |
| Host còn bao nhiêu RAM có thể cấp? | MemAvailable |
| RAM đang được dùng làm file cache bao nhiêu? | Cached, Buffers, SReclaimable và các trường liên quan |
| Hệ thống có swap churn không? | vmstat si/so, sar, swap counters |
| Container gần giới hạn chưa? | memory.current, memory.max, memory.events |
| Có OOM kill không? | journalctl -k, dmesg, cgroup memory.events |

## 13. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| VIRT 10 GiB nghĩa là tiến trình dùng 10 GiB RAM | VIRT mô tả address space, không phải RAM resident |
| RSS là lượng RAM độc quyền của tiến trình | RSS có thể tính các trang shared cho nhiều tiến trình |
| Cộng RSS tất cả tiến trình ra RAM toàn máy | Shared pages có thể bị đếm nhiều lần; còn kernel memory và page cache cần xét riêng |
| Page cache là RAM bị lãng phí | Cache tăng tốc I/O và một phần có thể thu hồi |
| MemFree thấp nghĩa máy sắp hết RAM | Xem MemAvailable và dấu hiệu memory pressure |
| Swap used > 0 nghĩa hệ thống đang gặp sự cố | Cần xem swap-in/out hiện tại, latency và memory pressure |
| Mọi page fault đều là lỗi | Minor/major page fault là cơ chế quản lý trang; cần xem loại và tác động |
| Page cache và CPU cache là một | Page cache do kernel quản lý trong RAM; CPU cache nằm trong/gần CPU |
| Container thấy host còn RAM nên không thể OOM | Cgroup có memory limit riêng |
| notify/available memory là bảo đảm allocation thành công | MemAvailable chỉ là ước lượng; allocation còn phụ thuộc loại và điều kiện cấp phát |

## 14. Bài tập tự kiểm tra

### Bài 1: VIRT và RSS

Một tiến trình có VSZ 12 GiB nhưng RSS 400 MiB. Có thể kết luận tiến trình đã chiếm 12 GiB RAM không?

**Gợi ý:** Không. VSZ là kích thước không gian địa chỉ ảo; chỉ một phần mapping có thể resident trong RAM.

### Bài 2: RSS và shared library

Hai tiến trình cùng map một thư viện 80 MiB. Vì sao tổng RSS của chúng có thể tính khoảng 160 MiB cho phần thư viện đó?

**Gợi ý:** RSS của từng tiến trình có thể tính toàn bộ trang resident được map, kể cả trang dùng chung. PSS chia tỷ lệ phần shared.

### Bài 3: MemFree và MemAvailable

Máy có MemFree 500 MiB, MemAvailable 6 GiB. Có nên kết luận chỉ còn 500 MiB RAM có thể dùng?

**Gợi ý:** Không. MemAvailable đã ước lượng thêm phần cache/slab có thể thu hồi và các bảo lưu của kernel.

### Bài 4: Page cache

Ứng dụng đọc file 3 GiB nhưng RSS của nó chỉ tăng nhẹ. Vì sao page cache vẫn có thể tăng đáng kể?

**Gợi ý:** read() có thể đưa dữ liệu file vào page cache mà không map toàn bộ trang vào address space của tiến trình. Page cache là số liệu kernel ở phạm vi hệ thống.

### Bài 5: Trang dirty

Vì sao kernel không thể luôn loại bỏ ngay một dirty page như clean page?

**Gợi ý:** Dirty page chứa thay đổi chưa được ghi lại xuống backing storage. Kernel cần writeback hoặc cơ chế bảo toàn dữ liệu trước khi thu hồi.

### Bài 6: Swap used

Máy có 1 GiB swap used nhưng vmstat cho thấy si/so gần bằng 0 trong thời gian quan sát. Có chắc máy đang thrashing không?

**Gợi ý:** Không. Một số trang ít dùng có thể đã nằm trong swap từ trước. Cần xem hoạt động swap theo thời gian và latency.

### Bài 7: Minor và major fault

Một tiến trình vừa khởi động có nhiều minor page fault. Điều đó có nhất thiết nghĩa là nó đang đọc đĩa liên tục không?

**Gợi ý:** Không. Minor fault có thể được xử lý không cần I/O storage, ví dụ cấp trang zero-filled hoặc hoàn tất copy-on-write.

### Bài 8: PSS

Một vùng shared gồm ba trang, tổng 12 KiB, được ba tiến trình cùng chia sẻ. PSS phân bổ bao nhiêu cho mỗi tiến trình theo ví dụ lý tưởng?

**Gợi ý:** Khoảng 4 KiB cho mỗi tiến trình.

### Bài 9: Container OOM

Host có 10 GiB MemAvailable nhưng container bị OOMKilled khi memory.current chạm memory.max 1 GiB. Hai kết quả này có mâu thuẫn không?

**Gợi ý:** Không. MemAvailable là số liệu toàn host; memory.max là giới hạn cgroup riêng.

### Bài 10: Chọn công cụ

Bạn cần biết tiến trình dùng nhiều RAM riêng hay chủ yếu là shared library. Nên xem RSS hay PSS?

**Gợi ý:** PSS cùng các trường Shared/Private trong smaps_rollup phù hợp hơn để đánh giá phần bộ nhớ chia sẻ và phần phân bổ.

## 15. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Virtual memory** | Cơ chế quản lý địa chỉ ảo, ánh xạ và bảo vệ trang |
| **Address space** | Tập vùng địa chỉ mà tiến trình có thể tham chiếu |
| **MMU** | Phần cứng dịch địa chỉ ảo và áp dụng quyền truy cập |
| **Page table** | Cấu trúc ánh xạ trang ảo sang trang vật lý hoặc trạng thái trang |
| **VIRT / VSZ** | Kích thước bộ nhớ ảo được công cụ báo cho tiến trình |
| **RSS** | Kích thước trang resident được tính cho tiến trình |
| **PSS** | RSS có chia tỷ lệ phần trang dùng chung |
| **USS** | Phần resident riêng của tiến trình theo cách công cụ tính |
| **Anonymous page** | Trang không có backing file trực tiếp như heap/stack |
| **File-backed page** | Trang ánh xạ từ file hoặc backing object |
| **Page cache** | Cache trang dữ liệu file do kernel quản lý |
| **Clean page** | Trang có nội dung khớp backing storage và thường có thể thu hồi |
| **Dirty page** | Trang đã thay đổi và cần writeback để bảo toàn nội dung |
| **MemFree** | Lượng RAM hiện không được dùng |
| **MemAvailable** | Ước lượng RAM có thể cấp thêm mà không cần swap đáng kể |
| **Swap** | Storage dùng để giữ một số trang không resident trong RAM |
| **Page fault** | Sự kiện CPU/kernel xử lý khi truy cập trang chưa có mapping resident phù hợp |
| **Minor fault** | Page fault xử lý không cần đọc dữ liệu từ storage |
| **Major fault** | Page fault cần I/O để đưa trang vào RAM |
| **Memory pressure** | Tình trạng nhu cầu bộ nhớ gây reclaim, swap hoặc ảnh hưởng hiệu năng |
| **OOM killer** | Cơ chế kết thúc tiến trình khi hệ thống/cgroup không thể đáp ứng bộ nhớ |
| **Cgroup memory** | Kế toán và giới hạn bộ nhớ cho một nhóm tiến trình |

Khi đọc bộ nhớ hệ thống, hãy bắt đầu từ câu hỏi cần trả lời. VIRT/VSZ cho biết phạm vi địa chỉ ảo; RSS cho biết trang của tiến trình đang nằm trong RAM; PSS giúp phân bổ trang dùng chung; page cache cho biết kernel đang tận dụng RAM để tăng tốc I/O; MemAvailable ước lượng khả năng cấp phát thêm trên host. **RAM free thấp có thể là bình thường nếu cache có thể thu hồi và MemAvailable còn đủ; memory pressure chỉ được xác nhận khi nhìn thêm reclaim, swap activity, page fault, latency và giới hạn tài nguyên.** Với container, luôn kiểm tra cả số liệu cgroup vì giới hạn riêng có thể gây OOM dù host vẫn còn nhiều RAM.
