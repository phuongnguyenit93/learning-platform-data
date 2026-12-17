# Quản lý ứng dụng, mặc định mở tệp và chương trình tự khởi động

## Mục tiêu và môi trường thực hành

Bài học thuộc chương **Máy trạm Ubuntu** của module **OPERATING_SYSTEM_LINUX**. Sau bài này, bạn có thể xác định ứng dụng được cài từ đâu, đổi chương trình mở một loại tệp và kiểm soát ứng dụng chạy khi đăng nhập.

Mốc thực hành là **Ubuntu Desktop 24.04 LTS với GNOME**, trong phiên đồ họa của người dùng thường. Không áp dụng nguyên đường dẫn giao diện cho Kubuntu, Xubuntu hoặc mọi bản Ubuntu mới hơn. App Center và Settings có thể đổi nhãn sau cập nhật; hãy tìm theo chức năng. Bài không cấu hình dịch vụ máy chủ, nhân Linux, mạng Netplan hay nâng cấp bản LTS.

Kiểm tra môi trường trước khi thao tác:

```bash
cat /etc/os-release
printf 'Desktop: %s\nSession: %s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE"
```

Cài gói cần quyền quản trị; cấu hình mặc định và autostart trong bài chỉ dành cho tài khoản hiện tại. Không chạy toàn bộ Terminal hoặc ứng dụng đồ họa bằng `sudo`.

## 1. Phân biệt bốn thứ thường bị gọi chung là “ứng dụng”

| Thành phần | Ví dụ trong bài | Câu hỏi nó trả lời |
|---|---|---|
| Gói phần mềm | `gnome-text-editor` | Cài, cập nhật, gỡ bằng công cụ nào? |
| Lệnh thực thi | `/usr/bin/gnome-text-editor` | Chạy chương trình nào? |
| Desktop entry | `org.gnome.TextEditor.desktop` | Menu và liên kết tệp nhận diện ứng dụng nào? |
| Dữ liệu/cấu hình người dùng | Tài liệu và tùy chọn trong thư mục nhà | Gỡ gói có ảnh hưởng công việc đã lưu không? |

