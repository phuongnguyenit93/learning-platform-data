# Quản lý thư mục làm việc của script

> **Chương:** Cấu trúc script
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script chạy thành công khi bạn đứng trong thư mục dự án, nhưng thất bại khi gọi từ thư mục nhà, CI hoặc bộ lập lịch. Lệnh `cat data/events.log` bỗng không tìm thấy tệp; `> report.txt` lại ghi kết quả vào một thư mục lạ. Những sự cố như vậy thường bắt nguồn từ việc nhầm **thư mục làm việc hiện tại** (*current working directory*, CWD) với **thư mục chứa script** hoặc **thư mục gốc dự án**.

Trong shell, đường dẫn tương đối không tự động tính theo vị trí file `.sh`. Nó được diễn giải từ **CWD của tiến trình đang sử dụng đường dẫn**. Do đó, một script đáng tin cậy cần xác định rõ chính sách đường dẫn, kiểm tra lỗi của `cd`, giới hạn tác động khi đổi thư mục và xử lý khác biệt giữa POSIX `sh`, Bash, PowerShell và CMD.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt CWD, script directory, project root, data directory và HOME.
2. Giải thích cách đường dẫn tuyệt đối, đường dẫn tương đối, `.` và `..` hoạt động.
3. Sử dụng `pwd`, `pwd -P`, `$PWD`, `cd`, `$OLDPWD` và `CDPATH`.
4. Kiểm tra mã thoát của `cd` và tránh đọc, ghi hoặc xóa tệp ở nhầm thư mục.
5. Dùng subshell `(...)` để chạy công việc trong một thư mục mà không đổi CWD của caller.
6. Hiểu vai trò và giới hạn của `$0`, `dirname`, `${BASH_SOURCE[0]}`, PATH và symlink.
7. Phân biệt việc **thực thi script** với **source script** và hệ quả đối với CWD.
8. Viết script nhận project root tường minh, dùng đường dẫn tuyệt đối cho dữ liệu.
9. Quản lý output, temporary directory và tiến trình con có thể chạy đồng thời.
10. Áp dụng `$PSScriptRoot`, `$PWD`, `Get-Location`, `Set-Location`, `Push-Location` trong PowerShell.
11. Áp dụng `%CD%`, `%~dp0`, `cd /d`, `pushd`/`popd` trong CMD/batch.
12. Chạy thử cùng một script từ nhiều CWD và môi trường CI, cron hoặc Task Scheduler.

## 2. Phân biệt những vị trí cơ bản

Xét cấu trúc thư mục minh họa:

```text
/work/projects/report-app/
├── scripts/
│   └── generate.sh
├── config/
│   └── settings.conf
├── data/
│   └── events.log
└── output/
```

Người dùng đứng tại `/home/mai` rồi gọi:

```sh
sh /work/projects/report-app/scripts/generate.sh
```

Khi script bắt đầu:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Current working directory** | `/home/mai` | Vị trí mặc định để giải quyết đường dẫn tương đối. |
| **Script directory** | `/work/projects/report-app/scripts` | Thư mục chứa file `generate.sh`. |
| **Project root** | `/work/projects/report-app` | Gốc logic của dự án, có `config`, `data`, `output`. |
| **Data directory** | `/work/projects/report-app/data` | Nơi dữ liệu được lưu, không tự là CWD. |
| **HOME** | `/home/mai` | Thư mục nhà của tài khoản; không phải project root theo mặc định. |

Nếu script chạy:

```sh
cat data/events.log
```

nó thường tìm `/home/mai/data/events.log`, **không phải** `/work/projects/report-app/data/events.log`.

**Nguyên tắc:** Vị trí lưu file script không quyết định CWD của tiến trình thực thi file đó.

## 3. CWD thuộc về tiến trình

Khi shell cha chạy một chương trình, tiến trình con thường **kế thừa CWD của shell cha** tại thời điểm tạo tiến trình. Chương trình con có thể tự đổi CWD, nhưng thay đổi này không trực tiếp sửa CWD của cha.

```mermaid
flowchart TD
    A["Shell cha: CWD=/home/mai"] --> B["Khởi chạy report.sh"]
    B --> C["Script con: CWD=/home/mai"]
    C --> D["cd /work/projects/report-app"]
    D --> E["Script con: CWD=/work/projects/report-app"]
    A --> F["Shell cha vẫn ở /home/mai"]
```

Thử:

```sh
printf 'Before: '
pwd

sh -c 'cd / && pwd'

printf 'After: '
pwd
```

Dòng giữa thường in `/`; hai dòng ngoài cùng in CWD của shell gọi. Nếu chúng khác nhau trong một tình huống đặc biệt, hãy xác định bạn đã *source* script hoặc đang chạy trong shell nào.

## 4. Đường dẫn tuyệt đối, tương đối và các thành phần đặc biệt

Trên Unix-like:

- `/work/projects/report-app/data/events.log` là đường dẫn **tuyệt đối**, không dựa vào CWD.
- `data/events.log` là đường dẫn **tương đối**, lấy CWD làm gốc.
- `./data/events.log` cũng là đường dẫn tương đối: `.` nghĩa là thư mục hiện tại.
- `../data/events.log` bắt đầu từ thư mục cha.
- `~/data` trong vị trí cú pháp thích hợp được **shell mở rộng** theo home directory; bản thân API hệ thống tệp không mặc định hiểu ký tự `~` theo cách này.

Ví dụ:

```sh
cd '/work/projects/report-app' || exit 3

cat './data/events.log'
cat '/work/projects/report-app/data/events.log'
```

Nếu tệp tồn tại, cả hai lệnh có thể đọc cùng dữ liệu. Tuy nhiên, dạng đầu phụ thuộc vào việc `cd` trước đó đã thành công.

### Đường dẫn tới chương trình cũng có quy tắc riêng

```sh
./scripts/generate.sh
generate.sh
```

Dạng đầu có dấu `/`, chỉ rõ file tương đối với CWD. Dạng thứ hai thường được shell tìm qua `PATH` và các cơ chế giải quyết tên lệnh khác. Không giả định CWD tự nằm trong `PATH`.

## 5. Quan sát CWD bằng `pwd` và `$PWD`

Trong POSIX `sh` hoặc Bash:

```sh
printf 'Variable PWD: %s\n' "$PWD"

printf 'pwd: '
pwd

printf 'Physical pwd: '
pwd -P
```

`PWD` thường do shell duy trì và biểu thị **đường dẫn logic**. Tùy shell, `pwd` có thể mặc định in đường dẫn logic hoặc hành vi tương đương; `pwd -P` yêu cầu đường dẫn **vật lý** sau khi giải quyết các symlink ở thành phần thư mục.

