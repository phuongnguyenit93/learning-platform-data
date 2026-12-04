# Thứ tự ưu tiên cấu hình do từng ứng dụng quyết định

## 1. Cùng một biến cấu hình, vì sao chạy hai lệnh lại cho kết quả khác?

Một kỹ sư đặt `APP_MODE=production` trong terminal, nhưng chương trình vẫn khởi động ở chế độ development. Người khác sửa `~/.config/tool/config.yaml`, song lệnh trong CI vẫn đọc cấu hình của dự án. Có trường hợp lệnh chạy từ một thư mục thì tìm đúng máy chủ, chuyển sang thư mục khác lại kết nối sang máy chủ thử nghiệm.

Những hiện tượng ấy không nhất thiết là lỗi của shell. **Mỗi ứng dụng có thể tự quyết định lấy cấu hình từ đâu, nguồn nào được ưu tiên, khi nào đọc lại và xử lý xung đột ra sao.** Các nguồn thường gặp gồm đối số dòng lệnh, biến môi trường, tệp dự án, tệp người dùng, cấu hình hệ thống, tham số do trình khởi chạy truyền và giá trị mặc định tích hợp. Không có một thứ tự “CLI luôn thắng environment rồi đến file” áp dụng cho tất cả công cụ.

Bài học thuộc chương **Môi trường công cụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng đến việc làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát, script và khác biệt Bash/PowerShell để tự động hóa an toàn, dễ kiểm tra. Ở bài này, trọng tâm là **xác định và kiểm chứng thứ tự ưu tiên cấu hình do chính ứng dụng định nghĩa**, thay vì nhầm các quy tắc của shell với quy tắc của ứng dụng.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **nguồn cấu hình**, **phạm vi áp dụng**, **thứ tự ưu tiên**, **chính sách gộp** và **giá trị hiệu lực**.
- Giải thích vì sao biến môi trường có tồn tại chưa chắc được ứng dụng sử dụng.
- Phân biệt **PATH tìm executable** với **cấu hình mà executable đọc**.
- Nhận diện cấu hình từ CLI flags, environment, config file, profile/project và defaults mà không giả định thứ tự cố định.
- Hiểu file `.env`, shell profile và công cụ launcher không tự là một hệ thống ưu tiên chung.
- Dùng những lệnh quan sát phù hợp để kiểm tra phạm vi và nguồn gốc cấu hình trong một số ứng dụng như Git, npm và pip.
- Kiểm tra từng giả thuyết bằng lời gọi cô lập, giữ bí mật khỏi log và không làm hỏng cấu hình máy.
- Viết script và CI có đầu vào cấu hình rõ, kiểm tra trạng thái và có khả năng tái lập.

### 1.2. Một ví dụ giả định để đặt vấn đề

Giả sử chương trình **ReportTool** (công cụ hư cấu trong bài) có khóa `output_format`:

```text
Built-in default:         output_format = text
System config:            output_format = csv
User config:              output_format = json
Project config:           output_format = yaml
Environment:             REPORTTOOL_FORMAT=xml
Command line option:      --format jsonl
```

**Không thể xác định giá trị hiệu lực chỉ từ danh sách trên.** Bạn phải xem ReportTool định nghĩa điều gì: CLI có ghi đè tất cả không? File project có được đọc khi có flag `--format` không? Environment chỉ dùng khi thiếu file không? Có chính sách từ chối một số nguồn trong chế độ bảo mật không?

Nếu tài liệu của ReportTool nói *“CLI overrides environment, environment overrides project configuration, project overrides user configuration, otherwise use default”*, lúc đó mới suy ra kết quả là `jsonl`. Đây là **hợp đồng giả định cho ví dụ**, không phải quy tắc phổ quát.

## 2. Năm khái niệm thường bị gộp nhầm thành “ưu tiên”

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Nguồn (source)** | Giá trị đến từ đâu? | `--format json`, `APP_FORMAT`, `config.yml` |
| **Phạm vi (scope)** | Áp dụng cho ai và trong bao lâu? | Một process, một project, một user, cả máy |
| **Thứ tự ưu tiên (precedence)** | Khi nhiều nguồn cùng đặt một khóa, nguồn nào quyết định? | Chỉ khi công cụ đã công bố |
| **Chính sách gộp (merge semantics)** | Ghi đè toàn bộ hay gộp từng khóa/danh sách? | Map merge, list append, first-match |
| **Giá trị hiệu lực (effective value)** | Lệnh thực sự đang sử dụng giá trị gì? | JSON khi chạy một lệnh cụ thể |

### 2.1. Phạm vi rộng không đồng nghĩa ưu tiên cao

Cấu hình **system-wide** có phạm vi rộng, nhưng ứng dụng có thể ưu tiên tệp ở project vì muốn cho mỗi dự án tự tùy chỉnh. Ngược lại, một chính sách bảo mật cấp tổ chức có thể **không cho phép** người dùng ghi đè, dù có biến môi trường hoặc flag. Đây là quyết định của ứng dụng/chính sách triển khai.

Không diễn dịch “cấp hệ thống” thành “ưu tiên mạnh nhất” hoặc “cấp dự án” thành “luôn mạnh nhất”.

### 2.2. Được đọc sau chưa chắc được ưu tiên

Một ứng dụng có thể nạp file hệ thống rồi nạp file người dùng theo kiểu **last assignment wins**. Nhưng ứng dụng khác có thể dùng **first nonempty value wins**: nếu đã có biến môi trường, nó bỏ qua các file sau. Một công cụ thứ ba có thể gộp từng phần của file.

“Đọc sau” và “ưu tiên cao” chỉ tương đương nếu bạn biết chính sách nạp/gộp của ứng dụng. Đừng suy ra thứ tự bằng cách thấy các file được mở trong một log.

### 2.3. Có mặt một giá trị và chấp nhận giá trị là hai chuyện

Nguồn A có thể đặt `timeout=abc` nhưng ứng dụng yêu cầu integer. Có công cụ báo lỗi ngay; có công cụ dùng mặc định; có công cụ bỏ khóa sai rồi tìm nguồn thấp hơn. Tất cả đều phụ thuộc vào **quy tắc validate/fallback của ứng dụng**.

Vì thế, kiểm tra một biến có tồn tại bằng `echo` không chứng minh ứng dụng đã nhận giá trị ấy.

### 2.4. Ưu tiên thường được tính theo khóa, không theo “cả file”

Ví dụ file project chỉ đặt `timeout`, còn file user đặt `proxy`. Ngay cả khi project có ưu tiên cao hơn, ứng dụng có thể dùng `timeout` từ project và `proxy` từ user. Đây là **merge theo key**, không phải “project file thắng nên tất cả giá trị user biến mất”.

Với cấu hình lồng nhau hoặc danh sách, kết quả có thể khác: ứng dụng có thể ghi đè toàn bộ map, gộp sâu (deep merge), append list hoặc xem một danh sách ở lớp cao là thay thế danh sách lớp thấp. Cần xem quy tắc **của từng loại cấu hình**.

### 2.5. Một số cấu hình được giải quyết ở thời điểm khác nhau

Ứng dụng có thể đọc environment **khi khởi động**, file config **khi mở project**, và một vài tùy chọn **khi xử lý mỗi request**. Sửa file sau khi chương trình chạy chưa chắc có hiệu lực ngay. Tương tự, sửa biến môi trường của shell cha không tự đẩy thay đổi vào tiến trình con **đã chạy trước đó**.

**Thời điểm lấy cấu hình** là một phần của hợp đồng; đừng suy rằng “giá trị đã sửa rồi” nghĩa là process đang chạy đã nhận nó.

## 3. Mô hình nhiều lớp: ứng dụng là nơi quyết định cuối cùng

```mermaid
flowchart TD
    A["Người dùng / CI / service"] --> B["Shell, IDE hoặc launcher"]
    B --> C["Executable được tìm theo PATH hay đường dẫn rõ"]
    C --> D["Ứng dụng khởi động"]
    E["CLI flags và đối số"] --> D
    F["Environment của process"] --> D
    G["Project config / config được chỉ định"] --> D
    H["User và system config"] --> D
    I["Defaults / policy / runtime API"] --> D
    D --> J{"Quy tắc nạp, ưu tiên, gộp, validate của ứng dụng"}
    J --> K["Effective configuration"]
    K --> L["Hành vi lệnh / kết quả / mã thoát"]
```

Sơ đồ cho thấy hai ranh giới:

1. **Shell/launcher** quyết định executable nào chạy và truyền environment/arguments như thế nào.
2. **Ứng dụng** quyết định cách giải quyết các nguồn cấu hình mà nó hỗ trợ.

Một tool có thể còn có **plugin**, **wrapper**, **SDK**, **remote policy** hoặc **server-side config**; các nguồn đó không xuất hiện trong sơ đồ đơn giản nhưng vẫn có thể tác động. Chúng cũng không tạo ra một quy tắc thứ tự chung cho mọi ứng dụng.

### 3.1. Công thức tư duy, không phải thuật toán bắt buộc

```text
effective_config =
  resolve(
    recognized_sources,
    key_specific_precedence,
    merge_rules,
    validation_rules,
    current_execution_context
  )
```

Không phải mọi chương trình đều có hàm `resolve` đúng như vậy. Công thức chỉ giúp người học đặt **câu hỏi đúng**, thay vì suy ra thứ tự từ tên file, dấu chấm trong `.env` hoặc quy ước của một tool khác.

## 4. Nguồn cấu hình ứng dụng thường gặp

| Nguồn | Hình thức ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **CLI flag/argument** | `tool --format json` | Có hỗ trợ không? Có được phép ghi đè policy không? |
| **Biến môi trường** | `TOOL_FORMAT=json` | Tên biến chính xác, case, tiến trình có nhận không? |
| **Config file chỉ định rõ** | `tool --config ./ci.yml` | Có thay thế hay bổ sung auto-discovery? |
| **Project/workspace file** | `./tool.yml`, `.toolrc` | Gốc project được xác định thế nào? Có tìm cha không? |
| **User file** | `~/.config/tool/config.yml` | HOME/XDG/APPDATA nào được dùng? |
| **System file** | `/etc/tool.conf` | Có chính sách quản trị khóa cấu hình không? |
| **Defaults của ứng dụng** | `timeout=30` | Có thay đổi giữa version hay platform không? |
| **Profile/launcher/wrapper** | Script khởi động đặt biến/flag | Ai tạo biến/flag và khi nào? |
| **Remote/managed config** | Máy chủ, secret manager, policy service | Có cache, TTL, override hoặc quyền ưu tiên riêng không? |
| **Plugin/extension** | Hook hoặc config bổ sung | Có thay đổi giá trị sau khi config chính được nạp không? |

