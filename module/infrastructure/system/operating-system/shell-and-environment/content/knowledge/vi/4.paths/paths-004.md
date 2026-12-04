# Đường dẫn logic và đường dẫn vật lý

Giả sử bạn đang đứng trong thư mục `/srv/app/current`. Lệnh `pwd` hiển thị đúng đường dẫn đó, nhưng `pwd -P` lại cho kết quả `/srv/app/releases/v3`. Hai kết quả không nhất thiết mâu thuẫn: `current` có thể là một **liên kết tượng trưng (symbolic link, symlink)** trỏ tới thư mục triển khai thực tế. Trong Bash, shell có thể ghi nhớ **đường dẫn logic** mà người dùng đã đi qua, còn hệ thống tệp phân giải các thành phần liên kết để tìm đến **đường dẫn vật lý**.

Trong chương **Đường dẫn** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, hiểu hai cách nhìn này giúp bạn điều hướng thư mục chính xác, cấu hình `PATH`, xử lý đường dẫn trong script, chẩn đoán lỗi khi chuyển đổi phiên bản ứng dụng và tránh những giả định sai khi tự động hóa bằng Bash hoặc PowerShell.

> **Phạm vi thuật ngữ:** Trong bài, “vật lý” chủ yếu nói đến **đường dẫn đã được phân giải các symlink trong không gian tên của hệ thống tệp**, theo cách các tiện ích như `pwd -P` mô tả. Nó **không** nhất thiết là vị trí trên đĩa vật lý hay một tên duy nhất của đối tượng: mount, bind mount, container, ổ mạng và nhiều cơ chế ánh xạ khác vẫn có thể tạo các đường dẫn khác nhau tới cùng dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **đường dẫn logic** và **đường dẫn vật lý**, phân biệt chúng với đường dẫn **tuyệt đối/tương đối**.
- Mô tả vai trò của **symbolic link** khi phân giải đường dẫn và khi xử lý `.`, `..`.
- Sử dụng `pwd -L`, `pwd -P`, `cd -L`, `cd -P` trong Bash đúng ngữ cảnh.
- Nhận biết điểm khác biệt giữa biến `PWD` mà shell quản lý và thư mục làm việc thực tế của tiến trình.
- Biết khi nào dùng `realpath`, `readlink` và khi nào không nên coi chuẩn hóa chuỗi là phân giải symlink.
- Phân biệt cách Bash xử lý đường dẫn với các khái niệm liên quan trong PowerShell/Windows.
- Viết script có kiểm tra đường dẫn, quoting và xử lý lỗi rõ ràng khi làm việc với symlink.

## 2. Ba cặp khái niệm rất dễ nhầm

### Tuyệt đối và tương đối: bắt đầu tìm từ đâu?

- **Đường dẫn tuyệt đối** chỉ vị trí từ một gốc được xác định bởi hệ điều hành hoặc namespace. Ví dụ trên Unix: `/var/log/app.log`.
- **Đường dẫn tương đối** được diễn giải từ một thư mục cơ sở, thường là **current working directory (cwd)** của tiến trình. Ví dụ: `logs/app.log` hoặc `../config.yml`.

Trên Windows, đường dẫn có nhiều dạng như `C:\Work\app`, đường dẫn UNC `\\server\share\folder`, đường dẫn tương đối theo ổ đĩa hay theo thư mục hiện hành. Vì thế không áp dụng máy móc quy tắc dấu `/` đầu tiên của Unix cho mọi đường dẫn Windows.

### Logic và vật lý: theo cách nhìn nào?

- **Đường dẫn logic (logical path)** giữ cách biểu diễn thư mục mà shell đang theo dõi, có thể chứa thành phần tên của symlink, ví dụ `/srv/app/current/logs`.
- **Đường dẫn vật lý (physical path)** trong ngữ cảnh Bash là đường dẫn sau khi phân giải các symlink thích hợp, ví dụ `/srv/app/releases/v3/logs`.

Cả hai đều **có thể là đường dẫn tuyệt đối**. Một đường dẫn tương đối như `../logs` cũng có thể được diễn giải theo cách logic hoặc theo cách vật lý. Vì vậy, “logic” **không đồng nghĩa** “tương đối”, và “vật lý” **không đồng nghĩa** “tuyệt đối”.

| Trục phân loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Tuyệt đối / tương đối | Bắt đầu diễn giải từ gốc hay từ thư mục cơ sở? | `/srv/app/current` và `./current` |
| Logic / vật lý | Biểu diễn qua tên liên kết hay qua đích đã phân giải? | `/srv/app/current` và `/srv/app/releases/v3` |
| Tồn tại / không tồn tại | Đường dẫn có phân giải tới đối tượng hợp lệ tại thời điểm kiểm tra không? | Symlink hợp lệ và symlink bị đứt |

