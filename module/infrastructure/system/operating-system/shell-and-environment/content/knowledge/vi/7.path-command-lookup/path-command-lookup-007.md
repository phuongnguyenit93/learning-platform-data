# Bộ nhớ đệm vị trí lệnh của shell

Bạn vừa cài một công cụ mới, sửa liên kết tượng trưng đến bản phát hành mới hoặc thay đổi tệp thực thi, nhưng gõ tên lệnh trong Bash vẫn chạy phiên bản cũ hoặc báo không tìm thấy tệp. Một nguyên nhân cần kiểm tra là **bộ nhớ đệm vị trí lệnh (command hash table)** của shell: sau khi tìm thấy đường dẫn của một chương trình ngoài, Bash có thể ghi nhớ đường dẫn ấy để những lần gọi sau không cần quét lại mọi thư mục trong `PATH`.

Bài này thuộc chương **PATH và tìm lệnh** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Hiểu bộ nhớ đệm tìm lệnh giúp bạn chẩn đoán các tình huống “cài xong vẫn chạy bản cũ”, phân biệt alias/function/builtin với chương trình bên ngoài, dùng `hash` và `PATH` có chủ đích, đồng thời viết script tự động hóa dễ kiểm tra trong Bash và PowerShell.

> **Giới hạn phạm vi:** Những lệnh như `hash -t`, `hash -d`, `hash -r`, `hash -p` và `shopt -s checkhash` trong bài là cơ chế **Bash**. Zsh, POSIX `sh`, PowerShell và `cmd.exe` có quy tắc tìm lệnh hoặc cơ chế cache riêng. Không áp dụng thao tác xóa cache Bash cho mọi shell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả cách Bash tìm lệnh và vì sao nó ghi nhớ đường dẫn của **chương trình bên ngoài**.
- Phân biệt bộ nhớ đệm vị trí lệnh với **shell history**, **alias**, **function**, bộ đệm tệp của hệ điều hành và dữ liệu chạy của chương trình.
- Dùng `type`, `command -v`, `hash` và `PATH` để xác định chương trình thực sự được gọi.
- Kiểm tra, xóa một mục, xóa toàn bộ hoặc đặt trước một đường dẫn trong hash table bằng các tùy chọn của Bash.
- Giải thích điều gì xảy ra khi `PATH` thay đổi, khi tệp thực thi bị di chuyển hoặc symlink được cập nhật.
- Tái hiện và khắc phục lỗi stale command path trong một môi trường thử nghiệm độc lập.
- So sánh hướng chẩn đoán trong PowerShell/Windows và tránh nhầm lệnh `where` với công cụ tìm lệnh của Bash.

## 2. Trước khi có cache, shell phải tìm lệnh

Khi nhập:

~~~bash
git status --short
~~~

Bash không đơn giản lấy chuỗi `git` rồi giao nguyên cho hệ điều hành. Trước hết nó phải xác định **`git` là loại lệnh nào**.

Một mô hình khái quát cho lệnh thông thường:

1. Shell phân tích cú pháp dòng lệnh; alias có thể được mở rộng ngay khi **đọc** câu lệnh.
2. Nếu có cú pháp và tên phù hợp, shell có thể thực thi **function** đã định nghĩa.
3. Shell kiểm tra **builtin** phù hợp, ví dụ `cd`, `export`, `hash`, `printf`.
4. Nếu cần chạy chương trình bên ngoài bằng tên **không có dấu `/`**, Bash dùng các quy tắc tìm kiếm liên quan `PATH`, và khi hashing bật có thể dùng **đường dẫn đã ghi nhớ**.
5. Shell tạo hoặc thay thế ngữ cảnh tiến trình phù hợp và truyền đối số cho chương trình được chọn.

Thứ tự này là cách nhìn học tập về Bash thông thường; từ khóa dành riêng, shell function, alias, tắt builtin, lệnh gọi rõ đường dẫn và các tùy chọn shell có những quy tắc chi tiết hơn. Đừng suy rằng mọi từ đầu dòng đều buộc shell phải quét `PATH`.

**`PATH`** là biến môi trường thường chứa danh sách thư mục để tìm chương trình, phân cách bằng dấu `:` trên Unix:

~~~bash
printf '%s\n' "$PATH"
~~~

Ví dụ minh họa:

~~~text
/home/lan/.local/bin:/usr/local/bin:/usr/bin:/bin
~~~

Khi tìm lệnh ngoài tên `mytool`, Bash có thể thử các vị trí theo thứ tự thư mục trong `PATH`. Mục đầu tiên đủ điều kiện thường quyết định chương trình được chạy.

### Điều gì được ghi vào cache?

Với chương trình ngoài, cache của Bash chủ yếu ánh xạ:

