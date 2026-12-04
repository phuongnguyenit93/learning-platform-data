# Chế độ nhập theo dòng và chế độ nhập ký tự

Khi một script hỏi `Tên người dùng:`, bạn thường gõ cả một dòng rồi nhấn **Enter**. Nhưng nếu chương trình cần phản ứng ngay khi nhấn `q` để thoát, phím mũi tên để di chuyển hoặc một nút bấm trong giao diện terminal, việc đợi Enter sẽ khiến trải nghiệm sai ý định. Sự khác biệt này liên quan tới **chế độ nhập theo dòng (canonical/line mode)** và **chế độ nhập không theo dòng (noncanonical/character-oriented mode)**, cùng cách shell và hệ điều hành tiếp nhận dữ liệu từ terminal.

Trong chương **Tương tác terminal** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giải thích cách một terminal phân phối byte/ký tự tới tiến trình, cách Bash đọc từng dòng hoặc nhận phím nhanh, cách PowerShell dùng `Read-Host` hoặc `[Console]::ReadKey()`, và vì sao những chương trình giống nhau có thể hoạt động khác giữa terminal tương tác, IDE, SSH, WSL, CI/CD và stdin được chuyển hướng.

Mục tiêu học tập:

- Phân biệt **dòng nhập đã được chỉnh sửa** với **những byte được chuyển ngay khi có input**, không nhầm với từng lần nhấn phím vật lý.
- Hiểu vai trò của **line discipline**, `ICANON`, `ECHO`, `ISIG` và các tham số `VMIN`/`VTIME` trên POSIX terminal.
- Dùng Bash `read -r`, `IFS= read -r`, `read -n`, `read -N`, `read -s`, `read -t` và `stty` đúng ngữ cảnh.
- Phân biệt **stdin** với **controlling terminal** và xử lý đường ống/EOF/không có TTY.
- Biết cách khôi phục chế độ terminal sau khi thoát, bị ngắt hoặc gặp lỗi, tránh để terminal mất echo.
- Phân biệt chế độ noncanonical với **raw mode** và các chuỗi escape của phím điều hướng.
- Viết tương tác PowerShell phù hợp host và nhận ra giới hạn của `Read-Host`, `ReadKey`, encoding và redirect.
- Thiết kế CLI có chế độ tương tác lẫn không tương tác, ưu tiên an toàn khi tự động hóa và kiểm thử.

## 1. Một phím được nhấn đi qua những lớp nào?

Nhập ký tự không chỉ là đọc dữ liệu từ một tệp. Trong terminal tương tác, có nhiều lớp xử lý:

```text
Bàn phím / bộ giả lập terminal
        |
        v
Phím -> byte hoặc chuỗi escape qua terminal/PTY
        |
        v
Line discipline của hệ điều hành (Unix TTY/PTY)
    - canonical input?
    - echo?
    - xử lý tín hiệu?
        |
        v
stdin / file descriptor / API console của chương trình
        |
        v
Thư viện nhập hoặc lệnh read / Read-Host / ReadKey
        |
        v
Logic ứng dụng: chờ cả dòng hay phản ứng ngay?
```

Với POSIX terminal, **canonical mode** thường đệm và chỉnh sửa input thành **dòng** trước khi đưa cho tiến trình. **Noncanonical mode** bỏ yêu cầu phải hoàn tất dòng; tiến trình có thể nhận dữ liệu sớm hơn, theo ngưỡng và timeout được cấu hình.

Không phải mọi tầng này tồn tại giống hệt trên Windows. PowerShell có thể chạy trên Windows Console/ConPTY, Terminal, VS Code, SSH hoặc các host khác nhau. Vì thế cần tách **ngữ nghĩa mong muốn của ứng dụng** khỏi **API thực sự được nền tảng cung cấp**.

## 2. Canonical mode: người dùng soạn một dòng trước khi gửi

Trong cấu hình terminal Unix thông dụng, chế độ canonical:

1. Người dùng gõ `Linh`, có thể xóa ký tự bằng Backspace.
2. Terminal/line discipline xử lý một số phím chỉnh sửa và echo tùy cài đặt.
3. Khi người dùng nhấn Enter, **dòng hoàn chỉnh** được chương trình đọc qua stdin.
4. Lệnh đọc dữ liệu nhìn thấy một dòng có dấu kết thúc dòng theo quy ước, không phải từng sự kiện vật lý riêng.

Ví dụ Bash:

```bash
#!/usr/bin/env bash

printf 'Nhập tên rồi Enter: ' >&2
IFS= read -r name
status=$?

if (( status != 0 )); then
    printf 'Không nhận được một dòng đầy đủ\n' >&2
    exit 1
fi

printf 'Xin chào, <%s>\n' "$name"
```

Ở đây `read` đợi một dòng từ **stdin**; bản thân nó không nhất thiết đọc từ bàn phím. Nếu stdin là tệp hoặc pipe, dữ liệu đến từ đó.

Các phím Backspace, Ctrl+U hoặc Ctrl+D có hành vi khác nhau theo cấu hình line discipline và thư viện/host. Không giả định mọi terminal trên mọi OS áp dụng cùng bảng phím chỉnh sửa.

## 3. Chế độ nhập theo dòng không đồng nghĩa với lệnh `read`

**Line mode** mô tả cách terminal cấp dữ liệu. **`read`** là builtin của Bash để đọc từ file descriptor vào biến. Hai thứ liên quan nhưng không đồng nhất.

Ví dụ có thể dùng `read` mà không có terminal:

```bash
printf 'alpha\nbeta\n' |
while IFS= read -r line; do
    printf 'Đã đọc: <%s>\n' "$line"
done
```

Kết quả:

```text
Đã đọc: <alpha>
Đã đọc: <beta>
```

Đây là dữ liệu từ **pipe**, không có phím Enter được nhấn trong lúc chạy. Tương tự, `read` từ tệp sẽ chờ ký tự kết thúc dòng hoặc EOF theo quy tắc đọc, không phải chờ một sự kiện người dùng.

Một lời gọi tương tác nên xác định **nguồn input nào được phép**: stdin từ pipeline, controlling terminal, hoặc một tham số CLI đã được cung cấp. Việc có dấu nhắc trên màn hình không tự chuyển hướng `read` sang bàn phím.

## 4. Bash `IFS= read -r`: giữ nguyên nội dung dòng

Mẫu Bash:

```bash
IFS= read -r line
```

thường hữu ích khi muốn giữ nội dung dòng:

- `IFS=` tạm đặt giá trị của `IFS` là rỗng cho lệnh `read`, tránh việc xử lý khoảng trắng đầu/cuối theo cách tách từ mặc định.
- `-r` yêu cầu Bash không sử dụng backslash để escape ký tự tiếp theo trong `read`.
- `line` là tên biến nhận nội dung, còn ký tự newline dùng để kết thúc dòng thường không nằm trong biến.

Thử:

```bash
printf '  C:\\Temp\\work  \n' |
while IFS= read -r line; do
    printf 'Giữ nguyên: <%s>\n' "$line"
done
```

Việc bỏ `-r` có thể làm backslash mang ý nghĩa escape hoặc nối dòng trong những tình huống nhất định. Với **dữ liệu văn bản đầu vào**, nên mặc định dùng `read -r` trừ khi bạn thực sự muốn cơ chế xử lý backslash.

`read` vẫn là công cụ **đọc văn bản**: biến Bash không thể giữ byte NUL, và dữ liệu nhị phân tùy ý cần công cụ đọc byte/format thích hợp.

## 5. EOF, dòng cuối không có newline và Ctrl+D

Trong terminal Unix canonical, Ctrl+D thường được cấu hình như ký tự đặc biệt yêu cầu kết thúc input/EOF; hành vi còn phụ thuộc liệu người dùng đã gõ dữ liệu trong dòng đang chỉnh sửa hay chưa.