Ba trục trên có quan hệ nhưng không thay thế nhau.

## 3. Symlink tạo ra nhiều cách đi tới cùng thư mục

**Symbolic link** là một đối tượng hệ thống tệp lưu **đường dẫn đến đối tượng đích**. Hệ thống tệp có thể phân giải symlink khi một chương trình truy cập một đường dẫn. Nếu đích là thư mục, người dùng có thể đi qua liên kết như đi qua một thư mục thông thường.

Ví dụ triển khai ứng dụng:

~~~text
/srv/app/
├── current -> releases/v3
└── releases/
    ├── v2/
    └── v3/
        ├── config/
        └── logs/
~~~

Khi ở `/srv/app/current/logs`, bạn có thể quan sát:

~~~text
Đường dẫn logic:   /srv/app/current/logs
Đường dẫn vật lý:  /srv/app/releases/v3/logs
~~~

Hai chuỗi tên có thể hướng tới cùng thư mục. Tên logic `current` hữu ích vì script triển khai có thể đổi liên kết sang phiên bản mới mà không sửa đường dẫn công khai; tên vật lý giúp xác định hiện tại liên kết đang trỏ vào bản phát hành nào.

~~~mermaid
flowchart LR
    A["/srv/app/current/logs"] --> B["Thành phần current là symlink"]
    B --> C["Đích releases/v3"]
    C --> D["/srv/app/releases/v3/logs"]
    E["pwd -L: giữ đường dẫn logic"] -.-> A
    F["pwd -P: phân giải symlink"] -.-> D
~~~

Một symlink có thể lưu **đường dẫn tương đối** hoặc **đường dẫn tuyệt đối**. Với symlink đích tương đối, hệ thống diễn giải đường dẫn đích **theo thư mục chứa symlink**, không phải theo cwd của chương trình gọi.

Ví dụ trong cây trên, `current -> releases/v3` có ý nghĩa vì `releases/v3` được diễn giải tương đối với `/srv/app`, là nơi chứa liên kết `current`.

### Symlink, hard link và mount không giống nhau

- **Symlink** là một đối tượng chứa tham chiếu theo tên đường dẫn; có thể trỏ tới đích không tồn tại (*dangling/broken symlink*) hoặc tới symlink khác.
- **Hard link** là tên thư mục tham chiếu trực tiếp đến cùng đối tượng tệp theo cơ chế của hệ thống tệp. Không phải là một đường dẫn đích lưu trong nội dung liên kết. Thông thường không tạo hard link cho thư mục bằng thao tác người dùng phổ biến.
- **Mount/bind mount** có thể khiến cùng dữ liệu hiện diện ở nhiều vị trí trong namespace. `pwd -P` chỉ phân giải symlink, nên **không cam kết hợp nhất** những đường dẫn khác nhau do mount.

Khi cần kiểm tra xem hai đường dẫn thật sự trỏ tới cùng đối tượng, có thể phải so sánh định danh tệp/hệ thống tệp hoặc sử dụng API thích hợp, thay vì chỉ so sánh chuỗi đường dẫn đã chuẩn hóa.

## 4. Bash: `pwd -L` và `pwd -P`

Trong Bash, `pwd` thường là **builtin** của shell. Hai tùy chọn quan trọng:

~~~bash
pwd -L  # Hiển thị đường dẫn logic theo PWD mà Bash quản lý.
pwd -P  # Hiển thị đường dẫn vật lý, phân giải symbolic links.
~~~

| Lệnh | Mục đích | Kết quả minh họa |
| --- | --- | --- |
| `pwd -L` | Giữ đường dẫn logic của cwd | `/srv/app/current/logs` |
| `pwd -P` | Phân giải symlink trong đường dẫn cwd | `/srv/app/releases/v3/logs` |
| `printf '%s\n' "$PWD"` | In biến shell `PWD` đang lưu | Thường giống `pwd -L` khi shell quản lý đúng |
| `pwd` | Theo chế độ mặc định/thiết lập của shell | Bash thường dùng chế độ logic |

**Không nên mặc định `$PWD` luôn là đường dẫn vật lý.** Bash cập nhật biến này khi thực hiện `cd`, nhưng biến có thể phản ánh cách đi logic qua symlink. Nếu một script tự gán sai `PWD`, hoặc mã khác làm thay đổi môi trường không theo quy trình thông thường, giá trị có thể trở nên không đáng tin. Khi muốn biết đường dẫn vật lý của cwd theo cách Bash hỗ trợ, dùng `pwd -P` và kiểm tra kết quả thay vì chỉ đọc chuỗi `$PWD`.

