# Khôi phục tệp, thư mục và quyền truy cập từ bản sao

## Mục tiêu và phạm vi

Trong chương **Sao lưu và phục hồi** của module **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn phục hồi dữ liệu đã được phép quản trị trên Ubuntu. Trọng tâm không phải chỉ “chép tệp trở lại”, mà là đưa đúng nội dung, cấu trúc thư mục và quyền truy cập về trạng thái đã chọn.

Sau bài học, bạn có thể:

- Khôi phục một tệp, một nhánh thư mục hoặc toàn bộ cây dữ liệu từ bản sao.
- Phân biệt quyền `rwx`, chủ sở hữu, nhóm, ACL và thuộc tính mở rộng.
- Phục hồi vào nơi kiểm tra riêng trước khi thay thế dữ liệu đang sử dụng.
- Chứng minh kết quả bằng nội dung, metadata và phép thử truy cập phù hợp.

Bài thực hành dùng dữ liệu tự tạo, tài khoản thường và thư mục mới trong home. Không dùng dữ liệu thật, không cần `sudo`, không ghi vào `/etc`, `/var` hoặc thư mục dịch vụ. Đây là phục hồi ở cấp tệp; không thay cho quy trình phục hồi cơ sở dữ liệu, hệ điều hành không khởi động được hoặc toàn bộ máy chủ.

## 1. Một bản phục hồi đúng gồm những gì?

| Thành phần | Câu hỏi phải trả lời |
| --- | --- |
| Nội dung | Đây có đúng phiên bản cần lấy lại không? Tệp có đầy đủ byte không? |
| Cấu trúc | Đường dẫn, thư mục rỗng và tệp ẩn có còn đúng không? |
| Loại đối tượng | Đó là tệp thường, thư mục hay liên kết tượng trưng? |
| Danh tính | UID/GID có thuộc đúng người dùng và nhóm trên máy đích không? |
| Quyền | Mode, ACL truy cập và ACL mặc định có đúng chính sách không? |
| Thuộc tính bổ sung | Thuộc tính mở rộng nào cần giữ, thuộc tính nào phải xem xét lại? |
| Khả năng sử dụng | Người dùng hoặc tiến trình được phép có đọc/ghi được đúng mức không? |

Tệp `report.txt` có nội dung chính xác nhưng bị mở quyền cho mọi người vẫn là một kết quả sai. Ngược lại, mode `640` đúng nhưng chủ sở hữu là tài khoản khác cũng có thể khiến dịch vụ không đọc được tệp.

Với thư mục, quyền `x` cho phép đi qua đường dẫn; chỉ có quyền đọc ở tệp cuối chưa đủ. Vì vậy, cần xét cả những thư mục cha, không chỉ chạy `ls -l` trên tệp vừa phục hồi.

### Những giới hạn cần hiểu

- Công cụ phục hồi không thể tái tạo ACL hoặc thuộc tính mà bản sao chưa từng lưu.
- Phục hồi tệp không có nghĩa là phục hồi nguyên trạng mọi thời gian. `mtime` là thời gian sửa nội dung; `ctime` là thời gian thay đổi trạng thái inode và thường thay đổi khi phục hồi.
- Một ảnh chụp tệp của cơ sở dữ liệu đang ghi có thể không nhất quán về nghiệp vụ dù từng tệp đọc được.
- Bản sao sau thời điểm tệp đã hỏng không tự trở thành bản tốt. Phải chọn đúng điểm phục hồi.
- Một checksum mới tính từ tệp đã hỏng chỉ mô tả tệp hỏng đó, không chứng minh trạng thái trước sự cố.

## 2. Quy trình phục hồi an toàn

