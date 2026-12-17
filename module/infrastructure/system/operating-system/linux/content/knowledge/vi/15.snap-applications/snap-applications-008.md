# Quay lại revision trước bằng snap revert

## 1. Mục tiêu và môi trường

Trong chương Ứng dụng Snap của module OPERATING_SYSTEM_LINUX, bài này hướng dẫn quay lại một revision đã dùng trước đó khi cần chẩn đoán hoặc tạm tránh regression trên Ubuntu. Người quản trị cần biết chính xác phần nào được quay lại và phần nào vẫn giữ trạng thái mới.

Sau bài học, bạn có thể:

- Phân biệt version, revision, channel và snapshot dữ liệu.
- Kiểm tra revision cũ còn được giữ trên máy hay không.
- Dùng snap revert mặc định hoặc chọn revision rõ ràng.
- Kiểm tra change/task, revision hiện hành và chức năng sau thao tác.
- Giải thích giới hạn với dữ liệu common, database và tài nguyên bên ngoài.
- Lập kế hoạch trở lại cập nhật mà không vô tình đưa revision lỗi vào sử dụng ngay.

Thực hành dùng VM Ubuntu có systemd, snapd hoạt động và snapshot VM. Phần thực hành tạo đúng một snap cục bộ chỉ chứa script mẫu, không có daemon, hook hoặc interface bổ sung. Hai artifact khác version giúp tạo lịch sử revision có kiểm soát.

Không revert snapd, base, kernel, ứng dụng có dữ liệu thật hoặc dịch vụ đang phục vụ người dùng để làm bài. Các trường hợp đó có yêu cầu riêng, rộng hơn ca ứng dụng mẫu.

Các lệnh Linux là hướng dẫn để người học thực hiện. Bài không báo cáo rằng chúng đã được chạy trên một Ubuntu cụ thể trong quá trình biên soạn.

## 2. Revision không phải version hiển thị

| Khái niệm | Ý nghĩa | Cách đọc |
| --- | --- | --- |
| Version | Chuỗi phiên bản mà nhà đóng gói công bố | Cột Version hoặc SNAP_VERSION |
| Revision | Định danh một artifact trong cơ chế Snap | Cột Rev hoặc SNAP_REVISION |
| Tracking/channel | Luồng phát hành đang được theo dõi | Tracking trong list/info |
| Snapshot dữ liệu | Một bản lưu dữ liệu/cấu hình theo cơ chế snapshot | snap saved |
| Revision hiện hành | Artifact đang được snapd chọn để chạy | list và môi trường của lần chạy mới |

Hai revision có thể có cùng version. Vì vậy, “đã quay về version 1.0” chưa đủ xác định artifact nếu có nhiều revision cùng chuỗi đó.

Với snap từ Store, revision thường là một số được Store cấp. Với snap cục bộ không có assertion Store tương ứng, snapd có thể cấp revision dạng x1, x2. Không so các số revision của hai tên snap khác nhau để đánh giá chúng mới hay cũ hơn nhau.

