# Vì sao dữ liệu có cấu trúc không tự trở thành biến môi trường

Bạn tạo một cấu hình gồm địa chỉ máy chủ, số lần thử lại và danh sách tính năng. Trong Python, nó là một `dict`; trong PowerShell, nó có thể là một `hashtable`; trong Bash, bạn có thể lưu các phần tử vào mảng. Nhưng khi khởi chạy một chương trình con, cấu trúc ấy **không tự biến thành một biến môi trường giữ nguyên kiểu dữ liệu**.

Lý do nằm ở **ranh giới giữa ngôn ngữ lập trình và hệ điều hành**: môi trường của tiến trình là cơ chế trao đổi các **cặp tên–giá trị dạng chuỗi**, không phải một kho đối tượng có kiểu, mảng hay bảng lồng nhau. Muốn truyền dữ liệu có cấu trúc, bên gửi phải chọn cách **biểu diễn/tuần tự hóa** dữ liệu, và bên nhận phải **giải mã/diễn giải** biểu diễn đó.

Bài học thuộc chương **Biến và phạm vi** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Hiểu ranh giới này giúp bạn cấu hình chương trình CLI, tạo tiến trình con, quản lý `PATH`, dùng quoting đúng và viết script Bash/PowerShell có kết quả kiểm chứng được.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa **biến của ngôn ngữ**, **biến môi trường** và **đối số của tiến trình**.
- Mô tả vì sao đối tượng, mảng, số, Boolean hay dữ liệu nhị phân không được hệ điều hành tự chuyển thành giá trị môi trường giữ nguyên kiểu.
- Dùng `export` trong Bash, `$env:NAME` trong PowerShell và `os.environ` trong Python để truyền **chuỗi** cho tiến trình con.
- Tuần tự hóa dữ liệu có cấu trúc thành JSON, truyền qua môi trường và giải mã có kiểm tra ở chương trình nhận.
- Chọn giữa **environment**, **argv**, **stdin** và **tệp cấu hình** theo kích thước, mức độ nhạy cảm và vòng đời dữ liệu.
- Nhận biết các lỗi thường gặp với quoting, PATH, biến rỗng, giới hạn kích thước, encoding và xử lý dữ liệu không đáng tin cậy.

## 2. Biến nội bộ và biến môi trường là hai cơ chế khác nhau

Một **biến trong ngôn ngữ** thuộc trạng thái của chương trình đang chạy. Ngôn ngữ có thể lưu kiểu rất phong phú:

~~~python
config = {
    "mode": "staging",
    "retry": 3,
    "features": ["search", "metrics"],
    "enabled": True,
}
~~~

Ở đây `config` là một đối tượng kiểu `dict` của Python: `retry` là số nguyên, `features` là danh sách, `enabled` là Boolean. Chương trình Python có thể đọc, sửa và truyền tham chiếu tới đối tượng đó trong không gian xử lý của chính nó.

**Biến môi trường (environment variable)** lại là một cặp **tên–giá trị** gắn với môi trường của **tiến trình**. Chẳng hạn:

~~~text
APP_MODE=staging
RETRY_COUNT=3
LOG_LEVEL=info
~~~

Trong môi trường tiến trình, giá trị `3` ở trên **không tự là một số nguyên**. Đó là chuỗi chứa ký tự `3`. Chương trình nhận muốn dùng nó để đếm phải tự chuyển kiểu, ví dụ `int(...)` trong Python hoặc `[int]...` trong PowerShell.

| Đặc điểm | Biến nội bộ của ngôn ngữ | Biến môi trường của tiến trình |
| --- | --- | --- |
| Chủ sở hữu | Runtime và phạm vi của chương trình | Môi trường được cấp cho từng tiến trình |
| Giá trị | Có thể là số, Boolean, danh sách, đối tượng, hàm... | Chủ yếu là **chuỗi** được gắn với tên |
| Cấu trúc lồng nhau | Có thể được runtime giữ nguyên | Không có cơ chế lồng nhau tự động |
| Truy cập | Theo cú pháp và scope của ngôn ngữ | Qua API môi trường hoặc cú pháp của shell |
| Kế thừa cho tiến trình con | Không mặc nhiên | Các giá trị được chọn/được xuất ra có thể được tiến trình con nhận |
| Cập nhật từ chương trình con | Theo cơ chế chia sẻ dữ liệu của chương trình, nếu có | Thay đổi môi trường của con không tự sửa môi trường của cha |

**Điểm mấu chốt:** một đối tượng có thể tồn tại hoàn toàn hợp lệ trong Python, Bash hay PowerShell mà **không có bất kỳ tên–giá trị môi trường tương ứng nào**.

## 3. Hệ điều hành thực sự chuyển gì khi tạo tiến trình?

