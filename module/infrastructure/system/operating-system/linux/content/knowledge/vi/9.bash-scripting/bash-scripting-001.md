# Tạo script, shebang, quyền thực thi và truyền tham số

Một script Bash là tệp văn bản chứa các lệnh và cấu trúc điều khiển được Bash đọc để thực hiện một công việc. Thay vì nhập lại một chuỗi thao tác trong terminal, bạn lưu quy trình thành một chương trình có đầu vào và kết quả rõ ràng. Trong quản trị Ubuntu, đây là nền tảng để tự động hóa các kiểm tra hoặc công việc lặp lại.

Một script sử dụng được cần nhiều hơn phần mở rộng `.sh`: phải có nội dung đúng với trình thông dịch, cách khởi chạy phù hợp, quyền cần thiết và cách tiếp nhận dữ liệu đầu vào. Nếu thiếu một trong các yếu tố đó, lỗi có thể xảy ra trước khi dòng lệnh đầu tiên của script được chạy.

Bài học dùng Bash trên Ubuntu. Các script thực hành chỉ in thông tin và kiểm tra thư mục; chúng không cài gói, sửa cấu hình hoặc cần `sudo`. Dữ liệu và script được tạo trong một thư mục tạm riêng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tạo một tệp script với shebang ở đúng vị trí.
- Phân biệt chạy bằng `bash`, chạy trực tiếp và nạp bằng `source`.
- Cấp quyền thực thi cho đúng chủ thể mà không mở rộng quyền không cần thiết.
- Giải thích `$0`, `$1`, `$#`, `"$@"` và cách truy cập tham số từ vị trí 10.
- Giữ nguyên các đối số có khoảng trắng, ký tự đại diện hoặc giá trị rỗng.
- Kiểm tra số tham số trước khi dùng và trả mã thoát phù hợp.
- Phân biệt lỗi cú pháp, lỗi khởi chạy, lỗi quyền và lỗi dữ liệu đầu vào.

## 1. Từ các lệnh tương tác đến một chương trình nhỏ

Trong terminal, bạn có thể chạy riêng:

```bash
printf '%s\n' 'Kiem tra thu muc'
ls -ld -- /etc
```

Đưa các lệnh đó vào một tệp giúp chạy lại, nhưng chưa làm chúng thành một công cụ dùng được với mọi thư mục. Một bước tiếp theo là cho người gọi truyền đường dẫn thay vì viết cố định `/etc` trong mã.

Có thể hình dung:

```text
Tệp script + các đối số + môi trường hiện tại
                      ↓ Bash
            Đầu ra và mã thoát của script
```

Một lần chạy còn phụ thuộc tài khoản thực thi, thư mục làm việc, các công cụ có trong `PATH` và quyền trên đối tượng được đọc. Hai người chạy cùng nội dung script không chắc có cùng kết quả nếu những điều kiện này khác nhau.

### Phần mở rộng không chọn trình thông dịch

Tên `report-dir.sh` giúp người đọc nhận ra dự định dùng shell script. Nhưng Linux không cần hậu tố `.sh` để chọn Bash khi thực thi. Một tệp tên `report-dir` vẫn có thể là Bash script nếu cách khởi chạy và nội dung phù hợp.

Ngược lại, đổi tên một tệp thành `.sh` không sửa cú pháp của nó. Bạn cần đọc và hiểu công việc mà script thực hiện trước khi cấp quyền và chạy, đặc biệt khi tệp được lấy từ một nguồn khác.

## 2. Shebang chỉ định cách chạy trực tiếp

Một Bash script trên Ubuntu có thể bắt đầu bằng:

```bash
#!/bin/bash
```

Hai ký tự đầu là `#!`, thường gọi là shebang. Khi thực thi trực tiếp một script theo cơ chế Linux thông thường, hệ thống dùng đường dẫn trình thông dịch được ghi trên dòng này.

Dòng shebang phải ở đầu tệp: không có dòng trống, khoảng trắng hoặc byte BOM đứng trước `#!`. Bên dưới, các dòng bắt đầu bằng `#` thường là chú thích đối với shell, nhưng shebang đầu tệp còn có vai trò ở lớp khởi chạy của hệ điều hành.

