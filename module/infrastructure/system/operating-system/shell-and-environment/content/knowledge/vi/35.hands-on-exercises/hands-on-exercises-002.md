# Quan sát kế thừa môi trường qua hai thế hệ tiến trình

Hãy tưởng tượng một terminal có biến `APP_MODE=dev`. Terminal mở một shell con để chạy script; shell con đổi `APP_MODE=staging` và mở thêm một chương trình nữa. Chương trình ở **thế hệ thứ hai** nhìn thấy giá trị nào? Sau khi tất cả tiến trình con kết thúc, terminal ban đầu có tự nhận `staging` không? Một biến của shell chỉ được gán, chưa `export`, có đi đến thế hệ thứ hai không? Trên PowerShell và CMD, quy tắc này giống và khác nhau ở đâu?

Bài **Thực hành** này thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trong quá trình làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline và mã thoát, người học sẽ thực sự tạo chuỗi **parent → child → grandchild**, quan sát dữ liệu được thừa kế qua hai lần tạo process, so sánh thay đổi giữa các thế hệ và giải thích hiện tượng bằng mô hình environment snapshot. Các lab có thể thực hiện độc lập trên POSIX shell (Linux/macOS/WSL), PowerShell 7+ (Windows/Linux/macOS) hoặc CMD (Windows); không bắt buộc có đủ cả ba nền tảng.

> **An toàn:** toàn bộ ví dụ dùng tên biến bắt đầu bằng `LAB_` và dữ liệu giả, không dùng credentials, không ghi vào User/Machine PATH, registry, profile, `.bashrc` hay cấu hình shell của hệ thống. Chỉ lưu các script thử nghiệm trong thư mục do bạn sở hữu. Không dùng `source`, dot-source hoặc `call` thay cho **process con** khi đang đo kế thừa môi trường. Không chạy script từ nguồn không tin cậy với quyền quản trị.

## 1. Mục tiêu quan sát và tiêu chí hoàn thành

Sau lab, người học cần chứng minh được bằng output hoặc assertions:

1. Parent **cấp một environment** cho child khi khởi tạo child.
2. Child nhận giá trị đã có **tại thời điểm spawn**.
3. Child có thể thay giá trị mà grandchild nhận khi child tạo grandchild.
4. Khi child thay hoặc `unset` biến, **parent không tự bị thay**.
5. Shell-local variable không được `export` trong POSIX shell **không tự đi** sang shell process mới.
6. Trong PowerShell, một biến `$local` khác với `$env:NAME`; không nên coi chúng là cùng một nguồn.
7. Trong CMD, `set` sửa environment của CMD process; không có một từ khóa `export` giống POSIX shell.
8. Thay đổi environment ở parent **sau khi spawn** không tự cập nhật child đã tồn tại.
9. Một pipeline, subshell, function, sourced script hay `call` **không nhất thiết** tạo cùng loại process boundary.
10. Test phải phân biệt trạng thái biến **unset**, **present-empty** và **nonempty** trong những OS/runtime hỗ trợ.

**Bài này yêu cầu nhìn thấy hai cạnh kế thừa:** `parent → child` và `child → grandchild`. Nếu chỉ chạy hai shell rồi in `$PATH`, bạn chưa hoàn thành quan sát qua **hai thế hệ**.

## 2. Mô hình ba tiến trình

```mermaid
flowchart TD
    P["Parent (P)\nLAB_TRACE=P1\nLAB_REMOVE=parent-value"] -->|"spawn: environment P tại thời điểm tạo"| C["Child (C)\nnhận P1, parent-value"]
    C -->|"child đổi LAB_TRACE=C2 và unset LAB_REMOVE"| CC["Child sau khi sửa\nLAB_TRACE=C2\nLAB_REMOVE absent"]
    CC -->|"spawn: environment C tại thời điểm tạo"| G["Grandchild (G)\nnhận C2\nkhông có LAB_REMOVE"]
    G -.->|"kết thúc; trả status / stdout"| C
    C -.->|"kết thúc; trả status / stdout"| P
    P --> A["Parent sau khi child kết thúc\nvẫn có LAB_TRACE=P1\nLAB_REMOVE=parent-value"]
```

Ký hiệu:

- **P**: shell/launcher đầu tiên của thí nghiệm.
- **C**: process con do P tạo.
- **G**: process cháu do C tạo.
- **Environment**: ánh xạ từ tên biến tới chuỗi được process/OS cung cấp qua cơ chế tạo tiến trình.
- **Shell variable**: biến nội bộ của shell, có thể có hoặc không được đánh dấu để đưa vào environment cho process mới.
- **Snapshot**: child được cung cấp một bản trạng thái environment theo thời điểm spawn, **không** dùng chung một bảng biến có thể tự đồng bộ ngược lên parent.

### 2.1. “Bản sao” nên hiểu chính xác đến đâu?

Trên Unix-like, shell truyền một environment tới chương trình qua cơ chế như `execve` (thường sau bước tạo process). Trên Windows, `CreateProcess` nhận hoặc kế thừa một environment block theo cấu hình launcher. Hai cơ chế khác nhau ở API/encoding/case sensitivity, nhưng cùng tạo nên quy tắc quan sát: **child có môi trường riêng**.

Bản sao không có nghĩa kernel phải sao chép vật lý toàn bộ bytes một lần theo cách đơn giản. Ý quan trọng với người viết script là **thay đổi environment của một process không tự động lan sang process đã chạy khác**. Một ứng dụng có thể truyền dữ liệu bằng pipe, file, socket hoặc IPC, nhưng đó là **cơ chế riêng**, không phải environment tự truyền ngược.

## 3. Phân biệt process environment với các loại “môi trường” khác

| Thành phần | Có tự truyền tới process con? | Ghi chú |
| --- | --- | --- |
| Biến environment đã export ở POSIX shell | Thường có, trừ khi launcher ghi đè hoặc cung cấp env mới. | Chỉ những biến được đưa vào child environment. |
| Biến shell chưa export | Không tự truyền tới executable process mới. | Vẫn tồn tại trong shell/function/subshell tùy semantics. |
| Biến PowerShell thường `$name` | Không tự truyền như environment key. | Scope và closures là khái niệm riêng. |
| Biến PowerShell `$env:NAME` | Có thể được child kế thừa qua process environment. | Có thể bị launcher thay/loại. |
| Biến CMD `set NAME=value` | Là environment trong CMD process; child thường kế thừa. | `setlocal` là phạm vi của batch, không biến thành “unexported”. |
| Argument list / argv | Là dữ liệu khác environment. | Được truyền theo API tạo process. |
| Working directory | Thường được child kế thừa nếu launcher không đặt khác. | Không phải một biến environment. |
| stdin/stdout/stderr | Handles/FD có thể được chuyển hướng hoặc kế thừa. | Không có nghĩa một environment key được đồng bộ. |
| Shell alias/function | Không tự truyền như env vars chuẩn. | Bash có cơ chế export function đặc thù, không portable và có rủi ro. |
| Windows User/Machine settings | Có thể góp phần xây env của process được tạo tương lai. | Không cập nhật mọi process đã chạy. |

**Từ khóa cần nhớ:** `export` khác `set`; `$HOME` khác `$env:HOME`; gọi một function khác với mở một process; `setlocal` khác cô lập một application.

## 4. Chuẩn bị workspace thử nghiệm

Chọn **một** nhánh phù hợp:

- **POSIX shell/Bash** trên Linux, macOS, WSL hoặc một Unix-like image: có `/bin/sh`, `printf` builtin và quyền lưu script.
- **PowerShell 7+** trên Windows/Linux/macOS: có `pwsh`, quyền lưu `.ps1`, không yêu cầu cài module.
- **Windows CMD** trên Windows: có `cmd.exe`, quyền lưu `.cmd`, không yêu cầu admin.

Các script dùng tên:

```text
env-generations.sh
Env-Generations.ps1
env-generations.cmd
```

Bạn có thể làm **một nền tảng** rồi so sánh dự đoán với hai nền tảng còn lại. Không tạo các tệp này bên ngoài thư mục thực hành của bạn.

### 4.1. Không dùng secret thật hoặc PATH thật làm biến thử

Các lab chỉ dùng:

```text
LAB_TRACE       chuỗi P1 rồi C2
LAB_REMOVE      marker sẽ được child loại bỏ
LAB_PRIVATE     biến shell-local (trong POSIX lab)
LAB_CHILD_ONLY  biến mới được child khai báo (trong CMD lab)
```

Không dùng `API_TOKEN`, `HOME`, `PATH`, `LD_PRELOAD`, `BASH_ENV`, `PSModulePath` hoặc biến có tác động hệ thống. Chúng sẽ được **thảo luận**, không thay trong bài chạy mẫu.

### 4.2. Cách gọi cần tạo process mới

Để thí nghiệm đo đúng process boundary:

- POSIX: dùng `sh ./env-generations.sh`, rồi script tự gọi `/bin/sh` làm child/grandchild.
- PowerShell: dùng `pwsh -NoProfile -NonInteractive -File ./Env-Generations.ps1`, rồi script gọi `pwsh` làm child/grandchild.
- CMD: chạy batch trong CMD, rồi script gọi `cmd.exe /D /C` ở mỗi cạnh.

**Không thay bằng** `. ./env-generations.sh`, `. ./Env-Generations.ps1` hay `call env-generations.cmd` và mặc định rằng chúng đã tạo process mới. Các cách gọi đó có semantics khác.

## 5. Lab POSIX shell — một tệp, ba thế hệ

Lưu nguyên đoạn sau thành **`env-generations.sh`** trong thư mục do bạn quản lý. Chỉ cần một file; tham số `parent`, `child`, `grandchild` xác định vai trò của từng process.