### 4.1. Không phải ứng dụng nào cũng hỗ trợ mọi nguồn

Một tool có thể **chỉ** nhận flags, tool khác có thể đọc file + biến, một daemon có thể chủ yếu nhận cấu hình từ service manager, còn thư viện chạy trong process khác có thể được cấu hình qua object API. Không thể kết luận “thiếu file `.toolrc` nên tool chắc chắn dùng biến môi trường”.

### 4.2. Tên biến nhìn hợp lý chưa chắc có hiệu lực

Ví dụ bạn đặt `MYAPP_TIMEOUT=10` nhưng ứng dụng chỉ đọc `MYAPP_REQUEST_TIMEOUT`. Biến đầu tiên vẫn tồn tại trong environment, nhưng nó **không thuộc giao diện cấu hình** của ứng dụng.

Kiểm tra help/reference của đúng phiên bản; đừng chỉ đặt biến theo suy đoán tên rồi dùng một lần chạy thành công để kết luận biến được chấp nhận.

### 4.3. Biến môi trường không tự động là cấu hình

Shell biết cách lưu/truyền biến môi trường. Việc một ứng dụng **có đọc biến nào** và **ưu tiên ra sao** do ứng dụng quyết định. Ví dụ nhiều công cụ đọc `HOME` để tìm file, nhưng điều đó khác với việc cho phép `HOME` ghi đè khóa `endpoint`.

Tương tự, một biến có thể chỉ dùng để **chọn đường dẫn tới config**, không phải giá trị của một khóa cấu hình trực tiếp.

## 5. PATH quyết định tìm lệnh, không quyết định ưu tiên config

Một người chạy:

```text
tool --version
```

thấy version khác so với máy đồng nghiệp rồi kết luận “tệp cấu hình không được ưu tiên”. Nhưng trước hết phải xác định **lệnh `tool` đang chạy executable nào**. Có thể một bản cài ở thư mục khác nằm trước trên PATH, hoặc shell có alias/function/shim trùng tên.

### 5.1. Hai thứ tự độc lập

| Câu hỏi | Ai có vai trò chính? | Ví dụ |
| --- | --- | --- |
| **Tên `tool` trỏ đến gì?** | Shell/OS, PATH, alias, function, command cache/shim | `tool` từ `/opt/old/bin` thay vì `/opt/new/bin` |
| **Executable `tool` lấy `endpoint` từ đâu?** | Chính công cụ và lớp config/launcher của nó | Tệp project hay environment |

Việc sửa thứ tự PATH có thể **đổi version tool**, từ đó làm thay đổi cả quy tắc config. Nhưng PATH không trở thành một “bậc ưu tiên config” chỉ vì executable khác nhau.

### 5.2. Kiểm tra trong Bash

```bash
type -a tool
command -v tool
printf 'PATH=%s\n' "$PATH"
```

Các ví dụ thay `tool` bằng tên chương trình **đã biết**. `type -a` là tiện ích thường có trong Bash, có thể liệt kê các alias/function/executable cùng tên; `command -v` giúp xem shell sẽ nhận diện tên lệnh ra sao. Chúng **không** chứng minh config nào hiệu lực.

Nếu trong môi trường Bash có hash table lưu vị trí lệnh đã tìm, việc đổi PATH và cách shell lưu cache có thể ảnh hưởng quan sát. Cần kiểm tra lại bằng cách có chủ đích, không tự sửa profile toàn máy.

### 5.3. Kiểm tra trong PowerShell

```powershell
Get-Command tool -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source

$env:Path -split ';'
```

Trong PowerShell, alias, function, cmdlet và executable có quy tắc phân giải tên lệnh. `Get-Command -All` cho biết những tên trùng nhau có thể được nhận diện. Trên Windows có thể dùng thêm `where.exe tool` cho executable được tìm theo cơ chế Windows; `where.exe` không phải công cụ tìm alias/function PowerShell.

### 5.4. Version là một đầu vào của quy tắc ưu tiên

Ngay cả khi hai máy gọi cùng một tên executable, phiên bản khác có thể:

- Đổi tên biến môi trường được hỗ trợ.
- Bỏ một vị trí tìm config cũ.
- Thay cách merge danh sách.
- Bật một mặc định mới hoặc thắt chặt chính sách bảo mật.
- Đổi cú pháp lệnh quan sát config.

Hãy ghi **đường dẫn executable, phiên bản, OS và shell** trong một báo cáo tái hiện lỗi. Không giả định tài liệu của phiên bản mới mô tả hoàn toàn hành vi phiên bản cũ.

## 6. Environment của process: ai truyền cho ai?

Khi shell khởi chạy chương trình con, chương trình thường nhận **một bản environment của tiến trình tại thời điểm được tạo**. Các biến ở tài khoản, terminal, IDE, container runtime hoặc CI có thể được tổng hợp/ghi đè trước khi process nhận chúng.

### 6.1. Bash: biến shell chưa export khác biến môi trường

```bash
TOOL_MODE=local
printf 'Shell variable: %s\n' "$TOOL_MODE"

# Trong Bash, biến chưa export không nhất thiết có ở child process:
env | grep '^TOOL_MODE=' || true

export TOOL_MODE
env | grep '^TOOL_MODE=' || true
```

Đoạn này cố ý đổi một biến **trong phiên thử nghiệm hiện tại**, không lưu lâu dài. Nếu `TOOL_MODE` đã tồn tại/export từ trước, thí nghiệm kiểm tra trạng thái ban đầu sẽ khác; nên thực hành trong terminal riêng không chứa cấu hình quan trọng.

**Chú ý:** `env` hiển thị nhiều biến có thể chứa bí mật. Ví dụ dùng `grep` lọc đúng tên biến demo; không chạy `env` trần rồi gửi toàn bộ output lên log công khai.

### 6.2. Bash: biến chỉ dành cho một lời gọi

```bash
TOOL_MODE=ci env | grep '^TOOL_MODE=ci$'
```

Một biến gán trước tên lệnh có thể áp cho environment của **lời gọi lệnh đó**. Đây là cách thuận tiện để thử một cấu hình mà không cần sửa `~/.bashrc` hay file global.

Tuy nhiên, nếu ứng dụng không đọc `TOOL_MODE`, phép thử chỉ chứng minh biến đã được truyền cho process `env`, **chưa chứng minh ứng dụng thật sử dụng nó**.

### 6.3. PowerShell: `$env:` sửa environment của process

```powershell
$previous = [Environment]::GetEnvironmentVariable(
    'TOOL_MODE', 'Process'
)

try {
    $env:TOOL_MODE = 'ci'
    [Environment]::GetEnvironmentVariable('TOOL_MODE', 'Process')
}
finally {
    if ($null -eq $previous) {
        Remove-Item Env:TOOL_MODE -ErrorAction SilentlyContinue
    } else {
        $env:TOOL_MODE = $previous
    }
}
```

Điểm quan trọng: **environment variables của process không có cùng cơ chế scope lexical như biến PowerShell bình thường**. Nếu bạn đổi `$env:TOOL_MODE` bên trong `& { ... }`, đừng tự giả định nó tự khôi phục khi ra khỏi scriptblock. Mẫu trên lưu giá trị trước, dùng `try/finally` và khôi phục rõ ràng.

Ở Windows PowerShell 5.1, những thao tác gán chuỗi rỗng/xóa env có thể khác so với PowerShell 7; mẫu dùng `Remove-Item` khi ban đầu chưa có biến để tránh để sót trạng thái.

### 6.4. Windows User/Machine environment khác process hiện tại

```powershell
[Environment]::GetEnvironmentVariable('TOOL_MODE', 'Process')
[Environment]::GetEnvironmentVariable('TOOL_MODE', 'User')
[Environment]::GetEnvironmentVariable('TOOL_MODE', 'Machine')
```

Trong PowerShell trên Windows, ba lời gọi dùng mục tiêu khác nhau để **quan sát**. Việc một giá trị được ghi ở User/Machine không tự làm một service, IDE hay terminal đã khởi chạy trước đó nhận thay đổi. Các phiên mới còn phụ thuộc launcher và chính sách môi trường.

Không sửa Machine environment/registry chỉ để điều tra thứ tự ưu tiên của một tool.

### 6.5. CMD: `set` khác ghi biến lâu dài

```bat
set "TOOL_MODE=demo"
echo %TOOL_MODE%
```

Trong `cmd.exe`, `set` thay environment của phiên hiện tại và tiến trình con tương ứng, không mặc định thay cấu hình bền vững của tài khoản. Nếu cần thử trong môi trường tạm của batch:

```bat
@echo off
setlocal
set "TOOL_MODE=demo"
echo Mode in batch: %TOOL_MODE%
endlocal
```

Tính chất môi trường không trả lời câu hỏi “tool ưu tiên TOOL_MODE hay file cấu hình”: đó vẫn là quyết định của tool.

### 6.6. Tiến trình cha đang chạy có thể giữ environment cũ

Bạn thay cấu hình environment của tài khoản, rồi mở một tab terminal mới **bên trong IDE đã mở từ trước**. Tab ấy có thể nhận biến từ **process IDE cũ**, không phải từ thiết lập mới nhất. Vì vậy nên phân biệt:

- Giá trị được lưu ở nơi quản lý biến.
- Giá trị mà process launcher thực có.
- Giá trị mà process tool nhận.
- Giá trị mà tool thực sự dùng sau khi đọc nguồn config khác.

Muốn xác định lỗi nằm ở đâu, kiểm tra từng ranh giới chứ không sửa biến lặp lại nhiều lần.

## 7. Tệp `.env` không được shell hay mọi ứng dụng tự đọc

Một file như:

```dotenv
TOOL_MODE=development
TOOL_ENDPOINT=https://example.invalid
```

chỉ là **tệp văn bản có quy ước do một loader định nghĩa**. Bash không tự đọc file `.env` trong mọi thư mục; PowerShell cũng không tự áp dụng nội dung đó; ứng dụng native càng không bắt buộc phải hiểu format ấy.

### 7.1. Ai nạp `.env`?

Một ứng dụng/framework có thể có thư viện `dotenv`; một IDE có thể có tính năng môi trường cho cấu hình chạy; một công cụ container có thể dùng file với ngữ nghĩa riêng. Các trường hợp ấy **không nhất thiết cùng quy tắc**:

- File tìm ở current working directory, project root hay đường dẫn được chỉ định?
- File nạp khi import module, khi khởi chạy process hay trước mỗi tác vụ?
- Có ghi đè biến đã tồn tại trong environment không?
- Có hỗ trợ dấu quote, escape, Unicode, variable interpolation, multiline không?
- Biến có được export sang process con hay chỉ nằm trong đối tượng config?

