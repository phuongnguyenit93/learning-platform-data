# Khôi phục cấu hình phiên sau khi hoàn tất công việc

## 1. Một lệnh chạy được nhưng phiên shell sau đó lại “hỏng”

Bạn đang làm việc trên một terminal có sẵn Python, Git và một bộ công cụ build. Để thử một phiên bản SDK, bạn tạm thời đưa thư mục công cụ lên đầu <code>PATH</code>, đổi biến <code>APP_MODE</code>, chuyển thư mục làm việc và bật một số tùy chọn của shell:

~~~bash
export APP_MODE=debug
export PATH="$HOME/tools/experimental/bin:$PATH"
cd project-example
~~~

Công việc kết thúc, nhưng các lệnh gõ tiếp vẫn dùng phiên bản công cụ thử nghiệm; một script khác tình cờ nhận <code>APP_MODE=debug</code>; thư mục hiện tại không còn là nơi ban đầu. Nếu cùng phiên terminal tiếp tục thực hiện các tác vụ khác, **cấu hình tạm có thể trở thành tác dụng phụ lâu dài**.

Ở PowerShell, bạn có thể gặp vấn đề tương tự với <code>$env:PATH</code>, <code>$env:APP_MODE</code>, <code>Set-Location</code>, <code>$ErrorActionPreference</code>. Trong batch của CMD, một dòng <code>set PATH=...</code> cũng có thể ảnh hưởng các lệnh sau nếu không dùng <code>setlocal/endlocal</code> phù hợp.

Câu hỏi trọng tâm của bài học là:

> Sau khi chạy xong một tác vụ, làm thế nào để **phiên gọi tác vụ trở về cấu hình như trước** — hoặc ít nhất bảo đảm thay đổi tạm không vượt khỏi phạm vi đã định?

Bài **“Khôi phục cấu hình phiên sau khi hoàn tất công việc”** thuộc chương **Môi trường công cụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng đến làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành script, tiến trình, PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Vì vậy bài không chỉ bàn về nút “deactivate” của một công cụ: nó giải thích **ranh giới phiên, đối tượng trạng thái, cách cô lập thay đổi, cơ chế cleanup và các lỗi khôi phục thường gặp**.

**Mục tiêu học tập:**

1. Xác định những thành phần cấu hình bị tác vụ thay đổi: biến môi trường, <code>PATH</code>, cwd, alias/function, shell options, <code>umask</code>, trạng thái ứng dụng.
2. Phân biệt thay đổi **chỉ trong child process** với thay đổi **shell hiện tại** hoặc **cấu hình bền vững**.
3. Dùng **subshell hoặc process riêng** để cô lập thay đổi ngay từ đầu khi có thể.
4. Hiểu tại sao <code>source</code>/<code>.</code> và các lệnh kích hoạt môi trường có thể thay chính phiên đang dùng.
5. Lưu và khôi phục đúng **biến có tồn tại hay không**, không chỉ nội dung string.
6. Sử dụng <code>trap</code>, <code>try/finally</code>, <code>setlocal/endlocal</code> đúng mục tiêu mà không che mã lỗi chính.
7. Tránh khôi phục sai khi có tiến trình song song, shell khác, config file và những thay đổi nằm ngoài process.
8. Thiết kế thí nghiệm an toàn, chẩn đoán khác biệt phiên, và kiểm tra cả thành công lẫn lỗi.

**Phạm vi:** ví dụ Bash giả định Bash trên Unix/Linux/WSL phù hợp; ví dụ PowerShell phân biệt PowerShell 7+ và Windows PowerShell 5.1 khi có khác biệt; CMD ví dụ chạy ở Windows. Không có yêu cầu thay đổi PATH bền vững, sửa profile, registry hay cấu hình hệ thống thực tế.

## 2. “Phiên” là gì? Không chỉ có một loại trạng thái

Trong ngữ cảnh dòng lệnh, **phiên làm việc** có thể bao gồm shell process, session state và nhiều process con. Nhưng hệ điều hành, shell và công cụ không lưu mọi thứ trong cùng một nơi.

| Phạm vi trạng thái | Ví dụ | Vòng đời và cách kiểm soát |
| --- | --- | --- |
| Biến shell hiện tại | Bash <code>name=value</code>; PowerShell <code>$name</code> | Theo shell/session/scope tương ứng |
| Environment của process | <code>PATH</code>, <code>LANG</code>, <code>VIRTUAL_ENV</code> | Process/child inheritance; không tự đồng bộ ngược |
| Vị trí làm việc (cwd) | <code>cd</code>, <code>Set-Location</code> | Thuộc về process/runspace context theo runtime |
| Shell flags/options | <code>set -u</code>, <code>shopt</code> | Tác động logic shell tiếp theo |
| Alias và function | <code>alias ll=...</code>, PowerShell <code>Set-Alias</code> | Shell session state; không tự là environment |
| Shell traps/handlers | Bash <code>trap ... EXIT</code> | Gắn với shell context, có thể bị ghi đè |
| File permissions default | <code>umask</code> | Process mask ảnh hưởng file mới |
| Config file bền vững | shell profile, project config, registry User/Machine | Không tự rollback khi child thoát |
| Background jobs/daemons | tool server, build worker | Có thể còn sống sau terminal/command |
| External resource | temp directory, lock, port, deployment | Cần cleanup/transaction riêng |

Một tác vụ có thể làm thay đổi **nhiều hàng cùng lúc**. Chẳng hạn kích hoạt một công cụ có thể thêm PATH, đặt biến môi trường và định nghĩa function <code>deactivate</code>; sau đó chạy một chương trình có thể tạo file trong <code>HOME</code> hoặc background process.

**Chỉ khôi phục PATH không có nghĩa cả phiên đã trở lại nguyên vẹn.**

### 2.1. Mô hình bốn lớp

~~~mermaid
flowchart TD
    A["Cấu hình bền vững: profile, registry, file"] --> B["Shell/process đang chạy: environment + cwd"]
    B --> C["Scope/script/activation của công cụ"]
    C --> D["Child process hoặc job"]
    D --> E["File, service, process và tài nguyên bên ngoài"]
    C -.->|"Có thể làm đổi"| B
    C -.->|"Nếu ghi config"| A
    D -.->|"Nếu tạo tài nguyên"| E
~~~

Một phép cleanup **ở lớp C** có thể chưa phục hồi **lớp A hoặc E**. Ngược lại, thay config file ở lớp A có thể không làm thay đổi ngay environment của shell lớp B đang chạy.

### 2.2. Định nghĩa “khôi phục thành công” trước khi chạy

Không nên đặt mục tiêu mơ hồ “trả shell về bình thường”. Hãy liệt kê **những thuộc tính do tác vụ sở hữu và được phép thay**, cùng trạng thái cần đạt sau khi hoàn tất.

Ví dụ một bước build có hợp đồng:

- Chạy với <code>PATH</code> có thêm một thư mục toolchain đã xác minh.
- Biến <code>APP_MODE</code> mang giá trị <code>test</code> chỉ trong bước build.
- Thư mục làm việc là thư mục project trong quá trình chạy.
- Sau khi xong, shell gọi vẫn có PATH/APP_MODE/cwd ban đầu.
- Mã thoát build được giữ và chuyển cho caller.
- Thư mục tạm do bước build tạo được xóa nếu an toàn, kể cả khi build lỗi.

Viết hợp đồng như vậy giúp kiểm chứng được, và tránh việc **tác vụ này tự ý dọn state thuộc người dùng hoặc tác vụ khác**.

## 3. Cách tốt nhất thường là không sửa phiên cha

Thay vì thay environment của shell hiện tại rồi cố hoàn tác mọi thứ, hãy chạy phần cần cấu hình riêng trong một **child process, subshell hoặc scope được cô lập**.

### 3.1. Một biến chỉ dành cho một command trong Bash

~~~bash
# Lệnh /usr/bin/env chỉ nhận giá trị thử nghiệm trong child.
LESSON_MODE=test /usr/bin/env | grep '^LESSON_MODE='

# Lệnh dưới đây kiểm tra shell caller, không đổi môi trường bền vững.
printf 'Caller LESSON_MODE: %s\n' "${LESSON_MODE-unset}"
~~~

Phép gán trước một **external command** thường chỉ được export vào environment của command đó, không làm biến có giá trị <code>test</code> lâu dài ở shell caller.

**Giới hạn:** shell builtins/special builtins, function và các ngữ cảnh POSIX/Bash có quy tắc phức tạp hơn; không xem cú pháp assignment-prefix là một cơ chế sandbox bảo mật cho mọi lệnh. Với external executable, đây là một mẫu thông dụng và dễ hiểu.

### 3.2. Subshell cách ly nhóm lệnh trong Bash

~~~bash
printf 'Caller before: %s\n' "$PWD"

(
    export LESSON_MODE=test
    export PATH="$HOME/tools/demo/bin:$PATH"
    cd /tmp || exit 1

    printf 'Subshell cwd: %s\n' "$PWD"
    printf 'Subshell mode: %s\n' "$LESSON_MODE"
)

printf 'Caller after: %s\n' "$PWD"
printf 'Caller mode: %s\n' "${LESSON_MODE-unset}"
~~~

Cặp ngoặc tròn <code>( ... )</code> chạy danh sách lệnh trong **subshell environment**. Biến, cwd và phần lớn thay đổi shell state của subshell không được copy ngược về shell caller.

- Cặp ngoặc nhọn <code>{ ...; }</code> **không tạo subshell** trong Bash khi dùng để nhóm lệnh thông thường.
- Subshell không phải **bảo mật sandbox**: nó vẫn có thể xóa/ghi file, gọi network hoặc tạo process nếu có quyền.
- Các file hoặc service đã bị sửa ở bên ngoài **không được tự rollback** chỉ vì subshell kết thúc.

### 3.3. Process boundary không đảo ngược file changes

~~~bash
(
    export LESSON_MODE=test
    # Một command chạy ở đây vẫn có thể ghi file ra filesystem.
)
~~~

Việc process con có environment riêng **không** tạo filesystem transaction. Khi tác vụ có side effects, cần thiết kế temp paths, backup, atomic file replacement và cleanup riêng.

## 4. Nên snapshot những gì trước khi cần khôi phục?

**Snapshot** là ghi nhận một giá trị ban đầu trước khi thực hiện thay đổi. Nhưng không phải mọi state đều nên/được phép dump thành log hoặc file.

| Thuộc tính | Cần lưu gì nếu tác vụ sẽ thay? | Khôi phục bằng gì? |
| --- | --- | --- |
| Biến môi trường | **Có tồn tại không?** và giá trị ban đầu | Gán lại hoặc unset/remove |
| PATH | Chuỗi ban đầu, cùng phạm vi process | Gán nguyên chuỗi đã lưu |
| Cwd | Đường dẫn ban đầu | <code>cd</code>/<code>Set-Location</code>/<code>popd</code> |
| Bash shell options | Những flags/options sẽ thay | <code>set</code>/<code>shopt</code> hoặc scope con |
| Umask | Mask ban đầu | <code>umask</code> |
| Shell alias/function | Có tồn tại không và định nghĩa gốc | Ưu tiên không ghi đè; restore có kiểm soát nếu bắt buộc |
| Traps | Handlers đã tồn tại trước đó | Tránh ghi đè hoặc lập kế hoạch restore |
| File tạm | Path và ownership của resource **do tác vụ tạo** | Cleanup an toàn/kiểm tra path |
| Config bền vững | Version/backup và người sở hữu | Quy trình rollback chứ không chỉ unset env |
| Background process | PID/handle riêng cùng quyền sở hữu | Stop/wait đúng process, không kill nhầm |

### 4.1. Không dump toàn bộ env làm snapshot tiện lợi

Một lệnh như <code>env</code>, <code>printenv</code> hoặc <code>Get-ChildItem Env:</code> có thể chứa tokens, proxy credentials và thông tin nội bộ. Không in toàn bộ environment ra CI logs hoặc file tạm có quyền truy cập rộng.

Nếu chỉ cần khôi phục một biến, **chỉ lưu đúng biến đó trong bộ nhớ** và không log giá trị nhạy cảm.

### 4.2. “Unset” và “empty” không phải luôn cùng trạng thái

Trong Bash:

~~~bash
unset LESSON_VALUE
export LESSON_VALUE=''
~~~

Hai trạng thái này khác nhau: một biến **không tồn tại**, biến kia tồn tại với **chuỗi rỗng**. Chỉ lưu giá trị <code>''</code> là chưa đủ để phân biệt trạng thái gốc.

Trong PowerShell và Windows environment còn có khác biệt hành vi rỗng/null theo version. Vì vậy cần xác định **đúng runtime, trạng thái tồn tại và cơ chế khôi phục** trước khi coi snapshot hoàn chỉnh.

## 5. Bash: dùng subshell để tránh phải hoàn tác PATH/cwd