```sh
#!/bin/sh

# Dùng tên LAB_ và giá trị giả để tránh can thiệp môi trường thật.
shell_bin=/bin/sh
script_path=$0

show_state() {
    printf 'stage=%s TRACE=%s REMOVE=%s PRIVATE=%s pid=%s\n' \
        "$1" \
        "${LAB_TRACE-__UNSET__}" \
        "${LAB_REMOVE-__UNSET__}" \
        "${LAB_PRIVATE-__UNSET__}" \
        "$$"
}

case "${1-parent}" in
    parent)
        # Làm sạch riêng process này trước khi thiết lập fixture.
        unset LAB_TRACE LAB_REMOVE LAB_PRIVATE
        LAB_TRACE=P1
        LAB_REMOVE=parent-value
        export LAB_TRACE LAB_REMOVE

        show_state parent-before

        # Cạnh thứ nhất: P tạo một shell process C mới.
        "$shell_bin" "$script_path" child
        child_status=$?

        # Sau khi C và G đã kết thúc, kiểm tra P không thay đổi.
        show_state parent-after
        exit "$child_status"
        ;;

    child)
        # Giá trị tới từ environment P tại lúc child được tạo.
        show_state child-before

        # Child thay environment của chính nó.
        LAB_TRACE=C2
        export LAB_TRACE
        unset LAB_REMOVE

        # Đây là shell variable, cố ý KHÔNG export.
        LAB_PRIVATE=child-shell-only
        show_state child-after

        # Cạnh thứ hai: C tạo shell process G mới.
        "$shell_bin" "$script_path" grandchild
        grandchild_status=$?

        show_state child-finish
        exit "$grandchild_status"
        ;;

    grandchild)
        # G nhận environment của C tại thời điểm G được tạo.
        show_state grandchild
        exit 0
        ;;

    *)
        printf '%s\n' 'Usage: sh env-generations.sh [parent|child|grandchild]' >&2
        exit 64
        ;;
esac
```

### 5.1. Chạy thử

Trong một POSIX-compatible shell trên máy bạn có `/bin/sh`, đứng tại thư mục chứa script:

```sh
sh ./env-generations.sh
```

Không cần `chmod +x` vì đã gọi interpreter `sh` tường minh. Nếu hệ không có `/bin/sh`, phải chọn một interpreter đúng với OS/image thay vì áp dụng path này nguyên xi.

### 5.2. Dự đoán kết quả trước khi xem output

| Dòng | `LAB_TRACE` | `LAB_REMOVE` | `LAB_PRIVATE` |
| --- | --- | --- | --- |
| `parent-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-after` | `C2` | `__UNSET__` | `child-shell-only` |
| `grandchild` | `C2` | `__UNSET__` | `__UNSET__` |
| `child-finish` | `C2` | `__UNSET__` | `child-shell-only` |
| `parent-after` | `P1` | `parent-value` | `__UNSET__` |

Các PID là số **thay đổi theo lần chạy**. Đừng assert PID cố định.

### 5.3. Một output minh họa

```text
stage=parent-before TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__ pid=101
stage=child-before TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__ pid=102
stage=child-after TRACE=C2 REMOVE=__UNSET__ PRIVATE=child-shell-only pid=102
stage=grandchild TRACE=C2 REMOVE=__UNSET__ PRIVATE=__UNSET__ pid=103
stage=child-finish TRACE=C2 REMOVE=__UNSET__ PRIVATE=child-shell-only pid=102
stage=parent-after TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__ pid=101
```

**Đây là output dự kiến để đối chiếu**, không phải bằng chứng một lệnh đã được thực thi trên máy của bạn. Số PID sẽ khác.

### 5.4. Tại sao `LAB_TRACE` đi được hai thế hệ?

Ở P, `export LAB_TRACE` đánh dấu biến để môi trường P chuyển giá trị vào child mới. C thấy `P1`, sửa thành `C2` và export; khi C tạo G, G nhận `C2`.

**P vẫn giữ `P1`** vì C thay environment của C, không thay environment của P.

### 5.5. Vì sao `LAB_PRIVATE` biến mất ở G?

`LAB_PRIVATE=child-shell-only` chỉ tạo **shell variable** trong C. Vì không được export, nó không xuất hiện trong environment dùng để tạo shell G mới. Bản thân C vẫn thấy biến ấy trước và sau G.

Đây là bài kiểm tra trọng tâm để phân biệt “biến trong shell hiện tại” với “biến có thể được process con kế thừa”.

### 5.6. Vì sao `LAB_REMOVE` xuất hiện lại ở P?

C đã `unset LAB_REMOVE` trong môi trường C, nên G không được nhận key đó. Nhưng P không chạy `unset`: bản của P vẫn còn `parent-value`.

**`unset` không gửi thông báo xóa biến lên tiến trình cha.**

## 6. POSIX lab — kiểm tra tự động giá trị ổn định

Sau khi xác minh ví dụ bằng mắt, có thể dùng một script kiểm tra nhỏ trong workspace thử. Để tránh lệ thuộc PID, test **các prefix không chứa PID**.

```sh
#!/bin/sh
set -u

if output=$(/bin/sh ./env-generations.sh); then
    status=0
else
    status=$?
fi

if [ "$status" -ne 0 ]; then
    printf 'FAIL: script exit=%s\n' "$status" >&2
    exit 1
fi

expect_line() {
    pattern=$1
    if printf '%s\n' "$output" | grep -F "$pattern" >/dev/null; then
        :
    else
        printf 'FAIL: missing expected state: %s\n' "$pattern" >&2
        exit 1
    fi
}

expect_line 'stage=parent-before TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__'
expect_line 'stage=child-before TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__'
expect_line 'stage=child-after TRACE=C2 REMOVE=__UNSET__ PRIVATE=child-shell-only'
expect_line 'stage=grandchild TRACE=C2 REMOVE=__UNSET__ PRIVATE=__UNSET__'
expect_line 'stage=child-finish TRACE=C2 REMOVE=__UNSET__ PRIVATE=child-shell-only'
expect_line 'stage=parent-after TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__'

printf '%s\n' 'PASS: both environment inheritance edges verified'
```

**Giới hạn:** đây là assertion smoke test phụ thuộc `grep -F` có sẵn trên môi trường thử. Nó không xác minh số lượng dòng, thứ tự chính xác, PID unique hoặc mọi thuộc tính process; bổ sung test chặt hơn nếu đây là thư viện dùng sản xuất. Không in environment có secrets khi chuyển từ bài demo sang hệ thật.

### 6.1. Đừng cho pipeline che exit code của chương trình chính

Nếu viết:

```sh
# Không dùng cách này để suy status gốc khi shell không có pipefail:
# /bin/sh ./env-generations.sh | grep 'grandchild'
```

status cuối pipeline thường là status của `grep`, không nhất thiết của script. Trong runner, ta **lưu status của script trước**, rồi kiểm tra output.

### 6.2. Kiểm tra có đúng sáu trạng thái không

Nếu muốn nâng cấp:

- Đếm dòng bắt đầu bằng `stage=`.
- Kiểm tra `parent-before` xuất hiện đầu tiên.
- Kiểm tra `parent-after` cuối cùng.
- Không dựa vào giá trị PID.
- Assert exit code đúng.
- Không cho stderr có lỗi không mong đợi.

## 7. POSIX lab — ba phép biến đổi để hiểu quy tắc

Hãy **sao lưu bản thực hành** trước khi sửa những dòng được hướng dẫn.

### 7.1. Bỏ `export LAB_TRACE` trong parent

Đoán: C có còn thấy `P1` không? Vì sao?

Nếu bỏ **duy nhất** `export LAB_TRACE` nhưng vẫn export `LAB_REMOVE`, C có thể nhận `LAB_REMOVE=parent-value` nhưng không có `LAB_TRACE`. Vì P mới chỉ tạo một shell variable cho `LAB_TRACE`.

Hãy so lại `child-before`, sau đó khôi phục mã gốc.

### 7.2. Export `LAB_PRIVATE` trong child

Thêm:

```sh
export LAB_PRIVATE
```

ngay sau khi child gán `LAB_PRIVATE=child-shell-only`. G sẽ thấy biến này vì lúc spawn G, environment C đã bao gồm nó. P vẫn không nhận giá trị này ngược lên.

### 7.3. Đổi thứ tự `unset` và `spawn`

Nếu child tạo G **trước** dòng `unset LAB_REMOVE`, G sẽ nhận `parent-value`. Nếu child xóa biến **trước** khi tạo G, G thấy `__UNSET__`. Đây là minh họa **mốc thời gian** khi environment được chuyển cho process mới.

Không đổi `LAB_REMOVE` trong parent rồi mong G tự phát hiện; chỉ thời điểm child tạo G và trạng thái C lúc đó mới quyết định.

## 8. POSIX lab — biến chỉ áp dụng cho một lần gọi

Trong POSIX shell tương thích, cú pháp assignment trước command thường cung cấp environment cho **lần gọi command đó**:

```sh
LAB_TRACE=one-shot /bin/sh -c 'printf "child sees <%s>\n" "$LAB_TRACE"'
```

Lệnh này không có ý định đổi giá trị `LAB_TRACE` trong shell parent khi command kết thúc. Kiểm chứng riêng bằng một subshell để không ảnh hưởng phiên đang làm việc:

```sh
(
    LAB_TRACE=outer
    export LAB_TRACE

    LAB_TRACE=one-shot /bin/sh -c 'printf "child=<%s>\n" "$LAB_TRACE"'

    printf 'parent-after=<%s>\n' "$LAB_TRACE"
)
```

Dự kiến:

```text
child=<one-shot>
parent-after=<outer>
```

**Ngoại lệ cần biết:** assignment prefix với một số POSIX special builtins có ảnh hưởng môi trường shell theo quy tắc khác. Ví dụ trên cố ý gọi **một external shell executable**, không dùng special builtin để suy rộng.

### 8.1. Vì sao `VAR=value command` không làm biến “lan ngược”?

Vì dữ liệu được đưa vào environment cho lần command đó, không có cơ chế child ghi ngược environment của P. `VAR=value` trước command cũng khác `export VAR=value` trong parent nếu mục tiêu là ảnh hưởng **nhiều children sau đó**.

## 9. POSIX lab — `env -i` và environment sạch

Khi cần loại bỏ environment inherited trong một process test, có thể dùng `env -i` **nếu utility có trên OS**:

```sh
# Chỉ dành cho Unix test image có /usr/bin/env và /bin/sh.
# Không chạy với secrets thật.
# /usr/bin/env -i PATH=/usr/bin:/bin LAB_TRACE=isolated \
#     /bin/sh -c 'printf "TRACE=%s\n" "$LAB_TRACE"'
```

`env -i` thường tạo một environment rỗng rồi thêm đúng các entries chỉ định. Nó không đổi UID, file permissions, working directory, mount namespace hay network access.

### 9.1. Lý do cần phép đối chứng này

Nếu `LAB_PRIVATE` tình cờ xuất hiện từ terminal/profile trước khi chạy bài, output có thể khiến bạn kết luận nhầm rằng nó được truyền dù code không `export`. Dùng biến tên riêng và `unset` tại đầu parent đã giảm nguy cơ; `env -i` còn giúp loại ảnh hưởng từ parent launcher trong môi trường test riêng.

### 9.2. Không gọi `env -i` là sandbox bảo mật

Một child với environment sạch **vẫn có thể xóa file hoặc mở network** theo UID/quyền của nó. Khi thử mã chưa tin cậy, cần sandbox/permissions độc lập.

