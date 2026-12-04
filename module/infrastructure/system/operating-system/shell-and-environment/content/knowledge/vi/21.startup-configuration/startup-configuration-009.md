# Giữ cấu hình có thể nạp nhiều lần mà không nhân bản giá trị

> **Chương:** Cấu hình khởi động
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Bạn vừa thêm thư mục công cụ cá nhân vào `PATH` trong `.bashrc`, rồi dùng `source ~/.bashrc` để áp dụng thay đổi. Sau vài lần nạp lại, `PATH` trông như sau:

```text
/home/demo/.local/bin:/home/demo/.local/bin:/home/demo/.local/bin:/usr/bin:/bin
```

Cùng một thư mục bị thêm nhiều lần dù mục tiêu chỉ là **cho shell tìm được lệnh**. Tình huống tương tự xuất hiện với `PSModulePath` trong PowerShell, danh sách plugin, prompt hook, event handler hoặc câu lệnh tự động khởi chạy tiến trình. Những tác dụng phụ lặp lại có thể làm cấu hình khó đọc, hiệu năng giảm, command lookup khó dự đoán và việc debug trở nên phức tạp.

Giải pháp là thiết kế cấu hình có **tính lặp lại an toàn** (*idempotence*): khi cùng một khối thiết lập được áp dụng nhiều lần trên trạng thái đã đúng, nó không tiếp tục tạo bản sao hoặc những thay đổi ngoài mong muốn. Bài học tập trung vào các file cấu hình khởi động của shell, đặc biệt `PATH`, `source`/`.` trong POSIX `sh` và Bash, cùng PowerShell profile; đồng thời phân biệt thiết lập giá trị, đăng ký hook, điều kiện nạp và quản lý môi trường cho CI/CD.

Mục đích không phải xóa mọi giá trị trùng lặp trong hệ thống bằng một lệnh mạnh tay. Thay vào đó, ta xây **các thao tác cập nhật có điều kiện**, tôn trọng cấu hình hiện hữu, kiểm tra đúng phạm vi và kiểm thử kết quả sau khi nạp **hai hoặc nhiều lần**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tính idempotent của cấu hình khởi động và phân biệt nó với “chỉ chạy một lần”.
2. Xác định các câu lệnh thường nhân bản giá trị khi nạp lại file: `PATH=...:$PATH`, nối danh sách, đăng ký hook.
3. Dùng `.` trong POSIX shell và `source` trong Bash đúng ngữ cảnh.
4. Viết function POSIX `sh` chỉ thêm một thư mục vào `PATH` **nếu chưa tồn tại dưới dạng phần tử đầy đủ**.
5. Xử lý dấu hai chấm, thư mục rỗng, khoảng trắng và ký tự wildcard trong đường dẫn.
6. Phân biệt **append-if-absent**, **prepend-if-absent** và **ép thứ tự ưu tiên** trong `PATH`.
7. Giải thích lý do không tự động xóa mọi entry trùng nếu chưa hiểu nguồn cấu hình.
8. Thiết lập biến mặc định mà không ghi đè lựa chọn của người dùng.
9. Nhận diện `.profile`, `.bash_profile`, `.bashrc`, `BASH_ENV` và các chế độ login/interactive khác nhau.
10. Tránh việc nạp lặp làm chạy lại installer, đổi directory, ghi log hoặc mở tiến trình nền.
11. Phân biệt function/alias được định nghĩa lại với danh sách hook bị nối thêm phần tử.
12. Viết function PowerShell thêm đường dẫn vào `$env:PATH` theo dấu phân cách của hệ điều hành.
13. Quản lý `PSModulePath`, import module và PowerShell profile có chủ đích.
14. Thiết kế bài test nạp cấu hình hai lần trong môi trường cô lập, không sửa profile thật.
15. Phát hiện sự khác biệt giữa trùng **chuỗi đường dẫn** và trùng **đối tượng filesystem**.
16. Vận hành cấu hình bảo mật, yên lặng và dễ kiểm tra trong terminal, SSH, cron và CI.

## 2. Idempotence nghĩa là gì?

Giả sử `S` là trạng thái shell (biến môi trường, function, alias, danh sách hook...) và `F` là một thao tác nạp cấu hình.

Lý tưởng:

\[
F(F(S)) = F(S)
\]

Nghĩa là khi `F` đã đưa cấu hình tới trạng thái mong muốn, áp dụng `F` thêm lần nữa **không tiếp tục thay đổi phần trạng thái mà `F` quản lý**.

Ví dụ:

```sh
# Không idempotent nếu thư mục đã có sẵn:
PATH="$HOME/.local/bin:$PATH"
export PATH
```

Mỗi lần nạp lại, prefix được thêm một lần nữa.

Ngược lại, thao tác “nếu chưa có phần tử `/home/demo/.local/bin` thì thêm đúng một lần” có thể idempotent theo **phép so sánh được định nghĩa rõ**.

### Một ngoại lệ quan trọng

Idempotence **không** có nghĩa “một script sẽ luôn cho cùng kết quả dù đầu vào thay đổi”. Nếu trước đó thư mục chưa tồn tại nhưng sau này đã được tạo, lần nạp lại có thể **hợp lệ thêm thư mục đó**. Ta muốn tránh thay đổi dư thừa khi trạng thái đã đúng, chứ không đóng băng môi trường vĩnh viễn.

## 3. Ba loại cấu hình và mức độ dễ nhân bản

| Loại thao tác | Ví dụ | Điều xảy ra khi nạp lặp |
| --- | --- | --- |
| **Gán một giá trị cố định** | `export LANG=C.UTF-8` | Thường gán lại cùng giá trị; không nhân bản, nhưng có thể ghi đè lựa chọn người dùng. |
| **Định nghĩa/ghi đè theo tên** | `alias ll='ls -l'`; function tên cố định | Thường thay định nghĩa cùng tên; không tăng số lượng alias, nhưng có thể làm mất customizations. |
| **Nối vào tập/danh sách** | `PATH="$dir:$PATH"`; thêm hook/callback | Dễ tạo entry trùng khi source nhiều lần. |
| **Thực hiện side effect** | Khởi động tiến trình, gửi request, ghi file | Có thể lặp tác động thật mỗi lần nạp. |
| **Nạp module/plugin** | `source plugin.sh`, `Import-Module ...` | Tùy cơ chế nạp và plugin, có thể đăng ký lặp hoặc chạy mã top-level. |

Vì vậy, không thể kiểm tra idempotence chỉ bằng cách xem `PATH`. Một file có thể giữ `PATH` ổn định nhưng vẫn đăng ký **hai event handler** hoặc khởi chạy **hai background process**.

## 4. Vì sao một file startup được nạp nhiều lần?

Những nguyên nhân thường gặp:

- Người dùng sửa file rồi gõ `source ~/.bashrc`.
- `.bash_profile` hoặc `.profile` đã gọi `.bashrc`; người dùng lại source thủ công.
- Một shell hoặc công cụ mở nhiều phiên con, mỗi phiên có môi trường kế thừa từ cha.
- Shell login và interactive shell đi qua các đường khởi động khác nhau.
- Một framework quản lý dotfiles nạp file cấu hình thành phần.
- Một plugin manager thực thi mã khởi tạo sau mỗi lần refresh.
- PowerShell profile được người dùng dot-source để áp dụng thay đổi mà không mở terminal mới.
- Một tool CI/IDE vừa kế thừa environment vừa nạp lại shell startup files.

**Nạp hai lần trong cùng process** và **kế thừa biến môi trường sang process con** là hai hiện tượng khác nhau. Cả hai có thể làm lộ thiết kế “luôn thêm vào đầu danh sách” không an toàn.

## 5. `source` và dấu chấm `.` không mở một shell mới

Trong POSIX shell:

```sh
. './config.sh'
```

Trong Bash có thêm cú pháp tương đương về mục đích:

```bash
source './config.sh'
```

Lệnh đọc và **thực thi mã trong shell hiện tại** theo cơ chế dot-sourcing/source, do đó gán biến, sửa `PATH`, khai báo function hoặc trap có thể ảnh hưởng phiên đang dùng.

So sánh:

```sh
# Nạp cấu hình trong shell hiện tại:
. './config.sh'

# Chạy file trong một shell con:
sh './config.sh'
```

Cách thứ hai có thể xuất output hoặc tác dụng bên ngoài, nhưng các thay đổi shell-local thường không tự được truyền ngược về shell gọi.

### Lưu ý an toàn

Source một file là **thực thi code**, không phải parse một file dữ liệu thụ động. Chỉ source file đáng tin, tránh `. "$path"` nếu `$path` do nguồn không tin cậy chỉ định. File “cấu hình” vẫn có thể chạy `rm`, `curl`, sửa quyền hoặc thay shell state.

## 6. Vấn đề điển hình với `PATH`

Ví dụ cấu hình ban đầu:

```sh
PATH="/usr/local/bin:/usr/bin:/bin"
```

Một dòng cấu hình:

```sh
PATH="$HOME/.local/bin:$PATH"
```

Sau lần đầu:

```text
/home/demo/.local/bin:/usr/local/bin:/usr/bin:/bin
```

Sau lần thứ hai:

```text
/home/demo/.local/bin:/home/demo/.local/bin:/usr/local/bin:/usr/bin:/bin
```

Với một số directory trùng, command lookup vẫn hoạt động. Nhưng:

- Chuỗi environment dài hơn cần thiết.
- Thứ tự lookup khó quan sát khi nhiều công cụ cùng chỉnh `PATH`.
- Có thể gây chi phí tìm kiếm dư thừa.
- Một đoạn code suy luận từ số entry có thể cho kết quả sai.
- Người dùng khó biết đâu là nguồn thay đổi.
- Nếu cấu hình có logic phụ thêm, hành vi lặp có thể vượt xa việc trùng `PATH`.

