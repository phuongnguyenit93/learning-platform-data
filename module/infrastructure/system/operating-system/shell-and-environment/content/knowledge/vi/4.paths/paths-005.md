# Liên kết tượng trưng và chuẩn hóa đường dẫn

> **Chương:** Đường dẫn
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một dự án có thể đặt bản phát hành tại `releases/v3` nhưng cung cấp đường dẫn cố định `current` cho công cụ triển khai. Nếu `current` là một **liên kết tượng trưng** (*symbolic link*, thường gọi là *symlink*), việc đọc `current/config.yml` thực chất có thể dẫn tới `releases/v3/config.yml`. Trong khi đó, “chuẩn hóa đường dẫn” có thể chỉ đơn giản là bỏ các thành phần `.` và xử lý `..` trong chuỗi; thao tác này không nhất thiết khám phá nơi liên kết trỏ đến.

Bài học tập trung vào cách symlink hoạt động, cách phân biệt đường dẫn logic với đường dẫn vật lý, và cách kiểm tra đường dẫn trước khi dùng trong shell hoặc script.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích symlink là gì, khác gì với đường dẫn thông thường và hard link.
2. Tạo, quan sát, sử dụng và nhận diện liên kết bị hỏng trên hệ Unix-like; biết cách kiểm tra tương ứng trong PowerShell.
3. Phân biệt **chuẩn hóa cú pháp đường dẫn** (*lexical normalization*) với **phân giải dựa trên hệ thống tệp** (*filesystem resolution/canonicalization*).
4. Giải thích sự khác biệt giữa đường dẫn logic và đường dẫn vật lý khi dùng `pwd -L`, `pwd -P` và `cd -P` trong Bash.
5. Tránh các giả định nguy hiểm về `..`, `PATH`, symlink, thư mục đích, quyền truy cập và đường dẫn do bên ngoài cung cấp.
6. Chọn công cụ phù hợp khi cần kiểm tra tệp, điều hướng thư mục hay tự động hóa đa nền tảng.

## 2. Liên kết tượng trưng là gì?

**Symlink** là một mục trong hệ thống tệp chứa thông tin tham chiếu đến một đường dẫn khác, gọi là **đích** (*target*). Khi truy cập qua liên kết, hệ điều hành thường tiếp tục phân giải đường dẫn tới đích, tùy thao tác và API được sử dụng.

Ví dụ mô hình dự án:

```text
project/
├── releases/
│   ├── v1/
│   │   └── config.yml
│   └── v2/
│       └── config.yml
└── current -> releases/v2
```

Ở đây, `current` là symlink nằm trong thư mục `project`; phần `releases/v2` là đường dẫn tương đối mà nó lưu. Đọc `project/current/config.yml` thường truy cập nội dung của `project/releases/v2/config.yml`. Người dùng hoặc script có thể giữ nguyên đường dẫn `current` khi chuyển phiên bản phát hành.

```mermaid
flowchart LR
    A["Ứng dụng mở project/current/config.yml"] --> B["current: symlink"]
    B --> C["Đích: releases/v2/"]
    C --> D["config.yml của bản v2"]
    E["Đường dẫn cố định cho script"] -.-> A
```

Symlink có các đặc tính quan trọng:

- **Bản thân liên kết là một mục riêng**, không phải bản sao nội dung của tệp hay thư mục đích.
- Đích có thể là **tệp hoặc thư mục**. Liên kết không nhất thiết biết chắc đích có tồn tại tại thời điểm tạo hay không.
- Đích được lưu có thể là **đường dẫn tuyệt đối** hoặc **đường dẫn tương đối**.
- Symlink có thể **trỏ qua hệ thống tệp/volume**, trong giới hạn của nền tảng và quyền truy cập.
- Di chuyển, đổi tên hoặc xóa đích có thể khiến liên kết trở thành **liên kết hỏng** (*dangling/broken symlink*).
- Khi xóa chính liên kết đúng cách, thao tác thông thường xóa **mục liên kết**, không tự xóa tệp đích. Tuy nhiên, truy cập thông qua đường dẫn liên kết để **ghi vào tệp đích** có thể thay đổi dữ liệu thật.

> **Điểm cần nhớ:** Thấy hai đường dẫn dẫn tới cùng nội dung không có nghĩa hai đường dẫn là một tệp được sao chép. Một trong hai có thể là symlink, hard link, mount point hoặc một cơ chế khác.

## 3. Phân biệt symlink, hard link và lối tắt giao diện

