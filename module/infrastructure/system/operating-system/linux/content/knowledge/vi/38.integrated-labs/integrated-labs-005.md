# Cấu hình IP tĩnh, DNS, route và kiểm tra hoàn tác Netplan từ xa

## 1. Mục tiêu và phạm vi

Bài thực hành tổng hợp này dành cho quản trị Ubuntu Server: chuyển một máy ảo từ DHCP sang IP tĩnh, cấu hình DNS và tuyến đường, rồi chứng minh rằng có thể quay lại cấu hình ban đầu khi chưa chấp nhận thay đổi.

Sau bài học, bạn cần làm được bốn việc:

- Phân biệt YAML trên đĩa, cấu hình Netplan đã sinh và trạng thái mạng đang chạy.
- Kiểm tra riêng địa chỉ, lựa chọn route, phân giải tên và kết nối ứng dụng.
- Dùng `netplan try` qua SSH mà vẫn có cách tiếp cận hộp thoại xác nhận sau khi IP đổi.
- Kiểm chứng hoàn tác bằng kết nối mới và quan sát độc lập, không chỉ bằng thông báo của một lệnh.

**Chỉ thực hiện trong VM lab được phép thay đổi.** Các lệnh bên dưới là hướng dẫn cho người học, không phải kết quả đã chạy trên một máy thật. Không áp dụng lên máy chủ sản xuất, máy làm việc hoặc giao diện đang nối mạng gia đình/công ty. Bài dùng Ubuntu Server với `systemd-networkd`; không chuyển renderer của Ubuntu Desktop hay một bản phân phối khác để ép khớp ví dụ.

## 2. Tình huống và dữ kiện được cấp

### 2.1. Mô hình lab cô lập

Người chuẩn bị lab đã dựng các thành phần sau trên virtual switch nội bộ/host-only, **không bridge ra LAN thật và không cần Internet**:

| Thành phần | Địa chỉ và vai trò |
|---|---|
| Máy quản trị M, Ubuntu | `192.0.2.10/24`, mở SSH đến máy đích |
| Máy đích S, Ubuntu Server 24.04 LTS | Một NIC lab `enp1s0`; SSH bằng tài khoản `labadmin` có sudo |
| Trạng thái ban đầu của S | DHCP có reservation `192.0.2.50/24` |
| IP tĩnh cần chuyển đến | `192.0.2.60/24`, đã được giữ riêng ngoài pool DHCP và xác nhận chưa cấp cho thiết bị khác |
| Router lab R | `192.0.2.1`, có đường tới mạng dịch vụ `198.51.100.0/24` và đường về `192.0.2.0/24` |
| DNS lab | `192.0.2.53`, cung cấp bản ghi A `svc.lab.test.` → `198.51.100.10` |
| Máy dịch vụ P | `198.51.100.10`, HTTP cổng 8080, `/health` trả về `lab-ok` |
| Đường mặc định mong muốn | Qua `192.0.2.1`, metric 100 |
| Route riêng mong muốn | `198.51.100.0/24` qua `192.0.2.1`, metric 50 |
| Search domain | `lab.test` |

Các dải địa chỉ trong ví dụ được dành cho tài liệu. Chúng chỉ hoạt động ở đây vì người chuẩn bị đã gán chúng cho mạng ảo cô lập; không kỳ vọng router Internet định tuyến chúng.

DHCP ban đầu đã cung cấp gateway `192.0.2.1`, DNS `192.0.2.53` và search domain `lab.test`. Các phép kiểm tra DNS, HTTP và SSH phải thành công **trước** khi thay đổi. Nếu chưa có router, DNS hoặc dịch vụ thử, hãy hoàn thành phần chuẩn bị lab trước; bài này không bao gồm dựng các dịch vụ ấy.

### 2.2. Ràng buộc cấu hình

Máy S đã được chuẩn bị với:

- `netplan.io`, `openssh-server`, `iproute2`, `tmux`, `curl`, `dnsutils` và `systemd-resolved` hoạt động.
- Chỉ một tệp Netplan có hiệu lực: `/etc/netplan/10-lab.yaml`, tệp thường do root sở hữu, quyền 0600.
- Không có cloud-init hay công cụ quản lý cấu hình tự sinh lại mạng; không có cấu hình `*.yaml` khác ở `/lib/netplan` hoặc `/run/netplan`.
- Không có bridge, bond, VLAN, VPN, policy routing hay kết nối quản trị IPv6 dự phòng.
- Firewall đã cho phép SSH từ M tới cả IP cũ và IP mới. Không tắt firewall để vượt qua bài kiểm tra.
- Không có dòng `svc.lab.test` trong `/etc/hosts`; không dùng HTTP proxy cho các phép thử.

