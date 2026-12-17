# Nghiệm thu máy Ubuntu vừa cấp phát bằng danh sách kiểm tra có kết quả mong đợi, bằng chứng và tiêu chí hoàn tác

## 1. Mục tiêu và giới hạn của bài thực hành

Máy vừa đăng nhập được chưa đủ điều kiện bàn giao. Nghiệm thu phải trả lời: **đây có đúng máy đã yêu cầu, trạng thái có đúng thiết kế, kết quả có kiểm chứng lại được, và khi thử nghiệm thất bại sẽ quay về đâu?**

Bài thuộc chương **Thực hành tổng hợp** của OPERATING_SYSTEM_LINUX. Người học kết hợp kiến thức về bản phân phối, bản LTS, nhân Linux, lưu trữ, APT, Snap, Netplan, quyền quản trị và nhật ký để lập biên bản cho một máy Ubuntu mới.

Sau bài này, bạn có thể:

- Chuyển một yêu cầu cấp phát thành các phép kiểm tra có điều kiện đạt rõ ràng.
- Ghi riêng **mong đợi**, **quan sát thực tế**, **bằng chứng**, **kết luận**.
- Phân biệt lỗi máy với lỗi công cụ kiểm tra hoặc thiếu quyền quan sát.
- Đặt cổng dừng trước sửa mạng, SSH, firewall, gói và trước khởi động lại.
- Từ chối bàn giao khi còn lỗi bắt buộc, đồng thời giữ đủ chứng cứ để xử lý.

**Đây là tài liệu thực hành, không phải báo cáo triển khai.** Không có lệnh nào trong bài được thực thi trên một máy thật để tạo ra kết quả minh họa. Chỉ chạy các lệnh trong máy lab được giao và trong phạm vi đã được cho phép. Các bước sửa, reboot và khôi phục là quy trình có điều kiện, không phải lệnh phải chạy ngay.

## 2. Hợp đồng nghiệm thu phải có trước khi mở terminal

Không lấy trạng thái hiện có làm trạng thái chuẩn. Ví dụ, máy đang dùng DHCP không có nghĩa DHCP đúng thiết kế; máy có cổng 8080 đang mở không có nghĩa dịch vụ đó được phép tồn tại.

Trước khi kiểm tra, cần chốt:

1. Mã tài nguyên từ nền tảng cấp phát, tên máy, vai trò, người nhận bàn giao.
2. Bản Ubuntu, kiến trúc, dòng kernel và danh mục image được duyệt.
3. CPU, RAM, đĩa, phân vùng, filesystem, mức trống tối thiểu.
4. Cấu hình mạng dự kiến, DNS, đồng bộ giờ, đầu mối quản lý cấu hình.
5. Tài khoản quản trị, cách xác thực, phạm vi cổng được phép.
6. Nguồn APT, phần mềm bắt buộc, danh mục Snap, chính sách cập nhật.
7. Các phép thử được phép, cửa sổ reboot và cách truy cập console cứu hộ.
8. Điểm khôi phục, chủ thể được quyền kích hoạt, mất dữ liệu tối đa cho phép.

Thiếu một giá trị bắt buộc thì đánh dấu BLOCKED cho phép thử liên quan. Không tự chọn IP, tự nâng sang LTS khác hay cài thêm công cụ để làm cho checklist có màu xanh.

### Hồ sơ lab dùng xuyên suốt bài

**Toàn bộ tài nguyên, thời điểm và kết quả ở hồ sơ này là dữ liệu tổng hợp do bài học đặt ra.** Đây là một máy duy nhất, mã LAB-U24-01. Các địa chỉ 192.0.2.0/24 và tên miền dưới .example chỉ dùng làm dữ kiện minh họa; khi thực hành cần mạng lab cô lập đã được giảng viên cấu hình tương ứng, không áp dụng nguyên xi lên mạng thật.

| Hạng mục | Yêu cầu được duyệt của LAB-U24-01 |
|---|---|
| Vai trò | Máy chủ Ubuntu mới, chưa có workload hay dữ liệu người dùng |
| Định danh | Resource ID VM-LAB-017, hostname lab-u24-01 |
| Hệ điều hành | Ubuntu Server 24.04 LTS, VERSION_ID=24.04, kiến trúc x86_64 |
| Kernel | Dòng GA generic 6.8.0-*-generic; gói linux-generic và gói image của kernel đang chạy phải ở trạng thái cài hoàn chỉnh |
| Tài nguyên | 2 vCPU; RAM cấp phát 4 GiB, MemTotal do kernel nhận ít nhất 3,5 GiB; đĩa ảo ít nhất 40 GiB |
| Lưu trữ | / là ext4, rw, dung lượng ít nhất 30 GiB; Available ít nhất 20 GiB; inode trống ít nhất 20%; không có lỗi I/O chưa xử lý |
| Mạng | Interface ens3, MAC 52:54:00:12:34:56; IPv4 tĩnh 192.0.2.20/24; default route qua 192.0.2.1 |
| Nguồn cấu hình | Netplan, renderer networkd; bộ cấp phát quản lý /etc/netplan/60-lab.yaml; không có nguồn ghi đè khác |
| IPv6 | Link-local được phép; không được có địa chỉ global hay default route IPv6 trong profile này |
| DNS và HTTPS | DNS duy nhất 192.0.2.53; repo.lab.example trả A=192.0.2.10; GET https://repo.lab.example/health trả HTTP 200 và nội dung ok; CA lab đã được cấp sẵn |
| Thời gian | UTC; systemd-timesyncd là nguồn đồng bộ của profile; NTPSynchronized=yes trong vòng 5 phút sau khi mạng sẵn sàng |
| Quản trị | User ops có quyền sudo đã duyệt; SSH bằng khóa; cấm đăng nhập root, password và keyboard-interactive |
| Mặt phẳng truy cập | TCP 22 chỉ từ máy quản trị 192.0.2.50/32; máy thử âm 192.0.2.90 không được kết nối TCP 22; ngoài SSH không có listener ứng dụng công khai |
| Firewall | UFW active, mặc định deny incoming, allow outgoing; không có luật allow rộng hơn phạm vi quản trị; kiểm tra cả IPv4/IPv6 |
| Phần mềm | Có openssh-server, ufw, unattended-upgrades, curl và linux-generic; không có ứng dụng Snap trong danh mục được phép |
| Cập nhật | Chỉ nguồn APT của image đã duyệt; có bằng chứng cập nhật chỉ mục thành công trong 24 giờ trước nghiệm thu; không còn gói cần nâng theo chỉ mục đó; không có hold chưa phê duyệt |
| Tự động cập nhật | Chính sách cập nhật bảo mật được bật; lịch timer được ghi nhận; không còn giao dịch APT/Snap dang dở hoặc lỗi chưa xử lý |
| Boot và nhật ký | Không có unit failed chưa phê duyệt; không có lỗi kernel/lưu trữ nghiêm trọng chưa giải thích; nhật ký còn tra cứu được qua một lần reboot thử |
| Reboot thử | Được phép tối đa một lần trong vòng lab; máy phải trở lại quản trị được trong 180 giây, địa chỉ và cấu hình không đổi |
| Khôi phục | Console hypervisor đã được thử; checkpoint S0 trước thay đổi, có xác nhận thử phục hồi trên bản clone; chưa có dữ liệu nghiệp vụ |
| Quyền sửa | Người nghiệm thu chỉ quan sát; mọi sửa cấu hình phải được người phụ trách lab duyệt riêng sau khi xem sai lệch |