Trên hệ POSIX như Linux, API `execve` nhận danh sách đối số và môi trường dưới dạng các mảng chuỗi; về mặt khái niệm, các mục môi trường thường có dạng `NAME=value`. Mỗi chuỗi được kết thúc bằng byte NUL, nên bản thân tên/giá trị môi trường **không thể chứa NUL** theo cơ chế này.

Trên Windows, API tạo tiến trình có thể nhận một **environment block** biểu diễn các chuỗi Unicode theo định dạng hệ thống quy định. Cơ chế này khác chi tiết POSIX nhưng **vẫn không mang theo kiểu dữ liệu Python dict hay PowerShell hashtable**. Nhiều biến môi trường được truyền dưới dạng chuỗi và được chương trình nhận diễn giải theo hợp đồng ứng dụng.

Sơ đồ trao đổi:

~~~mermaid
flowchart TD
    A["Chương trình cha: object, array, number, Boolean"] --> B{"Muốn truyền gì?"}
    B -->|"Chọn các thuộc tính đơn"| C["Chuyển thành chuỗi NAME=value"]
    B -->|"Cả cấu trúc"| D["Tuần tự hóa thành JSON hoặc định dạng khác"]
    D --> C
    C --> E["API tạo tiến trình: environment"]
    E --> F["Tiến trình con đọc chuỗi"]
    F --> G["Kiểm tra và chuyển kiểu / giải mã"]
    G --> H["Cấu trúc trong runtime của tiến trình con"]
~~~

Hệ điều hành **không biết** một chuỗi như `{"retry":3}` là cấu hình JSON, ghi chú văn bản hay dữ liệu khác. Chỉ **quy ước giữa bên gửi và bên nhận** mới quyết định cách hiểu.

### Tại sao hệ điều hành không “tự xuất” mọi biến?

Nếu tự đưa toàn bộ biến của chương trình vào môi trường, hệ điều hành sẽ phải giải quyết hàng loạt vấn đề không có đáp án chung:

- **Tên:** biến cục bộ trong các hàm khác nhau có thể trùng tên; biến không nhất thiết có tên phù hợp môi trường.
- **Kiểu dữ liệu:** cùng là một đối tượng nhưng runtime khác nhau có cách biểu diễn khác nhau.
- **Đồ thị tham chiếu:** một đối tượng có thể chứa vòng tham chiếu, file handle, socket, hàm hay khóa tài nguyên không thể biểu diễn thành chuỗi đơn giản.
- **Phạm vi và quyền:** biến nội bộ có thể chứa dữ liệu mà lập trình viên không muốn tiết lộ cho tiến trình con.
- **Vòng đời:** tiến trình cha và con có bộ nhớ khác nhau; sau khi khởi chạy, việc sửa đối tượng ở cha không tự cập nhật bản sao ở con.

Vì vậy, chương trình hoặc shell **phải chọn rõ** các giá trị môi trường muốn cấp khi tạo tiến trình mới.

## 4. Bash: gán biến không đồng nghĩa với xuất ra môi trường

Xem ví dụ:

~~~bash
#!/usr/bin/env bash

local_setting="only-in-this-shell"
export APP_MODE="staging"

bash -c 'printf "local_setting=<%s>\nAPP_MODE=<%s>\n" "$local_setting" "$APP_MODE"'
~~~

Trong môi trường thông thường, Bash con nhận:

~~~text
local_setting=<>
APP_MODE=<staging>
~~~

Giải thích:

1. `local_setting="..."` tạo một **biến shell**; khi chưa được `export`, Bash không tự đưa biến này vào môi trường tiến trình con.
2. `export APP_MODE="staging"` gán giá trị và đánh dấu `APP_MODE` để chuyển cho các chương trình con sau đó.
3. `bash -c '...'` tạo một tiến trình Bash mới; biến `APP_MODE` xuất hiện trong môi trường của nó.
4. Các dấu nháy đơn ở đoạn `bash -c '...'` khiến tham chiếu `$APP_MODE` được xử lý bởi **Bash con** thay vì bị Bash cha mở rộng trước.

Có thể kiểm tra thuộc tính export trong Bash bằng `declare -p APP_MODE`; hoặc quan sát biến môi trường thực tế của chương trình con bằng `env` khi công cụ này có sẵn.

### Truyền một giá trị môi trường cho riêng một lệnh

~~~bash
APP_MODE=staging python3 app.py
~~~

Dạng `NAME=value command` cấp giá trị môi trường cho **lệnh đó** theo quy tắc shell. Nó hữu ích khi chạy thử nghiệm mà không cần đặt `APP_MODE` lâu dài cho các lệnh khác. Không nhầm lẫn với phép gán thành phần của cấu trúc dữ liệu: chỉ có **một tên** `APP_MODE` và **một chuỗi** `staging`.

### Mảng Bash cũng không tự đi qua environment

