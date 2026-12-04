# Chạy cùng công việc với môi trường tối thiểu và trong CI

> **Chương:** Thực hành
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script chạy đúng trên máy phát triển nhưng thất bại trong CI không nhất thiết là do CI lỗi. Trong terminal, script có thể vô tình dựa vào `PATH` do `.bashrc` thêm, thư mục hiện hành đang ở project root, venv được kích hoạt, locale quen thuộc, `HOME` có sẵn file cấu hình, token đã được export, hoặc utility được cài ngầm. CI runner bắt đầu từ một process tree khác; những giả định đó không còn đúng. Ngược lại, có thể CI PASS nhưng máy sạch không chạy được vì CI image đã có quá nhiều dependencies không được khai báo.

Mục tiêu của bài thực hành là **chạy cùng một công việc, cùng đầu vào, cùng hợp đồng kết quả, trong hai bối cảnh**: (1) local với environment được cố ý giới hạn và (2) CI với toolchain được chỉ rõ. Chúng ta sẽ không sao chép toàn bộ biến môi trường của laptop lên CI, không đổ secrets vào logs, cũng không ép mọi hệ điều hành dùng cùng một câu lệnh. Thay vào đó, ta thiết kế interface nhỏ, kiểm soát process launch, stdin/stdout/stderr, cwd, code và exit status. Khi cần chạy đa nền tảng, sử dụng adapter phù hợp POSIX sh, Bash, PowerShell hoặc runtime API nhưng giữ **cùng các tiêu chí chấp nhận**.

Toàn bộ ví dụ dùng dữ liệu giả, xử lý chuỗi hoặc file tạm do bài lab tự tạo. **Không cần `sudo`, không sửa PATH persistent, không restart service và không xóa dữ liệu dự án.** Các ví dụ workflow YAML là mẫu tham khảo để hiểu cấu trúc CI; cần đối chiếu phiên bản runner/action và policy của tổ chức trước khi đem dùng thực tế.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Viết **hợp đồng công việc** gồm input, output, exit code và side effects.
2. Xác định environment nào thực sự cần thiết, environment nào chỉ tình cờ tồn tại.
3. Phân biệt môi trường shell cha với environment của child process.
4. Dùng `env -i` có kiểm chứng để tạo environment giới hạn trên các POSIX-like systems hỗ trợ.
5. Phân biệt **môi trường tối thiểu** với **môi trường rỗng** và với sandbox bảo mật.
6. Chốt executable/interpreter, không phụ thuộc shell interactive.
7. Sử dụng `PATH` được giới hạn và xem command lookup thực tế.
8. Không dựa vào biến `HOME`, `PWD`, `USER`, `SHELL`, `TMPDIR` nếu chưa có contract.
9. Kiểm soát `LC_ALL`, encoding và timezone khi đầu ra phụ thuộc chúng.
10. Thiết kế input qua stdin, arguments hoặc file fixture theo mục đích.
11. Viết POSIX sh script không vô ý cần Bash features.
12. Giữ nguyên boundaries của arguments và dữ liệu có spaces/backslashes.
13. Xác minh kết quả bằng output **và** exit status.
14. Không để `tee`, pipeline hoặc wrapper che lỗi.
15. Chạy lại cùng test dưới một CI runner với cấu hình khai báo.
16. Phân biệt runner image, shell dùng cho `run`, toolchain và container.
17. Thiết kế test không phụ thuộc network, dữ liệu riêng tư hoặc tài khoản cá nhân.
18. Cố định tool versions và ghi nhận nguồn biến thiên.
19. Thiết kế test với cả success, empty input và failure injection.
20. Dùng Python `subprocess.run(env=..., cwd=...)` để dựng child context khi cần đa nền tảng.
21. Hiểu vì sao PowerShell/Windows không nên sao chép nguyên cú pháp `env -i`.
22. Không truyền secret từ host/CI vào child không cần sử dụng.
23. Phân biệt reproducibility với security hardening và isolation.
24. Tạo ma trận local/CI có các tiêu chí tương đương nhưng adapter khác.
25. Phân loại lỗi do thiếu environment, shell, filesystem, dependency hay logic.
26. Ghi logs/chẩn đoán vừa đủ, không dump toàn bộ environment.
27. Dùng checklist để chuẩn hóa bài thực hành tự động hóa trong dự án.
28. Biết khi nào cần test bằng container hoặc service identity thực thay vì chỉ local.

## 2. “Cùng công việc” nghĩa là gì?

Một bài kiểm tra tốt không yêu cầu local và CI có cùng hostname, user name, absolute path hoặc số PID. Nó yêu cầu **các thuộc tính có ý nghĩa nghiệp vụ** giống nhau.

Giả sử ứng dụng là một bộ đếm bản ghi. Công việc nhận text từ stdin, bỏ qua dòng trống, đếm số dòng không trống và in đúng một dòng kết quả:

```text
Input:
alpha
beta

gamma

Expected output:
records=3
```

Cùng công việc nghĩa là với input tương đương:

- Cùng quy tắc đếm dòng.
- Cùng định dạng output.
- Cùng định nghĩa lỗi.
- Không ghi file hay gọi network khi nghiệp vụ không cần.
- Kết quả không phụ thuộc vị trí checkout.
- Cùng version/script revision được kiểm.
- Không vô tình đọc config trong home của người chạy.

**Ta so hành vi có thể đo được, không ép hai môi trường giống hệt về mọi biến.**

## 3. Hợp đồng của bài toán xuyên suốt

| Trường | Hợp đồng |
| --- | --- |
| Tên nhiệm vụ | `count-records` |
| Interpreter | POSIX-compatible `sh` |
| Input | stdin, mỗi dòng là một record; dòng rỗng bị bỏ qua |
| Output thành công | stdout đúng `records=N` rồi newline |
| stderr thành công | Rỗng trong fixture chuẩn |
| Exit thành công | `0` |
| Side effects | Không tạo/xóa file, không gọi mạng |
| Dữ liệu | Text mẫu; không secrets |
| CWD | Không được ảnh hưởng đến kết quả |
| Biến bắt buộc | Không có biến nghiệp vụ bắt buộc |
| Tool bên ngoài | Không cần thêm CLI ngoài interpreter để chạy phần xử lý |
| Locale | Chọn locale cố định trong test khi cần ổn định |
| Điều kiện giới hạn | Số bản ghi phải phù hợp giới hạn integer của shell đích |

Bài học dùng **dòng rỗng** theo nghĩa không có ký tự nào trước newline. Dòng chứa spaces/tabs **không** được coi là rỗng; đây là quyết định rõ của hợp đồng. Nếu nghiệp vụ muốn bỏ dòng chỉ có whitespace, cần viết logic khác và bổ sung test.

## 4. Cấu trúc project mẫu

Cấu trúc giả định, không phải yêu cầu tạo thêm tệp ngoài bài đang được giao:

```text
sample-project/
├── scripts/
│   └── count-records.sh
├── tests/
│   └── count-records-tests.sh
└── .github/
    └── workflows/
        └── verify.yml
```

`count-records.sh` là source chính; `count-records-tests.sh` là test runner minh họa; `verify.yml` là ví dụ tích hợp CI. Trong bài, các đoạn code thể hiện nội dung mẫu để người học tự dựng trong workspace an toàn **do mình kiểm soát**.

Không nhầm **file source** với **runtime working directory**. CI checkout có thể đặt code ở `/home/runner/...`, container dưới `/workspace`, Windows dưới `D:\...`; interface stdin/out không cần biết absolute path.

## 5. Sơ đồ luồng local và CI

```mermaid
flowchart TD
    A["Hợp đồng count-records\ninput/output/status"] --> B["Fixture text cố định"]
    B --> C["Local launcher\nenv giới hạn"]
    B --> D["CI launcher\nenv được khai báo"]
    C --> E["Đúng POSIX sh parser\ncount-records.sh"]
    D --> E
    E --> F["stdout, stderr,\nexit status"]
    F --> G{"So expected output\nvà code 0?"}
    G -->|Không| H["Report failure\nvà context đã redact"]
    G -->|Có| I["PASS: hợp đồng được thỏa\nở context đã test"]
```

Trong thực tế hai launcher chạy **hai lần riêng**, không phải dùng chung một process. Sơ đồ nhấn mạnh hai phía phải cùng chạy *một source revision và một input contract* trước khi kết quả được đem so.

## 6. Môi trường tối thiểu là một thiết kế có mục đích

Environment tối thiểu không nhất thiết là environment có **0 biến**. Nó là tập biến vừa đủ cho công việc và hệ điều hành/runtime.

Ví dụ:

```text
PATH=/usr/bin:/bin
LC_ALL=C
HOME=/tmp/an-isolated-lab-home
```

Có thể thích hợp trong một bài POSIX-like shell, nhưng không phải universal. Windows có thể cần `SystemRoot`, `WINDIR` và các thông số process/loader khác; macOS, containers và shells có cách tìm executable khác. Một ứng dụng cần certificate store hoặc timezone có thể có tập tối thiểu khác.

### Quy tắc

- Bắt đầu từ **requirements**, không copy tất cả biến từ laptop.
- Giữ giá trị explicit khi chúng ảnh hưởng kết quả.
- Không hard-code home/root production.
- Không cố xóa những biến hệ thống mà target OS bắt buộc để launch.
- Tối thiểu hóa **quyền và secrets** độc lập với số lượng env keys.
- Chạy phép thử để biết một biến có thật sự cần hay không.

## 7. Process inheritance: điều local thường che mất

Một shell interactive có thể đã chạy startup files:

```text
Terminal launcher
    └── Bash interactive: PATH đã được profile mở rộng
          └── ./scripts/count-records.sh
```

CI có thể là:

```text
CI runner
    └── noninteractive shell: PATH do image/runner cấp
          └── /bin/sh scripts/count-records.sh
```

Công việc nên chọn interpreter rõ để tránh phụ thuộc shell interactive của parent. Một biến được `export` trong terminal A không thể cập nhật ngược environment của CI service, IDE hoặc process đã chạy.

**Đo môi trường tại child thực**, không kết luận từ terminal đã chạy thành công.

## 8. Viết source POSIX sh hoàn chỉnh

Nội dung `scripts/count-records.sh`:

```sh
#!/bin/sh
# Count non-empty text records from standard input.
# Output: records=N, followed by one newline.
# No external commands, file writes or network I/O.

set -eu

count=0

while IFS= read -r line || [ -n "$line" ]; do
    if [ -n "$line" ]; then
        count=$((count + 1))
    fi
done

printf 'records=%s\n' "$count"
```

### Vì sao cách viết này phù hợp mục tiêu?

- `#!/bin/sh`: ghi đúng interpreter contract.
- `set -eu`: giúp phát hiện một số lỗi/biến chưa thiết lập, nhưng không thay error handling.
- `IFS= read -r`: giữ spaces/backslashes trong dữ liệu dòng.
- `|| [ -n "$line" ]`: xử lý record cuối **không có newline**.
- Không dùng pipeline vào vòng `while`, tránh chuyện count thay đổi trong subshell của một số shells.
- `count=$((count + 1))`: arithmetic expansion POSIX sh.
- `printf` thường là shell builtin, không cần `echo -e`, `awk`, `wc`, `sed`.
- Không phụ thuộc file tương đối, HOME hoặc các tool từ PATH.
- Với input nhỏ trong lab, integer overflow/size/resource exhaustion không phải vấn đề; dữ liệu production vẫn cần giới hạn.

**Lưu ý:** Vòng lặp lấy dữ liệu từ stdin nên người học cần cấp input khi chạy; script không tự đọc file ở home.

## 9. Xử lý record cuối không kết thúc newline

Một fixture:

```text
alpha
beta
```

có thể được lưu mà không có newline cuối file. Nếu chỉ dùng:

```sh
while IFS= read -r line; do
    ...
done
```

vòng lặp có thể không xử lý record cuối khi `read` nhận EOF và trả nonzero dù biến `line` được gán phần dữ liệu cuối.

Đoạn:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    ...
done
```

đã xét trường hợp đó. Tuy nhiên input là **text theo dòng**, không phải arbitrary binary; NUL bytes hoặc malformed encoding nằm ngoài hợp đồng. Cần giao thức khác nếu muốn xử lý binary hoặc filenames tùy ý.

## 10. Các ca đầu vào nền tảng

| Input biểu diễn | Số record mong đợi | Vì sao |
| --- | ---: | --- |
| `alpha\nbeta\n` | 2 | Hai dòng không rỗng. |
| `alpha\n\nbeta\n` | 2 | Bỏ dòng rỗng. |
| `alpha\nbeta` | 2 | Bắt record cuối không newline. |
| `\n\n` | 0 | Chỉ có dòng rỗng. |
| Input hoàn toàn rỗng | 0 | Không có dòng. |
| `  \n` | 1 | Spaces không đồng nghĩa dòng rỗng. |
| `a\\b\n` | 1 | Backslash giữ nguyên; không ảnh hưởng count. |
| `x y\n` | 1 | Spaces nằm trong cùng một record. |

`\n` trong bảng là ký hiệu mô tả newline, `\\` biểu diễn một dấu backslash literal; khi dùng shell `printf`, cần chú ý rules cho format string. Nếu ứng dụng thực nhận CRLF, byte `\r` có thể trở thành một phần record; hãy khai báo policy CRLF và test riêng thay vì cho rằng POSIX `read` tự bỏ `\r`.

## 11. Chạy local với môi trường hiện tại trước

Trong một POSIX-like shell, sau khi tự tạo `scripts/count-records.sh`:

```sh
printf 'alpha\nbeta\n\ngamma\n' |
    /bin/sh ./scripts/count-records.sh
