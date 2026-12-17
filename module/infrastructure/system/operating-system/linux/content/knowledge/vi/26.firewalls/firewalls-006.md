# Giới hạn tốc độ kết nối và quản lý nhật ký UFW

Một máy Ubuntu có thể vẫn nhận quá nhiều kết nối mới dù chỉ mở vài cổng cần thiết. Khi đó, người quản trị cần hai khả năng khác nhau: giảm nhịp mở kết nối ở phạm vi phù hợp và thu thập đủ dấu vết để giải thích quyết định của tường lửa. Nếu nhầm giới hạn kết nối với giới hạn đăng nhập, hoặc nhầm số dòng nhật ký với số gói bị chặn, kết luận vận hành sẽ sai.

Bài này thuộc nội dung quản trị Linux, lấy Ubuntu làm môi trường thực hành. Trọng tâm là UFW đang hoạt động trên máy chủ, cách đọc quy tắc và nhật ký liên quan, cùng quy trình thay đổi nhỏ có thể hoàn tác. Những lệnh trong bài là hướng dẫn để người học thực hiện trong phòng lab đáp ứng điều kiện đã nêu; chúng không phải kết quả đã chạy trên một máy thực tế.

## 1. Mục tiêu và kiến thức cần có

Sau bài học, bạn cần làm được các việc sau:

- Giải thích điều gì UFW có thể quan sát khi giới hạn kết nối và điều gì cần kiểm tra tại dịch vụ.
- Đánh giá một quy tắc `limit` có thực sự nằm trên đường đi của lưu lượng hay bị quy tắc khác xử lý trước.
- Chọn mức ghi nhật ký phù hợp với câu hỏi đang điều tra.
- Đọc một bản ghi UFW mà không suy diễn thành kết quả xác thực người dùng.
- Đối chiếu cấu hình, bộ đếm, phép thử hữu hạn và nhật ký theo cùng một khoảng thời gian.
- Thêm rồi xóa đúng một quy tắc của phòng lab, khôi phục mức ghi nhật ký ban đầu và giữ nguyên đường quản trị.

Bạn nên biết địa chỉ IPv4/IPv6, cổng TCP, khái niệm máy chủ lắng nghe, các hướng `in/out`, và cách dùng `sudo`. Cần phân biệt được kết nối đến chính máy Ubuntu với lưu lượng được máy đó chuyển tiếp.

Có thể đọc tài liệu cài trên máy bằng:

~~~bash
man ufw
man ufw-framework
man journalctl
~~~

Tài liệu đi kèm phiên bản đang cài là điểm đối chiếu trực tiếp khi cú pháp hoặc cách triển khai khác ví dụ trong bài. Không đổi bản phân phối, backend tường lửa hay nâng cấp gói chỉ để làm cho đầu ra giống hình dung.

## 2. Bốn loại giới hạn thường bị nhầm

### 2.1. Kết nối, yêu cầu ứng dụng, xác thực và băng thông

Hãy xét một dịch vụ HTTP có kết nối giữ sống. Một kết nối TCP có thể vận chuyển nhiều yêu cầu HTTP; một yêu cầu HTTP có thể thất bại trước hoặc sau xác thực. Một người dùng cũng có thể mở nhiều kết nối từ cùng địa chỉ IP.

| Câu hỏi cần giải quyết | Đơn vị cần quan sát | Nơi thường có đủ ngữ cảnh |
|---|---|---|
| Nguồn này mở kết nối TCP mới quá nhanh? | Lưu lượng khởi tạo kết nối theo tiêu chí mạng | Tường lửa, cân bằng tải |
| Một tài khoản thử sai mật khẩu nhiều lần? | Tài khoản, kết quả xác thực, thời điểm | Dịch vụ xác thực và nhật ký ứng dụng |
| Một API nhận quá nhiều yêu cầu? | Yêu cầu, khóa API, người dùng, tuyến URL | Reverse proxy, API gateway, ứng dụng |
| Một phiên truyền quá nhiều dữ liệu? | Byte theo thời gian | Cơ chế điều tiết lưu lượng, hạ tầng mạng |
| Có quá nhiều kết nối đang mở? | Số kết nối đồng thời và trạng thái | Dịch vụ, cân bằng tải, cơ chế chuyên dụng |

UFW không đọc được tên tài khoản và mật khẩu bên trong phiên SSH được mã hóa. Một kết nối SSH có thể chứa nhiều lần thử xác thực; ngược lại, một hệ thống giám sát hợp lệ có thể mở nhiều kết nối mà không thử mật khẩu nào. Vì vậy, gọi `limit` là “khóa tài khoản sau sáu lần sai mật khẩu” là sai mô hình.

Giới hạn ở tường lửa có thể bổ sung cho khóa tài khoản, khóa SSH, MFA và chính sách ứng dụng. Mỗi lớp xử lý một tín hiệu khác nhau. Khi điều tra đăng nhập, hãy dùng nhật ký xác thực của dịch vụ bên cạnh bằng chứng mạng.

### 2.2. Ý nghĩa thực tế của `limit`

Tài liệu UFW mô tả giới hạn mặc định theo nguồn IP: từ sáu lần khởi tạo kết nối trong 30 giây sẽ bị từ chối. Đây là mô tả cơ chế, không phải bộ đếm mật khẩu hay cam kết chính xác về gói thứ sáu trên mọi máy. Cần đối chiếu phiên bản và quy tắc sinh ra. [Tài liệu lệnh UFW](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html)

Khi đọc một báo cáo về giới hạn, hãy hỏi:

1. Lưu lượng có đi qua quy tắc đó không?
2. “Nguồn” mà máy chủ thấy là địa chỉ nào sau NAT hoặc proxy?
3. Quy tắc thực tế kiểm tra trạng thái hoặc cờ nào?
4. Những quy tắc nào đã xử lý kết nối trước khi tới `limit`?
5. Kết luận dựa vào quy tắc, bộ đếm hay chỉ dựa vào cảm giác “kết nối hơi chậm”?

Cú pháp UFW thông thường không biến thành một giao diện tùy ý như `limit 100 requests per minute`. Không thêm tham số tự nghĩ ra. Nếu yêu cầu là 100 yêu cầu API/phút theo người dùng, hãy thiết kế tại lớp có danh tính và ngữ cảnh API.

### 2.3. Giới hạn lưu lượng và giới hạn nhật ký

Hai câu sau có ý nghĩa khác nhau:

- “Giảm số kết nối mới được tiếp tục xử lý.”
- “Giảm số thông báo được phát ra khi có gói phù hợp.”

Câu thứ nhất ảnh hưởng đường dữ liệu. Câu thứ hai ảnh hưởng khả năng quan sát. Bớt dòng log không có nghĩa là bớt gói bị chặn; nhiều dòng log cũng không có nghĩa là nhiều kết nối thành công.

Ví dụ mô phỏng: trong một khoảng đo, bộ đếm quy tắc chặn tăng 40 gói, nhưng chỉ có 5 bản ghi tương ứng được giữ lại. Có thể có giới hạn ghi log hoặc thiếu bản ghi ở một tầng lưu trữ. Không lấy `40 / 5` làm “số lần đăng nhập trung bình mỗi dòng log”. Hai nguồn dữ liệu không cùng đơn vị.

### 2.4. Giới hạn theo IP có tác dụng phụ

Một văn phòng có 30 người dùng đi ra Internet qua cùng một IP công cộng. Ở máy chủ, nhiều người có thể cùng xuất hiện dưới một nguồn. Một giới hạn dựa trên nguồn có thể ảnh hưởng cả nhóm.

Chiều ngược lại, lưu lượng phân tán qua nhiều địa chỉ có thể không vượt ngưỡng tại từng nguồn riêng lẻ. Giới hạn tại máy chủ cũng không bảo đảm đường truyền phía trước máy chủ không bị bão hòa.

Do đó, trước khi chọn phạm vi, hãy viết rõ:

~~~text
Đối tượng cần hạn chế:
Nguồn quan sát tại máy chủ:
Dịch vụ và cổng:
Hướng và giao diện:
Ảnh hưởng chấp nhận được với người dùng chung NAT:
Bằng chứng cần có để kết luận:
~~~

Đây là phần thiết kế chính sách. Một lệnh hợp lệ về cú pháp chưa trả lời được những câu hỏi trên.

## 3. Vì sao quy tắc có trong danh sách nhưng không phát huy tác dụng?

### 3.1. Đi theo đường xử lý thay vì chỉ nhìn một dòng

Một sơ đồ khái niệm cho kết nối đến dịch vụ trên máy chủ:

~~~text
Gói đi tới máy Ubuntu
        |
        v