**Không phải mọi bản sao `PATH` đều ngay lập tức gây lỗi chức năng**, nhưng chúng là dấu hiệu cập nhật không có điều kiện.

## 7. Cấu trúc `PATH` trên Unix-like

`PATH` là một chuỗi gồm các directory, phân cách bằng dấu hai chấm `:`:

```text
/usr/local/bin:/usr/bin:/bin
```

Một thư mục chỉ được xem là đã có nếu nó khớp **một phần tử đầy đủ** giữa hai dấu phân cách, không phải chỉ xuất hiện như substring.

Ví dụ:

```text
/home/demo/bin
/home/demo/bin-extra
```

Hai đường dẫn trên **khác nhau**. Nếu chỉ dùng:

```sh
case "$PATH" in
    *"$candidate"*) ...
esac
```

thì candidate `/home/demo/bin` có thể bị hiểu nhầm là đã có vì nó nằm trong `/home/demo/bin-extra`.

Mẫu đúng sẽ kiểm tra bằng **ranh giới phần tử**:

```text
:<PATH>:
```

rồi tìm `:<candidate>:`.

## 8. Function POSIX `sh`: prepend một directory khi chưa có

Đây là mẫu trọng tâm của bài:

```mermaid
flowchart TD
    A["Nạp cấu hình"] --> B{"Entry hợp lệ?"}
    B -->|Không| E["Báo lỗi; không thêm"]
    B -->|Có| C{"Directory tồn tại?"}
    C -->|Không| F["Bỏ qua; có thể kiểm tra lại khi nạp sau"]
    C -->|Có| D{"PATH đã có phần tử đầy đủ?"}
    D -->|Có| G["Giữ nguyên PATH"]
    D -->|Không| H["Thêm đúng một phần tử"]
```

```sh
# Dùng trong POSIX sh hoặc Bash được source từ file đáng tin.
path_prepend_once() {
    candidate=$1

    # Từ chối entry rỗng và entry không biểu diễn được trong PATH Unix.
    [ -n "$candidate" ] || return 2

    case $candidate in
        *:*)
            printf 'Invalid PATH component: contains colon\n' >&2
            return 2
            ;;
    esac

    # Không thêm directory chưa tồn tại.
    [ -d "$candidate" ] || return 0

    case ":${PATH-}:" in
        *:"$candidate":*)
            # Đã có đủ một phần tử; không nhân bản.
            ;;
        *)
            PATH=$candidate${PATH:+:$PATH}
            export PATH
            ;;
    esac

    return 0
}
```

Dùng trong một file config:

```sh
if [ -n "${HOME:-}" ]; then
    path_prepend_once "$HOME/.local/bin"
fi
```

**Tính chất:** Nếu entry đã có **chuỗi chính xác** trong `PATH`, function không thêm nữa. Nếu directory chưa có, nó không thêm; khi directory được tạo sau này, nạp lại có thể thêm đúng một lần.

### Vì sao viết `*:"$candidate":*`?

- Các dấu `*` đứng ngoài quote là wildcard pattern của `case`.
- `":"` đánh dấu ranh giới phần tử `PATH`.
- `"$candidate"` được quote để ký tự như `[` hoặc `*` trong directory được xem là **dữ liệu literal**, không trở thành wildcard trong pattern.
- `"${PATH-}"` tránh lỗi khi biến chưa được thiết lập trong shell có `set -u`.

Đây là kỹ thuật kiểm tra **thành phần**, không phải grep substring.

## 9. Kiểm tra đường dẫn phải là một directory

Trong function trên:

```sh
[ -d "$candidate" ] || return 0
```

giúp bỏ qua entry chưa tồn tại tại thời điểm nạp.

Lợi ích:

- Không thêm hàng loạt đường dẫn đã bị xóa.
- Giảm rác môi trường khi tool chỉ được cài trên một số máy.
- Cho phép nạp lại sau khi người dùng tạo directory.
- Giữ startup yên lặng với cấu hình tùy chọn.

Nhưng quyết định này có một **tradeoff**: một tool có thể được cài sau khi startup và không có trong `PATH` cho tới khi file được nạp lại hoặc mở shell mới. Nếu hệ thống chủ ý cần một đường dẫn có thể được tạo muộn, bạn phải nêu rõ chính sách chứ không mặc định kiểm tra tồn tại luôn đúng.

### Directory tồn tại chưa chắc an toàn

`[ -d ]` không kiểm tra quyền sở hữu, khả năng ghi của người khác, symlink, filesystem trust hay việc thư mục thực sự chứa command cần tìm. Khi cấu hình có quyền cao hoặc máy chia sẻ, những kiểm tra đó cần được đánh giá riêng.

## 10. Append-if-absent với POSIX shell

Nếu muốn directory ở **cuối** `PATH` thay vì đầu:

```sh
path_append_once() {
    candidate=$1
    [ -n "$candidate" ] || return 2

    case $candidate in
        *:*)
            printf 'Invalid PATH component: colon\n' >&2
            return 2
            ;;
    esac

    [ -d "$candidate" ] || return 0

    case ":${PATH-}:" in
        *:"$candidate":*)
            ;;
        *)
            PATH=${PATH:+$PATH:}$candidate
            export PATH
            ;;
    esac

    return 0
}
```

Điểm khác nằm ở:

```sh
PATH=${PATH:+$PATH:}$candidate
```

so với:

```sh
PATH=$candidate${PATH:+:$PATH}
```

Sử dụng `${PATH:+...}` tránh tạo dấu phân cách dư khi `PATH` rỗng, vốn có thể mang ý nghĩa không an toàn trong một số môi trường.

### Thứ tự ưu tiên command

`PATH` được tìm từ trái sang phải theo cơ chế shell/OS. **Prepend** có thể khiến tool của bạn được ưu tiên so với bản cài hệ thống; **append** thường giữ ưu tiên của các thư mục hiện có.

Việc thay thứ tự tìm command là quyết định có ảnh hưởng đến **tính đúng và bảo mật**, không chỉ là lựa chọn thẩm mỹ.

## 11. Prepend-if-absent không đồng nghĩa luôn đứng đầu

Giả sử `PATH` đã có candidate ở cuối:

```text
/usr/bin:/bin:/home/demo/.local/bin
```

Chạy:

```sh
path_prepend_once "$HOME/.local/bin"
```

không thay đổi `PATH`, vì mục tiêu của function là **không nhân bản**. Nó **không di chuyển** entry hiện có lên đầu.

Hai yêu cầu khác nhau:

- “Thư mục này phải có mặt **đúng một lần**.”
- “Thư mục này phải đứng **đầu danh sách**, và không trùng.”

Nếu cần yêu cầu thứ hai, phải có thuật toán **xóa các entry cũ đúng ranh giới rồi thêm lại một lần**, kèm test an toàn cho entry rỗng, symlink, dấu phân cách, thứ tự và các directory của người dùng. Đừng thay đổi thứ tự command lookup toàn cục chỉ để đạt một invariant mới mà chưa được phê duyệt.

## 12. Không dùng `grep` substring để kiểm tra `PATH`

Mẫu dễ sai:

```sh
printf '%s\n' "$PATH" | grep -q "$candidate"
```

Vấn đề:

1. Substring `/home/demo/bin` khớp cả `/home/demo/bin-extra`.
2. Dấu `.` hoặc `[` trong candidate có thể là biểu thức chính quy.
3. Pipeline không cần thiết cho một phép kiểm tra shell built-in.
4. `$candidate` bắt đầu bằng dấu `-` có thể gây vấn đề option nếu không dùng cú pháp phù hợp.
5. Newline trong đường dẫn làm việc phân tích text khó dự đoán.

Dùng ranh giới phần tử cùng `case` hoặc parser danh sách chính thức. Nếu chọn `grep`, phải xử lý **fixed string, ranh giới, option, encoding** — phức tạp hơn mức cần thiết cho cấu hình startup.

## 13. Những ký tự đặc biệt trong đường dẫn

Ví dụ directory có dấu cách:

```sh
candidate="$HOME/Tools And Scripts"
```

Function `path_prepend_once "$candidate"` vẫn nhận **một đối số** do biến được quote.

Ví dụ directory có ký tự có nghĩa wildcard:

```sh
candidate="$HOME/tools[old]"
```

Nếu pattern trong `case` dùng biến không quote, `[` và `]` có thể trở thành **cú pháp pattern**. Vì thế, `*:"$candidate":*` giữ candidate dưới dạng literal.

### Giới hạn quan trọng của PATH

Trên Unix-like, một tên directory có thể chứa ký tự `:`; nhưng chuỗi `PATH` dùng `:` làm dấu phân cách, nên không thể biểu diễn directory đó như một thành phần độc lập theo cách bình thường. Function trên **từ chối** nó thay vì âm thầm biến một path thành hai entry.

Tương tự, Windows dùng dấu chấm phẩy làm separator cho `PATH`; một đường dẫn chứa chính separator có thể không biểu diễn được theo quy tắc thông thường.

## 14. Entry rỗng và current directory

Trên nhiều hệ Unix-like, một phần tử rỗng trong `PATH` có thể mang ý nghĩa **current working directory**. Ví dụ các dạng cần thận trọng:

```text
:/usr/bin:/bin
/usr/bin::/bin
/usr/bin:/bin:
```

Vì lý do bảo mật, không nên vô tình tạo entry rỗng khi xây `PATH`, nhất là trong shell có quyền cao.

