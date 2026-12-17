# Tạo lại hai máy ảo từ cùng cấu hình rồi đối chiếu tài khoản, mạng, DNS và dịch vụ sau khi khởi động lại

## Mục tiêu và phạm vi

Trong vận hành Linux, một bản cấu hình có giá trị khi có thể dựng lại máy mới và thu được trạng thái mong muốn, không cần nhớ những lệnh đã gõ trên máy cũ. Bài thực hành này dùng Ubuntu 24.04 LTS và cloud-init qua Multipass để kiểm tra điều đó.

Sau bài học, bạn có thể:

- Dựng hai máy ảo độc lập từ một đầu vào cấu hình.
- Phân biệt cấu hình phải giống nhau với danh tính máy bắt buộc khác nhau.
- Thu bằng chứng về tài khoản, DHCP, tuyến mặc định, DNS và dịch vụ.
- Chứng minh máy đã thực sự reboot, rồi kiểm tra trạng thái còn đúng sau reboot.
- Xóa đúng hai máy lab, dựng lại từ cấu hình và đối chiếu với lần dựng trước.

Đây là một ví dụ xuyên suốt về khả năng tái tạo và độ bền cấu hình. Không thực hiện nâng cấp bản LTS, đổi nhân Linux, cấu hình bridge hay triển khai dịch vụ công khai trong bài này.

## 1. Xác định đúng điều cần tái tạo

Có ba phép kiểm tra khác nhau:

| Phép kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Hai máy cùng thế hệ | Cùng cấu hình có tạo ra cùng tài khoản và cùng chức năng không? |
| Trước và sau reboot | Trạng thái có được lưu bền, dịch vụ có tự khởi động không? |
| Trước và sau dựng lại | Máy mới có đạt yêu cầu mà không dựa vào những chỉnh sửa thủ công trên máy cũ không? |

Đừng lấy việc khôi phục snapshot làm bằng chứng dựng lại từ mã cấu hình. Snapshot có thể giữ cả thay đổi thủ công, lỗi cấu hình và danh tính của máy nguồn.

### Những gì phải giống và những gì không nên giống

| Thành phần | Kỳ vọng |
|---|---|
| Ubuntu | Cùng bản phát hành 24.04; ghi lại phiên bản image và gói thực tế |
| Tài khoản lab | `labops`, UID 1500, home `/home/labops`, shell Bash, nhóm chính `labops`, khóa mật khẩu |
| Quyền labops | Không thuộc nhóm quản trị, không có quy tắc sudo được cấp trong cấu hình |
| Mạng | Một NIC dữ liệu, DHCPv4 trên mạng mặc định của Multipass, có IPv4 và tuyến mặc định |
| DNS | Nhận DNS từ hạ tầng DHCP của lab, có máy chủ DNS hiệu lực và phân giải được tên kiểm thử |
| Dịch vụ | `repro-web.service` được enable, active và trả đúng nội dung HTTP |
| Nội dung do bài quản lý | File trang kiểm tra và file unit có cùng SHA-256 |
| Hostname | Theo tên instance: `repro-a` hoặc `repro-b`, không ép giống nhau |
| IP và MAC | Không được trùng giữa hai máy đang cùng chạy trên một mạng; IP có thể đổi khi dựng lại |
| machine-id, SSH host key | Khác giữa hai máy; machine-id giữ nguyên qua reboot của cùng một máy |
| boot_id | Thay đổi sau mỗi lần khởi động của cùng một máy |

UID của tài khoản ứng dụng có thể cần cố định để quản lý quyền file. Ngược lại, không chép `/etc/machine-id` hay private SSH host key vào cấu hình dùng chung.

