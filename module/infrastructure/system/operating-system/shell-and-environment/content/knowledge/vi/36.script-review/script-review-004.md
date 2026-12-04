# Kiểm tra đường dẫn và chương trình thực tế sẽ chạy

Một pull request chỉ đổi hai dòng:

~~~bash
tool=reporter
"$tool" --input "$file"
~~~

Người viết giải thích: “Đã quote đường dẫn nên an toàn.” Nhưng người review vẫn cần hỏi: `reporter` nằm ở thư mục nào? Shell có alias hoặc function cùng tên không? `PATH` có chứa thư mục writable bởi người khác? `$file` là đường dẫn tương đối dựa trên working directory nào? `reporter` là executable, shell script, symlink hay shim? Khi chạy, nó có dùng interpreter/plugin ngoài ý muốn không? Và nếu `$file` bắt đầu bằng dấu `-`, công cụ sẽ hiểu là filename hay option?

Bài **“Kiểm tra đường dẫn và chương trình thực tế sẽ chạy”** thuộc chương **Đánh giá script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; biết viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Bài này biến các kiến thức đó thành một **quy trình code review có thể đưa vào pull request**, giúp phát hiện sai đường dẫn, sai binary, sai context thực thi và rủi ro bảo mật.

**Sau bài này, bạn có thể:**

- Lần theo một lệnh trong script từ **source text → shell command resolution → executable path → process/runtime thực**.
- Phân biệt executable được chọn qua `PATH`, alias, function, builtin, cmdlet, batch wrapper, symlink hoặc version-manager shim.
- Rà soát cả **đường dẫn chương trình**, **đường dẫn dữ liệu**, **working directory** và **identity/quyền của process**; không gom tất cả vào một biến “path”.
- Đánh giá cách truyền arguments trong Bash, POSIX `sh`, PowerShell, CMD/batch, Python và công cụ build/CI.
- Nhận diện sai lầm phổ biến: unquoted expansions, `eval`/`Invoke-Expression`, option injection, globbing, PATH hijacking, path traversal, symlink race và giả định sai về môi trường.
- Viết nhận xét review có **chứng cứ, mức độ ảnh hưởng, điều kiện tái hiện, đề xuất sửa nhỏ nhất và bài kiểm thử hồi quy**.
- Phân biệt những gì có thể biết từ **static code review** với những gì phải xác minh ở **runtime/deployment environment**.
- Thiết kế test an toàn trong sandbox và checklist trước merge mà không yêu cầu chạy file nghi vấn hoặc thay cấu hình hệ thống.

**Nguyên tắc thực hành:** Các đoạn “trước” thể hiện **mẫu dễ sai để đọc và bình luận**, không phải hướng dẫn chạy trên hệ thống thật. Các đoạn “sau” chỉ là giải pháp trong giả định cụ thể; reviewer vẫn cần kiểm tra hợp đồng CLI, phiên bản shell, quyền file và environment triển khai. Không chạy executable chưa tin cậy chỉ để hỏi `--version`.

## 1. Mục tiêu của review: xác minh *cái gì* sẽ chạy và *ở đâu*

Code review không chỉ chứng minh một dòng script có cú pháp hợp lệ. Mục tiêu là trả lời ít nhất bốn câu hỏi ở **đúng context dự kiến triển khai**:

1. **Shell hiểu command word như thế nào?** Alias/function/builtin/cmdlet/script/native executable?
2. **Khi cần tìm file, đường dẫn nào được ưu tiên?** Search path, current directory, phần mở rộng, cache, launcher rules?
3. **File đó làm gì tiếp?** Native binary, script có shebang, wrapper, symlink, shim, runtime launcher hay tool tải plugin?
4. **Tác động của lời gọi là gì?** Đối số có bảo toàn không, app có quyền đọc/ghi resource nào, status và output có được kiểm tra?

### 1.1. “Có file cùng tên” không đủ

Người review thấy `/usr/bin/reporter` tồn tại trên máy cá nhân chưa chứng minh CI job cũng có path này, hoặc Bash ở CI chọn nó khi có executable khác đứng trước PATH.

### 1.2. “Tên được quote” không đủ

`"$tool"` giữ command word không bị word splitting/globbing theo Bash; nhưng nếu `tool=reporter` thì Bash vẫn phải resolve tên `reporter`, có thể theo PATH hoặc các cơ chế shell. Quoting không làm binary đáng tin.

### 1.3. “Phiên bản đúng” không đủ

Một shim có thể in version đúng nhưng chọn runtime/plugin khác theo project; hai executable khác nhau có thể cùng version string. Cần thêm path, provenance và runtime/process evidence nếu use case yêu cầu.

### 1.4. “Process exit 0” không đủ

Một chương trình có thể thành công nhưng ghi file sai do cwd, glob, symlink hoặc nhầm flags. Review phải yêu cầu **assertions về kết quả nghiệp vụ**, không chỉ mã thoát.

### 1.5. “Máy tôi chạy được” không đủ

Shell tương tác có thể nạp profile/alias/venv, còn service hoặc CI chạy non-interactive với environment khác. Hãy xác định môi trường đích bằng source deployment được phép, thay vì suy từ workstation.

### 1.6. Kết luận review nên có mức chắc chắn

Phân biệt `OBSERVED` (bằng chứng đã xem), `INFERRED` (hệ quả theo parser semantics), `NEEDS_RUNTIME_VERIFICATION` (phải chạy trong môi trường được duyệt) và `BLOCKED` (thiếu quyền/tài liệu/source). Không mô tả phỏng đoán là sự thật.

## 2. Sơ đồ bảy lớp của một lời gọi script

~~~text
  1. Code source / input data
             |
             v
  2. Shell parser + quoting + expansion
             |
             v
  3. Command discovery: alias/function/builtin/file?
             |
             v
  4. PATH search / PATHEXT / hash / launcher
             |
             v
  5. File identity: executable/script/shim/link
             |
             v
  6. OS process + interpreter + argv + environment
             |
             v
  7. Application I/O + permissions + actual side effects
~~~

Đây là **mô hình kiểm tra**, không phải thứ tự thuật toán duy nhất của mọi shell. Bash, POSIX `sh`, PowerShell, CMD và các process launch APIs có cách phân giải khác nhau.

### 2.1. Lớp 1: nguồn lệnh và dữ liệu

Một literal command được review khác một string được ghép từ pull-request title, user filename hoặc environment không đáng tin. Nếu dữ liệu bị đưa vào `eval`, `bash -c` hoặc `Invoke-Expression`, ranh giới code/data thay đổi.

### 2.2. Lớp 2: shell parsing

Dấu cách, nháy, `*`, `?`, `$`, `%`, `!`, `&` hoặc `|` có semantics phụ thuộc shell và vị trí source. Test phải dùng đúng shell được script yêu cầu, không lấy escape rule Bash áp cho CMD.

### 2.3. Lớp 3: loại command

`type` trong Bash có thể báo function/alias, còn PowerShell `Get-Command` có thể báo cmdlet/module. Một static review không nên nhảy thẳng từ command word sang PATH lookup.

### 2.4. Lớp 4: lookup theo environment

PATH thuộc process và có thứ tự; một số shell có lookup cache; Windows có PATHEXT và launcher-specific rules. Không giả định PATH trong terminal reviewer bằng PATH CI/service.

### 2.5. Lớp 5: file candidate

File được tìm có thể là symlink tới version khác, script có shebang `#!/usr/bin/env python3`, batch wrapper hoặc shim chọn theo project cwd. Cần kiểm tra file provenance và chain khi ảnh hưởng tới quyết định.

### 2.6. Lớp 6: process thực chạy

Python `sys.executable`, Node `process.execPath`, JVM executable, process image, interpreter arguments là evidence về runtime. Chỉ thu khi executable đã được kiểm chứng và được phép thực thi; process đã chạy có thể không nhận PATH mới.

### 2.7. Lớp 7: file access và nghiệp vụ

Bảo toàn một argument không tự chống option injection, path traversal hoặc unauthorized file access. Review phải tách **argument boundary**, **CLI semantics**, **filesystem identity** và **authorization**.

### 2.8. Bảng đầu ra mong muốn mỗi lớp

| Lớp | Câu hỏi review | Bằng chứng gợi ý |
| --- | --- | --- |
| Source | Giá trị do ai kiểm soát? | Diff, input contract, schema |
| Shell parser | Có tái parse dữ liệu thành code không? | Script syntax, flags, interpolation |
| Command type | Alias/function/builtin/file? | `type`/`Get-Command` trong đúng shell |
| Lookup | PATH nào, thứ tự nào, cache nào? | Environment của process, tool discovery |
| File | Path thật, owner, symlink, version? | Metadata/provenance/package manifest |
| Process | Interpreter/argv/env nào? | Approved runtime diagnostics |
| Side effect | File nào bị đọc/ghi, kết quả nào? | Sandbox test, exit status, output assertions |

## 3. Quy trình đọc pull request: từ diff đến chứng cứ

Đừng bắt đầu bằng việc chạy script. Hãy **đọc luồng dữ liệu** và mô tả giả định của tác giả.

### 3.1. Xác định entrypoint

Script có thể được gọi qua `bash script.sh`, `./script.sh`, `sh script.sh`, `pwsh -File ...`, `cmd /c ...`, CI job, IDE task hoặc service unit. Entry point quyết định shell, cwd, environment và user.

### 3.2. Gạch chân mọi command external

Đọc từng lời gọi tới `git`, `python`, `tar`, `curl`, `docker`, `kubectl`, `node` hoặc tool nội bộ. Với mỗi tên, ghi: cố định hay nhận từ input, có path chỉ định rõ không, có thể bị shadow không và command này có side effects nào.

### 3.3. Gạch chân mọi dữ liệu được coi là path

Nhận diện `input`, `output`, `config`, `working_dir`, `cache_dir`, `temp_dir`, `log_path`, `executable`. Phân biệt **path tới binary** với **path tới file người dùng**: ràng buộc tin cậy, quyền và chiến lược validation khác nhau.

### 3.4. Lần ngược tới nguồn path

Path có thể đến từ CLI args, env, config, hardcoded literal, command substitution, glob, repo root, current directory hoặc tool-generated output. Tìm xem nơi nào đã normalize/trim/split path hoặc nối raw input vào shell source.

### 3.5. Lần xuôi tới thao tác thật

Một path được dùng với `stat` khác với `rm`, `cp`, `chmod` hoặc CLI có flag `--output`. Nếu thao tác ghi/xóa, mức độ review phải nghiêm hơn, nhất là nếu chạy với đặc quyền cao.

### 3.6. Tách giả định thành những điều kiểm chứng được

Ví dụ tác giả viết “`git` là hệ thống Git đã cài”: cần hỏi binary được resolve trong CI đúng không? “`$PWD` luôn là project root”: cần test script chạy từ cwd khác. “`$file` được quote nên CLI sẽ mở nó”: cần test filename bắt đầu `-`.

### 3.7. Gắn severity với impact, không với độ lạ của cú pháp

Một dấu quote thiếu trong script chỉ in tên file thử có thể severity thấp; cùng lỗi trong job xóa backup production có thể critical. Xem trust boundary, quyền process, khả năng khai thác và quy mô side effects.

### 3.8. Mẫu ghi chú reviewer

~~~text
File/line: <path:line>
Observation: <đoạn code hiện tại và dữ kiện đã xác minh>
Risk: <điều kiện cụ thể khiến sai file/binary/argv/quyền>
Proposed change: <sửa đúng interface hoặc scope nhỏ nhất>
Regression test: <tình huống chứng minh lỗi không tái diễn>
Open question: <điều cần xác minh trong CI/runtime>
~~~

Không yêu cầu tác giả “escape mọi ký tự” chung chung. Đề xuất phải chỉ ra **parser nào**, **biên giới nào** và **trường hợp kiểm thử nào**.

## 4. Threat model: ai kiểm soát PATH, executable và đường dẫn?

Reviewer cần biết các luồng input và mức quyền, không đánh giá an toàn chỉ bằng dấu nháy.

### 4.1. Nguồn kiểm soát command name

- **Code đã review:** literal `/usr/bin/python3` có phạm vi lựa chọn hẹp hơn tên lấy từ request.
- **Environment process:** `PATH` có thể bị ảnh hưởng bởi parent, profile, container image, CI runner và người vận hành.
- **Working directory:** current directory có thể được người dùng hoặc build system chọn; đừng mặc định trusted.
- **User input:** tên command, path hoặc filename do người ngoài gửi không nên tự trở thành executable selector.
- **Third-party tool output:** danh sách file, JSON, env hoặc command substitution vẫn là dữ liệu chưa tin cậy nếu đến từ nguồn ngoài.

### 4.2. Quyền quyết định mức độ hậu quả

Một task đọc báo cáo với user thường có impact khác một backup job chạy root, Windows service account, build agent có deploy keys hoặc CI workflow có write tokens. Nếu input ngoài có thể đổi executable của process đặc quyền, đây là ưu tiên review cao.

### 4.3. Path hijacking là một điều kiện, không phải nhãn tự động

~~~text
PATH=/home/shared/bin:/usr/bin:/bin
Command=backup
Candidate #1=/home/shared/bin/backup
Candidate #2=/usr/bin/backup
~~~

Đây là tình huống giả định. Rủi ro xuất hiện nếu directory đầu được người không tin cậy ghi và lookup thực sự chọn file ở đó. Cần xác minh permissions, owner và process identity; không chỉ thấy tên “shared” là kết luận hệ thống đã bị chiếm quyền.

### 4.4. Tên file do người dùng chọn cũng có rủi ro khác

`../../private/config` có thể gây path traversal ngay cả khi truyền qua filesystem API không dùng shell. `-o` có thể bị target CLI hiểu là option; `*.json` có thể bị shell hoặc tool glob. Một tên có semicolon trong Bash variable quoted thông thường **không tự** thành shell control operator.

### 4.5. Giới hạn tin cậy của absolute path

Absolute path tới binary giúp loại bỏ một kiểu PATH search ambiguity, nhưng vẫn cần kiểm tra symlink target, writable parent directories, file replacement và dynamic library search. Nó không tự chứng minh publisher hay tính toàn vẹn.

### 4.6. Tránh “fix” bằng tăng quyền

Nếu script không mở được file, review không nên mặc định đề nghị `chmod 777`, `sudo`, chạy Administrator hoặc nới quyền service. Trước tiên kiểm tra identity, file ownership, execute bits, mount/ACL và quyền nghiệp vụ cần thiết.

### 4.7. Xác định ranh giới trước/sau mỗi lớp

| Input | Parser/authority kế tiếp | Rủi ro cần xét |
| --- | --- | --- |
| User-supplied command name | Shell lookup | Arbitrary program selection |
| User-supplied path trong `bash -c` | Bash source parser | Code injection/reparse |
| Filename `-config` | CLI option parser | Option injection |
| Filename `../other` | Filesystem resolver | Root escape/traversal |
| Path tới symlink | Filesystem target resolution | Integrity/TOCTOU |
| Path tới script shebang | Interpreter launcher | PATH search thêm một lần |
| Executable từ trusted directory | Dynamic loader/plugin system | Dependency/config trust |
| CLI stdout thành shell command | `eval`/`Invoke-Expression` | Output-to-code injection |

