# DKMS, driver bên ngoài và tương thích sau cập nhật kernel

Sau khi cập nhật Ubuntu, kernel mới có thể đã được cài nhưng Wi-Fi, đồ họa hoặc một thiết bị chuyên dụng lại không hoạt động khi khởi động vào kernel đó. Một nguyên nhân thường cần kiểm tra là module ngoài cây nguồn kernel chưa được xây dựng, chưa được cài đúng release, không được tin cậy về chữ ký hoặc không tương thích với kernel mới.

DKMS giúp tự động hóa việc xây dựng lại module khi kernel thay đổi. Nó không bảo đảm mã nguồn driver hỗ trợ mọi kernel và cũng không thay thế việc kiểm tra thiết bị sau khi khởi động. Bài học dùng Ubuntu 24.04 LTS làm môi trường minh họa; tên gói, đường dẫn log và cơ chế ký có thể khác theo phiên bản DKMS, bản Ubuntu và nhà cung cấp driver.

## 1. Mục tiêu và phạm vi thực hành

Sau bài học, bạn có thể:

- Phân biệt module có sẵn trong kernel, module đóng gói sẵn và module do DKMS xây.
- Đọc trạng thái DKMS theo bộ module, phiên bản, kernel đích và kiến trúc.
- Kiểm tra headers, tệp module, thông tin tương thích và log xây dựng.
- Phân biệt lỗi biên dịch với lỗi nạp module, chữ ký, firmware và phần người dùng của driver.
- Chuẩn bị và xác minh tương thích trước, trong và sau khi cập nhật kernel.
- Chọn bước phục hồi phù hợp khi driver ngoài bị lỗi, đồng thời giữ kernel đã hoạt động tốt.

Bắt đầu bằng các bước chỉ đọc. Phần cài headers, xây lại module và hoàn tất gói chỉ thực hiện trên máy thực hành hoặc trong cửa sổ bảo trì đã chuẩn bị. Có console nếu driver liên quan tới mạng hoặc giao diện; giữ kernel dự phòng nếu driver ảnh hưởng khả năng khởi động.

Không tạo một lỗi thật bằng cách gỡ driver mạng, xóa module lưu trữ hoặc làm hỏng initramfs. Container và WSL thường không quản lý kernel theo cách Ubuntu cài trực tiếp; không dùng cơ sở dữ liệu gói bên trong chúng để sửa module cho host.

## 2. Driver nằm ở đâu trong hệ thống?

Một thiết bị có thể cần nhiều thành phần:

```text
Ứng dụng / công cụ của nhà cung cấp
                |
Thư viện, dịch vụ hoặc giao diện ở không gian người dùng
                |
Module driver trong kernel
                |
Firmware và thiết bị
```

Không phải driver nào cũng có đủ các thành phần trên. Một driver cũng có thể được biên dịch sẵn vào kernel thay vì tồn tại dưới dạng module nạp động.

| Cách cung cấp phần kernel | Đặc điểm khi cập nhật |
|---|---|
| Trong cây nguồn kernel, được đóng gói cùng kernel Ubuntu | Được xây trong quy trình tạo kernel của bản phân phối; thường không xuất hiện trong DKMS. |
| Module dựng sẵn cho một kernel cụ thể | Được cung cấp qua gói module tương ứng; cần đúng release/flavor và chính sách chữ ký. |
| Module ngoài cây nguồn dùng DKMS | Có mã nguồn và cấu hình để xây module cho các kernel được hỗ trợ. |
| Module ngoài cài bằng công cụ hoặc script riêng | Có thể không xuất hiện trong DKMS; cần theo quy trình của nguồn cài đó. |
| Driver tích hợp trực tiếp trong kernel | Không xuất hiện như một module có thể gỡ bằng rmmod. |

“Bên ngoài cây nguồn” không đồng nghĩa “độc quyền”: một module có giấy phép nguồn mở vẫn có thể được phát triển và đóng gói ngoài cây nguồn kernel. Ngược lại, không thấy driver trong `dkms status` không có nghĩa máy thiếu driver.

Ví dụ NVIDIA trên Ubuntu có thể dùng module dựng sẵn theo kernel hoặc nhánh DKMS, tùy môi trường và nguồn gói. Không mặc định mọi bản cài NVIDIA phải có cùng trạng thái DKMS. Xem [hướng dẫn driver NVIDIA của Ubuntu](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/).

## 3. DKMS giải quyết phần nào?

DKMS là Dynamic Kernel Module Support. Có thể hình dung nó quản lý các lần xây dựng module từ mã nguồn đã đăng ký, tách theo phiên bản driver và kernel đích.

Quy trình khái quát:

```text
Mã nguồn driver + cấu hình DKMS
                |
       đăng ký module/version
                |
Headers và dữ liệu build của kernel đích
                |
          xây module
                |
     ký theo cấu hình triển khai
                |
 cài vào cây module của kernel đích
                |
 dữ liệu phụ thuộc / initramfs nếu cần
                |
 boot kernel đích và nạp module
                |
 kiểm tra thiết bị và chức năng
```

Một cập nhật kernel thường kích hoạt các hook đóng gói để xử lý module DKMS. Tuy nhiên, module có thể bị bỏ qua bởi giới hạn kernel hỗ trợ, cấu hình không tự cài, mã nguồn thiếu, lỗi biên dịch hoặc các vấn đề khác. Có DKMS trên máy chưa có nghĩa mọi module đã được xây cho mọi kernel.