~~~text
Tên lệnh          Đường dẫn tìm được
-----------------------------------------------
git               /usr/bin/git
python3           /usr/local/bin/python3
mytool            /home/lan/.local/bin/mytool
~~~

Đây là **đường dẫn tới chương trình**, không phải bản sao của file thực thi, không phải output của `git` và cũng không phải PID của một tiến trình đang chạy.

## 3. Bộ nhớ đệm lệnh là gì và giúp ích thế nào?

Nếu mỗi lần gọi `git` đều phải quét nhiều thư mục trong `PATH`, shell sẽ lặp lại quá trình tìm kiếm dù vị trí chương trình ít thay đổi. **Command hashing** là một tối ưu hóa: sau lần tìm thấy đầu tiên, shell có thể giữ tên và đường dẫn tìm được để tra cứu nhanh trong những lần tiếp theo.

~~~mermaid
flowchart TD
    A["Bash nhận lệnh ngoài theo tên: mytool"] --> B{"Có mục hợp lệ trong hash table?"}
    B -->|Có| C["Dùng đường dẫn đã ghi nhớ"]
    B -->|Không| D["Tìm qua các thư mục PATH"]
    D --> E{"Có chương trình phù hợp?"}
    E -->|Có| F["Có thể lưu tên → đường dẫn vào hash table"]
    E -->|Không| G["Báo không tìm thấy lệnh / xử lý theo cấu hình"]
    C --> H["Thử khởi chạy chương trình"]
    F --> H
~~~

Trong Bash, command hashing được bật mặc định ở cấu hình thông thường. Có thể xem trạng thái qua tùy chọn `hashall` (cờ `-h` của `set`):

~~~bash
set -o | grep '^hashall'
~~~

Nếu thấy `hashall on`, tính năng ghi nhớ vị trí chương trình đang được bật. Đừng nhầm `hashall` với hàm băm mật mã hoặc `git hash-object`: ở đây “hash” là cấu trúc dữ liệu dùng để tra tên chương trình.

**Bộ nhớ đệm chỉ thuộc phiên shell tương ứng.** Hai terminal đang chạy hai tiến trình Bash khác nhau có thể lưu các mục khác nhau. Một lần xóa hash table trong shell này không tự xóa bảng của mọi shell khác, không làm thay đổi `PATH` và không sửa file thực thi trên đĩa.

## 4. Kiểm tra lệnh là alias, function, builtin hay file

Trước khi nghi cache bị lỗi, hãy xác định **loại lệnh**. Trong Bash:

~~~bash
type -a git
type -a cd
type -a python3

command -v git
command -V git
~~~

| Công cụ | Câu hỏi nó giúp trả lời |
| --- | --- |
| `type -a NAME` | Những cách Bash nhận diện `NAME`: alias, function, builtin, file theo các vị trí tìm được |
| `type NAME` | Cách Bash phân loại lệnh ở trạng thái hiện tại; có thể cho biết đường dẫn đang hashed |
| `command -v NAME` | Cách shell nhận diện lệnh; hữu ích cho kiểm tra khả dụng nhưng có thể phản ánh alias, function, builtin hay hash |
| `command -V NAME` | Mô tả chi tiết hơn cách nhận diện lệnh |
| `hash -t NAME` | In **đường dẫn đang được lưu** cho tên `NAME` trong bảng hash của Bash, nếu có |

Ví dụ:

~~~bash
type -a git
hash -t git
~~~

Nếu `hash -t git` báo không có mục, điều đó **không tự khẳng định** Git chưa được cài hoặc không có trong `PATH`. Có thể Bash chưa chạy lệnh, mục đã được xóa, hashing đang tắt, hoặc lệnh được tìm theo một cơ chế khác.

### Vì sao `which` không phải câu trả lời cuối cùng?

Trên nhiều hệ Unix, `which git` là một chương trình riêng tìm đường dẫn theo môi trường của nó. Nó có thể **không hiểu** alias, function hay hash table nội bộ của Bash. Vì vậy:

~~~bash
which git
type -a git
hash -t git
~~~

có thể hiển thị thông tin khác nhau mà không có lỗi hệ thống. Khi mục tiêu là “**Bash hiện tại sẽ chạy lệnh gì?**”, các builtin như `type` và `command -V` thường phản ánh trạng thái của Bash tốt hơn `which`.

## 5. Lệnh `hash` của Bash

Bash cung cấp builtin `hash` để xem và quản lý bộ nhớ đệm vị trí lệnh.

### Xem toàn bộ các mục đang lưu

~~~bash
hash
~~~