Trong file/pipe, EOF là khi không còn dữ liệu. Một vòng đọc dòng thuần:

```bash
while IFS= read -r line; do
    printf '<%s>\n' "$line"
done < input.txt
```

có thể bỏ qua **dòng cuối có nội dung nhưng không kết thúc bằng newline**, vì `read` có thể trả trạng thái khác 0 khi gặp EOF sau khi đã nhận dữ liệu.

Mẫu Bash/POSIX phổ biến để xử lý cả dòng cuối:

```bash
while IFS= read -r line || [[ -n $line ]]; do
    printf '<%s>\n' "$line"
done < input.txt
```

`[[ ... ]]` là cú pháp Bash. Trong POSIX `sh`, thay phần kiểm tra bằng `[ -n "$line" ]`; cần chú ý việc `read` và các trạng thái biến khi EOF trong shell đích.

**Không nhầm EOF với dấu xuống dòng.** Newline kết thúc một bản ghi dòng; EOF báo nguồn dữ liệu không còn byte. Ctrl+D không nhất thiết gửi ký tự `^D` vào chuỗi ứng dụng nhận, nhất là khi line discipline xử lý nó.

## 6. `-t 0` và `[ -t 0 ]`: stdin có phải terminal không?

Bash cung cấp phép thử:

```bash
if [[ -t 0 ]]; then
    printf 'stdin đang nối với terminal\n' >&2
else
    printf 'stdin không phải terminal\n' >&2
fi
```

`0` là file descriptor stdin. Phép thử này **không có nghĩa dữ liệu đã có sẵn để đọc**, chỉ cho biết stdin có nối đến thiết bị terminal hay không.

Trong POSIX `sh`, nhiều môi trường hỗ trợ `[ -t 0 ]` qua `test`, nhưng khả năng/tùy chọn thực tế cần xác minh nếu bạn viết script cho hệ cực tối giản.

Ví dụ so sánh:

```bash
# Terminal tương tác (khi stdin thật sự là TTY):
bash ./ask-name.sh

# Pipe vào stdin:
printf 'Linh\n' | bash ./ask-name.sh

# Chuyển hướng tệp:
bash ./ask-name.sh < names.txt
```

Trong hai trường hợp cuối, `read` vẫn nhận nội dung nhưng **không phải từ bàn phím**. Đây là một yếu tố thiết kế quan trọng cho công cụ vừa tương tác vừa chạy tự động.

## 7. Noncanonical mode: không cần Enter mới có input

Trên POSIX TTY, khi cờ `ICANON` bị tắt, input **không còn phải đợi đủ một dòng** mới được chuyển tới chương trình. Chế độ này phù hợp khi menu nhận `y`/`n` ngay, khi xử lý phím mũi tên hoặc trong ứng dụng màn hình toàn phần.

Nhưng **nhập ký tự không đồng nghĩa mỗi lần nhấn phím = một byte**. Một ký tự Unicode có thể dùng nhiều byte UTF-8; phím mũi tên có thể phát chuỗi escape; một lần đọc cũng có thể trả nhiều byte. Terminal tạo ra **luồng dữ liệu**, không tự cung cấp sự kiện KeyDown/KeyUp đa nền tảng.

| Hành vi | Canonical | Noncanonical |
| --- | --- | --- |
| Cần hoàn thành dòng để cấp input? | Thường có | Không |
| Chỉnh sửa dòng bằng line discipline? | Thường có | Không theo cơ chế canonical |
| Có thể đọc byte trước Enter? | Không theo cách đọc canonical thông thường | Có |
| Bảo đảm một byte bằng một phím? | Không | Không |
| Echo/phát tín hiệu là quyết định riêng? | Có | Có |

## 8. `ICANON`, `ECHO` và `ISIG` là ba cài đặt khác nhau

Trong POSIX terminal:

- **`ICANON`** điều khiển việc gom và chỉnh sửa input theo dòng.
- **`ECHO`** điều khiển việc terminal tự hiển thị lại ký tự nhập.
- **`ISIG`** điều khiển việc xử lý các ký tự đặc biệt có thể sinh tín hiệu như `SIGINT`.

Tắt `ICANON` **không tự tắt `ECHO` hoặc `ISIG`**. Bạn có thể đọc ký tự ngay mà vẫn thấy echo, hoặc Ctrl+C vẫn gửi tín hiệu.

Ngược lại, chế độ đọc một dòng **không echo** phù hợp nhập bí mật nhưng không nhất thiết phải tắt canonical input. Ba nhu cầu khác nhau:

1. Nhập cả dòng và cho phép chỉnh sửa.
2. Nhập cả dòng nhưng không hiện nội dung nhạy cảm.
3. Nhận input trước khi nhấn Enter.

Không gọi chung cả ba là “raw mode”.

## 9. Quan sát terminal bằng `stty` trước khi chỉnh sửa

Trên Unix-like, `stty` thường xem/thay đổi thiết lập của terminal nối với **stdin**:

```bash
stty -a
```

Bạn có thể thấy `icanon`/`-icanon`, `echo`/`-echo`, `isig`/`-isig` và các trường `min`, `time`. Cách hiển thị tùy Linux, macOS/BSD và driver TTY.

Lưu một trạng thái có thể khôi phục:

```bash
old_settings=$(stty -g) || exit 1
printf 'Đã lưu cấu hình terminal\n' >&2
```

`stty -g` xuất biểu diễn trạng thái terminal có thể dùng lại trong cùng môi trường. Nếu stdin là pipe hoặc tệp, `stty -g` thường lỗi vì **không có terminal**. Hãy kiểm tra `[[ -t 0 ]]` trước khi áp dụng.

**Quan trọng:** `stty` thay đổi trạng thái terminal thực tế; nếu script thoát mà không khôi phục, các lệnh sau trong phiên tương tác có thể bị ảnh hưởng.

## 10. `stty -icanon min 1 time 0` có ý nghĩa gì?

Trên POSIX TTY, một cấu hình nhập nhanh:

```bash
stty -icanon min 1 time 0
```

- `-icanon`: bỏ yêu cầu phải nhập đủ một dòng.
- `min 1`: đặt ngưỡng liên quan tới số byte tối thiểu cần nhận trong một lần đọc noncanonical.
- `time 0`: đặt bộ đếm thời gian về 0; `VTIME` thường tính theo **1/10 giây**.

Khi `VMIN=1` và `VTIME=0`, việc đọc từ TTY thường chờ cho đến khi có ít nhất một byte. Một syscall có thể trả **nhiều byte**, không có quy tắc một lần đọc tương ứng một phím.

**Không chạy `stty -icanon` rồi bỏ phiên terminal ở trạng thái ấy.** Phải lưu trạng thái cũ và có cơ chế khôi phục ngay cả khi hàm gặp lỗi hoặc người dùng hủy.

## 11. `VMIN` và `VTIME`: quy tắc đọc khác timer toàn chương trình

Trong noncanonical mode, POSIX mô tả các trường hợp điển hình:

| `VMIN` | `VTIME` | Hành vi đọc thường gặp |
| ---: | ---: | --- |
| `0` | `0` | Không chờ, trả các byte sẵn có hoặc không có byte |
| `0` | Lớn hơn 0 | Chờ byte tới trong một khoảng thời gian, rồi có thể trả 0 byte |
| Lớn hơn 0 | `0` | Đợi ngưỡng byte phù hợp với lời gọi |
| Lớn hơn 0 | Lớn hơn 0 | Timer giữa các byte sau byte đầu, theo quy tắc driver |

`VTIME` không phải đồng hồ deadline tổng thể cho một workflow; nó ảnh hưởng cơ chế đọc noncanonical của terminal. Nếu ứng dụng cần giới hạn thời gian nghiêm ngặt, sử dụng `select`/`poll` hoặc API event loop/timeout có hợp đồng rõ.

