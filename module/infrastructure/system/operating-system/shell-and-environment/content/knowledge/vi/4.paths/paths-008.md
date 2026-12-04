# Phân biệt hoa thường theo hệ thống tệp và nền tảng

Vì sao một project chạy tốt trên Windows nhưng khi đưa lên Linux lại báo `No such file or directory`? Một nguyên nhân phổ biến là **đường dẫn khác chữ hoa và chữ thường**: code gọi `Config.json` nhưng tệp thật mang tên `config.json`. Trên một số hệ thống tệp, hai tên có thể trỏ đến cùng một tệp; trên hệ thống khác, chúng là **hai tên khác nhau**.

Trong chương **Đường dẫn** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn xác định cách hệ thống tệp xử lý chữ hoa/chữ thường, phân biệt đặc điểm của Linux, Windows, macOS, WSL và các ổ đĩa gắn ngoài, đồng thời áp dụng vào shell, script, `PATH` và Git. Nắm được quy tắc này sẽ giúp tự động hóa đáng tin cậy và dễ chẩn đoán lỗi khi chuyển môi trường.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích chính xác **case-sensitive**, **case-insensitive** và **case-preserving** khi áp dụng cho tên tệp/thư mục.
- Nhận biết mặc định thường gặp của ext4, NTFS, APFS, FAT/exFAT và vì sao **không thể suy từ hệ điều hành để kết luận chắc chắn**.
- Kiểm tra trực tiếp cách **thư mục cụ thể** phân biệt hoa/thường bằng Bash hoặc PowerShell.
- Phân tích sự khác biệt khi đi qua WSL, container, ổ mạng và thư mục chia sẻ.
- Tránh lỗi tên tệp khi viết script, dùng wildcard, cấu hình `PATH`, đặt tên module, commit với Git hoặc triển khai ứng dụng.

## 2. Ba khái niệm cốt lõi

Giả sử trong một thư mục có tệp tên `Report.txt`. Khi truy cập bằng `report.txt`, điều gì xảy ra?

| Khái niệm | Ý nghĩa | Hệ quả với `Report.txt` và `report.txt` |
| --- | --- | --- |
| **Case-sensitive** (phân biệt hoa/thường) | Chữ hoa và chữ thường là khác nhau khi tra cứu tên | Hai tên có thể cùng tồn tại và là hai tệp khác nhau; tên sai chữ thường không tìm được tệp |
| **Case-insensitive** (không phân biệt hoa/thường) | Việc tra tên chấp nhận một số khác biệt hoa/thường | Hai cách viết thường được xem như cùng một tên; không thể tạo thêm tệp chỉ khác hoa/thường theo cách thông thường |
| **Case-preserving** (giữ nguyên cách viết) | Hệ thống ghi nhớ chữ hoa/thường trong tên đã tạo | Danh sách thư mục vẫn hiển thị `Report.txt` đúng cách đặt tên ban đầu |

Hai thuộc tính **case-insensitive** và **case-preserving** có thể đồng thời đúng. Đây là tình huống phổ biến trên Windows: truy cập `report.txt` có thể mở đúng `Report.txt`, trong khi công cụ liệt kê vẫn hiển thị tên thật là `Report.txt`.

```text
Thư mục chứa: Report.txt
             │
       ┌─────┴──────────────────┐
       ▼                        ▼
Hệ thống tệp               Hệ thống tệp
phân biệt hoa/thường        không phân biệt hoa/thường
       │                        │
Mở report.txt:               Mở report.txt:
không tìm thấy               thường vẫn mở Report.txt
       │                        │
Có thể đồng thời có         Hai tên thường xung đột,
report.txt và Report.txt    nhưng vẫn giữ cách viết gốc
```

Đây là vấn đề của **bước tra cứu tên tệp trong hệ thống tệp**. Nó không đồng nghĩa với việc ngôn ngữ lập trình so sánh chuỗi có phân biệt hoa/thường hay không, và cũng không đồng nghĩa với việc shell có cho phép gõ tên lệnh bằng chữ hoa hay không.

### 2.1. Phân biệt hoa/thường áp dụng cho từng thành phần đường dẫn

Với đường dẫn:

