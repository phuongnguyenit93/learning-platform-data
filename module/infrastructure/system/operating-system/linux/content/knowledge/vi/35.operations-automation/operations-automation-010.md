# Thiết kế thay đổi có kiểm tra, có thể chạy lại và có phương án hoàn tác

## 1. Mục tiêu và phạm vi

Trong chương **Tự động hóa vận hành** của module **OPERATING_SYSTEM_LINUX**, một thay đổi tốt không chỉ là một chuỗi lệnh chạy hết. Người quản trị phải biết máy đang ở trạng thái nào, thay đổi chính xác điều gì, dùng bằng chứng nào để chấp nhận kết quả và quay về đâu nếu kết quả không đạt.

Sau bài này, bạn có thể:

- Viết hợp đồng cho một thay đổi: đầu vào, điều kiện trước, trạng thái đích, hậu điều kiện và giới hạn tác động.
- Phân biệt tính có thể chạy lại, tính lũy đẳng và tính nguyên tử.
- Tách kiểm tra tĩnh, áp dụng và kiểm tra hành vi thực tế.
- Chuẩn bị bản sao cùng quy trình hoàn tác trước lần ghi đầu tiên.
- Xử lý cả tình huống hoàn tác thất bại, thay vì chỉ in một thông báo thành công.

Môi trường thực hành là Ubuntu 24.04 LTS có systemd và một phiên đăng nhập người dùng bình thường. Ví dụ dùng một dịch vụ **chỉ in chuỗi cố định trong tài khoản của bạn**. Không dùng `sudo`, không đổi SSH, mạng, nhân Linux, gói APT/Snap hay dữ liệu ứng dụng. Chỉ thực hành trên máy hoặc máy ảo bạn được phép quản trị.

## 2. Bắt đầu bằng hợp đồng thay đổi

“Đổi cấu hình rồi restart” chưa đủ rõ để tự động hóa. Hãy mô tả thay đổi bằng các câu có thể kiểm chứng.

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| Định danh | Đang làm trên máy và tài khoản nào? | Máy ảo Ubuntu thử nghiệm, tài khoản đang đăng nhập |
| Phạm vi | Được phép sửa những đối tượng nào? | Một user unit tên `ops-change-lab.service` |
| Đường cơ sở | Trạng thái cũ nào được chấp nhận? | Unit đúng mẫu v1, active, đầu ra là `ready-v1` |
| Trạng thái đích | Kết quả cần đạt là gì? | Unit đúng mẫu v2, active, đầu ra là `ready-v2` |
| Điều kiện dừng | Khi nào không được ghi? | Tệp lạ, có drop-in, sai quyền hoặc baseline không khỏe |
| Tác động | Gián đoạn nào được chấp nhận? | Restart đúng dịch vụ mô phỏng này |
| Hoàn tác | Phục hồi những gì và kiểm tra ra sao? | Khôi phục unit trước thay đổi, nạp lại, restart, kiểm tra `ready-v1` |
| Bằng chứng | Dựa vào đâu xác nhận kết quả? | Nội dung tệp, trạng thái systemd, đầu ra và bản ghi kết quả |

**Đường cơ sở** không đơn thuần là “có tệp cấu hình cũ”. Nó gồm trạng thái trên đĩa, trạng thái đang chạy và bằng chứng rằng chức năng cần bảo vệ đang hoạt động. Nếu dịch vụ đã lỗi từ trước, bạn không thể quy mọi lỗi sau đó cho thay đổi mới.

Với máy chủ thật, hợp đồng còn cần cửa sổ bảo trì, người phê duyệt, thời hạn quan sát, kênh truy cập dự phòng và điều kiện dừng triển khai sang các máy khác. Quyền chạy lệnh không tự động đồng nghĩa với quyền thay mọi cấu hình trên máy.

## 3. Một quy trình thay đổi có các cổng kiểm tra

```text
Xác định phạm vi và quyền thực hiện
             |
Kiểm tra đầu vào, môi trường và baseline
             |
Tạo ứng viên -> kiểm tra tĩnh -> xem khác biệt
             |
Sao lưu và xác minh bản sao
             |
Áp dụng -> kích hoạt cấu hình -> kiểm tra hành vi
                                  |           |
                                đạt        không đạt
                                  |           |
                              chấp nhận    hoàn tác
                                              |
                                  kiểm tra trạng thái cũ
                                      |              |
                                    đạt          không đạt
                                      |              |
                              ghi nhận thất bại   dừng, giữ bằng chứng,
                              nhưng đã phục hồi   chuyển xử lý thủ công
```

