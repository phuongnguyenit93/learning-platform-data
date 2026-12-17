# Trap, tín hiệu và dọn dẹp tệp tạm bằng mktemp

## Mục tiêu và phạm vi

Script Bash có thể tạo tệp trung gian rồi kết thúc theo nhiều đường: hoàn thành, gặp lỗi, người dùng nhấn Ctrl+C hoặc một tiến trình gửi yêu cầu dừng. Nếu chỉ đặt lệnh xóa ở cuối script, các đường thoát sớm có thể bỏ qua nó. Trap giúp gắn xử lý vào sự kiện phù hợp, còn mktemp giúp tạo đối tượng tạm mà không tự đoán tên dễ trùng.

Sau bài học, bạn có thể:

- Phân biệt EXIT của Bash với tín hiệu như INT và TERM.
- Đăng ký, xem và đặt lại trap, hiểu thời điểm mở rộng biến trong handler.
- Tạo tệp hoặc thư mục tạm bằng mktemp và kiểm tra thất bại.
- Giữ mã kết thúc của tác vụ khi thực hiện cleanup.
- Dọn trong phạm vi tài nguyên do script tạo, báo được trường hợp dọn không hết.
- Thử đường thành công, lỗi, Ctrl+C và TERM trên một script lab hữu hạn.

Bài dùng Bash và công cụ GNU trên Ubuntu. Phần thực hành chạy bằng tài khoản thường, trong cây lab riêng; không gửi tín hiệu tới dịch vụ hệ thống và không xóa đệ quy thư mục có dữ liệu thật.

## 1. Tệp tạm là một tài nguyên có vòng đời

Một tác vụ thường có ba giai đoạn:

~~~text
Tạo tài nguyên tạm → làm việc → giải phóng khi kết thúc
~~~

Ví dụ, một script cần tệp trung gian để tạo báo cáo. Tệp đó chỉ cần sống trong một lần chạy. Nếu báo cáo cuối đã được công bố ở đích hợp lệ, cleanup không nên xóa báo cáo cuối cùng cùng với dữ liệu trung gian.

Các câu hỏi cần trả lời:

| Câu hỏi | Lý do |
|---|---|
| Tài nguyên nào do lần chạy này tạo? | Tránh dọn nhầm tệp có từ trước |
| Đường dẫn được giữ ở đâu? | Cleanup cần biết chính xác đối tượng |
| Nếu tạo thất bại thì sao? | Không tiếp tục với biến rỗng hoặc tên giả định |
| Đường thoát nào cần dọn? | Hoàn thành, lỗi, yêu cầu ngắt |
| Dọn thất bại có được báo không? | Không báo thành công toàn bộ khi còn tài nguyên cần xử lý |
| Có trường hợp không thể chạy cleanup? | Không dựa hoàn toàn vào handler trong tiến trình |

Việc ghi một lệnh xóa ở dòng cuối chỉ xử lý đường đi tới dòng đó. Exit ở giữa script hoặc ngắt theo cách khác có thể không tới cuối thân chương trình.

## 2. Tín hiệu và sự kiện EXIT

Tín hiệu là cơ chế thông báo cho tiến trình. Hành động phụ thuộc loại tín hiệu, trạng thái tiến trình và handler được cài.

| Tên | Ý nghĩa thường gặp | Liên hệ với bài |
|---|---|---|
| INT, thường là SIGINT | Yêu cầu ngắt, thường từ Ctrl+C ở terminal | Script lab chọn thoát với mã 130 |
| TERM, thường là SIGTERM | Yêu cầu kết thúc có thể xử lý | Script lab chọn thoát với mã 143 |
| KILL, SIGKILL | Kết thúc bắt buộc | Không thể bắt hoặc bỏ qua bằng trap |
| STOP, SIGSTOP | Dừng tiến trình | Không thể bắt hoặc bỏ qua bằng trap |
| EXIT | Sự kiện của Bash khi shell thoát theo đường có thực thi handler | Không phải tín hiệu kernel được gửi bằng kill |

Tổng quan khả năng xử lý tín hiệu có tại [Linux signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html).

