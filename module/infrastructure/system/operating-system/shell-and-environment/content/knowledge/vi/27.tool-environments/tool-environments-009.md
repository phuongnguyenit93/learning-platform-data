# Phân biệt cú pháp dotenv và cú pháp script shell

Một dự án có tệp `.env`:

```dotenv
APP_MODE=development
PORT=8080
LOG_LEVEL=info
```

Người học thấy những dòng giống cú pháp gán biến trong Bash, bèn chạy `source .env`. Họ có thể thấy một số giá trị xuất hiện trong shell, nhưng chương trình con vẫn không nhận được nếu biến chưa được **export**; với nội dung có dấu cách, `#`, `$`, dấu nháy hoặc lệnh shell, kết quả còn có thể khác dự kiến. Nếu chuyển cùng tệp cho Docker Compose, một thư viện dotenv, CMD hay PowerShell, kết quả không được bảo đảm giống nhau.

**Lý do:** `.env` thường là **định dạng tệp cấu hình chứa các cặp tên–giá trị cho một bộ nạp (dotenv parser)**, còn script shell là **mã chương trình** được shell thực thi với quy tắc mở rộng, quoting, lệnh, điều khiển luồng và trạng thái tiến trình. Hai thứ có thể giống nhau ở những dòng đơn giản nhưng không phải cùng một ngôn ngữ.

Bài học thuộc chương **Môi trường công cụ**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, nơi bạn học cách sử dụng shell, `PATH`, quoting, biến môi trường, pipeline, mã thoát, Bash và PowerShell để tự động hóa an toàn, dễ kiểm tra. Trong phạm vi này, `.env` được xem là **đầu vào cấu hình**, không mặc nhiên là mã được phép chạy.

Sau bài học, bạn có thể:

- Phân biệt **dotenv file**, **biến shell**, **biến môi trường process** và **script Bash/PowerShell/CMD**.
- Giải thích vì sao không có một ngữ nghĩa dotenv duy nhất cho mọi parser.
- So sánh gán biến, quote, escape, comment, nội suy biến, newline và `export` giữa các môi trường.
- Dùng loader phù hợp với công cụ, kiểm tra độ ưu tiên của biến đã tồn tại và cách truyền cho child.
- Nhận diện nguy cơ **`source .env` thực thi mã**, command injection, lộ secrets và sai định dạng Unicode/CRLF.
- Thiết kế cấu hình có schema, validation, default và quy tắc khi thiếu biến; kiểm thử được trên laptop, IDE, CI và container.

## 1. Ba khái niệm cần tách riêng

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Tệp dotenv** | Văn bản cấu hình được parser của một công cụ đọc | `.env` có `PORT=8080` |
| **Biến của shell** | Giá trị có tên trong trạng thái shell; có thể chưa được export | Bash: `PORT=8080` |
| **Biến môi trường process** | Cặp tên–giá trị mà OS/runtime cung cấp cho process và có thể được child kế thừa | `PORT` được `os.environ` đọc |

Trong Bash:

```bash
PORT=8080
printf 'Shell sees: %s\n' "$PORT"
```

Đoạn này tạo hoặc sửa biến shell `PORT`. **Nó chưa tự chứng minh** một `python3` hoặc `node` được khởi chạy sau đó sẽ nhận `PORT` trong environment.

Để truyền cho child, một cách thông dụng là:

```bash
export PORT=8080
```

Một thư viện dotenv lại hoạt động theo cách riêng: **đọc file rồi đưa các cặp vào cấu hình của ứng dụng hoặc process** tùy API. Chỉ vì file `.env` tồn tại cạnh script không có nghĩa runtime đã tự đọc nó.

## 2. “Dotenv” là họ định dạng, không phải ngôn ngữ shell chuẩn

Nhiều thư viện và công cụ chấp nhận dòng dạng:

```dotenv
KEY=value
```

Nhưng chúng có thể khác nhau ở:

- Có chấp nhận `export KEY=value` không?
- Có bỏ khoảng trắng đầu/cuối tên và giá trị không?
- `#` là comment khi nào: đầu dòng, sau dấu cách hay trong quote?
- Dấu nháy đơn/kép có được loại bỏ không; escape `\n` có thành newline thật không?
- `$NAME` hay `${NAME}` có được nội suy từ biến khác không?
- Có hỗ trợ giá trị nhiều dòng không?
- Hai dòng cùng tên: dòng sau ghi đè, dòng đầu được giữ hay báo lỗi?
- Giá trị đã có trong OS environment được ưu tiên hay bị file ghi đè?
- UTF-8 BOM, CRLF hoặc khóa tên có dấu chấm/dấu gạch ngang được xử lý thế nào?

**Không thể biết đầy đủ chỉ bằng đuôi `.env`.** Cần xác định **parser cụ thể, phiên bản và những lựa chọn loader** của ứng dụng.

Một file hợp lệ với thư viện A có thể bị từ chối, bị đọc khác hoặc bị bỏ qua bởi công cụ B. “Compatible dotenv” chỉ đáng tin khi có **bộ test tương thích** hoặc tài liệu rõ.

## 3. Script shell là chương trình có khả năng gây tác dụng phụ

Xem đoạn Bash:

```bash
APP_MODE=development
export PORT=8080
printf '%s\n' "Script is running"
mkdir -p "./out"
```

Nếu được Bash thực thi, nó có thể thay biến, in stdout và **tạo thư mục**. Đây không còn là một tệp dữ liệu cấu hình thuần túy.

Đối chiếu dotenv:

```dotenv
APP_MODE=development
PORT=8080
```

Parser dotenv đúng phạm vi cần đọc các giá trị và **không được tự thực thi câu lệnh shell**. Một tệp có dòng `mkdir ...` hoặc `$(command)` không nên dẫn tới việc khởi chạy process chỉ vì nó được đọc như cấu hình.

Sự khác nhau này rất quan trọng khi file đến từ repository, bản tải xuống, kho artifact hoặc bên thứ ba: **đọc dữ liệu** và **thực thi mã** phải là hai quyền riêng.

## 4. Quy trình đúng: loader → application environment → child

```mermaid
flowchart LR
    A["File .env (data)"] --> B["Parser/loader cụ thể"]
    B --> C{"Gán vào đâu?"}
    C --> D["Cấu hình nội bộ ứng dụng"]
    C --> E["Environment của process hiện tại"]
    E --> F["Child mới được khởi chạy"]
    G["OS environment có sẵn"] --> B
    G --> E
```

Một API có thể chỉ trả **dictionary** rồi ứng dụng tự đọc, không sửa environment:

```text
config = parse_dotenv(".env")
port = validate_integer(config["PORT"])
```

Một API khác có thể đưa các giá trị vào environment của process, từ đó thư viện khác truy cập qua `getenv`/`os.environ`/`process.env`. Hai cách có thể đúng, nhưng **hợp đồng khác nhau**.

Một process **đã chạy trước khi loader đặt biến** không tự nhận giá trị mới. Process con **được tạo sau khi environment được thiết lập** thường có thể kế thừa giá trị phù hợp theo cơ chế tạo process.

## 5. Bảng so sánh nhanh theo môi trường

| Tác vụ | Dotenv (parser cụ thể) | Bash/POSIX shell | PowerShell | CMD batch |
| --- | --- | --- | --- | --- |
| Dòng cơ bản | `PORT=8080` | `PORT=8080` | `$env:PORT = '8080'` | `set "PORT=8080"` |
| Cho child đọc biến | Do loader/process tạo environment | `export PORT` hoặc `PORT=... command` | `$env:PORT` trong process | `set` trong CMD process |
| Comment | Thường `#`, còn chi tiết tùy parser | `#` khi shell phân tích cú pháp phù hợp | `#` ngoài chuỗi | `rem` hoặc `::` với giới hạn |
| Dấu nháy | Tùy loader | Quote và expansion là ngữ nghĩa shell | Single/double quote khác nhau | Quy tắc quote/`%VAR%` khác |
| Mở rộng biến | Có hoặc không, theo loader | `$VAR`/`${VAR}` và nhiều expansion khác | `$env:VAR`, `${...}` theo cú pháp PS | `%VAR%`, `!VAR!` khi delayed |
| Lệnh/điều kiện/vòng lặp | **Không** nên coi là mã script | Có | Có | Có |
| Side effects | Bản thân parser cấu hình không nên thực thi lệnh | Có thể chạy chương trình | Có thể chạy chương trình | Có thể chạy chương trình |

Đây là bảng về **ngữ nghĩa phổ biến**, không phải bằng chứng mọi loader dotenv giống nhau. Các ví dụ PowerShell/CMD phải được chạy trong **shell tương ứng**, không chép lệnh từ một cột sang cột khác.

## 6. `KEY=value` có nghĩa gì trong Bash?

Trong Bash và nhiều shell POSIX, cú pháp:

```bash
APP_MODE=development
PORT=8080
```

gán giá trị cho **biến của shell hiện tại**. Tên biến shell thông thường sử dụng chữ cái, chữ số, underscore và không bắt đầu bằng chữ số.

Để làm rõ `export`:

```bash
PORT=8080
export PORT

# Hoặc gộp thành một dòng:
export APP_MODE=development
```