## 12. Bash `read -n 1`: nhận input trước Enter

Bash hỗ trợ tùy chọn **không thuộc POSIX**:

```bash
#!/usr/bin/env bash

if [[ ! -t 0 ]]; then
    printf 'ERROR: stdin không phải TTY\n' >&2
    exit 2
fi

printf 'Nhấn y/n (không cần Enter): ' >&2
if IFS= read -r -n 1 answer; then
    printf '\n' >&2
    case $answer in
        y|Y) printf 'Đồng ý\n' ;;
        n|N) printf 'Từ chối\n' ;;
        *) printf 'Phím không hỗ trợ: <%s>\n' "$answer" >&2 ;;
    esac
else
    printf '\nKhông nhận được phím hợp lệ\n' >&2
    exit 1
fi
```

Với stdin là terminal, Bash `read -n 1` có thể nhận dữ liệu trước Enter nhờ cách Bash xử lý nhập khi đọc. **Không cần tự gọi `stty -icanon`** chỉ để thực hiện ví dụ này.

Lưu ý: `-n` là tùy chọn Bash, không phải tùy chọn POSIX `read`. Đọc ký tự Unicode, escape sequences hoặc phím đặc biệt đòi hỏi kiểm tra thêm; `read` không phải API sự kiện phím hoàn chỉnh.

## 13. `read -n` khác `read -N` thế nào?

Trong Bash, hai cờ có mục đích khác nhau:

- `read -n N` có thể trả sau khi nhận **tối đa N ký tự**, hoặc sớm hơn ở dấu phân cách/kết thúc đầu vào theo quy tắc `read`.
- `read -N N` hướng đến đọc **đúng N ký tự** theo ngữ nghĩa Bash (trừ EOF hoặc timeout); các dấu phân cách không khiến nó hoàn tất sớm theo cách `-n`.

Ví dụ khi đang đọc từ dòng đầu vào có dấu newline:

```bash
printf 'ab\ncd' | {
    IFS= read -r -n 4 a
    printf 'read -n 4: <%s>\n' "$a"
}

printf 'ab\ncd' | {
    IFS= read -r -N 4 b
    printf 'read -N 4: <%s>\n' "$b"
}
```

`-N 4` có thể đưa **newline** vào biến trong những điều kiện phù hợp, còn `-n 4` không được thiết kế để ép đọc vượt qua dấu phân cách như thế. Mỗi pipeline chạy trong bối cảnh riêng, không dùng biến `a`/`b` bên ngoài nhóm để suy luận kết quả.

**Đọc ký tự không đồng nghĩa đọc byte:** khi làm việc với UTF-8, ký tự hiển thị có thể gồm nhiều code point/byte. Một số trường hợp như combining mark hay emoji phức hợp cần parser/chương trình xử lý Unicode thích hợp.

## 14. Bash `read -s`: không hiển thị ký tự nhập

Khi cần một giá trị không nên hiện trên terminal, Bash có `-s` (*silent*):

```bash
#!/usr/bin/env bash

if [[ ! -t 0 ]]; then
    printf 'ERROR: không hỏi bí mật khi stdin không là TTY\n' >&2
    exit 2
fi

if IFS= read -r -s -p 'Nhập mã thử nghiệm: ' secret; then
    printf '\nĐã nhận %d ký tự (không in giá trị)\n' "${#secret}"
else
    printf '\nKhông đọc được input\n' >&2
    exit 1
fi

unset secret
```

Trong ví dụ, `-s` ngăn Bash hiển thị ký tự mà người dùng gõ **khi đọc từ terminal**; chương trình vẫn thường đợi Enter, vì `-s` không đồng nghĩa `-n` hoặc raw mode.

`-p` hiển thị prompt trong trường hợp tương tác phù hợp; prompt của Bash `read` thường gửi đến stderr. Chuỗi được lưu trong biến shell, **không tự trở thành bí mật đã mã hóa**. Không in giá trị lên stdout/stderr, không bật trace `set -x` và không truyền secret qua đối số CLI nếu có API nhận bí mật an toàn hơn.

Trong ứng dụng thực, nên dùng giao diện nhập mật khẩu chuyên dụng, cơ chế secret manager hoặc API thư viện. Đừng coi `unset` là bằng chứng chắc chắn nội dung nhạy cảm đã bị xóa khỏi mọi vùng nhớ.

## 15. Kết hợp `-n 1` với `-s` cho menu một phím

Khi muốn menu chỉ nhận một lựa chọn và **không echo phím**:

```bash
#!/usr/bin/env bash

[[ -t 0 ]] || {
    printf 'ERROR: chỉ chạy chế độ này trên terminal\n' >&2
    exit 2
}

printf 'Nhấn [y] đồng ý hoặc [n] hủy: ' >&2
if IFS= read -r -s -n 1 choice; then
    printf '\n' >&2
    case $choice in
        y|Y) printf 'accepted\n' ;;
        n|N) printf 'cancelled\n' ;;
        *) printf 'unknown choice\n' >&2; exit 2 ;;
    esac
else
    printf '\nĐã hủy hoặc không nhận được phím\n' >&2
    exit 1
fi
```

Đây là một **lựa chọn điều khiển giao diện**, không phải cơ chế xác thực người dùng. Phải phân biệt `choice=''` do EOF/timeout/signal với phím hợp lệ và bảo đảm không tiếp tục hành động nguy hiểm nếu input không rõ ràng.

Với menu chứa nhiều lựa chọn, hỗ trợ điều hướng và phím đặc biệt, nên dùng thư viện TUI thay vì nối nhiều lần `read -n 1` mà không quản lý trạng thái terminal.

## 16. Bash `read -t`: tránh đợi input vô hạn

Trong script tương tác, đôi khi người dùng không phản hồi. Bash hỗ trợ timeout:

```bash
#!/usr/bin/env bash

[[ -t 0 ]] || {
    printf 'ERROR: stdin không tương tác\n' >&2
    exit 2
}

printf 'Nhập mã xác nhận trong 5 giây: ' >&2
if IFS= read -r -t 5 answer; then
    printf 'Đã nhận: <%s>\n' "$answer"
else
    status=$?
    printf '\nKhông có dòng hoàn chỉnh (mã %s)\n' "$status" >&2
    exit 1
fi
```

`-t` là **tùy chọn Bash**, không thuộc POSIX `read`. Khi timeout, Bash có thể trả trạng thái khác 0 (theo tài liệu Bash, trạng thái do timeout thường lớn hơn 128). Nhưng trạng thái không thành công có thể đến từ EOF hoặc những ngắt khác; đừng chỉ dựa trên một con số để suy ra nguyên nhân trên mọi nền tảng.

`read -t` không phải deadline cho mọi ứng dụng: với input từ tệp thông thường hoặc tương tác phức tạp có thể có hành vi khác; hãy kiểm tra nguồn input và những điều kiện của Bash phiên bản đích.

Với xác nhận hành động nguy hiểm, **hết giờ = hủy theo mặc định**, không tự coi không có câu trả lời là `yes`.

## 17. Noncanonical chưa phải raw mode

Raw mode thường ám chỉ việc tắt **nhiều** chế độ xử lý của terminal, không chỉ `ICANON`. Chẳng hạn, cách triển khai `stty raw` trên các hệ phổ biến có thể tắt một số xử lý tín hiệu, echo, chuyển đổi newline, ký tự đặc biệt hoặc các cờ đầu vào/đầu ra.

So sánh:

| Mục tiêu | Cách tiếp cận |
| --- | --- |
| Đọc theo dòng và cho phép chỉnh sửa | Giữ chế độ canonical |
| Đọc một ký tự trước Enter | Dùng `read -n 1` hoặc noncanonical có quản lý |
| Không echo khi đọc dòng | `read -s` hoặc API nhập bí mật |
| Tự xử lý byte/phím điều hướng đầy đủ | Thư viện TUI/console, raw mode có kiểm soát |

**Tránh `stty raw` trong script chỉ cần một lựa chọn `y/n`**: bạn phải tự xử lý thêm những hành vi đã bị vô hiệu hóa như Ctrl+C, newline, echo và các chuỗi escape. Nếu ứng dụng không hoàn nguyên đúng trạng thái, terminal có thể rơi vào chế độ khó sử dụng.

Không mặc định raw mode vô hiệu hóa hoàn toàn mọi tầng xử lý ở terminal emulator: một số phím tắt bị terminal/OS xử lý trước khi byte tới ứng dụng.

## 18. Mẫu Bash quản lý `stty` bằng `trap EXIT`

Ví dụ sau chỉ dành cho **terminal Unix thực** và dùng một ký tự ASCII để minh họa:

```bash
#!/usr/bin/env bash

if [[ ! -t 0 ]]; then
    printf 'ERROR: cần stdin là TTY\n' >&2
    exit 2
fi

saved_tty=$(stty -g) || exit 1
restore_tty() {
    local status=$?
    trap - EXIT
    stty "$saved_tty" || printf 'WARNING: không khôi phục được TTY\n' >&2
    return "$status"
}

trap restore_tty EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

stty -icanon -echo min 1 time 0 || exit 1
printf 'Nhấn một ký tự ASCII để tiếp tục: ' >&2

if IFS= read -r -N 1 key; then
    printf '\nBạn đã chọn: <%s>\n' "$key"
else
    printf '\nKhông nhận được input\n' >&2
    exit 1
fi
```

Quy trình:

1. **Kiểm tra TTY trước**, để không đổi thiết lập của pipe/tệp.
2. **Lưu trạng thái cũ** bằng `stty -g`.
3. Đăng ký `trap EXIT` trước khi đổi sang noncanonical.
4. Khi kết thúc hoặc gặp lỗi thông thường, khôi phục trạng thái terminal.
5. Xem mã thoát của `read`, không mặc định luôn có input.

Mẫu này giữ `ISIG` theo cấu hình ban đầu, nên các ký tự tín hiệu như Ctrl+C thường vẫn có cơ chế xử lý của terminal. Nó **không chạy được cleanup nếu bị `SIGKILL`, mất điện hoặc bị chấm dứt ngoài cơ chế trap**. Nếu lệnh khôi phục thất bại, ứng dụng cần ghi cảnh báo; trong terminal người dùng có thể phải chạy lệnh `stty sane` để khôi phục các thiết lập phổ biến.

Lưu ý `stty sane` **không cam kết khôi phục mọi cài đặt tùy biến trước đó**. Vì vậy phương án đúng khi còn trạng thái đã lưu là `stty "$saved_tty"`, còn `stty sane` chỉ là cách cứu hộ khi không có snapshot.

## 19. Stdin khác controlling terminal `/dev/tty`

Một chương trình có thể nhận dữ liệu chính qua **stdin** nhưng vẫn muốn hỏi người vận hành qua **terminal điều khiển**:

```bash
cat data.txt | some_command
```

Nếu `some_command` gọi `read` từ stdin, nó sẽ đọc **dữ liệu trong pipe**, không hỏi người dùng. Điều đó có thể làm mất một phần dữ liệu hoặc khiến chương trình hiểu nhầm.

Trên Unix-like, khi tiến trình có controlling terminal, `/dev/tty` thường cung cấp đường dẫn để truy cập terminal đó **không phụ thuộc stdin**:

```bash
#!/usr/bin/env bash

if [[ ! -r /dev/tty ]]; then
    printf 'ERROR: không có terminal để hỏi xác nhận\n' >&2
    exit 2
fi

printf 'Nhấn Enter để tiếp tục: ' > /dev/tty
IFS= read -r reply < /dev/tty || {
    printf 'Không nhận được xác nhận\n' >&2
    exit 1
}
```

`/dev/tty` không nhất thiết có thể mở: CI, daemon, container không cấp PTY hoặc SSH không phân bổ TTY có thể **không có controlling terminal**.

**Không dùng `/dev/tty` như cách lách yêu cầu chạy không tương tác trong CI.** Nếu công cụ có thể chạy tự động, nên hỗ trợ tùy chọn CLI hoặc cơ chế input rõ ràng thay vì bí mật bật prompt.

## 20. Đọc từ TTY qua file descriptor riêng

Khi stdin là pipe nhưng vẫn có controlling terminal, Bash có thể mở một file descriptor dành riêng cho tương tác:

```bash
#!/usr/bin/env bash

# Chỉ chạy khi chắc chắn có controlling TTY.
exec 3<>/dev/tty || exit 2

printf 'Nhấn y/n tại terminal: ' >&3
if IFS= read -r -n 1 -u 3 key; then
    printf '\n' >&3
    case $key in
        y|Y) printf 'accepted\n' ;;
        n|N) printf 'cancelled\n' ;;
        *) printf 'invalid choice\n' >&2; exit 2 ;;
    esac
else
    printf '\nKhông nhận được phím\n' >&3
    exit 1
fi

exec 3>&-
```

`exec 3<>/dev/tty` mở descriptor `3` cho đọc/ghi, còn `read -u 3` đọc từ descriptor ấy. Cách này **không tiêu thụ dữ liệu stdin** vốn dành cho pipeline chính.

Giới hạn:

- `-u` là tùy chọn Bash, không thuộc POSIX `read`.
- Nếu script thoát sớm, OS sẽ đóng descriptor khi process kết thúc, nhưng trong function được source ở shell hiện tại có thể cần **cleanup đóng descriptor** rõ ràng.
- Terminal có thể echo input; nếu cần silent/key mode, phải phối hợp và khôi phục cấu hình **trên đúng descriptor** chứ không phải stdin pipe.
- Mở `/dev/tty` thất bại là tình huống bình thường ở môi trường tự động hóa; script phải có chính sách fallback hoặc báo lỗi.

Nếu nguồn stdin là dữ liệu máy đọc được, giữ **stdout cho kết quả**, prompt/chẩn đoán trên stderr hoặc trực tiếp terminal. Đừng đưa câu hỏi tương tác vào stdout nếu downstream đang parse JSON/CSV.

## 21. Phím mũi tên không phải một ký tự đơn giản

Nhiều terminal xterm-compatible mã hóa phím mũi tên bằng escape sequence. Ví dụ thường gặp:

| Phím | Chuỗi byte ví dụ trong một số terminal |
| --- | --- |
| Lên | `ESC [ A` |
| Xuống | `ESC [ B` |
| Phải | `ESC [ C` |
| Trái | `ESC [ D` |

Byte `ESC` có giá trị thập lục phân `1b`. Những chuỗi này **chỉ là ví dụ phổ biến**, không phải hợp đồng cho mọi terminal, cấu hình bàn phím hoặc chế độ ứng dụng.

Nếu bạn gọi `read -n 1`, lần đọc đầu có thể chỉ nhận **ESC**. Những byte `[` và `A` có thể đến sau; sự kiện “phím Lên” không được tự ghép thành một object.

Lại có thêm sự nhập nhằng: phím Esc thật cũng có thể gửi byte ESC, tương tự ký tự đầu tiên của escape sequence. Ứng dụng terminal muốn hỗ trợ phím đặc biệt thường cần **state machine, timeout giữa các byte, hiểu terminal capabilities** và xử lý chuỗi dài thay đổi theo môi trường.

