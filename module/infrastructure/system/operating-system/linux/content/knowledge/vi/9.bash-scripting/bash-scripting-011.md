# Viết script có thể chạy lại cho tác vụ quản trị

## Mục tiêu và phạm vi

Một script quản trị thường được chạy nhiều lần: lần đầu cài đặt trạng thái, lần sau kiểm tra lại, hoặc chạy lại sau khi lần trước dừng giữa chừng. Nếu mỗi lần đều nối thêm cấu hình, tạo bản sao hoặc khởi động lại dịch vụ dù không cần, việc tự động hóa có thể làm trạng thái khó kiểm soát hơn.

Bài này giúp bạn:

- Định nghĩa trạng thái đích và phạm vi script sở hữu.
- Phân biệt chạy lại theo trạng thái với chỉ che thông báo lỗi.
- Chỉ thay đổi khi nội dung hoặc thuộc tính chưa đúng.
- Tách xem trước khỏi áp dụng, kiểm tra lại trạng thái trước khi ghi.
- Dùng khóa để phối hợp các lần chạy đồng thời.
- Kiểm chứng lần thứ hai không ghi lại tệp đã đúng và lỗi được báo rõ.

Ví dụ dùng Bash trên Ubuntu. Script thực hành quản lý một tệp cấu hình giả lập dưới thư mục lab riêng, không sửa /etc, không cài gói và không restart dịch vụ thật.

## 1. “Có thể chạy lại” phải gắn với trạng thái cụ thể

Giả sử trạng thái mong muốn của một tệp cấu hình là:

~~~text
mode=lab
enabled=yes
port=8080
~~~

Tệp phải là tệp thường thuộc tài khoản đang chạy, có mode 600 và không phải liên kết. Script được phép quản lý toàn bộ nội dung tệp đó.

Nếu trạng thái hiện tại chưa đúng, script đưa nó về đích. Nếu đã đúng, chạy lại không cần thay nội dung hoặc mode.

Có thể mô tả tính idempotent trên trạng thái được quản lý:

~~~text
áp dụng(áp dụng(trạng thái)) = áp dụng(trạng thái)
~~~

Điều này không đòi hỏi mọi lần chạy phải có cùng PID, thời gian log hoặc số lần đọc đĩa. Phạm vi của ví dụ là trạng thái tệp cấu hình; thông báo lần chạy và tệp khóa là những đối tượng vận hành riêng.

### Chạy không báo lỗi chưa chứng minh trạng thái đúng

Những ví dụ sau cần được xem xét:

| Cách làm | Vấn đề khi chạy lại |
|---|---|
| Nối một dòng bằng chuyển hướng append mỗi lần | Có thể tạo dòng trùng |
| Bỏ qua mọi lỗi tạo thư mục | Có thể che đối tượng sai loại hoặc thiếu quyền |
| Ghi đè tệp dù nội dung giống nhau | Có thể thay mtime, inode và kích hoạt xử lý không cần thiết |
| Restart dịch vụ sau mọi lần chạy | Tạo tác động dù cấu hình không đổi |
| Chỉ kiểm tra “tệp tồn tại” | Tệp có thể sai nội dung hoặc quyền |

Một hành động xóa sai dữ liệu cũng có thể cho cùng trạng thái sau nhiều lần. Tính lặp lại không thay thế việc xác định tác động đúng và được phép.

## 2. Định nghĩa hợp đồng trước khi viết lệnh

Với mỗi tài nguyên, cần biết:

1. Trạng thái đích là gì?
2. Script sở hữu toàn bộ tài nguyên hay chỉ một phần?
3. Những trạng thái nào được sửa tự động?
4. Những xung đột nào phải dừng để điều tra?
5. Thành công được kiểm chứng bằng điều gì?
6. Nếu dừng giữa các bước, lần sau quan sát và tiếp tục thế nào?