```

Đầu ra mong đợi:

```text
records=3
```

Đây là **baseline** trong môi trường hiện tại, chưa chứng minh tính độc lập với user profile hoặc PATH. Nó hữu ích để xác nhận script source và input/output trước khi áp minimal environment.

### Cần ghi nhận

- Exit status của shell thực thi script.
- Stdout chính xác.
- Stderr không có lỗi.
- Interpreter `/bin/sh` tồn tại ở target.
- Không có output thừa từ shell startup/wrapper.

## 12. Khởi chạy với `env -i` ở hệ hỗ trợ

Trên nhiều Unix-like distributions, utility `env` có option `-i` để bắt đầu child với environment rỗng, rồi chỉ thêm biến được chỉ định:

```sh
printf 'alpha\nbeta\n\ngamma\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        /bin/sh ./scripts/count-records.sh
```

Kết quả mong đợi vẫn:

```text
records=3
```

### Giới hạn cần nhớ

- Kiểm rằng utility `env` của target hỗ trợ `-i`; đừng suy tất cả platforms có cùng options.
- `/bin/sh` là path trên POSIX-like target, không phải Windows PowerShell/CMD.
- `env` executable được shell cha tìm qua PATH trước khi child environment được xây. Nếu cần chốt provenance, dùng path đã xác minh.
- Pipeline status mặc định có thể chỉ phản ánh stage cuối; producer là fixture `printf` cố định trong lab, nhưng pipeline production cần quản lý lỗi cả các stage.
- Trong command này, HOME chưa được đặt; bài `count-records` không cần nó.
- Environment rỗng không có nghĩa system process bị sandbox hoàn toàn.

**Không dùng `env -i` để “kiểm bảo mật” rồi kết luận process không thể truy cập file/network.**

## 13. Kiểm tra cú pháp trước smoke test

Đối với source POSIX sh:

```sh
/bin/sh -n ./scripts/count-records.sh
```

Khi target có dash hoặc BusyBox ash, cần kiểm đúng parser/image tương ứng. Lint thêm nếu toolchain có ShellCheck:

```sh
shellcheck -s sh ./scripts/count-records.sh
```

### Phân biệt

- Parser PASS không chứng minh output `records=N`.
- ShellCheck PASS không bảo đảm input binary/CRLF hoặc permissions.
- Tool không có trên runner là lỗi môi trường test, không được bỏ qua nếu là required gate.
- Không gọi `bash` chỉ vì developer dùng Bash nếu contract ghi POSIX sh.
- Chạy test thực thi trên fixture **sau** khi static validation đạt.

## 14. So output và exit status

Một mẫu harness POSIX sh, chạy tại project root:

```sh
#!/bin/sh

set -eu

if actual=$(printf 'alpha\nbeta\n\ngamma\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
    /bin/sh ./scripts/count-records.sh); then
    :
else
    printf 'FAIL: count-records execution returned nonzero\n' >&2
    exit 1
fi

expected='records=3'

if [ "$actual" = "$expected" ]; then
    printf 'PASS: output matches\n'
else
    printf 'FAIL: expected <%s>, got <%s>\n' \
        "$expected" "$actual" >&2
    exit 1
fi
```

### Vì sao không chỉ so stdout?

Một process có thể in đúng `records=3` nhưng sau đó báo lỗi/thoát nonzero. Ngược lại, process có thể exit `0` nhưng in thêm debug text gây hỏng interface. **Phải kiểm cả status và output.**

### Giới hạn harness

Command substitution loại bỏ trailing newlines trong stdout. Vì hợp đồng yêu cầu một newline, phép so chuỗi **không phát hiện thiếu/thừa newline cuối**. Nếu newline là điều kiện strict, cần so byte bằng cơ chế fixture/temporary files hoặc ngôn ngữ hỗ trợ bytes. Harness ví dụ kiểm phần nội dung text và status, không tuyên bố kiểm toàn bộ byte-level contract.

## 15. Khi cần kiểm byte-for-byte, hãy ghi rõ

Một bản kiểm nghiêm ngặt có thể so:

```text
stdout bytes = 72 65 63 6f 72 64 73 3d 33 0a
```

Đó là UTF-8/ASCII của `records=3` kèm newline duy nhất.

### Cách làm

- Trong Python, dùng `subprocess.run(..., stdout=PIPE)` để so `result.stdout` dạng bytes.
- Trong CI có sẵn Bash/POSIX tools, có thể ghi expected/actual vào **temp workspace riêng** rồi dùng `cmp`, kiểm byte count.
- Tránh dùng command substitution nếu cần bảo toàn trailing newlines và NUL bytes.
- Không dùng `echo` làm byte-exact fixture vì options/escaping khác implementations.
- Khi so text, chốt encoding và newline policy.
- Không đưa data bí mật vào assertion failure logs.

## 16. Vì sao `printf` được chọn thay vì `echo -e`?

Một số shells/tools diễn giải `echo` khác nhau khi data bắt đầu bằng `-n` hoặc chứa backslashes. `printf` cho phép cố định **format string**:

```sh
printf 'alpha\nbeta\n'
```

Không nên đưa user input làm format string:

```sh
# Không nên làm:
# printf "$untrusted_input"
```

Thay vào đó:

```sh
printf '%s\n' "$untrusted_input"
```

Trong bài, input fixture nằm ở literal format do người viết kiểm soát. Với input từ file/user, dùng argument format `'%s'`, không đổi data thành formatting language.

## 17. `PATH` tối thiểu không đồng nghĩa `PATH` trống

`PATH` là danh sách directories mà nhiều shells/process-launch APIs dùng khi tìm executable. Một số workflows có thể đặt:

```text
PATH=/usr/bin:/bin
```

để không vô tình chọn tool cài trong user home.

### Điều phải kiểm

- `/bin/sh` có tồn tại trong target image?
- `env` executable có được tìm ra **trước khi đổi environment**?
- Script có gọi command ngoài không?
- Tool trong `/usr/bin`/`/bin` có cùng implementation/behavior không?
- Nếu PATH trống, child có fallback command search path theo runtime không?
- Với macOS/Homebrew/BusyBox, paths khác có thể là cần thiết.
- Trên Windows, không áp cú pháp colon-separated PATH.

**Cách an toàn hơn khi cần reproducibility:** gọi absolute executable path đã xác minh hoặc pin toolchain image, không chỉ dựa vào cùng một chuỗi PATH.

## 18. `HOME` và cấu hình cá nhân: dependency ẩn

Nhiều CLI đọc dotfiles trong `$HOME`: Git config, cloud profiles, language version managers, shell startup scripts.

Một bài toán nhỏ không cần HOME nên **không đọc config trong HOME**. Nhưng công việc khác có thể cần thư mục writable cho cache.

### Khi buộc phải cấp HOME

- Dùng thư mục tạm **do test quản lý**, không dùng HOME của người chạy.
- Cấp permission phù hợp, không chia sẻ với untrusted jobs.
- Không copy credentials từ home thật vào temp home.
- Xác định app có cần XDG_CONFIG_HOME/XDG_CACHE_HOME hoặc profile paths khác không.
- Khi dùng Python TemporaryDirectory, context manager có cơ chế cleanup của chính thư mục nó tạo.
- Trên Windows, process còn có `%USERPROFILE%`, `%APPDATA%` và profile-dependent APIs.

**HOME không phải đường dẫn “vô hại” để truyền ngầm vào mọi test.**

## 19. `PWD` và thư mục làm việc là hai lớp khác nhau

`PWD` là biến shell thường dùng để biểu diễn working directory, nhưng không thay được việc hệ điều hành giữ current directory cho process.

Ví dụ:

```sh
env -i PWD=/tmp /bin/sh -c 'pwd'
```

Kết quả không nhất thiết là `/tmp`: child nhận cwd từ launcher theo process API, không phải từ một giá trị `PWD` tùy ý.

### Quy tắc

- Với shell, `cd` hoặc launcher `cwd` quyết định process cwd.
- Với `systemd`, dùng `WorkingDirectory=` khi phù hợp.
- Với IDE/CI, dùng run/task working-directory settings.
- Với Python `subprocess.run`, dùng tham số `cwd=...`.
- Không suy `PWD` hoặc vị trí file source chính là project root.
- Ưu tiên input qua stdin/absolute config path nếu công việc không cần cwd.

## 20. Locale và encoding: cố định điều cần cố định

Các biến thường gặp:

```text
LANG
LC_ALL
LC_CTYPE
TZ
```

`LC_ALL=C` giúp nhiều utility POSIX có behavior text/byte ổn định với fixture ASCII. Nhưng **không phải quy tắc chung cho ứng dụng Unicode**.

### Trong bài này

- Output chỉ có ký tự ASCII.
- Dòng được phân biệt bằng newline; text chứa Unicode vẫn có thể được đọc nguyên dạng trong giới hạn shell.
- Không sort hoặc regex theo locale.
- Nếu đổi sang ứng dụng xử lý tiếng Việt, cần contract encoding và locale phù hợp, thay vì ép `LC_ALL=C`.

**Không tạo nhiều biến chỉ để “đầy đủ”; chỉ chốt biến ảnh hưởng kết quả hoặc runtime requirements.**

## 21. Timezone, thời gian và randomness

Một tác vụ đọc timestamp hiện tại có thể cho output khác nhau giữa local và CI dù code đúng.

### Nếu nhiệm vụ cần tái hiện

- Inject clock qua tham số/test fixture thay vì gọi “now” không kiểm soát.
- Chuẩn hóa timezone (ví dụ UTC) nếu phù hợp nghiệp vụ.
- Chốt output format (`YYYY-MM-DD` nhưng kiểm library/locale semantics).
- Seed PRNG nếu test logic cần determinism; không dùng seeded PRNG để mô phỏng cryptographic secrets.
- Không so elapsed milliseconds exact trong CI có tải khác nhau.
- Tách deterministic tests khỏi timing/performance tests.

Bài `count-records` **không dùng clock hoặc randomness**, vì đó là cách đơn giản nhất để loại bỏ dependencies không cần thiết.

## 22. Inputs và fixtures không được phụ thuộc tài khoản cá nhân

Không nên thiết kế test đọc:

```text
/home/alice/project/orders.csv
C:\Users\Alice\Documents\sample.csv
```

Vì đường dẫn đó không tồn tại trong CI/runner khác.

### Lựa chọn

- Fixture text nhỏ nhúng trong test.
- File fixture version-controlled và không chứa secrets, với path từ checkout/workspace.
- Input được tạo trong temp directory duy nhất.
- Stub/mock cho network/service APIs.
- Synthetic data có schema tương ứng production nhưng không chứa PII.
- Các trường hợp lỗi có chủ đích để kiểm nonzero exit.

**Một bài lab có kết quả tái hiện phải độc lập với dữ liệu cá nhân của người học.**

## 23. Môi trường tối thiểu không đồng nghĩa an toàn bảo mật

`env -i` thường ngăn phần lớn biến môi trường kế thừa, nhưng process vẫn có thể:

- Đọc những file mà user account có quyền.
- Kết nối network nếu không có sandbox.
- Dùng system calls theo quyền hiện hành.
- Truy cập cwd/mounted volumes.
- Khởi tạo child processes.
- Đọc secrets từ file config/credential helper hoặc service metadata nếu có.
- Được cấp các file descriptors đang mở từ parent, tùy launch API.

### Cần phân biệt

| Mục tiêu | Cơ chế phù hợp |
| --- | --- |
| Loại các biến env ngoài hợp đồng | Environment allowlist. |
| Hạn chế tool version | Toolchain pinning/image digest. |
| Hạn chế file access | Account permissions, mounts, sandbox. |
| Chặn network | Container/network policy hoặc isolation tương ứng. |
| Chặn secrets | Không cấp secret và áp identity least privilege. |
| Chống process resource exhaustion | Timeouts, quotas, resource limits. |

**Environment hygiene là một lớp phòng vệ; nó không thay OS sandbox.**

## 24. Giới hạn tài nguyên của bài thực hành

Một script chỉ đọc stdin cũng có thể chạy rất lâu nếu input không kết thúc hoặc lớn vô hạn.

### Trong test

- Fixture phải nhỏ và cố định.
- Test runner có timeout (CI job timeout hoặc subprocess timeout).
- Nếu nhận input từ network, phải có byte/record limit.
- Tránh subprocess chờ interactive prompt.
- Đóng stdin hoặc cấp EOF rõ ràng.
- Không cấp secrets/admin privileges cho tests.
- Nếu process bị timeout, xem đó là **fail/unknown** chứ không phải PASS.

Vòng đếm đơn giản không giới hạn số bytes; trong production, phải thêm giới hạn và error handling phù hợp nguồn dữ liệu.

## 25. Bảng nguyên nhân khác biệt local và CI

| Khác biệt | Triệu chứng | Hướng xác minh |
| --- | --- | --- |
| Shell khác | Bash array fail dưới `sh`. | Exact interpreter/version tại entrypoint. |
| PATH khác | Tool not found/version sai. | Selected executable, không dump toàn PATH. |
| CWD khác | File tương đối không tìm thấy. | `pwd`/runtime cwd ở child. |
| HOME khác | Config/credentials thiếu. | Home/config lookup policy. |
| Locale khác | Sort/regex/date khác. | `LANG`, `LC_ALL`, fixture. |
| Timezone khác | Timestamp lệch. | UTC/TZ contract. |
| User khác | Permission denied. | Effective identity, ACL/mount. |
| Container khác | Tool có trên host, thiếu trong image. | In-container toolchain. |
| Stdin/TTY khác | Prompt treo/EOF. | Input contract và noninteractive mode. |
| Secret không cấp | Auth fail. | Secret provider/set-unset redacted. |
| Network khác | API/DNS/TLS fail. | Network namespace/CA/proxy. |
| Runner image cập nhật | Mới lỗi sau update. | Image/tool versions/digest. |
| Line endings khác | Shebang/parse lỗi. | Encoding, LF/CRLF và checkout settings. |
| CPU/arch khác | Binary không chạy. | Architecture/ABI. |
| Working tree khác | File chưa commit thiếu trong CI. | Checkout revision và artifact manifest. |
| Cache khác | Dùng package cũ. | Cache key/version lock. |

**Bắt đầu bằng phép đo đúng process và giả thuyết nhỏ; đừng sửa global PATH, chmod hàng loạt hoặc tắt TLS theo cảm tính.**

## 26. Chọn nguồn công việc: cùng revision trong local và CI

Một test local chạy file chưa lưu hoặc file đã sửa khác commit có thể cho kết quả khác CI dù mọi env variables giống nhau.

### Cần ghi lại

- Commit/revision của source.
- Hash hoặc version của interpreter/toolchain.
- Phiên bản test fixture/expected output.
- Image/runner identity khi kiểm trên CI.
- CWD và file source thực được execute.
- Có generated files chưa commit hoặc bị cache không?
- Entry point có được trỏ đúng thư mục checkout không?

**Không so một bản local chưa commit với bản CI từ commit trước rồi kết luận environment gây lỗi.** Đầu tiên phải xác minh source revision.

## 27. Thiết kế CI gate: syntax, smoke và artifact

Một workflow tối giản có ba lớp:

```text
1. Checkout đúng source.
2. Chạy /bin/sh -n và static checks được quy định.
3. Chạy cùng stdin fixture, so stdout/stderr/exit status.
```

Điểm cần chú ý:

- Nếu thiếu interpreter hoặc required checker, **fail**, không skip.
- Nếu syntax PASS nhưng output sai, **fail**.
- Nếu output đúng nhưng process exit nonzero, **fail**.
- Nếu stderr có error ngoài dự kiến, ghi nhận và fail theo contract.
- Nếu cần lưu logs, chỉ lưu dữ liệu giả, không export secrets.
- Nếu job timeout, không được giả định PASS.
- Nếu dùng `set -e`, vẫn cần hiểu exceptions trong `if`, pipelines và functions.

## 28. Ví dụ GitHub Actions minh họa

Một workflow YAML tham khảo cho Linux runner:

```yaml
name: minimal-environment-smoke

