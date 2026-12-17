# Sao lưu /etc, danh sách gói, dữ liệu người dùng và cấu hình dịch vụ

## Mục tiêu bài học

Sau bài này, bạn có thể lập một bộ sao lưu đủ để dựng lại môi trường Ubuntu, phân biệt dữ liệu cần giữ với phần có thể cài lại, và thử phục hồi mà không ghi đè hệ thống đang chạy.

Bài thuộc phạm vi quản trị Linux trên máy trạm và máy chủ, dùng Ubuntu làm môi trường thực hành. Các lệnh APT và Snap ở đây không áp dụng nguyên xi cho mọi bản phân phối. Nội dung tập trung vào sao lưu theo tệp để chuẩn bị cho cài lại hoặc nâng cấp LTS; không thay thế ảnh đĩa, bản sao phân vùng khởi động hay quy trình khôi phục toàn bộ máy.

## 1. Một bộ sao lưu cần trả lời bốn câu hỏi

1. **Máy được cấu hình như thế nào?** Giữ cấu hình trong `/etc` và các vị trí cấu hình riêng của ứng dụng.
2. **Cần cài lại phần mềm nào?** Lưu tên gói, phiên bản, kiến trúc, nguồn cài và trạng thái cài đặt.
3. **Dữ liệu không thể tải lại ở đâu?** Bao gồm tài liệu người dùng, dữ liệu ứng dụng và nội dung do dịch vụ tạo.
4. **Cần điều kiện gì để dùng lại dữ liệu?** Quyền truy cập, UID/GID, khóa giải mã, bí mật ứng dụng, phiên bản phần mềm và thứ tự phục hồi.

Một danh sách gói giúp tái dựng phần mềm, nhưng không chứa nội dung tài liệu. Một bản sao `/etc` chứa nhiều cấu hình, nhưng không tự chứa cơ sở dữ liệu của dịch vụ. Hai loại này phải được liên kết bằng một bản ghi mô tả cùng bộ sao lưu.

### Bản đồ phạm vi

| Nhóm | Nên kiểm kê và sao lưu | Điểm dễ bỏ sót |
|---|---|---|
| Cấu hình hệ thống | `/etc`, đặc biệt cấu hình mạng, lưu trữ, xác thực và APT | Tệp đích của liên kết tượng trưng có thể nằm ngoài `/etc` |
| Gói DEB/APT | Danh sách gói đang cài, phiên bản, kiến trúc, manual/auto, hold; thông tin kho và khóa ký | Tên gói không bảo đảm phiên bản cũ còn tải được |
| Snap | Danh sách snap, kênh/revision để tham chiếu; snapshot dữ liệu đã xuất | Danh sách snap không phải snapshot dữ liệu |
| Người dùng | Thư mục nhà, tệp ẩn, thư mục dữ liệu trên ổ khác, ghi chú UID/GID | Sao chép `/home/user/*` bỏ sót tệp ẩn |
| Dịch vụ | Cấu hình ứng dụng, unit/drop-in, tệp môi trường, script cục bộ, dữ liệu và khóa cần thiết | Dữ liệu có thể ở `/var/lib`, `/srv`, `/opt` hoặc volume riêng |
| Thông tin phục hồi | Bản Ubuntu, kiến trúc, thời điểm chụp, phạm vi, phần loại trừ, cách kiểm tra | Không biết bản nào khớp với dữ liệu nào |

Không mặc định sao lưu mọi thứ trong `/var` hoặc chỉ sao lưu `/home`. Hãy chọn theo ứng dụng thực sự đang dùng. Cũng không gom `/proc`, `/sys`, `/dev` và `/run` vào bài toán sao lưu tệp thông thường.

## 2. Sao lưu /etc: giữ nguyên bản, phục hồi có chọn lọc

`/etc` đáng được giữ tương đối đầy đủ vì cấu hình của nhiều thành phần có quan hệ với nhau. Ví dụ, cấu hình dịch vụ có thể tham chiếu đến chứng thư TLS, tài khoản hệ thống hoặc một tệp môi trường khác. Khi phục hồi, đối chiếu các thành phần liên quan thay vì chép riêng một tệp rồi cho rằng dịch vụ sẽ hoạt động.