Cloud-init phân biệt lần boot đầu và các lần boot sau dựa trên trạng thái instance; không phải mọi module đều chạy lại mỗi lần reboot. Vì vậy cần kiểm tra dịch vụ tự khởi động bằng systemd, không dựa vào việc lệnh khởi tạo được chạy lại. [Cloud-init: First boot determination](https://docs.cloud-init.io/en/latest/explanation/first_boot.html).

## 2. Chuẩn bị môi trường lab an toàn

Các lệnh trên **máy chủ chạy VM (host)** dưới đây dùng Bash trên Ubuntu. Không dán nguyên cú pháp heredoc, vòng lặp hoặc hàm Bash vào PowerShell. Các lệnh đặt sau `multipass exec ... --` chạy bên trong máy khách Ubuntu.

Điều kiện thực hành:

- Multipass đã cài và hoạt động, host có hỗ trợ ảo hóa.
- Có tối thiểu khoảng 4 GiB RAM khả dụng và 16 GiB dung lượng cho hai đĩa VM, ngoài nhu cầu của host.
- Hai instance dùng cùng mạng mặc định, có DHCP, DNS và đường ra kho APT. Nếu môi trường có nhiều zone/mạng, chọn cùng zone/mạng khi dựng cả hai và ghi lựa chọn đó vào hồ sơ.
- Không dùng bridge vào mạng sản xuất. Không gắn thư mục chứa dữ liệu thật vào VM.
- `repro-a` và `repro-b` là tên dành riêng cho bài này, không trùng máy đang có việc khác.
- Tên DNS kiểm thử là `ubuntu.com`. Đây là truy vấn ra ngoài; với lab không có Internet, phải thay bằng một tên có thật trong DNS nội bộ được cho phép, rồi giữ nguyên lựa chọn ở mọi lần kiểm tra.

Kiểm tra trên host:

~~~bash
multipass version
multipass list
multipass find
multipass help launch
multipass help delete
~~~

Nếu đã có máy tên `repro-a` hoặc `repro-b` mà không chắc là máy lab bỏ được, dừng lại và chọn một cặp tên khác trong toàn bộ quy trình. Không xóa máy chỉ để giải quyết lỗi trùng tên.

Bài chọn `24.04` thay vì alias `lts` để không vô tình chuyển bản Ubuntu khi alias mặc định thay đổi. Alias bản phát hành vẫn có thể trỏ tới image được cập nhật theo thời gian. `package_update` và kho APT cũng là nguồn đầu vào thay đổi. Thực hành này kiểm tra **tái tạo cấu hình và hành vi**, không tuyên bố hai ổ đĩa giống từng byte.

Tạo một thư mục riêng trên host:

~~~bash
mkdir -p linux-repro-lab/evidence
cd linux-repro-lab
multipass version > evidence/host-version.txt
~~~

Hồ sơ cần giữ gồm cloud-config, checksum đầu vào, thông tin image, báo cáo trước/sau reboot và kết quả đối chiếu. Không thu `/etc/shadow`, private key hay mật khẩu vào hồ sơ.

## 3. Một cấu hình dùng chung cho cả hai máy

Tạo file `lab-cloud-init.yaml` trên host với nội dung sau:

~~~yaml
#cloud-config
package_update: true
packages:
  - python3
  - curl

groups:
  - labops

users:
  - default
  - name: labops
    uid: 1500
    primary_group: labops
    groups: []
    homedir: /home/labops
    shell: /bin/bash
    lock_passwd: true
    sudo: null

write_files:
  - path: /var/lib/repro-lab/index.html
    owner: root:root
    permissions: '0644'
    content: |
      repro-lab:v1

  - path: /etc/systemd/system/repro-web.service
    owner: root:root
    permissions: '0644'
    content: |
      [Unit]
      Description=Reproducibility lab HTTP probe
      After=network.target

      [Service]
      Type=exec
      User=labops
      Group=labops
      WorkingDirectory=/var/lib/repro-lab
      ExecStart=/usr/bin/python3 -m http.server 8080 --bind 127.0.0.1
      Restart=on-failure
      NoNewPrivileges=yes
      ProtectSystem=strict
      ProtectHome=yes
      PrivateTmp=yes

      [Install]
      WantedBy=multi-user.target

runcmd:
  - [systemctl, daemon-reload]
  - [systemctl, enable, --now, repro-web.service]
~~~

Các lựa chọn quan trọng:

- `default` giữ tài khoản mặc định phục vụ truy cập do Multipass quản lý. `labops` là tài khoản cần kiểm chứng, không phải tài khoản quản trị. Cloud-init hỗ trợ khai báo người dùng, nhóm và khóa đăng nhập bằng mật khẩu; `sudo: null` không cấp quy tắc sudo cho người dùng này. [Cloud-init: Configure users and groups](https://docs.cloud-init.io/en/latest/reference/yaml_examples/user_groups.html).
- File nội dung thuộc `root` để tài khoản chạy dịch vụ chỉ cần đọc. `write_files` cho phép chỉ định đường dẫn, chủ sở hữu và quyền file. [Cloud-init: Writing out arbitrary files](https://docs.cloud-init.io/en/latest/reference/yaml_examples/write_files.html).
- Lệnh `runcmd` hoàn tất bước khởi tạo; với module này, tần suất là một lần cho mỗi instance. Không đặt `cloud-init status --wait` vào chính `runcmd` vì sẽ chờ công việc đang chạy là chính nó. [Cloud-init: Runcmd](https://docs.cloud-init.io/en/latest/reference/modules.html#runcmd).
- Dịch vụ chỉ lắng nghe ở `127.0.0.1:8080` trong từng VM. Đây là HTTP server phục vụ lab, không phải thiết kế web server sản xuất. Host không truy cập dịch vụ bằng IP của VM.
- `After=network.target` chỉ quy định thứ tự; nó không chứng minh Internet hay DNS đã sẵn sàng. Probe HTTP ở đây không phụ thuộc Internet. `Type=exec` giúp phát hiện lỗi thực thi tiến trình tốt hơn việc chỉ xác nhận fork. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

### Mạng và DNS nằm ở lớp nào?

Cloud-config trên **không** đặt IP tĩnh hay ghi đè Netplan. Đầu vào hạ tầng của ví dụ là mạng mặc định Multipass, một NIC dùng DHCP. Multipass/cloud-init tạo cấu hình mạng thích hợp cho từng instance.

Vì vậy, “cùng cấu hình” ở đây là cùng bộ:

~~~text
Ubuntu 24.04 + cùng tài nguyên VM + cùng mạng Multipass
+ cùng lab-cloud-init.yaml + cùng tiêu chí kiểm chứng
~~~

Không đưa cùng địa chỉ IP, MAC hoặc một bản Netplan chứa MAC của máy A sang máy B. Khi kiểm tra Netplan, đối chiếu **ý nghĩa chính sách DHCP/DNS**, không yêu cầu toàn bộ file phải giống từng ký tự. Netplan mô tả DHCP và nameserver bằng các khóa cấu hình tương ứng; `netplan get` cho xem cấu hình khai báo đã hợp nhất, không thay thế việc xem IP, route và DNS đang chạy. [Netplan: YAML configuration](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

## 4. Dựng cặp máy thế hệ thứ nhất

Ghi dấu đầu vào, sau đó tạo hai máy độc lập:

~~~bash
sha256sum lab-cloud-init.yaml > evidence/input.sha256

multipass launch 24.04 --name repro-a --cpus 2 --memory 2G --disk 8G --cloud-init lab-cloud-init.yaml
multipass launch 24.04 --name repro-b --cpus 2 --memory 2G --disk 8G --cloud-init lab-cloud-init.yaml

multipass list
~~~

`launch` hỗ trợ chọn image, tài nguyên, tên máy và file `--cloud-init` cho khởi tạo lần đầu. Nếu launch timeout, VM có thể vẫn tiếp tục khởi động; kiểm tra `multipass list` và trạng thái cloud-init trước khi quyết định chạy lại. [Multipass: launch](https://canonical.com/multipass/docs/latest/reference/command-line-interface/launch/).

Không tiếp tục nếu một lệnh launch thất bại. Cũng không xem trạng thái `Running` là bằng chứng mọi package và dịch vụ đã cấu hình xong.

## 5. Thu bằng chứng theo cùng một cách

Tạo file `collect.sh` trên host. Script có hai đầu vào: tên VM và nhãn lần đo. Nó tạo:

- `*.cloud-init.txt`: kết quả chờ khởi tạo.
- `*.info.txt`: thông tin VM/image từ Multipass.
- `*.observed.txt`: dữ liệu thực tế, bao gồm các trường hợp lệ có thể khác nhau.
- `*.contract.txt`: một tập điều kiện ổn định để so sánh bằng `diff`.

Script không sửa mạng hoặc tự sửa lỗi dịch vụ. Nếu điều kiện bắt buộc sai, nó dừng với mã lỗi thay vì tạo báo cáo PASS giả.

~~~bash
#!/usr/bin/env bash
set -euo pipefail

vm=$1
tag=$2
case "$vm" in
  repro-a|repro-b) ;;
  *) echo "Ten VM khong thuoc cap lab" >&2; exit 2 ;;
esac
case "$tag" in
  g1-pre|g1-post|g2-pre|g2-post) ;;
  *) echo "Nhan lan do khong hop le" >&2; exit 2 ;;
esac

dir="evidence/$tag"
mkdir -p "$dir"

multipass exec "$vm" -- sudo timeout 300 cloud-init status --wait   > "$dir/$vm.cloud-init.txt" 2>&1
multipass info "$vm" > "$dir/$vm.info.txt"

multipass exec "$vm" -- sudo bash -s > "$dir/$vm.observed.txt" <<'GUEST'
set -eu
export LC_ALL=C
printf 'hostname=%s\n' "$(hostname)"
printf 'machine_id=%s\n' "$(cat /etc/machine-id)"
printf 'boot_id=%s\n' "$(cat /proc/sys/kernel/random/boot_id)"
echo '--- OS and packages ---'
cat /etc/os-release
uname -r
dpkg-query -W python3 curl cloud-init netplan.io
echo '--- Account without password hash ---'
getent passwd labops
id labops
passwd -S labops
echo '--- Interface, MAC, IPv4, route ---'
ip -br link
ip -br -4 address
ip -4 route
echo '--- Declarative network configuration ---'
netplan get
echo '--- Effective DNS configuration ---'
resolvectl status
echo '--- SSH public host-key fingerprint ---'
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
echo '--- Managed file permissions ---'
stat -c '%U:%G %a %n'   /etc/systemd/system/repro-web.service   /var/lib/repro-lab/index.html
echo '--- Listening sockets ---'
ss -ltnp
GUEST

multipass exec "$vm" -- sudo bash -s > "$dir/$vm.contract.txt" <<'GUEST'
set -euo pipefail
export LC_ALL=C

. /etc/os-release
test "$VERSION_ID" = "24.04"
printf 'os.release=%s\n' "$VERSION_ID"

test "$(id -u labops)" = 1500
test "$(id -gn labops)" = labops
test "$(id -nG labops)" = labops
getent passwd labops |
  awk -F: '{printf "account=%s:%s:%s:%s\n", $1, $3, $6, $7}'
test "$(getent passwd labops | cut -d: -f6)" = /home/labops
test "$(getent passwd labops | cut -d: -f7)" = /bin/bash
test -d /home/labops
test "$(stat -c %U /home/labops)" = labops
test "$(passwd -S labops | awk '{print $2}')" = L
echo 'account.groups=labops'
echo 'account.password=locked'

ip -o -4 address show scope global | grep -q .
ip -4 route show default | grep -q .
echo 'network.ipv4=present'
echo 'network.default_route=present'

resolvectl query -4 ubuntu.com >/dev/null
getent ahostsv4 ubuntu.com >/dev/null
echo 'dns.query=ok'

systemctl is-enabled --quiet repro-web.service
systemctl is-active --quiet repro-web.service
echo 'service.enabled=yes'
echo 'service.active=yes'

body=$(curl --noproxy '*' --fail --silent --show-error   --max-time 2 --retry 15 --retry-delay 1   --retry-max-time 30 --retry-connrefused http://127.0.0.1:8080/)
test "$body" = 'repro-lab:v1'
echo 'http.body=repro-lab:v1'

sha256sum /etc/systemd/system/repro-web.service   /var/lib/repro-lab/index.html
GUEST

printf 'Collected %s at %s\n' "$vm" "$tag"
~~~

Cho phép chạy và thu trạng thái trước reboot:

~~~bash
chmod 700 collect.sh
./collect.sh repro-a g1-pre
./collect.sh repro-b g1-pre
~~~

`cloud-init status --wait` là điểm chờ cho việc khởi tạo, không phải kiểm thử sức khỏe của ứng dụng. Thời hạn 300 giây trong bài chỉ là giới hạn chờ của lab. Mã thoát khác 0, kể cả cảnh báo được cloud-init báo bằng mã 2 trên các phiên bản có cơ chế này, phải được đọc và xử lý trước khi tiếp tục. Không thêm `|| true` để bỏ qua. [Cloud-init: Wait for cloud-init](https://docs.cloud-init.io/en/latest/howto/wait_for_cloud_init.html).

### Giới hạn của báo cáo contract

`contract.txt` chỉ tự động kiểm tra **một phần** yêu cầu. Trước khi chấp nhận baseline, cần đọc `observed.txt` của cả hai máy:

1. `netplan get`: đúng một NIC dữ liệu, `dhcp4: true`; không có địa chỉ tĩnh dùng chung hoặc DNS ghi đè ngoài dự kiến.
2. `ip -br link` và `ip -br -4 address`: MAC/IP giữa hai VM không trùng; không so sánh địa chỉ loopback.
3. `ip -4 route`: tuyến mặc định đi qua NIC và gateway của mạng lab.
4. `resolvectl status`: DNS hiệu lực thuộc hạ tầng lab được tin cậy, gắn với đường phân giải phù hợp. Có thể là DNS proxy của mạng ảo, không nhất thiết là IP DNS công cộng.
5. `stat`: hai file được quản lý thuộc `root:root` và mode `644`. `ss` chỉ thấy dịch vụ web lab lắng nghe ở `127.0.0.1:8080`, không ở `0.0.0.0:8080`.
6. Kiểm tra quyền sudo thực tế bằng `multipass exec repro-a -- sudo -l -U labops` và tương tự cho `repro-b`. Kết quả phải không cho phép labops chạy lệnh bằng sudo. Lệnh có thể trả mã khác 0 khi người dùng không có quyền; ở bước này đó là kết quả cần đọc, không phải lý do cấp thêm quyền.

Hai máy cùng trả lời DNS thành công nhưng cùng dùng nhầm DNS cũng không đạt yêu cầu. Hai contract giống nhau nhưng cùng sai so với thiết kế cũng không đạt.

`resolvectl status` cho biết cấu hình DNS hiệu lực toàn cục và theo link; `resolvectl query` kiểm tra phân giải qua systemd-resolved. `getent` kiểm tra thêm đường tra cứu tên theo NSS mà ứng dụng thường sử dụng. Chúng không yêu cầu tập địa chỉ của `ubuntu.com` phải giữ nguyên vì kết quả DNS có thể thay đổi hợp lệ. [resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

## 6. Reboot rồi so sánh, không khởi động dịch vụ bằng tay

Sau khi baseline đạt yêu cầu, xác nhận hai VM đang `Running` rồi reboot:

~~~bash
multipass list
multipass restart repro-a repro-b

./collect.sh repro-a g1-post
./collect.sh repro-b g1-post
~~~

Với instance đang chạy, `multipass restart` thực hiện reboot; nếu máy đang dừng thì nó chỉ khởi động máy. Bởi vậy cần bằng chứng boot_id bên cạnh việc lệnh restart trả thành công. [Multipass: restart](https://canonical.com/multipass/docs/latest/reference/command-line-interface/restart/).

Đối chiếu contract:

~~~bash
diff -u evidence/g1-pre/repro-a.contract.txt evidence/g1-post/repro-a.contract.txt
diff -u evidence/g1-pre/repro-b.contract.txt evidence/g1-post/repro-b.contract.txt
diff -u evidence/g1-post/repro-a.contract.txt evidence/g1-post/repro-b.contract.txt
~~~

Không có dòng khác biệt là kết quả mong đợi; `diff` trả 0 khi hai file giống nhau, 1 khi khác, lớn hơn 1 khi gặp lỗi. Phải phân biệt khác biệt nội dung với lỗi đọc file.

Kiểm tra danh tính trong một subshell Bash trên host. Dấu ngoặc tròn giữ chế độ dừng khi lỗi trong riêng khối này:

~~~bash
(
set -euo pipefail
field() {
  result=$(sed -n "s/^$1=//p" "$2")
  test -n "$result" || return 1
  printf '%s\n' "$result"
}

for vm in repro-a repro-b; do
  pre="evidence/g1-pre/$vm.observed.txt"
  post="evidence/g1-post/$vm.observed.txt"

  pre_boot=$(field boot_id "$pre")
  post_boot=$(field boot_id "$post")
  pre_machine=$(field machine_id "$pre")
  post_machine=$(field machine_id "$post")
  test "$pre_boot" != "$post_boot"
  test "$pre_machine" = "$post_machine"
  echo "$vm: boot_id changed, machine_id preserved"
done

machine_a=$(field machine_id evidence/g1-post/repro-a.observed.txt)
machine_b=$(field machine_id evidence/g1-post/repro-b.observed.txt)
test "$machine_a" != "$machine_b"
echo 'Identity checks passed'
)
~~~

Khối kiểm tra phải trả mã 0 và in dòng cuối. Thiếu trường dữ liệu hoặc sai điều kiện sẽ dừng khối, không in kết luận thành công. Đọc thêm fingerprint SSH host key trong hai báo cáo: khác giữa A/B, giữ nguyên trước/sau reboot của từng VM.

Ở bước sau reboot, không chạy `systemctl start` hoặc `enable` để giúp bài kiểm tra qua. Làm như vậy sẽ che lỗi không tự khởi động. Khi lỗi xảy ra, thu log trước, sửa nguồn cấu hình, rồi dựng lại để chứng minh bản sửa có tác dụng.

## 7. Dựng lại đúng cặp máy từ đầu vào đã giữ nguyên

Phần này mới kiểm chứng rằng máy mới không cần những thay đổi thủ công của thế hệ cũ.

**Cảnh báo mất dữ liệu:** thao tác xóa dưới đây chỉ dành cho hai VM lab bỏ được. Kiểm tra lại `multipass list` và hồ sơ đã lưu trên host. Không dùng `--all` và không chạy `multipass purge` toàn cục vì có thể xóa những máy đã đánh dấu xóa của công việc khác.

Giữ nguyên `lab-cloud-init.yaml` và xác nhận checksum:

~~~bash
sha256sum -c evidence/input.sha256
multipass list
multipass stop repro-a repro-b
~~~

Chọn **một** cách xóa theo `multipass help delete` trên máy bạn:

- Nếu help có `--purge`: chạy `multipass delete --purge repro-a repro-b` để xóa vĩnh viễn đúng hai máy.
- Nếu phiên bản đang dùng mô tả `delete` là xóa vĩnh viễn và không có `--purge`: chạy `multipass delete repro-a repro-b`, rồi xác nhận đúng hai tên khi được hỏi.
- Nếu help không khớp hai trường hợp trên, dừng bước phá hủy và tra tài liệu đúng phiên bản; không thử thêm cờ xóa rộng hơn.

Sự khác nhau này là thay đổi CLI theo phiên bản, không phải một phần cần “sửa” trong cloud-config. Tài liệu Multipass 1.16.1 có mô hình delete/purge, còn tài liệu nhánh mới mô tả delete vĩnh viễn. [Multipass 1.16.1: delete](https://github.com/canonical/multipass/blob/v1.16.1/docs/reference/command-line-interface/delete.md), [Multipass: delete](https://canonical.com/multipass/docs/latest/reference/command-line-interface/delete/).

Khi chắc chắn cả hai tên đã được giải phóng, tạo lại từ cùng đầu vào, không restore snapshot:

~~~bash
multipass launch 24.04 --name repro-a --cpus 2 --memory 2G --disk 8G --cloud-init lab-cloud-init.yaml
multipass launch 24.04 --name repro-b --cpus 2 --memory 2G --disk 8G --cloud-init lab-cloud-init.yaml

./collect.sh repro-a g2-pre
./collect.sh repro-b g2-pre

multipass restart repro-a repro-b
./collect.sh repro-a g2-post
./collect.sh repro-b g2-post
~~~

Lặp lại đối chiếu baseline thủ công ở mục 5 và kiểm tra boot_id/machine-id ở mục 6 với nhãn `g2`. Sau đó so sánh:

~~~bash
diff -u evidence/g2-pre/repro-a.contract.txt evidence/g2-post/repro-a.contract.txt
diff -u evidence/g2-pre/repro-b.contract.txt evidence/g2-post/repro-b.contract.txt
diff -u evidence/g2-post/repro-a.contract.txt evidence/g2-post/repro-b.contract.txt

diff -u evidence/g1-post/repro-a.contract.txt evidence/g2-post/repro-a.contract.txt
diff -u evidence/g1-post/repro-b.contract.txt evidence/g2-post/repro-b.contract.txt
~~~

Cùng tên `repro-a` nhưng ở thế hệ mới là một máy khác. machine-id và SSH host key phải khác thế hệ cũ; IP có thể được cấp lại giống cũ nên riêng IP không chứng minh đã dựng lại. Kiểm tra thêm phiên bản image/gói trong `info.txt` và `observed.txt` để giải thích những khác biệt ngoài phạm vi hai file được quản lý.

Nếu cần tái tạo chặt hơn cho môi trường thật, cần giữ image bất biến theo định danh/checksum, nguồn gói và phiên bản đã duyệt, phiên bản công cụ, cấu hình hạ tầng mạng và bí mật qua hệ thống cấp phát riêng. Không đóng băng cập nhật bảo mật vô thời hạn chỉ để làm kết quả diff đẹp.

## 8. Đọc sai khác theo nguyên nhân

| Hiện tượng | Cách hiểu và bước kiểm tra |
|---|---|
| Contract A/B khác ở UID, home hoặc shell | Kiểm tra cloud-init và việc file đầu vào có bị sửa giữa hai lần launch không; không đổi UID tay để che khác biệt |
| Dịch vụ chạy trước reboot nhưng inactive sau reboot | Kiểm tra enable, unit, dependency và journal của lần boot hiện tại |
| Enabled nhưng curl thất bại | Enable chỉ là chính sách khởi động; xem tiến trình, socket, quyền file và log ứng dụng |
| Có IPv4 nhưng không có tuyến mặc định | Kiểm tra lease DHCP, NIC, route và mạng ảo; chưa có cơ sở kết luận lỗi DNS |
| Có route nhưng truy vấn DNS lỗi | Xem DNS theo link, khả năng đi tới DNS, DNS proxy/VPN của host và chính sách mạng |
| resolvectl thành công nhưng getent lỗi | Kiểm tra đường NSS trong `/etc/nsswitch.conf`, tránh sửa resolver ngẫu nhiên |
| DNS upstream khác sau reboot | Có thể do DHCP/VPN thay đổi; kiểm tra có còn thuộc chính sách lab không, không tự bỏ qua |
| IP khác nhưng contract không đổi | Có thể bình thường với DHCP, miễn địa chỉ hợp lệ và không trùng |
| machine-id A/B giống nhau | Không đạt; kiểm tra có sao chép đĩa hoặc restore máy đã cá nhân hóa không |
| boot_id không đổi sau “restart” | Chưa chứng minh reboot; kiểm tra đúng VM, đúng báo cáo và trạng thái ban đầu |
| Image/gói khác giữa g1 và g2 | Đầu vào ngoài cloud-config đã thay đổi; ghi rõ giới hạn thay vì tuyên bố tái tạo tuyệt đối |

Lệnh chẩn đoán chỉ đọc, ví dụ cho máy A:

~~~bash
multipass exec repro-a -- sudo cloud-init status --long
multipass exec repro-a -- sudo journalctl -b -u cloud-final.service --no-pager
multipass exec repro-a -- sudo tail -n 100 /var/log/cloud-init-output.log
multipass exec repro-a -- sudo systemctl status repro-web.service --no-pager
multipass exec repro-a -- sudo journalctl -b -u repro-web.service --no-pager
multipass exec repro-a -- sudo netplan get
multipass exec repro-a -- ip -4 route
multipass exec repro-a -- resolvectl status
~~~

Không xóa cache cloud-init hoặc chạy lại toàn bộ cloud-init trên máy đang vận hành như một cách sửa nhanh. Thay đổi nguồn cấu hình rồi dựng lại lab sạch giúp xác định lỗi có thực sự được khắc phục hay không. Nếu cần chia sẻ log, rà lại địa chỉ nội bộ, tên miền và dữ liệu nhạy cảm trước khi gửi.

## 9. Kết luận thực hành và hồ sơ nghiệm thu

Chỉ kết luận đạt khi đã có đủ cả ba lớp: cùng yêu cầu giữa hai VM, giữ đúng yêu cầu qua reboot, và tái tạo được ở thế hệ máy mới.

Checklist nghiệm thu:

- [ ] Cloud-config không chứa mật khẩu hoặc private key; checksum đầu vào không đổi trong phép thử.
- [ ] Cả bốn lần dựng instance hoàn tất cloud-init, không bỏ qua lỗi.
- [ ] Tài khoản labops đúng thuộc tính và không có quyền quản trị ngoài thiết kế.
- [ ] Mỗi VM có IP/MAC hợp lệ, không xung đột; DHCP và tuyến mặc định đúng mạng lab.
- [ ] DNS hiệu lực phù hợp chính sách, cả resolvectl và getent đều phân giải thành công.
- [ ] Dịch vụ được enable, active và trả đúng `repro-lab:v1` sau reboot mà không start bằng tay.
- [ ] Các contract trước/sau reboot và giữa A/B, g1/g2 không có khác biệt ngoài dự kiến.
- [ ] boot_id đổi qua reboot, machine-id giữ nguyên qua reboot nhưng khác giữa máy và giữa thế hệ.
- [ ] Fingerprint SSH host key được đối chiếu theo cùng quy tắc danh tính.
- [ ] Báo cáo giữ riêng quan sát thô, điều kiện ổn định và giải thích sai khác hợp lệ.

Một bản ghi kết luận nên viết: “Hai máy mới từ cấu hình X đạt các điều kiện tài khoản, DHCP, DNS và dịch vụ sau reboot; những khác biệt về danh tính đã được kiểm tra; image/gói thực tế nằm trong hồ sơ.” Không viết “hai máy giống hệt nhau” khi chỉ mới thấy cùng một trang HTTP.