Ctrl+C thường gửi INT tới nhóm tiến trình foreground của terminal, không chỉ một PID tùy ý. Một lệnh kill nhắm tới PID dương cụ thể chỉ yêu cầu gửi tín hiệu theo đích đó. Không thay bằng PID 0, PID âm hoặc một mẫu tên khi bạn chỉ định thử script lab.

### Mã kết thúc và lý do dừng

Bash thường biểu diễn việc một lệnh kết thúc do tín hiệu N bằng mã 128+N. Trong script bài học, handler chủ động dùng exit 130 và exit 143 để giữ quy ước dễ nhận diện cho INT và TERM trên Linux.

Đây là mã mà script chọn khi xử lý tín hiệu. Nó không có nghĩa mọi lần thấy mã 143 đều chứng minh cùng một cách kết thúc ở tầng kernel; một chương trình cũng có thể tự exit với giá trị đó.

### Những giới hạn cần hiểu

Trap không thể dọn khi tiến trình bị KILL, máy mất điện hoặc môi trường không còn cho phép shell thực thi. Nếu Bash chưa đọc tới lệnh đăng ký trap, handler đó cũng chưa có hiệu lực.

Không xem EXIT là bảo đảm cleanup chạy cho mọi cách tiến trình biến mất. Bài cài handler riêng cho INT và TERM, cho chúng đi qua một đường exit có chủ đích.

## 3. Cú pháp trap và thời điểm chạy

Dạng cơ bản:

~~~bash
trap 'cac_lenh_xu_ly' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
~~~

Nội dung trong nháy đơn là mã được thực thi khi sự kiện tương ứng được xử lý. Với một cleanup dài hơn, có thể đăng ký tên hàm:

~~~bash
cleanup() {
    printf 'Dang don dep\n' >&2
}
trap cleanup EXIT
~~~

Hàm phải được định nghĩa trong phạm vi mà handler có thể gọi. Những ví dụ này minh họa cú pháp; phần lab sẽ quản lý tài nguyên và trạng thái đầy đủ hơn.

### Xem, đặt lại và bỏ qua không giống nhau

~~~bash
trap -p EXIT INT TERM
trap - EXIT
~~~

Dòng đầu xem các đăng ký liên quan trong Bash hiện tại. Dòng sau đặt lại handler EXIT, không đồng nghĩa yêu cầu chạy cleanup ngay.

Một handler là chuỗi rỗng, chẳng hạn trap '' TERM, yêu cầu bỏ qua tín hiệu theo cơ chế tương ứng. Nó khác với đặt lại bằng dấu gạch. Không bỏ qua tín hiệu lâu dài chỉ để công việc khó bị dừng; bài chỉ dùng giới hạn rất ngắn bên trong cleanup.