Đây là mẫu thường nên chọn cho một bước kiểm tra ngắn khi không cần thay state của shell caller:

~~~bash
#!/usr/bin/env bash

run_check() (
    # Dấu (...) sau function tạo subshell cho toàn bộ function body.
    local tool_dir="/opt/example-toolchain/bin"
    export PATH="$tool_dir:$PATH"
    export LESSON_BUILD_MODE=check

    cd "/tmp" || return 2

    # Chỉ minh họa lệnh kiểm tra không làm thay đổi dữ liệu production.
    printf 'Inside cwd=%s\n' "$PWD"
    printf 'Mode=%s\n' "$LESSON_BUILD_MODE"
    command -v sh >/dev/null
)

if run_check; then
    printf 'Check completed\n'
else
    printf 'Check returned failure\n' >&2
fi

# PATH/cwd/LESSON_BUILD_MODE trong shell gọi không bị function làm đổi.
~~~

**Lưu ý:** <code>tool_dir</code> trong ví dụ chỉ là đường dẫn minh họa. Script không kiểm tra thư mục đó tồn tại hoặc tin cậy; khi chạy build thật, phải xác minh ownership/permissions và tool version trước khi thêm nó vào PATH.

- Dùng <code>function-name() ( ... )</code> là cú pháp Bash phù hợp để thực thi body trong subshell.
- Những thay đổi environment, cwd và shell options ở body không được copy ngược về caller.
- Khi function tạo file, process khác hoặc service, các tài nguyên đó vẫn cần cleanup.
- Mã thoát của bước check phải được đưa về caller một cách có chủ đích.

### 5.1. Một lỗi cần tránh: mở ngoặc nhọn thay ngoặc tròn

~~~bash
run_check_in_caller() {
    export LESSON_BUILD_MODE=check
    cd /tmp || return 2
}
~~~

Function dùng <code>{ ...; }</code> thường chạy trong **shell hiện tại** khi được gọi trực tiếp. Nếu bạn gọi rồi tiếp tục dùng terminal, cwd và biến có thể đã đổi. Nếu muốn tác vụ không ảnh hưởng caller, hãy dùng subshell hoặc tự snapshot/restore với kiểm soát lỗi.

### 5.2. Pipe và command substitution cũng có scope riêng

~~~bash
result=$(command -v sh)
~~~

Command substitution chạy ở môi trường subprocess/subshell theo quy tắc Bash; nó thu stdout về biến của shell caller. Nhưng nó có thể loại các newline cuối output, nên không phải giao thức bảo toàn mọi byte.

Các chặng pipeline cũng thường chạy trong các process/subshell contexts; Bash có ngoại lệ tùy <code>lastpipe</code> và job control. Không dùng sự khác nhau của pipeline để thiết kế khôi phục state mơ hồ; tạo subshell rõ ràng là dễ kiểm tra hơn.

## 6. Bash: source, dot-sourcing và vì sao “activate” có thể sửa phiên đang dùng

Không phải mọi script đều chạy trong một process mới. Khi Bash nhận:

~~~bash
./setup.sh
~~~

nó có thể chạy một script executable trong **process/interpreter con** (với điều kiện đường dẫn, shebang và quyền phù hợp). Những phép gán environment trong process con không tự thay biến của shell gọi.

Nhưng:

~~~bash
source ./setup.sh

# Hoặc cú pháp tương đương trong Bash:
. ./setup.sh
~~~

lại chạy nội dung trong **shell hiện tại**. Những lệnh <code>export</code>, <code>cd</code>, alias/function hoặc thay shell options có thể ảnh hưởng trực tiếp phiên terminal sau khi script kết thúc.

### 6.1. Một thí nghiệm không cần cài công cụ

Tưởng tượng một script nhỏ có hai lệnh:

~~~bash
export LESSON_TOOL_MODE=active
export PATH="/opt/example/bin:$PATH"
~~~

- Chạy script ở process con: các thay đổi môi trường thông thường chỉ có trong process con và các child của nó.
- <code>source</code> script: hai lệnh sửa **chính Bash hiện tại**.
- Chạy source trong một subshell: các thay đổi nằm trong subshell, không lan về caller.

~~~bash
(
    source ./setup.sh
    # Dùng các cấu hình được setup tại đây.
)
# Bash caller không bị setup.sh sửa trực tiếp.
~~~

**Không source file không tin cậy.** Sourcing thực thi code trong chính shell của bạn, không chỉ “đọc cấu hình”, và có thể thay traps, aliases, cwd, shell options hoặc chạy lệnh bên ngoài.

### 6.2. Vì sao một lệnh deactivate thường là function?

Khi một môi trường được kích hoạt bằng source, để hoàn tác PATH và các biến trong **chính shell caller**, công cụ thường cần cung cấp một **function hoặc script được source**. Một executable child process bình thường không thể gán lại environment của parent sau khi nó thoát.

Ví dụ Python virtual environment phổ biến:

~~~bash
# Chỉ thực hiện nếu venv đã được tạo tại đường dẫn tin cậy:
# source .venv/bin/activate
# python --version
# deactivate
~~~

Mẫu <code>deactivate</code> thường khôi phục một số biến do activation sửa. Nhưng nó không cam kết hoàn tác tất cả những thay đổi bạn hoặc một chương trình khác đã thực hiện trong thời gian môi trường được kích hoạt.

### 6.3. Vì sao “activate xong chạy tool” có thể không cần thiết?

Đối với một số môi trường, có thể gọi executable cụ thể trực tiếp mà không source toàn bộ activation:

~~~bash
# Thí dụ, nếu venv đã tồn tại và bạn biết path của nó:
# .venv/bin/python -m pip --version
# .venv/bin/python your_script.py
~~~

Ưu điểm: tránh chỉnh PATH/cwd/aliases của shell caller. Tuy nhiên không phải công cụ nào cũng độc lập với activation; có các toolchains cần nhiều biến, runtime hooks và config. Đọc hợp đồng của công cụ để quyết định.

## 7. Bash: tự lưu/khôi phục đúng một biến, kể cả trạng thái unset

Khi **bắt buộc** thay biến trong shell hiện tại, việc khôi phục đúng yêu cầu lưu hai thông tin:

1. Biến có tồn tại trước khi thay hay không?
2. Nếu có, giá trị gốc là gì?

Ví dụ cho một biến thử nghiệm, chỉ nên chạy trong shell riêng:

~~~bash
# Lưu cờ tồn tại và nội dung gốc, không in ra log.
if [[ -v LESSON_CONFIG ]]; then
    lesson_config_was_set=1
    lesson_config_old=$LESSON_CONFIG
else
    lesson_config_was_set=0
fi

export LESSON_CONFIG='temporary'

# ... thực hiện tác vụ cần LESSON_CONFIG ...

if (( lesson_config_was_set )); then
    export LESSON_CONFIG="$lesson_config_old"
else
    unset LESSON_CONFIG
fi

unset lesson_config_was_set lesson_config_old
~~~

Cú pháp <code>[[ -v NAME ]]</code> yêu cầu phiên bản Bash hỗ trợ; không phải POSIX <code>sh</code> portable. Pattern này lưu **giá trị và tồn tại**; với shell variables còn có flags/attributes (ví dụ export/read-only) nên nó chưa phải bộ snapshot tất cả attributes.

### 7.1. Vì sao chỉ làm old=$VAR là chưa đủ?

~~~bash
original=$LESSON_CONFIG
export LESSON_CONFIG='temporary'
export LESSON_CONFIG="$original"
~~~

Nếu ban đầu <code>LESSON_CONFIG</code> **unset**, code tạo một biến mới có giá trị rỗng hoặc được lấy từ expansion ban đầu; như vậy trạng thái cuối khác lúc đầu.

Với một biến cấu hình mà ứng dụng phân biệt **unset** và **empty**, đây là lỗi có thể làm thay đổi hành vi. Trong PowerShell cũng có khác biệt version khi xử lý environment variables rỗng.

### 7.2. Bash có thêm attributes khác value

Bash variables có thể được đánh dấu <code>export</code>, <code>readonly</code>, integer... Nếu một biến tồn tại nhưng không export trước đó, dùng <code>export VAR=...</code> rồi khôi phục bằng <code>export VAR=old</code> có thể khiến nó **vẫn exported**, dù giá trị đã trở về gốc.

Vì vậy:

- Nếu chỉ cần tạm cấu hình **một external command**, hãy dùng cú pháp <code>VAR=value command</code>.
- Nếu cần nhiều lệnh với một environment riêng, dùng **subshell**.
- Nếu phải sửa current shell, cần xác định rõ cả **variable attributes** liên quan và phạm vi được phép thao tác; không khẳng định khôi phục giá trị luôn tương đương khôi phục toàn bộ shell state.

### 7.3. Tránh dùng eval để khôi phục biến bất kỳ

Một cách nguy hiểm là in các biến thành chuỗi command rồi dùng <code>eval</code> để khôi phục. Nếu đầu vào chứa dấu quote, command substitution hoặc shell syntax, nó có thể trở thành code ngoài ý muốn. Không sử dụng <code>eval "$snapshot"</code> cho dữ liệu chưa tin cậy.

Hãy sử dụng các giá trị gốc trong variables an toàn, API riêng của shell/công cụ, hoặc **cô lập bằng subshell ngay từ đầu**.

## 8. Bash: khôi phục PATH đúng thay vì “xóa một đoạn chuỗi”

Một lỗi phổ biến:

~~~bash
export PATH="/some/tool/bin:$PATH"

# Sau công việc:
# PATH bị "sửa ngược" bằng cách replace hoặc xóa chuỗi gần giống.
~~~

Việc cố loại <code>/some/tool/bin:</code> bằng string replacement có thể sai khi:

- PATH ban đầu **đã có** cùng một entry.
- Đường dẫn có symlink, duplicate entries hoặc dấu phân cách khác.
- Một tool khác cũng chỉnh PATH giữa các bước.
- Người dùng sửa PATH có chủ ý trong khi môi trường đang active.
- PATH ở Linux và Windows có separator khác; shell syntax khác.

### 8.1. Khi chỉ cần phục hồi một PATH do mình thay trong Bash

~~~bash
original_path=$PATH

export PATH="/opt/example-toolchain/bin:$PATH"

# ... work ...

export PATH="$original_path"
unset original_path
~~~

Đoạn trên chỉ phù hợp khi bạn **sở hữu thay đổi PATH trong đoạn đó**, không có logic song song sửa PATH và trạng thái PATH ban đầu chắc chắn hợp lệ. Nó không khôi phục những shell flags, alias hay config khác.

Trên Bash, PATH có thể được dùng để chọn executable cho **lệnh khôi phục**. Đừng đặt toàn bộ PATH thành thư mục không tồn tại rồi gọi các tiện ích không thể tìm thấy; dùng builtins và đường dẫn rõ khi có thể.

### 8.2. Giữ nguyên thứ tự, entry trống và các chi tiết quan trọng

PATH trên Unix dùng dấu hai chấm để phân tách. Một entry rỗng trong PATH có thể khiến shell tìm **thư mục hiện tại** trong một số ngữ cảnh, thường gây rủi ro. Khôi phục theo “danh sách thư mục đã tách rồi nối” có thể làm thay đổi entry rỗng, duplicate và thứ tự tìm kiếm.

Nếu mục tiêu thực sự là **khôi phục**, hãy gán lại **nguyên chuỗi đã snapshot**, không normalize ngẫu hứng. Nhưng nếu PATH ban đầu không an toàn, đừng lấy việc khôi phục PATH làm bằng chứng an toàn; đó là một bài toán policy riêng.

### 8.3. Command hash table có thể khiến lookup nhìn không đổi ngay

Bash có cơ chế **hash cache** cho vị trí executable trong một số trường hợp. Thay PATH thường ảnh hưởng cách Bash xử lý cache, nhưng khi debug command resolution cần kiểm tra:

~~~bash
type -a python
command -v python
hash
~~~

Nếu dùng <code>hash -r</code> để xóa cache, lưu ý đây cũng là một **thay đổi trạng thái shell**, không chỉ của biến PATH. Thực hiện khi có lý do và đúng ngữ cảnh; nếu dùng subshell, cache của caller không cần bị động đến.

## 9. Bash: cwd và directory stack cũng cần hoàn tác

Khác với PATH, current working directory là một **thuộc tính của process**, không đơn giản là một chuỗi biến môi trường.

~~~bash
starting_dir=$PWD
cd /tmp || exit 1

# ... work ...

cd -- "$starting_dir" || {
    printf 'Cannot restore original directory\n' >&2
    exit 1
}
unset starting_dir
~~~

Phép <code>cd</code> cuối có thể thất bại nếu thư mục ban đầu đã bị xóa, unmount hoặc mất quyền. Không được tuyên bố đã khôi phục cwd nếu <code>cd</code> trả nonzero.