### 4.8. Review theo defense in depth

Chọn trusted executable, truyền arguments có cấu trúc, xác minh root/authorization, giới hạn privileges, kiểm tra output/status và log an toàn. Một biện pháp không thay thế tất cả lớp còn lại.

## 5. Đường dẫn: đừng review như chuỗi text đơn giản

Path là giá trị được diễn giải theo hệ điều hành, cwd, filesystem, symlinks, permissions và đôi khi provider/runtime riêng.

### 5.1. Path tuyệt đối, tương đối và working directory

~~~text
/workspace/reports/weekly.csv     absolute POSIX path
./reports/weekly.csv              relative to process cwd
../secrets.txt                    parent-relative path
C:\Workspace\reports\weekly.csv   Windows drive-absolute
C:reports\weekly.csv              Windows drive-relative
\\server\share\reports\weekly.csv Windows UNC
~~~

Không thể xác minh `./reports/weekly.csv` mà bỏ qua cwd của đúng process. Windows `C:foo` không phải dạng tuyệt đối `C:\foo`.

### 5.2. Path trông đúng có thể trỏ sai file

Hai process có cwd khác nhau cùng mở `report.csv` nhưng nhận file khác; container có mount khác host; WSL có filesystem namespace khác Windows. Review nên yêu cầu base directory rõ, đặc biệt cho lệnh ghi/xóa.

### 5.3. Nối path an toàn là vấn đề API

Python `Path(root) / name` và PowerShell `Join-Path` giảm lỗi separator/string concatenation, nhưng **không tự ngăn** input `..` hoặc symlink trỏ ra ngoài trusted root. Xem yêu cầu nghiệp vụ và filesystem boundary.

### 5.4. Path có dấu cách trong mọi thành phần

Không đủ quote basename `"Q1 Report.csv"` nếu parent directory `"My Workspace"` được mở rộng không quote. Review nên test path toàn phần gồm space ở parent, basename và executable directory.

### 5.5. Tên bắt đầu dấu trừ là vấn đề CLI

`-draft.csv` là tên file hợp lệ trên nhiều filesystem. Nếu được đưa như một positional argv element, CLI có thể coi nó là option. Dấu `--` thường giúp kết thúc options nhưng phụ thuộc tool; một số công cụ cần explicit `--input=...` hoặc path `./-draft.csv`.

### 5.6. Glob và literal file phải có contract riêng

Trong Bash, unquoted filename có `*`/`?`/`[` có thể glob; PowerShell nhiều cmdlets xem `-Path` như pattern. Nếu người dùng muốn **một file literal**, Bash quote và dùng PowerShell `-LiteralPath` khi hỗ trợ. Nếu muốn glob, dùng API/flag pattern riêng và xác minh số lượng file được match.

### 5.7. Không parse tên file từ output có newline

Trên POSIX, filename có thể chứa newline; danh sách từ `ls` hoặc `find` không phân cách NUL có thể làm mất boundaries. Dùng filesystem APIs hoặc `find -print0`/`xargs -0`/Bash NUL reading trên nền tảng hỗ trợ. NUL không hợp lệ trong filename POSIX, nên là delimiter phù hợp.

### 5.8. Unicode và case sensitivity không đồng nhất

`é.txt` có thể là NFC hoặc NFD; `Report.txt` có thể đụng `report.txt` trên filesystem case-insensitive. Review phải yêu cầu test trên filesystem thực được hỗ trợ; không tự normalize/lowercase path nếu app chưa quy định.

### 5.9. Phân biệt tồn tại và được phép mở

`Path.exists()` hay `Test-Path` không phải bảo đảm file vẫn tồn tại khi `open()`; permissions, symlink và races có thể đổi giữa hai bước. Xử lý lỗi phải ở **operation thật**, không chỉ preflight.

### 5.10. File và directory khác nhau

Một path kết thúc separator hoặc chỉ tới directory nhưng tool cần file phải bị từ chối/báo rõ. Không coi “path tồn tại” là đủ để chứng minh file content được đọc đúng.

## 6. Bash source vs data: tìm chỗ script parse lại input

Bash quote giúp giữ argument boundaries, nhưng reviewer cần xác định dữ liệu có bị đưa lại vào **shell source parser** hay không.

### 6.1. Anti-pattern: dựng command bằng nối string

~~~bash
# KHÔNG chạy với input không tin cậy.
input='Q1 Report.csv'
# command="reporter --input $input"
# eval "$command"
~~~

`eval` khiến string được Bash parse thành source. Một filename chứa quotes/metacharacters có thể thay đổi cú pháp. Sửa bằng executable + arguments riêng thay vì “escape toàn bộ chuỗi”.

### 6.2. Mẫu phù hợp cho Bash: array

~~~bash
# Minh họa; reporter phải được xác minh và có CLI contract.
tool='/opt/approved/bin/reporter'
input='Q1 Report.csv'
args=(--input "$input" --format json)

# Chỉ thực thi sau khi duyệt executable và scope:
# "$tool" "${args[@]}"
~~~

`"${args[@]}"` bảo toàn từng argument. `"$tool"` bảo toàn executable path chứa spaces. Tuy nhiên phải xem `--input` nhận filename bắt đầu `-` thế nào và output directory có an toàn không.

### 6.3. Phân biệt unquoted expansion và reparse

~~~bash
name='a; echo SECOND'
printf '%s\n' "$name"
~~~

Bash không tự chạy `echo SECOND` từ value trong biến ở lời gọi này; dấu `;` là data. Nếu bỏ quote, Bash có thể word-split/glob nhưng không tự chuyển semicolon sau expansion thành control separator. Nguy cơ biến data thành syntax xuất hiện nếu ứng dụng dùng `eval`, `bash -c`, source hoặc template command string.

### 6.4. Quy tắc quote biến khi dùng path literal

~~~bash
root='/tmp/My Workspace'
file='Báo cáo [final].csv'
path="$root/$file"

printf 'Candidate: %s\n' "$path"
~~~

Dòng `printf` là phép quan sát, không đọc file. Một external CLI trong code thật nên nhận `"$path"` như một argument và kiểm tra error/status.

### 6.5. Đừng nhét dấu nháy vào value để sửa source

~~~bash
value='Q1 Report.csv'
wrong='"Q1 Report.csv"'

printf 'good=<%s>\n' "$value"
printf 'wrong=<%s>\n' "$wrong"
~~~

`wrong` chứa dấu nháy literal, không khiến Bash tái hiểu chúng như quotes. Không đưa nó vào `eval` để “khắc phục”; giữ dữ liệu sạch và quote ở source nơi mở rộng.

### 6.6. Review command substitution và array

`files=$(find ...)` có thể mất boundaries của danh sách filename. `for f in $files` còn word-split/glob. Với file lists từ API, dùng Bash arrays, NUL-delimited streams hoặc ngôn ngữ có filesystem APIs thay vì một string.

### 6.7. Review câu lệnh truyền tiếp arguments

Trong Bash wrapper, `"$@"` giữ từng positional argument (kể cả empty string), còn `$*` unquoted hoặc `"$*"` có thể gộp/mở rộng khác. Reviewer nên yêu cầu `"$@"` khi mục tiêu là forward từng argv element.

### 6.8. Review đường dẫn executable khác đường dẫn input

Biến `tool` nhận từ environment khác biến `input` là filename từ user. Không cho user tự chọn `tool` bằng cách pass arbitrary executable name; map operation IDs sang approved executable path khi ứng dụng cần kiểm soát hành động.

## 7. Bash: kiểm tra lệnh sẽ được tìm từ PATH như thế nào

Trong Bash, một tên lệnh không chứa slash có thể phân giải thành alias, function, builtin hoặc executable ngoài. Reviewer không nên coi `which` luôn phản ánh hành vi của shell đang chạy script.

### 7.1. Mẫu câu hỏi với mỗi lệnh bên ngoài

- `tool` là tên cố định, biến config hay do request chọn?
- Shell đích là Bash, POSIX sh hay một command processor khác?
- Nếu có function/alias cùng tên, liệu script non-interactive có nạp chúng không?
- PATH của runner chứa những entries nào trước trusted tool?
- Shell có hash path từ trước không; Bash startup/process có khác terminal thử không?

### 7.2. Chẩn đoán chỉ đọc trong đúng Bash process

~~~bash
type reporter
type -a reporter
command -v reporter
command -V reporter
~~~

`type -a` có thể hiển thị nhiều kết quả, còn `command -v` có thể trả mô tả alias/function/builtin, **không bảo đảm là absolute path**. Không thực thi `reporter` chỉ để kiểm tra nơi nó nằm.

### 7.3. Đừng tin external which hơn shell-aware lookup

~~~bash
# Nếu có chương trình which:
which reporter
~~~

External `which` thường tìm files trên PATH và không biết Bash functions/aliases trong shell cha. Nếu `type which` lại cho alias/function, bản thân việc gọi `which` còn bị shell resolution ảnh hưởng.

### 7.4. Xem Bash cache nhưng đừng suy diễn

~~~bash
hash -t reporter 2>/dev/null || :
~~~

Không có entry trong bảng hash không có nghĩa reporter chưa được cài. Nếu có cached path khác ứng viên hiện tại, đó là manh mối để xem PATH và lịch sử session. Bash thường xóa hash khi gán lại PATH; các shell khác có quy tắc khác.

### 7.5. Tránh reset cache trước khi ghi evidence

~~~bash
# Sau khi đã ghi đủ chứng cứ, trong session thử nghiệm:
# hash -r
~~~

`hash -r` làm thay lookup state của Bash hiện tại, có thể che mất nguyên nhân. Nó không cập nhật process đã chạy hoặc cache nội bộ của một version manager.

### 7.6. Tên chứa slash thường bỏ qua PATH search

~~~bash
# Đã chọn path tường minh: không cần lookup filename từ PATH.
tool='/opt/approved/bin/reporter'
# "$tool" --version
~~~

Tuy nhiên file tại path này vẫn có thể là symlink, script hoặc wrapper. Ghi **file candidate** và **runtime thực** thành hai trường khác nhau.

### 7.7. Review tên lệnh trùng builtin/keyword

Các tên `printf`, `test`, `cd` hoặc `export` có thể là Bash builtin; `type` cần phân biệt loại. Một external `/usr/bin/printf` và builtin `printf` có thể khác behavior; phải biết contract script dựa vào cái nào.

### 7.8. Trường hợp shell function chỉ được nạp ở terminal tương tác

Trong Bash, aliases/functions thường do startup files hoặc code hiện tại định nghĩa; một script non-interactive không nhất thiết nạp chúng. Reviewer cần xác định **entrypoint thực** thay vì kiểm tra bằng interactive shell rồi cho rằng kết quả tương đương.

## 8. Bash: review cwd, base path và lệnh mở file

Một dòng có quote đúng vẫn có thể đọc/ghi sai vì đang ở thư mục khác.

### 8.1. Anti-pattern dựa vào cwd ngẫu nhiên

~~~bash
#!/usr/bin/env bash
input='./data/report.csv'
# /opt/approved/bin/reporter --input "$input"
~~~

Nếu caller chạy từ `/tmp`, script sẽ tìm `/tmp/data/report.csv` thay vì file theo project. Review cần yêu cầu **hợp đồng cwd** hoặc xác định root rõ.

### 8.2. Tìm đường dẫn script không giống tìm cwd

Trong Bash script, `$PWD` là cwd; `$0` có thể là tên/đường dẫn dùng để gọi script, không nhất thiết absolute hay symlink-canonical. `BASH_SOURCE` có đặc điểm Bash-specific và vẫn cần xử lý symlink/relative contexts. Không chép một recipe tìm root khi chưa biết cách deploy.

### 8.3. Sử dụng base path có nguồn được kiểm soát

~~~bash
# Ví dụ khi caller cung cấp một project root tuyệt đối đã xác minh.
project_root='/workspace/My Project'
input="$project_root/data/Q1 Report.csv"
printf 'Input path: %s\n' "$input"
~~~

Reviewer cần kiểm tra source of truth cho root, không chỉ sự tồn tại của thư mục. Nếu script có thể chạy trong container/CI, absolute root của máy developer không phù hợp.

### 8.4. Đường dẫn có khoảng trắng cần quote nguyên vẹn

~~~bash
root='/tmp/My Workspace'
name='Báo cáo quý 1.csv'
path="$root/$name"

printf '<%s>\n' "$path"
~~~

Tách `$root/"$name"` có thể để `$root` unquoted và gây splitting. Ở call site, truyền `"$path"` hoặc một element của array, không ghép thành string command.

### 8.5. Không cho wildcard literal trở thành pattern

Nếu user cung cấp `[final]*.csv` như literal filename trên POSIX, `"$path"` giữ nguyên dữ liệu; `$path` có thể làm pathname expansion. Với PowerShell, vấn đề tương ứng là `-Path` vs `-LiteralPath` của cmdlet.

### 8.6. Cẩn thận với option-like filenames

~~~bash
file='-draft.csv'

# Nếu CLI hỗ trợ dấu --, có thể phân biệt options với positional path:
# /opt/approved/bin/reporter -- "$file"
~~~

Nhiều tools hỗ trợ `--`, nhưng phải xem chính xác grammar của reporter; một tool đòi `--input "$file"` có thể không nhận `-- "$file"` với cùng ý nghĩa. Không tự thêm `--` mà bỏ qua contract.

### 8.7. Path output cũng là một đối tượng review

`--output "$output"` có thể tạo/ghi đè file. Reviewer nên kiểm tra overwrite policy, root được phép, link resolution, directory permission, atomic writes và rollback. Input path chỉ đọc thường có severity khác output path của một task chạy quyền cao.

### 8.8. Kiểm chứng cwd trong integration test

Trong test sandbox, tạo project root có spaces, chạy script từ cwd khác và xác nhận nội dung file được đọc/ghi đúng. Không cần dùng dữ liệu production để chứng minh script không phụ thuộc cwd tình cờ.

## 9. Bash: đánh giá executable, arguments và vòng đời child process

### 9.1. Anti-pattern: sử dụng untrusted command selector

~~~bash
#!/usr/bin/env bash
# command_name lấy từ request:
# "$command_name" --input "$file"
~~~

Quoting giữ command word là một chuỗi, nhưng không giới hạn requester có thể chọn program nào được chạy bằng quyền script. Hãy map operation IDs sang fixed allowlist/trusted executable paths.

### 9.2. Review mảng arguments cho lời gọi đa tham số

~~~bash
tool='/opt/approved/bin/reporter'
input='/work/My Project/report.csv'
output='/work/My Project/out.json'
args=(--input "$input" --output "$output" --format json)

# "$tool" "${args[@]}"
~~~

Các values có spaces được giữ thành một argument mỗi element. Reviewer vẫn phải xác minh reporter là file đáng tin, `--output` có path được phép và không tự động tải plugin từ cwd.

### 9.3. Array không thay được option authorization

Nếu user có thể sửa tên flag, ví dụ truyền `--plugin` hoặc `--config` thay cho value, một array vẫn có thể khiến tool thực thi behavior khác. Chọn flags cố định trong source, validate values và cân nhắc `--` khi CLI hỗ trợ.

### 9.4. Bắt exit status ngay sau child