~~~bash
features=("search" "metrics" "audit")
printf 'So phan tu: %s\n' "${#features[@]}"
~~~

`features` là **mảng Bash**. Dù Bash cho phép lưu và đọc phần tử mảng nội bộ, môi trường tiến trình thông thường **không có kiểu “mảng Bash”** để giữ nguyên cấu trúc đó. `export` không biến một mảng indexed thành một mảng có kiểu ở chương trình nhận.

Nếu cần truyền các phần tử cho một CLI, hãy dùng **mảng đối số** khi thích hợp:

~~~bash
features=("search" "metrics")
python3 tool.py "${features[@]}"
~~~

Cách này chuyển mỗi phần tử thành **một đối số riêng**. Nếu cần chuyển toàn bộ danh sách bằng **một biến môi trường**, bạn phải chọn một định dạng biểu diễn và cho bên nhận giải mã.

## 5. Ví dụ: chuỗi trong environment không tự biến thành JSON object

Một Bash script có thể đặt:

~~~bash
export APP_CONFIG='{"mode":"staging","retry":3,"features":["search","metrics"]}'
~~~

Giá trị `APP_CONFIG` là **một chuỗi văn bản**. Shell không tự xây đối tượng có ba thuộc tính; hệ điều hành không tự kiểm tra JSON; Python hay PowerShell cũng không tự giải mã chuỗi khi gọi API đọc biến môi trường.

Để kiểm chứng trong Python:

~~~python
import os

raw = os.environ["APP_CONFIG"]

print(type(raw).__name__)  # str
print(raw)
~~~

Bạn cần **chủ động** giải mã:

~~~python
import json
import os

raw = os.environ["APP_CONFIG"]
config = json.loads(raw)

print(type(config).__name__)            # dict
print(type(config["retry"]).__name__)   # int
print(type(config["features"]).__name__)  # list
~~~

Ở đây `json.loads` biết cách tạo các kiểu Python từ quy tắc biểu diễn JSON. Nếu nhận được JSON sai cú pháp, thao tác này có thể ném `json.JSONDecodeError`. Nếu JSON hợp lệ nhưng không phải **object** như mong đợi, ứng dụng vẫn phải kiểm tra kiểu và cấu trúc bên trong.

**Không nên kết luận rằng mọi chuỗi bắt đầu bằng `{` đều là JSON hợp lệ**, hay JSON hợp lệ thì tự an toàn cho ứng dụng. Dữ liệu có thể thiếu thuộc tính, sai kiểu hoặc vượt giới hạn cần thiết.

## 6. Tuần tự hóa và giải mã có kiểm tra

**Serialization (tuần tự hóa)** là biến đổi một giá trị có cấu trúc thành một biểu diễn phù hợp để lưu trữ/truyền tải. **Deserialization (giải mã)** chuyển biểu diễn đó về giá trị có cấu trúc theo một bộ quy tắc đã biết.

Với JSON:

| Giá trị nguồn | Biểu diễn JSON | Kiểu bên nhận có thể khôi phục |
| --- | --- | --- |
| Số nguyên `3` | `3` | Số nguyên hoặc kiểu số tương đương |
| Boolean `true` | `true` | Giá trị Boolean |
| Chuỗi `"staging"` | `"staging"` | Chuỗi |
| Danh sách hai phần tử | `["search","metrics"]` | Mảng/danh sách |
| Đối tượng có khóa và giá trị | `{"retry":3,"enabled":true}` | Object/hashtable/dict theo ngôn ngữ |

JSON có **kiểu và cú pháp riêng**, không bao phủ mọi kiểu của Python hoặc .NET. Những giá trị như hàm, file handle, ngày giờ tùy định dạng, lớp tùy biến hay vòng tham chiếu cần quy ước bổ sung hoặc có thể không biểu diễn trực tiếp được.

### Python: từ dict sang environment và trở về

Ví dụ độc lập sau chạy được khi Python có sẵn trong môi trường:

~~~python
import json
import os
import subprocess
import sys

config = {
    "mode": "staging",
    "retry": 3,
    "features": ["search", "metrics"],
    "enabled": True,
}

# 1. Chủ động serialize object thành chuỗi JSON.
encoded = json.dumps(config, separators=(",", ":"), ensure_ascii=False)

# 2. Tạo môi trường cho riêng tiến trình con.
child_env = os.environ.copy()
child_env["APP_CONFIG"] = encoded

# 3. Truyền chuỗi đó qua process environment.
child_code = (
    "import json, os; "
    "value = json.loads(os.environ['APP_CONFIG']); "
    "print(value['mode'], type(value['retry']).__name__, value['features'])"
)

subprocess.run(
    [sys.executable, "-c", child_code],
    env=child_env,
    check=True,
)
~~~

Kết quả thường là:

~~~text
staging int ['search', 'metrics']
~~~

Các bước có ý nghĩa riêng:

1. `json.dumps` tạo **chuỗi** với cú pháp JSON.
2. `child_env` là bảng ánh xạ tên–chuỗi đưa cho tiến trình con. Dùng `os.environ.copy()` để giữ các biến hiện có cần thiết; nếu tự tạo một bảng môi trường tối giản, chương trình con có thể thiếu `PATH` hoặc các giá trị hệ thống cần thiết.
3. `subprocess.run([...], env=child_env)` khởi chạy một Python con. Danh sách đối số giúp tránh phải truyền chuỗi cho shell phân tích lại.
4. Con dùng `json.loads` để tạo `dict` mới của **riêng tiến trình con**. Nó **không phải cùng đối tượng bộ nhớ** với `config` ở cha.

**Giới hạn cần nhớ:** Không có cơ chế tự đồng bộ. Nếu cha sửa `config["retry"]` sau khi tạo con, đối tượng đã được giải mã bên con sẽ không tự đổi giá trị.

### Kiểm tra hợp đồng dữ liệu ở bên nhận

Một ví dụ xử lý giá trị bị thiếu hoặc sai kiểu:

~~~python
import json
import os

raw = os.getenv("APP_CONFIG")

if raw is None:
    raise RuntimeError("Thiếu APP_CONFIG")

try:
    data = json.loads(raw)
except json.JSONDecodeError as exc:
    raise RuntimeError("APP_CONFIG không phải JSON hợp lệ") from exc

if not isinstance(data, dict):
    raise TypeError("APP_CONFIG phải là JSON object")

retry = data.get("retry")
if type(retry) is not int or not 0 <= retry <= 10:
    raise ValueError("retry phải là số nguyên từ 0 đến 10")

features = data.get("features")
if not isinstance(features, list) or not all(
    isinstance(item, str) for item in features
):
    raise ValueError("features phải là danh sách chuỗi")
~~~

Việc dùng `type(retry) is int` ở đây có chủ đích: trong Python, `bool` là một lớp con của `int` nên `isinstance(True, int)` là đúng, trong khi ứng dụng có thể muốn **từ chối Boolean** ở thuộc tính `retry`.

## 7. PowerShell: hashtable vẫn là dữ liệu nội bộ cho tới khi serialize

PowerShell hỗ trợ hashtable, array, object và pipeline đối tượng. Ví dụ:

~~~powershell
$config = @{
    mode = 'staging'
    retry = 3
    features = @('search', 'metrics')
    enabled = $true
}

$config.GetType().Name
$config.features.GetType().Name
~~~

Nhưng đối tượng `$config` **không tự có mặt** trong environment. PowerShell dùng cú pháp `$env:NAME` để truy cập biến môi trường của tiến trình; gán một giá trị chuỗi cho `$env:APP_CONFIG` là thao tác **riêng**.

Cách truyền JSON:

~~~powershell
$config = @{
    mode = 'staging'
    retry = 3
    features = @('search', 'metrics')
    enabled = $true
}

# Serialize rồi lưu CHUỖI vào biến môi trường của PowerShell.
$env:APP_CONFIG = $config | ConvertTo-Json -Depth 10 -Compress

# Một tiến trình PowerShell con đọc chuỗi và giải mã lại.
pwsh -NoProfile -Command '
    $raw = $env:APP_CONFIG
    $parsed = $raw | ConvertFrom-Json
    Write-Output $parsed.mode
    Write-Output $parsed.retry
'
~~~

Ví dụ dùng `pwsh` (PowerShell đa nền tảng) và giả định lệnh có trong `PATH`. Trên Windows chỉ có Windows PowerShell 5.1, có thể sử dụng `powershell.exe` với cú pháp tương ứng thay vì `pwsh`.

`ConvertTo-Json` biến hashtable thành **chuỗi JSON**; tham số `-Depth 10` được chọn để tránh làm mất cấu trúc lồng nhau do giới hạn độ sâu mặc định của cmdlet. `ConvertFrom-Json` tạo giá trị PowerShell mới, thông thường là `PSCustomObject` với object JSON, chứ không tự quay về **cùng đối tượng** hashtable ban đầu.

**Đừng nhầm pipeline đối tượng với biến môi trường:** `Get-Process | Where-Object ...` chuyển các đối tượng .NET qua pipeline PowerShell; khi tạo tiến trình native hoặc ghi `$env:...`, hệ điều hành không tự truyền các đối tượng đó qua environment.

### Nếu chỉ cần một giá trị nhỏ

~~~powershell
$retry = 3

$env:RETRY_COUNT = [string]$retry
Write-Output $env:RETRY_COUNT
~~~

