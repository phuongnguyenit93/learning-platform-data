# Phân biệt RAM dùng bởi ứng dụng, cache, buffer và bộ nhớ khả dụng

## 1. Mục tiêu và cách thực hành

Trên Linux, RAM không chỉ dùng cho heap của ứng dụng. Kernel còn dùng RAM để lưu cache tệp, cấu trúc quản lý filesystem, bộ đệm và nhiều dữ liệu phục vụ hệ thống. RAM được dùng cho các mục đích đó có thể đem lại hiệu năng tốt hơn việc để trống.

Vì vậy, nhìn thấy cột free thấp chưa đủ kết luận máy thiếu RAM. Cũng không được kết luận mọi cache đều có thể thu hồi ngay hoặc máy luôn an toàn chỉ vì available còn một con số lớn.

Sau bài này, bạn có thể:

- Phân biệt MemFree và MemAvailable.
- Đọc các cột của free theo đúng phiên bản.
- Phân biệt bộ nhớ ứng dụng, page cache, buffer, slab và shared memory.
- Giải thích vì sao tổng RSS của các tiến trình không phải toàn bộ RAM duy nhất đang dùng.
- Kết hợp số liệu dung lượng với hoạt động swap, memory pressure và triệu chứng ứng dụng.
- Thu một báo cáo quan sát có đơn vị, thời điểm và phạm vi rõ.

Môi trường tham chiếu là Ubuntu 24.04 LTS. Các lệnh thực hành chủ yếu chỉ đọc thông tin; không tạo stress, không làm đầy RAM, không thay swap hoặc tham số kernel.

Bài không yêu cầu xóa cache, kill tiến trình, restart dịch vụ hoặc reboot để làm số liệu “đẹp”. Mục tiêu là giải thích trạng thái đang có, không thay đổi trạng thái trước khi hiểu nó.

## 2. RAM vật lý, địa chỉ ảo và swap là ba khái niệm khác nhau

### 2.1. RAM dùng được không nhất thiết bằng dung lượng ngoài nhãn

MemTotal là RAM mà kernel báo có thể sử dụng theo phạm vi hệ thống. Nó có thể thấp hơn dung lượng lắp đặt hoặc RAM cấu hình cho VM do phần dành riêng, cấu trúc hệ thống và cách môi trường cung cấp tài nguyên.

Nếu VM được cấu hình 8 GiB, không yêu cầu free phải báo đúng 8.589.934.592 byte. Ghi thông tin nền tảng và giá trị thực, không tăng/giảm cấu hình chỉ để khớp nhãn.

Ở trong container, giá trị nhìn thấy còn phụ thuộc cách /proc được cung cấp; nó không tự là giới hạn bộ nhớ của container.

### 2.2. Không gian địa chỉ ảo không phải toàn RAM cư trú

Một tiến trình có các mapping cho code, thư viện, heap, stack, tệp được mmap và vùng địa chỉ được dự trữ. Kích thước địa chỉ ảo có thể lớn hơn nhiều phần thật đang cư trú trong RAM.

Do đó VSZ/VIRT lớn không tự có nghĩa tiến trình đã chiếm cùng lượng RAM vật lý. Một vùng đã reserve nhưng chưa chạm, một mapping file hoặc cơ chế runtime có thể góp vào không gian địa chỉ mà không tương ứng một lượng RAM riêng cùng cỡ.

Ngược lại, tổng một cột RSS nhỏ chưa chứng minh máy không chịu memory pressure; còn kernel, file cache, shared memory, giới hạn cgroup và các nguồn khác.

### 2.3. Swap không phải phần RAM dự phòng có cùng tính chất

Swap giữ một số trang bộ nhớ được đưa ra khỏi RAM theo cơ chế hệ thống. Thiết bị nền có thể là ổ, tệp hoặc dạng nén như zram; cách triển khai ảnh hưởng chi phí và phạm vi sử dụng.

Đọc SwapUsed khác với đo tốc độ đang swap. Có swap đang dùng từ trước không chứng minh máy đang liên tục tráo trang và chậm ngay lúc quan sát.

Tổng RAM cộng tổng swap cũng không là lượng RAM vật lý mà ứng dụng được dùng với độ trễ như nhau. Bài chỉ quan sát swap để bổ sung bối cảnh, không cấu hình nó.

## 3. Các nhóm bộ nhớ quan trọng

Sơ đồ dưới là bản đồ ý nghĩa, không phải các ô độc lập có thể cộng mọi số thành MemTotal:

```text
RAM đang được kernel quản lý
    |
    +-- Trang cư trú gắn với tiến trình
    |      +-- Anonymous: heap, stack và các vùng liên quan
    |      +-- File-backed: code, thư viện, mmap tệp...
    |      +-- Shared mappings
    |
    +-- Page cache / dữ liệu filesystem trong bộ nhớ
    +-- Buffer cho hoạt động khối theo cơ chế kernel
    +-- Cấu trúc kernel: slab, page tables, stack, socket...
    +-- Trang thật sự chưa dùng
```

Một trang file-backed được ánh xạ vào tiến trình có thể đồng thời xuất hiện trong cách nhìn RSS và page cache. Shared memory cũng có nhiều cách phân loại. Vì thế đây là các góc nhìn, không phải một bài toán cộng mọi nhãn.

### 3.1. Anonymous memory của ứng dụng

Heap, stack và nhiều vùng riêng của tiến trình thường dùng anonymous memory. Chúng không có một tệp gốc trên đĩa để kernel chỉ cần bỏ trang rồi đọc lại giống clean page cache.

Nếu cần thu hồi, hệ thống có thể cần swap, hành vi giải phóng của ứng dụng hoặc cơ chế khác phù hợp. Không phải mọi trang đều được swap: còn phụ thuộc loại mapping, lock, cấu hình và giới hạn.

Một ứng dụng có thể giữ vùng nhớ đã cấp để tái sử dụng thay vì trả ngay cho hệ điều hành. Đóng một cửa sổ hoặc xóa một đối tượng trong chương trình chưa bắt buộc RSS lập tức về baseline.

Không chẩn đoán memory leak từ một ảnh chụp duy nhất. Cần xu hướng dưới workload có thể so sánh và hiểu cơ chế runtime.

### 3.2. File-backed memory và page cache

Kernel dùng page cache để giữ dữ liệu tệp đã đọc hoặc chuẩn bị ghi, giúp tránh I/O lặp lại. Code và thư viện được ánh xạ từ tệp cũng liên quan đến các trang có backing file.

Với trang sạch còn có nguồn đọc lại, kernel có thể thu hồi RAM bằng cách bỏ trang cache phù hợp. Việc đó vẫn có chi phí: lần dùng sau có thể phải đọc lại storage.

Vì thế cache lớn có thể là hệ thống đang tận dụng RAM hiệu quả. Câu hỏi cần hỏi là phần nào có thể thu hồi với chi phí nào và workload có bị chờ vì reclaim không.

### 3.3. Dirty và writeback là trạng thái cần chú ý

Trang dirty chứa thay đổi chưa được ghi hoàn tất về nơi lưu trữ tương ứng. Trang đó không thể được đối xử như một bản cache sạch có thể bỏ tùy ý mà vẫn giữ dữ liệu.

Writeback cho biết dữ liệu đang được ghi theo cơ chế liên quan. Dirty/writeback tăng cùng độ trễ có thể dẫn tới câu hỏi về tốc độ ghi, flush và storage, không chỉ dung lượng RAM.

