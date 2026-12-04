# Màu sắc, ký tự điều khiển và chiều rộng terminal

## 1. Terminal không chỉ là nơi in chữ

Một chương trình dòng lệnh có thể in cùng một thông báo theo hai cách: dòng chữ đơn giản để chương trình khác đọc, hoặc màn hình giàu màu sắc với dấu nhấn, thanh tiến độ và bố cục theo chiều rộng cửa sổ. Vấn đề là **terminal không chỉ hiển thị ký tự; nó còn diễn giải một số chuỗi byte như lệnh điều khiển**.

Ví dụ, `ESC[31m` có thể yêu cầu terminal đổi màu chữ thành đỏ, nhưng đó không phải dữ liệu nghiệp vụ. Khi redirect sang file hoặc gửi qua pipeline, những byte điều khiển vẫn có thể còn nguyên; người đọc file sẽ thấy ký tự lạ hoặc một parser nhận nhầm giá trị.

Bài thuộc chương **Tương tác terminal** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ môi trường dòng lệnh thông qua shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và mã thoát; thực hành script, quản lý tiến trình, PATH, phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

Học xong, bạn có thể:

1. Phân biệt terminal, shell, TTY/PTY và các luồng stdout/stderr.
2. Hiểu escape sequence, SGR, màu ANSI cơ bản, 256 màu và true color.
3. Biết reset trạng thái, tránh làm “rò màu” sang prompt hoặc output kế tiếp.
4. Phân biệt CR, LF, tab, backspace, cursor movement và xóa dòng.
5. Phát hiện khả năng tương tác thay vì tự giả định chương trình luôn chạy trong terminal.
6. Đọc chiều rộng terminal, phản ứng với thay đổi kích thước và bố trí output thích ứng.
7. Phân biệt độ dài byte, số code point, grapheme và độ rộng hiển thị Unicode.
8. Dùng Bash và PowerShell để xuất giao diện dễ đọc mà vẫn an toàn cho CI/log.
9. Tránh terminal escape injection từ dữ liệu không đáng tin cậy.

## 2. Bốn lớp cần phân biệt

```mermaid
flowchart TD
    A["CLI / ứng dụng"] --> B["Shell: Bash hoặc PowerShell"]
    B --> C["Stream: stdout / stderr"]
    C --> D{"Đầu ra đi đâu?"}
    D -->|"TTY / PTY"| E["Terminal emulator diễn giải text + control sequences"]
    D -->|"Pipe / file"| F["Consumer nhận byte / object / text"]
    E --> G["Hiển thị ô ký tự, màu và vị trí con trỏ"]
    F --> H["Log, parser, file, ứng dụng khác"]
```

- **Shell** đọc lệnh và khởi chạy chương trình; nó không đồng nghĩa với terminal emulator.
- **Terminal emulator/host** hiển thị nội dung, nhận bàn phím và có thể diễn giải chuỗi điều khiển.
- **TTY/PTY** cung cấp giao diện thiết bị terminal hoặc cặp thiết bị terminal ảo. Một tiến trình có thể có stdin từ TTY nhưng stdout bị redirect sang file.
- **Stream** là tuyến truyền dữ liệu. Với lệnh native Unix, stdout FD 1 và stderr FD 2 có thể trỏ đến nơi khác nhau. Trong PowerShell, pipeline success stream chở object và chỉ được chuyển thành text/byte ở những ranh giới thích hợp.

Do đó, *chương trình chạy trong một terminal* **không bảo đảm mọi luồng của nó đều đang nối với terminal**. Điều này quyết định có nên phát escape sequence hay dùng bố cục màu hay không.

## 3. Byte điều khiển khác ký tự có thể đọc

Một số byte ASCII có ý nghĩa điều khiển:

| Tên | Dạng thường viết | Mã hex | Hiệu ứng có thể có |
|---|---|---|---|
| ESC | `\033`, `\x1b` | `1B` | Mở đầu nhiều chuỗi escape |
| BEL | `\a` | `07` | Chuông/notification tùy terminal |
| BS | `\b` | `08` | Dịch vị trí con trỏ lùi một ô |
| HT | `\t` | `09` | Đến tab stop kế tiếp |
| LF | `\n` | `0A` | Xuống dòng |
| CR | `\r` | `0D` | Trở về đầu dòng hiện tại |
| DEL | thường biểu diễn `\x7f` | `7F` | Byte điều khiển có cách xử lý khác nhau |

**Cần phân biệt cách viết trong mã nguồn với byte thật.** Chuỗi gồm bốn ký tự `\033` trong một file văn bản không nhất thiết là byte ESC; hàm `printf` hoặc parser escape có thể biến ký hiệu đó thành một byte `0x1B`.

Ví dụ Bash dùng hai cách xuất khác nhau:

```bash
# In văn bản literal: gồm bốn ký tự \ 0 3 3.
printf '%s\n' '\033'

# In byte ESC thật, sau đó in chữ [31m.
printf '\033[31m'
printf 'red\n'
printf '\033[0m'
```

Ví dụ thứ hai đổi màu nếu terminal nhận và hiểu trình tự; khi redirect sang file, file có thể chứa chính các byte điều khiển. Không dùng `echo -e` làm API portable để phát escape: hành vi của `echo` khác nhau giữa shell và các môi trường.

## 4. ANSI/ECMA-48 và CSI là gì?

Nhóm control sequence thường gặp có dạng:

```text
ESC [ <tham-số> <ký-tự-kết-thúc>
```

Phần `ESC[` được gọi là **CSI** (*Control Sequence Introducer*). Tham số thường là số ngăn bởi dấu `;`. Ký tự kết thúc quyết định ý nghĩa, ví dụ:

| Dạng hiển thị | Nhóm | Tác dụng thường gặp |
|---|---|---|
| `ESC[31m` | SGR | Đổi màu chữ thành đỏ |
| `ESC[0m` | SGR | Reset các thuộc tính hiển thị |
| `ESC[2K` | EL | Xóa cả dòng hiện tại |
| `ESC[0K` | EL | Xóa từ con trỏ tới cuối dòng |
| `ESC[1A` | CUU | Đưa con trỏ lên một hàng |
| `ESC[1G` | CHA | Đặt vị trí ngang về cột 1 |
| `ESC[2J` | ED | Xóa màn hình theo vùng điều khiển |

**Không phải terminal nào cũng hỗ trợ mọi control sequence giống nhau.** ANSI/ECMA-48 mô tả một ngôn ngữ điều khiển, còn terminal emulator có thể hỗ trợ những phần khác nhau hoặc mở rộng riêng. Trên Windows còn phụ thuộc terminal host, chế độ VT và phiên bản runtime.

Ví dụ `ESC[2J` có thể xóa phần nội dung màn hình nhìn thấy, nên **không nên phát mặc định** trong script hay dùng để “dọn log”. Hãy chọn UI tối giản thay cho thao tác phá trạng thái màn hình của người dùng.

## 5. SGR: màu sắc chỉ là trạng thái của trình hiển thị

**SGR** là *Select Graphic Rendition*, kết thúc bằng chữ `m`. Nó thường điều khiển màu, độ đậm, gạch chân và các thuộc tính trình bày.

```text
ESC[ 1 ; 31 m  → đậm + foreground đỏ
ESC[ 0 m       → reset toàn bộ thuộc tính hiển thị
```

Các tham số thường dùng:

| SGR | Ý nghĩa thường gặp |
|---|---|
| `0` | Reset toàn bộ thuộc tính đồ họa |
| `1` | Bold/độ đậm (hiển thị tùy terminal) |
| `2` | Faint/giảm cường độ |
| `4` | Underline |
| `7` | Reverse video |
| `22` | Normal intensity, bỏ bold/faint |
| `24` | Bỏ underline |
| `27` | Bỏ reverse |
| `39` | Trả foreground về mặc định |
| `49` | Trả background về mặc định |

Không giả định “bold” luôn là kiểu font đậm: terminal có thể dùng màu sáng, font khác hoặc không thay đổi. Tương tự, inverse/underline có thể ảnh hưởng khả năng đọc ở chủ đề tối/sáng.

**Reset đúng phạm vi:** `SGR 0` là reset tổng hợp; `39` và `49` chỉ reset màu foreground/background. Dùng reset tổng hợp sau một đoạn hiển thị riêng để tránh thuộc tính lan sang prompt hoặc output sau.

## 6. Màu ANSI cơ bản, sáng và nền

Bảng màu SGR thông dụng:

| Nhóm | Foreground | Background |
|---|---|---|
| Đen → trắng (8 màu) | `30`–`37` | `40`–`47` |
| Màu sáng tương ứng | `90`–`97` | `100`–`107` |
| Mặc định | `39` | `49` |

Ví dụ trên terminal hỗ trợ SGR:

```bash
printf '\033[31m%s\033[0m\n' 'Đây là chữ đỏ'
printf '\033[1;32m%s\033[0m\n' 'Thông báo xanh lá đậm'
printf '\033[33;44m%s\033[0m\n' 'Chữ vàng trên nền xanh lam'
```

