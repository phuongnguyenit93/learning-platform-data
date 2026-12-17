# Xem quy tắc hiện có và xác định công cụ đang quản lý

## 1. Mục tiêu: đọc đúng trước khi sửa

Bạn đăng nhập một Ubuntu server và thấy UFW báo inactive. Tuy nhiên, một port vẫn bị chặn, máy có chain tên Docker và `nft list ruleset` hiển thị nhiều table.

Kết luận “máy không có firewall” từ một dòng UFW sẽ bỏ qua các lớp khác. Ngược lại, thấy nftables có rule chưa chứng minh một tệp nft thủ công là nguồn chuẩn.

Bài này giúp bạn:

1. Phân biệt giao diện quản lý, kernel backend và nguồn bền vững.
2. Kiểm kê công cụ mà không bật hoặc thay firewall.
3. Đọc UFW, firewalld, nftables và iptables đúng phạm vi.
4. Phân biệt iptables-nft với iptables-legacy.
5. Đọc family, table, chain, hook, policy, thứ tự và counter.
6. Nhận diện rule từ container/VM/VPN/automation.
7. Ghi owner theo scope cùng bằng chứng, mức chắc chắn.
8. Nêu giới hạn của một ảnh chụp ruleset.

Bài chỉ **quan sát**. Không thêm/xóa rule, flush, reset counter, enable/disable/reload firewall hoặc đổi backend để làm output giống mẫu.

Không cần cài manager mới. Công cụ vắng/quyền thiếu phải được ghi nhận, không biến việc kiểm kê thành thay đổi hệ thống.

## 2. Ba tầng thường bị trộn

### 2.1. Ý định, tác nhân, kernel

~~~text
Yêu cầu/policy
  → Nguồn: UFW / firewalld permanent / nft file /
           persistence plugin / container network / automation
  → Tác nhân: CLI / daemon / systemd unit / plugin / agent
  → Ruleset runtime trong kernel
  → Packet đi qua hook/chain theo context
~~~

Rule có thể còn sau khi process tạo nó kết thúc. Daemon active có thể chỉ quản lý một phần, không độc quyền mọi rule.

### 2.2. Vai trò

| Thành phần | Vai trò | Không tự chứng minh |
|---|---|---|
| UFW | Giao diện quản lý policy Netfilter | Mọi rule host đều thuộc UFW |
| firewalld | Manager runtime/permanent, zone/policy | Chỉ cần đọc một zone để hiểu toàn máy |
| nft CLI | Xem/quản trị nf_tables native | Có daemon nft luôn chạy |
| iptables-nft | Cú pháp xtables dùng nf_tables | Backend hoàn toàn tách khỏi nft |
| iptables-legacy | Giao diện backend legacy | Không thể cùng tồn tại nf_tables |
| nftables.service | Nạp nguồn theo unit distro | Inactive nghĩa kernel không rule |
| netfilter-persistent | Nạp/lưu qua plugins | File lưu chắc bằng runtime |
| Container/VPN/agent | Rule của scope riêng | Tên chain đủ chứng minh owner |

Tên tool và backend là hai trục khác nhau. Ghi cả ai quản lý và rule đang nằm ở đâu.

### 2.3. Một host có thể nhiều owner

~~~text
UFW: policy host input/output
Container engine: NAT/forwarding published services
VPN agent: rule/mark liên quan tunnel
Cloud: security group ngoài VM
~~~

Không ép một nhãn “firewall máy là X” nếu có nhiều scope. Bảng owner cho từng nhóm table/chain/path hữu ích hơn.

Nhiều manager chồng cùng scope có thể là xung đột. Bài ghi nhận, không tự tắt/hợp nhất chúng.

### 2.4. Default không thay bằng chứng

Ubuntu thường dùng UFW nhưng image/server có thể khác. Package được cài chưa đồng nghĩa enabled hoặc là source of truth.