Không thể suy câu trả lời chỉ từ phần mở rộng `.env`.

### 7.2. Hai chính sách nạp đối lập đều hợp lý

Ví dụ giả định với `TOOL_MODE`:

| Chính sách loader | Environment có sẵn `production` | File `.env` ghi `development` | Kết quả |
| --- | --- | --- | --- |
| **Fill missing only** | Có | Có | `production` |
| **Override existing** | Có | Có | `development` |

Cả hai chính sách có thể được triển khai, tùy thư viện/option. Vì thế, câu “biến của shell luôn thắng `.env`” **không phải định luật**. Cần kiểm tra loader của đúng app/version.

### 7.3. Không `source` một file chưa tin cậy để “áp dụng env”

Trong Bash, `source file` hoặc `. file` là **thực thi file như mã shell**, không chỉ parse dữ liệu `KEY=value`. Nếu file chứa lệnh, command substitution, redirection hoặc shell syntax nguy hiểm, nó có thể chạy với quyền hiện tại của bạn.

**Không tự động source file `.env` tải từ Internet hoặc lấy từ người lạ.** Hãy dùng parser của ứng dụng với hợp đồng đã biết, kiểm soát quyền đọc và không đưa secrets vào source control.

### 7.4. File `.env` không đồng nghĩa file cấu hình ứng dụng

Ứng dụng có thể đọc giá trị trực tiếp từ YAML/JSON/TOML mà không dùng environment; ứng dụng khác có thể nạp `.env` rồi đọc environment; cũng có app dùng cả hai với ưu tiên cụ thể. Hai cách đó tạo **đường đi khác nhau**, nên cùng một tên khóa chưa chắc cùng hành vi.

## 8. Tìm config: current directory, project root, HOME và XDG không giống nhau

Một tệp đặt đúng tên nhưng sai vị trí tìm kiếm vẫn có thể bị ứng dụng **bỏ qua hoàn toàn**. Trước khi tranh luận thứ tự ưu tiên, hãy biết ứng dụng **có phát hiện được nguồn đó không**.

### 8.1. Current working directory là thuộc tính của process

Trong Bash:

```bash
pwd
printf 'HOME=%s\n' "$HOME"
```

Trong PowerShell:

```powershell
Get-Location
$HOME
[Environment]::CurrentDirectory
```

Đường dẫn làm việc của PowerShell và current directory mà một số API .NET/native dùng có thể **khác nhau trong một số ngữ cảnh/host/provider**. Không suy rằng mọi ứng dụng đều tự tìm config ở cùng một chỗ chỉ vì prompt PowerShell hiển thị thư mục A.

### 8.2. File project có thể được tìm từ thư mục hiện tại hoặc theo cây cha

Một số tool tìm một marker project trước (ví dụ thư mục chứa file khai báo project), sau đó nạp config tương ứng. Tool khác tìm từ working directory lên các thư mục cha, có điểm dừng như root filesystem, root repository hoặc home. Có tool chỉ đọc config khi bạn chỉ rõ bằng flag.

Ví dụ một dự án:

```text
/work/project/
  config.tool
  src/
    module/
```

Nếu gọi `tool` từ `/work/project/src/module`, có thể có ba kết quả tùy quy tắc:

- Tool tìm lên cha và nạp `/work/project/config.tool`.
- Tool chỉ nhìn working directory và **không tìm thấy** config.
- Tool nhận project root từ một tham số/metadata khác và nạp file tương ứng.

Đừng gán cho mọi CLI hành vi “tự tìm đến Git repository root” nếu ứng dụng không nói như vậy.

### 8.3. HOME, USERPROFILE, APPDATA và XDG

Một số ứng dụng Unix dùng `HOME`/`XDG_CONFIG_HOME` để xác định tệp người dùng. Ứng dụng Windows có thể dùng `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, registry hoặc API thư mục đặc biệt; một ứng dụng đa nền tảng có thể dùng quy tắc riêng theo OS.

**XDG Base Directory Specification** nêu quy ước cho một nhóm ứng dụng, không buộc mọi tool tuân theo. Đặt `XDG_CONFIG_HOME` không có nghĩa tất cả ứng dụng Windows và Unix sẽ đổi đường dẫn config.

### 8.4. Cấu hình do flag chỉ định có thể thay thế hoặc bổ sung

Hai tool đều hỗ trợ `--config ./custom.yml` nhưng có thể hiểu khác:

1. **Exclusive:** chỉ nạp custom file, bỏ auto-discovery.
2. **Supplemental:** nạp các file mặc định rồi gộp custom file.
3. **Priority list:** đọc custom file đầu tiên, fallback sang các file khác khi thiếu khóa.
4. **Per-command:** chỉ một số subcommands dùng flag; các subcommands khác có logic riêng.

Trước khi kết luận `--config` “có ưu tiên cao nhất”, cần xác minh nó **đổi tập nguồn hay đổi giá trị nào**.

### 8.5. Include và import có thể tạo thêm một tầng ưu tiên

Ví dụ file:

```yaml
# Cấu trúc giả định; không phải schema của tool cụ thể
include:
  - common.yml
timeout: 10
```

Tool có thể áp `common.yml` trước rồi cho `timeout=10` ghi đè, hoặc áp include sau, hoặc cấm include vì lý do bảo mật. Tệp được chỉ định ngoài còn có thể include một tệp khác theo đường dẫn **tương đối với file chứa include** thay vì working directory.

Cần biết cơ chế giải quyết đường dẫn include, thứ tự đọc, xử lý vòng lặp include và phạm vi được phép đọc. Không tự tin rằng “file config cuối cùng” luôn thắng mà bỏ qua include.

## 9. Merge theo khóa, list và đối tượng lồng nhau

Khi nhiều nguồn cùng chứa cấu hình, “ưu tiên” thường không phải một phép chọn nguyên file. Mô hình sau minh họa **ba cách gộp khác nhau**, hoàn toàn tùy ứng dụng:

```yaml
# lower layer
server:
  host: service.internal
  port: 8080
plugins:
  - audit
  - metrics
```

```yaml
# higher layer
server:
  port: 9090
plugins:
  - tracing
```

### 9.1. Shallow merge: object cấp trên thay cả object cấp dưới

Kết quả có thể là:

```yaml
server:
  port: 9090
plugins:
  - tracing
```

Khóa `host` mất vì object `server` cấp trên thay toàn bộ object cấp dưới. Không phải ứng dụng nào cũng gộp sâu.

### 9.2. Deep merge: thay riêng khóa bên trong

Kết quả có thể là:

```yaml
server:
  host: service.internal
  port: 9090
plugins:
  - tracing
```

Đây là **deep merge cho object**, đồng thời ví dụ giả định chính sách **replace list** cho `plugins`.

### 9.3. Append list: plugin ở các nguồn cùng tồn tại

Một tool khác có thể giữ:

```yaml
plugins:
  - audit
  - metrics
  - tracing
