# Kiểm tra kernel đang chạy và các kernel đã cài

Khi Ubuntu vừa cập nhật kernel, lệnh `uname -r` có thể vẫn hiển thị phiên bản cũ. Đây chưa phải dấu hiệu cập nhật thất bại: kernel đang chạy trong bộ nhớ và các gói kernel nằm trên đĩa là hai trạng thái khác nhau. Ngược lại, nhìn thấy một thư mục headers hoặc một tệp trong `/boot` cũng chưa đủ để kết luận máy đang sử dụng kernel đó.

Bài học hướng dẫn thu thập và đối chiếu các trạng thái này trên Ubuntu, phục vụ kiểm kê trước bảo trì và chẩn đoán sau cập nhật. Môi trường minh họa là Ubuntu 24.04 LTS dùng Bash; tên gói và cách chia gói có thể khác giữa các bản Ubuntu, kiến trúc và loại kernel. Các số phiên bản bên dưới là dữ liệu minh họa, không phải khuyến nghị phiên bản hiện hành.

## 1. Mục tiêu và giới hạn thực hành

Sau bài học, bạn có thể:

- Xác định release, thông tin bản dựng và kiến trúc mà kernel đang chạy báo cáo.
- Liệt kê các gói ảnh kernel đã cài; phân biệt chúng với headers, modules và metapackage.
- Đối chiếu kernel đang chạy với cơ sở dữ liệu dpkg, tệp trong `/boot` và cây `/lib/modules`.
- Giải thích vì sao kernel mới đã cài có thể chưa chạy, và vì sao container hoặc WSL cần được diễn giải riêng.
- Lập báo cáo có bằng chứng, nêu rõ điều gì đã xác nhận và điều gì còn chưa biết.

Toàn bộ lệnh trong bài dùng để đọc thông tin. Không cần cài hoặc gỡ gói, chạy `apt update`, sửa GRUB, tạo lại initramfs, nạp/gỡ module hay khởi động lại máy. Chạy bằng tài khoản thông thường trước; nếu một nguồn thông tin bị giới hạn quyền, ghi nhận giới hạn đó. Không thay đổi chính sách bảo vệ của hệ thống chỉ để hoàn thành bài thực hành.

## 2. Năm câu hỏi cần tách biệt

| Câu hỏi | Nguồn bằng chứng chính | Nguồn đó chưa chứng minh điều gì? |
|---|---|---|
| Kernel nào đang thực thi? | `uname -r`, `/proc/version` | Không liệt kê mọi kernel đã cài trên đĩa. |
| Những gói kernel nào đã cài trong môi trường này? | Cơ sở dữ liệu dpkg và trạng thái gói | Không chứng minh bootloader đã chọn gói đó hoặc tệp còn nguyên vẹn. |
| Có những tệp phục vụ khởi động nào? | `/boot`, `/lib/modules`, thông tin mount | Tệp tồn tại không tự chứng minh gói được dpkg quản lý hay kernel đang chạy. |
| APT đang đề xuất phiên bản nào? | `apt-cache policy` | Candidate không đồng nghĩa đã cài hoặc đang chạy. |
| Lần khởi động tiếp theo sẽ chọn kernel nào? | Cấu hình và trạng thái thực tế của chuỗi khởi động | Không thể kết luận chắc chỉ từ `uname`, tên gói mới nhất hoặc symlink `/vmlinuz`. |

Các nguồn này có thể hợp lệ nhưng nói về những đối tượng khác nhau. Trên container, `uname` phản ánh kernel dùng chung với máy chủ, còn dpkg thường chỉ mô tả hệ tệp của container. Trong chroot, bạn thay đổi gốc hệ tệp nhìn thấy, không khởi động một kernel mới.

## 3. Xác định kernel đang chạy

### 3.1. Đọc thông tin trực tiếp

Chạy từng lệnh:

```bash
uname -r
uname -v
uname -m
cat /proc/sys/kernel/osrelease
cat /proc/version
```

Ý nghĩa:

| Lệnh | Cách đọc |
|---|---|
| `uname -r` | Kernel release, thường gồm dòng phiên bản, ABI Ubuntu và flavor. |
| `uname -v` | Chuỗi thông tin bản dựng kernel; có thể chứa số build, đặc tính build và thời điểm biên dịch. |
| `uname -m` | Tên kiến trúc máy mà kernel báo cáo, chẳng hạn `x86_64` hoặc `aarch64`. |
| `cat /proc/sys/kernel/osrelease` | Một cách khác để đọc release của kernel đang chạy. |
| `cat /proc/version` | Chuỗi mô tả kernel đang chạy, thường kèm thông tin công cụ biên dịch và bản dựng. |

