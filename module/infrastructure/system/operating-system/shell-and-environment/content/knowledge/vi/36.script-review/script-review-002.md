# Kiểm tra kế thừa, phạm vi và thứ tự ưu tiên cấu hình

## 1. Vì sao review script phải hỏi “giá trị này đến từ đâu?”

Một shell script có thể chạy đúng trên máy lập trình nhưng dùng nhầm database, sai executable hoặc sai quyền khi chuyển sang CI. Khi kiểm tra, bạn thấy:

~~~bash
printf 'Target environment: %s\n' "$APP_ENV"
deploy-tool --target "$APP_ENV"
~~~

Nhìn riêng hai dòng này chưa đủ trả lời:

- <code>APP_ENV</code> do script đặt hay do **process cha** truyền vào?
- Nó là shell variable chưa được export, hay environment variable đã được export?
- Nó bị file cấu hình, command-line option, profile hoặc CI job ghi đè ở bước nào?
- Nếu chạy trong subshell, script được <code>source</code>, chạy bằng <code>bash script.sh</code> hoặc được gọi qua <code>sudo</code>, có thấy cùng giá trị không?
- <code>deploy-tool</code> nào được chọn từ <code>PATH</code>, alias, function hay module?
- Giá trị cuối cùng được quyết định theo **quy tắc ưu tiên của chính ứng dụng** hay chỉ theo thứ tự các lệnh assignment?

Bài **“Kiểm tra kế thừa, phạm vi và thứ tự ưu tiên cấu hình”** thuộc chương **Đánh giá script** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Theo mục tiêu module, người học cần làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát, script, kiểm soát tiến trình và cấu hình PATH; đồng thời phân biệt Bash, PowerShell và CMD để tự động hóa an toàn, dễ kiểm tra.

Trong review, một script không chỉ là chuỗi câu lệnh. Nó còn là **điểm giao giữa launcher, môi trường process, startup files, config files, arguments, command resolution và nguồn bí mật**. Nếu bỏ qua chuỗi nguồn gốc này, một thay đổi tưởng nhỏ có thể làm hành vi giữa local, CI và service trở nên khác nhau.

**Mục tiêu học tập:**

1. Phân biệt **kế thừa**, **phạm vi** và **thứ tự ưu tiên** của cấu hình, không dùng chúng như ba từ đồng nghĩa.
2. Đọc sơ đồ process tree để xác định biến nào có thể đi từ parent tới child, biến nào không thể ngược lại.
3. Review Bash: <code>export</code>, <code>source</code>, subshell, function <code>local</code>, startup files, <code>PATH</code>.
4. Review PowerShell: process environment, scopes, script/dot-sourcing, modules, profiles, preference variables.
5. Review CMD: <code>set</code>, <code>setlocal</code>, <code>endlocal</code>, percent/delayed expansion, <code>ERRORLEVEL</code>.
6. Lập bảng **config precedence contract** cho một CLI hoặc ứng dụng; không giả định mọi tool có cùng thứ tự.
7. Truy vết được provenance của giá trị cuối cùng mà không ghi credentials vào logs.
8. Phát hiện xung đột giữa flags, environment, config files, defaults và launchers như CI/systemd/Task Scheduler.
9. Thiết kế tests độc lập với profile cá nhân, PATH ngẫu nhiên và trạng thái terminal.
10. Viết nhận xét code review có bằng chứng, cách khắc phục, regression tests và giới hạn còn chưa xác minh.

**Phạm vi an toàn:** ví dụ sử dụng thư mục lab, giá trị giả và process không đặc quyền. Không in toàn environment nếu có secrets, không tự sửa registry/ACL/sudoers/service production, không <code>source</code> file không tin cậy, không dùng <code>eval</code>/<code>Invoke-Expression</code> để “lấy config cho nhanh”.

## 2. Ba khái niệm độc lập: kế thừa, phạm vi, ưu tiên

| Khái niệm | Câu hỏi | Điều cần review |
| --- | --- | --- |
| **Kế thừa** (*inheritance*) | Process/phiên mới lấy giá trị ban đầu từ đâu? | Launcher, parent-child, exported environment, startup chain |
| **Phạm vi** (*scope*) | Assignment hoặc function tồn tại ở đâu và đến khi nào? | Shell current/subshell, function local/global, PowerShell script/module, CMD setlocal |
| **Thứ tự ưu tiên** (*precedence*) | Khi nhiều nguồn cùng đặt một key, nguồn nào thắng? | CLI flags, config file, env, defaults, override order, tool-specific rules |

Ví dụ dễ nhầm:

~~~bash
APP_MODE=check
bash -c 'printf "Child sees: <%s>\n" "$APP_MODE"'
~~~

Trong Bash thông thường, <code>APP_MODE</code> vừa được gán là shell variable nhưng **chưa export**, nên child Bash thường **không nhận** giá trị đó qua environment. Nếu một biến cùng tên đã từng được đánh dấu exported từ trước, assignment sau vẫn có thể giữ export attribute; vậy một bài review cần kiểm tra **trạng thái ban đầu** trước khi kết luận.

~~~bash
export APP_MODE=check
bash -c 'printf "Child sees: <%s>\n" "$APP_MODE"'
~~~

Bây giờ child được kế thừa giá trị qua process environment khi khởi tạo. Điều này là **kế thừa**, chưa nói CLI flag <code>--mode=report</code> có được ứng dụng ưu tiên cao hơn environment hay không.

### 2.1. Một phép thử ba chiều

~~~text
Parent shell:   exported APP_MODE=check
  |
  +-- child shell: inherits APP_MODE=check
        |
        +-- config file says APP_MODE=report
        |
        +-- CLI argument --mode=validate

Question A: child initially sees which value?     -> inheritance
Question B: editing APP_MODE in child changes whom? -> scope
Question C: application finally chooses which?     -> precedence policy
~~~

Kết quả câu C **không thể suy** chỉ từ tên flag hay cách biến được truyền. Ứng dụng phải công bố hoặc cài đặt precedence, và reviewer cần xác minh bằng source/tests.

### 2.2. Một giá trị có thể đi qua nhiều lớp trước khi được dùng

Ví dụ một key <code>TIMEOUT</code>:

- CI đặt <code>TIMEOUT=10</code> cho runner.
- Shell startup file đổi thành <code>TIMEOUT=15</code>.
- Script source file chứa <code>TIMEOUT=20</code>.
- CLI được gọi với <code>--timeout 30</code>.
- Ứng dụng có default 5 khi không có nguồn khác.

**Không mặc định giá trị cuối là 30** nếu chưa biết ứng dụng parse flag/config thế nào; một launcher có thể bỏ qua flag, tool có thể không hỗ trợ flag, hoặc script có thể không truyền flag đúng chỗ. Review phải tách **giá trị shell** trước lệnh gọi và **giá trị effective** bên trong ứng dụng.

## 3. Process tree: parent truyền môi trường, child không sửa ngược parent

Một process được hệ điều hành tạo ra với một tập environment strings tại thời điểm khởi chạy, thường dựa trên môi trường mà launcher truyền hoặc kế thừa. Child có thể thay môi trường **của chính nó**, nhưng không thể dùng một assignment thông thường để trực tiếp sửa environment của parent process đã chạy.

~~~mermaid
flowchart TD
    A["Terminal / CI / service launcher"] --> B["Parent Bash hoặc PowerShell"]
    B -->|"Exported/inherited env snapshot"| C["Child shell"]
    B -->|"Exported/inherited env snapshot"| D["Native executable"]
    C -->|"Child sets variable"| E["Grandchild"]
    C -.->|"Không sửa ngược env của parent"| B
    E -.->|"Không sửa ngược env của grandparent"| B
~~~

### 3.1. Environment không phải một bảng dữ liệu dùng chung

Khi child khởi động, nó có một **bản environment của riêng mình**. Nếu parent sau đó sửa một biến, child đã chạy không tự cập nhật theo. Nếu child sửa biến, parent không tự thay.

Một process có thể giao tiếp với parent qua stdout, IPC, file hay API, và parent **có thể chủ động** nhận output đó rồi cập nhật state của mình. Đừng nhầm cơ chế trao đổi dữ liệu có chủ đích với khả năng child trực tiếp sửa môi trường parent.

### 3.2. Process environment và shell variables là hai lớp khác nhau

Trong Bash, một biến shell chưa export vẫn có thể dùng ở current shell, nhưng không mặc nhiên nằm trong environment khi exec child. Trong PowerShell, <code>$env:NAME</code> đại diện environment của process; <code>$NAME</code> thông thường là một biến PowerShell trong scope, không tự trở thành environment variable.

### 3.3. Launcher có thể truyền một môi trường được xây lại

Không phải mọi launcher đơn giản dùng nguyên environment cha. CI runner, systemd, Windows Task Scheduler, <code>sudo</code>, container runtime và SSH server có thể xây/sanitize/chèn các biến riêng. Cần kiểm tra **environment thực của task** chứ không suy từ terminal của người đang review.

## 4. Quy trình đọc script theo nguồn gốc cấu hình

Khi code review, trước khi tranh luận “giá trị nào thắng”, hãy lập danh sách nguồn:

1. **Built-in defaults:** giá trị hardcoded trong tool hoặc wrapper.
2. **Config files:** path, schema, owner, thời điểm đọc.
3. **Environment:** inherited từ launcher và những assignment/export sau đó.
4. **CLI flags/arguments:** options truyền tới executable thật, thứ tự parsing.
5. **Startup configuration:** shell profile/rc, BASH_ENV, PowerShell profiles, CMD AutoRun khi áp dụng.
6. **Runtime overlays:** feature flags, network config, secret stores, remote config.
7. **Dynamic state:** cwd, PATH/module path, temporary variables, config được reload khi chạy.

### 4.1. Dùng bảng provenance theo từng key quan trọng

| Key | Nguồn ban đầu | Ghi đè trong script? | Effective consumer | Rủi ro |
| --- | --- | --- | --- | --- |
| <code>APP_ENV</code> | CI job config | Có, source file | deploy client | Deploy sai môi trường |
| <code>PATH</code> | Runner image | Có, startup script | command lookup | Dùng nhầm binary |
| <code>HOME</code> | OS/launcher | Không | runtime config lookup | Đọc sai profile |
| <code>DB_URL</code> | Secret store | Có thể, .env | application | Lộ/đổi đích dữ liệu |
| <code>LOG_LEVEL</code> | default | CLI flag | logger | Log quá nhiều/bỏ logs |
| <code>LC_ALL</code> | launcher | command-scoped | parser/sort | Đổi thứ tự/culture |

Các dòng là minh họa; **effective source phải được chứng minh** bằng behavior/documentation của tool trong hệ thống thật.

### 4.2. Những dấu hiệu cần tìm trong code

| Nhóm | Dấu hiệu |
| --- | --- |
| Bash | <code>export</code>, <code>unset</code>, <code>source</code>/<code>.</code>, <code>local</code>, <code>readonly</code>, <code>declare -x</code> |
| Shell startup | <code>bash -l</code>, <code>-i</code>, <code>BASH_ENV</code>, <code>.bashrc</code> |
| Path resolution | <code>PATH=...</code>, <code>command -v</code>, function/alias definitions |
| PowerShell | <code>$env:</code>, <code>Set-Variable</code>, <code>Set-Item Env:</code>, <code>. $path</code>, <code>Import-Module</code> |
| CMD | <code>set</code>, <code>setlocal</code>, <code>endlocal</code>, <code>%VAR%</code>, <code>!VAR!</code>, <code>call</code> |
| App CLI | <code>--config</code>, <code>--profile</code>, <code>--env</code>, <code>--no-...</code>, flags đối nghịch |
| CI/services | Workflow env overlays, scheduler account, working directory, service unit environment |

Không phải dòng nào có chữ <code>config</code> đều nạp dữ liệu theo cùng semantics. Đọc parser và nơi key được tiêu thụ, không chỉ tên file.

## 5. Precedence là hợp đồng của ứng dụng, không phải luật chung của mọi shell

Một mô hình phổ biến là:

~~~text
explicit CLI flag > environment > configuration file > default
~~~

Nhưng đây **chỉ là một lựa chọn thiết kế**. Tool khác có thể cho config file override environment, profile override global config, multiple <code>--config</code> theo thứ tự cuối thắng, hoặc environment được dùng để **chọn file config** chứ không định giá trị cuối.

### 5.1. Bảng giả lập để phân biệt “precedence” và “assignment order”

Giả sử ứng dụng DemoApp công bố:

| Nguồn | Ví dụ | Ưu tiên giả định |
| --- | --- | --- |
| CLI flag | <code>--mode validate</code> | 1 (cao nhất) |
| Environment | <code>DEMO_MODE=report</code> | 2 |
| Config file | <code>mode: check</code> | 3 |
| Built-in default | <code>mode=check</code> | 4 |

Nếu bốn nguồn đều hiện diện và parser tuân đúng hợp đồng này, mode cuối là <code>validate</code>. Nhưng nếu shell wrapper **không truyền CLI flag** tới ứng dụng hoặc gắn flag sai vị trí, kết quả có thể khác.

### 5.2. Dấu hiệu bất thường trong review

~~~bash
MODE=check
. ./settings.sh
MODE=report
demo-tool --mode "$MODE"
~~~

Ở cấp current shell, assignment sau cùng thường đặt <code>MODE=report</code>. Nhưng settings file có thể còn làm việc khác, có side effects hoặc thay functions/PATH. Ở cấp ứng dụng, flag có thể thắng config file **nếu parser hỗ trợ flag đó**. Không kết luận chỉ nhìn thứ tự bốn dòng.

### 5.3. Precedence có thể thay theo từng key

Một ứng dụng có thể ưu tiên CLI cho <code>--port</code> nhưng bắt buộc lấy credentials từ protected store, hoặc merge một số danh sách và override những scalar keys. Reviewer phải hỏi:

- Có merge sâu (deep merge) hay replace toàn object?
- Với arrays, append hay replace?
- Null/empty có nghĩa “xóa giá trị”, “mặc định” hay lỗi?
- Keys có case-sensitive không?
- Nguồn nào được phép ghi secrets?
- Thay config có cần restart/reload hay được đọc mỗi invocation?

**Đừng tự tạo một precedence table chung** nếu chưa có spec hoặc tests cho từng nhóm key.

## 6. Một mô hình debug đúng: tách “được truyền” với “được chọn”

Một lần review nên phân biệt tối thiểu ba checkpoint:

~~~mermaid
flowchart LR
    A["Launcher env + startup sources"] --> B["Shell effective variables"]
    B --> C["Child process env + argv"]
    C --> D["Application config parser / precedence"]
    D --> E["Effective application settings"]
    E --> F["Observed behavior"]
~~~

- **Checkpoint B:** biến và command resolution trong shell trước khi gọi.
- **Checkpoint C:** argv/environment thực sự đến child process.
- **Checkpoint E:** cấu hình mà app cuối cùng chọn sau parser/precedence.

### 6.1. Giá trị đúng ở B không bảo đảm đúng ở C

Một shell variable chưa export có thể tồn tại ở B nhưng không đi vào child ở C. Quoting sai có thể làm flag <code>--mode "safe test"</code> bị tách thành hai arguments. Một wrapper có thể xây argv rồi gọi qua <code>eval</code>, khiến parser chạy lại.

