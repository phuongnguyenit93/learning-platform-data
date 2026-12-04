# Giới hạn độ dài lệnh và tập đối số

## 1. Mục tiêu bài học

Khi làm việc với shell, một lệnh ngắn như `grep 'ERROR' *.log` có thể chạy bình thường trong thư mục nhỏ nhưng thất bại khi thư mục chứa hàng chục nghìn tệp. Nguyên nhân thường không nằm ở `grep` mà ở **số lượng và kích thước đối số** mà shell cố truyền cho một tiến trình mới.

Sau bài này, bạn có thể:

- Phân biệt **dòng lệnh được gõ**, **tập đối số** (`argv`) và **biến môi trường** (`envp`).
- Giải thích vì sao xuất hiện `Argument list too long`, `E2BIG` hoặc lỗi độ dài dòng lệnh trên Windows.
- Hiểu phạm vi áp dụng của `ARG_MAX` trên Unix/Linux, giới hạn của `cmd.exe` và `CreateProcessW` trên Windows.
- Phân biệt lỗi do **quá nhiều đối số** với lỗi do **một đối số quá dài**, dấu nháy, shell expansion hoặc PATH.
- Dùng `find -exec ... {} +`, `xargs -0`, pipeline, đọc danh sách từ tệp và xử lý tuần tự để tránh truyền một tập đối số khổng lồ.
- Kiểm tra mã thoát và thiết kế script Bash, PowerShell, CMD hoạt động ổn định khi dữ liệu tăng.

**Phạm vi:** Chủ đề thuộc phần *Thực thi lệnh* của `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Các ví dụ tập trung vào shell, quoting, biến môi trường, luồng vào/ra, pipeline và tự động hóa; không giả định Bash và PowerShell có cùng cú pháp hay cùng giới hạn.

## 2. Từ lệnh trên terminal đến `argv` của tiến trình

Giả sử bạn nhập:

```sh
grep -n 'ERROR' app.log service.log
```

Với một chương trình Unix thông thường, dữ liệu đầu vào cho tiến trình có dạng khái niệm:

| Thành phần | Giá trị minh họa | Vai trò |
|---|---|---|
| `argv[0]` | `grep` | Tên chương trình theo quy ước của lời gọi |
| `argv[1]` | `-n` | Tùy chọn |
| `argv[2]` | `ERROR` | Mẫu cần tìm; dấu nháy shell đã được bỏ khi phân tích |
| `argv[3]` | `app.log` | Đối số tên tệp thứ nhất |
| `argv[4]` | `service.log` | Đối số tên tệp thứ hai |
| `envp` | `PATH=...`, `LANG=...`, ... | Các biến môi trường được truyền sang tiến trình |

Trong Unix, shell phân tích cú pháp, khai triển wildcard và biến, tạo danh sách các đối số rồi yêu cầu hệ điều hành thực thi chương trình, thường qua họ lời gọi `execve()`. **Dấu nháy là hướng dẫn cho shell**, thường không trở thành một phần của đối số nếu dùng để nhóm các ký tự.

```mermaid
flowchart TD
    A["Người dùng / script nhập lệnh"] --> B["Shell phân tích cú pháp"]
    B --> C["Khai triển biến, wildcard, quoting"]
    C --> D["Tạo đối số và môi trường cho tiến trình"]
    D --> E{"Giới hạn hệ thống / shell?"}
    E -->|"Đủ chỗ"| F["Khởi tạo chương trình mới"]
    E -->|"Quá lớn"| G["Lỗi kích thước hoặc không chạy được"]
    F --> H["Chương trình đọc argv, stdin và env"]
