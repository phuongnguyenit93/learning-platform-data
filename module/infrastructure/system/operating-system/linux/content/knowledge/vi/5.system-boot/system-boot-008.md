# Tắt máy, khởi động lại và lên lịch bảo trì bằng systemctl

Một lệnh reboot chỉ mất một dòng để nhập, nhưng ảnh hưởng tới mọi phiên và dịch vụ trên máy đích. Thực hiện có kiểm soát đòi hỏi xác định đúng máy, chờ các tác vụ ghi dữ liệu hoàn tất, chọn thời điểm, giữ đường truy cập sau boot và kiểm tra workload khi máy trở lại.

Bài học thuộc chương Khởi động hệ thống. Mục tiêu là dùng `systemctl` để tắt hoặc khởi động lại Ubuntu, đặt/xem/hủy một lịch một lần trên phiên bản có hỗ trợ và lập một kế hoạch bảo trì có bằng chứng trước–sau. Thực hành trên VM lab có console, không dùng máy đang phục vụ công việc để thử những lệnh làm gián đoạn.

## 1. Phân biệt những hành động có tên gần nhau

| Thao tác | Kết quả chính | Khi dùng |
| --- | --- | --- |
| Power off | Dừng hệ điều hành rồi yêu cầu tắt nguồn | Kết thúc hoạt động, thay phần cứng hoặc dừng VM |
| Reboot | Dừng hệ thống rồi khởi động lại | Áp dụng thay đổi cần boot lại hoặc thử quy trình phục hồi |
| Halt | Dừng thực thi hệ điều hành, không đồng nghĩa mọi nền tảng đã tắt nguồn | Trường hợp có mục tiêu kỹ thuật cụ thể |
| Restart service | Dừng/chạy lại một service | Chỉ cần thay tiến trình của dịch vụ đó |
| Reload service | Yêu cầu service đọc lại cấu hình nếu có hỗ trợ | Không thay toàn bộ OS hoặc kernel |
| Suspend/hibernate | Cơ chế ngủ hoặc lưu trạng thái theo điều kiện của máy | Không thay thao tác shutdown/reboot trong kế hoạch này |
| Soft reboot | Khởi động lại user space trong môi trường hỗ trợ, giữ kernel | Không dùng làm bằng chứng đã boot kernel mới |

`systemctl restart ssh.service` không reboot Ubuntu. `systemctl daemon-reload` chỉ yêu cầu manager đọc lại định nghĩa unit, không khởi động lại mọi service và không phải bước áp dụng kernel mới.

