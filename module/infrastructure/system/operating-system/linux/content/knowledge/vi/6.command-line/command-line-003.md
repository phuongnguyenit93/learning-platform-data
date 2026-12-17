# Đường dẫn tuyệt đối, đường dẫn tương đối và thư mục làm việc

## Mục tiêu bài học

Khi thao tác trên Ubuntu bằng dòng lệnh, cùng một tên `config/app.conf` có thể trỏ đến những tệp khác nhau tùy nơi bạn đang đứng. Muốn đọc đúng cấu hình, sao chép đúng tệp hoặc chạy đúng chương trình, bạn cần biết đường dẫn được diễn giải từ đâu.

Sau bài học, bạn có thể:

- Nhận diện đường dẫn tuyệt đối và đường dẫn tương đối.
- Xác định thư mục làm việc bằng `pwd`, thay đổi nó bằng `cd` và kiểm chứng kết quả.
- Sử dụng đúng `/`, `.`, `..`, `~`, `$HOME` và `cd -`.
- Viết đường dẫn có khoảng trắng mà không làm shell tách thành nhiều đối số.
- Giải thích vì sao một lệnh chạy được ở terminal này nhưng thất bại ở terminal khác.
- Thực hành đọc đường dẫn trong một cây thư mục riêng, không cần quyền quản trị.

Bài học dùng Bash, shell thường gặp trên Ubuntu. Những ví dụ trong `/home/linh` dùng để giải thích; không giả định máy của bạn có tài khoản tên `linh`. Phần thực hành tạo đường dẫn riêng và dùng biến để giữ đúng vị trí đó.

## 1. Một đường dẫn là cách xác định vị trí trong cây thư mục

Linux tổ chức hệ thống tệp theo cây bắt đầu tại thư mục gốc `/`. Các thành phần trong đường dẫn được ngăn bằng dấu `/`.

Ví dụ:

```text
/home/linh/projects/web/config/app.conf
```

Có thể đọc lần lượt từ trái sang phải:

```text
/
└── home
    └── linh
        └── projects
            └── web
                └── config
                    └── app.conf
```

Trong ví dụ này, `app.conf` là tên tệp; các thành phần đứng trước dẫn đến thư mục chứa nó. Tên có dấu chấm không tự chứng minh một đối tượng là tệp thường: thư mục cũng có thể có tên chứa dấu chấm. Dùng công cụ như `ls -ld` để kiểm tra đối tượng thực tế.

Không có ký hiệu ổ đĩa `C:` trong đường dẫn Linux thông thường. Một ổ đĩa khác có thể được gắn vào một thư mục trong cùng cây, chẳng hạn `/mnt/data`. Đường dẫn đi qua điểm gắn vẫn dùng dấu `/` như các đường dẫn khác.

### Những ký hiệu cần phân biệt

| Ký hiệu | Ý nghĩa trong ngữ cảnh bài học |
|---|---|
| `/` ở đầu đường dẫn | Bắt đầu từ thư mục gốc |
| `/` ở giữa đường dẫn | Ngăn các thành phần |
| `.` | Thư mục hiện tại |
| `..` | Thư mục cha khi diễn giải đường dẫn |
| `~` ở vị trí được shell mở rộng | Thư mục nhà của người dùng tương ứng; `~` riêng là nhà của người dùng hiện tại |
| `$HOME` | Giá trị biến môi trường chỉ thư mục nhà, thường được shell mở rộng khi dùng đúng cách |