Mẫu nguy hiểm:

```sh
PATH="$PATH:$candidate"
```

nếu `$candidate` rỗng, bạn vừa tạo dấu `:` cuối. Mẫu append-if-absent yêu cầu candidate không rỗng và dùng `${PATH:+...}` để tránh separator dư khi PATH chưa có giá trị.

**Không thêm `.` hoặc entry rỗng vào PATH chỉ để chạy script trong project.** Hãy gọi file bằng đường dẫn rõ `./script.sh` hoặc dùng command trong thư mục được cài đặt/quản lý tin cậy.

## 15. Function ngăn tạo thêm bản sao, không tự xóa bản sao cũ

Giả sử `PATH` **đã** chứa:

```text
/home/demo/.local/bin:/home/demo/.local/bin:/usr/bin
```

Nếu nạp file mới dùng `path_prepend_once`, function thấy candidate đã có và **không thêm một bản sao thứ ba**. Nhưng nó **không tự xóa hai bản sao đang tồn tại**.

Đây là thiết kế có chủ đích:

- Startup config nên tránh làm thay đổi dữ liệu bên ngoài phạm vi nó chịu trách nhiệm.
- Deduplicate toàn bộ `PATH` có thể làm thay đổi thứ tự, entry rỗng hoặc những giá trị có ý nghĩa đặc biệt với người dùng.
- Không thể mặc định hai chuỗi path khác nhau chỉ vì slash/trailing slash là cùng filesystem object.
- Một hệ quản lý cài đặt khác có thể đã thêm entry trước khi file của bạn chạy.

Nếu cần **migrate** cấu hình cũ đã trùng, hãy làm một thao tác kiểm tra/điều chỉnh riêng, có backup và test; đừng lặng lẽ thay cả `PATH` mỗi lần mở terminal.

## 16. Trùng chuỗi và trùng directory vật lý

Hai entry dưới đây có thể trỏ cùng một vị trí:

```text
/home/demo/tools
/home/demo/tools/
```

hoặc:

```text
/home/demo/tools
/home/demo/current-tools
```

khi cái sau là symlink tới cái trước.

Kiểm tra theo chuỗi chính xác **không** phát hiện mọi trường hợp tương đương filesystem. Ngược lại, việc tự ý chuẩn hóa bằng `realpath` cũng có nhược điểm:

- Symlink có thể là cơ chế chọn **phiên bản hiện tại** của công cụ.
- Target symlink có thể thay đổi khi triển khai.
- Filesystem có thể phân biệt hoặc không phân biệt chữ hoa/thường.
- Một directory có thể chưa tồn tại khi config nạp.
- `realpath` và option của nó không đồng nhất trên mọi hệ.
- Canonicalization có thể tạo side effect I/O hoặc thay ngữ nghĩa ưu tiên.

Vì vậy, mẫu trong bài cam kết **không tạo thêm entry có chuỗi giống hệt**, không cam kết loại mọi directory tương đương sau khi resolve symlink. Hãy ghi rõ mức đảm bảo này trong tài liệu code.

## 17. `export PATH` có tự nhân bản gì không?

Không. Trong POSIX shell:

```sh
export PATH
```

đánh dấu biến để child process kế thừa. Nếu lặp lại `export PATH` mà không thay giá trị, nó **không tự thêm một entry**.

Nguồn nhân bản chính là phép gán kiểu:

```sh
PATH="$candidate:$PATH"
```

trước `export`.

Một biến không cần export nếu chỉ được dùng bởi function trong shell hiện tại, nhưng `PATH` phải được export theo mong muốn để chương trình con tìm công cụ trong directory mới. **Gán giá trị và export là hai quyết định riêng**.

## 18. Giá trị mặc định mà không ghi đè ý định người dùng

Ngoài `PATH`, startup thường đặt `EDITOR`, `PAGER`, `LANG`, `HISTSIZE` hoặc biến ứng dụng.

Nếu viết:

```sh
EDITOR=vi
export EDITOR
```

mỗi lần nạp sẽ đặt lại `vi`, kể cả người dùng đã chủ động chọn editor khác trong phiên.

Nếu chỉ muốn giá trị khi biến **chưa được đặt**:

```sh
: "${EDITOR=vi}"
export EDITOR
```

Nếu muốn đặt mặc định khi **chưa có hoặc đang rỗng**:

```sh
: "${EDITOR:=vi}"
export EDITOR
```

Khác biệt:

| Cú pháp | Biến chưa đặt | Biến đã đặt nhưng rỗng | Biến có giá trị |
| --- | --- | --- | --- |
| `${EDITOR=vi}` | Đặt `vi`. | Giữ chuỗi rỗng. | Giữ nguyên. |
| `${EDITOR:=vi}` | Đặt `vi`. | Đặt `vi`. | Giữ nguyên. |
| `EDITOR=vi` | Đặt `vi`. | Đặt `vi`. | **Ghi đè** giá trị có sẵn. |

**Chọn dấu `:` theo hợp đồng:** Một biến rỗng có thể là lựa chọn hợp lệ, chẳng hạn để tắt một tính năng. Đừng tự xem mọi chuỗi rỗng là “chưa cấu hình”.

## 19. Định nghĩa function và alias có tự nhân đôi không?

Trong Bash/POSIX shell, khai báo lại cùng function thường **thay thế định nghĩa**:

```sh
lab_hello() {
    printf 'Hello\n'
}
```

Một alias cũng được gán theo tên:

```sh
alias labls='ls -l'
```

Nạp lại nhiều lần không tạo danh sách function `lab_hello` có ba phần tử. Nhưng vẫn có rủi ro:

- Bạn vô tình ghi đè function/alias do người dùng chỉnh sau lần nạp đầu.
- Tên quá chung như `ls`, `cd`, `test` có thể che hành vi chuẩn.
- Một function được định nghĩa lại có thể dựa vào state trước đó.
- Nếu bên cạnh khai báo có câu lệnh **đăng ký callback**, callback vẫn có thể bị cộng dồn.

Để không phá customizations, dùng namespace riêng hoặc chỉ khai báo alias nếu không có command/alias khác xung đột, theo chính sách rõ ràng. Không coi “định nghĩa lại không tăng số lượng” là bằng chứng toàn bộ cấu hình an toàn khi nạp lặp.

## 20. Những thao tác dễ sinh tác dụng phụ khi source

Một file startup nên hạn chế những câu lệnh sau ở top level:

```sh
# Ví dụ hành vi cần cân nhắc, không nên chạy tự động trong profile.
cd /some/project
some_network_request
start_background_service &
append_event_to_log
```

Ngay cả khi các phép gán `PATH` đã idempotent, mỗi lần source có thể:

- Đổi current directory, làm lệnh kế tiếp chạy sai chỗ.
- Gửi request hoặc khởi động tiến trình mới.
- Ghi thêm dòng vào log/dữ liệu.
- Thêm cron job, hook hay event subscriber.
- Mở editor/nhắc mật khẩu và làm terminal/CI treo.
- Thay đổi `umask`, shell options hoặc trap của phiên.

**Nguyên tắc:** File startup lý tưởng chỉ thiết lập môi trường cần thiết, nhanh, yên lặng và không có tác dụng ngoài ý muốn. Những hoạt động triển khai/cài đặt nên nằm trong lệnh setup riêng có thể được kiểm thử và phê duyệt.

## 21. `PROMPT_COMMAND` và prompt hooks của Bash

Bash có biến `PROMPT_COMMAND` cho phép chạy command trước khi hiển thị primary prompt trong một số ngữ cảnh tương tác.

Một mẫu có thể gây lặp:

```bash
PROMPT_COMMAND="${PROMPT_COMMAND:+$PROMPT_COMMAND; }lab_update_prompt"
```

Mỗi lần source, tên hook lại được nối vào chuỗi. Sau ba lần, prompt có thể gọi `lab_update_prompt` ba lần, làm chậm terminal hoặc ghi log trùng.

### Không có một mẫu append chung cho mọi phiên bản

Trong Bash, `PROMPT_COMMAND` có thể được sử dụng như chuỗi hoặc, ở những phiên bản phù hợp, array. Các plugin prompt thường có cơ chế hook riêng. Việc kiểm tra một substring đơn giản có thể sai khi command chứa dấu `;`, quoting hoặc tên hàm tương tự.

Chiến lược đáng tin:

1. Dùng API registration/deregistration chính thức của framework prompt nếu có.
2. Kiểm tra **entry chính xác** theo đúng kiểu dữ liệu mà framework dùng.
3. Nếu bạn sở hữu hoàn toàn `PROMPT_COMMAND`, thiết lập một hook ổn định thay vì nối vô hạn.
4. Nếu không sở hữu, đừng ghi đè cấu hình của người dùng chỉ để tránh trùng.
5. Kiểm thử số lần hook thực thi sau khi nạp một, hai và ba lần.

Không sao chép ví dụ nối chuỗi ở trên vào profile thật; đó là **phản ví dụ**.

## 22. Completion, history hook và plugin manager

Các trình hỗ trợ completion, history synchronization, prompt themes và runtime manager thường cài đặt code vào shell qua `eval "$(tool init ...)"` hoặc `source` một file.

Những lệnh này có thể:

- Khai báo function (thường thay thế theo tên).
- Chèn một phần tử vào `PATH`.
- Nối một callback vào danh sách.
- Tạo biến hoặc state của plugin.
- Truy vấn filesystem hoặc gọi command con.

**Không được giả định lệnh khởi tạo của mọi tool đều idempotent.** Hãy xem tài liệu phiên bản được cài, xác định có thể source nhiều lần hay không, và tránh nạp cùng một plugin bằng hai con đường (ví dụ framework startup và cấu hình cá nhân).

