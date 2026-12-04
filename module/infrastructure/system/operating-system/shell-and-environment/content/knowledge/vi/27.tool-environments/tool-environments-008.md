# Tệp .env và yêu cầu có thành phần đọc cấu hình

Bạn tạo một tệp tên `.env` ở thư mục dự án:

~~~dotenv
APP_PORT=8080
APP_MODE=development
LOG_LEVEL=info
~~~

Nhưng khi mở terminal rồi chạy:

~~~bash
printf '%s\n' "${APP_PORT-<unset>}"
~~~

kết quả lại là `<unset>`. Lý do không nhất thiết là file sai hoặc hệ điều hành thiếu quyền: **tệp `.env` không tự biến thành environment variables chỉ vì nó tồn tại**. Phải có **một thành phần chủ động đọc, phân tích và áp dụng cấu hình** — ví dụ thư viện dotenv, tùy chọn của runtime, framework, container launcher hoặc một bước riêng trong shell script.

Bài **“Tệp .env và yêu cầu có thành phần đọc cấu hình”** thuộc chương **Môi trường công cụ** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module giúp người học làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và mã thoát; viết script, kiểm soát tiến trình, cấu hình `PATH` và phân biệt Bash với PowerShell. Ở đây, trọng tâm là **đường đi của cấu hình từ file đến đúng process**: tệp chứa bytes → parser/loader → environment hoặc object cấu hình → ứng dụng dùng giá trị đó.

> **Nguyên tắc nền tảng:** `.env` không phải một tiêu chuẩn hệ điều hành phổ quát và không tự động được Bash, CMD, PowerShell hay mọi ứng dụng nạp. Cú pháp, thứ tự ưu tiên và cách biến trở thành environment variables phụ thuộc **thành phần đọc cụ thể**. Không dùng `source .env` hoặc tự viết một parser bằng cách split dấu `=` cho mọi loại `.env`, nhất là khi file đến từ nguồn không tin cậy.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích `.env` là một quy ước cấu hình dạng text, không phải tính năng tự động của hệ điều hành.
- Phân biệt **configuration file**, **process environment**, **shell variable**, **exported variable** và **application settings object**.
- Vẽ luồng dữ liệu: tệp `.env` → parser/loader → process → child process.
- Xác định chính xác **ai** nạp `.env`: shell, runtime, thư viện, framework, Compose/container launcher hay script.
- Phân biệt cú pháp thường gặp trong dotenv với cú pháp shell; nhận diện các điểm không portable.
- Giải thích vì sao `VAR=value` trong file không tự xuất hiện khi gọi `env` hoặc `$env:VAR`.
- Hiểu scope một process và cơ chế child process kế thừa environment khi được tạo.
- Giải thích vì sao chương trình con không thể trực tiếp cập nhật environment của parent process đã chạy.
- Phân biệt việc **nạp biến vào process environment** và việc **đọc file thành một object cấu hình**.
- Kiểm tra `cwd`, đường dẫn file, tên file ẩn và các quy tắc tự tìm file của loader.
- Hiểu thứ tự ưu tiên giữa environment hiện có, tệp `.env`, tham số CLI, cấu hình mặc định và secret manager.
- Sử dụng Python `python-dotenv` và Node.js `dotenv` đúng khi dependency được cài đặt.
- Hiểu phạm vi hỗ trợ của tùy chọn native `--env-file` trên các runtime có phiên bản thích hợp.
- Phân biệt Docker Compose `.env` để interpolation với `env_file` chuyển biến vào container.
- Phân biệt cách nạp biến bằng CMD, PowerShell và shell POSIX, không trộn cú pháp của chúng.
- Tránh các lỗi quoting, spaces, `#`, `$`, expansion, line endings và encoding.
- Không để lộ secrets qua Git, log, process environment, crash reports hoặc pipeline CI.
- Xây cách kiểm tra cấu hình an toàn không in nguyên giá trị nhạy cảm.
- Thực hành tự xác định loader, kiểm tra biến thiếu, fallback, boolean/numeric types và lỗi cấu hình.
- Chẩn đoán các lỗi “file có nhưng app không đọc”, “loader đã chạy nhưng thiếu biến”, “env đổi mà app chưa nhận”.
- Hoàn thành các tình huống thực hành, bài tập có đáp án và checklist.

## 2. Bốn tầng khác nhau cần phân biệt

~~~mermaid
flowchart LR
    A["Tệp .env trên filesystem"] -->|"parser đọc bytes/text"| B["Loader hoặc config library"]
    B -->|"áp dụng tùy API"| C["Environment của process"]
    B -->|"hoặc"| D["Object cấu hình trong bộ nhớ"]
    C --> E["Ứng dụng đọc biến"]
    C --> F["Child process kế thừa khi được tạo"]
    D --> E
~~~

| Tầng | Đó là gì? | Ví dụ |
| --- | --- | --- |
| **Tệp `.env`** | Văn bản lưu các cặp cấu hình theo quy ước loader | `APP_PORT=8080` |
| **Parser/loader** | Code đọc file và diễn giải cú pháp cụ thể | `python-dotenv`, `dotenv`, runtime option |
| **Process environment** | Tập biến của một process do OS/runtime cung cấp | `process.env.APP_PORT`, `os.environ['APP_PORT']` |
| **Application config** | Giá trị đã được kiểm tra/chuyển kiểu cho logic nghiệp vụ | `port: 8080` là integer |

Hai câu hỏi phải tách:

1. **File đã được đọc chưa?** Một chương trình có thể chưa bao giờ mở `.env`.
2. **Giá trị đọc xong đã đi đâu?** Loader có thể đặt vào environment **của process hiện tại**, hoặc trả về một dictionary/object **mà không sửa process environment**.

Không thể kết luận file được nạp chỉ vì nó có mặt ở project root. Cũng không thể kết luận file chưa được nạp chỉ vì **terminal cha** không hiện giá trị mà application child đang dùng.

## 3. `.env` là quy ước, không phải một chuẩn cú pháp duy nhất

Tệp `.env` thường là văn bản các dòng dạng:

~~~dotenv
APP_NAME=sample-service
APP_HOST=127.0.0.1
APP_PORT=8080
LOG_LEVEL=info
FEATURE_ENABLED=false
~~~

Nhưng **không có một đặc tả dotenv toàn cầu** bắt buộc mọi parser tương thích hoàn toàn. Một số loader:

- Chấp nhận spaces xung quanh dấu `=`; loader khác có quy tắc chặt hơn.
- Hỗ trợ quoted values với dấu `"` hoặc `'` theo cách riêng.
- Xử lý chú thích `#` sau giá trị khác nhau.
- Có thể hiểu escaped newline `\n` trong double-quoted value.
- Có thể hỗ trợ `export KEY=value` hoặc không.
- Có thể mở rộng `${OTHER_VAR}` hoặc giữ nó như chuỗi literal.
- Xử lý biến trùng tên, file nhiều lớp, BOM/CRLF và override khác nhau.

### Ví dụ đơn giản và dễ tái hiện

~~~dotenv
APP_MODE=development
APP_PORT=8080
LOG_LEVEL=debug
~~~

Các dòng ở trên tránh phần lớn cú pháp mơ hồ: mỗi dòng có một key và một value dạng text đơn giản. Với các giá trị phức tạp như URL có query string, whitespace, dấu `#`, quote, backslash hoặc nhiều dòng, **đọc tài liệu của loader đang sử dụng**, không tự suy từ tên phần mở rộng.

## 4. Tên tệp `.env` không có ý nghĩa đặc biệt với shell

Bash không có quy tắc “mỗi khi `cd` vào folder thì đọc `.env`”. CMD không có cơ chế tự biến mọi dòng trong file thành `%VAR%`, và PowerShell không tự tạo `$env:VAR` khi thấy tệp tên `.env`.

~~~bash
ls -la -- .env
printf 'APP_MODE=%s\n' "${APP_MODE-<unset>}"
~~~

Lệnh đầu xem file có tồn tại; lệnh sau đọc **environment/shell state hiện tại**. Hai hành động độc lập.

Trong PowerShell:

~~~powershell
Test-Path -LiteralPath '.env'
$env:APP_MODE
~~~

`Test-Path` thành công chỉ xác nhận path theo provider và quyền hiện tại. Nó không làm `$env:APP_MODE` có giá trị.

### File bắt đầu bằng dấu chấm có phải “magic” không?

Trên Unix-like, tên file bắt đầu bằng dấu `.` thường bị các công cụ liệt kê mặc định ẩn khỏi view, nhưng đó chủ yếu là quy ước hiển thị. `.env` không trở thành một kho secrets được mã hóa, không được kernel tự nạp và không tự bị Git bỏ qua.

## 5. Shell variable không đồng nghĩa exported environment variable

Trong Bash:

~~~bash
APP_MODE=development
printf 'In shell: %s\n' "$APP_MODE"
~~~

`APP_MODE` là một biến của shell hiện tại. Nếu biến chưa được export, một process con thường **không nhận biến mới đó qua environment**.

~~~bash
APP_MODE=development
bash -c 'printf "In child: %s\n" "${APP_MODE-<unset>}"'
~~~

Để chuyển giá trị vào environment được child kế thừa:

~~~bash
export APP_MODE=development
bash -c 'printf "In child: %s\n" "$APP_MODE"'
~~~

### Assignment trước command có scope khác

~~~bash
APP_MODE=development my-app
~~~

Trong shell phù hợp, assignment đứng trước executable áp dụng cho environment của command đó, thay vì yêu cầu người dùng sửa cấu hình đăng nhập toàn hệ thống.

**Điểm mấu chốt:** Dòng `APP_MODE=development` nằm trong `.env` chỉ là **text trên đĩa** cho đến khi một component đọc và áp dụng nó. Một chương trình có loader có thể tạo environment riêng dù shell cha chưa export biến đó.

## 6. Environment đi từ parent sang child theo một chiều khi tạo process

~~~mermaid
flowchart TD
    P["Terminal shell: APP_MODE=production"] -->|"Khởi tạo environment cho child"| C["App process"]
    C -->|"Loader đọc .env và sửa environment của app"| C2["App sees APP_MODE=development nếu override được cho phép"]
    C2 -->|"Tạo child kế thừa môi trường mới"| G["Child tool may see development"]
    C2 -. "Không cập nhật ngược trực tiếp" .-> P
~~~

Ví dụ Python hoặc Node.js có thể nạp `.env` vào **environment của chính process ứng dụng**. Điều này không làm terminal cha tự cập nhật biến:

~~~text
Parent shell  ──spawn──>  application
                               │
                               ├─ load .env into own environment
                               └─ spawn child with resulting environment
~~~

Khi application kết thúc, changes đối với environment **trong process đó** không được “trả về” để sửa parent shell đang tồn tại.

### Vì sao chạy app thấy đúng nhưng kiểm tra terminal lại rỗng?

~~~bash
python app.py
printf '%s\n' "${APP_MODE-<unset>}"
~~~

Nếu `app.py` gọi dotenv loader trong process Python, nó có thể dùng `APP_MODE` nhưng dòng `printf` sau đó trong terminal vẫn rỗng. Đây có thể là **hành vi hoàn toàn đúng**, không phải loader bị lỗi.

## 7. Environment values thường là chuỗi, không phải kiểu dữ liệu nghiệp vụ

Ví dụ:

~~~dotenv
APP_PORT=8080
FEATURE_ENABLED=false
REQUEST_TIMEOUT_SECONDS=5.5
~~~

Loader đưa chúng vào environment dưới dạng **strings** (theo API của runtime). Đừng suy:

- `APP_PORT` tự là integer.
- `FEATURE_ENABLED=false` tự là Boolean false.
- `REQUEST_TIMEOUT_SECONDS` tự là decimal number.
- `EMPTY_VALUE=` tự đồng nghĩa với biến chưa được thiết lập.
- `NULL_VALUE=null` tự là null của JSON.

### Trường hợp Boolean rất dễ sai

Trong Python:

~~~python
raw = "false"
print(bool(raw))  # True: non-empty string
~~~

Trong JavaScript:

~~~javascript
console.log(Boolean("false")); // true: non-empty string
~~~

Đúng hơn là parse theo schema:

~~~python
raw = "false"
enabled = raw.strip().lower() == "true"
~~~

Nếu ứng dụng chỉ chấp nhận `true`/`false`, nên **validate** và báo lỗi với giá trị khác, thay vì mặc định mọi giá trị không phải true đều thành false.

## 8. Một cấu hình có nhiều nguồn và phải có thứ tự ưu tiên

Một ứng dụng có thể đọc:

1. Giá trị mặc định trong code.
2. Tệp `.env`.
3. Biến môi trường có sẵn do OS/launcher/CI/container truyền.
4. Tham số dòng lệnh.
5. Secret store hoặc remote configuration service.