### 9.1. Ưu tiên pushd/popd khi phù hợp với shell

Trong Bash:

~~~bash
pushd /tmp >/dev/null || exit 1

# ... work ...

if ! popd >/dev/null; then
    printf 'Failed to restore directory stack\n' >&2
    exit 1
fi
~~~

<code>pushd/popd</code> quản lý directory stack, nhưng bản thân stack là **shell state**; nếu có lệnh khác thay stack trong khi công việc diễn ra, <code>popd</code> có thể đưa bạn đến vị trí không dự kiến.

### 9.2. Vì sao không chỉ gán PWD=old?

~~~bash
# KHONG thay the cd:
# PWD=/original/path
~~~

Trong Bash, <code>PWD</code> phản ánh current directory theo shell, nhưng việc tự gán string vào <code>PWD</code> **không tương đương** syscall thay cwd của OS. Muốn đổi thư mục đang làm việc, dùng <code>cd</code> hoặc API tương đương.

### 9.3. Subshell không thể cứu đường dẫn đã bị xóa

~~~bash
(
    cd /tmp || exit 1
    # Do work in subshell.
)
~~~

Caller giữ cwd của mình, nhưng nếu subshell xóa chính thư mục caller đang dùng (hoặc unmount filesystem), tình trạng ở filesystem vẫn thay đổi. Process isolation chỉ ngăn việc **thay cwd trong process con lan về parent**, không đảo ngược tác vụ phá hủy tài nguyên bên ngoài.

## 10. Bash: shell options, umask, traps và aliases

Khôi phục environment variables chỉ là một phần. Các trạng thái khác có thể ảnh hưởng trực tiếp những lệnh shell chạy sau:

| Trạng thái | Lệnh thay đổi | Lưu ý khôi phục |
| --- | --- | --- |
| <code>errexit</code> / <code>nounset</code> / <code>pipefail</code> | <code>set -e</code>, <code>set -u</code>, <code>set -o pipefail</code> | Có thể thay đường đi xử lý lỗi |
| Bash shell options | <code>shopt -s nullglob</code> | Có thể đổi glob expansion |
| <code>IFS</code> | <code>IFS=...</code> | Có thể làm word splitting khác |
| Umask | <code>umask 077</code> | Ảnh hưởng quyền mặc định file mới |
| Traps | <code>trap ... EXIT</code> | Ghi đè handler trước có thể phá cleanup khác |
| Aliases/functions | <code>alias</code>, <code>my_func()</code> | Có thể làm command lookup đổi |
| Positional parameters | <code>set -- ...</code> | Thay <code>$1</code>, <code>$2</code> ở scope gọi |
| Directory stack | <code>pushd</code>, <code>popd</code> | Cần đúng thứ tự thao tác |

### 10.1. Umask là ví dụ dễ bị bỏ sót

~~~bash
original_umask=$(umask)
umask 077

# ... tạo những file tạm chỉ owner được phép truy cập ...

umask "$original_umask"
unset original_umask
~~~

Trên nhiều shell Linux, <code>umask</code> trả representation có thể đưa lại cho <code>umask</code>; cần kiểm tra shell đích. Trong subshell, việc đổi umask không làm thay process cha và thường đơn giản hơn tự restore.

**Cảnh giác:** umask chỉ ảnh hưởng quyền mặc định **khi tạo file**, không tự đổi quyền những file đã tồn tại hoặc xóa file được tạo trong thời gian đó.

### 10.2. Chạy source một script bật set -e có thể đổi toàn bộ phiên

~~~bash
# Một script được source có thể chứa:
# set -e
# set -u
# shopt -s nullglob
~~~

Sau khi source, những lệnh khác trong terminal có thể nhận xử lý lỗi và glob khác trước. Bởi vậy không nên nghĩ “deactivate” của tool luôn khôi phục những thay đổi phát sinh từ **một script source khác** mà nó không sở hữu.

Nếu cần đổi những options này cho một loạt lệnh, **đặt chúng trong subshell riêng**. Khi buộc phải source trong current shell, phải xác định trạng thái option gốc và restore đúng những option đã thay, không dùng thủ thuật bật/tắt hàng loạt có thể phá shell configuration có chủ ý.

### 10.3. Trap là phần của shell state, không phải một resource độc lập

~~~bash
trap 'printf "cleanup A\n"' EXIT
trap 'printf "cleanup B\n"' EXIT
~~~

Trong một shell thông thường, lệnh thứ hai **thay handler EXIT trước**, không tự cộng dồn hai handler theo nghĩa “hai cleanup callbacks”. Nếu một công cụ activation đã đặt trap rồi một script khác ghi đè nó, cleanup ban đầu có thể không được thực hiện.

Để tránh xung đột trap của interactive shell, thường nên đặt cleanup trong **script process hoặc subshell mà bạn sở hữu**, thay vì đặt trap global trên phiên người dùng.
## 11. Bash: cleanup khi thành công, thất bại và nhận tín hiệu

Trong một script **process riêng**, <code>trap</code> giúp chạy cleanup khi shell đi đến một số sự kiện. Nhưng traps không phải “hoàn tác mọi thứ” hay bảo đảm chạy trước mọi kiểu kết thúc.

### 11.1. EXIT trap là cơ chế thường dùng trong script

~~~bash
#!/usr/bin/env bash

temporary_dir=$(mktemp -d) || exit 1

cleanup() {
    local original_status=$?

    # Ghi nhận status trước bất kỳ thao tác cleanup nào.
    # Chỉ dọn những file mà script này đã tạo.
    if [[ -f $temporary_dir/result.txt ]]; then
        rm -f -- "$temporary_dir/result.txt" ||
            printf 'Warning: cannot remove result file\n' >&2
    fi

    rmdir -- "$temporary_dir" 2>/dev/null ||
        printf 'Warning: temp directory still exists\n' >&2

    # Nếu script không gọi exit ở đây, Bash EXIT trap thông thường
    # vẫn mang trạng thái ban đầu theo quy tắc của shell.
    return 0
}

trap cleanup EXIT

printf 'example result\n' > "$temporary_dir/result.txt"
printf 'Work finished\n'
~~~

**Điểm quan trọng:**

- <code>mktemp -d</code> tạo đường dẫn tạm riêng; không dùng một tên cố định có thể trùng.
- <code>cleanup</code> chỉ dọn file nó **biết chắc là do mình tạo**, không dùng <code>rm -rf</code> trên một đường dẫn suy ra từ input chưa kiểm soát.
- <code>original_status=$?</code> phải đứng trước các lệnh cleanup nếu muốn lưu nguyên status của công việc.
- <code>EXIT</code> trap thường chạy khi shell kết thúc qua đường thực thi bình thường; không thể bảo đảm chạy khi bị <code>SIGKILL</code>, mất điện hoặc process bị cưỡng chế loại bỏ.
- Nếu cleanup bị lỗi, chính sách cần quyết định chỉ cảnh báo hay coi đó là lỗi mới; không che lỗi nghiệp vụ âm thầm.

Trong script production, có thể cần thêm logic để bảo vệ trạng thái exit thật nếu cleanup gọi <code>exit</code> hoặc các helpers thay status. Không nên dựa vào việc mọi handler đều tự “giữ nguyên mã lỗi”.

### 11.2. Bảo vệ status bằng một wrapper có kết quả rõ

Một cách đơn giản hơn dùng trap để phục hồi **state trong caller** là tạo một function chạy trong subshell, gọi task rồi lưu mã lỗi ngay:

~~~bash
run_isolated() (
    export LESSON_MODE=build
    cd /tmp || return 2

    /usr/bin/true
    task_rc=$?

    # Cleanup trong subshell, không sửa shell caller.
    # Khôi phục status cuối là trách nhiệm của wrapper.
    return "$task_rc"
)

if run_isolated; then
    printf 'Task succeeded\n'
else
    rc=$?
    printf 'Task failed: %s\n' "$rc" >&2
fi
~~~

Khi wrapper cần trap hoặc signal handling, phải định nghĩa cách xử lý exit status/signal theo API của công cụ. Không tự động biến mọi lỗi cleanup thành thành công bằng <code>|| true</code> trừ khi đó là chính sách được ghi rõ.

### 11.3. RETURN trap không phải lựa chọn mặc định để sửa current shell

Bash có các cơ chế trap với <code>RETURN</code>, <code>ERR</code>, <code>DEBUG</code> và tính năng kế thừa handler theo shell options. Nhưng đây là những chi tiết dễ xung đột khi function/source lồng nhau; handler có thể ảnh hưởng lời gọi khác hoặc bị ghi đè.

Để giới hạn tác dụng phụ, **subshell + cleanup của script process riêng** thường dễ kiểm thử hơn việc cài một RETURN trap vào terminal tương tác của người dùng.

### 11.4. Signal handling không khôi phục được tất cả trạng thái

Có thể xử lý <code>INT</code>/<code>TERM</code> theo chính sách để dừng child và cleanup tài nguyên. Nhưng:

- SIGKILL không thể bị bắt hoặc hoãn để cleanup.
- Process đã tách khỏi job hoặc daemon có thể vẫn sống.
- File đã ghi và dịch vụ đã thay đổi không tự rollback.
- Một trap có thể không chạy ở đúng thời điểm bạn tưởng khi shell đang chờ process con.

Đừng hứa “try/finally/trap luôn chạy” cho mọi đường kết thúc. Với tài nguyên quan trọng, cần cơ chế timeout, ownership, lease và kiểm tra tồn đọng độc lập.

## 12. Bash: một workflow khép kín có cô lập và cleanup

Giả sử một công cụ build chỉ cần <code>LESSON_BUILD_MODE</code>, thêm một thư mục toolchain tạm lên PATH, chạy trong thư mục project, và tạo một file tạm. Ta có thể gom nó vào **subshell**, để dù job kết thúc thành công hay thất bại, shell caller vẫn không bị đổi PATH/cwd.

~~~bash
#!/usr/bin/env bash

run_build_example() (
    # Dùng một subshell, không tác động PATH/cwd của shell caller.
    local temp_dir
    temp_dir=$(mktemp -d) || return 2

    cleanup() {
        # Script chỉ tạo output này, nên có thể dọn cụ thể.
        if [[ -f $temp_dir/status.txt ]]; then
            rm -f -- "$temp_dir/status.txt" ||
                printf 'Could not remove status.txt\n' >&2
        fi
        rmdir -- "$temp_dir" 2>/dev/null ||
            printf 'Temporary directory remains\n' >&2
    }

    trap cleanup EXIT
    umask 077

    export LESSON_BUILD_MODE=check
    export PATH="/usr/bin:/bin:$PATH"

    cd "$temp_dir" || return 2

    # Thay bằng lệnh kiểm tra do tổ chức kiểm soát nếu cần.
    printf 'PASS\n' > status.txt
    grep -qx 'PASS' status.txt
)

run_build_example
rc=$?

if (( rc == 0 )); then
    printf 'Demo check passed\n'
else
    printf 'Demo check failed: %s\n' "$rc" >&2
fi

exit "$rc"
~~~

Trong mẫu trên, có các điểm cần nhớ:

1. <code>run_build_example</code> dùng body <code>( ... )</code>, nên thay đổi PATH, cwd và umask nằm trong subshell.
2. Temp directory được tạo bởi <code>mktemp -d</code>. Nếu temp path có file không do script quản lý hoặc bị thay bởi process khác, <code>rmdir</code> sẽ không xóa thư mục còn dữ liệu — một thất bại cleanup cần điều tra, không nên dùng recursive delete mù quáng.
3. <code>trap cleanup EXIT</code> thuộc subshell đang chạy function; nó không thiết lập EXIT trap trong shell caller.
4. Lệnh <code>grep</code> trả status cho function. Với Bash, exit status của function body là status của lệnh cuối cùng hoặc return có chủ đích, nếu không bị thay bởi lệnh khác.
5. Caller chụp <code>rc</code> ngay và trả nó ra ngoài để CI quan sát.
6. Lệnh dùng tool từ PATH vẫn cần xác minh phiên bản/source nếu đây là workflow thực; ví dụ là môi trường học tập.

**Lưu ý an toàn:** ví dụ giả định <code>mktemp</code>, <code>rm</code>, <code>rmdir</code> và <code>grep</code> có sẵn theo POSIX-like environment. Với CI đa nền tảng, pin runtime và kiểm tra khả năng tương thích thay vì copy nguyên script lên Windows CMD.

## 13. PowerShell: biến trong scope khác environment Process

PowerShell có **biến thông thường** và **environment variables** với cơ chế khác nhau.

~~~powershell
$LessonCounter = 1
$env:LESSON_MODE = 'one'
~~~

- <code>$LessonCounter</code> là PowerShell variable trong session state/scope hiện tại.
- <code>$env:LESSON_MODE</code> truy cập environment của **PowerShell process**.
- Khi function PowerShell trả về, những local variables của function thông thường hết scope; nhưng việc function sửa <code>$env:LESSON_MODE</code> **không tự rollback** khi function kết thúc.

