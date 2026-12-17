# Cập nhật kernel Ubuntu qua gói và xác nhận sau khởi động

Cài thành công một gói kernel chưa chứng minh máy đang chạy kernel mới. Gói được ghi xuống hệ thống, còn kernel hiện tại tiếp tục phục vụ cho đến khi máy được khởi động theo đường boot thích hợp.

Một lần cập nhật chỉ được coi là hoàn tất theo mục tiêu vận hành khi bạn đã nối đủ ba mốc:

```text
Đúng gói kernel mục tiêu đã được cấu hình thành công
                         |
Máy đã boot vào đúng kernel dự định
                         |
Phần cứng, mạng, lưu trữ và dịch vụ cần thiết hoạt động sau boot
```

Bài học dùng Ubuntu cài theo cơ chế gói APT/dpkg trên máy thật hoặc VM có kernel được hệ điều hành đó quản lý. Container Linux thông thường dùng kernel của host, nên không áp một lệnh cài kernel trong container rồi mong thay kernel host.

Các số kernel, tên máy và đầu ra trong tình huống là dữ liệu giả định, không phải danh sách version hiện có trên kho Ubuntu. Phần thực hành chỉ khảo sát và mô phỏng; các lệnh cài và reboot được giải thích theo điều kiện áp dụng, không yêu cầu thực hiện trên máy thật trong bài tập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kernel đang chạy, gói image theo version và metapackage theo dõi dòng cập nhật.
- Xác định đúng series Ubuntu, kiến trúc, flavor và dòng kernel của máy.
- Đọc candidate/dependency và mô phỏng kế hoạch APT trước khi thay đổi.
- Kiểm tra dung lượng, trạng thái package, DKMS, Secure Boot và đường phục hồi.
- Hiểu vai trò initramfs và bootloader trong giao dịch cài kernel.
- Lập lịch reboot có kiểm soát sau khi đủ điều kiện.
- Xác nhận đúng kernel đã boot và kiểm tra chức năng thay vì chỉ nhìn thông báo reboot.
- Xử lý trường hợp boot lại vẫn chạy kernel cũ hoặc có lỗi sau boot bằng bằng chứng phù hợp.

## 1. Ba trạng thái thường bị gộp nhầm

| Trạng thái | Bằng chứng tiêu biểu | Chưa chứng minh điều gì? |
|---|---|---|
| Kho/chỉ mục có bản phù hợp | apt-cache policy, metadata nguồn | Gói đã được cài |
| Gói image/modules đã cấu hình | Trạng thái dpkg, log giao dịch, dữ liệu boot liên quan | Kernel mới đang chạy |
| Kernel đã được boot | uname, mốc boot, journal của boot hiện tại | Mọi driver và dịch vụ đều khỏe |

Ví dụ giả định:

```text
Kernel đang chạy:                 6.8.0-91-generic
Image mới đã cài và configure:    linux-image-6.8.0-92-generic
Kernel dự định chạy sau reboot:   6.8.0-92-generic
```

Ngay sau cài, uname -r vẫn là 6.8.0-91-generic là điều bình thường. Bạn chưa chuyển kernel đang chạy chỉ vì một file vmlinuz mới có trên disk.

Ngược lại, máy vừa reboot có thể vẫn chọn kernel cũ vì cấu hình boot. “Đã khởi động lại” và “đã vào đúng kernel” phải được kiểm chứng riêng.

### Version package khác release string của kernel

Trong tên gói có phần release/flavor; bản thân package còn có trường Version với revision đóng gói của Ubuntu.

Không mặc định chuỗi Version từ dpkg phải trùng từng ký tự với uname -r. Đối chiếu đúng quan hệ giữa tên image, phiên bản gói và release kernel.

Khi ghi biên bản, giữ toàn bộ chuỗi cần thiết, không cắt suffix flavor chỉ vì phần đầu số giống nhau.

### Cập nhật kernel khác nâng bản Ubuntu

Một bản vá kernel được phân phối cho series hiện tại không tự nâng Ubuntu sang một series LTS mới.

Chuyển GA sang HWE, đổi cloud flavor hoặc dùng OEM kernel cũng là thay đổi dòng/chính sách kernel cần chủ đích riêng; không xem mọi thay đổi là cùng loại “cập nhật nhẹ”.

Bài tập trung vào cập nhật qua dòng gói Ubuntu phù hợp hiện tại, không biên dịch kernel, cài mainline thử nghiệm hoặc nâng release hệ điều hành.

## 2. Image theo version và metapackage

Một hệ gói kernel thường có các vai trò như sau, tùy dòng/flavor:

| Nhóm | Vai trò |
|---|---|
| Gói image gắn release cụ thể | Chứa kernel image cho một release/flavor |
| Gói modules liên quan | Cung cấp module tương ứng của kernel đó |
| Gói headers liên quan | Phục vụ build module hoặc nhu cầu phát triển tương ứng |
| Metapackage | Phụ thuộc vào các gói của dòng kernel được theo dõi |
| Boot/initramfs tooling và hook | Chuẩn bị các thành phần boot phù hợp khi cài |

Đây là mô hình vai trò, không phải mọi Ubuntu đều có cùng bộ tên gói hoặc cách chia module.

### Vì sao metapackage quan trọng?

Metapackage thường chứa ít nội dung trực tiếp nhưng dependency của nó trỏ tới bản kernel thích hợp trong dòng được theo dõi. Khi dependency được cập nhật, package manager biết cần có image/modules/headers liên quan mới.