Không có đối số, `hash` thường hiển thị các đường dẫn chương trình đang được ghi nhớ, kèm số lần sử dụng theo dạng Bash trình bày. Nếu bảng chưa có mục nào, Bash có thể thông báo bảng rỗng. Đầu ra cụ thể phụ thuộc phiên và phiên bản.

### Xem vị trí đã lưu của một tên

~~~bash
hash -t git
~~~

`hash -t NAME` hiển thị đường dẫn gắn với một mục **đã tồn tại trong bảng**. Nó không phải một câu lệnh đảm bảo quét `PATH` từ đầu.

### Chủ động thêm vị trí bằng tìm kiếm lệnh

~~~bash
hash git
hash -t git
~~~

`hash git` yêu cầu Bash ghi nhớ đường dẫn tìm được theo các quy tắc hiện hành. Điều này có ích khi muốn quan sát trạng thái cache ngay cả trước lần thực thi Git trong phiên.

### Xóa một mục

~~~bash
hash -d git
~~~

`hash -d NAME` xóa mục `NAME` khỏi bảng. Nếu không có mục đó, lệnh có thể trả trạng thái lỗi. Sau khi xóa, một lần gọi Git theo tên có thể phải tìm lại đường dẫn trong `PATH`.

### Xóa toàn bộ bảng vị trí

~~~bash
hash -r
~~~

`hash -r` **quên các vị trí chương trình đã ghi nhớ trong Bash hiện tại**. Nó không xóa lịch sử câu lệnh, không thay `PATH`, không cài lại chương trình và không xóa cache của các terminal khác.

### Gắn một tên với đường dẫn do bạn chỉ định

~~~bash
hash -p /opt/tools/mytool mytool
hash -t mytool
~~~

`hash -p PATHNAME NAME` thêm mapping theo đường dẫn do bạn cung cấp mà **không cần Bash tự tìm theo thứ tự `PATH`**. Đây là công cụ chẩn đoán và điều khiển có chủ ý; có thể khiến một tên lệnh chạy đường dẫn khác đường dẫn đầu tiên trong `PATH`. Không dùng để “sửa nhanh” không rõ nguồn gốc, đặc biệt với lệnh nhạy cảm.

| Câu lệnh | Ý nghĩa |
| --- | --- |
| `hash` | Liệt kê mục đã ghi |
| `hash git` | Tìm và ghi vị trí của Git |
| `hash -t git` | Xem đường dẫn đang ghi cho Git |
| `hash -d git` | Bỏ riêng mục Git |
| `hash -r` | Xóa toàn bộ mapping đã ghi |
| `hash -p /path/tool tool` | Đặt mapping `tool` tới đường dẫn chọn trước |

## 6. Điều gì xảy ra khi `PATH` thay đổi?

Với Bash, **thay đổi giá trị biến `PATH` sẽ làm Bash xóa các đường dẫn đã hash**. Vì vậy mô tả “cứ chỉnh PATH là phải chạy `hash -r`” **không đúng như một quy tắc bắt buộc của Bash**.

Ví dụ:

~~~bash
PATH="$HOME/.local/bin:$PATH"
export PATH
~~~

Bash bình thường sẽ cập nhật PATH, đồng thời làm mới bảng hash đường dẫn khi nhận thấy giá trị PATH thay đổi. Lần gọi tên chương trình tiếp theo có thể được tìm theo thứ tự mới.

Nhưng cần tách các tình huống:

1. **PATH thay đổi:** Bash thường tự xóa hash table; nhiều lỗi còn lại có thể là PATH sai, lệnh không tồn tại hoặc chương trình khác cùng tên đứng trước.
2. **File thực thi trong thư mục PATH bị di chuyển/xóa:** `PATH` không nhất thiết đổi, nên mapping cũ có thể không còn phù hợp.
3. **Cập nhật symlink tại cùng đường dẫn đã hash:** cache vẫn lưu **đường dẫn**, nhưng đích mà đường dẫn đó trỏ đến có thể đã thay đổi; `hash -r` không có nghĩa nó khôi phục phiên bản cũ.
4. **Chương trình ngoài bị sửa nội dung tại cùng đường dẫn:** cache vẫn đúng về mặt tên đường dẫn; vấn đề có thể nằm ở bản thân file hoặc runtime.
5. **Alias hoặc function có cùng tên:** ưu tiên nhận diện alias/function có thể khiến việc xóa bảng hash **không liên quan đến lệnh được gọi**.

Khi một lệnh vẫn chạy sai phiên bản sau khi sửa PATH, hãy kiểm tra cả thứ tự thư mục và lớp alias/function, đừng chỉ lặp lại `hash -r`.

### Thư mục hiện tại trong PATH

Trên Bash/Unix, đặt thành phần rỗng hoặc `.` vào PATH có thể khiến shell tìm chương trình trong **thư mục hiện hành**. Điều này gây rủi ro khi bạn `cd` vào thư mục không đáng tin cậy rồi gọi một tên lệnh phổ biến.

