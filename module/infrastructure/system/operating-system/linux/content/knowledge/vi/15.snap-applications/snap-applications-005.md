# Kiểm tra, kết nối và ngắt kết nối Snap interfaces

## 1. Mục tiêu và môi trường

Trong chương Ứng dụng Snap của module OPERATING_SYSTEM_LINUX, bài này hướng dẫn quản lý những kết nối cho phép một snap sử dụng tài nguyên bên ngoài phạm vi riêng. Người quản trị cần đọc đúng trạng thái, thay đúng một kết nối và kiểm tra chức năng sau thay đổi.

Sau bài học, bạn có thể:

- Phân biệt loại interface, plug, slot và connection.
- Dùng snap connections và snap interface để tra cứu từ hai phía.
- Kết nối tới slot hệ thống hoặc slot do snap khác cung cấp.
- Ngắt một connection có chủ đích và hiểu trạng thái được ghi nhớ.
- Phân biệt disconnect thông thường với --forget.
- Kiểm tra quyền thực tế mà không nhầm với quyền Unix hoặc lỗi ứng dụng.

Thực hành trên VM Ubuntu có snapd và nền confinement đầy đủ, Bash, tài khoản thường có sudo. Nhánh thao tác dùng VLC mới cài riêng cho bài và một file marker không bí mật trong home.

Không dùng ứng dụng đang phục vụ công việc, không connect camera/microphone, quyền quản trị hệ thống hoặc thiết bị thật. Không bật classic, devmode hay sửa profile để làm phép thử thành công.

Các lệnh là hướng dẫn cho người học thực hiện trên Ubuntu; chúng không phải kết quả thực thi trong quá trình biên soạn bài.

## 2. Mô hình plug và slot

| Khái niệm | Vai trò | Ví dụ giả định |
| --- | --- | --- |
| Interface type | Định nghĩa loại tài nguyên và chính sách liên quan | home, content, audio-record |
| Plug | Đầu yêu cầu tài nguyên của một snap | demo-editor:home |
| Slot | Đầu cung cấp tài nguyên | :home hoặc demo-runtime:shared-data |
| Connection | Quan hệ giữa plug và slot tương thích | demo-editor:home → :home |

Tên snap và tên plug được ngăn bởi dấu hai chấm. Nếu slot được hệ thống cung cấp, thường thấy cách viết rút gọn như :home.

Tên plug không bắt buộc trùng tên interface type. Ví dụ một plug tên read-app-config có thể dùng loại personal-files với các đường dẫn cụ thể trong metadata.

```text
Snap tiêu thụ
  command/hook dùng plug
            │
            │ connection tương thích
            ▼
Slot do hệ thống hoặc snap khác cung cấp
            │
            ▼
Tài nguyên được sử dụng trong phạm vi policy và quyền liên quan
```

Người dùng không thể thêm một plug bất kỳ chỉ bằng snap connect. Loại interface có trong snapd, package khai báo plug và plug được kết nối là ba điều khác nhau.

## 3. Kiểm kê từ góc nhìn snap

### 3.1. Đọc trạng thái của một snap

```text
snap info --verbose ten-snap
snap connections ten-snap
```

Thay ten-snap bằng tên đã xác minh. Lệnh connections theo tên giúp thấy các plug/slot liên quan, gồm những đầu chưa kết nối phù hợp với output của công cụ.

Bảng minh họa:

```text
Interface        Plug                           Slot          Notes
home             demo-editor:home               :home         -
removable-media  demo-editor:removable-media    -             -
personal-files   demo-editor:read-app-config    -             -
```

Cách đọc:

- home đã có đối tác :home.
- removable-media có plug nhưng Slot là -, nên chưa có connection đó.
- read-app-config là tên plug; loại của nó là personal-files.
- Notes=- không đồng nghĩa Slot=-.

Không dùng bảng giả định trên như danh sách tên snap thật để cài.

### 3.2. Dòng chỉ có slot cũng có ý nghĩa

Khi xem toàn hệ thống, có thể gặp:

```text
Interface  Plug  Slot                       Notes
content    -     demo-runtime:shared-data    -
```

Đây có thể là slot chưa có consumer, không phải một plug đã được cấp quyền rộng. Cần đọc cả hai phía thay vì chỉ thấy chữ content rồi thao tác.

Một snap có thể vừa tiêu thụ tài nguyên ở plug, vừa cung cấp tài nguyên ở slot cho snap khác.

### 3.3. Kiểm tra rộng hơn khi cần

```bash
snap connections
snap connections --all
```

