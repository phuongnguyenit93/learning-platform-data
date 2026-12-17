# Xử lý nâng cấp bị gián đoạn và quyết định phục hồi từ bản sao

## Mục tiêu và phạm vi

Trong chương **Cập nhật và nâng cấp** của module **OPERATING_SYSTEM_LINUX**, bài này tập trung vào một quyết định vận hành: tiếp tục sửa hệ thống đang nâng cấp dở hay đưa dịch vụ về một điểm phục hồi đã biết.

Sau bài học, bạn có thể:

- Phân biệt mất kết nối điều khiển với tiến trình nâng cấp thực sự đã dừng.
- Thu thập bằng chứng trước khi sửa gói, khởi động lại hoặc ghi đè hệ thống.
- Thực hiện một nhánh sửa APT/dpkg có điều kiện dừng rõ ràng.
- Chọn phục hồi dựa trên thời gian gián đoạn, dữ liệu có thể mất và chất lượng bản sao.
- Kiểm chứng hệ thống, mạng và ứng dụng trước khi cho phép nhận ghi trở lại.

Môi trường minh họa là Ubuntu dùng gói deb và APT, trên máy trạm hoặc máy chủ. Các nguyên tắc bảo toàn dữ liệu áp dụng rộng hơn, nhưng không mang nguyên lệnh APT sang bản phân phối dùng trình quản lý gói khác.

> Các lệnh thay đổi gói bên dưới chỉ dành cho máy thực hành hoặc hệ thống đã được cho phép bảo trì. Không cố tạo sự cố bằng cách ngắt điện, giết dpkg hoặc làm đầy phân vùng trên máy thật.

## 1. Hiểu trạng thái trước khi chọn hướng xử lý

Một lần nâng cấp bản phân phối có thể đã thay một phần thư viện, gói nền và cấu hình nhưng chưa hoàn tất các bước còn lại. Không nên giả định có một nút “hoàn tác” cho toàn bộ hệ điều hành và dữ liệu ứng dụng.

Cần phân biệt ba mục tiêu:

| Mục tiêu | Ý nghĩa | Không bảo đảm điều gì |
|---|---|---|
| Sửa tiếp, còn gọi là roll forward | Hoàn tất các thay đổi còn dang dở để đi tới hệ thống đích | Không đưa dữ liệu ứng dụng về thời điểm trước nâng cấp |
| Phục hồi, còn gọi là restore | Dùng bản sao hoặc dựng lại máy rồi khôi phục dữ liệu | Không tự giữ các ghi phát sinh sau điểm phục hồi |
| Khởi động bằng nhân cũ | Tạo đường vào hệ thống khi nghi nhân mới có vấn đề | Không trả toàn bộ thư viện và gói người dùng về bản cũ |

Nâng cấp bản Ubuntu khác với cập nhật gói thông thường. Ubuntu khuyến nghị `do-release-upgrade` cho Server vì công cụ xử lý cả những thay đổi cấu hình giữa các bản. Sau sự cố, không coi việc chạy lại công cụ này là thao tác khôi phục mặc định. [Hướng dẫn nâng cấp Ubuntu Server](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/).

Một máy in ra tên bản Ubuntu đích chưa đủ để kết luận thành công. Tệp nhận diện hệ điều hành, nhân đang chạy, cơ sở dữ liệu gói và dữ liệu ứng dụng có thể phản ánh những giai đoạn khác nhau.

## 2. Thứ tự ưu tiên khi có sự cố

Thứ tự đề xuất trong bài là:

1. Giữ quyền truy cập bằng console và ngăn phát sinh thiệt hại mới.
2. Xác định còn tác vụ nâng cấp hoạt động hay không.
3. Bảo toàn dữ liệu mới và bằng chứng.
4. Khoanh vùng nguyên nhân.
5. Quyết định sửa tiếp hay phục hồi trong ngân sách thời gian còn lại.
6. Kiểm chứng trước khi mở dịch vụ.

