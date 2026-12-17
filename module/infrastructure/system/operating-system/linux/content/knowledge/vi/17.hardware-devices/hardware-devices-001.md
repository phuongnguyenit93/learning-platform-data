# Khảo sát CPU, RAM, bo mạch và firmware bằng công cụ hệ thống

Trước khi nâng cấp Ubuntu, đối chiếu cấu hình một máy chủ hoặc điều tra chênh lệch tài nguyên, bạn cần biết hệ thống thực sự đang báo những gì. Tên CPU, dung lượng RAM, thông tin bo mạch và phiên bản firmware được lấy từ nhiều nguồn; chúng không phải lúc nào cũng mô tả cùng một lớp phần cứng.

Ví dụ, Linux có thể thấy 16 CPU logic trong khi tiến trình chỉ được phép dùng 8. Một máy có hai thanh RAM 16 GiB nhưng tổng bộ nhớ dùng được thấp hơn 32 GiB một chút. Trên máy ảo, tên bo mạch và firmware có thể do nền tảng ảo hóa cung cấp. Những khác biệt đó cần được giải thích trước khi coi là lỗi.

Bài học sử dụng Ubuntu, lấy Ubuntu 24.04 LTS làm môi trường thực hành. Các số liệu và tên sản phẩm giả định dùng để luyện đọc; không phải cấu hình chuẩn bắt buộc hoặc khuyến nghị mua phần cứng.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt socket, core, CPU logic và CPU đang online.
- Đọc cấu hình CPU bằng lscpu và đối chiếu với phạm vi tiến trình.
- Phân biệt RAM được firmware khai báo, RAM kernel dùng được và RAM hiện còn khả dụng.
- Nhận diện hệ thống, bo mạch và phiên bản BIOS/UEFI bằng DMI khi nền tảng cung cấp.
- Phân biệt firmware hệ thống, microcode CPU và firmware của thiết bị.
- Lập báo cáo có nguồn dữ liệu, đơn vị, thời điểm và giới hạn xác minh.

Thực hành chỉ đọc. Không vào firmware setup để thay cấu hình, bật/tắt SMT, đổi bộ nhớ, cập nhật firmware, flash BIOS hoặc reboot. Bài cũng không kiểm tra tải CPU, độ ổn định RAM hay hiệu năng ứng dụng.

Chạy bằng tài khoản thường trước. Một số nguồn DMI hoặc lshw cần quyền quản trị để đầy đủ. Nếu không được cấp quyền, ghi nhận giới hạn; không đổi quyền tệp hệ thống hoặc truy cập bộ nhớ thô để lách giới hạn.

## 2. Xác định nguồn và phạm vi trước khi đọc số liệu

| Nguồn | Chủ yếu phản ánh | Giới hạn cần giữ trong báo cáo |
|---|---|---|
| lscpu, /proc/cpuinfo, sysfs CPU | CPU và topology mà kernel hiện được cung cấp. | Máy ảo có thể nhìn thấy topology ảo, không phải topology host. |
| nproc, thông tin affinity | Tài nguyên CPU có thể dùng theo góc nhìn của tiến trình/công cụ. | Không thay thế việc kiểm tra quota và chính sách của môi trường. |
| free, /proc/meminfo | Bộ nhớ kernel thống kê và trạng thái sử dụng hiện tại. | Không trực tiếp liệt kê từng thanh RAM vật lý. |
| dmidecode, DMI sysfs | Mô tả do firmware/SMBIOS cung cấp. | Có thể thiếu, sai, chung chung hoặc do hypervisor dựng ra. |
| lshw | Bản tổng hợp từ nhiều nguồn phát hiện phần cứng. | Không phải mọi nền tảng đều được hỗ trợ như nhau. |
| fwupdmgr get-devices | Các thiết bị firmware mà fwupd liệt kê được. | Không phải danh sách đầy đủ mọi firmware tồn tại trên máy. |

### 2.1. Ghi bối cảnh kiểm kê

```bash
date -Is
cat /etc/os-release
uname -r
uname -m
systemd-detect-virt
```

Ghi thời điểm, bản Ubuntu của hệ tệp hiện tại, kernel đang chạy và môi trường. Lệnh systemd-detect-virt có thể trả mã khác 0 khi không phát hiện ảo hóa; kết quả đó không phải lỗi phần cứng. Nếu công cụ không có, dùng thông tin triển khai đã biết và ghi nguồn.

Một VM có CPU, RAM và firmware nhìn từ máy khách. Container thường dùng chung kernel của host nhưng có giới hạn tài nguyên riêng. WSL cũng cần được nhận diện trước khi dùng thông tin bên trong làm báo cáo về máy Windows vật lý.

Nếu không xác định được môi trường, để “chưa xác định”. Không mặc định đang chạy trực tiếp trên phần cứng chỉ vì một lệnh không hiện tên hypervisor.

### 2.2. Kiểm tra công cụ sẵn có

```bash
command -v lscpu
command -v free
command -v dmidecode
command -v lshw
command -v fwupdmgr
```

Không có một công cụ không có nghĩa thiếu phần cứng. Tiếp tục với nguồn có sẵn và ghi phần chưa thu thập được. Bài khảo sát không yêu cầu cài thêm gói hoặc làm mới kho APT.

Có thể ghi phiên bản công cụ khi cần đối chiếu đầu ra:

```bash
lscpu --version
free --version
```

Các trường và cách định dạng có thể đổi giữa phiên bản. Khi một tùy chọn không được nhận, đọc `--help` hoặc `man` trên máy; không thay đổi hệ thống chỉ để giống ảnh chụp từ tài liệu khác.

## 3. Khảo sát CPU bằng lscpu

### 3.1. Bắt đầu từ bản tổng hợp

```bash
lscpu
```

Nếu muốn nhãn tiếng Anh ổn định hơn khi ghi báo cáo:

```bash
LC_ALL=C lscpu
```

