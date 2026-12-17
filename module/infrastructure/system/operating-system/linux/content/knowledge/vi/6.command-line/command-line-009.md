# Biến môi trường, PATH và tệp cấu hình phiên Bash

## Mục tiêu và phạm vi

Một lệnh chạy được trong terminal chưa chắc chạy được trong một script hoặc dịch vụ. Hai phiên có thể nhận những biến khác nhau, dùng thứ tự tìm chương trình khác nhau hoặc đọc những tệp khởi tạo khác nhau. Khi quản trị Ubuntu, cần xác định được nguồn của khác biệt thay vì liên tục cài lại công cụ.

Sau bài học, bạn có thể:

- Phân biệt biến shell với biến được xuất vào môi trường tiến trình con.
- Gán, đọc, export, truyền tạm và bỏ một biến đúng phạm vi.
- Giải thích cách `PATH` tham gia tìm chương trình, kiểm tra lệnh thực sự được chọn.
- Phân biệt shell tương tác, shell đăng nhập và script Bash thông thường.
- Chọn tệp cấu hình phù hợp, kiểm tra trước khi áp dụng và có cách hoàn tác.
- Thực hành bằng biến mẫu và tệp khởi tạo riêng, không cần quyền quản trị.

Ví dụ áp dụng cho Bash trên Ubuntu. Nếu shell thực tế là Zsh, Fish hoặc Bash chạy ở chế độ tương thích `sh`, không áp dụng máy móc bảng tệp khởi tạo của bài này. Thay đổi môi trường Bash cá nhân cũng không tự cấu hình lại một dịch vụ do systemd quản lý.

## 1. Biến shell và biến môi trường khác nhau ở phạm vi truyền đi

Một biến shell giữ giá trị trong shell đang chạy. Một biến được đánh dấu `export` sẽ được đưa vào môi trường của các chương trình được shell khởi chạy sau đó.

```bash
study_topic='linux'
printf '%s\n' "$study_topic"
```

Lệnh gán không có khoảng trắng quanh dấu `=`. `study_topic = linux` không phải phép gán tương đương: shell có thể hiểu `study_topic` là tên lệnh và các phần còn lại là đối số.

Dùng dấu nháy khi giá trị chứa khoảng trắng:

```bash
study_topic='Linux command line'
printf 'Chu de: %s\n' "$study_topic"
```

Trong cách dùng cơ bản, tên biến gồm chữ, số và dấu gạch dưới, không bắt đầu bằng số. Các biến ứng dụng thường dùng chữ hoa; biến tạm của bài dùng tên riêng để tránh đụng những biến quan trọng như `HOME`, `PATH` hoặc `SHELL`.

### Export không phải gửi biến ngược về hệ thống

```bash
export STUDY_TOPIC='Linux command line'
```

Từ lúc này, chương trình con được khởi chạy có thể nhận `STUDY_TOPIC`. Việc đó không sửa môi trường của terminal khác đã mở, của tiến trình cha hoặc của mọi người dùng trên máy.

```text
Shell cha
  STUDY_TOPIC đã export
        |
        +--> Chương trình con nhận bản môi trường khi được khởi chạy
        |
        +--> Chương trình con khác nhận môi trường ở lần khởi chạy của nó
```

Nếu tiến trình con tự thay đổi biến, nó không tự cập nhật shell cha. Nếu shell cha thay đổi giá trị sau khi một tiến trình con đã chạy, tiến trình đang chạy đó cũng không tự nhận bản mới.

Có thể hình dung đây là dữ liệu được truyền khi tạo tiến trình, không phải một bảng toàn cục mà tất cả tiến trình cùng chỉnh sửa trực tiếp.

### Giá trị rỗng và không có biến

```bash
study_note=''
unset study_note
```

Dòng đầu đặt biến thành chuỗi rỗng. Dòng sau bỏ biến khỏi shell. Hai trạng thái có thể được chương trình phân biệt.

Trong Bash, `export -n ten_bien` bỏ dấu export nhưng giữ giá trị shell nếu biến đang có. `unset ten_bien` bỏ biến; không dùng các thao tác này trên biến hệ thống chỉ để thử nghiệm.

## 2. Đọc biến và kiểm tra những gì tiến trình con nhận được

### Đọc trong shell

```bash
printf 'HOME=%s\n' "$HOME"
printf 'PATH=%s\n' "$PATH"
```