### 2.1. Đừng nhầm mất SSH với nâng cấp đã chết

Nếu phiên SSH rớt, trước tiên truy cập console của máy ảo, console phần cứng hoặc kênh quản trị ngoài băng. Nếu nâng cấp chạy trong phiên terminal có thể kết nối lại, kiểm tra phiên đó trước.

Một tiến trình có thể đang chờ người vận hành trả lời về cấu hình chứ không bị treo. Quan sát đầu ra và thời điểm nhật ký thay đổi; riêng việc CPU thấp hay màn hình đứng yên không đủ làm bằng chứng để dừng nó.

Không mở một lần nâng cấp thứ hai để “đẩy tiếp” lần thứ nhất.

### 2.2. Không xóa tệp khóa

Kiểm tra tiến trình và chủ thể đang giữ khóa:

```bash
ps -eo pid,ppid,stat,etime,args |
  grep -E '[a]pt|[d]pkg|[d]o-release-upgrade|[u]nattended'

sudo fuser -v /var/lib/dpkg/lock /var/lib/dpkg/lock-frontend
```

Lệnh `fuser` trên không có tùy chọn gửi tín hiệu. Nếu không thấy chủ thể giữ hai khóa này, vẫn cần đối chiếu tiến trình và các khóa khác mà thông báo lỗi chỉ ra.