Cần phân biệt **`pwd` builtin** với tiện ích ngoài cùng tên, ví dụ `/bin/pwd` trên nhiều hệ Unix. Tiện ích ngoài không nhất thiết dùng cùng cơ chế lưu `PWD` của shell; đầu ra và mặc định có thể khác. Kiểm tra lệnh đang gọi bằng:

~~~bash
type -a pwd
help pwd
~~~

`help pwd` mô tả builtin Bash. Nếu đang dùng Zsh, Dash hay shell khác, hãy xem hướng dẫn của chính shell đó.

## 5. Bash: `cd -L` và `cd -P`

Hai tùy chọn của `cd` quyết định cách shell diễn giải thư mục đích khi có symlink và các thành phần `..`:

~~~bash
cd -L /srv/app/current/logs
cd -P /srv/app/current/logs
~~~

- **`cd -L`** yêu cầu Bash xử lý đường dẫn theo hướng logic: các thành phần `..` được xử lý trên đường dẫn logic trong những ngữ cảnh phù hợp; sau khi `cd` thành công, Bash có thể giữ tên liên kết trong `PWD`.
- **`cd -P`** yêu cầu Bash sử dụng cấu trúc thư mục vật lý, phân giải symlink và dùng vị trí vật lý khi tính đường dẫn, đặc biệt với `..`.
- Trong Bash, `cd` mặc định thường ở chế độ **logic**; cờ `-L` giúp thể hiện ý định rõ ràng.
- Khi cần quan sát kết quả, dùng `pwd -L` hoặc `pwd -P` **sau** lệnh `cd`.

Ví dụ:

~~~bash
cd -L /srv/app/current/logs
pwd -L
# /srv/app/current/logs

pwd -P
# /srv/app/releases/v3/logs

cd -P /srv/app/current/logs
pwd -L
# Thông thường: /srv/app/releases/v3/logs
~~~

Những đường dẫn trên chỉ là **dữ liệu minh họa**, không phải yêu cầu phải có thư mục `/srv/app` trên máy của bạn.

### `.` và `..` đặc biệt quan trọng khi gặp symlink

`.` biểu diễn thư mục hiện hành; `..` biểu diễn thư mục cha. Tuy nhiên, “thư mục cha” có thể được diễn giải khác nhau khi đường dẫn logic chứa symlink.

Ví dụ một symlink:

~~~text
/tmp/lab/
├── links/
│   └── current -> ../releases/v1
└── releases/
    └── v1/
        └── src/
~~~

Nếu Bash ghi nhận cwd logic là `/tmp/lab/links/current/src`:

- Hai lần đi lên theo **chuỗi đường dẫn logic** (`../..`) đưa bạn tới `/tmp/lab/links`.
- Hai lần đi lên trong **cấu trúc thư mục vật lý** đưa bạn tới `/tmp/lab/releases`.

Đây là lý do `cd -L ../..` và `cd -P ../..` có thể đưa tới hai nơi khác nhau. Nó không phải lỗi hệ thống tệp: hai lệnh lựa chọn **hai phương thức phân giải**.

## 6. Thực hành tái hiện sự khác biệt trong thư mục tạm

Bài thực hành này dành cho **Bash trên hệ Unix-like có `mktemp`, `mkdir` và `ln`**. Các lệnh tạo **một thư mục thử nghiệm mới**; không chỉnh sửa hệ thống hay profile của người dùng.

~~~bash
# Tạo cây thử nghiệm có symlink.
demo_root=$(mktemp -d) || exit 1

mkdir -p "$demo_root/releases/v1/src" "$demo_root/links" || exit 1
ln -s "$demo_root/releases/v1" "$demo_root/links/current" || exit 1

printf 'Thư mục demo: %s\n' "$demo_root"
~~~

Kết quả là `$demo_root/links/current` trỏ tới `$demo_root/releases/v1`.

### Bước 1: Quan sát hai đường dẫn cho cùng cwd

~~~bash
(
  cd -L "$demo_root/links/current/src" || exit 1
  printf 'pwd -L: '
  pwd -L
  printf 'pwd -P: '
  pwd -P
)
~~~

**Kỳ vọng** (giá trị `/tmp/tmp.XXXX` chỉ minh họa):

~~~text
pwd -L: /tmp/tmp.XXXX/links/current/src
pwd -P: /tmp/tmp.XXXX/releases/v1/src
~~~