Quy tắc trap, tín hiệu bị ignore khi shell bắt đầu và phạm vi subshell có trong [Bash manual page](https://manpages.debian.org/bookworm/bash/bash.1.en.html).

### Đăng ký lại có thể thay handler cũ

Nếu gán một trap mới cho cùng sự kiện, không giả định Bash tự xếp cả hai thành một hàng đợi cleanup. Một thư viện hoặc tệp được source có thể thay đổi handler của môi trường gọi.

Vì vậy, script lab được chạy bằng Bash trong tiến trình riêng. Không source nó vào terminal hiện tại: exit và các trap có thể tác động shell tương tác đang dùng.

## 4. Quote quyết định biến được mở rộng lúc nào

Xét dạng:

~~~text
trap "mã có biến được mở rộng bởi shell" EXIT
~~~

Với nháy kép, một số giá trị có thể được mở rộng ngay lúc đăng ký. Nếu biến đang rỗng hoặc thay đổi sau đó, handler có thể giữ giá trị không mong muốn.

Dạng nháy đơn:

~~~bash
trap 'printf "temp=%s\n" "$temp_path"' EXIT
~~~

giữ tham chiếu biến để handler đọc nó lúc chạy. Nhưng nội dung trap vẫn là mã shell: nếu dùng dữ liệu bên ngoài để dựng chuỗi mã, cần hiểu các tầng diễn giải. Không dùng eval để ghép lệnh cleanup từ tên tệp.

Đối với bài này, đặt logic trong một hàm cố định và đăng ký tên hàm giúp dễ đọc. Đường dẫn được giữ trong biến và luôn truyền như một đối số có quote.

### Trap không tự được kế thừa theo mọi cách tạo tiến trình

Hàm, subshell và command substitution có quy tắc riêng. Không tạo tài nguyên ở một tiến trình con rồi mặc định handler của cha sẽ biết hoặc chịu trách nhiệm dọn đúng.

Hãy xác định ai tạo, ai dùng và ai sở hữu vòng đời tài nguyên. Một script khởi chạy các tác vụ nền còn phải quản lý PID, kết thúc hoặc chờ chúng trước khi dọn dữ liệu chúng đang dùng; phần lab không tạo tác vụ nền dài hạn.

## 5. Tạo đối tượng tạm bằng mktemp

### 5.1. Tạo thật, không chỉ chọn một tên

~~~bash
temp_path="$(mktemp)"
~~~

Nếu thành công, GNU mktemp đã tạo một tệp và in đường dẫn. Với thư mục:

~~~bash
temp_dir="$(mktemp -d)"
~~~

Bạn cần kiểm tra trạng thái trước khi dùng kết quả. Không chỉ kiểm tra tên có vẻ hợp lý rồi bỏ qua lỗi do hết chỗ, thiếu quyền hoặc thư mục cha không tồn tại.

Một mẫu đặt rõ vị trí:

~~~bash
if ! temp_dir="$(mktemp -d -- "$temp_parent/job.XXXXXX")"; then
    printf 'Khong tao duoc thu muc tam\n' >&2
    exit 1
fi
~~~

Biến temp_parent phải chỉ thư mục cha đã được xác nhận. Mẫu có phần X để công cụ tạo tên phù hợp. Cú pháp và quyền tạo được mô tả tại [GNU mktemp manual page](https://manpages.debian.org/bookworm/coreutils/mktemp.1.en.html).

### 5.2. Vì sao không tự ghép PID hoặc dùng -u?

Tên cố định hoặc tên chỉ ghép PID có thể trùng và tạo khoảng thời gian tranh chấp giữa kiểm tra và tạo. Thêm bước “nếu chưa tồn tại” trước khi mở không tự làm hai thao tác thành một.

Tùy chọn -u chỉ in tên mà không tạo đối tượng. Dùng tên đó để tạo sau lại có cửa sổ cho một đối tượng khác xuất hiện. Nó không phải chế độ xem trước an toàn để lấy một tên rồi dùng như tệp đã được dành riêng.

### 5.3. Quyền và vị trí

GNU mktemp tạo tệp với quyền dành cho chủ sở hữu đọc/ghi và thư mục với quyền chủ sở hữu đọc/ghi/tìm kiếm, còn chịu hạn chế của umask. Đây không phải mã hóa dữ liệu.

Script có thể dùng umask 077 cho các tệp nó tạo tiếp theo. Đặt umask trong một tiến trình script riêng không tự thay umask của terminal cha.

Thư mục tạm có thể nằm trên ổ đĩa, tmpfs hoặc vị trí do môi trường chỉ định. Nó không bảo đảm còn qua reboot và không phải nơi lưu sản phẩm cuối cần giữ lâu dài.

Thư mục cha cần được tin cậy và có quyền phù hợp. Tên ngẫu nhiên không thay thế đánh giá quyền ghi vào cây hoặc khả năng một tiến trình khác thay đổi đường dẫn.

## 6. Cleanup phải giữ trạng thái và giới hạn đích

Một handler EXIT thường cần lưu trạng thái ngay khi bắt đầu:

~~~bash
cleanup() {
    local original_status=$?
    # Thuc hien cong viec don dep co kiem tra.
    exit "$original_status"
}
~~~

Nếu in thông báo rồi mới đọc dấu hỏi, có thể mất mã kết thúc tác vụ cần giữ. Trong ví dụ, local tạo biến riêng của hàm Bash; giá trị dấu hỏi được lấy trước khi các thao tác cleanup tiếp theo chạy.

### Chính sách cho lỗi cleanup

Một chính sách hữu ích của lab:

| Tác vụ chính | Cleanup | Mã cuối |
|---|---|---|
| Thành công 0 | Thành công | 0 |
| Lỗi 17 | Thành công | 17 |
| INT được handler chuyển thành 130 | Thành công | 130 |
| TERM được handler chuyển thành 143 | Thành công | 143 |
| Thành công 0 | Dọn thất bại | 1 theo quy ước lab |
| Đã có lỗi khác 0 | Dọn cũng thất bại | Giữ lỗi gốc, ghi lỗi dọn ra stderr |

Không tự báo thành công chỉ vì lệnh cuối trong cleanup là printf. Cũng không ghi đè mọi lỗi gốc thành một mã chung rồi làm mất nguyên nhân đầu.

### Chỉ dọn tài nguyên đã xác nhận

Trong lab, script chỉ tạo một thư mục riêng và một tệp payload.txt biết trước. Cleanup xóa đúng tệp đó rồi dùng rmdir để bỏ thư mục nếu rỗng.

Nếu có extra.txt ngoài danh sách, rmdir từ chối và script báo không dọn hết. Nó không tự chuyển sang xóa đệ quy để làm thông báo lỗi biến mất.

Quote và dấu kết thúc tùy chọn giúp truyền đúng đường dẫn. Chúng không chứng minh đường dẫn thuộc tài nguyên của script; còn cần kiểm tra nguồn giá trị, phạm vi và loại đối tượng.

## 7. INT và TERM nên đi vào một đường dọn chung

Thiết kế của bài:

~~~text
Hoàn thành / exit có lỗi
               |
               v
              EXIT ----> cleanup ----> mã kết thúc cuối

INT  ----> exit 130 ----> EXIT ----> cleanup
TERM ----> exit 143 ----> EXIT ----> cleanup
~~~

Nếu gắn cùng một hàm cleanup trực tiếp vào cả INT, TERM và EXIT mà không quản lý đường thoát, một số thiết kế có thể dọn nhiều lần hoặc tiếp tục tác vụ sau handler ngoài dự tính.

Bài dùng handler tín hiệu ngắn để yêu cầu exit, còn EXIT chịu trách nhiệm dọn. Bên trong cleanup, handler EXIT được bỏ và INT/TERM tạm được ignore trong đoạn dọn ngắn để tránh việc xử lý lặp làm logic khó theo dõi. KILL vẫn không thể được chặn.

### Thời điểm xử lý có thể chậm hơn thời điểm nhận

Khi Bash đang đợi một lệnh foreground kết thúc, handler đã cài có thể phải chờ lệnh đó hoàn tất. Nếu Bash đang dùng wait để chờ lệnh bất đồng bộ thì quy tắc phản ứng khác.

Bài lab dùng sleep ngắn từng lượt để người học quan sát. Không kết luận trap sai chỉ vì TERM gửi vào shell không làm một lệnh foreground dài hạn tự kết thúc ngay. Cơ chế được mô tả trong mục Signals của [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.pdf).

Khi xây script điều khiển nhiều tiến trình thật, phải thiết kế thêm việc chuyển tiếp tín hiệu, chờ tiến trình và giới hạn thời gian. Trap của shell không tự quản lý toàn bộ cây tiến trình.

## 8. Thực hành trong cây lab riêng

### 8.1. Tạo thư mục thực hành

Trong Bash, bằng tài khoản thường:

~~~bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-trap-lab.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
~~~

Chỉ tiếp tục khi thành công và biến trỏ đúng thư mục mới. Nếu biến rỗng hoặc có lỗi, dừng; không dùng cây dữ liệu có sẵn thay thế.

~~~bash
mkdir -- "$lab_root/temporary"
~~~

Thư mục lab cha do mktemp tạo giúp giới hạn truy cập. Các thư mục trap-work sẽ được script tạo dưới temporary. Script lab và dữ liệu tạm có hai vòng đời khác nhau: cleanup chỉ dọn tài nguyên của một lần chạy, không tự xóa script.

### 8.2. Script hoàn chỉnh

~~~bash
cat > "$lab_root/trap-demo.sh" <<'BASH'
#!/usr/bin/env bash
umask 077

if (( $# != 2 )); then
    printf 'Dung: trap-demo.sh success|fail|wait|leftover TEMP_PARENT\n' >&2
    exit 2
fi

mode=$1
case "$mode" in
    success|fail|wait|leftover) ;;
    *)
        printf 'Che do khong ho tro\n' >&2
        exit 2
        ;;
esac

if ! temp_parent="$(cd -- "$2" && pwd -P)"; then
    printf 'Khong xac dinh duoc thu muc cha\n' >&2
    exit 2
fi
if [[ ! -d "$temp_parent" || ! -O "$temp_parent" || ! -w "$temp_parent" || ! -x "$temp_parent" ]]; then
    printf 'Can thu muc cha thuoc tai khoan va co quyen phu hop\n' >&2
    exit 2
fi

work_dir=''

cleanup() {
    local original_status=$?
    local cleanup_failed=0

    trap - EXIT
    trap '' INT TERM

    if [[ -n "$work_dir" ]]; then
        if [[ "$work_dir" != "$temp_parent"/trap-work.* || -L "$work_dir" || ! -d "$work_dir" ]]; then
            printf 'cleanup: khong xac nhan duoc pham vi thu muc\n' >&2
            cleanup_failed=1
        else
            if ! rm -f -- "$work_dir/payload.txt"; then
                printf 'cleanup: khong xoa duoc payload\n' >&2
                cleanup_failed=1
            fi
            if ! rmdir -- "$work_dir"; then
                printf 'cleanup: thu muc chua duoc don het: %s\n' "$work_dir" >&2
                cleanup_failed=1
            fi
        fi
    fi

    if (( original_status == 0 && cleanup_failed != 0 )); then
        original_status=1
    fi
    printf 'cleanup: final_status=%s cleanup_failed=%s\n' "$original_status" "$cleanup_failed" >&2
    exit "$original_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if ! work_dir="$(mktemp -d -- "$temp_parent/trap-work.XXXXXX")"; then
    printf 'Khong tao duoc work_dir\n' >&2
    exit 1
fi
if ! printf 'du lieu tam cua lab\n' > "$work_dir/payload.txt"; then
    printf 'Khong ghi duoc payload\n' >&2
    exit 1
fi

printf 'pid=%s\nwork_dir=%s\n' "$$" "$work_dir"

case "$mode" in
    success)
        printf 'Tac vu hoan thanh\n'
        exit 0
        ;;
    fail)
        printf 'Loi gia lap cua tac vu\n' >&2
        exit 17
        ;;
    wait)
        printf 'Dang cho, co the thu Ctrl+C hoac TERM dung PID nay\n'
        for (( tick=1; tick<=30; tick++ )); do
            sleep 1
        done
        printf 'Het thoi gian cho binh thuong\n'
        exit 0
        ;;
    leftover)
        if ! printf 'tep ngoai danh sach cleanup\n' > "$work_dir/extra.txt"; then
            exit 1
        fi
        printf 'De lai extra.txt de quan sat rmdir tu choi\n'
        exit 0
        ;;
