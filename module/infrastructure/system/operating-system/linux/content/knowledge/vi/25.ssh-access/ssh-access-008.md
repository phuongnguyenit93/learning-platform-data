# Truyền tệp bằng SFTP, SCP và rsync qua SSH

Truyền tệp giữa máy trạm và máy chủ Linux không dừng ở việc lệnh báo hoàn tất. Người quản trị cần biết đã gửi tới đúng máy, đúng tài khoản, đúng thư mục; dữ liệu có đầy đủ không; quyền truy cập có phù hợp không; và lần chạy sau sẽ cập nhật hay xóa những gì.

Bài học thuộc phần truy cập SSH, sử dụng Ubuntu làm môi trường thực hành. SFTP, SCP và rsync đều có thể dùng SSH để bảo vệ đường truyền, nhưng cách chọn tệp, duyệt thư mục, giữ metadata, tiếp tục khi gián đoạn và xử lý tệp thừa khác nhau. Hiểu những khác biệt này giúp chọn công cụ theo mục tiêu thay vì cố dùng một câu lệnh cho mọi tình huống.

Sau bài học, người học có thể:

- Phân biệt SFTP, lệnh scp hiện đại và rsync chạy qua SSH.
- Cấu hình một đích SSH dùng chung, xác minh host key và chọn đúng identity.
- Upload, download và thao tác thư mục bằng SFTP; dùng SCP cho một lần copy có phạm vi rõ.
- Dùng rsync để cập nhật cây thư mục, đọc dry-run và kiểm soát ý nghĩa dấu slash cuối đường dẫn.
- Xử lý overwrite, tệp một phần, symlink, metadata và tùy chọn xóa phía nhận.
- Xác minh dữ liệu bằng điều kiện phù hợp, ghi nhận exit status và chẩn đoán lỗi theo từng lớp.

Hostname `files.lab.example`, user `labuser`, cổng `2222` và mọi đường dẫn remote trong ví dụ đều là dữ liệu minh họa. Thay bằng máy lab đã được phép truy cập. Không thử các lệnh ghi trên server không thuộc phạm vi quản trị của bạn.

## 1. Ba công cụ, một lớp vận chuyển chung

### SFTP

SFTP là giao thức thao tác tệp chạy qua kết nối SSH. Client `sftp` cung cấp các lệnh như liệt kê, đổi thư mục, upload, download và đổi tên. Nó phù hợp khi cần tương tác với khu vực nhận tệp hoặc khi server chỉ cho phép SFTP, không cấp shell.

SFTP không phải FTP được thêm một chữ “S”, cũng không phải FTPS. Một endpoint chỉ phục vụ FTP/FTPS không tự trở thành đích cho client OpenSSH `sftp`.

Server có thể dùng subsystem riêng hoặc `internal-sftp`. Người học không cần thay cấu hình server để thực hành nếu một endpoint SFTP hợp lệ đã được cấp.

### SCP

`scp` có giao diện copy quen thuộc: nguồn ở một bên, đích ở bên kia. Nó tiện cho một hoặc vài file đã xác định, nhưng không cung cấp toàn bộ quy trình đồng bộ có dry-run như rsync.

