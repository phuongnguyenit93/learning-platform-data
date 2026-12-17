# Thiết lập sao lưu tăng dần, mã hóa và chống trùng lặp bằng công cụ phù hợp

## Mục tiêu và phạm vi

Trong chương **Sao lưu và phục hồi** của module **OPERATING_SYSTEM_LINUX**, bài này thiết lập một kho sao lưu bằng **Restic** trên Ubuntu. Sau bài học, bạn có thể:

- Phân biệt tăng dần, chống trùng lặp, nén và mã hóa.
- Tạo kho có mật khẩu, ghi nhiều phiên bản mà không lưu lại toàn bộ dữ liệu mỗi lần.
- Đo dung lượng theo đúng ý nghĩa và khôi phục một phiên bản cụ thể.
- Đề xuất lịch chạy, chính sách giữ phiên bản và cách bảo vệ khóa cho máy trạm hoặc máy chủ.

Bài thực hành chỉ dùng dữ liệu giả mới tạo trong một thư mục riêng. Đây là sao lưu ở mức tệp, **không phải** ảnh đĩa có thể khởi động hay quy trình phục hồi toàn bộ Ubuntu.

## 1. Bốn cơ chế giải quyết bốn vấn đề khác nhau

| Cơ chế | Câu hỏi được giải quyết | Điều không được bảo đảm |
| --- | --- | --- |
| Sao lưu tăng dần | Lần này cần ghi thêm dữ liệu nào so với những gì đã có? | Không tự tạo bản sao ở thiết bị khác |
| Chống trùng lặp, hay deduplication | Nhiều tệp hoặc nhiều phiên bản có dùng chung nội dung không? | Không có nghĩa mọi lần chạy đều không tốn chỗ |
| Nén | Có biểu diễn cùng dữ liệu bằng ít byte hơn không? | Không giữ bí mật dữ liệu |
| Mã hóa có xác thực | Người không có khóa có đọc được không, và dữ liệu bị sửa có bị phát hiện không? | Không ngăn người có quyền ghi xóa cả kho |

**Tăng dần truyền thống** thường cần bản đầy đủ và chuỗi bản tăng dần thích hợp để phục hồi. Với Restic, mỗi snapshot mô tả đầy đủ cây tệp được sao lưu tại một lần chạy, còn nội dung được dùng chung trong kho. Bạn chọn snapshot cần phục hồi, không tự ghép các bản tăng dần bằng tay. Snapshot này không phải một bản sao vật lý độc lập của tất cả tệp.