Khóa gắn với tiến trình; sự tồn tại của tệp không chứng minh khóa còn bị giữ. Xóa tệp khóa có thể làm hỏng cơ sở dữ liệu gói khi có nhiều bên cùng ghi. Hãy chờ tác vụ hợp lệ hoàn tất; nếu nghi treo thật, cần chẩn đoán tiến trình trước, không giết hàng loạt. [FAQ của nhóm bảo trì dpkg](https://wiki.debian.org/Teams/Dpkg/FAQ#db-lock).

## 3. Thu thập bằng chứng với mức thay đổi thấp nhất

Các lệnh sau phục vụ quan sát, không cài hay gỡ gói:

```bash
date -Is
cat /etc/os-release
uname -r
findmnt /
lsblk -f

df -h / /var /boot
df -i / /var /boot

sudo dpkg --audit
systemctl --failed --no-pager
sudo journalctl -b -p err --no-pager
sudo journalctl -k -b --no-pager
```

Nếu không có phân vùng riêng cho `/var` hoặc `/boot`, nhiều đường dẫn có thể cùng trỏ tới một filesystem. Cần ghi lại filesystem nào thực sự hết dung lượng hoặc inode, không chỉ nhìn phần trăm của một dòng.

Đọc nhật ký nâng cấp nếu chúng tồn tại:

```bash
sudo ls -ltr /var/log/dist-upgrade/
sudo tail -n 100 /var/log/dist-upgrade/main.log
sudo tail -n 100 /var/log/dist-upgrade/apt.log
sudo tail -n 100 /var/log/dpkg.log
```

Các thông báo chẩn đoán của `ubuntu-release-upgrader` chỉ tới thư mục `/var/log/dist-upgrade`, đặc biệt `main.log` và `apt.log`. [Thông tin chẩn đoán do công cụ nâng cấp cung cấp](https://lists.ubuntu.com/archives/foundations-bugs/2024-June/518291.html).

Đừng chỉ giữ dòng “sub-process returned an error code”. Tìm lỗi cụ thể xuất hiện trước chuỗi thất bại dây chuyền:

- Không còn chỗ ghi hoặc inode.
- Không tải được gói do DNS, đường truyền hoặc kho.
- Một script cấu hình gói trả về lỗi.
- Phụ thuộc không thể giải quyết.
- Lỗi đọc/ghi thiết bị, filesystem chuyển sang chỉ đọc.
- Cấu hình dịch vụ không còn hợp lệ sau thay đổi phiên bản.

Ghi lại gói đầu tiên lỗi, thao tác gây lỗi, bản Ubuntu nguồn/đích dự kiến và mọi lệnh đã chạy sau sự cố. Nhật ký có thể chứa thông tin nội bộ; chỉ chia sẻ phần cần thiết sau khi loại bỏ bí mật.

### Bảo toàn trước khi ghi thêm

Nếu đĩa vẫn khỏe, lưu nhật ký và dữ liệu mới ra một nơi khác còn đủ chỗ, với quyền truy cập hạn chế. Xác minh đúng thiết bị đích đã được gắn trước khi sao chép; một thư mục mang tên “backup” trên phân vùng gốc không phải bản sao ngoài máy.

Nếu nghi lỗi thiết bị hoặc filesystem, tránh tiếp tục cài gói, dọn dẹp hay remount đọc-ghi chỉ để thử. Chuyển sang quy trình cứu dữ liệu trên thiết bị khỏe, có người đủ chuyên môn nếu dữ liệu quan trọng.

Bản sao tạo **sau** sự cố phục vụ giữ bằng chứng và dữ liệu mới. Nó không thay thế bản sao nhất quán được tạo **trước** nâng cấp.

## 4. Khoanh vùng để tránh sửa sai lớp

| Dấu hiệu chính | Hướng xử lý ban đầu | Điều kiện phải dừng |
|---|---|---|
| Tác vụ nâng cấp vẫn hoạt động hoặc chờ câu trả lời | Quay lại phiên điều khiển, đọc câu hỏi và nhật ký | Chưa xác định được chủ thể giữ khóa |
| Hết dung lượng/inode, không có dấu hiệu hỏng đĩa | Xác định nơi chiếm chỗ, mở rộng hoặc chuyển dữ liệu có thể di chuyển | Không biết tệp thuộc ai hoặc cần cho phục hồi hay không |
| Gói đã bung nhưng chưa cấu hình | Sửa nguyên nhân của script rồi thử hoàn tất cấu hình | Cùng lỗi lặp lại mà không có thay đổi nguyên nhân |
| Kho/phụ thuộc không nhất quán | Xác minh kho đích, phiên bản và chính sách chọn gói | Kế hoạch gỡ thành phần nền hay ứng dụng quan trọng ngoài dự kiến |
| Không khởi động được | Dùng console và môi trường cứu hộ để nhận diện lớp lỗi | Chưa xác định đúng đĩa, phân vùng, mã hóa hoặc chế độ boot |
| Gói sạch nhưng ứng dụng lỗi | Kiểm tra cấu hình, runtime, migration và dữ liệu của ứng dụng | Dữ liệu đã đổi định dạng mà chưa có đường quay lại tương thích |

Với lỗi đầy đĩa, không xóa bừa `/var/lib/dpkg`, nội dung `/boot` hay kho gói đã tải. Những tệp tưởng là “rác” có thể cần để hoàn tất nâng cấp hoặc chẩn đoán. Nếu chuyển nhật ký, phải giữ bản sao và có chính sách phù hợp.

## 5. Nhánh sửa tiếp khi hệ thống còn truy cập được

### 5.1. Điều kiện vào nhánh

Chỉ đi tiếp khi:

- Không còn tác vụ quản lý gói khác đang ghi.
- Đĩa và filesystem đủ tin cậy, còn chỗ cho thao tác tiếp theo.
- Có console, bản sao cần thiết và điểm dừng theo thời gian.
- Đã biết bản đích dự kiến và không còn hiểu sai nguyên nhân ban đầu.

Các bước dưới đây là các **điểm kiểm tra**, không phải một chuỗi để dán chạy liên tục.

### 5.2. Hoàn tất cấu hình gói còn dang dở

`dpkg --audit` tìm trạng thái cài đặt chưa hoàn chỉnh; `dpkg --configure -a` cấu hình các gói đã bung nhưng chưa cấu hình xong. Lệnh cấu hình có thể chạy script của gói và thay đổi dịch vụ. [dpkg(1) trên Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/dpkg.1.html).

```bash
sudo dpkg --configure -a
```

Theo dõi đầu ra. Nếu lỗi là thiếu phụ thuộc, chuyển sang bước giải quyết phụ thuộc. Nếu lỗi là script cấu hình cụ thể, phải sửa nguyên nhân của script; không lặp vô hạn cùng một lệnh.

Khi gặp câu hỏi về tệp cấu hình, xem khác biệt và giữ thông tin cần thiết để truy cập máy. Không chọn một đáp án cho tất cả các tệp chỉ để kết thúc nhanh.

### 5.3. Xác minh nguồn gói rồi sửa phụ thuộc

Xem các tệp nguồn đang tồn tại trong `/etc/apt/sources.list` và `/etc/apt/sources.list.d/`, gồm cả định dạng `.list` và `.sources`. Đối chiếu với nhật ký để biết công cụ nâng cấp đã chuyển sang bản đích tới đâu.

Không thay toàn bộ tên mã bản Ubuntu về bản cũ bằng tìm-thay. Hệ thống có thể đã chứa thư viện mới; nguồn gói cũ không tạo ra một lần hạ cấp đồng bộ. Không bật lại mọi PPA để tìm cho đủ gói. Ubuntu tắt các kho bên thứ ba trong quá trình nâng cấp, và những gói từ các kho đó có thể gây vấn đề. [Lưu ý về kho bên thứ ba](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/#pre-upgrade-checklist).

Sau khi nguồn gói đã được xác minh, chạy từng bước:

```bash
sudo apt-get update
```

Nếu lỗi mạng, chữ ký hoặc kho chưa được xử lý, dừng tại đây. Không bỏ kiểm tra xác thực để đi tiếp.

```bash
sudo apt-get -s --fix-broken install
```

Đọc kế hoạch, đặc biệt danh sách gỡ. Chỉ chấp nhận kế hoạch phù hợp:

```bash
sudo apt-get --fix-broken install
```

`--fix-broken` yêu cầu APT tìm cách sửa phụ thuộc; `-s` chỉ mô phỏng. Mô phỏng không chạy các script cấu hình và không bảo đảm lần chạy thật thành công. Trạng thái cũng có thể thay đổi giữa hai lần chạy. [apt-get(8)](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

### 5.4. Hoàn tất phần nâng cấp còn lại

Sau khi nguyên nhân đã được giải quyết, Ubuntu Foundations mô tả hướng tiếp tục bằng sửa phụ thuộc rồi `dist-upgrade`. Đây là cơ sở cho bước tiếp theo, không phải lý do để bỏ qua kiểm tra ở trên. [Hướng dẫn xử lý nâng cấp khó](https://discourse.ubuntu.com/t/knowledge-base-resolving-hard-upgrade-issues/44443).

```bash
sudo apt-get -s dist-upgrade
```

Nếu kế hoạch hợp lệ và còn đủ ngân sách thời gian:

```bash
sudo apt-get dist-upgrade
```

`dist-upgrade` có thể gỡ gói để giải quyết phụ thuộc. Nó làm việc với nguồn gói đã cấu hình, không tự chọn đường nâng cấp bản Ubuntu thay cho `do-release-upgrade`. [Ngữ nghĩa dist-upgrade](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

Không thêm `-y`, tùy chọn ép ghi đè hoặc ép phụ thuộc để né việc xem kế hoạch. Chưa dọn bằng `autoremove` ở giai đoạn chẩn đoán; hãy để việc dọn gói sau khi hệ thống đã phục hồi và danh sách gỡ được duyệt.

Nếu APT/dpkg không thể chạy vì thành phần nền đã hỏng, việc cài thủ công một tập gói cần phân tích phiên bản và phụ thuộc riêng. Không lấy một lệnh cài toàn bộ `*.deb` trong cache làm công thức chung. Khi không đủ bằng chứng hoặc thời gian, chuyển sang phục hồi thay vì tăng mức ép buộc.

## 6. Khi không khởi động được

Không khởi động được không đồng nghĩa toàn bộ dữ liệu đã mất.

- Nếu GRUB còn hoạt động và có nhân cũ, có thể thử mục nhân đã hoạt động trong **Advanced options for Ubuntu**. Đây là đường truy cập tạm, không phải hoàn tác toàn bộ nâng cấp.
- Nếu vào được recovery shell, xác định trạng thái mount và dung lượng trước khi cho phép ghi.
- Nếu cần Live USB hoặc rescue image của nhà cung cấp, nhận diện đúng đĩa, LVM, mã hóa, phân vùng EFI và chế độ UEFI/BIOS trước.
- Ưu tiên sao chép dữ liệu cần giữ hoặc kiểm tra bản sao trên môi trường khác trước khi sửa bootloader hay phục hồi đè.

Không có lệnh `grub-install`, `fsck` hay chuỗi chroot dùng chung cho mọi sơ đồ đĩa. Không chạy sửa filesystem trên phân vùng đang mount và không lấy tên thiết bị từ một ví dụ trên mạng. Nếu chưa nắm rõ sơ đồ lưu trữ, dừng ở thu thập thông tin và sử dụng runbook cứu hộ đã kiểm thử của hệ thống.

## 7. Ra quyết định bằng RTO, RPO và thời gian còn lại

Hai khái niệm cần thống nhất với người chịu trách nhiệm dịch vụ:

- **RTO**: mục tiêu thời gian tối đa để đưa dịch vụ trở lại mức hoạt động được chấp nhận.
- **RPO**: giới hạn mất dữ liệu chấp nhận được, thường biểu diễn bằng khoảng thời gian của dữ liệu chưa được bảo vệ.

“Bản sao mới nhất” chưa chắc đáp ứng RPO: có thể thiếu volume dữ liệu, chưa kết thúc nhất quán hoặc không phục hồi được. Ngược lại, một bản sao cũ hơn về đồng hồ có thể không làm mất giao dịch nào nếu hệ thống đã ngừng nhận ghi từ trước điểm đó.

Khung tính thời gian của bài:

```text
Ngân sách thử sửa còn lại
= thời gian tới hạn khôi phục
  - thời gian phục hồi đã diễn tập
  - thời gian kiểm chứng và chuyển dịch vụ
  - biên dự phòng
```

Đây là quy tắc ra quyết định vận hành, không phải cam kết rằng thời gian phục hồi luôn chính xác. Dùng số liệu diễn tập gần với dung lượng và môi trường hiện tại; không lấy tốc độ sao chép lý thuyết làm thời gian phục hồi.

| Nghiêng về sửa tiếp | Nghiêng về phục hồi |
|---|---|
| Lỗi đã khu trú, nguyên nhân hiểu rõ | Nguyên nhân chưa rõ hoặc lỗi lan sang nhiều lớp |
| Phương án APT không có thay đổi ngoài dự kiến | Cần ép gói nền, thay thư viện thủ công chưa kiểm chứng |
| Còn đủ thời gian sửa, kiểm thử và dự phòng phục hồi | Tiếp tục thử sẽ chiếm mất cửa sổ phục hồi |
| Dữ liệu mới khiến phục hồi cũ không đáp ứng RPO | Có điểm phục hồi nhất quán đáp ứng RPO |
| Bản sao chưa được kiểm chứng, cần bảo toàn dữ liệu trước | Đã diễn tập khôi phục và có tiêu chí nghiệm thu |

Không chọn phục hồi chỉ vì đã “có file backup”. Cần biết file đó chứa gì, khôi phục vào đâu, có khóa giải mã hay không và ai chấp nhận phần dữ liệu có thể mất.

## 8. Kiểm tra phạm vi bản sao trước khi phục hồi

Hướng dẫn backup của Ubuntu yêu cầu cân nhắc cả cách khôi phục và có các trường hợp cần cách sao lưu riêng theo ứng dụng. [Backups and version control](https://ubuntu.com/os/docs/latest/how-to/storage/backups/).

| Thành phần | Câu hỏi bắt buộc |
|---|---|
| Hệ điều hành và gói | Có image toàn máy hay chỉ danh sách gói? Có thể dựng lại đúng phiên bản không? |
| Cấu hình | Đã có cấu hình mạng, Netplan, SSH, mount, firewall và dịch vụ cần thiết chưa? |
| Khởi động | Bản sao có bao gồm phần boot/EFI cần dùng hoặc quy trình dựng lại đã thử chưa? |
| Dữ liệu ứng dụng | Volume riêng, dữ liệu tải lên, hàng đợi và cơ sở dữ liệu có cùng điểm nhất quán không? |
| Ứng dụng đóng gói riêng | Dữ liệu của Snap hoặc phần mềm không thuộc APT đã được tính đến chưa? |
| Bí mật và mã hóa | Có khóa giải mã, chứng thư và cách cấp quyền an toàn không? |
| Tích hợp ngoài máy | Có thể chặn gửi thư, webhook, tác vụ định kỳ và truy cập dịch vụ thật khi thử không? |

Một snapshot chỉ bao phủ ổ hệ điều hành không thể hoàn tác dữ liệu trên volume khác. Snapshot trên cùng hạ tầng cũng không thay thế bản sao độc lập khi hạ tầng đó gặp lỗi.

Không chép cơ sở dữ liệu đang ghi như một thư mục thông thường rồi mặc định bản sao nhất quán. Dùng cơ chế sao lưu được ứng dụng hỗ trợ hoặc quy trình dừng ghi đã kiểm chứng. Ngay cả PostgreSQL cũng lưu ý kiểm tra bản sao bằng công cụ không thay thế cho thử phục hồi và xác nhận dữ liệu hoạt động đúng. [Tài liệu pg_verifybackup](https://www.postgresql.org/docs/current/app-pgverifybackup.html).

### Quy trình phục hồi có kiểm soát

1. **Chốt điểm phục hồi:** ghi mã bản sao, thời điểm dữ liệu, phạm vi volume và phần dữ liệu không được bảo vệ.
2. **Giữ trạng thái sự cố:** nếu khả thi và đĩa khỏe, giữ bản máy lỗi cùng nhật ký và dữ liệu mới trước khi ghi đè.
3. **Cách ly bản phục hồi:** ngăn trùng địa chỉ, hai máy cùng ghi dữ liệu, chạy job hoặc gọi tích hợp thật.
4. **Phục hồi đúng loại:** khôi phục image toàn máy theo công cụ đã chọn; hoặc dựng Ubuntu sạch rồi phục hồi ứng dụng và dữ liệu theo runbook.
5. **Giữ tương thích:** không ghép tùy tiện hệ điều hành cũ với dữ liệu đã migration sang định dạng mới. Khi dữ liệu ngoài máy đã thay đổi, cần kế hoạch tương thích riêng.
6. **Kiểm chứng rồi chuyển dịch vụ:** thử trong môi trường cách ly, sau đó chuyển lưu lượng và chỉ cho phép một bên nhận ghi.
7. **Giữ đường quay lại:** chưa xóa máy lỗi và bản sao gốc khi chưa nghiệm thu xong.

Không dùng một lệnh giải nén đè lên `/` như quy trình phục hồi tổng quát. Phục hồi tệp không tự sửa được mọi vấn đề phân vùng, mount, boot và tính nhất quán dữ liệu.

## 9. Ví dụ giải mẫu: quyết định dừng sửa đúng lúc

### Đề bài

Đây là **một tình huống giả lập trên máy ảo cách ly**, không phải nhật ký của máy người đọc. Các thời lượng dưới đây là dữ kiện học tập, không phải ước lượng cho máy thật. Không cần gây gián đoạn một lần nâng cấp thật để làm bài.

Máy `lab-app` đang nâng Ubuntu 22.04 LTS lên 24.04 LTS. Toàn bộ dữ liệu cần phục hồi nằm trên các ổ đã được đưa vào bản sao đồng bộ; không có cơ sở dữ liệu dùng chung bên ngoài.

| Mốc/điều kiện | Dữ kiện |
|---|---|
| 19:55 | Dừng nhận ghi, dừng ứng dụng đúng quy trình và tạo bản sao nhất quán `B-1955` |
| 20:00 | Dịch vụ bắt đầu thời gian ngừng bảo trì, tiến hành nâng cấp |
| 20:18 | Nâng cấp đã dừng do filesystem chứa `/var` hết dung lượng |
| Quyền truy cập | Console còn dùng được; không còn tác vụ giữ khóa quản lý gói |
| Quan sát ban đầu | Inode còn, không có lỗi I/O trong phần nhật ký đã kiểm tra; một số gói cấu hình dang dở |
| Giới hạn | Phải đưa dịch vụ trở lại chậm nhất 21:00; RPO không quá 15 phút |
| Diễn tập gần nhất | Phục hồi `B-1955`: 22 phút; kiểm chứng và chuyển dịch vụ: 8 phút |
| Biên dự phòng | 5 phút |
| Khả năng thử sửa | Đã xác định một tệp thử nghiệm không thuộc ứng dụng/gói có thể chuyển ra ổ phụ để tạo chỗ trống |
| Trạng thái nhận ghi | Không có giao dịch mới từ sau 19:55 |

Ở 20:18, hãy xác định thời gian tối đa được phép thử sửa. Nếu đến 20:25 vẫn chưa hoàn tất sửa và chưa có kế hoạch gói đáng tin cậy, chọn hành động nào?

### Cách thực hiện trong lab

Trên bản máy ảo cách ly, dùng các lệnh quan sát ở mục 3 để đối chiếu các dấu hiệu. Nếu chỉ học theo dữ kiện, ghi chúng vào bảng sự cố thay vì cố tạo máy đầy đĩa.

Trong nhánh thử sửa của tình huống, người vận hành:

1. Lưu nhật ký ra ổ phụ và xác nhận đúng bản sao `B-1955` có thể sử dụng.
2. Chuyển đúng tệp thử nghiệm đã nhận diện, rồi kiểm tra lại dung lượng. Không đụng vào dữ liệu gói hay ứng dụng.
3. Chạy `sudo dpkg --configure -a` và đọc lỗi còn lại.
4. Nếu cần sửa phụ thuộc, xem kế hoạch mô phỏng trước khi chấp nhận.
5. Theo dõi mốc dừng 20:25. Chỉ bắt đầu một thao tác nếu thời lượng dự kiến của nó phù hợp ngân sách; không chờ tới mốc đó mới bắt đầu tác vụ dài.

Ví dụ này không yêu cầu chạy thử toàn bộ `dist-upgrade` trên một máy không có sự cố. Các lệnh sửa là lựa chọn theo trạng thái quan sát, không phải cách tái tạo dữ kiện đề bài.

### Tự đối chiếu

Ở 20:18, còn 42 phút tới hạn:

```text
Ngân sách thử sửa = 42 - 22 - 8 - 5 = 7 phút
Mốc dừng thử sửa = 20:25
```

Đến 20:25 vẫn chưa sửa xong thì **chuyển sang phục hồi ngay**. Thời gian cơ sở để phục hồi và nghiệm thu là 30 phút, cho kết quả dự kiến vào 20:55 và còn 5 phút dự phòng.

Đây không phải kết luận rằng lỗi đầy đĩa không sửa được. Nó là quyết định giữ lại đủ thời gian cho phương án đã được diễn tập, thay vì dùng hết cửa sổ bảo trì để tiếp tục thử.

Về RPO, `B-1955` chứa toàn bộ các ghi được chấp nhận tới khi ngừng ghi lúc 19:55; không phát sinh giao dịch sau đó. Theo dữ kiện, phục hồi không làm mất giao dịch được chấp nhận nào. Không lấy khoảng 19:55 đến 20:25 để kết luận đã mất 30 phút dữ liệu.

Hành động phục hồi cụ thể:

- Giữ bản máy lỗi cùng bằng chứng, không ghi đè bản sao `B-1955`.
- Khôi phục bản sao vào máy ảo cách ly theo công cụ đã diễn tập.
- Xác nhận phiên bản trước nâng cấp, các volume, mạng và dữ liệu đúng điểm phục hồi.
- Kiểm thử ứng dụng với dữ liệu thử; chặn mọi tích hợp ngoài lab.
- Cho máy lỗi tiếp tục cách ly, chuyển duy nhất bản phục hồi sang nhận ghi sau khi đạt tiêu chí.

Nếu phát hiện bản sao thiếu một volume hoặc có giao dịch mới ngoài dữ kiện, kết luận về RPO ở trên không còn đúng. Khi đó phải bảo toàn phần dữ liệu mới và tính lại phương án, không áp dụng máy móc đáp án.

## 10. Nghiệm thu: khi nào mới được coi là phục hồi xong?

Kiểm tra theo nhiều lớp:

### Lớp gói

```bash
sudo dpkg --audit
sudo apt-get check
```

Kết quả mong đợi: không còn gói cài dở được báo bởi audit và không có lỗi phụ thuộc. `apt-get check` kiểm tra phụ thuộc, không kiểm tra tính đúng đắn dữ liệu ứng dụng. [apt-get(8), lệnh check](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

### Lớp hệ thống

- Xác nhận `/etc/os-release` đúng bản đã chọn: bản đích nếu sửa tiếp, bản trước nâng cấp nếu phục hồi.
- Kiểm tra nhân đang chạy, mount, dung lượng, đồng hồ và các unit lỗi.
- Kiểm tra IP, route, DNS, SSH qua một phiên mới; không chỉ dựa vào phiên đang mở.
- Nếu có thay đổi cấu hình mạng, giữ console để tránh tự khóa đường vào.

Sau một lần nâng cấp hoàn tất, Ubuntu yêu cầu khởi động lại để kết thúc. Chỉ thực hiện khi các bước sửa đã thành công và có đường console; không reboot để “thử may” giữa trạng thái gói chưa rõ. [Bước reboot của nâng cấp Ubuntu](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/#reboot).

### Lớp ứng dụng và dữ liệu

- Dịch vụ cần thiết khởi động, nhật ký không lặp lỗi.
- Một luồng nghiệp vụ đại diện hoạt động, không chỉ trang kiểm tra trả mã thành công.
- Đối chiếu dữ liệu ở điểm phục hồi, quyền sở hữu và khả năng đọc/ghi đúng.
- Xác nhận không có hai bản máy cùng nhận ghi hoặc cùng chạy tác vụ nền.
- Người chịu trách nhiệm xác nhận phần mất dữ liệu, nếu có, và chấp nhận nghiệm thu.

Kết thúc bằng bản ghi ngắn: nguyên nhân đã biết, hướng xử lý, bản sao đã dùng, thời gian ngừng thực tế, dữ liệu mất nếu có và thay đổi cần làm trước lần nâng cấp sau.

## 11. Những điều cần nhớ

- Mất kết nối không chứng minh nâng cấp đã dừng; tệp khóa còn tồn tại không chứng minh khóa đang bị giữ.
- Sửa nguyên nhân trước khi chạy lại thao tác gói. Một lệnh thành công không thay thế kiểm chứng toàn hệ thống.
- Nhân cũ và tên bản Ubuntu không phải bằng chứng đã hoàn tác hay nâng cấp xong.
- Phục hồi phải bao phủ dữ liệu và cấu hình nhất quán, không chỉ phân vùng hệ điều hành.
- Đặt mốc dừng sửa trước khi bắt đầu. Mục tiêu cuối cùng là dịch vụ và dữ liệu đáng tin cậy, không phải cố cứu bằng mọi giá lần nâng cấp đang dở.