**Không tự viết parser phím mũi tên dựa trên giả định mọi máy gửi đúng ba byte**. Với menu lớn, dùng thư viện `ncurses`/`curses` hoặc công cụ TUI phù hợp, có cơ chế terminal abstraction và cleanup.

## 22. Unicode, byte, code point và ký tự hiển thị

Giả sử người dùng nhập `é`. Nó có thể được biểu diễn bằng:

- Một Unicode code point đã ghép `U+00E9`, mã hóa UTF-8 thành nhiều byte.
- Hai code point: `e` và dấu sắc kết hợp `U+0301`.

Hai cách có thể **hiển thị gần như giống nhau** nhưng khác cách đếm/so sánh. Emoji cũng có thể gồm nhiều code point liên kết thành một grapheme cluster.

Vì vậy:

| Đơn vị | Ví dụ ý nghĩa |
| --- | --- |
| Byte | Thành phần dữ liệu truyền qua terminal/PTY |
| Unicode code point | Đơn vị ký tự trừu tượng như `U+00E9` |
| Grapheme cluster | Một ký tự người dùng nhìn thấy, có thể nhiều code point |
| Sự kiện phím | Hành động phần cứng/OS có thể không tương ứng một ký tự |

Đọc “1 ký tự” trong một API chưa chắc có nghĩa “1 grapheme” hoặc “1 lần nhấn phím”. Nếu ứng dụng cần nhập văn bản đa ngôn ngữ, hỗ trợ IME hoặc thao tác với emoji, ưu tiên **thư viện UI phù hợp** thay vì xử lý từng byte thủ công.

Quy tắc mã hóa và locale của shell cũng ảnh hưởng cách nó xử lý ký tự; cần kiểm tra môi trường đích, đặc biệt khi chạy qua SSH hoặc trong container chưa cấu hình locale UTF-8.

## 23. PowerShell `Read-Host`: nhập dòng qua giao diện host

Trong PowerShell:

```powershell
$name = Read-Host -Prompt 'Nhập tên'
Write-Output "Xin chào, <$name>"
```

`Read-Host` là **cmdlet giao tiếp với PowerShell host**, không phải bản sao từng chi tiết của Bash `read` hoặc POSIX `termios`. Trong terminal tương tác, người dùng thường nhập dòng rồi nhấn Enter, nhưng hành vi còn phụ thuộc host thực tế.

`Read-Host` có thể không khả dụng hoặc làm script đợi vô hạn khi chạy trong CI, service, background job hoặc host không hỗ trợ prompt. Với công cụ tự động hóa, tham số CLI và cấu hình là nguồn dữ liệu **chính**; chỉ hỏi tương tác khi thật sự có người vận hành.

## 24. PowerShell `[Console]::ReadKey()` nhận phím không đợi Enter

API .NET `[Console]::ReadKey()` nhận một phím trực tiếp trong console có hỗ trợ:

```powershell
if ([Console]::IsInputRedirected) {
    throw 'Console input đã được redirect; không thể hỏi phím'
}

Write-Host -NoNewline 'Nhấn y hoặc n: '
try {
    $key = [Console]::ReadKey($true)
}
catch [System.InvalidOperationException] {
    throw 'Host không hỗ trợ Console.ReadKey'
}
Write-Host ''

switch ($key.Key) {
    ([ConsoleKey]::Y) { Write-Output 'accepted' }
    ([ConsoleKey]::N) { Write-Output 'cancelled' }
    default { throw 'Phím không được hỗ trợ' }
}
```

`ReadKey($true)` yêu cầu **không echo** phím. Kết quả là đối tượng `ConsoleKeyInfo` có `Key`, `KeyChar` và modifier, khác chuỗi văn bản đọc theo dòng.

Giới hạn:

- Khi input redirect hoặc host không có console tương thích, `ReadKey` có thể ném exception.
- `IsInputRedirected` hữu ích nhưng **không bảo đảm ReadKey thành công**; cần bắt lỗi.
- PowerShell ISE, remoting, notebook và một số terminal nhúng có thể không hỗ trợ API console theo cách mong đợi.
- Với phím điều hướng, `Key` thường hữu ích hơn `KeyChar`; với Unicode/IME, không bảo đảm một lần `ReadKey` là một grapheme hoàn chỉnh.

**Không để CI chờ `ReadKey`**; mọi lựa chọn tự động hóa nên được cung cấp qua tham số hoặc cấu hình.

## 25. `[Console]::KeyAvailable` chỉ quan sát trạng thái hiện tại

`[Console]::KeyAvailable` có thể cho biết console có phím đang chờ hay không:

```powershell
try {
    if ([Console]::KeyAvailable) {
        $key = [Console]::ReadKey($true)
        Write-Output "Key: $($key.Key)"
    }
    else {
        Write-Output 'Chưa có phím'
    }
}
catch [System.InvalidOperationException] {
    Write-Error 'Host không có console để kiểm tra phím'
}
```

Đây **không phải timeout tổng quát**. Một vòng `while (-not [Console]::KeyAvailable) { }` có thể quay liên tục, tiêu thụ CPU; nên có nhịp chờ, deadline hoặc API sự kiện.

`KeyAvailable=$false` chỉ có nghĩa **chưa có phím tại thời điểm ấy**, không phải người dùng từ chối. Host không có console có thể ném exception thay vì trả false.

## 26. PowerShell `$Host.UI.RawUI.ReadKey()` khác Console API

PowerShell cũng có API đọc sự kiện phím qua **host UI**:

```powershell
try {
    $keyInfo = $Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')
    Write-Output "VirtualKeyCode: $($keyInfo.VirtualKeyCode)"
}
catch {
    Write-Warning 'Host không hỗ trợ đọc phím qua RawUI'
}
```

`RawUI` là giao diện trừu tượng do **PowerShell host** triển khai. Một host có thể hỗ trợ, host khác có thể không triển khai hoặc xử lý khác.

Không mặc định `RawUI.ReadKey()` và `Console.ReadKey()` có cùng loại kết quả hoặc mọi chi tiết về phím. Với chương trình phải chạy ở nhiều host, kiểm tra khả năng trước, có fallback và cân nhắc thư viện UI phù hợp.

## 27. PowerShell: nhập bí mật không phải đổi `ICANON`

Trong PowerShell:

```powershell
$secret = Read-Host -Prompt 'Nhập secret' -AsSecureString
try {
    Write-Output 'Đã nhận input qua giao diện host'
}
finally {
    $secret = $null
}
```

`-AsSecureString` yêu cầu host nhận dưới dạng `SecureString`, thường không hiện ký tự gõ. Điều này **khác hoàn toàn** việc bật/tắt POSIX `ICANON`.

`SecureString` có giới hạn về bảo vệ và khác nhau giữa runtime/nền tảng; không coi nó là kho bí mật hoàn hảo. Không in secret ra stdout/stderr, không chuyển thành chuỗi thuần để ghi log, không truyền qua đối số command line nếu có cơ chế an toàn hơn.

Trong CI, ưu tiên secret manager hoặc biến bí mật được runner hỗ trợ. Một prompt không echo vẫn có thể bị lộ bởi tracing, dump hoặc mã xử lý sai.

## 28. PowerShell không đồng nghĩa với Windows Console

PowerShell 7+ hoạt động trên Windows, Linux và macOS; Windows PowerShell 5.1 chủ yếu trên Windows. Nhưng **host PowerShell**, **terminal emulator** và **OS console API** là các thành phần khác nhau.

| Môi trường | Cần lưu ý |
| --- | --- |
| Windows Terminal chạy `pwsh` | Thường có console tương tác; vẫn thử tổ hợp phím và Unicode |
| Terminal tích hợp IDE | Có thể dùng PTY/ConPTY; API host và console có khác biệt |
| SSH có cấp PTY | Có thể có terminal điều khiển từ xa |
| SSH không cấp PTY | Stdin thường là pipe; không giả định có giao diện phím |
| CI runner hoặc job nền | Thường không có người trực tiếp thao tác; tránh prompt |
| PowerShell ISE hoặc host tùy biến | Một số API console/RawUI có giới hạn |
| WSL | Chương trình Linux dùng POSIX TTY/PTY, không đồng nghĩa Win32 console |