```text
Xác định phạm vi và phiên bản
          |
Kiểm tra nguồn bản sao và khả năng đọc
          |
Liệt kê thành viên, xác nhận đường dẫn
          |
Giải nén vào thư mục riêng, quyền hạn chế
          |
Kiểm tra nội dung + metadata + truy cập
          |
Lưu trạng thái hiện tại, kiểm soát tiến trình ghi
          |
Đưa dữ liệu đã duyệt vào nơi sử dụng
          |
Kiểm tra lại và giữ đường quay lui
```

### 2.1. Trước khi ghi bất kỳ dữ liệu nào

1. Xác nhận tên tệp, thư mục, thời điểm và lý do cần phục hồi.
2. Bảo vệ bản sao gốc khỏi bị sửa. Không dùng nó làm nơi làm việc.
3. Kiểm tra checksum theo bảng kê đã lưu từ trước, nếu có. Xác nhận riêng nguồn gốc hoặc chữ ký; checksum đi cùng một archive không đáng tin không chứng minh tính xác thực.
4. Liệt kê archive, kiểm tra tên và loại đối tượng. Chú ý đường dẫn tuyệt đối, thành phần `..`, liên kết trỏ ra ngoài phạm vi và các tệp đặc biệt không mong đợi.
5. Chọn một thư mục mới, trống, không cho người khác ghi vào. Không giải nén thử ngay vào home hiện hữu hoặc thư mục dịch vụ.