Trong Bash, `export` đánh dấu tên cho environment của child; nó **không ghi cấu hình User/Machine bền vững** lên OS.

Để gán chỉ cho một lần gọi:

```bash
PORT=8080 python3 -c 'import os; print(os.environ.get("PORT"))'
```

Ứng dụng con nhận `PORT=8080` trong lời gọi ấy. Sau khi lệnh kết thúc, cách gán một lần này **không có nghĩa** biến `PORT` được lưu bền vững trong shell gọi.

## 7. Dòng `KEY=value` không phải cú pháp gán trong PowerShell/CMD

Trong PowerShell:

```powershell
$env:APP_MODE = 'development'
$env:PORT = '8080'
$env:PORT
```

Trong CMD:

```bat
set "APP_MODE=development"
set "PORT=8080"
echo [%PORT%]
```

Nhập `PORT=8080` như một dòng lệnh độc lập ở những shell này **không tương đương** việc gán biến môi trường như trong Bash. PowerShell có cú pháp assignment riêng, còn CMD có lệnh nội bộ `set`.

Từ PowerShell, `$env:PORT` có thể được process con kế thừa, nhưng tên `$PORT` **không tự đồng nghĩa** với `$env:PORT`: biến PowerShell thông thường và environment là hai phạm vi khác nhau.

Trong CMD, `set "NAME=value"` được khuyến nghị để tránh vô tình đưa dấu cách cuối dòng vào giá trị; cặp quote ngoài bao trùm biểu thức gán, **không tự trở thành một phần của value**.

## 8. `export` trong shell không phải chỉ thị dotenv phổ quát

Một số thư viện dotenv chấp nhận:

```dotenv
export APP_MODE=development
export PORT=8080
```

và bỏ tiền tố `export` trước khi lấy giá trị. **Nhưng không phải parser dotenv nào cũng cho phép cú pháp này.**

Trong Bash, `export PORT=8080` là **lệnh của shell**. Trong một file dotenv thuần, `export` chỉ có ý nghĩa nếu **parser đã định nghĩa** cách hiểu tiền tố đó. Nếu dùng một công cụ không hỗ trợ, toàn dòng có thể bị lỗi hoặc bị bỏ qua.

Vì vậy, khi cần dùng chung một cấu hình qua nhiều loader, lựa chọn ít gây nhầm lẫn hơn thường là:

```dotenv
APP_MODE=development
PORT=8080
```

và dùng **loader chịu trách nhiệm export/đưa giá trị vào process**. Không thêm `export` chỉ vì bạn muốn một chương trình con nhận biến; vấn đề được quyết định bởi cách **chạy loader và tạo process**, không phải một từ khóa duy nhất trong file.

## 9. Khoảng trắng: cú pháp nhỏ nhưng khác biệt lớn

Xét:

```dotenv
APP_TITLE=My Service
```

Một số dotenv parser đọc toàn bộ `My Service` làm giá trị. Nhưng nếu đem nguyên dòng đó thực thi trong Bash:

```bash
APP_TITLE=My Service
```

shell có thể hiểu `APP_TITLE=My` là assignment dành cho **lệnh tên `Service`**, rồi thử chạy lệnh đó. Đây không phải phép gán chuỗi có khoảng trắng trong Bash.

Đúng cú pháp Bash:

```bash
APP_TITLE='My Service'
export APP_TITLE
```

Với dotenv, nên quote giá trị chứa khoảng trắng **theo đặc tả của đúng parser**:

```dotenv
APP_TITLE="My Service"
```

**Đừng suy ra cách một parser loại bỏ quote, trim whitespace hay giữ trailing spaces từ quy tắc của Bash.** Khi khoảng trắng đầu/cuối có ý nghĩa, cần fixture kiểm tra kết quả đọc lại.

## 10. Comment `#`: đặt đúng ngữ cảnh mới có ý nghĩa

Trong shell, một dòng riêng:

```bash
# Đây là comment.
PORT=8080 # Ghi chú cho người đọc.
```

được Bash hiểu theo cú pháp comment tương ứng. Nhưng một `#` nằm **bên trong một từ** có thể là ký tự dữ liệu:

```bash
COLOR=blue#dark
printf '%s\n' "$COLOR"
```

Kết quả thường là `blue#dark`.

Trong dotenv:

```dotenv
COLOR=blue#dark
PORT=8080 # Server port
GREETING="hello # not a comment"
```

**Quy tắc khi `#` bắt đầu comment phụ thuộc parser**. Có loader coi dấu `#` trong unquoted value là comment, có loader xét dấu cách trước `#`, có loader có lựa chọn khác. Một password hoặc URL chứa dấu `#` có thể bị **cắt cụt** nếu parser áp quy tắc comment ngoài ý muốn.

Khuyến nghị: với value có `#`, dùng quote theo tài liệu parser, sau đó **đọc lại value bằng test**. Không đưa secrets thật ra stdout khi kiểm.

## 11. Dấu nháy đơn và kép không luôn giống Bash

Trong Bash:

```bash
NAME=Minh
SINGLE='Hello $NAME'
DOUBLE="Hello $NAME"
printf '%s\n' "$SINGLE" "$DOUBLE"
```

Dấu nháy đơn giữ gần như nguyên văn nội dung; dấu nháy kép cho phép một số expansion như `$NAME` và `${NAME}`. Shell **xóa các ký tự quote dùng để tạo cú pháp** trước khi gán giá trị.

Trong một số dotenv parser:

```dotenv
NAME=Minh
SINGLE='Hello $NAME'
DOUBLE="Hello $NAME"
```

single/double quote có thể được xử lý khác nhau, nhưng **không thể khẳng định** `DOUBLE` sẽ thành `Hello Minh` trên mọi loader. Parser có thể:

- Giữ nguyên `$NAME`.
- Nội suy `${NAME}` nhưng không nội suy `$NAME`.
- Chỉ nội suy nếu bật một tùy chọn/plugin.
- Dựa vào biến environment có sẵn thay vì biến xuất hiện trong file.

**Quoting là ngữ nghĩa của parser/hoặc shell đang đọc, không phải quy tắc chung cho mọi file có dấu `=`.**

## 12. Backslash và escape sequence dễ gây sai chuỗi

Ví dụ:

```dotenv
MESSAGE="hello\nworld"
WINDOWS_PATH=C:\Tools\App\bin
```