Dấu `\` không thay cho `/` trong Bash. Nó thường có vai trò escape ký tự tiếp theo. Sao chép nguyên một đường dẫn kiểu Windows vào terminal Ubuntu có thể cho kết quả khác điều bạn dự đoán.

## 2. Thư mục làm việc hiện tại là điểm xuất phát của đường dẫn tương đối

Mỗi tiến trình có một thư mục làm việc hiện tại, thường gọi là current working directory hoặc CWD. Khi shell khởi chạy một lệnh, tiến trình con thường kế thừa thư mục làm việc đó. Vì vậy, lệnh có thể hiểu một đường dẫn không bắt đầu bằng `/` theo vị trí shell đang đứng.

Giả sử terminal đang ở:

```text
/home/linh/projects/web
```

Lệnh:

```bash
cat config/app.conf
```

sẽ yêu cầu đọc tệp tại:

```text
/home/linh/projects/web/config/app.conf
```

Nếu chuyển sang `/home/linh/projects/api` rồi chạy cùng dòng lệnh, đích đọc sẽ là:

```text
/home/linh/projects/api/config/app.conf
```

Câu lệnh không đổi nhưng điểm xuất phát đã đổi. Việc tệp đầu tiên tồn tại không làm cho tệp thứ hai tự tồn tại.

### Kiểm tra bằng pwd

```bash
pwd
```

Ví dụ kết quả:

```text
/home/linh/projects/web
```

`pwd` in thư mục làm việc của shell đang chạy lệnh. Hãy dùng nó trước thao tác phụ thuộc đường dẫn tương đối khi bạn chưa chắc vị trí.

Dấu nhắc có thể hiển thị tên thư mục hoặc `~`, nhưng nó là phần trình bày có thể tùy chỉnh. Một dấu nhắc chỉ hiện `web` không cho biết bạn đang ở bản `web` nào. `pwd` cung cấp vị trí rõ ràng hơn.

### Hai terminal không tự đồng bộ vị trí

Bạn có thể có:

| Cửa sổ | Thư mục làm việc |
|---|---|
| Terminal A | `/home/linh/projects/web` |
| Terminal B | `/home/linh/Downloads` |

Chạy `cd` trong A không tự thay đổi B. Tương tự, một dịch vụ hoặc tác vụ định kỳ có thể dùng thư mục làm việc khác terminal của bạn. Đây là lý do cần kiểm tra môi trường thực thi khi một lệnh chỉ hoạt động trong một cửa sổ cụ thể.

## 3. Đường dẫn tuyệt đối: bắt đầu từ gốc

Đường dẫn tuyệt đối bắt đầu bằng `/` và mô tả vị trí từ thư mục gốc.

Ví dụ:

```text
/etc/hosts
/home/linh/projects/web
/var/log
/
```

Trong cùng môi trường hệ thống tệp, việc đổi thư mục làm việc không làm thay đổi đích mà `/etc/hosts` chỉ đến. Bạn có thể dùng:

```bash
ls -l /etc/hosts
```

từ thư mục nhà hoặc từ `/tmp`; đường dẫn đầu vào vẫn như nhau.

Điều này không bảo đảm đối tượng tồn tại hoặc bạn có quyền truy cập. Đường dẫn tuyệt đối chỉ xác định cách tìm vị trí, không cấp quyền và không tạo tệp. Trên hai máy khác nhau, cùng một chuỗi `/etc/hosts` cũng có thể có nội dung khác nhau.

### Khi nào nên dùng?

Đường dẫn tuyệt đối hữu ích khi:

- Ghi hướng dẫn về một vị trí hệ thống xác định, chẳng hạn `/etc/hosts`.
- Chỉ rõ nguồn hoặc đích mà không muốn phụ thuộc thư mục làm việc.
- Đọc log, kiểm tra cấu hình hoặc chuẩn bị lệnh sẽ chạy từ nhiều vị trí.

Tuy nhiên, `/home/linh/projects/web` không phải đường dẫn có thể sao chép nguyên cho mọi tài khoản. Khi nói về thư mục nhà của người hiện tại, dùng `$HOME` đúng cách có thể phù hợp hơn.

## 4. Đường dẫn tương đối: bắt đầu từ thư mục làm việc

Đường dẫn tương đối không bắt đầu bằng `/`. Nó được diễn giải từ thư mục làm việc hiện tại của tiến trình sử dụng đường dẫn.

Ví dụ:

```text
config/app.conf
./config/app.conf
../shared/common.conf
notes.txt
../../backup
```

`config/app.conf` và `./config/app.conf` có cùng điểm xuất phát nếu được diễn giải từ cùng CWD. Tiền tố `./` làm rõ rằng bạn đang dùng vị trí hiện tại.

Giả sử cây thư mục là:

```text
/home/linh/work/
├── app/
│   ├── config/
│   │   └── app.conf
│   └── logs/
└── shared/
    └── common.conf