on:
  push:
  pull_request:

jobs:
  count-records:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - name: Syntax check
        shell: bash
        run: /bin/sh -n scripts/count-records.sh
      - name: Isolated smoke test
        shell: bash
        run: |
          set -euo pipefail
          if actual="$(
            printf 'alpha\nbeta\n\ngamma\n' |
            env -i PATH=/usr/bin:/bin LC_ALL=C \
              /bin/sh scripts/count-records.sh
          )"; then
            test "$actual" = 'records=3'
          else
            echo 'Process failed' >&2
            exit 1
          fi
```

### Cách đọc

- Đây là **mẫu để học**, không phải bảo đảm image/action version được tổ chức cho phép.
- `ubuntu-24.04` là nhãn hosted runner cụ thể, nhưng image còn có thể được cập nhật; yêu cầu pin chặt hơn có thể cần container digest/self-hosted image.
- `actions/checkout@v4` là ví dụ tham chiếu theo major tag. Trong CI cần đánh giá action/version hiện được hỗ trợ và **pin commit SHA** khi policy yêu cầu để giảm thay đổi ngoài ý định.
- Step shell được chỉ định Bash để sử dụng `set -euo pipefail`; **script đích** vẫn chạy bằng `/bin/sh`.
- `env -i` được kỳ vọng có trên runner được chọn; nếu target không hỗ trợ cần kiểm capability hoặc dùng subprocess harness.
- Mẫu chỉ kiểm nội dung stdout sau command substitution; để kiểm bytes và stderr chặt chẽ dùng harness ở phần sau.
- Không cấp secrets cho job này, chỉ cần checkout mã và chạy fixture giả.

## 29. Không copy cả shell từ local lên runner

Một số người làm:

```text
Local:
  interactive Bash → aliases + functions + nvm hook

CI:
  Bash with startup profiles disabled
```

Cách thử sai là thêm vào CI:

```sh
. ~/.bashrc
```

### Rủi ro

- Runner có thể không có `.bashrc`.
- File có thể in banners vào stdout.
- Nhiều commands chỉ chạy khi có TTY.
- Startup file có thể `cd`, đổi PATH hoặc đọc secrets.
- Config có thể khác giữa runner images/containers.
- Bài test chạy được nhưng dependency ẩn chưa được khai báo.

**Chỉnh công việc để không phụ thuộc interactive profile**, hoặc cấu hình toolchain rõ trong CI setup step.

## 30. Phân biệt CI job environment và isolated child environment

Một CI job có thể cần nhiều biến để hoạt động:

```text
GITHUB_WORKSPACE / CI_PROJECT_DIR
checkout/auth-related variables
runner temp directories
tool-cache paths
job metadata
```

Điều đó **không có nghĩa** ứng dụng `count-records` cần nhận mọi biến.

### Mô hình

```text
CI runner environment (cần cho orchestration)
    └── test harness (biết checkout path)
          └── child env allowlist + explicit argv/stdin
                └── count-records
```

**Tối thiểu hóa env của child được test**, không nhất thiết xóa mọi biến runner mà pipeline cần để thực hiện checkout, logging và cleanup.

## 31. CI checkout path không nhất thiết là cwd của child

Trong workflow mẫu, step `run` có working directory theo CI defaults, nhưng một child có thể được tạo với cwd khác.

### Nguyên tắc

- Với script không đọc file, cwd không được ảnh hưởng output.
- Với fixture files, dùng đường dẫn gắn với checkout hoặc path argument explicit.
- Tránh hard-code `/home/runner/work/...` trong source.
- Khi test hermetic, `cwd` là **thư mục tạm riêng** để phát hiện dependency vào project cwd.
- Khi chạy shell script bằng relative path và đổi cwd, phải đưa path script absolute/đã resolve trước.

**Cố đổi cwd trong test là một cách tốt để tìm dependency ẩn, nhưng không được khiến file nguồn không còn được tìm thấy.**

## 32. Python harness: so stdout theo bytes

Nếu project có Python 3 được quản lý trong test toolchain, có thể dùng harness để kiểm byte-exact output. Mẫu POSIX-like:

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

script = Path("scripts/count-records.sh").resolve(strict=True)
input_bytes = b"alpha\nbeta\n\ngamma\n"
expected = b"records=3\n"

with TemporaryDirectory(prefix="minenv-") as directory:
    child_env = {
        "PATH": "/usr/bin:/bin",
        "LC_ALL": "C",
        "HOME": directory,
        "TMPDIR": directory,
        "TZ": "UTC",
    }

    result = subprocess.run(
        ["/bin/sh", str(script)],
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=directory,
        env=child_env,
        timeout=5,
        check=False,
    )

    assert result.returncode == 0, (
        f"exit status {result.returncode}"
    )
    assert result.stdout == expected, "stdout bytes differ"
    assert result.stderr == b"", "unexpected stderr"

print("PASS: exact output and exit status")
```

### Điều harness đã kiểm

- Cung cấp môi trường child **do caller dựng**, không truyền nguyên environment parent.
- Cấp stdin đã biết và EOF khi bytes đã được gửi.
- Chạy `/bin/sh` bằng absolute path.
- CWD không phải project root.
- So stdout bytes gồm newline cuối.
- Kiểm stderr và exit status.
- Timeout giúp phát hiện tool treo.
- `TemporaryDirectory` tạo/dọn đúng directory thử nghiệm do Python quản lý.

### Giới hạn

- Đây là harness **POSIX-like**; Windows không mặc định có `/bin/sh`.
- Python harness chạy bằng interpreter riêng có sẵn, không chứng minh code chạy trên mọi Python version.
- Nếu `TemporaryDirectory` cleanup lỗi (file bị giữ open/permission), cần xử lý failure, không im lặng coi PASS.
- Không chạy harness từ một working directory sai rồi tự suy source path; `Path(...).resolve(strict=True)` phải tìm được file.
- Test với input bytes khác hay source revision khác cần thêm fixtures.
- Không in raw captured stderr nếu nó có thể chứa secret trong bài thật.

## 33. `subprocess.run(env=...)` khác sửa `os.environ`

Trong Python:

```python
subprocess.run(
    ["/bin/sh", "/path/to/script.sh"],
    env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
    check=True,
)
```

đặt env của child theo mapping được truyền, **không cần sửa toàn bộ** `os.environ` của Python parent.

### Đừng nhầm

- `env=None`: child thường kế thừa environment của Python process.
- `env={}`: yêu cầu environment trống ở mức API, nhưng OS/runtime có thể cần biến nền tảng; một số chương trình không chạy được.
- `env={"PATH": ...}`: chỉ chọn các keys đưa vào mapping, phù hợp khi child không cần các biến khác.
- `cwd=...`: quyết định cwd độc lập với `PWD` env variable.
- `shell=False` mặc định cho danh sách argv; tránh ghép input thành command string.
- `check=True` có thể raise exception khi exit nonzero; `check=False` cho phép tự phân loại status.
- `timeout` có ích để giới hạn process treo, nhưng phải xử lý và không coi timeout là PASS.

**Dùng process API khi cần truyền argv/env/cwd có cấu trúc và test nhiều biến thể.**

## 34. Cẩn trọng với Windows khi tạo environment quá nhỏ

Trên Windows, một child có thể cần một số biến hệ thống và launcher behavior phụ thuộc Win32/CRT/.NET. Vì vậy một harness cố chạy:

```python
subprocess.run(["pwsh", "-File", "script.ps1"], env={})
```

không thể được coi là ví dụ portable đảm bảo chạy.

### Khi test Windows

1. Chốt đường dẫn **executable** `pwsh.exe` hoặc `powershell.exe` được quản lý.
2. Dùng absolute path trong `subprocess.run` thay vì phụ thuộc PATH rỗng.
3. Giữ các biến nền tảng **cần thiết và đã xác minh**, như `SystemRoot` khi applicable.
4. Dùng temp directory cho `TEMP`/`TMP` nếu app cần.
5. Không truyền token, cloud creds, profile-specific paths nếu test không cần.
6. Chọn `cwd` có thật.
7. Đặt `-NoProfile` và `-NonInteractive` khi phù hợp.
8. So stdout/stderr/exit status, không chỉ đo `${env:PATH}`.
9. Thử trên đúng Windows build/PowerShell version.
10. Không tự chỉnh Machine/User PATH persistent.

**Mục tiêu là environment allowlist phù hợp OS, không phải áp nguyên mô hình Unix sang Windows.**

## 35. PowerShell: cùng bài toán bằng `.ps1`

Để minh họa **cùng hợp đồng input/output** khi Windows runner không có POSIX sh, một bản PowerShell được viết riêng:

```powershell
# scripts/count-records.ps1
# Read standard input until EOF; count non-empty lines.
$count = 0

while ($true) {
    $line = [Console]::In.ReadLine()

    if ($null -eq $line) {
        break
    }

    if ($line.Length -gt 0) {
        $count++
    }
}

[Console]::Out.WriteLine("records=$count")
```

### Chạy trong PowerShell có `pwsh` được quản lý

```powershell
'alpha', 'beta', '', 'gamma' |
    pwsh -NoProfile -NonInteractive -File ./scripts/count-records.ps1
```

### Giới hạn quan trọng

- PowerShell pipeline có cách truyền input tới native process khác shell POSIX, đặc biệt với arrays/text/newline; nếu cần byte-exact, dùng test harness với `stdin` bytes từ process API.
- PowerShell script là **adapter source khác** nhưng tuân cùng hợp đồng; đây không còn là “cùng một script file”.
- `.NET Console.In.ReadLine` có text decoding/newline rules riêng theo process/platform; fixture ASCII là phạm vi thử ban đầu.
- Bản PowerShell có thể bị execution policy/launch restrictions tùy host; không bypass tùy tiện.
- Không dùng PowerShell `Get-Content` trên một path hard-code để giả lập stdin nếu hợp đồng công việc định nghĩa stdin.

## 36. Đừng đánh đồng “cùng công việc” với “cùng source code” đa nền tảng

Hai lựa chọn kiến trúc:

