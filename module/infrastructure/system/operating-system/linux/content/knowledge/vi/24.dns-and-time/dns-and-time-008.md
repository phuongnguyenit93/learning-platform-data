# Quản lý múi giờ, đồng hồ hệ thống và đồng hồ phần cứng

Một máy Ubuntu hiển thị chậm hơn giờ địa phương bảy tiếng có thể vẫn giữ đúng thời điểm UTC nhưng đang dùng múi giờ khác. Ngược lại, chọn đúng múi giờ không sửa được một đồng hồ hệ thống thực sự lệch bảy tiếng. Đổi nhầm cả hai lớp có thể khiến lỗi trở nên khó giải thích hơn.

Bài này thuộc chương **DNS và thời gian** của module **OPERATING_SYSTEM_LINUX**, lấy Ubuntu làm môi trường quản trị máy trạm và máy chủ. Mục tiêu là phân biệt các đồng hồ và cách hiển thị, đặt múi giờ có chủ đích, đọc và quản lý RTC đúng quy ước, xác định bên đồng bộ thời gian và kiểm chứng sau một sự kiện như reboot hoặc resume.

## 1. Ba thành phần cần quản lý riêng

| Thành phần | Vai trò | Công cụ hoặc dữ kiện |
| --- | --- | --- |
| Đồng hồ hệ thống | Thời điểm hệ điều hành đang dùng cho thời gian lịch | date, CLOCK_REALTIME, trạng thái đồng bộ |
| Múi giờ | Quy tắc chuyển thời điểm thành ngày/giờ hiển thị | /etc/localtime, timedatectl, biến TZ |
| RTC, thường gọi đồng hồ phần cứng | Lưu ngày/giờ qua lúc tắt máy nếu thiết bị/mô hình hỗ trợ | hwclock, thiết bị RTC, firmware/hypervisor |

Đồng hồ hệ thống còn có các loại dùng đo khoảng thời gian như monotonic. Đừng gộp mọi giá trị “time” trong Linux thành một chiếc đồng hồ có cùng hành vi.

### 1.1. Cùng thời điểm có nhiều cách hiển thị

Ví dụ một thời điểm giả định:

~~~text
2026-12-15T03:00:00+00:00
2026-12-15T10:00:00+07:00
~~~

Hai chuỗi có thể biểu diễn cùng một thời điểm. Chênh lệch ở đây là quy tắc hiển thị +07:00, không phải đồng hồ chạy nhanh hơn bảy tiếng.

Đổi múi giờ từ UTC sang một vùng tương ứng không có nghĩa cộng bảy giờ vào thời điểm hệ thống. Nếu bạn dùng set-time để “bù” một khác biệt chỉ do múi giờ, bạn đã đổi cả thời điểm thật mà máy dùng.

### 1.2. UTC và thời gian lịch cục bộ

Linux dùng thời gian hệ thống theo mô hình thời điểm có gốc chuẩn; thư viện và ứng dụng chuyển sang lịch cục bộ theo múi giờ. Múi giờ là chính sách trình bày và diễn giải thời gian, không phải tốc độ chạy của đồng hồ.

Một timestamp nên có offset hoặc ký hiệu UTC rõ. Chuỗi “10:00 ngày 15/12” không đủ để so log của nhiều máy ở nhiều vùng. Với lịch sử, quy tắc múi giờ có thể thay đổi theo ngày; không chỉ lấy một offset hiện tại cộng vào mọi bản ghi cũ.