```

Khi CWD là `/home/linh/work/app`:

| Đường dẫn đưa vào lệnh | Vị trí được nhắm tới trong cây ví dụ |
|---|---|
| `.` | `/home/linh/work/app` |
| `config` | `/home/linh/work/app/config` |
| `./config/app.conf` | `/home/linh/work/app/config/app.conf` |
| `..` | `/home/linh/work` |
| `../shared/common.conf` | `/home/linh/work/shared/common.conf` |
| `../../` | `/home/linh` |
| `/shared/common.conf` | `/shared/common.conf` từ gốc, không phải thư mục shared trong work |

Dòng cuối minh họa một lỗi phổ biến: thêm `/` ở đầu không chỉ làm đường dẫn trông rõ hơn; nó đổi điểm xuất phát về gốc.

### Cách đọc .. từng bước

Với CWD `/home/linh/work/app/config`, đường dẫn:

```text
../../shared/common.conf
```

được đọc trong cây không có liên kết tượng trưng như sau:

1. `..` thứ nhất đi từ `config` lên `app`.
2. `..` thứ hai đi từ `app` lên `work`.
3. Đi xuống `shared`.
4. Chọn `common.conf`.

Kết quả là `/home/linh/work/shared/common.conf`.

Hãy đếm từng cấp. `../shared` từ `config` chỉ nhắm đến thư mục `shared` bên trong `app`, không tự tìm thư mục cùng tên ở những nơi khác.

### Không bỏ qua điều kiện tồn tại

Một chuỗi đường dẫn có thể trông hợp lý nhưng không dùng được. Chẳng hạn `missing/../config` không phải cách bảo đảm truy cập `config` nếu thành phần `missing` không tồn tại. Việc hệ thống giải quyết đường dẫn còn liên quan đối tượng thật và quyền tìm kiếm qua các thư mục.

Với liên kết tượng trưng, phép tính đường dẫn còn có thể khác cách rút gọn bằng mắt. Phần 9 sẽ minh họa trường hợp đó. Khi chưa biết cây thực tế, kiểm chứng bằng lệnh thay vì chỉ xóa các cặp `tên/..` trên giấy.

## 5. Dùng cd để đổi nơi làm việc

`cd` thay đổi thư mục làm việc của shell hiện tại. Đối tượng đích phải là thư mục mà bạn được phép truy cập.

| Lệnh trong Bash | Tác dụng |
|---|---|
| `cd /var/log` | Đi đến thư mục theo đường dẫn tuyệt đối |
| `cd projects/web` | Đi từ CWD xuống đường dẫn tương đối |
| `cd ..` | Đi lên thư mục cha theo cách xử lý hiện tại của shell |
| `cd .` | Giữ vị trí hiện tại |
| `cd` | Đi đến thư mục được chỉ bởi `HOME` |
| `cd ~` | Đi đến thư mục nhà sau khi shell mở rộng `~` |
| `cd -` | Quay về vị trí trước đó được lưu trong `OLDPWD`, nếu có |

Ví dụ:

```bash
cd /var/log
pwd
cd /tmp
pwd
cd -
pwd
```

Sau bước quay lại, bạn sẽ ở `/var/log` nếu các lần chuyển thư mục trước đều thành công. Trong Bash, `cd -` cũng thường in đường dẫn đã chuyển tới. Nếu chưa có vị trí trước đó, nó có thể báo `OLDPWD not set`.

### cd nhận thư mục, không nhận tệp để mở

```bash
cd /etc/hosts
```

sẽ thất bại nếu `/etc/hosts` là tệp thường. Để kiểm tra tệp, dùng `ls -l /etc/hosts`; để đọc nội dung, dùng công cụ đọc tệp như `cat`. `cd` không có nhiệm vụ mở tài liệu.

### Luôn đọc lỗi trước khi tiếp tục

Nếu chạy:

```bash
cd projects/web
```

và nhận thông báo không có thư mục, CWD không tự đổi sang đích mong muốn. Một lệnh tiếp theo dùng đường dẫn tương đối vẫn chạy từ vị trí cũ.

Trong công việc cần phụ thuộc chặt vào bước chuyển thư mục, có thể dùng:

```bash
cd /var/log && pwd
```

`&&` chỉ chạy lệnh bên phải nếu lệnh bên trái thành công. Không dùng dấu `;` như một cách thay thế khi bạn cần điều kiện này: dấu `;` không yêu cầu `cd` phải thành công.

Trước những thao tác ghi dữ liệu, việc xác nhận `pwd` và kiểm tra đúng thư mục đích đặc biệt hữu ích. Bài thực hành bên dưới dùng một cây riêng để không đụng đến dữ liệu có sẵn.

## 6. Thư mục gốc, thư mục nhà và thư mục hiện tại

Ba khái niệm này thường bị nhầm với nhau:

| Khái niệm | Ví dụ | Có luôn giống nhau không? |
|---|---|---|
| Thư mục gốc | `/` | Là điểm bắt đầu cây đường dẫn tuyệt đối |
| Thư mục nhà | `/home/linh` | Phụ thuộc tài khoản, không bắt buộc nằm dưới `/home` |
| Thư mục làm việc | `/home/linh/projects/web` | Thay đổi khi shell chuyển thư mục |

Tài khoản quản trị `root` thường có thư mục nhà `/root`. `/root` và `/` là hai thư mục khác nhau. Dùng `cd /` không có nghĩa chuyển sang tài khoản root và cũng không cấp thêm quyền.

Bạn có thể đang ở `/etc` nhưng thư mục nhà vẫn là `/home/linh`. Khi đó:

```bash
pwd
printf '%s\n' "$HOME"
```

hai dòng có thể in hai đường dẫn khác nhau. `pwd` trả lời “phiên này đang làm việc ở đâu”; `$HOME` chỉ vị trí thư mục nhà được cấu hình cho môi trường.

### ~ là cú pháp shell, không phải tên chung của một thư mục

Trong Bash, khi nằm ở vị trí được mở rộng và không bị quote, `~` được chuyển thành đường dẫn thư mục nhà:

```bash
cd ~
ls ~/Documents
```

Nếu tên có khoảng trắng, cách rõ ràng là dùng biến trong dấu nháy kép:

```bash
ls -- "$HOME/Project Notes"
```

Không dùng:

```bash
ls "~/Project Notes"
```

để mong shell mở rộng `~`: khi nằm trong dấu nháy kép như trên, dấu ngã được giữ nguyên. Lệnh có thể tìm một đường dẫn tương đối bắt đầu bằng thành phần có tên `~`, thay vì thư mục nhà.

Tương tự, `$HOME` trong dấu nháy đơn không được mở rộng:

```bash
printf '%s\n' '$HOME'
printf '%s\n' "$HOME"
```

Dòng đầu in chuỗi `$HOME`; dòng sau in giá trị biến. Không cần sửa hoặc đặt lại `HOME` để học cách điều hướng.

## 7. Khoảng trắng, chữ hoa và tên bắt đầu bằng dấu gạch ngang

### Quote để một đường dẫn là một đối số

Giả sử có một thư mục tên `Project Notes`. Lệnh:

```bash
cd Project Notes
```

truyền nhiều đối số cho `cd`, không truyền một tên thư mục đầy đủ. Dùng:

```bash
cd "Project Notes"
```

hoặc:

```bash
cd Project\ Notes
```

Với đường dẫn giữ trong biến, luôn quote khi dùng:

```bash
ls -ld -- "$HOME/Project Notes"
```

Dấu nháy không phải một phần tên thư mục trong ví dụ này; chúng hướng dẫn shell truyền đúng chuỗi. Một chuỗi chưa được quote có thể còn chịu tách từ hoặc mở rộng mẫu tên tệp. Quy tắc quote biến giúp lệnh tiếp tục hoạt động khi đường dẫn chứa khoảng trắng.

### Giữ nguyên chữ hoa và chữ thường

Trong môi trường thực hành Linux thông thường, `Config` và `config` có thể là hai tên khác nhau. Nếu đường dẫn báo không tồn tại, kiểm tra đúng tên bằng `ls`; không chỉ nhìn phần mở rộng tệp. Hành vi còn phụ thuộc hệ thống tệp đang gắn, nên không suy diễn từ cách tên hoạt động trên một volume khác.

### Tên giống tùy chọn của lệnh

Nếu một đối tượng trong CWD có tên `-notes`, một công cụ có thể hiểu nó như tùy chọn khi bạn truyền trực tiếp. Hai cách thường dùng với các công cụ Ubuntu hỗ trợ là:

```bash
ls -ld -- -notes
ls -ld ./-notes
```

`--` báo hết phần tùy chọn cho `ls`; `./-notes` là một đường dẫn tương đối rõ ràng. Không giả định mọi chương trình đều hỗ trợ `--`; kiểm tra cú pháp của công cụ đang dùng.

## 8. Một lệnh nhiều đường dẫn vẫn có cùng điểm xuất phát

Giả sử bạn đang ở:

```text
/home/linh/work/app
```

và chạy:

```bash
cp config/app.conf ../backup/app.conf
```

Với cây thư mục tương ứng đã tồn tại và quyền phù hợp:

- Nguồn được diễn giải từ CWD thành `/home/linh/work/app/config/app.conf`.
- Đích cũng được diễn giải từ CWD thành `/home/linh/work/backup/app.conf`.

Đích không bắt đầu từ thư mục chứa tệp nguồn. Mỗi đối số đường dẫn tương đối đều lấy CWD của tiến trình làm điểm xuất phát, trừ khi chương trình có quy tắc riêng được tài liệu của nó quy định.

Có thể phối hợp đường dẫn tuyệt đối và tương đối trong cùng lệnh. Ví dụ, dùng nguồn tuyệt đối không biến đích tương đối thành một đường dẫn khác. Vì vậy, khi chuẩn bị sao chép hoặc di chuyển, hãy kiểm tra riêng từng nguồn và đích.

### Đường dẫn của script khác thư mục làm việc

Giả sử có script tại `/home/linh/tools/check.sh`. Chạy script bằng đường dẫn tuyệt đối không tự đổi CWD thành `/home/linh/tools`.

Nếu shell hiện tại đang ở `/tmp`, chương trình được khởi chạy thường bắt đầu với CWD `/tmp`, trừ khi chính nó đổi thư mục hoặc môi trường chạy chỉ định khác. Một lệnh đọc `config.ini` trong script có thể tìm ở `/tmp`, không phải cạnh tệp script.

Đây là kiến thức cần nhớ khi làm quản trị: vị trí lưu chương trình và vị trí chương trình đang làm việc là hai dữ kiện riêng. Không khắc phục bằng cách đặt mọi cấu hình vào thư mục hiện tại một cách tùy tiện; trước hết xác định chương trình mong đợi đường dẫn nào.

## 9. Ghi chú về liên kết tượng trưng: pwd -L và pwd -P

Liên kết tượng trưng là một đối tượng trỏ tới đường dẫn khác. Khi bạn `cd` qua một liên kết đến thư mục, có thể tồn tại hai cách mô tả vị trí:

- Đường dẫn logic mà shell theo dõi, giữ cách bạn đã đi qua liên kết.
- Đường dẫn vật lý sau khi giải quyết các liên kết thư mục.

Trong Bash:

```bash
pwd -L
pwd -P
```

`-L` yêu cầu đường dẫn logic; `-P` yêu cầu đường dẫn vật lý. Khi không có liên kết trên đường đi, hai kết quả thường giống nhau.

Ví dụ minh họa:

```text
/home/linh/shortcut  -->  /srv/data/project
```

Sau khi `cd /home/linh/shortcut` theo chế độ logic thông thường, `pwd -L` có thể in `/home/linh/shortcut`, còn `pwd -P` in `/srv/data/project`.

Trong Bash theo chế độ logic, `cd ..` từ đây có thể đưa bạn về `/home/linh`, tức cha theo đường logic. Nếu dùng xử lý vật lý như `cd -P ..`, kết quả có thể là `/srv/data`. Các đường dẫn trong ví dụ giả định đối tượng tồn tại và có đủ quyền.

Không cần đổi chế độ shell toàn cục trong bài này. Khi một đường đi có vẻ không khớp, so sánh hai dạng `pwd`, kiểm tra liên kết và đọc hành vi của công cụ. Không áp dụng phép rút gọn bằng mắt cho mọi đường dẫn chứa `..` qua liên kết.

## 10. Thực hành trong cây thư mục tạm riêng

### 10.1. Tạo môi trường

Mở Bash trong Ubuntu bằng tài khoản thường. Tạo thư mục duy nhất bằng `mktemp`; kiểm tra bước đầu thành công rồi mới chạy các bước tiếp theo:

```bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-paths.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
```

Nếu `mktemp` báo lỗi hoặc biến không có giá trị, dừng và xử lý lỗi; không tiếp tục tạo tệp. Ghi đường dẫn đã in ra. Biến `lab_root` chỉ tồn tại trong shell hiện tại; terminal khác không tự có biến đó.

Tạo cây riêng bên trong thư mục vừa nhận được:

```bash
mkdir -p -- "$lab_root/projects/app/config" "$lab_root/projects/app/logs"
mkdir -p -- "$lab_root/shared" "$lab_root/notes with spaces"
printf 'mode=lab\n' > "$lab_root/projects/app/config/settings.conf"
printf 'Tai lieu chung\n' > "$lab_root/shared/readme.txt"
```

Các tệp này là dữ liệu mẫu, không phải cấu hình thật của Ubuntu. Chỉ chạy phần ghi khi đã xác nhận `lab_root` là thư mục mới do `mktemp` tạo, không phải một đường dẫn tùy ý có dữ liệu cũ.

Cây mong đợi:

```text
<lab_root>/
├── projects/
│   └── app/
│       ├── config/
│       │   └── settings.conf
│       └── logs/
├── shared/
│   └── readme.txt
└── notes with spaces/
```

### 10.2. Dự đoán trước khi chạy

Bắt đầu tại:

```bash
cd -- "$lab_root/projects/app"
pwd
```

Trước mỗi lệnh sau, viết vị trí mà bạn nghĩ lệnh sẽ truy cập:

```bash
ls -ld .
ls -ld ..
ls -l config/settings.conf
ls -l ./config/settings.conf
ls -l ../../shared/readme.txt
```

Mỗi lệnh `ls` chỉ liệt kê đối tượng; nó không chuyển CWD. Sau các lệnh này, chạy `pwd` để kiểm tra bạn vẫn ở `projects/app`.

### 10.3. Di chuyển và đối chiếu

Chạy từng bước, kiểm tra kết quả trước khi chuyển bước tiếp theo:

```bash
cd config
pwd
cat settings.conf
```

Bây giờ dự đoán kết quả của:

```bash
ls -l ../config/settings.conf
ls -l ../../../shared/readme.txt
```

Tiếp theo:

```bash
cd ../../..
pwd
cd -- "$lab_root/notes with spaces"
pwd
cd -
pwd
```

Ghi lại nơi bạn đến sau mỗi lần `cd`. Lần `cd -` cuối quay lại thư mục nào? Dùng kết quả thực tế để đối chiếu với dự đoán, không lấy tên terminal làm bằng chứng.

### 10.4. Chứng minh hai terminal độc lập

Giữ terminal A ở một thư mục trong lab. Mở terminal B và chạy `pwd`, rồi `cd /tmp` và `pwd` trong B. Quay lại A và chạy `pwd`.

Giải thích vì sao việc chuyển thư mục trong B không làm A chuyển theo. Nếu muốn dùng lại lab từ B, nhập đường dẫn tuyệt đối đã ghi; không giả định biến `lab_root` đã được truyền sang cửa sổ mới.

### 10.5. Thử lỗi không gây thay đổi dữ liệu

Từ gốc lab, chạy:

```bash
cd -- "$lab_root"
cd projects/app/khong-ton-tai
pwd
```

Ghi thông báo lỗi và vị trí sau lỗi. Tiếp tục thử dùng `cd` với tệp mẫu:

```bash
cd projects/app/config/settings.conf
pwd
```

Hai lần chuyển đều phải được quan sát theo kết quả thực tế. Nếu báo lỗi, CWD vẫn là thư mục trước lần gọi đó. Bạn không cần quyền `sudo` để sửa tình huống tên sai hoặc truyền nhầm tệp cho `cd`.

Kết thúc bài, có thể giữ cây lab để xem lại. Không có yêu cầu xóa đệ quy trong bài này. Nếu dùng thư mục tạm, dữ liệu có thể bị hệ thống dọn sau đó; không dùng nơi này để lưu tài liệu cần giữ lâu dài.

## 11. Bài tập tự giải

Các câu 1 đến 5 giả định cây đường dẫn không có liên kết tượng trưng, các thư mục cần thiết tồn tại và có quyền truy cập. Không chạy thao tác ghi trên hệ thống thật để giải các câu hỏi này.

### Câu 1 — Phân loại

Phân loại các chuỗi sau thành đường dẫn tuyệt đối, đường dẫn tương đối hoặc biểu thức shell sẽ được mở rộng trước khi dùng:

```text
/etc/hosts
config/app.conf
./run.sh
../backup
~/Documents
$HOME/Documents
/
```

Nêu thêm điều kiện quote có thể thay đổi ý nghĩa của hai biểu thức chứa `~` và `$HOME`.

### Câu 2 — Tính vị trí

CWD là `/home/linh/work/linux/app`. Xác định vị trí được nhắm tới bởi:

1. `config/app.conf`
2. `../shared`
3. `../../notes.txt`
4. `/var/log`
5. `./../app/config`

### Câu 3 — Theo dõi một chuỗi di chuyển

Bắt đầu ở `/home/linh`, lần lượt thực hiện thành công:

```bash
cd /var/log
cd /tmp
cd -
cd ..
```

CWD cuối là gì? Nếu thay dòng cuối bằng `cd` không có đối số thì đích sẽ theo thông tin nào?

### Câu 4 — Nguồn và đích

CWD là `/home/linh/work/app`. Với lệnh:

```bash
cp config/app.conf ../backup/app.conf
```

hãy xác định đường dẫn đầy đủ của nguồn và đích. Vì sao đích không phải `/home/linh/work/app/backup/app.conf`?

### Câu 5 — Tìm lỗi trong hướng dẫn

Người học đang ở `/home/linh` và muốn vào thư mục `/home/linh/Project Notes`. Họ thử:

```bash
cd "~/Project Notes"
```

Giải thích vì sao câu lệnh không diễn đạt đúng ý muốn trong Bash. Viết hai cách đúng, trong đó có một cách sử dụng `$HOME`.

### Câu 6 — Tình huống quản trị

Một script được lưu ở `/opt/tools/check.sh`. Khi được khởi chạy từ terminal tại `/home/linh`, nó tìm được `config.ini`. Khi được chạy trong môi trường khác có CWD `/`, nó báo không tìm thấy tệp. Có thể kết luận script đã bị xóa không? Nêu hai dữ kiện cần kiểm tra trước khi sửa chương trình.

## 12. Hướng dẫn tự đối chiếu

### Đối chiếu phần thực hành

- Từ `<lab_root>/projects/app`, `config/settings.conf` và `./config/settings.conf` cùng trỏ đến tệp trong `app/config`.
- Từ vị trí đó, `../../shared/readme.txt` đi lên `projects`, rồi lên gốc lab, sau đó xuống `shared`.
- Từ `<lab_root>/projects/app/config`, `../config/settings.conf` quay qua thư mục cha `app` rồi trở lại `config`.
- Cũng từ `config`, `../../../shared/readme.txt` đi lên ba cấp đến gốc lab rồi xuống `shared`.
- Sau `cd ../../..` từ `config`, CWD là gốc lab. Chuyển sang `notes with spaces` rồi `cd -` sẽ quay lại gốc lab nếu các lần chuyển đều thành công.
- `ls` không đổi thư mục của shell. Một lần `cd` thất bại cũng không chuyển shell sang vị trí yêu cầu.
- Terminal B có trạng thái riêng nên không tự thay đổi CWD của terminal A.

Trong kết quả thực tế, hãy thay `<lab_root>` bằng đường dẫn mà `mktemp` đã tạo. Nếu đường dẫn chứa liên kết và hai dạng `pwd` khác nhau, ghi rõ bạn đang đối chiếu dạng logic hay vật lý.

### Đáp án bài tập

**Câu 1.** `/etc/hosts` và `/` là tuyệt đối. `config/app.conf`, `./run.sh`, `../backup` là tương đối. `~/Documents` và `$HOME/Documents` là biểu thức shell có thể được mở rộng thành đường dẫn thư mục nhà. `"~/Documents"` giữ nguyên dấu ngã; `'$HOME/Documents'` giữ nguyên tên biến. `"$HOME/Documents"` mở rộng biến và giữ kết quả thành một đối số.

**Câu 2.** Các vị trí tương ứng:

| Đường dẫn đầu vào | Vị trí trong cây giả định |
|---|---|
| `config/app.conf` | `/home/linh/work/linux/app/config/app.conf` |
| `../shared` | `/home/linh/work/linux/shared` |
| `../../notes.txt` | `/home/linh/work/notes.txt` |
| `/var/log` | `/var/log` |
| `./../app/config` | `/home/linh/work/linux/app/config` |

**Câu 3.** Sau hai lần đầu, CWD là `/tmp`. `cd -` quay về `/var/log`; tiếp đó `cd ..` đưa đến `/var`. Nếu dòng cuối là `cd`, đích được lấy theo `HOME`, thông thường là thư mục nhà của người đang dùng shell.

**Câu 4.** Nguồn là `/home/linh/work/app/config/app.conf`; đích là `/home/linh/work/backup/app.conf`. Dấu `..` của đích được diễn giải từ CWD `/home/linh/work/app`, đưa lên `/home/linh/work`, không từ thư mục chứa nguồn.

**Câu 5.** Dấu ngã trong chuỗi nháy kép đó không được mở rộng. Có thể dùng `cd "$HOME/Project Notes"` hoặc `cd ~/"Project Notes"`. Cũng có thể dùng đường dẫn tuyệt đối nếu chắc đúng tài khoản. Việc quote phần có khoảng trắng giúp truyền một tên thư mục hoàn chỉnh.

**Câu 6.** Chưa có bằng chứng script bị xóa. Cần kiểm tra CWD thực tế của từng môi trường và cách script xác định đường dẫn `config.ini`, cùng vị trí/quyền của tệp cấu hình. Chạy script bằng đường dẫn tuyệt đối không tự làm các đường dẫn tương đối bên trong bắt đầu từ thư mục chứa script.

Khi tự kiểm tra một lệnh sử dụng đường dẫn, hãy trả lời ba câu: tiến trình đang đứng ở đâu, mỗi đường dẫn bắt đầu từ đâu, và tên đó có tồn tại với quyền truy cập phù hợp hay không.