Nội dung ban đầu tương đương:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp6: false
      accept-ra: false
      dhcp4-overrides:
        route-metric: 100
```

Đây là mô tả baseline đã được cấp, **không phải lệnh yêu cầu ghi đè cấu hình hiện có**. Nếu máy của bạn không khớp, dừng và chuẩn bị lại đúng VM. Không xóa các YAML khác để làm cho kết quả kiểm tra trông giống ví dụ.

## 3. Điều kiện an toàn bắt buộc

Trước khi thực hành, phải có đủ:

1. **Console ngoài băng đã thử đăng nhập:** mở console của S từ hypervisor, đăng nhập được và chạy sudo. Console phải không phụ thuộc vào SSH hoặc IP của S.
2. **Snapshot VM sạch:** người chuẩn bị đã biết cách phục hồi snapshot qua hypervisor. Phục hồi có thể làm mất thay đổi sau snapshot, vì vậy chỉ dùng VM lab không chứa công việc khác.
3. **Bản sao YAML gốc trên đĩa S:** đặt ngoài thư mục mà Netplan đọc.
4. **Diễn tập phục hồi độc lập qua console:** phải khôi phục thật từ IP tĩnh thử về DHCP rồi mở được một phiên SSH mới, trước khi thử thay đổi từ xa.
5. **Người vận hành theo dõi console xuyên suốt:** không để máy suspend, reboot hoặc mất console trong thời gian `netplan try` đang chờ.

Hai cửa sổ SSH đến cùng một NIC **không** phải hai đường cứu hộ độc lập. `tmux` chỉ giữ phiên terminal; nó không giữ kết nối mạng.

Theo tài liệu chính thức, `netplan try` chờ xác nhận trong một khoảng thời gian, mặc định 120 giây. Tài liệu cũng cảnh báo phải xác minh việc hoàn tác khi hết hạn hoặc hủy, và kiểm tra cấu hình trên đĩa trước khi reboot. Vì thế, bộ đếm hết giờ không tự nó là bằng chứng máy đã an toàn. [Netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/)

## 4. Đề thực hành

Tự lập kế hoạch trước khi đọc phần hướng dẫn:

1. Ghi baseline địa chỉ, route, DNS, renderer và trạng thái SSH.
2. Tạo candidate IP tĩnh theo bảng dữ kiện, không thay đổi MAC hay tên NIC.
3. Diễn tập phục hồi bằng console, độc lập với `netplan try`.
4. Chạy một vòng `netplan try` từ xa nhưng **không xác nhận**; ghi trạng thái trước và sau timeout.
5. Phân biệt kết quả hoàn tác runtime với kết quả so sánh YAML trên đĩa.
6. Chỉ khi vòng thử đạt, chạy vòng thứ hai, kiểm tra đầy đủ rồi xác nhận giữ cấu hình tĩnh.
7. Kiểm tra tính bền vững sau một lần reboot có kiểm soát của riêng VM lab.

Sản phẩm nộp gồm YAML candidate, bản ghi kiểm tra, bằng chứng phục hồi console, kết quả vòng timeout và kết quả sau khi giữ cấu hình. Không nộp mật khẩu, khóa riêng SSH hay toàn bộ log chứa dữ liệu ngoài lab.

---

## 5. Hướng dẫn đối chiếu: khảo sát trước khi sửa

### 5.1. Quy ước terminal

- **M:** terminal trên máy quản trị, dùng để mở các phiên SSH mới.
- **SSH-S:** shell trên S qua SSH.
- **CONSOLE-S:** console của S từ hypervisor, là đường cứu hộ.

Các lệnh `netplan`, `install`, `cp` và script phục hồi bên dưới chạy **trên S**, không chạy trên M. Mỗi block đều có ngữ cảnh; đừng sao chép cả bài vào một terminal.

Tại CONSOLE-S, ghi lại tên máy và fingerprint khóa máy chủ SSH:

```bash
hostname
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Từ M:

```bash
ssh labadmin@192.0.2.50
```

Đối chiếu fingerprint khi kết nối lần đầu. Khi chuyển sang `.60`, SSH có thể coi đó là host mới; vẫn phải đối chiếu cùng khóa của S. Không dùng `StrictHostKeyChecking=no` hoặc xóa cảnh báo khóa một cách máy móc.

Trong SSH-S, mở phiên tmux dưới tài khoản `labadmin`, rồi vào root:

```bash
tmux new -s netplan-lab
sudo -i
```

Từ đây, các lệnh không có `sudo` trong hướng dẫn được chạy trong **root shell bên trong tmux trên S**.

### 5.2. Xác minh nguồn cấu hình và baseline