DKMS điều phối các bước add, build và install; nó không tự sửa những lời gọi API mà driver không còn hỗ trợ. Các trạng thái cơ bản được mô tả trong [tài liệu DKMS](https://manpages.debian.org/bookworm/dkms/dkms.8.en.html).

### 3.1. Tương thích không chỉ là cùng số phiên bản nền

Kernel Ubuntu có release đầy đủ, chẳng hạn:

```text
6.8.0-90-generic
```

Một module xây cho release này không tự được coi là dùng được cho `6.8.0-91-generic`, dù cả hai bắt đầu bằng `6.8.0`. ABI, cấu hình, tập symbol, flavor và kiến trúc đều có thể liên quan.

Headers phải phù hợp kernel đích. Không trộn headers của một release với ảnh kernel của release khác để “xây cho xong”. Với kernel tùy chỉnh, một cây nguồn đã chạy `modules_prepare` cũng không nhất thiết cung cấp đủ dữ liệu versioning: tài liệu kernel lưu ý bước đó không tự tạo `Module.symvers` cho cấu hình dùng `CONFIG_MODVERSIONS`. Xem [hướng dẫn xây module bên ngoài của Linux](https://docs.kernel.org/kbuild/modules.html).

### 3.2. Bốn tên thường bị nhầm

| Tên | Ví dụ học tập | Dùng ở đâu? |
|---|---|---|
| Tên gói Debian/Ubuntu | `acme-net-dkms` | dpkg, APT |
| Tên đăng ký DKMS | `acme-net` | dkms -m |
| Phiên bản nguồn DKMS | `2.4.1` | dkms -v |
| Tên module kernel | `acme_net` | modinfo, modprobe, lsmod |

Đây là tên giả để giải thích, không phải gói cần cài. Một gói DKMS có thể tạo nhiều module kernel. Phiên bản nguồn DKMS cũng có thể khác trường Version đầy đủ của gói Ubuntu, do gói có thêm revision đóng gói.

Trước khi ra lệnh, lấy từng tên từ dữ liệu thật: trạng thái DKMS, thông tin gói, cấu hình của driver và `modinfo`. Không suy ra tất cả bằng cách bỏ đuôi `-dkms`.

## 4. Kiểm kê trước khi sửa

### 4.1. Ghi môi trường và kernel đang chạy

```bash
date -Is
uname -r
uname -m
cat /etc/os-release
command -v dkms
```

Nếu có DKMS:

```bash
dkms --version
dkms status
```

Trên máy giới hạn quyền đọc cây DKMS, có thể cần `sudo dkms status`. Nếu công cụ không có, xác định cách driver đang được cung cấp trước; không cài DKMS chỉ để mọi máy có cùng đầu ra.

Một kết quả DKMS rỗng có thể nghĩa chưa có module nào được đăng ký. Nó không kiểm kê các driver trong cây nguồn hoặc module dựng sẵn từ gói khác.

### 4.2. Đọc trạng thái theo từng kernel

Ví dụ minh họa:

```text
acme-net/2.4.1, 6.8.0-90-generic, x86_64: installed
acme-net/2.4.1, 6.8.0-91-generic, x86_64: built
sensorbus/1.7.0: added
```

| Trạng thái | Điều đã có ở lớp DKMS | Điều chưa được chứng minh |
|---|---|---|
| added | Bộ nguồn/phiên bản đã được đăng ký. | Chưa chứng minh đã build cho kernel cần dùng. |
| built | DKMS có kết quả build cho tổ hợp được nêu. | Chưa chứng minh đã cài vào cây module đích hay nạp thành công. |
| installed | DKMS ghi nhận đã cài cho tổ hợp kernel/kiến trúc đó. | Chưa chứng minh chữ ký được tin cậy, module đã nạp hay thiết bị hoạt động. |

Trong ví dụ, không thể nói “acme-net đã xong cho kernel mới” chỉ vì một dòng installed. Dòng của release `90` và dòng của release `91` là hai đối tượng riêng.

Ghi nguyên các cảnh báo bổ sung nếu có. Một phiên bản DKMS mới có thể dùng định dạng hoặc trạng thái bổ sung; dùng `man dkms` trên máy để đối chiếu, không ép mọi đầu ra vào ba dòng ví dụ.

### 4.3. Chọn rõ kernel đích

Trước reboot, `uname -r` vẫn trả kernel hiện tại. Nếu bạn đang chuẩn bị driver cho kernel mới đã cài nhưng chưa chạy, phải chọn rõ release đích.

Ví dụ gán biến sau khi đã kiểm tra danh sách gói và tệp:

```bash
running_release=$(uname -r)
target_release='6.8.0-91-generic'
printf 'Đang chạy: %s\nĐang kiểm tra cho: %s\n' "$running_release" "$target_release"
dkms status -k "$target_release"
```

Thay số minh họa bằng release thật đã cài. Biến chỉ giúp tránh gõ nhầm; không cài thêm kernel và không bảo đảm đích tồn tại.

Liệt kê ảnh kernel theo trạng thái installed nếu cần:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' |
  awk -F '\t' '$3 == "installed" && $1 ~ /^linux-image(-unsigned)?-[0-9]/'
```

Không chọn đích từ Candidate của APT rồi mặc định nó đã có trên đĩa. Candidate là một lớp thông tin khác với gói đã cài và kernel đang chạy.

## 5. Kiểm tra headers và môi trường build

### 5.1. Headers phải khớp release đích

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' "linux-headers-$target_release"
ls -ld -- "/lib/modules/$target_release/build"
readlink -f -- "/lib/modules/$target_release/build"
```

Trên Ubuntu đóng gói thông thường, liên kết `build` dẫn tới cây headers/build được chuẩn bị cho kernel tương ứng. Tệp cấu hình và symbol cần thiết phụ thuộc cách đóng gói; đường dẫn tồn tại chưa phải kiểm tra đầy đủ nội dung.

Nếu chỉ cài `linux-headers-generic`, đó là metapackage theo dõi một dòng kernel. Cần xác nhận headers theo release cụ thể có thật và đã ở trạng thái installed. Máy dùng flavor khác cần headers tương ứng, không thay bằng generic để tránh thông báo thiếu gói.

Nếu `linux-headers-$target_release` không có Candidate, xác định nguồn kernel. Có thể là kernel tùy chỉnh, kernel từ kho không còn cấu hình hoặc release không thuộc nguồn Ubuntu hiện tại. Không tải ngẫu nhiên headers khác phiên bản để ghép vào.

### 5.2. Công cụ build và dung lượng

```bash
command -v make
command -v gcc
gcc --version
df -h / /var /boot
df -i / /var /boot
```

Nếu không có gcc, lệnh tương ứng sẽ báo không tìm thấy; ghi nhận kết quả đó. Một module có thể dùng compiler hoặc công cụ bổ sung khác; xem yêu cầu của chính gói driver. Có gcc không có nghĩa đủ mọi dependency.

Cảnh báo compiler khác bản dựng kernel cần được đọc trong ngữ cảnh. Không phải mọi cảnh báo mismatch đều là nguyên nhân thất bại. Ngược lại, một driver có thể yêu cầu phiên bản compiler hoặc đặc tính công cụ cụ thể. Đối chiếu lệnh build và lỗi thực tế trước khi thay compiler mặc định của toàn hệ thống.

Thiếu dung lượng hoặc inode ở nơi build, nơi cài module hay `/boot` có thể làm các bước sau thất bại. Không xóa thủ công hàng loạt tệp trong `/var/lib/dkms` hoặc kernel đang dùng để giải phóng chỗ trong lúc chẩn đoán.

## 6. Đọc log để xác định bước thất bại

### 6.1. Ưu tiên log của đúng tổ hợp

Khi APT hoặc DKMS báo build lỗi, thông báo thường nêu đường dẫn `make.log`. Đọc đúng log của module, phiên bản, kernel và kiến trúc bị lỗi. Vị trí thường nằm dưới `/var/lib/dkms/<module>/<version>/`, nhưng bố trí thư mục có thể thay đổi theo phiên bản DKMS.

Gán các giá trị thật. Ví dụ học tập:

```bash
dkms_name='acme-net'
dkms_version='2.4.1'
kmod_name='acme_net'
```

Không chạy nguyên các giá trị giả này trên máy không có module đó. Tìm log trong đúng bộ nguồn khi thông báo lỗi không còn trước mắt:

```bash
sudo find "/var/lib/dkms/$dkms_name/$dkms_version" -type f -name make.log -print
```

Nếu thấy nhiều log, đối chiếu đường dẫn và thời điểm với lần build cần xem. Không mặc định tệp đầu tiên là log mới nhất hoặc là log của kernel đang chuẩn bị.

Sau khi chọn đường dẫn thật:

```bash
build_log='/duong/dan/thuc/te/make.log'
sudo tail -n 120 -- "$build_log"
sudo grep -nE 'error:|fatal error:|Error [0-9]+|not found' -- "$build_log"
```

Đường dẫn `/duong/dan/thuc/te/make.log` là chỗ cần thay. `grep` chỉ giúp tìm vị trí; đọc cả những dòng trước và sau lỗi để có ngữ cảnh. Build song song có thể làm thông điệp xen nhau.

### 6.2. Không dừng ở dòng cuối cùng

Ví dụ log giả định:

```text
driver.c:217:18: error: implicit declaration of function 'legacy_api_call'
make[2]: *** [...] Error 1
make[1]: *** [...] Error 2
make: *** [...] Error 2
```

Các dòng `Error 2` là kết quả tổng hợp, không chỉ ra cách sửa. Dòng lỗi gọi hàm có thể cho thấy mã nguồn driver không phù hợp API mà headers đang cung cấp. Cài lại compiler hoặc lặp lại build không tự sửa API đó.

Ví dụ khác:

```text
The kernel headers for kernel ... cannot be found
```

Trường hợp này ưu tiên kiểm tra headers và đường dẫn build của đúng release; chưa có bằng chứng driver không hỗ trợ API mới.

### 6.3. Lỗi gói có thể là hậu quả của lỗi DKMS

Một cập nhật có thể dừng ở bước cấu hình headers hoặc gói kernel vì hook DKMS trả lỗi. Đừng chỉ nhìn tên gói ở dòng cuối rồi kết luận gói kernel hỏng.

Kiểm tra trạng thái gói:

```bash
dpkg --audit
```

Nếu có gói unpacked hoặc half-configured, ghi nhận tên và nguyên nhân. Trước khi chạy lại thao tác cấu hình gói, xử lý nguồn lỗi đã xác định; chạy lại nhiều lần trong khi mã nguồn driver vẫn không tương thích chỉ tạo thêm cùng một lỗi.

## 7. Kiểm tra tệp module cho kernel đích

### 7.1. Đọc metadata mà không nạp module

Sau khi đã xác nhận `kmod_name` là tên module thật:

```bash
modinfo -k "$target_release" "$kmod_name"
modinfo -k "$target_release" -F filename "$kmod_name"
modinfo -k "$target_release" -F vermagic "$kmod_name"
modinfo -k "$target_release" -F depends "$kmod_name"
modinfo -k "$target_release" -F signer "$kmod_name"
```

`-k` chọn cây module của kernel khác kernel đang chạy; `-F` chọn trường. Đây là cách quan sát tệp trên đĩa, không phải nạp module vào kernel hiện tại. Xem [tài liệu modinfo](https://manpages.debian.org/bookworm/kmod/modinfo.8.en.html).

Cách diễn giải:

- `filename`: đường dẫn module mà công cụ tìm được cho release đích. Kiểm tra có đúng nguồn triển khai mong đợi.
- `vermagic`: thông tin tương thích của tệp module, thường gồm release và đặc tính build. Dùng để phát hiện lệch rõ ràng, không xem đây là chứng nhận tương thích chức năng.
- `depends`: tên các phụ thuộc được khai báo trong module; trường rỗng không có nghĩa module hoàn toàn độc lập với kernel.
- `signer`: thông tin người ký nếu có. Có tên người ký chưa chứng minh chữ ký hợp lệ và khóa đã được kernel tin cậy.

Đường dẫn thường gặp của module DKMS trên Ubuntu là dưới `/lib/modules/<release>/updates/dkms/`. Không dùng vị trí này làm tiêu chí duy nhất: module có thể được nén và bố trí có thể khác. Ưu tiên hỏi công cụ và đối chiếu chính sách đóng gói thực tế.

Nếu `modinfo` báo không tìm thấy nhưng DKMS nói installed, cần đối chiếu đúng release, đúng tên module, đường dẫn và dữ liệu phụ thuộc. Đừng mặc định tên đăng ký DKMS cũng chính là tên module kernel.

### 7.2. Quan sát phụ thuộc mà không thay đổi kernel

```bash
modprobe --set-version "$target_release" --show-depends "$kmod_name"
```

Lệnh hiển thị cách công cụ giải quyết các phụ thuộc cho cây module đích; không nạp các module. Dữ liệu phụ thuộc được tạo bởi depmod và dùng bởi modprobe. Xem [tài liệu modprobe](https://manpages.debian.org/bookworm/kmod/modprobe.8.en.html) và [tài liệu depmod](https://manpages.debian.org/bookworm/kmod/depmod.8.en.html).

Kết quả tìm được phụ thuộc vẫn không thực thi kiểm tra chữ ký hoặc tương thích bên trong kernel. Không dùng kết quả này thay cho một lần boot kiểm chứng.

Không dùng `insmod` để ép chèn module của kernel mới vào kernel cũ. Cũng không dùng `--force-vermagic` hoặc `--force-modversion` làm cách khắc phục sai release; bỏ kiểm tra không làm mã máy trở nên tương thích.

## 8. Secure Boot: build thành công vẫn có thể không nạp được

Cần tách ba câu hỏi:

1. Tệp module đã được tạo chưa?
2. Tệp có chữ ký hợp lệ của khóa được chấp nhận chưa?
3. Kernel đang chạy có chấp nhận và nạp module đó không?

Ubuntu có cơ chế dùng Machine Owner Key, gọi tắt MOK, cho các module DKMS trong cấu hình Secure Boot phù hợp. Quy trình đóng gói có thể tạo khóa, ký và yêu cầu ghi danh chứng thư ở lần boot tiếp theo. Chi tiết tùy bản Ubuntu và cấu hình; không giả định mọi máy dùng cùng một đường dẫn khóa. Xem [tài liệu Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

### 8.1. Quan sát trạng thái

Khi có mokutil và máy hỗ trợ môi trường UEFI tương ứng:

```bash
mokutil --sb-state
mokutil --list-new
mokutil --list-enrolled
```

- `--sb-state`: đọc trạng thái Secure Boot mà công cụ báo.
- `--list-new`: xem yêu cầu ghi danh khóa đang chờ.
- `--list-enrolled`: xem các khóa đã được ghi danh trong phạm vi công cụ quản lý.

Nếu môi trường không hỗ trợ EFI variables, thông báo của công cụ cần được ghi nhận theo bối cảnh. Không diễn giải nó như một lỗi build DKMS.

Khi đã xác định đúng **chứng thư công khai** được dùng để ký, có thể kiểm tra:

```bash
mokutil --test-key /duong/dan/chung-thu-cong-khai.der
```

Thay đường dẫn bằng chứng thư thật, không đưa private key vào lệnh này. Các chức năng kiểm tra được mô tả trong [tài liệu mokutil](https://manpages.debian.org/bookworm/mokutil/mokutil.1.en.html).

### 8.2. Nếu đang chờ ghi danh MOK

Dùng quy trình được gói driver hoặc Ubuntu hướng dẫn cho chính cấu hình đó. Chuẩn bị console để làm thao tác ở MokManager khi boot; cửa sổ SSH không hiển thị được màn hình trước hệ điều hành. Đối chiếu chứng thư và yêu cầu tin cậy trước khi hoàn tất.

Mật khẩu đặt cho yêu cầu ghi danh là thông tin dùng trong bước xác nhận, không phải nội dung cần chép vào báo cáo. Private key dùng ký module cũng không được đưa vào log chia sẻ. Trong bài học, ghi nguồn chứng thư và kết quả kiểm tra, không lưu dữ liệu bí mật.

Sau khi ghi danh và boot, kiểm tra lại trạng thái khóa, log kernel và hoạt động của driver. Ghi danh MOK không sửa được lỗi biên dịch; ký lại cũng không sửa được API không tương thích.

### 8.3. Đọc đúng thông báo chữ ký

Các thông điệp như `Key was rejected by service`, `Required key not available` hoặc lỗi xác minh chữ ký hướng tới nhánh kiểm tra tin cậy, nhưng vẫn phải đọc log kernel để xác định chi tiết.

Một cảnh báo verification xuất hiện cùng việc module vẫn nạp được có thể thuộc chính sách cho phép nạp nhưng đánh dấu kernel. Không kết luận mọi cảnh báo đều là bị chặn. Cơ chế kiểm tra chữ ký phụ thuộc cấu hình và chính sách kernel; xem [tài liệu ký module của Linux](https://www.kernel.org/doc/html/latest/admin-guide/module-signing.html).

Không tắt Secure Boot hoặc bỏ xác minh chữ ký như bước sửa mặc định. Xác định đúng module, khóa và chính sách triển khai trước.

## 9. Sửa có mục tiêu sau khi đã xác định nguyên nhân

Không cần chạy mọi nhánh bên dưới. Chọn nhánh phù hợp với bằng chứng và kiểm tra lại sau từng bước.

### 9.1. Thiếu headers hoặc công cụ đã được yêu cầu

Trước tiên xem gói có sẵn trong nguồn đang dùng:

```bash
apt-cache policy "linux-headers-$target_release" build-essential dkms
apt-get -s install "linux-headers-$target_release" build-essential dkms
```

Mô phỏng cho biết giao dịch dự kiến; nó chưa cài gì. Đọc danh sách để phát hiện gỡ gói, đổi nhánh hoặc thay đổi không mong muốn. Nếu phù hợp với môi trường thực hành:

```bash
sudo apt install "linux-headers-$target_release" build-essential dkms
```

Nếu gói driver yêu cầu dependency khác, dùng đúng yêu cầu của nhà cung cấp hoặc gói Ubuntu. Lệnh trên chỉ là nhóm công cụ phổ biến, không bảo đảm mọi driver đều build được.

Cài gói có thể chạy lại hook DKMS và các bước cấu hình đang chờ. Giữ đầu ra và ghi nhận kết quả; nếu nguồn lỗi là API không tương thích, cài headers đầy đủ vẫn có thể kết thúc bằng lỗi build cũ.

### 9.2. Xây và cài riêng một bộ module cho đúng kernel

Áp dụng khi bộ nguồn tin cậy đã được đăng ký, yêu cầu build đã đầy đủ và bạn đã xác nhận đúng `dkms_name`, `dkms_version`, `target_release`.

```bash
sudo dkms build -m "$dkms_name" -v "$dkms_version" -k "$target_release"
sudo dkms install -m "$dkms_name" -v "$dkms_version" -k "$target_release"
dkms status -m "$dkms_name" -v "$dkms_version" -k "$target_release"
```

Chỉ chạy bước install sau khi build đạt. Nếu build thất bại, dừng đọc log; không tiếp tục theo chuỗi lệnh để bỏ qua lỗi. Nếu trạng thái đã built và kết quả build hợp lệ, có thể chỉ cần install theo quy trình của gói.

Các hành động DKMS có thể chạy lệnh và hook được cấu hình bởi bộ nguồn/gói, bao gồm thao tác ký, cập nhật phụ thuộc hoặc hành vi khác. Thực hiện trong thời gian bảo trì phù hợp; không xem install là thao tác chỉ tạo một dòng trạng thái.

Nếu không chỉ định `-k`, các hành động build/install thông thường có thể mặc định dùng kernel đang chạy, làm bạn sửa nhầm release cũ. Ý nghĩa tùy chọn và phạm vi hành động có trong [trang hướng dẫn DKMS của Ubuntu 24.04](https://man.freebsd.org/cgi/man.cgi?manpath=Ubuntu+24.04+noble&query=dkms&sektion=8).

Lệnh autoinstall có phạm vi nhiều bộ module; nó không tương đương việc kiểm chứng một driver cụ thể. Không dùng `--force` chỉ để vượt thông báo trạng thái khi chưa hiểu nguyên nhân. Đừng xóa thủ công cây DKMS hoặc dùng remove với `--all` như cách thử chung, vì có thể ảnh hưởng cả kernel dự phòng.

### 9.3. Driver không hỗ trợ API kernel mới

Khi headers đã đúng nhưng log cho thấy kiểu dữ liệu, prototype, trường cấu trúc hoặc symbol không còn phù hợp, các hướng hợp lý gồm:

- Dùng bản driver đã được nguồn hỗ trợ xác nhận phù hợp kernel đích.
- Dùng module dựng sẵn được bản phân phối hoặc nhà cung cấp hỗ trợ, nếu có.
- Giữ kernel đã hoạt động trong thời gian chờ xử lý và theo dõi cập nhật.
- Báo lỗi kèm log và tổ hợp phiên bản cụ thể cho bên duy trì.

Không ghép một bản vá bất kỳ từ diễn đàn vào driver sản xuất chỉ vì nó giúp compiler hết báo lỗi. Build thành công không chứng minh bản vá giữ đúng hành vi của thiết bị.

Đừng trộn đồng thời gói driver Ubuntu, bộ cài thủ công và gói từ nhiều kho mà chưa xác định nguồn quản lý. Một đường dẫn module trên đĩa có thể bị nguồn cài khác thay thế; cần biết công cụ nào chịu trách nhiệm cập nhật và gỡ.

### 9.4. Hoàn tất trạng thái gói sau khi đã sửa nguyên nhân

Nếu giao dịch APT trước đó để lại gói chưa cấu hình, dùng `dpkg --audit` để xác định trước. Sau khi nguyên nhân đã được xử lý, tùy trạng thái có thể cần:

```bash
sudo dpkg --configure -a
```

Lệnh xử lý các gói đang chờ cấu hình trên hệ thống, không chỉ một driver. Các script của chúng có thể chạy lại DKMS và hook boot; đọc kết quả rồi kiểm tra `dpkg --audit` lần nữa.

Nếu APT báo phụ thuộc hỏng, xem trước giao dịch sửa:

```bash
apt-get -s -f install
```

Chỉ thực hiện giao dịch thật sau khi đã đọc và chấp nhận các thay đổi phù hợp. Không tiếp tục reboot theo kế hoạch “kernel mới đã cài xong” khi trạng thái gói vẫn chưa rõ.

## 10. Phụ thuộc module và initramfs

### 10.1. Dữ liệu phụ thuộc không thay thế kết quả build

Sau install, công cụ đóng gói thường cập nhật dữ liệu phụ thuộc. Nếu có bằng chứng chỉ mục chưa khớp dù module đúng đã tồn tại, thao tác có mục tiêu là:

```bash
sudo depmod -a "$target_release"
```

Sau đó kiểm tra lại bằng `modinfo -k` và `modprobe --show-depends` cho release đích. depmod tạo dữ liệu phụ thuộc, không biên dịch mã nguồn, ký module hoặc làm một module sai ABI trở nên đúng.

### 10.2. Driver cần ở giai đoạn khởi động sớm

Driver điều khiển thiết bị cần để tìm filesystem gốc có thể phải hiện diện trong initramfs. Có tệp đúng dưới `/lib/modules` của hệ thống gốc chưa đủ nếu máy cần module đó trước khi gắn được filesystem này.

Đọc nội dung initramfs của đích:

```bash
lsinitramfs "/boot/initrd.img-$target_release" | less
```

Tìm tên các module và firmware thực tế mà quy trình triển khai yêu cầu; nhấn `q` để thoát. Không phải mọi driver DKMS đều cần có trong initramfs. Lệnh chỉ liệt kê nội dung; xem [tài liệu lsinitramfs](https://manpages.debian.org/bookworm/initramfs-tools-core/lsinitramfs.8.en.html).

Nếu quy trình gói đã cập nhật initramfs thành công, không cần lặp lại chỉ để tạo thêm đầu ra. Nếu đã xác định phải cập nhật ảnh hiện có cho đúng kernel, module đã cài hoàn chỉnh, mount và dung lượng `/boot` phù hợp:

```bash
sudo update-initramfs -u -k "$target_release"
```

`-u` cập nhật ảnh hiện có, `-k` chọn release cụ thể. Nếu chưa có ảnh hoặc lệnh lỗi, dừng để xác định cấu hình, không đổi sang `-c` hoặc `-k all` theo thói quen. Xem [tài liệu update-initramfs](https://manpages.debian.org/bookworm/initramfs-tools/update-initramfs.8.en.html).

Driver quan trọng cho boot cần phương án phục hồi đã kiểm chứng. Không thử kernel mới từ xa chỉ dựa vào việc ảnh initramfs đã được tạo.

## 11. Kiểm chứng trước và sau reboot

### 11.1. Trước reboot

Đối với từng module ngoài cần thiết, có đủ các bằng chứng:

| Lớp | Cần ghi nhận |
|---|---|
| Kernel đích | Release đầy đủ và gói ảnh/tệp đích đã được kiểm tra. |
| Build | Không còn lỗi build của đúng module/version/kernel. |
| DKMS | Trạng thái đúng cho release và kiến trúc đích, nếu driver dùng DKMS. |
| Tệp | modinfo của đích tìm đúng module và metadata phù hợp. |
| Tin cậy | Trạng thái ký và khóa được xử lý theo chính sách Secure Boot đang dùng. |
| Boot sớm | Initramfs được cập nhật khi driver thực sự cần ở giai đoạn này. |
| Phục hồi | Còn kernel hoạt động tốt và có console hoặc đường phục hồi phù hợp. |

Chỉ đánh giá “đã sẵn sàng để thử”, chưa gọi thiết bị là hoạt động trên kernel mới trước khi chạy kernel đó.

### 11.2. Sau reboot: xác nhận kernel thật sự đang chạy

```bash
uname -r
dkms status -k "$(uname -r)"
```

Nếu release khác đích dự kiến, chưa kiểm chứng được đích mới. Có thể menu GRUB vẫn chọn kernel cũ hoặc lần boot đã quay về phương án dự phòng. Ghi lại sự khác biệt trước khi tiếp tục.

Biến Bash từ phiên trước không tự tồn tại sau reboot. Gán lại tên module thật rồi kiểm tra:

```bash
kmod_name='TEN_MODULE_THUC_TE'
modinfo -k "$(uname -r)" -F filename "$kmod_name"
lsmod | awk -v module="$kmod_name" 'NR == 1 || $1 == module'
```

Thay chỗ giữ tên bằng module thật; với tên hiển thị trong lsmod, dùng dạng tên kernel báo, thường có dấu gạch dưới. `modinfo` đọc tệp trên đĩa, còn `lsmod` quan sát module nạp động hiện tại. Không thấy trong lsmod có thể là chưa nạp, không cần nạp lúc này hoặc driver tích hợp sẵn; cần đối chiếu nguồn driver.

Một tệp module trên đĩa cũng có thể khác bản đã nạp trước khi tệp được cập nhật. Reboot có kiểm soát và kiểm tra log giúp loại bỏ sự nhầm lẫn giữa bộ nhớ với đĩa.

### 11.3. Phân biệt module đã nạp với thiết bị đã dùng

Nếu có công cụ và thiết bị tương ứng:

```bash
lspci -nnk
lsusb -t
ip -brief link
systemctl --failed --no-pager
```

Chọn phần đầu ra liên quan thiết bị đang kiểm tra. Với PCI, dòng driver đang dùng và danh sách module có khả năng hỗ trợ không phải cùng một ý nghĩa. Một module có trong bộ nhớ có thể phục vụ thiết bị khác; cần đối chiếu đúng thiết bị và ID.

Kiểm tra chức năng theo nhu cầu thật:

- Driver mạng: thiết bị có interface, link và địa chỉ phù hợp; kiểm tra kết nối quản trị và dịch vụ cần dùng.
- Driver đồ họa: giao diện và tác vụ đồ họa cần thiết hoạt động; công cụ nhà cung cấp cho kết quả phù hợp nếu được cài.
- Driver lưu trữ: nhận đúng thiết bị, filesystem và đường truy cập cần thiết; không ghi dữ liệu thử lên thiết bị chưa xác định.
- Driver thiết bị chuyên dụng: chạy phép kiểm tra được nhà cung cấp hỗ trợ và ứng dụng sử dụng nó.

`systemctl --failed` không có unit lỗi chưa chứng minh mọi chức năng của driver đều đạt.

### 11.4. Đọc log nạp và khởi tạo

```bash
journalctl -k -b --no-pager
```

Tìm thông điệp của module, thiết bị, firmware hoặc bước nạp liên quan. Nếu tài khoản không đọc được, dùng quyền phù hợp theo môi trường hoặc ghi rõ hạn chế; không tắt chính sách bảo vệ để lấy log.

Khi cần chẩn đoán một lần boot trước, dùng `journalctl --list-boots` để chọn đúng thời điểm. Không mặc định `-b -1` là lần kernel mới lỗi nếu đã reboot nhiều lần.

Bài này không yêu cầu gỡ module đang hoạt động. Đặc biệt không thử unload/reload driver của interface đang giữ phiên SSH, bộ điều khiển ổ gốc hoặc giao diện đang dùng. Với module của kernel đích chưa chạy, phép kiểm tra nạp thực tế phải diễn ra khi boot kernel đó, không phải ép nạp vào kernel hiện tại.

## 12. Bảng định hướng xử lý sự cố

Thông báo trong bảng là ví dụ; dùng log đầy đủ để xác định nguyên nhân thật.

| Quan sát | Nhánh cần kiểm tra | Kết luận cần tránh |
|---|---|---|
| Không tìm thấy headers cho kernel đích | Gói headers, release, flavor và đường dẫn build. | “Driver chắc chắn không hỗ trợ kernel mới.” |
| Compiler báo thiếu hàm, sai trường cấu trúc hoặc sai prototype | Mức hỗ trợ của phiên bản mã nguồn driver với API kernel đích. | “Cứ cài lại gcc là hết.” |
| Chỉ có installed cho kernel cũ | Tình trạng build/install cho kernel mới, hook cập nhật và giới hạn hỗ trợ. | “Có một dòng installed nghĩa là mọi kernel đều xong.” |
| DKMS báo built cho đích | Bước install và dữ liệu module của đích. | “built đồng nghĩa driver đang chạy.” |
| `Module ... not found in directory ...` | Release được công cụ tra, tên module, tệp cài và dữ liệu phụ thuộc. | “Luôn phải tải lại mã nguồn.” |
| `Invalid module format` hoặc lệch version magic | Đúng kernel, kiến trúc, flavor và kết quả build hay chưa. | “Ép bỏ kiểm tra version là giải pháp.” |
| `Unknown symbol` | Phụ thuộc, bộ module cùng phiên bản và dữ liệu symbol/ABI. | “Có một tệp .ko là đã đủ.” |
| Khóa bị từ chối khi nạp | Chữ ký, khóa được tin cậy, Secure Boot và log kernel. | “Build thất bại” khi build thực tế đã đạt. |
| Module đã nạp nhưng thiết bị không hoạt động | Binding thiết bị, firmware, cấu hình và phần người dùng. | “DKMS installed chứng minh phần cứng tốt.” |
| Không có trạng thái DKMS nhưng thiết bị hoạt động | Driver trong cây nguồn, dựng sẵn hoặc cài theo cơ chế khác. | “Phải cài lại bằng DKMS.” |
| Cảnh báo firmware missing | Tên firmware được yêu cầu và gói cung cấp phù hợp. | “Xây module thêm một lần sẽ tự tạo firmware.” |
| APT báo lỗi cấu hình gói kernel sau DKMS failure | Lỗi gốc trong log build và trạng thái gói đang chờ. | “Gỡ ngay gói kernel và mọi driver.” |
| Công cụ người dùng báo lệch phiên bản driver | Phiên bản thư viện, dịch vụ và module thực sự đang nạp. | “Đổi headers chắc chắn giải quyết.” |

Khi driver ngoài là nguyên nhân khiến máy mới không dùng được, boot kernel đã kiểm chứng có thể khôi phục vận hành. Đây là phương án tạm để thu thập log và sửa tương thích, không tự hạ cấp firmware, thư viện hoặc cấu hình dùng chung.

Giữ cả kernel dự phòng và bộ module hoạt động của nó. Không dùng `dkms remove --all`, xóa `/usr/src` hoặc purge hàng loạt như bước dọn lỗi ban đầu. Nếu cần thay nguồn cài driver, lập kế hoạch theo đúng gói và hướng dẫn hỗ trợ.

## 13. Thực hành: lập ma trận tương thích cho một lần cập nhật

### 13.1. Bối cảnh

Một máy Ubuntu có kernel đang chạy A và kernel mới B đã cài. Thiết bị mạng dùng một driver ngoài được đóng gói bằng DKMS. Máy có console và còn kernel A hoạt động tốt.

Mục tiêu là xác định B đã sẵn sàng để thử hay chưa. Không bắt buộc có phần cứng hoặc tên driver giống ví dụ. Nếu môi trường không dùng DKMS, hoàn thành phần kiểm kê và giải thích nguồn driver; không cài một driver giả để tạo trạng thái.

### 13.2. Phần chỉ đọc

Thu thập:

1. Thời điểm, loại môi trường, release A và release B.
2. Tên gói driver, nguồn gói, tên/phiên bản DKMS và tên module kernel.
3. Trạng thái DKMS riêng cho A và B.
4. Headers và đường dẫn build của B.
5. Tệp module, vermagic, phụ thuộc và signer của B.
6. Secure Boot, yêu cầu ghi danh còn chờ và nguồn chứng thư liên quan nếu áp dụng.
7. Log build mới nhất liên quan B và trạng thái gói chưa cấu hình nếu có.
8. Vai trò của module đối với boot, kết nối quản trị và phục hồi.

Mẫu bảng:

| Thành phần | Kernel A đang chạy | Kernel B cần thử | Bằng chứng/giới hạn |
|---|---|---|---|
| Release đầy đủ | Điền từ máy | Điền từ gói/tệp đã cài | Phân biệt running với installed |
| Tên/phiên bản DKMS | Điền hoặc không áp dụng | Điền hoặc không áp dụng | Không dùng phiên bản gói thay tùy tiện |
| Trạng thái | Điền nguyên trạng thái | Điền nguyên trạng thái | Kèm kiến trúc và cảnh báo |
| Headers | Có/chưa xác định | Có/thiếu/chưa xác định | Ghi release tương ứng |
| Module trên đĩa | Đường dẫn thật | Đường dẫn thật | Dùng modinfo -k |
| Chữ ký/tin cậy | Kết quả | Kết quả hoặc còn việc | Không chỉ ghi tên signer |
| Kiểm tra thiết bị | Kết quả thật | Chưa thử trước reboot | Không điền sẵn đạt |
| Phương án quay về | Đã kiểm chứng/chưa | Console và lựa chọn boot | Ghi điều còn thiếu |

Nếu không đọc được một nguồn, ghi “chưa xác định” và nguyên nhân. Không thay bằng giá trị từ ví dụ.

### 13.3. Nhánh xử lý có điều kiện

Nếu có thiếu sót rõ ràng, chọn một nhánh:

- Thiếu headers đúng release: kiểm tra gói và mô phỏng giao dịch cài.
- Chưa build: xác nhận yêu cầu và thực hiện build có mục tiêu trong môi trường thực hành.
- Built nhưng chưa installed: làm bước install đúng module/version/kernel, rồi đọc lại trạng thái.
- Chữ ký chưa được tin cậy: theo quy trình chứng thư của Ubuntu/gói và chuẩn bị console.
- Lỗi API: tìm bản driver được hỗ trợ hoặc tiếp tục giữ A; không lặp build vô hạn.

Ghi lệnh đã thực hiện, kết quả và đường dẫn log. Nếu bước thay đổi thất bại, giữ dữ liệu lỗi và chưa chuyển sang thử reboot B.

### 13.4. Thử kernel B và kiểm tra

Khi B đủ điều kiện để thử, dùng quy trình chọn kernel của môi trường, có console và phương án quay về. Sau boot:

1. Xác nhận `uname -r` đúng B.
2. Kiểm tra module hiện nạp và driver đang gắn với thiết bị.
3. Đọc log kernel của lần boot đó.
4. Kiểm tra chức năng mạng, lưu trữ, đồ họa hoặc thiết bị chuyên dụng theo nhiệm vụ.
5. Kiểm tra phần người dùng nếu driver có thư viện/dịch vụ đi kèm.
6. Ghi kết quả, gồm cả tình huống module nạp được nhưng chức năng chưa đạt.

Nếu B không hoạt động, dùng console chọn A và xác minh A thật sự đang chạy trước khi tiếp tục chẩn đoán. Nếu A cũng lỗi, xem xét phần dùng chung; không mặc định mọi thay đổi có thể hoàn tác chỉ bằng chọn kernel cũ.

### 13.5. Mẫu kết luận

```text
Phạm vi: ghi môi trường và thời điểm thực tế
Kernel A: release đầy đủ, chức năng đã kiểm chứng
Kernel B: release đầy đủ, có ảnh trên đĩa nhưng cần kiểm tra riêng

Driver:
  Gói và nguồn quản lý:
  Tên/phiên bản DKMS:
  Tên module kernel:
  Trạng thái cho B:
  Headers/build:
  Tệp module và metadata:
  Chữ ký/tin cậy:
  Log và lỗi gốc nếu có:

Quyết định:
  Chưa sẵn sàng để reboot / sẵn sàng thử có giám sát / đã kiểm chứng
  Bằng chứng chính:
  Điều chưa xác định:
  Phương án phục hồi:
```

“Đã kiểm chứng” cần kết quả chức năng sau khi chạy B. Nếu mới hoàn tất build và install, dùng kết luận “sẵn sàng thử” với những giới hạn còn lại.

## 14. Bài tập tự đối chiếu

### Đề bài

**Bài 1 — Một dòng installed chưa đủ**

Máy đang chạy `6.8.0-90-generic`, chuẩn bị thử `6.8.0-91-generic`. Trạng thái giả định:

```text
acme-net/2.4.1, 6.8.0-90-generic, x86_64: installed
acme-net/2.4.1, 6.8.0-91-generic, x86_64: built
```

Bạn đã có bằng chứng nào cho release 91? Có thể kết luận driver mạng sẽ hoạt động sau reboot chưa? Bước nào cần xem xét tiếp?

**Bài 2 — Build nhầm kernel**

Người vận hành chạy `sudo dkms build -m acme-net -v 2.4.1` khi máy vẫn chạy release 90, rồi kết luận đã chuẩn bị xong release 91. Hãy chỉ ra vấn đề và viết dạng lệnh có mục tiêu.

**Bài 3 — Dòng Error 2**

Log có một lỗi không còn trường cấu trúc mà driver truy cập, sau đó là ba dòng make Error 2. Headers đúng release đã installed. Có nên tiếp tục cài lại headers và chạy build lặp lại không? Hướng xử lý nào phù hợp hơn?

**Bài 4 — Có signer nhưng khóa bị từ chối**

DKMS nói installed, `modinfo -F signer` có tên người ký, Secure Boot đang bật và log nạp báo khóa bị từ chối. Nêu ba dữ kiện cần kiểm tra; có nên kết luận build hỏng không?

**Bài 5 — Không có DKMS**

`dkms status` rỗng nhưng thiết bị đồ họa hoạt động và có driver đang dùng. Nêu hai cách cung cấp driver có thể giải thích kết quả này. Có cần chuyển sang DKMS chỉ để tạo một dòng trạng thái không?

**Bài 6 — Đã nạp nhưng thiếu chức năng**

Module xuất hiện trong lsmod, nhưng thiết bị vẫn không dùng được. Nêu bốn lớp kiểm tra tiếp mà không gỡ module đang phục vụ kết nối quản trị.

**Bài 7 — Driver lưu trữ cho kernel mới**

Module đúng của B tồn tại dưới `/lib/modules/B`, nhưng driver cần ở giai đoạn tìm ổ gốc. Người vận hành chỉ kiểm tra `modinfo` rồi reboot qua SSH. Thiếu những bước chuẩn bị nào?

### Gợi ý đáp án

**Bài 1:** Có kết quả build mà DKMS ghi nhận cho release 91, chưa có bằng chứng install cho release đó và chưa kiểm chứng nạp/chức năng. Xem bước install có mục tiêu theo quy trình gói, kiểm tra tệp/metadata, tin cậy chữ ký nếu áp dụng và kế hoạch thử có console. Không suy kết quả release 90 sang 91.

**Bài 2:** Không có `-k` khiến hành động thông thường nhắm kernel đang chạy. Sau khi xác nhận release 91 đã cài và headers đầy đủ, dạng lệnh là `sudo dkms build -m acme-net -v 2.4.1 -k 6.8.0-91-generic`. Đây là tên giả của đề; trên máy thật phải dùng tên và phiên bản đăng ký thực tế. Sau build còn các bước install và kiểm chứng.

**Bài 3:** Lỗi API của mã nguồn là dữ kiện cần ưu tiên; Error 2 chỉ tổng hợp thất bại. Cài lại cùng headers đúng không tự tạo trường cấu trúc bị thiếu. Kiểm tra bản driver hỗ trợ kernel đích, nguồn gói được hỗ trợ hoặc giữ kernel tốt trong thời gian xử lý. Không dùng bỏ kiểm tra version để vượt lỗi.

**Bài 4:** Kiểm tra module/tệp thực sự được chọn, chứng thư dùng ký và trạng thái ghi danh/tin cậy của khóa, cùng log kernel và chính sách Secure Boot. Tên signer chỉ là metadata, không xác nhận sự chấp nhận. Build có thể đã thành công; lỗi nằm ở bước nạp và kiểm tra chữ ký, chưa có lý do gọi đó là lỗi biên dịch.

**Bài 5:** Driver có thể được đóng gói cùng kernel hoặc là module dựng sẵn cho release đó. Nó cũng có thể được cài bởi cơ chế khác. Không cần chuyển nguồn quản lý chỉ để làm DKMS có đầu ra; xác định đúng nguồn và quy trình cập nhật đang dùng.

**Bài 6:** Kiểm tra binding với đúng thiết bị và ID; log khởi tạo; firmware cần thiết; cấu hình/phần người dùng như thư viện và dịch vụ. Có thể cần kiểm tra chức năng ứng dụng để biết lỗi còn ở đâu. Không unload driver giữ mạng quản trị hoặc ổ gốc trong lúc chẩn đoán từ xa.

**Bài 7:** Cần xác nhận initramfs đúng release có module/phụ thuộc/firmware cần thiết, quy trình tạo ảnh đạt, chữ ký phù hợp nếu áp dụng và đủ điều kiện boot. Còn cần console, kernel dự phòng đã kiểm chứng và khả năng quay về nếu B không gắn được ổ gốc. Metadata trên hệ tệp gốc không thay thế các bước khởi động sớm.

## 15. Tiêu chí hoàn thành

Bạn hoàn thành bài khi báo cáo và thao tác thực hành chứng minh được các điểm sau:

- Xác định đúng cách cung cấp driver; không mặc định mọi driver đều dùng DKMS.
- Tách tên gói, tên đăng ký DKMS, phiên bản nguồn và tên module kernel.
- Ghi rõ kernel đang chạy, kernel đích và kiến trúc trong mọi kết luận.
- Đọc trạng thái DKMS theo đúng tổ hợp, không coi installed là kết quả chức năng.
- Kiểm tra headers và đường dẫn build của kernel đích.
- Tìm đúng log, nêu lỗi gốc thay vì chỉ chép dòng make thất bại cuối cùng.
- Phân biệt lỗi API, công cụ build, chữ ký, phụ thuộc, firmware và phần người dùng.
- Dùng thao tác sửa có mục tiêu, đọc lại trạng thái sau mỗi thay đổi cần thiết.
- Kiểm tra initramfs khi module liên quan tới giai đoạn boot sớm.
- Xác nhận release sau reboot, module/binding và chức năng thiết bị.
- Giữ phương án phục hồi và nêu rõ điều chưa kiểm chứng.

Kết quả cần có là một chuỗi bằng chứng từ mã nguồn tới chức năng thiết bị trên kernel cụ thể. Mỗi bước chỉ xác nhận phần việc mà nó thực sự kiểm tra.