Với số, Boolean hoặc cờ cấu hình đơn giản, đôi khi dùng mỗi thuộc tính trong **một biến môi trường riêng** dễ đọc hơn JSON. Bên nhận vẫn phải chuyển chuỗi sang kiểu phù hợp.

## 8. Chọn cách biểu diễn: một biến JSON hay nhiều biến đơn giản?

Hai lựa chọn thường gặp:

**Nhiều biến đơn:**

~~~text
APP_MODE=staging
RETRY_COUNT=3
FEATURE_SEARCH=true
FEATURE_METRICS=false
~~~

**Một biến chứa JSON:**

~~~text
APP_CONFIG={"mode":"staging","retry":3,"features":{"search":true,"metrics":false}}
~~~

| Tiêu chí | Nhiều biến môi trường đơn | Một biến JSON |
| --- | --- | --- |
| Độ dễ đọc trong cấu hình đơn giản | Thường tốt | Có thêm cú pháp JSON |
| Dữ liệu lồng nhau/danh sách | Cần nhiều quy ước đặt tên, ghép chuỗi | Biểu diễn trực tiếp theo JSON |
| Chuyển kiểu | Chuyển từng biến | Giải mã JSON rồi kiểm tra schema |
| Độ linh hoạt khi thay đổi schema | Cần thống nhất tên biến mới | Có thể mở rộng object, nhưng vẫn cần quản lý phiên bản/hợp đồng |
| Quoting khi truyền qua shell | Tương đối đơn giản cho từng chuỗi | Phải bảo vệ dấu nháy và ký tự đặc biệt của chuỗi JSON |
| Giới hạn kích thước | Tổng môi trường vẫn có giới hạn | Một biến lớn cũng có giới hạn riêng/tổng |
| Khả năng quan sát, gỡ lỗi | Dễ xem từng biến | Phải giải mã, tránh log dữ liệu nhạy cảm |

Không có lựa chọn đúng cho mọi hệ thống. Một ít cờ cấu hình thường nên có tên riêng rõ ràng. Cấu trúc phức tạp hoặc danh sách có thể dùng JSON **khi dung lượng nhỏ, dữ liệu không nhạy cảm và hai bên thống nhất cách giải mã**.

## 9. Environment, argv, stdin hay tệp: chọn đường truyền phù hợp

Biến môi trường chỉ là **một** cách đưa dữ liệu vào chương trình con.

| Cơ chế | Dùng khi | Điểm cần lưu ý |
| --- | --- | --- |
| **Environment** (`APP_MODE=...`) | Cấu hình đơn giản, giá trị nhỏ, ngữ cảnh của tiến trình | Chuỗi, được kế thừa theo môi trường, có giới hạn kích thước và vấn đề lộ thông tin |
| **Đối số CLI / argv** (`--config path`) | Cờ, tham số lệnh, đường dẫn ngắn, tên tác vụ | Phải giữ ranh giới đối số; tham số có thể hiện trong danh sách tiến trình |
| **stdin** | Dữ liệu đầu vào có kích thước biến đổi, nội dung không cần là biến môi trường | Quản lý luồng và EOF; tránh nhầm stdout/stderr; truyền dữ liệu theo giao thức |
| **Tệp cấu hình** | Cấu trúc lớn, nhiều phần, dữ liệu cần quản lý phiên bản hoặc kiểm tra độc lập | Quyền truy cập, đường dẫn, thay đổi đồng thời, vòng đời tệp |
| **IPC/Socket/API** | Dữ liệu động, nhiều thông điệp, giao tiếp hai chiều | Cần giao thức, kết nối và xử lý lỗi |

Ví dụ ứng dụng hỗ trợ tệp cấu hình:

~~~bash
app --config "/etc/myapp/config.json"
~~~

Đây có thể là cách rõ ràng hơn việc đặt toàn bộ cấu hình dài vào `APP_CONFIG`. Trường hợp ứng dụng chấp nhận nội dung JSON qua stdin, một luồng tiêu chuẩn cũng là lựa chọn:

~~~bash
app --config-stdin < config.json
~~~

Lệnh thứ hai chỉ là **minh họa hợp đồng CLI**: ứng dụng `app` phải thật sự cung cấp tùy chọn `--config-stdin`; không có quy tắc chung buộc mọi chương trình chấp nhận tên tùy chọn đó.

### Tại sao không dùng environment để truyền dữ liệu lớn?

Môi trường và danh sách đối số phải phù hợp với **giới hạn hệ điều hành, API và launcher**. Trên các hệ POSIX, kích thước tổng đối số cộng môi trường chịu những hạn chế của cơ chế tạo tiến trình; trên Windows, environment block và API cũng có các giới hạn khác. Không nên dựa trên một ngưỡng byte chung cho mọi OS, bản phát hành hay chương trình chạy.