| Cách viết | Mục đích |
| --- | --- |
| `$PWD` | Đọc biến đường dẫn logic của shell. |
| `pwd -L` | Ưu tiên đường dẫn logic, có thể giữ thành phần symlink. |
| `pwd -P` | Lấy đường dẫn vật lý tới CWD. |
| `$OLDPWD` | Thường ghi nhớ đường dẫn logic trước một lần đổi thư mục. |

Ví dụ symlink:

```text
/home/mai/current -> /work/projects/report-app
```

Sau `cd /home/mai/current`, `pwd -L` có thể hiển thị `/home/mai/current`, còn `pwd -P` có thể hiển thị `/work/projects/report-app`.

**Cần phân biệt:** Resolve symlink trong **đường dẫn thư mục** bằng `pwd -P` không đồng nghĩa resolve symlink của **chính file script**.

## 6. `cd` có thể thất bại: tuyệt đối không chạy tiếp một cách mù quáng

`cd` là shell builtin dùng để đổi CWD:

```sh
cd "$project_root"
```

Nếu `$project_root` không tồn tại, không phải directory hoặc thiếu quyền truy cập, lệnh có thể trả mã khác `0`. Nếu script bỏ qua lỗi, đường dẫn tương đối phía sau sẽ bị diễn giải **ở thư mục cũ**.

Mẫu nguy hiểm:

```sh
cd "$project_root"
printf '%s\n' 'new data' > output/report.txt
```

Mẫu tốt hơn:

```sh
cd "$project_root" || {
    printf 'Cannot enter project root: %s\n' "$project_root" >&2
    exit 3
}

printf '%s\n' 'new data' > output/report.txt
```

Vẫn cần lưu ý `>` có thể **ghi đè tệp tồn tại**; ví dụ chỉ minh họa cách bắt lỗi `cd`. Trong bài thực hành thực tế, ưu tiên đường dẫn thuộc thư mục riêng và xác định rõ có được phép ghi đè hay không.

### Vì sao không chỉ bật `set -e`?

`set -e` có ngoại lệ theo ngữ cảnh `if`, `&&`, `||`, pipeline và function. Đừng để tính an toàn của đường dẫn phụ thuộc hoàn toàn vào một chế độ shell. Với thao tác làm thay đổi nơi đọc/ghi, **`cd "$dir" || exit ...`** biểu đạt rõ ý định hơn.

## 7. Biến `CDPATH` làm `cd` khó dự đoán

`CDPATH` cho phép shell tìm thư mục đích của `cd` theo các thư mục cơ sở ngoài CWD. Ví dụ môi trường tương tác có thể đặt:

```sh
CDPATH='/home/mai/projects:/work/projects'
```

Khi chạy `cd report-app`, shell có thể tìm dự án theo `CDPATH`, và một số shell còn **in ra đường dẫn được chọn**.

Điều này đặc biệt nguy hiểm trong:

```sh
root=$(cd "$relative_dir" && pwd)
```

Nếu `cd` in thêm một dòng do `CDPATH`, biến `root` có thể chứa **hai dòng đường dẫn**, không còn là một giá trị duy nhất.

### Mẫu resolve directory ổn định hơn

```sh
root=$(
    CDPATH= cd -P "$project_dir" &&
    pwd -P
) || {
    printf 'Cannot resolve directory: %s\n' "$project_dir" >&2
    exit 3
}
```

- `CDPATH=` loại ảnh hưởng của cấu hình người dùng cho lần gọi `cd`.
- `cd -P` chọn đường dẫn thư mục vật lý.
- `pwd -P` xuất đường dẫn tuyệt đối.
- `$(...)` chạy trong môi trường subshell, **không làm script chính đổi CWD**.
- `||` kiểm tra thất bại và dừng có chủ đích.

Lưu ý đường dẫn tương đối vẫn được diễn giải từ **CWD đầu vào**. Nếu mục tiêu là độc lập tuyệt đối với CWD, caller cần cung cấp root tuyệt đối hoặc script phải dẫn xuất từ một điểm neo đã quy định.

## 8. `cd -` và `OLDPWD` không thay thế quản lý trạng thái

Trong shell tương tác, `cd -` thường đưa bạn về thư mục trước, dựa trên `OLDPWD`. Nhưng script nhiều nhánh lỗi không nên mặc định “chỉ một lần `cd -` là trở về trạng thái ban đầu”.

```sh
original_dir=$PWD

cd "$project_root" || exit 3
# Xử lý dữ liệu ở đây.

cd "$original_dir" || exit 3
```

Đoạn trên rõ ràng hơn về ý định, nhưng nếu một nhánh lỗi gọi `exit` trước bước khôi phục, việc `cd` lại sẽ không được thực hiện. Khi chỉ muốn đổi thư mục **tạm thời**, **subshell** thường giúp thiết kế đơn giản và ít phụ thuộc trạng thái hơn.

## 9. Subshell `(...)` và nhóm `{ ...; }`

Trong POSIX shell, thay đổi CWD bên trong nhóm dấu ngoặc tròn không lan ra shell ngoài:

```sh
printf 'Before: '
pwd

(
    cd '/work/projects/report-app' || exit 3
    printf 'Inside: '
    pwd
)

printf 'After: '
pwd
```

Ngược lại, nhóm ngoặc nhọn thường chạy trong **shell hiện tại**:

```sh
{
    cd '/work/projects/report-app' || exit 3
    pwd
}
```

Sau nhóm ngoặc nhọn, CWD có thể đã đổi.

| Kỹ thuật | Sau khi nhóm hoàn tất | Phù hợp khi |
| --- | --- | --- |
| `( cd "$dir" && command )` | CWD ngoài nhóm **không đổi**. | Chạy một tác vụ tạm ở thư mục khác. |
| `{ cd "$dir" && command; }` | CWD hiện tại **có thể thay đổi**. | Cố ý đổi trạng thái của shell hiện tại. |
| `cd "$dir"; command` | CWD tiếp tục ở thư mục mới. | Script có một root cố định từ đầu. |

Nếu cần thu mã thoát của nhóm:

```sh
(
    cd "$project_root" || exit 3
    sh './scripts/check.sh'
)
code=$?

printf 'Status=%s\n' "$code"
```

Biến `code` được chụp **ngay sau subshell**, trước những lệnh khác có thể thay đổi `$?`.

## 10. Chọn một hợp đồng làm việc cho script

Không phải script nào cũng nên tự chuyển đến thư mục chứa chính nó. Có bốn chiến lược hợp lý:

| Chiến lược | Cách hoạt động | Tình huống phù hợp |
| --- | --- | --- |
| **Giữ CWD của caller** | Input path tương đối tính từ nơi người dùng đang đứng. | CLI xử lý file bất kỳ, lệnh format hoặc kiểm tra. |
| **Dùng script directory** | Tài nguyên được đặt cạnh file script. | Script đóng gói cùng template/config riêng. |
| **Dùng project root tường minh** | Nhận `--project-dir` hoặc tham số root và dẫn xuất mọi path từ đó. | CI, job hàng đêm, nhiều repository. |
| **Dùng workspace tạm** | Tạo thư mục riêng mỗi lần chạy, xử lý rồi xuất kết quả. | Công việc trung gian hoặc nhiều lần chạy song song. |

**Quy tắc thiết kế:** Người dùng cần biết đường dẫn tương đối nào tính theo CWD caller, đường dẫn nào tính theo script directory và đường dẫn nào tính theo project root. Đừng để code quyết định điều đó bằng sự tình cờ.

### Hợp đồng tường minh hơn

Thay vì:

```sh
sh build.sh
```

rồi hi vọng nó biết project root, có thể dùng:

```sh
sh build.sh '/work/projects/report-app'
```

Khi đó script kiểm tra root rồi tính các path nội bộ một cách nhất quán, bất kể file `build.sh` nằm ở đâu.

## 11. `$0` không phải luôn là đường dẫn vật lý của file script

Trong script POSIX được thực thi, `$0` thường là tên hoặc đường dẫn dùng để gọi file. Ví dụ:

```sh
#!/bin/sh
printf 'argv0=<%s>\n' "$0"
```

Khi chạy:

```sh
sh /work/projects/report-app/scripts/run.sh
```

`$0` thường chứa `/work/projects/report-app/scripts/run.sh`. Nhưng nếu script được gọi qua `PATH`, wrapper hoặc symlink, giá trị có thể là tên trần, đường dẫn tương đối hoặc tên link.

Đoạn ngắn sau có hạn chế:

```sh
script_dir=$(dirname "$0")
```

`dirname` chỉ xử lý **chuỗi** `$0`; nó không bảo đảm:

- Chuyển đường dẫn tương đối thành tuyệt đối.
- Tìm file khi `$0` chỉ là tên chương trình.
- Resolve symlink của file script.
- Giữ ý nghĩa nếu script đã đổi CWD trước khi tính.

**Nguyên tắc:** Nếu cần tìm tài nguyên bên cạnh script, hãy xác định đường dẫn lúc script vừa bắt đầu và công bố cách xử lý các tình huống qua `PATH` hoặc symlink.

## 12. Ví dụ POSIX: lấy thư mục của đường dẫn gọi script

Mẫu dưới đây **chỉ chấp nhận `$0` có dấu `/`**. Nó không đoán rằng tên trần nằm tại CWD:

```sh
#!/bin/sh

case $0 in
    *'/'*)
        parent=${0%/*}
        ;;
    *)
        printf 'Cannot determine script directory from %s\n' "$0" >&2
        exit 2
        ;;
esac

# Nếu script ở trực tiếp dưới /, kết quả cắt có thể rỗng.
[ -n "$parent" ] || parent='/'

# Tránh trường hợp thư mục tương đối bắt đầu bằng dấu '-'.
case $parent in
    /*|./*|../*)
        ;;
    *)
        parent="./$parent"
        ;;
esac

script_dir=$(
    CDPATH= cd -P "$parent" &&
    pwd -P
) || {
    printf 'Cannot resolve script parent directory\n' >&2
    exit 3
}

printf 'Script directory: %s\n' "$script_dir"
```

Cách hoạt động:

1. Dùng pattern `*'/'*` để kiểm tra có dấu slash.
2. `${0%/*}` lấy phần trước dấu slash cuối.
3. Xử lý trường hợp script ở thư mục gốc `/`.
4. Với thư mục tương đối, có thể thêm tiền tố `./` để tránh tên bắt đầu bằng `-` bị hiểu thành tùy chọn.
5. `CDPATH=` ngăn cơ chế tìm thư mục từ cấu hình bên ngoài.
6. `cd -P` và `pwd -P` lấy đường dẫn vật lý.
7. Command substitution giữ CWD của script bên ngoài không đổi.
8. Nếu không resolve được, script kết thúc thay vì đoán sai.

**Giới hạn quan trọng:** Nếu file được gọi là **symlink tới script ở nơi khác**, mẫu trả thư mục **chứa symlink**, không phải thư mục file đích. Nếu `$0` không chứa slash, mẫu báo lỗi có chủ đích. Các trường hợp ấy cần chính sách triển khai riêng.

## 13. Bash: `${BASH_SOURCE[0]}` và script directory

Bash có mảng đặc biệt `BASH_SOURCE`. Trong nhiều trường hợp:

```bash
#!/usr/bin/env bash

printf 'BASH_SOURCE[0]=<%s>\n' "${BASH_SOURCE[0]}"
printf 'argv0=<%s>\n' "$0"
```

`${BASH_SOURCE[0]}` hữu ích để nhận diện file Bash đang được thực thi hoặc **source**. Nó phù hợp hơn `$0` khi file đang được source từ một script khác, vì `$0` lúc đó thường vẫn là tên của chương trình gọi.

Mẫu lấy thư mục trong Bash khi đường dẫn source có thể được giải quyết từ CWD hiện tại:

```bash
script_dir=$(
    CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || {
    printf 'Cannot resolve Bash script directory\n' >&2
    exit 3
}
```

**Không hiểu lầm:** Các tùy chọn `--` của tiện ích và `${BASH_SOURCE[0]}` không phải cú pháp POSIX `sh` hoàn toàn portable. Mẫu cũng **không tự resolve symlink file**, và nếu `BASH_SOURCE[0]` là tên trần được tìm qua PATH, `dirname` có thể cho `.` mà không phải thư mục thực sự chứa file.

### Khi script được gọi qua PATH

Một script gọi bằng tên trần:

```sh
run-report
```

có thể được tìm qua PATH. Đừng đoán vị trí của nó bằng `pwd`. `command -v` cho biết shell giải quyết tên lệnh ra sao nhưng không phải API bảo đảm tìm đường dẫn file vật lý trong mọi trường hợp alias/function/wrapper. Nếu cần vận hành dựa vào vị trí cài đặt, ưu tiên một **install root** hoặc **project root tường minh**.

## 14. Symlink của thư mục khác symlink của file script

Giả sử:

```text
/home/mai/current-project -> /work/projects/report-app

/work/current/run.sh -> /work/releases/v2/scripts/run.sh
```

- `cd /home/mai/current-project && pwd -P` thường cho đường dẫn vật lý `/work/projects/report-app`.
- Nhưng `cd /work/current && pwd -P` **không tự resolve symlink của file** `run.sh` sang `/work/releases/v2/scripts/run.sh`.