Trong một parser, `\n` bên trong double quote có thể thành **newline thực**. Trong parser khác, nó có thể giữ hai ký tự `\` và `n`. Đường dẫn Windows có backslash cũng có nguy cơ bị parser xử lý như escape nếu dùng quote và parser áp quy tắc riêng.

Bash xử lý:

```bash
MESSAGE="hello\nworld"
printf '%s\n' "$MESSAGE"
```

Đối với Bash double quote thông thường, `\n` trong assignment trên **không tự thành newline**; `printf '%b'`, ANSI-C quoting `$'...'` và các công cụ khác có quy tắc riêng. Không nhầm hành vi của `printf` với cách `.env` được parse.

Để biểu diễn path trên Windows, cần quyết định cách escape **theo parser của ứng dụng và định dạng JSON/CSV nếu đang dùng**; đừng thêm dấu backslash theo “thói quen Bash” vào mọi giá trị.

## 13. Nội suy biến: `$VAR` và `${VAR}` không có một quy tắc chung

Trong Bash:

```bash
HOST=localhost
PORT=8080
URL="http://${HOST}:${PORT}/api"
printf '%s\n' "$URL"
```

Shell mở rộng ngay tại thời điểm thực thi assignment. Nhưng trong dotenv:

```dotenv
HOST=localhost
PORT=8080
URL=http://${HOST}:${PORT}/api
```

việc `URL` thành chuỗi hoàn chỉnh **phụ thuộc parser và cấu hình nội suy**. Có loader để nguyên ký hiệu `${HOST}`; có loader expand theo các biến đã đọc, theo environment của process hoặc theo thứ tự khác nhau.

Nếu hỗ trợ nội suy, vẫn cần biết:

1. Missing reference được biến thành chuỗi rỗng, giữ nguyên token hay báo lỗi?
2. Khi có biến cùng tên cả trong file và environment, nguồn nào được ưu tiên?
3. Có cho vòng lặp tham chiếu `A=${B}` và `B=${A}` không?
4. Cú pháp default `${VAR:-default}` được hỗ trợ hay không?
5. Giá trị chứa `$` nhưng **không muốn nội suy** phải escape thế nào?

Với cấu hình quan trọng, một cách đơn giản và ổn định là **không dùng nội suy trong dotenv**, mà ghép các thành phần **sau khi** loader đã parse và validate từng biến trong ứng dụng.

## 14. Command substitution `$(...)` là dấu hiệu phải cảnh giác

Trong Bash:

```bash
STAMP=$(date -u '+%Y%m%d')
```

`$(...)` là **command substitution**: Bash sẽ **thực thi** lệnh bên trong và dùng output của lệnh để tính giá trị. Trong một tệp dotenv an toàn, parser **không nên thực thi** command substitution.

Nếu ai đó lưu:

```dotenv
STAMP=$(date -u '+%Y%m%d')
```

một dotenv parser có thể giữ cả chuỗi `$(...)` làm literal hoặc xử lý theo quy tắc riêng, nhưng **không có lý do hợp lệ để mặc định đoạn này được chạy như Bash**.

Đây là lý do không nên `source` một file `.env` nhận từ người khác: nếu bị đổi thành các biểu thức/lệnh shell, thao tác source sẽ **chạy mã với quyền của process shell hiện tại**.

## 15. `source .env` trong Bash không có nghĩa “parse dotenv”

Bash có:

```bash
source ./config.sh
# Hoặc từ khóa tương đương trong Bash:
. ./config.sh
```

Đây là thao tác **chạy nội dung file như shell script trong shell hiện tại**. Nó có thể khai báo function, thay `PATH`, đổi directory, chạy lệnh, đặt trap, thay option và sửa nhiều trạng thái shell khác.

Một tệp `.env` đơn giản đôi khi **tình cờ** là Bash hợp lệ, nhưng các trường hợp dưới đây có thể có hậu quả khác:

| Dòng trong tệp | Nếu Bash `source` | Nếu dotenv parser |
| --- | --- | --- |
| `NAME=alpha` | Gán biến shell | Thường đọc cặp tên–giá trị |
| `NAME=hello world` | Không phải một phép gán chuỗi với dấu cách hợp lệ theo ý định | Có thể coi toàn bộ `hello world` là value |
| `NAME=$(some-command)` | **Thực thi command substitution** | Nên coi là dữ liệu hoặc báo lỗi |
| `export NAME=alpha` | Gán và đánh dấu export | Tùy parser có chấp nhận tiền tố hay không |
| `cd /somewhere` | Có thể đổi CWD | Không phải record cấu hình dạng tên–giá trị |
| `exit` | Có thể kết thúc shell/script gọi | Không nên được thực thi |

**Không áp dụng `source` cho file không tin cậy**, kể cả nếu tên là `.env` và chỉ được dùng “để nạp config”. Một tệp dữ liệu không nên được cấp quyền thực thi tùy ý trong context shell hiện tại.

Nếu thật sự có một **shell script nội bộ được kiểm soát**, hãy gọi đúng nó là `config.sh`, xét code review và quyền thực thi tương ứng; không coi đó là định dạng dotenv có thể mang sang các tool khác.

## 16. `set -a; source ...; set +a` vẫn thực thi mã

Một mẹo thường gặp:

```bash
# Chỉ mô tả mẫu, KHÔNG dùng cho tệp .env chưa tin cậy.
set -a
source ./trusted-config.sh
set +a
```

`set -a` (Bash `allexport`) khiến những biến được tạo/sửa theo quy tắc shell được đánh dấu export. Điều này giúp các biến mới truyền cho child, **nhưng không biến `source` thành dotenv parser**.

Những vấn đề còn nguyên:

- Nội dung vẫn được **thực thi như mã Bash**, bao gồm command substitution.
- Giá trị chứa khoảng trắng, `&`, `#` hoặc multiline có thể bị parse theo quy tắc shell, không phải dotenv.
- `set +a` **không hoàn tác** các biến hay những tác dụng phụ đã có.
- Nếu lỗi/`exit` xảy ra giữa chừng, shell option có thể không được phục hồi như mong muốn.
- Nếu `allexport` đã được bật trước đó, gọi `set +a` một cách vô điều kiện có thể làm thay đổi **trạng thái có sẵn** của shell caller.

Khi cần đọc cấu hình dạng data, hãy dùng một **dotenv parser** hoặc một file format khác có parser đúng. `set -a` không giải quyết bài toán **phân quyền giữa data và code**.

## 17. Một dòng trông như dữ liệu có thể trở thành lệnh shell

Xét một value URL chưa được quote:

```dotenv
CALLBACK_URL=https://example.invalid/callback?x=1&y=2
```

Một dotenv parser có thể đọc toàn bộ chuỗi làm value. Nhưng nếu dòng này được thực thi trong Bash như shell code, `&` có nghĩa **điều khiển job ở background** trong ngữ cảnh cú pháp; phần sau có thể được phân tích như một biểu thức/lệnh khác.

Hoặc:

```dotenv
PASSWORD=hello world
```

Trong shell, đây không phải cách đặt password có khoảng trắng như dự định; `world` có thể được coi là tên chương trình cần chạy.

Với dữ liệu không tin cậy, **đừng tìm một biểu thức shell quoting “áp dụng được cho mọi trường hợp” rồi gắn trực tiếp raw input vào `eval` hoặc `source`**. Sử dụng parser dữ liệu, kiểm tra schema và truyền giá trị dưới dạng argument/environment theo API.

## 18. Nạp dotenv bằng thư viện: phân biệt parse với mutate environment

Ví dụ Python với **thư viện `python-dotenv`** *nếu dự án đã cài và chọn sử dụng*:

```python
from dotenv import dotenv_values

# Đọc ra dictionary-like mapping; không tự cập nhật os.environ.
config = dotenv_values(
    ".env",
    encoding="utf-8",
    interpolate=False,
)

print("Configured keys:", sorted(config.keys()))
```

`dotenv_values` đọc file thành mapping. Trong ví dụ tắt `interpolate` để không tự mở rộng biểu thức `${NAME}`; đây là một **lựa chọn parser cụ thể**, không đại diện cho mọi dotenv implementation.

Nếu dùng:

```python
import os
from dotenv import load_dotenv

loaded = load_dotenv(
    dotenv_path=".env",
    override=False,
    interpolate=False,
    encoding="utf-8",
)

print("Loaded config file:", loaded)
print("APP_MODE exists:", "APP_MODE" in os.environ)
```

`load_dotenv` có thể đặt các giá trị vào `os.environ` của **process Python hiện tại**, còn `override=False` yêu cầu không ghi đè biến môi trường đã tồn tại theo quy tắc thư viện. Đọc `os.environ` **không thay thế** validation giá trị.

Hai đoạn trên yêu cầu package `python-dotenv` và tệp `.env` trong vị trí phù hợp; chúng là **ví dụ API**, không khẳng định mọi Python project đã cài thư viện hay mặc định tự tải file.

## 19. Phân biệt mapping cấu hình với environment đã được nạp

Với Python:

```python
from dotenv import dotenv_values
import os

file_config = dotenv_values(".env", interpolate=False)

# Ưu tiên environment của process, nếu biến đã tồn tại.
def get_config(name):
    if name in os.environ:
        return os.environ[name]
    return file_config.get(name)
```

Hàm này biểu diễn **quy tắc ưu tiên do ứng dụng định nghĩa**. Nó khác việc tự ghi mọi giá trị từ file vào `os.environ`.

Điểm cần nghĩ tiếp:

- Nếu environment có `PORT=''`, đó là **biến tồn tại với chuỗi rỗng**, không phải biến vắng mặt.
- Nếu file có bare key không gán `VALUE`, một parser có thể trả `None` hoặc giá trị khác.
- Nếu process đã có `PORT` nhưng file cũng có `PORT`, phải chọn **nguồn nào thắng**.
- Nếu người dùng cần giá trị mặc định, nên phân biệt **missing**, **empty**, **invalid**.

Không sử dụng `os.getenv("PORT") or "8080"` nếu hợp đồng muốn phân biệt **rỗng** với **chưa đặt**; cú pháp `or` sẽ coi chuỗi rỗng là false và thay bằng default.

## 20. Quy tắc precedence nên được tài liệu hóa trước khi chạy

Ví dụ một ứng dụng đặt thứ tự từ cao xuống thấp:

1. **CLI option** được truyền tường minh và hợp lệ.
2. **Process environment** do CI/container/launcher cấp.
3. **Local dotenv** phục vụ phát triển.
4. **Default trong code**.

Đây là **chính sách ví dụ**, không phải thứ tự mặc định của mọi framework. Một thư viện có thể ghi đè environment khi chọn `override=True`; một CLI tool có thể ưu tiên file ở vị trí khác; một Docker Compose service có luật riêng cho interpolation và injection.

Bảng test cơ bản:

| CLI | Environment | File `.env` | Default | Giá trị dùng theo chính sách ví dụ |
| --- | --- | --- | --- | --- |
| `9000` | `8000` | `7000` | `8080` | `9000` |
| Không | `8000` | `7000` | `8080` | `8000` |
| Không | Không | `7000` | `8080` | `7000` |
| Không | Không | Không | `8080` | `8080` |
| Không | Chuỗi rỗng | `7000` | `8080` | **Báo lỗi** nếu `PORT` không được phép rỗng |

Nhìn thấy `PORT` trong environment không có nghĩa nó là số nguyên hợp lệ. **Precedence chọn nguồn; validation quyết định giá trị có được phép dùng hay không.**

## 21. Giá trị trong process environment thường là chuỗi

File `.env` có:

```dotenv
PORT=8080
DEBUG=false
TIMEOUT_SECONDS=2.5
ALLOWED_ORIGINS=["https://example.invalid"]
```

Điều này **không có nghĩa** các giá trị đã tự mang kiểu `int`, `bool`, `float` hoặc `list`. Ở các environment thông dụng, giá trị là **chuỗi** được chương trình đọc rồi chuyển kiểu có kiểm soát.

Ví dụ Python:

```python
import os

raw_port = os.environ.get("PORT")
if raw_port is None:
    raise RuntimeError("PORT chưa được cấu hình")

try:
    port = int(raw_port, 10)
except ValueError as exc:
    raise RuntimeError("PORT phải là số nguyên") from exc

if not 1 <= port <= 65535:
    raise RuntimeError("PORT ngoài khoảng hợp lệ")
```

Với Boolean, **đừng dùng `bool(os.getenv("DEBUG"))`**: trong Python, `bool("false")` vẫn là `True` vì chuỗi không rỗng. Cần parse tường minh:

```python
def parse_bool(raw: str) -> bool:
    normalized = raw.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ValueError("DEBUG phải là true hoặc false")
```

Tương tự, `ALLOWED_ORIGINS` là một chuỗi có hình thức JSON; muốn thành list phải dùng **JSON parser** và kiểm tra từng phần tử thay vì gọi `eval`.

## 22. Biến thiếu, rỗng và khóa không có dấu bằng

Phân biệt ba trường hợp:

```dotenv
PRESENT=value
EMPTY=
BARE
```

Một parser dotenv có thể:

- Trả `"value"` cho `PRESENT`.
- Trả chuỗi rỗng `""` cho `EMPTY`.
- Trả `None`/`null` cho `BARE`, bỏ qua hoặc báo lỗi, tùy implementation.

Trong **process environment**, biến không tồn tại và biến tồn tại với chuỗi rỗng có ý nghĩa khác nhau đối với nhiều chương trình. Windows và Unix còn có API/điều kiện riêng để đặt/xóa biến.

Để một ứng dụng dự đoán được, nên chọn chính sách như:

```text
PORT: required, nonempty, integer in 1..65535
LOG_LEVEL: optional, default "info", enum debug/info/warn/error
API_TOKEN: required in production; never print value
EMPTY: allowed only if schema explicitly permits
BARE: invalid configuration record
```

Đây là **schema ví dụ**. Parser chỉ phân tách cú pháp; ứng dụng mới quyết định `PORT=` là giá trị hợp lệ hay lỗi.

## 23. Tên khóa dotenv và tên environment nên có quy ước chung

Trong Bash, tên biến shell phổ biến có mẫu:

```text
[A-Za-z_][A-Za-z0-9_]*
```

Đây là mô tả thực hành cho **identifier shell**, không phải regex hợp lệ cho tất cả tên environment ở mọi OS. Một số dotenv parsers có thể cho phép tên khóa như `app.name` hoặc `APP-NAME`, nhưng chúng **không phải tên biến Bash có thể gán bằng `APP-NAME=value`**.

Nếu một file được dùng chung qua nhiều runtime, quy ước ít bất ngờ:

```dotenv
APP_NAME=example
DATABASE_HOST=localhost
HTTP_PORT=8080
```

Thường dùng **chữ in hoa, số và underscore**, không dấu cách, không bắt đầu bằng số và tránh các tên đặc biệt của shell/OS như `PATH` khi chưa có lý do.

Windows thông thường **không phân biệt hoa thường ở tên environment**, còn Unix thường phân biệt. `MY_KEY` và `my_key` có thể là hai biến trên Linux nhưng không nên được coi là hai cấu hình độc lập khi hỗ trợ Windows.

Không dùng biến có tên `BASH_ENV`, `ENV`, `LD_PRELOAD` hoặc những biến ảnh hưởng **khởi động/tra cứu lệnh** như nơi chứa cấu hình tùy ý từ nguồn không tin cậy; đây không chỉ là dữ liệu mà có thể đổi hành vi chương trình.

## 24. Khóa trùng nhau phải có chính sách cụ thể

File:

```dotenv
PORT=8080
PORT=9000
```

Không có đảm bảo phổ quát rằng mọi dotenv parser đều chọn `9000`. Có thể một số loader chọn dòng sau, dòng trước hoặc cảnh báo; kết quả có thể còn phụ thuộc biến `PORT` đã tồn tại trước khi nạp.

Thiết kế đáng tin cậy nên **từ chối khóa trùng** nếu parser/validator cho phép, hoặc ghi rõ chính sách và test. Nếu cần thay đổi theo môi trường, dùng **tệp/cấu hình phân lớp** với precedence công khai, không tạo hai dòng cùng key rồi dựa vào hành vi tình cờ.

Tương tự, đừng âm thầm biến `PORT` thành `port` bằng lowercase khi ứng dụng được dùng trên Unix; việc này có thể gộp hai khóa vốn khác nhau.

## 25. Giá trị nhiều dòng: tùy parser, không phải cú pháp shell chuẩn

Một số loader cho phép:

```dotenv
NOTICE="Line one
Line two"
```

và giữ newline thật trong value được quote. Một loader khác có thể đọc **hai dòng độc lập** và báo lỗi ở dòng thứ hai.

Cách khác:

```dotenv
NOTICE="Line one\nLine two"
```

Nhưng `\n` chỉ thành newline thật nếu **parser hỗ trợ cách escape đó**. Bash double quote thông thường không tự đổi `\n` thành newline; PowerShell có cú pháp escape khác.

**Đừng giả định có thể lưu PEM certificate, private key hoặc JSON multiline trong bất kỳ `.env` nào**. Với dữ liệu nhạy cảm/đa dòng, cân nhắc:

- Secret manager hoặc cơ chế cấp secret file được bảo vệ.
- File cấu hình riêng có schema/encoding rõ.
- Base64 khi hệ thống **đã quy định** encoding và giới hạn kích thước; base64 **không phải mã hóa bảo mật**.

Hãy thử đúng parser với fixture có LF/CRLF, quote, dấu `$` và Unicode trước khi đưa vào production.

## 26. CRLF, LF, BOM và encoding không phải vấn đề của quote

Tệp `.env` thường là text, nhưng Windows và Unix có thể dùng newline khác:

| Đặc tính | Bytes | Ảnh hưởng có thể xảy ra |
| --- | --- | --- |
| LF | `0A` | Thông dụng trên Unix |
| CRLF | `0D 0A` | Thông dụng ở tệp Windows |
| UTF-8 BOM | `EF BB BF` | Một số parser bỏ, một số xem là một phần của khóa đầu |
| UTF-16LE BOM | `FF FE` | Không phải UTF-8, có thể gây lỗi khi parser đọc UTF-8 |

Một parser đúng với CRLF có thể bỏ ký tự `CR` khi kết thúc dòng, nhưng một đoạn code tự split `'\n'` có thể để lại `'\r'` ở cuối value. Khi đó mật khẩu hoặc hostname tưởng giống nhau **thực ra chứa byte/ký tự thừa**.

Hợp đồng đơn giản thường dùng:

```text
encoding = UTF-8
bom = none
newline = LF
keys = ASCII uppercase + underscore
quotes/comments/expansion = theo đúng parser đã chọn
```

Đây là **quy ước dự án**, không phải “luật dotenv toàn cầu”. Khi đọc file, hãy chọn codec tường minh và test cả trường hợp byte không hợp lệ. Không nên sửa vấn đề encoding bằng cách thay `PATH`, chọn font mới hoặc chạy shell elevated.

## 27. `.env` không tự được nạp vì tên file bắt đầu bằng dấu chấm

Trên Unix, tệp `.env` thường là **hidden dotfile** đối với một số công cụ liệt kê mặc định. Trên Windows, tên bắt đầu bằng dấu chấm không tự trở thành cùng một cơ chế thuộc tính Hidden theo mọi ứng dụng.

Tên `.env` **không có ý nghĩa ma thuật đối với kernel**: OS không tự tìm file ấy rồi thêm các biến vào mọi process.

Các cách nạp có thể là:

- Framework tự tìm file theo **CWD, project root hoặc cấu hình riêng**.
- Lệnh CLI có cờ `--env-file` với syntax và precedence đã định.
- Ứng dụng gọi API `load_dotenv` hoặc parser tương đương.
- Docker/Compose đọc file theo các quy tắc riêng cho container/Compose.
- IDE có **Run Configuration** chỉ định file hoặc biến environment.

Nếu file nằm đúng chỗ nhưng ứng dụng vẫn không thấy `PORT`, kiểm **loader có được gọi không, nó tìm path nào và có báo lỗi parse không**. Không tự kết luận UAC hoặc `export` là nguyên nhân.

## 28. CWD và đường dẫn đến `.env` dễ gây lỗi giữa terminal và IDE

Ví dụ Python:

```python
from pathlib import Path
from dotenv import dotenv_values

config_path = Path.cwd() / ".env"
config = dotenv_values(config_path, interpolate=False)
```

Đây là **chủ ý nạp theo current working directory**. Nếu IDE chạy chương trình ở thư mục khác terminal, `config_path` cũng thay đổi.

Nếu muốn file đi kèm script Python:

```python
from pathlib import Path
from dotenv import dotenv_values

config_path = Path(__file__).resolve().parent / ".env"
config = dotenv_values(config_path, interpolate=False)
```

Mẫu thứ hai dựa vào vị trí file Python trong ngữ cảnh có `__file__`. Với notebook/REPL, biến `__file__` không nhất thiết tồn tại. Không có một “project root” phổ quát cho mọi launcher; phải định nghĩa rõ **loader lấy đường dẫn từ đâu**.

