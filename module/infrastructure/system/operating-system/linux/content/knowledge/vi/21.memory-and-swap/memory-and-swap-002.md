# Đọc free, vmstat, /proc/meminfo và thông tin bộ nhớ tiến trình

Khi máy Ubuntu phản hồi chậm, một con số “RAM đã dùng” chưa trả lời được nguyên nhân. Cần biết số liệu thuộc toàn hệ thống hay một tiến trình, là dung lượng tại thời điểm đọc hay tốc độ trong một khoảng thời gian, và có quan hệ thế nào với công việc máy đang thực hiện.

Bài này hướng dẫn một phiên quan sát có thể lặp lại trên máy trạm hoặc máy chủ Ubuntu. Bạn sẽ đi từ `free` đến `vmstat`, mở các trường cần thiết trong `/proc/meminfo`, rồi chọn đúng PID để đọc bộ nhớ tiến trình. Kết quả cần đạt là một nhận định có bằng chứng và giới hạn rõ ràng, thay vì kết luận “thiếu RAM” từ một cột riêng lẻ.

## 1. Chọn công cụ theo câu hỏi

| Câu hỏi cần trả lời | Công cụ hoặc nguồn dữ liệu | Sản phẩm quan sát |
| --- | --- | --- |
| Hệ thống nhìn thấy bao nhiêu RAM, còn khả dụng khoảng bao nhiêu? | `free -m` | Một bảng tổng quan tại thời điểm đọc |
| Trong vài giây vừa qua có chuyển trang qua swap không? | `vmstat` với khoảng cách và số mẫu | Chuỗi số liệu theo thời gian |
| Vì sao bảng tổng quan có hình dạng đó? | Các trường chọn lọc trong `/proc/meminfo` | Chi tiết về cache, anonymous memory, slab, swap |
| Tiến trình nào có RSS lớn và cần xem tiếp? | `ps` | Danh sách ứng viên, chưa phải kết luận thủ phạm |
| Tiến trình được chọn có loại bộ nhớ nào, chia sẻ ra sao? | `/proc/PID/status`, `smaps_rollup` | Đối chiếu RSS, PSS và những thành phần liên quan |
| Sự thiếu hụt tài nguyên có làm tác vụ phải chờ? | PSI bộ nhớ nếu được hỗ trợ | Tín hiệu thời gian bị đình trệ để bổ sung chẩn đoán |

Các công cụ không phải những phép đo hoàn toàn độc lập: nhiều thông tin được đọc từ giao diện `/proc`. Giá trị của việc kết hợp chúng nằm ở góc nhìn và độ chi tiết khác nhau. Nếu `free` và `/proc/meminfo` được đọc cách nhau vài giây trên máy đang bận, chênh lệch nhỏ không tự chứng minh có lỗi.

Một trình tự làm việc hữu ích:

```text
Ghi môi trường và thời điểm
          |
          v
free: dung lượng toàn hệ thống
          |
          v
vmstat: diễn biến trong các khoảng đo
          |
          v
meminfo: kiểm tra thành phần liên quan
          |
          v
ps -> PID cụ thể -> status / smaps_rollup
          |
          v
Đối chiếu tải, độ trễ và phạm vi giới hạn
          |
          v
Báo cáo: quan sát -> suy luận -> dữ kiện còn thiếu
```

Không cần chạy mọi lệnh sâu nhất trong mọi sự cố. Chẳng hạn, một ảnh chụp có bộ nhớ khả dụng dồi dào và không có phản ánh về hiệu năng thường chưa cần quét toàn bộ bản đồ bộ nhớ của nhiều tiến trình.

## 2. Chuẩn bị một phiên đo trên Ubuntu

### 2.1. Ghi phiên bản, thời điểm và phạm vi

Chạy trong Bash của Ubuntu hoặc một máy ảo Ubuntu được phép quan sát:

```bash
date -Is
uname -r
free --version
vmstat --version
ps --version
```

Ví dụ trong bài được diễn giải theo cách hiển thị của procps-ng 4.0.4; đây là mốc phiên bản minh họa, không phải yêu cầu mọi bản Ubuntu phải cài đúng phiên bản đó. Hãy dùng kết quả thực tế của `--version` cùng `man free`, `man vmstat`, `man ps` trên máy khi đối chiếu. Cách tính một cột có thể thay đổi giữa các phiên bản.

Trước khi đọc số, ghi một dòng ngữ cảnh, chẳng hạn:

> Đo trong máy ảo Ubuntu; các số RAM là tài nguyên mà kernel khách nhìn thấy. Máy đang phục vụ tải thông thường; chưa thay đổi swap, chưa dừng dịch vụ.

Nếu đang ở container, bổ sung tên phạm vi theo dõi và giới hạn do hệ thống triển khai cung cấp. Không tự coi bảng `free` là ngân sách bộ nhớ riêng của container. Nếu đang SSH vào máy chủ, xác nhận đó là máy cần điều tra trước khi ghi nhận số liệu.

### 2.2. Quy ước đơn vị

| Ký hiệu | Giá trị theo byte | Ví dụ đổi đơn vị |
| --- | --- | --- |
| KiB | 1.024 byte | 524.288 KiB = 512 MiB |
| MiB | 1.048.576 byte | 2.048 MiB = 2 GiB |
| GiB | 1.073.741.824 byte | 8 GiB = 8.192 MiB |

Trong các bảng số, bài dùng dấu chấm thập phân nếu cần để gần với đầu ra khi `LC_ALL=C`. Dấu chấm phân cách hàng nghìn trong phần diễn giải tiếng Việt không phải ký tự để chép vào công thức shell.

`free -m` dùng MiB; `free -h` tiện nhìn nhanh nhưng tự chọn đơn vị và làm tròn. Khi cần tính tỷ lệ hoặc so sánh giữa các mẫu, dùng một đơn vị cố định. Những trường có hậu tố `kB` trong giao diện bộ nhớ `/proc` của Linux thường được hiểu theo 1.024 byte; đừng đổi sang MiB bằng cách chia cho 1.000.

Không bỏ đơn vị khi chuyển đầu ra vào báo cáo. “RSS tăng 200” không cho người đọc biết đó là KiB, MiB hay một tỷ lệ phần trăm.

### 2.3. Phạm vi thực hành

Các lệnh chính trong bài chỉ đọc thông tin và không cần `sudo` để xem bộ nhớ toàn hệ thống hoặc tiến trình của chính bạn. Một số dữ liệu tiến trình khác có thể bị hạn chế bởi quyền, cấu hình kernel hoặc cách gắn `/proc`.

Không cần xóa cache, tắt swap, dừng dịch vụ, thay đổi `sysctl` hoặc cấp phát thật nhiều RAM để tạo số liệu giống ví dụ. Nếu máy đang khỏe và các cột hoạt động swap đều bằng 0, đó là một kết quả hợp lệ để học cách đọc.

Các đầu ra dưới đây là dữ liệu giả định phục vụ tính toán, không phải kết quả đo trên máy của bạn.

## 3. Đọc free để có bức tranh ban đầu

### 3.1. Ba cách hiển thị nên biết

```bash
LC_ALL=C free -h
LC_ALL=C free -m
LC_ALL=C free -w -m
```

Dùng lệnh đầu để nhìn nhanh, lệnh thứ hai để lấy số cùng đơn vị MiB, lệnh thứ ba khi muốn tách `buffers` và `cache`. Theo tài liệu procps-ng 4.0.4, chế độ rộng `-w` tách hai cột này; `buff/cache` ở chế độ thường là tổng của chúng. [Tài liệu free 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/free.1).

Đọc hàng `Mem:` theo mục đích sau:

| Cột | Điều cần nhận biết |
| --- | --- |
| `total` | RAM khả dụng mà kernel báo cáo, không nhất thiết đúng số dung lượng in trên thanh RAM |
| `used` | Đại lượng phụ thuộc cách tính của phiên bản `free` |
| `free` | RAM hiện chưa được dùng |
| `shared` | Góc nhìn liên quan chủ yếu đến tmpfs/shmem |
| `buff/cache` | Bộ đệm và cache được công cụ tổng hợp |
| `available` | Ước lượng RAM có thể dành cho ứng dụng mới mà chưa cần swap |