esac
BASH
~~~

Những kiểm tra đường dẫn làm rõ phạm vi lab; chúng không biến việc kiểm tra rồi dùng thành một giao dịch chống mọi thay đổi cạnh tranh. Bài giả định cây lab thuộc tài khoản hiện tại và không bị tiến trình khác cố tình thay đổi.

Handler được đăng ký trước khi tạo work_dir. Nếu tạo thất bại, biến không cung cấp một thư mục hợp lệ để dọn và cleanup không được suy ra đường dẫn từ chuỗi rỗng. Khoảng giữa tạo tài nguyên và ghi nhận nó cũng là một lý do không thể hứa không bao giờ có tài nguyên sót trong mọi tình huống bị ngắt.

### 8.3. Kiểm tra cú pháp, thử thành công và lỗi

~~~bash
bash -n "$lab_root/trap-demo.sh"
~~~

Chỉ tiếp tục khi kiểm tra thành công. Kiểm tra cú pháp không chứng minh mọi nhánh thực thi đã đúng.

~~~bash
bash "$lab_root/trap-demo.sh" success "$lab_root/temporary"
success_status=$?
printf 'success_status=%s\n' "$success_status"
ls -lA -- "$lab_root/temporary"

bash "$lab_root/trap-demo.sh" fail "$lab_root/temporary"
failure_status=$?
printf 'failure_status=%s\n' "$failure_status"
ls -lA -- "$lab_root/temporary"
~~~