| Thuộc tính | Symbolic link (symlink) | Hard link | Shortcut / lối tắt của ứng dụng |
| --- | --- | --- | --- |
| Trỏ tới | Một **đường dẫn đích** được lưu trong mục liên kết. | Cùng đối tượng tệp cơ bản (ví dụ cùng inode trên hệ thống tệp kiểu Unix). | Thông tin mà ứng dụng hoặc môi trường desktop diễn giải. |
| Khi đổi tên hoặc di chuyển đích | Có thể hỏng nếu đường dẫn lưu trong liên kết không còn đúng. | Vẫn trỏ cùng dữ liệu tệp nếu một tên khác bị đổi/xóa. | Tùy cách ứng dụng xử lý lối tắt. |
| Khi xóa tên liên kết | Thường chỉ xóa symlink. | Chỉ giảm một tên tham chiếu tới tệp; dữ liệu có thể còn qua hard link khác. | Thường chỉ xóa tệp shortcut. |
| Có thể liên kết thư mục? | Có, tùy hệ điều hành và quyền. | Thông thường bị hạn chế/cấm với thư mục để tránh vòng lặp. | Tùy ứng dụng. |
| Qua ranh giới hệ thống tệp? | Có thể, vì lưu một đường dẫn. | Thông thường không, vì hard link thuộc cùng hệ thống tệp. | Tùy ứng dụng. |
| Ứng dụng đọc đường dẫn có tự theo? | Phần lớn thao tác mở tệp đi theo symlink, trừ khi yêu cầu xử lý chính liên kết. | Không cần cơ chế “theo”: các tên trỏ tới cùng tệp. | Thường không phải cơ chế phân giải đường dẫn ở tầng kernel. |

Trên Windows, **NTFS junction** cũng là một cơ chế liên kết thư mục dựa trên *reparse point*. Nó có đặc điểm và hạn chế khác symlink; không nên xem junction, symlink, hard link và tệp `.lnk` là cùng một loại.

## 4. Đích tương đối được hiểu từ đâu?

Một nhầm lẫn phổ biến là cho rằng đích tương đối của symlink được tính từ **thư mục bạn đang đứng lúc tạo hoặc truy cập liên kết**. Thực tế, đối với symlink kiểu Unix, đường dẫn đích tương đối được diễn giải từ **thư mục chứa chính symlink**.

Ví dụ:

```text
demo/
├── releases/
│   └── v1/
│       └── note.txt
└── aliases/
    └── current -> ../releases/v1
```

Vì `current` nằm trong `demo/aliases/`, chuỗi `../releases/v1` được hiểu tương đối từ `demo/aliases/`, dẫn tới `demo/releases/v1`. Dù bạn đang ở thư mục nào và gọi `cat /.../demo/aliases/current/note.txt`, đích liên kết vẫn được hiểu theo vị trí của liên kết.

So sánh hai cách tạo:

```bash
# Giả sử đang ở thư mục chứa demo
ln -s ../releases/v1 demo/aliases/current
# Target lưu trong symlink: ../releases/v1 (tương đối với demo/aliases)

ln -s /opt/app/releases/v1 /opt/app/current
# Target lưu trong symlink: /opt/app/releases/v1 (tuyệt đối)
```

Hai câu lệnh chỉ minh họa cú pháp; chúng sẽ thất bại nếu tên đích đã tồn tại hoặc thư mục chứa liên kết chưa được tạo. Liên kết **tuyệt đối** dễ bị hỏng khi chuyển cả cây thư mục sang máy khác. Liên kết **tương đối** thường di chuyển cùng cấu trúc dự án tốt hơn, nhưng phải tính đúng vị trí của liên kết.

## 5. Tạo và kiểm tra symlink trong Bash

Ví dụ dưới đây dùng Bash trên Linux, macOS hoặc môi trường Unix-like có `mktemp`, `ln`, `readlink` và `ls`. Toàn bộ bài thực hành tạo dữ liệu trong **thư mục tạm mới** và không sửa thư mục hệ thống.

Lưu đoạn này thành `symlink-lab.sh` rồi chạy `bash symlink-lab.sh`:

```bash
#!/usr/bin/env bash
set -e

lab_dir="$(mktemp -d)"
mkdir -p "$lab_dir/releases/v1" "$lab_dir/aliases"
printf 'version=1\n' > "$lab_dir/releases/v1/info.txt"

# Đích tương đối được tính từ thư mục chứa symlink.
ln -s ../releases/v1 "$lab_dir/aliases/current"

printf 'Thu muc bai tap: %s\n' "$lab_dir"
printf 'Noi dung lien ket: '
readlink "$lab_dir/aliases/current"

printf 'Doc tep qua lien ket: '
cat "$lab_dir/aliases/current/info.txt"

# Chuyển thư mục trong subshell để không đổi cwd của script cha.
(
  cd "$lab_dir/aliases/current"
  printf 'Duong dan logic: '
  pwd -L
  printf 'Duong dan vat ly: '
  pwd -P
)

# Kiểm tra symlink trước khi kết luận đích của nó tồn tại.
if [ -L "$lab_dir/aliases/current" ]; then
  printf 'current la symbolic link\n'
fi

if [ -e "$lab_dir/aliases/current" ]; then
  printf 'Dich cua current ton tai\n'
fi

printf 'Thu muc tam de kiem tra thu cong: %s\n' "$lab_dir"
```