Một danh sách plugin có phần tử trùng có thể làm framework thực thi initialization **hai lần** dù source file chỉ một lần.

## 23. `trap`: hành vi ghi đè và nối callback

Trong POSIX shell:

```sh
trap 'printf "exit hook\n"' 0
```

thường thiết lập action cho exit condition. Nếu source lại cùng lệnh, trap có thể được **ghi đè bằng cùng action**, chứ không tự nhân đôi như `PATH`.

Nhưng nếu bạn viết logic “lấy trap cũ rồi nối action mới” mỗi lần source, các callback có thể bị lặp. Việc parse output của `trap` để nối hook còn liên quan quoting và sự khác nhau giữa shell.

### Khuyến nghị

- Đừng đăng ký trap của một session tương tác chỉ để cấu hình PATH.
- Một script tác vụ nên **sở hữu lifecycle trap của nó**, thay vì để profile thay trap toàn phiên.
- Nếu framework thực sự yêu cầu nhiều callback, dùng hook registry có kiểm tra duplicate và cleanup thích hợp.
- Không hiểu rằng “sourcable” nghĩa có thể thay vô hạn trap của người dùng.

Tính idempotent ở đây là kiểm soát **danh sách/chuỗi callback**, không chỉ kiểm tra tên tín hiệu.

## 24. Không lạm dụng “đánh dấu đã nạp một lần”

Một cách thường gặp:

```sh
if [ "${LAB_RC_LOADED-}" = 1 ]; then
    return 0
fi
LAB_RC_LOADED=1
```

Nếu đoạn này được **source** trong shell thích hợp, những lần nạp sau có thể bỏ qua toàn bộ file. Điều đó giảm tác dụng lặp, nhưng có các hạn chế:

- Người dùng sửa file rồi source lại sẽ **không nhận thay đổi**.
- Directory mới được tạo sau lần nạp đầu sẽ không được thêm vào PATH.
- Đổi environment hoặc workspace có thể yêu cầu cập nhật cấu hình.
- Biến sentinel có thể bị kế thừa hoặc xung đột nếu export không đúng.
- `return` ở top-level của file **chạy trực tiếp** không có ngữ nghĩa giống sourced file.
- Guard toàn file không làm các side effect **lần đầu** trở nên an toàn.

### Khi nào sentinel hữu ích?

Với phần code có contract **khởi tạo đúng một lần trong cùng shell** và không cần refresh, sentinel có thể phù hợp. Nhưng với `PATH`, biến mặc định và thư mục có thể được cài thêm sau này, **operation-level idempotence** thường hữu ích hơn guard toàn file.

## 25. Thiết kế hai lớp: cấu hình trạng thái và khởi tạo một lần

Một cấu trúc dễ bảo trì:

```text
startup/
├── environment.sh      # Thiết lập giá trị/đường dẫn có điều kiện.
├── interactive.sh      # Alias, prompt, completion khi tương tác.
└── once-only.sh        # Khởi tạo cần chạy một lần, có guard riêng.
```

Cấu trúc trên chỉ minh họa; không bắt buộc phải tạo những file này cho bài thực hành.

### Trách nhiệm của từng lớp

- `environment.sh`: Nạp nhiều lần vẫn giữ `PATH` và biến cấu hình ổn định.
- `interactive.sh`: Không chạy nếu không có phiên tương tác phù hợp; không chèn hook trùng.
- `once-only.sh`: Chỉ thực hiện những hành động mà hợp đồng cho phép khởi tạo một lần; có kiểm soát trạng thái.
- `setup.sh` riêng: Thực hiện thao tác cài đặt, tạo file, thay cấu hình hệ thống, tải dữ liệu hoặc đổi quyền với xác nhận cụ thể.

**Tách side effect ra khỏi startup** thường giải quyết tận gốc vấn đề “source lại bị làm trùng nhiều thứ”.

## 26. Bash: `.bashrc` được đọc khi nào?

Trong Bash, các chế độ shell có đường startup khác nhau:

| Trường hợp Bash phổ biến | File liên quan |
| --- | --- |
| **Interactive login** | `/etc/profile`, sau đó file đầu tiên có thể đọc trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` theo thứ tự ưu tiên. |
| **Interactive non-login** | Thường đọc `/etc/bash.bashrc` hoặc cơ chế system-wide tương ứng theo bản phân phối, rồi `~/.bashrc`; chi tiết system-wide phụ thuộc nền tảng. |
| **Non-interactive shell chạy script** | Không mặc định đọc `~/.bashrc` như shell tương tác; Bash có cơ chế `BASH_ENV` nếu được cấu hình. |
| **Bash chạy với `--noprofile` hoặc `--norc`** | Có thể bỏ qua những đường startup tương ứng theo option. |

Trên nhiều máy, `~/.bash_profile` chủ động source `~/.bashrc` để dùng chung phần cấu hình tương tác. Khi đó một shell login có thể nạp `.bashrc` qua `.bash_profile`, còn người dùng sau đó tự `source ~/.bashrc` lại tạo **lần nạp thứ hai**.

**Không tự sửa tất cả startup files theo một mẫu máy khác**: xem đúng cách hệ thống hiện tại mở shell, rồi đặt logic ở một vị trí chịu trách nhiệm.

## 27. Guard interactive trong `.bashrc`

Những cấu hình chỉ có ý nghĩa khi terminal tương tác gồm:

- Prompt/theme, completion, key bindings.
- Alias tiện ích cho người dùng.
- Màu sắc hoặc hiển thị tiến độ.
- Công cụ cần người dùng xác nhận.

Trong Bash, có thể kiểm tra:

```bash
case $- in
    *i*)
        # Interactive shell.
        ;;
    *)
        # Không chạy phần chỉ dành cho interactive session.
        ;;
esac
```

Nếu `.bashrc` chắc chắn chỉ dùng **bằng cách source** và muốn bỏ qua phần còn lại trong non-interactive shell, một số cấu hình dùng:

```bash
case $- in
    *i*) ;;
    *) return 0 ;;
esac
```

**Lưu ý:** `return` ở top-level chỉ hợp lệ theo ngữ cảnh function/sourced script tương ứng; không chép guard đó vào file dự kiến được chạy trực tiếp bằng `bash file.sh` rồi giả định nó hoạt động giống source.

### PATH không nhất thiết là cấu hình chỉ dành cho interactive

Nếu command batch cũng cần tool trong `$HOME/.local/bin`, không nên giấu cấu hình đường dẫn bắt buộc của batch hoàn toàn sau guard interactive. Hãy tách phần environment và truyền/cấu hình nó tường minh cho script tự động.

## 28. Login shell, non-login shell và PATH trùng qua inheritance

Một phiên terminal có thể kế thừa `PATH` đã được chỉnh bởi:

- Login manager hoặc desktop environment.
- Shell cha.
- IDE/terminal emulator.
- Profile hệ thống.
- Runtime manager.
- File startup của Bash hoặc shell khác.

Giả sử parent đã thêm `$HOME/.local/bin`; child interactive lại chạy `.bashrc` với phép prepend vô điều kiện. Kết quả là **trùng entry** dù mỗi process chỉ source file đúng một lần.

Vì vậy, invariant cần kiểm tra **trạng thái PATH hiện tại**, không chỉ số lần một file riêng được nạp trong process hiện tại.

### Không sửa global PATH chỉ để “dọn trùng”

Nếu parent và child có chính sách PATH khác nhau, việc xóa hết bản sao hoặc thay thứ tự ngầm có thể ảnh hưởng những lệnh đang được người dùng kỳ vọng. Cách an toàn là xác định ownership của từng đoạn cấu hình và ngăn **thêm mới không cần thiết**.

## 29. `BASH_ENV` và rủi ro tác động lên script tự động

Khi Bash chạy non-interactive, nếu biến `BASH_ENV` được thiết lập trong môi trường thích hợp, Bash có thể mở file startup được chỉ định theo cơ chế documented.

Điều này có thể hữu ích cho một hệ thống được quản lý chặt, nhưng cũng tạo rủi ro:

- Mỗi lệnh `bash -c` có thể chịu side effect không ngờ.
- Cấu hình có `echo` làm hỏng output máy đọc.
- PATH, shell options và function xuất ra có thể thay hành vi script.
- Một file không tin cậy chỉ định qua environment có thể bị thực thi.
- Việc debug tái hiện trở nên khó vì shell khác nhau khi có/không có `BASH_ENV`.

**Không dùng `BASH_ENV` làm cách “ép mọi script nạp .bashrc”.** Với CI/script production, tốt hơn truyền environment cần thiết rõ ràng hoặc gọi một bootstrap do ứng dụng kiểm soát.

## 30. PowerShell profile: tương tự mục đích, khác cơ chế

PowerShell có các profile script theo **user/host**. Biến `$PROFILE` trong các host hỗ trợ thường trỏ tới đường dẫn profile hiện tại và có các thuộc tính giúp truy cập những phạm vi khác:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
```

Người dùng có thể chỉnh profile rồi **dot-source** nó lại:

```powershell
. $PROFILE
```

Điều đó thực thi mã PowerShell trong scope hiện tại. Nếu profile luôn làm:

```powershell
$env:PATH = "$HOME\Tools;$env:PATH"
```

thì trên Windows có thể thêm trùng directory vào biến môi trường `PATH` của **process PowerShell hiện tại**.

### Khác biệt đáng nhớ

