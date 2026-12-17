# Quy ước đường dẫn, tên tệp và phân biệt chữ hoa chữ thường

Một cấu hình có thể đúng nội dung nhưng vẫn không hoạt động vì ghi sai đường dẫn, khác một chữ hoa hoặc để shell tách tên tệp ở dấu cách. Trên Ubuntu, đọc và viết đường dẫn chính xác là kỹ năng nền tảng trước khi sửa cấu hình Netplan, quản lý gói hay chẩn đoán dịch vụ.

Bài học thuộc phần Tổng quan Linux của module OPERATING_SYSTEM_LINUX. Các ví dụ dòng lệnh sử dụng Bash trên Ubuntu; tên tệp cấu hình được dùng để minh họa không có nghĩa chúng luôn tồn tại sẵn trên mọi máy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt đường dẫn tuyệt đối, tương đối và thư mục làm việc hiện tại.
- Sử dụng đúng `/`, `.`, `..`, `~` và biến `$HOME`.
- Xử lý tên tệp có dấu cách, ký tự đặc biệt hoặc bắt đầu bằng dấu gạch ngang.
- Giải thích việc phân biệt chữ hoa chữ thường theo hệ thống tệp thực tế.
- Nhận diện các lỗi đường dẫn thường gặp trước khi thay đổi quyền hoặc dùng `sudo`.

## 1. Đường dẫn mô tả vị trí trong một cây thư mục

Một đường dẫn gồm các thành phần được ngăn cách bằng dấu gạch chéo xuôi `/`:

```text
/home/an/projects/linux-notes/report.txt
  │   │     │          │          └─ tên cuối cùng: report.txt
  │   │     │          └─ thư mục linux-notes
  │   │     └─ thư mục projects
  │   └─ thư mục an
  └─ thư mục home, nằm dưới /
```