## 10. POSIX lab — phân biệt ba cách “gọi code”

| Cách gọi từ shell | Tạo process mới không? | Có thể ảnh hưởng biến shell đang gọi? |
| --- | --- | --- |
| `./program` với executable ngoài | Thông thường tạo process, trừ khi shell `exec` thay chính nó. | Không tự thay environment parent. |
| `/bin/sh ./script.sh` | Gọi một shell process con. | Không tự thay environment parent. |
| `. ./script.sh` | Dot-source trong shell hiện tại. | **Có** thể sửa shell variables, functions và environment hiện tại. |
| `my_function` đã định nghĩa trong shell | Chạy code trong shell hiện tại theo shell semantics. | **Có** thể sửa variables. |
| `( command-list )` | Subshell environment/context theo shell rules. | Thay đổi không tự truyền ra outer shell. |
| `command &` | Chạy async child/job theo shell rules. | Thay đổi trong child không tự truyền ngược. |
| `exec /path/tool` | Thay process image hiện hành. | Không phải parent đang tồn tại riêng để nhận dữ liệu. |

Một subshell được tối ưu hoặc triển khai theo cơ chế khác ở từng shell, nhưng về mặt lập trình **changes trong subshell environment không trở lại shell ngoài**. Để xác nhận process IDs, cần công cụ phù hợp với từng shell.

### 10.1. Vì sao không source file demo để kiểm thử?

Nếu dùng:

```sh
# KHÔNG dùng để đo hai thế hệ process:
# . ./env-generations.sh
```

code chạy trong shell hiện tại, có thể `unset` biến thật hoặc `exit` đóng phiên, và không chứng minh quy tắc spawn. Với script demo của bài, dùng `sh ./env-generations.sh`.

## 11. Lab PowerShell 7+ — tiến trình cha, con, cháu

PowerShell phân biệt:

```powershell
$localValue = 'inside-runspace'
$env:LAB_TRACE = 'process-environment'
```

`$localValue` là PowerShell variable theo scope/runspace; `$env:LAB_TRACE` thuộc environment của **process PowerShell**. Khi tạo child `pwsh`, environment key có thể được truyền, còn một PowerShell variable bình thường không tự được gửi sang process mới.

### 11.1. Tạo `Env-Generations.ps1`

Lưu đoạn sau trong thư mục thử. Mẫu dùng PowerShell 7+ và tìm **binary của cùng PowerShell installation** từ `$PSHOME` để giảm rủi ro lệnh `pwsh` trong PATH trỏ tới bản khác.

```powershell
#requires -Version 7.0
param(
    [ValidateSet('parent', 'child', 'grandchild')]
    [string]$Stage = 'parent'
)

$ErrorActionPreference = 'Stop'
$exeName = if ($IsWindows) { 'pwsh.exe' } else { 'pwsh' }
$pwsh = Join-Path -Path $PSHOME -ChildPath $exeName

if (-not (Test-Path -LiteralPath $pwsh -PathType Leaf)) {
    throw "Unable to locate trusted PowerShell executable in PSHOME"
}

# Đây là biến thông thường trong script; không được export tự động.
$script:ChildLocal = $null

function Show-State {
    param([string]$Label)

    $removed = if (Test-Path -LiteralPath 'Env:LAB_REMOVE') {
        $env:LAB_REMOVE
    } else {
        '__UNSET__'
    }

    $localValue = if ($null -eq $script:ChildLocal) {
        '__UNSET__'
    } else {
        $script:ChildLocal
    }

    'stage={0} TRACE={1} REMOVE={2} LOCAL={3} pid={4}' -f `
        $Label, $env:LAB_TRACE, $removed, $localValue, $PID
}

switch ($Stage) {
    'parent' {
        Remove-Item -LiteralPath 'Env:LAB_TRACE' -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath 'Env:LAB_REMOVE' -ErrorAction SilentlyContinue

        $env:LAB_TRACE = 'P1'
        $env:LAB_REMOVE = 'parent-value'

        Show-State 'parent-before'

        # P -> C: khởi tạo PowerShell process con thực sự.
        & $pwsh -NoProfile -NonInteractive -File $PSCommandPath -Stage child
        $childCode = $LASTEXITCODE

        Show-State 'parent-after'

        if ($childCode -ne 0) { exit $childCode }
        break
    }

    'child' {
        Show-State 'child-before'

        $env:LAB_TRACE = 'C2'
        Remove-Item -LiteralPath 'Env:LAB_REMOVE' -ErrorAction SilentlyContinue
        $script:ChildLocal = 'child-script-only'

        Show-State 'child-after'

        # C -> G: grandchild nhận environment C sau khi đã đổi.
        & $pwsh -NoProfile -NonInteractive -File $PSCommandPath -Stage grandchild
        $grandchildCode = $LASTEXITCODE

        Show-State 'child-finish'

        if ($grandchildCode -ne 0) { exit $grandchildCode }
        break
    }

    'grandchild' {
        Show-State 'grandchild'
        break
    }
}

exit 0
```

### 11.2. Chạy từ PowerShell 7+

Mở một PowerShell 7+ trong môi trường thử và gọi:

```powershell
pwsh -NoProfile -NonInteractive -File ./Env-Generations.ps1
```

Cách gọi `-File` yêu cầu PowerShell mở file bằng interpreter đã được chọn. Script sẽ tạo thêm hai process `pwsh` con, nhưng mỗi process chỉ in marker và kết thúc.

**Không dot-source** file mẫu này bằng `. ./Env-Generations.ps1`: nó có `exit`, có thể ảnh hưởng phiên và không còn đo đúng process boundary.

### 11.3. Bảng dự kiến

| Stage | TRACE | REMOVE | LOCAL |
| --- | --- | --- | --- |
| `parent-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-after` | `C2` | `__UNSET__` | `child-script-only` |
| `grandchild` | `C2` | `__UNSET__` | `__UNSET__` |
| `child-finish` | `C2` | `__UNSET__` | `child-script-only` |
| `parent-after` | `P1` | `parent-value` | `__UNSET__` |

Thay đổi environment trong PowerShell child **không** sửa biến `$env:` của parent đã chạy.

### 11.4. Vì sao dùng `$PSHOME`?

Một máy có thể cài nhiều PowerShell versions. Nếu child chỉ chạy `pwsh` theo PATH, ta có thể vô tình đo PowerShell version khác. Mẫu cố định executable theo installation đang chạy. Tuy nhiên **path đúng chưa tự là chứng nhận security**: chỉ dùng installation đã tin cậy.

### 11.5. Tại sao có `-NoProfile -NonInteractive`?

Để child không nạp PowerShell profiles cá nhân và không hỏi người dùng. Chúng **không xóa inherited environment**, không phải sandbox và không biến script thành an toàn nếu file chứa code chưa được kiểm tra.

## 12. PowerShell lab — quan sát ở bên trong và bên ngoài

PowerShell có các khái niệm khác nhau:

- `$env:LAB_TRACE`: biến environment của process.
- `$script:ChildLocal`: PowerShell variable ở script scope.
- `Get-Variable`: nhìn PowerShell variables, không là environment dictionary.
- `Get-ChildItem Env:`: nhìn environment provider entries.
- `[Environment]::GetEnvironmentVariable`: .NET API đọc environment theo phạm vi/semantics được chọn.

### 12.1. Thử một kiểm tra không in giá trị nhạy cảm

```powershell
$regular = 'local-only'
$env:LAB_DEMO = 'exported-value'

'ordinary variable: ' + $regular
'environment value: ' + $env:LAB_DEMO

Remove-Item -LiteralPath 'Env:LAB_DEMO' -ErrorAction SilentlyContinue
```

Chỉ thay process environment hiện tại và xóa một key demo. Trong script thử độc lập, nếu có trường hợp key `LAB_DEMO` đã tồn tại trước đó, nên lưu và khôi phục **presence/value** theo đúng version hoặc chạy cả ví dụ trong một process con riêng.

### 12.2. PowerShell function không là child process

Gọi một function PowerShell thường thực thi trong cùng process/runspace; `$env:...` được sửa trong function có thể ảnh hưởng các lời gọi tiếp theo trong process. Đây không phải cơ chế C → G qua spawn.

### 12.3. PowerShell scope không phải OS environment snapshot

`$script:`, `$global:` và `$local:` là scope của PowerShell engine. Chúng khác **OS process boundary**: một variable ở global scope của runspace hiện tại không tự xuất hiện trong child `pwsh` dưới dạng `$global:...`.

## 13. PowerShell lab — override environment cho child bằng API

Ở những bản PowerShell 7+ và .NET phù hợp, có thể dùng `System.Diagnostics.ProcessStartInfo` để tạo process với environment đã được chỉ định, không cần sửa biến trong parent.

Mẫu **chỉ mô tả** cách chuẩn bị process, không cần thực thi nếu bạn chưa có một executable test đáng tin:

```powershell
# Pseudocode/khung chuẩn bị:
# $start = [Diagnostics.ProcessStartInfo]::new()
# $start.FileName = $pwsh
# $start.UseShellExecute = $false
# $start.ArgumentList.Add('-NoProfile')
# $start.ArgumentList.Add('-NonInteractive')
# $start.ArgumentList.Add('-File')
# $start.ArgumentList.Add($PSCommandPath)
# $start.ArgumentList.Add('-Stage')
# $start.ArgumentList.Add('child')
# $start.Environment['LAB_TRACE'] = 'override-for-this-child'
# # Sau review env và working directory, mới tạo process trong test.
```

### 13.1. Tại sao đây là một phép đối chứng hữu ích?

Nếu P có `LAB_TRACE=P1` nhưng chỉ child C được override thành `LAB_TRACE=override-for-this-child`, thì G sẽ nhận giá trị của C tại thời điểm C spawn (trừ khi C lại đổi nó). P vẫn giữ P1.

### 13.2. Không log environment dictionary

`ProcessStartInfo.Environment` có thể chứa secrets inherited. Chỉ in key demo; không dump toàn bộ dictionary vào CI log.

### 13.3. Chú ý phiên bản về empty environment

PowerShell 5.1 và PowerShell 7.x, đặc biệt các bản mới, có thể khác về cách `$env:NAME = ''` giữ hoặc xóa entry. Bài chính dùng các **giá trị nonempty** và `Remove-Item` để tránh đồng nhất giả giữa unset và empty. Bài mở rộng phải ghi lại OS/version trước khi test empty.

## 14. Lab CMD trên Windows — `set`, `setlocal` và `cmd /D /C`

Trong CMD, `set "NAME=value"` sửa environment của chính CMD process; các child được tạo về sau thường nhận giá trị đó. CMD không có marker `export` riêng giống POSIX shell.

`setlocal` tạo phạm vi environment trong một batch session; trong thời gian phạm vi còn hiệu lực, **child process vẫn có thể kế thừa những giá trị đang set**. `endlocal` phục hồi môi trường cho batch hiện tại, không hoàn tác một child đã được tạo.

### 14.1. Tạo `env-generations.cmd`

Lưu tệp với nội dung sau trong thư mục test Windows. Các giá trị demo chỉ gồm ASCII để tránh lỗi code page trong việc đọc kết quả.

```bat
@echo off
setlocal DisableDelayedExpansion