```

Độ dài **câu lệnh bạn nhìn thấy** không nhất thiết bằng độ dài dữ liệu thực sự được truyền:

```sh
# Câu lệnh gõ rất ngắn
grep -l 'ERROR' ./*.log
```

Nếu có 20.000 tệp `.log`, shell có thể mở rộng `./*.log` thành 20.000 đối số. Trước khi `grep` đọc được bất kỳ tệp nào, lời gọi tạo tiến trình đã có thể vượt giới hạn.

Ngược lại, lệnh truyền **dữ liệu qua stdin** có thể xử lý một dòng dữ liệu rất lớn mà không cần nhét toàn bộ dữ liệu đó vào `argv`, bởi giới hạn kích thước `argv` không phải giới hạn tổng dữ liệu một tiến trình có thể đọc.

## 3. Các loại giới hạn cần phân biệt

| Loại giới hạn | Phạm vi | Tình huống phát sinh |
|---|---|---|
| **Kích thước tổng đối số và môi trường** | Các chuỗi `argv` + `envp` và chi phí quản lý liên quan khi tạo tiến trình | Hàng nghìn tên tệp được truyền cho một chương trình |
| **Kích thước một đối số / một biến môi trường** | Một chuỗi đơn lẻ | Truyền cả tài liệu hoặc chuỗi JSON khổng lồ dưới dạng một đối số |
| **Giới hạn trình thông dịch lệnh** | Dòng lệnh, khối lệnh, mở rộng biến, cấu trúc riêng của shell | Lệnh chạy qua CMD gặp trần thấp hơn API Windows |
| **Giới hạn của chương trình đích** | Cách chương trình tự phân tích, giới hạn option, bộ nhớ hoặc đường dẫn | Chương trình chỉ nhận tối đa N tên tệp theo thiết kế |
| **Chi phí hiệu năng** | CPU, bộ nhớ và thời gian tạo tiến trình | Gọi một công cụ 100.000 lần, dù không chạm giới hạn `ARG_MAX` |

Hai câu hỏi quan trọng: **(1) có quá nhiều đối số hay một đối số quá dài? (2) lỗi xảy ra trước hay sau khi chương trình đích bắt đầu chạy?** Cách xử lý tùy thuộc câu trả lời.

## 4. Unix/Linux: `ARG_MAX` và lỗi `E2BIG`

### 4.1. `ARG_MAX` biểu thị điều gì?

POSIX cung cấp khái niệm `ARG_MAX` để thể hiện giới hạn của dữ liệu đối số và môi trường truyền tới chương trình mới. Trên các hệ Unix, có thể hỏi giá trị được công bố bằng:

```sh
getconf ARG_MAX
```

Kết quả là một con số do **hệ điều hành và cấu hình đang chạy** quyết định; không nên ghi cứng một con số cho tất cả máy. Trên Linux hiện đại, giới hạn tổng thường phụ thuộc cả vào giới hạn stack mềm (`RLIMIT_STACK`), kiến trúc và cấu hình kernel.

Khi xây dựng lời gọi `execve()`, Linux phải tính cả chuỗi đối số, chuỗi môi trường, các byte kết thúc chuỗi và chi phí như con trỏ quản lý danh sách. Vì vậy **giá trị `getconf ARG_MAX` không phải số byte dữ liệu đối số có thể sử dụng trọn vẹn**. Một lời gọi gần sát con số đó có thể vẫn thất bại.

Ví dụ 10.000 tên tệp, mỗi tên dài trung bình 180 byte, đã chiếm khoảng **1.800.000 byte** chỉ riêng phần nội dung tên. Phần còn lại còn chứa các byte kết thúc, con trỏ, tên chương trình, tùy chọn và biến môi trường. Có máy vẫn gọi được; có máy sẽ vượt giới hạn.

### 4.2. Linux còn giới hạn *một chuỗi*

Trên phần lớn kiến trúc Linux thông dụng, kernel đặt giới hạn mỗi chuỗi đối số hoặc môi trường là **32 trang bộ nhớ** (`MAX_ARG_STRLEN`). Nếu trang có kích thước 4 KiB, giới hạn tương đương **128 KiB cho cả chuỗi, tính cả byte NUL kết thúc**. Đây là ví dụ theo cấu hình, không phải quy tắc cho mọi Unix hay mọi kích thước trang.

Điều này tạo ra hai kiểu lỗi khác nhau:

1. **Rất nhiều đối số nhỏ:** tổng `argv`/`envp` vượt mức cho phép.
2. **Một đối số rất lớn:** riêng một chuỗi đã vượt giới hạn mỗi chuỗi, dù tổng số đối số rất ít.

Việc chia một danh sách tệp thành nhóm giải quyết kiểu thứ nhất; nếu **chỉ một chuỗi** đã quá dài, cần chuyển nội dung qua stdin, tệp đầu vào, hoặc giao diện khác mà chương trình hỗ trợ.

### 4.3. `E2BIG` có nghĩa gì?

Trên Linux, `execve()` có thể thất bại với mã lỗi hệ thống `E2BIG` khi tổng đối số và môi trường quá lớn, một chuỗi quá dài hoặc đường dẫn chương trình vượt một giới hạn liên quan. Shell thường hiển thị thông báo tương tự:

```text
bash: /usr/bin/grep: Argument list too long
```

Lúc đó **chương trình đích chưa thực thi thành công**; sửa logic bên trong chương trình thường không giải quyết nguyên nhân trực tiếp. Đây cũng không phải lỗi Bash riêng: shell khác hoặc tiến trình cha khác có thể vướng cùng giới hạn kernel.

Mã thoát shell khi việc gọi chương trình thất bại có thể phụ thuộc shell và ngữ cảnh; đừng phụ thuộc vào một mã cụ thể cho tất cả nền tảng. Đọc thông báo lỗi và kiểm tra trạng thái ngay sau lời gọi.

## 5. Windows: giới hạn của `cmd.exe` và `CreateProcessW`

Windows có cách truyền đối số khác Unix. API `CreateProcessW` nhận **một chuỗi dòng lệnh**, không nhận trực tiếp vector `argv` theo cơ chế `execve()` của Unix; chương trình hoặc runtime của chương trình con thường phân tích chuỗi đó thành các tham số.

| Thành phần | Giới hạn được tài liệu hóa | Điều cần nhớ |
|---|---|---|
| **Win32 `CreateProcessW`** | Tối đa **32.767 đơn vị ký tự UTF-16**, gồm ký tự NUL kết thúc | Tính trên chuỗi dòng lệnh truyền vào API; tên chương trình, dấu nháy và tham số có thể chiếm dung lượng |
| **Command Prompt `cmd.exe`** | Tối đa **8.191 ký tự** theo giới hạn được Microsoft mô tả | Áp dụng cho dòng lệnh, xử lý batch và khai triển biến; có thể là mức trần nhỏ hơn API |
| **PowerShell** | Không nên xem giới hạn CMD là giới hạn mặc định cho mọi lệnh PowerShell | Cmdlet nhận đối tượng; khi gọi `.exe` bên ngoài, vẫn chịu giới hạn từ API và cơ chế truyền đối số |
| **Ứng dụng con** | Có thể đặt giới hạn riêng | Trình phân tích argv, option, PATH và cách quoting có thể tạo thêm ràng buộc |

Ví dụ trong CMD, một lệnh có hàng nghìn đối số được khai triển có thể vướng mức **8.191 ký tự** trước khi tiến trình con thực sự khởi tạo. Khi thay CMD bằng PowerShell, mức giới hạn cụ thể có thể thay đổi, nhưng **PowerShell không làm cho một lời gọi tiến trình native có đối số dài vô hạn**.

Trên Windows, cần nhớ ba điểm:

- `CreateProcessW` đếm độ dài **chuỗi UTF-16**, trong khi nhiều giới hạn của Unix/Linux nói về **byte**. Một ký tự Unicode không nhất thiết chiếm đúng một byte hay một đơn vị UTF-16.
- Quoting để giữ khoảng trắng vẫn cần thiết, nhưng cách runtime của chương trình Windows diễn giải dấu nháy và dấu gạch chéo ngược có thể khác nhau. Các phiên bản PowerShell cũng có khác biệt trong cơ chế truyền tham số cho chương trình native.
- Một lệnh được PowerShell xây dựng để gọi `cmd.exe /c ...` sẽ đi qua **cả** lớp PowerShell/API và lớp phân tích CMD. Mức thấp hơn có thể quyết định kết quả.

## 6. Vì sao quoting và biến môi trường ảnh hưởng đến giới hạn?

### 6.1. Dấu nháy bảo vệ một đối số, không làm tăng giới hạn

```bash
# Đúng: đường dẫn chứa khoảng trắng là một đối số
grep 'ERROR' "./logs/bao cao.log"

# Sai về ý nghĩa: đường dẫn có thể bị chia thành nhiều đối số
grep 'ERROR' ./logs/bao cao.log
```

Đặt dấu nháy **giữ nguyên ranh giới đối số**, nhưng độ dài tên tệp vẫn được tính khi gọi tiến trình. Với danh sách lớn trong Bash:

```bash
files=(./logs/*.log)
grep -l 'ERROR' "${files[@]}"
```

Mảng `files` giúp giữ đúng từng tên tệp, kể cả dấu cách, **nhưng không loại bỏ giới hạn của lời gọi `grep`**. Shell có thể giữ một mảng lớn trong bộ nhớ và chỉ thất bại lúc chuyển mảng thành đối số cho chương trình ngoài.

### 6.2. Biến môi trường cũng chiếm phần dung lượng

```sh
# Tạo biến shell (chưa chắc được truyền cho chương trình con)
APP_MODE=dev

# Đánh dấu biến để tiến trình con kế thừa
export APP_MODE
```

Trong Unix, **biến shell không export** thường không nằm trong `envp`; biến đã export thường được truyền xuống khi tạo tiến trình. Môi trường chứa hàng chục biến lớn, hoặc một giá trị lớn như `PATH`, có thể khiến lệnh có ít đối số vẫn bị giới hạn. Trên Windows, CMD cũng có các giới hạn liên quan đến độ dài biến môi trường và việc khai triển biến.

Đừng dùng biến môi trường để vận chuyển nội dung tài liệu hoặc danh sách hàng chục nghìn đường dẫn nếu công cụ có thể đọc dữ liệu từ tệp hay stdin.

### 6.3. Thay thế lệnh không phải cách an toàn để tạo danh sách tên tệp

```bash
# Dễ sai với tên tệp có khoảng trắng hoặc ký tự xuống dòng
grep 'ERROR' $(find ./logs -name '*.log')
```

`$(find ...)` khiến shell thu đầu ra rồi thực hiện các bước tách từ/mở rộng khác theo ngữ cảnh. Tên tệp chứa khoảng trắng hoặc ký tự xuống dòng có thể bị chia sai; toàn bộ danh sách vẫn có nguy cơ vượt giới hạn `argv`. Không dùng `eval` để ghép lại câu lệnh từ tên tệp: cách đó còn tạo rủi ro diễn giải ký tự đặc biệt thành cú pháp.

## 7. Chẩn đoán trước khi sửa

Trên Unix/Linux:

```sh
# Mức ARG_MAX được hệ thống công bố
getconf ARG_MAX

# Một yếu tố ảnh hưởng giới hạn trên nhiều máy Linux
ulimit -s

# Ước lượng số byte của một giá trị chuỗi (không truyền giá trị cho wc)
printf '%s' "$PATH" | wc -c

# Ước lượng dung lượng môi trường được in ra, không phải phép đo chính xác envp
env | wc -c
```

`env | wc -c` chỉ ước lượng vì `env` in từng cặp tên/giá trị theo dòng; ký tự xuống dòng bên trong giá trị, byte kết thúc NUL và phần con trỏ không được tính đúng như ở lời gọi `execve()`. Trên GNU findutils có thêm công cụ chẩn đoán:

```sh
xargs --show-limits
```

Đây là cách xem xấp xỉ bộ đệm mà `xargs` dự kiến sử dụng trên hệ thống hiện tại; không chứng minh một lệnh bất kỳ sẽ chạy thành công.

Trong PowerShell trên Windows:

```powershell
# Số đơn vị ký tự UTF-16 trong giá trị PATH, không phải toàn dòng lệnh
$env:PATH.Length

# Kiểm tra phiên bản và tìm chương trình
$PSVersionTable.PSVersion
Get-Command git

# Độ dài chuỗi bạn tự xây dựng, trước khi PowerShell/runtime quoting
$candidate = 'tool.exe "a file.txt"'
$candidate.Length
```

`.Length` của chuỗi .NET đo đơn vị UTF-16, hữu ích để ước lượng nhưng chưa bao gồm mọi thay đổi khi PowerShell dựng dòng lệnh native. Trên CMD, chú ý độ dài sau khi thay `%VAR%`, `%*` hoặc các biến trong batch.

| Dấu hiệu | Khả năng thường gặp | Điều nên kiểm tra |
|---|---|---|
| `Argument list too long`, `E2BIG` | Tổng `argv/envp` hoặc một đối số quá dài trên Unix/Linux | Globbing, mảng, biến export, `ARG_MAX` |
| CMD không xử lý được dòng rất dài | Mức trần CMD hoặc khai triển biến | Chuỗi thực tế sau expansion, `cmd /c`, batch |
| Lỗi độ dài khi PowerShell gọi `.exe` | Giới hạn API Windows hoặc chương trình con | Số đối số, quoting, runtime, chuỗi cuối |
| Lệnh với một tên tệp đã lỗi | Một đối số, tên tệp/đường dẫn hoặc giới hạn chương trình | Chiều dài của **một** chuỗi; giải pháp theo lô chưa chắc giúp |
| Đổi sang pipeline vẫn thất bại | Pipeline chỉ truyền tên tệp qua text rồi gom thành một argv khổng lồ ở bước sau | Kiểm tra xargs/batch và cách chương trình tiêu thụ stdin |

## 8. Cách ưu tiên trên Unix: `find -exec ... {} +`

Giả sử bạn cần tìm những tệp `.log` chứa `ERROR`. Cách có thể vướng giới hạn:

```sh
# Shell mở rộng wildcard thành số lượng đối số lớn
grep -l 'ERROR' ./logs/*.log
```

Cách dùng `find` để tạo nhóm đối số phù hợp:

```sh
find ./logs -type f -name '*.log' -exec grep -l 'ERROR' {} +
```

**Cách hoạt động:**

1. `find` duyệt cây thư mục mà không yêu cầu shell liệt kê mọi tên tệp thành `argv`.
2. `-type f` chọn tệp thường; `-name '*.log'` lọc tên tệp, giữ wildcard trong dấu nháy để `find` tự xử lý.
3. `-exec grep -l 'ERROR' {} +` gom nhiều đường dẫn thành các nhóm phù hợp giới hạn thực thi, gọi `grep` một hoặc nhiều lần.
4. `{}` được thay bằng nhóm đường dẫn; `+` biểu thị chế độ gom nhóm. Việc truyền đường dẫn qua các đối số thực sự giữ được dấu cách và ký tự xuống dòng bên trong tên tệp.

Biến thể chạy **một lần cho từng tệp**:

```sh
find ./logs -type f -name '*.log' -exec grep -l 'ERROR' {} \;
```

Với `\;`, mỗi tệp tạo một lời gọi chương trình mới; cách này đơn giản nhưng có thể rất chậm khi có nhiều tệp. Với `+`, `find` giảm số lần tạo tiến trình và xử lý giới hạn tổng đối số hiệu quả hơn. Cả hai đều tránh việc shell mở rộng `*.log` thành một tập argv khổng lồ ở lệnh ban đầu.

**Chú ý mã thoát:** `grep` trả mã 1 khi không có kết quả khớp, đây có thể là tình huống bình thường. Khi dùng trong script với `set -e`, cần quyết định rõ “không thấy ERROR” là thành công hay thất bại. Nếu đầu ra tên tệp dùng tiếp cho chương trình khác, tên tệp chứa ký tự xuống dòng không thể phân biệt bằng cách tách theo từng dòng; hãy dùng định dạng phân cách NUL.

## 9. Dùng `find -print0 | xargs -0` khi cần điều khiển kích thước lô

Trên các hệ có GNU find/xargs, ví dụ lấy kích thước từng tệp log qua nhiều nhóm:

```sh
find ./logs -type f -name '*.log' -print0 |
    xargs -0 -r -n 100 wc -c --
```

Ý nghĩa:

| Phần | Ý nghĩa |
|---|---|
| `-print0` | In mỗi đường dẫn và kết thúc bằng byte NUL, thay vì xuống dòng |
| `xargs -0` | Đọc các mục phân cách bằng NUL; giữ đúng khoảng trắng, dấu nháy, backslash và xuống dòng trong tên tệp |
| `-r` | **GNU xargs:** không chạy chương trình nếu danh sách đầu vào rỗng; tùy chọn này không có trên mọi bản xargs |
| `-n 100` | Cho tối đa 100 tên tệp trong mỗi lần gọi, ngoài các tham số cố định |
| `wc -c --` | Đếm byte theo từng tệp; `--` ngăn tên tệp bị hiểu thành option trên các công cụ hỗ trợ |

`xargs` vẫn có thể chia lô nhỏ hơn 100 mục để đáp ứng giới hạn kích thước thực thi. **`-n` chỉ giới hạn số mục, không trực tiếp giới hạn tổng byte**; trên GNU xargs, `-s SIZE` điều chỉnh giới hạn kích thước chuỗi lệnh mà xargs xây dựng. Trên GNU xargs, `-P N` cho phép nhiều lô chạy song song; hãy cân nhắc tài nguyên, tác động đồng thời và thứ tự đầu ra trước khi dùng.

Sử dụng `-print0` và `-0` cùng nhau quan trọng vì tên tệp Unix có thể chứa khoảng trắng, dấu nháy và ký tự xuống dòng, nhưng **không thể chứa byte NUL**. Không dùng cách tách theo khoảng trắng như `ls | xargs` hoặc `for f in $(find ...)` để xử lý tên tệp không tin cậy.

Khi cần tính di động và không muốn phụ thuộc vào các cờ riêng của GNU xargs, `find ... -exec command {} +` là lựa chọn tốt. Các phiên bản xargs, find và tiện ích ngoài có thể khác về hỗ trợ `-r`, `--` hoặc kiểm soát kích thước.

**Mã thoát của xargs cần đọc riêng.** Với GNU xargs, nếu một chương trình con trả trạng thái 1 đến 125 thì xargs thường trả **123**. Vì `grep` trả 1 khi không khớp, ghép `xargs grep` có thể sinh mã 123 dù không có lỗi đọc tệp. Phải phân biệt ý nghĩa của mã thoát từ **chương trình con** với mã thoát tổng hợp của **xargs**.

## 10. Dữ liệu qua stdin và tệp danh sách: vượt giới hạn argv theo thiết kế

Giới hạn lời gọi tiến trình áp dụng cho dữ liệu **được truyền bằng đối số**, không áp dụng tương tự cho tổng lượng dữ liệu đọc dần từ stdin hoặc từ một tệp. Nếu chương trình có tùy chọn đọc danh sách tên tệp, ưu tiên dùng nó:

```sh
# Ví dụ cụ thể với GNU tar: danh sách đường dẫn phân cách NUL
find ./logs -type f -name '*.log' -print0 > logs.list0
tar --create --file=logs.tar --null --files-from=logs.list0
```

`tar` nhận **một tên tệp danh sách ngắn**, tự đọc lần lượt các mục bên trong; tránh việc shell truyền từng tên log qua argv. Các tùy chọn `--null` và `--files-from` trong ví dụ thuộc GNU tar; công cụ khác có thể dùng tùy chọn khác hoặc không hỗ trợ danh sách NUL.

Khi mục tiêu chỉ là lọc **nội dung** mà không cần tách theo tên tệp ở từng lần gọi, có thể dùng pipeline:

```sh
find ./logs -type f -name '*.log' -exec cat {} + |
    grep 'ERROR'
```

Lệnh này đưa nội dung nhiều tệp vào **stdin** của `grep`, không truyền tên mọi tệp cho grep. Đổi lại, nó **mất thông tin tệp nguồn**; nội dung từ các tệp liền nhau có thể không phân biệt được ở đầu ra. Nếu cần báo cáo chính xác tệp nào chứa lỗi, `find -exec grep -l ... {} +` phù hợp hơn.

Với công cụ hỗ trợ chế độ quét thư mục, cũng có thể tránh danh sách tên tệp ngay từ đầu. Ví dụ **GNU grep**:

```sh
grep -R --include='*.log' 'ERROR' ./logs
```

Lúc này, chỉ thư mục gốc và các tùy chọn được truyền dưới dạng argv; chương trình tự duyệt cây tệp. Đây là cú pháp của GNU grep; không mặc định mọi bản grep đều hỗ trợ `--include`.

## 11. Bash: xử lý từng đường dẫn mà không phá quoting

Nếu mỗi tệp đòi hỏi nhiều bước riêng, dùng vòng lặp Bash với phân cách NUL:

```bash
#!/usr/bin/env bash

while IFS= read -r -d '' file; do
    if grep -q 'ERROR' "$file"; then
        printf 'Tìm thấy ERROR: %s\n' "$file"
    fi
done < <(find ./logs -type f -name '*.log' -print0)
```

Giải thích:

- `find -print0` tạo danh sách tên tệp có byte NUL phân tách.
- `IFS= read -r -d '' file` là cú pháp **Bash** đọc một tên tệp cho đến NUL, giữ dấu cách và backslash.
- `"$file"` luôn truyền chính xác một tên tệp cho `grep`.
- `< <(...)` là **process substitution** của Bash; không phải cú pháp POSIX sh.

Ưu điểm là không tạo một lời gọi `grep` với hàng nghìn tên tệp. Nhược điểm là có thể tạo nhiều tiến trình, nên chậm hơn phương pháp gom lô. Nếu cần phân biệt “không có kết quả” với lỗi truy cập, kiểm tra riêng mã 1 và mã lớn hơn 1 của `grep` theo tài liệu công cụ.

## 12. PowerShell và CMD: tránh danh sách tham số dài trên Windows

### 12.1. Pipeline đối tượng trong PowerShell

Thay vì gọi một chương trình với hàng nghìn tên tệp như:

```powershell
# Cách này vẫn có thể tạo một lời gọi native rất dài
$files = @(Get-ChildItem -LiteralPath './logs' -Filter '*.log' -File)
& './analyzer.exe' @($files.FullName)
```

hãy để cmdlet PowerShell xử lý từng đối tượng đi qua pipeline:

```powershell
# Liệt kê tệp log chứa ERROR mà không gom mọi tên thành một argv
Get-ChildItem -LiteralPath './logs' -Filter '*.log' -File -Recurse |
    ForEach-Object {
        if (Select-String -LiteralPath $_.FullName -Pattern 'ERROR' -Quiet) {
            $_.FullName
        }
    }
```

`Get-ChildItem` xuất các đối tượng `FileInfo`; `ForEach-Object` nhận từng đối tượng và `Select-String` đọc tệp theo đường dẫn. Cách này không bắt `CreateProcessW` nhận toàn bộ tên tệp cùng lúc.

Nếu bắt buộc phải gọi một chương trình `.exe` bên ngoài, có thể truyền từng tên tệp vào các lời gọi ngắn:

```powershell
# Minh họa: chỉ dùng khi analyzer.exe thực sự có mặt và nhận 1 đường dẫn
Get-ChildItem -LiteralPath './logs' -Filter '*.log' -File |
    ForEach-Object {
        & './analyzer.exe' $_.FullName
        if ($LASTEXITCODE -ne 0) {
            throw "analyzer.exe thất bại với: $($_.FullName)"
        }
    }
```

Ở ví dụ giả định này, `$LASTEXITCODE` phải được kiểm tra **ngay sau** chương trình native. Đối với số lượng tệp rất lớn, việc khởi tạo một tiến trình cho mỗi tệp có thể tốn thời gian; nếu ứng dụng hỗ trợ đọc stdin/tệp danh sách hoặc giao diện chia lô, ưu tiên cơ chế đó.

### 12.2. CMD batch

Trong tệp `.cmd` trên Windows:

```bat
@echo off
rem Tim cac tep log co chua ERROR, tung tep mot
for /r ".\logs" %%F in (*.log) do (
    findstr /m /c:"ERROR" "%%~fF"
)
```

`for /r` duyệt các tệp phù hợp; `%%F` là biến vòng lặp **trong tệp batch** (khi gõ trực tiếp ở CMD dùng `%F`). `%%~fF` lấy đường dẫn đầy đủ; dấu nháy giữ khoảng trắng. `findstr /m` in tên tệp nếu có dòng khớp. Mỗi lần xử lý ít tham số nên hạn chế vượt mức 8.191 ký tự của một dòng gọi, nhưng một đường dẫn quá dài vẫn cần xử lý riêng.

Một số tên tệp hoặc ký tự đặc biệt có thể bị CMD/batch phân tích khác PowerShell; không đưa tên tệp do người dùng cung cấp vào lệnh `call` hoặc ghép chuỗi lệnh tùy ý. Với quy trình Windows mới, PowerShell thường dễ kiểm soát đối tượng, lỗi và quoting hơn CMD.

## 13. Chọn giải pháp theo nguyên nhân

| Trường hợp | Giải pháp ưu tiên | Điều cần tránh |
|---|---|---|
| Quá nhiều tên tệp Unix | `find -exec ... {} +` | `tool *.log` khi số tệp tăng không kiểm soát |
| Cần kiểm soát số mục/lô trên GNU/Linux | `find -print0 | xargs -0 -n N` | `ls | xargs` hoặc tách tên tệp theo dòng |
| Công cụ hỗ trợ đọc danh sách từ tệp | Tệp đầu vào phân cách đúng chuẩn công cụ | Nhét toàn bộ nội dung vào biến môi trường |
| Công cụ hỗ trợ stdin hay chế độ duyệt thư mục | Truyền dữ liệu dưới dạng luồng hoặc chỉ đưa thư mục gốc | Gom toàn bộ dữ liệu thành một đối số |
| Một đối số riêng lẻ quá dài | Tệp/luồng đầu vào, rút ngắn dữ liệu, đổi API | Chỉ giảm số đối số mỗi lô |
| PowerShell xử lý tệp/JSON/CSV | Cmdlet và pipeline đối tượng | Truyền danh sách đối tượng đã stringify thành một chuỗi cho `.exe` |
| CMD batch với nhiều tệp | `for` duyệt từng tệp hoặc chuyển xử lý sang PowerShell | Dồn tất cả tên vào một biến `%FILES%` |
| Quy trình cần tốc độ cao | Gom nhóm đủ lớn nhưng còn dư địa giới hạn | Tạo một tiến trình trên mỗi tệp nếu công cụ có batch |

**Giới hạn không phải một con số phổ quát để tăng tùy ý.** Trên Linux, thay đổi giới hạn stack có thể ảnh hưởng kích thước đối số được phép trên một số kiến trúc, nhưng dễ phát sinh tác động ngoài ý muốn và không giải quyết giới hạn một chuỗi; đừng dùng điều chỉnh hệ thống làm giải pháp mặc định. Thay đổi kiến trúc dữ liệu đầu vào đáng tin cậy hơn khi quy mô tiếp tục tăng.

## 14. Thực hành: tạo dữ liệu nhỏ rồi kiểm tra hai chiến lược

### Bài A — Unix/Linux, Bash hoặc POSIX sh

Tạo hai tệp có dấu cách trong tên để thấy quoting và cách gom đối số:

```sh
mkdir -p ./demo-argv
printf 'OK\n' > './demo-argv/one log.txt'
printf 'ERROR\n' > './demo-argv/two log.txt'

# find tự chuyển từng đường dẫn vào grep, có gom lô
find ./demo-argv -type f -name '*.txt' -exec grep -l 'ERROR' {} +

# GNU findutils: bảo toàn tên tệp và giới hạn một đối số tệp mỗi lần gọi
find ./demo-argv -type f -name '*.txt' -print0 |
    xargs -0 -r -n 1 wc -c --
```

Kết quả mong đợi: lệnh đầu cho biết `./demo-argv/two log.txt` là tệp chứa `ERROR`. Lệnh thứ hai in kích thước của từng tệp, kể cả tên có dấu cách. Khi thay `-n 1` bằng `-n 2`, số lần gọi `wc` có thể giảm. Không cần tạo hàng chục nghìn tệp hoặc cố tình làm hệ thống lỗi để hiểu cơ chế.

### Bài B — Windows PowerShell

```powershell
New-Item -ItemType Directory -Force -Path './demo-argv' | Out-Null
Set-Content -LiteralPath './demo-argv/one log.txt' -Value 'OK'
Set-Content -LiteralPath './demo-argv/two log.txt' -Value 'ERROR'

Get-ChildItem -LiteralPath './demo-argv' -File |
    ForEach-Object {
        if (Select-String -LiteralPath $_.FullName -Pattern 'ERROR' -Quiet) {
            $_.Name
        }
    }
```

Kết quả mong đợi: `two log.txt`. Các đối tượng tệp được xử lý lần lượt, không xây dựng một chuỗi gọi chương trình native chứa tất cả tên tệp.

### Bài C — Tự kiểm tra kiến thức

1. Vì sao `grep *.log` có thể lỗi dù lệnh nhìn rất ngắn? **Vì shell mở rộng wildcard thành nhiều đối số trước khi gọi chương trình.**
2. Vì sao `grep "${files[@]}"` trong Bash vẫn có thể gặp `E2BIG`? **Vì mảng giúp bảo toàn ranh giới đối số nhưng không làm tăng mức cho phép của kernel.**
3. Khi nào `-n 10` không giải quyết được lỗi? **Khi một đối số tự nó đã quá dài, hoặc môi trường quá lớn.**
4. Vì sao không nên dùng `find ... | xargs ...` theo cách mặc định để đọc tên tệp? **Vì xargs có thể phân tách theo khoảng trắng và dấu nháy; cần định dạng phân cách NUL.**
5. Vì sao chuyển từ CMD sang PowerShell có thể giúp nhưng chưa bảo đảm giải quyết mọi lỗi độ dài? **Vì CMD có giới hạn riêng, còn chương trình native được gọi từ PowerShell vẫn chịu giới hạn API và chương trình đích.**

## 15. Ghi nhớ khi thiết kế script

Trước khi truyền một danh sách tệp hoặc chuỗi dữ liệu lớn cho chương trình ngoài, hãy kiểm tra **shell đang sử dụng**, **đầu vào đang nằm trong argv/env hay stdin**, **đơn vị giới hạn là byte hay đơn vị UTF-16**, **quy tắc quoting** và **cách kiểm tra mã thoát**. Với danh sách động, thường nên để công cụ tự duyệt thư mục, dùng `find -exec ... {} +`, chia lô có phân cách NUL hoặc cung cấp tệp dữ liệu cho chương trình. Một script hoạt động với 10 tệp nên tiếp tục đáng tin cậy khi tăng lên 100.000 tệp.

### Tài liệu kỹ thuật để tra cứu thêm

- [Linux `execve(2)`: đối số, môi trường và `E2BIG`](https://man7.org/linux/man-pages/man2/execve.2.html).
- [Microsoft: Giới hạn chuỗi dòng lệnh trong `cmd.exe`](https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/command-line-string-limitation).
- [Microsoft: `CreateProcessW`](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw).
- [GNU Findutils: Tên tệp có ký tự đặc biệt, `-print0` và `xargs -0`](https://www.gnu.org/software/findutils/manual/html_node/find_html/Deleting-Files.html).