Dấu nháy kép cho phép mở rộng biến và giữ kết quả thành một đối số. Dấu nháy đơn giữ nguyên tên biến:

```bash
printf '%s\n' '$HOME'
printf '%s\n' "$HOME"
```

Dòng đầu in chuỗi `$HOME`; dòng sau in giá trị. Không cần đặt lại `HOME` để quan sát sự khác nhau.

### Kiểm tra môi trường

```bash
printenv HOME
printenv PATH
```

`printenv` là một chương trình con, nên nó cho thấy biến có trong môi trường được truyền đến nó. Một biến shell chưa export có thể đọc bằng `printf` trong shell nhưng không xuất hiện khi hỏi `printenv`.

Để xem thuộc tính của một biến trong Bash:

```bash
declare -p PATH
```

Ký hiệu thuộc tính `-x` trong kết quả biểu thị dấu export. Đây là công cụ chẩn đoán của Bash, không phải cú pháp dùng giống hệt trong mọi shell.

`env` không có đối số có thể in toàn bộ môi trường. Chỉ dùng khi cần và xem xét nội dung trước khi chia sẻ: môi trường đôi khi chứa token, thông tin proxy hoặc giá trị nhạy cảm. Đối với báo cáo lỗi, ưu tiên kiểm tra đúng những biến liên quan.

### Một số biến hay gặp

| Biến | Công dụng thường gặp | Điểm cần nhớ |
|---|---|---|
| `HOME` | Thư mục nhà của tài khoản | Không đồng nghĩa CWD và không dùng làm biến tạm |
| `PATH` | Danh sách thư mục tìm chương trình | Thứ tự và thành phần rỗng đều có ý nghĩa |
| `LANG` | Thiết lập locale chung | Không tự mô tả toàn bộ cấu hình locale nếu có biến ghi đè |
| `EDITOR` | Gợi ý trình soạn thảo cho ứng dụng hỗ trợ | Ứng dụng quyết định có dùng biến này hay không |
| `SHELL` | Thường chỉ shell đăng nhập được cấu hình | Không đủ để kết luận tiến trình shell hiện tại là gì |
| `BASH_VERSION` | Phiên bản Bash của shell Bash hiện tại | Có thể dùng để nhận diện ngữ cảnh Bash |

Không phải cứ đặt một biến là mọi chương trình sẽ làm theo. Tên biến và cách diễn giải phải được chương trình cụ thể hỗ trợ.

## 3. Truyền giá trị cho đúng phạm vi

Có ba nhu cầu khác nhau:

| Nhu cầu | Cách thể hiện điển hình | Thời gian tác động |
|---|---|---|
| Tính toán trong shell hiện tại | `study_value='demo'` | Đến khi đổi, unset hoặc shell kết thúc |
| Cho chương trình con về sau nhận | `export STUDY_VALUE='demo'` | Các lần khởi chạy sau trong phạm vi kế thừa đó |
| Chỉ một lần chạy chương trình | `STUDY_VALUE='demo' some_program` | Môi trường của lần gọi đó |

Với một chương trình ngoài shell, phép gán đứng trước tên lệnh có thể truyền giá trị cho một lần chạy mà không thay giá trị lâu dài của shell:

```bash
STUDY_VALUE='one-run' printenv STUDY_VALUE
```

Đây là cách hữu ích khi thử tùy chọn môi trường của công cụ. Đừng suy rộng mọi trường hợp hàm shell hoặc builtin đặc biệt như thể chúng là chương trình ngoài; bài thực hành dùng một Bash con để thấy rõ ranh giới tiến trình.

### Không mở rộng biến ở nhầm shell

So sánh hai dạng gọi Bash con:

```bash
bash -c 'printf "%s\n" "$STUDY_VALUE"'
bash -c "printf '%s\\n' \"$STUDY_VALUE\""
```

Trong dòng đầu, chuỗi lệnh được giữ bằng nháy đơn ở shell cha; Bash con tự mở rộng `STUDY_VALUE`. Trong dòng sau, shell cha có thể mở rộng biến trước khi Bash con nhận chuỗi lệnh. Bởi vậy, nhìn thấy một giá trị được in ra chưa chắc chứng minh biến đã được export.

Để kiểm chứng kế thừa, dùng cách để shell con tự đọc biến, như ví dụ nháy đơn ở phần thực hành. Tránh đưa giá trị tùy ý vào chuỗi mã lệnh khi có thể truyền bằng môi trường hoặc đối số rõ ràng.