**Tên shell không bảo đảm chế độ nhập.** Khi cần chế độ một phím, xác minh điều kiện TTY/host và luôn có phương án không tương tác hoặc thông báo lỗi rõ.

## 29. Khi nào nên dùng line mode, khi nào dùng character mode?

Chọn theo **hợp đồng tương tác** chứ không phải vì một cách trông hiện đại hơn:

| Bài toán | Hướng phù hợp | Lý do |
| --- | --- | --- |
| Nhập tên, đường dẫn, địa chỉ URL | **Theo dòng** | Cần sửa nội dung trước Enter |
| Nhập tham số từ pipe/file | **Đọc theo dòng có quy ước** | Không có người gõ phím; cần hiểu EOF |
| Hỏi `yes/no` với tên hành động rõ ràng | Theo dòng hoặc **một phím** có kiểm tra TTY | Ưu tiên dễ hiểu, không đoán lựa chọn |
| Nhập bí mật | API ẩn input có hỗ trợ | Không echo; vẫn cần quản lý bí mật |
| Menu phím mũi tên, giao diện toàn màn hình | Thư viện TUI/console | Phải hiểu escape, Unicode, redraw, resize |
| Tác vụ chạy tự động trong CI | **Tham số/cấu hình** | Prompt có thể treo hoặc tiêu thụ dữ liệu pipeline |
| Chạy dài trong service/daemon | API điều khiển hoặc cấu hình | Không có controlling terminal ổn định |

Ví dụ một script có thể có hai mode:

```text
app --input data.txt --non-interactive
app --input data.txt --confirm
```

Đây là **giao diện minh họa**, không phải một chương trình có sẵn. Tác giả CLI phải định nghĩa rõ khi nào được hỏi và khi nào dùng lựa chọn đã truyền.

## 30. Tình huống Bash: menu một phím, timeout và mặc định an toàn

Giả sử một công cụ cần xác nhận thao tác **mô phỏng**, không thực hiện xóa tệp. Tạo `confirm-demo.bash`:

```bash
#!/usr/bin/env bash
set -u

if (( $# > 1 )); then
    printf 'Usage: %s [--yes]\n' "$0" >&2
    exit 2
fi

if [[ ${1-} == --yes ]]; then
    confirmed='yes'
elif (( $# == 0 )); then
    if [[ ! -t 0 ]]; then
        printf 'ERROR: cần --yes khi không có terminal\n' >&2
        exit 2
    fi

    printf 'Xác nhận thao tác mô phỏng [y/N], 8 giây: ' >&2
    if IFS= read -r -s -n 1 -t 8 key; then
        printf '\n' >&2
        case $key in
            y|Y) confirmed='yes' ;;
            *) confirmed='no' ;;
        esac
    else
        printf '\nKhông có xác nhận hợp lệ\n' >&2
        exit 1
    fi
else
    printf 'ERROR: tùy chọn không hỗ trợ: %s\n' "$1" >&2
    exit 2
fi

if [[ $confirmed == yes ]]; then
    printf 'RESULT=approved (demo only)\n'
else
    printf 'RESULT=cancelled (demo only)\n'
    exit 1
fi
```

Quy tắc của ví dụ:

- Không có stdin TTY thì **không cố chờ phím**; người vận hành phải cung cấp lựa chọn tường minh `--yes`.
- Thời gian hết hạn, EOF, tín hiệu hoặc phím không phải `y/Y` đều **không cho phép thao tác**.
- Script chỉ in `RESULT=...`, không thực hiện lệnh xóa; bạn có thể kiểm tra logic mà không ảnh hưởng dữ liệu thật.
- `--yes` là cơ chế **được ứng dụng định nghĩa**. Với thao tác nguy hiểm thật, phải kết hợp quyền hạn, phạm vi thao tác và chính sách tổ chức; một cờ dòng lệnh không tự là xác thực.

Lưu ý `read -t` và `read -n` đều là tính năng Bash. Nếu script phải chạy trên POSIX `sh` không có chúng, dùng lựa chọn nhập dòng với `read -r` hoặc công cụ phù hợp khác, thay vì chỉ thay shebang mà giữ nguyên cú pháp.

## 31. Tình huống dữ liệu pipeline bị đọc nhầm thành xác nhận

Xét công cụ nhận bản ghi từ stdin và đồng thời muốn hỏi người dùng:

```bash
printf 'yes\nrecord2\n' | bash ./some-script.sh
```

Nếu `some-script.sh` gọi `read answer` từ stdin cho một câu hỏi, nó có thể **tiêu thụ dòng dữ liệu đầu tiên** `yes` và hiểu nhầm là xác nhận. Điều này rất nguy hiểm khi kết quả `yes` cho phép ghi/xóa dữ liệu.

Thiết kế nên tách:

1. **Stdin** chứa dữ liệu được truyền bởi upstream.
2. **Tham số CLI** chứa lựa chọn có ý định tường minh.
3. **Controlling terminal** chỉ dùng để hỏi nếu đã kiểm tra khả năng và chính sách cho phép.

Với CLI hỗ trợ cả pipe và tương tác, một chính sách rõ ràng là: nếu stdin không phải TTY, **tuyệt đối không tự đọc stdin để hỏi xác nhận**; yêu cầu `--yes` hoặc chuyển sang chế độ không tương tác đã được khai báo.

Không dựa vào việc stdout hiển thị chữ `Proceed?` để chứng minh người dùng thật đã xác nhận. Nội dung đầu vào có thể đến từ file, mạng, pipe hoặc một chương trình khác.

## 32. Tình huống PowerShell: xác nhận phím hoặc lựa chọn tường minh

Một function PowerShell minh họa:

```powershell
function Confirm-DemoAction {
    param([switch]$Yes)

    if ($Yes.IsPresent) {
        return $true
    }

    if ([Console]::IsInputRedirected) {
        throw 'Không thể hỏi phím khi input được redirect; hãy cung cấp -Yes'
    }

    Write-Host -NoNewline 'Xác nhận thao tác mô phỏng [y/N]: '
    try {
        $key = [Console]::ReadKey($true)
    }
    catch [System.InvalidOperationException] {
        throw 'Host không hỗ trợ tương tác phím'
    }
    finally {
        Write-Host ''
    }

    return ($key.Key -eq [ConsoleKey]::Y)
}

if (Confirm-DemoAction) {
    Write-Output 'RESULT=approved (demo only)'
}
else {
    Write-Output 'RESULT=cancelled (demo only)'
}
```

Function chỉ mô phỏng quyết định. Khi triển khai thực, kiểm tra điều kiện CLI/host, bắt lỗi ở phạm vi thích hợp và đảm bảo lệnh thực hiện thay đổi chỉ chạy **sau khi xác nhận được chấp nhận**. Không đọc phím trực tiếp từ process không sở hữu console hoặc từ PowerShell job nền.