Khi vượt giới hạn, khởi chạy tiến trình có thể thất bại trước khi chương trình đích chạy. Với cấu hình lớn, tệp, stdin hoặc cơ chế truyền dữ liệu chuyên dụng thường dễ quản lý hơn.

## 10. Dữ liệu nhị phân, Unicode và encoding

Environment không phải kênh nhị phân tổng quát:

- Trên POSIX, tên/giá trị môi trường theo API hệ điều hành là các chuỗi byte kết thúc bằng **NUL**, nên không thể chứa byte NUL bên trong.
- Trên Windows, environment sử dụng chuỗi theo biểu diễn Unicode của API hệ thống, vẫn có các yêu cầu định dạng và không giữ kiểu đối tượng.
- Khi Python truy cập `os.environ`, nó làm việc với **chuỗi văn bản**; quy tắc giải mã/biểu diễn giữa byte và chuỗi có thể phụ thuộc hệ điều hành và runtime.
- Dữ liệu JSON thường được biểu diễn thành văn bản; hai bên cần dùng encoding tương thích nếu truyền qua kênh byte ngoài environment.

Nếu bạn cần truyền bytes tùy ý, có thể dùng **base64** để biểu diễn thành chuỗi rồi bên nhận giải mã. Tuy nhiên base64:

1. **Không phải mã hóa bảo mật**: ai đọc được chuỗi base64 có thể giải mã lại nội dung.
2. Làm tăng kích thước dữ liệu.
3. Không giải quyết giới hạn dung lượng hoặc vấn đề lộ thông tin của môi trường.

Đối với dữ liệu nhị phân lớn, tệp hoặc luồng nhị phân thường phù hợp hơn.

## 11. Vòng đời và phạm vi: môi trường không phải kênh đồng bộ hai chiều

Giả sử Bash cha đặt:

~~~bash
export APP_MODE=staging
bash -c 'APP_MODE=production; export APP_MODE; printf "Con: %s\n" "$APP_MODE"'
printf 'Cha: %s\n' "$APP_MODE"
~~~

Thông thường:

~~~text
Con: production
Cha: staging
~~~

Tiến trình con nhận một môi trường ban đầu; nó thay đổi **môi trường của chính nó**. Thao tác ấy không gửi một bản cập nhật tự động về tiến trình cha.

Tương tự trong Python:

~~~python
import os
import subprocess
import sys

os.environ["APP_MODE"] = "staging"

subprocess.run(
    [sys.executable, "-c", "import os; os.environ['APP_MODE']='production'"],
    check=True,
)

print(os.environ["APP_MODE"])  # staging
~~~

Môi trường không phải bộ nhớ chia sẻ và cũng không phải cơ sở dữ liệu trạng thái toàn cục.

**Cấu hình ở cấp User/Machine trên Windows:** các API hay công cụ thay đổi environment trong cấu hình người dùng/hệ thống có thể ảnh hưởng đến **những tiến trình được tạo trong tương lai** theo cơ chế khởi chạy của Windows. Thay đổi này không có nghĩa mọi tiến trình đang chạy lập tức cập nhật bản môi trường của chính nó.

### `source` không giống khởi chạy tiến trình con

Trong Bash, khi bạn chạy `source settings.sh`, nội dung file được thực thi trong **shell hiện tại**, nên có thể sửa biến của shell hiện tại. Nhưng đây là **thực thi mã shell** và phải được giới hạn ở các tệp bạn tin cậy.

~~~bash
# settings.sh
export APP_MODE="staging"
~~~

~~~bash
source ./settings.sh
printf '%s\n' "$APP_MODE"
~~~

Đây là cách nạp **mã cấu hình Bash**, không phải một định dạng trao đổi object chuẩn giữa các ngôn ngữ. Không thay thế việc giải mã JSON bằng `source` một tệp cấu hình do người dùng không tin cậy cung cấp.

## 12. Quoting và truyền JSON qua shell đúng cách

JSON chứa dấu nháy kép, dấu ngoặc và có thể chứa ký tự khoảng trắng. Khi đặt JSON trực tiếp trong Bash, một cách đơn giản cho nội dung **do người viết script kiểm soát** là dùng nháy đơn:

~~~bash
export APP_CONFIG='{"mode":"staging","features":["search","metrics"]}'
python3 consume_config.py
~~~

Nháy đơn ở đây là **cú pháp Bash** giữ nguyên nội dung JSON; ký tự nháy đơn **không thuộc** giá trị `APP_CONFIG`. Nếu JSON cần chứa dấu nháy đơn hoặc được tạo từ dữ liệu động, đừng ghép chuỗi bằng tay theo giả định này.

Nếu có file JSON và tiện ích `jq` được cài đặt, có thể xác thực và nén chuỗi bằng:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# jq thất bại nếu nội dung không phải JSON hợp lệ.
APP_CONFIG=$(jq -c . ./config.json)
export APP_CONFIG