Tham khảo [tổng quan thời gian trên Linux](https://man7.org/linux/man-pages/man7/time.7.html).

### 1.3. RTC không tự mang đầy đủ thông tin múi giờ

RTC thường lưu các trường ngày/giờ. Bản thân giá trị đọc từ RTC không đủ nói hệ điều hành nên diễn giải nó là UTC hay giờ địa phương. Hệ điều hành và cấu hình quản lý phải thống nhất quy ước đó.

Trên phần cứng có pin dự phòng, RTC có thể tiếp tục chạy lúc máy tắt. Trên VM, RTC có thể là thiết bị ảo do hypervisor cung cấp. Một số máy/guest không có RTC truy cập được theo cách hwclock mong đợi; điều đó không tự có nghĩa toàn bộ đồng hồ hệ thống hỏng.

Tài liệu kernel mô tả RTC và cách nó tham gia khởi tạo thời gian; xem [RTC drivers của Linux](https://docs.kernel.org/admin-guide/rtc.html).

## 2. Hai loại câu hỏi: “mấy giờ?” và “đã trôi qua bao lâu?”

CLOCK_REALTIME phục vụ thời gian lịch. Nó có thể được chỉnh khi quản trị viên hoặc cơ chế đồng bộ sửa thời điểm. Các đồng hồ monotonic phục vụ đo khoảng thời gian theo quy tắc khác; chúng không đơn giản là chuỗi ngày/giờ trên màn hình.

| Mục đích | Cách tiếp cận |
| --- | --- |
| Ghi thời điểm một sự kiện | Timestamp có UTC/offset và ngữ cảnh nguồn |
| Đo một thao tác mất bao lâu | Đồng hồ đo khoảng thời gian phù hợp |
| So log giữa máy | Đồng hồ được đồng bộ, múi giờ/offset rõ |
| Định lịch theo giờ địa phương | Múi giờ và quy tắc lịch của scheduler |
| Kiểm tra lỗi sau suspend | Xem mô hình đồng hồ, nguồn đồng bộ và sự kiện resume |

CLOCK_MONOTONIC không bị các bước đặt giờ lịch làm nhảy theo cùng cách, nhưng không nên mô tả nó là “mọi thời gian kể cả suspend luôn tăng y hệt”. Các loại clock khác nhau có quy tắc khác về suspend và điều chỉnh tần số. Chi tiết có trong [clock_gettime](https://man7.org/linux/man-pages/man2/clock_gettime.2.html).

Với người quản trị, hệ quả thực tế là: một log mang giờ lùi không nhất thiết chứng minh thứ tự thực thi cũng lùi. Cần xem mốc trong cùng boot, số thứ tự hoặc dữ liệu đo khoảng thời gian phù hợp khi điều tra.

## 3. Đọc hiện trạng trước khi thay đổi

### 3.1. Nhóm lệnh quan sát ban đầu

Chạy trong Ubuntu:

~~~bash
timedatectl status
date --iso-8601=seconds
date --utc --iso-8601=seconds
date +%s
ls -l /etc/localtime
readlink -f /etc/localtime
~~~

Các lệnh đọc được chạy lần lượt nên timestamp có thể khác vài giây; đừng so chuỗi phải giống tuyệt đối. Điểm cần nhìn là thời điểm, offset, tên vùng và trạng thái quản lý.

Date với --utc chỉ thay cách hiển thị khi không có tùy chọn đặt giờ. Date +%s cho biểu diễn số giây theo epoch trong mô hình thông thường; số đó vẫn tiến khi thời gian trôi qua. Tham khảo [date](https://man7.org/linux/man-pages/man1/date.1.html).

Nếu timedatectl báo không kết nối được bus, xác định máy đang dùng systemd hay chạy trong container/WSL/môi trường hạn chế. Không tự cài hoặc bật một daemon chỉ để có cùng đầu ra với bài.

### 3.2. Hiểu các trường trạng thái

| Trường thường gặp | Cách đọc |
| --- | --- |
| Local time | Thời gian hệ thống được trình bày theo vùng cục bộ |
| Universal time | Cùng thời điểm được trình bày theo UTC |
| RTC time | Giá trị thời gian liên quan RTC theo cách công cụ hiển thị |
| Time zone | Tên vùng và offset ở thời điểm đang xét |
| System clock synchronized | Chỉ báo về trạng thái đồng bộ hệ thống |
| NTP service | Chỉ báo dịch vụ đồng bộ được quản lý/nhận diện |
| RTC in local TZ | Quy ước RTC có ở local time hay không |

Tên hoặc số trường có thể khác theo phiên bản. Một dòng synchronized yes không tự chứng minh độ chính xác đến microsecond hoặc mọi nguồn thời gian đều đúng. Cần số liệu từ daemon và nguồn được tin cậy nếu bài toán yêu cầu độ chính xác cụ thể.

Không suy rằng NTP service active nghĩa là đồng hồ đã nhận được mẫu tốt. Đó là hai câu hỏi: daemon có chạy không, và hệ thống đã đồng bộ đến mức yêu cầu chưa?

### 3.3. Đọc cấu hình và thiết bị RTC khi có

~~~bash
ls -l /dev/rtc*
cat /etc/adjtime
sudo hwclock --show
~~~

Chỉ dùng trên môi trường có các đối tượng tương ứng. Nếu không có /etc/adjtime hoặc RTC, ghi trạng thái ấy và tiếp tục xác định mô hình máy; không tự tạo tệp rỗng hoặc thiết bị để lệnh hết báo lỗi.

Một lỗi quyền truy cập khác lỗi không có thiết bị. Với nhiều RTC, cần xác định thiết bị đang phục vụ hệ thống trước khi chọn --rtc; không viết lần lượt vào mọi /dev/rtcX.

Dòng cuối của /etc/adjtime thường biểu diễn quy ước UTC hoặc LOCAL của hwclock; tệp còn có dữ liệu liên quan hiệu chỉnh drift. Không chỉnh bừa các số trong tệp để làm đồng hồ “đúng” theo quan sát một lần.

### 3.4. Chú ý cách hwclock hiển thị

`hwclock --show` trình bày kết quả theo giờ cục bộ sau khi diễn giải RTC theo quy ước. Vì vậy, việc output trông giống giờ địa phương không chứng minh RTC đang lưu local time.

Tùy chọn --utc/--localtime của hwclock nói cách **diễn giải hoặc ghi RTC**, không đơn thuần chọn chuỗi hiển thị như date --utc. Chọn sai quy ước có thể làm kết quả đọc hoặc ghi sai nguyên một offset. Xem [hwclock](https://man7.org/linux/man-pages/man8/hwclock.8.html).

Nếu cần đối chiếu cùng định dạng UTC và đã xác nhận RTC lưu UTC, có thể kiểm tra trong môi trường TZ riêng của lệnh:

~~~bash
sudo env TZ=UTC hwclock --show --utc
~~~

Lệnh không đặt giờ; nó đọc RTC theo quy ước đã xác nhận và dùng môi trường hiển thị UTC. Không dùng --utc để ép một RTC thực sự đang lưu local time “trở thành UTC” chỉ bằng phép đọc.

## 4. Múi giờ: cấu hình lâu dài và lựa chọn theo tiến trình

### 4.1. Dùng tên vùng từ dữ liệu có trên máy

~~~bash
timedatectl list-timezones
~~~

Chọn một giá trị có trong danh sách. Ví dụ lab minh họa dùng `Asia/Ho_Chi_Minh` nếu môi trường có vùng đó; đây là dữ kiện bài tập, không suy ra sở thích hoặc vị trí của người sử dụng.

Một tên vùng chứa quy tắc lịch sử và chuyển đổi theo dữ liệu tzdata. Tên viết tắt như CST có thể mơ hồ giữa nhiều vùng. Không lấy một offset “+07” hoặc tên viết tắt bất kỳ thay cho định danh vùng được công cụ yêu cầu.

### 4.2. Tệp /etc/localtime

Trong mô hình systemd, /etc/localtime trỏ tới dữ liệu vùng dưới /usr/share/zoneinfo. Dùng timedatectl set-timezone để công cụ quản lý thay đổi phù hợp, thay vì chép một tệp binary tùy ý rồi bỏ mất định danh vùng.

Một số môi trường có /etc/timezone phục vụ công cụ hoặc cách triển khai riêng. Chỉ sửa một tệp văn bản tên vùng không đủ để kết luận mọi ứng dụng đang dùng vùng ấy; phải xem nguồn thực tế và /etc/localtime. Tham khảo [localtime(5)](https://man7.org/linux/man-pages/man5/localtime.5.html).

### 4.3. Biến TZ chỉ cho một lệnh

Các lệnh sau không đổi múi giờ toàn máy:

~~~bash
TZ=UTC date --iso-8601=seconds
TZ=Asia/Ho_Chi_Minh date --iso-8601=seconds
~~~

Chúng giúp so cùng đồng hồ hệ thống dưới hai cách trình bày. Không thêm sudo và không dùng tùy chọn đặt thời gian. Các lệnh vẫn được chạy ở thời điểm hơi khác nhau.

Nếu một ứng dụng hiển thị khác date của shell, kiểm tra TZ trong môi trường tiến trình, cấu hình ứng dụng, container và dữ liệu vùng của nó. Đổi múi giờ host không tự bảo đảm mọi ứng dụng có policy riêng đổi theo.

## 5. Lab một: đổi múi giờ, giữ nguyên thời điểm

### 5.1. Điều kiện và tiêu chí

Lab dùng VM Ubuntu chạy systemd, có sudo và console. Thời điểm hệ thống đã được kiểm chứng qua nguồn đồng bộ hoặc nguồn thời gian độc lập đáng tin cậy. RTC theo UTC nếu VM có RTC; không đổi chính sách đồng bộ trong ca này.

Mục tiêu là đổi múi giờ hiển thị sang một vùng có trên máy, không đặt lại thời gian lịch. Nếu RTC đang ở local time, timedatectl có thể cập nhật RTC khi đổi vùng; hãy xử lý kế hoạch RTC trước thay vì coi lab này chỉ có tác động hiển thị.

Ghi rõ:

| Mục | Dữ kiện cần giữ |
| --- | --- |
| Vùng ban đầu | Giá trị Timezone thực tế |
| Quy ước RTC | LocalRTC trước thay đổi |
| Đồng bộ | Dịch vụ đang sở hữu và trạng thái ban đầu |
| Ứng dụng liên quan | Scheduler/log/app có policy vùng riêng không |
| Điểm quay lại | Tên vùng ban đầu và nguồn cấu hình quản lý |

Không đổi vùng trên máy chạy các lịch nghiệp vụ quan trọng chỉ để thực hành. Một thay đổi hiển thị vẫn có thể ảnh hưởng cách scheduler hoặc ứng dụng diễn giải lịch theo giờ địa phương.

### 5.2. Ghi hiện trạng và nguồn cấu hình

Trong Bash trên VM:

~~~bash
timedatectl status
timedatectl show --property=Timezone --property=LocalRTC
OLD_ZONE=$(timedatectl show --property=Timezone --value)
printf 'Original zone: %s\n' "$OLD_ZONE"

date --utc --iso-8601=seconds
date --iso-8601=seconds
date +%s
ls -l /etc/localtime
~~~

Ghi tên vùng thật bên ngoài biến shell để console/phiên mới dùng được. Nếu cần backup đối tượng cấu hình theo quy trình lab, lưu đúng loại symlink và nguồn dữ liệu; không chỉ cat tệp binary localtime.

Nếu vùng bị công cụ triển khai quản lý, sửa ở nguồn được chấp thuận để thay đổi tồn tại qua vòng đời. Một lệnh thành công có thể bị công cụ khác ghi lại sau đó.

### 5.3. Đặt vùng đã chọn

Sau khi xác nhận Asia/Ho_Chi_Minh có trong list-timezones và phù hợp mục tiêu lab:

~~~bash
sudo timedatectl set-timezone Asia/Ho_Chi_Minh
~~~

Đọc lại:

~~~bash
timedatectl status
timedatectl show --property=Timezone
readlink -f /etc/localtime
date --iso-8601=seconds
date --utc --iso-8601=seconds
date +%s
~~~

Giờ cục bộ và offset phải phù hợp vùng đã chọn. UTC phải tiếp tục tiến bình thường; epoch chỉ thay đổi theo thời gian trôi qua, không nhảy thêm một offset do đổi vùng trong điều kiện ca này.

Đừng yêu cầu epoch trước/sau bằng nhau vì các phép đọc không đồng thời. Hãy xem độ chênh có phù hợp thời gian thực hiện và không có bước đặt giờ khác hay không.

### 5.4. Kiểm tra ứng dụng và hoàn tác vùng

Đọc log với định dạng có offset/UTC nếu cần đối chiếu. Kiểm tra scheduler hoặc ứng dụng theo tài liệu của chính nó. Một tiến trình có thể giữ dữ liệu vùng/cache hoặc dùng TZ riêng; không restart mọi dịch vụ theo thói quen.

Để trả vùng ban đầu khi biến còn đúng:

~~~bash
sudo timedatectl set-timezone "$OLD_ZONE"
timedatectl show --property=Timezone
date --iso-8601=seconds
date --utc --iso-8601=seconds
~~~

Nếu mở phiên mới, gán lại OLD_ZONE bằng tên đã ghi trước. Không truyền giá trị rỗng hoặc một vùng suy đoán. Hoàn tác múi giờ là trả chính sách hiển thị; nó không đồng nghĩa lùi đồng hồ về timestamp đã chụp từ nhiều phút trước.

## 6. Đồng bộ tự động: xác định chủ sở hữu trước khi chỉnh tay

### 6.1. Một máy có thể có nhiều cơ chế liên quan

Nguồn tác động có thể gồm:

- systemd-timesyncd.
- chrony hoặc một dịch vụ NTP khác.
- Hypervisor/guest agent trong VM.
- Cơ chế khởi tạo thời gian lúc boot.
- Quản trị viên chạy lệnh đặt giờ.
- Runtime của một môi trường đặc biệt.

Không suy dịch vụ mặc định chỉ từ tên Ubuntu. Bản phát hành, image cloud và lựa chọn cài đặt có thể khác. Việc có một command trên đĩa cũng chưa chứng minh daemon đó đang sở hữu đồng hồ.

Các lệnh quan sát thường dùng:

~~~bash
systemctl is-active systemd-timesyncd
systemctl is-active chrony
timedatectl show --property=NTP --property=NTPSynchronized
~~~

Một unit không tồn tại hoặc không chạy cần được hiểu theo môi trường. Nếu VM có guest agent, đọc chính sách đồng bộ của nền tảng; không tắt một thành phần chỉ vì thấy hai tên dịch vụ trong danh sách.

### 6.2. Dùng công cụ đúng daemon

Nếu systemd-timesyncd đang quản lý:

~~~bash
timedatectl timesync-status
journalctl -b -u systemd-timesyncd --no-pager -n 80
~~~

Timesync-status dành cho timesyncd, không phải công cụ tổng hợp mọi daemon NTP. Timesyncd có thể lưu mốc thời gian để giúp boot sau không bắt đầu từ một thời điểm quá cũ, kể cả hệ thống không có RTC pin; đó không đồng nghĩa mọi lần boot đã đạt độ chính xác yêu cầu. Xem [systemd-timesyncd](https://www.freedesktop.org/software/systemd/man/latest/systemd-timesyncd.service.html).

Nếu chrony đã được cài và đang sử dụng:

~~~bash
chronyc tracking
chronyc sources -v
~~~

Đọc trạng thái nguồn và số liệu tracking theo phiên bản. Đây là lệnh quan sát, không yêu cầu cài thêm chrony hoặc chạy một daemon thứ hai. Tham khảo [chronyc](https://chrony-project.org/doc/4.8/chronyc.html).

Đối với bài này, phần đồng bộ dùng để xác lập độ tin cậy và bên quản lý; cấu hình NTP server, kiểm soát step/slew hay thiết kế nguồn chính xác là phạm vi cần kế hoạch riêng.

### 6.3. Set-ntp không có nghĩa “đồng bộ ngay”

Timedatectl set-ntp điều khiển các dịch vụ đồng bộ đã được hệ thống nhận diện; nó không bảo đảm chọn đúng mọi daemon tùy chỉnh và không chứng minh đã nhận được mẫu thời gian tốt.

Bật một dịch vụ rồi thấy active cần được theo sau bằng kiểm tra nguồn và độ lệch. Không lặp bật/tắt nhiều dịch vụ nếu không biết dịch vụ nào đang quản lý. Cũng không đặt tay rồi để một daemon không được kiểm soát lập tức ghi lại theo chính sách khác mà chưa tính đến.

Một số cơ chế sửa thời gian từ từ, một số có thể thực hiện bước nhảy trong điều kiện được cấu hình. Đặt giờ lịch nhảy lùi hoặc tiến có thể ảnh hưởng log, token, xác thực, lịch chạy và hệ thống phân tán. Chọn cửa sổ phù hợp khi thật sự cần sửa thời điểm.

## 7. RTC: chọn UTC hay local time có chủ đích

### 7.1. Ưu tiên thống nhất UTC khi môi trường cho phép

Với Linux, giữ RTC theo UTC thường làm mô hình rõ hơn khi chuyển múi giờ hoặc qua quy tắc DST. Local time trong RTC có những vấn đề khi đổi vùng hoặc chuyển giờ mùa hè; systemd khuyến nghị giữ UTC nếu có thể.

Trong máy dual boot, hai hệ điều hành dùng cùng RTC phải thống nhất quy ước. Nếu một bên coi số 10:00 trong RTC là UTC còn bên kia coi là giờ địa phương, việc chuyển hệ điều hành có thể tạo sai lệch nguyên offset. Không chữa bằng đặt tay lại mỗi lần boot.

Việc thay quy ước của một hệ điều hành chưa chứng minh bên còn lại đã được thay. Lập kế hoạch ở cả hai phía theo tài liệu nền tảng, thay vì dùng một thay đổi Linux để suy ra trạng thái của Windows hoặc firmware.

### 7.2. Phân biệt nhãn quy ước với nội dung đang đúng

Hai câu hỏi riêng:

1. Cấu hình nói RTC được giữ theo UTC hay local?
2. Giá trị thực tế trong RTC có đúng theo quy ước ấy ở thời điểm hiện tại không?

Dòng UTC trong adjtime không tự làm một RTC đang chứa local time trở thành đúng. Ngược lại, sửa ba chữ LOCAL thành UTC bằng editor chỉ thay cách diễn giải, không bảo đảm giá trị đã được chuyển tương ứng.

Phương án an toàn cần chọn một đồng hồ đáng tin làm nguồn rồi đồng bộ đúng chiều, không chỉ sửa nhãn.

### 7.3. Chuyển sang RTC UTC từ một hệ thống đã đúng

Điều kiện của ca RTC riêng:

- Máy có RTC phù hợp và được phép ghi.
- Thời điểm hệ thống đã kiểm chứng đúng.
- Đã xác định chính sách của daemon/hypervisor và các hệ điều hành khác.
- Có console và cửa sổ bảo trì nếu cần.
- Không có một thành phần khác sẽ ghi ngược theo quy ước cũ.

Khi mục tiêu là giữ RTC theo UTC và dùng hệ thống đang đúng làm nguồn:

~~~bash
sudo timedatectl set-local-rtc 0
~~~

Theo cơ chế của timedatectl, mặc định thao tác này đồng bộ RTC từ đồng hồ hệ thống đồng thời cập nhật chính sách. Kiểm tra ngay:

~~~bash
timedatectl status
timedatectl show --property=LocalRTC
cat /etc/adjtime
sudo hwclock --show
~~~

Không thêm --adjust-system-clock theo thói quen: tùy chọn ấy đảo chiều liên quan đến hệ thống, lấy RTC để đồng bộ lại system clock theo quy ước mới. Nếu RTC chưa đáng tin, bạn có thể đưa giá trị sai vào hệ thống. Xem [timedatectl và set-local-rtc](https://www.freedesktop.org/software/systemd/man/latest/timedatectl.html).

Không cần chạy tiếp nhiều lệnh ghi RTC chỉ để “chắc hơn”. Khi thay quy ước, kiểm tra thêm lúc khởi động theo kế hoạch của nền tảng; trạng thái kernel, firmware và bên ghi RTC phải thống nhất. Đừng khởi động lại ngay khi chưa xác định dữ liệu nguồn cho lần boot tới.

### 7.4. Chiều của các lệnh hwclock

| Thao tác | Chiều dữ liệu | Mức thay đổi |
| --- | --- | --- |
| `hwclock --show` | RTC → output | Đọc |
| `hwclock --systohc` | System clock → RTC | Ghi RTC |
| `hwclock --hctosys` | RTC → system clock | Đặt lại thời gian hệ thống |
| `hwclock --set` | Giá trị được cung cấp → RTC | Ghi RTC theo đối số/quy ước |
| `timedatectl set-time` | Timestamp → system clock và RTC theo cơ chế công cụ | Không chỉ đổi hiển thị |

Cách nhớ systohc là “system to hardware clock”; hctosys là chiều ngược lại. Chỉ chọn chiều sau khi xác định nguồn nào đúng.

Ví dụ thao tác ghi theo UTC khi system clock đã đúng, môi trường cho phép và đây là thao tác được kế hoạch chọn:

~~~bash
sudo hwclock --systohc --utc
~~~

Đây là lựa chọn quản lý RTC trong một ca đã xác định, không phải lệnh chạy thêm bắt buộc sau set-local-rtc hoặc set-time. Nó có thể cập nhật dữ liệu adjtime theo cơ chế hwclock. Không thêm --update-drift nếu chưa thực hiện một quy trình hiệu chuẩn thích hợp.

Không dùng hctosys để chữa mọi khác biệt trong lúc một hệ thống làm việc đang chạy. Nó có thể làm thời gian nhảy và đưa dữ liệu RTC không đáng tin vào system clock. Tài liệu hwclock lưu ý rõ hạn chế của chiều này trên hệ thống đang hoạt động.

### 7.5. RTC có thể được cập nhật tự động

Một số cấu hình đồng bộ kernel/NTP có thể cập nhật RTC định kỳ; nền tảng khác có cơ chế khác. Vì vậy không lập một cron gọi hwclock liên tục khi chưa biết thành phần nào đang ghi RTC.

RTC chậm lại sau shutdown cũng có thể liên quan firmware, pin, hypervisor hoặc quy ước dual boot. Một lần systohc làm đúng hiện tại chưa chứng minh nguyên nhân đã được xử lý.

## 8. Đặt thời điểm thủ công: ca riêng, không phải bước sửa múi giờ

### 8.1. Khi nào cần?

Đặt tay có thể phù hợp với một lab cô lập/offline hoặc giai đoạn đưa đồng hồ quá sai về gần nguồn tin cậy để cơ chế đồng bộ tiếp tục làm việc. Nếu nguồn đồng bộ đang hoạt động đúng, không cần đặt tay định kỳ.

Trước khi đặt, phải biết:

- Thời điểm hiện tại đáng tin được lấy từ đâu.
- Máy có đang được daemon hoặc hypervisor chỉnh giờ không.
- Có ứng dụng nào không chấp nhận bước nhảy thời gian không.
- Lệnh được chọn có ghi RTC hay chỉ system clock.
- Sau thao tác, ai sẽ tiếp tục quản lý thời gian.

Không dùng timestamp cố định trong bài làm “giờ hiện tại”. Khi đọc bài ở thời điểm khác, giá trị ví dụ đã cũ.

### 8.2. Quy trình cho lab timesyncd đã xác định

Ca này độc lập với lab múi giờ. Nó giả định VM lab không chạy workload quan trọng; timesyncd là dịch vụ duy nhất trong danh sách đồng bộ được quản lý, đang bật theo chính sách ban đầu; không có guest agent tranh đặt thời gian.

Ghi vùng, RTC policy, thời điểm UTC và trạng thái timesyncd. Sau khi có nguồn thời gian độc lập, nếu cần tạm dừng đồng bộ để đặt tay:

~~~bash
sudo timedatectl set-ntp false
systemctl is-active systemd-timesyncd
timedatectl show --property=NTP --property=NTPSynchronized
~~~

Chỉ dùng bước này trong đúng giả định của ca; không áp dụng lên một máy chưa rõ daemon. Xác nhận dịch vụ đã dừng như kế hoạch. Không tiếp tục nếu một cơ chế khác vẫn đang điều khiển đồng hồ.

Nhập thời điểm UTC **hiện tại** từ nguồn tin cậy, theo dạng năm-tháng-ngày giờ:phút:giây và hậu tố UTC. Ví dụ thao tác tương tác trong Bash:

~~~bash
read -r -p 'Nhap thoi diem UTC hien tai (YYYY-MM-DD HH:MM:SS UTC): ' TRUSTED_UTC
date --date="$TRUSTED_UTC" --utc --iso-8601=seconds
~~~

Dòng date ở đây chỉ diễn giải và hiển thị chuỗi nhập; nó không đặt đồng hồ. Dừng nếu chuỗi rỗng, thiếu dữ kiện, không parse được hoặc không khớp nguồn. Không dùng các từ tương đối như yesterday, today hay +7h cho một thao tác sửa thời điểm cần chính xác.

Sau khi đọc lại và xác nhận dữ liệu vừa nhập là thời điểm cần đặt ở lúc thực hiện:

~~~bash
sudo timedatectl set-time "$TRUSTED_UTC"
date --utc --iso-8601=seconds
timedatectl status
~~~

Thời gian trôi giữa việc đọc nguồn, nhập và thực thi; nhập tay không cung cấp độ chính xác như một hệ thống đồng bộ được thiết kế tốt. Set-time còn cập nhật RTC theo cơ chế công cụ, nên không coi đây chỉ là sửa một biến hiển thị.

Cú pháp timestamp có thể ghi rõ UTC thay vì mặc định vùng cục bộ; xem [systemd.time](https://www.freedesktop.org/software/systemd/man/latest/systemd.time.html).

### 8.3. Trả quyền quản lý cho chính sách ban đầu

Trong đúng ca timesyncd ban đầu đã bật:

~~~bash
sudo timedatectl set-ntp true
systemctl is-active systemd-timesyncd
timedatectl timesync-status
date --utc --iso-8601=seconds
~~~

Nếu lab đang offline, daemon có thể hoạt động nhưng chưa đồng bộ được. Ghi “chưa có nguồn đồng bộ” thay vì đánh dấu synchronized. Khi có mạng/nguồn trở lại, kiểm tra số liệu và trạng thái thực tế.

Trên môi trường dùng chrony hoặc cơ chế khác, phục hồi dịch vụ và chính sách ấy, không chuyển mặc định sang timesyncd. Nếu ban đầu không dùng đồng bộ tự động, không tự bật một dịch vụ ngoài yêu cầu.

### 8.4. Hoàn tác thời gian không phải chép một timestamp cũ

Với tên vùng, có thể đặt lại đúng giá trị cũ. Với thời điểm, một timestamp chụp trước thay đổi đã trở thành quá khứ sau khi bạn làm việc một lúc.

Khi thao tác đặt tay sai, mục tiêu phục hồi là trở về **thời điểm hiện tại đúng** và bên quản lý đúng, không phải lùi máy về ảnh chụp giờ cũ. Đối chiếu lại nguồn tin cậy, tính thời gian đã trôi nếu cần và dùng quy trình của môi trường.

Tương tự, backup adjtime giúp phục hồi cấu hình/hồ sơ khi phù hợp nhưng không khôi phục giá trị RTC đang tiếp tục chạy. Không chép tệp rồi kết luận mọi đồng hồ đã về đúng.

## 9. Nhật ký, lịch chạy và quy tắc vùng

### 9.1. Đọc log theo UTC khi so nhiều máy

Ví dụ chỉ đọc journal hiện tại:

~~~bash
journalctl -b --utc -o short-iso --no-pager -n 50
journalctl -b -o short-monotonic --no-pager -n 50
~~~

UTC giúp so các thời điểm theo cùng quy chiếu; định dạng monotonic giúp xem tiến trình sự kiện trong cùng boot theo cách khác. Không dùng số monotonic của hai lần boot hoặc hai máy như chúng có chung mốc.

Đổi múi giờ hiển thị không có nghĩa dữ liệu sự kiện cũ đã được sửa lại thời điểm. Nếu từng đặt system clock sai, cần ghi mốc sửa và giải thích đoạn log chịu ảnh hưởng. Xem [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Với log của ứng dụng, kiểm tra nó lưu UTC, offset hay chuỗi local không kèm vùng. Đọc cùng một file dưới một timezone mới có thể không tự sửa mọi chuỗi local mà ứng dụng đã ghi.

### 9.2. DST và lịch theo giờ địa phương

Trong vùng có DST, có những thời điểm lịch cục bộ bị lặp hoặc không xuất hiện vào ngày chuyển đổi. Hệ quả tùy scheduler và ứng dụng: một lịch theo “02:30 local” cần được giải thích theo quy tắc của hệ thống lập lịch.

Không hứa cron, systemd timer và scheduler ứng dụng xử lý giống nhau. Nếu lịch là quan trọng, kiểm tra trên đúng công cụ, vùng và ngày liên quan. Với công việc muốn chạy theo UTC, khai báo rõ UTC khi công cụ hỗ trợ.

Dữ liệu IANA tzdata được cập nhật vì quy tắc vùng/offset có thể thay đổi theo quyết định quản lý. Khi luật vùng đổi, cần quy trình cập nhật gói dữ liệu phù hợp, không lấy một offset cứng để sửa mọi máy. Tham khảo [IANA Time Zone Database](https://www.iana.org/time-zones).

### 9.3. Thời điểm đúng nhưng ứng dụng vẫn sai

Một ứng dụng có thể dùng TZ riêng, dữ liệu vùng được đóng gói riêng hoặc cache đã đọc khi khởi động. Container có filesystem /etc/localtime khác host. Một ứng dụng cũng có thể lưu dữ liệu lịch theo vùng nghiệp vụ riêng.

Kiểm tra:

1. Thời điểm UTC của host có đúng không.
2. Host dùng vùng nào.
3. Môi trường tiến trình có TZ không.
4. Ứng dụng được cấu hình vùng/lịch nào.
5. Dữ liệu đã lưu có offset hoặc ngữ cảnh vùng không.

Không đặt system clock thêm một offset chỉ để một ứng dụng hiển thị đúng. Làm vậy có thể khiến TLS, token, xác thực và các ứng dụng khác sai thời điểm.

## 10. VM, container và lỗi sau reboot/resume

### 10.1. Máy ảo

VM có thể nhận thời gian từ RTC ảo lúc boot, từ daemon trong guest và từ tính năng của hypervisor/guest agent. Suspend, snapshot hoặc di chuyển VM có thể tạo các sự kiện cần kiểm tra lại.

Không mặc định bật mọi nguồn sẽ chính xác hơn. Xác định chính sách của nền tảng và daemon, tránh các thành phần tác động theo cách xung đột. Nếu thời gian đúng sau NTP nhưng sai ngay sau boot, cần thu thập trạng thái sớm trước khi đồng bộ che hiện tượng.

Snapshot phục vụ học tập cần được dùng có chủ đích: khi phục hồi, trạng thái dữ liệu ứng dụng và cách lấy lại giờ hiện tại đều cần xét. Không coi một timestamp nằm trong snapshot là nguồn thời gian hiện tại.

### 10.2. Container và namespace

Nhiều container chia sẻ đồng hồ realtime của kernel host. Tên namespace không tự bảo đảm mỗi container có một CLOCK_REALTIME riêng có thể đặt độc lập; Linux time namespace hỗ trợ các loại clock cụ thể. Xem [time namespaces](https://man7.org/linux/man-pages/man7/time_namespaces.7.html).

Vì vậy, không cấp quyền đặt giờ hoặc chạy lệnh sửa system time trong container để chữa khác biệt hiển thị. Có thể chỉ cần sửa vùng/TZ ở môi trường ứng dụng, còn thời điểm phải được quản lý ở host phù hợp.

Nếu container không có /dev/rtc, không tạo thiết bị giả hoặc mount RTC host vào chỉ để hwclock chạy. Mục tiêu là xác định mô hình thời gian, không bắt mọi môi trường trông giống một máy vật lý.

### 10.3. Phần cứng thật hoặc dual boot

Khi giờ RTC thay đổi bất thường sau mất điện, xem pin, firmware và khả năng giữ giờ của thiết bị. Khi sai nguyên offset sau chuyển hệ điều hành, xem quy ước UTC/local của các bên.

Một độ lệch vài giây tăng dần theo thời gian gợi ý bài toán khác với một bước nhảy đúng bảy giờ. Nhưng đây chỉ là dấu hiệu khoanh vùng; phải so với nguồn tham chiếu và chu kỳ sự kiện thực tế.

Không đặt một cron “cộng lại bảy giờ sau boot”. Nó có thể chạy cả khi hệ thống đã đúng và đưa máy sang sai thời điểm.

## 11. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Cần kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Local time lệch nguyên offset, UTC đúng | Timezone, TZ ứng dụng | Sửa lớp hiển thị đúng phạm vi |
| Local và UTC cùng sai thời điểm | Nguồn đồng bộ, system clock, boot/hypervisor | Xác định nguồn tin cậy trước đặt giờ |
| UTC đúng, RTC khác | Quy ước RTC, cách hwclock hiển thị, bên ghi RTC | Đối chiếu đúng thang thời gian trước ghi |
| hwclock trông như local dù LocalRTC=no | Output local sau diễn giải | Không tự kết luận RTC policy sai |
| Sau reboot sai rồi một lúc tự đúng | RTC/boot source và đồng bộ sau boot | Ghi trạng thái sớm, sửa nguồn khởi tạo |
| Sau dual boot sai nguyên offset | Hai hệ điều hành hiểu RTC khác nhau | Thống nhất quy ước và kiểm chứng cả hai |
| NTP active nhưng chưa synchronized | Nguồn, kết nối, log daemon | Kiểm tra mẫu/nguồn; không chỉ trạng thái unit |
| timesync-status lỗi nhưng chrony chạy | Công cụ dành cho daemon khác | Dùng tracking/sources của chrony nếu đúng môi trường |
| Một app sai, date đúng | TZ/config/cache của app | Kiểm tra trong tiến trình/container |
| Không có /dev/rtc trong guest | Mô hình nền tảng và thiết bị | Ghi giới hạn; không tự tạo RTC |
| Đặt tay xong lại đổi | Daemon/hypervisor vẫn điều khiển | Xác định chủ sở hữu, phục hồi chính sách |
| Log trông lùi thời gian | Bước đặt giờ, vùng/offset, boot | Đối chiếu UTC và dữ liệu monotonic phù hợp |

Bảng gợi ý nơi điều tra, không thay cho bằng chứng. Trước/sau mỗi thay đổi, ghi cùng định dạng và nguồn. Nếu đồng hồ hệ thống chưa đúng, những mốc do chính nó ghi cũng cần được chú thích về độ tin cậy.

## 12. Bài thực hành và câu hỏi

### Bài thực hành A — Chỉ đổi vùng

Dùng VM có thời điểm đã xác minh và RTC UTC nếu có. Ghi vùng ban đầu, local/UTC, epoch và trạng thái đồng bộ. Đổi sang một vùng có trên máy, đọc lại rồi hoàn tác.

Cần chứng minh:

- Timezone thay đúng ý định.
- Local/UTC biểu diễn cùng thời điểm theo quy tắc vùng.
- Epoch tiến theo thời gian làm việc, không nhảy thêm một offset do đặt tay.
- Dịch vụ đồng bộ và RTC policy được giữ theo kế hoạch.
- Nguồn cấu hình vùng đúng sau quyết định giữ/bỏ.

Không dùng lệnh set-time trong ca A.

### Bài thực hành B — Quan sát RTC

Ca độc lập, có RTC hợp lệ. Ghi timedatectl, adjtime và hwclock show; giải thích quy ước cùng cách hiển thị. Chỉ thực hiện thao tác ghi RTC nếu nguồn system clock đã được kiểm chứng và kế hoạch lab yêu cầu.

Nếu môi trường không có RTC, nộp bằng chứng về giới hạn đó và mô hình thời gian thay thế. Không tạo đầu ra thành công giả của hwclock.

### Câu 1 — Hai chuỗi có cùng thời điểm không?

So sánh:

~~~text
2026-12-15T04:30:00+00:00
2026-12-15T11:30:00+07:00
~~~

Có cần đặt đồng hồ hệ thống thêm bảy giờ để chuyển cách hiển thị thứ nhất sang thứ hai không?

### Câu 2 — Đọc RTC theo sai quy ước

Một RTC thực tế lưu 04:00 UTC. Hệ điều hành lại diễn giải số ấy là 04:00 local trong một vùng +07:00. Thời điểm được suy ra sẽ lệch theo hướng nào so với UTC đúng?

Đây là mô hình tính toán, không phải yêu cầu thực hiện hctosys.

### Câu 3 — Chọn chiều đồng bộ

System clock đã được xác minh đúng bằng nguồn đáng tin; RTC sai. Nên dùng chiều nào nếu kế hoạch cho phép cập nhật RTC? Vì sao không dùng hctosys trong ca này?

### Câu 4 — Hoàn tác sau đặt giờ sai

Lúc 10:00, bạn ghi lại system time rồi sau đó thực hiện một thao tác đặt giờ sai. Hai mươi phút thực đã trôi. Có nên đặt lại đúng timestamp 10:00 đã ghi để gọi là hoàn tác không?

### Câu 5 — Một ứng dụng khác vùng host

Host hiển thị theo UTC, ứng dụng nghiệp vụ hiển thị theo một vùng +07:00 và có cấu hình TZ riêng. Cả hai cùng thời điểm đúng. Có phải bắt buộc đổi timezone host để chúng hiện giống nhau không?

### Câu 6 — Trạng thái đồng bộ

Timesyncd active nhưng chưa có nguồn phản hồi; timedatectl chưa báo synchronized. Có thể đánh dấu thời gian đã đồng bộ chỉ vì unit active không? Cần báo cáo điều gì?

## 13. Gợi ý tự đối chiếu

### Câu 1

Hai chuỗi biểu diễn cùng thời điểm: 11:30 ở +07:00 tương ứng 04:30 UTC. Không cộng bảy giờ vào system clock. Chọn cách trình bày/múi giờ đúng, rồi đối chiếu UTC.

### Câu 2

Diễn giải 04:00 local ở +07:00 tương ứng 21:00 UTC của ngày trước, tức chậm bảy giờ so với 04:00 UTC đúng. Lỗi nằm ở quy ước và/hoặc dữ liệu cần được đồng bộ theo nguồn đúng; không chỉ ở chuỗi hiển thị.

### Câu 3

Chọn chiều system → RTC, chẳng hạn thao tác systohc với quy ước đã xác định hoặc thao tác quản lý tương ứng đã chọn. Hctosys là RTC → system; nó đưa nguồn đang sai vào đồng hồ đang đúng.

Không chạy nhiều lệnh ghi cùng lúc để “đồng bộ hai chiều”. Chọn một nguồn tốt và một đích cần sửa.

### Câu 4

Không. Timestamp cũ không còn là thời điểm hiện tại. Mục tiêu là lấy lại thời điểm đúng hiện tại và nguồn quản lý đúng. Hai mươi phút đã trôi cần được xét theo nguồn tin cậy, không dùng bản chụp 10:00 như giá trị bất biến để khôi phục.

### Câu 5

Không bắt buộc. Đây có thể là chính sách đúng: host dùng UTC cho vận hành, app dùng vùng nghiệp vụ để trình bày/lập lịch. Cần ghi rõ offset và yêu cầu của ứng dụng, không đặt sai thời điểm để làm hai chuỗi giống nhau.

### Câu 6

Chưa thể đánh dấu đồng bộ. Ghi daemon active, trạng thái chưa synchronized, khả năng tiếp cận nguồn và log/độ lệch nếu có. Phải kiểm tra kết quả đồng bộ theo yêu cầu, không chỉ việc tiến trình đã khởi động.

## 14. Tiêu chí hoàn thành và báo cáo

| Thành phần | Bằng chứng cần có |
| --- | --- |
| Thời điểm hệ thống | UTC hiện tại, nguồn tham chiếu và giới hạn độ chính xác |
| Múi giờ | Tên vùng, localtime/TZ liên quan, cách hiển thị |
| RTC | Có thiết bị hay không, quy ước UTC/local, giá trị được diễn giải đúng |
| Bên quản lý | Daemon/hypervisor/cơ chế khác đã xác định |
| Thay đổi | Đúng lớp mục tiêu, đúng chiều dữ liệu, có điều kiện trước ghi |
| Kiểm chứng | Đọc lại ngay và sau sự kiện phù hợp nếu thuộc yêu cầu |
| Phục hồi | Trả policy đúng; phục hồi thời điểm hiện tại từ nguồn tin cậy |
| Giới hạn | Phần chưa có nguồn, RTC hoặc phép thử được ghi rõ |

Không cần ghi RTC nếu bài toán chỉ là chọn múi giờ. Không cần đổi vùng nếu thời điểm hệ thống mới là phần sai. Một báo cáo tốt giải thích được lớp nào đã thay, lớp nào được dùng làm nguồn và vì sao phép kiểm tra cho thấy kết quả đúng.