```

Nhưng app có thể còn loại trùng, ưu tiên thứ tự load hoặc coi list là set. Đừng suy rằng **mọi list được append** nếu một key dạng list của cùng app append ở chỗ khác.

### 9.4. Giá trị `null`, rỗng và khóa thiếu khác nhau

Một nguồn có:

```yaml
proxy: null
timeout: 0
name: ""
```

Ba giá trị trên **khác với không có khóa**. Có ứng dụng coi `null` là “xóa giá trị kế thừa”; có ứng dụng coi là missing và fallback; có ứng dụng từ chối. `timeout: 0` có thể nghĩa tắt timeout, timeout tức thời hoặc lỗi tùy hợp đồng.

Khi thử ưu tiên, đừng chỉ thử một giá trị chuỗi bình thường. Hãy kiểm tra cả **khóa thiếu, giá trị rỗng, giá trị không hợp lệ và giá trị false/0** theo quy tắc ứng dụng.

### 9.5. Thứ tự giữa hai file cùng cấp cũng cần quy tắc

Ứng dụng có thể chấp nhận nhiều file từ một danh sách:

```text
tool --config base.yml --config deploy.yml
```

Có tool nhận chỉ file cuối, có tool nhận nhiều file theo thứ tự, có tool báo lỗi nếu lặp flag. Tương tự, nhiều biến môi trường có tiền tố tương tự có thể ánh xạ tới cùng key và bị từ chối. **Đừng tự suy “flag xuất hiện sau thắng”** nếu chưa đọc đặc tả CLI.

## 10. Nguồn ưu tiên có thể thay đổi theo lệnh con và mục tiêu

Trong nhiều ứng dụng, một lệnh `tool` có subcommands:

```text
tool run
tool build
tool deploy
tool config
```

Mỗi lệnh con có thể:

- Chỉ hỗ trợ một tập flag nhất định.
- Đọc file cấu hình khác.
- Dùng default khác cho cùng tên khóa.
- Có thêm cấu hình từ project, workspace, account hoặc remote.
- Gửi request đến server; server áp chính sách **sau** khi client đã giải quyết config cục bộ.

Ví dụ giả định, `tool deploy` có thể buộc dùng target do tổ chức quản lý, dù `tool run` cho phép biến môi trường `TOOL_TARGET` ghi đè. Quy tắc “TOOL_TARGET luôn mạnh hơn file config” vì thế có thể đúng với một lệnh con nhưng sai với lệnh khác.

### 10.1. Client config không nhất thiết là server config

Một CLI có thể đọc `--region` để **chọn endpoint**, nhưng request gửi đi vẫn bị server áp policy về quota, quyền hoặc cấu hình tổ chức. Lệnh hiển thị `config get region` ở client không chứng minh server đang áp một region cụ thể nếu server có routing/policy riêng.

### 10.2. Chính sách được khóa và nguồn không được phép

Một cấu hình như `allow_insecure_tls=false` có thể bị **lock** bởi chính sách bảo mật. Nếu tool từ chối `--allow-insecure-tls` trong môi trường managed, đó không nhất thiết là lỗi thứ tự; có thể là hành vi có chủ đích.

Không hướng dẫn vượt policy bằng cách sửa file config ẩn, registry hoặc startup script. Cần xác định chủ sở hữu cấu hình và thay đổi qua quy trình hợp lệ.

### 10.3. Override tại runtime có thể không persist

Một flag `--timeout 5` có thể chỉ dùng cho **một lệnh**, không tự ghi lại file cấu hình. Một lệnh `tool config set timeout 5`, nếu được hỗ trợ, có thể ghi vào **store** cụ thể và ảnh hưởng các lời gọi sau.

Đừng nhầm “lệnh chạy với giá trị mới” và “cấu hình đã được cập nhật lâu dài”. Trong bài thực hành, ưu tiên flag/env **tạm thời** thay vì ghi config toàn máy.

## 11. Git: một ví dụ có nhiều cấp cấu hình và nguồn gốc

Git là ví dụ hữu ích vì nó có nhiều cấp config, đồng thời còn có **biến môi trường riêng** ảnh hưởng một số hành vi. Tuy vậy, ngay trong Git cũng không có một câu “mọi giá trị CLI > env > repo > user > system” áp dụng tuyệt đối cho mọi tính năng.

### 11.1. Các cấp file Git thường gặp

| Cấp | Phạm vi | Ghi chú |
| --- | --- | --- |
| System | Cài đặt Git/OS | Dùng cho nhiều người dùng theo môi trường cài |
| Global | Tài khoản hiện tại | Có thể bao gồm vị trí kiểu home/XDG tùy Git |
| Local | Repository hiện tại | Thường ở config của repository |
| Worktree | Một worktree khi tính năng được bật | Không phải mọi repository đều bật cơ chế này |
| Command | Cấu hình đưa qua lời gọi Git, ví dụ `-c` | Chỉ áp cho lời gọi tương ứng |

Với **các giá trị config cùng khóa trong những file được nạp** theo quy tắc thông dụng của Git, cấp cụ thể hơn thường có ưu tiên hơn cấp rộng hơn; tùy cơ chế worktree và option, config tại command có thể ghi đè giá trị file. Nhưng Git còn có include, biến môi trường, cấu hình repo có điều kiện và những API riêng: **phải kiểm tra khóa và lệnh cụ thể**.

### 11.2. Quan sát một khóa mà không sửa file

Nếu Git đã cài:

```bash
git --version
git config --show-origin --get core.autocrlf
```

Lệnh `--show-origin` có thể cho biết nguồn file hoặc nguồn cấu hình tương ứng khi khóa có giá trị. Nếu khóa **không tồn tại**, `git config --get` có thể trả exit code khác 0 và không in gì; không tự coi đó là lỗi Git bị hỏng.

**Không công khai output của `git config --list` trên máy thật mà chưa kiểm tra:** nó có thể chứa URL riêng, email, credential-related fields hoặc các giá trị nhạy cảm của môi trường.

### 11.3. Override chỉ trong một lời gọi Git

```bash
git -c core.quotePath=false config --get core.quotePath
```

Ví dụ này chỉ **đọc** một giá trị dưới override tạm thời, không ghi lại `.git/config` hoặc cấu hình global. `core.quotePath` là một khóa Git dùng cho cách hiển thị tên đường dẫn ở một số ngữ cảnh; không phải biến môi trường của shell.

Đừng hiểu `git -c ...` là cách viết config bền vững. Muốn thay lâu dài sẽ là một hành động cấu hình khác, cần chọn đúng scope và có quyền chỉnh sửa.

### 11.4. Biến môi trường Git có ngữ nghĩa riêng, không là toàn bộ bảng config

Ví dụ Git có các biến môi trường cho **đường dẫn repository**, **danh tính author/committer** hoặc cách lấy config. Chúng không nhất thiết ánh xạ đơn giản 1:1 tới `git config key=value`, và mức ưu tiên có thể liên quan lệnh đang thực hiện.

Không giả định có thể lấy mọi khóa `user.name`, `core.editor`, `remote.origin.url` rồi đặt một biến tên viết hoa tương ứng để override thành công.

### 11.5. IncludeIf và worktree khiến thứ tự cần được quan sát thực tế

Git có cơ chế include có điều kiện, ví dụ tùy repository path hoặc nhánh trong một số phiên bản. Một user config vì thế có thể **gián tiếp nạp thêm file**, tạo các giá trị tưởng như không thấy trong file chính.

Một cách điều tra là quan sát **khóa cụ thể cùng source/scope**, ở **đúng repository và đúng executable version**, thay vì đọc một file global rồi kết luận toàn bộ trạng thái.

### 11.6. Tránh sửa config Git ngoài phạm vi bài tập

Các lệnh kiểu `git config --global ...` hoặc `git config --system ...` có thể ảnh hưởng công việc khác, chữ ký commit, proxy, đường dẫn và cả hành vi bảo mật. Trong bài này chỉ dùng các lệnh **read-only** và override tạm bằng `-c`.

## 12. npm: thứ tự config có quy tắc riêng của npm

npm cung cấp một ví dụ khác với nhiều nguồn giá trị. Ở các phiên bản npm thông dụng, tài liệu của npm mô tả một trật tự cấu hình phổ biến từ ưu tiên cao xuống thấp gồm **flags dòng lệnh, environment có tên được npm nhận, file `.npmrc` cấp project, user, global và config tích hợp**. Đây là **quy tắc npm**, không phải quy tắc chung của CLI.

### 12.1. Các nguồn npm đáng phân biệt

| Nguồn npm | Ví dụ hình thức | Điểm cần chú ý |
| --- | --- | --- |
| CLI option | `npm --audit=false ...` | Chỉ áp cho lời gọi tương ứng |
| Environment được npm đọc | `npm_config_audit=false` | Tên/cách chuyển kiểu theo npm |
| Project `.npmrc` | File của project | Chịu ảnh hưởng context và chế độ chạy |
| User `.npmrc` | File của người dùng | Có thể đổi vị trí qua cấu hình/npm options |
| Global `npmrc` | File cấu hình cấp cài đặt | Không đồng nhất với từng project |
| Built-in defaults | Giá trị npm cung cấp | Có thể đổi qua version |

Một trường hợp đáng chú ý: **project `.npmrc` không phải lúc nào cũng được đọc giống nhau**, chẳng hạn khi npm chạy ở global mode. Do đó phải xác định phiên bản và kiểu lời gọi thay vì chỉ đọc tên file.

### 12.2. Quan sát một khóa không cần ghi config

Nếu npm đã cài:

```bash
npm --version
npm config get audit
```

`audit` là một khóa minh họa tương đối an toàn khi chỉ đọc, thường có giá trị boolean. Để thử override chỉ trong lời gọi:

```bash
npm --audit=false config get audit
```

Đây là ví dụ của **cú pháp npm**; nếu phiên bản npm đích không hỗ trợ hành vi tương ứng, hãy dùng hướng dẫn của chính phiên bản đó. Không viết vào `.npmrc` chỉ để xem ưu tiên giữa flag và file.

### 12.3. Một biến môi trường có tiền tố phù hợp

Trong Bash có thể thử một biến chỉ cho process:

```bash
npm_config_audit=false npm config get audit
```

Ví dụ này không sửa biến bền vững. Nhưng **không suy ra bất kỳ tên `npm_config_XXX` nào cũng là khóa npm hợp lệ**. Cần kiểm tra tên option, kiểu giá trị, trường hợp chữ hoa/thường và cách npm xử lý trong phiên bản tương ứng.

### 12.4. Không dump config npm để chia sẻ công khai

Các key liên quan registry, scope, token hay auth có thể nhạy cảm. Những lệnh in **toàn bộ** cấu hình hoặc đường dẫn file có thể làm lộ thông tin nội bộ nếu bị copy vào issue tracker.

Ưu tiên kiểm tra **một khóa không nhạy cảm**. Nếu buộc phải lấy thông tin chi tiết để chẩn đoán, lưu cục bộ theo chính sách bảo mật và che URL, token, username hoặc đường dẫn nhạy cảm trước khi chia sẻ.

### 12.5. npm config khác shell PATH và Node runtime config

Bạn có thể có nhiều executable `npm` trên PATH, mỗi bản đi kèm Node/npm version và quy tắc defaults khác. Một biến như `NODE_OPTIONS` liên quan Node runtime, **không phải mọi key cấu hình npm**. Đừng gộp chúng vào một thứ tự ưu tiên duy nhất chỉ vì cùng thuộc hệ sinh thái JavaScript.

## 13. pip: CLI, environment và nhiều nơi lưu config

pip cũng hỗ trợ cấu hình từ **command line**, **biến môi trường** và **config files**. Các phiên bản pip thông dụng mô tả ưu tiên chung từ cao đến thấp là **CLI option, environment và config file**; trong nhóm config file có thể có vị trí global, user, site/virtual-environment và vị trí được chỉ định qua `PIP_CONFIG_FILE`. Các file này có **thứ tự nạp riêng** do pip định nghĩa.

### 13.1. Đây không phải quy tắc Python nói chung

Thứ tự của pip là một **giao diện cấu hình của pip**. Nó không thể dùng để kết luận precedence của Python interpreter, `pytest`, `ruff`, `black` hoặc một tool được cài bằng pip. Mỗi tool có thể hỗ trợ config files, environment và flags theo cách riêng.

### 13.2. Quan sát phiên bản, rồi xem nguồn nếu cần

```bash
python -m pip --version
python -m pip config debug
```

Lệnh `python -m pip` giúp xác định pip gắn với **Python interpreter đã gọi** thay vì một executable `pip` vô tình nằm ở nơi khác trên PATH. `pip config debug` có thể liệt kê vị trí config và giá trị đã biết theo phiên bản hỗ trợ.

**Cảnh báo bảo mật:** output debug có thể chứa đường dẫn người dùng, index URL, thông tin xác thực hoặc dữ liệu riêng. **Không sao chép nguyên output** lên kênh công khai; chỉ trích phần cần thiết, đã che bí mật.

### 13.3. Biến `PIP_CONFIG_FILE` điều khiển nơi tìm file

Ở những phiên bản pip có hỗ trợ, `PIP_CONFIG_FILE` có vai trò **chỉ định file cấu hình để nạp theo quy tắc pip** và có thể ảnh hưởng thứ tự/tập file được đọc. Nó không phải một numeric value bình thường như timeout.

Đừng coi “config file được chỉ định rõ” đồng nghĩa “luôn bỏ mọi file mặc định”: cần kiểm tra hành vi của phiên bản pip thực tế. Tương tự, virtual environment có thể có cấu hình site riêng và thay đổi phạm vi áp dụng.

### 13.4. Không dùng `pip config set` trên máy dùng chung để làm thí nghiệm

Lệnh cấu hình có ghi có thể thay đổi proxy, index repository, chứng chỉ hoặc timeout của các công việc khác. Bài thực hành an toàn ưu tiên **quan sát**, ghi lại source/key và sử dụng lời gọi tạm thời khi cần, không ghi config bền vững.

### 13.5. Cẩn thận với chính sách package index

Việc đổi index URL để kiểm tra precedence có thể làm pip truy cập hệ thống bên ngoài, ảnh hưởng bảo mật chuỗi cung ứng và lộ thông tin. Không thử một server không tin cậy hay tắt kiểm tra chứng chỉ chỉ để chứng minh biến nào thắng.

Sử dụng các khóa không nhạy cảm, hoặc các trường hợp đọc cấu hình **không thực hiện network/install**, khi muốn quan sát precedence.

## 14. Một phản ví dụ hữu ích: GNU Make và option thay đổi precedence

Một số công cụ còn cho phép **thay quy tắc ưu tiên của chính chúng bằng một option**. Ví dụ với **GNU Make**, các biến có thể đến từ environment, file Makefile và command line. Trong hành vi thường gặp, phép gán biến trong Makefile có thể thay giá trị lấy từ environment, còn biến chỉ định trên command line thường có ưu tiên khác. GNU Make có option `-e` thay đổi cách xem trọng biến môi trường; directive `override` trong Makefile lại là một cơ chế riêng.

### 14.1. Minh họa khái niệm, không dùng để sửa Makefile thật

Giả sử một Makefile có:

```makefile
MODE = local
show:
	@printf 'MODE=%s\n' '$(MODE)'