Không tự động thêm `.` vào PATH, đặc biệt gần đầu danh sách. Dùng `./script.sh` khi muốn **chủ động** chạy một tệp trong thư mục hiện tại, và bảo đảm file đó đáng tin cậy.

## 7. Khi mapping cũ gây lỗi: `hash -r` và `checkhash`

Giả sử Bash từng lưu:

~~~text
mytool -> /opt/app/old/bin/mytool
~~~

Sau đó bản cũ bị xóa, bản mới nằm ở `/opt/app/new/bin/mytool`, cả hai thư mục vẫn có mặt trong `PATH`. Khi `PATH` **không thay đổi**, Bash có thể thử dùng đường dẫn cũ trong hash table, dẫn đến lỗi dù bản mới có thể tìm thấy ở thư mục phía sau.

Cách chẩn đoán:

~~~bash
type -a mytool
hash -t mytool
printf '%s\n' "$PATH"
~~~

Nếu xác nhận mapping không còn phù hợp, có thể bỏ riêng mục:

~~~bash
hash -d mytool
mytool --version
~~~

Hoặc quên toàn bộ:

~~~bash
hash -r
mytool --version
~~~

**Những lệnh này không đảm bảo sửa mọi lỗi.** Nếu bản mới không có quyền thực thi, `PATH` không chứa thư mục đúng, hoặc alias/function chiếm tên, vấn đề sẽ tiếp tục. Khi cần xác định đích cụ thể, gọi chương trình bằng **đường dẫn tuyệt đối đã kiểm chứng**.

### Tùy chọn `checkhash`

Bash có một tùy chọn shell:

~~~bash
shopt -s checkhash
~~~

Khi bật, Bash **kiểm tra một đường dẫn được tìm trong hash table có còn tồn tại hay không** trước khi thử thực thi. Nếu file đã hash không còn tồn tại, Bash có thể thực hiện tìm kiếm bình thường theo PATH.

Kiểm tra trạng thái:

~~~bash
shopt -p checkhash
~~~

Cần nhớ:

- `checkhash` giúp xử lý **đường dẫn đã hash không còn tồn tại**.
- Nó không đảm bảo phát hiện **phiên bản mới nằm ở thư mục được ưu tiên hơn** nếu đường dẫn cũ vẫn tồn tại.
- Nó không kiểm tra chữ ký, độ tin cậy hay kết quả thực thi của chương trình.
- Tùy chọn này tác động đến **phiên Bash đang đặt nó**, không tự thay đổi mọi phiên shell.

## 8. Bài thực hành có thể lặp lại trong thư mục tạm

Bài sau dành cho **Bash trên hệ Unix-like** có `mktemp`, `mkdir`, `chmod` và `mv`. Nó tạo hai chương trình nhỏ cùng tên trong thư mục thử nghiệm riêng và không sửa file cấu hình người dùng.

### Bước 1: Tạo hai phiên bản công cụ

~~~bash
lab_root=$(mktemp -d) || exit 1

mkdir -p "$lab_root/first" "$lab_root/second" || exit 1

printf '#!/bin/sh\nprintf "from-first\\n"\n' > "$lab_root/first/demo-cache"
printf '#!/bin/sh\nprintf "from-second\\n"\n' > "$lab_root/second/demo-cache"

chmod +x "$lab_root/first/demo-cache" "$lab_root/second/demo-cache"

printf 'Thu muc lab: %s\n' "$lab_root"
~~~

Mỗi tệp có tên `demo-cache` và in một dòng ngắn. Tệp ở thư mục `first` được ưu tiên khi thư mục này đứng trước `second` trong PATH.

### Bước 2: Chạy trong subshell để không đổi PATH của phiên chính

~~~bash
(
  PATH="$lab_root/first:$lab_root/second:$PATH"
  export PATH
  hash -r

  printf 'Chay lan dau: '
  demo-cache

  printf 'Bash da ghi nho: '
  hash -t demo-cache

  printf 'Cac vi tri duoc tim thay:\n'
  type -a demo-cache
)
~~~

Kỳ vọng thường thấy:

~~~text
Chay lan dau: from-first
Bash da ghi nho: /tmp/.../first/demo-cache
Cac vi tri duoc tim thay:
demo-cache is /tmp/.../first/demo-cache
demo-cache is /tmp/.../second/demo-cache
~~~

Đường dẫn `/tmp/...` là minh họa; `mktemp` có thể sử dụng một thư mục tạm khác. Dấu `( ... )` dùng subshell environment nên thay đổi PATH và bảng hash trong khối không ảnh hưởng phiên Bash cha.