## 4. PATH quyết định tìm chương trình ở đâu

`PATH` là một chuỗi các thư mục phân cách bằng dấu hai chấm `:`. Ví dụ minh họa:

```text
/usr/local/bin:/usr/bin:/bin
```

Khi cần tìm chương trình bên ngoài có tên không chứa `/`, shell dùng thứ tự các thư mục trong `PATH`. Nếu nhiều thư mục có chương trình cùng tên, thứ tự có thể quyết định phiên bản được chọn.

`PATH` chứa thư mục, không phải danh sách đường dẫn đến từng tệp thực thi. Thêm `/opt/example/bin/tool` vào `PATH` không phải cách đúng nếu mục tiêu là tìm chương trình `tool`; thư mục cần xét là `/opt/example/bin`.

### Không phải mọi lệnh đều được tìm bằng PATH

Bash còn có từ khóa, alias, hàm và builtin. Ví dụ `cd` là builtin cần thay đổi trạng thái shell hiện tại. Một hàm hoặc alias có thể làm cách gọi một tên lệnh khác với việc chạy tệp bạn vừa cài.

Các quy tắc tìm và bộ nhớ vị trí lệnh được mô tả trong mục Command Search and Execution của [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.pdf). Khi chẩn đoán, hãy kiểm tra trực tiếp thay vì chỉ nhìn giá trị PATH:

```bash
type -a printf
type -a bash
command -v bash
```

- `type -a` giúp nhìn nhiều cách shell nhận diện một tên.
- `command -v` cho biết cách tên đó được phân giải trong shell; kết quả không nhất thiết luôn là một đường dẫn tệp nếu tên là alias hoặc builtin.
- `which` có thể không phản ánh đầy đủ hàm, alias và builtin của shell; không dùng nó làm bằng chứng duy nhất.

Nếu tên lệnh có `/`, chẳng hạn `./tool` hoặc `/opt/example/bin/tool`, shell dùng đường dẫn đó thay vì tìm tên qua `PATH`. Tệp vẫn cần có quyền và định dạng thực thi phù hợp; dùng đường dẫn tuyệt đối không bỏ qua các điều kiện này.

### Bộ nhớ vị trí lệnh

Bash có thể ghi nhớ vị trí chương trình đã tìm. Khi một chương trình được di chuyển hoặc thay thế và kết quả phân giải không như dự kiến, kiểm tra bằng `type`, xem bảng `hash` khi cần và có thể dùng:

```bash
hash -r
```

Lệnh này xóa bảng vị trí lệnh đã nhớ trong Bash hiện tại. Nó không cài lại chương trình, sửa quyền thực thi hay thay đổi PATH của tiến trình khác.

## 5. Thêm thư mục vào PATH mà giữ được đường tìm hiện có

Phép gán sau sẽ thay toàn bộ PATH:

```bash
PATH='/opt/example/bin'
```

Khi đó các công cụ nằm ở thư mục khác có thể không còn được tìm bằng tên ngắn. Tệp của chúng không vì vậy mà bị gỡ khỏi máy. Nếu gặp `command not found` sau khi sửa PATH, hãy xem lại giá trị trước khi cài lại gói.

Đối với thử nghiệm, có thể đặt PATH riêng cho một lần chạy hoặc cho shell con. Khi thêm lâu dài, quyết định rõ:

- Thêm đầu danh sách nếu chủ ý ưu tiên công cụ ở thư mục mới.
- Thêm cuối nếu muốn các công cụ đã tìm thấy trước đó tiếp tục được ưu tiên.
- Chỉ thêm thư mục được tin cậy và có quyền quản lý phù hợp.
- Giữ các thành phần hiện có, tránh thêm trùng sau mỗi lần nạp cấu hình.

### Tránh thành phần rỗng và dấu chấm

Một thành phần rỗng trong PATH có thể chỉ thư mục hiện tại. Các dạng như `:/usr/bin`, `/usr/bin:` hoặc `/usr/bin::/bin` cần được chú ý. Đưa `.` vào PATH cũng khiến việc tìm lệnh phụ thuộc CWD.

Nếu CWD có một chương trình trùng tên với lệnh bạn định dùng, kết quả tìm có thể không như mong muốn. Để chạy có chủ ý một chương trình trong thư mục hiện tại, dùng `./ten_chuong_trinh` thay vì thêm `.` vào PATH.

### Ví dụ thêm cuối một lần