Thông số **màu thực tế** phụ thuộc palette và theme của terminal. `31` không cam kết một mã RGB duy nhất. Chữ trắng trên nền sáng hoặc chữ đen trên nền tối có thể thiếu tương phản; màu không được là tín hiệu duy nhất của trạng thái lỗi/thành công.

Bố cục hỗ trợ đọc nên ghi cả nhãn:

```text
[OK]     Đã kết nối
[WARN]   Dung lượng thấp
[ERROR]  Không đọc được file
```

Kể cả khi mất màu, mỗi dòng vẫn mang đủ ý nghĩa.

## 7. Mở rộng 256 màu

Nhiều terminal hiện đại hỗ trợ SGR **indexed color** dạng:

```text
ESC[38;5;<index>m  → foreground màu thứ index
ESC[48;5;<index>m  → background màu thứ index
```

Index thường nằm từ `0` tới `255`. Ví dụ Bash:

```bash
printf '\033[38;5;208m%s\033[0m\n' 'Thông báo dùng index 208'
printf '\033[48;5;24m%s\033[0m\n' 'Nền dùng index 24'
```

Cách hiển thị chịu ảnh hưởng bảng màu của terminal. **Không dựa vào giá trị index để suy độ tương phản chính xác trên mọi theme**. Khi môi trường không hỗ trợ 256 màu, terminal có thể bỏ qua, thay thế hoặc diễn giải khác.

Thông số `TERM` như `xterm-256color` là gợi ý về khả năng theo cơ sở dữ liệu terminfo, không phải bằng chứng màn hình hiện tại chắc chắn hỗ trợ mọi hiệu ứng.

## 8. True color: chỉ định RGB, nhưng vẫn cần fallback

SGR 24-bit color thường có dạng:

```text
ESC[38;2;R;G;Bm   → foreground theo RGB
ESC[48;2;R;G;Bm   → background theo RGB
```

Mỗi thành phần `R`, `G`, `B` trong phạm vi `0`–`255`. Ví dụ:

```bash
printf '\033[38;2;230;145;55m%s\033[0m\n' 'Cam theo RGB'
printf '\033[48;2;20;45;90m%s\033[0m\n' 'Nền xanh đậm RGB'
```

Nhiều terminal hiện đại hỗ trợ true color, nhưng không phải tất cả. Sự hiện diện của môi trường `COLORTERM=truecolor`/`24bit` là tín hiệu phổ biến **không có chuẩn kiểm chứng tuyệt đối**. Nếu muốn tương thích rộng, cho phép fallback từ RGB → 256 màu → 8 màu → không màu.

Đừng cho rằng cùng RGB sẽ hiển thị giống hệt trên các máy: khả năng render, theme, color management và accessibility đều ảnh hưởng.

## 9. Trạng thái màu có thể “rò” sang dòng tiếp theo

SGR thường thay đổi trạng thái trình hiển thị cho tới khi có sequence khác khôi phục. Ví dụ mẫu **không nên dùng**:

```bash
# KHÔNG nên để thiếu reset:
# printf '\033[31mERROR: Something went wrong\n'
```

Nếu quên `ESC[0m`, prompt hoặc các dòng kế tiếp có thể tiếp tục mang màu đỏ. Hãy đóng gói **prefix + nội dung + reset** trong một lệnh:

```bash
printf '\033[31m%s\033[0m\n' '[ERROR] Không thể mở báo cáo'
```

Khi chạy script sinh log, nên vô hiệu màu theo phát hiện TTY thay vì chỉ đặt reset cuối. Một lỗi hoặc signal có thể xảy ra trước khi đến dòng reset; do đó reset ngay sau **mỗi đơn vị nội dung có màu** đáng tin cậy hơn.

Không tự gắn escape sequence vào dữ liệu người dùng trước khi serialize JSON/CSV: đó là trang trí presentation layer, không thuộc dữ liệu giao thức.

## 10. CR và LF: hai byte khác chức năng

`LF` (`\n`) là dòng mới; `CR` (`\r`) yêu cầu đưa con trỏ về đầu dòng hiện tại trong nhiều terminal. Với một số terminal/TTY mode, LF có thể đồng thời ảnh hưởng vị trí ngang; đừng suy cả hệ điều hành đều xử lý giống nhau.

Ví dụ Bash minh họa một dòng tiến độ **ngắn**:

```bash
printf 'Đang xử lý: 10%%\r'
printf 'Đang xử lý: 80%%\r'
printf 'Đang xử lý: 100%%\n'
```

Trên terminal tương tác, ba lần xuất có thể nhìn như **một dòng được cập nhật**, còn khi redirect thành file, các byte CR vẫn hiện diện. Đó là lý do progress animation nên ghi vào **stderr gắn TTY**, hoặc chuyển sang log dạng dòng khi không có terminal.

Lưu ý `printf` dùng `%%` để phát một dấu phần trăm literal trong chuỗi format. Nếu thay chuỗi tiến độ mới **ngắn hơn chuỗi cũ**, ký tự dư từ lần trước có thể còn trên màn hình; cần xóa phần cuối dòng bằng EL nếu terminal hỗ trợ.

## 11. Backspace và tab không phải cơ chế dàn trang đáng tin

`BS` (`\b`) thường dịch con trỏ lùi một ô, nhưng không nhất thiết “xóa” ký tự trước. Với glyph rộng hai cột, combining marks và emoji, lùi một ô có thể rơi vào vị trí không mong muốn.

`HT` (`\t`) nhảy tới tab stop tiếp theo. Tab stops có thể đã bị terminal tùy chỉnh; chúng không luôn cách nhau chính xác tám ô.

```bash
printf 'Name\tStatus\n'
printf 'alpha\tOK\n'
printf 'ten-rat-dai\tWARN\n'
```

Ví dụ này **không bảo đảm các cột thẳng hàng**, vì tên dài có thể vượt tab stop. Muốn căn bảng, dùng formatting theo **số display cells**, không đơn giản chèn tab cho đủ.

## 12. Cursor movement và xóa dòng: có ích nhưng cần tiết chế

Một số sequence có thể điều khiển con trỏ:

| Sequence | Ý nghĩa thông dụng |
|---|---|
| `ESC[1A` | Di chuyển lên một dòng |
| `ESC[1B` | Di chuyển xuống một dòng |
| `ESC[1C` | Di chuyển sang phải một cột |
| `ESC[1D` | Di chuyển sang trái một cột |
| `ESC[1G` | Di chuyển tới cột 1 của dòng |
| `ESC[0K` | Xóa từ con trỏ đến hết dòng |
| `ESC[2K` | Xóa toàn dòng hiện tại |
| `ESC[H` | Di chuyển con trỏ đến home |
| `ESC[2J` | Xóa màn hình trong phạm vi thường thấy |

Mẫu progress có thể dùng `CR + EL`:

```bash
printf '\r\033[0K%s' 'Đang xử lý: 40%'
printf '\r\033[0K%s\n' 'Đã hoàn tất.'
```

**Không phát escape xóa màn hình hoặc di chuyển nhiều dòng trong CI log và pipeline văn bản.** Đây là giao diện tương tác, không phải dữ liệu. Ứng dụng full-screen như editor/TUI nên dùng thư viện terminal có khả năng xử lý redraw/resize/restore thay vì tự ghép sequence phức tạp.

## 13. Dùng màu có điều kiện: kiểm tra đúng file descriptor

Trong Bash, `[[ -t FD ]]` kiểm tra file descriptor có trỏ tới thiết bị terminal hay không.

```bash
if [[ -t 1 ]]; then
  printf 'stdout là TTY\n'
else
  printf 'stdout là pipe, file hoặc thiết bị khác\n'
fi

if [[ -t 2 ]]; then
  printf 'stderr là TTY\n' >&2
else
  printf 'stderr không phải TTY\n' >&2
fi
```

Nếu giao diện được xuất ra stderr, phải kiểm tra `-t 2`. Một lời gọi `command > data.json` có thể redirect stdout sang file nhưng vẫn giữ stderr trên terminal.

```bash
should_color_stderr() {
  [[ -t 2 ]] &&
  [[ -z ${NO_COLOR-} ]] &&
  [[ ${TERM:-dumb} != dumb ]]
}

if should_color_stderr; then
  printf '\033[32m%s\033[0m\n' '[OK] Kiểm tra hoàn tất' >&2
else
  printf '%s\n' '[OK] Kiểm tra hoàn tất' >&2
fi

unset -f should_color_stderr
```

`-t` cho biết có TTY, nhưng **không đảm bảo trình hiển thị hiểu một escape sequence cụ thể**. Khi không xác định được năng lực, fallback không màu phải vẫn rõ nghĩa.

## 14. `TERM` là mô tả terminal, không phải phép nâng cấp terminal