Phân loại hướng, địa chỉ, giao diện, trạng thái
        |
        v
Các quy tắc xử lý trước của bộ quy tắc hiện hành
        |
        +--> Đã có quyết định kết thúc? --> Không tới quy tắc bên dưới
        |
        v
Quy tắc người dùng, gồm allow/deny/limit theo thứ tự
        |
        v
Các bước xử lý sau và chính sách còn lại
        |
        v
Ứng dụng, nếu gói được chấp nhận và có dịch vụ phù hợp
~~~

Sơ đồ không thay thế bộ quy tắc thật. UFW có các lớp `before`, `user` và `after`; vì thế danh sách quy tắc người dùng chưa đủ giải thích toàn bộ đường đi. [UFW framework](https://manpages.debian.org/bookworm/ufw/ufw-framework.8.en.html)

Các lệnh quan sát hữu ích:

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
sudo ufw show before-rules
sudo ufw show user-rules
sudo ufw show after-rules
sudo ufw show logging-rules
sudo ufw show raw
~~~

Đọc kết quả theo câu hỏi. `status numbered` giúp nhận diện thứ tự và quy tắc cần quản lý. `show added` giúp đối chiếu cấu hình đã thêm, nhưng không tự chứng minh trạng thái đang áp dụng. `show raw` cung cấp thêm ngữ cảnh chạy thực tế; đầu ra có thể dài và cần đọc cả các chain được gọi tới.

Không sửa trực tiếp quy tắc sinh ra chỉ để “sửa nhanh” ví dụ. Nếu UFW đang sở hữu cấu hình, thay đổi ngoài UFW có thể bị ghi đè hoặc làm cấu hình nguồn khác trạng thái chạy.

### 3.2. Một `allow` rộng có thể làm quy tắc `limit` phía sau vô nghĩa

Giả sử danh sách quy tắc người dùng có thứ tự khái niệm sau:

~~~text
1. Cho phép TCP từ mọi nguồn đến cổng 8088
2. Giới hạn TCP từ 10.100.0.20 đến cổng 8088
~~~

Nếu gói đã được chấp nhận ở bước 1, việc có bước 2 không chứng minh nguồn `10.100.0.20` bị hạn chế. Đổi comment hay tăng mức log cũng không giải quyết được nguyên nhân này.

Tương tự, một quy tắc chặn phù hợp nằm trước có thể khiến phép thử thất bại mà không hề chạm tới `limit`. Báo cáo “client không kết nối được, vậy giới hạn hoạt động” sẽ thiếu bằng chứng về nơi ra quyết định.

Trên backend dùng iptables, `ACCEPT` và `DROP` kết thúc việc xử lý theo ngữ nghĩa tương ứng, còn mục tiêu `LOG` ghi thông báo rồi tiếp tục. Vì vậy phải đọc các bước sau một dòng ghi log. [Các mục tiêu iptables](https://man7.org/linux/man-pages/man8/iptables-extensions.8.html)

Cách xử lý một `allow` rộng đang có là một thay đổi chính sách riêng: cần biết ai đang dùng nó, đường quản trị liên quan, quy tắc thay thế và phương án hoàn tác. Bài lab này không yêu cầu xóa hoặc sắp xếp lại quy tắc của người khác.

### 3.3. Phiên đã thiết lập không đại diện cho kết nối mới

Bạn thêm giới hạn rồi thấy phiên SSH đang mở vẫn hoạt động. Điều đó không chứng minh kết nối mới chắc chắn được chấp nhận hoặc bị giới hạn. Bộ quy tắc có thể xử lý lưu lượng thuộc phiên đã thiết lập ở lớp trước.

Ngược lại, mất một kết nối mới chưa chứng minh phiên cũ sẽ mất theo. Khi kiểm tra, phân biệt:

| Quan sát | Câu hỏi được trả lời |
|---|---|
| Phiên quản trị cũ vẫn đáp ứng | Đường của phiên hiện có còn hoạt động tại thời điểm đo |
| Một kết nối quản trị mới thành công | Đường mở phiên quản trị mới hoạt động tại thời điểm đo |
| Một kết nối thử 8088 thành công | Dịch vụ thử có đường truy cập thành công ở lần đó |
| Bộ đếm của nhánh giới hạn tăng | Có lưu lượng khớp nhánh đó, theo đơn vị bộ đếm |
| Nhật ký xác thực ghi thành công | Dịch vụ đã ghi nhận kết quả xác thực tương ứng |

Không hoán đổi các kết luận trong bảng. Khi báo cáo, gắn mỗi quan sát với đúng phạm vi.

### 3.4. IPv4, IPv6, NAT và container

Một quy tắc chỉ rõ nguồn IPv4 không tự chứng minh dịch vụ IPv6 được bảo vệ như mong muốn. Kiểm tra địa chỉ lắng nghe và các quy tắc của từng họ địa chỉ. Không tắt IPv6 hoặc chặn ICMPv6 tùy tiện để làm một phép thử dễ hơn.

Với NAT, hãy dùng địa chỉ mà máy chủ thực sự nhìn thấy; không dùng địa chỉ gốc do người dùng tự khai để giải thích bộ đếm. Với reverse proxy, nhật ký ứng dụng có thể chứa địa chỉ khách trong header nhưng tường lửa vẫn quan sát nguồn mạng của kết nối tới nó.

Cổng container được xuất bản có thể đi qua chuyển tiếp và NAT khác với dịch vụ trực tiếp trên host. Docker cũng lưu ý việc xuất bản cổng có thể khiến lưu lượng không đi qua các quy tắc UFW theo cách người dùng kỳ vọng. [Docker và tường lửa](https://docs.docker.com/engine/network/packet-filtering-firewalls/)

Phòng lab bên dưới dùng dịch vụ trực tiếp trên máy Ubuntu, không qua container, VPN, proxy hay cân bằng tải. Điều kiện này làm cho kết quả có thể giải thích trong phạm vi bài học.

## 4. Chọn cách ghi nhật ký

### 4.1. Mức toàn cục và ghi theo quy tắc

UFW có các mức `off`, `low`, `medium`, `high`, `full`. Bảng dưới chỉ tóm tắt khác biệt để chọn mức; hãy đọc mục LOGGING của `man ufw` trên máy khi cần đối chiếu chi tiết.

| Mức | Phạm vi theo tài liệu UFW |
|---|---|
| `off` | Tắt ghi log do UFW quản lý |
| `low` | Gói bị chặn ngoài chính sách, có giới hạn nhịp log; thêm gói khớp quy tắc yêu cầu log |
| `medium` | Thêm lưu lượng được cho phép ngoài chính sách, INVALID và kết nối mới; có giới hạn nhịp log |
| `high` | Mở rộng từ medium, bỏ giới hạn cho nhóm đó; thêm mọi gói với giới hạn nhịp |
| `full` | Phạm vi high, bỏ giới hạn nhịp log của UFW |

Theo quy tắc, `log` hướng tới kết nối mới; `log-all` hướng tới mọi gói phù hợp. Hai lựa chọn này và mức toàn cục cần được xem cùng nhau. [Mục LOGGING và cú pháp UFW](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html)

Không diễn giải `full` thành bảo đảm mọi gói đều có một bản ghi lưu vĩnh viễn. Kernel, đường thu thập, khả năng ghi đĩa, bộ lọc và thời hạn lưu giữ vẫn ảnh hưởng kết quả.

Trong vận hành thường ngày, chọn mức có thể trả lời câu hỏi cần thiết với lượng dữ liệu chấp nhận được. Nếu phải tăng mức để điều tra, ghi trước thời điểm kết thúc và mức cần khôi phục. Một máy bận có thể tạo rất nhiều log ngay cả khi không có tấn công.

Phân biệt hai bộ từ vựng: `low/medium/high/full` là mức của UFW; `info/warning/err` là độ ưu tiên thông báo trong hệ thống log. Không suy ra “UFW high tương đương journal warning”. Lọc nhầm độ ưu tiên có thể làm mất bản ghi đang tìm.

Ví dụ cú pháp minh họa, không thuộc chuỗi lệnh phải chạy của bài lab:

~~~bash
sudo ufw allow in log proto tcp \
  from 10.100.0.20 to 10.100.0.10 port 8088 \
  comment 'example-log-new'
~~~

Lệnh này vừa tạo chính sách cho phép, vừa yêu cầu ghi log. Không thêm nó vào lab đang dùng `limit`: một quy tắc cho phép bổ sung có thể làm thay đổi điều đang muốn đo. Khi cần thêm log cho quy tắc hiện có, phải xem đó là thay đổi của chính quy tắc ấy, có người sở hữu và phương án hoàn tác.

### 4.2. Đường đi của nhật ký

Một mô hình quan sát thường gặp trên Ubuntu:

~~~text
Quy tắc có hành động ghi log
           |
           v
Thông báo kernel
           |
           +--> systemd-journald --> journal
           |
           +--> đường syslog nếu được cấu hình
                        |
                        v
                   rsyslog --> tệp văn bản, có thể là ufw.log
~~~

UFW sử dụng facility `LOG_KERN`; tệp `/var/log/ufw.log` phụ thuộc cấu hình syslog của máy. Vì vậy không xem việc thiếu tệp đó là lỗi chắc chắn của UFW. [Tùy chọn logging của UFW](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html)

Bắt đầu bằng việc đọc nguồn kernel, thay vì chỉ xem nhật ký unit:

~~~bash
sudo journalctl -k -b --since "-10 min" \
  --no-pager -o short-iso
~~~

`-k` chọn thông báo kernel; `-b` giới hạn boot đang xét; các mốc `--since` và `--until` giúp khoanh thời gian. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html)

`journalctl -u ufw` có thể hữu ích khi xem sự kiện khởi động hay nạp cấu hình, nhưng không thay thế nguồn kernel để tìm bản ghi gói.

Nếu có tệp văn bản, kiểm tra trước khi đọc:

~~~bash
sudo ls -l /var/log/ufw.log
sudo tail -n 50 /var/log/ufw.log
~~~

Chỉ chạy lệnh đọc thứ hai nếu tệp tồn tại và thuộc đường thu thập đã xác minh. Không dùng `touch /var/log/ufw.log` để “sửa” việc thiếu log. Tạo một tệp rỗng không tạo tuyến thu thập hoặc quy tắc ghi log.

### 4.3. Lọc đúng cửa sổ thời gian

Ví dụ minh họa dùng ngày giờ cụ thể:

~~~bash
sudo journalctl -k -b \
  --since "2026-12-15 10:00:00" \
  --until "2026-12-15 10:05:00" \
  --no-pager -o short-iso
~~~

Thay mốc bằng thời gian thực tế trên máy. Nếu dùng múi giờ địa phương, ghi rõ múi giờ trong biên bản; nếu đối chiếu nhiều máy, thống nhất cách biểu diễn hoặc quy đổi trước. Thời gian trên client và server không khớp có thể làm bạn tìm sai cửa sổ.

Trên phiên bản hỗ trợ `--grep`, lọc prefix sau khi đã giới hạn thời gian:

~~~bash
sudo journalctl -k -b --since "-10 min" \
  --no-pager -o short-iso --grep='\[UFW '
~~~

Dấu `[` được escape vì đây là biểu thức chính quy. Nếu dùng `rg -F '[UFW '` với bản xuất văn bản, `-F` có nghĩa tìm chuỗi cố định.

Luôn đọc mã thoát cùng thông báo lỗi. Không có dòng phù hợp, không có quyền đọc và không hỗ trợ tùy chọn là ba tình huống khác nhau. Nếu đưa đầu ra qua pipeline, trạng thái lệnh cuối không tự đại diện cho mọi lệnh trước đó; Bash có `pipefail` để hỗ trợ phát hiện lỗi trong pipeline.

Với điều tra ngắn, ưu tiên truy vấn có mốc bắt đầu/kết thúc. `journalctl -f` theo dõi liên tục nên chỉ dùng khi chủ động quan sát và dừng bằng `Ctrl+C` đúng thời điểm; không để chạy vô hạn rồi quên phạm vi dữ liệu.

## 5. Đọc bản ghi và đối chiếu bằng chứng

### 5.1. Một dòng mẫu nói được gì?

Các dòng sau hoàn toàn mô phỏng, không phải dấu vết thu từ máy người học:

~~~text
2026-12-15T10:02:11+07:00 ubuntu-lab kernel: [UFW BLOCK] IN=enp1s0 OUT= SRC=10.100.0.21 DST=10.100.0.10 LEN=60 PROTO=TCP SPT=51514 DPT=8088 SYN
2026-12-15T10:02:12+07:00 ubuntu-lab kernel: [UFW LIMIT BLOCK] IN=enp1s0 OUT= SRC=10.100.0.20 DST=10.100.0.10 LEN=60 PROTO=TCP SPT=51515 DPT=8088 SYN
2026-12-15T10:02:13+07:00 ubuntu-lab kernel: [UFW ALLOW] IN=enp1s0 OUT= SRC=2001:db8:100::20 DST=2001:db8:100::10 LEN=80 PROTO=TCP SPT=51516 DPT=8088 SYN
~~~

Các prefix chỉ có ý nghĩa khi liên hệ được với vị trí quy tắc ghi log đang chạy. Tên `LIMIT BLOCK` là một đầu mối tốt để tìm nhánh giới hạn; nó không chứa kết quả đăng nhập. Không hứa mọi phiên bản hoặc mọi cấu hình đều phát đúng các prefix của ví dụ.

| Trường | Cách đọc trong ngữ cảnh trên |
|---|---|
| Thời gian và hostname | Máy nào ghi, khi nào, theo cách biểu diễn thời gian nào |
| `IN=enp1s0` | Giao diện vào được ghi nhận |
| `OUT=` | Trường giao diện ra đang rỗng trong mẫu; không tự suy ra lỗi mạng |
| `SRC/DST` | Địa chỉ nguồn/đích tại điểm ghi log |
| `PROTO=TCP` | Giao thức của gói |
| `SPT/DPT` | Cổng nguồn/đích; ở đây cổng dịch vụ đích là 8088 |
| `SYN` | Cờ TCP, một tín hiệu cần đọc cùng ngữ cảnh trạng thái |
| `LEN` | Độ dài gói được ghi; không phải số ký tự mật khẩu |
| `MAC`, `UID` nếu có | Thông tin bổ sung phụ thuộc gói và cấu hình; không bắt buộc xuất hiện |

Ubuntu Wiki có phần giải nghĩa các trường phổ biến của bản ghi UFW. Khi phân tích thực tế, giữ nguyên dòng gốc để đối chiếu vì loại giao thức và cấu hình làm tập trường thay đổi. [Diễn giải nhật ký UFW](https://wiki.ubuntu.com/UFW#Interpreting_log_entries)

Địa chỉ IPv6 chứa dấu hai chấm. Không chia một dòng theo mọi dấu `:` để lấy địa chỉ, và không dùng mẫu chỉ nhận IPv4 rồi kết luận không có IPv6. ICMP/ICMPv6 cũng không có cặp cổng TCP theo cách trên.

### 5.2. Ba suy diễn cần tránh

**“ALLOW nghĩa là đăng nhập thành công.”** Một gói được cho qua tường lửa chưa bảo đảm ứng dụng đang lắng nghe, đường trả lời hoạt động, bắt tay hoàn tất hoặc người dùng được xác thực.

**“BLOCK nghĩa là máy này đang tấn công.”** Một gói bị chặn có thể là giám sát cấu hình sai, client dùng cổng cũ, lưu lượng nền hoặc một hành vi khác. Nhận định về ý đồ cần thêm chuỗi sự kiện và ngữ cảnh sở hữu.

**“Không có log nghĩa là không có gói.”** Có thể gói không đi qua vị trí ghi log, bị xử lý ở nơi khác, vượt nhịp ghi log, nằm ở boot khác, hết thời hạn lưu, hoặc truy vấn không có quyền đọc.

Một báo cáo tốt tách ba mức:

~~~text
Quan sát: tìm thấy bản ghi X trong khoảng T.
Diễn giải: X phù hợp với nhánh ghi log Y của cấu hình đã chụp.
Giới hạn: chưa có dữ liệu chứng minh kết quả xác thực hoặc toàn bộ số gói.
~~~

### 5.3. Bộ đếm không phải số người dùng

Nếu cần quan sát backend iptables tương ứng trên máy lab, có thể dùng lệnh chỉ đọc:

~~~bash
iptables --version
sudo iptables -t filter -nvL ufw-user-input --line-numbers
sudo ip6tables -t filter -nvL ufw6-user-input --line-numbers
~~~

Tên chain là ví dụ phổ biến, không là điều kiện bắt buộc trên mọi hệ thống. Chỉ dùng khi chain và công cụ thực sự thuộc bộ quy tắc đang hoạt động; lỗi “chain không tồn tại” là lý do kiểm tra lại ngữ cảnh, không phải lý do tạo chain mới.

Nếu máy dùng giao diện nftables và cần đọc bộ quy tắc, phối hợp với người quản lý để chọn cách hiển thị đúng backend, chẳng hạn báo cáo chỉ đọc `nft list ruleset`. Không chuyển alternatives hoặc đồng thời thêm quy tắc bằng nft/iptables để làm bộ đếm xuất hiện.

Ghi hai ảnh chụp có thời gian, nhận diện đúng cùng quy tắc trước/sau, rồi tính chênh lệch. Bộ đếm gói và byte phản ánh lưu lượng khớp vị trí đó. TCP có truyền lại; một hành động của client có thể tạo nhiều gói. Thêm, xóa hoặc nạp lại quy tắc giữa hai lần đọc cũng có thể làm phép so sánh không còn cùng nền.

Không xóa bộ đếm, conntrack hoặc trạng thái giới hạn để làm bài thực hành “sạch”. Bạn sẽ mất bằng chứng và có thể ảnh hưởng lưu lượng khác.

## 6. Dung lượng, lưu giữ và quyền truy cập log

Nhật ký có thể chứa IP nội bộ, tên máy, dấu vết dịch vụ và mẫu hoạt động. Chỉ chia sẻ phần cần thiết, giữ bản gốc trong nơi có quyền phù hợp và ghi nhận khi đã ẩn danh một bản sao.

Theo dõi dung lượng bằng các lệnh chỉ đọc:

~~~bash
sudo journalctl --disk-usage
df -h /var/log
sudo ls -l /etc/logrotate.d/ufw
sudo ls -lh /var/log/ufw.log*
~~~

`--disk-usage` phản ánh tổng dung lượng journal được tính, không phải riêng log UFW. `df` phản ánh hệ thống tệp; các bản sao, tệp nén và dữ liệu khác cũng có thể chiếm chỗ. [Dung lượng journal](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html)

Tệp logrotate của UFW hoặc tệp log có thể không tồn tại trên một cài đặt nhất định. Không tạo thay thế theo phỏng đoán. Xác định máy đang dùng journal, rsyslog hay cả hai rồi mới đề xuất chính sách lưu.

Journald có cấu hình nơi lưu, giới hạn dung lượng và giới hạn nhịp nhận thông báo. Giá trị hiệu lực có thể đến từ tệp chính, drop-in và lựa chọn của bản phân phối; không lấy mặc định của tài liệu phiên bản mới làm bằng chứng về một Ubuntu LTS cụ thể. [Cấu hình journald](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html)

Nếu tăng mức log để điều tra, kế hoạch cần có: chủ sở hữu, phạm vi, thời gian kết thúc, dung lượng còn lại, nơi lưu bằng chứng và cách khôi phục mức cũ. Bài này không yêu cầu vacuum journal, ép rotate, cắt rỗng hay xóa tệp log. Đó là các thay đổi dữ liệu riêng, cần chính sách lưu giữ tương ứng.

## 7. Thực hành có hoàn tác trên Ubuntu

### 7.1. Bối cảnh và điều kiện bắt buộc

Dùng mạng lab riêng với các dữ kiện sau:

| Thành phần | Dữ kiện |
|---|---|
| Máy chủ Ubuntu | `10.100.0.10` trên `enp1s0` |
| Máy khách thử dịch vụ | `10.100.0.20` |
| Máy quản trị | `10.100.0.30` |
| Dịch vụ thử | HTTP trực tiếp trên host, TCP 8088, đường dẫn `/health` |
| Đường quản trị | SSH TCP 22 từ máy quản trị; quy tắc đã được xác minh trước |
| Phạm vi thay đổi | Một quy tắc `limit` cho client thử và mức logging toàn cục trong cửa sổ lab |
| Ngoài phạm vi | SSH, chính sách mặc định, IPv6, Netplan, NAT, container, backend |

Các địa chỉ trong bảng là ví dụ của mạng phòng lab. Chỉ áp dụng nguyên lệnh khi máy thực sự có đúng các địa chỉ, giao diện và dịch vụ đó. Nếu mạng của bạn khác, lập lại bảng theo dữ kiện được người quản lý lab cung cấp rồi thay đồng bộ.

Trước khi thay đổi, phải đáp ứng đủ các điều kiện:

- Máy ảo dùng cho thực hành, có snapshot và console hoạt động độc lập với SSH.
- UFW đã `active` và đang quản lý phạm vi host cần xét. Không có công cụ khác đang sửa cùng bộ quy tắc.
- Quy tắc quản trị đã được kiểm chứng, kể cả khả năng mở phiên mới từ máy quản trị.
- Dịch vụ `/health` đã được chuẩn bị, không chứa dữ liệu nhạy cảm, không dùng làm cổng SSH quản trị.
- Không có `allow`, `deny` hoặc cơ chế trước đó làm thay đổi kết quả đối với tuple lab.
- Chưa tồn tại quy tắc tương đương quy tắc sắp thêm; không chỉ dựa vào comment để nhận diện sự khác nhau.
- Người học được phép đổi mức logging toàn cục trong thời gian lab. Nếu logging thuộc hệ thống giám sát chung, dùng máy lab khác đáp ứng điều kiện.

Nếu thiếu một điều kiện, dừng phần ghi cấu hình và làm phần phân tích dữ liệu ở mục 8. Không “chuẩn bị nhanh” bằng cách bật UFW, reset toàn bộ tường lửa, tắt công cụ khác hoặc đổi quy tắc SSH.

Bài không hướng dẫn tạo máy chủ HTTP tùy ý trên máy đang dùng chung. Giảng viên hoặc người quản lý môi trường cung cấp fixture `/health` trước giờ học; việc cài đặt dịch vụ là một tác vụ khác.

### 7.2. Bước 1 — Ghi nền quan sát

Trên console máy chủ:

~~~bash
date --iso-8601=seconds
sudo ufw --version
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
sudo ufw show raw
ip -br address
ip route get 10.100.0.20
sudo ss -lntp 'sport = :8088'
iptables --version
~~~

Đọc từng kết quả trước khi tiếp tục:

1. Địa chỉ `10.100.0.10` có thuộc `enp1s0` không?
2. Dịch vụ có lắng nghe đúng địa chỉ hoặc wildcard phù hợp không?
3. Đường về client có hợp lý không?
4. UFW có thực sự active không?
5. Cổng 8088 đang bị xử lý bởi quy tắc nào?
6. Quy tắc quản trị TCP 22 từ `10.100.0.30` nằm ở đâu?
7. Mức log hiện tại là `off` hay một mức cụ thể?

Ghi chính xác mức ban đầu. Ví dụ, nếu thấy `Logging: on (medium)` thì giá trị cần khôi phục là `medium`, không phải từ chung chung `on`. Nếu đầu ra không đủ rõ, kiểm tra cấu hình nguồn và nhờ người quản lý giải thích trước khi đổi.

Có thể đọc thêm nguồn cấu hình để đối chiếu:

~~~bash
sudo cat /etc/ufw/ufw.conf
sudo cat /etc/default/ufw
sudo ufw show before-rules
sudo ufw show user-rules
sudo ufw show after-rules
~~~

Không chép đầu ra đầy đủ có địa chỉ quản trị thực lên kênh công khai. Mục đích là giữ nền so sánh trong phạm vi lab, không phát tán cấu hình.

Một quy tắc tương đương đã có là lý do dừng phần thêm. Comment mới không tạo quyền sở hữu mới; một số thao tác UFW với quy tắc có sẵn có thể cập nhật comment thay vì tạo bản sao độc lập.

### 7.3. Bước 2 — Lưu bằng chứng và bản sao nguồn

Trong Bash trên máy chủ, tạo thư mục riêng bằng tên duy nhất:

~~~bash
LAB_BACKUP=$(sudo mktemp -d /var/tmp/ufw-limit-lab.XXXXXX)
printf '%s\n' "$LAB_BACKUP"
sudo ls -ld -- "$LAB_BACKUP"
~~~

Chỉ tiếp tục khi biến chứa đường dẫn không rỗng tới thư mục vừa tạo, do root sở hữu và quyền truy cập phù hợp, thông thường `700`. Giữ nguyên terminal để biến còn giá trị; ghi đường dẫn vào biên bản để có thể tìm lại sau.

Sao lưu các nguồn liên quan, dừng nếu bất kỳ lệnh nào lỗi:

~~~bash
sudo cp -a -- /etc/ufw/ufw.conf "$LAB_BACKUP/"
sudo cp -a -- /etc/default/ufw "$LAB_BACKUP/default-ufw"
sudo cp -a -- /etc/ufw/user.rules "$LAB_BACKUP/"
~~~

Nếu cấu hình hiện hành dùng IPv6 và `/etc/ufw/user6.rules` tồn tại, lưu thêm tệp đó:

~~~bash
sudo cp -a -- /etc/ufw/user6.rules "$LAB_BACKUP/"
~~~

Đây là bản sao nguồn và bằng chứng; chưa phải một lệnh phục hồi tự động toàn bộ tường lửa. Nó không sao chụp toàn bộ trạng thái kết nối, bộ đếm hoặc hệ thống log.

Có thể lưu báo cáo nền bằng pipeline trong Bash:

~~~bash
set -o pipefail
sudo ufw status verbose | sudo tee "$LAB_BACKUP/status-before.txt"
sudo ufw status numbered | sudo tee "$LAB_BACKUP/numbered-before.txt"
sudo ufw show added | sudo tee "$LAB_BACKUP/added-before.txt"
sudo ufw show raw | sudo tee "$LAB_BACKUP/raw-before.txt"
~~~

Kiểm tra mã thoát sau mỗi lệnh; không tiếp tục nếu thu thập bị lỗi. `pipefail` giúp pipeline trả lỗi khi một thành phần lỗi, nhưng vẫn cần đọc thông báo để biết thành phần nào và vì sao. Không dùng đầu ra rỗng làm baseline hợp lệ.

Trong biên bản, ghi thêm:

~~~text
LOGGING_BEFORE=<off|low|medium|high|full, lấy từ quan sát thực>
UFW_STATE_BEFORE=active
RULE_OWNED_BEFORE=absent
MANAGEMENT_BASELINE=<kết quả kiểm tra từ máy quản trị>
BACKUP_PATH=<đường dẫn vừa tạo>
TIMEZONE=<múi giờ quan sát>
~~~

Không đặt một giá trị ví dụ vào `LOGGING_BEFORE` rồi quên thay. Việc hoàn tác phụ thuộc thông tin này.

### 7.4. Bước 3 — Xem trước đúng một quy tắc

Lệnh dự kiến chỉ cho nguồn thử truy cập dịch vụ đích, theo cơ chế `limit`:

~~~bash
sudo ufw --dry-run limit in on enp1s0 proto tcp \
  from 10.100.0.20 to 10.100.0.10 port 8088 \
  comment 'lab-connection-limit'
~~~

Đối chiếu mọi thành phần với bảng lab:

| Thành phần | Lý do |
|---|---|
| `limit` | Chọn hành vi giới hạn kết nối thay vì cho phép vô điều kiện |
| `in` | Lưu lượng đến chính máy Ubuntu |
| `on enp1s0` | Giao diện thuộc phạm vi thử |
| `proto tcp` | Không mở rộng vô ý sang UDP |
| `from 10.100.0.20` | Chỉ client được giao |
| `to 10.100.0.10 port 8088` | Đúng địa chỉ và cổng dịch vụ thử |
| Comment | Hỗ trợ truy vết mục đích; không là khóa định danh duy nhất |

`--dry-run` chỉ xem trước thay đổi; nó không gửi gói và không kiểm tra đường đi thật. [Hướng dẫn tường lửa Ubuntu](https://ubuntu.com/server/docs/how-to/security/firewalls/)

Nếu cú pháp không được phiên bản cài đặt hỗ trợ, đọc `ufw --help` và `man ufw`. Không bỏ dần nguồn, giao diện hay giao thức chỉ để lệnh được chấp nhận. Thay đổi cú pháp phải giữ nguyên ý định chính sách; nếu không thể giữ, dừng phần ghi.

Không có thao tác xóa `allow` cũ trong quy trình này. Nếu phát hiện quy tắc cũ chồng lấp, trả về bước đánh giá điều kiện; không sửa nó trong cùng bài lab.

### 7.5. Bước 4 — Áp dụng và đọc lại

Chỉ sau khi các điều kiện và phần xem trước phù hợp:

~~~bash
sudo ufw limit in on enp1s0 proto tcp \
  from 10.100.0.20 to 10.100.0.10 port 8088 \
  comment 'lab-connection-limit'
~~~

Đọc thông báo ngay. Nếu là “đã tồn tại”, “bỏ qua” hoặc cập nhật một quy tắc có sẵn, không ghi nhận mình vừa tạo một tài nguyên mới. Dừng và xác định lại quyền sở hữu trước khi thực hiện bước xóa sau này.

Đọc lại:

~~~bash
sudo ufw status numbered
sudo ufw show added
sudo ufw show raw
~~~

Xác nhận có đúng quy tắc mới theo nguồn, đích, cổng, giao thức, giao diện và hướng. Xác nhận nó có đường được đánh giá và không thay đổi quy tắc quản trị. Không cần thêm một lần reload chỉ theo thói quen sau lệnh CLI thành công trên UFW đang active.

Đặt rõ mức log của cửa sổ thực hành:

~~~bash
sudo ufw logging low
sudo ufw status verbose
sudo ufw show logging-rules
~~~

Nếu mức ban đầu đã là `low`, bước này không tạo ra lý do phải đổi sang một mức khác. Nếu lệnh lỗi, không giả định cấu hình đã áp dụng; đọc lại trước khi tiếp tục.

Dùng console theo dõi máy chủ. Từ máy quản trị, kiểm tra đường quản trị theo quy trình đã chuẩn bị, giữ phiên cũ và xác nhận một phiên mới nếu đây là tiêu chí baseline. Không dùng client `10.100.0.20` làm máy thử tải SSH.

### 7.6. Bước 5 — Một phép thử hữu hạn

Trên máy chủ, ghi thời điểm bắt đầu:

~~~bash
date --iso-8601=seconds
~~~

Trên đúng máy client `10.100.0.20`, mở một kết nối HTTP có giới hạn thời gian:

~~~bash
curl -q --noproxy '*' \
  --connect-timeout 3 --max-time 5 \
  --fail --show-error --silent \
  http://10.100.0.10:8088/health
printf 'curl_exit=%s\n' "$?"
~~~

`-q` ở vị trí đầu giúp tránh cấu hình curl cá nhân; `--noproxy '*'` yêu cầu kết nối trực tiếp trong lab này. Đích là địa chỉ IP nên phép thử không dùng kết quả DNS để chọn máy khác. Không thêm `--retry`, vòng lặp hoặc tùy chọn theo chuyển hướng. [Các tùy chọn curl](https://curl.se/docs/manpage.html)

Ghi mã thoát ngay sau curl. Với fixture đã chuẩn bị, kết quả kỳ vọng là phản hồi sức khỏe và mã thành công. Đây là kỳ vọng có điều kiện, không phải kết quả đã quan sát sẵn.

Một lần gọi curl không phải cam kết chỉ có một gói SYN ở tầng mạng: TCP có thể truyền lại khi không nhận phản hồi. Giới hạn thời gian giữ phép thử hữu hạn nhưng không biến số lần gọi lệnh thành bộ đếm kết nối chính xác.

Nếu thất bại, dừng ở một lần thử. Dùng dữ kiện sẵn có để kiểm tra dịch vụ, route, quy tắc và log. Không tăng số lần chạy liên tiếp để “chờ nó được” và không xóa giới hạn để chữa một lỗi chưa xác định.

Trên máy chủ, ghi thời điểm kết thúc rồi đọc đúng cửa sổ:

~~~bash
date --iso-8601=seconds
sudo journalctl -k -b \
  --since "<mốc-bắt-đầu-thực>" \
  --until "<mốc-kết-thúc-thực>" \
  --no-pager -o short-iso
~~~

Hai giá trị trong dấu `<...>` là chỗ phải thay, không phải cú pháp chạy nguyên văn. Có thể lọc prefix sau khi đã kiểm tra truy vấn gốc thành công. Đối chiếu `SRC=10.100.0.20`, `DST=10.100.0.10` và `DPT=8088`, không chỉ đếm mọi dòng chứa UFW.

Ở mức `low` và không có `log` riêng cho đường chấp nhận, một truy cập được phép có thể không sinh dòng `ALLOW`. Kết quả HTTP thành công và không có dòng log tương ứng không tự mâu thuẫn.

### 7.7. Bước 6 — Ghi đúng giới hạn của phép kiểm tra

Bảng kết quả cần tách trạng thái đo và độ chắc chắn:

| Tiêu chí | Bằng chứng cần ghi |
|---|---|
| Quy tắc được cấu hình | Readback sau thêm và vị trí trong bộ quy tắc |
| Phạm vi không đổi ngoài ý định | So sánh với baseline, đặc biệt đường quản trị |
| Một truy cập dịch vụ thử | Thời điểm, nguồn thử, mã thoát và phản hồi |
| Khả năng đọc log | Nguồn đọc, bộ lọc, cửa sổ thời gian, mã thoát |
| Nhánh vượt ngưỡng | Chưa kiểm thử trực tiếp trong quy trình này |
| Xác thực ứng dụng | Không thuộc phép thử `/health` này |

Bài lab thực hành chu trình quản lý quy tắc và quan sát một đường truy cập. Nó không tuyên bố đã đo đầy đủ ngưỡng giới hạn. Mục 8 cung cấp dữ liệu để tập phân tích nhánh bị giới hạn mà không cần phát burst kết nối.

Không lấy “đã qua 30 giây” làm bằng chứng duy nhất rằng mọi trạng thái theo dõi đã trở về một mốc giả định. Việc theo dõi phụ thuộc cơ chế thực tế và lưu lượng tiếp diễn. Không flush trạng thái hoặc tắt tường lửa để ép một kết quả.

### 7.8. Bước 7 — Hoàn tác đúng phần mình tạo

Trước khi xóa, đọc lại trạng thái mới nhất:

~~~bash
sudo ufw status numbered
sudo ufw show added
~~~

Xác nhận quy tắc còn đúng nội dung, thuộc thao tác của mình và không có thay đổi đồng thời. Nếu người khác đã thay đổi, dừng thao tác tự động; không dùng ảnh chụp số thứ tự cũ.

Xem trước xóa theo nội dung quy tắc:

~~~bash
sudo ufw --dry-run delete limit in on enp1s0 proto tcp \
  from 10.100.0.20 to 10.100.0.10 port 8088 \
  comment 'lab-connection-limit'
~~~

Khi phần xem trước khớp chính xác tài nguyên của lab, thực hiện:

~~~bash
sudo ufw delete limit in on enp1s0 proto tcp \
  from 10.100.0.20 to 10.100.0.10 port 8088 \
  comment 'lab-connection-limit'
~~~

Đọc câu hỏi xác nhận nếu công cụ đưa ra; không thêm `--force` cho tiện. Nếu công cụ không nhận diện quy tắc, đọc lại cú pháp chuẩn hóa thay vì xóa một quy tắc “gần giống”.

Khôi phục mức log theo `LOGGING_BEFORE` đã ghi. Chỉ chạy một nhánh phù hợp:

| Mức ban đầu | Lệnh khôi phục |
|---|---|
| `off` | `sudo ufw logging off` |
| `low` | `sudo ufw logging low` |
| `medium` | `sudo ufw logging medium` |
| `high` | `sudo ufw logging high` |
| `full` | `sudo ufw logging full` |

Không chọn mức ban đầu theo trí nhớ hoặc mặc định. Nếu mất bản ghi nền, kiểm tra bằng chứng đã lưu và người quản lý trước khi đổi tiếp.

Đọc lại và so sánh:

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
sudo ufw show raw
~~~

Kết thúc chỉ khi:

1. UFW vẫn active.
2. Quy tắc lab đã được gỡ; các quy tắc trước lab còn nguyên về ý nghĩa.
3. Mức logging trở về chính xác giá trị ban đầu.
4. Đường quản trị đạt tiêu chí baseline.
5. Thư mục bằng chứng và thời gian thao tác được ghi nhận.

Việc hoàn tác không xóa bản ghi đã phát sinh và không khôi phục bộ đếm về số cũ. Không xóa log để làm cho máy “giống trước lab”.

Không chép đè toàn bộ `user.rules` hoặc `ufw.conf` từ bản sao như một bước dọn dẹp thường lệ. Làm vậy có thể mất thay đổi hợp lệ khác và cần một lần áp dụng cấu hình riêng. Bản sao phục vụ đối chiếu và phương án khôi phục do người quản lý quyết định khi cần.

## 8. Bộ dữ liệu mô phỏng để luyện phân tích

Các ca A, B và C dưới đây độc lập. Không cộng dữ liệu của các ca thành một phiên điều tra. Chúng chỉ là đề học tập; không cần phát sinh thêm lưu lượng để tái tạo.

### 8.1. Ca A — Một nhánh chặn và số log ít hơn số gói

Máy giả lập có quy tắc giới hạn cho IPv4 `10.100.0.20 → 10.100.0.10:8088/TCP`. Người vận hành đã xác minh không có quy tắc chấp nhận trước làm che nhánh này. Trong cửa sổ `12:00:00–12:01:00 +07:00` cùng một boot, bộ quy tắc không bị sửa, nạp lại hoặc reset bộ đếm.

Hai ảnh chụp cùng nhánh chặn của giới hạn:

| Mốc | Bộ đếm gói | Bộ đếm byte |
|---|---:|---:|
| Bắt đầu | 140 | 8.400 |
| Kết thúc | 152 | 9.120 |

Bản xuất log chứa năm dòng sau:

~~~text
A1 2026-12-15T12:00:15+07:00 kernel: [UFW LIMIT BLOCK] IN=enp1s0 OUT= SRC=10.100.0.20 DST=10.100.0.10 LEN=60 PROTO=TCP SPT=53000 DPT=8088 SYN
A2 2026-12-15T12:00:16+07:00 kernel: [UFW LIMIT BLOCK] IN=enp1s0 OUT= SRC=10.100.0.20 DST=10.100.0.10 LEN=60 PROTO=TCP SPT=53000 DPT=8088 SYN
A3 2026-12-15T12:00:18+07:00 kernel: [UFW LIMIT BLOCK] IN=enp1s0 OUT= SRC=10.100.0.20 DST=10.100.0.10 LEN=60 PROTO=TCP SPT=53001 DPT=8088 SYN
A4 2026-12-15T12:00:20+07:00 kernel: [UFW ALLOW] IN=enp1s0 OUT= SRC=2001:db8:100::20 DST=2001:db8:100::10 LEN=80 PROTO=TCP SPT=53002 DPT=8088 SYN
A5 2026-12-15T12:00:22+07:00 kernel: [UFW BLOCK] IN=enp1s0 OUT= SRC=10.100.0.21 DST=10.100.0.10 LEN=60 PROTO=TCP SPT=53003 DPT=22 SYN
~~~

Nhãn `A1` đến `A5` chỉ để tham chiếu trong bài, không phải trường do UFW tạo.

Người vận hành xác định ba bản ghi A1–A3 gắn với nhánh đang xét. Chưa có nhật ký ứng dụng, bản bắt gói hay số liệu xác thực. Hệ thống có giới hạn nhịp log nhưng đề không cho cấu hình chi tiết hoặc chứng minh mọi bản ghi khác đều được giữ.

### 8.2. Ca B — Quy tắc bị che bởi một cho phép trước

Trong một bộ quy tắc khác, đường xử lý đã được xác minh như sau:

~~~text
B1: cho phép TCP mọi nguồn đến 10.100.0.10:8088
B2: giới hạn TCP từ 10.100.0.20 đến 10.100.0.10:8088
~~~

Trong cửa sổ quan sát, không có thay đổi cấu hình:

| Vị trí | Gói trước | Gói sau |
|---|---:|---:|
| B1, nhánh ACCEPT | 23 | 35 |
| B2, nhánh vào giới hạn | 0 | 0 |

Một người kết luận: “Không thấy LIMIT BLOCK, vậy cơ chế giới hạn của UFW bị hỏng”. Dữ liệu này chủ yếu dùng để đánh giá đường đi và chất lượng kết luận, không dùng để tính ngưỡng giới hạn.

### 8.3. Ca C — Ngân sách dung lượng khi tăng log

Một phép ước lượng độc lập cho giai đoạn điều tra:

- Trung bình 2.000 dòng mỗi giây.
- Trung bình 240 byte mỗi dòng ở một bản ghi văn bản.
- Thời gian dự định giữ mức chi tiết: 10 phút.
- Chưa tính nén, metadata hệ thống tệp, journal và các bản sao trên hệ thống thu thập.
- `1 MB = 1.000.000 byte`; `1 MiB = 1.048.576 byte`.

Đây là ngân sách ước lượng theo giả định, không phải dung lượng đo được của UFW hay mặc định của một mức logging.

## 9. Bài tập tự làm

Chưa xem mục 10 khi làm. Với câu hỏi thiếu bằng chứng, hãy nêu điều chưa biết thay vì điền một kết quả giả định.

### Bài 1 — Chọn đúng lớp giới hạn

Ghép từng yêu cầu với lớp cần thiết và giải thích một câu:

1. Mỗi tài khoản chỉ được thử xác thực sai tối đa một số lần trong cửa sổ thời gian.
2. Mỗi khóa API chỉ được gọi 100 yêu cầu/phút.
3. Giảm nhịp mở kết nối mới từ một nguồn tới một dịch vụ host.
4. Giữ tốc độ truyền dữ liệu của một nhóm luồng dưới một mức byte/giây.

### Bài 2 — Sửa câu mô tả

Viết lại câu sau cho đúng:

> Sau khi chạy UFW limit, người dùng chỉ được nhập sai mật khẩu SSH năm lần; lần thứ sáu tài khoản bị khóa trong đúng 30 giây.

Không cần đưa ra một con số thay thế về mật khẩu.

### Bài 3 — Đánh giá cùng nguồn sau NAT

Hai mươi nhân viên cùng truy cập từ một IP công cộng. Một công cụ giám sát trong cùng mạng liên tục mở kết nối mới. Nêu một rủi ro khi dùng giới hạn theo nguồn và hai dữ kiện cần thu thập trước khi sửa chính sách.

### Bài 4 — Đọc thứ tự trong ca B

Tính chênh lệch bộ đếm ở B1 và B2. Dữ kiện có chứng minh `limit` bị hỏng không? Nêu bước kiểm tra hợp lý tiếp theo mà không xóa quy tắc rộng ngay.

### Bài 5 — Phiên cũ và kết nối mới

Một phiên quản trị cũ vẫn dùng được sau khi thêm quy tắc. Bạn đã chứng minh được điều gì và còn phải kiểm tra điều gì nếu tiêu chí vận hành yêu cầu mở phiên quản trị mới?

### Bài 6 — Viết ý định của quy tắc lab

Không nhìn lệnh mẫu, mô tả đầy đủ bảy thành phần: hành vi, hướng, giao diện, giao thức, nguồn, địa chỉ/cổng đích và dấu vết mục đích. Vì sao không dùng `to any port 8088` thay thế mà không đánh giá?

### Bài 7 — Tệp log không tồn tại

`/var/log/ufw.log` không tồn tại, nhưng UFW active. Trình bày ba bước quan sát trước khi kết luận logging bị lỗi. Có nên tạo tệp rỗng cùng tên không?

### Bài 8 — Mức log và bản ghi bị thiếu

Một lần `curl` tới `/health` thành công; UFW đang ở `low` và không có yêu cầu log riêng trên đường chấp nhận. Không thấy `UFW ALLOW`. Hai điều này có mâu thuẫn không? Nêu giới hạn của kết luận.

### Bài 9 — Đọc ca A theo đúng phạm vi

Trong A1, hãy xác định nguồn, đích, cổng đích, giao thức, giao diện vào và cờ TCP. A4 có thuộc cùng quy tắc IPv4 được mô tả không? A5 có cùng dịch vụ thử không?

### Bài 10 — Tính bộ đếm trong ca A

Tính số gói và số byte tăng ở nhánh chặn. So sánh với số bản ghi A1–A3. Có thể kết luận chính xác bao nhiêu lần đăng nhập sai, bao nhiêu người dùng và bao nhiêu kết nối TCP độc lập không?

### Bài 11 — Hiểu sự lặp lại

A1 và A2 có cùng cặp địa chỉ, cổng nguồn và cổng đích. Có thể chắc chắn đó là hai cuộc tấn công độc lập không? Nêu một khả năng kỹ thuật khác và dữ kiện bổ sung cần có.

### Bài 12 — Lọc journal

Đề xuất một lệnh đọc kernel journal của boot hiện tại trong cửa sổ 12:00–12:01 ngày 15/12/2026 theo thời gian địa phương của máy. Nêu hai nguyên nhân khiến đầu ra rỗng chưa đủ để kết luận không có gói.

### Bài 13 — Ngân sách log trong ca C

Tính tổng byte, MB và MiB cho 10 phút. Nếu log được lưu ở hai nơi dưới cùng dạng văn bản chưa nén và cùng độ dài, tổng phần văn bản là bao nhiêu? Vì sao chưa dùng con số đó làm chính sách dung lượng cuối cùng?

### Bài 14 — Phân biệt hai loại giới hạn nhịp

Một nhánh DROP tăng đều nhưng số dòng log không tăng tương ứng. Bạn có nên tăng ngưỡng cho phép kết nối chỉ để làm log và bộ đếm bằng nhau không? Giải thích.

### Bài 15 — Phát hiện sai phạm vi

Dịch vụ có cả địa chỉ IPv4/IPv6 và một cổng được xuất bản qua container. Người học chỉ xem quy tắc IPv4 của host rồi kết luận toàn bộ dịch vụ đã được giới hạn. Nêu hai khoảng trống trong bằng chứng và cách thu hẹp kết luận.

### Bài 16 — Quyền sở hữu trước khi xóa

Lệnh thêm báo quy tắc đã có sẵn và chỉ cập nhật comment. Người học có được coi đó là quy tắc mới do mình sở hữu rồi xóa cuối bài không? Cần làm gì ngay?

### Bài 17 — Hoàn tác mức log

Baseline là `Logging: on (medium)`. Trong lab đã đặt `low`. Hãy nêu thao tác khôi phục và các tiêu chí readback. Có cần xóa log hoặc reset bộ đếm để hoàn tất không?

### Bài 18 — Viết báo cáo có giới hạn bằng chứng

Dựa riêng ca A, viết báo cáo ba đến năm câu gồm: cửa sổ thời gian, tuple đang xét, chênh lệch bộ đếm, số bản ghi phù hợp, và điều chưa chứng minh được. Tránh từ “hacker”, “đăng nhập thất bại” hoặc “chặn toàn bộ tấn công” nếu không có dữ kiện tương ứng.

## 10. Hướng dẫn đối chiếu đáp án

### Đáp án 1 — Chọn lớp có đủ ngữ cảnh

1. Cần chính sách ở dịch vụ xác thực hoặc hệ thống có tài khoản và kết quả đăng nhập.
2. Cần lớp ứng dụng/gateway có khóa API và đơn vị yêu cầu.
3. Tường lửa có thể góp phần xử lý, với phạm vi và cách theo dõi kết nối được xác minh.
4. Cần cơ chế điều tiết băng thông phù hợp với đường truyền và nhóm luồng.

Câu trả lời đạt yêu cầu phải nói được đơn vị đang đếm. Chỉ liệt kê tên công cụ mà không phân biệt kết nối, yêu cầu và byte là chưa đủ.

### Đáp án 2 — Sửa mô hình quan sát

Có thể viết: “UFW limit áp dụng giới hạn đối với lưu lượng khởi tạo kết nối phù hợp quy tắc, theo cơ chế của phiên bản và backend đang chạy. Nó không đếm lần nhập sai mật khẩu và không khóa tài khoản SSH. Cần dùng nhật ký và chính sách xác thực để đánh giá việc đăng nhập.”

Không thay con số năm bằng sáu rồi giữ nguyên cách giải thích về tài khoản.

### Đáp án 3 — Nhiều người dùng chung một nguồn

Rủi ro là hoạt động giám sát có thể góp phần làm nguồn chung chạm giới hạn, ảnh hưởng nhân viên khác. Cần xác minh địa chỉ nguồn máy chủ thực sự thấy, số lượng và nhịp kết nối từ các dịch vụ hợp lệ, đường NAT/proxy, cùng yêu cầu truy cập.

Không suy ra mọi người trong văn phòng là cùng một tài khoản hoặc có cùng hành vi chỉ vì IP trùng nhau. Cách phân biệt người dùng cần lớp danh tính thích hợp.

### Đáp án 4 — B1 xử lý trước

B1 tăng `35 − 23 = 12` gói; B2 tăng `0`. Với đường đi đề đã cung cấp, gói phù hợp được chấp nhận ở B1 nên chưa có cơ sở quy lỗi cho cơ chế giới hạn.

Bước tiếp theo là xác định chủ sở hữu và mục đích của B1, đọc toàn bộ đường xử lý liên quan, rồi đề xuất thay đổi có phạm vi và hoàn tác riêng. Không xóa B1 chỉ để làm B2 tăng bộ đếm, vì có thể làm mất truy cập hợp lệ.

### Đáp án 5 — Chỉ mới biết đường của phiên hiện có

Bạn biết phiên đang mở còn đáp ứng tại thời điểm quan sát. Bạn chưa chứng minh khả năng mở một kết nối quản trị mới.

Nếu tiêu chí baseline yêu cầu phiên mới, dùng đúng máy quản trị, đường truy cập và quy trình được chuẩn bị để kiểm tra, trong khi vẫn giữ console và phiên cũ. Không thử nhịp kết nối trên chính cổng quản trị.

### Đáp án 6 — Bảy thành phần của ý định

Quy tắc cần: `limit`, `in`, `enp1s0`, `tcp`, nguồn `10.100.0.20`, đích `10.100.0.10:8088` và comment nêu mục đích lab. Không thêm địa chỉ/cổng quản trị vào phạm vi.

`to any` có thể mở rộng tới các địa chỉ khác trên host hoặc làm phạm vi khác thiết kế. Dù lệnh vẫn hợp lệ, người học đã thay ý định và cần đánh giá lại. Câu trả lời tốt phân biệt tính hợp lệ cú pháp với tính đúng của chính sách.

### Đáp án 7 — Kiểm tra đường thu thập

Có thể bắt đầu bằng `ufw status verbose` và quy tắc logging, đọc kernel journal trong cửa sổ phù hợp, rồi xác minh rsyslog và tuyến ghi tệp có được cấu hình hay không.

Không tạo tệp rỗng như một biện pháp khắc phục. Trước hết phải biết thông báo có được tạo và đang đi tới đâu. Việc không tồn tại một đường dẫn không tự chứng minh UFW không phát thông báo.

### Đáp án 8 — Không nhất thiết có mâu thuẫn

Một đường được cho phép không bắt buộc phát bản ghi `ALLOW` với cấu hình đã nêu. Phản hồi sức khỏe thành công là bằng chứng của lần truy cập đó; thiếu log không xóa bằng chứng này.

Ngược lại, lần truy cập thành công không chứng minh đã kiểm thử nhánh vượt ngưỡng, không chứng minh mọi nguồn đều vào được và không chứng minh người dùng đã xác thực.

### Đáp án 9 — Lọc theo tuple và họ địa chỉ

A1 có nguồn `10.100.0.20`, đích `10.100.0.10`, cổng đích `8088`, giao thức TCP, giao diện vào `enp1s0` và cờ SYN. Cổng nguồn là `53000`.

A4 là IPv6 nên không thuộc đúng quy tắc IPv4 của đề. A5 đến cổng `22` từ nguồn khác, không là dòng của dịch vụ thử `8088`. Không gộp cả năm dòng thành số sự kiện của một quy tắc chỉ vì cùng có chữ UFW.

### Đáp án 10 — Đơn vị là gói và byte

Chênh lệch là:

~~~text
Gói: 152 - 140 = 12
Byte: 9.120 - 8.400 = 720
Bản ghi phù hợp được cung cấp: 3
~~~

Tỷ lệ ba bản ghi trên mười hai gói chỉ mô tả dữ liệu có trong đề. Chưa đủ căn cứ kết luận tỷ lệ sampling cố định của hệ thống hoặc xác định tầng nào làm thiếu mọi bản ghi còn lại.

Không tính được số lần nhập sai mật khẩu, số người dùng hay số kết nối độc lập. Chúng cần dữ liệu khác và không có quan hệ một-một với bộ đếm gói.

### Đáp án 11 — Có thể có truyền lại

Cùng tuple trong hai thời điểm gần nhau có thể liên quan tới truyền lại của TCP. Cũng có các khả năng khác; chỉ các trường trên chưa đủ xác định duy nhất.

Cần thêm bản bắt gói có phạm vi được cho phép, thông tin sequence/thời gian, trạng thái kết nối hoặc dấu vết phía client để phân biệt. Không khẳng định một khả năng chỉ vì nó phù hợp với giả thuyết ban đầu.

### Đáp án 12 — Giới hạn nguồn và thời gian

Một lệnh phù hợp là:

~~~bash
sudo journalctl -k -b \
  --since "2026-12-15 12:00:00" \
  --until "2026-12-15 12:01:00" \
  --no-pager -o short-iso
~~~

Mốc này chỉ có ý nghĩa theo thời gian máy đang dùng. Có thể bổ sung bộ lọc prefix nếu phiên bản hỗ trợ và đã xác minh truy vấn gốc thành công.

Ví dụ nguyên nhân đầu ra rỗng: không có quy tắc ghi log trên đường đang xét; thông báo nằm ở boot hoặc thời gian khác; quyền đọc hạn chế; giới hạn nhịp; dữ liệu đã hết thời hạn lưu. Cần phân biệt lỗi truy vấn với truy vấn thành công nhưng không có kết quả.

### Đáp án 13 — Tính dung lượng theo giả định

~~~text
10 phút = 600 giây
2.000 × 240 × 600 = 288.000.000 byte
288.000.000 / 1.000.000 = 288 MB
288.000.000 / 1.048.576 ≈ 274,66 MiB
~~~

Hai bản văn bản giống nhau tạo phần văn bản tổng cộng `576.000.000 byte = 576 MB ≈ 549,32 MiB`.

Đây chưa tính metadata, kiểu lưu trữ khác, nén, thời gian lưu, mức đỉnh, bản sao từ xa và dữ liệu hệ thống khác. Chính sách cuối cùng phải dựa vào phép đo và khả năng lưu trữ thật. Không dùng kích thước dòng giả định làm cam kết cho mọi máy.

### Đáp án 14 — Không đổi chính sách dữ liệu để sửa cách quan sát

Không nên tăng ngưỡng kết nối nhằm làm hai số bằng nhau. Bộ đếm và log có cơ chế, đơn vị và đường thu thập khác nhau.

Cần kiểm tra nhánh ghi log, giới hạn phát/nhận thông báo, bộ lọc, quyền và lưu giữ. Thay chính sách cho phép kết nối để làm đẹp báo cáo có thể thay đổi mức bảo vệ mà chưa giải quyết nguyên nhân mất bằng chứng.

### Đáp án 15 — Hai đường chưa được xét

Khoảng trống thứ nhất là đường IPv6 và bộ quy tắc tương ứng. Khoảng trống thứ hai là đường lưu lượng đến cổng container qua NAT/chuyển tiếp.

Kết luận nên giới hạn ở tuple IPv4, giao diện và dịch vụ host đã kiểm tra, tại thời điểm kiểm tra. Muốn mở rộng kết luận cần phân tích từng đường riêng với cấu hình và phép thử tương ứng; không sửa IPv6 hay container trong bài lab host này.

### Đáp án 16 — Comment không cấp quyền sở hữu

Không được coi một quy tắc có sẵn là tài nguyên mới của mình. Xóa nó có thể xóa chính sách đang được người khác sử dụng.

Dừng thay đổi, giữ lại thông báo và baseline, xác định liệu comment đã thay đổi hay chưa, rồi phối hợp với người quản lý để xử lý đúng phần thay đổi. Không thêm thêm quy tắc gần giống nhằm lách kiểm tra trước khi xóa.

### Đáp án 17 — Khôi phục giá trị cụ thể

Dùng `sudo ufw logging medium`, rồi đọc lại để thấy UFW vẫn active và logging trở về medium. Đồng thời xác minh quy tắc lab đã gỡ, quy tắc trước lab còn nguyên và đường quản trị đạt baseline.

Không xóa log hoặc reset bộ đếm. Dữ liệu đã sinh là bằng chứng của bài thực hành; trạng thái hoàn tác được đánh giá theo cấu hình và khả năng truy cập đã xác định.

### Đáp án 18 — Một báo cáo mẫu

“Trong cửa sổ 12:00:00–12:01:00 +07:00, cùng boot và không thay đổi bộ quy tắc, nhánh chặn của giới hạn cho `10.100.0.20 → 10.100.0.10:8088/TCP` tăng 12 gói, tương ứng 720 byte. Bản xuất được cung cấp chứa ba bản ghi LIMIT BLOCK phù hợp với nhánh đó. Dữ liệu hỗ trợ kết luận có lưu lượng khớp nhánh chặn trong cửa sổ đo. Chưa xác định số kết nối độc lập, số người dùng, kết quả xác thực hoặc nguyên nhân của mọi bản ghi không xuất hiện.”

Mẫu này gắn nhận định với dữ kiện và nêu rõ giới hạn. Không biến một cửa sổ quan sát thành cam kết về toàn bộ lịch sử hay mọi đường truy cập.

## 11. Tự đánh giá sau bài học

Trước khi kết thúc, tự kiểm tra bằng các câu hỏi sau:

- Tôi có nói rõ đang đếm kết nối, gói, yêu cầu, byte hay lần xác thực không?
- Tôi đã xác minh quy tắc được đi qua, hay chỉ nhìn thấy nó trong danh sách?
- Tôi có biết địa chỉ nguồn máy chủ thực sự quan sát và tác động của NAT không?
- Tôi đã xét đúng họ địa chỉ và đúng đường host/chuyển tiếp chưa?
- Tôi có nguồn log, boot, cửa sổ thời gian và kết quả đọc rõ ràng không?
- Tôi đã tách phản hồi ứng dụng khỏi quyết định tường lửa chưa?
- Tôi có thể hoàn tác đúng phần đã tạo mà không xóa chính sách của người khác không?
- Tôi đã khôi phục mức log chính xác và giữ lại bằng chứng cần thiết chưa?

Năng lực cần đạt là giải thích được vì sao một gói hoặc một kết nối có kết quả như quan sát, bằng các bằng chứng phù hợp. Gõ thành công một lệnh `limit` mới chỉ là một bước trong quy trình đó.