Lưu trạng thái ngay sau script, trước lệnh in hoặc liệt kê. Trong điều kiện bình thường, cả hai lần đều dọn work_dir, nhưng mã lần đầu là 0 và lần sau vẫn là 17.

Không source script vào terminal hiện tại. Chạy bằng Bash như ví dụ để trap và exit nằm trong tiến trình riêng.

### 8.4. Ngắt foreground bằng Ctrl+C

~~~bash
bash "$lab_root/trap-demo.sh" wait "$lab_root/temporary"
interrupt_status=$?
printf 'interrupt_status=%s\n' "$interrupt_status"
~~~

Khi script đang ở chế độ wait trong terminal foreground, nhấn Ctrl+C trước khi hết 30 lượt. Ghi PID và work_dir đã in nếu cần đối chiếu.

Với môi trường nhận INT như trong bài và cleanup thành công, mã mong đợi là 130, work_dir được dọn. Nếu không ngắt kịp, script có thể kết thúc bình thường với 0; đó là tình huống khác.

Không thay bài thử foreground bằng một lệnh chạy nền rồi mặc định SIGINT có cùng cách kế thừa. Một tín hiệu đã bị ignore khi Bash bắt đầu có thể không được cài lại theo kỳ vọng bằng trap; cách khởi chạy có ý nghĩa.

