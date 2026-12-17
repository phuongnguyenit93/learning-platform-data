# Sao lưu dữ liệu, cấu hình và xác nhận phương án phục hồi

> **Phạm vi:** Ubuntu 24.04 LTS trên máy trạm hoặc máy chủ; ví dụ dùng Bash, GNU Coreutils và rsync 3.x. Bài học chuẩn bị khả năng phục hồi trước cập nhật gói hoặc nâng cấp bản phát hành, không thực hiện nâng cấp. Với bản Ubuntu khác, kiểm tra `man` của công cụ đang cài và tài liệu của ứng dụng trước khi áp dụng.

Trong chương **Cập nhật và nâng cấp**, sao lưu là một điều kiện để quyết định có được bắt đầu thay đổi hay không. Tài liệu nâng cấp Ubuntu yêu cầu sao chép dữ liệu sang vị trí sao lưu để có thể khôi phục khi xảy ra sự cố. [Nguồn: Ubuntu, nâng cấp Ubuntu Server](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/).

Điều cần xác nhận không chỉ là “đã có tệp backup”, mà là: **khôi phục được dữ liệu nào, về thời điểm nào, trên môi trường nào và trong bao lâu**.

## 1. Mục tiêu và các khái niệm cần phân biệt

Sau bài này, bạn có thể:

- Lập danh sách dữ liệu, cấu hình và thông tin dựng lại một hệ thống Ubuntu.
- Chọn cách sao lưu phù hợp với dữ liệu tĩnh, ứng dụng đang ghi và toàn bộ máy.
- Thực hành sao lưu, kiểm tra checksum và khôi phục vào thư mục độc lập.
- Đặt tiêu chí chấp thuận hoặc hoãn nâng cấp dựa trên bằng chứng phục hồi.

| Khái niệm | Ý nghĩa khi chuẩn bị nâng cấp | Điều chưa được bảo đảm |
| --- | --- | --- |
| Sao lưu tệp | Giữ một bản dữ liệu có thể đọc lại độc lập với bản đang dùng | Máy có thể khởi động và dịch vụ chạy đúng |
| Đồng bộ | Làm đích giống nguồn theo quy tắc đã chọn | Giữ được phiên bản trước khi nguồn bị sửa nhầm |
| Snapshot | Giữ trạng thái tại một thời điểm theo cơ chế của lớp lưu trữ hoặc máy ảo | Sống sót khi ổ đĩa, storage pool hoặc tài khoản quản trị bị mất |
| Ảnh hệ thống | Lưu trạng thái rộng hơn, có thể gồm phân vùng và thông tin khởi động tùy công cụ | Tự phục hồi đúng trên mọi phần cứng hoặc mọi kiểu firmware |
| Kiểm tra phục hồi | Dùng bản sao để dựng lại dữ liệu hoặc dịch vụ và đối chiếu kết quả | Bao quát mọi sự cố nếu chỉ kiểm tra một tệp nhỏ |

Một thư mục `backup/` nằm cùng ổ đĩa với dữ liệu gốc có thể giúp sửa nhầm, nhưng không bảo vệ trước hỏng ổ. Một snapshot chưa xuất ra nơi độc lập cũng có giới hạn tương tự. Vì vậy, phải ghi rõ phạm vi sự cố mà từng bản sao chịu được.

### RPO và RTO

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa chấp nhận được, tính theo thời gian. RPO 15 phút nghĩa là kế hoạch phải cho phép phục hồi tới một điểm không cũ hơn 15 phút so với thời điểm sự cố.
- **RTO (Recovery Time Objective):** thời gian gián đoạn tối đa mục tiêu. RTO 2 giờ phải bao gồm lấy bản sao, dựng máy, phục hồi, kiểm thử và mở lại dịch vụ, không chỉ thời gian chép tệp.