### 6.2. Giá trị đúng ở C không bảo đảm đúng ở E

Application có thể đọc config file ưu tiên cao, bỏ qua một environment key không nhận diện, parse CLI option lần cuối hoặc áp policy override. Khi cần debug, tìm API/log an toàn của app cho **effective non-secret settings**; không in mọi environment variable rồi cho rằng đó là cấu hình đã được dùng.

### 6.3. Behavioral test là bằng chứng quan trọng

Docs mô tả precedence nhưng code version cụ thể có thể có bug; một output log về effective config cũng có thể được ghi trước khi override sau cùng. Khi review critical automation, dùng **small controlled tests** với các giá trị sentinel khác nhau và assert behavior, không chỉ dựa vào trực giác.


## 7. Bash: shell variable và exported environment variable

Trong Bash, <code>NAME=value</code> tạo hoặc gán một shell variable trong shell hiện tại. <code>export NAME</code> đánh dấu variable để được đưa vào environment của child processes. <code>export NAME=value</code> làm cả hai.

### 7.1. Thử nghiệm cô lập bằng subshell

~~~bash
(
    unset LESSON_SCOPE

    LESSON_SCOPE=local-only
    printf 'Current shell: %s\n' "$LESSON_SCOPE"

    /bin/sh -c 'printf "Child before export: <%s>\n" "$LESSON_SCOPE"'

    export LESSON_SCOPE
    /bin/sh -c 'printf "Child after export: <%s>\n" "$LESSON_SCOPE"'
)
~~~

**Kết quả kỳ vọng:** trong subshell, dòng đầu hiển thị <code>local-only</code>; child trước export thấy biến rỗng/không tồn tại; child sau export nhận <code>local-only</code>. Bài lab dùng <code>unset</code> trong subshell để loại thuộc tính export cũ, không làm thay shell terminal của người học.

**Điểm review:** một biến chưa export là nguyên nhân thường gặp khi script chứa <code>APP_CONFIG=...</code> rồi chạy <code>python</code>, <code>node</code>, <code>git</code> hoặc binary cần đọc environment từ process của chính nó.

### 7.2. Attribute export không đồng nghĩa thời điểm snapshot

~~~bash
(
    export LESSON_SCOPE=first
    /bin/sh -c 'printf "Child A: %s\n" "$LESSON_SCOPE"'

    LESSON_SCOPE=second
    /bin/sh -c 'printf "Child B: %s\n" "$LESSON_SCOPE"'
)
~~~

Nếu variable vẫn có export attribute, child A nhận <code>first</code> còn child B nhận <code>second</code>. Không có một environment object dùng chung giữa hai child. Mỗi child nhận environment tại **thời điểm chính nó được tạo**.

### 7.3. Variable tạm thời đặt trước command

~~~bash
(
    unset LESSON_SCOPE

    LESSON_SCOPE=only-this-command /bin/sh -c \
        'printf "Child: %s\n" "$LESSON_SCOPE"'

    printf 'Parent after: <%s>\n' "${LESSON_SCOPE-}"
)
~~~

Trong Bash/POSIX shell, assignment prefix trước một simple command chạy external executable thường áp cho environment của command đó, không nhất thiết lưu giá trị trong shell caller sau command. Một số **special builtins, functions và shell options** có semantics khác: khi review code phức tạp, kiểm tra invocation form cụ thể thay vì khái quát mọi trường hợp từ một command external.

### 7.4. unset khác đặt chuỗi rỗng

~~~bash
unset APP_MODE
APP_MODE=''
~~~

Hai trạng thái khác nhau với application có logic:

- **Unset:** không có key trong environment; có thể dùng default.
- **Present but empty:** key có nhưng value rỗng; có thể được hiểu là “xóa”, invalid hoặc một cấu hình có nghĩa.

Trong Bash, phép mở rộng <code>${APP_MODE-default}</code> và <code>${APP_MODE:-default}</code> còn phân biệt unset với empty theo cú pháp. Reviewer phải đối chiếu application parser và shell expansion chính xác.

### 7.5. Readonly không phải sandbox bảo mật

<code>readonly NAME</code> làm shell ngăn assignment/unset tiếp theo trong scope theo rules shell. Nhưng code đã chạy trong cùng account vẫn có quyền filesystem/network của account; <code>readonly</code> **không chứng minh nguồn config đáng tin** và không thay authorization.

## 8. Bash: source, subshell, function local và cách state thoát ra ngoài

Một file script có thể được:

~~~bash
# Chỉ dùng script do mình sở hữu, đã review.
bash ./trusted-task.sh
. ./trusted-task.sh
( . ./trusted-task.sh )
~~~

Ba hình thức có **ranh giới scope khác nhau**:

| Hình thức | Process/scope | Biến và cwd thay đổi ở đâu? |
| --- | --- | --- |
| <code>bash file.sh</code> | Bash child process | State của child; parent không tự bị đổi |
| <code>. file.sh</code> | Source trong current shell | State current shell có thể bị đổi |
| <code>( . file.sh )</code> | Source trong subshell | State trong subshell, không tự lan về parent |
| <code>./file.sh</code> | Thực thi trực tiếp theo shebang nếu hợp lệ | Child process riêng; cần executable/path permissions |

### 8.1. Nạp file config bằng source là **thực thi shell code**

~~~bash
# Đây là source-code loading, không phải generic .env parser:
. "$config_file"
~~~

File được source có thể đổi <code>PATH</code>, cwd, functions, traps và options, gọi commands hoặc truy cập secrets theo quyền của process caller. Nếu file có quyền ghi không phù hợp, vấn đề vượt ra ngoài precedence: đó còn là **trust-boundary risk**.

Khi chỉ cần key-value data, dùng parser có schema và allowlist thay vì <code>source</code> file không đáng tin.

### 8.2. Function local: shadowing và thời hạn tồn tại

~~~bash
(
    MODE=outer

    show_mode() {
        local MODE=inner
        printf 'Function: %s\n' "$MODE"
    }

    show_mode
    printf 'Outside: %s\n' "$MODE"
)
~~~

**Kỳ vọng trong Bash:** function thấy <code>inner</code>, sau khi function kết thúc biến ngoài vẫn <code>outer</code>. <code>local</code> không phải POSIX sh keyword chuẩn; dùng Bash-specific code thì khai báo <code>#!/usr/bin/env bash</code> hoặc pin Bash interpreter.

### 8.3. Dynamic scoping và function lồng nhau

Trong Bash, local variables của caller function có thể được function được gọi bên trong nhìn thấy theo **dynamic scoping**. Vì vậy một <code>local PATH=...</code> hoặc <code>local APP_ENV=...</code> có thể tác động đến các lệnh/functions được gọi trong thời gian function đang chạy.

Không hiểu <code>local</code> là “biến không thể ảnh hưởng function khác”. Review side effects trên **call tree**, không chỉ file hiện tại.

### 8.4. Dùng output để trả dữ liệu từ child về parent

~~~bash
(
    result=$(/bin/sh -c 'printf "computed-value"')
    printf 'Captured result: %s\n' "$result"
)
~~~

Child không gán biến trực tiếp vào parent; parent **chủ động nhận stdout** rồi đặt variable. Command substitution bỏ trailing newlines và không giữ NUL bytes theo cách binary-safe. Nếu config value là binary/structured data, dùng file/IPC/API phù hợp.

### 8.5. Export trong subshell không tồn tại ở parent

~~~bash
(
    unset APP_ENV
    ( export APP_ENV=staging )
    printf 'Outer subshell sees: <%s>\n' "$APP_ENV"
)
~~~

**Kỳ vọng:** giá trị không xuất hiện ở scope bên ngoài subshell con. Reviewer thường gặp lỗi kiểu một script chạy <code>./activate-env.sh</code> rồi mong parent shell đổi PATH. Nếu mục tiêu là sửa current shell, phải dùng cơ chế thích hợp như source **file đã tin cậy**; nếu mục tiêu là automation, ưu tiên launcher truyền explicit env thay vì kích hoạt profile mơ hồ.

## 9. Bash: startup files, BASH_ENV và login/interactive modes

Sự kế thừa ban đầu có thể bị **startup script** chỉnh sửa trước khi logic nghiệp vụ chạy. Bash đọc startup files tùy invocation flags/mode.

| Chế độ điển hình | Nguồn startup thường liên quan | Điều cần kiểm tra |
| --- | --- | --- |
| Interactive login Bash | <code>/etc/profile</code> và một trong các login files của user | PATH, aliases/functions, export |
| Interactive non-login Bash | <code>~/.bashrc</code> | Terminal/tool-specific settings |
| Noninteractive Bash | Có thể đọc file qua <code>BASH_ENV</code> | Env của launcher và BASH_ENV path |
| Bash với <code>--noprofile</code> | Bỏ login profile lookup tương ứng | Không đồng nghĩa env rỗng |
| Bash với <code>--norc</code> | Bỏ interactive .bashrc lookup tương ứng | Không bỏ mọi config/app file |
| POSIX sh mode | Rules khác theo shell và mode | Không suy nguyên từ Bash |

### 9.1. Thử child Bash không đọc profile thông thường

~~~bash
# Chỉ nếu /bin/bash tồn tại và env hỗ trợ -i.
env -i PATH=/usr/bin:/bin HOME=/tmp \
    /bin/bash --noprofile --norc -c '
        printf "Bash=%s\n" "$BASH_VERSION"
        command -v sh
    '
~~~

Đây là **environment minimization**, không phải sandbox. Child vẫn chạy với user rights, filesystem và network permissions của launcher. Vì môi trường được dựng lại, <code>BASH_ENV</code> từ parent không được đưa vào trừ khi khai báo lại; tuy nhiên một application vẫn có thể đọc config files của riêng nó.

### 9.2. Không cố dùng interactive profile để chữa CI

Nếu CLI chỉ được thêm vào <code>PATH</code> từ <code>~/.bashrc</code>, một CI noninteractive job có thể không tìm thấy. Cách sửa tốt thường là **pin toolchain và PATH trong job contract**, không sửa shell startup để lén thêm dependencies.

### 9.3. BASH_ENV là code-loading path

Nếu <code>BASH_ENV</code> được trỏ tới file writable bởi principal ít tin cậy nhưng shell chạy dưới quyền cao, đây là rủi ro bảo mật. Không tự source hoặc in toàn bộ file nghi vấn trên privileged shell để xem behavior; cần review path/ownership/provenance bằng quy trình phù hợp.

### 9.4. Startup ảnh hưởng cả thứ tự cấu hình

Ví dụ:

~~~text
Launcher:            PATH=/usr/bin:/bin
Bash startup file:    PATH=/opt/tools/bin:/usr/bin:/bin
Script:               PATH=/usr/local/bin:$PATH
Child tool lookup:    /usr/local/bin -> /opt/tools/bin -> /usr/bin -> /bin
~~~

Đây là **minh họa một chuỗi assignment**. Trên máy thật, cần xem PATH mang giá trị gì sau từng layer và ai được phép sửa directories. Một directory được thêm vào đầu PATH có thể làm executable cùng tên được chọn khác.

## 10. PATH, command resolution và ưu tiên tên lệnh

<code>PATH</code> là một chuỗi thư mục tìm kiếm external commands; nó không phải chính executable hay đảm bảo binary đúng. Khi review một lệnh dạng:

~~~bash
converter --input "$input"
~~~

cần hỏi converter đang là:

- Bash function?
- Alias trong interactive context?
- Builtin/shell keyword?
- Executable được tìm từ PATH?
- Lệnh đã được shell command-hash cache?
- Một file/script đến từ thư mục có quyền ghi không phù hợp?

### 10.1. Quan sát name resolution ở đúng shell

~~~bash
# Trong Bash, đọc metadata:
type -a converter 2>/dev/null || :
command -v converter || :
~~~

<code>type -a</code> là Bash utility/builtin phổ biến; <code>command -v</code> phù hợp nhiều shells. Nếu command không tồn tại, ví dụ sẽ báo không tìm thấy, không cần cài một program tên converter.

### 10.2. PATH order chỉ một phần của precedence

Alias/function/builtin có quy tắc resolution của shell trước hoặc khác external PATH lookup tùy shell. Với privileged automation, dùng absolute executable path thuộc trusted directory có thể giảm nhầm lẫn, nhưng **absolute path không tự chứng minh file hoặc parent directory không bị thay**.

### 10.3. Quoting path không làm nguồn đáng tin

~~~bash
export PATH="$HOME/bin:$PATH"
~~~

Cú pháp có quote giúp giữ value theo mong muốn, nhưng nếu <code>$HOME/bin</code> writable bởi người không đáng tin so với job consumer thì PATH có thể chọn binary ngoài dự kiến. Code review cần kiểm **provenance, owner/ACL và directory chain**, không chỉ syntax.

### 10.4. Không dùng global PATH mutation như thí nghiệm

Để test một PATH order, chạy child process với environment riêng hoặc subshell. Không chỉnh <code>/etc/profile</code>, Windows System PATH hay CI shared runner image chỉ để xem tool nào được chọn.

## 11. Phạm vi shell options, traps và aliases cũng ảnh hưởng cấu hình

Cấu hình không chỉ là biến tên <code>APP_MODE</code>. Shell behavior còn phụ thuộc:

- <code>set -e</code>/<code>errexit</code>, <code>set -u</code>/<code>nounset</code>.
- <code>pipefail</code> trong Bash và shells hỗ trợ.
- <code>IFS</code> cho word splitting.
- <code>CDPATH</code> khi chuyển directory.
- <code>shopt</code> (Bash-specific) cho globbing và shell behavior.
- Aliases và functions ghi đè tên lệnh.
- Traps và startup logic.

### 11.1. Source file có thể đổi option của caller

~~~bash
# Minh họa trong subshell; chỉ chạy code tự tạo/đã review.
(
    set +e
    printf 'Before: errexit disabled\n'
    set -e
    printf 'After: errexit enabled inside subshell\n'
)
~~~

Nếu <code>set -e</code> được bật trong file source, caller có thể tiếp tục với khác biệt control flow. **Không chỉ review values trong .env**; source file là shell code có thể sửa options, aliases, traps và functions.

### 11.2. Option scope trong subshell

~~~bash
(
    set -o pipefail
    false | cat
    code=$?
    printf 'Subshell pipefail status=%s\n' "$code"
)
~~~

Subshell options không làm đổi shell cha. Nếu script được gọi qua <code>bash -c</code> hoặc source, behavior khác; reviewer phải nhận dạng invocation model.

### 11.3. Shell options có thể làm test itself không hoạt động

Khi test expected failure dưới <code>set -e</code>, cần đặt lệnh trong <code>if</code>/<code>else</code> hoặc cô lập test options để có cơ hội capture numeric code. Nhưng nếu đang đánh giá behavior của <code>errexit</code>, thay control-flow context có thể **làm mất lỗi gốc**. Test phải giữ đúng precondition.

## 12. Xây dựng cấu hình nhiều tầng trong Bash: hợp đồng và sentinel values

Một script có thể cần cho người vận hành chọn mode qua file cấu hình, environment và CLI. Hãy **định nghĩa rõ precedence trước khi code**. Với ứng dụng mẫu của bài:

~~~text
default mode=check
    -> config file mode=report
        -> environment DEMO_MODE=validate
            -> explicit CLI --mode=check