Các số này là trạng thái/góc nhìn của các trang đã được tính trong nhóm khác; không cộng thêm chúng vào Cached như phần RAM mới độc lập.

### 3.4. Buffers không phải mọi “bộ đệm” của chương trình

Trường Buffers của /proc/meminfo là số liệu kernel gắn với bộ đệm cho raw block theo cách định nghĩa đó. Nó không phải tổng network buffer, buffer database, buffer ngôn ngữ hay mọi vùng có tên buffer trong ứng dụng.

Một database gọi vùng RAM của nó là buffer pool; vùng đó vẫn cần được phân tích theo mapping/RSS/cgroup của tiến trình. Không chuyển thẳng nó sang cột buffers của free.

Trong nhiều workload, Buffers nhỏ hơn page cache đáng kể. Nó không bắt buộc phải bằng một tỷ lệ cố định hoặc bằng 0 khi hệ thống không đọc ổ.

### 3.5. Slab và bộ nhớ kernel

Kernel cần cấu trúc quản lý tệp, thư mục, network, process và nhiều đối tượng khác. Slab là một cơ chế cấp phát cho các đối tượng kernel.

SReclaimable mô tả phần slab có thể thu hồi theo điều kiện; SUnreclaim là phần không thuộc nhóm có thể thu hồi đó. “Reclaimable” không đồng nghĩa toàn bộ số byte có thể lấy ngay mà không ảnh hưởng hoặc không có đối tượng đang dùng.

Ngoài slab còn có page tables, kernel stack và các phần khác. Vì vậy used không thể được giải thích chỉ bằng tổng heap của ứng dụng.

## 4. MemFree và MemAvailable trả lời hai câu hỏi khác nhau

### 4.1. MemFree: hiện có bao nhiêu trang chưa dùng?

MemFree là RAM hiện chưa được sử dụng theo số liệu kernel. Con số này có thể thấp khi Linux dùng RAM cho cache.

Máy không cần giữ phần lớn RAM ở trạng thái trống để ứng dụng vẫn có thể chạy tốt. Khi có nhu cầu, kernel có thể thu hồi một phần các trang phù hợp theo cơ chế của nó.

MemFree thấp là một quan sát, chưa là chẩn đoán.

### 4.2. MemAvailable: ước tính khả năng cấp thêm mà không cần swap

MemAvailable là ước tính lượng bộ nhớ có thể dùng cho ứng dụng mới mà không cần swap, có xét phần cache/slab có thể thu hồi và phần hệ thống cần giữ lại.