Trong bài này, dùng `poweroff` khi muốn tắt và `reboot` khi muốn boot lại thông thường. Không chọn `halt` chỉ vì nghĩ nó là tên khác chắc chắn tắt nguồn ở mọi công cụ. Các hành vi được mô tả trong [systemctl của systemd 255](https://www.freedesktop.org/software/systemd/man/255/systemctl.html).

## 2. Điều gì diễn ra khi shutdown có trật tự?

Khi nhận yêu cầu hợp lệ, systemd tổ chức dừng các unit theo quan hệ và chính sách của hệ thống. Dịch vụ có cơ hội xử lý dừng, các tiến trình được quản lý kết thúc và filesystem được xử lý trước bước tắt hoặc reboot.

Điều đó giúp giảm nguy cơ so với cắt điện, nhưng không làm mọi ứng dụng tự lưu đầy đủ trạng thái nghiệp vụ. Một job cần checkpoint, một database cần quy trình nhất quán hoặc một phiên soạn thảo còn dữ liệu chưa lưu vẫn phải được xử lý đúng lớp.

Các giới hạn dừng, service lỗi và thiết bị I/O có thể khiến shutdown mất thời gian. Khi thấy màn hình chờ một stop job, ghi lại unit và thời gian trước khi quyết định biện pháp tiếp theo. Không coi “chưa tắt ngay” là lý do mặc định cắt nguồn.

### Lệnh trả về khác thao tác đã hoàn tất

Lệnh poweroff/reboot có thể trả sau khi yêu cầu được đưa vào xử lý, không chờ toàn bộ máy tắt hoặc boot xong. Một phiên SSH ngắt cũng chưa chứng minh máy đã reboot thành công: nó có thể mất mạng, service SSH dừng hoặc host bị tắt mà không trở lại.

Vì vậy, kế hoạch phải có kiểm tra từ console/hypervisor và kiểm tra sau boot. Mã thoát của lệnh yêu cầu chỉ là một phần bằng chứng.

## 3. Xác định đúng phạm vi trước lệnh cuối

### 3.1. Máy trạm, guest và host không phải cùng hệ

Trong một cửa sổ terminal, lệnh có thể đang chạy:

- Trên máy trạm cục bộ.
- Trong phiên SSH của Ubuntu guest.
- Trong một container.
- Trong shell quản trị host ảo hóa.

`systemctl reboot` ở guest sẽ tác động hệ manager của guest phù hợp; lệnh ở host có thể làm mất tất cả VM cùng chạy trên host. Không xác định phạm vi chỉ bằng tên cửa sổ terminal.

Trước thao tác, đọc:

```bash
hostnamectl --static
whoami
printf '%s\n' "$SSH_CONNECTION"
ps -p 1 -o pid,comm,args
```

Đối chiếu hostname cùng mã VM/máy trong hồ sơ. Một hostname trùng hoặc bị tùy chỉnh chưa đủ nhận diện toàn hệ thống, nên cần thêm ngữ cảnh endpoint và console.

Không dùng lệnh reboot trong container như phép thử cho quy trình boot máy vật lý. Container thường dùng chung kernel với host và có cách xử lý manager riêng.

### 3.2. Có đường bật lại hoặc phục hồi không?

Với reboot từ xa, cần biết cách mở console, xử lý bootloader, mở khóa đĩa và khôi phục mạng/SSH nếu cần. Với poweroff, máy trạm không thể tiếp tục SSH vào một máy đã tắt; cần có hypervisor, nút nguồn hoặc cơ chế quản lý nguồn phù hợp để bật lại.

Một máy có mã hóa cần nhập passphrase ở boot có thể không trở lại dịch vụ nếu không có người hoặc cơ chế mở khóa được chuẩn bị. Kiểm tra điều đó trước khi chọn một giờ bảo trì không có ai truy cập console.

## 4. Chuẩn bị trước cửa sổ bảo trì

### Danh sách cần xác nhận

| Nội dung | Câu hỏi |
| --- | --- |
| Mục tiêu | Vì sao cần reboot/poweroff? Chỉ restart một service có đủ không? |
| Phạm vi | Máy nào và những dịch vụ/VM/phiên nào bị ảnh hưởng? |
| Dữ liệu | Tệp đã lưu, backup/checkpoint phù hợp và khả năng khôi phục ở đâu? |
| Tác vụ | Có giao dịch APT/dpkg/Snap, backup, build hoặc dữ liệu đang chuyển không? |
| Người sử dụng | Ai đang làm việc và kênh thông báo đã được xác định chưa? |
| Thời gian | Múi giờ, giờ bắt đầu và thời gian dự trù khôi phục có rõ không? |
| Truy cập | Console, endpoint và phương thức xác thực sau boot đã thử chưa? |
| Thành công | Kiểm thử nào chứng minh máy và workload đã trở lại? |

Danh sách này hỗ trợ công việc thật, không có nghĩa phải dừng mọi service bằng tay. Nhiều service có quy trình dừng đúng do systemd quản lý; chỉ thực hiện bước ứng dụng riêng khi tài liệu hoặc workload yêu cầu.

### Quan sát trạng thái hiện tại

```bash
who
loginctl list-sessions
systemctl list-jobs
systemctl --failed --no-pager
systemd-inhibit --list
```

Các lệnh cho những góc nhìn khác nhau. `who` hoặc `loginctl` không thể hiện đầy đủ mọi ứng dụng không có phiên đăng nhập, còn `list-jobs` là công việc của systemd, không phải danh sách mọi giao dịch package đang diễn ra.

Không thấy job trong systemd không chứng minh APT/dpkg đã hoàn tất. Cần xem terminal, trạng thái công cụ quản lý gói và log liên quan. Nếu có tác vụ hợp lệ đang giữ lock, chờ và kiểm tra theo quy trình; không xóa lock để chuẩn bị reboot nhanh hơn.

## 5. Inhibitor: hiểu lý do bị chặn trước khi ghi đè

Ứng dụng có thể giữ inhibitor lock để yêu cầu chặn hoặc trì hoãn shutdown/sleep khi đang làm công việc không nên bị gián đoạn. Ví dụ ghi media hoặc một tác vụ có giai đoạn cần hoàn tất.

```bash
systemd-inhibit --list
```

Đọc tên chương trình, người dùng, loại hoạt động và lý do nếu có. [Tài liệu systemd-inhibit](https://www.freedesktop.org/software/systemd/man/latest/systemd-inhibit.html) phân biệt những chế độ chặn và trì hoãn.

Nếu lệnh reboot báo bị chặn, xác định lock thuộc chương trình nào và công việc đã kết thúc chưa. Một inhibitor đã cũ cần điều tra khác với một giao dịch đang ghi dữ liệu thật.

Không mặc định rằng mọi đường gọi có quyền root đều tôn trọng hoặc bỏ qua inhibitor giống nhau: cách kiểm tra phụ thuộc phiên bản, chế độ tương tác và cơ chế gọi. `sudo` không thay cho việc xem xét người dùng và dữ liệu đang hoạt động.

Các tùy chọn bỏ inhibitor như `-i`/`--check-inhibitors=no` và các mức `--force` không phải bước thường quy của lab. Nếu phải dùng biện pháp cưỡng bức trong một sự cố thực tế, đó là quyết định phục hồi có bằng chứng và chấp nhận tác động, không phải cách sửa chung cho mọi thông báo từ chối.

## 6. Tắt hoặc khởi động lại ngay bằng systemctl

Chỉ thực hiện các lệnh sau trên đúng VM lab sau khi đã lưu công việc và hoàn tất bước chuẩn bị.

### Tắt nguồn có trật tự

```bash
sudo systemctl poweroff
```

Quan sát VM chuyển về trạng thái powered off/stopped theo hypervisor. Một cửa sổ console đóng không tự chứng minh guest đã tắt. Không chọn “Power Off” cưỡng bức của hypervisor thay cho lệnh shutdown guest khi hệ còn hoạt động bình thường.

Để dùng VM lại, bật từ hypervisor. Không lập một ca poweroff từ xa khi không có đường bật lại và rồi mong SSH tự khởi động máy.

### Reboot có trật tự

```bash
sudo systemctl reboot
```

Phiên SSH sẽ kết thúc khi quá trình dừng mạng/dịch vụ diễn ra. Đợi theo thời gian boot dự kiến và theo dõi console nếu có. Sau đó tạo phiên SSH mới tới endpoint đã ghi, xác minh đúng danh tính trước khi làm tiếp.

### Không cần isolate các target shutdown

Systemd có `poweroff.target`, `reboot.target` cùng các unit liên quan, nhưng người dùng thông thường nên dùng verb `poweroff` hoặc `reboot` được thiết kế cho thao tác này. Không biến bài học target thành lệnh `isolate` tùy ý vào các target shutdown.

## 7. Kiểm tra phiên bản trước khi đặt lịch bằng systemctl

Tùy chọn `--when=` có từ systemd 254; một Ubuntu dùng thế hệ cũ có thể chưa cung cấp nó, còn bản phân phối có thể backport tính năng. Kiểm tra công cụ thực tế thay vì suy từ tên Ubuntu:

```bash
systemctl --version
systemctl --help
```

Tìm tùy chọn `--when=` trong trợ giúp và đọc manpage cục bộ:

```bash
man systemctl
```

Nếu môi trường tối giản không có man, dùng tài liệu đúng phiên bản. Không thử một câu lệnh `reboot` thiếu tùy chọn lịch chỉ để xem công cụ có hiểu không; một lệnh rơi về hành vi ngay có thể làm mất phiên.

### Ba yêu cầu của lịch một lần

- Đặt lịch rõ hành động và thời điểm.
- Xem lại lịch thực tế đã được chấp nhận.
- Biết cách hủy trước thời điểm thực hiện và xác nhận đã hủy.

Không ghi nhận “đã có lịch bảo trì” chỉ vì một lệnh không báo lỗi. Phải đọc giờ thực tế, timezone và đích thao tác.

## 8. Đặt, xem và hủy một lịch một lần

Phần này dùng máy hỗ trợ `--when=`. Chỉ có một quản trị viên thao tác lịch của VM lab trong bài, và trước đó đã xác minh không có lịch của người khác cần giữ.

### 8.1. Kiểm tra đồng hồ và múi giờ

```bash
date --iso-8601=seconds
timedatectl status
systemd-analyze timestamp '+10min'
```

Lệnh `systemd-analyze timestamp` giúp đọc cách chuỗi thời gian được diễn giải, không tự đặt lịch reboot. Cú pháp time span/timestamp được trình bày trong [systemd.time](https://www.freedesktop.org/software/systemd/man/255/systemd.time.html).

Đừng chỉ ghi “02:00” nếu nhiều người hoặc nhiều máy dùng múi giờ khác nhau. Ghi ngày, giờ và timezone/offset của kế hoạch. Đồng hồ sai hoặc một mốc đã ở quá khứ có thể khiến hành động diễn ra khác dự kiến; lịch quá khứ không phải một phép thử không làm gì.

### 8.2. Xem lịch trước khi tạo

```bash
sudo systemctl reboot --when=show
```

Đây là yêu cầu xem hành động đã được lên lịch theo cơ chế đó, không tạo một reboot mới. Đọc cả loại hành động và thời điểm. Nếu thấy lịch không thuộc ca lab hiện tại, cần xác định chủ sở hữu trước khi thay thế hoặc hủy.

### 8.3. Tạo lịch lab cách hiện tại 10 phút

```bash
sudo systemctl reboot --when='+10min'
```

Ngay sau đó xem lại:

```bash
sudo systemctl reboot --when=show
```

Ghi giờ và timezone mà công cụ hiển thị. Với lab đặt/xem/hủy, không chờ cho đủ 10 phút; chuyển sang bước hủy ngay sau khi đã ghi kết quả. Phải còn khoảng thời gian đủ để hủy, không lập lịch chỉ cách vài giây để làm mẫu.

Muốn lên lịch poweroff thay vì reboot trên hệ hỗ trợ:

```bash
sudo systemctl poweroff --when='+10min'
```

Hai lệnh đặt lịch là **hai lựa chọn**, không chạy nối tiếp cả hai. Một lịch shutdown một lần không phải hàng đợi nhiều nhiệm vụ bảo trì; phải xem điều gì đang được ghi nhận sau thao tác.

### 8.4. Hủy lịch còn pending

Với ca reboot vừa tạo:

```bash
sudo systemctl reboot --when=cancel
sudo systemctl reboot --when=show
```

Với ca poweroff, dùng verb tương ứng cùng `--when=cancel`, rồi xem lại lịch. Mục tiêu là không còn hành động pending của ca lab.

Hủy lịch chỉ có ý nghĩa khi hành động còn được lên lịch. Khi quá trình shutdown đã thực sự bắt đầu, không xem lệnh cancel là nút hoàn tác mọi service đã dừng. Đây là lý do bước hủy của bài phải thực hiện sớm.

### 8.5. Thời điểm tuyệt đối trong kế hoạch thật

`--when=` nhận timestamp theo cú pháp được phiên bản hỗ trợ, có thể gồm ngày, giờ và timezone. Trước khi gửi lịch thật, chuẩn hóa mốc bằng `systemd-analyze timestamp` và xác nhận nó ở tương lai.

Ví dụ minh họa cách đọc thời gian: **02:00 ngày 13-05-2026 tại UTC+07:00 tương ứng 19:00 ngày 12-05-2026 UTC**. Đây là bài quy đổi, không phải mốc lệnh cần chạy. Không copy một ngày cố định từ tài liệu vào `--when=` rồi mặc định nó vẫn ở tương lai khi học.

Tại thời điểm tới hạn, hành động còn cần được hệ thống xử lý; không có cam kết mọi service đã dừng và máy boot xong đúng giây đó. Cửa sổ bảo trì phải tính cả thời gian thực hiện và kiểm tra sau boot.

## 9. Máy chưa có --when=: dùng công cụ tương thích của hệ

Không cần nâng toàn bộ systemd chỉ để đặt một lịch một lần. Trên các Ubuntu dùng công cụ shutdown của systemd, có thể sử dụng phương thức tương thích:

```bash
sudo shutdown -r +10 'Bao tri lab: khoi dong lai sau 10 phut'
```

`-r` là reboot; `+10` là 10 phút từ hiện tại. Nếu muốn poweroff, dùng lựa chọn poweroff tương ứng, chẳng hạn `-P` ở công cụ đang hỗ trợ. Không bỏ `-r` khi mục tiêu là reboot rồi suy hành vi mặc định sẽ giống.

Hủy lịch pending:

```bash
sudo shutdown -c
```

Nếu `shutdown --help` liệt kê `--show`, có thể xem lịch bằng:

```bash
shutdown --show
```

Tùy chọn `--show` có từ systemd 250, nên không mặc định mọi Ubuntu cũ đều có. Đọc thông báo thành công/hủy và kiểm tra trạng thái bằng chức năng được phiên bản hỗ trợ. [Shutdown manual của systemd 255](https://www.freedesktop.org/software/systemd/man/255/shutdown.html) mô tả cú pháp và hành vi này.

Thông điệp đi kèm là broadcast tới các phiên phù hợp, không bảo đảm mọi người dùng ứng dụng, desktop hoặc hệ giám sát đều nhận được. Kênh thông báo vận hành cần được chuẩn bị riêng theo môi trường; không xem broadcast terminal là toàn bộ việc thông báo.

Với cơ chế lịch của systemd-logind trên những cấu hình tương ứng, gần thời điểm shutdown hệ có thể hạn chế đăng nhập mới. Đọc thông báo thay vì xóa tệp quản lý đăng nhập để bỏ hạn chế. Khi lịch đã được hủy, kiểm tra lại đường truy cập bằng phương thức bình thường.

## 10. Lịch một lần khác lịch lặp và cửa sổ bảo trì

### Ba khái niệm riêng

| Khái niệm | Ví dụ | Công cụ/ý nghĩa |
| --- | --- | --- |
| Một hành động một lần | Reboot sau 10 phút | `--when=` hoặc shutdown có thời gian |
| Lịch lặp | Một công việc mỗi Chủ nhật | Timer/service hoặc hệ điều phối có thiết kế rõ |
| Cửa sổ bảo trì | Khoảng được phép bắt đầu và hoàn tất công việc | Quy trình gồm chuẩn bị, thực hiện và nghiệm thu |

Lệnh `systemctl reboot --when=...` không tự định nghĩa một lịch reboot hàng tuần hoặc chính sách bảo trì lâu dài. Không giả định lịch một lần được khôi phục sau mọi lần reboot ngoài kế hoạch; xem trạng thái và cơ chế của phiên bản thực tế.

Một lịch reboot theo cơ chế logind cũng không nhất thiết là một `.timer` xuất hiện trong:

```bash
systemctl list-timers --all --no-pager
```

Lệnh này liệt kê timer unit. Không thấy lịch reboot ở bảng đó chưa chứng minh lịch một lần đã được hủy; phải dùng phương thức xem lịch của chính cơ chế đã tạo.

Nếu cần bảo trì lặp, timer nên gọi một service có quy trình xác định, log và kiểm soát điều kiện, hoặc dùng hệ điều phối của môi trường. Các quyết định như chạy bù khi máy bật lại, giờ UTC hay địa phương và reboot tự động khi đang có workload đều phải được thiết kế. Không thêm một cron/timer reboot chỉ để lịch tuần trông hoàn chỉnh.

### Lịch không thay điều kiện bắt đầu

Đặt 02:00 không tự bảo đảm backup 01:45 đã hoàn tất. Cần một điều kiện vận hành: backup thành công, dữ liệu được bảo vệ, quyền truy cập khôi phục đã sẵn sàng và workload được chuẩn bị theo đúng quy trình.

Nếu các điều kiện chưa đạt trước giờ tới hạn, điều chỉnh/hủy lịch còn pending và ghi lại thay đổi. Không dùng thời điểm đã đặt làm lý do bỏ các kiểm tra cần thiết.

## 11. Kế hoạch bảo trì ngắn có thể thực hiện

Dưới đây là mẫu, người học phải điền giá trị thật:

```text
Máy/VM và vai trò:
Người thực hiện và người theo dõi:
Lý do reboot/poweroff:
Ngày giờ bắt đầu, timezone/offset:
Endpoint và console khôi phục:
Tác động tới người dùng, service hoặc VM khác:
Điều kiện trước khi bắt đầu:
  - tác vụ ghi dữ liệu/giao dịch gói hoàn tất
  - backup/checkpoint theo phạm vi đã kiểm chứng
  - cách mở khóa/boot và đăng nhập sau boot đã sẵn sàng
Cơ chế đặt lịch và cách xem/hủy:
Các bước thực hiện:
Kiểm tra sau boot hoặc sau tắt nguồn:
Giới hạn thời gian chờ trước khi điều tra console:
Phương án phục hồi nếu không đạt:
Kết quả và những việc còn lại:
```

Mẫu không chứa mật khẩu hoặc private key. Nó cần nêu nơi có quyền truy cập và ai giữ trách nhiệm, không chép bí mật vào phiếu công việc.

Với một Server đã cập nhật kernel, mục tiêu có thể là boot vào kernel mới và xác nhận driver cùng dịch vụ. Với Desktop, có thể cần kiểm tra GUI, mạng, âm thanh hoặc một ứng dụng. Phạm vi nghiệm thu phải theo lý do bảo trì, không chỉ theo việc ping lại được.

## 12. Kiểm tra sau reboot

### 12.1. Xác nhận boot và danh tính

Tạo phiên kết nối mới, đối chiếu endpoint và host key theo hồ sơ. Trên máy đích:

```bash
hostnamectl --static
uptime -s
cat /proc/sys/kernel/random/boot_id
uname -r
systemctl is-system-running
systemctl --failed --no-pager
```

Nên ghi `boot_id`, thời điểm và kernel trước reboot để có cơ sở so sau. `boot_id` mới cùng dữ kiện boot giúp xác nhận một lần boot kernel; user space restart hoặc mất SSH không có cùng ý nghĩa.

Không yêu cầu kernel đổi trong mọi reboot: nếu không cài kernel mới hoặc bootloader vẫn chọn kernel cũ, `uname -r` có thể giữ nguyên. Nếu mục tiêu là dùng kernel mới, phải đối chiếu phiên bản mong đợi.

Trên các hệ có cấu hình đặc biệt như kexec hoặc soft reboot được chuẩn bị, cần biết đường reboot đã chọn. Bài lab dùng reboot thông thường, không chuẩn bị các đường nâng cao đó và không dùng soft reboot để nghiệm thu thay kernel.

### 12.2. Mạng, mount và workload

```bash
ip -brief address
ip route
findmnt --target /
df -hT
```

Kiểm tra thêm DNS và filesystem riêng theo baseline. Với service thật, thay `training-api.service` bằng tên đúng:

```bash
systemctl status training-api.service --no-pager
journalctl -b -u training-api.service --no-pager -n 50
```

Sau đó thực hiện kiểm thử chức năng từ đúng máy client. Service active chưa đủ chứng minh truy vấn database, endpoint API hoặc truy cập tệp đã đúng. Một Server boot được nhưng mất mount dữ liệu chưa đạt nghiệm thu workload.

### 12.3. Kiểm tra log lần shutdown trước nếu được lưu

```bash
journalctl --list-boots
journalctl -b -1 --no-pager -n 100
```

Log boot trước có thể không còn nếu journal không lưu bền hoặc đã bị rotate. Không có dữ liệu không tự chứng minh lần tắt máy bình thường hay bất thường; ghi giới hạn bằng chứng.

Với `poweroff`, kết quả quan trọng là guest dừng đúng trạng thái và dữ liệu đã được xử lý theo kế hoạch. Khi bật lại sau đó, vẫn cần cùng các kiểm tra boot và workload thích hợp.

## 13. Vì sao không dùng --force như lựa chọn mặc định?

Mức force có thể bỏ qua những bước của shutdown thông thường. Đặc biệt, force lặp có thể yêu cầu thao tác mà không dừng tiến trình và unmount filesystem theo đường có trật tự. Đóng cứng VM hoặc cắt nguồn cũng có rủi ro dữ liệu tương tự.

Không cần thực hành những lệnh đó để hiểu tác dụng. Trong một sự cố máy treo, quyết định cưỡng bức phải dựa vào tình trạng manager, I/O và khả năng dữ liệu, cùng phương án phục hồi. Bài này luyện quy trình bình thường, đặt lịch và hủy lịch.

Cũng không dùng:

- `kill` bừa PID 1 để thử reboot.
- Xóa lock APT/dpkg khi giao dịch đang chạy.
- Gọi reboot lặp qua nhiều terminal vì lệnh đầu chưa làm máy biến mất ngay.
- Tắt host thay vì guest do không xác định shell.
- Hẹn poweroff từ xa mà không có đường bật lại.

Một lần `sync` thủ công không lưu thay mọi dữ liệu chưa ghi của ứng dụng và không biến cắt điện thành tương đương shutdown. Cần xử lý ứng dụng cùng hệ điều hành theo đúng trách nhiệm.

## 14. Bài thực hành có thể hủy và ca reboot có kiểm chứng

### Phần A — Quan sát không gián đoạn

Trên Ubuntu VM lab, ghi hostname, PID 1, phiên bản systemctl, timezone, các phiên và inhibitor. Đọc trợ giúp để chọn nhánh có `--when=` hoặc nhánh shutdown tương thích. Không thực thi lệnh tắt ngay trong phần này.

### Phần B — Đặt, xem và hủy lịch

Điều kiện: không có lịch của người khác trên VM, mọi công việc đã lưu và có console. Chọn **một** hành động reboot một lần cách hiện tại 10 phút.

1. Xem lịch pending trước thao tác nếu công cụ hỗ trợ.
2. Đặt lịch theo nhánh đúng phiên bản.
3. Ghi loại hành động, thời điểm và timezone từ kết quả thật.
4. Xem lại lịch.
5. Hủy ngay, không đợi tới hạn.
6. Xác nhận không còn lịch pending theo chức năng công cụ và kiểm tra phiên vẫn làm việc bình thường.

Nếu phát hiện có lịch không thuộc bài lab, không thay thế hoặc hủy theo tên suy đoán. Bài phải được thực hiện trong phạm vi đã được chuẩn bị, một quản trị viên kiểm soát lịch tại thời điểm thử.

### Phần C — Reboot có kế hoạch

Sau khi đã hủy lịch thử và kiểm tra không có hành động pending, thực hiện một lần reboot thật trên VM lab:

1. Ghi `boot_id`, kernel và kiểm thử chức năng ban đầu.
2. Lưu dữ liệu, bảo đảm giao dịch gói/tác vụ liên quan hoàn tất.
3. Mở console, ghi thời điểm rồi dùng `systemctl reboot`.
4. Quan sát boot và kết nối lại.
5. Đối chiếu boot ID, thời điểm, mount, mạng và workload.
6. Ghi kết quả thành công hoặc giới hạn chưa giải quyết.

Không cần thêm một ca poweroff nếu không có phương án bật lại đã sẵn sàng. Có thể thực hiện poweroff riêng khi mục tiêu là nghiệm thu hành vi tắt nguồn, rồi bật lại từ hypervisor theo kế hoạch.

### Mẫu ghi kết quả

| Nội dung | Bằng chứng cần điền |
| --- | --- |
| Máy và phạm vi | Hostname, VM ID/endpoint |
| Công cụ | Systemd version và nhánh lịch được dùng |
| Giờ máy | Thời điểm cùng timezone/offset |
| Lịch thử | Hành động và thời gian đã được chấp nhận |
| Hủy lịch | Thông báo/kết quả xem lại, không còn pending |
| Reboot thật | Giờ gửi yêu cầu và bằng chứng boot mới |
| Sau boot | IP, mount, kernel và chức năng theo mục tiêu |
| Phục hồi | Console dùng được; vấn đề còn lại nếu có |

## 15. Tự kiểm tra kiến thức

1. **`systemctl restart nginx` có thay kernel mới không?** Không; nó chỉ tác động service tương ứng, không thực hiện boot kernel mới.
2. **Mất SSH sau reboot có đủ chứng minh bảo trì thành công không?** Không; cần xác nhận boot và kiểm thử sau khi trở lại.
3. **`--when=` có trên mọi Ubuntu không?** Không; kiểm tra phiên bản, help và tài liệu công cụ đang chạy.
4. **Một lịch reboot một lần có luôn hiện trong `list-timers` không?** Không; lịch theo logind và timer unit là hai cơ chế cần phân biệt.
5. **Đặt 02:00 có tự chờ backup thành công không?** Không; thời gian không thay điều kiện nghiệp vụ trước bảo trì.
6. **Tắt nguồn và halt có luôn cùng hành vi không?** Không; dùng verb phù hợp và xác nhận trạng thái nền tảng.
7. **Có thể coi cancel là hoàn tác shutdown đã bắt đầu không?** Không; hủy lịch pending phải được thực hiện trước khi hành động thực sự diễn ra.
8. **Có nên thêm force khi thấy inhibitor mà chưa đọc lý do không?** Không; cần xác định chương trình và công việc được bảo vệ.

Tắt máy hoặc reboot có kiểm soát là một chuỗi chuẩn bị, yêu cầu hành động và nghiệm thu. Khi người quản trị biết đúng đích, đúng thời gian, cách hủy lịch và đường kiểm tra sau boot, các lần cập nhật kernel và bảo trì Ubuntu sẽ dễ theo dõi và phục hồi hơn.