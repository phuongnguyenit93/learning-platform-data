# Đo thời gian khởi động bằng systemd-analyze

Một dòng đứng đầu danh sách dịch vụ khởi động lâu chưa chắc là nguyên nhân khiến người dùng phải chờ. systemd khởi động nhiều unit song song; một dịch vụ còn có thể chờ tài nguyên khác hoặc được đánh dấu started trước khi ứng dụng thực sự sẵn sàng. Muốn tối ưu đúng, cần đo các giai đoạn, đọc quan hệ phụ thuộc và đối chiếu log.

Bài học thuộc chương Khởi động hệ thống của module OPERATING_SYSTEM_LINUX, sử dụng Ubuntu có systemd làm môi trường thực hành. Các bước chính chỉ thu thập thông tin và tạo báo cáo cục bộ. Không tắt dịch vụ hoặc sửa cấu hình chỉ để làm số đo nhỏ hơn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc tổng thời gian khởi động và các giai đoạn do hệ thống cung cấp.
- Dùng `blame`, `critical-chain` và `plot` để đặt giả thuyết về độ trễ.
- Giải thích vì sao không cộng thời gian của mọi unit thành thời gian boot.
- Kết hợp số liệu systemd với journal của đúng lần khởi động.
- Lập phép so sánh trước/sau có điều kiện đo nhất quán và tiêu chí chức năng.

## 1. Trước tiên phải định nghĩa “khởi động xong”

Những mốc sau không nhất thiết trùng nhau:

| Mốc | Ý nghĩa đối với người quan sát |
| --- | --- |
| Firmware hoàn thành | Firmware đã giao việc cho thành phần boot tiếp theo |
| Kernel bắt đầu userspace | Đã qua phần khởi tạo nhân theo số liệu được ghi nhận |
| Đạt target systemd | Đến điểm đồng bộ mà trình quản lý hệ thống ghi nhận |
| Hiện màn hình đăng nhập | Người dùng có thể bắt đầu đăng nhập đồ họa |
| Vào desktop và thao tác được | Phiên người dùng và ứng dụng cần thiết đã sẵn sàng |
| Dịch vụ nghiệp vụ sẵn sàng | Có thể hoàn thành một yêu cầu ứng dụng thực tế |