Các quan sát dự kiến:

1. `readlink` in `../releases/v1`: đây là **chuỗi đích lưu trong symlink**, không nhất thiết là đường dẫn tuyệt đối đã phân giải.
2. `cat` đọc được `info.txt` qua đường dẫn `aliases/current/info.txt` vì liên kết dẫn đến thư mục phát hành.
3. Trong Bash, `pwd -L` thường hiện đường dẫn đi qua `aliases/current` (logic), còn `pwd -P` hiện đường dẫn vật lý đi tới `releases/v1`.
4. `[ -L ... ]` kiểm tra mục đó là symlink; `[ -e ... ]` kiểm tra đường dẫn đi qua liên kết đến một đối tượng tồn tại. Hai điều kiện có thể cho kết quả khác nhau với liên kết hỏng.

**Dọn dữ liệu thử nghiệm:** Đoạn script chủ ý không tự xóa dữ liệu. Sau khi xác minh chính xác giá trị `lab_dir` được in ra là thư mục tạm của bài tập, bạn có thể dọn thư mục đó bằng công cụ quản lý tệp. Tránh dùng lệnh xóa đệ quy dựa trên biến chưa kiểm tra.

### Quan sát một symlink với các lệnh quen thuộc

```bash
# Dấu -l hiển thị thông tin liên kết; -d hiển thị chính mục thư mục/link.
ls -ld "$lab_dir/aliases/current"

# Chỉ đọc chuỗi đích mà symlink lưu.
readlink "$lab_dir/aliases/current"

# GNU/macOS có thể có realpath, nhưng phiên bản/tùy chọn khác nhau.
if command -v realpath >/dev/null 2>&1; then
  realpath "$lab_dir/aliases/current"
fi
```

Các lệnh dùng biến `lab_dir` nên được chạy **trong cùng script hoặc phiên shell có lưu biến đó**. Nếu bạn chạy bài thực hành bằng `bash symlink-lab.sh`, biến khai báo trong script không tự xuất hiện ở phiên shell cha. Hãy sử dụng đường dẫn thư mục tạm đã được script in ra để kiểm tra sau khi script kết thúc.

Trên GNU/Linux, `readlink -f` thường cho phép phân giải liên kết ra đường dẫn đầy đủ. Tùy chọn `-f` của `readlink` **không có tính tương thích giống nhau trên mọi hệ Unix-like**, nhất là các bản macOS; vì vậy không nên chép nguyên lệnh đó vào script đa nền tảng mà chưa kiểm tra.

## 6. Liên kết hỏng và vòng lặp liên kết

Symlink có thể tồn tại dù đích không tồn tại. Đây là tình huống thường gặp sau khi di chuyển một thư mục hoặc đổi tên bản phát hành.

Ví dụ lý thuyết:

```text
project/
└── latest -> releases/v9

# Nhưng project/releases/v9 không tồn tại.
```

Trong Bash:

```bash
# Giả sử đường dẫn bên dưới là symlink hỏng có thật.
if [ -L "./latest" ]; then
  printf 'latest la symlink\n'
fi

if [ ! -e "./latest" ]; then
  printf 'Duong dan latest khong toi duoc doi tuong ton tai\n'
fi
```

Lưu ý `-e` cũng có thể sai khi thiếu quyền truy cập đến một thành phần đường dẫn, tùy hệ thống. Không nên kết luận duy nhất từ một phép thử rằng tệp đích chắc chắn đã bị xóa; cần đọc thông báo lỗi và kiểm tra quyền khi cần.

Nếu `a` trỏ đến `b` và `b` lại trỏ đến `a`, quá trình phân giải có thể gặp **vòng lặp symlink**. Một số thao tác sẽ báo lỗi tương tự “Too many levels of symbolic links”. Đừng giải quyết bằng cách nối thêm `..` một cách tùy tiện; hãy xác định chuỗi đích thực tế và sửa liên kết sai tại vị trí thích hợp.

## 7. “Chuẩn hóa đường dẫn” có thể là hai thao tác khác nhau

Thuật ngữ **path normalization** thường bị dùng lẫn với **path canonicalization**. Trong thực tế cần hỏi chương trình đang làm việc ở mức **chuỗi ký tự** hay **hệ thống tệp thật**.

### 7.1. Chuẩn hóa cú pháp (lexical normalization)

Chuẩn hóa cú pháp xử lý cấu trúc đường dẫn mà **không bắt buộc truy cập hệ thống tệp**. Các bước thường gặp:

- Bỏ thành phần `.`, ví dụ `logs/./today.txt` thành `logs/today.txt`.
- Thu gọn các thành phần `..` theo quy tắc của thư viện và hệ điều hành.
- Chuẩn hóa dấu phân cách, đường dẫn tương đối/tuyệt đối theo nền tảng.
- Xử lý thư mục hiện tại khi tính một đường dẫn tuyệt đối ở mức chuỗi.

Ví dụ ý tưởng:

```text
Input:  /srv/app/cache/../logs/./today.txt
Output: /srv/app/logs/today.txt
```

Nếu các thành phần trung gian là thư mục thông thường, hai dạng thường dẫn đến cùng nơi. Nhưng chỉ thao tác trên chuỗi **không biết** `cache` có phải symlink hay không, `logs` có tồn tại không và tài khoản có quyền truy cập không.

### 7.2. Phân giải dựa trên hệ thống tệp (physical resolution)

Phân giải vật lý cần xem trạng thái hệ thống tệp: thành phần nào là symlink, chuỗi đích là gì, đường dẫn hiện có hay không, và quyền truy cập có cho phép tìm hiểu hay không. Một đường dẫn đầu vào như `/srv/app/current/config.yml` có thể được phân giải ra `/srv/app/releases/v3/config.yml`.

Trong Bash, `pwd -P` cho biết vị trí vật lý của **thư mục làm việc hiện tại**. Công cụ `realpath`, nếu có, thường phân giải một đường dẫn được chỉ định và các symlink liên quan. Một số tùy chọn cho phép xử lý thành phần chưa tồn tại; mặc định và các tùy chọn phụ thuộc triển khai. Khi cần xác minh rằng **mọi thành phần thật sự tồn tại**, phải chọn chế độ công cụ phù hợp và kiểm tra mã thoát, thay vì tin mọi kết quả được in ra.

| Tác vụ | Thao tác phù hợp | Điều chưa được bảo đảm |
| --- | --- | --- |
| Làm gọn `.` và `..` trong chuỗi | Hàm chuẩn hóa cú pháp của ngôn ngữ/thư viện, theo hệ điều hành. | Không kiểm tra symlink, sự tồn tại hay quyền. |
| Xem chuỗi đích lưu trong một symlink | `readlink LINK` trên Unix-like. | Có thể là đường dẫn tương đối; chưa phải đích vật lý cuối cùng. |
| Xem thư mục làm việc ở dạng vật lý trong Bash | `pwd -P`. | Chỉ nói về thư mục làm việc, không phân giải tệp tùy ý. |
| Phân giải tệp/đường dẫn cụ thể | `realpath PATH` khi sẵn có và phù hợp. | Hành vi với đích thiếu, lỗi truy cập và tùy chọn khác giữa hệ. |
| Xác nhận tệp tồn tại | Kiểm tra tồn tại và lỗi truy cập tại đúng thời điểm cần dùng. | Không bảo đảm đường dẫn không đổi ở thời điểm sử dụng sau đó. |

### 7.3. Vì sao `link/..` không thể luôn rút gọn bằng phép thay chuỗi?

Giả sử:

```text
/work/
├── aliases/
│   └── current -> ../releases/v1
└── releases/
    └── v1/
```

Nếu chỉ rút gọn chuỗi `/work/aliases/current/..` thì có thể nhận `/work/aliases`. Nhưng khi hệ thống tệp **theo liên kết `current` tới `/work/releases/v1` rồi xử lý `..`**, kết quả có thể là `/work/releases`. Hai vị trí khác nhau.

Đây là lý do công cụ chuẩn hóa chỉ dựa trên chuỗi có thể đưa ra kết quả **khác với phân giải vật lý**. Hành vi cuối còn phụ thuộc cách shell hay ứng dụng diễn giải đường dẫn trước khi gọi hệ điều hành; không được coi mọi kết quả từ API là giống nhau.

## 8. Đường dẫn logic và vật lý trong Bash

Bash có thể lưu vết đường dẫn hiện tại theo cách người dùng đã đi vào thư mục. Khi đi qua symlink, cách hiển thị này gọi là **logic**. Cách lấy vị trí sau khi giải quyết các thành phần liên kết là **vật lý**.

```bash
# Giả sử aliases/current trỏ đến releases/v1 và có đường dẫn hợp lệ.
cd /work/aliases/current

pwd -L      # Thường là /work/aliases/current
pwd -P      # Thường là /work/releases/v1
```

Các đường dẫn `/work/...` là ví dụ minh họa, không mặc định tồn tại trên máy bạn.

Với Bash:

- `pwd -L` chọn đường dẫn logic, thường giữ lại các thành phần symlink từ quá trình điều hướng.
- `pwd -P` lấy đường dẫn vật lý, giải quyết symlink trong vị trí hiện tại.
- `cd -L PATH` dùng quy tắc xử lý logic khi đổi thư mục, thường là hành vi mặc định của Bash.
- `cd -P PATH` yêu cầu dùng cách xử lý vật lý khi chuyển tới thư mục.
- `$PWD` là biến shell Bash duy trì để biểu diễn đường dẫn làm việc; trong sử dụng thông thường nó tương ứng cách điều hướng logic, nhưng có thể khác khi môi trường hoặc chương trình đã can thiệp vào trạng thái liên quan.