`TERM` là tên cấu hình terminal mà chương trình Unix có thể dùng để tra cứu capability.

```bash
printf 'TERM=<%s>\n' "${TERM-}"
```

| Giá trị | Ý nghĩa gần đúng |
|---|---|
| `xterm` | Tương thích một phần khả năng xterm |
| `xterm-256color` | Cấu hình quảng bá 256 indexed colors |
| `screen`/`screen-256color` | Terminal multiplexer ở giữa |
| `tmux-256color` | Cấu hình capability của tmux |
| `linux` | Linux console |
| `dumb` | Terminal có khả năng hạn chế |

**Đừng tự đặt `TERM=xterm-256color` để ép màu** nếu terminal thật không hỗ trợ. `TERM` có thể do runner hoặc người dùng đặt sai; nó không thay thế việc kiểm tra TTY và capability. Windows Console/PowerShell host không mặc định dùng cùng mô hình terminfo Unix.

## 15. `terminfo` và `tput`

`terminfo` là cơ sở dữ liệu capability. Trên nhiều Unix, `tput` truy vấn các thuộc tính của terminal hiện tại:

```bash
if command -v tput >/dev/null 2>&1 && [[ -n ${TERM-} ]]; then
  cols="$(tput cols 2>/dev/null)" || cols=''
  colors="$(tput colors 2>/dev/null)" || colors=''
  printf 'columns=<%s> colors=<%s>\n' "$cols" "$colors"
else
  printf 'Không thể dùng tput hoặc TERM không có\n'
fi
```

`tput colors` cung cấp số màu mà terminfo quảng bá; nó **không xác minh true color** hoặc màu thực tế của theme. `tput cols` có thể thất bại nếu TERM không hợp lệ hoặc terminal information thiếu.

Có thể lấy prefix/reset màu theo capability:

```bash
if [[ -t 2 && -z ${NO_COLOR-} && ${TERM:-dumb} != dumb ]] &&
   command -v tput >/dev/null 2>&1; then
  green="$(tput setaf 2 2>/dev/null)" || green=''
  reset="$(tput sgr0 2>/dev/null)" || reset=''
  if [[ -n $green && -n $reset ]]; then
    printf '%s%s%s\n' "$green" '[OK] Đã xong' "$reset" >&2
  else
    printf '%s\n' '[OK] Đã xong' >&2
  fi
else
  printf '%s\n' '[OK] Đã xong' >&2
fi
```

`setaf` lấy một trong các màu được ánh xạ theo terminal, không phải RGB tùy ý. Nếu không lấy được capability, **đừng thử phát ngẫu nhiên mã ANSI**.

## 16. `NO_COLOR` và các tùy chọn màu rõ ràng

Quy ước `NO_COLOR` khi có giá trị **không rỗng** thường được hiểu là yêu cầu CLI **không tự động tô màu**:

```bash
NO_COLOR=1 my-command
```

Không phải chương trình nào cũng hỗ trợ biến này. Với CLI tự xây, nên tài liệu hóa thứ tự ưu tiên:

1. `--color=never` được người dùng chỉ định: luôn plain output.
2. `--color=always` chỉ định tường minh: có màu ngay cả khi redirect, cảnh báo control bytes sẽ đi vào file/pipe.
3. `--color=auto` mặc định: xét `NO_COLOR`, TTY của **đúng stream**, và khả năng terminal.
4. Với JSON/CSV để máy đọc, mặc định không thêm màu.

`CLICOLOR`, `CLICOLOR_FORCE`, `FORCE_COLOR` và `COLORTERM` có ý nghĩa khác nhau theo từng ứng dụng; không có một thứ tự ưu tiên chung cho mọi tool. Hãy quy định riêng và kiểm thử môi trường có tín hiệu mâu thuẫn.

## 17. Tách dữ liệu stdout và giao diện stderr

```bash
# Dữ liệu phục vụ parser trên stdout.
printf '%s\n' '{"id":42,"state":"done"}'

# Chẩn đoán cho người dùng trên stderr.
printf '%s\n' '[INFO] Đã ghi 1 record' >&2
```

Một JSON parser downstream sẽ không thấy dòng INFO nếu chỉ nhận stdout. Với progress animation có CR hoặc ANSI, hãy chỉ xuất khi **stderr là TTY**; khi stderr là log file, dùng thông báo theo dòng thay vì redraw.

Caller dùng `2>&1` sẽ gộp hai luồng; điều đó có thể phá định dạng JSON thuần. Một CLI cần cân nhắc `--quiet` hoặc logging riêng cho pipeline máy đọc.

Trong PowerShell, `Write-Output` phát **object vào success stream**; `Write-Host` là thao tác hiển thị trên host (có quan hệ Information stream ở các phiên bản mới), không dùng để trả object nghiệp vụ.

## 18. SSH, multiplexer, container và CI có thể thay đổi TTY

| Môi trường | Thực tế có thể gặp | Lựa chọn |
|---|---|---|
| Terminal desktop | stdout/stderr nối TTY | Auto-color theo FD |
| SSH remote command không PTY | Không có TTY | Plain text |
| SSH cấp PTY | Terminal ảo | Kiểm tra capability |
| `tmux`/`screen` | Có terminal trung gian | Capability phải phù hợp cả hai lớp |
| CI runner | Streams thường là pipe | Không animation mặc định |
| Container không `-t` | Không có TTY | Plain logs |
| Container có `-t` | Có PTY nhưng không chắc có người xem | Cho phép cấu hình |
| Redirect `> result.txt` | stdout là file, stderr có thể còn terminal | Kiểm tra riêng |

**`CI=true` không là tiêu chuẩn áp dụng ở mọi runner**, và chạy trong container không tự chứng minh có/không có terminal. Cần thiết kế fallback và tùy chọn tắt hiệu ứng.

## 19. Chiều rộng terminal đo bằng display cells, không bằng byte

Một terminal có số **hàng** và **cột**. Mỗi cột tương ứng một **ô hiển thị** (*display cell*), không phải byte hoặc một ký tự Unicode bất kỳ.

```text
Terminal width: 40 columns

|1234567890123456789012345678901234567890|
|[OK] Báo cáo đã sẵn sàng            |
|[WARN] Nội dung dài cần xuống dòng   |
```

Một đoạn văn bản chứa escape sequence tô màu có thêm byte nhưng **escape code không chiếm cột hiển thị**. Ngoài ra, một ký tự như `中` thường chiếm 2 cột, trong khi dấu kết hợp có thể chiếm 0 cột bổ sung.

Vì vậy:

- Độ dài **UTF-8 bytes** không bằng số cột.
- Độ dài **Unicode code points** không chắc bằng số cột.
- Độ dài **grapheme clusters** cũng không chắc bằng số cột.
- Terminal emulator có thể khác nhau khi render emoji và các ký tự East Asian Ambiguous.

Đừng dùng số byte của string để cắt một dòng căn bảng, vì có thể tách giữa một ký tự UTF-8 và làm hỏng output.

## 20. Bash: `tput cols`, `stty size` và `COLUMNS`

```bash
printf 'COLUMNS=<%s>\n' "${COLUMNS-}"

if command -v tput >/dev/null 2>&1; then
  tput cols 2>/dev/null || :
fi

# stty size thường trả về "rows columns" khi có controlling terminal.
if [[ -r /dev/tty ]]; then
  stty size </dev/tty 2>/dev/null || :
fi
```

Ba nguồn không phải lúc nào cũng đồng nhất:

| Nguồn | Đặc điểm | Hạn chế |
|---|---|---|
| `tput cols` | Truy vấn terminal size/capability theo môi trường | Có thể lỗi khi TERM không phù hợp |
| `stty size` | Yêu cầu kích thước của terminal device | Cần thiết bị TTY phù hợp |
| `COLUMNS` | Biến được một số shell cập nhật | Có thể cũ hoặc bị user override |
| Fallback cấu hình | Một con số do ứng dụng chọn | Không chứng minh độ rộng màn hình thật |

`COLUMNS=120` không thay kích thước cửa sổ thật. Bash có tùy chọn `checkwinsize` để cập nhật `LINES`/`COLUMNS` trong một số ngữ cảnh sau khi chạy lệnh, nhưng **không thay thế một API query thực tế** khi xây UI cần resize liên tục.

Đối với output đi vào file/pipe, có thể **bỏ dàn trang theo terminal width** hoàn toàn thay vì cố dùng 80 cột.

## 21. Hàm Bash chọn chiều rộng an toàn với fallback

```bash
get_terminal_width() {
  local cols=''

  # Giả định UI sẽ được in ra stderr, không phải stdout dữ liệu.
  if [[ -t 2 ]] && command -v tput >/dev/null 2>&1; then
    cols="$(tput cols 2>/dev/null)" || cols=''
  fi

  if [[ $cols =~ ^[0-9]+$ ]] && (( 10#$cols > 0 )); then
    printf '%s\n' "$cols"
  else
    printf '%s\n' 80
  fi
}

width="$(get_terminal_width)"
printf 'Dự kiến bố cục rộng %s cột\n' "$width"
unset -f get_terminal_width
```