`multi-user.target` và `graphical.target` là các điểm tổ chức trạng thái hệ thống với mục đích khác nhau. Đạt một target không tự khẳng định mọi công việc ứng dụng về sau đã hoàn tất. [Tài liệu systemd.special](https://www.freedesktop.org/software/systemd/man/latest/systemd.special.html).

Trước khi đo, ghi mục tiêu cụ thể, ví dụ “từ khi bắt đầu boot tới khi SSH đăng nhập được” hoặc “tới khi ứng dụng trả lời kiểm tra sức khỏe”. Số liệu của systemd là bằng chứng cho một phần luồng đó; nếu mục tiêu nằm ngoài phần được đo, cần bổ sung phép đo tương ứng.

Ví dụ, máy hiện màn hình đăng nhập sớm nhưng mất thêm thời gian sau nhập mật khẩu có thể cần khảo sát phiên người dùng, không chỉ target của system manager.

## 2. Nhận diện môi trường và lần boot

Trong Ubuntu:

```bash
hostname
cat /etc/os-release
uname -r
systemd-analyze --version
ps -p 1 -o comm=
cat /proc/sys/kernel/random/boot_id
```

Kiểm tra môi trường có systemd làm trình quản lý hệ thống theo luồng bài học. Nếu đang ở container, chroot hoặc một môi trường không có systemd PID 1, các lệnh có thể không trả lời được câu hỏi về toàn bộ máy.

Boot ID giúp liên kết các báo cáo với một lần khởi động. Không ghép `blame` vừa thu của hôm nay với log của một lần boot khác rồi xem chúng là cùng sự kiện.

Trong VM, ghi số vCPU, RAM, loại lưu trữ và tải host. Hai lần đo khi host đang rảnh và khi host đang sao chép dữ liệu lớn có thể khác nhau dù cấu hình guest không đổi.

Thu số liệu sớm sau khi hệ đạt trạng thái cần đo, trước khi chủ động restart dịch vụ. Một số dữ liệu thời gian unit có thể phản ánh chu kỳ activation gần nhất thay vì lần activation đầu trong boot.

## 3. Đọc tổng quan với `time`

```bash
systemd-analyze time
```

Ví dụ minh họa:

```text
Startup finished in 3.000s (kernel) + 12.000s (userspace) = 15.000s
multi-user.target reached after 12.000s in userspace.
```

Đây là số giả định để luyện đọc, không phải kết quả mà máy Ubuntu của bạn phải có.

Trong ví dụ, 12 giây của target được diễn đạt trong phạm vi userspace. Không cộng nó một lần nữa vào tổng 15 giây, vì các con số không phải ba công việc độc lập.

Một số máy còn báo firmware, loader hoặc initrd; máy khác không có các trường đó. Chỉ so sánh những giai đoạn thực sự được cung cấp và ghi rõ phần không quan sát được. Không thấy thời gian firmware không chứng minh firmware mất 0 giây.

Các phép đo không bảo đảm ứng dụng đã khởi tạo xong hoặc ổ đĩa đã hết hoạt động nền. [Mô tả lệnh time của systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

### Nếu báo quá trình boot chưa hoàn thành

Đọc thông báo và xem các job còn hoạt động:

```bash
systemctl list-jobs
systemctl --failed
```

Đây là truy vấn, không yêu cầu dừng các job đang chạy. Nếu có một lần chờ dài, giữ log để xác định nó đang đợi điều kiện nào. Chạy lại phép đo sau khi điều kiện đã kết thúc hoặc ghi rằng lần boot chưa đạt mốc mong muốn.

Không dùng `reset-failed` để làm đẹp kết quả trước khi thu chứng cứ. Việc xóa dấu vết failed cũng không xử lý nguyên nhân ban đầu.

## 4. `blame`: tìm nơi cần xem, chưa kết luận thủ phạm

```bash
systemd-analyze blame
```

Lệnh sắp các unit theo thời gian khởi tạo được ghi nhận. Nó đo thời gian ở trạng thái activating và không thể mô tả mọi thời gian chờ hoặc mọi kiểu unit. Đừng dùng danh sách này như tổng các độ trễ nối tiếp. [Mô tả blame](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

Một phép minh họa song song:

```text
Giây userspace:  0    2    4    6    8   10   12
Unit A:         [--------- 8 s --------]
Unit B:         [---- 4 s ----]
Unit C:                    [---- 4 s ----]
```

Nếu A và B bắt đầu cùng lúc, tổng thời lượng activation của chúng không bằng thời gian đồng hồ đã trôi qua. Tương tự, việc giảm một unit nằm ngoài đường quyết định target có thể không làm target đạt sớm hơn.

### Kiểu service ảnh hưởng cách hiểu “started”

Một service `Type=simple` được systemd xem là đã bắt đầu rất sớm sau khi tạo tiến trình. Ứng dụng bên trong vẫn có thể cần thêm thời gian để kết nối cơ sở dữ liệu hoặc nạp dữ liệu.

`Type=notify` có cơ chế để ứng dụng thông báo đã sẵn sàng, còn `Type=oneshot` có hành vi hoàn thành khác. Vì vậy, không so số activation của mọi kiểu service như cùng một phép đo readiness. [Tài liệu systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

### Ba câu hỏi khi thấy một unit lâu

1. Unit đang làm việc hay đang chờ điều kiện khác?
2. Có thực sự chặn mốc người dùng quan tâm không?
3. Có log nào giải thích khoảng chờ và kết quả cuối cùng không?

Một thiết bị chậm xuất hiện, một mount timeout và một ứng dụng tự báo sẵn sàng chậm là ba vấn đề khác nhau, dù đều có thể làm trải nghiệm khởi động chậm.

## 5. `critical-chain`: đọc chuỗi thời gian có quan hệ

```bash
systemd-analyze critical-chain
```

Có thể nhắm một mốc cụ thể:

```bash
systemd-analyze critical-chain multi-user.target
```

Nếu muốn phân tích target mặc định của chính máy:

```bash
systemctl get-default
```

Sau đó truyền tên vừa thấy vào lệnh `critical-chain`, thay vì giả định mọi máy đều dùng `graphical.target`.

Một cây giả định:

```text
multi-user.target @12.000s
└─lab-app.service @8.000s +4.000s
  └─network-online.target @8.000s
    └─lab-wait.service @2.000s +6.000s
```

Tên `lab-app` và `lab-wait` chỉ dùng minh họa, không phải unit có sẵn cần cài.

Ký hiệu `@` biểu diễn mốc thời gian trong trục được báo, còn `+` biểu diễn thời lượng activation. Cây là gợi ý cần đối chiếu vì cơ chế kích hoạt và song song có thể làm cách đọc đơn giản trở nên sai. [Mô tả critical-chain](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

Trong ví dụ, `lab-app` bắt đầu ở giây 8 và cần 4 giây tới trạng thái được xem là khởi động xong. `lab-wait` bắt đầu ở giây 2, activation 6 giây và hoàn tất ở giây 8. Một unit khác activation 9 giây nhưng không chặn mốc này chưa chắc là nơi sửa để target đạt sớm hơn.

### Cây không phải toàn bộ đồ thị phụ thuộc

Một unit có thể có nhiều phụ thuộc và đường kích hoạt. Muốn xem cấu hình thực tế, dùng truy vấn của systemctl:

```bash
systemctl cat network-online.target
systemctl list-dependencies network-online.target
```

Đối với unit cụ thể đã chọn từ kết quả máy, xem các thuộc tính cần thiết:

```bash
read -r -p 'Ten unit can khao sat: ' boot_unit
systemctl show "$boot_unit" -p Type -p After -p Before -p Wants -p Requires
```

`After=` mô tả thứ tự, còn `Wants=` và `Requires=` mô tả quan hệ kéo theo với các mức điều kiện khác nhau. Không đọc “After X” thành “tự động khởi chạy X” trong mọi trường hợp. [Tài liệu quan hệ systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html).

Các truy vấn chỉ giúp giải thích; chúng không yêu cầu sửa phụ thuộc trong bài đo này.

## 6. `plot`: xem các công việc chồng lấp theo thời gian

SVG cho phép nhìn trực quan các unit được khởi tạo và các khoảng thời gian chồng nhau:

```bash
systemd-analyze plot > boot.svg
```

Dấu `>` tạo hoặc ghi đè `boot.svg` trong thư mục hiện tại. Trong thực hành bên dưới sẽ dùng một thư mục báo cáo mới để không đè kết quả cũ.

Mở SVG bằng trình duyệt hoặc ứng dụng xem ảnh trên máy có giao diện. Với máy chủ không có GUI, lưu tệp và chuyển qua kênh được phép để xem; không cần cài cả desktop chỉ để đọc đồ thị.

Đọc chú giải trong SVG của đúng phiên bản công cụ. Tìm khoảng chờ trước mốc cần đạt và các thanh đang chạy song song, sau đó chọn unit để xem journal. Không suy nguyên nhân chỉ từ một thanh dài.

Đồ thị có thể dựa trên thời gian gần nhất của các unit đang được giữ trong manager; việc restart hoặc unit bị gỡ khỏi bộ nhớ có thể làm nó không còn mô tả đầy đủ lúc boot ban đầu. [Mô tả plot](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

## 7. Gắn số liệu với journal của đúng lần boot

Liệt kê các lần boot còn có trong journal:

```bash
journalctl --list-boots
```

Xem unit của lần hiện tại, dùng `boot_unit` đã chọn ở phần trước hoặc thay bằng tên thực tế:

```bash
sudo journalctl -b -u "$boot_unit" -o short-monotonic --no-pager
```

`-b` giới hạn lần boot hiện tại; `-u` lọc unit; `short-monotonic` hiển thị dấu thời gian monotonic thay cho giờ lịch. Điều này giúp đọc khoảng giữa sự kiện mà không nhầm do đồng hồ hệ thống được đồng bộ lại. [Hướng dẫn journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Giữ cùng Boot ID khi đối chiếu báo cáo. Các mốc trong từng loại đầu ra có phạm vi diễn đạt riêng; xem vị trí bắt đầu userspace và các sự kiện thực tế thay vì ghép mọi số `@` với log như thể chúng luôn có cùng điểm 0.

Có thể xem log kernel của lần hiện tại:

```bash
sudo journalctl -k -b -o short-monotonic --no-pager
```

Tìm sự kiện bắt đầu, thông báo chờ, retry, timeout và kết quả hoàn thành. Một khoảng trống log chưa tự chứng minh CPU đang bận; có thể không có thông báo được ghi trong thời gian đó.

### So sánh với lần boot trước

Nếu journal còn lưu lần trước:

```bash
sudo journalctl -b -1 -u "$boot_unit" -o short-monotonic --no-pager
```

Nếu báo không có dữ liệu, ghi giới hạn lưu trữ của journal. `systemd-analyze` không tự trở thành kho báo cáo hiệu năng đầy đủ cho mọi lần boot trước; muốn so sánh cần thu các báo cáo riêng tại từng lần đo.

## 8. Ví dụ điều tra chờ mạng

Nếu `systemd-networkd-wait-online.service` hoặc `NetworkManager-wait-online.service` xuất hiện lâu, trước tiên xác định trình quản lý mạng thực tế và dịch vụ nào cần `network-online.target`.

`network-online.target` là điểm đồng bộ lúc boot, với ý nghĩa online phụ thuộc cấu hình và trình quản lý mạng. Nó không phải phép giám sát liên tục hoặc bảo đảm mọi máy chủ trên Internet đều truy cập được. [Giải thích network-online của systemd](https://systemd.io/NETWORK_ONLINE/).

Trên Ubuntu có thể khảo sát:

```bash
ip -brief address
ip route
systemctl status systemd-networkd.service NetworkManager.service --no-pager
```

Không cần cả hai trình quản lý cùng hoạt động. Trong VM, xem cáp ảo, DHCP và card có còn tồn tại theo cấu hình Netplan không. Một card không dùng nhưng bị coi là bắt buộc có thể cần điều chỉnh thiết kế mạng; cần bằng chứng cụ thể trước khi sửa.

Không tắt wait-online chỉ để xóa dòng đứng đầu `blame`. Một mount từ xa hoặc ứng dụng thực sự cần mạng có thể bị chạy quá sớm sau thay đổi đó. Giải pháp hợp lý phải giữ được điều kiện của các dịch vụ phụ thuộc và được kiểm tra sau reboot.

## 9. Thực hành tạo bộ báo cáo cho một lần boot

### Chuẩn bị thư mục mới

Trong Bash của Ubuntu lab:

```bash
boot_report=$(mktemp -d "$HOME/boot-study.XXXXXX")
printf 'Thu muc bao cao: %s\n' "$boot_report"
```

Nếu lệnh tạo thư mục báo lỗi hoặc không có đường dẫn hợp lệ, dừng phần ghi báo cáo. Thư mục mới giữ các lần đo tách biệt; biến trong shell không tự còn sau reboot nên ghi đường dẫn ra hồ sơ.

### Thu báo cáo ngay sau boot

```bash
cat /proc/sys/kernel/random/boot_id > "$boot_report/boot-id.txt"
cat /etc/os-release > "$boot_report/os-release.txt"
uname -r > "$boot_report/kernel.txt"
systemd-analyze --version > "$boot_report/systemd-version.txt"
systemd-analyze time > "$boot_report/time.txt"
systemd-analyze blame > "$boot_report/blame.txt"
systemd-analyze critical-chain > "$boot_report/critical-chain.txt"
systemd-analyze plot > "$boot_report/boot.svg"
```

Đọc lỗi trên terminal. Nếu một lệnh thất bại, tệp chuyển hướng có thể vẫn được tạo nhưng rỗng hoặc chưa có dữ liệu hợp lệ. Không coi việc xuất hiện tên tệp là xác nhận thu thành công.

Kiểm tra:

```bash
ls -lh -- "$boot_report"
cat -- "$boot_report/time.txt"
cat -- "$boot_report/critical-chain.txt"
```

Mở SVG và xác nhận nội dung hiển thị được. Chọn một unit đáng khảo sát từ chính máy, ghi lý do chọn và thu journal của unit đó vào báo cáo nếu cần. Dữ liệu log có thể chứa thông tin hệ thống hoặc ứng dụng; kiểm tra nội dung trước khi chia sẻ.

### Ghi điều kiện phép đo

| Trường | Nội dung |
| --- | --- |
| Mục tiêu sẵn sàng | Target, SSH hoặc phép thử ứng dụng cụ thể |
| Loại khởi động | Reboot, bật từ tắt hoàn toàn hoặc tình huống khác |
| Tương tác người dùng | Có thời gian chờ nhập passphrase hoặc menu không? |
| Cấu hình | Kernel, CPU/RAM, đĩa, card mạng liên quan |
| Tác vụ nền | Cập nhật, kiểm tra đĩa, tải host hoặc đồng bộ dữ liệu |
| Kết quả | Tổng được báo, giai đoạn chính, mốc chức năng |
| Bất thường | Unit failed, mạng thiếu, dữ liệu còn chưa thu được |

Không so trực tiếp một lần bật máy từ tắt hoàn toàn với một lần resume VM từ Saved State rồi coi chúng là cùng phép đo.

## 10. So sánh trước và sau một thay đổi

### Lập giả thuyết trước

Ví dụ: “guest đang đợi một card lab không còn được gắn; log xác nhận timeout và chuỗi phụ thuộc nằm trên đường tới target cần đo”. Đây mới là điểm bắt đầu để đánh giá cấu hình mạng, chưa phải kết luận mọi máy chờ mạng đều có cùng nguyên nhân.

Một thay đổi đánh giá được cần ghi:

1. Dữ kiện hỗ trợ giả thuyết.
2. Tệp hoặc tham số sẽ sửa, phạm vi và bản sao phục hồi.
3. Mốc thời gian cần cải thiện.
4. Chức năng phải tiếp tục hoạt động.
5. Điều kiện hoàn tác nếu kết quả không đạt.

Không thay nhiều thành phần độc lập cùng lúc vì sẽ khó biết bước nào tác động đến số đo.

### Đo lặp trong điều kiện so sánh được

Một lần boot đầu sau nâng cấp có thể có công việc không xuất hiện ở các lần sau. Ghi chú các lần đặc biệt và đo nhiều lần thông thường khi có lý do cần đánh giá biến động.

Ví dụ dữ liệu giả định cho cùng một mốc:

| Bộ đo | Các lần đo, giây | Trung vị |
| --- | --- | --- |
| Trước thay đổi | 10.8, 11.0, 10.9 | 10.9 s |
| Sau thay đổi | 8.1, 8.0, 8.2 | 8.1 s |

Mức giảm trung vị là `10.9 − 8.1 = 2.8 s`, tương đương khoảng `2.8 / 10.9 × 100 = 25.7%`. Đây là phép tính cho bộ dữ liệu minh họa, không bảo đảm một phương án cấu hình cụ thể sẽ tạo mức cải thiện đó.

Giữ cả số đo từng lần, không chỉ phần trăm. Nếu thời gian nhanh hơn nhưng một dịch vụ cần thiết không còn chạy, kết quả không đạt yêu cầu.

Không vô hiệu hóa cập nhật bảo mật hoặc tác vụ duy trì chỉ để lấy một ảnh chụp boot nhanh. Nếu có xung đột lịch vận hành, xem thiết kế lịch và nhu cầu duy trì thay vì bỏ chức năng. [Cơ chế cập nhật tự động Ubuntu](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

## 11. Tự luyện và tự đối chiếu

### Đề bài

Một máy có báo cáo giả định:

- `blame` cho thấy `cache-load.service` mất 9 giây, bắt đầu gần giây 1 và hoàn tất gần giây 10.
- Chuỗi tới target cần đo đi qua `wait-config.service`, từ giây 2 tới giây 8.
- Sau đó `lab-app.service` chạy từ giây 8 tới giây 12.
- Target đạt ở giây 12.

Hãy trả lời:

1. Có được cộng 9 + 6 + 4 để nói userspace mất 19 giây không?
2. Chỉ từ các số trên, bỏ `cache-load` có chắc làm target đạt ở giây 3 không?
3. Cần thu gì trước khi thay đổi `wait-config`?
4. Nếu app là `Type=simple`, mốc systemd đánh dấu started có chắc là lúc app phục vụ yêu cầu được không?

### Gợi ý tự đối chiếu

1. Không. Các hoạt động chồng lấp, nên tổng thời lượng unit không phải thời gian đồng hồ của toàn boot.
2. Không. Chuỗi tới target vẫn có phần chờ và app tới giây 12 theo dữ kiện. Cũng chưa biết chức năng cache có cần thiết không.
3. Cần cấu hình unit và phụ thuộc, log đúng boot, điều kiện nó đợi và yêu cầu chức năng của các unit phía sau.
4. Không. Phải có phép kiểm tra readiness phù hợp với ứng dụng; systemd có thể đánh dấu started trước khi ứng dụng hoàn thành khởi tạo.

Bài đạt yêu cầu khi có một bộ báo cáo đúng Boot ID, một mốc sẵn sàng được định nghĩa và một nhận xét có chứng cứ. systemd-analyze giúp khoanh vùng thời gian; log, quan hệ phụ thuộc và phép thử chức năng giúp quyết định thay đổi nào thực sự có ích cho máy Ubuntu.