**Lựa chọn A — Cùng source:** chạy `count-records.sh` trên Linux và macOS, hoặc Windows runner có POSIX-compatible environment được quản lý. Đây là cách test code identity giống nhau.

**Lựa chọn B — Cùng contract:** POSIX sh trên Unix, PowerShell script trên Windows. Source khác nhau, nhưng input/output/status contract và fixtures tương đương.

### Cần ghi vào báo cáo

- Source file/commit nào được kiểm?
- Runtime/interpreter phiên bản nào?
- Test matrix là same-source hay same-contract?
- Fixture encoding và newline có giống không?
- Mỗi adapter có xử lý EOF/blank lines giống nhau không?
- Có ngôn ngữ nào silently xử lý CRLF khác không?
- Có chính sách bảo trì/test cả hai adapters không?

**Không gọi hai implementations khác nhau là “cùng binary/script”**, dù chúng có cùng nghiệp vụ.

## 37. PowerShell: không phụ thuộc profile

Một PowerShell interactive có thể đọc profile và thêm aliases, functions, PATH. CI run thường nên chọn phiên khởi động rõ:

```powershell
pwsh -NoProfile -NonInteractive -File ./scripts/count-records.ps1
```

Nếu cần pipeline host trên Windows, `powershell.exe` (Windows PowerShell) và `pwsh` (PowerShell 7+) có parser/runtime/encoding khác. Ghi rõ minimum version.

### Chẩn đoán

- `$PSVersionTable.PSVersion` trong process đúng.
- Path executable từ `Get-Command pwsh`.
- Script được launch bằng `-File` hay dot-source?
- Working directory của CI/IDE task.
- Nếu app cần env khác, thêm qua runner/job/process API.
- Có profile/module import vô tình làm output thêm text không?

**Không source `$PROFILE` để làm môi trường kiểm tối thiểu giống terminal.**

## 38. PowerShell environment: Process, User và Machine

Trên Windows/PowerShell có các scope thường dùng:

```powershell
[Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
[Environment]::GetEnvironmentVariable('APP_MODE', 'User')
[Environment]::GetEnvironmentVariable('APP_MODE', 'Machine')
```

### Đọc đúng

- Process scope là môi trường hiện tại.
- User/Machine scopes phản ánh cấu hình persisted theo OS rules; không bảo đảm mọi running process đã được cập nhật.
- Một CI service account có User scope khác developer.
- Không in giá trị của env keys nhạy cảm chỉ để chẩn đoán.
- `setx` và `[Environment]::SetEnvironmentVariable` ở persisted scopes có tác dụng thay cấu hình lâu dài; không dùng trong lab.
- Kịch bản minimum-env nên tạo child block có kiểm soát, không sửa global Windows environment.

## 39. `env -i` không phải một chuẩn script Windows

Trên Windows native CMD/PowerShell, không có guarantee utility `env` theo cú pháp Unix:

```sh
env -i VAR=VALUE command
```

Một runner Windows có thể có Git Bash/MSYS/WSL, nhưng đó là **môi trường bổ sung** và command resolution/paths khác nhau.

### Đúng hơn

- Với PowerShell, tạo child bằng API/.NET hoặc Python `subprocess` với environment mapping phù hợp.
- Với CI runner, dùng job/step-level `env` configuration chính thức.
- Với POSIX sh script, chọn Linux/macOS/container runner thật có shell tương ứng.
- Với cross-platform app, dùng runtime library như Python, Node hoặc .NET để điều khiển child env.
- Không coi `set VAR=value` trong CMD là environment sandbox cho toàn máy.

## 40. GitHub Actions: job env và step env có scopes khác nhau

CI workflow có thể có cấu trúc:

```yaml
jobs:
  smoke:
    runs-on: ubuntu-24.04
    env:
      APP_MODE: test
    steps:
      - name: Step-only marker
        env:
          LAB_ONLY: yes
        run: |
          printf 'running test\n'
```

### Phân biệt

- Job `env` có phạm vi job theo CI engine.
- Step `env` có phạm vi step.
- Các steps thường được runner khởi chạy trong shells/processes riêng; `export` trong step trước không tự trở thành process env của step sau.
- Workflow expression interpolation và shell `$VAR` expansion là **hai tầng parse khác nhau**.
- Giá trị YAML `yes` có thể bị diễn giải kiểu dữ liệu tùy YAML version/parser; khi mục tiêu là chuỗi, nên quote rõ `"yes"` nếu dùng cấu hình thật.
- Metadata CI và secrets không được xem là input nghiệp vụ nếu contract không cần.

**Ưu tiên built-in CI environment APIs; không tự phát minh cơ chế truyền biến giữa steps bằng shell profile.**

## 41. Ví dụ GitLab CI với shell script cùng contract

Một ví dụ minh họa, giả sử runner image có `/bin/sh`, `env -i`, `printf` và toolchain tương ứng:

```yaml
stages:
  - test

check-count-records:
  stage: test
  image: alpine:3.21
  script:
    - /bin/sh -n scripts/count-records.sh
    - |
      actual="$(
        printf 'alpha\nbeta\n\ngamma\n' |
        env -i PATH=/usr/bin:/bin LC_ALL=C \
          /bin/sh scripts/count-records.sh
      )"
      test "$actual" = "records=3"
```

### Điều kiện

- Image tag ở đây là ví dụ; để chốt môi trường chặt hơn cần digest hoặc image được team quản lý.
- Trước khi dùng, xác minh implementation `env` trong image có hỗ trợ `-i`.
- Runner shell có thể không mặc định bật `pipefail`; với fixture đơn giản ổn để demo, nhưng gate sản xuất cần capture đầy đủ exit statuses.
- Nếu step script được tạo bởi CI wrapper, cách CI engine handle nonzero exit cần được kiểm.
- Mẫu chưa kiểm stderr/byte-exact newline; có thể dùng Python harness hoặc lưu actual/expected trong temp artifacts.
- Không cho jobs này credentials hay network permissions không cần.

## 42. Giữ đúng status khi dùng pipelines

Trong POSIX shell, một pipeline:

```sh
producer | consumer
```

thường có exit status của command cuối. Nếu producer fail, consumer vẫn có thể thành công và pipeline báo `0`.

### Điều cần kiểm

- Production pipeline có cần error propagation cho mọi stage?
- Shell mục tiêu có hỗ trợ `pipefail` không?
- CI runner có dùng Bash hay `sh`?
- Có dùng `tee` để log rồi che checker failure không?
- Output của producer có dữ liệu lỗi bị consumer coi là input hợp lệ không?
- Có cần split stages và capture từng status?

Bash có `set -o pipefail` trên các phiên hỗ trợ, còn POSIX sh portable không nên giả định option này tồn tại. Trong Python harness, truyền input bằng `input=...` thay vì pipeline để giảm số stage cần theo dõi.

## 43. Output normalization: đừng “normalize” hết lỗi

Một số harness làm:

```sh
actual=$(job | tr -d '\r\n')
```

rồi so với expected. Điều đó có thể xóa mọi newlines, khiến output sai cấu trúc bị coi đúng.

### Phương pháp tốt hơn

- Nếu hợp đồng là bytes: so bytes.
- Nếu hợp đồng là JSON: parse JSON rồi so cấu trúc, nhưng vẫn kiểm stderr/exit status.
- Nếu hợp đồng cho phép `\r\n` hoặc `\n`: normalize **chính xác** quy tắc được khai báo.
- Không `strip()` mọi whitespace nếu spaces có ý nghĩa.
- Không lọc stderr và tuyên bố không có error.
- Không để text encoding default khác nhau làm so sai.
- Chỉ dùng snapshot/golden files được version-control theo review.

**Một quality gate tốt không nên đạt nhờ xóa bớt bằng chứng lỗi.**

## 44. Cảnh báo về `stderr`: không luôn là thất bại

Một CLI có thể in warning vào stderr nhưng exit `0` và output đúng; một CLI khác có thể in error vào stdout và exit nonzero.

Trong bài `count-records`, hợp đồng quy định `stderr` rỗng. Nhưng đối với tool ngoài:

- Ghi rõ stderr policy cho từng công việc.
- Luôn xem exit status.
- Không mặc định stderr không rỗng tức fail ở mọi CLI.
- Không mặc định stderr rỗng tức success.
- Giữ diagnostic logs có redaction.
- Không để `2>/dev/null` che lỗi chỉ để CI xanh.
- Khi so bytes, tránh in nội dung secret vào error messages.

## 45. Version pinning: chốt gì để tái hiện?

Một job CI phụ thuộc:

```text
OS/runner image
shell/interpreter executable
interpreter version
external utilities
dependency lockfiles
runtime configuration
fixture data
source revision
```

### Mức độ pinning

- OS/runner label cụ thể giúp giảm biến thiên nhưng không tuyệt đối.
- Container image digest có thể chốt filesystem/userland image; host kernel/runner vẫn có biến thiên.
- Dependency lockfile/hashes chốt package resolution theo tool ecosystem.
- Hosted CI action pinned SHA mạnh hơn major tags có thể di chuyển.
- Absolute executable path xác định binary location nhưng không tự chốt version nội dung.
- Logging tool versions/digests khi test giúp tái hiện failures.
- Không giữ version có lỗ hổng mãi; pin là cơ chế **nâng cấp có kiểm soát**, không phải ngừng cập nhật.

## 46. Cache và dependency state làm CI “nhớ” môi trường cũ

Một pipeline có thể dùng caches:

```text
pip cache
npm cache
Gradle daemon/cache
tool version manager cache
Docker layers
test result cache
```

### Các lỗi phổ biến

- Cache key không bao gồm dependency lockfile hash.
- Cache được share giữa branches/trust levels không phù hợp.
- Tool version đổi nhưng cache cũ vẫn được tái sử dụng.
- Local có cached package chưa khai báo; CI clean fail.
- CI có package cache nên PASS dù dependency không được lock.

### Kiểm

Chạy cold-cache test định kỳ nếu quan trọng; không xóa caches toàn bộ shared runner tùy tiện. Với source đơn giản chỉ dùng shell builtins như `count-records`, cố giữ bài test **không phụ thuộc package cache**.

## 47. Container giúp cô lập, không mặc định là hermetic

Container image có thể làm userland/paths/tool versions ổn định hơn local host, nhưng:

- Kernel thường dùng chung với host trên Linux.
- Mount volumes có thể chứa dữ liệu thay đổi.
- Network vẫn có thể hoạt động.
- Secrets có thể được inject.
- UID/GID/permissions khác giữa runner.
- Host architecture và CPU flags ảnh hưởng binary.
- Container tag có thể được cập nhật.
- CWD, entrypoint và shell có thể khác.

**Hermetic** nghĩa là kiểm soát đủ các inputs cần cho cùng kết quả. Chạy trong container **không tự** chứng minh tất cả inputs đã được chốt.

## 48. CI matrix: không phải mọi ô phải giống hệ điều hành

Một ma trận có thể gồm:

| Job | Runtime | Same source? | Mục tiêu |
| --- | --- | --- | --- |
| Ubuntu runner | `/bin/sh` | Có | POSIX implementation chính. |
| Alpine/BusyBox image | `/bin/sh`/ash | Có | Kiểm BusyBox shell/userland. |
| macOS runner | `/bin/sh` | Có | Kiểm path/tool differences. |
| Windows runner có `pwsh` | PowerShell adapter | Không | Same-contract behavior. |
| Windows WSL/managed POSIX image | `/bin/sh` tương ứng | Có, nếu môi trường thực được quản lý. | Test POSIX source trong namespace khác. |

### Lưu ý

- Không cần test mọi OS trên thế giới; chọn ma trận theo **platform được hỗ trợ thật**.
- Có target không được runner cung cấp: báo thiếu coverage, không tuyên bố PASS.
- Khi mỗi adapter khác source, cần cùng fixtures/expected outputs và adapter-specific tests.
- Nếu pipeline có quyền production, tách test job khỏi deploy job.
- Một suite PASS ở Ubuntu không chứng minh Windows native CMD/PowerShell behavior.

## 49. Kiểm command provenance khi giới hạn PATH

Một environment tối thiểu có thể vẫn gọi executable từ một thư mục không tin cậy trên PATH.

### Cách phòng vệ

- Khi test quan trọng, chọn executable từ toolchain được quản lý.
- Không chèn current directory (`.`) vào PATH.
- Hạn chế writable directories trên PATH.
- Kiểm file permission/provenance khi có threat model.
- Không dùng `which` duy nhất làm bằng chứng tool đáng tin.
- Đối với interpreter, cân nhắc absolute path đã xác minh.
- Đối với CI PR chưa tin cậy, không cho source repo tự ghi tool directory đã nằm trước hệ thống trên PATH rồi chạy với secrets.

**PATH ít phần tử hơn không tự đảm bảo mỗi phần tử đáng tin.**

## 50. Secret minimization: không kiểm bằng cách in giá trị thật

Một CI job có thể có cloud tokens, DB URLs hoặc registry credentials. Bài `count-records` không cần chúng.

### Chính sách

- Không khai báo secrets cho job smoke test.
- Không dùng `env`, `printenv` hoặc `Get-ChildItem Env:` để in toàn bộ environment.
- Nếu một key cần debug, log `present/absent` hoặc giá trị đã redact, không log raw.
- Không chuyển secrets vào child environment theo mặc định.
- Không inject production credentials chỉ để integration test pass.
- Review action/plugins/config chạy trong job PR trước khi cấp secrets.
- Xem logs/artifacts có chứa path, token hoặc fixture nhạy cảm không.