### Bước 3: Mô phỏng đường dẫn cache trở nên cũ

~~~bash
(
  PATH="$lab_root/first:$lab_root/second:$PATH"
  export PATH
  hash -r

  demo-cache
  hash -t demo-cache

  mv "$lab_root/first/demo-cache" "$lab_root/first/demo-cache.off"

  printf 'Sau khi doi ten file (PATH khong doi):\n'
  demo-cache
  printf 'Trang thai lan goi: %s\n' "$?"

  printf 'Xoa hash va thu lai:\n'
  hash -r
  demo-cache
)
~~~

Tại thời điểm `mv`, đường dẫn đã hash trỏ tới file không còn tên cũ. Trong cấu hình Bash thông thường khi `checkhash` không bật, lời gọi tiếp theo **có thể thất bại** vì Bash thử đường dẫn cũ. Sau `hash -r`, Bash tìm lại tên `demo-cache` trong PATH và có thể chạy bản `second`.

**Lưu ý cách đo:** không dựa hoàn toàn vào dòng lỗi cụ thể vì nó có thể khác nhau giữa hệ thống. Hãy quan sát cả **mã thoát**, kết quả `hash -t` và thứ tự PATH. Nếu `checkhash` đã bật, Bash có thể tự tìm bản còn tồn tại mà không lỗi ở bước thử.

### Bước 4: Quan sát việc đổi PATH làm mới cache

~~~bash
(
  PATH="$lab_root/second:$PATH"
  export PATH
  hash -r

  demo-cache
  hash -t demo-cache

  # Đổi PATH; Bash sẽ xóa bảng hash đã ghi trước đó.
  PATH="$lab_root/first:$lab_root/second:$PATH"
  type -a demo-cache
)
~~~

Ở giai đoạn này tệp `first/demo-cache` đã được đổi tên thành `demo-cache.off` từ bài trước, nên nó **không còn là ứng viên thực thi** theo tên cũ. Ví dụ vẫn cho thấy thao tác thay đổi PATH không phụ thuộc việc `first` có tệp hợp lệ; nếu muốn quan sát bản `first` được ưu tiên trở lại, đổi tên tệp trong thư mục thử nghiệm về `demo-cache` trước khi thực hiện bước này.

Khi hoàn thành, xem lại chính xác `lab_root` rồi mới xóa thư mục thử nghiệm, tránh xóa một đường dẫn do nhập nhầm. Bài này không cần thay đổi `~/.bashrc`, `~/.bash_profile` hoặc PATH hệ thống.

## 9. Hash table khác shell history, alias và cache của hệ điều hành

Các khái niệm đều có thể được gọi chung là “bộ nhớ đệm”, nhưng lưu **những thứ khác nhau**.

| Cơ chế | Dữ liệu lưu | Điều chỉnh |
| --- | --- | --- |
| **Bash command hash table** | Tên lệnh → đường dẫn chương trình ngoài | `hash`, `hash -d`, `hash -r` |
| **Shell history** | Các dòng lệnh đã nhập | `history` và cấu hình lịch sử shell |
| **Alias** | Một chuỗi thay thế khi shell đọc lệnh | `alias`, `unalias` |
| **Shell function** | Logic lệnh định nghĩa bằng ngôn ngữ shell | `declare -f`, `unset -f` |
| **OS filesystem cache** | Dữ liệu/metadata tệp theo cơ chế hệ điều hành | Không được quản lý bằng `hash -r` |
| **Cache của ứng dụng** | Dữ liệu tải về, kết quả tính toán, trạng thái riêng | Tùy chương trình |

Ví dụ:

~~~bash
alias git='echo alias-git'
git status
hash -r
git status
~~~

Nếu alias có hiệu lực trong ngữ cảnh hiện tại, lệnh `git` vẫn bị alias thay thế ngay cả sau `hash -r`, vì alias thuộc **một lớp khác**. Trong script Bash không tương tác, mở rộng alias thường **không được bật** theo mặc định; bài này dùng ví dụ để nhận diện sự khác biệt, không khuyên dựa vào alias cho automation.

Khi cần gọi một chương trình ngoài một cách rõ ràng, có thể dùng **đường dẫn tuyệt đối** phù hợp:

~~~bash
/usr/bin/git --version
~~~

Đường dẫn này chỉ đúng trên máy có Git tại `/usr/bin/git`. Nó bỏ qua quá trình tìm tên qua PATH, nhưng không thay thế kiểm tra quyền thực thi, symlink và tính đúng đắn của file đó.

## 10. Bash có thể tắt cơ chế hash hay không?

Bash cho phép điều khiển `hashall`:

~~~bash
set -o hashall   # Bật command hashing
set +o hashall   # Tắt command hashing
~~~