Với procps-ng 4.0.4, tài liệu định nghĩa `used = total - available`. Vì vậy không diễn giải `used` thành tổng RAM riêng của các ứng dụng. Đây cũng không phải cột đủ để xác định ứng dụng nào đang chiếm bộ nhớ. [Định nghĩa các cột free 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/free.1).

### 3.2. Tính đúng từ một bảng minh họa

Giả sử `free -m` cho:

```text
               total        used        free      shared  buff/cache   available
Mem:           16384       11264         768         512        6144        5120
Swap:           4096         256        3840
```

Các số ở ví dụ này là MiB, được chọn tròn để dễ tính.

Đọc theo ba bước:

1. Hệ thống báo tổng RAM 16.384 MiB, tương đương 16 GiB.
2. Bộ nhớ khả dụng được ước lượng là 5.120 MiB, tương đương 5 GiB.
3. Swap đang có 256 MiB được sử dụng trên tổng 4.096 MiB, nhưng bảng chưa cho biết hiện đang swap nhanh hay chậm.

Các phép tính:

```text
used theo phiên bản minh họa:
16384 - 5120 = 11264 MiB

tỷ lệ RAM khả dụng:
5120 / 16384 × 100 = 31.25%

swap đã dùng:
4096 - 3840 = 256 MiB

tỷ lệ dung lượng swap đã dùng:
256 / 4096 × 100 = 6.25%
```

Không tính:

```text
11264 + 768 + 6144 = 18176 MiB
```

rồi kết luận hệ điều hành đã dùng vượt tổng RAM. Phép cộng đó tự giả định ba cột là những phần tách rời của cùng một chiếc bánh, trong khi `used` ở phiên bản này đã được xây dựng từ `available`. Cũng không cộng thêm cột `shared` vào tổng.

Một mô tả phù hợp cho ảnh chụp là:

> Kernel báo 16 GiB RAM; ước lượng khả dụng 5 GiB, tương đương 31,25%. Swap đang dùng 256 MiB. Cần chuỗi vmstat và thông tin hiệu năng để đánh giá có áp lực bộ nhớ đang diễn ra hay không.

Đó là kết luận đủ với dữ liệu đang có. Không cần gắn nhãn “tốt” hay “xấu” chỉ từ 31,25%; một đợt tải sắp tới có thể cần thêm nhiều RAM, còn máy nhàn rỗi có thể hoạt động ổn với nhiều page cache.

### 3.3. Lấy vài ảnh chụp thay vì nhìn một lần

```bash
LC_ALL=C free -m -s 2 -c 4
```

Lệnh lấy bốn bảng, cách nhau khoảng hai giây. Ghi thời điểm bắt đầu và kết thúc nếu cần gắn với sự kiện ứng dụng:

```bash
date -Is
LC_ALL=C free -m -s 2 -c 4
date -Is
```

Đọc xem `available` có giảm liên tục hay phục hồi sau đợt công việc; xem `Swap: used` có thay đổi. Bốn bảng trong vài giây chỉ phản ánh một cửa sổ ngắn. Nếu sự cố xảy ra mỗi giờ, chuỗi này chưa bao phủ được sự cố đó.

Khi máy không cấu hình swap, hàng `Swap:` có thể toàn số 0. Không chia cho `SwapTotal = 0` để tính phần trăm. Không có swap cũng không đủ để kết luận máy đang thiếu RAM; cần đánh giá tài nguyên và tải trong đúng thời gian.

## 4. Đọc vmstat: phân biệt dung lượng và hoạt động

### 4.1. Chạy có giới hạn số mẫu

```bash
LC_ALL=C vmstat -w -t 1 6
```

Khoảng cách yêu cầu là một giây, tổng cộng sáu báo cáo. Tùy phiên bản, bảng có thể có thêm cột hoặc khác độ rộng; luôn giữ dòng tiêu đề khi lưu số liệu.

Báo cáo đầu thường có các tốc độ và tỷ lệ trung bình từ lúc khởi động; các báo cáo sau phản ánh khoảng đo vừa qua. Riêng thông tin tiến trình và dung lượng bộ nhớ là trạng thái tại thời điểm báo cáo, kể cả ở dòng đầu. Vì vậy không gọi toàn bộ dòng đầu là “số liệu của một giây vừa rồi”. [Cách lấy mẫu của vmstat 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/vmstat.8).

Khi công cụ hỗ trợ, có thể bỏ báo cáo đầu:

```bash
LC_ALL=C vmstat -y -w -t 1 5
```

Nếu `-y` không được hỗ trợ, dùng lệnh trước và ghi rõ dòng nào là báo cáo đầu. Không thay thế bằng một lần gọi `vmstat` không có khoảng cách rồi xem đó là hiện trạng hoạt động mới nhất.

### 4.2. Đọc theo nhóm, giữ nguyên đơn vị

Với cách chạy mặc định của phiên bản minh họa:

| Nhóm | Cột quan trọng | Cách dùng khi điều tra bộ nhớ |
| --- | --- | --- |
| Tiến trình | `r`, `b` | Xem tác vụ chờ CPU hoặc chờ I/O để có thêm ngữ cảnh |
| Dung lượng | `swpd`, `free`, `buff`, `cache` | Đọc theo KiB, không phải tốc độ |
| Swap | `si`, `so` | Đọc theo KiB/s trong các khoảng lấy mẫu sau dòng đầu |
| I/O khối | `bi`, `bo` | Hoạt động đọc/ghi khối, không đồng nhất với swap |
| CPU | `us`, `sy`, `id`, `wa`, `st` | Xem bối cảnh CPU và chờ I/O, không dùng một cột để quy tội swap |

Đơn vị là một phần của phép đo. Mã nguồn procps-ng 4.0.4 chuyển bộ đếm trang swap thành lượng dữ liệu để tính tốc độ; `bi/bo` đi theo bộ đếm riêng. Nếu thay tùy chọn đơn vị hoặc dùng phiên bản khác, phải kiểm tra lại cách hiển thị thay vì mang nhãn của ví dụ sang máy đó. Bài giữ cách chạy mặc định để tránh sự nhập nhằng này. [Mã nguồn vmstat 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/src/vmstat.c).

`si` là dữ liệu được đưa từ swap trở lại RAM; `so` là dữ liệu được đưa ra swap. `swpd` là lượng swap đang được dùng. Đây là khác biệt giữa một lượng tồn tại và một luồng hoạt động.

### 4.3. Ví dụ: có swap đã dùng nhưng chưa thấy hoạt động swap

Đoạn sau chỉ giữ một số cột từ các khoảng đo sau dòng đầu; không phải bảng đầy đủ:

```text
khoảng       swpd(KiB)  free(KiB)  si(KiB/s)  so(KiB/s)
1               262144     786432          0          0
2               262144     790528          0          0
3               262144     778240          0          0
```

`swpd = 262144 KiB = 256 MiB` phù hợp về độ lớn với bảng `free` ở ví dụ trước nếu hai phép đo diễn ra gần nhau trong cùng hệ thống. Những khoảng này không cho thấy chuyển dữ liệu qua swap ở độ phân giải hiển thị.

Không suy ra rằng swap chưa từng hoạt động, cũng không suy ra mọi tiến trình đều chạy nhanh. Dữ liệu chỉ hỗ trợ nhận định về cửa sổ đã đo. Những trang đã được chuyển ra trước đó có thể vẫn ở swap mà không tạo tốc độ `si/so` đáng kể ngay bây giờ.

### 4.4. Ví dụ: đọc một đợt hoạt động swap

Dữ liệu độc lập với ví dụ trước:

```text
khoảng       swpd(KiB)  free(KiB)  si(KiB/s)  so(KiB/s)
1               524288     184320       1024       4096
2               540672     163840       2048       6144
3               557056     155648       4096       8192
```

Có hoạt động cả hai chiều trong các khoảng đo. Để đánh giá mức độ, cần đặt cạnh `MemAvailable`, thời gian chờ do bộ nhớ và độ trễ ứng dụng trong cùng thời gian.