### 8.5. Gửi TERM đúng tiến trình lab

Ở terminal A, chạy lại chế độ wait và ghi PID vừa in. Ở terminal B, lấy đúng PID của lần đang chạy, không dùng PID từ lần trước.

Có thể nhập và kiểm tra số trước:

~~~bash
IFS= read -r -p 'Nhap PID script lab dang chay: ' target_pid
if [[ "$target_pid" =~ ^[1-9][0-9]{0,8}$ ]] && (( target_pid > 1 )); then
    ps -p "$target_pid" -o pid=,args=
else
    target_pid=''
    printf 'PID khong hop le cho bai thu\n' >&2
fi
~~~

Chỉ khi kết quả ps đúng tiến trình trap-demo.sh đang chạy của bạn, gửi tín hiệu trong một lệnh riêng:

~~~bash
kill -TERM -- "$target_pid"
~~~

Không thực hiện nếu PID rỗng, bằng 0, không còn tồn tại hoặc không đúng tác vụ lab. Script dùng các sleep foreground ngắn; handler có thể đợi lượt sleep hoàn tất trước khi chạy.

Ở A, lưu mã ngay sau script như các ví dụ trước. Mong đợi 143 khi TERM được xử lý theo handler và work_dir được dọn. Việc kill gửi được tín hiệu chưa tự chứng minh cleanup đã thành công; xem thông báo và trạng thái ở A.

### 8.6. Quan sát trường hợp dọn không hết

~~~bash
bash "$lab_root/trap-demo.sh" leftover "$lab_root/temporary"
leftover_status=$?
printf 'leftover_status=%s\n' "$leftover_status"
ls -lA -- "$lab_root/temporary"
~~~

Script tạo extra.txt mà cleanup không có trong danh sách xóa. Nó vẫn dọn payload.txt, nhưng rmdir từ chối thư mục chưa rỗng. Mã cuối thành 1 vì tác vụ chính tự kết thúc 0 nhưng cleanup không hoàn thành.