Thông tin môi trường và định danh được mô tả trong [Snap environment variables](https://snapcraft.io/docs/reference/development/environment-variables/).

## 3. snap revert làm gì?

### 3.1. Ý nghĩa cơ bản

Cú pháp:

```text
sudo snap revert ten-snap
```

Mặc định, lệnh cố quay về trạng thái revision trước lần refresh gần nhất của snap đã chọn. Nó tái kích hoạt revision được giữ và dùng dữ liệu gắn với revision đó theo cơ chế của snapd.

Có thể chọn đích:

```text
sudo snap revert ten-snap --revision=revision-da-xac-nhan
```

Các tên trên là chỗ giữ chỗ, phải thay bằng dữ kiện máy. Không sao chép một số revision từ tài liệu của máy khác rồi coi nó là đích có sẵn.

Ý nghĩa dữ liệu gắn revision và ngoại lệ dữ liệu chia sẻ được mô tả ở [snap(8), lệnh revert](https://manpages.debian.org/bookworm/snapd/snap.8.en.html).

### 3.2. Đích phải thực sự khả dụng

```text
snap list --all ten-snap
```

Đọc cả các dòng disabled. Chúng có thể là revision không hiện hành được giữ trên máy, phù hợp để đánh giá đích revert.

Không có revision cũ thích hợp thì dừng đường revert cục bộ và đánh giá phương án phục hồi khác. Lệnh --revision không phải công cụ tải tùy ý mọi artifact từng xuất hiện trong lịch sử Store.

Việc quản lý số revision được giữ có chính sách riêng. Không dọn revision cũ ngay khi cần điều tra regression, rồi mong revert tự tái tạo được lịch sử đã mất.

### 3.3. Disabled là trạng thái revision trong bảng này

Sau revert, revision vừa rời khỏi vị trí hiện hành có thể hiện disabled, còn đích được kích hoạt.

Điều đó không có nghĩa toàn bộ snap đã bị gỡ hoặc mọi service của nó bị vô hiệu hóa. Phải đọc đúng dòng revision và trạng thái dịch vụ riêng.

Không dùng snap enable hoặc sửa symlink current để “bật” một revision cũ. Dùng thao tác quản lý revision của snapd.

## 4. Phạm vi dữ liệu cần tách

| Vùng/trạng thái | Cách nghĩ khi revert |
| --- | --- |
| Payload revision | Chuyển sang artifact đích |
| Dữ liệu/cấu hình gắn revision | Dùng trạng thái liên quan revision đích theo cơ chế revert |
| SNAP_COMMON, SNAP_USER_COMMON | Dữ liệu chia sẻ không tự được quay về cùng payload bởi revert |
| Tài liệu hoặc file bên ngoài vùng quản lý | Không tự coi được phục hồi |
| Database/dịch vụ bên ngoài | Cần quy trình phục hồi riêng |
| Kernel, gói APT, host và snap khác | Không tự quay lui theo một revert ứng dụng |

### 4.1. Thư mục theo revision và common

Một bố trí thường gặp trên Ubuntu:

```text
~/snap/ten-snap/
├─ <revision-cu>/       dữ liệu người dùng gắn revision cũ
├─ <revision-moi>/      dữ liệu người dùng gắn revision mới
├─ current -> ...
└─ common/             dữ liệu chia sẻ qua revision
```

Bên trong môi trường ứng dụng, dùng SNAP_USER_DATA và SNAP_USER_COMMON để phân biệt. Dữ liệu hệ thống còn có SNAP_DATA và SNAP_COMMON.

Payload dưới /snap là chỉ đọc, khác các vùng dữ liệu ghi được. Đường dẫn được giải thích trong [Data locations](https://snapcraft.io/docs/reference/administration/data-locations/).

Không tự sửa current hoặc chép dữ liệu giữa hai thư mục revision để thay revert. Những file đó chưa phản ánh toàn bộ trạng thái quản lý, hook hay tích hợp ứng dụng.

### 4.2. Dữ liệu mới có thể không xuất hiện khi quay về

Giả sử bản A có một marker trong dữ liệu gắn revision. Sau refresh sang B, B thay marker đó. Revert về A có thể làm lần chạy mới thấy trạng thái gắn với A thay vì thay đổi B vừa ghi.

Đó là hậu quả cần dự tính, không phải bằng chứng revert thất bại. Hãy bảo toàn phần dữ liệu mới cần dùng trước khi quay lại.

Đồng thời, nếu B sửa dữ liệu common, A có thể vẫn nhìn thấy dữ liệu common đã sửa. Hai vùng dữ liệu không cùng một đường quay lui.

### 4.3. Schema và tác động bên ngoài

Nếu B đã chuyển database common từ schema 1 sang schema 2, A có thể không đọc được dù artifact A được kích hoạt thành công.

Một yêu cầu gửi ra API bên ngoài, email đã gửi hoặc file người dùng đã ghi cũng không tự bị đảo ngược. Không hứa snap revert là rollback toàn bộ giao dịch nghiệp vụ.

Kế hoạch phục hồi ứng dụng cần nói rõ dữ liệu nào giữ, dữ liệu nào phục hồi, điểm thời gian nào và cách kiểm tra tương thích.

## 5. Revert khác restore snapshot

| Thao tác | Mục đích chính |
| --- | --- |
| snap revert | Quay trạng thái ứng dụng sang revision được giữ cùng phần trạng thái liên quan |
| snap save | Tạo snapshot dữ liệu/cấu hình thuộc phạm vi Snap |
| snap restore | Thay dữ liệu/cấu hình hiện tại bằng dữ liệu snapshot đã chọn |
| Snapshot VM | Bản lưu ở lớp VM theo phạm vi hypervisor |
| Backup ứng dụng | Bảo vệ dữ liệu theo yêu cầu nhất quán của ứng dụng |

snap restore không phải cú pháp khác để chọn artifact revision. Snapshot dữ liệu cũng không nên được coi là toàn bộ bộ cài .snap có thể dùng độc lập ở mọi máy.

Trước save/restore, cần biết dịch vụ hoặc ứng dụng có đang ghi dữ liệu không. Với database thật, file copy khi đang chạy có thể chưa là backup nhất quán theo yêu cầu phục hồi.

Khi restore, đóng ứng dụng/dừng dịch vụ phù hợp rồi chọn đúng set/snap/user. Khôi phục nhầm snapshot có thể ghi đè dữ liệu mới. Hành vi được mô tả trong [Create data snapshots](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/).

Bài thực hành chỉ tạo snapshot làm điểm lưu dữ liệu thử; không tự restore nó sau revert để tránh trộn hai cơ chế trong một kết luận.

## 6. Channel không tự quay lại cùng revision

Một revision cũ có thể đã được cài từ channel khác. Revert sang artifact đó không tự đổi tracking về channel trước.

Ví dụ giả định:

```text
Trước đây: revision 100 từng chạy từ latest/stable.
Sau đó: chuyển sang latest/candidate và dùng revision 110.
Revert: revision 100 được dùng lại.
Tracking: vẫn phải đọc vì không tự đổi về stable chỉ do revert.
```

Nếu mục tiêu vận hành gồm quay về luồng stable, phải đánh giá thay channel như một quyết định riêng. Không gộp “artifact hiện hành đã cũ hơn” thành “mọi chính sách cập nhật đã như trước”.

Theo tài liệu quản lý cập nhật, snapd không tự refresh trở lại đúng revision vừa bị revert khỏi, nhưng có thể nhận một revision mới khác mà publisher công bố. Yêu cầu refresh đích danh snap có thể đưa revision đã tránh trở lại. Xem [Manage updates: revert](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Do đó, sau revert không chạy ngay sudo snap refresh ten-snap chỉ để “kiểm tra cập nhật”. Đó là một thao tác có thể thay đổi kết quả vừa đạt. Lệnh snap refresh --list hoặc --time là phép đọc có mục đích khác.

## 7. Chuẩn bị trước một revert thực tế

### 7.1. Xác minh regression thay vì suy từ thời điểm

Ứng dụng lỗi sau refresh chưa đủ chứng minh artifact mới là nguyên nhân. Có thể mạng, quyền interface, cấu hình, dependency/runtime hoặc dịch vụ bên ngoài thay đổi cùng lúc.

Ghi lại:

- Thời điểm bắt đầu lỗi và refresh liên quan.
- Snap/command, revision, version, architecture và tracking.
- Change/task đã hoàn tất hay đang lỗi.
- Lỗi và log đầu tiên có thể tái hiện.
- Phép kiểm tra chức năng từng thành công ở bản trước.
- Dữ liệu đã bị ứng dụng mới sửa/migration gì.

Revert có thể là một biện pháp giảm ảnh hưởng có kiểm soát hoặc phép đối chiếu, nhưng không thay việc chẩn đoán nguyên nhân.

### 7.2. Đọc trạng thái đủ dùng

```text
snap info --verbose ten-snap
snap list --all ten-snap
snap connections ten-snap
snap services ten-snap
snap changes
snap saved
```

Dùng tên thật đã xác minh. Với ID change liên quan, đọc snap tasks ID. Không dùng một ID có sẵn trong ví dụ.

Kiểm tra đích cũ vẫn còn và phù hợp. Không chọn chỉ theo version đẹp hoặc revision nhỏ nhất.

### 7.3. Chuẩn bị dữ liệu và thời gian gián đoạn

Revert có thể liên quan dừng/khởi động dịch vụ và hook. Với desktop, đóng ứng dụng; với service, có kế hoạch ngừng nhận công việc và bảo vệ dữ liệu phù hợp.

Đừng dùng kill hàng loạt hoặc dừng toàn bộ snapd để tạo điều kiện. Tác động phải giới hạn vào ứng dụng và dịch vụ cần xử lý.

Với snapd/base/kernel, không áp nguyên bài ứng dụng thường. Các thành phần nền tảng có thể có ràng buộc hoặc ảnh hưởng tới toàn hệ thống.

## 8. Thực hiện và xác minh

### 8.1. Chọn mặc định hay rõ revision?

| Cách | Khi thích hợp |
| --- | --- |
| snap revert ten-snap | Đã xác minh trạng thái trước lần refresh gần nhất chính là đích muốn |
| snap revert ten-snap --revision=... | Có nhiều revision và cần một đích cụ thể đã được kiểm tra |

Không dùng revert liên tiếp như công tắc “chắc quay dần về cũ hơn”. Mỗi lần thay đổi cần đọc lại đích và trạng thái thực.

Không thêm --classic hoặc --devmode để vượt lỗi revert. Những cờ này thay mode, làm phép đối chiếu không còn chỉ đổi revision và có thể nới quyền ngoài mục tiêu.

### 8.2. Đọc task sau lệnh

```text
sudo snap revert ten-snap
snap changes
snap tasks ID-vua-xac-dinh
snap list --all ten-snap
snap info --verbose ten-snap
```

Nếu dùng --no-wait trong một quy trình khác, lệnh trả ID chưa có nghĩa change hoàn tất. Bài không cần --no-wait.

Lệnh báo lỗi thì không giả định máy vẫn nguyên trạng hoặc chắc đã quay lui xong. Đọc task và hiện trạng để biết bước nào diễn ra.

### 8.3. Kiểm tra chức năng với tiến trình mới

Chạy command/lần ứng dụng mới để đọc revision đang sử dụng. Với dịch vụ, kiểm process, trạng thái, log và readiness sau thao tác.

Đừng chỉ thấy current đã đổi rồi kết luận database phục hồi đúng. Cần phép kiểm tra nghiệp vụ đã xác định trước: một tác vụ đọc, ghi hoặc phục vụ an toàn theo ứng dụng.

So sánh với bằng chứng regression, ghi kết quả và giới hạn. Nếu lỗi còn, quay lại giả thuyết nguyên nhân; không tự revert những snap nền tảng khác.

## 9. Trở lại luồng cập nhật có kế hoạch

Revert thường là trạng thái tạm cần được theo dõi. Ghi lý do, đích, dữ liệu, người theo dõi và điều kiện kết thúc.

Khi có bản sửa:

1. Đọc revision/channel được công bố và thay đổi của ứng dụng.
2. Kiểm thử trên môi trường tương đương với dữ liệu phù hợp.
3. Xác định kế hoạch dữ liệu nếu có migration.
4. Thực hiện refresh đúng snap trong thời điểm đã chọn.
5. Kiểm tra revision và chức năng sau thay đổi.
6. Gỡ các chính sách tạm đúng phạm vi nếu trước đó có đặt.

Không tự coi “có số revision mới” là bằng chứng regression đã được sửa. Cũng không giữ bản cũ vô thời hạn mà bỏ theo dõi bảo mật.

Với snap cục bộ tự tạo của bài, không có publisher Store gửi auto-refresh như một ứng dụng công khai. Kết quả lab về dữ liệu/revision không dùng để chứng minh lịch Store.


## 10. Phòng thực hành: hai artifact cục bộ, một snap mẫu

### 10.1. Thiết kế ca thử

Ta tạo snap tên lab-snap-revert-demo với hai artifact:

| Artifact | Version | Hành vi |
| --- | --- | --- |
| lab-v1.snap | 1.0 | Ghi/đọc hai marker thử nghiệm |
| lab-v2.snap | 2.0 | Cùng hành vi, version khác để nhận diện |

Script chỉ dùng vùng dữ liệu người dùng của chính snap. Nó không có daemon, hook, network hay plug mở rộng. Hai file marker có cùng nội dung định danh lúc được ghi nhưng nằm ở hai vùng khác nhau:

- rev-marker.txt trong SNAP_USER_DATA.
- common-marker.txt trong SNAP_USER_COMMON.

Chuỗi dự kiến:

```text
Cài v1 → ghi A
        ↓
Cài artifact v2 của cùng snap → ghi B
        ↓
Lưu snapshot dữ liệu B
        ↓
Revert về revision v1
        ↓
Đọc payload v1, marker theo revision A và marker common B
```

Đây là ứng dụng mẫu do người học tự tạo để quan sát, không phải một lỗi thật trong phần mềm Store. Nhãn version 2.0 không có nghĩa nó chứa regression.

### 10.2. Điều kiện nền

Dùng VM Ubuntu có snapd hoạt động và nền strict confinement phù hợp. snap pack cần công cụ đóng SquashFS trong môi trường; bài giả định mksquashfs đã có.

```bash
snap version
snap debug confinement
command -v mksquashfs
snap help pack
snap help revert
snap changes
```

Nếu thiếu công cụ/nền chưa hỗ trợ, chuẩn bị VM qua quy trình cài đặt phù hợp rồi chạy preflight lại. Không đổi confinement của lab để vượt một lỗi nền.

Không có change chưa xử lý liên quan đến snap mẫu. Snapshot VM trước bài giúp quay lại đúng ảnh máy nếu cần.

### 10.3. Preflight cho tên snap

```bash
sudo -v

bash <<'CHECK'
if [ "$(id -u)" -eq 0 ]; then
    printf 'STOP: dùng tài khoản thường cho marker dữ liệu người dùng.\n' >&2
    exit 1
fi

if ! command -v snap >/dev/null ||
   ! command -v mksquashfs >/dev/null ||
   ! snap list >/dev/null; then
    printf 'STOP: chưa đủ công cụ hoặc daemon chưa phản hồi.\n' >&2
    exit 1
fi

if snap list lab-snap-revert-demo >/dev/null 2>&1; then
    printf 'STOP: tên snap mẫu đã cài từ trước.\n' >&2
    exit 1
fi

for path in \
    "$HOME/snap/lab-snap-revert-demo" \
    /var/snap/lab-snap-revert-demo \
    /snap/lab-snap-revert-demo
do
    if sudo test -e "$path" || sudo test -L "$path"; then
        printf 'STOP: có đường dẫn cũ cần giữ: %s\n' "$path" >&2
        exit 1
    fi
done

printf 'PREFLIGHT PASS\n'
CHECK
```

Chỉ tiếp tục khi có PASS. Không xóa file hoặc gỡ một snap trùng tên để vượt bước kiểm tra.

Preflight tên không thay việc xác minh nền confinement ở bước trước. Nếu kết quả nền khác VM chuẩn của bài, không suy kết quả bảo mật hoặc runtime như môi trường đã hỗ trợ đầy đủ.

### 10.4. Tạo thư mục bài và ghi nền

```bash
lab_revert_dir=$(mktemp -d "$HOME/lab-snap-revert.XXXXXX")
```

Xác nhận lệnh thành công và biến là một thư mục mới hợp lệ trong home. Giữ cùng phiên Bash để dùng các biến sau.

```bash
mkdir -p \
    "$lab_revert_dir/src-v1/meta" \
    "$lab_revert_dir/src-v1/bin" \
    "$lab_revert_dir/src-v2/meta" \
    "$lab_revert_dir/src-v2/bin" \
    "$lab_revert_dir/artifacts"

snap list --all > "$lab_revert_dir/snaps.before.txt"
snap saved > "$lab_revert_dir/snapshots.before.txt"
snap version > "$lab_revert_dir/snap-version.txt"

printf 'Thư mục bài: %s\n' "$lab_revert_dir"
```

Nếu lệnh tạo thư mục hoặc ghi nền lỗi, sửa điều kiện trước khi đi tiếp. Không dùng biến rỗng làm đường dẫn.

### 10.5. Chuẩn bị base của fixture

Fixture khai báo base core24. Kiểm tra:

```bash
snap list core24
```

Nếu đã có, dùng nguyên base đó. Nếu chưa có, trên VM được phép tải từ Store, đọc đúng listing rồi cài base:

```bash
snap info core24
sudo snap install core24 --channel=latest/stable
```

Xác nhận nguồn/publisher và trạng thái phù hợp trước cài. Không gỡ base sẵn có hoặc nâng host Ubuntu để số base khớp.

Nếu Store hoặc architecture không cung cấp base phù hợp, dừng phần fixture để chuẩn bị môi trường. Không thay bằng base tùy ý mà chưa kiểm script/runtime.

Ghi base được thêm bởi bài nếu có. Phần kết thúc không tự gỡ base vì nó có thể được các snap khác dùng.

## 11. Tạo hai bản của snap mẫu

### 11.1. Metadata của bản 1.0

```bash
cat > "$lab_revert_dir/src-v1/meta/snap.yaml" <<'YAML'
name: lab-snap-revert-demo
version: '1.0'
summary: Bounded revision data demonstration
description: |
  Local lesson fixture that writes two non-secret markers.
base: core24
architectures: [all]
confinement: strict
grade: stable
apps:
  lab-snap-revert-demo:
    command: bin/demo
YAML
```

Đây là metadata cuối dùng cho snap pack trong fixture tối giản, không phải một dự án Snapcraft hoàn chỉnh để xuất bản. Không có plugs, slots, hooks hay daemon.

### 11.2. Script của cả hai bản

```bash
cat > "$lab_revert_dir/src-v1/bin/demo" <<'SCRIPT'
#!/bin/sh
set -eu

printf 'name=%s version=%s revision=%s\n' \
    "$SNAP_NAME" "$SNAP_VERSION" "$SNAP_REVISION"

case "${1:-show}" in
    record)
        mkdir -p "$SNAP_USER_DATA" "$SNAP_USER_COMMON"

        printf 'written-by-version=%s revision=%s\n' \
            "$SNAP_VERSION" "$SNAP_REVISION" \
            > "$SNAP_USER_DATA/rev-marker.txt"

        printf 'written-by-version=%s revision=%s\n' \
            "$SNAP_VERSION" "$SNAP_REVISION" \
            > "$SNAP_USER_COMMON/common-marker.txt"

        printf 'recorded revision and common markers\n'
        ;;
    show)
        printf 'REVISION_DATA=%s\n' "$SNAP_USER_DATA"
        if [ -f "$SNAP_USER_DATA/rev-marker.txt" ]; then
            cat "$SNAP_USER_DATA/rev-marker.txt"
        else
            printf '<no revision marker>\n'
        fi

        printf 'COMMON_DATA=%s\n' "$SNAP_USER_COMMON"
        if [ -f "$SNAP_USER_COMMON/common-marker.txt" ]; then
            cat "$SNAP_USER_COMMON/common-marker.txt"
        else
            printf '<no common marker>\n'
        fi
        ;;
    *)
        printf 'usage: lab-snap-revert-demo record|show\n' >&2
        exit 2
        ;;
esac
SCRIPT

chmod 0755 "$lab_revert_dir/src-v1/bin/demo"
chmod 0644 "$lab_revert_dir/src-v1/meta/snap.yaml"

cp -- \
    "$lab_revert_dir/src-v1/bin/demo" \
    "$lab_revert_dir/src-v2/bin/demo"

sed "s/^version: '1.0'$/version: '2.0'/" \
    "$lab_revert_dir/src-v1/meta/snap.yaml" \
    > "$lab_revert_dir/src-v2/meta/snap.yaml"

chmod 0755 \
    "$lab_revert_dir/src-v1" \
    "$lab_revert_dir/src-v1/bin" \
    "$lab_revert_dir/src-v1/meta" \
    "$lab_revert_dir/src-v2" \
    "$lab_revert_dir/src-v2/bin" \
    "$lab_revert_dir/src-v2/meta" \
    "$lab_revert_dir/src-v2/bin/demo"

chmod 0644 "$lab_revert_dir/src-v2/meta/snap.yaml"
```

Script kết thúc sau từng lệnh, không tạo tải lặp, không kết nối mạng và không xử lý dữ liệu thật. record chỉ ghi đè hai marker dành riêng của ca thử, không phải thao tác dùng cho dữ liệu nghiệp vụ.

Đọc lại metadata/script trước khi cài. Hai cây chỉ cần khác version. Dùng sed ở đây chỉ xử lý tệp fixture mới tạo, không thay cấu hình hệ thống.

### 11.3. Kiểm metadata và pack

```bash
snap pack --check-skeleton "$lab_revert_dir/src-v1"
snap pack --check-skeleton "$lab_revert_dir/src-v2"
```

Nếu báo lỗi, dừng để sửa đúng fixture; không bỏ kiểm tra metadata.

```bash
snap pack "$lab_revert_dir/src-v1" \
    "$lab_revert_dir/artifacts" --filename=lab-v1.snap

snap pack "$lab_revert_dir/src-v2" \
    "$lab_revert_dir/artifacts" --filename=lab-v2.snap

ls -lh -- "$lab_revert_dir/artifacts"
sha256sum -- "$lab_revert_dir/artifacts/lab-v1.snap" \
    "$lab_revert_dir/artifacts/lab-v2.snap"
```

Pack tạo artifact, chưa cài ứng dụng và chưa tạo revision installed. Filename được đặt rõ để không phụ thuộc cách suy tên mặc định.

Không cần Snapcraft, tài khoản xuất bản hay đăng một snap lên Store để hoàn thành fixture này.

## 12. Cài bản 1.0 và ghi dữ liệu A

### 12.1. Cài local artifact đã đọc

```bash
sudo snap install --dangerous \
    "$lab_revert_dir/artifacts/lab-v1.snap"
```

--dangerous ở đây chấp nhận artifact cục bộ do chính bạn vừa tạo, chưa có assertion Store. Nó không bật devmode hoặc biến fixture thành classic.

Không dùng cờ đó cho một file tải không rõ nguồn. Phạm vi fixture dựa trên script đã đọc và VM thử nghiệm.

Sau cài:

```bash
snap list --all lab-snap-revert-demo
snap run lab-snap-revert-demo show
snap run lab-snap-revert-demo record
snap run lab-snap-revert-demo show
```

Đọc version=1.0 và revision thực mà snapd cấp. Trước record, có thể chưa có marker; sau record, cả hai marker ghi version 1.0 cùng revision đó.

Không buộc revision phải là x1 nếu môi trường thực có lịch sử khác. Nếu preflight sạch mà có dữ kiện ngoài dự tính, xác minh trước khi tiếp tục.

### 12.2. Lưu kết quả A

```bash
snap list --all lab-snap-revert-demo \
    > "$lab_revert_dir/list.v1.txt"

snap run lab-snap-revert-demo show \
    > "$lab_revert_dir/data.v1.txt"
```

Đây là quan sát sau record A. Chạy show không thay nội dung marker.

Nếu script lỗi hoặc version không phải 1.0, không cài tiếp để che lỗi. Đọc change/task và hiện trạng fixture.

## 13. Đưa bản 2.0 vào sử dụng và ghi dữ liệu B

Cài artifact thứ hai của cùng tên snap:

```bash
sudo snap install --dangerous \
    "$lab_revert_dir/artifacts/lab-v2.snap"
```

Với local artifact cùng tên, snapd xử lý thay đổi từ file mới. Không dùng snap refresh theo tên để mong Store tìm ra fixture chỉ tồn tại trên VM.

Sau khi hoàn tất:

```bash
snap list --all lab-snap-revert-demo
snap run lab-snap-revert-demo show
```

Cần thấy bản 2.0 là hiện hành và bản 1.0 được giữ ở revision khác. Nếu chỉ có một revision hoặc trạng thái không phù hợp, dừng để xác minh; không giả định revert sẽ có đích.

Dữ liệu theo revision được chuẩn bị cho lần chạy mới có thể chứa marker A trước khi script ghi B. Sau đó chủ động ghi B:

```bash
snap run lab-snap-revert-demo record
snap run lab-snap-revert-demo show

snap list --all lab-snap-revert-demo \
    > "$lab_revert_dir/list.v2.txt"

snap run lab-snap-revert-demo show \
    > "$lab_revert_dir/data.v2.txt"
```

Lúc này version hiện hành là 2.0; cả marker theo revision và marker common phải báo được ghi bởi 2.0.

Không chạy record thêm sau revert cho tới khi đã đọc đủ kết quả, vì record sẽ thay marker trong revision đang hiện hành và làm mất điều kiện đối chiếu.

## 14. Lưu dữ liệu B trước khi revert

Fixture không có daemon hoặc tiến trình chạy lâu. Khi các lệnh script đã kết thúc:

```bash
sudo snap save lab-snap-revert-demo
snap saved
```

Ghi set ID thật của snapshot vừa tạo và xác minh nó thuộc đúng snap/version/revision. Set ID khác revision ID.

Có thể kiểm tra snapshot bằng lệnh với ID đã thay:

```text
sudo snap check-snapshot SET_ID_DA_XAC_MINH
```

Đây là mẫu, không gõ nguyên tên giữ chỗ. Snapshot kiểm tra được không thay backup bên ngoài cho dữ liệu thật, và không phải artifact .snap.

Trong ca này, snapshot B giữ điểm dữ liệu trước revert để minh họa việc cần bảo vệ thay đổi mới. Bài không restore B ngay sau đó: restore sẽ là một phép thay dữ liệu khác, làm kết luận về revert bị trộn.

## 15. Revert rồi đọc trước khi ghi

### 15.1. Xác định lại đích ngay trước lệnh

```bash
snap list --all lab-snap-revert-demo
snap changes
```

Ca chuẩn có bản 2.0 hiện hành và bản 1.0 vừa dùng trước đó còn giữ. Không có cài đặt thứ ba, revert khác hoặc change chưa xử lý xen vào.

Sau khi xác nhận:

```bash
sudo snap revert lab-snap-revert-demo
```

Không thêm mode thay đổi quyền hoặc tùy chọn không chờ. Nếu lệnh lỗi, dừng đọc change/task trước khi tiếp tục.

### 15.2. Kiểm tra trạng thái và dữ liệu

```bash
snap list --all lab-snap-revert-demo
snap run lab-snap-revert-demo show
snap changes
```

Lấy đúng ID của change revert từ bảng để đọc snap tasks ID. Không chọn ID chỉ vì nó đứng ở vị trí quen thuộc trong một bản chụp khác.

Kết quả cần đối chiếu:

| Quan sát sau revert | Kỳ vọng của fixture |
| --- | --- |
| Version của chương trình chạy mới | 1.0 |
| Revision hiện hành | Revision của artifact v1 đã ghi ở A |
| Marker trong SNAP_USER_DATA | Được ghi bởi 1.0 |
| Marker trong SNAP_USER_COMMON | Vẫn được ghi bởi 2.0 |
| Artifact v2 trong list --all | Không còn hiện hành; có thể báo disabled |

Lưu nguyên kết quả:

```bash
snap list --all lab-snap-revert-demo \
    > "$lab_revert_dir/list.reverted.txt"

snap run lab-snap-revert-demo show \
    > "$lab_revert_dir/data.reverted.txt"
```

Hai marker khác version sau revert là kết quả quan trọng: payload cũ cùng dữ liệu revision cũ có thể hoạt động bên cạnh dữ liệu common mới.

### 15.3. Khi kết quả khác kỳ vọng

Không sửa trực tiếp current hoặc marker để làm bảng đúng. Kiểm tra:

- Có thực sự record dưới v1 rồi dưới v2 không?
- Lần show sau revert có chạy dưới cùng tài khoản không?
- Có vô tình record sau revert trước khi đọc không?
- Đích revert có đúng revision A không?
- Hai path in ra có đúng vùng revision và common không?
- Task revert đã Done hay còn lỗi?

Một filename giống nhau ở hai thư mục khác nhau không phải cùng một file. Ngược lại, common dùng chung không trở thành dữ liệu riêng chỉ vì nó được nhìn từ một revision khác.

Nếu có thay đổi ngoài thiết kế, ghi ca đó riêng và dựng lại trên snapshot sạch khi cần. Không dùng dữ liệu đã bị sửa để chứng minh lịch sử mà nó không còn phản ánh.

## 16. Cú pháp chọn revision rõ ràng trong công việc thật

Khi list --all có nhiều đích hợp lệ, ghi ID từ chính máy rồi dùng:

```text
sudo snap revert ten-snap --revision=ID_REVISION_DA_XAC_MINH
```

Đây là mẫu cho một quyết định cụ thể. Không bắt buộc chạy lại trên fixture vừa revert vì mục tiêu đã đạt; thêm thao tác không cần thiết có thể đổi lịch sử và dữ liệu quan sát.

Chọn revision rõ không mở quyền tải một revision bất kỳ từ Store và không bảo đảm dữ liệu mới đọc được bằng bản đó. Kiểm tra đích, dữ liệu và compatibility vẫn cần như nhau.

Với nhiều lần refresh, không chỉ nhìn số nhỏ hơn rồi suy nó là bản “tốt nhất”. Dùng lịch sử, bằng chứng hồi quy và bản đã kiểm thử.

## 17. Kết thúc fixture

Fixture chỉ tồn tại cho bài và mọi command của nó đã kết thúc:

```bash
sudo snap remove lab-snap-revert-demo

snap list lab-snap-revert-demo
snap changes
snap saved
```

Remove thông thường có thể tạo snapshot tự động theo chính sách máy. Không dùng --purge để bỏ lưu dữ liệu và không forget các snapshot có từ trước.

snap list báo không còn cài có thể trả mã khác 0, đó là kết quả dự kiến. Kiểm change remove đã hoàn tất.

Giữ các artifact, cây nguồn và ghi chép trong thư mục mới. Giữ snapshot dữ liệu để xem lại; không xóa snapshot hoặc thư mục quản trị bằng tay.

Base core24 có thể còn, kể cả nếu bài đã cài thêm. Không gỡ nếu chưa đánh giá snap khác có cần không. Muốn trở về đúng ảnh VM trước bài, dùng snapshot VM đã tạo.

Không để fixture cục bộ trở thành ứng dụng Store bằng --amend hoặc xuất bản nó. Bài không có mục tiêu đó.

## 18. Chẩn đoán revert theo bằng chứng

| Triệu chứng | Khả năng cần phân biệt | Việc kiểm tra |
| --- | --- | --- |
| Không có revision để quay lại | Chưa refresh, bản cũ đã bị dọn hoặc đích không còn | list --all và lịch sử |
| Revert chọn khác đích mong đợi | Hiểu sai “trước lần refresh gần nhất” hoặc lịch sử đã thay | Dừng, đọc đích thật, chọn rõ khi phù hợp |
| Đã revert nhưng lỗi còn | Không phải regression payload, hoặc dữ liệu chung/ngoài vẫn mới | Log, cấu hình, network, interface và dữ liệu |
| Database không mở được | Schema/version dữ liệu không tương thích | Quy trình phục hồi ứng dụng |
| Dữ liệu mới không thấy | Đang nhìn dữ liệu gắn revision cũ | Path và backup trước thay đổi |
| Dữ liệu common vẫn mới | Ngoại lệ chia sẻ giữa revision | Không gọi là revert thất bại |
| Tracking không như dự tính | Channel không tự đổi cùng artifact | info/list và chính sách channel riêng |
| Vừa refresh đích danh đã quay lại bản lỗi | Thao tác thủ công đã yêu cầu cập nhật trở lại | Timeline và change |
| Change khác đang chạy | Xung đột hoặc hệ thống đang xử lý | tasks và hiện trạng, không restart tùy tiện |
| App đang chạy còn hành vi cũ | Tiến trình/môi trường chưa được kiểm lại như kế hoạch | Lần chạy mới, service và readiness |

Với log dịch vụ, dùng công cụ Snap hoặc systemd phù hợp với dịch vụ đã xác định. Không kill theo tên rộng hoặc revert runtime nền chỉ vì ứng dụng chưa phục hồi.

Nếu một revert thất bại, task có thể cho biết bước nào lỗi; một thông báo cuối không tự diễn tả mọi tác động đã diễn ra. Ghi nguyên bằng chứng trước sửa tiếp.

## 19. Tình huống dữ liệu để lập quyết định

### 19.1. Ứng dụng chỉ đọc dữ liệu tương thích

Ca giả định: bản mới lỗi hiển thị, bản cũ đã đọc được cùng định dạng tài liệu và không có migration. Có revision cũ, backup và phép kiểm tra rõ.

Revert có thể là một biện pháp tạm hợp lý sau khi đóng ứng dụng và xác minh dữ liệu. Vẫn cần kiểm tra lại cùng tài liệu mẫu, revision và tracking sau thao tác.

### 19.2. Database common đã migration

Ca giả định độc lập: bản mới đổi schema ở SNAP_COMMON; bản cũ không hỗ trợ schema đó.

Không chỉ thực hiện revert rồi chờ service tự chạy lại. Cần đường quay dữ liệu được ứng dụng hỗ trợ hoặc phục hồi backup phù hợp, cùng quyết định về dữ liệu phát sinh sau điểm backup.

Một backup cũ có thể giúp về schema cũ nhưng làm mất thay đổi mới. Quyết định dữ liệu cần được nêu rõ, không ẩn sau từ “rollback”.

### 19.3. Lỗi mạng xảy ra cùng lúc refresh

Ca giả định độc lập: ứng dụng bản mới không kết nối được API, nhưng host cũng không tới API do DNS hoặc dịch vụ bên ngoài lỗi.

Revert chưa xử lý nguyên nhân mạng. Dùng phép kiểm tra có phạm vi để tách lỗi, tránh thay revision liên tục và tạo thêm biến trong lúc điều tra.

Ba ca không được cộng dồn thành một quy trình buộc phải restore database cho mọi ứng dụng.

## 20. Bài tập tự kiểm tra

### 20.1. Câu hỏi

1. Hai revision có cùng version hiển thị có chắc là cùng artifact không?
2. Revert mặc định có phải chọn số revision nhỏ nhất còn trên máy không?
3. --revision có tải được mọi revision lịch sử chỉ vì bạn biết ID không?
4. Dữ liệu SNAP_USER_COMMON có tự quay về cùng thời điểm payload bởi revert không?
5. Vì sao dữ liệu mới trong vùng gắn revision có thể không xuất hiện sau khi quay về?
6. Revert có tự đổi tracking về channel từng dùng cho revision cũ không?
7. Một snapshot dữ liệu có thay artifact .snap và chọn revision installed không?
8. Revert command báo thành công có đủ chứng minh database tương thích không?
9. Vì sao không nên chạy refresh đích danh snap ngay sau revert chỉ để “xem đã ổn chưa”?
10. Có nên sửa symlink current để thực hiện rollback nhanh không?
11. Fixture cục bộ của bài có chứng minh được auto-refresh Store sẽ chạy lúc nào không?
12. V2 dùng schema mới ở common; V1 không đọc được. Vì sao artifact V1 còn trên đĩa chưa đủ?

### 20.2. Gợi ý đối chiếu

1. Không. Revision có thể khác nội dung đóng gói dù version giống.
2. Không. Nó dựa vào trạng thái trước lần refresh gần nhất; cần đọc lịch sử.
3. Không. Cần đích phù hợp còn khả dụng cho cơ chế revert.
4. Không. Đây là vùng chia sẻ qua các revision, cần backup/restore riêng khi mục tiêu yêu cầu.
5. Lần chạy cũ dùng trạng thái liên quan revision cũ; phải bảo vệ thay đổi mới trước.
6. Không. Đọc tracking và xử lý chính sách channel riêng.
7. Không. Restore dữ liệu khác thao tác chọn artifact.
8. Không. Cần phép kiểm tra dữ liệu, service và nghiệp vụ.
9. Yêu cầu đích danh có thể đưa revision vừa tránh trở lại, làm mất trạng thái thử.
10. Không. Nó không thay đầy đủ trạng thái quản lý và tích hợp của snapd.
11. Không. Local fixture không mô phỏng publisher/channel của một snap Store.
12. Cần dữ liệu tương thích hoặc đường phục hồi được hỗ trợ, không chỉ payload cũ.

### 20.3. Bài tập đọc marker

Một ca thử độc lập có:

```text
A: revision 40 ghi rev-marker=A, common-marker=A.
B: refresh sang revision 42, rồi ghi rev-marker=B, common-marker=B.
Không có thao tác dữ liệu khác.
Revert về revision 40 thành công.
```

Hỏi:

- Marker nào kỳ vọng phản ánh trạng thái A?
- Marker nào vẫn có thể phản ánh B?
- Nếu common là database schema 2 còn A chỉ đọc schema 1, cần thêm quyết định nào?
- Nếu bản 40 từng từ stable nhưng hiện tracking là candidate, có được tự ghi “đã về stable” không?

Tự đối chiếu: dữ liệu gắn revision 40 phản ánh phần A được giữ; common vẫn phản ánh B theo giả định. Database cần phương án tương thích/phục hồi cùng đánh giá mất dữ liệu. Tracking phải đọc riêng, không suy từ artifact.

### 20.4. Bài tập chọn bằng chứng hoàn thành

Một quản trị viên ghi “revert xong” nhưng chỉ lưu output lệnh. Hãy bổ sung tối thiểu:

- Revision hiện hành cùng đích và thời điểm.
- Change/task đã hoàn tất.
- Tracking còn áp dụng.
- Dữ liệu/phạm vi phục hồi đã kiểm tra.
- Phép kiểm tra chức năng bằng lần chạy mới.
- Kế hoạch theo dõi và trở lại cập nhật.

Đây là các bằng chứng giúp đánh giá quyết định, không phải yêu cầu phải có một báo cáo dài cho mọi ứng dụng nhỏ.

## 21. Tiêu chí hoàn thành

Bạn hoàn thành khi biết chọn một đích revert thật, kiểm tra revision sau thao tác và giải thích được phạm vi dữ liệu.

Trong fixture, cần chứng minh v1 → v2 → v1 bằng revision/version, đồng thời marker revision về A còn common giữ B. Giữ snapshot dữ liệu B và ghi rõ nó khác revert; không restore để làm lẫn hai phép thử.

Với ứng dụng thật, kết quả đạt mục tiêu phải gồm chức năng và dữ liệu tương thích, không chỉ một dòng “reverted”. Một biện pháp tạm cần điều kiện kết thúc và đường quay lại cập nhật đã được hiểu.