Mỗi mũi tên phải có điều kiện chuyển tiếp. Không ghi cấu hình khi kiểm tra ứng viên thất bại. Không ghi “thành công” chỉ vì thao tác sao chép trả mã 0. Không tiếp tục cập nhật cả cụm khi máy đầu tiên đang ở trạng thái chưa xác định.

Một nguyên tắc quan trọng: **thất bại của thay đổi và thất bại của phục hồi là hai kết quả khác nhau**. Hệ thống điều phối cần nhìn thấy sự khác nhau đó.

## 4. Có thể chạy lại không có nghĩa là làm lại mọi hành động

### 4.1. Tính lũy đẳng

Gọi `F` là thao tác đưa máy về một trạng thái đích cố định. Tính lũy đẳng có thể mô tả:

```text
F(F(trạng thái)) = F(trạng thái)
```

Ví dụ, bảo đảm một tệp chứa đúng một cấu hình xác định có thể lũy đẳng. Lệnh dưới đây thì không:

```bash
# Mỗi lần chạy lại thêm một dòng, kể cả dòng đã tồn tại.
printf '%s\n' 'setting=value' >> config.conf
```

Mẫu thích hợp hơn là dựng toàn bộ ứng viên trong phạm vi được quản lý, so sánh với tệp hiện tại và chỉ thay thế khi cần.

Lũy đẳng về tệp chưa đủ. Một script luôn restart dịch vụ dù nội dung không đổi vẫn gây gián đoạn mỗi lần chạy. Nhánh “không đổi” nên kiểm tra sức khỏe rồi kết thúc, không tạo thêm bản sao và không restart vô ích.

Nếu cấu hình đã đúng nhưng dịch vụ không khỏe, không được trả “không cần thay đổi, thành công”. Có thể chọn:

1. Báo lỗi và dừng vì sửa lỗi runtime nằm ngoài phạm vi.
2. Khôi phục runtime theo một chính sách sửa chữa đã được cho phép riêng.

Ví dụ của bài chọn phương án 1.

### 4.2. An toàn khi thử lại sau lỗi

Một lần chạy có thể dừng sau khi ghi tệp nhưng trước khi restart, hoặc sau khi restart nhưng trước khi ghi log. Lần sau phải **đọc lại thực tế**, không đoán rằng lần trước chưa làm gì.

Tách các tác động theo loại:

| Tác động | Cách thiết kế để chạy lại an toàn |
|---|---|
| Tệp cấu hình được quản lý | Render ổn định, so sánh, thay thế khi khác |
| Reload/restart | Chỉ làm khi thay đổi yêu cầu; có kiểm tra và thời hạn |
| Tạo thư mục | Kiểm tra cả loại đối tượng, chủ sở hữu, quyền, không chỉ sự tồn tại |
| Gọi hệ thống bên ngoài | Cần định danh yêu cầu và khả năng truy vấn kết quả, không gửi lại mù quáng |
| Xóa dữ liệu hoặc chuyển đổi schema | Không suy ra khả năng đảo ngược từ tính lũy đẳng |

Không đặt thời gian hiện tại hay chuỗi ngẫu nhiên vào **nội dung đích** nếu chúng không có ý nghĩa nghiệp vụ. Làm như vậy khiến mỗi lần render đều khác. Mã lần chạy và thời gian thuộc nhật ký, không nhất thiết thuộc cấu hình.

### 4.3. Tính nguyên tử có phạm vi hẹp