~~~bash
# Ví dụ status chỉ từ Bash builtin, không gọi file bên ngoài.
false
rc=$?
printf 'status=%d\n' "$rc"
~~~

Đừng dùng `echo` hoặc `printf` trước khi lưu `$?` vì lệnh trung gian cập nhật status. Với script production, chọn handling phù hợp expected failure, retry policy và cleanup.

### 9.5. Không nhầm PID của shell với executable đích

Shell process có thể fork/exec hoặc gọi child, wrapper chạy thêm process khác. Nếu cần xác minh actual runtime, dùng app-specific diagnostics hoặc OS process metadata trong đúng context; command lookup đơn lẻ chưa đủ.

### 9.6. Review command substitution có side effects

`version=$(tool --version)` thực sự chạy tool dù code dùng kết quả như dữ liệu. Nếu tool path chưa đáng tin, đây là một execution sink. Không chạy nó trong review chỉ để xác minh trust; bắt đầu bằng metadata/provenance.

### 9.7. Redirection thuộc shell, không thuộc program argv

`tool > "$out"` có thể khiến shell mở/truncate file output **trước khi** child chạy. Reviewer phải xem quyền ghi, path containment và rủi ro symlink. Một chương trình thậm chí chưa chạy thành công vẫn có thể làm file đã bị truncate vì redirection.

### 9.8. Nhớ stdout, stderr và status là ba kênh

Một tool có thể ghi lỗi vào stderr và vẫn trả status 0 (hoặc ngược lại). Review nên yêu cầu contract rõ về parse stdout, lưu stderr có redaction, và không tin output nếu subprocess thất bại.

### 9.9. Test chính xác số lượng argv

Một command string “trông có quote” trong log chưa chứng minh child nhận đúng các arguments. Dùng inspector/script stub in JSON args hoặc test API của ngôn ngữ trong sandbox, với cases space, empty, quote, leading dash và Unicode.

## 10. POSIX sh, pipeline và mã thoát: review theo interpreter thật

Một script có shebang `#!/bin/sh` phải được đánh giá theo shell chạy nó, không mặc định Bash-specific syntax/behavior.

### 10.1. `sh` không bắt buộc có Bash arrays

~~~sh
#!/bin/sh
input='Q1 Report.csv'
printf '%s\n' "$input"
~~~

Bash arrays, `[[ ... ]]`, `read -d` và `PIPESTATUS` không là tính năng POSIX sh. Reviewer phải hỏi entrypoint có chạy đúng interpreter và CI có kiểm tra trên interpreter đó chưa.

### 10.2. Dùng `"$@"` để giữ positional arguments

~~~sh
#!/bin/sh
# Nếu wrapper đã xác định approved executable:
# exec /opt/approved/bin/reporter "$@"
~~~

`"$@"` giữ các positional arguments riêng biệt. `"$*"` thường gộp thành một argument khi quoted; unquoted `$@`/`$*` có thể làm split/glob. Test chuỗi rỗng và filename chứa spaces.

### 10.3. Không dùng pipeline để che exit code upstream

~~~bash
# Chỉ demo status, không đọc file ngoài.
bash -c 'exit 7' | cat >/dev/null
statuses=("${PIPESTATUS[@]}")
printf 'producer=%s consumer=%s\n' "${statuses[0]}" "${statuses[1]}"
~~~

Trong Bash, mặc định pipeline status thường là của command cuối; `pipefail` thay quy tắc tính status tổng. `PIPESTATUS` cần chụp ngay sau pipeline. POSIX sh không có `PIPESTATUS` chuẩn, nên cần thiết kế khác nếu muốn status từng process.

### 10.4. Đọc `set -e` với điều kiện thực tế

`set -e`/`errexit` có ngoại lệ trong `if`, `while`, pipeline và expressions; nó không phải cơ chế tự động bắt mọi lỗi. Reviewer cần đọc code paths và có test cho expected/nonexpected failure, không chỉ thấy header `set -e` rồi chấp nhận.

### 10.5. Kiểm tra xử lý tín hiệu khi script tạo child

Một job dùng `trap` cleanup có thể nhận SIGTERM/SIGINT, nhưng không bắt SIGKILL hoặc đảm bảo cleanup trong mọi tình huống. Nếu script chuyển file hoặc cập nhật symlink, cần cơ chế idempotence/atomicity/rollback chứ không chỉ trap.

### 10.6. Redirection có thể xảy ra khi launch thất bại

~~~sh
# Anti-pattern minh họa: mở output bằng shell trước khi process chạy.
# /opt/approved/bin/tool > /critical/path/output.txt
~~~

Nếu output path là symlink/ghi đè tài nguyên quan trọng, redirection có thể tạo side effect ngay cả khi executable không chạy thành công. Xem path output, quyền, temporary write và contract overwrite.

### 10.7. Static check không thể thay test exit behavior

`shellcheck` hoặc parser syntax có thể phát hiện một số lỗi, nhưng không biết tool runtime sẽ trả status nào hoặc output file nào bị ghi. Cần sandbox integration test với approved commands.

## 11. Symlink, wrapper và TOCTOU: path được tìm thấy chưa phải file cuối

### 11.1. Một chuỗi symlink thường gặp

~~~text
/usr/local/bin/reporter
        -> /opt/reporter/current/bin/reporter
        -> /opt/reporter/2.4/bin/reporter
~~~

`type -P reporter` có thể đưa path ban đầu, không mô tả toàn bộ link chain. Một update thay `current` có thể đổi executable thực giữa hai lần chạy.

### 11.2. Metadata chỉ đọc giúp hiểu ứng viên

~~~bash
# Khi candidate path đã có và được phép xem:
# ls -l -- /usr/local/bin/reporter
# readlink -- /usr/local/bin/reporter
~~~

`readlink -f`/`stat` options phụ thuộc GNU/BSD/macOS; chọn tool phù hợp. File metadata không chứng minh code không độc hại, nhưng giúp đánh giá owner, ACL, symlink và package source.

### 11.3. Script có shebang được chọn thêm interpreter

~~~text
#!/usr/bin/env python3
~~~

Nếu OS chạy script qua shebang, interpreter command `python3` được `env` tìm theo PATH của process tương ứng. Đây là một lần tìm executable khác **sau khi** đã chọn script path. Reviewer phải kiểm tra interpreter/version và PATH lúc chạy.

### 11.4. Wrapper có thể gọi command name tiếp theo

~~~bash
#!/usr/bin/env bash
# Logic wrapper minh họa, không thực thi:
# exec reporter-core "$@"
~~~

Ngay cả wrapper được gọi bằng absolute path vẫn có thể tìm `reporter-core` từ PATH. Đừng ngừng review ở file wrapper; xác định command resolution trong **bước chuyển tiếp**.

### 11.5. Version-manager shim có thể chọn theo cwd

Pyenv/asdf/rbenv/Volta và hệ tương tự có thể dùng shims hoặc functions, chọn bản tool theo project config. Cùng shim path nhưng hai workspaces có runtime khác nhau có thể là behavior đúng. Với code review, đọc version pin và test effective runtime, không đòi một version cho mọi nơi.

### 11.6. Kiểm tra file, rồi chạy là một khoảng race

Nếu script dùng `stat` hoặc `readlink` để kiểm tra một path rồi mới execute, file/symlink có thể bị thay giữa hai operation (TOCTOU). Khi attacker có quyền ghi directory, chỉ preflight hash/metadata chưa đủ; cần deployment immutability, permissions, OS primitives hoặc cơ chế pin artifact.

### 11.7. Executable dependency cũng có lookup riêng

Một native binary đúng path có thể nạp DLL/shared object, config/plugin theo environment. Xem library search, rpath, `LD_LIBRARY_PATH`, Windows DLL search rules hoặc plugin directory khi việc đúng phiên bản nhưng khác behavior vẫn xuất hiện.

### 11.8. Không dựa vào version flag của file chưa tin cậy

`--version` và `--help` vẫn gọi code của executable. Với suspected tampering/PATH hijacking, dùng metadata/package origin/signature và chuyển security review trước; đừng chạy file chỉ để biết nó “có đúng phiên bản”.

## 12. Option injection: đúng argument vẫn có thể sai hành vi

### 12.1. Một tên file bắt đầu dấu `-`

~~~bash
file='-config'
tool='/opt/approved/bin/reporter'

# Đây là một argument, nhưng tool có thể hiểu là flag:
# "$tool" "$file"
~~~

Quote của Bash không thay parser của reporter. Reviewer phải hỏi CLI có quy tắc positional path nào; `--` là convention phổ biến nhưng không phổ quát.

### 12.2. Dùng `--` khi tool hỗ trợ

~~~bash
# Chỉ khi tài liệu reporter nói rằng -- kết thúc options:
# "$tool" -- "$file"
~~~

Nếu reporter yêu cầu `--input "$file"`, có thể dùng flag cụ thể theo CLI contract. Test `-draft.csv` và các names bắt đầu `--` để bảo đảm mở đúng file.

### 12.3. Không cho user quyết định option names

Một wrapper như `tool "$user_flag" "$value"` vẫn cho người dùng chọn `--plugin`, `--config`, `--output` hoặc flags thay đổi behavior dù đã quote. Chọn operation/flags từ allowlist; chỉ cho input quyết định data values hợp lệ.

### 12.4. Path traversal khác option injection

`../private/key` là một argument hợp lệ về mặt truyền argv nhưng có thể vượt root cho phép. Cần authorization/containment kiểm soát filesystem path, không chỉ end-of-options delimiter.

### 12.5. Glob của tool có thể khác glob của shell

Một CLI có thể tự diễn giải pattern `*.csv` ngay cả khi Bash quote. Reviewer cần đọc target tool contract để biết liệu value là `LiteralPath`, `Glob`, `Regex` hay source expression.

### 12.6. Output path có thể có tác động lớn hơn input path

Flag `--output` trỏ nơi có quyền ghi cao có thể overwrite config/script/credentials. Review cần giới hạn location, cấm hoặc kiểm soát symlinks theo threat model, test khi file tồn tại và khi directory không có quyền.

### 12.7. Test case tối thiểu cho CLI parser

| Input value | Điều cần xác minh |
| --- | --- |
| `Q1 Report.csv` | Một argv element, mở đúng file |
| `-draft.csv` | Không bị coi thành option |
| `[final].csv` | Không bị glob sai |
| `a; b.csv` | Không bị parse lại thành shell source |
| `../outside.csv` | Theo policy: reject hoặc restrict |
| `""` | Empty khác missing field |
| `Báo cáo.csv` | Unicode vẫn đúng |

## 13. PowerShell: reviewer phải phân biệt command types

Trong PowerShell, tên command có thể là alias, function, cmdlet, script hoặc native application. Việc nhìn vào `PATH` không mô tả hết command discovery.

### 13.1. Dùng `Get-Command -All` để xem name collision

~~~powershell
Get-Command reporter -All |
    Select-Object Name, CommandType, Definition, Path, Source
~~~

`CommandType` là thông tin then chốt. `Path` không có ý nghĩa như absolute executable cho mọi loại command; `Definition` của alias/function khác native file path, `Source` có thể là module.

### 13.2. Không suy mọi alias là vô hại

~~~powershell
Get-Command where
Get-Command where.exe -ErrorAction SilentlyContinue
~~~

Trên nhiều Windows PowerShell/PowerShell sessions, `where` là alias của `Where-Object`, không phải tiện ích Windows locator `where.exe`. Review script viết `where python` phải hiểu tác giả muốn filter pipeline hay tìm file.

### 13.3. Chỉ liệt kê application không đủ kết luận

~~~powershell
Get-Command reporter -All -CommandType Application |
    Select-Object Name, Path
~~~

Kết quả này có thể bỏ qua function/alias cùng tên mà PowerShell ưu tiên khi user gõ `reporter`. Reviewer nên ghi cả full discovery và application candidates.

### 13.4. Cmdlet/script khác native executable

`Get-ChildItem`, `Copy-Item`, `Remove-Item` là PowerShell cmdlets với parameter binding, provider paths và error records. `reporter.exe` là native process có argv và exit code. Không áp một bộ quy tắc quote/path/exit status cho cả hai.

### 13.5. Function có thể tự gọi native tool khác

Một function được import từ profile/module có thể wrap `git`, `python` hoặc `reporter`. Review cần xem definition và cách nhập parameters, không chỉ dùng `where.exe` để xác nhận file tồn tại.

### 13.6. Module auto-loading là một lớp khác

PowerShell có command discovery và module auto-loading khi phù hợp; script có thể có commands từ modules thay vì PATH files. Đánh giá module provenance/trusted sources, versions và profile assumptions của CI/service.

### 13.7. PowerShell chạy trên Unix không có cùng Windows conventions

PowerShell 7 là cross-platform: PATH separator, filesystem case, executable suffix, where.exe availability và profiles khác nền tảng. Code review phải biết script chạy trong `pwsh` Windows hay Linux/macOS, không chỉ nhìn extension `.ps1`.

### 13.8. Ưu tiên explicit dependency

Trong automation cần đúng binary, có thể định nghĩa executable path và dùng call operator thay vì phụ thuộc tên trần. Nhưng path phải do trusted config/allowlist kiểm soát, và review phải xác nhận file/shim/permissions của path đó.

## 14. PowerShell: `-LiteralPath` và native argument boundaries

### 14.1. Một file có dấu ngoặc vuông

~~~powershell
$path = '.\reports\[draft].csv'

# -Path có thể coi [draft] là wildcard:
# Get-Item -Path $path

# Nếu file có thật và được phép đọc:
# Get-Item -LiteralPath $path
~~~

Khi hợp đồng là **một pathname literal**, yêu cầu `-LiteralPath` với cmdlets hỗ trợ. Đừng nói `-LiteralPath` tự chống path traversal, symlink hoặc unauthorized access.

### 14.2. Dùng call operator thay vì parse động

~~~powershell
$exe = 'C:\Approved Tools\reporter.exe'
$inputPath = 'Q1 Report.csv'

# Chỉ thực thi executable đã xác minh:
# & $exe --input $inputPath
~~~

`&` gọi executable được nêu bằng một path/string/command info; không biến một chuỗi command tổng hợp thành source code như `Invoke-Expression`. Tránh `Invoke-Expression` trên input ngoài.

### 14.3. Một array arguments không thay user authorization

~~~powershell
$arguments = @('--input', 'Q1 Report.csv', '--format', 'json')
# & $exe @arguments
~~~

Review phải xem những parameter names nào là fixed, app CLI contract và user có kiểm soát flags hay không. Không cho user chỉ định executable path tùy ý chỉ vì đã dùng `&`.

### 14.4. Native arguments phụ thuộc PowerShell version

PowerShell 7.3+ có các chế độ native argument passing như `Standard`, `Windows` và `Legacy` tùy runtime/OS; Windows PowerShell 5.1 có behavior khác, nhất là chuỗi rỗng, quotes và native executables/batch. Một reviewer cần test **actual argv** ở bản PowerShell mục tiêu.

### 14.5. `Start-Process -ArgumentList` không tự bảo đảm mỗi element

~~~powershell
# Chỉ minh họa, không chạy:
# Start-Process -FilePath $exe -ArgumentList @('--input', 'Q1 Report.csv')
~~~