python3 consume_config.py
~~~

Cách này phù hợp khi dữ liệu nhỏ, `jq` sẵn có và chương trình nhận biết định dạng JSON. Không dùng nó để biến toàn bộ tệp cấu hình lớn hoặc chứa bí mật thành biến môi trường nếu không cần thiết.

### Tuyệt đối tránh diễn giải JSON như mã lệnh shell

Ví dụ sai hướng:

~~~bash
# KHÔNG làm điều này với nội dung JSON hoặc input không tin cậy:
# eval "$APP_CONFIG"
~~~

JSON là **dữ liệu**. `eval` coi chuỗi là **mã Bash** và có thể thực thi những nội dung ngoài ý muốn. Tương tự, trong Python không dùng `eval(raw)` để chuyển chuỗi JSON thành object; dùng `json.loads(raw)`.

Một chương trình CLI có thể có tùy chọn `--config-json` nhận chuỗi JSON, nhưng đó là **hợp đồng riêng của CLI**. Không suy từ sự tồn tại của một biến môi trường rằng mọi chương trình sẽ tự đọc, phân tích và áp dụng biến ấy.

## 13. Bảo mật: environment không phải kho bí mật chuyên dụng

Dù thường được dùng cho cấu hình, environment **không nên mặc định là nơi giữ bí mật an toàn**. Trong những môi trường cụ thể, biến môi trường có thể xuất hiện trong log chẩn đoán, dữ liệu crash dump, thông tin tiến trình, công cụ debug hoặc trạng thái mà hệ thống quản lý tiến trình/CI cho phép đọc. Quyền xem cụ thể phụ thuộc hệ điều hành, quyền truy cập và cách công cụ được cấu hình.

Một số nguyên tắc:

- Không in toàn bộ môi trường bằng `env`, `printenv` hoặc `Get-ChildItem Env:` lên log công khai khi có giá trị nhạy cảm.
- Không gắn JSON chứa token/mật khẩu vào biến môi trường chỉ vì nó tiện để copy; ưu tiên cơ chế secret management được nền tảng hỗ trợ.
- Tránh truyền bí mật trên đối số CLI khi có nguy cơ bị ghi lại trong lịch sử hoặc danh sách tiến trình.
- Nếu phải truyền dữ liệu nhạy cảm qua stdin, tệp hoặc IPC, vẫn phải áp dụng quyền truy cập và chính sách vòng đời phù hợp.
- Không nhầm base64 với che giấu hay mã hóa an toàn.

Bảo mật là một yếu tố chọn **kênh truyền dữ liệu**, chứ không phải thuộc tính được đảm bảo bởi việc dữ liệu đang nằm trong biến môi trường.

## 14. Những hiểu lầm phổ biến

| Nhận định | Vì sao không đúng? | Cách hiểu/cách làm phù hợp |
| --- | --- | --- |
| “Gán một dict Python sẽ tạo biến môi trường cùng tên.” | Dict là biến nội bộ của Python | Chọn tên `APP_CONFIG`, dùng `json.dumps` rồi gán vào `os.environ` hoặc `env` của tiến trình con |
| “`export` một mảng Bash khiến Python nhận được list.” | Environment không mang kiểu mảng Bash | Dùng argv cho danh sách đối số; dùng JSON nếu cần một giá trị có cấu trúc |
| “`RETRY_COUNT=3` nghĩa là chương trình nhận số nguyên.” | Giá trị môi trường là chuỗi `3` | Chuyển kiểu và kiểm tra phạm vi ở bên nhận |
| “PowerShell pipeline có object nên `$env:CONFIG` cũng giữ object.” | Pipeline .NET và environment là hai cơ chế khác nhau | `ConvertTo-Json` trước khi đặt môi trường; `ConvertFrom-Json` ở bên nhận |
| “Đưa JSON vào environment thì chương trình tự giải mã.” | Hệ điều hành không biết hợp đồng JSON | Ứng dụng phải gọi parser và kiểm tra schema |
| “Con sửa biến môi trường thì cha thấy ngay.” | Môi trường mỗi tiến trình độc lập sau khi khởi chạy | Dùng IPC, file hoặc giao thức khác khi cần trả dữ liệu |
| “Base64 giúp truyền secrets an toàn.” | Base64 chỉ là encoding, có thể giải mã công khai | Dùng secret management và quyền truy cập phù hợp |
| “Biến môi trường chứa được mọi kích thước dữ liệu.” | Khởi chạy tiến trình có giới hạn | Dùng tệp/stdin/IPC cho dữ liệu lớn |
| “Có thể `eval` JSON để đọc nhanh hơn.” | `eval` thực thi mã; JSON là dữ liệu | Dùng parser JSON, không thực thi nội dung |

## 15. Thực hành

### Bài 1 — Xác định kiểu dữ liệu thực tế

