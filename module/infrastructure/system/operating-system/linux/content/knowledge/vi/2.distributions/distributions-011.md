# Đọc lịch sử giao dịch APT và DNF để xác định thay đổi trước khi dịch vụ gặp lỗi

Một dịch vụ bắt đầu lỗi sau đợt bảo trì không có nghĩa “bản cập nhật gần nhất là nguyên nhân”. Giao dịch có thể đã đổi ứng dụng, thư viện, cấu hình hoặc chỉ cài một kernel chưa được dùng. Cũng có thể sự cố đến từ thay đổi cấu hình hay triển khai nằm ngoài trình quản lý gói.

Trong chương Bản phân phối, bài này dùng Ubuntu để thực hành đọc lịch sử APT và đối chiếu với DNF trên hệ dùng công cụ đó. Mục tiêu là dựng lại **gói nào đổi, đổi từ phiên bản nào sang phiên bản nào, khi nào dịch vụ bắt đầu dùng thay đổi và bằng chứng lỗi nằm ở đâu**. Bài học tập trung điều tra chỉ đọc; việc downgrade, rollback hoặc sửa dịch vụ là quyết định tiếp theo sau khi đủ bằng chứng.

## 1. Giao dịch gói là một sự kiện, không phải toàn bộ lịch sử hệ thống

Một giao dịch có thể gồm nhiều thao tác: cài mới, nâng cấp, gỡ, cài lại hoặc hạ phiên bản. Công cụ cấp cao giải quyết phụ thuộc rồi phối hợp với dpkg hoặc RPM để thực hiện các thay đổi liên quan.

Khi điều tra, cần phân biệt:

| Loại dữ kiện | Trả lời được | Không tự trả lời được |
| --- | --- | --- |
| Lịch sử APT/DNF | Giao dịch và những gói được ghi nhận đã thay đổi | Mọi thay đổi của toàn hệ thống |
| Log dpkg/RPM và công cụ liên quan | Trạng thái hoặc hành động ở lớp gói | Chất lượng hoạt động của ứng dụng sau cài |
| Log service và ứng dụng | Lỗi thực thi, thời điểm khởi động, reload hoặc dừng | Tự xác định chính xác giao dịch gây lỗi |
| Trạng thái gói hiện tại | Phiên bản đang được cơ sở dữ liệu gói ghi nhận | Phiên bản mà một tiến trình cũ đang nạp trong bộ nhớ |
| Hồ sơ triển khai/cấu hình | Thay đổi ngoài hệ gói nếu đã được ghi lại | Những thay đổi chưa được ghi hoặc đã mất dữ liệu |

APT không quản lý lịch sử refresh của Snap; DNF không thay thế hồ sơ triển khai container. Một dịch vụ có thể chạy từ `/opt`, một môi trường Python hoặc tệp do công cụ triển khai chép vào, nên không được giả định nó thuộc gói hệ thống chỉ vì đang chạy trên Linux.

## 2. Dựng khung thời gian trước khi tìm tên gói

### 2.1. Thu thập ít nhất bốn mốc

1. **Lần cuối biết dịch vụ hoạt động tốt.** Có thể dựa vào kiểm tra giám sát hoặc yêu cầu thành công trong log.
2. **Khoảng thời gian thực hiện thay đổi.** Dựa vào giao dịch gói và các thay đổi cấu hình/triển khai liên quan.
3. **Thời điểm áp dụng thay đổi vào tiến trình.** Có thể là restart, reload, chạy job mới hoặc reboot.
4. **Lần đầu có bằng chứng lỗi.** Khác với lúc người dùng lần đầu báo lỗi.

Nếu chỉ biết người dùng báo lỗi lúc 10:00, chưa thể kết luận lỗi bắt đầu đúng 10:00. Khoảng điều tra ban đầu nên bao gồm lần hoạt động tốt gần nhất đến lúc có bằng chứng lỗi, rồi thu hẹp bằng dữ liệu.

