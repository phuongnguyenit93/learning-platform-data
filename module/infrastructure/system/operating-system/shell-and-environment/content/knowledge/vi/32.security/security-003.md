# Giới hạn sử dụng eval hoặc cơ chế thực thi chuỗi

> **Chương:** Bảo mật  
> **Mô-đun:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chuỗi dữ liệu**, **đối số lệnh**, **mã nguồn shell** và **dòng lệnh được parser diễn giải**.
2. Giải thích tại sao `eval` gây rủi ro **diễn giải lại dữ liệu thành mã**, ngay cả khi người viết đã quote biến ở lượt xử lý đầu.
3. Nhận diện các bề mặt nguy hiểm tương tự: `sh -c`, `bash -c`, PowerShell `Invoke-Expression`, `ScriptBlock::Create()`, Python `subprocess(..., shell=True)`, Node.js `exec()`, `spawn(..., {shell: true})`.
4. Chọn phương án an toàn hơn: **argv array**, executable cụ thể, `case`/allowlist, cấu trúc dữ liệu, parser dữ liệu và API chuẩn.
5. Hiểu tại sao **quote một chuỗi** không tự động làm cho chuỗi ấy an toàn khi bị parse **lần thứ hai**.
6. Thiết kế ranh giới tin cậy khi dữ liệu đến từ biến môi trường, tập tin cấu hình, CI parameters, tên file, API, network hoặc user input.
7. Xử lý khác biệt giữa POSIX sh, Bash, PowerShell, Python, Node.js và Java mà không nhầm lẫn cơ chế thực thi.
8. Bảo vệ thông tin nhạy cảm khỏi `set -x`, command history, process arguments và logs.
9. Kiểm thử đầu vào chứa khoảng trắng, dấu nháy, `;`, `$()` và ký tự đặc biệt **bằng ví dụ vô hại**.
10. Đặt chính sách chặt chẽ cho những trường hợp thật sự phải chạy mã động: nguồn đáng tin, ranh giới thực thi, quyền tối thiểu và kiểm soát thay đổi.

**Phạm vi:** Bài tập trung vào **phòng ngừa command/code injection trong tự động hóa**, không cung cấp lệnh phá hoại, đánh cắp bí mật hay vượt kiểm soát. Lab chỉ in chuỗi giả và không thao tác dữ liệu thật. “Tránh eval” là ưu tiên thiết kế, không có nghĩa mọi lệnh `eval` đều sai trong bất kỳ ngữ cảnh nào.

## 2. Một chuỗi có thể là dữ liệu hoặc mã — đừng trộn hai vai trò

Xem một giá trị từ người dùng:

~~~text
Bao cao thang 12; printf SECOND
~~~

Tùy đường đi, nó có thể được xử lý theo hai cách hoàn toàn khác:

~~~text
        Chuỗi nhận từ bên ngoài
                    |
          +---------+----------+
          |                    |
          v                    v
       DỮ LIỆU                MÃ LỆNH
          |                    |
     printf '%s' "$x"      eval "$x"
          |                    |
     một giá trị text      shell phân tích lại
          |                    |
          v                    v
    Không tự chạy ';'      ';', '$()', '|', '>' có thể
                          trở thành cú pháp thực thi
~~~

Trong trường hợp đầu, dấu chấm phẩy, dấu nháy hoặc khoảng trắng chỉ là **ký tự dữ liệu** vì shell đã xác định cấu trúc lệnh trước khi mở rộng biến. Trong trường hợp sau, `eval` yêu cầu parser **xem lại chuỗi kết quả như source code**, nên những ký tự ấy có cơ hội trở thành operators.

### 2.1. Shell thực thi dựa trên cấu trúc, không dựa vào độ “hiền” của text

Các câu lệnh sau có ý nghĩa rất khác nhau:

~~~sh
value='hello; printf SECOND'
printf '%s\n' "$value"

# KHÔNG sử dụng với input không đáng tin:
# eval "$value"
~~~

Lệnh `printf` không parse lại `;` trong `value`. Ngược lại, `eval` có thể xem chuỗi ấy như một chương trình gồm nhiều commands. Việc ký tự có vẻ “vô hại” trong demo không chứng minh cơ chế an toàn với input thật.

### 2.2. Bốn ranh giới thường bị đánh đồng

| Khái niệm | Dữ liệu được coi là gì? | Vấn đề cần hỏi |
|---|---|---|
| **Text value** | Chuỗi bytes/ký tự | Nó có cần được parse như code không? |
| **argv** | Danh sách đối số đã được tách | Chương trình đích diễn giải từng argument ra sao? |
| **Shell command source** | Cú pháp đầy đủ để parser xử lý | Ai đã kiểm soát toàn bộ nội dung source? |
| **Config/data format** | JSON, YAML, key=value, CSV... | Parser dữ liệu có thực thi code hoặc template không? |

Một API nhận **argv list** giúp tránh bước shell tokenize/expand ngoài ý muốn, nhưng không tự làm mọi chương trình an toàn: ví dụ chương trình đích vẫn có thể đọc một option có tác động nguy hiểm. Việc **chọn executable, quyền và arguments hợp lệ** là bước bảo vệ riêng.

### 2.3. Nguồn “trông nội bộ” vẫn có thể không đáng tin

Dữ liệu nguy hiểm có thể đi từ:

- Tên file hoặc thư mục do người khác tạo.
- Nhánh Git, tên tag, commit message, tên artifact và thông số CI job.
- Dòng nhập từ terminal, file `.env`, config được tải qua mạng.
- Biến môi trường được một runner hoặc process cha cung cấp.
- Nội dung output của công cụ khác, JSON nhận từ API.
- Database record, webhook hoặc text sinh từ template.

**Tin cậy được xác định bằng quyền kiểm soát nguồn và quy trình xác minh**, không phải vì text nằm trong cùng một repository hoặc máy chủ.

## 3. eval trong POSIX shell thực sự làm gì?

### 3.1. Định nghĩa thao tác

`eval` là một POSIX shell special builtin: nó nhận các arguments, ghép chúng thành text của một command, rồi yêu cầu shell phân tích và thực thi text đó **trong môi trường shell hiện tại**.

~~~sh
name=sample
eval 'printf "value=%s\n" "$name"'
~~~

Ví dụ trên dùng source string **cố định và đáng tin**, nên in ra giá trị biến. Nhưng nó không đem lại lợi ích đáng kể so với:

~~~sh
printf 'value=%s\n' "$name"
~~~

Mỗi lần sử dụng `eval` phải trả lời: **Tại sao không thể biểu diễn yêu cầu bằng cú pháp shell cố định và đưa dữ liệu qua arguments?**

### 3.2. Hai lượt phân tích gây lỗi không trực quan

Hình dung:

~~~text
Source của script       -> shell parse lần 1
Command argument        -> mở rộng biến; tạo text
eval nhận text đó       -> shell parse lần 2
Tác động                -> redirection, command substitution, pipe...
~~~

Một chuỗi được quote đúng ở lần 1 vẫn có thể chứa các operators sẽ hoạt động ở **lần 2**. Quoting giúp bảo toàn ranh giới arguments cho lần hiện tại; nó **không biến nội dung thành chuỗi được miễn parse mãi mãi**.

### 3.3. eval chạy trong shell hiện tại

Không như một executable độc lập được chạy trong child process, `eval` có thể tác động tới shell đang gọi:

- Gán biến hoặc thay đổi shell options.
- Thay đổi current working directory.
- Thiết lập traps, aliases/functions tùy shell.
- Tạo file, ghi output, gọi tiến trình ngoài.
- Ảnh hưởng code chạy tiếp trong script sau lệnh `eval`.

Đặt `eval` trong subshell `(...)` có thể hạn chế **một phần thay đổi trạng thái shell cha**, nhưng **không** chặn các side effects vào filesystem, network hoặc tài khoản của process.

### 3.4. Không trộn eval với dữ liệu chưa kiểm chứng

~~~sh
# MẪU KHÔNG AN TOÀN — chỉ đọc, không đưa vào dự án:
# user_input=$(read_from_request)
# eval "process_report $user_input"
~~~

Với đường đi này, user input có thể tạo cú pháp mới trong lượt parse thứ hai. Cách sửa không phải chỉ thêm vài dấu nháy quanh `$user_input` ở lần đầu, mà phải **loại bỏ bước parse thứ hai**:

~~~sh
# process_report là lệnh/hàm đã được xác định trước.
# Truyền text làm một argument duy nhất:
process_report "$user_input"
~~~

## 4. Vì sao thêm dấu nháy không chữa lỗi eval?

### 4.1. Quoting bảo vệ ở lượt parse hiện tại

Ví dụ trong POSIX shell:

~~~sh
payload='hello; printf OTHER'
printf 'input=[%s]\n' "$payload"
~~~

Kết quả chỉ là một dòng:

~~~text
input=[hello; printf OTHER]
~~~

Không có `printf OTHER` nào được thực thi: dấu `;` đến từ expansion của `$payload`, **không được parser của lệnh hiện tại xem là command separator**.

### 4.2. eval hủy ranh giới đó bằng lượt parse mới

Ngược lại, mã sau là **ví dụ có chủ đích chỉ dùng trong môi trường lab**, không dùng để xử lý input ngoài:

~~~sh
payload='hello; printf OTHER'
eval "printf 'first=%s\n' $payload"
~~~

Lượt `eval` có thể dựng thành hai lệnh:

~~~text
printf 'first=%s\n' hello
printf OTHER
~~~

Do đó xuất hiện output từ **lệnh thứ hai**, dù biến `payload` bắt đầu chỉ là dữ liệu. Hai commands ở đây chỉ in marker vô hại để chứng minh **đổi ranh giới tin cậy**.

### 4.3. Ngay cả eval "$data" vẫn không có nghĩa là an toàn

~~~sh
input='printf "LAB MARKER\n"'
# KHÔNG đưa chuỗi người dùng vào:
# eval "$input"
~~~

`eval "$input"` vẫn có nghĩa **thực thi nội dung input như shell source**. Dấu nháy chỉ ngăn word splitting và glob ở lúc truyền argument cho `eval`; nó không tắt chức năng parse lại của `eval`.

### 4.4. Escape thủ công không phải chiến lược mặc định

Ghép `\`, `'` hoặc `"` để “lọc các ký tự nguy hiểm” thường không đầy đủ vì shell có rất nhiều phép mở rộng và ngữ cảnh:

- Single/double quotes có quy tắc khác nhau.
- Command substitutions `$(...)`, arithmetic expansions và parameter expansions.
- Here-documents, redirections, comments, newlines và shell metacharacters.
- Locale, byte sequence bất thường, newline trong dữ liệu và nhiều lớp shell/runner.
- Những lần decode hoặc parse tiếp theo ở wrapper, SSH, CI hay chương trình đích.

Hướng bền vững là **tránh nhúng dữ liệu vào shell source**. Khi phải truyền text qua nhiều tầng, dùng **arguments riêng/standard input**, không cố xây một “chuỗi đã escape cho mọi shell”.

### 4.5. Đừng đánh đồng quote khi viết script với quoting của CLI đích

Khi chạy:

~~~sh
tool --label "$label"
~~~

Shell nhận argument boundaries an toàn ở lớp nó. Tuy nhiên tool vẫn có quyền diễn giải label theo format riêng, và `--label` phải là option được tool hỗ trợ. Nếu `label` có thể là option hoặc command string trong ngôn ngữ **bên trong tool**, còn cần validation theo contract tool.

## 5. Các đường thực thi chuỗi tương đương về rủi ro

Không chỉ `eval` mới thực thi text được dựng động. Rủi ro chính là **biến một chuỗi chưa tin cậy thành source code của một parser**.

| Nền tảng | Cơ chế | Cần hiểu điều gì? |
|---|---|---|
| POSIX sh | `eval "..."` | Parse và chạy shell source trong shell hiện tại. |
| POSIX sh | `sh -c "..."` | Parse shell source trong process shell con. |
| Bash | `bash -c "..."` | Parse Bash source; có thêm Bash-specific grammar/expansions. |
| PowerShell | `Invoke-Expression $text` | Parse và thực thi PowerShell code từ text. |
| PowerShell/.NET | `[scriptblock]::Create($text)` rồi gọi | Tạo đoạn mã PowerShell động; vẫn cần kiểm soát nguồn. |
| Python | `subprocess.run(command, shell=True)` | Dùng shell xử lý command string, tùy OS. |
| Node.js | `child_process.exec(command)` | Chạy chuỗi qua shell; callback thường gom output trong buffer. |
| Node.js | `spawn(command, args, { shell: true })` | Chạy qua shell; ranh giới arguments trở nên phụ thuộc shell. |
| Java | `ProcessBuilder("sh", "-c", command)` | Chủ động yêu cầu shell parse chuỗi command. |
| CI/system automation | Dynamic `run:` script / `-Command` | Text có thể trở thành script do runner/interpreter parse. |

Các API này không hoàn toàn giống nhau về grammar, platform hoặc lifecycle. **Điểm chung cần phòng ngừa** là đường đưa dữ liệu vào code. Không kết luận mọi API nhận `String` đều tự dùng shell.

### 5.1. Một ví dụ đúng với sh -c

Khi buộc dùng shell để chạy một logic **cố định**, truyền dữ liệu qua positional arguments:

~~~sh
value='Bao cao; $(printf NOT_EXECUTED)'
sh -c 'printf "value=[%s]\n" "$1"' safe-shell "$value"
~~~

Trong `sh -c`, argument đầu sau script string được dùng làm `$0` (ở đây là `safe-shell`); `$1` nhận nguyên text `$value`. Vì source script là **literal cố định**, phần `$(...)` bên trong value **không bị parse lại**. Kết quả là một dòng chứa nguyên text, không có command substitution ngoài ý muốn.

### 5.2. Sai khi cấy dữ liệu vào đoạn -c

~~~sh
# MẪU SAI — đừng cấy dữ liệu vào source:
# sh -c "printf '%s\n' $value"
~~~

Đoạn `-c` nhận text đã bị parent shell mở rộng, nên shell con parse cả text dữ liệu. Việc lồng hai shell khiến quoting còn khó theo dõi hơn.

### 5.3. sh -c không phải luôn luôn cần thiết

Nếu mục tiêu chỉ là gọi một executable với arguments:

~~~sh
tool --output "$output_path" --name "$name"
~~~

thì gọi trực tiếp thường rõ hơn `sh -c`. Khi ứng dụng Java/Python/Node gọi tool, tạo **argv list** để tránh shell trung gian; shell chỉ nên xuất hiện khi có cú pháp pipeline, glob, redirection hoặc function shell **thật sự cần** và toàn bộ source code nằm dưới quyền kiểm soát.

### 5.4. Một shell con không phải sandbox

`sh -c` tạo thêm process, nhưng process ấy thường nhận cùng quyền truy cập filesystem/network/credentials của parent (trừ khi được cô lập riêng). Không tin rằng chuyển từ `eval` sang `sh -c` **tự động chặn tác động nguy hiểm** nếu source string vẫn có input không tin cậy.

## 6. Chiến lược thay thế số một: cố định lệnh và truyền argv

### 6.1. Quy tắc đơn giản

> **Lệnh là code do developer quyết định; biến đầu vào là dữ liệu truyền bằng arguments.**

~~~sh
#!/bin/sh
name=$1
printf 'name=%s\n' "$name"
~~~

Nếu cần chuyển tên file:

~~~sh
# Ví dụ cú pháp với tool thật đã xác minh:
some_tool --input "$input_file" --output "$output_file"
~~~

Quotes giữ khoảng trắng thành một argument. `--input` và `--output` là options **giả định** của tool minh họa; không paste chạy khi chưa biết contract.

### 6.2. Đối số có dấu trừ đầu chuỗi vẫn cần xem xét

Nếu người dùng cung cấp file tên `-report.txt`, một tool có thể hiểu thành option. Nhiều commands hỗ trợ `--` để kết thúc options:

~~~sh
grep -F -- "$pattern" "$file"
~~~

Nhưng không phải mọi executable đều hỗ trợ `--`. Cần kiểm tra tài liệu tool; đối với tên file, dùng path hợp lệ hoặc `./-report.txt` nếu phù hợp để tránh nhầm với flag.

### 6.3. Tuyệt đối không biến danh sách arguments thành một chuỗi command

Mẫu rủi ro:

~~~sh
# BAD: trộn code với dữ liệu và cần eval để lấy lại dấu cách:
# line="tool --name $name --out $path"
# eval "$line"
~~~

Hướng POSIX không cần arrays khi số arguments đơn giản:

~~~sh
set -- --name "$name" --out "$path"
# tool "$@"   # Khi tool thật đã được xác minh.
printf 'arg-count=%s\n' "$#"
~~~

`"$@"` giữ nguyên ranh giới arguments. `set --` thay positional parameters trong shell hiện tại; nếu chỉ cần một scope tạm, đặt trong subshell hoặc function để không ảnh hưởng tham số của caller.

## 7. Thay eval bằng danh sách lệnh được phép

### 7.1. Không dựng tên lệnh tùy ý từ user input

~~~sh
# MẪU SAI: operation do người dùng quyết định
# eval "$operation \$argument"
~~~

Nếu chỉ cho chọn giữa một số tác vụ, dùng `case`:

~~~sh
#!/bin/sh
operation=$1
value=$2

case "$operation" in
    show)
        printf 'value=[%s]\n' "$value"
        ;;
    length)
        count=$(printf '%s' "$value" | wc -c)
        printf 'bytes=%s\n' "$count"
        ;;
    *)
        printf 'unknown operation\n' >&2
        exit 2
        ;;
esac
~~~

Người gọi chỉ chọn được `show` hoặc `length`. Dữ liệu `value` được xử lý như text, không trở thành source. `wc -c` đếm bytes, không phải số ký tự Unicode.

### 7.2. Chọn lệnh được phép chưa đủ nếu options tùy ý

Nếu executable có cả chế độ đọc và ghi, việc cho caller chọn mọi flags vẫn có thể gây tác động ngoài ý muốn. Thiết kế gồm **executable cố định, operation allowlist, tham số có schema, các flags nhạy cảm bị khóa, quyền tối thiểu và kiểm tra hậu điều kiện**.

### 7.3. case so khớp dữ liệu nhưng không thực thi dữ liệu

~~~sh
case "$mode" in
    dev|test) printf 'nonproduction\n' ;;
    prod)     printf 'production\n' ;;
    *)        printf 'invalid mode\n' >&2; exit 2 ;;
esac
~~~

Patterns là **literal trong source đáng tin**; còn `$mode` chỉ là text cần so khớp. Dấu `;` hoặc `$(...)` trong giá trị `mode` không tự sinh command.

### 7.4. Không dùng “whitelist” kiểu chứa từ khóa

Một điều kiện như “chuỗi có chứa `list` thì chấp nhận” không bảo đảm toàn bộ command string chỉ là một command được duyệt. Thay vào đó parse **một enum** độc lập, so sánh đúng tên, và không nhận một chuỗi lệnh tổng quát.

## 8. Dùng cấu trúc dữ liệu thay cho mã động

### 8.1. Bash array giữ ranh giới arguments

Khi đã chọn Bash:

~~~bash
#!/usr/bin/env bash
name='file name; $(printf NOT_EXECUTED)'
args=(--label "$name" --format json)
for arg in "${args[@]}"; do
    printf 'arg=[%s]\n' "$arg"
done
~~~

Mỗi phần tử là một argument riêng; `"${args[@]}"` không yêu cầu parse lại dữ liệu thành shell source.

### 8.2. POSIX sh dùng positional parameters

~~~sh
(
    label='Gia tri co dau ; va khoang trang'
    set -- --label "$label" --format json
    for arg do
        printf 'arg=[%s]\n' "$arg"
    done
)
~~~

`set --` là POSIX; đặt trong subshell để không đổi positional parameters của shell gọi.

### 8.3. Tra cứu cấu hình bằng bảng thay vì eval

Thay cho `eval "result=\$CONFIG_$name"`:

~~~sh
case "$name" in
    timeout) result=$timeout_value ;;
    retries) result=$retries_value ;;
    *) printf 'unknown config key\n' >&2; exit 2 ;;
esac
~~~

Nếu nhiều key cần truy cập động, chọn dictionary/map của Bash, Python, JavaScript, Java hoặc PowerShell.

### 8.4. Bash indirect expansion vẫn cần kiểm soát tên

`D@@!name}` và `declare -n` không trực tiếp thực thi chuỗi như `eval`, nhưng có thể đọc/ghi nhầm biến nếu key do user quyết định. Chỉ cho phép những identifiers trong **allowlist**, không mở quyền truy cập các biến có secret hoặc tham chiếu array/index không kiểm soát.

### 8.5. printf -v trong Bash giải quyết một trường hợp hẹp

~~~bash
key='app_label'
value='Van ban ; khong thuc thi'
case "$key" in
    app_label|app_mode) printf -v "$key" '%s' "$value" ;;
    *) printf 'invalid key\n' >&2; exit 2 ;;