Không mặc định array của `-ArgumentList` luôn được giữ thành từng argv string OS riêng; API có thể ghép command line và target tự parse. Với code cần chính xác, chọn API đúng runtime và test native child.

### 14.6. `ProcessStartInfo.ArgumentList` trên .NET hiện đại

~~~powershell
# Chỉ tạo cấu hình object; không Start process.
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Approved Tools\reporter.exe'
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--input')
$psi.ArgumentList.Add('Q1 Report.csv')
~~~

`ArgumentList` đại diện từng argument theo API .NET; không luôn sẵn có trong Windows PowerShell 5.1/.NET Framework. Cần kiểm tra cả `FileName` trusted, `WorkingDirectory`, environment, output và exit status.

### 14.7. Thao tác ghi nên dùng `-LiteralPath` nếu có

~~~powershell
# Minh họa thao tác cần phê duyệt, không chạy trong lab:
# Set-Content -LiteralPath $approvedOutput -Value $payload -Encoding UTF8
~~~

Path output cũng có thể là symlink/reparse point, root ngoài phạm vi hoặc file đã tồn tại. Reviewer cần overwrite policy, permissions và transaction/rollback nếu dữ liệu quan trọng.

### 14.8. `--%` không là escaping chung

Stop-parsing token `--%` có behavior Windows-specific cho native commands. Nó không biến dữ liệu không đáng tin thành an toàn trong mọi context và không portable sang PowerShell trên Unix.

### 14.9. Exit status của native command

Sau native executable, `$LASTEXITCODE` thường ghi exit code numeric gần nhất, còn `$?` là boolean trạng thái. Các cmdlets có terminating/non-terminating errors khác native process. Review không nên chỉ dựa vào một cơ chế cho mọi command type.

## 15. PowerShell: process PATH, profiles và runtime context

### 15.1. Process, User, Machine là các scope khác nhau

~~~powershell
$env:PATH
[Environment]::GetEnvironmentVariable('Path', 'Process')
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
~~~

Trên Windows, User/Machine thường là cấu hình bền vững; process nhận một environment riêng lúc khởi động rồi có thể bị profile/launcher sửa. `$env:PATH` của shell reviewer không tự đại diện service/CI/IDE.

### 15.2. PATH entries khác nhau theo OS

~~~powershell
$separator = [Regex]::Escape([IO.Path]::PathSeparator)
$env:PATH -split $separator
~~~

Windows thường dùng `;`, Unix-like `:`. Không split theo `:` trên Windows vì sẽ làm bể drive-qualified paths.

### 15.3. Profile có thể không được nạp

`$PROFILE` liên quan scope/host, còn `-NoProfile` hoặc môi trường non-interactive có thể thay startup behavior. Review script chạy trong scheduled task hoặc service cần xác định **host thực và options** thay vì dựa vào profile tương tác của reviewer.

### 15.4. Đừng dot-source profile ngoài scope như test đọc

~~~powershell
# Hành vi thay đổi state; không thực hiện chỉ để xem metadata:
# . $PROFILE
~~~

Dot-sourcing thực thi script trong scope hiện tại. Nếu profile được sửa bởi nguồn ngoài, nó có thể gây side effects; xem nội dung được phép và trust/provenance trước.

### 15.5. Script paths và provider paths

PowerShell FileSystem provider có thể xử lý `C:\...`, `\\server\share\...` và `.\foo`, nhưng registry provider có grammar khác. Không áp `Join-Path` hoặc `Resolve-Path` như kiểm tra bảo mật đủ cho mọi provider; xác định resource kind và permissions.

### 15.6. Windows file launcher không phải PATH lookup thuần

Explorer/Run dialog, ShellExecute, App Paths registry, file associations hoặc App Execution Aliases có thể chọn app không giống `Get-Command`. Nếu script dùng GUI launcher/API khác, reviewer phải điều tra **đúng API gọi**.

### 15.7. Path/version của process cũ có thể khác lookup mới

Một Windows service/IDE process đã chạy trước khi User PATH đổi có thể tiếp tục dùng interpreter cũ. Review deployment phải xét process restart/recreate, không chỉ sửa registry rồi kỳ vọng đang chạy sẽ tự đổi.

### 15.8. Không lưu secrets trong PATH/argv khi có lựa chọn tốt hơn

PATH và args có thể hiện trong logs/process listings; credential không nên được đưa dưới dạng flags nếu có secret channel theo policy. Reviewer cần redact diagnostic output và review access control của CI/service logs.

## 16. CMD: `where.exe`, `PATHEXT` và thư mục hiện tại

CMD có command processor rules khác Bash và PowerShell. Tên `tool` có thể được tìm bằng cách xét current directory, PATH và executable extensions theo ngữ cảnh.

### 16.1. `where.exe` chỉ tìm file candidates

~~~bat
@echo off
where.exe reporter
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
~~~

Đây là công cụ quan sát trên Windows; output có thể chứa internal paths, cần redact. `where.exe` không biết aliases/functions của PowerShell và không mô tả mọi API launch của Windows.

### 16.2. CMD có internal commands

`dir`, `cd`, `set`, `echo` thường là CMD internal commands. `where.exe dir` không xác minh một builtin có chạy được. Review scripts cần phân biệt cú pháp CMD với executable ngoài.

### 16.3. `PATHEXT` ảnh hưởng lệnh không ghi extension

~~~text
C:\Tools\reporter.exe
C:\Tools\reporter.cmd
C:\Tools\reporter.bat
~~~

Tùy PATHEXT, shell/launcher và cách gọi, file được chọn có thể khác. Nếu automation yêu cầu native executable `reporter.exe`, nên xem có cần chỉ định rõ path/extension không.

### 16.4. Current directory có thể được xét

Một file cùng tên trong cwd có thể là candidate của CMD/Windows search trong những circumstances, ngay cả khi PATH system không đổi. Nếu script chạy trong thư mục writable bởi untrusted contributor với quyền cao, đây là điểm cần review.

### 16.5. WindowsApp aliases không phải interpreter cuối

Một `python.exe` trong WindowsApps có thể là App Execution Alias/launcher. `where.exe python` báo file đó không tự chứng minh Python interpreter cuối. Kiểm tra installation và launcher settings theo policy.

### 16.6. PATHEXT không phải luật chung mọi Windows API

`CreateProcess`, ShellExecute, CMD và PowerShell có search rules riêng. Không giả định `where.exe` đưa ra ứng viên theo đúng thứ tự mà service launcher khác sẽ chọn. Xác định API execution thực.

### 16.7. Tránh sửa PATH/PATHEXT global trong review

Một đề xuất “đưa `.CMD` lên đầu PATHEXT” có thể thay cách nhiều commands khác chạy. Muốn đúng tool, ưu tiên path và extension tường minh đã tin cậy trong đúng script/launcher.

### 16.8. `%PATH%` là của CMD process đang chạy

Một CMD child nhận environment khi được tạo. `set` sửa process hiện tại và children sau, `setx` ghi cấu hình cho tương lai với behavior/giới hạn riêng; không dùng `setx PATH "%PATH%;..."` vì có rủi ro ghi lại PATH đã tổng hợp/truncate ở một số môi trường.

## 17. CMD/batch: percent expansion, delayed expansion và parse lại

Một script `.cmd` hay `.bat` được CMD diễn giải, không tương đương native `.exe` về cách xử lý arguments.

### 17.1. Path có spaces không giải quyết mọi parser tầng sau

~~~bat
@echo off
rem Chỉ minh họa; phải xác minh target trước khi chạy:
rem "C:\Approved Tools\reporter.exe" "Q1 Report.csv"
~~~

Quote giúp grouping của một số CMD contexts, nhưng `%`, `!`, `^`, `&`, `|` và `CALL` có thể gây expansion/reparse trong tình huống tương ứng. Không dùng escape rule Bash cho CMD.

### 17.2. `%VAR%` được mở rộng theo parse timing

Trong CMD parenthesized blocks, percent expansion có thể xảy ra trước khi các command bên trong thực thi. Script sửa `VAR` rồi dùng `%VAR%` ở cùng block có thể đọc giá trị cũ. Reviewer cần test đúng command processor và lexical context.

### 17.3. Delayed expansion và dấu chấm than

Khi delayed expansion bật, `!VAR!` có meaning riêng. Một filename hợp lệ chứa `!` có thể bị biến đổi nếu đi qua batch source trong cách dùng nhất định. Đánh giá `setlocal EnableDelayedExpansion`/`DisableDelayedExpansion` và input characteristics.

### 17.4. `CALL` tạo thêm layer parsing

`CALL` có những trường hợp khiến command text được expand lại. Nếu input người dùng đã bị chèn vào source rồi parse thêm lần nữa, rủi ro injection/parser confusion cao hơn. Review nên yêu cầu tách executable/arguments bằng interface phù hợp hoặc tránh batch khi input khó.

### 17.5. `cmd /c` không được xem là data transport an toàn

~~~bat
@echo off
rem Anti-pattern:
rem cmd /c "reporter.exe --input <untrusted-filename>"
~~~

Một string command chịu CMD parsing; escape quote là context-sensitive. Nếu app chỉ cần chạy native executable, chọn process API tách executable và args, và kiểm thử trên đúng Windows runtime.

### 17.6. `ERRORLEVEL` và script success

Trong CMD, `if errorlevel N` thường so `>= N`. Một batch wrapper có thể che exit code child nếu chạy lệnh khác sau đó. Review cần theo dõi command cuối, `exit /b`/propagation và script failure behavior.

### 17.7. `setlocal` và state của caller

`setlocal` giúp thay đổi environment trong phạm vi batch, nhưng không thay bảo mật executable đã chọn hoặc data parser. Các sửa PATH trong batch có thể tác động child process trong scope, không tự sửa process service khác.

### 17.8. Case review: CMD và PowerShell cùng gọi một `.cmd`

Một batch file được PowerShell gọi có thể đi qua CMD parser, còn native `.exe` được parse theo runtime đích. Test argv với filename chứa spaces, `%`, `!`, `^` và Unicode ở **đúng launcher chain**, không lấy thành công với `.exe` làm chứng cứ cho `.cmd`.

## 18. Python `subprocess`: review argv và executable riêng biệt

Python thường được dùng làm orchestration layer trong automation. Dù file có đuôi `.py`, nó vẫn có thể tạo shell command hoặc OS process và chịu các lỗi lookup tương tự.

### 18.1. Anti-pattern: đưa data vào shell source

~~~python
import subprocess

filename = "Q1 Report.csv"

# Không chạy với filename do bên ngoài kiểm soát:
# subprocess.run(f"reporter --input {filename}", shell=True)
~~~

Một value chứa shell syntax có thể thay đổi command khi `shell=True` parse string. Spaces, quotes và Unicode cũng dễ bị xử lý sai. Không yêu cầu tăng mức escaping thủ công; đổi API boundary.

### 18.2. Dùng executable path và argument list

~~~python
from pathlib import Path
import subprocess

exe = Path("/opt/approved/bin/reporter")
input_path = Path("/workspace/My Project/Q1 Report.csv")

# Chỉ chạy khi exe/path được xác minh, quyền được phép:
# result = subprocess.run(
#     [str(exe), "--input", str(input_path)],
#     shell=False,
#     check=True,
#     capture_output=True,
#     text=True,
#     encoding="utf-8",
#     timeout=30,
# )
~~~

Lập luận review: `shell=False` với argument list tránh một shell parser cho **native executable**. Nó không tự ngăn CLI option injection, path traversal, tùy ý chọn executable hoặc library hijacking.

### 18.3. Cẩn thận executable name trần

~~~python
# Vẫn có lookup từ environment của child/launcher:
# subprocess.run(["reporter", "--input", "Q1 Report.csv"], check=True)
~~~

Nếu `reporter` không có path tường minh, OS/runtime có cơ chế tìm command. `env` và `cwd` của caller, Windows search rules và executable placement quyết định candidates. Với job nhạy cảm, reviewer nên yêu cầu nguồn binary được pin/approved.

### 18.4. Cài đặt `cwd` riêng cho child khi cần

~~~python
# Minh họa, sandbox đã có thật:
# subprocess.run([str(exe), "--input", "Q1 Report.csv"],
#                cwd=approved_workdir, check=True)
~~~

`cwd` làm relative paths có nghĩa rõ ràng cho child. Nó không thay quyền đối với file ngoài root, và không phải sandbox security nếu child có quyền truy cập khác.

### 18.5. `env` không nên là một dict thiếu dữ liệu cần thiết

~~~python
# Minh họa chỉ tạo env chứ không chạy child:
import os
clean_env = os.environ.copy()
# Xem xét chỉ giữ những key cần cho job; không log cả dict.
~~~

Nếu truyền một `env` mới, có thể vô tình mất HOME, locale, PATH hoặc biến required cho tool; nếu dùng nguyên env của runner, có thể để lại proxy/plugin/loader variables không mong muốn. Reviewer phải xem contract và mức tin cậy của environment.

### 18.6. Windows batch scripts có nuance riêng

Một `.bat`/`.cmd` có thể bị hệ thống thực thi qua CMD dù code Python không chỉ định `shell=True`; phải đánh giá CMD parsing của input, đặc biệt các characters `%`, `!`, `^` và `&`. Không suy “`shell=False` bảo vệ mọi batch invocation y hệt EXE”.

### 18.7. Review errors và timeout

`check=True` sẽ raise khi child trả nonzero; errors khi launch như FileNotFoundError cũng cần được xử lý khác process exit failure. `timeout` giúp tránh hang, nhưng không rollback tác động đã xảy ra. Test should assert output file và status đúng, không chỉ “không ném exception”.

### 18.8. `sys.executable` là runtime identity Python

Nếu Python script gọi Python child, `sys.executable` thường giúp dùng interpreter hiện tại thay vì tên `python` từ PATH. Nhưng reviewer vẫn cần biết script có muốn đúng interpreter đó hay một target venv khác; không mặc định mọi job nên dùng cùng Python.

### 18.9. Không truyền secrets như ordinary args theo mặc định

`subprocess.run([exe, "--token", token])` giữ argv boundary nhưng token có thể lộ qua process inspection/logs. Ưu tiên secret mechanism được policy duyệt và đảm bảo child không log values.

## 19. Python `pathlib`: kiểm tra root và file identity

### 19.1. Dùng API path có cấu trúc

~~~python
from pathlib import Path

root = Path("/workspace/My Project")
name = "Q1 Report.csv"
candidate = root / "data" / name
print(candidate)
~~~

Xây object path bằng `Path` giảm lỗi separator/quoting. Ví dụ chỉ in candidate, chưa chứng minh nó nằm trong root nếu `name` bị user kiểm soát.

### 19.2. Join path không tự chống traversal

~~~python
from pathlib import Path

root = Path("/srv/reports")
user_value = "../private/data.csv"
candidate = root / user_value
~~~

`candidate` có thể mang `..`; khi được filesystem resolve, nó có thể trỏ ngoài allowed root. Cần validate authorization riêng theo path components, symlink behavior và operation thực tế.

### 19.3. String prefix check không phải containment

~~~python
# Sai để chứng minh candidate nằm dưới root:
# str(candidate).startswith(str(root))
~~~

`/srv/reports-old` có cùng text prefix với `/srv/reports`. Nếu use case cần chặn traversal, dùng path-aware comparison/OS mechanisms, không so prefix string.