- PowerShell có **module session state**, `Import-Module`, aliases/functions và event subscription riêng.
- `$env:PATH` được phân cách theo **hệ điều hành**, không mặc định luôn là `;`.
- Các phiên `pwsh` trên Linux/macOS thường dùng `:` cho `PATH`.
- `$PROFILE` có thể chỉ tới những đường dẫn khác nhau tùy host.
- `pwsh -NoProfile` giúp kiểm thử một session không tự nạp profile.

**Đừng sao chép cú pháp shell `PATH="$dir:$PATH"` sang PowerShell**: biến môi trường và cách ghép string khác nhau.

## 31. Dấu phân cách PATH trong PowerShell

Trong PowerShell có thể dùng:

```powershell
[System.IO.Path]::PathSeparator
```

thay vì hard-code `;` hoặc `:`.

Trên Windows, thường là dấu chấm phẩy:

```text
C:\Windows\System32;C:\Program Files\Tools
```

Trên Unix-like, thường là dấu hai chấm:

```text
/usr/local/bin:/usr/bin:/bin
```

### Hợp đồng so sánh đường dẫn

- Windows filesystem thường không phân biệt hoa/thường trong những cấu hình phổ biến, nên có thể dùng so sánh không phân biệt chữ hoa cho việc tránh thêm chuỗi chỉ khác case.
- Unix-like thường dùng so sánh có phân biệt chữ hoa; nhưng macOS có filesystem không phân biệt case trong nhiều cài đặt.
- Symlink/trailing separator vẫn là vấn đề riêng.
- Việc tự chuẩn hóa tất cả path có thể đổi ngữ nghĩa của một symlink cấu hình.

Mẫu tiếp theo chọn **so sánh ordinal không phân biệt case trên Windows** và **ordinal phân biệt case trên Unix-like**. Đây là hợp đồng đơn giản, **không chứng minh mọi path tương đương filesystem đều bị nhận diện trùng**.

## 32. PowerShell: thêm vào PATH một lần, đa nền tảng

Đây là function dùng được theo mô hình Windows PowerShell 5.1 và PowerShell 7 phổ biến:

```powershell
function Add-LabPathOnce {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string] $Directory
    )

    $separator = [string][System.IO.Path]::PathSeparator

    if ($Directory.Contains($separator)) {
        throw "Invalid PATH component: contains separator '$separator'"
    }

    # Dùng vị trí directory tuyệt đối do caller chọn.
    if (-not [System.IO.Path]::IsPathRooted($Directory)) {
        throw "PATH component must be absolute: $Directory"
    }

    if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
        return
    }

    $isWindows = (
        [System.Environment]::OSVersion.Platform -eq
        [System.PlatformID]::Win32NT
    )

    $comparer = if ($isWindows) {
        [System.StringComparer]::OrdinalIgnoreCase
    }
    else {
        [System.StringComparer]::Ordinal
    }

    $current = [string]$env:PATH

    if ($current.Length -gt 0) {
        $entries = $current -split [regex]::Escape($separator)

        foreach ($entry in $entries) {
            if ($comparer.Equals($entry, $Directory)) {
                return
            }
        }

        $env:PATH = "$Directory$separator$current"
    }
    else {
        $env:PATH = $Directory
    }
}
```

Dùng:

```powershell
$toolsDir = Join-Path -Path $HOME -ChildPath 'Tools'
Add-LabPathOnce -Directory $toolsDir
Add-LabPathOnce -Directory $toolsDir
```

Nếu `$toolsDir` là directory hiện hữu và ban đầu chưa có trong `PATH`, hai lời gọi liên tiếp chỉ **thêm đúng một phần tử chuỗi**.

### Những điều function không tự làm

- Không sửa PATH persistent của User/Machine trong Windows Registry.
- Không bảo đảm symlink và đường dẫn khác cách viết được coi là trùng.
- Không tái sắp xếp thứ tự nếu directory đã nằm ở cuối.
- Không kiểm tra ownership/trust của directory.
- Không làm tương tự cho mọi loại biến danh sách hoặc cấu trúc module.

Việc chỉ thay `$env:PATH` có hiệu lực trong **process PowerShell hiện tại**, và các process con tạo sau có thể kế thừa giá trị đó.

## 33. PowerShell: tránh split sai hoặc nối separator thừa

Mẫu thiếu kiểm tra:

```powershell
$env:PATH = "$toolsDir;$env:PATH"
```

lặp trên Windows sẽ nhân bản. Mang nguyên câu này sang PowerShell trên Linux còn sai dấu phân cách.

Mẫu dùng `-contains` không thích hợp nếu `$env:PATH` vẫn là **một chuỗi**, chưa được split:

```powershell
# Không nên so sánh một chuỗi nguyên PATH như một mảng.
if ($env:PATH -contains $toolsDir) {
    # ...
}
```

Đúng hướng:

1. Lấy dấu phân cách từ `[IO.Path]::PathSeparator`.
2. Split thành **entry đầy đủ**.
3. So sánh bằng comparer theo hợp đồng.
4. Chỉ nối khi không có entry trùng.
5. Xử lý `PATH` rỗng để tránh `;` hoặc `:` dư.

Không dùng `.Contains($toolsDir)` trên chuỗi PATH vì dễ khớp một **substring** như `C:\Tools` nằm trong `C:\ToolsOld`.

## 34. PowerShell `PSModulePath` cũng có thể bị nhân bản

`PSModulePath` cho biết các thư mục PowerShell dùng để tìm module, có thể quan sát bằng:

```powershell
$env:PSModulePath
```

Cơ chế phân cách nhiều đường dẫn dựa trên môi trường host. Việc luôn nối:

```powershell
$env:PSModulePath = "$myModules;$env:PSModulePath"
```

vừa có thể lặp entry, vừa **không portable** sang PowerShell Unix-like.

### Nguyên tắc xử lý

- Viết một helper dạng **append/prepend-if-absent theo entry**, tương tự `Add-LabPathOnce`, nhưng áp dụng cho đúng biến đích.
- Chọn thứ tự module lookup có chủ đích; một module trùng tên ở thư mục khác có thể được chọn khác dự tính.
- Kiểm tra version/path của module khi cần tái lập.
- Không sửa `PSModulePath` máy/người dùng một cách bừa bãi chỉ để chạy một script.
- Nếu module đi cùng ứng dụng, cân nhắc `Import-Module` bằng **đường dẫn tường minh** từ `$PSScriptRoot`.

Không áp một function PATH nguyên bản lên chuỗi module path khi chưa xác nhận tính hợp lệ và semantics của danh sách đó.

## 35. `Import-Module` và nguy cơ reinitialization

Một profile có thể có:

```powershell
Import-Module -Name 'ExampleTools'
```

PowerShell quản lý module đã nạp trong session, nên việc import lại không luôn đồng nghĩa tạo thêm bản sao của mọi command. Nhưng module vẫn có mã top-level, module version, nested modules, hook và state có thể chịu ảnh hưởng của **cách import và tùy chọn**.

Đặc biệt:

```powershell
Import-Module -Name 'ExampleTools' -Force
```

có thể làm module được **nạp lại**, khiến mã khởi tạo được chạy lại theo cơ chế tương ứng. Nếu module đăng ký event, sửa environment hoặc ghi file mà không kiểm soát idempotence, có thể phát sinh tác dụng lặp.

### Kiểm tra trước khi import

```powershell
if (-not (Get-Module -Name 'ExampleTools')) {
    Import-Module -Name 'ExampleTools' -ErrorAction Stop
}
```

Đây chỉ là **guard đơn giản**. Nó không đảm bảo module đã nạp có đúng **version/path** cần thiết. Khi một hệ thống yêu cầu module cụ thể, phải so sánh version/path và khai báo phụ thuộc rõ ràng, không chỉ kiểm tra tên.

## 36. Event subscription trong PowerShell dễ bị đăng ký lặp

PowerShell hỗ trợ các cơ chế như `Register-EngineEvent`, `Register-ObjectEvent` hoặc event handler theo module. Việc source profile nhiều lần có thể **đăng ký nhiều subscriber** cùng làm một việc.

Ví dụ tình huống:

```powershell
# Phản ví dụ: nếu chạy nhiều lần có thể tạo nhiều subscriber.
Register-EngineEvent `
    -SourceIdentifier 'Lab.CustomEvent' `
    -Action { Write-Verbose 'Event handled' }
```

Đừng sao chép phản ví dụ này vào profile thật. Một event có thể kích hoạt action lặp nhiều lần, và việc gỡ subscriber cần biết đúng phạm vi của session/module.

### Cách thiết kế

- Chọn SourceIdentifier có namespace riêng.
- Dùng `Get-EventSubscriber` để kiểm tra subscription phù hợp trước khi đăng ký.
- Nếu cần thay handler, gỡ đúng **subscription do ứng dụng sở hữu**, rồi đăng ký mới theo quy trình an toàn.
- Không gỡ mọi subscriber có cùng tên chung nếu nhiều module có thể dùng.
- Cân nhắc đưa registration vào một module có vòng đời rõ ràng thay vì profile.

**Nguyên tắc mở rộng:** Những thứ được **đăng ký/nối thêm** cần idempotency theo identity của entry, không chỉ theo tên file đã được source.

## 37. PowerShell alias và function cũng có thể ghi đè

Trong PowerShell:

```powershell
function Get-LabGreeting {
    'Hello'
}
```

Nếu profile được dot-source lần nữa, function cùng tên thường được **định nghĩa lại**, không tạo hai command trùng tên trong cùng scope theo cách một danh sách hoạt động.

Tuy nhiên, nếu bạn đã chủ động sửa function trong phiên, source profile lại có thể ghi đè thay đổi đó.

Đối với alias:

```powershell
Set-Alias -Name 'labg' -Value 'Get-LabGreeting'
```