**Không có một thứ tự ưu tiên mặc định dùng cho mọi ứng dụng.** Một số loader mặc định **không overwrite** biến đã tồn tại; loader khác cho phép `override`; framework có thể tự định nghĩa thứ tự giữa `.env.local`, `.env.production` hoặc các file khác.

### Ví dụ xung đột

Tệp `.env`:

~~~dotenv
APP_MODE=development
~~~

Environment do launcher đặt:

~~~bash
APP_MODE=production my-app
~~~

Nếu loader **không override** existing variables, app thấy `production`. Nếu loader được cấu hình **override**, app có thể thấy `development`. Đây là hai kết quả khác nhau do **chính sách loader**.

### Hãy viết precedence thành tài liệu

Ví dụ một hợp đồng có chủ đích:

~~~text
CLI flags > variables do deployment inject > optional local .env > application defaults
~~~

Hợp đồng trên là **quyết định thiết kế của ứng dụng**, không phải luật chung của dotenv. Đừng dự đoán từ tên file một cách tự động.

## 9. File được tìm ở đâu? CWD, project root và script directory

Một loader được cấu hình đọc `.env` bằng relative path có thể sử dụng:

- **Current working directory** của process.
- Thư mục của script/module.
- Thư mục project được framework xác định.
- Một vòng tìm file đi lên thư mục cha.
- Absolute path được truyền vào API/CLI.

Ví dụ:

~~~text
Project: /srv/app
  .env
  src/main.py

Caller working directory: /tmp
Command: python /srv/app/src/main.py
~~~

Nếu loader tìm `.env` từ `/tmp`, nó có thể **không thấy file** trong `/srv/app`. Một loader khác tự tìm theo script path có thể thấy. Cần kiểm tra cách loader cụ thể quyết định file location.

### Mẫu tránh phụ thuộc CWD khi bạn kiểm soát code

Trong Python:

~~~python
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
dotenv_file = project_root / ".env"
~~~

Đây là cách xây path minh họa khi `main.py` nằm trong `src`. Nó không tự nạp file; phải truyền `dotenv_file` cho loader sau khi đã xác minh root thật sự của dự án.

### Quy tắc chẩn đoán

Trước khi nghi “đọc file không được”, xác định **absolute file path mà loader đang thực sự mở**, không chỉ file mà developer đang nhìn thấy trong editor.

## 10. Loader có thể nạp environment hoặc trả dictionary

Hai mô hình phổ biến:

~~~text
A. .env → parser → mutate process environment
B. .env → parser → config object → app uses object
~~~

Với mô hình A, app dùng API `process.env`/`os.environ`/`$env:...`. Với mô hình B, app dùng một object riêng như `config["APP_PORT"]`, và environment process có thể **không thay đổi**.

### Vì sao phân biệt quan trọng?

- Một module khác gọi `os.getenv` chỉ thấy giá trị trong process environment, không tự thấy dictionary riêng.
- Một child executable chỉ kế thừa environment mà parent cung cấp, không tự nhận object cấu hình của thư viện.
- Kiểm tra `env` không đủ để biết app có đọc file thành config object hay chưa.
- Giữ config object riêng có thể giúp kiểm tra schema và giảm phụ thuộc global mutable environment, nhưng phải chủ động truyền nó cho các thành phần dùng cấu hình.

**Đừng kết luận từ tên hàm `load_config`**; xem nó có cập nhật environment hay chỉ trả dữ liệu.

## 11. Giá trị trống, biến không tồn tại và fallback

Ba tình huống khác nhau:

~~~dotenv
APP_NAME=demo
EMPTY_NOTE=
# OPTIONAL_TOKEN không được khai báo
~~~

| Tình huống | Ý nghĩa theo mô hình thường gặp |
| --- | --- |
| Key có nonempty value | Value string |
| Key có dấu `=` nhưng value rỗng | Empty string |
| Key không được khai báo trong file | Missing trong file (nhưng có thể tồn tại ở environment khác) |

Trong Bash:

~~~bash
printf 'unset or empty fallback: %s\n' "${EMPTY_NOTE:-default}"
printf 'unset only fallback: %s\n' "${EMPTY_NOTE-default}"
~~~

Dấu `:-` sử dụng fallback khi biến **unset hoặc rỗng**; dấu `-` chỉ fallback khi **unset**. Điều này là cú pháp **Bash/POSIX shell**, không đồng nghĩa parser dotenv dùng cùng biểu thức.

### Tại sao quan trọng?

Một ứng dụng có thể cho phép empty string nhằm **tắt một feature tùy chọn**, nhưng coi missing configuration là lỗi. Nếu parser gộp hai trạng thái, logic có thể sai.

## 12. Dấu cách trong giá trị và dấu nháy

Giả sử bạn muốn một thông điệp chứa dấu cách:

~~~dotenv
WELCOME_MESSAGE="Hello from local development"
~~~

Nhiều dotenv parsers chấp nhận dấu nháy quanh value; nhưng việc **bỏ dấu nháy**, escape characters và trailing spaces cần được kiểm chứng theo thư viện.

### Cảnh báo với giá trị không có nháy

~~~dotenv
WELCOME_MESSAGE=Hello from local development
~~~

Một số dotenv parsers có thể chấp nhận phần text sau `=` là value, trong khi Bash **không coi đây là assignment đơn giản tương đương** nếu bạn cố dùng `source`. Trong Bash, cú pháp trên có thể được hiểu theo cơ chế shell assignment + command execution, dẫn đến lỗi hoặc tác dụng không mong muốn.

### Dùng value đơn giản khi có thể

~~~dotenv
APP_MODE=development
APP_PORT=8080
CACHE_ENABLED=true
~~~

Các value này dễ đọc, nhưng **vẫn là chuỗi**. Nếu một file cần nhiều dòng text, ký tự escape hoặc placeholders phức tạp, có thể chọn một format có đặc tả rõ hơn như TOML/JSON/YAML với parser đúng và validation.

## 13. `#`, chú thích và dấu `=` trong value

Một số ví dụ thường gặp:

~~~dotenv
# Comment line
APP_LABEL=demo
PUBLIC_URL=https://example.invalid/search?q=one&sort=two
GREETING="Hello #team"
~~~

### Không tự áp quy tắc “cắt ở dấu #”

Một parser có thể coi `#` sau whitespace là inline comment, parser khác xử lý khác tùy quoted/unquoted context. Nếu value thực sự có `#` như fragment URL hoặc password, phải **quote/escape đúng theo loader**.

Dấu `=` cũng có thể xuất hiện trong value, ví dụ một URL có query hoặc một chuỗi dạng `key=value`. Một parser tự viết bằng:

~~~text
split('=') rồi lấy đúng phần thứ hai
~~~

sẽ làm mất nội dung sau dấu `=` thứ hai. Nếu phải tự xây parser, cần xử lý đúng lexical grammar, newline, quoting và comments; với môi trường production, **dùng thư viện được bảo trì** thay vì vài dòng split/regex.

### Không coi ký tự đặc biệt là lệnh khi đọc bằng parser dữ liệu

Một dotenv parser bình thường đọc giá trị như **data**, không nhất thiết thực hiện command substitution. Trong shell, `$()`, `;`, `&`, quote và redirect có ý nghĩa **cú pháp lệnh**. Trộn hai cách hiểu làm tăng nguy cơ bug và thực thi ngoài ý muốn.

## 14. Nội suy biến: `${VAR}` không tự hoạt động trong mọi dotenv

Giả sử:

~~~dotenv
BASE_URL=https://example.invalid
API_URL=${BASE_URL}/api
~~~

Một số thư viện hỗ trợ expansion với cú pháp kiểu `${BASE_URL}`; thư viện khác giữ nguyên text literal `${BASE_URL}/api`. Một số framework có thêm biến thể fallback, escaping hoặc cách xét precedence giữa environment hiện tại và file.

### Không đánh đồng với shell expansion

Trong Bash:

~~~bash
BASE_URL=https://example.invalid
API_URL="${BASE_URL}/api"
~~~

đây là shell parameter expansion **khi lệnh được phân tích**. Nhưng cùng chuỗi `${BASE_URL}` trong `.env` chỉ được expand nếu **loader** hỗ trợ và được cấu hình phù hợp.

Trong PowerShell:

~~~powershell
$env:BASE_URL = 'https://example.invalid'
$apiUrl = "$($env:BASE_URL)/api"
~~~

đây là PowerShell string interpolation, không phải dotenv grammar.

### Thiết kế bền hơn

Nếu một value cần được tính từ value khác, cân nhắc tính **sau khi đã parse** và validate cấu hình bằng code ứng dụng. Điều đó giúp hạn chế sự khác nhau giữa loaders và bảo đảm URL không bị ghép sai.

## 15. Tiền tố `export` trong file .env có portable không?

Một số tệp:

~~~dotenv
export APP_MODE=development
export APP_PORT=8080
~~~

Một số dotenv loaders chấp nhận optional `export` prefix, nhưng **không phải mọi parser bắt buộc hỗ trợ**. Nếu hệ thống dùng nhiều loader (Python, Node, Docker Compose, runtime native), hãy chọn **cú pháp tương thích thấp nhất** và kiểm chứng bằng test.

### Hai ý nghĩa khác nhau

- Trong một file được **Bash source** với cú pháp shell hợp lệ, `export` là **lệnh built-in của Bash** làm biến được child kế thừa.
- Trong file được đọc bởi **dotenv parser**, chuỗi `export` chỉ là **token cú pháp** được thư viện đó nhận biết hoặc từ chối.

Việc parser nhận `export` **không biến file thành shell script**; và việc Bash source được file không khiến mọi dotenv parser phải hiểu cùng grammar.

## 16. Vì sao `source .env` không phải giải pháp mặc định

Trong Bash, dấu `.`/`source` có nghĩa **đọc và thực thi nội dung file như shell code trong shell hiện tại**:

~~~bash
. ./some-script.sh
~~~

Đó không phải hành vi **đọc key/value như dữ liệu vô hại**.

### Một file có thể chứa lệnh thật

~~~bash
# Đây là Bash code, KHÔNG chỉ là dotenv data:
printf 'This would run during sourcing\n'
APP_MODE=development
~~~

Nếu `source` file đó, dòng `printf` **được thực thi**.

Một file `.env` tải từ nguồn không tin cậy cũng có thể chứa command substitutions hoặc các cú pháp shell nguy hiểm. Không sử dụng `source`/`eval` như một “dotenv parser” cho file không tin cậy.

### Ngay cả file không độc hại vẫn có thể sai cú pháp

Một loader dotenv có thể chấp nhận value chứa spaces, `#` hoặc quote theo rules riêng, trong khi Bash parse khác. Ngược lại, một file shell có thể dùng arrays, command substitutions và function definitions mà dotenv parser không hiểu.

**Kết luận:** Chỉ source một file khi bạn **chủ động xác nhận nó là shell code được tin cậy**, không chỉ vì tên file kết thúc bằng `.env`.

## 17. Trường hợp source một file shell-compatible do bạn kiểm soát

Nếu đội dự án **cố ý dùng cú pháp Bash tin cậy** và cần nạp biến cho process con, có thể thiết kế một file shell env riêng:

~~~bash
# trusted-env.sh — controlled Bash syntax, not arbitrary dotenv
export APP_MODE=development
export APP_PORT=8080
~~~

Sau đó dùng trong một **subshell** để giảm side effects lên terminal cha:

~~~bash
(
    . ./trusted-env.sh
    printf 'Mode inside scope: %s\n' "$APP_MODE"
)
~~~

Đây là ví dụ **thực thi shell source tin cậy**. Nó không phải parser tổng quát cho dotenv files.

### Tại sao dùng subshell?

- Giới hạn biến export trong scope chạy một nhóm commands.
- Tránh thay môi trường của interactive shell sau khi lệnh kết thúc.
- Dễ biết thành phần nào chịu trách nhiệm nạp file.

Nếu file thật sự chứa secrets, **không in values** như ví dụ demo, chỉ kiểm tra sự có mặt qua validator không tiết lộ dữ liệu. Và dù dùng subshell, các command bên trong file vẫn có thể có tác dụng phụ ngoài subshell (ghi file, gọi mạng) — subshell **không phải sandbox bảo mật**.

## 18. `set -a` và lý do không nên áp dụng mù quáng

Trong Bash, `set -a`/`allexport` làm các biến được tạo hoặc sửa trong scope liên quan được đánh dấu export. Vì vậy đôi khi thấy mẫu:

~~~bash
(
    set -a
    . ./trusted-env.sh
    set +a
    my-app
)
~~~