Ví dụ trả fallback `80` nếu không truy vấn được. Đó là **giá trị thiết kế của CLI**, không phải thông số thực. Một ứng dụng sản xuất có thể chọn format dạng `key: value` nếu không có TTY để tránh cắt dữ liệu.

Regex kiểm tra chuỗi số trước khi đưa vào toán học. Khi nhận `--width=...` từ người dùng, cũng cần validate miền, giới hạn tối đa và ảnh hưởng tới cấp phát bộ nhớ; **không** đưa raw input vào Bash arithmetic tùy ý.

## 22. Thay đổi kích thước và tín hiệu `SIGWINCH`

Trên môi trường Unix có terminal, thay đổi số hàng/cột có thể làm process nhận `SIGWINCH`. Đó là thông báo **“cần tính lại layout”**, không phải yêu cầu thoát như INT/TERM.

Mẫu Bash chỉ để minh họa một handler:

```bash
show_resize() {
  local cols=''
  cols="$(tput cols 2>/dev/null)" || cols=''
  if [[ $cols =~ ^[0-9]+$ ]] && (( 10#$cols > 0 )); then
    printf 'Width changed to %s\n' "$cols" >&2
  fi
}

# Đừng source đoạn cài trap này vào shell dùng chung.
if [[ -t 2 ]] && command -v tput >/dev/null 2>&1; then
  trap 'show_resize' WINCH
fi

# Khi kết thúc script thật, khôi phục trap/handler đã có trước nếu cần.
```

Không phải Bash nào chạy trong CI/container cũng nhận WINCH như terminal tương tác. Handler có thể được trì hoãn tới lúc shell xử lý được tín hiệu. Một TUI toàn màn hình cần giải quyết redraw, cursor restore và đồng bộ hóa input; nên dùng thư viện terminal phù hợp thay vì chỉ ghép một trap.

## 23. Thiết kế responsive theo số cột

Một chính sách bố cục **minh họa**:

| Chiều rộng quan sát | Dạng hiển thị phù hợp |
|---|---|
| Dưới 60 cột | Mỗi record thành nhiều dòng `key: value` |
| 60–99 cột | Bảng gọn, ít cột |
| Từ 100 cột | Bảng nhiều cột có chú giải |
| Không biết width | Văn bản thuần hoặc output có schema |

```text
Rộng:
NAME                 STATE       DURATION
daily report         OK          12s

Hẹp:
Name:     daily report
State:    OK
Duration: 12s
```

**Không làm thay đổi schema output cho máy vì terminal bị thu nhỏ.** JSON/CSV và các chuỗi đã ký/đã hash cần giữ nguyên dữ liệu; chỉ layer hiển thị cho người dùng được phép chọn layout khác.

Trong chế độ interactive, có thể đo lại kích thước trước mỗi lần render, hoặc dựa vào sự kiện resize nếu runtime có hỗ trợ. Với công cụ chạy một lần, đủ để đo ở thời điểm bắt đầu in báo cáo.

## 24. UTF-8 bytes, code points, graphemes và display cells

Xét một số chuỗi:

```text
A         → ASCII: thường 1 byte, 1 code point, 1 cell
é         → có thể là 1 code point hoặc e + combining accent
中        → 1 code point nhưng thường chiếm 2 cells
🙂        → emoji thường chiếm 2 cells
👩‍💻       → nhiều code points có ZWJ; thường là một glyph
```

**Bốn khái niệm**:

1. **Bytes:** độ dài lưu trữ theo encoding; Unicode UTF-8 có thể dùng 1–4 byte cho mỗi code point.
2. **Code points:** các đơn vị ký tự Unicode được mã hóa.
3. **Grapheme clusters:** cụm mà người dùng thường thấy như một ký tự, có thể chứa nhiều code points.
4. **Display cells:** số ô hiển thị ở terminal theo cách renderer xử lý cụm đó.

Trong Bash:

```bash
text_value='中A'
bytes="$(printf '%s' "$text_value" | wc -c)"

printf 'Byte count=%s\n' "$bytes"
printf 'Bash string length=%s\n' "${#text_value}"
```

Trong UTF-8, `中A` thường chiếm 4 bytes và khoảng 3 cells. Bash `${#text_value}` có thể trả 2 với locale multibyte, **không phải số ô hiển thị**. Ở locale khác hoặc encoding khác, kết quả đếm ký tự còn có thể thay đổi.

## 25. Combining marks, emoji ZWJ và East Asian Ambiguous

Nhiều ngôn ngữ/emoji làm cho căn lề khó hơn ASCII:

- **Wide/fullwidth:** nhiều chữ Hán/Nhật/Hàn có width 2.
- **Combining mark:** dấu kết hợp được render cùng ký tự trước, thường thêm 0 cell.
- **Emoji variation selector:** có thể chuyển ký hiệu sang biểu diễn emoji màu, ảnh hưởng width.
- **Zero-width joiner (ZWJ):** kết hợp nhiều code points thành một glyph.
- **East Asian Ambiguous:** một số ký tự có thể được render một hoặc hai cells tùy terminal/locale.

| Ví dụ | Điều cần kiểm tra |
|---|---|
| `ABC` | Thường 3 display cells |
| `中A` | Thường 3 cells, không phải 2 |
| `e\u0301` | Chữ e + combining accent, thường 1 cell |
| `👩‍💻` | ZWJ emoji: nhiều code points, width tùy renderer |
| `🧑🏽‍💻` | Skin tone + ZWJ, code point count không là width |

`\u0301` là ký hiệu giải thích combining code point, không tự biến thành dấu trên màn hình nếu được truyền như text literal.

**Tránh tự viết hàm tính chiều rộng bằng `wc -m` hay độ dài chuỗi.** Với căn bảng Unicode nghiêm ngặt, dùng thư viện Unicode `wcwidth`/grapheme-aware cộng khả năng nhận diện ANSI; kiểm thử theo terminal/Unicode version đích.

## 26. Padding, truncation và dấu ba chấm phải tính display cells

Nếu cột rộng 12 cells, thao tác đúng là:

1. Bỏ qua ANSI control sequences khi tính độ rộng, nhưng vẫn bảo toàn style/reset hợp lệ.
2. Phân chia text theo **grapheme clusters**, không cắt byte giữa một ký tự UTF-8.
3. Tính display cells cho từng cụm theo renderer đã chọn.
4. Khi vượt giới hạn, cắt theo cell boundary và dành chỗ cho dấu ellipsis có width đã biết.
5. Thêm khoảng đệm theo **số cells còn lại**.
6. Reset màu nếu có trạng thái SGR đang bật ở điểm cắt.

```text
Cột 12 cells (khái niệm)
"alpha"       → 5 cells + 7 spaces
"中A"         → thường 3 cells + 9 spaces
"rất dài ..." → cần cắt theo width thật, không byte count
```

Không cắt raw ANSI-colored string ở vị trí byte thứ 12: có thể cắt giữa `ESC[38;2;...m`, làm terminal hiểu sai các byte còn lại hoặc để style treo. Nếu phải xử lý kiểu output này thường xuyên, chọn thư viện render table có ANSI/Unicode support thay vì regex thủ công.

## 27. ANSI bytes không chiếm cột, nhưng vẫn có trong dữ liệu

```bash
plain='status'
styled="$(printf '\033[32m%s\033[0m' "$plain")"

printf 'Plain byte count: '
printf '%s' "$plain" | wc -c

printf 'Styled byte count: '
printf '%s' "$styled" | wc -c
```

`styled` thường có **nhiều byte hơn** dù giao diện vẫn hiển thị sáu ký tự `status`. Đó là lý do so độ dài string hoặc dùng `cut -c` trên raw ANSI text có thể gây lỗi.

Không coi regex kiểu “xóa mọi `ESC[...m`” là bộ **sanitize terminal an toàn**: nó chỉ xử lý một nhóm SGR, còn nhiều CSI/OSC/control bytes khác. Khi input không tin cậy, cần encode/escape toàn bộ control syntax liên quan hoặc không render trực tiếp.

## 28. PowerShell: màu host khác dữ liệu object

PowerShell có **Success stream** chở object và các cơ chế hiển thị trực tiếp cho người dùng. Không trộn hai mục tiêu:

```powershell
# Object để pipeline xử lý:
[pscustomobject]@{
    Name = 'report'
    State = 'OK'
}

# Giao diện cho người:
Write-Host '[OK] Đã xử lý báo cáo.' -ForegroundColor Green
```

`Write-Host` có `-ForegroundColor` và `-BackgroundColor` trong Windows PowerShell 5.1 và PowerShell 7+. Cách render phụ thuộc terminal/host. Ở các phiên bản mới, `Write-Host` có quan hệ với Information stream; **không dùng nó như cơ chế trả object cho caller**.