Các nhóm thường cần xem xét:

- `/etc/apt`: kho phần mềm, tùy chọn APT, pinning và keyring cục bộ.
- `/etc/netplan`: cấu hình mạng cần đối chiếu với tên giao diện và môi trường mới.
- `/etc/fstab`, `/etc/crypttab`: thông tin mount và lưu trữ mã hóa.
- `/etc/systemd/system`: unit và drop-in do quản trị viên tạo.
- `/etc/ssh`, `/etc/sudoers.d`, cấu hình tường lửa và xác thực.
- Thư mục cấu hình ứng dụng như `/etc/nginx` và các tệp bí mật mà chúng tham chiếu.

Đây là danh sách gợi ý kiểm kê, không phải yêu cầu mọi máy đều phải có các đường dẫn đó.

### Bảo vệ bản sao cấu hình như bảo vệ thông tin đăng nhập

Bản sao `/etc` có thể chứa `shadow`, khóa riêng, token hoặc mật khẩu dịch vụ. Không đưa nó vào kho Git công khai, thư mục đồng bộ dùng chung hoặc thư mục có quyền đọc cho mọi người. Quyền `700` cho thư mục và `600` cho tệp giúp hạn chế truy cập cục bộ, nhưng không thay thế mã hóa bản sao lưu.