Mẫu này chỉ hợp lý khi file **là shell code đáng tin và hợp lệ**. Nó **không** hỗ trợ toàn bộ các biến thể của dotenv syntax, không ngăn code chạy trong file và có thể đưa nhiều biến hơn mong muốn vào child environment.

### Giới hạn

- Dòng có spaces không quoted đúng có thể gây lỗi shell.
- `$VAR` hoặc `$(command)` có thể được shell mở rộng/thực thi.
- Các lệnh bất kỳ trong file vẫn chạy.
- `set +a` có thể không được thực thi nếu source thất bại và shell dừng.
- Tùy source file, các biến không phải dành cho app cũng có thể bị export.

**Chọn loader dotenv đúng thư viện/runtime** nếu bài toán là parse `.env` dạng dữ liệu. Chỉ dùng source khi đó chính là hợp đồng được công bố của file.

## 19. Python: sử dụng thư viện `python-dotenv`

Python standard library **không tự nạp tệp `.env`**. Một thư viện phổ biến là `python-dotenv`; cần được cài như dependency của đúng Python environment.

Ví dụ phụ thuộc dự án:

~~~text
python-dotenv
~~~

Trong Python code:

~~~python
import os
from pathlib import Path
from dotenv import load_dotenv

env_path = Path(__file__).resolve().parent / ".env"
loaded = load_dotenv(dotenv_path=env_path, override=False, encoding="utf-8")

if not loaded:
    # Could be file missing or no variables were set/other library behavior.
    print("No dotenv settings were applied.")

mode = os.environ.get("APP_MODE", "production")
print(f"APP_MODE is {mode}")
~~~

### Vì sao chỉ định `dotenv_path`?

Để tránh việc working directory hoặc loader search strategy khiến application đọc một file khác file bạn tưởng. Trong ví dụ, script và `.env` được giả định **nằm cùng thư mục**; nếu dự án có cấu trúc khác, phải xây path khác.

### Ý nghĩa của `override=False`

Trong `python-dotenv`, `override=False` thường có nghĩa **không thay thế biến environment đã tồn tại**. Ví dụ CI đã inject `APP_MODE=production` thì file local không thay thế khi nạp.

**Lưu ý:** Hành vi chi tiết của expansion, return value và tìm file phụ thuộc phiên thư viện. Chốt version dependency và viết test cho precedence quan trọng của ứng dụng.

## 20. Python: `dotenv_values` đọc cấu hình mà không sửa environment

Nếu bạn muốn **đọc tệp thành dictionary** thay vì tự đưa các giá trị vào `os.environ`:

~~~python
from pathlib import Path
from dotenv import dotenv_values

env_path = Path(__file__).resolve().parent / ".env"
values = dotenv_values(dotenv_path=env_path, encoding="utf-8")

print("APP_MODE key exists:", "APP_MODE" in values)
~~~

Ở mô hình này, application cần truy cập `values.get("APP_MODE")` hoặc map sang config object của riêng mình. **Không** tự kỳ vọng `os.getenv("APP_MODE")` sẽ thay đổi vì đã gọi `dotenv_values`.

### Lợi ích

- Dễ kiểm tra các key cần thiết.
- Có thể phối hợp nhiều nguồn một cách tường minh.
- Tránh thay đổi global mutable environment trong quá trình tạo config object.
- Có thể tạo một settings object typed và immutable trong ứng dụng.

### Cần cẩn thận

Một số parser cho phép bare key hoặc giá trị `None`/empty theo version; đó **khác** với key không xuất hiện. Khi trộn dictionaries từ nhiều file và environment, ghi rõ precedence và không in nguyên toàn bộ dictionary nếu có secrets.

## 21. Python: kiểm tra cấu hình typed thay vì tin chuỗi thô

Ví dụ một web service yêu cầu `APP_PORT` là số trong khoảng 1–65535 và `FEATURE_ENABLED` chỉ nhận `true` hoặc `false`:

~~~python
import os

def parse_port(raw: str) -> int:
    if not raw.isdecimal():
        raise ValueError("APP_PORT must contain decimal digits")
    port = int(raw)
    if not 1 <= port <= 65535:
        raise ValueError("APP_PORT must be between 1 and 65535")
    return port

def parse_boolean(raw: str) -> bool:
    value = raw.strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError("FEATURE_ENABLED must be true or false")

port = parse_port(os.getenv("APP_PORT", "8080"))
feature_enabled = parse_boolean(os.getenv("FEATURE_ENABLED", "false"))

print(f"Config valid: port={port}, feature_enabled={feature_enabled}")
~~~

Đây là **validation sau khi configuration đã được nạp** vào environment hoặc do launcher truyền. Nó không tự tìm `.env`.

### Tại sao không dùng `bool(os.getenv(...))`?

`bool("false")` là `True` vì chuỗi không rỗng. Tương tự, `int("8080")` phù hợp nhưng `int("eight thousand")` sẽ báo lỗi; validation đầu vào phải phân biệt **missing**, **empty**, **invalid** và **out of range**.

### Secrets cần xử lý khác

Với password/token, không in giá trị trong thông báo lỗi. Chỉ báo tên key thiếu hoặc dữ liệu không đáp ứng schema chung. Tránh ghi exception object chứa nguyên chuỗi bí mật.

## 22. Python: child process nhận environment nào?

Nếu Python process đã có environment từ một loader:

~~~python
import os
import subprocess

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

subprocess.run(
    ["python", "-c", "import os; print(os.getenv('APP_MODE'))"],
    env=child_env,
    check=True,
)
~~~

Đây là mẫu minh họa, giả định executable tên `python` trên PATH và child Python tương thích. Với chương trình thực, dùng `sys.executable` để gọi đúng Python interpreter của process cha:

~~~python
import sys
import subprocess

subprocess.run(
    [sys.executable, "-c", "import os; print(os.getenv('APP_MODE'))"],
    env=child_env,
    check=True,
)
~~~

### Điều cần nhớ

- `env=...` cho phép chỉ định **environment của child**.
- `subprocess.run([...])` với một danh sách arguments, mặc định không bật shell, thường tránh nhiều lỗi quoting/injection.
- Child có thể nhận biến bổ sung, bị loại bớt hoặc override theo dictionary truyền vào.
- Không tự in secrets qua command-line argument hoặc output.
- Thay environment trong Python không sửa environment của terminal parent.

## 23. Node.js: `process.env` không chứng minh .env đã được đọc

Trong Node.js:

~~~javascript
console.log(process.env.APP_MODE);
~~~

`process.env` là API xem environment của **Node process**. Giá trị có thể đến từ shell, CI, container launcher, thư viện dotenv, runtime option hoặc code tự gán. **Nhìn thấy `process.env.APP_MODE` không chứng minh giá trị được đọc từ `.env`.**

### Giá trị cần được chuyển kiểu

~~~javascript
const raw = process.env.APP_PORT ?? "8080";
if (raw.trim() === "") throw new Error("APP_PORT must not be empty");

const port = Number(raw);
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  throw new Error("APP_PORT must be an integer between 1 and 65535");
}
~~~

Vì `Number("")` là 0 và `Number("abc")` là NaN, cần validation rõ. Tương tự, `Boolean("false")` vẫn là `true` trong JavaScript.

## 24. Node.js: thư viện `dotenv` phải được cài và gọi

Trong dự án CommonJS đã cài `dotenv` như dependency:

~~~javascript
const path = require("node:path");
const dotenv = require("dotenv");

const envPath = path.join(__dirname, ".env");
const outcome = dotenv.config({ path: envPath, override: false });

if (outcome.error) {
  console.error("Local dotenv file could not be applied");
}

const mode = process.env.APP_MODE ?? "production";
console.log("APP_MODE is " + mode);
~~~

`config()` là thành phần thực hiện đọc và nạp file, không phải Node tự phát hiện tệp. Trong ví dụ, `.env` nằm cùng thư mục với file JavaScript, do `__dirname` được dùng để xây absolute path.

### Thứ tự nạp rất quan trọng

Một module có thể đọc environment trong quá trình được import:

~~~javascript
// Dễ bị đọc giá trị cũ nếu settings.js lấy process.env ngay khi import:
const settings = require("./settings");
require("dotenv").config();
~~~

Trong trường hợp ấy, cần load trước:

~~~javascript
require("dotenv").config();
const settings = require("./settings");
~~~

ES modules (ESM) có rules về static import/evaluation riêng; nên dùng **một entrypoint được thiết kế để nạp trước** hoặc preload hook phù hợp, không tự chuyển dòng `require` thành `import` mà mặc định thứ tự giống nhau.

### `override: false` là chính sách

Khi biến environment đã tồn tại (ví dụ do CI inject), `override: false` trong `dotenv` thường giữ giá trị hiện có. Nếu bạn chọn `override: true`, kết quả có thể khác. Hãy viết test cho xung đột giữa file và environment.

## 25. Node.js native `--env-file` phụ thuộc phiên bản

Node.js có tùy chọn native dạng:

~~~bash
node --env-file=.env app.js
~~~

Tính năng này xuất hiện từ **Node.js 20.6** và có thay đổi/hỗ trợ khác nhau qua các bản phát hành; kiểm tra version và help của **đúng runtime**:

~~~bash
node --version
node --help
~~~

### Đừng cộng dồn nhiều loaders mà không biết precedence

Nếu ứng dụng vừa chạy bằng `--env-file`, vừa gọi `require("dotenv").config()`, giá trị một key có thể được đọc từ hai nguồn và chịu hai bộ rules. Chỉ định rõ một component nạp cấu hình hoặc ghi test cho thứ tự áp dụng.

### Không phải mọi Node tool đều tự nạp

- `npm`/`npx` không tự mang cùng semantics của `node --env-file` cho mọi lệnh.
- Bundler, test runner và framework có cơ chế riêng.
- Một số runtime Node cũ không hỗ trợ flag này.
- Một plugin có thể cung cấp variable expansion khác native Node.

## 26. Build-time frontend environment khác server runtime

Một công cụ frontend có thể đưa biến environment **vào bundle tại build time** theo các quy tắc prefix/mode riêng, chẳng hạn những prefix bắt đầu bằng `PUBLIC_` hoặc `VITE_` trong một số framework.

~~~dotenv
PUBLIC_API_BASE_URL=https://api.example.invalid
INTERNAL_SERVICE_TOKEN=do-not-publish
~~~

Tệp chứa hai key không có nghĩa hai key đều chỉ tồn tại phía server. Nếu build tool **nhúng token** vào client JS, nó có thể lộ cho mọi người tải bundle.

| Vị trí | Ai có khả năng thấy? |
| --- | --- |
| Server environment | Server process và các thành phần có quyền |
| Build job environment | Build process, scripts và plugin trong job |
| Client JS bundle | Người dùng truy cập tài nguyên đã được publish |
| CI secret storage | Những jobs/actions được cấp quyền theo cấu hình |

**Tên file `.env.production` không tự bảo vệ secrets.** Muốn phân biệt public và private settings, kiểm tra tài liệu đúng framework/version và inspect build outputs qua quy trình an toàn, không dùng giá trị bí mật thật để thử.

## 27. Framework tự load .env là hợp đồng riêng

Một số framework có thể đọc:

~~~text
.env
.env.local
.env.development
.env.production
.env.test
~~~

Nhưng không có luật chung về file nào tồn tại, search location, precedence hay frontend exposure:

- Framework có thể tự tìm file theo project root.
- Mode test có thể bỏ qua local overrides.
- Build-time loading khác runtime loading.
- Script entrypoint có thể thêm một loader thứ hai.
- File `.env.local` có thể được đưa vào hoặc bị loại khỏi version control theo chính sách dự án.

### Checklist với framework cụ thể

1. Xác nhận tên framework và version.
2. Xác định loader chính thức, lúc nạp và directory được tìm.
3. Kiểm tra file precedence, có override existing process env hay không.
4. Phân biệt server-only với client-visible variables.
5. Dùng một **biến thử không nhạy cảm** để kiểm chứng.
6. Ghi lại kết quả trong tài liệu dự án; không dựa vào “framework thường làm thế”.

## 28. Docker Compose: .env cho interpolation không tự là biến trong container

Tệp `.env` dùng với Docker Compose có thể cung cấp giá trị để **nội suy Compose model**:

~~~dotenv
APP_PORT=8080
APP_MODE=development
~~~

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    ports:
      - "${APP_PORT:-8080}:8080"
~~~

Trong nhiều phiên Docker Compose, giá trị `APP_PORT` ở `.env` có thể được dùng khi Compose giải chuỗi `${APP_PORT:-8080}` cho port mapping.

**Điểm dễ nhầm:** Chỉ có `ports` không làm environment variable `APP_PORT` tự xuất hiện trong container. Đây là cấu hình ở lớp Compose/launcher, không phải app environment.