### 19.4. `resolve`/`relative_to` giúp diễn giải nhưng không xóa race

~~~python
# Minh họa kiểm tra path components, KHÔNG được coi là
# ranh giới bảo mật đủ nếu attacker sửa symlink giữa check và open.
from pathlib import Path

root = Path("/srv/reports").resolve()
candidate = (root / "public/data.csv").resolve()
try:
    candidate.relative_to(root)
except ValueError:
    raise ValueError("path nằm ngoài root cho phép")
~~~

Đoạn này là preflight logic, chưa mở file. Trong hostile writable directories, symlink có thể bị đổi sau validation; ứng dụng cần secure file handles/directory capabilities hoặc OS-specific APIs phù hợp threat model.

### 19.5. Path trỏ qua symlink hoặc mount

Một script có thể so path dưới `/srv/reports` nhưng link/junction trỏ tới file ngoài root. Review cần phân biệt **logical path policy** với **real filesystem object** và cách system handle links.

### 19.6. Cần phân biệt overwrite và create mới

Nếu output path đã tồn tại, script có thể overwrite tài liệu quan trọng. Reviewer nên yêu cầu policy: no-clobber, transactional temp + atomic rename khi phù hợp, backup/rollback và permissions. Atomic rename cũng có giới hạn theo filesystem và không tự giải quyết external link races.

### 19.7. Không tự xoá directory từ input

`shutil.rmtree(user_path)` hoặc `Remove-Item -Recurse` cần scope đặc biệt: xác định canonical allowed root, tránh path rỗng/root, quyền của caller và chống symlink attacks. Với lab, chỉ xóa `TemporaryDirectory` do chính test tạo.

### 19.8. Unicode/case handling phải khớp platform

Linux filename byte semantics khác Windows Unicode/Win32 naming rules; macOS volumes có normalization/case behaviors khác. Không dùng `lower()` hay `casefold()` như “filesystem canonicalization” cho mọi nền tảng.

### 19.9. Test file content thay vì chỉ `exists`

Một glob/wrong cwd có thể mở file khác nhưng vẫn trả success. Cho mỗi fixture nội dung có case ID riêng và assert bytes/result; `exists` và file size alone không xác định object đã mở đúng.

## 20. Runtime và toolchain: path được chọn không luôn là app cuối

### 20.1. Python interpreter và pip wrapper

`python`, `python3`, `py`, `pip` có thể trỏ các launchers/interpreters khác nhau. Review script cài package bằng `pip install` rồi chạy `python app.py` cần xác minh hai command có cùng interpreter/venv.

### 20.2. Gắn pip với đúng interpreter

~~~bash
# Chỉ khi Python được phép chạy; không cài packages:
# /path/to/approved/python -m pip --version
~~~

`python -m pip` dùng pip module của interpreter được gọi; `pip` riêng có thể tới một wrapper khác trên PATH. Không khuyến nghị `sudo pip install` để vá environment mismatch.

### 20.3. Venv activation chỉ đổi process hiện tại

Activation script có thể prepend venv bin vào PATH và set các vars; một service/CI step/IDE runner khác không tự nhận thay đổi của shell A. Reviewer nên kiểm tra interpreter path trực tiếp ở đúng runner.

### 20.4. Node.js, npm và local executables

`npm run` thường thêm `node_modules/.bin` vào PATH cho scripts, nên `eslint`/`tsc` có thể khác global CLI. Version managers có thể dùng shims/functions để chọn Node theo cwd/config; dùng `process.execPath` trong approved process để xác minh.

### 20.5. Đừng chạy `npx` tùy ý làm phép quan sát

Một số phiên bản package executors có thể tải/cài/chạy package khi local binary vắng. Trong code review, kiểm tra package lockfile/scripts và command discovery trước; chỉ thực thi với allowlist và quyền rõ.

### 20.6. Java, JAVA_HOME và build daemons

`JAVA_HOME` có thể chỉ JDK khác `java` trên PATH; Gradle daemon, IDE hoặc toolchain settings có thể dùng Java khác cả hai. Review cần evidence JVM của **build process**, không chỉ `java -version` ở terminal.

### 20.7. Compiler/build tool và deployed artifact là hai identity

`go`, `cargo`, `rustc`, `gcc` trên PATH quyết định toolchain invocation, nhưng file app được deploy có thể build từ môi trường khác. Nếu yêu cầu provenance/reproducibility, pin version/checksum, build metadata và artifact identity.

### 20.8. Script shebang `#!/usr/bin/env bash` có một lookup nữa

Khi OS thực thi script theo shebang `/usr/bin/env bash`, `env` tìm Bash theo PATH của invocation. Nếu threat model không cho phép PATH động, cân nhắc chọn interpreter path được kiểm soát theo nền tảng, cùng portability implications.

### 20.9. Dependency loader/plugin có thể quyết định hành vi

Đúng executable path/argv vẫn có thể nạp library/config/plugin ngoài ý muốn. Review các biến môi trường runtime như loader paths, plugin directories, Java classpath, Python imports, Node module resolution khi behavior không tương ứng binary đã chọn.

## 21. CI, service, SSH, container và IDE: review nơi code thực chạy

Một script có thể an toàn trên laptop nhưng chạy sai interpreter/file trong CI, background service, remote shell hoặc container do PATH/cwd/user khác nhau.

### 21.1. CI step có environment riêng

Một setup action/toolchain installer có thể sửa PATH cho những steps sau nó. `export PATH=...` trong một shell của step không nhất thiết tồn tại ở step kế tiếp nếu CI không cung cấp cơ chế truyền environment. Review job YAML về **thứ tự setup và invocation** thay vì chỉ xem script.

### 21.2. PR/fork context làm thay mức tin cậy

CI chạy code từ external PR trong runner có privileged secrets hoặc writable deploy credentials cần xem riêng. Nếu PR có thể thay file thực thi/script đứng trước PATH, đây là trust boundary nghiêm trọng; không chỉ là bug “sai version”.

### 21.3. Repo checkout directory có thể writable

CWD chứa script/executable cùng tên có thể được xét bởi một số Windows command search mechanisms, hoặc PATH được cấu hình chứa `.`/`./bin`. Đừng để artifact do contributor kiểm soát shadow trusted system executable khi job chạy quyền cao.

### 21.4. Service manager không giống user terminal

Systemd, Windows Service Control Manager, cron, Task Scheduler và launchd tạo process với environment, cwd và identity riêng. Đừng đánh giá một service invocation bằng `type`/`Get-Command` trên terminal reviewer rồi tuyên bố runtime tương đương.

### 21.5. Process đang chạy không tự đổi khi PATH được sửa

Một daemon đã khởi động trước khi PATH/image thay đổi có thể tiếp tục dùng binary cũ. Review rollout/restart/recreate procedures và health checks; không kết luận đã sửa chỉ vì shell mới tra ra đường dẫn đúng.

### 21.6. SSH remote command có nhiều lớp parsing

Một remote command qua SSH thường là text được remote shell parse, khác việc truyền một argv array trực tiếp tới native child. Quoting local không tự giải quyết remote reparse. Dùng trusted remote script/protocol có cấu trúc hoặc stdin/file channel khi input khó.

### 21.7. Docker exec không đo process application cũ

`docker exec ... env` tạo process mới trong container; PATH nó nhận không chứng minh process PID của app đang chạy dùng cùng runtime. Với application issue, xem image/entrypoint, process image, command arguments và app diagnostics trong đúng container.

### 21.8. Kubernetes có Pod và container scope

Một Pod có sidecars và mỗi container có filesystem/image khác nhau. Khi review `kubectl exec`/deployment, xác định Kubernetes context, namespace, Pod, container, image digest và process đúng. Không suy host PATH = container PATH.

### 21.9. WSL khác Windows command context

Bash trong WSL có POSIX search paths, Windows PowerShell có Windows PATH/where.exe/App Execution Aliases. Nếu script chạy xuyên hệ, test rõ path conversion, tool install domain và command.exe interoperability.

### 21.10. IDE Run/Debug không luôn dùng terminal PATH

IDE có thể pin Python interpreter, JDK hoặc Node runtime riêng. Nếu review script được IDE/test runner gọi, đừng lấy output từ terminal tích hợp làm chứng cứ duy nhất; xác định launcher path và process environment của chính Run/Debug task.

## 22. Process identity, audit logs và dữ liệu nhạy cảm

### 22.1. Viết log để có thể tái hiện nhưng không lộ secrets

Nên ghi có cấu trúc: operation ID, trusted executable identifier/path đã redacted, cwd theo scope, shell/runtime version, command type, exit code, elapsed time, output artifact ID. Không dump toàn bộ environment, argv có secrets hoặc full filesystem tree.

### 22.2. stdout không phải luôn dữ liệu đã được xác minh

Output của một tool có thể bị kiểm soát bởi process đích hoặc file input. Đừng đưa stdout qua `eval`, `Invoke-Expression` hoặc YAML loader không an toàn; parse theo schema và giới hạn kích thước.

### 22.3. stderr cũng có thể chứa credentials

Tool hoặc SDK có thể in URL/token, env details, command flags trong lỗi. Review redaction ở stderr, tracing, exception report và CI logs, không chỉ stdout “happy path”.

### 22.4. argv có thể lộ ở process listing

Dù Python `subprocess.run([...])` giữ arguments an toàn hơn shell strings, secrets truyền như flags có thể bị quan sát qua OS tooling, debugging hoặc telemetry theo permissions. Ưu tiên secret mechanism được phê duyệt và thiết lập least-privilege access.

### 22.5. Newline hoặc control chars trong path có thể giả log records

Nếu filename được in thô chứa newline/tab hoặc ANSI controls, log có thể bị tách/đánh lừa. Dùng structured logging/JSON escaping, giới hạn kích thước và không dùng giá trị input làm format string.

### 22.6. Không tự chạy binary lạ để lấy version

Một command bị nghi PATH hijack có thể làm side effects ngay cả khi gọi `--help`/`--version`. Review source/package signature/permissions trước; nếu integrity chưa xác minh, báo security owner thay vì chạy.

### 22.7. Phân biệt program image với script name

Trên Linux `/proc/PID/exe` của `python app.py` thường chỉ Python interpreter, không phải file `app.py`. Windows process `Path` có thể bị từ chối với protected process. Ghi identity với giới hạn OS/permissions, không tự nâng quyền.

### 22.8. PID có thể bị tái sử dụng

Nếu ghi process metadata từ PID, bổ sung start time/container identity khi cần; không coi PID alone là stable identifier. Process có thể fork/exec hoặc có wrapper intermediate.

### 22.9. Audit log phải gắn với operation và artifact

Nếu script có output path, ghi logical artifact/case ID, checksum hoặc byte count khi phù hợp và không tiết lộ dữ liệu nhạy cảm. “Exit 0” không đủ nếu app đã ghi nhầm file.

## 23. Evidence contract: reviewer muốn thấy gì trước khi approve?

Một review tốt không nhất thiết tự chạy code production. Nó xác định evidence tối thiểu để người sở hữu môi trường có thể chứng minh một cách an toàn.

### 23.1. Evidence cấp static

| Thông tin | Từ đâu |
| --- | --- |
| Entry point và shell | Shebang, job config, launcher arguments |
| CWD assumption | Script source, CI config, service unit |
| Command selector | Literal/variable/function/module declaration |
| PATH source | Setup actions, environment config, profile logic |
| Input trust | API/CLI contract, schema, permission policy |
| File I/O | Redirections, file APIs, tool flags |
| Error handling | Exit status, exceptions, cleanup/rollback |

### 23.2. Evidence cấp runtime

| Thông tin | Cách đo phù hợp |
| --- | --- |
| Shell command resolution | Bash `type -a`, PowerShell `Get-Command -All` |
| Executable candidates | Shell-aware lookup, `where.exe` khi Windows |
| Actual interpreter | Python `sys.executable`, Node `process.execPath` hoặc app logs |
| Child argv | Approved argv inspector trong sandbox |
| File identity | File metadata/content case ID, controlled root |
| Process lifecycle | PID + start time + image/container identity |
| Result | Exit code, output schema, artifact behavior |

### 23.3. Evidence phải đến từ đúng environment

Đừng yêu cầu tác giả cung cấp `PATH` của laptop khi bug ở Windows service account trong CI. Nếu cần runtime evidence, thu ở runner/host/container được phép và redact.

### 23.4. Phân biệt report và assert

Log ghi “chạy `reporter`” có thể chỉ là string đã ghép, không chứng minh program được OS launch. Assert cần quan sát child argument list, process image hoặc output đúng file theo hợp đồng.

### 23.5. Bằng chứng “không tìm thấy file” cần thêm nguyên nhân

`command not found` có thể do PATH/source, shell type, execute permission, name typo hoặc wrong OS. Review không chốt “chưa cài” trước khi xác minh directory/cwd và tool version requirements.

### 23.6. Bằng chứng phiên bản thiếu chain có thể gây hiểu nhầm

`tool --version` là actual process output khi binary được chạy, nhưng không thay chứng cứ path/provenance; version manager shim có thể chọn runtime khác theo cwd. Cần ghi cả source lookup và target/runtime.

### 23.7. Dùng mốc thời gian và version cấu hình

Một file symlink target có thể đổi sau deploy. Ghi commit/image digest, toolchain version, process start time hoặc môi trường tương ứng khi cần tái hiện. Không kết luận hai phép đo khác thời điểm đều chỉ cùng file instance.

### 23.8. Không bịa kết quả đã chạy

Các output trong lesson là minh họa. Trong review thực, nếu chưa có quyền đọc process metadata hoặc CI run logs, ghi `NEEDS_RUNTIME_VERIFICATION`/`BLOCKED`, không chuyển một giả định thành bằng chứng.

## 24. Static analysis và kiểm thử: hai lớp bổ trợ cho code review

Static checks phát hiện một số dấu hiệu sai trong code mà không chạy executable; runtime tests chứng minh behavior trong environment cụ thể. Một quy trình tốt dùng cả hai.

### 24.1. Static checks làm được gì?

- Kiểm tra syntax của script đúng shell.
- Phát hiện một số unquoted expansions, biến chưa định nghĩa, command substitution dễ lỗi và pattern nguy hiểm.
- Kiểm tra tên executable có bị lấy từ input không đáng tin trong source.
- Đọc nơi script làm `eval`, `source`, `Invoke-Expression`, `cmd /c` hoặc dynamic call.
- Đọc paths output, redirection và file deletion code paths.
- So contract của CI/service job với script entrypoint.

### 24.2. Static checks không chứng minh điều gì?

- PATH/cwd của CI runner lúc chạy.
- File/symlink target đã được deploy hoặc tampering sau review.
- CLI parser có thực hỗ trợ `--` hay không.
- Một child native nhận đúng argv trên Windows/PowerShell version.
- Process PID đã chạy trước thay đổi environment.
- Quyền filesystem/network runtime, loader/plugin behavior và kết quả nghiệp vụ.

### 24.3. Công cụ gợi ý cho Bash

`shellcheck` nếu đã được dự án chấp thuận có thể giúp bắt lỗi shell scripting; syntax check như `bash -n` chỉ parse và không thay runtime test. Reviewer không nên xem thông báo “shellcheck clean” là proof executable provenance. Các tool phải chạy trên source đáng tin theo workflow được phép.