```

Và lời gọi Bash:

```bash
MODE=ci make show
make MODE=release show
```

Kết quả phụ thuộc **GNU Make đã được chọn**, các thiết lập khác, cách viết assignment và option được dùng. Ví dụ cho thấy:

- Biến environment có mặt nhưng có thể **không thắng** assignment trong Makefile.
- Biến trên command line có thể được GNU Make xử lý ở cấp ưu tiên khác.
- Nếu dùng `make -e` hoặc directive `override`, quy tắc lại thay đổi.

Đừng khái quát toàn bộ Make từ ba dòng trên. Cũng đừng tự chạy `make` trong repository không quen: Makefile có thể thực thi lệnh ghi file, tải package hoặc thay đổi môi trường. Bài chỉ minh họa **cách ưu tiên có thể là đặc tính của chính công cụ và cả option của nó**.

### 14.2. Tên giống nhau không có nghĩa kiểu giống nhau

Một biến `MODE=ci` trong environment đi vào Make dưới dạng text; biến `MODE` trong Makefile còn có thể là recursively expanded hoặc simply expanded variable tùy toán tử assignment. Cách nó được **mở rộng về sau** là vấn đề khác với nguồn nào thắng.

Đây là ví dụ của việc “config precedence” và “evaluation semantics” có thể là hai trục độc lập.

## 15. Container, CI và service: nhiều tầng tạo environment trước khi app đọc config

Trong một job CI hay container, environment của ứng dụng thường được tạo từ **nhiều lớp orchestration**: runner defaults, pipeline variables, environment-specific settings, runtime flags, secrets, entrypoint script và launcher bên trong image.

Nhưng các lớp đó chỉ xác định **dữ liệu mà ứng dụng nhận**, không tự quy định cách ứng dụng kết hợp với file config riêng.

### 15.1. Phân biệt ba giai đoạn

```mermaid
flowchart TD
    A["CI / container / service settings"] --> B["Tạo environment và arguments cho process"]
    B --> C["Entrypoint / wrapper / startup script"]
    C --> D["Ứng dụng thực thi"]
    E["Config files mount / package / project"] --> D
    F["Application defaults / remote policy"] --> D
    D --> G["Ứng dụng áp precedence và validation"]
    G --> H["Effective settings"]
```

Nếu một biến không đến được process, lỗi nằm ở **tầng tạo environment**. Nếu biến đến được nhưng bị file project ghi đè hoặc app không hỗ trợ, lỗi nằm ở **tầng áp dụng config**.

### 15.2. Docker Compose: đừng trộn interpolation với environment trong container

Khi dùng Docker Compose, có ít nhất hai nhu cầu khác nhau:

1. Biến được dùng để **thay giá trị trong tệp Compose** lúc dựng mô hình dịch vụ (*interpolation*).
2. Biến môi trường được **truyền vào container/process** đang chạy.

Chúng không nhất thiết có cùng nguồn hay precedence. File `.env` dùng cho interpolation không tự đồng nghĩa mọi dòng trong đó sẽ xuất hiện như environment bên trong container.

Ví dụ cấu trúc:

```yaml
services:
  app:
    image: example/app:1.0
    environment:
      APP_MODE: production
```

Ngay cả khi container nhận `APP_MODE=production`, ứng dụng vẫn có thể đọc `config.yml` và dùng giá trị khác theo quy tắc **riêng của nó**.

**Không** suy quy tắc Compose từ một ví dụ YAML này; các option `environment`, `env_file`, interpolation, image `ENV` và command line có ngữ nghĩa/ưu tiên riêng và có thể thay đổi theo phiên bản Compose.

### 15.3. CI runner có thể tạo process mới ở mỗi bước

Trong một số runner, thay environment trong một shell step chỉ tồn tại ở process của step đó. Step tiếp theo có thể được khởi tạo trong process khác với môi trường được runner xây lại.

Ví dụ:

```bash
export TOOL_MODE=temporary
./tool --version
```

Một bước CI **khác** chưa chắc nhận `TOOL_MODE`. Phải dùng cơ chế **environment/outputs** chính thức của runner khi cần truyền sang bước khác, thay vì mong lệnh `export` trong một process tự sửa môi trường của process khác.

### 15.4. Service có tài khoản và môi trường riêng

Một service Windows, systemd service hoặc task scheduler có thể chạy dưới tài khoản khác và nhận environment được tạo từ cấu hình manager. Biến đặt trong terminal cá nhân **không tự áp dụng** cho service ấy.

Để điều tra đúng:

- Xác định **tài khoản chạy service** và cơ chế tạo process.
- Kiểm tra arguments/config path mà service manager truyền.
- Xác định thư mục làm việc thực tế và file config được mount/cấp.
- Không tự restart service quan trọng chỉ để xem biến có thay đổi không.
- Nếu cần thay lâu dài, dùng quy trình deployment/config management có quyền.

### 15.5. Container image, runtime và ứng dụng là ba nơi khác nhau

Một image có thể có default environment, runtime có thể override một số biến, và entrypoint có thể đặt biến mới trước khi gọi app. Cùng lúc app có thể tải file config từ volume. Không thể chỉ nhìn `Dockerfile ENV` rồi khẳng định giá trị hiệu lực của ứng dụng.

Khi cần chứng minh, hãy quan sát **process cuối cùng**, xác định file được app mở và dùng công cụ diagnostic do app hỗ trợ. Đừng lộ secrets bằng cách dump toàn bộ container environment ra log.

## 16. IDE, plugin và wrapper: cấu hình bị thay trước khi gọi executable

Nhiều lập trình viên chạy tool qua IDE hoặc wrapper mà không để ý **các tham số tự động** đã được thêm:

```text
IDE Run Configuration
     |
     +-- working directory
     +-- environment variables
     +-- executable path / SDK version
     +-- CLI flags
     +-- startup scripts
     v
Executable + application configuration
```

### 16.1. Một IDE có thể thay cả executable và context

Terminal bên trong IDE và chức năng `Run/Debug` **không nhất thiết dùng cùng môi trường**. Run configuration có thể chọn working directory khác, interpreter khác, thêm env vars hoặc flag, thậm chí chạy qua wrapper.

Vì vậy, một lệnh hoạt động trong terminal tích hợp nhưng sai khi bấm Run chưa chứng minh config file của ứng dụng được đọc sai thứ tự.

### 16.2. Wrapper có thể chuyển đổi tham số

Một script wrapper:

```bash
#!/usr/bin/env bash
set -e
export TOOL_MODE=ci
exec /opt/tools/report-tool --format json "$@"
```

Đây chỉ là ví dụ cấu trúc. Nếu bạn gọi wrapper thay vì executable trực tiếp, tool sẽ thấy `TOOL_MODE=ci` và flag `--format json` do **wrapper đặt**, không phải do shell tự quyết ưu tiên.

Trong sản xuất, một wrapper còn phải xử lý lỗi, quoting, tìm executable đáng tin, tín hiệu và secrets. Không sao chép lời gọi `/opt/tools/report-tool` nếu path không tồn tại.

### 16.3. PowerShell wrapper cũng có thể đặt environment process-wide

Một function PowerShell đổi `$env:TOOL_MODE` rồi chạy tool có thể làm những lời gọi sau trong cùng session nhận biến mới nếu **không khôi phục**. Muốn chỉ áp cho một lời gọi, cần thiết kế cô lập hoặc lưu/khôi phục trong `try/finally`.

Việc wrapper nói `TOOL_MODE=ci` không chứng minh app sẽ dùng nó; cần kiểm tra nó có thực sự là nguồn được app công nhận và có bị flag/file/policy khác ghi đè không.

### 16.4. Shell profile không phải “system config” của ứng dụng

Các file như `~/.bashrc`, PowerShell profile hoặc cấu hình terminal có thể tạo alias, sửa PATH, export biến và khởi chạy scripts. Chúng **ảnh hưởng môi trường trước khi app chạy** nhưng không nhất thiết nằm trong chuỗi config file nội bộ của app.

Các phiên **interactive/noninteractive**, **login/non-login**, shell trong CI, SSH hoặc container có thể đọc các startup files khác nhau. Không kết luận biến “có trong profile” tức là mọi lệnh được khởi động ở mọi nơi đều nhận biến.

### 16.5. Version manager và environment manager

Các công cụ quản lý phiên bản/lớp môi trường có thể tạo shims trên PATH, đặt biến hoặc chọn executable theo file project. Điều đó đôi khi giải thích vì sao hai người có cùng `config.yml` nhưng ứng dụng vẫn hành xử khác.

Trước khi đổi cấu hình ứng dụng, xác nhận **executable thật và runtime** đang chạy, không chỉ tên lệnh.

## 17. Quy trình tìm nguồn gốc một giá trị cấu hình

Khi người dùng báo “tôi đã set environment nhưng tool vẫn đọc file”, đừng lập tức đổi thứ tự ưu tiên trong đầu. Hãy điều tra theo chuỗi câu hỏi từ **bên ngoài vào bên trong**.

### Bước 1 — Xác định chính xác chương trình đang chạy

Thu thập:

- Tên lệnh và **đường dẫn executable** sau phân giải shell.
- Version/build của công cụ, OS, runtime và shell.
- Cách gọi: terminal, IDE, CI, service, wrapper hay container entrypoint.
- Subcommand và flags được truyền (đã che secret).

Đừng chỉ lưu `tool --version` mà bỏ qua đường dẫn executable. Hai bản cùng một version nhưng khác wrapper/launcher vẫn có thể nhận environment khác.

### Bước 2 — Xác định khóa cụ thể và giá trị kỳ vọng

Ví dụ:

```text
Key:            output_format
Expected:       json
Observed:       text
Command:        report-tool export
Execution mode: CI / noninteractive
```

Chỉ xem **một khóa** hoặc một nhóm khóa có quan hệ rõ. Việc in hết config thường nhiễu, có rủi ro lộ secrets và khó xác định nguồn gây xung đột.

### Bước 3 — Liệt kê nguồn ứng dụng **thực sự hỗ trợ**

Tìm trong help/reference của đúng version:

- CLI option có tên gì, áp cho subcommand nào?
- Tên environment variable có được công nhận không?
- File config có tên/đường dẫn nào? Tìm từ đâu?
- Có system/user/project config hay chỉ một file?
- Có file được chỉ định rõ, include hoặc profile không?
- Giá trị mặc định và policy nào có thể khóa tùy chọn?

Không điền những nguồn theo một bảng lý thuyết nếu tool không hề hỗ trợ.

### Bước 4 — Xác nhận nguồn nào **được nhìn thấy**

Với environment, xác nhận process tool nhận biến. Với file, xem **đường dẫn được công cụ thông báo là đã tải** hoặc cơ chế diagnostic phù hợp. Với CLI, xác nhận flag được parser chấp nhận; một số wrapper nuốt, đổi hoặc thêm flags.

Một số công cụ có lệnh `config get`, `config list`, `config debug`, `--verbose` hay `--show-origin`. Cú pháp và độ tin cậy tùy ứng dụng. **Không có một lệnh `tool config explain` dùng chung cho mọi tool.**

### Bước 5 — Tìm **effective value** cùng source nếu có

Một phần thông tin rất hữu ích là:

```text
effective.output_format: json
source: command-line
config_file: (not used for this key)
```

Đây là **mẫu output minh họa**, không phải output bảo đảm của công cụ thật. Nếu tool không hỗ trợ provenance, cần thiết kế phép thử một nguồn một lần, không tự suy từ giá trị trong một file bất kỳ.

### Bước 6 — Thử một thay đổi có kiểm soát

Hãy dùng một khóa **không nhạy cảm**, ở môi trường thử nghiệm hoặc với flag/env chỉ cho một lời gọi. Chọn các giá trị dễ phân biệt:

```text
default  = plain
user     = json
project  = csv
env      = yaml
cli      = xml
```

Chỉ thay **một nguồn ở mỗi phép thử**. Nếu hai nguồn cùng được đổi trong một lần, bạn không còn chứng minh được nguồn nào thắng.

Đối với chương trình có thể có tác dụng phụ, chỉ dùng subcommand **read-only** để xem config hoặc tạo bản mô phỏng. Không chạy deploy, install, delete hay gửi request production chỉ để thử precedence.

### Bước 7 — Kiểm tra cơ chế merge, validation và thời điểm reload

Khi có effective value, xác định:

- Giá trị nào thắng khi trùng key?
- Khóa không xuất hiện ở nguồn cao có fallback từ nguồn thấp không?
- Object/list là replace hay merge?
- Giá trị rỗng, null và sai kiểu được xử lý thế nào?
- Tool nạp config một lần khi khởi động hay reload?
- Có policy remote hoặc plugin thay giá trị sau khi file được nạp không?

### Bước 8 — Ghi lại một hồ sơ tái hiện không chứa bí mật

Một báo cáo đủ để người khác điều tra nên có:

```yaml
# Vi du ho so, khong phai du lieu tu he thong that
tool: report-tool
version: "2.x"
os: Windows
shell: PowerShell
entrypoint: CI step
working_directory: ./project
key: output_format
expected: json
observed: text
sources_checked:
  - command-line option
  - process environment
  - project config