Các ngưỡng dung lượng, 24 giờ, 5 phút và 180 giây là **tiêu chuẩn của lab này**, không phải mặc định bắt buộc của Ubuntu. Khi đổi sang Ubuntu Desktop, bản ARM hoặc profile dùng NetworkManager/chrony, phải thay hợp đồng và phép kiểm tra tương ứng.

## 3. Mô hình quyết định: PASS, FAIL, BLOCKED và N/A

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| PASS | Có bằng chứng hợp lệ và quan sát đáp ứng đầy đủ điều kiện đã chốt | ens3 đúng MAC, IP/prefix, route và DNS |
| FAIL | Đã đo được kết quả trái yêu cầu | DNS thực tế là .54 thay vì .53 |
| BLOCKED | Chưa thể kết luận do thiếu quyền, công cụ, dữ kiện hoặc điều kiện thử | Không có máy thử ở nguồn bị cấm |
| N/A | Hợp đồng xác nhận phép thử không áp dụng và có lý do | Không kiểm Secure Boot nếu profile VM không yêu cầu |

Không biến “command not found”, “permission denied”, timeout của công cụ hay tệp chứng cứ trống thành PASS. N/A cần lý do và người phê duyệt, không dùng để bỏ qua lỗi.

Quyết định cuối cùng:

- **ACCEPT**: mọi phép thử bắt buộc PASS, bằng chứng đủ, reboot và đường cứu hộ đã được xác nhận theo hợp đồng.
- **HOLD**: có FAIL hoặc BLOCKED bắt buộc. Máy chưa được nhận workload.
- **ACCEPT WITH EXCEPTION**: chỉ dùng nếu quy trình tổ chức cho phép, ngoại lệ có người chịu trách nhiệm, biện pháp giảm rủi ro và hạn xử lý. Bài lab này không cho miễn DNS, SSH, firewall hoặc khôi phục.

Không tính tỷ lệ phần trăm để bù một lỗi truy cập nghiêm trọng bằng nhiều mục nhỏ đã đạt.

## 4. Tổ chức chứng cứ trước khi kiểm tra

### 4.1. Mỗi phép thử cần giữ những gì?

Một bản ghi tối thiểu gồm:

~~~text
Mã kiểm tra:
Resource ID / hostname / nguồn chạy phép thử:
Thời điểm bắt đầu, kết thúc theo UTC:
Boot ID:
Yêu cầu mong đợi và đơn vị:
Lệnh / phương pháp / phiên bản công cụ nếu cần:
Quan sát thực tế:
Exit code:
Đường dẫn chứng cứ:
Kết luận PASS | FAIL | BLOCKED | N/A:
Sai lệch / người xử lý / hạn xử lý:
Cổng sửa hoặc hoàn tác liên quan:
~~~ 

Boot ID lấy từ /proc/sys/kernel/random/boot_id giúp phân biệt hai lần khởi động. Không trộn kết quả trước và sau reboot mà không gắn nhãn.

Giữ cả stdout và stderr. Một ảnh chụp “active” thiếu hostname và thời điểm khó dùng để truy vết. Một file log có mã băm chỉ giúp phát hiện nội dung bị đổi kể từ lúc tính băm; nó không tự chứng minh ai thu thập hay kết quả là đúng.

### 4.2. Mẫu thu thập trong Bash

Chỉ chạy khi được cấp quyền thu thập chứng cứ trên máy lab. Đoạn dưới tạo thư mục chứng cứ trong home và không sửa cấu hình hệ thống. Các lệnh đọc vẫn có thể sinh log xác thực, DNS cache hoặc lưu lượng mạng; “quan sát” không đồng nghĩa hệ thống hoàn toàn không phát sinh ghi.

~~~bash
umask 077
EVID="$HOME/acceptance/LAB-U24-01/$(hostname -s)/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$EVID"
export LC_ALL=C

capture() {
    local test_id="$1"
    shift
    {
        printf 'START_UTC='
        date -u +%FT%TZ
        printf 'HOST='
        hostname -s
        printf 'BOOT_ID='
        cat /proc/sys/kernel/random/boot_id
        printf 'COMMAND='
        printf ' %q' "$@"
        printf '\n'
        "$@"
        local rc=$?
        printf '\nEXIT_CODE=%s\n' "$rc"
        printf 'END_UTC='
        date -u +%FT%TZ
    } > "$EVID/$test_id.txt" 2>&1
    return "$rc"
}
~~~

Đây là hàm ghi bằng chứng, **không phải bộ chấm tự động**. Mỗi lệnh trả mã lỗi vẫn cần đọc nội dung. Không bật set -e nếu mục tiêu là tiếp tục thu thập các mục độc lập sau một lỗi đã ghi nhận. Không truyền mật khẩu, token, private key hay URL chứa thông tin đăng nhập vào capture.

Các lệnh sudo -n bên dưới cần quyền đã được cấp và phiên xác thực phù hợp. Nếu cần, người học tự xác thực bằng sudo -v ở terminal; không ghi mật khẩu vào tài liệu. Thiếu quyền thì ghi BLOCKED, không nới sudoers.

Chứng cứ có thể chứa IP nội bộ, tài khoản và cấu hình. Giữ bản gốc ở nơi hạn chế quyền, chỉ chia sẻ bản đã rà soát và che dữ liệu nhạy cảm. Không sao chép private key, /etc/shadow, dữ liệu cloud-init user-data hay credential của kho gói để làm bằng chứng.