~~~mermaid
flowchart LR
    A["Host environment / .env"] --> B["Compose interpolation"]
    B --> C["Service model, ports, image..."]
    C --> D["Container creation"]
    E["service environment / env_file"] --> D
    D --> F["Container process environment"]
~~~

Sơ đồ này nói về **vai trò logic**, không phải toàn bộ precedence rules của mọi bản Compose.

## 29. Compose `environment:` truyền giá trị vào container

Để ứng dụng bên trong container nhận `APP_MODE` và `APP_PORT`:

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    environment:
      APP_MODE: "${APP_MODE:-production}"
      APP_PORT: "${APP_PORT:-8080}"
~~~

Ở đây `environment` định nghĩa các entries đưa vào container theo Compose semantics. Giá trị `${APP_MODE:-production}` có thể được nội suy từ một nguồn như host environment/Compose `.env`.

### Hai bước phải phân biệt

1. **Interpolation** giải ra string config của Compose model.
2. **Environment injection** truyền những entries được chỉ định cho container khi tạo process.

Một lỗi phổ biến là chỉ viết:

~~~yaml
ports:
  - "${APP_PORT:-8080}:8080"
~~~

rồi mong code bên trong container đọc được `process.env.APP_PORT` hoặc `os.getenv("APP_PORT")`. Đó không phải hệ quả tự động của port mapping.

### Khi nhiều nguồn trùng key

`environment`, `env_file`, image `ENV` và CLI overrides có thứ tự ưu tiên theo Docker Compose. Đừng đoán toàn bộ thứ tự bằng việc nhìn `.env`; phiên Compose và cách gọi CLI là một phần của hợp đồng.

## 30. Compose `env_file:` dành cho container environment

Có một file `service.env`:

~~~dotenv
APP_MODE=development
LOG_LEVEL=info
~~~

Compose file:

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    env_file:
      - ./service.env
~~~

Khi Compose xử lý service này, `env_file` yêu cầu đọc file theo grammar Compose và đưa các biến hợp lệ vào **environment của container**.

### Dùng chính tên .env trong env_file

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    env_file:
      - ./.env
~~~

Điều này có thể đúng nếu bạn muốn một file vật lý vừa đóng vai trò interpolation input vừa đóng vai trò container environment source. Nhưng **hai vai trò là hai cơ chế riêng**. Với secrets, cần cân nhắc liệu có nên đưa cả file vào container hay không.

### Path resolution

Relative `env_file` paths thường được giải theo đường dẫn cấu hình Compose chứa chúng, trong khi file `.env` cho interpolation có thể được tìm theo project/working directory và các CLI options. Khi bị lỗi “file missing”, xác định **bạn đang tìm loại env file nào** và đường dẫn base nào được áp dụng.

## 31. Compose CLI `--env-file` khác service `env_file`

Hai cú pháp:

~~~bash
docker compose --env-file ./compose-values.env config
~~~

và:

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    env_file:
      - ./service.env
~~~

chứa cùng từ “env-file” nhưng không cùng trách nhiệm.

| Vị trí | Mục tiêu thường gặp |
| --- | --- |
| `docker compose --env-file ...` | Chọn file cung cấp biến cho **Compose CLI/interpolation** |
| `env_file: ...` trong service | Chọn file cho **container process environment** |
| `environment:` trong service | Đặt những entries container environment được khai báo |
| `.env` ở project/working directory | Nguồn mặc định cho một số Compose interpolation workflows |

Chi tiết search path, multi-file và precedence khác theo phiên Compose, nên đọc đúng hướng dẫn của CLI đang sử dụng.

### Cảnh báo lộ bí mật khi “debug”

`docker compose config` có thể **hiển thị các giá trị đã được nội suy, kể cả secrets**. Không in resolved production Compose config ra CI logs hay chat hỗ trợ. Thực hành trên bộ dummy values và dữ liệu không nhạy cảm, hoặc dùng công cụ redaction được tổ chức cho phép.

## 32. Docker `run --env-file` có grammar riêng

Một cú pháp Docker CLI:

~~~bash
docker run --rm --env-file ./service.env example.invalid/team/web:demo
~~~

Đây là **ví dụ cú pháp**, không phải yêu cầu tải/chạy một image. `docker run --env-file` chọn một file được Docker CLI đọc theo grammar của nó để tạo environment cho container.

### Đừng bê nguyên quotes/expansion từ Compose

~~~dotenv
APP_MESSAGE="hello world"
API_URL=${BASE_URL}/api
~~~

Các loaders Docker CLI, Compose, Node dotenv và Python dotenv có thể xử lý quote và variable expansion **khác nhau**. Khi migrate môi trường, tạo contract và kiểm chứng giá trị nhận được bằng dummy config, thay vì giả định tất cả đều hiểu `.env` giống nhau.

### Runtime environment không phải secret store

Các giá trị đưa vào container environment có thể được đọc bởi process, framework, tool debug hoặc người có quyền inspect. `--env-file` không mã hóa dữ liệu.

## 33. PowerShell không tự tạo `$env:NAME` từ .env

Trong PowerShell:

~~~powershell
$env:APP_MODE
[Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
~~~

đều quan sát environment của session/process. Việc file `.env` tồn tại không tự làm những API này trả về key/value từ file.

### Đặt biến cho process hiện tại

~~~powershell
$env:APP_MODE = 'development'
$env:APP_PORT = '8080'
~~~

Các child processes có thể kế thừa biến khi khởi chạy. Nhưng hai assignment không sửa tệp `.env` và cũng không tự cập nhật User/Machine environment persistent.

### Scope

Một process PowerShell khác hoặc terminal đã mở trước đó không tự nhận những thay đổi trong process này. Một startup script có thể nạp file mỗi lần tạo terminal, nhưng đó là **tùy chỉnh do người dùng/công cụ cấu hình**, không phải hành vi mặc định của PowerShell.

## 34. `Get-Content` là lệnh đọc text, không phải dotenv loader

~~~powershell
Get-Content -LiteralPath '.env'
~~~

Lệnh trên trả text lines; nó không tự:

- Gán key vào `$env:...`.
- Giải quote/escaped-newline/variable expansion theo mọi dotenv parser.
- Kiểm tra schema.
- Quyết định precedence của file so với environment.
- Bảo vệ secrets khỏi việc bị in trong terminal output.

### Parser kiểu split đơn giản thường sai

~~~powershell
# Tránh dùng làm dotenv loader tổng quát:
# Get-Content '.env' | ForEach-Object { $_ -split '=' }
~~~

Nó có thể cắt sai value chứa dấu `=`, comment, dấu cách, quote và multiline syntax. Nếu dùng PowerShell để đọc một file với grammar dotenv cụ thể, chọn loader có tài liệu/parser và test cases rõ, thay vì tự tạo hành vi không tương thích.

### PowerShell phiên bản khác nhau xử lý encoding khác nhau

Windows PowerShell 5.1 và PowerShell 7 có defaults/Unicode handling khác nhau. Nếu file có tiếng Việt hoặc BOM, chọn encoding tường minh trong API hỗ trợ và xác nhận bytes, không suy “có đuôi .env là UTF-8 đúng”.

## 35. CMD `SET` cũng không tự load .env

Trong Windows CMD:

~~~bat
set APP_MODE=development
echo %APP_MODE%
~~~

`SET` cập nhật environment của CMD process và những child processes tương lai theo quy tắc Windows, **không đọc file `.env`**. Câu lệnh `APP_MODE=development` độc lập cũng không phải cú pháp gán biến CMD như Bash.

### `SETX` không phải tương đương `SET`

`setx` có các mode cập nhật persisted user/machine environment tùy quyền và options; thay đổi không tự áp dụng ngược cho CMD session đã chạy. Nó có giới hạn và side effects, không phù hợp để “thử nạp dotenv” trong workspace.

### Tránh chạy .env như .cmd

`.env` không phải batch script. Nếu dùng một parser tự chế kiểu “chạy từng dòng”, bạn có thể nhận `not recognized as a command` hoặc vô tình thực thi dữ liệu không tin cậy.

## 36. Cú pháp truyền biến vào process con khác giữa shell

| Nhu cầu | Bash / POSIX shell | PowerShell | CMD |
| --- | --- | --- | --- |
| Biến process hiện tại | `export APP_MODE=dev` | `$env:APP_MODE='dev'` | `set "APP_MODE=dev"` |
| Đọc biến hiện tại | `"$APP_MODE"` | `$env:APP_MODE` | `%APP_MODE%` |
| Một lệnh có env riêng | `APP_MODE=dev myapp` | Thiết lập scope/process trước khi gọi hoặc API khởi động có env | `setlocal` + `set` + call trong scope |
| Đọc dotenv tự động? | **Không** | **Không** | **Không** |
| File dotenv có thể được framework/launcher nạp? | Có, khi có loader | Có, khi có loader | Có, khi có loader |
| Process child kế thừa env? | Có theo spawn semantics | Có theo spawn semantics | Có theo spawn semantics |
| Child thay env của parent được trực tiếp? | Không | Không | Không |

### Cẩn thận với “một lệnh” trên PowerShell

`$env:APP_MODE='dev'; & myapp` thay environment của **PowerShell process hiện tại** trước khi chạy; nếu không khôi phục, shell còn giữ giá trị mới. Khi cần scope cách ly, dùng một child process/launcher cung cấp explicit environment cho child thay vì thay global shell state.

### Trường hợp CMD và dấu `%`

CMD có **parse-time expansion** cho `%VAR%` trong khối `(...)`; giá trị sau `SET` trong cùng block có thể bị stale. Một loader sinh ra các dòng `SET` không nên được dùng mà không hiểu đặc điểm parser này.

## 37. Công cụ như direnv cần hook và sự tin cậy

Một số development tools có thể **tự động thay environment khi bạn vào thư mục** sau khi được cài và cấu hình shell hook; `direnv` là ví dụ thường gặp.

Tuy nhiên:

- Phải cài tool, kích hoạt shell hook và cấp phép các file cấu hình theo workflow của nó.
- `.envrc` là cấu hình có thể chứa **shell code**, không tự giống file data `.env`.
- Việc tool tự load/unload theo directory là hành vi của **tool đã được cấu hình**, không phải mặc định của Bash/PowerShell.
- Chấp nhận một file shell environment do người khác cung cấp có thể chạy code, nên phải review nội dung trước khi trust.
- Nếu không có tool/hook, thư mục chứa `.env` vẫn không tự có biến.

### Trường hợp nhầm phổ biến

Developer A đã cài direnv hook nên `cd project` làm biến xuất hiện; developer B không cài nên cùng code thiếu biến. Kết luận “Bash tự đọc .env” là sai — **công cụ và hook bổ sung** mới thực hiện việc đó.

## 38. `.env` không phải kho secret được mã hóa

Một file `.env` thông thường là **plaintext**. Nếu nó chứa:

~~~dotenv
DATABASE_PASSWORD=replace-with-local-secret
API_TOKEN=replace-with-local-secret
~~~

thì ai có quyền đọc file đều có thể thấy nội dung. Không có cơ chế encryption tự động chỉ vì file bắt đầu bằng dấu chấm.

### Các đường lộ secrets thường bị bỏ qua

- Commit file chứa giá trị thật lên Git.
- Đính kèm file hoặc screenshot vào issue/chat.
- In toàn bộ `env`, `printenv`, `process.env` hoặc `os.environ` vào log.
- In kết quả parser bằng `console.log(parsed)` hoặc `print(config)`.
- Đưa giá trị vào command-line arguments dễ bị lưu trong logs/process viewers.
- Framework build nhúng key vào public frontend bundle.
- Container inspect/config output hoặc debug endpoint hiển thị environment.
- Process dump, error tracking hoặc crash reports có chứa environment.
- Đặt `.env` trong thư mục web server phục vụ static files.
- Backup/support bundle sao chép file mà không có data classification.

### Quy tắc thực hành

Không cần lưu secrets trong `.env` nếu deployment có secret manager/service identity thích hợp. Nếu buộc dùng local file, giới hạn quyền filesystem, scope môi trường, nơi sao lưu và thời gian tồn tại theo quy định tổ chức.

## 39. `.gitignore` giúp nhưng không phải biện pháp xóa lịch sử Git

Một `.gitignore` trong repository có thể chứa:

~~~gitignore
.env
.env.*
!.env.example
~~~

Mẫu này là **ví dụ chính sách**: có thể cần giữ các file env template có hậu tố khác nhau hoặc thay danh sách theo dự án. Khi thiết kế exceptions, kiểm tra các tên file thực sự được phép commit.

### Hai trường hợp

- File **chưa được track**: ignore rules có thể ngăn việc thêm nhầm qua thao tác thông thường.
- File **đã được Git track**: thêm tên vào `.gitignore` **không tự loại file khỏi index hoặc xóa nội dung khỏi lịch sử đã commit**.

Nếu một secret từng được commit, phải xem đó là **credential exposure** và xử lý bằng rotation/revocation theo chính sách. Việc đổi tên file, xóa commit cục bộ hoặc tạo `.gitignore` không tự biến secret cũ thành an toàn.

### Không dùng file template có secrets thật

Tạo `.env.example` chứa **tên key và giá trị demo**:

~~~dotenv
APP_MODE=development
APP_PORT=8080
DATABASE_URL=replace-with-local-value
API_TOKEN=replace-locally
~~~

Không đặt một token thật rồi ghi “example”; có thể bị sao chép vào môi trường khác hoặc lưu vĩnh viễn trong lịch sử.

## 40. Environment variables không loại bỏ hoàn toàn rủi ro secret

Chuyển secret từ `.env` vào process environment là một cách chuyển kênh cung cấp cấu hình, **không tự làm secret biến mất khỏi memory hoặc quyền quan sát**.

Một process có thể phải đọc secret để kết nối dịch vụ; do đó:

- Process với quyền thích hợp có thể truy cập environment trong bộ nhớ.
- Child process thường kế thừa environment trừ khi được chỉ định lọc.
- Một số OS/tools có thể cho phép quan sát environment theo quyền và policy.
- Logging/crash reporting có thể vô tình sao chép key/value.
- Build scripts, package hooks hoặc plugins chạy trong cùng job có thể đọc biến.
- Container inspection và orchestration tooling có quyền cao có thể xem env của workload.

### Giảm phạm vi lộ diện

- Cấp secret **chỉ cho process/job cần**.
- Không để secret lan sang test helpers hoặc subprocess không liên quan.
- Dùng secret manager/volume/file descriptor/identity-based auth khi phù hợp.
- Không in biến environment nguyên danh sách vào CI logs.
- Hạn chế quyền truy cập vào log, artifacts và crash dumps.
- Dùng credentials ngắn hạn/rotation khi có khả năng.
- Thiết kế redaction; hiểu redaction không phải phương tiện bảo vệ tuyệt đối.

## 41. Development, test, staging và production cần khác nguồn cấu hình

Một thiết kế môi trường thường là:

| Bối cảnh | Nguồn nên cân nhắc | Điều tránh |
| --- | --- | --- |
| Local development | `.env` local/`.env.example` + loader | Commit token thực |
| Unit test | Fake values hoặc explicit test env | Phụ thuộc secret production |
| Integration test | CI inject test credentials giới hạn | Dùng quyền production |
| Staging | Deployment config/secret manager | Dùng file `.env` cá nhân làm source |
| Production | Orchestrator/secret manager/environment được quản lý | Đọc ngẫu nhiên `.env` trong cwd |
| One-off CLI | Explicit flags/config path hoặc scoped env | Sửa global User/Machine env |

### Hai nguyên tắc

**Một:** Môi trường triển khai phải định nghĩa được **người chịu trách nhiệm cung cấp cấu hình**. Không để app âm thầm đọc một file local chưa được review rồi override biến production.

**Hai:** Cùng schema có thể dùng ở nhiều environments, nhưng **source và quyền sử dụng values** phải khác. Một tệp `.env` phù hợp cho local có thể không phải lựa chọn tốt khi deploy.

## 42. CI/CD: file .env có thể hoàn toàn không tồn tại

Một pipeline CI thường inject variables trực tiếp vào process/job mà không cần ghi `.env` lên disk.

Ví dụ logic:

~~~text
CI secret store / job variables
  └──> job process environment
         └──> application
                └──> optional child processes
~~~

Nếu application bắt buộc “file `.env` phải tồn tại” ngay cả khi CI đã cung cấp đủ biến, bạn đã ràng buộc workflow vào một representation không cần thiết.

### Kiến trúc phù hợp

Ứng dụng có thể:

1. Nhận defaults an toàn trong code.
2. **Chỉ trong local development**, thử đọc một file `.env`.
3. Trong CI/production, ưu tiên môi trường do launcher inject.
4. Validate toàn bộ required keys/typed values sau khi merge.
5. Fail-fast khi thiếu/không hợp lệ, không in secrets.

### Một vấn đề thứ tự

Một số loader được cấu hình `override=True` có thể ghi đè biến CI đã inject bằng tệp trong repository/workspace. Vì vậy phải kiểm tra override policy và file placement. Đừng giả định “CI environment luôn thắng” khi loader có quyền override.

## 43. Không nhầm file encoding với biến môi trường

Một tệp `.env` có thể được lưu UTF-8, UTF-8 BOM, UTF-16 hoặc encoding khác tùy editor. Loader phải **decode bytes thành text** trước khi parse key/value.

Các triệu chứng khi encoding không phù hợp:

- Loader không nhận key đầu tiên vì ký tự BOM được đưa vào tên.
- Tên key/value Unicode bị méo (mojibake).
- Process báo invalid encoding hoặc parser error.
- Một key trông đúng trên màn hình nhưng string không bằng tên kỳ vọng.
- File sử dụng CRLF và loader xử lý carriage return không như dự kiến.

### Nguyên tắc

- Chọn encoding được **loader hỗ trợ**, thường là UTF-8 trong nhiều dự án hiện đại, nhưng không coi mọi parser đều giống.
- Xác minh cấu hình editor/source-control.
- Không tự chạy lệnh đổi encoding hàng loạt trong dự án chưa được phê duyệt.
- Nếu giá trị có Unicode, test việc decode và truyền env trên đúng Windows/Linux runtime.
- Không dùng `LC_COLLATE` để chữa bytes đã decode sai.

### Cẩn thận BOM

Một BOM trong UTF-8 có thể được một số parser bỏ qua nhưng parser khác xem là ký tự trong key đầu. Kết quả “key đầu tiên missing, các key sau có” là tín hiệu để kiểm tra **byte đầu file**, không lập tức thay PATH.

## 44. CRLF, newline và multiline values

Windows thường dùng CRLF (`\r\n`), còn Unix-like thường dùng LF (`\n`). Một dotenv parser được viết cẩn thận có thể xử lý cả hai, nhưng không phải mọi loader tự chế đều làm đúng.

### Vấn đề với trailing `\r`

Một parser đọc line rồi split ở `=` mà không loại `\r` có thể tạo:

~~~text
APP_MODE → "development\r"
~~~

Đó không bằng string `"development"`. Khi condition so sánh text thất bại, hãy kiểm tra whitespace/control characters thay vì nâng quyền hoặc sửa environment toàn máy.

### Multiline strings

Một số dotenv parsers cho phép escaped newline hay quoted multiline values:

~~~dotenv
WELCOME_MESSAGE="First line\nSecond line"
~~~

Nhưng ý nghĩa `\n` phụ thuộc parser, quoting và version. Khi cần nội dung nhiều dòng dài như certificate/private key, cân nhắc **file/secret store chuyên dụng** với quyền phù hợp thay vì cố ép mọi format vào một dòng dotenv.

## 45. Không nên dùng .env làm format cho mọi dữ liệu

`.env` phù hợp với các cấu hình đơn giản dạng `NAME=value`. Nó không lý tưởng cho mọi nhu cầu:

| Nhu cầu | Định dạng/cơ chế cân nhắc |
| --- | --- |
| Vài key cấu hình local | dotenv với loader rõ |
| Nested objects hoặc arrays | JSON, TOML, YAML + schema parser |
| Secret rotation/leases | Secret manager |
| Tham số CLI cho một lần chạy | Flags/arguments đã validate |
| Per-user persistent settings | User config directory/settings API |
| Per-host service configuration | Service manager/orchestrator config |
| Public frontend settings | Build/runtime public config đã review |
| Binary data hoặc certificate | File/secret volume với access controls |

### Không lạm dụng một chuỗi phức tạp

~~~dotenv
APP_SETTINGS={"limits":{"a":1},"servers":["a","b"]}
~~~

Một loader có thể đọc dòng này thành **string**, chứ không tự parse JSON bên trong. Nếu muốn object, ứng dụng cần bước parse JSON bổ sung và xử lý quote/escape theo cả hai grammar.

Càng nhiều lớp parse, nguy cơ khác phiên bản và lỗi quoting càng cao. Hãy chọn format theo consumer.

## 46. Khởi động ứng dụng và validate cấu hình theo thứ tự

Một ứng dụng nên có pipeline cấu hình rõ:

~~~mermaid
flowchart TD
    A["Process starts with env from launcher"] --> B{"Local .env enabled?"}
    B -->|Có| C["Parse .env via chosen loader"]
    B -->|Không| D["Keep launcher environment"]
    C --> E["Merge according to documented precedence"]
    D --> E
    E --> F["Validate required keys and value types"]
    F --> G{"Valid?"}
    G -->|Không| H["Fail with safe error: names/rules, not secrets"]
    G -->|Có| I["Create typed immutable config"]
    I --> J["Initialize dependencies and application"]
~~~

### Vì sao validate trước khi mở kết nối?

Nếu thiếu `DATABASE_URL` hoặc `APP_PORT` không hợp lệ, ứng dụng nên phát hiện sớm trước khi khởi tạo server, database connections hoặc background jobs.

### Một hợp đồng cấu hình minh họa

| Key | Yêu cầu | Type sau validation |
| --- | --- | --- |
| `APP_MODE` | `development`, `test` hoặc `production` | Enum/string controlled |
| `APP_PORT` | Integer từ 1 đến 65535 | Number |
| `LOG_LEVEL` | One of `debug`, `info`, `warn`, `error` | Enum |
| `FEATURE_ENABLED` | `true`/`false` không phân biệt case | Boolean |
| `DATABASE_URL` | Required trong môi trường liên quan | Validated secret/URI |
| `REQUEST_TIMEOUT_MS` | Positive integer trong range cho phép | Number |

**Validation** phải chạy dù nguồn là `.env`, CI, command line hay secret manager. Thư viện đọc file không tự bảo đảm values hợp lệ với nghiệp vụ.

## 47. Lỗi “đã sửa .env nhưng app vẫn dùng giá trị cũ”

Các nguyên nhân có thể:

- Application đọc `.env` **chỉ khi start**; process hiện tại chưa restart/reload.
- File được chỉnh không phải **file loader đang mở**.
- Variable hiện có được ưu tiên vì `override=false`.
- Tool/framework đã nạp `.env.local` hoặc mode-specific file ưu tiên hơn.
- Build frontend đã **nhúng giá trị tại build time**.
- Container đang chạy có environment được xác định **khi container được tạo**, không theo file host mới chỉnh.
- Process manager có cache/config và cơ chế reload riêng.
- Module config đã đọc env trước khi loader chạy.
- Parser không nhận key/value mới do encoding/quotes/whitespace.
- Một script khác đã override value sau loader.

### Bước sửa đúng

Xác định loader/version, path file, thời điểm nạp, source precedence và target process. **Không cần sửa environment toàn máy** để chữa một app chưa restart; cũng không mặc định restart sẽ giải quyết case override/cấu hình sai file.

### Với container

Thay đổi file `.env` host không tự sửa environment của một container đang chạy. Cần lifecycle/deployment operation phù hợp để tạo lại process/container với cấu hình mới, theo quy trình có kiểm soát. Không khẳng định `docker compose restart` luôn tái áp dụng mọi environment thay đổi; hãy xem cách Compose tạo mới container.

## 48. Thông báo lỗi từ loader không phải lỗi hệ điều hành

Một thông báo như:

~~~text
Missing required setting: APP_PORT
~~~

có thể xuất phát từ **application configuration validator**, dù file `.env` có trên disk.

Một số nguyên nhân:

- File không được load.
- File có key khác, ví dụ `APP-PORT` thay cho `APP_PORT`.
- Loader đọc nhầm file.
- Biến có value rỗng/invalid.
- Environment đã override theo precedence.
- Parser không nhận BOM/quote/key format.
- Validation code chạy trước loader.
- Key có ở config object nhưng ứng dụng lại đọc process environment.

### Phân biệt nguồn lỗi

| Lỗi | Tầng có khả năng |
| --- | --- |
| `ENOENT` khi mở `.env` | Path/filesystem/working directory |
| `EACCES`/Access denied khi đọc file | Identity/permissions |
| Parser error | Encoding/grammar/loader |
| Missing key | Merge/precedence/key naming |
| Type validation error | Value/schema |
| Connection refused sau khi load | Network/service, chưa chắc env |
| Application dùng config cũ | Lifecycle/cache/override |
| Terminal cha không thấy biến | Child process env isolation, có thể đúng |

Không sửa quyền file chỉ vì app báo missing key; cần chứng minh file **không đọc được do quyền**.

## 49. Ví dụ end-to-end: tách file local, môi trường và validation

Giả sử một ứng dụng Python nhỏ cần:

- `APP_MODE` có thể là `development`, `test` hoặc `production`.
- `APP_PORT` là integer 1–65535.
- `FEATURE_ENABLED` là Boolean.
- File `.env` chỉ dùng nếu được chọn rõ trong local workflow.
- Environment mà launcher truyền **ưu tiên hơn local file**.
- Không in secrets, không đổi parent environment và không ghi file.

### Cấu trúc minh họa

~~~text
demo-config/
  .env.example
  app.py
  .env                 # optional local-only; do not commit real values
~~~

File `.env.example`:

~~~dotenv
APP_MODE=development
APP_PORT=8080
FEATURE_ENABLED=false
~~~

Một file `.env` local nếu có cũng dùng các dummy values tương tự. File này **không được tự tạo bởi code**; user/developer chủ động cấp theo quy trình dự án.

### Code `app.py`

~~~python
from __future__ import annotations

import os
from pathlib import Path
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
LOCAL_ENV_FILE = HERE / ".env"

ALLOWED_MODES = {"development", "test", "production"}


def parse_mode(raw: str) -> str:
    mode = raw.strip().lower()
    if mode not in ALLOWED_MODES:
        raise ValueError("APP_MODE must be development, test, or production")
    return mode


def parse_port(raw: str) -> int:
    if not raw.isdecimal():
        raise ValueError("APP_PORT must contain decimal digits")
    port = int(raw)
    if not 1 <= port <= 65535:
        raise ValueError("APP_PORT must be between 1 and 65535")
    return port


def parse_bool(raw: str) -> bool:
    value = raw.strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError("FEATURE_ENABLED must be true or false")


def build_settings() -> dict[str, object]:
    defaults = {
        "APP_MODE": "production",
        "APP_PORT": "8080",
        "FEATURE_ENABLED": "false",
    }

    # Only non-secret local settings for this teaching example.
    local_values = (
        dotenv_values(LOCAL_ENV_FILE, encoding="utf-8")
        if LOCAL_ENV_FILE.is_file()
        else {}
    )

    # Documented precedence: launcher's process env > .env > defaults.
    merged = {**defaults, **local_values, **os.environ}

    def required_string(name: str) -> str:
        value = merged.get(name)
        if not isinstance(value, str):
            raise ValueError(f"{name} must be a string")
        return value

    return {
        "mode": parse_mode(required_string("APP_MODE")),
        "port": parse_port(required_string("APP_PORT")),
        "feature_enabled": parse_bool(required_string("FEATURE_ENABLED")),
    }


if __name__ == "__main__":
    settings = build_settings()
    print(
        "Config validated:",
        "mode=" + settings["mode"],
        "port=" + str(settings["port"]),
        "feature_enabled=" + str(settings["feature_enabled"]),
    )
~~~

Để chạy ví dụ này, Python environment phải có `python-dotenv` là dependency. Mẫu này dùng `dotenv_values` nên **không sửa process environment**, mà hợp nhất dữ liệu trong một dictionary. Không có secrets trong schema ví dụ.

### Những điểm cần kiểm chứng

1. Nếu không có `.env` và không có biến được launcher cung cấp, app dùng defaults.
2. Nếu local `.env` có `APP_PORT=9090`, app dùng 9090 khi environment không override.
3. Nếu launcher đặt `APP_PORT=7070`, app dùng 7070 theo precedence đã chọn.
4. Nếu `APP_PORT=wrong`, app báo validation error thay vì âm thầm dùng số khác.
5. Nếu `FEATURE_ENABLED=False`, parser trả Boolean false thay vì `bool("False")` thành true.
6. Nếu `.env` ở thư mục khác CWD, code vẫn tìm đúng file dựa trên `__file__`.
7. Nếu file có một bare key không value và parser trả `None`, validator báo lỗi rõ.
8. Không có hành động tự động reload sau khi sửa file; lần chạy process mới đọc lại.

### Giới hạn của ví dụ

- `Path.is_file()` và `dotenv_values()` không phải một thao tác nguyên tử: file vẫn có thể thay đổi giữa check và read.
- Chỉ dùng với file local được tin cậy; parser có thể xử lý expansion khác tùy version.
- Với deployment production, có thể **không đọc .env hoàn toàn** và chỉ dựa environment/secret manager.
- Không có distributed config, encryption hoặc schema migration trong ví dụ.
- Một app cần tránh in toàn bộ settings nếu có secrets; ở đây chỉ in ba giá trị demo không nhạy cảm.
- Type annotation `dict[str, object]` cần Python version hỗ trợ cú pháp generics này (Python 3.9+; phần annotation ở ví dụ chỉ để minh họa).

## 50. Tình huống A: file tồn tại nhưng application không thấy key

### Bối cảnh

Tại project root có:

~~~dotenv
APP_MODE=development
~~~

Nhưng trong application:

~~~python
import os
print(os.getenv("APP_MODE"))
~~~

lại trả `None`.

### Các giả thuyết theo thứ tự

1. Ứng dụng **chưa gọi dotenv loader**.
2. Loader đã được gọi nhưng tìm file theo **CWD khác**.
3. Parser từ chối/không nhận key do grammar hoặc encoding.
4. Module đọc `os.environ` trước thời điểm loader chạy.
5. Loader đọc vào **dictionary riêng** chứ không cập nhật environment.
6. Biến đã được gán nhưng application đọc **key khác**.
7. Process đang chạy chưa restart/reload từ khi file được chỉnh.

### Cách kiểm chứng

- Xác định lệnh khởi chạy và runtime/version.
- Xác định absolute path thực sự loader đang đọc.
- Kiểm tra loader return/error **không in secrets**.
- Dùng key demo `APP_MODE` để thử.
- Phân biệt `load_dotenv` và `dotenv_values`.
- Kiểm tra giá trị sau bước load, ở **chính process application**, không chỉ terminal cha.

**Không chữa bằng `chmod 777 .env` hoặc `sudo`** nếu chưa có bằng chứng lỗi permission. Một file có thể đọc được nhưng chưa từng được loader mở.

## 51. Tình huống B: biến trong CI thắng hay thua giá trị .env?

### Bối cảnh

CI job đã inject:

~~~text
APP_MODE=production
~~~

Nhưng file `.env` trong workspace ghi:

~~~dotenv
APP_MODE=development
~~~

Kết quả còn phụ thuộc loader và precedence:

| Chính sách | Kết quả có thể |
| --- | --- |
| Existing environment wins | `production` |
| Dotenv file overrides existing env | `development` |
| Framework-specific multi-file precedence | Theo mode, file order và tool version |
| App đọc file thành object rồi bỏ qua env | Theo object config do app tạo |
| CLI flag thắng tất cả | Theo flag được định nghĩa |

### Cách thiết kế để không bất ngờ

1. Tài liệu hóa thứ tự các nguồn.
2. Không nạp local `.env` trong production nếu không có yêu cầu.
3. Ghi unit test cho trường hợp trùng key.
4. Fail-fast nếu một giá trị quan trọng không hợp lệ.
5. Không in values secrets để chứng minh precedence.
6. Nếu cần phát hiện nguồn, có thể log **source category** như `source=CI` hoặc `source=local_file`, không log nội dung secret.

### Lưu ý

Một số tool cho phép override policy làm giá trị local file thắng environment dù team nghĩ “CI luôn ưu tiên”. Precedence **phải được cấu hình**, không chỉ mong đợi.

## 52. Tình huống C: Compose mở cổng đúng nhưng app thiếu APP_PORT

### Bối cảnh

File `.env`:

~~~dotenv
APP_PORT=8080
~~~

Compose:

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    ports:
      - "${APP_PORT}:8080"
~~~

Host port được nội suy đúng. Nhưng process trong container vẫn không có `APP_PORT`.

### Vì sao?

Compose chỉ dùng `APP_PORT` để **xây port mapping**; cấu hình chưa yêu cầu tạo biến environment của container.

### Sửa đúng lớp

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    ports:
      - "${APP_PORT:-8080}:8080"
    environment:
      APP_PORT: "${APP_PORT:-8080}"
~~~

Bây giờ service `environment` có chỉ định biến. Các chi tiết container lifecycle, app listening port và image configuration vẫn phải được kiểm tra. **Một host port mapping không tự chứng minh process đang listen đúng port**.

### Không dùng resolved config production làm ảnh minh họa

Cấu hình thực có thể chứa secrets. Nếu cần inspect, sử dụng dummy environment và redaction; không đăng `docker compose config` raw lên ticket.

## 53. Tình huống D: sửa .env nhưng app/container không đổi

### Nguyên nhân thường gặp

- Loader chỉ chạy ở startup.
- App đọc file khác.
- File mới bị existing env override.
- Config nằm trong cached module/object.
- Frontend cần rebuild vì giá trị được nhúng vào bundle.
- Container cần được tạo lại với environment mới.
- Process manager restart/reload chưa đúng component.
- App lấy config từ secret manager/remote source ưu tiên hơn local file.

### Chẩn đoán an toàn

Xác định **thời điểm đọc**, **process đang chạy**, **nguồn ưu tiên** và **cơ chế reload**. Dùng biến demo, quan sát chỉ key và source khi cần.

**Không ngẫu nhiên xóa container, sửa registry, thay execution policy hoặc restart service production** chỉ vì giá trị chưa đổi. Mỗi thao tác lifecycle cần tuân thủ quy trình triển khai và đánh giá tác động.

## 54. Tình huống E: hai developer cùng file nhưng kết quả khác

### Bối cảnh

Người A mở shell và thấy `APP_MODE` tồn tại; người B `cd` vào cùng project nhưng không thấy.

Có thể vì:

- A dùng direnv hook, B không.
- A có biến User/Machine environment trước khi mở terminal.
- A dùng IDE launch configuration nạp file.
- A chạy Docker Compose hoặc framework có autoload.
- B gọi script bằng PowerShell/CMD không có loader tương ứng.
- A/B đang dùng hai versions khác nhau của runtime/parser.
- Hai máy có file khác nhau dù cùng tên (vì `.env` bị ignore).
- A/B khác CWD và loader search path.

### Khắc phục theo workflow

Đặt dependency/loader và version trong project, cung cấp `.env.example` không có secrets, ghi tài liệu file path, precedence và command khởi chạy chuẩn. Không yêu cầu mọi người chỉnh global profile khi vấn đề có thể giải trong project-level tooling.

## 55. Cây quyết định khi .env có mà giá trị vẫn thiếu

~~~mermaid
flowchart TD
    A["App không thấy cấu hình mong muốn"] --> B{"Có loader hoặc runtime --env-file?"}
    B -->|Không| C["Cài/chọn và gọi thành phần đọc"]
    B -->|Có| D{"Đúng file đã được đọc?"}
    D -->|Không| E["Kiểm tra cwd, absolute path, mode"]
    D -->|Có| F{"Parser nhận đúng key/value?"}
    F -->|Không| G["Kiểm tra encoding, quote, comment, expansion"]
    F -->|Có| H{"Biến đặt vào đâu?"}
    H -->|Process env| I["Kiểm tra process hiện tại, override và thời điểm"]
    H -->|Config object| J["Đọc object thay vì process env"]
    I --> K{"Giá trị qua validation đúng?"}
    J --> K
    K -->|Không| L["Kiểm tra empty/missing, types, schema"]
    K -->|Có| M["Kiểm tra runtime lifecycle và consumer"]
~~~

### Câu hỏi kiểm chứng nhanh

| Câu hỏi | Dấu hiệu |
| --- | --- |
| Loader nào đang chạy? | Dependency/API/CLI flag/framework behavior |
| File được tìm ở đâu? | Absolute path của file được mở |
| Grammar nào? | Quote/comment/expansion/CRLF rules |
| Ghi vào đâu? | Process env, config object, container env hoặc Compose interpolation |
| Khi nào nạp? | Startup, import, build, every request hay reload |
| Ai được ưu tiên? | Current env, local file, flags, defaults, secrets |
| Dữ liệu có hợp lệ? | Type/range/enum/required keys |
| Có secrets không? | Không in raw values hoặc entire environment |
| Target process nào? | Terminal, Node/Python app, container, worker, scheduled task |

Chỉ khi xác định được những lớp này mới kết luận lỗi do thiếu file, thiếu quyền, parser, override hay sai consumer.

## 56. Bảng xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Hướng kiểm tra/sửa |
| --- | --- | --- |
| Có file `.env` nhưng `printenv APP_MODE` rỗng | File không được shell tự nạp | Xác định loader; shell không auto-load |
| App thấy giá trị, terminal cha rỗng | Loader cập nhật environment của app process | Parent/child scope bình thường |
| Python `os.getenv` rỗng sau `dotenv_values` | Chỉ parse thành dictionary | Dùng `values` hoặc `load_dotenv` theo thiết kế |
| Node `process.env` rỗng | Không có loader, path sai, load quá muộn | Entry point/import order/path/version |
| Node `--env-file` bị từ chối | Node version chưa hỗ trợ/flags khác | `node --version`, `node --help` |
| `.env` đọc giá trị khác dự kiến | Precedence/override/multi-file | Xác định source order, test conflict |
| Biến trong CI bị local file ghi đè | Loader override bật | Chỉnh policy, test |
| Giá trị `false` thành Boolean true | Dùng truthiness trên string | Parser Boolean nghiêm ngặt |
| `APP_PORT` lỗi kiểu | Environment là String | Parse number/range |
| Value rỗng bị coi là missing | Fallback/validation trộn trạng thái | Phân biệt empty và unset |
| URL có dấu `#` bị cắt | Inline comment/quoting khác | Quote theo loader cụ thể |
| Value chứa `=` bị mất phần sau | Parser split tất cả `=` | Dùng parser được bảo trì |
| `${VAR}` không được thay | Loader không hỗ trợ expansion | Tính sau parse hoặc thêm feature đúng |
| Source `.env` báo command not found | File không phải shell-compatible syntax | Không source; dùng dotenv parser |
| Source `.env` thực thi lệnh lạ | File là shell code khi source | Chỉ source trusted shell file |
| Chạy `set -a` rồi có biến ngoài ý muốn | Auto-export shell variables | Dùng scope cô lập/loader |
| CMD `APP_MODE=dev` báo not recognized | Đó không phải CMD `SET` syntax | Dùng `set "APP_MODE=dev"` |
| PowerShell `Get-Content` có text nhưng `$env:...` rỗng | Get-Content không load env | Dùng loader hoặc explicit scope assignment |
| File đầu tiên missing key | BOM/encoding hoặc parser | Kiểm tra bytes và encoding |
| Value chứa `\r` | CRLF xử lý sai | Parser/line endings |
| App không thấy file khi chạy từ IDE | CWD khác project root | Absolute path/script root |
| File nạp nhưng module khác giữ config cũ | Module đọc env trước loader | Load trước/initialize explicit |
| Frontend runtime không đổi | Giá trị đã nhúng lúc build | Xác định build-time vs runtime |
| Compose port đúng nhưng container thiếu env | Interpolation không bằng container env | `environment`/`env_file` |
| `docker compose --env-file` không đưa biến vào app | Dùng file cho interpolation, không tự inject | Service-level env injection |
| Container đã restart nhưng value cũ | Restart không nhất thiết recreate container env | Xem deployment lifecycle |
| `docker compose config` lộ secret | Debug output chứa resolved config | Dummy values/redaction |
| File bị commit dù đã thêm `.gitignore` | File đã tracked | Xử lý index/history và rotate credentials |
| Secret thấy trong log | In toàn bộ env/config hoặc error | Redact và giới hạn access |
| Hai shell cho kết quả khác | Hook/profile/User/Machine env khác | Compare exact launcher/process |
| App được start bằng service thiếu env | Service process không nạp user profile/.env | Configure environment/loader at service launch |
| String chứa Unicode bị méo | Encoding/BOM/code page | Kiểm tra bytes/decoder |
| Lệnh `source .env` chạy nhưng child không nhận | Biến chưa được export | Cân nhắc scope/env loader có export, chỉ với file trusted |

## 57. Bài tập thực hành có đáp án

Các bài tập dùng giá trị giả lập không nhạy cảm. Những ví dụ Bash, Python, Node, Docker và PowerShell cần **đúng runtime/tool đã cài**, không yêu cầu sửa User/Machine environment, mở quyền rộng hoặc tạo secret thật để thử. Thực hiện trong thư mục học tập riêng, không áp dụng lệnh khởi chạy container hay service trên môi trường production.
### Bài 1 — Có file .env thì biến có tự xuất hiện?

**Câu hỏi:** Tạo `.env` với dòng `APP_MODE=development` rồi gõ `echo "$APP_MODE"` trong Bash. Có chắc biến mang giá trị `development` không?

**Đáp án:** Không. Shell không tự nạp `.env`; phải có loader hoặc một thao tác cấu hình có chủ đích. Biến còn có thể đến từ nguồn khác.

### Bài 2 — Thành phần chịu trách nhiệm

**Yêu cầu:** Nêu ba cách hợp lệ để application nhận giá trị từ `.env`.

**Đáp án:** Một thư viện dotenv được gọi trong app; runtime option như Node `--env-file` ở phiên hỗ trợ; framework/launcher/container service có cơ chế đọc file được cấu hình. Tất cả đều cần một **thành phần đọc**.

### Bài 3 — Shell variable so với environment

**Tình huống:** Trong Bash chạy `APP_MODE=dev` rồi tạo child Bash; child không thấy biến.

**Đáp án:** Variable chưa được export. Trong một shell thử:

~~~bash
export APP_MODE=dev
bash -c 'printf "%s\n" "$APP_MODE"'
~~~

Child kế thừa exported environment, không tự đọc file `.env`.

### Bài 4 — Scope một command

**Yêu cầu:** Chạy tool với `APP_MODE=test` mà không đặt biến trong toàn bộ login profile.

**Đáp án:**

~~~bash
APP_MODE=test my-app
~~~

Đây là cách POSIX-like shell đặt environment cho một command, giả định executable `my-app` tồn tại và đáng tin; cú pháp này không phải CMD/PowerShell syntax.

### Bài 5 — Parent/child environment

**Câu hỏi:** Python gọi `load_dotenv()` rồi kết thúc; có làm biến xuất hiện trong terminal đã khởi chạy Python không?

**Đáp án:** Không. Loader sửa process environment của Python nếu được cấu hình vậy; child không thể trực tiếp đổi environment của parent shell đã tồn tại.

### Bài 6 — Environment values có type gì?

**Tình huống:** `FEATURE_ENABLED=false` nhưng Python `bool(os.getenv("FEATURE_ENABLED"))` là `True`. Vì sao?

**Đáp án:** `"false"` là nonempty string. Cần parse literal `true`/`false` theo schema và báo lỗi giá trị khác.

### Bài 7 — Trường hợp missing và empty

**Câu hỏi:** `OPTIONAL_NOTE=` khác gì key `OPTIONAL_NOTE` hoàn toàn không được khai báo?

**Đáp án:** Một trường hợp là empty string, trường hợp kia là missing trong file. Merge và validation phải phân biệt; environment ngoài file có thể vẫn cung cấp key.

### Bài 8 — Quy tắc ưu tiên

**Tình huống:** Shell inject `APP_PORT=7070`, `.env` chứa `APP_PORT=8080`, loader có `override=False`.

**Đáp án:** Với loader tuân theo chính sách không override, process giữ `7070`. Nếu bật override, có thể chuyển sang `8080`; kiểm chứng theo thư viện/version cụ thể.

### Bài 9 — Sai working directory

**Tình huống:** App chạy từ `/tmp`, còn `.env` ở `/srv/app` và loader chỉ mở `./.env`.

**Đáp án:** Nó đang tìm `/tmp/.env`. Chỉ định absolute path dựa project/script root hoặc cấu hình working directory rõ, không đổi quyền file trước.

### Bài 10 — Dấu cách trong value

**Yêu cầu:** Biểu diễn một message có spaces theo cách nhiều dotenv parsers hỗ trợ.

**Đáp án:**

~~~dotenv
WELCOME_MESSAGE="Hello local environment"
~~~

Phải kiểm tra quote/escape grammar của loader; không suy rằng dòng không quote là Bash assignment hợp lệ.

### Bài 11 — Dấu bằng trong value

**Tình huống:** Parser tự viết dùng `line.split("=")[1]` cho URL chứa nhiều dấu bằng.

**Đáp án:** Value bị cắt. Dùng parser dotenv được bảo trì, có quy tắc lexical rõ; tránh tự split đơn giản.

### Bài 12 — `#` trong value

**Câu hỏi:** Vì sao `GREETING=Hello #team` có thể khác `GREETING="Hello #team"`?

**Đáp án:** Một số parsers coi `#` trong unquoted value là comment theo context. Quote/escape theo đúng parser để biểu diễn dấu `#` literal.

### Bài 13 — Expansion

**Tình huống:** `API_URL=${BASE_URL}/api` giữ nguyên dấu `${...}` sau load.

**Đáp án:** Loader có thể không hỗ trợ variable expansion hoặc cần extension/config. Tính giá trị trong application sau khi parse, hoặc chọn loader có semantics đã kiểm chứng.

### Bài 14 — `source .env` có an toàn với input không tin cậy?

**Đáp án:** Không. Bash `source` thực thi file như shell code, có thể chạy command substitutions hoặc lệnh bất kỳ. Dùng parser dotenv như dữ liệu, không `eval`/source file không tin cậy.
### Bài 15 — Shell-compatible env file

**Yêu cầu:** Nêu điều kiện để dùng `. ./trusted-env.sh` đúng mục đích.

**Đáp án:** File phải là **shell script được tin cậy, cố ý cho phép thực thi**, không chỉ mang nhãn dotenv. Cần xét side effects, exports và scope; có thể dùng subshell để giới hạn environment.

### Bài 16 — `set -a` không phải parser

**Câu hỏi:** `set -a; . ./.env; set +a` có nạp đúng mọi dotenv grammar không?

**Đáp án:** Không. `source` vẫn là shell evaluation, chịu quoting/expansion và thực thi command trong file. `set -a` chỉ tự export biến theo shell semantics.

### Bài 17 — Python loader

**Yêu cầu:** Nạp file `.env` cùng directory với `app.py` bằng `python-dotenv` mà không override env hiện tại.

**Đáp án:**

~~~python
from pathlib import Path
from dotenv import load_dotenv

env_file = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_file, override=False, encoding="utf-8")
~~~