Ví dụ độc lập: ứng dụng có RPO 15 phút và RTO 2 giờ. Sự cố lúc 10:00, điểm dữ liệu nhất quán mới nhất là 09:30 thì mất tối đa 30 phút thay đổi, không đạt RPO. Khôi phục tệp hết 20 phút nhưng phải chờ thêm 3 giờ để lấy khóa giải mã cũng không đạt RTO.

Đây là mục tiêu do người phụ trách dịch vụ lựa chọn. Đừng tự coi việc chạy backup hàng ngày là đủ cho mọi hệ thống.

## 2. Lập phạm vi sao lưu theo khả năng dựng lại dịch vụ

Bắt đầu bằng câu hỏi: “Nếu ổ đĩa hệ điều hành mất hoàn toàn, cần những gì để người dùng làm việc trở lại?”. Không mặc định rằng mọi dữ liệu đều ở `/home`.

| Nhóm | Vị trí thường gặp trên Ubuntu | Nội dung phải kiểm tra |
| --- | --- | --- |
| Dữ liệu người dùng | `/home`, thư mục làm việc trên ổ riêng | Tài liệu, mã nguồn chưa đẩy lên máy chủ, tệp ẩn, dữ liệu ứng dụng cá nhân |
| Dữ liệu dịch vụ | `/srv`, `/var/www`, thư mục ứng dụng trong `/opt`, một phần `/var/lib` | Upload, dữ liệu nghiệp vụ, volume và dữ liệu nằm ngoài thư mục cài đặt |
| Cấu hình hệ thống | `/etc` | Netplan, SSH, mount, chính sách quyền, cấu hình dịch vụ và các tệp được include |
| Tùy biến quản trị | `/usr/local`, `/etc/systemd/system`, cấu hình cron/timer | Script vận hành, service override, tác vụ định kỳ và tài khoản chạy chúng |
| Danh tính và bí mật | Cơ sở tài khoản cục bộ, kho khóa, chứng chỉ, cấu hình xác thực ứng dụng | UID/GID, quyền đọc, khóa giải mã và cách lấy lại bí mật hợp lệ |
| Môi trường phần mềm | Kho APT, gói đã cài, gói hold, ứng dụng Snap nếu có | Phiên bản, kiến trúc, nguồn cài và phụ thuộc ngoài kho Ubuntu |
| Lưu trữ và khởi động | Sơ đồ đĩa, UUID, `/etc/fstab`, `/etc/crypttab`, EFI/boot theo thiết kế | Đĩa nào chứa dữ liệu, thứ tự mount, mã hóa và phương án khởi động cứu hộ |

Đường dẫn trong bảng là điểm bắt đầu khảo sát, không phải danh sách có thể chép máy móc cho mọi máy. Ví dụ, cơ sở dữ liệu có thể dùng tablespace trên ổ khác; dữ liệu container có thể nằm trong volume riêng; thư mục home có thể chưa được giải mã khi chạy backup.

**Cấu hình cũng có thể chứa dữ liệu nhạy cảm.** Netplan có thể chứa thông tin Wi-Fi, APT có thể chứa thông tin xác thực kho, còn cấu hình dịch vụ có thể chứa mật khẩu. Bảo vệ cả payload, nhật ký và bản kiểm kê. Không đưa chúng vào kho Git công khai hoặc gửi vào hệ thống hỗ trợ không phù hợp.

Không dùng bản sao `/etc` cũ để ghi đè toàn bộ `/etc` của bản Ubuntu mới. Cú pháp cấu hình, tên interface và giá trị mặc định có thể thay đổi. Khi dựng lại, đối chiếu và phục hồi có chọn lọc, rồi chạy kiểm tra của dịch vụ.

## 3. Chuẩn bị đích sao lưu và các thế hệ bản sao

Thiết kế tối thiểu nên trả lời được năm câu hỏi:

1. **Độc lập ở đâu?** Có ít nhất một bản sao ngoài máy hoặc ngoài hệ lưu trữ đang nâng cấp; xác định cả rủi ro mất tài khoản truy cập.
2. **Giữ được phiên bản nào?** Dùng các thế hệ có thời điểm rõ ràng, giữ lại bản trước nâng cấp thay vì liên tục ghi đè một đích duy nhất.
3. **Ai được sửa hoặc xóa?** Hạn chế quyền; cân nhắc bản offline hoặc cơ chế bất biến đã cấu hình và thử nghiệm.
4. **Mã hóa và mở khóa thế nào?** Mã hóa bản sao nhạy cảm khi lưu và truyền; giữ khóa phục hồi ở nơi độc lập, người được giao có thể lấy khi máy chính hỏng.
5. **Đã xác minh đích thật chưa?** Kiểm tra filesystem đang mount, dung lượng và quyền ghi trước khi chạy.

Quy tắc 3-2-1 là một cách tổ chức dễ nhớ: ba bản tính cả dữ liệu gốc, trên hai loại phương tiện, với một bản ngoài địa điểm chính. Tuy nhiên, cần kiểm tra các điểm hỏng chung: ba thư mục trên cùng một ổ không tạo ra ba miền bảo vệ.

Với đích đã được quản trị viên xác định là `/mnt/backup`, các lệnh chỉ đọc sau giúp kiểm tra trước:

```bash
findmnt --target /mnt/backup
df -h /mnt/backup
df -i /mnt/backup
```

Đối chiếu cột nguồn mount với đúng thiết bị hoặc tài nguyên mạng dự kiến. Nếu `findmnt` cho thấy filesystem gốc thay vì ổ backup, dừng lại: thao tác có thể ghi vào ổ hệ điều hành khi mount sao lưu bị thiếu. Có đủ dung lượng vẫn chưa chứng minh đó là đúng đích.

Không tự động bỏ bản sao cũ ngay sau khi một job mới trả về thành công. Chỉ áp dụng chính sách lưu giữ sau khi đã kiểm tra thế hệ mới và vẫn còn các điểm phục hồi cần thiết.

## 4. Ghi nhận hiện trạng trước thay đổi

Đoạn dưới chỉ thu thập thông tin và ghi vào một thư mục mới trong home. Nó không cập nhật gói, thay cấu hình hay sao lưu dữ liệu dịch vụ. Chạy bằng tài khoản hiện tại trong Bash:

```bash
(
  set -euo pipefail
  umask 077
  RECORD=$(mktemp -d "$HOME/pre-upgrade.XXXXXX")

  date -Is > "$RECORD/captured-at.txt"
  cat /etc/os-release > "$RECORD/os-release.txt"
  uname -r > "$RECORD/kernel.txt"
  dpkg --print-architecture > "$RECORD/architecture.txt"
  dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n' \
    > "$RECORD/packages.tsv"
  apt-mark showmanual > "$RECORD/apt-manual.txt"
  apt-mark showhold > "$RECORD/apt-hold.txt"
  lsblk --fs > "$RECORD/filesystems.txt"
  findmnt --real > "$RECORD/mounts.txt"
  ip -brief address > "$RECORD/ip-addresses.txt"
  ip route > "$RECORD/routes.txt"
  systemctl list-unit-files --state=enabled --no-pager \
    > "$RECORD/enabled-unit-files.txt"

  if command -v snap >/dev/null 2>&1; then
    snap list > "$RECORD/snaps.txt"
  fi
  printf 'Thu muc kiem ke: %s\n' "$RECORD"
)
```

`packages.tsv` ghi trạng thái trong cơ sở dữ liệu dpkg, vì vậy phải đọc cả cột trạng thái thay vì coi mọi dòng đều là gói đang cài hoàn chỉnh. `apt-mark showmanual` liệt kê gói được đánh dấu cài thủ công; nó không nhất thiết là lịch sử chính xác các lệnh người dùng đã gõ. `showhold` giúp ghi nhận gói bị giữ phiên bản. [Nguồn: dpkg-query của Debian](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html), [apt-mark của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/apt-mark.8.html).