`etckeeper` có thể giúp theo dõi thay đổi cấu hình trong `/etc`. Kho lịch sử ấy vẫn cần kiểm soát quyền và sao lưu độc lập; việc có lịch sử Git không bảo vệ được trước hỏng ổ đĩa. Ubuntu cũng lưu ý rủi ro đưa bí mật trong `/etc` vào nơi lưu trữ từ xa. [Tài liệu etckeeper của Ubuntu](https://ubuntu.com/server/docs/how-to/backups/install-etckeeper/).

### Không giải nén toàn bộ /etc lên máy mới

Sau khi cài lại hoặc nâng cấp LTS, nhiều tệp mặc định và cú pháp có thể đã đổi. Giải nén vào thư mục trung gian, so sánh, rồi hợp nhất cấu hình cần dùng.

Đặc biệt thận trọng với:

- `passwd`, `group`, `shadow` và `gshadow`: phải thống nhất tài khoản, nhóm và UID/GID; không ghi đè mù lên cơ sở tài khoản mới.
- `machine-id` và khóa SSH của máy chủ: đây là danh tính máy, không dùng lại cho một máy nhân bản độc lập nếu chưa có quyết định rõ ràng.
- `fstab`, `crypttab` và Netplan: UUID ổ đĩa, tên giao diện, địa chỉ IP có thể khác.
- Cấu hình kho APT: không chép nguyên kho của bản Ubuntu cũ vào bản LTS mới.

Giữ bản gốc để tham chiếu, nhưng ưu tiên cấu hình tương thích với hệ điều hành đích.

## 3. Danh sách gói: lưu cả ý định và hiện trạng

### 3.1. Gói DEB/APT

Nên lưu ít nhất ba lớp thông tin:

- **Hiện trạng:** gói nào đang được cài, phiên bản và kiến trúc.
- **Ý định:** gói đánh dấu manual và auto. Manual không nhất thiết chỉ gồm những gói người dùng tự gõ lệnh cài; một số gói ban đầu cũng có thể mang dấu này.
- **Ràng buộc:** gói đang hold, kiến trúc bổ sung và nguồn phần mềm.

`apt-mark showmanual`, `showauto` và `showhold` xuất các danh sách tương ứng. Dấu manual bảo vệ một gói khỏi việc bị xem là phụ thuộc tự động không còn cần thiết; hold ngăn những thay đổi tự động đối với gói đó. [Tài liệu apt-mark của APT](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

Ví dụ sau chỉ đọc thông tin hệ thống và ghi vào một thư mục riêng trong thư mục nhà. Chạy bằng Bash trên máy Ubuntu mà bạn được phép quản trị; không cần `sudo` cho các truy vấn này.

```bash
(
  set -euo pipefail
  umask 077
  meta=$(mktemp -d "$HOME/linux-inventory.XXXXXX")

  cat /etc/os-release > "$meta/os-release.txt"
  dpkg --print-architecture > "$meta/architecture.txt"
  dpkg --print-foreign-architectures > "$meta/foreign-architectures.txt"

  LC_ALL=C dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Status}\n' \
    > "$meta/dpkg-status.tsv"

  awk -F '\t' '$4 == "installed" {print $1 "\t" $2 "\t" $3}' \
    "$meta/dpkg-status.tsv" > "$meta/packages-installed.tsv"

  apt-mark showmanual | LC_ALL=C sort > "$meta/apt-manual.txt"
  apt-mark showauto   | LC_ALL=C sort > "$meta/apt-auto.txt"
  apt-mark showhold   | LC_ALL=C sort > "$meta/apt-hold.txt"

  if command -v snap >/dev/null 2>&1; then
    snap list --all > "$meta/snap-list.txt"
  fi

  printf 'Đã ghi kiểm kê tại: %s\n' "$meta"
)
```

`dpkg-query -W` có định dạng tùy chỉnh, bao gồm `binary:Package` và trường trạng thái. Lọc trạng thái `installed` để không nhầm những mục chỉ còn cấu hình với gói đang cài. Giữ thêm tệp trạng thái chưa lọc để thấy các mục bất thường. [Tài liệu dpkg-query của dpkg](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

Nếu một truy vấn báo lỗi, kiểm tra nguyên nhân trước khi coi bộ kiểm kê là hoàn tất. Danh sách rỗng của `showhold` hoặc kiến trúc bổ sung có thể hoàn toàn bình thường.

### 3.2. Nguồn cài quan trọng không kém tên gói

Cùng bộ sao lưu cần có:

- Cấu hình kho trong `/etc/apt`, kể cả tệp `.sources` và `.list` đang dùng.
- Keyring mà cấu hình `Signed-By` tham chiếu. Nếu keyring tự quản lý nằm ngoài `/etc`, bổ sung vị trí ấy vào phạm vi.
- Ghi chú phần mềm cài từ tệp `.deb` cục bộ, script hoặc mã nguồn; giữ bộ cài và cách xác minh nguồn nếu cần tái dựng.
- Cấu hình ứng dụng và dữ liệu riêng, vì cài lại gói không tạo lại những thứ này.

Ubuntu sử dụng dpkg cho gói DEB và APT để quản lý gói cùng các phụ thuộc từ kho. Khi dựng lại máy, cần cấu hình nguồn phù hợp với bản Ubuntu đích trước khi cài phần mềm. [Hướng dẫn quản lý gói của Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

Không tự động chạy lại toàn bộ danh sách gói của một bản LTS cũ trên bản mới. Một gói có thể đổi tên, bị thay thế hoặc không còn phiên bản tương ứng. Trước tiên chọn các ứng dụng cần phục hồi, kiểm tra khả năng cài đặt và xem trước thay đổi. Không chép `/var/lib/dpkg` sang hệ điều hành mới để “khôi phục danh sách gói”.

### 3.3. Snap: danh sách và snapshot là hai đầu vào khác nhau

`snap list --all` là bản kiểm kê để tra cứu, không chứa dữ liệu người dùng. Snapshot của Snap có thể được tạo bằng `sudo snap save`, kiểm tra bằng `snap saved` và `sudo snap check-snapshot <set-id>`, rồi xuất bằng `sudo snap export-snapshot <set-id> <tệp-mới>`.

Đổi các giá trị trong dấu `<...>` theo kết quả thực tế, không sao chép một ID minh họa. Chuyển tệp xuất ra nơi lưu trữ độc lập và bảo vệ nó như dữ liệu riêng tư. Khi phục hồi, cài snap cần thiết, nhập snapshot bằng `import-snapshot`, kiểm tra ID trả về rồi mới `restore`. Đóng ứng dụng và dừng dịch vụ liên quan trước khi phục hồi; thao tác restore thay thế dữ liệu hiện tại. [Hướng dẫn snapshot chính thức của Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/).

Snapshot vẫn nằm trên cùng máy cho đến khi được xuất và chuyển đi. Nó cũng không phải bản sao của mọi tệp mà ứng dụng có thể truy cập ngoài vùng dữ liệu được snapshot.

## 4. Dữ liệu người dùng: nội dung, tệp ẩn và quyền

Sao lưu một thư mục nhà cần tính cả các thư mục bắt đầu bằng dấu chấm. Tùy ứng dụng, cấu hình và dữ liệu có thể ở `.config`, `.local/share`, `.ssh` hoặc một thư mục riêng. Thư mục cache có thể loại trừ nếu đã xác nhận có thể tạo lại; không loại trừ mọi tệp ẩn chỉ để giảm dung lượng.

Trước khi sao lưu, trả lời:

- Người dùng có chuyển Documents hoặc dữ liệu dự án sang ổ khác không?
- Có thư mục mount riêng, thư mục chia sẻ hay dữ liệu chỉ tồn tại trên đám mây chưa tải về không?
- Liên kết tượng trưng trỏ đến đâu? Sao lưu liên kết không đồng nghĩa sao lưu nội dung đích.
- Ứng dụng có đang ghi tệp hay đang mở cơ sở dữ liệu cục bộ không?
- Sau khi phục hồi, tài khoản nào được quyền đọc dữ liệu?

### Metadata cần giữ

Ngoài nội dung, cần xem xét mode, chủ sở hữu UID/GID, thời gian sửa đổi, ACL và thuộc tính mở rộng. Dùng archive hoặc công cụ sao lưu có khả năng lưu các metadata cần thiết; sao chép thông thường sang một hệ thống tệp khác có thể không giữ đủ.

GNU tar hỗ trợ `--acls` và `--xattrs`; `--numeric-owner` dùng định danh số. Khi giải nén, `--same-permissions` và tùy chọn chủ sở hữu quyết định cách phục hồi quyền. [Tài liệu GNU tar được Debian phân phối](https://manpages.debian.org/bookworm/tar/tar.1.en.html).

Giữ UID/GID theo số có ích cho việc dựng lại đúng tài khoản, nhưng không tự giải quyết xung đột. Nếu UID 1001 ở máy cũ và UID 1001 ở máy mới thuộc hai người khác nhau, phải lập ánh xạ trước khi đưa dữ liệu vào sử dụng. Không chạy `chown -R` trên toàn bộ `/home` để che đi vấn đề này.

ACL, thuộc tính mở rộng và quyền sở hữu cần được thử phục hồi trên hệ thống tệp đích. Với thuộc tính bảo mật đặc biệt, phải xem chính sách giải nén và quyền cần thiết; không mặc định mọi thuộc tính đều được khôi phục chỉ vì đã bật `--xattrs`.

## 5. Cấu hình dịch vụ phải đi cùng dữ liệu dịch vụ

Với mỗi dịch vụ quan trọng, lập một phiếu ngắn:

| Trường | Ví dụ giả định |
|---|---|
| Tên dịch vụ và nguồn cài | `app-demo.service`, gói nội bộ |
| Cấu hình ứng dụng | `/etc/app-demo/app.conf` |
| Điều chỉnh systemd | `/etc/systemd/system/app-demo.service.d/override.conf` |
| Mã hoặc script cục bộ | `/opt/app-demo` |
| Dữ liệu bền vững | `/srv/app-demo/uploads` và một cơ sở dữ liệu riêng |
| Danh tính chạy dịch vụ | Tài khoản `app-demo`, UID/GID được ghi nhận |
| Bí mật cần phục hồi | Khóa giải mã, mật khẩu cơ sở dữ liệu từ nơi quản lý được phê duyệt |
| Kiểm tra sau phục hồi | Đọc được một tệp mẫu, trả lời được một yêu cầu kiểm thử |

Đây là ví dụ thiết kế, không phải khẳng định có dịch vụ ấy trên máy.

### Kiểm kê systemd

Với một unit thực sự tồn tại, các truy vấn sau giúp xác định nguồn cấu hình:

```bash
# Chỉ dùng nginx.service nếu máy có cài dịch vụ này.
systemctl --no-pager cat nginx.service
systemctl show nginx.service -p FragmentPath -p DropInPaths
systemctl list-unit-files --type=service --no-pager
```

`systemctl cat` hiển thị tệp unit và drop-in trên đĩa. Bản xuất để tham chiếu không thay thế việc sao lưu các tệp gốc; cũng không khẳng định cấu hình trên đĩa đã được nạp vào tiến trình đang chạy. [Tài liệu systemctl của systemd](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Chú ý cả các tệp mà unit tham chiếu qua `EnvironmentFile=` và `ExecStart=`, unit người dùng trong thư mục nhà, lịch timer và script triển khai. Tránh thu thập hàng loạt giá trị môi trường đang chạy vì có thể làm lộ bí mật không cần thiết.

### Bảo đảm dữ liệu nhất quán

Sao chép thư mục dữ liệu trong lúc dịch vụ đang ghi có thể tạo ra một bản gồm nhiều thời điểm khác nhau. Đối với cơ sở dữ liệu, dùng cơ chế sao lưu được chính sản phẩm hỗ trợ, hoặc dừng ghi trong cửa sổ bảo trì đã được cho phép. Chỉ chụp snapshot hệ thống tệp không tự bảo đảm ứng dụng có trạng thái nhất quán.

Bản sao cấu hình, bản sao dữ liệu và phiên bản ứng dụng phải tương thích. Một cấu hình mới kết hợp với dữ liệu cũ có thể không đủ để khởi động. Ghi thời điểm bắt đầu/kết thúc, cách tạo bản dữ liệu và thứ tự phục hồi vào cùng bộ sao lưu.

## 6. Đóng gói và bảo vệ một bộ sao lưu thực tế

Một cách tổ chức dễ kiểm tra:

```text
backup-set/
├── manifest/              # Bản Ubuntu, gói, phạm vi, loại trừ, cách phục hồi
├── etc.tar.gz
├── users.tar.gz
├── service-data/          # Archive hoặc bản sao chuyên dụng của ứng dụng
├── snap-exports/          # Nếu có dùng Snap
└── SHA256SUMS
```

Các tệp trong sơ đồ là thành phần gợi ý, không phải kết quả mà bài thực hành bên dưới sẽ tạo hết.

Trước khi chạy một công việc sao lưu thật:

1. Xác nhận nguồn, đích và quyền quản trị. Đích phải nằm ngoài các thư mục đang đóng gói.
2. Kiểm tra ổ đích đã mount đúng và còn dung lượng. Đường dẫn mount tồn tại không chứng minh thiết bị đã được mount.
3. Chốt dữ liệu đang thay đổi bằng cơ chế phù hợp; ghi rõ phần chưa sao lưu được.
4. Lưu metadata cần thiết và xem mọi lỗi đọc tệp, quyền truy cập hoặc tệp thay đổi giữa chừng.
5. Tạo checksum, thử giải nén và kiểm tra trên đích phục hồi riêng.
6. Mã hóa, chuyển bản sao sang thiết bị hoặc nơi lưu trữ độc lập, rồi xác minh bản đã chuyển.

Ubuntu trình bày việc chọn nguồn, đích và thử phục hồi trong hướng dẫn sao lưu bằng shell script. Có thể dùng nguyên tắc đó để xây quy trình riêng, nhưng phải điều chỉnh cho dữ liệu và dịch vụ cụ thể. [Hướng dẫn sao lưu bằng shell script của Ubuntu](https://ubuntu.com/server/docs/how-to/backups/back-up-using-shell-scripts/).

Mẫu cú pháp đóng gói riêng `/etc` dưới đây **không chạy nguyên văn**. Thay đường dẫn bằng đích đã kiểm tra, dùng tên mới không ghi đè bản cũ và chỉ thực hiện trên máy bạn được phép quản trị:

```bash
sudo tar --create --gzip --acls --xattrs --numeric-owner \
  --file=/DUONG-DAN-DICH-DA-XAC-MINH/etc.tar.gz \
  --directory=/ etc
```

Dùng tên tương đối trong archive giúp chuẩn bị một cây phục hồi trung gian rõ ràng. Nếu chọn giới hạn theo hệ thống tệp, phải kiểm kê các mount bị bỏ qua; nếu không giới hạn, phải biết mình có thể đi vào những mount nào. Không coi mã thoát khác 0 hoặc cảnh báo tệp thay đổi là một lần sao lưu thành công.

Checksum phát hiện thay đổi khi còn bản checksum đáng tin để đối chiếu. Nó không mã hóa dữ liệu và không chống việc một bên sửa đồng thời cả archive lẫn checksum. Giữ khóa giải mã và hướng dẫn truy cập nơi sao lưu theo cách vẫn dùng được khi máy gốc không khởi động.

## 7. Thực hành an toàn: sao lưu và phục hồi một cây dữ liệu giả lập

### 7.1. Tình huống và tiêu chí

Bạn cần bảo vệ một “máy Ubuntu” thu nhỏ gồm cấu hình `/etc`, một thư mục nhà, dữ liệu dịch vụ và danh sách gói. Mọi thứ được tạo trong một thư mục tạm thuộc `HOME`. Bài không đọc `/etc` thật, không cài gói, không dùng `sudo` và không khởi động dịch vụ.

Yêu cầu:

- Tạo archive chứa cả tệp ẩn và liên kết tượng trưng.
- Giữ quyền `600` cho cấu hình và `640` cho tài liệu mẫu.
- Xác minh checksum của bộ sao lưu và nội dung đã phục hồi.
- Chứng minh tài liệu phục hồi là phiên bản tại thời điểm sao lưu, không phải bản sửa sau đó.

Môi trường: Bash, GNU tar, GNU coreutils, findutils và awk trên Ubuntu; dùng một hệ thống tệp hỗ trợ quyền POSIX và liên kết tượng trưng. Danh sách gói trong bài là **dữ liệu giả định**, không phải đầu ra của máy và không dùng để cài đặt.

### 7.2. Thực hiện

Chạy toàn bộ khối sau trong Bash. Các biến và thao tác được đặt trong một subshell để không làm thay đổi thư mục làm việc của phiên hiện tại.

```bash
(
  set -euo pipefail
  umask 077

  lab=$(mktemp -d "$HOME/linux-backup-lab.XXXXXX")
  src="$lab/source"
  out="$lab/backup"
  restored="$lab/restored"

  mkdir -p "$src/etc/app-demo" \
    "$src/etc/systemd/system/app-demo.service.d" \
    "$src/home/hocvien/Documents" \
    "$src/home/hocvien/.config/app-demo" \
    "$src/srv/app-demo/uploads" \
    "$src/manifest" "$out" "$restored"

  printf 'mode=demo\nport=8080\n' \
    > "$src/etc/app-demo/app.conf"

  cat > "$src/etc/systemd/system/app-demo.service.d/override.conf" <<'EOF'
[Service]
Environment=APP_MODE=demo
EOF

  printf 'Tai lieu truoc khi sao luu\n' \
    > "$src/home/hocvien/Documents/ghi-chu.txt"
  printf 'theme=light\n' \
    > "$src/home/hocvien/.config/app-demo/settings.conf"
  printf 'Noi dung tai len gia lap\n' \
    > "$src/srv/app-demo/uploads/mau.txt"

  printf 'app-demo\t1.0-demo\tall\n' \
    > "$src/manifest/packages-installed.tsv"
  printf 'app-demo\n' > "$src/manifest/apt-manual.txt"

  ln -s Documents "$src/home/hocvien/tai-lieu"
  chmod 600 "$src/etc/app-demo/app.conf"
  chmod 640 "$src/home/hocvien/Documents/ghi-chu.txt"

  # Hash nội dung bảy tệp, dùng đường dẫn tương đối.
  (
    cd "$src"
    find etc home srv manifest -type f -print0 |
      LC_ALL=C sort -z |
      xargs -0 sha256sum
  ) > "$out/FILES.sha256"

  tar --create --gzip --acls --xattrs --numeric-owner \
    --file="$out/payload.tar.gz" --directory="$src" \
    etc home srv manifest

  tar --list --gzip --file="$out/payload.tar.gz" \
    > "$out/members.txt"

  (
    cd "$out"
    sha256sum payload.tar.gz FILES.sha256 members.txt > SHA256SUMS
    sha256sum --check SHA256SUMS
  )

  # Giả lập người dùng sửa dữ liệu sau thời điểm sao lưu.
  printf 'Tai lieu da sua sau khi sao luu\n' \
    > "$src/home/hocvien/Documents/ghi-chu.txt"

  # Chỉ phục hồi vào thư mục mới tạo, không phải / hoặc /home thật.
  tar --extract --gzip --acls --xattrs \
    --same-permissions --no-same-owner \
    --file="$out/payload.tar.gz" --directory="$restored"

  (
    cd "$restored"
    sha256sum --check "$out/FILES.sha256"
  )

  test -f "$restored/home/hocvien/.config/app-demo/settings.conf"
  test -L "$restored/home/hocvien/tai-lieu"
  test "$(readlink "$restored/home/hocvien/tai-lieu")" = Documents
  test "$(stat -c '%a' "$restored/etc/app-demo/app.conf")" = 600
  test "$(stat -c '%a' \
    "$restored/home/hocvien/Documents/ghi-chu.txt")" = 640

  if cmp -s "$src/home/hocvien/Documents/ghi-chu.txt" \
            "$restored/home/hocvien/Documents/ghi-chu.txt"; then
    printf 'FAIL: chua chung minh duoc phien ban theo thoi diem.\n' >&2
    exit 1
  fi

  printf 'PASS: noi dung, tep an, symlink va mode da duoc doi chieu.\n'
  printf 'Thu muc de kiem tra tiep: %s\n' "$lab"
)
```

### 7.3. Tự đối chiếu

Kết quả kỳ vọng, không phải nhật ký đã chạy sẵn:

- Ba mục trong `SHA256SUMS` được báo `OK`.
- Bảy tệp trong `FILES.sha256` được báo `OK` khi kiểm tra ở cây phục hồi.
- Tệp `.config/app-demo/settings.conf` hiện diện dù là đường dẫn ẩn.
- `tai-lieu` vẫn là liên kết trỏ đến `Documents`.
- Hai phép so sánh mode thành công và dòng `PASS` xuất hiện.
- Tài liệu ở `source` đã đổi, nhưng tài liệu ở `restored` giữ nội dung trước sao lưu.

Nếu lệnh dừng trước dòng `PASS`, đọc lỗi đầu tiên; không sửa tiêu chí để bỏ qua lỗi. Cây bài tập được giữ lại để quan sát, không có lệnh xóa tự động.

Bài tập chỉ kiểm tra nội dung, một số mode và liên kết. Nó **chưa kiểm thử** ACL cụ thể, xattr cụ thể, chủ sở hữu của nhiều tài khoản, cơ sở dữ liệu đang hoạt động, mã hóa hay khả năng khôi phục từ một thiết bị độc lập. `--no-same-owner` phù hợp bài chạy bằng người dùng thường, nhưng không phải chính sách khôi phục quyền sở hữu cho máy chủ.

## 8. Trình tự phục hồi trên máy thật

1. **Chuẩn bị hệ điều hành đích:** xác nhận bản Ubuntu, kiến trúc, lưu trữ và môi trường thử nghiệm; không bật ngay các dịch vụ có thể kết nối ra hệ thống thật.
2. **Kiểm tra bộ sao lưu:** nguồn đáng tin, checksum, khả năng giải mã, phạm vi và thời điểm. Không giải nén archive không rõ nguồn với quyền root.
3. **Giải nén vào vùng trung gian:** kiểm tra tên thành viên, liên kết và quyền trước khi đưa vào vị trí cuối.
4. **Tái dựng phần mềm:** cấu hình nguồn phù hợp, cài ứng dụng cần thiết; dùng danh sách phiên bản cũ làm căn cứ tương thích, không làm lệnh cài tự động.
5. **Tái dựng tài khoản và quyền:** xác nhận UID/GID hoặc ánh xạ được phê duyệt rồi mới phục hồi dữ liệu người dùng và dịch vụ.
6. **Hợp nhất cấu hình:** so sánh `/etc` cũ với cấu hình mới; phục hồi bí mật đúng nơi và đúng quyền.
7. **Phục hồi dữ liệu ứng dụng:** thực hiện theo cơ chế tương ứng, kiểm tra nâng cấp định dạng dữ liệu nếu phiên bản khác.
8. **Kiểm tra trước khi mở dịch vụ:** kiểm tra cú pháp cấu hình, nạp lại định nghĩa systemd nếu đã đổi unit, rồi khởi động theo thứ tự phụ thuộc và kiểm tra chức năng.

`systemctl daemon-reload` nạp lại định nghĩa unit; nó không tự khởi động lại ứng dụng để ứng dụng đọc cấu hình riêng. Quyết định reload hay restart dịch vụ phải theo khả năng của ứng dụng và cửa sổ bảo trì. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Sau phục hồi, kiểm tra đăng nhập, quyền đọc/ghi, dữ liệu mẫu, trạng thái dịch vụ và log liên quan. “Archive giải nén được” mới là một bước, chưa chứng minh hệ thống phục hồi dùng được.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Thiếu cấu hình cá nhân | Chỉ sao chép bằng dấu `*`, bỏ tệp ẩn | Chọn cả thư mục và thử phục hồi một tệp ẩn |
| Cấu hình có, dữ liệu dịch vụ mất | Chỉ giữ `/etc` | Bổ sung bản đồ đường dẫn dữ liệu và bản sao nhất quán |
| Có danh sách gói nhưng không cài lại được | Khác LTS, kiến trúc hoặc kho; phiên bản không còn | Kiểm tra nguồn và phương án tương thích, không ép cài hàng loạt |
| Chủ sở hữu sai sau phục hồi | UID/GID không khớp | Xác nhận ánh xạ theo từng tài khoản và phạm vi |
| Bản sao lưu mất cùng máy | Archive/snapshot chỉ nằm trên ổ nguồn | Giữ bản độc lập, mã hóa và thử đọc từ đó |
| Symlink phục hồi nhưng nội dung thiếu | Đích nằm ngoài phạm vi | Sao lưu đích có chủ đích, ghi rõ quan hệ |
| Dịch vụ lỗi dù tệp cấu hình giống cũ | Thiếu bí mật, drop-in, dữ liệu hoặc sai phiên bản | Đối chiếu cả phiếu dịch vụ và log |
| Checksum đúng nhưng không đăng nhập được | Nội dung toàn vẹn nhưng không tương thích hoặc sai quyền | Kiểm thử chức năng và danh tính, không chỉ kiểm hash |

## 10. Checklist hoàn tất

- [ ] Biết chính xác phạm vi `/etc`, dữ liệu người dùng và dữ liệu từng dịch vụ.
- [ ] Có bản kiểm kê gói DEB/APT, nguồn cài và Snap nếu đang dùng.
- [ ] Có tệp ẩn, liên kết và metadata cần thiết; phần loại trừ được ghi rõ.
- [ ] Dữ liệu đang thay đổi được sao lưu bằng cơ chế nhất quán.
- [ ] Bí mật trong bản sao lưu được bảo vệ, khóa giải mã truy cập được khi máy gốc mất.
- [ ] Có bản sao độc lập với ổ nguồn, kiểm tra được checksum sau khi chuyển.
- [ ] Đã thử phục hồi vào nơi riêng và kiểm tra chức năng quan trọng.
- [ ] Có ghi chú những cấu hình phải điều chỉnh khi đổi máy hoặc nâng cấp LTS.

Điểm cốt lõi: sao lưu để tái dựng môi trường cần cả cấu hình, danh sách phần mềm, dữ liệu và điều kiện sử dụng lại. Hãy chứng minh một đường phục hồi trước khi dựa vào bộ sao lưu ấy cho việc cài lại hoặc nâng cấp hệ thống.