Cho cấu hình Bash:

~~~bash
export PORT=8080
export FEATURES='["search","metrics"]'
~~~

Một chương trình Python đọc:

~~~python
import os

port = os.environ["PORT"]
features = os.environ["FEATURES"]
print(type(port).__name__, type(features).__name__)
~~~

**Câu hỏi:** chương trình sẽ in kiểu gì? `PORT` có tự là số và `FEATURES` có tự là mảng không?

**Đáp án:** `str str`. Để dùng `PORT` như số, cần `int(port)` cùng kiểm tra dải hợp lệ; để dùng `FEATURES` như danh sách, cần `json.loads(features)` rồi kiểm tra các phần tử.

### Bài 2 — Phân biệt biến shell và environment

Từ Bash:

~~~bash
settings='{"mode":"test"}'
bash -c 'printf "APP_CONFIG=%s\n" "$APP_CONFIG"'
~~~

**Câu hỏi:** vì sao Bash con không thấy `settings`? Làm gì nếu muốn tiến trình con nhận nội dung dưới tên `APP_CONFIG`?

**Đáp án:** `settings` là biến shell chưa export và chương trình con cũng đang đọc tên khác (`APP_CONFIG`). Có thể gán `export APP_CONFIG="$settings"` ở cha trước khi gọi Bash con, hoặc dùng `APP_CONFIG="$settings" bash -c '...'` cho riêng một lệnh.

### Bài 3 — Truyền JSON từ PowerShell

Tạo hashtable:

~~~powershell
$settings = @{
    retry = 2
    enabled = $true
    targets = @('api', 'worker')
}
~~~

**Yêu cầu:** đặt dữ liệu vào biến môi trường `APP_CONFIG` dưới dạng JSON.

**Đáp án:**

~~~powershell
$env:APP_CONFIG = $settings | ConvertTo-Json -Depth 10 -Compress
~~~

Để đọc lại thành đối tượng PowerShell trong tiến trình khác:

~~~powershell
$config = $env:APP_CONFIG | ConvertFrom-Json
$config.retry
$config.targets
~~~

Lưu ý kết quả là object được tạo lại từ JSON, không phải tham chiếu tới hashtable ban đầu.

### Bài 4 — Chọn kênh truyền

Với từng tình huống, chọn một cách truyền phù hợp:

1. Bật chế độ log chi tiết cho một lệnh CLI.
2. Truyền một tài liệu JSON có dung lượng nhiều MB để xử lý.
3. Truyền tên đường dẫn đầu vào và đường dẫn đầu ra cho công cụ chuyển đổi.
4. Nhận phản hồi dạng nhiều thông điệp liên tục từ tiến trình con.

**Gợi ý đáp án:** (1) biến môi trường hoặc cờ CLI; (2) tệp hoặc stdin; (3) các đối số CLI rõ ràng; (4) pipeline/IPC hoặc giao thức luồng phù hợp. Đánh giá thêm về dung lượng, lỗi, quyền truy cập và hỗ trợ thực tế của chương trình đích.

### Bài 5 — Phát hiện lỗi dữ liệu

Giả sử `APP_CONFIG` chứa:

~~~json
{"retry":"three","features":["search",1]}
~~~

**Câu hỏi:** JSON có hợp lệ không? Nếu hợp lệ, ứng dụng đã có thể dùng ngay không?

**Đáp án:** JSON có thể hợp lệ về **cú pháp**, nhưng `retry` là chuỗi không phải số và `features` chứa phần tử số thay vì toàn chuỗi. Bên nhận vẫn phải **kiểm tra cấu trúc và kiểu dữ liệu theo hợp đồng** trước khi sử dụng.

## 16. Ghi nhớ

**Dữ liệu có cấu trúc không tự trở thành biến môi trường vì môi trường của tiến trình là các cặp tên–giá trị chuỗi, còn đối tượng/mảng/kiểu dữ liệu thuộc runtime của ngôn ngữ.** `export` trong Bash, `$env:NAME` trong PowerShell và `os.environ` trong Python chỉ xác định các chuỗi nào được cung cấp ở môi trường tiến trình; chúng không tự chuyển một dict/hashtable thành một cấu trúc chung giữa các ngôn ngữ.

Khi cần truyền cấu trúc nhỏ qua environment, hãy **tuần tự hóa có chủ đích**, ví dụ JSON, giữ nguyên chuỗi bằng quoting, rồi **giải mã và kiểm tra schema** ở chương trình nhận. Với dữ liệu lớn, nhạy cảm hoặc có vòng đời phức tạp, cân nhắc tệp, stdin, API hoặc IPC thích hợp. Luôn xác định ranh giới tiến trình, biến nào được kế thừa, cách xử lý mã thoát và những giả định về PATH trước khi tự động hóa.