**Môi trường tối thiểu còn giúp giảm rò rỉ và coupling, nhưng vẫn cần secret policy và sandbox.**

## 51. Thiết kế các phép thử có thể thất bại một cách có ý nghĩa

Một test chỉ có “happy path” có thể bỏ sót lỗi. Với `count-records`, cần ít nhất:

| Ca | Input | Stdout mong đợi | Exit | Lý do |
| --- | --- | --- | ---: | --- |
| Thường | `a\nb\n` | `records=2\n` | 0 | Hai record. |
| Có dòng rỗng | `a\n\nb\n` | `records=2\n` | 0 | Bỏ đúng dòng rỗng. |
| Rỗng | Không bytes | `records=0\n` | 0 | Xử lý EOF. |
| Thiếu newline cuối | `a\nb` | `records=2\n` | 0 | Không bỏ record cuối. |
| Có khoảng trắng | `  \n` | `records=1\n` | 0 | Không trim spaces ngoài contract. |
| Có backslash | `a\\b\n` | `records=1\n` | 0 | Không giải mã escape. |
| Launcher không có script | File path sai | Không có output hợp lệ | Nonzero | Kiểm lỗi hạ tầng. |
| Interpreter không có | Absolute binary path sai | Không có output hợp lệ | Nonzero | Không fake PASS. |

Khi input chứa `\n` trong bảng, đó là ký hiệu mô tả bytes newline, không phải literal hai ký tự backslash và `n`. Kiểm bằng Python bytes giúp tránh nhập nhằng.

## 52. Negative test về missing executable

Một smoke test cần chứng minh **sẽ fail khi chương trình không chạy được**, thay vì chỉ thử thành công.

Ví dụ POSIX-like shell:

```sh
if /bin/sh ./scripts/file-khong-ton-tai.sh >/dev/null 2>&1; then
    printf 'FAIL: missing script was reported as success\n' >&2
    exit 1
else
    printf 'PASS: missing script returns nonzero\n'
fi
```

### Giới hạn

- Chọn tên fixture **đảm bảo không tồn tại** trong workspace lab để tránh chạy một script không mong muốn.
- Ví dụ cố tình bỏ output của lệnh lỗi; trong hệ thống thật chỉ được suppress diagnostics khi test đã ghi nhận status và biết đây là failure được kỳ vọng.
- Đây là test **launcher/error propagation**, không phải test nghiệp vụ đếm dòng.
- Nếu script path được dựng từ user input, cần validate và không để arbitrary path trở thành executable.

## 53. Negative test về `PATH` không đủ

Với công việc dùng hoàn toàn shell builtins, `PATH` bị giới hạn vẫn có thể cho PASS; đó **là kết quả đúng**, không phải lỗi của test.

Ví dụ xem khả năng tìm `python3` trong environment không chứa directories:

```sh
env -i PATH=/no-such-tool-directory \
    /bin/sh -c '
        if command -v python3 >/dev/null 2>&1; then
            printf "python3 found\n"
        else
            printf "python3 unavailable in child PATH\n"
        fi
    '
```

### Tại sao cần phép thử này?

- Nó minh họa child environment khác parent environment.
- `/bin/sh` được gọi bằng absolute path nên có thể bắt đầu dù PATH không tìm được.
- Kết quả `command -v` có thể phụ thuộc shell implementation và functions/builtins; không dùng nó như security proof.
- Nếu main task không cần Python, **không thêm Python vào PATH chỉ để phép thử này PASS**.
- Trong CI không được dùng một tool chưa cài để quyết định “source sai”.

## 54. Phát hiện dependency ẩn vào `HOME`

Một script khác có thể đọc:

```text
$HOME/.config/myapp/config.json
```

và vô tình PASS trên laptop nhưng fail trong CI.

### Phép thử

1. Tạo một HOME tạm **chỉ cho test**, không copy home thật.
2. Cấp child environment có `HOME=<temp>`.
3. Chạy cùng input fixture.
4. Nếu script thất bại, đọc error class và xác định config có phải requirement chính thức không.
5. Nếu có requirement, cung cấp fixture config explicit trong temp home hoặc truyền config path qua argument.
6. Nếu không có requirement, bỏ việc đọc HOME.
7. Đừng cho script tự fallback sang home cá nhân khi config chưa có.

Trong harness Python ở mục 32, `HOME=directory` giúp phát hiện nhiều phụ thuộc như vậy mà không cần sửa biến HOME persistent của developer.

## 55. Phát hiện dependency ẩn vào CWD

Một chương trình đọc `./settings.json` có thể PASS chỉ vì terminal tình cờ đang ở repository root.

### Phép thử đơn giản

Trong harness Python, `cwd=directory` đã đặt child vào thư mục lab rỗng trong khi script được truyền bằng **absolute source path**.

- Nếu `count-records` tiếp tục PASS: phù hợp hợp đồng không phụ thuộc cwd.
- Nếu program khác fail: kiểm config/fixture path logic.
- Nếu yêu cầu nghiệp vụ thật sự dùng working directory, hãy khai báo cwd trong launcher/CI.
- Không sửa bằng cách `cd` đến một absolute path cứng trong developer home.
- Không dùng `$PWD` environment như thay thế cho `cwd` process.
- Nếu script cần tìm file nằm cạnh source, dùng cơ chế path discovery rõ theo shell/dialect đã chốt.

## 56. Injection test: thêm biến không liên quan

Một bài test giúp phát hiện script có dùng nhầm biến toàn cục có thể cấp thêm:

```sh
printf 'alpha\nbeta\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        APP_MODE=unexpected \
        /bin/sh ./scripts/count-records.sh
```

Kết quả vẫn phải `records=2`, vì hợp đồng không phụ thuộc `APP_MODE`.

### Ý nghĩa

- Một environment biến thiên không nên làm đổi output nếu biến đó ngoài contract.
- Đừng cho test tự in tất cả env keys.
- Tránh chọn biến có semantics hệ thống/shell đặc biệt khi muốn kiểm “không liên quan”.
- Nếu app thật dùng `APP_MODE`, đó là **biến thuộc contract**, cần test từng giá trị hợp lệ.
- Không dùng secrets thật làm “noise variable”.

## 57. Input contract rõ tránh test lệch nhau

Dữ liệu có CRLF, newline cuối và encoding khác có thể được các runtimes giải mã khác nhau. Với bài này, hợp đồng minh họa chấp nhận **text theo dòng LF**.

### Test biên nên thiết kế

- Dòng hoàn toàn rỗng.
- Dòng chỉ spaces.
- Dòng cuối không có newline.
- Tab/backslashes literal.
- Record có Unicode nếu project support.
- Dữ liệu invalid UTF-8 nếu app thực cần reject.
- CRLF và mixed line endings nếu app phải hỗ trợ Windows files.
- Very long lines/size limits khi ứng dụng dùng trong production.

**Nếu chưa định nghĩa CRLF/Unicode behavior, không được tuyên bố hai adapters có kết quả tương đương cho mọi input.** Cùng contract nên chỉ so những dữ liệu contract đã định nghĩa hoặc mở rộng contract trước.

## 58. Kiểm output bằng golden bytes, không bằng “trông giống”

Một output:

```text
records=3
```

có thể tồn tại theo nhiều byte streams:

```text
records=3\n
records=3\r\n
records=3
records=3\n\n
```

Trong một terminal, chúng có thể **nhìn rất giống nhau**.

### Chọn strategy

- Với byte-level protocol: so `b"records=3\n"` chính xác như Python harness.
- Với text protocol hỗ trợ CRLF: normalizer **rõ** và có test riêng.
- Với JSON: parse rồi so schema/values, nhưng vẫn kiểm invalid JSON/extra output.
- Với human-readable CLI: có thể cho phép whitespace khác nếu không ảnh hưởng usage.
- Với logs có timestamp: inject clock/test pattern thay vì snapshot raw.
- Với dữ liệu bí mật: tránh snapshot actual content trong CI logs.

Đừng dùng command substitution rồi nói đã kiểm đủ số newline.

## 59. Kiểm exit status trước khi in PASS

Trong POSIX shell, một pattern quá dễ làm báo cáo giả:

```sh
/bin/sh ./scripts/count-records.sh
printf 'PASS\n'
```

Nếu không có guard, wrapper có thể in `PASS` dù lệnh trước fail.

### Pattern tốt hơn

```sh
if /bin/sh ./scripts/count-records.sh </dev/null; then
    printf 'Process returned zero\n'
else
    printf 'Process returned nonzero\n' >&2
    exit 1
fi
```

Đây là test **status** trên empty input, chưa so stdout. Các test thực cần thêm expected output, stderr/byte checks như mục 32.

**Một wrapper exit `0` phải phản ánh đúng chất lượng test, không chỉ exit code của lệnh `printf` cuối.**

## 60. Timeout là thất bại cần phân loại riêng

Python `subprocess.run(..., timeout=5)` có thể raise `TimeoutExpired`. Nếu code catch rồi tiếp tục in PASS, test không còn đáng tin.

Một harness nên phân biệt:

```python
try:
    result = subprocess.run(
        ["/bin/sh", str(script)],
        input=b"a\n",
        capture_output=True,
        timeout=5,
        check=False,
    )
except subprocess.TimeoutExpired:
    raise AssertionError("FAIL: child timed out")
```

### Lưu ý

- Trên POSIX, Python có cơ chế xử lý timeout/child process; nếu child tạo **grandchildren**, cần quản lý process tree riêng.
- Không giả định mọi process chết ngay trong mọi OS khi timeout phát sinh.
- Timeout nên phù hợp fixture và CI load, không quá nhỏ gây flaky tests.
- Một timeout không chứng minh tính năng “không tồn tại”; chỉ cho biết điều kiện thực thi chưa đạt trong giới hạn thời gian.

## 61. Thứ tự test: nhanh và có giá trị giải thích

Đối với công việc này:

1. **Static syntax:** `/bin/sh -n`.
2. **Single fixture local:** `records=3`.
3. **Minimal child env:** `env -i ...` hoặc Python `env={...}`.
4. **Edge inputs:** empty, missing newline, spaces.
5. **Byte/status harness:** stdout, stderr, exit, timeout.
6. **CI job:** cùng revision/input.
7. **Matrix:** các target shells/OS thật.
8. **Security/reliability:** permissions, secrets, sandbox, resources.
9. **Deployment verification:** chỉ nếu công việc thực sự có deployment lifecycle.

Nếu bước 2 đã FAIL, chưa cần chạy một ma trận 20 OS; trước tiên sửa contract/source error ở lab đơn giản.

## 62. Khi công việc thật phải đọc file

Bài chính đọc stdin; nhiều jobs thực cần file input.

### Interface tốt

```text
count-records --input /path/to/fixture
```

hoặc giữ script stdin và redirect từ một file đã được cấp quyền:

```sh
/bin/sh ./scripts/count-records.sh < ./tests/fixture.txt
```

### Những điều phải xác minh

- Path tồn tại, thuộc scope và readable bởi child identity.
- CLI có hỗ trợ `--input` thật không; ví dụ trên là interface **đề xuất**, không phải option của script mục 8.
- Nếu dùng relative path, cwd phải rõ.
- File input không bị sửa giữa test và operation.
- Không đọc file từ HOME cá nhân/production.
- Nếu file name chứa spaces, quote argument/redirect path.
- Nếu input có dữ liệu bí mật, tránh dùng CI artifact public.

Dùng stdin làm boundary giúp script lõi đơn giản, còn launcher quản lý nơi dữ liệu đến từ đâu.

## 63. Khi công việc thật phải ghi file output

Bộ đếm lab chỉ in stdout. Một job thực có thể cần lưu kết quả vào file.

### Các rủi ro

- Destination path sai do CWD khác.
- Directory không thuộc workspace cho phép.
- File đã tồn tại và bị overwrite.
- Symlink/junction dẫn ra vùng khác.
- Hai jobs ghi cùng path.
- Disk full/quota, permission denied.
- Partial file khi process crash.
- Cleanup xóa nhầm source hoặc workspace root.

### Thiết kế phù hợp

- Chỉ dùng temp workspace mà test tự sở hữu.
- Ghi ra file tạm được tạo an toàn trong **destination directory/volume**.
- Kiểm schema/checksum/size/hậu điều kiện.
- Publish bằng cơ chế atomic/conditional phù hợp filesystem.
- Bảo vệ source/destination scope bằng path authorization.
- Trong CI test job, không xóa production data và không dùng `rm -rf "$SOME_ROOT"` để cleanup mù quáng.

**Quyền chạy thành công với env tối thiểu không thay bảo vệ filesystem side effects.**

## 64. Môi trường tối thiểu và quyền tối thiểu là hai việc

Một process có environment nhỏ có thể vẫn được chạy dưới account admin. Ngược lại, một process môi trường nhiều biến có thể bị OS sandbox rất chặt.

### Ma trận