Dấu ngoặc tròn `( ... )` chạy các lệnh trong **subshell environment** của Bash, vì vậy `cd` bên trong không làm thay đổi thư mục làm việc của shell mà bạn đang sử dụng ở bên ngoài.

### Bước 2: So sánh hai cách xử lý `../..`

~~~bash
(
  cd -L "$demo_root/links/current/src" || exit 1
  cd -L ../.. || exit 1
  printf 'cd -L ../.. => '
  pwd -L
)

(
  cd -L "$demo_root/links/current/src" || exit 1
  cd -P ../.. || exit 1
  printf 'cd -P ../.. => '
  pwd -P
)
~~~

**Kỳ vọng:**

~~~text
cd -L ../.. => /tmp/tmp.XXXX/links
cd -P ../.. => /tmp/tmp.XXXX/releases
~~~

Các đường dẫn thực tế sẽ mang tên thư mục ngẫu nhiên mà `mktemp -d` tạo. Bạn có thể tự xem lại cây tệp sau khi thử, rồi xóa thư mục demo khi đã kiểm tra đúng giá trị biến `demo_root`.

### Bước 3: Xem thông tin của bản thân symlink

Trên hệ có các tiện ích Unix thông dụng:

~~~bash
ls -ld "$demo_root/links/current"
readlink "$demo_root/links/current"
~~~

`ls -ld` hiển thị thông tin về **bản thân liên kết**. `readlink` với một đối số đường dẫn thông thường cho biết **chuỗi đích được lưu trong liên kết**, không bảo đảm đích đã tồn tại và không nhất thiết theo tiếp các liên kết khác.

**Không dùng kết quả `readlink` thường như thể đó luôn là đường dẫn tuyệt đối đã phân giải hoàn chỉnh.** Nếu symlink chứa tên đích tương đối, đầu ra có thể chỉ là một chuỗi tương đối.

## 7. `realpath`, `readlink` và chuẩn hóa đường dẫn

Từ “chuẩn hóa” có thể chỉ những thao tác khác nhau:

1. **Chuẩn hóa từ vựng (lexical normalization):** gộp dấu phân cách, loại bớt `.`, xử lý các thành phần `..` theo chuỗi. Không nhất thiết truy cập hệ thống tệp.
2. **Phân giải symlink (symbolic-link resolution):** truy vấn hệ thống tệp để theo các liên kết tới đích.
3. **Kiểm tra tồn tại:** xác nhận các thành phần và đối tượng đích có tồn tại, đọc/đi qua được tại thời điểm gọi.

Ba việc này **không tương đương**. Đặc biệt, không thể an toàn giản lược `a/link/..` thành `a` bằng phép xử lý chuỗi nếu `link` trỏ ra một thư mục ở nhánh khác và thao tác thực tế sẽ theo symlink.

Trên **GNU/Linux có GNU coreutils**, một số cách kiểm tra hữu ích:

~~~bash
# Phân giải đường dẫn và yêu cầu các thành phần tồn tại.
realpath -e -- "$demo_root/links/current/src"

# Tương tự về ý định nhưng là tiện ích khác của GNU coreutils.
readlink -e -- "$demo_root/links/current/src"

# Đọc chuỗi đích trực tiếp của liên kết, không theo toàn bộ chuỗi.
readlink -- "$demo_root/links/current"

# Hiện vật lý của THƯ MỤC đang đứng trong Bash.
pwd -P
~~~

`realpath -e` và `readlink -e` của GNU yêu cầu **mọi thành phần** trên đường dẫn phải tồn tại. Một số chế độ khác của công cụ có thể cho phép thành phần cuối chưa tồn tại; phải chọn đúng chế độ theo mục đích.

**Giới hạn tính di động:** cờ `-e`, `-f` và hành vi của `readlink`/`realpath` không hoàn toàn thống nhất giữa GNU/Linux, macOS và các hệ Unix khác. Không sao chép lệnh có tùy chọn riêng của GNU sang mọi máy mà không kiểm tra tài liệu tiện ích đang có. `pwd -P` và `cd -P` là cách nhìn tương đối nhất quán về **thư mục hiện hành** trong Bash, nhưng không tự thay thế nhu cầu phân giải đường dẫn tới **một tệp bất kỳ**.

### Phân giải không biến một đường dẫn thành danh tính vĩnh viễn

Giả sử `/srv/app/current` đang trỏ tới `releases/v3`, sau đó một công cụ triển khai cập nhật nó sang `releases/v4`. Hai lần `realpath` tại các thời điểm khác nhau có thể có kết quả khác nhau.

Vì vậy:

- Đường dẫn logic thường phù hợp cho một **tên ổn định theo ý nghĩa sử dụng**, ví dụ `current`.
- Đường dẫn vật lý thường hữu ích khi cần **xem phiên bản hiện tại hoặc xác định vị trí đã phân giải tại thời điểm kiểm tra**.
- Cả hai đều không thay thế cho cơ chế kiểm soát đồng thời hoặc cách thao tác bằng handle/file descriptor khi hệ thống tệp có thể bị thay đổi giữa lúc kiểm tra và sử dụng.

Đặc biệt với đường dẫn do người dùng không tin cậy kiểm soát, việc “kiểm tra đường dẫn bằng `realpath` rồi mới mở tệp” **không tự loại bỏ** các tình huống thay đổi symlink giữa hai bước (*time-of-check to time-of-use*, TOCTOU).

## 8. Quy tắc tương tác với đường dẫn tương đối trong tiến trình

Shell có thể ghi nhớ một đường dẫn logic trong `PWD`, nhưng tiến trình ngoài sử dụng **current working directory do hệ điều hành quản lý** khi phân giải đường dẫn tương đối.

Ví dụ sau khi Bash đi vào `/tmp/lab/links/current/src` qua symlink:

~~~bash
pwd -L
# /tmp/lab/links/current/src

pwd -P
# /tmp/lab/releases/v1/src
~~~

Khi chạy một chương trình ngoài như:

~~~bash
ls ../..
~~~

đường dẫn `../..` thường được hệ thống tệp diễn giải **từ cwd thực tế của tiến trình**, vì vậy có thể dẫn đến `/tmp/lab/releases` thay vì `/tmp/lab/links`. Ngược lại, khi chạy:

~~~bash
cd -L ../..
pwd -L
~~~

Bash có thể tính đường dẫn cha theo **PWD logic**, rồi thay đổi cwd tương ứng. Đây là một nguyên nhân khiến `cd -L ../..` và `ls ../..` có vẻ không đi qua cùng tên thư mục khi symlink nằm trong đường dẫn hiện hành.

Vì thế, đừng giả định mọi chương trình đọc `$PWD` để phân giải các đối số tương đối. Với các script cần kết quả ổn định, nên:

- Xác định một **thư mục cơ sở** rõ ràng và chuyển nó thành đường dẫn thích hợp trước khi dùng.
- Dùng dấu nháy để giữ đường dẫn có khoảng trắng thành **một đối số**.
- Không trộn cách tính cha logic và cha vật lý trong cùng phép tính đường dẫn mà không chủ đích.

## 9. Đường dẫn trong Bash script: chọn mục tiêu rõ ràng

Một script thường phải quyết định nên dựa trên **thư mục đang chạy** hay **thư mục chứa chính script**.

### Cwd của tiến trình

~~~bash
#!/usr/bin/env bash
set -euo pipefail

printf 'Thu muc logic: %s\n' "$PWD"
printf 'Thu muc vat ly: %s\n' "$(pwd -P)"
~~~

Cwd có thể do người dùng, job CI, cron, service manager hoặc script cha quyết định. Nếu dùng tệp tương đối như `./config.json`, kết quả phụ thuộc cwd của tiến trình tại thời điểm truy cập, **không tự động** dựa trên nơi đặt script.

### Thư mục chứa script

Trong một số trường hợp cần lấy thư mục chứa tệp script Bash được gọi **bằng đường dẫn có thành phần thư mục**, có thể dùng:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

script_dir=$(
  cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
  pwd -P
)

config_path="$script_dir/config/settings.yml"
printf 'Config path: %s\n' "$config_path"
~~~

`BASH_SOURCE[0]` là cơ chế riêng của Bash cung cấp tên nguồn script trong ngữ cảnh thông thường; `dirname` lấy phần thư mục của tên đó; `cd -P` rồi `pwd -P` xác định thư mục sau phân giải symlink.

**Giới hạn phải hiểu rõ:** Mẫu trên phân giải **symlink trong đường dẫn thư mục**, nhưng **không tự bảo đảm** xử lý symlink ở **chính tệp script**. Khi gọi script chỉ bằng tên qua `PATH`, hoặc có wrapper và symlink nhiều lớp, phần `dirname` cũng có thể không chỉ tới thư mục nguồn mà bạn kỳ vọng. Nếu ứng dụng cần theo đích tệp script, hãy xác định và kiểm tra cơ chế phân giải đầy đủ phù hợp với hệ điều hành.

Không phải mọi quy trình đều cần đường dẫn vật lý: một công cụ triển khai có thể **cố ý** dùng đường dẫn logic `/srv/app/current/config.yml` để tự chuyển phiên bản theo symlink. Quyết định dùng logic hay vật lý phải dựa trên yêu cầu nghiệp vụ.