esac
printf 'app_label=[%s]\n' "$app_label"
~~~

`printf -v` là tính năng Bash, không phải POSIX. Không cho input chưa xác minh chọn biến đích tùy ý; giữ allowlist và kiểm soát scope.

## 9. Input validation theo ý nghĩa nghiệp vụ

### 9.1. Kiểm tra type, range và contract

Nếu mode chỉ nhận `dev`, `test`, `prod` thì dùng enum. Nếu timeout là số, xác minh **integer và range**. Nếu nhận đường dẫn, kiểm tra path/permissions trong filesystem context. Không chỉ cấm dấu `;`.

### 9.2. Blacklist ký tự không phải phương án chính

Shell syntax còn có newline, `&&`, `||`, `$()`, backticks và redirections. Một blacklist khó đầy đủ, lại cấm ký tự hợp lệ trong văn bản/tên file. Cách đúng là **không đưa dữ liệu vào vùng source cần parse**.

### 9.3. Giới hạn tài nguyên

Ngay cả khi không có injection, input quá dài, danh sách quá lớn hoặc filename đặc biệt có thể gây `ARG_MAX` errors (tùy OS), memory pressure hoặc tắc logs. Đặt giới hạn byte/count, timeout và kích thước output phù hợp.

### 9.4. Path validation không chỉ là loại bỏ ".."

Symlinks, canonicalization, mount points, permissions và race giữa kiểm tra với sử dụng (TOCTOU) đều có vai trò. Dùng filesystem APIs đúng nền tảng và giới hạn thao tác trong thư mục được phép.

### 9.5. Không nạp dữ liệu cấu hình như shell source

Nếu file config chứa `mode=test` và `timeout=15`, dùng parser key–value hoặc JSON/YAML có **schema**. Không `eval`/`source`/`. config` với file không tin cậy: source file vào shell là **thực thi mã**, không phải nạp dữ liệu thuần.

## 10. PowerShell: Invoke-Expression và ScriptBlock::Create

### 10.1. Invoke-Expression là một ranh giới thực thi chuỗi

PowerShell có `Invoke-Expression` (alias `iex`): nó nhận string và diễn giải như lệnh PowerShell.

~~~powershell
$label = 'Bao cao; Write-Output OTHER'

# An toàn: in giá trị như dữ liệu.
Write-Output $label

# KHÔNG làm với dữ liệu chưa tin cậy:
# Invoke-Expression "Write-Output $label"
~~~

Trong PowerShell cũng có nhiều tokens mang ý nghĩa riêng (`;`, `|`, `$()`, expandable strings, script blocks, splatting). Một string do request cung cấp không trở thành đáng tin chỉ vì đã qua một biến PowerShell.

### 10.2. Call operator & không parse nguyên chuỗi thành command line

Trong PowerShell:

~~~powershell
$executable = 'git'
$arguments = @('--version')
& $executable @arguments
~~~

`&` gọi executable/command được chọn, `@arguments` là splatting danh sách arguments. Không tự dựng `$command = "git --version"` rồi `Invoke-Expression $command`.

**Lưu ý:** Khi `$executable` do input tùy ý quyết định, bạn vẫn có nguy cơ chạy nhầm tool. Cần allowlist executable và options, kiểm soát PATH và executable path.

### 10.3. Dynamic script block cũng là code

~~~powershell
# KHÔNG nhận script source từ request:
# $block = [scriptblock]::Create($untrustedText)
# & $block
~~~

`[scriptblock]::Create()` parse một string thành PowerShell script block. Đây **không phải parser JSON/data**. Nếu code source xuất phát từ người ngoài, khi gọi block nguy cơ code injection vẫn hiện diện; kể cả lúc chỉ tạo script block, parser cũng áp dụng ngữ pháp PowerShell, không làm text thành dữ liệu an toàn.

### 10.4. Script block cố định với parameters là hướng tốt

~~~powershell
$display = {
    param([string]$Message)
    Write-Output "message=[$Message]"
}

$data = 'hello; Write-Output NOT_EXECUTED'
& $display -Message $data
~~~

Ở đây code block được **viết cố định** trong source, còn `$data` được bind vào parameter. Dấu `;` chỉ là nội dung string.

### 10.5. Không dùng Invoke-Expression để “mở rộng biến trong text”

Ví dụ muốn thay `{name}` trong template email không cần chạy PowerShell expression. Dùng `-f` format operator, `-replace` cẩn trọng với regex/replacement semantics, hoặc template engine **không đánh giá code**. Nếu template engine hỗ trợ biểu thức tùy ý, hãy xem đó là ranh giới thực thi riêng.

### 10.6. Environment variables và PowerShell provider cũng không thay cho validation

`$env:APP_MODE` có thể do parent cung cấp. Nếu chỉ cần kiểm tra:

~~~powershell
switch ($env:APP_MODE) {
    'dev'  { 'development' }
    'test' { 'testing' }
    'prod' { 'production' }
    default { throw 'APP_MODE is not allowed' }
}
~~~

không có lý do dùng `Invoke-Expression`. PowerShell script được chạy với `-NoProfile` giúp giảm phụ thuộc profile nhưng **không cô lập quyền/filesystem/network**, và không tự xác nhận input an toàn.

### 10.7. PowerShell và POSIX khác nhau

PowerShell có pipeline đối tượng, parser và native argument passing riêng, đặc biệt khác nhau giữa Windows PowerShell 5.1 và PowerShell 7+. Đừng đem `sh` quoting sang `pwsh` rồi hy vọng đúng. Dùng **structured arguments và typed cmdlet parameters**, kiểm tra `$LASTEXITCODE` ngay sau native command khi cần numeric exit code.

## 11. Python subprocess: tránh shell=True khi không cần

### 11.1. Mẫu có rủi ro

~~~python
import subprocess

user_value = "Bao cao; printf OTHER"
# KHÔNG LÀM:
# subprocess.run("printf %s " + user_value, shell=True)
~~~

Với `shell=True`, Python yêu cầu một shell diễn giải command string theo nền tảng. Một chuỗi từ user bị ghép trực tiếp có thể trở thành cú pháp của shell.

### 11.2. Mẫu tốt: executable và argv list

~~~python
import subprocess
import sys

value = "Bao cao; $(printf NOT_EXECUTED)"
program = (
    "import sys; "
    "print('argument=[' + sys.argv[1] + ']')"
)

result = subprocess.run(
    [sys.executable, "-c", program, value],
    shell=False,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=5,
    check=False,
)
print(result.stdout.strip())
print("exit:", result.returncode)
~~~

Output mong đợi:

~~~text
argument=[Bao cao; $(printf NOT_EXECUTED)]
exit: 0
~~~

`sys.executable` xác định interpreter của Python child, `program` là code cố định do tác giả kiểm soát, còn `value` là argument riêng. Ký tự `$(...)` không được shell parse; `shell=False` cũng không tự xử lý string thành shell command line.

### 11.3. Không coi -c với code cố định là tương đương -c với code động

Trong ví dụ trên, `-c` vẫn chạy mã Python, nhưng đó là **mã cố định được viết trong test**, không phải source do request cung cấp. Nếu xây `program = "print(" + user_value + ")"` thì chuyển input vào source Python và lại có vấn đề **code injection** — dù không dùng shell.

### 11.4. Không phải cứ gọi subprocess với string là shell=True

Trong Python, `subprocess.run("tool --flag", shell=False)` không được hiểu như chuỗi lệnh shell trên mọi OS. Trên POSIX, string thường được xử lý như **tên executable** chứ không tách thành list arguments theo cú pháp shell; trên Windows, quá trình tạo command line có quy tắc riêng. Vì tính rõ ràng và đa nền tảng, ưu tiên **list of arguments**.

### 11.5. Truyền dữ liệu lớn qua stdin thay vì chèn vào command

~~~python
result = subprocess.run(
    [sys.executable, "-c",
     "import sys; print(len(sys.stdin.buffer.read()))"],
    input=b"ABC" * 1000,
    capture_output=True,
    timeout=5,
    check=False,
)
print(result.stdout.decode("ascii").strip())
~~~

Output:

~~~text
3000
~~~

Dữ liệu được gửi qua **stdin**, không đi vào shell source hay process argv; thích hợp với payload lớn hoặc binary, nhưng vẫn cần giới hạn input/output, timeout và lựa chọn executable đáng tin.

### 11.6. Không dựa vào quoting thủ công với shlex.quote cho mọi OS

`shlex.quote()` hữu ích trong những hoàn cảnh đặc biệt cần tạo **một token theo POSIX shell syntax**, nhưng không giải quyết việc ghép cả shell command an toàn trong mọi môi trường, không áp dụng cho CMD/PowerShell parser, và không thay phương án `shell=False` + argv list. Nếu có lựa chọn, **đừng cần shell quoting ngay từ đầu**.

## 12. Node.js: exec so với spawn/execFile

### 12.1. exec nhận source string cho shell

Trong Node.js, `child_process.exec(command, callback)` chạy command string thông qua shell theo cấu hình/nền tảng. Một ví dụ có rủi ro:

~~~javascript
const { exec } = require("node:child_process");
const label = "Bao cao; printf OTHER";

// KHÔNG lấy label từ user rồi ghép vào shell source:
// exec("printf '%s\\n' " + label, callback);
~~~

Ngoài code injection, `exec` với callback có `maxBuffer` và thường giữ output trong memory. Đây là vấn đề tài nguyên khác, không thay thế rủi ro shell parse.

### 12.2. spawn với shell:false giữ argv

~~~javascript
const { spawn } = require("node:child_process");

const value = "Bao cao; $(printf NOT_EXECUTED)";
const source = "console.log('value=[' + process.argv[1] + ']')";

const child = spawn(process.execPath, ["-e", source, value], {
  shell: false,
  stdio: ["ignore", "pipe", "pipe"]
});

child.stdout.on("data", chunk => process.stdout.write(chunk));
child.stderr.on("data", chunk => process.stderr.write(chunk));
child.on("error", err => {
  process.stderr.write("spawn error: " + err.message + "\n");
});
child.on("close", (code, signal) => {
  process.stdout.write("exit=" + code + ", signal=" + signal + "\n");
});
~~~

Đầu vào `value` được chuyển qua argument list tới Node child; source của `-e` là code **cố định**. Trong Node versions, cách đánh chỉ số `process.argv` với `-e` cần được kiểm tra theo contract Node đang sử dụng; ví dụ dùng `process.argv[1]` cho argument đầu đi sau source, với các Node versions phổ biến.