~~~

Nguồn sau override nguồn trước **nếu được cung cấp và hợp lệ**. Đây là lựa chọn của DemoApp, không phải luật có sẵn của Bash.

### 12.1. Sentinel values để xác định layer thắng

| Layer | Key | Value |
| --- | --- | --- |
| Default | mode | <code>check</code> |
| File | mode | <code>report</code> |
| Environment | <code>DEMO_MODE</code> | <code>validate</code> |
| CLI | <code>--mode</code> | <code>check</code> |

Nên kiểm tra cả:

1. Không nguồn bổ sung → dùng default.
2. File → file override default.
3. File + env → env override file.
4. File + env + CLI → CLI override env.
5. Env unset → không có override từ environment.
6. Env present nhưng empty → reject hoặc fallback **theo spec**.
7. File có key không được hỗ trợ → fail rõ hoặc warn theo contract.
8. CLI flag trùng → reject/last-wins/first-wins phải được quy định.
9. Explicit config file không tồn tại → báo lỗi có chủ đích.
10. Giá trị không hợp lệ ở layer thấp bị layer cao thay → cần xác định có validate mọi layer không.

### 12.2. Không dựa vào thứ tự source files mơ hồ

~~~bash
# Mô hình dễ gây hiểu sai vì các files này là shell code:
# MODE=check
# . ./shared.env
# . ./local.env
# MODE=${MODE:-report}
~~~

Cú pháp <code>${MODE:-report}</code> của Bash chọn <code>report</code> nếu MODE unset hoặc rỗng; không override các giá trị nonempty. Files được source có thể thay variables, options, cwd, PATH hoặc gọi commands khác. Reviewer cần yêu cầu provenance và một loader có semantics được test.

### 12.3. Validate trước side effects

Nếu mode quyết định xóa, gửi dữ liệu hay deploy, phải kiểm hợp lệ và authorization **trước** khi thực hiện tác động. Đừng bắt đầu backup/deploy rồi mới phát hiện CLI override không hợp lệ.

## 13. Shell .env không mặc định là data parser

Đuôi <code>.env</code> không bảo đảm nội dung là data thuần. **Cách nạp** quyết định semantics:

| Cách đọc | Parser | Ý nghĩa |
| --- | --- | --- |
| Bash <code>. ./file.env</code> | Shell parser | Thực thi shell code/expansions |
| Bash <code>source ./file.env</code> | Bash parser | Thực thi code trong current shell |
| Dotenv library | Grammar riêng của thư viện | Key-value theo rules về quotes/escapes riêng |
| systemd <code>EnvironmentFile=</code> | systemd parser | Environment assignments theo grammar riêng |
| JSON parser | JSON grammar | Dữ liệu, không tự thực thi shell |
| PowerShell dot-source <code>.ps1</code> | PowerShell parser | Thực thi trong caller scope |

### 13.1. KEY=value có thể chứa shell command substitution

~~~bash
# Dòng shell code vô hại để quan sát cú pháp:
APP_MODE=$(printf 'check')
~~~

Khi source file, phần <code>$(...)</code> được thực thi. Không dùng regex “mọi dòng đều có dấu bằng” làm bằng chứng an toàn. Với file có untrusted writers, không dùng source để lấy dữ liệu cấu hình.

### 13.2. Parser dữ liệu có schema

Một file chỉ chứa:

~~~text
mode=check
attempts=2
~~~

Hợp đồng minh họa:

- UTF-8/ASCII, LF, no BOM nếu parser cần.
- Một key/scalar value mỗi dòng.
- Chỉ chấp nhận keys <code>mode</code>, <code>attempts</code>.
- Mode trong <code>check</code>, <code>report</code>.
- Attempts là số nguyên 1..5.
- Duplicate/unknown/invalid → reject.
- Có input size/line limits trong ứng dụng thật.

Không đưa data qua <code>eval</code>, <code>bash -c</code> hoặc <code>Invoke-Expression</code>; dùng parser trả typed values và validate.

### 13.3. Data-only vẫn cần kiểm soát quyền sửa

Một config đọc như JSON không tự chạy shell code, nhưng untrusted writer có thể thay endpoint, output path hoặc mode của job. Tùy ảnh hưởng nghiệp vụ, quyền sửa file và parent directories phải tương đương quyền thay hành vi của consumer.

### 13.4. Quoting path không thay provenance

~~~bash
. "$config_file"
~~~

Dấu quote giữ path là một argument; **không xác minh nội dung**. Tương tự <code>Import-Module</code>/<code>dot-source</code> trong PowerShell từ untrusted path vẫn nạp code, dù path được quote đúng.

## 14. Precedence và merge có nhiều dạng

| Loại giá trị | Chính sách có thể có | Nguy cơ |
| --- | --- | --- |
| Scalar string | Replace | Source không như mong đợi |
| Boolean | True/false/tri-state | Empty/<code>0</code>/<code>false</code> bị hiểu khác |
| Number | Parse/validate/cast | Locale, negative values, overflow |
| List | Append, prepend, replace | Giữ những entries cũ ngoài ý muốn |
| Object/map | Shallow merge/deep merge | Các trường ở layer thấp vẫn sống |
| Path | Relative-to-cwd/config-file hoặc absolute | Đọc/ghi nhầm file |
| Secret | Store-only hoặc env override | Credential route sai/lộ bí mật |
| Repeated flag | First-wins/last-wins/error | Kết quả khác khi cùng flag lặp |
| Undefined key | Ignore/warn/fail | Typo không được phát hiện |
| Empty value | Clear/fallback/error | Mất default hoặc xoá secret |

### 14.1. File path cũng là một config

<code>DEMO_CONFIG=/path/settings.json</code> chọn file; file lại chứa <code>mode</code>. Khi review mode, kiểm **hai layer**: quyền chọn file và precedence của key trong file.

### 14.2. App precedence không phải shell precedence

Một shell profile có thể đặt <code>DEMO_MODE=report</code> nhưng app nhận <code>--mode=check</code>. Shell chỉ truyền environment và argv; nó không biết option nào cao hơn. **App parser quyết định**.

### 14.3. Include/multiple config files

Một chương trình có thể có nhiều <code>--config</code> hoặc include files. Cần xác định file order, first/last-wins, merge arrays/objects, include cycle, relative path base, permissions và thứ tự áp env/CLI sau merge. Dùng sentinel keys và tests trên **đúng version** khi docs mơ hồ.

## 15. Precedence và scope còn phụ thuộc thời điểm nạp

Một service khởi động lúc 09:00 có thể snapshot environment/config khi ấy. Sau khi sửa user PATH/config lúc 09:05, process đã chạy **không tự cập nhật** trừ khi app có refresh/reload mechanism.

### 15.1. Ba thời điểm phổ biến

- **Startup-only:** đọc một lần rồi lưu vào memory.
- **Per-invocation:** tool mới đọc config mỗi khi chạy.
- **Dynamic reload:** watch/poll/signal/notification theo contract.

Không chỉ kiểm “file đã được sửa”; cần xác minh **consumer đã quan sát version mới chưa**.

### 15.2. Nhiều lớp cache

Shell có thể cache command resolution; ứng dụng có thể cache settings, module loading, connection pools hoặc feature flags. Đừng restart toàn hệ thống chỉ vì thấy file đổi mà process chưa thay; trước tiên xác định reload contract và phạm vi được phép.

### 15.3. In current env không chỉ ra historical env

Nếu script ghi đè <code>APP_ENV</code> rồi mới in log, giá trị log là **sau override**, không phải environment gốc từ launcher. Dùng checkpoints/sentinel tests trong môi trường lab; chỉ in những keys không nhạy cảm.

### 15.4. Negative case về thời điểm đổi

Nếu business policy yêu cầu restart trước khi đổi production endpoint, một reload bất ngờ khi chạy có thể gây rủi ro. Test cần kiểm không chỉ **giá trị nào thắng** mà còn **khi nào giá trị mới có hiệu lực**.
## 16. PowerShell: phân biệt $env:NAME với biến PowerShell thông thường

PowerShell có nhiều hệ thống biến và scope. Hai lệnh sau **không tương đương**:

~~~powershell
$Mode = 'check'
$env:DEMO_MODE = 'check'
~~~

- <code>$Mode</code> là một biến PowerShell trong scope phù hợp, được truy cập qua PowerShell language và variable provider.
- <code>$env:DEMO_MODE</code> là environment variable của **process hiện tại**. Native child processes hoặc PowerShell child processes được khởi chạy với environment kế thừa có thể nhận nó.
- Biến PowerShell thông thường <code>$Mode</code> **không tự** trở thành environment variable <code>MODE</code> cho native executable.

### 16.1. Thí nghiệm trong PowerShell session test

~~~powershell
$Mode = 'local-value'
$env:DEMO_MODE = 'environment-value'

[pscustomobject]@{
    PowerShellVariable = $Mode
    EnvironmentValue   = $env:DEMO_MODE
}
~~~

Đây là hai biến khác hệ thống. Nếu native program chỉ đọc <code>DEMO_MODE</code> từ process environment, nó không nhìn thấy <code>$Mode</code> trừ khi wrapper **truyền nó qua argv, stdin, file hoặc environment**.

### 16.2. Tránh làm bẩn session thật

~~~powershell
# Phạm vi demo: dùng tên biến mới và khôi phục trạng thái.
$wasPresent = Test-Path Env:DEMO_MODE
$oldValue = if ($wasPresent) { $env:DEMO_MODE } else { $null }

try {
    $env:DEMO_MODE = 'temporary-demo-value'
    Write-Output "Demo variable present: $([bool](Test-Path Env:DEMO_MODE))"
}
finally {
    if ($wasPresent) {
        $env:DEMO_MODE = $oldValue
    }
    else {
        Remove-Item Env:DEMO_MODE -ErrorAction SilentlyContinue
    }
}
~~~

Mẫu trên minh họa restore trong session; PowerShell 5.1 và 7.x có thể xử lý empty vs unset environment values khác nhau. Với bài test yêu cầu chính xác empty/unset, nên dùng một **child process mới với explicit environment map**, không phụ thuộc state của session cũ.

### 16.3. Giá trị environment trong PowerShell là strings

Ngay cả khi <code>$Retries = 3</code> là kiểu số, environment variable tương ứng là text. Native tool sẽ parse string <code>"3"</code> theo contract riêng. Những text như <code>false</code>, <code>0</code>, <code>1</code>, empty string không phải boolean tự động tương đương trong mọi program.

## 17. PowerShell scopes: Global, Script, Local, Private và module boundaries

PowerShell có scope chain. Assignment và lookup có thể ảnh hưởng tới parent/child scopes theo rules cụ thể, khác process environment.

### 17.1. Một ví dụ function scope

~~~powershell
$Mode = 'outer'

function Show-LessonMode {
    $Mode = 'inner'
    Write-Output "Function scope: $Mode"
}

Show-LessonMode
Write-Output "Caller scope: $Mode"
~~~

Thông thường, assignment <code>$Mode='inner'</code> trong function tạo/đổi biến ở scope của function; khi function kết thúc, <code>$Mode</code> ở caller vẫn là <code>outer</code>. Tuy nhiên nếu function cố ý dùng <code>$global:Mode</code>, <code>$script:Mode</code> hoặc <code>Set-Variable -Scope ...</code>, nó có thể sửa scope khác.

### 17.2. Các scope prefixes

| Prefix/Scope | Ý nghĩa thường dùng | Điều cần review |
| --- | --- | --- |
| <code>Local</code> | Scope hiện tại | Function/script có vô tình tạo biến che tên không? |
| <code>Script</code> | Scope script gần nhất | Nhiều functions trong cùng script có dùng shared state không? |
| <code>Global</code> | Global scope trong runspace/session | Code library có làm bẩn session không? |
| <code>Private</code> | Attribute hạn chế phạm vi nhìn thấy qua child scope | Không phải bảo mật OS hoặc secret vault |
| <code>Using</code> | Cơ chế tham chiếu trong một số remote/jobs/thread contexts | Serialization/copy/reference semantics khác nhau |

### 17.3. Dot-sourcing và invocation

~~~powershell
# Chỉ minh họa với script đã được review:
# . './trusted-settings.ps1'  # Thực thi trong caller scope
# & './trusted-settings.ps1'  # Gọi script theo script scope
~~~

Dot-sourcing có thể làm variables/functions được định nghĩa trong script xuất hiện ở caller scope. Gọi bằng <code>&</code> thường tạo script scope phù hợp, nhưng **không tạo sandbox**: file được gọi vẫn có quyền đọc/ghi và network của process. Nếu cần process-level isolation, dùng child PowerShell process có môi trường được kiểm soát.

### 17.4. Modules có session state riêng

Một module có thể có private/module session state và module-scoped variables; export functions/cmdlets ra caller. Đừng giả định một biến <code>$script:</code> trong module chính là <code>$script:</code> của file import module. Review module boundaries và exported commands thay vì xem mọi scope như cùng một global dictionary.

### 17.5. State rò ra caller qua dot-source có thể là bug

Nếu một reusable library được dot-source thay <code>$ErrorActionPreference</code>, <code>$PSDefaultParameterValues</code> hoặc một function trùng tên command, các bước sau có thể thay behavior. Test cần ghi nhận state caller trước/sau library invocation nếu contract yêu cầu không tạo side effects.

## 18. PowerShell preference variables là cấu hình có phạm vi

PowerShell có các preference variables như:

- <code>$ErrorActionPreference</code>: xử lý non-terminating errors của PowerShell commands.
- <code>$WarningPreference</code>: warning behavior.
- <code>$VerbosePreference</code>: verbose output behavior.
- <code>$InformationPreference</code>: information stream behavior.
- <code>$ProgressPreference</code>: progress reporting.
- <code>$PSDefaultParameterValues</code>: default parameter values cho cmdlets/functions.
- <code>$PSNativeCommandArgumentPassing</code>: native argument passing trong những phiên bản PowerShell 7 hiện đại.
- <code>$PSNativeCommandUseErrorActionPreference</code>: native error behavior ở các phiên bản hỗ trợ.

Các biến này không giống Unix exported environment: chúng là **PowerShell session/config state** với rules riêng và khả năng tồn tại trong scopes.

### 18.1. Parameter rõ ràng có thể override preference chung

~~~powershell
# Minh họa cách gọi cmdlet trong lab:
Get-Item -LiteralPath './missing-fixture.txt' -ErrorAction SilentlyContinue
~~~

<code>-ErrorAction</code> tại invocation là một **explicit common parameter** đối với cmdlet hỗ trợ, có thể thay cách xử lý non-terminating errors của command ấy so với preference scope hiện hành. Không suy rằng tất cả native programs cũng hỗ trợ <code>-ErrorAction</code>.

### 18.2. Preference state có thể bị thay ở scope rộng

~~~powershell
# Dùng thử trong function để cô lập assignment trong local scope.
function Invoke-LessonCheck {
    $ErrorActionPreference = 'Stop'
    Get-Item -LiteralPath './missing-fixture.txt' |
        Out-Null
}
~~~

Khi function được gọi, lỗi phù hợp có thể trở thành terminating error. Trong script thật cần <code>try/catch</code> nếu expected failure. Nếu library đặt <code>$global:ErrorActionPreference</code> mà không được phép, đó là **side effect lên caller configuration** đáng bị flag trong review.