if /I "%~1"=="child" goto child
if /I "%~1"=="grandchild" goto grandchild

:parent
set "LAB_TRACE=P1"
set "LAB_REMOVE=parent-value"
set "LAB_CHILD_ONLY="

call :show_state parent-before

rem P -> C: tạo cmd.exe process mới, KHÔNG chỉ CALL batch.
"%ComSpec%" /D /C ""%~f0" child"
if errorlevel 1 exit /b 1

call :show_state parent-after
exit /b 0

:child
call :show_state child-before

set "LAB_TRACE=C2"
set "LAB_REMOVE="
set "LAB_CHILD_ONLY=child-cmd-env"
call :show_state child-after

rem C -> G: tiếp tục tạo cmd.exe process mới.
"%ComSpec%" /D /C ""%~f0" grandchild"
if errorlevel 1 exit /b 1

call :show_state child-finish
exit /b 0

:grandchild
call :show_state grandchild
exit /b 0

:show_state
if defined LAB_REMOVE (
    set "lab_remove_view=%LAB_REMOVE%"
) else (
    set "lab_remove_view=__UNSET__"
)
if defined LAB_CHILD_ONLY (
    set "lab_child_view=%LAB_CHILD_ONLY%"
) else (
    set "lab_child_view=__UNSET__"
)
echo stage=%~1 TRACE=%LAB_TRACE% REMOVE=%lab_remove_view% CHILD_ONLY=%lab_child_view%
exit /b 0
```

### 14.2. Chạy trong CMD

Từ một cửa sổ CMD đã mở tại thư mục thử:

```bat
env-generations.cmd
```

Script chỉ gán các biến demo với `setlocal`, gọi hai CMD process con và in giá trị. `/D` trong child CMD tránh xử lý CMD AutoRun registry commands theo chức năng option. Nó **không xóa toàn bộ inherited environment**.

Nếu đường dẫn file chứa spaces, `%~f0` tạo path đầy đủ và dấu quote trong cú pháp `cmd /C` giúp tránh tách path theo whitespace trong trường hợp thông thường. Với dấu quote/metacharacters phức tạp trong path hoặc launcher nhiều tầng, cần test riêng.

### 14.3. Bảng dự kiến cho CMD

| Stage | TRACE | REMOVE | CHILD_ONLY |
| --- | --- | --- | --- |
| `parent-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-after` | `C2` | `__UNSET__` | `child-cmd-env` |
| `grandchild` | `C2` | `__UNSET__` | `child-cmd-env` |
| `child-finish` | `C2` | `__UNSET__` | `child-cmd-env` |
| `parent-after` | `P1` | `parent-value` | `__UNSET__` |

**Khác POSIX lab:** `LAB_CHILD_ONLY=child-cmd-env` được `set` trong child CMD là **environment variable**, vì vậy grandchild nhận nó. Nó không tương đương `LAB_PRIVATE` chưa export trong shell POSIX.

### 14.4. Vì sao `call :show_state` không tạo thế hệ mới?

`call :label` thực thi subroutine batch **trong cùng CMD process**. Nó được dùng để in trạng thái gọn hơn, không đại diện cạnh parent→child. Chỉ lời gọi **`cmd.exe /D /C`** ở trên mới chủ động tạo CMD process mới.

### 14.5. Lưu ý về `setlocal`

`setlocal` giúp batch khôi phục môi trường khi kết thúc phạm vi và giảm ô nhiễm session gọi. Nhưng một child đã nhận environment tại spawn **không tự mất key** chỉ vì parent sau đó chạy `endlocal`.

## 15. CMD lab — điều gì xảy ra nếu đổi `cmd /C` thành `call`?

Giả sử sửa:

```bat
rem Bản thí nghiệm chính:
rem "%ComSpec%" /D /C ""%~f0" child"

rem Bản đối chứng cùng process:
rem call "%~f0" child
```

Nếu gọi bằng `call`, batch được chạy theo quy tắc của **CMD đang thực thi**, không tạo một `cmd.exe` mới theo cách `cmd /C`. `setlocal` trong mỗi lần vào script có thể phục hồi environment khi return, nên có thể làm output giống thí nghiệm khác trong một số giai đoạn, nhưng **không chứng minh có hai process generations**.

Cách xác nhận process boundary là **quan sát process creation** bằng công cụ/runner phù hợp, hoặc dùng chương trình in PID của chính process. CMD không cung cấp một biến PID built-in portable tương đương `$PID` của PowerShell.

### 15.1. Không suy từ một dòng output giống nhau

Hai implementations có thể in:

```text
TRACE=C2
```

nhưng một bên thực thi trong cùng process, bên kia từ grandchild. Để kết luận environment inheritance, phải biết **ai tạo process nào**.

## 16. So sánh ba lab ở cùng một điểm đo

| Hành động | POSIX shell | PowerShell 7+ | CMD |
| --- | --- | --- | --- |
| Set biến environment ở P | `LAB_TRACE=P1; export LAB_TRACE` | `$env:LAB_TRACE='P1'` | `set "LAB_TRACE=P1"` |
| Tạo process C mới | `/bin/sh file.sh child` | `& $pwsh -File file.ps1 -Stage child` | `cmd.exe /D /C "file.cmd child"` theo quoting tương ứng |
| C thay environment | `LAB_TRACE=C2; export LAB_TRACE` | `$env:LAB_TRACE='C2'` | `set "LAB_TRACE=C2"` |
| C xóa key | `unset LAB_REMOVE` | `Remove-Item Env:LAB_REMOVE` | `set "LAB_REMOVE="` |
| Tạo G mới | `/bin/sh file.sh grandchild` | `& $pwsh -File file.ps1 -Stage grandchild` | `cmd.exe /D /C ... grandchild` |
| Biến nội bộ không đi tới G | Biến chưa `export`. | PowerShell `$script:ChildLocal`. | Không có cú pháp `set` tương đương unexported. |
| P sau C | Vẫn P1. | Vẫn P1. | Vẫn P1. |
| C trả dữ liệu về P | Exit code/stdout/IPC tường minh. | Exit code/output/IPC tường minh. | Exit code/stdout/IPC tường minh. |

Điểm chung có giá trị hơn syntax riêng: **environment là đầu vào khi spawn, không phải bảng trạng thái dùng chung theo thời gian thực**.

## 17. Bài mở rộng: child unset không xóa khỏi parent

Tình huống:

```text
P environment: LAB_REMOVE=parent-value
P spawns C
C unsets LAB_REMOVE
C spawns G
G sees LAB_REMOVE missing
C exits
P sees LAB_REMOVE=parent-value
```

### 17.1. Phân tích bằng “quyền sửa”

C có quyền sửa **environment của C** (và quyết định env cấp cho G). C không có quyền ghi trực tiếp vào bảng biến environment của P chỉ nhờ cú pháp `unset`.

Nếu ứng dụng P cần thay đổi dựa trên kết quả xử lý ở C, P phải **chủ động nhận dữ liệu** và cập nhật state của P.

### 17.2. Ví dụ trao kết quả qua stdout

Trong POSIX shell:

```sh
# Child output được đọc như dữ liệu:
new_value=$(/bin/sh -c 'printf "%s" "from-child"')
printf 'received result=<%s>\n' "$new_value"