### 12.3. execFile khi muốn gọi executable và lấy output nhỏ

~~~javascript
const { execFile } = require("node:child_process");

execFile(process.execPath, ["--version"], { timeout: 5000 }, (err, out) => {
  if (err) {
    process.stderr.write("failed: " + err.message + "\n");
    return;
  }
  process.stdout.write(out);
});
~~~

`execFile` thường **không chạy qua shell mặc định** trên Unix; nó nhận file và danh sách arguments. Nhưng các platform có những quy tắc riêng đối với file `.bat`/`cmd` trên Windows. Nếu cần gọi batch, phải hiểu CMD parser, không ghép input chưa tin cậy để “chạy cho tiện”.

### 12.4. spawn shell:true cần được xem là một bước parse mới

~~~javascript
// KHÔNG dùng khi arguments chứa dữ liệu chưa tin cậy mà không có thiết kế riêng:
// spawn("some-command", [userValue], { shell: true });
~~~

Ngay cả khi API vẫn nhận `args` như một array, `shell: true` có thể đưa dữ liệu qua một shell trung gian. Do khác biệt Node/platform/version, không giả định array được giữ nguyên semantics giống `shell: false`.

### 12.5. Chỉ định executable và working directory

Nếu gọi `spawn("tool", args)`, `PATH` của process có thể chọn một binary khác với điều đã dự kiến. Với workflow quan trọng, chọn absolute executable đã được xác minh hoặc allowlist PATH; dùng `cwd` rõ và `env` đã duyệt. Đây là phòng chống **executable shadowing** độc lập với command-string injection.

### 12.6. Node streams còn cần drain và deadline

Dù dùng `spawn` an toàn hơn về argv, khi `stdout`/`stderr` được đặt là `pipe`, process cha phải đọc cả hai. Nếu bỏ qua một pipe có output lớn, child có thể bị chặn; đặt deadline, giới hạn output và xử lý `error`/`close`. Tách **injection safety** khỏi **process lifecycle safety**.

## 13. Java: ProcessBuilder không mặc định dùng shell

### 13.1. Ưu tiên list argv

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

public class FixedExecutableDemo {
    public static void main(String[] args) throws Exception {
        String javaExe = java.nio.file.Path.of(
            System.getProperty("java.home"), "bin",
            System.getProperty("os.name", "").startsWith("Windows")
                ? "java.exe" : "java"
        ).toString();

        ProcessBuilder builder =
            new ProcessBuilder(List.of(javaExe, "-version"));
        builder.inheritIO();

        Process child = builder.start();
        if (!child.waitFor(10, TimeUnit.SECONDS)) {
            child.destroyForcibly();
            child.waitFor();
            throw new IllegalStateException("child timeout");
        }
        System.out.println("exit=" + child.exitValue());
    }
}
~~~

Ví dụ Java 11+ này không có shell trung gian. Mỗi phần tử của `List` là một argument/element của process launch. `inheritIO()` dùng streams của parent nên không tạo capture pipes cần đọc riêng; dù vậy parent hoặc runner bên ngoài vẫn phải tiêu thụ logs của chính nó.

### 13.2. Khi nào Java lại dùng shell?

~~~java
// MẪU NGUY HIỂM khi commandString nhận dữ liệu chưa tin cậy:
// new ProcessBuilder("sh", "-c", commandString).start();
~~~

Ở đây programmer **tự thêm** `sh -c`; Java chỉ launch executable shell, và shell mới parse `commandString`. Nếu code chỉ cần gọi một tool, thay bằng:

~~~java
// Ví dụ không chạy nếu tool chưa tồn tại:
// new ProcessBuilder("some-tool", "--name", userValue).start();
~~~

### 13.3. Runtime.exec(String) có một khác biệt quan trọng

`Runtime.getRuntime().exec(String)` trong Java **không mặc định gọi shell để parse operators** như `;` hay `|`. Tuy nhiên Java có thể **tokenize** một chuỗi command thành tokens theo cơ chế riêng, khiến spaces/quotes trong paths và arguments khó xử lý đúng; vì vậy ưu tiên `ProcessBuilder(List<String>)` hoặc `exec(String[])` để định nghĩa ranh giới arguments.

Không khẳng định `Runtime.exec(String)` tự tương đương `sh -c` — đó là sai mô hình.

### 13.4. Tránh dựng args có dữ liệu nhạy cảm nếu có lựa chọn

Process argv có thể hiển thị qua process-inspection utilities, crash reports hoặc logs tùy OS và quyền. Nếu một tool hỗ trợ nhận secret qua **stdin, file descriptor, protected file hoặc service identity** theo hợp đồng, ưu tiên cơ chế đó. Dùng `ProcessBuilder.environment()` để giới hạn biến truyền cho child khi phù hợp, nhưng environment cũng có thể lộ qua cùng user/process introspection và debug tools; không coi nó là secret vault.

### 13.5. Java property injection không phải shell injection

`-Dkey=value` định nghĩa **JVM system property**, không phải command shell. Nếu một property cho phép tải code/config/classpath từ vị trí không tin cậy, vẫn có rủi ro ở tầng **runtime/application**, dù không qua `sh -c`. Phân biệt parser nào tiêu thụ dữ liệu và quyền của parser ấy.

## 14. Cấu hình CI, build scripts và template engines

### 14.1. CI “run” là một vùng có thể bị shell parse

Nhiều CI hệ thống nhận một đoạn `run` hoặc script body rồi giao cho sh/Bash/PowerShell. Khi chèn trực tiếp một expression từ event hoặc tên branch vào đoạn source, giá trị dữ liệu có thể trở thành cú pháp lệnh.

~~~yaml
# MÔ TẢ KHÔNG GẮN VỚI MỘT CI VENDOR CỤ THỂ.
# MẪU RỦI RO: thay placeholder từ event vào shell source:
# run: printf "%s\n" {{ untrusted_branch_name }}
~~~

**Hướng tốt:** CI runner chuyển giá trị thành **environment variable hoặc input dữ liệu** rồi script cố định quote variable khi sử dụng. Không biến event text thành một đoạn shell command.

### 14.2. Environment variable không tự giải quyết mọi rủi ro

Giá trị ở `$BRANCH_NAME` được quote khi truyền argv sẽ không tự parse thành shell syntax. Nhưng nếu script dùng `eval "$BRANCH_NAME"`, `sh -c "$BRANCH_NAME"` hoặc dùng tên branch làm executable, rủi ro quay lại. Cần review **toàn bộ đường đi từ input đến sink**.

### 14.3. File cấu hình cần parser, không cần source

Nếu YAML/JSON chứa template interpolation hoặc expression evaluation, xem xét khả năng đoạn cấu hình có thể chạy code ở công cụ đọc nó. “File thuộc repo” không có nghĩa an toàn với Pull Request từ người khác. Kể cả khi parser chỉ xử lý data, nó có thể kích hoạt hành động build/deploy có quyền; cần review và phân quyền các events.

### 14.4. Make, npm scripts và build runners

Make recipes, npm package scripts, Taskfile và nhiều build systems cuối cùng có thể gọi shell. Một biến được đưa vào recipe có thể trải qua **nhiều lượt expansion** (ví dụ tool template trước, shell sau). Tránh ghép text chưa tin cậy trực tiếp vào command source; dùng input files, environment-to-argv truyền an toàn hoặc runner APIs tách executable khỏi arguments nếu hệ hỗ trợ.

### 14.5. Shell lồng nhau làm tăng độ phức tạp

~~~text
CI expression substitution
          |
          v
shell script generated by runner
          |
          v
sh -c / bash -c
          |
          v
tool with its own mini-language/parser
~~~

Quoting cho parser đầu **không tự chứng minh** an toàn cho parser thứ hai hoặc thứ ba. Đối với mỗi lượt parse, xác định ai viết code, ai kiểm soát data, dữ liệu có được chuyển thành code lại không và tool có những quyền gì.

## 15. Secret exposure: không chỉ là command injection

### 15.1. set -x có thể tiết lộ arguments sau expansion

~~~sh
# KHÔNG bật trace trên lệnh chứa secret:
# set -x
# some_tool --token "$API_TOKEN"
# set +x
~~~

Với `set -x`, shell có thể in arguments **sau mở rộng**, gồm token hoặc đường dẫn nhạy cảm, vào stderr/CI logs. Tắt trace ở những đoạn xử lý bí mật, không in nguyên environment và không coi việc redaction tự động của CI là bảo đảm tuyệt đối.

### 15.2. Command arguments, environment và stdin có mức lộ khác nhau

| Cách truyền secret | Lợi ích | Hạn chế/rủi ro |
|---|---|---|
| Command-line argument | Dễ triển khai | Có thể lộ qua process list, diagnostics, logs, audit data. |
| Environment variable | Tránh một số argv logs | Có thể lộ qua debug dumps, child inheritance, process introspection tùy quyền. |
| stdin/pipe riêng | Không xuất hiện nguyên trong argv | Cần protocol, không được echo/log, phải quản lý pipe/lifecycle. |
| File bảo vệ quyền | Phù hợp một số tools | Cần permissions, cleanup, rotation, không nhúng secret vào repo. |
| Secret manager / identity | Quản lý vòng đời và cấp quyền | Vẫn cần chống log/exfiltration và quyền tối thiểu cho process. |

Không có phương pháp nào an toàn tuyệt đối chỉ nhờ **hình thức truyền**. Cần kiểm soát quyền, phạm vi, nơi lưu, thời hạn và công cụ sử dụng secret.

### 15.3. eval làm tăng hậu quả khi credentials đã có sẵn

Một script có token/cloud identity trong environment và chạy `eval` với nội dung không tin cậy cho phép mã được parse dùng **quyền của chính process đó**. Rủi ro không phụ thuộc input có chứa token hay không; quyền có sẵn ở runtime mới là điều nguy hiểm.

### 15.4. Không cố dùng escape để “ẩn” secret

Các cơ chế shell-quote/escape không mã hóa hoặc che giấu secret. Một token được escape vẫn là token có thể hiện trong process arguments hoặc logs. Nếu cần secret, dùng kênh được tool hỗ trợ và không bật command tracing trên đoạn xử lý.

### 15.5. Bảo vệ cả lỗi và output

Tool có thể in request URL, command arguments, environment snippets hoặc exception trace vào stderr khi lỗi. Thu thập diagnostics **có giới hạn**, rà soát thông tin trước khi chia sẻ. Việc tắt `set -x` không bảo đảm log của các tool con không in secret.