config_origin_verified: false
secrets_redacted: true
```

Nhớ phân biệt **đã xác minh** với **đang phỏng đoán**. Nếu không có cơ chế xác minh nguồn gốc, ghi rõ điều đó thay vì điền một đường dẫn giả vào trường `source`.

## 18. Bảo mật: nguồn ưu tiên cũng là ranh giới tin cậy

Thứ tự cấu hình không chỉ quyết định tính tiện lợi. Nó có thể ảnh hưởng **mạng đích, chứng chỉ, quyền, log nhạy cảm, thư mục thực thi, package index và cơ chế xác thực**.

### 18.1. File project không luôn là nguồn đáng tin

Một project clone từ nguồn chưa tin cậy có thể chứa file cấu hình cho editor, formatter, build tool hoặc package manager. Nếu tool tự đọc config từ working directory và config có thể kích hoạt script/plugin, mở project có thể thay đổi hành vi thực thi.

Vì thế, không tùy tiện chạy lệnh build/install trong repository lạ chỉ để điều tra precedence. Đọc thông tin được phép, kiểm tra schema/plugin hooks và chạy trong môi trường cô lập phù hợp.

### 18.2. Environment có thể chứa secrets

Các biến như token/password, private index URL, endpoint nội bộ và cloud credential có thể được truyền cho một process. Dùng:

```bash
env
```

hoặc:

```powershell
Get-ChildItem Env:
```

có thể vô tình **in ra secrets**. Chỉ dùng các lệnh liệt kê toàn bộ nếu có quyền, đầu ra được giữ cục bộ và quy trình bảo mật cho phép. Trong bài thực hành, chỉ quan sát **một tên biến demo**.

### 18.3. Không ghi secret vào đối số command line nếu có cơ chế tốt hơn

Command-line arguments có thể xuất hiện trong process listing, log của CI, shell history hoặc hệ thống telemetry tùy OS/quyền. Không mặc định CLI flag là nơi an toàn nhất cho token chỉ vì flag được ưu tiên cao.

Khi ứng dụng hỗ trợ secret manager, credential helper, input file có quyền hạn phù hợp hoặc cơ chế auth chuyên dụng, dùng cách được hệ thống khuyến nghị. Không đưa secret vào `--verbose` hoặc output `config dump` để kiểm tra giá trị.

### 18.4. Tệp cấu hình có thể kế thừa quyền và đường dẫn ngoài ý muốn

Nếu một cấu hình có thể `include` tệp tương đối hoặc dùng đường dẫn theo HOME/working directory, thay đổi HOME hoặc working directory có thể khiến tool đọc **file khác**.

Với script chạy quyền cao, nên xác định explicit config path đáng tin, quyền sở hữu file và giới hạn đường dẫn được phép. Quote đúng path chỉ giúp cú pháp shell, **không xác minh file an toàn**.

### 18.5. Không xóa nguồn thấp để “bắt nguồn cao thắng”

Nếu tool đang ưu tiên sai một khóa, xóa global config hoặc đổi file của user khác có thể phá nhiều lệnh không liên quan. Trước tiên xác định luật; sau đó sửa **một nguồn đúng phạm vi**, có backup/rollback và chủ sở hữu rõ.

### 18.6. Chế độ managed và policy locked

Một tổ chức có thể buộc dùng proxy, TLS validation, SSO hoặc package registry tin cậy. Nếu ứng dụng khóa các thiết lập ấy, việc thử override bằng flag không có hiệu lực là **tín hiệu chính sách**, không phải lý do để tìm cách vượt qua.

Hãy xác minh điều kiện và liên hệ người quản trị cấu hình khi thật sự cần thay đổi. Bài học không khuyến nghị tắt certificate checks, chuyển secret sang nơi khác hoặc sửa cấu hình máy dùng chung để thử nghiệm.

### 18.7. Config injection và command injection khác nhau

Một chuỗi trong file config có thể thay **hành vi ứng dụng** mà không hề trở thành câu lệnh shell. Nhưng nếu config cho phép chạy hooks/scripts, chọn executable hoặc nội suy shell code, nội dung config có thể ảnh hưởng **thực thi lệnh**.

Đừng dùng `eval`, `Invoke-Expression`, `cmd /c` hoặc script source từ nội dung config chưa tin cậy. Ràng buộc kiểu dữ liệu, chọn API phù hợp và kiểm soát plugin/hook là những bước độc lập với precedence.

## 19. Phòng thực hành an toàn: chứng minh một luật ưu tiên giả định

Mục đích là **học cách kiểm tra một luật được công bố**, không phải thăm dò máy bằng cách viết vào file hệ thống. Các ví dụ dùng PowerShell object trong bộ nhớ, Bash environment cho một process và các lệnh Git/npm/pip đọc giá trị có sẵn khi công cụ đã được cài.

### 19.1. Thí nghiệm A — bộ giải config mô phỏng trong PowerShell

Đây là **ứng dụng giả định**, với luật chúng ta tự đặt: **CLI → Environment → Project → User → Defaults**, từ cao xuống thấp.

```powershell
function Resolve-DemoSetting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Key,
        [Parameter(Mandatory)][hashtable]$Cli,
        [Parameter(Mandatory)][hashtable]$Environment,
        [Parameter(Mandatory)][hashtable]$Project,
        [Parameter(Mandatory)][hashtable]$User,
        [Parameter(Mandatory)][hashtable]$Defaults
    )

    $layers = @(
        [pscustomobject]@{ Name = 'CLI'; Data = $Cli }
        [pscustomobject]@{ Name = 'Environment'; Data = $Environment }
        [pscustomobject]@{ Name = 'Project'; Data = $Project }
        [pscustomobject]@{ Name = 'User'; Data = $User }
        [pscustomobject]@{ Name = 'Defaults'; Data = $Defaults }
    )

    foreach ($layer in $layers) {
        if ($layer.Data.ContainsKey($Key)) {
            return [pscustomobject]@{
                Key    = $Key
                Value  = $layer.Data[$Key]
                Source = $layer.Name
            }
        }
    }

    throw "No value for setting '$Key'"
}

$defaults = @{ mode = 'text'; timeout = 60 }
$user = @{ mode = 'json' }
$project = @{ timeout = 30 }
$environment = @{ mode = 'csv' }
$cli = @{ mode = 'yaml' }

Resolve-DemoSetting -Key mode -Cli $cli -Environment $environment `
    -Project $project -User $user -Defaults $defaults

Resolve-DemoSetting -Key timeout -Cli $cli -Environment $environment `
    -Project $project -User $user -Defaults $defaults
```

Kết quả logic dự kiến:

| Khóa | Value | Source | Giải thích |
| --- | --- | --- | --- |
| `mode` | `yaml` | `CLI` | CLI có khóa nên được chọn trước |
| `timeout` | `30` | `Project` | CLI/Environment không đặt; Project có khóa |

**Quan trọng:** đây **không phải** mô hình mô tả Git/npm/pip. Chúng ta tự viết luật trong `Resolve-DemoSetting`, nên kết quả chỉ chứng minh **cách đọc và kiểm thử một luật đã định**. Tool thật có thể xử lý null, type, merge, validation và policy khác.

### 19.2. Thí nghiệm B — rút một nguồn rồi kiểm tra fallback

Sau khi chạy thí nghiệm A trong cùng phiên PowerShell:

```powershell
$cli.Remove('mode')
Resolve-DemoSetting -Key mode -Cli $cli -Environment $environment `
    -Project $project -User $user -Defaults $defaults
```