# Chỉ ở đây parent mới chủ động cập nhật biến của mình:
LAB_TRACE=$new_value
export LAB_TRACE
```

Đây là **giao tiếp qua stdout + assignment của parent**, không phải environment tự lan ngược. Nếu output của child được ghép vào shell code qua `eval`, có nguy cơ injection. Chỉ xử lý như dữ liệu đã kiểm tra.

### 17.3. Subprocess status khác output

Child có thể trả `exit 0` mà không xuất giá trị mới, hoặc xuất giá trị nhưng `exit 1`. Parent cần kiểm tra **cả exit code và data contract** trước khi dùng kết quả, nhất là trong automation.

## 18. Bài mở rộng: snapshot tại thời điểm tạo process

Giả định:

```text
t0: P có LAB_TRACE=P1
t1: P tạo C
t2: P đổi LAB_TRACE=P3
t3: C tạo G với LAB_TRACE=C2
t4: G in C2, P in P3
```

**C không tự nhìn thấy P3** vì nó đã được tạo ở `t1`. Nếu C chưa đổi gì thì G vẫn có thể nhận giá trị C đã kế thừa từ P ở `t1`.

### 18.1. Không cần dùng sleep để chứng minh

Ví dụ ba script đồng bộ ở phần 5 đã chứng minh thay đổi từ C không lan ngược. Muốn chứng minh **parent đổi sau spawn không ảnh hưởng child đang sống**, cần giữ child hoạt động đủ lâu để parent đổi biến rồi yêu cầu child đọc lại. Nhưng không cần dùng timer để suy đoán thứ tự, vì timing của scheduler không deterministic.

Một phép kiểm thử vững hơn nên dùng **hai kênh IPC** (pipe hoặc tín hiệu phối hợp) để:

1. Child thông báo “đã khởi tạo”.
2. Parent đổi `LAB_TRACE` và gửi tín hiệu tiếp tục.
3. Child đọc biến của chính nó.
4. Child gửi kết quả về P.
5. Parent so sánh mà không phụ thuộc `sleep 1`.

### 18.2. Tại sao không có “biến chia sẻ” mặc định?

Nếu mọi process tự chia sẻ environment, một job khác có thể đổi PATH hoặc token trong lúc process đang chạy. Environment per-process giúp cô lập state cơ bản; dữ liệu muốn chia sẻ cần cơ chế được thiết kế như file, database, IPC hoặc service configuration.

## 19. `export` và shell variable: xem ngay tại shell

Trong một subshell thử POSIX:

```sh
(
    unset LAB_LOCAL LAB_EXPORTED
    LAB_LOCAL=plain-value
    LAB_EXPORTED=exported-value
    export LAB_EXPORTED

    printf 'shell local=<%s>\n' "$LAB_LOCAL"
    printf 'shell exported=<%s>\n' "$LAB_EXPORTED"

    /bin/sh -c '
        printf "child local=<%s>\n" "${LAB_LOCAL-__UNSET__}"
        printf "child exported=<%s>\n" "${LAB_EXPORTED-__UNSET__}"
    '
)
```

Dự kiến:

```text
shell local=<plain-value>
shell exported=<exported-value>
child local=<__UNSET__>
child exported=<exported-value>
```

### 19.1. Vì sao không dùng `printenv` để xem shell-local?

`printenv` là một external program ở nhiều systems, nên nó nhìn thấy environment được cấp khi **chính `printenv`** được tạo. Một shell variable chưa export có thể thấy qua `printf "$VAR"` của shell nhưng **không xuất hiện** trong environment mà `printenv` nhận.

### 19.2. `set` và `export -p` có rủi ro log

Trong shell, `set` hoặc `export -p` có thể in rất nhiều biến, kể cả thông tin nhạy cảm. Trong CI có secrets, chỉ in **các marker demo** đã kiểm soát, không dump toàn bộ state.

## 20. Parent đổi biến, rồi sinh hai child khác nhau

Ví dụ trong subshell POSIX:

```sh
(
    LAB_TRACE=P1
    export LAB_TRACE

    /bin/sh -c 'printf "first-child=%s\n" "$LAB_TRACE"'

    LAB_TRACE=P2
    export LAB_TRACE

    /bin/sh -c 'printf "second-child=%s\n" "$LAB_TRACE"'
)
```

Dự kiến:

```text
first-child=P1
second-child=P2
```

Đây là **hai child độc lập**, không phải child rồi grandchild. Nó giúp phân biệt việc environment thay đổi **giữa hai lần spawn** với việc thay đổi **ở child**. Đừng gọi đây là test hai thế hệ nếu không có một child tạo grandchild.

## 21. Empty, unset và khoảng trắng: một ca biên cần tách

Trên POSIX process environment, các trạng thái thường được phân biệt:

```text
LAB_VALUE absent
LAB_VALUE=""
LAB_VALUE=" "
LAB_VALUE="abc"
```

Một giá trị được truyền dưới dạng string; absent có nghĩa không có entry. `LAB_VALUE=""` vẫn có thể là **entry có value rỗng**.

### 21.1. Quan sát POSIX shell

```sh
(
    unset LAB_VALUE
    printf 'unset marker=<%s>\n' "${LAB_VALUE+x}"

    LAB_VALUE=
    export LAB_VALUE
    printf 'empty marker=<%s> len=%s\n' \
        "${LAB_VALUE+x}" "${#LAB_VALUE}"
)
```

Kỳ vọng:

```text
unset marker=<>
empty marker=<x> len=0
```

### 21.2. PowerShell 5.1, 7.x và CMD có khác biệt

- Windows PowerShell 5.1 và một số PowerShell versions cũ có behavior gán `$env:NAME=''` khiến entry bị loại.
- PowerShell 7.5 có thay đổi trong environment provider cho phép biểu diễn empty string theo quy tắc được cập nhật.
- CMD `set "NAME="` thường **xóa biến**, nên `if defined NAME` sẽ coi là không tồn tại.
- Windows/.NET process API và Unix environment API có rules riêng; phải test đúng runtime/OS mà sản phẩm hỗ trợ.

**Lab chính cố ý chỉ dùng nonempty và unset** để tập trung vào kế thừa; hãy đánh dấu version/launcher rõ trước khi thử empty.

## 22. Kiểm tra PID và PPID có trách nhiệm

Để chứng minh một process mới đã được tạo, PID có ích:

- POSIX shell: `$$` thường cho PID của shell theo ngữ nghĩa shell, nhưng **Bash subshell có trường hợp `$$` không đổi**; Bash có `$BASHPID` để nhìn PID của Bash context hiện tại.
- PowerShell: `$PID` cho process ID của PowerShell đang chạy.
- CMD: không có biến PID built-in được bảo đảm như `$PID`; dùng công cụ quan sát process được phép, không tự suy từ `%ComSpec%`.
- Linux: `/proc` hoặc `ps` giúp xem process tree nếu được phép.
- Windows: `Get-Process`, Process Explorer hoặc công cụ quản trị phù hợp.

### 22.1. PID không là định danh bền vững

OS có thể tái sử dụng PID. Nếu log có PID=123 và một lúc sau `ps` lại thấy PID=123, không thể mặc định đó là cùng một process. Trong runbook production cần thêm thời gian tạo/process handle hoặc tracer có quyền.

### 22.2. Không dùng PID thử nghiệm để gửi signal bừa

Thí nghiệm chỉ cần đọc PID để nhận diện. Không dùng `kill -9`, `Stop-Process -Force` hoặc `taskkill /F` chỉ để “thấy child chết” trên máy đang chia sẻ.

## 23. Quyền và startup files có ảnh hưởng tới bài đo

Environment có thể đến từ:

- Shell login/interactive startup profiles.
- Terminal/IDE process đã tồn tại.
- SSH server và shell remote.
- Cron/systemd/launchd/Task Scheduler.
- CI runner/container orchestrator.
- Toolchain managers/virtualenv.
- App launcher đã override child environment.

Trong lab, ta **unset các marker riêng** ở entrypoint P, dùng path interpreter tương đối rõ và chủ động tạo child. Ở hệ thật, inherited environment còn có PATH, locale, proxies, runtime flags và có thể secrets.

### 23.1. Lưu ý về Bash `BASH_ENV`

Non-interactive Bash có thể đọc file chỉ bởi `BASH_ENV` trong những điều kiện phù hợp. Nếu dùng `bash -c` làm process test trong CI có một `BASH_ENV` không tin cậy, code startup có thể chạy trước demo.

POSIX lab dùng `/bin/sh` theo OS/image cụ thể; không suy điều đó tạo sandbox hoặc vô hiệu mọi startup ở tất cả implementation.

### 23.2. PowerShell `-NoProfile` có giới hạn

`-NoProfile` không xóa environment do parent truyền. Child vẫn nhận `LAB_TRACE` từ P; **đó chính là điều lab cần chứng minh**.

### 23.3. CMD `/D` có giới hạn

`cmd /D` bỏ CMD AutoRun registry startup commands theo semantics option; PATH và các biến environment khác vẫn được kế thừa. `cmd /D` cũng không xử lý mọi risk từ một script `.cmd` do attacker kiểm soát.

## 24. Lab về `PATH` — chỉ dự đoán, không thay PATH thật

Cùng mô hình có thể áp dụng với `PATH`:

```text
P PATH = trusted dirs A:B
P spawns C
C prepends a new tool dir X
C spawns G
G sees X:A:B
P remains A:B
```

Nhưng **đừng dùng PATH thật để thực hành những thay đổi này**: có thể đổi command lookup, gây hijacking hoặc làm script không tìm được công cụ. Dùng biến `LAB_PATH_TEXT` chứa text mô phỏng:

```sh
(
    LAB_PATH_TEXT='A:B'
    export LAB_PATH_TEXT
    /bin/sh -c '
        LAB_PATH_TEXT="X:$LAB_PATH_TEXT"
        export LAB_PATH_TEXT
        /bin/sh -c '\''printf "grandchild sees <%s>\n" "$LAB_PATH_TEXT"'\''
    '
    printf 'parent sees <%s>\n' "$LAB_PATH_TEXT"
)
```

Đoạn này có nested shell quoting để minh họa ranh giới parser; nếu khó đọc, **ưu tiên file script nhiều stage ở phần 5**, không áp dụng `eval` để xây lại string. Trên Windows PATH separators thường là `;`, còn `LAB_PATH_TEXT` chỉ là chuỗi demo nên không được dùng để tra executable.

## 25. Environment khác command-line arguments

Có hai đường đưa dữ liệu vào child:

```text
Environment: LAB_TRACE=C2
Arguments:   ["grandchild", "--verbose"]
```

Một chương trình có thể đọc cả hai, nhưng chúng khác nhau về cấu trúc và bảo mật:

- Environment: mapping name/value; child có thể kế thừa.
- Arguments: danh sách có thứ tự; nhận theo process creation invocation.
- CWD: working directory do OS/launcher thiết lập.
- Streams: file descriptors/handles cho dữ liệu truyền vào/ra.

### 25.1. Một argument tên biến không tự tạo environment variable

Gọi:

```sh
/bin/sh ./env-generations.sh grandchild
```

chỉ truyền string `grandchild` làm argument để script chọn stage. Nó **không** tạo key `LAB_TRACE` trong child. Key đó có mặt vì P/C export và environment inheritance.

### 25.2. Quoting là bảo vệ ranh giới arguments, không phải xuất biến

Trong POSIX shell, `"$LAB_TRACE"` giữ value thành một argument nếu truyền vào command, còn `export LAB_TRACE` đưa key/value vào environment. Hai thao tác có mục đích khác, có thể cùng được dùng.

## 26. Shell variables và environment khi dùng pipeline

Xét:

```sh
counter=0
printf 'x\n' | while IFS= read -r line; do
    counter=$((counter + 1))
done
printf 'counter=%s\n' "$counter"
```

Trong nhiều shells, body `while` ở pipeline chạy ở subshell context nên thay đổi `counter` **không trở lại outer shell**. Bash có tùy chọn `lastpipe` và điều kiện job control có thể làm behavior khác.

### 26.1. Đây chưa phải cùng bài toán với `export`

`counter` là shell variable; việc pipeline dùng subshell context liên quan **execution environment của shell**, khác với việc process G nhận một environment snapshot từ C khi C spawn executable.

### 26.2. Cách viết portable hơn khi cần giữ biến ở shell hiện tại

Có thể dùng input redirection:

```sh
counter=0

# Chỉ dùng với file text đáng tin do bạn sở hữu:
# while IFS= read -r line; do
#     counter=$((counter + 1))
# done < ./lines.txt
#
# printf 'counter=%s\n' "$counter"
```

Thân loop không bị đặt vào pipeline vì command dùng redirect; vẫn cần xem shell/implementation nếu phụ thuộc corner cases. Đừng thay đổi file thật chỉ để thử.

## 27. Command substitution: child xuất dữ liệu, parent chủ động dùng

Trong POSIX/Bash:

```sh
captured=$(/bin/sh -c 'printf %s "child-result"')
printf 'parent received=<%s>\n' "$captured"
```

Đây là luồng **stdout được parent thu**, không phải child thay trực tiếp environment parent.

### 27.1. Lưu ý trailing newlines

POSIX command substitution loại bỏ một hoặc nhiều newline ở cuối output theo shell semantics. Nếu giá trị chứa newline cuối có ý nghĩa, không dùng command substitution như một kênh truyền bytes tùy ý.

### 27.2. Exit status vẫn quan trọng

Một child có thể in text rồi trả nonzero. Với giá trị cấu hình quan trọng, phải kiểm tra status trước khi tin output:

```sh
if captured=$(/bin/sh -c 'printf %s "ok"; exit 0'); then
    printf 'accepted=<%s>\n' "$captured"