Bổ sung vào hồ sơ:

- Cấu hình kho APT trong `/etc/apt`, gồm cả tệp `.list`, `.sources` và vị trí khóa tin cậy tùy biến; phân loại riêng bí mật truy cập kho.
- Phiên bản ứng dụng, plugin, runtime, cơ sở dữ liệu và đường dẫn dữ liệu thực tế.
- Tài khoản dịch vụ, UID/GID và yêu cầu quyền sở hữu cần phục hồi.
- Cách truy cập console hoặc môi trường cứu hộ khi SSH hay mạng chưa hoạt động.

Danh sách gói không chứa nội dung `/etc`, dữ liệu nghiệp vụ hay toàn bộ gói `.deb`. Nó cũng không bảo đảm kho còn cung cấp phiên bản cũ. Không coi tệp kiểm kê hoặc `/var/cache/apt/archives` là phương án phục hồi hoàn chỉnh.

Đưa hồ sơ này vào bộ sao lưu được bảo vệ, không chỉ để trên máy sắp nâng cấp.

## 5. Bảo đảm dữ liệu nhất quán trước khi sao chép

Một bản sao đủ tệp vẫn có thể không dùng được nếu được lấy khi ứng dụng đang thay đổi nhiều tệp liên quan.

### Dữ liệu tĩnh

Với tài liệu hoặc cấu hình không đổi trong lúc chép, có thể sao lưu ở mức tệp. Tạm ngừng trình chỉnh sửa, tác vụ triển khai hoặc công cụ khác có thể ghi đồng thời. Ghi lại mốc thời gian của bộ dữ liệu.

### Dữ liệu đang hoạt động

Chọn phương pháp phù hợp với ứng dụng:

- Dừng các tác nhân ghi trong cửa sổ bảo trì rồi chụp một trạng thái đã đóng sạch, nếu ứng dụng cho phép.
- Dùng cơ chế dump hoặc backup online chính thức của cơ sở dữ liệu và xác minh đủ thành phần phụ thuộc.
- Dùng snapshot phối hợp với ứng dụng theo quy trình được hỗ trợ, không mặc định snapshot filesystem là nhất quán ở mức nghiệp vụ.