Cần đặc biệt cẩn thận với `cd ..` sau khi đi qua symlink. Trong chế độ logic, Bash có thể đưa bạn tới **thư mục cha theo đường dẫn logic**. Trong chế độ vật lý, thao tác đi theo cấu trúc thư mục đã được phân giải. Vì vậy, kết quả phụ thuộc vào **cách shell xử lý `cd`** trước khi bạn hỏi hệ thống tệp về vị trí.

> **Mẹo chẩn đoán:** Nếu script cần biết vị trí vật lý đang chạy, dùng `pwd -P` thay vì suy đoán bằng cách tự loại bỏ `..` trong `$PWD`.

## 9. Quan sát symlink và chuẩn hóa trong PowerShell

PowerShell chạy trên Windows, Linux và macOS. Các lệnh PowerShell làm việc với **provider** của PowerShell; một số cơ chế của provider không hoàn toàn giống API hệ thống tệp.

### 9.1. Kiểm tra liên kết

Khi biết đường dẫn:

```powershell
$link = 'C:\work\project\current'

# -LiteralPath không diễn giải dấu * hay ? trong tên thành wildcard.
Get-Item -LiteralPath $link -Force |
    Format-List FullName, Name, LinkType, Target
```

Trên các phiên bản và provider hỗ trợ, `LinkType` cho biết loại liên kết (ví dụ `SymbolicLink` hoặc `Junction`), còn `Target` cung cấp thông tin về đích. Một số thuộc tính hiển thị khác nhau giữa Windows PowerShell 5.1, PowerShell 7+, loại liên kết và nền tảng.

### 9.2. Tạo symlink trong môi trường thử nghiệm

Ví dụ PowerShell tạo một thư mục tạm mới; chạy trên hệ hỗ trợ tạo symbolic link:

```powershell
$lab = Join-Path ([IO.Path]::GetTempPath()) ('symlink-lab-' + [guid]::NewGuid().ToString('N'))
$release = Join-Path $lab 'releases\v1'
$link = Join-Path $lab 'current'

New-Item -ItemType Directory -Path $release -Force | Out-Null
Set-Content -LiteralPath (Join-Path $release 'info.txt') -Value 'version=1'

# Đích tuyệt đối để ví dụ không phụ thuộc cách tính đường dẫn tương đối.
New-Item -ItemType SymbolicLink -Path $link -Target $release | Out-Null

Get-Item -LiteralPath $link -Force |
    Format-List FullName, LinkType, Target

Get-Content -LiteralPath (Join-Path $link 'info.txt')
Write-Output "Thu muc thu nghiem: $lab"
```

Trên Windows, quyền tạo symlink có thể phụ thuộc chính sách, quyền tài khoản, Developer Mode và cách khởi chạy PowerShell. Nếu `New-Item -ItemType SymbolicLink` báo lỗi quyền, hãy dừng để kiểm tra điều kiện của môi trường; không cần thay cấu hình máy chỉ để làm bài thực hành. Ví dụ không tự xóa dữ liệu tạm để bạn có thể kiểm tra lại đúng đường dẫn được in ra.