### 18.3. $PSDefaultParameterValues và hiệu lực ẩn

~~~powershell
# Một cấu hình session có thể đổi default cho nhiều lệnh:
# $PSDefaultParameterValues['*:ErrorAction'] = 'Stop'
~~~

Nếu được đặt trong profile/module, command không truyền <code>-ErrorAction</code> vẫn có thể có behavior khác. Reviewer cần tìm sources của default parameter values, không chỉ câu lệnh bị lỗi.

### 18.4. Native exit status vẫn là tầng khác

<code>$LASTEXITCODE</code> liên quan native executable status; <code>$?</code> phản ánh Boolean success theo PowerShell statement/pipeline; preference variables áp dụng theo engine/version. Một job review failure propagation phải phân biệt **PowerShell error policy** với **application config precedence** và **numeric native exit status**.

## 19. PowerShell profiles, module paths và command selection

Trong Windows PowerShell 5.1 và PowerShell 7.x, profile paths và module paths có thể khác nhau. Một script chạy đúng ở interactive terminal có thể lỗi trong CI <code>pwsh -NoProfile</code> vì profile cài PATH/module/alias.

### 19.1. Xem profile paths không cần nạp file

~~~powershell
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
~~~

Việc path được in ra không chứng minh file tồn tại hoặc đã được nạp. Nếu cần kiểm tra thực tế, đọc metadata/provenance qua quyền được cấp; không dot-source file đáng ngờ vào phiên privileged.

### 19.2. -NoProfile là startup isolation, không phải security sandbox

~~~powershell
# Chỉ gọi nếu engine đã cài và executable path được pin:
# pwsh -NoProfile -NonInteractive -File './approved-job.ps1'
~~~

<code>-NoProfile</code> bỏ PowerShell profiles theo rules launcher, nhưng child vẫn nhận process environment, PATH, PSModulePath, quyền filesystem và network. Script vẫn có thể tự import modules/config trong runtime.

### 19.3. Quan sát module search path

~~~powershell
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Module -ListAvailable |
    Select-Object Name, Version, Path
~~~

PowerShell có thể auto-load modules khi resolve command. Nếu user-writable directory có độ tin cậy thấp nằm trong PSModulePath của privileged process, command selection có nguy cơ bị ảnh hưởng. Review **path/owner/ACL và chính module được dùng**, không chỉ tên command.

### 19.4. Get-Command để biết shell chọn gì

~~~powershell
Get-Command git -All -ErrorAction SilentlyContinue
Get-Command curl -All -ErrorAction SilentlyContinue
Get-Command where -All -ErrorAction SilentlyContinue
~~~

Tên lệnh có thể resolve thành alias/function/cmdlet/native executable. Những command aliases mặc định khác giữa Windows PowerShell 5.1 và PowerShell 7; đừng hardcode kết luận từ một máy. Khi test job, ghi actual command type/source và executable version.

### 19.5. PSModulePath không phải “một biến app vô hại”

Nó ảnh hưởng module resolution và code loading. Không prepend shared/untrusted workspace vào privileged PSModulePath chỉ để một import thành công. Pin module source, version và trust; ưu tiên build/release đã được review.

## 20. PowerShell: layers config ở Process/User/Machine trên Windows

Trên Windows, một environment variable có thể được lưu ở phạm vi User/Machine để **những process mới** được tạo bởi launcher phù hợp nhận hoặc dựng vào environment. Process đang chạy có environment riêng; việc sửa registry-backed environment không tự cập nhật mọi process đã chạy.

### 20.1. Đọc khác nhau theo target

~~~powershell
# Windows-oriented, read-only:
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Machine')
~~~

Không tự coi User/Machine là **precedence của một ứng dụng**. Chúng chỉ là nguồn OS-managed persistent environment data, được launcher/shell ghép vào process environment theo cơ chế OS. Các services, scheduler và remote sessions có thể dùng environment khác.

### 20.2. Process assignment không tự sửa registry

~~~powershell
# Chỉ nên thao tác trên tên lab và khôi phục:
$env:DEMO_MODE = 'check'
~~~

Assignment này cập nhật process environment hiện tại. Nó không tự sửa User/Machine persistent settings. Một native child khởi chạy sau đó có thể thấy giá trị mới nếu kế thừa; process đã chạy trước không tự được cập nhật.

### 20.3. Cẩn thận với setx và PATH

Trên Windows, <code>setx</code> và các APIs persistent environment mutation có thể tác động **lần khởi chạy sau**, không thay current process ngay. Việc ghi PATH không đúng cách có thể làm mất entries hoặc dùng sai expansion; không tự chỉnh PATH machine/user của người học để tạo lab. Dùng child/process-scoped PATH khi thử precedence.

### 20.4. App-level config vẫn có precedence riêng

Một PowerShell script có thể đọc User-level env <code>DEMO_MODE</code> ban đầu, sau đó tự đọc JSON config và nhận <code>-Mode</code>. Giá trị cuối do **logic script** quyết định. OS không tự áp quy tắc <code>-Mode</code> thắng JSON thắng environment cho script tự viết.

## 21. CMD/batch: set, setlocal và environment inheritance

Trong CMD, biến môi trường được đọc/ghi thường qua <code>set</code> và cú pháp <code>%NAME%</code>. Nếu được gọi dưới một batch file hoặc phiên CMD hiện tại, thay đổi của <code>set</code> tác động đến environment của process CMD đó, được truyền cho child processes mới theo launcher. Nó không tự sửa environment của parent bên ngoài.

### 21.1. Một batch file có phạm vi tạm với setlocal

~~~bat
@echo off
setlocal
set "LESSON_MODE=check"
echo Inside=%LESSON_MODE%
endlocal
rem Sau endlocal, các thay đổi của local environment được khôi phục.
~~~

<code>setlocal</code> hỗ trợ lưu/khôi phục biến environment trong batch theo semantics CMD. Nó **không phải** <code>env -i</code> của Unix: không xóa sạch tất cả biến kế thừa. Nó cũng không cô lập filesystem/network state.

### 21.2. Tránh dẫn dắt reviewer bằng câu “endlocal xóa tất cả biến”

Nếu caller trước đó đã có <code>LESSON_MODE=outer</code>, một block <code>setlocal</code> đặt <code>LESSON_MODE=inner</code> rồi <code>endlocal</code> thường khôi phục <code>outer</code>, không tạo trạng thái unset. Phải phân biệt **restore previous value** với **remove key**.

### 21.3. Truyền biến từ một batch scope ra ngoài phải có contract

Có idioms để lấy một giá trị từ batch <code>setlocal</code> trước <code>endlocal</code> rồi gán lại vào caller, nhưng chúng dễ mắc lỗi escaping/expansion. Reviewer nên hỏi:

- Batch file có chủ đích thay environment của caller không?
- Giá trị có thể chứa <code>!</code>, <code>%</code>, dấu nháy hoặc khoảng trắng không?
- Call được thực thi ở top-level, trong block, qua <code>call</code> hay CMD child?
- Có thể thay bằng output data/return file thay vì làm side effect lên caller không?

### 21.4. cmd.exe /c và cmd.exe /k là launcher khác nhau

<code>cmd.exe /c</code> thực hiện command rồi thoát; <code>/k</code> giữ phiên CMD lại. <code>/d</code> có thể bỏ các CMD AutoRun settings theo cơ chế của CMD. Cả ba không tự bảo đảm PATH/cwd/user identity giống parent. Nếu test CI, hãy dùng đúng launcher contract; đừng thử bằng double-click một batch file rồi suy behavior của scheduled job.

## 22. CMD expansion timing: giá trị có thể “cũ” dù set vừa chạy

CMD dùng percent expansion và có delayed expansion. Trong parenthesized blocks, <code>%NAME%</code> có thể được mở rộng khi parser đọc cả block, trước khi từng command bên trong thực thi.

### 22.1. Ví dụ dễ gặp

~~~bat
@echo off
setlocal
set "MODE=old"
(
    set "MODE=new"
    echo Inside percent: %MODE%
)
echo After block: %MODE%
endlocal
~~~

Trong CMD, dòng <code>echo</code> bên trong block có thể in <code>old</code> vì percent expansion sớm; dòng sau block thường thấy <code>new</code>. Người review nhầm đây là config precedence nhưng thực tế là **parsing/expansion timing**, không phải nhiều nguồn cấu hình.

### 22.2. Delayed expansion cũng có giá

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "MODE=old"
(
    set "MODE=new"
    echo Inside delayed: !MODE!
)
endlocal
~~~

Delayed expansion cho phép đọc giá trị sau assignment trong block, nhưng nếu dữ liệu chứa dấu chấm than, expansion có thể ảnh hưởng nội dung. Không thêm <code>EnableDelayedExpansion</code> vào script xử lý arbitrary user data chỉ vì muốn in giá trị mới. Cần test quoting/encoding/metacharacters theo ngữ cảnh.

### 22.3. CALL và expansion lần nữa

CMD <code>call</code> và một số idioms khiến text được parse/expand thêm, có thể làm những ký tự đặc biệt trong dữ liệu thay nghĩa. Không xem <code>call set ...</code> hoặc dựng command string như một parser config an toàn. Nếu cần tạo arguments, dùng quotation/escaping theo đúng command contract và giới hạn input.

### 22.4. ERRORLEVEL là trạng thái, không phải config layer

Một batch script có thể dùng <code>IF ERRORLEVEL N</code> để kiểm tra exit status của command. Cú pháp này thường kiểm tra **giá trị lớn hơn hoặc bằng N**, không phải đúng bằng N. <code>%ERRORLEVEL%</code> trong blocks còn liên quan expansion timing. Đừng đưa trạng thái lỗi vào một config precedence table như thể là cùng loại với <code>MODE</code> hoặc <code>PATH</code>.

## 23. CMD, PowerShell và Bash khác nhau ở điểm nào khi review?

| Khía cạnh | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Variable nội bộ | <code>NAME=value</code> | <code>$Name</code> | <code>set "NAME=value"</code> dùng environment |
| Export cho native child | <code>export NAME</code> | <code>$env:NAME=...</code> | <code>set "NAME=value"</code> |
| Local function scope | <code>local NAME</code> (Bash) | Function scope / <code>$local:</code> | Không có cùng lexical function model |
| Script code loading | <code>. file</code>/<code>source</code> | <code>. file.ps1</code> | <code>call file.cmd</code> chạy batch |
| Child isolation | <code>bash file</code>, subshell | Child <code>pwsh</code> / script scope | Child <code>cmd /c</code>, <code>setlocal</code> |
| Startup | login/rc/BASH_ENV theo mode | profiles theo host/edition | AutoRun theo settings/invocation |
| PATH | Directories + shell lookup | Env:PATH + PowerShell command resolution | PATH/PATHEXT + CMD/Windows lookup |
| Expansion | Quotes, parameter expansion, word splitting | PowerShell expression/argument parsing | Percent/delayed expansion |
| Mã thoát | <code>$?</code>, <code>PIPESTATUS</code> trong Bash | <code>$LASTEXITCODE</code>, <code>$?</code> | ERRORLEVEL |

**Lưu ý:** bảng là bản đồ định hướng, không phải quy tắc rằng mỗi cơ chế trong ba shell tương đương về scope/security. Ví dụ <code>call file.cmd</code> không phải một bản sao ngữ nghĩa của Bash <code>source</code>, và PowerShell script scope không phải một process child tự động.

### 23.1. Cùng tên PATH, khác delimiter và resolution rules

Trên Unix, PATH thường dùng <code>:</code>. Trên Windows, dùng <code>;</code> cho PATH entries. Trong PowerShell, <code>[IO.Path]::PathSeparator</code> hỗ trợ delimiter theo OS. Khi viết cross-platform script, không cố split Windows PATH bằng <code>:</code> vì drive prefix <code>C:</code> sẽ bị cắt sai.

### 23.2. Variable casing và case sensitivity

Environment variable names thường case-sensitive trên Unix-like systems và case-insensitive theo Windows environment semantics. PowerShell variable name resolution có những quy tắc riêng. Reviewer không nên giả định <code>APP_MODE</code> và <code>app_mode</code> luôn là hai keys độc lập trên mọi OS.

### 23.3. Một test không nên dùng cùng một script để kết luận ba shell

Nếu ứng dụng dùng Bash syntax, test PowerShell không chỉ cần thay extension thành <code>.ps1</code>. Shell languages khác parser, expansion, stream semantics và scope. Test từng adapter/wrapper theo contract đã công bố, pin interpreter và shell invocation.

## 24. CI/CD: phạm vi của workflow, job, step và process con

Các CI platforms thường có layers cấu hình:

~~~text
Repository/workflow defaults
    -> workflow/job environment
        -> step environment
            -> shell wrapper/process environment
                -> application config / CLI options
~~~

Đây là **mô hình tổng quát**, không phải thứ tự priority chuẩn của mọi CI provider. Các tên keys và precedence của workflow-level/job-level/step-level settings khác giữa các platforms và versions.

### 24.1. Những điểm reviewer cần kiểm

- Job có thực sự dùng đúng shell (Bash, PowerShell, CMD) không?
- Working directory ở step được chọn như thế nào?
- Biến môi trường có tồn tại ở workflow/job/step scope hay chỉ là expression output của step khác?
- Một step đặt <code>export</code> có được step tiếp theo kế thừa không? Thường **không** nếu mỗi step là process riêng, trừ provider có cơ chế environment files/outputs riêng.
- Secret injection có chỉ xảy ra ở trusted deployment job không?
- Runner image và tool versions được pin hay dùng tag thay đổi?
- PATH được sửa qua launcher workflow hay một shell startup file không đáng tin?
- CI output của step trước có được parse như data, không như code?

### 24.2. Một step export không tự truyền sang step sau

~~~bash
# Step A, shell process A:
export DEMO_MODE=report

# Step B, shell process B:
printf 'Mode: %s\n' "$DEMO_MODE"
~~~

Nếu mỗi step được thực thi trong process riêng và không có cơ chế persistence riêng của provider, Step B không tự nhận assignment từ A. Một số CI providers có **special environment/output files** để truyền values sang steps sau; dùng API chính thức, không giả định <code>export</code> trong một process sửa parent runner.

### 24.3. Secrets và precedence

Một job có thể có environment <code>API_TOKEN</code> từ secret store nhưng script source <code>.env</code> khác và ghi đè. Cần review identity nào được phép đặt secrets, provenance của .env, mức ưu tiên và khả năng leak qua stdout/stderr/trace.

**Không cho untrusted PR scripts nhận deployment secrets** chỉ để test cùng precedence với production. Dùng test token có cùng format nếu cần kiểm parser.

### 24.4. “Nó chạy trên local” không phải proof cho CI

Local shell có profiles, PATH và modules từ máy cá nhân. CI có runner image, shell, checkout root, environment scope và credentials khác. Giải pháp là **khai báo dependencies tường minh** rồi kiểm trên CI theo supported environment contract, không sao chép toàn bộ local environment.

## 25. Cron, systemd và script service: ai xây environment ban đầu?

Cron thường khởi chạy jobs với environment khác interactive shell. systemd service có các chỉ thị như <code>Environment=</code>, <code>EnvironmentFile=</code>, <code>WorkingDirectory=</code> và <code>User=</code> ảnh hưởng process. Các launchers này tạo ra **cấu hình trước script**, script không tự thấy profile cá nhân chỉ vì cùng user.