### 2.2. Chuẩn hóa múi giờ và độ chính xác

Trên máy đang điều tra:

```bash
date --iso-8601=seconds
timedatectl status
```

Ghi lại múi giờ và offset hiện tại. Nhiều log gói ghi thời gian dạng giờ địa phương mà không có offset trên mỗi dòng. Cấu hình múi giờ hiện tại không đủ chứng minh múi giờ ở mọi thời điểm trong quá khứ, nhất là khi máy từng đổi cấu hình hoặc đồng hồ được hiệu chỉnh.

Với journal, có thể yêu cầu hiển thị UTC để đối chiếu nhiều máy:

```bash
journalctl --utc -u training-api.service \
  --since '2026-05-12 01:45:00 UTC' \
  --until '2026-05-12 02:30:00 UTC' \
  -o short-iso --no-pager
```

`training-api.service` và khoảng thời gian ở đây là ví dụ; thay bằng unit cùng thời điểm thật. Nếu dùng UTC trong truy vấn, đừng mang nguyên giờ địa phương sang mà không quy đổi. Tùy quyền tài khoản, có thể cần thêm `sudo` để đọc đủ log.

[Tài liệu journalctl của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/journalctl.1.html) mô tả bộ lọc thời gian và định dạng hiển thị. Log ứng dụng có thể dùng định dạng hoặc múi giờ khác journal, nên phải kiểm tra từng nguồn.

## 3. Ba nguồn quan trọng khi đọc lịch sử APT trên Ubuntu

| Nguồn | Vai trò | Dấu hiệu cần tìm |
| --- | --- | --- |
| `/var/log/apt/history.log` | Tóm tắt các giao dịch APT được ghi lại | Thời gian bắt đầu/kết thúc, command line, người yêu cầu nếu có, gói cũ/mới |
| `/var/log/apt/term.log` | Nội dung xử lý ở chặng cài và cấu hình mà APT ghi vào log | Thông báo script, lựa chọn cấu hình, lỗi trong thao tác gói |
| `/var/log/dpkg.log` | Hành động và chuyển trạng thái ở lớp dpkg | Install, upgrade, remove, configure và trạng thái tương ứng |