Ví dụ, PostgreSQL 16 phân biệt SQL dump, sao lưu mức filesystem và lưu trữ liên tục. Sao chép thông thường thư mục dữ liệu khi máy chủ đang chạy không thay thế được quy trình backup phù hợp. [Nguồn: PostgreSQL 16, Backup and Restore](https://www.postgresql.org/docs/16/backup.html), [File System Level Backup](https://www.postgresql.org/docs/16/backup-file.html).

Ứng dụng có cả cơ sở dữ liệu và tệp upload cần một ranh giới nhất quán chung. Nếu dump chứa bản ghi tham chiếu tới ảnh chưa được chép, phục hồi hai thành phần riêng lẻ thành công vẫn có thể làm hỏng nghiệp vụ.

Với ứng dụng Snap, kiểm tra phạm vi dữ liệu được cơ chế snapshot của Snap bảo vệ và các dữ liệu nằm ngoài phạm vi đó. Snapshot dữ liệu Snap không phải ảnh toàn bộ Ubuntu. [Nguồn: tài liệu Snap, Create data snapshots](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/).

## 6. Ví dụ thực hành an toàn: phục hồi một bộ dữ liệu giả

### 6.1. Tình huống và giới hạn

Bạn có một ứng dụng giả gồm:

- `config/app.conf`: cấu hình cổng `8080`, quyền tệp `640`.
- `data/items.csv`: hai bản ghi và một dòng tiêu đề.
- `.lab-note`: tệp ẩn để kiểm tra việc không bỏ sót tệp bắt đầu bằng dấu chấm.

Mục tiêu là tạo bản sao, làm sai cấu hình nguồn rồi phục hồi vào **thư mục mới**, không ghi lên nguồn. Tất cả nằm dưới một thư mục tạm mới trong `/tmp`; không cần `sudo`, không động vào `/etc` hay dịch vụ thật.

> Đây là bài tập về thao tác và kiểm chứng. Nguồn, bản sao và bản phục hồi cùng nằm trong `/tmp`, có thể bị dọn tự động và không bảo vệ trước hỏng ổ. Không dùng cách bố trí này làm bản sao lưu sản xuất.

Cần có `rsync`, `sha256sum` và `stat`. Nếu thiếu, dừng lab và chuẩn bị công cụ theo quy trình cài gói của môi trường; không tự bắt đầu nâng cấp để chạy ví dụ.

### 6.2. Thực hiện trong Bash

Chạy cả khối dưới trong cùng một lần. Các biến và chế độ dừng khi lỗi được giới hạn trong subshell:

```bash
(
  set -euo pipefail
  umask 077
  for tool in rsync sha256sum stat; do
    command -v "$tool" >/dev/null 2>&1 || {
      printf 'Thieu cong cu: %s\n' "$tool" >&2
      exit 1
    }
  done

  LAB=$(mktemp -d /tmp/linux-backup-lab.XXXXXX)
  SOURCE="$LAB/source"
  BACKUP="$LAB/backup"
  RESTORE="$LAB/restore-test"
  mkdir -p "$SOURCE/config" "$SOURCE/data" \
           "$BACKUP/payload" "$RESTORE"
  printf 'Thu muc lab: %s\n' "$LAB"

  printf 'port=8080\nmode=stable\n' > "$SOURCE/config/app.conf"
  printf 'id,name\n1,alpha\n2,beta\n' > "$SOURCE/data/items.csv"
  printf 'du lieu gia, khong co bi mat\n' > "$SOURCE/.lab-note"
  chmod 640 "$SOURCE/config/app.conf"

  # Nguồn không thay đổi trong lúc lập manifest và sao chép.
  (
    cd "$SOURCE"
    sha256sum .lab-note config/app.conf data/items.csv \
      > "$BACKUP/SHA256SUMS"
  )
  rsync -a -- "$SOURCE/" "$BACKUP/payload/"
  (
    cd "$BACKUP/payload"
    sha256sum --check "$BACKUP/SHA256SUMS"
  )

  # Chỉ làm sai tệp giả trong thư mục source của lab.
  printf 'port=0\nmode=broken\n' > "$SOURCE/config/app.conf"

  START=$(date +%s)
  # Xem trước rồi phục hồi vào thư mục thử riêng.
  rsync -ani -- "$BACKUP/payload/" "$RESTORE/"
  rsync -a -- "$BACKUP/payload/" "$RESTORE/"
  (
    cd "$RESTORE"
    sha256sum --check "$BACKUP/SHA256SUMS"
  )
  test "$(stat -c '%a' "$RESTORE/config/app.conf")" = 640
  grep -Fxq 'port=8080' "$RESTORE/config/app.conf"
  test "$(wc -l < "$RESTORE/data/items.csv")" -eq 3
  END=$(date +%s)

  printf 'PASS: noi dung, quyen 640 va du lieu gia dung yeu cau.\n'
  printf 'Thoi gian phuc hoi va kiem tra tep: %s giay\n' "$((END-START))"
  printf 'Ban sao: %s\nBan phuc hoi: %s\n' "$BACKUP" "$RESTORE"
)
```

### 6.3. Đọc kết quả

Kết quả mong đợi:

1. Kiểm tra bản sao in `OK` cho cả ba tệp.
2. Lệnh xem trước hiển thị các mục cần tạo trong thư mục phục hồi còn trống.
3. Kiểm tra bản phục hồi tiếp tục in `OK` cho ba tệp.
4. Chỉ khi các phép kiểm tra còn lại thành công mới in dòng `PASS`.

Tệp nguồn vẫn chứa `port=0`, còn tệp phục hồi chứa `port=8080`. Đây là bằng chứng dữ liệu phục hồi được lấy từ bản sao trước khi sửa nhầm, không phải từ trạng thái nguồn hiện tại.

Ý nghĩa các lựa chọn rsync:

- Dấu `/` cuối `"$SOURCE/"` yêu cầu chép **nội dung** thư mục vào đích.
- `-a` dùng chế độ archive; việc bảo toàn owner/group còn phụ thuộc quyền thực thi.
- `-n` là chạy thử, không chép dữ liệu; `-i` hiển thị thay đổi dự kiến.

Không suy rộng `-a` thành “giữ mọi metadata”. ACL, extended attributes và quan hệ hard link cần các lựa chọn riêng cùng filesystem và quyền phù hợp. [Nguồn: rsync upstream, Usage và các tùy chọn](https://download.samba.org/pub/rsync/rsync.1).

`sha256sum --check` đọc danh sách checksum và kiểm tra nội dung tệp. Nó không xác nhận owner, quyền truy cập hay khả năng khởi động ứng dụng; vì vậy lab có kiểm tra quyền riêng. Nếu kẻ khác có thể sửa cả payload lẫn manifest, checksum đặt cạnh bản sao không chứng minh được nguồn gốc đáng tin. [Nguồn: sha256sum của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/sha256sum.1.html).

Số giây in ra chỉ đo khôi phục và kiểm tra vài tệp giả. Nó không phải RTO của máy chủ. Lab cũng chưa kiểm tra ACL, UID/GID của tài khoản dịch vụ, dữ liệu cơ sở dữ liệu hoặc khả năng boot.

## 7. Chuyển từ thử tệp sang phương án phục hồi hệ thống

Với máy thật, lập runbook ngắn nhưng đủ để người được phân công làm theo mà không phụ thuộc máy đang hỏng.

### 7.1. Nội dung bắt buộc của runbook

| Mục | Câu trả lời cần ghi trước khi nâng cấp |
| --- | --- |
| Định danh | Máy, dịch vụ, bản Ubuntu hiện tại, phiên bản ứng dụng và mã bộ backup |
| Điểm phục hồi | Thời điểm dữ liệu nhất quán, RPO và thay đổi có thể mất sau điểm đó |
| Nơi lấy bản sao | Thiết bị hoặc kho lưu trữ, cách truy cập và kiểm tra đúng thế hệ |
| Bí mật | Người có quyền lấy khóa, cách mở kho và cách kiểm tra khi máy chính không dùng được |
| Môi trường đích | Máy dự phòng, dung lượng, kiến trúc, firmware, mạng và runtime tương thích |
| Thứ tự phục hồi | Dựng nền tảng, danh tính/quyền, dữ liệu, cấu hình, dịch vụ và kiểm thử |
| Tiêu chí đạt | Các phép kiểm tra kỹ thuật và nghiệp vụ, người xác nhận |
| Quyết định quay lại | Điều kiện kích hoạt, người ra quyết định, thời hạn đủ để đạt RTO |

### 7.2. Diễn tập trên môi trường cô lập

1. Dựng máy thử có nền tảng tương thích với bản sao. Không dùng chung địa chỉ IP hay nhận lưu lượng sản xuất.
2. Chặn tác vụ tự động có thể gửi email, thanh toán, gọi webhook, chạy đồng bộ hoặc ghi ngược vào hệ thống thật.
3. Lấy bản sao bằng đúng cách sẽ dùng khi sự cố xảy ra, gồm cả tải từ xa và giải mã.
4. Phục hồi danh tính và quyền cần thiết; kiểm tra UID/GID thay vì chỉ so tên tài khoản.
5. Khôi phục dữ liệu theo quy trình của ứng dụng, rồi áp dụng cấu hình đã đối chiếu với phiên bản đang dựng.
6. Kiểm tra dịch vụ khởi động, đăng nhập, đọc dữ liệu và một luồng nghiệp vụ thử an toàn. Với cơ sở dữ liệu, kiểm tra phục hồi và tính hợp lệ của dữ liệu, không chỉ kích thước dump.
7. Ghi thời gian từ lúc bắt đầu xử lý đến khi dịch vụ được xác nhận sẵn sàng; so với RTO.

Ubuntu cũng nhấn mạnh rằng đọc danh sách tệp trong archive chưa thay cho thử phục hồi một tệp. Với dịch vụ quan trọng, mở rộng phép thử đó thành dựng lại dịch vụ. [Nguồn: Ubuntu, Restoring from the archive](https://ubuntu.com/os/docs/latest/how-to/storage/backups/back-up-using-shell-scripts/#restoring-from-the-archive).

### 7.3. Khi thật sự cần quay lại

Ngăn hai bản dịch vụ cùng nhận ghi. Bảo toàn hiện trạng lỗi và log cần điều tra; xác định những thay đổi mới phát sinh sau điểm backup trước khi quay về dữ liệu cũ.

Nâng cấp bản phát hành có thể đồng thời đổi gói, cấu hình và định dạng dữ liệu ứng dụng. Không coi hạ phiên bản bằng APT là thao tác hoàn tác tổng quát. Phương án quay lại thường là phục hồi ảnh/snapshot đã kiểm chứng hoặc dựng lại môi trường cũ rồi khôi phục dữ liệu tương thích.

Nếu phiên bản ứng dụng mới đã chuyển đổi schema, cần phương án riêng cho dữ liệu sau chuyển đổi. “Có backup trước nâng cấp” không tự giải quyết việc giữ các giao dịch đã phát sinh sau đó.

## 8. Các lỗi khiến bản sao tồn tại nhưng không phục hồi được

| Hiện tượng hoặc cách làm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Đích mount chưa sẵn sàng | Backup ghi vào ổ gốc, không ra nơi độc lập | Xác nhận nguồn mount, quyền và dung lượng trước khi chạy |
| Đồng bộ đè lên cùng một thế hệ | Lỗi hoặc dữ liệu bị mã hóa có thể lan sang bản sao | Giữ các thế hệ, bảo vệ bản trước thay đổi |
| Dùng `*` để chọn tệp trong shell | Có thể bỏ sót tệp ẩn | Kiểm tra phạm vi; lab chép cả nội dung thư mục |
| Chỉ nhìn log “job started” | Job có thể lỗi hoặc chưa kết thúc | Kiểm tra mã thoát, log hoàn tất và kết quả kiểm chứng |
| Copy database đang ghi như tệp tĩnh | Bản sao không nhất quán | Dùng quy trình backup ứng dụng hỗ trợ |
| Có dữ liệu nhưng thiếu khóa giải mã | Không đọc được bản sao khi cần | Thử lấy khóa và giải mã trong diễn tập |
| Nội dung đúng nhưng quyền sai | Dịch vụ không đọc được hoặc lộ dữ liệu | Kiểm tra mode, owner/group, ACL và xattr cần thiết |
| Restore trực tiếp lên hệ thống đang chạy | Ghi đè nhầm, trộn dữ liệu cũ/mới | Phục hồi thử ở nơi riêng, chuẩn bị chuyển đổi có kiểm soát |
| Chỉ kiểm tra vài tệp sau khi backup đầy đủ | Bỏ sót lỗi ứng dụng, mount hoặc boot | Diễn tập tương xứng với mục tiêu phục hồi đã cam kết |

Trong lab không dùng `--delete`. Khi áp dụng rsync ở nơi khác, đừng thêm tùy chọn xóa hoặc đảo chiều nguồn/đích chỉ để làm kết quả “trông giống nhau”. Sai đích có thể làm mất dữ liệu cần giữ.

## 9. Cổng quyết định: được nâng cấp hay phải hoãn?

Chỉ chấp thuận bắt đầu khi có bằng chứng cho các mục sau:

- [ ] Phạm vi dữ liệu và cấu hình đã được người phụ trách xác nhận, gồm volume và ổ mount riêng.
- [ ] Bản sao trước thay đổi có mã/thời điểm rõ ràng và đạt yêu cầu RPO.
- [ ] Đã đọc được bản sao độc lập với máy chính, lấy được khóa nếu có mã hóa.
- [ ] Cơ chế sao lưu bảo đảm nhất quán cho ứng dụng đang ghi.
- [ ] Có hồ sơ dựng lại Ubuntu, phần mềm, mạng, danh tính và quyền.
- [ ] Đã thử phục hồi với tiêu chí nội dung, metadata và nghiệp vụ phù hợp.
- [ ] Thời gian diễn tập cùng phần dự phòng hợp lý nằm trong RTO.
- [ ] Có đường truy cập cứu hộ, người quyết định quay lại và thời điểm phải quyết định.
- [ ] Bản trước nâng cấp được giữ cho tới khi hệ thống mới được nghiệm thu theo chính sách.

Nếu chỉ thiếu một phép thử quan trọng, ghi rõ **chưa xác nhận phục hồi** thay vì đánh dấu backup “an toàn”. Với dịch vụ không chấp nhận mất dữ liệu, việc hoãn thay đổi tốt hơn bắt đầu trên một giả định chưa được kiểm chứng.

Mẫu ghi nhận kết quả:

```text
Máy/dịch vụ: ...
Bản Ubuntu và phiên bản ứng dụng nguồn: ...
Mã bộ sao lưu và vị trí lưu độc lập: ...
Điểm dữ liệu nhất quán: ...
RPO/RTO mục tiêu: ...
Môi trường diễn tập và phạm vi thử: ...
Kết quả checksum, metadata và kiểm tra nghiệp vụ: ...
Thời gian phục hồi đo được và phần chưa đo: ...
Giới hạn còn lại: ...
Quyết định: CHẤP THUẬN / HOÃN
Người xác nhận và thời điểm: ...
```

## 10. Tự kiểm tra

### Câu hỏi

1. Sau khi chạy rsync thành công vào một thư mục khác trên cùng ổ, đã đủ điều kiện nâng cấp máy chủ chưa?
2. Manifest báo `OK` cho mọi tệp nhưng ứng dụng báo không có quyền đọc dữ liệu. Kiểm tra nào còn thiếu?
3. Mất 10 phút phục hồi tệp và 140 phút dựng lại máy, kiểm thử. Với RTO 2 giờ, kết quả có đạt không?
4. Vì sao cần giữ cả dữ liệu và cấu hình, thay vì chỉ xuất danh sách gói APT?

### Gợi ý đối chiếu

1. Chưa. Cần bản sao trong miền lỗi độc lập, dữ liệu nhất quán và phép thử phục hồi tương xứng với dịch vụ.
2. Kiểm tra owner/group, UID/GID, mode và các ACL/xattr liên quan; checksum chỉ kiểm tra nội dung.
3. Không. Tổng 150 phút vượt mục tiêu 120 phút, dù riêng thao tác chép tệp nhanh.
4. Danh sách gói hỗ trợ dựng lại phần mềm nhưng không chứa dữ liệu nghiệp vụ, cấu hình tùy biến hay bí mật cần để vận hành.

## Kết luận

Một phương án phục hồi đáng tin cần đủ dữ liệu, đúng trạng thái, được bảo vệ độc lập và đã được thử. Trước cập nhật hoặc nâng cấp Ubuntu, hãy quyết định dựa trên kết quả phục hồi đo được, không chỉ sự tồn tại của tệp sao lưu.