else
    printf '%s\n' 'child failed' >&2
fi
```

Không biến kết quả thành shell code bằng `eval`.

## 28. Bài kiểm tra mô hình với hai child song song

Nếu P tạo hai child C1 và C2 từ cùng một environment P tại các thời điểm khác nhau:

```text
P LAB_TRACE=P1
    +-- spawn C1: gets P1
    +-- P changes LAB_TRACE=P2
    +-- spawn C2: gets P2
```

C1 không nhận P2 tự động. Nếu C1 thay `LAB_TRACE=C1`, điều đó không biến environment của C2 thành C1.

### 28.1. Đừng dựa vào thứ tự scheduling

Hai child chạy concurrent có thể in stdout theo thứ tự khác nhau. Khi test, cần đánh dấu `stage`, `request-id` và sử dụng kênh đồng bộ, không đoán C1 luôn in trước C2.

### 28.2. Cần thiết khi thiết kế worker pools

Worker process được tạo trước lúc config thay có thể giữ config cũ, trong khi worker mới nhận config mới. Vì vậy một “hot configuration update” ở parent không tương đương cập nhật environment của toàn bộ worker pool.

Muốn áp dụng thay đổi nhất quán, cần thiết kế restart/reload hoặc IPC protocol rõ ràng.

## 29. Phản ví dụ: biến được export nhưng grandchild vẫn không có

Nếu C dùng launcher cung cấp **environment riêng** để tạo G (ví dụ `env -i`, ProcessStartInfo.Environment đã clear hoặc một sandbox launcher allowlist), một biến của C dù được export vẫn có thể **không đến G**.

Mô hình đúng:

```text
G.environment = environment được C/launcher cung cấp tại spawn
```

Không phải:

```text
G.environment = mọi biến từng xuất hiện trong C, bất kể launch options
```

### 29.1. Các cách môi trường bị thay trên đường đi

- `env -i` hoặc `env -u` khi utility hỗ trợ.
- Docker/Kubernetes container env specification.
- systemd `Environment`/`UnsetEnvironment` hoặc service manager policy.
- CI runner tạo environment riêng cho từng step.
- PowerShell/.NET `ProcessStartInfo.Environment`.
- Windows CreateProcess với environment block tường minh.
- `sudo`/privileged launcher với `env_reset`/`secure_path` theo policy.

Không coi mất biến là bug shell cho tới khi xác định **launcher có chủ động lọc** hay không.

## 30. Hệ điều hành và case sensitivity của tên biến

Trên nhiều Unix-like systems, environment keys **phân biệt chữ hoa–thường**:

```text
LAB_TRACE
lab_trace
```

có thể là hai keys khác nhau.

Trên Windows, environment variable lookup trong những API thông dụng thường **không phân biệt case**. Truyền hai keys chỉ khác case có thể không giữ được như trên Linux.

### 30.1. Quy tắc thực hành portable

- Dùng tên uppercase ASCII như `LAB_TRACE`.
- Không định nghĩa hai biến chỉ khác chữ hoa–thường.
- Không dựa vào thứ tự duyệt environment dictionary.
- Không giả định mọi variable có thể chứa byte NUL.
- Không đo character count bằng length của byte stream nếu input có Unicode.

### 30.2. Tránh lỗi so sánh do giá trị khác encoding

Một environment value có thể chứa Unicode nhưng terminal/log render sai. Trước khi kết luận “biến không kế thừa”, kiểm tra **presence và code points/bytes theo encoding contract**, không chỉ nhìn font.

## 31. Biến rỗng, biến unset và khác biệt theo phiên bản

**Missing** và **present-empty** có thể tạo kết quả giống nhau khi chỉ dùng `${VAR:-default}` hoặc `if defined` trong CMD. Để phân biệt:

- POSIX shell: `${VAR+x}` trả marker khi set, kể cả empty.
- POSIX shell: `${VAR:-default}` gộp unset và empty.
- POSIX shell: `${VAR-default}` chỉ default khi unset.
- PowerShell: phải xét phiên bản/OS/environment provider, nếu cần dùng process APIs test presence.
- CMD: `set "VAR="` thường remove; `if defined` không kiểm tra validity của giá trị.

### 31.1. Bài thử chỉ dùng giá trị giả

Mục đích của bài là **quan sát inheritance**, không viết một validator. Tuy vậy, khi một grandchild báo “không có biến”, phải phân biệt:

1. Key thật sự không được truyền.
2. Key có nhưng value rỗng.
3. Key đã bị startup script hoặc launcher xóa.
4. Key có value khác do overridden.
5. Process đang in nhầm một biến tên tương tự.

## 32. Startup files: trạng thái đo được có thể bị thay trước mã chính

Một shell con có thể tự đọc startup files hoặc được parent cung cấp environment khác:

- Bash non-interactive có `BASH_ENV` theo mode.
- zsh có `.zshenv` và các profile tương ứng.
- PowerShell có `$PROFILE` nếu không tắt và host/mode áp dụng.
- CMD có AutoRun registry commands khi invocation phù hợp.
- SSH remote shell có startup/login rules riêng.

### 32.1. Vì sao lab phải có startup hạn chế?

Nếu startup file tự làm `LAB_TRACE=other`, output C/G không còn thể hiện quy tắc inheritance đơn thuần. Trong PowerShell, `-NoProfile` và CMD `/D` giảm hai nguồn biến thiên. Trong POSIX lab dùng `/bin/sh` noninteractive với path xác định; còn tùy implementation, launcher có thể có startup hooks riêng.

### 32.2. Không sửa profile để “đảm bảo test pass”

Nếu output khác, xác minh đúng shell/version/startup trước. Không chỉnh `~/.profile`, `.bashrc`, `$PROFILE` hay registry để áp đặt kết quả lên máy dùng chung.

## 33. Quan sát trong SSH: hai thế hệ trên host từ xa

Một lệnh:

```text
local shell -> ssh client -> remote server -> remote shell -> remote program
```

không phải một chuỗi process tree đơn giản duy nhất trên **một máy**. Local SSH client và remote server nằm ở host khác; environment không tự được sao chép nguyên xi qua network.

### 33.1. Ngộ nhận thường gặp

Local shell có `LAB_TRACE=P1`; người dùng SSH vào remote rồi nghĩ remote shell chắc chắn thấy biến đó. SSH thường truyền **một tập biến được cấu hình/cho phép**, không mặc định mọi local variable.

### 33.2. Đúng cách kiểm thử

- Xác định `AcceptEnv`/`SendEnv` và SSH server policy khi được phép.
- Trên remote, chạy lab **nội bộ remote host** để đo C → G.
- Không in environment có secrets lên SSH log.
- Không dùng một command string từ input chưa tin cậy.
- Phân biệt local shell parsing và remote shell parsing.

### 33.3. SSH và sudo có thể cắt đường kế thừa

Remote shell gọi `sudo`, `su`, container exec hoặc scheduler có thể tạo environment khác. Khi grandchild không thấy biến, kiểm tra **mỗi ranh giới launcher**, không chỉ `export` ở local host.

## 34. Quan sát trong cron/systemd/Task Scheduler

Trong automation, chuỗi có thể là:

```text
Scheduler / service manager
      |
      +-- job shell process
              |
              +-- helper child
                      |
                      +-- grandchild program
```

### 34.1. Cron

Cron thường cung cấp environment khác terminal interactive. `.bashrc` không mặc định luôn được đọc; shell của cron có thể là `/bin/sh`.

Chẩn đoán `LAB_TRACE` trên cron cần biết **SHELL, PATH, HOME, user, CWD** và chính xác job gọi executable nào. Một biến chỉ được gán trong terminal của người dùng không tự đi vào job cron được tạo bởi daemon khác.

### 34.2. systemd

Service manager có thể tạo process với environment do unit/manager quy định. `ExecStart` không bắt buộc đi qua một shell. Nếu service trực tiếp gọi app, không có nơi `export` trong `.bashrc` để kế thừa.

### 34.3. Windows Task Scheduler

Task Action có thể gọi `cmd.exe`, `powershell.exe` hoặc `pwsh.exe`, dưới account khác và working directory khác. Đặt `$env:LAB_TRACE` trong một PowerShell terminal hiện tại không sửa environment của một task do scheduler khởi chạy độc lập sau đó.

### 34.4. Không sửa scheduler thật trong lab

Để so sánh, dùng một test job/sandbox thuộc quyền của bạn hoặc mô phỏng launcher bằng process con ở phần 5/11/14. Không cài cron/task hoặc restart service production chỉ để thấy biến môi trường.

## 35. Containers và CI: môi trường được thiết lập theo bước

Trong container, runtime tạo **environment ban đầu** cho process entrypoint. Child của entrypoint thường kế thừa nó, trừ khi launcher ghi đè.

### 35.1. Dockerfile ENV và process runtime

```dockerfile
# Chỉ minh họa thiết lập key demo trong image:
ENV LAB_TRACE=P1
```

`ENV` đặt cấu hình ở image/container layer theo Docker semantics; không phải một lệnh `export` đang chạy ngược thời gian trong mọi process đã khởi tạo.

Khi container chạy, process có thể thay `$LAB_TRACE`/`$env:LAB_TRACE` rồi spawn children. Các process đã tồn tại khác không tự nhận thay đổi.

### 35.2. Container entrypoint khác `docker exec`

`docker exec ... sh` tạo một process **mới**, thường với environment do runtime quy định cho exec context. Nó không tự mô phỏng chính xác mọi thay đổi environment mà PID 1 đã làm **sau khi PID 1 khởi động**.

Vì thế chạy `printenv` bằng `docker exec` rồi kết luận PID 1 hiện có cùng values có thể sai.

### 35.3. CI step boundary

Hai CI steps có thể chạy trong các shell/process khác nhau, dù trên cùng runner:

```text
step A: export LAB_TRACE=P1
step B: echo "$LAB_TRACE"
```

Nếu runner tạo process mới cho từng step và không có cơ chế persistence chính thức, B có thể không nhận biến A đã export. **Một bước không tự là parent process của bước kế tiếp**.

CI providers có cơ chế riêng để truyền values giữa steps/jobs: environment files, outputs, artifacts, variables/secret stores. Dùng **contract của provider**, không tưởng `export` ở step A có thể sửa environment của CI runner đã chạy.

## 36. Process tree và trust boundary

Một parent có secrets trong environment thường có thể truyền những secrets đó xuống children. Đây là **hậu quả bảo mật** của inheritance:

```text
CI deploy runner (secret present)
       |
       +-- build script from untrusted PR
                |
                +-- arbitrary grandchild