Để debug mà không lộ secrets, in **path của file đang được chọn, trạng thái tồn tại, tên keys được mong đợi và thông báo parse lỗi** — không in giá trị `API_TOKEN` hay toàn bộ cấu hình.

## 29. IDE Run Configuration có thể không giống terminal tích hợp

Trong IDE, ba nơi có thể có environment khác nhau:

1. **Terminal tích hợp**, thường chạy một shell có profile/startup riêng.
2. **Run/Debug configuration**, do IDE tạo process với CWD và environment của cấu hình chạy.
3. **Task/Build tool**, có thể do extension hoặc daemon lâu sống khởi chạy.

Một file `.env` được chỉ định trong **Run Configuration** không nhất thiết được tự tải khi bạn gõ `python script.py` ở terminal tích hợp. Ngược lại, một biến bạn `export` trong terminal **không tự đi vào** process Debug đã được IDE khởi chạy độc lập.

```text
Terminal:
    export PORT=9000
    python app.py      -> app thấy PORT=9000

IDE Debug:
    IDE tạo process mới từ Run Configuration
    -> app có thể thấy PORT=8080 hoặc không thấy PORT
```

Muốn hành vi nhất quán, ghi rõ **CWD, file env, loader version, precedence và cách runner tạo process**. Đừng chữa bằng cách đặt giá trị vào User/Machine environment nếu chỉ một run configuration cần biến.

## 30. CI: biến do runner cấp có thể ưu tiên file phát triển

Trong CI, môi trường thường được cấp từ **job variables, secret stores, runtime configuration và các bước runner**. Một loader với `override=False` có thể để process environment của CI **thắng** giá trị trong file `.env`.

Giả sử:

```dotenv
# File phát triển
APP_MODE=development
PORT=8080
```

CI runner đã cấp:

```text
APP_MODE=production
PORT=9000
```

Nếu ứng dụng chọn **environment trước dotenv**, job sẽ đọc `production/9000`. Nhưng nếu đổi loader hoặc bật ghi đè, file local có thể bất ngờ thay cấu hình production.

Thực hành an toàn:

- Chỉ rõ **file nào được phép nạp** ở development/test/production.
- Không auto-load một `.env` tình cờ nằm trong checkout khi chạy tác vụ nhạy cảm.
- Với CI, cung cấp credentials qua **secret injection được quản lý**, không đưa secret thật vào repository.
- Validate cấu hình sau khi merge sources, **trước khi** mở kết nối/tạo side effects.
- Chỉ log **tên nguồn và key**, tuyệt đối không dump toàn bộ môi trường.

**`.env.example` là template**, không phải kho secret production. Nếu dùng template, hãy để các giá trị giả, có mô tả type/required và không khiến script tự coi token mẫu là credentials thật.

## 31. Docker Compose: file `.env` để nội suy không đồng nghĩa inject vào container

Trong Docker Compose, các biến từ môi trường shell và file env có thể phục vụ **nội suy Compose model**; còn environment của container service được cấu hình qua `environment:` hoặc `env_file:`.

Ví dụ Compose **mang tính minh họa**:

```yaml
services:
  app:
    image: example/app:1
    environment:
      APP_PORT: "${APP_PORT}"
    env_file:
      - ./app.env
```

Giả sử file dành cho Compose interpolation:

```dotenv
APP_PORT=8080
```

Biểu thức `${APP_PORT}` trong Compose model được Compose **nội suy trước khi tạo container**, theo nguồn và precedence của Compose. Chỉ việc có một key trong file `.env` **không tự có nghĩa key ấy được inject vào mọi container**.

Trong ví dụ, `APP_PORT` được đưa vào container **vì khai báo `environment:`**, còn các biến từ `./app.env` đi qua `env_file:` theo cơ chế Compose.

Compose có quy tắc precedence riêng giữa `environment`, `env_file`, image `ENV` và nguồn interpolation. Không chép máy móc precedence của `python-dotenv` sang Compose; kiểm đúng phiên bản Compose, file model thực sự được dùng và tài liệu/cấu hình của dự án.

## 32. `environment:`, `env_file:` và `.env` là ba thứ khác nhau

| Nơi xuất hiện | Mục đích thường gặp trong Compose | Lỗi hiểu sai |
| --- | --- | --- |
| File `.env` cho Compose | Cung cấp biến để thay thế trong Compose model | Nghĩ mọi biến tự vào container |
| Service `environment:` | Khai báo giá trị environment đưa vào container | Nghĩ các key này được ghi thành User environment của host |
| Service `env_file:` | Nạp cặp tên–giá trị từ file cho environment của service | Nghĩ parser/precedence giống shell `source` |
| `ENV` của image | Mặc định trong image ở runtime phù hợp | Nghĩ luôn thắng runtime overrides |

Ví dụ:

```yaml
services:
  app:
    image: example/app:1
    env_file:
      - ./app.env
    environment:
      LOG_LEVEL: warn
```

Khi `app.env` cũng có `LOG_LEVEL=info`, Compose thường cho khai báo **`environment` ở service ưu tiên** so với giá trị của `env_file`. Các quy tắc cho giá trị rỗng/chưa đặt và nhiều nguồn cần kiểm theo phiên bản.

**Không in cả Compose config hoặc environment của container chứa secrets vào log công khai**. Khi chẩn đoán, chỉ thử với những key giả, hoặc kiểm tra tên/nguồn của key thay vì giá trị.

## 33. `docker run --env-file` có parser riêng

Docker CLI hỗ trợ cơ chế:

```bash
# Chỉ minh họa, không yêu cầu kéo image hoặc chạy container.
# docker run --env-file ./app.env example/app:1
```

Đây là cách truyền environment cho container qua Docker CLI, **khác** việc Bash thực thi `app.env`.

Không mặc định quote, comment, `export`, interpolation hoặc bare key giống Docker Compose `.env` hay `python-dotenv`. Giá trị có dấu nháy trong loader này có thể được giữ theo cách khác loader kia.

Để có cấu hình portable, ưu tiên tập con cú pháp đơn giản và **thử với đúng engine/CLI**. Khi có token nhạy cảm, đừng coi `--env-file` là secret vault: tệp, process/container configuration và quyền kiểm tra environment vẫn phải được bảo vệ.

## 34. Node.js và framework cần kiểm đúng loader

Trong Node.js, những phiên bản/runtime hỗ trợ có thể có cờ `--env-file`, còn nhiều dự án dùng package `dotenv` hoặc loader do framework cung cấp.

Ví dụ JavaScript **chỉ đọc environment đã có**:

```javascript
const rawPort = process.env.PORT;
if (rawPort === undefined || !/^[0-9]+$/.test(rawPort)) {
  throw new Error("PORT must be an unsigned decimal integer");
}

const port = Number(rawPort);
if (!Number.isSafeInteger(port) || port < 1 || port > 65535) {
  throw new Error("PORT out of range");
}
console.log("Validated PORT: " + port);
```

Đoạn này **không gọi dotenv loader**, nên `process.env.PORT` chỉ có dữ liệu nếu process đã được launcher, OS hoặc một loader khác cấu hình. Không giả định Node.js tự nạp `.env` dựa trên tên file nếu runtime chưa được cấu hình như thế.

Nếu framework hỗ trợ `.env.local`, `.env.test` hoặc nhiều lớp file, **quy tắc ưu tiên là quy tắc của framework**, có thể khác Node CLI hay Docker Compose. Hãy ghi rõ môi trường chạy, loader và path, nhất là khi biến được đọc ở **build time** khác với **runtime**.

## 35. Truyền environment cho child mà không biến `.env` thành script

Thay vì `source` file trong shell, ứng dụng có thể đọc/validate cấu hình rồi tạo **environment riêng cho child**:

```python
import os
import subprocess
import sys
from dotenv import dotenv_values

config = dotenv_values(".env", interpolate=False, encoding="utf-8")

raw_port = os.environ.get("PORT", config.get("PORT"))
if raw_port is None or not raw_port.isdecimal():
    raise ValueError("PORT phải là số nguyên")
port = int(raw_port)
if not 1 <= port <= 65535:
    raise ValueError("PORT ngoài khoảng hợp lệ")

child_env = os.environ.copy()
child_env["PORT"] = str(port)

subprocess.run(
    [sys.executable, "worker.py"],
    env=child_env,
    check=True,
)
```

Ví dụ yêu cầu `python-dotenv` và file `worker.py` có thực trong thư mục thử; **đây là mẫu cấu trúc, không phải lời gọi để chạy ngay trên mọi máy**.

Điểm chính:

- `dotenv_values` chỉ **parse dữ liệu**, không tự chạy file thành Bash script.
- `raw_port` được validate trước khi đưa cho chương trình.
- `os.environ.copy()` tạo một mapping riêng để truyền cho child, **không tự sửa environment của Python parent**.
- `subprocess.run` nhận **danh sách argv**, không nối một chuỗi shell với input chưa tin cậy.
- `check=True` làm chương trình gọi thấy lỗi nếu child trả mã khác `0`.

Một child nhận bản sao environment khi được tạo theo API/OS tương ứng; nó **không tự trả các thay đổi biến về parent** sau khi kết thúc.

## 36. Biến process không phải cấu hình tồn tại mãi trong hệ thống

Ví dụ Bash:

```bash
PORT=8080 python3 -c 'import os; print(os.environ["PORT"])'
```

Biến `PORT` được truyền cho **lời gọi process ấy**, nhưng không thành cấu hình User/Machine bền vững trên Windows hay một mục cấu hình toàn bộ hệ Linux.

Ví dụ PowerShell:

```powershell
$savedPort = [Environment]::GetEnvironmentVariable(
    'PORT', [EnvironmentVariableTarget]::Process
)

try {
    $env:PORT = '8080'
    # Chỉ là ví dụ về process con sau khi biến đã được đặt.
    # & 'C:\Tools\trusted-worker.exe'
}
finally {
    [Environment]::SetEnvironmentVariable(
        'PORT', $savedPort,
        [EnvironmentVariableTarget]::Process
    )
}
```

Phạm vi của `$env:PORT` là **PowerShell process hiện tại**; `finally` cố gắng phục hồi giá trị trước đó kể cả nếu khối làm việc phát sinh lỗi trong đường thực thi bình thường.

Trong CMD batch, có thể cô lập:

```bat
@echo off
setlocal
set "PORT=8080"
rem Child chạy trong lớp local có thể kế thừa PORT.
endlocal
```

`endlocal` phục hồi environment của CMD caller, **không hủy các thay đổi file/registry** và không cập nhật các child đã chạy. Không dùng `setx` để mô phỏng một biến dotenv tạm: `setx` thay cấu hình bền vững ở phạm vi được chọn.

## 37. Quy tắc parser không thay thế schema validation

Sau khi loader đọc:

```dotenv
HTTP_PORT=8080
DEBUG=false
LOG_LEVEL=warn
```

ứng dụng cần **validate**:

| Key | Schema đề xuất | Không hợp lệ |
| --- | --- | --- |
| `HTTP_PORT` | Integer `1..65535` | `abc`, `0`, `65536` |
| `DEBUG` | Enum string `true/false` rồi parse Boolean | `yes` nếu schema không cho phép |
| `LOG_LEVEL` | Enum `debug/info/warn/error` | `verbose` nếu không nằm trong enum |
| `API_ENDPOINT` | URL với scheme/host cho phép | URL không hợp lệ, scheme ngoài chính sách |
| `API_TOKEN` | Có mặt ở production, không rỗng, nguồn tin cậy | Missing, hardcoded example, lộ log |

Đừng dùng `eval`/`Invoke-Expression` để biến string dotenv thành kiểu dữ liệu hoặc cấu trúc. Với JSON-encoded list, dùng JSON parser; với số, dùng parser số; với URL, dùng URL parser và kiểm chính sách giao thức/domain.

Đặc biệt, **dotenv parser trả string không bảo đảm nội dung an toàn khi đi vào SQL, HTML, shell command hay đường dẫn**. Kiểm dữ liệu ở ranh giới tiêu thụ vẫn là yêu cầu độc lập.

## 38. `.env` không phải secret manager

Một file `.env` có thể chứa:

```dotenv
# Ví dụ giả; KHÔNG lưu giá trị secret thật trong tài liệu.
API_TOKEN=replace-with-secret-from-approved-store
```

**Đuôi `.env` không mã hóa hoặc bảo vệ giá trị**. Bí mật có thể bị lộ qua:

- Commit nhầm vào Git, thậm chí sau đó xóa file nhưng **history vẫn còn**.
- Artifact backup, file sync, log, screenshots hoặc thư mục dùng chung.
- Process con kế thừa environment.
- Debug bằng `printenv`/`set` hoặc gửi toàn bộ `os.environ` lên log.
- Container tooling có quyền kiểm tra environment/config.
- Crash dump hoặc tài khoản/process có quyền đọc bộ nhớ tương ứng.

Quy trình tốt hơn:

1. Đặt file secret thật **ngoài source control**, giới hạn filesystem permissions.
2. Dùng **secret manager/secret injection** của hệ thống CI hoặc runtime khi có.
3. Đặt một file `.env.example` **chỉ chứa giá trị giả và tên biến**, giúp người mới biết schema.
4. Không dùng `.gitignore` làm biện pháp duy nhất: nó không xóa file đã từng được track hoặc secret trong lịch sử Git.
5. Khi nghi lộ, **thu hồi/rotate credentials**, không chỉ xóa dòng trong file hiện hành.

Chỉ vì một process elevated đọc được file `.env` không có nghĩa file được bảo vệ thích hợp. **Least privilege cho secret files và secret stores** cần được đánh giá riêng.

## 39. Đặt biến dotenv vào `PATH` hoặc cấu hình runtime có thể đổi hành vi bảo mật

Một số biến môi trường có ảnh hưởng tới **tra cứu executable, nạp thư viện và khởi động shell**. Chẳng hạn `PATH` quyết định nơi tìm lệnh; các biến chuyên biệt của từng runtime có thể quyết định module/preload/plugin.

Nếu loader cho phép file chưa tin cậy ghi đè tùy ý những biến ấy, chương trình có thể:

- Chạy nhầm executable cùng tên từ một thư mục writable.
- Nạp module hoặc thư viện không đúng nguồn.
- Thay đổi cách xử lý proxy, chứng chỉ hoặc logging.
- Gọi dịch vụ/endpoint khác dự kiến.

Vì vậy, một process nhạy cảm không nên dùng mô hình **“nạp mọi key của file rồi ghi đè toàn bộ environment”** mà không kiểm whitelist và nguồn. Khi cần vận hành privileged tool, truyền **một tập key được phép**, xây dựng `PATH` từ thư mục đáng tin và xác minh executable tuyệt đối.

**Lưu ý:** nhiều tool đã cho phép đọc các biến runtime theo quy tắc riêng, không phải mọi tên được liệt kê trong bài này đều có cùng hiệu ứng trên mọi OS. Rủi ro chính là **mở rộng quyền ảnh hưởng cấu hình từ một nguồn không tin cậy**.

## 40. Case study: `source .env` chạy một lệnh mà người viết không dự định

**Bối cảnh:** một developer tải về file cấu hình của dự án và chạy:

```bash
# KHÔNG làm với file chưa xác minh:
# source .env
```

Trong file có dòng trông như giá trị:

```dotenv
BUILD_TAG=$(date -u '+%Y%m%d')
```

Nếu shell `source` nó, `$(...)` được thực thi như **command substitution**. Nếu nội dung file bị người khác thay bằng lệnh khác, hậu quả có thể lớn hơn nhiều.

Đây là sự cố **ranh giới dữ liệu/mã**, không phải “thiếu escape một dấu quote”. Hướng sửa:

1. Không `source` config chưa tin cậy.
2. Dùng parser dotenv với hành vi **không thực thi shell code** và chọn tắt interpolation nếu không cần.
3. Xác định danh sách key được phép, kiểm type và phạm vi environment của process.
4. Dùng đường dẫn file rõ ràng và quản lý quyền sửa file.
5. Nếu một file thật sự cần shell logic, tách thành `config.sh` được kiểm soát như **script có thể thực thi**, với code review thích hợp.

## 41. Case study: `.env` có giá trị hợp lệ trong loader nhưng hỏng khi `source`

Tệp cấu hình:

```dotenv
DISPLAY_NAME=My Test Server
CALLBACK_URL=https://example.invalid/callback?x=1&y=2
```

Một số dotenv parsers có thể đọc đúng hai chuỗi này. Nhưng Bash không xử lý các giá trị **chưa quote** giống cách đọc của dotenv:

- Dấu cách trong `DISPLAY_NAME` có thể khiến shell thử chạy một tên lệnh.
- Dấu `&` trong URL là toán tử điều khiển job của shell, không mặc định là một ký tự dữ liệu.

Đổi sang:

```dotenv
DISPLAY_NAME="My Test Server"
CALLBACK_URL="https://example.invalid/callback?x=1&y=2"
```

có thể phù hợp hơn với **một số loader**, nhưng **không biến file thành dữ liệu an toàn để source**, vì file vẫn có thể chứa lệnh/script khác. Giải pháp cuối cùng là đọc bằng parser đúng mục đích và kiểm thử bằng string output sau parse.

## 42. Case study: `DEBUG=false` nhưng ứng dụng vẫn bật chế độ debug

Tệp:

```dotenv
DEBUG=false
```

Ứng dụng Python viết:

```python
import os

debug_enabled = bool(os.environ.get("DEBUG"))
```

Kết quả có thể là `True` vì `"false"` là **chuỗi không rỗng**. Đây là lỗi **chuyển kiểu**, không phải lỗi dotenv parser hay môi trường.

Sửa:

```python
import os

raw = os.environ.get("DEBUG", "false").strip().lower()
if raw not in {"true", "false"}:
    raise ValueError("DEBUG phải là true hoặc false")

debug_enabled = raw == "true"
```

Thử các input `true`, `false`, chuỗi rỗng, thiếu biến, `TRUE` và giá trị không hợp lệ. Nếu dùng framework parse Boolean riêng, cần **chốt chính sách accepted values** thay vì tin tất cả framework đồng nghĩa.

## 43. Case study: Docker Compose đọc `.env` nhưng ứng dụng trong container không thấy biến

**Bối cảnh:** repository có:

```dotenv
APP_PORT=8080
```