## 5. Danh sách kiểm tra nghiệm thu

Bảng sau là **phiếu trống để thực hiện**, không phải kết quả đã đạt. Điền cột quan sát bằng giá trị đo được, không sao chép cột mong đợi.

| ID | Kiểm tra và kết quả mong đợi | Quan sát thực tế | Bằng chứng tối thiểu | Khi không đạt |
|---|---|---|---|---|
| A01 | Resource ID đúng VM-LAB-017; hostname đúng; Ubuntu 24.04, x86_64 | Chưa đo | Phiếu cấp phát đối chiếu console + A01a/b/c | HOLD; xác minh đúng tài nguyên trước mọi thay đổi |
| A02 | Hoàn tất cấp phát; cloud-init không còn running/error nếu image dùng nó | Chưa đo | A02, trạng thái nền tảng | HOLD; chờ/điều tra, không reset cloud-init |
| A03 | 2 vCPU, RAM và đĩa đạt ngưỡng; root ext4 rw, dung lượng và inode đạt | Chưa đo | A03a đến A03f | HOLD; lỗi I/O hoặc root read-only phải dừng mọi sửa tự phát |
| A04 | Kernel đúng dòng được duyệt; gói kernel hoàn chỉnh; không còn yêu cầu reboot chưa xử lý | Chưa đo | A04a/b/c | HOLD; không tự xóa kernel hoặc nâng LTS |
| A05 | ens3 đúng MAC, IP/prefix, route, DNS; không có IPv6 ngoài profile; HTTPS nội bộ hợp lệ | Chưa đo | A05a đến A05g, nguồn Netplan | HOLD; dùng cổng G1 trước sửa mạng |
| A06 | UTC, NTPSynchronized=yes sau thời hạn 5 phút; đúng nguồn đồng bộ | Chưa đo | A06a/b, thời điểm mạng sẵn sàng | HOLD; không chỉnh tay giờ để che lỗi |
| A07 | ops có sudo đúng hợp đồng; SSH khóa hoạt động; cấu hình hiệu lực cấm root/password/keyboard-interactive | Chưa đo | A07a đến A07d, phiên SSH mới từ .50 | HOLD; cổng G1 trước sửa truy cập |
| A08 | Listener và firewall khớp danh mục; .50 vào được, .90 không vào TCP 22 | Chưa đo | A08a/b, hai transcript từ client được chỉ định | HOLD; không reset firewall |
| A09 | Không unit failed chưa duyệt; không lỗi boot/kernel/lưu trữ nghiêm trọng còn mở | Chưa đo | A09a đến A09d, bảng phân loại lỗi | HOLD hoặc ngoại lệ đúng quy trình; không xóa trạng thái lỗi trước thu thập |
| A10 | Gói bắt buộc hoàn chỉnh, nguồn APT đã duyệt, chỉ mục mới trong 24 giờ; không hold/nâng cấp tồn đọng trái hợp đồng | Chưa đo | A10a đến A10f + log cập nhật chỉ mục | HOLD; cổng G2 trước giao dịch gói |
| A11 | Không ứng dụng Snap ngoài danh mục; lịch/changes đã ghi nếu có snapd | Chưa đo | A11a/b/c hoặc căn cứ không áp dụng | HOLD khi có snap/giao dịch không rõ |
| A12 | Cập nhật bảo mật tự động bật theo chính sách và lịch phù hợp | Chưa đo | A12a/b + cấu hình nguồn cập nhật đã rà soát | HOLD; không lấy timer active làm chứng cứ duy nhất |
| A13 | Console và S0 đã xác minh, reboot được duyệt, không có giao dịch dở | Chưa đo | Phiếu G0/G3, ID checkpoint, biên bản thử clone | BLOCKED; không reboot |
| A14 | Sau reboot đúng hạn: boot ID mới, cấu hình còn đúng, SSH/DNS/giờ/firewall/gói đạt và có log boot trước | Chưa đo | Bộ chứng cứ vòng R2 + kết quả đo từ client | HOLD; cổng G4 nếu cần khôi phục |

### 5.1. A01–A04: đúng máy, đúng image, tài nguyên và kernel

~~~bash
capture A01a cat /etc/os-release
capture A01b hostnamectl
capture A01c uname -m

capture A02 cloud-init status --long

capture A03a lscpu
capture A03b free -b
capture A03c lsblk -b -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
capture A03d findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS
capture A03e df -B1 /
capture A03f df -i /

capture A04a uname -r
capture A04b dpkg-query -W -f='${binary:Package}\t${db:Status-Abbrev}\t${Version}\n' linux-generic "linux-image-$(uname -r)"
capture A04c ls -l /run/reboot-required /run/reboot-required.pkgs
~~~

Đối chiếu resource ID ở nền tảng với console và phiếu cấp phát; hostname tự khai báo không đủ chứng minh đúng VM. Với /, đọc cả dung lượng total, cột Available và đơn vị. free -b đo byte; đừng so trực tiếp với số GiB chưa quy đổi. 1 GiB = 1.073.741.824 byte.