## 16. Những trường hợp hiếm khi mã động có thể hợp lý

### 16.1. Source code do người vận hành viết và review

Một hệ automation có thể chạy **script source do tổ chức sở hữu, đã qua review**, nhằm thực hiện một tác vụ quản trị. Trong trường hợp đó, gọi script bằng interpreter thích hợp là hợp lý; nhưng thường vẫn nên lưu thành **file script có version** thay vì tạo source runtime bằng cách ghép chuỗi rồi `eval`.

### 16.2. Những điều kiện tối thiểu trước khi thực thi code động

Nếu bài toán thật sự cần runtime evaluate code:

1. **Nguồn code phải xác định**, đáng tin và có quyền chỉnh sửa giới hạn.
2. Code và dữ liệu nhập **được phân định rõ**; không nối user input vào code template.
3. Có **review, versioning hoặc chữ ký/checksum** tương xứng rủi ro.
4. Execution permissions được hạ thấp đến mức tối thiểu cần thiết.
5. Có deadline, memory/CPU/output limits và cleanup.
6. Secrets/credentials không được cấp nếu không cần.
7. File/network access được kiểm soát bằng OS/container policy khi phù hợp.
8. Có audit về **code identifier/version**, không phải log toàn bộ source có thể chứa secret.
9. Có hành vi fail-closed khi source hoặc inputs không hợp lệ.
10. Có test regression và kiểm tra adverse cases trước khi triển khai.

### 16.3. Sandbox không thể là “quy tắc regex”

Không thể tạo sandbox an toàn cho shell source bằng cách cấm một vài từ như `rm`, `curl` hoặc cấm dấu `;`. Shell có nhiều đường thực hiện side effects qua commands và redirections. Cần **boundary do OS/hypervisor/container/runtime thực thi** nếu chạy mã chưa tin cậy, và ngay cả vậy phải xác minh threat model/escape surface.

### 16.4. Restricted shells không thay thế phân quyền

Một số shell có restricted mode hoặc tùy chọn giới hạn hành vi. Chúng không phải cơ chế cách ly đáng tin cho mọi code không tin cậy, nhất là khi code có thể gọi các chương trình khác. Hãy sử dụng user/service account với quyền tối thiểu, filesystem/OS policies và tách workload khi cần.

### 16.5. Khi business requirement cho phép tùy chỉnh, ưu tiên DSL giới hạn

Nếu người dùng chỉ cần “lọc dữ liệu theo field X”, không cần cung cấp một ô nhập “viết shell code”. Thiết kế một **ngôn ngữ cấu hình nhỏ** có schema rõ, parser chuyên biệt và operations được phép:

~~~text
filter:
  field: status
  operator: equals
  value: success
~~~

Parser dữ liệu chuyển thành logic đã được lập trình trước; nó không diễn giải `value` như shell source. Nếu DSL có expressions, functions hoặc plugin hooks, đánh giá rủi ro của ngôn ngữ đó riêng.

## 17. Mô hình phòng thủ theo nhiều lớp

Không cần một bộ lọc duy nhất “chống injection”. Nên có nhiều rào chắn độc lập:

~~~text
Untrusted input
      |
      v
Schema validation (type, size, enum, path)
      |
      v
Trusted command selection / fixed script source
      |
      v
Separate argv or stdin data channel
      |
      v
Least privilege + controlled cwd/PATH/env
      |
      v
Timeout, stream draining, output limits
      |
      v
Exit-code + output + side-effect validation
      |
      v
Sanitized logs and auditable result
~~~

### 17.1. Điều nào ngăn trực tiếp shell injection?

**Không tạo shell source từ input không tin cậy** và **không bật cơ chế parse lại** ở đoạn chứa data là rào chắn trực tiếp. Các lớp validation, timeout và least privilege giảm khả năng lỗi và hậu quả, nhưng không thay thế rào chắn này.

### 17.2. Least privilege giảm mức độ thiệt hại

Một tool chỉ đọc báo cáo không cần quyền ghi production configs, kết nối cloud privileged API hoặc đọc tất cả secrets trong environment. Khi chạy tool với tài khoản bị giới hạn, kể cả khi xảy ra logic bug, khả năng gây tác động ngoài mục đích sẽ nhỏ hơn.

### 17.3. Executable identity là một phần của trust boundary

Tránh để `PATH` ưu tiên thư mục writable bởi người không tin cậy, hoặc dùng names có thể bị shadow bởi executable giả. Một lời gọi “an toàn argv” vẫn có thể chạy nhầm binary nếu command resolution không được kiểm soát.

### 17.4. Timeout và output cap không thay input validation

Timeout ngăn chờ vô hạn trong nhiều tình huống, nhưng không chứng minh task chưa làm side effect trước khi bị hủy. Output cap tránh OOM nhưng có thể tạo dữ liệu truncated; phải báo rõ trạng thái vượt quota, không parse kết quả như thể đã đầy đủ.

### 17.5. Tính tái hiện giúp kiểm chứng rủi ro

Ghi executable path/version, argv schema đã lọc, working directory, allowlist environment, timeout, exit status và hậu điều kiện. Đừng lưu input secret hoặc raw command source không tin cậy vào log công khai.

## 18. Lựa chọn nhanh theo mục tiêu

| Mục tiêu | Tránh dùng | Ưu tiên |
|---|---|---|
| In string người dùng | `eval "echo $input"` | `printf '%s\n' "$input"`. |
| Chọn một trong ba tác vụ | Ghép tên function rồi `eval` | `case` hoặc allowlist mapping. |
| Chuyển nhiều arguments | Ghép một command string | POSIX `set --` hoặc Bash array `"${args[@]}"`. |
| Đọc config key/value | `eval`, `source` untrusted file | Parser dữ liệu + schema. |
| Python gọi CLI | `subprocess(..., shell=True)` không cần thiết | `subprocess.run([exe, *args], shell=False)`. |
| Node gọi CLI | `exec("tool " + input)` | `spawn(exe, args, {shell:false})`. |
| Java gọi CLI | `ProcessBuilder("sh","-c",dynamic)` | `ProcessBuilder(List<String>)`. |
| PowerShell chạy command | `Invoke-Expression $cmd` | `& $exe @args` hoặc typed cmdlet API. |
| CI nhận event text | Nhúng trực tiếp event vào `run:` | Chuyển thành data/env/arg, script cố định. |
| Template/DSL | `eval` expression tùy ý | Data schema + interpreter giới hạn operation. |
| Thực thi script do tổ chức quản lý | Ghép source từ nhiều strings | File script versioned/reviewed, interpreter cụ thể. |

**Tư duy đúng:** Không phải câu hỏi “Làm sao escape chuỗi để eval an toàn?”, mà là **“Có cần biến chuỗi thành code hay không?”**. Trong phần lớn tác vụ shell automation, câu trả lời là **không**.

## 19. Lab 1 — Phân biệt in dữ liệu với eval trên POSIX sh

**Mục tiêu:** Tận mắt quan sát sự khác nhau giữa **một string argument** và **hai commands được tạo bởi lượt parse thứ hai**. Lab dùng duy nhất `printf` với markers vô hại. Chỉ chạy trên shell/thư mục thử nghiệm, không thay payload thành lệnh ghi/xóa file hoặc lệnh mạng.

### 19.1. Phần A: xử lý như dữ liệu, không có code được tạo

~~~sh
(
    payload='A; printf "SECOND\n"'
    printf 'safe=[%s]\n' "$payload"
)
~~~

Kết quả mong đợi:

~~~text
safe=[A; printf "SECOND\n"]
~~~

Dấu `;`, dấu nháy và `\n` vẫn là ký tự của text. Shell đã phân tích cấu trúc `printf ... "$payload"` trước khi mở rộng giá trị của `payload`.

### 19.2. Phần B: quan sát eval với nội dung **giả, hoàn toàn vô hại**

~~~sh
(
    payload='A; printf "SECOND\n"'
    eval "printf 'first=[%s]\n' $payload"
)
~~~

Kết quả điển hình:

~~~text
first=[A]
SECOND
~~~

**Điều quan sát:** Sau khi `eval` ghép text thành command source, `;` trở thành command separator. `SECOND` là marker từ command thứ hai, không phải dữ liệu được in nguyên như phần A.

**Giới hạn lab:** Đây là mô phỏng có chủ đích với source cố định và marker in text. Không đưa input ngẫu nhiên từ mạng/user vào `eval` để “thử injection”. Một chuỗi khác có thể chứa các thao tác vượt xa việc in marker.

### 19.3. Bài tập suy luận

1. Nếu thay `eval` bằng `printf` có còn command thứ hai không? **Không**.
2. Nếu dùng `eval "$payload"`, chuỗi có tự trở thành dữ liệu an toàn không? **Không**; `eval` vẫn parse source.
3. Nếu đặt đoạn `eval` trong subshell, liệu lệnh sinh ra có thể ghi file không? **Có** nếu quyền cho phép; subshell không phải sandbox.
4. Có nên lọc dấu `;` rồi tiếp tục `eval` không? **Không**; cú pháp shell có nhiều đường tạo side effects.
5. Nguyên tắc sửa triệt để? **Giữ command cố định và truyền data qua arguments hoặc stdin**.

## 20. Lab 2 — Dispatch command qua allowlist, không eval

**Mục tiêu:** Viết chức năng chọn ba thao tác giả lập bằng `case`. Input có metacharacters phải được **in nguyên**, không thể trở thành một command thứ hai.

### 20.1. Script POSIX sh

~~~sh
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'usage: %s ACTION VALUE\n' "$0" >&2
    exit 2
fi

action=$1
value=$2

case "$action" in
    show)
        printf 'show=[%s]\n' "$value"
        ;;
    size)
        bytes=$(printf '%s' "$value" | wc -c)
        printf 'bytes=%s\n' "$bytes"
        ;;
    kind)
        case "$value" in
            *' '*) printf 'contains-space\n' ;;
            *)     printf 'no-space\n' ;;
        esac
        ;;
    *)
        printf 'unknown action\n' >&2
        exit 2
        ;;
esac
~~~

Lưu file như `safe-dispatch.sh` **chỉ trong thư mục lab mới do bạn sở hữu**. Nếu file đã tồn tại, chọn tên khác; không ghi đè file của người khác.

### 20.2. Kiểm tra các input

~~~sh
sh -n ./safe-dispatch.sh
sh ./safe-dispatch.sh show 'A; printf OTHER'
sh ./safe-dispatch.sh size 'A B'
sh ./safe-dispatch.sh kind 'A B'
sh ./safe-dispatch.sh unknown 'value'
~~~

