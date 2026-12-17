# Sao lưu tệp bằng tar và rsync có bảo toàn metadata

## 1. Mục tiêu và phạm vi

Một bản sao mở được tệp chưa chắc đã phục hồi đúng ứng dụng. Nội dung có thể còn nguyên nhưng chủ sở hữu bị đổi, quyền thực thi mất, ACL biến mất hoặc hai hard link trở thành hai tệp độc lập.

Trong chương **Sao lưu và phục hồi** của module **OPERATING_SYSTEM_LINUX**, bài này tập trung vào sao lưu cấp tệp trên Ubuntu bằng GNU tar và rsync. Sau bài học, bạn có thể:

- Chọn giữa một tệp lưu trữ và một cây thư mục sao lưu.
- Xác định metadata cần giữ và quyền cần có.
- Sao lưu, phục hồi vào nơi cách ly rồi kiểm tra cả nội dung lẫn metadata.
- Giải thích vì sao `rsync -a` không đồng nghĩa với “giữ mọi thứ”.

Chỉ thao tác với dữ liệu do bạn sở hữu hoặc được phép quản trị. Bài thực hành dùng dữ liệu giả, không sao lưu toàn bộ máy, không ghi đè dữ liệu đang dùng và không cần xóa nguồn để thử phục hồi. Các lệnh minh họa dành cho Bash trên Ubuntu; đối chiếu `man tar`, `man rsync` và phiên bản đã cài trước khi dùng trong vận hành.

## 2. Xác định “bảo toàn” trước khi chọn lệnh

### 2.1. Nội dung và metadata là hai lớp khác nhau

| Thành phần | Điều cần kiểm tra sau phục hồi |
| --- | --- |
| Nội dung tệp thường | Byte dữ liệu, kích thước, checksum |
| Mode | Quyền đọc, ghi, thực thi và các bit đặc biệt cần thiết |
| UID/GID | Mã số người dùng và nhóm sở hữu |
| mtime | Thời điểm sửa nội dung |
| Symbolic link | Vẫn là liên kết, có đúng chuỗi đường dẫn đích |
| Hard link | Các tên liên quan vẫn cùng inode trong cây phục hồi |
| POSIX ACL | Quyền bổ sung, mask và default ACL của thư mục |
| Extended attributes, viết tắt xattr | Các cặp tên–giá trị mà ứng dụng hoặc hệ thống cần |
| Tệp thưa, sparse file | Nội dung đúng và vẫn có thể dùng ít khối đĩa hơn kích thước logic |