tương tự, việc chạy lại không nhất thiết tạo nhiều alias, nhưng có thể đổi alias đang tồn tại theo tên và scope.

### Bài học thiết kế

- Dùng tên riêng, tránh che cmdlet phổ biến.
- Không tự động ghi đè alias/function của người dùng ngoài phạm vi được công bố.
- Đưa reusable API vào module với command export rõ ràng khi dự án đủ lớn.
- Chỉ đăng ký completion/hook khi framework chưa có entry tương ứng.

Không đồng nhất “không nhân bản” với “không thay đổi trải nghiệm người dùng”.

## 38. Nạp profile lặp có làm tăng số tiến trình không?

Có thể, nếu profile chứa một lệnh background hoặc launch process ở top level.

Ví dụ phản pattern:

```bash
# Không nên tự động khởi chạy process mới mỗi lần source.
some_background_helper &
```

Từng lần source có thể chạy thêm một process, dù PATH idempotent và function/alias không trùng.

Tương tự trong PowerShell:

```powershell
# Phản ví dụ: tạo thêm process mỗi lần profile chạy.
Start-Process -FilePath 'some-helper'
```

Nếu một agent hoặc dịch vụ thực sự cần chạy lâu dài, hãy quản lý bằng service manager hoặc cơ chế session lifecycle có kiểm tra ownership, PID/process identity và cleanup. Một sentinel trong profile không thay được service manager, đặc biệt khi người dùng mở nhiều terminal/process khác nhau.

**Không đưa việc khởi tạo dịch vụ thật vào bài kiểm thử idempotence** chỉ vì muốn đo số lần mở terminal.

## 39. Giữ startup nhanh và yên lặng

Startup file thường được chạy rất nhiều lần trong ngày. Một đoạn không tạo PATH trùng nhưng luôn gọi tool chậm vẫn gây trải nghiệm kém:

```sh
# Phản ví dụ: command nặng trên mỗi lần nạp.
very_slow_network_lookup
```

Những việc nên tránh ở top level:

- Update package hoặc kiểm tra mạng không có timeout.
- Mở chương trình GUI, editor hoặc hỏi password.
- In banner dài vào stdout trong đường khởi tạo shell dùng cho script.
- Scan toàn bộ filesystem mỗi lần prompt.
- Ghi log mỗi lần startup nếu không có chính sách rotation.
- Thay working directory của người dùng.
- Đặt `set -e`, `IFS`, `umask` hoặc trap toàn shell mà không hiểu hệ quả.

Nếu một tác vụ cần thiết nhưng tốn thời gian, cân nhắc **lazy initialization** hoặc cache có TTL. Cache cần được kiểm tra chính sách invalidation; “chỉ chạy một lần” cũng có thể dẫn tới trạng thái cũ không được cập nhật.

## 40. Không dùng startup file để “sửa” mọi môi trường CI

Một script CI có thể chạy với:

```sh
bash --noprofile --norc -c '...'
```

hoặc một shell khác không đọc các file cá nhân. Đó thường là **mong muốn để có môi trường tái lập**.

Nếu một job production cần một tool path, đừng phụ thuộc người dùng đã từng mở terminal để source `.bashrc`. Nên thiết lập qua:

- Environment của runner/service.
- Build image hoặc bước setup được kiểm soát.
- Tham số `--config`/`--tool-dir` rõ ràng.
- Một bootstrap script ứng dụng mà CI chủ động gọi.
- Đường dẫn tuyệt đối khi phù hợp.

Mục tiêu là **reproducible configuration**: cùng dữ liệu đầu vào và phiên bản tool thì có kết quả như nhau, dù terminal người dùng chưa từng được mở.

## 41. PATH và an toàn chuỗi lệnh

Thứ tự `PATH` quyết định chương trình nào được chạy khi bạn gõ tên không có đường dẫn:

```sh
some-tool --version
```

Nếu đặt một directory writable bởi người khác **trước** các thư mục hệ thống, một chương trình giả mạo cùng tên có thể được ưu tiên. Nguy cơ tăng khi dùng sudo, automation có quyền cao hoặc máy đa người dùng.

### Checklist tối thiểu khi thêm PATH entry

- Directory là **đường dẫn bạn thực sự mong muốn**.
- Không rỗng và không chứa separator không biểu diễn được.
- Không vô tình thêm `.` hoặc entry tương đương current directory.
- Quyền owner và khả năng ghi được kiểm soát.
- Symlink và target của nó có nguồn tin cậy.
- Vị trí **prepend** hay **append** được chọn có chủ đích.
- Script quan trọng có thể dùng absolute executable path hoặc kiểm tra command identity.

**Idempotence không phải ranh giới bảo mật.** Một entry chỉ xuất hiện một lần vẫn nguy hiểm nếu directory đó không đáng tin cậy.

## 42. Cẩn trọng với `LD_LIBRARY_PATH`, `MANPATH` và biến danh sách khác

Nhiều biến môi trường chứa danh sách phân cách bởi dấu nào đó, nhưng **không có nghĩa chúng có cùng ngữ nghĩa với PATH**.

Ví dụ:

- `LD_LIBRARY_PATH` ảnh hưởng việc tìm thư viện động trên một số hệ Unix-like, có rủi ro bảo mật và hạn chế trong môi trường chạy với đặc quyền.
- `MANPATH` có semantics riêng cho entry rỗng hoặc default search path trên nhiều hệ.
- `PYTHONPATH` điều khiển đường tìm module Python, tương tác với môi trường interpreter/virtual environment.
- `CLASSPATH` của Java có cú pháp/đường dẫn phụ thuộc nền tảng.
- `PSModulePath` của PowerShell ảnh hưởng module discovery.

Đừng sao chép nguyên helper PATH sang các biến khác mà không đọc **quy tắc separator, giá trị rỗng, thứ tự và phạm vi ưu tiên** của chính biến đó.

Nhiều tool cung cấp lệnh initialization riêng. Nên ưu tiên API ổn định mà tool công bố và kiểm thử tính idempotence của nó, thay vì tự nối string theo suy đoán.

## 43. Lab an toàn: tạo một file cấu hình tách biệt

Không cần sửa `.bashrc` thật để học. Trên hệ Unix-like có `mktemp`, trong một **thư mục làm việc được phép tạo file**, chạy:

```sh
lab_dir=$(mktemp -d "${TMPDIR:-/tmp}/startup-once.XXXXXXXX") || exit 1
mkdir -p "$lab_dir/bin" || exit 1

printf 'Lab directory: %s\n' "$lab_dir"
```

`mktemp -d` phổ biến trên GNU/BSD nhưng không phải tiện ích/option POSIX được bảo đảm ở mọi hệ. Bài lab tạo thư mục riêng và chỉ dùng script do chính bạn viết, không tải mã bên ngoài.

### Tạo file config trong thư mục lab

```sh
cat > "$lab_dir/lab-rc.sh" <<'RC'
path_prepend_once() {
    candidate=$1
    [ -n "$candidate" ] || return 2

    case $candidate in
        *:*) return 2 ;;
    esac

    [ -d "$candidate" ] || return 0

    case ":${PATH-}:" in
        *:"$candidate":*)
            ;;
        *)
            PATH=$candidate${PATH:+:$PATH}
            export PATH
            ;;
    esac

    return 0
}

path_prepend_once "$LAB_STARTUP_DIR/bin"
RC
```

Delimiter `'RC'` giữ nội dung bên trong **literal**, không mở rộng `$candidate`, `$PATH` hoặc `$LAB_STARTUP_DIR` tại lúc tạo file.

**Chú ý:** Câu `>` sẽ ghi đè nếu đường dẫn tệp đích đã tồn tại. Trong lab dùng directory tên ngẫu nhiên mới; khi làm việc ngoài lab, không chạy mẫu này lên một tệp cấu hình đã có nội dung quan trọng.

## 44. Lab: source một, hai và ba lần

Truyền đường dẫn lab vào **shell con riêng** để không thay PATH của terminal hiện tại:

```sh
LAB_STARTUP_DIR=$lab_dir
export LAB_STARTUP_DIR

sh -c '
    rc_file=$1

    . "$rc_file" || exit 3
    after_first=$PATH

    . "$rc_file" || exit 4
    after_second=$PATH

    . "$rc_file" || exit 5
    after_third=$PATH

    if [ "$after_first" != "$after_second" ]; then
        printf "FAIL after second load\n" >&2
        exit 8
    fi

    if [ "$after_second" != "$after_third" ]; then
        printf "FAIL after third load\n" >&2
        exit 9
    fi

    printf "PASS: PATH unchanged after repeated loading\n"
    printf "PATH=%s\n" "$PATH"
' sh "$lab_dir/lab-rc.sh"
```

Kỳ vọng shell con in `PASS`. Lần đầu có thể thêm entry mới; các lần tiếp theo không thay chuỗi PATH vì entry đã có.

### Tại sao dùng `sh -c` và không source trực tiếp trong terminal?

- Thí nghiệm không làm nhiễu PATH của phiên đang sử dụng.
- Không cần phục hồi environment bằng các phép gán dễ sai.
- Có thể kiểm tra exit status và kết quả độc lập.
- Test lại trong môi trường với PATH đầu vào khác mà không đóng terminal.

**Giữ lại thư mục lab để kiểm tra nếu cần.** Không đưa lệnh xóa đệ quy không kiểm tra vào bài; chỉ dọn tài nguyên sau khi xác minh chính xác đường dẫn vừa tạo.

## 45. Lab: thử ngăn false positive theo substring

Một test quan trọng phải chứng minh candidate `/tmp/foo/bin` không bị xem là trùng chỉ vì `PATH` có `/tmp/foo/bin-extra`.