Từ OpenSSH 9.0, lệnh `scp` chuyển sang dùng SFTP mặc định. Vì vậy tên chương trình “scp” không chứng minh nó đang dùng giao thức SCP cũ. Cấu hình hoặc tùy chọn `-O` có thể buộc chế độ cũ; hành vi wildcard và quoting có thể thay đổi giữa hai chế độ. [Thông báo thay đổi trong OpenSSH 9.0](https://www.openssh.org/txt/release-9.0).

### rsync qua SSH

rsync so sánh nguồn và đích để quyết định cần cập nhật gì. Khi chạy qua SSH, client dùng SSH khởi động một tiến trình rsync ở remote, rồi hai phía trao đổi giao thức rsync.

Điều này thường cần chương trình `rsync` ở cả hai máy và quyền thực thi lệnh remote. Một tài khoản chỉ cho SFTP có thể dùng SFTP và scp hiện đại nhưng không chạy được rsync qua SSH.

Cú pháp `host:path` dùng đường remote shell; `host::module` hoặc `rsync://...` là dạng truy cập rsync daemon. Không mặc định cho rằng mọi lệnh mang tên rsync đều được SSH mã hóa. Bài này dùng `-e ssh` và một dấu hai chấm để làm rõ đường vận chuyển. [Các chế độ kết nối rsync](https://download.samba.org/pub/rsync/rsync.1#GENERAL).

### Chọn theo công việc

| Nhu cầu | Công cụ thường phù hợp | Điểm cần kiểm tra |
|---|---|---|
| Duyệt khu vực nhận và chọn vài tệp bằng tay | SFTP | Phân biệt thư mục local/remote |
| Copy một file đã biết tên | SCP | Overwrite và đường dẫn đích |
| Cập nhật nhiều file nhiều lần | rsync qua SSH | Dấu slash, metadata, filter, dry-run |
| Tài khoản không có shell | SFTP hoặc scp dùng SFTP | Subsystem và quyền trong vùng được cấp |
| Đồng bộ để đích loại bỏ tệp thừa | rsync với chính sách xóa rõ | Phạm vi phía nhận, preview và khả năng phục hồi |
| Tạo bản sao lưu lịch sử có thể phục hồi | Quy trình backup phù hợp, có thể dùng rsync làm một phần | Phiên bản, tính nhất quán, retention và thử phục hồi |

Không coi một lần đồng bộ thành công là một giải pháp backup hoàn chỉnh. Nếu dữ liệu nguồn bị xóa hoặc mã hóa sai, đồng bộ có thể truyền cả sai sót sang đích.

## 2. Chuẩn bị kết nối trước khi truyền

### Công cụ và phiên bản

Trên Ubuntu cục bộ:

```bash
ssh -V
command -v sftp
command -v scp
command -v rsync
rsync --version
```

Không phải lệnh nào cũng có cờ version giống nhau; dùng `ssh -V` để nhận diện bộ OpenSSH client và đọc man page của đúng công cụ:

```bash
man sftp
man scp
man rsync
```

Nếu thiếu chương trình, cài gói theo quyền và chính sách của máy. OpenSSH client và rsync là các thành phần khác nhau; việc SSH có sẵn không đảm bảo rsync cũng đã được cài ở remote.

Không sao chép tùy chọn mới từ tài liệu upstream vào hệ thống cũ rồi bỏ qua lỗi. Kiểm tra hỗ trợ ở cả hai phía, đặc biệt với rsync và các extension của SFTP.

### Dùng alias SSH để giảm nhầm lẫn

Ví dụ trong cấu hình client đã tin cậy:

```sshconfig
Host lab-files
    HostName files.lab.example
    User labuser
    Port 2222
    IdentityFile ~/.ssh/id_ed25519_lab_transfer
    IdentitiesOnly yes
    ForwardAgent no
```

Thay identity bằng key thật được cấp. Đặt block cụ thể phù hợp với cấu hình hiện có, không ghi đè toàn bộ `~/.ssh/config`. Kiểm tra giá trị hiệu lực:

```bash
ssh -G lab-files |
  grep -E '^(hostname|user|port|identityfile|identitiesonly|forwardagent|proxyjump) '
```

`ssh -G` đánh giá cấu hình và không thay thế phép kết nối. Cấu hình có `Match exec` có thể chạy lệnh khi được đánh giá, vì vậy chỉ dùng file config tin cậy.

Nếu đi qua bastion, có thể khai báo `ProxyJump` trong alias riêng cho target. Cấu hình jump host và target với forwarding agent tắt khi không cần. SFTP, SCP và rsync qua SSH không đòi hỏi bật agent forwarding chỉ để đi qua jump host. [Cấu hình client và ProxyJump](https://man.openbsd.org/ssh_config#ProxyJump).

### Host trust trước, user authentication sau

Xác minh host key theo fingerprint từ quản trị viên hoặc cơ chế tin cậy của tổ chức. Không đặt `StrictHostKeyChecking=no` để tránh lời nhắc và không xóa entry known_hosts chỉ vì thấy cảnh báo host key thay đổi.

Host key xác nhận server; user key hoặc password xác thực tài khoản. Biết password của user không giải quyết câu hỏi “đây có phải server hợp pháp không?”. `ssh-keyscan` nếu dùng chỉ thu thập key mạng trả về, không tự xác minh danh tính.

Không ghi password hay passphrase vào command line, script, biến môi trường hoặc batch file. Dùng lời nhắc tương tác hoặc cơ chế key/agent đã được quản lý. Automation cần chuẩn bị authentication không tương tác từ trước, không chèn bí mật vào ví dụ.

### Quyền truyền tệp khác quyền đăng nhập

Một kết nối SSH thành công chưa đảm bảo user có thể đọc nguồn hoặc ghi đích. Cần kiểm tra:

- Quyền đi qua từng thư mục cha và quyền đọc file nguồn.
- Quyền tạo file, đổi tên hoặc thay file tại thư mục đích.
- Quota, dung lượng và inode còn lại.
- Mount read-only, ACL, chính sách bảo mật và giới hạn chroot.
- Quyền đặt timestamp, mode, owner hay extended attributes nếu yêu cầu giữ metadata.

Nếu chỉ có SFTP, dùng `pwd`, `ls` và thao tác trong vùng được cấp để quan sát. Không giả định mọi tài khoản đều chạy được `ssh lab-files id`.

### Cổng dễ bị nhầm

| Công cụ | Chỉ định cổng SSH trực tiếp |
|---|---|
| `ssh` | `-p 2222` |
| `scp` | `-P 2222` |
| `sftp` | `-P 2222` |
| rsync qua SSH | `-e 'ssh -p 2222'` hoặc dùng alias có Port |

Với SCP và SFTP, `-p` chữ thường liên quan giữ metadata; nó không phải cổng. Với rsync, `-P` lại là tổ hợp partial và progress. Không chuyển nguyên bộ cờ giữa các công cụ chỉ vì chúng đều dùng SSH.

## 3. Tạo bộ dữ liệu lab có phạm vi rõ

Phần local có thể làm mà chưa cần server. Dùng một terminal Bash riêng để giữ các biến ví dụ trong cùng phiên.

```bash
umask 077
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/ssh-transfer-lab.XXXXXX") || exit 1
printf 'LAB_DIR=%s\n' "$LAB_DIR"
mkdir -p -- "$LAB_DIR/src/sub" "$LAB_DIR/download" "$LAB_DIR/mirror"

printf 'Báo cáo Linux lab phiên bản 1\n' > "$LAB_DIR/src/report.txt"
printf 'Tệp có khoảng trắng\n' > "$LAB_DIR/src/báo cáo.txt"
printf 'Cấu hình thử nghiệm, không chứa bí mật\n' > "$LAB_DIR/src/.lab-note"
printf 'Dữ liệu thư mục con\n' > "$LAB_DIR/src/sub/data.txt"
```

Nếu `mktemp` thất bại, dừng và xử lý lỗi trước khi tiếp tục; không chạy các lệnh ghi với biến đường dẫn rỗng. Trong một script thực tế cần kiểm tra lỗi và điều kiện đường dẫn một cách tường minh.

Xem cây dữ liệu nhỏ:

```bash
find "$LAB_DIR/src" -maxdepth 2 -type f -print
sha256sum -- "$LAB_DIR/src/report.txt"
```

Tệp `.lab-note` giúp nhận ra khác biệt giữa copy cả thư mục và dùng wildcard `*` trong shell. Tên có khoảng trắng giúp luyện quoting; nội dung chỉ là dữ liệu lab, không có private key hoặc secret.

### Khu vực remote riêng cho mỗi lần thực hành

Với tài khoản shell Ubuntu lab đã được cấp, đăng nhập:

```bash
ssh lab-files
```

Tại shell remote:

```bash
umask 077
REMOTE_LAB=$(mktemp -d "$HOME/transfer-lab.XXXXXX") || exit 1
printf 'REMOTE_LAB=%s\n' "$REMOTE_LAB"
mkdir -p -- "$REMOTE_LAB/inbox" "$REMOTE_LAB/mirror"
exit
```

Chép lại đúng đường dẫn được in ra. Ở terminal local, gán đường dẫn đó, chẳng hạn:

```bash
REMOTE_LAB='/home/labuser/transfer-lab.ABC123'
printf 'Local=%s\nRemote=%s\n' "$LAB_DIR" "$REMOTE_LAB"
```

`ABC123` là chỗ thay bằng kết quả thật, không phải tên đã tồn tại. Không dùng lại một thư mục của ca khác. Các ví dụ sau giả định đây là khu vực lab riêng thuộc đúng user, không chứa dữ liệu ngoài bài.

Nếu server chỉ cho SFTP, quản trị viên cần cấp một thư mục sandbox tương đương. Đường nhìn thấy qua SFTP có thể khác đường hệ thống, nhất là trong chroot; dùng đúng đường trong không gian SFTP. Không thử “thoát chroot” để tìm một đường giống ví dụ.

Các biến local không tự được mở rộng trong prompt tương tác SFTP hoặc trên remote. Khi gặp đường dẫn trong ví dụ prompt, thay thủ công bằng giá trị thật đã ghi.

### Phân biệt push và pull

```text
Push:  local nguồn  ──> remote đích
Pull:  remote nguồn ──> local đích
```

Trước mọi lệnh ghi, đọc thành một câu: “Tôi copy nguồn này tới đích này, bằng user này trên host này”. Phần `user@host:` thuộc endpoint remote; đường còn lại được hiểu ở phía tương ứng.

Không dùng chữ “server” như từ đồng nghĩa của “đích”. Trong thao tác pull, server remote là phía nguồn.


## 4. SFTP tương tác: luôn biết mình đang ở bên nào

Từ terminal local, chọn thư mục lab rồi mở client:

```bash
cd -- "$LAB_DIR" || exit 1
sftp lab-files
```

Các dòng trong khối tiếp theo được nhập tại prompt `sftp>`, không phải Bash. Đường remote cần thay bằng đường thật:

```text
pwd
lpwd
ls -la
lls -la
cd /home/labuser/transfer-lab.ABC123/inbox
pwd
put src/report.txt report.txt.part
ls -l report.txt.part
rename report.txt.part report.txt
get report.txt download/report.roundtrip.txt
put "src/báo cáo.txt" "báo cáo.txt"
bye
```

Diễn giải:

- `pwd` và `ls` nhìn phía remote.
- `lpwd` và `lls` nhìn phía local.
- `cd` đổi thư mục remote; `lcd` đổi thư mục local.
- `put` đưa local lên remote; `get` lấy remote về local.
- `rename` trong prompt SFTP đổi tên ở remote.

Nếu nhập `cd` ở prompt SFTP, thư mục làm việc của Bash bên ngoài không đổi. Nếu cần chọn thư mục local khác trong phiên SFTP, dùng `lcd` rồi kiểm tra `lpwd` trước khi truyền.

### Tên file có khoảng trắng và wildcard

Dùng nháy quanh đường dẫn có khoảng trắng như ví dụ. Những ký tự glob như `*`, `?` hoặc `[` còn có ý nghĩa đối với bộ phân tích tên của SFTP; quoting khoảng trắng không biến mọi ký tự đặc biệt thành literal.

Với tên chứa ký tự glob, đọc quy tắc escape của client và kiểm thử trong thư mục lab. Không sửa bằng cách mở rộng wildcard lớn hơn rồi nhận cả những file không định truyền. [Quy tắc đường dẫn trong SFTP](https://man.openbsd.org/sftp#INTERACTIVE_COMMANDS).

Prompt SFTP cũng không phải Bash: `$LAB_DIR` không tự thay thành biến đã gán trong shell ngoài. Dùng `lpwd` hoặc đường cụ thể đã ghi. Nếu cần trở lại shell local, thoát bằng `bye` là cách dễ theo dõi nhất cho người mới.

### Upload bằng tên tạm

Ví dụ dùng tên `report.txt.part` rồi đổi sang `report.txt` để người nhận không nhìn nhầm một tên cuối đang được ghi dở. Trong thư mục lab mới, tên cuối chưa tồn tại; nếu đã có file cùng tên, dừng để xác định chính sách overwrite thay vì đổi tên mù.

Đổi tên cùng filesystem thường là thành phần hữu ích của quy trình publish, nhưng kết quả còn phụ thuộc server, extension SFTP và filesystem. Không tuyên bố mọi `rename` trên mọi endpoint đều có cùng tính nguyên tử hoặc luôn cho phép thay file đã tồn tại.

Với dữ liệu quan trọng, quy trình đầy đủ là truyền tên tạm, xác minh, rồi publish theo cơ chế đã kiểm thử. Các lệnh minh họa trên giúp thấy thao tác; việc đổi tên xảy ra chưa có nghĩa kiểm chứng nội dung đã được thực hiện.

Không upload trực tiếp lên file mà ứng dụng đang đọc nếu ứng dụng không có giao thức cập nhật phù hợp. Một tên tạm riêng cho từng job cũng tránh hai lần upload cùng ghi vào một file `.part`.

### Download và đối chiếu bản round-trip

Sau khi thoát SFTP:

```bash
sha256sum -- \
  "$LAB_DIR/src/report.txt" \
  "$LAB_DIR/download/report.roundtrip.txt"

cmp -- "$LAB_DIR/src/report.txt" "$LAB_DIR/download/report.roundtrip.txt"
```

`cmp` không in khác biệt và trả status 0 khi hai file giống byte. Đây là phép đối chiếu bộ dữ liệu lab ổn định, không phải chứng nhận toàn bộ trạng thái server.

Nếu chỉ có SFTP và không có lệnh tính hash remote, tải lại một bản để đối chiếu có thể là lựa chọn thực hành. Với dữ liệu lớn hoặc quy trình nghiệp vụ, cần cơ chế checksum/manifest đã thống nhất thay vì luôn nhân đôi lượng truyền.

### Thư mục và đệ quy

Có thể tạo thư mục remote và gửi một file con:

```text
mkdir docs
put src/sub/data.txt docs/data.txt
ls -la docs
```

Muốn gửi cây thư mục bằng SFTP, xem `put -R`; lấy cây bằng `get -R`. Tạo khu vực riêng và quan sát bố cục sau một cây nhỏ trước khi truyền dữ liệu lớn.

Đừng áp dụng quy tắc slash cuối của rsync như một quy tắc phổ quát cho SFTP. Kiểm tra tên thư mục đích và việc nó đã tồn tại. SFTP đệ quy không theo symlink trong cây, trong khi `scp -r` có hành vi khác; lựa chọn công cụ có thể thay đổi tập dữ liệu thật sự được gửi.

SFTP không phải bộ đồng bộ hai cây: upload lại một thư mục không tự xóa mọi file thừa phía nhận. Nếu cần mô phỏng “đích giống nguồn”, phải thiết kế chính sách riêng thay vì thêm các lệnh `rm` wildcard tùy tiện.

### Tiếp tục sau gián đoạn

SFTP có `reget`, `reput` hoặc cờ `-a` cho tiếp tục truyền. Chúng giả định phần dữ liệu đã có trùng với phần đầu tương ứng của nguồn.

Nếu nguồn đã đổi, file đích không cùng phiên bản hoặc không biết lần truyền trước dùng nguồn nào, nối tiếp có thể tạo dữ liệu sai. Chọn truyền lại vào tên tạm mới hoặc xác minh prefix trước khi resume; luôn kiểm tra kết quả cuối.

Không dùng `-a` như một cách tự động “sửa file hỏng”. Nó không phải phép so sánh nội dung toàn file. [Resume và yêu cầu nhất quán của SFTP trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/sftp.1.html).

## 5. SFTP batch: tự động hóa phải quan sát được lỗi

Batch phù hợp cho tập lệnh ổn định khi đã chuẩn bị authentication không tương tác. Nó không phải nơi lưu password.

Tạo một file batch trong khu vực lab, ví dụ `upload.sftp`, với đường local và remote thật đã xác định:

```text
lcd /tmp/ssh-transfer-lab.XYZ789
cd /home/labuser/transfer-lab.ABC123/inbox
put src/report.txt batch-report.txt.part
ls -l batch-report.txt.part
bye
```

Hai hậu tố là placeholder, không được dùng nguyên. File này là dữ liệu cấu hình của bài thực hành, không chứa bí mật. Không cần tạo batch file để làm phần SFTP tương tác.

Chạy từ local:

```bash
sftp -o BatchMode=yes -b "$LAB_DIR/upload.sftp" lab-files
SFTP_STATUS=$?
printf 'sftp exit=%s\n' "$SFTP_STATUS"
```

Chỉ chạy sau khi bạn đã thật sự lưu batch file ở đường tương ứng. Không bắt đầu bằng batch nếu chưa xác minh host key và chưa biết client có thể xác thực không tương tác.

### Không che lỗi cần thiết

OpenSSH SFTP batch dừng khi các lệnh truyền và nhiều thao tác quan trọng thất bại. Tiền tố `-` trước một lệnh có thể bỏ qua việc dừng vì lỗi đó. Không thêm tiền tố này vào `put`, `get` hoặc `rename` chỉ để job luôn báo “xong”.

Một lần truyền thất bại phải làm job thất bại ở lớp điều phối hoặc được ghi là chưa hoàn tất. Dòng echo cuối script không thay thế exit status của lệnh truyền.

Tách upload và publish nếu cần checksum ở giữa. Batch mẫu cố ý dừng ở tên tạm; bước đổi sang tên cuối chỉ thực hiện sau khi có bằng chứng xác minh theo quy trình của hệ thống.

### Idempotence không đồng nghĩa overwrite mọi thứ

Một job chạy lại cần xác định rõ tên nào thuộc job, nguồn có đổi không và tệp tạm có còn đáng tin không. Dùng tên job/version riêng giúp tránh nhầm với dữ liệu cũ.

Một batch chứa `mkdir` cho thư mục đã có có thể dừng theo thiết kế; không phải lỗi mạng. Nếu cần bỏ qua trường hợp “đã tồn tại”, chỉ xử lý đúng điều kiện đó sau khi xác minh đường là thư mục mong muốn. Đừng biến mọi lỗi quyền/đường dẫn thành thành công.

Với số lượng file lớn, tên file bất kỳ hoặc logic tiếp tục phức tạp, nên dùng công cụ/quy trình có mô hình lỗi phù hợp. Không tạo batch bằng ghép chuỗi từ tên file không kiểm soát mà không hiểu quoting.

## 6. SCP cho một lần copy có phạm vi rõ

### Gửi một file lên

Dùng tên riêng trong khu vực inbox lab:

```bash
scp "$LAB_DIR/src/report.txt" \
  "lab-files:$REMOTE_LAB/inbox/report.scp.txt"
SCP_STATUS=$?
printf 'scp exit=%s\n' "$SCP_STATUS"
```

Alias đã chứa user, port và identity nên câu lệnh ngắn hơn. Nếu không dùng alias, dạng tương đương là:

```bash
scp -P 2222 -i "$HOME/.ssh/id_ed25519_lab_transfer" \
  "$LAB_DIR/src/report.txt" \
  labuser@files.lab.example:/home/labuser/transfer-lab.ABC123/inbox/report.scp.txt
```

Không chạy hai ví dụ lên cùng đích rồi quên rằng lần thứ hai có thể overwrite. Chọn một cách và dùng đường lab thật. SCP thường không hỏi xác nhận trước khi thay nội dung file đích có quyền ghi.

### Kéo về một tên local khác

```bash
scp "lab-files:$REMOTE_LAB/inbox/report.scp.txt" \
  "$LAB_DIR/download/report.scp.return.txt"

cmp -- "$LAB_DIR/src/report.txt" \
  "$LAB_DIR/download/report.scp.return.txt"
```

Đích local cũng có nguy cơ bị overwrite. Chọn thư mục download riêng và tên mới, đặc biệt khi kéo dữ liệu từ remote không do bạn kiểm soát hoàn toàn.

Một lệnh exit 0 cho biết công cụ hoàn tất theo giao thức của nó; yêu cầu nghiệp vụ vẫn có thể cần kiểm tra manifest, số file hoặc nội dung. Đừng dùng kích thước bằng nhau như bằng chứng byte giống nhau.

### Copy cây thư mục

```bash
scp -r "$LAB_DIR/src" \
  "lab-files:$REMOTE_LAB/scp-tree"
```

Trong lab mới, đích `scp-tree` chưa có; quan sát kết quả trước khi chạy lại với cùng tên. Copy thư mục vào một thư mục đã tồn tại có thể tạo thêm một cấp tên tùy cách chọn đích, không phải luôn thay cây theo ý bạn.

`scp -r` theo các symlink gặp trong quá trình duyệt. Nếu nguồn có link trỏ ngoài cây, dữ liệu truyền có thể rộng hơn danh sách thư mục mà người dùng hình dung. Với cây không biết rõ, kiểm kê link và chọn chính sách trước. [Tùy chọn đệ quy của scp](https://man.openbsd.org/scp#r).

Không dùng SCP để “đồng bộ xóa”: tệp cũ ở đích không tự biến mất chỉ vì nguồn không còn. SCP cũng không có dry-run tương đương rsync và không phải công cụ resume tổng quát cho file gián đoạn.

### Giữ metadata khi có yêu cầu

Cờ `-p` giữ một số thông tin thời gian và mode theo khả năng cho phép. Nó không phải cam kết giữ đầy đủ owner, ACL, xattr, hard link và mọi thuộc tính filesystem.

Nếu mục tiêu chỉ là bàn giao nội dung, đừng tự động giữ mode quá rộng từ nguồn không tin cậy. Nếu mục tiêu là phục hồi một cây hệ thống, phải định nghĩa danh sách metadata cần giữ và công cụ phù hợp; một cờ ngắn không thay thế kiểm chứng.

### Dấu hai chấm và tên bắt đầu bằng ký tự đặc biệt

SCP dùng dấu `:` để nhận diện host/path. Với local file có dấu hai chấm, chỉ rõ đường local bằng prefix `./` hoặc absolute path, chẳng hạn `./report:2026.txt`, để tránh hiểu thành remote spec.

Đặt nháy quanh đường dẫn có khoảng trắng. Với tên bắt đầu bằng dấu gạch ngang, dùng đường rõ như `./-report.txt` thay vì truyền một token có thể bị hiểu như tùy chọn.

Wildcard remote và cách escape khác nhau giữa SCP cũ và SFTP. Nếu tên phức tạp, ưu tiên SFTP tương tác với đường rõ hoặc rsync với cách bảo vệ đối số phù hợp phiên bản; đừng thử thêm bớt nhiều lớp nháy trên dữ liệu thật.

### Khi gặp server cũ

`scp -O` buộc giao thức SCP cũ và có thể cần trong một số trường hợp tương thích. Đây không phải cờ tăng tốc hoặc cách sửa mọi lỗi SFTP.

Trước khi dùng, xác định server thực sự cung cấp gì, hạn chế nào đang có chủ đích và yêu cầu quoting của chế độ cũ. Không dùng `-O` để lách một tài khoản chỉ cho SFTP hoặc thay chính sách của server mà không có quyền.

Tương tự, không tắt kiểm tra filename bằng `-T` chỉ vì wildcard không khớp. Chọn tên file cụ thể và xem log trước; nới kiểm tra làm tăng mức tin cậy bạn đặt vào dữ liệu server trả về. [Tùy chọn tương thích và kiểm tra tên của scp trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/scp.1.html).


## 7. rsync qua SSH: bắt đầu bằng preview

### Điều kiện ở hai đầu

Với tài khoản shell lab:

```bash
ssh lab-files 'command -v rsync'
ssh lab-files 'rsync --version'
```

Nếu remote chỉ cho SFTP, hai lệnh có thể không được phép. Điều đó không chứng minh SSH hỏng; chọn công cụ nằm trong quyền tài khoản. Không tự sửa `ForceCommand` hoặc cấp shell chỉ để chạy rsync.

rsync qua remote shell không truyền trực tiếp từ remote A tới remote B trong một lệnh local có cả hai endpoint remote. Muốn chuyển giữa hai máy, chọn quy trình trung gian hoặc khởi chạy tại một phía được cấp quyền và làm rõ đường authentication. Không bật agent forwarding cho mọi host để chữa một câu lệnh hai-remote không phù hợp.

### Preview push một cây nhỏ

Với `LAB_DIR` và `REMOTE_LAB` từ phần 3:

```bash
rsync -rt --dry-run --itemize-changes \
  -e ssh \
  -- "$LAB_DIR/src/" "lab-files:$REMOTE_LAB/mirror/"
```

Ở đây:

- `-r` duyệt đệ quy các thư mục.
- `-t` giữ modification time, giúp lần sau so sánh ổn định hơn.
- `--dry-run` hoặc `-n` tính các thay đổi dự kiến mà không thực hiện cập nhật nội dung.
- `--itemize-changes` hoặc `-i` giải thích các mục sẽ được cập nhật.
- `-e ssh` chọn SSH làm chương trình vận chuyển.
- `--` kết thúc phần tùy chọn của rsync trong câu lệnh này.

Preview vẫn cần đọc nguồn, liên lạc remote và đánh giá metadata. Nó không giữ chỗ dung lượng, không khóa cây và không bảo đảm lần thật có điều kiện y hệt.

Chỉ khi đúng host, đúng nguồn, đúng đích và thay đổi đúng ý định, bỏ `--dry-run`:

```bash
rsync -rt --itemize-changes \
  -e ssh \
  -- "$LAB_DIR/src/" "lab-files:$REMOTE_LAB/mirror/"
RSYNC_STATUS=$?
printf 'rsync exit=%s\n' "$RSYNC_STATUS"
```

Lần đầu thường có nhiều mục mới. Lần kế tiếp với nguồn ổn định thường ít hoặc không có nội dung cần truyền; vẫn có thể có thay đổi thuộc tính theo bộ tùy chọn đang dùng.

### Đọc itemized output vừa đủ

Một dòng như `<f+++++++++ report.txt` trong push thường cho biết file mới được gửi tới phía nhận. Một dòng có `t` có thể chỉ ra khác biệt thời gian; dòng có `p` liên quan permissions khi tùy chọn tương ứng được dùng. Dòng `*deleting` biểu thị xóa, chỉ xuất hiện khi có chính sách xóa hoặc chế độ liên quan.

Ký hiệu hướng tùy ngữ cảnh push/pull, nên đừng học thuộc mọi dấu như “mũi tên chỉ remote”. Đối chiếu cấu trúc `YXcstpoguax` trong man page khi cần đọc đầy đủ.

Không thấy nội dung truyền trong quick check chưa chứng minh từng byte đang giống nhau. Không thấy deletion ở lệnh không có `--delete` cũng chưa có nghĩa đích không chứa file thừa.

### Preview pull

Tạo khu vực local riêng để nhận bản mirror:

```bash
mkdir -p -- "$LAB_DIR/pull"

rsync -rt --dry-run --itemize-changes \
  -e ssh \
  -- "lab-files:$REMOTE_LAB/mirror/" "$LAB_DIR/pull/"
```

Đọc lại hướng trước khi bỏ dry-run. Một thao tác pull có phía nhận ở laptop; nếu sau này thêm `--delete`, các tệp bị xóa nằm ở cây local được chọn.

### Cổng SSH và cổng daemon khác nhau

Không dùng `rsync --port=2222` để chọn cổng SSH. Với remote shell, dùng alias đã khai báo `Port` hoặc:

```bash
rsync -rt --dry-run --itemize-changes \
  -e 'ssh -p 2222' \
  -- "$LAB_DIR/src/" \
  labuser@files.lab.example:/home/labuser/transfer-lab.ABC123/mirror/
```

`--port` của rsync dùng cho kết nối daemon tương ứng, không đổi port trong lệnh SSH. Đọc nguyên endpoint và `-e` khi chẩn đoán timeout.

## 8. Dấu slash cuối nguồn quyết định bố cục rsync

Giả sử đã có thư mục local `shape-a` và `shape-b` rỗng:

```bash
mkdir -p -- "$LAB_DIR/shape-a" "$LAB_DIR/shape-b"

rsync -rt -- "$LAB_DIR/src" "$LAB_DIR/shape-a/"
rsync -rt -- "$LAB_DIR/src/" "$LAB_DIR/shape-b/"
```

Kết quả mong đợi:

```text
shape-a/
└── src/
    ├── report.txt
    ├── báo cáo.txt
    ├── .lab-note
    └── sub/
        └── data.txt

shape-b/
├── report.txt
├── báo cáo.txt
├── .lab-note
└── sub/
    └── data.txt
```

Nguồn `src` mang tên thư mục đó vào dưới đích đã tồn tại. Nguồn `src/` đưa nội dung của thư mục vào đích. Trong ví dụ này, đích đều đã tạo trước nên dễ nhận diện bố cục.

Quy tắc này cần được kiểm chứng trước khi dùng với một cây lớn. Đặc biệt, thay `src/` bằng một đường rộng hơn như thư mục home không còn là sửa dấu câu nhỏ; nó đổi toàn bộ phạm vi nguồn.

### Vì sao không thay bằng src/*?

Trong Bash mặc định, `*` mở rộng trước khi rsync chạy và không gồm các tên bắt đầu bằng dấu chấm. Lệnh với `src/*` thường truyền một danh sách con do shell chọn, khác với việc yêu cầu rsync duyệt toàn thư mục `src/`.

Dữ liệu lab có `.lab-note` để quan sát khác biệt. Khi cần toàn cây, dùng nguồn thư mục rõ ràng. Không dùng wildcard nhằm tránh hiểu dấu slash; nó tạo thêm một lớp chọn tên khác.

Tùy chọn shell như dotglob có thể làm kết quả wildcard khác mặc định. Script cần nêu điều kiện môi trường, không chỉ dựa vào những gì một terminal tình cờ mở rộng.

### Đích là file hay thư mục?

Copy một file tới đường cuối chưa tồn tại không có slash có thể tạo file với tên đó. Copy vào thư mục đã có đặt file dưới thư mục. Với nhiều nguồn, đích phải phù hợp cho nhiều mục.

Tạo trước thư mục đích giúp làm rõ ý định, nhưng không thay việc đọc lại lệnh. Không tạo một thư mục có tên giống file rồi ngạc nhiên vì xuất hiện thêm một cấp tên.

Dấu slash không phải cơ chế chống overwrite. Nếu file tương ứng đã có trong cây đích và được chọn để cập nhật, rsync có thể thay nó.

## 9. Chọn metadata và chính sách symlink

### Vì sao bài bắt đầu bằng -rt?

`-rt` phù hợp cho cây lab gồm file thường và thư mục, với mục tiêu cập nhật nội dung cùng modification time. Nó không cố giữ owner, group, mọi permission và thiết bị.

Một lệnh phổ biến là `rsync -a`, nhưng archive mode là một tập lựa chọn, không phải nghĩa “an toàn nhất cho mọi dữ liệu”. `-a` tương đương `-rlptgoD` trong trường hợp thông thường; nó không tự gồm giữ hard links, ACL và extended attributes.

Quyền đặt metadata phụ thuộc user nhận và filesystem. Nếu yêu cầu chỉ là gửi tài liệu vào thư mục user, dùng quyền root hoặc giữ owner hệ thống có thể không cần thiết. Nếu yêu cầu là phục hồi hệ thống, bỏ metadata cần thiết lại có thể làm bản phục hồi sai. [Các cờ archive và checksum trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/rsync.1.html).

### Nội dung và khả năng truy cập là hai yêu cầu riêng

Một file có hash đúng nhưng mode quá rộng có thể không đạt yêu cầu bảo mật. Một file có mode đúng nhưng nội dung cũ cũng không đạt yêu cầu bàn giao.

Nêu rõ tối thiểu:

| Nhóm | Ví dụ điều cần xác minh |
|---|---|
| Dữ liệu | Nội dung byte và số tệp cần có |
| Bố cục | Tên, cấp thư mục, không thiếu file ẩn |
| Quyền | Mode, ACL, owner/group cần thiết |
| Quan hệ | Symlink và hard link nếu có |
| Thuộc tính khác | xattr, sparse file hoặc metadata của filesystem |
| Sử dụng | Ứng dụng thực sự đọc/khôi phục được |

Không tự thêm `-A -X -H` vào mọi lệnh. Mỗi yêu cầu có chi phí, điều kiện hỗ trợ và quyền riêng; kiểm tra một cây mẫu trên filesystem đích.

### Symlink không đồng nhất giữa công cụ

Tạo link chỉ trong bộ dữ liệu lab để quan sát:

```bash
ln -s -- sub/data.txt "$LAB_DIR/src/link-data"
find "$LAB_DIR/src" -maxdepth 1 -type l -ls
```

Trước khi chạy lại một lệnh đệ quy, dự đoán cách công cụ xử lý:

- SFTP đệ quy không theo symlink trong cây.
- SCP đệ quy có thể theo link và truyền dữ liệu ở đích link.
- rsync với `-l`, bao gồm trong `-a`, giữ symlink như symlink.
- rsync với `-L` theo link để copy đối tượng mà link trỏ tới.

`-rt` ban đầu không hứa giữ link; rsync có thể báo bỏ qua đối tượng không phải file thường theo bộ tùy chọn. Đây là lúc chọn chính sách, không phải thêm `-L` để im cảnh báo.

Một link được giữ nguyên có thể trỏ ra ngoài cây khi mở trên đích; một link được theo có thể kéo dữ liệu ngoài phạm vi nguồn vào bản truyền. Kiểm tra nguồn và mục đích sử dụng trước khi quyết định.

Không thêm link trỏ tới private key, thư mục hệ thống hoặc dữ liệu thật để thử công cụ. Link nội bộ nhỏ ở trên đã đủ thể hiện khác biệt.

### Không mặc định dùng sudo ở một trong hai đầu

Chạy rsync local bằng sudo không tự cấp quyền sudo cho rsync remote. Ngược lại, sửa `--rsync-path` để chạy remote sudo đưa thêm yêu cầu privilege, lời nhắc và policy vào luồng.

Nếu tài khoản không ghi được thư mục ứng dụng, dùng khu vực staging được cấp rồi để quy trình triển khai có quyền phù hợp thực hiện bước cuối. Không nới quyền cả cây bằng `chmod 777` hoặc đẩy dưới root chỉ để bỏ lỗi permission.

## 10. Cập nhật khác biệt và kiểm tra nội dung

### Quick check không phải đọc toàn bộ file

Mặc định, rsync dùng kích thước và modification time để chọn file cần cập nhật. Một file có cùng size và mtime có thể bị bỏ qua dù nội dung đã khác do tác động bên ngoài.

Cờ `--checksum` hoặc `-c` thay cách chọn bằng phép so sánh checksum thích hợp. Nó có thể đọc nhiều dữ liệu ở cả hai phía và tốn I/O dù cuối cùng không truyền thêm byte nội dung. Không bật chỉ vì thấy chữ “checksum” rồi coi là tùy chọn miễn phí.

Phép kiểm trước truyền này khác kiểm tra tái tạo nội dung mà rsync thực hiện trong một lần truyền bình thường. `-c` không phải cờ bật mã hóa SSH và cũng không tự xác nhận phiên bản dữ liệu theo nghiệp vụ.

### Thí nghiệm local: cùng size và mtime nhưng khác byte

Chạy trong khu vực riêng, độc lập với file báo cáo:

```bash
mkdir -p -- "$LAB_DIR/check-src" "$LAB_DIR/check-dst"
printf 'AAAA\n' > "$LAB_DIR/check-src/sample.txt"
rsync -rt -- "$LAB_DIR/check-src/" "$LAB_DIR/check-dst/"

printf 'BBBB\n' > "$LAB_DIR/check-dst/sample.txt"
touch -r "$LAB_DIR/check-src/sample.txt" \
  "$LAB_DIR/check-dst/sample.txt"

cmp -- "$LAB_DIR/check-src/sample.txt" \
  "$LAB_DIR/check-dst/sample.txt"
```

`cmp` báo khác nhau là kết quả dự kiến của thí nghiệm. Sau đó so sánh hai preview:

```bash
rsync -rtn --itemize-changes \
  -- "$LAB_DIR/check-src/" "$LAB_DIR/check-dst/"

rsync -rtnc --itemize-changes \
  -- "$LAB_DIR/check-src/" "$LAB_DIR/check-dst/"
```

Với dữ kiện đã tạo, quick check có thể không liệt kê cập nhật nội dung cho `sample.txt`; checksum preview nhận ra nội dung khác. Chưa có bước sửa thật vì cả hai lệnh có `-n`.

Thí nghiệm này chỉ giải thích cách chọn file, không tạo ra yêu cầu luôn dùng checksum trên mọi cây lớn. Chọn mức kiểm chứng theo rủi ro, tính ổn định nguồn và chi phí chấp nhận được.

### Delta transfer và kỳ vọng hiệu năng

Khi cập nhật file remote có phần giống bản cũ, thuật toán rsync có thể gửi các phần khác thay vì gửi nguyên file. Lợi ích phụ thuộc hình dạng thay đổi và dữ liệu hiện có; không phải mọi lần sửa một byte đều làm lượng truyền chỉ tăng một byte.

Một file nén hoặc mã hóa có thể thay đổi nhiều phần khi tái tạo. Nhiều file mới cần truyền đầy đủ. Cây rất nhiều file nhỏ có thể bị giới hạn bởi metadata và latency thay vì băng thông.

Mô hình thuật toán là tận dụng các khối khớp, không phải đảm bảo hệ số tiết kiệm cố định. [Mô tả thuật toán rsync](https://rsync.samba.org/tech_report/).

### Không đồng bộ trực tiếp dữ liệu ứng dụng đang thay đổi rồi gọi là snapshot

Database, VM image, file log đang ghi và bộ file có quan hệ với nhau có thể đổi trong quá trình quét/truyền. Mỗi file riêng lẻ có thể được truyền theo quan sát ở một thời điểm khác nhau.

Dùng backup/export của ứng dụng, snapshot có tính nhất quán hoặc một khoảng tạm dừng ghi đã được quản lý khi yêu cầu cần dữ liệu nhất quán. Không thêm `-c` để thay thế điều phối ứng dụng; checksum không làm cây ngừng thay đổi.

Một exit status báo nguồn biến mất trong lúc truyền cũng có thể bắt nguồn từ workload đang hoạt động. Phân loại theo yêu cầu công việc, không tự bỏ mọi cảnh báo “vanished” như vô hại.


## 11. --delete: xóa ở phía nhận theo phạm vi đã chọn

Không có `--delete`, rsync cập nhật các mục được chọn nhưng thường giữ lại file thừa ở đích. Thêm `--delete` thay đổi mục tiêu: phía nhận loại những mục không thuộc tập nguồn đang đồng bộ trong phạm vi thư mục tương ứng.

Điều này có thể đúng với một mirror được quản lý, nhưng sai với thư mục nhận có file do người dùng tự tạo. Trước khi dùng, phải trả lời “ai sở hữu toàn bộ cây đích?” và “file nào chỉ tồn tại ở đích nhưng vẫn cần giữ?”.

### Thực hành local với đúng một file thừa

Dùng một cây thử riêng, không dùng mirror remote hoặc thư mục home:

```bash
mkdir -p -- "$LAB_DIR/delete-src" "$LAB_DIR/delete-dst"
printf 'Giữ lại\n' > "$LAB_DIR/delete-src/keep.txt"
rsync -rt -- "$LAB_DIR/delete-src/" "$LAB_DIR/delete-dst/"
printf 'File thừa chỉ dùng cho lab\n' > "$LAB_DIR/delete-dst/extra.txt"

rsync -rtn --delete --itemize-changes \
  -- "$LAB_DIR/delete-src/" "$LAB_DIR/delete-dst/"
```

Preview cần thể hiện `extra.txt` sẽ bị xóa ở `delete-dst`. Dừng nếu thấy tên ngoài phạm vi đó hoặc không giải thích được một dòng thay đổi.

Chỉ với cây lab vừa tạo, khi đã xác nhận đúng một file thừa:

```bash
rsync -rt --delete --max-delete=1 --itemize-changes \
  -- "$LAB_DIR/delete-src/" "$LAB_DIR/delete-dst/"
```

`--max-delete=1` đặt giới hạn số mục xóa; nó không làm cả lượt cập nhật trở thành một giao dịch có rollback. Nếu có lỗi hoặc chạm giới hạn, một số thay đổi có thể đã xảy ra. Đọc exit status và hiện trạng, không kết luận “không xong nghĩa là chưa làm gì”.

Bài không yêu cầu chạy delete remote. Chỉ sau khi có cây remote do job sở hữu hoàn toàn, kế hoạch phục hồi và phạm vi đã được phê duyệt mới chuyển chính sách này vào automation thật.

### Pull cũng có thể xóa local

Với câu lệnh dạng:

```text
rsync ... --delete host:/nguon/ /dich-local/
```

phía nhận là `/dich-local/`. Không đọc `--delete` như “xóa file trên server” trong mọi trường hợp. Dấu hai chấm chỉ ra nơi remote; thứ tự source/destination xác định nơi bị cập nhật và xóa.

Một biến nguồn rỗng, một mount nguồn bị mất hoặc một đường đích rộng hơn dự kiến có thể làm preview khác hoàn toàn ý định. Kiểm tra đường dẫn và các điều kiện tồn tại của dữ liệu trước mỗi job, đặc biệt khi có xóa.

### Exclude không tự là quy tắc dọn rác

Ví dụ preview bỏ qua thư mục cache và file tạm trong cây nguồn:

```bash
rsync -rtn --itemize-changes \
  --exclude='/cache/' \
  --exclude='*.tmp' \
  -e ssh \
  -- "$LAB_DIR/src/" "lab-files:$REMOTE_LAB/mirror/"
```

Dấu nháy giữ pattern cho rsync xử lý, tránh Bash mở rộng trước. Dấu `/` đầu pattern ở đây neo vào gốc tập truyền, không phải root filesystem của máy.

Trong trường hợp filter thông thường, exclude còn bảo vệ các mục tương ứng khỏi deletion. `--delete-excluded` thay ý nghĩa này và có thể xóa cả những mục trước đó bạn tưởng được giữ.

Không thêm `--delete-excluded` chỉ vì thấy cache còn trên đích. Xác định cache thuộc job, người dùng hay ứng dụng; kiểm tra filter thực tế bằng dry-run có cùng bộ tùy chọn. [Chính sách xóa và filter của rsync](https://download.samba.org/pub/rsync/rsync.1#FILTER_RULES).

### Không có một chuỗi cờ mặc định cho mọi môi trường

`--ignore-existing` bỏ qua cập nhật một số file đã có, nhưng không xác minh chúng đã đầy đủ. `--update` ưu tiên điều kiện thời gian, nhưng timestamp có thể không biểu diễn phiên bản nghiệp vụ. `--remove-source-files` còn xóa file ở phía gửi sau điều kiện của nó và không thuộc mục tiêu mirror thông thường.

Không gộp các tùy chọn này để “chạy cho an toàn” khi chưa hiểu chúng thay tập dữ liệu như thế nào. Mỗi ca nên có yêu cầu bằng lời, sau đó mới chọn cờ và viết phép thử.

## 12. Gián đoạn, tệp tạm và công bố dữ liệu

### Ba loại hoàn tất cần tách

Một job có thể đã xác thực SSH nhưng chưa truyền hết. Nó có thể truyền đủ byte nhưng chưa được ứng dụng chấp nhận. Nó cũng có thể cập nhật được một số file trong cây trước khi file còn lại lỗi.

Phân biệt:

1. Kết nối đã thiết lập.
2. Lượt truyền hoàn tất theo công cụ.
3. Tập dữ liệu đã xác minh và được publish cho người dùng/ứng dụng.

Không phát thông báo “đã bàn giao” chỉ vì thấy progress đạt 100% ở một file trong nhiều file.

### SCP và SFTP khi bị ngắt

Nếu SCP bị ngắt, không xem file có cùng tên ở đích như bản hoàn chỉnh. Dùng tên tạm riêng hoặc truyền lại vào một đích mới, rồi đối chiếu.

SFTP resume chỉ phù hợp khi phần đã có là prefix đúng của cùng phiên bản nguồn. Nếu một file đang được tạo lại dưới cùng tên, việc giữ nguyên tên không bảo đảm nội dung cùng phiên bản.

Với dữ liệu ổn định, ghi nhận tên nguồn, kích thước, hash hoặc version để quyết định có thể resume. Với dữ liệu không chắc chắn, bắt đầu lại vào tên mới thường dễ kiểm chứng hơn nối tiếp mù.

### rsync với partial-dir

Có thể giữ dữ liệu một phần trong vùng riêng do user nhận kiểm soát:

```bash
rsync -rt --itemize-changes \
  --partial-dir=.rsync-partial \
  --info=progress2 \
  -e ssh \
  -- "$LAB_DIR/src/" "lab-files:$REMOTE_LAB/mirror/"
```

Khi cần chạy lại, giữ cùng nguồn ổn định, cùng đích và cùng lựa chọn phù hợp. rsync có thể tận dụng phần còn lại, nhưng không hứa tốc độ cố định hoặc bỏ qua kiểm chứng.

Không chọn một thư mục partial dùng chung mà user khác ghi được, chẳng hạn một đường tạm chung không có isolation. Thư mục nhận cần có dung lượng cho dữ liệu đích và các file trung gian.

`-P` của rsync tương đương `--partial --progress`, không phải cổng và cũng không giống hoàn toàn việc đặt partial-dir riêng. Chọn rõ cơ chế bạn muốn thay vì viết cờ ngắn theo thói quen.

### Vì sao không tự thêm --inplace hoặc --append?

`--inplace` thay đổi file đích tại chỗ, có thể làm người đọc thấy nội dung đang được sửa và có hệ quả với hard links hoặc snapshot. Nó không phải mặc định cần thiết để resume.

`--append` giả định quan hệ đặc biệt giữa dữ liệu hiện có và phần tiếp theo. `--append-verify` có thêm kiểm tra nhưng vẫn không biến mọi tệp bất kỳ thành nguồn nối tiếp hợp lệ.

Đối với file lab thông thường, dùng luồng mặc định và partial-dir trước. Nếu một workload cần cờ đặc thù, xây phép thử riêng với tính nhất quán, dung lượng và khả năng phục hồi đã biết.

### Từng file không phải toàn cây

rsync mặc định thường xây file thay thế rồi đổi tên vào vị trí khi cập nhật một file, nếu điều kiện cho phép. Điều đó không có nghĩa cả cây đổi cùng một thời điểm.

`--delay-updates` có thể gom một số bước đổi tên về cuối, nhưng cũng không cung cấp một transaction nguyên tử cho toàn bộ release. Nếu ứng dụng cần đọc nhất quán nhiều file, dùng staging theo version và bước publish do ứng dụng/quy trình triển khai kiểm soát.

Không chạy đồng thời hai job ghi cùng mirror nếu chưa có thiết kế phối hợp. Tên tạm không giải quyết mọi xung đột khi hai job cùng cho rằng mình sở hữu đích.

### Ghi lỗi và chạy lại

Sau khi lỗi, giữ log đủ để biết nguồn/đích, exit status và tên mục lỗi. Quan sát dữ liệu hiện tại trước khi xóa mọi file một phần. Có thể chạy lại với preview để xem phần còn cần cập nhật.

Không xóa một cây đích đang dùng rồi truyền lại từ đầu chỉ để có trạng thái “sạch”. Việc đó đổi một lỗi cập nhật thành gián đoạn dịch vụ và mất dữ liệu có thể phục hồi.

## 13. Xác minh: chọn bằng chứng đúng với yêu cầu

### Mức kiểm đơn giản cho một file ổn định

Trong lab có shell remote và đường chỉ gồm các tên an toàn đã tạo:

```bash
sha256sum -- "$LAB_DIR/src/report.txt"
```

Sau đó đăng nhập remote, dùng đúng đường thật:

```bash
ssh lab-files
sha256sum -- /home/labuser/transfer-lab.ABC123/inbox/report.scp.txt
exit
```

Đối chiếu chuỗi hash, không đối chiếu phần tên file. Các dòng command remote này phải được nhập ở shell remote; biến local `REMOTE_LAB` không tự tồn tại ở đó.

Dùng đường cụ thể giúp tránh thêm một bài toán quoting shell remote vào phép xác minh cơ bản. Không ghép tên file tùy ý vào một chuỗi `ssh host "command ..."` mà không xử lý đúng cú pháp ở cả local và remote.

### Hash không giải quyết nguồn dữ liệu sai

Hai hash giống nhau cho thấy nội dung được so khớp trong điều kiện đó, nhưng nếu file nguồn đã sai hoặc cả manifest lẫn dữ liệu bị một bên không tin cậy thay cùng lúc, phép đối chiếu chưa chứng minh bản phát hành hợp pháp.

Mã hóa SSH bảo vệ kênh đã xác thực; checksum giúp kiểm chứng dữ liệu được chọn. Chữ ký phát hành, nguồn manifest tin cậy và quy trình phê duyệt là những yêu cầu khác nếu bài toán cần.

Không dùng checksum như lý do bỏ host key checking. Nếu xác thực server sai, bạn có thể đang upload đúng byte tới sai nơi.

### Kiểm tra một cây

Với cây gồm tên lab kiểm soát được, có thể tạo manifest tương đối để đối chiếu bên nhận hoặc dùng phép kiểm checksum sau truyền. Cần thống nhất cách xử lý symlink, file ẩn và tên đặc biệt.

Đừng xây manifest tổng quát bằng `for f in $(find ...)`: shell có thể tách tên ở khoảng trắng và ký tự xuống dòng. Với tên tùy ý, dùng công cụ có giao diện NUL-safe và định dạng manifest phù hợp.

Một preview checksum rsync sau truyền có thể giúp tìm khác biệt:

```bash
rsync -rtnc --itemize-changes \
  -e ssh \
  -- "$LAB_DIR/src/" "lab-files:$REMOTE_LAB/mirror/"
```

Dùng cùng tập file và chính sách link phù hợp. Nếu cây đã thêm link ở phần 9, điều chỉnh chính sách có chủ đích; không bỏ qua cảnh báo rồi gọi là cây giống nhau.

Không có `--delete`, preview này không khẳng định đích không có file thừa. Nó cũng không xác nhận metadata mà bạn không yêu cầu giữ. Mỗi kết luận phải gắn với những thuộc tính thực sự đã được kiểm.

### Kiểm tra phục hồi và sử dụng

Với tài liệu, mở một số file đại diện bằng ứng dụng phù hợp. Với cấu hình, dùng bộ kiểm tra cấu hình của phần mềm. Với backup ứng dụng, thử phục hồi trong môi trường riêng theo quy trình.

Không chạy binary hoặc script vừa tải từ nguồn chưa tin cậy chỉ để “kiểm tra file”. Kiểm chứng nội dung và provenance trước khi cấp khả năng thực thi.

Một bản sao có checksum đúng nhưng không thể phục hồi do thiếu metadata, khóa giải mã hoặc file phụ trợ vẫn không đạt mục tiêu backup. Bài này cung cấp kỹ thuật truyền; người quản trị cần nối nó với mục tiêu phục hồi cụ thể.

## 14. Hiệu năng và automation có kiểm soát

### Đo trước khi đổi nhiều tùy chọn

Một lượt truyền chậm có thể do network, CPU mã hóa, disk I/O, số lượng file nhỏ, quota hoặc server giới hạn request. Một tỷ lệ progress không đủ chỉ ra nút thắt.

Đo với dữ liệu đại diện và ghi kích thước, số file, thời gian, loại dữ liệu cùng tình trạng hai đầu. Không thay cipher hoặc tắt kiểm tra bảo mật chỉ vì muốn tăng tốc một lần copy.

Nén `-C` của SSH/SFTP/SCP hoặc `-z` của rsync có thể hữu ích với văn bản chưa nén trên đường mạng hạn chế. Dữ liệu đã nén thường ít lợi ích hơn và có thể tốn CPU. Không bật đồng thời mọi lớp nén theo thói quen.

### Giới hạn băng thông đúng đơn vị

SFTP và SCP dùng `-l` với đơn vị Kbit/s theo tài liệu của chúng. rsync dùng `--bwlimit` theo quy tắc đơn vị riêng, thông thường được hiểu theo byte mỗi giây với các hậu tố hỗ trợ.

Đừng chuyển cùng một số từ công cụ này sang công cụ khác rồi gọi là cùng tốc độ. Ghi rõ bit/byte và cơ số của cấu hình. Khi cần một giá trị chính xác cho vận hành, xem man page phiên bản đang dùng.

### Timeout không giống nhau

SSH `ConnectTimeout` giới hạn một số giai đoạn thiết lập kết nối, không phải thời gian tối đa của toàn job. SSH keepalive có thể phát hiện peer không phản hồi theo cấu hình. rsync `--timeout` là timeout I/O của rsync; `--contimeout` dùng cho kết nối daemon tương ứng.

Một job có chính sách thời gian tổng cần lớp điều phối riêng và cơ chế xử lý dữ liệu một phần. Không coi một tùy chọn timeout là cam kết cây đích sẽ rollback khi hết giờ.

### Lưu exit status trước lệnh khác

Ví dụ:

```bash
rsync -rt --itemize-changes -e ssh \
  -- "$LAB_DIR/src/" "lab-files:$REMOTE_LAB/mirror/"
TRANSFER_STATUS=$?

printf 'transfer exit=%s\n' "$TRANSFER_STATUS"
```

Biến `$?` thay sau mỗi lệnh. Nếu chạy `printf` hoặc một phép kiểm khác trước khi lưu, bạn có thể đọc status của lệnh đó thay vì lệnh truyền.

Trong Bash, nếu pipe log qua `tee`, status mặc định của pipeline thường là lệnh cuối. Script production cần xử lý pipeline đúng, chẳng hạn dùng `pipefail` hoặc thu trạng thái từng thành phần có chủ đích. Không thêm một dòng “SUCCESS” vô điều kiện ở cuối.

### Tài khoản automation

Dùng identity và vùng ghi phù hợp công việc, hạn chế quyền theo chính sách. Một user chỉ cần upload vào inbox không cần quyền ghi toàn bộ cây ứng dụng.

Chuẩn bị host trust, agent/key hoặc cơ chế authentication không tương tác trước khi chạy job. Không dùng password trong file batch hoặc tắt host checking để job khỏi dừng.

Tránh job chồng nhau bằng cơ chế điều phối/khóa phù hợp. Nhật ký nên đủ truy vết lần chạy và phạm vi, đồng thời tránh lộ bí mật hoặc danh sách dữ liệu nhạy cảm không cần thiết.

Chỉ báo hoàn tất sau khi cả lượt truyền và các phép kiểm bắt buộc đạt yêu cầu. Nếu chấp nhận một loại cảnh báo, ghi rõ điều kiện được chấp nhận và ai quyết định, thay vì đổi mọi nonzero thành thành công.


## 15. Chẩn đoán lỗi theo lớp

### Không tới được endpoint

Các lỗi timeout, connection refused hoặc không phân giải tên xảy ra trước khi truyền nội dung. Kiểm tra hostname, port, DNS, route, VPN, firewall và trạng thái dịch vụ theo quyền được cấp.

So sánh cấu hình alias thực tế; `scp -p 2222` không chọn port như `ssh -p 2222`. Với rsync, xem có vô tình dùng `::` hoặc `--port` thay đường SSH không.

Không lặp lại upload liên tục khi lỗi là kết nối. Một lần thử SSH có log phù hợp hoặc SFTP verbose thường giúp khoanh vùng rõ hơn.

### Host key changed hoặc unknown host

Dừng để xác minh danh tính server. Có thể là thay máy/luân chuyển key hợp lệ, cũng có thể là DNS hoặc đường đi sai. Dùng kênh quản trị đáng tin để quyết định cập nhật known_hosts.

Không giải quyết bằng xóa mọi known_hosts hoặc chấp nhận fingerprint bất kỳ. Truyền file đúng tới sai host vẫn là sự cố.

### Permission denied khi xác thực

Phân biệt lỗi SSH authentication với lỗi quyền filesystem được in sau khi đã xác thực. Xem user, identity, agent, policy server và phương thức yêu cầu.

Dùng debug có chủ đích:

```bash
sftp -v lab-files
scp -v "$LAB_DIR/src/report.txt" \
  "lab-files:$REMOTE_LAB/inbox/debug-report.txt"
```

Lệnh SCP debug vẫn truyền và có thể overwrite tên đó; chỉ chạy trong vùng lab. Debug không phải dry-run. Không công bố log chứa tên host/user/path nội bộ trên kênh không phù hợp.

### SSH shell được nhưng SFTP không mở

Có thể subsystem SFTP thiếu, bị cấu hình khác hoặc bị policy chặn. SCP hiện đại dùng SFTP nên cũng có thể thất bại cùng lớp này dù `ssh host` mở shell được.

Kiểm tra với quản trị viên; không tự mặc định `-O` là giải pháp lâu dài. Nếu tài khoản được thiết kế chỉ chạy một command, quyền shell/SFTP/rsync có thể khác theo chủ đích.

Ngược lại, SFTP được nhưng `ssh host command` không chạy có thể đúng với tài khoản chỉ cho SFTP. Không coi đó là lỗi cần cấp thêm shell.

### rsync: command not found

Remote shell đã có thể chạy nhưng không tìm thấy chương trình rsync theo môi trường của nó. Kiểm tra chương trình và PATH trong phiên non-interactive theo quyền được cấp.

Không copy một binary rsync ngẫu nhiên lên server rồi chạy. Cài gói đã được quản lý hoặc dùng đường chương trình được quản trị xác nhận. Nếu tài khoản không có quyền thực thi remote, chuyển sang SFTP phù hợp hơn.

### Protocol data stream hoặc protocol version mismatch

Ngoài khác biệt phiên bản, output từ shell startup trong phiên non-interactive có thể làm nhiễu giao thức rsync. Một script profile in lời chào ra stdout cho mọi lệnh là ví dụ cần xem xét.

Khoanh vùng bằng lệnh remote nhỏ và log; không xóa hàng loạt profile. Sửa đúng điều kiện in thông báo trong cấu hình được phép quản trị, giữ stdout của giao thức sạch. [Gợi ý chẩn đoán môi trường shell của rsync](https://rsync.samba.org/FAQ.html).

### Đã xác thực nhưng không tạo/đổi tên được file

Kiểm tra đường đích, quyền thư mục cha, chroot, quota, dung lượng và mount read-only. Một user có quyền đọc thư mục không đồng nghĩa được tạo hoặc thay file trong đó.

Thao tác thay file có thể cần quyền trên thư mục ngoài quyền của file. Một lượt truyền có thể ghi dữ liệu nhưng thất bại khi đặt timestamp hoặc đổi tên; đọc dòng lỗi cụ thể thay vì cho mọi lỗi cùng nhãn “permission”.

Không dùng `chmod 777` hoặc sudo diện rộng để bỏ triệu chứng. Chọn vùng ghi được cấp, hoặc yêu cầu thay quyền hẹp phù hợp mục tiêu.

### No such file hoặc bố cục khác mong đợi

Kiểm tra đang ở shell local, shell remote hay prompt SFTP. Xem `pwd/lpwd` và thay đúng placeholder. Một đường absolute trong chroot không nhất thiết giống đường absolute của filesystem host.

Với rsync, kiểm tra slash cuối nguồn và việc đích đã tồn tại. Với wildcard, xem shell/client nào đang mở rộng. Dùng một tên cụ thể trước khi thử pattern.

### Partial transfer, vanished files và giới hạn xóa

Một số status rsync thường cần phân loại:

| Status | Ý nghĩa cần xem xét | Hành động |
|---|---|---|
| 0 | Công cụ hoàn tất thành công | Thực hiện kiểm chứng nghiệp vụ còn yêu cầu |
| 23 | Có phần truyền không hoàn tất vì lỗi | Đọc tên mục lỗi, quyền và I/O; không báo đủ dữ liệu |
| 24 | Có nguồn biến mất trong quá trình truyền | Xem workload và yêu cầu tính nhất quán |
| 25 | Đạt giới hạn xóa | Kiểm tra thay đổi đã xảy ra và tập xóa còn lại |
| 30 | Timeout truyền/nhận | Xem đường mạng, peer và dữ liệu một phần |

Tra bảng của phiên bản đang dùng cho mã khác. Không bỏ qua 23/24 chỉ vì phần lớn file đã tới đích. Với cây log thay đổi liên tục, việc chấp nhận file biến mất phải được xác định trước theo mục tiêu, không phải biện hộ sau sự cố. [Exit values của rsync](https://download.samba.org/pub/rsync/rsync.1#EXIT_VALUES).

### Tên hoặc nội dung “tiếng Việt bị lỗi”

SFTP/SCP không tự đổi encoding nội dung file để ứng dụng hiển thị đúng. Terminal/font/locale có thể hiển thị tên hoặc nội dung khác mà byte vẫn giữ nguyên; ngược lại, một công cụ xử lý nội dung khác có thể đã thay byte trước khi truyền.

Đối chiếu hash và xem encoding ở lớp tạo/đọc dữ liệu. Không chạy chuyển mã hàng loạt trên bản gốc trước khi xác định lỗi thuộc tên file, nội dung hay hiển thị.

Nếu tên file qua các filesystem có quy tắc Unicode/case khác nhau, kiểm tra một bộ mẫu có tên gần nhau trước khi truyền cả cây. Đừng suy rằng hai tên nhìn giống nhau luôn là cùng chuỗi byte.

## 16. Bài thực hành tổng hợp

### Phạm vi và điều kiện

Phần A chỉ cần Ubuntu local có rsync. Phần B cần một endpoint SSH/SFTP được cấp, host key đã xác minh và vùng lab riêng. Phần C cần thêm quyền chạy rsync ở remote.

Không có remote không cản việc học slash, quick check, dry-run và delete trong cây cục bộ. Ghi rõ phần nào chưa thực hiện, không gán PASS cho thao tác chỉ mới đọc ví dụ.

### Phần A — Hiểu cây và preview trên local

1. Tạo dữ liệu như phần 3, ghi đường lab thật.
2. Thực hiện hai cách copy `src` và `src/` vào hai đích đã tạo. Vẽ lại bố cục rồi kiểm tra bằng `find`.
3. So sánh với wildcard và tìm lý do file ẩn có thể thiếu.
4. Thực hiện thí nghiệm cùng size/mtime nhưng khác nội dung, đối chiếu quick check và checksum preview.
5. Tạo cây delete riêng; đọc preview trước khi cho phép xóa đúng file thừa của bài.
6. Nếu thêm symlink, chỉ dùng link nội bộ lab và ghi chính sách của từng công cụ.

Kết quả cần nêu chính xác cây nào bị sửa và thuộc tính nào chưa kiểm chứng. Không dùng thư mục Documents, home hoặc repository đang làm việc thay cây lab cho phần delete.

### Phần B — SFTP và SCP

1. Kiểm tra alias, user, port, identity và host trust.
2. Tạo hoặc nhận đường sandbox remote thật.
3. Dùng SFTP ghi `pwd`, `lpwd`; upload bằng tên tạm, lấy lại một file và đối chiếu.
4. Truyền file có khoảng trắng với đường rõ; xác nhận đúng tên ở hai đầu.
5. Dùng SCP truyền một file với tên khác, download về tên local mới, so sánh byte.
6. Ghi sự khác nhau giữa interactive SFTP và một lệnh copy SCP, cùng giới hạn của cả hai với mirror.

Không dùng cùng tên cuối của ứng dụng hoặc một file đang được dùng. Nếu gặp overwrite bất ngờ trong lab, dừng, xác định đường và dữ liệu đã thay trước khi lặp lại.

### Phần C — rsync qua SSH

1. Xác nhận rsync và quyền chạy remote.
2. Preview push `src/` tới mirror lab bằng `-rt`. Không có delete trong lần đầu.
3. Chạy thật sau khi đọc đúng scope.
4. Preview lần hai với nguồn ổn định.
5. Thay một file lab rồi preview lại, chỉ ra mục dự kiến cập nhật.
6. Pull preview vào một thư mục local riêng.
7. Dùng phép checksum sau truyền nếu cần và ghi rõ nó không khẳng định vắng file thừa.
8. Phân tích chính sách delete bằng lời; không cần chạy delete remote để hoàn thành bài.

Nếu nguồn đã thêm symlink, chọn rõ có giữ link, bỏ link hay theo link. Đừng dùng một lần chạy có warning rồi báo “mọi file đã giống nhau”.

### Mẫu báo cáo thực hành

```text
Máy local và phiên bản công cụ:
Host alias / user / port:
Cách xác minh host key:
Đường nguồn và đường đích thực tế:
Hướng truyền:
Công cụ và protocol/mode dự kiến:
Tập file được chọn, kể cả file ẩn và link:
Metadata cần giữ:
Preview và các dòng thay đổi đã giải thích:
Exit status của lần thật:
Phép xác minh nội dung/bố cục/quyền:
Phần chưa kiểm chứng:
File tạm hoặc partial còn lại:
Chính sách kết thúc/dọn lab:
```

Không kèm private key, passphrase hay password. Cần đủ thông tin tái hiện quyết định và kết luận, không cần công bố dữ liệu thật của hệ thống.

### Kết thúc lab

Đóng các phiên SSH/SFTP đã mở và kiểm kê đúng hai sandbox local/remote. Chỉ xóa khi chắc đó là đường được tạo riêng cho lần thực hành và không còn dữ liệu cần giữ.

Nếu dọn bằng lệnh đệ quy, trước hết in đường đã resolve, xác minh nó nằm trong sandbox mong muốn và không rỗng hoặc trỏ tới thư mục cha rộng. Bài không cung cấp lệnh xóa tổng quát dùng biến để tránh copy nhầm vào một môi trường khác.

Có thể giữ thư mục lab đến khi đối chiếu xong. Kết thúc phiên terminal không tự xóa mọi file dữ liệu đã truyền; vòng đời kết nối và vòng đời dữ liệu khác nhau.

## 17. Câu hỏi tình huống

Tự trả lời trước khi đọc phần đối chiếu.

### Đề bài

**1. Port không đúng.** Một người viết `scp -p 2222 report.txt user@host:inbox/` và nhận lỗi khác mong đợi. Vì sao câu lệnh không biểu diễn cổng SSH 2222?

**2. Tài khoản SFTP-only.** SFTP hoạt động, scp trên client mới cũng hoạt động, nhưng rsync qua SSH thất bại khi chạy command. Có cần kết luận firewall chặn rsync không?

**3. Mất file ẩn.** Một job dùng `rsync ... src/* dest/` bỏ sót cấu hình `.lab-note`. Bộ phận nào chọn danh sách trước khi rsync chạy?

**4. Sai một cấp thư mục.** Đích đã tồn tại, muốn đưa nội dung `src` vào mirror nhưng kết quả có `mirror/src`. Cần xem phần nào của đường nguồn?

**5. Same size, same mtime.** Hai file có cùng kích thước và thời gian sửa nhưng khác byte. Vì sao quick check có thể bỏ qua, và cờ nào phục vụ phép chọn bằng nội dung?

**6. Resume nhầm phiên bản.** Upload bị gián đoạn; nguồn được tạo lại dưới cùng tên. Người vận hành dùng `reput` ngay. Điều kiện nào của resume chưa được bảo đảm?

**7. Mirror có dữ liệu người dùng.** Đích chứa file upload mới từ khách hàng, không có ở nguồn quản trị. Có nên thêm `--delete` để “đồng bộ sạch” không?

**8. Pull với delete.** Nguồn là remote, đích là laptop. `--delete` tác động phía nào?

**9. Archive chưa đủ.** Yêu cầu phục hồi cần ACL và hard links, nhưng job chỉ dùng `-a`. Có đủ căn cứ nói metadata đã giữ hết không?

**10. Symlink ngoài cây.** Một cây được copy bằng `scp -r` có link tới vùng khác. Vì sao phạm vi byte truyền có thể khác cây tên mà người dùng nhìn?

**11. Progress 100%, status 23.** Một file đạt 100%, nhưng rsync kết thúc 23. Job có nên báo đầy đủ dữ liệu không?

**12. Checksum khớp nhưng server sai.** Người dùng tắt host checking và upload, sau đó hash khớp. Yêu cầu nào vẫn chưa được đáp ứng?

**13. Root local không giúp remote.** rsync local chạy sudo nhưng remote vẫn báo không ghi được `/srv/app`. Vì sao hai quyền không tự nối với nhau?

**14. Chuyển từ scp cũ sang mới.** Một script dùng nhiều lớp quoting cho wildcard cũ bắt đầu thất bại sau thay đổi client. Vì sao cần xác định mode thay vì thêm tiếp dấu nháy?

**15. Preview hôm qua.** Một dry-run hôm qua hợp lệ. Hôm nay nguồn mount bị mất, thư mục mountpoint rỗng nhưng còn tồn tại. Có thể chạy thật với delete chỉ dựa vào preview cũ không?

### Đối chiếu

**1.** SCP dùng `-P` chữ hoa để chọn port; `-p` giữ một số metadata. Alias SSH có `Port` giúp giảm nhầm giữa công cụ.

**2.** Chưa. rsync qua SSH cần thực thi rsync remote, khác quyền truy cập subsystem SFTP. Kiểm tra policy tài khoản trước khi suy lỗi mạng hoặc cấp thêm shell.

**3.** Bash mở rộng wildcard, theo mặc định không gồm tên bắt đầu bằng dấu chấm. Nguồn thư mục `src/` cho rsync duyệt cây có ý nghĩa khác.

**4.** Xem slash cuối nguồn: với đích đã tồn tại trong ví dụ, `src` mang thêm tên thư mục, `src/` mang nội dung. Preview một cây nhỏ trước khi sửa lệnh thật.

**5.** Mặc định chọn theo size/mtime; `-c` hoặc `--checksum` thay tiêu chí chọn. Nó đọc dữ liệu và có chi phí, không phải phép khóa nguồn hay xác minh phiên bản nghiệp vụ.

**6.** Phần remote phải là prefix đúng của cùng nguồn đang tiếp tục. Cùng tên không bảo đảm cùng nội dung. Xác minh hoặc truyền lại vào tên tạm mới.

**7.** Không khi chưa có chính sách xác định quyền sở hữu và cách bảo vệ dữ liệu đó. Mirror chỉ phù hợp khi hiểu toàn phạm vi phía nhận; file hợp pháp chỉ ở đích có thể bị xóa.

**8.** Phía nhận là laptop. Luôn đọc hướng và đường đích, không gắn khái niệm delete cố định với remote.

**9.** Chưa. Archive mode không tự gồm mọi thuộc tính, gồm các yêu cầu nêu trong đề. Xác định cờ, quyền và filesystem hỗ trợ rồi kiểm chứng phục hồi.

**10.** SCP đệ quy theo link có thể lấy dữ liệu đích ngoài cây. Kiểm kê link và chọn công cụ/chính sách phù hợp, không thêm link nhạy cảm để thử.

**11.** Không. Status 23 báo có phần truyền lỗi. Đọc file nào không hoàn tất và các phép kiểm bắt buộc; progress một file không đại diện toàn job.

**12.** Chưa chứng minh server đích hợp pháp. Hash nội dung không thay host authentication, và truyền đúng dữ liệu tới sai máy vẫn sai mục tiêu.

**13.** Quyền local và remote là hai ngữ cảnh. Dùng vùng staging được cấp hoặc quy trình triển khai đúng quyền; không nới permission diện rộng để bỏ lỗi.

**14.** scp hiện đại dùng SFTP mặc định từ OpenSSH 9.0, trong khi mode cũ có xử lý shell khác. Xác định mode, dùng đường cụ thể và kiểm thử trong lab; thêm quoting mù có thể làm tên sai hơn.

**15.** Không. Preview chỉ phản ánh thời điểm quan sát. Job có delete cần kiểm tra điều kiện nguồn thật sự sẵn sàng, mount đúng và scope hiện tại; thư mục tồn tại rỗng chưa đủ chứng minh nguồn hợp lệ.

## 18. Những quyết định cần mang vào công việc thật

Trước khi truyền, định danh endpoint và chọn phạm vi dữ liệu. Với một file, SCP đơn giản; với thao tác tương tác hoặc tài khoản giới hạn, SFTP thường phù hợp; với cập nhật nhiều lần, rsync cung cấp khả năng preview và điều khiển đồng bộ rõ hơn.

Trước khi dùng xóa hoặc resume, xác minh những giả định riêng của chúng. Trước khi công bố dữ liệu, kiểm tra theo yêu cầu nội dung, bố cục và quyền. Khi có lỗi, ghi trạng thái thực tế thay vì biến mọi lần chạy thành thành công bằng một dòng thông báo cuối.

Một quy trình tốt có thể giải thích chính xác nguồn nào được chọn, đích nào bị thay đổi và bằng chứng nào đủ để nói dữ liệu đã sẵn sàng sử dụng.
