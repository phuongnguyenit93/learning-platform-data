# Giới hạn kích thước và quy tắc biểu diễn giá trị

Biến môi trường (*environment variable*) là một phương thức truyền cấu hình đến chương trình khi khởi chạy: chẳng hạn `PATH` chỉ nơi tìm executable, `LANG` liên quan thiết lập ngôn ngữ, `APP_MODE` chọn chế độ hoạt động, hay `HTTP_PROXY` cấu hình proxy. Chúng xuất hiện quen thuộc trong Bash, PowerShell, terminal, script, CI và container, nhưng **không phải kho dữ liệu không giới hạn hoặc cấu trúc dữ liệu có kiểu**.

Bài học thuộc chương **Biến môi trường** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Khi làm chủ dòng lệnh, đường dẫn, quoting, pipeline, luồng vào/ra và mã thoát, cần hiểu ba điều: **giá trị môi trường được biểu diễn như thế nào**, **kích thước bị giới hạn ở những tầng nào**, và **cách truyền cấu hình/dữ liệu đủ an toàn để tiến trình con nhận đúng giá trị**. Những khác biệt giữa Bash và PowerShell đặc biệt quan trọng khi script hoạt động trên Linux, macOS, Windows hoặc môi trường CI.

## 1. Mô hình cơ bản: tên và giá trị

Về mặt giao diện tiến trình, môi trường thường được biểu diễn thành tập hợp các cặp **tên → giá trị**. Trên các hệ POSIX, chương trình nhận một mảng chuỗi có dạng `NAME=value`, kết thúc bằng byte NUL cho từng phần tử. Trên Windows, API tiến trình làm việc với *environment block* theo quy ước riêng, thường là các chuỗi UTF-16 kết thúc bằng ký tự NUL.

Ví dụ môi trường:

~~~text
APP_MODE=development
LOG_LEVEL=info
APP_PORT=8080
PATH=/usr/local/bin:/usr/bin:/bin
~~~

Không có kiểu `integer`, `boolean` hay `list` được tự động mang theo tên biến. `APP_PORT=8080` chứa **chuỗi** `8080`. Nếu ứng dụng cần số nguyên cổng mạng, nó phải phân tích và xác thực chuỗi ấy, bao gồm miền giá trị hợp lệ.

Một chương trình con thường nhận **bản môi trường ban đầu** do bên gọi cung cấp khi được tạo. Thay đổi giá trị ở process cha sau đó không tự cập nhật process con đang chạy, và con cũng không tự sửa được môi trường cha. Do đó, khi kiểm tra giới hạn kích thước, cần xét **môi trường mà process con thực sự nhận**, không chỉ các biến đang hiển thị trong một shell khác.

## 2. Quy tắc biểu diễn tên biến

### 2.1. Tên dành cho shell và tên trong API môi trường không hoàn toàn giống nhau

Trong Bash, tên biến thông thường dùng ký tự chữ, chữ số và dấu gạch dưới, **không bắt đầu bằng chữ số**. Để script dễ di động, nên dùng tên ASCII theo dạng:

~~~text
APP_MODE
APP_PORT
SERVICE_ENDPOINT
BUILD_CACHE_DIR
~~~

Ví dụ Bash:

~~~bash
export APP_MODE='development'
export APP_PORT='8080'

# Không hợp lệ như phép gán biến Bash:
# export 1PORT=8080
# export APP-NAME=test
~~~

Tên biến môi trường truyền qua API cấp hệ điều hành có thể có các chi tiết riêng; **cú pháp tên hợp lệ trong API không bảo đảm là identifier hợp lệ của mọi shell**. Trên POSIX, phần tên không thể chứa dấu `=` theo quy ước `NAME=value`, và không thể chứa byte NUL. Trên Windows, API có những quy tắc riêng cùng một số mục nội bộ đặc biệt; không nên tự tạo tên kỳ lạ rồi giả định Bash, PowerShell và mọi runtime đều xử lý nhất quán.

**Khuyến nghị:** dùng tên `UPPER_SNAKE_CASE` ngắn, rõ nghĩa, không dấu cách và không ký tự đặc biệt. Thống nhất cách viết trong script, tài liệu và cấu hình triển khai.

### 2.2. Phân biệt hoa/thường

Trong môi trường POSIX, `APP_MODE` và `app_mode` là hai tên khác nhau. Trên Windows, tên biến môi trường thường được xử lý **không phân biệt hoa/thường**, nên `Path` và `PATH` thường chỉ cùng một biến trong ngữ cảnh đó. Cần lưu ý hành vi của shell, filesystem và API liên quan thay vì tự chuyển tên giữa các hệ điều hành.

Không dùng hai biến chỉ khác nhau ở chữ hoa/thường nếu ứng dụng phải chạy đa nền tảng.

## 3. Giá trị là chuỗi, không mang schema

Môi trường không tự phân biệt các biểu diễn sau:

~~~text
FEATURE_ENABLED=true
FEATURE_ENABLED=1
FEATURE_ENABLED=yes
FEATURE_ENABLED=on
~~~

