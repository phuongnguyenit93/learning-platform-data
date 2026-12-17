# Kiểm tra nhật ký boot trước và nguyên nhân khởi động chậm

Một máy Ubuntu có thể khởi động chậm vì chờ thiết bị, chờ cấu hình mạng, xử lý hệ thống tệp hoặc khởi tạo một dịch vụ. Lần khởi động sau có thể nhanh trở lại, khiến việc chỉ nhìn trạng thái hiện tại không còn đủ. Nhật ký theo từng boot giúp giữ đúng bối cảnh; công cụ đo thời gian giúp xác định phần cần điều tra nhưng không tự kết luận nguyên nhân.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán trên máy trạm và máy chủ. Bài này thuộc chương **Khởi động hệ thống**, hướng dẫn tìm bằng chứng của boot trước và phân tích chậm theo giai đoạn trước khi thay đổi kernel, dịch vụ hoặc cấu hình Netplan.

## 1. Mục tiêu và điều kiện thực hành

Sau bài học, bạn có thể:

- Chọn đúng lần boot bằng danh sách và boot ID trong journal.
- Đọc nhật ký kernel, systemd và một unit của lần boot trước.
- Phân biệt thời gian lịch với thời gian tương đối trong một lần boot.
- Giải thích giới hạn của `systemd-analyze time`, `blame` và `critical-chain`.
- Kiểm tra điều kiện lưu giữ nhật ký khi không tìm thấy lịch sử.
- Lập một giả thuyết khởi động chậm có bằng chứng và phép xác nhận phù hợp.

Phần thực hành giả định Ubuntu chạy systemd trên máy vật lý hoặc máy ảo. WSL và container có vòng đời khác; những số liệu trong đó không đại diện cho toàn bộ firmware và bootloader của host.

## 2. Định nghĩa rõ “khởi động chậm”

Trước khi đo, hãy chọn mốc bắt đầu và kết thúc. Những phát biểu sau nói về các khoảng khác nhau:

- Từ khi bật nguồn đến khi thấy GRUB.
- Từ lúc nạp kernel đến khi mount được root filesystem.
- Từ lúc systemd bắt đầu đến khi có màn hình đăng nhập.
- Từ lúc bật máy đến khi SSH được.
- Từ lúc bật máy đến khi ứng dụng thực sự đáp ứng yêu cầu.

Một target đã đạt không bảo đảm ứng dụng đã sẵn sàng phục vụ. Một cửa sổ đăng nhập xuất hiện cũng không chứng minh những mount dữ liệu hoặc dịch vụ phía sau đã hoàn tất.

Ghi thêm điều kiện so sánh: boot nguội hay reboot, có nhập khóa đĩa hay không, ISO còn gắn không, host máy ảo đang bận không và có thay đổi nào gần đây. Nếu hai phép đo khác bối cảnh, chênh lệch chưa chắc do cấu hình Ubuntu.

## 3. Journal tổ chức dữ liệu theo boot

Journal lưu các bản ghi có field cấu trúc, trong đó có định danh lần khởi động. `journalctl` lọc bản ghi theo boot, unit và các điều kiện khác trong phạm vi dữ liệu mà người dùng được đọc. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Bắt đầu bằng:

```bash
sudo journalctl --list-boots
```

Danh sách thường có số thứ tự tương đối, boot ID và thời gian đầu/cuối của những bản ghi được lưu. Ý nghĩa quan trọng là:

- `0`: lần boot hiện tại trong tình huống truy vấn máy đang chạy thông thường.
- `-1`: lần trước có dữ liệu theo danh sách journal đang đọc.
- Boot ID: định danh ổn định để tiếp tục hỏi về cùng lần đó.

Không giả định `-1` luôn là sự kiện mà người dùng muốn báo nếu lịch sử có khoảng thiếu. Đối chiếu thời điểm và hoàn cảnh. Sau một lần reboot mới, ý nghĩa của vị trí tương đối có thể thay đổi; boot ID giúp báo cáo ít mơ hồ hơn.