Trong ví dụ này, `/` ở đầu là điểm bắt đầu của đường dẫn tuyệt đối; các dấu `/` tiếp theo ngăn cách từng thành phần. Chính tên tệp không chứa ký tự `/`. Đối với tên tệp thông thường trên Linux, byte NUL cũng không được xuất hiện trong tên. Hệ thống tệp có thể đặt thêm giới hạn riêng về độ dài và ký tự. [Tài liệu pathname(7)](https://man7.org/linux/man-pages/man7/pathname.7.html).

Linux không dùng dạng ổ đĩa `C:\` hoặc `D:\` để bắt đầu đường dẫn như Windows. Thiết bị lưu trữ được gắn vào các vị trí trong cây thư mục. Một đường dẫn như `/mnt/data/report.txt` có thể đi qua điểm gắn kết của một hệ thống tệp khác, nhưng vẫn giữ cách viết với `/`.

### Ba khái niệm dễ nhầm

| Cách viết | Ý nghĩa |
| --- | --- |
| `/` | Thư mục gốc mà tiến trình nhìn thấy |
| `root` | Tên tài khoản quản trị thường gắn với UID 0 |
| `/root` | Thư mục nhà thông thường của tài khoản root trên Ubuntu |

Thư mục nhà của một người dùng thông thường có thể là `/home/an`, nhưng không phải mọi tài khoản đều buộc phải có dạng đó. Không tự ghép `/home/` với tên tài khoản để thay cho việc kiểm tra thư mục nhà thực tế.

## 2. Đường dẫn tuyệt đối và đường dẫn tương đối

### Đường dẫn tuyệt đối

Đường dẫn bắt đầu bằng `/` được diễn giải từ thư mục gốc, ví dụ:

```text
/etc/os-release
/var/log
/home/an/projects
```

Trong cùng môi trường hệ thống tệp, nó không phụ thuộc thư mục làm việc hiện tại của bạn. Điều này hữu ích trong cấu hình dịch vụ, nơi điểm bắt đầu của tiến trình có thể khác với terminal bạn đang dùng.

### Đường dẫn tương đối

Đường dẫn không bắt đầu bằng `/` thường được diễn giải từ thư mục làm việc hiện tại của tiến trình, ví dụ:

```text
report.txt
projects/report.txt
../shared/report.txt
```

Giả sử thư mục hiện tại là `/home/an/projects/linux-notes`:

| Đường dẫn nhập | Vị trí được nhắm đến trong ví dụ, khi không có liên kết tượng trưng gây thay đổi cách phân giải |
| --- | --- |
| `report.txt` | `/home/an/projects/linux-notes/report.txt` |
| `./report.txt` | Cùng tệp `report.txt` trong thư mục hiện tại |
| `../report.txt` | `/home/an/projects/report.txt` |
| `../../shared/report.txt` | `/home/an/shared/report.txt` |
| `/report.txt` | Tệp ở ngay dưới thư mục gốc |

Chỉ thêm một dấu `/` ở đầu có thể đổi hoàn toàn đích. `etc/os-release` và `/etc/os-release` không phải hai cách viết luôn tương đương.

### Xác định thư mục làm việc

```bash
pwd
```

Không dựa hoàn toàn vào hình thức dấu nhắc lệnh: người dùng có thể tùy biến dấu nhắc hoặc nó có thể chỉ hiển thị tên thư mục cuối cùng. Trước khi thao tác trên đường dẫn tương đối, dùng `pwd` và xem lại các thành phần trong đường dẫn.

Mỗi tiến trình có ngữ cảnh làm việc riêng. Một chương trình chạy bằng dịch vụ hoặc tác vụ theo lịch có thể có thư mục làm việc khác với phiên tương tác của bạn. Vì vậy, “chạy được khi gõ tay” chưa chứng minh đường dẫn tương đối trong dịch vụ sẽ trỏ đúng chỗ.

## 3. Ý nghĩa của `.`, `..` và dấu `/` cuối đường dẫn

| Thành phần | Ý nghĩa cơ bản |
| --- | --- |
| `.` | Thư mục hiện tại |
| `..` | Thư mục cha trong quá trình phân giải đường dẫn |
| `./name` | Tên `name` nằm trong thư mục hiện tại |
| `../name` | Tên `name` qua thư mục cha |

Ví dụ điều hướng:

```bash
cd /var
pwd
cd log
pwd
cd ..
pwd
```

`cd -` trong Bash có nghĩa quay về thư mục làm việc trước đó, không phải luôn đi lên thư mục cha. Hai lệnh này giải quyết những nhu cầu khác nhau.

Một dấu `/` ở cuối như `/var/log/` thể hiện yêu cầu vị trí đó được xử lý như thư mục. Không thêm dấu `/` vào cuối tên một tệp thông thường rồi cho rằng ý nghĩa không đổi.

Ngoài ra, `./tool` là một đường dẫn đến chương trình trong thư mục hiện tại. Chỉ gõ `tool` thường yêu cầu shell tìm lệnh theo các quy tắc tra cứu, trong đó có biến `PATH`. Tệp đã nằm trong thư mục hiện tại không đồng nghĩa shell sẽ tự chạy nó khi chỉ nhập tên.

## 4. Thư mục nhà: phân biệt `~` với `$HOME`

Trong Bash, dấu `~` không được trích dẫn ở vị trí phù hợp có thể được mở rộng thành thư mục nhà. `$HOME` là biến chứa đường dẫn thư mục nhà trong môi trường thông thường.

```bash
cd ~
printf '%s\n' "$HOME"
cd "$HOME"
```

Cách viết sau thường phù hợp khi ghép đường dẫn có biến:

```bash
ls -- "$HOME/Documents"
```

Đừng viết `"~/Documents"` rồi mong dấu `~` bên trong dấu nháy kép vẫn được mở rộng. Trong trường hợp này, Bash giữ dấu `~` như ký tự thông thường. [Phần Tilde Expansion trong bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html).

Cũng không giả định mọi ứng dụng hiểu `~` trong tệp cấu hình. Mở rộng dấu ngã là hành vi của shell hoặc của ứng dụng có hỗ trợ; nó không phải quy tắc mà mọi API đường dẫn đều tự thực hiện. Đối với cấu hình yêu cầu đường dẫn đầy đủ, dùng giá trị theo tài liệu của ứng dụng.

## 5. Chữ hoa và chữ thường: phải xét vị trí lưu trữ

Trên các thư mục Linux thông thường có phân biệt hoa thường, ba tên sau khác nhau:

```text
report.txt
Report.txt
REPORT.TXT
```

Nếu cùng tồn tại trong một thư mục, chúng là ba mục tên khác nhau. Gõ `Reports` khi thư mục thực tế là `reports` có thể báo không tìm thấy. Điều này ảnh hưởng cả từng thư mục trung gian, không chỉ tên tệp cuối cùng.

Tuy nhiên, không nên khẳng định mọi vị trí được truy cập từ Linux đều có cùng hành vi. Phân vùng Windows được gắn vào máy, thư mục chia sẻ hoặc một hệ thống tệp được cấu hình đặc biệt có thể so khớp tên không phân biệt hoa thường. Ngay cả ext4 cũng hỗ trợ tính năng tra cứu không phân biệt hoa thường theo thư mục khi được cấu hình tương ứng. [Tài liệu ext4 về case-insensitive lookups](https://docs.kernel.org/admin-guide/ext4.html#case-insensitive-file-name-lookups).

Hệ quả thực tế:

- Xem và dùng đúng tên đã lưu, kể cả khi môi trường hiện tại chấp nhận cách viết khác.
- Tránh tạo cặp tên chỉ khác hoa thường khi dữ liệu phải trao đổi với nhiều hệ điều hành.
- Khi di chuyển dự án sang máy Ubuntu khác, kiểm tra cả đường dẫn trong cấu hình, script và mã nguồn.
- Không suy hành vi của thư mục này từ kết quả thử trên một ổ đĩa khác.

Một lỗi thường gặp là mã nguồn tham chiếu `Images/Logo.png`, còn dữ liệu triển khai mang tên `images/logo.png`. Hệ thống phát triển có thể chấp nhận, trong khi môi trường triển khai có phân biệt hoa thường báo thiếu tài nguyên.

## 6. Tên tệp và cách shell đọc lệnh là hai lớp khác nhau

Tên `quarter 1.txt` hợp lệ trên hệ thống tệp Linux thông thường. Nhưng khi nhập một lệnh không có dấu nháy, Bash có thể tách nó thành các đối số khác nhau.

### Dấu cách và trích dẫn

```bash
cat "quarter 1.txt"
cat 'quarter 1.txt'
cat quarter\ 1.txt
```

Trong ví dụ tên cố định này, cả ba cách đều truyền một tên tệp. Dấu nháy không trở thành một phần của tên; chúng hướng dẫn shell cách tạo đối số.

| Cách viết | Khi dùng |
| --- | --- |
| `'tên cố định'` | Giữ nguyên các ký tự bên trong, bao gồm dấu `$` |
| `"$file_path"` | Mở rộng biến thành một đối số, giữ dấu cách trong giá trị |
| `name\ with\ spaces` | Dùng dấu gạch chéo ngược để bảo vệ các dấu cách trong ví dụ đơn giản |

Dấu `\` trong Bash không phải dấu phân cách thư mục kiểu Windows. Nó có vai trò escape trong nhiều ngữ cảnh của shell.

### Ký tự đại diện và ký tự đặc biệt

Trong shell, các ký tự như `*`, `?`, `;`, `>`, `&` và `$` có thể có ý nghĩa riêng. Chẳng hạn, `*.txt` thường yêu cầu shell tìm tên phù hợp, còn `'*.txt'` biểu diễn tên chứa dấu sao theo nghĩa đen. [Các phần Quoting và Pathname Expansion của bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html).

Do đó, một tên hợp lệ trên đĩa vẫn có thể gây khó khăn khi gõ lệnh. Đặt tên phục vụ vận hành nên ưu tiên chữ cái, chữ số, dấu gạch ngang và gạch dưới; tránh khoảng trắng đầu/cuối và ký tự điều khiển. Đây là quy ước giúp thao tác và trao đổi dữ liệu dễ hơn, không phải danh sách duy nhất mà Linux cho phép.

### Tên bắt đầu bằng dấu gạch ngang

Một tệp tên `-draft.txt` có thể bị công cụ dòng lệnh hiểu là tùy chọn nếu truyền không đúng cách. Với các công cụ GNU hỗ trợ quy ước `--`, dùng:

```bash
cat -- -draft.txt
```

Hoặc dùng đường dẫn tương đối có tiền tố `./`:

```bash
cat ./-draft.txt
```

Không phải mọi chương trình đều nhận `--`; khi làm việc với công cụ khác, kiểm tra cú pháp của công cụ đó. Dấu nháy quanh `"-draft.txt"` chỉ giữ một đối số, không tự loại bỏ ý nghĩa tùy chọn của dấu `-` đầu đối số.

## 7. Tệp ẩn, phần mở rộng và tên nhìn giống nhau

### Dấu chấm đầu tên

Theo quy ước, các tên bắt đầu bằng `.` thường không xuất hiện trong danh sách mặc định của `ls`. Có thể quan sát bằng:

```bash
ls -a
ls -A
```

`ls -a` gồm cả `.` và `..`; `ls -A` hiện các mục tên bắt đầu bằng dấu chấm nhưng bỏ hai mục đặc biệt đó. [Hướng dẫn ls(1)](https://man7.org/linux/man-pages/man1/ls.1.html).

Tệp `.notes` không được bảo vệ chỉ vì có dấu chấm đầu tên. Quyền truy cập và các cơ chế bảo mật mới quyết định ai được đọc hoặc sửa. Cũng không nhầm dấu chấm trong `report.txt` với dấu chấm ở đầu `.report.txt`.

### Phần mở rộng không tự quyết định nội dung

Một tệp có thể không có phần mở rộng, hoặc có nhiều dấu chấm như `backup.tar.gz`. Đổi tên một tệp văn bản thành `report.pdf` không chuyển nội dung thành định dạng PDF.

Có thể dùng `file` để nhận diện loại dựa trên các phép kiểm tra của công cụ:

```bash
file -- /etc/os-release
```

Kết quả là thông tin hỗ trợ nhận diện, không phải bảo đảm tuyệt đối rằng nội dung luôn hợp lệ hoặc an toàn. Các ứng dụng vẫn có thể dùng phần mở rộng để quyết định cách xử lý. [Hướng dẫn file(1)](https://man7.org/linux/man-pages/man1/file.1.html).

### Unicode và ký tự khó quan sát

Tên tệp tiếng Việt có thể sử dụng được, nhưng cần chú ý môi trường mã hóa và công cụ trao đổi dữ liệu. Hai tên nhìn rất giống nhau có thể chứa byte khác nhau, dấu cách ở cuối hoặc ký tự được mã hóa khác nhau.

Khi nghi ngờ, `ls -lb` giúp hiển thị dạng escape cho một số ký tự khó nhìn. Với dữ liệu vận hành tự động, một quy ước tên đơn giản và nhất quán thường giảm lỗi hơn việc dựa vào hình thức hiển thị.

## 8. Liên kết tượng trưng và hai cách nhìn đường dẫn

Một liên kết tượng trưng có thể cung cấp tên khác để đi tới một vị trí. Vì vậy, hai đường dẫn khác nhau về văn bản có thể dẫn tới cùng dữ liệu. Không thể chỉ so sánh hai chuỗi đường dẫn rồi kết luận chắc chắn chúng trỏ tới hai nơi khác nhau.

Trong Bash, có thể quan sát:

```bash
pwd -L
pwd -P
```

`-L` yêu cầu cách nhìn logic, có thể giữ đường đi qua liên kết; `-P` yêu cầu cách nhìn vật lý sau khi phân giải liên kết. Nếu không đi qua liên kết tượng trưng, hai kết quả thường giống nhau. [Hướng dẫn pwd(1)](https://man7.org/linux/man-pages/man1/pwd.1.html).

Khi liên kết tượng trưng tham gia, cách Bash xử lý `cd ..` theo đường logic có thể khác cách một đường dẫn được phân giải vật lý. Khi đang kiểm tra một đường dẫn nhạy cảm, quan sát vị trí thực tế thay vì chỉ xóa đoạn `../` trong chuỗi bằng mắt.

## 9. Thực hành trong thư mục tạm riêng

### Chuẩn bị và tạo dữ liệu

Các bước sau chạy trong cùng một phiên Bash. Chúng chỉ tạo vài tệp nhỏ trong thư mục mới do `mktemp` tạo, không cần `sudo`.

```bash
start_dir=$PWD
lab_dir=$(mktemp -d -t linux-path-lab.XXXXXX)
printf 'Thu muc thuc hanh: %s\n' "$lab_dir"
```

Nếu `mktemp` báo lỗi hoặc không in ra một đường dẫn, dừng bài thực hành để kiểm tra; không chạy tiếp phần tạo tệp. Tùy chọn `-d` yêu cầu tạo thư mục tạm và trả về tên đã tạo. [Hướng dẫn mktemp(1)](https://man7.org/linux/man-pages/man1/mktemp.1.html).

Sau khi đã thấy đường dẫn hợp lệ:

```bash
cd -- "$lab_dir" || exit
mkdir -- Project
printf 'bao cao chinh\n' > Project/report.txt
printf 'bao cao quy mot\n' > "Project/quarter 1.txt"
printf 'ghi chu noi bo\n' > Project/.notes
printf 'ban nhap\n' > Project/-draft.txt
```

`|| exit` ở đây làm phiên shell dừng nếu việc đổi thư mục thất bại, tránh tiếp tục tạo dữ liệu ở vị trí ngoài dự kiến. Khi thực hành trong terminal, điều này có thể đóng phiên shell hiện tại nếu xảy ra lỗi.

### Quan sát tên thường, tên ẩn và tên có dấu cách

```bash
pwd
ls -- Project
ls -A -- Project
cat -- "Project/quarter 1.txt"
cat -- Project/-draft.txt
```

Đối chiếu:

- `ls` mặc định không liệt kê `.notes`; `ls -A` có liệt kê.
- Đường dẫn có dấu cách được trích dẫn thành một đối số.
- Đối số `Project/-draft.txt` không bắt đầu bằng `-`, nên khác với việc đứng trong `Project` rồi truyền riêng tên `-draft.txt`.

### Kiểm tra hành vi phân biệt hoa thường

Hiện đã có `Project/report.txt`. Kiểm tra cách viết hoa trước khi tạo một tệp có thể trùng:

```bash
if [ -e Project/REPORT.TXT ]; then
    printf 'Cach viet hoa nay cung tra cuu duoc tep hien co.\n'
else
    printf 'Cach viet hoa nay khong tim thay tep hien co.\n'
fi
```

Trong thư mục mới của bài thực hành trên một hệ thống tệp phân biệt hoa thường, nhánh thứ hai được chạy. Trên vị trí so khớp không phân biệt hoa thường, có thể thấy nhánh thứ nhất. Phép thử chỉ kết luận về trường hợp tên ASCII và thư mục vừa thử, không mô tả toàn bộ cách so khớp Unicode của mọi vị trí.

Không tạo đồng thời `report.txt` và `REPORT.TXT` chỉ để ép kết quả phải giống một ví dụ trên mạng: tại nơi không phân biệt hoa thường, thao tác ghi tên thứ hai có thể tác động lên tệp thứ nhất.

### Đi bằng đường dẫn tương đối và tuyệt đối

```bash
cd -- Project
cat -- ./report.txt
cat -- "$lab_dir/Project/report.txt"
cat -- ../Project/report.txt
cd -- "$lab_dir"
```

Ba lệnh `cat` cùng đọc dữ liệu đã tạo, nhưng dùng ba cách chỉ vị trí. Giải thích được điểm bắt đầu của từng cách là mục tiêu chính của bước này.

### Dọn đúng các tệp đã tạo

Các lệnh sau không dùng xóa đệ quy; chúng chỉ gỡ đúng các tệp đã nêu và xóa các thư mục khi đã rỗng:

```bash
cd -- "$start_dir" || exit
rm -- "$lab_dir/Project/report.txt" "$lab_dir/Project/quarter 1.txt" "$lab_dir/Project/.notes" "$lab_dir/Project/-draft.txt"
rmdir -- "$lab_dir/Project"
rmdir -- "$lab_dir"
```

Nếu bạn tự tạo thêm tệp, `rmdir` sẽ từ chối xóa thư mục chưa rỗng. Kiểm tra dữ liệu còn lại trước khi dọn tiếp.

## 10. Tự luyện và cách tự đối chiếu

### Đề bài

Giả sử cây thư mục có phân biệt hoa thường, không có liên kết tượng trưng:

```text
/home/an/lab/
├── configs/
│   └── server.conf
└── Reports/
    └── quarter 1.txt
```

Thư mục làm việc hiện tại là `/home/an/lab/configs`.

1. Viết một đường dẫn tuyệt đối và một đường dẫn tương đối đến `quarter 1.txt`.
2. Lệnh `cat ../reports/quarter 1.txt` có những vấn đề gì?
3. `~` có luôn đồng nghĩa với `/home/an` trong mọi tài khoản và mọi tệp cấu hình không?
4. Đổi tên `server.conf` thành `.server.conf` có khiến người dùng khác mất quyền đọc không?
5. Nếu lệnh báo `Permission denied`, có thể kết luận tệp không tồn tại không?

### Gợi ý tự đối chiếu

1. Tuyệt đối: `/home/an/lab/Reports/quarter 1.txt`; tương đối: `../Reports/quarter 1.txt`. Khi truyền cho lệnh trong Bash, đặt mỗi đường dẫn trong dấu nháy để giữ dấu cách.
2. Sai `reports` so với `Reports`; đồng thời thiếu trích dẫn nên tên có dấu cách bị tách thành hai đối số. Cách viết đúng là `cat -- "../Reports/quarter 1.txt"`.
3. Không. `~` phụ thuộc tài khoản và cơ chế mở rộng của shell hoặc ứng dụng; thư mục nhà cũng có thể được cấu hình ở vị trí khác.
4. Không. Đó là thay đổi tên theo quy ước hiển thị; quyền và các chính sách truy cập mới quyết định khả năng đọc.
5. Không. Cần kiểm tra quyền truy cập trên tệp và các thư mục trung gian, cùng những chính sách liên quan; không nhầm lỗi quyền với lỗi không tìm thấy.

## 11. Khi một đường dẫn không hoạt động

Trước tiên, xác nhận `pwd`, sau đó kiểm tra từng thành phần và chính xác chữ hoa chữ thường. Xem có dấu cách, ký tự khó nhìn, liên kết tượng trưng hoặc khác biệt hệ thống tệp không. Đọc nguyên văn thông báo lỗi: `No such file or directory`, `Not a directory` và `Permission denied` dẫn tới các hướng kiểm tra khác nhau.

Đừng dùng `sudo` như bước sửa mặc định cho mọi lỗi tên tệp. Nâng quyền không sửa được lỗi viết sai đường dẫn, và còn làm tăng tác động nếu đích nhập nhầm. Một đường dẫn rõ ràng, được trích dẫn đúng và đã kiểm tra tại môi trường thực tế là nền tảng để quản trị Ubuntu chính xác.