### 25.1. Cron không mặc định đọc ~/.bashrc

Một cron job gọi <code>sh</code> hoặc script interpreter riêng; startup behavior phụ thuộc scheduler và cách gọi shell. Đừng thêm <code>source ~/.bashrc</code> vào cron chỉ để tìm tool, vì profile tương tác có thể in output, thay aliases, chứa side effects hoặc có path writable không phù hợp.

### 25.2. systemd EnvironmentFile có grammar riêng

~~~ini
# Mô hình unit cho phân tích, không triển khai vào production.
[Service]
User=example-worker
WorkingDirectory=/var/lib/example-worker
Environment=APP_MODE=check
EnvironmentFile=/etc/example-worker/app.env
ExecStart=/usr/local/libexec/example-worker
~~~

Đây là data parsed bởi systemd theo rules của nó, không phải Bash tự source file. Nếu file environment chứa <code>APP_MODE</code> khác <code>Environment=</code>, precedence phải xác minh theo **systemd version/manual/override semantics**. Đặc biệt, các systemd directives có thể được reset/override qua drop-ins hoặc manager settings. Không đơn giản suy từ thứ tự hiển thị trong một snippet.

### 25.3. systemd drop-ins và effective unit

Nhiều service units có drop-in overrides. Đọc một unit file duy nhất không luôn đủ biết effective environment, working directory hay ExecStart. Trong review production, dùng công cụ quan sát effective unit configuration theo quyền được cấp, phân biệt environment files và actual process environment, không tự sửa unit để “thử”.

### 25.4. Sudo/su, privileged launchers và env filtering

<code>sudo</code> hoặc <code>su</code> có thể đổi user, HOME, PATH và environment theo policy. Một script chạy dưới sudo có thể không thấy variable export từ terminal hoặc thấy PATH secure của policy. Việc dùng <code>sudo -E</code> để truyền toàn environment nhằm làm test pass có thể mang theo secrets/PATH không an toàn; không chọn nó làm bản sửa mặc định.

## 26. Windows Task Scheduler, Services và PowerShell launcher

Trên Windows, Task Scheduler thường chỉ định:

- Program/script executable.
- Arguments truyền cho chương trình.
- Trường <code>Start in</code> (working directory).
- Account/logon method và privileges.
- Triggers, concurrency/retry và execution conditions.

### 26.1. Một shortcut profile không tương đương scheduled task

Mở PowerShell qua Windows Terminal có thể nạp profile và được launcher truyền PATH; Task Scheduler có cwd/account và process environment khác. Script dựa vào <code>$PROFILE</code> hoặc alias cá nhân thường fail khi chạy bằng scheduler.

### 26.2. Process/User/Machine environment không tự sync live

Nếu User PATH được sửa, các process đã chạy (Task Scheduler launcher/service/IDE) có thể giữ environment snapshot hoặc xây environment theo cơ chế riêng. Khi scheduled task chạy lần sau, kết quả phụ thuộc launcher/service và logon session; không tuyên bố “sửa PATH xong mọi process đều thấy ngay”.

### 26.3. Cwd và executable path phải rõ

~~~text
Program/script: C:\Program Files\PowerShell\7\pwsh.exe
Arguments:      -NoProfile -NonInteractive -File "C:\Ops\Scripts\job.ps1"
Start in:       C:\Ops\Work
Run as:         Dedicated service account
~~~

Đây chỉ là **mẫu cấu hình**, không bảo đảm path tồn tại trên mọi máy. Trường <code>Start in</code> không được suy tự động từ location của <code>job.ps1</code>. Review actual installed executable path, script source ACL và working directory.

### 26.4. Không giải quyết lỗi bằng quyền Administrator mặc định

Nếu task lỗi do path/permissions, tăng privileges có thể che sai access controls. Dùng service identity quyền tối thiểu, config/outputs path riêng, và test đúng token của job bằng môi trường được cấp phép.

## 27. SSH, container và remote execution: nhiều boundary nối tiếp

Một command chạy remote không chỉ chịu ảnh hưởng shell local:

~~~text
Local terminal + shell + env
    -> SSH client / container runtime
        -> remote process launcher
            -> remote shell startup + env + cwd
                -> application parser / config
~~~

### 27.1. SSH local và remote shell có semantics khác

~~~bash
# Chỉ minh họa với remote host đã được xác minh và cấp quyền:
# ssh test-host 'printf "%s\n" "$HOME"'
~~~

Nếu local Bash dùng single quotes, <code>$HOME</code> nằm trong remote command để remote shell xử lý. Một version dùng double quotes ở local có thể expand <code>$HOME</code> ngay trên máy local. Khi review, xác định **giá trị được mở rộng ở tầng nào** rồi mới kết luận environment inheritance.

### 27.2. SSH không truyền toàn environment theo mặc định

SSH có những cơ chế SendEnv/AcceptEnv, server policy và remote shell behavior. Không giả định mọi local exported variable có mặt trên remote. Nếu application phụ thuộc key, hãy provision theo kênh chính thức và policy bảo mật, không gửi token qua command line dễ bị log.

### 27.3. Container ENV, runtime -e và application flags

Container image có default ENV; runtime có thể override environment và mounts/cwd; entrypoint script có thể gán lại; ứng dụng cuối còn có CLI flags/config precedence riêng. Mô hình dễ hiểu:

~~~text
Image defaults
  -> container runtime environment
      -> entrypoint/script assignments
          -> application CLI/config
~~~

Nhưng effective precedence của variables và settings phụ thuộc runtime, orchestration system và application. Với Kubernetes, ConfigMaps/Secrets/Pod env config có rules riêng; không suy từ Docker CLI defaults.

### 27.4. Pin image/tool versions cho reproducibility

Một tag <code>latest</code> có thể thay đổi. Nếu ứng dụng chỉ lỗi trên một runner, ghi image digest/version và cấu hình environment allowlist, không tự mount host secrets hoặc chạy <code>--privileged</code> để tái hiện.

## 28. Security review: precedence có thể là đường đưa quyền điều khiển từ nguồn ít tin

Một script nạp config từ nhiều nguồn không chỉ gặp lỗi correctness. Nếu untrusted writer có thể thay **cấu hình ưu tiên cao hơn nguồn được bảo vệ**, họ có thể thay endpoint, output path, executable/module path, policy toggles hoặc secret reference của privileged job.

### 28.1. Bảng phân loại nguồn theo trust tier

| Nguồn | Ai thường có quyền ghi? | Khi có privileged consumer cần xem |
| --- | --- | --- |
| Trusted release artifact | Maintainers/deployment identity | Provenance, signature/version, directory ACL |
| User profile | Người dùng tương ứng | Có bị privileged job nạp nhầm không? |
| CI pull request workspace | Contributor chưa được duyệt | Không cấp deployment secrets/privileges |
| Shared folder | Nhiều users/group | Có file/directory replacement không? |
| Environment của launcher | Parent/runner/service | Ai kiểm soát launcher config? |
| CLI arguments | Caller/API/workflow | Có validation và authorization không? |
| Network config/remote flags | Service/remote admin | Auth, integrity, freshness, failed reload |
| Secret store | Principal được ủy quyền | Key access, scope, rotation và logging |

### 28.2. Env override có thể vượt chính sách an toàn

Ví dụ application cho phép <code>VERIFY_TLS=false</code> từ env. Nếu CI runner cho untrusted pull-request scripts đặt env của privileged deploy job, một cấu hình ít tin có thể tắt validation. Reviewer phải xem không chỉ parser precedence mà còn **quyền nào được phép override một setting nhạy cảm**.

Một cách thiết kế có thể là loại bỏ lựa chọn tắt TLS trong release mode hoặc yêu cầu policy source đáng tin hơn mọi env override. Đừng coi tất cả keys đều được phép CLI/environment override chỉ vì chúng xuất hiện trong cùng config schema.

### 28.3. PATH và module paths là cấu hình chọn code

<code>PATH</code>, <code>PSModulePath</code>, <code>PYTHONPATH</code>, <code>NODE_PATH</code> (nơi có semantics tương ứng) hoặc library loading paths ảnh hưởng **code nào được nạp/chạy**. Một source writable sai ở layer ưu tiên cao có thể biến config mismatch thành code-loading risk. Review write permissions trên cả file và parent directories, symlinks/reparse points và tính toàn vẹn artifact.

### 28.4. Environment variables có thể chứa secrets

Không chạy:

~~~bash
# KHÔNG làm trong logs công khai:
# env
# set -x
~~~

để chụp toàn environment của production process. Những variables như tokens, password, proxy credentials và cloud secrets có thể bị ghi vào logs. Dùng **allowlist keys**, log trạng thái present/missing hoặc origin label, và với các values nhạy cảm chỉ log type/validation result thay vì content.

### 28.5. Bảo vệ “effective config” khỏi lộ bí mật

Một command kiểu <code>--show-config</code> có thể rất hữu ích, nhưng nếu nó in password/token, kết quả lại tạo rủi ro. Trong production hãy dùng **redacted effective-config view** hoặc audit metadata theo chính sách. Không assume output được safe chỉ vì command là read-only.

### 28.6. Config files có thể đã bị thay trước khi chmod

Nếu một source script/config từng writable bởi user ít tin, việc sửa permissions hiện tại không xác minh nội dung chưa từng bị thay. Cần so với trusted release/provenance và xử lý theo incident response khi có dấu hiệu compromise. Absolute path, quote đúng hoặc hash tự tính từ file chưa tin **không tạo trust độc lập**.

## 29. Quy trình truy vết một giá trị bị ghi đè

Khi review một script có config precedence rối, dùng một quy trình có thứ tự, không thử thay tất cả biến:

### 29.1. Bước 1 — nêu chính xác mismatch

> Khi job chạy bằng PowerShell 7 noninteractive trên runner X, mode mong đợi là <code>check</code> từ CLI flag, nhưng ứng dụng thực dùng <code>report</code> từ config file. Không có secrets trong fixture.

Mô tả phải phân biệt **giá trị được truyền**, **giá trị mà app chọn** và **hành vi cuối cùng**.

### 29.2. Bước 2 — liệt kê writers/sources và trust

Ghi các nguồn cho key cụ thể: default, file, env, CLI, profile, remote config. Đánh dấu ai có quyền sửa từng nguồn, file nào bị đọc, process nào tiêu thụ.

### 29.3. Bước 3 — chụp baseline từ working/failing contexts

| Field | Working | Failing |
| --- | --- | --- |
| Shell/edition | Bash interactive | Bash noninteractive |
| Launcher | Developer terminal | CI step |
| App version | 1.2.0 | 1.2.0 |
| Config file | local example | checkout example |
| Env key present | yes | no |
| CLI flag | explicit | explicit |
| Effective mode | check | report |
| Secrets | Redacted | Redacted |

Dữ liệu bảng là **giả định**. Bảng review thật phải ghi trạng thái đo được, không suy đoán.

### 29.4. Bước 4 — cô lập shell/launcher

- Bash: child <code>env -i</code> có explicit PATH/HOME cho phép.
- PowerShell: child <code>pwsh -NoProfile -NonInteractive</code> và env map riêng khi cần.
- CMD: <code>cmd /d</code> và batch <code>setlocal</code> đúng phạm vi.
- CI/service: staging runner hoặc fixture tương đương; không sửa production setup.

Thí nghiệm phải giữ OS/tool versions và input fixture nếu đang so riêng một biến.

### 29.5. Bước 5 — kiểm các checkpoint B/C/E

~~~mermaid
flowchart TD
    A["Value differs from expectation"] --> B{"Shell pre-launch value đúng?"}
    B -->|Không| C["Trace launcher env, startup, source assignments"]
    B -->|Có| D{"Child argv/env đúng?"}
    D -->|Không| E["Check export, quoting, process boundary"]
    D -->|Có| F{"Effective app config đúng?"}
    F -->|Không| G["Check parser precedence/merge/overrides"]
    F -->|Có| H["Check reload timing, cache, command selection"]
    C --> I["Tạo test một yếu tố"]
    E --> I
    G --> I
    H --> I
    I --> J["Fix đúng tầng + regression test"]
~~~

### 29.6. Bước 6 — ghi explicit precedence contract

Ví dụ chỉ cho DemoApp:

~~~text
mode precedence:
  1. CLI --mode if explicitly present
  2. DEMO_MODE env if present and non-empty
  3. config file "mode" if config file is selected and valid
  4. built-in "check"

duplicate CLI --mode: reject
empty DEMO_MODE: reject
invalid value: reject before any side effects
unknown config key: reject
config file absent when explicitly requested: reject
~~~

### 29.7. Bước 7 — kiểm thử mọi layer và negative cases

Dùng sentinel values, fresh child process và những output ổn định. Chụp numeric exit code, stdout/stderr và không có side effects ngoài dự kiến. Nếu thí nghiệm làm lộ một lỗi khác, giữ **failure signature** riêng; đừng hợp nhất mọi lỗi thành một.

### 29.8. Bước 8 — bàn giao fix có bằng chứng

Review comment nên ghi **giá trị được chọn, bằng chứng từ test, nguyên nhân ở tầng nào, thay đổi cần thiết và regression case**. Không ghi “PATH sai, export lại” nếu bạn chưa chứng minh đó là PATH, không phải alias, working directory hoặc config parser.

## 30. Ví dụ hoàn chỉnh: loader Bash với precedence explicit và không source config

Phần này trình bày một chương trình demo **không có deployment/network side effects**. Mục đích là cho reviewer có một hợp đồng kiểm thử rõ và một implementation có thể đọc từng layer.

### 30.1. Contract của DemoApp

- Default <code>mode=check</code>.
- Nếu được chỉ định <code>--config PATH</code>, file bắt buộc tồn tại và chứa đúng một dòng key <code>mode=VALUE</code> hợp lệ; comments/blank lines được cho phép.
- Env <code>DEMO_MODE</code> nếu hiện diện phải có một mode hợp lệ.
- Flag <code>--mode VALUE</code> có ưu tiên cao nhất.
- Chỉ mode <code>check</code>, <code>report</code>, <code>validate</code> được phép.
- Flag trùng, unknown flag, unknown config key, duplicate config key, missing/empty/invalid value → exit code 2.
- Success → stdout <code>mode=...</code>; stderr chứa provenance <code>origin=...</code>; exit code 0.
- Không mở network, không tạo artifacts ngoài file test do harness chủ động tạo.

| Nguồn | Độ ưu tiên |
| --- | --- |
| Explicit CLI <code>--mode</code> | Cao nhất |
| Present env <code>DEMO_MODE</code> | Thứ hai |
| Explicit file <code>--config</code> | Thứ ba |
| Default <code>check</code> | Thấp nhất |

### 30.2. Chương trình minh họa

~~~bash
#!/usr/bin/env bash
set -euo pipefail

die() {
    printf 'Config error: %s\n' "$1" >&2
    exit 2
}

valid_mode() {
    case $1 in
        check|report|validate) return 0 ;;
        *) return 1 ;;
    esac
}

mode=check
origin=default
config_file=''
has_config=0
cli_mode=''
has_cli=0