Kết quả dự kiến:

~~~text
show=[A; printf OTHER]
bytes=3
contains-space
unknown action
~~~

Lần cuối trả exit 2 và ghi stderr; ba lần hợp lệ trả exit 0. Chữ `OTHER` trong lần đầu chỉ là **nội dung argument**, không phải output từ một command mới.

### 20.3. Những kiểm tra bổ sung

| Input | Kỳ vọng |
|---|---|
| `show` với text có `;` | In đúng text. |
| `show` với `$(printf OTHER)` trong **single quotes** của caller | Không thực thi substitution. |
| `size` với text có spaces | Đếm bytes, không tách thành nhiều arguments. |
| `kind` với text không có space | `no-space`. |
| Action ngoài allowlist | Exit 2, không gọi action tùy ý. |
| Thiếu hoặc thừa số lượng arguments | Exit 2 từ validation. |

### 20.4. Phân tích ranh giới tin cậy

Code được chọn là ba branches đã viết sẵn. Caller chỉ điều khiển `action` như một enum và `value` như một string. Không tồn tại một bước `eval`, `sh -c "$value"` hoặc ghép source.

### 20.5. Giới hạn của lab

Đây là **logic mô phỏng**, chưa gọi database, API hay tool quan trọng. Khi thay `printf` bằng một chương trình thật, phải validate operations/flags, chọn executable đúng và kiểm tra quyền/cwd/exit status.

## 21. Lab 3 — Python truyền chuỗi trông như command bằng argv

**Mục tiêu:** Quan sát rằng chuỗi chứa `;`, `$()` và spaces được truyền **nguyên vẹn** vào child Python, không qua shell.

### 21.1. Code Python 3

~~~python
import subprocess
import sys

values = [
    "normal",
    "two words",
    "data; printf EXTRA",
    "$(printf NOT_EXECUTED)",
    "quote ' and double-quote \"",
]

child_code = "import sys; print('received=[' + sys.argv[1] + ']')"

