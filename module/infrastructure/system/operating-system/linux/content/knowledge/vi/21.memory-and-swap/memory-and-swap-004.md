# Điều chỉnh kích thước swap và thay swap khi hệ thống hoạt động

## 1. Thay swap đang chạy là chuyển tài nguyên, không chỉ sửa kích thước tệp

Ubuntu có thể dùng nhiều vùng swap cùng lúc. Điều này cho phép bổ sung một vùng mới trước khi rút vùng cũ, giúp tránh khoảng thời gian chủ động tắt toàn bộ swap. Tuy nhiên, bước swapoff vẫn cần tài nguyên và có thể gây I/O, độ trễ hoặc thất bại khi hệ thống thiếu bộ nhớ.

Quy trình chính:

~~~text
Đo trạng thái và xác minh vùng cũ
  → chuẩn bị vùng mới ở đúng nơi
    → mkswap khi vùng mới chưa hoạt động
      → swapon vùng mới và đọc lại trạng thái
        → đánh giá khả năng rút vùng cũ
          → swapoff đúng vùng cũ
            → xác nhận vùng cũ không còn active
              → cập nhật cấu hình lâu dài và thu hồi theo kế hoạch
~~~

Không sửa nội dung, truncate, ghi đè, di chuyển hoặc định dạng lại một swapfile đang active. Có thể thay đổi bằng một vùng mới khác đường dẫn, nhưng không biến một tệp active thành tệp lớn/nhỏ hơn theo cách sửa một tệp văn bản.

Sau bài này, bạn có thể:

- Phân biệt kích thước tệp/thiết bị với dung lượng swap kernel đang dùng.
- Quyết định tăng, giảm hoặc thay vùng swap dựa trên workload và bộ nhớ.
- Tạo và thay hai swapfile thử trong phiên Ubuntu đang chạy.
- Đọc trạng thái hoạt động, dung lượng, Used và priority của từng vùng.
- Xử lý khi swapon hoặc swapoff không đạt điều kiện.
- Tách thay đổi runtime khỏi fstab, systemd và cấu hình hibernate/resume.

Lab dùng VM Ubuntu riêng, ba swapfile mới: A 128 MiB, B 256 MiB và C 128 MiB trên ext4 cục bộ. Không tạo tải làm cạn RAM, không tắt swap có sẵn, không dùng swapoff -a và không sửa cấu hình boot trong nhánh chính.

## 2. Xác định đúng thứ cần điều chỉnh

### 2.1. Swapfile, partition/LV và thiết bị nén có vòng đời khác nhau

| Loại | Nguồn thường thấy | Khi cần đổi dung lượng |
|---|---|---|
| Swapfile | Một tệp thường trên filesystem được hỗ trợ | Thường tạo tệp mới rồi thay, hoặc xử lý tệp cũ sau khi đã off |
| Swap partition | Thiết bị phân vùng | Còn phải có kế hoạch partition/thiết bị riêng |
| Swap trên LV | Thiết bị logical volume | Phân biệt kích thước LV với swap header/area đang được nhận |
| Swap mã hóa | Mapper từ crypttab hoặc cơ chế khác | Còn dependency mapping/khóa và chính sách bảo vệ |
| zram dùng làm swap | `/dev/zram...` | Quản lý theo service/generator và cơ chế zram |
| zswap | Cache nén của hệ thống swap | Không phải một swapfile độc lập để thay như tệp đĩa |

Không dùng cùng một tập lệnh cho mọi loại. Chọn một dòng trong `swapon --show` chưa đủ để biết ai quản lý nó hoặc có được xóa không.

### 2.2. Kích thước ở ba nơi

~~~text
Kích thước vật chứa:
  stat của swapfile hoặc blockdev của thiết bị

Dung lượng swap đã được khởi tạo:
  cấu trúc header và phạm vi được dùng làm swap

Dung lượng kernel đang thấy:
  SIZE trong swapon/proc/swaps của vùng active
~~~

Một LV swap được mở rộng thêm block chưa tự khiến swap area đang active tăng tương ứng. Tạo lại swap header là một bước ghi riêng và không được thực hiện khi vùng còn dùng.

Một swapfile 128 MiB thường có SIZE khả dụng nhỏ hơn kích thước tệp một lượng nhỏ do cấu trúc/page header và ràng buộc nền tảng. Không sửa tệp để ép hai số khớp tuyệt đối.

### 2.3. Mkswap không phải swapon

`mkswap` thiết lập vùng swap trong tệp/thiết bị và có thể tạo UUID mới theo cách gọi. Nó không bật paging vào vùng đó.

`swapon` thêm một vùng đã chuẩn bị vào tập swap active. `swapoff` rút một vùng khỏi tập đó sau khi hệ thống xử lý các trang đang liên quan. Cài đặt cấu hình fstab là một việc khác nữa.