```text
project/Assets/Logo.PNG
```

Trên hệ thống tệp phân biệt hoa/thường, cả ba tên `project`, `Assets` và `Logo.PNG` phải khớp thực tế. `Project/assets/logo.png` có thể chỉ đến nơi **khác hoàn toàn** hoặc không tồn tại. Ngay cả khi tên tệp cuối đúng, sai chữ hoa/thường ở một **thư mục cha** cũng đủ làm cả đường dẫn thất bại.

## 3. Mặc định thường gặp theo hệ thống tệp

| Môi trường / hệ thống tệp | Hành vi thường gặp | Cần nhớ |
| --- | --- | --- |
| Linux với ext4 thông thường | **Case-sensitive**, giữ nguyên tên | `a.txt` và `A.txt` thường là hai tệp riêng biệt |
| Linux với XFS thông thường | **Case-sensitive**, giữ nguyên tên | Giống nguyên tắc Linux phổ biến |
| Windows với NTFS thông thường | **Case-insensitive**, giữ nguyên tên | NTFS có hỗ trợ phân biệt theo thư mục trong một số cấu hình, đặc biệt với WSL |
| Windows với FAT32/exFAT thường gặp | **Case-insensitive**, giữ nguyên tên | Ổ USB/thẻ nhớ có thể khác ổ Linux dù dùng trên cùng máy |
| macOS với APFS mặc định trên nhiều máy | **Case-insensitive**, giữ nguyên tên | APFS cũng có tùy chọn **case-sensitive** khi tạo volume |
| macOS với APFS case-sensitive | **Case-sensitive**, giữ nguyên tên | Hai tên chỉ khác hoa/thường có thể là hai tệp khác nhau |
| Chia sẻ SMB/NFS, ổ mạng, thư mục mount | **Phụ thuộc máy chủ, kiểu mount và cấu hình** | Không suy ra chỉ từ hệ điều hành máy khách |

**Điểm mấu chốt:** hệ điều hành chỉ là một gợi ý. Tính phân biệt hoa/thường chịu ảnh hưởng của **hệ thống tệp**, **cấu hình volume/thư mục** và đôi khi cả lớp truy cập như driver, mount hoặc dịch vụ chia sẻ mạng.

Một máy Windows có thể truy cập ổ đĩa NTFS theo cách không phân biệt hoa/thường, đồng thời sử dụng WSL với một hệ thống tệp Linux phân biệt hoa/thường. Một máy macOS có thể có hai volume APFS với tùy chọn khác nhau.

### 3.1. Đừng nhầm loại hệ thống tệp với quy tắc cố định tuyệt đối

Một số hệ thống tệp có cơ chế tùy chọn như **case folding** hoặc đặc tính phụ thuộc đường dẫn, nên phát biểu “mọi ext4 luôn phân biệt hoa/thường” là quá mức. Với công việc thực tế, hãy kiểm tra **thư mục đích nơi script sẽ chạy**, đặc biệt trước khi di chuyển code sang CI, container hoặc máy chủ.

## 4. Thực hành kiểm tra trên Linux/macOS với Bash

Trước tiên, chuyển tới **một thư mục filesystem có quyền ghi ở đúng volume/mount muốn kiểm tra** (xác nhận bằng `pwd`). Ví dụ sau tạo **một thư mục thử nghiệm mới bên trong thư mục hiện tại**, tạo tệp `ReadMe.txt`, rồi kiểm tra xem `readme.txt` có trỏ được tới tệp đó không:

```bash
demo_dir="$(mktemp -d './.case-demo.XXXXXXXX')" || exit 1
file_path="$demo_dir/ReadMe.txt"
lower_path="$demo_dir/readme.txt"

printf 'Thử nghiệm hoa/thường\n' > "$file_path"

if [ -e "$lower_path" ]; then
  printf 'Thư mục này cho phép truy cập bằng cách viết khác hoa/thường.\n'
else
  printf 'Thư mục này phân biệt hai cách viết hoa/thường.\n'
fi

printf 'Tên tệp thật trong thư mục:\n'
ls -la "$demo_dir"

# Thu dọn đúng tệp/thư mục mà thử nghiệm tạo ra
rm -f -- "$file_path"
rmdir -- "$demo_dir"
```