Cũng có thể dùng dạng ngắn:

~~~bash
set -h   # Bật
set +h   # Tắt
~~~

Khi tắt hashing, Bash không dùng việc ghi nhớ pathname theo cơ chế này như lúc bật. Cách điều khiển này phục vụ chẩn đoán hoặc môi trường đặc biệt; thông thường **không cần tắt** để chạy CLI hằng ngày.

Nếu muốn thử mà không ảnh hưởng phiên hiện tại:

~~~bash
(
  set +h
  set -o | grep '^hashall'
)
~~~

**Không dùng `set +h` như cách khắc phục mặc định cho mọi trường hợp lệnh cũ.** Trước hết hãy xác minh bản chất lệnh và đường dẫn; nếu nguyên nhân chỉ là mapping stale, `hash -d NAME` hoặc `hash -r` thường là thao tác phù hợp hơn.

## 11. Khi lệnh bắt đầu bằng đường dẫn, cơ chế tìm khác đi

Bash có cách xử lý khác nhau giữa **tên trần** và **tên chứa dấu `/`**:

~~~bash
mytool
./mytool
/usr/local/bin/mytool
~~~

- `mytool`: shell tìm theo các cơ chế nhận diện lệnh, sau đó có thể dùng PATH/hash để tìm **chương trình ngoài**.
- `./mytool`: đường dẫn tương đối **đã nêu rõ**, không yêu cầu quét PATH để xác định `mytool`.
- `/usr/local/bin/mytool`: đường dẫn tuyệt đối **đã nêu rõ**, cũng không yêu cầu quét PATH để tìm tên.

Nếu `hash -r` không thay đổi kết quả khi bạn chạy `./mytool`, điều đó là bình thường: câu lệnh đã chỉ rõ **đường dẫn**, không phụ thuộc bảng mapping của tên `mytool`.

Tương tự, shebang như:

~~~bash
#!/usr/bin/env bash
~~~

sử dụng cơ chế khác: hệ điều hành chạy chương trình `/usr/bin/env` đã chỉ rõ, sau đó chương trình `env` tìm `bash` theo môi trường PATH của nó. Việc xóa hash table của **shell đang gọi** không trực tiếp điều khiển logic tìm `bash` bên trong tiến trình `env`.

## 12. PowerShell và Windows tìm lệnh thế nào?

PowerShell cung cấp cơ chế **command discovery** với các loại lệnh như alias, function, cmdlet, script và ứng dụng native. Việc chẩn đoán nên bắt đầu bằng:

~~~powershell
Get-Command git
Get-Command git -All
Get-Command python -All

$env:PATH
$PSVersionTable.PSVersion
~~~

`Get-Command -All` giúp liệt kê nhiều ứng viên phù hợp theo cơ chế của PowerShell, hữu ích khi có nhiều tên trùng nhau. Trên Windows, ứng dụng cũng có thể được tìm theo các quy tắc phần mở rộng thực thi, trong đó có biến `PATHEXT`.

PowerShell **không sử dụng cùng giao diện `hash -t`/`hash -r` của Bash**. Có thể có các cơ chế lưu tạm nội bộ phục vụ nhận diện lệnh tùy phiên bản/host, nhưng khi kiểm tra hãy dựa vào `Get-Command`, `$env:PATH`, loại lệnh và môi trường chạy, không giả định lệnh Bash là cách xóa cache tương ứng.

### `where` và `Where-Object` là hai thứ khác nhau

Trong **PowerShell trên Windows**:

~~~powershell
Get-Command git -All
where.exe git
~~~

`where.exe` là tiện ích Windows tìm tệp theo đường tìm kiếm của hệ thống. Gõ `where` không kèm `.exe` bên trong PowerShell có thể gọi **alias của `Where-Object`**, không phải tiện ích tìm executable. Vì vậy dùng `where.exe` khi bạn thực sự muốn tiện ích Windows.

Trong **Command Prompt (`cmd.exe`)**:

~~~bat
where git
echo %PATH%
echo %PATHEXT%
~~~

`cmd.exe` có quy tắc tra tên lệnh, thư mục hiện hành và phần mở rộng thực thi khác Bash. Kết quả của `where.exe` cũng không cho biết PowerShell có alias, function hay cmdlet cùng tên nào đang được ưu tiên.

### Thay PATH trong PowerShell

~~~powershell
$sep = [System.IO.Path]::PathSeparator
$env:PATH = 'C:\Tools' + $sep + $env:PATH
Get-Command mytool -All
~~~

