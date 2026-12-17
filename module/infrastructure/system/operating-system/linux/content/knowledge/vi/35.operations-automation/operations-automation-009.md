# Tự động cài Ubuntu Server bằng autoinstall trong phòng lab

## Mục tiêu và giới hạn

Sau bài này, bạn có thể tạo cấu hình cài đặt Ubuntu Server, đóng gói dữ liệu NoCloud, cài một máy ảo từ ISO và kiểm tra hệ thống sau lần khởi động đầu tiên. Trọng tâm của chương **Tự động hóa vận hành** là biến các lựa chọn cài đặt thành đầu vào có thể xem xét, lưu phiên bản và thử lại, thay vì chỉ giảm số lần bấm chuột.

Bài thực hành dùng **Ubuntu Server 24.04 LTS, kiến trúc amd64**, với một ISO point release cụ thể do bạn lựa chọn. Không coi đây là hướng dẫn cho mọi bản phân phối Linux: autoinstall thuộc hệ sinh thái trình cài đặt Ubuntu; cấu hình này không thay thế Kickstart hay cơ chế cài đặt của bản phân phối khác. Đây cũng là **cài mới**, không phải nâng cấp một máy đang chạy sang LTS mới.

> **Cảnh báo mất dữ liệu:** cấu hình storage bên dưới cho phép trình cài đặt phân vùng lại toàn bộ đĩa được chọn. Chỉ chạy với máy ảo lab mà bạn được quyền quản lý và một tệp đĩa mới, không chứa dữ liệu cần giữ. Không thay tệp qcow2 bằng `/dev/sda`, `/dev/nvme0n1`, đĩa USB thật hay thiết bị chuyển tiếp từ host.

Các lệnh trong bài là hướng dẫn để người học chạy trong lab, không phải bằng chứng rằng một máy đã được cài thành công.

## 1. Ba thành phần, hai thời điểm

Một luồng cài đặt có thể hình dung như sau:

```text
ISO Ubuntu Server + kernel khởi động
                |
                v
Hệ live của trình cài đặt
  cloud-init đọc NoCloud seed
                |
                v
  Subiquity đọc autoinstall
  chọn đĩa, cài hệ điều hành, tạo tài khoản
                |
                v
Tắt VM -> tháo ISO và seed -> khởi động từ đĩa đã cài
                |
                v
Hệ đích: cloud-init xử lý cấu hình first boot nếu được cung cấp
```

- **Subiquity** là trình cài đặt xử lý các chỉ thị `autoinstall`.
- **cloud-init** có thể chuyển dữ liệu cấu hình cho trình cài đặt; nó không tự diễn giải các chỉ thị autoinstall.
- **NoCloud** là nguồn dữ liệu của cloud-init, không phải một dịch vụ cloud bắt buộc.