**Giải thích:**

1. `mktemp -d` tạo thư mục thử nghiệm riêng trong thư mục hiện tại, giảm khả năng va chạm với dữ liệu có sẵn và giúp kiểm tra đúng filesystem đích.
2. `"$file_path"` luôn là đường dẫn tệp được tạo với tên `ReadMe.txt`.
3. `-e "$lower_path"` hỏi hệ thống tệp xem đường dẫn viết `readme.txt` có tồn tại hay không.
4. `ls -la` giúp nhìn lại **cách viết tên được lưu**, vốn có thể giữ nguyên `ReadMe.txt` dù truy cập bằng chữ thường vẫn thành công.
5. Các đường dẫn được **quote** để tránh lỗi dấu cách và ký tự đặc biệt trong thư mục tạm.

**Kết quả dự đoán:**

- Trên ext4 Linux thông thường: `readme.txt` **không tồn tại**, còn `ReadMe.txt` tồn tại.
- Trên APFS macOS không phân biệt hoa/thường: cả hai cách viết thường **truy cập cùng một tệp**.
- Trên APFS phân biệt hoa/thường: kết quả giống trường hợp ext4 thông thường.

Đây là phép thử **cho thư mục hiện tại nơi `demo_dir` được tạo**. Chuyển sang một thư mục ở mount khác rồi chạy lại có thể cho kết quả khác.

### 4.1. Có thể tạo hai tệp chỉ khác hoa/thường không?

Nếu muốn quan sát sự khác biệt, hãy tiếp tục dùng **thư mục tạm riêng**, không ghi vào tệp có sẵn:

```bash
demo_dir="$(mktemp -d './.case-demo.XXXXXXXX')" || exit 1
printf 'A\n' > "$demo_dir/ReadMe.txt"
printf 'B\n' > "$demo_dir/readme.txt"
ls -la "$demo_dir"

# Chỉ dọn hai tên trong thư mục thử nghiệm mới tạo
rm -f -- "$demo_dir/ReadMe.txt" "$demo_dir/readme.txt"
rmdir -- "$demo_dir"
```

Nếu filesystem phân biệt hoa/thường, bạn thấy **hai tệp**; nếu không, lần ghi thứ hai thường **ghi đè nội dung của chính tệp thử nghiệm đầu tiên**, và danh sách chỉ có một tệp. Ví dụ này cố ý thử ghi hai tên chỉ khác hoa/thường, vì vậy chỉ chạy trong thư mục tạm được tạo cho thử nghiệm.

## 5. Kiểm tra bằng PowerShell trên Windows, Linux hoặc macOS

PowerShell có thể chạy trên nhiều hệ điều hành, nên **không kết luận từ tên shell**. Trước khi chạy, chọn một thư mục **FileSystem có quyền ghi trên volume cần kiểm tra**. Đoạn mã sau tạo một thư mục thử nghiệm riêng trong thư mục hiện tại và kiểm tra đường dẫn khác hoa/thường:

```powershell
$baseDir = (Get-Location).ProviderPath
$demoDir = Join-Path -Path $baseDir -ChildPath (
    'case-demo-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $demoDir | Out-Null
$filePath = Join-Path $demoDir 'ReadMe.txt'
$lowerPath = Join-Path $demoDir 'readme.txt'

try {
    [IO.File]::WriteAllText($filePath, 'demo')

    Test-Path -LiteralPath $filePath
    Test-Path -LiteralPath $lowerPath

    Get-ChildItem -LiteralPath $demoDir |
        Select-Object -ExpandProperty Name
}
finally {
    # Chỉ xóa tệp và thư mục tạm do chính ví dụ tạo
    Remove-Item -LiteralPath $filePath -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $demoDir -ErrorAction SilentlyContinue
}
```

Nếu `Test-Path -LiteralPath $lowerPath` trả về `True`, thư mục tạm đó cho phép truy cập tệp qua cách viết chữ thường khác. Nếu `False`, tên phải khớp chính xác hơn.

Trong PowerShell:

- `-LiteralPath` được dùng để **không diễn giải ký tự wildcard** trong đường dẫn. Nó **không** bật chế độ phân biệt hoa/thường.
- `Get-ChildItem` trả về tên tệp thực tế như được lưu trong thư mục; hãy so với giá trị truyền vào thay vì chỉ dựa vào `Test-Path`.
- Dù chạy PowerShell trên Windows, kết quả có thể khác khi thử trên thư mục NTFS bình thường, thư mục NTFS đã bật cơ chế case-sensitive, ổ mạng hoặc hệ thống tệp Linux của WSL.

Trên Windows với NTFS, người quản trị còn có thể xem trạng thái phân biệt hoa/thường của một thư mục bằng tiện ích hệ thống:

```powershell
fsutil.exe file queryCaseSensitiveInfo 'C:\duong-dan\thu-muc'
```

Đường dẫn trên là **chỗ giữ chỗ**, hãy thay bằng đường dẫn thật nếu muốn sử dụng. Không nên tự thay đổi cờ case-sensitivity của thư mục hệ thống hoặc thư mục đang chứa project chỉ để thử nghiệm; việc đổi cấu hình có thể ảnh hưởng ứng dụng Windows và các tệp tên trùng.

## 6. WSL và container: vị trí lưu tệp quan trọng hơn terminal

**WSL (Windows Subsystem for Linux)** khiến cùng một máy có thể dùng hai tập quy tắc khác nhau:

```text
Windows Terminal
      │
      └── WSL / Bash
            ├── /home/user/project
            │     └── Hệ thống tệp Linux của distro:
            │         thường phân biệt hoa/thường
            │
            └── /mnt/c/Users/.../project
                  └── Ổ Windows được mount qua WSL:
                      thường phụ thuộc hành vi NTFS và
                      cờ case-sensitive của thư mục
```

Đừng lấy kết quả từ `/home/user` rồi áp cho mọi thư mục trong `/mnt/c`. Trên cùng một phiên Bash WSL, thao tác vào hệ thống tệp Linux thường phân biệt hoa/thường, còn thao tác vào volume Windows có thể theo quy tắc khác.

Khi một thư mục NTFS được cấu hình phân biệt hoa/thường, nó có thể chứa những tên tệp chỉ khác chữ hoa và chữ thường. Nhưng một số phần mềm Windows có thể xử lý những tên này không như mong đợi; vì vậy cần cân nhắc khả năng tương thích trước khi bật chế độ này.

**Container** cũng có các tình huống khác nhau:

- Tệp nằm trong filesystem riêng của container Linux thường theo quy tắc của filesystem Linux.
- Thư mục được **bind mount** từ máy host có thể giữ các đặc điểm của filesystem nguồn hoặc lớp mount.
- Container chạy trong môi trường phát triển Windows/macOS và container chạy trên CI Linux có thể quan sát khác nhau với cùng project.

Với mỗi trường hợp, **hãy chạy phép kiểm tra ở mục 4 hoặc 5 ngay trong thư mục thực sự chứa dữ liệu**. Tên Docker, hệ điều hành host hoặc terminal đang dùng không đủ để suy ra kết quả.

## 7. Wildcard và so khớp chuỗi không đồng nghĩa với tra đường dẫn

Có ba câu hỏi khác nhau dễ bị trộn lẫn:

1. **Tra đường dẫn:** Hệ thống tệp có mở được tệp tên `Report.TXT` khi gọi `report.txt` không?
2. **Khớp mẫu tên tệp:** Shell hoặc công cụ có chọn `Report.TXT` khi bạn đưa mẫu `*.txt` không?
3. **So sánh chuỗi:** Chương trình có coi chuỗi `"Report.TXT"` bằng chuỗi `"report.txt"` không?

Ba phép toán này có thể sử dụng **ba bộ quy tắc khác nhau**.

### 7.1. Bash globbing là cơ chế của shell

```bash
# Bash: những tên tệp khớp mẫu *.txt theo quy tắc glob hiện tại
printf '%s\n' ./*.txt

# Xem Bash có bật tùy chọn khớp glob không phân biệt hoa/thường không
shopt -p nocaseglob
```

Theo mặc định, Bash thường so khớp glob có phân biệt hoa/thường; tùy chọn `nocaseglob` có thể thay đổi cách khớp mẫu:

```bash
# Chạy trong subshell để không thay đổi thiết lập của Bash hiện tại
(
  shopt -s nocaseglob
  printf '%s\n' ./*.txt
)
```

Trên một thư mục được lưu bằng filesystem **không phân biệt hoa/thường**, mẫu glob vẫn có thể phụ thuộc tùy chọn của Bash và cách shell duyệt tên trả về từ thư mục. Ngược lại, `-e "$path"` hỏi về **sự tồn tại của đường dẫn** theo cơ chế filesystem. Vì vậy, đừng dùng kết quả glob để khẳng định chắc chắn filesystem đang case-sensitive.

Nếu không có kết quả khớp, Bash mặc định có thể **giữ nguyên mẫu `./*.txt`** thay vì trả danh sách rỗng. Tùy chọn như `nullglob`/`failglob` có thể thay đổi hành vi này; cần lưu ý khi viết script dựa vào glob.

### 7.2. `find` phân biệt mẫu `-name` và `-iname`

Trên các môi trường có chương trình `find` hỗ trợ `-iname`:

```bash
find . -type f -name '*.txt'
find . -type f -iname '*.txt'
```

- `-name` so khớp mẫu tên theo quy tắc có phân biệt hoa/thường.
- `-iname` so khớp mẫu không phân biệt hoa/thường.

Đây là **quy tắc lọc kết quả của `find`**, không làm hệ thống tệp đổi cách tra đường dẫn. Trong các script cần tính di động, hãy xác minh `find` đang dùng có hỗ trợ `-iname`.

### 7.3. PowerShell và lệnh so sánh chuỗi

Trong PowerShell:

```powershell
'Report.txt' -eq  'report.txt'  # Thường là True
'Report.txt' -ceq 'report.txt'  # False: so sánh có phân biệt hoa/thường
```

Toán tử `-ceq` kiểm soát **so sánh chuỗi của PowerShell**, không thay đổi cách `Test-Path` hay hệ thống tệp tìm tên. `Get-ChildItem -Filter` hoặc `-Include` lại có quy tắc chọn tệp riêng, có thể phụ thuộc provider và nền tảng.

Khi cần một tên tệp **chính xác**, hãy lấy tên thực sự từ kết quả liệt kê và truy cập bằng `-LiteralPath` nếu cmdlet hỗ trợ. Tránh đồng nhất toán tử `-eq` với hành vi của hệ thống tệp.

## 8. Phân biệt tên đường dẫn và tên biến môi trường

Hai chủ đề có liên quan khi viết script nhưng tuân quy tắc **khác nhau**:

| Chủ đề | Linux/Bash thường gặp | Windows/PowerShell thường gặp |
| --- | --- | --- |
| Tên tệp `Config.json` và `config.json` | Khác nhau trên filesystem Linux thông thường | Thường cùng tham chiếu tệp trên NTFS mặc định |
| Biến shell `$HOME` và `$home` | Bash xem là hai tên biến khác nhau | PowerShell thường không phân biệt hoa/thường với tên biến PowerShell thông thường |
| Tên biến môi trường `PATH` và `Path` | Môi trường Unix thường phân biệt hoa/thường | Môi trường tiến trình Windows thường tra tên biến không phân biệt hoa/thường |
| Truy cập `PATH` | `"$PATH"` | `$env:Path` / `$env:PATH` trên Windows thường trỏ cùng biến |

Trên Linux với PowerShell, provider biến môi trường có thể phân biệt chữ hoa/thường theo nền tảng. Điều này khác với quy tắc tên biến **PowerShell thông thường**. Không suy từ `$env:Path` sang `$PATH` khi chuyển cú pháp giữa PowerShell và Bash.

Với **các mục thư mục trong `PATH`**, mỗi đường dẫn vẫn phải được tìm theo quy tắc filesystem nơi nó nằm. Trên Linux, nếu `/opt/Tools/bin` tồn tại mà bạn thêm `/opt/tools/bin`, quá trình tìm chương trình có thể thất bại.

Ví dụ Bash:

```bash
printf 'PATH=%s\n' "$PATH"
command -v git
```