Dùng `Write-Output` hoặc biểu thức PowerShell để phát dữ liệu; `Write-Warning`, `Write-Information`, `Write-Verbose` cho thông báo phù hợp. Không nhúng ANSI vào ID, trường JSON hay giá trị lưu trữ.

## 29. PowerShell 7.2+: `$PSStyle` để tạo ANSI

Từ PowerShell 7.2, `$PSStyle` có các thành phần hỗ trợ sinh style sequences và lựa chọn output rendering:

```powershell
if ($PSVersionTable.PSVersion -ge [version]'7.2') {
    $green = $PSStyle.Foreground.Green
    $reset = $PSStyle.Reset
    Write-Host ("{0}[OK]{1} Hoàn tất" -f $green, $reset)
}
else {
    Write-Host '[OK] Hoàn tất' -ForegroundColor Green
}
```

`$PSStyle.Foreground.Green` sinh mã màu foreground; `$PSStyle.Reset` sinh sequence reset. **Windows PowerShell 5.1 không có biến `$PSStyle` này.** Không coi khả năng tạo sequence đồng nghĩa terminal hỗ trợ sequence.

Với host không tương tác hoặc yêu cầu `NO_COLOR`, mặc định nên xuất plain text. Mức độ tự động tôn trọng `NO_COLOR` phụ thuộc chương trình/runtime; một CLI cần quy tắc rõ.

## 30. `$PSStyle.OutputRendering` không là bộ lọc bảo mật

PowerShell 7.2+ có `$PSStyle.OutputRendering` với các chế độ như:

| Chế độ | Ý nghĩa gần đúng |
|---|---|
| `Ansi` | Cho phép các mã ANSI trong đường output được hỗ trợ |
| `PlainText` | Hướng tới output text không mang ANSI ở các đường render liên quan |
| `Host` | Hành vi có thể khác giữa host và redirect/pipe |

Hành vi chính xác phụ thuộc host, formatter và phiên bản; **không xem preference này là cơ chế loại mọi escape injection khỏi dữ liệu không tin cậy**.

Nếu phải tạm thay preference, khôi phục nó khi kết thúc:

```powershell
if ($PSVersionTable.PSVersion -ge [version]'7.2') {
    $previous = $PSStyle.OutputRendering
    try {
        $PSStyle.OutputRendering = 'PlainText'
        Write-Host 'Đây là chế độ output hiển thị plain.'
    }
    finally {
        $PSStyle.OutputRendering = $previous
    }
}
```

Module được import không nên thay preference toàn session rồi để nguyên, vì có thể làm thay đổi UI của code khác.

## 31. PowerShell: chiều rộng từ `RawUI.WindowSize`

Nhiều console hosts hỗ trợ `$Host.UI.RawUI.WindowSize.Width`:

```powershell
$width = $null

try {
    $width = [int]$Host.UI.RawUI.WindowSize.Width
}
catch {
    $width = $null
}

if ($null -eq $width -or $width -le 0) {
    $width = 80
}

Write-Output "Layout width=$width"
```

Đây là chiều rộng do **PowerShell host** cung cấp khi hỗ trợ. Không phải host nào cũng có RawUI: CI, remote runspace, IDE và host tùy biến có thể ném lỗi.

Đừng nhầm `$Host.UI.RawUI.BufferSize.Width` với `WindowSize.Width`: buffer cuộn có thể có bề rộng khác vùng nhìn thấy. Fallback `80` chỉ là lựa chọn bố cục, không chứng minh cửa sổ có 80 cột.

## 32. `[Console]::WindowWidth` có thể không khả dụng

.NET có `[Console]::WindowWidth` và `[Console]::IsOutputRedirected`, nhưng trong một số PowerShell hosts, console stream/handle không giống host UI.

```powershell
try {
    $redirected = [Console]::IsOutputRedirected
    $columns = [Console]::WindowWidth

    Write-Output "Redirected=$redirected"
    Write-Output "Console columns=$columns"
}
catch {
    Write-Output 'Host không cho phép đọc kích thước console.'
}
```

Kiểm tra stream thực tế và chọn fallback khi không có console. Không làm tác vụ xử lý dữ liệu thất bại chỉ vì không đọc được độ rộng terminal.

## 33. `Write-Progress` không phải một record trong success pipeline

PowerShell có `Write-Progress` cho host hỗ trợ progress UI:

```powershell
for ($step = 1; $step -le 3; $step++) {
    $percent = [int](($step / 3.0) * 100)
    Write-Progress -Activity 'Xử lý báo cáo' -Status "Bước $step/3" -PercentComplete $percent
}

Write-Progress -Activity 'Xử lý báo cáo' -Completed
Write-Output 'Kết quả dữ liệu: OK'
```

Trong terminal/IDE khác nhau, progress có thể được hiển thị theo nhiều kiểu hoặc bị ẩn. Nó không là object kết quả. Trong CI nên dùng log có nhịp hợp lý, không liên tục redraw hoặc ghi quá nhiều tiến độ.

## 34. Bảng PowerShell có thể bị cắt khi terminal hẹp

`Format-Table` phục vụ **trình bày**, không phải lưu dữ liệu:

```powershell
$items = @(
    [pscustomobject]@{ Name='report-a'; State='OK'; Duration=12 }
    [pscustomobject]@{ Name='report-rat-dai-voi-dau-cach'; State='WARN'; Duration=5 }
)

$items | Format-Table Name, State, Duration
```

Khi host hẹp, formatter có thể rút ngắn hoặc ẩn một số giá trị. Không lấy output bảng đã được format làm input nghiệp vụ cho `ConvertTo-Json` hay bước lọc object sau.

```powershell
# Cho máy: giữ object, serialize schema.
$items | ConvertTo-Json -Depth 3

# Cho người: có thể thay đổi theo display width.
$items | Format-Table -AutoSize
```

`-AutoSize` có thể phải thu nhiều object trước khi tính width, không phù hợp với một pipeline vô hạn hoặc dataset rất lớn. Layout hẹp nên có chế độ vertical record thay vì cắt các giá trị quan trọng mà không báo.

## 35. Khác biệt PowerShell 5.1/7+ và terminal Windows

Những điểm cần nhớ:

- Windows PowerShell 5.1 **không có `$PSStyle`**; `Write-Host -ForegroundColor` được dùng rộng rãi.
- PowerShell 7.2+ cung cấp `$PSStyle` và các tùy chọn output rendering tiện lợi hơn.
- Windows Terminal/console host hiện đại thường hỗ trợ ANSI/VT, nhưng host cũ hoặc app nhúng có thể khác.
- Native command có thể phát ANSI thẳng vào luồng byte; cách hiển thị/redirect phụ thuộc host, runtime và cấu hình.
- `$OutputEncoding`, `[Console]::OutputEncoding` và `-Encoding` liên quan **encoding**, không phải độ rộng display cells.
- `RawUI.WindowSize`, `[Console]::WindowWidth` và output thực tế có thể cung cấp các góc nhìn khác nhau.

Không tự bật chế độ VT hoặc chỉnh màu toàn phiên từ library dùng chung mà không có hợp đồng với host. Chọn trình bày tối giản, có fallback và giữ success pipeline object không nhiễm ANSI.

## 36. Đối chiếu Bash và PowerShell

| Mục tiêu | Bash/Unix | PowerShell |
|---|---|---|
| In SGR | `printf '\033[31m...'` | Raw ANSI nếu host hỗ trợ hoặc `$PSStyle` |
| Màu host | `tput setaf` | `Write-Host -ForegroundColor` |
| Reset | `ESC[0m`, `tput sgr0` | `$PSStyle.Reset` trên 7.2+ |
| stdout là TTY? | `[[ -t 1 ]]` | `[Console]::IsOutputRedirected` khi host cho phép |
| stderr là TTY? | `[[ -t 2 ]]` | Kiểm tra Console/host tương ứng |
| Hỏi width | `tput cols`, `stty size` | `$Host.UI.RawUI.WindowSize.Width` |
| Resize | `SIGWINCH` nếu hỗ trợ | Host/console-specific resize |
| Progress UI | `\r`, EL có điều kiện | `Write-Progress` |
| Dữ liệu máy đọc | Stdout plain/structured bytes | Object pipeline/plain serialization |
| Tắt màu | `NO_COLOR`, TTY/capability | Chính sách CLI/host và `$PSStyle` |
| Không có terminal | Plain text | Không đòi RawUI/host progress |

Hai ngôn ngữ không có mô hình output giống hệt: Bash làm việc với byte streams, còn PowerShell thường trao object giữa các cmdlet. Phải xác định nơi định dạng được chuyển thành text và nơi điều khiển terminal có thể hoạt động.

## 37. Terminal control không chỉ có SGR: CSI và OSC

Các mã màu SGR là một nhóm nhỏ. Terminal hiện đại có thể xử lý:

- **CSI cursor/mode controls:** di chuyển con trỏ, xóa dòng/màn hình, ẩn hoặc hiện con trỏ.
- **Alternate screen:** một màn hình đệm riêng cho ứng dụng toàn màn hình, phải thoát/khôi phục đúng.
- **OSC 0/2:** yêu cầu thay title của cửa sổ/tab ở một số terminal.
- **OSC 8:** biểu diễn hyperlink trong terminal có hỗ trợ.
- **OSC 52:** một số terminal hỗ trợ tương tác clipboard qua control sequence.
- **Device status/query sequences:** có thể khiến terminal trả thông tin hoặc thay đổi input/output flow.

Mẫu cấu trúc OSC thường bắt đầu bằng `ESC ]` và kết thúc bằng BEL hoặc `ESC \` theo giao thức tương ứng. Đây là **mô tả ký hiệu**, không phải đoạn mã thực thi OSC.

Không tự phát OSC từ tên file, URL hoặc log nhận từ người dùng. Nếu muốn hỗ trợ clickable links, cần kiểm tra URI scheme, escape control bytes, giới hạn độ dài, có fallback hiển thị URL thường và không nhúng URL chưa tin cậy vào control sequence.

## 38. Terminal escape injection từ dữ liệu không tin cậy

Một tên file, kết quả build hoặc log của hệ thống ngoài có thể chứa ký tự `ESC`, `CR`, `BS`, ký tự bidi hoặc đoạn control-like text. Nếu in nguyên bản lên terminal, kẻ tấn công có thể khiến người xem thấy **nội dung khác với byte thực**, giả mạo prompt, che dòng cảnh báo, đổi màu hoặc kích hoạt những tính năng terminal được hỗ trợ.

```bash
# Ví dụ dữ liệu mô phỏng chứa ký tự ESC.
untrusted=$'user\033[31m'

# Không in trực tiếp ở terminal khi chưa xử lý:
# printf '%s\n' "$untrusted"