Phải có package `python-dotenv` trong đúng Python environment.

### Bài 18 — Python dictionary không sửa os.environ

**Câu hỏi:** Sau `values = dotenv_values(".env")`, `os.getenv("APP_MODE")` có bắt buộc nhận value từ file không?

**Đáp án:** Không. `dotenv_values` trả dữ liệu riêng; ứng dụng cần dùng `values` hoặc gọi một loader chọn mutate environment.

### Bài 19 — Kiểm tra cổng

**Yêu cầu:** Kiểm tra `APP_PORT` là số hợp lệ thay vì dùng chuỗi trực tiếp.

**Đáp án:**

~~~python
import os

raw = os.getenv("APP_PORT", "8080")
port = int(raw)
if not 1 <= port <= 65535:
    raise ValueError("APP_PORT out of range")
~~~

Code tối giản: `int` sẽ ném lỗi khi input không phải số; với app production cần xử lý exception và kiểm tra empty/format rõ ràng.

### Bài 20 — Node process.env

**Câu hỏi:** `process.env.APP_MODE` tồn tại có chứng minh tệp `.env` được đọc không?

**Đáp án:** Không. Biến có thể được launcher, CI, code khác hoặc container cung cấp; cần xác định nguồn và loader.

### Bài 21 — Node dotenv