`command -v git` giúp xác định lệnh có thể được shell gọi như thế nào; nếu cần biết chính xác tệp ngoài trong Bash, dùng `type -a git` hoặc `type -P git`. Đừng chỉnh sửa `PATH` chỉ để che đi lỗi viết sai hoa/thường của một tên thư mục.

## 9. Lỗi phổ biến trong code và hệ thống build

### 9.1. Tên module/import không khớp tên thật

Giả sử project có:

```text
src/
├── Config.js
└── main.js
```

Trong `main.js`:

```javascript
import { settings } from './config.js';
```

Nếu filesystem phân biệt hoa/thường, `config.js` **khác** `Config.js`; import có thể thất bại. Trên filesystem không phân biệt hoa/thường, lỗi này đôi khi bị che giấu lúc phát triển và chỉ xuất hiện khi chạy CI hoặc deploy Linux.

Tương tự, ở Python, các tên module trên hệ thống tệp thường phải khớp đúng tên file/package. Không nên dựa vào việc môi trường phát triển chấp nhận tên gần giống để kết luận cách import là di động.

**Cách phòng tránh:** dùng một quy ước tên file nhất quán, đối chiếu nguyên văn tên thư mục và tên được import, chạy kiểm tra trên môi trường tương ứng đích triển khai.

### 9.2. Đường dẫn trong script khác đường dẫn trên đĩa

```bash
# File thật là ./scripts/Build.sh
./scripts/build.sh
```

Trên hệ thống tệp phân biệt hoa/thường, ví dụ trên có thể báo **không tìm thấy tệp**. Ngoài ra, script Bash còn cần quyền thực thi khi chạy trực tiếp. Hai lỗi “sai tên tệp” và “thiếu quyền thực thi” là **hai nguyên nhân riêng**; đừng dùng `chmod` để sửa đường dẫn viết sai.

Các hệ thống CI dùng Linux hoặc container Linux thường làm lộ những khác biệt bị bỏ qua trên máy phát triển khác. Nếu dự án dùng Git, xem chính xác tên tệp trong index thay vì chỉ tin vào autocomplete của IDE.

## 10. Git: đổi tên chỉ khác chữ hoa có thể khó thấy trên Windows/macOS

Git lưu tên đường dẫn trong **index và commit**. Nhưng nếu working tree nằm trên filesystem không phân biệt hoa/thường, Git có thể phát hiện hoặc thể hiện thao tác đổi `readme.md` thành `README.md` theo cách khác bạn kỳ vọng.

```bash
# Kiểm tra Git đang cấu hình việc xét khác biệt hoa/thường trong working tree
git config --get core.ignorecase

# Xem tên tệp Git thực sự đang theo dõi
git ls-files
```

`core.ignorecase` là một **thiết lập phục vụ cách Git xử lý working tree**, không biến filesystem thành case-sensitive. Git thường đặt cấu hình này dựa vào filesystem khi tạo repository, nhưng cấu hình thực tế có thể đã được người dùng thay đổi.

Nếu bạn **chủ động** muốn đổi tên file chỉ khác chữ hoa và file đang được Git theo dõi, cách qua tên trung gian có thể hữu ích:

```bash
# Ví dụ: file ban đầu thực sự tên README.md
git mv README.md README-temp.md
git mv README-temp.md Readme.md

# Xác minh thay đổi được Git ghi nhận
git status --short
```

Đây là minh họa; chỉ chạy khi bạn **cố ý đổi tên file trong repository thực**. Tên tạm phải chưa được sử dụng. Trước khi commit, xem lại `git diff --cached --name-status` để chắc chắn Git ghi nhận thay đổi mong muốn.

**Đặc biệt lưu ý:** Trên filesystem không phân biệt hoa/thường, hai tên như `src/App.js` và `src/app.js` từ một commit có thể **không cùng được checkout đúng** vào một thư mục. Tránh đặt tên tệp chỉ khác chữ hoa trong cùng đường dẫn khi project cần chạy xuyên nền tảng.

## 11. Unicode: còn phức tạp hơn chữ A và a

Case sensitivity thông thường chỉ giải quyết ví dụ ASCII như `A` và `a`. Với Unicode, còn có những yếu tố khác:

- **Chuyển đổi chữ hoa/chữ thường** có thể phụ thuộc quy tắc Unicode và từng hệ thống.
- **Chuẩn hóa Unicode**: một ký tự nhìn giống nhau có thể được biểu diễn bằng một code point hoặc nhiều code point kết hợp (ví dụ `é` và `e` + dấu sắc).
- **So khớp theo locale** trong một số thư viện hoặc công cụ có thể khác so khớp tên đường dẫn do filesystem đảm nhiệm.

Điều này có nghĩa hai tên trông **giống hệt trên màn hình** chưa chắc là cùng chuỗi byte, và cách filesystem xử lý chúng có thể khác giữa Linux, macOS và Windows.

Khi xây hệ thống lưu tệp có nhiều ngôn ngữ, nên thống nhất cách tạo tên, xử lý chuẩn hóa khi ứng dụng tự so sánh chuỗi, và dùng **định danh ổn định** cho tài nguyên thay vì dựa vào việc người dùng gõ lại tên giống mắt thường.

Không tự áp một thuật toán `lowercase()` hoặc `casefold()` lên mọi đường dẫn rồi cho rằng sẽ mô phỏng chính xác quy tắc của tất cả hệ thống tệp. Những quy tắc như vậy có thể làm hai tên khác nhau trên hệ thống đích bị gộp lại.

## 12. Quy trình xử lý lỗi “file not found” liên quan hoa/thường

Khi code hoặc lệnh chạy trên máy này nhưng hỏng trên máy khác, hãy kiểm tra theo trình tự:

1. **Xác minh thư mục hiện tại.** Trong Bash dùng `pwd`, PowerShell dùng `Get-Location`. Đường dẫn tương đối luôn được giải quyết dựa trên ngữ cảnh hiện tại.
2. **Liệt kê tên tệp gốc.** Trong Bash dùng `ls -la` ở thư mục cha; PowerShell dùng `Get-ChildItem -LiteralPath` để xem cách viết thật.
3. **So từng thành phần đường dẫn.** Kiểm tra thư mục cha, tên tệp, phần mở rộng (`.JSON` so với `.json`), dấu cách và Unicode.
4. **Kiểm tra tính phân biệt hoa/thường ở vị trí thực.** Dùng thử nghiệm tệp tạm thay vì suy từ Windows/Linux/macOS.
5. **Xác định lớp truy cập.** Có đang đi qua WSL `/mnt/c`, ổ mạng, mount Docker hay container khác không?
6. **Xem phần gọi lệnh có quoting đúng không.** Bash nên quote `"$path"`; PowerShell nên dùng `-LiteralPath` với cmdlet hỗ trợ nếu muốn giữ nguyên ký tự wildcard.
7. **Đối chiếu code và Git.** Kiểm tra chính xác tên trong import, script, manifest, pipeline CI và `git ls-files`.
8. **Chạy lại đúng môi trường đích.** Xác nhận sau khi sửa tên file/import, thay vì thay đổi tùy tiện cấu hình filesystem.

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Import thành công trên Windows, thất bại ở Linux CI | Sai hoa/thường giữa tên import và file | Sửa import/tên file cho khớp chính xác |
| `Test-Path` nhận hai cách viết nhưng thư mục chỉ hiển thị một file | Filesystem case-insensitive nhưng case-preserving | Đối chiếu tên thực, không suy có hai file |
| `*.txt` bỏ sót `Report.TXT` | Quy tắc glob/matching của công cụ | Kiểm tra glob tùy chọn hoặc dùng mẫu phù hợp |
| WSL truy cập `/home` khác `/mnt/c` | Khác filesystem hoặc cờ thư mục | Kiểm tra ngay nơi chứa file |
| `git mv` chỉ đổi hoa/thường không hiện đúng như mong đợi | Working tree case-insensitive / cấu hình Git | Đổi tên qua tên tạm, kiểm tra Git index |
| Tên file có dấu nhìn giống nhau nhưng không khớp | Chuẩn hóa Unicode khác nhau | Kiểm tra tên thực, quy tắc Unicode và cách ứng dụng lưu tên |
| Thêm `bin` vào `PATH` nhưng không gọi được lệnh | Tên thư mục khác hoa/thường trên Linux | Kiểm tra từng thư mục trong `PATH` và tên thật |