Trong phạm vi Ubuntu của bài, `/bin/bash` là lựa chọn chỉ rõ vị trí Bash. Có thể kiểm tra:

```bash
ls -l -- /bin/bash
/bin/bash --version
```

Bash đó phải tồn tại và có thể thực thi. Cơ chế interpreter script và các lỗi khi đường dẫn trình thông dịch không hợp lệ được mô tả trong [Linux execve(2)](https://www.man7.org/linux/man-pages/man2/execve.2.html).

### 2.1. /bin/bash và /usr/bin/env bash

Một shebang khác thường gặp:

```bash
#!/usr/bin/env bash
```

Ở dạng này, hệ thống gọi `/usr/bin/env`, rồi `env` tìm `bash` theo `PATH`. Hai cách có ưu điểm và điều kiện riêng:

| Shebang | Điều cần hiểu |
|---|---|
| `#!/bin/bash` | Chỉ rõ Bash tại một đường dẫn đã biết; phù hợp khi môi trường triển khai bảo đảm đường dẫn đó |
| `#!/usr/bin/env bash` | Chọn Bash theo PATH; tiện trên một số môi trường có vị trí Bash khác, nhưng phiên bản được chọn phụ thuộc PATH |

`env` không bảo đảm chọn cùng một phiên bản Bash trên mọi máy. Trong một quy trình cần môi trường xác định, chọn và kiểm tra trình thông dịch có chủ đích. Cách `env` tìm chương trình được mô tả trong [GNU Coreutils, phần env](https://www.gnu.org/s/coreutils/manual/coreutils.pdf#page=229).

Không thêm nhiều tùy chọn vào shebang theo cú pháp dòng lệnh thông thường rồi giả định mọi hệ điều hành tách chúng như Bash. Quy tắc đối số của shebang có khác biệt giữa môi trường. Bài dùng shebang đơn giản; các thiết lập chạy được trình bày trong phần thân hoặc câu lệnh gọi khi thực sự cần.

### 2.2. Kết thúc dòng và encoding

Lưu script với kết thúc dòng Unix LF và văn bản UTF-8 không BOM. Một script được soạn trên Windows với CRLF có thể làm dòng shebang chứa thêm ký tự CR; lỗi có thể nhắc tới `/bin/bash^M` hoặc trình thông dịch không tìm thấy.

Các lệnh quan sát trên một script được xác định:

```text
file -- report-dir.sh
head -n 1 -- report-dir.sh | cat -v
```

`^M` trong cách hiển thị của `cat -v` biểu thị CR, không phải hai ký tự bạn nên chèn vào đường dẫn. Nếu cần chuyển kiểu kết thúc dòng, dùng lựa chọn đúng của editor rồi kiểm tra lại; đừng sửa quyền hoặc cài thêm Bash để chữa một lỗi thực ra nằm ở định dạng tệp.

## 3. Ba cách dùng một tệp shell có phạm vi khác nhau

| Cách gọi | Ai chọn trình thông dịch? | Cần bit thực thi trên tệp script? | Ngữ cảnh shell |
|---|---|---|---|
| `bash report-dir.sh /etc` | Bạn chọn Bash trong câu lệnh gọi | Không cần riêng bit x trên script; Bash phải đọc được tệp | Một Bash được gọi để thực hiện script |
| `./report-dir.sh /etc` | Cơ chế khởi chạy trực tiếp đọc shebang | Có, cùng các điều kiện quyền khác | Script chạy riêng với trình thông dịch được chọn |
| `source ./report-dir.sh /etc` | Shell hiện tại đọc lệnh trong tệp | Không cần riêng bit x | Thực hiện trong shell đang dùng |

Tệp, trình thông dịch và các thư mục trên đường dẫn vẫn cần quyền truy cập phù hợp. Bảng không có nghĩa “không cần x” thì mọi lỗi quyền đều biến mất.

### 3.1. Chạy qua Bash không kiểm chứng toàn bộ shebang

Khi bạn chạy:

```text
bash report-dir.sh /etc
```

Bash đọc tệp được chỉ định. Dòng `#!/bin/bash` được đọc như một dòng chú thích về mặt cú pháp shell; nó không đổi trình thông dịch mà bạn vừa chọn.

Bởi vậy, một script có shebang sai có thể vẫn chạy khi gọi bằng `bash`, nhưng thất bại khi gọi trực tiếp. Muốn xác nhận script dùng được theo cách trực tiếp, cần kiểm tra đúng cách khởi chạy đó sau khi xác nhận quyền và nội dung.

Ngược lại:

```text
sh report-dir.sh /etc
```

chọn chương trình `sh`, không tuân theo yêu cầu dùng Bash chỉ vì shebang ghi Bash. Trên Ubuntu, không nên mặc định `/bin/sh` cung cấp mọi khả năng của Bash. Một script có `[[ ... ]]` hoặc `(( ... ))` theo cách dùng trong bài phải được chạy với Bash.

### 3.2. source không phải cách thay thế tùy ý cho chạy script

`source` hoặc dấu chấm `.` thường được dùng để nạp các khai báo vào shell hiện tại. Những thay đổi như `cd`, gán biến và thiết lập tùy chọn có thể tác động trực tiếp lên phiên đang dùng. Lệnh `exit` trong tệp được source còn có thể làm chính shell đó thoát.

Các script thực hành của bài là chương trình chạy riêng và có `exit`; **không source chúng**. Khi chạy qua Bash hoặc trực tiếp theo shebang, việc script gán biến không tự thay giá trị biến ở shell cha. Nếu script có `cd`, thao tác đó cũng không tự đưa terminal của người gọi tới thư mục mới.

Cách Bash dùng positional parameters và thực hiện lệnh `source` được mô tả trong [bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html).

## 4. Quyền thực thi và đường dẫn gọi

Cấp quyền thực thi cho chủ sở hữu của một script do bạn quản lý:

```text
chmod u+x -- report-dir.sh
ls -l -- report-dir.sh
```

`u+x` thêm bit thực thi cho chủ sở hữu, giữ các phần quyền khác theo phép thay đổi tượng trưng. Không cần đặt `777`, cấp ghi cho mọi người hoặc thêm `sudo` cho script do bạn sở hữu chỉ để chạy một bài thực hành.

Trong Linux, để chạy script theo cách thông thường, người gọi cần đi qua được các thư mục trên đường dẫn, có điều kiện thực thi phù hợp và trình thông dịch phải đọc được nội dung script. Bit x của script không tự cho phép nó ghi vào `/etc` hoặc đọc mọi tệp bảo vệ; script thường mang quyền của tài khoản đang chạy.

### 4.1. Vì sao cần ./?

Tên lệnh không chứa dấu `/` thường được shell tìm theo `PATH`. Thư mục hiện tại không mặc định là một mục đáng tin cậy trong PATH của mọi phiên. Vì thế, nếu `report-dir.sh` nằm ở thư mục hiện tại, dùng:

```text
./report-dir.sh /etc
```

`./` nêu rõ tệp cần gọi trong thư mục hiện tại. Cũng có thể dùng đường dẫn tuyệt đối:

```text
/duong-dan/thu-muc-lab/report-dir.sh /etc
```

Không cần thêm dấu `.` vào PATH chỉ để bỏ hai ký tự `./`. Một tên lệnh ngắn tìm được qua PATH có thể là tệp khác với script bạn vừa tạo.

### 4.2. Permission denied có nhiều nguyên nhân

Có bit x chưa đủ nếu hệ thống tệp được gắn với `noexec`, không có quyền tìm kiếm một thư mục trên đường dẫn hoặc bị một chính sách bảo vệ khác từ chối. Kiểm tra thông báo, quyền tệp, quyền đường dẫn và môi trường mount trước.

Việc gọi `bash tep.sh` là yêu cầu Bash đọc tệp, khác với cơ chế thực thi trực tiếp. Tuy nhiên, không dùng sự khác nhau này để bỏ qua một hạn chế của môi trường được quản lý. Với thư mục tạm gắn `noexec`, đặt bài thực hành ở một nơi cho phép thực thi theo chính sách đang áp dụng, hoặc chỉ thực hành cách đọc bằng Bash nếu đó là phạm vi được cho phép.

Không suy ra từ `Permission denied` rằng script cần root. Một script chỉ đọc một thư mục có thể hoàn toàn không cần đặc quyền; lỗi có thể nằm trước lúc tác vụ bắt đầu.

## 5. Tham số vị trí và ranh giới đối số

Với câu lệnh khái niệm:

```text
./report-dir.sh "/tmp/du lieu"
```

shell người gọi tạo một đối số dữ liệu chứa cả đường dẫn có dấu cách. Bash trong script cung cấp nó qua `$1`.

| Biểu thức trong script | Ý nghĩa |
|---|---|
| `$0` | Tên dùng để gọi script theo ngữ cảnh thực thi, không tự là đường dẫn tuyệt đối chuẩn hóa |
| `$1`, `$2`, ... `$9` | Các đối số vị trí từ thứ nhất đến thứ chín |
| `${10}` | Đối số vị trí thứ mười |
| `$#` | Số đối số vị trí, không cộng `$0` |
| `"$@"` | Từng đối số từ vị trí 1, giữ riêng ranh giới mỗi đối số |
| `"$*"` | Một chuỗi ghép các đối số bằng ký tự phân cách lấy từ IFS theo quy tắc Bash |
| `$?` | Mã thoát của lệnh hoặc pipeline vừa hoàn tất trong ngữ cảnh hiện tại |

`$10` không phải cách viết đối số thứ mười: đó là khai triển `$1` rồi thêm ký tự `0`. Dùng dấu ngoặc nhọn cho tham số nhiều chữ số. `$0` cũng không phải đối số dữ liệu đầu tiên hoặc thư mục chứa script.

Các định nghĩa được trình bày trong [Bash, phần Positional Parameters và Special Parameters](https://manpages.debian.org/trixie/bash/bash.1.en.html).

### 5.1. Cần bảo toàn đối số ở cả hai phía

Người gọi cần bảo toàn giá trị khi truyền vào:

```text
./report-dir.sh "$duong_dan"
```

Bên trong script cũng cần bảo toàn giá trị khi chuyển cho lệnh tiếp theo:

```bash
ls -ld -- "$1"
```

Dấu nháy ở ngoài không tự bảo vệ các lần dùng biến bên trong. Nếu script viết `ls -ld -- $1`, kết quả khai triển biến có thể bị word splitting và globbing trong các ngữ cảnh tương ứng.

Khi muốn chuyển tiếp toàn bộ các đối số cho một tiện ích, dùng `"$@"` theo mục tiêu và kiểm tra đầu vào của script. Không thay bằng `"$*"` nếu tiện ích cần nhận từng tên riêng: chuỗi ghép có thể làm hai đường dẫn trở thành một đường dẫn không tồn tại.

### 5.2. Thiếu đối số khác đối số rỗng

Hai lệnh minh họa:

```text
./report-dir.sh
./report-dir.sh ""
```

Lệnh đầu có 0 đối số dữ liệu. Lệnh sau có 1 đối số là chuỗi rỗng. Chỉ kiểm tra `$# == 1` chưa chứng minh đường dẫn có thể sử dụng; vẫn phải kiểm tra ý nghĩa của giá trị.

Cũng cần phân biệt chuỗi với cú pháp shell. Nếu truyền `'*.log'`, script nhận nguyên chuỗi mẫu; nếu truyền `*.log` không có dấu nháy, shell người gọi có thể khai triển thành nhiều tên trước khi script chạy. Số đối số script nhận được vì thế có thể thay đổi theo các tệp ở thư mục người gọi.

### 5.3. -- không tự làm script có bộ phân tích tùy chọn

Nhiều chương trình hiểu `--` là kết thúc danh sách tùy chọn, nhưng script phải chủ động có quy tắc tiếp nhận tham số. Với script đơn giản của bài yêu cầu đúng một đường dẫn, truyền thêm `--` sẽ làm nó nhận thêm một đối số và báo sai cách dùng.

Bên trong, script vẫn dùng `ls -ld -- "$thu_muc"` để bảo đảm tiện ích `ls` không nhận đường dẫn bắt đầu bằng `-` như tùy chọn. Đó là quy tắc của lớp lệnh đích, khác với giao diện tham số của chính script.

## 6. Kiểm tra đầu vào và trả trạng thái rõ ràng

Một script nhỏ nên công bố số và ý nghĩa tham số. Trong bài, giao diện là:

```text
report-dir.sh THU_MUC
```

Chỉ nhận đúng một đối số là đường dẫn thư mục. Script không thay thư mục, không duyệt toàn bộ cây, không sửa dữ liệu. Nó kiểm tra loại đối tượng rồi in thông tin của chính thư mục đó.

Quy ước mã thoát do script của bài chọn:

| Mã | Ý nghĩa của riêng script này |
|---|---|
| `0` | Đã kiểm tra và hiển thị được thông tin thư mục |
| `1` | Đầu vào không trỏ tới thư mục hợp lệ theo phép kiểm tra, hoặc thao tác hiển thị thất bại |
| `2` | Sai số lượng tham số |

Không coi số `1` hoặc `2` có một ý nghĩa cố định cho mọi chương trình Linux. Với một công cụ do bạn viết, nêu quy ước đó trong tài liệu và giữ nó nhất quán.

Thông báo cách dùng hoặc lỗi được ghi lên stderr bằng `>&2`; dữ liệu kết quả đi stdout. Người gọi có thể chuyển hướng báo cáo mà vẫn nhìn thấy chẩn đoán cần xử lý.

Các cấu trúc `if`, phép thử `[[ ... ]]` và số học `(( ... ))` được dùng vừa đủ để bảo vệ đầu vào. Những cấu trúc này còn có nhiều khả năng khác; ở bài đầu, mục tiêu là hiểu thứ tự kiểm tra trước khi dùng `$1` và trước khi gọi lệnh chính.

## 7. Script hoàn chỉnh để kiểm tra một thư mục

```bash
#!/bin/bash
# Nhan dung mot duong dan thu muc va hien thi thong tin cua no.

if (( $# != 1 )); then
    printf 'Cach dung: %s THU_MUC\n' "$0" >&2
    exit 2
fi

thu_muc=$1

if [[ ! -d "$thu_muc" ]]; then
    printf 'Loi: khong xac nhan duoc thu muc: <%s>\n' "$thu_muc" >&2
    exit 1
fi

printf 'Thu muc duoc kiem tra: <%s>\n' "$thu_muc"

if ls -ld -- "$thu_muc"; then
    exit 0
else
    printf 'Loi: khong doc duoc thong tin thu muc.\n' >&2
    exit 1
fi
```

### Đọc chương trình theo từng bước

1. Shebang xác định Bash cho cách chạy trực tiếp trên Ubuntu của bài.
2. Kiểm tra `$#` trước khi lấy `$1`. Sai số lượng thì in cách dùng và kết thúc bằng `exit 2`.
3. Gán đối số đầu vào biến `thu_muc`. Lệnh gán có dạng `ten=gia_tri`, không có dấu cách quanh `=`.
4. `[[ -d ... ]]` hỏi đường dẫn có phân giải được tới thư mục theo điều kiện truy cập hiện tại hay không. Không đạt thì trả `1`.
5. `printf` ghi đường dẫn được cung cấp dưới dạng dữ liệu, qua định dạng `%s` cố định.
6. `ls -ld` xem chính đối tượng được chỉ định, dùng `--` để kết thúc tùy chọn của `ls`.
7. Kiểm tra trạng thái của `ls` thay vì luôn `exit 0` sau một lệnh có thể thất bại.

`-d` của phép thử đi theo symlink để kiểm tra đích là thư mục. Nhưng `ls -ld` không có `-L` có thể hiển thị chính symlink khi đối số là một liên kết tới thư mục. Script này chấp nhận đường dẫn phân giải tới thư mục; nó không yêu cầu đường dẫn phải là tên trực tiếp không qua liên kết. Nếu nghiệp vụ cần quy tắc khác, phải định nghĩa và kiểm tra riêng.

Phép thử trước cũng không khóa đối tượng: dữ liệu có thể bị người khác đổi hoặc bỏ giữa kiểm tra và `ls`. Vì vậy, script vẫn kiểm tra trạng thái lệnh chính. Nó không tạo ra một bảo đảm rằng thư mục không thay đổi suốt thời gian chạy.

## 8. Thực hành: tạo tệp, kiểm tra cú pháp và chạy

### 8.1. Chuẩn bị thư mục và tạo script

Trong Bash trên Ubuntu bằng tài khoản thường:

```bash
if thu_muc_lab=$(mktemp -d); then
    mkdir -- "$thu_muc_lab/du lieu"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu các thao tác chuẩn bị thành công và biến chứa đúng đường dẫn mới. Giữ biến trong cùng phiên shell.

Tạo nội dung script dưới thư mục đó:

```bash
cat > "$thu_muc_lab/report-dir.sh" <<'EOF'
#!/bin/bash
# Nhan dung mot duong dan thu muc va hien thi thong tin cua no.

if (( $# != 1 )); then
    printf 'Cach dung: %s THU_MUC\n' "$0" >&2
    exit 2
fi

thu_muc=$1

if [[ ! -d "$thu_muc" ]]; then
    printf 'Loi: khong xac nhan duoc thu muc: <%s>\n' "$thu_muc" >&2
    exit 1
fi

printf 'Thu muc duoc kiem tra: <%s>\n' "$thu_muc"

if ls -ld -- "$thu_muc"; then
    exit 0
else
    printf 'Loi: khong doc duoc thong tin thu muc.\n' >&2
    exit 1
fi
EOF
```

`<<'EOF'` là here-document với dấu phân cách được bảo vệ. Bash ghi nguyên các `$1`, `$#` và biến bên trong vào tệp, thay vì khai triển chúng trong lúc tạo script. Dòng `EOF` kết thúc phải đứng riêng đúng như khối lệnh.

Bạn cũng có thể nhập cùng nội dung bằng nano hoặc Vim. Khi đó lưu đúng `report-dir.sh`, không thêm các dấu bao code của tài liệu vào tệp và bảo đảm shebang là dòng đầu.

### 8.2. Đề bài A: kiểm tra cú pháp rồi chạy qua Bash

```bash
bash -n -- "$thu_muc_lab/report-dir.sh"
ma_cu_phap=$?
printf 'Ma kiem tra cu phap: %d\n' "$ma_cu_phap"
```

`bash -n` đọc để kiểm tra cú pháp mà không thực hiện các lệnh script theo cách chạy thông thường. Mã `0` không chứng minh đường dẫn đầu vào có thật hoặc mọi lệnh khi chạy sẽ thành công. Nó cũng không chạy các ca kiểm tra thay bạn. Tùy chọn này được mô tả trong [Bash, phần set -n](https://www.gnu.org/software/bash/manual/bash.pdf#page=81).

Chỉ chạy tiếp sau khi cú pháp đúng:

```bash
bash -- "$thu_muc_lab/report-dir.sh" "$thu_muc_lab/du lieu"
ma_script=$?
printf 'Ma chay qua Bash: %d\n' "$ma_script"
```

Lưu `$?` ngay sau script. Nếu chạy một lệnh in thông báo trước rồi mới lấy `$?`, bạn sẽ đọc trạng thái của lệnh vừa in, không còn trạng thái script cần kiểm tra.

### 8.3. Đề bài B: cấp quyền và chạy trực tiếp

```bash
chmod u+x -- "$thu_muc_lab/report-dir.sh"
ls -l -- "$thu_muc_lab/report-dir.sh"
"$thu_muc_lab/report-dir.sh" "$thu_muc_lab/du lieu"
ma_script=$?
printf 'Ma chay truc tiep: %d\n' "$ma_script"
```

Đường dẫn script đầy đủ được đặt ở vị trí tên lệnh, có dấu nháy vì đường dẫn cũng có thể chứa khoảng trắng. Đây là chạy trực tiếp; hệ thống dùng shebang thay vì câu lệnh ngoài chọn Bash.

Nếu thư mục tạm ở môi trường của bạn không cho chạy trực tiếp do chính sách mount, ghi nhận hạn chế đó và dùng vị trí thực hành được cho phép. Không đổi cấu hình mount chỉ để ép một ví dụ chạy được.

### 8.4. Đề bài C: sai số tham số và sai giá trị

Chạy từng trường hợp, lưu mã ngay sau mỗi lần:

```bash
bash -- "$thu_muc_lab/report-dir.sh"
ma_script=$?
printf 'Khong truyen tham so: %d\n' "$ma_script"

bash -- "$thu_muc_lab/report-dir.sh" "$thu_muc_lab/du lieu" extra
ma_script=$?
printf 'Truyen hai tham so: %d\n' "$ma_script"

bash -- "$thu_muc_lab/report-dir.sh" ""
ma_script=$?
printf 'Mot tham so rong: %d\n' "$ma_script"

bash -- "$thu_muc_lab/report-dir.sh" "$thu_muc_lab/khong-ton-tai"
ma_script=$?
printf 'Duong dan chua co: %d\n' "$ma_script"
```

Phân biệt lỗi giao diện đầu vào với lỗi ý nghĩa của giá trị. Tệp script tồn tại nhưng đường dẫn cần kiểm tra không tồn tại là một trường hợp riêng; không cần tạo đường dẫn đó để bài “hết báo lỗi”.

### 8.5. Đề bài D: thư mục làm việc thuộc người gọi

Chạy trong một subshell:

```bash
(
    cd -- "$thu_muc_lab" || exit
    ./report-dir.sh 'du lieu'
)
```

Ở đây đối số `du lieu` là đường dẫn tương đối được tính từ thư mục làm việc của script, vốn được kế thừa từ người gọi. Script không tự chuyển vào thư mục chứa tệp mã.

Nếu từ một thư mục khác gọi đường dẫn tuyệt đối tới script nhưng vẫn truyền `'du lieu'`, đường dẫn dữ liệu đó vẫn được tính từ thư mục làm việc của lần gọi mới. Muốn tránh phụ thuộc này cho dữ liệu đầu vào, truyền đường dẫn tuyệt đối đã xác định.

## 9. Quan sát "$@" bằng một script nhận nhiều đối số

Tạo thêm một script chỉ hiển thị số lượng và từng giá trị:

```bash
cat > "$thu_muc_lab/arguments.sh" <<'EOF'
#!/bin/bash
printf 'So doi so: %d\n' "$#"
vi_tri=1
for doi_so in "$@"; do
    printf '%d: <%s>\n' "$vi_tri" "$doi_so"
    vi_tri=$((vi_tri + 1))
done
EOF
```

Vòng lặp đi qua từng đối số mà `"$@"` cung cấp. Phép gán cuối tăng chỉ số hiển thị; nó không thay đổi nội dung đối số. Đây là ví dụ quan sát ranh giới đầu vào, chưa phải bộ phân tích tùy chọn cho một công cụ quản trị.

Kiểm tra rồi chạy qua Bash:

```bash
bash -n -- "$thu_muc_lab/arguments.sh"
bash -- "$thu_muc_lab/arguments.sh" 'du lieu' '*.log' '' '-n'
```

Kết quả phải là:

```text
So doi so: 4
1: <du lieu>
2: <*.log>
3: <>
4: <-n>
```

Bốn giá trị đầu vào được giữ riêng, bao gồm chuỗi rỗng. `-n` ở đây chỉ là dữ liệu mà script hiển thị; không tự trở thành tùy chọn của `printf` vì nó được đưa vào vị trí `%s` của một định dạng cố định.

Chạy không có đối số:

```bash
bash -- "$thu_muc_lab/arguments.sh"
```

Kết quả là dòng `So doi so: 0`; vòng lặp không có lượt nào. Đây là một lý do dùng `"$@"` khi muốn duyệt danh sách đối số thực, kể cả danh sách không có phần tử.

Nếu thay `"$@"` bằng `"$*"` trong vòng lặp, ví dụ bốn đối số có thể bị ghép thành một chuỗi theo IFS thay vì còn bốn giá trị. Nếu bỏ dấu nháy, word splitting và globbing có thể tiếp tục làm thay đổi ranh giới. Không cần sửa script đang đúng để học theo cách thử sai trên dữ liệu thật.

## 10. Phần tự đối chiếu

| Thao tác | Kết quả theo đúng điều kiện của bài |
|---|---|
| `bash -n` trên script được chép đúng | Mã `0`, không chạy lệnh báo cáo |
| Một đường dẫn thư mục có dấu cách và được bảo vệ | Script nhận một đối số, in thông tin và trả `0` nếu ls thành công |
| Chạy trực tiếp sau khi có quyền phù hợp | Shebang chọn Bash; kết quả tác vụ tương ứng với chạy qua Bash |
| Không truyền đối số | In cách dùng trên stderr, trả `2` |
| Truyền hai đối số | In cách dùng trên stderr, trả `2` |
| Một đối số là chuỗi rỗng | Đủ số lượng nhưng không xác nhận được thư mục, trả `1` |
| Một đường dẫn chưa tồn tại | Không xác nhận được thư mục, trả `1` |
| arguments.sh nhận bốn giá trị mẫu | Đếm `4`, giữ nguyên dấu cách, mẫu nguyên văn và chuỗi rỗng |

Dòng `ls -ld` thay đổi theo quyền, chủ sở hữu, thời điểm và môi trường của máy. Không cần làm đầu ra đó giống nguyên văn một ảnh chụp. Điểm cần đối chiếu là script đã xử lý đúng một đường dẫn, trả mã phù hợp và không sửa nội dung thư mục.

Dữ liệu thực hành chỉ có hai tệp script và một thư mục rỗng `du lieu`. Sau khi hoàn tất và biến vẫn trỏ đúng thư mục lab, dọn từng đối tượng:

```bash
rm -- "$thu_muc_lab/report-dir.sh" "$thu_muc_lab/arguments.sh"
rmdir -- "$thu_muc_lab/du lieu"
rmdir -- "$thu_muc_lab"
```

Không cần xóa đệ quy. Nếu bạn đã tạo thêm tệp hoặc lưu bản sao từ editor, kiểm tra chúng trước; `rmdir` sẽ không loại bỏ thư mục còn dữ liệu.

## 11. Chẩn đoán script theo đúng lớp

| Hiện tượng | Kiểm tra đầu tiên |
|---|---|
| Gõ tên script nhưng báo command not found | Script có nằm trong PATH không; có cần `./` hoặc đường dẫn đầy đủ không |
| Chạy trực tiếp báo Permission denied | Bit thực thi, quyền đi qua thư mục, mount và chính sách thực thi |
| Tệp có đó nhưng báo bad interpreter hoặc required file not found | Đường dẫn shebang, CRLF, BOM và khả năng truy cập trình thông dịch |
| `bash script` chạy nhưng `./script` không chạy | Điều kiện chạy trực tiếp, shebang và quyền; chưa đủ để kết luận nội dung script sai |
| `sh script` báo lỗi với cú pháp Bash | Bạn đã chọn sai trình thông dịch so với yêu cầu của script |
| Nhận nhiều đối số hơn dự đoán | Dấu cách và glob có được bảo vệ ở lệnh gọi không |
| Đường dẫn đúng bị tách khi gọi tiện ích | Các lần dùng biến và `"$@"` bên trong script có giữ dấu nháy không |
| Tác vụ thất bại nhưng mã script là 0 | Script có bỏ qua lỗi lệnh trước hoặc ghi đè trạng thái bằng lệnh thành công sau không |
| Chạy từ nơi khác thì sai tệp | Script có phụ thuộc thư mục làm việc và đường dẫn tương đối không |

Không dùng `sudo` hoặc `chmod 777` như bước chẩn đoán mặc định. Chúng có thể thay ngữ cảnh và che nguyên nhân, đồng thời làm tác động của script rộng hơn công việc dự định.

`bash -x script ...` có thể in dấu vết khi chạy để quan sát lệnh sau khai triển, nhưng đó vẫn là một lần thực thi thật và có thể đưa dữ liệu đối số ra màn hình. Với script có thao tác ghi hoặc thông tin nhạy cảm, chỉ dùng khi bạn hiểu phạm vi. Kiểm tra cú pháp `-n`, xem mã và chạy trên dữ liệu thực hành là các bước khác với tracing.

Một script đầu tiên tốt có nhiệm vụ nhỏ, giao diện tham số rõ, dấu nháy đúng và mã thoát được người gọi hiểu. Khi các nền tảng ấy đã chắc, bạn có thể phát triển thêm biến, điều kiện, vòng lặp và hàm mà vẫn giữ khả năng giải thích script nhận gì, chạy trong ngữ cảnh nào và hoàn tất ra sao.