UID/GID là số gắn với inode; tên tài khoản chỉ giúp con người diễn giải các số đó. mtime khác ctime: ctime ghi thay đổi trạng thái inode, không phải thời điểm tạo tệp. Inode mới khi phục hồi không cần trùng số inode ở nguồn. Với hard link, điều cần giữ là quan hệ giữa các tên trong **cùng cây phục hồi**. Xem [Ubuntu inode(7)](https://manpages.ubuntu.com/manpages/noble/man7/inode.7.html).

Xattr có các namespace như `user.*`, `security.*`, `system.*` và `trusted.*`; quyền truy cập tùy namespace. Không suy luận rằng đọc được `user.backup_label` thì cũng đọc được mọi metadata bảo mật. Xem [Ubuntu xattr(7)](https://manpages.ubuntu.com/manpages/noble/man7/xattr.7.html).

### 2.2. Các giới hạn phải ghi rõ

“Bảo toàn metadata” trong bài này là bảo toàn tập thuộc tính đã chọn và có thể biểu diễn ở đích, không phải sao chép nguyên trạng mọi chi tiết của hệ thống tệp:

- Không lấy ctime, số inode hoặc vị trí khối đĩa làm tiêu chí bằng nhau.
- Không cam kết giữ atime hay thời điểm tạo tệp bằng các lệnh thực hành dưới đây.
- Không cam kết sao lưu các cờ riêng của hệ thống tệp như immutable bằng những tùy chọn này.
- Đích phải hỗ trợ quyền Unix, ACL, xattr và hard link tương ứng. Thực hành trên hệ thống tệp Linux có hỗ trợ, chẳng hạn ext4; không mặc định một thư mục chia sẻ, FAT hoặc exFAT có cùng khả năng.
- Tài khoản thông thường không thể tùy ý gán lại UID/GID. Quyền root cũng không làm một hệ thống tệp thiếu tính năng trở nên tương thích.

Ví dụ: lưu một tệp `.tar` lên ổ không biểu diễn ACL vẫn có thể giữ ACL **bên trong archive**. Nhưng giải nén ra chính hệ thống tệp đó chưa chắc tái tạo được ACL.

## 3. Chọn công cụ và bộ tùy chọn

### 3.1. GNU tar: đóng gói thành archive

Tar phù hợp khi cần một gói có tên phiên bản, dễ chuyển đi và giữ nguyên như một mốc sao lưu. Nó không tự tạo chính sách lưu nhiều thế hệ hay mã hóa dữ liệu.

Bộ lệnh dùng trong bài gồm:

- `--create`, `--file`, `--directory`: tạo archive, chọn tệp đầu ra và thư mục gốc.
- `--format=pax`: chọn định dạng archive.
- `--acls --xattrs`: yêu cầu lưu ACL và xattr.
- `--sparse`: xử lý tệp thưa.
- Khi phục hồi: `--same-permissions --same-owner --numeric-owner` để lấy quyền và số sở hữu từ archive.

Không thêm `--dereference`: bài muốn giữ symlink, không thay nó bằng nội dung đích. Hard link chỉ được tái tạo đầy đủ nếu các tên liên quan nằm trong phạm vi sao lưu. Xem [Ubuntu tar(1)](https://manpages.ubuntu.com/manpages/noble/man1/tar.1.html).

Với GNU tar, `--xattrs` lưu các xattr đọc được nhưng khi giải nén mặc định chỉ khôi phục namespace `user`. Với namespace khác, cần chọn rõ `--xattrs-include`, kiểm tra tính tương thích và chính sách bảo mật trước. Không bật `--xattrs-include='*'` như một cách chữa mọi lỗi. ACL vẫn được xử lý riêng bằng `--acls`. Xem [GNU tar, Extended File Attributes](https://www.gnu.org/software/tar/manual/tar.pdf#page=82).

### 3.2. rsync: tạo cây thư mục sao lưu

Rsync phù hợp khi cần truy cập trực tiếp cây sao lưu và cập nhật qua nhiều lần chạy.

| Tùy chọn | Ý nghĩa trong bài |
| --- | --- |
| `-a` | `-rlptgoD`: đệ quy, symlink, quyền, mtime, nhóm, chủ sở hữu, thiết bị/tệp đặc biệt |
| `-H` | Quan hệ hard link |
| `-A` | ACL |
| `-X` | Xattr |
| `-S` | Tạo vùng thưa cho chuỗi byte zero |
| `--numeric-ids` | Không ánh xạ UID/GID theo tên |
| `-n -i` | Xem trước, liệt kê thay đổi |
| `-c` | So sánh checksum khi quyết định cập nhật nội dung |

`-a` không bao gồm `-HAX`. Dấu `/` cuối nguồn có ý nghĩa: `src/` sao chép **nội dung** nguồn vào đích; `src` có thể tạo thêm tầng `src`. Bài không dùng `--delete`, vì tùy chọn này xóa mục dư ở đích. Xem [tài liệu chính thức rsync(1)](https://download.samba.org/pub/rsync/rsync.1).

> Một cây sao lưu cập nhật tại chỗ chưa phải lịch sử nhiều phiên bản. Chạy lại sau khi dữ liệu nguồn bị sửa sai có thể đưa bản sai sang đích. Hãy thiết kế thời gian lưu giữ và bản sao tách biệt trước khi tự động hóa.

## 4. Thực hành có lời giải: phục hồi một hồ sơ giả lập

### 4.1. Đề bài và tiêu chí đạt

Tạo hồ sơ có:

- `data/report.txt`: nội dung giả, mode `0640`, UID/GID `21001:21002`.
- ACL cho UID `21003` được đọc tệp và default ACL trên thư mục `data`.
- Xattr `user.backup_label=lesson-004`.
- `report-hard.txt`: hard link đến báo cáo.
- `latest`: symlink có đích tương đối `data/report.txt`.
- `sparse.bin`: kích thước logic 16 MiB, phần lớn là lỗ thưa.

Sao lưu bằng cả tar và rsync. Phục hồi mỗi bản vào một thư mục rỗng khác nhau. Đạt khi checksum khớp, tập metadata đã chọn khớp, symlink đúng đích và cặp hard link vẫn dùng chung inode.

Các UID/GID chỉ là số giả lập trên tệp trong vùng thực hành; **không tạo tài khoản** hoặc thay đổi tài khoản hệ thống. Bạn cần quyền sudo trên máy thực hành được phép quản trị. Không áp dụng các số này cho dữ liệu thật.

### 4.2. Chuẩn bị công cụ

Cài các gói nếu máy thực hành chưa có:

```bash
sudo apt update
sudo apt install tar rsync acl attr
tar --version
rsync --version
```

Các gói `acl` và `attr` cung cấp công cụ kiểm tra ACL/xattr. Kiểm tra khả năng hỗ trợ của chính nơi sẽ chứa dữ liệu. Nếu `setfacl` hoặc `setfattr` báo không hỗ trợ, dừng lại và đổi nơi thực hành, không bỏ metadata đó rồi tuyên bố thành công.

Để chạy lời giải, lưu các khối từ mục 4.3 đến 4.6 theo thứ tự vào **một script Bash** rồi chạy script. Không chạy riêng các khối trong các terminal khác nhau vì chúng dùng chung biến và hàm. Script giữ lại mọi dữ liệu để bạn xem; không có bước xóa tự động. Các kết quả mô tả dưới đây là **kết quả mong đợi**, không phải log xác nhận đã chạy trên máy của bạn.

### 4.3. Tạo dữ liệu và bằng chứng gốc

```bash
#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
umask 077

LAB=$(mktemp -d "$HOME/metadata-backup.XXXXXX")
SRC="$LAB/src"
STORE="$LAB/store"
MIRROR="$LAB/rsync-copy"
RESTORE_TAR="$LAB/restored-tar"
RESTORE_RSYNC="$LAB/restored-rsync"
ARCHIVE="$STORE/profile.tar"

mkdir -p "$SRC/data" "$STORE" "$MIRROR" \
  "$RESTORE_TAR" "$RESTORE_RSYNC"

printf 'Synthetic report\nrecord=004\n' > "$SRC/data/report.txt"
chmod 0640 "$SRC/data/report.txt"
sudo chown 21001:21002 "$SRC/data/report.txt"
sudo setfacl -m u:21003:r-- "$SRC/data/report.txt"
setfacl -m d:u:21003:r-x "$SRC/data"

sudo setfattr -n user.backup_label -v lesson-004 "$SRC/data/report.txt"
sudo ln "$SRC/data/report.txt" "$SRC/report-hard.txt"
ln -s data/report.txt "$SRC/latest"

truncate -s 16M "$SRC/sparse.bin"
printf 'END' | dd of="$SRC/sparse.bin" bs=1 \
  seek=$((16 * 1024 * 1024 - 3)) conv=notrunc status=none

# Chọn mtime nguyên giây để dễ đối chiếu giữa các công cụ.
sudo touch -m -d '2024-01-02 03:04:05 UTC' \
  "$SRC/data/report.txt" "$SRC/sparse.bin"

# Báo cáo chuẩn hóa: không so ctime, inode, atime hoặc kích thước thư mục.
metadata() (
  cd "$1"
  sudo stat -c '%n|%F|%a|%u:%g|%Y' \
    . data data/report.txt report-hard.txt sparse.bin latest
  sudo getfacl -n -c . data data/report.txt report-hard.txt sparse.bin
  sudo getfattr -d -m '^user\.' data/report.txt |
    sed '/^# file:/d'
  readlink latest
)

(
  cd "$SRC"
  sudo sha256sum data/report.txt report-hard.txt sparse.bin
) > "$LAB/content.sha256"
metadata "$SRC" > "$LAB/source.metadata"

printf 'LAB=%s\n' "$LAB"
```

`setfacl -m` thêm/sửa mục ACL; `d:` đặt default ACL cho thư mục. `getfacl -n` hiển thị UID/GID dạng số, `-c` bỏ phần tiêu đề để đối chiếu giữa các cây. Không sửa bằng `chmod` sau khi đã lấy bằng chứng gốc: thay mode có thể làm thay đổi hiệu lực ACL. Xem [Ubuntu setfacl(1)](https://manpages.ubuntu.com/manpages/noble/man1/setfacl.1.html) và [Ubuntu getfacl(1)](https://manpages.ubuntu.com/manpages/jammy/man1/getfacl.1.html).

`setfattr` gán nhãn giả lập; `getfattr -d` đọc cả giá trị. Mẫu `^user\.` chỉ chọn namespace thực hành, không chứng minh đã kiểm tra mọi namespace. Xem [Ubuntu setfattr(1)](https://manpages.ubuntu.com/manpages/noble/man1/setfattr.1.html) và [Ubuntu getfattr(1)](https://manpages.ubuntu.com/manpages/noble/man1/getfattr.1.html).

Dùng sudo khi đọc báo cáo vì nó thuộc UID `21001`, không phải người dùng hiện tại. Thư mục LAB được tạo riêng, quyền hạn chế. Hai tệp bằng chứng nằm **ngoài** nguồn, nên không tự lọt vào gói sao lưu.

### 4.4. Tạo archive và bản sao rsync

```bash
# Archive nằm ngoài SRC, các tên thành viên tương đối bắt đầu từ ".".
sudo tar --create --format=pax --acls --xattrs --sparse \
  --numeric-owner --file="$ARCHIVE" --directory="$SRC" .

sudo chmod 0600 "$ARCHIVE"
sudo tar --list --verbose --acls --xattrs --file="$ARCHIVE"

(
  cd "$STORE"
  sudo sha256sum profile.tar > profile.tar.sha256
  sudo sha256sum --check profile.tar.sha256
)

# Chỉ xem trước, chưa tạo bản sao.
sudo rsync -aHAXS --numeric-ids --dry-run --itemize-changes \
  "$SRC/" "$MIRROR/"

# Thực hiện cùng phạm vi sau khi đã kiểm tra hướng sao chép.
sudo rsync -aHAXS --numeric-ids --itemize-changes \
  "$SRC/" "$MIRROR/"
```

Trước khi chạy bản thật, đọc lại hai đường dẫn: bên trái là nguồn, bên phải là đích. Đích phải là `rsync-copy`, không phải thư mục chứa dữ liệu làm việc.

Checksum của archive giúp phát hiện tệp archive thay đổi so với mốc vừa ghi nhận; nó **không** tự chứng minh nguồn đã được sao lưu đầy đủ hay metadata phục hồi được. Nếu kẻ khác sửa được cả archive lẫn checksum, cặp này cũng không cung cấp bằng chứng xác thực độc lập.

### 4.5. Phục hồi vào hai thư mục cách ly

```bash
# Kiểm tra lại archive trước khi đọc nó để phục hồi.
(
  cd "$STORE"
  sudo sha256sum --check profile.tar.sha256
)

sudo tar --extract --file="$ARCHIVE" --directory="$RESTORE_TAR" \
  --acls --xattrs --same-permissions --same-owner --numeric-owner

sudo rsync -aHAXS --numeric-ids \
  "$MIRROR/" "$RESTORE_RSYNC/"
```

Ở đây tar và rsync đọc các bản sao đã tạo, không đọc nguồn để dựng lại dữ liệu. Nguồn vẫn được giữ nguyên nhằm đối chiếu. Nếu script dừng giữa chừng, không tiếp tục giải nén chồng lên thư mục không rõ trạng thái; chạy lại toàn bộ script để có một LAB mới.

Không giải nén archive lạ bằng root vào `/` hoặc `$HOME`. Với dữ liệu thật, kiểm tra nguồn gốc, danh sách thành viên, đường dẫn và liên kết trước; diễn tập trong vùng cách ly trước khi tính đến việc thay dữ liệu đang dùng.

### 4.6. Kiểm tra kết quả

```bash
for tree in "$RESTORE_TAR" "$RESTORE_RSYNC"; do
  (
    cd "$tree"
    sudo sha256sum --check "$LAB/content.sha256"
  )

  metadata "$tree" > "$LAB/restored.metadata"
  diff -u "$LAB/source.metadata" "$LAB/restored.metadata"

  # Chỉ so inode giữa hai tên trong cùng cây, không so với nguồn.
  inode_a=$(sudo stat -c '%d:%i' "$tree/data/report.txt")
  inode_b=$(sudo stat -c '%d:%i' "$tree/report-hard.txt")
  test "$inode_a" = "$inode_b"

  test -L "$tree/latest"
  test "$(readlink "$tree/latest")" = 'data/report.txt'

  printf 'PASS: %s\n' "$tree"
done

# Quan sát riêng kích thước logic và dung lượng cấp phát.
sudo stat -c '%n: size=%s bytes, blocks=%b (512-byte units)' \
  "$SRC/sparse.bin" "$MIRROR/sparse.bin" \
  "$RESTORE_TAR/sparse.bin" "$RESTORE_RSYNC/sparse.bin"

# Kiểm tra bổ sung nguồn so với bản sao, không ghi thay đổi.
sudo rsync -aHAXSnic --numeric-ids "$SRC/" "$MIRROR/"
printf 'Inspect the retained lab at: %s\n' "$LAB"
```

Kết quả mong đợi:

1. Ba dòng kiểm tra tệp đều báo `OK` ở mỗi cây phục hồi.
2. `diff` không in khác biệt; hai dòng `PASS` xuất hiện.
3. `report.txt` có mode `640`, UID/GID `21001:21002`; ACL và nhãn `lesson-004` khớp bằng chứng gốc.
4. Mỗi cặp hard link có cùng `device:inode`; symlink vẫn chứa `data/report.txt`.
5. `sparse.bin` có kích thước logic `16777216` byte. Trên hệ thống tệp hỗ trợ, dung lượng cấp phát nhỏ hơn nhiều; không đòi số khối ở mọi cây phải bằng nhau.
6. Lệnh rsync xem trước cuối cùng không liệt kê mục cần cập nhật đối với tập thuộc tính đã yêu cầu.

Lệnh xem trước cuối không dùng xóa nên **không phát hiện theo hướng loại bỏ** các tệp chỉ có ở đích. Trong bài, đích ban đầu rỗng và có phạm vi đã biết. Đối với đích cũ, phải bổ sung kiểm kê mục dư, thay vì coi “không có thay đổi” là chứng minh hai cây giống hoàn toàn.

Checksum không kiểm tra ACL, xattr hoặc quan hệ hard link. Ngược lại, danh sách quyền đúng không chứng minh nội dung đúng. Vì vậy lời giải giữ hai lớp kiểm tra độc lập.

## 5. Từ bài thực hành đến vận hành

### 5.1. Đảm bảo nguồn nhất quán

Dữ liệu giả ở trên không có tiến trình ghi đồng thời. Với cơ sở dữ liệu hoặc ứng dụng đang hoạt động, sao chép từng tệp có thể thu được nhiều thời điểm khác nhau, dù công cụ thoát thành công.

Trước một lần sao lưu thật, chọn cách phối hợp với ứng dụng: xuất dữ liệu bằng công cụ của ứng dụng, tạm dừng ghi trong cửa sổ đã duyệt hoặc đọc từ snapshot có quy trình nhất quán phù hợp. Đây là yêu cầu bổ sung; tar và rsync không tự hiểu giao dịch của ứng dụng.

### 5.2. Định danh và quyền khi chuyển máy

Giữ số UID `21001` chỉ đúng nếu số đó đại diện cho đúng chủ thể trên máy đích. Trước phục hồi liên máy, lập bảng ánh xạ tài khoản được duyệt. Không dùng `chown -R` để “sửa nhanh” cả cây mà chưa biết các chủ sở hữu khác nhau trong đó.

Nếu không có quyền đủ để đọc nguồn hoặc đặt metadata ở đích, phải ghi nhận giới hạn và thay đổi thiết kế. Đừng tắt cảnh báo để làm lần sao lưu trông thành công.

### 5.3. Một bản sao tốt cần diễn tập phục hồi

Một quy trình nhỏ nên lưu cùng mỗi lần sao lưu:

- Phạm vi nguồn, mục loại trừ và thời điểm chụp dữ liệu.
- Phiên bản công cụ, tùy chọn và quy ước UID/GID.
- Mã thoát, cảnh báo, checksum và nơi giữ bằng chứng độc lập.
- Kết quả phục hồi thử và kiểm tra ứng dụng.
- Số thế hệ cần giữ, bản sao ngoài máy và quyền truy cập kho sao lưu.

Bản sao nằm cùng ổ với nguồn trong LAB chỉ phục vụ học tập, không bảo vệ trước hỏng ổ. Bản sao lưu cũng có thể chứa bí mật; nén không thay thế mã hóa và kiểm soát truy cập.

## 6. Chẩn đoán lỗi thường gặp

| Hiện tượng | Kiểm tra trước tiên |
| --- | --- |
| Nội dung đúng nhưng ACL/xattr mất | Tùy chọn đã dùng ở cả lưu và phục hồi; hỗ trợ của nguồn/đích; quyền truy cập namespace |
| Owner khác mong đợi | UID/GID thực tế, quyền tiến trình nhận, quy tắc ánh xạ theo tên hay số |
| Hard link thành hai tệp độc lập | Các tên có cùng nằm trong tập sao lưu; rsync có yêu cầu giữ hard link |
| Symlink bị thay bằng tệp thường | Có bật tùy chọn đi theo liên kết ngoài ý định không |
| Tệp thưa chiếm nhiều dung lượng | Hỗ trợ ở đích và cách tạo bản sao; tách kích thước logic khỏi số khối |
| Có thêm tầng thư mục | Dấu `/` của nguồn rsync hoặc gốc tương đối khi tạo archive |
| Công cụ báo tệp thay đổi hoặc biến mất | Có tiến trình ghi; dừng kết luận thành công và tạo lại mốc nhất quán |
| Phục hồi “thành công” nhưng dịch vụ lỗi | Kiểm tra nội dung ứng dụng, phụ thuộc, tài khoản và chính sách bảo mật, không chỉ quyền tệp |

Không coi mã thoát khác 0 là thành công có điều kiện mà chưa đọc nguyên nhân. Ngay cả mã thoát 0 cũng chưa thay thế việc phục hồi thử.

## 7. Tự đối chiếu

1. Vì sao chỉ thêm `-a` chưa đủ cho hồ sơ giả lập?
2. Có cần số inode của tệp phục hồi trùng số inode nguồn không?
3. Tại sao giữ UID dạng số vẫn có thể cấp quyền cho sai người khi chuyển máy?
4. Vì sao checksum archive và checksum tệp không thay thế kiểm tra ACL?
5. Tại sao một cây rsync được cập nhật thường xuyên không tự cung cấp lịch sử phục hồi?

**Gợi ý:** phân biệt tập thuộc tính yêu cầu, quan hệ hard link, ý nghĩa UID/GID, hai lớp kiểm tra và chính sách lưu nhiều thế hệ.

Điểm kết thúc của một lần sao lưu không phải “đã có tệp ở đích”, mà là có bằng chứng rằng bản đó phục hồi được đúng nội dung và metadata cần thiết trong phạm vi đã công bố.