# Bash-specific: %q tạo biểu diễn shell-escaped để xem diagnostics.
printf 'Giá trị đã escape: %q\n' "$untrusted"
```

`printf '%q'` là tiện ích biểu diễn của Bash, không phải parser hay escape format portable với POSIX `sh` hoặc mọi ngôn ngữ. Nó giúp tránh thực thi trực tiếp một số control bytes khi **hiển thị dữ liệu debug**; với audit/log dài hạn vẫn cần schema encoding/escaping rõ và xử lý Unicode format controls.

Trong PowerShell, có thể tạo một **biểu diễn JSON escaped** thay vì in giá trị thô:

```powershell
$untrusted = 'user' + [char]27 + '[31m'
$encoded = ConvertTo-Json -InputObject $untrusted -Compress
Write-Output "Escaped data=$encoded"
```

JSON serialization có thể escape ASCII control characters như `ESC`, nhưng không tự loại mọi ký tự gây nhầm thị giác như bidirectional formatting. Khi cần an toàn nghiêm ngặt, dùng thư viện sanitize theo miền dữ liệu và render escaped/control-visible text.

**Reset màu sau nội dung không đủ để bảo vệ:** kẻ tấn công có thể chèn control sequence khác SGR trước khi reset; không chỉ có mỗi thay màu.

## 39. Chống log spoofing và rủi ro terminal state

Ba kiểu output nên được đối xử khác nhau:

| Nguồn | Có nên render raw ANSI? | Cách tiếp cận |
|---|---|---|
| UI do ứng dụng tự tạo, sequence cố định | Có điều kiện | TTY/capability + reset |
| Dữ liệu người dùng, filenames, response bên ngoài | Không mặc định | Escape control/bidi và encode schema |
| JSON/CSV/artifact cho máy | Không | Không trộn presentation bytes |
| Log CI cần audit | Hạn chế | Plain text, timestamps, structured fields |

Nếu một log chứa `\r`, nhiều dòng có thể bị hiển thị đè nhau trong viewer mặc dù file vẫn giữ toàn bộ bytes. Khi cần kiểm chứng, xem bản ghi có escape encoding hoặc biểu diễn hex an toàn thay vì chỉ đọc bản render trên terminal.

Không dùng pattern-match chỉ xóa `ESC[...m` như một hàng rào bảo mật; còn các mã CSI, OSC, C0/C1 và các ký tự invisible khác. Một terminal-emulator khác có thể nhận diện chuỗi khác nhau, nên **quy tắc sanitize phải chặt hơn quy tắc tô màu**.

## 40. Accessibility: không chỉ dựa vào màu hoặc animation

CLI cần dùng được khi người dùng:

- Dùng theme tối/sáng và màu tùy chỉnh.
- Bị hạn chế phân biệt màu.
- Dùng screen reader hoặc terminal hiển thị không có ANSI.
- Đọc log đã redirect trong trình soạn thảo.
- Làm việc trên terminal 40 cột hoặc cửa sổ remote.
- Có công cụ xem log không xử lý CR/ANSI giống terminal.

Thực hành tốt:

1. Dùng nhãn `[OK]`, `[WARN]`, `[ERROR]` kèm nội dung rõ, không chỉ đỏ/xanh.
2. Hỗ trợ `--no-color`/`NO_COLOR` khi CLI thuộc quyền thiết kế của bạn.
3. Tránh blink, animation nhanh và cập nhật từng mili-giây.
4. Có chế độ progress theo **dòng log bình thường**.
5. Không cắt dữ liệu quan trọng mà không có dấu hiệu rõ hoặc cách xem đầy đủ.
6. Không ẩn cursor hoặc dùng alternate screen nếu không bảo đảm cleanup/restore khi lỗi trong giới hạn có thể xử lý.

Một output plain text tốt nên đủ để giải quyết vấn đề mà không cần màu.

## 41. Dạng text có schema không được phụ thuộc màu và width

Xét một record nghiệp vụ:

```text
id=42
state=failed
reason=input invalid
```

Khi in cho người, UI có thể tô màu `state=failed` thành đỏ và căn cột tùy width. Nhưng **dữ liệu chuẩn** phải tồn tại độc lập với giao diện.

```powershell
$record = [pscustomobject]@{
    Id = 42
    State = 'failed'
    Reason = 'input invalid'
}

# Máy đọc:
$record | ConvertTo-Json -Compress

# Người đọc:
Write-Host ("[ERROR] {0}: {1}" -f $record.Id, $record.Reason) -ForegroundColor Red
```

Không đưa output từ `Format-Table`/`Write-Host` vào JSON serializer rồi mong khôi phục nguyên object. Nếu parser phụ thuộc cột, ANSI và terminal width sẽ biến UI thành một API mong manh.

## 42. Thực hành A — Bash: chỉ tô màu khi stderr có TTY

Bài thực hành độc lập trong Bash, không ghi tệp và không thay đổi cấu hình terminal:

```bash
print_status() {
  local label=${1-}

  if [[ -t 2 && -z ${NO_COLOR-} && ${TERM:-dumb} != dumb ]]; then
    printf '\033[32m%s\033[0m\n' "$label" >&2
  else
    printf '%s\n' "$label" >&2
  fi
}

print_status '[OK] Bước thử nghiệm hoàn tất'

NO_COLOR=1 print_status '[OK] Chế độ không màu'

unset -f print_status
```

**Kỳ vọng:** lời gọi đầu có thể hiển thị xanh nếu terminal và các biến môi trường cho phép; lời gọi thứ hai **không tự thêm mã màu**. Với `stderr` được redirect/pipe, cả hai lời gọi đều đi theo nhánh plain text.

**Tự kiểm tra:** vì sao bài dùng `-t 2`, không phải `-t 1`? Nếu redirect stdout của script sang `data.json` nhưng stderr vẫn là TTY, trạng thái màu của từng luồng có giống nhau không?

## 43. Thực hành B — Bash: progress có fallback cho CI

```bash
report_progress() {
  local percent=${1-}
  local message=${2-}

  # Chỉ chấp nhận số nguyên 0..100, không dùng raw input vào mã điều khiển.
  if [[ ! $percent =~ ^[0-9]+$ ]] || (( 10#$percent > 100 )); then
    printf 'Không hợp lệ: percent\n' >&2
    return 2
  fi

  if [[ -t 2 && -z ${NO_COLOR-} && ${TERM:-dumb} != dumb ]]; then
    printf '\r\033[0K%s: %d%%' "$message" "$percent" >&2
  else
    printf '%s: %d%%\n' "$message" "$percent" >&2
  fi
}

report_progress 10 'Processing'
report_progress 75 'Processing'
report_progress 100 'Processing'

# Nếu đã vẽ trên một dòng tương tác, kết thúc bằng LF.
if [[ -t 2 && -z ${NO_COLOR-} && ${TERM:-dumb} != dumb ]]; then
  printf '\n' >&2
fi

unset -f report_progress
```

**Điểm quan trọng:** `CR + EL` chỉ là UI; khi không có TTY, người đọc log nhận **ba dòng có nhãn**. Đây là ví dụ ngắn, không có refresh timer hoặc terminal screen management.

**Cẩn thận:** biến `message` trong ví dụ phải đến từ chuỗi đáng tin cậy do ứng dụng đặt. Nếu message lấy từ file hay người dùng, phải **escape control bytes** trước khi in, kể cả ở chế độ plain.

## 44. Thực hành C — Bash: số byte khác số ký tự và số cột

```bash
demo='中A'

printf 'Text=<%s>\n' "$demo"
printf 'Bytes='
printf '%s' "$demo" | wc -c
printf 'Bash length=%s\n' "${#demo}"

printf 'Byte count của text có SGR='
styled="$(printf '\033[32m%s\033[0m' "$demo")"
printf '%s' "$styled" | wc -c
```

Với UTF-8 locale, `中A` thường có **4 bytes**, Bash length **2**, nhưng hiển thị khoảng **3 cells**. Khi có SGR, byte count tăng thêm mà display width của text vẫn về cơ bản như cũ.

Không kết luận số cột chỉ từ kết quả `wc -c` hoặc `${#demo}`; hãy kiểm thử bằng thư viện display-width hoặc terminal render đích. Nếu in lên file và xem như văn bản thuần, `styled` chứa control bytes làm dữ liệu không còn sạch.

## 45. Thực hành D — thử bố cục hẹp/rộng mà không phụ thuộc terminal thật

Đặt trước ba mức width giả lập và chọn bố cục bằng shell logic:

```bash
render_demo() {
  local width=${1-}

  if [[ ! $width =~ ^[0-9]+$ ]]; then
    printf 'Width không hợp lệ\n' >&2
    return 2
  fi

  if (( 10#$width < 60 )); then
    printf '%s\n' 'Name: daily-report' 'State: OK'
  elif (( 10#$width < 100 )); then
    printf '%s\n' 'daily-report  OK'
  else
    printf '%s\n' 'NAME           STATE          DURATION' \
      'daily-report   OK             12s'
  fi
}

render_demo 40
render_demo 80
render_demo 120

unset -f render_demo
```

Bài không resize terminal; nó chỉ mô phỏng quyết định theo width. Đây là **logic presentation layer**, không phải thay đổi dữ liệu nghiệp vụ.

Với dữ liệu Unicode hoặc ANSI thật, không dùng `printf %-20s` rồi cho rằng đã căn chuẩn mọi ký tự: số độ rộng format thường khác display-cell width. Một bảng dùng để đọc CSV/JSON cần serializer riêng, không được tạo schema theo layout terminal.

## 46. Thực hành E — PowerShell: trả object riêng thông báo có màu

Bài chạy trên Windows PowerShell 5.1 và PowerShell 7+:

```powershell
function Get-SampleReport {
    Write-Host '[INFO] Đang lấy báo cáo.' -ForegroundColor Cyan

    [pscustomobject]@{
        Id = 42
        State = 'OK'
        Count = 3
    }
}

$report = Get-SampleReport

Write-Output "Result type: $($report.GetType().Name)"
$report | ConvertTo-Json -Compress

Remove-Item Function:Get-SampleReport
```

**Kỳ vọng:** `$report` là object có thuộc tính `Id`, `State` và `Count`. Dòng `Write-Host` phục vụ host và không biến thành một thuộc tính của object trong pipeline.

Nếu API cần trả JSON cho máy, **đừng dùng `Write-Host` để tạo chuỗi JSON**. Với ngữ cảnh tự động hóa nhạy cảm về log, có thể chuyển thông báo sang `Write-Information` hoặc stream tương ứng và tôn trọng chế độ quiet.

## 47. Thực hành F — PowerShell: fallback khi không có RawUI

```powershell
function Get-DisplayWidth {
    try {
        $value = [int]$Host.UI.RawUI.WindowSize.Width
        if ($value -gt 0) {
            return $value
        }
    }
    catch {
        # Không có RawUI ở host hiện tại.
    }

    return 80
}

$width = Get-DisplayWidth

if ($width -lt 60) {
    Write-Output 'Name: report'
    Write-Output 'State: OK'
}
else {
    Write-Output 'report    OK'
}

Remove-Item Function:Get-DisplayWidth
```

Trong PowerShell, `return $value` phát một giá trị vào **Success stream**, không đặt process exit code như Bash `return N`. Bài kiểm tra khả năng đo width và có fallback, không yêu cầu terminal interactive.

Khi output chuyển vào máy khác, vẫn nên dùng object có schema thay vì kết quả bảng đã cắt theo width của host.

## 48. Thực hành G — biểu diễn an toàn dữ liệu có ESC

Bash: tạo một chuỗi chứa ESC **trong bộ nhớ**, nhưng chỉ in bản escaped:

```bash
untrusted=$'log-entry\033[31m'
printf 'Safe view: %q\n' "$untrusted"
```

PowerShell: chuyển control characters thành biểu diễn trong JSON string:

```powershell
$untrusted = 'log-entry' + [char]27 + '[31m'
$escaped = ConvertTo-Json -InputObject $untrusted -Compress
Write-Output "Safe view: $escaped"
```

**Không thử in raw `$untrusted`** rồi tin rằng `ESC[0m` cuối cùng đã “chặn” mọi rủi ro. Bài chỉ minh họa escape một control byte; trong log có thể còn bidi formatting, OSC và các ký tự không nhìn thấy khác cần chính sách sanitize chuyên dụng.

## 49. Trạng thái terminal ẩn con trỏ và alternate screen

Một số terminal hỗ trợ sequence riêng để **ẩn/hiện con trỏ** hoặc chuyển sang **alternate screen**. Chúng hữu ích cho TUI toàn màn hình nhưng có rủi ro nếu ứng dụng lỗi và không trả terminal về trạng thái cũ.

```text
Ký hiệu minh họa (không phát trực tiếp):
ESC[?25l   → yêu cầu ẩn con trỏ
ESC[?25h   → yêu cầu hiện con trỏ
ESC[?1049h → chuyển sang alternate screen trên terminal có hỗ trợ
ESC[?1049l → trở lại màn hình chính trên terminal có hỗ trợ
```

**Không kích hoạt các chế độ này trong shell library hoặc CI logs.** Với ứng dụng TUI thật, phải có một cơ chế cleanup/restore khi process có cơ hội chạy (ví dụ `finally` hoặc signal handler thích hợp), và phương án phục hồi khi process bị kill không chạy handler.

Một số terminal có sequence khôi phục/reset, nhưng không nên coi việc gửi một “reset-all” không kiểm chứng là giải pháp an toàn cho mọi terminal hoặc session đang dùng.

## 50. Bảng chẩn đoán các lỗi màu, ký tự điều khiển và độ rộng

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| File log chứa `^[ [31m` hoặc ký tự lạ | App phát ANSI vào output đã redirect | Kiểm tra TTY, tắt color/animation với file |
| Prompt vẫn đỏ sau khi command xong | Quên SGR reset | Reset sau mỗi đoạn, cleanup khi có thể |
| `TERM=dumb` nhưng app vẫn phát màu | Hardcode escape hoặc bỏ qua capability | Chế độ plain text khi TERM hạn chế |
| `NO_COLOR=1` không có tác dụng | Ứng dụng không hỗ trợ hoặc có override | Kiểm tra tài liệu CLI, dùng `--color=never` nếu có |
| `tput` báo lỗi | TERM thiếu/sai, terminfo không có | Chọn fallback, không set TERM giả |
| Progress sinh nhiều ký hiệu `^M` trong log | `\r` được lưu như byte thay vì redraw | Tắt animation khi không có TTY |
| Dòng mới ngắn hơn dòng cũ còn ký tự dư | CR chỉ đưa con trỏ về đầu dòng | Dùng EL có điều kiện hoặc in khoảng đệm |
| Bảng tiếng Việt/emoji lệch cột | Đếm byte/code points thay display cells | Dùng thư viện cell-width/grapheme |
| `printf %-20s` lệch với `中` | Format width không theo renderer | Tránh tự căn Unicode chỉ bằng strlen |
| ANSI-colored string bị cắt làm màu lan | Cắt giữa một SGR sequence | Truncate theo cell và giữ reset |
| CI output bị mất dòng lỗi | Control chars ghi đè trong viewer | Log plain/escaped, không dùng redraw |
| App làm terminal mất con trỏ | TUI quên restore sau lỗi | Cleanup terminal modes; library TUI |
| `stty size` báo lỗi | Không có controlling TTY | Bỏ tính năng hoặc fallback |
| `COLUMNS` không khớp cửa sổ | Biến cũ hoặc bị override | Query terminal/host lại |
| Resize nhưng UI không thay đổi | Không đo lại width / handler không chạy | Redraw trên resize khi có hỗ trợ |
| PowerShell `$PSStyle` là null | Windows PowerShell 5.1/phiên bản trước 7.2 | Guard version; dùng Write-Host fallback |
| `RawUI.WindowSize` ném lỗi | Host/remote runspace không có RawUI | Try/catch và plain output |
| PowerShell pipeline có thêm banner | Trộn output data và log UI | Giữ object success stream sạch |
| Màu khó đọc trên nền sáng/tối | Theme/contrast không được kiểm tra | Nhãn text, cho phép tắt màu |
| Tên file chứa ESC làm lệch log | Render input không tin cậy trực tiếp | Escape/sanitize control characters |
| `grep`/tool khác thêm mã màu vào pipeline | Tool tự bật color mode | Dùng `--color=never` nếu có, kiểm tra TTY |
| Terminal Windows không hiểu raw ANSI | Host hoặc VT mode không phù hợp | Dùng host API/fallback, không ép raw ANSI |
| Full-screen TUI phá bố cục sau cancel | Không khôi phục cursor/screen/mode | Cleanup/restore và recovery plan |

Một quy trình debug có ích: xác nhận **output đang vào TTY, pipe hay file** → kiểm tra `TERM`/host và `NO_COLOR` → xem dữ liệu có escape/control bytes không → kiểm tra size thực và Unicode width → xác minh có reset/restore sau lỗi → thử chế độ plain text.

## 51. Checklist trước khi phát hành CLI có màu và responsive output

1. **Tách dữ liệu và UI.** JSON/CSV/object không được tự ý chứa SGR, CR hoặc thông báo progress.
2. **Kiểm tra đúng stream được ghi.** Bash `-t 1` cho stdout, `-t 2` cho stderr; PowerShell kiểm tra host/console phù hợp.
3. **Có fallback không màu.** Khi `TERM=dumb`, `NO_COLOR` hoặc không có TTY, dùng plain output.
4. **Có chế độ người dùng chủ động chọn.** Ví dụ `--color=auto/always/never`, tài liệu hóa precedence.
5. **Không phát animation vào CI log.** Khi redirect, ghi các dòng tiến độ có nhãn thay vì CR/EL.
6. **Reset style sau mỗi đoạn.** Không để màu/underline/reverse lan sang prompt hoặc record khác.
7. **Tránh sequence phá màn hình** như xóa toàn màn hình, alternate-screen và ẩn con trỏ nếu không có mục tiêu TUI rõ.
8. **Dùng capability thay vì đoán** khi cần portable; `TERM`/`tput` vẫn phải có fallback.
9. **Đừng xem `COLUMNS` là sự thật tuyệt đối.** Chọn width từ đúng terminal/host và validate số.
10. **Thiết kế layout hẹp.** Dùng vertical format hoặc ít cột, tránh auto-wrap làm rối quan hệ field.
11. **Phân biệt UTF-8 bytes, code points, grapheme và display cells.**
12. **Không cắt string ở byte offset tùy ý.** Giữ nguyên Unicode code points/graphemes và reset ANSI.
13. **Đừng căn bảng Unicode bằng mỗi `strlen`/`wc -m`.** Chọn thư viện chuyên về display width.
14. **Không render dữ liệu đầu vào chưa tin cậy với raw control codes.** Escape CR/ESC/OSC và xét cả bidi controls.
15. **Không coi regex chỉ xóa SGR là đủ sanitize terminal.**
16. **Không dùng riêng màu để báo lỗi.** Luôn có nhãn và nội dung văn bản rõ.
17. **Không biến lỗi không có terminal thành lỗi nghiệp vụ.** Tool chạy trong CI vẫn phải hoàn thành tác vụ nếu hợp đồng không cần UI.
18. **Guard phiên bản PowerShell.** `$PSStyle` cần 7.2+, `RawUI` không bắt buộc mọi host.
19. **Giữ output object PowerShell sạch.** `Write-Host` và `Write-Progress` phục vụ trình bày, không thay dữ liệu success pipeline.
20. **Kiểm thử rộng 40/80/120 cột, narrow/resize, theme sáng/tối và Unicode.**
21. **Kiểm thử redirect/pipe/SSH/container/CI.** Đầu ra không được làm hỏng parser/log.
22. **Dọn trạng thái terminal khi có thể.** Khôi phục cursor và screen modes khi rời TUI, đồng thời thừa nhận giới hạn khi bị kill cưỡng bức.

## 52. Câu hỏi tự kiểm tra

1. Shell và terminal emulator có phải cùng một chương trình không?
2. Một lệnh chạy trong terminal có chắc stdout của nó là TTY không?
3. Vì sao ANSI SGR không nên được nhúng vào dữ liệu JSON?
4. Byte `0x1B` là gì và khác chuỗi text `\033` ra sao?
5. `ESC[31m` và `ESC[0m` có ý nghĩa gì?
6. Vì sao dùng `printf` thường đáng tin hơn `echo -e` khi phát ESC?
7. Màu 8 màu, 256 màu và true color khác nhau ở tham số SGR thế nào?
8. `ESC[39m` và `ESC[0m` khác nhau ở phạm vi reset nào?
9. CR và LF khác nhau thế nào khi hiển thị progress?
10. Vì sao một dòng progress mới ngắn hơn có thể còn ký tự dư?
11. Tab và backspace có bảo đảm dàn cột Unicode đúng không?
12. `[[ -t 1 ]]` và `[[ -t 2 ]]` kiểm tra điều gì?
13. Khi `NO_COLOR=1`, có phải mọi chương trình đều tự tắt màu không?
14. Vì sao `TERM=xterm-256color` không chứng minh terminal thực có 256 màu?
15. `tput cols` và `tput colors` truy vấn hai khía cạnh gì?
16. Trong SSH không cấp PTY và CI log, nên chọn UI thế nào?
17. `COLUMNS=120` có thay đổi độ rộng cửa sổ thực không?
18. Tại sao một ký tự `中` có thể chiếm hai display cells?
19. Grapheme cluster khác Unicode code point như thế nào?
20. Vì sao emoji ZWJ không thể căn đúng chỉ bằng code point count?
21. Độ dài byte của chuỗi chứa ANSI có phản ánh display width không?
22. Khi truncate một string có màu, tại sao phải giữ cả reset sequence?
23. `SIGWINCH` thường biểu đạt điều gì?
24. `$Host.UI.RawUI.WindowSize.Width` có luôn tồn tại trong PowerShell không?
25. `$PSStyle` thường có từ phiên bản PowerShell nào?
26. `Write-Host` và `Write-Output` khác nhau ra sao với consumer pipeline?
27. `Write-Progress` có phải dữ liệu nghiệp vụ trên success stream không?
28. Tại sao `Format-Table` không nên là bước trước JSON serialization?
29. OSC có thể làm những việc nào ngoài tô màu?
30. Vì sao chỉ xóa `ESC[...m` không phải terminal sanitizer hoàn chỉnh?
31. Hãy nêu một cơ chế tránh raw ESC injection trong Bash và PowerShell.
32. Vì sao UI cần nhãn `[ERROR]` dù đã tô đỏ?
33. Khi TUI ẩn con trỏ, nó cần làm gì nếu có cơ hội thoát bình thường?
34. Hãy mô tả phép thử tối thiểu cho output trên terminal 40 cột, file redirect và dữ liệu emoji.

**Gợi ý:** (1) không; (2) không, stdout có thể redirect; (3) làm sai schema; (4) ESC là byte, `\033` có thể là ký hiệu chưa được parse; (5) đỏ và reset; (6) format rõ và nhất quán; (7) 30–37, 38;5;n, 38;2;R;G;B; (8) foreground-only so với reset tổng; (9) về đầu dòng so với xuống dòng; (10) CR không tự xóa dư; (11) không; (12) stdout và stderr tương ứng; (13) không; (14) biến có thể sai; (15) width và palette capability; (16) plain text/log theo dòng; (17) không; (18) East Asian wide; (19) grapheme có thể gồm nhiều code points; (20) có ZWJ/variation/modifier; (21) không; (22) tránh rò style; (23) thay kích thước terminal; (24) không; (25) từ 7.2; (26) data object so với host UI; (27) không; (28) format records khác object; (29) title/hyperlink/clipboard tùy terminal; (30) còn CSI/OSC/CR và nhiều điều khiển khác; (31) `printf %q` hoặc JSON-escaped view, kèm chính sách kiểm soát unicode/control; (32) color không đủ cho accessibility/log; (33) restore cursor/screen modes; (34) kiểm tra width, fallback, no-color/pipe và display cells.

**Ghi nhớ:** terminal là một **môi trường diễn giải**, không phải lúc nào cũng là nơi nhận text thuần. Màu SGR và CSI/OSC thuộc lớp hiển thị; chiều rộng tính bằng **display cells**, không phải bytes; Bash và PowerShell có các khả năng/host khác nhau. Một CLI đáng tin cậy phải tách data khỏi UI, tôn trọng TTY và chế độ không màu, kiểm soát control sequences, xử lý Unicode và resize có fallback, để vẫn đúng khi chạy trong CI, pipeline và terminal hẹp.
