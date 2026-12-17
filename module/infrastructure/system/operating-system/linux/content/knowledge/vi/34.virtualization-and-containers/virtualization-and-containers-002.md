# Kiểm tra khả năng hỗ trợ KVM và cài libvirt

## Mục tiêu và phạm vi

Sau bài học, bạn có thể kiểm tra một máy Ubuntu có đủ điều kiện dùng KVM hay không, cài bộ công cụ quản lý máy ảo và phân biệt lỗi phần cứng, dịch vụ với lỗi quyền truy cập.

Môi trường thực hành là **Ubuntu 24.04 LTS, kiến trúc amd64/x86_64**, dùng nhân do Ubuntu cung cấp. Các cờ CPU và tên module dưới đây dành cho Intel/AMD, không áp dụng nguyên xi cho ARM. Chỉ thao tác trên máy bạn được phép quản trị. Nếu Ubuntu đang nằm trong một máy ảo, khả năng chạy KVM còn phụ thuộc nền tảng bên ngoài có hỗ trợ và cho phép ảo hóa lồng nhau hay không.

Bài này kết thúc ở bước xác nhận nền tảng sẵn sàng. Chưa tạo máy ảo, cấu hình bridge với Netplan, chuyển thiết bị vật lý vào máy ảo hay mở cổng quản trị từ xa.

## 1. Nhận diện các thành phần

| Thành phần | Vai trò |
|---|---|
| KVM | Phần của nhân Linux cung cấp khả năng ảo hóa có hỗ trợ phần cứng |
| QEMU | Chương trình ở không gian người dùng, cung cấp mô hình máy và thiết bị cho máy ảo; có thể dùng KVM để tăng tốc |
| libvirt | Lớp quản lý kết nối, cấu hình và vòng đời máy ảo |
| `virsh` | Công cụ dòng lệnh nói chuyện với libvirt |

Luồng quản lý có thể hình dung như sau:

```text
virsh → libvirt → QEMU → KVM trong nhân Linux → CPU
```