## 33. Bẫy thường gặp khi đổi chế độ terminal

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Gõ lệnh không thấy ký tự | `ECHO` đã bị tắt và chưa khôi phục | Kiểm tra TTY, thử `stty sane` khi cần cứu hộ |
| Chương trình cần Enter dù yêu cầu một phím | Còn canonical mode hoặc dùng API nhập dòng | Dùng `read -n`/console key API hoặc noncanonical có quản lý |
| Phím mũi tên thành `^[[A` | Byte escape được hiển thị như văn bản | Parser terminal capabilities/TUI |
| `stty: Inappropriate ioctl for device` | Đang thao tác trên stdin là pipe/tệp | Kiểm tra TTY hoặc dùng đúng `/dev/tty` |
| Bash `read -n` lỗi trên `/bin/sh` | Dùng tính năng riêng Bash | Đổi hợp đồng runtime hoặc dùng cách POSIX |
| PowerShell `ReadKey` ném lỗi | Không có console phù hợp/đã redirect | Chọn CLI args/config và xử lý exception |
| Script treo trong CI | Đang đợi người dùng ở môi trường headless | Không prompt; bắt buộc tham số hoặc timeout |
| Ký tự tiếng Việt bị cắt hoặc đếm sai | Nhầm byte, Unicode code point và grapheme | Chọn encoding, thư viện Unicode phù hợp |
| Phím Esc bị hiểu là phím mũi tên | Không phân biệt ESC đơn với sequence | State machine và timeout; thư viện TUI |
| Đã lưu `stty -g` nhưng khôi phục sai | Khôi phục trên TTY khác hoặc trap bị ghi đè | Lưu và restore **cùng terminal**, một chủ quản cleanup |

Với terminal đang bị tắt echo hoặc chế độ nhập lạ, trên nhiều hệ Unix người dùng có thể thử:

```bash
stty sane
```

Lệnh này chỉ nhằm khôi phục **một số thiết lập quen thuộc**, không giữ mọi tùy biến và không sửa một chương trình còn đang thay đổi TTY. Nếu newline cũng không hoạt động như thường, người dùng có thể cần chạy lệnh phục hồi từ terminal khác hoặc mở phiên mới.

## 34. Tương tác terminal và khả năng tiếp cận

Giao diện chỉ dùng một phím có thể gây khó khăn với:

- Người dùng dùng công cụ trợ năng, screen reader hoặc điều khiển bàn phím tùy biến.
- Người dùng nhập qua IME và phương thức gõ ngôn ngữ khác.
- Terminal từ xa có độ trễ, bị mất kết nối hoặc truyền escape sequence khác.
- Người dùng cần sửa câu trả lời hoặc muốn xem lại dữ liệu trước khi xác nhận.
- Công cụ tự động hóa không có thiết bị nhập.

Thiết kế tốt thường cung cấp **ít nhất một cách thay thế**:

1. Tùy chọn CLI và cấu hình rõ ràng cho tự động hóa.
2. Chế độ hỏi theo dòng hoặc lời nhắc có hướng dẫn đầy đủ.
3. Cách thoát/hủy không gây tác dụng phụ và thông báo trạng thái dễ hiểu.

Đừng biến `Esc` hay Ctrl+C thành lựa chọn **đồng ý**. Khi xảy ra lỗi input, mặc định an toàn nên là **hủy**. Với công cụ cần nhập liệu đa ngôn ngữ, không nên áp dụng API một phím vào nơi người dùng cần viết câu trả lời dài.

## 35. Quy trình gỡ lỗi “bấm phím không được nhận”

Thực hiện theo thứ tự:

1. **Xác định runtime:** Bash, POSIX `sh`, `pwsh` 7+, Windows PowerShell 5.1 hay ngôn ngữ khác?
2. **Xác định nguồn input:** stdin thực sự là TTY, file, pipe, socket hay descriptor `/dev/tty`?
3. **Xác định cơ chế đọc:** `read` theo dòng, `read -n`, noncanonical `stty`, `Read-Host` hay `Console.ReadKey`?
4. **Kiểm tra echo và signal:** terminal có bật `ECHO`, `ISIG`? Ctrl+C đang phát tín hiệu hay trở thành byte?
5. **Kiểm tra trạng thái được khôi phục:** `stty -g` đã lưu trước thay đổi và restore trên đúng terminal chưa?
6. **Kiểm tra EOF và timeout:** input đã kết thúc chưa? `read` có trả mã khác 0 không? Script có xử lý mặc định an toàn không?
7. **Kiểm tra escape/Unicode:** một phím có tạo nhiều byte hoặc nhiều code point không? Có dùng IME hoặc SSH qua terminal khác không?
8. **Kiểm tra host PowerShell:** `[Console]::IsInputRedirected`, `RawUI` và `ReadKey` có thực sự hoạt động không?
9. **Kiểm tra luồng output:** prompt ở stderr/host, dữ liệu ở stdout? Có đang làm bẩn JSON/CSV của pipeline?
10. **Kiểm tra CI/IDE:** có PTY, CWD, locale, encoding và quyền mở `/dev/tty` như ở terminal thử không?
11. **Kiểm tra tác dụng phụ:** khi bị hủy, không có lệnh ghi/xóa chạy vì một câu trả lời không hợp lệ?
12. **Kiểm tra bảo mật:** có bật trace/log làm lộ bí mật không? Secret có đi qua argv hoặc stdout không?

Khi quan sát byte nhập, hãy dùng dữ liệu thử **không nhạy cảm** và công cụ hiển thị byte như `od`/`xxd` trên hệ hỗ trợ, thay vì dump nguyên mật khẩu hoặc thông tin riêng tư vào log.

## 36. Các nguyên tắc thiết kế CLI tương tác an toàn

Một CLI vừa dành cho người dùng vừa dành cho script nên có **hợp đồng rõ**:

- **Prompt không phải nguồn dữ liệu duy nhất:** cho phép truyền tham số/cấu hình khi chạy không tương tác.
- **Không đọc nhầm pipeline:** nếu stdin là dữ liệu, đừng dùng nó làm nguồn xác nhận ngoài ý muốn.
- **Không tự chấp thuận khi timeout/EOF/lỗi:** lựa chọn an toàn là hủy hoặc báo lỗi.
- **Hỗ trợ hỗn hợp:** tùy chọn `--non-interactive`, `--yes` hoặc tên khác phải có ngữ nghĩa cụ thể, không dựa vào một cờ mơ hồ.
- **Giữ stdout sạch:** giao diện hỏi/tiến độ qua stderr hoặc host UI, trong khi JSON/CSV gửi tới stdout theo schema.
- **Khôi phục TTY:** nếu đổi `stty`, lưu trạng thái và restore qua cleanup; tránh `stty raw` khi không cần.
- **Kiểm tra quyền hạn độc lập:** người đã bấm `y` chưa chắc có quyền hoặc được phép thực hiện thay đổi.
- **Không suy luận từ một lần chạy:** thử trên terminal, pipe, IDE, SSH, CI và OS/runtime đích.

Một menu phím đẹp nhưng làm CI treo hoặc để terminal mất echo là một giao diện chưa được thiết kế đầy đủ.

## 37. Bài tập thực hành