```

Nếu job chạy mã chưa tin cậy với secrets, child/grandchild có thể đọc những keys mà OS/launcher truyền. Environment **không phải** secret vault an toàn khỏi chính process nhận nó.

### 36.1. Nguyên tắc giảm nguy cơ

- Không cấp production secrets cho PR/untrusted build steps.
- Khi launch một tool không cần token, tạo environment allowlist.
- Không in `env`, `printenv`, `Get-ChildItem Env:` hoặc `set` ra log công khai.
- Tránh tracing như `set -x` với token trong arguments/env.
- Kiểm soát executable path và quyền ghi PATH directories.
- Xoay/thu hồi credentials theo policy nếu phát hiện đã bị lộ.
- Không dùng test inheritance với secrets thật.

### 36.2. Environment riêng vẫn không phải sandbox

Nếu một child không nhận token, nó vẫn có thể đọc các file do account được phép truy cập. Bảo vệ secrets cần kết hợp filesystem permissions, account isolation, network policy và process sandbox phù hợp.

## 37. Khi nào nên dùng environment, argv, file hoặc IPC?

| Mục tiêu | Cơ chế thường phù hợp | Lý do |
| --- | --- | --- |
| Cấu hình startup ổn định | Env/CLI/config file. | Dễ khai báo trong launcher, kiểm thử được. |
| Truyền argument cho một lệnh | Argv tách phần tử. | Bảo toàn ranh giới, giảm shell parsing. |
| Truyền lượng data lớn hoặc binary | File/pipe/protocol bytes. | Environment không dành cho data lớn/binary. |
| Child trả kết quả cho parent | stdout/pipe/IPC + exit status. | Có đường trả dữ liệu chủ động. |
| Cập nhật cấu hình long-running worker | IPC/reload protocol/service config. | Env snapshot không tự đồng bộ. |
| Secrets | Secret manager/secure handles theo platform. | Env chỉ có thể là một phần cơ chế, không phải vault. |

### 37.1. Không lưu arbitrary binary trong environment

Các process environment APIs thông dụng sử dụng strings và không cho embedded NUL theo cách một byte stream cho phép. Nếu cần gửi bytes tùy ý hoặc file lớn, dùng channel được thiết kế cho dữ liệu nhị phân.

## 38. Quy trình chẩn đoán khi grandchild không thấy biến

```mermaid
flowchart TD
    A["G không thấy biến"] --> B["P có key/value trước spawn C?"]
    B --> C["Biến đã export hoặc dùng $env: / set?"]
    C --> D["Launcher P→C có lọc/override environment?"]
    D --> E["C có nhận giá trị khi khởi động?"]
    E --> F["C có unset/đổi biến trước spawn G?"]
    F --> G["Launcher C→G có lọc/override environment?"]
    G --> H["G đọc đúng key, đúng OS/case, đúng process?"]
    H --> I["So status/output và sửa đúng cạnh"]