QEMU cũng hỗ trợ mô phỏng bằng phần mềm. Vì vậy, cài được QEMU hoặc thấy tên trình điều khiển QEMU chưa đủ để kết luận KVM đang khả dụng. [Tài liệu trình điều khiển QEMU của libvirt](https://www.libvirt.org/drvqemu.html) mô tả các bộ tăng tốc này.

Ở phía nhân, chương trình sử dụng KVM thông qua thiết bị `/dev/kvm`. Việc kiểm tra thiết bị này giúp nối thông tin CPU với trạng thái thực tế của hệ điều hành. [Tài liệu API KVM của nhân Linux](https://docs.kernel.org/virt/kvm/api.html) giải thích giao diện đó.

## 2. Xác định đúng máy đang kiểm tra

Mở terminal bằng tài khoản quản trị thông thường, không bắt đầu bằng một phiên `sudo -i`:

```bash
uname -m
uname -r
LC_ALL=C lscpu
systemd-detect-virt
```

- `uname -m` phải trả về `x86_64` để đi theo nhánh thực hành này.
- Ghi lại phiên bản nhân từ `uname -r` để đối chiếu khi đọc log.
- Trong `lscpu`, xem kiến trúc, hãng CPU và thông tin ảo hóa. Trên máy khách, dữ liệu phản ánh CPU mà máy khách được cung cấp, không nhất thiết toàn bộ khả năng của máy vật lý. [Tài liệu lscpu của dự án util-linux](https://github.com/util-linux/util-linux/blob/master/sys-utils/lscpu.1.adoc).
- `systemd-detect-virt` có thể in tên công nghệ như `kvm` hoặc `vmware`. Kết quả `none` cho biết công cụ không phát hiện môi trường ảo hóa; trường hợp không phát hiện có mã thoát khác 0, không phải lỗi cài đặt KVM. [Tài liệu systemd-detect-virt](https://www.freedesktop.org/software/systemd/man/latest/systemd-detect-virt.html).

Nếu đang trong VM hoặc môi trường được quản lý, đừng kết luận CPU vật lý không hỗ trợ chỉ vì không thấy cờ ảo hóa. Hãy xác nhận điều kiện của máy chủ hoặc gói dịch vụ với người quản trị. Không tìm cách vượt giới hạn thiết bị hay chính sách của môi trường đó.

## 3. Kiểm tra CPU, firmware và thiết bị KVM

### 3.1. Tìm dấu hiệu hỗ trợ CPU

Trên x86_64:

```bash
grep -m 1 -E '^flags[[:space:]]*:' /proc/cpuinfo
```

Trong dòng kết quả:

| Cờ | Ý nghĩa |
|---|---|
| `vmx` | Hỗ trợ mở rộng ảo hóa Intel VT-x |
| `svm` | Hỗ trợ mở rộng ảo hóa AMD-V/SVM |

Có cờ là một điều kiện cần, chưa phải kết luận cuối cùng. Firmware có thể chưa bật tính năng, hoặc hệ điều hành chưa có thiết bị KVM dùng được. Không có cờ trong một VM cũng có thể do nền tảng ngoài không cung cấp tính năng này. Xem điều kiện x86 trong [FAQ của dự án KVM](https://www.linux-kvm.org/page/FAQ).

### 3.2. Dùng công cụ kiểm tra của Ubuntu

```bash
sudo apt update
sudo apt install cpu-checker
sudo kvm-ok
```

`kvm-ok` thuộc gói `cpu-checker`. Công cụ kiểm tra cờ CPU, sự tồn tại của `/dev/kvm` và thực hiện thêm chẩn đoán khi chạy bằng root. [Trang hướng dẫn kvm-ok của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/kvm-ok.1.html).

Hai dòng thành công thường thấy là:

```text
INFO: /dev/kvm exists
KVM acceleration can be used
```

Nếu báo tính năng bị tắt trong BIOS/UEFI, người được quyền quản trị máy vật lý cần kiểm tra tùy chọn Intel Virtualization Technology/VT-x hoặc AMD SVM theo tài liệu hãng. Việc đổi firmware có thể cần khởi động lại, nên phải sắp xếp trước trên máy đang phục vụ công việc. Cài lại libvirt không thay đổi được thiết lập firmware.

### 3.3. Đối chiếu trạng thái nhân

```bash
ls -l /dev/kvm
lsmod | grep -E '^kvm'
```

Trên cấu hình Ubuntu thông thường, có module chung `kvm` cùng `kvm_intel` hoặc `kvm_amd` tương ứng CPU. Không cần nạp cả hai module theo hai hãng. Tên module là bằng chứng hỗ trợ chẩn đoán, không thay cho kiểm tra thiết bị và công cụ xác nhận.

`/dev/kvm` phải là thiết bị ký tự, biểu thị bằng chữ `c` ở đầu quyền truy cập trong `ls -l`. Nếu thiết bị thiếu, đừng tự tạo một file cùng tên. Hãy kiểm tra log nhân ở phần chẩn đoán trước khi cài tiếp hoặc thay đổi cấu hình.

## 4. Cài QEMU và libvirt bằng APT

Khi kiểm tra KVM đã đạt, cài các gói:

```bash
sudo apt install qemu-kvm libvirt-daemon-system libvirt-clients
```

| Gói | Mục đích trong bài |
|---|---|
| `qemu-kvm` | Bộ QEMU/KVM cho máy ảo |
| `libvirt-daemon-system` | Tích hợp daemon libvirt ở cấp hệ thống |
| `libvirt-clients` | Công cụ khách như `virsh` và `virt-host-validate` |

Hai gói nền tảng đầu tiên theo [hướng dẫn cài libvirt của Ubuntu Server](https://ubuntu.com/server/docs/how-to/virtualisation/libvirt/). Ubuntu 24.04 cung cấp `virt-host-validate` trong `libvirt-clients`, như ghi tại [trang hướng dẫn của gói](https://manpages.ubuntu.com/manpages/noble/man1/virt-host-validate.1.html).

`apt update` chỉ làm mới danh sách gói. `apt install` mới cài phần mềm và các phụ thuộc. Đọc danh sách thay đổi trước khi xác nhận; không cần chạy nâng cấp toàn hệ thống chỉ để hoàn thành bài. Xem [quản lý gói trên Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

Dùng kho Ubuntu được cấu hình cho bản phát hành đang chạy; không thêm PPA ngẫu nhiên khi gặp lỗi tải gói. Việc cài daemon có thể thêm dịch vụ và cấu hình mạng ảo mặc định. Thực hành trên máy lab, giữ nguyên Netplan và mạng vật lý đang dùng. Máy chủ không cần cài giao diện đồ họa để chạy các bước này.

## 5. Kiểm tra dịch vụ và quyền quản trị

### 5.1. Phân biệt daemon với socket

Tùy bản phân phối và cấu hình, libvirt có thể dùng daemon chung `libvirtd` hoặc các daemon tách riêng như `virtqemud`. Với socket activation, dịch vụ có thể được gọi khi có kết nối. Hãy kiểm tra cả socket và service:

```bash
systemctl is-active libvirtd.socket
systemctl is-active libvirtd.service
systemctl is-active virtqemud.socket
systemctl is-active virtqemud.service
```

Không yêu cầu cả bốn đều `active`. Một số unit có thể không tồn tại. Dựa vào cặp unit của kiểu triển khai hiện có; không bật đồng thời hai kiến trúc chỉ để làm các dòng kiểm tra thành công. Tham khảo [kiến trúc daemon libvirt](https://www.libvirt.org/daemons.html).

### 5.2. Chọn đúng kết nối

Trong bài luôn ghi rõ URI:

```text
qemu:///system
```

Đây là kết nối tới libvirt cấp hệ thống trên máy cục bộ. `qemu:///session` là phạm vi của từng người dùng; hai phạm vi không dùng chung danh sách máy ảo. Khi bỏ URI, lựa chọn mặc định còn có thể chịu ảnh hưởng của biến môi trường và cấu hình. Ghi rõ URI giúp tránh nhầm khi so sánh kết quả. [Tài liệu Connection URIs của libvirt](https://www.libvirt.org/uri.html).

Kiểm tra ban đầu bằng quyền quản trị:

```bash
sudo virsh --connect qemu:///system list --all
```

Bảng trống trên máy mới cài là bình thường. Lệnh này xác nhận giao tiếp với libvirt, chưa chứng minh máy ảo đã khởi động bằng KVM.

### 5.3. Cho phép tài khoản được ủy quyền quản lý

Xem các nhóm của phiên hiện tại:

```bash
id -nG
```

Nếu tài khoản quản trị được phép dùng libvirt nhưng chưa thuộc nhóm `libvirt`, thêm tài khoản đang đăng nhập:

```bash
sudo adduser "$USER" libvirt
```

Sau đó đăng xuất hoàn toàn rồi đăng nhập lại, hoặc ngắt và mở lại phiên SSH. Trong phiên mới, chạy `id -nG` để xác nhận. Không chỉ mở một terminal con từ phiên cũ. Đây là cách áp dụng quyền nhóm được nêu trong [hướng dẫn Ubuntu](https://ubuntu.com/server/docs/how-to/virtualisation/libvirt/).

Quyền quản lý libvirt cấp hệ thống là quyền rất mạnh. Chỉ cấp cho người quản trị tin cậy. Nhóm `libvirt` liên quan tới quyền quản lý; quyền truy cập trực tiếp `/dev/kvm` là một lớp khác. Không tự thêm mọi người vào các nhóm đặc quyền hoặc đổi quyền thiết bị để che lỗi.

## 6. Xác minh theo từng lớp

### 6.1. Kiểm tra cấu hình host

```bash
sudo virt-host-validate qemu
```

Tham số `qemu` giới hạn việc kiểm tra cho nền tảng đang dùng. Đọc từng dòng `PASS`, `WARN` và `FAIL` cùng lời giải thích, thay vì chỉ nhìn dòng cuối. [Hướng dẫn virt-host-validate](https://www.libvirt.org/manpages/virt-host-validate.html).

- Với bài thực hành này, lỗi thiếu khả năng ảo hóa phần cứng hoặc thiếu `/dev/kvm` phải được giải quyết trước.
- Một cảnh báo về tính năng không nằm trong nhu cầu hiện tại cần được đánh giá theo tính năng đó. Chẳng hạn, không cấu hình chuyển thiết bị PCI trong bài này, nên không tự sửa tham số khởi động chỉ để xóa một cảnh báo IOMMU.
- Kiểm tra chạy với `sudo` không xác nhận quyền của tài khoản thường.

### 6.2. Kiểm tra bằng tài khoản sẽ sử dụng

Sau khi đăng nhập lại, chạy không có `sudo`:

```bash
virsh --connect qemu:///system uri
virsh --connect qemu:///system list --all
virsh --connect qemu:///system domcapabilities --virttype kvm --arch x86_64
```

Lệnh thứ nhất phải chỉ đúng `qemu:///system`. Lệnh thứ hai phải trả bảng, có thể chưa có hàng dữ liệu. Lệnh cuối yêu cầu khả năng của kiểu ảo hóa `kvm` với kiến trúc cụ thể. Cú pháp và ý nghĩa các truy vấn nằm trong [hướng dẫn virsh](https://www.libvirt.org/manpages/virsh.html).

Trong XML của lệnh cuối, các phần đáng chú ý gồm:

```xml
<domainCapabilities>
  <path>/usr/bin/qemu-system-x86_64</path>
  <domain>kvm</domain>
  <arch>x86_64</arch>
  <!-- Các phần khác được lược bỏ trong ví dụ này -->
</domainCapabilities>
```

Đây là trích đoạn minh họa, không phải file cấu hình để nhập lại. `<domain>kvm</domain>` mô tả kiểu ảo hóa được truy vấn; `<arch>` là kiến trúc. Không dùng tên machine hoặc đường dẫn từ ví dụ trên Internet thay cho dữ liệu thực tế của host. Xem [định dạng Domain capabilities](https://libvirt.org/formatdomaincaps.html).

Đến đây có bằng chứng CPU/nhân, dịch vụ và kết nối quản trị đều đáp ứng bước chuẩn bị. Việc xác nhận một guest khởi động được, có mạng và lưu trữ đúng sẽ là bước riêng khi tạo máy ảo.

## 7. Ví dụ tập trung: tách lỗi quyền khỏi lỗi KVM

Giả sử `lab-u24` là máy Ubuntu 24.04 vật lý, CPU Intel, dùng làm lab. Bạn đã cài các gói và quan sát được:

```text
CPU: có cờ vmx
sudo kvm-ok: KVM acceleration can be used
/dev/kvm: tồn tại
sudo virsh --connect qemu:///system list --all: trả bảng trống
virsh --connect qemu:///system list --all: báo lỗi quyền/xác thực
id -nG trong phiên đang dùng: chưa có libvirt
```

Đây là dữ kiện giả định của ví dụ, không phải kết quả đo trên máy của người học.

**Cách xử lý có căn cứ:**

1. Chưa đổi firmware hoặc cài lại QEMU: kiểm tra nền tảng và kết nối bằng quản trị đã thành công.
2. Xác nhận tài khoản này thực sự được ủy quyền quản lý máy ảo.
3. Thêm vào nhóm `libvirt` theo mục 5 nếu chưa có quyền; đăng nhập lại.
4. Chạy lại ba lệnh không `sudo` ở mục 6.2.
5. Nếu vẫn bị từ chối, đọc thông báo xác thực và log. Không mặc định rằng nhóm là nguyên nhân duy nhất.

Nếu sau đó bảng vẫn trống nhưng truy vấn khả năng trả về `kvm`, kết luận phù hợp là: **host đã qua kiểm tra chuẩn bị, chưa có VM trong phạm vi system**. Không kết luận rằng guest đã chạy thành công.

## 8. Chẩn đoán khi một bước không đạt

### 8.1. Thu thập log có giới hạn

```bash
sudo journalctl -k -b --no-pager | grep -i kvm
sudo journalctl -u libvirtd.service -b -n 80 --no-pager
```

Nếu host dùng daemon tách riêng, xem unit tương ứng thay vì `libvirtd.service`:

```bash
sudo journalctl -u virtqemud.service -b -n 80 --no-pager
```

`-k` chọn log nhân, `-b` giới hạn lần khởi động hiện tại, `-u` chọn dịch vụ và `-n` giới hạn số dòng. Không có dòng khớp `grep` không chứng minh KVM hoạt động hay hỏng. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

### 8.2. Đọc triệu chứng trước khi thay đổi

| Triệu chứng | Cần kiểm tra tiếp |
|---|---|
| Không thấy `vmx`/`svm` | Máy vật lý hay VM; tính năng CPU và khả năng được nền tảng ngoài cung cấp |
| Báo bị tắt trong firmware | Thiết lập ảo hóa tại firmware của máy vật lý, theo quyền và quy trình quản trị |
| Có cờ nhưng thiếu `/dev/kvm` | Module/nhân đang dùng và log KVM của lần khởi động hiện tại |
| Không kết nối được socket libvirt | URI, daemon/socket thực tế và log unit tương ứng |
| `sudo virsh` được, lệnh thường bị từ chối | Quyền nhóm của phiên hiện tại, cơ chế xác thực và chính sách quản trị |
| Danh sách VM trống | Đúng URI chưa; đã tạo VM trong phạm vi đó chưa |
| Kết nối được nhưng yêu cầu `kvm` thất bại | Khả năng KVM mà libvirt/QEMU nhận diện, thiết bị và lỗi chi tiết |

Không tắt AppArmor, không mở socket quản trị không xác thực và không cấp quyền ghi thiết bị cho mọi tài khoản để làm bài kiểm tra thành công. AppArmor là lớp kiểm soát truy cập; nếu có từ chối, đọc log để xác định đối tượng và chính sách liên quan. [Tài liệu AppArmor của Ubuntu](https://ubuntu.com/server/docs/how-to/security/apparmor/).

Cũng không tháo module KVM trên host có VM đang chạy. Một thay đổi ở nhân hoặc dịch vụ có thể ảnh hưởng nhiều máy ảo, không chỉ terminal đang thực hành.

## 9. Tiêu chí hoàn thành

Đánh dấu hoàn thành bước chuẩn bị khi có đủ:

- [ ] Xác định đúng kiến trúc và biết Ubuntu đang ở máy vật lý hay môi trường ảo hóa.
- [ ] Kiểm tra KVM đạt, `/dev/kvm` hiện diện; không còn lỗi bắt buộc chưa giải thích.
- [ ] Đã cài QEMU/KVM, daemon và công cụ khách từ kho phù hợp.
- [ ] Tài khoản được ủy quyền kết nối được `qemu:///system`.
- [ ] Truy vấn khả năng cho `kvm` và `x86_64` thành công.
- [ ] Ghi lại các cảnh báo còn lại cùng phạm vi ảnh hưởng, thay vì bỏ qua hoặc vô hiệu hóa bảo vệ.

Nguyên tắc cần nhớ: **kiểm tra từ CPU và nhân lên dịch vụ rồi tới quyền của người dùng**. Một lệnh thành công ở lớp trên không thay thế toàn bộ các kiểm tra bên dưới.
