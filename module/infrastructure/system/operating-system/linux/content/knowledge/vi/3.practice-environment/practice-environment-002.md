# Chuẩn bị CPU, RAM, dung lượng đĩa và khả năng ảo hóa

Một máy ảo Ubuntu có thể khởi động được nhưng vẫn không thích hợp để học: host thiếu RAM khi mở tài liệu, đĩa thật hết chỗ sau vài snapshot hoặc CPU liên tục bận khiến cả hai hệ chậm. Chuẩn bị môi trường là bài toán **chia tài nguyên cho host, các máy khách chạy đồng thời và phần dự phòng**, đồng thời xác minh công nghệ ảo hóa thực sự dùng được.

Bài học thuộc chương Môi trường thực hành của module Linux. Mục tiêu là lập một cấu hình khả thi cho việc cài Ubuntu, quản lý gói và kernel, cấu hình mạng, thử nâng cấp LTS trên máy ảo. Bài này hướng dẫn kiểm tra và lập kế hoạch; chưa yêu cầu bật tính năng hệ điều hành, đổi firmware hoặc tạo máy ảo.

## 1. Phân biệt host, guest và ba loại giới hạn

- **Host:** máy và hệ điều hành cung cấp tài nguyên cho nền tảng ảo hóa.
- **Guest:** hệ điều hành bên trong máy ảo, trong bài học là Ubuntu.
- **Hypervisor/nền tảng ảo hóa:** thành phần tổ chức CPU, RAM, lưu trữ và thiết bị ảo để guest chạy.

Cần phân biệt ba mức:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Điều kiện kỹ thuật | Thiếu thì nền tảng hoặc ảnh guest không dùng được theo cách dự kiến | Sai kiến trúc CPU; không có khả năng tăng tốc cần thiết |
| Mức đủ cài/khởi động | Có thể hoàn thành thao tác cơ bản trong điều kiện cụ thể | RAM tối thiểu cho một đường cài Server |
| Cấu hình thực hành | Đủ cho OS, công cụ, dữ liệu, cập nhật và người học sử dụng thuận tiện | VM Server với phần dư đĩa để cài gói và thử nâng cấp |

Không lấy mức tối thiểu của guest làm tổng yêu cầu cho cả máy. Host còn cần RAM, CPU và đĩa để chạy hệ điều hành, trình duyệt, IDE hoặc công cụ họp trực tuyến.

## 2. Chốt kiểu bài thực hành trước khi chia tài nguyên

| Kiểu môi trường | Tác vụ điển hình | Tài nguyên cần chú ý |
| --- | --- | --- |
| Một Ubuntu Server VM | Shell, APT/Snap, service, kernel và Netplan | RAM đủ cài, đĩa có dư cho gói, khả năng khôi phục |
| Một Ubuntu Desktop VM | GUI kết hợp terminal và ứng dụng desktop | RAM, đồ họa ảo, độ phân giải và mức dùng CPU |
| Hai Server VM | Thực hành kết nối, SSH, phân biệt client/server | Tổng RAM chạy đồng thời và mạng ảo |
| VM thử nâng cấp LTS | Chuyển phiên bản, đọc log và kiểm tra sau nâng cấp | Dung lượng đỉnh, backup/snapshot và thời gian thao tác |
| Máy Linux trong một VM lại tạo VM con | Thực hành hypervisor bên trong guest | Nested virtualization và tài nguyên cho cả hai lớp |

Chọn môi trường nhỏ nhất đáp ứng mục tiêu của bài. Với quản lý gói, kernel và mạng của Ubuntu, một Server VM đầy đủ thường phù hợp hơn container vì người học có thể kiểm soát boot và kernel của guest. WSL và container vẫn hữu ích cho một số tác vụ, nhưng không tự thay thế mọi bài thực hành hệ điều hành.