```

### 38.1. Checklist điều tra có thể lặp lại

1. Đọc **launcher invocation** thật thay vì suy từ tên terminal.
2. Ghi environment key demo/đã redacted tại P trước spawn C.
3. Phân biệt shell-local với exported environment.
4. Ghi PIDs/time markers nếu được phép.
5. Quan sát C ngay khi khởi động.
6. Xác định C có thay hoặc unset key không.
7. Quan sát C ngay trước spawn G.
8. Xác định G có nhận environment riêng do wrapper cấp không.
9. So shell/OS/version và case sensitivity.
10. Kiểm tra startup profiles và scheduler/container policies.
11. Thu stdout/stderr/exit codes, không đoán từ log một dòng.
12. Reproduce trong sandbox và thêm regression test.

### 38.2. Không dùng câu “biến đã export” để khép sự cố

`export` ở P là điều kiện cho nhiều POSIX shells truyền biến khi gọi child, nhưng **không bắt buộc mọi launcher/API downstream giữ key đó**. Khi G thiếu biến, tìm đúng cạnh P→C hoặc C→G.

## 39. Phân biệt inheritance với file `.env` và config manager

Một file `.env` là **dữ liệu trên đĩa** theo format/tool cụ thể; bản thân OS không tự nạp file đó cho mọi process.

- `source .env` trong POSIX shell là **thực thi mã shell**; chỉ dùng với file tin cậy.
- Một dotenv parser có thể đọc key/value theo quy tắc riêng.
- Một process nhận biến do launcher nạp từ file; child kế thừa nếu launcher truyền.
- Thay file `.env` sau khi C đã spawn không tự cập nhật environment C.
- Nếu application reload file ở mỗi request, đó là **đường dữ liệu riêng**, không phải environment inheritance.

Không gọi `source` file chưa tin cậy chỉ để “bảo đảm child thấy biến”; hãy dùng loader/validation phù hợp với format dữ liệu và quyền.

## 40. Các lỗi thường gặp và cách kiểm chứng

| Triệu chứng | Giả thuyết đầu tiên | Cách kiểm chứng an toàn |
| --- | --- | --- |
| C không thấy key P khai báo | P chưa export hoặc launcher lọc. | `${VAR+x}` ở P và C, inspect launcher. |
| G thấy giá trị P cũ thay vì C mới | C sửa shell-local khác key hoặc sửa sau spawn. | In state C ngay trước G. |
| P vẫn giữ P1 sau C sửa C2 | **Hành vi đúng**. | So `parent-before`/`parent-after`. |
| G không thấy biến shell-local C | **Hành vi đúng** khi chưa export. | Export trong lab đối chứng. |
| G thấy biến CMD mới từ C | `set` thay environment của C. | So bảng CMD ở phần 14. |
| PowerShell child thấy profile function nhưng G không | Profile/runspace/module scope, không phải env. | `-NoProfile`, xem `$PSVersionTable`. |
| CI step B thiếu biến step A | Steps không là parent-child chain. | Xem cơ chế outputs/environment files của runner. |
| SSH remote thiếu biến local | SSH transport không chuyển mọi env keys. | Kiểm tra SendEnv/AcceptEnv policy. |
| Docker exec cho giá trị khác PID 1 | Exec là process mới, không đọc env runtime bị PID 1 sửa. | Quan sát đúng process và launcher. |
| CMD `call` cho kết quả khó hiểu | Chưa tạo process mới. | Dùng `cmd /D /C` và quan sát process boundary. |
| Empty bị coi như unset | Shell/API/version đặc thù. | Test presence riêng ở đúng runtime. |
| Biến xuất hiện ở case khác | Windows vs Unix key rules. | Dùng tên uppercase thống nhất. |

## 41. Câu hỏi tự kiểm tra trước khi xem đáp án

Với chuỗi P→C→G, hãy tự trả lời:

1. Nếu P export `LAB_TRACE=P1`, C nhận gì tại startup?
2. Nếu C đổi thành C2 rồi export, G nhận gì?
3. Nếu C `unset LAB_TRACE`, P còn giữ P1 không?
4. Nếu C tạo `LAB_PRIVATE=x` mà không export, G có key không?
5. Nếu P đổi thành P3 **sau khi C đã spawn**, C có tự nhận P3 không?
6. Nếu P tạo C1, rồi đổi P2 và tạo C2, hai children giống nhau không?
7. Một CMD `call :label` có phải process mới không?
8. `setlocal` trong CMD có ngăn child kế thừa biến đang set không?
9. `$script:Local` trong PowerShell có tự xuất hiện thành `$env:Local` trong child không?
10. SSH chuyển local environment sang remote theo quy tắc nào?
11. Có thể dùng stdout để child đề nghị P cập nhật biến không?
12. Khi CI step A export biến, step B có luôn thấy nó không?

Hãy đối chiếu với output của lab thay vì ghi nhớ một câu khẩu hiệu.

## 42. Đáp án giải thích cho bộ câu hỏi nhanh

| Câu | Ý chính cần có |
| --- | --- |
| 1 | C nhận P1 nếu launcher truyền environment P như dự kiến. |
| 2 | G nhận C2 vì spawn G sau khi C sửa/export. |
| 3 | P vẫn giữ P1; C không tự viết ngược environment P. |
| 4 | Không; biến shell-local chưa export không vào env cho G. |
| 5 | Không tự động; C đã có snapshot riêng. |
| 6 | Không nhất thiết; C1 nhận P1, C2 nhận P2 nếu không override. |
| 7 | Không; đó là CMD subroutine trong process hiện tại. |
| 8 | Không; `setlocal` không chặn inheritance tới process mới khi phạm vi còn hiệu lực. |
| 9 | Không; PowerShell scope variable không tự biến thành OS environment key. |
| 10 | Theo SSH protocol/server/client config, không copy tất cả. |
| 11 | Có thể; P đọc output và chủ động gán biến sau khi kiểm tra. |
| 12 | Không; cần provider-specific persistence/outputs giữa steps. |

Các đáp án giả định script/launcher không chủ động cung cấp environment riêng khác với P/C; phần 29 đã giải thích ngoại lệ.

## 43. Bộ bài thực hành A–Z

### Bài A — Vẽ process tree

Vẽ sơ đồ P→C→G bằng ba ô. Viết vào từng ô hai giá trị `LAB_TRACE` và `LAB_REMOVE` trước/sau khi C sửa. Đánh dấu chính xác thời điểm spawn.

### Bài B — Dự đoán output POSIX

Không chạy ngay: dự đoán đủ sáu dòng `stage=` của file `env-generations.sh`, bỏ qua PID. Sau khi chạy, so sánh từng cột.

### Bài C — Shell-local không export

Bỏ `export LAB_TRACE` ở P. Vì sao `child-before` khác? Khôi phục lại rồi thêm `export LAB_PRIVATE` ở C; G thay đổi thế nào?

### Bài D — Hai thế hệ không phải hai children

P lần lượt tạo C1 và C2 với values P1/P2. Vì sao đây không phải cùng đồ thị P→C→G? Viết một sơ đồ và giải thích.

### Bài E — One-shot assignment

Thử `LAB_TRACE=one-shot /bin/sh -c ...` trong subshell đã export `LAB_TRACE=outer`. Child và parent in gì?

### Bài F — Unset trong child

Cho C xóa `LAB_REMOVE` và G đọc nó. Vì sao P sau C vẫn có `parent-value`? Điều gì xảy ra nếu P cũng unset trước khi tạo C?

### Bài G — Kế thừa một biến rỗng

Trên POSIX shell, tạo key present-empty và kiểm tra `${LAB_VALUE+x}` trong P và child. Vì sao `${LAB_VALUE:-fallback}` có thể che sự khác biệt?

### Bài H — CWD và file script

Gọi `sh ./env-generations.sh` từ một thư mục khác nhưng script path tương đối sai. Đó là lỗi environment inheritance hay lỗi working directory/relative path? Sửa bằng cách xác định script path.

### Bài I — `printenv` chỉ thấy exported

Trong POSIX shell, tạo `LAB_LOCAL=x` chưa export và `LAB_EXPORTED=y` đã export. Dùng `printf` trong parent và một child `sh -c` để so.

### Bài J — PID và Bash subshell

Đo PID trong P, C, G. Vì sao Bash `$$` có thể gây nhầm khi code nằm trong `( ... )`? Phân biệt `$$` và `$BASHPID` trong Bash.

### Bài K — Shell functions không là process mới

Tạo một function trong shell của bạn thay `LAB_TRACE` trong **subshell thử nghiệm**. So với child `sh -c` thay biến, behavior của parent khác thế nào?

### Bài L — stdout không phải environment tự lan ngược

Cho child in `C2` và P capture qua command substitution, rồi P chủ động gán `LAB_TRACE=C2`. Phân biệt hai bước IPC và assignment.

### Bài M — Exit status của child

Cho grandchild trả status 7 thay vì 0 trong bản sao lab, quan sát child và parent xử lý thế nào. Vì sao không dùng pipeline `| cat` để khẳng định status gốc?

### Bài N — PowerShell `$env:` và `$script:`

Trong PowerShell 7+, tạo `$env:LAB_TRACE=P1` và `$script:ChildLocal=x`; tạo child `pwsh`. Child nhìn thấy gì và tại sao? Không dot-source file lab.

### Bài O — PowerShell child đổi biến

Sử dụng lab PowerShell, dự đoán `parent-after` và `grandchild`. Vì sao `-NoProfile` không ngăn kế thừa `LAB_TRACE`?

### Bài P — PowerShell executable path

Tại sao lab dùng `Join-Path $PSHOME ...` thay vì gọi `pwsh` từ PATH ở mỗi thế hệ? Những rủi ro nào vẫn còn dù path là tuyệt đối?

### Bài Q — PowerShell `ProcessStartInfo`

Thiết kế một child test có environment `LAB_TRACE=override`, không thay P. G sẽ nhận gì nếu C không sửa, và gì nếu C lại đặt C2 trước khi spawn?

### Bài R — CMD `setlocal`

Trong Windows CMD, `setlocal` giúp gì cho session P? Có chặn grandchild thấy `LAB_CHILD_ONLY` được C `set` không? Giải thích bằng bảng expected.

### Bài S — CMD `call` vs `cmd /C`

Thay lời gọi tạo C bằng `call` trong một bản sao. Vì sao output có thể đánh lừa? Làm sao chứng minh có/không có process mới?

### Bài T — CMD delayed expansion

Một biến chứa `!` và batch bật delayed expansion. Vì sao kết quả in có thể khác dữ liệu ban đầu? Khi đo inheritance, cần bảo đảm parser không làm biến đổi payload ra sao?

### Bài U — Windows vs Linux key case

Trên một OS, thử keys `LAB_TRACE` và `lab_trace` bằng một launcher do bạn kiểm soát. Vì sao không thể mặc định hai keys riêng biệt trên Windows?

### Bài V — SSH boundary

Local shell export `LAB_TRACE=P1` rồi gọi SSH remote command. Vì sao remote không nhất thiết nhận P1? Kể các nguồn cấu hình SSH environment.

### Bài W — CI steps

Step A export `LAB_TRACE=P1`, step B dùng shell process mới. Hãy chỉ ra khi nào B không thấy biến và cơ chế persistence chính thức có thể giải quyết thế nào.

### Bài X — Container `docker exec`

Một container app đổi `LAB_TRACE` sau startup; `docker exec sh` thấy giá trị cũ. Tại sao đây chưa chắc là bug inheritance? Process exec được tạo từ context nào?

### Bài Y — Secrets và child processes

Một job có deploy credential trong environment rồi chạy một helper không đáng tin. Giải thích grandchild có thể biết credential thế nào. Thiết kế allowlist environment và account least privilege cho helper.

### Bài Z — Dự án tổng hợp hai thế hệ

Thiết kế bộ kiểm thử tự động trên **một** OS bạn chọn:

1. Ghi rõ P, C, G và launcher paths.
2. P thiết lập key nonempty có giá trị P1 và một key sẽ bị xóa.
3. C assert đã nhận đúng P1 và key thứ hai.
4. C sửa P1→C2, xóa key thứ hai, thêm một key chỉ-local nếu shell cho phép.
5. G assert nhận đúng C2 và key thứ hai absent.
6. P sau khi C thoát assert vẫn giữ P1 và key thứ hai.
7. Assert process boundary hoặc PIDs theo OS phù hợp.
8. Capture exit status trước khi format stdout.
9. Đừng in bất kỳ secret hoặc environment dump.
10. Tạo một ca negative bằng cách bỏ export hoặc override env tại launcher.
11. Thêm test empty vs unset nếu runtime hỗ trợ.
12. Thử trong terminal rồi so với CI/scheduler không có profile.
13. Viết báo cáo phân biệt giả định, quan sát và nguyên nhân.

**Tiêu chí PASS:** không chỉ “thấy vài dòng text”, mà phải chứng minh được **hai lần kế thừa có điều kiện**, **thay đổi trong child không ảnh hưởng ngược tới parent**, và **vai trò của exported environment so với biến chỉ nằm trong shell/runspace**.

## 44. Mẫu báo cáo thực hành

Một báo cáo ngắn nên có:

| Trường | Ví dụ thông tin |
| --- | --- |
| OS, phiên bản shell | Linux + `/bin/sh` (implementation được xác minh), hoặc Windows + PowerShell 7. |
| Cách chạy | `sh ./env-generations.sh` / `pwsh -File ...` / CMD batch. |
| Process tree | P→C→G, có PID nếu hệ cho phép quan sát. |
| Trạng thái trước spawn | P có TRACE=P1; REMOVE=parent-value. |
| Thay đổi ở C | TRACE=C2, REMOVE absent, local marker. |
| G quan sát | TRACE=C2, REMOVE absent, local marker tùy shell. |
| P sau khi C thoát | TRACE=P1, REMOVE=parent-value. |
| Exit status | 0 nếu tất cả kiểm tra đạt. |
| Bằng chứng | Output redacted/marker demo và assertions. |
| Giới hạn | OS-specific semantics, startup/launcher/environment filtering. |

### 44.1. Phân biệt quan sát với giả thuyết

Viết:

> “Grandchild in `LAB_TRACE=C2`; vì child đã đổi và xuất biến trước khi spawn, kết quả phù hợp với việc G nhận environment C tại lúc tạo.”

Tránh viết:

> “Mọi process đều chia sẻ environment và grandchild gửi thay đổi ngược về terminal.”

Hai kết luận này khác nhau về mô hình tiến trình; chỉ câu đầu phù hợp bằng chứng của lab.

## 45. Thang tự đánh giá

| Tiêu chí | Chưa đạt | Đạt | Vững |
| --- | --- | --- | --- |
| Vẽ P→C→G | Nhầm function/subroutine với process. | Phân biệt đủ ba process. | Giải thích snapshot tại mỗi cạnh. |
| Biến đã export | Không dự đoán được G. | Dự đoán P1→C2. | Chỉ ra launcher override ngoại lệ. |
| Biến chưa export | Nghĩ mọi biến đều kế thừa. | Biết G không nhận. | So sánh POSIX, PowerShell và CMD. |
| Thay đổi ở C | Nghĩ P bị đổi. | Chứng minh P giữ P1. | Phân biệt stdout/IPC là chiều ngược chủ động. |
| Test harness | Chỉ nhìn output. | Assert stage/value và exit code. | Có negative tests, tránh PID cố định và secret leak. |
| Đa nền tảng | Dùng chung syntax Bash cho mọi OS. | Chọn lab đúng nền tảng. | Giải thích PowerShell/CMD differences. |
| Bảo mật | Dùng PATH/secrets thật. | Dùng marker giả và process riêng. | Thiết kế env allowlist cho untrusted child. |

## 46. Checklist hoàn thành bài

- [ ] Đã chọn một interpreter/OS và xác minh version.
- [ ] Script được lưu trong thư mục thử do mình sở hữu.
- [ ] Không dùng biến PATH/secret thật.
- [ ] Không chạy script từ nguồn không tin cậy với quyền cao.
- [ ] Đã vẽ đúng P→C→G, không nhầm với hai child song song.
- [ ] P thiết lập giá trị P1 và export/đưa vào environment.
- [ ] C nhận P1 tại startup.
- [ ] C đổi thành C2 trước khi spawn G.
- [ ] G nhận C2.
- [ ] C unset một key và G không có key đó.
- [ ] P sau C vẫn giữ P1 và key đã bị xóa ở C.
- [ ] Đã test biến shell-local/unexported khi nền tảng hỗ trợ.
- [ ] Đã giải thích CMD `setlocal` và vì sao `call` không tạo process.
- [ ] Đã phân biệt PowerShell `$env:` với `$script:`/`$local:`.
- [ ] Đã so exit status, không để pipeline che lỗi.
- [ ] Đã dùng data giả, không dump toàn environment.
- [ ] Đã nhận biết ảnh hưởng của startup files, CI/SSH/container launchers.
- [ ] Đã ghi báo cáo quan sát và giới hạn kết luận.

**Kết quả cần đạt:** người học không còn hiểu sai rằng export là “chia sẻ biến giữa mọi tiến trình”; có thể chứng minh bằng hai cạnh spawn rằng **grandchild nhận environment do child cung cấp tại thời điểm được tạo**, còn **parent không tự bị sửa bởi child**; phân biệt shell variable và exported environment trong POSIX/Bash, `$env:` và runspace variable trong PowerShell, `set`/`setlocal`/`cmd /C` trong CMD; biết kiểm tra exit code, sử dụng dữ liệu giả, xử lý các ngoại lệ do launcher, profile, SSH, container và CI, và xây bài kiểm thử tái lập được mà không làm thay đổi cấu hình hệ thống.