| Điều kiểm soát | Environment allowlist | OS sandbox/identity |
| --- | --- | --- |
| Process thấy token từ env? | Có thể giới hạn. | Không tự giới hạn nếu token đã cấp. |
| Đọc file khác workspace? | Không trực tiếp ngăn. | Permissions/mounts có thể ngăn. |
| Network egress? | Không trực tiếp ngăn. | Network policy/isolation. |
| Version interpreter? | Một phần nếu PATH được chốt. | Toolchain/image pinning cần thêm. |
| CPU/memory/time? | Không trực tiếp ngăn. | Resource limits/timeouts. |
| CWD? | Không quyết định. | Process launch `cwd`/namespace. |

**“Chạy được với `env -i`” chỉ là bằng chứng về dependency môi trường của ca test**, không phải security audit.

## 65. Chạy trong container có nên cắt toàn bộ PATH?

Không nên mặc định. Container image có thể cung cấp command ở những vị trí khác nhau:

```text
/bin
/usr/bin
/usr/local/bin
/opt/tools/bin
```

Nếu vô tình xóa đúng tool khỏi PATH, test fail vì launcher config thay vì source bug.

### Quy trình

1. Chốt image digest/toolchain.
2. Xác minh executable path/version ở image.
3. Xác định tập env thực sự cần cho task.
4. Chỉ cắt variables không được phép/cần thiết.
5. Dùng absolute executable path cho critical child.
6. Chạy fixture và so output/status.
7. Nếu cần network/secret để setup dependencies, tách setup job khỏi job smoke cô lập.
8. Khi thất bại, report `tool unavailable` riêng với `logic incorrect`.

Môi trường tối thiểu phải là **một cấu hình chạy được có chủ đích**, không phải “xóa mọi thứ cho đến khi lỗi”.

## 66. So sánh máy dev và CI không làm lộ thông tin

Khi local PASS, CI FAIL, không nên in:

```text
env
printenv
set
Get-ChildItem Env:
```

vào issue. Những outputs có thể chứa secrets và private paths.

### Dấu vân tay an toàn

```text
Source revision: ...
Runtime: /bin/sh, implementation/version đã xác minh
CWD role: checkout root / temp workspace
PATH: tool `sh` selected from trusted location
HOME: set to isolated temp (value redacted)
LC_ALL: C
stdin fixture: fixture-id test-001
output match: false
exit status: 1
stderr class: missing-command (content redacted)
```

### Quy tắc

- Chỉ thu biến thực sự liên quan.
- Redact paths và token-like substrings.
- Không log raw HTTP_PROXY/DB_URL.
- Không tự động gửi CI diagnostics sang dịch vụ bên ngoài nếu tổ chức chưa cho phép.
- Một status 1 có thể do nguyên nhân khác nhau; giữ error category và revision để điều tra.

## 67. CI flakes: kết quả thay đổi giữa các lần chạy

Nếu cùng source/input đôi khi PASS, đôi khi FAIL, kiểm:

- Tool image/version có tự cập nhật?
- Test có dùng clock/randomness/network không?
- Thứ tự file traversal có không ổn định?
- Có race trong shared temp directory/cache không?
- Có concurrency giữa nhiều CI jobs?
- Runner thiếu disk/quota hoặc bị preempt?
- Timeout quá chặt?
- Secrets/token có hết hạn giữa các runs?
- Có hidden state trong HOME/profile hoặc build daemon?

### Phương pháp

Lưu toolchain/revision metadata và failure class, tái hiện trên runner tương đương, tạo temp workspace độc lập, tránh rerun đến PASS rồi xóa bằng chứng lần fail. Với công việc `count-records` thuần stdin và không ghi file, flakiness thường là dấu hiệu lỗi launcher/runner/fixture hoặc test harness.

## 68. Đánh giá độ tái hiện: không chỉ cùng output một lần

Một tiêu chí tốt:

| Chiều kiểm | Câu hỏi |
| --- | --- |
| Determinism | Chạy lại cùng input có cùng output? |
| Runtime identity | Đúng interpreter/tool version không? |
| Environment dependency | Biến nào bắt buộc, biến nào không? |
| File dependency | Có đọc config/home/cwd ngoài hợp đồng không? |
| Time/network dependency | Có gọi clock, network hoặc service ngầm không? |
| Error propagation | Child nonzero có khiến test FAIL không? |
| Data boundary | stdout có đúng schema/bytes, stderr đúng policy không? |
| Security | Job có nhận secrets/quyền không cần thiết không? |
| CI equivalence | Same source/revision và fixture được dùng không? |
| Diagnostics | Fail có được phân loại và ghi log an toàn không? |

Một test PASS ở một runner chỉ xác nhận **phạm vi đã kiểm**. Khi đổi inputs lớn hơn, khác encoding hoặc môi trường, cần thêm test.

## 69. Báo cáo kết quả có thể điều tra được

Một báo cáo tối thiểu:

```text
TEST=count-records
SOURCE_REV=<reviewed revision>
TARGET=linux-posix-sh
FIXTURE=three-records-with-empty-line
CHILD_ENV=allowlisted (PATH, LC_ALL, HOME, TMPDIR, TZ)
CWD=isolated-temp
EXPECTED_STDOUT_BYTES=10
EXPECTED_EXIT=0
ACTUAL_EXIT=0
STDOUT_MATCH=true
STDERR_EMPTY=true
RESULT=PASS
```

Đối với `records=3\n`, 10 bytes (ASCII) là đúng. Trong một failure thật, `RESULT=FAIL` và giữ mức chi tiết vừa đủ để chẩn đoán; không in nội dung secrets.

### Không nên báo

```text
Works on my machine.
CI is broken.
Everything safe.
```

vì thiếu revision, target, criteria và evidence.

## 70. Quy trình xử lý local PASS / CI FAIL

1. Xác định **đúng source revision** và fixture của cả hai lần chạy.
2. Đọc CI exit status và stderr class, tránh đoán từ một dòng output.
3. Xác minh child interpreter/executable/version.
4. Đối chiếu cwd, stdin/EOF, env allowlist, locale và line endings.
5. Kiểm tool availability và PATH order nếu có external commands.
6. Kiểm permissions/UID/account và sandbox/container mounts.
7. Với network/TLS failures, kiểm proxy/CA/secret provider đúng runner.
8. Kiểm runner image, build cache, dependencies và process lifecycle.
9. Tạo minimal reproduction trong temp workspace bằng cùng input.
10. Sửa **một** nguyên nhân ở source hoặc launcher config rồi chạy lại đúng CI job.
11. Khi có khác biệt thiết kế giữa OS, dùng adapter đúng platform hoặc thu hẹp support matrix.
12. Ghi lại nguyên nhân và cập nhật docs/tests để không tái diễn.

**Không dùng cách “thêm toàn bộ env của laptop vào CI” để chữa triệu chứng.** Cách đó mở rộng dependency và có thể làm rò rỉ secrets.

## 71. Lab 1 — Chạy baseline từ terminal hiện tại

**Mục đích:** Xác nhận công việc `count-records` hoạt động theo hợp đồng trước khi thay môi trường.

**Điều kiện:** POSIX-like system có `/bin/sh`, workspace học tập do người học sở hữu; đã tự đặt source ở `scripts/count-records.sh` theo mục 8.

Chạy:

```sh
/bin/sh -n ./scripts/count-records.sh

printf 'alpha\nbeta\n\ngamma\n' |
    /bin/sh ./scripts/count-records.sh
```

**Đầu ra mong đợi:** `records=3` kèm newline.

### Câu hỏi

1. Câu lệnh đầu có thực thi nội dung script không?
2. Câu lệnh thứ hai đã tách khỏi environment hiện tại chưa?
3. Nếu source sai cú pháp nhưng pipeline bị wrapper che status, cần sửa gì?

**Đáp án:** (1) Không, `-n` là parse-only theo shell target. (2) Chưa; child có thể kế thừa env của terminal. (3) Kiểm status tường minh, không chỉ in PASS sau một command hoặc dựa vào pipeline status không phản ánh mọi stage.

## 72. Lab 2 — Chạy cùng source với `env -i`

**Mục đích:** Loại bỏ các biến env không nằm trong hợp đồng; giữ shell source và fixture giống Lab 1.

```sh
printf 'alpha\nbeta\n\ngamma\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        /bin/sh ./scripts/count-records.sh
```

**Đầu ra mong đợi:** Vẫn `records=3`.

### Câu hỏi

1. Vì sao `/bin/sh` được viết bằng absolute path?
2. `env -i` có ngăn process truy cập filesystem/network không?
3. Vì sao không truyền `HOME` của developer?

**Đáp án:** (1) Không phụ thuộc vào PATH khi tìm interpreter. (2) Không; nó chỉ kiểm soát environment entries, còn permissions/mount/network do tầng khác quản lý. (3) Công việc không cần HOME; truyền HOME có thể tạo dependency ẩn hoặc tiếp cận config/credentials cá nhân.

## 73. Lab 3 — Bộ test byte-exact có nhiều fixtures

Tạo một file **chỉ trong workspace lab** mang nội dung `tests/check-count-records.py`. Mẫu dùng Python 3 để kiểm *chính script POSIX*:

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

project = Path(__file__).resolve().parents[1]
script = project / "scripts" / "count-records.sh"

cases = [
    ("normal", b"a\nb\n", b"records=2\n"),
    ("blank", b"a\n\nb\n", b"records=2\n"),
    ("empty", b"", b"records=0\n"),
    ("no_final_newline", b"a\nb", b"records=2\n"),
    ("whitespace_line", b"  \n", b"records=1\n"),
]

with TemporaryDirectory(prefix="count-lab-") as temp:
    child_env = {
        "PATH": "/usr/bin:/bin",
        "LC_ALL": "C",
        "HOME": temp,
        "TMPDIR": temp,
    }

    for name, data, expected in cases:
        result = subprocess.run(
            ["/bin/sh", str(script)],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=temp,
            env=child_env,
            timeout=5,
            check=False,
        )

        assert result.returncode == 0, (name, result.returncode)
        assert result.stdout == expected, (name, result.stdout)
        assert result.stderr == b"", (name, result.stderr)

        print(f"PASS {name}")
```

### Kỳ vọng

Có năm dòng `PASS ...`, không tạo output files ngoài thư mục tạm do Python quản lý.

### Điều lab dạy

- Gọi đúng source revision từ path xác định theo `__file__`.
- Child có CWD/HOME tạm độc lập với project root.
- Environment được truyền rõ, không copy `os.environ`.
- Kiểm stdout theo bytes, gồm newline cuối, và stderr/exit.
- Test input cuối không có newline.
- Nếu `timeout` phát sinh, test fail, không được nuốt lỗi.

**Giới hạn:** Lab dành cho POSIX-like target có `/bin/sh`; Windows native phải có adapter hoặc runner khác. Code không giới hạn tổng số bytes cho production streaming; đây chỉ là test trên fixtures nhỏ.

## 74. Lab 4 — Cố đổi CWD để tìm dependency ẩn

Bộ test ở Lab 3 đã dùng:

```python
cwd=temp
```

**Yêu cầu:** Thay `cwd=temp` bằng `cwd=str(project)` trong bản sao lab và chạy lại; kết quả của `count-records` phải **giống** vì source không dùng đường dẫn tương đối.

### Câu hỏi

Nếu một chương trình khác chỉ PASS khi `cwd=project` thì lỗi ở đâu?

**Đáp án:** Có thể nó phụ thuộc file config/input bằng relative path. Nếu đó là yêu cầu, khai báo working directory trong launcher; nếu không phải, truyền config/fixture bằng absolute/known path. Đừng ép service `cd` vào home của developer.

## 75. Lab 5 — HOME và biến phụ không được thay output

Giữ nguyên script, thử hai environment chỉ khác biến không liên quan:

```sh
printf 'a\nb\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        /bin/sh ./scripts/count-records.sh

printf 'a\nb\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        APP_MODE=unexpected \
        /bin/sh ./scripts/count-records.sh
```

Hai lần phải in `records=2`.

### Câu hỏi

Nếu hai output khác nhau thì có chắc biến `APP_MODE` là root cause không?

**Đáp án:** Đây là bằng chứng mạnh rằng một nhánh code/launcher phụ thuộc APP_MODE, nhưng vẫn phải kiểm cùng source/fixture/interpreter và xem app có đọc biến trực tiếp hay child tool có behavior khác. Dùng probe hẹp, không dump toàn bộ environment.

## 76. Lab 6 — Xử lý lỗi launcher, không báo PASS giả

Một test chủ động chọn file không tồn tại trong workspace lab:

```sh
if /bin/sh ./scripts/nonexistent-lab-fixture.sh >/dev/null 2>&1; then
    printf 'FAIL: missing source unexpectedly succeeded\n' >&2
    exit 1
fi