## 13. Bài tập có hướng dẫn

### Bài 1 — Phân biệt hai thuộc tính

Một volume lưu tên đúng là `Invoice.PDF`. Bạn mở được cùng tệp bằng `invoice.pdf`, nhưng khi liệt kê, tên vẫn hiển thị `Invoice.PDF`. Volume đó có thuộc tính gì?

**Đáp án gợi ý:** Nó **không phân biệt hoa/thường khi tra cứu** (*case-insensitive*) nhưng **giữ nguyên kiểu chữ khi lưu tên** (*case-preserving*). Hai thuộc tính không mâu thuẫn.

### Bài 2 — Dự đoán kết quả trước khi chạy

Giả sử thư mục nằm trên filesystem case-sensitive và có hai tệp:

```text
notes.txt
Notes.txt
```

**Câu hỏi:** `notes.txt` có tự mở `Notes.txt` không? Hai tệp có thể chứa nội dung khác nhau không?

**Đáp án:** Truy cập `notes.txt` chọn đúng tệp `notes.txt`, không tự mở tệp `Notes.txt`. Hai tệp độc lập và có thể có nội dung khác nhau.

### Bài 3 — Sửa lỗi import khi triển khai Linux

Project đang có tệp `src/Config.js`, nhưng trong file khác viết:

```javascript
import { config } from './config.js';
```

**Câu hỏi:** Cần sửa điều gì để code không lệ thuộc vào filesystem không phân biệt hoa/thường?

**Đáp án:** Dùng tên trùng tuyệt đối với file thật, ví dụ `./Config.js`, hoặc đổi tên file có chủ đích rồi cập nhật tất cả các tham chiếu. Kiểm tra thêm tên đã ghi vào Git nếu có dùng version control.

### Bài 4 — Chọn phép kiểm tra phù hợp trong PowerShell

```powershell
'Report.txt' -ceq 'report.txt'
Test-Path -LiteralPath './report.txt'
```

**Câu hỏi:** Vì sao biểu thức đầu có thể trả `False` nhưng lệnh thứ hai vẫn trả `True`?

**Đáp án:** `-ceq` buộc **so sánh chuỗi phân biệt hoa/thường**. `Test-Path` tra cứu một đường dẫn thực theo quy tắc của filesystem tại vị trí đó; trên một filesystem không phân biệt hoa/thường, `./report.txt` có thể tìm được tệp tên `Report.txt`.

### Bài 5 — Chẩn đoán WSL

Trong Bash WSL, script tìm `logo.png` tại `/home/dev/project/assets` thì thất bại nếu chỉ có `Logo.png`; nhưng tại một thư mục `/mnt/c/...` khác, cùng cách gõ có thể được chấp nhận.

**Câu hỏi:** Đây có phải lỗi ngẫu nhiên của Bash?

**Đáp án:** Không. Hai thư mục có thể thuộc các filesystem hoặc thiết lập case-sensitivity khác nhau. Hãy kiểm tra trực tiếp **từng vị trí**, rồi sửa tên đường dẫn trong script cho chính xác. Không cần thay đổi cấu hình toàn hệ thống để khắc phục tên sai.

## 14. Ghi nhớ

- **Case-sensitive** xác định chữ hoa/thường có tạo thành tên khác nhau khi tra cứu hay không; **case-preserving** xác định cách viết tên có được giữ lại hay không.
- Hành vi phụ thuộc vào **filesystem, volume, thư mục, mount và nền tảng truy cập**. Linux thường phân biệt, Windows NTFS thường không phân biệt, macOS APFS mặc định trên nhiều máy thường không phân biệt; **đều có ngoại lệ**.
- **Quy tắc glob, so sánh chuỗi, biến môi trường và tra đường dẫn không giống nhau**. Đừng dùng kết quả một quy tắc để suy ra quy tắc còn lại.
- Với ứng dụng và script xuyên nền tảng, hãy **giữ tên tệp/import khớp chính xác**, quote đường dẫn, kiểm tra bằng phép thử an toàn tại thư mục đích và xác minh tên đã được Git theo dõi.