### Quoting và tên tệp bắt đầu bằng dấu `-`

~~~bash
base="/srv/app/current"
file="$base/data/input file.txt"

# Giữ đường dẫn chứa dấu cách thành một đối số.
cat -- "$file"

# Kiểm tra một thư mục đích trước khi chuyển vào.
if [[ -d "$base" ]]; then
  cd -P -- "$base" || exit 1
else
  printf 'Khong ton tai thu muc: %s\n' "$base" >&2
  exit 1
fi
~~~

`--` được hỗ trợ bởi nhiều công cụ để kết thúc danh sách tùy chọn, nhưng **không phải mọi CLI** đều hỗ trợ. Cú pháp `cd -P --` ở đây dành cho Bash. Giữ dữ liệu đường dẫn thành đối số tách biệt và tránh ghép chuỗi lệnh rồi `eval` giúp hạn chế lỗi quoting và rủi ro diễn giải dữ liệu như mã shell.

## 10. PowerShell và Windows: khái niệm tương đương nhưng công cụ khác

Trong PowerShell, các lệnh thường gặp để xem và xử lý đường dẫn:

~~~powershell
# Vị trí hiện tại do PowerShell theo dõi.
Get-Location

# Giữ một đường dẫn như dữ liệu nguyên văn, không mở rộng wildcard.
Get-Item -LiteralPath 'C:\Work\current'

# Phân giải đường dẫn đã tồn tại theo cơ chế PowerShell provider.
Resolve-Path -LiteralPath 'C:\Work\current'

# Ghép đường dẫn theo quy tắc provider.
Join-Path -Path 'C:\Work' -ChildPath 'current\logs'
~~~

**Không coi `Resolve-Path` là bản sao của `realpath -e`.** `Resolve-Path` giải quyết tên đường dẫn thông qua PowerShell provider và yêu cầu đối tượng đích tồn tại; nó **không phải lời cam kết tổng quát** rằng mọi symlink/junction trên toàn bộ chuỗi đường dẫn đã được theo đến đích cuối cùng theo cùng quy tắc của `pwd -P` hay GNU `realpath`.

Windows hỗ trợ **symbolic link** và **junction** (một số dạng reparse point) cho thư mục. Trên những bản PowerShell/FileSystem provider hỗ trợ thông tin liên kết, có thể quan sát:

~~~powershell
$item = Get-Item -LiteralPath 'C:\Work\current'
$item | Format-List FullName, LinkType, Target
~~~

`LinkType` và `Target` giúp nhận diện đối tượng là liên kết và xem thông tin đích trong những trường hợp được hỗ trợ. Giá trị `Target` **không nên mặc định** là đường dẫn canonical tuyệt đối của mọi thành phần. Cách kiểm tra sâu hơn tùy hệ điều hành, phiên bản PowerShell và API tệp đang dùng.

### Đừng nhầm đường dẫn của PowerShell provider với đường dẫn hệ thống tệp