Đoạn dưới là ví dụ cấu hình shell, chỉ áp dụng sau khi bạn đã xác định đúng tệp khởi tạo cần dùng:

```bash
if [ -d "$HOME/.local/bin" ]; then
    case ":$PATH:" in
        *":$HOME/.local/bin:"*) ;;
        *) PATH="${PATH:+$PATH:}$HOME/.local/bin" ;;
    esac
fi
export PATH
```

Nó kiểm tra thư mục có tồn tại, không thêm lại nếu đã có và nối cuối danh sách. `${PATH:+$PATH:}` chỉ thêm phần PATH cũ cùng dấu phân cách khi giá trị cũ không rỗng; nhờ vậy đoạn thêm mới không tự tạo thành phần rỗng ở đầu.

Đoạn này không tự dọn các thành phần sai đã có sẵn và không xác nhận quyền sở hữu thư mục. Nếu `.local/bin` đã được cấu hình bởi tệp hiện có, không cần thêm một đoạn thứ hai chỉ vì nó xuất hiện trong bài học.

## 6. Bash đọc tệp cấu hình nào khi bắt đầu?

Hai câu hỏi độc lập cần trả lời:

1. Shell có tương tác hay không?
2. Shell có được khởi chạy theo dạng đăng nhập, tức login shell, hay không?

Một cửa sổ terminal mới thường mở shell tương tác nhưng có thể được cấu hình thành login shell. Một lệnh SSH từ xa, một script hoặc một dịch vụ lại có cách khởi chạy riêng. Không suy ra loại shell chỉ từ việc “mở cửa sổ mới”.

Trong Bash hiện tại, kiểm tra:

```bash
case $- in
    *i*) printf 'Shell tuong tac\n' ;;
    *) printf 'Shell khong tuong tac\n' ;;
esac

if shopt -q login_shell; then
    printf 'Login shell\n'
else
    printf 'Khong phai login shell\n'
fi
```

### Quy tắc chính cho Bash thông thường