Tiền tố `LC_ALL=C` chỉ áp dụng cho lệnh đó, không đổi ngôn ngữ toàn hệ thống. lscpu tổng hợp thông tin từ kernel và các giao diện phù hợp kiến trúc; trong VM, nhiều trường phản ánh cấu hình máy khách. Xem [tài liệu lscpu](https://man7.org/linux/man-pages/man1/lscpu.1.html).

Các khái niệm cần phân biệt:

| Khái niệm | Cách hiểu |
|---|---|
| Socket | Vị trí/gói bộ xử lý theo topology mà hệ thống cung cấp. Trong VM có thể là socket ảo. |
| Core | Lõi xử lý trong socket theo topology được báo. |
| Thread phần cứng / CPU logic | Đơn vị CPU logic mà kernel có thể lập lịch lên. |
| Online CPU | CPU logic hiện được đưa vào sử dụng. |
| Offline CPU | CPU được hệ thống biểu diễn nhưng hiện không online. |
| NUMA node | Nhóm tài nguyên theo mô hình truy cập bộ nhớ không đồng nhất; không nhất thiết bằng số socket. |

Trường `CPU(s)` không nên được viết lại thành “số CPU vật lý”. Một CPU vật lý có thể cung cấp nhiều core và nhiều CPU logic.

### 3.2. Luyện đọc một topology đồng nhất

Ví dụ giả định:

```text
Architecture:             x86_64
CPU(s):                   16
On-line CPU(s) list:      0-15
Thread(s) per core:        2
Core(s) per socket:        8
Socket(s):                1
NUMA node(s):              1
```

Với topology đồng nhất của ví dụ:

```text
1 socket × 8 core/socket × 2 thread/core = 16 CPU logic
```

Có thể ghi “kernel báo 1 socket, 8 core và 16 CPU logic đều online”. Không ghi “16 chip CPU vật lý”.

Phép nhân chỉ là cách kiểm tra nhất quán cho ví dụ đơn giản. CPU lai, core khác loại, CPU offline, topology phức tạp hoặc ảo hóa có thể khiến cách diễn giải theo một bộ số tổng hợp không đủ. Khi đó cần bảng theo từng CPU.

### 3.3. Xem topology theo từng CPU logic

```bash
lscpu --extended=CPU,ONLINE,SOCKET,CORE,NODE
```

Mỗi dòng mô tả một CPU logic theo các trường được chọn. Với các CPU cùng socket và core, nhiều dòng có thể là các thread phần cứng của một core.

Không đếm các giá trị CORE khác nhau trên toàn máy mà bỏ qua SOCKET: core ID có thể lặp lại giữa các socket. Khi dữ liệu cho phép, một cặp socket/core giúp phân biệt core trong topology đó. Dấu gạch ngang hoặc ô trống có thể biểu thị trường không có dữ liệu, không phải giá trị 0.

Có thể giới hạn bảng về CPU online nếu công cụ hỗ trợ:

```bash
lscpu --online --extended=CPU,ONLINE,SOCKET,CORE,NODE
```

Không suy ra CPU bị hỏng chỉ từ trạng thái offline. Nó có thể liên quan cấu hình, hotplug, giới hạn firmware hoặc nền tảng. Bài này chỉ ghi nhận, không đưa CPU online hoặc offline.

Kernel xuất topology qua sysfs; cách biểu diễn và giá trị mặc định phụ thuộc kiến trúc. Xem [tài liệu topology CPU của kernel](https://docs.kernel.org/admin-guide/cputopology.html).

### 3.4. Đọc model, flags, cache và tần số có giới hạn

Model name giúp nhận diện CPU mà môi trường đang công bố. Trong VM, tên có thể là model ảo hoặc một tập tính năng được chọn; nó chưa chứng minh chính xác CPU host.

Các flags hoặc features là tập khả năng được kernel/môi trường biểu diễn. Có cờ hỗ trợ một tính năng không bảo đảm firmware, kernel và ứng dụng đã kích hoạt hay sử dụng nó. Thiếu cờ trong VM cũng chưa chứng minh CPU vật lý không hỗ trợ.

Có thể quan sát chi tiết cache:

```bash
lscpu --caches
```

Một cache có thể được nhiều CPU logic dùng chung. Không nhân dung lượng tổng hợp với số thread rồi coi là tổng cache vật lý. Chú ý phiên bản công cụ và các cột về kích thước một instance so với tổng, nếu có.

Tần số như CPU MHz, min/max MHz có thể là dữ liệu hiện thời hoặc giới hạn được công cụ/driver cung cấp. Nó không phải kết quả benchmark hoặc cam kết mọi core duy trì tần số đó dưới tải. BogoMIPS cũng không phải thang điểm để so hiệu năng hai máy.

### 3.5. /proc/cpuinfo là nguồn bổ sung, không phải định dạng chung cho mọi kiến trúc

```bash
less /proc/cpuinfo
```

Nhấn `q` để thoát. Trên x86, bạn thường thấy nhiều khối theo CPU logic với các trường như processor, model name và flags. Trên kiến trúc khác, tên và cách chia trường có thể khác. Vì vậy, không dùng số dòng “model name” làm công thức đếm CPU cho mọi nền tảng.

lscpu thường dễ đọc hơn cho bản tổng hợp. `/proc/cpuinfo` hữu ích khi cần đối chiếu một trường cụ thể hoặc sự khác nhau giữa các CPU. Xem [tài liệu proc_cpuinfo](https://man7.org/linux/man-pages/man5/proc_cpuinfo.5.html).

## 4. Phân biệt CPU nhìn thấy với CPU tiến trình được phép dùng

```bash
nproc
nproc --all
grep '^Cpus_allowed_list:' /proc/$$/status
```

Theo tài liệu của nproc, giá trị mặc định mô tả các đơn vị xử lý khả dụng cho tiến trình, có thể thấp hơn số CPU online. `--all` hỏi số lượng tổng theo công cụ. Cách xét thêm các giới hạn có thể khác giữa phiên bản coreutils, vì vậy ghi phiên bản khi kết quả cần so sánh. Xem [tài liệu nproc](https://manpages.debian.org/bookworm/coreutils/nproc.1.en.html).

Ví dụ:

```text
lscpu: 16 CPU logic online
nproc: 8
Cpus_allowed_list: 0-7
```

Kết luận hợp lý là tiến trình đang bị giới hạn về tập CPU được phép chạy so với tập online nhìn thấy. Chưa có bằng chứng 8 CPU còn lại bị hỏng hoặc hệ thống chỉ có 8 core vật lý.

Nếu báo cáo cho container hoặc dịch vụ bị giới hạn, còn phải đối chiếu quota CPU và cấu hình của nền tảng/cgroup. Affinity liệt kê CPU được phép chạy không phải lượng thời gian CPU mà dịch vụ được bảo đảm. Bài này chỉ ghi sự khác biệt, không thay affinity hoặc quota.

## 5. Khảo sát RAM mà kernel đang sử dụng

### 5.1. Đọc số liệu hoạt động hiện tại

```bash
free -h
free --bytes
grep -E '^(MemTotal|MemFree|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo
```

`free -h` dễ đọc, còn `free --bytes` thuận tiện khi cần giữ đơn vị rõ ràng trong báo cáo. Công cụ lấy dữ liệu từ `/proc/meminfo`; hai lệnh này không phải hai phép đo phần cứng độc lập. Xem [tài liệu free](https://man7.org/linux/man-pages/man1/free.1.html).

| Dữ kiện | Ý nghĩa |
|---|---|
| Tổng RAM dùng được | Phần kernel báo có thể sử dụng, sau các vùng dành riêng theo hệ thống. |
| Free | Bộ nhớ hoàn toàn rảnh theo thống kê. |
| Available | Ước lượng còn có thể cấp cho ứng dụng mới mà không cần swap. |
| Buff/cache | Bộ đệm và cache có vai trò trong hiệu năng, không mặc định là RAM bị lãng phí. |
| Swap | Không gian hỗ trợ quản lý bộ nhớ; không được cộng vào số thanh RAM vật lý. |

MemFree thấp không tự chứng minh thiếu RAM. Ngược lại, một giá trị Available khá cao hiện tại chưa phủ nhận việc máy đã gặp áp lực bộ nhớ trước đó.

Nếu ghi công thức hoặc tính chênh lệch, đọc định nghĩa từ phiên bản công cụ đang dùng. Không mặc định cột used của mọi phiên bản được tính giống nhau hoặc cộng các cột có thể chồng lấp.

### 5.2. Không nhầm GB và GiB

```text
1 GB  = 1.000.000.000 byte
1 GiB = 1.073.741.824 byte
```

Trong `/proc/meminfo`, các trường RAM mang nhãn kB được diễn giải theo đơn vị 1024 byte của giao diện này. Chia cho 1024 hai lần để đổi sang GiB.

Ví dụ giả định:

```text
MemTotal: 32800000 kB
```

Giá trị tương đương khoảng 31,28 GiB. Nếu firmware khai báo hai module 16 GiB, tổng danh định là 32 GiB; phần chênh này chưa tự chứng minh một thanh bị mất. Cần xem bộ nhớ dành riêng, đồ họa tích hợp, kiến trúc và thông tin kernel. Vai trò MemTotal và MemAvailable được giải thích trong [tài liệu proc_meminfo](https://man7.org/linux/man-pages/man5/proc_meminfo.5.html).

### 5.3. Bộ nhớ trong VM và container

Trong VM, tổng RAM kernel dùng được chủ yếu là bộ nhớ máy khách được cung cấp, không phải tổng RAM lắp trong host. Cơ chế thay đổi tài nguyên hoặc ballooning cũng có thể ảnh hưởng số liệu theo môi trường.

Trong container, meminfo có thể không phản ánh đúng hạn mức bộ nhớ mà workload được phép dùng. Muốn trả lời “ứng dụng còn được cấp bao nhiêu”, phải kiểm tra cgroup hoặc chính sách nền tảng ngoài bản kiểm kê phần cứng này.

Một báo cáo nên có hai trường riêng khi cần: “RAM kernel nhìn thấy” và “giới hạn của workload”. Không thay trường này bằng trường kia.

## 6. Khảo sát cấu hình RAM do firmware khai báo

### 6.1. Đọc đúng loại bản ghi DMI

Nếu nền tảng hỗ trợ SMBIOS/DMI và tài khoản có quyền:

```bash
sudo dmidecode --type 16
sudo dmidecode --type 17
```

- Type 16 mô tả Physical Memory Array.
- Type 17 mô tả Memory Device.

Các loại bản ghi và tùy chọn lọc có trong [tài liệu dmidecode](https://manpages.debian.org/bookworm/dmidecode/dmidecode.8.en.html). dmidecode giải mã dữ liệu firmware cung cấp; nó không trực tiếp mở máy để kiểm chứng từng linh kiện. Vì thế cần dùng cụm “DMI khai báo” khi kết luận dựa trên nguồn này.

Các trường thường cần ghi nhận từ Type 17:

| Trường | Câu hỏi giúp trả lời |
|---|---|
| Locator, Bank Locator | Firmware gọi vị trí module là gì? |
| Size | Firmware báo module tại bản ghi này có dung lượng bao nhiêu? |
| Type, Form Factor | Loại bộ nhớ và hình dạng được mô tả là gì? |
| Speed | Khả năng/tốc độ mà bản ghi cung cấp theo trường và đơn vị hiện ra. |
| Configured Memory Speed | Tốc độ được cấu hình mà firmware báo, nếu có. |
| Manufacturer, Part Number | Thông tin nhận diện module được firmware cung cấp. |
| Data Width, Total Width | Thông tin độ rộng dữ liệu/tổng được báo khi nền tảng cung cấp. |

Không bỏ hết dòng Type 17 vào một phép cộng máy móc. Các bản ghi có `No Module Installed`, Unknown, dữ liệu trùng hoặc không đầy đủ cần được đọc riêng. Một số máy dùng RAM hàn trên bo mạch hoặc cách biểu diễn khác với các khe DIMM tháo lắp được.

### 6.2. Ví dụ đối chiếu module và tốc độ

Ví dụ học tập:

```text
Locator: DIMM_A1
Size: 16 GB
Type: DDR4
Speed: 3200 MT/s
Configured Memory Speed: 2933 MT/s

Locator: DIMM_B1
Size: 16 GB
Type: DDR4
Speed: 3200 MT/s
Configured Memory Speed: 2933 MT/s

Locator: DIMM_A2
Size: No Module Installed
```

Cách báo cáo: DMI khai báo hai module 16 GB theo nhãn công cụ, ở A1 và B1, với Speed 3200 MT/s và Configured Memory Speed 2933 MT/s; bản ghi A2 báo không lắp module.

Giữ nguyên đơn vị công cụ khi chép giá trị. MT/s là số triệu lần truyền mỗi giây, không phải mặc định bằng MHz của xung vật lý. Chênh lệch giữa Speed và Configured Memory Speed chưa chứng minh RAM lỗi; nó có thể liên quan cấu hình và khả năng kết hợp của nền tảng.

Để đề xuất nâng cấp hoặc thay cấu hình, phải đối chiếu tài liệu của đúng máy/bo mạch, revision, CPU và cấu hình module. Bài khảo sát chỉ ghi dữ kiện, không bật profile bộ nhớ hay chỉnh tần số.

### 6.3. Giới hạn dung lượng và ECC cần được xác minh riêng

Nếu Type 16 báo Maximum Capacity và Number Of Devices, đó là thông tin firmware mô tả về mảng bộ nhớ. Nó không phải cam kết bạn có thể mua bất kỳ thanh RAM nào tới giới hạn đó.

Tương thích thực tế có thể phụ thuộc CPU, revision bo mạch, firmware, mật độ chip, loại registered/unbuffered, số rank và cách điền khe. Dùng thông tin model thu thập được để tra tài liệu chính hãng khi có nhiệm vụ nâng cấp.

Dữ liệu Error Correction Type hoặc chênh lệch Total Width/Data Width là manh mối về khả năng/khai báo ECC, không chứng minh mọi cơ chế sửa lỗi đang hoạt động đầy đủ. Cũng không dùng bản kiểm kê này để chứng nhận RAM không có lỗi. Kiểm tra sức khỏe, lỗi ECC và kiểm thử RAM thuộc quy trình chẩn đoán khác.

## 7. Nhận diện hệ thống và bo mạch

### 7.1. Chọn một số trường cần thiết

```bash
sudo dmidecode --string system-manufacturer
sudo dmidecode --string system-product-name
sudo dmidecode --string system-version
sudo dmidecode --string baseboard-manufacturer
sudo dmidecode --string baseboard-product-name
sudo dmidecode --string baseboard-version
```

Tên sản phẩm toàn hệ thống và tên bo mạch không nhất thiết giống nhau. Máy OEM có thể dùng mã bo mạch nội bộ; một sản phẩm cũng có nhiều revision.

Thông tin để định danh tài sản như serial, UUID và asset tag có thể hữu ích trong quy trình quản lý, nhưng không cần đưa vào báo cáo công khai của bài. Thu thập đúng phạm vi; không phát tán các trường nhận diện chỉ vì lệnh đầy đủ có in ra.

Một số chuỗi có thể là `To Be Filled By O.E.M.`, `Default string`, trống hoặc một tên máy ảo. Ghi nguyên tính chất dữ liệu đó và đánh dấu chưa xác nhận, không tự sửa thành một tên sản phẩm đoán.

### 7.2. Đọc các trường thông dụng qua sysfs

Trên máy có giao diện DMI này:

```bash
for field in sys_vendor product_name product_version board_vendor board_name board_version bios_vendor bios_version bios_date; do
  path="/sys/class/dmi/id/$field"
  if [ -r "$path" ]; then
    printf '%s: ' "$field"
    cat -- "$path"
  else
    printf '%s: không đọc được hoặc không có\n' "$field"
  fi
done
```

Vòng lặp chỉ đọc các trường đã chọn. Đừng mở rộng nó thành thao tác ghi vào sysfs hoặc đọc mọi tệp định danh không cần thiết.

DMI sysfs và dmidecode thường dựa trên cùng nguồn firmware; hai đầu ra khớp không tạo thành hai phép xác minh độc lập rằng thông tin vật lý chắc chắn đúng. Các giới hạn về độ tin cậy được nêu trong [mô tả gói dmidecode](https://packages.debian.org/en/bookworm/dmidecode).

### 7.3. Khi nền tảng không cung cấp DMI

Một số máy ARM, thiết bị nhúng hoặc môi trường ảo có thể dùng nguồn mô tả khác hoặc không cung cấp đầy đủ DMI. Không có bảng SMBIOS không có nghĩa máy không có bo mạch.

Tiếp tục từ nguồn được nền tảng hỗ trợ, tài liệu triển khai và thông tin kernel. Ghi rõ “DMI không khả dụng ở môi trường này”; không dùng tùy chọn truy cập thô hoặc tải công cụ không rõ nguồn để ép lấy dữ liệu.

## 8. Khảo sát firmware hệ thống và cách khởi động

### 8.1. Phân biệt ba lớp firmware

| Lớp | Ví dụ thông tin cần ghi | Nguồn có thể dùng |
|---|---|---|
| Firmware hệ thống | Nhà cung cấp, phiên bản BIOS/UEFI, ngày phát hành được khai báo. | DMI, màn hình quản trị hoặc tài liệu nền tảng. |
| Microcode CPU | Revision đang được CPU/kernel báo, nếu kiến trúc cung cấp. | /proc/cpuinfo, log kernel, giao diện nhà cung cấp. |
| Firmware thiết bị | Phiên bản firmware của SSD, controller, dock hoặc thiết bị khác. | fwupd hoặc công cụ chuyên dụng của thiết bị. |

Một phiên bản gói firmware trên Ubuntu không nhất thiết là phiên bản đang chạy trong mọi thiết bị. Một gói có thể chứa nhiều tệp dùng cho nhiều thiết bị, và một thiết bị có thể giữ firmware trong bộ nhớ riêng.

### 8.2. Đọc thông tin BIOS/UEFI được khai báo

```bash
sudo dmidecode --string bios-vendor
sudo dmidecode --string bios-version
sudo dmidecode --string bios-release-date
```

Có thể cần xem bản ghi BIOS rộng hơn:

```bash
sudo dmidecode --type 0
```

Tên BIOS vẫn được dùng trong giao diện SMBIOS ngay trên nhiều máy UEFI. Đừng suy ra máy đang boot kiểu Legacy chỉ vì trường có chữ BIOS.

Giữ nguyên chuỗi phiên bản; không so sánh mọi firmware bằng thứ tự chữ hoặc số đơn giản. Ngày trong DMI là dữ kiện firmware khai báo, không phải bằng chứng rằng máy đã được flash vào đúng ngày đó. Ngày cũ cũng không tự tạo kết luận firmware bắt buộc phải được cập nhật.

### 8.3. Xác định phiên hiện tại có giao diện EFI

```bash
if [ -d /sys/firmware/efi ]; then
  printf 'Có giao diện EFI trong phiên hiện tại.\n'
else
  printf 'Không thấy giao diện EFI trong môi trường hiện tại.\n'
fi
```

Trên Ubuntu chạy trực tiếp với sysfs đầy đủ, sự hiện diện của thư mục này là dấu hiệu hệ thống đã khởi động theo UEFI. Ubuntu dùng phép kiểm tra này trong [hướng dẫn khởi chạy ảnh bằng QEMU](https://ubuntu.com/docs/public-images/public-images-how-to/launch-qcow-with-qemu/).

Không thấy thư mục trong container, chroot hoặc môi trường bị giới hạn chưa đủ để kết luận phần cứng host không hỗ trợ UEFI. Một bo mạch hỗ trợ UEFI cũng có thể được khởi động bằng chế độ tương thích Legacy theo cấu hình.

Sự tồn tại của thư mục `/boot/efi` hoặc một phân vùng EFI trên đĩa không tự chứng minh phiên hiện tại đã boot bằng UEFI. Đó là dữ kiện về hệ tệp/đĩa, khác với giao diện runtime kernel đang cung cấp.

### 8.4. Secure Boot là một trạng thái riêng

Nếu công cụ có sẵn và môi trường hỗ trợ:

```bash
mokutil --sb-state
```

Kết quả trạng thái Secure Boot cần được ghi riêng với chế độ boot và phiên bản firmware. UEFI không có nghĩa Secure Boot chắc chắn đang bật; Secure Boot bật cũng không chứng minh mọi khía cạnh an toàn của máy đều đã đạt.

Nếu công cụ báo không hỗ trợ EFI variables hoặc không đọc được, ghi nguyên giới hạn và phạm vi. Không bật/tắt Secure Boot trong bài kiểm kê. Cơ chế này thuộc chuỗi tin cậy khởi động được mô tả trong [tài liệu Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

## 9. Quan sát microcode CPU và firmware thiết bị

### 9.1. Microcode trên nền tảng cung cấp trường tương ứng

Trên nhiều hệ thống x86:

```bash
grep -i '^microcode' /proc/cpuinfo | sort -u
```

Kết quả thường là revision dạng hex. Không có trường này trên một nền tảng không đồng nghĩa CPU không có microcode; giao diện cung cấp và mức hiển thị có thể khác.

Có thể bổ sung log của lần boot hiện tại:

```bash
journalctl -k -b --no-pager | grep -i microcode
```

Không có kết quả có thể do log không có dòng tương ứng, quyền đọc hoặc cách nền tảng biểu diễn. Với CPU được hỗ trợ, revision đang báo và thông điệp boot giúp kiểm tra microcode hoạt động; tham khảo [hướng dẫn kiểm tra microcode của Intel](https://www.intel.com/content/www/us/en/developer/articles/technical/software-security-guidance/secure-coding/loading-microcode-os.html).

Revision microcode không phải phiên bản BIOS/UEFI, cũng không phải kernel release. Nguồn nạp có thể liên quan firmware hệ thống hoặc cơ chế nạp trong giai đoạn boot của hệ điều hành. Không kết luận nguồn chỉ từ một số revision.

Hai CPU model khác nhau có thể dùng hệ revision khác nhau. Một giá trị hex lớn hơn trên máy khác không chứng minh máy đó mới hơn hoặc an toàn hơn. Muốn đánh giá bản vá phải đối chiếu đúng model, stepping và tài liệu hỗ trợ.

### 9.2. Khảo sát các thiết bị fwupd nhìn thấy

Nếu fwupd đã có và hoạt động:

```bash
fwupdmgr --version
fwupdmgr get-devices
```

Đầu ra thường có tên thiết bị, nhà cung cấp, phiên bản firmware và các thuộc tính hỗ trợ cập nhật. Danh sách phụ thuộc plugin, phần cứng và cấu hình daemon.

Chỉ đọc các thiết bị được liệt kê. `get-devices` dùng để xem thiết bị mà fwupd phát hiện; các lệnh triển khai firmware như update/install là hành động khác. Xem [tài liệu fwupdmgr](https://fwupd.github.io/libfwupdplugin/fwupdmgr.html).

Nếu không thấy thiết bị hoặc thiết bị không có thuộc tính Updatable, chưa đủ kết luận nó không có firmware hoặc nhà sản xuất không có bản cập nhật. Nó có thể dùng cơ chế khác, không được plugin hỗ trợ hoặc không được lộ vào môi trường hiện tại.

Không chạy refresh, update, install, downgrade, unlock hoặc thay BIOS setting trong bài. Việc khảo sát phiên bản không cần biến thành một giao dịch cập nhật. Nếu công cụ đề nghị làm mới metadata, không chấp nhận đề nghị đó trong nhánh chỉ đọc này.

### 9.3. Từ kiểm kê tới quyết định cập nhật là một bước riêng

Bản kiểm kê giúp xác định đúng model và revision để tra hỗ trợ sau này. Nó chưa đủ để quyết định firmware nào nên cài.

Một kế hoạch cập nhật cần xác minh nguồn chính hãng, đúng thiết bị/revision, ghi chú phát hành và điều kiện thực hiện theo nền tảng. Không đưa lệnh flash hoặc chọn bản firmware mới nhất vào báo cáo chỉ dựa trên ngày DMI.

Trong bài này, nếu cần theo dõi, ghi “cần đối chiếu tài liệu hỗ trợ của model cụ thể” thay vì tự khẳng định đang dùng firmware không phù hợp.

## 10. Dùng lshw để tổng hợp và đối chiếu

Nếu đã có công cụ, có thể xem bản tóm tắt:

```bash
sudo lshw -short -sanitize
```

Tập trung vào CPU và bộ nhớ:

```bash
sudo lshw -class processor -class memory -sanitize
```

`-sanitize` giúp loại một số thông tin nhạy cảm như số serial và địa chỉ; vẫn cần đọc lại đầu ra trước khi chia sẻ vì phạm vi lọc không thay thế đánh giá nội dung. Không chạy dưới quyền quản trị có thể cho thông tin thiếu; ghi rõ cảnh báo thay vì coi mọi phần trống là phần cứng không tồn tại. Các tùy chọn được mô tả trong [tài liệu lshw](https://manpages.debian.org/bookworm/lshw/lshw.1.en.html).

Đối chiếu các dữ kiện:

- CPU logic và topology: ưu tiên cách kernel đang biểu diễn và lscpu.
- Module RAM, locator và chuỗi phần cứng: đối chiếu DMI và kết quả lshw.
- RAM dùng được: lấy free/meminfo tại thời điểm cụ thể.
- Tên bo mạch và BIOS: ghi nguồn firmware, không nâng độ tin cậy chỉ vì công cụ tổng hợp cũng in cùng chuỗi.

lshw dùng nhiều nguồn có thể trùng với các lệnh trước. Hai công cụ dùng chung DMI rồi cho cùng kết quả không loại trừ dữ liệu firmware sai.

Không bật thêm các phép dò hoặc quét bus chuyên sâu chỉ để làm báo cáo đầy hơn. Với thiết bị đặc thù hoặc nền tảng thiếu hỗ trợ, dùng quy trình được nền tảng khuyến nghị.

## 11. Giải thích chênh lệch trước khi kết luận

| Quan sát | Cách diễn giải ban đầu | Kiểm tra tiếp theo |
|---|---|---|
| lscpu có 16 CPU logic nhưng DMI nói một processor | DMI có thể mô tả một socket/gói CPU, còn kernel thấy các thread phần cứng. | Đọc socket, core và threads/core, không đếm chip từ CPU(s). |
| nproc thấp hơn số online | Tiến trình hoặc môi trường có giới hạn về CPU khả dụng. | Xem affinity và chính sách/cgroup liên quan, ghi phiên bản công cụ. |
| CPU MHz thấp hơn thông số quảng bá | Tần số có thể thay đổi theo nhu cầu và giới hạn hoạt động. | Xác định ý nghĩa trường và driver CPUFreq; không suy ra lỗi từ một mẫu. |
| DMI tổng module cao hơn MemTotal một chút | RAM lắp đặt và RAM kernel dùng được là hai lớp khác nhau. | Đối chiếu vùng dành riêng và log/triển khai, giữ đúng đơn vị. |
| MemFree thấp nhưng Available còn nhiều | Kernel dùng RAM cho cache và có phần có thể thu hồi. | Xem bối cảnh sử dụng nếu có triệu chứng, chưa kết luận thiếu thanh RAM. |
| DMI báo còn khe trống | Firmware khai báo một bản ghi chưa lắp module. | Xác minh sơ đồ khe và hỗ trợ chính hãng trước đề xuất nâng cấp. |
| Configured speed thấp hơn Speed | Cấu hình hoạt động được báo khác khả năng khai báo của module. | Đối chiếu CPU, tổ hợp RAM và firmware; không tự bật profile. |
| DMI hiển thị Default string hoặc tên hypervisor | Dữ liệu nhận diện chưa đủ hoặc là dữ liệu máy khách. | Ghi phạm vi, dùng thông tin triển khai/tài liệu nền tảng. |
| Có BIOS version nhưng không thấy EFI | Trường BIOS trong SMBIOS không xác định chế độ boot hiện tại. | Kiểm tra giao diện runtime và môi trường có bị giới hạn hay không. |
| fwupd không liệt kê một thiết bị | Chưa có dữ kiện fwupd về thiết bị đó. | Kiểm tra cách nhà cung cấp quản lý firmware; không coi là thiết bị không có firmware. |

Các tần số CPU không phải hằng số chung cho mọi thời điểm; hệ thống CPUFreq có các chính sách và driver điều chỉnh theo điều kiện. Xem [tài liệu CPU Performance Scaling](https://docs.kernel.org/admin-guide/pm/cpufreq.html).

Không dùng bản kiểm kê thay cho kiểm thử sức khỏe. Tìm được model CPU, thấy RAM trong DMI và đọc được phiên bản BIOS không chứng minh máy vượt qua kiểm tra tải, RAM không có lỗi hoặc firmware không có lỗ hổng.

## 12. Thực hành: tạo hồ sơ cấu hình có nguồn đối chiếu

### 12.1. Tình huống

Bạn được giao khảo sát một máy Ubuntu trước khi nhóm vận hành xem xét thay đổi tài nguyên. Nhiệm vụ hiện tại chỉ là ghi nhận cấu hình và những điều còn cần xác minh, chưa đề xuất mua linh kiện hoặc cập nhật firmware.

Có thể dùng máy thật hoặc VM. Với VM, hồ sơ phải ghi là thông tin máy khách, không dùng nó để lập danh sách thanh RAM hoặc bo mạch vật lý của host. Nếu thiếu công cụ hay quyền DMI, hoàn thành các phần có thể đọc và ghi rõ giới hạn.

### 12.2. Bước 1 — Xác định bối cảnh

Ghi thời điểm bằng date, bản Ubuntu, kernel, kiến trúc và loại môi trường như mục 2. Ghi các công cụ thực tế đã dùng và phiên bản nếu cần đối chiếu kết quả.

Không dùng hostname làm bằng chứng duy nhất cho danh tính phần cứng. Nếu quản lý tài sản có mã nội bộ, ghi theo quy trình của môi trường mà không đưa số định danh nhạy cảm vào bản chia sẻ công khai.

### 12.3. Bước 2 — Thu thập CPU

Chạy lscpu tổng hợp và bảng theo CPU, sau đó nproc và danh sách CPU được phép dùng. Báo cáo riêng:

- Model/kiến trúc được môi trường công bố.
- Socket, core và CPU logic theo topology.
- CPU online/offline.
- CPU khả dụng cho tiến trình và giới hạn chưa đối chiếu.
- NUMA/cache khi có liên quan và đọc được.

Nếu số liệu không phù hợp phép nhân đơn giản, dùng bảng theo CPU và ghi khác biệt. Không ép chỉnh cấu hình để làm các con số bằng nhau.

### 12.4. Bước 3 — Thu thập RAM

Ghi tổng kernel dùng được bằng đơn vị rõ ràng và trạng thái Available tại thời điểm lấy mẫu. Nếu có DMI, ghi từng bản ghi module cần thiết, locator, dung lượng, loại và tốc độ được báo.

Không đưa swap vào tổng RAM lắp đặt. Nếu tổng module khác MemTotal, ghi độ chênh và những nguồn cần xem thêm. Chưa gọi đó là mất RAM nếu chưa phân biệt phần dành riêng, đơn vị và phạm vi môi trường.

### 12.5. Bước 4 — Nhận diện hệ thống, bo mạch và firmware

Đọc các chuỗi được chọn, ghi model và revision. Ghi BIOS/UEFI vendor, version và release date theo nguồn.

Kiểm tra giao diện EFI của phiên hiện tại và Secure Boot nếu có công cụ phù hợp. Đánh dấu một trường không lấy được là “chưa xác định” hoặc “không áp dụng” với lý do; không điền 0 hoặc Disabled nếu chưa đo.

Nếu có fwupd, chỉ dùng danh sách thiết bị để bổ sung phiên bản. Không coi một thiết bị không được liệt kê là không có firmware.

### 12.6. Bước 5 — Đối chiếu và viết kết luận

Mẫu hồ sơ:

```text
Thời điểm và múi giờ:
Môi trường: vật lý / VM / container / khác / chưa xác định
Nguồn xác định môi trường:
Ubuntu, kernel, kiến trúc:
Công cụ và giới hạn quyền:

CPU:
  Model/kiến trúc được báo:
  Socket/core/CPU logic:
  Tập CPU online:
  CPU tiến trình được phép dùng:
  NUMA/cache nếu liên quan:
  Giới hạn chưa kiểm tra:

RAM:
  Tổng module theo DMI:
  RAM kernel dùng được và đơn vị:
  Available tại thời điểm thu thập:
  Locator/loại/tốc độ được khai báo:
  Chênh lệch và cách diễn giải:

Hệ thống và bo mạch:
  Manufacturer/product/revision:
  Nguồn DMI hoặc nguồn khác:
  Chuỗi không đáng tin cậy/chưa xác nhận:

Firmware:
  BIOS/UEFI vendor/version/date theo khai báo:
  Giao diện EFI của phiên hiện tại:
  Secure Boot:
  Microcode nếu có dữ liệu:
  Thiết bị firmware khác đã khảo sát:

Kết luận đã có bằng chứng:
Các mục chưa xác định:
Bước xác minh tiếp theo:
```

Các dòng trạng thái RAM hiện thời và CPU khả dụng cần thời điểm đo. Các chuỗi DMI cần ghi là dữ liệu firmware khai báo. Phần kết luận không đưa khuyến nghị thay phần cứng nếu chưa được giao nhiệm vụ và chưa có nguồn tương thích cụ thể.

## 13. Tình huống luyện đọc độc lập

Dữ kiện sau hoàn toàn giả định, chỉ dùng trong bài tập:

```text
Môi trường: máy trạm Ubuntu chạy trực tiếp, theo hồ sơ triển khai

lscpu:
  CPU(s): 16
  On-line CPU(s) list: 0-15
  Thread(s) per core: 2
  Core(s) per socket: 8
  Socket(s): 1

nproc:
  8

/proc/$$/status:
  Cpus_allowed_list: 0-7

DMI:
  DIMM_A1: 16 GB, DDR4, Speed 3200 MT/s, Configured 2933 MT/s
  DIMM_B1: 16 GB, DDR4, Speed 3200 MT/s, Configured 2933 MT/s
  DIMM_A2: No Module Installed
  DIMM_B2: No Module Installed
  Physical Memory Array: Maximum Capacity 64 GB

/proc/meminfo:
  MemTotal: 32800000 kB
  MemAvailable: 12582912 kB

Nhận diện:
  System product: Example Workstation
  Baseboard product: EX-BOARD
  Baseboard version: R1

Firmware:
  BIOS version: EX.1.20
  BIOS release date: 04/15/2024
  /sys/firmware/efi hiện diện
  mokutil: SecureBoot disabled
  fwupd không liệt kê System Firmware
```

Viết một kết luận 6–8 câu, phân biệt cấu hình và phần chưa thể khẳng định. Không bổ sung dữ kiện rằng firmware mới nhất là một phiên bản nào hoặc bo mạch hỗ trợ mọi bộ RAM 64 GB.

### Gợi ý đối chiếu

Một kết luận phù hợp có thể nêu:

1. Kernel báo một socket với tám core và 16 CPU logic đều online, phù hợp topology đồng nhất 2 thread/core của đề.
2. Tiến trình đang xét chỉ được phép chạy trên CPU 0–7; nproc=8 phù hợp với giới hạn này.
3. DMI khai báo hai module 16 GB theo nhãn đầu ra ở A1/B1, và hai bản ghi chưa lắp module.
4. MemTotal khoảng 31,28 GiB, còn MemAvailable tại mẫu khoảng 12 GiB; đây là các số liệu khác với tổng dung lượng module.
5. DMI báo tốc độ được cấu hình 2933 MT/s, thấp hơn Speed 3200 MT/s; chưa có bằng chứng lỗi RAM.
6. Phiên hiện tại có giao diện EFI nhưng Secure Boot được báo tắt, nên hai trạng thái đó phải ghi riêng.
7. Phiên bản và ngày BIOS là khai báo của firmware; chưa xác định nó có phải bản mới nhất hay phù hợp cần cập nhật.
8. fwupd không liệt kê System Firmware chưa phủ nhận firmware hệ thống tồn tại; cần tra hỗ trợ đúng sản phẩm/revision nếu có nhiệm vụ cập nhật.

Maximum Capacity 64 GB chỉ là dữ kiện hỗ trợ tra cứu. Chưa đủ cơ sở để khẳng định dùng được mọi tổ hợp module có tổng 64 GB.

## 14. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Đếm đúng CPU**

Một topology đồng nhất báo 2 socket, 12 core/socket và 2 thread/core, tất cả CPU online. Tính số CPU logic và số core theo dữ kiện. Vì sao không gọi kết quả CPU logic là số chip vật lý?

**Bài 2 — Chênh lệch nproc**

lscpu báo 32 CPU logic online, nproc báo 4. Một người kết luận 28 CPU đã hỏng. Bạn cần giải thích và kiểm tra lớp thông tin nào trước?

**Bài 3 — RAM lắp đặt và RAM dùng được**

DMI khai báo hai module 16 GiB, meminfo báo MemTotal 32800000 kB. Tính gần đúng MemTotal theo GiB. Chênh lệch có tự chứng minh một phần RAM bị hỏng không?

**Bài 4 — Tốc độ bộ nhớ**

Một module có Speed 3200 MT/s và Configured Memory Speed 2933 MT/s. Có thể nói RAM đang chạy 3200 MHz hoặc cần bật profile ngay không? Nêu cách ghi báo cáo phù hợp.

**Bài 5 — Hai công cụ cùng kết quả**

dmidecode và lshw đều báo model bo mạch là “Default string”. Một người cho rằng hai công cụ xác nhận model đó đáng tin cậy. Sai ở đâu?

**Bài 6 — UEFI và Secure Boot**

Máy có `/sys/firmware/efi`, mokutil báo SecureBoot disabled. Hai kết quả có mâu thuẫn không? Ngược lại, chỉ có thư mục `/boot/efi` thì kết luận được gì về chế độ boot hiện tại?

**Bài 7 — Firmware không hiện trong fwupd**

fwupdmgr get-devices không liệt kê System Firmware, nhưng DMI có BIOS version. Có phải DMI sai? Bước xác minh hợp lý tiếp theo là gì?

**Bài 8 — Máy ảo**

Trong VM, lscpu có model CPU giống host, DMI có tên bo mạch ảo và RAM là 8 GiB. Có thể lập báo cáo rằng host chỉ có 8 GiB RAM và đúng số socket máy khách không?

### Gợi ý đáp án

**Bài 1:** Có 24 core theo 2 × 12 và 48 CPU logic theo 2 × 12 × 2. Hai socket là hai gói/vị trí theo topology; CPU logic là đơn vị lập lịch, không phải mỗi dòng tương ứng một chip vật lý.

**Bài 2:** Chưa có bằng chứng hỏng CPU. Đối chiếu affinity, tập CPU được phép của tiến trình, giới hạn container/cgroup và phiên bản nproc. CPU online nhìn thấy và tài nguyên workload khả dụng là hai phạm vi khác nhau.

**Bài 3:** MemTotal xấp xỉ 31,28 GiB. Khác tổng danh định 32 GiB có thể do các vùng dành riêng và cách biểu diễn; cần đối chiếu thêm trước khi kết luận lỗi. Một bản kiểm kê cũng không chứng nhận RAM khỏe hay hỏng.

**Bài 4:** Không. MT/s và MHz không được dùng thay nhau mà bỏ ý nghĩa. Báo cáo ghi nguyên hai trường và đơn vị: module được khai báo Speed 3200 MT/s, cấu hình được báo 2933 MT/s. Muốn đổi cấu hình cần nhiệm vụ và tài liệu tương thích riêng.

**Bài 5:** Hai công cụ có thể cùng đọc dữ liệu DMI và lặp lại một chuỗi placeholder. Sự trùng khớp không xác minh độc lập model vật lý. Ghi dữ liệu chưa xác nhận, dùng hồ sơ triển khai hoặc nguồn chính hãng phù hợp.

**Bài 6:** Không mâu thuẫn: có thể boot UEFI trong khi Secure Boot tắt. Thư mục `/boot/efi` trên đĩa không tự chứng minh chế độ boot hiện tại. Cần xem giao diện runtime và phạm vi môi trường.

**Bài 7:** Không nhất thiết. fwupd chỉ liệt kê các thiết bị nó phát hiện qua plugin/cấu hình hiện có. Nếu cần xác minh hỗ trợ cập nhật, dùng đúng model và revision để tra tài liệu chính hãng hoặc quy trình nền tảng; chưa chạy cập nhật chỉ vì danh sách thiếu.

**Bài 8:** Không. Dữ liệu đang mô tả cấu hình mà máy khách được cung cấp. Model CPU giống host không làm RAM/topology ảo trở thành bản kiểm kê phần cứng host. Cần nguồn từ host hoặc quản trị nền tảng nếu nhiệm vụ yêu cầu.

## 15. Tiêu chí hoàn thành

Bản khảo sát đạt yêu cầu khi có các điểm sau:

- Có thời điểm, môi trường và nguồn xác định phạm vi.
- Phân biệt socket, core, CPU logic, online và CPU tiến trình khả dụng.
- Đọc topology theo bảng khi dữ liệu tổng hợp chưa đủ.
- Phân biệt RAM module, RAM kernel dùng được và Available hiện thời.
- Giữ đúng đơn vị và ghi rõ các phép đổi dung lượng.
- Ghi model/revision hệ thống và bo mạch theo nguồn thực tế, đánh dấu placeholder hoặc dữ liệu thiếu.
- Tách phiên bản BIOS/UEFI, chế độ boot, Secure Boot, microcode và firmware thiết bị.
- Không coi hai công cụ dùng cùng nguồn là xác minh vật lý độc lập.
- Nêu chênh lệch và bước cần kiểm tra thêm, không suy diễn thành lỗi hay tương thích nâng cấp.
- Giữ nguyên cấu hình máy và firmware trong suốt bài thực hành.