PowerShell có thể thay đổi vị trí sang các **provider** khác, ví dụ registry `HKLM:\` trên Windows. Một đường dẫn như `HKLM:\Software` là đường dẫn provider, **không phải thư mục vật lý trên ổ đĩa**.

Ngoài ra, trên Windows còn có đường dẫn UNC, ký tự ổ đĩa và những quy tắc phân giải khác Unix. Hàm .NET như `System.IO.Path.GetFullPath` chủ yếu chuẩn hóa đường dẫn theo cú pháp và ngữ cảnh, **không tự đảm bảo** theo toàn bộ symlink. Với script đa nền tảng, hãy tách:

1. **Ghép đường dẫn:** `Join-Path`, hoặc API đường dẫn phù hợp.
2. **Kiểm tra tồn tại:** `Test-Path -LiteralPath` với kiểu mong đợi.
3. **Kiểm tra symlink/junction:** đọc metadata của FileSystem provider hoặc API hệ điều hành.
4. **Xác định đích thực tế:** chỉ khi thực sự cần, dùng API có hợp đồng phân giải liên kết rõ ràng.

### Ví dụ thao tác có kiểm tra trong PowerShell

~~~powershell
$projectPath = 'C:\Work\current'

if (-not (Test-Path -LiteralPath $projectPath -PathType Container)) {
    throw "Khong tim thay thu muc: $projectPath"
}

Set-Location -LiteralPath $projectPath
Write-Output ("Working location: " + (Get-Location).Path)

$config = Join-Path -Path (Get-Location).Path -ChildPath 'config\settings.json'
Write-Output "Config: $config"
~~~

Đoạn ví dụ tập trung vào **vị trí làm việc và ghép đường dẫn**, không khẳng định PowerShell đã cho kết quả vật lý tương đương với Bash `pwd -P`. Hãy kiểm tra symlink/junction riêng nếu ứng dụng cần phân giải đến đích.

## 11. Áp dụng vào triển khai và tự động hóa

### Tình huống A: đường dẫn `current` chuyển phiên bản

Một service đọc cấu hình từ `/srv/app/current/config/settings.yml`. Trong lúc triển khai, symlink `current` đổi từ `releases/v3` sang `releases/v4`.

Nếu script **cố ý** muốn đọc cấu hình của phiên bản đang được chọn tại lúc chạy, đường dẫn **logic** `/srv/app/current/...` có thể là giao diện ổn định. Nếu script cần kiểm tra hoặc đối chiếu nội dung của **phiên bản thực tế** đang chạy, việc ghi nhận đường dẫn vật lý tại thời điểm kiểm tra có ích hơn.

Tuy nhiên, một chương trình đã mở tệp hoặc đang giữ cwd vào thư mục bản cũ có thể tiếp tục tham chiếu đến đối tượng cũ dù liên kết đã chuyển sang bản mới. Đường dẫn và file handle không phải cùng một khái niệm. Không giả định cập nhật symlink sẽ tự động dịch chuyển cwd của tiến trình đang chạy.

### Tình huống B: lệnh hoạt động ở terminal nhưng thất bại trong CI

Script thực thi:

~~~bash
cat config/app.env
~~~

Trong terminal, cwd đang là thư mục dự án; trong CI, cwd có thể là thư mục khác nên file không được tìm thấy. Lỗi này trước hết liên quan đến **đường dẫn tương đối và cwd**, chưa đủ bằng chứng nói rằng symlink hay `PATH` hỏng.

Cách xử lý là xác định cơ sở đường dẫn rõ ràng, chẳng hạn biến `PROJECT_ROOT` do job cung cấp:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

: "${PROJECT_ROOT:?Can cung cap PROJECT_ROOT}"

if [[ ! -d "$PROJECT_ROOT" ]]; then
  printf 'PROJECT_ROOT khong phai thu muc: %s\n' "$PROJECT_ROOT" >&2
  exit 2
fi

project_root_physical=$(cd -P -- "$PROJECT_ROOT" && pwd -P)
config_file="$project_root_physical/config/app.env"

if [[ ! -f "$config_file" ]]; then
  printf 'Khong tim thay config: %s\n' "$config_file" >&2
  exit 2
fi

printf 'Config: %s\n' "$config_file"
~~~

Trong ví dụ này, script **chủ động chọn** đường dẫn vật lý của thư mục dự án tại lúc chạy. Nếu quy trình cần luôn theo symlink `current` ở thời điểm mở file, đường dẫn logic có thể phù hợp hơn. Không chọn `-P` một cách máy móc.

### Tình huống C: xác minh một thư mục thực sự tồn tại

Đừng chỉ kiểm tra một chuỗi có vẻ “đúng dạng”:

~~~bash
target="/srv/app/current/logs"

if [[ -d "$target" ]]; then
  physical=$(cd -P -- "$target" && pwd -P) || exit 1
  printf 'Dang lam viec voi: %s\n' "$physical"
else
  printf 'Khong co thu muc dich hop le: %s\n' "$target" >&2
  exit 1
fi
~~~

Kiểm tra này phù hợp cho nhiều kịch bản triển khai thông thường, nhưng kết quả chỉ đúng **tại thời điểm kiểm tra**. Nếu thư mục hoặc symlink có thể bị tác nhân khác thay đổi ngay sau đó, cần cơ chế đồng bộ hoặc API thao tác theo handle phù hợp thay vì tin tuyệt đối vào chuỗi `physical` đã ghi lại.

## 12. Các ngộ nhận và lỗi thường gặp

| Ngộ nhận / triệu chứng | Giải thích đúng | Cách kiểm tra |
| --- | --- | --- |
| “`pwd` và `pwd -P` khác nhau thì một lệnh bị lỗi.” | Hai lệnh có thể hiển thị cách biểu diễn logic và vật lý khác nhau. | So sánh `pwd -L`, `pwd -P`, metadata symlink. |
| “Đường dẫn tuyệt đối luôn là vật lý.” | Đường dẫn tuyệt đối vẫn có thể chứa symlink. | Xem thành phần liên kết và đích. |
| “`$PWD` luôn là kết quả của `realpath`.” | `PWD` thường là đường dẫn logic do shell giữ. | Dùng `pwd -P` nếu cần vị trí sau phân giải. |
| “`cd ..` và chương trình ngoài dùng `../..` luôn giống nhau.” | `cd -L` có thể dùng cách xử lý cha logic; chương trình ngoài phân giải đường dẫn qua cwd thực tế. | Thực hành ở mục 6 và 8. |
| “`readlink link` luôn trả về đường dẫn tuyệt đối.” | Đích symlink có thể là chuỗi tương đối; `readlink` thường chỉ đọc một cấp. | Kiểm tra cách tạo link và đường dẫn chứa nó. |
| “`realpath` chỉ sửa dấu `.` và `..`.” | Nhiều chế độ `realpath` còn phân giải symlink qua hệ thống tệp. | Đọc tài liệu phiên bản tiện ích. |
| “`Resolve-Path` chính là `pwd -P` của Windows.” | PowerShell provider có hợp đồng và loại đường dẫn khác; không mặc định phân giải toàn bộ reparse point. | Xem metadata link và API dùng thực tế. |
| “Có đường dẫn canonical là an toàn trước mọi thay đổi.” | Symlink có thể đổi giữa lúc kiểm tra và lúc sử dụng. | Xét đồng bộ và xử lý theo handle khi cần. |

## 13. Bài tập tự kiểm tra

### Bài 1 — Phân loại đường dẫn

Cho symlink `/opt/app/current -> releases/v5` và thư mục `/opt/app/releases/v5/logs`.

1. `/opt/app/current/logs` là đường dẫn tuyệt đối hay tương đối?
2. Nó là đường dẫn logic hay vật lý trong ví dụ này?
3. Khi ở thư mục đó qua `cd -L`, `pwd -P` có thể in gì?

**Đáp án tham khảo:** (1) tuyệt đối; (2) logic vì chứa tên symlink `current`; (3) `/opt/app/releases/v5/logs`, giả sử các thành phần đều tồn tại và không có liên kết khác ảnh hưởng.

### Bài 2 — Tính thư mục cha

Với cây thử nghiệm ở mục 6, giả sử `pwd -L` đang in `$demo_root/links/current/src`, còn `pwd -P` in `$demo_root/releases/v1/src`.

Hãy dự đoán `pwd -L` sau `cd -L ../..`, và `pwd -P` sau `cd -P ../..` khi khởi đầu từ cùng vị trí.

**Đáp án:** chế độ logic cho `$demo_root/links`; chế độ vật lý cho `$demo_root/releases`.

### Bài 3 — Đọc đích symlink

Một symlink tại `/home/lan/project/current` lưu chuỗi đích `../releases/v2`. Nó được phân giải tương đối với thư mục nào?

**Đáp án:** tương đối với **thư mục chứa symlink** `/home/lan/project`. Vì vậy liên kết có thể trỏ tới `/home/lan/releases/v2`, nếu những thành phần đó tồn tại; không lấy cwd hiện tại làm gốc của chuỗi `../releases/v2`.

### Bài 4 — Chọn đường dẫn cho script

Một công cụ backup cần chụp dữ liệu từ phiên bản ứng dụng **đang được liên kết `current` chọn tại thời điểm bắt đầu**. Một công cụ giám sát khác luôn cần đi theo `current` để thấy phiên bản mới sau khi triển khai. Công cụ nào nên ghi nhận đường dẫn vật lý một lần, công cụ nào có thể giữ đường dẫn logic?

**Gợi ý đáp án:** backup có thể phân giải và ghi nhận đích cụ thể tại lúc bắt đầu, phối hợp với cơ chế giữ trạng thái ổn định trong khi đọc; công cụ theo dõi phiên bản hiện hành có thể giữ đường dẫn logic. Cách chính xác còn tùy cách công cụ mở tệp, giữ file descriptor, đồng bộ với hoạt động triển khai và yêu cầu nhất quán dữ liệu.

## 14. Ghi nhớ

**Đường dẫn logic** mô tả cách shell và người dùng đi qua tên thư mục, kể cả symlink. **Đường dẫn vật lý** trong Bash mô tả cwd sau khi phân giải symlink bằng `pwd -P`. Cả hai có thể là đường dẫn tuyệt đối; khác biệt trở nên quan trọng khi `cd -L` hoặc `cd -P` xử lý `..` trong một đường dẫn chứa symlink.

Trong script, hãy chọn đường dẫn theo mục đích: dùng tên logic khi muốn theo liên kết ổn định như `current`; phân giải vật lý khi cần nhận diện đích tại thời điểm cụ thể. Luôn giữ ranh giới đối số bằng quoting, kiểm tra tồn tại/loại đối tượng, xác định cwd rõ ràng và không áp dụng nguyên cơ chế Bash sang PowerShell/Windows.