Ubuntu gọi nhóm linux-meta theo ý nghĩa này trong [Kernel glossary](https://ubuntu.com/kernel/docs/reference/glossary/).

Nếu chỉ cài một image có tên gắn release rồi bỏ metapackage theo dõi, máy có thể không tiếp tục nhận các image có tên release mới qua đường bạn mong đợi.

Không tự gỡ metapackage vì thấy dung lượng nó nhỏ hoặc nghĩ “đã có image nên không cần nữa”.

### Đổi ABI có thể tạo tên package mới

Giả sử đã có linux-image-6.8.0-91-generic; bản tiếp theo của dòng có tên linux-image-6.8.0-92-generic.

Đây là package có tên mới, không chỉ một lần thay Version cho cùng tên cũ. Điều đó giải thích vì sao một thao tác upgrade có chính sách không thêm package mới có thể giữ lại một cập nhật kernel.

Không dùng kept back làm lý do lập tức đổi sang full-upgrade. Trước tiên đọc metapackage, dependency và kế hoạch thật.

### Image cũ có thể được giữ để phục hồi boot

Nhiều kernel image có thể tồn tại song song. Kernel đang chạy chỉ là một trong những lựa chọn được boot.

Giữ ít nhất một đường boot đã được kiểm chứng phù hợp kế hoạch phục hồi trong lúc đánh giá kernel mới. Không gỡ kernel đang chạy hoặc bản duy nhất đã biết tốt trước khi xác nhận đợt mới.

Kernel cũ có thể thiếu bản vá cần có, nên nó là phương án khôi phục tạm thời có theo dõi, không phải cách trì hoãn cập nhật vô thời hạn.

## 3. Chọn đúng dòng kernel cho máy

Ubuntu có các dòng/flavor phục vụ mục đích khác nhau, chẳng hạn generic, HWE, cloud, OEM hoặc real-time theo nền tảng và gói hỗ trợ.

Không có một lệnh cài linux-generic phù hợp mọi máy Ubuntu. Trước hết xác định máy đang theo dòng nào và vì sao.

### GA, HWE và vòng đời hỗ trợ

GA thường gắn với dòng kernel cơ sở của bản phát hành; HWE cung cấp đường hardware enablement theo chính sách của LTS. Chi tiết availability và vòng đời thay đổi theo series.

Đọc dòng phù hợp trong [Ubuntu kernel lifecycle and enablement stack](https://ubuntu.com/kernel/lifecycle) trước khi đề xuất đổi dòng. Không lấy tên metapackage HWE của một LTS rồi dùng cho LTS khác.

Một bản kernel có số upstream cao hơn không tự là lựa chọn được hỗ trợ tốt hơn cho workload/thiết bị cụ thể.

### Cloud và thiết bị chuyên biệt

Image cloud có thể theo metapackage dành cho nền tảng đó. Các dòng này có cấu hình/tích hợp riêng và mô hình rolling hoặc phụ thuộc series theo tài liệu cloud.

Không thay cloud kernel bằng generic chỉ để lệnh ví dụ chạy. Xác minh đường cập nhật được nhà cung cấp và Ubuntu hỗ trợ cho image thật. [Ubuntu — Kernels on the cloud](https://ubuntu.com/cloud/public-cloud/docs/all-clouds-explanation/kernels-on-the-cloud/)

Tương tự, một thiết bị dùng OEM/Raspberry Pi hoặc quy trình boot riêng cần được đánh giá theo chính môi trường ấy.

### Bài ví dụ chọn một máy generic đã xác minh

Trong những ví dụ lệnh của bài, chỉ dùng linux-generic khi đã xác nhận:

- Máy thuộc series có gói ấy trong nguồn được chấp nhận.
- Đây là dòng metapackage máy đang dùng hoặc đã được chọn có chủ đích.
- Không có yêu cầu giữ flavor chuyên biệt khác.
- Kế hoạch dependency đúng với mục tiêu.

Nếu chưa xác định được metapackage, dừng ở khảo sát. Đừng tự điền một tên để tiếp tục phần cài thật.

## 4. Thu thập trạng thái trước cập nhật

Các truy vấn cơ bản:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
cat /etc/os-release
uname -r
uname -m
dpkg --print-architecture
```

Ghi máy thật/VM/container và phương thức boot đã biết. Không suy kiến trúc package chỉ từ tên CPU quen thuộc; đối chiếu công cụ dpkg và môi trường.

### Nối kernel đang chạy với package đã cài

Trong shell, với máy Ubuntu APT thông thường:

```bash
running_release=$(uname -r)
dpkg-query -S "/boot/vmlinuz-$running_release"
```

Nếu file được sở hữu bởi package theo cách này, lệnh giúp xác định package image tương ứng. Nếu không tìm thấy, ghi nhận: có thể đang ở container, kernel do nền tảng quản lý, boot từ nguồn khác hoặc artifact đã thay đổi.

Không kết luận cần cài lại kernel chỉ vì truy vấn này không có kết quả. Cần hiểu mô hình boot trước.

### Đọc các image gắn version trong database

Ví dụ truy vấn với pattern được quote để shell không mở rộng tên:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Status}\n' \
  'linux-image-[0-9]*'
```

Đọc Status đầy đủ. Có tên trong database chưa chắc là install ok installed; một mục còn config-files không đại diện image đầy đủ có thể boot.

Pattern này hỗ trợ khảo sát, không bao phủ mọi cách đóng gói hoặc kernel tùy biến. Thông báo không khớp pattern là dữ kiện, không phải chỉ thị tự cài gói.

### Xác định metapackage cụ thể

Với ứng viên metapackage đã biết, ví dụ linux-generic:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Status}\n' linux-generic
apt-cache policy linux-generic
apt-cache depends linux-generic
```

Nếu gói không được cài, không tự chuyển từ truy vấn sang install. Xác định lý do trước, nhất là khi máy đang dùng một flavor khác.

Dependency của metapackage có thể qua các metapackage image/headers trung gian. Theo đúng tên được metadata trả về, không đoán version image bằng cách ghép chuỗi tùy ý.

### Ghi đường phục hồi trước khi thay đổi

Tối thiểu cần biết:

- Kernel hiện đang chạy tốt là release nào.
- Gói/modules và artifact boot cho đường phục hồi còn có không.
- Cách truy cập console hoặc quản trị ngoài băng nếu SSH không trở lại.
- Cách chọn boot entry phù hợp trên nền tảng thật.
- Dữ liệu/cấu hình nào cần backup và đã có cách restore được kiểm chứng.
- Ai kiểm tra chức năng và điều kiện mở lại phục vụ.

Không dựa vào câu “nếu lỗi thì reboot lại” khi bạn chưa có cách chọn kernel cũ hoặc truy cập console.

## 5. Kiểm tra điều kiện trước giao dịch ghi

### Không chạy cạnh tranh với package manager khác

Nếu APT/dpkg đang hoạt động, điều phối công việc trước. Một tác vụ tự động đang cài kernel có thể giải thích trạng thái trung gian mà bạn vừa thấy.

Không xóa lock file hoặc mở một frontend khác để “sửa” package đang được configure. Đợi giao dịch hợp lệ kết thúc rồi khảo sát lại.

Nếu giao dịch trước đã thất bại, đọc trạng thái và log trước khi thêm một kế hoạch cập nhật mới.

### Package database cần ở trạng thái có thể quản trị

Truy vấn:

```bash
sudo dpkg --audit
```

Nếu có package unpacked/half-configured, cần giải thích và xử lý nguyên nhân theo phạm vi phù hợp. Không dùng một đợt kernel update để che lỗi cấu hình đã có.

Audit trống chỉ xác nhận không thấy các vấn đề thuộc phạm vi phép kiểm tra; nó không chứng minh bootloader, driver hay dữ liệu ứng dụng khỏe. Vai trò audit và trạng thái package được mô tả trong [dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html).

### Kiểm tra filesystem thực sự chứa dữ liệu

```bash
df -h / /var /boot
df -i / /var /boot
findmnt --target /boot
```

/boot có thể tách riêng hoặc dùng chung /. Đọc filesystem chứa đường dẫn, không cộng dung lượng các dòng trùng nhau.

Nếu máy dùng UEFI và có EFI System Partition được mount, xác nhận mount và dung lượng đúng vị trí thực tế của máy, thường có thể là /boot/efi. Nếu mount cần cho quy trình boot đang vắng, không ghi artifact vào một thư mục trống rồi tưởng đã cập nhật partition thật.

Cần chỗ cho image, module, headers, file tạm, initramfs và những thành phần phụ thuộc của giao dịch. Số dung lượng tải về trong APT không bằng toàn bộ nhu cầu không gian cuối cùng.

### Không dọn /boot bằng tên file suy đoán

Nếu /boot thiếu chỗ, xác định package, kernel đang chạy và kernel phục hồi trước khi chọn quy trình dọn phù hợp.

Không rm các file vmlinuz/initrd/System.map theo wildcard. Không xóa module của kernel đang chạy hoặc bản phục hồi chỉ vì file lớn.

Dọn kernel cũ là một quyết định package riêng có kiểm chứng, không phải phần đuôi bắt buộc của lệnh cập nhật. Bài này không yêu cầu gỡ kernel.

### Nguồn và chỉ mục phải phù hợp

Policy dựa trên metadata cục bộ. Nếu cần làm mới trong công việc cập nhật thật, chạy khi đã điều phối writer và có quyền:

```bash
sudo apt-get update
```

Đây là thao tác ghi chỉ mục, không nâng kernel đang chạy. Đọc các lỗi nguồn, chữ ký và việc dùng lại chỉ mục cũ.

Không tắt xác thực hoặc thêm kho của series khác để có một candidate cao hơn. Chỉ mục mới từ nguồn sai không phải điều kiện tốt cho cập nhật.

Nếu source liên quan update lỗi, khắc phục hoặc giải thích giới hạn trước khi chốt version mục tiêu. Đừng gọi “không có bản mới” khi máy chưa lấy được chỉ mục liên quan.

## 6. DKMS, module và Secure Boot

Kernel mới có thể cần những module tương ứng để duy trì lưu trữ, mạng, GPU hoặc chức năng khác. Driver ngoài cây kernel thường cần được build hoặc cung cấp riêng cho release đích.

### Liệt kê DKMS nếu máy có sử dụng

Khi công cụ đã có:

```bash
dkms status
```

Đọc module, version và kernel release mà mỗi trạng thái nhắc tới. Installed cho kernel đang chạy không tự chứng minh đã có module cho kernel đích.

DKMS hỗ trợ build/install module theo kernel; các trạng thái của nó được mô tả trong [dkms(8)](https://manpages.debian.org/trixie/dkms/dkms.8.en.html).

Không cài DKMS chỉ để có một danh sách nếu máy không dùng module theo cơ chế này. Một driver có thể được build-in hoặc được cung cấp bằng gói module đã build sẵn.

### Headers phải khớp mục tiêu build

Nếu một module cần build cho release đích, dùng headers và công cụ đúng với kernel đó theo package/publisher.

Không lấy headers của uname -r hiện tại làm bằng chứng kernel đích đã đủ điều kiện, vì trước reboot uname vẫn trỏ kernel cũ.

Nếu log DKMS báo lỗi, đọc build log đúng module/version/kernel. Đừng chỉ nhìn dòng “kernel image installed” rồi bỏ qua module thiết yếu không build được.

Không dùng --force, chép module từ release khác hoặc bỏ lỗi script để làm trạng thái package trông thành công.

### Secure Boot kiểm tra tính tin cậy của mã boot/module

Với máy UEFI có công cụ hỗ trợ:

```bash
mokutil --sb-state
```

Lệnh quan sát trạng thái mà công cụ đọc được; không dùng nếu chưa có trong môi trường. Máy BIOS hoặc một số VM có đường boot khác.

Module bên thứ ba có thể cần chữ ký và một khóa đã được tin theo quy trình của Ubuntu. Việc build thành công chưa chắc module được phép nạp sau boot.

Nếu quá trình cài cần enroll MOK, lập kế hoạch bước xác nhận ở console trước khi reboot từ xa. Không coi mọi kernel update đều bắt buộc tạo/enroll một khóa mới.

Cơ chế Ubuntu dùng Secure Boot và quản lý khóa/module được giải thích trong [Ubuntu — UEFI Secure Boot](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

### Không tắt Secure Boot như bước sửa mặc định

Một lỗi nạp module có thể do version mismatch, dependency, chữ ký hoặc nguyên nhân khác. Giữ thông báo cụ thể và xác định đường sửa được hỗ trợ.

Tắt Secure Boot thay đổi mô hình bảo vệ và có thể tác động thiết lập khác của nền tảng. Không đưa nó vào một checklist cập nhật kernel thông thường.

Nếu module điều khiển mạng/lưu trữ cần thiết chưa sẵn sàng cho kernel đích, chưa đủ điều kiện reboot có kiểm soát vào kernel ấy.

## 7. Mô phỏng kế hoạch với metapackage đã xác minh

Ví dụ chỉ dành cho máy đã xác nhận đang theo linux-generic:

```bash
apt-cache policy linux-generic
apt-get --simulate --no-remove install linux-generic
```

Cùng một yêu cầu install đối với metapackage đã có có thể nâng metapackage và cài các dependency có tên kernel release mới. Nó không có nghĩa cài lại vô điều kiện mọi file.

Không sao chép tên linux-generic lên máy cloud/HWE/OEM khi bạn chưa chọn dòng ấy.

### Đọc cả phạm vi, không chỉ tên metapackage

Ví dụ **giả định, rút gọn**:

```text
Các gói mới:
  linux-image-6.8.0-92-generic
  linux-modules-6.8.0-92-generic
  linux-headers-6.8.0-92
  linux-headers-6.8.0-92-generic

Các metapackage được nâng:
  linux-generic
  linux-image-generic
  linux-headers-generic

Không có removal được đề xuất.
```

Danh sách thật có thể khác, gồm extra modules, công cụ, firmware hoặc phụ thuộc khác theo dòng. Không dùng bảng giả định làm manifest cố định.

Cần kiểm tra:

- Release/flavor đích có đúng mục tiêu không.
- Tập module/headers cần thiết có trong kế hoạch không.
- Nguồn và kiến trúc có đúng không.
- Có downgrade, thay flavor hoặc thay thành phần ngoài phạm vi không.
- Có giữ đường kernel cũ đã biết tốt không.
- Dung lượng, thời gian và tác động script có chấp nhận được không.

Nếu dùng --no-remove và kế hoạch cần removal, APT sẽ từ chối. Đừng tự bỏ rào chắn để lệnh tiếp tục; trước hết hiểu vì sao removal xuất hiện. [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

### Kept back không đồng nghĩa kernel bị hỏng

Apt-get upgrade mặc định không thêm package mới, còn apt upgrade có thể thêm dependency mới. Một cập nhật kernel đổi tên image theo release có thể liên quan tới khác biệt này.

Full-upgrade/dist-upgrade có thể gỡ package để giải kế hoạch, nên không thay thế chúng một cách phản xạ chỉ để hết kept back. [apt(8)](https://manpages.debian.org/trixie/apt/apt.8.en.html), [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

Các nguyên nhân khác còn gồm hold, pinning, nguồn, dependency hoặc chính sách triển khai. Đọc bằng chứng thay vì unhold mọi gói kernel.

Có thể xem hold:

```bash
apt-mark showhold
```

Một hold có thể là quyết định vận hành đã có. Cần biết lý do trước khi đề xuất thay đổi.

### Mô phỏng chưa chạy script hoặc thử boot

Mô phỏng không build DKMS thật, không tạo initramfs thật và không chứng minh kernel đích boot được.

APT cũng không giữ lock khi mô phỏng; state có thể thay đổi. User thường có thể không đọc được mọi cấu hình của lần chạy quản trị. Nếu cần cùng quyền đọc, dùng quyền được cấp nhưng giữ --simulate. [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

Trước lần cài thật, đọc lại kế hoạch thực tế. Không dùng ảnh chụp mô phỏng cũ để chấp nhận một giao dịch đã đổi.

## 8. Thực hiện cập nhật qua gói khi đã đủ điều kiện

Mục này là thao tác ghi thật, không thuộc bài thực hành khảo sát.

Trên máy ví dụ đã xác nhận linux-generic là metapackage cần theo:

```bash
sudo apt-get --no-remove install linux-generic
```

Không thêm -y trong một lần thao tác mà bạn còn cần đọc và đánh giá kế hoạch. Không ghép cài, dọn kernel và reboot vào một chuỗi tự chạy.

Metapackage khác phải dùng đúng tên đã xác minh. Nếu điều kiện máy không khớp ví dụ, chưa áp lệnh này.

### Theo dõi phần configure và hook đến kết quả cuối

Giao dịch kernel có thể:

1. Tải và unpack image/module/headers cùng các gói liên quan.
2. Chạy các script cấu hình.
3. Build/cài module bổ sung theo cơ chế máy có.
4. Tạo hoặc cập nhật dữ liệu initramfs/boot liên quan.
5. Cập nhật cấu hình boot thông qua hook thích hợp.
6. Hoàn tất trigger và trạng thái package.

Không đóng terminal, tắt máy hoặc gửi tín hiệu chỉ vì tiến độ ở một bước ít đầu ra. Nếu có lỗi, giữ thông báo đầu tiên có ý nghĩa và đọc trạng thái giao dịch.

Cài package là thao tác có thể chạy mã quản trị; không coi đây là phép truy vấn không ảnh hưởng hệ thống.

### Initramfs phụ thuộc môi trường đang dùng

Initramfs cung cấp môi trường early boot để tìm/mở thiết bị root và thực hiện các bước cần thiết trước hệ thống chính, tùy cấu hình.

Ubuntu có quá trình chuyển sang Dracut ở các bản mới; initramfs-tools vẫn có môi trường được hỗ trợ sử dụng. Không mặc định mọi Ubuntu phải gọi update-initramfs theo một hướng dẫn cũ.

Ghi nhận công cụ thật và các hook package đang dùng; bình thường để giao dịch package chạy quy trình tích hợp của nó. Không cài/đổi generator hoặc chạy hai công cụ liên tiếp để “cho chắc”. Bối cảnh chuyển đổi được nêu trong [Ubuntu — Switch to Dracut](https://discourse.ubuntu.com/t/spec-switch-to-dracut/54776).

Nếu bước tạo initramfs lỗi, việc file image tồn tại không đủ xác nhận đường boot đích sẵn sàng.

### Giữ lỗi ở trạng thái có thể chẩn đoán

Ví dụ script báo thiếu không gian /boot hoặc DKMS failed:

- Ghi đúng package/release và lỗi cụ thể.
- Xác định bước nào đã hoàn tất, bước nào chưa.
- Sửa nguyên nhân theo tooling thật.
- Chạy lại phần quản lý package cần thiết sau khi có điều kiện.
- Kiểm chứng lại trạng thái và artifact liên quan.

Không xóa script postinst, sửa database thành installed hoặc bỏ xác thực chỉ để thoát lỗi. Không chủ động bước sang reboot dự kiến trong khi điều kiện boot mới đã biết còn lỗi và chưa có phương án xử lý.

## 9. Kiểm tra sau cài, trước reboot

Chỉ bước sang reboot khi giao dịch đã hoàn tất, không còn writer package đang làm việc và những lỗi liên quan boot đã được giải quyết hoặc có phương án vận hành rõ ràng.

### Trạng thái package và dependency

```bash
sudo dpkg --audit
sudo apt-get check
```

Apt-get check là phép chẩn đoán dependency và có thể cập nhật cache cục bộ; nó không phải yêu cầu nâng package. Đọc cả đầu ra và mã thoát.

Sau đó truy vấn **đúng tên các gói đích từ kế hoạch thực tế**. Với ví dụ giả định:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Status}\n' \
  linux-image-6.8.0-92-generic \
  linux-modules-6.8.0-92-generic
```

Không chỉ kiểm tra image nếu đường boot/thiết bị cần các gói module khác đã được xác định. Headers/DKMS cũng phải đạt yêu cầu của những module máy thực sự sử dụng.

Installed ở database là một mốc; nó không thay kiểm chứng các điều kiện boot và chức năng.

### Đối chiếu artifact với mô hình boot của máy

Trên ví dụ Ubuntu dùng kernel/initramfs tách rời trong /boot:

```bash
target_release='6.8.0-92-generic'
ls -l "/boot/vmlinuz-$target_release"
ls -l "/boot/initrd.img-$target_release"
ls -ld "/lib/modules/$target_release"
```

Giá trị target_release phải lấy từ kế hoạch đích đã xác nhận, không lấy từ uname hiện tại nếu đích khác kernel đang chạy.

Sự tồn tại của file/thư mục chưa chứng minh nội dung đủ và boot được. Kết hợp kết quả script/hook, module cần thiết, initramfs và cấu hình boot.

Nếu nền tảng dùng artifact/boot flow khác, kiểm tra theo flow thật. Không tạo một file rỗng để làm truy vấn tồn tại thành công, cũng không copy initramfs của kernel cũ sang tên kernel mới.

### Bootloader phải biết lựa chọn đích

Trên máy dùng GRUB, giao dịch package thường gọi hook để làm cấu hình liên quan. Đọc đầu ra và đối chiếu entry đích theo quy trình GRUB của máy.

Nếu log cho biết cập nhật cấu hình boot thất bại, cần sửa nguyên nhân. Không mặc định chạy lại một lệnh update-grub luôn giải quyết đúng, đặc biệt khi /boot/EFI mount không đúng hoặc máy không dùng GRUB theo cách ấy.

Một entry có trong cấu hình cũng chưa chứng minh nó là lựa chọn mặc định của lần boot tiếp theo. Có thể còn saved entry, lựa chọn một lần hoặc firmware đang vào một đường boot khác.

Trên cloud/thiết bị chuyên biệt, phần chọn image có thể chịu chính sách nền tảng. Ghi rõ ai/quy trình nào quyết định kernel được nạp.

### Đường kernel cũ vẫn phải có khả năng dùng

Đối chiếu kernel hiện đang chạy tốt và những artifact/module cần để boot lại nó. Một tên kernel cũ trong database không đủ nếu image/initramfs đã mất.

Không gọi một backup dữ liệu ứng dụng là “đã có fallback boot”. Và có fallback kernel cũng không thay thế backup dữ liệu/cấu hình.

Với máy mã hóa disk, xác minh cách mở khóa khi console hoặc điều kiện boot thay đổi. Không ghi passphrase/recovery secret vào biên bản công khai.

### Ghi lại mốc boot trước để đối chiếu

Các truy vấn:

```bash
uname -r
uname -v
uptime -s
cat /proc/sys/kernel/random/boot_id
```

Uptime -s hiển thị mốc boot theo cách công cụ/múi giờ của máy trình bày; boot_id giúp phân biệt lần boot khi được ghi và so trong đúng môi trường.

Chỉ giữ những định danh cần thiết trong phạm vi quản trị. Không cần công khai boot ID hoặc hostname để giải thích bài học.

## 10. Quyết định reboot

Reboot là một thao tác gián đoạn, khác truy vấn xác nhận hay tải chỉ mục. Nó cần được thực hiện trong phạm vi công việc đã cho phép và thời điểm phù hợp.

Trước khi phát lệnh, tối thiểu xác nhận:

- Giao dịch package/hook đã kết thúc.
- Không còn lỗi initramfs hoặc module thiết yếu chưa được xử lý.
- Có entry/đường boot đích và phương án kernel cũ thích hợp.
- Có cách tiếp cận console nếu mạng không trở lại.
- Workload đã được điều phối: drain, dừng hoặc bảo toàn dữ liệu theo ứng dụng.
- Những yêu cầu mở khóa/enroll MOK đã có người và phương tiện xử lý.
- Có tiêu chí kiểm tra sau boot và mốc quyết định quay lại đường phục hồi.

Không cài kernel trên một máy rồi reboot từ phiên SSH duy nhất nếu không có cách phục hồi phù hợp với mức ảnh hưởng của máy.

### Reboot marker chỉ là một tín hiệu

Khi các file tồn tại trên môi trường Ubuntu:

```bash
if [ -f /var/run/reboot-required ]; then
  cat /var/run/reboot-required
fi

if [ -f /var/run/reboot-required.pkgs ]; then
  cat /var/run/reboot-required.pkgs
fi
```

Thông báo có thể được tạo bởi kernel hoặc package khác. Nó không chỉ định chắc kernel nào sẽ được boot.

Không có file marker không đủ chứng minh mục tiêu đã được áp dụng. Môi trường có thể khác cách tạo marker hoặc chính sách công cụ có thể thay đổi cách hiển thị.

Ubuntu giải thích mối quan hệ cài bản cập nhật, reboot và các package yêu cầu reboot trong [Best practices for updating your instance](https://ubuntu.com/blog/ubuntu-updates-best-practices-for-updating-your-instance).

### Livepatch không thay thế boot vào toàn bộ kernel mới

Livepatch có thể áp một số bản vá phù hợp lên kernel đang chạy. Nó không tự đổi uname -r thành release image mới đã cài hoặc mang mọi thay đổi của một đợt kernel update.

Nếu mục tiêu là áp dụng toàn bộ kernel đích qua gói, vẫn cần boot vào kernel đó theo kế hoạch. Những bản vá ngoài phạm vi live patch cần được xử lý theo cập nhật đầy đủ. [Ubuntu Livepatch — How kernel upgrade recommendations work](https://ubuntu.com/security/livepatch/docs/client/explanation/architecture/how-kernel-upgrade-recommendations-work/)

Không bật/tắt Livepatch chỉ để làm thông báo reboot biến mất. Ghi trạng thái thật và phạm vi bản vá nếu nó liên quan quyết định thời điểm.

### Lệnh reboot có tác động thật

Khi mọi điều kiện và phạm vi đã được chấp nhận trên máy Ubuntu dùng systemd:

```bash
sudo systemctl reboot
```

Đây không thuộc bài thực hành chỉ đọc. Không ghép lệnh này vào cùng dòng với lệnh cài hoặc đặt nó trong một script mà chưa có kiểm tra điều kiện.

Phiên SSH bị ngắt là kết quả có thể dự kiến khi reboot, nhưng chưa phải bằng chứng máy đã boot thành công. Chờ theo quy trình vận hành, rồi kết nối/quan sát đúng máy.

Không dùng power off/cắt nguồn cưỡng bức chỉ vì thao tác reboot chưa phản hồi ngay. Trước hết xem trạng thái console và tiến trình shutdown/boot.

## 11. Xác nhận sau khởi động

### Xác định đúng môi trường và một lần boot mới

Ngay khi truy cập lại:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
uptime -s
cat /proc/sys/kernel/random/boot_id
uname -r
uname -v
```

Đối chiếu nhãn máy, mốc thời gian và boot ID với trước để tránh đọc nhầm một VM hoặc một phiên console khác.

Nếu bạn đang ở container, xác nhận lại tầng host chịu trách nhiệm boot. Reconnect vào container không tự chứng minh host đã reboot theo ý định.

### So release đang chạy với mục tiêu đã ghi

Với ví dụ cài đích 6.8.0-92-generic, kết quả cần phù hợp:

```text
Mục tiêu đã xác định: 6.8.0-92-generic
uname -r sau boot:   6.8.0-92-generic
```

Không chỉ kiểm tra “số lớn hơn kernel cũ”. Phải đúng release và flavor theo kế hoạch.

Uname phản ánh thông tin kernel đang phục vụ process, khác danh mục package trên disk. [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html)

### Trường hợp package được rebuild nhưng release string không đổi

Một lần cập nhật package có thể không tạo một chuỗi uname -r khác như ví dụ ABI đổi. Chỉ so release string có thể chưa đủ nhận diện build mới.

Khi cần, kết hợp:

- Mốc boot mới.
- Uname -v và thông tin build.
- Version package image đã cấu hình.
- Thông tin Ubuntu cung cấp như /proc/version_signature khi file ấy hiện có.
- Log boot và hồ sơ artifact tương ứng.

Không kết luận đang chạy đúng build chỉ bằng việc package trên disk đã mới. Ngược lại, uname -r giống trước không tự chứng minh reboot thất bại nếu mục tiêu lần này giữ release string.

### Nối kernel hiện tại với package tương ứng

```bash
running_release=$(uname -r)
dpkg-query -S "/boot/vmlinuz-$running_release"
```

Đọc tên package trả về rồi truy vấn Version/Status của đúng package. Nếu không có ownership phù hợp mô hình thường, điều tra đường boot thật thay vì gán kết luận.

Nếu /proc/version_signature có trên máy Ubuntu, đọc nó để bổ sung thông tin. Không coi việc thiếu file ấy là lỗi tự thân trên mọi kernel/flavor.

## 12. Kiểm tra khả năng hoạt động sau boot

Đúng kernel là điều kiện cần. Với máy thật/VM đang phục vụ, còn phải xác nhận những thành phần liên quan.

### Package state và lỗi quản lý dịch vụ

```bash
sudo dpkg --audit
systemctl --failed --no-pager
```

Đối chiếu failed unit với đường cơ sở trước cập nhật. Một unit lỗi từ trước cần được ghi rõ; không quy mọi failure cho kernel mới.

Không reset-failed hoặc restart mọi unit chỉ để danh sách trống. Đọc nguyên nhân của đúng unit và kiểm tra chức năng theo yêu cầu.

### Kernel log của boot hiện tại

```bash
journalctl -k -b -n 100 --no-pager
```

Nếu cần quyền để đọc đầy đủ, dùng quyền đã được cấp và ghi giới hạn quan sát. Không tắt policy log để hoàn thành bài.

Chú ý thông báo khởi tạo lưu trữ/mạng, firmware, module signature, lỗi I/O và cảnh báo đúng thời điểm. Số dòng cuối có thể không bao phủ lỗi sớm; mở rộng theo boot/thời gian khi có nhu cầu.

Không có lỗi trong 100 dòng không phải bằng chứng toàn bộ phần cứng khỏe. Một cảnh báo cũng cần hiểu bối cảnh, không tự biến thành kết luận phải rollback.

### Mạng và đường quản trị

Các truy vấn đọc có thể gồm:

```bash
ip -br address
ip route
```

Có interface và route chưa chứng minh DNS, peer hoặc ứng dụng hoạt động. Kiểm tra đường quản trị và endpoint nội bộ theo những phép thử đã xác định.

Không sửa Netplan/firewall hàng loạt chỉ vì tên interface hoặc kết nối thay đổi. Trước hết so trạng thái, driver và cấu hình thực.

### Lưu trữ và mount cần thiết

```bash
findmnt --target /
df -h /
```

Đọc thêm các mount/volume thật mà ứng dụng cần. Máy có thể vào shell nhưng một volume dữ liệu chưa mount hoặc bị read-only.

Không chạy bài kiểm tra ghi tùy tiện lên filesystem đang nghi có lỗi. Chọn phép kiểm tra phù hợp với dữ liệu và quyền đã có.

### Driver đặc thù và DKMS

Nếu máy cần module DKMS, đọc lại status cho kernel đang chạy và kiểm tra thiết bị/chức năng thực tế.

Installed cho release đích là một mốc build/install; nó chưa chứng minh module đã được nạp hoặc thiết bị hoạt động dưới Secure Boot.

Nếu cần công cụ như lsmod/modinfo, hiểu rằng driver build-in không xuất hiện trong lsmod. Không nạp/gỡ module chỉ để thử.

### Dịch vụ và workload

Kiểm tra những chức năng đã chọn trước, ví dụ:

- API và đường kết nối database.
- Job nền/hàng đợi.
- Thiết bị mạng hoặc GPU mà ứng dụng thật dùng.
- Volume lưu trữ và quyền truy cập.
- Suspend/resume, âm thanh hoặc màn hình đối với máy trạm khi có yêu cầu.
- Chỉ số giám sát đại diện trong một khoảng theo dõi thích hợp.

Không gọi kernel update “hoàn tất vận hành” chỉ vì SSH trở lại. Kết luận phải nêu được những chức năng nào đã kiểm tra và phần nào còn theo dõi.

## 13. Nếu sau reboot vẫn chạy kernel cũ

Đừng bắt đầu bằng gỡ kernel cũ để “buộc” máy chọn bản mới. Chính kernel cũ có thể đang là đường truy cập hoạt động duy nhất.

Phân loại theo bằng chứng:

| Câu hỏi | Bằng chứng cần xem |
|---|---|
| Đã có một lần boot mới thật chưa? | Boot ID, mốc boot, console và đúng máy |
| Image đích đã cấu hình đầy đủ chưa? | Dpkg Status, audit, log cấu hình |
| Artifact boot đích có đúng nơi không? | Mount thực, image/initramfs hoặc artifact tương ứng |
| Bootloader/nền tảng đã biết đích chưa? | Cấu hình và kết quả hook phù hợp |
| Lựa chọn mặc định có đang giữ bản cũ không? | Saved/default/one-time entry hoặc policy nền tảng |
| Firmware có vào đúng disk/entry không? | Console và thông tin boot nền tảng |
| Đích đã thử boot rồi thất bại/fallback chưa? | Log boot còn giữ, console, hệ thống quản trị |
| Có đang kiểm tra ở container hoặc chroot không? | Xác định môi trường và kernel host thật |

Không phải tất cả đều đọc được qua SSH. Đó là lý do chuẩn bị console trước reboot có ý nghĩa.

### Cài thêm kernel chưa thay lựa chọn boot

Nếu đích đã cài đúng nhưng boot policy cố định một entry cũ, việc reinstall cùng image có thể không đổi điều gì.

Xác định chủ đích của cấu hình ấy trước khi thay. Một saved default có thể được quản trị viên đặt để tránh một lỗi đã biết hoặc giữ một flavor riêng.

Không sửa trực tiếp grub.cfg được sinh ra hoặc thay thứ tự entry bằng số đoán. Cấu hình sẽ thay đổi khi package/hook chạy; dùng cơ chế quản trị được hỗ trợ cho nền tảng.

### Có thể máy đã fallback sau lần thử lỗi

Nếu nền tảng có cơ chế phục hồi/fallback, kernel cũ đang chạy có thể là kết quả bảo toàn khả năng boot.

Cần tìm dấu hiệu lần thử đích và lỗi, không chỉ nhìn kernel hiện tại rồi kết luận “reboot chưa chạy”.

Một số lỗi early boot không nằm trong journal của hệ thống root đã boot thành công. Console, serial log hoặc công cụ nền tảng có thể là nguồn cần thiết.

Không tạo lại initramfs/grub theo một lệnh chung khi chưa hiểu lỗi nằm ở đâu.

### Target không xuất hiện trong package database

Nếu kế hoạch đã thay đổi, cài bị từ chối, dependency lỗi hoặc chỉ tải package mà chưa configure, không thể gọi đó là “đã cập nhật kernel”.

Quay về log giao dịch và trạng thái thật. Không tự dựng version đích từ tên file tải trong cache.

Nếu metapackage chỉ tới dòng khác với ý định, cần sửa kế hoạch package có căn cứ trước, không dùng reboot nhiều lần để thử vận may.

## 14. Khi kernel mới boot được nhưng có regression

Một regression có thể biểu hiện ở thiết bị, mạng, suspend/resume, hiệu năng hoặc workload. Việc xảy ra sau cập nhật là dấu hiệu cần điều tra, chưa đủ xác định nguyên nhân duy nhất.

### Giữ dữ kiện trước khi thay đổi tiếp

Ghi:

- Kernel release/build đang chạy và package Version.
- Thời điểm boot, phần cứng/VM flavor và môi trường.
- Module/driver/firmware liên quan.
- Triệu chứng cụ thể và cách tái hiện phù hợp.
- Log kernel và app đúng thời điểm.
- Những package/cấu hình khác đổi trong cùng cửa sổ.
- Kết quả trên kernel đã biết tốt nếu có phép đối chiếu được phép.

Không gửi toàn bộ dữ liệu nhạy cảm hoặc khóa bảo mật trong báo cáo. Không reboot liên tục trước khi giữ log cần thiết.

### Ưu tiên đường phục hồi đã chuẩn bị

Nếu chức năng quan trọng không đạt và kế hoạch đã có fallback, dùng console/boot manager của nền tảng để chọn kernel trước đã kiểm chứng.

Trên nhiều máy Ubuntu dùng GRUB, các entry kernel cũ nằm trong submenu dạng “Advanced options for Ubuntu”. Tên/cách hiển thị còn tùy cấu hình và nền tảng. [Ubuntu — GRUB2 Submenus](https://help.ubuntu.com/community/Grub2/Submenus)

Không coi hướng dẫn menu GRUB là áp dụng cho mọi cloud, mọi kiến trúc hoặc thiết bị có boot flow riêng.

Sau khi boot bản cũ:

1. Xác nhận uname và build đúng bản fallback.
2. Kiểm tra lại mạng, lưu trữ và chức năng cần thiết.
3. Giữ bản mới cùng log để điều tra khi phù hợp.
4. Ghi rằng hệ thống đang chạy phương án tạm thời.
5. Lập bước sửa/cập nhật tiếp theo, có xét bản vá bảo mật chưa được áp dụng.

### Boot kernel cũ không rollback mọi thay đổi

Một giao dịch cập nhật có thể còn thay firmware, thư viện hoặc cấu hình ngoài image kernel. Boot lại kernel trước chỉ thay kernel được nạp cùng các thành phần boot liên quan.

Nếu dữ liệu ứng dụng đã thay đổi, kernel fallback không đưa database về mốc trước. Nếu lỗi đến từ package khác, symptom có thể còn nguyên.

Đó là lý do cần biên bản thay đổi và backup có phạm vi, không chỉ một entry kernel cũ.

### Không vội gỡ kernel mới hoặc giữ hold vô thời hạn

Gỡ kernel mới có thể làm mất bằng chứng/artifact cần kiểm tra; giữ kernel cũ mãi có thể bỏ lỡ bản vá.

Nếu cần tạm điều chỉnh default/hold theo quy trình, ghi lý do, phạm vi và mốc xem lại. Bài này không yêu cầu thực hiện các thay đổi ấy.

Không dùng autoremove như cách sửa một regression. Dọn package là công việc riêng sau khi đường chạy và phục hồi đã được xác nhận.

## 15. Thực hành khảo sát và mô phỏng

Thực hiện trên máy Ubuntu hoặc VM mà bạn được phép đọc trạng thái. Không chạy phần cài thật hoặc reboot chỉ để hoàn thành bài tập.

Nếu đang trong container, phần nhận diện môi trường là kết quả chính; không cài kernel vào container để thử thay host.

### Bước 1: Lập đường cơ sở

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
cat /etc/os-release
uname -r
uname -v
dpkg --print-architecture
uptime -s
```

Ghi kernel đang chạy, series Ubuntu, kiến trúc và loại môi trường. Không phải dữ kiện nào cũng có thể tự xác định từ các lệnh này; ghi “chưa xác minh” khi thiếu.

Nếu được phép đọc, ghi boot ID cho đối chiếu nội bộ:

```bash
cat /proc/sys/kernel/random/boot_id
```

Bài không tạo một lần boot mới. Bạn chỉ ghi cách đối chiếu cho một cửa sổ bảo trì thật về sau.

### Bước 2: Đọc image và trạng thái package

```bash
running_release=$(uname -r)
dpkg-query -S "/boot/vmlinuz-$running_release"
dpkg-query -W -f='${binary:Package}\t${Version}\t${Status}\n' \
  'linux-image-[0-9]*'
dpkg --audit
```

Nếu ownership không có kết quả, đừng tự sửa. Ghi môi trường và phạm vi dữ liệu hiện biết.

Đọc Status, phân biệt image installed với mục còn config-files. Bài không xóa bất kỳ image nào.

Nếu có APT/dpkg đang ghi, không mở giao dịch mới; đợi hoặc dừng bài theo quy trình máy.

### Bước 3: Xác định metapackage thật

Dựa trên dòng máy đã được giao hoặc package/cấu hình đã xác minh, chọn tên metapackage đúng. Chỉ trong nhánh **đã xác nhận linux-generic đang được cài và là dòng cần giữ**:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Status}\n' linux-generic
apt-cache policy linux-generic
apt-cache depends linux-generic
apt-mark showhold
```

Nếu máy dùng HWE/cloud/OEM, thay bằng đúng đối tượng đã biết. Không ghép tên HWE bằng VERSION_ID rồi coi đó là lựa chọn tự động phù hợp.

Nếu chưa xác định, báo dữ kiện còn thiếu và không tiếp tục phần mutation. Đây là kết quả hợp lệ của khảo sát.

### Bước 4: Xem điều kiện tài nguyên và driver

```bash
df -h / /var /boot
df -i / /var /boot
findmnt --target /boot
```

Nếu có DKMS/mokutil sẵn và liên quan:

```bash
dkms status
mokutil --sb-state
```

Không cài công cụ hoặc thay Secure Boot. Ghi tình trạng module cho kernel nào, những phần cần xác minh cho kernel đích và khả năng console.

### Bước 5: Mô phỏng, giữ nguyên --simulate

Chỉ với nhánh linux-generic đã xác minh ở trên:

```bash
apt-get --simulate --no-remove install linux-generic
```

Nếu cần cùng quyền đọc cấu hình với lần chạy quản trị và đã có quyền, có thể dùng sudo nhưng vẫn giữ --simulate.

Không chạy apt-get update trong bài thực hành này. Policy/kế hoạch đang dựa trên chỉ mục hiện có; ghi giới hạn độ mới của dữ liệu.

Trả lời:

1. Metapackage có candidate khác Installed không?
2. Image/modules/headers nào được đề xuất?
3. Đích có đúng flavor và dòng hiện tại không?
4. Có removal hoặc thay đổi ngoài mục tiêu không?
5. Chưa có bằng chứng nào mà mô phỏng không cung cấp, như DKMS build và boot?
6. Có đủ cơ sở chốt một target_release hay chưa?

Nếu không có bản mới trong cache, ghi kết quả và độ mới đã biết; không tìm PPA hoặc mainline kernel để có việc làm.

### Bước 6: Lập kế hoạch xác nhận sau boot

Không reboot. Viết trước những phép kiểm tra cần cho máy thật:

```text
Kernel/build mục tiêu:
Kernel đang chạy trước bảo trì:
Metapackage/dòng cần giữ:
Image/modules/headers liên quan:
Điều kiện initramfs/boot:
Module đặc thù và Secure Boot:
Đường console/fallback:
Workload cần điều phối:
Lệnh xác nhận kernel sau boot:
Kiểm tra mạng/lưu trữ/dịch vụ:
Điều kiện thành công và điều kiện dùng fallback:
```

Mục tiêu là tạo được một kế hoạch có thể đánh giá, không phải chạy mọi lệnh trong bài.

### Kết quả thực hành hợp lệ

```text
Đã xác định kernel đang chạy và metapackage của dòng máy.
Mô phỏng đề xuất image mới cùng dependency phù hợp, không có removal.
Chưa build DKMS hoặc tạo initramfs vì chưa thực hiện giao dịch thật.
Chưa có bằng chứng boot vào kernel đích; đã lập phép kiểm tra sau boot.
Không cài/gỡ kernel, không thay bootloader và không reboot trong bài tập.
```

Hoặc:

```text
Môi trường đang khảo sát là container, không quản lý kernel host qua APT của container.
Đã tách thông tin user space khỏi kernel host.
Cần thực hiện kế hoạch cập nhật tại đúng tầng host theo quy trình nền tảng.
```

## 16. Tình huống tổng hợp: ba mốc hoàn tất khác nhau

Các dữ kiện sau giả định.

### Bối cảnh

Một VM Ubuntu dùng dòng generic qua metapackage đã được xác nhận. VM có console quản trị và entry kernel trước đã kiểm chứng.

- Trước cập nhật: uname -r là 6.8.0-91-generic.
- Mục tiêu từ kế hoạch package: 6.8.0-92-generic.
- Kế hoạch không gỡ package và giữ kernel trước.
- Máy có một module DKMS cho chức năng mạng cần thiết.
- Workload chưa được điều phối để reboot.

### Các mốc

| Mốc | Dữ kiện |
|---|---|
| T1 | Image đích đã unpack; DKMS báo build failed; package còn half-configured |
| T2 | Nguyên nhân DKMS đã sửa theo quy trình; gói liên quan installed; initramfs/boot hook hoàn tất; audit/check đạt |
| T3 | Người vận hành reboot sau khi điều phối workload; có boot ID mới; uname vẫn là 6.8.0-91-generic |
| T4 | Xác định boot policy còn chọn entry cũ; sau xử lý theo quy trình và boot có kiểm soát, uname là 6.8.0-92-generic |
| T5 | Kiểm tra mạng, mount, dịch vụ và workload đại diện đạt; log không có lỗi mới liên quan đã xác định |

### Câu hỏi

1. T1 đã đủ gọi “kernel update thành công” chưa? Có đủ điều kiện reboot dự kiến chưa?
2. T2 đã có nghĩa kernel đích đang chạy chưa?
3. Tại T3, có thể chỉ viết “đã reboot nên đã áp kernel mới” không?
4. Có nên gỡ kernel 91 để buộc chọn 92 tại T3 không?
5. T4 đã chứng minh chức năng mạng/DKMS thật hoạt động chưa?
6. T5 đạt những mốc nào mà T2 và T4 chưa có?
7. Biên bản cần giữ trạng thái fallback và kernel trước như thế nào?

## 17. Tự đối chiếu tình huống tổng hợp

### T1: Chưa đạt mốc package sẵn sàng

Image unpack chưa đủ; module mạng thiết yếu build lỗi và package chưa configure xong là bằng chứng cần giải quyết trước.

Không tiếp tục một reboot dự kiến vào kernel đích chỉ vì file image đã xuất hiện. Điều đó có thể mất kết nối và chưa đáp ứng điều kiện vận hành đã nêu.

### T2: Đạt mốc cài, chưa đạt mốc boot

Các gói/hook đã hoàn tất và audit/check đạt cho thấy bước package đã đi qua những kiểm tra được nêu.

Uname vẫn có thể là 91 cho đến khi boot vào 92. Cần tiếp tục cửa sổ reboot sau khi workload được điều phối, không báo kernel đích đang chạy ở T2.

### T3: Boot mới nhưng lựa chọn cũ

Boot ID đổi chứng minh một lần boot mới trong VM đang xét; uname vẫn 91 chứng minh mục tiêu 92 chưa được áp theo release string của ca.

Không gỡ bản cũ để buộc kết quả. Cần hiểu boot policy và xác minh entry/đường nạp kernel. Kernel cũ vẫn là phương án hoạt động cần giữ.

### T4: Đạt mốc kernel, còn mốc chức năng

Uname đúng 92 cùng bằng chứng boot cho phép xác nhận kernel đích đang chạy trong ca. Nó chưa thay phép kiểm tra thiết bị, mạng và workload.

DKMS installed trước reboot không tự chứng minh module đã nạp và thiết bị mạng phục vụ được sau boot. Đây là điều T5 kiểm tra thêm.

### T5: Đủ kết luận theo phạm vi kiểm chứng

Ba mốc đã đạt: package được cấu hình, kernel đúng đã được boot và chức năng đại diện được kiểm tra.

Biên bản vẫn nêu phần nào chưa được thử, khoảng theo dõi và đường fallback còn giữ. Sau mốc này, việc dọn kernel cũ nếu cần là kế hoạch riêng, có xét chính sách giữ và phục hồi.

Không dùng kết quả của một VM làm bảo đảm mọi máy khác cùng dòng sẽ không gặp lỗi. Với nhiều máy, triển khai theo đợt thích hợp giúp kiểm chứng trong bối cảnh thực tế.

## 18. Các ca ngắn độc lập

### Ca A: Mất metapackage

Một máy chỉ còn image gắn release cụ thể; không thấy metapackage theo dõi dòng mà nhóm tưởng đang dùng.

**Câu hỏi:** Reboot có tự tạo đường nhận các image tương lai không?

**Tự đối chiếu:** Không. Cần xác định dòng được hỗ trợ và tình trạng package trước; reboot không thay thế quan hệ dependency theo dõi cập nhật.

### Ca B: Cài đúng trong container

APT trong container cài một image mới, nhưng uname của container vẫn phản ánh kernel host.

**Câu hỏi:** Có phải host đã cập nhật kernel bằng thao tác ấy không?

**Tự đối chiếu:** Không. Container thông thường dùng kernel của host. Thực hiện cập nhật tại đúng tầng có trách nhiệm quản lý boot/kernel.

### Ca C: /boot đầy

Cài kernel lỗi khi tạo initramfs vì filesystem /boot hết chỗ, trong khi / còn nhiều dung lượng.

**Câu hỏi:** Có nên tiếp tục reboot hoặc xóa wildcard initrd không?

**Tự đối chiếu:** Không. Xác định filesystem, package và đường phục hồi trước khi dọn đúng quy trình. Chỗ trống ở / không giải quyết một /boot tách riêng đã đầy.

### Ca D: Module có cho kernel cũ

DKMS status chỉ có installed cho release đang chạy cũ; đích chưa build thành công. Module ấy cần cho thiết bị quan trọng.

**Câu hỏi:** Cài image xong đã đủ điều kiện boot chưa?

**Tự đối chiếu:** Chưa. Cần module phù hợp đích cùng điều kiện nạp, hoặc một phương án vận hành thay thế đã được đánh giá.

### Ca E: Đúng release nhưng sai flavor

Mục tiêu cần giữ cloud flavor; sau boot uname có phần số gần giống nhưng suffix generic.

**Câu hỏi:** So số lớn hơn đã đủ báo thành công chưa?

**Tự đối chiếu:** Không. Phải đúng dòng/flavor và chức năng theo kế hoạch. Ghi lại thay đổi ngoài ý định và điều tra đường package/boot.

### Ca F: Có Livepatch

Máy đã có image mới trên disk; Livepatch đang áp các bản vá phù hợp cho kernel cũ.

**Câu hỏi:** Có thể khẳng định đang dùng toàn bộ kernel mới không?

**Tự đối chiếu:** Không. Livepatch có phạm vi bản vá riêng. Cần boot vào image đích để xác nhận cập nhật đầy đủ theo mục tiêu bài.

### Ca G: Release string giữ nguyên

Package image được rebuild trong cùng release string. Sau reboot uname -r không đổi.

**Câu hỏi:** Có đủ căn cứ nói vẫn chạy build cũ không?

**Tự đối chiếu:** Chưa. Kết hợp boot mới, build/version signature và mapping package/artifact. Dữ kiện phải phân biệt build, không chỉ ABI string.

### Ca H: SSH trở lại, volume chưa mount

Máy boot đúng kernel và SSH hoạt động, nhưng volume dữ liệu của dịch vụ chưa mount.

**Câu hỏi:** Đã hoàn tất kiểm chứng vận hành chưa?

**Tự đối chiếu:** Chưa. Cần mount/lưu trữ và chức năng ứng dụng theo tiêu chí đã đặt; truy cập quản trị chỉ là một phần.

### Ca I: Không có reboot marker

Sau cập nhật không thấy /var/run/reboot-required, nhưng kernel đang chạy vẫn khác mục tiêu đã cài.

**Câu hỏi:** Sự vắng marker có phủ nhận nhu cầu boot vào mục tiêu không?

**Tự đối chiếu:** Không. Marker là tín hiệu hỗ trợ, không thay thế kiểm tra installed/running/boot policy.

### Ca J: Mô phỏng yêu cầu removal

Kế hoạch cài metapackage muốn gỡ một phần mềm còn cần, rào chắn --no-remove từ chối.

**Câu hỏi:** Có nên bỏ rào chắn và thêm -y không?

**Tự đối chiếu:** Không. Điều tra dependency, nguồn và mục tiêu. Solver có một lời giải chưa đồng nghĩa lời giải ấy phù hợp vận hành.

## 19. Biên bản trước và sau cập nhật

```text
Máy/môi trường, series Ubuntu và kiến trúc:
Dòng/metapackage và lý do giữ dòng:
Kernel/build trước:
Kernel image/modules/headers mục tiêu:
Nguồn và kế hoạch APT đã đọc:
Đường boot và kernel fallback:
Dung lượng, package state:
DKMS/driver/Secure Boot liên quan:
Kết quả giao dịch và hook/initramfs:
Điều phối workload và mốc reboot:
Mốc boot/boot ID sau:
Kernel/build thực tế sau boot:
Mapping package tương ứng:
Mạng, lưu trữ, dịch vụ và workload đã kiểm tra:
Lỗi/phần chưa kiểm chứng:
Quyết định mở lại phục vụ hoặc dùng fallback:
Mốc theo dõi và công việc tiếp theo:
```

Không lưu secret mở khóa/MOK/password vào bản ghi chia sẻ. Ghi cách truy cập theo quy trình, không ghi nội dung credential.

Biên bản “apt thành công, đã reboot” còn thiếu mốc kernel và chức năng. Một kết luận tốt nói chính xác mục tiêu nào đã đạt và bằng chứng tương ứng.

## 20. Câu hỏi tự kiểm tra

1. Vì sao image mới installed nhưng uname vẫn báo kernel cũ trước reboot là bình thường?
2. Metapackage giải quyết điều gì mà một image gắn release cụ thể không tự đảm bảo?
3. Vì sao tên linux-generic không áp dụng cho mọi máy Ubuntu?
4. Vì sao một cập nhật kernel có thể cần cài package tên mới?
5. Những điều kiện nào cần xem trước reboot ngoài trạng thái image?
6. Vì sao DKMS installed cho kernel cũ chưa đủ cho đích?
7. Vì sao không mặc định mọi Ubuntu dùng cùng initramfs generator?
8. Có một lần boot mới đã đủ chứng minh vào đúng kernel chưa?
9. Vì sao uname -r có thể cần bổ sung build/version signature?
10. Vì sao giữ kernel cũ là đường phục hồi nhưng không phải rollback toàn hệ thống?
11. Vì sao Livepatch không thay thế việc boot vào toàn bộ image mới?
12. Những phép kiểm tra chức năng nào phải được chọn theo vai trò máy?

Cập nhật kernel qua gói là một chuỗi có kiểm chứng: **đúng dòng gói → cài và chuẩn bị boot hoàn tất → boot đúng kernel → chức năng đạt yêu cầu**. Giữ đủ các mốc này giúp tránh nhầm việc có bản mới trên disk với việc hệ thống đã thực sự áp dụng và vận hành tốt.