Lúc này `mode` dự kiến là `csv` từ **Environment**. Tiếp tục:

```powershell
$environment.Remove('mode')
Resolve-DemoSetting -Key mode -Cli $cli -Environment $environment `
    -Project $project -User $user -Defaults $defaults
```

Giá trị dự kiến trở thành `json` từ **User** vì Project không đặt khóa `mode`. Bài thực hành cho thấy **thiếu khóa ở lớp cao không nhất thiết xóa mọi giá trị lớp thấp**.

Hàm và các hashtable chỉ sống trong phiên PowerShell thử nghiệm; ví dụ **không ghi registry, không chạm file YAML và không truy cập mạng**.

### 19.3. Thí nghiệm C — khác biệt giữa null và không có khóa

Trong cùng phiên:

```powershell
$cli['mode'] = $null
$result = Resolve-DemoSetting -Key mode -Cli $cli `
    -Environment $environment -Project $project `
    -User $user -Defaults $defaults

"Source: $($result.Source)"
"Value is null: $($null -eq $result.Value)"
```

Với **luật mô phỏng này**, null **vẫn là một khóa có mặt**, nên kết quả có Source `CLI` và Value là null. Một ứng dụng khác có thể coi null là “không có giá trị” và fallback, hoặc báo lỗi. Không biến hành vi của demo thành quy tắc chung.

### 19.4. Thí nghiệm D — environment chỉ cho process trong Bash

Nếu có Bash:

```bash
TOOL_MODE=experiment sh -c 'printf "Child sees: %s\n" "$TOOL_MODE"'
printf 'Parent sees: %s\n' "${TOOL_MODE-<unset>}"
```

Ví dụ này minh họa cách một biến được truyền tới **process con** mà không cần sửa file cấu hình. Kết quả dòng Parent còn phụ thuộc liệu biến đã tồn tại trước đó hay không; lệnh chỉ cho process con **không cam kết xóa cấu hình cũ của phiên cha**.

Nó không chứng minh một ứng dụng tên `tool` đọc `TOOL_MODE`; `sh -c` chỉ được dùng để in giá trị environment đã nhận.

### 19.5. Thí nghiệm E — Git override tạm, không chạm file

Nếu có Git:

```bash
git --version
git -c core.quotePath=false config --get core.quotePath
```

Giá trị dự kiến ở lời gọi `config --get` là `false`. Không có lệnh `git config --global` hoặc `--system` nào được chạy.

Đây là ví dụ cho **Git**: không suy rằng mọi ứng dụng đều có flag `-c` cùng ý nghĩa.

### 19.6. Thí nghiệm F — npm CLI so với environment

Nếu có npm, thử những lời gọi đọc:

```bash
npm config get audit
npm_config_audit=false npm config get audit
npm --audit=true config get audit
```

Ở các phiên bản npm hỗ trợ các option trên, hai lời gọi sau minh họa cấu hình environment và CLI tạm thời. Để chứng minh **xung đột trực tiếp**, phải thử khi có cả hai nguồn trên môi trường cô lập và dựa vào luật của npm.

Không làm biến `npm_config_audit` trở thành cấu hình global và không dùng token/private registry làm ví dụ.

### 19.7. Thí nghiệm G — pip gắn với Python nào?

Nếu có Python và pip:

```bash
python -m pip --version
```

Điều cần quan sát là **đường dẫn/version** của pip đi cùng interpreter được chọn. Nếu có nhiều interpreter hoặc virtual environments, `python` trong terminal và Python mà IDE/CI dùng có thể khác.

Sau đó, nếu cần, chỉ **quan sát** trạng thái config bằng `python -m pip config debug` theo chính sách bảo mật của môi trường; không in toàn bộ dữ liệu khi phải gửi kết quả lên kênh chung.

### 19.8. Ghi kết quả theo giả thuyết — không kết luận bằng cảm giác

| Phép thử | Giả thuyết | Quan sát nào chứng minh? |
| --- | --- | --- |
| Bỏ CLI trong toy resolver | Environment là nguồn tiếp theo có khóa `mode` | Source đổi sang Environment |
| Bỏ tiếp Environment | User thắng cho `mode` vì Project không đặt | Source đổi sang User |
| Đặt null ở CLI | Toy resolver giữ null là giá trị có mặt | Source vẫn CLI |
| Gán biến trước lời gọi Bash | Process con nhận biến tạm | Output trong child có giá trị mới |
| Git `-c` | Override chỉ cho một Git invocation | Giá trị được đọc ở cùng invocation |
| npm/pip | Cần đúng tool/version | Help/config diagnostics của tool xác nhận |

Mọi phép thử này **không thay cấu hình hệ thống**. Đừng chạy lệnh mang tính ghi/triển khai hoặc dùng credentials thật chỉ để tìm quy tắc ưu tiên.

## 20. Bài tập tự kiểm tra có đáp án

### Bài tập A — Có một thứ tự ưu tiên chung cho mọi CLI không?

**Câu hỏi:** Một đồng nghiệp nói: “Cứ đặt biến môi trường là chắc chắn thắng file config, trừ khi truyền CLI flag”. Phát biểu ấy đúng cho mọi công cụ không?

**Đáp án:** **không**. Mỗi ứng dụng định nghĩa nguồn, thứ tự, cách gộp và chính sách riêng. Có tool không hỗ trợ biến ấy; có tool đọc project file sau environment; có tool khóa giá trị bằng policy. Quy tắc của Git/npm/pip không tự áp sang tool khác.

### Bài tập B — PATH có phải là một cấp ưu tiên config?

Bạn đặt `timeout=10` trong project file nhưng lệnh `tool` vẫn thấy timeout mặc định. Kiểm tra PATH để làm gì?

**Đáp án:** PATH giúp xác nhận **executable/version** đang chạy. Có thể tên `tool` trỏ tới một bản cũ không hỗ trợ project file, nhưng PATH **không tự quyết định** config value. Sau khi xác định executable đúng, cần kiểm tra luật đọc config của chính app.

### Bài tập C — Biến môi trường có mặt nhưng không có tác dụng

Trong PowerShell, `$env:APP_MODE` in `ci`, nhưng app vẫn chạy chế độ local. Có chắc app đã nhận biến?

**Đáp án:** chưa chắc. Shell đang đọc có thể khác process tạo app; biến có thể được đặt **sau khi app đã khởi động**, app có thể không hỗ trợ tên ấy hoặc một nguồn khác được ưu tiên. Cần kiểm tra environment **của process app**, tên biến chính thức và effective setting.

### Bài tập D — Source cao không đặt key thì sao?

Một app giả định có luật **CLI → Environment → Project → User → Defaults**. `timeout` chỉ được đặt trong Project là 25 và Defaults là 60; các lớp cao hơn không đặt `timeout`.

**Đáp án:** nếu app có **fallback theo key** như luật giả định của bài, effective timeout là **25**, source Project. Không có nghĩa mọi user key khác bị loại khỏi config chỉ vì Project chứa một key.

### Bài tập E — Null khác với không có khóa

Theo toy resolver trong phần 19, nếu `Cli = @{ mode = $null }` và `User = @{ mode = 'json' }`, source của `mode` là gì?

**Đáp án:** **CLI** vì `ContainsKey('mode')` trả True, dù value là null. Đây là chính sách của **toy resolver**; app thật có thể fallback hoặc báo lỗi khi null.

### Bài tập F — Hai chế độ merge cho cùng YAML

File dưới đặt `server.host=A`, `server.port=8080`. File trên chỉ đặt `server.port=9090`. Nếu tool dùng **shallow replace** cho object `server`, host còn không?

**Đáp án:** có thể **không còn** vì cả object `server` bị thay. Với **deep merge**, host có thể được giữ từ lớp dưới. Chỉ nói “file trên thắng” không đủ để xác định.

### Bài tập G — List được nối hay thay?

Base config có list `[audit, metrics]`, project config có `[tracing]`. Kết quả chắc chắn là ba plugin?

**Đáp án:** không. App có thể **replace list**, append, concat rồi deduplicate hoặc từ chối xung đột. Phải xác định **merge rule của key dạng list** trong version đang dùng.

### Bài tập H — File `.env` có tự được PowerShell nạp không?

Bạn tạo file `.env` cạnh script nhưng `$env:APP_MODE` vẫn không có. Có phải PowerShell hỏng?

**Đáp án:** không. PowerShell **không mặc định nạp mọi file `.env`** chỉ vì chúng có mặt. Phải có loader/IDE/launcher/app hỗ trợ, với cú pháp và chính sách override cụ thể.

### Bài tập I — Hai dotenv loader có thể cho kết quả trái ngược

Environment có `APP_MODE=production`; file `.env` có `APP_MODE=development`. Loader X chỉ điền biến còn thiếu, loader Y luôn override biến sẵn có. Kết quả?

**Đáp án:** với X là **production**, với Y là **development**. Tên file `.env` không quyết định chính sách; phải biết loader/option.

### Bài tập J — Vì sao `source .env` không phải parser dữ liệu an toàn?

Một file `.env` đến từ repository chưa được tin cậy. Có nên dùng `source .env` để xem precedence?

**Đáp án:** **không**. `source` thực thi nội dung như **mã shell**, có thể chạy lệnh, không chỉ đọc key/value. Dùng parser đúng hợp đồng trong môi trường tin cậy và tránh tự chạy cấu hình của nguồn lạ.

### Bài tập K — Git `-c` có ghi config lâu dài không?

```bash
git -c core.quotePath=false config --get core.quotePath
```

**Đáp án:** không. Ở đây `-c` đặt config cho **một lời gọi Git**. Nó không tương đương `git config --global` hay sửa `.git/config`. Đây là cú pháp Git, không phải một flag chung của mọi ứng dụng.

### Bài tập L — Quy tắc npm có dùng cho pip không?

Một người nhớ rằng npm thường ưu tiên CLI flag, env và các tệp `.npmrc` theo thứ tự riêng rồi áp trực tiếp thứ tự đó cho pip.

**Đáp án:** sai cách suy luận. pip có **nguồn và thứ tự nạp config riêng**, gồm các vị trí pip được hỗ trợ và biến `PIP_CONFIG_FILE`. Muốn biết precedence phải xem đúng **pip/version/interpreter** và công cụ diagnostic của pip; không suy từ npm.

### Bài tập M — Pip trong IDE khác pip trên terminal

Lệnh `python -m pip --version` trong terminal báo một đường dẫn, còn IDE dùng Python virtual environment khác. Hai nơi có chắc nhận cùng pip config?

**Đáp án:** không. Interpreter/virtual environment và phạm vi cấu hình site/user có thể khác. Xác định Python interpreter của từng nơi và cách pip nạp config; đừng tự sửa system pip để giải quyết sai context trong IDE.

### Bài tập N — Project config không được đọc khi thay thư mục

Tool chỉ tìm `config.tool` ở working directory. Bạn đứng trong `project/src` thay vì `project` và thấy default. Có phải config project ưu tiên thấp hơn default?

**Đáp án:** **không đủ bằng chứng**. Có thể tool đơn giản **không tìm thấy** file khi chạy từ `src`. Cần xác định đường dẫn tìm config, project root và working directory. Nguồn không được phát hiện khác với nguồn được đọc nhưng mất ưu tiên.

### Bài tập O — File config chỉ định rõ có luôn thay mọi file khác?

App nhận `--config custom.yml`. Điều đó chắc chắn khiến user/system/project files không được đọc nữa?

**Đáp án:** không. Có tool xem config chỉ định là **exclusive**, có tool xem là **supplemental** hoặc dùng làm fallback/priority layer. Cần kiểm tra hợp đồng của option và version.

### Bài tập P — Trường hợp `LC_ALL` và config app

Một chương trình Unix có biến locale `LC_ALL=C`, đồng thời config app có `output_format=json`. Có thể đặt một luật chung rằng `LC_ALL` sẽ ghi đè `output_format` không?

**Đáp án:** không. `LC_ALL` thường điều khiển **locale của thư viện/ứng dụng**, không mặc nhiên là khóa cấu hình `output_format`. Chương trình có thể dùng locale cho cách format số/ngày, nhưng luật chọn output format vẫn do app quyết định.

### Bài tập Q — Docker Compose file `.env` và environment container

Bạn thấy `APP_MODE=ci` trong file `.env` gần Compose project. Có chắc process trong container nhận `APP_MODE=ci` không?

**Đáp án:** không. Cần phân biệt file dùng cho **interpolation** của Compose với cấu hình **environment đưa vào container** qua các cơ chế thích hợp. Ngay cả khi container nhận biến, ứng dụng còn có precedence của riêng nó.

### Bài tập R — Tại sao một service không nhận biến mới?

Bạn thêm `TOOL_MODE=ci` trong terminal cá nhân; Windows service chạy bằng tài khoản khác vẫn hoạt động như cũ.

**Đáp án:** service thường có **process environment được tạo ở một thời điểm bởi service manager**, có thể dưới tài khoản riêng. Biến trong terminal cá nhân không tự thay environment của process service; phải kiểm tra launcher, account, arguments, config file và cách service reload.

### Bài tập S — In tất cả config có thể gây rủi ro gì?

Một đồng nghiệp đề nghị chạy `env`, `npm config list` và gửi nguyên output vào kênh chat công khai để xác định nguồn ưu tiên.

**Đáp án:** có thể lộ **token, registry URL, endpoint nội bộ, đường dẫn người dùng hoặc thông tin xác thực**. Chỉ xem khóa cần thiết, dùng công cụ provenance an toàn, che secrets và tuân thủ quyền truy cập/retention log.

### Bài tập T — Lập báo cáo điều tra một cấu hình bất thường

Một CI job dùng `report-tool` trả `text` trong khi file dự án ghi `json`. Hãy nêu thứ tự điều tra mà **không sửa cấu hình**.

**Đáp án mẫu:** xác định đường dẫn và version executable; kiểm tra shell/working directory của job; xem CLI flags do runner/wrapper truyền; kiểm tra biến môi trường **của process**; xác minh project file có được tìm thấy và tải không; xem nguồn user/system/default/policy được tool hỗ trợ; tra effective value và origin nếu app có cơ chế; thử một giá trị tạm trên môi trường cô lập; kiểm tra exit code và ghi lại bằng chứng **đã che bí mật**. Chỉ sau khi xác định lỗi mới sửa đúng nguồn có chủ sở hữu.

## 21. Checklist: xác định thứ tự ưu tiên cấu hình cho một ứng dụng mới

### 21.1. Trước khi thay một giá trị

- **Đúng executable:** có xác nhận tên lệnh được shell phân giải đến đúng binary, shim, alias hoặc wrapper không?
- **Đúng phiên bản:** có đọc tài liệu tương ứng version/build thực tế và OS đang dùng không?
- **Đúng command:** subcommand đang gọi có cùng quy tắc config với lệnh khác của tool không?
- **Đúng context:** working directory, project root, home directory và tài khoản thực thi là gì?
- **Đúng phạm vi:** config được dùng cho một process, một repository, một user, một máy hay một service?
- **Nguồn được hỗ trợ:** app thực sự đọc những nguồn nào — CLI, env, config file, plugin, defaults hay remote policy?
- **Tên khóa:** tên flag/biến/config key có chính xác, đúng chữ hoa/thường và đúng kiểu không?
- **Tìm file:** ứng dụng có nhận ra đúng config file không, hay đang tìm ở thư mục khác?
- **Biến môi trường:** biến có tới được process app không, hay chỉ có trong một terminal/IDE khác?
- **Startup:** file `.env` có loader chủ động đọc không? Profile có thực sự được nạp trong CI/noninteractive shell không?

### 21.2. Khi có nhiều nguồn cho cùng một khóa

- **Precedence:** có bằng chứng về thứ tự từ tài liệu/chẩn đoán của **chính ứng dụng** không?
- **Per-key:** có xác nhận luật áp cho key hiện tại, không suy từ một key khác không?
- **Merge:** object được gộp sâu hay thay cả object? Danh sách append hay replace?
- **Missing/null:** không có key, empty string, null, false và zero có được phân biệt không?
- **Includes:** có file nào được tự nạp qua include hoặc cấu hình có điều kiện không?
- **Explicit config:** đường dẫn được chỉ định có thay thế auto-discovery hay chỉ bổ sung lớp config?
- **Priority changes:** có option, policy hoặc chế độ lệnh nào thay đổi quy tắc ưu tiên không?
- **Validation:** giá trị sai kiểu bị báo lỗi, fallback hay được chuyển kiểu tự động?
- **Timing:** ứng dụng đọc giá trị lúc khởi động hay reload theo yêu cầu? Process hiện tại đã nhận thay đổi chưa?
- **Nguồn cuối:** có tìm được effective value và provenance qua công cụ diagnostic phù hợp không?

### 21.3. Khi tự động hóa bằng Bash, PowerShell hoặc CMD

- **Shell khác nhau:** cú pháp biến/quoting của Bash, PowerShell, CMD có bị sao chép nhầm không?
- **Environment tạm:** có dùng gán cho một process hoặc lưu/khôi phục environment bằng `try/finally` thay vì sửa global không?
- **PATH riêng:** có tách vấn đề tìm executable với vấn đề ứng dụng đọc cấu hình không?
- **CI step:** có biết runner giữ environment giữa các step không?
- **Container:** có phân biệt interpolation, biến bên trong container và precedence nội bộ của app không?
- **IDE/service:** có biết executable, arguments, environment và tài khoản do launcher/service manager tạo không?
- **Thư mục làm việc:** lệnh trong cron/CI/service có cùng working directory với terminal tương tác không?
- **Kết quả:** đã kiểm tra stdout/stderr và exit status khi command thất bại, không chỉ nhìn text in ra không?
- **Khả năng tái lập:** version, command, nguồn config, dữ liệu test và kết quả được ghi nhận rõ chưa?

### 21.4. Bảo mật và bàn giao

- **Giới hạn tác động:** đã dùng lệnh read-only hoặc override tạm thay vì thay file user/system/machine không?
- **Nguồn tin cậy:** đã tránh source file ngoài hoặc chạy build scripts chưa kiểm tra không?
- **Không lộ bí mật:** có che token, password, private URL và đường dẫn nhạy cảm trước khi chia sẻ log không?
- **Quyền quản trị:** có tránh nâng quyền hoặc tắt kiểm tra bảo mật chỉ để “ép” config thắng không?
- **Backup/rollback:** nếu buộc phải sửa persistent config, có lưu phạm vi và phương án khôi phục không?
- **Policy:** nếu một key bị managed/locked, có tôn trọng quy trình tổ chức thay vì tìm cách vượt qua không?
- **Bằng chứng:** kết luận là kết quả **đã kiểm chứng**, hay chỉ là giả thuyết cần ghi nhãn rõ?

### 21.5. Sơ đồ quyết định khi một config “không có tác dụng”

```mermaid
flowchart TD
    A["Giá trị cấu hình chưa như mong muốn"] --> B{"Đúng executable và version?"}
    B -->|"Không"| C["Kiểm tra PATH, alias, shim, wrapper"]
    B -->|"Có"| D{"Ứng dụng hỗ trợ source/key đó?"}
    D -->|"Không"| E["Dùng giao diện cấu hình được hỗ trợ"]
    D -->|"Có"| F{"Nguồn đã tới đúng process/project?"}
    F -->|"Không"| G["Kiểm tra launcher, cwd, environment, file discovery"]
    F -->|"Có"| H{"Có effective value và origin?"}
    H -->|"Có"| I["Đọc key-specific precedence và merge/policy"]
    H -->|"Không"| J["Thử từng nguồn trong môi trường cô lập"]
    J --> I
    I --> K{"Giá trị bị từ chối hoặc bị khóa?"}
    K -->|"Có"| L["Xem validation hoặc managed policy"]
    K -->|"Không"| M["Sửa đúng nguồn có quyền và kiểm tra lại"]
    L --> M
```

Sơ đồ không yêu cầu mọi trường hợp “bị khóa” đều phải sửa — nếu policy là bắt buộc, bước đúng có thể là **giữ nguyên** và báo cho chủ sở hữu. Đây là quy trình điều tra, không phải công thức tự động ghi đè cấu hình.

**Kết luận:** cấu hình của một ứng dụng có thể đến từ CLI, environment, file dự án, file người dùng, file hệ thống, defaults, wrapper hoặc policy, nhưng **thứ tự ưu tiên, cách gộp, điều kiện hợp lệ và thời điểm áp dụng là do từng ứng dụng quyết định**. Shell chỉ giúp chọn executable và chuyển đối số/environment; PATH không phải một bậc config, còn `.env` không tự được mọi công cụ nạp. Để tự động hóa đáng tin cậy, hãy **xác định đúng executable/version, đọc hợp đồng của từng khóa, kiểm tra effective value và nguồn gốc, thử một thay đổi tạm thời mỗi lần, bảo vệ secrets và ghi rõ đường khôi phục**. Cách làm đó giúp các script Bash, PowerShell, CMD cùng CI và môi trường công cụ vận hành ổn định, có thể kiểm tra và dễ bảo trì.