**Bài 1 — Nhập theo dòng.** Viết script Bash hỏi tên bằng `IFS= read -r name`. Thử nhập tên có dấu cách, dấu `\` và chữ tiếng Việt; giải thích vì sao nên có `IFS=` và `-r`.

**Bài 2 — Nguồn dữ liệu.** Chạy script đọc một dòng ở chế độ tương tác và bằng `printf 'Linh\n' | bash ./script.sh`. `read` đã lấy dữ liệu từ đâu trong mỗi lần?

**Bài 3 — EOF.** Tạo một tệp thử có hai dòng, dòng cuối không có newline. So sánh vòng `while IFS= read -r line` với vòng `while IFS= read -r line || [[ -n $line ]]`.

**Bài 4 — TTY.** Dùng `[[ -t 0 ]]` để in `TTY` hoặc `PIPE/FILE` lên stderr. Thử khi chạy từ terminal và khi redirect stdin. Vì sao `-t 0` không bảo đảm người dùng sắp nhập dữ liệu?

**Bài 5 — Từ dòng sang phím.** Viết script Bash `read -r -n 1 key` để phản ứng với `y/n` mà không đợi Enter. Giải thích vì sao đoạn này không portable sang mọi `/bin/sh`.

**Bài 6 — Echo.** Thử `read -r -s` với một giá trị thử nghiệm không nhạy cảm. Nó khác `read -r -n 1` như thế nào? Có cần phải tắt canonical mode khi chỉ muốn giấu nội dung không?

**Bài 7 — Silent key.** Viết menu `read -r -s -n 1`. Khi nhận ký tự khác `y/Y`, công cụ phải hủy, không thực hiện hành động.

**Bài 8 — Timeout.** Dùng `read -r -t 5` yêu cầu người dùng nhập một dòng. Thử không làm gì cho tới hết giờ và thử đưa EOF. Vì sao hai tình huống đều không nên được coi như đồng ý?

**Bài 9 — `read -n` so với `read -N`.** Dùng `printf 'ab\ncd'` như mục 13 để quan sát điểm khác nhau ở newline. Giải thích vì sao `-N` không phải API “một lần bấm phím”.

**Bài 10 — Canonical vs noncanonical.** Mô tả đường đi của một phím từ terminal tới stdin. `ICANON` được xử lý ở lớp nào và có tác dụng gì?

**Bài 11 — Echo và signal.** Điền bảng cho `ICANON`/`ECHO`/`ISIG`. Vì sao tắt `ECHO` không tự làm input đến trước Enter? Vì sao tắt `ICANON` không đồng nghĩa tắt Ctrl+C?

**Bài 12 — `VMIN`/`VTIME`.** So sánh `VMIN=1,VTIME=0` và `VMIN=0,VTIME=0`. Trường hợp nào có thể trả ngay mà không nhận byte?

**Bài 13 — Lưu/khôi phục TTY.** Trong một terminal **thử nghiệm** trên Unix, lưu `stty -g` rồi dùng mẫu `trap EXIT` ở mục 18. Thử kết thúc bình thường và yêu cầu dừng; xác nhận cài đặt terminal đã trở lại trước khi chạy lệnh khác.

**Bài 14 — Sự cố mất echo.** Giải thích vì sao `stty -echo` rồi thoát không cleanup có thể làm phiên terminal khó sử dụng. `stty sane` khác việc restore chính xác snapshot như thế nào?

**Bài 15 — `/dev/tty`.** Khi script nhận dữ liệu qua pipe, cần hỏi người dùng nhưng không được tiêu thụ bản ghi đầu vào. Nêu vai trò của `/dev/tty`, điều kiện nó có thể không tồn tại và chính sách khi chạy không tương tác.

**Bài 16 — Descriptor riêng.** Viết ví dụ mở `3<>/dev/tty`, đọc một phím bằng `read -u 3` và đóng descriptor. Vì sao phải kiểm tra lỗi mở và không dùng stdin pipeline làm nơi hỏi xác nhận?

**Bài 17 — Phím mũi tên.** Giải thích vì sao `read -n 1` có thể chỉ nhận ESC khi nhấn phím Lên. Vì sao việc xây parser dựa trên đúng ba byte `ESC [ A` không đảm bảo di động?

**Bài 18 — Unicode.** Phân biệt byte, Unicode code point, grapheme cluster và sự kiện phím. Một emoji có thể chiếm bao nhiêu đơn vị trong mỗi cách đếm?

**Bài 19 — PowerShell nhập dòng.** Viết script `Read-Host -Prompt` nhận một đường dẫn. Vì sao nó không phù hợp làm cách cung cấp dữ liệu bắt buộc cho CI?

**Bài 20 — PowerShell nhận phím.** Dùng `[Console]::ReadKey($true)` trong host tương tác, kiểm tra `Key` cho `Y`/`N`. Bổ sung xử lý lỗi khi input redirect hoặc host không có console.

**Bài 21 — PowerShell polling.** Vì sao một vòng `while (-not [Console]::KeyAvailable) {}` có thể tiêu thụ CPU? Thiết kế một cách chờ có deadline và fallback không tương tác.

**Bài 22 — Host UI.** So sánh `Read-Host`, `[Console]::ReadKey()` và `$Host.UI.RawUI.ReadKey()` về nguồn dữ liệu, kết quả và khả năng hoạt động ở host khác nhau.

**Bài 23 — Không làm lộ bí mật.** Nêu khác biệt giữa `read -s` của Bash và `Read-Host -AsSecureString` của PowerShell. Liệt kê ít nhất bốn nơi bí mật vẫn có thể bị lộ nếu xử lý sai.

**Bài 24 — Tình huống CI.** Một script chạy được trên laptop nhưng CI treo ở câu hỏi `Continue?`. Hãy đề xuất giao diện `--non-interactive` hoặc `--yes`, quy ước lỗi và cách tránh tiêu thụ stdin dữ liệu.

**Bài 25 — Case study tổng hợp.** Xây dựng CLI demo có nhập dòng cho tên, nhận `y/n` bằng một phím khi có TTY, nhận tham số xác nhận cho CI, timeout/hủy mặc định an toàn, stdout chỉ xuất kết quả và stderr xuất prompt. Viết ma trận thử nghiệm terminal/pipe/EOF/timeout/phím lạ/Unicode; không thực hiện thao tác xóa thật.

## 38. Ghi nhớ

- **Canonical/line mode** cho phép nhập và chỉnh sửa **một dòng** trước khi chương trình nhận dữ liệu; **noncanonical mode** không cần chờ Enter.
- **Noncanonical không đồng nghĩa raw mode**. `ICANON`, `ECHO` và `ISIG` là những cờ độc lập của POSIX terminal.
- `VMIN`/`VTIME` điều khiển một số hành vi đọc noncanonical theo byte và thời gian, **không phải API sự kiện phím hoặc deadline toàn chương trình**.
- **Bash `read` đọc từ stdin**, có thể là pipe/file; `IFS= read -r` hữu ích khi cần giữ nguyên nội dung dòng.
- **Bash `read -n`, `read -N`, `read -s` và `read -t` là những tính năng riêng của Bash**, không nên giả định có trong POSIX `/bin/sh`.
- **Không nhầm một phím với một byte hoặc một grapheme**. Escape sequence, Unicode và IME có thể làm input phức tạp hơn nhiều.
- Nếu chủ động thay đổi terminal bằng `stty`, phải **lưu trạng thái, đăng ký cleanup và khôi phục trên đúng TTY**. `SIGKILL`/mất điện vẫn có thể ngăn cleanup.
- **Stdin và controlling terminal khác nhau**. `/dev/tty` có thể giúp hỏi người dùng mà không đọc mất dữ liệu pipeline, nhưng có thể không tồn tại trong CI/SSH không PTY.
- **PowerShell `Read-Host` dùng host UI**, còn `[Console]::ReadKey()` và `KeyAvailable` phụ thuộc console; không coi chúng là API có thể chạy trong mọi host.
- **Nhập bí mật không đồng nghĩa an toàn tuyệt đối**: tránh in giá trị vào stdout, stderr, trace, argv hoặc log; dùng secret manager khi phù hợp.
- **CLI chạy tự động cần có đường không tương tác** qua đối số/cấu hình. Khi timeout, EOF, thiếu TTY hoặc phím lạ, mặc định an toàn là **không thực hiện thao tác có tác dụng phụ**.

Hiểu **chế độ nhập theo dòng và chế độ nhập ký tự** giúp bạn chọn đúng cách giao tiếp với người dùng, giữ dữ liệu pipeline nguyên vẹn và tránh những lỗi như chương trình treo ở CI hoặc terminal mất echo. Một công cụ dòng lệnh tốt phải vừa thuận tiện khi thao tác trực tiếp, vừa an toàn và dự đoán được khi chạy qua Bash, PowerShell, IDE, SSH và hệ thống tự động hóa.