for value in values:
    result = subprocess.run(
        [sys.executable, "-c", child_code, value],
        shell=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError("child failed")
    expected = "received=[" + value + "]"
    actual = result.stdout.strip()
    if actual != expected:
        raise AssertionError((expected, actual))
    print("PASS:", repr(value))
~~~

Kết quả:

~~~text
PASS: 'normal'
PASS: 'two words'
PASS: 'data; printf EXTRA'
PASS: '$(printf NOT_EXECUTED)'
PASS: 'quote \' and double-quote "'
~~~

Chi tiết định dạng `repr` có thể khác giữa phiên bản Python ở cách chọn dấu nháy; **assertion quan trọng** là child nhận chính xác chuỗi đầu vào.

### 21.2. Vì sao chọn sys.executable?

Không phụ thuộc việc `python` trên `PATH` trỏ tới interpreter nào; cũng không yêu cầu `shell=True`. Source của `-c` là literal do lab kiểm soát. Nếu lập trình viên nối `value` vào `child_code`, lại xuất hiện **Python code injection** ở tầng interpreter, không phải shell.

### 21.3. Vì sao không chạy ví dụ với shell=True?

Lab muốn khẳng định input **không được coi là command**. Bật `shell=True` làm thay đổi hợp đồng và có thể khiến dữ liệu chứa operators bị xử lý bởi shell. Không cần một exploit thực để chứng minh lựa chọn API đúng.

### 21.4. Một vấn đề độc lập: output có thể lớn

`capture_output=True` giữ output trong RAM; lab chỉ in một dòng ngắn. Khi child sinh dữ liệu lớn, dùng streaming hoặc redirect thích hợp, giới hạn stdout/stderr và quản lý timeout/cancellation.

## 22. Lab 4 — PowerShell script block cố định và typed parameters

**Mục tiêu:** Thấy rõ cách truyền dữ liệu có `;` mà không dùng `Invoke-Expression`.

~~~powershell
$safeDisplay = {
    param([string]$Value)
    Write-Output ('data=[' + $Value + ']')
}

$inputs = @(
    'hello'
    'A; Write-Output NOT_EXECUTED'
    '$(Write-Output NOT_EXECUTED)'
    'two words'
)

foreach ($item in $inputs) {
    & $safeDisplay -Value $item
}
~~~

Output:

~~~text
data=[hello]
data=[A; Write-Output NOT_EXECUTED]
data=[$(Write-Output NOT_EXECUTED)]
data=[two words]
~~~

Đây là một **script block được định nghĩa bằng source cố định**. Các chuỗi input được đặt trong single quotes của PowerShell, không có expansion khi khai báo; chúng được chuyển thành parameter `$Value` và in như text. Không dùng `[scriptblock]::Create($item)` hoặc `Invoke-Expression $item`.

**Bài tập:** Viết `switch` nhận một trong hai action `show` và `len`, từ chối các action khác. Có thể dùng `$Value.Length` để minh họa số UTF-16 code units; không đồng nhất với số Unicode grapheme clusters hoặc bytes.

## 23. Những lỗi thường gặp khi xử lý chuỗi động

### 23.1. “eval "$input" đã có quote nên an toàn”

Quote bảo vệ argument ở lần gọi `eval`, nhưng `eval` vẫn parse nội dung thành source. **Cách sửa:** Không đánh giá input thành code; truyền argv hoặc data.

### 23.2. “Dấu chấm phẩy trong dữ liệu luôn nguy hiểm”

`;` là command separator **khi được parse như source**, nhưng vô hại khi chỉ là một ký tự trong text argument. **Xác định ranh giới parse**, không kết luận dựa vào ký tự đơn lẻ.

### 23.3. “Xóa ký tự ; là chống injection”

Shell còn newline, `&&`, `||`, `$()`, pipes, redirections và nhiều constructs khác. **Giữ dữ liệu ngoài vùng source**.

### 23.4. “Dùng sh -c thay eval sẽ an toàn”

`sh -c` vẫn parse một command string. Process con thường có cùng quyền OS. **Dùng source cố định + positional arguments** hoặc gọi executable trực tiếp.

### 23.5. “sh -c nhận $1 nhưng bị rỗng”

Với `sh -c 'script' name arg1`, `name` là `$0`, `arg1` là `$1`. **Đặt placeholder cho $0** và truyền data đúng vị trí.

### 23.6. “Tôi ghép chuỗi rồi eval để giữ spaces”

Không cần. **Dùng `"$@"` trong POSIX sh, hoặc Bash arrays `"${args[@]}"`** để giữ ranh giới đối số.

### 23.7. “Tên file có spaces làm command bị tách”

Do word splitting khi expansion không quote. **Dùng `"$filename"`** và API argv tách biệt.

### 23.8. “Tên file bắt đầu '-' bị hiểu thành option”

Đây là option injection, khác shell injection. **Dùng `--` nếu tool hỗ trợ** hoặc path prefix phù hợp; kiểm tra contract.

### 23.9. “Đã allowlist executable nhưng caller vẫn truyền --apply”

Chỉ duyệt executable là chưa đủ. **Allowlist operations, flags có side effects và kiểu/giới hạn arguments**.

### 23.10. “Bash eval giúp đọc biến có tên động”

Phần lớn có thể dùng `case`, associative array, hoặc indirect expansion và `printf -v` với tên đã được kiểm soát. **Tránh tạo source text**.

### 23.11. “printf -v cho gán biến động nên luôn an toàn”

Không. Đích gán phải được kiểm soát để tránh thay biến quan trọng hoặc special scope. `printf -v` chỉ tránh một loại parse source.

### 23.12. “Bash indirect expansion giống hệt eval”

`D@@!name}` là tham chiếu gián tiếp, không parse một script đầy đủ. Vẫn cần kiểm soát tên và đích để tránh đọc biến nhạy cảm.

### 23.13. “Tôi source một file .env tải từ API”

`source`/`. file` thực thi shell code. **Dùng parser dữ liệu**, không source file không tin cậy.

### 23.14. “Config chỉ có key=value nên eval toàn file được”

Text trông như assignment vẫn có thể chứa command substitution/commands. **Dùng schema và parser dữ liệu**.

### 23.15. “CI nhúng tên branch vào run script”

Branch/event text có thể bị tác động từ bên ngoài. **Chuyển thành environment hoặc argument data**, dùng script cố định.

### 23.16. “Đưa input qua environment là hết rủi ro”

Nếu script dùng `eval "$BRANCH"` hoặc `sh -c "$BRANCH"`, code injection vẫn có. **Rà toàn bộ đường input đến sink**.

### 23.17. “Invoke-Expression tiện hơn truyền arguments”

Nó làm PowerShell parse chuỗi command mới. **Dùng `& $tool @args` hoặc typed cmdlet parameters**, kiểm soát tên tool.

### 23.18. “ScriptBlock::Create(text) chỉ parse dữ liệu”

Không. Nó tạo **PowerShell source block**. Dùng `ConvertFrom-Json` hoặc parser dữ liệu với text JSON.

### 23.19. “PowerShell & $commandString giống Invoke-Expression”

Không; `&` gọi executable/script block được chọn, không tự phân tách nguyên command text thành cú pháp PowerShell. **Tách executable khỏi arguments**.

### 23.20. “Python shell=False nhưng vẫn nối user vào -c source”

Bạn tránh shell injection nhưng có thể tạo **Python code injection**. Giữ source cố định, truyền text qua `sys.argv` hoặc stdin.

### 23.21. “subprocess.run('tool --flag', shell=False) luôn chia đúng argv”

Không đảm bảo trên mọi OS. **Dùng list `[executable, arg1, ...]`** thay vì một string.

### 23.22. “shlex.quote an toàn cho CMD/PowerShell”

Không. `shlex.quote()` chủ yếu phục vụ POSIX shell token syntax. **Ưu tiên không cần shell** và dùng từng parser đúng contract.

### 23.23. “Node exec chạy được nên không cần spawn”

`exec` dùng shell string và thường gom output vào buffer. **Dùng `spawn` hoặc `execFile`** với executable + argv, và giới hạn output.

### 23.24. “Node spawn có args array nên shell:true vẫn như shell:false”

Không. `shell:true` có thể đưa input qua một shell parser, tùy Node version/OS. **Dùng `shell:false`** khi không cần shell syntax.

### 23.25. “Java Runtime.exec(String) tự gọi /bin/sh”

Không phải mặc định; nó tokenize command string theo cơ chế riêng, không tương đương `sh -c`. **Ưu tiên `ProcessBuilder(List<String>)`**.

### 23.26. “Dùng ProcessBuilder nhưng vẫn chạy sh -c dynamic”

Java đã chủ động tạo shell parse layer. **Gọi executable trực tiếp** và truyền từng argument.

### 23.27. “Absolute executable giải quyết mọi injection”

Giảm executable shadowing nhưng tool vẫn có options, DSL hoặc side effects riêng. **Validate operations và arguments theo contract**.

### 23.28. “Tôi dùng regex blacklist trước khi eval”

Blacklist khó mô hình hóa toàn bộ shell grammar. **Định nghĩa operations cố định**; không đưa mini-shell tùy ý vào UI.

### 23.29. “Đặt eval trong subshell thì filesystem được bảo vệ”

Không. Subshell thường vẫn có cùng UID/permissions. **OS isolation và least privilege** mới giới hạn side effects.

### 23.30. “Timeout chứng minh command chưa thực hiện side effect”

Không. Tool có thể đã làm việc trước khi bị hủy. **Cần idempotency, hậu điều kiện và retry policy**.

### 23.31. “Bỏ shell injection nhưng command vẫn treo”

Có thể do stdout/stderr pipes không được drain, child chờ stdin/EOF hoặc resource khác. **Quản lý process lifecycle riêng**.

### 23.32. “PATH thay đổi làm chạy nhầm binary”

Đây là executable-resolution risk. **Dùng PATH đã kiểm soát hoặc executable tuyệt đối** và xác minh identity/version.

### 23.33. “Bật set -x để debug, token hiện trong CI log”

Shell tracing có thể in expanded arguments. **Tắt trace gần secrets, không log raw environment** và rà logs của child.

### 23.34. “Secret qua environment là không thể đọc”

Sai. Debuggers, dumps và process introspection có thể lộ environment tùy OS và quyền. **Scope secrets tối thiểu**, tránh truyền cho child không cần.

### 23.35. “Tạo DSL nhưng parser cho gọi shell tùy ý”

DSL đã mở lại một code execution surface. **Giới hạn operations, types, side effects và evaluation power**.

### 23.36. “Lỗi chỉ xuất hiện trên PowerShell 5.1, không ở 7”

Khác phiên bản parser/native command passing. **Pin version, test đúng target** và không dùng quoting POSIX thay cho PowerShell.

### 23.37. “Dấu nháy trong user input làm vỡ command”

Thường do đang dựng command string. **Chuyển sang arguments riêng**, không cộng thêm nhiều vòng escaping.

### 23.38. “Output của tool A chắc chắn tin cậy nên có thể eval”

Tool A có thể đọc dữ liệu ngoài. **Treat output as data**; không tự nâng mức tin cậy dựa vào nguồn trung gian.

### 23.39. “Script cố định nên không cần kiểm tra arguments”

Không có shell injection trực tiếp không nghĩa là arguments hợp lệ. **Validate path, enum, số lượng, kích thước và option semantics**.

### 23.40. “Cần eval chỉ để đọc CONFIG_* theo tên”

Thường có thể dùng parser map, associative array hoặc allowlist `case`. **Giữ dữ liệu có cấu trúc**, không biến thành shell source.

## 24. Câu hỏi tự kiểm tra

1. `eval` trong POSIX sh làm gì với các arguments?
2. Vì sao `eval "$input"` vẫn nguy hiểm với input không tin cậy?
3. Quoting trong shell bảo vệ ranh giới nào?
4. Điều gì thay đổi khi dữ liệu được đưa vào parser lần thứ hai?
5. Dấu `;` có tự trở thành command separator khi nằm trong `printf '%s\n' "$value"` không?
6. Khi `sh -c` nhận code cố định và dữ liệu qua `$1`, ai kiểm soát source?
7. Trong `sh -c 'script' name value`, `name` là tham số nào?
8. Chuyển từ `eval` sang `sh -c "$input"` có ngăn code injection không?
9. Khi nào dùng `case` thay vì dựng tên command?
10. Vì sao cần allowlist cả flags, không chỉ executable?
11. `set --` và `"$@"` giúp giữ yếu tố nào của argv?
12. Bash arrays giải quyết vấn đề gì so với một command string?
13. Bash indirect expansion có giống parse shell source bằng `eval` không?
14. Khi dùng `printf -v` với tên biến động, cần validate gì?
15. Vì sao source file `.env` chưa tin cậy có thể nguy hiểm?
16. Loại bỏ `;` khỏi input có đủ chống shell injection không?
17. Một tên file bắt đầu dấu trừ tạo rủi ro gì ngoài shell injection?
18. PowerShell `Invoke-Expression` làm gì với chuỗi?
19. PowerShell `[scriptblock]::Create()` có phải parser JSON không?
20. Dùng `& $exe @args` cần kiểm soát điều gì?
21. Vì sao `shell=False` + Python argv list thường tốt hơn `shell=True`?
22. Python `-c` chứa code cố định khác gì `-c` được nối từ user input?
23. `shlex.quote()` có áp dụng cho mọi shell của mọi OS không?
24. Node.js `exec()` có dùng shell không?
25. Node `spawn(..., {shell:true})` có nên coi giống shell:false không?
26. Java `Runtime.exec(String)` có mặc định chạy `sh -c` không?
27. Khi Java gọi `ProcessBuilder("sh","-c",text)`, parser nào thực thi text?
28. Chọn executable tuyệt đối có loại bỏ mọi rủi ro từ input arguments không?
29. Vì sao CI nhận tên branch/webhook cần coi là dữ liệu chưa tin cậy?
30. Vì sao môi trường chứa credentials làm tăng hậu quả khi có code injection?
31. Tắt `set -x` có bảo đảm child không làm lộ secret không?
32. Subshell có phải sandbox filesystem/network không?
33. Khi nào thực thi mã động có thể được chấp nhận?
34. Một DSL dữ liệu có cho phép gọi shell tùy ý có còn là data-only không?
35. Timeout có chứng minh tool chưa tạo side effects không?
36. Vì sao cần đọc stdout và stderr đồng thời khi dùng pipes capture?
37. Vì sao output cap cần báo trạng thái truncate thay vì âm thầm bỏ dữ liệu?
38. Những lớp bảo vệ nào trực tiếp ngăn command injection, lớp nào chỉ giảm hậu quả?
39. Trong ví dụ `printf 'safe=[%s]\n' "$payload"`, vì sao marker không được chạy?
40. Nguyên tắc quyết định đầu tiên trước mỗi lần muốn dùng `eval` là gì?

## 25. Đáp án gợi ý

1. Nó ghép arguments thành chuỗi shell source rồi parse/thực thi trong shell hiện tại.
2. Vì `eval` parse lại text thành code dù argument ở lần trước đã được quote.
3. Quoting bảo vệ cách shell hiện tại tách/mở rộng arguments; không bảo đảm text miễn parse lần sau.
4. Những ký tự text như `;`, `|`, `$()` có thể trở thành cú pháp có tác động.
5. Không; value được truyền như một argument text cho `printf` và không được parse lại.
6. Source cố định do developer viết; user chỉ cung cấp argument riêng.
7. `name` là `$0`, còn `value` là `$1`.
8. Không; shell con vẫn parse text chưa tin cậy.
9. Khi chỉ chọn một số operations đã được định nghĩa.
10. Vì flags có thể kích hoạt tác động ghi, xóa, triển khai hoặc cấp quyền ngoài ý muốn.
11. Giữ số lượng, thứ tự và nội dung từng argument, kể cả spaces/empty strings.
12. Lưu từng argument như dữ liệu có cấu trúc, tránh phải parse một chuỗi lệnh mới.
13. Không giống parser shell source đầy đủ; vẫn cần kiểm soát tên biến và dữ liệu đích.
14. Tên biến cho phép, scope, loại biến và tránh tên có ý nghĩa đặc biệt.
15. `source`/`dot` thực thi file như shell code, có thể chạy commands và thay shell state.
16. Không; shell có nhiều operators/syntax khác và blacklist dễ làm hỏng dữ liệu hợp lệ.
17. **Option injection**: tool có thể hiểu tên file thành flag.
18. Parse và thực thi text như PowerShell code.
19. Không; nó tạo PowerShell script block từ source string.
20. Kiểm soát executable/script block được gọi, argument list và các flags/permissions.
21. Vì list argv tách executable và dữ liệu, không cần một shell parse command string.
22. Source cố định đã được review; nối user input vào source có thể tạo Python code injection.
23. Không; chủ yếu phục vụ quoting theo POSIX shell token rules, không phải CMD/PowerShell.
24. Có; `child_process.exec` mặc định chạy command string qua shell.
25. Không; `shell:true` tạo parser boundary và hành vi platform-specific.
26. Không; Java có cơ chế tokenize riêng, không tự động gọi POSIX shell.
27. Shell đã được Java launch (ví dụ `sh`) parse text từ `-c`.
28. Không; tool vẫn có option/data language, operations và filesystem side effects.
29. Vì event/branch text có thể do bên ngoài ảnh hưởng, không phải source code đáng tin.
30. Mã được thực thi có thể dùng quyền và secret đang có của process, dù input không chứa secret.
31. Không; child/logger/tool khác có thể in secret hoặc environment vào log.
32. Không; subshell vẫn có thể truy cập filesystem/network dưới cùng quyền.
33. Khi source đến từ nguồn kiểm soát/review, có nhu cầu thật, quyền tối thiểu, giới hạn tài nguyên và audit.
34. Không; đây là một execution surface cần threat model và sandbox thích hợp.
35. Không; side effects có thể đã xảy ra trước timeout, nên retry cần idempotency.
36. Pipe có dung lượng hữu hạn; bỏ đọc một trong hai có thể làm child bị block ghi output.
37. Vì output thiếu bytes có thể làm parser/hậu điều kiện sai; phải coi là trạng thái thất bại hoặc dữ liệu không đầy đủ.
38. Tách data khỏi code/không parse lại là phòng ngừa trực tiếp; least privilege, quotas, timeout giảm hậu quả.
39. Bởi shell parse một lần; nội dung `$payload` được quote làm data argument và không có lượt eval thứ hai.
40. **Có thể biểu diễn yêu cầu bằng lệnh cố định, argv, stdin, case hoặc parser dữ liệu thay vì eval không?**

## 26. Checklist thiết kế và kiểm tra bảo mật

| Câu hỏi | Hành động nên làm |
|---|---|
| **Input đến từ đâu?** | Xác định user, network, file, config, CI event, tool output và trust level. |
| **Có dữ liệu bị nhúng vào source code không?** | Thay bằng argv, stdin hoặc parser dữ liệu. |
| **Có dùng `eval` không?** | Kiểm tra lý do thật; ưu tiên loại bỏ. |
| **Có dùng `sh -c` hoặc `bash -c` không?** | Giữ source literal cố định; truyền data qua `$1`, `$2`... |
| **Có dùng `Invoke-Expression` không?** | Thay bằng `&` với arguments hoặc typed cmdlet parameters. |
| **Có tạo script block từ input?** | Không `ScriptBlock::Create` với text chưa tin cậy. |
| **Python có `shell=True` không?** | Nếu không cần shell syntax, dùng `shell=False` + list argv. |
| **Node có `exec()` hoặc `shell:true` không?** | Dùng `spawn`/`execFile` với args riêng và shell:false. |
| **Java có dựng command string không?** | Ưu tiên `ProcessBuilder(List<String>)`, không tự thêm `sh -c`. |
| **PowerShell `& $exe` có thể gọi tool nào?** | Pin/allowlist executable path và arguments. |
| **Có command/operation allowlist?** | Không cho caller gửi nguyên câu lệnh tùy ý. |
| **Flags nhạy cảm có bị lộ cho caller?** | Khóa các flags ghi/xóa/apply/deploy theo quyền chức năng. |
| **Đã validate type và length?** | Enum, số nguyên, range, path, số lượng arguments, output cap. |
| **Tên file có thể bắt đầu dấu - không?** | Dùng `--` khi tool hỗ trợ hoặc safe pathname. |
| **Có dùng dynamic variable names không?** | Map/case hoặc allowlist tên biến; tránh eval. |
| **Có source file config không tin cậy?** | Dùng data parser + schema, không source. |
| **Có nested parser/template layers?** | Xác định mọi bước parse và data-to-code chuyển tiếp. |
| **CI runner có chèn text event vào run block?** | Chuyển qua env/input data và quote khi dùng. |
| **PATH có chứa thư mục không tin cậy?** | Dùng executable absolute/validated PATH. |
| **Có user/service identity quyền quá rộng?** | Hạ quyền process, tách credentials. |
| **Có secret trong argv/logs/tracing?** | Chọn kênh truyền được tool hỗ trợ, tắt `set -x` ở đoạn nhạy cảm. |
| **Có truyền inherited environment toàn bộ?** | Child environment allowlist khi có thể, không cấp dư secrets. |
| **Có dừng process đúng khi timeout?** | Quản lý terminate/kill/reap owned process, readers và descendants. |
| **Có drain stdout/stderr khi capture?** | Đọc đồng thời hoặc redirect; tránh bế tắc pipe. |
| **Output có thể vô hạn không?** | Streaming/cap/quota và báo trạng thái truncated rõ ràng. |
| **Exit code có được kiểm tra?** | Dùng status theo contract; không chỉ dựa vào “không có exception”. |
| **Có hậu điều kiện phải xác minh?** | Kiểm tra đúng output schema/file/side effect theo mục tiêu. |
| **Khi retry có an toàn không?** | Xác minh idempotency, timeout không chứng minh task chưa làm gì. |
| **Có lệnh debug nguy hiểm trong script?** | Không log raw source, environment hoặc tokens. |
| **Lab dùng dữ liệu giả/child sở hữu?** | Không thử injection bằng lệnh tác động máy thật. |
| **Code dynamic có được review/versioned không?** | Nếu thật sự cần, áp dụng source trust, least privilege, audit và isolation. |

### 26.1. Pseudocode mô hình lời gọi command an toàn

~~~text
function runApprovedTool(operation, untrustedInput):
    validate operation in allowed_operations
    validate type and size of untrustedInput
    executable = trusted_tool_for(operation)
    args = build_arguments_from_structured_data(operation, untrustedInput)
    child_env = least_privileged_environment()
    result = launch(executable, args,
                    shell=false,
                    cwd=approved_directory,
                    env=child_env,
                    timeout=finite_deadline,
                    stdout=bounded_consumer,
                    stderr=bounded_consumer)
    validate exit_status and output_schema and side_effects
    return sanitized_result
~~~

Đây là **pseudocode**, không phải cú pháp thực thi trong Bash hoặc PowerShell. Mục tiêu là bảo đảm executable/source nằm dưới quyền kiểm soát, data được truyền tách biệt và kết quả được kiểm chứng.

### 26.2. Bảng quyết định một câu

| Nếu bạn cần... | Câu trả lời ưu tiên |
|---|---|
| In một string | `printf '%s\n' "$text"`. |
| Gọi lệnh đã biết với arguments | Executable cố định + argv. |
| Chọn một operation | `case`/`switch` hoặc mapping allowlist. |
| Lưu nhiều arguments | Bash array hoặc POSIX `set --`. |
| Đọc cấu hình | Parser dữ liệu + validation. |
| Gửi payload lớn | stdin/stream API theo protocol. |
| Chạy script do tổ chức sở hữu | File script versioned, interpreter rõ, review, least privilege. |
| Cho user tùy chỉnh bộ lọc | DSL có grammar và operations giới hạn. |
| Chạy mã do user tự viết | Phải có sandbox/threat model chuyên biệt; không xem shell escape là sandbox. |

**Nguyên tắc cuối của checklist:** Một command string có thể thuận tiện cho demo, nhưng thường là lựa chọn sai khi dữ liệu bắt đầu đến từ người dùng hoặc hệ thống bên ngoài.

## 27. Tài liệu tham khảo và ranh giới áp dụng

Các tài liệu dưới đây mô tả cơ chế ngôn ngữ/runtime hoặc hướng dẫn phòng ngừa. Đọc theo **phiên bản OS, shell và runtime đang dùng**; không giả định PowerShell, Bash và Windows CMD có cùng cú pháp quoting.

- [POSIX — eval utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/eval.html): `eval` ghép arguments và thực thi kết quả bằng shell parser.
- [POSIX — Shell Command Language](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html): parameter expansion, word splitting, quoting, commands, functions và redirections.
- [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): `eval`, `.` và các shell builtins.
- [GNU Bash Manual — Shell Parameter Expansion](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameter-Expansion.html): indirection `D@@!name}` và quy tắc mở rộng tham số.
- [GNU Bash Manual — Bash Builtins](https://www.gnu.org/software/bash/manual/html_node/Bash-Builtins.html): `printf -v` và những builtins riêng của Bash.
- [Microsoft Learn — Invoke-Expression](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/invoke-expression): mô tả cmdlet và cảnh báo về việc thực thi chuỗi.
- [Microsoft Learn — about_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_operators): call operator `&`, splatting và các operators liên quan.
- [Microsoft Learn — about_Script_Blocks](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_script_blocks): script blocks, parameters và cách gọi.
- [Python Standard Library — subprocess](https://docs.python.org/3/library/subprocess.html): `shell=True`, argv, `run`, `Popen`, timeout, pipes.
- [Python Standard Library — shlex](https://docs.python.org/3/library/shlex.html): `shlex.quote` và giới hạn liên quan POSIX shells.
- [Node.js — Child process](https://nodejs.org/api/child_process.html): `exec`, `execFile`, `spawn`, shell option và stdout/stderr.
- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): tạo process bằng executable và argv, environment, working directory, I/O.
- [Java SE — Runtime.exec](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.html): cơ chế tạo process từ string hoặc string array.
- [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): tách command khỏi data, tránh shell, parameterization, validation và least privilege.

### 27.1. Cần kiểm chứng những gì theo phiên bản?

| Bề mặt | Điểm khác biệt có thể ảnh hưởng kết luận |
|---|---|
| `/bin/sh` | Implementation thực tế, POSIX edition, startup mode, extensions. |
| Bash | Version, associative arrays, `printf -v`, environment và enabled options. |
| PowerShell | Windows PowerShell 5.1 vs PowerShell 7+, native argument handling, execution policy. |
| Python | Phiên bản `subprocess`, OS-specific shell selection, decoding và timeout behavior. |
| Node.js | `child_process` API, `shell:true` behavior, handling batch files trên Windows. |
| Java | JDK version, launcher location, OS process creation và stream lifecycle. |
| CI/build tools | Cơ chế template expansion, run shell, secret scopes, source của event data. |

### 27.2. Không nhầm kỹ thuật phòng ngừa với kiểm chứng học thuật hoàn tất

Các labs chỉ dùng text giả để minh họa parser boundary. Với hệ thật, cần security review theo threat model, kiểm thử phiên bản, permissions, command resolution, input schema, secret management và cách tool đích diễn giải arguments. **Một bài học code đúng về argv không chứng minh cả ứng dụng đã hoàn toàn miễn nhiễm injection.**

## 28. Tổng kết

**Vấn đề của `eval` không nằm ở ký tự `;`, dấu nháy hay khoảng trắng tự chúng. Vấn đề nằm ở việc biến nội dung dữ liệu thành source code cho một parser thực thi.** Một lần quote tốt chỉ bảo vệ lần parse hiện tại; khi chương trình tự tạo lượt parse mới, dữ liệu có thể trở thành commands, redirections hoặc expansions.

~~~text
Input chưa tin cậy
       |
       +----> eval / sh -c dynamic / Invoke-Expression / shell:true
       |                               |
       |                               v
       |                         Parse như mã lệnh
       |                               |
       |                               v
       |                        Rủi ro code execution
       |
       +----> Validate schema, type, size và operation
                                       |
                                       v
                             Lệnh/source cố định
                                       |
                                       v
                                argv hoặc stdin
                                       |
                                       v
                              Chạy với quyền tối thiểu
                                       |
                                       v
                            Kiểm tra mã thoát/kết quả
~~~

Trong POSIX shell, ưu tiên `case` và `"$@"`; trong Bash, dùng arrays hoặc map khi cần dữ liệu có cấu trúc. Với PowerShell, ưu tiên `& $exe @args` và typed parameters thay vì `Invoke-Expression`. Trong Python, Node.js và Java, chọn API **executable + argv**, không ghép một command string để nhờ shell xử lý.

Khi một công việc thật sự cần thực thi source động, phải xem source đó là **code có quyền**, không phải data vô hại: chỉ nhận từ nguồn có kiểm soát, review/version, giới hạn quyền và tài nguyên, kiểm soát secret, timeout, logs và isolation. Không một blacklist hoặc câu lệnh escape nào thay thế được thiết kế ranh giới tin cậy.

**Ghi nhớ cuối bài:** **Đừng hỏi “escape thế nào để eval được dữ liệu từ ngoài?”. Hãy hỏi “có cần eval không?” — nếu không, cố định lệnh, truyền dữ liệu qua argv hoặc stdin và chỉ cho phép những thao tác đã được định nghĩa.**