Log có thể đã được rotate thành các tệp mang hậu tố `.1` hoặc `.gz`; sơ đồ tên cụ thể phụ thuộc chính sách rotate. [Ubuntu Community Help về lịch sử gói](https://help.ubuntu.com/community/ListInstalledPackagesByDate) và [Debian Reference](https://www.debian.org/doc/manuals/debian-reference/ch02.en) mô tả các nguồn này.

Không tìm thấy một giao dịch trong `history.log` hiện tại chưa có nghĩa không có thay đổi. Nó có thể nằm trong log đã rotate, được thực hiện trực tiếp bằng dpkg, thuộc công cụ khác hoặc đã vượt quá thời gian lưu trữ.

### 3.1. Kiểm tra những tệp nào còn được giữ

```bash
ls -lh /var/log/apt/history.log* /var/log/apt/term.log* /var/log/dpkg.log*
```

Thời gian sửa tệp và tên hậu tố hỗ trợ định vị nguồn, nhưng không thay thế timestamp trong bản ghi. Không mặc định glob `history.log*` trả các tệp theo thứ tự giao dịch cũ đến mới.

Nếu thiếu quyền hoặc không có tệp, ghi nhận giới hạn. Không tự tạo log hoặc đổi quyền toàn thư mục để làm cho bài đọc log có kết quả.

### 3.2. Đọc giao dịch hiện tại và log nén

```bash
less /var/log/apt/history.log
```

Trong `less`, dùng `/` để tìm tên gói hoặc ngày, `n` để tới lần xuất hiện tiếp theo và `q` để thoát. Với một tệp rotate nén đã xác định có thật, có thể dùng:

```bash
zless /var/log/apt/history.log.1.gz
```

Tên `.1.gz` chỉ là ví dụ; chọn đúng tệp từ danh sách thực tế. Các công cụ đọc log nén không yêu cầu giải nén rồi ghi đè bản gốc.

## 4. Đọc một khối giao dịch APT đầy đủ

Đoạn sau là **log giả lập cho bài học**, sử dụng tên gói nội bộ và phiên bản minh họa. Các trường hiện diện có thể khác giữa phiên bản và loại thao tác:

```text
Start-Date: 2026-05-12  09:02:10
Commandline: apt upgrade
Requested-By: ops (1000)
Upgrade: training-api:amd64 (2.3.0-1, 2.4.0-1), libtraining-core1:amd64 (1.8.2-1, 1.9.0-1)
End-Date: 2026-05-12  09:03:05
```

### 4.1. Ý nghĩa từng phần

- `Start-Date` và `End-Date` đặt khoảng giao dịch được ghi nhận.
- `Commandline` cho biết lệnh của thao tác APT này; không mặc định có người gõ trực tiếp vì có thể do tự động hóa.
- `Requested-By`, nếu có, hỗ trợ xác định ngữ cảnh tài khoản yêu cầu; không đủ để quy toàn bộ trách nhiệm con người khi có tài khoản dùng chung hoặc công cụ tự động.
- `Upgrade` liệt kê các gói và cặp phiên bản cũ/mới. Ở ví dụ, cả ứng dụng và thư viện đều đổi.
- Hậu tố `:amd64` chỉ kiến trúc gói, cần giữ lại khi phân biệt gói cùng tên ở nhiều kiến trúc.

Các trường khác có thể là `Install`, `Remove`, `Purge`, `Downgrade`, `Reinstall` hoặc thông tin lỗi tùy giao dịch. Không chỉ tìm dòng `Upgrade` nếu nghi ngờ gói bị gỡ hoặc hạ phiên bản.

Có `End-Date` không tự chứng minh service hoạt động tốt. Thao tác gói có thể hoàn thành nhưng ứng dụng sai cấu hình, không kết nối được cơ sở dữ liệu hoặc chỉ lỗi khi một request cụ thể xuất hiện. Cũng cần kiểm tra thông báo lỗi hoặc trạng thái ở nguồn liên quan.

### 4.2. Đừng chỉ giữ một dòng trúng tên gói

Có thể tìm nhanh tên gói qua nhiều tệp:

```bash
zgrep -n -E 'training-api|libtraining-core1' /var/log/apt/history.log*
```

Kết quả giúp xác định tệp và vị trí trúng tên. Sau đó phải đọc **cả khối** giao dịch để biết lệnh, thời gian, những gói khác và dấu hiệu lỗi.

Một cách xem các khối có tên ứng dụng, dùng trong Bash trên hệ GNU thông thường:

```bash
zcat -f /var/log/apt/history.log* |
  awk -v RS='' '/training-api/ {print $0 "\n"}'
```

`RS=''` yêu cầu awk đọc theo đoạn ngăn bởi dòng trống, phù hợp cấu trúc thông thường của history log. Lệnh không sắp xếp lại thời gian và không giữ tên tệp nguồn trong từng khối; khi lập báo cáo, đối chiếu lại tệp nguồn để ghi xuất xứ. Nếu tên gói có ký tự đặc biệt của biểu thức chính quy, cần điều chỉnh cách tìm cho phù hợp.

Tìm theo ngày cũng phải giữ nguyên khối. Không chỉ lọc các dòng có ngày vì danh sách gói nằm ở những dòng không chứa ngày.

## 5. Đối chiếu với term.log và dpkg.log

### 5.1. term.log giúp kiểm tra chặng cấu hình

Trong tệp term log tương ứng, tìm khoảng bắt đầu/kết thúc, tên gói và các thông báo như lỗi script, cấu hình mới hoặc hoạt động service được in ra. Ví dụ, một gói có thể unpack thành công nhưng lỗi ở bước cấu hình.

Không mặc định term log chứa mọi thông báo của ứng dụng hoặc một bản ghi đầy đủ mọi phím người dùng bấm. Nếu thông tin cần tìm không có, phải chuyển sang nguồn phù hợp như log service và hồ sơ thay đổi cấu hình.

### 5.2. dpkg.log cho góc nhìn chi tiết hơn về trạng thái gói

Ví dụ giả lập:

```text
2026-05-12 09:02:20 upgrade training-api:amd64 2.3.0-1 2.4.0-1
2026-05-12 09:02:21 status unpacked training-api:amd64 2.4.0-1
2026-05-12 09:02:55 configure training-api:amd64 2.4.0-1 <none>
2026-05-12 09:02:56 status installed training-api:amd64 2.4.0-1
```

Đọc đúng động từ và trạng thái. `unpacked` không đồng nghĩa đã cấu hình hoàn tất; `installed` trong cơ sở dữ liệu gói cũng không khẳng định endpoint API trả kết quả đúng.

Có thể tìm các bản ghi liên quan:

```bash
zgrep -n -E 'training-api|libtraining-core1' /var/log/dpkg.log*
```

Nếu một thao tác dùng `dpkg -i` trực tiếp, có thể có dấu vết dpkg mà không có khối APT tương ứng. Do đó, không được dùng riêng history log để khẳng định không hề cài gói.

### 5.3. So với trạng thái hiện tại

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Status}\n' training-api libtraining-core1
apt-cache policy training-api libtraining-core1
```

Tên gói ở đây là ví dụ. `dpkg-query` cho trạng thái gói đã cài; `apt-cache policy` giúp đọc installed, candidate và các nguồn theo metadata hiện có. Candidate hiện tại không phải bằng chứng rằng phiên bản đó tồn tại ở kho đúng thời điểm giao dịch trong quá khứ.

Nếu gói đã được cập nhật thêm sau sự cố, phiên bản hiện tại không phải phiên bản ở lúc lỗi đầu tiên. Timeline phải giữ cả những giao dịch tiếp theo, nhất là các thao tác “thử sửa” có thể làm thay đổi bằng chứng.

## 6. Đọc lịch sử DNF trên hệ dùng DNF

Không cài DNF trên Ubuntu chỉ để làm bài so sánh. Phần này dùng trên máy ảo phù hợp, hoặc đọc đầu ra minh họa nếu chỉ có Ubuntu.

### 6.1. Xác định công cụ và phiên bản

```bash
dnf --version
dnf history --help
```

Ở một số hệ, `dnf` có thể trỏ đến thế hệ công cụ khác. DNF4 và DNF5 không có mọi cú pháp, trường xuất và cách lưu lịch sử giống nhau. Phải dựa vào `--help` và tài liệu của bản đang chạy.

Với DNF truyền thống, ví dụ RHEL 9:

```bash
sudo dnf history list
sudo dnf history info 42
```

`42` là ID ví dụ, cần thay bằng giao dịch thật từ danh sách. Lệnh `list` và `info` trong phạm vi này dùng để đọc lịch sử; dùng `sudo` nếu cần quyền để xem đầy đủ.

Trên hệ dùng DNF5, có thể dùng các lệnh tương ứng được công cụ hỗ trợ:

```bash
sudo dnf5 history list
sudo dnf5 history info 42
```

Không yêu cầu có đồng thời `dnf` và `dnf5`. Tài liệu [lịch sử DNF trong RHEL 9](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/htmlsingle/managing_software_with_the_dnf_tool/index#assembly_handling-package-management-history_managing-software-with-the-dnf-tool) và [DNF5 history](https://dnf5.readthedocs.io/en/stable/commands/history.8.html) mô tả chức năng theo từng thế hệ.

### 6.2. Từ danh sách đến chi tiết

Danh sách lịch sử thường giúp tìm ID, lệnh, thời điểm, nhóm hành động và số gói bị tác động. Đây là chỉ mục để chọn giao dịch cần mở, không phải kết luận nguyên nhân.

Trong chi tiết, đọc:

- Thời điểm bắt đầu/kết thúc, trạng thái hoàn thành hoặc lỗi.
- Command line và ngữ cảnh tài khoản nếu được ghi.
- Tất cả gói thay đổi cùng hành động tương ứng.
- Phiên bản, release, kiến trúc và epoch nếu có trong danh tính gói.
- Nguồn repository nếu có và các thông báo bất thường.

Đầu ra có thể biểu diễn bản cũ và mới trên hai dòng hoặc có ký hiệu riêng. Không sao chép ký hiệu từ tài liệu thế hệ khác rồi áp vào mọi hệ thống. Hãy dùng phần mô tả của chính công cụ để giải thích các cột và mã hành động.

### 6.3. Ví dụ diễn giải, không phải đầu ra cố định

Giả sử chi tiết giao dịch số 42 cho biết:

| Trường được đọc | Giá trị minh họa |
| --- | --- |
| Khoảng thời gian | 2026-05-12 09:02:10 đến 09:03:05, giờ máy `+07:00` |
| Lệnh | `dnf upgrade training-api` |
| Trạng thái | Giao dịch hoàn thành |
| Ứng dụng | `training-api` từ `2.3.0-1` lên `2.4.0-1`, x86_64 |
| Thư viện phụ thuộc | `libtraining-core1` từ `1.8.2-1` lên `1.9.0-1`, x86_64 |

Đây là dữ liệu giả lập độc lập cho nhánh DNF, không phải giao dịch xảy ra cùng lúc với ví dụ APT trên một máy. Lệnh chỉ nêu tên ứng dụng vẫn có thể kéo theo thay đổi phụ thuộc. Phải đọc toàn bộ chi tiết để lập danh sách ứng viên.

Có thể đối chiếu phiên bản cài hiện tại trên hệ RPM:

```bash
rpm -q training-api libtraining-core1
```

Lịch sử DNF chỉ ghi những gì cơ chế lịch sử của nó lưu được. Thao tác trực tiếp bằng RPM, công cụ khác, tệp bị thay ngoài hệ gói, lịch sử bị xóa hoặc thời gian ghi nhận chưa đầy đủ đều tạo giới hạn. Với DNF5, tài liệu nêu điều kiện ghi giao dịch liên quan đến cấu hình `history_record`; không có bản ghi không tự chứng minh không có thay đổi.

## 7. Nối lịch sử gói với service và ứng dụng

### 7.1. Đọc log đúng unit và đúng boot

Trên máy dùng systemd:

```bash
systemctl status training-api.service --no-pager
journalctl --list-boots
journalctl -u training-api.service \
  --since '2026-05-12 08:45:00' \
  --until '2026-05-12 09:30:00' \
  -o short-iso --no-pager