**Yêu cầu:** Dùng `dotenv` CommonJS với file `.env` trong cwd và không overwrite biến có sẵn.

**Đáp án:**

~~~javascript
require("dotenv").config({ path: ".env", override: false });
~~~

Dự án phải cài `dotenv`; path tương đối có thể theo working directory. Nếu cần ổn định khi gọi từ nơi khác, chỉ định absolute path.

### Bài 22 — Node native env-file

**Câu hỏi:** `node --env-file=.env app.js` có chạy trên mọi phiên Node không?

**Đáp án:** Không. Tính năng ra đời từ Node.js 20.6; kiểm tra phiên bản/help và grammar/precedence của runtime đang dùng.

### Bài 23 — Thứ tự import

**Tình huống:** Một module Node đọc `process.env` khi được import, nhưng dotenv được gọi sau module.

**Đáp án:** Module có thể đã đọc giá trị cũ. Nạp env trước khi module cấu hình được evaluate hoặc dùng initialization explicit; với ESM phải hiểu import evaluation order.

### Bài 24 — Frontend secret

**Tình huống:** Một build tool nhúng `API_TOKEN` từ `.env` vào JS gửi browser. Secret còn bảo mật không?

**Đáp án:** Không. Giá trị trong client bundle có thể bị người dùng xem. Không dùng frontend env exposure cho secrets; dùng server-side credentials/secret store.