Dùng đường dẫn work_dir được in để xem đúng extra.txt. Không sửa cleanup thành xóa đệ quy chỉ để bài thử không báo lỗi. Có thể giữ thư mục đó làm bằng chứng lab; nếu dọn thủ công, xác nhận đúng tệp mẫu, xóa riêng nó và chỉ rmdir thư mục đã rỗng.

### 8.7. Ghi nhận kết quả

Với mỗi đường chạy, ghi:

- Cách kết thúc: bình thường, lỗi tác vụ, INT hoặc TERM.
- PID và đường dẫn tạm của đúng lần chạy.
- Mã tác vụ mong đợi và mã script quan sát được.
- Thông báo cleanup và trạng thái tồn tại của thư mục.
- Nếu còn dữ liệu, lý do và đối tượng còn lại.

Không cần thử KILL, mất điện hoặc STOP để chứng minh giới hạn lý thuyết. Bài không yêu cầu xóa đệ quy cây lab và thư mục tạm không phải nơi lưu bền vững dữ liệu quan trọng.

## 9. Những lỗi thiết kế cần nhận ra

### Cleanup rộng hơn tài nguyên đã tạo

Một biến rỗng, đường dẫn bị ghi đè hoặc glob quá rộng có thể làm phạm vi dọn khác ý định. Không dùng giá trị không được xác nhận làm gốc xóa đệ quy. Dấu quote bảo vệ đối số, không chứng minh quyền sở hữu dữ liệu.

### Mất mã lỗi ban đầu

Cleanup bắt đầu bằng vài lệnh ghi log rồi mới đọc trạng thái có thể báo mã của lệnh log. Lưu ngay và áp dụng chính sách lỗi cleanup rõ ràng.

### Handler tín hiệu chỉ in thông báo rồi tiếp tục

Một trap INT chỉ printf không tự yêu cầu script kết thúc. Nếu mục tiêu là dừng tác vụ và dọn, handler phải thể hiện đường thoát hoặc cơ chế dừng phù hợp.

### Dọn khi tiến trình khác còn dùng dữ liệu

Trap của shell không tự chờ mọi tiến trình nền. Nếu tác vụ nền còn ghi vào thư mục, dọn sớm có thể gây lỗi hoặc để tài nguyên khác sót. Quản lý vòng đời tiến trình trước khi giải phóng tài nguyên chung.

### Coi ERR như mọi đường thoát

ERR không chạy cho mọi trạng thái khác 0 trong mọi ngữ cảnh. Điều kiện if, while, until và các danh sách logic có quy tắc riêng. Không dùng ERR làm thay thế mặc định cho EXIT để quản lý tệp tạm.

### Giấu mọi lỗi cleanup

Chuyển toàn bộ stderr vào nơi bỏ dữ liệu có thể che một thư mục chưa được dọn hoặc lỗi quyền. Báo lỗi theo phạm vi vừa đủ, đồng thời không ghi bí mật của tệp tạm vào log.

## 10. Bài tập tự giải

### Câu 1 — EXIT và tín hiệu

Vì sao không nên gọi EXIT là một tín hiệu kernel như TERM? Hai handler INT/TERM trong bài đưa luồng điều khiển đến cleanup như thế nào?

### Câu 2 — Tạo tên trước, tạo tệp sau

Một người dùng mktemp -u để lấy tên rồi dùng chuyển hướng tạo tệp sau. Vì sao cách này bỏ mất một lợi ích quan trọng của mktemp?

### Câu 3 — Quote lúc đăng ký

Một trap được dựng bằng nháy kép khi biến đường dẫn còn rỗng. Biến được đặt sau đó. Vì sao handler có thể không giữ đúng đường dẫn mong đợi? Đặt mã cố định trong hàm giúp làm rõ điều gì?

### Câu 4 — Giữ trạng thái

Tác vụ exit 17, cleanup xóa tệp thành công rồi printf và exit 0. Báo cáo cuối sai ở đâu? Nếu tác vụ 0 nhưng rmdir thất bại, chính sách của script lab chọn mã nào?

### Câu 5 — Tệp ngoài danh sách

Ở mode leftover, vì sao payload đã bị xóa nhưng work_dir vẫn tồn tại? Có nên đổi ngay sang xóa cả cây không? Điều cần kiểm tra trước khi dọn thêm là gì?