Ghi ứng viên vào tệp tạm cùng hệ thống tệp rồi đổi tên giúp tránh việc người đọc thấy một tệp cấu hình mới chỉ được ghi một nửa. Không xem việc di chuyển qua hệ thống tệp khác là tương đương: `mv` có thể phải sao chép rồi xóa. Tham khảo hành vi của [GNU Coreutils: mv](https://www.gnu.org/software/coreutils/manual/coreutils.pdf).

Nhưng một lần đổi tên không biến cả chuỗi sau thành giao dịch nguyên tử:

```text
thay tệp -> nạp lại systemd -> restart -> kiểm tra chức năng
```

Máy vẫn có thể dừng giữa hai bước. Tính nguyên tử của tên tệp cũng không tự bảo đảm dữ liệu đã bền vững qua mất điện, không bao phủ nhiều tệp và không phục hồi dữ liệu ứng dụng.

## 5. Thiết kế kiểm tra đúng tầng

### 5.1. Trước khi thay đổi

Kiểm tra ít nhất:

- Máy, tài khoản, phiên bản hệ điều hành và công cụ có đúng giả định không?
- Đường dẫn có đúng đối tượng được phép sửa không? Có symlink hoặc cấu hình ghi đè không?
- Quyền, dung lượng, trạng thái dịch vụ và kết nối quản trị có đáp ứng không?
- Baseline có khỏe và có giống bản mà bạn định thay thế không?
- Một tiến trình khác có đang quản lý cùng đối tượng không?
- Có thể tạo, đọc và xác minh bản sao không?

Các lệnh chỉ đọc hỗ trợ thu thập bối cảnh, không tự chứng minh rằng thay đổi được phép:

```bash
cat /etc/os-release
id
hostname
df -h "$HOME"
systemctl --version
```

### 5.2. Kiểm tra tĩnh khác kiểm tra hành vi

Với unit systemd, `systemd-analyze verify` có thể phát hiện chỉ thị không hợp lệ, phụ thuộc thiếu và executable không tìm thấy. Trong systemd 255, cần chú ý chính sách mã thoát khi có cảnh báo. Ví dụ dùng `--recursive-errors=yes` để cảnh báo của unit hoặc phụ thuộc làm kiểm tra thất bại. Kiểm tra này **không chạy chức năng của ứng dụng**. Xem [systemd-analyze 255](https://www.freedesktop.org/software/systemd/man/255/systemd-analyze.html).

Sau áp dụng, kiểm tra thêm kết quả quan sát được. Với một dịch vụ HTTP, đó có thể là một yêu cầu kiểm tra chỉ đọc từ đúng mạng khách hàng, có timeout và giá trị phản hồi xác định. Kiểm tra PID hoặc trạng thái active chỉ là một phần.

`daemon-reload` yêu cầu systemd đọc lại định nghĩa unit; nó không đồng nghĩa ứng dụng đã nạp lại cấu hình. `reload` và `restart` là các thao tác khác nhau. Dùng `show` cho thuộc tính mà script cần đọc, thay vì phân tích bảng `status` dành cho người xem. Xem [systemctl 255](https://www.freedesktop.org/software/systemd/man/255/systemctl.html).

### 5.3. Mã thoát phải được diễn giải theo từng công cụ

Không phải mọi mã khác 0 đều là sự cố giống nhau. Với GNU `cmp`:

- `0`: nội dung giống nhau.
- `1`: nội dung khác nhau.
- `2`: có lỗi khi so sánh.

Vì vậy, “so sánh không thành công thì cứ ghi đè” có thể biến lỗi đọc tệp thành quyết định thay đổi. Xem [GNU Diffutils: Invoking cmp](https://www.gnu.org/s/diffutils/manual/diffutils.pdf#page=65).

`set -e` cũng không phải cơ chế giao dịch hay bộ xử lý lỗi toàn diện; nó có ngoại lệ theo ngữ cảnh lệnh. `pipefail` giúp phản ánh lỗi trong pipeline, nhưng vẫn cần nhánh kiểm tra rõ ràng tại ranh giới áp dụng và hoàn tác. Xem [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.pdf), mục The Set Builtin và Pipelines.

## 6. Chuẩn bị hoàn tác trước khi áp dụng

Một kế hoạch hoàn tác có thể thực hiện cần trả lời:

1. **Bản nào?** Bản ngay trước lần thay đổi này, không phải một tệp `.bak` đã bị ghi đè qua nhiều lần.
2. **Phục hồi gì?** Nội dung, quyền, chủ sở hữu, trạng thái dịch vụ, dữ liệu hay trạng thái boot.
3. **Kích hoạt thế nào?** Chép lại tệp mà không reload/restart phù hợp có thể chưa phục hồi runtime.
4. **Khi nào thực hiện?** Điều kiện lỗi, thời hạn kiểm tra và thời điểm phải dừng chờ.
5. **Xác nhận bằng gì?** Kiểm tra lại chức năng cũ, không chỉ mã thoát của lệnh phục hồi.
6. **Nếu không phục hồi được?** Giữ bằng chứng, không triển khai tiếp, dùng kênh truy cập dự phòng và người chịu trách nhiệm xử lý.

Bản sao trên cùng máy hữu ích cho lỗi cấu hình nhưng không thay thế bản sao lưu bảo vệ trước hỏng đĩa. Với tệp có ACL, extended attributes hoặc nhãn bảo mật, cần cách sao lưu/phục hồi đúng các metadata đó và kiểm chứng chúng.

Không lấy cơ chế hoàn tác một tệp áp dụng cho mọi thay đổi trong module Linux:

| Loại thay đổi | Điểm cần thiết kế riêng |
|---|---|
| APT | Phiên bản cũ và phụ thuộc có còn lấy được không? Script bảo trì gói hoặc dữ liệu đã đổi chưa? |
| Snap | Mã ứng dụng, dữ liệu và phiên bản có tương thích sau phục hồi không? |
| Netplan | Phải giữ đường truy cập dự phòng, kiểm tra route/DNS và xác minh kết quả rollback thực tế |
| Nhân Linux | Cần phương án boot về nhân đã biết tốt và truy cập console |
| Nâng cấp LTS | Không coi hạ gói hàng loạt là kế hoạch quay lui đầy đủ; cần phục hồi hệ thống và dữ liệu đã diễn tập |

Netplan có `try` với cơ chế yêu cầu xác nhận và hoàn tác theo thời hạn. Tài liệu vẫn yêu cầu xác minh cấu hình đã thật sự được phục hồi khi hết hạn hoặc hủy thao tác. Không thay đổi mạng từ xa chỉ với giả định “hết giờ chắc chắn SSH sẽ quay lại”. Xem [Ubuntu: netplan-try](https://manpages.ubuntu.com/manpages/noble/man8/netplan-try.8.html).

## 7. Ví dụ xuyên suốt: cập nhật một user service từ v1 sang v2

### 7.1. Kết quả cần đạt

Dịch vụ mô phỏng ghi đúng `ready-v1` hoặc `ready-v2` vào:

```text
~/.local/state/ops-change-lab/result
```

Thay đổi chỉ cập nhật:

```text
~/.config/systemd/user/ops-change-lab.service
```

Không enable dịch vụ, không cấu hình chạy khi boot, không dùng tài khoản root. Unit là `Type=oneshot` với `RemainAfterExit=yes`, nên trạng thái `active (exited)` là bình thường, không có daemon chạy nền liên tục. Đây là lý do hậu kiểm còn phải so sánh tệp đầu ra. Các ngữ nghĩa này được mô tả trong [systemd.service 255](https://www.freedesktop.org/software/systemd/man/255/systemd.service.html).

Dùng `StandardOutput=truncate:` để đầu ra mỗi lần chạy thay thế kết quả cũ. Mẫu này chỉ có một lệnh `ExecStart`, không có các lệnh đồng thời cùng ghi tệp. Xem giới hạn của tùy chọn trong [systemd.exec 255](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html).

**Giả định của lab:** HOME nằm trên hệ thống tệp cục bộ thông thường, các thư mục lab do một tài khoản tin cậy quản lý, không có tiến trình bên ngoài sửa chúng. Không áp dụng nguyên xi cho thư mục dùng chung, NFS hoặc môi trường nhiều người cùng ghi.

### 7.2. Tạo baseline v1 một lần

Đăng nhập trực tiếp bằng tài khoản thực hành, không dùng `sudo systemctl --user`. Kiểm tra user manager:

```bash
systemctl --user show-environment >/dev/null
systemctl --user cat ops-change-lab.service
```

Chỉ tiếp tục nếu user manager truy cập được và lệnh thứ hai cho biết không tìm thấy unit. Nếu đã có unit hoặc không kết nối được bus, dừng và giải quyết môi trường; không ghi đè một dịch vụ có sẵn.

Chạy khối sau để tạo baseline. Khối này dừng nếu tệp đích đã tồn tại hoặc là symlink:

```bash
bash <<'SETUP'
set -euo pipefail
umask 077
test "$(id -u)" -ne 0
systemctl --user show-environment >/dev/null

units="$HOME/.config/systemd/user"
state="$HOME/.local/state/ops-change-lab"
target="$units/ops-change-lab.service"

mkdir -p -- "$units" "$state"
test ! -e "$target"
test ! -L "$target"
test ! -e "$state/result"
test ! -L "$state/result"
chmod 0700 "$state"

(
  set -o noclobber
  cat > "$target" <<'UNIT'
[Unit]
Description=Operations change lab

[Service]
Type=oneshot
RemainAfterExit=yes
TimeoutStartSec=5s
ExecStart=/usr/bin/printf ready-v1
StandardOutput=truncate:%h/.local/state/ops-change-lab/result
StandardError=journal
UNIT
)
chmod 0644 "$target"
systemd-analyze --user --recursive-errors=yes verify "$target"
systemctl --user daemon-reload
systemctl --user start ops-change-lab.service
systemctl --user is-active --quiet ops-change-lab.service
printf '%s' ready-v1 | cmp -s - "$state/result"
printf '%s\n' 'BASELINE_OK'
SETUP
```

Đầu ra của `printf` trong dịch vụ cố ý không có ký tự xuống dòng, nên phép so sánh kiểm tra đúng từng byte. Nếu setup dừng giữa chừng, không chạy lại để ghi đè; kiểm tra tệp và trạng thái hiện tại trước. Việc tạo lab ban đầu là bước riêng, không phải một phần của giao dịch v1 sang v2.

### 7.3. Script thay đổi có chế độ xem trước và hoàn tác

Lưu đoạn dưới thành `change-v2.sh` trong thư mục làm việc của bạn. Không đặt nó trong thư mục unit. Mã chỉ chấp nhận hai mẫu unit do lab tạo; mọi nội dung khác bị xem là thay đổi ngoài dự kiến.

```bash
#!/usr/bin/env bash
set -u -o pipefail
PATH=/usr/bin:/bin
export PATH
umask 077

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
mode="${1:---plan}"
[[ $# -le 1 ]] || die "Chi nhan mot doi so"
case "$mode" in
  --plan|--apply) ;;
  *) die "Dung: bash change-v2.sh [--plan|--apply]" ;;
esac
[[ $EUID -ne 0 ]] || die "Chay bang tai khoan lab, khong dung sudo"

unit=ops-change-lab.service
units="$HOME/.config/systemd/user"
state="$HOME/.local/state/ops-change-lab"
target="$units/$unit"
result="$state/result"

for cmd in systemctl systemd-analyze flock mktemp cmp diff cp mv stat; do
  command -v "$cmd" >/dev/null || die "Thieu cong cu: $cmd"
done
[[ -d "$units" && ! -L "$units" ]] || die "Thu muc unit khong hop le"
[[ -d "$state" && ! -L "$state" ]] || die "Chua tao baseline"
[[ -f "$target" && ! -L "$target" ]] || die "Dich khong phai tep lab"
[[ -f "$result" && ! -L "$result" ]] || die "Dau ra baseline khong hop le"
meta=$(stat -c '%u:%a' -- "$target") || die "Khong doc duoc metadata"
[[ "$meta" == "$EUID:644" ]] || die "Sai chu so huu hoac quyen unit"

exec 9>"$state/change.lock" || die "Khong mo duoc khoa"
flock -n 9 || die "Mot lan chay khac dang giu khoa"

work=$(mktemp -d "$units/.ops-change-lab.XXXXXX") || die "Khong tao duoc staging"
pending=0
run=""

cleanup() {
  rc=$?
  if (( pending )); then
    printf 'UNRESOLVED: kiem tra thu cong; backup=%s\n' "$run" >&2
  fi
  rm -f -- "$work/before.service" "$work/$unit" "$work/desired.ref" \
    "$work/expected-v1" "$work/expected-v2" "$work/restore.service" \
    || printf 'WARN: khong don het staging\n' >&2
  rmdir -- "$work" || printf 'WARN: con staging tai %s\n' "$work" >&2
  return "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

render() {
  cat <<UNIT
[Unit]
Description=Operations change lab

[Service]
Type=oneshot
RemainAfterExit=yes
TimeoutStartSec=5s
ExecStart=/usr/bin/printf ready-$1
StandardOutput=truncate:%h/.local/state/ops-change-lab/result
StandardError=journal
UNIT
}
health() {
  systemctl --user is-active --quiet "$unit" &&
    cmp -s -- "$1" "$result"
}

render v1 > "$work/before.service" || die "Khong render duoc v1"
render v2 > "$work/$unit" || die "Khong render duoc v2"
chmod 0644 "$work/$unit" || die "Khong dat duoc quyen"
cp -- "$work/$unit" "$work/desired.ref" || die "Khong luu duoc mau dich"
printf '%s' ready-v1 > "$work/expected-v1" || die "Loi ghi staging"
printf '%s' ready-v2 > "$work/expected-v2" || die "Loi ghi staging"

systemd-analyze --user --recursive-errors=yes verify "$work/$unit" \
  || die "Ung vien khong dat kiem tra tinh"
fragment=$(systemctl --user show "$unit" -p FragmentPath --value) \
  || die "Khong doc duoc unit dang nap"
drops=$(systemctl --user show "$unit" -p DropInPaths --value) \
  || die "Khong doc duoc drop-in"
[[ "$fragment" == "$target" && -z "$drops" ]] \
  || die "Unit dang nap tu noi khac hoac co drop-in"

if cmp -s -- "$target" "$work/desired.ref"; then
  health "$work/expected-v2" || die "Tep la v2 nhung runtime khong khoe"
  printf '%s\n' 'NO_CHANGE'
  exit 0
else
  rc=$?
  [[ $rc -eq 1 ]] || die "Loi doc khi so sanh"
fi

cmp -s -- "$target" "$work/before.service" \
  || die "Baseline khong dung mau v1; khong ghi de"
health "$work/expected-v1" || die "Baseline v1 khong khoe"

if [[ "$mode" == --plan ]]; then
  if diff -u -- "$target" "$work/desired.ref"; then
    :
  else
    rc=$?
    [[ $rc -eq 1 ]] || die "Loi tao diff"
  fi
  printf '%s\n' 'PLAN_OK: se doi v1 thanh v2 va restart dung unit lab'
  exit 0
fi

run=$(mktemp -d "$state/backup.XXXXXX") || die "Khong tao duoc backup"
cp -p -- "$target" "$run/before.service" || die "Khong sao luu duoc"
cmp -s -- "$target" "$run/before.service" || die "Backup khong khop"
printf '%s\n' PREPARED > "$run/status" || die "Khong ghi duoc checkpoint"
printf 'BACKUP=%s\n' "$run"

# Tu day trang thai co the da thay doi, ke ca khi bi ngat giua chung.
pending=1
if mv -T -- "$work/$unit" "$target" &&
   systemctl --user daemon-reload &&
   systemctl --user restart "$unit" &&
   health "$work/expected-v2"; then
  printf '%s\n' APPLIED > "$run/status" || die "Khong ghi duoc ket qua"
  pending=0
  printf 'APPLIED: backup=%s\n' "$run"
  exit 0
fi

printf '%s\n' 'APPLY_FAILED: bat dau hoan tac' >&2

# Khong ghi de neu da co noi dung khac ngoai hai phien ban du kien.
if [[ ! -f "$target" || -L "$target" ]]; then
  printf '%s\n' 'ROLLBACK_REFUSED: loai tep dich da thay doi' >&2
  exit 2
fi
if ! cmp -s -- "$target" "$work/desired.ref" &&
   ! cmp -s -- "$target" "$run/before.service"; then
  printf '%s\n' 'ROLLBACK_REFUSED: noi dung dich ngoai du kien' >&2
  exit 2
fi

if cp -p -- "$run/before.service" "$work/restore.service" &&
   mv -T -- "$work/restore.service" "$target" &&
   systemctl --user daemon-reload &&
   systemctl --user restart "$unit" &&
   health "$work/expected-v1"; then
  printf '%s\n' ROLLED_BACK > "$run/status" || die "Loi ghi ket qua phuc hoi"
  pending=0
  printf 'ROLLBACK_OK: thay doi that bai, da phuc hoi v1; backup=%s\n' "$run" >&2
  exit 1
fi

printf 'ROLLBACK_FAILED: dung tu dong hoa, backup=%s\n' "$run" >&2
exit 2
```

Những lựa chọn có chủ ý:

- `--plan` không thay unit hay restart. Nó vẫn tạo khóa và tệp staging tạm thời, nên không phải chế độ “tuyệt đối không ghi gì”.
- Thư mục staging nằm ngay trong thư mục unit, để lần đổi tên không phải đi qua hệ thống tệp khác.
- Bản sao dùng thư mục riêng cho mỗi lần thay đổi. Nhánh `NO_CHANGE` không ghi đè bản sao cũ.
- Khóa được giữ qua file descriptor 9 trong suốt lần chạy. Đây là khóa phối hợp; không ngăn một trình soạn thảo hoặc script khác bỏ qua khóa. Không xóa tệp khóa khi còn lần chạy khác. Xem [tài liệu flock của util-linux](https://github.com/util-linux/util-linux/blob/master/sys-utils/flock.1.adoc).
- Script không dùng `eval`, không `source` nội dung cấu hình và không suy ra thành công từ một chuỗi thông báo.
- Các lệnh quyết định nằm trong nhánh kiểm tra rõ ràng. Không dựa riêng vào `set -e`.
- Khi nhận tín hiệu, script ghi cảnh báo nếu thay đổi chưa chốt. Nó **không hứa tự phục hồi khi bị kill, mất phiên hoặc mất điện**. Bản sao và checkpoint được giữ lại; trap không xử lý được mọi kiểu kết thúc tiến trình.
- `cp -p` trong lab bảo toàn metadata cơ bản của tệp thông thường. Mẫu không tuyên bố xử lý đầy đủ ACL, nhãn bảo mật hoặc cấu hình nhiều tệp của môi trường sản xuất.

### 7.4. Chạy và đọc kết quả

Kiểm tra cú pháp shell, xem kế hoạch, rồi mới áp dụng:

```bash
bash -n change-v2.sh
bash change-v2.sh --plan
bash change-v2.sh --apply
bash change-v2.sh --apply
```

Kết quả mong đợi:

1. Lần xem trước hiển thị khác biệt `ready-v1` thành `ready-v2`, rồi `PLAN_OK`.
2. Lần áp dụng đầu tạo backup, cập nhật unit và ghi `APPLIED`.
3. Lần áp dụng thứ hai ghi `NO_CHANGE`, không restart và không tạo thêm backup.

Tự kiểm chứng:

```bash
systemctl --user show ops-change-lab.service \
  -p ActiveState -p SubState -p ExecStart -p FragmentPath -p DropInPaths
cat "$HOME/.local/state/ops-change-lab/result"
printf '\n'
journalctl --user -u ops-change-lab.service -n 30 --no-pager
```

Đầu ra là `ready-v2`; trạng thái dự kiến là `active/exited`. stdout của dịch vụ đi vào tệp kết quả, không phải journal; journal hữu ích để xem vòng đời và lỗi của unit.

| Kết quả của script | Mã thoát | Ý nghĩa vận hành |
|---|---:|---|
| `PLAN_OK` | 0 | Kiểm tra và xem trước đạt; chưa áp dụng |
| `NO_CHANGE` | 0 | Cấu hình đích và đầu ra đều đúng |
| `APPLIED` | 0 | Đã áp dụng và đạt hậu kiểm |
| Lỗi trước áp dụng | 1 | Chưa bắt đầu thay unit; cần đọc thông báo |
| `ROLLBACK_OK` | 1 | Yêu cầu đổi sang v2 thất bại, nhưng đã phục hồi baseline v1 |
| `ROLLBACK_FAILED`, `ROLLBACK_REFUSED` | 2 | Không xác nhận được phục hồi; cần can thiệp |
| Tín hiệu hoặc lỗi ghi checkpoint | Khác 0 | Xem cảnh báo và trạng thái thực tế, không suy diễn chỉ từ mã thoát |

Không chuyển `ROLLBACK_OK` thành thành công của thay đổi chỉ vì dịch vụ cũ đã hoạt động lại.

### 7.5. Kiểm tra đường lỗi trước khi tin vào tự động hóa

Thử từng ca độc lập trên snapshot hoặc baseline v1 riêng:

| Ca thử | Cách tạo tình huống trong lab | Kết quả cần thấy |
|---|---|---|
| Chạy lại sau thành công | Chạy `--apply` lần hai | `NO_CHANGE`, không restart |
| Baseline không khỏe | Stop đúng unit lab trước lần áp dụng | Dừng trước khi thay tệp |
| Nội dung ngoài phạm vi | Thêm một comment vào unit v1 | Dừng vì không khớp mẫu v1 |
| Khóa đang được giữ | Giữ cùng khóa ở terminal khác | Lần mới thoát, không áp dụng |
| Hậu kiểm cố ý thất bại | Trong bản sao script, thay riêng `health "$work/expected-v2"` ở chuỗi `if mv ...` bằng `false` | `ROLLBACK_OK`, mã 1, đầu ra trở lại `ready-v1` |

Ca cuối cố ý tạo lỗi của tiêu chí kiểm tra, không cần làm hỏng mạng hay hệ thống. Không sửa hàm `health` chung hoặc nhánh hậu kiểm v1, vì như vậy bạn làm hỏng luôn khả năng xác nhận hoàn tác.

Một phép thử rollback chỉ đạt khi bạn nhìn thấy cả **unit cũ**, **runtime cũ** và **đầu ra cũ**. Tệp backup tồn tại chưa phải là phép thử phục hồi.

### 7.6. Nếu lần chạy bị ngắt giữa chừng

Đừng chạy lặp vô hạn. Giữ nguyên thư mục `backup.XXXXXX` mà script đã in, đọc `status`, nội dung unit hiện tại và kết quả thực tế. `PREPARED` chỉ nói bản sao đã sẵn sàng; không chứng minh rằng unit hiện tại vẫn là v1.

Nếu cần phục hồi thủ công trong lab:

1. Dừng các lần tự động hóa khác và giữ cùng khóa `change.lock` trong suốt thao tác.
2. Xác minh đã chọn đúng backup của lần thay đổi cần phục hồi, không chọn “thư mục mới nhất” một cách mù quáng.
3. Kiểm tra `before.service` là mẫu v1 và dùng `systemd-analyze --user --recursive-errors=yes verify` để kiểm tra bản đó.
4. Sao chép bản đó vào một tệp staging cùng hệ thống tệp với unit đích, bảo toàn quyền, rồi đổi tên vào đúng đích. Không chép đè khi có nội dung khác do một thay đổi mới tạo ra.
5. Chạy `systemctl --user daemon-reload`, rồi `systemctl --user restart ops-change-lab.service`.
6. Kiểm tra `active`, đầu ra đúng từng byte là `ready-v1` và ghi nhận kết quả phục hồi.

Nếu bước nào thất bại, giữ nguyên bằng chứng và xử lý nguyên nhân. Không xóa backup để “dọn sạch lỗi”.

Khi học xong, có thể stop và gỡ **đúng unit lab do bạn tạo**:

```bash
systemctl --user stop ops-change-lab.service
rm -- "$HOME/.config/systemd/user/ops-change-lab.service"
systemctl --user daemon-reload
```

Tệp kết quả, khóa và backup vẫn được giữ để đối chiếu. Chỉ xóa chúng khi đã xác nhận không còn lần chạy nào hoạt động và không cần chứng cứ nữa.

## 8. Từ một máy thử nghiệm đến vận hành thực tế

Mẫu lab cố ý chỉ quản lý một unit và một tác động có thể tái tạo. Khi chuyển sang máy trạm hoặc máy chủ Ubuntu thật:

- Dùng nguồn cấu hình chuẩn có kiểm soát phiên bản; kiểm tra khác biệt trước khi triển khai.
- Giữ quyền tối thiểu, đường dẫn cố định và danh sách đối tượng được phép thay đổi. Không chuyển cả script sang root mà bỏ qua việc rà soát.
- Kiểm tra cấu hình hiệu lực, kể cả drop-in, tệp include và dữ liệu runtime. Không chỉ kiểm tra một tệp nhìn thấy trong repository.
- Đặt thời hạn cho khởi động, kiểm tra sức khỏe và chờ phụ thuộc. Không dùng retry vô hạn để che lỗi.
- Thử trên một máy đại diện trước, quan sát theo tiêu chí đã định rồi mới tăng phạm vi.
- Dừng triển khai khi hậu kiểm hoặc rollback không đạt; không để hàng chục máy tự lặp cùng một lỗi.
- Giới hạn nhật ký, diff và backup theo độ nhạy cảm. Không in mật khẩu, token hay toàn bộ môi trường vào log.
- Với dữ liệu ghi liên tục, xác định điểm nhất quán và mất dữ liệu cho phép. Khôi phục cấu hình không xóa được tác động dữ liệu đã phát sinh.

Công cụ quản lý cấu hình có thể hỗ trợ lũy đẳng và báo thay đổi, nhưng không tự biết thế nào là chức năng đúng của hệ thống bạn vận hành. Tiêu chí chấp nhận và quy trình phục hồi vẫn là trách nhiệm thiết kế.

## 9. Checklist trước khi chấp nhận một thay đổi

- [ ] Đã xác nhận đúng máy, tài khoản, quyền và phạm vi.
- [ ] Baseline khỏe, được ghi nhận và không có thay đổi ngoài dự kiến.
- [ ] Ứng viên được dựng riêng, kiểm tra tĩnh và xem khác biệt.
- [ ] Nhánh không thay đổi vẫn kiểm tra điều kiện cần bảo đảm.
- [ ] Chạy lại không thêm dòng trùng, không restart vô ích, không ghi đè backup tốt.
- [ ] Có cơ chế phối hợp ghi và kiểm tra xung đột.
- [ ] Bản sao được tạo, kiểm chứng trước lần ghi có tác động.
- [ ] Phân biệt ghi tệp, kích hoạt cấu hình và kiểm tra hành vi.
- [ ] Có thời hạn và điều kiện dừng cho các bước có thể chờ.
- [ ] Rollback phục hồi cả cấu hình lẫn runtime, có hậu kiểm riêng.
- [ ] Đã thử một đường lỗi thật trong môi trường thực hành.
- [ ] Nhật ký phân biệt áp dụng thành công, đã hoàn tác và chưa phục hồi.
- [ ] Không coi một script một tệp là giao dịch toàn hệ thống.

**Điểm cốt lõi:** tự động hóa vận hành đáng tin là tự động hóa cả quyết định dừng, xác minh và phục hồi, không chỉ tự động hóa thao tác thay đổi.