Tên hiển thị có thể được dịch, nên không dùng nó thay cho tên gói hay desktop ID. Gói GNOME Text Editor của Ubuntu Noble có desktop entry `/usr/share/applications/org.gnome.TextEditor.desktop`. [Danh sách tệp của gói Ubuntu 24.04](https://packages.ubuntu.com/da/noble-updates/amd64/gnome-text-editor/filelist).

Một biểu tượng ghim trên Dock chỉ là lối truy cập nhanh. Bỏ ghim không gỡ phần mềm; đóng cửa sổ không bảo đảm mọi tiến trình nền đã dừng. Ngược lại, xóa tệp launcher không phải cách gỡ gói.

## 2. Quản lý vòng đời ứng dụng đúng nguồn

### 2.1. Bắt đầu từ giao diện

Ubuntu cung cấp **App Center** để tìm, cài và gỡ ứng dụng. Trước khi cài, đọc nhà phát hành, nguồn gói và quyền truy cập; sau khi cài, mở thử từ danh sách ứng dụng. [Ubuntu: cài và gỡ phần mềm](https://help.ubuntu.com/stable/ubuntu-help/addremove.html).

Nếu có hai mục cùng tên, kiểm tra chúng là bản DEB hay Snap. Không cài cả hai chỉ để thử sửa một biểu tượng lỗi: bạn có thể nhận hai launcher và hai bộ thiết lập khác nhau. Việc một chương trình không mở được tệp chưa chứng minh rằng nó cần cài lại.

Quy trình nên dùng:

1. Xác định tác vụ cần giải quyết và nguồn phần mềm tin cậy.
2. Cài một bản, kiểm tra nó mở trực tiếp được.
3. Chỉ sau đó cấu hình mặc định hoặc tự khởi động.
4. Khi gỡ, đóng ứng dụng, sao lưu dữ liệu cần giữ và đọc phạm vi thay đổi.

### 2.2. Nhận diện bản DEB bằng APT/dpkg

Các lệnh sau kiểm tra một ứng dụng cụ thể:

```bash
apt policy gnome-text-editor
dpkg-query -W -f='${binary:Package}\t${Status}\n' gnome-text-editor
dpkg -L gnome-text-editor
```

`apt policy` cho biết bản đang cài, bản ứng viên và nguồn; `dpkg-query` kiểm tra trạng thái; `dpkg -L` liệt kê tệp của gói. Nếu gói chưa cài, truy vấn có thể báo không tìm thấy. Không suy ra rằng mọi ứng dụng trên máy đều phải xuất hiện trong dpkg.

Ví dụ cài trong kho đã cấu hình:

```bash
sudo apt update
sudo apt install gnome-text-editor
```

`update` làm mới chỉ mục, không tự nâng cấp toàn bộ ứng dụng. Khi gỡ, có thể xem trước bằng `apt -s remove gnome-text-editor`; chỉ dùng `sudo apt remove gnome-text-editor` nếu thực sự muốn gỡ và đã đọc danh sách phụ thuộc bị ảnh hưởng. Không dùng `purge` hoặc `autoremove` như bước “dọn máy” mặc định. [Ubuntu: quản lý gói bằng APT](https://documentation.ubuntu.com/server/how-to/software/package-management/).

### 2.3. Nhận diện bản Snap

```bash
snap list
snap info ten-snap
snap connections ten-snap
```

Thay `ten-snap` bằng tên thật trong kết quả `snap list`, không chép nguyên chỗ giữ chỗ. Các lệnh cho biết bản cài, thông tin nhà phát hành/kênh và các kết nối quyền truy cập. Quyền interface cần thiết có thể được kết nối tự động hoặc cần chấp thuận riêng; chỉ cấp quyền phục vụ tác vụ cụ thể. [Snap: kết nối interface](https://snapcraft.io/docs/how-to-guides/manage-snaps/connect-interfaces/).

Snap có cơ chế cập nhật riêng. Ví dụ cú pháp là `sudo snap refresh ten-snap`, không phải `apt upgrade ten-snap`. Khi gỡ bằng `sudo snap remove ten-snap`, dữ liệu nội bộ của snap cũng bị gỡ khỏi vị trí đang dùng; cơ chế snapshot không thay thế bản sao lưu riêng. Không thêm `--purge` trong một bài thử nghiệm. [Snap: bắt đầu sử dụng](https://snapcraft.io/docs/tutorials/get-started/).

**Ranh giới quan trọng:** liên kết tệp không cấp quyền đọc tệp. Nếu một bản Snap mở được tài liệu trong thư mục nhà nhưng không mở được ở ổ ngoài, hãy kiểm tra quyền và cách ứng dụng chọn tệp trước khi đổi mặc định hoặc chạy nó bằng quyền root.

## 3. Chọn chương trình mặc định mở tệp

### 3.1. Mở một lần và đặt mặc định là hai thao tác khác nhau

Trong **Files**, chọn tệp, dùng menu chuột phải để chọn ứng dụng khác. Đó có thể chỉ là lựa chọn cho lần mở này. Muốn thay mặc định, dùng chức năng đặt ứng dụng mặc định cho loại tệp, thường trong mục **Open With**, **Open With Other Application** hoặc thuộc tính tệp tùy giao diện. Kiểm tra lại bằng cách đóng tài liệu rồi mở từ Files. [Ubuntu: mở tệp với ứng dụng khác](https://help.ubuntu.com/stable/ubuntu-help/files-open.html).

Các nhóm như trình duyệt hoặc email có thể nằm ở **Settings → Default Apps**. Tệp văn bản, PDF và ảnh cần kiểm tra đúng loại riêng. Đổi ứng dụng PDF không có nghĩa đã đổi mọi kiểu tài liệu.

### 3.2. MIME type và desktop ID

MIME type mô tả loại dữ liệu, ví dụ `text/plain`, `application/pdf`, `image/png`. Đừng chỉ nhìn phần mở rộng hoặc đổi tên đuôi để “sửa” định dạng.

Trong Terminal của chính phiên desktop:

```bash
xdg-mime query filetype "/duong/dan/tep.txt"
xdg-mime query default text/plain
xdg-mime default org.gnome.TextEditor.desktop text/plain
```

Lệnh cuối thay đổi mặc định, nên chỉ chạy khi đã quyết định. Đối số đầu là desktop ID, không phải đường dẫn chương trình. Ứng dụng phải được cài và khai báo hỗ trợ loại đó; truy vấn lại để xác minh. Không dùng `sudo` với các thao tác này. [Tài liệu xdg-mime](https://portland.freedesktop.org/doc/xdg-mime.html).

Để mở bằng lựa chọn của desktop:

```bash
xdg-open "/duong/dan/tep.txt"
```

`xdg-open` cần phiên desktop, không phải công cụ bảo đảm hoạt động trong SSH thuần văn bản. Nó cũng không bảo đảm các trình duyệt hoặc ứng dụng có bộ chọn riêng luôn tuân theo cùng một tùy chọn. [Tài liệu xdg-open](https://portland.freedesktop.org/doc/xdg-open.html).

### 3.3. Cấu hình được lưu ở đâu?

Liên kết ứng dụng được lưu trong các tệp `mimeapps.list`. Với cấu hình XDG mặc định, bản theo người dùng thường là `~/.config/mimeapps.list`; một bản riêng cho desktop như `gnome-mimeapps.list` có thể có ưu tiên cao hơn. Có tên ứng dụng trong danh sách “có thể mở” không đồng nghĩa nó là mặc định. [Đặc tả MIME Applications Associations](https://specifications.freedesktop.org/mime-apps/latest-single/).

Ưu tiên GUI hoặc lệnh thay vì ghi đè cả tệp cấu hình. Không xóa toàn bộ `mimeapps.list` để sửa một loại tệp: thao tác đó có thể làm mất những lựa chọn không liên quan.

## 4. Chương trình tự khởi động khi đăng nhập

### 4.1. Chọn đúng cơ chế

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Mở ứng dụng đồ họa khi vào desktop | Autostart của phiên người dùng |
| Chạy dịch vụ máy chủ trước khi có người đăng nhập | Dịch vụ hệ thống, ngoài phạm vi bài |
| Công việc nền cần quản lý trạng thái và phụ thuộc | Cân nhắc dịch vụ systemd phù hợp, không giả làm launcher GUI |
| Mở lại tài liệu do ứng dụng nhớ phiên trước | Thiết lập khôi phục phiên của ứng dụng |

Trên Ubuntu 24.04, tiện ích `gnome-session-properties` thuộc gói `gnome-startup-applications`, dùng để quản lý ứng dụng chạy lúc đăng nhập. Có thể tìm **Startup Applications** hoặc kiểm tra `command -v gnome-session-properties`. Nếu tiện ích không có, vẫn có thể dùng tệp autostart theo chuẩn bên dưới. [Ubuntu 24.04: gnome-session-properties](https://manpages.ubuntu.com/manpages/noble/man1/gnome-session-properties.1.html).

Chỉ thêm những ứng dụng thực sự dùng thường xuyên. Một chương trình đồng bộ, một lựa chọn “Launch at login” trong ứng dụng và một launcher thủ công có thể cùng tồn tại; chọn một nơi quản lý để tránh chạy trùng.

### 4.2. Đọc desktop entry trước khi bật

Ví dụ minh họa, chưa phải tệp cần tạo:

```ini
[Desktop Entry]
Type=Application
Name=Ghi chu
Exec=/usr/bin/gnome-text-editor
TryExec=/usr/bin/gnome-text-editor
Terminal=false
Hidden=false
```

`Name` là nhãn; `Exec` là lệnh; `TryExec` cho phép kiểm tra chương trình có tồn tại; `Terminal=false` dành cho ứng dụng không cần cửa sổ terminal. `NoDisplay=true` chỉ ẩn mục trong menu, không phải công tắc tắt autostart. [Các khóa desktop entry](https://specifications.freedesktop.org/desktop-entry/latest/recognized-keys.html).

`Exec` không được thực thi như một dòng Bash thông thường: `~`, `$HOME`, `>` và `&&` không tự mang ý nghĩa shell. Dùng đường dẫn tuyệt đối và trích dẫn đối số có khoảng trắng. Trong launcher mở tệp, `%f` là một tệp, `%F` là nhiều tệp, `%u/%U` là URL; không dán các mã này nguyên xi vào Terminal. [Quy tắc khóa Exec](https://specifications.freedesktop.org/desktop-entry/latest/exec-variables.html).

Với giá trị XDG mặc định, autostart của riêng bạn nằm ở `~/.config/autostart/`, của hệ thống ở `/etc/xdg/autostart/`. Tệp cùng tên của người dùng được ưu tiên; `Hidden=true` vô hiệu hóa mục đó. Đừng xóa tệp hệ thống để tắt một ứng dụng cho riêng mình. [Đặc tả Desktop Application Autostart](https://specifications.freedesktop.org/autostart/latest/index.html).

## 5. Thực hành có kiểm soát: ghi chú mở bằng Text Editor và xuất hiện lúc đăng nhập

### 5.1. Đề bài và điều kiện

Bạn cần một tệp ghi chú văn bản để mở từ Files bằng GNOME Text Editor và mở lại khi đăng nhập. Chỉ thay mặc định `text/plain` của tài khoản thử nghiệm, không sửa PDF, trình duyệt hoặc autostart hệ thống.

Dùng tài khoản lab có **mặc định text/plain hiện tại không rỗng** để có thể hoàn tác rõ ràng. Lưu mọi công việc trước khi đăng xuất. Các lệnh sau là hướng dẫn để bạn chạy, không phải kết quả đã đo trên máy bạn.

Nếu thiếu chương trình hoặc công cụ kiểm tra, xem nguồn trước rồi cài từ kho Ubuntu đã cấu hình:

```bash
apt policy gnome-text-editor xdg-utils desktop-file-utils
sudo apt update
sudo apt install gnome-text-editor xdg-utils desktop-file-utils
```

Không thêm PPA, tải script hoặc cài một bản Snap khác để hoàn thành lab.

### 5.2. Chuẩn bị một thư mục riêng và ghi nhận trạng thái trước

Chạy từng khối trong cùng một Terminal Bash. Nếu thư mục đã tồn tại, dừng, không dùng lại hoặc ghi đè:

```bash
lab_dir="$HOME/ubuntu-app-lab-007"
mkdir "$lab_dir"
```

Chỉ tiếp tục nếu `mkdir` thành công:

```bash
printf 'Ghi chu thuc hanh Ubuntu.\n' > "$lab_dir/ghi-chu.txt"
xdg-mime query default text/plain > "$lab_dir/default-before.txt"
cat "$lab_dir/default-before.txt"

command -v gnome-text-editor
test -r /usr/share/applications/org.gnome.TextEditor.desktop
grep -E '^(Name|Exec|MimeType)=' \
  /usr/share/applications/org.gnome.TextEditor.desktop
xdg-mime query filetype "$lab_dir/ghi-chu.txt"
```

Điều kiện tiếp tục:

- `default-before.txt` chứa một desktop ID, không phải dòng rỗng. Nếu rỗng, dừng trước khi đổi mặc định.
- Tìm thấy lệnh và desktop entry; `MimeType` có hỗ trợ `text/plain`.
- Tệp mẫu được nhận diện là `text/plain`. Nếu ra loại khác, chẩn đoán trước khi đặt liên kết.

Tệp `default-before.txt` lưu lựa chọn có hiệu lực trước lab, không phải bản sao mọi liên kết của tài khoản.

### 5.3. Đặt mặc định và kiểm tra thực tế

```bash
xdg-mime default org.gnome.TextEditor.desktop text/plain
xdg-mime query default text/plain
xdg-open "$lab_dir/ghi-chu.txt"
```

Kỳ vọng truy vấn trả `org.gnome.TextEditor.desktop` và ứng dụng mở đúng nội dung mẫu. Kiểm tra thêm bằng cách mở tệp từ Files. Nếu chỉ lệnh mở trực tiếp hoạt động nhưng nhấp đúp sai, vấn đề nằm ở đường liên kết, không nhất thiết ở gói cài đặt.

### 5.4. Tạo đúng một mục autostart theo người dùng

```bash
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}"
mkdir -p "$config_dir/autostart"
entry="$config_dir/autostart/vn.linuxworkstation.NoteLab.desktop"

(
  set -C
  cat > "$entry" <<EOF
[Desktop Entry]
Type=Application
Name=Ubuntu Note Lab 007
Exec=/usr/bin/gnome-text-editor "$lab_dir/ghi-chu.txt"
TryExec=/usr/bin/gnome-text-editor
Terminal=false
Hidden=false
EOF
)
```

`set -C` trong subshell ngăn ghi đè nếu tên tệp đã có. Nếu tạo tệp báo lỗi, dừng để kiểm tra, không bỏ cơ chế bảo vệ.

Ở đây Bash thay `$lab_dir` khi **ghi** tệp; dòng `Exec` được lưu phải chứa đường dẫn tuyệt đối thật. Với thư mục nhà có ký tự đặc biệt như dấu ngoặc kép, cần xử lý trích dẫn riêng trước khi dùng ví dụ.

```bash
cat "$entry"
desktop-file-validate "$entry"
printf 'Ma tra ve: %s\n' "$?"
/usr/bin/gnome-text-editor "$lab_dir/ghi-chu.txt"
```

Trình kiểm tra thường không in gì khi hợp lệ; mã trả về cần bằng `0`. Nó kiểm tra định dạng, không chứng minh chương trình sẽ chạy thành công. [Ubuntu: desktop-file-validate](https://manpages.ubuntu.com/manpages/noble/man1/desktop-file-validate.1.html).

Không cần `chmod +x` để biến tệp autostart thành script. Không sao chép nó vào thư mục autostart hệ thống.

### 5.5. Kiểm tra qua một lần đăng nhập thật

Lưu rồi đóng cửa sổ Text Editor, kiểm tra ứng dụng không có một mục “Launch at login” khác. Đăng xuất và đăng nhập lại. Khóa màn hình rồi mở khóa không phải một lần đăng nhập mới.

Kỳ vọng ghi chú xuất hiện trong Text Editor. Nếu ứng dụng khôi phục thêm tài liệu cũ, phân biệt chức năng nhớ phiên với mục lab. Không mặc định rằng mỗi cửa sổ tương ứng một tiến trình riêng.

Sau khi đăng nhập lại, biến Terminal cũ đã mất. Khởi tạo lại trước khi kiểm tra hoặc hoàn tác:

```bash
lab_dir="$HOME/ubuntu-app-lab-007"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}"
entry="$config_dir/autostart/vn.linuxworkstation.NoteLab.desktop"
```

### 5.6. Hoàn tác mà không xóa dữ liệu ứng dụng

Tắt riêng mục lab:

```bash
sed -i 's/^Hidden=false$/Hidden=true/' "$entry"
grep '^Hidden=' "$entry"
```

Điều này ngăn lần chạy tự động kế tiếp, không đóng cửa sổ đang mở. Đăng xuất/đăng nhập để kiểm tra lại nếu cần.

Khôi phục mặc định đã ghi nhận:

```bash
previous_app=$(cat "$lab_dir/default-before.txt")
if [ -n "$previous_app" ]; then
  xdg-mime default "$previous_app" text/plain
  xdg-mime query default text/plain
else
  printf 'Khong co mac dinh cu: dung va kiem tra bang giao dien.\n'
fi
```

Ứng dụng cũ phải vẫn còn cài trên máy. Thao tác này khôi phục **mặc định**, không nhất thiết xóa Text Editor khỏi danh sách “Open With”.

Khi không cần giữ mục thử nghiệm:

```bash
rm -- "$entry"
```

Chỉ xóa đúng tệp lab, giữ thư mục ghi chú để đối chiếu. Không gỡ Text Editor nếu nó đã có trước buổi thực hành hoặc bạn còn sử dụng.

## 6. Chẩn đoán theo triệu chứng, không đặt lại cả desktop

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý có phạm vi hẹp |
|---|---|---|
| Có hai biểu tượng cùng tên | Gói DEB, Snap và desktop entry tương ứng | Chọn đúng bản; chỉ gỡ bản dư sau khi kiểm tra dữ liệu |
| Nhấp đúp mở sai ứng dụng | MIME của tệp, desktop ID mặc định | Đổi đúng MIME, thử lại trong Files |
| Mặc định vừa đổi không có tác dụng | Tệp cấu hình ưu tiên cao hơn, bản ứng dụng trùng | Kiểm tra trong cùng tài khoản/desktop; không xóa toàn bộ cấu hình |
| Mở tệp được ở nơi này nhưng không ở nơi khác | Quyền tệp, quyền truy cập của bản Snap | Kiểm tra đúng quyền; không dùng `chmod -R 777` |
| Chạy lệnh được nhưng autostart không chạy | Đường dẫn trong `Exec`, `TryExec`, `Hidden` | Dùng đường dẫn thật, kiểm tra định dạng và đăng nhập lại |
| Ứng dụng mở hai lần khi đăng nhập | Thiết lập trong ứng dụng và các mục autostart | Giữ một cơ chế, tắt riêng mục thử nghiệm |
| Đã tắt autostart nhưng cửa sổ còn đó | Tiến trình đang chạy | Đóng ứng dụng; kiểm tra hiệu lực ở lần đăng nhập sau |

Đọc nhật ký phiên người dùng nếu cần:

```bash
journalctl --user -b --no-pager | grep -i 'gnome-text-editor'
```

Không có dòng khớp không chứng minh ứng dụng chưa từng chạy; nhiều ứng dụng không ghi sự kiện bạn đang tìm. Hãy ưu tiên tái hiện bằng lệnh mở trực tiếp, rồi kiểm tra cấu hình liên quan. Không vô hiệu hóa hàng loạt dịch vụ desktop để làm cho đăng nhập “nhẹ hơn”.

## 7. Tự kiểm tra và tiêu chí hoàn thành

**Câu hỏi**

1. Vì sao `gnome-text-editor` không thay thế cho `org.gnome.TextEditor.desktop` trong lệnh đặt mặc định?
2. Vì sao một mục trong “Open With” chưa chứng minh nó là chương trình mặc định?
3. Vì sao không đặt chương trình đồ họa cần phiên đăng nhập vào một dịch vụ khởi động máy tùy tiện?
4. Tắt autostart có đóng ứng dụng đang chạy không?
5. Bạn sẽ kiểm tra gì trước khi cài lại một chương trình không mở được tệp?

**Tự đối chiếu**

1. Một tên là gói/lệnh; desktop ID là định danh mà cơ chế liên kết ứng dụng sử dụng.
2. Danh sách ứng dụng có thể xử lý loại tệp và lựa chọn mặc định là hai thông tin khác nhau.
3. Chương trình cần môi trường, quyền và phiên đồ họa của người dùng; khởi động hệ thống và đăng nhập desktop là hai giai đoạn khác nhau.
4. Không. Nó thay đổi hành vi ở lần đăng nhập tiếp theo.
5. Kiểm tra tệp, MIME, mặc định, khả năng mở trực tiếp và quyền truy cập; chỉ cài lại khi có bằng chứng vấn đề thuộc gói.

Hoàn thành bài khi bạn chỉ ra được nguồn cài, chứng minh tệp mẫu mở đúng ứng dụng, kiểm tra autostart qua một lần đăng nhập và khôi phục được lựa chọn cũ. Một cấu hình tốt phải có cách xác minh và cách hoàn tác, không chỉ có lệnh tạo.