Bối cảnh công cụ được trình bày tại [Firewall — Ubuntu Server](https://ubuntu.com/server/docs/how-to/security/firewalls/). Máy cụ thể vẫn cần dữ liệu runtime và nguồn quản lý thật.

## 3. Xác định scope

### 3.1. Host, VM hay container?

Ghi:

~~~text
Host/VM/container:
User/quyền:
Network namespace:
IPv4/IPv6:
Interface:
Traffic tới host, từ host hay forward:
Backend/công cụ đã biết:
Thời điểm:
~~~

Network namespace có stack/rules riêng theo Linux. Xem [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html).

Ruleset rỗng trong container không chứng minh host/cloud rỗng. Host rules cũng không là ảnh mọi namespace.

### 3.2. Nhận diện read-only

~~~bash
hostname
id
cat /etc/os-release
uname -r
readlink /proc/self/ns/net
readlink /proc/1/ns/net
ip -br link
ip -br address
~~~

So symlink namespace chỉ hỗ trợ context process và PID 1 nhìn thấy. Trong container, PID 1 có thể là init container; không coi đó là chứng nhận initial host namespace.

Khi được phép:

~~~bash
lsns -t net
ip netns list
~~~

Named-netns list không bao phủ chắc mọi namespace container/runtime. Output rỗng chưa chứng minh không có container network.

Bài không tạo/xóa/chuyển namespace. Thiếu scope thì ghi giới hạn và lấy dữ liệu từ đúng chủ quản lý.

### 3.3. Input, output, forward

~~~text
Tới socket local:
  ingress → routing decision → input → ứng dụng host

Được chuyển tiếp:
  ingress → routing/NAT theo topology → forward → egress

Do process local tạo:
  output → egress theo đường tương ứng
~~~

Đây là mô hình giản lược, chưa liệt kê mọi bridge/offload/hook. Nó tránh việc chỉ đọc INPUT khi câu hỏi là published container port.

NAT có thể đổi IP/port trước chain sau. Phải biết rule nhìn địa chỉ ở giai đoạn nào, không so port origin với mọi rule máy móc.

### 3.4. Lớp ngoài Netfilter

Cloud security group/ACL, hypervisor, router, load balancer hoặc proxy có thể ảnh hưởng kết nối. Socket binding, app policy, eBPF/XDP/tc có thể ngoài nhóm lệnh Netfilter của bài.

Một ảnh nft/iptables rỗng chỉ giới hạn kết luận về backend/namespace đã đọc. Không gọi toàn đường là không có lọc.

## 4. Kiểm kê công cụ và service

### 4.1. Xem binary, không cài mới

~~~bash
command -v ufw
command -v firewall-cmd
command -v nft
command -v iptables
command -v ip6tables
command -v iptables-save
command -v ip6tables-save
~~~

Command vắng không chứng minh backend không có rule. Tool có thể chưa cài/PATH khác trong môi trường hiện tại.

Đọc version các tool thật sự có:

~~~bash
ufw --version
nft --version
iptables --version
ip6tables --version
~~~

Kiểm mỗi kết quả, không bỏ lỗi ở command đầu vì command cuối đạt.

### 4.2. Package chỉ là dấu hiệu khả năng

~~~bash
dpkg-query -W ufw nftables iptables firewalld netfilter-persistent iptables-persistent
~~~

Package vắng có thể làm lệnh báo lỗi cho tên đó. Ghi từng tên, không gọi toàn inventory thất bại.

Package có mặt có thể là dependency, công cụ chẩn đoán hoặc tàn dư migration; chưa là owner.

### 4.3. Active và enabled khác nhau

~~~bash
systemctl list-unit-files 'ufw*' 'firewalld*' 'nftables*' 'netfilter-persistent*'
~~~

Sau inventory, đọc is-active/is-enabled/status của đúng candidate có thật, ví dụ:

~~~bash
systemctl is-active ufw.service
systemctl status ufw.service --no-pager
systemctl is-enabled ufw.service
~~~

| Dữ liệu | Ý nghĩa | Giới hạn |
|---|---|---|
| Enabled | Có cơ chế kích hoạt theo unit | Chưa chứng minh nạp thành công |
| Active/running | Daemon/process active | Chưa là owner mọi rule |
| Active/exited | Oneshot có thể đã xong | Rule vẫn có thể còn |
| Inactive | Unit không active | Rule từ nguồn khác/vẫn lưu trong kernel có thể có |
| Failed | Unit có lỗi | Chưa chứng minh ruleset rỗng |
| Unit not found | Không có unit theo tên | Chưa phủ định CLI/script/agent |

Không start/restart/reload/stop để xem có tác dụng không. Unit có thể có ExecStart/ExecStop thay policy; stop không phải thao tác đọc.

### 4.4. Đọc unit và log tìm nguồn

Với unit đã có:

~~~bash
systemctl cat nftables.service
systemctl cat netfilter-persistent.service
~~~

Tìm binary/file/plugin và drop-in trong ExecStart/ExecReload/ExecStop. Đọc không là thực thi.

Log candidate:

~~~bash
sudo journalctl -b -u nftables.service --no-pager -n 60
sudo journalctl -b -u ufw.service --no-pager -n 60
~~~

Chọn boot/time đúng. Dòng loaded rules cũ không chứng minh mọi thay đổi sau còn do unit đó.

Không xuất cả journal traffic/người dùng khác. Giữ đoạn provenance cần thiết đã che.



## 5. Nhận diện iptables-nft và iptables-legacy

### 5.1. Tên iptables chưa nói backend

Version mô phỏng:

~~~text
iptables v1.8.x (nf_tables)
iptables v1.8.x (legacy)
~~~

`nf_tables` cho biết tool dùng API nftables; `legacy` là backend xtables legacy. Không dùng số phiên bản 1.8 đơn lẻ để đoán.

Hai bộ binary có thể cùng được cài. Tên mặc định iptables có thể qua alternatives/symlink. Xem [xtables-nft(8)](https://man7.org/linux/man-pages/man8/xtables-nft.8.html).

### 5.2. Đọc lựa chọn, không đổi

Nếu alternatives entry tồn tại:

~~~bash
update-alternatives --display iptables
update-alternatives --display ip6tables
~~~

Đọc thêm symlink binary đã xác định khi cần. Không chạy chế độ chọn/config alternatives để thử backend khác.

Đổi command mặc định không migrate rule cũ. Nó có thể làm manager sau đó ghi backend khác. IPv4/IPv6 và save tools cũng cần nhận diện, không suy từ một entry.

### 5.3. Hai view của nf_tables

Nếu iptables dùng nf_tables, một phần rule hiện cả trong iptables và nft view. Không cộng dòng hai view thành hai bộ policy độc lập.

Iptables view không là biểu diễn đầy đủ mọi native nft construct. Table/set/map/rule native có thể không được diễn giải đầy đủ qua xtables frontend.

Nếu có cảnh báo incompatible table hoặc khuyên dùng nft, giữ thông báo và đọc native view. Không flush/recreate để iptables đọc được.

### 5.4. Legacy không hiện qua nft

Nft list quan sát nf_tables trong namespace hiện tại, không liệt kê mọi legacy rule. Khi có bằng chứng legacy/migration, đọc đúng view được phép.

Mixed backend có thể cùng ảnh hưởng đường packet theo hook/topology. Ghi nhận, không tự xóa một bên.

### 5.5. Tool tường minh theo bằng chứng

Chỉ gọi binary đã có/phù hợp:

~~~bash
iptables-nft --version
iptables-legacy --version
ip6tables-nft --version
ip6tables-legacy --version
~~~

Nếu cần view tương ứng và tool tồn tại:

~~~bash
sudo iptables-nft-save -c
sudo ip6tables-nft-save -c
sudo iptables-legacy-save -c
sudo ip6tables-legacy-save -c
~~~

Không chạy mọi nhánh trên mọi host khi không cần. Không cài gói/modprobe để mở rộng inventory. Permission denied/command missing không là kết quả 0 rule.

## 6. Đọc nftables runtime

### 6.1. Native view

~~~bash
sudo nft -n -a list ruleset
sudo nft list tables
~~~

-n giữ dạng numeric; -a hiển thị handle. Không bật reverse DNS chỉ để output đẹp vì có thể tạo lookup và che địa chỉ.

List không cần nạp một file ruleset. Không thêm -f /etc/nftables.conf vào lệnh đọc: -f lấy command từ file và có thể thực thi thay đổi.

Sau khi biết family/table/chain thật:

~~~bash
sudo nft -n -a list table inet host_filter
sudo nft -n -a list chain inet host_filter input
~~~

Tên chỉ dùng nếu đã xuất hiện. Không tạo table/chain để command list thành công.

### 6.2. Family

| Family | Phạm vi khái quát |
|---|---|
| ip | IPv4 |
| ip6 | IPv6 |
| inet | IPv4/IPv6 theo expression |
| arp | ARP |
| bridge | Bridge traffic theo hook/thiết kế |
| netdev | Hook thiết bị như ingress/egress theo hỗ trợ |

Table inet không làm mọi rule tự match cả hai family. Expression ip saddr là IPv4; ip6 saddr là IPv6.

Không thấy một IPv4 allow 22 rồi tuyên bố IPv6 SSH cũng allow.

### 6.3. Base và regular chain

Base chain có type/hook/priority và là entry point phù hợp. Regular chain không tự nhận packet chỉ vì tên input; cần được tham chiếu qua flow đúng.

Đọc theo thứ tự:

~~~text
Family → table → chain
Base hay regular?
Type/hook/priority?
Policy nếu có?
Rules theo thứ tự?
Jump/goto/return đi đâu?
~~~

Tên chain native không có phép thuật của built-in iptables. Base chain tên tùy ý vẫn có thể móc hook input.

### 6.4. Priority và verdict

Trong cùng hook phù hợp, priority thấp xét trước. Không dùng thứ tự table in ra hoặc chữ cái tên chain làm thứ tự packet.

Accept ở một base chain chưa bảo đảm packet không bị drop ở chain/hook sau. Drop chấm dứt đường xử lý tương ứng; accept ở nơi sau không cứu packet đã bị drop.

Đọc đủ chain của đường traffic. Cơ chế được mô tả tại [nft(8)](https://manpages.debian.org/bookworm/nftables/nft.8.en.html).

Hai base chain cùng priority không nên được phân tích bằng một thứ tự suy từ output. Ghi giới hạn và xem thiết kế ordering, không dựa vào giả định ổn định không được bảo đảm.

### 6.5. Ví dụ để đọc, không apply

~~~nft
table inet host_filter {
    chain input {
        type filter hook input priority 0; policy drop;
        iifname "lo" accept
        ct state established,related accept
        ip saddr 10.99.0.0/24 tcp dport 22 counter packets 12 bytes 720 accept
        counter packets 3 bytes 180 drop
    }
}
~~~

Đây là output mô phỏng, không phải file nạp.

Input là base chain; policy cuối drop. Loopback và established/related được xử lý trước rule SSH theo source IPv4. Counter của rule 22 không là số login; established traffic có thể không tới dòng đó.

Không nói 12 kết nối SSH thành công từ 12 packets. Counter còn có vòng đời/reset và scope riêng.

### 6.6. Set/map cần đọc dữ liệu tham chiếu

Một rule dùng @allowed_sources chưa in mọi source ở ngay dòng đó. Khi set đã tồn tại:

~~~bash
sudo nft -n list set inet host_filter allowed_sources
~~~

Không dùng terse output che set content rồi kết luận đã biết allowlist. Element timeout có thể hết hạn; snapshot cần timestamp.

Không thêm/sửa element trong bài. Quyền thiếu hoặc object không đầy đủ phải được ghi như dữ kiện thiếu.

### 6.7. Handle không là policy ID vĩnh viễn

Handle nhận diện object trong runtime snapshot, có thể đổi sau recreate/reload. Nó không thay owner/source config.

Bài chỉ dùng handle để trích dẫn bằng chứng. Không sinh delete command theo handle cũ trong báo cáo quan sát.

## 7. Đọc iptables và ip6tables runtime

### 7.1. Save là dump, không là persistence save

Với backend mặc định đã nhận diện:

~~~bash
sudo iptables-save -c
sudo ip6tables-save -c
~~~

-c thêm counter. Không -t thì xuất các table sẵn có theo tool; chưa chứng minh mọi table/module tiềm năng đều hiện.

Iptables-save dump stdout khác netfilter-persistent save ghi nguồn bền vững. Bài không gọi restore hoặc persistence save.

Chi tiết tại [iptables-save(8)](https://man7.org/linux/man-pages/man8/iptables-save.8.html).

### 7.2. -S và -L

Sau khi biết table cần xem:

~~~bash
sudo iptables -t filter -S
sudo iptables -t filter -L -n -v --line-numbers
~~~

-S đọc rule specification/policy; -L -n -v đọc dạng bảng/counters. Thiếu -t thường chỉ filter, không bao phủ NAT/mangle/raw/security.

Chỉ định table có thể kéo theo module load theo kernel/tool. Inventory ban đầu ưu tiên save không -t; không tự modprobe để có output.

Không thêm -Z: nó reset counters, vượt phạm vi.

### 7.3. Policy built-in và user chain

Dữ liệu mô phỏng:

~~~text
*filter
:INPUT DROP [0:0]
:FORWARD DROP [0:0]
:OUTPUT ACCEPT [0:0]
:APP_INPUT - [0:0]
-A INPUT -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT
-A INPUT -i lo -j ACCEPT
-A INPUT -j APP_INPUT
-A APP_INPUT -s 10.99.0.0/24 -p tcp --dport 22 -j ACCEPT
COMMIT
~~~

Không thực thi đoạn này bằng restore.

APP_INPUT là user chain; quay về caller khi không có verdict phù hợp còn phụ thuộc flow/policy caller. Đọc jump từ INPUT và đường khác, không chỉ tên chain con.

OUTPUT ACCEPT không nói inbound allow. Cơ chế table/target có tại [iptables(8)](https://man7.org/linux/man-pages/man8/iptables.8.html).

### 7.4. IPv6 là ảnh riêng

Iptables IPv4 không đại diện IPv6. Nếu host/dịch vụ dùng IPv6, cần snapshot family đó. Không có quyền/hỗ trợ thì ghi chưa quan sát, không ghi bảo vệ giống IPv4.

### 7.5. Counter và vị trí

Line number là vị trí hiện tại, dễ đổi khi manager cập nhật. Counter tăng chỉ chứng minh match/statement trong scope/khoảng đã đo, không chứng minh ứng dụng hoàn tất.

Counter 0 có thể do rule trước đã xử lý, chưa có traffic, sai path/family, offload hoặc vừa reload. NAT thường xét packet đầu tạo connection, không so counter NAT với mọi packet data.

Không reset counter để tạo mốc đo mới; ghi hai mẫu thời gian và delta khi có lý do quan sát.



## 8. Đọc UFW đúng phạm vi

### 8.1. Status và reports

Khi tool đã có:

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
~~~

Verbose giúp đọc trạng thái/default của UFW; numbered đánh số rule do giao diện quản lý; added hỗ trợ xem khai báo tương ứng.

Số UFW không là nft handle hoặc vị trí vĩnh viễn. Bài không dùng delete theo số.

Status không hiển thị đầy đủ mọi before/after rule files. Có thể đọc sâu hơn:

~~~bash
sudo ufw show raw
sudo ufw show before-rules
sudo ufw show user-rules
sudo ufw show after-rules
~~~

Chọn report cần thiết. Raw mở rộng view theo cơ chế/backend UFW, không bao phủ mọi namespace/backend/native construct trên host. Xem [ufw(8)](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html).

Lỗi quyền/backend hoặc warning phải được giữ. Không enable/reload UFW để lấy report.

### 8.2. Inactive không là “không có firewall”

UFW inactive không phủ định native nft, legacy rules khác, container/VPN/security agent, namespace khác hoặc cloud/hypervisor filtering.

UFW active cũng chưa chứng minh mọi incoming/routed traffic đáp ứng policy. Phải đọc rule/default/path thật.

### 8.3. Hướng và family

Mẫu rút gọn:

~~~text
Status: active
Default: deny (incoming), allow (outgoing), deny (routed)

To                         Action      From
22/tcp                     ALLOW IN    10.99.0.0/24
443/tcp                    ALLOW IN    Anywhere
443/tcp (v6)               ALLOW IN    Anywhere (v6)
~~~

ALLOW IN nói hướng tới host theo rule. Source subnet không là mọi nguồn. Family v6 cần đọc riêng; routed khác socket local.

Allow port không tạo listener hoặc chứng minh ứng dụng/TLS đúng. Không suy SSH IPv6 allow khi chỉ thấy IPv4 rule.

### 8.4. App profile khác listener

~~~bash
sudo ufw app list
sudo ufw app info OpenSSH
sudo ss -lntup
~~~

OpenSSH chỉ dùng nếu profile tồn tại. Profile định nghĩa ports/protocol theo file, không tự đọc mọi đổi Port/ListenAddress của sshd.

Sshd nghe 2222 nhưng profile mô tả 22 thì profile ALLOW chưa chứng minh 2222 được phép. Socket listen và firewall allow là hai lớp khác nhau.

### 8.5. Nguồn UFW

Các path thường cần xem khi inventory chỉ tới UFW:

~~~text
/etc/ufw/ufw.conf
/etc/default/ufw
/etc/ufw/user.rules
/etc/ufw/user6.rules
/etc/ufw/before.rules
/etc/ufw/before6.rules
/etc/ufw/after.rules
/etc/ufw/after6.rules
~~~

Không mặc định mọi path tồn tại. Đọc đúng file liên quan, không sửa/thực thi.

Đối chiếu file với manager report/runtime và automation. Nếu Ansible/cloud-init/image pipeline tạo file, owner nguồn là hệ đó; UFW là frontend áp.

Tên ufw-* chỉ là manh mối, chưa chứng minh tác giả hiện tại hoặc mọi rule trong chain đều do cùng nguồn.

## 9. Firewalld runtime và permanent

Chỉ dùng nhánh này trên host đã có firewalld theo inventory. Không bật nó lên host UFW để làm bài.

### 9.1. State và bindings

~~~bash
firewall-cmd --version
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --get-default-zone
~~~

Running nói daemon active, không phán quyết mọi port. Không running thì ghi kết quả, không start để query.

Active zones có interface/source bindings. Default zone không buộc mọi packet dùng zone đó khi đã có binding khác.

### 9.2. Đọc đúng zone

Với zone public thật đã được xác định:

~~~bash
sudo firewall-cmd --zone=public --list-all
sudo firewall-cmd --permanent --zone=public --list-all
~~~

Khi cần toàn zones:

~~~bash
sudo firewall-cmd --list-all-zones
sudo firewall-cmd --permanent --list-all-zones
~~~

Không --permanent là runtime của query đó. Có --permanent đọc nguồn permanent, không tự áp nó.

Không nhầm list với add/remove/change. Không reload để hai view giống nhau.

### 9.3. Services, ports và policies

Zone có thể chứa service names, ports, rich rules, source binding, forwarding/NAT hoặc cấu trúc khác theo bản.

Đọc definition service thật khi cần:

~~~bash
sudo firewall-cmd --info-service=ssh
~~~

Policies có thể tác động giữa các scope. Nếu help/man của bản có hỗ trợ:

~~~bash
sudo firewall-cmd --get-policies
sudo firewall-cmd --list-all-policies
sudo firewall-cmd --permanent --list-all-policies
~~~

Một list-all của default zone chưa là toàn firewalld. Direct interface/legacy integration hiện có có thể cần đọc riêng, không tạo direct rule mới.

Các queries được mô tả tại [firewall-cmd](https://firewalld.org/documentation/man-pages/firewall-cmd.html). Không nâng cấp daemon chỉ để có option mới.

### 9.4. Sai khác hai view là dữ kiện

~~~text
Runtime public có 8443/tcp
Permanent public không có 8443/tcp
~~~

Có thể có runtime-only change; trước kết luận phải chắc cùng zone/host và thời điểm liên quan.

Không gọi runtime-to-permanent để “backup”. Nó ghi runtime chưa review vào nguồn dài hạn. Reload/start/restart có thể thay runtime theo permanent và semantics bản cài.

Bài chỉ đọc/ghi sai khác. Xem [firewalld: Runtime versus Permanent](https://firewalld.org/documentation/configuration/runtime-versus-permanent.html).

### 9.5. Backend và nguồn

Đọc version, daemon config, zone/policy files và generated kernel tables. Không kết luận backend từ default trong bài cũ.

Nếu source of truth là firewalld zone/policy, generated nft rule là đầu ra. Sửa rule đó bằng tay không tự là cấu hình bền vững và có thể bị manager thay lại.

## 10. Nguồn bền vững và tác nhân nạp

### 10.1. Nft source không luôn là một path cố định

/etc/nftables.conf là candidate thường gặp, nhưng đọc ExecStart và Include tree thật. File có thể tồn tại mà không được nạp; unit có thể nạp path khác.

Khi path thật đã xác định:

~~~bash
sudo stat -c '%U:%G %a %y %F %n' -- /etc/nftables.conf
sudo cat -- /etc/nftables.conf
~~~

Không chạy file bằng nft -f hoặc shell. Comment managed-by/mtime hỗ trợ điều tra, chưa chứng minh process nào ghi.

### 10.2. Iptables persistence

Netfilter-persistent dùng plugins để nạp/lưu rule. Deployment iptables-persistent có thể dùng rules.v4/rules.v6; đọc plugin/unit/config thật để xác định.

Runtime có thể khác file lưu từ boot. Không save để đè file bằng runtime chưa review, không start/reload để thử nguồn nào thắng.

Cơ chế tại [netfilter-persistent(8)](https://manpages.debian.org/bookworm/netfilter-persistent/netfilter-persistent.8.en.html).

### 10.3. Automation có thể sở hữu nguồn

~~~text
Configuration management → UFW/nft source → loader
Image/cloud-init → initial policy
Container/CNI agent → dynamic network rules
VPN/security agent → tunnel hoặc block rules
Timer/script → refresh set/list
~~~

Nhìn frontend chưa biết ai được quyền sửa. File được sinh cần thay ở source quản lý, không liên tục chữa đầu ra bị ghi lại.

Bắt đầu từ unit/process/log có dấu hiệu. Không đọc mọi script/metadata không liên quan chỉ vì có quyền root.

### 10.4. Tên chain không là chứng thư owner

Ufw-*, DOCKER, LIBVIRT_*, KUBE-* hay table firewalld gợi ý tác nhân. Một người vẫn có thể đặt tên giống, hoặc chain là tàn dư.

Kết hợp runtime, manager query, unit/process/version, source files, log/deployment record và owner xác nhận. Ghi mức chắc chắn: đã xác minh, có dấu hiệu hoặc chưa xác định.

Không gắn owner chắc chắn rồi sửa dữ liệu người khác chỉ từ prefix tên.

### 10.5. Container port publishing

Container engine có thể tạo NAT/forwarding. Host input rule không luôn là nơi packet tới published container port đi qua.

Docker backend/tích hợp phụ thuộc bản/config; không mặc định mọi Docker có cùng chains. Xem [Docker: Packet Filtering and Firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/).

Không disable engine firewall hoặc restart container runtime để xem rule biến mất. Có thể làm hỏng NAT/isolation/forwarding. Không stop libvirt/VPN để xác định owner bằng gián đoạn.

Đọc đúng container/network endpoint được cấp. Bài không yêu cầu thêm user vào docker group hay inspect secrets của mọi workload.

### 10.6. Quan sát thay đổi thụ động

Khi câu hỏi yêu cầu và được phép:

~~~bash
sudo timeout 15s nft monitor ruleset
~~~

Nó quan sát sự kiện nf_tables theo tool, không tự xác định mọi PID/user/source intent. Hết timeout có thể trả code timeout, không là firewall lỗi.

Không thêm rule chỉ để monitor có output. Monitor trace là scope khác, cần tracing được thiết lập; bài không bật nftrace/TRACE.

Không thấy đổi trong 15 giây chỉ giới hạn khoảng đó, chưa chứng minh boot/reconnect sau không có cập nhật.



## 11. Lab kiểm kê chỉ đọc trên Ubuntu VM

### 11.1. Mục tiêu và fixture

Người quản lý chuẩn bị VM riêng đã có firewall; học viên không dựng lại từ rule mẫu.

~~~text
VM Ubuntu:       10.99.0.10/24
NIC:             enp1s0
Client quản trị:  10.99.0.20
Client khác:      10.99.0.21

UFW active, iptables frontend dùng nf_tables.
Native table inet lab_guard cũng đã có.
Loader: lab-firewall-overlay.service
Source overlay: /etc/nftables.d/lab-guard.nft
~~~

Dữ liệu là contract fixture, không suy từ máy của bạn. Chỉ đọc unit/path khi lab thật cung cấp.

Điều kiện bổ sung: console và quyền đọc đã cấp; host namespace được xác nhận; không có thay đổi/workload cạnh tranh; UFW sở hữu policy nền, overlay có owner riêng; không có firewalld/container/VPN trong fixture chính. IPv6 có dữ liệu riêng nếu được dùng.

Legacy rules không có theo thông tin quản lý, nhưng học viên vẫn cần đọc view hoặc ghi giới hạn bằng chứng. Không cần gửi packet, quét port hoặc mở kết nối mới để hoàn thành inventory.

Nếu host khác contract, ghi thực tế. Không enable UFW, tạo overlay hay stop firewalld để ép khớp.

### 11.2. Kết quả cần nộp

Báo cáo trả lời:

1. Namespace/family đang đọc?
2. Tool mặc định và backend?
3. UFW báo gì, report thiếu gì?
4. Các native table/base chain/hook liên quan?
5. Legacy đã kiểm tới đâu?
6. Runtime/source/loader từng nhóm?
7. Owner đã xác minh hay suy đoán?
8. Accept/drop nào cần xem toàn đường?
9. Lớp ngoài host nào chưa quan sát?
10. Có thực hiện lệnh thay policy không?

Không bắt buộc số dòng output giống mẫu. Kết luận cần scope và bằng chứng.

### 11.3. Bước A — context và thời điểm

~~~bash
date -u --iso-8601=seconds
hostname
id
cat /etc/os-release
readlink /proc/self/ns/net
ip -br link
ip -br address
~~~

Ghi host identity, user/quyền, namespace được cấp, interface/family. Nếu đang ở container shell thay host VM, dừng kết luận về host và lấy đúng scope qua quy trình lab.

Không tạo/xóa/chuyển namespace để chữa thiếu dữ liệu.

### 11.4. Bước B — tool/backend

Theo inventory thật:

~~~bash
command -v ufw
command -v nft
command -v iptables
command -v ip6tables
ufw --version
nft --version
iptables --version
ip6tables --version
update-alternatives --display iptables
update-alternatives --display ip6tables
~~~

Expected frontend dùng nf_tables. Ghi phần backend, không chỉ version number.

Nếu legacy khác fixture, báo khác biệt và tiếp tục quan sát đúng phạm vi. Không đổi alternatives.

### 11.5. Bước C — manager view

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show raw
systemctl status ufw.service --no-pager
systemctl status lab-firewall-overlay.service --no-pager
systemctl cat lab-firewall-overlay.service
~~~

Đọc UFW sources theo mục 8, chưa gán mọi rule cho UFW. Active/exited của overlay có thể là loader đã chạy, không cần daemon thường trực.

Không reload/stop để xem table biến mất.

### 11.6. Bước D — kernel views

~~~bash
sudo nft -n -a list ruleset
sudo iptables-save -c
sudo ip6tables-save -c
~~~

Nếu tool legacy đã có và được giao:

~~~bash
sudo iptables-legacy-save -c
sudo ip6tables-legacy-save -c
~~~

Giữ stderr/exit status của lỗi. Failed command không là empty backend.

So xtables-nft view với nft. Cùng object hiện cả hai view không là hai owner hoặc hai bản firewall độc lập.

### 11.7. Bước E — nguồn overlay

Sau khi unit xác nhận đúng source:

~~~bash
sudo stat -c '%U:%G %a %y %F %n' -- /etc/nftables.d/lab-guard.nft
sudo cat -- /etc/nftables.d/lab-guard.nft
sudo journalctl -b -u lab-firewall-overlay.service --no-pager -n 40
~~~

Không nạp file. So semantics source/runtime, không so byte vì runtime có handles/counters/format khác.

Nếu Include khác, đọc đúng liên kết được cấp. Không tìm mọi script firewall trên toàn filesystem.

### 11.8. Dữ liệu mô phỏng để phân tích

UFW report:

~~~text
22/tcp   ALLOW IN   10.99.0.0/24
443/tcp  ALLOW IN   Anywhere
~~~

Native snapshot còn có:

~~~nft
table inet lab_guard {
    chain inbound_guard {
        type filter hook input priority 10; policy accept;
        ip saddr 10.99.0.21 tcp dport 443 counter packets 4 bytes 240 drop
    }
}
~~~

Không apply. Trả lời:

- UFW allow 443 đã đủ kết luận client .21 luôn tới dịch vụ chưa?
- Rule overlay match family/source/port nào?
- Accept ở chain trước còn có thể bị drop ở overlay sau không?
- Counter 4 có là 4 request HTTP thành công?
- Expression ip saddr ở đây match IPv6 không?

Muốn suy hành vi thật cần đủ các chain/hook/priorities và rules trước. Đoạn rút gọn không bao phủ dữ liệu chưa in.

### 11.9. Listener là bằng chứng bổ sung

~~~bash
sudo ss -lntup
~~~

Ghi bind/protocol/port của fixture. Không lấy firewall allow làm bằng chứng có listener, hoặc listener làm bằng chứng toàn đường cho phép.

Bài không gọi curl/nc/scan vì mục tiêu inventory. Bài connectivity riêng cần tuple nguồn/đích, expected response và phép thử hữu hạn.

### 11.10. Bảng owner của fixture

| Scope | Runtime | Source/loader | Owner | Kết luận |
|---|---|---|---|---|
| UFW chains | UFW active/raw và nf_tables tương ứng | UFW files/boot integration | UFW policy của lab | Xác minh trong scope |
| inet lab_guard | Table/hook/rule hiện có | Unit + source + log | Overlay của lab | Xác minh |
| Legacy IPv4/IPv6 | View đã đọc hoặc lỗi cụ thể | Chưa có source nếu không thấy rule | Không thấy rule trong view đó | Không suy ngoài namespace |
| Cloud/edge | Chưa đọc | Ngoài VM | Chưa xác định | Chưa quan sát |

Không ghi cloud owner NONE chỉ vì thiếu dữ liệu. Nft in mọi table không nghĩa nft là chủ quản lý tất cả.

### 11.11. Kết thúc không cần restore firewall

Không đổi rules nên không disable/reload/restore policy. Chỉ đóng monitor nếu mở và quản lý output đã lưu.

Không nạp snapshot ngược lại để khôi phục sau một thao tác đọc. Counters/timeout sets có thể đổi do hoạt động bình thường; không yêu cầu mọi byte giữa T1/T2 giống nhau.

## 12. Counter và drift không cần thay hệ thống

### 12.1. Delta cần cùng object/scope

Trừ counter có ý nghĩa khi cùng namespace/backend/rule và biết thời gian. Recreate/reload có thể đổi object/handle; không trừ hai số thuộc hai rule khác nhau.

Ghi:

~~~text
T1/T2 UTC:
Family/table/chain/rule condition:
Handle hoặc identity snapshot:
Counter packet/byte:
Có reload/recreate trong khoảng không:
Traffic nền có thể match:
Phép thử traffic có được giao không:
~~~

Không reset counters hoặc phát packet chỉ để có số đẹp trong nhiệm vụ quan sát.

### 12.2. Không là kết quả ứng dụng

Accept counter có thể tăng rồi packet bị drop về sau hoặc app không trả. Drop counter không biết password/key đúng.

Connection có nhiều packet; NAT và filter có cách đếm khác. Thiếu counter không nghĩa rule không dùng.

### 12.3. Phân loại runtime drift

| Khác biệt | Câu hỏi |
|---|---|
| Counter tăng | Traffic nào, cùng rule không? |
| Set timeout mất element | Có phải policy động? |
| Handle đổi | Có recreate không? |
| Rule mới | Agent/manager nào có thể tạo? |
| File đổi, runtime chưa đổi | Đã apply chưa? |
| Runtime không có trong file | Dynamic source khác? |
| Firewalld permanent/runtime khác | Lịch sử thay đổi ở lớp nào? |

Không gọi mọi khác biệt là tấn công, cũng không mặc định bình thường. Giữ bằng chứng thời điểm và owner liên quan.

### 12.4. Comment không xác nhận tác giả

Counter/comment không chứa chứng thực ai tạo. Event monitor cũng chưa là đầy đủ process provenance.

Nếu thiếu dữ liệu, ghi chưa xác định tác nhân và nguồn tiếp cần xem. Mtime một file không tự xác định người tạo rule trong kernel.

## 13. Kết luận quyền sở hữu

### 13.1. Ba mức chắc chắn

| Mức | Cách viết |
|---|---|
| Đã xác minh trong scope | Unit nạp source X, runtime Y và query/log cùng hỗ trợ |
| Có dấu hiệu | Prefix chain của manager nhưng chưa có source/owner hiện tại |
| Chưa xác định | Rules có mặt, quyền/source còn thiếu |

Không bịa owner để điền bảng. Khoảng trống được mô tả chính xác giúp bước sau đúng quyền.

### 13.2. Thay đổi tương lai phải về nguồn

UFW/firewalld/native file/container agent đều có nguồn/invariants riêng. Generated kernel rule không nên được sửa tay chỉ vì handle dễ tìm; manager có thể ghi lại hoặc mất đồng bộ.

Bài dừng ở bản đồ owner và đề xuất dữ liệu tiếp. Thêm rule là công việc khác cần yêu cầu truy cập, rollback và kiểm chứng.

### 13.3. Snapshot không tự là recovery plan

Dump có ích cho điều tra. Restore toàn bộ dump trên host có dynamic manager, namespace hoặc conntrack khác chưa chắc tạo hành vi đúng.

Không gọi stdout file là disaster recovery hoàn chỉnh. Cần source, topology, manager state và quy trình phục hồi đã thử riêng.


## 14. Những ca dễ kết luận sai

Các ca độc lập, không cộng các rules của ca này vào ca khác.

### 14.1. UFW inactive nhưng native nft có drop

Dữ liệu:

~~~text
UFW: inactive
nft: có table inet site_filter, base chain input policy drop
iptables mặc định: nf_tables
nftables.service: active/exited
ExecStart của unit chỉ tới file source có site_filter
~~~

Có bằng chứng policy nf_tables tồn tại và một loader/source có liên hệ. UFW inactive không phủ định nó.

Cần đối chiếu source/runtime/log và chủ source để xác nhận owner. Không enable UFW để “bảo vệ lại”; làm vậy thêm một manager vào tình huống chưa kiểm đủ.

### 14.2. Nft rỗng nhưng legacy không rỗng

~~~text
nft list ruleset: thành công, không có table
iptables --version: legacy
iptables-save: có INPUT policy DROP và user chains
~~~

Hai view không mâu thuẫn: chúng đọc backend khác. Kết luận phù hợp là chưa thấy nf_tables rules trong scope đó nhưng legacy rules hiện diện.

Không migrate hoặc đổi alternatives trong bài. Không gọi nft trống là kernel không lọc.

### 14.3. Service nftables inactive nhưng rules còn

Nguồn có thể được nạp bằng CLI/script trước đó, một unit khác hoặc còn trong kernel từ loader đã hoàn tất. Service state không là bảng truth cho mọi rule.

Đọc unit thật, source, log và timeline. Không start/stop nftables.service để kiểm nguồn: unit có thể nạp/flush policy khác.

### 14.4. UFW cho phép nhưng dịch vụ vẫn không tới được

Có thể listener không có, bind khác IP/family, cloud ACL chặn, route sai, rule khác ở hook sau hoặc traffic đi forwarding path/container.

Đọc tuple nguồn/đích/protocol/family, listener, toàn đường rules và lớp hạ tầng được phép. Một UFW allow không là bằng chứng connectivity.

Bài inventory có thể chỉ kết luận policy đã thấy. Phép connectivity cần được giao riêng; không quét port hoặc mở rộng allow để tìm kết quả xanh.

### 14.5. Docker published port và host INPUT

Nếu destination bị DNAT tới container, packet có thể theo forward path. Rule INPUT host không chắc là nơi quyết định traffic đó.

Đọc runtime backend, NAT/forwarding, container mapping đã được cấp và namespace liên quan. Không sửa INPUT để thử khi packet không qua đó.

Không mặc định một chain Docker cụ thể có mặt ở mọi backend/version, cũng không rút engine rules để đặt policy host lên trên một cách mù.

### 14.6. Counter drop bằng 0

Rule có thể chưa gặp traffic, bị rule trước che, sai family/hook/source, vừa recreate hoặc có data path khác. Không đủ kết luận rule thừa hoặc firewall không chặn.

Cần object identity, thời điểm, traffic scope và rule trước. Không phát scan hay reset counters để tạo bằng chứng ngoài nhiệm vụ.

### 14.7. Established session sống sau rule đổi

Một established/related rule phía trước có thể cho phép phiên hiện có đi tiếp trong khi kết nối mới bị hạn chế theo policy.

Vì vậy phiên SSH cũ còn sống chưa chứng minh một admin mới sẽ vào được. Inventory nên nhận diện stateful path; bài không mở/đóng phiên quản trị để thử.

Nếu thực hiện thay đổi firewall ở bài khác, kiểm kết nối mới và có console là điều kiện riêng, không suy an toàn chỉ từ session hiện tại.

### 14.8. Firewalld runtime có port, permanent không có

Có thể là runtime-only change. Không gọi save/reload ngay: một thao tác có thể làm mất runtime hoặc lưu dài hạn trạng thái chưa được review.

Ghi cùng zone/policy và sự khác nhau. Tìm lịch sử/owner rồi đề xuất quyết định giữ/rút tại đúng nguồn. Bài chỉ quan sát.

### 14.9. Hai manager cùng có mặt

UFW package và firewalld package có thể cùng cài; không chứng minh cả hai đang áp cùng scope. Cả hai service báo active cũng chưa cho biết rule ownership từng phần.

Kết hợp query runtime, backend, source và log. Nếu thấy chồng scope, mô tả xung đột tiềm năng và quyền quản lý cần làm rõ.

Không chọn manager “quen hơn” rồi disable cái còn lại. Mục tiêu kiểm kê là làm rõ trước thay đổi.

### 14.10. Lỗi quyền bị hiểu thành empty

~~~text
nft: Operation not permitted
Không có stdout rule
~~~

Đây là không đọc được, khác một command thành công trả empty. Có thể thiếu capability/namespace/quyền trong môi trường hiện tại.

Ghi lỗi và scope chưa quan sát. Không cấp quyền rộng cho container hoặc thay sandbox chỉ để hoàn thành bảng.

## 15. Quy trình kiểm kê ngắn có thể lặp lại

### 15.1. Bắt đầu bằng câu hỏi

~~~text
Tôi cần biết host đang có rules nào,
scope nào ảnh hưởng luồng cần xét,
và source/owner nào nên nhận thay đổi tương lai?
~~~

Không chuyển ngay sang “cần mở port X” nếu chưa biết path/owner. Thêm rule ở sai manager có thể không có tác dụng hoặc bị ghi lại.

### 15.2. Thứ tự thu bằng chứng

1. Context host/namespace/family và thời điểm.
2. Tool/version/backend mặc định.
3. Manager queries/service state.
4. Kernel runtime views tương ứng.
5. Sources/loaders/log của các nhóm rule đã thấy.
6. Dynamic manager và lớp ngoài host.
7. Bảng ownership/confidence/limits.

Có thể thực hiện các bước đọc độc lập theo nhóm, nhưng cần giữ timestamp và quan hệ giữa chúng. Hệ động có thể đổi giữa hai lệnh; không gọi snapshot nhiều thời điểm là một giao dịch nguyên tử toàn hệ thống.

### 15.3. Ghi đủ lỗi, không chỉ stdout

Báo cáo cần cả command, exit status/stderr liên quan và quyền/scope. Một command không tồn tại hoặc không được phép không là bằng chứng backend trống.

Không pipe mọi thứ qua bộ lọc bỏ warning. Đọc bản đầy đủ trước khi trích phần nhỏ.

### 15.4. Tránh lượng dữ liệu quá rộng

Ruleset có thể chứa IP quản trị, topology, block lists và comments nội bộ. Không cần đưa nguyên dump của host thật vào chat công khai.

Giữ bản quan sát trong nơi có quyền phù hợp theo quy trình; bản chia sẻ chỉ chứa dữ liệu cần để đánh giá kết luận. Che thông tin không làm mất quan hệ source/destination/family quan trọng.

Không dump conntrack của mọi người dùng hoặc mở log packet mới chỉ để làm báo cáo inventory dài hơn.

### 15.5. Tính đúng quan trọng hơn một nhãn duy nhất

Một kết luận tốt có thể là:

~~~text
Trong host network namespace đã được giao:
- Policy nền được UFW quản lý qua iptables-nft.
- Native table lab_guard do một loader riêng tạo từ source đã xác minh.
- Legacy views đã đọc thành công và không thấy rules trong các view đó.
- Chưa quan sát cloud/edge firewall.
- Không sửa policy hoặc persistence.
~~~

Nó hữu ích hơn câu “firewall là nftables” vì nêu ai chịu trách nhiệm và phần nào chưa biết.

## 16. Bài tập tự kiểm tra

Làm trước khi đọc hướng dẫn trả lời ở mục 17.

### Bài 1. Package và owner

UFW được cài nhưng status inactive; nft có table/rules. Có thể kết luận máy không có firewall hoặc nftables.service là owner không? Cần thêm bằng chứng nào?

### Bài 2. Hai frontend

Iptables --version có nf_tables và một rule hiện trong cả iptables-save lẫn nft. Có phải hai firewall độc lập cùng tạo một rule đó không? Cần ghi backend/tool ra sao?

### Bài 3. Nft rỗng

Nft list thành công trả empty, iptables-legacy-save có INPUT DROP. Kết luận phù hợp về từng backend là gì? Có nên đổi alternatives để hợp nhất không?

### Bài 4. Quyền đọc

Nft trả Operation not permitted, stdout trống. Vì sao không được ghi 0 rules? Nêu dữ kiện cần ghi trong báo cáo.

### Bài 5. Service state

Nftables.service active/exited hoặc inactive trong khi kernel có rules. Hai trạng thái có đủ xác định rule tồn tại/owner không? Đọc unit giúp câu hỏi nào?

### Bài 6. UFW reports

UFW status numbered có một allow 22. Nó có là toàn ruleset host không? Before/after rules và backend khác cần được xử lý thế nào?

### Bài 7. App profile

UFW profile OpenSSH cho 22, nhưng sshd listen 2222. Có được kết luận SSH port đang dùng đã allow không? Listener và firewall khác nhau ở đâu?

### Bài 8. Runtime/permanent

Firewalld runtime có 8443, permanent không có. Có nên reload hoặc runtime-to-permanent ngay để làm nhất quán không? Phải ghi và xác minh gì trước?

### Bài 9. Zone

Firewalld default zone public, NIC quản trị bind zone internal. Chỉ đọc public --list-all đã đủ cho traffic trên NIC quản trị chưa? Cần query nào?

### Bài 10. Base/regular chain

Native nft có regular chain tên input nhưng không có hook, không có chain nào tham chiếu tới nó. Có thể nói nó lọc mọi packet tới host không? Tên chain quyết định điều gì?

### Bài 11. Priority/verdict

Hai base chains cùng hook input, priority 0 và 10. Chain 0 accept packet, chain 10 drop cùng packet. Có thể xem accept đầu là bảo đảm packet tới app không? Nếu priority bằng nhau thì có nên dùng thứ tự output làm luật?

### Bài 12. Family

Table inet có rule ip saddr 10.99.0.0/24 tcp dport 22 accept. Rule đó có cho SSH IPv6 từ mọi nguồn không? Cần đọc những gì?

### Bài 13. Counter

Rule có counter packets 100. Có thể ghi 100 phiên thành công không? Counter 0 có đủ để xóa rule thừa không? NAT có đếm mọi data packet như filter không?

### Bài 14. Container

UFW deny một host port nhưng published container port vẫn reachable theo dữ liệu bài khác. Vì sao INPUT view có thể chưa là đường đúng? Cần inventory phạm vi nào?

### Bài 15. Nguồn bền vững

/etc/nftables.conf chứa rules khác runtime. Có thể nạp file để xem nó có phải nguồn chuẩn không? Cần truy nguồn bằng gì mà không thay policy?

### Bài 16. Prefix chain

Một chain tên DOCKER hoặc ufw-user-input có đủ chứng minh owner hiện tại không? Đề xuất ba loại bằng chứng hỗ trợ.

### Bài 17. Namespace

Iptables-save trong container rỗng. Có được kết luận host/cloud không có lọc không? Named netns list rỗng có phủ định mọi namespace khác không?

### Bài 18. Báo cáo inventory

Lập bảng cho fixture UFW + lab_guard gồm scope, backend, manager, source, loader, evidence, confidence và limits. Kể ít nhất ba thao tác không cần để hoàn thành bài.

## 17. Hướng dẫn trả lời — tách khỏi phần đề

### Đáp án bài 1

Không kết luận không firewall từ UFW inactive. Nft có rule chứng minh nf_tables runtime trong scope đã đọc, chưa chứng minh loader/source/owner.

Đọc manager queries, unit/process, source file được nạp, log/deployment record và chủ quản lý. Package/tool có mặt chỉ là khả năng, không là bằng chứng sở hữu.

### Đáp án bài 2

Có thể là hai frontend/view của cùng backend nf_tables, không phải hai bản rule độc lập. Ghi iptables frontend dùng nf_tables, native nft view nhìn được object tương ứng và owner policy cần xác định riêng.

Không đếm đôi và không sửa cùng rule bằng hai manager để thử. Iptables view có thể không biểu diễn đầy đủ native nft constructs khác.

### Đáp án bài 3

Chưa thấy nf_tables rules ở namespace đã đọc, nhưng legacy rules có mặt. Hai kết quả cùng đúng vì khác backend.

Không đổi alternatives trong inventory. Đổi binary mặc định không migrate rules và có thể làm tác nhân sau ghi backend khác. Ghi mixed/legacy scope và owner cần tìm.

### Đáp án bài 4

Command không đọc được, không phải thành công trả empty. Ghi command/version, lỗi/exit status, user/capability/namespace context và phạm vi chưa quan sát.

Không tự tăng privilege/container capabilities ngoài scope để lấp bảng. Xin dữ liệu qua chủ quản lý khi cần cho bước sau.

### Đáp án bài 5

Không đủ. Oneshot có thể nạp rules rồi active/exited; inactive không phủ định rules từ nguồn khác/vẫn tồn tại.

Unit giúp biết ExecStart/ExecStop/source/plugins và semantics loader. Đối chiếu log/runtime/source; không thực thi unit để xác định bằng gián đoạn.

### Đáp án bài 6

Không. Status là manager view có giới hạn. Đọc reports/raw và sources before/user/after khi liên quan, cùng kernel views của backend và namespace/family.

Không gọi raw UFW là bằng chứng mọi native nft/legacy/namespace trên hệ đều được bao phủ. Không dùng số numbered làm ID vĩnh viễn.

### Đáp án bài 7

Chưa đủ. Profile mô tả port 22 không tự theo thay đổi sshd port 2222. Đọc rule effective cho 2222 và path/family/source cần dùng.

Listener cho biết ứng dụng bind socket; firewall cho biết policy xử lý packet. Một bên không tự tạo hoặc chứng minh bên kia.

### Đáp án bài 8

Không làm ngay. Hai thao tác có thể làm mất runtime-only changes hoặc ghi permanent trạng thái chưa review.

Ghi zone/policy/host/time cùng khác biệt, tìm owner và lịch sử/source mong muốn. Việc quyết định lưu/rút là thay đổi riêng, không thuộc quan sát.

### Đáp án bài 9

Chưa đủ. Cần active-zone bindings, source/interface của traffic, zone internal và các policies liên quan, cùng runtime/permanent theo câu hỏi.

Default zone không thay binding đã chọn. Không đổi binding để làm test theo public.

### Đáp án bài 10

Không. Regular chain không có entry point tự động nếu không được gọi theo flow. Tên input chỉ là identifier trong native nft.

Base chain cần hook/type/priority phù hợp; phải xem jump/goto/callers và toàn path. Không gán semantics built-in iptables cho mọi chain trùng tên.

### Đáp án bài 11

Không. Packet accept ở chain trước vẫn có thể drop ở base chain/hook sau. Chain 10 drop trong giả định bài khiến packet không tới app theo đường đó.

Priority bằng nhau không nên suy order ổn định từ thứ tự list. Cần thiết kế/quan sát đúng cơ chế, ghi giới hạn thay vì đoán.

### Đáp án bài 12

Không. Expression ip saddr chỉ IPv4 source subnet cụ thể, dù table là inet. Cần IPv6 expression/policy, interfaces/source/path và các rule khác.

Một table chứa cả family không bảo đảm một dòng match cả hai. Không suy toàn IPv6 từ IPv4.

### Đáp án bài 13

Không. Packet counter không là connection/login/application success. Counter 0 chưa đủ xóa vì chưa có traffic, rule trước/path/family, timeout/reload hoặc data path khác.

NAT thường xét packet đầu connection theo cơ chế, không đếm mọi data packet giống filter. Không reset để đo trong bài inventory; ghi T1/T2 cùng object nếu cần.

### Đáp án bài 14

DNAT/published traffic có thể đi forward tới container thay vì local input. Cần NAT/forwarding rules, engine backend/mappings, bridge/namespace và lớp ngoài host theo scope.

Không disable Docker firewall hoặc thêm INPUT allow/deny để thử khi chưa biết path. Container manager có source riêng, version/backend cần nhận diện.

### Đáp án bài 15

Không nạp file. Đó là một thay đổi, có thể flush/thay policy và mất đường quản trị.

Đọc unit command line/Include tree, file provenance, logs, automation owner và so semantics runtime. File tồn tại hoặc mtime mới chưa tự là nguồn active.

### Đáp án bài 16

Chưa đủ. Prefix có thể cũ, bị đặt giống hoặc chỉ là đầu ra của agent.

Kết hợp manager query/state, unit/process/version, source/deployment log và runtime structure. Owner chưa xác minh thì ghi có dấu hiệu/chưa biết.

### Đáp án bài 17

Không. Container namespace khác host, cloud/edge còn ngoài nó. Ip netns list thường là named namespaces, không chắc mọi runtime namespace.

Ghi phạm vi đã đọc và phần host/cloud/namespace khác chưa quan sát. Không tạo/attach/xóa namespace để làm inventory.

### Đáp án bài 18

Mẫu:

| Scope | Backend/view | Manager/source | Loader/evidence | Confidence/limits |
|---|---|---|---|---|
| UFW nền | nf_tables qua iptables-nft | UFW files/automation của lab | Active/raw/source/runtime | Xác minh ở host scope |
| lab_guard | Native nf_tables | Overlay source | Unit/source/log/table | Xác minh |
| Legacy | View đã đọc | Chưa thấy rules/source | Save output/exit | Không suy ngoài scope |
| Cloud/edge | Chưa đọc | Chưa biết | Chưa có | Chưa quan sát |

Không cần flush/reset, enable/disable/reload, đổi alternatives, nạp file, save persistence, restart Docker/VPN hay scan port. Chỉ quan sát và ghi source/owner.

## 18. Mẫu báo cáo quy tắc và công cụ quản lý

~~~text
Mục tiêu:
  Câu hỏi inventory:
  Host/VM/container:
  User/quyền:
  Network namespace:
  Family/interface/path:
  Thời điểm bắt đầu/kết thúc:

Công cụ:
  Binary và version:
  Iptables backend:
  Ip6tables backend:
  Alternatives/symlinks:
  Tool vắng hoặc lỗi đọc:

Manager:
  UFW status/reports:
  Firewalld state/zones/policies nếu có:
  Runtime/permanent differences:
  Units active/enabled/oneshot:
  Source automation/owner:

Kernel runtime:
  Nf_tables tables/families:
  Base chain hooks/priorities/policies:
  Regular chain references:
  Sets/maps/timeouts liên quan:
  Iptables view/backend:
  Legacy view:
  IPv6:
  Counter/handle và timestamp:
  Warning/error đã giữ:

Ownership:
  Nhóm rules:
  Manager:
  Backend:
  Persistent source:
  Loader/plugin/agent:
  Evidence:
  Owner xác nhận:
  Confidence:
  Scope chưa biết:

Lớp khác:
  Container/VM/VPN:
  Forward/NAT/bridge:
  Namespace khác:
  Cloud/hypervisor/edge:
  Listener/app:
  Những phần chưa quan sát:

Kết luận:
  Rules đã thấy và source:
  Không thấy trong view nào:
  Điều chưa thể kết luận:
  Dữ liệu cần thêm:
  Nguồn cần nhận thay đổi tương lai:
  Không thay rules/counter/persistence/backend:
~~~

Kiểm kê firewall có giá trị khi mô tả được rules đang hiệu lực trong scope nào và ai sở hữu nguồn tạo chúng. Giữ sự khác nhau giữa frontend, backend, runtime và persistence giúp thay đổi sau đó đi đúng công cụ và đúng người quản lý.