```

Các mốc ở lệnh cuối được hiểu theo quy tắc thời gian của journalctl trên máy khi không ghi múi giờ cụ thể. Chỉ dùng chúng sau khi đã xác định cách quy đổi phù hợp.

Không thêm `-b` theo thói quen nếu sự cố thuộc boot trước hoặc khoảng điều tra đi qua reboot. `journalctl --list-boots` giúp nhận diện các boot còn dữ liệu. Nếu journal không được lưu bền hoặc log đã hết thời gian giữ, không thể lấy lại lịch sử chỉ bằng thay bộ lọc.

`systemctl status` cho trạng thái hiện tại cùng một phần log gần đây, không phải lịch sử đầy đủ của mọi lần chạy. Dịch vụ hiện active vẫn có thể đã lỗi trước đó hoặc trả lỗi ở cấp ứng dụng.

### 7.2. Nhận ra thời điểm thay đổi có hiệu lực

Gói trên đĩa và mã đang chạy có thể khác nhau:

- Một tiến trình chưa restart có thể tiếp tục dùng mã hoặc thư viện đã nạp trước cập nhật.
- Reload có thể chỉ đọc lại cấu hình, không thay toàn bộ chương trình và thư viện.
- Kernel mới được cài không tự có nghĩa kernel đó đang chạy; phải đối chiếu boot và `uname -r`.
- Job được chạy theo lịch có thể chỉ chạm vào thay đổi sau nhiều giờ.

Do đó, lỗi lúc 09:20 sau cập nhật 09:02 có thể liên quan đến lần restart 09:19. Khoảng cách thời gian không loại trừ liên quan, nhưng cần chứng minh chuỗi thực thi chứ không chỉ nhìn thứ tự sự kiện.

### 7.3. Tìm bằng chứng về cơ chế lỗi

Lịch sử cho danh sách ứng viên; log service giúp kiểm tra giả thuyết. Những dấu hiệu như tham số cấu hình không còn hợp lệ, lỗi nạp thư viện, không tìm thấy tệp hoặc kết nối bị từ chối dẫn đến những nhánh điều tra khác nhau.

Ví dụ, nếu service log báo không thể đọc một cấu hình, cần kiểm tra đường dẫn, quyền, phiên bản ứng dụng và nguồn quản lý cấu hình. Không mặc định hạ phiên bản thư viện là cách sửa dù thư viện cũng được nâng trong cùng giao dịch.

Các thay đổi ngoài hệ gói cần xem xét gồm: cấu hình Netplan hoặc backend mạng, secret, chứng chỉ, DNS, quyền thư mục, phiên bản container và triển khai mã ứng dụng. Không thấy chúng trong APT/DNF là điều bình thường.

## 8. Ca thực hành: lỗi sau restart, không phải ngay lúc cài gói

Dữ kiện dưới đây là **một ca giả lập trên một máy Ubuntu**, độc lập với ví dụ DNF. Tất cả giờ dùng offset `+07:00`; không có đổi múi giờ hoặc sai lệch đồng hồ trong ca.

### 8.1. Đề bài

Dịch vụ `training-api.service` được cung cấp bởi gói nội bộ `training-api`. Hệ thống có các bằng chứng:

| Thời điểm | Bằng chứng |
| --- | --- |
| 08:58:00 | Giám sát gửi request kiểm tra thành công, HTTP 200 |
| 09:02:10–09:03:05 | APT nâng `training-api` 2.3.0-1 → 2.4.0-1 và `libtraining-core1` 1.8.2-1 → 1.9.0-1 |
| 09:03:06 | dpkg ghi cả hai gói ở trạng thái installed; term log không có lỗi được ghi nhận cho giao dịch |
| 09:10:00 | Giám sát tiếp tục nhận HTTP 200 |
| 09:18:50 | Hồ sơ tự động hóa ghi một tác vụ restart dịch vụ theo lịch bảo trì |
| 09:19:00 | Journal ghi service bắt đầu tiến trình mới rồi thoát, thông báo ứng dụng: `unknown configuration key: legacy_mode` |
| 09:19:10 | Giám sát ghi lần kiểm tra lỗi đầu tiên |
| 09:25:00 | Người dùng báo không gọi được API |

Thông tin bổ sung:

- Bản 2.3.0 chấp nhận khóa `legacy_mode` trong `/etc/training-api/config.yml`.
- Tài liệu nội bộ của bản 2.4.0 xác nhận khóa đó đã bị loại bỏ và cần chuyển sang cấu hình mới.
- Không có thay đổi nội dung tệp cấu hình trong khoảng 08:45–09:25 theo hồ sơ quản lý cấu hình.
- Lần restart 09:19 là lần đầu tiến trình dịch vụ được khởi chạy lại sau giao dịch.

Yêu cầu:

1. Xác định lần hoạt động tốt cuối và lần có bằng chứng lỗi đầu tiên trong dữ kiện.
2. Liệt kê thay đổi gói, giữ nguyên phiên bản và kiến trúc từ log minh họa APT.
3. Giải thích vì sao service vẫn hoạt động lúc 09:10.
4. Chọn giả thuyết được hỗ trợ mạnh nhất và nêu bằng chứng.
5. Nêu điều cần kiểm chứng trước khi sửa cấu hình hoặc phục hồi phiên bản.

### 8.2. Tự đối chiếu

1. Lần tốt cuối được cung cấp là **09:10:00**; lỗi ứng dụng xuất hiện lúc **09:19:00**, còn giám sát phát hiện lúc 09:19:10. Lúc 09:25 là thời điểm người dùng báo, không phải mốc lỗi đầu tiên.
2. `training-api:amd64` đổi 2.3.0-1 → 2.4.0-1; `libtraining-core1:amd64` đổi 1.8.2-1 → 1.9.0-1. Cả hai là ứng viên ban đầu khi chỉ có lịch sử gói.
3. Theo dữ kiện, tiến trình chưa restart sau cập nhật. Nó vẫn cung cấp phản hồi cho đến khi tiến trình mới bắt đầu đọc cấu hình theo hành vi của bản mới. Không được biến cơ chế này thành quy tắc rằng mọi ứng dụng luôn tiếp tục chạy nguyên vẹn sau cập nhật.
4. Giả thuyết mạnh nhất là **cấu hình còn khóa bị loại bỏ ở bản 2.4.0 làm tiến trình mới không khởi động được**. Bằng chứng kết hợp gồm thông báo lỗi chỉ rõ khóa, tài liệu thay đổi và lần restart đầu tiên sau nâng cấp. Chưa có bằng chứng lỗi do thư viện chỉ vì thư viện đổi cùng giao dịch.
5. Cần đối chiếu quy trình chuyển cấu hình được hỗ trợ, kiểm tra cấu hình trên môi trường thử cùng phiên bản, xác định dữ liệu và phương án khôi phục. Nếu cân nhắc quay lại phiên bản, cần kiểm tra gói cũ, phụ thuộc, trạng thái dữ liệu và điều kiện hỗ trợ.

Kết luận điều tra của ca đã đủ để thiết kế bước sửa có mục tiêu. Nó không yêu cầu thực thi rollback để chứng minh mình đã đọc được lịch sử.

## 9. Vì sao không dùng lịch sử như nút quay ngược hệ thống?

### 9.1. APT history là log, không phải một snapshot

Không có quy trình chung “undo khối history.log” để hoàn tác toàn bộ trạng thái máy. Các gói cũ có thể không còn trong kho; dữ liệu và cấu hình có thể đã thay đổi; script cài đặt cũng có tác động ngoài danh sách tệp.

Không chép cặp phiên bản cũ trong log thành lệnh downgrade hàng loạt khi chưa giải quyết phụ thuộc và dữ liệu. Bản vá bảo mật cũng có thể bị gỡ theo thao tác đó.

### 9.2. DNF có undo/rollback nhưng không bảo đảm mọi trạng thái được phục hồi

Trong mô hình DNF, `undo` đảo các hành động của một giao dịch được chỉ định; `rollback` hướng tới đảo các giao dịch sau mốc được chọn. Chúng cần điều kiện gói và trạng thái hệ thống phù hợp, không tự quay lại mọi tệp cấu hình, dữ liệu ứng dụng hoặc thay đổi ngoài trình quản lý gói.

Đặc biệt, tài liệu RHEL 9 nêu rằng hạ các gói hệ thống bằng `dnf history undo` hoặc `dnf history rollback` không được hỗ trợ như một cách quay về bản RHEL minor cũ. Vì vậy, không lấy một ví dụ công cụ có chức năng rollback làm bảo đảm rằng nhà cung cấp hỗ trợ mọi cách dùng chức năng đó.

Bài này chỉ sử dụng `list` và `info`. Nếu phải phục hồi thực tế, cần chọn phương án theo sản phẩm, workload và backup đã kiểm chứng: sửa cấu hình đúng phiên bản, triển khai lại bản đã kiểm thử hoặc khôi phục một trạng thái nhất quán là các hướng có điều kiện khác nhau.

## 10. Mẫu báo cáo điều tra ngắn

```text
Hệ thống / bản phân phối / phiên bản công cụ:
Dịch vụ và cách xác định nguồn cung cấp:
Khoảng thời gian, múi giờ và giới hạn dữ liệu:
Lần hoạt động tốt cuối:
Lần lỗi đầu tiên có bằng chứng:
Giao dịch liên quan: ID DNF hoặc tệp và khoảng Start-Date/End-Date của APT
Gói thay đổi: tên, kiến trúc, phiên bản cũ -> mới, hành động
Thời điểm restart/reload/reboot liên quan:
Thông báo lỗi hỗ trợ giả thuyết:
Thay đổi ngoài hệ gói đã kiểm tra:
Kết luận: đã xác nhận / có khả năng / chưa đủ bằng chứng
Bước kiểm chứng hoặc khắc phục đề xuất và điều kiện phục hồi:
```

APT history thường không có ID giao dịch theo mô hình của DNF. Khi trích dẫn, dùng tệp nguồn, timestamp và command line cùng tên gói để định danh rõ. Với DNF, ghi ID cùng thông tin hệ thống; ID của máy này không có ý nghĩa như cùng một giao dịch trên máy khác.

Một báo cáo tốt phân biệt dữ kiện với suy luận. Ví dụ “gói đổi lúc 09:02 và service lỗi lúc 09:19” là dữ kiện về thứ tự; “khóa cấu hình bị loại bỏ làm tiến trình mới thoát” cần thêm bằng chứng như trong ca thực hành.

## 11. Tự kiểm tra

1. Không tìm thấy tên gói trong history log APT hiện tại có đủ để kết luận gói chưa từng đổi không? **Không:** cần xem log rotate, dpkg và các giới hạn lưu trữ hoặc công cụ khác.
2. Giao dịch DNF hoàn thành có nghĩa ứng dụng trả kết quả đúng không? **Không:** trạng thái giao dịch và trạng thái workload phải được kiểm tra riêng.
3. Vì sao cần giữ toàn bộ khối APT thay vì chỉ dòng có tên gói? **Để giữ ngữ cảnh thời gian, lệnh, các phụ thuộc thay đổi và dấu hiệu kết thúc/lỗi.**
4. Một kernel mới đã cài trước sự cố có chắc là kernel gây lỗi không? **Không:** cần xác định kernel đang chạy, thời điểm boot và bằng chứng cơ chế lỗi.
5. Có nên thêm `-b` vào mọi truy vấn journal trong điều tra không? **Không:** có thể bỏ mất sự kiện của boot trước hoặc khoảng qua reboot.
6. Vì sao chưa nên chạy `dnf history undo` ngay sau khi thấy giao dịch gần nhất? **Vì quan hệ thời gian chưa chứng minh nguyên nhân, và hoàn tác còn chịu điều kiện phụ thuộc, dữ liệu, phiên bản gói và hỗ trợ sản phẩm.**

Kỹ năng cốt lõi là nối ba lớp bằng chứng: giao dịch gói, thời điểm tiến trình nhận thay đổi và thông báo lỗi của workload. Khi ba lớp khớp nhau, người quản trị có thể chọn bước kiểm chứng hoặc khắc phục cụ thể thay vì thử quay lui toàn bộ hệ thống theo phỏng đoán.