Cấu trúc tệp/thiết bị được chuẩn bị trước khi kích hoạt theo mô tả trong [mkswap(8)](https://man7.org/linux/man-pages/man8/mkswap.8.html). Không chạy mkswap lên một filesystem chứa dữ liệu hoặc một thiết bị chưa được xác minh chỉ vì muốn thêm swap.

### 2.4. Paging khác hibernation

Paging dùng swap như một tài nguyên trong phiên đang chạy. Hibernation lưu trạng thái để có thể resume ở lần khởi động sau.

Đích hibernate có thể có dependency tới:

- Thiết bị hoặc UUID được chọn để resume.
- Vị trí/offset của swapfile trong cơ chế hỗ trợ.
- Khả năng mở mã hóa và lấy đúng khóa trong môi trường sớm.
- Kernel, initramfs, bootloader, systemd và các giới hạn nền tảng.

Thay tệp bằng một tệp mới, đổi kích thước/UUID hoặc bố trí extent có thể khiến cấu hình resume cũ không còn đúng. Thêm swap paging mới không tự chứng minh hibernate sẽ dùng được nó.

Lab không dùng hibernate và không thay đích resume. Nếu vùng thật đang đóng vai trò resume, phải có kế hoạch riêng trước khi thu hồi nó.

## 3. Đọc bộ nhớ trước khi chọn kích thước và thời điểm

### 3.1. Bộ lệnh quan sát ban đầu

~~~bash
date -Is
free -h
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
cat /proc/swaps
vmstat 1 6
~~~

Các lệnh trên nhìn toàn bộ VM. Chúng không tắt hoặc tạo swap.

`vmstat` có dòng báo cáo đầu mang thống kê từ lúc boot ở nhiều trường, còn các dòng sau phản ánh khoảng lấy mẫu. Chú ý `si`/`so`, tiến trình chờ I/O và xu hướng, không chỉ một giá trị tức thời. Xem [vmstat(8)](https://man7.org/linux/man-pages/man8/vmstat.8.html).

Không lấy sáu giây quan sát yên tĩnh làm đại diện cho đỉnh tải cả ngày. Trước thay đổi production, cần dữ liệu đủ chu kỳ workload và cửa sổ bảo trì phù hợp.

### 3.2. MemAvailable hữu ích hơn việc chỉ nhìn MemFree

MemFree là lượng RAM chưa dùng ở thời điểm đo. Linux dùng RAM cho cache và các cấu trúc có thể thu hồi theo điều kiện; vì thế ít MemFree chưa tự là thiếu RAM.

MemAvailable là một ước lượng lượng bộ nhớ có thể dùng cho công việc mới mà chưa cần swap theo mô hình kernel. Nó không phải số byte được khóa riêng cho swapoff và có thể đổi ngay khi workload đổi.

~~~bash
awk '/^(MemTotal|MemFree|MemAvailable|SwapTotal|SwapFree|SwapCached|CommitLimit|Committed_AS):/' /proc/meminfo
~~~

Các trường có ý nghĩa khác nhau. Đặc biệt SwapCached có thể phản ánh trang hiện ở RAM nhưng còn một bản trong swap, nên không cộng mọi con số như các khối dữ liệu hoàn toàn độc lập. Xem [proc_meminfo(5)](https://man7.org/linux/man-pages/man5/proc_meminfo.5.html).

Không dùng công thức duy nhất “MemAvailable lớn hơn Used swap cũ thì chắc an toàn”. Nó bỏ qua tốc độ tăng bộ nhớ, giới hạn cgroup, I/O, trang không dễ thu hồi và chi tiết implementation.

### 3.3. Swap đã dùng không đồng nghĩa đang thrashing

Swap Used có thể giữ các trang ít được chạm từ một giai đoạn tải trước. Nếu hiện RAM còn đủ và I/O paging thấp, không cần “làm sạch swap” để cột Used về 0.

Thrashing là tình trạng công việc bị ảnh hưởng mạnh bởi việc liên tục thu hồi/đổi trang, cần xem paging rate, latency và áp lực. Tắt/bật toàn bộ swap chỉ để giảm Used có thể tạo thêm I/O và áp lực mà không xử lý nguyên nhân workload.

Đổi kích thước cũng không biến swap đĩa thành RAM tương đương về hiệu năng. Tăng swap có thể tạo thêm dư địa trong một số tình huống nhưng không bảo đảm ứng dụng đạt độ trễ hoặc tránh mọi OOM.

### 3.4. PSI và tác động tới ứng dụng

Nếu kernel hỗ trợ PSI:

~~~bash
cat /proc/pressure/memory
cat /proc/pressure/io
~~~

`some` và `full` cùng các cửa sổ avg giúp quan sát thời gian công việc bị stall vì áp lực. Chúng không phải phần trăm RAM đã dùng. Một bộ nhớ “còn dung lượng” vẫn có thể gây độ trễ lớn khi phải reclaim/I/O liên tục.

Cần đối chiếu với latency, error rate và SLA của dịch vụ. Xem ý nghĩa giao diện trong [Pressure Stall Information](https://docs.kernel.org/accounting/psi.html).

Nếu tệp PSI không có, ghi giới hạn quan sát và dùng nguồn giám sát của môi trường. Không sửa kernel hoặc bật tính năng chỉ để làm lab.

### 3.5. Cgroup/container có giới hạn riêng

Host còn RAM/swap không bảo đảm một service/container được phép sử dụng. Cgroup v2 có giới hạn bộ nhớ và swap riêng, cùng cách ghi nhận trạng thái/events.

Tăng swap của host không tự tăng `memory.swap.max` hoặc thay chính sách memory của workload. Ngược lại, một tác vụ bị OOM trong cgroup có thể xảy ra trước khi host cạn toàn bộ tài nguyên.

Phải xác định phạm vi của lỗi và quyền điều chỉnh. Xem [Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html). Lab thực hiện trên VM đầy đủ và không thay hạn mức cgroup để vượt lỗi.

## 4. Chọn kích thước theo workload

### 4.1. Không có một tỷ lệ RAM áp dụng cho mọi máy

Một quy tắc như “swap luôn bằng hai lần RAM” bỏ qua mục tiêu và workload. Cần biết:

| Dữ kiện | Tác động tới quyết định |
|---|---|
| Working set và đỉnh sử dụng | Dư địa khi tải tăng |
| Tốc độ tăng/burst | Có kịp xử lý trước khi áp lực cao không |
| Loại dữ liệu ít dùng | Có phù hợp bị đẩy ra swap không |
| I/O và latency storage | Chi phí khi paging và swapoff |
| Cgroup/overcommit | Ràng buộc ngoài SwapTotal |
| Hibernation | Yêu cầu image/resume riêng, cần tra môi trường |
| Dung lượng filesystem/pool | Không làm vùng lưu trữ chứa swap bị cạn |
| Mã hóa và dữ liệu nhạy cảm | Swap mới có cùng phạm vi bảo vệ không |
| Chính sách ứng dụng | Một số workload đặt điều kiện về swap |

Số swap vừa đủ để job không chết trong một lần thử chưa phải capacity planning. Cần kiểm tra thời gian hoàn thành và ảnh hưởng tới các dịch vụ khác.

### 4.2. Tăng tổng dung lượng bằng bổ sung

Thường có thể thêm một swap area mới mà chưa rút vùng cũ:

~~~text
Ban đầu: swap A active
Chuyển tiếp: A + B active
Cuối nếu chỉ cần tăng: có thể giữ A + B theo chính sách
Cuối nếu thay thế: rút A khi đã đủ điều kiện, giữ B
~~~

Nếu mục tiêu chỉ tăng tổng và các vùng đều phù hợp, không nhất thiết phải gom thành một tệp duy nhất. Tuy vậy, priority, storage, encryption và cấu hình lâu dài phải rõ.

Không dùng vùng mới để che việc swap cũ nằm trên thiết bị đang lỗi mà không xử lý I/O/dữ liệu của vùng cũ. Việc rút vùng còn chứa trang có thể vẫn cần đọc nguồn đó.

### 4.3. Giảm tổng dung lượng cần đánh giá cả lúc chuyển và sau chuyển

Giảm swap không chỉ cần đủ sức hoàn tất swapoff. Tổng dung lượng còn lại cũng phải phù hợp đỉnh workload và chính sách commit sau đó.

Ví dụ:

~~~text
Swap cũ 8 GiB, đang dùng 3 GiB
Swap mới 2 GiB
RAM available 1 GiB nhưng workload đang tăng
~~~

Không thể xem 1 + 2 = 3 GiB như bằng chứng đủ để rút vùng cũ. Chưa có biên, số có thể đổi, swapoff cần tài nguyên tạm và workload còn cần hoạt động sau khi giảm.

Có thể phải giảm tải, chuyển dịch vụ, tăng RAM hoặc hoãn thay đổi. Không ép swapoff hoặc ngẫu nhiên kill tiến trình chỉ để đạt dung lượng cuối.

### 4.4. Priority là chính sách cấp slot, không phải di chuyển tức thời

Các vùng priority cao hơn được ưu tiên theo ngữ nghĩa của kernel; cùng priority có thể phân phối cấp phát theo cơ chế của nó. Priority không tự kéo toàn bộ trang cũ sang swap mới ngay khi bật.

Một vùng mới có priority cao và Used=0 không nhất thiết lỗi: chưa có nhu cầu cấp swap mới hoặc trang cũ chưa thay vị trí. Thay priority cũng không phải thao tác chuyển dữ liệu tức thì.

Cơ chế priority được mô tả trong [swapon(2)](https://man7.org/linux/man-pages/man2/swapon.2.html). Khi thay swap, dùng số liệu từng vùng và swapoff có mục tiêu, không dựa vào giả định “ưu tiên cao thì vùng cũ đã rỗng”.


## 5. Swapfile mới phải phù hợp filesystem và mức bảo vệ

### 5.1. Không chọn vị trí chỉ vì còn trống

Đường dẫn mới phải nằm trên filesystem cục bộ hỗ trợ swapfile với kernel và công cụ đang cài. Cần xét cả quota, không gian thực của pool phía dưới và những tác vụ bảo trì filesystem. Dung lượng trống nhìn từ VM không luôn phản ánh khả năng cấp phát của thin pool/hypervisor.

Trong lab, chỉ dùng ext4 cục bộ thông thường tại `/var/tmp`. Nếu `findmnt` cho thấy Btrfs, XFS, tmpfs, NFS, overlay hoặc môi trường khác, dừng nhánh lab này; không thay tên filesystem trong lệnh rồi coi như tương đương.

Một swapfile đang active có thể khiến một số thao tác trên tệp hoặc filesystem bị hạn chế. Việc một lệnh resize/move bị kernel từ chối không phải lý do để tìm cách bỏ bảo vệ.

### 5.2. Kích thước logic không chứng minh đã có block phù hợp

Một tệp sparse có thể có `stat` báo hàng GiB nhưng chưa được cấp phát đầy đủ. Swapfile còn cần ánh xạ block đáp ứng yêu cầu của hệ thống swap. Vì thế, không dùng `truncate` để “nới” swapfile và không sao chép bằng cách có thể tạo holes rồi bật ngay.

Lab tạo tệp mới bằng `dd` ghi số lượng xác định từ `/dev/zero`. Tùy filesystem, cách preallocate có thể có điều kiện khác; không lấy việc một công cụ báo tạo tệp thành công làm bằng chứng swapon sẽ chấp nhận. Các điều kiện về holes và filesystem được nêu trong [swapon(8)](https://man7.org/linux/man-pages/man8/swapon.8.html).

Với Btrfs, phải dùng quy trình chuyên biệt đáp ứng NODATACOW, không compression/holes và ràng buộc vị trí extent; snapshot và bảo trì filesystem cũng chịu ảnh hưởng. Không áp dụng nguyên lab ext4 lên Btrfs. Xem [Btrfs Swapfile](https://btrfs.readthedocs.io/en/latest/Swapfile.html).

### 5.3. Quyền truy cập không thay thế mã hóa

Tệp lab phải do root sở hữu, mode `0600`; thư mục chứa riêng do root sở hữu, mode `0700`. Các quyền này giới hạn truy cập thông thường khi hệ thống đang chạy.

Swap có thể chứa dữ liệu của tiến trình: token, nội dung tài liệu, khóa hoặc thông tin khác từng nằm trong RAM. Quyền root-only không bảo vệ dữ liệu nếu người khác đọc được thiết bị lưu trữ ngoại tuyến.

Cần phân biệt:

| Cách bảo vệ | Câu hỏi khi thay swap |
|---|---|
| Thiết bị đĩa/mapper được mã hóa ở block layer | Tệp hoặc thiết bị mới có thật sự nằm trong phạm vi mã hóa đó không? |
| Swap mapper mã hóa riêng | Mapping mới được mở bằng cơ chế nào, khi nào đóng và ai quản lý? |
| Mã hóa ở cấp tệp/filesystem | Kernel có hỗ trợ dùng trực tiếp tệp này làm swap không? |
| Chỉ chmod 0600 | Chỉ hạn chế truy cập ở runtime, chưa giải quyết đọc ngoại tuyến |

Tệp được mã hóa ở cấp filesystem không mặc nhiên dùng trực tiếp như swapfile thông thường. Đừng chuyển swap đang được mã hóa sang một tệp đĩa không mã hóa chỉ để hoàn thành resize. Chi tiết hỗ trợ cần đối chiếu [phần Encryption của swapon(8)](https://man7.org/linux/man-pages/man8/swapon.8.html).

### 5.4. Off và xóa không có nghĩa xóa an toàn dữ liệu

`swapoff` kết thúc vai trò active, không chứng nhận mọi bản dữ liệu cũ trên storage đã bị ghi đè. `rm` bỏ tên tệp, cũng không phải bảo đảm xóa mọi dấu vết trên SSD, snapshot hoặc backup.

Lab chỉ dùng VM thử không có dữ liệu nhạy cảm. Trong vận hành thật, áp dụng chính sách vòng đời khóa, snapshot/backup và thu hồi storage của môi trường. Không đưa một lệnh ghi đè ngẫu nhiên vào quy trình thay swap đang chạy.

## 6. Swapoff có thể là bước tốn tài nguyên nhất

### 6.1. Vùng cũ có Used thì chuyện gì xảy ra?

Kernel phải xử lý các trang còn gắn với vùng đang rút. Việc này có thể đưa trang trở lại RAM, gây reclaim và I/O, trong khi workload vẫn tiếp tục thay đổi.

Không mô tả `swapoff A` như lệnh copy trực tiếp mọi byte từ A sang B. Một vùng B mới có thể cung cấp thêm tài nguyên cho hệ thống, nhưng không bảo đảm thao tác rút A luôn hoàn tất hoặc không ảnh hưởng dịch vụ.

Cũng không tính RAM theo cách “mỗi trang Used bắt buộc cần thêm đúng một trang RAM mới”: trạng thái swap cache, trang chia sẻ và hoạt động kernel làm phép tính đơn giản đó không đủ để kết luận. Dùng số liệu để đánh giá dư địa, đồng thời giữ biên và theo dõi thực tế.

### 6.2. Điều kiện trước khi rút vùng có dữ liệu

Trước một thay đổi thật, cần trả lời được:

1. Vùng cũ là gì, ai quản lý, có vai trò resume hay dependency mã hóa không?
2. Vùng mới đã active và đúng phạm vi bảo vệ chưa?
3. RAM, swap còn lại và storage có dư địa cho cả chuyển tiếp lẫn đỉnh tải sau đó không?
4. Workload có đang tăng hoặc chịu memory/I/O pressure không?
5. Có console và phương án giảm tải có kiểm soát nếu độ trễ tăng không?
6. Nếu không rút được vùng cũ, có thể giữ cả hai và hoãn thu hồi không?
7. Cấu hình nào có thể tự bật lại vùng cũ hoặc tắt vùng mới?
8. Tiêu chí dừng và người theo dõi dịch vụ đã rõ chưa?

Không có một ngưỡng “MemAvailable trên X MiB” đủ cho mọi hệ thống. Lab ở phần sau có một ngưỡng chọn riêng cho bài thực hành nhỏ, không dùng nó làm quy tắc production.

### 6.3. Quan sát trong lúc thao tác

Dùng một terminal riêng để nhìn `vmstat`, PSI, công cụ monitoring và latency ứng dụng. Ví dụ đọc trong một khoảng hữu hạn:

~~~bash
vmstat 1 10
~~~

Nếu quan sát memory pressure hoặc lỗi dịch vụ tăng, đừng mở thêm nhiều lệnh swapoff để “thử tiếp”. Dừng các thay đổi tiếp theo và áp dụng kế hoạch giảm tải/khôi phục đã chuẩn bị.

Một lệnh chạy lâu không tự là treo. Không hứa rằng bọc `timeout` hoặc nhấn Ctrl+C sẽ lập tức hủy, hoàn tác hay làm vùng swap trở về trạng thái ban đầu. Sau gián đoạn, phải đọc lại trạng thái kernel và tiến trình trước mọi thao tác lên tệp/thiết bị.

### 6.4. Exit status và trạng thái thực đều phải được kiểm tra

Mẫu ghi nhận mã trả về, dùng trong Bash:

~~~bash
sudo swapoff /duong-dan-da-xac-minh/toi-vung-cu
swapoff_rc=$?
printf 'swapoff exit=%s\n' "$swapoff_rc"
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
~~~

Đường dẫn trên chỉ minh họa, không phải đường dẫn để chạy nguyên văn. Gán `$?` ngay sau swapoff; một lệnh khác chạy trước sẽ thay mất mã cần kiểm tra.

Các bản util-linux từ 2.36 có các mã được tài liệu hóa: 0 thành công; 2 thiếu bộ nhớ để dừng swap; 4 lỗi khác từ syscall swapoff; 8 lỗi hệ thống khác; 16 lỗi cách dùng. Mã 32/64 liên quan nhánh `--all`, không dùng trong lab. Kiểm tra `swapoff --version` và tài liệu cài trên máy vì phiên bản cũ khác. Xem [Exit status của swapoff](https://man7.org/linux/man-pages/man8/swapon.8.html).

Chỉ chuyển sang xử lý tệp cũ khi:

~~~text
Lệnh kết thúc thành công
VÀ đúng vùng cũ không còn trong danh sách active
VÀ đã xử lý các tham chiếu/cơ chế tự bật lại liên quan
~~~

Không có thông báo lỗi trên màn hình chưa đủ chứng minh thành công. Nếu mã khác 0, vùng vẫn xuất hiện hoặc trạng thái chưa rõ, giữ nguyên tệp và kiểm tra nguyên nhân.

### 6.5. Khi không đủ tài nguyên để swapoff

Hành động phù hợp có thể là:

- Giữ A và B active nếu cả hai hợp lệ, ghi nhận trạng thái chuyển tiếp.
- Giảm tải có kiểm soát hoặc chuyển workload theo quy trình dịch vụ.
- Bổ sung RAM/dư địa phù hợp rồi đánh giá lại.
- Hoãn thu hồi vùng cũ tới cửa sổ bảo trì có đủ điều kiện.

Không dùng `swapoff -a`, ép OOM, đổi swappiness ngẫu nhiên hoặc xóa tệp cũ để thay cho bước này. Một thay đổi chưa đạt cấu hình cuối vẫn có thể được giữ ở trạng thái chuyển tiếp an toàn; phải ghi rõ phần chưa hoàn tất.

## 7. Lập bản thay đổi trước khi thực hiện

Một bản ngắn nhưng đủ dữ kiện giúp tránh chọn nhầm đối tượng:

| Mục | Cần ghi |
|---|---|
| Mục tiêu | Tăng tổng, giảm tổng hay thay storage/mã hóa |
| Vùng cũ | Đường dẫn chuẩn, loại, SIZE, USED, PRIO, filesystem/mapper |
| Chủ quản | fstab, native systemd unit, generator, zram service hay công cụ khác |
| Vùng mới | Vị trí, dung lượng, phương pháp cấp phát, quyền và mã hóa |
| Dư địa chuyển tiếp | RAM, pressure, không gian đĩa/pool, các vùng còn lại |
| Dư địa sau thay | Workload đỉnh và ràng buộc commit/cgroup |
| Resume | Có vai trò hibernate không, cơ chế nào tham chiếu |
| Cấu hình lâu dài | File/unit cần thay và bản ghi trước thay đổi |
| Điều kiện dừng | Lỗi tạo/activate, pressure tăng, swapoff không thành công |
| Khôi phục | Giữ vùng cũ chưa bị phá hủy, xử lý cấu hình mới theo trạng thái thật |
| Chứng cứ | Đầu ra runtime, cấu hình, log, kết quả kiểm tra cần thiết |

Không bắt đầu bằng một lệnh `rm /swapfile` từ hướng dẫn trên mạng. Đường dẫn quen thuộc không chứng minh đúng đối tượng đang cần thay.

## 8. Lab: tăng rồi giảm swap bằng ba tệp riêng

### 8.1. Phạm vi và điều kiện

Thực hiện trên VM Ubuntu riêng, có sudo và console. Không làm trên máy đang có công việc quan trọng, không có dữ liệu nhạy cảm và không cần hibernate trong suốt lab.

Lab tạo ba tệp mới, giữ swap có sẵn nguyên trạng:

| Tệp | Dung lượng vật chứa | Vai trò |
|---|---:|---|
| A | 128 MiB | Vùng ban đầu của lab |
| B | 256 MiB | Thay A để tăng phần swap của lab |
| C | 128 MiB | Thay B để giảm phần swap của lab |

Ba tệp có thể cùng tồn tại trên đĩa, kể cả khi một số đã inactive. Tổng dung lượng tệp là 512 MiB, chưa tính filesystem metadata và dự phòng.

Điều kiện trước lab:

- `/var/tmp` ở ext4 cục bộ thông thường, không ở network/tmpfs/overlay.
- Còn ít nhất 1 GiB trống tại đó, inode đủ và storage phía dưới còn dư địa.
- `MemAvailable` ổn định ít nhất 512 MiB, máy yên tĩnh, không có pressure đáng kể hoặc paging liên tục.
- Biết các dòng swap có sẵn để không nhầm chúng với A/B/C.
- Không có tác vụ dọn `/var/tmp` hoặc công cụ quản trị khác can thiệp vào thư mục lab trong lúc thực hành.
- Dùng cùng một phiên Bash để giữ các biến đường dẫn.

512 MiB ở đây là điều kiện chọn cho VM yên tĩnh với các tệp nhỏ; không phải cam kết an toàn khi swap đang dùng dữ liệu hay một tiêu chuẩn vận hành chung. Lab chỉ rút A/B/C khi từng vùng cần rút có Used=0 ở lần kiểm tra ngay trước đó và điều kiện máy vẫn ổn.

Nếu một điều kiện không đạt, dừng lab. Không dùng stress tool để làm Used tăng và không tăng giới hạn bộ nhớ để cố vượt điều kiện.

### 8.2. Chụp trạng thái gốc

~~~bash
date -Is
findmnt -T /var/tmp -o TARGET,SOURCE,FSTYPE,OPTIONS
df -h /var/tmp
df -i /var/tmp
free -h
awk '/^(MemAvailable|SwapTotal|SwapFree):/' /proc/meminfo
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
cat /proc/swaps
vmstat 1 6
~~~

Nếu có PSI, đọc thêm memory và io như phần 3. Ghi tên/loại/SIZE/PRIO các swap có sẵn, gọi tập này là “swap gốc”. Used của swap gốc có thể đổi theo hoạt động hệ thống; không yêu cầu nó giữ nguyên từng byte.

Kiểm tra `MemAvailable` qua nhiều lần quan sát, không chỉ dòng đầu. Nếu filesystem không phải ext4 như yêu cầu hoặc storage không đủ, không chuyển sang bước tạo tệp.

### 8.3. Tạo thư mục riêng và giữ đúng biến

~~~bash
swap_lab_dir=$(sudo mktemp -d /var/tmp/swap-change.XXXXXX)
mktemp_rc=$?
printf 'mktemp exit=%s; lab=%s\n' "$mktemp_rc" "$swap_lab_dir"
~~~

Chỉ tiếp tục nếu mã bằng 0 và đường dẫn là một thư mục mới nằm dưới `/var/tmp` với tiền tố `swap-change.`. Không tự điền một đường dẫn cũ nếu mktemp thất bại.

~~~bash
sudo stat -c 'name=%n type=%F owner=%U:%G mode=%a' -- "$swap_lab_dir"
~~~

Kỳ vọng thư mục do root sở hữu, mode 700. Sau đó:

~~~bash
swap_a="$swap_lab_dir/old-128.swap"
swap_b="$swap_lab_dir/new-256.swap"
swap_c="$swap_lab_dir/new-128.swap"
printf 'A=%s\nB=%s\nC=%s\n' "$swap_a" "$swap_b" "$swap_c"
~~~

Ghi các đường dẫn vào ghi chú phiên thực hành. Không đổi chúng thành `/swapfile` hoặc tên swap gốc.

Nếu mất phiên Bash, không đoán thư mục từ tên tương tự và không dùng glob để chọn hàng loạt. Chỉ khôi phục biến sau khi đối chiếu đúng đường dẫn đã ghi và quyền sở hữu.

### 8.4. Tạo A 128 MiB khi chưa active

Chạy từng lệnh, kiểm tra thành công rồi mới chuyển lệnh sau. Nếu lệnh tạo tệp lỗi, không mkswap tệp dở dang.

~~~bash
sudo dd if=/dev/zero of="$swap_a" bs=1M count=128 conv=excl,fsync status=none
sudo chown root:root "$swap_a"
sudo chmod 0600 "$swap_a"
sudo stat -c 'name=%n type=%F bytes=%s owner=%U:%G mode=%a' -- "$swap_a"
~~~

`conv=excl` từ chối ghi đè một tên đã tồn tại, còn `fsync` yêu cầu đồng bộ dữ liệu đầu ra trước khi dd kết thúc. Tệp nằm trong thư mục root-only trong suốt giai đoạn chuẩn bị.

Kỳ vọng tệp thường, 134217728 byte, root:root, mode 600. Không thêm `conv=sparse`. Nếu sai kích thước, hết đĩa hoặc sai loại tệp, giữ A inactive và xử lý nguyên nhân, không kích hoạt thử.

Kiểm tra A chưa xuất hiện trong bảng active, rồi:

~~~bash
sudo mkswap "$swap_a"
~~~

Chỉ khi mkswap thành công mới bật:

~~~bash
sudo swapon --priority 10 "$swap_a"
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
~~~

Kỳ vọng có đúng dòng đường dẫn A, TYPE file, PRIO 10. SIZE khả dụng có thể nhỏ hơn 134217728 byte. Used=0 là bình thường trên VM còn dư RAM.

Các dòng swap gốc vẫn phải có mặt. Nếu swapon thất bại, không dùng mkswap lặp lại vô điều kiện; A vẫn cần được kiểm tra theo lỗi thực tế trước khi làm tiếp.

### 8.5. Bảng ghi tiến độ

Ghi số liệu thực từ máy thay vì chép các con số minh họa vào kết quả:

| Mốc | Vùng lab active mong đợi | Tổng dung lượng vật chứa tương ứng |
|---|---|---:|
| Trước lab | Không có | 0 |
| Bật A | A | 128 MiB |
| Bật B, chưa rút A | A + B | 384 MiB |
| Rút A | B | 256 MiB |
| Bật C, chưa rút B | B + C | 384 MiB |
| Rút B | C | 128 MiB |
| Dọn runtime | Không có | 0 |

Cột cuối là dung lượng danh nghĩa của các tệp đang đóng vai swap, không phải SIZE chính xác từ kernel và không phải tổng toàn VM. Mỗi mốc phải cộng thêm swap gốc nếu tính SwapTotal của VM. Không suy ra dung lượng đĩa đã thu hồi chỉ vì A hoặc B đã off; tệp inactive vẫn còn trên đĩa.

### 8.6. Tạo B 256 MiB và bật trước khi rút A

Kiểm tra lại storage và điều kiện bộ nhớ. Tạo B tại đúng biến đã ghi, khi B chưa tồn tại/active:

~~~bash
sudo dd if=/dev/zero of="$swap_b" bs=1M count=256 conv=excl,fsync status=none
sudo chown root:root "$swap_b"
sudo chmod 0600 "$swap_b"
sudo stat -c 'name=%n type=%F bytes=%s owner=%U:%G mode=%a' -- "$swap_b"
~~~

Chỉ chuyển bước nếu từng lệnh thành công, tệp thường có 268435456 byte, root:root, mode 600 và chưa active.

~~~bash
sudo mkswap "$swap_b"
~~~

Nếu thành công:

~~~bash
sudo swapon --priority 20 "$swap_b"
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
~~~

Cần thấy cả A và B active, đúng đường dẫn, với priority tương ứng 10 và 20. Các vùng swap gốc vẫn có mặt. Ghi SIZE/USED thực của từng dòng.

Đây là mốc tăng dung lượng trong phiên. B có priority cao hơn A, nhưng việc A chưa giảm Used không chứng minh priority sai. Lab không tạo tải chỉ để quan sát phân phối trang.

Nếu B chưa active hoặc danh tính không khớp, giữ A nguyên trạng. Không tiếp tục rút A và không sửa tệp A để bù lỗi B.

### 8.7. Rút A có mục tiêu

Ngay trước thao tác, đọc lại:

~~~bash
free -h
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
vmstat 1 6
~~~

Đọc PSI nếu có. Chỉ tiếp tục trong lab khi:

- B vẫn active.
- Đúng dòng A có Used=0.
- MemAvailable và pressure vẫn đạt điều kiện VM yên tĩnh.
- Không có workload mới hoặc công cụ khác đang can thiệp.

Used=0 là một mẫu ở thời điểm đọc; điều kiện VM yên tĩnh giúp giảm thay đổi giữa hai thao tác nhưng không loại bỏ hoàn toàn race. Vì thế vẫn phải kiểm tra kết quả swapoff.

Nếu A có Used lớn hơn 0, dừng nhánh thay đổi của lab. Không cố đưa Used về 0 bằng một cách khác; giữ trạng thái và xử lý theo kế hoạch tài nguyên ở phần 6.

~~~bash
sudo swapoff "$swap_a"
swapoff_a_rc=$?
printf 'swapoff A exit=%s\n' "$swapoff_a_rc"
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
~~~

Chỉ đánh dấu bước này hoàn tất khi mã bằng 0 và đường dẫn A không còn trong danh sách active. B cùng các vùng gốc vẫn active. A vẫn là một tệp trên đĩa; chưa xóa nó.

Nếu swapoff lỗi, không giả định A đã off và không chạy lệnh thay đổi kích thước/xóa A. Lưu mã trả về, kiểm tra lại danh sách, điều kiện bộ nhớ và log cần thiết.

### 8.8. Tạo C 128 MiB để thay B

Không thu nhỏ trực tiếp B. Tạo một tệp C mới:

~~~bash
sudo dd if=/dev/zero of="$swap_c" bs=1M count=128 conv=excl,fsync status=none
sudo chown root:root "$swap_c"
sudo chmod 0600 "$swap_c"
sudo stat -c 'name=%n type=%F bytes=%s owner=%U:%G mode=%a' -- "$swap_c"
~~~

Kỳ vọng C là tệp thường 134217728 byte, root:root, mode 600. Kiểm tra mỗi lệnh thành công và C chưa active trước khi khởi tạo:

~~~bash
sudo mkswap "$swap_c"
~~~

Nếu thành công:

~~~bash
sudo swapon --priority 20 "$swap_c"
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
~~~

B và C cùng active ở mốc chuyển tiếp. Cùng priority chỉ là chính sách cấp phát, không có nghĩa trang của B tự chuyển sang C.

Kiểm tra lại B Used=0, MemAvailable ổn định và pressure thấp như bước rút A. Nếu B đã có Used, dừng nhánh lab ở đây; không thực hiện swapoff để thử khả năng chịu tải.

Khi đủ điều kiện:

~~~bash
sudo swapoff "$swap_b"
swapoff_b_rc=$?
printf 'swapoff B exit=%s\n' "$swapoff_b_rc"
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
~~~

Mã phải bằng 0, B phải vắng mặt, C cùng các vùng swap gốc còn active. Phần swap lab đã giảm từ dung lượng danh nghĩa 256 MiB xuống 128 MiB. Không lấy thao tác thành công ở VM yên tĩnh này làm bằng chứng workload production đủ swap sau khi giảm.

### 8.9. Dọn runtime của lab

Lab không thiết lập swap lâu dài. Trước khi off C, kiểm tra lại C Used=0 và cùng điều kiện bộ nhớ/pressure.

~~~bash
sudo swapoff "$swap_c"
swapoff_c_rc=$?
printf 'swapoff C exit=%s\n' "$swapoff_c_rc"
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
~~~

Chỉ chuyển sang xóa tệp khi mã bằng 0 và cả A, B, C đều không còn active. Đọc danh sách tên chính xác để đối chiếu với ba biến:

~~~bash
printf 'A=%s\nB=%s\nC=%s\n' "$swap_a" "$swap_b" "$swap_c"
swapon --show --noheadings --raw --output NAME
~~~

Không đối chiếu bằng một đoạn tên ngắn như “128” hoặc bằng số dòng. Phải xác minh chính xác các đường dẫn. Nếu một lệnh đọc trạng thái lỗi, chưa có cơ sở kết luận vùng đã inactive.

Kiểm tra thư mục và đúng ba tệp sở hữu bởi lab, không có cấu hình fstab/unit nào được tạo cho chúng. Khi tất cả đã inactive và danh tính khớp:

~~~bash
sudo rm -- "$swap_a" "$swap_b" "$swap_c"
sudo rmdir -- "$swap_lab_dir"
~~~

Các lệnh này chỉ dành cho ba tệp mới của phiên lab. Không dùng glob, `rm -r`, `rm -f /swap*` hoặc một biến đường dẫn chưa xác minh.

Nếu `rmdir` báo thư mục không rỗng, đọc nguyên nhân và dừng, không đổi sang xóa đệ quy. Nếu không thể off C an toàn, chưa xóa C; ghi lại tài nguyên còn giữ và lý do. Tệp inactive riêng lẻ chỉ được xóa khi đã xác minh nó, không tự suy ra trạng thái từ kết quả của vùng khác.

Cuối cùng:

~~~bash
free -h
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
cat /proc/swaps
~~~

Tập swap active phải trở lại gồm các vùng gốc, không còn A/B/C. Used, free RAM và cache không cần giống từng byte với lúc bắt đầu.

### 8.10. Lab đã kiểm chứng gì?

Lab kiểm chứng được:

- Tạo đúng các swapfile mới có quyền và kích thước dự kiến.
- Kích hoạt nhiều vùng cùng lúc và quan sát SIZE/USED/PRIO.
- Tăng rồi giảm phần dung lượng lab bằng thay vùng.
- Rút từng vùng bằng đường dẫn xác định.
- Chỉ xóa tệp sau khi xác nhận inactive.

Lab không kiểm chứng:

- Tháo một vùng đang chứa lượng trang lớn.
- Hiệu năng hoặc độ trễ khi tải cao.
- Khả năng chịu đỉnh workload sau khi giảm swap.
- Cấu hình tự bật sau reboot.
- Hibernate/resume hoặc khôi phục sau sự cố thiết bị.

Một báo cáo tốt ghi cả những giới hạn này. Không viết “đã kiểm thử mọi trường hợp thay swap online” chỉ vì các lệnh của lab đều trả về 0.

## 9. Runtime và cấu hình lâu dài là hai phần kiểm tra khác nhau

Phần này giải thích triển khai thật, không yêu cầu sửa VM của lab. Không thêm những đường dẫn tạm `/var/tmp/swap-change...` vào fstab.

### 9.1. Bốn trạng thái có thể gặp

| Runtime | Cấu hình lâu dài | Ý nghĩa |
|---|---|---|
| Vùng mới active | Chưa tham chiếu vùng mới | Phiên hiện tại có swap mới, lần boot sau có thể không có |
| Vùng cũ inactive | Vẫn tham chiếu vùng cũ | Một cơ chế sau đó có thể bật lại hoặc boot báo lỗi |
| Vùng mới inactive | Có cấu hình vùng mới | Cấu hình tồn tại chưa chứng minh activation thành công |
| Vùng mới active | Cấu hình mới đúng | Còn cần xác minh dependency, chính sách và kiểm tra boot theo kế hoạch |

`swapon` thành công không tự sửa fstab. Sửa fstab không tự thực hiện việc di tản trang của vùng cũ. `systemctl daemon-reload` nạp lại cấu hình manager, không thay cho một thao tác activation/deactivation đã được xác minh.

### 9.2. Xác định cơ chế quản lý trước khi sửa

Trên Ubuntu dùng systemd, quan sát có thể gồm:

~~~bash
systemctl list-units --type=swap --all
systemctl list-unit-files --type=swap
~~~

Tên unit có thể được escape từ đường dẫn. Không đoán tên bằng cách thay mọi dấu gạch chéo bằng dấu gạch ngang. Khi cần lấy tên cho một đường dẫn đã biết, dùng công cụ escape phù hợp của systemd rồi đọc đúng unit bằng `systemctl cat`/`systemctl show`.

Một swap có thể do:

- fstab và generator tạo unit.
- Native `.swap` unit.
- Service/script của bộ cài hoặc quản trị hệ thống.
- Công cụ quản lý zram.
- Configuration management/automation.

Cần phối hợp đúng chủ quản để tránh cấu hình tự hoàn tác hoặc hai nguồn cạnh tranh. Unit sinh bởi generator không phải một file cấu hình để sửa trực tiếp trong thư mục runtime.

Systemd chuyển các mục fstab thành swap unit khi boot hoặc reload; native unit có thể ghi đè cấu hình cùng nguồn swap. Xem [systemd.swap](https://www.freedesktop.org/software/systemd/man/latest/systemd.swap.html).

### 9.3. Dòng fstab cho swapfile dùng đường dẫn tệp

Ví dụ minh họa một tệp bền vững đã được chuẩn bị và kiểm chứng riêng:

~~~fstab
/var/lib/example-swap/paging.swap none swap sw,pri=20 0 0
~~~

Đây là đường dẫn ví dụ, không phải tệp lab hoặc tệp đã được tạo trong bài. Trong triển khai thật, dùng đường dẫn tuyệt đối thật và bảo đảm filesystem chứa nó có mặt đúng thời điểm.

Không thay trường đầu bằng UUID được mkswap in ra rồi cho rằng mọi swapfile sẽ được tìm như một block device. Định danh bên trong tệp và cơ chế tìm thiết bị theo UUID là hai việc khác nhau; swapfile nên được tham chiếu bằng đường dẫn theo cách hỗ trợ của công cụ. Quy tắc nguồn tệp nằm trong [Fstab configuration của swapon(8)](https://man7.org/linux/man-pages/man8/swapon.8.html).

Với block device, UUID có thể là lựa chọn ổn định, nhưng phải lấy UUID thực sau thay đổi và kiểm tra đúng mapping/thiết bị. Không tái sử dụng mù một UUID cũ khi vừa mkswap lại.

Không thêm `discard`, `nofail` hoặc `noauto` theo thói quen:

- `discard` liên quan chính sách discard của storage.
- `nofail` thay cách xử lý dependency/lỗi, không sửa một đường dẫn sai.
- `noauto` có thể ngăn tham gia tự động theo cơ chế đang dùng, nhưng không cấm mọi cách kích hoạt thủ công hoặc dependency khác.

Đọc tài liệu phiên bản cài trên máy trước khi chọn tùy chọn.

### 9.4. Trình tự cập nhật có thể kiểm soát

Một trình tự thay thật có thể là:

1. Lưu bản trước thay đổi của cấu hình và ghi rõ những dòng/unit thuộc thay đổi.
2. Tạo vùng mới tại vị trí bền vững, giữ đúng mã hóa/quyền.
3. Bật và kiểm tra vùng mới trong runtime.
4. Cập nhật cấu hình đích mới, kiểm tra cách hệ thống quản lý dependency. Có thể giữ vùng cũ làm phương án lùi trong giai đoạn chuyển tiếp.
5. Đánh giá và rút vùng cũ có mục tiêu.
6. Bỏ hoặc vô hiệu đúng tham chiếu cũ theo kế hoạch; reload manager nếu cần.
7. Kiểm tra lại runtime, cấu hình và log; giữ vật chứa cũ tới khi đủ điều kiện thu hồi.
8. Kiểm tra boot trong cửa sổ đã chuẩn bị console/recovery nếu thuộc phạm vi thay đổi.

Thứ tự chỉnh một dòng cấu hình có thể thay đổi tùy cơ chế quản lý. Điều bất biến là vùng mới phải được xác minh, vùng cũ không được phá hủy khi còn active và không để nguồn cấu hình tự bật lại một vùng sắp thu hồi.

Khi dùng fstab, sửa chính xác bằng trình chỉnh sửa có quyền như `sudoedit`. Không append một dòng mỗi lần thử mà bỏ lại các dòng trùng. Không dùng phép thay toàn file theo một chuỗi ngắn có thể chạm các mount khác.

Kiểm tra cú pháp bằng công cụ phù hợp với hệ thống giúp tìm một số lỗi, nhưng không chứng minh kernel đã chấp nhận swapfile. Xác minh runtime vẫn cần `swapon` có mục tiêu và đọc lại. Không dùng `swapon -a` làm bài thử cho chỉ một thay đổi nếu nó có thể kích hoạt các mục khác ngoài kế hoạch.

Sau khi sửa cấu hình systemd/fstab, `daemon-reload` có thể cần thiết để tạo lại thông tin unit. Đừng suy ra “không báo lỗi khi reload” nghĩa là vùng cũ đã off hoặc cấu hình mới đã qua kiểm tra reboot.

### 9.5. Lùi thay đổi dựa trên trạng thái thật

Nếu B không thể bật, giữ A; không rút A để rồi mới tìm lỗi B.

Nếu B active nhưng A không off được, có thể giữ trạng thái A+B trong khi đánh giá lại. Cấu hình phải phản ánh chủ đích chuyển tiếp và tài nguyên được giữ, tránh người sau tưởng A là rác.

Nếu A đã off nhưng còn nguyên vật chứa, có thể cân nhắc bật lại A khi nó vẫn hợp lệ, không mang image hibernate đang cần resume và không xung đột với chủ quản. Đây là một thao tác riêng cần xác minh, không phải “rollback tự động” của swapoff.

Nếu cần khôi phục cấu hình, đối chiếu đúng các thay đổi thuộc phiên này. Không chép đè toàn bộ fstab cũ khi người khác đã có thay đổi hợp lệ sau thời điểm sao lưu.

Không sửa mkswap, UUID hoặc offset của vùng cũ trong giai đoạn còn muốn dùng nó làm phương án lùi. Sau khi đã thu hồi/ghi đè, khả năng lùi về đối tượng cũ có thể không còn.

## 10. Swap trên partition hoặc LV: không nhầm các tầng kích thước

Một vùng block swap có các tầng khác swapfile:

~~~text
Ổ đĩa / partition / lớp mã hóa / LV hoặc mapping
  → swap header trên thiết bị đã chọn
    → swap area kernel đang active
~~~

Thứ tự cụ thể phụ thuộc lớp nào chứa lớp nào. Không suy ra chỉ từ tên `/dev/mapper/...`.

Khi tăng LV swap, mở rộng LV không tự cập nhật vùng swap đang được kernel sử dụng. Khi giảm LV/partition, cắt block phía dưới một vùng swap active có thể phá hủy các trang còn cần.

Quy trình khái niệm cho một vùng đã xác minh:

1. Đánh giá tài nguyên và dependency; bổ sung vùng chuyển tiếp nếu phù hợp.
2. Swapoff đúng vùng, kiểm tra mã trả về và xác nhận inactive.
3. Thực hiện thay đổi ở lớp block theo quy trình của partition/LVM/mapping tương ứng.
4. Khởi tạo swap trong phạm vi mới khi chắc chắn đúng thiết bị và không còn active.
5. Ghi nhận UUID/định danh sau khởi tạo; cập nhật các tham chiếu cần thiết.
6. Bật và kiểm tra SIZE thực cùng trạng thái dịch vụ.
7. Kiểm tra persistence và resume nếu có.

Đây không phải hướng dẫn resize filesystem chứa dữ liệu. `mkswap` ghi cấu trúc swap và không thay thế công cụ quản lý partition/LV. Không đưa một thiết bị hệ thống chưa xác minh vào lệnh phá hủy chỉ vì ví dụ dùng `/dev/sdX`.

Đổi UUID có thể chạm fstab, crypttab hoặc resume tùy lớp và cơ chế dùng. Xác định UUID thuộc lớp nào; UUID filesystem chứa swapfile, UUID swap trong tệp, UUID LUKS và UUID swap trên mapper không hoán đổi cho nhau.

## 11. Hibernate/resume cần một kế hoạch riêng

### 11.1. Tệp cùng tên vẫn có thể đổi vị trí

Một swapfile bị xóa và tạo lại có thể có header ở vị trí block khác dù tên và số byte giống hệt. Với cơ chế resume dùng offset, cấu hình cũ có thể trở nên sai. Kernel giải thích việc định vị header và cập nhật offset khi tạo lại trong [Using swap files with software suspend](https://cdn.kernel.org/doc/html/latest/power/swsusp-and-swap-files.html).

Do đó, không ghi một offset từ lần tạo cũ vào hướng dẫn như hằng số. Đơn vị offset còn phải đúng theo cơ chế đang dùng; không sao chép số block của một công cụ mà bỏ qua page size/mapping.

Với Btrfs, cách ánh xạ cần công cụ phù hợp của Btrfs; không coi số physical offset từ filefrag là giá trị resume_offset dùng chung. Xem [Btrfs Hibernation](https://btrfs.readthedocs.io/en/latest/Swapfile.html#hibernation).

### 11.2. Có thể có nhiều nguồn cấu hình

Kiểm tra theo môi trường thực:

- Kernel command line, như `resume=` và `resume_offset=`.
- Cấu hình hoặc nội dung initramfs.
- Bootloader và cách dựng command line.
- Service/generator systemd, hoặc thông tin EFI ở phiên bản hỗ trợ.
- Mapping mã hóa và khả năng có khóa trước khi cần resume.

Tài liệu systemd mới mô tả cả tham số kernel lẫn `HibernateLocation` EFI; các khả năng có mốc phiên bản khác nhau. Không giả định mọi Ubuntu LTS đều có cùng cơ chế. Xem [systemd-hibernate-resume-generator](https://www.freedesktop.org/software/systemd/man/latest/systemd-hibernate-resume-generator.html).

Xác định công cụ tạo initramfs đang thực sự được dùng trước khi sửa; không chạy nhiều công cụ chỉ vì tìm thấy chúng trong các bài hướng dẫn khác nhau. Việc rebuild initramfs/bootloader cần theo kế hoạch thay resume, không thuộc lab của bài.

### 11.3. Dung lượng tổng và mã hóa chưa đủ kết luận

Tổng SwapTotal của nhiều vùng không tự là kích thước một đích lưu image phù hợp. Khả năng hibernate còn phụ thuộc đích được chọn, dung lượng khả dụng, ảnh bộ nhớ, cơ chế nén và giới hạn hỗ trợ.

Swap mã hóa bằng khóa ngẫu nhiên bị mất khi tắt máy có thể phù hợp paging trong phiên, nhưng không tự cung cấp khả năng mở lại image để resume. Muốn hibernate cần thiết kế bảo vệ image và lấy đúng khóa phù hợp.

Không kích hoạt/khởi tạo lại tùy tiện một vùng đang chứa image hibernate còn cần khôi phục, chẳng hạn từ một hệ điều hành khác. Chuyển swap online phải làm trong một hệ thống đang chạy với trạng thái đã rõ; không can thiệp giữa một chu kỳ suspend-to-disk và resume đang cần bảo toàn.

Nếu hibernate không thuộc mục tiêu, ghi rõ giới hạn đó; đừng tự xóa cấu hình resume của máy để làm im một cảnh báo.

## 12. Khi hệ thống có zram hoặc zswap

### 12.1. Zram là thiết bị block dùng RAM nén

Zram có thể được bật làm swap và xuất hiện trong bảng với tên dạng `/dev/zram0`. Kích thước logic của thiết bị không phải lượng RAM vật lý được cấp cố định ngay từ đầu; lượng RAM dùng phụ thuộc dữ liệu, nén, metadata và giới hạn cấu hình.

Không áp dụng quy trình dd vào tệp cho zram. Đổi cấu hình, dừng service, swapoff, reset và tạo lại thiết bị phải theo công cụ quản lý của môi trường. Không reset một thiết bị zram đang active.

Rút swap trên zram cũng có thể làm tăng nhu cầu RAM vì các trang phải được xử lý, dù trước đó chúng ở RAM dạng nén. Có swap đĩa mới không biến bước này thành chuyển trực tiếp không tốn tài nguyên. Tham khảo [zram: Compressed RAM-based block devices](https://docs.kernel.org/admin-guide/blockdev/zram.html).

Nếu zram do service quản lý, thay đổi thủ công có thể bị service tạo lại hoặc không tồn tại sau boot. Lab giữ zram gốc nguyên trạng như mọi vùng swap gốc khác.

### 12.2. Zswap là cache, không phải vùng thay thế độc lập

Zswap nén một phần các trang swap trong RAM trước hoặc thay vì phải ghi ngay ra backing swap theo cơ chế của nó. Nó gắn với các swap entry, không phải một tệp mới có SIZE riêng trong `swapon --show`.

Việc tắt zswap ở runtime ngăn lưu thêm theo chế độ đó, nhưng không lập tức đẩy hết các trang đang cache ra hoặc đưa chúng về RAM không nén. Swapoff vùng backing còn phải xử lý các trang có liên quan trong cache. Xem [Zswap](https://docs.kernel.org/admin-guide/mm/zswap.html).

Vì vậy:

- Không cộng “dung lượng zswap” vào SwapTotal như một vùng paging độc lập.
- Không tắt zswap để coi như vùng cũ đã rỗng.
- Không suy ra Used nhỏ/lớn chỉ từ số byte vật lý trong cache nén.
- Không dùng cùng một lệnh reset cho zram và zswap.

Nếu không có đủ dữ kiện về các lớp này, giữ chúng nguyên trạng và hoàn thành thay đổi swapfile riêng trong phạm vi được phép.

## 13. Chẩn đoán theo bước bị lỗi

### 13.1. Bảng xử lý ban đầu

| Dấu hiệu | Cần kiểm tra | Hành động phù hợp |
|---|---|---|
| dd báo hết chỗ hoặc ghi không đủ | Free space, quota, inode, pool phía dưới | Giữ tệp mới inactive; không mkswap/activate tệp dở |
| dd báo file tồn tại với conv=excl | Đường dẫn/phiên lab có bị dùng lại không | Dừng, xác minh; không bỏ excl để ghi đè |
| mkswap cảnh báo hoặc từ chối đối tượng | Loại tệp/thiết bị, active state, kích thước | Không dùng force; xác minh đúng đối tượng |
| swapon báo holes/Invalid argument | Filesystem, extent, COW, kernel hỗ trợ, header | Đọc log và điều kiện filesystem; giữ swap cũ |
| swapon báo quyền không phù hợp | Owner/mode của tệp, quyền thực thi qua thư mục | Sửa đúng quyền của đối tượng đã xác minh trước khi thử lại |
| Operation not permitted trong container | Capability, chính sách host, đúng phạm vi quản trị | Không cố phá hạn chế container; dùng VM đúng điều kiện |
| Vùng mới active nhưng Used=0 | Có nhu cầu paging mới không, priority, trạng thái tải | Có thể bình thường; không ép tải chỉ để tăng Used |
| swapoff thiếu bộ nhớ | RAM, pressure, workload/cgroup, tài nguyên còn lại | Dừng thu hồi; giữ vật chứa, lập phương án tài nguyên |
| swapoff báo vùng không active | Có dùng đúng đường dẫn/danh tính không, trạng thái đã đổi chưa | Đọc lại bảng, không tự chuyển sang swapoff -a |
| Off thành công nhưng đĩa chưa được trả | Tệp inactive vẫn còn, snapshot/pool giữ block | Phân biệt thu hồi runtime và thu hồi storage |
| Sau boot không có vùng mới | Cấu hình, dependency filesystem/mapping, unit/log | Xác minh persistence riêng, không coi runtime trước đó là đủ |
| Hibernate lỗi sau thay tệp | Đích, offset, UUID/lớp mã hóa và initramfs | Dừng thử lặp; xử lý theo kế hoạch resume |

Một thông báo `Invalid argument` có nhiều nguyên nhân. Không kết luận ngay “do thiếu chmod” hoặc “mkswap lại là hết”. Chọn hành động theo chứng cứ từ đúng lớp.

### 13.2. Đọc log có mục tiêu

Khi có lỗi kích hoạt hoặc I/O, có thể đọc log gần thời điểm thao tác:

~~~bash
sudo journalctl -k -b --since '-10 minutes' --no-pager
~~~

Ghi thời điểm, lệnh, mã trả về và vùng liên quan để đối chiếu. Nếu hệ thống không dùng journal hoặc quyền đọc khác, dùng nguồn log đã được cấu hình của máy.

Không cần in toàn bộ log vào báo cáo công khai. Giữ những dòng liên quan và xử lý thông tin nhạy cảm theo quy định môi trường. Log bổ sung cho trạng thái hiện tại, không thay việc đọc lại danh sách active.

### 13.3. Không giải quyết sai lớp

Các ví dụ:

- Cạn thin pool không được giải quyết chỉ bằng việc trong guest còn free space.
- Cgroup OOM không tự hết khi host thêm một tệp swap.
- Tệp sparse không được chữa bằng cách đổi priority.
- Header nhận dung lượng cũ không được chữa bằng việc sửa số trong bảng báo cáo.
- Resume offset sai không được chữa bằng một lần swapon thành công.
- SLA không đạt do paging không được chứng minh đã ổn chỉ bằng việc SwapTotal tăng.

Điều chỉnh swap là một phần quản lý tài nguyên. Nếu nguyên nhân là memory leak, working set vượt khả năng RAM hoặc storage chậm, phải xử lý cả nguyên nhân đó.

## 14. Ví dụ ra quyết định trong vận hành

### 14.1. Chỉ cần tăng tổng swap paging

Giả sử một VM có A 2 GiB và cần thêm 2 GiB paging trong đợt chuyển workload. A còn hợp lệ, không cần đổi storage, chính sách cho phép nhiều vùng.

Có thể chuẩn bị B 2 GiB ở vị trí phù hợp, bật và kiểm tra rồi giữ A+B. Không bắt buộc tắt A để gom thành một vùng 4 GiB. Cần cấu hình lâu dài nếu muốn giữ sau boot và đánh giá độ trễ thực tế; thêm dung lượng không phải mục tiêu hiệu năng tự thân.

Nếu sau đó muốn gom lại, đó là thay đổi tiếp theo cần rút A/B có kiểm soát, không phải phần tự động của bước tăng tổng.

### 14.2. Muốn giảm để trả dung lượng đĩa

Giả sử A 8 GiB đang dùng 3 GiB, B dự kiến 2 GiB, MemAvailable 1 GiB và pressure tăng.

Chưa thực hiện rút A. Thông tin hiện tại không có biên tài nguyên và cũng chưa chứng minh tổng swap sau giảm phù hợp đỉnh tải. Chọn giảm/chuyển workload, tăng RAM hoặc hoãn thay đổi.

Ngay cả nếu một lần swapoff hoàn tất, vẫn cần xem workload có hoạt động ổn với dung lượng cuối không. Thành công của lệnh là một điều kiện kỹ thuật, không phải toàn bộ tiêu chí chấp nhận dịch vụ.

### 14.3. Thay swap sang nơi có bảo vệ tương đương

Giả sử A nằm trên lớp mã hóa block; vị trí B còn trống nhưng nằm ngoài lớp đó. Mode 600 của B chưa đáp ứng cùng bảo vệ dữ liệu ngoại tuyến.

Cần chọn lại vị trí/mapping hoặc hoàn thành thiết kế mã hóa trước khi bật B cho workload thật. Không lấy lý do “B chỉ là tạm trong vài phút” để tự bỏ yêu cầu bảo vệ; trang nhạy cảm có thể xuất hiện ngay trong khoảng chuyển tiếp.

### 14.4. B đã active nhưng A không rút được

Nếu A vẫn hợp lệ và B được tạo đúng, giữ cả hai cùng các tham chiếu cần thiết trong khi xử lý blocker có thể phù hợp hơn việc tiếp tục thu hồi.

Báo cáo rõ:

~~~text
B đã active, đúng SIZE/PRIO.
A còn active, swapoff chưa hoàn tất.
Chưa xóa/resize A.
Cấu hình đang ở trạng thái chuyển tiếp nào.
Cần điều kiện gì để tiếp tục và ai theo dõi.
~~~

Không báo “thay swap xong” chỉ vì đã tạo được B. Cũng không tạo thêm C, D liên tiếp mà không xem storage, pressure và mục tiêu.

## 15. Bài tập tự thực hành và phân tích

Hoàn thành phần đề trước khi đọc hướng dẫn ở phần 16. Các câu tình huống độc lập, không cộng dồn tài nguyên giữa chúng. Không yêu cầu chạy lệnh trên thiết bị thật.

### Bài 1 — Xếp lại trình tự

Bạn có swapfile A đang active và muốn thay bằng B lớn hơn. Hãy xếp các thao tác sau, chỉ ra điều kiện cần trước khi xóa A:

- Xác minh B active.
- Chuẩn bị B mới và mkswap khi B chưa active.
- Đọc bộ nhớ, danh tính và cấu hình của A.
- Swapoff A có mục tiêu.
- Bật B.
- Xác nhận A inactive và xử lý các tham chiếu lâu dài.
- Thu hồi A khi được phép.

Vì sao “swapoff A trước, rồi mới tạo B” không phải cách mặc định trong bài?

### Bài 2 — Tệp lớn hơn, swap vẫn cũ

Một quản trị viên nói: “Tôi sẽ mở rộng tệp swap đang active bằng truncate rồi đọc free; kernel sẽ dùng phần mới”. Hãy nêu hai vấn đề của cách làm và quy trình thay phù hợp hơn.

### Bài 3 — Đơn vị và kích thước

Tệp A được tạo bằng `bs=1M count=128`. Tệp B dùng `bs=1M count=256` với GNU dd như lab.

1. Số byte vật chứa của A và B là bao nhiêu?
2. Khi A+B active, tổng danh nghĩa của riêng phần lab là bao nhiêu MiB?
3. Có yêu cầu SIZE của từng dòng swapon phải bằng chính xác stat không?
4. Nếu giữ cả A, B, C 128 MiB trên đĩa nhưng chỉ C active, đâu là dung lượng tệp còn chiếm và đâu là swap lab active danh nghĩa?

### Bài 4 — Priority và Used

A có priority 10, Used 40 MiB. B mới có priority 20, Used 0. Máy hiện ít paging.

Có đủ bằng chứng B lỗi không? B có tự chứng minh A đã rỗng không? Có nên rút A ngay theo điều kiện của lab?

### Bài 5 — Phép tính tài nguyên

Ca độc lập: swap cũ 8 GiB, Used 3 GiB; swap mới 2 GiB; MemAvailable 1 GiB. Workload đang tăng.

Một người cộng 2+1=3 và kết luận swapoff chắc thành công. Hãy phản biện, nêu ít nhất bốn dữ kiện còn thiếu hoặc yếu tố bị bỏ qua.

### Bài 6 — Used cao nhưng máy phản hồi tốt

Swap Used vẫn 1 GiB từ hôm trước. Hiện `si`/`so` thấp, pressure thấp, latency đạt yêu cầu và RAM còn dư địa.

Có bắt buộc tắt/bật swap để Used về 0 không? Cần quan sát gì nếu người dùng báo máy chậm ở một thời điểm khác?

### Bài 7 — Mã lỗi và việc xóa

Sau `sudo swapoff "$swap_a"`, mã trả về là 2 và A vẫn trong bảng. B đã active.

Bạn có thể xóa A rồi khởi động lại để “hoàn tất” không? Ghi cách xử lý trước mắt và những gì cần báo cáo.

### Bài 8 — Mất dấu mã trả về

Bạn chạy:

~~~bash
sudo swapoff "$swap_a"
free -h
printf '%s\n' "$?"
~~~

Số cuối thuộc lệnh nào? Hãy sửa cách ghi nhận và nêu kiểm tra trạng thái nào vẫn cần làm dù mã là 0.

### Bài 9 — Active khác boot

B active, A inactive, nhưng fstab vẫn chỉ tham chiếu A. Một người đã xóa tệp A.

Nêu hai rủi ro ở lần boot/kích hoạt sau và các phần cần xác minh để khắc phục. Không viết lệnh tạo lại A lên đường dẫn không rõ trạng thái.

### Bài 10 — UUID của swapfile

Mkswap in UUID cho tệp B. Bạn định dùng `UUID=...` thay tên tệp trong fstab.

Vì sao chưa thể coi UUID này như UUID của một swap partition? Trường source của swapfile nên thể hiện thế nào?

### Bài 11 — Cgroup

Host vừa tăng SwapTotal thêm 4 GiB. Một container có giới hạn swap riêng bằng 0 vẫn gặp memory OOM trong cgroup.

Việc thêm swap host có tự gỡ giới hạn đó không? Cần phân biệt phạm vi số liệu nào trước khi xử lý?

### Bài 12 — Filesystem không khớp lab

Bạn chạy findmnt và thấy /var/tmp nằm trên Btrfs. Một đồng nghiệp đề nghị giữ toàn bộ lệnh lab ext4 và thêm `swapon --force`.

Bạn quyết định thế nào? Nêu các loại ràng buộc Btrfs cần kiểm tra trong một quy trình riêng, không viết lệnh force.

### Bài 13 — Hibernate và tệp cùng tên

Tệp dùng để hibernate được off, xóa và tạo lại cùng tên/kích thước. Swapon thành công. Cấu hình resume_offset cũ được giữ.

Đã đủ chứng minh hibernate/resume hoạt động chưa? Vì sao tên và số byte không đủ? Những lớp cấu hình nào có thể liên quan?

### Bài 14 — Hai cơ chế nén

Máy có `/dev/zram0` active và zswap được bật. Một người coi chúng là hai tệp swap trên đĩa, định resize bằng dd.

Hãy phân biệt hai cơ chế, nêu rủi ro của reset zram đang active và việc tắt zswap có làm rỗng cache ngay không.

### Bài 15 — Quyền và mã hóa

A trên lớp mã hóa block; B ngoài lớp đó nhưng root:root, mode 600. Sau thay, A được off và xóa.

1. B có cùng mức bảo vệ ngoại tuyến với A không?
2. Off/xóa A có chứng minh dữ liệu cũ không còn trong snapshot/SSD không?
3. Cần quyết định điều gì trước khi cho workload nhạy cảm dùng B?

### Bài 16 — Báo cáo lab trung thực

Bạn hoàn thành A→B→C trên VM yên tĩnh, mỗi vùng trước khi off đều Used=0. Không sửa fstab, không reboot.

Viết một báo cáo ngắn với:

- Trạng thái cuối của swap lab và swap gốc.
- Kết quả đã quan sát.
- Ba điều chưa được kiểm chứng.
- Điều kiện phải có trước khi xóa ba tệp lab.

## 16. Hướng dẫn đáp án và tự đối chiếu

### Đáp án 1

Thứ tự chính: đọc/nhận diện A và tài nguyên → chuẩn bị B inactive → mkswap B → bật B → xác minh B active → đánh giá lại điều kiện rút A → swapoff đúng A → xác nhận A inactive, xử lý tham chiếu → thu hồi A khi phù hợp.

Không bỏ bước đánh giá ngay trước swapoff chỉ vì đã đánh giá đầu phiên. Tải có thể đổi trong lúc tạo tệp.

Tắt A trước có thể làm mất một tài nguyên đang hữu ích và không cung cấp đích mới đã được xác minh. Bật B trước giữ thêm dư địa, dù vẫn không bảo đảm swapoff A thành công.

### Đáp án 2

Thứ nhất, không sửa/truncate một swapfile active. Kernel đang dựa vào vùng đó; thao tác có thể bị từ chối hoặc phá vỡ giả định an toàn nếu tìm cách can thiệp.

Thứ hai, tăng kích thước logic không tự mở rộng swap area đang được nhận và truncate có thể tạo holes. Cách thay bằng B mới tránh sửa A active: chuẩn bị B đúng filesystem, mkswap, swapon, xác minh rồi rút A theo điều kiện.

Nếu muốn tái sử dụng A để tạo lại, chỉ làm sau khi off được xác nhận, xử lý dependency và chấp nhận mất cấu trúc cũ; đó là một nhánh chuẩn bị riêng, không phải resize online tệp đang dùng.

### Đáp án 3

1. A: 134217728 byte; B: 268435456 byte. Trong cách dùng này `1M` của GNU dd là 1048576 byte.
2. A+B: 384 MiB danh nghĩa, chưa cộng swap gốc.
3. Không. Cấu trúc header và ràng buộc page khiến SIZE khả dụng có thể thấp hơn vật chứa; lấy SIZE thực từ kernel để báo dung lượng active.
4. Các tệp A+B+C còn trên đĩa có tổng 512 MiB dữ liệu tệp danh nghĩa; chỉ C active tương ứng vật chứa 128 MiB. Không coi hai tệp inactive là dung lượng đĩa đã được trả.

Không dùng số tổng danh nghĩa để yêu cầu SwapTotal khớp tới byte, và cũng không tính các vùng swap gốc như một phần do lab tạo.

### Đáp án 4

Chưa có bằng chứng B lỗi. B có thể chưa nhận cấp phát mới vì RAM còn đủ, dù priority cao. Priority không tự di chuyển mọi trang đã nằm ở A.

A vẫn có Used 40 MiB, nên không đạt điều kiện Used=0 của nhánh lab. Không rút A để thử; nếu đây là vận hành thật cần đánh giá tài nguyên và tác động của quá trình rút vùng có dữ liệu.

### Đáp án 5

Phép cộng không tạo ra bằng chứng an toàn. Có thể thiếu:

- Biên cho workload vẫn tăng và các cấp phát tạm.
- Xu hướng memory/I/O pressure và latency.
- Working set, reclaim, trạng thái swap cache và dữ liệu cần xử lý.
- Giới hạn cgroup/chính sách swap của tiến trình.
- Tài nguyên thực của storage và tốc độ I/O.
- Dữ liệu đỉnh tải để đánh giá dung lượng cuối.
- Ràng buộc commit/overcommit và chính sách của ứng dụng.

MemAvailable là ước lượng và thay đổi theo thời điểm. Vùng mới không phải đường copy trực tiếp bảo đảm di tản. Cần hoãn hoặc chuẩn bị đủ tài nguyên và kế hoạch giảm tải.

### Đáp án 6

Không có yêu cầu đưa Used về 0 chỉ để bảng đẹp hơn. Các trang lạnh có thể còn ở swap trong khi máy đang ổn.

Nếu có chậm vào lúc khác, cần chuỗi số liệu cùng thời điểm: si/so theo khoảng, PSI, I/O/latency storage, latency ứng dụng, mức RAM/cgroup và các job chạy lúc đó. Không dùng một ảnh free hôm nay để kết luận nguyên nhân chậm hôm qua.

### Đáp án 7

Không xóa A. Theo util-linux có mã tương ứng, 2 báo thiếu bộ nhớ để dừng swap; bảng còn A xác nhận chưa đạt đích rút vùng.

Giữ vật chứa/quyền, kiểm tra pressure và workload, đánh giá giảm tải hoặc bổ sung tài nguyên. Có thể giữ A+B hợp lệ ở trạng thái chuyển tiếp. Báo mã lỗi, trạng thái từng vùng, cấu hình đang dùng, phần chưa hoàn tất và điều kiện tiếp tục. Reboot không thay cho xử lý cấu hình sai hoặc tài nguyên chưa đủ.

### Đáp án 8

`$?` ở cuối là mã của `free -h`. Phải lưu ngay:

~~~bash
sudo swapoff "$swap_a"
swapoff_a_rc=$?
printf 'swapoff A exit=%s\n' "$swapoff_a_rc"
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
~~~

Dù mã bằng 0 vẫn đối chiếu đúng A đã vắng mặt và các vùng cần giữ còn active. Không xóa theo một mã thành công nhưng áp cho nhầm đường dẫn.

### Đáp án 9

B có thể không được bật lại sau boot. Tham chiếu A đã mất có thể gây lỗi hoặc tác động quá trình khởi động theo tùy chọn/dependency của hệ thống.

Cần xác định chủ quản, sửa đúng nguồn cấu hình để dùng vùng mới bền vững, bỏ tham chiếu cũ có kiểm soát, kiểm tra filesystem/mapping chứa B và reload manager nếu phù hợp. Kiểm tra runtime, cấu hình và boot là các phần riêng. Không chữa bằng cách bật mọi mục fstab ngoài phạm vi.

### Đáp án 10

UUID do mkswap ghi bên trong swapfile không mặc nhiên được cơ chế tìm block device nhìn thấy như UUID swap partition. Vì nó nằm trong một tệp trên filesystem, không thể coi `UUID=...` luôn định vị được đúng tệp.

Với swapfile, dùng đường dẫn tuyệt đối của tệp ở trường source, ví dụ cấu trúc `/duong/dan/that.swap none swap ... 0 0`. Đường dẫn phải bền vững, đúng quyền, filesystem sẵn sàng và tệp đã được kiểm chứng.

### Đáp án 11

Không. Tăng tài nguyên host không tự thay hạn mức cgroup. Cần đọc số liệu và events của đúng cgroup, giới hạn RAM/swap của container và chính sách quản trị, đồng thời đối chiếu tình trạng host.

Phân biệt OOM trong cgroup với OOM toàn host và không tăng giới hạn tùy tiện nếu chưa có quyền/phương án tài nguyên cho workload đó.

### Đáp án 12

Dừng lab ext4. Không tìm một tùy chọn force để bỏ điều kiện kernel/filesystem.

Một quy trình Btrfs riêng phải xét NODATACOW/no compression, không holes, vị trí extent/device và data profile, snapshot và các thao tác bảo trì. Cần dùng tài liệu/công cụ phù hợp phiên bản. Kernel chấp nhận swapon và log thực mới là chứng cứ activation, không phải một lệnh tạo tệp đã chạy thành công.

### Đáp án 13

Chưa đủ. Tệp mới có thể nằm ở extent khác, làm vị trí header đổi. Tên và kích thước không xác định vị trí vật lý cần cho cơ chế resume.

Phải xét đích block, offset đúng cơ chế/filesystem, command line, initramfs, bootloader, systemd/EFI nếu có, mapping/khóa mã hóa và khả năng hỗ trợ của nền tảng. Swapon chỉ chứng minh khả năng paging ở runtime theo điều kiện hiện tại, không chứng minh đường resume.

### Đáp án 14

Zram là thiết bị block dùng RAM nén, có thể đóng vai swap và có service quản lý. Zswap là cache nén gắn với backing swap, không phải tệp swap độc lập.

Không reset zram active: phải rút và xác minh cùng quy trình quản lý/tài nguyên phù hợp trước khi reset/tạo lại. Rút zram có thể cần RAM cho các trang đã nén. Tắt zswap runtime không làm mọi trang cache được giải phóng tức thì; không coi đó là cách thay swapoff.

### Đáp án 15

Mode 600 chỉ kiểm soát truy cập thông thường khi hệ thống chạy, nên chưa tạo cùng mức bảo vệ ngoại tuyến như lớp mã hóa block của A.

Off/xóa cũng không chứng minh dữ liệu cũ biến mất trong snapshot, backup hoặc storage. Cần chọn B nằm trong phạm vi bảo vệ phù hợp và bảo đảm cơ chế mã hóa/khóa đáp ứng chính sách trước khi workload thật dùng B. Thu hồi A theo chính sách vòng đời dữ liệu, không tự thêm lệnh wipe trên hệ thống đang chạy.

### Đáp án 16

Một báo cáo phù hợp có thể viết:

~~~text
Đã tạo A 128 MiB, B 256 MiB, C 128 MiB tại thư mục lab riêng.
Đã quan sát các mốc A → A+B → B → B+C → C.
Các lần swapoff có mục tiêu kết thúc thành công và vùng tương ứng vắng mặt.
Cuối lab không còn A/B/C active; các vùng swap gốc vẫn có mặt.
Chỉ xóa ba tệp sau khi xác nhận từng đường dẫn inactive, đúng sở hữu
và không có tham chiếu cấu hình được tạo cho chúng.

Chưa kiểm chứng rút swap có dữ liệu, hiệu năng tải cao,
persistence sau boot hoặc hibernate/resume.
~~~

Nếu có bước chưa off được hoặc chưa xóa, thay câu thành công bằng trạng thái thật và blocker. Không chép báo cáo mẫu như thể đã thực hiện khi chỉ đang đọc bài.

## 17. Mẫu ghi nhận cho một thay đổi thật

Có thể dùng khung ngắn sau, điền bằng số liệu và đường dẫn thực đã xác minh:

~~~text
Mục tiêu thay đổi:
Phạm vi workload và cửa sổ thực hiện:

Vùng cũ: loại / danh tính / SIZE / USED / PRIO / chủ quản
Vùng mới: loại / danh tính / SIZE / PRIO / filesystem / mã hóa

Trước thay đổi:
  MemAvailable, paging, pressure, latency
  free space, quota/pool và dự phòng

Sau bật vùng mới:
  kết quả lệnh, dòng active chính xác, các vùng cần giữ

Trước rút vùng cũ:
  dữ kiện bộ nhớ/tải mới nhất, điều kiện quyết định

Kết quả swapoff:
  mã trả về, danh sách active đọc lại, log liên quan

Cấu hình lâu dài:
  nguồn đã sửa, tham chiếu mới/cũ, dependency
  resume nằm trong hay ngoài phạm vi

Thu hồi:
  vật chứa nào đã inactive, còn giữ hay đã xóa theo kế hoạch

Kiểm chứng:
  runtime / cấu hình / boot / tải / resume
  phần chưa kiểm chứng, blocker và người tiếp tục
~~~

Điểm quyết định trong thay swap khi máy đang chạy là giữ đúng thứ tự tài nguyên và đúng danh tính: vùng mới được chuẩn bị rồi xác minh active; vùng cũ chỉ được xử lý vật chứa sau khi swapoff thành công, đã vắng khỏi runtime và các tham chiếu liên quan được kiểm soát.