Chúng đều là chuỗi. Ứng dụng phải định nghĩa tập giá trị chấp nhận được và cách xử lý trường hợp khác kỳ vọng. Tương tự, ngày giờ, danh sách đường dẫn và JSON đưa vào một biến cũng chỉ là **văn bản** đối với hệ điều hành.

Ví dụ Python đọc và xác thực giá trị:

~~~python
import os

raw = os.environ.get("APP_PORT", "8080")

try:
    port = int(raw)
except ValueError as exc:
    raise ValueError("APP_PORT phải là số nguyên") from exc

if not (1 <= port <= 65535):
    raise ValueError("APP_PORT phải nằm trong khoảng 1..65535")
~~~

Việc đặt `APP_PORT` thành chuỗi `"abc"` vẫn có thể được hệ điều hành chấp nhận; lỗi chỉ xuất hiện khi ứng dụng cố diễn giải nó thành số. Tương tự, `FEATURE_ENABLED=false` không tự tạo giá trị Boolean `false`.

Một định dạng có schema như JSON có thể được mã hóa vào một chuỗi biến môi trường, nhưng khi dữ liệu dài hoặc phức tạp, **file cấu hình** với parser/schema rõ ràng thường dễ kiểm tra hơn.

## 4. Ràng buộc ký tự: dấu bằng, dấu xuống dòng và byte NUL

### 4.1. Giá trị có thể chứa dấu bằng

Giới hạn `NAME=value` dùng **dấu bằng đầu tiên** để phân tách tên và giá trị. Dấu bằng xuất hiện tiếp trong giá trị không nhất thiết gây lỗi.

~~~bash
export QUERY_STRING='name=An&mode=full'
printf '%s\n' "$QUERY_STRING"
~~~

Kết quả:

~~~text
name=An&mode=full
~~~

Vì vậy, **không được tách mọi dấu bằng thành các cột riêng** khi tự phân tích một dòng môi trường. Với định dạng `.env`, cách viết và phân tích giá trị phụ thuộc parser đang dùng; không có một chuẩn `.env` chung mà mọi công cụ đều tuân thủ.

### 4.2. Giá trị có thể chứa khoảng trắng và xuống dòng

Trong Bash, dấu nháy đơn giữ nội dung literal (ngoại trừ việc bản thân dấu nháy đơn cần quy tắc riêng):

~~~bash
export GREETING='Xin chào, người học'
printf '<%s>\n' "$GREETING"
~~~

Bash còn có cú pháp `$'...'` để tạo ký tự đặc biệt:

~~~bash
export MULTILINE=$'dòng một\ndòng hai'
printf '%s\n' "$MULTIL"
~~~