Ví dụ dùng `C:\Tools` dành cho Windows; trên Linux/macOS dùng thư mục phù hợp, chẳng hạn `/opt/tools`. Khi thay PATH, đừng ghi đè các thư mục hệ thống cần thiết. Nếu vẫn chạy sai công cụ, hãy kiểm tra alias/function, phiên PowerShell đang dùng, phần mở rộng, tên file và quyền thực thi.

## 13. Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục |
| --- | --- | --- |
| Cài bản mới nhưng tên lệnh vẫn chạy bản cũ | Đường dẫn cũ nằm trước trong PATH; cache chứa đường dẫn cũ; alias/function | `type -a`, `hash -t`, so thứ tự PATH, xóa mapping nếu stale |
| Đổi PATH nhưng lệnh vẫn sai | Có nhiều bản; alias/function; cấu hình PATH khác shell; đường dẫn mới không hợp lệ | Xác minh `PATH` **trong chính shell**, `type -a`, đường dẫn tuyệt đối |
| `hash -t NAME` báo không có entry | Lệnh chưa được hash, cache đã xóa hoặc hashing tắt | `type -a NAME`, `hash NAME` nếu muốn chủ động ghi |
| Moved/deleted executable gây “No such file” | Mapping trỏ đường dẫn không còn tồn tại | `hash -d NAME` hoặc `hash -r`, sau đó tìm lại |
| Xóa hash nhưng alias vẫn chạy | Alias được mở rộng trước bước tìm chương trình ngoài | `type -a`, `alias`, điều chỉnh alias |
| Script CI chạy bản khác terminal | PATH, biến môi trường, loại shell hoặc tài khoản khác | Log đường dẫn chương trình đã chọn, PATH và shell CI |
| `which git` khác `type -a git` | `which` có thể không thấy alias/function/hash của Bash | Xác định câu hỏi bạn đang kiểm tra; ưu tiên builtin shell |
| Đường dẫn đã hash vẫn đúng nhưng hành vi thay đổi | File/symlink phía dưới đổi hoặc cấu hình chương trình khác | Kiểm tra bản thực tế, đích symlink, quyền và phiên bản |
| PowerShell `where git` không liệt kê file | `where` là alias của `Where-Object` | Dùng `where.exe git` hoặc `Get-Command git -All` |
| `hash -r` ở script con không sửa terminal cha | Mỗi tiến trình shell có bảng riêng | Chạy tại shell cần xử lý; hoặc sửa nguyên nhân PATH/launcher |

### Quy trình chẩn đoán nhanh trong Bash

~~~bash
# 1. Đang nhận diện mytool dưới dạng nào?
type -a mytool

# 2. Shell hiện tại đang dùng PATH nào?
printf '%s\n' "$PATH"

# 3. Có mapping nào trong bảng hash không?
hash -t mytool

# 4. Nếu xác định mapping cũ không phù hợp:
hash -d mytool

# 5. Gọi lại và kiểm tra kết quả bằng version/status.
mytool --version
printf 'exit=%s\n' "$?"
~~~

Đây là **mẫu chẩn đoán**, không phải script luôn chạy thành công trên máy chưa có `mytool`. Một số lệnh kiểm tra ở bước 1 hoặc 3 có thể trả mã khác 0 khi lệnh hay mapping không tồn tại; trong script bật `set -e` cần xử lý những kết quả dự kiến đó như điều kiện, không để script thoát đột ngột.

## 14. Lưu ý bảo mật và tính tái lập

Bộ nhớ đệm giúp tăng hiệu năng, nhưng sự đúng đắn của lệnh còn phụ thuộc **đường dẫn được chọn** và **nguồn gốc file thực thi**:

- Không thêm thư mục có thể bị người khác sửa vào đầu `PATH` của công việc có đặc quyền. Một chương trình trùng tên có thể được chọn trước bản đáng tin cậy.
- Không dùng `hash -p` để ghim lệnh hệ thống vào một đường dẫn chưa kiểm tra. Mapping đó có thể thay đổi kết quả thực thi ngay cả khi PATH trông hợp lý.
- Với script CI hoặc triển khai, kiểm tra **đường dẫn chương trình** và **phiên bản** cần thiết trước khi chạy tác vụ quan trọng.
- Trong môi trường có nhiều shell hoặc container, điều chỉnh cache của shell này không sửa môi trường của các tiến trình khác.
- Cần phân biệt cache **đường dẫn** với nội dung thực thi. Một symlink tại đúng pathname có thể trỏ sang bản khác mà mục hash không đổi.

Một mẫu kiểm tra độc lập đối với một đường dẫn được cung cấp rõ ràng:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

tool=/opt/tools/mytool

if [[ ! -x "$tool" ]]; then
  printf 'Chuong trinh khong ton tai hoac khong the thuc thi: %s\n' "$tool" >&2
  exit 127
fi

"$tool" --version
~~~