| Cách khởi chạy | Nguồn cấu hình chính cần kiểm tra |
|---|---|
| Login shell | `/etc/profile`, rồi tệp người dùng đầu tiên tồn tại và đọc được theo thứ tự `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| Shell tương tác không đăng nhập | `~/.bashrc`; Ubuntu còn có cấu hình hệ thống Bash cần xem xét |
| Bash không tương tác thông thường | Không tự đọc các tệp trên như một phiên tương tác; có thể đọc tệp được chỉ bởi `BASH_ENV` |

Quy tắc lựa chọn tệp người dùng, các tùy chọn bỏ qua và trường hợp `BASH_ENV` được mô tả trong mục Bash Startup Files của [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.pdf). Các chế độ `sh`, POSIX, quyền đặc biệt và một số cách chạy từ xa có ngoại lệ; bảng này không thay thế việc kiểm tra cách gọi thực tế.

Điểm quan trọng là ba tệp login của người dùng không được tự đọc tuần tự tất cả. Nếu đã có `~/.bash_profile` đọc được, Bash không tự chuyển sang `~/.profile` sau đó, trừ khi tệp đầu tiên có lệnh nạp tiếp.

### Một tệp có thể chủ động nạp tệp khác

Trong cấu hình Ubuntu thường gặp, `~/.profile` có thể có đoạn nạp `~/.bashrc` khi đang chạy Bash. Các tệp hệ thống cũng có thể nạp thêm cấu hình. Vì thế, “không đọc trực tiếp” và “không bao giờ có hiệu lực” là hai nhận xét khác nhau.

Ví dụ về cơ chế nạp:

```bash
if [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

Dấu `.` thực thi nội dung tệp trong shell hiện tại. Đây là minh họa cách một tệp gọi tệp khác, không phải yêu cầu thêm đoạn này vào mọi tệp. Không tạo vòng nạp giữa `.profile` và `.bashrc`, và không tự tạo `.bash_profile` nếu chưa hiểu việc nó có thể che `.profile` hiện có.

Ubuntu có các lớp cấu hình như `/etc/bash.bashrc` và nội dung được gọi từ `/etc/profile`. Hãy đọc cấu hình thật trên máy trước khi kết luận; mô hình shell của Debian/Ubuntu được giới thiệu thêm trong [Debian Handbook: Shell Environment](https://www.debian.org/doc/manuals/debian-handbook/sect.shell-environment.en.html).

## 7. Chọn nơi đặt cấu hình theo mục đích

| Loại thiết lập | Nơi cân nhắc | Điều cần kiểm chứng |
|---|---|---|
| Alias, prompt, tiện ích tương tác Bash | `~/.bashrc` | Phiên hiện tại có đọc tệp không; không làm hỏng phiên không tương tác |
| Biến môi trường của phiên đăng nhập cá nhân | Tệp login thực sự được đọc, thường là `~/.profile` trong cấu hình Ubuntu phù hợp | Có `.bash_profile` hoặc `.bash_login` che tệp không |
| Môi trường của một script cụ thể | Cách gọi script hoặc cấu hình riêng được script hỗ trợ | Không dựa vào alias và trạng thái terminal cá nhân |
| Môi trường của dịch vụ | Cấu hình dịch vụ theo công cụ quản lý tương ứng | Không giả định dịch vụ kế thừa `.bashrc` của bạn |
| Cấu hình toàn hệ thống | Quy trình quản trị và tệp hệ thống phù hợp | Phạm vi mọi người dùng, quyền và cách nạp thực tế |

`/etc/environment` không phải một script Bash để đặt alias, hàm hoặc lệnh `export` tùy ý. Không giả định mọi cú pháp `$HOME` hoặc command substitution sẽ được diễn giải như khi source một tệp shell. Cách môi trường được tạo còn liên quan trình đăng nhập và các thành phần của hệ thống.

Trong phạm vi người mới, ưu tiên thay đổi có chủ đích ở tài khoản cá nhân, kiểm chứng loại phiên và giữ bản sao trước khi sửa. Không sửa tệp hệ thống chỉ để một công cụ riêng chạy được trong một terminal.

### Sửa tệp không cập nhật mọi tiến trình đang chạy

Lưu một dòng export vào tệp chỉ thay đổi nội dung trên đĩa. Nó cần được đọc bởi một phiên phù hợp mới tác động đến phiên đó. Terminal đã mở, trình soạn thảo đồ họa và dịch vụ đang chạy không tự cập nhật đồng thời.

Mở terminal mới chưa chắc là đăng nhập lại toàn bộ desktop. Nếu muốn ứng dụng đồ họa nhận môi trường phiên đăng nhập, cần kiểm tra cơ chế khởi tạo của desktop và cách ứng dụng được mở; không lấy kết quả trong Bash làm bằng chứng cho toàn bộ phiên đồ họa.

## 8. Nạp cấu hình và hoàn tác có kiểm soát

Có hai thao tác khác nhau:

```bash
bash file-cau-hinh
. file-cau-hinh
```

Dòng đầu khởi chạy Bash để thực thi tệp trong tiến trình con; thay đổi biến thông thường ở đó không quay về shell cha. Dòng sau thực thi trong shell hiện tại, nên có thể thay biến, alias, thư mục làm việc và tùy chọn của chính shell đang dùng.

Trong Bash, `source file-cau-hinh` tương đương cách dùng dấu `.`. Chỉ nạp tệp bạn đã xem và tin cậy vì đây là thực thi lệnh, không chỉ đọc dữ liệu.

### Quy trình cho một chỉnh sửa cá nhân

1. Xác nhận loại shell và tệp thật sự được đọc.
2. Đọc nội dung hiện có, gồm điều kiện thoát sớm hoặc đoạn nạp tệp khác.
3. Sao lưu tệp đang có bằng tên riêng, ghi lại thay đổi dự định thực hiện.
4. Sửa một thiết lập nhỏ, không chép đè toàn bộ cấu hình mặc định.
5. Kiểm tra cú pháp bằng `bash -n duong_dan_tep`.
6. Thử trong một Bash con hoặc một terminal mới phù hợp, giữ terminal cũ đang hoạt động.
7. Kiểm tra giá trị biến, loại lệnh được tìm và kết quả thực thi.
8. Nếu sai, khôi phục bản sao rồi mở lại loại phiên tương ứng để kiểm chứng.

Kiểm tra `bash -n` chỉ phát hiện một số lỗi cú pháp; nó không chứng minh đường dẫn tồn tại, biến đúng phạm vi hay lệnh trong tệp an toàn. Nạp lại một tệp nhiều lần còn có thể lặp thao tác nối PATH hoặc các tác dụng phụ khác nếu tệp không được viết để chịu được việc đó.

Khôi phục nội dung tệp không tự đảo ngược mọi thay đổi đã chạy trong shell hiện tại. Khi cần một trạng thái sạch để kiểm chứng, dùng phiên mới có cách khởi chạy đã biết.

## 9. Thực hành trong môi trường riêng

Các biến mẫu không chứa bí mật. Không đặt lại `HOME`, không sửa PATH toàn cục và không chỉnh tệp cá nhân thật để hoàn thành phần bắt buộc.

### 9.1. Quan sát biến shell và môi trường con

Chạy cả khối sau trong Bash. Dấu ngoặc ngoài tạo subshell để thay đổi không lưu lại ở shell chính:

```bash
(
    lab_message='shell-only'
    export -n lab_message
    printf 'Shell hien tai: %s\n' "$lab_message"

    env -u BASH_ENV /bin/bash --noprofile --norc -c 'printf "Con truoc export: %s\n" "${lab_message-CHUA_NHAN}"'

    export lab_message
    env -u BASH_ENV /bin/bash --noprofile --norc -c 'printf "Con sau export: %s\n" "${lab_message-CHUA_NHAN}"'

    lab_message='one-run' env -u BASH_ENV /bin/bash --noprofile --norc -c 'printf "Con mot lan: %s\n" "$lab_message"'
    printf 'Sau lan goi tam: %s\n' "$lab_message"

    env -u BASH_ENV /bin/bash --noprofile --norc -c 'lab_message="changed-in-child"; printf "Con tu sua: %s\n" "$lab_message"'
    printf 'Shell goi van giu: %s\n' "$lab_message"
)
```

`env -u BASH_ENV` bỏ biến đó riêng trong môi trường chương trình con để bài thử không chủ ý nạp một tệp khởi tạo không tương tác khác. Nó không xóa biến khỏi shell chính. Các tùy chọn được dùng để làm rõ cách gọi thử nghiệm, không phải khuyến nghị bỏ toàn bộ cấu hình cho công việc hằng ngày.

Dự đoán dòng nào nhận `CHUA_NHAN`, dòng nào nhận `one-run` và dòng nào còn `shell-only` trước khi xem gợi ý đáp án.

### 9.2. Tạo công cụ chỉ dùng trong lab

Tạo thư mục riêng:

```bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-env.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
```

Chỉ tiếp tục khi thành công và `lab_root` là đường dẫn mới vừa tạo. Không thay nó bằng thư mục chứa dữ liệu thật.

```bash
mkdir -p -- "$lab_root/bin"
printf '%s\n' '#!/bin/bash' 'printf "Xin chao tu cong cu lab\n"' > "$lab_root/bin/lab-env-greet"
chmod u+x -- "$lab_root/bin/lab-env-greet"
```

Chạy theo đường dẫn rõ ràng:

```bash
"$lab_root/bin/lab-env-greet"
```

Sau đó thử tìm và chạy bằng tên trong một subshell:

```bash
(
    PATH="$lab_root/bin${PATH:+:$PATH}"
    export PATH
    type -a lab-env-greet
    command -v lab-env-greet
    lab-env-greet
)
```

`PATH` mới chỉ có hiệu lực trong subshell và các chương trình nó khởi chạy. Sau khối này, đọc lại PATH trong shell chính và xác nhận thư mục lab không bị thêm bởi khối thử.

Nếu `type -a` cho thấy alias hoặc hàm trùng tên từ cấu hình cá nhân, ghi nhận điều đó và chọn tên lab khác. Không xóa cấu hình cá nhân chỉ để ép kết quả giống sách.

### 9.3. Thực thi tệp và source tệp

Tạo tệp mẫu:

```bash
printf '%s\n' 'export LAB_STARTUP_TAG="from-lab-file"' > "$lab_root/lab.bashrc"
bash -n "$lab_root/lab.bashrc"
```

Sau khi cú pháp hợp lệ, chạy:

```bash
(
    unset LAB_STARTUP_TAG
    env -u BASH_ENV /bin/bash --noprofile --norc "$lab_root/lab.bashrc"
    printf 'Sau chay bang Bash con: %s\n' "${LAB_STARTUP_TAG-CHUA_CO}"

    . "$lab_root/lab.bashrc"
    printf 'Sau source trong shell nay: %s\n' "${LAB_STARTUP_TAG-CHUA_CO}"
)
```

Cả hai cách đều có thể thực thi dòng export, nhưng nơi nhận thay đổi khác nhau. Dấu ngoặc ngoài bảo đảm bài thử không giữ giá trị mẫu ở shell chính sau khi kết thúc.

### 9.4. Chỉ định tệp khởi tạo riêng cho Bash tương tác

Trong terminal có khả năng tương tác, thử:

```bash
env -u BASH_ENV /bin/bash --noprofile --rcfile "$lab_root/lab.bashrc" -ic 'printf "Tag nhan duoc: %s\n" "$LAB_STARTUP_TAG"'
```

`--rcfile` chọn tệp người dùng của lab thay cho `~/.bashrc` cho lần thử tương tác này. Nó không ghi đè hoặc sửa tệp cá nhân thật. Ubuntu vẫn có thể có lớp khởi tạo Bash hệ thống; đây không phải môi trường hoàn toàn trống.

Nếu chạy ở môi trường không có terminal điều khiển, Bash tương tác có thể báo về job control. Ghi rõ ngữ cảnh đó và không xem thông báo như bằng chứng biến export thất bại. Phần cốt lõi là kiểm tra tệp được chọn và giá trị được đọc.

Giữ thư mục lab nếu cần xem lại. Không có yêu cầu xóa đệ quy. Thư mục tạm không phải nơi lưu bền vững các công cụ cá nhân.

## 10. Chẩn đoán một cấu hình không có hiệu lực

Khi giá trị hoặc chương trình được chọn khác mong đợi, dùng chuỗi câu hỏi sau:

| Câu hỏi | Kiểm tra phù hợp |
|---|---|
| Có thật đang dùng Bash? | Kiểm tra tiến trình/cách khởi chạy và `BASH_VERSION`, không chỉ `SHELL` |
| Phiên tương tác hay login? | `$-` và `shopt -q login_shell` trong Bash |
| Biến chỉ ở shell hay đã export? | `printf`, `declare -p`, `printenv` với đúng tên biến |
| Đúng tiến trình đã nhận giá trị mới chưa? | Thử một tiến trình con mới, xem cách ứng dụng được mở |
| PATH có giữ các thư mục cần thiết? | In đúng biến PATH và đối chiếu thứ tự |
| Một alias, hàm hoặc builtin có cùng tên? | `type -a ten_lenh` |
| Chương trình nào được chọn? | `command -v ten_lenh`, rồi đối chiếu đường dẫn/quyền |
| Tệp login nào được chọn trước? | Kiểm tra sự tồn tại và khả năng đọc của ba tệp theo thứ tự |
| Có dòng ghi đè hoặc thoát sớm? | Đọc tệp và những tệp được nó nạp |
| Đang kỳ vọng tác động đến dịch vụ? | Kiểm tra cấu hình môi trường của chính dịch vụ |

Ví dụ: bạn thêm công cụ vào PATH trong `.bashrc`, thấy nó ở terminal nhưng dịch vụ không tìm được. Điều đó chưa chứng minh công cụ bị lỗi hoặc cài thiếu. Dịch vụ có thể không chạy Bash tương tác và không đọc `.bashrc`; cần cấu hình đường dẫn ở đúng môi trường của dịch vụ.

Tương tự, đặt một export trong `.profile` nhưng không thấy ở một terminal đang mở có thể là do tệp chưa được nạp, bị tệp login ưu tiên che hoặc terminal không phải loại phiên bạn nghĩ. Hãy thu thập bằng chứng trước khi di chuyển cùng một dòng cấu hình sang nhiều tệp.

## 11. Bài tập tự giải

### Câu 1 — Phạm vi biến

Một shell có `study_value='A'` nhưng chưa export. Một Bash con đọc biến đó thì thấy gì? Sau khi export và chạy một Bash con mới, điều gì thay đổi? Nếu Bash con đặt giá trị thành B, shell cha có tự thành B không?

Giả định dùng nháy đơn đúng cách để biến được mở rộng ở Bash con, không phải ở shell cha.

### Câu 2 — PATH bị ghi đè

Người học đặt `PATH='/opt/mytool/bin'` rồi thấy nhiều lệnh quen thuộc báo không tìm thấy. Có thể kết luận các gói đã bị gỡ không? Cần khôi phục điều gì và thay đổi cách thêm thư mục ra sao?

### Câu 3 — Thứ tự công cụ

PATH có dạng:

```text
/home/linh/.local/bin:/usr/bin:/bin
```

Giả sử có chương trình cùng tên `report-tool` ở hai thư mục đầu, không có alias/hàm trùng tên và không có bộ nhớ vị trí gây khác biệt. Bản nào được tìm trước? Cần kiểm tra bằng lệnh nào trước khi chạy một tác vụ quan trọng?

### Câu 4 — Tệp login ưu tiên

Cả `~/.bash_profile` và `~/.profile` đều tồn tại, đọc được. `.bash_profile` không nạp `.profile`. Một Bash login có tự đọc cấu hình mới chỉ nằm trong `.profile` không? Vì sao việc tạo thêm `.bash_profile` có thể gây bất ngờ?

### Câu 5 — Chạy hay source

Một tệp chứa `export LAB_STARTUP_TAG='demo'`. Vì sao chạy `bash ten_tep` không làm biến đó xuất hiện trong shell cha, còn `. ten_tep` có thể làm được? Bạn cần kiểm tra gì trước khi source một tệp tải từ nơi khác?

### Câu 6 — Terminal và dịch vụ

Một công cụ chạy bằng tên trong terminal cá nhân nhưng một dịch vụ không tìm thấy. Liệt kê những dữ kiện cần kiểm tra, không sửa ngay PATH toàn hệ thống và không mặc định dịch vụ đọc `.bashrc`.

## 12. Hướng dẫn tự đối chiếu

### Kết quả lab

- Trước export, Bash con không nhận `lab_message` và in giá trị thay thế `CHUA_NHAN`.
- Sau export, Bash con mới nhận `shell-only`.
- Lần gọi có phép gán trước lệnh nhận `one-run`; shell gọi vẫn giữ `shell-only` sau lần chạy đó.
- Bash con tự đặt `changed-in-child` không làm shell gọi đổi giá trị.
- Công cụ lab chạy được bằng đường dẫn của nó; trong subshell có PATH mới, tên ngắn được tìm đến thư mục lab nếu không bị alias/hàm trùng tên che.
- Chạy tệp mẫu bằng Bash con không đặt tag cho shell gọi. Source tệp trong subshell đang kiểm tra làm tag xuất hiện ở đó.
- Bash tương tác được chỉ định `--rcfile` đọc tệp mẫu cho lần thử; không cần sửa `~/.bashrc` thật.

### Gợi ý đáp án

**Câu 1.** Biến chưa export không tự có trong môi trường Bash con; sau export, tiến trình con khởi chạy mới có thể nhận A. Việc con tự đặt B chỉ đổi môi trường/trạng thái trong phạm vi con và các tiến trình nó tạo tiếp, không tự sửa cha.

**Câu 2.** Chưa có bằng chứng gói bị gỡ. Danh sách tìm lệnh đã bị thay, nên các thư mục hệ thống có thể không còn được xét. Khôi phục PATH đã ghi nhận từ môi trường phù hợp; sau đó thêm thư mục mới có chủ đích, giữ các mục cần thiết và kiểm tra thứ tự. Không lấy một PATH ngẫu nhiên trên mạng làm cấu hình chuẩn cho mọi máy.

**Câu 3.** Theo giả định, bản trong `/home/linh/.local/bin` được tìm trước. Dùng `type -a report-tool` và `command -v report-tool`, rồi xác minh tệp và nguồn công cụ. Việc một thư mục đứng đầu là lựa chọn ưu tiên, cần được chủ ý quản lý.

**Câu 4.** Không tự đọc tiếp `.profile`. Bash chọn tệp người dùng đầu tiên tồn tại và đọc được theo thứ tự quy định. Tạo `.bash_profile` mới có thể làm những thiết lập trước đây trong `.profile` không còn được nạp nếu không có cơ chế gọi tiếp phù hợp.

**Câu 5.** Thực thi bằng Bash tạo phạm vi tiến trình con; source chạy trong shell hiện tại. Trước khi source, phải đọc nội dung và hiểu các lệnh, nguồn và tác động của nó. Cú pháp hợp lệ không có nghĩa nội dung chỉ đặt biến hoặc không có tác dụng khác.

**Câu 6.** Kiểm tra danh tính tài khoản chạy dịch vụ, đường dẫn tệp công cụ, quyền, môi trường PATH của dịch vụ, cách dịch vụ khởi chạy và cấu hình môi trường được nó hỗ trợ. So sánh với terminal nhưng cấu hình ở đúng tầng quản lý dịch vụ. Không giải quyết bằng việc lặp dòng export vào nhiều tệp khởi tạo cá nhân.

Kết quả cần đạt là giải thích được biến đến từ đâu, tiến trình nào nhận nó và Bash đã dùng quy tắc nào để chọn cấu hình cũng như chương trình thực thi.