### 13.1. Một function có thể làm biến môi trường đổi sau khi return

~~~powershell
function Enable-LessonMode {
    $env:LESSON_MODE = 'active'
}

Enable-LessonMode
Write-Output $env:LESSON_MODE
Remove-Item Env:LESSON_MODE -ErrorAction SilentlyContinue
~~~

Kết quả thường là <code>active</code> trước lúc xóa. **Function scope không phải environment isolation**.

### 13.2. Scope của PowerShell có thể giúp quản lý biến thường

~~~powershell
$LessonState = 'caller'

& {
    $LessonState = 'child'
    Write-Output "Inside: $LessonState"
}

Write-Output "After: $LessonState"
~~~

Dạng gọi script block bằng <code>&</code> tạo scope con thông thường, nên phép gán biến thường bên trong có thể **shadow** biến của caller. Tuy nhiên, nếu object có reference được truyền vào scope con, thay property có thể vẫn ảnh hưởng object ban đầu; scope không tự deep-copy objects.

### 13.3. Dot-source script PowerShell có thể sửa caller

~~~powershell
# Chỉ minh họa: dot-source chạy code trong scope hiện tại.
# . ./setup.ps1
~~~

Trong PowerShell, dot-sourcing cũng khiến code được thực thi trong current scope theo quy tắc tương ứng. Không dot-source file chưa tin cậy chỉ để “nạp PATH”, vì nó có thể đặt function, alias, preference variables hoặc chạy code tùy ý.

### 13.4. Chạy pwsh process riêng để cô lập environment

~~~powershell
# Chỉ chạy nếu máy có pwsh executable:
pwsh -NoProfile -Command '$env:LESSON_MODE = "child"; $env:LESSON_MODE'
~~~

Một process PowerShell mới có environment riêng, thường kế thừa từ parent tại thời điểm khởi chạy nhưng những phép gán trong child không quay ngược về parent.

Nếu máy chỉ có Windows PowerShell 5.1, executable thường là <code>powershell.exe</code>. <code>-NoProfile</code> giúp tránh profile PowerShell tự thay cấu hình, nhưng không xóa tất cả environment được kế thừa từ launcher.

## 14. PowerShell: try/finally để khôi phục environment Process

Nếu một PowerShell script **đang chạy trong process hiện tại** phải tạm đổi environment, hãy lưu trạng thái gốc rồi phục hồi bằng <code>finally</code>.

### 14.1. Giữ cả thông tin tồn tại và giá trị

~~~powershell
$name = 'LESSON_TEMP_MODE'

$before = [Environment]::GetEnvironmentVariables('Process')
$hadOriginal = $before.Contains($name)
$previousValue = if ($hadOriginal) { [string]$before[$name] } else { $null }