### Không có lịch sử không đồng nghĩa không có lỗi

Nếu danh sách chỉ có boot hiện tại, các khả năng gồm journal không lưu bền vững, lịch sử đã được xoay vòng hoặc dọn, đĩa không ghi được hay dữ liệu không nằm trong nguồn đang truy vấn. Một lỗi quá sớm cũng có thể chưa được ghi vào journal.

Bắt đầu với quyền đọc phù hợp trước khi đổi cấu hình. Không cấp quyền rộng cho thư mục nhật ký chỉ để làm một truy vấn có kết quả.

## 4. Đọc boot trước từ tổng thể tới thành phần

### 4.1. Xem các thông báo cuối của boot trước

```bash
sudo journalctl -b -1 -e
```

`-e` đưa trình phân trang tới cuối đầu ra. Trong `less`, có thể dùng các phím tìm và di chuyển thông thường rồi nhấn `q` để thoát. Đọc cuối journal có thể giúp biết máy đã shutdown bình thường hay bản ghi dừng ở đâu.

Một journal kết thúc đột ngột là manh mối, chưa chứng minh chắc chắn mất điện: còn có thể liên quan việc ghi đĩa, giới hạn lưu dữ liệu hoặc sự cố khác. Ngược lại, dòng cuối nhìn thấy chưa chắc là nguyên nhân làm máy ngừng hoạt động.

### 4.2. Khoanh mức lỗi rồi mở rộng ngữ cảnh

```bash
sudo journalctl -b -1 -p warning --no-pager
```

Với một mức đơn lẻ, bộ lọc bao gồm mức đó và những mức nghiêm trọng hơn theo quy tắc của công cụ. Không phải mọi warning gây chậm boot; một khoảng chờ bình thường có thể chỉ được ghi ở mức thông tin.

Vì vậy, sau khi tìm một mốc đáng chú ý, quay lại nội dung đầy đủ hoặc unit liên quan. Chỉ đọc các dòng đỏ có thể bỏ mất chuỗi sự kiện giải thích vì sao thời gian bị tiêu tốn.

### 4.3. Tách thông báo kernel

```bash
sudo journalctl -b -1 -k --no-pager
```

Dữ liệu này hữu ích với dấu hiệu thiết bị xuất hiện muộn, lỗi I/O hoặc các thông báo kernel khác đã được lưu. `dmesg` trên máy hiện tại chủ yếu là bộ đệm thông báo kernel của lần đang chạy, không thay thế truy vấn journal cho boot trước.

Nếu lỗi xảy ra trước khi journal có thể tiếp nhận hoặc lưu dữ liệu, cần bằng chứng từ console, hypervisor, firmware hoặc cơ chế chẩn đoán khác. Không kỳ vọng mọi giai đoạn có cùng nguồn nhật ký.

### 4.4. Đọc đúng unit của boot trước

Sau khi xác định tên unit có thật trong dữ liệu, ví dụ:

```bash
sudo journalctl -b -1 -u systemd-networkd-wait-online.service --no-pager
```

Tên trên là ví dụ cho hệ thống dùng unit đó. Máy dùng cơ chế mạng khác có thể có một unit wait-online khác hoặc không có nó. Không kết luận lỗi mạng chỉ vì ví dụ không trả bản ghi trên máy bạn.

`systemctl status` cho biết trạng thái hiện tại cùng phần nhật ký liên quan mà công cụ hiển thị, không phải một bộ phát lại trạng thái của boot trước. Khi cần lịch sử, giữ điều kiện `-b` trong truy vấn journal.

## 5. Dùng boot ID để cố định phạm vi điều tra

Từ danh sách boot, chọn boot ID đúng với sự kiện cần xem. Một mẫu lệnh là:

```text
sudo journalctl -b BOOT_ID -o short-monotonic
```

`BOOT_ID` là chỗ điền định danh đã đọc, không nhập nguyên chữ đó. Dùng định danh giúp bạn và người hỗ trợ thảo luận cùng một lần khởi động kể cả sau khi máy reboot thêm.