Số VM tồn tại trên đĩa khác số VM chạy cùng lúc. Có thể chuẩn bị nhiều VM nhưng chỉ bật một máy tại một thời điểm để giảm RAM và CPU cần dùng; tổng dung lượng lưu trữ vẫn phải tính cho tất cả VM được giữ.

## 3. Chuẩn bị CPU: kiến trúc trước, số vCPU sau

### 3.1. Chọn đúng kiến trúc ảnh

Trên PC dùng CPU Intel/AMD 64-bit, thường dùng ảnh Ubuntu `amd64` khi nền tảng hỗ trợ. Trên host ARM64, cần xem khả năng chạy guest ARM64 của công cụ được chọn; ảnh x86_64 có thể phải qua mô phỏng thay vì ảo hóa trực tiếp.

Ảo hóa hỗ trợ phần cứng và mô phỏng khác kiến trúc không phải cùng cơ chế, hiệu năng hoặc điều kiện hỗ trợ. Không chọn ISO chỉ vì tên có “64-bit” mà bỏ qua kiến trúc cụ thể.

Cũng cần phân biệt CPU thật và thông tin CPU nhìn thấy trong VM. Nếu đang kiểm tra từ một guest, các khả năng được báo cáo có thể đã bị host che hoặc giới hạn.

### 3.2. Nhân vật lý, luồng logic và vCPU

- **Nhân vật lý** là tài nguyên xử lý phần cứng của CPU.
- **Luồng logic** là bộ xử lý logic hệ điều hành nhìn thấy, có thể nhiều hơn số nhân nhờ SMT.
- **vCPU** là bộ xử lý ảo guest sử dụng; nền tảng lên lịch thực thi chúng trên host.

Cấp 4 vCPU không có nghĩa dành riêng 4 nhân vật lý cho VM. Nhiều vCPU cũng không tự làm ứng dụng nhanh hơn nếu workload không song song hoặc host đang thiếu tài nguyên.

Với VM Server học cơ bản, **2 vCPU** là điểm khởi đầu thực tế trên host đủ khả năng; đây là cấu hình đề xuất cho bài học, không phải mức tối thiểu chính thức của mọi Ubuntu. Desktop hoặc công việc build có thể cần đánh giá thêm.

### 3.3. Chừa khả năng phản hồi cho host

Không cần cấp mọi luồng logic cho một VM chỉ vì giao diện cho phép. Trình duyệt và hệ điều hành host vẫn phải được lập lịch. Trên host nhiều nhân, có thể bắt đầu vừa phải rồi tăng khi số liệu cho thấy guest thiếu CPU trong khi host còn khả năng.

Tổng vCPU được cấu hình lớn hơn số luồng host có thể là một thiết kế overcommit có chủ đích trong môi trường quản trị, nhưng với bài học cơ bản, việc dùng số vCPU vừa phải và tránh nhiều tải CPU đồng thời giúp kết quả dễ chẩn đoán hơn.

Không dùng quy tắc “mỗi vCPU tương đương một luồng host” làm bảo đảm hiệu năng. Tần số, kiến trúc, giới hạn nhiệt và các workload đồng thời đều ảnh hưởng kết quả.

## 4. Chuẩn bị RAM: tính cả đỉnh sử dụng

### 4.1. Ngân sách RAM cho một máy học tập

Một mô hình lập kế hoạch đơn giản:

```text
RAM cho host và ứng dụng thường dùng
+ tổng RAM dự kiến cho các VM chạy đồng thời
+ overhead của nền tảng và phần dự phòng
<= RAM vật lý có thể sử dụng trên host
```

RAM danh nghĩa trên nhãn máy có thể khác một chút tổng khả dụng vì phần cứng và firmware sử dụng một phần. Nên dựa vào số liệu host báo cáo.

Đo mức dùng host trong tình huống gần buổi học: mở trình duyệt và các ứng dụng cần thiết, không chỉ đo khi máy vừa khởi động trống. Sau đó chừa phần dự phòng cho tác vụ đột xuất và bộ nhớ đệm.

### 4.2. Cấu hình tham khảo cho guest