**Lưu ý về dấu `\`:** Trên Windows, dấu gạch chéo ngược thường là dấu phân cách thư mục; ở PowerShell, nó **không phải** ký tự escape của chuỗi như trong nhiều ngôn ngữ khác. Trên Linux/macOS, dấu phân cách thông thường vẫn là `/`; ví dụ `releases\v1` ở trên hướng tới ngữ cảnh Windows. Nếu muốn dùng mẫu đa nền tảng, hãy ghép từng thành phần bằng `Join-Path`:

```powershell
$release = Join-Path (Join-Path $lab 'releases') 'v1'
```

### 9.3. `Resolve-Path` không đồng nghĩa chắc chắn đã theo mọi symlink

`Resolve-Path -LiteralPath PATH` giúp phân giải **đường dẫn theo provider**, xác nhận khả năng tìm thấy đường dẫn và trả về thông tin đường dẫn trong ngữ cảnh PowerShell. Tuy nhiên, không nên mặc định đầu ra là đường dẫn vật lý cuối cùng sau khi theo symlink trong mọi phiên bản, provider và loại liên kết.

Tương tự, `[System.IO.Path]::GetFullPath(...)` tính dạng đường dẫn đầy đủ theo quy tắc xử lý chuỗi của .NET; **nó không tự mở liên kết để kiểm tra tệp đích**. Khi thực sự cần biết đích symlink, hãy kiểm tra đối tượng liên kết và dùng API phân giải liên kết thích hợp với phiên bản nền tảng đang chạy.

| Mục đích | PowerShell/.NET | Lưu ý |
| --- | --- | --- |
| Lấy vị trí làm việc | `Get-Location` | Có thể là vị trí logic theo provider. |
| Xem mục liên kết | `Get-Item -LiteralPath PATH -Force` | Kiểm tra `LinkType` và `Target` nếu có. |
| Kiểm tra đường dẫn trong provider | `Resolve-Path -LiteralPath PATH` | Không nên đánh đồng với canonicalization vật lý tuyệt đối. |
| Tạo đường dẫn từ nhiều thành phần | `Join-Path BASE CHILD` | Giúp ghép đúng cú pháp provider/nền tảng. |
| Lấy đường dẫn đầy đủ ở mức chuỗi | `[IO.Path]::GetFullPath(PATH)` | Không kiểm tra sự tồn tại hay tự phân giải mọi symlink. |

## 10. Windows: symlink, junction và PowerShell khác Bash thế nào?

Khi chuyển script giữa Bash và PowerShell, sự khác biệt không chỉ nằm ở `/` hay `\`:

- Trên Unix-like, `ln -s TARGET LINK` là công cụ phổ biến để tạo symlink. Trên Windows, PowerShell có `New-Item -ItemType SymbolicLink`; CMD có lệnh `mklink` và các tùy chọn khác nhau cho tệp, thư mục hay junction.
- Windows có **đường dẫn ổ đĩa** như `C:\work\file.txt`, đường dẫn UNC như `\\server\share\file.txt` và các loại reparse point. Trên Unix-like, đường dẫn tuyệt đối thường bắt đầu bằng `/`.
- Việc so sánh chữ hoa/chữ thường trong tên tệp phụ thuộc hệ thống tệp, nền tảng và cấu hình. Không nên tự ép mọi đường dẫn về chữ thường chỉ để coi là “đã chuẩn hóa”.
- PowerShell dùng `$env:PATH` để đọc biến môi trường; Bash thường dùng `$PATH`. Biến `PATH` chứa danh sách thư mục tìm chương trình theo quy tắc của môi trường, không phải một đường dẫn đơn.
- Pipeline của Bash thường vận chuyển luồng văn bản/byte giữa công cụ; pipeline của PowerShell truyền đối tượng giữa các cmdlet. Khi dùng lệnh quan sát symlink, không mặc định đầu ra một phía có thể được phân tích giống hệt phía còn lại.

Ví dụ: `Get-Item -LiteralPath $link` trả về đối tượng với các thuộc tính, thuận tiện để xem `LinkType` và `Target`. Trong Bash, `readlink "$link"` thường in một chuỗi đích ra stdout; script cần tự kiểm soát quoting, mã thoát và xử lý chuỗi đó.

## 11. Symlink, PATH và chương trình được gọi

Symlink không chỉ dùng cho tài liệu hoặc bản phát hành. Các chương trình thực thi cũng có thể được gọi thông qua liên kết.

Ví dụ một hệ Unix-like có thể có `/usr/local/bin/tool` là symlink trỏ tới `/opt/tools/tool-v2/bin/tool`. Khi chạy `tool`, shell tìm một lệnh phù hợp theo cơ chế phân giải tên lệnh, thường dựa vào `PATH`. Kết quả từ `command -v tool` cho biết cách shell tìm thấy lệnh, nhưng **không bảo đảm đó là đường dẫn vật lý cuối cùng sau mọi liên kết**.

```bash
command -v tool
# Nếu tìm thấy đường dẫn cụ thể, kiểm tra đúng đường dẫn đó:
# ls -ld /usr/local/bin/tool
# readlink /usr/local/bin/tool
```

Tùy shell và môi trường, tên lệnh còn có thể khớp alias, function, builtin hoặc chương trình ngoài. Muốn kiểm tra đầy đủ hơn trong Bash, có thể dùng `type -a tool`. Trong PowerShell, dùng `Get-Command tool -All` để xem các cách phân giải mà PowerShell nhận biết.

**Ứng dụng thực tế:** Khi thay đổi `PATH` hoặc chuyển một symlink sang phiên bản công cụ mới, hãy xác nhận lệnh thực sự được gọi ở **phiên shell và máy đích**; đừng chỉ dựa vào tên lệnh giống nhau.

## 12. Tác động đến an toàn và bảo mật

Một đường dẫn có vẻ nằm trong thư mục cho phép vẫn có thể dẫn ra ngoài qua symlink:

```text
/var/app/uploads/
└── shared -> /home/another-user/private
```

Một chương trình chỉ kiểm tra chuỗi bắt đầu bằng `/var/app/uploads/` có thể chấp nhận `/var/app/uploads/shared/file.txt` dù việc truy cập thực tế có thể tới nơi khác. **So sánh tiền tố chuỗi không phải cơ chế xác thực giới hạn thư mục an toàn.**

Các rủi ro điển hình:

1. **Đi qua symlink ngoài thư mục cho phép:** Một thành phần trung gian trỏ ra ngoài vùng dữ liệu dự kiến.
2. **Race condition / TOCTOU:** Chương trình kiểm tra đường dẫn trước, nhưng kẻ khác có thể đổi mục liên kết trước khi chương trình mở hoặc ghi tệp. Kiểm tra tồn tại rồi sử dụng sau đó không bảo đảm mục vẫn y nguyên.
3. **Ghi nhầm tệp đích:** Dùng `>` hoặc các lệnh ghi qua symlink có thể thay đổi **tệp đích thực**, không phải chuỗi chứa trong liên kết.
4. **Xóa nhầm cây thư mục:** Một số lệnh hoặc cách viết có dấu `/` ở cuối đường dẫn symlink có thể thay đổi cách lệnh đi theo mục liên kết; hành vi còn tùy công cụ và hệ điều hành.
5. **Kết luận sai từ chuẩn hóa chuỗi:** Tự loại `..` mà không xem xét symlink có thể cho ra nơi khác so với thao tác thật.

Nguyên tắc thực hành an toàn:

- Chỉ thao tác trên đường dẫn/đích đã xác minh; khi học, tạo dữ liệu tạm thuộc quyền của mình.
- Dùng quoting đúng shell: `"$path"` trong Bash, `-LiteralPath` trong các cmdlet PowerShell có hỗ trợ, nhất là tên chứa khoảng trắng hoặc ký tự wildcard.
- Đừng dựa vào `[ -e ... ]` hay `Test-Path` như bằng chứng bảo mật lâu dài. Nếu phải xử lý đường dẫn không đáng tin cậy trong ứng dụng, dùng API cấp hệ điều hành có cơ chế giới hạn thư mục và xử lý theo file handle phù hợp; tránh quy trình “kiểm tra chuỗi rồi mở theo tên” dễ bị thay đổi giữa hai bước.
- Đọc kỹ tài liệu lệnh ghi/xóa, kiểm tra đường dẫn đích trước khi thực thi; tránh ghép trực tiếp dữ liệu ngoài thành chuỗi lệnh để chạy qua `eval` hoặc `Invoke-Expression`.
- Khi script tự động hóa thay symlink dùng chung cho triển khai, cân nhắc đồng bộ tiến trình khác, quyền truy cập, gián đoạn và cách khôi phục bản phát hành trước đó.

## 13. Tình huống thực tế: quản lý bản phát hành qua `current`

Một ứng dụng có cấu trúc:

```text
/srv/demo/
├── releases/
│   ├── 2026-11/
│   └── 2026-12/
└── current -> releases/2026-12
```

Script sao lưu cần lấy cấu hình từ bản phát hành đang hoạt động. Bạn cần trả lời ba câu hỏi:

**Câu hỏi 1: `current` có tồn tại?** Kiểm tra mục symlink và đích bằng công cụ thích hợp. Một symlink có thể tồn tại trong khi đích không hợp lệ.

**Câu hỏi 2: `current` hiện trỏ đâu?** `readlink /srv/demo/current` cho biết chuỗi lưu trong liên kết (có thể là `releases/2026-12`). Nếu cần biết thư mục vật lý cuối cùng, dùng công cụ phân giải phù hợp như `realpath` khi có sẵn, kiểm tra mã thoát và kết quả.

**Câu hỏi 3: Script đang chạy ở môi trường nào?** Đường dẫn `/srv/demo` trong container khác có thể trỏ vào hệ thống tệp khác. Hãy xác định shell, máy, container, thư mục làm việc và quyền truy cập trước khi sửa liên kết hoặc ghi tệp.

Không nên kết luận “đường dẫn `current` là an toàn vì bắt đầu bằng `/srv/demo`” hoặc “sao lưu thành công vì symlink tồn tại”. Thao tác thật cần kiểm tra đối tượng đích, khả năng truy cập và mã thoát của công cụ sao lưu.

## 14. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Kiểm tra trước |
| --- | --- | --- |
| `ln -s` tạo xong nhưng đọc tệp qua link thất bại | Đích tương đối tính sai từ thư mục chứa link; đích đã đổi tên; thiếu quyền. | `ls -ld LINK`, `readlink LINK`, kiểm tra đích dựa trên thư mục chứa link. |
| `readlink LINK` in đường dẫn ngắn, còn `realpath LINK` in đường dẫn dài | Một lệnh đọc chuỗi đích lưu, một lệnh phân giải đường dẫn. | Đây thường là hành vi đúng, không nhất thiết có lỗi. |
| `pwd` và `pwd -P` khác nhau | Đang ở trong thư mục được truy cập qua symlink. | So sánh `pwd -L` và `pwd -P`; xem cách `cd` được gọi. |
| `ls LINK` liệt kê nội dung thư mục nhưng `ls -ld LINK` hiện mũi tên `->` | Lệnh hiển thị khác nhau khi theo liên kết tới thư mục. | Dùng `-d` để xem chính mục liên kết. |
| Lỗi “Too many levels of symbolic links” | Symlink tự trỏ về nó hoặc vòng lặp giữa nhiều link. | Đọc từng chuỗi đích, tìm vòng lặp. |
| Chỉ có trên một máy, máy khác báo không tìm thấy | Đường dẫn tuyệt đối của symlink không tồn tại bên máy mới, hoặc chính sách/quyền khác. | Đối chiếu đích, mount/volume và quyền truy cập. |
| `Resolve-Path` trông “đúng” nhưng ứng dụng vẫn vào nhầm thư mục | Chuẩn hóa/provider resolution khác với phân giải vật lý hoặc môi trường đã thay đổi. | Kiểm tra mục symlink thật, tiến trình, thời điểm và đường dẫn đích. |

## 15. Bài tập tự kiểm tra

### Bài 1 — Đường dẫn tương đối

Cho cấu trúc:

```text
/site/
├── data/
│   └── report.csv
└── links/
    └── latest -> ../data
