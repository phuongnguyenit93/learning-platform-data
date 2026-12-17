# Quoting an toàn, kiểm tra đầu vào và bảo vệ thông tin bí mật

Một script có thể đọc đúng một biến nhưng sử dụng nó sai: đường dẫn có dấu cách bị tách thành nhiều đối số, chuỗi tìm kiếm bị hiểu thành regex hoặc token xuất hiện trong log debug. Quoting giúp giữ ranh giới dữ liệu; kiểm tra đầu vào xác định giá trị được phép; bảo vệ bí mật kiểm soát nơi giá trị xuất hiện và ai có thể đọc. Ba việc bổ sung cho nhau, không thay thế nhau.

Bài thuộc chương Script Bash, dùng **Bash trên Ubuntu**. Các ví dụ chỉ làm việc với dữ liệu lab và bí mật giả có nhãn rõ; không gọi dịch vụ ngoài, không đổi thông tin xác thực thật và không thực thi dữ liệu nhập như mã. Mục tiêu là viết một lệnh có đối số rõ ràng, kiểm tra đúng hợp đồng và không vô tình đưa thông tin nhạy cảm vào những kênh quan sát không cần thiết.

## 1. Xác định lớp nào đang diễn giải dữ liệu

Một giá trị có thể đi qua nhiều nơi:

```text
Đối số / stdin / tệp / môi trường
          |
          v
Kiểm tra hợp đồng đầu vào
          |
          v
Shell mở rộng biến và tạo danh sách đối số
          |
          v
Chương trình đọc đối số theo cú pháp riêng
          |
          v
Kết quả, chẩn đoán, log và tác dụng trên hệ thống
```

Bash và chương trình được gọi có thể gán ý nghĩa khác nhau cho cùng ký tự. Dấu `*` có thể là glob của shell, là regex ở một công cụ hoặc chỉ là dữ liệu. Dấu `-` đầu một đối số có thể bị chương trình đọc như tùy chọn. Một tệp cấu hình được source lại là mã shell, dù đuôi tên là `.conf`.

Câu hỏi cần trả lời trước khi ghép lệnh:

- Giá trị này là một đối số hay danh sách nhiều đối số?
- Nó cần được hiểu như literal, mẫu tìm, tên tùy chọn hay mã?
- Phạm vi giá trị hợp lệ là gì?
- Có bí mật nào sẽ bị in, lưu hoặc truyền cho tiến trình khác không?

Đừng bắt đầu từ việc xóa mọi dấu câu. Đường dẫn có dấu cách hoặc chuỗi có `$` vẫn có thể là dữ liệu hợp lệ; cách biểu diễn và API nhận mới quyết định cần kiểm soát điều gì.

## 2. Quote phép mở rộng khi cần một đối số

Dữ liệu mẫu:

```bash
lab_path='/tmp/Ubuntu lab/input file.txt'
lab_pattern='*.conf'
```

Hàm quan sát không thao tác filesystem:

```bash
lab_args() {
    printf 'argc=%s\n' "$#"
    local lab_arg
    for lab_arg in "$@"; do
        printf '<%s>\n' "$lab_arg"
    done
}

lab_args "$lab_path"
lab_args "$lab_pattern"
lab_args ''
```

Mỗi lời gọi nhận một đối số; lời gọi cuối nhận một đối số rỗng. Đường dẫn mẫu không cần tồn tại để quan sát ranh giới đối số.

Nếu dùng `$lab_path` không quote làm đối số thông thường, kết quả mở rộng có thể bị word splitting theo IFS rồi pathname expansion. Một biến rỗng không quote có thể biến mất khỏi danh sách, còn `"$lab_empty"` giữ một đối số rỗng.

Ngoặc nhọn xác định tên, không tự quote:

```bash
lab_base='report'
lab_args "${lab_base}_old.txt"
```

`${lab_path}` ngoài quote vẫn có thể bị xử lý như phép mở rộng chưa quote. Dạng thường cần là `"${lab_path}"`.

### Nháy đơn khác nháy kép

```bash
lab_user='labadmin'
lab_args '$lab_user'
lab_args "User: $lab_user"
```

Nháy đơn giữ `$lab_user` literal. Nháy kép cho mở rộng biến và vẫn giữ giá trị trong một đối số. Nháy kép cũng cho command substitution chạy nếu `$(...)` được viết như cú pháp trong dòng lệnh:

```bash
lab_args "$(printf '%s' 'two words')"
```