Restic chia nội dung thành các khối theo nội dung, nhận diện khối đã có rồi chỉ bổ sung phần mới. Vì vậy đổi tên tệp không nhất thiết làm lưu lại toàn bộ nội dung, dù chương trình có thể phải đọc lại tệp. Kho dùng chung cũng có nghĩa một khối hỏng có thể ảnh hưởng nhiều snapshot. Không sửa hoặc xóa các tệp nội bộ của kho bằng trình quản lý tệp. Xem [thiết kế kho và mô hình bảo mật Restic](https://restic.readthedocs.io/en/stable/100_references.html).

### Ví dụ tư duy

Giả sử hai tệp khác tên cùng chứa đúng 4 MiB dữ liệu. Tổng kích thước để khôi phục chúng là 8 MiB, nhưng nội dung duy nhất chỉ khoảng 4 MiB trước metadata và chi phí lưu trữ. Nếu hôm sau chỉ thêm một đoạn ghi chú, không nên mong đợi kho tăng thêm 8 MiB.

Tuy nhiên, sửa một byte không đồng nghĩa chỉ lưu thêm một byte. Ranh giới khối, metadata, cách đóng gói và nén đều ảnh hưởng kết quả. Một tệp ZIP hoặc tệp đã mã hóa được tạo lại có thể thay đổi rất nhiều byte dù nội dung nghiệp vụ thay đổi ít.

## 2. Chọn công cụ theo nơi lưu và cách phục hồi

| Công cụ | Phù hợp khi | Điểm cần cân nhắc |
| --- | --- | --- |
| Restic | Muốn snapshot mã hóa và nhiều lựa chọn kho cục bộ hoặc từ xa | Phải quản lý mật khẩu, quyền truy cập kho và vòng đời snapshot |
| BorgBackup | Chủ yếu dùng Linux, lưu cục bộ hoặc trên máy chủ SSH do mình quản lý | Chọn chế độ mã hóa khi khởi tạo; đối chiếu đúng tài liệu phiên bản |
| rsync | Cần bản sao cây thư mục dễ đọc trực tiếp, đồng bộ sang máy khác | Riêng một lần đồng bộ không cung cấp đầy đủ lịch sử snapshot và mã hóa lúc lưu |

Borg có chống trùng lặp theo khối và hỗ trợ mã hóa có xác thực; tài liệu cũng mô tả lưu trên máy chủ SSH. Xem [tài liệu chính thức BorgBackup](https://borgbackup.readthedocs.io/en/stable/).

Thuật toán truyền phần khác biệt của rsync giúp giảm lượng truyền trong những trường hợp thích hợp, nhưng **giảm truyền qua mạng không đồng nghĩa chống trùng lặp toàn bộ lịch sử**. SSH bảo vệ đường truyền, không tự mã hóa các tệp đã được ghi ở đích. Xem [trang hướng dẫn rsync của dự án](https://download.samba.org/pub/rsync/rsync.1).

Bài này chọn Restic để tập trung vào một quy trình duy nhất: khởi tạo, sao lưu lặp lại, kiểm tra và khôi phục.

## 3. Thiết kế trước khi chạy lệnh

Ghi rõ ít nhất năm thông tin:

1. **Nguồn:** thư mục nào cần cứu được, ai sở hữu, có tệp đang được ứng dụng ghi không?
2. **Đích:** thiết bị hay dịch vụ nào chứa kho; nếu máy nguồn mất thì đích còn không?
3. **Mức mất dữ liệu chấp nhận được:** chẳng hạn tối đa một ngày thay đổi. Đây là mục tiêu điểm phục hồi, thường gọi là RPO.
4. **Thời gian phục hồi chấp nhận được:** chẳng hạn hai giờ. Đây là RTO; cần tính cả tải dữ liệu, giải mã và kiểm tra ứng dụng.
5. **Khóa và người phục hồi:** ai có thể lấy bí mật khi máy chính không còn hoạt động?

Một kho trên cùng ổ đĩa với nguồn giúp học lệnh, nhưng không cứu được khi ổ đĩa hỏng. Trong vận hành, cần bản sao tách thiết bị và ít nhất một bản ngoài vị trí chính; thêm bản ngoại tuyến hoặc được bảo vệ khỏi xóa nếu rủi ro yêu cầu.

Đối với cơ sở dữ liệu đang chạy, sao chép thư mục dữ liệu trực tiếp có thể thu được trạng thái không nhất quán. Hãy dùng cơ chế backup/dump phù hợp của ứng dụng, kiểm tra việc xuất dữ liệu thành công, rồi sao lưu đầu ra. **Restic không tự biến một cây tệp đang thay đổi thành giao dịch nhất quán.**

## 4. Thực hành an toàn: hai snapshot trên dữ liệu dùng một lần

### 4.1. Điều kiện

Dùng Ubuntu có Bash, GNU coreutils và gói Restic từ nguồn tin cậy. Trên máy thực hành được phép cài phần mềm:

```bash
sudo apt update
sudo apt install restic jq
restic version
restic backup --help
```

Bài dùng kho định dạng 2, yêu cầu Restic **0.14.0 trở lên**. Bản gói của từng Ubuntu LTS có thể khác tài liệu trực tuyến; nếu phiên bản không đáp ứng thì dừng và chọn cách cài được hỗ trợ, không bỏ qua lỗi tùy chọn. Tham khảo [cài đặt Restic](https://restic.readthedocs.io/en/stable/020_installation.html) và [định dạng kho](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html).

Cần vài chục MiB trống. Chỉ hai lệnh APT ở trên cần quyền quản trị; **không chạy phần thực hành bằng sudo**.

### 4.2. Bố cục phòng lab

Script dưới đây tạo thư mục ngẫu nhiên dạng `$HOME/restic-lab.XXXXXX`:

```text
restic-lab.XXXXXX/
├── src/                  # Chỉ thư mục này được sao lưu
├── repo/                 # Kho Restic có mã hóa
├── secret/password       # Bí mật của riêng phòng lab
├── holding/              # Giữ tệp bị đưa ra khỏi nguồn
├── backup-v1.jsonl
├── backup-v2.jsonl
├── manifest-v1.sha256
├── manifest-v2.sha256
├── restore-v1/            # Đích khôi phục độc lập
└── restore-v2/
```

Đích sao lưu và tệp mật khẩu nằm **ngoài src**, tránh sao lưu lặp cả kho vào chính nó hoặc đưa mật khẩu vào tập nguồn. Mật khẩu được tạo ngẫu nhiên, không in ra màn hình và không chứa trong lịch sử lệnh. Vì bí mật vẫn nằm trên cùng máy, bố cục này chỉ phục vụ thử nghiệm, không phải cách bảo vệ khóa khi máy bị đánh cắp.

### 4.3. Chạy một script khép kín

Đọc script trước khi chạy. Khối `bash <<'BASH'` chạy trong một tiến trình Bash riêng; `set -euo pipefail` làm script dừng khi có lỗi thông thường hoặc lỗi trong pipeline. Các biến môi trường của shell hiện tại không bị thay đổi sau khi script kết thúc.

Không có lệnh xóa dữ liệu. Tệp cấu hình giả được **di chuyển** ra ngoài nguồn để mô phỏng việc mất tệp. Cả hai lần phục hồi đều ghi vào thư mục mới, không ghi đè nguồn.

```bash
bash <<'BASH'
set -euo pipefail
umask 077

# 1. Chỉ dùng thư mục mới; không tái sử dụng kho thật.
LAB=$(mktemp -d "$HOME/restic-lab.XXXXXX")
printf 'Thu muc lab: %s\n' "$LAB"
mkdir "$LAB/src" "$LAB/secret" "$LAB/holding"

# Tránh kế thừa nhầm vị trí kho hoặc cách lấy mật khẩu.
unset RESTIC_REPOSITORY_FILE RESTIC_PASSWORD RESTIC_PASSWORD_COMMAND
export RESTIC_REPOSITORY="$LAB/repo"
export RESTIC_PASSWORD_FILE="$LAB/secret/password"
export RESTIC_CACHE_DIR="$LAB/cache"

# 32 byte ngẫu nhiên biểu diễn dưới dạng hex; không hiển thị bí mật.
od -An -N32 -tx1 /dev/urandom | tr -d ' \n' > "$RESTIC_PASSWORD_FILE"
chmod 600 "$RESTIC_PASSWORD_FILE"
test -s "$RESTIC_PASSWORD_FILE"

# 2. Tạo dữ liệu giả: hai tệp 4 MiB có nội dung giống hệt.
printf 'phien-ban=1\n' > "$LAB/src/note.txt"
printf 'mode=lab\n' > "$LAB/src/config.ini"
chmod 640 "$LAB/src/config.ini"
dd if=/dev/urandom of="$LAB/src/sample.bin" bs=1M count=4 status=none
cp "$LAB/src/sample.bin" "$LAB/src/sample-copy.bin"
(
  cd "$LAB/src"
  sha256sum note.txt config.ini sample.bin sample-copy.bin
) > "$LAB/manifest-v1.sha256"

# 3. Khởi tạo kho có mật khẩu. Tắt nén ở lệnh backup để dễ quan sát dedup.
restic init --repository-version 2
restic --compression off backup "$LAB/src" --tag linux-lab --json \
  > "$LAB/backup-v1.jsonl"
S1=$(jq -er 'select(.message_type == "summary") | .snapshot_id' \
  "$LAB/backup-v1.jsonl")

# 4. Đổi ghi chú, đưa cấu hình ra khỏi nguồn, thêm bản sao và tệp mới.
printf 'phien-ban=2\n' > "$LAB/src/note.txt"
mv "$LAB/src/config.ini" "$LAB/holding/config.ini"
cp "$LAB/src/sample.bin" "$LAB/src/sample-copy-2.bin"
printf 'tep moi cua lan 2\n' > "$LAB/src/new.txt"
(
  cd "$LAB/src"
  sha256sum note.txt sample.bin sample-copy.bin sample-copy-2.bin new.txt
) > "$LAB/manifest-v2.sha256"

# 5. Cùng một lệnh backup tạo snapshot tiếp theo, không init lại.
restic --compression off backup "$LAB/src" --tag linux-lab --json \
  > "$LAB/backup-v2.jsonl"
S2=$(jq -er 'select(.message_type == "summary") | .snapshot_id' \
  "$LAB/backup-v2.jsonl")

printf '\nSnapshot v1: %s\nSnapshot v2: %s\n' "$S1" "$S2"
restic snapshots --tag linux-lab
restic diff "$S1" "$S2"

# 6. In số đo thực tế của từng lần chạy.
for logfile in "$LAB/backup-v1.jsonl" "$LAB/backup-v2.jsonl"; do
  printf '\nThong ke: %s\n' "$logfile"
  jq 'select(.message_type == "summary") |
      {snapshot_id, total_bytes_processed, data_added, data_added_packed}' \
    "$logfile"
done

restic stats --mode restore-size "$S2"
restic stats --mode raw-data "$S2"
du -sh "$LAB/repo"

# 7. Kiểm tra cả dữ liệu kho, rồi phục hồi hai phiên bản riêng biệt.
restic check --read-data
mkdir "$LAB/restore-v1" "$LAB/restore-v2"
restic restore "$S1" --target "$LAB/restore-v1"
restic restore "$S2" --target "$LAB/restore-v2"

# Nguồn dùng đường dẫn tuyệt đối: cây đường dẫn được đặt bên dưới target.
R1="$LAB/restore-v1$LAB/src"
R2="$LAB/restore-v2$LAB/src"
(
  cd "$R1"
  sha256sum -c "$LAB/manifest-v1.sha256"
)
(
  cd "$R2"
  sha256sum -c "$LAB/manifest-v2.sha256"
)
test "$(stat -c %a "$R1/config.ini")" = 640
test ! -e "$R2/config.ini"
grep -qx 'phien-ban=1' "$R1/note.txt"
grep -qx 'phien-ban=2' "$R2/note.txt"

# 8. Chỉ xem trước việc giữ một snapshot; không xóa snapshot nào.
restic forget --tag linux-lab --group-by host,paths \
  --keep-last 1 --dry-run

printf '\nPASS: hai phien ban da phuc hoi va doi chieu.\n'
printf 'Giu lai lab de xem ket qua: %s\n' "$LAB"
BASH
```

Script dùng JSON thay vì tách chuỗi thông báo dành cho người đọc. Trường `snapshot_id` nằm trong bản tin `summary` của lần backup; `jq -e` giúp không âm thầm tiếp tục khi không lấy được ID. Đối chiếu [định dạng JSON và biến môi trường Restic](https://restic.readthedocs.io/en/stable/075_scripting.html).

### 4.4. Tự đối chiếu kết quả

Chỉ coi bài chạy thành công khi script đến dòng **PASS** và các kiểm tra hash đều báo **OK**. Nếu script dừng giữa chừng, kho và dữ liệu lab được giữ lại để chẩn đoán, không tự nhận là đã có bản sao tốt.

| Quan sát | Kết quả mong đợi theo dữ liệu của bài |
| --- | --- |
| Snapshot | Có hai ID khác nhau |
| Nội dung lớn | v1 có hai tệp 4 MiB giống nhau; v2 có ba tệp như vậy |
| Thay đổi cây tệp | Ghi chú đổi, config.ini không còn trong nguồn v2, thêm new.txt và sample-copy-2.bin |
| Khôi phục v1 | Có config.ini, quyền 640; note.txt chứa phien-ban=1 |
| Khôi phục v2 | Không có config.ini; note.txt chứa phien-ban=2 |
| Toàn vẹn nội dung | Manifest của từng phiên bản kiểm tra thành công |
| Giữ phiên bản | Dry-run chỉ đề xuất, vẫn còn cả hai snapshot |

Restic thường bỏ qua việc đọc lại nội dung tệp không đổi nhờ metadata và dùng lại dữ liệu đã có. Một tệp sao chép mới có thể vẫn phải được đọc để nhận diện nội dung trùng. **Lượng đọc ở máy nguồn và lượng ghi thêm vào kho là hai số khác nhau.** Xem [cách Restic nhận diện thay đổi](https://restic.readthedocs.io/en/stable/040_backup.html).

Bài chủ động tắt nén khi backup để việc tiết kiệm chỗ của ba tệp nhị phân giống nhau không bị nhầm với hiệu quả nén. Không có con số byte đầu ra cố định: phiên bản công cụ và metadata của môi trường có thể làm kết quả khác nhau.

### 4.5. Đọc dung lượng đúng cách

- `total_bytes_processed` là dữ liệu nguồn được xử lý, không phải lượng tải lên.
- `data_added` biểu thị phần dữ liệu thêm trước nén; `data_added_packed` là số đo sau nén trong báo cáo backup. Không dùng chúng như hóa đơn băng thông chính xác.
- `stats --mode restore-size` thể hiện kích thước logic để khôi phục tập đã chọn.
- `stats --mode raw-data` đếm nội dung khối của tập snapshot đó theo cách không đếm lặp mỗi tham chiếu.
- `du` đo mức chiếm dụng đĩa của toàn thư mục kho, gồm nhiều snapshot và chi phí lưu trữ.

So sánh phải cùng phạm vi. Không lấy dung lượng khôi phục một snapshot chia cho dung lượng cả kho rồi tuyên bố đó là tỷ lệ dedup chính xác. Xem [các chế độ stats của Restic](https://restic.readthedocs.io/en/stable/manual_rest.html#getting-information-about-repository-data).

### 4.6. Vì sao phải khôi phục cả hai phiên bản?

Khôi phục v2 chứng minh lần sao lưu mới có thể dùng được. Khôi phục v1 chứng minh dữ liệu đã biến mất khỏi nguồn vẫn còn ở thời điểm cũ. Hash kiểm tra nội dung; kiểm tra quyền 640 minh họa rằng khôi phục còn liên quan metadata.

Với đường dẫn nguồn tuyệt đối, Restic đặt cây đường dẫn bên dưới `--target`. Ví dụ nguồn `/home/an/du-lieu` được phục hồi dưới `TARGET/home/an/du-lieu`. Vì vậy script không giả định tệp sẽ nằm ngay dưới target. Xem [khôi phục và lựa chọn snapshot](https://restic.readthedocs.io/en/stable/050_restore.html).

Một bài thử này không chứng minh phục hồi được mọi ứng dụng hoặc toàn bộ máy chủ. Ngoài đời còn phải kiểm tra chủ sở hữu, ACL/xattr cần thiết, cách ứng dụng mở dữ liệu và thời gian khôi phục trên máy sạch.

## 5. Bảo vệ bí mật và bảo vệ khả năng phục hồi

Restic mã hóa ở phía máy chạy backup trước khi ghi lên kho. Giữ mật khẩu mạnh và một bản dự phòng bí mật tách khỏi máy nguồn. Tệp mật khẩu có quyền 600 chỉ giới hạn người dùng cục bộ thông thường; nó vẫn là bí mật dạng rõ đối với tài khoản sở hữu và quản trị viên.

Không đặt mật khẩu trong mã nguồn, tên lệnh, nhật ký hoặc cùng gói dữ liệu được chia sẻ. Với tác vụ tự động, có thể dùng tệp bí mật được kiểm soát hoặc cơ chế lấy bí mật theo chính sách của hệ thống. Mất mọi cách mở khóa thì bản sao có thể không còn phục hồi được.

Lệnh `restic key list` giúp kiểm kê các cách mở khóa đang được cấu hình. Thêm hoặc đổi mật khẩu truy cập không đồng nghĩa mã hóa lại toàn bộ dữ liệu bằng khóa chủ mới; xử lý lộ khóa cần kế hoạch riêng, không chỉ thay một chuỗi mật khẩu. Tham khảo [quản lý khóa](https://restic.readthedocs.io/en/stable/070_encryption.html) và mô hình bảo mật đã dẫn ở phần 1.

**Bí mật không đồng nghĩa bất biến.** Tài khoản có thể xóa dữ liệu kho vẫn là rủi ro dù không đọc được bản rõ. Cần tách quyền quản trị lưu trữ khỏi máy nguồn khi có thể, bảo vệ bản ngoại tuyến hoặc bất biến, và kiểm thử cơ chế đó. Không mặc định mọi kho SFTP hay object storage đều chống được xóa.

## 6. Giữ phiên bản, kiểm tra và lập lịch

### 6.1. Retention không phải lịch sao lưu

Retention là quyết định giữ điểm phục hồi nào. Ví dụ kế hoạch có thể cần các điểm gần đây dày hơn và các điểm cũ thưa hơn; phải xuất phát từ thời gian phát hiện nhầm lẫn hoặc sự cố, không chỉ dung lượng còn trống.

Với kho thật, trước khi áp dụng chính sách:

1. Xác nhận đúng địa chỉ kho và quyền sở hữu.
2. Chọn đúng host, đường dẫn và tag.
3. Chạy `forget --dry-run`, đọc cả phần giữ và phần loại.
4. Bảo đảm đã có bản phục hồi thử tốt và bản sao độc lập cần thiết.
5. Chỉ sau đó mới thực hiện loại snapshot theo quy trình đã phê duyệt.

`forget` bỏ điểm snapshot; `prune` thu hồi dữ liệu không còn snapshot nào cần. Chúng không phải cùng một thao tác. Các khối còn được snapshot khác tham chiếu phải được giữ lại. Restic áp dụng retention theo nhóm, mặc định là host và đường dẫn; lựa chọn nhóm sai có thể giữ thừa hoặc loại nhầm lịch sử. Xem [chính sách forget và prune](https://restic.readthedocs.io/en/stable/060_forget.html).

Bài thực hành **không chạy** prune hoặc forget thật. Đừng tự xóa tệp trong thư mục repo để giảm dung lượng.

### 6.2. Ba tầng xác minh

| Tầng | Câu hỏi |
| --- | --- |
| Lần backup | Lệnh có kết thúc thành công và đúng tập nguồn không? |
| Kho lưu trữ | Cấu trúc tham chiếu và dữ liệu lưu có đọc, kiểm tra được không? |
| Phục hồi nghiệp vụ | Dữ liệu được khôi phục có đúng và ứng dụng có sử dụng được không? |

`restic check` mặc định không đọc toàn bộ dữ liệu pack; `check --read-data` bổ sung việc đó. Trên kho lớn từ xa, thao tác đọc toàn bộ tốn thời gian và có thể phát sinh phí tải xuống. Lập lịch kiểm tra phù hợp, nhưng không thay thế thử phục hồi bằng việc chỉ nhìn thông báo “không lỗi”. Xem [kiểm tra tính toàn vẹn kho](https://restic.readthedocs.io/en/stable/045_working_with_repos.html#checking-integrity-and-consistency).

### 6.3. Đưa vào lịch chạy trên Ubuntu

Sau khi quy trình thủ công hoạt động, đóng gói lệnh backup trong script riêng có đường dẫn tuyệt đối và cơ chế lấy bí mật rõ ràng. Dùng systemd timer hoặc cron, không dựa vào việc người vận hành nhớ chạy lệnh.

Với systemd, mô hình là một service loại oneshot thực hiện backup và một timer gọi service đó. `OnCalendar=` định nghĩa lịch; `Persistent=true` có thể kích hoạt bù lịch bị lỡ khi timer không hoạt động, không tạo lại những phiên bản dữ liệu đã trôi qua. Tham khảo [systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

Trước khi bật tự động, kiểm tra:

- Tài khoản chạy chỉ đọc được đúng nguồn cần sao lưu và lấy được đúng bí mật.
- Đích ổ rời đã được mount đúng thiết bị, tránh ghi nhầm vào thư mục mount trên ổ hệ thống.
- Có giám sát lần thành công gần nhất, dung lượng trống, thời lượng chạy và việc chạy chồng.
- Backup, kiểm tra nặng và bảo trì kho không tranh chấp ngoài dự kiến.
- Nhật ký không lộ bí mật; người chịu trách nhiệm nhận được cảnh báo lỗi.
- Việc sao lưu cấu hình Netplan hoặc dữ liệu trước nâng cấp LTS có điểm phục hồi riêng đã được xác minh.

Một tệp service “chạy xong” chưa đủ. Với lệnh backup Restic, mã 0 là thành công, mã 1 là lỗi nghiêm trọng, mã 3 báo có nguồn không đọc được và snapshot có thể thiếu dữ liệu. Tác vụ giám sát phải xem mã thoát, không chỉ thấy ID snapshot rồi kết luận an toàn. Tra [mã thoát của backup](https://restic.readthedocs.io/en/stable/040_backup.html#exit-status-codes).

## 7. Chẩn đoán mà không làm tình hình xấu đi

| Triệu chứng | Kiểm tra trước | Không nên làm ngay |
| --- | --- | --- |
| Không mở được kho | Địa chỉ kho, tệp mật khẩu, quyền đọc, phương thức xác thực từ xa | Khởi tạo lại vào vị trí đang chứa bản sao |
| Kho tăng nhiều hơn dự kiến | Tệp mới có thật sự cùng nội dung, tệp nén/mã hóa được tạo lại, phạm vi stats | Kết luận dedup hỏng chỉ từ kích thước tệp nguồn |
| Backup đọc nhiều nhưng ghi ít | Có đổi đường dẫn, inode, metadata hoặc tạo bản sao mới không? | Tắt kiểm tra thay đổi một cách tùy tiện |
| Kho bị khóa | Có tiến trình hợp lệ đang dùng kho và có hoạt động từ máy khác không? | Gỡ khóa khi tác vụ còn chạy |
| Snapshot tồn tại nhưng thiếu tệp | Mã thoát, quyền nguồn, danh sách loại trừ và nội dung snapshot | Bỏ qua cảnh báo vì đã thấy snapshot |
| Phục hồi không thấy tệp đúng chỗ | ID snapshot và cấu trúc đường dẫn dưới target | Phục hồi đè lên thư mục thật để “thử lại” |
| Kiểm tra báo hỏng | Ghi nhận lỗi, giữ nguyên kho, kiểm tra thiết bị và bản sao khác | Prune hoặc sửa kho vội trước khi có phương án phục hồi |

Nếu nghi dữ liệu bị hỏng, ưu tiên bảo toàn bằng chứng và bản sao còn tốt. Tách bước chẩn đoán đọc khỏi bước sửa hoặc loại dữ liệu. Không thử nghiệm sửa chữa trên kho duy nhất đang có.

## 8. Bài tập tự kiểm tra

### Đề bài

1. Tại sao ba tệp 4 MiB giống nhau không bắt buộc làm kho tăng 12 MiB?
2. Khi config.ini biến mất khỏi src ở v2, điều gì cho phép phục hồi nó ở v1?
3. Một snapshot khôi phục đúng hash có đủ chứng minh máy chủ sẵn sàng chạy không?
4. Vì sao không đặt secret/password vào src?
5. Nếu lần backup trả mã 3 nhưng có snapshot mới, hệ thống cảnh báo nên xử lý thế nào?
6. Nếu chỉ có kho trên cùng ổ đĩa, sự cố nào bài lab chưa bảo vệ được?

### Gợi ý tự đối chiếu

1. Các tệp cùng tham chiếu nội dung đã có; vẫn có chi phí metadata và đóng gói.
2. Snapshot v1 còn được giữ và dữ liệu cần cho nó còn nguyên trong kho.
3. Chưa đủ: phải kiểm tra quyền, cấu hình, phụ thuộc, tính nhất quán và khả năng chạy ứng dụng.
4. Nếu đưa vào nguồn, bí mật có thể đi cùng tập dữ liệu được sao lưu hoặc được chia sẻ; nó cũng không thay thế bản lưu khóa độc lập.
5. Đánh dấu lần chạy không đạt yêu cầu đầy đủ, điều tra tệp không đọc được và chạy lại sau khi khắc phục.
6. Hỏng hoặc mất ổ đĩa có thể làm mất cả nguồn lẫn kho.

## Kết luận

Quy trình tốt không kết thúc ở “backup chạy được”, mà ở **chọn đúng dữ liệu, chỉ ghi phần cần thêm, giữ bí mật riêng, giữ lịch sử đủ lâu và phục hồi được phiên bản đã chọn**. Chống trùng lặp tiết kiệm chỗ; mã hóa giữ bí mật; bản sao độc lập và kiểm thử phục hồi mới giúp dữ liệu còn hữu ích khi sự cố xảy ra.