Nếu tài nguyên cần tìm **bên cạnh file đích**, còn phải xác định đường dẫn file thực sự. Trên một số hệ có `readlink -f`, nhưng `readlink -f` **không phải tiện ích/tùy chọn bắt buộc của POSIX** và mức hỗ trợ khác giữa Linux, macOS, BSD.

**Lựa chọn thiết kế:** Công bố rõ bạn muốn file config nằm cạnh **symlink được chạy**, cạnh **script đích**, hay dưới một **project root** được truyền. Dùng một root cấu hình rõ ràng thường dễ bảo trì hơn việc viết một bộ resolve symlink phức tạp chỉ bằng shell.

## 15. Thực thi khác với source script

Hai câu lệnh có ý nghĩa khác:

```sh
sh './setup.sh'
. './setup.sh'
```

Dạng đầu tạo một shell con để thực thi file. Dạng dấu chấm `.` là **source** theo cú pháp POSIX, chạy nội dung trong shell hiện tại.

Bash còn hỗ trợ:

```bash
source './setup.sh'
```

nhưng `source` không phải tên builtin bảo đảm có ở mọi POSIX `sh`.

Giả sử nội dung file `setup.sh`:

```sh
cd '/work/projects/report-app'
```

Nếu người dùng chạy `. ./setup.sh` tại prompt, CWD **của shell họ đang dùng** sẽ đổi. Nếu file đó chứa `exit`, nó có thể kết thúc phiên tương tác, tùy ngữ cảnh.

**Với file được thiết kế để source:**

- Tránh tự động đổi CWD nếu đó không phải hợp đồng đã công bố.
- Dùng function hoặc subshell để cô lập tác vụ theo thư mục.
- Không dùng `exit` như cách báo lỗi thông thường ở nơi nó có thể kết thúc shell caller; cân nhắc `return` đúng ngữ cảnh.
- Trong Bash, `${BASH_SOURCE[0]}` có thể hữu ích hơn `$0`, nhưng vẫn phải xét path tương đối và symlink.

## 16. Function chạy lệnh tại một thư mục mà không đổi caller

Một function POSIX có thể dùng thân subshell:

```sh
run_in_dir() (
    target=$1
    shift

    CDPATH= cd -P "$target" || {
        printf 'Cannot enter: %s\n' "$target" >&2
        exit 3
    }

    "$@"
)
```

Gọi:

```sh
run_in_dir '/work/projects/report-app' \
    sh './scripts/check.sh'
```

Hàm thay đổi CWD **chỉ bên trong subshell**. `"$@"` giữ nguyên các đối số lệnh, kể cả khoảng trắng. Sau khi hoàn tất, shell ngoài vẫn ở CWD trước đó.

Mẫu cần kiểm tra thêm khi dùng trong thư viện: phải có ít nhất một đối số directory và ít nhất một lệnh sau `shift`; nếu không `"$@"` có thể rỗng. Không dùng `eval "$*"` để chạy chuỗi do người dùng ghép, vì điều đó đánh giá lại dữ liệu thành cú pháp shell.

## 17. Ưu tiên đường dẫn rõ ràng thay cho đổi CWD toàn script

Nhiều tác vụ có thể xử lý mà không cần `cd`:

```sh
project_root='/work/projects/report-app'

config="$project_root/config/settings.conf"
input="$project_root/data/events.log"
output="$project_root/output/report.txt"

# Chỉ đọc các tệp; giả định chúng tồn tại.
cat "$config"
cat "$input"
```

Ưu điểm:

- Không phụ thuộc nơi user gọi script.
- Không cần nhớ khôi phục CWD.
- Log nêu rõ đường dẫn dữ liệu.
- Có thể kiểm thử dễ hơn trong cron hoặc CI.
- Ít nguy cơ ghi vào file `report.txt` của một thư mục lạ.

Nếu một công cụ build chỉ hỗ trợ làm việc theo CWD, giới hạn việc đổi thư mục vào một nhóm:

```sh
(
    cd "$project_root" || exit 3
    ./tools/build-project
)
status=$?

printf 'Build status: %s\n' "$status"
```

Những đường dẫn và tên chương trình trên là **minh họa**, không mặc định tồn tại trên máy của bạn.

## 18. Đường dẫn có dấu cách, wildcard và tên bắt đầu bằng dấu `-`

Một đường dẫn là **dữ liệu**, không phải shell code. Luôn quote biến chứa đường dẫn:

```sh
project_root='/work/projects/report app'

CDPATH= cd "$project_root"
```

Mẫu không nên dùng:

```sh
# Sai nếu root có dấu cách, glob hoặc ký tự đặc biệt:
# cd $project_root
```

Khi tên bắt đầu bằng `-`, chương trình có thể hiểu nó là tùy chọn. Nếu tiện ích hỗ trợ `--`, truyền `--` trước tên file; với một số tình huống POSIX thuần, đường dẫn rõ ràng dạng `./-filename` cũng giúp phân biệt với tùy chọn.

### Không dùng text splitting cho danh sách file bất kỳ

Tên file Unix có thể chứa dấu cách, tab và newline. Tránh:

```sh
# Không dùng cho tên tệp tùy ý:
# for file in $(find . -type f); do ...; done
```

Nếu dùng Bash, có thể duyệt glob và lưu từng đường dẫn thành phần tử riêng:

```bash
files=()

for file in "./data/"*.log; do
    [ -e "$file" ] || continue
    files+=("$file")
done

printf 'Count=%s\n' "${#files[@]}"
```

Ở đây glob `*.log` được cố ý giữ ngoài nháy để mở rộng file, còn giá trị kết quả được quote lúc dùng. Với broken symlink và các trường hợp biên khác, cần chính sách bổ sung.

## 19. CWD và thao tác đầu ra có nguy cơ ghi đè

Một dòng:

```sh
printf '%s\n' 'Done' > report.txt
```

ghi `report.txt` theo **CWD**, không theo script directory. `>` còn có thể **cắt ngắn tệp đã tồn tại**.

Thiết kế rõ hơn:

```sh
output_dir='/work/projects/report-app/output'

if [ ! -d "$output_dir" ]; then
    printf 'Missing output directory: %s\n' "$output_dir" >&2
    exit 3
fi

printf '%s\n' 'Done' > "$output_dir/report.txt"
```

Bản thân việc dùng đường dẫn tuyệt đối chưa đủ để chống ghi đè: phải xác định **có được phép thay file đích hay không**, quyền của thư mục, symlink và khả năng nhiều lần chạy cùng lúc.