`uname -r` và `/proc/sys/kernel/osrelease` thông thường cho cùng release. Không dùng thời điểm trong `uname -v` để suy ra máy đã khởi động lúc nào: đó là thông tin bản dựng, không phải thời điểm boot. Ý nghĩa các tùy chọn được mô tả trong [tài liệu uname](https://man7.org/linux/man-pages/man1/uname.1.html); vai trò của `/proc/version` được mô tả trong [tài liệu proc_version](https://man7.org/linux/man-pages/man5/proc_version.5.html).

Có thể dùng `uname -a` để quan sát nhanh nhiều trường, nhưng khi lập báo cáo nên tách `-r`, `-v` và `-m` thành các dòng riêng. Chuỗi `uname -a` còn có hostname và các trường khác nên không thuận tiện để tách bằng vị trí cố định.

### 3.2. Đọc cấu trúc release Ubuntu

Giả sử kết quả là:

```text
6.8.0-90-generic
```

| Thành phần | Diễn giải trong ví dụ |
|---|---|
| `6.8.0` | Phần phiên bản nền của dòng kernel Ubuntu đang dùng. |
| `90` | Số ABI trong cách đặt tên kernel Ubuntu. |
| `generic` | Flavor, tức biến thể kernel được xây dựng cho một nhóm nhu cầu. |

Một gói ảnh tương ứng có thể mang tên `linux-image-6.8.0-90-generic`, trong khi trường Version của gói có thể là `6.8.0-90.91`. Số upload `.91` trong phiên bản gói không xuất hiện theo cùng hình thức trong `uname -r`. Vì vậy, không so sánh hai chuỗi này bằng phép so sánh bằng nhau rồi kết luận sai lệch.

Ubuntu có thể tích hợp các bản sửa lỗi từ upstream vào gói mà vẫn giữ phần nền như `6.8.0`. Chỉ nhìn phần đầu của release không đủ đánh giá mức bản vá. Xem cấu trúc `<base>-<ABI>.<upload>` và vai trò các gói tại [tài liệu đóng gói kernel Ubuntu](https://ubuntu.com/kernel/docs/reference/ubuntu-kernel-source-packaging/).

Flavor cũng quan trọng. `generic`, các biến thể cloud và các kernel dành cho thiết bị cụ thể không phải những tên có thể thay thế tùy ý. Hai kernel có phần số giống nhau nhưng flavor khác nhau là hai mục cần kiểm kê riêng. HWE là cơ chế cung cấp dòng kernel mới hơn cho bản LTS, không phải một trường trạng thái trong `uname`. Xem [các loại kernel Ubuntu](https://ubuntu.com/kernel/docs/reference/ubuntu-kernels/) và [tài liệu HWE](https://ubuntu.com/kernel/docs/reference/hwe-kernels/).

### 3.3. Không nhầm phiên bản Ubuntu với phiên bản kernel

```bash
cat /etc/os-release
```

Thông tin như `VERSION_ID="24.04"` mô tả bản phân phối trong hệ tệp hiện tại. Nó không có nghĩa kernel release phải bắt đầu bằng `24.04`. Trong container hoặc chroot, thông tin bản phân phối này còn có thể thuộc về môi trường khác với hệ điều hành quản lý kernel thực sự.

Tương tự, `x86_64` do `uname -m` báo cáo và `amd64` trong cột kiến trúc gói Ubuntu là hai cách đặt tên thường gặp ở hai lớp công cụ. Không coi khác biệt cách viết này là lỗi kiến trúc.

## 4. Xác định môi trường trước khi giải thích kết quả

Trên hệ thống có công cụ systemd, thử:

```bash
systemd-detect-virt
systemd-detect-virt --container
systemd-detect-virt --vm
systemd-detect-virt --chroot
```

Các lệnh này là những phép kiểm tra riêng. Mã thoát khác 0 khi không phát hiện loại môi trường được hỏi là kết quả bình thường, không phải bằng chứng kernel bị lỗi. Một số môi trường tối giản không có công cụ này; ghi nhận điều đó thay vì cài thêm chỉ để tiếp tục bài học. Công cụ cũng không thay thế thông tin triển khai do người quản trị cung cấp. Xem [tài liệu systemd-detect-virt](https://manpages.debian.org/bookworm/systemd/systemd-detect-virt.1.en.html).

| Môi trường | Cách diễn giải |
|---|---|
| Máy vật lý Ubuntu | Kernel chạy trên máy; dpkg mô tả gói trong hệ tệp đang truy vấn. Vẫn cần kiểm tra mount và nguồn kernel. |
| Máy ảo Ubuntu | Máy khách có kernel của nó. `uname` trong máy khách không kiểm kê kernel của máy chủ ảo hóa. |
| Container Linux | Container thường dùng chung kernel với máy chủ. Không thấy gói ảnh kernel tương ứng trong container có thể hoàn toàn bình thường. |
| Chroot | Kernel là kernel của hệ thống bên ngoài chroot; dpkg đọc cơ sở dữ liệu trong hệ tệp chroot. |
| WSL | Cần xác định WSL 1 hay WSL 2 và cấu hình triển khai. Với WSL 2, kernel thường do môi trường WSL cung cấp, không do gói `linux-image-*` trong bản Ubuntu đó quản lý. |

Nếu đang kiểm tra từ container hoặc chroot, báo cáo phải ghi rõ phạm vi. Không dùng danh sách gói của môi trường đó để kết luận máy chủ không có kernel.

## 5. Nhận diện các nhóm gói liên quan đến kernel

| Nhóm gói | Vai trò | Có đủ để kết luận có ảnh kernel tương ứng? |
|---|---|---|
| `linux-image-<release>` | Gói ảnh kernel cho một release/flavor cụ thể. | Trạng thái installed là bằng chứng ở lớp quản lý gói; vẫn cần đối chiếu tệp khi chẩn đoán. |
| `linux-image-unsigned-<release>` | Dạng ảnh kernel không ký theo cách đóng gói tương ứng. | Cần phân biệt với ảnh được ký; không suy ra khả năng boot dưới Secure Boot chỉ từ tên. |
| `linux-modules-<release>` | Các module kernel được đóng gói cho release đó. | Không; danh sách module không thay thế ảnh kernel. |
| `linux-modules-extra-<release>` | Nhóm module bổ sung trong các cách chia gói có sử dụng nó. | Không; cũng không phải gói luôn tồn tại ở mọi bản Ubuntu. |
| `linux-headers-<...>` | Header phục vụ xây dựng module ngoài cây nguồn và các công việc phát triển liên quan. | Không; chỉ cài headers không tạo thành một kernel có thể khởi động. |
| `linux-generic`, `linux-image-generic` và các metapackage khác | Theo dõi các gói thích hợp thông qua phụ thuộc. | Bản thân metapackage không phải tệp ảnh kernel mang một release cụ thể. |

Trên Ubuntu 24.04, bạn có thể gặp cả `linux-modules` và `linux-modules-extra`. Cách chia gói đã thay đổi ở các bản Ubuntu mới hơn; chẳng hạn tài liệu đóng gói nêu thay đổi gom module từ Ubuntu 26.04. Vì vậy, không đặt tiêu chí “thiếu modules-extra là lỗi” cho mọi máy. Vai trò của metapackage và flavor được giải thích trong [bảng thuật ngữ kernel Ubuntu](https://ubuntu.com/kernel/docs/reference/glossary/) và [tài liệu đóng gói](https://ubuntu.com/kernel/docs/reference/ubuntu-kernel-source-packaging/).

Metapackage giúp theo dõi dòng kernel qua các bản cập nhật. Số Version của `linux-generic` không phải bằng chứng rằng release có hình thức giống hệt đang chạy. Một máy cũng có thể cài đồng thời nhiều ảnh kernel để giữ lựa chọn khởi động dự phòng.

## 6. Liệt kê gói kernel bằng dpkg

### 6.1. Quan sát cả tên gói và trạng thái

Để không nhầm bản ghi còn sót với gói đã cài, hiển thị đồng thời phiên bản, kiến trúc và trạng thái:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\t${db:Status-Status}\n' |
  awk -F '\t' '$1 ~ /^linux-(image|modules|headers)(-|:|$)/'
```

Năm cột lần lượt là tên gói, phiên bản gói, kiến trúc, trạng thái viết tắt và trạng thái hiện tại viết đầy đủ. Lệnh truy vấn cơ sở dữ liệu dpkg sẵn có trong môi trường hiện tại; không truy vấn trực tiếp kho mạng.

Ví dụ dữ liệu rút gọn:

```text
linux-image-6.8.0-89-generic     6.8.0-89.90   amd64  rc   config-files
linux-image-6.8.0-90-generic     6.8.0-90.91   amd64  ii   installed
linux-image-6.8.0-91-generic     6.8.0-91.92   amd64  hi   installed
linux-headers-6.8.0-92-generic   6.8.0-92.93   amd64  ii   installed
linux-image-generic            6.8.0-91.92   amd64  ii   installed
```

Đây là ví dụ để luyện đọc trạng thái, không phải danh sách phiên bản đã phát hành.

- Dòng `rc` còn bản ghi cấu hình sau khi gỡ; không tính là ảnh kernel đang được cài.
- Dòng `ii` biểu thị yêu cầu cài và trạng thái installed; vẫn chưa nói kernel đó đang chạy.
- Dòng `hi` biểu thị gói được giữ ở trạng thái hold và hiện vẫn installed. Chỉ lọc chuỗi `ii` có thể bỏ sót gói đã cài này.
- Dòng headers của release `92` không chứng minh ảnh kernel `92` đã cài.
- Dòng `linux-image-generic` là metapackage; không đếm nó như một ảnh kernel bổ sung.

Trạng thái viết tắt còn có vị trí báo lỗi. Chẳng hạn ký hiệu yêu cầu cài lại cần được ghi nhận riêng; trạng thái `installed` không phải phép kiểm tra tính toàn vẹn của mọi tệp. Các trạng thái như unpacked hoặc half-configured cũng không nên được trình bày như một lần cài hoàn tất bình thường. Xem ý nghĩa các trường và cách định dạng tại [tài liệu dpkg-query](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

### 6.2. Chỉ lấy ảnh kernel theo phiên bản đang ở trạng thái installed

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\t${db:Status-Status}\n' |
  awk -F '\t' '$5 == "installed" && $1 ~ /^linux-image(-unsigned)?-[0-9]/'
```

Bộ lọc trên phù hợp với cách đặt tên ảnh kernel theo phiên bản thường gặp của Ubuntu. Nó giữ cả ảnh có dạng `linux-image-unsigned-...`, loại metapackage như `linux-image-generic`, và không tính bản ghi `config-files`. Nó không nhằm phát hiện mọi kernel tùy chỉnh với tên gói riêng.

Kết quả rỗng có nghĩa không có bản ghi thỏa bộ lọc trong cơ sở dữ liệu đang truy vấn. Trước khi kết luận bất thường, xác định đây có phải container, chroot, WSL hoặc hệ thống dùng kernel ngoài dpkg hay không.

Không suy ra kernel đang chạy từ số lượng dòng. Hai gói ảnh cùng installed chỉ cho biết dpkg ghi nhận cả hai đã cài; `uname -r` mới xác định release đang chạy.

### 6.3. Dùng mẫu tên gói đúng cách

Khi cần truy vấn một nhóm cụ thể, đặt mẫu trong dấu nháy:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Abbrev}\t${db:Status-Status}\n' 'linux-image-*'
```

Dấu nháy giữ `*` để dpkg-query xử lý. Nếu bỏ dấu nháy, shell có thể mở rộng mẫu thành tên tệp trong thư mục hiện tại trước khi chương trình chạy.

Với cách truy vấn bằng mẫu, mẫu không khớp có thể làm dpkg-query báo không tìm thấy và trả mã thoát khác 0. Đây không đồng nghĩa cơ sở dữ liệu hỏng. Lệnh lấy toàn bộ bản ghi rồi lọc bằng awk ở trên thuận tiện khi muốn lập danh sách mà không phụ thuộc việc từng nhóm có tồn tại hay không.

## 7. Đối chiếu với ảnh kernel và module trên đĩa

### 7.1. Tìm gói sở hữu đường dẫn ảnh của kernel đang chạy

Trong cùng phiên Bash:

```bash
running_release=$(uname -r)
printf 'Kernel đang chạy: %s\n' "$running_release"
dpkg-query -S "/boot/vmlinuz-$running_release"
```

Nếu nhận được dạng:

```text
linux-image-6.8.0-90-generic: /boot/vmlinuz-6.8.0-90-generic
```

dpkg ghi nhận đường dẫn này thuộc gói được nêu. Tiếp tục truy vấn tên gói đúng theo kết quả, chẳng hạn:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Abbrev}\t${db:Status-Status}\n' linux-image-6.8.0-90-generic
```

Thay tên ví dụ bằng tên thật của máy. Không ghép tên gói một cách cứng nhắc từ release rồi mặc định mọi hệ thống đều dùng dạng signed hoặc unsigned giống nhau.

`dpkg-query -S` tra quyền sở hữu trong cơ sở dữ liệu gói. Nó không kiểm tra nội dung tệp còn nguyên vẹn hoặc tệp còn tồn tại. Nếu không tìm thấy, các khả năng gồm:

- Kernel do host hoặc môi trường WSL cung cấp.
- Đang đứng trong chroot hoặc một hệ tệp khác với nơi quản lý kernel.
- Kernel được cài thủ công hoặc được quản lý theo cách khác.
- Gói ảnh đã bị gỡ sau khi máy boot, nhưng kernel cũ vẫn tiếp tục chạy trong bộ nhớ.
- Đường dẫn ảnh hoặc cách đóng gói khác với giả định của lệnh.

Không có ánh xạ dpkg là một dữ kiện để điều tra, không phải kết luận tức thì rằng hệ thống đã hỏng.

### 7.2. Liệt kê tệp khởi động và cây module

```bash
find /boot -maxdepth 1 -type f \( -name 'vmlinuz-*' -o -name 'initrd.img-*' -o -name 'config-*' -o -name 'System.map-*' \) -printf '%f\n' |
  sort -V
find /lib/modules -mindepth 1 -maxdepth 1 -type d -printf '%f\n' |
  sort -V
```

Giới hạn độ sâu giúp quan sát các mục trực tiếp cần kiểm kê, tránh quét toàn bộ hệ thống. `sort -V` chỉ giúp đọc tên theo thứ tự thuận tiện; thứ tự đó không xác định kernel mặc định hoặc phù hợp nhất.

| Đường dẫn thường gặp | Nội dung và giới hạn suy luận |
|---|---|
| `/boot/vmlinuz-<release>` | Ảnh kernel trên đĩa. Tồn tại không chứng minh nó đang chạy hoặc sẽ được chọn lần boot tới. |
| `/boot/initrd.img-<release>` | Initramfs dùng trong giai đoạn khởi động sớm ở cấu hình tương ứng. Thường được tạo bởi công cụ hệ thống. |
| `/boot/config-<release>` | Cấu hình bản dựng được lưu cùng kernel theo cách đóng gói thông thường. |
| `/boot/System.map-<release>` | Bảng ký hiệu của bản dựng kernel tương ứng. |
| `/lib/modules/<release>` | Cây module và dữ liệu liên quan đến release; không phải danh sách mọi module đang được nạp. |

Nếu `find` báo đường dẫn không tồn tại hoặc không đủ quyền, ghi nguyên nhân đó vào báo cáo. Trên container tối giản, không có `/boot` hay cây module của host có thể là thiết kế bình thường.

Đối chiếu riêng release đang chạy:

```bash
ls -l -- "/boot/vmlinuz-$running_release"
ls -ld -- "/lib/modules/$running_release"
```

Lệnh thứ hai chỉ kiểm tra thư mục, không xác minh đủ mọi module. Một kernel có thể đang sử dụng module đã nạp trong bộ nhớ dù các tệp tương ứng trên đĩa đã bị thay đổi hoặc gỡ; các hoạt động cần nạp module khác về sau vẫn có thể gặp vấn đề. Nếu chỉ muốn quan sát các module đang được nạp và môi trường hỗ trợ, có thể dùng `lsmod`. Không coi mọi tệp `.ko` trong cây module là đang chạy.

Một số tệp như initramfs được sinh bởi script cài đặt, nên không tìm thấy chủ sở hữu bằng `dpkg-query -S` không tự động là lỗi. Công cụ dpkg không liệt kê mọi tệp do maintainer script sinh ra; xem giới hạn này trong [tài liệu dpkg-query](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

### 7.3. Kiểm tra filesystem chứa /boot

```bash
findmnt --target /boot
```

Lệnh hiển thị filesystem đang chứa đường dẫn `/boot`. Nếu `/boot` không là mount riêng, kết quả có thể là filesystem gốc `/`. Nếu sơ đồ triển khai yêu cầu phân vùng `/boot` riêng nhưng kết quả không đúng như dự kiến, phải xác minh trạng thái mount trước khi diễn giải danh sách tệp.

Một thư mục `/boot` có tồn tại không chứng minh phân vùng cần dùng đã được mount vào đó. Dữ liệu nhìn thấy trong thư mục nền có thể khác dữ liệu trên phân vùng khởi động thực tế. Trong bài này chỉ ghi nhận và báo sự khác biệt, không mount hoặc sửa cấu hình.

### 7.4. Hiểu đúng các symlink ở thư mục gốc

Một số hệ thống có các đường dẫn sau:

```bash
ls -l -- /vmlinuz /vmlinuz.old /initrd.img /initrd.img.old
```

Không có một hoặc nhiều đường dẫn trên có thể là bình thường tùy cách cài đặt. Nếu có, chúng phản ánh các liên kết tệp trên đĩa do công cụ quản lý duy trì. Đích của `/vmlinuz` không phải phép đo kernel đang chạy. Đích đó cũng chưa đủ chứng minh bootloader sẽ chọn kernel tương ứng ở lần khởi động tiếp theo.

Không đổi symlink, xóa ảnh kernel hoặc chỉnh GRUB để làm cho kết quả “khớp” trong bài thực hành.

## 8. Phân biệt installed, candidate và yêu cầu khởi động lại

### 8.1. Đọc chính sách APT hiện có

```bash
apt-cache policy linux-generic linux-image-generic
```

Nếu máy dùng metapackage khác, truy vấn đúng tên gói đó. Trên máy không có các gói generic này, kết quả có thể không có Installed hoặc Candidate phù hợp; không chuyển dòng kernel chỉ để tạo đầu ra giống ví dụ.

- `Installed`: phiên bản gói đang được cài theo dữ liệu quản lý gói.
- `Candidate`: phiên bản mà chính sách APT hiện tại sẽ ưu tiên để cài hoặc nâng cấp.
- Bảng phiên bản: các phiên bản và nguồn mà cache APT hiện biết.

Đây là thông tin từ cache và cấu hình APT hiện có, có thể chưa phản ánh thay đổi mới nhất ở kho. Bài kiểm kê không yêu cầu làm mới cache. Candidate mới hơn Installed chỉ cho biết có lựa chọn cập nhật theo dữ liệu hiện có; nó chưa chứng minh cập nhật đã xảy ra.

Với một metapackage, Installed cũng là phiên bản của chính metapackage. Muốn biết các ảnh kernel đã cài, quay lại danh sách gói ảnh theo phiên bản. Phân biệt công cụ APT và cơ sở dữ liệu dpkg được trình bày trong [hướng dẫn quản lý gói Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

### 8.2. Ghi nhận dấu hiệu cần reboot

```bash
if [ -e /run/reboot-required ]; then
  cat /run/reboot-required
  if [ -r /run/reboot-required.pkgs ]; then
    cat /run/reboot-required.pkgs
  fi
else
  printf 'Không thấy /run/reboot-required trong môi trường hiện tại.\n'
fi
```

Sự hiện diện của dấu hiệu này có ích khi báo cáo bảo trì, nhưng không chỉ ra chắc chắn release nào sẽ được boot. Không thấy nó cũng không chứng minh mọi thay đổi đều đã có hiệu lực hoặc máy không cần reboot theo bất kỳ lý do nào.

Trong trường hợp thông thường, cài một ảnh kernel mới không thay thế ngay kernel đang thực thi. Để chạy release mới thường cần khởi động vào ảnh đó theo quy trình bảo trì. Ngoại lệ như Livepatch có thể áp dụng một số bản vá lên kernel đang chạy mà không đổi release theo cách người học mong đợi. Vì vậy, bài kiểm kê phiên bản không thay thế kiểm tra đầy đủ trạng thái bản vá và hỗ trợ bảo mật.

## 9. Dùng nhật ký để bổ sung bằng chứng

Trên máy sử dụng journal của systemd, có thể tìm thông báo khởi động kernel của lần boot hiện tại:

```bash
journalctl -k -b --no-pager --grep='Linux version'
```

`-k` chọn thông điệp kernel, `-b` giới hạn ở lần boot hiện tại. Nếu có dòng nhận diện kernel lúc khởi động, đối chiếu release trong đó với `uname -r`.

Không thấy kết quả có thể do quyền đọc, journal không lưu thông điệp cần tìm hoặc môi trường không cung cấp journal của host. Nó không phủ định kết quả `uname`. Trong container, khả năng truy cập nhật ký kernel còn phụ thuộc cách triển khai; không mặc định journal bên trong là đầy đủ nhật ký của máy chủ.

Nhật ký giúp bổ sung lịch sử sự kiện, còn `uname -r` là nguồn trực tiếp cho release đang chạy ở thời điểm thu thập. Không dùng nhật ký của một lần boot cũ để thay cho phép đo hiện tại.

## 10. Thực hành: lập một báo cáo kiểm kê có thể đối chiếu

### 10.1. Bối cảnh

Bạn được giao kiểm tra một máy Ubuntu trước cửa sổ bảo trì. Người vận hành cho biết máy vừa có cập nhật gói, nhưng chưa xác nhận máy đã reboot hay chưa. Nhiệm vụ là mô tả trạng thái hiện tại bằng bằng chứng, chưa thực hiện thay đổi.

Nếu thực hành trong container, WSL hoặc chroot, vẫn làm các bước phù hợp nhưng ghi rõ giới hạn. Không cần tạo một môi trường giống hệt các số phiên bản minh họa.

### 10.2. Bước 1 — Ghi thời điểm và phạm vi

```bash
date -Is
cat /etc/os-release
uname -m
systemd-detect-virt
```

Ghi lại:

1. Thời điểm và múi giờ theo máy đang kiểm tra.
2. Bản Ubuntu của hệ tệp hiện tại.
3. Môi trường: vật lý, VM, container, chroot, WSL hay chưa xác định.
4. Nguồn gói và tệp bạn đang nhìn thấy thuộc máy hay thuộc môi trường con nào.

Nếu không có `systemd-detect-virt`, dùng thông tin triển khai được cung cấp và ghi rõ nguồn đó. Không suy diễn “máy vật lý” chỉ vì công cụ không có sẵn.

### 10.3. Bước 2 — Ghi nhận kernel đang chạy

```bash
running_release=$(uname -r)
printf 'release=%s\n' "$running_release"
uname -v
cat /proc/sys/kernel/osrelease
cat /proc/version
```

Đưa release đầy đủ vào báo cáo, bao gồm flavor. Chỉ rút gọn thành “kernel 6.8” sẽ làm mất ABI và biến thể cần cho việc đối chiếu.

### 10.4. Bước 3 — Phân loại bản ghi gói

Chạy lệnh kiểm kê đầy đủ ở mục 6.1, sau đó bộ lọc ảnh kernel installed ở mục 6.2.

Tách kết quả thành:

- Ảnh kernel theo phiên bản đang installed.
- Headers và modules liên quan.
- Metapackage đang theo dõi dòng kernel, nếu xác định được.
- Bản ghi không ở trạng thái installed và các dấu hiệu trạng thái chưa hoàn tất.

Không cộng headers, metapackage và bản ghi `rc` vào số lượng ảnh kernel đã cài. Nếu có gói hold, giữ nguyên thông tin đó trong báo cáo; không bỏ hold.

### 10.5. Bước 4 — Đối chiếu với đĩa

```bash
dpkg-query -S "/boot/vmlinuz-$running_release"
ls -l -- "/boot/vmlinuz-$running_release"
ls -ld -- "/lib/modules/$running_release"
findmnt --target /boot
```

Bổ sung danh sách ảnh và initramfs theo mục 7 nếu cần. Nếu một lệnh thất bại, ghi rõ đó là không có đường dẫn, không có ánh xạ gói hay không đủ quyền. Các nguyên nhân này dẫn tới những hướng điều tra khác nhau.

Kết luận “gói sở hữu đường dẫn”, “tệp đang tồn tại” và “release đang chạy” phải có bằng chứng riêng. Một lệnh duy nhất không thay thế cả ba.

### 10.6. Bước 5 — Ghi nhận thông tin bổ sung

Kiểm tra chính sách APT của metapackage thực tế nếu đã biết tên, dấu hiệu reboot-required và nhật ký nếu môi trường cho phép. Mọi phần chưa đọc được phải được ghi là chưa xác định, không điền bằng một giá trị đoán.

Không chuyển từ kiểm kê sang nâng cấp hoặc sửa bootloader trong bước này.

### 10.7. Bước 6 — Viết kết luận theo dữ kiện

Mẫu báo cáo sau dùng dữ liệu giả định:

```text
Thời điểm: ghi theo kết quả date -Is của lần kiểm tra
Phạm vi: máy ảo Ubuntu 24.04; lệnh chạy trong máy khách

Kernel đang chạy:
  Release: 6.8.0-90-generic
  Nguồn: uname -r; khớp /proc/sys/kernel/osrelease

Ảnh kernel theo dpkg:
  6.8.0-90-generic: installed
  6.8.0-91-generic: installed, đang hold
  6.8.0-89-generic: config-files, không tính là ảnh đã cài
  Chỉ có headers cho 6.8.0-92-generic, chưa thấy gói ảnh tương ứng
  linux-image-generic là metapackage, không tính thêm một ảnh

Đối chiếu đĩa:
  Ảnh vmlinuz của release 90 đang tồn tại
  dpkg ghi nhận ảnh này thuộc linux-image-6.8.0-90-generic
  Có thư mục /lib/modules/6.8.0-90-generic
  Filesystem chứa /boot đã được ghi nhận theo findmnt

Kết luận:
  Máy hiện chạy release 90; dpkg còn ghi nhận ảnh release 91 đã cài.
  Chưa có bằng chứng release 91 đã từng được khởi động.
  Chưa xác định kernel được chọn cho lần boot tiếp theo.
  Không có thay đổi hệ thống trong lần kiểm kê này.
```

Nếu chưa kiểm tra đĩa, thay phần đó bằng “chưa kiểm tra”, không chép kết quả giả định. Nếu Candidate của APT khác Installed, ghi riêng hai trường và thời điểm quan sát; không sửa kết luận về kernel đang chạy theo Candidate.

## 11. Các tình huống thường gặp và cách diễn giải

| Quan sát | Kết luận hợp lý | Kiểm tra tiếp theo trong phạm vi chỉ đọc |
|---|---|---|
| `uname` là release cũ, ảnh release mới installed | Kernel mới có trên đĩa theo dpkg nhưng chưa phải kernel đang chạy. | Đối chiếu ảnh, module, môi trường và thông tin lần boot; chưa kết luận cập nhật thất bại. |
| Chỉ thấy headers của một release | Chưa có bằng chứng ảnh kernel của release đó đã cài. | Tìm gói ảnh theo phiên bản và trạng thái đầy đủ. |
| `dpkg -l` có dòng `rc` cho ảnh cũ | Còn bản ghi cấu hình; không tính là ảnh đã cài. | Dùng `db:Status-Status` để tránh lọc nhầm. |
| Gói có trạng thái `hi` | Gói đang installed và được giữ; vẫn thuộc kiểm kê gói đã cài. | Ghi cả trạng thái hold, không chỉ tìm `ii`. |
| Không có gói ảnh khớp `uname` trong container | Có thể kernel thuộc host, khác phạm vi cơ sở dữ liệu gói đang đọc. | Xác định môi trường và đề nghị thu thập kiểm kê ở host theo phạm vi được giao. |
| Ảnh của kernel đang chạy không còn trong `/boot` | Kernel vẫn có thể chạy trong bộ nhớ; tệp trên đĩa và bộ nhớ đã khác nhau. | Kiểm tra mount, ánh xạ gói và môi trường; ghi nhận hạn chế cho lần khởi động sau. |
| Có thư mục `/lib/modules/<release>`, không thấy ảnh | Chỉ có bằng chứng cây module tồn tại. | Kiểm tra gói ảnh, đường dẫn ảnh và filesystem chứa `/boot`. |
| Không thấy `linux-modules-extra` | Chưa đủ kết luận thiếu module vì cách chia gói phụ thuộc bản Ubuntu và flavor. | Đối chiếu bản phát hành, gói modules thực tế và nhu cầu của môi trường. |
| Candidate mới hơn Installed | Cache APT có lựa chọn phiên bản mới hơn theo chính sách hiện tại. | Giữ riêng dữ kiện candidate, installed và running; không cài trong bài này. |
| `/vmlinuz` trỏ tới ảnh mới nhưng `uname` vẫn cũ | Symlink trên đĩa khác kernel đang thực thi. | Không dùng symlink để kết luận lần boot tiếp theo sẽ chọn gì. |
| `/boot` không nằm trên filesystem dự kiến | Có thể đang xem sai tập tệp so với sơ đồ triển khai. | Đối chiếu `findmnt --target /boot` với thông tin triển khai, chưa sửa mount. |
| Journal hoặc `/boot` bị từ chối quyền | Không thu thập được nguồn bằng chứng đó bằng tài khoản hiện tại. | Ghi giới hạn quyền và tiếp tục với những nguồn đọc được. |

Hai lỗi suy luận cần tránh là “tên lớn nhất chắc chắn đang chạy” và “không có gói trong môi trường hiện tại nghĩa là không có kernel”. Cả hai đều bỏ qua phạm vi và nguồn bằng chứng.

Một lỗi khác là dùng release để khẳng định máy đã có mọi bản vá bảo mật. Ubuntu có cơ chế backport; trạng thái cập nhật, nguồn gói, vòng hỗ trợ và Livepatch còn là những dữ kiện riêng. Kết quả của bài này là kiểm kê kernel, không phải chứng nhận an toàn của hệ thống.

## 12. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Đếm ảnh kernel đã cài**

Máy báo `uname -r` là `6.8.0-90-generic`. Danh sách gói rút gọn gồm:

```text
linux-image-6.8.0-89-generic     rc   config-files
linux-image-6.8.0-90-generic     ii   installed
linux-image-6.8.0-91-generic     hi   installed
linux-headers-6.8.0-92-generic   ii   installed
linux-image-generic            ii   installed
```

Có bao nhiêu ảnh kernel theo phiên bản được dpkg ghi nhận installed? Kernel nào đang chạy? Có thể khẳng định release 92 boot được chưa?

**Bài 2 — Ba lớp phiên bản**

Bạn quan sát:

- `uname -r`: `6.8.0-90-generic`.
- Gói `linux-image-generic`: Installed là `6.8.0-91.92`, Candidate là `6.8.0-92.93`.
- Chưa liệt kê các gói ảnh theo phiên bản.

Viết ba kết luận chắc chắn và hai điều chưa thể kết luận.

**Bài 3 — Container không có linux-image**

Trong một container Ubuntu, `uname -r` trả về release có flavor cloud, nhưng bộ lọc ảnh kernel installed không có kết quả. Một đồng nghiệp đề nghị cài `linux-image-generic` trong container để sửa “thiếu kernel”. Bạn giải thích kết quả hiện tại thế nào? Cần thu thập gì trước?

**Bài 4 — Symlink và lần boot tới**

`/vmlinuz` trỏ tới `/boot/vmlinuz-6.8.0-91-generic`, trong khi `uname -r` là `6.8.0-90-generic`. Hãy đánh giá hai phát biểu:

1. “Lệnh uname đang sai vì symlink đã trỏ sang kernel mới.”
2. “Nếu reboot ngay, chắc chắn máy sẽ chạy release 91.”

**Bài 5 — Mất ảnh trên đĩa**

`uname -r` vẫn trả về một release cụ thể nhưng `ls` báo không có ảnh tương ứng trong `/boot`. Nêu ít nhất ba khả năng cần xem xét và hai phép kiểm tra chỉ đọc.

**Bài 6 — Cùng tên Ubuntu, khác phạm vi**

Trong chroot Ubuntu 24.04, `/etc/os-release` báo 24.04 nhưng kernel release không giống dòng kernel bạn chờ đợi. Có phải bản Ubuntu trong chroot bị cài sai? Giải thích nguồn của từng thông tin.

### Gợi ý đáp án và lập luận

**Bài 1:** Có hai ảnh theo phiên bản installed: release `90` và `91`. Gói hold `hi` vẫn installed. Dòng `rc`, headers và metapackage không được tính thêm. Release `90` đang chạy theo `uname`. Chỉ có headers `92` chưa đủ chứng minh tồn tại ảnh kernel hoặc khả năng boot release `92`.

**Bài 2:** Ba kết luận chắc chắn từ dữ kiện đã cho:

1. Release đang chạy là `6.8.0-90-generic`.
2. Metapackage `linux-image-generic` có phiên bản Installed `6.8.0-91.92`.
3. Cache APT hiện ghi nhận Candidate của metapackage là `6.8.0-92.93`.

Chưa có danh sách ảnh theo phiên bản và trạng thái của chúng, nên cần kiểm kê trước khi khẳng định đầy đủ các ảnh đã cài. Cũng chưa biết kernel nào sẽ được chọn ở lần boot tới. Đừng đọc phiên bản metapackage như một kết quả `uname`.

**Bài 3:** Container thường dùng kernel của host; hệ tệp Ubuntu trong container có thể không cài gói ảnh nào. Cần xác nhận loại môi trường, phạm vi cơ sở dữ liệu dpkg và thông tin host nếu nhiệm vụ yêu cầu kiểm kê host. Kết quả hiện tại chưa tạo cơ sở cho việc cài kernel trong container. Việc cài một gói vào hệ tệp container cũng không thay thế kernel của host đang phục vụ nó.

**Bài 4:** Cả hai phát biểu đều vượt quá bằng chứng. `uname` đo kernel đang chạy, còn symlink là trạng thái trên đĩa; chúng có thể khác nhau sau cập nhật. Lần boot tiếp theo còn phụ thuộc chuỗi khởi động, cấu hình và lựa chọn thực tế. Bài này chỉ ghi nhận sự khác biệt, không reboot để thử.

**Bài 5:** Các khả năng gồm đang ở container/chroot, kernel được cung cấp ngoài dpkg, ảnh đã bị gỡ sau khi boot, hoặc filesystem `/boot` cần dùng chưa hiện diện đúng. Hai phép kiểm tra phù hợp là `findmnt --target /boot` và `dpkg-query -S "/boot/vmlinuz-$running_release"`; cần bảo đảm biến `running_release` đã được gán từ `uname -r`. Bổ sung phát hiện môi trường nếu chưa rõ. Không có tệp không làm kernel đang ở bộ nhớ dừng ngay, nhưng là dữ kiện cần điều tra trước bảo trì tiếp theo.

**Bài 6:** Chưa có bằng chứng cài sai. `/etc/os-release` mô tả hệ tệp Ubuntu trong chroot, còn `uname` phản ánh kernel của hệ thống bên ngoài đang thực thi. Chroot không tự khởi động kernel theo các gói nằm bên trong nó. Báo cáo phải ghi hai phạm vi này rõ ràng.

## 13. Tiêu chí hoàn thành

Bạn hoàn thành bài thực hành khi có thể cung cấp một báo cáo đáp ứng các điểm sau:

- Có thời điểm thu thập và xác định phạm vi môi trường.
- Ghi release đang chạy đầy đủ, gồm ABI và flavor nếu có, bằng nguồn trực tiếp.
- Liệt kê ảnh kernel installed theo trạng thái dpkg, không bỏ sót chỉ vì gói đang hold.
- Tách rõ ảnh kernel, modules, headers, metapackage và bản ghi còn cấu hình.
- Đối chiếu ít nhất một ảnh của kernel đang chạy với cơ sở dữ liệu gói và tệp trên đĩa, hoặc giải thích vì sao đối chiếu đó không áp dụng.
- Ghi nhận filesystem chứa `/boot` khi nó có liên quan đến môi trường đang kiểm tra.
- Phân biệt candidate của APT với phiên bản đã cài và release đang chạy.
- Không khẳng định kernel lần boot tới hoặc trạng thái bảo mật đầy đủ từ các bằng chứng chưa đủ.
- Giữ nguyên hệ thống trong suốt bài kiểm kê; mọi giới hạn truy cập và kết quả chưa xác định đều được ghi rõ.