### 24.4. Công cụ gợi ý cho PowerShell

PSScriptAnalyzer có thể bắt một số style/correctness issues và dùng trong pipeline đã review. Nó không xác minh `Get-Command` runtime, `-LiteralPath` contract hay ACL/Win32 command search rules.

### 24.5. Python linters/type checks

Ruff, pylint, mypy hay type checker tương ứng có thể nhận ra một số misuse nhưng không tự chứng minh `subprocess.run([exe, ...])` gọi đúng executable trong CI. Review security boundary và regression integration tests vẫn cần.

### 24.6. Phân tách unit tests và integration tests

Unit test cho path builder/argument list có thể không cần chạy external tool. Integration test với inspector trusted xác minh exact argv. End-to-end test với approved application xác minh **đúng file và business result**. Đừng dùng production dataset để có bằng chứng.

### 24.7. Dùng ephemeral sandbox

Tạo temp directory riêng theo test/job, fixture có case ID riêng, cleanup theo lifecycle. Không dùng user-provided path làm cleanup root hoặc chạy `rm -rf`/`Remove-Item -Recurse` không có safety checks.

### 24.8. Test entrypoint đúng như production

Nếu job dùng `sh script.sh`, đừng chỉ chạy `bash script.sh` ở laptop. Nếu Windows batch được gọi từ PowerShell, test đúng chain. Nếu app chạy từ Docker ENTRYPOINT, test trong image/process context tương đương.

### 24.9. Fail tests nếu path bị chọn nhầm dù exit 0

Ghi hai files có nội dung khác nhau trong sandbox, một path có spaces/glob-looking characters; xác minh output đúng case ID. Một job trả status 0 nhưng ghi đè artifact khác vẫn là failure.

### 24.10. CI phải báo SKIP có lý do

Windows không hỗ trợ nhiều POSIX filename chars thông dụng như literal `?`/`*` trong file component; một test POSIX-only cần skip có lý do khi chạy Windows. SKIP không phải evidence case đã pass.

## 25. Ma trận kiểm thử bắt buộc khi review path/executable

### 25.1. Ma trận dữ liệu path

| Case | Filename/path ví dụ | Rủi ro |
| --- | --- | --- |
| Baseline | `report.txt` | Trường hợp cơ sở |
| Space basename | `Q1 Report.txt` | Splitting/quoting |
| Space parent | `My Workspace/report.txt` | Quote chưa đủ toàn path |
| Two spaces | `a  b.txt` | Trim/normalization |
| Leading dash | `-draft.txt` | CLI option confusion |
| Apostrophe | `O'Brien.txt` | Nested quoting/source |
| Brackets | `[draft].txt` | Wildcard vs literal path |
| Star/question mark | `a*b?.txt` | Glob; Windows invalid filename |
| Semicolon | `a;b.txt` | Shell source vs data |
| Dollar/subexpression-like | `$(date).txt` | Reparse source injection risk |
| Percent/exclamation | `a%b!c.txt` | CMD expansion |
| Unicode Vietnamese | `Báo cáo quý 1.txt` | Encoding/console |
| Unicode CJK/emoji | `報告書📁.txt` | Unicode APIs |
| NFC/NFD | `é.txt` vs `e◌́.txt` | Normalization collision |
| Newline | `line1<LF>line2.txt` | Filename record delimiter |
| Empty path | `""` | Missing vs empty semantics |
| Parent traversal | `../private/file` | Authorization/containment |
| Output already exists | `out.json` | Overwrite policy |
| Symlink to other root | `links/report` | Real object/TOCTOU |
| Different cwd | `./data/report.csv` | Runtime context |
| Windows drive-relative | `C:report.txt` | Drive cwd semantics |
| Windows UNC | `\\server\share\report.txt` | Network/ACL/latency |
| Deep path | Many nested directories | OS/API length limits |

### 25.2. Ma trận command selection

| Case | Kiểm chứng |
| --- | --- |
| Same binary name in two PATH directories | Order and path selected |
| Alias/function shadows executable | Shell-aware lookup |
| Bash hash differs from candidate | Cache and reset only after evidence |
| PowerShell cmdlet/application collision | `Get-Command -All` |
| Windows .exe and .cmd same name | PATHEXT/launcher behavior |
| Symlink to versioned binary | Link chain and provenance |
| Version manager shim | Effective interpreter by cwd/config |
| venv active in one shell | Interpreter identity/prefix |
| IDE-selected interpreter vs terminal | Run/Debug process path |
| CI setup action vs earlier step | Step PATH and image |
| Service started before PATH change | Process start/image metadata |
| Container app vs exec shell | Correct PID/container |
| SSH local vs remote command | Local/remote parsing and PATH |

### 25.3. Oracle: test phải so cái gì?

- **Expected argv:** số phần tử, từng string (bao gồm empty, spaces, Unicode), không chỉ command line do logger in.
- **Expected file:** actual file content/identity, cwd/root, file type, output path trong sandbox.
- **Expected status:** launch error vs child nonzero exit; pipeline và shell-specific error behavior.
- **Expected security:** không mở ngoài allowed root, không chạy arbitrary binary, không lộ secrets, không ghi đè ngoài phạm vi.
- **Expected portability:** pass/expected reject/skip trên từng OS/shell được hỗ trợ với lý do cụ thể.
- **Expected recovery:** partial side effects, cleanup, rerun/idempotence, rollback nếu cần.

### 25.4. Python inspector nhỏ để kiểm tra argv

~~~python
# inspect_argv.py - chỉ dùng trong temp/test directory được kiểm soát
import json
import sys

print(json.dumps(
    {"argc": len(sys.argv[1:]), "argv": sys.argv[1:]},
    ensure_ascii=True
))
~~~

Đây là ví dụ inspector không thực thi arguments. Khi gọi từ Bash/PowerShell/Python, so JSON parse với danh sách expected. Đừng dùng output dưới dạng shell source cho `eval`.

### 25.5. Mẫu test filesystem không đụng dữ liệu thật

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="review-path-") as temp:
    root = Path(temp)
    path = root / "My Workspace" / "Báo cáo [final].txt"
    path.parent.mkdir()
    path.write_text("case=unicode-and-space\n", encoding="utf-8")
    assert path.read_text(encoding="utf-8") == "case=unicode-and-space\n"
~~~

Fixture được tạo dưới thư mục tạm do test sở hữu. Đây là bài mẫu cho filesystem API, chưa thay thế test native CLI argument parsing và chưa chứng minh root containment khi attacker kiểm soát symlink.

### 25.6. Test lỗi cũng là test đúng

File missing, directory thay file, quyền bị chặn, output path không hợp lệ, symlink bất ngờ hoặc tool trả nonzero nên có expected errors rõ, không `except Exception: pass`. Với security case, dùng sandbox/mock, không thử truy cập file thật ngoài scope.

### 25.7. Không chạy công cụ chưa tin cậy để lấy test evidence

Một binary không rõ nguồn có thể hành động dù `--version` hoặc `--help`. Khi identity/provenance chưa đạt, reviewer có thể dừng ở metadata, kiểm tra package source, yêu cầu chủ sở hữu môi trường cung cấp evidence an toàn.

### 25.8. Giữ CI test report đủ để tái hiện

Ghi shell/OS/version, PATH sources đã redacted, entrypoint, working directory, toolchain version, test case IDs và exit/status. Không tải artifact chứa full environment hoặc tokens lên public logs.

## 26. Review mẫu A — Bash job chọn sai tool và ghi sai file

**Ngữ cảnh giả định:** một pull request thêm script sinh báo cáo, chạy theo lịch trong một Linux CI runner. Reviewer chưa có quyền thực thi trong môi trường production. Nhiệm vụ là tìm lỗi từ source, đề nghị sửa và xác định tests.

### 26.1. Code trước review

~~~bash
#!/usr/bin/env bash

# ĐÂY LÀ CODE CẦN REVIEW, KHÔNG CHẠY VỚI INPUT NGOÀI.
reporter=$REPORTER
root=$WORKSPACE
input=$1
output=$2

cd $root
command="$reporter --input $input --output $output"
eval "$command"
echo "Completed"
~~~

### 26.2. Nhận xét 1 — command selector đến từ environment

`reporter=$REPORTER` nhận tên/path executable từ environment. Nếu env bị kiểm soát bởi nguồn ít tin cậy, job có thể chạy arbitrary program bằng quyền CI. Reviewer phải hỏi ai quản lý `REPORTER` và directory chứa file, có được pin artifact/version không.

### 26.3. Nhận xét 2 — `cd $root` có thể split/glob, không check status

`$root` không quote, `cd` có thể nhận nhiều arguments nếu directory có spaces. Nếu `cd` thất bại mà script vẫn tiếp tục, relative paths có thể trỏ cwd cũ. Cần quote và xử lý lỗi, nhưng việc thay bằng `cd "$root"` vẫn phải xét root source/authorization.

### 26.4. Nhận xét 3 — `eval` là một lớp shell source parser

Ghép `$reporter`, `$input`, `$output` thành string rồi `eval` có thể làm path chứa spaces bị tách hoặc input chứa shell syntax bị thực thi. Không vá bằng việc tự thêm quotes vào string; chuyển sang fixed executable và Bash array.

### 26.5. Nhận xét 4 — input và output cần policy riêng

`input` là file đọc; `output` có thể ghi đè bất kỳ nơi nào process có quyền. Phải xác định allowed input/output roots, overwrite behavior, symlink/TOCTOU risk và môi trường cleanup. PATH không phải bảo vệ cho filesystem.

### 26.6. Nhận xét 5 — success message không phải evidence

`echo "Completed"` luôn chạy nếu script đi tới dòng đó, bất kể reporter fail (không có `set -e` và không check status). Test phải kiểm tra exit code child và output report thật.

### 26.7. Code sau review, minh họa một contract chặt hơn

~~~bash
#!/usr/bin/env bash
set -u

# Các path và root này là giá trị cấu hình đã được deploy/review.
tool='/opt/approved/bin/reporter'
allowed_input_root='/workspace/My Project/input'
allowed_output_root='/workspace/My Project/output'

# Giả định caller đã validate tên file đơn giản theo schema,
# không chứa slash, traversal hoặc ký tự không được hỗ trợ.
if [ "$#" -ne 2 ]; then
    printf '%s\n' 'usage: report.sh INPUT_NAME OUTPUT_NAME' >&2
    exit 2
fi

input_name=$1
output_name=$2
input="$allowed_input_root/$input_name"
output="$allowed_output_root/$output_name"

# Trong code thật cần validation path components, link/ACL và
# output overwrite policy tại operation; ví dụ chưa bao gồm
# đầy đủ logic security containment. Không chạy trước khi bổ sung.

# Chỉ minh họa command invocation đúng argument boundary:
# "$tool" --input "$input" --output "$output" --format json
# rc=$?
# if [ "$rc" -ne 0 ]; then
#     printf 'reporter failed: %d\n' "$rc" >&2
#     exit "$rc"
# fi
~~~

Mẫu “sau” **cố ý comment lời gọi thật** vì chưa có implementation cho validation/authorization và chưa có tool đã được xác minh. Nó minh họa ranh giới `executable + argv`, không phải production-ready code.

### 26.8. Điều kiện approve

- Xác minh tool binary source/version, directory permissions và CI identity.
- Có validation rõ cho `input_name`/`output_name`, kể cả path traversal, symlink và output overwrites.
- Có test root chứa spaces, filename `-draft.csv`, output exists, reporter nonzero, missing input và cwd khác.
- Code thực trả đúng status, không in success giả, và không có side effects ngoài root.
- Review deployment context/rollback/secret exposure.

### 26.9. Mẫu comment reviewer cụ thể

> “Ở đoạn `eval "$command"`, tên file đến từ positional args bị đưa lại vào Bash source parser. Với `Q1 Report.csv`, argument boundary mất; dữ liệu chứa shell metacharacters còn có thể thay đổi lệnh. Đề nghị dùng approved executable path + `args=(...)` và gọi `"$tool" "${args[@]}"`. Vui lòng bổ sung test exact argv và kiểm tra overwrite/output root.”

### 26.10. Điều không nên làm

Không chỉ thay `eval "$command"` bằng `bash -c "$command"`; cả hai đều thêm tầng parse. Không cho phép `REPORTER` là arbitrary executable chỉ vì nó là environment variable. Không đề nghị `chmod -R 777` để giải lỗi permission.

## 27. Review mẫu B — PowerShell/CMD chọn file khác ý định

**Ngữ cảnh giả định:** một Windows scheduled task gọi script PowerShell để đọc report đã được upload rồi chạy một executable native. Trong workspace tồn tại hai file khác nhau: `report[1].csv` và `report1.csv`.

### 27.1. Code trước review

~~~powershell
# ĐÂY LÀ CODE CẦN REVIEW, không chạy trên hệ thống thật.
$inputPath = $args[0]
$toolName = $env:REPORT_TOOL

if (Test-Path -Path $inputPath) {
    $command = "$toolName --input $inputPath"
    Invoke-Expression $command
}
~~~

### 27.2. Nhận xét 1 — Test-Path -Path có thể áp wildcard

Trong nhiều filesystem cmdlets, `-Path` có wildcard semantics; `[1]` có thể match một ký tự thay vì hai dấu literal. Việc `Test-Path` trả true không tự chứng minh file literal `report[1].csv` tồn tại.

### 27.3. Nhận xét 2 — Invoke-Expression tái parse source

`$command` ghép input filename và tool selector thành PowerShell source. Với spaces/quotes/metacharacters, behavior có thể sai hoặc code ngoài ý muốn được thực thi. Cần chọn executable từ nguồn đã được review rồi dùng call operator với arguments riêng.

### 27.4. Nhận xét 3 — env REPORT_TOOL quyết định program

Tên executable từ environment có thể bị launcher/parent ảnh hưởng và command discovery có alias/function/module. Với scheduled task quyền cao, tránh arbitrary executable selector; dùng trusted absolute executable path hoặc allowlist có kiểm soát.

### 27.5. Nhận xét 4 — check tồn tại không thay phép mở thật

Ngay sau `Test-Path`, target file/symlink có thể thay đổi; process identity có thể không có quyền đọc. Handle errors ở native tool/cmdlet operation thực, không coi preflight là proof success.

### 27.6. Mẫu sau review cho phần discovery và gọi tool

~~~powershell
# Minh họa trong môi trường được phép; chưa production-ready.
$exe = 'C:\Approved Tools\reporter.exe'
$inputPath = 'C:\Review Sandbox\report[1].csv'

# Chỉ đọc metadata, không mở sai wildcard candidate.
# $fileInfo = Get-Item -LiteralPath $inputPath -ErrorAction Stop

# Chỉ sau khi executable, input root/ACL và tool contract
# đã được xác minh mới gọi:
# & $exe --input $inputPath
# $rc = $LASTEXITCODE
# if ($rc -ne 0) { throw "Reporter failed with exit code $rc" }
~~~

Mẫu minh họa ranh giới literal path, explicit binary và exit status. Với PowerShell version cụ thể, còn phải test native argv; với input là untrusted path, cần authorization/containment theo filesystem, không dựa duy nhất `-LiteralPath`.