**Đặc biệt tránh** các thao tác `rm`, `mv`, `cp` với path tương đối khi CWD không được kiểm soát. Dù bạn kiểm tra đường dẫn trước đó, một directory/symlink có thể bị thay đổi sau phép kiểm tra nếu có tiến trình khác được phép can thiệp.

## 20. Thư mục tạm: tạo riêng cho mỗi lần chạy

Với file trung gian, nên có workspace riêng để tránh nhiều job ghi đè nhau. Trên nhiều Unix-like có tiện ích `mktemp`:

```sh
#!/bin/sh

tmp_root=${TMPDIR:-/tmp}
tmp_dir=$(mktemp -d "$tmp_root/script-work.XXXXXXXX") || {
    printf 'Cannot create temporary directory\n' >&2
    exit 3
}

printf 'Temporary directory: %s\n' "$tmp_dir"
printf '%s\n' 'demo' > "$tmp_dir/example.txt"

# Chủ động giữ lại để kiểm tra; không tự xóa dữ liệu.
```

`mktemp -d TEMPLATE` phổ biến ở GNU/BSD nhưng **không phải giao diện POSIX được bảo đảm đồng nhất**. Khi hỗ trợ môi trường tối giản, cần kiểm tra tiện ích sẵn có.

### Vì sao không chọn một tên cố định dưới `/tmp`?

Hai lần chạy script có thể đụng nhau; thư mục cố định cũng có thể bị người khác tạo trước hoặc bị thay bằng symlink. Một workspace riêng, được tạo bằng API an toàn, giảm những rủi ro đó.

Khi thiết kế cleanup tự động:

- Chỉ xóa đúng thư mục do **lần chạy hiện tại** tạo.
- Xác minh biến đích không rỗng, không là `/` và nằm trong phạm vi mong muốn.
- Giữ lại log/artifact khi tác vụ thất bại nếu điều đó có ích.
- Bảo toàn exit status của công việc chính; cleanup không được biến lỗi thành thành công.
- Không dùng lệnh xóa đệ quy với đường dẫn chưa được xác thực.

## 21. Symlink, `..` và kiểm tra phạm vi project root

Giả sử một ứng dụng chỉ cho phép thao tác dưới `/work/app`. Một kiểm tra chuỗi kiểu “đường dẫn bắt đầu bằng `/work/app`” là **không đủ**:

```text
/work/app/data/file.txt
/work/application/other.txt
```

Cả hai chuỗi đều bắt đầu bằng `/work/app`, nhưng đường dẫn thứ hai nằm ở **dự án khác**.

Còn các rủi ro khác:

- Thành phần `..` có thể dẫn ra ngoài root dự kiến.
- Symlink bên trong root có thể trỏ tới nơi khác.
- File hoặc symlink có thể đổi sau bước kiểm tra và trước bước mở.
- Thư mục cùng tên được tạo lại trong lúc job chạy có thể đổi đối tượng thật.

Đối với **thư mục đã tồn tại**, có thể lấy đường dẫn vật lý:

```sh
trusted_root='/work/projects/report-app'
candidate='/work/projects/report-app/data'

root_phys=$(CDPATH= cd -P "$trusted_root" && pwd -P) || exit 3
candidate_phys=$(CDPATH= cd -P "$candidate" && pwd -P) || exit 3
```

Việc so sánh phạm vi sau đó phải dùng **ranh giới thành phần đường dẫn**, không chỉ so chuỗi tiền tố. Nhưng ngay cả cách so sánh sau khi resolve cũng **không ngăn race condition** giữa kiểm tra và sử dụng.

**Nếu thư mục do nguồn không tin cậy kiểm soát**, một script thuần shell không đủ để chứng minh an toàn tuyệt đối. Đối với tác vụ có quyền cao hoặc dữ liệu quan trọng, dùng API filesystem theo file descriptor, quyền và chính sách sandbox phù hợp.

## 22. PowerShell: `$PWD` và `Get-Location`

PowerShell có cơ chế quản lý **location**:

```powershell
Get-Location
$PWD
```

Khác POSIX `$PWD` thường là chuỗi, `$PWD` trong PowerShell là **đối tượng `PathInfo`**. Nếu cần chuỗi đường dẫn:

```powershell
$current = (Get-Location).Path
Write-Output "Current location: $current"
```

Đổi vị trí:

```powershell
Set-Location -LiteralPath 'C:\Work\Report App'
Get-Location
```

PowerShell có provider ngoài hệ thống file như Registry trên Windows. Vì thế location có thể là đường dẫn provider, **không phải filesystem CWD hợp lệ cho một native executable**. Khi gọi chương trình native, nên bảo đảm location thuộc filesystem và xác định rõ working directory.

### `-LiteralPath` khác `-Path`

Một đường dẫn chứa `[` hoặc `]` có thể bị `-Path` diễn giải theo wildcard pattern. Nếu mục tiêu là một đường dẫn đúng nguyên văn:

```powershell
Set-Location -LiteralPath 'C:\Work\[Archive] Project'
```

Ở đây dấu nháy bảo vệ chuỗi ở lớp ngôn ngữ PowerShell, còn `-LiteralPath` giúp tránh wildcard matching ở lớp cmdlet.

## 23. PowerShell: `$PSScriptRoot` và `$PSCommandPath`

Trong một file `.ps1`, các biến tự động thường dùng:

| Biến | Vai trò |
| --- | --- |
| `$PWD` | Location hiện tại của phiên PowerShell. |
| `$PSScriptRoot` | Thư mục chứa script theo ngữ cảnh đang chạy. |
| `$PSCommandPath` | Đường dẫn file script đang chạy theo ngữ cảnh. |
| `$HOME` | Home directory, không phải script directory. |

Ví dụ:

```powershell
Write-Output "CWD: $((Get-Location).Path)"
Write-Output "Script root: $PSScriptRoot"
Write-Output "Script path: $PSCommandPath"

$config = Join-Path -Path $PSScriptRoot -ChildPath 'config\settings.json'
Write-Output "Config path: $config"
```

`$PSScriptRoot` thích hợp khi tài nguyên được đặt **cạnh `.ps1`**. Nhưng nếu script nằm trong thư mục `scripts` của dự án, `$PSScriptRoot` chưa phải project root: cần dẫn xuất thư mục cha hoặc nhận root tường minh.

Trên PowerShell đa nền tảng, dùng `Join-Path` để ghép các thành phần đường dẫn thay vì tự thêm dấu `\` hoặc `/` theo giả định nền tảng.

## 24. PowerShell: `Push-Location`, `Pop-Location` và `try/finally`

PowerShell có ngăn xếp location. Nếu cần đổi thư mục tạm:

```powershell
$root = 'C:\Work\Report App'

Push-Location -LiteralPath $root -ErrorAction Stop