Trong lab đã tạo, thêm directory khác:

```sh
mkdir -p "$lab_dir/bin-extra" || exit 1
```

Sau đó test trong shell con:

```sh
LAB_STARTUP_DIR=$lab_dir
export LAB_STARTUP_DIR

sh -c '
    rc_file=$1

    PATH="$LAB_STARTUP_DIR/bin-extra:/usr/bin:/bin"
    export PATH

    . "$rc_file" || exit 3

    case ":$PATH:" in
        *:"$LAB_STARTUP_DIR/bin":*)
            printf "PASS: full PATH component added\n"
            ;;
        *)
            printf "FAIL: substring mistaken for full component\n" >&2
            exit 8
            ;;
    esac
' sh "$lab_dir/lab-rc.sh"
```

Mẫu này chỉ chứng minh helper xử lý ranh giới chuỗi trong một tình huống cụ thể, **không** chứng minh mọi đường dẫn symlink/case/trailing slash được chuẩn hóa.

## 46. Kiểm tra số entry trùng mà không sửa dữ liệu

Để quan sát PATH trong một shell học tập, có thể tách các entry bằng công cụ phù hợp. Ví dụ đơn giản trên Unix-like với `awk`:

```sh
printf '%s\n' "$PATH" |
    awk -F: '{
        for (i = 1; i <= NF; i++) {
            if ($i == "") {
                print "(empty PATH entry)"
            } else {
                print $i
            }
        }
    }'
```

Đây là **cách quan sát**; nó không sửa PATH. Ví dụ giả định `PATH` không chứa newline bất thường. Nó vẫn hiển thị entry trùng theo **chuỗi**, không canonicalize symlink hoặc filesystem.

### Không xóa duplicates ngầm

Một số câu lệnh `awk` hoặc `sort -u` sẽ làm mất **thứ tự ưu tiên** của PATH. Đặc biệt:

```sh
# Không dùng để thay PATH một cách mù quáng:
# printf '%s\n' "$PATH" | tr ':' '\n' | sort -u
```

`sort -u` sắp xếp theo thứ tự chữ, **không** giữ thứ tự command lookup. Nếu muốn di chuyển/xóa entry trong PATH, phải có thuật toán giữ thứ tự và policy rõ.

## 47. PowerShell lab: kiểm tra source profile mà không sửa profile thật

Trong một phiên PowerShell thử nghiệm, bạn có thể tạo function `Add-LabPathOnce` ở mục 32 rồi chạy:

```powershell
$labDir = Join-Path ([System.IO.Path]::GetTempPath()) (
    'ps-startup-once-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $labDir -ErrorAction Stop |
    Out-Null

$toolsDir = Join-Path $labDir 'Tools'

New-Item -ItemType Directory -Path $toolsDir -ErrorAction Stop |
    Out-Null

Add-LabPathOnce -Directory $toolsDir
$first = $env:PATH

Add-LabPathOnce -Directory $toolsDir
$second = $env:PATH

if ($first -ne $second) {
    throw 'FAIL: PATH changed after second invocation'
}

Write-Output 'PASS: repeated invocation did not duplicate PATH'
```

### Lưu ý quan trọng

Đoạn trên **thay `$env:PATH` trong process PowerShell thử nghiệm**. Nếu không muốn ảnh hưởng phiên làm việc, chạy trong một process PowerShell riêng với `-NoProfile` hoặc lưu/khôi phục giá trị gốc cẩn thận:

```powershell
$oldPath = $env:PATH

try {
    Add-LabPathOnce -Directory $toolsDir
    Add-LabPathOnce -Directory $toolsDir
}
finally {
    $env:PATH = $oldPath
}
```

Cấu trúc `try/finally` giúp phục hồi trong các đường thực thi thông thường mà runtime kiểm soát, **không** đảm bảo khi process bị `SIGKILL` hoặc máy mất nguồn. Thư mục lab được tạo vẫn còn cho tới khi người học chủ động dọn.

## 48. Kiểm thử một cấu hình “tưởng idempotent”

Một test tốt không chỉ nhìn `PATH`:

| Điều cần quan sát | Sau 1 lần nạp | Sau 3 lần nạp | Đạt khi |
| --- | --- | --- | --- |
| Số entry PATH do cấu hình quản lý | Tối đa 1. | Vẫn tối đa 1. | Không nhân bản. |
| Giá trị `EDITOR` người dùng tự chọn | Được giữ. | Vẫn được giữ. | Không ghi đè không cần thiết. |
| Alias/function do cấu hình quản lý | Được định nghĩa đúng. | Cùng tên/hành vi. | Không phát sinh tên/side effect mới. |
| Prompt callback được chạy mỗi prompt | Số lần theo contract. | Không tăng do source. | Không đăng ký lặp. |
| Background helper | Theo lifecycle đã định. | Không tăng process ngoài ý muốn. | Không tự khởi chạy bản sao. |
| Current working directory | Không bị đổi bất ngờ. | Vẫn nguyên. | Startup không chiếm quyền điều hướng. |
| Stdout khi dùng trong script | Không có banner rác. | Vẫn sạch. | Không làm hỏng pipeline. |
| Lỗi và exit status | Được báo rõ. | Không bị che. | Không báo pass giả. |

### Cần test trong cùng shell hay shell mới?

**Cả hai**, nếu cấu hình phải hoạt động ở cả hai tình huống:

1. Source lại trong **một shell** → kiểm tra idempotence trực tiếp.
2. Mở **shell con** kế thừa PATH → kiểm tra không thêm bản sao vào PATH đã có từ parent.
3. Mở session **không profile** → kiểm tra dependency ứng dụng không vô tình dựa vào startup người dùng.

Không dùng một ảnh chụp PATH sau một lần startup làm bằng chứng cho mọi trường hợp.

## 49. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `PATH` dài lên mỗi khi source `.bashrc`. | Prepend/append vô điều kiện. | Helper chỉ thêm nếu chưa có phần tử đầy đủ. |
| `/home/demo/bin-extra` khiến `/home/demo/bin` bị xem là đã có. | So khớp substring. | Dùng ranh giới `:` trong `case`. |
| Entry với `[` bị match sai. | Biến path được dùng như glob pattern. | Quote phần biến trong pattern. |
| PATH xuất hiện dấu `::` hoặc dấu `:` cuối. | Nối entry rỗng. | Từ chối rỗng, xử lý PATH trống tường minh. |
| Directory không tồn tại vẫn vào PATH. | Không kiểm tra điều kiện. | `[ -d ]` nếu policy muốn bỏ qua entry thiếu. |
| Nạp lại làm PATH không đổi nhưng theme chạy ba lần. | Callback/hook nối lặp. | Kiểm tra registration, không chỉ PATH. |
| `source` làm đổi CWD. | Startup gọi `cd` top-level. | Không tự `cd`; dùng function điều hướng khi người dùng gọi. |
| Cấu hình chậm dần khi mở terminal. | Tool init hoặc network call lặp. | Cache/lazy init và đo startup. |
| Sentinel khiến sửa config không có hiệu lực. | Guard bỏ qua toàn file. | Idempotence ở từng thao tác, guard chỉ phần once-only. |
| File `.bashrc` gây lỗi trong cron. | Cấu hình interactive bị dùng trong batch. | Tách config, truyền dependency cho CI tường minh. |
| `PSModulePath` có dấu `;` trên Linux. | Hard-code Windows separator. | Dùng `[IO.Path]::PathSeparator`. |
| PowerShell PATH có directory trùng do `.Contains`. | So khớp substring trên chuỗi. | Split thành entry, dùng comparer. |
| `Import-Module -Force` làm event handler lặp. | Module reinitialization có side effect. | Quản lý lifecycle và import/version rõ. |
| Profile PowerShell viết module vào User/Machine PATH ngoài ý muốn. | Không phân biệt process env với persistent env. | Chỉ sửa phạm vi đã được yêu cầu. |
| PATH khác nhau giữa máy và container. | Kế thừa environment, shell mode và filesystem khác. | Test môi trường đích, không dựa vào laptop. |
| `sort -u` làm command khác được ưu tiên. | Tự reorder PATH. | Không xóa trùng bằng sort ngẫu nhiên. |
| Shell có quyền cao dùng tool giả mạo. | Prepend directory không tin cậy. | Kiểm tra quyền/trust và thứ tự PATH. |
| Source file tải từ Internet gây side effect. | Coi file config là dữ liệu an toàn. | Review nguồn, không thực thi mã không tin cậy. |

## 50. Bài tập tự kiểm tra

### Bài 1 — Khái niệm idempotence

**Hỏi:** Với một thao tác cấu hình `F`, phương trình \(F(F(S)) = F(S)\) diễn đạt điều gì?

**Đáp án:** Khi trạng thái đã được đưa về cấu hình mong muốn, chạy `F` lại không tạo thêm thay đổi thuộc phạm vi quản lý của `F`.

### Bài 2 — Tìm nguyên nhân trùng

**Hỏi:** Vì sao `PATH="$HOME/.local/bin:$PATH"` trong `.bashrc` dễ nhân bản entry?

**Đáp án:** Mỗi lần `.bashrc` được source, câu lệnh **luôn** nối thêm cùng directory mà không kiểm tra nó đã có hay chưa.

### Bài 3 — Ranh giới thành phần

**Hỏi:** PATH chứa `/home/demo/bin-extra`. Có nên xem `/home/demo/bin` đã tồn tại không?

**Đáp án:** Không. Chỉ khớp khi đó là **entry đầy đủ**; dùng kiểm tra ranh giới `:<candidate>:` thay vì substring.

