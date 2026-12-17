# Điều chỉnh AppArmor profile khi dịch vụ bị chặn

Một dịch vụ báo `Permission denied` không có nghĩa là phải mở rộng quyền truy cập. Công việc của quản trị viên là xác định lớp nào đang từ chối, kiểm tra thao tác đó có được phép theo yêu cầu vận hành hay không, rồi thay đổi nhỏ nhất có thể.

Bài học thuộc chương **Bảo mật hệ thống**, thực hành trên Ubuntu với dịch vụ cài bằng APT. Mục tiêu là khôi phục một chức năng hợp lệ mà vẫn giữ AppArmor ở chế độ **enforce**.

## 1. Kết quả cần đạt và giới hạn thực hành

Sau bài này, bạn có thể:

- Đối chiếu lỗi dịch vụ với bản ghi từ chối của AppArmor.
- Tìm đúng profile, đúng đường dẫn và đúng quyền thiếu.
- Bổ sung quy tắc cục bộ, kiểm tra trước khi nạp và xác minh sau thay đổi.
- Phân biệt khởi động lại ứng dụng với nạp lại chính sách.
- Hoàn tác mà không tắt lớp bảo vệ.

Chỉ thực hiện trên máy bạn được giao quản trị. Khi thử nghiệm, dùng máy ảo Ubuntu LTS có snapshot, không phục vụ lưu lượng thật. Những lệnh có `sudo` bên dưới thay đổi chính sách hệ thống và cần quyền quản trị đã được cấp.

Ví dụ sử dụng BIND9 đọc một tệp zone DNS tĩnh. Đây không phải hướng dẫn triển khai máy chủ DNS công khai. Máy thực hành đã có BIND9, công cụ `dig`, kênh điều khiển `rndc` hoạt động và dịch vụ chỉ phục vụ mạng thử nghiệm hoặc loopback. Nếu chưa có môi trường này, chuẩn bị nó trước, không áp dụng nguyên xi đường dẫn mẫu lên máy sản xuất.

## 2. AppArmor bảo vệ điều gì?