Không lấy `so - si` của một dòng để bắt buộc bằng thay đổi `swpd` giữa hai dòng. Các bộ đếm mô tả những khía cạnh khác nhau của quản lý trang; hệ thống còn có cấp phát, giải phóng và thời điểm đọc riêng. Không cần ép chúng thành một phương trình kế toán đơn giản.

Cũng không dùng `bo` lớn để khẳng định “đang swap ra nhiều”: hoạt động ghi tệp bình thường có thể làm `bo` tăng. Tương tự, `wa` là ngữ cảnh chờ I/O, không định danh được thiết bị hay tệp swap gây chờ.

### 4.5. Đọc số 0 và giới hạn lấy mẫu

Một tốc độ hiển thị là 0 có thể có nghĩa không phát sinh hoạt động, hoặc hoạt động quá nhỏ so với độ phân giải và cách làm tròn. Khoảng lấy mẫu cũng có thể bỏ lỡ một đợt ngắn nằm ngoài cửa sổ đo.

Nếu sự cố chỉ xuất hiện lúc triển khai, cần thu thập số liệu qua thời điểm triển khai. Nếu chỉ đo khi người dùng đã ngừng công việc, chuỗi toàn số 0 không bác bỏ được phản ánh trước đó.

Giữ nhịp đo vừa đủ cho câu hỏi. Không quét sâu bộ nhớ hàng trăm tiến trình mỗi giây chỉ vì muốn bảng cập nhật nhanh.

## 5. Mở /proc/meminfo khi cần giải thích thành phần

### 5.1. Lọc theo tên trường, không theo số dòng

Có thể xem toàn bộ tệp:

```bash
cat /proc/meminfo
```

Khi ghi nhận sự cố, một danh sách chọn lọc dễ đối chiếu hơn:

```bash
awk '
/^(MemTotal|MemFree|MemAvailable|Buffers|Cached|SwapCached|SwapTotal|SwapFree|AnonPages|Shmem|Slab|SReclaimable|SUnreclaim|KReclaimable|Dirty|Writeback|KernelStack|PageTables):/ {
    print
}' /proc/meminfo
```

Biểu thức chọn đúng tên trước dấu hai chấm. Không dùng “lấy dòng thứ 7” vì số lượng và vị trí trường có thể khác theo kernel. Nếu một trường không xuất hiện, ghi là không được quan sát trên máy đó; không tự gán giá trị 0.

`/proc/meminfo` là giao diện trạng thái do kernel tạo ra. Bạn không mở nó bằng trình soạn thảo để sửa con số, và không chuyển hướng đầu ra vào chính tệp này.

### 5.2. Các nhóm nên nhìn cùng nhau

| Nhóm | Trường | Ý nghĩa ngắn |
| --- | --- | --- |
| Dung lượng | `MemTotal`, `MemFree`, `MemAvailable` | Tổng, trống và ước lượng khả dụng |
| Swap | `SwapTotal`, `SwapFree`, `SwapCached` | Dung lượng swap và trang có bản sao ở swap |
| Bộ nhớ người dùng | `AnonPages`, `Shmem` | Anonymous memory và bộ nhớ shmem/tmpfs |
| Cache và ghi trả | `Cached`, `Buffers`, `Dirty`, `Writeback` | Những góc nhìn liên quan lưu trữ |
| Nhân | `Slab`, `SReclaimable`, `SUnreclaim`, `KReclaimable` | Bộ nhớ cấu trúc nhân và khả năng thu hồi |
| Chi phí quản lý | `KernelStack`, `PageTables` | Stack nhân, bảng trang |