# Parse CLI, explicit duplicates are rejected.
while (( $# > 0 )); do
    case $1 in
        --config)
            (( $# >= 2 )) || die 'Missing --config value'
            (( has_config == 0 )) || die 'Duplicate --config'
            config_file=$2
            has_config=1
            shift 2
            ;;
        --mode)
            (( $# >= 2 )) || die 'Missing --mode value'
            (( has_cli == 0 )) || die 'Duplicate --mode'
            cli_mode=$2
            has_cli=1
            shift 2
            ;;
        *)
            die 'Unknown argument'
            ;;
    esac
done

# Layer 1: explicit config file, parsed as DATA.
if (( has_config )); then
    [[ -n $config_file && -f $config_file && -r $config_file ]] ||
        die 'Config file missing/unreadable'

    seen_mode=0
    file_mode=''

    while IFS= read -r line || [[ -n $line ]]; do
        [[ -z $line || $line == \#* ]] && continue

        case $line in
            mode=*)
                (( seen_mode == 0 )) || die 'Duplicate mode key'
                file_mode=${line#mode=}
                valid_mode "$file_mode" || die 'Invalid file mode'
                seen_mode=1
                ;;
            *)
                die 'Unknown config key'
                ;;
        esac
    done < "$config_file"

    (( seen_mode == 1 )) || die 'Missing file mode'
    mode=$file_mode
    origin=file
fi

# Layer 2: environment (distinguish unset from empty).
if [[ ${DEMO_MODE+x} ]]; then
    valid_mode "$DEMO_MODE" || die 'Invalid environment mode'
    mode=$DEMO_MODE
    origin=environment
fi

# Layer 3: explicit CLI flag.
if (( has_cli )); then
    valid_mode "$cli_mode" || die 'Invalid CLI mode'
    mode=$cli_mode
    origin=cli
fi

printf 'mode=%s\n' "$mode"
printf 'origin=%s\n' "$origin" >&2
~~~

**Điểm đáng review:**

- Không <code>source</code> hoặc <code>eval</code> file.
- Không để config value được mở rộng như shell syntax.
- Unknown/duplicate/invalid values bị reject với code 2.
- Explicit path không tồn tại không âm thầm được bỏ qua.
- Unset và present-but-empty env có semantics khác nhau.
- Config file được validate **ngay cả khi** layer ưu tiên cao hơn tồn tại, theo contract đã chọn.
- <code>set -euo pipefail</code> không được dùng thay input validation; expected nonzero từ <code>valid_mode</code> được xử lý bằng <code>|| die</code> có chủ đích.
- Mã chỉ in mode và origin, không chạm hệ thống thật.

### 30.3. Tạo fixtures và chạy bằng môi trường child

Trong thư mục thử nghiệm do mình sở hữu, lưu code trên thành <code>config-demo.sh</code>. Không dùng file từ network hoặc shared directory writable sai. Tạo một fixture:

~~~bash
printf 'mode=report\n' > ./settings.lesson.cfg
~~~

Sau đó thử:

~~~bash
# Default:
env -u DEMO_MODE bash ./config-demo.sh

# File:
env -u DEMO_MODE bash ./config-demo.sh --config ./settings.lesson.cfg

# Environment overrides file:
DEMO_MODE=validate bash ./config-demo.sh --config ./settings.lesson.cfg

# CLI overrides environment and file:
DEMO_MODE=validate bash ./config-demo.sh \
    --config ./settings.lesson.cfg --mode check
~~~

Trong GNU/BSD environments thông dụng, <code>env -u</code> bỏ một biến cho child; availability/options có thể khác trên platform. Không dùng ví dụ nguyên xi trên CMD/PowerShell. Với environment đã có <code>DEMO_MODE</code>, việc unset cho child giúp test default và file không bị override ngẫu nhiên.

### 30.4. Expected results

| Test | Stdout | Stderr origin | Exit |
| --- | --- | --- | --- |
| Default | <code>mode=check</code> | <code>origin=default</code> | 0 |
| File only | <code>mode=report</code> | <code>origin=file</code> | 0 |
| File + env | <code>mode=validate</code> | <code>origin=environment</code> | 0 |
| File + env + CLI | <code>mode=check</code> | <code>origin=cli</code> | 0 |
| Empty env | No success stdout | Config error | 2 |
| Unknown flag | No success stdout | Config error | 2 |
| Duplicate file key | No success stdout | Config error | 2 |

### 30.5. Các giới hạn cần cải thiện khi đưa vào production

Ví dụ chỉ nhằm trình bày precedence và validation. Nó chưa xử lý strict file-size limits, CRLF/BOM, Unicode normalization, symlink races, ownership/ACL, TOCTOU-safe file handling, race với config reload, rich parser schema hoặc structured error codes. Nếu áp dụng cho service có đặc quyền, phải dùng parser/library và deployment policy phù hợp, không coi những kiểm tra <code>-f</code>/<code>-r</code> qua path là đủ để tin nguồn.

### 30.6. Vì sao file invalid vẫn bị từ chối dù CLI thắng?

Đây là **quyết định contract**: mọi source được explicitly chọn phải hợp lệ, tránh config lỗi bị che khi CLI override. Một ứng dụng khác có thể chỉ validate **effective value** cuối; điều đó cũng có thể hợp lệ nếu spec nêu rõ. Reviewer phải so source behavior với contract đã công bố, không tuyên bố chỉ một lựa chọn đúng cho mọi hệ thống.
## 31. Bốn tình huống review thực tế

### 31.1. Tình huống A — script deploy chọn sai môi trường trong CI

**Hiện tượng:** developer chạy <code>deploy-tool --target staging</code> thành công ở local, nhưng CI deployment job lại chạy vào một environment không mong muốn.

**Chuỗi cấu hình:**

~~~text
CI workflow variable:
  DEPLOY_ENV=staging

Step A:
  export DEPLOY_ENV=testing

Step B:
  ./deploy.sh

deploy.sh:
  source ./deploy.env
  deploy-tool --target "$DEPLOY_ENV"
~~~

Một reviewer không thể kết luận effective target chỉ từ chuỗi trên, vì:

- Step A và Step B có thể chạy trong **hai processes riêng**, nên export không tự truyền.
- <code>deploy.env</code> có thể đặt lại <code>DEPLOY_ENV</code>.
- <code>deploy-tool</code> có thể tự có config/flag parsing.
- Một path/config file từ checkout PR có thể không thuộc trusted release.

**Phép kiểm tra:**

1. Xác định CI provider và cách truyền environment giữa steps bằng API chính thức.
2. So giá trị được inject vào Step B trước khi script chạy.
3. Xác minh <code>deploy.env</code> được tải từ đâu, có ai được viết và có cần shell source không.
4. Kiểm tra argv thực của <code>deploy-tool</code> trong một test launcher an toàn.
5. Dùng fake deploy client với các mode sentinel và không có production credentials.
6. So environment effective trong app nếu có API/config diagnostic được sanitize.

**Hướng sửa:** cấu hình deploy target từ một nguồn được ủy quyền rõ, đưa explicit flag qua wrapper, validate allowlist, tách trusted deploy job khỏi untrusted PR, dùng mock/staging fixtures trong CI. Không chỉ thêm <code>echo "$DEPLOY_ENV"</code> rồi xem đó là bằng chứng app đã dùng target ấy.

### 31.2. Tình huống B — PowerShell module hoạt động local, thất bại trong Task Scheduler

**Hiện tượng:** <code>Get-Report</code> có trong terminal của người vận hành nhưng scheduled script báo command not found.

**Giả thuyết:**

- Interactive PowerShell profile đã thêm module directory vào <code>PSModulePath</code>.
- Task Scheduler dùng <code>pwsh</code> thay <code>powershell.exe</code> hoặc ngược lại.
- Module cài ở CurrentUser scope nhưng task chạy service identity khác.
- Task dùng khác cwd/config path.
- Module resolution được shadow bởi module cùng tên ở path khác.

**Phép đo không thực thi module đáng ngờ:**

~~~powershell
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Command Get-Report -All -ErrorAction SilentlyContinue
Get-Module -ListAvailable |
    Select-Object Name, Version, Path
~~~

Các lệnh trên là **metadata observation** trong process đang chạy. Cần test cùng identity/engine của task, không suy từ interactive session. Nếu module directory có ACL không phù hợp, báo rủi ro cho owner; không thêm Everyone Modify để giải quyết lỗi.

**Hướng sửa:** pin runtime, module artifact/version và path do deployment identity quản lý; explicit <code>Import-Module</code> từ trusted location khi cần; task khai báo correct working directory và chạy với least privilege. Test <code>-NoProfile</code> ngay trong CI tương ứng.

### 31.3. Tình huống C — Bash function “local” làm downstream tool dùng sai PATH

**Hiện tượng:** bên ngoài function, <code>formatter</code> resolve tới một executable tin cậy; bên trong function, <code>formatter</code> chọn một version khác.

~~~bash
# Mô hình để phân tích:
format_report() {
    local PATH="$HOME/custom-bin:$PATH"
    formatter --output ./report.txt
}
~~~

<code>local PATH</code> tạo một binding trong function. Trong Bash, environment variables được export có thể giữ export attribute theo rules tương ứng, và commands được chạy trong function có thể thấy giá trị PATH khác. Tuy nhiên function có thể còn chịu ảnh hưởng alias/function definitions và command hashing; cần đo actual resolution.

**Phép đo:** trong một subshell/test function có path fixtures an toàn, so <code>type -a formatter</code> trước và trong function; kiểm version/tool path. Không tự tạo executable cùng tên trong shared writable directory hoặc root PATH chỉ để chứng minh rủi ro.

**Hướng sửa:** dependencies được pin bằng executable path/version được quản lý; nếu cần PATH local, xác định rõ permission/trust và scope, không để PATH biến đổi âm thầm trong generic helper.

**Điểm học:** <code>local</code> giải quyết scope của binding, **không khẳng định** mọi child process/function gọi trong scope sẽ không chịu ảnh hưởng.

### 31.4. Tình huống D — CMD in giá trị cũ và team nghi config precedence

**Hiện tượng:** batch file:

~~~bat
@echo off
setlocal
set "MODE=check"
(
    set "MODE=report"
    echo MODE=%MODE%
)
endlocal
~~~

Dòng <code>echo</code> trong block in <code>check</code>, khiến reviewer tưởng config file cũ được ưu tiên cao. Nhưng đây có thể là **percent expansion timing** của CMD: block được parse trước khi command trong block thay giá trị.

**Phép kiểm tra:** dùng fixture không nhạy cảm, in sau block và so với delayed expansion trong một batch test cô lập. Không sửa policy hoặc environment machine vì đây là parser context.

**Hướng sửa:** thiết kế batch tránh expansion của state mutable trong parenthesized blocks, hoặc dùng delayed expansion có kiểm tra dữ liệu chứa <code>!</code>; tốt hơn với workflow phức tạp là chuyển parsing/cấu hình sang script language hỗ trợ structured data và types rõ hơn theo policy của tổ chức.

### 31.5. So sánh bốn nguyên nhân

| Tình huống | Tầng gây hiểu nhầm | Sai lầm hay gặp |
| --- | --- | --- |
| CI deploy | Step process boundaries + source precedence | Tưởng export step A áp cho step B |
| Task Scheduler | Engine/account/module path | Tưởng profile cá nhân được task nạp |
| Bash local PATH | Function scope + child lookup | Tưởng local không ảnh hưởng lệnh con |
| CMD block | Expansion timing | Tưởng mode bị config source ưu tiên |

Tất cả đều được xem như “cấu hình bị ghi đè”, nhưng **cách khắc phục khác nhau**. Reviewer có ích là người định vị được tầng gây lỗi, không chỉ đề xuất thêm một assignment cuối script.
## 32. Hai mươi hai thí nghiệm an toàn về kế thừa, scope và precedence

Các bài tập sử dụng tên biến bắt đầu bằng <code>LESSON_</code> hoặc <code>DEMO_</code>, dữ liệu giả và process thông thường. Không sửa User/Machine PATH, registry, cron, systemd units, CI secrets hay scheduled tasks thật. Với Bash/POSIX, một số ví dụ dùng <code>/bin/sh</code>/<code>/bin/bash</code> giả định chúng đã được cài; trên Windows dùng PowerShell/CMD lab riêng. **Mỗi thí nghiệm có câu hỏi và đáp án định hướng**, không yêu cầu truy cập bất kỳ file khác của module.

### 32.1. Bài A — biến shell có truyền cho child trước export không?

~~~bash
(
    unset LESSON_FLAG
    LESSON_FLAG=local
    /bin/sh -c 'printf "Child=<%s>\n" "$LESSON_FLAG"'
)
~~~

**Đáp án:** trong trường hợp Bash/POSIX shell thông thường, child không thấy <code>LESSON_FLAG</code> vì biến chưa export. Shell hiện tại vẫn có giá trị <code>local</code>.

### 32.2. Bài B — export và khởi chạy child

~~~bash
(
    unset LESSON_FLAG
    export LESSON_FLAG=visible
    /bin/sh -c 'printf "Child=<%s>\n" "$LESSON_FLAG"'
)
~~~

**Đáp án:** child nhận <code>visible</code>. Đây là environment inheritance; child không được chia sẻ biến shell cha theo reference.

### 32.3. Bài C — child không sửa ngược parent

~~~bash
(
    export LESSON_FLAG=outer
    /bin/sh -c 'LESSON_FLAG=inner; printf "child=%s\n" "$LESSON_FLAG"'
    printf 'parent=%s\n' "$LESSON_FLAG"
)
~~~

**Đáp án:** child in <code>inner</code>, parent in <code>outer</code>. Process state được tách theo lifecycle.

### 32.4. Bài D — assignment chỉ cho một command

~~~bash
(
    unset LESSON_FLAG
    LESSON_FLAG=once /bin/sh -c 'printf "child=%s\n" "$LESSON_FLAG"'
    printf 'parent=<%s>\n' "${LESSON_FLAG-}"
)
~~~

**Đáp án:** với external <code>/bin/sh</code> trong Bash, child nhận <code>once</code>, parent không giữ assignment này. Special builtins/functions có thể có khác biệt, vì vậy đừng tổng quát cho mọi invocation form.

### 32.5. Bài E — source và subshell

~~~bash
(
    LESSON_FLAG=outer
    ( LESSON_FLAG=inner )
    printf 'After subshell=%s\n' "$LESSON_FLAG"
)
~~~

**Đáp án:** vẫn là <code>outer</code>. Nếu một file tin cậy được source trực tiếp trong current shell để gán biến, biến đó có thể ảnh hưởng caller; nếu source trong subshell, thay đổi không lan về parent.

### 32.6. Bài F — function local

~~~bash
(
    LESSON_MODE=outer
    f() {
        local LESSON_MODE=inner
        printf 'function=%s\n' "$LESSON_MODE"
    }
    f
    printf 'caller=%s\n' "$LESSON_MODE"
)
~~~

**Đáp án:** function in <code>inner</code>, caller in <code>outer</code> khi dùng Bash <code>local</code>. Không sử dụng ví dụ nguyên xi cho POSIX sh nếu shell không hỗ trợ <code>local</code>.

### 32.7. Bài G — unset và empty khác nhau

~~~bash
(
    unset LESSON_MODE
    printf 'unset fallback=%s\n' "${LESSON_MODE-default}"
    LESSON_MODE=''
    printf 'empty-but-present fallback=%s\n' "${LESSON_MODE:-default}"
)
~~~

**Đáp án:** phép mở rộng chỉ fallback khi unset (không có dấu hai chấm) và phép mở rộng fallback khi unset **hoặc** empty (có dấu hai chấm) có thể khác nhau. Trong ví dụ, cả hai đang in default, nhưng nếu dùng <code>${LESSON_MODE-default}</code> sau khi set empty, nó sẽ in chuỗi rỗng. Reviewer cần viết test đủ để phân biệt các trường hợp.

### 32.8. Bài H — export attribute còn hiệu lực khi gán lại

~~~bash
(
    export LESSON_MODE=one
    LESSON_MODE=two
    /bin/sh -c 'printf "child=%s\n" "$LESSON_MODE"'
)
~~~

**Đáp án:** child thấy <code>two</code> nếu export attribute được giữ. Không giả định mọi assignment sau <code>export</code> làm biến “không còn được export”.

### 32.9. Bài I — PATH resolution là behavior, không chỉ text

~~~bash
type -a sh 2>/dev/null || :
command -v sh || :
~~~

**Đáp án:** in command resolution của shell hiện tại; nó không chứng minh owner/trust của executable, hoặc tool version có đúng trên CI hay không. Đừng thay PATH system-wide để thử.

### 32.10. Bài J — environment tối giản không còn profile vars

~~~bash
env -i PATH=/usr/bin:/bin HOME=/tmp \
    /bin/sh -c 'printf "PATH=%s HOME=%s\n" "$PATH" "$HOME"'
~~~

**Đáp án:** child nhận explicit PATH/HOME và những biến shell tự thiết lập nếu có; nó không mặc định kế thừa tất cả keys của parent. Nhưng env minimization không phải sandbox.

### 32.11. Bài K — precedence của DemoApp khi chỉ có default

**Nhiệm vụ:** chạy loader mục 30 khi không có <code>DEMO_MODE</code>, không chỉ định <code>--config</code> và <code>--mode</code>.

**Đáp án:** stdout <code>mode=check</code>, stderr <code>origin=default</code>, exit 0; nếu thấy source khác thì cần xem environment thực của launcher.

### 32.12. Bài L — file thắng default nhưng env thắng file

**Nhiệm vụ:** tạo fixture <code>mode=report</code>; chạy loader với env unset và với <code>DEMO_MODE=validate</code>.

**Đáp án:** file-only chọn <code>report</code>; file + env chọn <code>validate</code> theo **contract của DemoApp**, không phải Bash quy định universal precedence.

### 32.13. Bài M — CLI thắng cả file và env

**Nhiệm vụ:** với config <code>mode=report</code> và env <code>DEMO_MODE=validate</code>, truyền <code>--mode check</code>.

**Đáp án:** chọn <code>check</code>, origin <code>cli</code>, exit 0. Nếu wrapper không truyền flag tới child, kết quả có thể khác; kiểm argv trước khi đổ lỗi cho parser.

### 32.14. Bài N — empty environment có phải unset không?

~~~bash
(
    DEMO_MODE='' bash ./config-demo.sh
)
~~~

**Kỳ vọng:** loader mục 30 trả 2 vì env có mặt nhưng value rỗng không hợp lệ. Không âm thầm dùng default: đó là lựa chọn được ghi trong contract bài.

### 32.15. Bài O — duplicate configuration key

**Nhiệm vụ:** fixture có hai dòng <code>mode=check</code> và <code>mode=report</code>; chỉ định rõ file đó.

**Đáp án:** parser mẫu phải reject với exit 2. Dù một source sau có thể thắng source trước theo một số applications, DemoApp đã chọn **duplicate key là lỗi**, không last-wins.

### 32.16. Bài P — PowerShell variable khác Env: variable

~~~powershell
$LessonMode = 'local'
$env:LESSON_MODE = 'environment'

[pscustomobject]@{
    Variable = $LessonMode
    EnvValue = $env:LESSON_MODE
}
~~~

**Đáp án:** output có hai values khác nhau. Native tool đọc environment key <code>LESSON_MODE</code> không tự biết <code>$LessonMode</code>. Trong bài lab thực, nên chạy trong child session hoặc restore environment key khi xong.

### 32.17. Bài Q — PowerShell function scope

~~~powershell
$LessonMode = 'outer'
function Get-LessonMode {
    $LessonMode = 'inner'
    $LessonMode
}
Get-LessonMode
$LessonMode
~~~

**Đáp án:** output trong function là <code>inner</code>, sau function là <code>outer</code>. Nếu dùng <code>$global:LessonMode</code>, behavior có thể khác và phải được review như side effect.

### 32.18. Bài R — profiles và module paths không phải một giá trị

~~~powershell
$PROFILE.CurrentUserCurrentHost
$env:PSModulePath -split [IO.Path]::PathSeparator
Get-Command git -All -ErrorAction SilentlyContinue
~~~

**Đáp án:** ba lệnh phản ánh profile path, module search directories và command resolution. Không suy chúng là cùng một config layer. Những paths in ra có thể là metadata nội bộ, sanitize khi chia sẻ.

### 32.19. Bài S — CMD percent expansion trong block

~~~bat
@echo off
setlocal
set "LESSON_MODE=before"
(
    set "LESSON_MODE=after"
    echo inside=%LESSON_MODE%
)
echo outside=%LESSON_MODE%
endlocal
~~~

**Đáp án:** trong CMD, inside có thể in <code>before</code> vì expansion sớm; outside block in <code>after</code>. Đây là parsing, không phải user-level config precedence.

### 32.20. Bài T — CMD setlocal khôi phục giá trị cũ

**Nhiệm vụ:** trong một batch script thử nghiệm, đặt <code>LESSON_MODE=outer</code>, vào <code>setlocal</code>, đổi thành <code>inner</code>, rồi <code>endlocal</code>.

**Đáp án:** sau <code>endlocal</code>, environment state trước <code>setlocal</code> thường được khôi phục; không phải biến luôn bị unset. Tránh dùng tên environment key có ý nghĩa thật trong system.

### 32.21. Bài U — review CI step boundary

**Tình huống:** Step 1 <code>export VERSION=1.2</code>; Step 2 gọi <code>./build.sh</code> và kỳ vọng biến xuất hiện, nhưng step launcher tách processes.

**Đáp án:** export trong Step 1 không sửa environment của CI runner parent để Step 2 tự kế thừa. Dùng provider-supported mechanisms để truyền values, hoặc đặt env ở scope job/step phù hợp. Không copy toàn environment để chữa lỗi.

### 32.22. Bài V — viết một nhận xét code review đủ bằng chứng

**Nhiệm vụ:** một task PowerShell chạy từ Task Scheduler chọn module khác với interactive terminal, dù cùng command name. Hãy ghi comment gồm: assumption, observed path/engine/account, source trust, fix và test.

**Đáp án định hướng:** không viết “Import-Module lỗi, thêm PATH đi”. Nên yêu cầu pin PowerShell edition, script/module version/path, kiểm PSModulePath và ACL, dùng runner dưới service identity với <code>-NoProfile</code> theo contract, rồi test command resolution và output. Không import module không tin vào privileged shell chỉ để kiểm behavior.

## 33. Hai mươi câu hỏi tự kiểm tra có đáp án

### Câu 1. Kế thừa, phạm vi và ưu tiên có phải cùng một cơ chế không?

**Đáp án:** không. **Kế thừa** nói nguồn environment/process ban đầu; **phạm vi** nói một assignment có hiệu lực ở đâu/đến khi nào; **ưu tiên** nói nguồn nào thắng khi nhiều nguồn cùng đặt giá trị. Ví dụ một exported variable có thể đi vào child (kế thừa), bị function local shadow (scope) và vẫn bị CLI flag override (precedence).

### Câu 2. Vì sao shell variable chưa export thường không đến child executable?

**Đáp án:** Bash có shell variables riêng; chỉ những variables được đưa vào process environment theo cơ chế export/invocation được truyền khi exec child. Một assignment không được export có thể dùng trong current shell nhưng không tự xuất hiện trong environment của native program.

### Câu 3. Child process gán biến có thay parent đang chạy không?

**Đáp án:** không theo cơ chế environment variables thông thường. Child có environment riêng. Parent chỉ thay state nếu chủ động xử lý output/IPC hoặc dùng cơ chế khác; không phải child có quyền viết ngược environment memory của parent.

### Câu 4. Vì sao một biến từng được export có thể vẫn export sau khi gán lại?

**Đáp án:** trong Bash, export là một variable attribute. Assignment giá trị mới thông thường không tự bỏ attribute đó. Nếu cần phép thử “chưa export”, nên dùng biến mới hoặc unset/loại attribute trong environment thử trước.

### Câu 5. Khi nào dùng subshell thay vì source trực tiếp?

**Đáp án:** khi muốn chạy các thay đổi shell state có phạm vi bên trong subshell và không làm bẩn caller. Source trực tiếp nạp code vào current shell, có thể thay variables, cwd, options, functions và traps. Nếu file không đáng tin, không nên source trong cả hai trường hợp vì subshell không phải sandbox bảo mật.

### Câu 6. Bash local có đảm bảo không ảnh hưởng những hàm khác không?

**Đáp án:** không. Bash có dynamic scoping với local variables trong functions; nested called functions có thể nhìn thấy binding của caller theo semantics tương ứng. Native commands được launch trong function cũng có thể nhận exported env values từ scope ấy. <code>local</code> không tương đương process isolation.

### Câu 7. Vì sao env variable unset và empty phải được test riêng?

**Đáp án:** application có thể dùng default khi key không tồn tại nhưng reject hoặc coi empty như “clear”. Bash expansions với và không có dấu <code>:</code> trước dấu gạch ngang cũng phân biệt unset-only và unset-or-empty. Trộn hai trạng thái có thể gây sai override hoặc lộ config lỗi.

### Câu 8. CLI luôn có ưu tiên cao nhất trên mọi công cụ không?

**Đáp án:** không. Đây là thiết kế phổ biến ở một số CLI nhưng không phải luật chung của shell/OS. Một application có thể ưu tiên file, policy server, user profile hay merge nhiều nguồn theo key. Review docs/parser/tests đúng version.

### Câu 9. Một source config invalid nhưng CLI đã override có nên fail không?

**Đáp án:** tùy contract. DemoApp trong bài chọn **validate tất cả explicitly selected sources** và fail nếu file invalid. Ứng dụng khác có thể validate chỉ effective value. Quan trọng là policy được ghi rõ và test, không để behavior bất ngờ.

### Câu 10. .env có tự động là data-only không?

**Đáp án:** không. Nếu Bash đọc bằng <code>source</code>/<code>.</code>, file là shell code và có thể chạy command substitutions. Dotenv library và systemd EnvironmentFile có grammar riêng, không mặc nhiên giống shell. Dùng parser data có schema cho file không thuộc nguồn code được tin cậy.

### Câu 11. Một script dùng absolute path đã chắc chọn code đáng tin chưa?

**Đáp án:** chưa. Absolute path giảm nhập nhằng relative lookup/PATH nhưng file hoặc parent directory có thể writable bởi principal không đáng tin, symlink có thể đổi target hoặc artifact đã bị thay. Trust/provenance và write permissions vẫn phải được review.

### Câu 12. PowerShell $Mode và $env:MODE có truyền cùng giá trị cho native child không?

**Đáp án:** không tự động. <code>$Mode</code> là PowerShell variable theo scope; <code>$env:MODE</code> là environment variable của process có thể được child kế thừa. Cần explicit mapping nếu muốn dùng giá trị của biến thông thường làm environment của executable.

### Câu 13. Dot-source .ps1 và & .ps1 khác nhau thế nào?

**Đáp án:** dot-sourcing thực thi script trong caller scope, có thể làm thay variables/functions caller; call operator chạy script theo script-scope invocation thích hợp. Nhưng cả hai vẫn thực thi code với OS rights của process, không phải sandbox. Nếu file có untrusted writer, vấn đề bảo mật còn nguyên.

### Câu 14. PowerShell profile được nạp trong CI pwsh -NoProfile không?

**Đáp án:** <code>-NoProfile</code> ngăn profile startup theo PowerShell invocation rules. Nhưng process vẫn có inherited environment, PATH, PSModulePath, toolchain và config files mà script/app tự đọc. Do đó no-profile không đồng nghĩa sạch mọi nguồn.

### Câu 15. $ErrorActionPreference và $LASTEXITCODE có quan hệ gì?

**Đáp án:** preference điều khiển PowerShell error behavior theo semantics cmdlet/engine/version; <code>$LASTEXITCODE</code> lưu numeric code từ native program gần nhất liên quan. Chúng là hai loại state khác nhau. Khi review failure handling phải phân biệt terminating/non-terminating cmdlet errors với native exit status.

### Câu 16. Vì sao CMD echo trong block có thể in giá trị cũ?

**Đáp án:** percent expansion trong parenthesized block thường xảy ra khi parser đọc cả block, trước khi các assignments bên trong chạy. Delayed expansion đọc theo thời điểm khác nhưng có thể làm thay dữ liệu chứa <code>!</code>. Đây là parser behavior chứ không nhất thiết do config source precedence.

### Câu 17. Vì sao export ở CI step trước không chắc đến step sau?

**Đáp án:** nhiều CI providers chạy mỗi step trong process/shell riêng. Assignment/export của Step A không sửa environment của runner parent. Phải dùng provider-specific environment/output passing hoặc khai báo ở scope job/step phù hợp, thay vì giả định process inheritance ngược chiều.

### Câu 18. Process đã chạy có thấy User PATH mới ngay không?

**Đáp án:** không tự động. Mỗi process có environment snapshot/runtime state, launcher/scheduler có quy tắc xây environment riêng. Thay User/Machine settings ảnh hưởng cách process mới được tạo, và app có thể cache PATH/config. Cần kiểm đúng consumer/timing/reload contract.

### Câu 19. Nếu hai configs cùng đặt list, nguồn nào thắng?

**Đáp án:** phải xem application merge semantics: replace, append, prepend, deep merge hoặc loại bỏ duplicates. Không suy từ precedence scalar cho list/object. Nếu list chứa executable search paths hoặc network endpoints, những entries còn sót có thể gây rủi ro.

### Câu 20. Khi phát hiện config override bất thường, reviewer cần chứng minh điều gì?

**Đáp án:** ghi rõ (1) nguồn/writer của mỗi layer, (2) state shell trước launch, (3) argv/environment child nhận được, (4) parser effective value, (5) behavior quan sát, (6) test một biến với sentinel, (7) fix ở đúng boundary và regression tests. Không chỉ in một biến trong shell rồi tuyên bố app đã dùng nó.

## 34. Checklist review: kế thừa, phạm vi và precedence

### 34.1. Context và chủ thể thực thi

- **Xác định script entrypoint thực tế**: được source, chạy bằng Bash, PowerShell, CMD, scheduler hay CI wrapper?
- **Xác định OS, shell/engine version và launcher** được cam kết hỗ trợ.
- **Xác định process identity, account/group/token và permissions** của consumer.
- **Biết cwd và script directory có khác nhau không**.
- **Biết environment được parent tạo ra hay launcher xây lại**.
- **Không suy environment của CI/service từ interactive terminal developer**.
- **Biết config được đọc lúc startup, mỗi invocation hay được reload động**.
- **Không coi session/launcher mới thấy cùng PATH ngay sau OS settings update**.
- **Phân biệt environment variables với application-level effective configuration**.

### 34.2. Bash variable inheritance

- **Tìm các assignment có/không có export** trước native child invocation.
- **Kiểm trạng thái export attribute đã tồn tại từ trước**.
- **Kiểm command-prefix assignments** có phạm vi khác assignments trong shell không.
- **Phân biệt unset với empty**, đặc biệt khi dùng default expansion.
- **Không suy child sửa ngược parent environment**.
- **Xác định lệnh nào chạy trong subshell, pipeline, command substitution hoặc child script**.
- **Đừng chờ child script kích hoạt PATH cho parent bằng assignment thông thường**.
- **Biết <code>readonly</code> không phải security boundary**.
- **Nếu cần return values từ child, dùng structured output/IPC thích hợp**, không giả định shared variables.
- **Không in environment với secrets vào logs để chứng minh một key đã truyền**.

### 34.3. Bash scope và startup

- **Phân biệt source/dot với gọi interpreter/file trực tiếp**.
- **Kiểm functions dùng local/global variables**, nhất là PATH/IFS/CDPATH.
- **Nhớ Bash dynamic scoping** khi một function gọi function khác.
- **Xem shell options, shopt, aliases, functions và traps có bị source file đổi không**.
- **Xác định login/interactive/noninteractive Bash mode thực tế**.
- **Kiểm BASH_ENV, profile/rc paths** khi launcher cho phép nạp.
- **Không source untrusted .env vì file mang tên cấu hình**.
- **Không dùng eval hoặc bash -c từ config/user input** để khôi phục semantics.
- **Đừng xem set -euo pipefail là sandbox hay bằng chứng đã validate config**.
- **Nếu script dùng Bash-only syntax, khai báo Bash interpreter rõ**, không gọi là POSIX sh portable.

### 34.4. PATH và command resolution

- **Biết lệnh là alias, function, builtin hay external executable**.
- **Đọc PATH order đúng OS và delimiter**: <code>:</code> Unix, <code>;</code> Windows.
- **Không thêm untrusted/user-writable directories vào privileged PATH/PSModulePath**.
- **Pin executable/tool version ở automation quan trọng**.
- **Kiểm full path vẫn có ACL/owner/provenance đúng**, không coi absolute path tự trusted.
- **Tính tới command hashing/module autoloading và startup aliases**.
- **Xác minh command resolution trong process thực của CI/service**.
- **Không sửa system PATH để giải quyết một test nhỏ**.
- **Không đánh đồng command name resolution với application config precedence**.

### 34.5. PowerShell scope và preference

- **Phân biệt PowerShell variable <code>$Name</code> với process environment <code>$env:NAME</code>**.
- **Nếu child native tool cần value, đảm bảo nó được truyền qua env/argv/input có chủ đích**.
- **Phân biệt function, script, global, private và module boundaries**.
- **Đánh giá dot-sourcing có làm caller state thay ngoài contract không**.
- **Kiểm profile paths, PSModulePath và module versions cho engine/identity thật**.
- **Xác định <code>-NoProfile</code> chỉ giảm profile loading, không xóa env hoặc cách ly OS**.
- **Kiểm <code>$ErrorActionPreference</code>, <code>$PSDefaultParameterValues</code> có bị sửa ở scope rộng không**.
- **Biết preference variables khác native exit code và app config**.
- **Không giả định PowerShell 5.1 và 7.x cùng encoding/argv/module behavior**.
- **Chỉ in redacted diagnostics**, không phơi token qua environment dump.

### 34.6. CMD và Windows environment

- **Biết set/setlocal/endlocal được gọi trong batch hay child CMD**.
- **Không coi setlocal là env -i hay process sandbox**.
- **Xác định percent expansion và delayed expansion trong parenthesized blocks**.
- **Test dữ liệu có dấu <code>!</code>, <code>%</code> và spaces nếu dùng delayed expansion**.
- **Không lạm dụng CALL làm extra parsing layer cho data chưa tin cậy**.
- **Phân biệt User/Machine registry-backed environment với process environment**.
- **Không tự sửa system PATH/registry bằng setx để thử config precedence**.
- **Review Task Scheduler Program/Arguments/Start in/account** theo môi trường thật.
- **Không dùng Administrator mặc định để che lỗi access control**.

### 34.7. Config precedence và parsing contract

- **Liệt kê tất cả nguồn**: defaults, files, env, CLI, profiles, remote configuration.
- **Ghi precedence riêng cho từng key/nhóm key** thay vì một quy tắc chung tự suy.
- **Làm rõ merge vs replace** với lists/maps và repeated flags.
- **Định nghĩa absent, unset, null và empty** theo parser schema.
- **Định nghĩa duplicate/unknown keys và invalid source behavior**.
- **Định nghĩa ai được chọn config path và include files**.
- **Xác định config files được đọc theo cwd hay relative to file path**.
- **Kiểm file format/grammar thực**: shell source, dotenv, systemd, JSON hay YAML.
- **Validate trước mọi privileged/irreversible side effects**.
- **Không bỏ qua một source invalid nếu contract bắt buộc validate**.
- **Biết thời điểm nạp/reload và các caches còn giữ value cũ**.
- **Dùng sentinel values khác nhau cho từng layer để test precedence**.
- **Không lẫn app parser precedence với shell assignment order**.

### 34.8. CI, services, SSH và container

- **Kiểm scope workflow/job/step theo chính CI provider**.
- **Không giả định export từ Step A truyền sang Step B** nếu chúng chạy processes riêng.
- **Truyền data giữa steps bằng cơ chế provider-supported có kiểm soát**.
- **Không cho untrusted PR code nạp deployment secrets**.
- **Với cron/systemd, xác định startup shell, WorkingDirectory, User và env files**.
- **Với systemd, kiểm effective unit/drop-ins thay vì chỉ một unit snippet**.
- **Với sudo/su, kiểm policy lọc/đổi environment, PATH, HOME**.
- **Với SSH, phân biệt local expansion và remote shell environment**.
- **Không giả định SSH tự truyền mọi local exported key**.
- **Với container, ghi image/runtime overrides, entrypoint và app parser layers**.
- **Pin tool/image versions hoặc digest khi reproducibility cần**.
- **Dùng test/staging credentials, không tắt TLS/host-key verification cho debug**.

### 34.9. Trust, secrets và code review evidence

- **Xác định principal nào ghi được từng source**, kể cả parent directories.
- **Không để lower-trust config override security-critical values tùy ý**.
- **Không để user-writable startup/profile/script quyết định privileged code loading**.
- **Không coi quote, read-only attribute hoặc chmod của file leaf là đủ provenance**.
- **Nếu source từng writable sai, xác minh artifact content từ trusted release**.
- **Redact secrets trong logs/effective config dumps**.
- **Không in toàn environment hoặc bật shell tracing trên job có secrets**.
- **Không dùng eval/Invoke-Expression để parse config strings**.
- **Kiểm output file/remote endpoint được config trỏ tới đúng scope quyền**.
- **Có rollback/incident response nếu phát hiện source bị thay trái phép**.

### 34.10. Tests và bàn giao

- **Có baseline working/failing** theo cùng schema, không chỉ một screenshot.
- **Có fixture an toàn và child processes riêng để test variables**.
- **Test default/file/env/CLI precedence** cùng absent/empty/invalid/duplicate keys.
- **Kiểm argv/env thực của child khi cần**, không chỉ shell value.
- **Kiểm effective app configuration, không tin một console print trước override**.
- **Test đúng engine, launcher, cwd, permissions và PATH của supported environment**.
- **Có negative tests chứng minh parser từ chối cấu hình sai trước side effects**.
- **Kiểm output, numeric exit status và side effects trong test**.
- **Không để tests phụ thuộc profile, history hoặc stale artifacts của developer**.
- **Lưu sanitized evidence và regression tests từ failure mode đã xác nhận**.
- **Ghi rõ điều chưa biết và giới hạn của các phép đo theo thời điểm**.
- **Tách content-writing step khỏi vòng QA/refactor chuyên môn tiếp theo theo workflow**.

### 34.11. Bảy câu hỏi cuối để review một key cấu hình

1. **Ai đặt?** Default, config, launcher, startup, env, flag hay remote policy?
2. **Ai thấy?** Current shell, function, subshell, child process hay app parser?
3. **Thấy khi nào?** Startup, invocation, reload hay đọc từ cache?
4. **Ai thắng?** Có spec về precedence, merge, absent/empty/duplicate không?
5. **Ai được sửa?** File/parent directory/environment/CLI có đúng trust tier không?
6. **Chứng minh bằng gì?** Sentinel tests và effective configuration đã được sanitize?
7. **Nếu sai thì sao?** Có failure code, side-effect boundary, rollback và regression test không?

**Reviewer không cần yêu cầu mọi script dùng một thứ tự ưu tiên giống nhau. Reviewer cần yêu cầu mọi script có một thứ tự ưu tiên rõ, có kiểm soát và có thể kiểm chứng.**

## 35. Thuật ngữ, tài liệu nền và kết luận

### 35.1. Những thuật ngữ nên dùng chính xác

| Thuật ngữ | Định nghĩa trong bài | Nhầm lẫn cần tránh |
| --- | --- | --- |
| **Inheritance** | Environment/state được đưa từ launcher/parent sang child theo process-creation contract | Không có nghĩa child sửa ngược parent |
| **Scope** | Vùng nhìn thấy và thời hạn của một binding | Không đồng nghĩa OS permissions |
| **Precedence** | Quy tắc chọn value khi nhiều nguồn có cùng key | Không phải luật chung của mọi shell |
| **Default** | Giá trị khi không có override hợp lệ | Không luôn bằng empty/unset |
| **Override** | Nguồn thay value của layer khác | Cần authorization để override key nhạy cảm |
| **Merge** | Kết hợp nhiều values/structures | Không luôn là last-wins |
| **Export** | Đưa shell variable vào environment của child theo cơ chế shell | Không tạo shared parent-child memory |
| **Subshell** | Shell context/process con cho lệnh/nhóm lệnh theo shell semantics | Không phải sandbox bảo mật |
| **Source/dot-source** | Nạp script code vào current shell/scope | Không phải data parser vô hại |
| **Profile/rc** | Startup files được một shell/host đọc theo invocation mode | Không phải process nào cũng nạp |
| **Effective config** | Values ứng dụng thực dùng sau parse/merge/overrides | Không chỉ là output của env dump |
| **Provenance** | Nguồn gốc và đường phát hành một value/artifact | Không được tự suy từ filename |
| **Sentinel value** | Giá trị phân biệt dùng để xác định layer thắng trong tests | Không phải production secret |
| **Unset** | Environment/key không hiện diện trong context xét | Không đồng nhất empty string |
| **Reload** | Cơ chế app cập nhật settings đã nạp trước đó | File đổi không tự chứng minh reload |
| **Trust boundary** | Ranh giới giữa writer/source và consumer có độ tin cậy/quyền khác | Không chỉ root so với user thường |
| **Snapshot** | Bản môi trường/state ở một thời điểm | Không đồng nghĩa dữ liệu đồng bộ liên tục |
| **Launcher** | Thành phần tạo process: terminal, CI, scheduler, service, SSH, runtime | Không mặc định chuyển nguyên environment cha |
| **Command resolution** | Cách shell chọn command cho một tên | Không phải parser precedence của app |
| **Regression test** | Test giữ failure condition để tránh lỗi tái diễn | Không chỉ chụp output đã thay |

### 35.2. Nguồn tham khảo kỹ thuật chính thức

1. [GNU Bash Manual — Shell Parameters](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameters.html): variable/parameter rules trong Bash.
2. [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): <code>export</code>, <code>.</code> và các builtins liên quan.
3. [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): profile, rc, noninteractive startup và <code>BASH_ENV</code>.
4. [GNU Bash Manual — Shell Functions](https://www.gnu.org/software/bash/manual/html_node/Shell-Functions.html): functions và local variables/dynamic scoping.
5. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell assignments, expansion, command execution và environment.
6. [Linux man-pages — environ(7)](https://man7.org/linux/man-pages/man7/environ.7.html): Unix process environment.
7. [Microsoft Learn — about_Environment_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): PowerShell environment provider/process environment, platform details.
8. [Microsoft Learn — about_Scopes](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_scopes): Global, Script, Local, Private và module scopes.
9. [Microsoft Learn — about_Profiles](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles): profile files và host-specific behavior.
10. [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): PowerShell preference variables.
11. [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): argument/parser differences.
12. [Microsoft Learn — Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command): PowerShell command resolution.
13. [Microsoft Learn — setlocal (Windows commands)](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal): CMD batch environment scoping.
14. [Microsoft Learn — set (Windows commands)](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1): CMD environment variable assignment.
15. [systemd.exec manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): service execution environment, WorkingDirectory, Environment/EnvironmentFile.
16. [systemd.unit manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html): unit overrides/drop-ins và effective configuration.

**Lưu ý nguồn:** links có thể mở phiên bản docs mặc định khác theo thời gian. Khi review production, đối chiếu đúng Bash/PowerShell/CMD version, OS distro, shell mode, CI provider và systemd release. Tài liệu của một shell không thay đặc tả precedence của application cụ thể.

### 35.3. Ranh giới của những ví dụ

- Các paths, environment keys, output values và app names là **minh họa**, không mô tả một hệ thống nội bộ có thật.
- Những snippets <code>env -i</code> và <code>-NoProfile</code> giảm biến môi trường hoặc startup dependence, **không tạo sandbox**.
- Data-only parser ở mục 30 được viết cho demo, chưa có full Unicode/size/security protections cần cho production.
- Tests quan sát value ở một thời điểm không tự chứng minh process khác chưa từng đọc config cũ.
- Không có một thứ tự config precedence chung cho mọi CLI, shell, CI tool hoặc service.
- Permission/owner đúng ở file leaf không đủ nếu parent directories hoặc artifacts trong release chain không được tin.
- Một bản sửa ưu tiên cấu hình chỉ được xem là có bằng chứng khi kiểm cả effective app behavior và side effects phù hợp.

---

**Ghi nhớ:** Khi **đánh giá script**, cần tách rõ ba câu hỏi. **Kế thừa** trả lời “launcher/parent đã đưa những giá trị nào vào process mới?”; **phạm vi** trả lời “assignment, variable, function hay preference này sống ở đâu và có làm đổi caller/child không?”; **thứ tự ưu tiên** trả lời “khi CLI, environment, file config và defaults xung đột thì parser nào quyết định value cuối?”. Bash <code>export</code>, <code>source</code>, subshell, dynamic function scope và startup files khác PowerShell <code>$env:</code>, script/module scopes, profiles và preferences; CMD lại có <code>setlocal</code> và percent/delayed expansion timing. Không dùng một lệnh in biến để đoán toàn bộ effective configuration: hãy **lập provenance table, kiểm checkpoints shell → child argv/env → app parser, dùng sentinel values và negative tests, kiểm source trust và bảo vệ secrets**. Script đáng tin là script có **contract cấu hình rõ, scope được kiểm soát, precedence xác minh được và hành vi nhất quán trên những launcher đã cam kết hỗ trợ**.