### Bài 4 — POSIX `source`

**Hỏi:** Cú pháp portable để nạp một file trong POSIX `sh` là gì?

**Đáp án:**

```sh
. './config.sh'
```

`source` là cú pháp có ở Bash và một số shell khác, không phải từ khóa POSIX bắt buộc.

### Bài 5 — Vì sao quote candidate?

**Hỏi:** Tại sao dùng `*:"$candidate":*` thay vì `*:$candidate:*` trong `case`?

**Đáp án:** Quote biến để `[` hoặc `*` trong chuỗi đường dẫn được xem là **literal**, không bị diễn giải như wildcard của shell pattern.

### Bài 6 — PATH trống

**Hỏi:** Mẫu prepend nào tránh tạo `:` thừa khi PATH rỗng?

**Đáp án:**

```sh
PATH=$candidate${PATH:+:$PATH}
export PATH
```

với điều kiện `candidate` đã được kiểm tra không rỗng và hợp lệ.

### Bài 7 — Append và prepend

**Hỏi:** Prepend và append khác nhau ở điểm gì?

**Đáp án:** Prepend đưa directory mới vào đầu, có thể đổi command được ưu tiên; append đặt cuối, thường giữ ưu tiên cũ.

### Bài 8 — Đã ở cuối PATH

**Hỏi:** `path_prepend_once` có chuyển một directory từ cuối PATH lên đầu không?

**Đáp án:** Không. Nó chỉ thêm khi **chưa tồn tại**. Bài toán enforce-first yêu cầu thao tác tái sắp xếp riêng.

### Bài 9 — Bản sao đã tồn tại

**Hỏi:** PATH đã chứa hai entry giống nhau trước khi nạp config mới. Helper append-if-absent có xóa chúng không?

**Đáp án:** Không. Nó ngăn thêm entry mới; việc dọn dữ liệu cũ là nhiệm vụ riêng, phải giữ thứ tự và semantics.

### Bài 10 — Default variable

**Hỏi:** `${EDITOR=vi}` khác `${EDITOR:=vi}` khi `EDITOR` đang là chuỗi rỗng?

**Đáp án:** Dạng `=` giữ rỗng; dạng `:=` đặt lại `vi`.

### Bài 11 — Source và child shell

**Hỏi:** Vì sao `sh ./config.sh` thường không sửa PATH của shell gọi?

**Đáp án:** File chạy trong shell con; thay đổi biến shell/environment của child không tự chảy ngược về parent.

### Bài 12 — Bash startup

**Hỏi:** Bash interactive non-login có thường nạp `.bashrc` không? Bash noninteractive luôn nạp `.bashrc` chứ?

**Đáp án:** Interactive non-login thường đọc `.bashrc`; noninteractive không mặc định như vậy và có cơ chế khác như `BASH_ENV` khi được cấu hình.

### Bài 13 — Sentinel

**Hỏi:** Vì sao guard “đã nạp thì return” có thể gây lỗi khi một tool directory được tạo sau lần source đầu?

**Đáp án:** Nó chặn cả cập nhật **hợp lệ**; operation-level idempotence cho phép nạp lại để thêm entry mới khi điều kiện thay đổi.

### Bài 14 — `PROMPT_COMMAND`

**Hỏi:** `PROMPT_COMMAND="$PROMPT_COMMAND; hook"` có thể tạo lỗi gì?

**Đáp án:** Nạp lại nhiều lần có thể gọi cùng hook nhiều lần trước mỗi prompt. Cần cơ chế kiểm tra registration theo loại dữ liệu/framework.

### Bài 15 — PowerShell separator

**Hỏi:** Vì sao không hard-code `;` cho `$env:PATH` trên PowerShell đa nền tảng?

**Đáp án:** Trên Unix-like, PATH thường phân cách bằng `:`; dùng `[IO.Path]::PathSeparator`.

### Bài 16 — PowerShell `Contains`

**Hỏi:** Vì sao `$env:PATH.Contains($dir)` không phải phép kiểm tra duplicate đáng tin?

**Đáp án:** Nó kiểm tra **substring** trong chuỗi PATH, có thể khớp một path dài hơn. Cần split thành entry đầy đủ.

### Bài 17 — Module import

**Hỏi:** Kiểm tra `Get-Module -Name ExampleTools` có đủ để bảo đảm đúng module version/path không?

**Đáp án:** Không. Có thể có module cùng tên với version hoặc đường dẫn khác; cần kiểm tra metadata phù hợp với dependency contract.

### Bài 18 — Security

**Hỏi:** Vì sao một PATH entry xuất hiện đúng một lần vẫn có thể nguy hiểm?

**Đáp án:** Nếu directory writable bởi người khác và được ưu tiên tìm command, chương trình giả mạo có thể được thực thi. Idempotence không thay kiểm tra quyền/trust.

### Bài 19 — CI

**Hỏi:** Vì sao script CI không nên phụ thuộc `~/.bashrc` của người phát triển?

**Đáp án:** CI có thể chạy shell noninteractive, không có profile hoặc có environment khác; dependency cần được khai báo và cấu hình rõ.

### Bài 20 — Lab

**Hỏi:** Kiểm thử tối thiểu nào chứng minh một helper PATH không tạo bản sao khi nạp lặp?

**Đáp án:** Chạy helper một lần, lưu snapshot của PATH, chạy lại hai hoặc ba lần trong **cùng shell** rồi so sánh chuỗi PATH; test thêm trường hợp substring, PATH rỗng và đường dẫn đặc biệt.

## 51. Checklist trước khi áp dụng vào profile thật

- [ ] Đã xác định file được đọc trong **login**, **interactive** hay **noninteractive** shell?
- [ ] Đã tránh khai báo cùng PATH entry ở nhiều startup files khi không cần?
- [ ] Các cập nhật danh sách có kiểm tra **entry đầy đủ**, không substring?
- [ ] Đã quote đường dẫn và kiểm tra separator/entry rỗng?
- [ ] Trạng thái PATH trống không tạo `:` hoặc `;` thừa?
- [ ] Prepend hay append được chọn theo mức ưu tiên mong muốn?
- [ ] Không tự ý reorder toàn PATH hoặc dùng `sort -u`?
- [ ] Đã phân biệt trùng chuỗi với trùng filesystem path/symlink?
- [ ] Nếu kiểm tra directory tồn tại, đã hiểu hậu quả khi directory được tạo muộn?
- [ ] Các biến default có tôn trọng lựa chọn hiện hữu của người dùng?
- [ ] Function/alias có tên riêng, không che command quan trọng?
- [ ] Prompt/completion/event hooks có cơ chế tránh đăng ký lặp?
- [ ] Không đặt tác vụ cài đặt, ghi file, gọi mạng hoặc khởi chạy service vào startup vô điều kiện?
- [ ] Không làm thay đổi CWD, trap, `umask`, shell options ngoài ý định?
- [ ] Có tránh `return` top-level nếu file còn được dự định chạy trực tiếp?
- [ ] Không dựa vào guard once-only để chặn mọi cập nhật hợp lệ?
- [ ] Trên PowerShell có dùng separator theo hệ điều hành?
- [ ] Nếu dùng `Import-Module`, đã kiểm tra version/path và side effect lúc import?
- [ ] Đã tránh sửa PATH persistent toàn hệ thống khi chỉ cần process-local?
- [ ] PATH entries có nguồn tin cậy và quyền filesystem phù hợp?
- [ ] Startup không tạo output làm hỏng JSON/CSV của script khác?
- [ ] Đã thử source **1, 2, 3 lần trong cùng process**?
- [ ] Đã thử một shell con kế thừa environment?
- [ ] Đã thử môi trường không profile/CI nếu ứng dụng yêu cầu?
- [ ] Đã có backup và đường phục hồi trước khi chỉnh profile sản xuất?

## 52. Tổng kết

**Giữ cấu hình có thể nạp nhiều lần mà không nhân bản giá trị** là một yêu cầu quan trọng của shell startup. Một file `.bashrc`, `.profile` hoặc PowerShell profile có thể được source lại theo nhu cầu, được gọi gián tiếp từ file khác hoặc được nạp trong môi trường đã kế thừa PATH từ process cha. Nếu cứ thêm entry vô điều kiện, cấu hình sẽ nhân bản dần, dù công việc ban đầu chỉ muốn bảo đảm một thư mục có thể được tìm thấy.

Cách xử lý cốt lõi là **thiết kế từng phép cập nhật theo trạng thái hiện có**. Với POSIX shell, kiểm tra directory như **một phần tử đầy đủ** của `PATH` bằng ranh giới dấu hai chấm, quote candidate để tránh pattern wildcard và chỉ prepend/append khi chưa có. Với PowerShell, split `$env:PATH` theo `[IO.Path]::PathSeparator`, so sánh từng entry bằng comparer phù hợp rồi mới nối.

Idempotence không chỉ là PATH: còn có giá trị mặc định, aliases, prompt hooks, event subscribers và side effect lúc khởi tạo. **Guard “đã nạp” toàn file** chỉ phù hợp với phần thật sự cần chạy đúng một lần; nó không thay thế các thao tác cập nhật có điều kiện, đặc biệt khi environment có thể thay đổi sau khi shell mở.

Sau cùng, hãy giữ startup **nhanh, yên lặng, không ghi đè lựa chọn người dùng, không tự động chạy thao tác nguy hiểm**, và kiểm thử bằng cách nạp lại trong một shell riêng. Khi cấu hình được thiết kế idempotent, bạn có thể sửa và nạp lại nó một cách có kiểm soát mà không tích lũy bản sao hoặc gây bất ngờ cho các lệnh chạy sau.