### 27.7. CMD wrapper có thể làm hỏng việc sửa đúng PowerShell

Nếu `$exe` thực ra là `reporter.cmd`, process có thể đi qua CMD parser; Windows PowerShell 5.1 và PowerShell 7.3+ còn khác native argument handling. Test actual argv của batch target, đặc biệt `%`, `!`, `&`, spaces/quotes và empty args; đừng lấy test `.exe` thay cho `.cmd`.

### 27.8. Ví dụ CMD trước review

~~~bat
@echo off
rem KHÔNG chạy với input chưa được kiểm soát:
rem set "INPUT=%~1"
rem cmd /c "reporter %INPUT%"
~~~

Nội dung `%INPUT%` có thể chịu CMD source parsing/reparse, tùy lexical context. Mục tiêu review là tránh dựng command string qua `cmd /c` khi chỉ cần gọi một native executable có interface argument rõ.

### 27.9. Comment reviewer có thể chấp nhận

> “`Test-Path -Path` có thể coi `[1]` là wildcard và `Invoke-Expression` phân tích lại filename thành PowerShell code. Đề nghị dùng `-LiteralPath` ở thao tác file, gọi approved executable path với `&`/API truyền argv phù hợp và kiểm tra `$LASTEXITCODE`. Cần regression test `report[1].csv` và `report1.csv` chứa contents khác nhau.”

### 27.10. Checklist approve của case B

- Biết PowerShell edition/version, script entrypoint, scheduled-task identity/cwd.
- Biết target là native `.exe`, `.cmd`, script hay function; xem `Get-Command -All` nếu gọi tên trần.
- Input root và permissions đã được review; `-LiteralPath` ở cmdlets hỗ trợ.
- Có actual argv test trên Windows runtime triển khai, không chỉ PowerShell string output.
- Có exit code và file-content oracle; không có output overwrite ngoài scope.

## 28. Review mẫu C — Python subprocess trong CI và container

**Ngữ cảnh giả định:** một job chạy `release-report.py` trong CI container. Code gọi `reporter` theo tên và lấy tên branch từ metadata pull request.

### 28.1. Code trước review

~~~python
import os
import subprocess

# Code giả định CẦN REVIEW; không chạy với dữ liệu thật.
branch = os.getenv("PR_BRANCH", "unknown")
command = "reporter --branch " + branch + " --output report.json"

# Nguy cơ: shell parsing + PATH lookup, đặc biệt ở untrusted CI.
# subprocess.run(command, shell=True)
~~~

### 28.2. Finding 1 — branch name bị đưa vào shell source

Tên branch có thể chứa spaces hoặc các ký tự được shell/parser diễn giải trong context ghép command string. Dùng process argument list, không `shell=True`. Nếu workflow cho PR/fork ngoài, xem threat model với tokens/permissions của runner.

### 28.3. Finding 2 — reporter chọn theo PATH của container job

`reporter` là tên trần nên có lookup tại runtime; CI image, package manager, setup action hoặc directory writable có thể ảnh hưởng. Pin executable/package artifact phù hợp policy và test identity trong **đúng image digest**.

### 28.4. Finding 3 — output path phụ thuộc cwd

`report.json` là relative path. Nó được mở theo cwd của process đích; CI job có thể checkout vào thư mục khác, reporter có thể ghi đè artifact không mong muốn. Truyền explicit output path dưới approved workspace/sandbox root, xác định overwrite policy và check result.

### 28.5. Finding 4 — script không kiểm tra status

`subprocess.run(command, shell=True)` không có `check=True` nên caller có thể tiếp tục khi reporter trả nonzero. Không chỉ kiểm tra process status, còn phải xác minh output JSON/schema/expected branch summary.

### 28.6. Mẫu sau review

~~~python
from pathlib import Path
import subprocess

# Những giá trị này minh họa config do deployment đã kiểm soát.
exe = Path("/opt/approved/bin/reporter")
workspace = Path("/workspace/project")
output = workspace / "artifacts" / "report.json"
branch = "feature/report-review"

# Chưa có checks cho output root/symlink/file permissions:
# cần bổ sung trước production.
# result = subprocess.run(
#     [str(exe), "--branch", branch, "--output", str(output)],
#     cwd=str(workspace),
#     shell=False,
#     check=True,
#     capture_output=True,
#     text=True,
#     encoding="utf-8",
#     timeout=60,
# )
~~~

Mẫu này xử lý argument boundary nhưng chưa tự chứng minh executable trusted, CLI flag grammar, branch validation, filesystem containment hoặc secure output overwrite.

### 28.7. Docker image quyết định môi trường

Host laptop có reporter 2.4 nhưng container image có reporter 2.1 là điều bình thường. Review CI nên pin image digest và package source, không tin `which reporter` ở host. Nếu `docker exec` được dùng để inspect, nhớ nó tạo process mới chứ không tự đo app process cũ.

### 28.8. Test phân biệt shell quoting và tool behavior

Dùng argv inspector trusted với branch `feature/space name` hoặc `feature/a;b` để assert một argument; tiếp theo dùng reporter test fixture và assert artifact path/content. Một lệnh thoát 0 nhưng ghi report ở cwd khác vẫn phải fail.

### 28.9. Threat model của branch names và CI secrets

Không cho PR input ảnh hưởng tool executable, options names, output outside sandbox hoặc elevated workflow. Với CI có credentials, áp least privileges, isolate external contributions và review third-party actions/packages.

### 28.10. Comment review mẫu

> “Job ghép `PR_BRANCH` vào `shell=True` nên branch string có thể bị parse thành command source. Đề nghị truyền argument list tới approved reporter path, đặt `cwd` và output dưới workspace được kiểm soát, bật kiểm tra nonzero status và xác minh report artifact. Vui lòng cung cấp test trong đúng CI image, gồm branch chứa spaces và output root có spaces.”

### 28.11. Bảng đánh giá ba case

| Case | Root cause chính | Biện pháp cần review |
| --- | --- | --- |
| Bash A | `eval`, cwd, executable từ env, output nguy hiểm | Fixed program + argv array + path policy |
| PowerShell/CMD B | Wildcard `-Path`, `Invoke-Expression`, CMD reparse | `-LiteralPath`, native argv, explicit exe |
| Python/CI C | `shell=True`, PATH/cwd của runner | Argument list, pin artifact, CI tests |

**Lưu ý:** Các “sau review” là mẫu kỹ thuật từng lớp, **không phải bản vá production hoàn chỉnh** khi thiếu root authorization, symlink/race controls, permission policy và source-of-truth của chương trình.

## 29. Bài tập code review A–Z có đáp án

Đọc từng tình huống như một đoạn PR cần đánh giá. Nhiệm vụ là **chỉ ra tầng lỗi**, viết một comment reviewer có thể hành động và xác định test/evidence cần thêm. Các output giả định không phản ánh máy hiện tại.

### Bài tập A — Bash gọi tên trần

**Đề:** Script CI chạy `reporter --version` nhưng không pin executable path. Có thể chấp nhận ngay vì tên đã cố định không?

**Đáp án:** Chưa. Tên cố định loại một số nguy cơ arbitrary user selector, nhưng vẫn phụ thuộc PATH order, shell/runner environment và file provenance. Yêu cầu xác minh binary source/version trong đúng CI image, quyền PATH entries và liệu executable có bị shadow không.

### Bài tập B — PATH thêm vào đầu

**Đề:** PR thêm `PATH="./tools:$PATH"` cho job có deploy credentials.

**Đáp án:** `./tools` là relative entry phụ thuộc cwd và có thể writable bởi code từ PR. Đây là security concern nếu tên tool được chọn từ entry đó. Chọn approved absolute directory, review ownership/permissions hoặc pin executable path; test trong context CI có quyền phù hợp.

### Bài tập C — which khác type

**Đề:** External `which reporter` báo `/usr/bin/reporter`, Bash `type reporter` báo function.

**Đáp án:** `which` tìm file candidates, còn Bash `type` phản ánh shell command namespace. Xem function definition và cách nó gọi tool thật; không kết luận external path được chạy từ output which alone.

### Bài tập D — Bash hash chưa có entry

**Đề:** `hash -t reporter` trả nonzero, trong khi `type -a` tìm thấy reporter.

**Đáp án:** Không có hash entry không chứng minh tool vắng mặt. Không clear cache hoặc sửa PATH khi chưa thấy cached path gây khác biệt.

### Bài tập E — Quote biến

**Đề:** Code chuyển `tool --input $file` thành `tool --input "$file"`. Đã hết mọi rủi ro không?

**Đáp án:** Chỉ giảm word splitting/globbing ở Bash expansion. Reviewer còn phải xem tên `tool` được chọn từ đâu, `file` có bắt đầu `-`/traversal không, cwd, permissions và file identity.

### Bài tập F — Semicolon trong biến

**Đề:** `file='a; echo SECOND'`, script dùng `printf '%s\n' "$file"`. Có command injection không?

**Đáp án:** Không ở lời gọi này: dấu semicolon trong parameter expansion quoted là data. Injection xảy ra nếu đưa value vào shell source/reparse như `eval` hoặc `bash -c`. Đừng báo false positive chỉ từ ký tự.

### Bài tập G — Dùng eval để xử lý spaces

**Đề:** Tác giả bảo `eval` cần thiết vì filename `Q1 Report.csv` có spaces.

**Đáp án:** Không. Dùng approved executable path và arguments tách riêng/array như `"$tool" "${args[@]}"`. Yêu cầu actual argv test cho filename có spaces và quotes.

### Bài tập H — Path bắt đầu dấu trừ

**Đề:** `"$tool" "$file"` với `file=-draft.csv`. Có thể tool hiểu đó là input file chắc chắn không?

**Đáp án:** Không; tool CLI parser có thể hiểu là option. Kiểm tra contract `--` hoặc named option/path syntax, test tool đọc đúng file trong sandbox.

### Bài tập I — Relative cwd

**Đề:** Script được gọi từ cron, mở `./data/report.csv` nhưng test chỉ chạy ở repository root.

**Đáp án:** Thiếu evidence cho cwd của cron process. Dùng root từ trusted config hoặc kiểm soát cwd lúc launch, test gọi từ thư mục khác.

### Bài tập J — Script output bằng redirection

**Đề:** `reporter > "$out"` và `out` có thể là symlink tới file quan trọng.

**Đáp án:** Shell redirection có thể truncate file ngay khi khởi động command. Cần output policy, quyền/root, symlink handling và atomic/recovery design; quote không giải quyết overwrite.

### Bài tập K — Symlink chain

**Đề:** `type -P reporter` trả `/usr/local/bin/reporter`, là symlink đến `current`.

**Đáp án:** Chưa xác minh executable final; cần metadata/link chain, package provenance và môi trường deployment. File target có thể đổi, TOCTOU không được loại trừ chỉ bằng `readlink` preflight.

### Bài tập L — Shebang qua env

**Đề:** Script path là absolute nhưng shebang `#!/usr/bin/env python3`.

**Đáp án:** `env` tìm interpreter qua PATH khi script được thực thi theo cơ chế shebang; có thêm một lookup. Reviewer cần kiểm tra interpreter/version và PATH/trust context của launcher.

### Bài tập M — Pipeline exit

**Đề:** Bash dùng `reporter ... | tee result.log`, chỉ xem `$?` và nhận 0.

**Đáp án:** Theo mặc định Bash pipeline status thường theo command cuối; reporter upstream có thể fail. Dùng `pipefail`/`PIPESTATUS` phù hợp, chụp status ngay và assert artifact hợp lệ. `tee` có thể ghi log dù reporter lỗi.

### Bài tập N — PowerShell wildcard

**Đề:** `Get-Content -Path $file` dùng tên literal `[draft].txt`.

**Đáp án:** Nhiều cmdlets xem `-Path` như wildcard. Dùng `-LiteralPath` nếu hỗ trợ, thêm test hai file có nội dung khác nhau để chứng minh không mở nhầm.

### Bài tập O — PowerShell call operator

**Đề:** Tác giả đổi `Invoke-Expression "$exe --input $file"` thành `& $exe --input $file`.

**Đáp án:** Cải thiện vì bỏ reparse code string; vẫn cần xác minh `$exe` là trusted path/command, target native argument behavior theo PowerShell version và CLI option handling của `$file`.

### Bài tập P — Start-Process ArgumentList

**Đề:** PowerShell dùng `Start-Process -ArgumentList @('--input','Q1 Report.csv')` rồi nói “mỗi phần tử luôn là một argv”.

**Đáp án:** Không bảo đảm chung: cách API dựng command line và target parser có khác nhau. Yêu cầu inspector test đúng runtime, hoặc `ProcessStartInfo.ArgumentList` nếu .NET version hỗ trợ, với kiểm tra executable FileName.

### Bài tập Q — CMD delayed expansion

**Đề:** File name `a!b.csv` biến đổi trong batch dùng `EnableDelayedExpansion`.

**Đáp án:** Cần review `!VAR!` expansion và từng lớp CMD parsing; tên file chứa `!` không tự bất hợp lệ trên Windows. Test với `Enable/DisableDelayedExpansion` theo path thực thay vì dùng Bash escaping.

### Bài tập R — PATHEXT

**Đề:** Windows folder có `reporter.cmd` và `reporter.exe`, task gọi `reporter` không extension.

**Đáp án:** Tùy shell/PATHEXT/launcher, file được chọn có thể khác. Nếu cần native exe, pin path+extension và xác minh source. Đừng sửa PATHEXT toàn hệ để chữa một job.

### Bài tập S — Python shell=False

**Đề:** `subprocess.run(["reporter","--input",user_file], shell=False)`. Có tự ngăn mọi lạm dụng không?

**Đáp án:** Không. Thường tránh shell reparse cho native program nhưng executable vẫn lookup theo environment; option injection, traversal, output policy và Windows batch nuance còn tồn tại. Reviewer cần allowlist program và validate inputs.

### Bài tập T — Prefix string path check

**Đề:** Python dùng `str(candidate).startswith("/srv/reports")` để ngăn đọc ngoài root.

**Đáp án:** Sai với `/srv/reports-old`. Dùng path-aware comparison/OS APIs và xử lý symlink/TOCTOU tại open thật; không coi `resolve` preflight là security guarantee tuyệt đối.

### Bài tập U — Correct interpreter

**Đề:** `python --version` và `pip --version` báo khác môi trường.

**Đáp án:** Xác minh `sys.executable` của app và `/path/to/app/python -m pip --version`, venv config và package locations. Không cài global package chỉ để phiên bản trông giống nhau.

### Bài tập V — npm run

**Đề:** `eslint` trong `npm run lint` khác `eslint` ngoài terminal.

**Đáp án:** Npm script runner thường đưa `node_modules/.bin` vào PATH, nên local CLI được chọn. Reviewer nên test đúng npm script context và package lockfile, không suy từ global executable.

### Bài tập W — CI secrets

**Đề:** PR từ fork có thể thay `./bin/reporter` trong PATH của runner có deploy key.

**Đáp án:** Có trust-boundary risk nghiêm trọng. Giới hạn permissions/secrets trong external PR jobs, dùng approved binary/path, review writable directories và isolate pipeline; không chạy candidate nghi vấn.

### Bài tập X — Docker exec env