GNU khuyến nghị giải nén archive không đáng tin vào thư mục trống riêng. Việc đọc danh sách thành viên chỉ là bước kiểm tra, không biến archive thành an toàn. Không dùng quyền quản trị hoặc bật tùy chọn giữ đường dẫn tuyệt đối để “thử cho chạy”. Xem [GNU tar, chương Reliability and Security](https://www.gnu.org/software/tar/manual/tar.pdf#page=197).

### 2.2. Trước khi thay thế dữ liệu đang sử dụng

Phải biết ai đang ghi vào đích, dữ liệu hiện tại có cần giữ không và có thể quay lui bằng cách nào. Với dịch vụ đang chạy, dùng quy trình dừng ghi hoặc chế độ bảo trì phù hợp với ứng dụng. Không suy ra rằng một lệnh chép đệ quy là giao dịch nguyên tử cho cả cây thư mục.

Không ghi đè chỉ vì bản sao có thời gian cũ hơn. Một tệp hiện tại mới hơn có thể chứa công việc hợp lệ vừa phát sinh. Cần quyết định rõ: thay thế, giữ cả hai phiên bản hay hợp nhất theo nghiệp vụ.

## 3. Quyền truy cập: cần giữ gì, cần ánh xạ gì?

### 3.1. Mode và umask

Các bit `rwx` cho chủ sở hữu, nhóm và người khác là lớp quyền cơ bản. Khi giải nén với người dùng thường, `umask` có thể làm quyền kết quả khác archive. Với GNU tar, `--same-permissions`, viết ngắn `-p`, yêu cầu áp dụng mode đã ghi trong archive. `--no-same-owner` dùng danh tính của người giải nén thay vì cố lấy chủ sở hữu cũ. Hai tùy chọn giải quyết hai việc khác nhau. Xem [GNU tar(1), Handling of file attributes](https://man7.org/linux/man-pages/man1/tar.1.html).

Không dùng `chmod -R 777` để chữa lỗi phục hồi. Cách đó làm mất phân biệt giữa tệp bí mật, tệp dùng chung và thư mục; đồng thời có thể thay đổi hiệu lực của ACL.

### 3.2. UID/GID và chủ sở hữu

Linux kiểm soát quyền dựa trên ID số. Tên giống nhau trên hai máy không bảo đảm UID/GID giống nhau; một UID cũ cũng có thể thuộc người khác trên máy mới.

Trước khi phục hồi nguyên chủ sở hữu trên máy khác, phải đối chiếu bảng ánh xạ danh tính. `id` và `getent passwd`/`getent group` giúp kiểm tra danh tính cục bộ hoặc từ nguồn danh bạ đã cấu hình.

`--numeric-owner` của tar yêu cầu dùng UID/GID số thay cho ánh xạ tên khi đọc archive. Nó không tạo tài khoản, không xác nhận ý nghĩa của ID và không giải quyết mọi ID nằm trong ACL. Phục hồi chủ sở hữu tùy ý thường cần quyền quản trị. Bài thực hành cố ý không làm việc này. Tham khảo [GNU tar(1), owner và numeric-owner](https://man7.org/linux/man-pages/man1/tar.1.html).

### 3.3. ACL và thuộc tính mở rộng

ACL có thể cấp quyền cho người dùng hoặc nhóm cụ thể ngoài ba nhóm quyền cơ bản. ACL mặc định ở thư mục điều khiển ACL kế thừa của đối tượng được tạo sau đó. ACL mask giới hạn quyền hiệu lực của các mục chịu mask; vì vậy một mục ACL hiển thị `rw-` chưa chắc có quyền ghi hiệu lực. Dùng `getfacl` để đọc đầy đủ thay vì chỉ suy từ `ls`. Xem [Ubuntu getfacl(1)](https://manpages.ubuntu.com/manpages/noble/man1/getfacl.1.html).

Với GNU tar, phải bật `--acls` và `--xattrs` khi tạo lẫn khi đọc bản sao nếu muốn dùng các lớp metadata tương ứng. `--xattrs` khi giải nén mặc định chỉ chọn namespace `user`; không được diễn giải nó thành “mọi nhãn bảo mật đều đã trở lại”. Thuộc tính `security.*`, file capabilities và nhãn của cơ chế bảo mật cần đánh giá theo hệ thống đích, không bật khôi phục tất cả một cách máy móc. Xem [GNU tar, Extended File Attributes](https://www.gnu.org/software/tar/manual/tar.pdf#page=82).

Đích phục hồi phải hỗ trợ metadata cần giữ. Một ổ đĩa ngoài có thể lưu archive như một tệp bình thường nhưng lại không hỗ trợ ACL khi giải nén trực tiếp lên filesystem của nó. Nếu nhận lỗi `Operation not supported`, dừng và chọn đích thích hợp; không bỏ tùy chọn rồi coi như đã phục hồi đầy đủ.

## 4. Thực hành: phục hồi cây dữ liệu tổng hợp trên Ubuntu

### 4.1. Điều kiện và dữ kiện

Dùng terminal **Bash** trên Ubuntu với home nằm trên filesystem Linux hỗ trợ ACL và thuộc tính `user.*`. Cần các lệnh `tar`, `sha256sum`, `stat`, `find`, `diff`, `getfacl`, `setfacl`, `getfattr` và `setfattr`. Hai cặp cuối thường được cung cấp bởi các gói `acl` và `attr`.

Nếu thiếu công cụ hoặc filesystem không đáp ứng điều kiện, chuẩn bị môi trường qua quy trình quản trị của bạn trước khi chạy bài. Không bỏ qua lỗi ACL/xattr.

Toàn bộ nội dung dưới đây là dữ liệu minh họa:

| Đối tượng | Trạng thái muốn phục hồi |
| --- | --- |
| `project/docs/guide.txt` | Nội dung `Huong dan phien ban 1`, mode `640`, ACL đọc cho UID minh họa `42424` |
| `project/private/sample.txt` | Chuỗi `DU_LIEU_GIA_LAP_KHONG_PHAI_BI_MAT`, mode `600` |
| `project/.settings` | Tệp ẩn có nội dung `profile=training`, mode `600` |
| `project/latest-guide` | Symlink tương đối trỏ đến `docs/guide.txt` |
| `user.lesson` trên `guide.txt` | Giá trị `linux-restore-lab` |

UID `42424` chỉ là giá trị minh họa cho một mục ACL. Bài không tạo tài khoản, không khẳng định UID đó chưa tồn tại và không dùng nó để chứng minh quyền truy cập thực tế. Thư mục gốc do `mktemp` tạo là riêng tư.

### 4.2. Tạo dữ liệu và bản sao kiểm soát được

Chạy các khối theo thứ tự trong cùng terminal. Biến `LAB` phải được giữ nguyên. Khối lệnh chính chạy trong subshell với chế độ dừng khi có lỗi, không thay đổi tùy chọn của shell bên ngoài.

```bash
LAB=$(mktemp -d "$HOME/linux-restore.XXXXXX")

(
  set -euo pipefail
  test -n "$LAB"
  test -d "$LAB"

  mkdir -p "$LAB/source/project/docs" "$LAB/source/project/private"
  mkdir "$LAB/backup" "$LAB/stage"

  printf 'Huong dan phien ban 1\n' > "$LAB/source/project/docs/guide.txt"
  printf 'DU_LIEU_GIA_LAP_KHONG_PHAI_BI_MAT\n' \
    > "$LAB/source/project/private/sample.txt"
  printf 'profile=training\n' > "$LAB/source/project/.settings"
  ln -s docs/guide.txt "$LAB/source/project/latest-guide"

  chmod 750 "$LAB/source/project" "$LAB/source/project/docs"
  chmod 700 "$LAB/source/project/private"
  chmod 640 "$LAB/source/project/docs/guide.txt"
  chmod 600 "$LAB/source/project/private/sample.txt"
  chmod 600 "$LAB/source/project/.settings"

  setfacl -m u:42424:r-- "$LAB/source/project/docs/guide.txt"
  setfattr -n user.lesson -v linux-restore-lab \
    "$LAB/source/project/docs/guide.txt"

  (
    cd "$LAB/source"
    sha256sum project/docs/guide.txt project/private/sample.txt \
      project/.settings > "$LAB/backup/files.sha256"
    getfacl -R -n project > "$LAB/backup/permissions.acl"
    find project -exec stat -c '%n|%F|%a|%u|%g|%Y' {} + \
      | LC_ALL=C sort > "$LAB/backup/metadata.txt"
    getfattr --only-values -n user.lesson project/docs/guide.txt \
      > "$LAB/backup/user-lesson.value"
  )

  tar --create --format=posix --acls --xattrs \
    --file="$LAB/backup/project.tar" \
    --directory="$LAB/source" project

  (
    cd "$LAB/backup"
    sha256sum project.tar > project.tar.sha256
  )

  printf 'Da tao ban sao tai: %s\n' "$LAB/backup"
)
```

Archive nằm ngoài cây `source/project` nên không tự đưa chính nó vào bản sao. Tên thành viên được lưu tương đối từ `project/`. Lệnh `getfacl -n` lưu danh tính dưới dạng số; bản ghi ACL cũng giữ đường dẫn tương đối để có thể đối chiếu trong cây phục hồi.

Bảng kê `files.sha256` chỉ bao gồm ba tệp thường của tình huống. Nó không kiểm tra symlink hoặc quyền. Bảng `metadata.txt` ghi riêng đường dẫn, loại đối tượng, mode, UID, GID và `mtime` theo giây; không dùng inode hay `ctime` làm tiêu chí giống nhau.

### 4.3. Mô phỏng phiên bản làm việc khác rồi khôi phục vào staging

Chỉ thay đổi tệp tổng hợp trong `source`. Không xóa dữ liệu để mô phỏng sự cố.

```bash
(
  set -euo pipefail
  test -n "$LAB"
  test -d "$LAB/source/project"

  printf 'BAN_DANG_SUA_CHUA_DUYET\n' \
    > "$LAB/source/project/docs/guide.txt"

  (
    cd "$LAB/backup"
    sha256sum --check project.tar.sha256
  )

  tar --list --verbose --file="$LAB/backup/project.tar"

  tar --extract --file="$LAB/backup/project.tar" \
    --directory="$LAB/stage" \
    --same-permissions --no-same-owner \
    --acls --xattrs --keep-old-files
)
```

Điểm cần kiểm tra:

- Checksum archive phải báo `project.tar: OK`.
- Danh sách phải nằm trong nhánh `project/` và đúng các đối tượng vừa tạo.
- `stage` là nơi mới, trống. `--keep-old-files` khiến xung đột với tệp hiện hữu thành lỗi thay vì âm thầm ghi đè.
- `--no-same-owner` là lựa chọn có chủ đích cho bài thực hành tài khoản thường. Đây không phải ví dụ phục hồi owner của máy chủ khác.

Nếu khối này lỗi giữa chừng, staging có thể đã chứa một phần dữ liệu. Không chạy lại lên đó và đoán rằng “phần thiếu sẽ được bù”. Tạo một thư mục staging mới rồi điều tra nguyên nhân. Việc giải nén không có tính chất tất cả-hoặc-không.

### 4.4. Kiểm tra nội dung, cấu trúc và quyền

```bash
(
  set -euo pipefail
  test -n "$LAB"
  test -d "$LAB/stage/project"

  (
    cd "$LAB/stage"
    sha256sum --check "$LAB/backup/files.sha256"
    getfacl -R -n project > "$LAB/restored.acl"
    find project -exec stat -c '%n|%F|%a|%u|%g|%Y' {} + \
      | LC_ALL=C sort > "$LAB/restored-metadata.txt"
    getfattr --only-values -n user.lesson project/docs/guide.txt \
      > "$LAB/restored-user-lesson.value"
  )

  diff -u "$LAB/backup/permissions.acl" "$LAB/restored.acl"
  diff -u "$LAB/backup/metadata.txt" "$LAB/restored-metadata.txt"
  cmp "$LAB/backup/user-lesson.value" "$LAB/restored-user-lesson.value"

  test -L "$LAB/stage/project/latest-guide"
  test "$(readlink "$LAB/stage/project/latest-guide")" = "docs/guide.txt"

  test -r "$LAB/stage/project/docs/guide.txt"
  test -w "$LAB/stage/project/docs/guide.txt"
  test -r "$LAB/stage/project/private/sample.txt"

  printf 'Noi dung, metadata va lien ket da qua cac phep kiem tra cua bai.\n'
)
```

Kỳ vọng: ba tệp báo `OK`; `diff` và `cmp` không có đầu ra và trả mã `0`; các lệnh `test` thành công. Nếu có khác biệt UID/GID, đừng sửa hàng loạt ngay: hãy kiểm tra nhóm kế thừa, danh tính của phiên làm việc và ý nghĩa của `--no-same-owner`.

Phép `test -r`/`-w` ở đây chỉ kiểm tra tài khoản hiện tại. Nó không chứng minh mục ACL của UID `42424` hoạt động. Trong môi trường thật, cần thử bằng đúng tài khoản người dùng hoặc ngữ cảnh tiến trình của dịch vụ đã được phép kiểm thử, đồng thời kiểm tra cả quyền bị từ chối theo chính sách.

Không thực thi chương trình vừa lấy ra chỉ để thử quyền. Với dữ liệu thực, việc xem nội dung cũng cần phù hợp với phạm vi được phép truy cập.

## 5. Chỉ lấy một tệp hoặc một thư mục

Trước hết lấy tên chính xác từ `tar --list`. Tên trong archive không nhất thiết giống đường dẫn tuyệt đối ở máy nguồn.

Sau khi thực hành phần trên, có thể chạy ví dụ sau. Mỗi lần chạy cần một đích mới; không dùng lại thư mục đã có dữ liệu.

```bash
(
  set -euo pipefail
  test -n "$LAB"
  test -f "$LAB/backup/project.tar"

  ONE=$(mktemp -d "$LAB/one-file.XXXXXX")
  DOCS=$(mktemp -d "$LAB/docs-only.XXXXXX")

  tar --extract --file="$LAB/backup/project.tar" \
    --directory="$ONE" --same-permissions --no-same-owner \
    --acls --xattrs --keep-old-files \
    -- project/docs/guide.txt

  tar --extract --file="$LAB/backup/project.tar" \
    --directory="$DOCS" --same-permissions --no-same-owner \
    --acls --xattrs --keep-old-files \
    -- project/docs/

  printf 'Mot tep: %s\nMot nhanh: %s\n' "$ONE" "$DOCS"
)
```

Lệnh thứ nhất chỉ chọn một tệp. Các thư mục cha được tạo để chứa tệp không nên mặc nhiên được coi là đã phục hồi đầy đủ metadata của cả nhánh. Lệnh thứ hai chọn thư mục `project/docs/` cùng nội dung của nó, nhưng không phục hồi `private` hoặc symlink ở cấp `project`.

Đừng thêm `--strip-components` chỉ để làm đường dẫn “gọn hơn” khi chưa hiểu cấu trúc archive. Việc bỏ cấp đường dẫn có thể đổi vị trí đích hoặc gây va chạm tên.

## 6. Đưa dữ liệu đã kiểm tra sang một đích mới bằng rsync

Phần này vẫn chỉ dùng đích mới dưới `LAB`. Không thay thế bản làm việc đã sửa trong `source`.

`rsync -a` tương đương nhóm tùy chọn `-rlptgoD`, không bao gồm ACL, xattr hoặc bảo toàn quan hệ hard link. Thêm `-A` cho ACL, `-X` cho xattr; nếu dữ liệu có hard link cần giữ quan hệ đó thì thêm `-H`. Dấu `/` cuối nguồn chỉ việc chép **nội dung** thư mục. `--dry-run` mô phỏng thay đổi, không chứng minh mọi thao tác ghi thật sẽ thành công. Tham khảo [rsync, tài liệu chính thức](https://download.samba.org/pub/rsync/rsync.1).

Nếu môi trường có `rsync`, chạy:

```bash
(
  set -euo pipefail
  test -n "$LAB"
  test -d "$LAB/stage/project"

  TARGET=$(mktemp -d "$LAB/candidate.XXXXXX")

  rsync -aAX --no-owner --no-group --dry-run --itemize-changes \
    "$LAB/stage/project/" "$TARGET/"

  rsync -aAX --no-owner --no-group --itemize-changes \
    "$LAB/stage/project/" "$TARGET/"

  (
    cd "$TARGET"
    # Manifest chứa tiền tố project/; kiểm tra từ staging ở bước 4
    # không thể dùng nguyên đường dẫn đó tại TARGET.
    sha256sum docs/guide.txt private/sample.txt .settings
  )

  rsync -aAXnc --no-owner --no-group --itemize-changes \
    "$LAB/stage/project/" "$TARGET/"

  printf 'Dich moi de kiem tra: %s\n' "$TARGET"
)
```

Ở lượt cuối, `-n` không ghi và `-c` so sánh nội dung tệp bằng checksum thay cho chỉ dựa vào kích thước/thời gian. Không có đầu ra thay đổi là kết quả mong đợi cho các thuộc tính đã chọn. Những tệp dư ở đích không được phát hiện như một yêu cầu xóa vì bài không dùng `--delete`. Không dùng kết quả đó làm bằng chứng hai cây giống nhau tuyệt đối. Xem [rsync, checksum và dry-run](https://download.samba.org/pub/rsync/rsync.1).

`--no-owner --no-group` chủ động không chuyển chủ sở hữu/nhóm cũ. Khi phục hồi dữ liệu dịch vụ thật, phải quyết định riêng việc bảo toàn hay ánh xạ danh tính và kiểm chứng lại. Không sao chép cặp tùy chọn này vào mọi quy trình.

Bài không dùng `--delete` hoặc `--remove-source-files`. Bản phục hồi không được xóa dữ liệu hiện có chỉ để làm cho đích trông giống nguồn. Nếu thực sự cần đồng bộ xóa trong một công việc khác, đó phải là quyết định riêng có kiểm tra phạm vi và đường quay lui.

## 7. Chỉ khôi phục quyền khi nội dung vẫn đúng

Có trường hợp nội dung tệp chưa mất, nhưng quyền bị thay đổi nhầm. Khi đó có thể dùng bản ghi ACL đã lưu, không cần chép lại nội dung.

`setfacl --restore` đọc bản sao quyền do `getfacl` tạo; các dòng owner/group có thể làm công cụ thử phục hồi cả chủ sở hữu/nhóm. Vì thế, bản ghi quyền cũng là đầu vào có khả năng thay đổi bảo mật, không phải chỉ là văn bản để xem. `--test` cho phép xem kết quả dự kiến mà chưa áp dụng. Xem [Ubuntu setfacl(1)](https://manpages.ubuntu.com/manpages/jammy/man1/setfacl.1.html).

Ví dụ chỉ trên cây staging do bài tạo:

```bash
(
  set -euo pipefail
  test -n "$LAB"
  test -f "$LAB/stage/project/docs/guide.txt"
  chmod 600 "$LAB/stage/project/docs/guide.txt"

  cd "$LAB/stage"
  setfacl --test --restore="$LAB/backup/permissions.acl"
)
```

Đọc đầu ra dự kiến, xác nhận tất cả đường dẫn vẫn thuộc cây bài học. Sau đó mới áp dụng:

```bash
(
  set -euo pipefail
  test -n "$LAB"
  test -d "$LAB/stage/project"

  cd "$LAB/stage"
  setfacl --restore="$LAB/backup/permissions.acl"
  getfacl -R -n project > "$LAB/after-permission-restore.acl"
  diff -u "$LAB/backup/permissions.acl" \
    "$LAB/after-permission-restore.acl"
  sha256sum --check "$LAB/backup/files.sha256"
)
```

Ở đây các đường dẫn trong bản ghi là tương đối, nên `cd "$LAB/stage"` là một phần của tính đúng đắn. Bản ghi lấy từ máy khác phải được rà soát đường dẫn, ID và chính sách trước khi dùng; không thay đường dẫn bằng thao tác tìm-thay hàng loạt rồi chạy dưới root.

Khôi phục ACL không khôi phục nội dung, `mtime` hoặc tất cả xattr. Nếu chưa có bản ghi quyền đáng tin, không thể suy ra ACL cũ chỉ từ checksum hoặc tên tệp. Phải lấy metadata từ một bản sao đầy đủ khác hoặc áp dụng lại chính sách quyền đã được phê duyệt.

## 8. Chẩn đoán lỗi thường gặp

| Hiện tượng | Kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| `Not found in archive` | Tên thành viên, tiền tố `project/`, chữ hoa/thường, phiên bản bản sao | Liệt kê archive rồi chọn lại tên chính xác |
| `Permission denied` khi giải nén | Quyền ghi và đi qua thư mục đích, filesystem chỉ đọc | Đổi sang đích staging thuộc quyền quản lý; không vội thêm `sudo` |
| `Cannot change ownership` | Người chạy và yêu cầu phục hồi UID/GID | Chọn rõ phục hồi cho tài khoản hiện tại hay phục hồi danh tính cũ bằng quy trình quản trị |
| Nội dung đúng, dịch vụ không đọc được | UID/GID, thư mục cha, ACL mask, cơ chế bảo mật bổ sung | Kiểm tra đúng danh tính tiến trình và quyền hiệu lực |
| `Operation not supported` với ACL/xattr | Khả năng filesystem và mount đích | Chọn filesystem hỗ trợ metadata cần giữ |
| Giải nén bị dừng giữa chừng | Dung lượng, inode, lỗi đọc archive, nhật ký công cụ | Giữ bản sao gốc, dùng staging mới và xử lý nguyên nhân |
| Symlink bị gãy | Giá trị `readlink` và bố trí thư mục đích | Xác nhận mục tiêu đúng với thiết kế; không đổi symlink thành tệp một cách vô thức |
| Tệp ẩn không xuất hiện sau khi chép | Có dùng glob `*` thay vì toàn thư mục không? | Chọn lại phạm vi bao gồm tệp ẩn và đối chiếu danh sách |

Không xem cảnh báo là vô hại chỉ vì phần lớn tệp đã xuất hiện. Một lỗi ở tệp quyền hạn chế hoặc metadata bảo mật có thể quan trọng hơn hàng nghìn tệp chép thành công.

## 9. Bài tập tự kiểm tra

### Đề bài

1. Tệp `guide.txt` ở `source` đã bị sửa, trong khi `private/sample.txt` vẫn đúng. Bạn sẽ chọn phục hồi toàn cây hay một tệp? Phải kiểm tra điều gì trước khi thay thế?
2. Hai máy có tài khoản cùng tên nhưng UID lần lượt là `1000` và `2000`. Vì sao dùng `--numeric-owner` chưa đủ để kết luận quyền đã đúng?
3. Ba checksum đều báo `OK` nhưng `getfacl` cho thấy quyền của một nhóm bị mask chặn. Bản phục hồi đã đạt yêu cầu chưa?
4. Vì sao bài không giải nén vào `source` và không dùng `rsync --delete`?
5. Bản sao chỉ lưu nội dung và mode, không lưu ACL. Có thể dùng `setfacl --restore` để tự tạo lại toàn bộ ACL cũ không?

### Tự đối chiếu

1. Phục hồi chọn lọc giảm phạm vi thay đổi nếu chỉ một tệp cần quay lại. Vẫn phải kiểm tra phiên bản, nội dung, metadata, bản hiện tại và ảnh hưởng với tiến trình đang dùng tệp.
2. ID số phải được ánh xạ với đúng chủ thể trên máy đích; còn phải xét nhóm, ACL và chính sách. Giữ số không đồng nghĩa giữ đúng người.
3. Chưa. Checksum không kiểm tra quyền truy cập; cần đối chiếu quyền hiệu lực với yêu cầu.
4. Staging bảo vệ phiên bản đang làm việc và cho phép kiểm tra trước. Xóa tệp dư là hành vi riêng, không phải mặc định của phục hồi.
5. Không. Công cụ chỉ áp dụng thông tin có trong bản ghi; cần nguồn metadata đáng tin hoặc chính sách được duyệt.

## 10. Checklist hoàn tất

- [ ] Đúng bản sao, đúng thời điểm và đúng phạm vi được phép.
- [ ] Đã kiểm tra nguồn gốc, khả năng đọc và tính toàn vẹn phù hợp.
- [ ] Đã phục hồi vào staging riêng trước khi đụng đến đích đang dùng.
- [ ] Đã kiểm tra nội dung, đường dẫn, tệp ẩn và loại liên kết.
- [ ] Đã kiểm tra mode, UID/GID, ACL và xattr cần thiết.
- [ ] Đã thử truy cập bằng đúng chủ thể đối với môi trường thật.
- [ ] Đã có bản giữ lại trạng thái hiện tại và cách quay lui.
- [ ] Không còn lỗi hoặc cảnh báo chưa được giải thích.

Giữ thư mục thực hành nếu còn cần đối chiếu. Khi kết thúc, có thể xóa riêng thư mục `linux-restore.*` đã tạo sau khi kiểm tra chính xác đường dẫn; bài không cung cấp lệnh xóa đệ quy tự động.

**Nguyên tắc cốt lõi:** phục hồi thành công là dữ liệu đúng, quyền đúng và sử dụng đúng, không chỉ là lệnh giải nén kết thúc.