### Bài 25 — Framework autoload

**Câu hỏi:** Tại sao có dự án không gọi `dotenv.config()` mà vẫn thấy env từ file?

**Đáp án:** Framework/toolchain hoặc launcher có thể tự nạp file. Cần xác nhận framework/version, file search, mode và precedence — không suy mọi Node/Python app đều tự load.

### Bài 26 — Docker Compose interpolation

**Tình huống:** `.env` có `APP_PORT=8080`, Compose chỉ dùng `ports: ["${APP_PORT}:8080"]`. Container có bắt buộc nhận `APP_PORT` không?

**Đáp án:** Không. Giá trị có thể chỉ dùng ở **Compose interpolation** để tạo port mapping. Cần `environment` hoặc `env_file` để đưa biến vào container.

### Bài 27 — Docker Compose environment

**Yêu cầu:** Khai báo một env entry trong Compose service lấy từ Compose variable với fallback 8080.

**Đáp án:**

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    environment:
      APP_PORT: "${APP_PORT:-8080}"
~~~

Đây là cấu hình minh họa, không cần chạy image để làm bài.

### Bài 28 — Compose env_file

**Yêu cầu:** Dùng `./service.env` để cấp biến cho container service.

**Đáp án:**

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    env_file:
      - ./service.env
~~~

Dùng grammar/path resolution của Compose, không suy cú pháp giống Bash source.

### Bài 29 — Hai loại env-file

**Câu hỏi:** `docker compose --env-file ./x.env` có tự tương đương với `env_file: ./x.env` trong service không?

**Đáp án:** Không. CLI option thường cung cấp nguồn **interpolation**, còn service field mô tả biến vào container. Chúng khác tầng.

### Bài 30 — Docker run

**Câu hỏi:** `docker run --env-file local.env` có buộc dùng grammar y hệt Node dotenv hoặc Compose không?

**Đáp án:** Không. Docker CLI có parser/rules riêng. Cần xác minh quote, comments và expansion theo phiên Docker sử dụng.
### Bài 31 — PowerShell và .env

**Câu hỏi:** `Get-Content -LiteralPath ".env"` có tự tạo `$env:APP_MODE` không?

**Đáp án:** Không. Nó đọc text; muốn đặt environment phải có loader hoặc logic parser có kiểm soát. Không viết parser tổng quát chỉ bằng `-split '='`.

### Bài 32 — Gán biến trong PowerShell

**Yêu cầu:** Đặt `APP_MODE=test` trong process PowerShell đang chạy.

**Đáp án:**

~~~powershell
$env:APP_MODE = 'test'
~~~

Child process mới có thể kế thừa, nhưng parent terminal khác và persisted User/Machine settings không tự thay.

### Bài 33 — CMD

**Yêu cầu:** Đặt biến `APP_MODE=development` trong CMD script/session.

**Đáp án:**

~~~bat
set "APP_MODE=development"
echo %APP_MODE%
~~~

Dòng `APP_MODE=development` đơn thuần không phải lệnh SET của CMD.

### Bài 34 — `setx`

**Câu hỏi:** Dùng `setx` là cách tốt để đọc local `.env` trong một lệnh test không?

**Đáp án:** Không. `setx` thay persisted environment theo mode, có side effects và không cập nhật trực tiếp process environment hiện tại như `set`. Dùng scope/test shell/loader phù hợp.

### Bài 35 — direnv

**Tình huống:** `cd project` làm env xuất hiện trên máy A nhưng không xuất hiện trên máy B.

**Đáp án:** A có thể có direnv shell hook/IDE integration đã cấu hình; Bash/PowerShell bản thân không auto-load `.env`. Kiểm tra tool hook, sự tin cậy và file cấu hình.

### Bài 36 — Gitignore

**Câu hỏi:** Thêm `.env` vào `.gitignore` có xóa secret đã commit trước đó khỏi history không?

**Đáp án:** Không. Ignore thường ảnh hưởng file chưa được track; secret exposure cần rotation/revocation và remediation theo quy trình source control/security.

### Bài 37 — BOM và encoding

**Tình huống:** Key đầu tiên trong `.env` không được nhận, nhưng các key sau vẫn hoạt động.

**Đáp án:** Có thể do UTF-8 BOM/encoding hoặc ký tự lạ đầu file. Kiểm tra bytes/parser; không mặc định lỗi do quyền hoặc PATH.

### Bài 38 — CRLF

**Tình huống:** Giá trị tưởng là `development` nhưng thực tế thành `development\r`.

**Đáp án:** Parser đọc lines không xử lý CRLF đúng. Dùng parser dotenv được kiểm thử với encoding/line endings tương ứng, không tự cắt text theo assumptions mơ hồ.

### Bài 39 — Reload

**Câu hỏi:** Sửa `.env` trên host có làm container đang chạy tự đổi environment không?

**Đáp án:** Không. Environment được thiết lập theo lifecycle của process/container; cần deployment/recreate/reload đúng cơ chế và quyền, không chỉ sửa file host.

### Bài 40 — Ba dữ kiện chẩn đoán

**Yêu cầu:** Nêu ít nhất ba bằng chứng trước khi báo “.env không hoạt động”.

**Đáp án:** Cần biết **loader/framework/runtime**, **absolute file path và thời điểm đọc**, **target process**, **precedence hiện có**, **grammar/encoding**, và **giá trị sau validation** (chỉ key/trạng thái, không in secret). Không kết luận từ một terminal khác process ứng dụng.



## 58. Checklist trước khi sử dụng .env trong dự án

- [ ] Tôi hiểu `.env` là quy ước lưu cấu hình, không được OS/shell tự động nạp.
- [ ] Tôi xác định **thành phần đọc** file và version của loader.
- [ ] Tôi không coi mọi dotenv parsers có cùng cú pháp.
- [ ] Tôi biết absolute path của file `.env` được đọc.
- [ ] Tôi phân biệt working directory, script directory và project root.
- [ ] Tôi xác định loader tìm file hay cần được truyền path.
- [ ] Tôi phân biệt shell variable và exported environment variable.
- [ ] Tôi hiểu child kế thừa environment khi khởi tạo, không sửa parent đã chạy.
- [ ] Tôi biết loader cập nhật environment hay chỉ trả config object.
- [ ] Tôi phân biệt giá trị unset, empty và nonempty.
- [ ] Tôi biết env values là **chuỗi** trước khi parse typed schema.
- [ ] Tôi không dùng truthiness của `"false"` để parse Boolean.
- [ ] Tôi kiểm tra number range, enum và required keys.
- [ ] Tôi có precedence rõ giữa defaults, local file, deployment env, flags và secrets.
- [ ] Tôi kiểm thử khi cùng key xuất hiện ở nhiều nguồn.
- [ ] Tôi xác nhận `override` policy của thư viện/runtime.
- [ ] Tôi thử value chứa dấu cách, `#`, `=` và quote.
- [ ] Tôi biết variable expansion `${KEY}` không phải tính năng chung mọi loader.
- [ ] Tôi không `source`/`eval` tệp `.env` không tin cậy.
- [ ] Tôi chỉ source file khi nó được thiết kế là shell code đáng tin.
- [ ] Tôi không coi `set -a` là parser dotenv.
- [ ] Tôi dùng `python-dotenv` đúng environment/dependency.
- [ ] Tôi phân biệt `load_dotenv` và `dotenv_values`.
- [ ] Tôi bảo đảm loader chạy trước module đọc cấu hình.
- [ ] Tôi kiểm tra Node version trước khi dùng `--env-file`.
- [ ] Tôi không vô tình dùng hai loaders với precedence khác nhau.
- [ ] Tôi kiểm tra framework mode-specific file và build/runtime distinctions.
- [ ] Tôi không nhúng secrets trong public frontend JS bundle.
- [ ] Tôi hiểu Compose `.env` interpolation không tự inject vào container.
- [ ] Tôi phân biệt Compose CLI `--env-file` với service `env_file`.
- [ ] Tôi dùng `environment`/`env_file` khi container app cần biến.
- [ ] Tôi kiểm tra đúng path resolution cho từng file Compose.
- [ ] Tôi không coi Docker `run --env-file` grammar giống Compose/Node.
- [ ] Tôi không in `docker compose config` raw khi chứa secrets.
- [ ] Tôi biết PowerShell `Get-Content` chỉ đọc text.
- [ ] Tôi biết CMD `set` không tự hiểu một file dotenv.
- [ ] Tôi không dùng `setx` để thử biến local ngắn hạn.
- [ ] Tôi phân biệt direnv/IDE hooks với hành vi mặc định của shell.
- [ ] Tôi biết `.env` plaintext và có thể lộ nếu lưu trong Git/artifacts/logs.
- [ ] Tôi dùng `.env.example` không có credentials thật.
- [ ] Tôi nhớ `.gitignore` không xóa secrets đã tracked hoặc nằm trong history.
- [ ] Tôi coi secret đã lộ là vấn đề cần revoke/rotate, không chỉ xóa file.
- [ ] Tôi không log toàn bộ `process.env`/`os.environ`/settings object.
- [ ] Tôi cấp secrets cho đúng process và giới hạn child inheritance.
- [ ] Tôi dùng deployment secret manager/identity khi phù hợp.
- [ ] Tôi kiểm soát encoding, UTF-8 BOM, CRLF và multiline grammar.
- [ ] Tôi không tự sửa toàn repository chỉ vì một file sai line endings.
- [ ] Tôi hiểu application/container có thể cần reload/recreate khi env đổi.
- [ ] Tôi kiểm tra file thật, target process, thời điểm load và precedence.
- [ ] Tôi validate config sau merge và fail-fast không lộ raw secret.
- [ ] Tôi có unit tests cho unset/empty/invalid/override cùng dummy values.
- [ ] Tôi chỉ ra được **ai load, load lúc nào, load vào đâu và ai nhận giá trị**.

## 59. Ghi nhớ

**Tệp `.env` tự nó không làm phát sinh biến môi trường.** Nó chỉ là dữ liệu trên đĩa. Phải có một **thành phần đọc** được cấu hình — dotenv library, runtime flag, framework, process manager, container launcher hoặc logic ứng dụng — để đưa các key/value vào đúng nơi sử dụng. Bash, CMD và PowerShell không mặc định quét mọi thư mục rồi tự nạp `.env`. Khi ứng dụng thấy một biến, giá trị ấy có thể đến từ shell/CI/container chứ không nhất thiết từ file.

**Phải phân biệt file, process environment và config object.** `load_dotenv` có thể cập nhật environment của process Python, trong khi `dotenv_values` trả dữ liệu riêng. Node.js có `process.env`, có thể dùng thư viện `dotenv` hoặc `--env-file` khi version hỗ trợ. Parent process không tự được child cập nhật môi trường; biến chỉ được child kế thừa khi process được tạo. Tất cả environment values cần được **validate và chuyển kiểu**: `"false"` không tự là Boolean false, `"8080"` không tự là integer và biến empty không đồng nghĩa unset.

**Không có một grammar/precedence dotenv chung cho mọi công cụ.** Dấu quote, dấu `#`, escaped newline, `${VAR}` expansion, `export` prefix, BOM/CRLF và giá trị trùng key có thể được xử lý khác giữa parsers. Với Docker Compose, `.env` có thể cấp giá trị cho **interpolation của Compose**, còn service `environment`/`env_file` mới mô tả môi trường của container. Docker `run --env-file`, Node, Python và PowerShell cũng có các quy tắc riêng. Cần biết **loader nào, version nào, file nào, thời điểm nào và override policy nào**.

**`.env` không phải cơ chế bảo mật secrets.** File thường là plaintext; dấu chấm, `.gitignore` hay việc chuyển sang environment không mã hóa dữ liệu. Không `source`/`eval` tệp không tin cậy, không in toàn bộ environment/config ra logs, không đưa secrets vào frontend bundle, và không coi xóa file đã commit là giải pháp cho secret exposure. Với production, cân nhắc secret manager, quyền tối thiểu và nguồn cấu hình do deployment kiểm soát.

Công thức thực hành bền vững là: **chọn nguồn → nạp bằng thành phần rõ ràng → merge theo precedence có tài liệu → kiểm tra required keys/typed schema → tạo config cho app → chỉ truyền giá trị cần thiết cho child process**. Khi gặp lỗi, hãy tìm bằng chứng tại đúng tầng: file được mở từ path nào, parser có nhận key không, biến nằm trong process hay object, environment nào thắng khi trùng key, và application đã reload/recreate đúng lúc chưa. Phân biệt được các tầng đó sẽ giúp viết shell scripts và công cụ tự động hóa dễ kiểm tra, dễ triển khai và ít rò rỉ cấu hình nhạy cảm.