Đường dẫn `/opt/tools/mytool` là ví dụ; cần thay bằng đường dẫn thực tế. Chọn một đường dẫn cố định phù hợp khi môi trường triển khai yêu cầu phiên bản cụ thể; nếu muốn theo cơ chế PATH, hãy kiểm tra PATH và thứ tự ưu tiên một cách rõ ràng.

## 15. Bài tập tự kiểm tra

### Bài 1 — Cái gì được lưu?

**Câu hỏi:** Sau khi chạy `git status` trong Bash, bảng `hash` lưu bản sao của Git, kết quả status, hay pathname tới Git?

**Đáp án:** Chủ yếu lưu **tên lệnh → pathname được tìm thấy** cho chương trình ngoài. Nó không lưu bản sao file, PID hay output của Git.

### Bài 2 — Hai terminal có chung cache không?

**Câu hỏi:** Bạn chạy `hash -r` ở terminal A, trong khi terminal B vẫn có Bash riêng. B có tự quên toàn bộ mục đang hash không?

**Đáp án:** Không. Command hash table là trạng thái của **từng tiến trình shell**. Các shell có thể được mở với PATH khác nhau hoặc lưu những mapping khác nhau.

### Bài 3 — Khi thay PATH có cần `hash -r`?

**Câu hỏi:** Trong Bash bình thường, bạn thực hiện `PATH="/opt/new/bin:$PATH"`. Bảng pathname đã hash cũ có tiếp tục được giữ nguyên mặc định không?

**Đáp án:** Khi PATH thay đổi, Bash thông thường **xóa các pathname đã hash**. Vấn đề còn lại có thể do bản khác đứng trước, alias/function, PATH sai hoặc file không thực thi được. `hash -r` có thể dùng để chẩn đoán, nhưng không phải bước luôn bắt buộc sau một phép thay PATH.

### Bài 4 — Khi nào `hash -r` không giúp?

**Câu hỏi:** `type -a mytool` cho thấy `mytool is aliased to 'echo test'`. Bạn chạy `hash -r` rồi tiếp tục gõ `mytool`. Vì sao alias vẫn được dùng?

**Đáp án:** Vì alias là cơ chế **mở rộng cú pháp của shell**, khác bảng cache đường dẫn chương trình ngoài. Phải điều chỉnh alias hoặc gọi đúng pathname tới chương trình thay vì chỉ xóa hash table.

### Bài 5 — Khắc phục đường dẫn không tồn tại

**Câu hỏi:** Bash lưu `tool -> /opt/old/tool`. File ở `/opt/old/tool` bị xóa, bản tại `/opt/new/tool` vẫn còn trong PATH. Nêu hai cách xử lý dựa trên cơ chế Bash.

**Đáp án:** Có thể chạy `hash -d tool` để xóa một mapping hoặc `hash -r` để xóa toàn bộ bảng; sau đó Bash tìm tên lệnh mới qua PATH. Nếu bật `checkhash`, Bash có thể kiểm tra đường dẫn cũ và tìm lại khi file không tồn tại. Cần xác minh `PATH` chứa `/opt/new` và file thực sự thực thi được.

### Bài 6 — Bash và PowerShell

**Câu hỏi:** Trong PowerShell trên Windows, `where git` cho kết quả không như mong đợi. Nên dùng công cụ nào để xác định ứng dụng native theo PATH và xem PowerShell có loại lệnh trùng tên không?

**Đáp án:** Dùng `where.exe git` để gọi tiện ích Windows và `Get-Command git -All` để xem command discovery của PowerShell. Không coi `hash -r` của Bash là thao tác chung cho PowerShell.

## 16. Ghi nhớ

**Bộ nhớ đệm vị trí lệnh** của Bash ghi nhớ **đường dẫn đã tìm thấy cho chương trình ngoài**, giúp tránh tìm lặp trong PATH. Khi PATH đổi, Bash thường xóa bảng hash; khi file bị di chuyển/xóa mà PATH không đổi, mapping đã lưu có thể không còn phù hợp. `hash -t` giúp kiểm tra, `hash -d` xóa một tên, `hash -r` xóa toàn bộ, còn `shopt -s checkhash` hỗ trợ xác minh đường dẫn đã hash còn tồn tại.

Để xử lý lỗi, hãy phân biệt **alias/function/builtin** với **chương trình ngoài**, kiểm tra `PATH` và vị trí thật của executable, rồi mới quyết định có cần thay hash table không. Trong PowerShell/Windows, dùng `Get-Command`, `where.exe` và cơ chế tìm lệnh của chính môi trường đó. Những thói quen này giúp script có thể dự đoán kết quả, giải thích được sự khác biệt giữa phiên terminal/CI và tự động hóa an toàn.