Quote kết quả không ngăn lệnh printf bên trong thực thi. Quy tắc của từng kiểu quote được mô tả trong [Bash manual về Quoting](https://www.gnu.org/software/bash/manual/html_node/Quoting.html).

## 3. Dữ liệu trong biến không tự thành mã, nhưng đừng parse lại

```bash
lab_literal='$(hostname); printf HIDDEN'
lab_args "$lab_literal"
```

Hàm nhận một chuỗi chứa các ký tự trên. Semicolon trong giá trị không tự thành toán tử kết thúc lệnh, và `$(hostname)` trong giá trị không tự chạy lần nữa ở phép mở rộng thông thường.

Điều này thay đổi khi dữ liệu được đưa vào `eval`, chuỗi cho `bash -c` hoặc một tệp được source. Chúng tạo thêm lần diễn giải như mã. Quote ở lớp gọi không tự ngăn tác dụng của lần phân tích bên trong đó.

Không dùng mẫu ghép một chuỗi lệnh lớn rồi eval chỉ để xử lý đường dẫn có dấu cách. Một chuỗi chứa dấu nháy như dữ liệu cũng không tự phục hồi ranh giới đối số sau khi bị tách.

Với cấu hình chỉ có các giá trị, chọn một định dạng dữ liệu và parser phù hợp. `source settings.conf` thực thi mọi lệnh trong tệp theo Bash; nó chỉ phù hợp khi tệp thật sự được coi là mã tin cậy với quyền sửa được quản lý tương ứng.

Một nơi khác có đánh giá biểu thức là số học Bash. Các ngữ cảnh như `$((...))`, `((...))`, biến integer hoặc chỉ số mảng số có thể diễn giải giá trị như biểu thức, không chỉ đọc một chuỗi chữ số. Kiểm tra chuỗi và miền số trước khi dùng các cơ chế đó.

Trọng tâm là giữ dữ liệu ở kênh dữ liệu phù hợp, thay vì viết một hàm escape chung cho mọi ngôn ngữ. Quote Bash không đồng thời là escape đúng cho regex, SQL, JSON hay lệnh trên một shell từ xa.

## 4. Dùng mảng để dựng danh sách đối số

```bash
lab_files=('kernel notes.txt' 'apt.log' '*.conf' '')
lab_args "${lab_files[@]}"
```

Hàm nhận bốn đối số; dấu cách, dấu `*` và phần tử rỗng được giữ. `"${lab_files[*]}"` sẽ ghép thành một đối số, khác ý định truyền một danh sách.

Khi thêm các tùy chọn có điều kiện, thêm phần tử vào mảng:

```bash
lab_grep_options=(--color=never -n -F)
lab_ignore_case='yes'
if [[ $lab_ignore_case == 'yes' ]]; then
    lab_grep_options+=(-i)
fi

lab_args grep "${lab_grep_options[@]}" -e 'literal a.b' -- 'input file.txt'
```

Đây mới là lệnh quan sát; nó không gọi grep. Mỗi tùy chọn và giá trị được biểu diễn như một phần tử riêng, không nhét các dấu nháy vào trong một chuỗi rồi trông đợi shell tự đọc lại.

Trong script thực, gọi chương trình cố định bằng danh sách đó. Không cho giá trị đầu vào chọn tùy ý một tên lệnh, tùy chọn hoặc đoạn mã rồi coi việc dùng mảng là đã kiểm soát toàn bộ hành vi. Mảng giữ ranh giới đối số; chính sách cho phép vẫn do script xác định.

Các nguyên tắc mở rộng mảng được nêu trong [Bash manual về Arrays](https://www.gnu.org/software/bash/manual/html_node/Arrays.html). Không dùng `array=($(command))` để giữ các dòng hoặc tên tùy ý, vì splitting/globbing có thể xảy ra trước khi dữ liệu trở thành phần tử.

## 5. Quote không vô hiệu hóa cú pháp của chương trình nhận

### Tùy chọn bắt đầu bằng dấu gạch

Một đối số `"-n"` vẫn bắt đầu bằng `-`. Quote làm nó là một đối số, không buộc chương trình xem nó là tên tệp.

Với công cụ hỗ trợ, dùng `--` để kết thúc tùy chọn hoặc dùng đường dẫn như `./-n`. Ví dụ đọc thông tin một tên đã xác minh:

```text
ls -ld -- DUONG_DAN_DA_KIEM_TRA
```

Dòng trên chỉ là mẫu cú pháp, không phải tệp bắt buộc của bài. `--` là quy ước của công cụ, không phải một phép bảo vệ chung cho mọi chương trình hoặc mọi API.

Với grep, `-e` nói rõ một đối số là mẫu, kể cả mẫu bắt đầu bằng `-`:

```bash
printf '%s\n' '--help' 'normal' | grep -F -e '--help'
```

### Regex hay literal

```bash
lab_text='a.b'
printf '%s\n' 'a.b' 'axb' | grep -F -e "$lab_text"
```

Chỉ `a.b` được chọn. Quote giữ mẫu thành một đối số; `-F` mới yêu cầu grep không diễn giải dấu chấm như regex. Nếu bỏ -F, cả axb có thể khớp.

### Format và dữ liệu

```bash
lab_message='Progress: 100% - %s is data'
printf '%s\n' "$lab_message"
```

Giữ format cố định. `printf "$lab_message"` có thể khiến `%` hoặc escape trong dữ liệu được printf diễn giải theo format thay vì in nguyên nghĩa.

Tương tự, một đối số đã quote đưa vào trình xử lý template, câu lệnh từ xa hay công cụ có ngôn ngữ truy vấn vẫn phải được xử lý theo quy tắc của công cụ đó. Bảo vệ từng ranh giới thực sự có trong thiết kế.

## 6. Kiểm tra hợp đồng đầu vào bằng tập giá trị cho phép

Trước khi viết regex, xác định mỗi trường cần gì:

| Loại dữ liệu | Một hợp đồng mẫu | Phần cần kiểm tra thêm |
| --- | --- | --- |
| Chế độ chạy | Chính xác `check` hoặc `report` | Có được phép làm thao tác tương ứng không? |
| Số lần thử | 1–10, biểu diễn bằng 1–2 chữ số | Không đưa chuỗi chưa kiểm tra vào số học |
| Nhãn báo cáo | ASCII chữ/số và `._-`, không quá 32 ký tự | Nhãn là text, chưa tự là đường dẫn |
| Đường dẫn đọc | Tệp thường cần đọc | Mở thực tế có thể thất bại, symlink/quyền cần theo mục đích |
| Chuỗi tìm literal | Không rỗng, giới hạn chiều dài, không chứa newline | Không dùng như regex hoặc mã nếu không có yêu cầu |

Chế độ hữu hạn phù hợp với case:

```bash
lab_mode='check'
case "$lab_mode" in
    check|report) printf '%s\n' 'Mode duoc chap nhan' ;;
    *) printf '%s\n' 'Mode khong hop le' >&2 ;;
esac
```

Không chỉ loại vài ký tự được cho là nguy hiểm rồi chấp nhận mọi giá trị còn lại. Với một tập nhỏ đã biết, kiểm tra đúng các giá trị được phép dễ đánh giá hơn.

### Số: kiểm tra chuỗi trước, miền sau

```bash
lab_retry_raw='08'
if [[ $lab_retry_raw =~ ^[0-9]{1,2}$ ]]; then
    lab_retry=$((10#$lab_retry_raw))
    if (( lab_retry >= 1 && lab_retry <= 10 )); then
        printf 'retry=%s\n' "$lab_retry"
    else
        printf '%s\n' 'Retry nam ngoai 1..10' >&2
    fi
else
    printf '%s\n' 'Retry phai gom 1..2 chu so' >&2
fi
```

Giới hạn chiều dài tránh đưa số quá lớn tùy ý vào phép tính mẫu. `10#` làm 08 được hiểu là thập phân sau khi đã kiểm tra chữ số. Nếu cần số âm, số thực hoặc đơn vị như MiB, phải thiết kế parser theo hợp đồng đó; không làm rộng regex tùy hứng.

### Regex có chủ đích trong [[...]]

```bash
lab_name='report-01'
lab_name_re='^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$'
if [[ $lab_name =~ $lab_name_re ]]; then
    printf '%s\n' 'Nhan dat dinh dang mau'
fi
```

Biến bên phải `=~` không được quote trong mẫu này vì ta chủ đích dùng nó như regex. Ngược lại, với phép so sánh chuỗi chính xác, dùng `[[ $value == "$expected" ]]` để phần phải không thành glob.

Quy tắc trong `[[...]]` khác một đối số lệnh thông thường. Không sửa mọi dòng bằng cách thêm quote máy móc mà không xem ngữ cảnh. Cú pháp điều kiện được mô tả trong [Bash manual về Conditional Constructs](https://www.gnu.org/software/bash/manual/html_node/Conditional-Constructs.html).

Regex nhãn trên không cho khoảng trắng hay chữ tiếng Việt. Đó là chính sách của nhãn kỹ thuật ví dụ, không phải kết luận những ký tự đó luôn sai hoặc không an toàn cho mọi dữ liệu.

## 7. Đường dẫn cần kiểm tra theo mục đích, không chỉ theo hình thức

Một đường dẫn khác rỗng và được quote vẫn có thể trỏ sai nơi. `[[ -f $path && -r $path ]]` kiểm tra một số thuộc tính tại thời điểm đó; nó không tạo khóa và không bảo đảm trạng thái còn nguyên khi mở sau đó.

Những yêu cầu khác nhau cần bằng chứng khác nhau:

- Đọc một tệp do người dùng chỉ định có thể cho phép đường dẫn bất kỳ mà tài khoản có quyền đọc.
- Ghi chỉ trong một thư mục báo cáo cần kiểm soát vị trí đích, thư mục cha, symlink và quyền sửa cấu trúc đường dẫn.
- Xóa/di chuyển cây cần xác minh phạm vi trước khi thao tác; một biến không rỗng chưa đủ.

Không kiểm tra thuộc thư mục bằng một phép tìm chuỗi prefix tùy tiện như “có bắt đầu bằng /srv/app không”: `/srv/application` cũng có thể mang prefix đó, còn `..` và symlink làm cách diễn giải phức tạp hơn.

Có thể dùng đường dẫn chuẩn hóa để quan sát đích thực, nhưng việc kiểm tra rồi dùng vẫn có khoảng thời gian trạng thái thay đổi. Trong môi trường nhiều bên có quyền sửa cây, cần thiết kế quyền thư mục hoặc công cụ thao tác phù hợp; không quảng bá một regex đường dẫn là ranh giới bảo vệ hoàn chỉnh.

Trong bài, script tổng hợp chỉ đọc một tệp lab, không dùng tên nhập làm đích ghi/xóa. Điều đó giúp hợp đồng rõ và hạn chế tác dụng trong thực hành, chứ không thay nguyên tắc kiểm tra trước các thao tác quản trị khác.

## 8. Bí mật có thể xuất hiện ở nhiều kênh

Bí mật gồm mật khẩu, token, khóa riêng và dữ liệu xác thực tương tự. Để bảo vệ chúng cần xem toàn đường đi, không chỉ che echo khi nhập:

| Kênh | Ví dụ lộ dữ liệu | Hướng giảm xuất hiện không cần thiết |
| --- | --- | --- |
| Mã nguồn | Token hard-code trong script rồi commit | Nạp qua cơ chế quản lý thông tin xác thực phù hợp |
| Lịch sử lệnh | Gõ token trực tiếp vào command line | Tránh đưa giá trị thật vào câu lệnh nhập tay |
| Đối số tiến trình | `tool --token VALUE` | Dùng kênh nhập bí mật mà công cụ chính thức hỗ trợ |
| Môi trường | Export cho mọi lệnh con | Chỉ truyền cho nơi cần; không coi env là kho bí mật |
| Trace/log | `set -x`, in toàn bộ request hoặc biến | Không trace vùng có bí mật; ghi sự kiện thay vì giá trị |
| Tệp tạm/backup | Nội dung đọc được bởi tài khoản không cần | Quyền tối thiểu, vòng đời và vị trí rõ |
| Output/báo lỗi | In lại đầu vào sai có chứa token | Thông báo trường nào sai mà không in giá trị bí mật |

Trên Linux, đối số có thể được quan sát qua cơ chế quản lý tiến trình và `/proc`, tùy quyền/cấu hình. Môi trường cũng có cơ chế quan sát với kiểm tra quyền, không phải vùng bí mật tuyệt đối. Xem [proc_pid_cmdline(5)](https://www.man7.org/linux/man-pages/man5/proc_pid_cmdline.5.html) và [proc_pid_environ(5)](https://www.man7.org/linux/man-pages/man5/proc_pid_environ.5.html).

Không có một kênh tốt nhất cho mọi công cụ: nhiều chương trình có tệp cấu hình quyền hạn chế, descriptor, stdin, credential helper hoặc cơ chế tích hợp riêng. Dùng giao diện được công cụ hỗ trợ và kiểm tra nó có tiếp tục ghi giá trị vào log hay truyền sang lệnh khác không.

Không tự đổi mọi bí mật sang biến môi trường rồi báo là đã giải quyết; export mở rộng tập tiến trình nhận giá trị. Cũng không thêm bí mật vào URL, tên tệp hoặc nhãn báo cáo chỉ để dễ theo dõi.

## 9. Nhập không echo chỉ bảo vệ một phần đường đi

Chỉ thử với chuỗi giả do người học tự đặt, không dùng token thật:

```bash
(
    set +x
    set +v

    if [[ ! -t 0 ]]; then
        printf '%s\n' 'Vi du nay can stdin la terminal' >&2
        exit 2
    fi

    printf '%s' 'Nhap chuoi gia cho lab: ' >&2
    if IFS= read -r -s lab_demo_token; then
        printf '\n' >&2
    else
        printf '\nKhong nhan duoc mot dong hoan chinh\n' >&2
        exit 2
    fi

    if [[ -z $lab_demo_token ]]; then
        printf '%s\n' 'Chuoi gia khong duoc rong' >&2
        exit 2
    fi

    printf '%s\n' 'Da nhan chuoi gia; khong in gia tri' >&2
    unset lab_demo_token
)
```

`-s` không echo khi đọc từ terminal, `-r` giữ backslash và IFS rỗng giữ nội dung dòng. Delimiter newline không trở thành một phần giá trị. EOF hoặc một lần đọc không hoàn chỉnh được coi là hủy ví dụ, không tự đổi thành một bí mật mặc định.

Hai tùy chọn trace được tắt trước khi đọc trong shell con. Sau khi shell con kết thúc, phạm vi thay đổi tùy chọn không áp ngược lên shell ngoài theo cách gọi bình thường này.

Không bật lại xtrace trước một lệnh vẫn đang mở rộng biến chứa bí mật. Ngay cả một câu lệnh như `tool --token "$token"` cũng có thể in giá trị đã mở rộng khi trace đang bật; thay printf bằng một lệnh khác không làm hết nguồn lộ.

Unset giảm thời gian giá trị còn được giữ như một biến có tên trong shell; nó không cam kết xóa mọi bản sao trong bộ nhớ, log trước đó, tiến trình con hoặc tệp. `local` cũng chỉ là phạm vi biến, không phải cơ chế mã hóa hay vùng bộ nhớ bí mật.

Với script tự động, không buộc stdin dùng cho dữ liệu phải đột ngột chờ nhập bí mật ở terminal. Chọn kênh được công cụ hỗ trợ và có hợp đồng rõ. Không chuyển sang `read -s` rồi kết luận tác vụ chạy được trong cron/CI, nơi không có terminal trả lời.

## 10. Tệp chứa bí mật: quyền lúc tạo và quyền của thư mục cha

Tạo khu vực lab mới:

```bash
lab_secure_dir=$(mktemp -d) &&
  printf 'Thu muc lab: %s\n' "$lab_secure_dir"
```

Chỉ tiếp tục khi lệnh thành công. Trong mô hình quyền Unix thông thường, GNU mktemp tạo thư mục riêng với quyền truy cập cho chủ sở hữu, còn umask có thể hạn chế thêm. Không dùng `mktemp -u` lấy tên rồi tự tạo sau đó, vì khoảng thời gian giữa lấy tên và tạo có thể bị đối tượng khác chiếm.

Tạo **bí mật giả**, có tên cố định chỉ bên trong thư mục mới do mình sở hữu:

```bash
(
    umask 077
    printf '%s\n' 'DEMO_ONLY_NOT_A_REAL_SECRET' \
      > "$lab_secure_dir/demo-token.txt" || exit
    stat -c '%a %n' -- "$lab_secure_dir/demo-token.txt"
)
```

Với quyền Unix và cấu hình tạo tệp thông thường của lab, tệp mới có quyền 600: chủ sở hữu đọc/ghi, nhóm và người khác không có quyền từ các bit mode đó. Subshell giới hạn umask của ví dụ; không thay mask lâu dài của phiên ngoài.

Umask tác động lúc tạo tệp, không tự thu hẹp quyền của một tệp đã tồn tại. Nếu nguồn có ACL hoặc cơ chế truy cập khác, cần hiểu chúng thay vì chỉ đọc ba chữ số mode. Tài khoản có quyền quản trị thích hợp cũng không bị ngăn tuyệt đối bởi mode 600.

Thư mục cha có ý nghĩa riêng: nếu người khác có thể thay các mục tên trong đó, chỉ mode của tệp chưa mô tả đầy đủ khả năng thay thế đích. Bài dùng thư mục mới do mình sở hữu và không chia sẻ quyền sửa cây.

Các quy tắc tạo tên và quyền của mktemp được mô tả trong [GNU Coreutils: mktemp](https://www.gnu.org/software/coreutils/manual/html_node/mktemp-invocation.html).

### Nếu cần tệp tạm có vòng đời tự dọn

Dùng tiếp thư mục lab trên, vẫn chỉ chứa dữ liệu giả:

```bash
(
    umask 077
    lab_temp_token=$(mktemp "$lab_secure_dir/token.XXXXXX") || exit 1
    trap 'rm -f -- "$lab_temp_token"' EXIT

    printf '%s\n' 'DEMO_ONLY_TEMPORARY' > "$lab_temp_token" || exit 1
    printf '%s\n' 'Tep gia da tao; khong in noi dung' >&2
)
```

Trap chỉ bỏ đúng tệp do mktemp vừa tạo, với đường dẫn được quote; không có xóa đệ quy. Dấu nháy đơn giữ phần mở rộng biến cho thời điểm trap được thực hiện, lúc biến còn trong shell con này.

Dọn khi EXIT không bảo đảm trong mọi tình huống như mất điện hoặc tiến trình bị kết thúc bằng SIGKILL. Xóa tên tệp cũng không đồng nghĩa hủy an toàn mọi byte trên SSD, journal, snapshot hay backup. Vì thế giảm việc tạo bản sao bí mật ngay từ đầu thường hiệu quả hơn trông chờ xóa sau cùng.

Không tạo một tệp quyền rộng rồi mới chạy chmod sau khi đã ghi token thật vào đó. Chọn vị trí và quyền phù hợp trước lần ghi. Cũng không dùng tên dự đoán được trong thư mục chung cho tệp bí mật mới.

## 11. Log và debug: ghi sự kiện thay vì giá trị

Những dữ kiện thường đủ cho vận hành:

- Đã bắt đầu đọc cấu hình hoặc xác thực.
- Thiếu một trường bắt buộc hoặc định dạng trường không đạt.
- Mã lỗi/phân loại kết quả không chứa token.
- Một request ID hoặc nhãn không nhạy cảm được thiết kế để đối chiếu.

Không cần in toàn bộ dòng lệnh, môi trường hay nội dung cấu hình để nói “đã nạp token”. Các thông báo như `token=<hidden>` chỉ hữu ích nếu không có một dòng trace khác in lại giá trị trước đó.

`set -x` in lệnh và đối số sau các phép mở rộng theo quy tắc Bash. `set -v` có thể in dòng mã đọc vào. Tệp debug, stderr, CI log và session recording đều có thể giữ lại những đầu ra đó; chuyển xtrace sang một tệp khác chỉ đổi nơi lưu chứ không tự ẩn bí mật. [Bash manual về set](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html) mô tả sự khác nhau giữa các tùy chọn này.

Dùng dữ liệu giả để tái hiện lỗi quoting hoặc auth-flow thay vì thu thập bí mật thật vào log. Nếu phải quan sát cấu trúc đối số, mảng giả chứa dấu cách, dấu `*` và chuỗi rỗng đã đủ cho nhiều kiểm tra.

### Đầu ra của lệnh đọc cũng có thể chứa bí mật

Grep in cả dòng khớp theo cách dùng thông thường. Tìm một tên khóa trong tệp xác thực rồi lưu báo cáo có thể chép luôn giá trị nhạy cảm vào báo cáo, dù script không trực tiếp printf biến token nào.

Chọn phạm vi tệp và dạng đầu ra tối thiểu cần cho câu hỏi. Đối với một câu hỏi có/không, không nhất thiết cần in cả dòng; với yêu cầu kiểm tra lỗi đọc toàn bộ, cũng phải hiểu các chế độ dừng sớm như grep -q có giới hạn riêng.

Không dùng một phép thay chuỗi đơn giản làm lời bảo đảm redaction hoàn hảo cho mọi log. Bí mật có thể xuất hiện dưới dạng mã hóa, biến thể hoặc nhiều trường. Thiết kế không ghi nó vào log ngay từ đầu, kết hợp cơ chế lọc của hệ thống log khi phù hợp.

### Nếu đã lộ một giá trị thật

Ngừng gửi thêm giá trị, xác định phạm vi đã lộ và thu hồi/đổi thông tin xác thực theo hệ thống sở hữu nó. Sau đó xử lý nơi lưu theo chính sách liên quan, gồm phiên bản mã nguồn hoặc bản sao log khi áp dụng.

Chỉ xóa dòng khỏi bản script hiện tại không làm token cũ mất hiệu lực và không gỡ mọi bản sao đã phân phối. Không xóa hàng loạt log vận hành để che một sự cố; giữ việc điều tra và xử lý có mục đích.

## 12. Ví dụ tổng hợp: tìm một chuỗi literal với đầu vào được giới hạn

### Hợp đồng và phạm vi

Script `literal-search.sh` chỉ đọc văn bản lab **không nhạy cảm**. Nó nhận đúng ba đối số:

```text
FILE MAX_LINES LITERAL_TEXT
```

Quy tắc:

- FILE là một tệp thường đọc được, có thể có dấu cách trong đường dẫn.
- MAX_LINES là chuỗi 1–4 chữ số, được hiểu theo thập phân, giá trị 1–1000.
- LITERAL_TEXT khác rỗng, tối đa 128 ký tự theo cách Bash đếm trong locale đang dùng, không có CR hoặc newline.
- Mẫu là dữ liệu literal, không có chế độ regex, không chọn tên lệnh từ đầu vào.
- Mã 0: có dòng được chọn; mã 1: không có dòng được chọn; mã 2: đầu vào không đạt hợp đồng; mã 3: lỗi chạy/đọc/ghi được grep báo khác nhóm không khớp.

Không dùng script này để nhận token qua đối số hoặc tìm rồi in bí mật thật. Nó minh họa cách giữ dữ liệu thành đối số và kiểm tra hợp đồng. Cơ chế bảo vệ bí mật phải được chọn riêng theo công cụ xác thực thực tế.

### Tạo dữ liệu mẫu

Trong thư mục lab đã tạo:

```bash
printf '%s\n' \
  'INFO ready' \
  'literal a.b' \
  'axb' \
  'option --help' \
  'literal $(hostname)' \
  'literal a.b again' > "$lab_secure_dir/input file.txt"
```

Tệp có sáu dòng. Dòng 5 chứa chuỗi literal do nháy đơn giữ nguyên, không chạy hostname. Không dùng mẫu này với dữ liệu lấy từ dịch vụ thật đang chứa thông tin đăng nhập.

### Nội dung script

```bash
cat > "$lab_secure_dir/literal-search.sh" <<'BASH_SCRIPT'
#!/bin/bash

lab_usage() {
    printf 'Cach dung: bash %s FILE MAX_LINES LITERAL_TEXT\n' "$0" >&2
}

if (( $# != 3 )); then
    lab_usage
    exit 2
fi

lab_input=$1
lab_limit_raw=$2
lab_literal=$3

if [[ -z $lab_input || ! -f $lab_input || ! -r $lab_input ]]; then
    printf '%s\n' 'FILE phai la tep thuong doc duoc' >&2
    exit 2
fi

if [[ ! $lab_limit_raw =~ ^[0-9]{1,4}$ ]]; then
    printf '%s\n' 'MAX_LINES phai gom 1..4 chu so thap phan' >&2
    exit 2
fi

lab_limit=$((10#$lab_limit_raw))
if (( lab_limit < 1 || lab_limit > 1000 )); then
    printf '%s\n' 'MAX_LINES phai nam trong 1..1000' >&2
    exit 2
fi

if [[ -z $lab_literal ]] || (( ${#lab_literal} > 128 )); then
    printf '%s\n' 'LITERAL_TEXT phai co 1..128 ky tu' >&2
    exit 2
fi

if [[ $lab_literal == *$'\n'* || $lab_literal == *$'\r'* ]]; then
    printf '%s\n' 'LITERAL_TEXT khong duoc co CR hoac newline' >&2
    exit 2
fi

lab_options=(--color=never -F -n -m "$lab_limit")

if grep "${lab_options[@]}" -e "$lab_literal" -- "$lab_input"; then
    exit 0
else
    lab_grep_rc=$?
    if (( lab_grep_rc == 1 )); then
        printf '%s\n' 'Khong co dong khop trong lan tim nay' >&2
        exit 1
    fi
    printf '%s\n' 'Khong hoan thanh lan tim kiem' >&2
    exit 3
fi
BASH_SCRIPT
```

Đối số được nhận và sử dụng như dữ liệu, không ghép vào mã shell. Tùy chọn `-F`, `-e` và `--` giải quyết ba điểm khác nhau: literal, vị trí mẫu, và kết thúc options trước tên tệp.

Lệnh kiểm tra thuộc tính tệp không khóa nó. Nếu quyền/tệp đổi giữa kiểm tra và mở, grep vẫn có thể báo lỗi; nhánh trạng thái xử lý kết quả thực đó. Symlink tới một tệp thường có thể qua `-f` theo quy tắc Bash; script không tuyên bố chỉ đọc trong một cây bị giới hạn do người quản trị chọn.

Giới hạn -m khiến grep có thể dừng sau đủ số dòng khớp. Vì vậy script không được quảng bá là đã quét mọi byte của tệp hoặc đã phát hiện mọi lỗi xảy ra sau điểm dừng. Hợp đồng là lấy tối đa số dòng khớp cần, không kiểm toán tính đầy đủ của toàn nguồn.

### Kiểm tra cú pháp và các trường hợp có kết quả biết trước

```bash
bash -n "$lab_secure_dir/literal-search.sh" &&
  bash "$lab_secure_dir/literal-search.sh" \
    "$lab_secure_dir/input file.txt" 2 'a.b'
```

Hai dòng stdout là:

```text
2:literal a.b
6:literal a.b again
```

Dòng axb không được chọn. Tệp có dấu cách vẫn là một đối số.

Các lần thử khác:

```bash
bash "$lab_secure_dir/literal-search.sh" \
  "$lab_secure_dir/input file.txt" 1 '--help'

bash "$lab_secure_dir/literal-search.sh" \
  "$lab_secure_dir/input file.txt" 1 '$(hostname)'

bash "$lab_secure_dir/literal-search.sh" \
  "$lab_secure_dir/input file.txt" 1 'NO_MATCH_IN_FIXTURE'

bash "$lab_secure_dir/literal-search.sh" \
  "$lab_secure_dir/input file.txt" '2+2' 'a.b'
```

| Lần thử | Kết quả dự kiến | Mã |
| --- | --- | ---: |
| `1 '--help'` | Chọn dòng 4, không hiện trợ giúp grep | 0 |
| `1 '$(hostname)'` | Chọn dòng 5 như text, không thực thi nó | 0 |
| `1 'NO_MATCH_IN_FIXTURE'` | Không có stdout dữ liệu khớp | 1 |
| `'2+2' 'a.b'` | Từ chối chuỗi MAX_LINES trước số học | 2 |

Lưu `$?` ngay sau từng lần chạy nếu cần xác nhận mã, trước khi printf hay một lệnh khác thay nó. Khi không đủ ba đối số, script chỉ in hướng dẫn không chứa mẫu rồi trả 2.

Truyền `''` làm mẫu cũng bị từ chối; nếu không kiểm tra, một mẫu grep rỗng có thể chọn mọi dòng. Giá trị 0008 được chuyển thành 8 sau khi kiểm tra; 0000 hoặc 1001 bị từ chối vì miền giá trị.

`bash -n` chỉ kiểm tra cú pháp; không chứng minh mọi chính sách đúng. Các lần chạy dữ liệu nhỏ giúp đối chiếu hành vi đã mô tả. Dùng trường hợp phải khớp, không khớp, dấu cách và tùy chọn giả để quan sát từng ranh giới, không cần thử trên dữ liệu sản xuất.

## 13. Thói quen chẩn đoán phù hợp với từng loại dữ liệu

Một cách quan sát đúng phụ thuộc giá trị đang xem có nhạy cảm không:

| Cần kiểm tra | Với dữ liệu giả/không nhạy cảm | Với bí mật thật |
| --- | --- | --- |
| Số đối số và ranh giới | Hàm lab_args hoặc mảng mẫu | Tránh in từng giá trị |
| Trường bắt buộc đã có | Có thể in nhãn và trạng thái | Chỉ in có/không hoặc mã lỗi phù hợp |
| Cú pháp script | `bash -n` | Không cần nạp bí mật để kiểm tra cú pháp |
| Đường đi của lệnh | Trace trên dữ liệu giả | Không trace vùng mở rộng bí mật |
| Quyền tệp | `stat` cho mode, owner, đích đã xác minh | Không cat nội dung chỉ để kiểm tra quyền |
| Kết quả gọi công cụ | Mã status và thông báo đã chọn | Không dump toàn request/response nếu có xác thực |

Các công cụ phân tích tĩnh có thể giúp tìm thiếu quote hoặc cách dùng biến đáng ngờ, nhưng cảnh báo cần được đọc theo ngữ cảnh. Một dòng đã quote đúng vẫn có thể chọn sai tệp, sai URL hoặc tiết lộ dữ liệu qua stdout.

Khi một lỗi chỉ xảy ra với đầu vào lạ, xây lại một mẫu giả giữ **cấu trúc** cần thử: dấu cách, quote, newline hoặc dấu gạch đầu. Không sao nguyên token thật vào báo cáo lỗi rồi thay một vài ký tự và coi là đã ẩn đủ.

Không tạo một hàm escape “an toàn tuyệt đối” rồi dùng cho mọi nơi. Kiểu của từng vị trí nhận cần được thể hiện trong mã: literal cho grep, trường số đã kiểm tra cho số học, tham số riêng cho lệnh và định dạng chính thức cho dữ liệu cấu trúc.

## 14. Những hiểu nhầm cần tránh

| Nhận định | Vì sao chưa đủ hoặc sai |
| --- | --- |
| Đã quote nên mọi đầu vào đều hợp lệ | Quote giữ đối số, không kiểm tra miền giá trị hay quyền |
| Thêm -- là ngăn mọi injection | Nó chỉ kết thúc options theo công cụ hỗ trợ; không tắt regex hay parse lại |
| Giá trị chứa semicolon nên luôn chạy lệnh | Trong mở rộng thông thường nó vẫn là dữ liệu; parse lại mới thêm lớp diễn giải |
| Dùng -F rồi khỏi quote | Bash có thể xử lý biến trước khi grep nhận được |
| declare -i là xác minh số | Nó đánh giá số học, không giới hạn đầu vào vào chữ số cho phép |
| Đã read -s là không thể lộ token | Echo chỉ là một kênh; trace, argv, log, tệp vẫn cần kiểm soát |
| Env an toàn hơn mọi cách truyền khác | Nó có cơ chế quan sát và kế thừa; cần theo giao diện công cụ và quyền |
| chmod sau ghi là đủ | Dữ liệu có thể đã tồn tại với quyền không phù hợp trước khi đổi |
| Unset hoặc rm xóa sạch mọi dấu vết | Không gỡ các bản sao trước đó hoặc cam kết hủy mọi byte lưu trữ |
| Script chạy với sudo sẽ đúng hơn | Quyền cao không sửa quoting và có thể làm tác dụng lỗi lớn hơn |

Giải quyết đúng vấn đề ở lớp gây ra nó. Một lỗi ranh giới đối số cần sửa cách truyền; một giá trị ngoài phạm vi cần bị từ chối; một token đã lộ cần xử lý thông tin xác thực và các nơi lưu, không chỉ thêm dấu nháy vào lệnh cũ.

## 15. Bài thực hành và hướng đối chiếu

### Đề bài

Chỉ dùng dữ liệu lab và chuỗi giả.

1. Tạo mảng có ba phần tử: đường dẫn có dấu cách, chuỗi `*.conf` và chuỗi rỗng. Chứng minh hàm lab_args nhận ba đối số khi truyền qua @ có quote.
2. Giải thích vì sao quote mẫu `a.b` không đủ để grep tìm literal, và vì sao mẫu `--help` cần được chỉ rõ bằng -e khi phù hợp.
3. Kiểm tra số lần thử theo hợp đồng 1–10. Nêu kết quả cho 08, 00, 11 và 2+2.
4. Với nhãn report-01, dùng regex kỹ thuật đã cho. Có được tự xem nhãn đạt regex là một đường dẫn đích được phép xóa không?
5. Tạo tệp token giả dưới thư mục mktemp với umask 077, chỉ xem quyền và không in nội dung. Vì sao umask không chữa quyền của tệp đã tồn tại?
6. Chạy literal-search với đường dẫn có dấu cách, mẫu a.b và giới hạn 2. Xác định dòng được chọn, không khớp và status.
7. Nếu read -s xong rồi bật set -x trước khi gọi công cụ có token ở đối số, giá trị có thể lộ ở đâu?
8. Một token thật đã được commit rồi xóa khỏi bản script hiện tại. Nêu bước xử lý quan trọng mà việc sửa script chưa làm được.

### Hướng đối chiếu

**Câu 1:** `"${array[@]}"` giữ ba đối số và phần tử rỗng. `"${array[*]}"` ghép thành một chuỗi nên khác ý định. Không cần tạo các đường dẫn thật để kiểm tra ranh giới.

**Câu 2:** Quote là lớp Bash, còn dấu chấm là toán tử regex của grep nếu chưa dùng -F hoặc escape theo chế độ tương ứng. -e chọn vị trí đối số mẫu; -- bảo vệ danh sách operand theo khả năng của chương trình, không tự tắt mọi ngôn ngữ mẫu.

**Câu 3:** 08 thành số thập phân 8 và đạt miền; 00 và 11 bị từ chối theo miền; 2+2 bị từ chối theo hình thức trước khi vào số học. Không dùng integer attribute như một phép xác minh thay thế.

**Câu 4:** Không. Regex chỉ kiểm tra định dạng nhãn theo chính sách đã mô tả. Quyền thao tác một đối tượng filesystem, vị trí thật, symlink và mục đích xóa là các yêu cầu khác.

**Câu 5:** Quyền mới được xác định lúc tạo theo cơ chế tạo tệp/mask và cấu hình liên quan; umask không chạy lại trên các đối tượng cũ. Dữ liệu lab phải là giả, và quyền của thư mục cha cũng cần phù hợp.

**Câu 6:** Dòng 2 và 6 khớp literal a.b; axb không khớp. Status là 0. Mẫu không có trong tệp trả 1; MAX_LINES không đạt hợp đồng trả 2 theo script mẫu.

**Câu 7:** Xtrace có thể ghi đối số đã mở rộng; giá trị cũng có thể xuất hiện trong thông tin tiến trình, log của công cụ hoặc hệ thống ghi phiên theo quyền/cấu hình. Nhập im lặng không ngăn các kênh sau đó.

**Câu 8:** Cần thu hồi/đổi token theo hệ thống sở hữu và đánh giá phạm vi lộ; bản cũ có thể còn trong lịch sử/bản sao. Xóa khỏi một phiên bản hiện tại không tự làm token cũ hết hiệu lực.

### Tiêu chí hoàn thành

Người học thể hiện rõ ranh giới đối số, loại cú pháp của chương trình nhận và hợp đồng từng trường. Dữ liệu không bị phân tích lại như shell code; số được xác minh trước số học; bí mật không bị in chỉ để chứng minh biến đã có.

Trong script quản trị Ubuntu, tính dễ kiểm chứng đến từ các giá trị được biểu diễn rõ và kênh truyền được chọn đúng. Dấu nháy là một phần quan trọng của việc đó, đi cùng kiểm tra đầu vào và kiểm soát nơi thông tin xuất hiện trong suốt lần chạy.