Trong hồ sơ, ghi cả boot ID, thời gian và triệu chứng. Những thông tin đó hữu ích hơn một tệp có tên chung như “log hôm trước”, nhất là khi đồng hồ từng sai hoặc máy reboot nhiều lần trong ngày.

Nếu đọc journal được sao chép từ máy khác, phải xác định nguồn và máy mà dữ liệu thuộc về. Số thứ tự tương đối được hiểu trong tập dữ liệu đang đọc, không tự đại diện lần boot hiện tại của máy đang chạy lệnh.

## 6. Chọn kiểu thời gian phù hợp

### Thời gian lịch

Các kiểu hiển thị theo ngày, giờ và múi giờ giúp đối chiếu với báo cáo người dùng, hệ thống giám sát và sự kiện bên ngoài. Nhưng đồng hồ có thể được hiệu chỉnh sau khi mạng hoặc đồng bộ thời gian hoạt động.

Nếu nhận xét “mất 90 giây” chỉ dựa vào hai thời điểm lịch, hãy kiểm tra xem đồng hồ có thay đổi giữa chúng không. Một bước nhảy của đồng hồ không phải thời gian chờ thật.

### Thời gian monotonic trong một boot

Có thể xem thời gian tương đối bằng:

```bash
sudo journalctl -b -1 -o short-monotonic
```

Kiểu này hữu ích khi so các mốc trong cùng boot mà không dựa chủ yếu vào việc đồng hồ lịch đã được đặt đúng chưa. Không ghép trực tiếp giá trị tương đối từ hai boot thành một trục thời gian chung.

Ví dụ giả định:

```text
[    3.000000] Bắt đầu chờ điều kiện X
[   33.000000] Kết thúc chờ điều kiện X
```

Khoảng giữa hai bản ghi là khoảng 30 giây. Tuy nhiên, cần biết nội dung thực của sự kiện trước khi kết luận X đã chặn toàn bộ quá trình boot: những unit khác có thể đang chạy song song trong cùng khoảng đó.

## 7. Phân tích thời gian của lần boot hiện tại

Trên máy systemd có số liệu tương ứng:

```bash
systemd-analyze time
systemd-analyze blame
systemd-analyze critical-chain
```

Những lệnh này truy vấn dữ liệu timing của system manager đang quan sát. Chúng không tự đọc boot trước chỉ vì trước đó bạn vừa chạy `journalctl -b -1`. Đừng dùng thời gian của lần hiện tại để khẳng định lần trước cũng đã chậm ở đúng unit đó.

### 7.1. time: chia các giai đoạn được công cụ đo

