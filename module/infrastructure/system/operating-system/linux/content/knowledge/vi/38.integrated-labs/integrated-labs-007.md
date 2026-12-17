# Mở rộng lưu trữ bằng LVM và phục hồi dữ liệu từ bản sao

## Mục tiêu và giới hạn

Bài thực hành tổng hợp này nối ba việc thường bị tách rời: xác định đúng thiết bị, mở rộng dung lượng có kiểm soát và chứng minh bản sao thực sự phục hồi được. Môi trường là Ubuntu Server 24.04 LTS trong máy ảo dùng riêng cho học tập. Các lệnh cũng minh họa cách quản trị lưu trữ Linux, nhưng không phải kịch bản để dán vào máy chủ thật.

Sau bài học, bạn cần:

- Đọc được quan hệ thiết bị → PV → VG → LV → filesystem → điểm gắn.
- Tăng LV ext4 từ **1 GiB lên 3 GiB** bằng cách thêm một đĩa ảo mới.
- Phân biệt bản sao dữ liệu với bản sao metadata LVM.
- Phục hồi một tệp qua thư mục trung gian, đối chiếu nội dung và thuộc tính trước khi đưa lại vị trí sử dụng.
- Nhận ra khi nào phải dừng, thay vì dùng tùy chọn ép buộc để vượt lỗi.

> **Phạm vi an toàn:** chỉ dùng các tệp đĩa ảo mới, chứa dữ liệu tổng hợp, gắn vào VM thực hành. Không dùng đĩa vật lý passthrough, ổ USB, đĩa của máy chủ thật hoặc dữ liệu cá nhân. `pvcreate` và `mkfs.ext4` ghi cấu trúc lên thiết bị và có thể làm mất dữ liệu. Không thực hiện nếu chưa đối chiếu đúng serial, dung lượng và vai trò đĩa trong cả trình quản lý VM lẫn bên trong Ubuntu.

Đây là tài liệu hướng dẫn. Các kết quả dưới đây là **kỳ vọng để đối chiếu**, không phải log khẳng định một lần chạy đã thành công.

## 1. Hiểu đúng các lớp trước khi thay đổi

| Lớp | Vai trò trong bài | Công cụ quan sát |
|---|---|---|
| Đĩa ảo | Cung cấp thiết bị khối | `lsblk`, `blockdev` |
| PV, Physical Volume | Thiết bị được khởi tạo cho LVM | `pvs` |
| VG, Volume Group | Tập hợp dung lượng của các PV | `vgs` |
| LV, Logical Volume | Thiết bị logic cấp cho filesystem | `lvs` |
| ext4 | Quản lý thư mục, tệp và dung lượng sử dụng | `df -hT`, `resize2fs` |
| Điểm gắn | Nơi filesystem xuất hiện trong cây thư mục | `findmnt` |

Sơ đồ của **một ca thực hành duy nhất**:

```text
Trước mở rộng:
LAB_DATA_01, 2 GiB → PV → vg_lab → lv_data, 1 GiB → ext4 → /srv/lvm-lab
LAB_BACKUP_01, 4 GiB → ext4 riêng → /mnt/lvm-backup

Sau mở rộng:
LAB_DATA_01, 2 GiB ─┐
                    ├→ vg_lab → lv_data, 3 GiB → ext4 → /srv/lvm-lab
LAB_GROW_01, 2 GiB ─┘
LAB_BACKUP_01 vẫn ở ngoài vg_lab
```