try {
    Write-Output "Inside: $((Get-Location).Path)"
    # Làm việc trong project root.
}
finally {
    Pop-Location
}
```

`finally` giúp khôi phục location khi có **terminating error** trong phần công việc. Lưu ý `Push-Location` nằm **trước** `try`; nếu push thất bại, không gọi pop vô điều kiện khi chưa có vị trí nào được đưa vào stack.

Có thể kiểm tra sớm:

```powershell
if (-not (Test-Path -LiteralPath $root -PathType Container)) {
    throw "Missing project directory: $root"
}
```

Tuy nhiên, kiểm tra tồn tại không ngăn directory bị thay đổi sau đó, nên thao tác push thật vẫn phải xử lý lỗi.

### Chạy native command và đọc mã thoát

```powershell
Push-Location -LiteralPath $root -ErrorAction Stop

try {
    & .\tools\build.exe
    $exitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

if ($exitCode -ne 0) {
    throw "Native build failed: $exitCode"
}
```

Ví dụ giả định executable có tồn tại. `$LASTEXITCODE` dùng để đọc mã số từ chương trình **native**, không phải mã kết thúc của mọi cmdlet. Khi gọi một tiến trình mới bằng `Start-Process`, có thể chỉ định `-WorkingDirectory` và thu `ExitCode` từ process object theo cách phù hợp với phiên bản.

## 25. CMD: `%CD%` và `cd /d`

Trong CMD trên Windows:

```bat
@echo off
echo CWD: %CD%
```

`%CD%` là cách thường dùng để mở rộng CWD. `cd` không đối số cũng in vị trí hiện tại.

Để đổi cả **ổ đĩa** và **thư mục**:

```cmd
cd /d "D:\Work\Report App"
```

Cờ `/d` quan trọng vì CMD có khái niệm current directory riêng theo drive. Không phải mọi trường hợp `cd D:\Work` khi đang ở drive `C:` đều đổi **drive đang hoạt động** như người dùng tưởng.

### Kiểm tra thất bại

```bat
@echo off
setlocal EnableExtensions

cd /d "D:\Work\Report App"
if errorlevel 1 (
    echo Cannot enter directory. 1>&2
    endlocal & exit /b 3
)

echo Now in: %CD%
endlocal & exit /b 0
```

Tài liệu **mã thoát** quan trọng ở đây: `if errorlevel 1` nghĩa là status **lớn hơn hoặc bằng 1**, không phải so sánh bằng đúng 1. Đừng đặt `setlocal` giữa một lệnh quan trọng và bước kiểm tra mã của lệnh đó, vì `setlocal` có thể thay đổi `ERRORLEVEL`.

## 26. CMD: `%~dp0` không phải `%CD%`

Trong một batch file:

```bat
@echo off
echo Caller CWD: %CD%
echo Batch directory: %~dp0
```

`%~dp0` là cú pháp lấy **drive và path** từ tham số batch `%0`, thường biểu diễn thư mục của chính file `.bat`/`.cmd` với dấu `\` ở cuối.

Nó **không** tự đổi CWD. Muốn chuyển tới thư mục file batch:

```bat
@echo off
setlocal EnableExtensions

cd /d "%~dp0"
if errorlevel 1 (
    echo Cannot enter batch directory. 1>&2
    endlocal & exit /b 3
)

echo Working at: %CD%
endlocal & exit /b 0
```

Nếu file batch nằm dưới `scripts`, còn project root nằm ở thư mục cha, cần tính parent có chủ đích và kiểm tra chứ không mặc định `%~dp0` là root.

### UNC path và `pushd`

CMD có giới hạn khi làm việc với UNC path dạng:

```text
\\server\share\project
```

Với command extensions, `pushd` có thể ánh xạ UNC path thành một drive letter tạm để làm CWD, còn `popd` khôi phục trạng thái:

```bat
@echo off
setlocal EnableExtensions

pushd "\\server\share\project"
if errorlevel 1 (
    echo Cannot enter network folder. 1>&2
    endlocal & exit /b 3
)

echo CWD: %CD%

popd
endlocal & exit /b 0
```

Đây là ví dụ cú pháp; không giả định network share có thật. Khi chạy trên production, cần kiểm tra mã lỗi công việc chính **trước `popd`**, vì logging và thao tác khôi phục cũng có thể ảnh hưởng trạng thái.

## 27. CI, cron, systemd, Task Scheduler và container

CWD khi chạy tự động thường khác phiên terminal tương tác:

| Môi trường | Điểm cần kiểm soát | Cách làm ổn định |
| --- | --- | --- |
| **cron** | CWD và môi trường tối giản, không nhất thiết là project root. | Dùng root tuyệt đối hoặc `cd` tường minh có kiểm tra. |
| **systemd** | Có thể cấu hình `WorkingDirectory` trong unit. | Chỉ định working directory hoặc path tuyệt đối. |
| **CI/CD** | Runner checkout repository vào workspace; step có thể chọn working directory. | Sử dụng workspace variable/working-directory được công bố. |
| **Task Scheduler** | Trường **Start in** có thể trống hoặc không phải script directory. | Cấu hình Start in hoặc dùng `%~dp0`/root tường minh. |
| **Docker** | `WORKDIR` trong image hoặc tùy chọn khi chạy container. | Không suy đường dẫn mount từ CWD máy host. |
| **IDE** | Run/debug configuration có thể chọn CWD riêng. | Kiểm tra cấu hình thực tế, thử ngoài IDE. |

Ví dụ cho cron theo cách rõ ràng:

```sh
cd '/work/projects/report-app' &&
    /bin/sh './scripts/nightly.sh'
```

Một systemd service có thể dùng:

```ini
[Service]
WorkingDirectory=/work/projects/report-app
ExecStart=/bin/sh /work/projects/report-app/scripts/nightly.sh
```

Đây chỉ là phần minh họa unit; cấu hình hoàn chỉnh cần xác định user, quyền, environment, kiểu service và policy tương ứng.

**Ghi nhớ:** Cấu hình working directory bên ngoài có thể giúp script, nhưng code vẫn nên **tự kiểm tra điều kiện** nếu dựa vào CWD để thao tác với dữ liệu quan trọng.

## 28. Ví dụ script POSIX độc lập với CWD caller

Bài toán: script nhận **một project root** rồi đọc tệp cố định `logs/events.log` để đếm số dòng chứa chữ `ERROR`. Script không ghi đè, sửa hoặc xóa dữ liệu.

Hợp đồng exit code:

| Mã | Ý nghĩa |
| --- | --- |
| `0` | Đọc và đếm thành công, kể cả kết quả bằng `0`. |
| `2` | Sai số tham số. |
| `3` | Không vào được root, không tìm thấy hoặc không đọc được log. |
| `4` | Lỗi xử lý văn bản. |

Lưu thành `count-errors.sh`:

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: sh %s PROJECT_ROOT\n' "$0" >&2
    exit 2
fi

root_input=$1

root=$(
    CDPATH= cd -P "$root_input" &&
    pwd -P
) || {
    printf 'Cannot access project directory: %s\n' "$root_input" >&2
    exit 3
}

log_file="$root/logs/events.log"

if [ ! -f "$log_file" ] || [ ! -r "$log_file" ]; then
    printf 'Cannot read log file: %s\n' "$log_file" >&2
    exit 3
fi

if count=$(awk '
    index($0, "ERROR") > 0 { n++ }
    END { print n + 0 }
' "$log_file"); then
    printf 'Error lines: %s\n' "$count"
    exit 0
else
    printf 'Failed to process: %s\n' "$log_file" >&2
    exit 4
fi
```

### Vì sao mẫu này đáng tin cậy hơn script phụ thuộc CWD?

1. **Root là tham số rõ ràng**, không tự đoán từ vị trí file `.sh`.
2. `CDPATH= cd -P ... && pwd -P` lấy root tuyệt đối mà không đổi CWD của script chính.
3. File log được dẫn xuất từ root; không cần `cd` trước khi đọc.
4. Mọi biến đường dẫn đều được quote.
5. `awk` trả một số đếm; script kiểm tra **exit status** của phép xử lý.
6. stdout chỉ chứa kết quả, stderr chứa chẩn đoán.
7. Script không có thao tác xóa hoặc ghi đè file.
8. Khi không có chữ `ERROR`, kết quả `0` vẫn là **thành công** theo hợp đồng.

Với đường dẫn do nguồn không tin cậy cung cấp hoặc một cây thư mục có symlink có thể bị thay đổi, ví dụ không thay thế cơ chế sandbox/quyền file an toàn ở mức hệ điều hành.

## 29. Thực hành: kiểm tra script từ nhiều thư mục

Tạo một thư mục thử nghiệm mới với dữ liệu không nhạy cảm:

```sh
lab='./working-dir-lab'

if ! mkdir "$lab"; then
    printf 'Cannot create fresh lab directory\n' >&2
    exit 1
fi

mkdir "$lab/logs" || exit 1

cat > "$lab/logs/events.log" <<'EOF'
INFO startup
ERROR database timeout
WARN retry
ERROR connection refused
EOF
```

Mẫu dừng nếu `working-dir-lab` đã tồn tại, tránh vô tình ghi vào một workspace cũ. Giả sử `count-errors.sh` đang nằm trong một thư mục do bạn kiểm soát:

```sh
sh './count-errors.sh' './working-dir-lab'
```

Kết quả:

```text
Error lines: 2
```

Sau đó thử lại từ **một CWD khác**, đồng thời truyền hai đường dẫn tuyệt đối thích hợp:

```sh
sh '/absolute/path/to/count-errors.sh' '/absolute/path/to/working-dir-lab'
```

Kết quả vẫn phải là `Error lines: 2`.

Nếu bạn truyền root **tương đối** từ CWD khác, nó đương nhiên có thể trỏ tới thư mục khác. Đó không phải lỗi của mẫu: hợp đồng ở đây là **root được giải quyết tại thời điểm gọi**. Khi muốn độc lập với CWD caller, hãy cung cấp **root tuyệt đối**.

### Trường hợp biên nên thử

- Project root chứa dấu cách.
- Log không tồn tại.
- Log rỗng hoặc không có `ERROR`.
- Project root là symlink tới thư mục thật.
- Quyền đọc không đủ.
- Script chạy trong cron/CI với workspace khác.
- Một tiện ích xử lý lỗi và trả status khác `0`.

## 30. Bảng lỗi phổ biến và cách sửa

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Script chạy đúng trong repo nhưng lỗi từ HOME. | Path tương đối đang tính từ CWD caller. | Root tường minh hoặc script-dir theo chính sách. |
| `dirname "$0"` in `.` dù script cài trong PATH. | `$0` chỉ là tên chương trình. | Không tự suy vị trí; truyền root hoặc resolve có kiểm chứng. |
| `cd` báo lỗi nhưng script vẫn ghi tệp. | Không kiểm tra status của `cd`. | `cd "$dir" || exit ...`. |
| `root=$(cd "$dir" && pwd)` có nhiều dòng. | CDPATH làm `cd` in đường dẫn. | Dùng `CDPATH= cd -P` và `pwd -P`. |
| File được source làm terminal đổi thư mục. | `cd` chạy trong shell caller. | Tránh đổi CWD hoặc dùng subshell. |
| `pwd` khác `pwd -P`. | Đường dẫn logic/physical khác nhau do symlink. | Chọn loại path phù hợp. |
| Cấu hình cạnh symlink không được tìm thấy. | Nhầm thư mục symlink với file đích. | Công bố chính sách tài nguyên và root. |
| PowerShell hiểu `[` trong tên path theo wildcard. | Dùng `-Path` thay vì `-LiteralPath`. | Chọn `-LiteralPath`. |
| `$PSScriptRoot` rỗng ở prompt. | Không ở trong ngữ cảnh file `.ps1`. | Dùng trong script hoặc nhận root riêng. |
| Batch không đổi từ ổ C sang D. | CMD `cd` thiếu `/d`. | `cd /d "D:\..."`. |
| CMD không vào UNC path. | UNC không phải CWD thông thường của CMD. | `pushd`/`popd` khi hỗ trợ. |
| Cron/CI tạo output ở nơi bất ngờ. | CWD khởi chạy khác với terminal. | Đường dẫn output tuyệt đối, kiểm tra root. |
| Script xóa sai thư mục. | Biến path không rõ ràng, CWD sai hoặc symlink đổi. | Không xóa khi path chưa xác thực; sandbox quyền phù hợp. |

## 31. Bài tập tự kiểm tra

### Bài 1 — Xác định CWD

Bạn đang đứng ở `/home/mai` và chạy `/srv/app/scripts/run.sh`. Trong script có `cat config/app.conf`.

**Đáp án:** Nếu không `cd`, lệnh thường đọc `/home/mai/config/app.conf`, không tự đọc file cạnh script.

### Bài 2 — Script con và shell cha

Một script con chạy `cd /tmp` rồi thoát. CWD của terminal cha có đổi thành `/tmp` không?

**Đáp án:** Không, bởi CWD là trạng thái riêng của tiến trình. **Source** file thì có thể khác.

### Bài 3 — `pwd -L` và `pwd -P`

Vì sao hai lệnh có thể in path khác nhau?

**Đáp án:** `-L` thường dùng đường dẫn logic và có thể giữ symlink; `-P` in đường dẫn vật lý đã resolve các thành phần thư mục.

### Bài 4 — Sửa lỗi `cd`

```sh
cd "$root"
cat data/events.log
```

Viết lại để không đọc nhầm khi `cd` thất bại.

**Đáp án:**

```sh
cd "$root" || exit 3
cat data/events.log
```

### Bài 5 — Subshell

Cách nào giữ CWD của shell bên ngoài?

```sh
( cd /tmp && pwd )
{ cd /tmp && pwd; }
```

**Đáp án:** Dạng ngoặc tròn tạo subshell. Nhóm ngoặc nhọn thông thường đổi CWD shell hiện tại.

### Bài 6 — CDPATH

Vì sao `root=$(cd "$dir" && pwd)` có thể không chỉ chứa một đường dẫn?

**Đáp án:** Khi CDPATH tùy biến, `cd` có thể in đường dẫn đã tìm. Dùng `CDPATH= cd -P "$dir"` rồi `pwd -P` trong command substitution.

### Bài 7 — Script được gọi qua PATH

Có thể đảm bảo `dirname "$0"` tìm được đúng script directory không?

**Đáp án:** Không. `$0` có thể chỉ là tên trần, đường dẫn tương đối hoặc symlink. Phải có hợp đồng rõ hoặc resolve thích hợp.

### Bài 8 — Bash source

Khi source một file Bash, cú pháp nào thường giúp biết file hiện tại hơn `$0`?

**Đáp án:** `${BASH_SOURCE[0]}`; nhưng vẫn cần kiểm tra PATH/symlink/path tương đối.

### Bài 9 — PowerShell

Phân biệt `$PWD` và `$PSScriptRoot`.

**Đáp án:** `$PWD` là location hiện tại; `$PSScriptRoot` là thư mục chứa script theo ngữ cảnh. Chúng không nhất thiết bằng nhau.

### Bài 10 — PowerShell literal path

Vì sao dùng `Set-Location -LiteralPath 'C:\Data\[Test]'` thay cho `-Path`?

**Đáp án:** `-LiteralPath` tránh việc dấu `[`/`]` bị diễn giải theo wildcard của cmdlet.

### Bài 11 — CMD drive

Khi ở ổ `C:`, muốn chuyển tới `D:\Work\App` cần viết gì?

**Đáp án:**

```cmd
cd /d "D:\Work\App"
```

### Bài 12 — Batch directory

`%~dp0` là gì? Nó có tự chuyển CWD tới đó không?

**Đáp án:** Nó thường cho drive/path của file `.bat` hoặc `.cmd` đang chạy. Nó không tự thực hiện `cd`.

### Bài 13 — Cron và CI

Vì sao `./data/input.csv` chạy được ở terminal nhưng lỗi trong cron?

**Đáp án:** CWD ban đầu có thể khác. Chỉ định working directory hoặc root tuyệt đối, đồng thời kiểm tra lỗi.

### Bài 14 — Workspace tạm

Vì sao dùng cố định `/tmp/my-job` có thể gặp rủi ro?

**Đáp án:** Nhiều lần chạy có thể đụng dữ liệu hoặc thư mục bị can thiệp. Tạo workspace riêng từng lần chạy.

### Bài 15 — Có cần `cd` không?

Một script nhận `/srv/app` và đọc `/srv/app/logs/events.log` bằng đường dẫn tuyệt đối. Có bắt buộc `cd /srv/app`?

**Đáp án:** Không. Nếu tất cả file được truy cập theo path rõ ràng, việc đổi CWD là không cần thiết.

### Bài 16 — Symlink

`pwd -P` sau khi `cd` tới thư mục chứa symlink của file script có tự tìm thư mục file đích?

**Đáp án:** Không. Nó resolve đường dẫn thư mục hiện tại, không phải symlink của file script.

## 32. Checklist trước khi triển khai

- [ ] Có hợp đồng rõ ràng về CWD của caller, script directory và project root?
- [ ] Root của tác vụ có được truyền/cấu hình rõ thay vì suy đoán?
- [ ] Các lần `cd` quan trọng đều được kiểm tra status?
- [ ] Đã xét tác động của `CDPATH` và symlink?
- [ ] Đã phân biệt `pwd -L`, `pwd -P`, `$PWD`?
- [ ] Có script nào được source và có thể đổi CWD của terminal không?
- [ ] Khi chạy lệnh tạm trong thư mục khác, có thể dùng subshell không?
- [ ] Đã quote mọi biến path và kiểm thử tên chứa dấu cách/ký tự đặc biệt?
- [ ] Mọi đường dẫn output đều rõ ràng, không phụ thuộc CWD ngầm?
- [ ] Có chính sách ghi đè, file tạm và cleanup an toàn?
- [ ] Đã kiểm tra permission và status của thao tác file thật?
- [ ] Với symlink hoặc đường dẫn do người dùng đưa vào, đã đánh giá rủi ro đi ra ngoài root?
- [ ] Đã thử gọi script từ một thư mục hoàn toàn không liên quan?
- [ ] Đã thử trong CI/cron/Task Scheduler/container thực tế?
- [ ] Đã áp dụng đúng cú pháp POSIX sh/Bash/PowerShell/CMD?
- [ ] Script báo lỗi trên stderr và trả exit status thích hợp khi không resolve được directory?

## 33. Tổng kết

**CWD là trạng thái của tiến trình, không phải thư mục chứa file script.** Những lệnh dùng path tương đối được giải quyết theo CWD tại thời điểm chạy, nên cùng một script có thể đọc/ghi vị trí khác nhau nếu được gọi từ terminal, CI hoặc cron.

Trong POSIX `sh` và Bash, hãy xác định root tường minh, dùng `CDPATH= cd -P ...` và `pwd -P` khi cần đường dẫn vật lý; **kiểm tra thất bại của `cd` trước mọi thao tác I/O**. Dùng subshell để giới hạn phạm vi đổi directory. `$0`, `${BASH_SOURCE[0]}` và `dirname` hữu ích, nhưng không giải quyết mọi trường hợp PATH và symlink.

Trong PowerShell, phân biệt `$PWD` với `$PSScriptRoot`, ưu tiên `Join-Path`, `Set-Location -LiteralPath` và `Push-Location`/`Pop-Location` khi thích hợp. Trong CMD, `%CD%` mô tả CWD, `%~dp0` cho vị trí file batch, còn `cd /d` hoặc `pushd` xử lý drive và UNC path.

Một script có **hợp đồng đường dẫn rõ ràng**, kiểm tra mã thoát, giữ đường dẫn dữ liệu độc lập với CWD tình cờ và quản lý tác dụng phụ sẽ **dễ kiểm thử, dễ bảo trì và an toàn hơn**.