printf 'PASS: launcher failure detected\n'
```

### Ý nghĩa

- Nếu OS báo script missing, `/bin/sh` thường trả nonzero.
- Wrapper kiểm status và chỉ báo PASS khi thất bại được kỳ vọng.
- Không thực thi nội dung source của một script không tồn tại.
- **Trước khi áp dụng, xác minh tên thật sự không tồn tại**; nếu file đã có, chọn một fixture path khác trong temp workspace.
- Bài này không tự động xóa/ghi file để tạo lỗi.

### Câu hỏi

`if ! command; then rc=$?; fi` có lấy status gốc không?

**Đáp án:** Không. `$?` trong branch là status đã bị toán tử `!` đảo. Nếu cần error code chính xác, bắt status của lệnh gốc theo pattern phù hợp.

## 77. Lab 7 — Phân biệt ShellCheck và runtime smoke

Giả sử đã cài ShellCheck trong môi trường học tập:

```sh
/bin/sh -n ./scripts/count-records.sh
shellcheck -s sh ./scripts/count-records.sh
```

Sau đó chạy **Lab 3** để kiểm output.

### Câu hỏi

- ShellCheck PASS có chứng minh script đếm đúng record cuối không newline không?
- Lab 3 PASS có chứng minh script sẽ chạy trên BusyBox ash version khác không?
- Tool ShellCheck không có trong required CI job thì sao?

**Đáp án:** (1) Không; cần fixture no-final-newline. (2) Không; cần target matrix. (3) Báo infrastructure failure, không skip một gate bắt buộc rồi kết luận PASS.

## 78. Lab 8 — So POSIX source và PowerShell adapter

Dùng input ASCII `a`, `b`, blank, `c`.

POSIX side:

```sh
printf 'a\nb\n\nc\n' |
    /bin/sh ./scripts/count-records.sh
```

PowerShell side (khi đã có PowerShell 7+):

```powershell
'a', 'b', '', 'c' |
    pwsh -NoProfile -NonInteractive -File ./scripts/count-records.ps1