Các giá trị sau là **điểm bắt đầu cho lab**, cần điều chỉnh theo phiên bản Ubuntu, đường cài và workload:

| Guest | RAM gợi ý để bắt đầu | Đĩa ảo gợi ý | CPU gợi ý |
| --- | --- | --- | --- |
| Ubuntu Server cho bài cơ bản | 2–4 GiB | 30–40 GiB | 2 vCPU |
| Ubuntu Server có thêm ứng dụng hoặc thử nâng cấp | 4 GiB trở lên khi workload cần | 40–60 GiB hoặc tính theo dữ liệu | 2 vCPU rồi đo |
| Ubuntu Desktop | Theo yêu cầu bản đích; có thể bắt đầu 6–8 GiB trên host đủ RAM | 40–60 GiB cho lab thông thường | 2–4 vCPU tùy host |

Không áp bảng cho workload cơ sở dữ liệu lớn hoặc bài build nặng mà không tính lại. Ví dụ, tại thời điểm biên soạn, [trang tải Ubuntu Desktop](https://ubuntu.com/download/desktop) nêu 6 GB RAM và 25 GB đĩa cho các bản Desktop được liệt kê; các thông số phải được đối chiếu với đúng ảnh sẽ dùng. [Tài liệu yêu cầu hệ thống Ubuntu](https://ubuntu.com/os/docs/latest/reference/hardware/system-requirements/) cũng phân biệt đường cài Server và mức tài nguyên đề xuất.

Giá trị GB trên trang sản phẩm và GiB trong công cụ không hoàn toàn giống nhau. Bảng lab dùng GiB để lập ngân sách; nếu giao diện hypervisor dùng MiB thì 2 GiB = 2048 MiB, 4 GiB = 4096 MiB và 8 GiB = 8192 MiB.

### 4.3. RAM động không xóa được giới hạn vật lý

Một số hypervisor hỗ trợ RAM động, ballooning hoặc các cơ chế tối ưu khác. Chúng cần sự hỗ trợ và cấu hình phù hợp, không tạo ra bộ nhớ vật lý vô hạn.

Nếu muốn guest có thể dùng tới một mức tối đa, phải có kế hoạch cho thời điểm nhiều guest cùng tăng nhu cầu. Với lab đầu tiên, cấp RAM cố định dễ hiểu hơn, trừ khi bài học đang nghiên cứu trực tiếp cơ chế cấp phát động.

Swap/pagefile có thể hỗ trợ hệ thống khi áp lực RAM, nhưng không tương đương RAM về tốc độ. Host và guest cùng phải đưa dữ liệu ra đĩa có thể khiến môi trường chậm mạnh; không dùng swap làm lý do cấp VM quá khả năng vật lý.

## 5. Chuẩn bị đĩa: hai lớp dung lượng phải cùng đủ

### 5.1. Đĩa guest và filesystem host

Ví dụ một VM có đĩa ảo dung lượng logic 40 GiB:

- Guest nhìn thấy thiết bị có giới hạn logic 40 GiB và chia thành phân vùng/filesystem.
- Host giữ tệp hoặc đối tượng lưu trữ biểu diễn đĩa đó.
- Nếu là đĩa thin/dynamic, tệp ban đầu có thể nhỏ hơn nhiều và tăng dần khi ghi.

Tệp đang chiếm 7 GiB trên host không chứng minh VM chỉ cần 7 GiB lâu dài. Khi guest cài thêm gói, cập nhật hoặc sinh log, dung lượng host có thể tăng.

Xóa tệp trong guest cũng không bảo đảm tệp đĩa ảo trên host tự nhỏ ngay. Việc thu hồi phụ thuộc định dạng, discard/trim, nền lưu trữ và thao tác công cụ.

### 5.2. Ngân sách lưu trữ

Tính riêng:

```text
Ảnh ISO và tệp tải cần giữ
+ đĩa VM dự kiến thực dùng / giới hạn phải dự phòng
+ snapshot hoặc checkpoint
+ bản export/backup cục bộ nếu có
+ khoảng trống cho host, cập nhật và thao tác gộp ảnh
```

Snapshot có thể tạo tệp ghi sai khác. Nhiều snapshot không nhất thiết sao toàn bộ đĩa mỗi lần, nhưng cũng không miễn phí dung lượng. Snapshot có bộ nhớ hoặc trạng thái chạy còn có thể lưu thêm nội dung RAM. Việc merge hoặc xử lý chuỗi ảnh có thể cần khoảng trống tạm thời và thời gian.

Không dùng một tỷ lệ cố định cho mọi snapshot. Dung lượng phụ thuộc lượng ghi sau snapshot, loại nền lưu trữ và trạng thái được lưu. Đọc cơ chế của công cụ và theo dõi dung lượng thực tế; [tài liệu VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.1/user/vboxmanage.html) minh họa sự khác nhau giữa dung lượng logic, tệp động và ảnh sai khác.

### 5.3. Nơi lưu VM phải phù hợp công việc

Ưu tiên ổ có độ trễ và độ tin cậy phù hợp; SSD thường thuận tiện cho cài gói và nhiều thao tác I/O nhỏ. Nếu dùng ổ ngoài, kiểm tra kết nối ổn định, filesystem và dung lượng trống của chính ổ đó.

Không đặt ảnh VM đang chạy trong thư mục đồng bộ hoặc backup tự động mà chưa biết công cụ có hỗ trợ tệp đang mở và tính nhất quán hay không. Một bản sao của đĩa giữa lúc VM đang ghi chưa chắc khôi phục được ứng dụng đúng trạng thái.

Giới hạn kích thước tệp của filesystem, quota và chính sách thư mục cũng có thể làm đĩa động không tăng được dù toàn ổ trông còn chỗ. Khi lỗi, kiểm tra lớp host và guest riêng.

## 6. Khả năng ảo hóa: kiểm tra theo nhiều lớp

Trên host x86, có thể gặp các tên Intel VT-x/VMX hoặc AMD-V/SVM cho hỗ trợ ảo hóa CPU; các yêu cầu bổ sung như SLAT tùy nền tảng. Tính năng IOMMU/VT-d phục vụ ánh xạ I/O và một số trường hợp passthrough, không phải cùng khái niệm với ảo hóa CPU.

Không bắt buộc bật mọi tùy chọn có chữ “virtualization” để chạy một VM Ubuntu thông thường. Cần đối chiếu yêu cầu công cụ cụ thể.

### Bốn lớp cần xác nhận

| Lớp | Câu hỏi | Dữ kiện ví dụ |
| --- | --- | --- |
| CPU | Có khả năng cần thiết không? | Model CPU, VM monitor extensions, kiến trúc |
| Firmware | Khả năng đó đã được bật hoặc cung cấp chưa? | Tùy chọn BIOS/UEFI, trạng thái hệ điều hành đọc được |
| Host và hypervisor | OS, edition, driver và backend có tương thích không? | Tài liệu phiên bản hypervisor, quyền sử dụng thiết bị |
| Thực thi | Một VM thử có chạy với backend dự kiến không? | Thông báo nền tảng, cấu hình và trạng thái VM thử |

Có cờ CPU không đủ chứng minh công cụ dùng được tăng tốc. Ngược lại, việc một công cụ không báo cờ có thể do hypervisor đang che khả năng hoặc môi trường đang ở trong VM.

## 7. Kiểm tra host Windows bằng công cụ chỉ đọc

Các bước dưới đây thu thập dữ kiện, không bật hay tắt Hyper-V hoặc thay BIOS/UEFI.

### 7.1. CPU và trạng thái ảo hóa

Trong PowerShell:

```powershell
Get-CimInstance -ClassName Win32_Processor |
    Select-Object Name, NumberOfCores, NumberOfLogicalProcessors,
        VMMonitorModeExtensions, VirtualizationFirmwareEnabled,
        SecondLevelAddressTranslationExtensions
```

Các trường giúp xem nhân/luồng và khả năng ảo hóa được Windows báo cáo. Ý nghĩa thuộc tính được mô tả trong [Win32_Processor của Microsoft](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-processor). Trạng thái báo cáo có thể phụ thuộc môi trường, nhất là khi hypervisor đã hoạt động hoặc hệ đang là guest; không dùng riêng một giá trị `False` làm kết luận cuối cùng.

Có thể chạy thêm:

```powershell
systeminfo.exe
```

Đọc phần yêu cầu Hyper-V hoặc thông báo đã phát hiện hypervisor. Khi hypervisor đã được phát hiện, báo cáo có thể không còn trình bày mọi yêu cầu dưới dạng Yes/No. Điều đó khác với kết luận CPU không hỗ trợ ảo hóa.

[Microsoft mô tả yêu cầu Hyper-V](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/host-hardware-requirements) gồm các điều kiện CPU, firmware và RAM. Điều kiện của Hyper-V không phải điều kiện duy nhất cho mọi công cụ VM trên Windows; cũng cần đọc yêu cầu của công cụ được chọn và edition Windows.

### 7.2. RAM tổng và bộ nhớ hiện có

```powershell
$labHostSystem = Get-CimInstance -ClassName Win32_ComputerSystem
$labHostOs = Get-CimInstance -ClassName Win32_OperatingSystem
[pscustomobject]@{
    TotalRAMGiB = [math]::Round($labHostSystem.TotalPhysicalMemory / 1GB, 2)
    FreePhysicalGiB = [math]::Round($labHostOs.FreePhysicalMemory / 1MB, 2)
}
```

PowerShell dùng các hậu tố nhị phân trong phép chia này; `FreePhysicalMemory` từ lớp WMI được báo theo kilobyte. Giá trị chỉ là ảnh chụp thời điểm đọc, không bảo đảm phần RAM đó luôn trống suốt buổi học.

Có thể dùng Task Manager để quan sát trong vài phút với các ứng dụng học tập đang mở. Không lấy phần “free” tại một giây làm toàn bộ khả năng cấp phát.

### 7.3. Dung lượng volume sẽ chứa VM

```powershell
Get-Volume |
    Select-Object DriveLetter, FileSystem, HealthStatus,
        @{Name='SizeGiB'; Expression={[math]::Round($_.Size / 1GB, 2)}},
        @{Name='FreeGiB'; Expression={[math]::Round($_.SizeRemaining / 1GB, 2)}}
```

Chọn volume thực sự định lưu VM, ISO và backup. Tổng dung lượng còn trên một ổ khác không giải quyết việc volume chứa ảnh VM bị đầy. `HealthStatus` ở đây không thay thế mọi phép kiểm tra sức khỏe phần cứng.

### 7.4. Nếu khả năng ảo hóa chưa sẵn sàng

Ghi nguyên thông báo, model CPU, phiên bản Windows và phiên bản hypervisor dự định dùng. Đọc tài liệu về backend tương thích và firmware của nhà sản xuất trước khi thay đổi.

Không vô hiệu hóa hàng loạt Hyper-V, WSL, VBS hay tính năng bảo vệ chỉ vì một hướng dẫn cũ nói “các hypervisor không chạy chung”. Khả năng tương tác tùy phiên bản và backend; thay đổi có thể ảnh hưởng các công cụ đang dùng. Bài này dừng ở việc xác định dữ kiện và kế hoạch cấu hình cần thiết.

## 8. Kiểm tra host Linux

### 8.1. CPU, RAM và ổ đĩa

```bash
lscpu
free -h
lsblk -o NAME,TYPE,SIZE,ROTA,FSTYPE,MOUNTPOINTS
df -h /duong/dan/thu-muc-se-luu-vm
```

Đường dẫn ở dòng cuối là mẫu, cần thay bằng thư mục hoặc filesystem thật. `lscpu` trên guest mô tả CPU ảo mà guest thấy. Cột `ROTA` cũng có thể chịu ảnh hưởng lớp lưu trữ/ảo hóa, không đủ để xác định chắc loại ổ vật lý.

Với `free`, đọc cả `available` theo bối cảnh thay vì chỉ nhìn RAM hoàn toàn trống. Dung lượng đĩa trong `df` là filesystem đang gắn; `lsblk` còn giúp phân biệt thiết bị và phân vùng.

### 8.2. Khả năng tăng tốc KVM

Trên host x86 có thể tìm dấu hiệu trong thông tin CPU:

```bash
lscpu | grep -E 'Architecture|CPU\(s\)|Virtualization|Hypervisor'
ls -l /dev/kvm
```

Các nhãn của `lscpu` có thể khác theo locale. Nếu cần đầu ra tiếng Anh ổn định cho bộ lọc:

```bash
LC_ALL=C lscpu | grep -E 'Architecture|CPU\(s\)|Virtualization|Hypervisor'
```

`/dev/kvm` tồn tại là một dấu hiệu quan trọng với KVM, nhưng vẫn cần xem quyền và khả năng nền tảng truy cập thiết bị. Không đổi quyền thiết bị sang mọi người được đọc/ghi chỉ để bỏ qua một lỗi quyền.

Nếu lệnh `kvm-ok` đã có sẵn:

```bash
kvm-ok
```

Lệnh thuộc gói `cpu-checker`, giúp kiểm tra điều kiện KVM trong môi trường hiện tại. [Hướng dẫn QEMU của Ubuntu](https://ubuntu.com/server/docs/virtualization-qemu/) mô tả cách kiểm tra này. Nếu chưa có công cụ, ghi nhận; không cần cài gói chỉ để hoàn tất phần thu thập thông tin.

Không có `/dev/kvm` có thể liên quan driver, firmware, quyền cung cấp của môi trường hoặc việc máy đang là VM. Cần kiểm tra theo lớp, không kết luận ngay CPU đã quá cũ.

## 9. Nested virtualization và môi trường hạn chế

Nested virtualization là chạy một hypervisor trong guest để tạo guest tiếp theo. Nó cần host ngoài cùng cùng công cụ cung cấp các khả năng phù hợp vào guest bên trong, đồng thời nằm trong phạm vi sản phẩm hỗ trợ.

```text
Máy vật lý và hypervisor ngoài cùng
        └── VM học tập có hypervisor bên trong
                └── VM con
```

Nếu chỉ cần học Ubuntu trong một VM, thường không cần nested virtualization. Nếu bài yêu cầu dựng KVM trong Ubuntu mà Ubuntu đó đang chạy bên trong một VM khác, thì đây là điều kiện phải kiểm tra riêng. [Tài liệu kernel về nested guests](https://docs.kernel.org/virt/kvm/x86/running-nested-guests.html) giải thích mô hình nhiều lớp này.

Trên máy cloud, máy phòng học hoặc thiết bị do tổ chức quản lý, người học có thể không tự bật được khả năng đó. Phương án phù hợp có thể là dùng VM được chuẩn bị sẵn, chuyển sang host khác hoặc thay cách thực hành. Không xem việc thiếu quyền thay firmware là lý do tự tìm cách vượt chính sách của môi trường.

## 10. Bài toán ngân sách tài nguyên

Các ca dưới đây là dữ kiện giả định độc lập dùng để luyện tính, không phải yêu cầu cấu hình chính thức. Mọi đơn vị dung lượng đều là GiB; phần CPU chỉ dùng để lập kế hoạch ban đầu, không phải benchmark.

### Ca A — Hai Server VM trên host 16 GiB RAM

**Dữ kiện:** host có 16 GiB RAM khả dụng, 8 luồng logic và 150 GiB trống trên volume lưu lab. Ngân sách host cùng trình duyệt là 6 GiB RAM; overhead và dự phòng là 2 GiB. Mỗi Server VM được cấp 2 GiB RAM, 2 vCPU và đĩa động tối đa 35 GiB. Giữ hai VM, bộ ISO chung 6 GiB, dự phòng snapshot 20 GiB và giữ 30 GiB trống cho host cùng thao tác tạm thời.

**Yêu cầu:** kiểm tra kế hoạch hai VM chạy đồng thời theo RAM và ngân sách đĩa đã đặt.

**Tự đối chiếu:**

```text
RAM dự kiến = 6 + 2 + 2 + 2 = 12 GiB
RAM còn trong ngân sách = 16 - 12 = 4 GiB

Đĩa dự kiến = 2 × 35 + 6 + 20 + 30 = 126 GiB
Khoảng còn lại = 150 - 126 = 24 GiB
```

Kế hoạch nằm trong hai ngân sách giả định. Tổng 4 vCPU cho hai VM không có nghĩa đã dành riêng 4 luồng, nên vẫn phải quan sát host khi chạy tác vụ thật. Ngân sách snapshot 20 GiB là giới hạn dự trù cho ca, không bảo đảm snapshot không bao giờ lớn hơn.

### Ca B — Desktop VM trên host 8 GiB RAM

**Dữ kiện:** host có 8 GiB RAM khả dụng; host và các ứng dụng học thường dùng cần ngân sách 4 GiB; overhead và dự phòng là 1 GiB. Guest Desktop đích dự kiến cần cấp 6 GiB.

**Tự đối chiếu:** tổng dự kiến là 4 + 1 + 6 = **11 GiB**, vượt 3 GiB so với RAM host. Đĩa còn nhiều không giải quyết được thiếu RAM này.

Phương án cần đánh giá: dùng Server VM nếu bài không cần GUI, giảm ứng dụng host theo đo đạc thật, dùng một host khác hoặc nâng RAM nếu khả thi. Không tự giảm guest Desktop xuống một mức thấp hơn yêu cầu của bản đích rồi tuyên bố đã đạt kế hoạch.

### Ca C — Đĩa động lớn hơn chỗ thật còn lại

**Dữ kiện:** volume host còn 45 GiB; VM có đĩa động logic 80 GiB, hiện tệp ảnh dùng 15 GiB. Sắp thử nâng cấp và dự kiến guest sẽ ghi thêm 20 GiB; snapshot có thể cần thêm ngân sách 15 GiB; cần giữ 15 GiB khoảng trống cho host.

**Tự đối chiếu:** nhu cầu thêm theo kế hoạch là 20 + 15 + 15 = **50 GiB**, lớn hơn 45 GiB đang trống. Không cộng lại 15 GiB tệp hiện có vì con số 45 GiB đã là chỗ trống sau khi tệp đó tồn tại.

Kế hoạch chưa đủ 5 GiB theo giả định, còn chưa kể biến động ngoài dự kiến. Đĩa logic 80 GiB không đặt chỗ miễn phí trên host. Cần chuyển/làm lại ngân sách lưu trữ trước bài nâng cấp; không chờ lỗi ghi mới xử lý.

## 11. Dấu hiệu thiếu tài nguyên và cách kiểm tra đúng lớp

| Hiện tượng | Các khả năng cần xét | Kiểm tra tiếp |
| --- | --- | --- |
| Host chậm ngay khi bật VM | Áp lực RAM, CPU hoặc I/O | Quan sát host và guest cùng thời điểm |
| Guest báo hết đĩa nhưng host còn chỗ | Filesystem/phân vùng guest đầy | `df`, `lsblk` trong guest |
| Tệp ảnh không tăng được | Volume host đầy, quota, giới hạn tệp hoặc quyền | Dung lượng và log ở host |
| VM báo thiếu VT-x/AMD-V hoặc tăng tốc không dùng được | Firmware, hypervisor/backend, nested virtualization | Yêu cầu công cụ và dữ kiện từng lớp |
| VM chạy nhưng rất chậm | Mô phỏng phần mềm, sai kiến trúc, thiếu tài nguyên hoặc I/O | Backend tăng tốc và workload thực tế |
| Cấp thêm vCPU nhưng không nhanh hơn | Workload ít song song hoặc host tranh chấp | Mức dùng CPU, thời gian tác vụ và cấu hình trước/sau |

Không tăng đồng thời mọi tài nguyên để thử sửa. Thay một thông số có căn cứ, quan sát lại và giữ ghi chép sẽ giúp hiểu nguyên nhân. Nếu môi trường ổn định với cấu hình nhỏ hơn, không cần tiếp tục tăng chỉ vì host còn một ít tài nguyên trống.

## 12. Phiếu chuẩn bị trước khi tạo VM

| Mục | Nội dung người học cần ghi |
| --- | --- |
| Host | OS/edition, model CPU, nhân/luồng, kiến trúc |
| RAM | Tổng khả dụng, ngân sách host, guest đồng thời và dự phòng |
| Đĩa | Volume lưu VM, dung lượng trống, ISO, ảnh VM, snapshot/backup và khoảng dư |
| Ảo hóa | Công cụ cùng phiên bản dự định dùng, bằng chứng khả năng CPU/firmware/backend |
| Guest | Bản Ubuntu, loại ảnh, kiến trúc và yêu cầu đã đối chiếu |
| Cấu hình VM | vCPU, RAM, dung lượng logic, kiểu cấp phát đĩa |
| Phạm vi bài học | Một VM hay nhiều VM; có cần GUI hoặc nested virtualization không |
| Khôi phục | Nơi giữ bản sao, cách trở lại mốc tốt và dữ liệu phải bảo vệ |
| Phần chưa xác minh | Thông báo lỗi, tài liệu hoặc kiểm thử còn cần bổ sung |

Điều kiện để chuyển sang tạo VM là có cấu hình nằm trong ngân sách, chọn đúng kiến trúc ảnh và xác định nền tảng ảo hóa phù hợp host. Một thông tin chưa rõ phải được ghi là chưa rõ; không tự đánh dấu hỗ trợ tăng tốc chỉ vì CPU có nhiều nhân.

## 13. Tự kiểm tra

1. **Host 8 GiB RAM có nghĩa có thể cấp toàn bộ 8 GiB cho guest không?** Không; host, ứng dụng, overhead và dự phòng vẫn cần bộ nhớ.
2. **Đĩa động 60 GiB hiện chỉ dùng 8 GiB có nghĩa chỉ cần dự phòng 8 GiB không?** Không; cần tính mức tăng và các ảnh snapshot/backup theo kế hoạch.
3. **Có cờ VMX/SVM đủ chứng minh mọi hypervisor chạy được không?** Không; còn firmware, OS/backend, quyền và môi trường thực thi.
4. **VT-d/IOMMU có phải cùng tính năng với VT-x/AMD-V không?** Không; cần phân biệt ảo hóa CPU với chức năng I/O liên quan.
5. **Có thể lấy số luồng logic bằng số vCPU để bảo đảm không tranh chấp không?** Không; vCPU được lên lịch cùng host, workload và đặc điểm phần cứng vẫn ảnh hưởng.
6. **Cài KVM bên trong một VM có cần điều kiện khác chạy một Ubuntu guest thông thường không?** Có; cần xác minh nested virtualization và phạm vi hỗ trợ của các lớp.
7. **VM guest còn đĩa trống có loại trừ nguy cơ đầy đĩa host không?** Không; đây là hai lớp dung lượng độc lập cần cùng được kiểm tra.

Chuẩn bị tốt tạo ra một môi trường có giới hạn rõ và đủ khoảng dư cho lỗi học tập. Khi CPU, RAM, lưu trữ và khả năng ảo hóa được xác minh theo các lớp, những bài quản lý kernel, gói và nâng cấp Ubuntu sẽ dễ quan sát, khôi phục và giải thích hơn.