**Đề:** Reviewer chạy `docker exec container env` và kết luận app process dùng y hệt PATH đó.

**Đáp án:** `docker exec` tạo process mới, không đo environment của app process đã chạy từ trước. Cần đúng container/image/entrypoint và app process diagnostics; quyền/provenance cũng phải rõ.

### Bài tập Y — Version mới hơn

**Đề:** Reviewer thấy JDK 17 trong build, trong laptop có JDK 21 và đòi nâng ngay.

**Đáp án:** Cần đọc project/toolchain compatibility requirement trước. JDK 17 có thể được pin hợp lệ; không nâng chỉ vì mới hơn hoặc để mọi terminal cho cùng version.

### Bài tập Z — Khi nào approve?

**Đề:** Đã sửa quoting, `shellcheck` sạch, reporter trả 0; nhưng chưa biết output path bị ghi và CI executable source.

**Đáp án:** Chưa đủ với job có tác động ghi quan trọng. Cần runtime executable identity/provenance, allowed output root/overwrite policy, actual argv/file-content assertions và test trong đúng CI context; nếu thiếu quyền, đánh dấu `NEEDS_RUNTIME_VERIFICATION`.

### 29.1. Bảng đúng/sai củng cố

| Nhận định | Đúng/Sai | Lý do |
| --- | --- | --- |
| Quote `"$tool"` chứng minh binary được trust | Sai | Chỉ ảnh hưởng parsing |
| Mọi command word đều được tìm trên PATH | Sai | Builtin/alias/function/cmdlet |
| External `which` luôn phản ánh Bash alias | Sai | Thường không có shell state |
| `type -a` hữu ích để xem nhiều meanings trong Bash | Đúng | Shell-aware |
| `command -v` luôn trả absolute file path | Sai | Có thể builtin/function/alias |
| Bash hash table trống chứng minh tool chưa cài | Sai | Chưa cache |
| Tên có slash trong POSIX shell thường không tra PATH | Đúng | Path explicit |
| `$file` unquoted có thể word-split/glob trong Bash | Đúng | Expansion semantics |
| Dấu `;` trong biến quoted tự trở thành command separator | Sai | Không tự reparse |
| `eval` có thể tái parse data thành shell code | Đúng | Ranh giới data/code |
| `"$@"` giữ nhiều positional arguments của Bash | Đúng | Khi quoted |
| `--` được tất cả CLI hỗ trợ | Sai | Phụ thuộc target |
| Quoting loại bỏ path traversal | Sai | Filesystem policy khác |
| `exists` preflight loại bỏ symlink race | Sai | TOCTOU |
| Absolute executable path đảm bảo không có tampering | Sai | File/link/parent trust |
| `-LiteralPath` ngăn PowerShell wildcard matching | Đúng | Với cmdlet hỗ trợ |
| `-LiteralPath` tự kiểm tra authorization | Sai | Không thay ACL/root policy |
| PowerShell `where` thường alias `Where-Object` | Đúng | Windows locator là where.exe |
| `Start-Process -ArgumentList` luôn giữ exact argv | Sai | API/native parser khác |
| CMD `PATHEXT` có thể ảnh hưởng file được chọn | Đúng | Theo shell/search rules |
| `.cmd` luôn giống native `.exe` khi gọi từ Python | Sai | Có thể qua CMD parsing |
| Python `shell=False` loại bỏ mọi rủi ro executable | Sai | Lookup/CLI/path còn |
| CI process luôn có PATH từ terminal developer | Sai | Environment riêng |
| Docker exec env là app process environment | Sai | Process exec mới |
| Version flag là bằng chứng đầy đủ về provenance | Sai | Vẫn thực thi program |
| Process trả 0 chứng minh đúng file được ghi | Sai | Cần business oracle |
| Static lint sạch thay runtime integration tests | Sai | Không biết filesystem/runtime |
| Reviewer phải phân biệt fact và hypothesis | Đúng | Tránh kết luận giả |

## 30. Checklist review trước khi approve script

Checklist dưới đây dùng cho code review thực tế. Không nhất thiết mọi điều áp dụng cho mọi script; nếu không áp dụng, ghi lý do thay vì đánh dấu “đã xác minh” khi không có evidence.

### 30.1. Entry point, shell và môi trường

- [ ] Tôi đã xác định script được gọi từ Bash, POSIX sh, PowerShell, CMD, Python, CI, service hay launcher khác?
- [ ] Tôi biết shebang/script extension có thực sự quyết định interpreter trong entrypoint này không?
- [ ] Tôi đã phân biệt interactive/login/non-interactive startup và các profile được load?
- [ ] Tôi biết working directory của **process thực thi**, không mặc định script directory?
- [ ] Tôi đã xác định local/SSH/WSL/container/IDE/CI/service context?
- [ ] Tôi đã xác định user, quyền, network/filesystem mounts và sensitive credentials của job?
- [ ] Tôi không suy PATH của service từ PATH của terminal reviewer?
- [ ] Tôi đã xác định PATH/PATHEXT từ cấu hình được quản lý, không chỉ từ laptop?
- [ ] Tôi đã xem khả năng môi trường thay đổi giữa setup step và runtime step?
- [ ] Tôi có thể nói rõ version/toolchain mà project thực sự cần?

### 30.2. Command discovery và provenance

- [ ] Tên command external đã được inventory, kể cả commands nằm trong wrapper/function?
- [ ] Tôi phân biệt alias, function, builtin/cmdlet và native executable?
- [ ] Với Bash, tôi biết khi nào dùng `type -a`, `command -v` và `hash -t`?
- [ ] Tôi không coi external `which` là ground truth duy nhất?
- [ ] Tôi không clear Bash hash trước khi lưu evidence khi đang điều tra?
- [ ] Với PowerShell, tôi biết `Get-Command -All` cùng `CommandType`/`Definition`/`Path`?
- [ ] Với Windows, tôi đã xét `where.exe`, current directory và `PATHEXT` khi cần?
- [ ] Tôi không nhầm Windows PowerShell `where` với `where.exe`?
- [ ] Nếu cần một executable cụ thể, path đã được pin từ trusted source hay allowlist?
- [ ] Tôi biết directory chứa binary có thể bị bên không tin cậy ghi hay không?
- [ ] Tôi đã xem symlink/junction, script shebang, wrapper hoặc shim chain?
- [ ] Tôi không coi absolute executable path là bằng chứng đủ về integrity?
- [ ] Tôi đã xác minh đúng interpreter/runtime của target khi cần, không chỉ launcher path?
- [ ] Tôi không chạy `--version`/`--help` của binary bị nghi tampering?
- [ ] Tôi đã xét dependency/plugin/DLL/library lookup ở những job có yêu cầu provenance cao?

### 30.3. Dữ liệu, quoting và argument boundaries

- [ ] Tôi đã đánh dấu nguồn các input values: user, config, env, command output, PR metadata?
- [ ] Tôi không ghép user-controlled path/branch vào source string rồi gọi `eval`/`bash -c`?
- [ ] Tôi không dùng `Invoke-Expression` với data khi chỉ cần truyền args?
- [ ] Tôi không tạo một `cmd /c` command string từ input không tin cậy?
- [ ] Trong Bash, các path literals được dùng dưới dạng `"$var"` hoặc array elements?
- [ ] Với Bash wrapper, `"$@"` được dùng khi phải chuyển nguyên từng argument?
- [ ] Với Python, native subprocess được nhận executable và argument list khi phù hợp?
- [ ] Tôi đã xét native argv behavior theo PowerShell version và target executable?
- [ ] Tôi không coi `Start-Process -ArgumentList` bảo đảm exact argv trong mọi runtime?
- [ ] Nếu gọi Windows batch, tôi đã review CMD percent/delayed expansion và reparse?
- [ ] Tôi đã test filename có space cả ở basename và parent directory?
- [ ] Tôi đã test leading dash, quotes, brackets, wildcard-looking, empty string và Unicode?
- [ ] Tôi phân biệt data string chứa semicolon với shell code thực sự được parse?
- [ ] Tôi đã kiểm tra target CLI có hỗ trợ end-of-options `--` hay không?
- [ ] Tôi không cho user tự chọn arbitrary executable/flag names ngoài approved operations?
- [ ] Tôi đã kiểm tra output và input paths theo authorization riêng, không chỉ quote?
- [ ] Tôi không dùng `ls` output/newline list như filename-record format trên POSIX?
- [ ] Tôi đã xét shell-specific syntax thay vì áp Bash escaping lên PowerShell/CMD?

### 30.4. Filesystem identity và tác động phụ

- [ ] Mọi relative paths đều có base/cwd contract rõ?
- [ ] Tôi đã phân biệt file path với directory path và missing/empty values?
- [ ] Tôi không dùng string prefix để kiểm tra path containment?
- [ ] Tôi đã xét path traversal, symlink, reparse points, mounts và link-target trust?
- [ ] Tôi biết preflight `exists`/`resolve` không chống mọi TOCTOU races?
- [ ] Tôi có chính sách overwrite/no-clobber/atomicity hoặc rollback cho file output?
- [ ] Tôi đã xét shell redirection có thể truncate file trước khi child chạy?
- [ ] Tôi đã xem permission/ownership/ACL, không “fix” bằng tăng quyền vô cớ?
- [ ] Tôi đã xét Windows drive-relative/UNC/reserved names khi hỗ trợ Windows?
- [ ] Tôi đã xét case sensitivity và Unicode normalization trên filesystems đích?
- [ ] Tôi đã kiểm tra filename đầu `-` ở cả shell và parser của tool?
- [ ] Tôi biết process nào thực mở/ghi file sau wrapper/launcher khi cần?
- [ ] Tôi có test kiểm chứng actual file content/identity, không chỉ file size hoặc exit 0?
- [ ] Không có thao tác xóa/ghi ra ngoài sandbox trong tests?
- [ ] Tôi có cleanup/recovery cho partial failures và jobs chạy lại?

### 30.5. Lỗi, logs và tính có thể tái hiện

- [ ] Exit code child được kiểm tra/propagate trong Bash/PowerShell/CMD/Python đúng cơ chế?
- [ ] Tôi đã xét pipeline error masking (`pipefail`/`PIPESTATUS` khi phù hợp)?
- [ ] Tôi biết `set -e` không tự bảo đảm mọi failures đều abort?
- [ ] Tôi đã kiểm tra status, stdout, stderr và output schema tách biệt?
- [ ] Tôi không in “Success” trước khi xác minh operation thực?
- [ ] Tôi có thời gian chờ, retry policy và idempotence phù hợp?
- [ ] Tôi không dump toàn bộ environment/argv/credentials vào logs?
- [ ] Log filename chứa newline/control chars được escaped/structured?
- [ ] Tôi có thể gắn output artifact với operation/case ID được phép chia sẻ?
- [ ] Tôi biết process runtime hiện tại khác lookup ở terminal mở mới?
- [ ] Tôi phân biệt fact, inference, runtime verification gap và blocker?
- [ ] Tôi đã kiểm tra code với đúng OS/shell/edition và deployment launcher?
- [ ] Có regression tests cho spaces, Unicode, CLI option, wrong cwd và failures?
- [ ] Tôi không coi SKIP do platform limitation là PASS?
- [ ] Tôi không coi linter/static check clean thay cho integration evidence?

### 30.6. Mẫu đánh giá mức độ ưu tiên

| Mức | Khi nào cân nhắc | Hành động review |
| --- | --- | --- |
| **Blocker nghiêm trọng** | Untrusted path/command có thể thực thi dưới quyền cao, ghi/xóa ngoài root hoặc lộ secrets | Dừng merge/thi hành, yêu cầu security owner và fix boundary |
| **Major** | Có khả năng chọn nhầm binary, output file, interpreter hoặc nuốt lỗi gây mất dữ liệu | Yêu cầu code change + regression test trước merge |
| **Moderate** | Portability/cwd/quote bug có điều kiện, impact hạn chế | Đề xuất fix có test trong phạm vi supported |
| **Minor** | Diagnostic chưa rõ, test coverage bổ sung, lỗi format không gây đổi hành vi | Comment cải thiện, không thổi phồng thành security issue |
| **Needs evidence** | Chưa có quyền runtime/CI hoặc deployment contract chưa xác định | Yêu cầu evidence có chủ sở hữu, không suy đoán |

Severity phụ thuộc **quyền, nguồn dữ liệu, khả năng tái hiện, tác động nghiệp vụ và điều kiện bảo mật**, không phụ thuộc riêng việc mã có xuất hiện `eval` hay `PATH`. Ngay cả cú pháp nhìn nguy hiểm trong một bài test hoàn toàn cô lập cũng cần được đánh giá theo threat model thực.

### 30.7. Năm câu hỏi chốt trước khi approve

1. **Tên lệnh trong mã nguồn đã được ai kiểm soát?** Có thể là alias/function/builtin/extension khác không?
2. **File hoặc shim được chọn trong environment đích là gì?** Có thể bị shadow hoặc thay bởi người ít tin cậy không?
3. **Process thật nhận những arguments và environment nào?** Có tái parse dữ liệu thành shell code không?
4. **File nào thực sự bị đọc/ghi, bởi quyền nào?** Có traversal, symlink, overwrite hay race không?
5. **Bằng chứng nào chứng minh công việc đúng?** Có runtime identity, exit status, output oracle, regression test và rollback chưa?

### 30.8. Sơ đồ quyết định ngắn

~~~text
Source command / path
         |
         v
Shell/parser/launcher xác định?
       /   \
     No     Yes
     |       |
 Yêu cầu     v
 evidence  Command name có trusted source?
             /   \
           No     Yes
           |       |
       Block/fix   v
       allowlist  Command resolution/file identity rõ?
                   /   \
                 No     Yes
                 |       |
              Verify     v
             PATH/shim  Args được truyền như data?
                          /   \
                        No     Yes
                        |       |
                    Fix parser  v
                              Root/permissions/side effects hợp lệ?
                                  /   \
                                No     Yes
                                |       |
                             Fix policy v
                                      Runtime tests và status đạt?
                                          /   \
                                        No     Yes
                                        |       |
                                     Request   Có thể approve
                                     evidence  trong scope
~~~

**Kết luận:** Trong review shell script, câu hỏi **“đường dẫn và chương trình thực tế sẽ chạy”** phải được trả lời bằng **nhiều lớp bằng chứng**, không chỉ kiểm tra có dấu nháy hoặc xem `--version`. Hãy lần từ source, shell parser, alias/function/cmdlet, PATH/PATHEXT/cache, file identity và symlink/shim cho tới interpreter/process, argv, quyền và tài nguyên bị đọc/ghi. Bash cần quote/arrays/`"$@"` và tránh `eval` với dữ liệu; PowerShell cần phân biệt `Get-Command`, `-LiteralPath`, native args và `Invoke-Expression`; CMD có percent/delayed expansion và batch reparse; Python nên dùng process argv list và filesystem APIs với authorization riêng. Chỉ approve khi executable source đáng tin, input/output paths được kiểm soát, failure/status được xử lý, test chạy trong **đúng environment triển khai** và mọi giả định còn thiếu được ghi rõ. Review tốt không chỉ bắt lỗi mà còn giúp người viết tạo automation **an toàn, tái hiện được, có thể kiểm chứng và dễ bảo trì**.