try {
    [Environment]::SetEnvironmentVariable($name, 'temporary', 'Process')

    Write-Output "Inside has value: $([Environment]::GetEnvironmentVariable($name, 'Process'))"

    # ... work that requires the temporary environment ...
}
finally {
    if ($hadOriginal) {
        [Environment]::SetEnvironmentVariable($name, $previousValue, 'Process')
    }
    else {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
}
~~~

Vì <code>finally</code> được dùng để thực hiện logic cleanup khi khối try kết thúc theo đường thực thi được hỗ trợ, nó cũng chạy khi một terminating error được ném ra và PowerShell tiếp tục unwind thông thường.

**Giới hạn:** <code>finally</code> không bảo đảm chạy khi OS cưỡng chế kill process, mất điện hoặc runtime gặp lỗi nghiêm trọng khiến nó không thể thực thi cleanup. Và trong một process có nhiều threads/runspaces, biến môi trường là **shared process state**, nên tác vụ khác vẫn có thể quan sát giá trị tạm giữa <code>try</code> và <code>finally</code>.

### 14.2. Unset và empty có thể khác theo PowerShell version

Trên PowerShell/OS khác nhau, việc gán chuỗi rỗng cho environment variable có thể được xử lý khác nhau: có runtime giữ biến với giá trị <code>''</code>, có runtime coi như xóa. Nếu một ứng dụng cần phân biệt chính xác **không tồn tại** và **tồn tại nhưng rỗng**, cần kiểm thử hành vi của phiên bản đích và API đang dùng.

Mẫu trên ưu tiên ghi nhận existence qua process environment dictionary. Nhưng không được khẳng định **mọi** tổ hợp PowerShell/.NET đều phục hồi empty-vs-unset 100% khi target API không biểu diễn riêng hai trạng thái.

### 14.3. Thay đổi PATH cũng là environment của process

~~~powershell
$originalPath = $env:PATH

try {
    $trustedToolDir = 'C:\Tools\Verified'

    if (-not (Test-Path -LiteralPath $trustedToolDir -PathType Container)) {
        throw "Tool directory not found: $trustedToolDir"
    }

    $env:PATH = "$trustedToolDir;$originalPath"

    # Thực thi executable có đường dẫn/version đã được kiểm chứng.
}
finally {
    $env:PATH = $originalPath
}
~~~

Đây là ví dụ dành cho **Windows**, dùng dấu chấm phẩy làm separator PATH. Unix thường dùng dấu hai chấm; không copy chuỗi ghép PATH của Windows sang PowerShell trên Linux.

<code>Test-Path</code> chỉ xác minh thư mục tồn tại, **không chứng minh thư mục/file đáng tin**. Với công cụ quan trọng, cần ownership/permissions và provenance theo quy trình của bạn.

### 14.4. Không đổi User/Machine environment chỉ để chạy một task

~~~powershell
# Không thực hiện như cách setup tạm:
# [Environment]::SetEnvironmentVariable('PATH', $something, 'User')
# [Environment]::SetEnvironmentVariable('PATH', $something, 'Machine')
~~~

Trên Windows, target <code>User</code>/<code>Machine</code> tương ứng cấu hình environment **bền vững**, không phải chỉ process hiện tại. Việc thay chúng có thể ảnh hưởng nhiều ứng dụng được khởi chạy về sau và không tự đồng bộ mọi process đã chạy.

Để cấu hình cho một task, ưu tiên target <code>Process</code>, command args hoặc **process riêng với environment riêng** thay vì thay User/Machine settings.
## 15. PowerShell: location, preferences, alias/module và trạng thái session

Trong PowerShell, một environment variable <code>$env:PATH</code> không phải toàn bộ cấu hình phiên. Những state sau cũng có thể đổi:

| State | Ví dụ thao tác | Cách giới hạn hoặc khôi phục |
| --- | --- | --- |
| PowerShell location | <code>Set-Location</code> | <code>Push-Location</code>/<code>Pop-Location</code> hoặc snapshot |
| Preferences | <code>$ErrorActionPreference</code>, <code>$VerbosePreference</code> | Scope con hoặc lưu giá trị/khôi phục |
| Alias | <code>Set-Alias</code> | Không ghi đè tên đã có; kiểm tra definition |
| Function | <code>function Name { ... }</code> | Tạo trong scope thích hợp, không ghi đè global |
| Imported modules | <code>Import-Module</code> | Phân biệt session module state với process env |
| PS drives | <code>New-PSDrive</code> | Cleanup drive do tác vụ tạo |
| Current output formatting | <code>Format-Table</code>, stream settings | Không coi output display là dữ liệu source |
| Background jobs | <code>Start-Job</code>, <code>Start-ThreadJob</code> | Wait/receive/remove/stop đúng job |

### 15.1. Dùng Push-Location/Pop-Location trong try/finally

~~~powershell
$locationPushed = $false

try {
    Push-Location -LiteralPath ([IO.Path]::GetTempPath()) -ErrorAction Stop
    $locationPushed = $true

    Write-Output "Inside: $(Get-Location)"

    # ... work requiring this location ...
}
finally {
    if ($locationPushed) {
        Pop-Location
    }
}
~~~

Chỉ <code>Pop-Location</code> nếu <code>Push-Location</code> đã thành công. Nếu một command khác can thiệp directory stack trong khi tác vụ chạy, <code>Pop-Location</code> có thể không đưa về nơi mong muốn; trong đó cần quản lý stack ownership rõ ràng.

PowerShell có providers (filesystem, registry, biến...), nên <code>Set-Location</code> không nhất thiết luôn chỉ đại diện cwd filesystem giống cách <code>cd</code> của native application hiểu. Khi cần working directory cho native executable, kiểm chứng path thực trong process đích.

### 15.2. Preferences không phải environment

~~~powershell
$ErrorActionPreference = 'Stop'
$VerbosePreference = 'Continue'
~~~

Các biến này ảnh hưởng hành vi PowerShell theo scope/session. Native executable thường **không đọc chúng** như environment variables, nhưng wrapper gọi native executable có thể chịu tác động của PowerShell error handling.

Nếu một function chỉ cần tùy chọn riêng, đặt preference ở scope của function/script block hoặc dùng tham số như <code>-ErrorAction Stop</code> khi phù hợp. Đừng tùy ý thay <code>$global:ErrorActionPreference</code> rồi bỏ nguyên trạng.

### 15.3. Module import không luôn rollback bằng Remove-Module

Một module có thể chạy initialization code, tạo process, chỉnh environment, đăng ký events hoặc thay trạng thái ngoài session. <code>Remove-Module</code> gỡ module khỏi session state, nhưng **không tự hoàn tác mọi side effect**.

Với một toolchain phức tạp, tốt hơn chạy trong một PowerShell process riêng rồi để process kết thúc, đồng thời cleanup tài nguyên bên ngoài mà công cụ tạo. Khi muốn sửa một session interactive đã có nhiều module, ghi nhận chính xác phạm vi trước khi thử remove.

### 15.4. Không nhầm PowerShell scope với process isolation

~~~powershell
& {
    $LocalCounter = 3
    $env:LESSON_MODE = 'from-scriptblock'
}

Write-Output $env:LESSON_MODE
Remove-Item Env:LESSON_MODE -ErrorAction SilentlyContinue
~~~

Script block được gọi trong scope con có thể giữ biến <code>$LocalCounter</code> cục bộ, nhưng thay <code>$env:LESSON_MODE</code> vẫn ảnh hưởng **environment của PowerShell process**.

Muốn cách ly cả environment, sử dụng process riêng hoặc launcher có explicit environment contract thay vì chỉ mở child PowerShell scope.

## 16. PowerShell jobs, runspaces và rủi ro thao tác song song

### 16.1. Start-Job thường tạo process riêng

~~~powershell
$env:LESSON_JOB_INPUT = 'caller-value'

$job = Start-Job -ScriptBlock {
    [pscustomobject]@{
        WorkerPid = $PID
        Value = $env:LESSON_JOB_INPUT
    }
}

Wait-Job $job | Out-Null
Receive-Job $job
Remove-Job $job
Remove-Item Env:LESSON_JOB_INPUT -ErrorAction SilentlyContinue
~~~

<code>Start-Job</code> thường chạy out-of-process. Environment có thể được kế thừa khi worker khởi chạy, nhưng các thay đổi trong worker không tự cập nhật environment của parent. PowerShell variables/functions của caller cũng không tự xuất hiện ở worker như một child scope.

Khi cần gửi dữ liệu, dùng <code>-ArgumentList</code> hoặc <code>$using:</code> trong ngữ cảnh được hỗ trợ. Khi nhận kết quả, kiểm tra job state, lỗi và output; <code>Remove-Job</code> chỉ dọn job record, không phải rollback mọi file/process mà worker tạo.

### 16.2. ThreadJob thường nằm trong cùng process

<code>Start-ThreadJob</code> và một số cơ chế runspaces/parallel sử dụng **runspaces khác trong cùng OS process**. Chúng có session state riêng, nhưng environment Process thông thường là **shared across the process**.

Nếu Thread A đặt <code>$env:MODE=A</code>, Thread B đặt <code>$env:MODE=B</code> rồi Thread A khôi phục <code>MODE=original</code>, Thread B có thể đọc một trong những trạng thái không mong muốn.

Không dùng mẫu sau như “thread-local environment”:

~~~powershell
# Không an toàn nếu chạy đồng thời trên cùng process:
# $old = $env:MODE
# try { $env:MODE = 'A'; Invoke-Work }
# finally { $env:MODE = $old }
~~~

<code>try/finally</code> không cung cấp isolation giữa threads; nó chỉ diễn đạt một đường khôi phục của **một** luồng thực thi.

### 16.3. Chọn giải pháp cho concurrency

Nếu các worker cần **cấu hình khác nhau**:

- Truyền tham số hoặc configuration objects bất biến khi API cho phép.
- Chạy **process riêng** với environment riêng cho mỗi worker.
- Tránh dùng một biến environment Process làm kênh trao đổi mutable giữa các runspaces.
- Nếu dùng tài nguyên shared, có locking/ownership rõ và không đổi process-wide config trong lúc worker khác sử dụng.

Lưu ý một process con được tạo từ parent trong lúc parent tạm đổi environment cũng có thể nhận giá trị tạm, dù bản thân task chính không cố ý truyền nó. Vì vậy **process-level temp environment changes có race với process creation**.

### 16.4. -NoProfile không đồng nghĩa -NoEnvironment

~~~powershell
# Chỉ khi pwsh có sẵn:
pwsh -NoProfile -Command '$PSVersionTable.PSVersion'
~~~

<code>-NoProfile</code> bỏ qua profile scripts theo quy tắc của PowerShell startup, nhưng process vẫn có thể kế thừa environment từ launcher. Muốn có môi trường hoàn toàn chọn lọc, cần launcher/configure environment riêng và kiểm tra theo version/platform.

## 17. CMD batch: setlocal/endlocal giải quyết phần lớn biến tạm

Trên Windows CMD, công cụ nền tảng để giới hạn thay đổi environment trong batch là **<code>setlocal</code> và <code>endlocal</code>**.

~~~bat
@echo off
set "LESSON_MODE=outer"

setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_MODE=inner"
set "PATH=C:\Tools\Demo;%PATH%"

echo Inside=%LESSON_MODE%
endlocal

echo Outside=%LESSON_MODE%
~~~

Trong file batch khi chạy ở CMD process hiện tại, trạng thái môi trường được lưu bởi <code>setlocal</code> và khôi phục khi <code>endlocal</code>. Kết quả cho biến minh họa thường là <code>Inside=inner</code>, <code>Outside=outer</code>.

**Lưu ý:** việc gán <code>PATH=C:\Tools\Demo;%PATH%</code> chỉ là minh họa; không chứng minh đường dẫn này tồn tại hay an toàn. Không dùng một thư mục người khác có thể ghi như một PATH ưu tiên khi chạy công cụ có quyền cao.

### 17.1. setlocal/endlocal không tự phục hồi current directory

Một nhầm lẫn phổ biến:

~~~bat
@echo off
setlocal
cd /d "%TEMP%"
endlocal

rem Khong duoc tu suy cwd da ve vi tri cu.
~~~

<code>setlocal/endlocal</code> xử lý **environment và command processor state** phù hợp, nhưng **không phải cơ chế tự động push/pop current working directory**. Nếu bạn cần khôi phục cwd sau <code>cd</code>, dùng <code>pushd</code>/<code>popd</code> hoặc cơ chế lưu cwd rõ.

### 17.2. CMD pushd/popd theo cặp

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

pushd "%TEMP%" || (
    echo Cannot enter temporary directory 1>&2
    endlocal
    exit /b 2
)

rem Do work here.

popd
endlocal
~~~

<code>pushd</code> ghi vị trí hiện tại lên directory stack, <code>popd</code> trả lại vị trí trước nếu thành công và stack không bị sửa ngoài dự kiến. Khi command extensions bật, <code>pushd</code> có thể tạo một drive mapping tạm cho UNC path trên Windows; <code>popd</code> sẽ dọn mapping được tạo tương ứng theo quy tắc CMD.

Khi <code>pushd</code> hoặc <code>popd</code> thất bại, phải báo lỗi, không tuyên bố directory stack đã được phục hồi. Không giả định thư mục <code>%TEMP%</code> luôn tồn tại và ghi được nếu đang chạy dưới service account khác.

### 17.3. Delayed expansion cũng được setlocal quản lý

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "count=0"

for /L %%I in (1,1,3) do (
    set /a count+=1 >nul
    echo Round %%I: !count!
)

endlocal
~~~

Sau <code>endlocal</code>, các tùy chọn về delayed expansion được khôi phục theo cơ chế <code>setlocal</code> tương ứng. Điều này quan trọng vì một đoạn batch khác có dữ liệu chứa dấu <code>!</code> có thể bị diễn giải sai nếu delayed expansion bị bật ngoài dự kiến.

### 17.4. Các biến khi đã ra khỏi endlocal

Một môi trường con có thể tính ra kết quả mà caller cần. Pattern kiểu <code>endlocal & set "RESULT=%RESULT%"</code> đôi khi được dùng để đưa một giá trị **đơn giản, được kiểm soát** ra ngoài do percent expansion xảy ra trước <code>endlocal</code> trên cùng command line.

Không dùng mẹo này với text tùy ý chứa quotes, metacharacters, phần trăm hoặc ký tự control. Nó tạo thêm rủi ro parser và có thể trở thành command injection; nếu cần trao đổi structured data, dùng output file/pipe hoặc một runtime có API dữ liệu rõ.

## 18. CMD: bảo toàn mã lỗi trong khi khôi phục phiên

Một vấn đề thực tế: lệnh <code>setlocal</code>, <code>popd</code>, <code>echo</code> và các thao tác cleanup có thể làm biến đổi <code>ERRORLEVEL</code>. Nếu bạn chỉ trả status của lệnh cleanup cuối, CI không nhận được kết quả chính của task.

### 18.1. Batch mẫu với status có chủ đích

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

pushd "%TEMP%" || (
    echo Cannot enter work directory 1>&2
    endlocal
    exit /b 2
)

set "LESSON_MODE=temporary"

rem Lệnh mô phỏng một task thất bại với code 7:
cmd.exe /d /c exit /b 7

rem Chụp ngay trước popd/endlocal:
set "task_rc=%ERRORLEVEL%"

popd

rem Percent expansion trên cùng command line để giữ task_rc:
endlocal & exit /b %task_rc%
~~~

Mẫu này cố ý **trả exit status 7** từ task mô phỏng. <code>popd</code> phục hồi cwd, <code>endlocal</code> phục hồi environment trong batch. <code>task_rc</code> được thay thành số trước khi <code>endlocal</code> xóa biến local, do đó giá trị còn truyền được cho <code>exit /b</code> sau đó.

Đây là mẫu dành cho **giá trị status số do script kiểm soát**, không phải công thức để chuyển bất kỳ dữ liệu chưa tin cậy nào qua <code>endlocal & ...</code>.

### 18.2. Tránh capture ERRORLEVEL quá sớm khi ở trong block

~~~bat
@echo off
setlocal EnableDelayedExpansion

(
    cmd.exe /d /c exit /b 7
    set "task_rc=!ERRORLEVEL!"
    echo Task exit code: !task_rc!
)

endlocal
~~~

Trong một compound command <code>( ... )</code>, <code>%ERRORLEVEL%</code> có thể đã được percent-expanded **trước lúc command lỗi chạy**. Nếu cần status mới trong cùng block, delayed expansion <code>!ERRORLEVEL!</code> có thể phù hợp hơn khi đã bật. Không đặt biến môi trường tên <code>ERRORLEVEL</code> tùy ý để lưu status nghiệp vụ, vì nó có ý nghĩa đặc biệt với CMD.

### 18.3. endlocal không hủy các file được tạo

Một batch có thể tạo file, sửa registry hoặc khởi chạy process. <code>endlocal</code> khôi phục environment trong command processor; nó **không hoàn tác** file changes, process con đang chạy hoặc Windows User/Machine environment đã được ghi bền vững. Những tài nguyên đó cần phương pháp cleanup và quản trị riêng.

## 19. Tool environments: activation, deactivation và giới hạn của chúng

Nhiều môi trường công cụ được “kích hoạt” bằng cách thay PATH và thêm một số biến trong shell hiện tại. Nhưng mỗi công cụ có hợp đồng riêng; không phải một lệnh deactivate duy nhất cho mọi hệ.

| Nhóm công cụ | Thay đổi thường gặp | Cách kết thúc cần tìm hiểu |
| --- | --- | --- |
| Python <code>venv</code> | PATH, <code>VIRTUAL_ENV</code>, prompt/function activate | <code>deactivate</code> trong shell đã activate |
| Conda | PATH, <code>CONDA_*</code>, shell hooks | <code>conda deactivate</code>, tuân theo stack behavior |
| <code>direnv</code> | Các biến được xuất theo thư mục/project | Hook tự đổi khi rời thư mục, theo policy/trust |
| Node version managers | PATH, version shell state, hooks | Có thể có lệnh use/default, còn state tùy manager |
| Java/SDK managers | PATH, <code>JAVA_HOME</code>, shell functions | Có lệnh chọn SDK/restore theo manager |
| Compiler toolchains | PATH, INCLUDE/LIB và các biến liên quan | Chạy trong shell riêng hoặc script undo chính thức |
| Cloud/container CLI | Environment endpoints/contexts/credentials | Có thể cần restore cả profile/config context |
| Interactive tool shells | Alias, prompt, cwd, functions | Thoát shell chuyên dụng thường là isolation rõ |

### 19.1. Python venv: deactivate chỉ dành cho shell đã activate

~~~bash
# Chỉ khi venv trong thư mục tin cậy đã được tạo:
# source .venv/bin/activate
# python -c 'import sys; print(sys.executable)'
# deactivate
~~~

Activation thường sửa PATH và đặt <code>VIRTUAL_ENV</code>, có thể sửa prompt và cung cấp function <code>deactivate</code>. Nhưng các thay đổi khác bạn làm trong lúc venv active **không được đảm bảo tự hoàn tác**.

Nếu chỉ cần chạy Python của venv, đôi khi gọi <code>.venv/bin/python</code> trực tiếp giúp tránh activation vào shell hiện tại.

### 19.2. Conda: phải hiểu stacking

Một session có thể activate nhiều environments theo cơ chế Conda, và <code>conda deactivate</code> có thể trở lại environment trước hoặc base tùy stack/config. Đừng giả định một lần deactivate luôn đưa về trạng thái **trước mọi activation**.

Nếu dự án sử dụng Conda, xác định rõ số cấp activation, script hook được nạp và PATH/env sau mỗi bước; không xóa các biến <code>CONDA_*</code> bằng tay như một biện pháp “dọn sạch” chung.

### 19.3. direnv: đổi thư mục và hook thuộc session

<code>direnv</code> thường dựa vào hook trong shell và một file cấu hình theo thư mục được phép để áp môi trường khi đi vào/rời khỏi project. Hoạt động phụ thuộc shell integration, trạng thái allow và phiên tương ứng.

Một script <code>cd</code> trong subshell có thể không làm hook của **shell caller** chạy như bạn tưởng. Không khẳng định rời thư mục luôn tự undo mọi side effect của code trong <code>.envrc</code>; những tác dụng lên file/process bên ngoài phải xử lý riêng.

### 19.4. Version managers và auto-switching hooks

Một số manager có hook tự chọn version theo thư mục hoặc shell startup. Khi bạn tắt/bỏ hook, hoặc dùng shell mới với profile khác, cách chọn tool có thể thay đổi ngay cả khi PATH không nhìn thấy khác nhiều.

Cách giảm phụ thuộc session là pin runtime version trong build config/lockfile và thử ở fresh shell theo chính sách project. Không tự sửa profile toàn máy chỉ vì một version manager đã bị chọn nhầm trong terminal hiện tại.
## 20. Cấu hình bền vững không tự rollback khi phiên kết thúc

Có một khác biệt rất lớn giữa **thay environment Process tạm thời** và **ghi cấu hình bền vững**.

| Thay đổi | Phạm vi điển hình | Có tự được phục hồi khi process thoát? |
| --- | --- | --- |
| Bash <code>export PATH=...</code> trong subshell | Subshell và child | Parent không bị sửa |
| PowerShell <code>$env:PATH=...</code> trong child pwsh | Child process và descendants | Parent không bị sửa |
| CMD <code>set PATH=...</code> trong <code>setlocal</code> | Environment local của batch | Có thể restore bởi <code>endlocal</code> |
| Thay shell profile <code>~/.bashrc</code> | File cấu hình user | **Không** |
| Chỉnh Windows User/Machine environment | Cấu hình bền vững của OS | **Không** |
| <code>git config --global ...</code> | Config file user | **Không** |
| <code>npm config set ...</code> ở phạm vi persistent | Config của npm | **Không** |
| <code>pip config set ...</code> ở phạm vi file config | Config của pip | **Không** |
| Tạo shortcut/symlink hoặc cài package | Filesystem | **Không** |
| Tạo service/container | Tài nguyên ngoài shell | **Không** |

### 20.1. Khi buộc phải thay file config, cần cơ chế khác

Giả sử một task thay một dòng trong cấu hình tool. Lưu giá trị environment của shell ban đầu **không thể hoàn tác file config đã ghi**.

Một quy trình an toàn thường gồm:

1. Xác định chính xác file, owner, quyền và phiên bản config sẽ sửa.
2. Đọc và validate cấu hình hiện tại bằng API chính thức của công cụ.
3. Có bản sao/transaction hoặc phương pháp rollback được công cụ hỗ trợ.
4. Ghi thay đổi ở phạm vi nhỏ nhất.
5. Kiểm thử application behavior.
6. Khôi phục/commit theo policy, không ghi đè thay đổi của tác vụ khác.
7. Báo lỗi nếu rollback thất bại, thay vì in “done” mơ hồ.

Đây là **quy trình quản lý thay đổi file**, không phải thủ thuật đặt lại biến môi trường.

### 20.2. Windows User/Machine PATH khác Process PATH

Trong PowerShell trên Windows, các API <code>GetEnvironmentVariable</code> / <code>SetEnvironmentVariable</code> với target <code>User</code> hoặc <code>Machine</code> có thể tác động tới cấu hình bền vững. Nhưng process đã mở không tự nhận thay đổi ngay, và việc đổi Registry/config không giống <code>$env:PATH</code> ở process hiện tại.

Do đó nếu mục tiêu chỉ là một bước build, **không chỉnh User/Machine PATH**. Dùng environment riêng trong launcher hoặc process-scoped setup.

### 20.3. Git và tool config không phải environment variables

Một cấu hình <code>git config --global</code> viết vào file config người dùng theo quy tắc của Git, không phải biến environment có thể khôi phục bằng <code>unset</code>. Những command config tương tự của package managers cũng có thể dùng system/user/project config với thứ tự ưu tiên.

Không tự tin rằng công cụ “deactivate” sẽ đảo ngược mọi lệnh config đã chạy trong thời gian active environment.

## 21. Tiến trình con, IDE, terminal và job chưa kết thúc

Ngay cả khi bạn đã phục hồi environment trong terminal, một **process con đã được khởi chạy từ trước** có thể vẫn giữ cấu hình tạm.

### 21.1. Parent sửa env sau khi child chạy không tự cập nhật child

~~~text
T0 Caller PATH=original
T1 Caller tạm PATH=tool-A
T2 Caller tạo long-running child B; B nhận PATH=tool-A
T3 Caller khôi phục PATH=original
T4 Child B vẫn có thể giữ PATH=tool-A
~~~

Environment thường được truyền cho child **khi khởi chạy**; sau đó là các process environments riêng. Đừng suy rằng khôi phục PATH của shell caller sẽ đồng bộ ngay mọi daemon/IDE/job đã mở.

### 21.2. Shell terminal khác tab thường là process khác

Hai tabs trong terminal có thể dùng hai shell processes độc lập. Nếu bạn activate một tool trong tab A, tab B thường không tự đổi PATH chỉ vì hai tab thuộc một cửa sổ ứng dụng.

Ngược lại, một IDE hoặc launcher có thể khởi động terminal tích hợp với environment của IDE process. Khi cấu hình bền vững của OS đổi, terminal mới tạo từ **launcher chưa refresh** vẫn có thể nhận environment cũ.

Vì vậy cần kiểm tra **process chain** và thời điểm spawn thay vì đoán dựa trên giao diện tab/cửa sổ.

### 21.3. Background jobs và service cần vòng đời riêng

Một công cụ có thể start:

- Compiler daemon hoặc language server.
- Local development web server.
- Database proxy hoặc cloud tunnel.
- Background job đọc từ một queue.
- Container hoặc child process chưa được wait.

Kết thúc shell activation không có nghĩa các process đó đã dừng. Hãy lưu **PID/handle hoặc resource ID do task tạo**, dùng API lifecycle chính thức và kiểm tra process ownership trước khi stop. Không dùng <code>kill -9</code> hoặc <code>Stop-Process -Name</code> chung chung để “dọn sạch” nếu có thể ảnh hưởng process của người khác.

### 21.4. Session shell và shell process riêng của automation

Một CI runner thường nên khởi chạy từng step trong process có environment định nghĩa rõ. Nếu tất cả steps dùng **một** shell sống lâu, một bước activate tool có thể gây tác dụng phụ cho bước sau.

Tốt hơn:

- Mỗi task có own process/environment khi có thể.
- Dùng absolute executable path hoặc tool version pin.
- Chuyển dữ liệu qua outputs/arguments/files có hợp đồng rõ.
- Cleanup resource của từng step theo ownership và timeout.
- Test cả một chuỗi tasks liên tiếp để phát hiện state leakage.

## 22. Bảo mật khi khôi phục phiên

Một quy trình cleanup sai có thể gây rò secrets, PATH hijacking hoặc xóa nhầm dữ liệu.

### 22.1. Không log giá trị gốc của secret

~~~bash
# Không khuyến nghị:
# env > debug-environment.txt
# set -x
# export API_TOKEN=...
~~~

- <code>env</code> có thể chứa credentials.
- <code>set -x</code> có thể in values đã mở rộng và arguments.
- Dump biến/aliases/traps toàn bộ ra một artifact có thể tiết lộ đường dẫn nội bộ hoặc secrets.
- Xóa secret variable khỏi environment **không bảo đảm** xóa mọi bản sao đã xuất hiện trong memory, log, command-line arguments hoặc child processes.

Khi cần điều tra, in **tên biến được phép** và trạng thái “set/unset” thay vì value nhạy cảm. Sử dụng secret store của môi trường automation khi cần credentials.

### 22.2. PATH phục hồi không đồng nghĩa PATH an toàn

Nếu PATH ban đầu đã chứa thư mục người dùng khác có thể ghi, việc gán lại PATH ban đầu giúp đúng trạng thái phiên nhưng không phải một bước **hardening**. Ngược lại, một tool installer tự thêm thư mục tùy ý lên đầu PATH có thể làm executable trùng tên được ưu tiên.

Khi gọi công cụ quan trọng:

- Kiểm tra executable được chọn qua <code>command -v</code>, <code>Get-Command</code> hoặc API phù hợp.
- Dùng absolute path và verify provenance/version khi có thể.
- Không đặt thư mục writable không tin cậy trước những thư mục hệ thống trong privileged toolchain.
- Chỉ thay PATH cho phạm vi nhỏ nhất, không sửa cấu hình toàn máy để chạy một task.

### 22.3. Cleanup phải biết resource ownership

Tránh mẫu:

~~~bash
# Rất nguy hiểm nếu biến temp_dir rỗng/sai hoặc chứa path của người khác:
# rm -rf "$temp_dir"
~~~

Không có một câu lệnh recursive delete nào tự nhận biết resource thuộc tác vụ nào. Nếu script dùng temp dir:

1. Tạo bằng API đáng tin như <code>mktemp -d</code>.
2. Không dùng một parent directory như <code>/tmp</code> làm đường dẫn đích để xóa cả cây.
3. Ghi nhận path trả về và file đã tạo.
4. Chỉ xóa đúng resource do task sở hữu, có xác minh path/permissions.
5. Nếu gặp file ngoài dự kiến, nên fail/warn và để lại để điều tra thay vì xóa bừa.

Trên Windows cũng áp dụng nguyên tắc này với <code>Remove-Item -Recurse</code>: cần resolve path, kiểm soát roots và tránh wildcard không được kiểm chứng.

### 22.4. Khôi phục có thể xung đột với thay đổi có chủ đích từ người khác

Nếu hai tasks trong **cùng process** thay biến environment hoặc một global config, Task A lưu giá trị cũ, Task B đổi sang giá trị mới rồi A “restore” có thể **ghi đè thay đổi hợp lệ của B**.

Snapshot/restore không phải transaction có locking và conflict detection. Cần quy định ownership, serialization hoặc process isolation để tránh trạng thái “khôi phục” nhưng lại làm mất cập nhật khác.

### 22.5. Không tin một file activation chưa được review

Một script được <code>source</code> có quyền gọi command và thay shell state của bạn. Nên đọc/đánh giá nguồn và dùng cơ chế kích hoạt chính thức của toolchain. Không <code>source</code> một URL hay file do người dùng chưa tin cậy cung cấp chỉ để “setup environment”.

## 23. Bảng chẩn đoán: sau khi hoàn tất công việc, điều gì chưa được khôi phục?

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/giải pháp |
| --- | --- | --- |
| Lệnh kế tiếp chọn Python khác | PATH hoặc hash/activation chưa được phục hồi | Xem command lookup và PATH scope |
| Biến APP_MODE vẫn còn | Script được <code>source</code> hoặc không cleanup | Xem state biến, chọn subshell |
| Biến bị đổi từ unset sang empty | Chỉ lưu value, không lưu existence | Snapshot cả tồn tại và giá trị |
| Biến Bash hết giá trị nhưng vẫn export | Chỉ restore value, quên variable attributes | Dùng subshell hoặc lưu thuộc tính |
| <code>deactivate</code> không tồn tại | Chưa activate trong shell này hoặc tool khác | Kiểm tra cơ chế của tool |
| Conda deactivate về môi trường khác | Có activation stack | Kiểm tra stack và số cấp |
| Rời directory nhưng env chưa đổi | Hook direnv chưa chạy hoặc shell khác | Kiểm tra shell integration |
| <code>cd</code> sau task không trở lại | Không snapshot cwd, chỉ restore PATH | Subshell hoặc Push/Pop/stack |
| PowerShell function kết thúc nhưng $env còn đổi | Function scope không cô lập environment Process | try/finally hoặc child process |
| PowerShell <code>Pop-Location</code> đi sai chỗ | Directory stack bị command khác sửa | Quản lý stack hoặc snapshot rõ |
| ThreadJob đọc biến environment của worker khác | Environment cùng process | Tránh process env mutable, tách process |
| CMD <code>endlocal</code> xong cwd vẫn ở temp | endlocal không tự restore cwd | Pushd/popd đúng cặp |
| Batch trả 0 dù task trước lỗi | Cleanup làm đổi ERRORLEVEL | Capture status và <code>exit /b</code> |
| <code>set -e</code> còn tác dụng trong Bash | Script được source và thay options | Dùng subshell; không chỉ unset env |
| <code>umask</code> còn là 077 | Thay umask trong shell caller | Dùng subshell hoặc lưu/restore |
| EXIT trap cleanup cũ không chạy | Trap mới ghi đè handler trước | Không cài trap global nếu không sở hữu |
| Temp directory vẫn tồn tại | Cleanup thất bại hoặc bị kill | Kiểm tra path/error, có cơ chế dọn tồn đọng |
| Service vẫn dùng cấu hình cũ | Process đã spawn trước khi parent restore/reload | Lifecycle/restart policy chính thức |
| Git config vẫn đổi | Ghi file config bền vững | Rollback config, không chỉ unset env |
| HOME đổi trong terminal mới | Shell profile hoặc launcher config | Xác định nguồn startup/OS |
| PATH nhìn đúng nhưng executable khác | Alias/function, symlink, hash/version manager | Kiểm tra resolution và provenance |
| Tool chỉ lỗi trong CI | Fresh runner không có profile/activation | Chỉ định toolchain + env tại job |
| Lệnh bị permission denied | Owner/ACL/umask/file state khác env | Xem identity và file permissions |
| Cleanup dừng job không đúng | PID/name không xác định ownership | Track handle/process riêng |
| Log chứa secret sau cleanup | Secret đã bị in trước đó | Giảm logging/rotation, xử lý sự cố |
| Tắt terminal vẫn có server đang chạy | Process tách khỏi session | Resource lifecycle riêng |
| Restore PATH gây mất thay đổi của worker khác | Hai tasks cùng sửa process env | Process isolation/lock/conflict policy |

### 23.1. Mười câu chẩn đoán theo thứ tự

1. Mình vừa sửa **process environment**, shell variables, cwd, tool config hay file cấu hình bền vững?
2. Lệnh setup được **source** hay chạy như process riêng?
3. Trạng thái cần khôi phục thuộc **shell caller**, child process hay runner service?
4. Có snapshot **trước thay đổi** không, gồm unset/empty và attributes quan trọng?
5. Có dùng subshell/child process để tránh thay caller ngay từ đầu không?
6. <code>deactivate</code>/<code>popd</code>/<code>endlocal</code>/<code>finally</code> có được gọi trên mọi đường kết thúc phù hợp không?
7. Có bước cleanup nào làm **mất exit status** của lệnh chính không?
8. Có file/process/service còn tồn tại và **do task sở hữu** cần dọn riêng không?
9. Có concurrency/process khác làm snapshot không còn hợp lệ khi restore không?
10. Đã kiểm tra cả **happy path và failure path** trong fresh shell/job mà không làm hỏng cấu hình thật chưa?

Đừng xem “phiên không báo lỗi” là bằng chứng cấu hình đã được khôi phục. Xác minh đúng những thuộc tính đã đưa vào hợp đồng trước khi chạy.
## 24. Thí nghiệm thực hành không cần quyền quản trị

Các bài thử dưới đây chỉ nên chạy trong **shell thử nghiệm riêng**. Không yêu cầu thay registry, profile, hệ thống quản lý package, PATH User/Machine hay service thực. Các tên <code>LESSON_*</code> dùng để tránh xung đột; nếu chúng đã tồn tại, hãy lưu/khôi phục hoặc sử dụng một phiên mới.

### 24.1. Thí nghiệm A — subshell cô lập biến và cwd trên Bash

~~~bash
printf 'Before dir: %s\n' "$PWD"
printf 'Before flag: %s\n' "${LESSON_FLAG-unset}"

(
    export LESSON_FLAG='inside'
    cd /tmp || exit 1

    printf 'Inside dir: %s\n' "$PWD"
    printf 'Inside flag: %s\n' "$LESSON_FLAG"
)

printf 'After dir: %s\n' "$PWD"
printf 'After flag: %s\n' "${LESSON_FLAG-unset}"
~~~

**Kỳ vọng:** cwd và flag bên ngoài không thay vì nhóm <code>( ... )</code> chạy trong subshell. Không có file nào được ghi trong ví dụ.

### 24.2. Thí nghiệm B — brace group không cách ly Bash state

~~~bash
# Chỉ thực hiện trong một shell thử nghiệm riêng.
LESSON_FLAG='before'
{
    LESSON_FLAG='inside'
    printf 'Inside: %s\n' "$LESSON_FLAG"
}
printf 'After: %s\n' "$LESSON_FLAG"
unset LESSON_FLAG
~~~

**Kỳ vọng:** sau block <code>{ ...; }</code> biến vẫn là <code>inside</code>; dấu ngoặc nhọn chỉ nhóm lệnh trong shell hiện tại. So với thí nghiệm A để thấy lý do không thay <code>( ... )</code> bằng <code>{ ...; }</code> khi muốn cô lập.

### 24.3. Thí nghiệm C — phân biệt unset với empty

~~~bash
unset LESSON_FLAG
if [[ -v LESSON_FLAG ]]; then
    printf 'Set\n'
else
    printf 'Unset\n'
fi

LESSON_FLAG=''
if [[ -v LESSON_FLAG ]]; then
    printf 'Set but empty\n'
fi

unset LESSON_FLAG
~~~

**Kỳ vọng:** hai trạng thái cho kết quả khác nhau. Khi khôi phục, nếu ban đầu là unset mà sau đó thành empty, việc chỉ so nội dung string có thể che lỗi.

### 24.4. Thí nghiệm D — PATH restore bằng subshell

~~~bash
before_path=$PATH

(
    export PATH="/opt/demo/bin:$PATH"
    printf 'Inside PATH prefix: %s\n' "${PATH%%:*}"
)

if [[ $PATH == "$before_path" ]]; then
    printf 'Caller PATH unchanged\n'
else
    printf 'Unexpected PATH change\n' >&2
fi

unset before_path
~~~

**Kỳ vọng:** PATH caller vẫn bằng snapshot. <code>/opt/demo/bin</code> chỉ là path minh họa; không chạy executable nào từ đó.

### 24.5. Thí nghiệm E — kiểm tra umask trong subshell

~~~bash
before_umask=$(umask)
(
    umask 077
    printf 'Inside umask: %s\n' "$(umask)"
)
printf 'Before: %s; After: %s\n' "$before_umask" "$(umask)"
unset before_umask
~~~

**Kỳ vọng:** <code>umask</code> của shell caller được giữ nguyên. Nếu muốn tạo file thực để quan sát mode, hãy dùng một thư mục tạm thuộc bạn và kiểm tra quyền bằng công cụ của OS, không làm trong thư mục chia sẻ không kiểm soát.

### 24.6. Thí nghiệm F — PowerShell process env được restore

~~~powershell
$name = 'LESSON_SESSION_FLAG'
$oldEnvironment = [Environment]::GetEnvironmentVariables('Process')
$had = $oldEnvironment.Contains($name)
$old = if ($had) { [string]$oldEnvironment[$name] } else { $null }

try {
    [Environment]::SetEnvironmentVariable($name, 'temporary', 'Process')
    Write-Output "Inside: $env:LESSON_SESSION_FLAG"
}
finally {
    if ($had) {
        [Environment]::SetEnvironmentVariable($name, $old, 'Process')
    }
    else {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
}

Write-Output "Restored exists: $([Environment]::GetEnvironmentVariables('Process').Contains($name))"
~~~

**Kỳ vọng:** biến quay về trạng thái tồn tại ban đầu theo API/runtime đang thử. Nếu phiên bản không giữ riêng empty-vs-unset, cần ghi rõ giới hạn và kiểm chứng theo OS/version mục tiêu.

### 24.7. Thí nghiệm G — PowerShell location stack

~~~powershell
$original = Get-Location
$pushed = $false

try {
    Push-Location -LiteralPath ([IO.Path]::GetTempPath()) -ErrorAction Stop
    $pushed = $true
    Write-Output "Inside: $(Get-Location)"
}
finally {
    if ($pushed) { Pop-Location }
}

Write-Output "Outside: $(Get-Location)"
~~~

**Kỳ vọng:** location trở về ban đầu nếu push/pop thành công và stack không bị thao tác thêm.

### 24.8. Thí nghiệm H — CMD setlocal và current directory

Trong **file batch thử nghiệm**:

~~~bat
@echo off
set "LESSON_FLAG=outer"

setlocal
set "LESSON_FLAG=inner"

pushd "%TEMP%" || (
    endlocal
    exit /b 2
)

echo Inside=%LESSON_FLAG%
popd
endlocal

echo Outside=%LESSON_FLAG%
~~~

**Kỳ vọng:** <code>Inside=inner</code>, <code>Outside=outer</code>; directory stack được khôi phục bằng <code>popd</code>, không phải chỉ bằng <code>endlocal</code>.

### 24.9. Thí nghiệm I — CMD exit status phải được capture

Trong **file batch thử nghiệm khác**:

~~~bat
@echo off
setlocal
cmd.exe /d /c exit /b 9
set "rc=%ERRORLEVEL%"
endlocal & exit /b %rc%
~~~

**Kỳ vọng:** script có thể trả code <code>9</code>. Khi chạy từ caller, xem status ngay sau lệnh theo cơ chế shell tương ứng. Không chèn thêm các command khác giữa lệnh giả lập và chỗ capture status.

### 24.10. Thí nghiệm J — lỗi cleanup không đồng nghĩa thất bại của task

**Câu hỏi:** nếu task chính trả code 7, rồi cleanup thất bại, job nên trả code nào?

**Đáp án định hướng:** không có quy tắc toàn cầu. Hợp đồng có thể ưu tiên **giữ mã lỗi nghiệp vụ 7 và báo cleanup riêng**, hoặc coi cleanup failure là lỗi nghiêm trọng nếu dữ liệu an toàn không được dọn. Điều bắt buộc là **ghi rõ chính sách, không vô tình trả code 0 chỉ vì câu echo cuối thành công**.

## 25. Hai mươi bài tập tự kiểm tra và đáp án

### Bài 1. Khi nào không cần thao tác restore PATH?

**Đáp án:** khi thay PATH chỉ trong child process/subshell rồi process đó kết thúc, shell caller thường chưa từng bị thay PATH. Vẫn cần cleanup file/service bên ngoài nếu task tạo chúng.

### Bài 2. Vì sao source activate khác chạy script bằng ./activate?

**Đáp án:** <code>source</code> chạy nội dung trong shell hiện tại, có thể sửa PATH/cwd/alias/functions của caller; chạy như executable thường dùng process con và không tự sửa environment parent.

### Bài 3. Bash { ...; } có tạo subshell không?

**Đáp án:** không đối với grouping thông thường. Nó chạy trong current shell context, khác nhóm <code>( ... )</code> tạo subshell environment.

### Bài 4. Có thể khôi phục đúng một biến chỉ từ string value không?

**Đáp án:** không luôn đúng, vì phải phân biệt unset và empty. Với Bash còn có variable attributes như export/readonly; nếu cần khôi phục **mọi** trạng thái phải xử lý thêm hoặc chọn process isolation.

### Bài 5. Vì sao không chỉ loại một substring khỏi PATH?

**Đáp án:** PATH có thể có entry trùng, thứ tự quan trọng, đường dẫn gần giống nhau, empty entries hoặc một task khác sửa cùng biến. Nếu sở hữu thay đổi, lưu và restore nguyên chuỗi ban đầu; tốt hơn nữa là tạo subshell.

### Bài 6. Gán PWD=... có tương đương cd không?

**Đáp án:** không. Current working directory là trạng thái process; phải dùng <code>cd</code>/<code>Set-Location</code> hoặc APIs tương đương, không chỉ sửa một string.

### Bài 7. setlocal/endlocal có phục hồi cwd CMD không?

**Đáp án:** không tự động. Dùng <code>pushd/popd</code> theo cặp hoặc lưu/đổi cwd có kiểm tra lỗi.

### Bài 8. Vì sao một Bash script được source có thể làm terminal đột nhiên thoát khi lỗi?

**Đáp án:** vì nó có thể bật <code>set -e</code>, đổi traps hoặc shell options trong current shell. Tránh source script không tin cậy; sử dụng subshell/child process cho tác vụ cô lập.

### Bài 9. Umask 077 được đặt trong subshell có ảnh hưởng parent không?

**Đáp án:** thường không. Nhưng file được tạo trong subshell vẫn có quyền đã xác định lúc tạo; khi subshell thoát, quyền file đó không tự đổi lại.

### Bài 10. EXIT trap có chắc luôn chạy khi process bị kill?

**Đáp án:** không. Với SIGKILL, mất điện hoặc crash nghiêm trọng, cleanup handler có thể không chạy. Tài nguyên quan trọng cần cơ chế phát hiện và dọn tồn đọng độc lập.

### Bài 11. Tại sao hai trap EXIT nối tiếp không tự tạo hai cleanup callbacks?

**Đáp án:** một trap definition mới thường thay definition trước cho cùng signal/condition trong shell context. Không ghi đè trap global của user nếu không có kế hoạch tích hợp/restore.

### Bài 12. PowerShell function kết thúc thì $env:MODE tự về giá trị cũ?

**Đáp án:** không. Environment Process là state dùng chung trong process, không tự rollback theo function scope. Dùng <code>try/finally</code> hoặc child process có environment riêng.

### Bài 13. Child pwsh -NoProfile có giữ toàn bộ môi trường mới độc lập không?

**Đáp án:** nó là process riêng, thường kế thừa environment ban đầu từ parent; <code>-NoProfile</code> chỉ ảnh hưởng profile startup, không ngăn mọi environment inheritance.

### Bài 14. PowerShell ThreadJob có dùng environment riêng như Start-Job không?

**Đáp án:** ThreadJob thường chạy runspace khác **trong cùng OS process**; environment Process có thể được chia sẻ. Start-Job thông thường out-of-process; cần phân biệt context khi thiết kế cleanup.

### Bài 15. PowerShell try/finally có ngăn race giữa runspaces?

**Đáp án:** không. Nó diễn đạt cách restore trên một luồng thực thi; nếu runspaces khác cùng sửa environment Process, vẫn có race và lost updates.

### Bài 16. Python venv deactivate có undo mọi package install?

**Đáp án:** không. Deactivate thường hoàn tác những biến/shell state do activation quản lý, không tự gỡ packages, xóa file hay undo global tool config changes.

### Bài 17. Conda deactivate một lần có luôn đưa về hệ thống ban đầu?

**Đáp án:** không nếu có activation stack hoặc behavior khác theo Conda config. Cần hiểu môi trường trước đó và số cấp activation.

### Bài 18. Việc thay Git config --global có bị hoàn tác khi kết thúc shell không?

**Đáp án:** không. Nó ghi cấu hình bền vững theo quy tắc Git. Cần công cụ config/rollback có kiểm soát, không chỉ unset environment variable.

### Bài 19. Một child long-running đã khởi chạy với PATH tạm có tự nhận PATH đã restore của parent?

**Đáp án:** thông thường không. Process đã khởi chạy có environment riêng; cần lifecycle/config/restart policy chính thức nếu muốn nó nhận cấu hình mới.

### Bài 20. Cleanup xong in “OK” nhưng exit status của task là 7, nên test gì?

**Đáp án:** phải capture mã lỗi chính ngay sau task và xác nhận caller/CI nhận đúng code theo hợp đồng. Test cả đường thành công/thất bại và cleanup success/failure; không coi việc in ra “OK” là bằng chứng trạng thái đúng.
## 26. Tình huống tổng hợp: CI dùng toolchain tạm mà không làm bẩn các bước sau

Một pipeline CI có ba bước: **Build** bằng compiler đã pin version, **Test** bằng runtime khác và **Package** xuất artifact. Nhóm gặp lỗi: Build prepend toolchain vào PATH, đặt <code>APP_MODE</code> và tạo cache; sau đó Test chọn Python của Build, còn Package lưu output sai nơi vì cwd còn trỏ vào thư mục tạm.

### 26.1. Sơ đồ ranh giới

~~~mermaid
flowchart TD
    A["CI runner / shell ban đầu"] --> B["Build setup PATH + APP_MODE + cwd"]
    B --> C{"Task có cô lập không?"}
    C -->|Không| D["State rò sang Test và Package"]
    C -->|Có| E["Child/subshell giữ cấu hình riêng"]
    E --> F["Exit status + output về runner"]
    E --> G["Cleanup file/process do Build tạo"]
    F --> H["Test chạy với config riêng"]
    G --> H
    H --> I["Package chạy với config riêng"]
~~~

Lỗi không nằm ở một biến duy nhất mà ở **quyết định tái sử dụng shell chứa state chưa có ownership/lifecycle rõ**.

### 26.2. Thiết kế khuyến nghị

Với mỗi bước:

- Chỉ định executable/version qua công cụ quản lý build hoặc đường dẫn tin cậy.
- Chạy trong **process/subshell riêng** với environment đã được thiết kế.
- Cấu hình cwd ở ranh giới task, tránh phụ thuộc cwd của bước trước.
- Truyền kết quả qua artifacts có schema, stdout hoặc exit code.
- Nếu phải tạo cache/temp files, dùng đường dẫn riêng theo job và cleanup có kiểm tra.
- Không dump environment vào logs, tránh lộ CI secrets.
- Không sửa shell profile, User/Machine PATH hay config toàn máy chỉ để chạy job.
- Nếu runner thực thi song song, không để workers cùng sửa một process-wide environment.
- Test cả Build pass, Build fail, cleanup fail và child process còn sống.

### 26.3. Mẫu Bash cho một bước build được cô lập

~~~bash
#!/usr/bin/env bash

build_step() (
    set -o pipefail

    local work_dir
    work_dir=$(mktemp -d) || return 2

    cleanup_build() {
        if [[ -f $work_dir/result.txt ]]; then
            rm -f -- "$work_dir/result.txt" ||
                printf 'Build cleanup warning: file remains\n' >&2
        fi
        rmdir -- "$work_dir" 2>/dev/null ||
            printf 'Build cleanup warning: directory remains\n' >&2
    }

    trap cleanup_build EXIT
    umask 077

    export APP_MODE=build
    export PATH="/usr/bin:/bin:$PATH"

    cd "$work_dir" || return 2

    # Ví dụ thay cho compiler thực, chỉ ghi trong thư mục tạm.
    printf 'build-ok\n' > result.txt
    grep -qx 'build-ok' result.txt
)

build_step
build_rc=$?

if (( build_rc != 0 )); then
    printf 'Build failed: %s\n' "$build_rc" >&2
    exit "$build_rc"
fi

printf 'Proceed to test step\n'
~~~

Đây là **mẫu minh họa isolation**, không phải CI build hoàn chỉnh. Workflow thật phải xác minh compiler, version, dependencies, quyền file, timeout, error records và artifact contracts.

### 26.4. Kiểm tra state leakage có chủ đích

Nếu <code>build_step</code> đã được định nghĩa ở cùng script và task không được phép sửa PATH/cwd của caller:

~~~bash
before_cwd=$PWD
before_path=$PATH

build_step
build_rc=$?

if [[ $PWD != "$before_cwd" || $PATH != "$before_path" ]]; then
    printf 'State leaked into caller\n' >&2
    exit 2
fi

printf 'Build exit: %s\n' "$build_rc"
~~~

Đây là kiểm tra **hai thuộc tính đã chọn**, không phải bằng chứng tất cả trạng thái được phục hồi; còn cần kiểm tra file, process, services và nguồn config bên ngoài khi thuộc trách nhiệm task.

### 26.5. Nếu phải source activation vào current shell

Một số toolchain yêu cầu source hooks/script để thiết lập phiên. Khi đó nên:

1. Tạo shell process **riêng cho đúng CI step** nếu runner cho phép.
2. Source script activation tin cậy chỉ trong process đó.
3. Thực thi command rồi capture exit status ngay.
4. Gọi deactivate chính thức nếu công cụ quy định, nhưng không coi nó rollback file/service.
5. Kết thúc process step thay vì reuse phiên đã bị thay global shell state.
6. Truyền outputs có schema cho bước sau, không mong globals tự còn/hết theo ý muốn.

Nếu nhiều bước buộc dùng chung một shell, cần quản lý snapshot/restore cho những state đã cam kết, traps, options, cwd và concurrency. Bài toán này phức tạp hơn nhiều so với **process-per-step**.

### 26.6. Tiêu chí nghiệm thu

- Build dùng đúng toolchain, Test/Package không nhận PATH/cwd/APP_MODE từ Build ngoài hợp đồng.
- Mã thoát của Build không bị cleanup che khuất.
- Resources tạm được dọn theo ownership khi cleanup có cơ hội chạy.
- Failure path báo lỗi rõ, không xóa file của task khác.
- Fresh runner chạy được mà không cần profile cá nhân của developer.
- Không đưa secrets vào debug logs.
- Config bền vững được quản lý bằng review/rollback riêng nếu có thay đổi.

## 27. Ma trận chọn cơ chế khôi phục

| Tình huống | Ưu tiên | Không nên mặc định |
| --- | --- | --- |
| Bash cần biến tạm cho external command | <code>VAR=value command</code> | Export toàn phiên rồi xóa |
| Bash cần nhiều lệnh với PATH/cwd mới | Subshell <code>( ... )</code> | Brace group rồi quên restore |
| Bash phải source môi trường tool | Shell riêng hoặc deactivate chính thức | Source file lạ trong terminal chính |
| Bash cần temp file trong script | Temp dir riêng + cleanup handler | Recursive delete từ path không tin |
| Bash tạm đổi umask/options | Subshell | Thay interactive shell mà không khôi phục |
| PowerShell thay env Process | Child process hoặc <code>try/finally</code> | Tin function scope tự rollback env |
| PowerShell song song nhiều env khác nhau | Process riêng/parameters bất biến | Sửa cùng <code>$env:VAR</code> từ nhiều runspaces |
| PowerShell đổi location | Push/Pop-Location có kiểm tra | Gán <code>$PWD</code> dạng string |
| CMD batch thay PATH/biến tạm | <code>setlocal/endlocal</code> | Sửa User/Machine PATH |
| CMD batch đổi cwd | <code>pushd/popd</code> | Tin <code>endlocal</code> tự đổi cwd |
| CMD batch cần giữ exit code | Capture <code>ERRORLEVEL</code> đúng lúc | Để cleanup cuối quyết định status |
| Python venv | Direct interpreter hoặc activation/deactivation | Xóa bừa VIRTUAL_ENV/PATH |
| Conda có activation stack | Deactivate theo đúng stack/manager | Một lần deactivate chắc về đúng ban đầu |
| direnv hook | Tuân theo dir/hook/allow policy | Tin mọi file changes được undo |
| Tool ghi config bền vững | API config + backup/rollback | Chỉ unset shell env |
| Service chạy lâu | Lifecycle/reload/restart policy riêng | Nghĩ terminal restore cũng đổi child đang chạy |
| CI nhiều steps | Mỗi step process/environment được pin | Reuse shell đã thay mà không kiểm tra |
| Secrets | Secret store và logging tối thiểu | Dump toàn environment |
| Tool quan trọng | Absolute path/version và provenance | PATH chứa thư mục không đáng tin |
| Cleanup sau crash | Lease/TTL/reconciliation độc lập | Phụ thuộc tuyệt đối trap/finally |
## 28. Checklist trước khi đóng một phiên làm việc với toolchain

### 28.1. Phạm vi tác động

- **Biết task sở hữu những thay đổi nào** trước khi setup.
- **Phân biệt shell variables và environment** của OS process.
- **Phân biệt environment Process với User/Machine config** bền vững.
- **Ưu tiên không sửa caller**: command-scoped environment, subshell hoặc child process.
- **Không nhầm source/dot-source với việc chạy process mới.**
- **Không source file chưa được tin cậy**, kể cả file có tên “activate”.
- **Nếu một biến được sửa trong caller, lưu cả tồn tại và giá trị.**
- **Trong Bash, xét export/readonly attributes** nếu hợp đồng cần khôi phục toàn bộ state.
- **Giữ nguyên PATH snapshot** thay vì xóa một substring theo suy đoán.
- **Không gọi PATH cũ là PATH an toàn** chỉ vì đã restore thành công.

### 28.2. Trạng thái shell ngoài environment

- **Dùng cd/Set-Location thật** để đổi cwd, không chỉ thay một chuỗi PWD.
- **Pushd/popd theo cặp và kiểm tra exit status** khi stack thay đổi.
- **Không tin CMD endlocal tự phục hồi cwd.**
- **Kiểm tra options Bash**: errexit, nounset, pipefail, shopt, IFS.
- **Xem umask** nếu task thay file creation mask.
- **Không ghi đè trap của interactive shell** khi không sở hữu.
- **Không mặc định function scope của PowerShell cô lập <code>$env:</code>**: environment Process vẫn có thể bị sửa.
- **Không dùng process environment làm thread-local config** trong PowerShell runspaces.
- **Phân biệt alias/function/module state** với OS executable lookup.
- **Kiểm tra cả PATH và executable/version thực được chọn**.

### 28.3. Lifecycle, cleanup và mã lỗi

- **Cleanup ở scope do task sở hữu** với <code>trap</code>/<code>finally</code>/<code>endlocal</code> phù hợp.
- **Không cho rằng cleanup luôn chạy** khi bị SIGKILL, crash hoặc mất điện.
- **Lưu mã lỗi chính trước các lệnh cleanup** có thể đổi status.
- **Trả mã lỗi theo hợp đồng**, không lấy status của một lệnh log cuối.
- **Chỉ dọn file, process và service do task tạo**, có ownership/identifier rõ.
- **Không dùng recursive delete từ path chưa được xác minh.**
- **Không nhầm deactivate với rollback file config/package installs/service.**
- **Biết child sống lâu có thể giữ environment từ lúc khởi chạy**, dù parent đã restore.
- **Nếu cleanup thất bại, báo trạng thái residual** thay vì tuyên bố sạch.
- **Có cơ chế reconcile/TTL** nếu tài nguyên phải được thu hồi sau crash.

### 28.4. Môi trường tool và automation

- **Với Python venv/Conda/direnv**, tuân theo API activation/deactivation chính thức.
- **Không tự dọn bừa các biến VIRTUAL_ENV/CONDA_*** khi manager quản lý stack.
- **Không sửa PATH User/Machine/profile** chỉ để chạy một công cụ ngắn hạn.
- **Không để nhiều workers cùng chỉnh environment của một process** khi thiếu synchronization.
- **Tách các CI steps bằng process/environment riêng** nếu có thể.
- **Không phụ thuộc login profile cá nhân** trong build cần tái lập.
- **Không dump toàn bộ env/secrets lên log** để snapshot hoặc debug.
- **Cấu hình bền vững phải có backup, review và rollback riêng.**
- **Thử cả success path và failure path**, không chỉ thấy một lần lệnh chạy thành công.
- **Đối chiếu trạng thái sau task với hợp đồng ban đầu**, không chỉ kiểm tra prompt.
- **Không xem bước viết bài là vòng Content QA chuyên môn**; phần kiểm định sau thuộc quy trình tiếp theo.

### 28.5. Năm câu hỏi cuối cùng

1. **Cấu hình đã đổi ở đâu?** Shell hiện tại, process con, persistent config hay tài nguyên ngoài process?
2. **Ai sở hữu thay đổi?** Task này có quyền khôi phục/xóa nó không?
3. **Khôi phục bằng cách nào?** Process isolation, snapshot/restore, deactivate, cleanup hook hay rollback file config?
4. **Khi lỗi sẽ ra sao?** Mã thoát chính, cleanup failure, signal và residual resources có được xử lý rõ không?
5. **Làm sao chứng minh?** Có bài kiểm tra đúng biến, cwd, PATH, tool version và resource ownership trước/sau chưa?

---

**Ghi nhớ:** Khôi phục cấu hình phiên **không chỉ là gán lại PATH**. Trước tiên phải xác định thay đổi thuộc shell hiện tại, environment Process, script scope, cấu hình bền vững hay tài nguyên bên ngoài. Khi có thể, **cô lập công việc bằng subshell hoặc process riêng** để phiên caller chưa từng bị thay. Trong Bash, <code>source</code> sửa current shell còn <code>( ... )</code> tạo subshell; trong PowerShell, environment Process không được rollback chỉ vì function kết thúc, nên cần child process hoặc <code>try/finally</code>; trong CMD, dùng <code>setlocal/endlocal</code> cho biến và <code>pushd/popd</code> cho cwd. Những lệnh deactivate của tool chỉ quản lý trạng thái thuộc tool; chúng không tự hoàn tác file, process hay config User/Machine. **Giữ mã thoát, cleanup đúng tài nguyên mình sở hữu, không làm lộ secrets và xác minh phiên sau khi task kết thúc** là nền tảng của tự động hóa an toàn, dễ tái lập.