Compose model dùng `${APP_PORT}` ở một trường cấu hình, nhưng ứng dụng chạy trong container đọc `APP_PORT` qua environment lại báo thiếu.

Nguyên nhân: file `.env` có thể được dùng cho **Compose interpolation**, không tự có nghĩa `APP_PORT` được inject vào environment của service.

Thiết kế đúng cho nhu cầu này cần khai báo service:

```yaml
services:
  app:
    image: example/app:1
    environment:
      APP_PORT: "${APP_PORT}"
```

Hoặc dùng `env_file` theo chính sách service và parser tương ứng. Sau đó kiểm tra bằng **một container/test config không chứa secret** và công cụ chính thức của phiên bản Compose đang dùng.

Đừng sửa bằng cách chạy `export APP_PORT=...` trong một terminal khác rồi mặc định container đã tồn tại sẽ được cập nhật: environment container được xác định khi tạo process/container theo quy tắc runtime.

## 44. Case study: app chạy từ terminal nhưng không chạy từ nút Debug

**Bối cảnh:** trong terminal:

```bash
export DATABASE_HOST=localhost
python3 app.py
```

Ứng dụng chạy. Nhưng khi nhấn **Debug**, ứng dụng báo thiếu `DATABASE_HOST`.

Chẩn đoán:

1. Terminal và Run/Debug process có thực sự cùng parent/environment không?
2. CWD của Debug có khác vị trí `.env` không?
3. IDE có cấu hình loader/env file không, và file được tìm từ đường dẫn nào?
4. `DATABASE_HOST` trong terminal là **shell export tạm**, không tự có ở process được IDE tạo độc lập.
5. Loader có ưu tiên biến của process hiện có hay ghi đè bằng file không?

Hướng sửa: cấu hình **Run Configuration** hoặc loader trong ứng dụng theo hợp đồng dự án, không sửa User/Machine environment chỉ vì một phiên IDE không nhận giá trị.

## 45. Case study: file `.env` tạo trên Windows bị lỗi khi dùng ở Linux

**Bối cảnh:** file được lưu bằng một editor với UTF-8 BOM hoặc CRLF, rồi chuyển sang container Linux. Loader báo key đầu tiên không tìm thấy hoặc giá trị cuối dòng có ký tự lạ.

Quy trình chẩn đoán:

1. Xác nhận **codec, BOM và newline bytes thực**, không chỉ xem nội dung bằng editor.
2. Kiểm file có `EF BB BF` trước key đầu hoặc `0D 0A` ở cuối dòng không.
3. Kiểm **parser của container** chấp nhận BOM/CRLF thế nào.
4. Chuẩn hóa tệp theo contract dự án (ví dụ UTF-8 không BOM, LF), giữ nguyên value data.
5. Test lại trên đúng container/OS và loader phiên bản đích.

**Không sửa bằng `source` hoặc loại bỏ mọi `\r`/`\n` trong giá trị**: với trường multiline hợp lệ, làm thế có thể phá nội dung cấu hình. Cần phân biệt **dấu kết thúc record** với **ký tự thật trong quoted value**.

## 46. Case study: CI có secret đúng nhưng loader lại dùng file local

**Bối cảnh:** CI cung cấp `API_TOKEN` qua secret store. Một thay đổi loader khiến `override=True` ghi đè biến đã có bằng giá trị `API_TOKEN=placeholder` từ file `.env`.

Hậu quả có thể là job thất bại, gửi request nhầm endpoint hoặc dùng credentials không hợp lệ. Nếu file bị thay bởi người không tin cậy, việc ghi đè cấu hình còn là vấn đề bảo mật.

Cách phòng tránh:

- Tài liệu hóa **precedence**: CI/production secret source thắng file phát triển.
- Không tự nạp file phát triển vào production nếu không cần.
- Dùng `override=False` khi chính sách yêu cầu, nhưng vẫn **xác minh đúng loader/version**.
- Chỉ log **nguồn của cấu hình** (CI environment, local dotenv…), không log giá trị token.
- Nếu phát hiện input thiếu/không hợp lệ, **fail sớm** với error code rõ ràng.

Đây là lý do việc thay đổi một dòng gọi loader hoặc tùy chọn override phải được coi là **thay đổi hợp đồng vận hành**, không đơn thuần là refactor nhỏ.

## 47. Checklist chẩn đoán cấu hình dotenv không hoạt động

Khi một chương trình báo thiếu biến, sai giá trị hoặc lỗi parser:

1. **Xác định nơi lỗi:** process nào đọc biến — shell, app, container, IDE Debug, CI step hay process con?
2. **Xác định parser/loader cụ thể:** thư viện, framework, Docker CLI, Docker Compose hay runtime Node/Python?
3. **Xác định file thật:** path tuyệt đối, CWD, tên file, symlink và file có tồn tại không?
4. **Xác định đã gọi loader chưa:** một file tên `.env` tự nó không nạp vào OS environment.
5. **Đọc cú pháp theo parser:** `KEY=value`, `export`, quote, comment, escape và multiline có được hỗ trợ?
6. **Kiểm interpolation:** `$VAR`/`${VAR}` có được mở rộng hay giữ nguyên? Lấy giá trị tham chiếu từ đâu?
7. **Kiểm precedence:** CLI, process environment, file, fallback — nguồn nào thắng; có `override`?
8. **Kiểm missing/empty:** biến vắng mặt, `KEY=` hay bare key? Giá trị rỗng có hợp lệ không?
9. **Kiểm case sensitivity:** tên key trên Windows/Unix có bị viết khác chữ hoa/thường không?
10. **Kiểm duplicate keys:** có nhiều dòng cùng key, hoặc nhiều file config cùng khai báo?
11. **Kiểm encoding:** UTF-8, BOM, CRLF/LF; parser có cắt đúng `CR` và loại BOM không?
12. **Kiểm type:** `DEBUG=false` có được parse thành Boolean `false` không, hay bị coi là chuỗi truthy?
13. **Kiểm child inheritance:** app có truyền environment cho process con tại lúc tạo không?
14. **Kiểm IDE/CI:** runner có tạo process riêng và bỏ qua shell profile/loader dự kiến không?
15. **Kiểm container:** file phục vụ Compose interpolation hay `environment`/`env_file` của service?
16. **Kiểm security:** file do ai có quyền sửa; có bị `source`, `eval` hoặc shell invocation diễn giải thành mã không?
17. **Kiểm chẩn đoán:** chỉ in **key, source, format và trạng thái validation**, không in secret.
18. **Kiểm tác dụng phụ và exit code:** fail sớm trước khi tạo file, gọi API, mở kết nối hoặc triển khai nhầm môi trường.

Một chương trình khởi động đáng tin nên báo lỗi dạng:

```text
ERROR CONFIG: PORT must be an integer between 1 and 65535
source=process environment; key=PORT
```

Không cần in `PORT` thực tế nếu môi trường có thể nhạy cảm. Khi giá trị là bí mật, lỗi nên chỉ nói **thiếu/không hợp lệ** và nguồn liên quan.

## 48. Bài tập thực hành

Các bài dưới đây dùng **tệp cấu hình giả**, không chứa password/token thật. Với ví dụ `source`, chỉ giải thích hoặc thử trên file shell **do chính bạn tạo, hiểu hoàn toàn nội dung**, không source tệp nhận từ bên ngoài.

**Bài 1 — Ba loại biến.** Phân biệt biến shell Bash, biến environment của process và một entry trong file `.env`. Chỉ ra khi nào child process nhìn thấy một giá trị.

**Bài 2 — Cú pháp căn bản.** Tạo file thử chứa `APP_MODE=development`, `PORT=8080`. Tại sao hai dòng có thể giống Bash assignment nhưng không bảo đảm tương thích mọi dotenv parser?

**Bài 3 — Bash export.** So sánh `PORT=8080` và `export PORT=8080`. Dùng một Python child đọc `os.environ.get("PORT")` trong môi trường thử để kiểm chứng khác biệt.

**Bài 4 — Gán cho một command.** Giải thích `PORT=8080 python3 ...` khác `export PORT=8080` ở phạm vi ảnh hưởng sau khi command kết thúc.

**Bài 5 — PowerShell.** Chuyển `PORT=8080` thành đúng cú pháp PowerShell, sau đó phân biệt `$PORT` với `$env:PORT`.

**Bài 6 — CMD.** Chuyển `APP_TITLE=My Service` thành `set "APP_TITLE=My Service"`. Vì sao quote bao toàn bộ assignment được dùng?

**Bài 7 — `export` prefix.** Một parser không hỗ trợ `export NAME=value`. Dự đoán điều gì có thể xảy ra và chọn tập con cú pháp portable hơn.

**Bài 8 — Khoảng trắng.** So sánh `APP_TITLE=My Service` khi loader đọc dưới dạng dotenv với khi Bash thực thi trực tiếp. Viết dạng Bash hợp lệ.

**Bài 9 — Comment.** Phân tích `COLOR=blue#dark` và `PORT=8080 # comment`. Vì sao cần xác nhận quy tắc comment của đúng dotenv parser?

**Bài 10 — Quote.** So sánh dấu nháy đơn/kép của Bash với các khả năng loader có thể xử lý. Đặt một giá trị chứa `$NAME` và kiểm tra kết quả sau parse.