`systemd-analyze time` có thể hiển thị thời gian ở firmware, loader, kernel, initrd và userspace tùy dữ liệu mà môi trường cung cấp. Một số trường có thể vắng mặt; thời gian đó cũng không định nghĩa sẵn sàng của mọi ứng dụng. [Tài liệu systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

Nếu phần lớn chậm nằm trước kernel, đọc danh sách service Linux rồi tắt một service có thể không tác động đến khoảng đó. Nếu chậm ở initrd, cần xem storage, mở khóa hoặc các điều kiện sớm thay vì tập trung ngay vào một ứng dụng khởi chạy sau đăng nhập.

### 7.2. blame: xếp hạng thời gian khởi tạo, chưa phải bản kết tội

`blame` giúp phát hiện ứng viên cần khảo sát. Nhưng một unit có thể lâu vì chờ phụ thuộc, và cách đo còn phụ thuộc kiểu service hoặc trạng thái mà unit đi qua.

Không cộng toàn bộ danh sách thành thời gian boot. Không vô hiệu hóa unit đầu bảng khi chưa biết chức năng và quan hệ của nó.

### 7.3. critical-chain: đọc chuỗi liên quan đến mục tiêu

`critical-chain` giúp xem các mốc và quan hệ theo mô hình timing của công cụ. Nó vẫn có giới hạn với hoạt động song song, socket activation và những khoảng chờ không được phản ánh đầy đủ.

Kết hợp nó với journal và cấu hình. Nếu mục tiêu là ứng dụng sẵn sàng, cần kiểm tra thêm chính unit hoặc endpoint của ứng dụng, không chỉ target mặc định của hệ thống.

## 8. So sánh boot chậm và boot bình thường

Một cách làm có thể lặp lại:

1. Chọn hai boot có bối cảnh gần nhau và ghi boot ID.
2. Ghi kernel, thay đổi gói hoặc cấu hình giữa hai lần nếu đã biết.
3. Tìm những mốc giống nhau trong journal: bắt đầu unit, chờ thiết bị, đạt target hoặc ứng dụng báo sẵn sàng.
4. Đọc thời gian tương đối và phạm vi giữa các mốc.
5. Kiểm tra những điều kiện bên ngoài như mạng, storage hoặc tải của host máy ảo.
6. Đặt giả thuyết có thể kiểm tra, rồi mới chọn thay đổi.

Với boot trước, có thể tìm các bản ghi tóm tắt thời gian do systemd ghi nếu chúng có trong dữ liệu. Nếu không có số liệu phù hợp, ghi rõ chưa thể dựng lại đầy đủ thời gian bằng công cụ hiện tại. Không tự bịa một bảng timing từ `blame` của lần khác.

Việc kernel thay đổi cùng thời điểm boot chậm là một mối liên hệ cần kiểm tra, không phải bằng chứng duy nhất cho lỗi kernel. Cùng một lần cập nhật có thể thay thư viện, driver, cấu hình hoặc tác vụ tự động khác.

## 9. Các nhóm nguyên nhân và bằng chứng cần tìm

| Giai đoạn hoặc dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng thích hợp |
|---|---|---|
| Lâu trước khi tới kernel | Firmware dò thiết bị, chọn boot hoặc chờ thiết bị ngoài | Console, cấu hình firmware và dữ liệu timing nếu có |
| Chờ trong initramfs | Thiết bị root, mở khóa, LVM, RAID hoặc driver | Thông báo sớm, journal initrd nếu được chuyển tiếp, cấu hình storage |
| Chờ mount một UUID | Đích lưu trữ thiếu hoặc cấu hình không còn đúng | Unit mount/device, fstab, danh sách thiết bị và định danh |
| Wait-online tiêu tốn thời gian | Điều kiện “mạng sẵn sàng” chưa được đáp ứng | Backend mạng, cấu hình giao diện và nhật ký unit |
| Một service khởi tạo lâu | Phụ thuộc, dữ liệu, tài nguyên hoặc dịch vụ ngoài chậm | Journal của service, cấu hình và phép kiểm tra chức năng |
| Chỉ máy ảo chậm khi host bận | Tranh chấp CPU, RAM hoặc I/O | Quan sát host cùng thời điểm, cấu hình và tải guest |
| Chỉ lần boot đầu lâu | Khởi tạo một lần hoặc quá trình triển khai chưa xong | Nhật ký tác vụ khởi tạo và các lần boot đối chiếu |

Không giả định timeout luôn là lỗi của chính unit đang đợi. Một mount đợi device có thể do UUID sai trong cấu hình; một ứng dụng đợi mạng có thể đang bị DNS hoặc đích từ xa làm chậm.

### Trường hợp wait-online

`network-online.target` là điểm phối hợp khi những thành phần khác cần điều kiện mạng được hệ thống xem là sẵn sàng. Ý nghĩa cụ thể do dịch vụ quản lý mạng và cấu hình liên quan quyết định; nó không phải bảo đảm Internet hoặc mọi tên DNS đều hoạt động. [Các target mạng của systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.special.html).

Nếu unit wait-online lâu, kiểm tra máy có đang chờ một giao diện không được dùng, DHCP không phản hồi hoặc cấu hình khác mục tiêu hay không. Việc tắt wait-online có thể làm số đo ngắn hơn nhưng khiến dịch vụ phụ thuộc khởi động trong điều kiện không phù hợp.

Nếu thay đổi thật sự cần ở Netplan, hãy sửa theo thiết kế mạng của máy và xác nhận đường truy cập sau đó. Bài này không yêu cầu vô hiệu hóa một unit hoặc giảm timeout chỉ để xóa triệu chứng.

## 10. Khi boot trước không có trong journal

### 10.1. Đọc điều kiện lưu giữ

```bash
sudo journalctl --disk-usage
systemd-analyze cat-config systemd/journald.conf
```

Lệnh đầu mô tả dung lượng journal đang sử dụng trong phạm vi công cụ đọc. Lệnh thứ hai, nếu phiên bản hỗ trợ, giúp đọc cấu hình hợp nhất cùng các phần bổ sung. Đối chiếu với `man journald.conf` của máy trước khi suy một giá trị mặc định cho mọi Ubuntu.

Các chế độ `Storage` gồm lưu trong bộ nhớ, lưu bền vững, tự chọn theo điều kiện hoặc không lưu. Đường `/run/log/journal` thuộc dữ liệu runtime; `/var/log/journal` phục vụ lưu trên đĩa trong cấu hình tương ứng. Các giới hạn dung lượng và thời gian giữ cũng ảnh hưởng lịch sử. [Tài liệu journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html).

Sự tồn tại của một thư mục chưa đủ chứng minh mọi bản ghi boot đã được giữ. Cần đọc cấu hình, quyền, tình trạng ghi đĩa và tập dữ liệu thật trong `--list-boots`.

### 10.2. Chuẩn bị lưu bền vững cho lần quan sát sau

Nếu máy lab chưa lưu và bạn có mục tiêu giữ lịch sử, có thể cấu hình một drop-in trong môi trường systemd phù hợp. Trước hết kiểm tra các tệp và chính sách đã có để không tạo nhiều nơi đặt giá trị mâu thuẫn.

Ví dụ tạo nơi cấu hình khi chưa có:

```bash
sudo mkdir -p /etc/systemd/journald.conf.d
sudoedit /etc/systemd/journald.conf.d/60-lab-persistent.conf
```

Nội dung mẫu:

```ini
[Journal]
Storage=persistent
SystemMaxUse=200M
```

`200M` là giới hạn mẫu cho một lab nhỏ, không phải chính sách chung cho máy chủ. Nó có thể không đủ để giữ nhiều boot nếu máy ghi nhật ký dày. Chọn theo dung lượng, tốc độ ghi và mục tiêu lưu giữ; kiểm tra những giới hạn khác có thể cùng áp dụng.

Khi đã sẵn sàng áp dụng và không có thay đổi ghi nhật ký khác đang cần phối hợp:

```bash
sudo systemctl restart systemd-journald.service
sudo journalctl --flush
```

Đọc kết quả và trạng thái dịch vụ. Sau một lần reboot có kế hoạch, dùng `--list-boots` để xác nhận đã có dữ liệu của cả lần trước và hiện tại.

Bật lưu bền vững hôm nay không thể phục hồi những bản ghi đã mất ở lần boot hôm qua. Nếu chưa có lịch sử, kết luận đúng là cần thu thập dữ liệu cho lần quan sát tiếp theo.

Bài không yêu cầu vacuum hoặc xóa nhật ký. Dọn lịch sử trong khi đang điều tra có thể làm mất bằng chứng cần đối chiếu.

## 11. Từ giả thuyết tới thay đổi có thể đánh giá

Một giả thuyết tốt phải nêu được cơ chế và bằng chứng, ví dụ:

> Boot chậm khoảng 30 giây trong userspace vì unit chờ mạng chưa đạt điều kiện. Nhật ký của boot ID đã chọn cho thấy khoảng chờ; cấu hình có giao diện mà lab không sử dụng. Cần kiểm tra vai trò giao diện và những dịch vụ phụ thuộc trước khi điều chỉnh.

Phát biểu này cụ thể hơn “mạng làm máy chậm”. Nó cũng phân biệt điều đã quan sát với điều cần xác minh.

Khi quyết định sửa, chỉ thay phạm vi đã xác định, giữ đường console và cách trở lại cấu hình trước. Sau đó đo lại theo cùng mốc sẵn sàng và kiểm tra chức năng. Một thời gian ngắn hơn đi kèm mất mount hoặc dịch vụ không còn là kết quả đạt yêu cầu.

Không cần reboot nhiều lần nếu bằng chứng hiện tại đã đủ chỉ ra vấn đề cấu hình có thể kiểm tra độc lập. Nếu cần so sánh nhiều boot, ghi rõ điều kiện và không coi một lần nhanh bất thường là bằng chứng mọi trường hợp đã được giải quyết.

## 12. Tình huống luyện tập với dữ liệu giả định

### Đề bài

Hai lần boot độc lập của cùng một máy lab được so theo mốc trong journal. Giả định đồng hồ tương đối và các mốc được ghi chính xác cho bài tập:

| Mốc userspace | Boot A | Boot B |
|---|---:|---:|
| Bắt đầu chờ điều kiện mạng | 2 giây | 2 giây |
| Kết thúc chờ điều kiện mạng | 32 giây | 5 giây |
| Ứng dụng báo sẵn sàng | 36 giây | 9 giây |

Ở cả hai boot, ứng dụng được cấu hình cần điều kiện mạng liên quan. Chưa có dữ liệu về firmware, kernel hoặc việc ứng dụng thật sự truy cập một đích từ xa.

Hãy trả lời:

1. Khoảng chờ mạng trong từng boot là bao nhiêu?
2. Mốc ứng dụng sẵn sàng chênh nhau bao nhiêu?
3. Có thể từ bảng này kết luận tổng thời gian từ lúc bật nguồn của Boot A là 36 giây không?
4. Có đủ cơ sở tắt unit chờ mạng không?
5. Cần thêm bằng chứng nào để tìm nguyên nhân khoảng chờ?

### Tự đối chiếu

1. Boot A: `32 - 2 = 30 giây`; Boot B: `5 - 2 = 3 giây`.
2. `36 - 9 = 27 giây`. Chênh lệch khoảng chờ cũng là `30 - 3 = 27 giây`, cho thấy một quan hệ cần kiểm tra trong mô hình đã cho.
3. Không. Bảng chỉ mô tả các mốc userspace của bài tập và thiếu những giai đoạn trước đó.
4. Chưa. Đề cho ứng dụng cần điều kiện mạng; phải hiểu phụ thuộc và yêu cầu thực tế. Mục tiêu là tìm vì sao điều kiện đến muộn, không chỉ bỏ việc chờ.
5. Đọc nhật ký backend mạng, giao diện cần chờ, phản hồi DHCP hoặc điều kiện tương ứng, cùng các thay đổi cấu hình và môi trường giữa hai boot. Kiểm tra ứng dụng bằng chức năng thật nếu đó là tiêu chí hoàn thành.

## 13. Hồ sơ điều tra cần lưu

| Nội dung | Kết quả |
|---|---|
| Mô tả chậm | Mốc bắt đầu và mốc sẵn sàng rõ ràng |
| Máy và môi trường | Bản Ubuntu, kernel, máy thật hoặc máy ảo |
| Boot cần điều tra | Boot ID, thời điểm và triệu chứng |
| Nguồn nhật ký | Phạm vi và giới hạn lưu giữ |
| Giai đoạn nghi ngờ | Firmware, kernel, initrd, userspace hoặc ứng dụng |
| Bằng chứng chính | Những mốc và unit liên quan |
| Giả thuyết | Cơ chế có thể giải thích bằng chứng |
| Điều chưa xác minh | ... |
| Thay đổi và cách phục hồi, nếu có | ... |
| Kết quả xác nhận | Cùng mốc đo và chức năng cần thiết |

Nhật ký boot trước giúp giữ bối cảnh của sự cố; timing của lần hiện tại giúp quan sát thêm hệ thống đang chạy. Dùng hai loại dữ liệu đúng phạm vi sẽ giúp bạn tìm nguyên nhân khởi động chậm mà vẫn giữ các điều kiện vận hành cần thiết của Ubuntu.