Nó không đơn giản là MemFree cộng toàn bộ Cached, Buffers và SReclaimable. Ước tính còn phải tính đến watermark và việc một số đối tượng đang được sử dụng. Xem [MemAvailable trong tài liệu kernel](https://docs.kernel.org/filesystems/proc.html).

Available hữu ích hơn free khi hỏi “máy còn dư địa RAM tổng thể bao nhiêu?”, nhưng vẫn phải đọc theo phạm vi.

### 4.3. Available không phải cam kết cấp phát

Một yêu cầu bộ nhớ cụ thể có thể bị chặn dù host còn available:

- Tiến trình/service chịu giới hạn cgroup thấp hơn host.
- Cần loại trang hoặc vùng phù hợp mà không có sẵn theo điều kiện cấp phát.
- Huge page/NUMA/lock hoặc cơ chế kernel có ràng buộc riêng.
- Giới hạn không gian địa chỉ, commit hoặc ứng dụng ngăn cấp phát.
- Trạng thái đã đổi giữa lúc đo và lúc yêu cầu.

Vì vậy “available 3 GiB” không có nghĩa cứ cấp thêm đúng 3 GiB cho mọi workload là an toàn. Cần xét peak đồng thời, chi phí reclaim và mục tiêu độ trễ.

### 4.4. Giữ rõ đơn vị

/proc/meminfo thường gắn nhãn kB nhưng các giá trị bộ nhớ kiểu này dùng đơn vị 1.024 byte. Free -m hiển thị MiB; free -b hiển thị byte; -h tự co đơn vị và làm tròn.

Khi so số hoặc tính phần trăm, dùng cùng đơn vị và ghi cách lấy. Một số chênh nhỏ có thể do làm tròn hoặc lấy mẫu khác thời điểm, chưa chứng minh công cụ sai.

Không dùng GB/GiB thay nhau trong báo cáo dung lượng chính xác. Với xu hướng, chọn một đơn vị nhất quán cho toàn bộ mẫu.

## 5. Đọc free đúng phiên bản

### 5.1. Ghi bản công cụ trước

```bash
cat /etc/os-release
uname -r
free --version
free --help
```

Bài tham chiếu cách định nghĩa trong procps-ng 4.0.4, phù hợp để đối chiếu nền Ubuntu 24.04. Hãy đọc man free trên máy thật khi công thức/nhãn khác.

Không đem một hướng dẫn dựa trên dòng “-/+ buffers/cache” của bản cũ áp nguyên cho đầu ra hiện tại.

### 5.2. Các cột chính

```bash
free -h
free -m
free -w -m
```

Trong định nghĩa của procps-ng 4.0.4:

| Cột | Cách đọc |
|---|---|
| total | RAM dùng được theo MemTotal, tách khỏi dòng tổng swap. |
| used | Bộ nhớ dùng/không khả dụng theo công thức total - available của bản này. |
| free | MemFree, chưa dùng ở thời điểm quan sát. |
| shared | Chủ yếu từ Shmem; không phải tổng mọi trang dùng chung của mọi tiến trình. |
| buffers | Buffers nếu chế độ wide tách riêng. |
| cache | Cached + SReclaimable theo công cụ. |
| buff/cache | Tổng buffers và cache được trình bày. |
| available | Ước tính MemAvailable trong điều kiện kernel hỗ trợ. |

Công thức và cách tổng hợp cột được mô tả trong [free của procps-ng 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/free.1).

### 5.3. Used không phải “RAM riêng của ứng dụng”

Used ở đây dựa trên available, không phải phép cộng RSS các process. Nó có thể phản ánh các phần không được ước tính là khả dụng, gồm các nguồn ngoài private application memory.

Không gắn nhãn biểu đồ “Application RAM” cho cột used của free mà không giải thích. Nếu cần quy trách nhiệm theo process/service, phải dùng số liệu ở cấp đó.

Cũng không lấy total - free rồi gọi toàn bộ chênh là ứng dụng đã chiếm. Phần chênh bao gồm cache và bộ nhớ hệ thống.

### 5.4. Đừng ép mọi cột thành một phương trình phân hoạch

Ở bản dùng used = total - available, không bắt buộc:

```text
used + free + buff/cache = total
```

Available là ước tính riêng, còn buff/cache không phải một phần độc lập hoàn toàn nằm ngoài used theo công thức mới. Shared cũng có phần được phản ánh trong các cách tính khác; không cộng thêm nó như một ô riêng.

Nguyên tắc: chỉ kiểm tra một identity khi tài liệu công cụ định nghĩa các trường tương ứng theo identity đó. Không sửa số liệu để làm một biểu đồ cộng đủ 100%.

## 6. Ví dụ số có thể phân tích

Đây là số liệu giả định đã chuẩn hóa sang MiB, không phải kết quả cần tạo trên máy:

```text
               total    used    free   shared   buff/cache   available
Mem:            8192    5120     512      256         4096        3072
Swap:           2048     128    1920
```

Với công thức của free nêu trên:

```text
used = total - available = 8192 - 3072 = 5120 MiB
free / total = 512 / 8192 = 6,25%
available / total = 3072 / 8192 = 37,5%
```

Từ dòng này có thể nói RAM thật sự trống ít nhưng ước tính dư địa không cần swap còn 3 GiB ở phạm vi hệ thống được đo. Chưa có cơ sở nói máy đang thiếu RAM nghiêm trọng.

Không thể suy:

- 5 GiB là tổng heap riêng của các ứng dụng.
- Toàn bộ 4 GiB buff/cache có thể lấy ngay.
- Shared 256 MiB phải được cộng ngoài buff/cache.
- Swap 128 MiB nghĩa hiện đang swap liên tục.
- Một tác vụ mới 3 GiB chắc chắn chạy không gián đoạn.
- Không có giới hạn cgroup hoặc lỗi cấp phát nào.

Kiểm tra phép cộng cố ý không hợp lệ:

```text
5120 + 512 + 4096 = 9728 MiB, không phải 8192 MiB
```

Đây không tự là lỗi công cụ. Bạn đang cộng các trường không được thiết kế thành ba nhóm tách biệt theo công thức đó. Cách báo cáo đúng giữ available như một chỉ báo riêng và nêu rõ nguồn định nghĩa.

## 7. Đối chiếu /proc/meminfo mà không cộng chồng

### 7.1. Đọc một nhóm trường có mục tiêu

```bash
awk '
/^(MemTotal|MemFree|MemAvailable|Buffers|Cached|SwapCached|Shmem|AnonPages|Slab|SReclaimable|SUnreclaim|KReclaimable|Dirty|Writeback|PageTables|KernelStack|Unevictable|Mlocked|SwapTotal|SwapFree):/ {
    print
}' /proc/meminfo
```

Lệnh chỉ đọc. Trường không có trên kernel/config hiện tại có thể không xuất hiện; đừng thêm giá trị 0 giả để làm mọi máy có cùng bảng.

Các nhóm nên đọc:

| Nhóm trường | Câu hỏi nó giúp trả lời |
|---|---|
| MemTotal, MemFree, MemAvailable | Tổng thể có bao nhiêu RAM dùng được, thật sự trống và ước tính khả dụng? |
| AnonPages | Có bao nhiêu anonymous memory theo cách kernel báo ở cấp hệ thống? |
| Cached, Buffers | Page cache và buffer được trình bày thế nào? |
| Shmem | Có phần shared memory/tmpfs cần phân biệt với cache tệp thông thường không? |
| Slab, SReclaimable, SUnreclaim | Bộ nhớ đối tượng kernel và hai phần reclaimable/unreclaimable đang ra sao? |
| KReclaimable | Một góc nhìn rộng hơn của kernel allocations có khả năng reclaim trên kernel có trường này. |
| Dirty, Writeback | Có bao nhiêu trang đang ở trạng thái cần ghi/đang ghi tương ứng? |
| PageTables, KernelStack | Có phần quản lý tiến trình/mapping của kernel đáng khảo sát thêm không? |
| Unevictable, Mlocked | Có phần không thể thu hồi theo cách thông thường hoặc được lock không? |
| SwapTotal, SwapFree, SwapCached | Không gian swap và trạng thái cache swap liên quan là gì? |

Định nghĩa các trường phụ thuộc kernel và cấu hình, theo [proc_meminfo](https://man7.org/linux/man-pages/man5/proc_meminfo.5.html).

### 7.2. Một số quan hệ cần nhớ

- SReclaimable đã nằm trong Slab; không cộng cả hai như hai phần độc lập.
- KReclaimable có thể bao gồm SReclaimable; không cộng thêm vào nó.
- Dirty/Writeback là trạng thái của các trang thuộc các nhóm liên quan, không là vùng RAM mới nằm ngoài Cached.
- Active/Inactive và các biến thể anon/file là một cách nhìn về hoạt động/loại trang, không là phần cộng thêm vào AnonPages/Cached.
- Shmem có liên hệ với phần tmpfs/shared memory được phản ánh trong các thống kê khác.
- Mapped mô tả trang tệp đang được ánh xạ; không cộng nó như một bản sao khác ngoài page cache.

Một bảng /proc/meminfo có nhiều dòng hơn bộ nhớ thực không phải điều bất thường: nhiều dòng mô tả các lát cắt của cùng tài nguyên.

Nếu cần một sơ đồ phân hoạch chính xác cho một workload/kernel, phải dùng mô hình accounting phù hợp. Không biến mọi dòng thành một miếng biểu đồ tròn.

### 7.3. Tính một chỉ báo từ cùng mẫu

Có thể tính phần trăm available trực tiếp trong một lần đọc:

```bash
awk '
$1 == "MemTotal:" { total = $2 }
$1 == "MemAvailable:" { available = $2; have_available = 1 }
END {
    if (total > 0 && have_available) {
        printf "MemAvailable: %.2f%% cua MemTotal\n", 100 * available / total
    } else {
        print "Khong co du truong de tinh MemAvailable"
        exit 1
    }
}' /proc/meminfo
```

Phép tính không tạo một ngưỡng chẩn đoán chung. Nó chỉ chuẩn hóa số liệu để so xu hướng trên cùng máy/phạm vi.

Không lấy MemTotal từ một thời điểm và MemAvailable từ một thời điểm xa khác rồi gọi đó là ảnh chụp đồng thời. Đọc liên tiếp các file/lệnh cũng không tạo snapshot nguyên tử toàn hệ thống; cần ghi thời gian và chấp nhận biến động nhỏ.

## 8. Shared memory và tmpfs: không coi là cache bỏ được tùy ý

### 8.1. Shared không phải tổng mọi trang dùng chung

Cột shared trong free chủ yếu dựa trên Shmem. Nó không phải phép tổng hợp chính xác mọi thư viện dùng chung và mọi mapping shared của tất cả tiến trình.

Nếu hai process dùng cùng một trang code thư viện, trang đó có thể góp vào RSS của cả hai mà không được biểu diễn như hai phần độc lập trong Shmem.

Do đó không lấy shared của free để trừ khỏi tổng RSS nhằm tìm “RAM riêng thực” của toàn máy.

### 8.2. Tmpfs dùng RAM theo nội dung thực

Tmpfs là filesystem trong virtual memory; nó có thể dùng RAM và swap theo cơ chế/cấu hình. Dung lượng Size trong df là giới hạn trình bày, không có nghĩa toàn số đó đã được giữ vật lý ngay khi mount.

Một /dev/shm hiện giới hạn 4 GiB nhưng chỉ dùng 20 MiB không tự có nghĩa 4 GiB RAM đã bị ứng dụng giữ. Ngược lại, ghi dữ liệu lớn vào tmpfs vẫn tạo nhu cầu bộ nhớ thực.

Thuộc tính sử dụng bộ nhớ theo nội dung và khả năng dùng swap được nêu trong [tmpfs](https://man7.org/linux/man-pages/man5/tmpfs.5.html).

Khảo sát chỉ đọc nếu đường dẫn tồn tại:

```bash
findmnt --mountpoint /dev/shm -o SOURCE,TARGET,FSTYPE,OPTIONS
df -hT -- /dev/shm
```

Không tạo file lớn trong /dev/shm để “thử RAM”; điều đó có thể làm workload khác bị áp lực hoặc bị giới hạn dung lượng.

### 8.3. Vì sao tmpfs khác clean cache của một tệp bền trên đĩa?

Một clean page của tệp bền có nguồn đọc lại trên filesystem/storage. Nội dung tmpfs thường không có bản tệp bền tương tự để chỉ bỏ đi mà vẫn giữ dữ liệu.

Kernel không được tùy ý xóa nội dung tmpfs đang có ý nghĩa đối với ứng dụng chỉ để làm available tăng. Reclaim có thể cần swap và các điều kiện khác; không xem toàn Shmem là phần miễn phí có thể thu hồi ngay.

Xóa đối tượng shared memory hoặc file tmpfs là thao tác dữ liệu/ứng dụng, không là bước dọn cache chung. Chưa có quyền xóa chỉ vì số shared nhìn lớn.

## 9. Đọc bộ nhớ tiến trình: VSZ, RSS và PSS

### 9.1. Liệt kê ứng viên bằng ps

```bash
ps -eo pid,ppid,user,comm,rss,vsz,pmem --sort=-rss | head -n 16
```

RSS và VSZ trong dạng ps này thường dùng KiB; đọc man ps của bản cài. %MEM liên quan tỷ lệ RSS theo bộ nhớ vật lý mà công cụ dùng, không tự là tỷ lệ giới hạn cgroup của tiến trình.

Comm hiển thị tên lệnh ngắn. Bài không thu toàn bộ command line hoặc môi trường vì chúng có thể chứa thông tin riêng; chỉ thêm khi có nhu cầu chẩn đoán và phạm vi chia sẻ phù hợp.

Ps là một mẫu quan sát, không là danh sách tiến trình phải dừng. Bộ nhớ cao có thể là cache ứng dụng có chủ đích, workload đang hoạt động hoặc tiến trình có nhiều mapping.

### 9.2. RSS: phần resident của mapping, có thể tính chung nhiều lần

RSS giúp biết lượng trang resident gắn với các mapping được tính cho tiến trình. Nó có thể gồm anonymous, trang file và shared mappings; không chỉ private heap.

Khi nhiều process cùng ánh xạ một trang resident, cộng RSS của chúng có thể đếm cùng trang vật lý nhiều lần. Một số phần kernel phục vụ tiến trình cũng không nằm trong cột RSS của ps.

Vì vậy tổng RSS không phải công thức tính RAM duy nhất của toàn máy và không cần bằng used của free. Đặc điểm và giới hạn cột được mô tả trong [ps](https://man7.org/linux/man-pages/man1/ps.1.html).

Đọc một PID thật đã nhận diện:

```bash
pid_to_check='<PID_THAT_DA_XAC_NHAN>'
ps -p "$pid_to_check" -o pid,ppid,user,lstart,comm,rss,vsz,pmem
```

Placeholder phải được thay bằng PID số đang thuộc đúng process. PID có thể được tái sử dụng sau khi tiến trình cũ thoát, nên kiểm tra tên/thời gian bắt đầu trước và sau mẫu khi cần.

### 9.3. PSS: chia phần trang dùng chung theo các mapping được tính

Smaps/smaps_rollup cung cấp thêm góc nhìn chi tiết của mapping. PSS chia phần một trang shared theo số bên đang chia sẻ theo cách kernel hạch toán, thay vì gán toàn trang cho mỗi RSS.

Khi có quyền đọc và file tồn tại:

```bash
awk '
/^(Rss|Pss|Pss_Anon|Pss_File|Pss_Shmem|Private_Clean|Private_Dirty|Shared_Clean|Shared_Dirty|Anonymous|Swap|SwapPss|Locked):/ {
    print
}' "/proc/$pid_to_check/smaps_rollup"
```

Đọc smaps có thể tốn công hơn số tổng RSS đơn giản, nhất là với process nhiều mapping. Chỉ khảo sát PID cần thiết, không quét mọi process ở tần suất cao.

Nếu thiếu quyền hoặc PID biến mất, ghi mẫu không có; đừng coi kết quả rỗng là 0 MiB. Không cần đổi quyền /proc hoặc hạ chính sách hệ thống chỉ để điền đủ bảng.

Ý nghĩa RSS/PSS và các mapping được mô tả trong [proc_pid_smaps](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html).

### 9.4. Ví dụ hai tiến trình, không phải mô hình toàn máy

Giả định chỉ xét các trang trong ví dụ:

- Hai process P và Q dùng chung 120 MiB trang resident.
- P có 80 MiB resident riêng.
- Q có 40 MiB resident riêng.
- Không có bên thứ ba chia sẻ và bỏ qua các loại chi phí khác trong ví dụ.

Tính:

| Số đo | P | Q | Tổng hai cột |
|---|---:|---:|---:|
| RSS | 80 + 120 = 200 MiB | 40 + 120 = 160 MiB | 360 MiB |
| PSS | 80 + 60 = 140 MiB | 40 + 60 = 100 MiB | 240 MiB |

Số trang vật lý riêng biệt được mô hình mô tả là 80 + 40 + 120 = 240 MiB. Tổng RSS 360 MiB không có nghĩa hai process tạo 360 MiB bản sao vật lý.

PSS hữu ích cho phân bổ phần mapping, nhưng tổng PSS bạn đọc tuần tự vẫn không tự là tổng RAM hệ thống: có kernel, cache không mapped, tiến trình ngoài danh sách, shared mapping thay đổi và sai khác thời điểm.

Không cộng tổng PSS với toàn Cached rồi cho rằng đã có phần độc lập, vì file-backed mappings và cache có thể cùng mô tả các trang.

## 10. Dung lượng còn lại khác với áp lực đang xảy ra

### 10.1. Hai ảnh chụp giống nhau có thể có tác động khác

Hai máy cùng available 1 GiB có thể khác hẳn về trải nghiệm:

- Một máy ổn định, không có peak mới, reclaim nhẹ và đáp ứng nhanh.
- Máy khác có nhiều tác vụ đồng thời, reclaim liên tục, swap I/O và độ trễ tăng.

Cần xem tốc độ thay đổi và thời gian workload bị chờ, không chỉ một mức sử dụng.

Một snapshot available thấp chưa đủ chứng minh thrashing. Available cao cũng không loại trừ giới hạn riêng của cgroup hoặc nguồn chậm gây stall.

### 10.2. Quan sát vmstat theo khoảng thời gian hữu hạn

```bash
vmstat --version
vmstat -w 1 6
```

Sáu báo cáo cách nhau một giây giúp quan sát ngắn mà không để một tiến trình cập nhật vô hạn.

Lưu ý dòng đầu: các cột tốc độ/counter trung bình có thể là từ boot, còn thông tin process/memory có tính tức thời theo cơ chế công cụ. Các dòng tiếp phản ánh khoảng lấy mẫu. Không dùng dòng đầu làm toàn bộ bằng chứng cho một sự kiện vừa bắt đầu.

Các cột đáng đọc:

| Cột | Cách dùng trong bài |
|---|---|
| swpd | Lượng swap đang dùng, không phải tốc độ. |
| free, buff, cache | Trạng thái bộ nhớ theo cách trình bày của vmstat. |
| si, so | Hoạt động đưa trang từ swap vào và ra swap trong khoảng quan sát. |
| bi, bo | I/O block được công cụ thống kê; không tự là swap toàn bộ. |
| r, b | Process runnable hoặc bị chặn I/O theo định nghĩa công cụ. |
| us, sy, id, wa | Góc nhìn hoạt động CPU để bổ sung bối cảnh. |

Đơn vị các nhóm có thể khác nhau; -S không đổi đơn vị mọi cột giống nhau. Xem [vmstat Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/vmstat.8.html).

SwapUsed khác 0 với si/so gần 0 trong mẫu không phải bằng chứng đang swap liên tục. Ngược lại, si/so kéo dài cùng stall và độ trễ cao là dữ kiện cần điều tra, chưa tự xác định một process là thủ phạm.

### 10.3. PSI đo thời gian bị chờ do áp lực

Nếu kernel có giao diện:

```bash
cat /proc/pressure/memory
```

Mẫu định dạng:

```text
some avg10=0.50 avg60=0.20 avg300=0.10 total=123456
full avg10=0.00 avg60=0.00 avg300=0.00 total=0
```

Đây là ví dụ hình thức, không phải chuẩn “máy khỏe”. Some phản ánh thời gian có tác vụ bị stall vì tài nguyên; full cho trạng thái tất cả tác vụ non-idle trong phạm vi tương ứng đồng thời bị stall. Avg10/60/300 là tỷ lệ thời gian ở các cửa sổ, không phải phần trăm RAM đã dùng.

Total là thời gian stall tích lũy theo đơn vị của giao diện, không là số byte. Một giá trị total lớn từ lịch sử dài không cho biết sự cố đang tăng nhanh; cần chênh theo khoảng hoặc các average phù hợp.

PSI bổ sung tác động của tranh chấp tài nguyên, theo [tài liệu PSI](https://docs.kernel.org/accounting/psi.html). Nó không tự chỉ process nào gây áp lực và không thay độ trễ/throughput của ứng dụng.

Nếu file không có, ghi giới hạn kernel/môi trường. Không thay cấu hình boot trong bài chỉ để có PSI.

### 10.4. Cần thời gian và triệu chứng

Một kết luận về thiếu RAM nên gắn:

1. Mốc và thời gian workload bị ảnh hưởng.
2. Xu hướng available và thành phần liên quan.
3. Hoạt động reclaim/swap hoặc PSI nếu có.
4. Process/service/cgroup cần điều tra.
5. Log OOM hoặc lỗi cấp phát liên quan.
6. Độ trễ/throughput của ứng dụng so baseline.

Không có mọi công cụ vẫn có thể nêu giả thuyết và giới hạn. Điều cần tránh là biến một cột thấp thành nguyên nhân đã xác định.

## 11. Phạm vi host, VM và cgroup phải được ghi rõ

### 11.1. Available của host không phải hạn mức của service

Một service có thể bị giới hạn 1 GiB trong khi host còn 6 GiB available. Nếu service đạt giới hạn riêng, nó vẫn có thể bị reclaim, từ chối cấp phát hoặc OOM ở phạm vi đó theo cơ chế được cấu hình.

Cgroup còn có cấu trúc cha/con; giới hạn ở cấp cha có thể làm service không dùng hết mức riêng mà bạn đọc tại cấp con. Không chỉ tìm một con số memory.max rồi bỏ qua hierarchy.

Đây là lý do phải phân biệt:

| Phạm vi | Câu hỏi |
|---|---|
| Host/kernel hiện nhìn thấy | Tổng thể RAM và pressure của hệ này ra sao? |
| VM | Guest được cung cấp bao nhiêu, host/hypervisor có ảnh hưởng gì ngoài tầm nhìn guest? |
| Cgroup/service/container | Nhóm workload bị hạch toán và giới hạn thế nào? |
| Tiến trình | Mapping resident và phần chia sẻ của một PID ra sao? |
| Runtime ứng dụng | Heap, cache nội bộ và các hạn mức riêng là gì? |

Một cột %MEM của ps theo host không tự biến thành phần trăm budget của service.

### 11.2. Đọc giới hạn service bằng systemd nếu phù hợp

Sau khi chọn đúng service được phép khảo sát:

```bash
service_unit='<TEN_SERVICE_THAT_DA_XAC_NHAN>'
systemctl show "$service_unit"   -p ControlGroup -p MemoryCurrent -p MemoryHigh -p MemoryMax
```

Thay placeholder trước khi chạy. Đọc cả phạm vi unit và điều kiện môi trường; thuộc tính chưa được accounting hoặc không khả dụng không phải mặc định 0 byte.

Bài chỉ xem, không set-property hoặc thay limit. Một lỗi bộ nhớ cần được phân tích theo workload và yêu cầu trước khi tăng hạn mức.

Nếu cần đọc cgroup v2, trước hết xác nhận mount và đường cgroup thật:

```bash
findmnt --mountpoint /sys/fs/cgroup -o TARGET,FSTYPE,OPTIONS
cat /proc/self/cgroup
```

Sau đó dùng đường dẫn đã xác minh của **cgroup non-root phù hợp**, ví dụ theo ControlGroup của service và mount thực. Không coi /proc/self/cgroup trong container là toàn bộ cây host.

Các file cần đọc khi tồn tại:

```text
memory.current
memory.high
memory.max
memory.stat
memory.events
memory.pressure
```

Memory.current không phải tổng RSS; nó hạch toán bộ nhớ của cgroup và descendants theo controller, có thể gồm file cache và kernel memory được tính. Memory.stat phân tách các loại với quan hệ chồng lấn; memory.events là counter cần đọc chênh theo thời gian. Memory.max là giới hạn, không phải lượng RAM được đặt sẵn độc quyền.

Ý nghĩa và hierarchy được nêu trong [cgroup v2 memory controller](https://docs.kernel.org/admin-guide/cgroup-v2.html).

### 11.3. Container không có quyền tự suy sức khỏe host

Free trong một container có thể đọc một góc nhìn /proc không tương ứng đúng budget mà container được dùng. Công cụ quản lý container có thể trình bày thêm cách tính riêng.

Nếu một ứng dụng bị OOM trong container, cần log/runtime/cgroup đúng phạm vi. Không kết luận host hết RAM chỉ từ việc container restart; cũng không bác bỏ sự cố vì free ở một shell cho available cao.

Với VM, số liệu guest chỉ mô tả phần guest có thể quan sát. Host memory pressure, ballooning hoặc giới hạn nền tảng có thể cần quan sát riêng; không suy kết quả host từ một bảng free của guest.

## 12. Ba tình huống có số liệu giả định

Các tình huống độc lập, không cộng chúng thành một máy. Chúng giúp luyện kết luận theo phạm vi.

### 12.1. Free thấp, available còn đáng kể, workload ổn định

Dữ kiện:

- MemTotal 8.192 MiB.
- MemFree 256 MiB.
- MemAvailable 3.328 MiB.
- Buff/cache trong free 4.096 MiB.
- SwapUsed 512 MiB, không tăng trong cửa sổ quan sát.
- Si/so gần 0 ở các dòng khoảng lấy mẫu.
- PSI memory thấp trong cửa sổ đó; độ trễ ứng dụng như baseline.

Kết luận có căn cứ: RAM thật sự trống thấp nhưng hệ đang có cache và available đáng kể; chưa có bằng chứng thiếu RAM tác động workload trong cửa sổ đã đo.

Không suy “cần dọn 4 GiB cache” hoặc “SwapUsed 512 MiB nên phải swapoff”. Một số trang ít dùng có thể vẫn ở swap dù hiện không có hoạt động swap mạnh.

Bước tiếp là giữ quan sát theo peak/cửa sổ đại diện nếu đang đánh giá capacity, không can thiệp chỉ vì free thấp.

### 12.2. Available thấp kéo dài cùng hoạt động và độ trễ

Dữ kiện:

- MemTotal 8.192 MiB.
- MemFree khoảng 96 MiB, MemAvailable khoảng 256 MiB trong nhiều mẫu.
- Si/so xuất hiện kéo dài.
- PSI memory some/full tăng so baseline.
- Độ trễ yêu cầu ứng dụng từ khoảng 100 ms lên khoảng 900 ms trong cùng cửa sổ.
- Chưa xác định process hoặc cgroup nào là nguồn chính.

Kết luận: có nhiều bằng chứng phù hợp với memory pressure đang ảnh hưởng workload. Cần điều tra phạm vi và nguồn tiêu thụ/giới hạn.

Chưa thể kết luận memory leak hoặc chỉ đích danh một process từ dữ kiện trên. Cần thêm xu hướng RSS/PSS/cgroup, tải ứng dụng và log; storage chậm còn có thể làm chi phí swap/writeback cao hơn.

Nếu là sự cố vận hành, chọn bước giảm tải/khôi phục theo quyền và quy trình có sẵn. Bài này chỉ tập trung đọc bằng chứng, không đưa một lệnh kill hoặc tuning chung.

### 12.3. Host còn nhiều RAM, service gần giới hạn riêng

Dữ kiện:

- Host MemAvailable 6 GiB.
- Service ở một cgroup v2 có memory.max 1 GiB.
- Memory.current của phạm vi đó khoảng 980 MiB.
- Counter oom_kill của phạm vi quan sát tăng một đơn vị trong cửa sổ sự cố.
- Log phù hợp ghi nhận workload bị dừng do OOM; đã loại trừ việc đọc nhầm PID/cgroup.

Kết luận: có bằng chứng cần phân tích sự cố theo giới hạn cgroup/workload, dù host còn available. Host free cao không phủ nhận sự kiện đó.

Không tự tăng memory.max hoặc bỏ limit trước khi hiểu budget, workload, cấp cha và các dịch vụ cùng máy. Capacity host còn lại không đồng nghĩa tổ chức cho phép service dùng hết.

Ba ca cho thấy một con số available hay used chỉ hữu ích khi gắn với phạm vi, thời gian và tác động.

## 13. Những thao tác không dùng để “sửa số RAM” trong bài

### 13.1. Không drop cache định kỳ để làm free tăng

Kernel có cơ chế reclaim phù hợp khi cần. Ghi vào drop_caches bỏ các cache sạch/đối tượng reclaimable theo lựa chọn, có thể làm hệ thống phải dùng thêm I/O/CPU để dựng lại dữ liệu vừa bỏ.

Nó không giải phóng mọi dirty page, heap ứng dụng hoặc mọi nguồn dùng RAM. Một lịch dọn cache để biểu đồ free xanh không tự cải thiện ứng dụng và có thể làm chậm.

Tài liệu kernel không khuyến nghị sử dụng cơ chế này ngoài kiểm thử/debug có mục tiêu, theo [drop_caches](https://docs.kernel.org/admin-guide/sysctl/vm.html). Bài không cung cấp khối lệnh ghi vào đó vì không cần để đạt mục tiêu đọc số liệu.

Muốn benchmark cold-cache là một nhiệm vụ riêng với môi trường, phạm vi và phương pháp đo. Không trộn nó vào chẩn đoán máy đang vận hành.

### 13.2. Không restart/kill chỉ vì RSS cao

Restart làm mất trạng thái và thay workload, có thể che xu hướng cần điều tra. Nếu dịch vụ có mục tiêu capacity/runtime riêng, RSS cao vẫn có thể là trạng thái mong đợi.

Khi cần phục hồi sự cố theo quy trình, phải nêu lý do và thu bằng chứng phù hợp trước; không dùng việc ứng dụng sau restart ít RAM hơn làm chứng minh duy nhất rằng trước đó có leak.

Để xác định leak, cần mẫu qua thời gian dưới tải có thể so, tính đến warm-up, cache nội bộ, số worker và các lần thu gom của runtime.

### 13.3. Không swapoff chỉ để SwapUsed về 0

Swapoff có thể yêu cầu đưa dữ liệu về RAM hoặc xử lý theo điều kiện hệ thống và tạo áp lực mới. Một con số swap đang dùng ổn định không tự là vấn đề cần xóa.

Bài không đổi swappiness hoặc bật/tắt swap. Tuning là thay đổi chính sách có đánh giá workload riêng, không là bước trước khi hiểu available/cache.

### 13.4. Không tạo stress/OOM để chứng minh định nghĩa

Không cần cấp gần hết RAM, ghi đầy tmpfs hoặc chạy một công cụ stress mới. Những hành động đó có thể làm tiến trình khác bị chậm hoặc bị dừng, trong khi bài chỉ cần quan sát.

Một máy không có pressure trong lúc làm bài là kết quả hợp lệ. Dùng dữ kiện giả định để phân tích sự cố, không phải tái tạo sự cố bằng cách phá budget.

## 14. Quy trình thực hành chỉ đọc trên Ubuntu

### 14.1. Ghi phạm vi và bối cảnh

Trước khi đo, ghi:

- Đây là host, VM hay container?
- Thời gian, phiên bản Ubuntu/kernel/procps.
- Workload nào đang chạy và có triệu chứng gì?
- Cần đánh giá toàn máy hay một service cụ thể?
- Có giới hạn cgroup/runtime được biết không?

Đọc thời điểm và số tổng:

```bash
date --iso-8601=seconds
cat /etc/os-release
uname -r
free --version
free -m
free -w -m
```

Không yêu cầu cài một phần mềm mới hoặc dừng chương trình hiện tại trước đo. Đừng chuẩn hóa môi trường bằng cách xóa cache.

### 14.2. Lấy một mẫu meminfo để đối chiếu

```bash
awk '
/^(MemTotal|MemFree|MemAvailable|Buffers|Cached|Shmem|AnonPages|Slab|SReclaimable|SUnreclaim|Dirty|Writeback|SwapTotal|SwapFree|SwapCached):/ {
    print
}' /proc/meminfo
```

Chọn ba quan sát quan trọng và giải thích bằng tên trường thật. Ví dụ: MemFree thấp hơn MemAvailable nhiều; Cached lớn; SwapFree không bằng SwapTotal.

Nếu số giữa free và awk khác nhẹ do lấy lần lượt/làm tròn, ghi độ lệch theo thời gian. Không thay số hoặc ghép hai thời điểm thành một bảng có vẻ chính xác tuyệt đối.

### 14.3. Lấy mẫu ngắn theo thời gian

```bash
free -m -s 2 -c 4
vmstat -w 1 6
```

Hai lệnh chạy tuần tự, tổng thời gian ngắn và hữu hạn. Chúng không đồng thời nguyên tử với nhau. Nếu cần phân tích một sự kiện cụ thể, chọn công cụ ghi thời gian/chuỗi mẫu theo kế hoạch phù hợp; không suy từ hai cửa sổ khác nhau như cùng một khoảnh khắc.

Đọc PSI memory nếu có trước và sau một khoảng quan sát để nhận biết xu hướng. Không viết vào file pressure để đăng ký trigger trong bài.

Ghi workload tự nhiên đang có. Nếu không thấy si/so hoặc pressure, báo không quan sát được trong cửa sổ này, chưa phải “không bao giờ xảy ra”.

### 14.4. Đọc một process có mục tiêu

Từ ps, chọn một PID của ứng dụng bạn có quyền khảo sát. Đọc identity, RSS/VSZ và nếu cần smaps_rollup như phần trước.

Nêu rõ:

- PID và thời gian bắt đầu có còn cùng một process không?
- RSS cao có phần shared/file-backed hay chưa đủ dữ liệu?
- PSS đọc được hay thiếu quyền?
- Service có nhiều worker/process con cần xem cùng phạm vi không?
- Đã biết giới hạn cgroup chưa?

Không chạy các lệnh đọc environ hoặc xuất full command line hàng loạt. Bài chỉ cần trường bộ nhớ và định danh đủ cho đối chiếu.

### 14.5. Một quan sát cache tùy chọn, không ép kết quả

Nếu muốn xem việc đọc tệp có thể liên quan cache, chọn **một tệp thường nhỏ, không nhạy cảm, trên nguồn local được phép đọc**. Chỉ đọc tối đa 16 MiB, không dùng một thiết bị block hoặc file đặc biệt.

```bash
sample_file='<TEP_THUONG_NHO_DA_XAC_NHAN>'
test -f "$sample_file"
stat --format='%n %s bytes' "$sample_file"
free -m

head -c 16777216 -- "$sample_file" >/dev/null

free -m
```

Chỉ thực hiện sau khi test và kiểm tra loại/đường dẫn phù hợp. Tệp có thể đã ở cache, có kích thước nhỏ hoặc filesystem có cơ chế khác, nên số free/cache có thể không thay đổi nhìn thấy ở đơn vị MiB.

Không cần chạy lại đến khi có biến đổi; không xóa cache để ép một hiệu ứng. Phép đọc này không là benchmark storage, không chứng minh mọi phần chênh trong số liệu do riêng lệnh head.

Thay vì đòi một con số cố định, mô tả điều đã quan sát và các yếu tố còn chưa kiểm soát.

### 14.6. Kết thúc không cần dọn bộ nhớ

Các lệnh quan sát không tạo một cấu hình cần hoàn tác. Kết thúc với bản ghi và giải thích; không drop cache, restart, swapoff hoặc reboot như một bước cleanup.

Nếu đã đọc một tệp, việc cache còn tồn tại sau đó là hoạt động bình thường, không là rác bài học phải xóa.

## 15. Cách đi từ quan sát tới kết luận

Một cấu trúc diễn giải hữu ích:

1. **Quan sát:** tên trường, giá trị, đơn vị, thời điểm và phạm vi.
2. **Ý nghĩa trực tiếp:** công cụ thực sự đo/ước tính điều gì.
3. **Giả thuyết:** điều có thể giải thích các triệu chứng.
4. **Bằng chứng bổ sung:** phép đọc nào giúp phân biệt các khả năng.
5. **Giới hạn:** điều chưa được chứng minh và thao tác chưa thực hiện.

Ví dụ:

> Trong VM Ubuntu, MemFree thấp nhưng MemAvailable còn khoảng 38% trong các mẫu đã thu. Buff/cache lớn; không thấy hoạt động si/so đáng kể trong cửa sổ vmstat ngắn và ứng dụng chưa có triệu chứng chậm được ghi nhận. Chưa có bằng chứng memory pressure trong cửa sổ này. Cần thêm mẫu ở giờ cao điểm trước khi quyết định capacity.

Câu trên có phạm vi hơn nhận định “Linux cache nên không bao giờ thiếu RAM”. Nếu available giảm, PSI tăng và ứng dụng chậm, phải cập nhật nhận định theo bằng chứng mới.

Một chỉ báo hữu ích không thay toàn bộ quá trình chẩn đoán. Chọn bước tiếp theo để phân biệt giả thuyết thay vì thu mọi counter rồi không giải thích.

## 16. Bảng những kết luận dễ sai

| Kết luận dễ sai | Cách đọc phù hợp hơn |
|---|---|
| Free thấp tức RAM gần hết cho mọi mục đích. | Đọc MemAvailable, thành phần, pressure và giới hạn workload. |
| Cache là RAM bị lãng phí. | Cache có thể giảm I/O; cần xét khả năng reclaim và chi phí đọc lại. |
| Tất cả buff/cache lấy lại ngay được. | Có shared/tmpfs, dirty và các phần cần giữ; available là ước tính có điều kiện. |
| Used của free là RAM riêng của ứng dụng. | Theo bản tham chiếu, nó là total - available, khác tổng private memory. |
| Used + free + buff/cache luôn phải bằng total. | Chỉ dùng identity theo đúng định nghĩa phiên bản, không cộng các góc nhìn chồng lấn. |
| Shared là tổng mọi thư viện dùng chung. | Cột chủ yếu dựa trên Shmem, khác mọi shared mapping. |
| Tổng RSS là số byte vật lý duy nhất của toàn hệ. | Trang shared có thể tính nhiều lần và còn phần kernel/cache ngoài danh sách process. |
| VSZ 20 GiB nghĩa process giữ 20 GiB RAM. | VSZ mô tả địa chỉ ảo, cần đọc resident/mapping. |
| SwapUsed khác 0 chứng minh thrashing hiện tại. | Đọc hoạt động si/so, pressure và độ trễ theo thời gian. |
| Host available cao thì container không thể OOM. | Giới hạn cgroup/runtime có phạm vi riêng. |
| Slab lớn là leak chắc chắn. | Cần phân tách, xu hướng/workload và cơ chế kernel; một số tổng chưa đủ. |
| Drop cache làm máy khỏe hơn. | Có thể làm free tăng nhưng tăng I/O/CPU để dựng lại cache; không là phép chữa chung. |
| Đo một lần là đủ chọn nâng RAM. | Cần peak, tăng trưởng, giới hạn và ảnh hưởng workload đại diện. |

## 17. Báo cáo thực hành

```text
Phạm vi:
- Host/VM/container:
- Ubuntu/kernel/procps:
- Thời gian và workload:
- Triệu chứng ứng dụng hoặc mục tiêu quan sát:
- Service/cgroup/runtime liên quan:

Toàn hệ thống:
- MemTotal, MemFree, MemAvailable, đơn vị:
- Công thức used của free trên phiên bản đã đọc:
- Buffers, Cached, SReclaimable, Shmem:
- Dirty/Writeback/Slab nếu liên quan:
- Quan hệ chồng lấn cần lưu ý:

Process/service:
- PID/identity/thời gian bắt đầu:
- RSS/VSZ và giới hạn diễn giải:
- PSS/smaps có đọc được không:
- Cgroup limits/current/events nếu khảo sát:
- Các worker hoặc phạm vi chưa nhìn thấy:

Theo thời gian:
- Khoảng và số mẫu:
- SwapUsed so với si/so:
- PSI nếu có, đơn vị và xu hướng:
- Độ trễ/throughput hoặc triệu chứng cùng cửa sổ:

Kết luận:
- Điều đã quan sát:
- Giả thuyết cần kiểm chứng thêm:
- Điều chưa thể kết luận:
- Bước tiếp có căn cứ:
- Không thay tham số, không drop cache hay gây stress:
```

Bản báo cáo tốt không cần mọi trường đều có số. Nếu thiếu quyền, kernel không cung cấp hoặc chưa có service phù hợp, ghi điều đó thay vì điền 0.

Không chia sẻ log/PID/cấu hình có thông tin riêng vượt nhu cầu. Số liệu bộ nhớ thường không cần nội dung tệp, mật khẩu hoặc biến môi trường để giải thích.

## 18. Bài tập tự kiểm tra

Các câu dùng dữ kiện độc lập, không yêu cầu tạo tải hay chỉnh máy để giống đề.

1. Free báo MemTotal 8.192 MiB, MemFree 512 MiB, MemAvailable 3.072 MiB. Theo bản tham chiếu used = total - available, tính used và tỷ lệ available.
2. Với số liệu câu 1, buff/cache là 4.096 MiB. Có được cộng used + free + buff/cache để buộc bằng total không? Vì sao?
3. Một ứng dụng gọi vùng RAM của nó là database buffer pool. Điều đó có đồng nghĩa nó xuất hiện trong cột buffers của free không?
4. Cached lớn và Dirty cũng lớn. Vì sao không được xem mọi trang đó như clean cache có thể bỏ ngay?
5. Tmpfs có Size 4 GiB nhưng Used 20 MiB. Nó đã giữ 4 GiB RAM vật lý chưa? Nếu có dữ liệu đang dùng thì có được xóa để “dọn cache” không?
6. Hai process chia sẻ 120 MiB, P có 80 MiB riêng và Q có 40 MiB riêng. Tính tổng RSS và tổng PSS trong mô hình không có bên thứ ba.
7. Một process VSZ 20 GiB, RSS 700 MiB. Có được kết luận nó đang giữ 20 GiB RAM vật lý không?
8. SwapUsed 512 MiB ổn định; si/so gần 0 trong mẫu, PSI thấp và ứng dụng bình thường. Có đủ căn cứ swapoff để sửa thrashing chưa?
9. Available thấp kéo dài, si/so xuất hiện, PSI tăng và ứng dụng chậm. Có thể kết luận chắc một process leak không? Cần thêm gì?
10. Host available 6 GiB nhưng service bị giới hạn 1 GiB và có OOM event ở cgroup. Vì sao hai dữ kiện không mâu thuẫn?
11. Vì sao không cộng Slab + SReclaimable + KReclaimable như ba vùng độc lập?
12. Một lệnh đọc tệp 16 MiB không làm cache hiển thị tăng trong free -m. Có phải page cache không hoạt động không?
13. Dòng vmstat đầu có tốc độ swap khác các dòng sau. Vì sao cần đọc quy tắc dòng đầu trước khi dùng nó chẩn đoán một sự kiện ngắn?
14. PSI memory avg10=5.00 có nghĩa 5% RAM đã dùng không? Nó đang mô tả đại lượng nào?
15. Sau khi drop cache, free tăng nhưng tác vụ đọc chậm hơn. Vì sao số free đẹp hơn không chứng minh hiệu năng tốt hơn?

## 19. Gợi ý tự đối chiếu

1. Used = 8.192 - 3.072 = 5.120 MiB. Available/total = 37,5%. Đây là ước tính theo phạm vi hệ thống, không cam kết tác vụ bất kỳ được cấp đủ.
2. Không. Used được suy từ available, còn buff/cache là một góc nhìn tổng hợp khác; chúng không tạo ba nhóm tách biệt. Shared cũng không được cộng thêm tùy ý.
3. Không. Buffers của kernel có định nghĩa riêng; buffer pool của ứng dụng cần đọc qua process/runtime/cgroup phù hợp.
4. Trang dirty cần được ghi theo cơ chế liên quan, không được bỏ như một bản sạch có nguồn đọc lại. Dirty là trạng thái có phần nằm trong các nhóm đã tính, không cộng thêm như RAM độc lập.
5. Chưa; Size là giới hạn, không có nghĩa toàn dung lượng đã cấp vật lý. Dữ liệu tmpfs có ý nghĩa ứng dụng, xóa là thao tác dữ liệu cần phạm vi riêng.
6. RSS P=200, Q=160, tổng 360 MiB. PSS P=140, Q=100, tổng 240 MiB; 240 MiB là số trang riêng biệt trong mô hình giản lược.
7. Không. VSZ là phạm vi địa chỉ ảo, RSS là một góc nhìn resident. Cần đọc mapping/PSS và phần riêng/shared trước khi kết luận.
8. Chưa. Swap đang dùng không đồng nghĩa hoạt động swap mạnh hiện tại; dữ kiện còn không chứng minh thrashing. Swapoff có thể tạo áp lực, không là bước dọn mặc định.
9. Chưa chắc leak. Có bằng chứng pressure cần điều tra; phải xem xu hướng process/cgroup, workload, cache/runtime, giới hạn và log phù hợp.
10. Host và cgroup có phạm vi capacity/limit khác nhau. Service có thể chạm hạn mức riêng hoặc cấp cha dù host còn RAM available.
11. Các trường có quan hệ bao hàm/chồng lấn; SReclaimable nằm trong slab và có thể thuộc KReclaimable. Cộng lại sẽ tính trùng.
12. Không. Tệp có thể đã cached, phần đọc nhỏ, bị làm tròn hoặc có yếu tố khác thay đổi đồng thời. Phép đọc ngắn không chứng minh/cô lập toàn cơ chế cache.
13. Các cột tốc độ của dòng đầu có thể là trung bình từ boot, khác các khoảng tiếp theo. Chưa được dùng như bằng chứng duy nhất của thời điểm vừa quan sát.
14. Không. Nó là tỷ lệ thời gian stall trong cửa sổ liên quan theo PSI, không là phần trăm byte RAM. Cần đọc some/full, xu hướng và workload.
15. Cache bị bỏ phải được dựng lại bằng I/O/CPU khi dùng tiếp. Tăng RAM thật sự trống không tự tăng available hữu ích hoặc giảm độ trễ.

## 20. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Đọc free theo phiên bản và phân biệt used/free/available.
- Giải thích page cache, Buffers, slab, shared memory và phần ứng dụng mà không cộng trùng.
- Phân biệt RSS/PSS/VSZ và giới hạn của việc quy RAM theo PID.
- Nhận ra tmpfs và dữ liệu dirty không là cache bỏ tùy ý.
- Kết hợp số liệu theo thời gian với swap activity, PSI và triệu chứng ứng dụng.
- Ghi đúng phạm vi host/VM/cgroup, không dùng capacity host để phủ nhận limit riêng.
- Thu báo cáo chỉ đọc và nêu phần chưa kiểm chứng.
- Chọn bước điều tra dựa trên bằng chứng, không dọn cache hoặc gây stress để làm đẹp biểu đồ.

Mục tiêu của quản trị bộ nhớ là duy trì workload hoạt động trong ngân sách và độ trễ phù hợp. Con số RAM trống cao tự nó không phải thước đo sức khỏe đầy đủ của Linux.