```

### Kỳ vọng

Cả hai cho **nội dung** `records=3`. Để chứng minh byte-exact tương đương, hãy dùng harness cấp cùng bytes cho stdin của hai child và kiểm output/encoding/newline; không suy chỉ từ terminal display.

### Câu hỏi

Đây là same-source hay same-contract test?

**Đáp án:** Same-contract, vì shell source và PowerShell source là hai implementations khác nhau. Cần review và test riêng các differences về CRLF, encoding, EOF và PowerShell pipeline behavior.

## 79. Lab 9 — Tự thiết kế CI job với fault injection

Một CI plan tối thiểu:

```text
Job A: parse target source
Job B: run normal fixture with allowlisted child env
Job C: run five byte-exact fixtures
Job D: negative test missing source/executable
Job E: repeat in second supported shell/image if required
```

### Nhiệm vụ

Viết các tiêu chí:

- Khi một tool bắt buộc không tồn tại, job FAIL.
- Khi stdout khác expected một byte, job FAIL.
- Khi child exit nonzero, job FAIL.
- Khi test timeout, job FAIL/UNKNOWN.
- Khi log không được phép chứa secret, job không dump env.
- Khi test cần dependency mới, source-of-truth toolchain được cập nhật.

### Đáp án mẫu

Đặt một bước check dependency, chạy Python harness với assertions và timeout, pin runner image/tool versions theo policy, tách test job khỏi deploy job, sử dụng fixtures không có PII, và kiểm status của test runner. **Không dùng `|| true` để che failures.**

## 80. Lab 10 — Bài tổng hợp: chứng minh “không chỉ chạy trên máy tôi”

**Đề bài:** Nhóm có một `count-records` chạy ở terminal A, CI Linux B và trong container BusyBox C. Terminal cho đúng output; CI B FAIL vì source chưa checkout đúng revision, container C FAIL vì `/bin/sh` dùng shell khác.

### Yêu cầu báo cáo

1. Input fixture và expected output/exit status.
2. Commit/source revision của A, B, C.
3. Shell executable, version/implementation.
4. Environment allowlist và CWD từng context.
5. Kết quả syntax check và byte-exact harness.
6. Error class của B/C.
7. Biện pháp sửa đúng source/launcher/toolchain.
8. CI acceptance criteria sau sửa.
9. Rủi ro bảo mật và dữ liệu log cần redact.
10. Điều **chưa chứng minh được** sau khi tất cả jobs PASS.

### Đáp án định hướng

- Sửa B bằng checkout đúng revision, không chỉnh code nếu code không lỗi.
- Sửa C bằng thay syntax cho POSIX sh hoặc xác nhận một target shell thích hợp và sửa launcher; không âm thầm dùng Bash mới trên tất cả máy nếu bài yêu cầu portable sh.
- Chạy test lại với cùng fixtures, so stdout bytes, stderr, exit và timeout.
- Xác minh env/cwd đã được khai báo, tool versions không thay tự do.
- Không dùng secrets hay admin permissions cho job đếm dòng.
- Ghi nhận vẫn chưa kiểm input binary cực lớn, resource exhaustion và mọi OS/locale combinations.

**Bài tổng hợp đạt khi mỗi kết luận gắn với một bằng chứng đo được**, không chỉ lời nhận xét “sửa PATH là xong”.

## 81. Bảng chẩn đoán khi cùng công việc chạy khác nhau

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần thu | Hành động phù hợp |
| --- | --- | --- | --- |
| Local PASS, CI `sh: not found`. | Runner thiếu shell hoặc path sai. | Executable `/bin/sh`, image/version. | Chọn runner/toolchain đúng contract. |
| CI tìm thấy `sh` nhưng syntax fail. | Source dùng Bash-only syntax. | Parser target và shebang/invocation. | Viết POSIX sh hoặc chốt Bash. |
| Bash chạy, BusyBox ash fail. | Shell extension/implementation khác. | Parser + runtime matrix. | Sửa portable syntax và behavior. |
| Local có `grep -P`, CI không. | External utility implementation khác. | Behavior probe đúng feature. | Adapter/library hoặc pin dependency. |
| `env -i` báo unknown option. | `env` utility không hỗ trợ `-i`. | Utility version/help trong runner. | Sử dụng process API/env mapping phù hợp. |
| `env -i` không tìm `sh`. | Interpreter được gọi qua PATH đã bị thu hẹp. | Absolute interpreter path. | Dùng path đã xác minh. |
| `env -i` local PASS, CI thiếu dependency. | PATH/userland khác. | Binary version/path trong child. | Khai báo dependency và setup toolchain. |
| Output text giống nhau, byte test fail. | CRLF/Newline/encoding khác. | Hex/byte comparison. | Chốt encoding và newline contract. |
| Output đúng nhưng status nonzero. | Wrapper/app vẫn lỗi. | Process exit status. | Sửa root cause, không ignore exit. |
| `tee` in logs nhưng CI success giả. | Pipeline mất status upstream. | Shell/pipefail settings. | Capture đúng checker status. |
| Test in PASS dù command trước fail. | Wrapper in dòng cuối rồi exit 0. | Control flow và exit propagation. | Explicit assertions và nonzero exit. |
| Cùng input nhưng mỗi lần count khác. | Không cùng source, input stream hoặc race. | Revision, fixture hash, stdin source. | Cố định inputs và pipeline. |
| No-final-newline bị thiếu record. | Vòng `read` bỏ record cuối. | Test fixture không newline. | `read ... || [ -n "$line" ]`. |
| Dòng chỉ spaces bị bỏ qua. | Trim ngoài hợp đồng. | Whitespace fixture. | Định nghĩa và kiểm chính xác blank-line policy. |
| Empty input khiến process treo. | Job chờ TTY/prompt hoặc stdin không EOF. | stdin/TTY, timeout, process tree. | Cấp EOF, noninteractive mode. |
| `python3` local có, CI không. | Test harness dependency chưa khai báo. | Tool availability và version. | Pin/setup Python hoặc dùng harness khác. |
| Python harness so đúng text nhưng newline sai. | Dùng `.strip()` thay bytes. | `result.stdout` bytes. | So `b"records=N\n"` chính xác. |
| Python harness path source không tồn tại. | Chạy từ cwd khác hoặc chưa checkout. | `__file__`, source path/revision. | Resolve path từ vị trí test/source. |
| CI source file không giống local. | Chưa commit hoặc checkout sai revision. | Git commit/content checksum. | Test đúng cùng source revision. |
| Run đúng khi HOME là user thật, fail khi temp. | Hidden dotfile/config dependency. | HOME/context/set-unset. | Explicit config fixture hoặc bỏ dependency. |
| Run đúng ở project root, fail khi cwd=temp. | Relative path dependency. | CWD và opened config paths. | Explicit cwd/path contract. |
| PATH rỗng nhưng script vẫn PASS. | Script chỉ dùng shell builtins. | Source/command lookup. | Ghi nhận không cần tool ngoài. |
| Windows `env -i` không tồn tại. | Cú pháp Unix không phải Win32 native. | Shell/OS/runtime. | Process API và Windows env allowlist. |
| Windows `pwsh` lỗi khi env={} . | Thiếu OS-specific env vars/runtime context. | Launch exception, platform keys. | Giữ các biến hệ thống thật sự cần. |
| PowerShell adapter in thêm text. | Profile, host stream hoặc script output. | `-NoProfile`, stdout bytes. | Tách diagnostics/adapter output. |
| `.ps1` chỉ lỗi ở Windows PowerShell 5.1. | Engine/version khác `pwsh` 7+. | Actual PS engine/version. | Chốt target engine và compatibility. |
| GitHub Actions PASS, GitLab FAIL. | Runner/image/script shell semantics khác. | Interpreter/cwd/env versions. | Đồng bộ contract, không copy YAML mù quáng. |
| Runner image update làm test fail. | Tool versions/dependencies thay. | Image release/digest và tooling. | Pin/nâng cấp có kiểm soát. |
| Cache xóa xong test fail. | Dependency chưa khai báo. | Cold-cache run/lockfiles. | Khai báo và lock dependency. |
| Test PASS nhưng tài nguyên production bị ghi. | Thiếu sandbox/side-effect policy. | File operations/identity/mounts. | Phân quyền, temp workspace, review effects. |
| CI lộ token trong logs. | Env dump hoặc diagnostic không redact. | Audit access/logging config. | Thu hẹp secrets, redact, rotate theo policy. |
| Công việc qua env test nhưng production lỗi. | Permission/network/scale khác. | Integration environment evidence. | Thêm tests theo deployment context. |
| CI job thường timeout không ổn định. | Runner load, deadlock, resource contention. | Timing distribution, process tree. | Thiết kế timeout/cleanup và concurrency control. |

**Một bảng triệu chứng chỉ gợi ý các giả thuyết.** Kết luận chỉ đáng tin khi đối chiếu source revision, child environment, executable, cwd và output/status trên cùng fixture.

## 82. Ba mươi câu hỏi tự đánh giá và đáp án

### Bài 1 — Cùng công việc

**Hỏi:** Hai môi trường có cần cùng `HOME`, username và hostname để được coi cùng công việc?

**Đáp án:** Không. Điều quan trọng là cùng contract input/output/status, cùng source hoặc adapter đã được xác minh và các dependencies được quản lý.

### Bài 2 — Environment inheritance

**Hỏi:** Biến mới được export trong terminal có tự cập nhật CI service đang chạy không?

**Đáp án:** Không. CI runner/process có context và lifecycle riêng; export của shell không truyền ngược sang process khác.

### Bài 3 — `env -i`

**Hỏi:** Option `-i` của utility `env` trên nhiều POSIX-like systems dùng để làm gì?

**Đáp án:** Khởi chạy command với environment không kế thừa các entries cũ, rồi thêm các assignment được chỉ định; phải xác minh utility của target hỗ trợ option.

### Bài 4 — Empty environment

**Hỏi:** Môi trường càng ít biến càng chắc an toàn?

**Đáp án:** Không. Environment minimization không tự giới hạn filesystem/network hoặc quyền tài khoản; còn phải giữ các biến nền tảng cần thiết.

### Bài 5 — PATH

**Hỏi:** Vì sao dùng `/bin/sh` trong ví dụ thay cho `sh`?

**Đáp án:** Để lựa chọn interpreter không phụ thuộc PATH bị giới hạn của child, với điều kiện path tồn tại ở target.

### Bài 6 — HOME

**Hỏi:** Vì sao không truyền HOME của developer cho smoke test?

**Đáp án:** Để tránh phụ thuộc dotfiles/config/credentials riêng và giảm khả năng lộ dữ liệu.

### Bài 7 — CWD

**Hỏi:** Đặt biến `PWD=/tmp` có chắc đổi current working directory của child không?

**Đáp án:** Không. CWD là thuộc tính process do launcher/chdir quyết định, khác một environment string.

### Bài 8 — stdin

**Hỏi:** Bài `count-records` nhận dữ liệu từ đâu?

**Đáp án:** Từ standard input; nó không tự đọc file tương đối hoặc môi trường cá nhân.

### Bài 9 — Output

**Hỏi:** Với input `a\n\nb\n`, output phải là gì?

**Đáp án:** `records=2` kèm newline, vì bỏ qua đúng dòng rỗng.

### Bài 10 — Spaces

**Hỏi:** Một dòng chỉ chứa hai spaces được đếm không?

**Đáp án:** Có. Hợp đồng chỉ bỏ dòng có độ dài 0; spaces không phải dòng rỗng theo định nghĩa này.

### Bài 11 — EOF

**Hỏi:** Vì sao vòng lặp dùng `read ... || [ -n "$line" ]`?

**Đáp án:** Để không bỏ record cuối khi input kết thúc mà không có newline.

### Bài 12 — Backslash

**Hỏi:** `read -r` giúp điều gì?

**Đáp án:** Không diễn giải backslash escapes theo cơ chế mặc định của `read`, phù hợp với record text cần giữ nguyên.

### Bài 13 — Quote

**Hỏi:** Vì sao `"$line"` cần quote?

**Đáp án:** Để tránh splitting/globbing ngoài ý muốn ở contexts cần một string argument.

### Bài 14 — Locale

**Hỏi:** Có nên luôn ép mọi application Unicode dùng `LC_ALL=C`?

**Đáp án:** Không. Chọn locale/encoding theo dữ liệu và contract; ASCII fixture trong bài chỉ là một trường hợp.

### Bài 15 — Empty input

**Hỏi:** stdin rỗng cần trả gì?

**Đáp án:** `records=0\n` và exit code 0.

### Bài 16 — Syntax

**Hỏi:** `/bin/sh -n` PASS có chứng minh output count đúng không?

**Đáp án:** Không. Nó chỉ kiểm syntax theo interpreter được gọi; phải chạy fixture.

### Bài 17 — Command substitution

**Hỏi:** `actual=$(command)` có bảo toàn mọi trailing newlines trong stdout không?

**Đáp án:** Không. Nó loại trailing newlines; cần bytes comparison nếu contract yêu cầu exact newline.

### Bài 18 — Bytes

**Hỏi:** `records=3\n` có bao nhiêu bytes trong ASCII?

**Đáp án:** 10 bytes.

### Bài 19 — Exit status

**Hỏi:** Output đúng nhưng child exit 1 có PASS không?

**Đáp án:** Không, nếu hợp đồng yêu cầu exit 0.

### Bài 20 — stderr

**Hỏi:** Stderr không rỗng có luôn là lỗi ở mọi CLI không?

**Đáp án:** Không mặc định; từng CLI có policy riêng. Trong bài này, stderr success được yêu cầu rỗng.

### Bài 21 — Python env

**Hỏi:** `subprocess.run(env={...})` có sửa persistent environment của máy không?

**Đáp án:** Không. Nó cung cấp environment mapping cho child được tạo; OS có thể có các yêu cầu riêng để child khởi chạy.

### Bài 22 — Python cwd

**Hỏi:** `cwd=temp` trong `subprocess.run` có làm đổi cwd của Python parent không?

**Đáp án:** Không. Nó đặt cwd của child, parent giữ context của mình.

### Bài 23 — Timeout

**Hỏi:** Child timeout có nên được coi PASS nếu trước đó đã in đúng output?

**Đáp án:** Không. Process chưa hoàn tất trong giới hạn; phải báo FAIL/UNKNOWN và xử lý process tree.

### Bài 24 — CI step scope

**Hỏi:** `export A=1` trong một CI step có chắc truyền sang step tiếp theo không?

**Đáp án:** Không. Cần dùng mechanism chính thức của CI engine khi steps ở processes khác.

### Bài 25 — Same source vs same contract

**Hỏi:** POSIX sh và PowerShell implementations đếm giống nhau có phải cùng source code không?

**Đáp án:** Không. Chúng chỉ cùng nghiệp vụ/contract, cần test và bảo trì riêng.

### Bài 26 — Windows

**Hỏi:** `env -i PATH=... /bin/sh` có phải cách chạy chuẩn trên CMD/PowerShell native không?

**Đáp án:** Không. Dùng OS/runtime process API hoặc target có POSIX environment được quản lý.

### Bài 27 — Image pinning

**Hỏi:** Nhãn CI runner cụ thể có bảo đảm toàn bộ toolchain không đổi mãi?

**Đáp án:** Không. Hosted images có thể cập nhật; cần pin/ghi versions hoặc digest theo yêu cầu tái hiện.

### Bài 28 — Secrets

**Hỏi:** Khi một test không cần token, nên chuyển token từ CI vào child để “giống production” không?

**Đáp án:** Không. Không cấp secrets không cần, chạy với least privilege và tránh dump env.

### Bài 29 — Negative test

**Hỏi:** Nếu một required interpreter không được cài, nên skip test và báo PASS không?

**Đáp án:** Không. Đó là infrastructure failure hoặc unsupported target cần báo rõ.

### Bài 30 — Tiêu chí kết luận

**Hỏi:** Khi nào có thể nói công việc đã được chạy tái hiện trong môi trường tối thiểu và CI?

**Đáp án:** Khi cùng source/fixtures hoặc same-contract adapters đã xác định, child env/cwd/toolchain được chốt, các trường hợp chuẩn và biên PASS, stdout/stderr/status được kiểm, job CI phản ánh lỗi thật và các giới hạn coverage được ghi rõ.

## 83. Checklist chuẩn bị và nghiệm thu bài thực hành

- [ ] Đã mô tả nhiệm vụ bằng một hợp đồng input/output/status?
- [ ] Đã xác định interpreter và minimum version?
- [ ] Đã phân biệt local shell với child được spawn?
- [ ] Cùng source revision được dùng ở local và CI?
- [ ] Fixtures có được version-control hoặc nhúng cố định?
- [ ] Không dùng dữ liệu riêng tư/production làm input test?
- [ ] Có ghi rõ dòng trống, whitespace, EOF và newline cuối?
- [ ] Có chốt encoding/CRLF policy nếu cần?
- [ ] Script có tránh interactive prompt và chờ input vô hạn?
- [ ] Cả syntax và behavior tests được thực hiện?
- [ ] Tool thiếu được phân loại FAIL chứ không skip silently?
- [ ] POSIX script có tránh Bash-only syntax?
- [ ] Không vô tình đổi interpreter khi chuyển local sang CI?
- [ ] Có kiểm `env -i` được target utility hỗ trợ?
- [ ] Child environment được allowlist, không copy toàn env?
- [ ] `PATH` child có đúng tools thật cần, không chứa untrusted directories?
- [ ] Executable quan trọng có path/version được quản lý?
- [ ] Không coi PATH string là bằng chứng executable đáng tin?
- [ ] HOME của user thật không bị truyền ngầm khi không cần?
- [ ] Nếu cần HOME, dùng temp riêng và không chép secrets?
- [ ] CWD được khai báo/đổi có chủ đích?
- [ ] Script không phụ thuộc project root nếu hợp đồng không yêu cầu?
- [ ] Locale và timezone được quản lý khi tác động output?
- [ ] Test không phụ thuộc wall-clock time hoặc random không seed khi cần determinism?
- [ ] Không dựa vào network nếu công việc không cần?
- [ ] Stdin được cấp dữ liệu hữu hạn và EOF rõ?
- [ ] stdout được kiểm theo đúng schema/bytes?
- [ ] stderr policy được xác định và kiểm đúng?
- [ ] Exit status nonzero có làm test FAIL?
- [ ] Pipeline/`tee` có giữ status upstream khi cần?
- [ ] Không dùng `|| true` sau checker/test bắt buộc?
- [ ] Có test empty input?
- [ ] Có test record cuối không có newline?
- [ ] Có test spaces/backslashes và Unicode khi applicable?
- [ ] Có negative test về missing source/interpreter/tool?
- [ ] Có timeout/resource budget?
- [ ] Timeout được coi failure/unknown và có cleanup?
- [ ] Python harness dùng `subprocess.run` với argv list không dùng shell string?
- [ ] Harness sử dụng `env` và `cwd` của child thay vì sửa global settings?
- [ ] TemporaryDirectory chỉ quản lý dữ liệu thử nghiệm của chính nó?
- [ ] Không có thao tác delete/move/chmod trên dữ liệu production?
- [ ] Windows adapter có đúng runtime, OS env requirements và encoding?
- [ ] Có phân biệt same-source và same-contract tests?
- [ ] GitHub/GitLab CI YAML đã được review theo engine đang dùng?
- [ ] Hosted runner/action/container versions được quản lý?
- [ ] CI job có minimum permissions và không có secrets không cần?
- [ ] Untrusted PR config/plugins không được chạy với production credentials?
- [ ] Có xem cache key/lockfile khi test phụ thuộc packages?
- [ ] Có chạy cold-cache/reproducibility test khi cần?
- [ ] Có báo source revision, fixture, runtime và failure class?
- [ ] Logs và artifacts có được redact theo policy?
- [ ] Có phân biệt “environment tối thiểu” và “sandbox bảo mật”?
- [ ] Có test trên target shell/image/OS được dự án hỗ trợ?
- [ ] Có ghi rõ targets chưa kiểm, không tuyên bố phủ tất cả?
- [ ] Khi CI FAIL, có đối chiếu source, interpreter, env, cwd và stdin trước khi sửa?
- [ ] Bản sửa được xác minh bằng chính CI job đã fail?
- [ ] Có ghi nguyên nhân và giới hạn kiểm chứng cho người bảo trì?

## 84. Tài liệu tham khảo

Đối chiếu tài liệu **theo đúng phiên bản tool, CI engine và OS** trước khi áp dụng trong dự án thực:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): grammar, expansions, variables, exit status, shell behavior.
2. [POSIX `env`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/env.html): environment cho command execution; đối chiếu options hỗ trợ bởi implementation.
3. [POSIX `read`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/read.html): đọc stdin và handling backslash/IFS.
4. [POSIX `printf`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/printf.html): định dạng output có kiểm soát.
5. [GNU Coreutils `env`](https://www.gnu.org/software/coreutils/manual/html_node/env-invocation.html): `env -i` và assignment semantics trên GNU implementation.
6. [GNU Bash Manual — Shell Parameters](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameters.html): special parameters và environment.
7. [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html): pipeline status và `pipefail`.
8. [Python `subprocess`](https://docs.python.org/3/library/subprocess.html): `run`, `env`, `cwd`, `input`, `timeout`, captured output.
9. [Python `tempfile`](https://docs.python.org/3/library/tempfile.html): temp workspace và cleanup.
10. [Python `os`](https://docs.python.org/3/library/os.html): process environment, `os.environ`, filesystem context.
11. [PowerShell `about_Environment_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): scopes và inheritance.
12. [PowerShell `about_Pwsh`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh): process launch flags theo PowerShell version.
13. [Microsoft .NET `ProcessStartInfo`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo): child arguments/environment/working directory.
14. [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): runners, jobs, steps, permissions, environment.
15. [GitHub Actions security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): token permissions, third-party actions và untrusted input.
16. [GitLab CI YAML reference](https://docs.gitlab.com/ci/yaml/): jobs, image, stages và scripts.
17. [GitLab CI/CD variables](https://docs.gitlab.com/ci/variables/): variable scopes và secrets.
18. [Dockerfile reference](https://docs.docker.com/reference/dockerfile/): image instructions, `ENV`, `WORKDIR`, `ENTRYPOINT`.
19. [Docker Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/): variable interpolation và container environment.
20. [Kubernetes environment variables](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/): injected vars trong Pod.
21. [ShellCheck](https://www.shellcheck.net/): shell static checks, không thay runtime tests.
22. [OpenSSF Scorecard](https://scorecard.dev/): tham khảo broader supply-chain security checks, không thay kiểm chứng workflow cụ thể.

**Giới hạn tài liệu:** Các workflow YAML trong bài là minh họa để người học triển khai trong sandbox/repo của mình; không bảo đảm phù hợp mọi hosted runner, image tag, action version hoặc tổ chức. Các ví dụ POSIX chọn `/bin/sh`, `env -i` và `LC_ALL=C` cho mục đích kiểm chứng nhỏ, không đồng nghĩa đó là cách tối thiểu tốt nhất của mọi ứng dụng. Khi chạy trên Windows native, cần process API và biến nền tảng tương ứng. Một test PASS chỉ có giá trị trong phạm vi target version, fixture, policy và môi trường đã ghi nhận.

## 85. Tổng kết

**Chạy cùng công việc trong môi trường tối thiểu và trong CI là bài thực hành xác minh các phụ thuộc thực tế của chương trình.** Bắt đầu bằng một hợp đồng nhỏ và đo được: input qua stdin, output `records=N`, exit `0`, không ghi file. Chạy source bằng interpreter được chọn, sau đó tạo child environment allowlist bằng `env -i` trên target hỗ trợ hoặc process API với `env`/`cwd` rõ. Giữ HOME/config riêng, cố định locale khi cần, không sao chép environment cá nhân hoặc secrets. So stdout/stderr và exit status; nếu cần exact newline thì kiểm theo bytes thay vì dựa vào command substitution.

Trong CI, điều quan trọng không phải tạo một terminal giống hệt laptop, mà là **công bố nguồn mọi phụ thuộc**: source revision, runner/image, interpreter, tools, test fixture, permissions, cwd và environment. Quality gate phải fail khi thiếu tool, nguồn sai, output khác, child nonzero hoặc timeout. Với Windows/PowerShell, chọn adapter đúng platform và cùng nghiệp vụ; đừng nhận rằng lệnh POSIX `env -i` hoạt động native ở mọi OS. Container giúp kiểm soát userland nhưng không tự chặn network/secret/filesystem access.

Khi local PASS mà CI FAIL, hãy đo **đúng child và đúng context** trước khi sửa: executable/version, environment allowlist, cwd, stdin, file source, output và errors. Một phép thử tốt cho phép người khác lặp lại thất bại bằng dữ liệu giả và nhận cùng kết quả; một bản sửa tốt được chứng minh bởi **CI job từng lỗi chạy lại đúng**, không phải chỉ bằng việc mở terminal mới hoặc thêm PATH theo cảm tính. Đó là nền tảng để script automation hoạt động ổn định, minh bạch và dễ bảo trì trên những môi trường khác nhau.