```bash
hostname
ip -br link
ip -4 -br address
ip -4 route
ip -4 rule
systemctl is-active systemd-networkd
systemctl is-active systemd-resolved
networkctl status enp1s0
netplan get
netplan status -a
ls -l /etc/netplan/10-lab.yaml
for d in /etc/netplan /run/netplan /lib/netplan; do
  if [ -d "$d" ]; then
    find "$d" -maxdepth 1 -name '*.yaml' -print
  fi
done
```

Chỉ tiếp tục khi tên NIC thực tế đúng `enp1s0`, địa chỉ là `192.0.2.50/24`, giao diện do networkd quản lý và không có nguồn cấu hình khác. Nếu `netplan status` không có trên image của bạn, dùng `ip`, `networkctl` và `resolvectl` để lấy từng phần; ghi rõ khác biệt phiên bản.

`netplan get` đọc cấu hình hợp nhất từ các YAML ở `/etc`, `/lib`, `/run`; nó không chứng minh kernel đang dùng đúng cấu hình đó. Đây là lý do cần kiểm tra cả nguồn và runtime. [Netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/)

Lưu ý: Ubuntu hướng dẫn dùng `ip addr` để nhận diện giao diện và `netplan status -a` để xem tổng quan các thông tin mạng. Tên NIC trong ví dụ không phải tên mặc định áp dụng cho mọi máy. [Ubuntu Server: Configuring networks](https://ubuntu.com/server/docs/explanation/networking/configuring-networks/)

Kiểm tra các phụ thuộc của lab:

```bash
resolvectl status enp1s0
ip -4 route get 198.51.100.10
ping -c 2 -W 1 192.0.2.1
dig @192.0.2.53 svc.lab.test. A +short
resolvectl query --type=A svc.lab.test.
getent ahostsv4 svc.lab.test
curl --noproxy '*' --fail --connect-timeout 3 --max-time 5 http://198.51.100.10:8080/health
curl --noproxy '*' --fail --connect-timeout 3 --max-time 5 http://svc.lab.test:8080/health
```

Bản ghi A phải là `198.51.100.10`, hai phép HTTP phải trả nội dung `lab-ok`. Nếu baseline đã lỗi, chưa được dùng sự thay đổi Netplan để “sửa thử” tất cả cùng lúc.

## 6. Tạo bản sao và candidate

### 6.1. Lưu baseline

Trong root shell ở tmux:

```bash
umask 077
RUN="/root/netplan-lab-$(date +%Y%m%d-%H%M%S)"
mkdir -m 0700 "$RUN"
cp -a /etc/netplan/10-lab.yaml "$RUN/10-lab.yaml.before"
cmp -s /etc/netplan/10-lab.yaml "$RUN/10-lab.yaml.before"
printf 'Backup comparison exit code: %s\n' "$?"
printf 'RUN=%s\n' "$RUN"
ip -4 address show dev enp1s0 > "$RUN/address.before.txt"
ip -4 route show > "$RUN/routes.before.txt"
resolvectl status enp1s0 > "$RUN/dns.before.txt"
netplan get > "$RUN/netplan.before.yaml"
```

Mã so sánh phải bằng 0. Đọc lại bản sao và kiểm tra nó đúng baseline DHCP:

```bash
cat "$RUN/10-lab.yaml.before"
stat -c '%U:%G %a %n' "$RUN" "$RUN/10-lab.yaml.before"
```

Ghi **đường dẫn RUN thực tế** vào phiếu thực hành và đặt sẵn cùng giá trị trong root shell ở CONSOLE-S. Biến shell không tự xuất hiện ở terminal khác. Không dùng chuỗi `/root/netplan-lab-...` làm đường dẫn thật.

Bản sao nằm ngoài `/etc/netplan`, vì một bản sao có đuôi `.yaml` trong thư mục được đọc có thể tham gia cấu hình.

### 6.2. Soạn candidate, chưa áp dụng

```bash
cat > "$RUN/10-lab.yaml.candidate" <<'YAML'
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      addresses:
        - 192.0.2.60/24
      nameservers:
        addresses:
          - 192.0.2.53
        search:
          - lab.test
      routes:
        - to: default
          via: 192.0.2.1
          metric: 100
        - to: 198.51.100.0/24
          via: 192.0.2.1
          metric: 50
YAML
chmod 0600 "$RUN/10-lab.yaml.candidate"
cat "$RUN/10-lab.yaml.candidate"
```

Ý nghĩa thiết kế:

- Tắt DHCPv4 để không nhận thêm IP, DNS và route từ lease.
- `addresses` khai báo địa chỉ kèm prefix; gateway `.1` nằm cùng subnet với `.60/24`.
- `nameservers` khai báo DNS và search domain. Không sửa trực tiếp `/etc/resolv.conf`.
- Dùng `routes` cho default route thay cho khóa `gateway4` đã bị khuyến cáo bỏ.
- IPv6 DHCP/RA bị tắt chỉ để bài IPv4 có kết quả dễ kiểm soát; vẫn có thể thấy IPv6 link-local. Đây không phải khuyến nghị tắt IPv6 trên hệ thống khác. [Tham chiếu YAML Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/)

Route `198.51.100.0/24` và default dùng cùng gateway là chủ ý: bài kiểm tra sự hiện diện của một route riêng, không mô phỏng chuyển đường khi router hỏng. Lựa chọn prefix cụ thể hơn được xét trước metric; không kết luận rằng metric 50 khiến mọi đích đều đi theo route `/24`.

### 6.3. Kiểm tra candidate trong cây thư mục tách biệt

Tạo cây cấu hình dùng riêng cho kiểm tra, ngoài đường dẫn Netplan của máy S:

```bash
mkdir -p "$RUN/check/etc/netplan"
install -o root -g root -m 0600 "$RUN/10-lab.yaml.candidate" "$RUN/check/etc/netplan/10-lab.yaml"
netplan --debug generate --root-dir "$RUN/check"
```

Chỉ tiếp tục nếu lệnh thành công. Candidate trong cây này phải giữ nguyên trong cả hai vòng thử. Nếu sửa candidate, phải chép lại vào cây kiểm tra và kiểm tra lại.

**Không chạy generate trên cây live ngay trước try trong quy trình này.** Suy luận từ mã nguồn Netplan 1.0: try sao lưu tệp backend đang có trước khi áp dụng; generate live trước đó có thể khiến bản sao backend chứa candidate thay vì baseline. Dùng `--root-dir` để kiểm tra mà không thay các tệp backend live của S. Đây là lý do thiết kế lab, không phải lời bảo đảm hoàn tác cho mọi phiên bản. [Trình tự try](https://raw.githubusercontent.com/canonical/netplan/1.0/netplan_cli/cli/commands/try_command.py), [cơ chế backup/revert](https://raw.githubusercontent.com/canonical/netplan/1.0/netplan_cli/configmanager.py)

### 6.4. Chuẩn bị script phục hồi riêng cho VM này

Trong root shell ở tmux:

```bash
cat > "$RUN/restore.sh" <<'SH'
#!/bin/sh
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
test "$#" -eq 1
B="$1"
test -s "$B/10-lab.yaml.before"
install -o root -g root -m 0600 "$B/10-lab.yaml.before" /etc/netplan/10-lab.yaml
netplan --debug generate
netplan apply
cmp -s "$B/10-lab.yaml.before" /etc/netplan/10-lab.yaml
printf 'Baseline YAML restored; verify runtime and a NEW SSH session now.\n'
SH
chmod 0700 "$RUN/restore.sh"
cat "$RUN/restore.sh"
```

Script chỉ đúng vì lab có **một tệp sở hữu toàn bộ cấu hình liên quan**. Nó không xóa cấu hình khác, không hoàn tác firewall và không sửa DHCP server. Thông báo cuối chỉ xác nhận các lệnh trước đã thành công, không thay cho kiểm tra từ M.

## 7. Diễn tập phục hồi độc lập bằng console

Đây là vòng tập cứu hộ bắt buộc, thực hiện **trước** vòng thay đổi qua SSH. Nó không dựa vào timeout của `netplan try`.

### 7.1. Chuyển thử sang candidate từ console

Tại CONSOLE-S, vào root và đặt `RUN` bằng đường dẫn thực tế đã ghi ở bước trước. Kiểm tra đúng máy, đúng bản sao:

```bash
hostname
printf '%s\n' "$RUN"
test -s "$RUN/10-lab.yaml.before"
test -s "$RUN/10-lab.yaml.candidate"
cat "$RUN/10-lab.yaml.before"
```

Chỉ khi cả hai phép `test` thành công và bản sao đúng, thực hiện:

```bash
install -o root -g root -m 0600 "$RUN/10-lab.yaml.candidate" /etc/netplan/10-lab.yaml
netplan --debug generate
```

**Nếu generate có lỗi, không chạy apply.** Phục hồi tệp gốc bằng script rồi kiểm tra lại baseline. Ở một hệ thống đã khởi động bình thường, `generate` tạo cấu hình cho backend nhưng chưa áp dụng nó; việc kiểm tra này không chứng minh địa chỉ mới có thể liên lạc. [Netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/)

Nếu generate thành công, tại CONSOLE-S:

```bash
netplan apply
ip -4 -br address show dev enp1s0
```

Từ M, mở **phiên mới** đến `.60`:

```bash
ssh -o ConnectTimeout=5 labadmin@192.0.2.60
```

Xác minh fingerprint và `hostname` của S. Việc SSH cũ ở `.50` treo lúc này là có thể dự kiến, không phải lý do tắt firewall.

### 7.2. Khôi phục thật từ console

Tại CONSOLE-S:

```bash
"$RUN/restore.sh" "$RUN"
ip -4 -br address show dev enp1s0
ip -4 route
resolvectl status enp1s0
cmp -s "$RUN/10-lab.yaml.before" /etc/netplan/10-lab.yaml
printf 'YAML comparison exit code: %s\n' "$?"
```

Từ M, đóng phiên thử và tạo kết nối hoàn toàn mới:

```bash
ssh -o ConnectTimeout=5 labadmin@192.0.2.50
```

Điều kiện đạt:

- S trở lại `.50/24`; `.60` không còn trên NIC.
- DHCP, gateway, DNS và dịch vụ trở lại baseline; không còn route riêng tĩnh vừa thêm.
- So sánh YAML trả mã 0.
- SSH mới tới `.50` thành công; thử kết nối mới tới `.60` không thành công.
- Console vẫn dùng được.

Chỉ sau khi có đủ bằng chứng này mới ghi “phục hồi ngoài băng đã kiểm chứng”. Nếu script lỗi hoặc DHCP không trả lại reservation, dừng ở console để chẩn đoán; snapshot là phương án cuối. Không chuyển sang thử từ xa khi cứu hộ còn chưa rõ.

## 8. Vòng thử từ xa: cố ý không xác nhận

### 8.1. Bắt đầu trong tmux

Từ M, SSH tới `.50`, nối lại phiên đang giữ root shell:

```bash
tmux attach -d -t netplan-lab
```

`-d` tách client tmux cũ nếu còn treo. Kiểm tra lại `RUN`, đảm bảo YAML gốc và runtime đã về baseline.

Trong root shell ở tmux trên S, kiểm tra lại cây tách biệt đã chuẩn bị ở mục 6.3:

```bash
cmp -s "$RUN/10-lab.yaml.candidate" "$RUN/check/etc/netplan/10-lab.yaml"
printf 'Staged candidate comparison exit code: %s\n' "$?"
netplan --debug generate --root-dir "$RUN/check"
```

Chỉ khi mã so sánh bằng 0 và generate thành công, cài candidate vào nguồn cấu hình live. Không chạy generate live sau bước cài này:

```bash
install -o root -g root -m 0600 "$RUN/10-lab.yaml.candidate" /etc/netplan/10-lab.yaml
```

Ghi thời điểm bắt đầu rồi chạy:

```bash
date --iso-8601=seconds
netplan try --timeout 120
```

**Không nhấn Enter xác nhận ở vòng này.** Không dán sẵn nhiều lệnh sau `netplan try`: dòng dán tiếp có thể bị đọc thành xác nhận. Không nhấn Ctrl+C để thay cho phép thử hết hạn.

### 8.2. Quan sát từ một terminal mới

Khi địa chỉ đổi, phiên SSH cũ có thể mất. Tại M, trong một terminal khác, kết nối tới `.60` và xem trạng thái:

```bash
ssh -o ConnectTimeout=5 labadmin@192.0.2.60
```

Trong shell mới trên S:

```bash
date --iso-8601=seconds
hostname
ip -4 -br address show dev enp1s0
ip -4 route
resolvectl status enp1s0
```

Không attach tmux hay chạm hộp thoại xác nhận. Đồng thời, người theo dõi CONSOLE-S quan sát NIC và thời gian để xác nhận candidate từng có hiệu lực.

### 8.3. Kiểm tra sau timeout, trước mọi thao tác cứu hộ

Đợi hết 120 giây, cho thêm khoảng 30 giây để quan sát trạng thái. Mốc 30 giây là ngân sách quan sát của lab, không phải cam kết từ Netplan.

Tại CONSOLE-S:

```bash
date --iso-8601=seconds
ip -4 -br address show dev enp1s0
ip -4 route
resolvectl status enp1s0
cmp -s "$RUN/10-lab.yaml.before" /etc/netplan/10-lab.yaml
printf 'On-disk comparison exit code: %s\n' "$?"
```

Từ M, thử SSH mới tới `.50`. Sau khi vào được, kiểm tra DNS và HTTP như baseline. Ghi kết quả **trước khi** chạy script phục hồi:

| Câu hỏi | Bằng chứng cần ghi |
|---|---|
| Candidate đã từng được áp dụng? | Console/SSH mới cho thấy `.60` trong thời gian chờ |
| Runtime tự trở lại baseline? | `.50` có lại, `.60` biến mất, route và DNS phù hợp baseline |
| Đường quản trị tự trở lại? | SSH mới tới `.50` thành công |
| YAML trên đĩa đúng baseline? | Kết quả `cmp` và nội dung tệp thực tế |
| Có can thiệp cứu hộ trước khi đo không? | Phải ghi rõ, không được tính là hoàn tác tự động |

Nếu runtime không trở lại trong cửa sổ quan sát, dùng CONSOLE-S chạy script phục hồi đã thử ở mục 7. Ghi vòng `netplan try` là **không đạt**, dù cứu hộ thành công. Không chạy vòng commit cho tới khi làm rõ lỗi và thử lại thành công.

Nếu runtime đã về đúng nhưng YAML còn khác bản gốc, vẫn chưa được reboot. Tại console, khôi phục tệp gốc bằng script, rồi kiểm tra lại. Không giả định mọi phiên bản và mọi tình huống đều hoàn tác tệp theo cùng cách.

Trước khi sang vòng kế tiếp, đưa cả YAML và runtime về baseline bằng script nếu cần, đọc lại chúng và mở SSH mới tới `.50`. Không để hai tiến trình `netplan try` chạy đồng thời.

## 9. Vòng giữ cấu hình sau khi kiểm tra

Chỉ bắt đầu khi phép thử timeout và đường cứu hộ đều đã đạt.

Từ M, SSH tới `.50`, attach lại `netplan-lab`. Trong root shell tmux, kiểm tra **đúng candidate đã thử** ở cây tách biệt:

```bash
cmp -s "$RUN/10-lab.yaml.candidate" "$RUN/check/etc/netplan/10-lab.yaml"
printf 'Staged candidate comparison exit code: %s\n' "$?"
netplan --debug generate --root-dir "$RUN/check"
```

Chỉ khi mã so sánh bằng 0 và generate thành công, cài candidate live:

```bash
install -o root -g root -m 0600 "$RUN/10-lab.yaml.candidate" /etc/netplan/10-lab.yaml
```

Không chạy generate live; chạy riêng:

```bash
netplan try --timeout 180
```

Mở SSH mới tới `.60` từ M. Chưa attach tmux; dùng shell mới để thực hiện nhóm kiểm tra ở mục 10. Trong lúc đó console cũng xác minh NIC trên S. Nếu chưa hoàn thành kiểm tra trước hạn, **để timeout và thử lại**, không xác nhận vội cho khỏi mất thời gian.

Chỉ khi mọi tiêu chí đạt, từ shell SSH mới ở `.60`:

```bash
tmux attach -d -t netplan-lab
```

Bạn sẽ trở lại đúng terminal đang chạy `netplan try`. Đọc lời nhắc và thời gian còn lại rồi xác nhận theo lời nhắc, thường là Enter. Nếu đã hết hạn hoặc không còn thấy hộp thoại, đừng gửi phím xác nhận một cách mù quáng.

Sau khi lệnh kết thúc, kiểm tra lần nữa từ một phiên SSH mới. Ghi lại cấu hình được giữ:

```bash
cmp -s "$RUN/10-lab.yaml.candidate" /etc/netplan/10-lab.yaml
printf 'Candidate comparison exit code: %s\n' "$?"
netplan get > "$RUN/netplan.accepted.yaml"
ip -4 address show dev enp1s0 > "$RUN/address.accepted.txt"
ip -4 route show > "$RUN/routes.accepted.txt"
resolvectl status enp1s0 > "$RUN/dns.accepted.txt"
```

Mã so sánh phải bằng 0. Giữ nguyên bản sao DHCP ban đầu; không thay nó bằng candidate mới.

## 10. Bộ kiểm tra nghiệm thu

### 10.1. Địa chỉ và route trên S

Trong shell mới ở S:

```bash
ip -4 -br address show dev enp1s0
ip -4 route show
ip -4 route get 192.0.2.10
ip -4 route get 198.51.100.10
ip -4 route get 203.0.113.10
```

Đối chiếu theo trường dữ liệu, không theo từng khoảng trắng:

| Phép kiểm tra | Kỳ vọng |
|---|---|
| Địa chỉ IPv4 của NIC | Có `192.0.2.60/24`, không còn `192.0.2.50` |
| Route connected | `192.0.2.0/24` trên `enp1s0`, nguồn `.60` |
| Default route | Qua `192.0.2.1`, metric 100 |
| Route riêng | `198.51.100.0/24` qua `.1`, metric 50 |
| Route về M | Trực tiếp qua `enp1s0`, nguồn `.60`, không qua gateway |
| Route tới P | Qua `.1`, nguồn `.60` |
| Lookup `203.0.113.10` | Chọn default qua `.1`, nguồn `.60` |

`203.0.113.10` chỉ là đích dùng để hỏi bảng định tuyến, không có dịch vụ được cấp ở đó. `ip route get` thành công không chứng minh router sẽ chuyển tiếp hay máy đích trả lời. Tương tự, SSH từ M tới S cùng subnet không kiểm chứng default gateway.

### 10.2. DNS và ứng dụng trên S

```bash
resolvectl status enp1s0
dig @192.0.2.53 svc.lab.test. A +short
sudo resolvectl flush-caches
resolvectl query --type=A svc.lab.test.
getent ahostsv4 svc.lab.test
curl --noproxy '*' --fail --connect-timeout 3 --max-time 5 http://198.51.100.10:8080/health
curl --noproxy '*' --fail --connect-timeout 3 --max-time 5 http://svc.lab.test:8080/health
```

Phải quan sát thấy DNS `.53`, search domain `lab.test`, bản ghi `198.51.100.10` và nội dung HTTP `lab-ok` qua cả IP lẫn tên.

- `dig @...` kiểm tra trực tiếp DNS lab; nó không chứng minh mọi ứng dụng dùng DNS ấy.
- `resolvectl` kiểm tra đường phân giải của resolved; `getent` kiểm tra đường tra cứu tên của hệ thống.
- HTTP bằng IP tách vấn đề DNS khỏi kết nối TCP/ứng dụng.
- HTTP bằng tên kiểm tra chuỗi phân giải tên → định tuyến → ứng dụng.
- Ping chỉ là phép kiểm tra phụ. Không dùng một lần ping gateway thành công để tuyên bố toàn bộ mạng đã đúng.

### 10.3. Đường quản trị và tính bền vững

Từ M, mở lại một SSH mới tới `.60`. Xác minh hostname, fingerprint và sudo còn dùng được. Đừng dùng một kết nối TCP cũ làm bằng chứng duy nhất.

Chỉ sau khi:

- không còn `netplan try` đang chờ;
- candidate trên đĩa đúng;
- script phục hồi, bản sao và console vẫn sẵn sàng;

mới được reboot **riêng S trong lab** để kiểm tra bền vững. Tại CONSOLE-S:

```bash
sudo reboot
```

Chờ S khởi động, mở SSH mới tới `.60`, lặp lại các phép kiểm tra IP, route, DNS và HTTP. Nếu cấu hình khác trước reboot, xem nguồn sinh lại YAML và log backend; không sửa bằng cách thêm IP tạm rồi gọi là hoàn thành.

Không reboot để “hy vọng hết lỗi” khi chưa biết YAML nào sẽ được nạp. Nếu cần trả lab về ban đầu sau khi đã nộp bằng chứng, chạy script phục hồi từ console và kiểm tra SSH mới tới `.50`.

## 11. Chẩn đoán có định hướng

| Hiện tượng | Kiểm tra tiếp theo | Không nên làm |
|---|---|---|
| `generate` báo lỗi YAML | Dòng lỗi, thụt bằng space, đúng kiểu list/mapping; so candidate với đề | Chạy apply bất chấp lỗi |
| NIC vẫn có DHCP `.50` sau khi giữ cấu hình | `netplan get`, nguồn YAML khác, renderer, địa chỉ còn lại trên NIC | Thêm một YAML mới để “ghi đè chắc hơn” |
| SSH mới tới `.60` không vào được | Console xem IP/NIC/link, SSH service, firewall đã cấp cho lab và fingerprint | Tắt firewall toàn cục |
| SSH cùng subnet được, HTTP qua IP không được | `ip route get`, gateway, forwarding/đường về của R, trạng thái dịch vụ P | Chỉ thay DNS |
| HTTP qua IP được nhưng qua tên không được | DNS `.53`, `resolvectl status/query`, `getent`, cache và `/etc/hosts` | Chỉ sửa default route |
| Direct DNS đúng nhưng ứng dụng tra tên sai | Đường NSS/resolved, search domain, hosts và proxy của ứng dụng | Kết luận DNS hệ thống tốt chỉ nhờ `dig @...` |
| Sau timeout vẫn là `.60` | Ghi trạng thái thật, dùng console phục hồi, đọc log networkd | Tuyên bố rollback đạt vì bộ đếm đã hết |
| Runtime về `.50` nhưng YAML còn candidate | Phục hồi bản sao trước reboot, generate/apply rồi kiểm tra lại | Cho rằng runtime hiện tại chắc chắn bền vững |
| Script phục hồi thành công nhưng SSH vẫn lỗi | Địa chỉ lease, dịch vụ SSH, firewall, router và máy M | Coi exit code là bằng chứng đường quản trị đã hồi phục |

Log cần lấy trong phạm vi S:

```bash
sudo journalctl -u systemd-networkd -b --no-pager -n 100
sudo journalctl -u systemd-resolved -b --no-pager -n 100
sudo journalctl -u ssh -b --no-pager -n 50
networkctl status enp1s0
```

Che dữ liệu không liên quan trước khi chia sẻ log. Không cài gói, nâng cấp LTS hoặc đổi kernel giữa vòng kiểm tra mạng; những thay đổi đó làm tăng biến số và nằm ngoài phạm vi bài.

## 12. Phiếu kết quả và tiêu chí đạt

Điền bằng kết quả thật; các ô dưới đây không phải biên bản đã thực thi:

| Hạng mục | Bằng chứng và thời điểm | Đạt/Không đạt |
|---|---|---|
| Baseline DHCP | IP, route, DNS, HTTP, SSH mới | … |
| Console ngoài băng | Đăng nhập sudo độc lập với SSH | … |
| Phục hồi độc lập | Console đưa `.60` về `.50`, YAML đúng, SSH mới thành công | … |
| Vòng không xác nhận | Candidate có hiệu lực, thời điểm bắt đầu/hết hạn | … |
| Hoàn tác runtime tự động | Địa chỉ, route, DNS và SSH sau timeout, trước cứu hộ | … |
| YAML sau timeout | Nội dung thực tế và mã `cmp`; có cần phục hồi thủ công không | … |
| Vòng chấp nhận | Bộ kiểm tra trước xác nhận và sau khi xác nhận | … |
| Sau reboot có kiểm soát | IP tĩnh, route, DNS, HTTP và SSH mới | … |
| Phương án trả lab | Bản sao gốc và script còn đọc được | … |

Một bài đạt không chỉ có YAML đúng cú pháp. Phải có bằng chứng phục hồi ngoài băng, timeout được đo thật, khác biệt runtime/đĩa được xử lý và cấu hình tĩnh được kiểm tra từ kết nối mới.

Nếu phải dùng console cứu hộ sau timeout, hãy ghi chính xác: **“Phục hồi console đạt; hoàn tác tự động chưa đạt”**. Đây là kết quả chẩn đoán có giá trị, không phải lý do che việc thử thất bại.

## 13. Câu hỏi tự đối chiếu

1. **Vì sao không chỉ chạy `netplan apply` trong phiên SSH duy nhất?**  
   Thay đổi có thể cắt chính đường quản trị trước khi có cơ hội sửa. Lab chỉ dùng apply khi người vận hành đang ở console cứu hộ; phần thay đổi từ xa dùng try sau khi đã kiểm chứng đường phục hồi.

2. **Vì sao SSH tới `.60` thành công chưa chứng minh default route đúng?**  
   M ở cùng `192.0.2.0/24`, nên S trả lời trực tiếp. Cần kiểm tra route lookup và dịch vụ ở mạng khác.

3. **Vì sao route `/24` được chọn thay cho default?**  
   Nó khớp đích cụ thể hơn. Metric dùng khi so sánh các route tương ứng, không thay thế nguyên tắc prefix dài nhất trong bảng định tuyến của lab.

4. **Vì sao có cả `dig`, `getent` và HTTP?**  
   Chúng kiểm tra các lớp khác nhau. Một DNS server trả lời đúng không đủ chứng minh ứng dụng đã đi qua đúng cơ chế phân giải và kết nối được dịch vụ.

5. **Vì sao phải xem YAML trước reboot dù SSH đã hồi phục?**  
   Trạng thái runtime hiện tại và cấu hình sẽ được nạp lại không nhất thiết giống nhau. Bản sao trên đĩa và quan sát sau khởi động là hai bằng chứng riêng.

6. **tmux có phải cơ chế hoàn tác không?**  
   Không. Nó giúp quay lại terminal xác nhận sau đổi IP. Phục hồi độc lập trong bài là console cùng bản sao đã diễn tập; còn hành vi timeout của try được kiểm tra riêng.

## 14. Ghi nhớ

Thứ tự làm việc của quản trị viên là: **khảo sát → lưu baseline → thử cứu hộ độc lập → kiểm tra candidate → thử không xác nhận → kiểm tra hoàn tác → thử và xác nhận → kiểm tra bền vững**.

Không đánh đồng “lệnh chạy xong” với “mạng hoạt động”, hoặc “SSH đã quay lại” với “cấu hình trên đĩa đã an toàn”.