```

**Hỏi:** `/site/links/latest/report.csv` dẫn tới đâu? Vì sao `../data` không được tính từ thư mục hiện tại của terminal?

**Đáp án gợi ý:** Dẫn tới `/site/data/report.csv`. Chuỗi đích tương đối được tính từ `/site/links`, nơi chứa symlink `latest`.

### Bài 2 — Symlink hỏng

Một liên kết `latest` trỏ tới `releases/v8`, nhưng thư mục `releases/v8` đã bị xóa.

**Hỏi:** Trong Bash, kiểm tra `[ -L latest ]` và `[ -e latest ]` có thể trả kết quả gì?

**Đáp án gợi ý:** `-L` có thể đúng vì mục `latest` vẫn là symlink; `-e` thường sai vì khi theo liên kết không tới đối tượng tồn tại. Cần lưu ý hạn chế do quyền truy cập.

### Bài 3 — Logic và vật lý

Bạn vào `/work/aliases/current`, trong đó `current` trỏ tới `../releases/v1`.

**Hỏi:** Vì sao `pwd -L` và `pwd -P` có thể khác nhau?

**Đáp án gợi ý:** `pwd -L` giữ đường dẫn logic mà shell đã dùng; `pwd -P` lấy vị trí sau khi phân giải symlink, thường là `/work/releases/v1`.

### Bài 4 — Chuẩn hóa không có truy cập hệ thống tệp

Một chương trình biến `/work/aliases/current/..` thành `/work/aliases` chỉ bằng cách xóa hai thành phần cuối.

**Hỏi:** Vì sao đây chưa phải chứng minh về vị trí vật lý tương ứng?

**Đáp án gợi ý:** `current` có thể là symlink dẫn sang `/work/releases/v1`, khiến hệ thống tệp xử lý `..` sau khi theo liên kết thành `/work/releases`. Kết quả phụ thuộc cơ chế diễn giải, không thể suy hoàn toàn từ chuỗi.

### Bài 5 — PowerShell trên Windows

Bạn cần kiểm tra một đường dẫn có chứa ký tự `[` và `]`, đồng thời muốn biết nó có phải là symlink không.

**Hỏi:** Vì sao nên dùng `Get-Item -LiteralPath ...` và xem `LinkType`/`Target` thay vì chỉ nối chuỗi với `Resolve-Path`?

**Đáp án gợi ý:** `-LiteralPath` không coi ký tự wildcard là mẫu tìm kiếm. `Get-Item` giúp xem thông tin đối tượng liên kết khi provider hỗ trợ; `Resolve-Path` không phải lúc nào cũng bảo đảm cung cấp đích vật lý cuối cùng.

### Bài 6 — An toàn ứng dụng

Ứng dụng cho phép ghi vào `/var/app/uploads/`. Người dùng tạo `/var/app/uploads/other` trỏ ra một thư mục ngoài vùng cho phép.

**Hỏi:** Vì sao chỉ kiểm tra chuỗi đường dẫn bắt đầu bằng `/var/app/uploads/` là chưa đủ?

**Đáp án gợi ý:** Symlink có thể dẫn đến nơi khác dù chuỗi bắt đầu bằng thư mục cho phép. Hệ thống phải áp dụng cơ chế kiểm soát truy cập và API xử lý đường dẫn/file handle an toàn, tránh kiểm tra chuỗi trước rồi mở theo tên sau.

## 16. Ghi nhớ

**Symlink là một mục đường dẫn trỏ sang đích khác**, không phải bản sao nội dung. Đích tương đối của symlink kiểu Unix được tính từ **thư mục chứa liên kết**. `readlink` thường đọc chuỗi đích lưu trong link, còn `realpath` và các công cụ tương tự có thể phân giải đường dẫn qua hệ thống tệp khi được hỗ trợ.

**Chuẩn hóa cú pháp và phân giải vật lý là hai việc khác nhau.** Việc bỏ `.` hay `..` trong chuỗi chưa xác nhận được tệp tồn tại, chưa biết symlink trỏ đâu và chưa chứng minh đường dẫn an toàn. Khi sử dụng shell để tự động hóa, hãy kiểm tra đúng đối tượng, đúng môi trường, quoting, `PATH`, luồng lỗi và mã thoát trước khi thao tác với tệp quan trọng.