Giá trị thực có **ký tự xuống dòng**, không chỉ hai ký tự `\` và `n`. Do đó, thao tác như `env | grep NAME` hoặc tách mỗi dòng thành một cặp biến có thể đọc sai dữ liệu nếu biến chứa newline. Với dữ liệu nhiều dòng, cần định dạng có quy tắc escape rõ ràng hoặc cơ chế phân tách an toàn.

### 4.3. Byte NUL không thể nằm trong giá trị môi trường

Trên các giao diện tiến trình thông thường của POSIX, NUL (`\0`) là ký tự **kết thúc chuỗi**. Trên Windows, ký tự NUL cũng có vai trò phân cách/kết thúc trong environment block. Vì vậy, **không thể lưu tùy ý dữ liệu nhị phân chứa NUL trong một biến môi trường thông thường**.

Bash còn có giới hạn riêng: biến shell không thể chứa byte NUL. Nếu muốn chuyển **dữ liệu nhị phân** hoặc nội dung file nguyên vẹn, hãy dùng stdin, file hoặc giao thức truyền dữ liệu thích hợp; đừng chỉ tăng giới hạn kích thước của biến.

### 4.4. Rỗng khác với không được định nghĩa

Hai trường hợp này có thể có ý nghĩa khác nhau:

~~~text
APP_TOKEN=       # Biến tồn tại với giá trị rỗng, theo ví dụ minh họa
(biến APP_TOKEN không có trong môi trường)
~~~

Trong Bash:

~~~bash
unset APP_LABEL
printf 'Unset flag: %s\n' "${APP_LABEL+x}"

export APP_LABEL=''
printf 'Empty flag: %s\n' "${APP_LABEL+x}"
printf 'Empty length: %s\n' "${#APP_LABEL}"
~~~

Giá trị `${APP_LABEL+x}` rỗng khi biến chưa được đặt và bằng `x` khi biến đã được đặt, kể cả có giá trị rỗng. Đoạn này chỉ kiểm tra trạng thái trong Bash hiện tại; khi cần xác minh **biến môi trường được truyền cho child**, hãy gọi lệnh ngoài hoặc chương trình con.

Trong PowerShell, hành vi gán `$null` hoặc chuỗi rỗng cho `$env:NAME` có các khác biệt theo phiên bản; PowerShell 7.5 có khả năng giữ chuỗi rỗng khác một số phiên bản cũ. Nếu ứng dụng cần phân biệt *unset* với *empty*, hãy kiểm thử đúng phiên bản PowerShell và API đích, không suy từ một cú pháp duy nhất.

## 5. Quoting ảnh hưởng đến giá trị như thế nào?

Quoting ở shell quyết định **khi nào ký tự được shell diễn giải**, không phải kiểu dữ liệu của môi trường.

Trong Bash:

~~~bash
export NAME='Linh'
export MESSAGE_1='Xin chào $NAME'
export MESSAGE_2="Xin chào $NAME"

printf 'Single quote: %s\n' "$MESSAGE_1"
printf 'Double quote: %s\n' "$MESSAGE_2"
~~~

Kết quả:

~~~text
Single quote: Xin chào $NAME
Double quote: Xin chào Linh
~~~

Sau khi gán, các biến `MESSAGE_1` và `MESSAGE_2` chứa chuỗi; chúng không “nhớ” được tạo từ loại dấu nháy nào. Khi truyền biến cho một lệnh:

~~~bash
export INPUT_FILE='./reports/annual summary.csv'

# Quote để INPUT_FILE đi thành đúng một đối số.
python3 process.py "$INPUT_FILE"
~~~

Nếu bỏ quote, Bash có thể tách đường dẫn theo khoảng trắng hoặc mở rộng wildcard. Giá trị biến môi trường **không tự tạo ra shell injection** chỉ vì nó chứa ký tự đặc biệt; nguy cơ xuất hiện khi chương trình hoặc script **ghép chuỗi rồi diễn giải lại nó thành mã lệnh**, chẳng hạn dùng `eval` hoặc gọi shell với chuỗi lệnh không tin cậy.

Trên PowerShell, dấu nháy đơn cũng giữ literal và dấu nháy kép có thể nội suy biến:

~~~powershell
$name = 'Linh'
$env:MESSAGE_1 = 'Xin chào $name'
$env:MESSAGE_2 = "Xin chào $name"

$env:MESSAGE_1
$env:MESSAGE_2
~~~

Không áp dụng máy móc quy tắc escape của Bash cho PowerShell hay Windows `cmd.exe`. Quoting là một phần của **ngôn ngữ shell**, còn môi trường là dữ liệu process.

## 6. Giới hạn kích thước: không có một con số dùng cho mọi hệ

Câu hỏi “một biến môi trường được dài tối đa bao nhiêu?” không có đáp án duy nhất cho mọi hệ thống. Cần tách **ít nhất bốn tầng giới hạn**:

| Tầng | Điều bị giới hạn | Tác động |
| --- | --- | --- |
| Một biến/chuỗi `NAME=value` | Chiều dài một mục riêng | Biến quá dài có thể bị từ chối dù tổng môi trường chưa lớn |
| Tổng đối số và môi trường khi tạo process | Dữ liệu chương trình cần nhận ở lúc khởi động | Chạy lệnh có thể báo “Argument list too long” hoặc lỗi tạo process |
| Shell/CLI/công cụ trung gian | Command line, parser, cơ chế lưu cấu hình | Có thể cắt ngắn, báo lỗi hoặc diễn giải sai |
| Ứng dụng/framework triển khai | Validator, launcher, container runtime, CI, proxy, hệ cấu hình | Có thể áp đặt giới hạn nhỏ hơn hệ điều hành |

Một biến đủ ngắn với **API đặt biến** chưa chắc cho phép **khởi chạy tiến trình con** nếu tổng môi trường và các đối số đã quá lớn.

Kích thước còn phụ thuộc **byte so với ký tự**, encoding, số lượng biến, chiều dài tên và các ký tự phân cách/kết thúc. Việc đếm số ký tự người dùng nhìn thấy không đủ để kết luận còn bao nhiêu dung lượng.

## 7. Trên Linux/POSIX: liên hệ giữa argv, env và ARG_MAX

Khi chương trình được khởi chạy qua giao diện như `execve`, hệ thống phải nhận cả:

- **`argv`:** danh sách đối số, mỗi đối số là một chuỗi;
- **`envp`:** các mục môi trường, mỗi mục thường là chuỗi `NAME=value`;
- các ký tự kết thúc và cấu trúc phụ trợ cần thiết.

Trên nhiều hệ Unix-like, **`ARG_MAX`** liên quan giới hạn kích thước dữ liệu đối số và môi trường tại thời điểm khởi chạy chương trình. Nó **không đơn giản là giới hạn riêng cho giá trị một biến**.

Trên hệ cung cấp `getconf`:

~~~bash
getconf ARG_MAX
~~~

Lệnh này cho biết một giá trị giới hạn do môi trường hệ thống công bố. Không sử dụng giá trị trả về như số byte còn trống chính xác cho dữ liệu mới: các đối số hiện có, môi trường khác, dữ liệu phụ trợ và chính sách kernel vẫn ảnh hưởng.

### 7.1. Linux có nhiều giới hạn đồng thời

Trên Linux hiện đại, kích thước chung của đối số/môi trường khi `execve` còn chịu ảnh hưởng của **giới hạn stack** của tiến trình và các quy tắc kernel. Kernel cũng đặt giới hạn **một chuỗi riêng lẻ** (ví dụ `MAX_ARG_STRLEN` trong mã nguồn Linux thường tính theo số trang bộ nhớ). Vì vậy:

- Một biến rất dài có thể thất bại dù tổng kích thước còn thấp hơn `getconf ARG_MAX`.
- Nhiều biến ngắn cộng với nhiều đối số dài cũng có thể thất bại.
- Thay đổi cấu hình stack/process có thể làm thay đổi giới hạn hiệu dụng.
- Không nên lấy một con số ví dụ trên máy Linux này làm hợp đồng cho mọi kernel, kiến trúc và cấu hình khác.

Lỗi hệ thống thường liên quan `E2BIG`, được chương trình hoặc shell trình bày như `Argument list too long`. Tên lỗi có chữ “argument” nhưng nguyên nhân **có thể là tổng biến môi trường và đối số**, hoặc một mục đơn lẻ quá lớn.

### 7.2. Đừng tự cộng chuỗi rồi coi là đủ

Giả sử có 200 biến, mỗi biến 1 KiB, và một lệnh có 10.000 đối số. Chỉ tính nội dung các biến sẽ bỏ sót kích thước `argv`, tên biến, dấu bằng, byte NUL và cấu trúc liên quan. Mức an toàn còn phụ thuộc cách shell và công cụ tạo process.

Nếu script thất bại sau khi thêm cấu hình rất lớn vào một biến, cần xem cả **độ dài biến mới**, **toàn bộ environment** và **danh sách đối số**. Tránh sửa lỗi bằng cách chỉ đổi cách quote; quoting không loại bỏ giới hạn hệ thống.

## 8. Windows: environment block, Unicode và giới hạn công cụ

Windows cung cấp môi trường tiến trình theo **environment block**, với các chuỗi kết thúc bằng NUL và một ký tự NUL bổ sung để đánh dấu hết block. Các API Unicode thông thường biểu diễn chuỗi bằng **UTF-16**. Vì vậy, số **UTF-16 code unit** có thể khác số ký tự nhìn thấy, nhất là với emoji hoặc ký tự nằm ngoài Basic Multilingual Plane.

Windows có những giới hạn ở API đặt biến, tạo process và ở các công cụ như `cmd.exe`, PowerShell, bộ lập lịch hay framework. Không được lấy **giới hạn dòng lệnh của `cmd.exe`** làm giới hạn môi trường của mọi ứng dụng Windows. Cũng không nên áp một giới hạn cố định của environment block từ phiên bản Windows cũ lên mọi phiên bản hiện nay.

Thực tế cần nhớ:

1. **Command line** và **environment block** là hai phần dữ liệu khác nhau khi tạo process.
2. Các API/lớp phần mềm có thể có **giới hạn từng biến** hoặc tổng cấu hình riêng.
3. Các công cụ đặt biến lâu dài, ví dụ `setx`, có hành vi và giới hạn khác việc gán `$env:NAME` trong PowerShell hiện tại; có công cụ có thể **cắt ngắn** giá trị rất dài.
4. Unicode không được đo bằng một số lượng “ký tự mắt thường” khi giới hạn được tính theo code unit hoặc byte.
5. Kết quả giữa PowerShell chạy trên Windows và PowerShell trên Linux/macOS có thể khác vì cùng cú pháp PowerShell nhưng **nền tảng tạo process khác nhau**.

Nếu ứng dụng cần chấp nhận biến dài, hãy **kiểm thử ngay trên runtime, OS, phiên bản và công cụ triển khai đích**. Đây là cách đáng tin cậy hơn việc chọn sẵn một con số “tối đa” duy nhất.

## 9. Đo kích thước và kiểm tra biểu diễn trên Bash

### 9.1. Đếm byte thay vì suy từ ký tự

Ví dụ:

~~~bash
export DEMO_TEXT='Tiếng Việt có dấu'

# Số byte của giá trị (không tự in nội dung lên màn hình).
printf '%s' "$DEMO_TEXT" | wc -c

# Bash: số đơn vị đếm ký tự phụ thuộc locale.
printf 'Bash length: %s\n' "${#DEMO_TEXT}"
~~~

`wc -c` đếm **byte** đầu ra của `printf`. `${#DEMO_TEXT}` đếm độ dài theo cách xử lý chuỗi của Bash và locale; khi có UTF-8, số này có thể khác số byte. Với giá trị chứa ký tự NUL, Bash không thể lưu nguyên vẹn trong biến, nên phép đo trên biến không kiểm chứng được dữ liệu nhị phân tùy ý.

Nếu cần đo kích thước mục `NAME=value` một cách gần đúng theo byte:

~~~bash
name='DEMO_TEXT'
value=$DEMO_TEXT

name_bytes=$(printf '%s' "$name" | wc -c)
value_bytes=$(printf '%s' "$value" | wc -c)

# POSIX env string: tên + "=" + giá trị + NUL kết thúc.
estimated_bytes=$((name_bytes + 1 + value_bytes + 1))

printf 'Approximate NAME=value entry bytes: %s\n' "$estimated_bytes"
~~~

Đây chỉ là **một mục môi trường**, chưa bao gồm con trỏ, các biến khác, đối số hoặc cấu trúc kernel. Nếu môi trường đã quá lớn, chính các lệnh ngoài như `wc` cũng có thể không khởi chạy; khi debug trường hợp đó cần công cụ/đoạn chương trình chạy trong ngữ cảnh phù hợp.

### 9.2. Đo tổng môi trường kế thừa được

Trên một hệ có GNU `env` hỗ trợ `-0`:

~~~bash
# Đếm tổng số byte dạng NAME=value\0 trong output của env.
env -0 | wc -c
~~~

`env -0` in mỗi mục môi trường kết thúc bằng byte NUL, tránh nhầm lẫn khi giá trị chứa newline. Lệnh này **không hiển thị giá trị bí mật**, chỉ đưa tổng kích thước qua `wc`. Tuy nhiên, nó cần khởi chạy `env` và `wc` thành công, và số đo chỉ là dữ liệu environment mà process đó nhận; nó không bao gồm đối số hay overhead lúc tạo process.

Trên một số hệ POSIX/BSD, `env -0` không có sẵn hoặc có cú pháp khác. Tránh giả định một lệnh nhất định tồn tại ở mọi OS. Lệnh `env` không có `-0` thường in mỗi cặp trên một dòng nên **không dùng dấu xuống dòng làm dấu phân cách chắc chắn**.

### 9.3. Kiểm tra có giá trị không mà không in secret

~~~bash
if [[ -v API_TOKEN ]]; then
    printf 'API_TOKEN is defined in Bash\n'
else
    printf 'API_TOKEN is not defined in Bash\n'
fi
~~~

`[[ -v ... ]]` kiểm tra trạng thái biến trong Bash, **không xác nhận biến đã export cho child**. Khi cần chứng minh biến được truyền, chạy một process con tự kiểm tra sự tồn tại và chỉ in kết quả boolean, không in giá trị token.

Ví dụ:

~~~bash
if bash -c '[[ -v API_TOKEN ]]'; then
    printf 'Child sees API_TOKEN\n'
else
    printf 'Child does not see API_TOKEN\n'
fi
~~~

Shell con sẽ nhận biến khi môi trường được truyền phù hợp. Cẩn thận: startup script hoặc cơ chế cấu hình child có thể tự tạo biến; với bài kiểm tra chặt chẽ, dùng process/launcher kiểm soát rõ môi trường.

## 10. Đo độ dài trong PowerShell

Trong PowerShell:

~~~powershell
$env:DEMO_TEXT = 'Tiếng Việt có dấu'

# Số UTF-16 code unit trong .NET string.
$env:DEMO_TEXT.Length

# Số byte nếu mã hóa giá trị thành UTF-16 little-endian.
[System.Text.Encoding]::Unicode.GetByteCount($env:DEMO_TEXT)
~~~

`.Length` của .NET `System.String` trả số **UTF-16 code unit**, không phải số grapheme/ký tự hiển thị. `Encoding.Unicode` trong .NET là UTF-16 little-endian. Đây là phép đo **phần giá trị**, chưa cộng tên biến, dấu bằng, ký tự NUL hoặc những mục khác trong environment block.

Đối với byte UTF-8 (chẳng hạn trước khi ghi file JSON hoặc gửi qua API):

~~~powershell
[System.Text.Encoding]::UTF8.GetByteCount($env:DEMO_TEXT)
~~~

Số byte UTF-8 và UTF-16 có thể khác. Chọn phép đo theo **giao diện thực sự dùng dữ liệu**, không chọn encoding chỉ vì shell đang hiển thị Unicode đúng.

### 10.1. Đếm mà không lộ dữ liệu

Nếu cần kiểm tra chiều dài biến nhạy cảm:

~~~powershell
if (Test-Path Env:API_TOKEN) {
    $value = [Environment]::GetEnvironmentVariable('API_TOKEN', 'Process')
    if ($null -eq $value) {
        'API_TOKEN is absent'
    }
    else {
        "API_TOKEN UTF-16 units: $($value.Length)"
    }
}
else {
    'API_TOKEN is absent'
}
~~~

Đoạn minh họa có thể cho biết kích thước mà không in secret. Không dùng `Get-ChildItem Env:` rồi ghi toàn bộ ra file log CI nếu môi trường có token hoặc dữ liệu nhạy cảm.

## 11. Newline, dấu cách và định dạng .env

File `.env` được nhiều công cụ sử dụng, nhưng **không phải tất cả parser .env đều dùng cùng quy tắc** về quote, escape, comment, Unicode và xuống dòng.

Ví dụ một file đơn giản:

~~~dotenv
APP_MODE=production
PORT=8080
GREETING="Xin chào"
~~~

Một parser có thể bỏ dấu nháy kép khi đọc; parser khác có thể giữ nó như nội dung literal, tùy định dạng/công cụ. Giá trị nhiều dòng hoặc chuỗi có `#`, `=`, dấu cách và ký tự escape càng dễ gây khác biệt.

Đừng cho rằng `source .env` luôn tương đương nạp một file dotenv. Trong Bash, `source` **thực thi file như code shell**: nội dung có command substitution, lệnh phụ hoặc ký tự đặc biệt có thể được thực thi; các dòng gán biến cũng không tự được export nếu không có cơ chế phù hợp.

Nếu phải lưu cấu hình nhiều dòng/structured data:

- Dùng JSON, YAML hoặc định dạng cấu hình có parser xác định khi cần schema và nhiều trường.
- Nếu dùng dotenv, chốt một parser và viết test cho dấu cách, dấu nháy, dấu bằng, ký tự `#`, newline và Unicode.
- Không đưa file .env hoặc toàn bộ môi trường chứa bí mật vào log, artifact công khai hay repository.
- Khi cần tái tạo giá trị chính xác, kiểm tra qua chương trình tiêu thụ biến thay vì suy từ cú pháp trên file.

## 12. Kích thước PATH và các biến dạng danh sách

`PATH` là ví dụ điển hình của biến **là chuỗi nhưng được ứng dụng diễn giải thành danh sách đường dẫn**.

Trên Linux/macOS, thành phần thường cách nhau bằng `:`:

~~~bash
printf '%s\n' "$PATH"
command -v python3
~~~

Trên Windows, thành phần PATH thường cách nhau bằng `;`. Trong PowerShell có thể dùng dấu phân tách do nền tảng cung cấp:

~~~powershell
$env:PATH
[System.IO.Path]::PathSeparator
Get-Command python -ErrorAction SilentlyContinue
~~~

Nếu tự nối PATH nhiều lần ở startup script, giá trị có thể tăng không cần thiết:

~~~bash
# Ví dụ dễ tạo thành phần trùng khi file bị source nhiều lần.
export PATH="$HOME/bin:$PATH"
~~~

Khi PATH quá dài, công cụ tạo process hoặc công cụ sửa biến có thể gặp giới hạn riêng. Nhưng PATH không dài nhất thiết làm mọi lệnh thất bại ngay; tác động phụ thuộc **cách tìm executable và giới hạn OS/runtime**.

Lưu ý khác:

- Thành phần rỗng trong PATH trên một số môi trường POSIX có thể được hiểu là **thư mục hiện tại**, tạo rủi ro chạy nhầm executable.
- Môi trường Windows có quy tắc tìm executable và phân tách PATH khác Unix; không dùng dấu `:` thay dấu `;`.
- Thêm đường dẫn chứa dấu phân tách riêng của nền tảng vào PATH cần cơ chế xử lý rõ ràng.
- Khi kiểm tra PATH, tránh “sửa” bằng cách chèn thêm chuỗi liên tục mà không loại bỏ bản ghi trùng.

## 13. Làm gì khi môi trường hoặc một biến quá lớn?

Dấu hiệu thường gặp là lệnh được nhập hợp lệ nhưng **process không khởi chạy**, hoặc công cụ triển khai báo giới hạn cấu hình. Cần quyết định dữ liệu có thật sự thuộc môi trường hay không.

| Dữ liệu | Cách truyền thường thích hợp | Lý do |
| --- | --- | --- |
| Cờ chế độ, endpoint, tên môi trường, mức log | Biến môi trường ngắn | Dễ cấu hình theo deployment |
| Một vài giá trị chuỗi đơn giản | Biến môi trường hoặc đối số, tùy tính nhạy cảm | Dễ đọc và kiểm tra |
| Danh sách vài nghìn mục hoặc JSON dài | File cấu hình rồi truyền **đường dẫn** | Tránh giới hạn môi trường, có parser/schema |
| Dữ liệu xử lý theo luồng, file lớn | stdin hoặc file | Không cần đưa toàn bộ dữ liệu vào lúc tạo process |
| Dữ liệu nhị phân có byte NUL | File/pipe/socket | Không thể lưu nguyên vẹn trong biến môi trường thông thường |
| Bí mật quan trọng cần xoay vòng | Secret manager, file/FD bảo vệ hoặc API chuyên dụng | Có thể kiểm soát quyền, vòng đời, audit tốt hơn |
| Cấu hình cần cập nhật khi process đang chạy | File được reload, API, database hoặc IPC | Môi trường không tự đồng bộ theo thời gian |

Ví dụ Bash: gửi dữ liệu qua stdin thay vì môi trường:

~~~bash
# Gửi nội dung file qua stdin để child đọc theo luồng.
python3 analyze.py < input.json
~~~

Ví dụ Python đọc JSON từ stdin:

~~~python
import json
import sys

payload = json.load(sys.stdin)
print("Number of keys:", len(payload))
~~~

Khi file lớn vượt RAM, `json.load` vẫn nạp toàn bộ JSON vào bộ nhớ; hãy dùng parser streaming hoặc định dạng từng bản ghi nếu dung lượng lớn. **Tránh giới hạn môi trường không đồng nghĩa tự giải quyết giới hạn bộ nhớ của ứng dụng.**

Một phương án khác là truyền **đường dẫn tới file cấu hình**:

~~~bash
export APP_CONFIG_FILE='/etc/myapp/config.json'
myapp
~~~

Khi đó ứng dụng tự mở file và cần xác thực đường dẫn, quyền đọc, schema và sự thay đổi nội dung. Không dùng đường dẫn file làm cách bỏ qua kiểm soát truy cập.

## 14. Truyền dữ liệu bằng stdout, file và đối số: chọn đúng kênh

Environment, đối số và luồng tiêu chuẩn đều có giới hạn/ưu nhược điểm khác nhau.

~~~text
Process cha
   |-- environment: cấu hình ban đầu ------------------+
   |-- argv: tham số một lần gọi ----------------------+--> Process con
   |-- stdin: dữ liệu luồng ---------------------------+
   <-- stdout: kết quả --------------------------------+
   <-- stderr: chẩn đoán -------------------------------+
   <-- exit status: thành công/thất bại ----------------+
~~~

Ví dụ Bash dùng stdout:

~~~bash
result=$(python3 generate_summary.py)
status=$?

if (( status != 0 )); then
    printf 'generate_summary.py failed, code=%s\n' "$status" >&2
    exit "$status"
fi

printf 'Generated %s bytes of text\n' "$(printf '%s' "$result" | wc -c)"
~~~

Đây chỉ là ví dụ: **command substitution lưu văn bản trong biến shell**, có thể tốn bộ nhớ và loại bỏ newline cuối; với output lớn, nên redirect trực tiếp ra file hoặc xử lý theo pipeline thay vì giữ trong biến.

~~~bash
# Hợp lý hơn cho output lớn:
python3 generate_summary.py > summary.json
~~~

Khi có yêu cầu bảo toàn dữ liệu, nên ghi vào file tạm rồi kiểm tra kết quả trước khi thay thế file đích; chuyển hướng `> summary.json` có thể ghi đè trước khi chương trình hoàn tất. Nếu cần bảo đảm tính nguyên tử, chọn cơ chế phù hợp với filesystem và ứng dụng.

**Mã thoát** cho biết thành công/thất bại, không phải cách truyền JSON dài. **stdout** dùng để truyền nội dung, **stderr** để truyền chẩn đoán, còn **environment** phù hợp cho cấu hình khởi tạo. Trong pipeline, kiểm tra trạng thái từng bước khi dữ liệu quan trọng; Bash hỗ trợ `pipefail` nhưng đây không phải tính năng POSIX `sh` phổ quát.

## 15. Những lỗi phổ biến và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Linux báo `Argument list too long` | Đối số hoặc environment quá lớn; một mục đơn lẻ quá dài | Kiểm tra `getconf ARG_MAX`, độ dài biến, số lượng argv và môi trường thực |
| Một biến chứa newline bị tách thành nhiều dòng log | Công cụ hiển thị theo dòng, không bảo toàn ranh giới biến | Dùng API/parser chính xác hoặc dấu phân tách NUL khi thích hợp |
| Bash có biến, chương trình con không nhận | Biến chưa `export` hoặc launcher lọc môi trường | Kiểm tra trong process con, không chỉ ở shell cha |
| Giá trị `true` bị ứng dụng hiểu sai | Ứng dụng có quy tắc parse riêng | Định nghĩa schema và kiểm tra tập giá trị chấp nhận |
| Windows tool cắt ngắn PATH sau khi sửa | Giới hạn/cơ chế của công cụ chỉnh biến | So sánh giá trị trước/sau, tránh dùng tool không phù hợp |
| Đếm ký tự thấy ngắn nhưng giới hạn byte bị vượt | Unicode có số byte/code unit khác nhau | Đo đúng encoding, tính cả tên và dấu phân cách |
| Tab A thấy cấu hình, tab B không | Hai process có môi trường ban đầu khác nhau | Kiểm tra launcher, terminal profile, thời điểm khởi chạy |
| `source .env` gây lệnh ngoài dự kiến | File được thực thi như shell script | Dùng parser dotenv đúng công cụ; không source file không tin cậy |
| Giá trị chứa NUL bị mất hoặc từ chối | Giới hạn biểu diễn môi trường | Dùng file, pipe hoặc giao thức nhị phân |
| Script log lộ secret | In toàn bộ môi trường khi debug | Chỉ in sự tồn tại/độ dài, lọc thông tin nhạy cảm |

### Quy trình điều tra một lỗi liên quan kích thước

1. Xác nhận **hệ điều hành, runtime, shell, launcher** và lỗi thật được trả về.
2. Xác định **một biến quá dài** hay **tổng môi trường + đối số** đang lớn.
3. Xác định số đo cần dùng: **byte UTF-8, byte của chuỗi `NAME=value`, UTF-16 code unit**, hoặc giới hạn do công cụ công bố.
4. Kiểm tra các lớp trung gian: shell, CI, container runtime, task runner, SSH, service manager và ứng dụng.
5. Loại bỏ dữ liệu dài không cần thiết khỏi môi trường; chuyển payload sang file/stdin/IPC phù hợp.
6. Thử khởi chạy process con thực tế trong môi trường đích và ghi lại **mã thoát, thông báo lỗi**, không ghi nội dung secret.
7. Kiểm tra ứng dụng parse đúng giá trị, Unicode, newline và trường hợp rỗng.

## 16. Bài tập tự luyện

### Bài tập A — Byte và độ dài Bash

Đặt `DEMO_TEXT='Tiếng Việt'` rồi so sánh `${#DEMO_TEXT}` với `printf '%s' "$DEMO_TEXT" | wc -c`. Giải thích vì sao hai số có thể khác nhau trên hệ dùng UTF-8.

**Kỳ vọng:** Bash có thể đếm ký tự theo locale, còn `wc -c` đếm byte.

### Bài tập B — Empty và unset

Dùng `unset APP_LABEL`, sau đó `export APP_LABEL=''`. Hãy thiết kế cách kiểm tra phân biệt hai trạng thái trong Bash và xác minh điều child thực sự nhận.

**Kỳ vọng:** dùng phép thử trạng thái đặt biến; không xem giá trị rỗng như đồng nghĩa không tồn tại.

### Bài tập C — Giá trị chứa nhiều dòng

Tạo biến `MULTILINE=$'line1\nline2'`. Nếu một công cụ in môi trường theo từng dòng, có thể suy ra ranh giới biến chỉ bằng cách tách newline không?

**Kỳ vọng:** không. Trên giao diện POSIX, dùng cách đọc từng mục môi trường theo byte NUL hoặc API phù hợp, và chú ý secret khi xuất môi trường.

### Bài tập D — Cấu hình quá dài

Ứng dụng phải nhận một JSON cỡ vài megabyte. Vì sao đưa JSON vào `APP_CONFIG` có thể gây lỗi trước khi ứng dụng chạy? Hãy đề xuất hai cách truyền thay thế và nêu điểm cần kiểm tra.

**Kỳ vọng:** giới hạn một mục/tổng môi trường/argv ở launcher; dùng file cấu hình hoặc stdin kèm parser, kiểm soát quyền và bộ nhớ.

### Bài tập E — PATH tích lũy

Một startup script nối cùng thư mục vào `PATH` mỗi lần được nạp. Vì sao kích thước PATH tăng theo thời gian? Đề xuất cách tránh trùng và kiểm chứng executable thực được chạy.

**Kỳ vọng:** chỉ thêm khi chưa có thành phần; dùng `command -v` trên Bash hoặc `Get-Command` trong PowerShell để kiểm tra.

### Bài tập F — Windows và UTF-16

Trong PowerShell, so sánh `$env:DEMO_TEXT.Length`, `Encoding.Unicode.GetByteCount` và `Encoding.UTF8.GetByteCount` với chuỗi có dấu tiếng Việt và emoji.

**Kỳ vọng:** UTF-16 code unit không đồng nhất với ký tự hiển thị và số byte có thể khác UTF-8. Không dùng số ký tự nhìn thấy để suy ra giới hạn byte.

### Bài tập G — Dữ liệu bí mật

Một nhóm debug lỗi khởi chạy bằng cách thêm `env` hoặc `Get-ChildItem Env:` vào log CI. Cách nào tốt hơn để xác định nguyên nhân mà không để lộ credential?

**Kỳ vọng:** kiểm tra có/không, độ dài không nhạy cảm, giới hạn tiến trình, mã lỗi và thông tin môi trường chung; tuyệt đối tránh in giá trị secret không cần thiết.

## 17. Ghi nhớ

1. **Biến môi trường là các cặp tên–chuỗi**, không có kiểu số, Boolean, JSON hay danh sách tự động.
2. **Tên biến và giá trị có giới hạn biểu diễn**: môi trường thông thường không lưu được byte NUL; newline có thể có trong giá trị nhưng gây khó cho định dạng theo dòng.
3. **Rỗng khác chưa đặt**; ngữ nghĩa khi gán/đọc rỗng còn phụ thuộc shell, API và phiên bản.
4. **Quoting tác động đến cú pháp shell**, còn giá trị đã được truyền trong environment vẫn là dữ liệu; tránh phân tích lại dữ liệu thành câu lệnh.
5. **Không có giới hạn kích thước dùng chung cho mọi OS**: phải xét từng biến, tổng `argv + env`, encoding, API, launcher và công cụ triển khai.
6. **Trên Linux**, `ARG_MAX` giúp nhận diện giới hạn khởi chạy nhưng không đơn giản là dung lượng tối đa của một biến; từng chuỗi và stack còn có thể bị giới hạn riêng.
7. **Trên Windows**, môi trường và dòng lệnh là hai phần khác nhau, sử dụng API/biểu diễn riêng; kiểm thử trên runtime thực thay vì lấy một con số cố định cho mọi công cụ.
8. **Dữ liệu dài, nhị phân hoặc cấu hình phức tạp** thường nên truyền bằng file, stdin hoặc IPC thay vì nhồi vào biến môi trường.
9. **PATH, SSH, CI, container và process con** có thể nhận môi trường khác shell nơi bạn đang thao tác; luôn kiểm tra tại nơi sử dụng.
10. **Bảo vệ secret và xử lý lỗi rõ ràng** khi đo, log hoặc chuyển dữ liệu.

Khi chọn cách cấu hình cho script Bash hay PowerShell, hãy giữ biến môi trường **nhỏ, có tên và giá trị được quy định rõ, dễ xác thực**, và truyền payload lớn bằng kênh phù hợp. Hiểu ranh giới biểu diễn và kích thước giúp tránh lỗi khó chẩn đoán lúc tạo tiến trình, đồng thời giữ công việc tự động hóa an toàn và dễ kiểm tra.