AppArmor áp dụng chính sách giới hạn tài nguyên theo chương trình. Trên Ubuntu, kiểm tra trạng thái thực tế bằng `sudo aa-status`; đừng suy ra một ứng dụng đã được bảo vệ chỉ vì AppArmor có trên máy. Profile thông thường được quản lý dưới `/etc/apparmor.d/`. Gói `apparmor-utils` cung cấp các công cụ hỗ trợ quản trị. [Tài liệu AppArmor của Ubuntu](https://ubuntu.com/server/docs/how-to/security/apparmor/)

Hai chế độ cần phân biệt:

| Chế độ | Ý nghĩa khi thiếu quy tắc cho một thao tác |
|---|---|
| Enforce | Chính sách được thực thi, thao tác không được cho phép bị chặn |
| Complain | Có thể cho thao tác đi qua và ghi nhận vi phạm để hỗ trợ phát triển profile |

Complain không phải cách sửa lỗi vận hành. Quy tắc `deny` tường minh vẫn có thể từ chối trong chế độ này. Bài học giữ enforce xuyên suốt, không yêu cầu tắt AppArmor hoặc gỡ profile. [Mô tả chế độ trong tài liệu AppArmor](https://www.apparmor.net/man/master/apparmor/)

Có nhiều lớp kiểm soát cùng tham gia:

```text
Yêu cầu hợp lệ của dịch vụ
        |
        v
Cấu hình ứng dụng đúng đường dẫn?
        |
        v
Tài khoản dịch vụ và quyền Unix/ACL phù hợp?
        |
        v
Tài nguyên có hiện diện, mount có phù hợp?
        |
        v
AppArmor cho phép đúng thao tác?
        |
        v
Thực hiện công việc và kiểm tra kết quả
```

Sơ đồ là cách tổ chức chẩn đoán, không phải thứ tự kiểm tra cố định của nhân Linux. Một quy tắc AppArmor cho phép đọc không tự cấp quyền đọc Unix. Ngược lại, thay quyền tệp hoặc chạy bằng root không phải cách giải quyết một chính sách AppArmor đang từ chối đúng chức năng của nó.

## 3. Xác nhận nguyên nhân trước khi sửa

### 3.1. Thu thập trạng thái và tái hiện tối thiểu

Ghi lại thao tác bị lỗi, thời điểm, tên dịch vụ, tài nguyên liên quan và thay đổi gần nhất. Chẳng hạn: “sau khi chuyển zone sang thư mục dữ liệu riêng, nạp lại zone bị lỗi”.

Trên máy thực hành:

```bash
sudo aa-status
systemctl status bind9.service --no-pager
sudo journalctl -u bind9.service -b --since "-10 min" --no-pager
sudo journalctl -k -b --since "-10 min" --no-pager |
  grep 'apparmor="DENIED"'
```

Dùng tên unit thực tế nếu máy quản lý dịch vụ bằng `named.service`. Không kết luận từ một dòng lỗi cũ: tái hiện đúng thao tác một lần rồi đối chiếu bản ghi mới. Việc tìm được denial chỉ là bằng chứng của một lần truy cập bị chặn; còn phải xác minh đó là truy cập hợp lệ. [Hướng dẫn chính thức về chẩn đoán denial](https://www.apparmor.net/monitoring/configure-and-fix-denial/)

Nếu hệ thống đưa audit event sang auditd, xem nguồn tương ứng:

```bash
# Chỉ dùng nếu auditd đang ghi ra tệp này.
sudo grep 'apparmor="DENIED"' /var/log/audit/audit.log | tail -n 30
```

Không thấy trong kernel journal chưa đủ để loại trừ AppArmor. Xem cả cấu hình thu thập log, thời gian và profile liên quan. Tránh mở log chứa dữ liệu ngoài phạm vi công việc; khi chia sẻ chẩn đoán, che tên miền nội bộ và dữ liệu nhạy cảm không cần thiết.

### 3.2. Đọc một bản ghi từ chối

Dòng sau là **dữ liệu minh họa**, không phải kết quả chạy lệnh:

```text
apparmor="DENIED" operation="open" profile="/usr/sbin/named" name="/srv/dns-lab/zones/db.lab.test" pid=2145 comm="named" requested_mask="r" denied_mask="r" fsuid=112 ouid=0
```

| Trường | Cách dùng khi chẩn đoán |
|---|---|
| `apparmor="DENIED"` | Có một thao tác bị AppArmor từ chối |
| `operation="open"` | Chương trình đang mở tài nguyên |
| `profile` | Nhãn chính sách cần tìm, không chỉ dựa vào tên dịch vụ |
| `name` | Tài nguyên bị truy cập, ở đây là đường dẫn tệp |
| `pid`, `comm` | Liên hệ sự kiện với tiến trình |
| `requested_mask` | Quyền được yêu cầu |
| `denied_mask` | Phần quyền bị từ chối, ở đây là đọc |

UID trong log chỉ là minh họa, không dùng số `112` để cấu hình tài khoản trên máy khác. Các loại sự kiện khác, như capability hoặc socket, có trường và ý nghĩa riêng. [Định dạng sự kiện trong apparmor(7)](https://www.apparmor.net/man/master/apparmor/)

Kết luận làm việc cho ví dụ: tiến trình dưới profile `/usr/sbin/named` không được đọc tệp zone nêu trên. Chưa có bằng chứng rằng dịch vụ cần quyền ghi, quyền thực thi hoặc truy cập cả cây `/srv/`.

### 3.3. Kiểm tra đúng tiến trình và đường dẫn

```bash
pid=$(systemctl show -p MainPID --value bind9.service)
printf 'MainPID=%s\n' "$pid"
# Chỉ chạy hai lệnh sau nếu PID là tiến trình đang chạy, khác 0.
sudo readlink -f "/proc/$pid/exe"
sudo cat "/proc/$pid/attr/current"

namei -l /srv/dns-lab/zones/db.lab.test
readlink -f /srv/dns-lab/zones/db.lab.test
sudo -u bind test -r /srv/dns-lab/zones/db.lab.test
printf 'test -r exit=%s\n' "$?"
```

Đối chiếu kết quả với log. Nếu ứng dụng có nhiều tiến trình hoặc profile con, kiểm tra PID liên quan chứ không chỉ MainPID.

Lệnh `sudo -u bind test -r` hỗ trợ kiểm tra khả năng đọc trong ngữ cảnh lệnh đó. Nó **không tái tạo profile của named**, nên thành công không chứng minh named đọc được tệp. Tương tự, đọc thành công bằng root không thay thế kiểm tra qua dịch vụ.

Nếu đường dẫn là symlink, có chroot hoặc mount namespace, không suy đoán bằng cách nối thêm wildcard. Cần xác minh đường dẫn mà tiến trình thực sự nhìn thấy và bản ghi mới tương ứng.

## 4. Quyết định: sửa cấu hình hay sửa chính sách?

Trước mỗi quy tắc mới, trả lời ba câu:

1. Dữ liệu này có thực sự thuộc chức năng của dịch vụ không?
2. Đường dẫn ngoài mặc định có phải thiết kế đã được chấp thuận không?
3. Dịch vụ cần thao tác nào: chỉ đọc, ghi dữ liệu, tạo tệp hay chức năng khác?

| Phát hiện | Hướng xử lý |
|---|---|
| Ứng dụng trỏ nhầm tệp | Sửa cấu hình ứng dụng |
| Tệp đúng nhưng tài khoản không có quyền Unix phù hợp | Điều chỉnh quyền/nhóm trong phạm vi đã duyệt |
| Tệp không có trong môi trường của dịch vụ | Kiểm tra mount, chroot, cách triển khai |
| Truy cập đúng yêu cầu nhưng profile thiếu quyền | Bổ sung quy tắc tối thiểu |
| Truy cập lạ, không giải thích được | Giữ nguyên chặn, điều tra trước |

Với BIND9 trên Ubuntu, vị trí dữ liệu nên phù hợp loại zone. Tài liệu Ubuntu phân biệt zone tĩnh với zone nhận cập nhật động, đồng thời chỉ ra vị trí như `/var/lib/bind/` cho dữ liệu cần được daemon ghi. Đừng lấy một ví dụ zone tĩnh để cấp quyền cho DDNS hoặc DNSSEC tự động. [Hướng dẫn DNS của Ubuntu](https://ubuntu.com/server/docs/how-to/networking/install-dns/)

Trong ca học tập này, giả định đã được duyệt là: **named chỉ đọc một zone tĩnh tại đường dẫn cố định, không cập nhật động và không ghi tệp journal cạnh zone**.

## 5. Thiết kế quy tắc tối thiểu

Một quy tắc tệp đơn giản gồm đường dẫn, quyền và dấu phẩy kết thúc:

```text
/srv/dns-lab/zones/db.lab.test r,
```

Các ký hiệu cần hiểu:

| Ký hiệu | Ý nghĩa liên quan |
|---|---|
| `r` | Đọc |
| `w` | Ghi, không đồng nghĩa chỉ nối thêm |
| `a` | Ghi nối thêm |
| `k` | Khóa tệp |
| `m` | Ánh xạ bộ nhớ có quyền thực thi, không phải đọc thông thường |
| `*` | Khớp trong một thành phần đường dẫn |
| `**` | Có thể khớp qua nhiều cấp thư mục |

Các allow phù hợp có thể cộng quyền; quy tắc `deny` tường minh không bị ghi đè chỉ bằng một allow đặt phía sau. Không coi policy là danh sách “dòng cuối thắng”. [Cú pháp chính thức apparmor.d(5)](https://www.apparmor.net/man/4.0/apparmor.d/)

Đối với ca này:

- Dùng đường dẫn chính xác, không cấp quyền cho mọi zone tương lai.
- Không thêm `w`, `a`, quyền thực thi hoặc capability khi yêu cầu chỉ là đọc.
- Không thêm quyền cho cả thư mục chỉ vì Unix cần quyền đi qua thư mục cha. Chỉ bổ sung khi có thao tác hợp lệ và bằng chứng tương ứng.
- Nếu ứng dụng báo lỗi khác sau khi được đọc tệp, xử lý sự kiện mới riêng biệt. Không mở rộng “cho chắc”.

## 6. Tìm nơi chỉnh sửa và sao lưu

### 6.1. Xác định profile cha và local include

Tên profile trong log không nhất thiết bằng tên tệp. Với môi trường mẫu, kiểm tra:

```bash
sudo less /etc/apparmor.d/usr.sbin.named
sudo grep -n 'local/' /etc/apparmor.d/usr.sbin.named
```

Profile cần có include tương ứng nằm **trong thân profile**. Ví dụ:

```text
#include if exists <local/usr.sbin.named>
```

Một số bản dùng `#include <local/usr.sbin.named>` không có `if exists`. Trong cú pháp này, `#include` là chỉ thị nạp nội dung, không phải comment thông thường.

Nếu include đã có, chỉnh `/etc/apparmor.d/local/usr.sbin.named`, không viết lại toàn bộ profile của gói. Tệp local không tự có hiệu lực nếu profile cha không include nó. Nếu không tìm thấy profile hoặc include đúng, dừng và xác định cách gói quản lý policy trước. [Hướng dẫn local override của AppArmor](https://www.apparmor.net/monitoring/denial_quick_guide/)

Quy trình này không áp dụng bằng cách sửa trực tiếp profile do Snap, libvirt hoặc công cụ khác sinh tự động. Với profile được sinh, dùng cơ chế cấu hình được công cụ quản lý hỗ trợ. [Phạm vi áp dụng của local override](https://www.apparmor.net/monitoring/denial_quick_guide/)

### 6.2. Sao lưu ngoài thư mục policy

Làm trong cùng một phiên shell và lưu lại đường dẫn sao lưu vào hồ sơ thay đổi:

```bash
backup_dir=$(sudo mktemp -d /root/aa-named-backup.XXXXXX)
sudo cp -a /etc/apparmor.d/usr.sbin.named "$backup_dir/profile"

if sudo test -e /etc/apparmor.d/local/usr.sbin.named; then
  sudo cp -a /etc/apparmor.d/local/usr.sbin.named "$backup_dir/local"
else
  sudo touch "$backup_dir/local-was-absent"
fi

printf 'Backup: %s\n' "$backup_dir"
```

Cũng sao lưu cấu hình ứng dụng trước khi thay đổi nó. Không đặt bản sao tên tùy ý ngay trong `/etc/apparmor.d/`: tránh để một tệp dự phòng bị hiểu nhầm là đầu vào policy khi nạp hàng loạt.

## 7. Thực hành: cho phép đọc đúng một zone tĩnh

### 7.1. Dữ kiện của ca thực hành

Giả định phòng lab có:

| Thành phần | Giá trị |
|---|---|
| Dịch vụ | BIND9, tiến trình `/usr/sbin/named` chạy bằng tài khoản `bind` |
| Chế độ | Profile đang enforce |
| Zone | `lab.test` |
| Tệp zone | `/srv/dns-lab/zones/db.lab.test` |
| Chức năng được phép | Đọc zone tĩnh |
| Không thuộc yêu cầu | DDNS, inline signing, ghi cạnh tệp zone |

Nếu chưa có dữ liệu mẫu, tạo trên máy ảo thử nghiệm, không ghi đè thư mục hoặc tệp đã tồn tại:

```bash
sudo install -d -o root -g bind -m 0750 /srv/dns-lab
sudo install -d -o root -g bind -m 0750 /srv/dns-lab/zones
sudoedit /srv/dns-lab/zones/db.lab.test
```

Nội dung zone mẫu:

```dns
$TTL 300
@ IN SOA ns.lab.test. hostmaster.lab.test. (
    1
    3600
    600
    86400
    300
)
@   IN NS ns.lab.test.
ns  IN A  192.0.2.53
www IN A  192.0.2.10
```

Đặt quyền đọc cho nhóm dịch vụ, không cho dịch vụ sửa zone:

```bash
sudo chown root:bind /srv/dns-lab/zones/db.lab.test
sudo chmod 0640 /srv/dns-lab/zones/db.lab.test
```

Địa chỉ `192.0.2.0/24` trong bài là dữ liệu minh họa, không phải địa chỉ cần cấu hình lên card mạng để thử truy vấn DNS cục bộ.

Đảm bảo cấu hình lab có đúng một khai báo sau trong `/etc/bind/named.conf.local`; dùng trình soạn thảo và giữ nguyên các khai báo khác:

```text
zone "lab.test" {
    type primary;
    file "/srv/dns-lab/zones/db.lab.test";
    allow-update { none; };
};
```

Kiểm tra dữ liệu trước:

```bash
sudo named-checkconf /etc/bind/named.conf
sudo named-checkzone lab.test /srv/dns-lab/zones/db.lab.test
```

`named-checkconf` kiểm tra cấu hình; `named-checkzone` kiểm tra cú pháp và tính nhất quán của zone. Chúng không thay thế kiểm tra qua daemon đã bị confinement. [Tài liệu công cụ BIND9 của ISC](https://bind9.readthedocs.io/en/v9.18.38/manpages.html)

Nếu vừa thêm zone, dùng `sudo rndc reconfig` trên lab đang chạy để đọc khai báo mới. Tái hiện lỗi và xác nhận denial đọc đúng tệp. Nếu không xuất hiện denial hoặc profile đã cho phép truy cập, ca không còn điều kiện lỗi mẫu; không thêm một quy tắc thừa chỉ để hoàn thành bài.

### 7.2. Chỉnh local include, không thay cả profile

Sau khi hoàn thành kiểm tra và sao lưu ở phần trước:

```bash
sudoedit /etc/apparmor.d/local/usr.sbin.named
```

Giữ các nội dung có sẵn, thêm một lần:

```text
# Lab: named chi doc zone tinh da duoc phep.
/srv/dns-lab/zones/db.lab.test r,
```

Không đặt `profile { ... }` bao quanh dòng này. Đây là nội dung được chèn vào profile cha, không phải profile độc lập.

### 7.3. Kiểm tra trước khi nạp

```bash
sudo apparmor_parser -Q -K /etc/apparmor.d/usr.sbin.named
```

- `-Q`: không nạp policy vào nhân.
- `-K`: không sử dụng cơ chế cache, bao gồm không đọc cache.
- Đầu vào là **profile cha**, để kiểm tra cả local include.

Nếu lệnh báo lỗi, dừng ở đây. Đọc tên tệp và dòng lỗi, thường là thiếu dấu phẩy, sai include hoặc đặt quy tắc sai vị trí. Lệnh kiểm tra thành công chỉ chứng minh đầu vào biên dịch được, không chứng minh quyền đã đúng với yêu cầu. [Tài liệu apparmor_parser(8)](https://www.apparmor.net/man/4.0/apparmor_parser/)

### 7.4. Nạp policy đã kiểm tra

Chỉ tiếp tục khi lệnh kiểm tra thành công:

```bash
t0=$(date --iso-8601=seconds)
sudo apparmor_parser -r -K /etc/apparmor.d/usr.sbin.named
```

Kiểm tra mã thoát ngay sau lệnh nếu cần: `echo $?` phải là `0`. `-r` thay thế policy đang nạp. Lệnh chỉ nhắm đến tệp profile này, thay vì nạp lại mọi profile không liên quan. [Ý nghĩa replace trong apparmor_parser(8)](https://www.apparmor.net/man/4.0/apparmor_parser/)

Sau đó yêu cầu ứng dụng làm lại công việc:

```bash
sudo rndc reload lab.test
```

Nạp lại profile và nạp lại zone là **hai việc khác nhau**:

- Parser cập nhật chính sách AppArmor.
- `rndc` yêu cầu named đọc lại dữ liệu zone. [Lệnh điều khiển BIND9](https://bind9.readthedocs.io/en/v9.18.38/manpages.html)

Nếu daemon đã dừng, xác nhận cấu hình đúng rồi mới khởi động lại dịch vụ theo quy trình lab. Không khởi động lại chỉ để che một lỗi parser.

## 8. Xác minh kết quả theo ba lớp

### 8.1. Chức năng phải thực sự hoạt động

```bash
sudo rndc zonestatus lab.test
dig @127.0.0.1 www.lab.test A +norecurse
sudo journalctl -u bind9.service --since "$t0" --no-pager
```

Kết quả mong đợi của truy vấn là `NOERROR`, cờ authoritative `aa` và bản ghi A `192.0.2.10`. `zonestatus` giúp đối chiếu zone được nạp, serial và tệp nguồn. [Tài liệu zonestatus của BIND9](https://bind9.readthedocs.io/en/v9.18.38/manpages.html)

Không chỉ kiểm tra unit `active`: named có thể đang chạy nhưng một zone bị lỗi. Với zone từng nạp thành công trước đó, cũng cần đối chiếu serial và log để tránh nhầm dữ liệu cũ là lần nạp mới.

### 8.2. Tiến trình vẫn bị giới hạn

```bash
sudo aa-status
pid=$(systemctl show -p MainPID --value bind9.service)
# Chỉ chạy nếu tiến trình còn tồn tại.
sudo cat "/proc/$pid/attr/current"
```

Cần thấy tiến trình dưới profile mong muốn ở enforce, không phải unconfined hoặc complain.

Một tiến trình đã bị confinement nhận policy thay thế mà không cần khởi động lại chỉ vì sửa allow. Nhưng nạp profile không tự gắn nó vào một tiến trình vốn đang chạy unconfined; trường hợp đó cần xử lý vòng đời dịch vụ có kiểm soát. [Cách profile áp dụng lên tiến trình](https://www.apparmor.net/man/master/apparmor/)

### 8.3. Không còn denial tương ứng và không cấp dư

```bash
sudo journalctl -k --since "$t0" --no-pager |
  grep 'apparmor="DENIED"' |
  grep 'profile="/usr/sbin/named"'
```

Nếu dùng auditd, đối chiếu cùng khoảng thời gian ở audit log. Không có dòng trả về chỉ là một phần bằng chứng; phải kết hợp với truy vấn thành công và trạng thái enforce.

Đối chiếu bản diff:

```bash
# Chỉ chạy khi trước thay đổi đã có tệp local.
sudo diff -u "$backup_dir/local" /etc/apparmor.d/local/usr.sbin.named
```

Nếu local trước đó chưa tồn tại, đọc toàn bộ tệp mới thay vì so sánh với tệp backup không có. Ngoài comment, thay đổi mong đợi chỉ là một allow `r` cho đúng zone.

**Kiểm thử âm tùy chọn trên VM:** tạo một zone tĩnh hợp lệ khác, chẳng hạn `denycheck.test`, đặt trong `/srv/dns-lab/unapproved/db.denycheck.test`. Cho tài khoản `bind` quyền đọc Unix phù hợp nhưng không thêm allow AppArmor. Kiểm tra zone bằng `named-checkzone`, khai báo riêng trong cấu hình lab rồi dùng `rndc reconfig`. Xác nhận chính named vẫn bị từ chối đọc đường dẫn thứ hai, trong khi `www.lab.test` vẫn trả lời đúng. Sau thử nghiệm, xóa riêng khai báo zone thử và nạp lại cấu hình. Không dùng dữ liệu thật hoặc làm thử trên hệ thống sản xuất.

## 9. Dùng aa-logprof có kiểm soát

`aa-logprof` đọc sự kiện rồi đề xuất sửa profile. Đây là công cụ **có thể ghi thay đổi và nạp lại policy**, không phải trình xem log chỉ đọc. Tùy chọn `-f` chọn tệp log đầu vào. [Tài liệu aa-logprof(8)](https://www.apparmor.net/man/4.0/aa-logprof/)

Ví dụ khi auditd đang ghi đúng tệp và log chỉ chứa các sự kiện lab cần xem:

```bash
sudo aa-logprof -f /var/log/audit/audit.log
```

Chỉ dùng sau khi sao lưu các profile có thể bị thay đổi. Với một denial đơn giản, chỉnh local include thủ công như phần trên thường dễ kiểm soát hơn.

Khi duyệt đề xuất:

- Đọc profile, thao tác, đường dẫn và phạm vi được chọn.
- Chọn đường dẫn cụ thể thay vì glob rộng.
- Không chấp nhận mọi sự kiện chỉ vì xuất hiện trong log.
- Bỏ qua sự kiện chưa xác minh, không biến hành vi bất thường thành quyền hợp lệ.
- Đọc lại diff và kiểm tra enforce sau khi lưu.

Công cụ có lựa chọn Ignore không sửa policy; chọn Deny có thể thêm một deny làm im bản ghi tương ứng. Đừng dùng Deny để “dọn log” khi chưa hiểu nguyên nhân. [Các lựa chọn tương tác của aa-logprof](https://www.apparmor.net/man/4.0/aa-logprof/)

## 10. Hoàn tác và xử lý trường hợp chưa thành công

Nếu kiểm tra sau thay đổi không đạt, chưa mở rộng thêm quyền. Đọc denial mới hoặc quay về bản sao đã biết.

Trong cùng phiên shell, khôi phục local include:

```bash
if sudo test -e "$backup_dir/local-was-absent"; then
  sudo rm -- /etc/apparmor.d/local/usr.sbin.named
else
  sudo cp -a "$backup_dir/local" /etc/apparmor.d/local/usr.sbin.named
fi
```

Chỉ xóa tệp local khi dấu mốc sao lưu xác nhận nó chưa tồn tại trước ca này, và không có người khác sửa tệp trong lúc bạn làm. Nếu mất biến `backup_dir`, lấy lại đúng đường dẫn đã ghi, không đoán bằng wildcard.

Kiểm tra rồi nạp lại riêng profile:

```bash
sudo apparmor_parser -Q -K /etc/apparmor.d/usr.sbin.named
# Chỉ chạy dòng sau nếu dòng trên thành công.
sudo apparmor_parser -r -K /etc/apparmor.d/usr.sbin.named
```

Nếu bạn còn chỉnh profile cha, khôi phục đúng bản `"$backup_dir/profile"` trước hai lệnh này. Không khôi phục đè lên cập nhật đồng thời của người khác; giải quyết khác biệt trước.

Hoàn tác policy không đồng nghĩa zone cũ biến mất khỏi bộ nhớ named. Nếu muốn đưa toàn bộ bài lab về ban đầu, cũng hoàn tác cấu hình ứng dụng đã thêm, nạp lại cấu hình và kiểm tra dịch vụ. Nếu buộc phải phục hồi dịch vụ sản xuất, dùng cấu hình tốt đã xác nhận thay vì bỏ lớp bảo vệ.

| Hiện tượng | Kiểm tra tiếp theo |
|---|---|
| Sửa local nhưng không đổi hành vi | Include có đúng tên, nằm trong đúng profile, và parser đã thành công chưa? |
| Parser thành công nhưng vẫn chặn | Nhãn profile trong log mới có đúng profile vừa nạp không? |
| Root đọc được nhưng dịch vụ không đọc được | Kiểm tra tài khoản dịch vụ và ngữ cảnh confinement |
| Không có denial nhưng vẫn lỗi | Kiểm tra nguồn log, cấu hình ứng dụng, quyền Unix, tài nguyên và môi trường chạy |
| Zone cần ghi dù thiết kế chỉ đọc | Xem lại loại zone và các tính năng tự động trước khi thêm quyền |
| Denial xuất hiện ở tệp khác | Xác minh nhu cầu mới riêng, không mở toàn bộ thư mục |
| Đã có deny tường minh | Xem lại ý định chính sách; allow thêm vào local không tự xóa deny |

## 11. Tự luyện và tự đối chiếu

### Đề bài

Sau một lần đổi thư mục dữ liệu, log mới cho biết named bị từ chối đọc:

```text
profile="/usr/sbin/named" name="/srv/dns-old/db.sales.test" requested_mask="r" denied_mask="r"
```

Hồ sơ thay đổi đã duyệt chỉ cho phép dùng `/srv/dns-approved/db.sales.test`. Tệp tại đường dẫn được duyệt có tồn tại và quyền Unix phù hợp.

1. Có nên thêm allow cho `/srv/dns-old/db.sales.test` không?
2. Cần đối chiếu cấu hình nào trước?
3. Nếu sau khi sửa đường dẫn vẫn có denial đọc tệp đúng, quy tắc đề xuất tối thiểu là gì?
4. Cần bằng chứng nào để kết thúc công việc?

### Gợi ý tự đối chiếu

1. Không. Denial hiện tại có thể đang chặn một đường dẫn cấu hình sai.
2. Đối chiếu khai báo `file` của zone, cấu hình được named thực sự nạp và đường dẫn trong log mới.
3. Sau khi xác nhận nhu cầu và profile đúng, cân nhắc `/srv/dns-approved/db.sales.test r,` trong local include phù hợp. Không thêm quyền ghi.
4. Có kết quả truy vấn/zone đúng, profile vẫn enforce, policy nạp thành công, không còn denial của thao tác hợp lệ và diff không vượt phạm vi đã duyệt.

## 12. Checklist trước khi bàn giao

- [ ] Có thao tác tái hiện và log mới liên quan trực tiếp.
- [ ] Đã xác nhận truy cập là hợp lệ, không phải cấu hình nhầm.
- [ ] Đã xác định đúng tiến trình, profile và local include.
- [ ] Có sao lưu, đường dẫn khôi phục và kế hoạch hoàn tác ứng dụng.
- [ ] Chỉ cấp đúng tài nguyên và đúng loại quyền cần thiết.
- [ ] Kiểm tra parser thành công trước khi nạp.
- [ ] Nạp policy thành công và kiểm tra lại chức năng qua dịch vụ thật.
- [ ] Tiến trình vẫn enforce; không đổi sang chế độ ít bảo vệ hơn.
- [ ] Lưu diff, lý do thay đổi, kết quả kiểm tra và phần việc còn tồn đọng.

**Nguyên tắc chốt:** sửa policy để mô tả đúng công việc được cho phép, không sửa policy chỉ để thông báo lỗi biến mất.