Cần phân biệt hệ live đang cài và hệ đích được cài. Chỉ thị cloud-init ở ngoài `autoinstall` tác động tới môi trường cài đặt. Nếu muốn đưa chỉ thị cloud-init cho lần boot đầu của hệ đích, vị trí tương ứng là `autoinstall.user-data`. Bài này không cần thêm cấu hình first boot, để việc kiểm tra tập trung vào quá trình cài đặt. Xem [cloud-init và autoinstall tương tác](https://canonical-subiquity.readthedocs-hosted.com/en/latest/explanation/cloudinit-autoinstall-interaction.html).

### Định dạng đầu vào đang dùng

Bài chọn cách cấp dữ liệu qua cloud-init:

```yaml
#cloud-config
autoinstall:
  version: 1
```

Trong cách này, dòng `#cloud-config` có ý nghĩa nhận diện định dạng, không nên bỏ vì tưởng chỉ là chú thích. Các lựa chọn cài đặt nằm dưới `autoinstall:`. Đừng nhầm `version: 1` của autoinstall với số phiên bản Ubuntu hoặc `version: 2` của cấu hình mạng Netplan.

Có cách khác đặt `autoinstall.yaml` trực tiếp trên phương tiện cài đặt, nhưng quy tắc đóng gói không hoàn toàn giống cloud-config. Không trộn hai cách trong cùng lần thử; khi có nhiều nguồn, thứ tự ưu tiên có thể khiến bạn sửa một tệp nhưng trình cài đặt dùng tệp khác. Bài chỉ dùng **một seed NoCloud riêng**. Xem [cách cung cấp cấu hình autoinstall](https://canonical-subiquity.readthedocs-hosted.com/en/latest/tutorial/providing-autoinstall.html).

## 2. Tình huống thực hành duy nhất

Cần dựng máy `lab-u2404-01` để học quản trị Linux, kiểm tra mạng Netplan và đăng nhập quản trị qua SSH.

| Thành phần | Giá trị của lab |
|---|---|
| Host | Ubuntu trên máy x86-64, có giao diện đồ họa và quyền dùng KVM |
| Guest | Ubuntu Server 24.04 LTS amd64 từ live-server ISO |
| Tài nguyên VM | 2 vCPU, RAM 4096 MiB |
| Đĩa đích | Tệp qcow2 mới, dung lượng logic 24 GiB |
| Serial đĩa đích | `LABAUTO001` |
| Card mạng | Virtio, MAC `52:54:00:12:34:56`, DHCP IPv4 |
| Kết nối | QEMU user-mode networking, không bridge vào LAN |
| Tài khoản | `labadmin`, mật khẩu riêng cho console và sudo |
| SSH | Khóa công khai riêng của lab; không cho đăng nhập bằng mật khẩu |
| Kết thúc cài | Tắt VM, sau đó boot lại không mang phương tiện cài |

Host cần đủ RAM và dung lượng trống thực tế. Tệp qcow2 có thể tăng kích thước khi guest ghi dữ liệu; 24 GiB là dung lượng đĩa mà guest nhìn thấy, không phải cam kết rằng host chỉ tốn vài MB.

Seed cục bộ giúp việc **đọc cấu hình** không phụ thuộc máy chủ HTTP. Tuy nhiên, lab vẫn giả định guest truy cập được DNS và kho gói Ubuntu qua mạng của host để cài gói và cập nhật bảo mật. Không suy ra rằng có seed ISO là toàn bộ quá trình cài đặt sẽ hoạt động offline.

## 3. Chuẩn bị trên host

Các khối `bash` trong phần này chạy trên **host Ubuntu**, không phải trong PowerShell hay trong guest. Thực hiện từng khối và dừng nếu có lỗi. Giữ terminal này để các biến `LAB_DIR` và `ISO` còn hiệu lực.

### 3.1. Công cụ, ISO và thư mục riêng

```bash
sudo apt update
sudo apt install qemu-system-x86 qemu-utils cloud-image-utils openssl openssh-client

test -r /dev/kvm && test -w /dev/kvm
```

Nếu kiểm tra KVM thất bại, xử lý quyền KVM hoặc cấu hình ảo hóa của host trước. Không dùng `sudo qemu-system-x86_64` như một cách né lỗi quyền, và không cấp quyền ghi rộng cho `/dev/kvm`.

Tải ISO **Ubuntu Server live-server amd64 thuộc nhánh 24.04 LTS** từ [trang phát hành Ubuntu 24.04](https://releases.ubuntu.com/24.04/). Xác minh chữ ký của tệp checksum và đối chiếu SHA-256 của ISO theo [hướng dẫn xác minh bản tải Ubuntu](https://ubuntu.com/tutorials/how-to-verify-ubuntu). Chỉ so sánh với một checksum lấy từ cùng nguồn không tin cậy chưa chứng minh được nguồn gốc ISO.

Tạo thư mục mới và sửa biến `ISO` thành **đúng tên tệp đã tải**. `X` bên dưới là chỗ phải thay, không phải ký tự wildcard:

```bash
umask 077
LAB_DIR=$(mktemp -d "$HOME/autoinstall-lab.XXXXXX")
cd "$LAB_DIR"
printf 'Thu muc lab: %s\n' "$LAB_DIR"

ISO="$HOME/Downloads/ubuntu-24.04.X-live-server-amd64.iso"
test -f "$ISO" && test -r "$ISO"
sha256sum "$ISO"
```

Ghi lại tên ISO và hash đã xác minh cùng ghi chép của lần thử. Không dùng quy tắc tự chọn “ISO mới nhất” nếu mục tiêu là giải thích vì sao hai lần cài có kết quả khác nhau.

### 3.2. Tạo thông tin đăng nhập riêng

```bash
ssh-keygen -t ed25519 -f ./lab_ed25519 -C lab-autoinstall
openssl passwd -6 > password.hash
test -s password.hash
ssh-keygen -lf ./lab_ed25519.pub
```

Ở bước tạo khóa, nên đặt passphrase. Sau đó OpenSSL hỏi mật khẩu dùng cho tài khoản `labadmin`; nhập mật khẩu lab đủ mạnh và ghi nhớ để dùng console hoặc sudo. Không truyền mật khẩu rõ vào đối số dòng lệnh. Tùy chọn `-6` tạo password hash theo SHA-512-crypt, không phải mã hóa có thể giải mã lại. Xem [openssl passwd](https://docs.openssl.org/3.0/man1/openssl-passwd/).

Ba thứ khác nhau không được lẫn:

| Tệp/dữ liệu | Được đưa vào seed? | Cách bảo vệ |
|---|---|---|
| `lab_ed25519.pub` | Có, nội dung khóa công khai | Kiểm tra đúng khóa của bạn |
| `lab_ed25519` | **Không** | Khóa riêng chỉ giữ trên host |
| `password.hash` | Nội dung hash được đưa vào YAML | Không công khai; hash yếu vẫn có thể bị đoán mật khẩu |

Không dùng lại mật khẩu hay khóa quản trị production cho bài lab.

## 4. Tạo user-data và meta-data

Trong cùng terminal host:

```bash
PASSWORD_HASH=$(cat ./password.hash)
SSH_PUBLIC_KEY=$(cat ./lab_ed25519.pub)

cat > user-data <<EOF
#cloud-config
autoinstall:
  version: 1
  refresh-installer:
    update: false
  locale: en_US.UTF-8
  keyboard:
    layout: us
  timezone: Asia/Ho_Chi_Minh
  identity:
    hostname: lab-u2404-01
    username: labadmin
    password: '$PASSWORD_HASH'
  network:
    version: 2
    ethernets:
      labnic:
        match:
          macaddress: "52:54:00:12:34:56"
        dhcp4: true
  storage:
    layout:
      name: direct
      match:
        serial: LABAUTO001
  ssh:
    install-server: true
    allow-pw: false
    authorized-keys:
      - '$SSH_PUBLIC_KEY'
  updates: security
  shutdown: poweroff
EOF

cat > meta-data <<'EOF'
instance-id: lab-u2404-01-install-001
local-hostname: lab-u2404-01
EOF

unset PASSWORD_HASH SSH_PUBLIC_KEY
chmod 600 user-data meta-data password.hash
```

Khối đầu cố ý dùng heredoc **không đặt dấu nháy quanh `EOF`** để Bash thay hai biến bằng hash và public key thật. Khối `meta-data` dùng delimiter có dấu nháy vì không cần thay biến. Đây là cấu hình cho một khóa được tạo với comment cố định trong bài, không phải bộ dựng YAML tổng quát cho mọi chuỗi nhập tùy ý.

### Đọc cấu hình theo quyết định vận hành

- `storage.layout.name: direct` dùng bố cục trực tiếp, không chọn LVM cho bài này. `match.serial` gắn quyết định phá hủy dữ liệu với đĩa lab cụ thể. Không đổi thành “largest” chỉ để cài cho qua.
- `identity.password` nhận **hash**, không nhận mật khẩu rõ. `ssh.allow-pw: false` không xóa nhu cầu có mật khẩu cho sudo.
- `shutdown: poweroff` tạo điểm dừng để bỏ phương tiện cài đặt trước khi boot hệ đích.
- `refresh-installer.update: false` giữ trình cài đặt có trong ISO cho lần thử này; không có nghĩa là guest không nhận cập nhật bảo mật. Cặp lựa chọn trên và `updates: security` là hai việc khác nhau.

Các trường này được mô tả trong [tham chiếu autoinstall](https://canonical-subiquity.readthedocs-hosted.com/en/latest/reference/autoinstall-reference.html). Bài không khai báo gói bổ sung, Snap hay hook chạy shell để giảm số biến cần chẩn đoán.

`labnic` là mã cấu hình mạng, không phải lời hứa interface sẽ có tên `labnic`. `match.macaddress` chọn đúng NIC; `dhcp4` yêu cầu cấp IPv4 bằng DHCP. Không có `set-name`, vì vậy hãy đọc tên interface thực bằng `ip -br link` sau khi cài. Xem [cấu trúc YAML Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

Trong NoCloud, `user-data` và `meta-data` là hai tên tệp cụ thể. Dữ liệu được nhận diện từ filesystem mang nhãn `CIDATA`; file seed không cần một máy chủ cloud thật. `instance-id` nhận diện phiên bản dữ liệu cho instance, không phải hostname, địa chỉ IP hay bằng chứng rằng hệ điều hành đã cài xong. Xem [NoCloud](https://docs.cloud-init.io/en/24.2/reference/datasources/nocloud.html).

### Điểm kiểm soát trước khi tạo seed

Mở `user-data` bằng trình soạn thảo trên host và tự kiểm:

1. Dòng đầu đúng `#cloud-config`; YAML dùng dấu cách, không dùng tab.
2. Hash được thay thật, không còn chuỗi `$PASSWORD_HASH`; public key không còn chuỗi `$SSH_PUBLIC_KEY`.
3. Khóa công khai là một dòng hoàn chỉnh; không có nội dung khóa riêng.
4. Serial và MAC đúng bảng tình huống.
5. Không có `interactive-sections`, nguồn dữ liệu thứ hai hoặc hook không hiểu rõ.

Kiểm tra cú pháp YAML không đủ chứng minh autoinstall hợp lệ. Canonical có công cụ pre-validation trong mã nguồn Subiquity; hãy dùng bản phù hợp với trình cài đặt trong một môi trường kiểm tra riêng và **không chạy validator bằng sudo**. Validator kiểm tra cấu trúc nhưng không chứng minh đĩa thực khớp serial, mạng hoạt động hay guest boot được. `cloud-init schema` cũng không thay thế kiểm tra đầy đủ schema autoinstall. Xem [giới hạn của autoinstall validation](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/autoinstall-validation.html).

## 5. Đóng gói và chạy cài đặt

### 5.1. Seed, đĩa rỗng và ISO chỉ đọc

```bash
cloud-localds ./seed.iso ./user-data ./meta-data
test -s ./seed.iso

test ! -e ./labdisk.qcow2
qemu-img create -f qcow2 ./labdisk.qcow2 24G
qemu-img info ./labdisk.qcow2

mkdir ./iso-mount
sudo mount -o loop,ro "$ISO" "$LAB_DIR/iso-mount"
test -r ./iso-mount/casper/vmlinuz
test -r ./iso-mount/casper/initrd
```

Chỉ tiếp tục khi từng bước thành công. Đặc biệt, nếu `test ! -e ./labdisk.qcow2` thất bại thì **dừng**, không chạy tiếp lệnh tạo đĩa trên một tệp cũ. Thư mục mới tạo bằng `mktemp` giúp tách biệt các lần thử.

Seed chứa bản sao cấu hình tại thời điểm gọi `cloud-localds`. Nếu sửa `user-data` sau đó, phải tạo lại seed khi VM đã tắt; chỉ sửa YAML trên host không cập nhật ISO đã tạo. Quy trình cấp cấu hình bằng một volume riêng được Canonical minh họa trong [autoinstall quick start](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/autoinstall-quickstart.html#using-another-volume-to-provide-the-autoinstall-configuration).

### 5.2. Cài đúng VM, không đụng đĩa host

Kiểm tra lại `pwd`, đường dẫn ISO và kết quả `qemu-img info`. Sau đó chạy QEMU bằng tài khoản thường:

```bash
qemu-system-x86_64 \
  -enable-kvm \
  -m 4096 -smp 2 \
  -drive "file=$LAB_DIR/labdisk.qcow2,format=qcow2,if=none,id=labos" \
  -device virtio-blk-pci,drive=labos,serial=LABAUTO001 \
  -drive "file=$LAB_DIR/seed.iso,format=raw,if=virtio,readonly=on" \
  -cdrom "$ISO" \
  -kernel "$LAB_DIR/iso-mount/casper/vmlinuz" \
  -initrd "$LAB_DIR/iso-mount/casper/initrd" \
  -append 'autoinstall' \
  -netdev user,id=labnet \
  -device virtio-net-pci,netdev=labnet,mac=52:54:00:12:34:56
```

Lệnh boot trực tiếp kernel và initrd **lấy từ cùng ISO đang gắn**, tránh phải sửa GRUB thủ công ở mỗi lần cài. Không cần `ds=...` trỏ HTTP vì NoCloud nhận seed volume cục bộ. Tham số kernel `autoinstall` bỏ bước hỏi xác nhận trước khi thay đổi đĩa. Vì vậy, việc kiểm tra mục tiêu phải hoàn tất **trước khi chạy lệnh**, không chờ đến lúc trình cài đặt hỏi lại.

QEMU chỉ được cấp tệp đĩa lab, seed chỉ đọc và ISO; không có block device vật lý hay thư mục chia sẻ của host trong lệnh này. Đĩa seed có thể xuất hiện như một block device trong guest, nhưng storage chỉ chọn serial `LABAUTO001`, không chọn đĩa theo thứ tự xuất hiện.

Theo dõi cửa sổ console. Không coi “đã qua màn hình chọn ngôn ngữ” là hoàn tất. Kết quả mong đợi là tiến trình cài đặt hoàn tất và VM tự tắt. Nếu lỗi, giữ VM và log để chẩn đoán trước khi thử lại.

Khi QEMU đã thoát và không còn dùng ISO mount:

```bash
sudo umount "$LAB_DIR/iso-mount"
```

Không force-unmount khi VM vẫn đang đọc phương tiện.

## 6. Boot hệ đã cài và nghiệm thu

Khởi động lại **cùng tệp qcow2**, giữ serial và MAC, nhưng không gắn seed, ISO, kernel cài đặt hoặc tham số `autoinstall`:

```bash
qemu-system-x86_64 \
  -enable-kvm \
  -m 4096 -smp 2 \
  -drive "file=$LAB_DIR/labdisk.qcow2,format=qcow2,if=none,id=labos" \
  -device virtio-blk-pci,drive=labos,serial=LABAUTO001 \
  -netdev user,id=labnet,hostfwd=tcp:127.0.0.1:2222-:22 \
  -device virtio-net-pci,netdev=labnet,mac=52:54:00:12:34:56
```

Port `2222` chỉ lắng nghe trên loopback host và chuyển đến SSH của guest. Không đổi thành lắng nghe trên mọi địa chỉ để “cho tiện”. User-mode networking vẫn cho guest kết nối ra ngoài; NAT không phải sự bảo đảm cô lập tuyệt đối khỏi mọi tài nguyên mạng. Các lựa chọn kernel, block device và host forwarding được giải thích trong [tài liệu QEMU](https://www.qemu.org/docs/master/system/invocation.html).

### 6.1. Kiểm tra qua console guest trước

Đăng nhập console bằng `labadmin` và mật khẩu đã dùng để tạo hash. Chạy **trong guest**:

```bash
cloud-init status --wait
hostnamectl --static
cat /etc/os-release
lsblk -o NAME,SIZE,TYPE,MOUNTPOINTS,SERIAL
findmnt /
ip -br address
ip route
sudo netplan get
timedatectl show -p Timezone
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Ghi fingerprint SSH host key từ console để đối chiếu khi kết nối SSH. Nếu cloud-init báo lỗi hoặc có cảnh báo cần xử lý, đọc chi tiết thay vì chỉ tiếp tục vì đã có dấu nhắc đăng nhập.

### 6.2. SSH từ terminal host khác

Mở terminal host khác, chuyển vào đúng đường dẫn `LAB_DIR` đã in ở đầu bài, rồi chạy:

```bash
ssh -p 2222 \
  -i ./lab_ed25519 \
  -o IdentitiesOnly=yes \
  -o UserKnownHostsFile=./known_hosts.lab \
  labadmin@127.0.0.1
```

Đối chiếu fingerprint với console trước khi chấp nhận host key. Không tắt `StrictHostKeyChecking`. Nhập passphrase khóa riêng nếu đã đặt. Trong phiên SSH, chạy `sudo -v` và dùng **mật khẩu tài khoản guest**, không phải passphrase khóa riêng.

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Đúng hệ đích | `/etc/os-release` thể hiện Ubuntu 24.04; không ở hệ live |
| Đúng danh tính | Hostname `lab-u2404-01`, đăng nhập bằng `labadmin` |
| Đúng đĩa | `lsblk` có serial `LABAUTO001`, `/` nằm trên đĩa đã cài |
| Mạng dùng được | Có IPv4 DHCP và default route; Netplan khớp MAC đã chọn |
| Đúng múi giờ | `Timezone=Asia/Ho_Chi_Minh` |
| Truy cập quản trị | SSH bằng khóa riêng của lab và `sudo -v` thành công |
| Không phụ thuộc seed | Boot được khi seed và ISO đã tháo |

Không yêu cầu tên phân vùng, địa chỉ DHCP hoặc tên interface phải giống ảnh chụp của người khác. Với bố cục direct, kiểm tra nơi gắn `/` và serial quan trọng hơn việc đoán trước mọi phân vùng phụ trợ.

## 7. Chẩn đoán theo điểm đứt của luồng

Đừng sửa đồng thời YAML, ISO, mạng và phiên bản trình cài đặt. Giữ một đầu vào chuẩn, thay một yếu tố mỗi lần và ghi kết quả.

| Hiện tượng | Kiểm tra đầu tiên | Không nên làm |
|---|---|---|
| Trở lại màn hình cài tương tác | Seed có gắn không; đúng tên hai tệp; header và nesting YAML; seed có được dựng lại sau khi sửa không | Cho rằng thêm `autoinstall` tự tạo ra cấu hình |
| Có cấu hình nhưng vẫn hỏi xác nhận | Trong shell trình cài đặt, xem `cat /proc/cmdline` có `autoinstall` không | Bỏ mọi kiểm tra đĩa để tránh câu hỏi |
| Không tìm được đĩa phù hợp | Serial trong YAML so với serial thiết bị guest | Đổi sang match mọi đĩa |
| Chờ mạng hoặc lỗi tải gói | MAC, DHCP, route, DNS và quyền truy cập kho gói | Chỉ thử ping Internet rồi kết luận DNS tốt |
| Guest chạy nhưng SSH bị từ chối | Guest có IP; OpenSSH đã cài; port forwarding và port 2222 có bị chiếm không | Mở SSH ra toàn LAN trước khi biết nguyên nhân |
| SSH báo sai host key sau khi cài lại | Xác minh guest mới qua console; xác nhận đúng lần tái tạo VM | Xóa toàn bộ known_hosts của người dùng |
| VM lại vào trình cài | Có còn ISO, seed hay lệnh boot kernel cài đặt không | Tiếp tục cài đè lên hệ vừa nghiệm thu |

Trong shell của môi trường cài đặt, các lệnh sau chỉ đọc thông tin:

```bash
cat /proc/cmdline
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,SERIAL
sudo ls -l /var/log/installer
sudo ls -l /var/crash
sudo journalctl -b --no-pager -n 100
```

Log cài đặt và cấu hình được tiêu thụ cần được xem là dữ liệu nhạy cảm. Chỉ lưu nội bộ hoặc chia sẻ sau khi đã rà mật khẩu hash, thông tin tài khoản và dữ liệu mạng. Canonical mô tả crash report của trình cài đặt tại `/var/crash` và cách điều tra trong [hướng dẫn troubleshooting](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/report-bugs.html). Không tự tải báo cáo lab lên dịch vụ ngoài khi chưa được phép.

Nếu muốn thử trình cài đặt mới để kiểm tra một lỗi, hãy tạo lần thử riêng và ghi rõ thay đổi. Không vừa chủ trương giữ nguyên ISO để so sánh vừa cập nhật Subiquity âm thầm giữa hai lần chạy.

## 8. Khả năng lặp lại, bí mật và giới hạn triển khai

**Lặp lại quy trình không đồng nghĩa chạy cài đặt lại trên máy đang dùng.** Một cấu hình cài mới có thể phá hủy dữ liệu mỗi lần được thực thi. Muốn thử lại, tắt VM, giữ log cần thiết và tạo thư mục lab mới với đĩa mới. Không chạy lại lệnh cài trên bản đĩa đã chứa dữ liệu nghiệm thu.

Để so sánh hai lần dựng, nên lưu:

- Tên và SHA-256 của ISO, phiên bản QEMU, cấu hình tài nguyên VM.
- Bản cấu hình đã loại bỏ bí mật để xem xét thay đổi.
- Serial, MAC, instance-id và thời điểm của từng lần thử.
- Kết quả nghiệm thu và lỗi đầu tiên có ý nghĩa nếu thất bại.

`refresh-installer.update: false` không đóng băng kho APT, gói bảo mật hay mọi phụ thuộc. Vì vậy, “cùng YAML” chưa đủ bảo đảm hai hệ giống nhau từng byte.

Không commit seed ISO, hash mật khẩu hoặc khóa riêng lên kho mã. Seed vẫn chứa hash ngay cả khi tệp `password.hash` trên host đã được xóa. Sau khi kết thúc lab, tắt VM bằng `sudo poweroff` trong guest; xác nhận QEMU đã thoát và ISO đã unmount trước khi dọn các tệp lab. Chỉ xóa đúng thư mục của lần thử, giữ phần bằng chứng đã được làm sạch nếu cần.

Khi chuyển khỏi lab, cần thiết kế lại việc nhận diện đĩa, quản lý bí mật, địa chỉ mạng, truy cập cứu hộ và phê duyệt phá hủy dữ liệu. Không mang nguyên serial, MAC, hostname hoặc khóa lab sang nhiều máy thật.

## 9. Tự đối chiếu sau thực hành

Không cần mở rộng sang một bài triển khai khác. Dựa trên chính VM vừa tạo, hãy trả lời:

1. Vì sao có `autoinstall` trong kernel command line nhưng thiếu seed vẫn không đủ?
2. Bạn sửa public key trong `user-data` nhưng không dựng lại `seed.iso`. VM sẽ đọc khóa nào?
3. Nếu serial bị gõ sai một ký tự, vì sao dừng cài tốt hơn việc tự chọn đĩa lớn nhất?
4. Vì sao phải boot lần hai không có kernel và ISO cài đặt?
5. Đâu là ba bằng chứng chứng minh VM đã sẵn sàng quản trị, không chỉ “cài không báo lỗi”?

**Đáp án định hướng:**

1. Tham số boot bật luồng không hỏi xác nhận; nó không cung cấp các lựa chọn cài đặt.
2. Seed vẫn chứa bản public key ở thời điểm đóng gói trước đó.
3. Không khớp mục tiêu là tín hiệu cần điều tra; tự chọn đĩa khác có thể phá hủy sai dữ liệu.
4. Để kiểm tra bootloader và hệ đã cài, đồng thời tránh lặp lại cài đặt.
5. Có thể dùng: boot từ đĩa đã cài với đúng OS/hostname, mạng và route hoạt động, SSH bằng khóa kèm sudo thành công. Cần đối chiếu thêm đúng đĩa đích.

## Kết luận

Một bài autoinstall tốt có ba phần cùng quan trọng: **đầu vào rõ ràng, mục tiêu phá hủy dữ liệu được giới hạn và kết quả có bằng chứng**. Trong lab này, seed NoCloud tách khỏi ISO, serial cố định ràng buộc đĩa cài, còn lần boot không có seed kiểm chứng rằng hệ Ubuntu Server thực sự đã sẵn sàng cho các bài quản trị tiếp theo.