`Dirty` chỉ phần đang chờ ghi trả; `Writeback` chỉ phần đang được ghi trả. `SReclaimable` và `SUnreclaim` là các phần của `Slab`; `KReclaimable` bao gồm `SReclaimable`. Các trường này không phải các hạng mục để cộng tất cả lại thành RAM đã dùng. [Mô tả proc_meminfo](https://man7.org/linux/man-pages/man5/proc_meminfo.5.html).

`MemAvailable` là ước lượng có xét đến khả năng thu hồi và nhu cầu vận hành của hệ thống. `Cached` còn có liên quan đến tmpfs/shmem; vì vậy không xem toàn bộ số `Cached` là dữ liệu tệp trên đĩa có thể vứt bỏ ngay. [Tài liệu kernel về meminfo](https://docs.kernel.org/filesystems/proc.html#meminfo).

### 5.3. Từ dữ liệu gốc đến phép tính có đơn vị

Một bộ số giả định:

```text
MemTotal:       16777216 kB
MemFree:          786432 kB
MemAvailable:    5242880 kB
Buffers:          131072 kB
Cached:          5636096 kB
SReclaimable:     524288 kB
SwapTotal:       4194304 kB
SwapFree:        3932160 kB
```

Đây là phần trích để tính toán, không phải toàn bộ danh mục bộ nhớ của máy.

Đổi đơn vị:

```text
MemAvailable = 5242880 / 1024 = 5120 MiB
SwapUsed     = (4194304 - 3932160) / 1024 = 256 MiB
```

Nếu đối chiếu cách tổng hợp cache của `free` trong phiên bản minh họa:

```text
Buffers + Cached + SReclaimable
= 131072 + 5636096 + 524288
= 6291456 KiB
= 6144 MiB
```

Phép tính giải thích được cột `buff/cache` của bảng mẫu. Nó không tạo ra một công thức mới để thay thế `MemAvailable`.

Có thể tính các giá trị cần báo cáo ngay từ một lần đọc:

```bash
LC_ALL=C awk '
$1 == "MemTotal:"     { total = $2 }
$1 == "MemAvailable:" { available = $2; have_available = 1 }
$1 == "SwapTotal:"    { swap_total = $2; have_swap_total = 1 }
$1 == "SwapFree:"     { swap_free = $2; have_swap_free = 1 }
END {
    if (total > 0 && have_available) {
        printf "MemAvailable: %.1f MiB (%.2f%% of MemTotal)\n",
               available / 1024, 100 * available / total
    } else {
        print "MemAvailable ratio: unavailable in this read"
    }
    if (have_swap_total && have_swap_free) {
        printf "SwapUsed: %.1f MiB\n", (swap_total - swap_free) / 1024
        if (swap_total > 0)
            printf "SwapUsed ratio: %.2f%%\n",
                   100 * (swap_total - swap_free) / swap_total
        else
            print "SwapUsed ratio: not applicable (SwapTotal=0)"
    } else {
        print "SwapUsed: unavailable in this read"
    }
}' /proc/meminfo
```

Đoạn lệnh có kiểm tra sự hiện diện của trường và mẫu số trước khi tính tỷ lệ. Kết quả là dung lượng tại thời điểm đọc, không phải tốc độ swap.

### 5.4. Kiểm tra một quan hệ mà không biến nó thành tổng toàn hệ thống

Giả sử có:

```text
Slab:              786432 kB
SReclaimable:      524288 kB
SUnreclaim:        262144 kB
KReclaimable:      589824 kB
```

Ta thấy:

```text
524288 + 262144 = 786432 KiB
```

Quan hệ này giúp đọc thành phần `Slab`. Không cộng tiếp `Slab + SReclaimable + SUnreclaim`: như vậy sẽ đếm lặp. Cũng không cộng `KReclaimable + SReclaimable` rồi gọi đó là toàn bộ bộ nhớ nhân có thể thu hồi.

Nếu `SUnreclaim` tăng rõ qua nhiều mẫu, đó là đầu mối để điều tra bộ nhớ nhân; danh sách RSS của ứng dụng chưa chắc giải thích được. Nếu `AnonPages` tăng trong khi một nhóm tiến trình có RSS/PSS tăng, đó là một hướng đối chiếu khác. Trong cả hai trường hợp, cần so sánh cùng khoảng thời gian và cùng tải; không suy ra quan hệ nhân quả chỉ vì hai giá trị cùng tăng.

## 6. Dùng ps để chọn tiến trình cần xem tiếp

### 6.1. Xem RSS lớn trước, giữ danh tính rõ ràng

```bash
LC_ALL=C ps -eo pid,ppid,user,stat,etimes,rss,vsz,pmem,comm --sort=-rss |
    head -n 13
```

Lệnh hiển thị tiêu đề và tối đa 12 dòng tiến trình có RSS lớn nhất trong phạm vi mà `ps` nhìn thấy. `etimes` giúp biết tuổi tiến trình theo giây. `comm` cho tên lệnh ngắn; nó tránh đưa toàn bộ đối số dòng lệnh vào bản ghi học tập.

Không đọc “dòng đầu” thành “tiến trình gây lỗi”. Một cơ sở dữ liệu có RSS lớn có thể đang sử dụng bộ nhớ đúng thiết kế. Danh sách này chỉ giúp chọn đối tượng để hỏi tiếp: tiến trình thuộc dịch vụ nào, có tăng khác thường không, tải của nó đang ra sao?

Bốn trường cần phân biệt:

| Trường | Câu hỏi mà nó hỗ trợ |
| --- | --- |
| `PID` | Đang xem tiến trình nào tại thời điểm này? |
| `RSS` | Bao nhiêu bộ nhớ resident được hạch toán cho tiến trình? |
| `VSZ` | Không gian địa chỉ ảo của tiến trình lớn đến đâu? |
| `%MEM` | RSS tương ứng bao nhiêu phần trăm bộ nhớ vật lý mà công cụ dùng làm mẫu số? |

RSS và VSZ của `ps` được báo theo KiB trên procps-ng trong phạm vi bài; `%MEM` được xây dựng từ RSS. Các trường này không đại diện cho tổng mọi chi phí mà kernel chịu cho tiến trình. [Tài liệu ps 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/ps.1).

Không dùng tổng `%MEM` làm một phép kiểm kê RAM độc nhất. Nhiều tiến trình có thể ánh xạ chung những trang bộ nhớ.

### 6.2. Phân tích một dòng minh họa

Giả sử một tiến trình trên hệ thống 16 GiB có:

```text
    PID    PPID USER     STAT ELAPSED    RSS     VSZ %MEM COMMAND
   4821       1 app      Sl      3600 327680 1572864  2.0 example-api
```

Đổi sang MiB:

```text
RSS = 327680 / 1024 = 320 MiB
VSZ = 1572864 / 1024 = 1536 MiB

RSS / MemTotal × 100
= 327680 / 16777216 × 100
= 1.953125%
```

`%MEM` hiển thị một chữ số thập phân nên gần 2,0%. Khoảng chênh giữa VSZ và RSS không phải “1.216 MiB đang nằm trên swap”. Không gian địa chỉ ảo có thể gồm các ánh xạ, vùng đặt trước và trang chưa resident vì nhiều lý do.

Tương tự, RSS 320 MiB không nói toàn bộ 320 MiB là bộ nhớ riêng. Phần chi tiết chia sẻ cần nguồn phù hợp hơn.

### 6.3. Chọn một PID để thực hành

Để bắt đầu bằng tiến trình do chính bạn sở hữu, trong Bash tương tác:

```bash
target_pid=$$
LC_ALL=C ps -p "$target_pid" -o pid,ppid,user,lstart,etimes,rss,vsz,pmem,comm
```

`$$` là PID shell Bash hiện tại trong tình huống này. Gán vào `target_pid` giữ đối tượng ổn định khi các lệnh quan sát tiếp theo chạy thành tiến trình riêng.

Nếu cần một dịch vụ thực tế, thay giá trị bằng PID đã xác định trong danh sách và kiểm tra lại tên, chủ sở hữu, thời điểm khởi chạy. Không chép PID 4821 của bảng giả định rồi coi đó là tiến trình mẫu trên máy bạn.

Một tên ứng dụng có thể có nhiều PID. Nếu chỉ đo một worker của ứng dụng nhiều tiến trình, kết luận phải ghi rõ là kết quả của worker đó; không gọi nó là dung lượng toàn dịch vụ.

## 7. Đọc /proc/PID/status để tách loại bộ nhớ

### 7.1. Lọc các trường liên quan

Sau khi đã gán `target_pid` hợp lệ:

```bash
awk '
/^(Name|State|Pid|PPid|Threads|VmPeak|VmSize|VmHWM|VmRSS|RssAnon|RssFile|RssShmem|VmSwap):/ {
    print
}' "/proc/$target_pid/status"
```

Ý nghĩa cần giữ:

- `VmSize`: kích thước không gian địa chỉ ảo; `VmPeak` là đỉnh của đại lượng này.
- `VmRSS`: bộ nhớ resident; `VmHWM` là đỉnh RSS.
- `RssAnon`, `RssFile`, `RssShmem`: ba thành phần của RSS theo loại trang.
- `VmSwap`: phần anonymous private đã ra swap; không bao gồm mọi bộ nhớ shmem ở swap.

Các số RSS trong `status` có giới hạn độ chính xác do cơ chế hạch toán. Khi cần chi tiết hơn, dùng `smaps` hoặc `smaps_rollup` cho đúng tiến trình được chọn. [Mô tả proc_pid_status](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html).

Tên ngắn và PID giúp đối chiếu, nhưng một PID có thể được tái sử dụng sau khi tiến trình cũ kết thúc. Ghi thêm thời điểm khởi chạy từ `ps` trước và sau phiên lấy mẫu.

### 7.2. Bộ số minh họa và những gì tính được

```text
Name:   example-api
Pid:    4821
PPid:   1
VmPeak:         2097152 kB
VmSize:         1572864 kB
VmHWM:           393216 kB
VmRSS:           327680 kB
RssAnon:         262144 kB
RssFile:          57344 kB
RssShmem:          8192 kB
VmSwap:           65536 kB
Threads:        8
```

Trong bộ số giả định này:

```text
RssAnon + RssFile + RssShmem
= 262144 + 57344 + 8192
= 327680 KiB
= 320 MiB
```

RSS hiện tại là 320 MiB, thấp hơn đỉnh RSS 384 MiB:

```text
VmHWM = 393216 / 1024 = 384 MiB
```

`VmSwap` là 64 MiB cho phạm vi được trường này hạch toán. Không gọi đó là tất cả swap có liên quan tới ứng dụng, và không lấy `VmSize - VmRSS` để thay thế nó.

`VmHWM` cao hơn RSS hiện tại cho thấy tiến trình từng đạt mức resident cao hơn trong vòng đời hiện tại; nó không tự chứng minh từng có thiếu RAM hay rò rỉ. Đỉnh còn lại sau khi một giai đoạn tải đã kết thúc là điều có thể quan sát mà không mâu thuẫn.

Nếu phép đọc `ps` và `status` không trùng tuyệt đối, hãy kiểm tra thời điểm, đơn vị và danh tính tiến trình trước. Chênh lệch nhỏ trên tiến trình đang chạy không phải lý do để tự sửa dữ liệu đo cho khớp.

### 7.3. Phân biệt thiếu quyền, mất tiến trình và giá trị 0

| Kết quả khi đọc | Cách xử lý |
| --- | --- |
| Có trường với giá trị 0 | Ghi giá trị 0 trong đúng phạm vi trường đó |
| Không có trường cần tìm | Ghi không có trường trên môi trường này |
| `Permission denied` | Ghi không đủ quyền đọc, không đổi thành 0 |
| `No such file or directory` | Kiểm tra tiến trình đã kết thúc hay PID đang nhìn thấy thuộc namespace khác |
| Tên hoặc thời điểm bắt đầu thay đổi giữa các mẫu | Tách chuỗi đo; không nối thành một tiến trình liên tục |

Không cần nâng quyền chỉ để hoàn thành bài thực hành: chọn shell của chính mình hoặc dùng dữ liệu giả định nếu môi trường hạn chế. Trong công việc vận hành, truy cập sâu tiến trình khác cần theo quyền đã được giao.

## 8. Dùng smaps_rollup khi RSS chưa đủ

### 8.1. Vì sao có PSS?

RSS của mỗi tiến trình có thể tính cùng một trang dùng chung. PSS phân chia phần trang chia sẻ theo mức chia sẻ để giúp diễn giải đóng góp resident của một tiến trình. `smaps_rollup` tổng hợp các mapping thành một mục, thuận tiện hơn khi chỉ cần tổng. Việc đọc có thể bị hạn chế bởi quyền và cấu hình kernel. [Mô tả smaps và smaps_rollup](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html).

Mô hình đơn giản sau chỉ xét những trang RAM được nêu, không có swap hay chi phí kernel:

| Thành phần | Tiến trình A | Tiến trình B |
| --- | ---: | ---: |
| Bộ nhớ riêng | 64 MiB | 32 MiB |
| Ánh xạ cùng một vùng resident 96 MiB | 96 MiB | 96 MiB |
| RSS | 160 MiB | 128 MiB |
| PSS | 64 + 96/2 = 112 MiB | 32 + 96/2 = 80 MiB |

Tổng RSS là 288 MiB. Lượng trang vật lý độc nhất trong mô hình là:

```text
64 + 32 + 96 = 192 MiB
```

Tổng PSS cũng là 192 MiB trong mô hình này. Từ đó thấy vì sao cộng RSS của các PID không phải phép kiểm kê RAM độc nhất.

Đây là mô hình lý tưởng để hiểu cách phân chia. Trên máy thật, số liệu được đọc ở các thời điểm khác nhau, có làm tròn và có nhiều loại bộ nhớ; không dùng ví dụ để hứa rằng tổng PSS luôn bằng cột `used` của `free`.

### 8.2. Lấy một bản tổng hợp cho PID đã chọn

```bash
if [ -r "/proc/$target_pid/smaps_rollup" ]; then
    awk '
    /^(Rss|Pss|Shared_Clean|Shared_Dirty|Private_Clean|Private_Dirty|Swap|SwapPss):/ {
        print
    }' "/proc/$target_pid/smaps_rollup"
else
    printf '%s\n' 'smaps_rollup không đọc được; kiểm tra quyền, PID và hỗ trợ kernel.'
fi
```

Kiểm tra `-r` giúp có thông báo dễ hiểu; tiến trình vẫn có thể kết thúc giữa lúc kiểm tra và lúc đọc. Lỗi sau đó phải được giữ trong ghi nhận, không chuyển thành số 0.

Ví dụ giả định:

```text
Rss:              327680 kB
Pss:              294912 kB
Shared_Clean:      65536 kB
Shared_Dirty:          0 kB
Private_Clean:     16384 kB
Private_Dirty:    245760 kB
Swap:              65536 kB
SwapPss:           65536 kB
```

Các phép đổi:

```text
Rss = 320 MiB
Pss = 288 MiB
Private_Clean + Private_Dirty = 256 MiB
Shared_Clean + Shared_Dirty = 64 MiB
```

Bộ số được dựng với phần riêng 256 MiB và vùng chia sẻ resident 64 MiB được chia đôi trong PSS. Không cộng `Rss + Pss`, cũng không cộng PSS thêm vào tổng private/shared: chúng là các cách nhìn có phần chồng lấp.

Không dùng `Shared_Dirty` làm tên khác của toàn bộ `Dirty` trong `/proc/meminfo`. Một bên thuộc cách phân loại trang của các mapping tiến trình; bên kia thuộc tổng quan hệ thống và ngữ cảnh ghi trả.

### 8.3. Nếu chỉ có smaps

Nếu `smaps_rollup` không tồn tại nhưng `smaps` đọc được, có thể cộng đúng các nhãn cần thiết của một PID:

```bash
LC_ALL=C awk '
$1 == "Rss:"           { rss += $2; have_rss = 1 }
$1 == "Pss:"           { pss += $2; have_pss = 1 }
$1 == "Private_Clean:" { private_clean += $2 }
$1 == "Private_Dirty:" { private_dirty += $2 }
END {
    if (have_rss && have_pss) {
        printf "Rss: %.1f MiB\n", rss / 1024
        printf "Pss: %.1f MiB\n", pss / 1024
        printf "Private_Clean + Private_Dirty: %.1f MiB\n",
               (private_clean + private_dirty) / 1024
    } else {
        print "Required fields not observed"
    }
}' "/proc/$target_pid/smaps"
```

Các nhãn được so sánh chính xác; `Pss_Anon:` nếu xuất hiện không bị cộng thêm vào `Pss:`.

Không chạy lệnh này với wildcard cho tất cả PID mỗi giây. Đọc chi tiết mapping có chi phí, và một bản chụp toàn hệ thống như vậy cũng không bảo đảm đồng thời. Trước hết hãy thu hẹp về một vài PID có lý do điều tra.

Cộng các trường private được chọn giúp hiểu dữ liệu thường gặp nhưng không bao quát mọi loại trang đặc biệt, ví dụ những hạch toán riêng liên quan hugetlb. Nếu ứng dụng dùng huge pages tường minh hoặc cấu hình bộ nhớ đặc thù, cần mở rộng phạm vi đo và đọc tài liệu tương ứng.

## 9. Bổ sung bằng chứng về thời gian chờ và phạm vi

### 9.1. PSI giúp trả lời một câu hỏi khác

Nếu máy có giao diện PSI:

```bash
if [ -r /proc/pressure/memory ]; then
    cat /proc/pressure/memory
else
    printf '%s\n' 'Không quan sát được PSI bộ nhớ trên môi trường này.'
fi
```

Ví dụ giả định:

```text
some avg10=4.20 avg60=1.10 avg300=0.30 total=6500000
full avg10=0.80 avg60=0.20 avg300=0.05 total=1200000
```

Các giá trị `avg10`, `avg60`, `avg300` là tỷ lệ thời gian bị đình trệ theo các cửa sổ tương ứng; chúng không phải tỷ lệ RAM đã dùng. `some` liên quan đến thời gian có tác vụ bị đình trệ vì bộ nhớ; `full` liên quan đến lúc tất cả tác vụ không nhàn rỗi cùng bị đình trệ. `total` là thời gian tích lũy theo microsecond. [Tài liệu PSI của kernel](https://docs.kernel.org/accounting/psi.html).

Một mẫu `some avg10=4.20` không có nghĩa máy chỉ dùng 4,2% RAM. Nếu dữ liệu cho thấy khả dụng giảm, swap hoạt động và thời gian đình trệ tăng cùng lúc ứng dụng chậm, hướng điều tra bộ nhớ có nhiều bằng chứng hơn so với chỉ nhìn `free`.

PSI không bắt buộc phải xuất hiện trên mọi môi trường. Nếu không đọc được, vẫn có thể làm các bước chính và ghi rõ thiếu nguồn bằng chứng này.

### 9.2. Số liệu toàn hệ thống không thay cho giới hạn dịch vụ

Kiểm tra tiến trình đang được gắn vào cgroup nào:

```bash
cat "/proc/$target_pid/cgroup"
```

Chỉ đọc đường dẫn này chưa đủ để biết toàn bộ giới hạn hữu hiệu. Với cgroup v2, người quản trị có thể đối chiếu các tệp của đúng cgroup và các cấp cha: `memory.current`, `memory.max`, `memory.high`, `memory.events`; swap có hạch toán riêng như `memory.swap.current`. Các lượng bộ nhớ dùng byte; giá trị `max` không phải một số byte. [Giao diện memory controller của cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory).

Ví dụ độc lập: máy chủ còn 8 GiB khả dụng nhưng dịch vụ bị giới hạn 1 GiB ở cgroup. Dịch vụ vẫn có thể gặp giới hạn riêng trước khi toàn máy hết RAM. Vì vậy câu “free còn nhiều nên dịch vụ không thể thiếu bộ nhớ” vượt quá bằng chứng.

Ngược lại, không lấy RSS một worker làm giá trị thay thế cho `memory.current` của cả cgroup. Cgroup có thể chứa nhiều tiến trình, tiến trình con và các thành phần được hạch toán khác.

Trong container hoặc khi dùng cgroup namespace, không ghép máy móc đường dẫn đọc được với một đường dẫn mount đoán sẵn. Xác định đúng môi trường và vị trí controller thông qua công cụ triển khai hoặc người quản trị. Bài thực hành chính không yêu cầu sửa hoặc tạo cgroup.

## 10. Quy trình quan sát ngắn, có thể lặp lại

Mục đích của quy trình là có đủ dữ liệu để mô tả hiện tượng trước khi quyết định can thiệp.

### Bước 1 — Ghi bối cảnh

Ghi các thông tin:

- Đang đo trên host, máy ảo hay bên trong container.
- Kernel, phiên bản procps, thời điểm đo và múi giờ.
- Triệu chứng: lệnh tương tác chậm, độ trễ dịch vụ tăng, tác vụ bị kết thúc hay chỉ thấy chỉ số cao.
- Tải thực tế đang chạy; có thay đổi gần đây như triển khai, mở thêm worker, nhập dữ liệu hay không.

Không cần thu thập các biến môi trường, nội dung bộ nhớ tiến trình hay toàn bộ đối số có thể chứa bí mật để hoàn thành quy trình này.

### Bước 2 — Lấy tổng quan

```bash
date -Is
LC_ALL=C free -m
```

Ghi `MemTotal`, `available`, dung lượng swap đã dùng và đơn vị. Chỉ ra đây là ảnh chụp tại thời điểm nào.

### Bước 3 — Quan sát hoạt động trong một cửa sổ ngắn

```bash
LC_ALL=C vmstat -w -t 1 6
```

Tách dòng đầu khỏi các khoảng đo tiếp theo khi phân tích tốc độ. Ghi các khoảng có `si/so` khác 0, những thay đổi đáng chú ý và bối cảnh `r/b/wa`. Không bỏ dòng tiêu đề khi sao chép.

Nếu triệu chứng không xảy ra trong sáu báo cáo, ghi “chưa quan sát được trong cửa sổ này”. Không đổi câu đó thành “không có sự cố”.

### Bước 4 — Lọc thành phần liên quan

```bash
awk '
/^(MemTotal|MemAvailable|AnonPages|Cached|Shmem|Slab|SReclaimable|SUnreclaim|Dirty|Writeback|SwapTotal|SwapFree):/ {
    print
}' /proc/meminfo
```

Chọn câu hỏi cụ thể: lượng anonymous có tăng không, slab có chiếm phần đáng chú ý không, dữ liệu đang chờ ghi trả có nhiều không? Không cố tìm một phép cộng bao phủ hết RAM từ danh sách trích này.

### Bước 5 — Chọn và xác nhận tiến trình

```bash
LC_ALL=C ps -eo pid,ppid,user,etimes,rss,vsz,pmem,comm --sort=-rss |
    head -n 13
```

Sau đó đặt `target_pid` về PID cần xem. Trong thực hành cơ bản, dùng shell hiện tại:

```bash
target_pid=$$
LC_ALL=C ps -p "$target_pid" -o pid,ppid,user,lstart,rss,vsz,comm
```

Đọc `status` và một lần `smaps_rollup` bằng lệnh ở các phần trước. Nếu không có quyền, ghi tình trạng đó và dừng việc đọc sâu tại đây.

### Bước 6 — Lấy vài mẫu của cùng tiến trình

Ví dụ trong một Bash tương tác, sau khi đã chọn `target_pid`:

```bash
for sample_no in 1 2 3; do
    date -Is
    LC_ALL=C free -m
    LC_ALL=C ps -p "$target_pid" -o pid,lstart,rss,vsz,pmem,comm
    if [ -r "/proc/$target_pid/status" ]; then
        awk '
        /^(Name|Pid|VmRSS|RssAnon|RssFile|RssShmem|VmSwap):/ {
            print
        }' "/proc/$target_pid/status"
    else
        printf '%s\n' 'Không đọc được status của PID đã chọn.'
    fi
    if [ "$sample_no" -lt 3 ]; then
        sleep 2
    fi
done
```

Lệnh không tạo tải bộ nhớ để ép ra hiện tượng. Các mẫu được đọc tuần tự, không phải một giao dịch chụp đồng thời toàn hệ thống. Nếu PID biến mất hoặc thời điểm bắt đầu thay đổi, dừng nối chuỗi và xác định lại đối tượng.

Bốn giây giữa mẫu đầu và cuối không đủ để xác nhận rò rỉ bộ nhớ. Cửa sổ này chỉ giúp làm quen thao tác, đơn vị và cách gắn danh tính tiến trình với số liệu.

### Bước 7 — Viết kết luận có mức độ

Dùng ba lớp:

```text
Quan sát:
Trong khoảng ..., MemAvailable ..., vmstat si/so ...,
PID ... có RSS/PSS ..., tải ứng dụng ...

Nhận định:
Dữ liệu phù hợp với ..., hoặc chưa cho thấy ... trong cửa sổ đo.

Còn thiếu:
Chưa bao phủ thời điểm ..., chưa có dữ liệu ..., chưa kiểm tra giới hạn ...
```

Nếu cần chuyển cho người khác, bản ghi phải giúp họ tái hiện cùng phạm vi và biết đâu là giả thuyết. Một bảng số thiếu thời điểm hoặc đơn vị thường không đủ để so sánh.

## 11. Ba tình huống độc lập để luyện suy luận

Các tình huống dưới đây không thuộc cùng một máy hay cùng một diễn biến. Không cộng dung lượng giữa các tình huống.

### Tình huống A — Free thấp, nhưng chưa có bằng chứng áp lực

Dữ kiện:

| Chỉ số | Giá trị |
| --- | ---: |
| Tổng RAM | 8.192 MiB |
| RAM trống | 256 MiB |
| RAM khả dụng | 4.096 MiB |
| `buff/cache` | 5.120 MiB |
| Swap đã dùng | 128 MiB |
| `si/so` ở năm khoảng đo hiện tại | Đều hiển thị 0 KiB/s |
| PSI memory trong cửa sổ quan sát | Không ghi nhận mức đình trệ đáng kể |
| Độ trễ ứng dụng | Ổn định so với thời điểm tham chiếu |

Câu “RAM trống chỉ còn 256 MiB” là đúng nhưng chưa đủ để kết luận thiếu RAM. Dữ kiện cho thấy ước lượng khả dụng là 50% tổng RAM và chưa thấy hoạt động swap đáng kể trong các khoảng đo.

Báo cáo phù hợp:

> Trong cửa sổ đã đo, chưa có bằng chứng rõ về áp lực bộ nhớ đang ảnh hưởng ứng dụng. Cache chiếm dung lượng đáng kể; cần giữ số liệu theo thời gian nếu triệu chứng tái diễn.

Không cần xóa cache để chứng minh máy khỏe. Xóa cache sẽ đổi điều kiện quan sát và có thể tạo thêm I/O sau đó.

### Tình huống B — Nhiều bằng chứng cùng hướng về áp lực bộ nhớ

Dữ kiện của một máy khác:

| Chỉ số | Giá trị |
| --- | ---: |
| Tổng RAM | 8.192 MiB |
| RAM khả dụng trong các mẫu liên tiếp | 384 → 320 → 256 MiB |
| Swap đã dùng trong khoảng 10 giây | 768 → 1.024 MiB |
| `si/so` | Nhiều khoảng có hoạt động cả hai chiều |
| PSI memory | `some` và `full` tăng so với giai đoạn tham chiếu |
| Độ trễ p95 ứng dụng | Từ khoảng 250 ms lên khoảng 1.800 ms |
| Bối cảnh | Số tác vụ đồng thời vừa tăng |

Tỷ lệ khả dụng ở mẫu cuối:

```text
256 / 8192 × 100 = 3.125%
```

Khác tình huống A, ở đây có cả xu hướng dung lượng, hoạt động swap, thời gian đình trệ và thay đổi hiệu năng. Hướng điều tra bộ nhớ có cơ sở.

Tuy vậy, dữ liệu chưa chỉ ra PID nào gây tăng và chưa chứng minh swap là nguyên nhân duy nhất. Bước tiếp theo là đối chiếu thành phần trong `meminfo`, các PID/dịch vụ và thời điểm tăng tải, đồng thời giữ đúng cửa sổ đo.

Không chọn một tiến trình RSS lớn rồi dừng nó ngay để “thử”. Bài này dừng ở nhận định và hướng thu thập bằng chứng; hành động vận hành cần hiểu vai trò dịch vụ và mục tiêu khắc phục.

### Tình huống C — RSS tăng không đồng nghĩa rò rỉ

Một PID có cùng thời điểm bắt đầu trong cả ba lần đo:

| Giai đoạn | Tải đang quan sát | RSS | PSS |
| --- | --- | ---: | ---: |
| Trước công việc | Ít yêu cầu | 256 MiB | 224 MiB |
| Trong công việc | Xử lý lô lớn | 768 MiB | 704 MiB |
| Sau công việc 20 phút | Tải trở về mức thấp | 384 MiB | 352 MiB |

RSS và PSS tăng mạnh trong giai đoạn công việc và giảm sau đó. Từ các số này, không kết luận đã có rò rỉ hoặc chắc chắn không có rò rỉ. Ứng dụng có thể giữ vùng nhớ hoặc cache sau khi xử lý; dữ liệu ba điểm chưa giải thích được cơ chế bên trong.

Một hướng đo tiếp có ích là theo dõi nhiều chu kỳ với khối lượng công việc tương đương, giữ nguyên định danh tiến trình và đối chiếu thành phần private/anonymous. Ghi rõ “sau công việc” không đồng nghĩa mọi cấu trúc ứng dụng đã quay về trạng thái ban đầu.

Nếu PID bị khởi động lại giữa các mẫu, không so sánh đỉnh `VmHWM` của tiến trình mới như thể nó nối tiếp lịch sử cũ.

## 12. Những lỗi diễn giải cần tránh

| Cách đọc dễ sai | Điều cần thay đổi trong nhận định |
| --- | --- |
| `free` thấp nghĩa là sắp hết RAM | Xem `available`, hoạt động, đình trệ và tải |
| `used` là tổng RAM riêng của ứng dụng | Ghi phiên bản và cách tính cột; không thay bằng tổng RSS |
| Phải có `used + free + buff/cache = total` trên mọi phiên bản | Xác định ngữ nghĩa trước khi lập phương trình |
| Cộng thêm `shared` vào tổng RAM đã dùng | Đây là góc nhìn có phần chồng lấp |
| `swpd` khác 0 nghĩa là đang swap liên tục | Phân biệt dung lượng đã dùng với tốc độ `si/so` |
| `bo` là lượng swap ra | I/O khối có thể phục vụ nhiều hoạt động khác |
| Dòng đầu `vmstat` mô tả giây vừa qua | Phân biệt báo cáo đầu với các khoảng sau |
| VSZ trừ RSS bằng swap của tiến trình | Đọc trường swap thích hợp và giới hạn hạch toán |
| Cộng RSS của các PID ra RAM độc nhất | Có thể đếm lặp trang chia sẻ; xem PSS khi phù hợp |
| Cộng `Pss` với `Rss` | Hai đại lượng mô tả các cách hạch toán có phần trùng |
| Cộng `Slab` với các thành phần của nó | Kiểm tra quan hệ tập con trước khi cộng |
| Không đọc được `smaps` nghĩa là PSS bằng 0 | Ghi thiếu quyền hoặc thiếu dữ liệu |
| RSS tăng trong một lần đo chứng minh rò rỉ | Cần xu hướng, tải tương đương và phạm vi tiến trình ổn định |
| Host còn RAM thì container không thể gặp giới hạn | Kiểm tra phạm vi cgroup và các cấp cha |
| `avg10` của PSI là phần trăm RAM | Đây là tỷ lệ thời gian đình trệ |
| Số liệu của hai lệnh phải khớp tuyệt đối | Xét thời điểm đọc, làm tròn, đơn vị và cách hạch toán |

Bảng này là công cụ kiểm tra cách phát biểu. Nó không thay thế ngữ cảnh cụ thể: cùng mức RSS có thể là bình thường cho một dịch vụ và bất thường cho một dịch vụ khác.

## 13. Mẫu báo cáo quan sát

Có thể dùng mẫu ngắn sau, điền số thực đo và giữ nguyên đơn vị:

```text
Thời gian và phạm vi:
- Bắt đầu / kết thúc:
- Host, VM hoặc container:
- Kernel / procps:
- Tải và triệu chứng trong cửa sổ đo:

Bộ nhớ toàn hệ thống:
- MemTotal:
- MemAvailable và tỷ lệ:
- SwapTotal / SwapUsed:
- Thành phần nổi bật trong meminfo:

Hoạt động:
- Lệnh vmstat, khoảng cách, số báo cáo:
- Đã tách báo cáo đầu hay dùng -y:
- si/so ở các khoảng:
- PSI nếu có:
- Độ trễ hoặc tác động ứng dụng cùng thời gian:

Tiến trình được chọn:
- PID / tên / chủ sở hữu / thời điểm bắt đầu:
- RSS / VSZ:
- RssAnon / RssFile / RssShmem:
- PSS nếu đọc được:
- VmSwap và phạm vi của trường:
- Có kiểm tra giới hạn dịch vụ hay chưa:

Nhận định:
- Điều dữ liệu đang hỗ trợ:
- Điều chưa thể kết luận:
- Phép đo tiếp theo để phân biệt các giả thuyết:
```

Ví dụ nhận định ngắn, không cần chép toàn bộ bảng lệnh:

> Đo trên máy ảo trong 10 giây khi tải thông thường. RAM khả dụng ổn định quanh 5 GiB trên 16 GiB; swap đã dùng 256 MiB nhưng các khoảng vmstat hiện tại không cho thấy tốc độ swap đáng kể. PID được chọn có RSS khoảng 320 MiB, PSS khoảng 288 MiB. Chưa thấy bằng chứng áp lực bộ nhớ trong cửa sổ này; chưa bao phủ thời điểm người dùng phản ánh chậm lúc chạy lô.

Không thay cụm “chưa thấy trong cửa sổ này” bằng một bảo đảm về mọi thời điểm. Trình bày giới hạn giúp người nhận quyết định có cần đo lâu hơn hoặc ở đúng mốc sự cố.

## 14. Bài thực hành chỉ đọc

### Bài thực hành 1 — Bảng tổng quan có đơn vị

1. Ghi phạm vi, thời gian và phiên bản công cụ.
2. Chạy `free -h`, sau đó `free -m`.
3. Ghi tổng RAM và RAM khả dụng theo MiB.
4. Tính tỷ lệ khả dụng nếu có mẫu số hợp lệ.
5. Mô tả swap đã dùng bằng một câu có dung lượng; chưa gắn nó với hoạt động hiện tại.

Sản phẩm: một bảng nhỏ và hai câu nhận định. Không cần làm cho số liệu giống ví dụ trong bài.

### Bài thực hành 2 — Khoảng đo của vmstat

1. Chạy `vmstat -w -t 1 6`.
2. Đánh dấu báo cáo đầu.
3. Đọc `swpd`, `si`, `so` ở các báo cáo sau.
4. Chỉ ra đại lượng nào là dung lượng, đại lượng nào là tốc độ.
5. Ghi rõ thời gian quan sát có trùng triệu chứng hay không.

Sản phẩm: một câu về hoạt động swap trong đúng cửa sổ. Nếu mọi tốc độ hiển thị 0, giữ nguyên kết quả.

### Bài thực hành 3 — Đọc từ nguồn meminfo

1. Dùng lệnh `awk` chọn trường theo tên.
2. Đổi `MemAvailable` sang MiB.
3. Tính `SwapTotal - SwapFree` nếu cả hai trường tồn tại.
4. So sánh gần đúng với `free -m` đọc gần thời điểm đó.
5. Nêu hai lý do khiến số không khớp tuyệt đối.

Sản phẩm: phép tính có đơn vị và chú thích về thời điểm/làm tròn.

### Bài thực hành 4 — Một PID, nhiều góc nhìn

1. Trong Bash tương tác, gán `target_pid=$$`.
2. Ghi PID, tên và thời điểm bắt đầu bằng `ps`.
3. Đọc các trường RSS trong `status`.
4. Đọc `smaps_rollup` nếu có quyền.
5. Đổi RSS và PSS sang MiB, giữ chúng thành hai dòng riêng.
6. Lấy ba mẫu ngắn theo quy trình và kiểm tra danh tính tiến trình.

Sản phẩm: hồ sơ bộ nhớ của một tiến trình, kèm mô tả dữ liệu thiếu nếu có. Không dùng số của shell để suy ra tổng bộ nhớ toàn phiên đăng nhập.

### Bài thực hành 5 — Viết điều chưa biết

Từ dữ liệu đã thu, viết ba câu bắt đầu lần lượt bằng:

- “Tôi quan sát được…”
- “Dữ liệu này phù hợp với…”
- “Chưa thể kết luận… vì…”

Sản phẩm: một nhận định có thể kiểm chứng. Không cần đưa ra đề xuất đổi swap hoặc nâng RAM nếu các phép đo chưa đặt ra nhu cầu đó.

## 15. Câu hỏi tự kiểm tra

Thử trả lời trước khi mở phần gợi ý.

1. Với `total=16384 MiB`, `available=5120 MiB`, cột `used` theo procps-ng 4.0.4 là bao nhiêu?
2. Vì sao không bắt buộc `used + free + buff/cache` phải bằng `total` ở phiên bản này?
3. `SwapTotal=2097152 kB`, `SwapFree=1835008 kB`: swap đã dùng bao nhiêu MiB?
4. `SwapTotal=0`: nên báo tỷ lệ swap đã dùng thế nào?
5. Ba báo cáo sau dòng đầu có `swpd=262144` và `si=so=0`. Có thể kết luận gì về cửa sổ này?
6. Vì sao không dùng một lần gọi `vmstat` không tham số để mô tả tốc độ swap trong giây vừa qua?
7. RSS 327.680 KiB và VSZ 1.572.864 KiB tương ứng bao nhiêu MiB? Hiệu của chúng có phải dung lượng swap không?
8. Với `RssAnon=262144`, `RssFile=57344`, `RssShmem=8192` KiB, RSS theo bộ số minh họa bằng bao nhiêu?
9. Hai tiến trình có phần riêng 64/32 MiB và dùng chung vùng resident 96 MiB. Tổng RSS và tổng PSS trong mô hình đơn giản là bao nhiêu?
10. `Permission denied` khi mở `smaps_rollup` có cho phép điền PSS bằng 0 không?
11. `Slab=786432`, `SReclaimable=524288`, `SUnreclaim=262144` KiB: nên cộng gì để kiểm tra thành phần, và không nên cộng gì?
12. PSI memory `some avg10=4.20` có nghĩa gì, và không có nghĩa gì về dung lượng RAM?
13. Một dịch vụ bị kết thúc do giới hạn bộ nhớ dù `free` trên host còn nhiều khả dụng. Cần mở rộng phạm vi kiểm tra theo hướng nào?
14. Vì sao phải ghi thời điểm bắt đầu của PID khi theo dõi RSS qua nhiều lần?
15. RSS tăng sau một lô công việc có đủ để xác nhận rò rỉ không? Cần giữ những điều kiện nào khi đo tiếp?

## 16. Gợi ý tự đối chiếu

1. `16384 - 5120 = 11264 MiB`. Phải gắn công thức với phiên bản đang xét.
2. Các cột không tạo thành những phần loại trừ nhau theo giả định của phép cộng đó; `used` đang được tính từ `available`.
3. `(2097152 - 1835008) / 1024 = 256 MiB`.
4. Ghi không áp dụng cho phép tính tỷ lệ vì mẫu số bằng 0; có thể ghi không có dung lượng swap được báo cáo.
5. Swap đang dùng 256 MiB; các khoảng đã đo không cho thấy hoạt động swap ở độ phân giải hiển thị. Không suy ra lịch sử trước đó hoặc trạng thái mọi thời điểm.
6. Các tốc độ của báo cáo đầu mang ý nghĩa từ khi khởi động; cần các khoảng đo tiếp theo hoặc tùy chọn bỏ dòng đầu phù hợp.
7. RSS 320 MiB, VSZ 1.536 MiB. Không được coi chênh lệch 1.216 MiB là swap.
8. `262144 + 57344 + 8192 = 327680 KiB = 320 MiB`.
9. Tổng RSS `160 + 128 = 288 MiB`; tổng PSS `112 + 80 = 192 MiB`. Lượng RAM độc nhất trong mô hình cũng là 192 MiB.
10. Không. Ghi không đọc được do quyền hoặc kiểm tra thêm nguyên nhân; số 0 chỉ là giá trị nếu nguồn hợp lệ thực sự báo 0.
11. Có thể kiểm tra `SReclaimable + SUnreclaim = Slab`. Không cộng cả `Slab` lẫn hai thành phần thành một tổng mới.
12. Đó là tỷ lệ thời gian đình trệ theo cửa sổ PSI tương ứng; không phải 4,2% dung lượng RAM đang dùng.
13. Kiểm tra giới hạn và hạch toán của đúng cgroup/dịch vụ cùng các cấp cha; đối chiếu sự kiện theo thời gian. Host và dịch vụ có thể có giới hạn khác nhau.
14. PID có thể được tái sử dụng; tiến trình cũng có thể khởi động lại. Không nối dữ liệu của các vòng đời khác nhau thành một xu hướng.
15. Chưa đủ. Cần nhiều chu kỳ tải tương đương, cùng phạm vi tiến trình, thời gian đủ dài và thành phần bộ nhớ phù hợp; ghi rõ các thay đổi về tải và cấu hình.

Nếu phép tính của bạn đúng nhưng kết luận quá rộng, bài vẫn chưa hoàn thành về kỹ năng đọc số liệu. Ví dụ “không thấy swap trong năm giây” và “máy không bao giờ swap” là hai phát biểu khác nhau.

## 17. Tiêu chí hoàn thành

Bạn đã nắm được nội dung khi có thể:

- Chọn đúng công cụ cho dung lượng toàn hệ thống, hoạt động theo thời gian và bộ nhớ một PID.
- Ghi phiên bản, thời điểm, phạm vi và đơn vị trước khi so sánh.
- Đọc `available` mà không đồng nhất với `free`; giải thích cách tính `used` trong phiên bản đang dùng.
- Phân biệt dung lượng swap đã dùng với tốc độ `si/so`, đồng thời xử lý đúng dòng đầu `vmstat`.
- Lọc `/proc/meminfo` theo tên và tránh cộng những trường chồng lấp.
- Phân biệt RSS, VSZ, PSS, đỉnh bộ nhớ và phạm vi hạch toán swap tiến trình.
- Ghi nhận thiếu quyền, thiếu trường hoặc PID đã đổi như một giới hạn dữ liệu.
- Viết nhận định dựa trên nhiều nguồn cùng thời điểm mà chưa vội quy nguyên nhân cho một PID.

## 18. Tài liệu tra cứu

Các tài liệu dưới đây dùng để tra ngữ nghĩa công cụ và giao diện; lệnh `man` tại máy vẫn cần được đối chiếu với phiên bản đang cài.

- [free trong procps-ng 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/free.1): tên cột, cách tính và tùy chọn hiển thị.
- [vmstat trong procps-ng 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/vmstat.8): báo cáo đầu, khoảng lấy mẫu và nhóm trường.
- [Mã nguồn vmstat 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/src/vmstat.c): đối chiếu cách chuyển đổi bộ đếm và tính tốc độ ở phiên bản minh họa.
- [ps trong procps-ng 4.0.4](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/ps.1): chọn trường, RSS, VSZ và tỷ lệ bộ nhớ.
- [Kernel: giao diện /proc và meminfo](https://docs.kernel.org/filesystems/proc.html): nguồn dữ liệu bộ nhớ hệ thống và tiến trình.
- [proc_meminfo(5)](https://man7.org/linux/man-pages/man5/proc_meminfo.5.html): tên trường và quan hệ hạch toán.
- [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html): RSS theo loại trang, đỉnh và VmSwap.
- [proc_pid_smaps(5)](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html): RSS, PSS và thông tin mapping.
- [Kernel: PSI](https://docs.kernel.org/accounting/psi.html): thời gian đình trệ do thiếu tài nguyên.
- [Kernel: cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): phạm vi và giới hạn memory controller.