Dạng toàn hệ thống và --all giúp nhìn các endpoint chưa có đối tác. Không mặc định mỗi dòng là một connection đã hoạt động.

Hành vi các lệnh và ví dụ cột được mô tả trong [Connect interfaces](https://snapcraft.io/docs/how-to-guides/manage-snaps/connect-interfaces/).

## 4. Kiểm kê từ góc nhìn loại interface

```bash
snap interface
snap interface --all
snap interface home
```

Hai hướng hỏi khác nhau:

| Hướng hỏi | Lệnh phù hợp |
| --- | --- |
| Snap này đang dùng hoặc khai báo những đầu nào? | snap connections ten-snap |
| Loại home có những phía nào trên hệ thống? | snap interface home |
| Hệ thống biết những loại interface nào? | snap interface --all |

Một loại interface được snapd biết không có nghĩa package bất kỳ đã khai báo nó. Đừng gọi connect tới ten-snap:home trước khi xác nhận endpoint tồn tại.

Bảng [Interfaces reference](https://snapcraft.io/docs/reference/interfaces/) giúp tra phạm vi quyền và đặc điểm từng loại. Kết quả trên máy mới là bằng chứng connection hiện tại.

## 5. Kết nối có chủ đích

### 5.1. Tới slot hệ thống

Cú pháp:

```text
sudo snap connect ten-snap:ten-plug
```

Khi ngữ cảnh cho phép, snapd xác định slot hệ thống tương ứng. Có thể ghi rõ cặp endpoint để mục tiêu dễ kiểm tra:

```text
sudo snap connect ten-snap:ten-plug :ten-slot
```

Đây là mẫu cú pháp, không chạy nguyên văn. Trong công việc thật, lấy tên từ connections và tài liệu của interface.

Ví dụ nếu đã xác minh VLC có plug home và slot hệ thống :home:

```bash
sudo snap connect vlc:home :home
snap connections vlc
```

Nhánh thực hành sẽ kiểm tra điều kiện trước khi chạy lệnh này. Không áp dụng lên VLC đang được dùng từ trước chỉ vì ví dụ có cùng tên.

### 5.2. Tới slot của snap khác

```text
sudo snap connect snap-tieu-thu:plug snap-cung-cap:slot
```

Loại interface phải tương thích. Với content, còn có thuộc tính, nhãn và cách mount tài nguyên liên quan; không phải mọi slot content đều thay thế được cho nhau.

Có slot trên máy không tự chứng minh đó là provider đúng. Đọc metadata, nguồn provider và mục tiêu ứng dụng trước khi nối.

Tài liệu [content interface](https://snapcraft.io/docs/reference/interfaces/content-interface/) mô tả cách chia sẻ tài nguyên. Bài không tạo provider hoặc tự nối runtime đồ họa khác vào ứng dụng.

### 5.3. Xác nhận hai lớp

Sau lệnh connect:

1. Kiểm tra command/change đã hoàn tất, không chỉ được gửi đi.
2. Đọc lại cặp Plug/Slot trong connections.
3. Khởi chạy lại phép thử chức năng theo cùng UID, command và dữ liệu.
4. Xác nhận không có quyền hoặc thay đổi khác ngoài dự tính.

Connection thành công không tự tạo thiết bị, mount volume, đổi owner file hay đăng nhập vào một dịch vụ bên ngoài.

## 6. Ngắt kết nối

### 6.1. Ngắt plug hoặc một cặp xác định

Cú pháp thường dùng:

```text
sudo snap disconnect ten-snap:ten-plug
```

Nếu cần giới hạn chính xác đối tác:

```text
sudo snap disconnect snap-tieu-thu:plug snap-cung-cap:slot
```

Dùng cặp rõ khi có nhiều đối tác và đã xác định mục tiêu. Đọc help của bản cài nếu có khác biệt cú pháp.

Disconnect có thể làm chức năng ngừng hoạt động. Nó không phải một cách xóa package, xóa cấu hình hoặc xóa bản sao dữ liệu ứng dụng đã đọc trước đó.

### 6.2. Không dùng thao tác toàn cục để chữa một lỗi

Chỉ ngắt một endpoint đã hiểu. Không lặp qua mọi dòng connections để ngắt hàng loạt nhằm “khóa ứng dụng” hoặc “reset quyền”.

Một plug có thể phục vụ nhiều command/hook của snap. Đánh giá tác động tới các chức năng liên quan, không chỉ cửa sổ đang nhìn.

### 6.3. Kiểm tra bằng lần chạy mới

Đóng đúng tiến trình thử của ứng dụng rồi chạy lại phép thử. Một file handle cũ, một bản sao trong bộ nhớ hoặc một luồng portal riêng không phải bằng chứng đầy đủ cho direct access của lần mới.

Không kill theo tên chung trên toàn máy để đóng ứng dụng thử. Dùng phiên thử có kiểm soát hoặc thao tác quản lý đúng dịch vụ.

## 7. Auto-connect và trạng thái ngắt được ghi nhớ

### 7.1. Auto-connect không chỉ phụ thuộc tên interface

Một số loại thường được kết nối tự động, một số cần quyền/phê duyệt riêng. Quyết định còn chịu rule của snapd, assertion và các ứng viên slot tương thích.

Một provider mặc định của content plug có thể được cài để đáp ứng prerequisite, nhưng việc có provider không tự vượt các điều kiện auto-connect.

Cơ chế được mô tả tại [Interface auto-connection](https://snapcraft.io/docs/explanation/interfaces/interface-auto-connection/).

Không suy từ tài liệu ghi auto-connect=yes rằng mọi máy chắc chắn có connection; kiểm trạng thái thực.

### 7.2. Disconnect thủ công có thể được giữ qua refresh

Nếu quản trị viên chủ động ngắt một auto-connection, snapd ghi nhận lựa chọn đó để không đơn giản nối lại ở lần refresh tiếp theo.

Trạng thái ghi nhớ có thể còn qua việc remove/reinstall snap. Vì vậy, gỡ rồi cài lại không phải cách đáng tin để reset lựa chọn interface.

Đây là lý do cần ghi baseline và thay đổi đã làm, không thử ngắt trên một ứng dụng đang dùng mà không có kế hoạch.

### 7.3. --forget có mục đích khác disconnect thông thường

```text
sudo snap disconnect --forget snap:plug [snap:slot]
```

--forget bỏ phần trạng thái ghi nhớ liên quan để cơ chế auto-connect có thể xét lại ở thời điểm phù hợp. Nó không phải yêu cầu “tự nối ngay bây giờ” và không xóa dữ liệu ứng dụng.

Chỉ dùng khi chủ ý trả việc kết nối về chính sách tự động, không dùng để khắc phục mọi kết nối đang thiếu. Cú pháp/ý nghĩa cụ thể xem snap help disconnect và [snap(8)](https://manpages.debian.org/bookworm/snapd/snap.8.en.html).

Với một quyết định từ chối quyền cần giữ lâu dài, --forget có thể trái mục tiêu. Phải phân biệt “ngắt và nhớ lựa chọn” với “ngừng nhớ lựa chọn để policy xét lại”.

## 8. Quyền được cấp không thay thế mọi điều kiện khác

| Interface | Nhu cầu điển hình | Giới hạn cần nhớ |
| --- | --- | --- |
| home | Truy cập phạm vi tệp không ẩn trong home | Không tự mở mọi file ẩn hoặc file của người khác |
| removable-media | Truy cập các mountpoint trong phạm vi interface | Không tự mount, giải mã hay đổi owner volume |
| network | Chức năng client mạng | Không tự sửa route/firewall hoặc làm server từ xa sống lại |
| audio-playback | Phát âm thanh qua cơ chế hỗ trợ | Khác thu âm và không tạo thiết bị âm thanh |
| content | Dùng tài nguyên do provider cung cấp | Cần đúng provider/thuộc tính và tài nguyên phù hợp |

Đối chiếu [home](https://snapcraft.io/docs/reference/interfaces/home-interface/) và [removable-media](https://snapcraft.io/docs/reference/interfaces/removable-media-interface/) trước khi sửa quyền file.

Một kết nối vẫn chịu các điều kiện khác như DAC/ACL, mount read-only, đường dẫn hoặc trạng thái dịch vụ. Không chmod 777 khi một denial chưa được phân loại.

Portal chọn file là một cách truy cập môi giới khác. Nếu file đã được cấp qua portal, ngắt home không có nghĩa mọi đường tiếp cận file đó đều bị loại bỏ. Khi thử nghiệm, phải ghi rõ direct path hay portal.

## 9. Quy trình thay đổi một connection trên máy thật

Trước khi chạy lệnh, ghi:

- Snap, revision, command và mode cài.
- Plug, slot, loại interface và thuộc tính liên quan.
- Trạng thái ban đầu: đang nối tới đâu, Notes gì.
- Chức năng cần đạt, dữ liệu/thiết bị cần dùng.
- Tác động tới người dùng hoặc dịch vụ khác.
- Cách kiểm tra và cách khôi phục phù hợp.

Sau đó chỉ đổi một connection, kiểm tra state và thử đúng chức năng. Nếu kết quả chưa đạt, giữ lỗi gốc thay vì cấp thêm nhiều quyền liên tiếp.

Một lần connect có thể ghi Notes=manual. “Khôi phục quyền hoạt động” và “khôi phục đúng provenance/policy tự động ban đầu” là hai mức khác nhau; ghi rõ mức đã đạt.

Không dùng classic/devmode như một phần của quy trình connect bình thường. Chế độ đó thay đổi giả định bảo vệ và không giải thích được endpoint nào còn thiếu.


## 10. Phòng thực hành: thay đổi đúng vlc:home

### 10.1. Lý do chọn ca thử

VLC được dùng vì tài liệu quản lý interface có ví dụ plug home của ứng dụng này. Phòng thực hành không phát media, không mở camera/microphone và không kết nối thiết bị.

Ta dùng shell của command vlc để đọc một file văn bản do bài tạo trong home. Cách này tránh nhầm direct path với việc GUI cấp quyền qua portal.

Cài VLC có thể tải thêm base/runtime và dùng dung lượng đáng kể hơn một tiện ích CLI nhỏ. Chỉ làm nhánh này trên VM đã chuẩn bị; phần đọc interface không bắt buộc cài mới phần mềm.

Thông tin Store, revision và các plug có thể thay đổi. Kiểm tra [listing VLC](https://snapcraft.io/vlc) cùng dữ liệu cục bộ, không giả định mọi bản đều có bảng giống hệt bài.

### 10.2. Preflight không dùng ứng dụng có sẵn

Chỉ làm trên VM Ubuntu độc lập, tài khoản thường, có snapshot. Nếu VLC đã cài hoặc đang được dùng, không dùng nó cho chu trình ngắt quyền.

```bash
sudo -v

bash <<'CHECK'
if [ "$(id -u)" -eq 0 ]; then
    printf 'STOP: dùng tài khoản thường cho ca thử file.\n' >&2
    exit 1
fi

if ! command -v snap >/dev/null ||
   ! snap list >/dev/null; then
    printf 'STOP: chưa xác nhận được CLI/daemon Snap hoạt động.\n' >&2
    exit 1
fi

if snap list vlc >/dev/null 2>&1; then
    printf 'STOP: VLC đã cài từ trước, không dùng cho ca thay quyền.\n' >&2
    exit 1
fi

for path in "$HOME/snap/vlc" /var/snap/vlc /snap/vlc
do
    if sudo test -e "$path" || sudo test -L "$path"; then
        printf 'STOP: còn dữ liệu/đường dẫn VLC cần xác minh: %s\n' \
            "$path" >&2
        exit 1
    fi
done

printf 'PREFLIGHT PASS\n'
CHECK
```

Chỉ tiếp tục khi có PASS. Không xóa dữ liệu cũ để vượt kiểm tra.

```bash
snap version
snap debug confinement
snap changes
snap help disconnect
snap info --verbose vlc
```

Xác nhận nền confinement đầy đủ, không có change lỗi/chạy liên quan chưa hiểu, công cụ có --forget và Store cung cấp đúng snap dự định ở stable.

Nếu nền partial, package cần classic/devmode hoặc trạng thái khác giả định, dừng nhánh thử chuẩn để xác minh. Không nới mode nhằm tiếp tục bài.

### 10.3. Tạo thư mục mới không ẩn và marker

```bash
lab_if_dir=$(mktemp -d "$HOME/SnapInterfaceLab.XXXXXX")
```

Chỉ tiếp tục khi lệnh thành công và đường dẫn mới nằm trong home. Tên không bắt đầu bằng dấu chấm để phù hợp với ca thử home interface.

```bash
printf '%s\n' 'Marker giả để thử home interface.' \
    > "$lab_if_dir/marker.txt"

chmod 0700 "$lab_if_dir"
chmod 0600 "$lab_if_dir/marker.txt"

id -u
cat "$lab_if_dir/marker.txt"
stat -c 'uid=%u mode=%a path=%n' "$lab_if_dir/marker.txt"

snap list --all > "$lab_if_dir/snaps.before.txt"
snap saved > "$lab_if_dir/snapshots.before.txt"
```

Marker không có dữ liệu thật. Không dùng symlink tới vị trí ngoài home, không chọn thư mục ẩn và không thử file của tài khoản khác.

### 10.4. Cài mới VLC và ghi baseline connection

```bash
sudo snap install vlc --channel=latest/stable

snap list vlc
snap info --verbose vlc
snap connections vlc
snap interface home
```

Đọc kết quả cài; nếu lỗi, dùng change/task để xác định trước khi thử quyền.

Ca chuẩn yêu cầu:

- VLC được cài bình thường theo strict, không devmode.
- Có plug vlc:home loại home.
- Plug đang nối tới :home.
- Không có thay đổi khác đồng thời đang tác động ca thử.

Nếu plug không có hoặc baseline khác, ghi dữ kiện và dừng nhánh chuẩn; không tự thêm plug hay đổi artifact để ép giống bài.

```bash
snap connections vlc > "$lab_if_dir/connections.initial.txt"
snap info --verbose vlc > "$lab_if_dir/info.initial.txt"
```

Ghi revision và Notes của dòng home. Nếu nó được tự nối khi cài, lưu đó là provenance ban đầu; lần manual connect sau có thể hiện Notes khác dù quyền hoạt động giống nhau.

## 11. Phép thử A: connection đang hoạt động

### 11.1. Ghi path ở host và mở shell

```bash
printf 'Đường dẫn marker cần nhập: %s\n' "$lab_if_dir/marker.txt"
cd -- "$HOME"
snap run --shell vlc
```

snap run --shell mở môi trường của command, không chạy giao diện VLC như thường lệ. Không thêm sudo.

Trong shell mới:

```bash
id -u
printf 'snap=%s revision=%s\n' "$SNAP_NAME" "$SNAP_REVISION"

printf 'Nhập đường dẫn tuyệt đối marker của bài: '
IFS= read -r lab_marker_path

if cat "$lab_marker_path"; then
    printf 'RESULT=READ_OK\n'
else
    printf 'RESULT=READ_FAILED\n'
fi
```

Nhập đúng đường dẫn tuyệt đối đã in, không thêm dấu nháy, không gõ ~ hay $HOME. Các biến shell host không được mặc định có trong snap shell.

Kỳ vọng đọc được marker khi cùng tài khoản và home đang được nối. Nếu A thất bại, dừng để kiểm tra path, mode, runtime/profile trước; chưa thể dùng B để chứng minh tác dụng disconnect.

Thoát shell:

```bash
exit
```

### 11.2. Ghi nhận kết quả

Ở host, lưu hoặc ghi tay: timestamp, revision, UID, connection và READ_OK. Không cần dump toàn bộ env hoặc dữ liệu người dùng.

Thành công của phép thử chỉ chứng minh quyền đọc trực tiếp file này trong ca đã ghi. Không suy nó cấp mọi file ẩn hoặc mọi mountpoint ngoài home.

## 12. Phép thử B: ngắt đúng một connection

Sau khi đã thoát shell A:

```bash
lab_if_denied_since=$(date --iso-8601=seconds)

sudo snap disconnect vlc:home :home
snap connections vlc

snap connections vlc > "$lab_if_dir/connections.disconnected.txt"
```

Cần thấy dòng home có Plug=vlc:home, Slot=-. Không chỉ nhìn Notes. Các dòng audio, network, content và interface khác giữ trong phạm vi baseline, không cần thay.

Nếu lệnh báo change đang chạy hoặc lỗi policy, ghi nguyên lỗi. Đừng ngắt thêm plug khác để làm bài tiếp tục.

Mở một shell mới, cùng tài khoản:

```bash
printf 'Đường dẫn marker: %s\n' "$lab_if_dir/marker.txt"
cd -- "$HOME"
snap run --shell vlc
```

Lặp lại đúng khối đọc marker của A. Kỳ vọng direct read bị từ chối trong môi trường strict của bài. Không đổi mode marker, không chạy cat bằng root và không dùng file chooser portal.

Đọc lỗi cụ thể:

| Quan sát | Kết luận phù hợp |
| --- | --- |
| A đọc được; B Permission denied, đúng path/revision | Phù hợp với quyền direct home đã bị rút, cần đối chiếu log/state |
| B No such file or directory | Kiểm lại path/namespace, không gọi đó chắc chắn là AppArmor denial |
| B vẫn đọc được | Xác minh mode, command/profile, quyền khác, revision và đường cấp truy cập |
| Không mở được shell B | Đó là lỗi môi trường/khởi chạy cần điều tra riêng |
| Host cũng không đọc được | Điều kiện file/UID đã khác, chưa thể chỉ quy cho interface |

Thoát shell B bằng exit trước khi làm bước tiếp theo. Không giữ handle hay tiến trình cũ làm căn cứ đánh giá quyền của lần mới.

Ở host, kiểm marker và log theo thời gian nếu cần:

```bash
cat "$lab_if_dir/marker.txt"

sudo journalctl -k --since "$lab_if_denied_since" --no-pager |
    grep -F 'apparmor="DENIED"' |
    grep -F 'profile="snap.vlc.'
```

Liên hệ path, profile và timestamp. Không có dòng khớp không tự chứng minh quyền đã được cho phép; việc lưu audit/log và lỗi xảy ra ở lớp nào còn ảnh hưởng.

## 13. Phép thử C: kết nối lại rõ đối tác

```bash
sudo snap connect vlc:home :home
snap connections vlc

snap connections vlc > "$lab_if_dir/connections.reconnected.txt"
```

Kỳ vọng Slot=:home. Notes có thể hiện manual vì chính bạn đã nối; đây là dữ kiện cần giữ.

Mở shell mới lần nữa:

```bash
printf 'Đường dẫn marker: %s\n' "$lab_if_dir/marker.txt"
cd -- "$HOME"
snap run --shell vlc
```

Lặp khối đọc marker A dưới cùng UID, đúng path. Kỳ vọng đọc lại được. Sau đó exit.

Chuỗi đầy đủ:

| Mốc | Slot của vlc:home | Kết quả direct read cần quan sát |
| --- | --- | --- |
| A | :home | Đọc được |
| B | - | Bị giới hạn trong nền/phạm vi đã xác nhận |
| C | :home | Đọc lại được |

Nếu revision hoặc dữ liệu thay giữa các mốc, ghi khác biệt và không coi đây là phép đối chiếu chỉ có một biến thay đổi.

Không cần mở media, camera hoặc microphone để chứng minh quản lý home interface. Một chức năng ứng dụng thành công không tự chứng minh mọi permission khác đúng.

## 14. Bỏ lựa chọn ngắt của bài và kết thúc

### 14.1. Xử lý trạng thái ngắt được nhớ

Ca B đã dùng disconnect thủ công. Vì ứng dụng là mới cài riêng cho bài, mục tiêu kết thúc là không để một lựa chọn ngắt của phòng thực hành ảnh hưởng lần cài về sau.

Sau C, connection home đang hoạt động. Đọc help của bản cài, rồi dùng đúng cặp của bài:

```bash
sudo snap disconnect --forget vlc:home :home
snap connections vlc
```

--forget cho phép bỏ phần ghi nhớ liên quan khi ngắt. Đừng coi nó là lệnh connect; connection có thể đang ngắt sau lệnh này, và cơ chế tự nối sẽ được xét khi có sự kiện phù hợp.

Bài không refresh toàn máy hoặc gỡ/cài lại liên tiếp để ép quan sát auto-connect. Nếu lệnh không được hỗ trợ hoặc lỗi, giữ ghi chép và dùng snapshot VM để khôi phục đúng nền thay vì sửa state thủ công.

Với một ứng dụng thật mà chủ ý quản trị là giữ quyền bị rút, không dùng --forget: làm vậy có thể cho phép policy xét auto-connect trở lại.

### 14.2. Gỡ đúng VLC mới cài

Đã thoát mọi shell VLC của bài, không có phiên VLC nào dùng cho công việc:

```bash
sudo snap remove vlc

snap list vlc
snap changes
snap saved
```

Remove thông thường có thể tạo snapshot dữ liệu theo chính sách. Không dùng --purge để kỳ vọng reset mọi trạng thái interface, và không xóa snapshot có từ trước.

list báo VLC không còn cài có thể trả khác 0, đó là kết quả dự kiến. Đọc change remove đã hoàn tất.

Giữ thư mục marker/ghi chép để xem lại. Base/content/runtime được tải có thể còn; không tự xóa bằng tên hoặc unmount.

Nếu cần VM trở về đúng ảnh trước bài, dùng snapshot VM. Gỡ một snap không bảo đảm rollback mọi artifact hoặc metadata của cả hệ thống.

## 15. Kết nối tới provider snap: tình huống phân tích

Ca giả định, không yêu cầu cài hai snap có tên dưới đây:

```text
Consumer: report-viewer
Plug: report-viewer:theme-data
Loại: content

Provider: theme-runtime
Slot: theme-runtime:shared-theme
Loại: content

Giả định: thuộc tính/nhãn và phiên bản tương thích đã được xác minh.
```

Cú pháp tương ứng:

```text
sudo snap connect report-viewer:theme-data theme-runtime:shared-theme
snap connections report-viewer
snap connections theme-runtime
```

Để ngắt đúng cặp:

```text
sudo snap disconnect report-viewer:theme-data theme-runtime:shared-theme
```

Cần đọc cả consumer và provider để xác nhận cùng quan hệ. Một slot có thể phục vụ nhiều consumer; ngắt cặp này không được suy rằng mọi consumer khác cũng phải mất quyền.

Nếu thiếu provider hoặc nhãn không khớp, việc chỉ có chữ content ở hai phía chưa đủ. Không nối sang một runtime khác cùng tên loại để chữa lỗi phỏng đoán.

Ở ứng dụng thật, thay provider còn liên quan nội dung/ABI và tính sẵn sàng runtime. Connection thành công chưa thay kiểm tra ứng dụng.

## 16. Chẩn đoán lỗi connect/disconnect

| Triệu chứng | Câu hỏi cần trả lời | Hướng xử lý |
| --- | --- | --- |
| Không có plug tên đã gõ | Tên endpoint đúng hay chỉ là tên loại interface? | Đọc connections/metadata; không tự thêm plug |
| Không có slot | Provider đã có, đúng hệ thống và tên chưa? | Xác định provider, không đoán đối tác |
| Không được policy cho phép nối | Interface/thuộc tính/assertion yêu cầu gì? | Đọc lỗi và tài liệu; không dùng force/nới mode |
| Connect thành công nhưng chức năng lỗi | DAC, path, thiết bị, portal hoặc app còn thiếu gì? | Thử đúng chức năng theo lớp |
| Disconnect xong tưởng vẫn truy cập | Có tiến trình/handle/cache/luồng quyền khác không? | Thử lần chạy mới, cùng path và profile |
| Refresh không tự nối lại | Có lựa chọn manual disconnect được nhớ? | Xem lịch sử/baseline, chỉ forget nếu đúng mục tiêu |
| Reinstall vẫn ngắt | State connection có thể còn qua remove | Không dùng purge như nút reset quyền |
| Notes=manual sau khôi phục | Connection được nối thủ công | Phân biệt quyền hiện hành với provenance |
| State thay đổi bất ngờ | Có refresh, declaration/policy hoặc công cụ khác không? | Ghi timeline, revision và changes |
| Change khác đang xử lý | Có xung đột thao tác quản lý không? | Đọc change/tasks thay vì abort hoặc restart tùy tiện |

Khi có một ID change liên quan:

```text
snap changes
snap tasks ID-da-xac-dinh
```

Không sao chép một ID từ ví dụ khác. Nếu dùng --no-wait, việc lệnh trả về chưa đồng nghĩa task đã hoàn tất; bài chính không cần tùy chọn này.

Không sửa /var/lib/snapd/state.json, profile AppArmor hay metadata dưới /snap để chữa lỗi quản lý connection thường ngày. Những thay đổi đó không phải phương thức hoàn tác được quản lý của bài.

## 17. Những kết luận dễ sai

### 17.1. “Slot có tên là đã cấp quyền”

Một dòng provider slot chưa có Plug không tự cấp cho mọi snap. Cần quan hệ connection và policy tương ứng.

### 17.2. “Có một dòng interface là đã kết nối”

Đọc cột Slot/Plug, không chỉ cột Interface. Một endpoint được khai báo nhưng để trống đối tác là dữ kiện thường gặp.

### 17.3. “Ngắt network là xóa mọi đường mạng của hệ thống”

Chỉ thay kết nối trong phạm vi snap đã chọn. Nó không đổi routing/firewall chung hay tác động mọi ứng dụng khác. Phân tích thêm các quyền/đường giao tiếp khác nếu mục tiêu là đánh giá đầy đủ ứng dụng.

### 17.4. “Connect được thì có thể bỏ quyền Unix”

Không. Connection không phải chown/chmod. Với ổ ngoài, host có thể mount với uid/gid/options hoặc ACL khác; cần xử lý điều kiện đó đúng mục tiêu.

### 17.5. “--forget làm quyền luôn ở trạng thái đóng”

Không. Nó cho phép quên lựa chọn ngắt được nhớ để policy có thể auto-connect sau này. Với yêu cầu ngăn một auto-connection tái lập, cần hiểu chính sách disconnect thông thường.

### 17.6. “Đưa file vào symlink là vượt phạm vi”

Symlink không phải cơ chế bỏ kiểm soát tài nguyên đích. Khi chẩn đoán, ghi cả đường dẫn nhập và đích thực, tránh so hai tài nguyên khác nhau.

## 18. Bài tập tự kiểm tra

### 18.1. Câu hỏi

1. Interface type tồn tại trên máy có chứng minh mọi snap đều có plug tương ứng không?
2. Plug tên read-config có bắt buộc dùng interface type read-config không?
3. Một dòng có Notes=- và Slot=:home là đã nối hay đã ngắt?
4. Một dòng Plug=-, Slot=provider:shared-data nói gì?
5. Khi nào nên ghi rõ cả plug và slot trong connect/disconnect?
6. Kết nối removable-media có tự mount ổ và đổi owner file không?
7. Disconnect có tự xóa dữ liệu ứng dụng đã sao chép không?
8. Vì sao cần mở lần chạy mới khi thử quyền sau thay đổi?
9. Manual disconnect của auto-connection có chắc bị refresh tự đảo ngược không?
10. --forget có đồng nghĩa connect ngay không?
11. Remove --purge có phải phương pháp bảo đảm reset mọi lựa chọn ngắt interface không?
12. Gọi connect thành công có đủ kết luận lỗi ứng dụng đã hết không?

### 18.2. Gợi ý đối chiếu

1. Không. Package phải khai báo endpoint phù hợp.
2. Không. Tên plug có thể mô tả mục đích, còn loại interface được khai báo riêng.
3. Đã có đối tác :home; Notes=- không phải dấu ngắt ở Slot.
4. Có slot được cung cấp nhưng dòng đó không có consumer plug tương ứng.
5. Khi cần xác định đối tác, đặc biệt provider snap hoặc trường hợp nhiều connection.
6. Không. Đây là quyền truy cập theo phạm vi; mount và DAC vẫn riêng.
7. Không. Thu hồi connection không thu hồi bản sao đã có.
8. Tránh nhầm tiến trình/handle/cache hoặc ngữ cảnh cũ với direct access của lần mới.
9. Không. Snapd có cơ chế nhớ lựa chọn ngắt thủ công.
10. Không. Nó liên quan trạng thái ghi nhớ và khả năng xét tự nối sau.
11. Không. Không dùng ý nghĩa purge dữ liệu để suy toàn bộ policy được reset.
12. Không. Còn cần state, task và phép thử chức năng cùng điều kiện.

### 18.3. Bài tập đọc một bảng

Dữ kiện giả định độc lập:

```text
Interface        Plug                     Slot                     Notes
home             reader:documents         :home                    manual
content          reader:theme             themes:shared            -
removable-media  reader:external          -                        -
content          -                        reader:exported-data     -
```

Trả lời:

- Plug nào đã nối tới hệ thống?
- Plug nào nối tới snap khác?
- Plug nào chưa có quyền qua connection trong bảng?
- Dòng cuối có cho mọi snap đọc dữ liệu của reader không?
- Muốn nối reader:external, vì sao phải kiểm tra loại/phạm vi và slot trước?

Tự đối chiếu: documents là plug dùng home nối tới hệ thống; theme nối tới provider themes; external chưa có Slot. Dòng exported-data chỉ cho thấy slot ở phía reader, chưa tự cấp quyền cho consumer bất kỳ. external là tên plug chứ không phải lời hứa tự mount hay mở mọi vị trí ngoài home.

### 18.4. Bài tập chọn hoàn tác

Hai ca độc lập:

- A: Quản trị viên chủ động rút một quyền không muốn ứng dụng có lại sau refresh.
- B: Trên VM thử, một auto-connection đã bị ngắt tạm và giờ muốn policy có thể tự xét nối lại như trước.

Hãy phân biệt ý định của disconnect thông thường và --forget.

Tự đối chiếu: A cần bảo toàn lựa chọn ngắt theo cơ chế quản lý, không forget vì muốn “dọn sạch”. B có thể dùng --forget đúng endpoint sau khi hiểu hiệu lực và phiên bản công cụ; lệnh không thay phép connect nếu cần nối ngay, không đồng nghĩa dữ liệu ứng dụng bị xóa.

## 19. Tiêu chí hoàn thành

Bạn hoàn thành khi đọc được cả hai endpoint, chọn đúng lệnh và giải thích được khác biệt giữa state kết nối với quyền truy cập thực tế.

Trong ca VM, cần baseline, ba lần thử A/B/C cùng marker, revision/UID và output connections sau từng thay đổi. Nếu kết quả khác dự kiến, phân loại đúng lỗi thay vì nới quyền để ép thành công.

Kết thúc không để lựa chọn ngắt của phòng thực hành ảnh hưởng lần dùng sau, chỉ gỡ snap được cài mới và giữ ghi chép. Với ứng dụng thật, mọi thay đổi interface cần một mục tiêu, phạm vi, phép kiểm tra và cách hoàn tác rõ ràng.