Ví dụ một thư mục có thể cần tồn tại, đúng loại và có quyền xác định. Lệnh mkdir -p hỗ trợ tạo các thành phần thiếu nhưng không tự sửa mode của thư mục đã tồn tại theo mọi yêu cầu. Hành vi tùy chọn được mô tả trong [GNU mkdir manual page](https://manpages.debian.org/bookworm/coreutils/mkdir.1.en.html).

Với một tệp do người dùng còn chỉnh tay, không tự nhận quyền ghi đè toàn bộ chỉ vì script biết một dòng cần sửa. Cần cơ chế quản lý phần cấu hình, tệp bổ sung hoặc công cụ chuyên dụng phù hợp.

Lab dưới đây khai báo rõ toàn bộ app.conf do script quản lý. Đây không phải mẫu để ghi đè một tệp bất kỳ trong hệ thống.

## 3. Quan sát, so sánh rồi mới thay đổi

Một chu trình áp dụng trạng thái:

~~~text
Quan sát → xác định chênh lệch → chuẩn bị kết quả mới
         → kiểm tra → áp dụng → quan sát lại
~~~

Nếu không còn chênh lệch, kết quả là unchanged. Nếu đã sửa thành công, kết quả là changed. Nếu không kiểm tra được hoặc áp dụng thất bại, kết quả là lỗi, không tự gán unchanged.

### So sánh nội dung chính xác

GNU cmp so sánh theo byte. Với cmp -s:

| Mã | Ý nghĩa |
|---|---|
| 0 | Hai đầu vào giống nhau |
| 1 | Có khác biệt |
| 2 | Có vấn đề khi so sánh |

Tham khảo [GNU cmp manual page](https://manpages.debian.org/bookworm/diffutils/cmp.1.en.html).

Phải phân biệt khác nội dung với không đọc được. Nếu coi mọi mã khác 0 là “cần ghi đè”, một lỗi quyền hoặc I/O có thể bị biến thành quyết định thay thế dữ liệu.

Không dùng command substitution đọc toàn bộ nội dung rồi so chuỗi khi yêu cầu là giống từng byte: Bash loại các newline ở cuối command substitution, nên có thể làm hai tệp khác byte trông giống nhau.

### Thuộc tính cũng thuộc trạng thái đích

Hai tệp có cùng nội dung nhưng khác quyền chưa chắc cùng trạng thái mong muốn. Kiểm tra nội dung, loại đối tượng, quyền, chủ sở hữu và liên kết theo hợp đồng.

Script lab sửa mode khi cần, nhưng dừng nếu gặp symlink, đối tượng không phải tệp thường, chủ sở hữu không phù hợp hoặc nhiều hard link. Nó không tự thay chown hay tháo quan hệ liên kết để vượt xung đột.

## 4. Xem trước và chạy thật có vai trò khác nhau

Chế độ xem trước nên chỉ ra:

- Tài nguyên nào sẽ được tạo hoặc thay.
- Thuộc tính nào chưa đúng.
- Xung đột nào làm việc áp dụng không phù hợp.
- Phạm vi được đánh giá và những gì chưa được kiểm chứng.

Xem trước không thể bảo đảm trạng thái giữ nguyên đến lúc chạy thật. Một lần áp dụng cần lấy khóa phù hợp rồi quan sát lại, không dùng kết luận cũ như một quyền ghi không điều kiện.

Trong script bài học, plan đọc và báo chênh lệch, không tạo app.conf, tệp ứng viên hay tệp khóa. Nó không giữ khóa cho một lần chạy tương lai. Apply lấy khóa rồi kiểm tra lại trạng thái trước khi đổi.

Mã 0 của plan nghĩa là lập kế hoạch thành công, không tự nghĩa rằng tài nguyên đã đúng hoặc đã được áp dụng.

## 5. Ghi cấu hình bằng ứng viên rồi thay đường dẫn

Ghi trực tiếp bằng chuyển hướng vào tệp đích có thể làm người đọc khác thấy một tệp rỗng hoặc mới được ghi một phần nếu tiến trình dừng giữa chừng.

Một cách bố trí phù hợp cho tệp nhỏ:

1. Tạo tệp ứng viên bằng mktemp trong cùng thư mục đích.
2. Ghi đầy đủ nội dung và đặt mode theo yêu cầu.
3. Kiểm tra ứng viên theo định dạng ứng dụng.
4. Thay đường dẫn đích bằng ứng viên.
5. Kiểm tra lại trạng thái công bố.

Cùng hệ thống tệp hỗ trợ cách thay bằng rename ở tầng đường dẫn. Nó không tự là giao dịch cho mọi tài nguyên, không bảo đảm dữ liệu đã bền vững trước mất điện và không tự reload ứng dụng.

Trong GNU mv, -T yêu cầu coi đích là một tên đích thông thường, tránh tự đưa nguồn vào trong một thư mục đích theo cú pháp nhiều tình huống khác. Xem [GNU mv manual page](https://manpages.debian.org/bookworm/coreutils/mv.1.en.html).

Thay tệp cũng có thể thay inode, ảnh hưởng quan hệ hard link và metadata. Script phải xác định những thuộc tính cần đặt hoặc giữ. Lab chỉ cam kết nội dung, tài khoản sở hữu và mode trong một cây riêng, không giữ tùy biến ACL/xattr của tệp tùy ý.

Với cấu hình dịch vụ thật, dùng cơ chế kiểm tra cú pháp của dịch vụ trước công bố, rồi chỉ reload/restart khi có thay đổi được xác định và hành động đó được phép.

## 6. Chạy lại và chạy đồng thời là hai vấn đề

Hai tiến trình có thể cùng quan sát “chưa có tệp”, rồi cùng ghi. Một script chạy tốt theo thứ tự vẫn có thể không đúng khi chạy đồng thời.

Flock hỗ trợ khóa phối hợp giữa các tiến trình dùng cùng cơ chế. Script có thể mở một tệp khóa, rồi khóa file descriptor đó. Khi các descriptor liên quan được đóng, khóa được giải phóng theo cơ chế hệ thống.

Cú pháp và giới hạn, kể cả khác biệt trên một số hệ thống tệp mạng, có tại [flock manual page](https://manpages.debian.org/bookworm/util-linux/flock.1.en.html).

Những điểm cần nhớ:

- Khóa là cơ chế phối hợp, không ngăn mọi tiến trình không tuân thủ sửa dữ liệu.
- Phải dùng cùng đối tượng khóa cho cùng phạm vi quản lý.
- Quan sát để quyết định ghi phải diễn ra sau khi lấy khóa.
- Đừng tự xóa tệp khóa sau mỗi lần chạy: tiến trình khác có thể còn giữ hoặc chờ inode cũ, trong khi lần mới mở một inode khác.
- Descriptor được tiến trình con giữ có thể kéo dài tuổi thọ khóa; lab không tạo tác vụ nền.

Tệp khóa còn trên đĩa không có nghĩa hiện còn một tiến trình giữ khóa. Trạng thái khóa không được xác định chỉ từ việc tên tệp tồn tại.

## 7. Script lab: quản lý một app.conf riêng

### 7.1. Phạm vi được cam kết

Thư mục gốc do người học tạo bằng mktemp, thuộc tài khoản hiện tại và không có tiến trình khác tùy ý thay đổi cây.

Script nhận:

~~~text
ensure-demo.sh plan ROOT
ensure-demo.sh apply ROOT
~~~

Tệp app.conf dưới ROOT có toàn bộ nội dung do script quản lý. Dòng cuối có newline. Trạng thái đích là tệp thường thuộc người đang chạy, chỉ một hard link và mode 600.

Script không quản lý thư mục gốc, không gỡ dữ liệu khác và không vận hành dịch vụ thật. Tệp khóa là đối tượng riêng được giữ lại để các lần áp dụng dùng chung.

### 7.2. Tạo môi trường

Trong Bash bằng tài khoản thường:

~~~bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-rerun.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
~~~

Chỉ tiếp tục khi thành công và biến trỏ đúng thư mục mới. Nếu có lỗi hoặc biến rỗng, dừng; không thay bằng thư mục cấu hình thật.

~~~bash
mkdir -- "$lab_root/managed"
command -v flock
~~~

Apply cần có flock và hệ thống tệp hỗ trợ khóa phù hợp. Nếu công cụ không có, ghi nhận môi trường chưa đáp ứng phần chạy thật thay vì bỏ cơ chế khóa mà không đánh giá.

### 7.3. Mã script

~~~bash
cat > "$lab_root/ensure-demo.sh" <<'BASH'
#!/usr/bin/env bash
umask 077

if (( $# != 2 )); then
    printf 'Dung: ensure-demo.sh plan|apply ROOT\n' >&2
    exit 2
fi
mode=$1
case "$mode" in
    plan|apply) ;;
    *) printf 'Che do khong ho tro\n' >&2; exit 2 ;;
esac

if ! target_root="$(cd -- "$2" && pwd -P)"; then
    printf 'Khong xac dinh duoc ROOT\n' >&2
    exit 2
fi
if [[ ! -d "$target_root" || ! -O "$target_root" || ! -w "$target_root" || ! -x "$target_root" ]]; then
    printf 'ROOT phai la thu muc lab thuoc tai khoan, co quyen phu hop\n' >&2
    exit 2
fi

config_path="$target_root/app.conf"
lock_path="$target_root/.ensure-app.lock"
candidate=''

cleanup() {
    local exit_status=$?
    trap - EXIT
    if [[ -n "$candidate" ]]; then
        if [[ "$candidate" == "$target_root"/.app.conf.* ]]; then
            if ! rm -f -- "$candidate"; then
                printf 'Khong don duoc tep ung vien\n' >&2
                if (( exit_status == 0 )); then exit_status=1; fi
            fi
        else
            printf 'Tu choi don duong dan ung vien ngoai pham vi\n' >&2
            if (( exit_status == 0 )); then exit_status=1; fi
        fi
    fi
    exit "$exit_status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

desired_content() {
    printf '%s\n' 'mode=lab' 'enabled=yes' 'port=8080'
}

inspect_state() {
    local current_mode link_count compare_status
    file_exists=0
    content_change=1
    mode_change=1

    if [[ -L "$config_path" ]]; then
        printf 'Tu choi app.conf la symlink\n' >&2
        return 1
    fi
    if [[ -e "$config_path" ]]; then
        if [[ ! -f "$config_path" || ! -O "$config_path" ]]; then
            printf 'app.conf khong dung loai hoac chu so huu\n' >&2
            return 1
        fi
        file_exists=1
        if ! link_count="$(stat -c '%h' -- "$config_path")"; then
            return 1
        fi
        if [[ "$link_count" != 1 ]]; then
            printf 'Tu choi app.conf co nhieu hard link\n' >&2
            return 1
        fi
        if cmp -s -- "$config_path" <(desired_content); then
            content_change=0
        else
            compare_status=$?
            if (( compare_status != 1 )); then
                printf 'Khong so sanh duoc app.conf; status=%s\n' "$compare_status" >&2
                return 1
            fi
        fi
        if ! current_mode="$(stat -c '%a' -- "$config_path")"; then
            return 1
        fi
        if [[ "$current_mode" == 600 ]]; then
            mode_change=0
        fi
    fi
}

if [[ "$mode" == apply ]]; then
    if ! command -v flock >/dev/null 2>&1; then
        printf 'Can cong cu flock\n' >&2
        exit 1
    fi
    if [[ -L "$lock_path" ]]; then
        printf 'Tu choi lock path la symlink\n' >&2
        exit 1
    fi
    if [[ -e "$lock_path" ]]; then
        if [[ ! -f "$lock_path" || ! -O "$lock_path" ]]; then
            printf 'Lock path khong dung loai hoac chu so huu\n' >&2
            exit 1
        fi
    fi
    if ! exec 9>>"$lock_path"; then
        printf 'Khong mo duoc lock file\n' >&2
        exit 1
    fi
    if flock -n -E 75 9; then
        :
    else
        lock_status=$?
        printf 'Khong lay duoc khoa; status=%s\n' "$lock_status" >&2
        exit "$lock_status"
    fi
fi

if ! inspect_state; then
    exit 1
fi

if [[ "$mode" == plan ]]; then
    printf 'plan: file_exists=%s content_change=%s mode_change=%s\n' \
        "$file_exists" "$content_change" "$mode_change"
    exit 0
fi

changed=0
if (( content_change != 0 )); then
    if ! candidate="$(mktemp -- "$target_root/.app.conf.XXXXXX")"; then
        printf 'Khong tao duoc ung vien\n' >&2
        exit 1
    fi
    if ! desired_content > "$candidate"; then
        printf 'Khong ghi duoc ung vien\n' >&2
        exit 1
    fi
    if ! chmod 600 -- "$candidate"; then
        exit 1
    fi

    # Noi dung lab la ba dong co dinh.
    # Cau hinh that can bo kiem tra dinh dang truoc buoc cong bo.

    if ! mv -T -- "$candidate" "$config_path"; then
        printf 'Khong cong bo duoc cau hinh\n' >&2
        exit 1
    fi
    candidate=''
    changed=1
    printf 'action=write_content\n'
elif (( mode_change != 0 )); then
    if ! chmod 600 -- "$config_path"; then
        exit 1
    fi
    changed=1
    printf 'action=correct_mode\n'
fi

if ! inspect_state; then
    exit 1
fi
if (( content_change != 0 || mode_change != 0 )); then
    printf 'Kiem tra sau ap dung chua dat\n' >&2
    exit 1
fi

if (( changed != 0 )); then
    printf 'result=changed\n'
else
    printf 'result=unchanged\n'
fi
BASH
~~~

Script dùng process substitution của Bash để cấp nội dung chuẩn cho cmp. Nội dung chuẩn là ba dòng cố định, không phải mã được dựng từ dữ liệu bên ngoài.

Apply lấy khóa trước khi inspect_state quyết định ghi. Plan không mở descriptor khóa, không tạo ứng viên và không ghi tệp đích. Ở apply, tệp khóa được mở kiểu append nhưng không ghi dữ liệu vào nó; tiến trình kết thúc đóng descriptor và giải phóng khóa theo điều kiện áp dụng.

Không source script vào terminal đang dùng. Chạy bằng Bash như phần sau để exit, trap và descriptor nằm trong tiến trình riêng.

## 8. Thử chạy lần đầu và lần thứ hai

### 8.1. Kiểm tra cú pháp và xem trước

~~~bash
bash -n "$lab_root/ensure-demo.sh"
bash "$lab_root/ensure-demo.sh" plan "$lab_root/managed"
ls -lA -- "$lab_root/managed"
~~~

Chỉ chạy tiếp nếu cú pháp hợp lệ và plan không báo xung đột. Với thư mục mới, plan dự kiến:

~~~text
plan: file_exists=0 content_change=1 mode_change=1
~~~

Thư mục vẫn chưa có app.conf hoặc tệp khóa do plan tạo. Các giá trị 1 chỉ ra phần cần đạt, không cho biết nó đã được sửa.

### 8.2. Áp dụng lần đầu

~~~bash
bash "$lab_root/ensure-demo.sh" apply "$lab_root/managed"
first_status=$?
printf 'first_status=%s\n' "$first_status"
cat -- "$lab_root/managed/app.conf"
stat -c 'inode=%i mtime=%Y mode=%a' -- "$lab_root/managed/app.conf"
~~~

Mong đợi action=write_content, result=changed, mã 0 và nội dung ba dòng đúng. Mode là 600.

Lệnh cat để đọc dữ liệu mẫu. Không dùng nó để kiểm tra bí mật của một cấu hình thật trong báo cáo công khai.

### 8.3. Áp dụng lần hai

~~~bash
before_state="$(stat -c '%i:%Y:%a' -- "$lab_root/managed/app.conf")"
bash "$lab_root/ensure-demo.sh" apply "$lab_root/managed"
second_status=$?
after_state="$(stat -c '%i:%Y:%a' -- "$lab_root/managed/app.conf")"
printf 'second_status=%s\nbefore=%s\nafter=%s\n' \
    "$second_status" "$before_state" "$after_state"
~~~

Mong đợi result=unchanged, mã 0 và thông tin inode/mtime/mode của app.conf giữ nguyên. Script vẫn đọc và kiểm tra, nhưng không thực hiện lại write hoặc chmod cho trạng thái đã đúng.

Một ảnh chụp metadata đơn lẻ không phải bằng chứng đầy đủ của mọi hành vi nội bộ; kết hợp thông báo hành động, nội dung và cách script phân nhánh để đánh giá.

Tệp khóa còn tồn tại là chủ ý, không phải lỗi cleanup. Nó không thuộc nội dung app.conf và không được xóa sau mỗi lần chạy.

## 9. Thử lệch trạng thái và xung đột

### 9.1. Lệch nội dung

Trong đúng cây lab, cố ý đặt trạng thái khác:

~~~bash
printf 'mode=manual\nenabled=no\nport=9999\n' > "$lab_root/managed/app.conf"
bash "$lab_root/ensure-demo.sh" plan "$lab_root/managed"
bash "$lab_root/ensure-demo.sh" apply "$lab_root/managed"
bash "$lab_root/ensure-demo.sh" apply "$lab_root/managed"
~~~

Plan phải nhận ra chênh lệch. Apply đầu sau thay đổi đưa nội dung về trạng thái đích và báo changed. Apply tiếp theo phải báo unchanged.

Đây là thay toàn bộ một tệp đã được khai báo thuộc script trong lab. Không thực hiện mô hình này với tệp còn có phần quản lý thủ công mà chưa xác định hợp đồng phù hợp.

### 9.2. Chỉ lệch mode

~~~bash
chmod 640 -- "$lab_root/managed/app.conf"
bash "$lab_root/ensure-demo.sh" plan "$lab_root/managed"
bash "$lab_root/ensure-demo.sh" apply "$lab_root/managed"
stat -c 'inode=%i mode=%a' -- "$lab_root/managed/app.conf"
~~~

Nội dung không đổi nên chỉ sửa mode, không cần thay tệp bằng ứng viên mới. Với dữ liệu ban đầu đã đúng, plan có content_change=0 và mode_change=1.

Quyền 640 ở đây chỉ dùng trong cây lab riêng. Không nới quyền của một tệp chứa dữ liệu thật để làm bài kiểm thử.

### 9.3. Symlink phải bị từ chối theo chính sách

Tạo một cây khác để không thay cấu hình lab chính:

~~~bash
symlink_case="$(mktemp -d "$lab_root/symlink-case.XXXXXX")"
~~~

Chỉ tiếp tục khi thành công:

~~~bash
printf 'noi dung can giu\n' > "$symlink_case/original.txt"
ln -s -- original.txt "$symlink_case/app.conf"
bash "$lab_root/ensure-demo.sh" apply "$symlink_case"
link_case_status=$?
printf 'link_case_status=%s\n' "$link_case_status"
ls -l -- "$symlink_case/app.conf"
cat -- "$symlink_case/original.txt"
~~~

Mong đợi mã 1 do xung đột loại đối tượng. Script không tự sửa đích liên kết hoặc thay liên kết để ép trạng thái thành công. Nội dung original.txt phải giữ nguyên.

Một trạng thái không được chính sách chấp nhận không phải lý do tự thêm tùy chọn force hoặc chạy sudo.

### 9.4. Khóa đang được giữ

Có thể thử bằng hai terminal, trên đúng thư mục managed đã dùng. Terminal A giữ khóa một khoảng hữu hạn:

~~~bash
flock "$lab_root/managed/.ensure-app.lock" sleep 30
~~~

Trong khoảng đó, terminal B cần dùng đường dẫn tuyệt đối của managed đã ghi từ A; biến lab_root không tự tồn tại ở cửa sổ mới. Chạy apply với đúng đường dẫn đó.

Xung đột khóa theo cấu hình -E 75 được báo bằng mã 75. Script không chờ vô hạn và không ghi tệp đích khi chưa có khóa. Sau khi A kết thúc hoặc bạn ngắt đúng tác vụ giữ khóa, thử lại phải quan sát trạng thái và xử lý bình thường.

Không xóa tệp khóa để “mở khóa”. Nếu có lỗi cơ chế khóa ngoài xung đột, đọc thông báo và trạng thái cụ thể, không mặc định mọi lỗi khóa đều có cùng nguyên nhân.

## 10. Khôi phục sau lỗi giữa chừng

Một tác vụ nhiều bước không tự trở thành giao dịch chỉ vì từng bước có thể chạy lại. Ví dụ tạo cấu hình thành công nhưng reload dịch vụ thất bại sẽ để lại một trạng thái một phần.

Cần xác định:

| Tình huống | Cách thiết kế tiếp |
|---|---|
| Chưa công bố ứng viên đã lỗi | Dọn đúng ứng viên, giữ tệp cũ |
| Đã công bố nhưng bước sau lỗi | Báo trạng thái phần đã làm, quan sát lại ở lần sau |
| Dữ liệu không đọc được | Dừng với lỗi, không coi là khác nội dung để ghi đè |
| Cấu hình mới không hợp lệ | Không công bố; giữ dữ kiện kiểm tra |
| Cần backup | Chỉ tạo theo chính sách trước thay đổi thật, quản lý phiên bản và cách hoàn tác |
| Dịch vụ đã đúng cấu hình | Không tự restart lại nếu không có yêu cầu khác |

Lab chỉ quản lý một tệp và kiểm tra lại sau công bố. Cấu hình ứng dụng thật còn cần validator, metadata phù hợp, quyền cần thiết và quy trình vận hành.

Nếu một lần chạy bị ngắt sau khi đã công bố nhưng trước thông báo result, lần sau không nên chỉ dựa vào việc thiếu một dòng log. Nó phải quan sát nội dung và thuộc tính hiện tại để quyết định.

## 11. Các dấu hiệu “chạy lại” chưa đúng nghĩa

### Nối thêm khi chỉ cần bảo đảm một giá trị

Append không có điều kiện có thể thêm dòng trùng sau mỗi lượt. Chỉ kiểm tra bằng tìm chuỗi rồi append cũng cần xử lý lỗi đọc, ranh giới khóa, comment và cạnh tranh.

Với cấu hình phức tạp, dùng cơ chế cập nhật mà định dạng hỗ trợ. Không dùng một mẫu grep hoặc sed quá rộng rồi giả định đã quản lý đúng toàn bộ trạng thái.

### mkdir -p được coi là mọi thuộc tính đều đúng

Nó hỗ trợ tồn tại đường dẫn, không tự cam kết chủ sở hữu, mode, liên kết và toàn bộ điều kiện của ứng dụng. Quan sát và điều chỉnh từng thuộc tính thuộc hợp đồng.

### Bỏ lỗi để lần sau tiếp tục

Bỏ thông báo không tạo khả năng phục hồi. Mỗi bước cần kiểm tra, dữ kiện lỗi phải được báo và trạng thái phần đã làm phải có thể quan sát.

### Tạo marker “đã xong” thay cho quan sát

Một tệp marker có thể tồn tại trong khi cấu hình bị đổi hoặc dữ liệu đích bị mất. Nếu dùng marker, phải biết nó chứng nhận điều gì và còn hợp lệ không.

### Áp dụng quyền quá rộng

Chạy bằng root không sửa được một thiết kế sai phạm vi. Trước tác vụ thật, giới hạn tài nguyên, quyền và tham số. Script lab yêu cầu tài khoản thường và cây riêng, không phải công cụ quản lý tùy ý mọi đường dẫn.

## 12. Bài tập tự giải

### Câu 1 — Xác định trạng thái

Bạn muốn một thư mục tồn tại và có mode 750. Vì sao chỉ mkdir -p chưa đủ để kết luận hợp đồng đã đạt? Bạn cần quan sát những gì?

### Câu 2 — Lần chạy thứ hai

Vì sao việc luôn ghi lại cùng nội dung có thể giữ “giá trị cấu hình” nhưng vẫn gây tác động không cần thiết? Những dấu hiệu nào trong lab hỗ trợ xác nhận unchanged?

### Câu 3 — Mã so sánh

Cmp trả 2 khi script so sánh cấu hình. Có nên xử lý giống mã 1 rồi ghi đè không? Giải thích sự khác nhau.

### Câu 4 — Xem trước và thời gian

Plan lúc 10:00 báo cần sửa một tệp. Trước apply lúc 10:01, một tiến trình khác đổi tệp. Vì sao apply phải khóa và kiểm tra lại thay vì dùng nguyên kết luận cũ?

### Câu 5 — Tệp khóa

Sau khi script kết thúc, .ensure-app.lock vẫn còn. Điều đó có chứng minh đang bị khóa không? Vì sao xóa tệp khóa ở cleanup có thể phá phối hợp giữa các lần chạy?

### Câu 6 — Dừng giữa chừng

Ứng viên đã được thay thành app.conf nhưng script chưa kịp in result thì dừng. Lần sau có nên ghi lại chỉ vì không có thông báo hoàn thành không? Cần lấy trạng thái từ đâu?

### Câu 7 — Phần không thuộc quyền quản lý

Một tệp thật có dòng do script quản lý và các dòng người dùng chỉnh tay. Có thể dùng nguyên chiến lược thay toàn bộ của lab không? Cần xác định thêm điều gì?

## 13. Hướng dẫn tự đối chiếu

### Ma trận kiểm chứng lab

| Tình huống | Kết quả mong đợi |
|---|---|
| Plan khi chưa có tệp | Báo cần tạo, không tạo tệp đích/ứng viên/khóa |
| Apply lần đầu | Changed, nội dung đúng và mode 600 |
| Apply lần hai không có thay đổi ngoài | Unchanged, không ghi lại app.conf |
| Nội dung bị sửa trong lab | Plan báo lệch, apply khôi phục đích |
| Chỉ mode là 640 | Chỉ sửa mode về 600 |
| App.conf là symlink | Từ chối theo chính sách, giữ đối tượng đích của link |
| Khóa đang bị giữ | Không áp dụng; xung đột khóa theo cấu hình được báo |
| Gọi sai chế độ hoặc đối số | Mã 2 theo quy ước script |

Mã 0 của apply chỉ được báo sau kiểm tra lại nội dung và mode. Plan có mã 0 theo nghĩa lập kế hoạch thành công, kể cả khi còn chênh lệch. Đừng trộn hai ý nghĩa trong báo cáo.

### Gợi ý bài tập

**Câu 1.** Cần xem loại đối tượng, quyền và các thuộc tính thuộc yêu cầu. Thư mục đã có không được mkdir -p tự sửa mọi mode. Nếu có liên kết hoặc chủ sở hữu ngoài chính sách, cần hướng xử lý rõ thay vì bỏ lỗi.

**Câu 2.** Ghi lại có thể đổi mtime/inode, kích hoạt watcher, backup hoặc thao tác dịch vụ. Lab kết hợp result=unchanged, không có action ghi/chmod, nội dung và metadata giữ nguyên để đối chiếu.

**Câu 3.** Không. Mã 1 chỉ khác nội dung; mã 2 cho biết có vấn đề so sánh. Dừng và điều tra, không biến thiếu dữ liệu đáng tin thành quyền ghi đè.

**Câu 4.** Kế hoạch là kết luận tại một thời điểm. Khóa phối hợp và quan sát lại giảm việc quyết định dựa trên trạng thái cũ; khóa vẫn chỉ bảo vệ trước những bên dùng cùng cơ chế và trong điều kiện đã nêu.

**Câu 5.** Không. Tồn tại tên tệp và có khóa đang giữ là hai trạng thái khác nhau. Xóa rồi tạo lại có thể cho một tiến trình dùng inode mới trong khi tiến trình khác còn giữ/chờ inode cũ.

**Câu 6.** Không dựa riêng vào log. Đọc lại nội dung, loại tệp và thuộc tính so với trạng thái đích. Nếu đã đạt, không cần ghi lại; nếu bước ứng dụng còn thiếu thì xử lý theo hợp đồng rộng hơn của tác vụ đó.

**Câu 7.** Không tự nhận quyền thay toàn bộ. Cần xác định phần do script sở hữu, cách cập nhật theo định dạng, thứ tự ưu tiên, backup, validator và sự phối hợp với người hoặc công cụ khác.

Một script có thể chạy lại cần mô tả trạng thái đích, quan sát chênh lệch, chỉ thay phần thuộc quyền quản lý và kiểm tra kết quả. Lần chạy thứ hai hữu ích khi nó xác nhận trạng thái vẫn đúng mà không tạo thêm tác động ngoài yêu cầu.