Nếu image không dùng cloud-init thì A02 cần căn cứ từ hồ sơ image và bằng chứng bộ cấp phát thay thế đã hoàn thành. Không cài cloud-init để thỏa một phép kiểm tra. Trạng thái done cũng phải xem chi tiết lỗi, cảnh báo và mã thoát. Tài liệu chính thức mô tả status --long và --wait; không gọi --wait từ chính runcmd của cloud-init vì có thể tự chờ chính nó. [Cloud-init: giao diện dòng lệnh](https://docs.cloud-init.io/en/24.1/reference/cli.html), [Cloud-init: chẩn đoán](https://docs.cloud-init.io/en/24.1/howto/debugging.html).

Không coi /run/reboot-required vắng mặt là bằng chứng tuyệt đối rằng mọi tiến trình đều đã dùng thư viện/kernel mới. Lệnh ls trên tệp không tồn tại trả mã khác 0; ghi rõ đó là “marker vắng mặt”, không phải tự động FAIL. Nếu marker có mặt thì phải xử lý theo cổng reboot trước bàn giao.

Tên kernel đang chạy và gói đã cài là hai dữ kiện khác nhau. Máy có thể cài kernel mới nhưng vẫn đang boot kernel cũ. Đối chiếu chúng với danh mục image được duyệt, không so với một số phiên bản lấy ngẫu nhiên trên Internet. Nghiệm thu Ubuntu 24.04 không cho phép tự chuyển sang bản LTS khác; nâng release là một thay đổi riêng có chuẩn bị và đường khôi phục. [Ubuntu: nâng cấp Ubuntu Server](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/).

Không chạy benchmark ghi đĩa, fsck trên filesystem đang mount hoặc stress CPU để “kiểm tra thêm” trong phạm vi bài này.

### 5.2. A05: kiểm tra mạng theo lớp, không chỉ ping

~~~bash
capture A05a ip -br link
capture A05b ip -br address
capture A05c ip route show
capture A05d ip -6 route show
capture A05e sudo -n netplan get
capture A05f resolvectl status
capture A05g resolvectl query --type=A repo.lab.example
capture A05h getent ahostsv4 repo.lab.example
capture A05i curl --fail --show-error --silent --connect-timeout 5 --max-time 10 https://repo.lab.example/health
~~~

Gắn thêm A05h/i vào cùng hàng A05 trong phiếu. Trình tự suy luận:

1. Link và MAC khớp NIC được cấp phát chưa?
2. IP/prefix và đường ra có đúng không? Có nhiều default route ngoài thiết kế không?
3. Netplan hợp nhất có khớp trạng thái đang chạy không?
4. Resolver thực tế của ens3 là .53 chưa?
5. DNS có trả đúng bản ghi qua resolver không?
6. Đường phân giải của ứng dụng qua NSS có đúng không?
7. Kết nối HTTPS có kiểm chứng chứng thư và trả đúng nội dung không?

getent có thể dùng /etc/hosts theo cấu hình NSS, vì vậy một kết quả đúng không thay thế hoàn toàn kiểm tra DNS. Ping một địa chỉ IP chỉ phản ánh một phần đường mạng; không chứng minh DNS hay HTTPS hoạt động. Không dùng curl -k để biến lỗi chứng thư thành PASS. resolvectl status cho biết cấu hình resolver theo link; query kiểm tra truy vấn tên. [Ubuntu manpage: resolvectl](https://manpages.ubuntu.com/manpages/noble/man1/resolvectl.1.html).

Netplan get trả cấu hình hợp nhất, nhưng đó vẫn là **ý định cấu hình**, chưa phải bằng chứng runtime hay bằng chứng cấu hình còn nguyên sau reboot. Kiểm tra danh sách tệp liên quan dưới /etc/netplan, /run/netplan và /lib/netplan trong phạm vi được cấp quyền; tệp trùng tên và thứ tự hợp nhất có thể thay đổi kết quả. Xác định cloud-init hoặc bộ quản lý nào sẽ ghi lại cấu hình khi boot. Không ghi đè 60-lab.yaml chỉ vì đó là tệp đầu tiên nhìn thấy. [Netplan: get](https://netplan.readthedocs.io/en/1.0/netplan-get/), [Netplan: cấu trúc tệp cấu hình](https://github.com/canonical/netplan/blob/main/doc/structure-id.md).

Trong profile Ethernet của lab, bản Netplan đã rà soát có thể dùng làm chứng cứ hạn chế quyền. Với máy có Wi-Fi/VPN, cấu hình có thể chứa bí mật; chỉ thu thập phần không nhạy cảm cần thiết.

### 5.3. A06: thời gian là điều kiện để tin vào log

~~~bash
capture A06a timedatectl show -p Timezone -p NTP -p NTPSynchronized
capture A06b timedatectl timesync-status
~~~

Mong đợi: Timezone=UTC, NTP=yes, NTPSynchronized=yes; nguồn và trạng thái timesyncd phù hợp profile. Nếu mới có mạng, ghi thời điểm và đợi tối đa 5 phút của hợp đồng rồi đo lại, không kết luận từ một lần đọc quá sớm. Lỗi đồng bộ có thể làm sai thứ tự log và kiểm tra TLS.

timesync-status là phép xem trạng thái systemd-timesyncd. Máy dùng chrony cần công cụ của chrony và tiêu chuẩn phù hợp; không bật thêm daemon thứ hai để “sửa” phép kiểm tra. [Ubuntu manpage: timedatectl](https://manpages.ubuntu.com/manpages/noble/man1/timedatectl.1.html).

### 5.4. A07–A08: quyền quản trị, SSH và phạm vi truy cập

Thực hiện bằng user ops đã được giao:

~~~bash
capture A07a id ops
capture A07b sudo -l
capture A07c sudo -n /usr/sbin/sshd -t
capture A07d sudo -n /usr/sbin/sshd -T -C user=ops,addr=192.0.2.50,host=admin.lab.example,laddr=192.0.2.20,lport=22

capture A08a sudo -n ss -lntup
capture A08b sudo -n ufw status verbose
capture A08c systemctl status ssh.socket ssh.service --no-pager
~~~

A07c mong đợi không có lỗi cú pháp và exit code 0. A07d cần đối chiếu cấu hình hiệu lực: permitrootlogin no, passwordauthentication no, kbdinteractiveauthentication no, pubkeyauthentication yes. Nếu có Match cho các nguồn/tài khoản khác, đánh giá thêm các ngữ cảnh được hợp đồng yêu cầu; chỉ một ngữ cảnh ops không chứng minh chính sách root hay mọi Match đều an toàn.

Đừng chỉ grep một dòng trong sshd_config vì drop-in và Match có thể khiến kết luận sai. Tài liệu Ubuntu hướng dẫn kiểm tra cấu hình bằng sshd -t và cảnh báo mất truy cập khi sửa SSH từ xa. [Ubuntu: OpenSSH server](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

Trên Ubuntu có thể dùng ssh.socket để kích hoạt SSH theo kết nối. Vì vậy ssh.service đang inactive trước kết nối đầu tiên chưa đủ để kết luận SSH hỏng. Xem socket, listener và thử đăng nhập thật bằng một phiên mới. Không đổi kiểu kích hoạt chỉ để trạng thái service nhìn giống tài liệu cũ. [Ubuntu: SSH socket activation](https://discourse.ubuntu.com/t/sshd-now-uses-socket-based-activation-ubuntu-22-10-and-later/30189).

Từ máy quản trị .50 có khóa hợp lệ và host key đã được xác minh qua kênh console đáng tin cậy:

~~~bash
ssh -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=yes ops@192.0.2.20 'id -un; hostname -s; cat /proc/sys/kernel/random/boot_id'
~~~

Lưu transcript kèm thời gian và địa chỉ nguồn. Mong đợi user ops, hostname đúng và boot ID trùng bằng chứng trên server. Không tắt kiểm tra host key; một host key đổi bất ngờ có thể là nhầm VM hoặc một vấn đề cần điều tra.

Từ máy thử âm .90 do nhóm lab sở hữu, dùng phép kết nối cùng đích TCP 22 trong phạm vi được phép. Mong đợi không thiết lập được kết nối TCP. **Lỗi xác thực SSH không phải PASS cho phép thử chặn mạng**, vì TCP đã tới server. Timeout đơn lẻ cũng chưa chứng minh UFW là lớp đã chặn: cần đối chiếu đường mạng, luật UFW, firewall nền tảng và log/counter được cho phép.

Rà soát các listener wildcard 0.0.0.0 và [::], UDP và IPv6; DNS stub loopback là loại khác với cổng ứng dụng công khai. UFW active chưa đảm bảo phạm vi đúng, nhất là khi có firewall/security group bên ngoài hoặc nền tảng container. Bài lab chưa có container; nếu xuất hiện phải giải thích sai lệch, không bỏ qua. [Ubuntu: firewall và UFW](https://ubuntu.com/server/docs/how-to/security/firewalls/).

### 5.5. A09: boot, dịch vụ và nhật ký

~~~bash
capture A09a systemctl is-system-running
capture A09b systemctl --failed --no-pager
capture A09c sudo -n journalctl -b -p warning --no-pager -o short-iso-precise
capture A09d sudo -n journalctl -k -b -p warning --no-pager -o short-iso-precise
capture A09e sudo -n journalctl --list-boots --no-pager
~~~

Đọc danh sách failed và từng log quan trọng trước khi kết luận. systemctl is-system-running có thể trả degraded khi có unit failed; mã thoát khác 0 là tín hiệu cần giải thích, không phải lỗi thu thập để che đi. active và enabled cũng khác nhau: một cái phản ánh trạng thái hiện tại, một cái phản ánh cấu hình kích hoạt. [Systemd: systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Lọc warning của journalctl lấy cả mức nghiêm trọng cao hơn. Các bộ lọc -b và -k lần lượt giới hạn boot hiện tại và thông điệp kernel. Không có dòng ở bộ lọc này không chứng minh toàn bộ hệ thống không có lỗi. [Systemd: journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Phân loại mỗi thông báo: ảnh hưởng nghiệm thu, nguyên nhân đã biết, chứng cứ hỗ trợ, người chịu trách nhiệm và kết luận. I/O error, filesystem chuyển read-only hay lỗi mạng bắt buộc không thể được xếp “cảnh báo thông thường” chỉ để hoàn tất phiếu.

Không chạy reset-failed, vacuum log hay reboot để làm sạch bảng trước khi giữ bằng chứng. Máy mới có thể chỉ có log của boot hiện tại; A14 mới kiểm tra yêu cầu lưu qua reboot.

### 5.6. A10–A12: APT, Snap và chính sách cập nhật

~~~bash
capture A10a dpkg-query -W -f='${binary:Package}\t${db:Status-Abbrev}\t${Version}\n' openssh-server ufw unattended-upgrades curl linux-generic
capture A10b sudo -n dpkg --audit
capture A10c apt-cache policy
capture A10d apt-mark showhold
capture A10e apt list --upgradable
capture A10f apt-get -s upgrade

capture A12a apt-config shell UpdateLists APT::Periodic::Update-Package-Lists SecurityUpdates APT::Periodic::Unattended-Upgrade
capture A12b systemctl list-timers --all --no-pager apt-daily.timer apt-daily-upgrade.timer
~~~

Trong lab, dpkg --audit mong đợi không báo vấn đề; ở output dpkg-query, gói bắt buộc phải có trạng thái ii (được yêu cầu cài và đã cài hoàn chỉnh), không chỉ có tên trong cơ sở dữ liệu. Kiểm tra origin/suite trong apt-cache policy, đối chiếu danh mục kho được duyệt. Không bật nguồn lạ hay bỏ xác minh chữ ký để kiểm tra thành công. APT và dpkg có vai trò khác nhau trong quản lý gói Ubuntu. [Ubuntu: quản lý gói](https://ubuntu.com/server/docs/how-to/software/package-management/).

apt-get -s upgrade là mô phỏng giao dịch, không thực hiện nâng gói. Tuy nhiên cả mô phỏng và apt list đều dựa vào chỉ mục đang có. Kết quả “không có gói cần nâng” từ chỉ mục cũ không đạt tiêu chuẩn 24 giờ. Phải đính kèm thời điểm, log và kết quả thành công của lần làm mới chỉ mục từ quy trình cấp phát; mtime của một tệp đơn lẻ không đủ.

Nếu thiếu bằng chứng mới, ghi BLOCKED. sudo apt update ghi lại cache và gọi ra kho, nên chỉ thực hiện khi được duyệt cho bước này. Không ghép nó với upgrade. Gói held, phased hoặc bị giữ lại phải được giải thích, không ép nâng để đạt số 0. Danh sách gói cần nâng rỗng cũng không phải chứng nhận máy không có lỗ hổng.

Với A12, giá trị UpdateLists và SecurityUpdates dự kiến là 1 theo profile. Cần rà soát nguồn được cho phép, blacklist và log lần chạy thực tế; timer có lịch chưa chứng minh chính sách hay lần chạy thành công. Không khởi động một lần cập nhật trong khi đang nghiệm thu chỉ để có log. [Ubuntu: cập nhật tự động](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

Nếu snapd có trong image, thu thập:

~~~bash
capture A11a snap list --all
capture A11b snap refresh --time
capture A11c snap changes
~~~

Không có Snap ứng dụng là kết quả hợp lệ của profile này; không cài hello-world để tạo một danh sách. Nếu lệnh snap không tồn tại, đối chiếu image có cho phép thiếu snapd hay không. Nếu daemon lỗi, không gọi đó là “không có snap”.

Lịch refresh và giao dịch Snap độc lập với APT. Ghi revision/channel nếu profile khác cho phép Snap; rà soát change Doing/Error chưa giải quyết. snap refresh không có --time là hành động cập nhật, không thay thế cho lệnh quan sát. [Snap: quản lý cập nhật](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

## 6. Cổng dừng, sửa có kiểm soát và hoàn tác

**FAIL không tự động cho phép sửa hoặc restore.** Người nghiệm thu giữ bằng chứng, ghi HOLD và đề xuất cách xử lý. Với máy mới chưa có dữ liệu, có thể cấp phát lại dễ hơn vá thủ công, nhưng vẫn phải xác minh đúng tài nguyên và sự chấp thuận.

### G0. Trước mọi thay đổi

Chỉ mở cổng khi có đủ:

- Xác nhận đúng VM-LAB-017, đúng người phụ trách và phạm vi thay đổi.
- Chứng cứ vòng ban đầu đã lưu ra nơi không bị mất cùng VM.
- Console hypervisor truy cập được, có tài khoản cứu hộ phù hợp.
- ID và thời điểm S0 rõ ràng; phạm vi chứa đĩa boot, đĩa liên quan và cấu hình nền tảng đã biết.
- Có bằng chứng phục hồi S0 trên clone; clone không trùng IP/định danh với máy đang hoạt động.
- Không có giao dịch gói đang chạy, không có dữ liệu mới cần bảo toàn.
- Có tiêu chí thành công, giới hạn thời gian, tín hiệu kích hoạt hoàn tác và người quyết định.

Snapshot VM không thay cho mọi loại backup; nó không tự phục hồi DNS bên ngoài, security group hay dữ liệu ở dịch vụ khác. Với máy đã nhận dữ liệu, restore có thể làm mất thay đổi mới; bài này không cấp quyền thực hiện việc đó.

### G1. Sửa Netplan, SSH hoặc firewall

Áp dụng khi sai lệch thuộc A05/A07/A08:

1. Duyệt một thay đổi nhỏ ở nguồn cấu hình có thẩm quyền, không vá riêng trạng thái runtime.
2. Giữ bản cấu hình cũ và danh sách tệp trước sửa, kể cả tệp sẽ thêm/xóa; xác nhận quyền sở hữu và quyền tệp.
3. Giữ phiên quản trị hiện có, mở console và chuẩn bị client .50 để thử phiên mới.
4. Với Netplan, kiểm tra sinh cấu hình trước khi áp dụng. netplan generate tạo cấu hình backend nên không phải phép đọc thuần túy trong vòng nghiệm thu ban đầu.
5. Nếu thiết kế tương thích, dùng netplan try --timeout 120 trong lượt thay đổi đã duyệt; chỉ xác nhận khi IP, route, DNS và phiên SSH mới đều đạt.
6. Với SSH, kiểm tra cú pháp và ngữ cảnh hiệu lực trước khi kích hoạt cấu hình đúng theo service/socket đang dùng. Với firewall, giữ đường quản trị hợp lệ trước khi thu hẹp luật.
7. Nếu mất truy cập, sai route/DNS hoặc phiên mới không vào được trong cửa sổ đã định: dừng, dùng console và phục hồi bộ cấu hình trước thay đổi theo quy trình đã duyệt.

Không coi netplan try là phao cứu hộ chắc chắn. Tài liệu chính thức yêu cầu kiểm tra lại việc hoàn nguyên sau timeout/hủy vì có các vấn đề đã biết; hỗ trợ hoàn tác còn phụ thuộc cấu hình. Sau thất bại phải xác minh **cả tệp trên đĩa lẫn runtime** đã trở về trạng thái trước thử. [Netplan: try và giới hạn hoàn tác](https://netplan.readthedocs.io/en/stable/netplan-try/).

Không chạy ufw reset, tắt firewall toàn bộ hay đóng phiên SSH đang sống để “test lại”. Hoàn tác G1 chỉ khôi phục trạng thái trước thay đổi; nếu trạng thái đó vốn FAIL thì máy vẫn HOLD, không được gọi là đã nghiệm thu.

### G2. Sửa gói hoặc kernel

Chỉ thực hiện bằng phiếu thay đổi riêng có danh sách gói, phiên bản, nguồn, mô phỏng giao dịch và kế hoạch reboot nếu cần. Nếu mô phỏng định gỡ thành phần mạng/SSH/kernel ngoài dự kiến, dừng trước khi áp dụng.

Không mặc định apt downgrade hay snap revert sẽ khôi phục mọi cấu hình và dữ liệu của ứng dụng. Với máy trắng của lab, nếu giao dịch làm hệ thống không boot hoặc sai image nghiêm trọng, phương án được duyệt có thể là khôi phục S0/cấp phát lại. Phải giữ bằng chứng lỗi và kiểm tra lại từ A01, không chỉ mục gói đã sửa.

### G3. Trước reboot nghiệm thu

Không reboot khi A01–A12 còn FAIL/BLOCKED bắt buộc, trừ khi reboot là bước khắc phục đã duyệt riêng. Trước reboot thử A14:

- A01–A12 đã đạt ở trạng thái trước boot; mọi thay đổi đã được ghi nhận.
- G0/A13 đạt, giao dịch gói hoàn tất, có người theo dõi console.
- Ghi boot ID, thời điểm và kết quả các phép quản trị từ client .50.
- Bắt đầu đo từ client độc lập khi gửi yêu cầu reboot đã duyệt, không đo bằng uptime của server.
- Chốt hạn 180 giây và cách xử lý nếu hết hạn.

Sau reboot, lấy boot ID mới và chạy lại A01, A03–A12 ở phần liên quan, thử truy cập .50/.90, xem journal --list-boots. Không dùng file trước boot làm bằng chứng cho lần sau.

### G4. Khi phải khôi phục

| Tín hiệu | Quyết định cần làm | Điều kiện xác nhận hoàn tác xong |
|---|---|---|
| Đổi mạng/SSH/firewall làm mất quản trị | Dùng console, khôi phục bộ cấu hình đã lưu; không thử thêm nhiều thay đổi cùng lúc | Phiên SSH mới từ .50 hoạt động, luật/DNS/route/tệp khớp trạng thái trước thay đổi; lưu bộ chứng cứ riêng |
| Sau reboot quá 180 giây chưa quản trị được | HOLD; xem console, trạng thái nền tảng và log; người phụ trách quyết định khôi phục nếu đủ điều kiện | Máy boot từ điểm duyệt, đúng tài nguyên, không phát sinh mất dữ liệu ngoài phạm vi |
| Kernel/image không boot hoặc root hỏng | Không xóa kernel/chạy sửa đĩa tùy tiện; giữ log và trình phương án S0/cấp phát lại | A01–A14 được kiểm lại; không có IP trùng, host key thay đổi được xác minh đúng quy trình |
| Phát hiện có dữ liệu mới ngoài giả định “máy trắng” | Dừng restore, bảo toàn dữ liệu và xin quyết định mới | Có phương án dữ liệu được duyệt; không dùng S0 cũ để ghi đè một cách tự động |

Nếu bản khôi phục vẫn không quản trị được hoặc tiêu chí xác minh chưa đủ, ghi ROLLBACK FAILED/BLOCKED và chuyển người phụ trách. “Đã bấm restore” không phải kết quả khôi phục thành công.

## 7. Bài tập: lập biên bản cho LAB-U24-01

### 7.1. Đề bài

Giả sử bạn nhận đúng hồ sơ ở mục 2. Bộ chứng cứ giả lập vòng R1 có các dữ kiện sau:

~~~text
Thời điểm kiểm tra: 2026-11-20, 09:00–09:12 UTC
Resource console: VM-LAB-017
Boot ID R1: 9a8b7c6d-1111-4222-8333-0123456789ab

OS: ID=ubuntu, VERSION_ID=24.04; hostname lab-u24-01; arch x86_64
Cấp phát: cloud-init done; không error/degraded
Tài nguyên: 2 vCPU; MemTotal 3,82 GiB; disk 40 GiB
Root: ext4, rw, total 34 GiB, Available 26 GiB; inode trống 96%
Kernel: thuộc 6.8.0-*-generic; gói image đang chạy và linux-generic installed
Marker reboot-required: không tồn tại

ens3: MAC 52:54:00:12:34:56, 192.0.2.20/24
Default IPv4: via 192.0.2.1 dev ens3
IPv6: chỉ link-local; không default route
Netplan get và resolvectl status đều báo DNS 192.0.2.54
resolvectl query repo.lab.example: timeout, không có A record
curl /health: không phân giải được tên, exit 6

Giờ: UTC, NTP=yes, NTPSynchronized=yes
ops: sudo đúng danh mục; sshd -t exit 0
sshd hiệu lực: root/password/keyboard-interactive no; public key yes
SSH từ .50: thành công; từ .90: TCP không thiết lập được, khớp luật/log firewall
UFW active, incoming deny, outgoing allow, allow SSH chỉ từ .50/32
Listener: SSH theo profile và DNS stub loopback; không cổng ứng dụng thừa
ssh.socket active; một ảnh chụp trước kết nối đầu tiên có ssh.service inactive

systemctl --failed: 0 unit; log không có lỗi nghiêm trọng chưa xử lý
APT: gói bắt buộc installed; dpkg --audit không báo lỗi
Lần làm mới chỉ mục thành công: 08:50 UTC cùng ngày, đúng nguồn được duyệt
Không có gói cần nâng theo chỉ mục đó; không hold
Chính sách cập nhật và timer khớp hồ sơ
Snap: không cài ứng dụng; không giao dịch Doing/Error
Console và S0: đã có biên bản kiểm chứng trên clone
Reboot nghiệm thu: chưa thực hiện
~~~

Đây là dữ liệu tóm tắt để làm bài trên giấy; khi thực hành, mỗi dòng phải dẫn tới file output gốc. Không dùng đoạn giả lập này thay chứng cứ của máy thật.

Yêu cầu:

1. Điền kết luận từng ID, chỉ ra vì sao chưa thể ACCEPT.
2. Xác định ảnh chụp ssh.service inactive có đủ để báo lỗi không.
3. Viết đề xuất thay đổi tối thiểu, người duyệt, giới hạn thời gian và đường hoàn tác.
4. Nêu chính xác phép thử phải làm lại sau sửa và sau reboot.
5. Viết hai dòng kết luận: trạng thái hiện tại và điều kiện được bàn giao.

Dừng ở đây trước khi xem phần tự đối chiếu.

## 8. Tự đối chiếu: một quy trình xử lý đầy đủ

### 8.1. Quyết định từ vòng R1

| ID | Quan sát giả lập | Kết luận |
|---|---|---|
| A01 | Định danh, Ubuntu và kiến trúc khớp | PASS |
| A02 | Cấp phát hoàn tất, không lỗi được báo | PASS |
| A03 | CPU/RAM/đĩa/root/inode đạt ngưỡng | PASS |
| A04 | Kernel đúng dòng, gói hoàn chỉnh, không marker reboot | PASS trong phạm vi dữ kiện; không suy diễn bảo đảm mọi bản vá |
| A05 | DNS .54 trái yêu cầu .53, DNS và HTTPS thất bại | FAIL |
| A06 | UTC và đồng bộ đạt | PASS |
| A07 | sudo, cấu hình hiệu lực, phiên khóa từ .50 đạt | PASS |
| A08 | Listener, luật và thử dương/âm khớp | PASS |
| A09 | Không failed unit hoặc lỗi nghiêm trọng còn mở | PASS |
| A10 | Gói, kho và chỉ mục 08:50 đủ mới, không tồn đọng | PASS |
| A11 | Không Snap ngoài danh mục hoặc giao dịch lỗi | PASS |
| A12 | Chính sách và lịch được đối chiếu | PASS |
| A13 | Console và S0 đã kiểm chứng | PASS về sẵn sàng khôi phục; chưa mở G3 do A05 lỗi |
| A14 | Chưa reboot nghiệm thu | BLOCKED |

**Kết luận R1: HOLD.** A05 là lỗi bắt buộc và A14 chưa hoàn tất. Không reboot chỉ để xem lỗi DNS có tự hết không. ssh.service inactive trong ảnh trước kết nối không tạo thêm FAIL vì socket, listener và phiên mới đã chứng minh SSH hoạt động đúng profile.

Hai bằng chứng đồng thuận giữa Netplan hợp nhất và resolver runtime cho thấy sai lệch ở cấu hình DNS đang dùng, chưa đủ để khẳng định ai đã ghi sai. Cần xem nguồn cấu hình được quản lý; không kết luận gói resolver hỏng rồi cài lại.

### 8.2. Đề xuất sửa, chưa phải hành động đã thực hiện

~~~text
Phiếu: LAB-U24-01-CHG-01
Người duyệt: phụ trách lab
Phạm vi: sửa DNS .54 thành .53 tại nguồn cấu hình đã được xác minh;
         đồng bộ nguồn bộ cấp phát để không ghi sai lại khi boot.
Không đổi: IP, prefix, gateway, renderer, SSH, firewall, release, kernel.
Chuẩn bị: giữ R1 ngoài VM; xác nhận S0, console, bộ tệp Netplan trước sửa.
Kiểm tra trước áp dụng: nội dung diff và sinh cấu hình không lỗi.
Thử có kiểm soát: cửa sổ netplan try 120 giây nếu cấu hình hỗ trợ.
Điều kiện xác nhận: runtime dùng .53; DNS A=.10; HTTPS 200/ok;
                   phiên SSH mới từ .50 hoạt động, route không đổi.
Kích hoạt hoàn tác: mất quản trị hoặc bất kỳ điều kiện xác nhận nào không đạt.
Cách hoàn tác: dùng console khôi phục bộ cấu hình trước thử theo quy trình duyệt;
              kiểm chứng runtime và tệp, không chỉ chờ timeout.
Sau hoàn tác: giữ HOLD vì cấu hình trước sửa vẫn có lỗi DNS.
~~~

Nếu chưa được duyệt CHG-01, công việc dừng ở báo cáo HOLD; không có bước sửa ngầm.

### 8.3. Vòng R2 giả lập của cùng một ca

Để hoàn thiện ví dụ, giả sử CHG-01 đã được duyệt và người phụ trách thực hiện thành công. Các số liệu dưới đây **vẫn chỉ là kết quả tổng hợp của bài**, không phải thao tác hay đo đạc đã diễn ra trong phiên làm việc này.

| Mốc của cùng LAB-U24-01 | Kết quả quan sát giả lập | Chứng cứ cần có trong một lượt chạy thật |
|---|---|---|
| 09:25 UTC, sau sửa | Netplan hợp nhất và resolver đều chỉ dùng .53; route/IP không đổi | Diff được duyệt, output A05 mới |
| 09:26 UTC | DNS A=.10; HTTPS 200, nội dung ok, exit 0; SSH mới từ .50 đạt | Transcript DNS, HTTP, SSH với boot ID R1 |
| 09:28 UTC | A01–A12 tái kiểm đạt; G3 được duyệt | Phiếu G3, không giao dịch gói dở |
| 09:30 UTC | Bắt đầu reboot thử từ client theo dõi độc lập | Thời điểm yêu cầu, log console |
| 09:31:08 UTC | Phiên SSH mới thành công sau 68 giây; boot ID đổi | Log client; boot ID mới bbbbbbbb-2222-4333-8444-abcdef012345 |
| 09:34 UTC | IP/route/DNS đúng, giờ đồng bộ lại; UFW và thử âm đúng; kernel/gói không sai lệch | A01, A03–A12 vòng sau reboot |
| 09:35 UTC | journalctl --list-boots thấy boot trước và boot hiện tại; không lỗi mới chặn nghiệm thu | A09/A14 sau reboot, bảng đối chiếu |

68 giây nhỏ hơn 180 giây nên đạt thời gian phục hồi quản trị. Nếu SSH trở lại sau 220 giây, vẫn phải ghi FAIL thời gian dù máy cuối cùng đăng nhập được.

**Kết luận R2 giả lập: ACCEPT**, vì lỗi DNS đã được xử lý ở nguồn cấu hình, các phép thử bắt buộc sau reboot đều đạt và bằng chứng hoàn chỉnh. Không phải chỉ vì curl đã chạy được một lần.

Biên bản bàn giao phải dẫn tới bộ chứng cứ thật khi triển khai lab. Một câu “mọi thứ ổn” hoặc bản sao bảng đáp án không thay thế kết quả đo.

## 9. Mẫu kết luận bàn giao

~~~text
Máy: LAB-U24-01 / resource VM-LAB-017 / lab-u24-01
Profile: Ubuntu Server 24.04 LTS, bản yêu cầu đã duyệt
Vòng / thời điểm UTC / boot ID:
Quyết định: ACCEPT | HOLD | ACCEPT WITH EXCEPTION
Kết quả: ... PASS, ... FAIL, ... BLOCKED, ... N/A
Sai lệch còn mở và người xử lý:
Thay đổi đã duyệt, đã thực hiện hoặc chưa thực hiện:
Reboot: thời gian quan sát ..., giới hạn 180 giây, kết quả ...
Khôi phục: điểm S0 ..., phạm vi ..., kết quả kiểm chứng ...
Bằng chứng: vị trí hạn chế quyền ..., danh mục file và mã băm ...
Ngoại lệ: không có / mã phê duyệt, hạn và người chịu trách nhiệm
Người kiểm tra / người nhận / thời điểm chấp thuận:
~~~ 

Sau khi hoàn tất thu thập, có thể tạo danh mục băm cho các file chứng cứ trong thư mục đang dùng:

~~~bash
(
    cd "$EVID" || exit 1
    sha256sum ./*.txt > SHA256SUMS
)
~~~

Không sửa file gốc sau khi đã chốt bộ chứng cứ; nếu cần bổ sung, tạo vòng thu thập mới và chỉ rõ thay đổi. Bản dùng để chia sẻ có thể che thông tin nhưng phải ghi là bản đã biên tập, không thay bản gốc.

## 10. Những sai lầm làm mất giá trị nghiệm thu

- Ghi “đúng cấu hình” nhưng thiếu giá trị, đơn vị, thời điểm hoặc nguồn chạy.
- Chỉ thử từ trong server nên không phát hiện đường SSH từ client bị chặn.
- Thấy service inactive rồi enable/restart ngay, bỏ qua cơ chế socket activation.
- Tin cache APT cũ, dùng apt upgrade hoặc snap refresh như phép đọc.
- Thấy DNS qua getent đúng rồi không kiểm resolver và nguồn cấu hình.
- Bật/tắt firewall hay đổi mạng từ xa trước khi có console và phương án hoàn tác.
- Xóa log hoặc reset failed trước khi chụp trạng thái ban đầu.
- Coi snapshot tồn tại là đã thử khôi phục; coi restore xong là đã nghiệm thu.
- Chỉ kiểm trước reboot, bỏ qua cấu hình bị bộ cấp phát ghi lại khi boot.
- Dán kết quả giả lập vào hồ sơ thật, hoặc coi nhiều mục PASS bù được một lỗi bắt buộc.

**Nguyên tắc chốt:** mỗi kết luận phải nối được từ yêu cầu đã duyệt tới phép đo, từ phép đo tới chứng cứ, và từ sai lệch tới quyết định dừng hoặc khôi phục có kiểm soát.