### Câu 6 — TERM và lệnh foreground

Bash đang chờ một lệnh foreground dài chạy xong, chỉ shell nhận TERM có trap. Vì sao handler có thể chưa chạy ngay? Điều này ảnh hưởng thiết kế script điều khiển dịch vụ thế nào?

### Câu 7 — Không thể hứa dọn mọi lần

Nêu ít nhất hai cách kết thúc khiến handler trong tiến trình không bảo đảm chạy. Ngoài trap, quy trình quản trị tài nguyên tạm cần cân nhắc điều gì?

## 11. Hướng dẫn tự đối chiếu

### Bảng kết quả lab

| Lần chạy | Mã mong đợi | Trạng thái tạm trong điều kiện bình thường |
|---|---|---|
| success | 0 | Payload và thư mục lần chạy đã dọn |
| fail | 17 | Đã dọn, giữ nguyên lỗi tác vụ |
| wait bị Ctrl+C đúng lúc | 130 | Đã dọn qua đường INT rồi EXIT |
| wait nhận TERM đúng PID | 143 | Đã dọn qua đường TERM rồi EXIT |
| wait hết thời gian bình thường | 0 | Đã dọn khi hoàn thành |
| leftover | 1 | Payload bị xóa, extra.txt và thư mục còn lại |
| Gọi sai đối số | 2 | Chưa tạo work_dir theo luồng script |

Các kết quả giả định quyền và công cụ phù hợp, không có tiến trình khác thay đổi cây lab. Nếu trạng thái khác, ghi đúng thông báo và đường đi đã xảy ra; không sửa mã số báo cáo để giống bảng.

### Gợi ý bài tập

**Câu 1.** EXIT là sự kiện của Bash, không phải một tín hiệu gửi bằng kill. Handler INT/TERM gọi exit với mã chọn trước, rồi handler EXIT chạy cleanup.

**Câu 2.** Chỉ lấy tên chưa tạo đối tượng; giữa lúc chọn tên và mở có thể xuất hiện đối tượng khác. Dùng mktemp tạo thật và kiểm tra thành công giữ việc chọn/tạo theo cơ chế công cụ hỗ trợ.

**Câu 3.** Nháy kép có thể mở rộng biến ngay lúc đăng ký nên handler giữ giá trị cũ hoặc rỗng. Hàm cố định đọc biến tại thời điểm cleanup và giữ dữ liệu làm đối số, giúp tách logic khỏi cách dựng chuỗi mã.

**Câu 4.** Exit 0 của cleanup đã che mã lỗi gốc. Lab giữ 17 khi tác vụ lỗi; nếu tác vụ vốn thành công nhưng dọn thất bại, trả 1 và báo nguyên nhân.

**Câu 5.** Rmdir chỉ xóa thư mục rỗng; extra.txt còn nên nó từ chối. Không mở rộng xóa tự động. Xác định tài nguyên nào được tạo, ai đang dùng, có cần giữ và đường dẫn có đúng phạm vi hay không.

**Câu 6.** Bash có thể trì hoãn trap trong lúc chờ lệnh foreground hoàn tất. Script thực tế cần thiết kế thời gian chờ, việc gửi tín hiệu tới tiến trình con và thứ tự đóng/chờ tài nguyên; handler của shell không tự giải quyết mọi tiến trình.

**Câu 7.** KILL và mất điện là hai ví dụ; handler chưa đăng ký hoặc môi trường không còn thực thi cũng có thể để sót. Cần cách nhận diện tài nguyên sót, chính sách lưu/dọn phù hợp, quyền và cơ chế khôi phục; không dựa vào xóa rộng theo tên chung.

Một cơ chế cleanup có thể tin cậy trong phạm vi đã nêu cần biết chính xác tài nguyên sở hữu, giữ trạng thái tác vụ, xử lý tín hiệu theo đường rõ ràng và báo khi dọn không hoàn tất. Trap hỗ trợ vòng đời đó, còn mktemp hỗ trợ bước tạo đúng đối tượng ngay từ đầu.