**Bài 11 — Backslash.** Với `MESSAGE="line1\nline2"`, xây hai kỳ vọng: parser giữ backslash nguyên văn hoặc chuyển thành newline. Thiết kế test phân biệt hai trường hợp.

**Bài 12 — Nội suy.** Tạo `HOST=localhost` và `URL=http://${HOST}:8080`. Liệt kê các khả năng khi parser bật hoặc tắt interpolation.

**Bài 13 — Missing expansion.** Nếu `URL=${UNDEFINED}/api`, cần chính sách nào cho tham chiếu không tồn tại? Tại sao không để parser tự đoán mà thiếu test?

**Bài 14 — Command substitution.** Giải thích vì sao `STAMP=$(date)` là **mã được thực thi** trong Bash nhưng không nên được parser dotenv thực thi.

**Bài 15 — Source.** Một `.env` chứa lệnh `cd`. Điều gì có thể xảy ra khi `source`, và tại sao dotenv parser thuần không nên xử lý nó như code?

**Bài 16 — `set -a`.** Giải thích vai trò `set -a; source ...; set +a` và ít nhất ba lý do mẫu này không bảo đảm an toàn hoặc không phục hồi trạng thái đầy đủ.

**Bài 17 — Parse vs load.** Với `python-dotenv`, so sánh `dotenv_values` và `load_dotenv`. Hàm nào chỉ trả mapping, hàm nào có thể thay `os.environ`?

**Bài 18 — Override.** Process có `PORT=9000` còn file `.env` có `PORT=8080`. Dự đoán giá trị khi dùng loader với `override=False` rồi thay thành `override=True` trên dữ liệu thử.

**Bài 19 — Empty vs unset.** So sánh biến không tồn tại, `EMPTY=` và một dòng bare `BARE`. Đặt chính sách parser/validation rõ thay vì dùng truthiness làm quy tắc duy nhất.

**Bài 20 — Kiểu dữ liệu.** Từ `DEBUG=false`, `PORT=8080` và `ALLOWED_ORIGINS=["https://example.invalid"]`, viết parser kiểu Boolean, integer và JSON array. Tại sao `bool("false")` sai mục tiêu?

**Bài 21 — Tên key.** Một tệp có `APP.NAME=x` và `APP-NAME=y`. Những tên nào không phù hợp mẫu identifier Bash thông dụng? Đề xuất quy ước key portable.

**Bài 22 — Khóa trùng.** Tệp có hai dòng `PORT` khác nhau. Thiết kế chiến lược phát hiện trùng và policy báo lỗi thay vì ngầm phụ thuộc parser.

**Bài 23 — Multiline.** So sánh một value có newline thật trong double quote với value chứa hai ký tự `\` và `n`. Khi nào nên chuyển sang file riêng/secret manager?

**Bài 24 — BOM/CRLF.** Xác định vì sao BOM trước tên key đầu hoặc CR còn sót ở cuối value có thể khiến ứng dụng không khớp cấu hình. Chọn UTF-8 không BOM và LF cho fixture thử.

**Bài 25 — CWD.** Viết hai cách chọn file `.env` trong Python: theo `Path.cwd()` và theo `Path(__file__).resolve().parent`. Kịch bản IDE/CI nào khiến chúng chọn file khác?

**Bài 26 — CI precedence.** CI có `API_TOKEN` do secret manager cấp, local file có `API_TOKEN=placeholder`. Cấu hình loader/validation thế nào để không vô tình lấy placeholder và không lộ secret ra log?

**Bài 27 — Docker Compose.** Phân biệt `.env` để interpolation, `environment:` để khai báo môi trường container, và `env_file:` để lấy giá trị từ file. Vì sao có `APP_PORT` trong file `.env` không chứng minh container nhận biến ấy?

**Bài 28 — Docker CLI.** Nêu các lý do `docker run --env-file` không được coi là cách chạy `source .env`; tìm những cú pháp parser-specific cần xác minh khi chuyển từ Compose.

**Bài 29 — Truyền child environment.** Dùng `dotenv_values` và `os.environ.copy()` trong một chương trình thử, thêm `PORT` đã validate rồi truyền cho `subprocess.run(..., env=...)`. Vì sao không cần `shell=True`?

**Bài 30 — Windows.** Viết mẫu CMD `setlocal`/`endlocal` và PowerShell `try/finally` để đặt một biến tạm, sau đó giải thích vì sao environment của child đã chạy không tự cập nhật sau cleanup.

**Bài 31 — Bảo vệ secrets.** Một developer đã commit nhầm `.env` có token rồi thêm nó vào `.gitignore`. Vì sao chưa đủ? Nêu bước xử lý credentials và lịch sử repository phù hợp quy trình tổ chức.

**Bài 32 — Environment injection.** Một file cấu hình chưa tin cậy có thể thay `PATH` và những biến ảnh hưởng runtime. Giải thích rủi ro khi chạy process elevated và đề xuất whitelist những key được phép truyền.

**Bài 33 — IDE bug.** Terminal nhận `DATABASE_HOST` nhưng nút Debug không nhận. Xây checklist gồm parent process, CWD, Run Configuration, loader, path và precedence.

**Bài 34 — Phân loại lỗi.** Cho các triệu chứng: missing key, `PORT=abc`, giá trị `#` bị cắt, Docker container không có biến, PowerShell không nhận `KEY=value` và Bash `source` chạy command substitution. Phân loại thành lỗi parser, type, runtime/environment hay code execution.

**Bài 35 — Thiết kế tổng hợp.** Xây hợp đồng cấu hình cho một ứng dụng web thử: file `.env.example`, các key được phép, schema type/default, precedence CLI–process–file–default, chính sách secret, đường dẫn loader, BOM/newline, behavior khi thiếu/malformed, truyền cho child, CI/Docker/IDE và bộ negative tests. Chứng minh app có thể **khởi động nhất quán mà không `source .env`**.

## 49. Ghi nhớ

- **Dotenv là dữ liệu cho một parser cụ thể, không phải ngôn ngữ shell chuẩn.** Cùng một dòng `KEY=value` có thể có hành vi khác nhau giữa các loader.
- **Biến shell, environment của process và entry trong file `.env` là ba khái niệm khác nhau.** File nằm trên disk không tự được OS nạp vào mọi process.
- **Bash `KEY=value` chưa đồng nghĩa biến được export**, còn PowerShell cần `$env:KEY = 'value'` và CMD cần `set "KEY=value"`.
- **Dấu quote, comment `#`, escape `\n`, prefix `export` và nội suy `$VAR`/`${VAR}` phụ thuộc parser**. Không suy luận một loader giống Bash, Docker Compose hoặc thư viện khác.
- **`source .env` thực thi nội dung như shell code**, gồm command substitution và các lệnh có side effects; nó **không phải dotenv parser an toàn**.
- **`set -a` không khắc phục ranh giới dữ liệu/mã** và không tự phục hồi các biến, option hoặc tác dụng phụ của `source`.
- **Phân biệt parse mapping với mutate environment.** API như `dotenv_values` và `load_dotenv` có hợp đồng khác; child có thể nhận environment được cấp khi tạo.
- **Precedence phải được định nghĩa:** CLI, environment, dotenv và defaults có thể thắng nhau theo chính sách ứng dụng, không có một quy tắc chung cho mọi framework.
- **Environment values thường là chuỗi.** `DEBUG=false` không tự là Boolean false, `PORT=8080` không tự có kiểu integer; luôn parse và validate trước khi dùng.
- **Phân biệt missing, empty và invalid**, đồng thời kiểm duplicate keys, case sensitivity và những tên key gây xung đột giữa Windows/Unix.
- **UTF-8, BOM, CRLF/LF và multiline cần được kiểm tra ở cấp byte** khi chuyển file giữa editor Windows, Linux và container.
- **IDE terminal, Run/Debug process, CI runner và container có CWD/environment/loader khác nhau.** Đừng dùng một biến đặt trong terminal khác làm bằng chứng cho process đang lỗi.
- **Docker Compose `.env` để interpolation không mặc nhiên inject biến vào service.** `environment`, `env_file`, Docker CLI `--env-file` và Node/Python loaders cần được hiểu theo từng công cụ.
- **`.env` không phải secret manager**, không tự mã hóa, không được bảo vệ chỉ bằng `.gitignore`; cần secret injection, quyền file phù hợp và rotate khi lộ.
- **Không cho file cấu hình chưa tin cậy tự điều khiển `PATH`, nạp module hoặc ghép shell commands** của một process có nhiều quyền.
- **Kết quả đáng tin cậy cần được kiểm chứng bằng value sau parse, type, nguồn ưu tiên, process environment và exit status**, không bằng nội dung nhìn thấy trong terminal.

Hiểu rõ **sự khác nhau giữa cú pháp dotenv và cú pháp script shell** giúp bạn giữ tách biệt **cấu hình** với **mã thực thi**. Khi bộ nạp, schema, precedence, environment và quyền truy cập được quy định rõ, cùng một ứng dụng có thể chạy dự đoán được qua Bash, PowerShell, CMD, IDE, CI và container — mà không cần biến file `.env` thành một script nguy hiểm.