Thêm PV vào VG chưa làm LV lớn hơn. Tăng LV cũng chưa tự làm ext4 sử dụng phần mới nếu không có bước mở rộng filesystem. Tài liệu Ubuntu trình bày riêng các thao tác tạo PV, VG, LV và tăng LV; ở đây ta tách bước tăng LV và tăng ext4 để nhìn rõ từng lớp. [Ubuntu: quản lý logical volume](https://ubuntu.com/server/docs/how-to/storage/manage-logical-volumes/).

LV trong bài là loại **linear thông thường**, không có mirror, RAID hay thin pool. Khi LV có extent trên hai PV, hỏng một đĩa có thể khiến filesystem không dùng được; cộng dung lượng không đồng nghĩa tăng khả năng chịu lỗi.

### Ba thứ không được nhầm

- **Bản sao tệp:** chứa dữ liệu và những thuộc tính đã lựa chọn để phục hồi.
- **Bản sao metadata LVM:** mô tả PV/VG/LV và ánh xạ extent. `vgcfgbackup` không sao lưu nội dung LV. Khôi phục metadata cũ không phải cách hoàn tác an toàn sau khi filesystem đã lớn lên. [Ubuntu manpage: vgcfgbackup](https://manpages.ubuntu.com/manpages/noble/man8/vgcfgbackup.8.html).
- **Snapshot:** có thể hỗ trợ lấy một trạng thái, nhưng snapshot phụ thuộc cùng miền lưu trữ không thay thế bản sao độc lập. Snapshot của filesystem đang có ứng dụng ghi cũng không tự bảo đảm tính nhất quán nghiệp vụ.

## 2. Đề bài và điều kiện chuẩn bị

### 2.1. Dữ kiện cố định

Một VM thực hành cần lưu thư mục `project`. Ban đầu LV chỉ được cấp 1 GiB. Bạn cần tăng lên 3 GiB, giữ nguyên tệp, sau đó mô phỏng mất một tệp và lấy lại từ bản sao trước thay đổi.

Chuẩn bị đĩa trong trình quản lý VM khi máy ảo đã tắt. Gán serial như bảng; các đĩa thực hành phải là đĩa trống mới tạo, không phải bản sao của ổ đang sử dụng.

| Vai trò | Serial phải khớp | Dung lượng chính xác | Đường dẫn ổn định dùng trong bài |
|---|---|---:|---|
| Hệ điều hành | Tách biệt với ba serial bên dưới | Tối thiểu 12 GiB | Không phải đích của bất kỳ lệnh khởi tạo nào |
| Dữ liệu ban đầu | `LAB_DATA_01` | 2 GiB = 2147483648 byte | `/dev/disk/by-id/virtio-LAB_DATA_01` |
| Bản sao | `LAB_BACKUP_01` | 4 GiB = 4294967296 byte | `/dev/disk/by-id/virtio-LAB_BACKUP_01` |
| Dung lượng bổ sung | `LAB_GROW_01` | 2 GiB = 2147483648 byte | `/dev/disk/by-id/virtio-LAB_GROW_01` |

Bài giả định VM dùng virtio và xuất hiện đúng các liên kết trên. Nếu hypervisor không hỗ trợ cách gán serial này, dừng để chuẩn bị lại VM; không tự thay bằng `/dev/sda` hay thiết bị đầu tiên “có vẻ trống”. Tên như `vdb`, `vdc` có thể đổi thứ tự qua lần khởi động.

Các điều kiện khác:

- Tài khoản có `sudo`, có thể mở console VM và không phụ thuộc một phiên SSH duy nhất.
- Không có VG tên `vg_lab`; hai thư mục `/srv/lvm-lab` và `/mnt/lvm-backup` chưa chứa dữ liệu.
- Không có LUKS, multipath, RAID, PV nằm trong phân vùng hoặc thin provisioning trong ca này.
- Không chạy dịch vụ nào ghi vào thư mục thực hành. Mọi tệp ở đây đều do bạn tạo bằng dữ liệu giả.
- Có đủ dung lượng thật trên datastore của hypervisor. Đĩa ảo khai báo lớn hơn không làm datastore vật lý có thêm chỗ.

Đĩa backup tách khỏi VG giúp tránh việc bản sao nằm ngay trên LV đang thay đổi. Tuy nhiên, cả VM và các đĩa vẫn có thể cùng mất khi host/datastore hỏng. Trong triển khai thật, cần thêm bản sao ở miền lỗi khác và kiểm tra khả năng truy cập khi máy nguồn không còn.

### 2.2. Công cụ

Trong Ubuntu của VM, cài công cụ hệ thống bằng APT:

```bash
sudo apt update
sudo apt install lvm2 e2fsprogs acl attr
```

Bài còn dùng GNU `tar`, `sha256sum`, `stat`, `findmnt` và `lsblk` vốn thường có sẵn. Kiểm tra bằng `command -v` nếu cần. Không dùng một gói Snap thay thế tùy ý cho công cụ quản lý thiết bị khối.

## 3. Ví dụ xuyên suốt: chuẩn bị, sao lưu, mở rộng và phục hồi

Đọc hết một bước rồi mới thực hiện bước đó. Các khối lệnh dùng **cùng một phiên Bash** trong VM; nếu có lỗi hoặc thông tin lệch kỳ vọng, dừng lại. Không chạy lại toàn bộ từ đầu trên đĩa đã được khởi tạo.

### Bước 1. Kiểm kê chỉ đọc và xác minh đích

```bash
bash
set -euo pipefail

DATA=/dev/disk/by-id/virtio-LAB_DATA_01
BACKUP=/dev/disk/by-id/virtio-LAB_BACKUP_01
GROW=/dev/disk/by-id/virtio-LAB_GROW_01
LV=/dev/vg_lab/lv_data
MNT=/srv/lvm-lab
BK=/mnt/lvm-backup
RUN="$BK/run-001"
VERIFY="$MNT/restore-check"

hostname
systemd-detect-virt
findmnt /
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,MODEL,SERIAL
ls -l /dev/disk/by-id/virtio-LAB_*
sudo pvs -o pv_name,vg_name,pv_size,pv_free
sudo vgs -o vg_name,vg_size,vg_free
sudo lvs -a -o lv_name,vg_name,lv_size,segtype,devices
lsblk -s -o NAME,TYPE,SIZE,MOUNTPOINTS "$(findmnt -nro SOURCE /)"
```

Đối chiếu với cấu hình VM:

1. Đây đúng là VM học tập, không phải host hoặc môi trường sản xuất.
2. Các serial là duy nhất và thuộc đúng ba đĩa mới tạo.
3. Không đĩa thực hành nào là tổ tiên của `/`, `/boot`, `/boot/efi`, swap hoặc điểm gắn đang dùng. Xem toàn bộ cây `lsblk`, không chỉ dòng filesystem gốc.
4. Chưa có `vg_lab`; các đĩa mới không có phân vùng, filesystem hay chữ ký LVM.
5. Không có dữ liệu cũ cần giữ. **Không thấy chữ ký không chứng minh đĩa không có dữ liệu quan trọng**; thông tin đĩa mới phải được xác nhận từ nguồn tạo đĩa.

Thêm chốt kiểm tra để bắt các sai lệch rõ ràng. Hàm này chỉ kiểm tra, không xóa chữ ký:

```bash
assert_blank_disk() {
    local dev="$1" serial="$2" bytes="$3" signatures
    test -b "$dev"
    test "$(lsblk -dnro TYPE "$dev")" = disk
    test "$(lsblk -dnro SERIAL "$dev" | xargs)" = "$serial"
    test "$(sudo blockdev --getsize64 "$dev")" -eq "$bytes"
    test "$(lsblk -nr -o TYPE "$dev" | wc -l)" -eq 1
    test -z "$(lsblk -nr -o MOUNTPOINTS "$dev" | tr -d '[:space:]')"
    signatures=$(sudo wipefs --no-act --noheadings --output TYPE "$dev")
    test -z "$signatures"
}

assert_blank_disk "$DATA" LAB_DATA_01 2147483648
assert_blank_disk "$BACKUP" LAB_BACKUP_01 4294967296
assert_blank_disk "$GROW" LAB_GROW_01 2147483648

VG_NAMES=$(sudo vgs --noheadings -o vg_name)
if printf '%s\n' "$VG_NAMES" | grep -qw vg_lab; then
    echo "DUNG: vg_lab da ton tai"
    exit 1
fi
```

Nếu một phép kiểm tra thất bại, không sửa bằng `wipefs -a`, `pvcreate -ff` hoặc cờ ép định dạng. Hãy đối chiếu lại VM. `wipefs --no-act` ở trên dùng để kiểm tra chữ ký mà không thực hiện việc ghi/xóa. [Ubuntu manpage: wipefs](https://manpages.ubuntu.com/manpages/jammy/man8/wipefs.8.html).

**Điểm dừng trước thao tác ghi:** ghi lại liên kết `by-id` → tên thiết bị hiện tại, serial, số byte, vai trò và người xác nhận. Chỉ tiếp tục khi cả kiểm tra máy và xác nhận của người thực hành đều khớp.

### Bước 2. Tạo lưu trữ ban đầu trên hai đĩa đã xác minh

Chỉ bước này khởi tạo `DATA` và `BACKUP`. Đĩa `GROW` vẫn để trống đến bước mở rộng.

```bash
read -r -p 'Go KHOI_TAO_DIA_AO_LAB de xac nhan hai dia moi: ' ACK
test "$ACK" = KHOI_TAO_DIA_AO_LAB

sudo install -d -m0755 "$MNT" "$BK"
test ! -L "$MNT"
test ! -L "$BK"
if mountpoint -q "$MNT" || mountpoint -q "$BK"; then
    echo "DUNG: diem gan da duoc su dung"
    exit 1
fi
test -z "$(sudo ls -A "$MNT")"
test -z "$(sudo ls -A "$BK")"

assert_blank_disk "$DATA" LAB_DATA_01 2147483648
assert_blank_disk "$BACKUP" LAB_BACKUP_01 4294967296

sudo pvcreate "$DATA"
sudo vgcreate vg_lab "$DATA"
sudo lvcreate --type linear --size 1G --name lv_data vg_lab
sudo mkfs.ext4 -L LAB_DATA "$LV"
sudo mkfs.ext4 -L LAB_BACKUP "$BACKUP"
sudo mount "$LV" "$MNT"
sudo mount "$BACKUP" "$BK"
```

`pvcreate` khởi tạo PV; `vgcreate` tạo nhóm; `lvcreate` cấp một phần dung lượng nhóm. Việc tạo ext4 trên LV chỉ dành cho **lần khởi tạo đầu tiên**. Sau mở rộng, tuyệt đối không chạy lại `mkfs.ext4 "$LV"`: đó là tạo filesystem mới, không phải tăng filesystem cũ. [Ubuntu manpage: pvcreate](https://manpages.ubuntu.com/manpages/noble/man8/pvcreate.8.html).

Định nghĩa hàm xác minh điểm gắn và dùng nó trước những lần ghi quan trọng:

```bash
check_mount() {
    local expected="$1" point="$2" source
    source=$(findmnt -nro SOURCE --mountpoint "$point")
    test "$(readlink -f "$source")" = "$(readlink -f "$expected")"
    test "$(findmnt -nro FSTYPE --mountpoint "$point")" = ext4
}

check_mount "$LV" "$MNT"
check_mount "$BACKUP" "$BK"
findmnt --mountpoint "$MNT"
findmnt --mountpoint "$BK"
df -hT "$MNT" "$BK"
sudo lvs -o lv_name,vg_name,lv_size,segtype,devices vg_lab
```

Đừng chỉ kiểm tra “thư mục tồn tại”. Nếu đĩa backup chưa mount, ghi vào `/mnt/lvm-backup` có thể ghi nhầm lên filesystem gốc. Hai phép kiểm tra trên phải xác nhận đúng nguồn và đúng ext4.

Bài chưa sửa `/etc/fstab`; điểm gắn không tự tồn tại sau reboot. Nếu khởi động lại giữa chừng, phải mount lại đúng thiết bị đã đối chiếu và kiểm tra lại, không lặp phần khởi tạo.

### Bước 3. Tạo bộ dữ liệu tổng hợp và lưu mốc đối chiếu

Chỉ có hai tệp thường và một liên kết tượng trưng. Tệp ẩn `.env.demo` chứa dữ liệu giả, không chứa mật khẩu thật.

```bash
check_mount "$LV" "$MNT"
check_mount "$BACKUP" "$BK"
sudo test ! -e "$MNT/project"
sudo test ! -e "$RUN"
sudo install -d -m0750 "$MNT/project"
sudo install -d -m0755 "$RUN"

printf 'order_id,amount_vnd\nLAB001,125000\nLAB002,240000\n' | sudo tee "$MNT/project/orders.csv" >/dev/null
printf 'MODE=training\nTOKEN=FAKE_NOT_A_SECRET\n' | sudo tee "$MNT/project/.env.demo" >/dev/null
sudo chmod 0640 "$MNT/project/orders.csv" "$MNT/project/.env.demo"
sudo ln -s orders.csv "$MNT/project/latest"
sudo setfacl -m u:nobody:r-- "$MNT/project/orders.csv"
sudo setfattr -n user.lab -v before-expansion "$MNT/project/orders.csv"

(cd "$MNT"; sudo sha256sum project/orders.csv project/.env.demo) | sudo tee "$RUN/files.sha256" >/dev/null
(cd "$MNT"; sudo stat -c '%n|%u:%g|%a|%s|%Y' project/orders.csv project/.env.demo project/latest) | sudo tee "$RUN/metadata.txt" >/dev/null
(cd "$MNT"; sudo getfacl -n -c project/orders.csv) | sudo tee "$RUN/acl.txt" >/dev/null
(cd "$MNT"; sudo getfattr --only-values -n user.lab project/orders.csv) | sudo tee "$RUN/xattr.txt" >/dev/null
```

Ý nghĩa các bằng chứng:

- SHA-256 đối chiếu nội dung của **cả hai** tệp thường, kể cả tệp ẩn.
- `stat` lưu UID:GID dạng số, mode, số byte và mtime theo giây cho cả hai tệp và symlink.
- ACL và thuộc tính `user.lab` được lưu riêng, vì checksum nội dung không bao hàm chúng.
- Quyền đọc của `nobody` trên tệp là dữ liệu kiểm tra ACL; không có nghĩa tài khoản đó truy cập được xuyên qua thư mục cha mode 0750.

Dùng thư mục run mới, không ghi đè bản sao cũ. Quyền 0755 của thư mục backup trong ví dụ nhằm giúp đọc bằng chứng của **dữ liệu giả**. Backup thật cần giới hạn quyền phù hợp, bảo vệ khóa và mã hóa nếu có dữ liệu nhạy cảm.

### Bước 4. Sao lưu dữ liệu và thử phục hồi trước khi mở rộng

Trong ca này không có tiến trình ghi. Với ứng dụng thật, phải dừng hoặc đưa ứng dụng về trạng thái nhất quán bằng cơ chế phù hợp trước khi sao lưu. `sync` không biến bản sao các tệp database đang thay đổi thành bản sao database hợp lệ.

```bash
check_mount "$LV" "$MNT"
check_mount "$BACKUP" "$BK"
df -hT "$BK"

sudo tar --create --file "$RUN/dataset.tar" --acls --xattrs --xattrs-include='user.*' --numeric-owner --one-file-system --directory "$MNT" project
(cd "$RUN"; sudo sha256sum dataset.tar) | sudo tee "$RUN/dataset.tar.sha256" >/dev/null
(cd "$RUN"; sudo sha256sum --check dataset.tar.sha256)
sudo tar --list --verbose --file "$RUN/dataset.tar"
```

Không bỏ qua cảnh báo “file changed as we read it” hoặc mã thoát khác 0. Chưa có bản sao hợp lệ thì chưa được mở rộng.

Các tùy chọn chính:

| Tùy chọn | Mục đích trong ca này |
|---|---|
| `--directory "$MNT" project` | Lưu tên tương đối bắt đầu bằng `project/`, không lưu toàn cây `/` |
| `--acls` | Giữ ACL để có thể phục hồi |
| `--xattrs --xattrs-include='user.*'` | Xử lý thuộc tính mở rộng thuộc namespace user đang được kiểm tra |
| `--numeric-owner` | Sử dụng UID/GID số; khi sang máy khác phải đối chiếu ý nghĩa các ID |
| `--one-file-system` | Không đi sâu sang filesystem khác được mount dưới cây đang sao lưu |

GNU tar hỗ trợ ACL và xattr qua các tùy chọn riêng; đừng giả định archive mặc định chứa mọi thuộc tính mở rộng. Phạm vi bài không kiểm chứng SELinux label, Linux capability, sparse file hay toàn bộ đặc tính của ứng dụng. [GNU tar: extended attributes và ACL](https://www.gnu.org/software/tar/manual/tar.pdf#page=82).

Kiểm tra danh sách archive: chỉ chấp nhận các mục thuộc `project/` vừa tạo. Không dùng quy trình giải nén root này cho archive lấy từ người lạ, có đường dẫn tuyệt đối hoặc thành phần `..`.

Giải nén vào **thư mục trung gian mới**, không ghi thẳng đè lên nguồn:

```bash
check_mount "$LV" "$MNT"
sudo test ! -e "$VERIFY"
sudo install -d -m0755 "$VERIFY"
sudo tar --extract --file "$RUN/dataset.tar" --directory "$VERIFY" --same-owner --same-permissions --numeric-owner --acls --xattrs --xattrs-include='user.*'
```

Tạo hàm đối chiếu dùng lại cho bản phục hồi lẫn dữ liệu sau mở rộng:

```bash
verify_project() {
    local base="$1"
    (cd "$base"; sudo sha256sum --check "$RUN/files.sha256")
    (cd "$base"; sudo stat -c '%n|%u:%g|%a|%s|%Y' project/orders.csv project/.env.demo project/latest) | diff - "$RUN/metadata.txt"
    (cd "$base"; sudo getfacl -n -c project/orders.csv) | diff - "$RUN/acl.txt"
    (cd "$base"; sudo getfattr --only-values -n user.lab project/orders.csv) | diff - "$RUN/xattr.txt"
    test "$(sudo readlink "$base/project/latest")" = orders.csv
    echo "PASS: $base/project"
}

verify_project "$VERIFY"
verify_project "$MNT"
```

Điều kiện qua bước: hai checksum báo `OK`, các lệnh `diff` không in khác biệt và hàm báo `PASS`. Lệnh `tar --list` thành công chỉ cho thấy đọc được mục lục; **thử phục hồi và đối chiếu** mới chứng minh dữ liệu của ca này dùng lại được. GNU tar giữ dữ liệu và một số thuộc tính tệp khi giải nén; ta vẫn đo lại thay vì tin vào tên tùy chọn. [GNU tar: extracting files](https://www.gnu.org/software/tar/manual/html_node/extracting-files.html).

Checksum archive phát hiện archive bị thay đổi so với mốc đã lưu. Nó không chứng minh nguồn đáng tin nếu kẻ khác sửa được cả archive và checksum. Trong ca này nguồn archive là chính bộ dữ liệu giả vừa tạo.

### Bước 5. Lưu cấu hình và bổ sung PV mới

Chỉ bắt đầu khi thử phục hồi đã đạt. Lưu cấu hình **trước** thay đổi vào đĩa backup ngoài VG:

```bash
check_mount "$BACKUP" "$BK"
sudo vgcfgbackup --file "$RUN/vg-before.conf" vg_lab
sudo pvs -o pv_name,vg_name,pv_size,pv_free
sudo vgs -o vg_name,vg_size,vg_free vg_lab
sudo lvs -a -o lv_name,vg_name,lv_size,segtype,devices vg_lab

assert_blank_disk "$GROW" LAB_GROW_01 2147483648
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,SERIAL "$GROW"
read -r -p 'Go THEM_LAB_GROW_01 de xac nhan PV moi cho vg_lab: ' ACK
test "$ACK" = THEM_LAB_GROW_01

sudo pvcreate "$GROW"
sudo vgextend vg_lab "$GROW"
sudo pvs -o pv_name,vg_name,pv_size,pv_free
sudo vgs -o vg_name,vg_size,vg_free vg_lab
```

`vgextend` thêm PV vào VG được chỉ định. Nó không tự tạo filesystem, không tự tăng `lv_data` và không biến đĩa backup thành thành viên VG. Sau bước này, `pvs` phải cho thấy **đúng hai** PV thuộc `vg_lab`: DATA và GROW. BACKUP phải vẫn là ext4 riêng. [Ubuntu manpage: vgextend](https://manpages.ubuntu.com/manpages/noble/man8/vgextend.8.html).

Số liệu kỳ vọng, không phải dung lượng filesystem:

- VG ban đầu hơi nhỏ hơn 2 GiB vì metadata và làm tròn extent.
- Sau thêm đĩa, VG hơi nhỏ hơn 4 GiB; LV vẫn là 1 GiB.
- VG lúc này phải có đủ phần trống để tăng LV thêm 2 GiB.
- Nếu số lượng PV, nguồn thiết bị hoặc dung lượng lệch rõ rệt, dừng để điều tra.

### Bước 6. Tăng LV rồi tăng ext4

Xác minh LV vẫn đúng thiết bị gắn tại thư mục thực hành, đúng ext4 và còn 1 GiB trước khi ghi:

```bash
check_mount "$LV" "$MNT"
test "$(sudo blockdev --getsize64 "$LV")" -eq 1073741824
sudo lvs -o lv_name,vg_name,lv_size,segtype,devices "$LV"

sudo lvextend --size 3G "$LV"
sudo blockdev --getsize64 "$LV"
df -hT "$MNT"
```

`--size 3G` là kích thước cuối cùng 3 GiB. Nó khác `--size +3G`, nghĩa là cộng thêm 3 GiB. Trong lệnh nhập của LVM, `G` ở đây là bội 1024; byte chính xác của LV đích là **3221225472**. Không dùng `+100%FREE` vì ca này chỉ cấp đúng nhu cầu và cần giữ phần trống trong VG. [Ubuntu manpage: lvextend](https://manpages.ubuntu.com/manpages/noble/man8/lvextend.8.html).

Tại điểm này LV đã 3 GiB nhưng `df` còn phản ánh ext4 cũ. Tiếp tục tăng ext4 để dùng thiết bị khối đã lớn lên:

```bash
check_mount "$LV" "$MNT"
sudo resize2fs "$LV"
test "$(sudo blockdev --getsize64 "$LV")" -eq 3221225472
df -hT "$MNT"
sudo lvs -o lv_name,vg_name,lv_size,segtype,devices "$LV"
sudo vgs -o vg_name,vg_size,vg_free vg_lab
sudo vgcfgbackup --file "$RUN/vg-after.conf" vg_lab
verify_project "$MNT"
```

Không truyền kích thước cho `resize2fs` thì công cụ tăng ext4 đến kích thước thiết bị chứa nó. Ext4 trên kernel phù hợp có thể tăng khi đang mount. Đây không phải lệnh dùng cho XFS, và bài không thực hiện thu nhỏ filesystem. [Ubuntu manpage: resize2fs](https://manpages.ubuntu.com/manpages/focal/man8/resize2fs.8.html).

Kỳ vọng:

- `lvs`: `lv_data` có dung lượng 3 GiB.
- `df -hT`: ext4 tại đúng `$MNT` lớn hơn trước; số hiển thị không cần đúng 3.0G vì overhead và đơn vị làm tròn.
- `vgs`: còn gần 1 GiB chưa cấp; không phải chính xác 1 GiB do extent/metadata.
- `verify_project "$MNT"`: vẫn đạt toàn bộ so sánh.
- `lvs ... devices`: cho thấy LV có extent trên hai đĩa. Không suy luận dự phòng dữ liệu từ kết quả này.

Nếu `lvextend` thành công nhưng `resize2fs` thất bại, không thu nhỏ LV để “quay lại”. Giữ nguyên trạng thái, lưu lỗi, kiểm tra filesystem và đích trước khi xử lý tiếp. Không chạy `e2fsck` trên filesystem đang mount, không chạy lại `mkfs`.

### Bước 7. Mô phỏng mất một tệp và đưa lại bản đã kiểm chứng

Ta **đổi tên** tệp dữ liệu giả để vị trí mong đợi bị thiếu. Không xóa vĩnh viễn, không làm hỏng block device, không tháo PV.

Trước tiên kiểm tra archive chưa thay đổi và bản giải nén vẫn đạt:

```bash
check_mount "$LV" "$MNT"
check_mount "$BACKUP" "$BK"
(cd "$RUN"; sudo sha256sum --check dataset.tar.sha256)
verify_project "$VERIFY"

sudo test ! -e "$MNT/project/orders.csv.simulated-loss"
sudo mv -- "$MNT/project/orders.csv" "$MNT/project/orders.csv.simulated-loss"
sudo test ! -e "$MNT/project/orders.csv"
```

Lúc này `project/latest` là symlink trỏ đến tên đang thiếu. Tệp `.simulated-loss` vẫn giữ lại để có thể đối chiếu; đây là mô phỏng mất đường dẫn tệp, **không phải** mô phỏng hỏng toàn bộ đĩa.

Tệp cần phục hồi đã có ở thư mục trung gian từ bước 4. Chỉ chép đúng tệp đó về vị trí đang trống:

```bash
check_mount "$LV" "$MNT"
sudo test ! -e "$MNT/project/orders.csv"
sudo test ! -L "$MNT/project/orders.csv"
sudo cp --archive -- "$VERIFY/project/orders.csv" "$MNT/project/orders.csv"

verify_project "$MNT"
sudo cat "$MNT/project/latest"
```

`cp --archive` cố gắng giữ các thuộc tính, gồm owner, mode, timestamps, ACL và xattr; việc giữ được còn phụ thuộc quyền và filesystem. Vì vậy, **kết quả đối chiếu sau chép** mới là tiêu chí đạt. [Ubuntu manpage: cp](https://manpages.ubuntu.com/manpages/noble/man1/cp.1.html).

Kết quả đọc qua `latest` phải là:

```text
order_id,amount_vnd
LAB001,125000
LAB002,240000
```

Không giải nén cả archive trực tiếp vào cây đang chạy chỉ để lấy lại một tệp. Cách dùng staging cho phép phát hiện sai nội dung, UID/GID hoặc thuộc tính trước khi ảnh hưởng vị trí sử dụng. Bài giữ nguyên tệp `.simulated-loss`, archive và bằng chứng cho đến khi chấm xong; không có bước dọn đĩa tự động.

## 4. Chẩn đoán theo lớp, không sửa mò

| Hiện tượng | Kiểm tra trước | Hành động an toàn |
|---|---|---|
| Sai serial, dung lượng hoặc có chữ ký cũ | Cấu hình VM, `lsblk`, `wipefs --no-act` | Dừng trước `pvcreate/mkfs`; không ép xóa chữ ký |
| Thư mục backup tồn tại nhưng đĩa chưa mount | `findmnt --mountpoint "$BK"` và nguồn đích | Không tạo archive vào filesystem gốc; mount đúng rồi xác minh lại |
| Backup hết chỗ hoặc tar có lỗi | `df -hT "$BK"`, mã thoát và cảnh báo | Không mở rộng; giải quyết dung lượng và tạo bản sao mới hợp lệ |
| LV lớn hơn nhưng `df` chưa tăng | `lvs`, `findmnt`, loại filesystem | Với đúng ext4 của ca này, kiểm tra bước `resize2fs`; không format lại |
| Báo không đủ extent | `vgs`, `pvs`, PV mới thuộc VG nào | Xác định lớp còn thiếu; không lấy nhầm PV backup hoặc LV khác |
| Checksum hay thuộc tính khác | Archive checksum, manifest, UID/GID, ACL, xattr | Giữ nguồn hiện tại; không đưa bản chưa đạt vào vị trí sử dụng |
| VG báo thiếu PV hoặc lỗi I/O | `pvs`, `lvs`, `journalctl -k`, trạng thái đĩa VM | Dừng ghi, lưu bằng chứng; không dùng metadata cũ như bản sao dữ liệu |
| Nguồn thay đổi trong lúc sao lưu | Tiến trình ghi, thời điểm backup | Quiesce ứng dụng rồi tạo run mới; không coi cảnh báo là vô hại |

Ba nguyên tắc cần giữ:

1. Không dùng `lvreduce` làm nút Undo cho thao tác mở rộng.
2. Không khôi phục `vg-before.conf` lên VG đã thay đổi chỉ để làm số dung lượng trở về ban đầu.
3. Không chạy kiểm tra/sửa filesystem trên đích chưa xác minh hoặc đang mount khi công cụ yêu cầu offline.

## 5. Bằng chứng hoàn thành và tự đối chiếu

### 5.1. Hồ sơ tối thiểu

Ghi lại các mục sau, kèm thời điểm, thay vì chỉ chụp một dòng “command successful”:

| Mục | Tiêu chí đạt |
|---|---|
| Danh tính thiết bị | Ba serial và số byte khớp cấu hình VM; đĩa hệ điều hành không bị ghi |
| Bản sao trước thay đổi | Archive nằm trên BACKUP ngoài VG; checksum archive đạt |
| Thử phục hồi | Staging được giải nén trước khi mở rộng; hai tệp, symlink và metadata đều đối chiếu đạt |
| Mở rộng | VG có đúng DATA và GROW; LV từ 1 GiB thành 3 GiB; ext4 tăng dung lượng |
| Bảo toàn nguồn | Manifest và metadata của `project` không đổi sau mở rộng |
| Phục hồi tệp | `orders.csv` được đưa lại từ staging; đọc qua `latest` cho đúng hai bản ghi |
| Khả năng truy vết | Có `vg-before.conf`, `vg-after.conf`, manifest và log lỗi nếu phát sinh |

`verify_project` kiểm tra các mục đã định nghĩa trong bộ dữ liệu, không chứng minh không có tệp thừa trong toàn thư mục. Tệp `.simulated-loss` được giữ lại có chủ ý. Một bài kiểm tra toàn bộ cây dữ liệu thật cần thêm kiểm kê tên tệp, thư mục, liên kết và những loại metadata ứng dụng cần.

### 5.2. RPO và RTO trong ca này

- **RPO** mô tả khoảng dữ liệu có thể mất so với thời điểm sự cố. Bản sao chỉ đưa bạn về trạng thái đã chụp; dữ liệu được tạo sau mốc đó không tự xuất hiện trong archive.
- **RTO** là mục tiêu thời gian khôi phục. Hãy ghi riêng thời gian tìm bản sao, kiểm tra, giải nén, xác minh và đưa tệp trở lại. Không dùng thời gian giải nén làm toàn bộ thời gian phục hồi.

Ca này không có thay đổi nghiệp vụ sau backup, nên kết quả phục hồi kỳ vọng đúng bằng manifest. Không suy rộng kết quả vài tệp giả thành cam kết RPO/RTO cho database hoặc hệ thống nhiều TB.

### 5.3. Câu hỏi tự kiểm tra

1. Vì sao `vgextend` thành công mà `df` chưa tăng?
2. Vì sao tệp cấu hình do `vgcfgbackup` tạo không đủ để lấy lại `orders.csv`?
3. Vì sao phải thử phục hồi trước khi mở rộng, dù archive đã liệt kê được?
4. Vì sao checksum nội dung đúng chưa đủ để kết luận tệp sử dụng được?
5. Nếu cần chạy lại bài, tại sao không dán lại phần `mkfs.ext4` trên thiết bị hiện có?

**Gợi ý đối chiếu:** (1) còn lớp LV và filesystem; (2) metadata LVM không chứa nội dung tệp; (3) đọc mục lục không kiểm chứng toàn bộ đường phục hồi; (4) owner, mode, ACL, xattr và symlink có thể sai; (5) định dạng lại phá trạng thái cũ. Muốn làm lại, chuẩn bị một VM/bộ đĩa tổng hợp mới và lặp quy trình xác minh đích.

## Kết luận

Một lần mở rộng đạt yêu cầu không chỉ là LV có số GiB lớn hơn. Bạn phải chứng minh đã chọn đúng thiết bị, có bản sao phục hồi được **trước** thay đổi, tăng đủ cả LV và filesystem, rồi xác minh dữ liệu và thuộc tính sau cùng. Trong ca này, bước phục hồi tệp từ staging là phần chứng minh khả năng khôi phục, không phải thao tác phụ.
