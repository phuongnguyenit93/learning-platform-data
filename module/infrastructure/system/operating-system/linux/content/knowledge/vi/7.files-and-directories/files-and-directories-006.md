# Tìm tệp bằng find, locate và bộ lọc theo thời gian, kích thước

Khi chỉ nhớ một phần tên, `locate` có thể cho vị trí rất nhanh từ chỉ mục. Khi cần tìm “tệp log trên 1 MiB, được sửa trong một giờ gần đây, nằm trong cây ứng dụng này”, `find` phù hợp hơn vì duyệt cây và kiểm tra thuộc tính của các đối tượng gặp được. Chọn đúng cách tìm giúp tiết kiệm thời gian và tránh kết luận rằng tệp không tồn tại chỉ vì một chỉ mục chưa cập nhật.

Bài thuộc chương Tệp và thư mục, thực hành bằng **Bash, GNU find và plocate trên Ubuntu**. Phần chính chỉ liệt kê hoặc đọc thuộc tính; không dùng kết quả tìm kiếm để xóa hay sửa hàng loạt. Dữ liệu thực hành nằm trong thư mục tạm riêng, có kích thước và mtime biết trước để người học dự đoán rồi đối chiếu.

## 1. Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ khởi đầu phù hợp | Điều cần nhớ |
| --- | --- | --- |
| Một tên gần nhớ nằm ở đâu trên máy? | `locate` | Tra chỉ mục, có thể thiếu mục mới hoặc còn mục cũ |
| Trong cây thư mục này, hiện có tệp tên như vậy không? | `find` | Duyệt phạm vi được cấp quyền, không phải ảnh chụp nguyên tử |
| Tệp thường nào lớn hơn một ngưỡng? | `find -type f -size ...` | Cần chọn đơn vị và hiểu làm tròn |
| Tệp nào sửa gần đây? | `find -mmin ...` hoặc `-newermt ...` | Phải chọn đúng loại timestamp và ranh giới |
| Trong tệp nào có một dòng văn bản? | Công cụ tìm nội dung như `grep` | Tìm tên và tìm nội dung là hai việc khác nhau |
| Một lệnh sẽ được shell chạy từ đâu? | `command -v` hoặc `type` | Câu hỏi về cách tra lệnh khác tìm mọi tên tệp |

`find` không cần cơ sở dữ liệu được cập nhật trước. Tuy vậy, nó vẫn có thể không vào được thư mục do quyền, gặp tệp thay đổi trong lúc duyệt hoặc bỏ qua nơi ngoài phạm vi được chọn.

`locate` nhanh vì không cần duyệt lại mọi thư mục trong mỗi truy vấn. Tốc độ đó đi kèm giới hạn về tuổi và phạm vi của chỉ mục; nó không thay thế mọi phép kiểm tra hiện trạng.

## 2. Chuẩn bị cây mẫu với số liệu xác định

Tạo thư mục mới:

```bash
lab_find_dir=$(mktemp -d) &&
  printf 'Thu muc lab: %s\n' "$lab_find_dir"
```

Chỉ tiếp tục nếu lệnh thành công và đường dẫn đã được in. Giữ biến `lab_find_dir` trong cùng Bash trong suốt bài.

Tạo cấu trúc:

```bash
mkdir -- "$lab_find_dir/docs" "$lab_find_dir/logs" \
  "$lab_find_dir/archive" "$lab_find_dir/cache"
```

Tạo các tệp có kích thước logic biết trước bằng `truncate`:

```bash
truncate -s 512 -- "$lab_find_dir/docs/recent.txt"
truncate -s 1025 -- "$lab_find_dir/docs/old.txt"
truncate -s 64 -- "$lab_find_dir/docs/ghi chu.txt"
truncate -s 1024 -- "$lab_find_dir/logs/service.LOG"
truncate -s 2097152 -- "$lab_find_dir/archive/backup.tar"
truncate -s 32 -- "$lab_find_dir/cache/skip.log"
truncate -s 16 -- "$lab_find_dir/.hidden.txt"
truncate -s 0 -- "$lab_find_dir/empty.dat"
```

Đây là tệp mẫu cho việc tìm tên và thuộc tính. `backup.tar` không phải một archive hợp lệ, các tệp log không chứa log thực; phần mở rộng chỉ là tên. `truncate` có thể tạo tệp thưa, nên dung lượng khối thực dùng trên đĩa có thể nhỏ hơn kích thước logic đã đặt.

Đặt mtime:

```bash
touch -m -d '20 minutes ago' -- "$lab_find_dir/docs/recent.txt"
touch -m -d '3 hours ago' -- "$lab_find_dir/docs/old.txt"
touch -m -d '4 hours ago' -- "$lab_find_dir/docs/ghi chu.txt"
touch -m -d '40 minutes ago' -- "$lab_find_dir/logs/service.LOG"
touch -m -d '49 hours ago' -- "$lab_find_dir/archive/backup.tar"
touch -m -d '4 hours ago' -- "$lab_find_dir/cache/skip.log"
touch -m -d '10 minutes ago' -- "$lab_find_dir/.hidden.txt"
touch -m -d '5 minutes ago' -- "$lab_find_dir/empty.dat"
```

Các thao tác này chỉ thay mtime của tệp mẫu được chỉ định; không làm ctime trở về quá khứ như mtime. Dữ liệu dự kiến ngay sau chuẩn bị:

| Đường dẫn tương đối | Kích thước, byte | Tuổi mtime xấp xỉ |
| --- | ---: | --- |
| `docs/recent.txt` | 512 | 20 phút |
| `docs/old.txt` | 1025 | 3 giờ |
| `docs/ghi chu.txt` | 64 | 4 giờ |
| `logs/service.LOG` | 1024 | 40 phút |
| `archive/backup.tar` | 2097152 | 49 giờ |
| `cache/skip.log` | 32 | 4 giờ |
| `.hidden.txt` | 16 | 10 phút |
| `empty.dat` | 0 | 5 phút |

Thực hiện các bài về thời gian ngay sau chuẩn bị, trước khi các tệp vượt qua ngưỡng đang thử. Tuổi tiếp tục tăng trong lúc học; giữ nguyên tệp qua hôm sau thì kết quả thời gian thay đổi là đúng.

## 3. Cấu trúc lệnh find

Dạng đủ dùng:

```text
find [tuy_chon_duyet] DIEM_BAT_DAU... [bieu_thuc]
```

Ví dụ:

```bash
find "$lab_find_dir" -type f -name '*.txt' -print
```

Đọc theo ý định:

1. Bắt đầu từ cây `lab_find_dir`.
2. Chỉ chọn đối tượng là tệp thường với `-type f`.
3. Tên cuối khớp mẫu `*.txt`.
4. In đường dẫn bằng `-print`.

Một số phần tử biểu thức là phép kiểm tra, một số là hành động. Khi đặt liên tiếp các điều kiện, `find` mặc định kết hợp chúng theo AND: đối tượng phải thỏa tất cả mới tới hành động sau.

Viết rõ điểm bắt đầu và `-print` giúp người đọc nhìn thấy phạm vi và kết quả dự kiến. Không bắt đầu bài tập bằng `find /` khi dữ liệu chỉ nằm trong một thư mục cụ thể.

### Loại đối tượng

```bash
find "$lab_find_dir" -type f -print
find "$lab_find_dir" -type d -print
```

Lệnh đầu cho tám tệp mẫu. Lệnh sau bao gồm các thư mục con và cả thư mục bắt đầu nếu nó thỏa điều kiện. `find` không mặc định bỏ đối tượng ở gốc tìm kiếm.

`-type l` dùng cho symlink theo chế độ không đi theo liên kết thông thường. Một tên có đuôi `.log` không tự là tệp thường; có thể tồn tại thư mục mang cùng kiểu đuôi, vì vậy thêm `-type f` khi ý định là tệp dữ liệu.

### Giới hạn độ sâu

```bash
find "$lab_find_dir" -maxdepth 1 -type f -print
```

Gốc là độ sâu 0, mục trực tiếp bên dưới là độ sâu 1. Với dữ liệu mẫu, hai tệp trực tiếp là `.hidden.txt` và `empty.dat`; các tệp trong `docs` hay `logs` ở độ sâu 2 nên không xuất hiện.

`-mindepth 1` có thể loại gốc khỏi những kiểm tra/hành động áp dụng ở mức đó. Nó khác `-maxdepth`: một bên đặt mức bắt đầu xử lý, bên kia giới hạn việc đi sâu.

## 4. Tìm theo tên: -name, -iname và -path

### Tên cuối có phân biệt hoa/thường

```bash
find "$lab_find_dir" -type f -name '*.log' -print
```

Kết quả là `cache/skip.log`. Tệp `service.LOG` không khớp do chữ hoa khác chữ thường.

Không phân biệt hoa/thường:

```bash
find "$lab_find_dir" -type f -iname '*.log' -print
```

Lúc này cả `cache/skip.log` và `logs/service.LOG` khớp.

### Phải quote mẫu

```bash
find "$lab_find_dir" -type f -name '*.txt' -print
```

Dấu nháy ngăn Bash mở rộng `*.txt` theo các tệp trong **thư mục hiện tại của shell** trước khi `find` nhận đối số. Ta muốn `find` áp mẫu cho từng tên đang duyệt, không muốn shell thay mẫu thành một danh sách có sẵn.

`-name` dùng mẫu dạng glob, không phải regex. `*.txt` có ý nghĩa phù hợp ở đây; không tự chuyển cách viết regex như `.*\.txt` sang `-name` rồi kỳ vọng cùng kết quả.

Trong GNU find, mẫu `*.txt` cũng có thể khớp tên bắt đầu bằng dấu chấm. Vì vậy `.hidden.txt` được chọn cùng ba tệp `.txt` trong `docs`. Đây là khác biệt với việc Bash mở rộng wildcard thông thường ở dòng lệnh, vốn thường bỏ tên ẩn.

### Tên cuối khác toàn đường dẫn

`-name` chỉ xét phần tên cuối, nên dùng `-name 'docs/*.txt'` không đúng ý định tìm theo cây `docs`.

Dùng `-path` khi cần xét chuỗi đường dẫn:

```bash
find "$lab_find_dir" -type f \
  -path "$lab_find_dir/docs/*.txt" -print
```

Hoặc đơn giản chọn điểm bắt đầu hẹp hơn:

```bash
find "$lab_find_dir/docs" -type f -name '*.txt' -print
```

Cách thứ hai thường rõ ràng khi toàn bộ câu hỏi chỉ liên quan `docs`. Mẫu của `-path` không có nghĩa ta đã tránh duyệt mọi thư mục không khớp; việc bỏ qua cây cần một cơ chế như `-prune`.

## 5. Kết hợp điều kiện và đặt ngoặc đúng

Tìm tệp `.txt` lớn hơn 1000 byte:

```bash
find "$lab_find_dir" -type f -name '*.txt' \
  -size +1000c -print
```

Chỉ `docs/old.txt` khớp trong bộ mẫu. Các điều kiện đặt liền nhau mang nghĩa AND.

Tìm tệp có đuôi `.txt` **hoặc** `.log`, không phân biệt hoa/thường:

```bash
find "$lab_find_dir" -type f \
  \( -iname '*.txt' -o -iname '*.log' \) -print
```

Ngoặc được escape để Bash truyền chúng như đối số cho `find`. Có thể dùng cách quote phù hợp thay vì escape, nhưng không bỏ bảo vệ khiến shell hiểu ngoặc theo cú pháp riêng của nó.

AND có độ ưu tiên cao hơn OR trong biểu thức `find`. Dòng thiếu ngoặc:

```text
find ROOT -type f -name '*.txt' -o -name '*.log' -print
```

không thể đọc như “mọi tệp thường có một trong hai đuôi rồi in”. Nhánh `.log` không được ràng buộc bởi `-type f`, còn hành động in chỉ nằm ở vị trí nhánh tương ứng. Khi dùng OR, gom điều kiện tên thành một nhóm rõ rồi đặt hành động phía sau.

Phủ định bằng `!`:

```bash
find "$lab_find_dir" -type f ! -name '*.txt' -print
```

Kết quả là các tệp thường không có tên cuối khớp `*.txt`. Nó không có nghĩa “bỏ thư mục docs khỏi việc duyệt”. Phủ định điều kiện chọn kết quả và chặn xuống một cây là hai hành vi khác nhau.

## 6. Thời gian của tệp: chọn đúng timestamp

Các loại thời gian thường gặp:

| Timestamp | Gắn với điều gì? | Bộ lọc thường dùng |
| --- | --- | --- |
| mtime | Lần sửa dữ liệu tệp | `-mtime`, `-mmin`, `-newer` |
| atime | Lần truy cập theo chính sách filesystem | `-atime`, `-amin` |
| ctime | Lần thay đổi trạng thái inode, gồm nhiều thay đổi dữ liệu/thuộc tính | `-ctime`, `-cmin` |
| birth time, nếu có | Thời điểm tạo được hệ thống ghi nhận | Phụ thuộc filesystem và công cụ hỗ trợ |

**ctime không phải “creation time”.** Tệp mới được tạo nhưng được đặt mtime lùi về 49 giờ trước vẫn có thể có ctime mới. Đó chính là điều các bước `touch -m -d` của lab thể hiện.

atime cũng không phải lịch sử kiểm toán đầy đủ về lần đọc: tùy chọn gắn filesystem như `relatime` hoặc `noatime` có thể làm cách cập nhật khác dự đoán đơn giản.

Đọc một tệp không thường sửa mtime của dữ liệu, nhưng các thao tác ghi, sao chép giữ thời gian hoặc khôi phục backup có thể ảnh hưởng cách ta diễn giải timestamp. Tìm theo thời gian là tìm theo thuộc tính được lưu, không chứng minh một người đã làm một hành động cụ thể vào thời điểm đó.

Xem thuộc tính trong lab:

```bash
stat -- "$lab_find_dir/docs/recent.txt"
stat -- "$lab_find_dir/archive/backup.tar"
```

Nếu thời gian hiển thị khác kỳ vọng, kiểm tra múi giờ, đồng hồ và dữ kiện đã đặt trước khi sửa biểu thức tìm kiếm.

## 7. -mtime và các khoảng 24 giờ

Với GNU find, tuổi mtime được chia theo các khoảng 24 giờ và phần lẻ bị bỏ khi dùng nhóm `-mtime`. Giả sử tệp không có timestamp tương lai:

| Bộ lọc | Cách đọc theo khoảng tuổi |
| --- | --- |
| `-mtime 0` | Từ 0 đến trước 24 giờ |
| `-mtime 1` | Từ 24 đến trước 48 giờ |
| `-mtime 2` | Từ 48 đến trước 72 giờ |
| `-mtime -1` | Nhóm tuổi nhỏ hơn 1, tức dưới 24 giờ |
| `-mtime +1` | Nhóm tuổi lớn hơn 1, tức từ 48 giờ trở lên |

Dấu `+1` **không** được hiểu thành “hơn 24 giờ” theo trực giác. Đây là lý do câu “cũ hơn một ngày” cần được đổi thành một ranh giới thời gian rõ ràng trước khi viết lệnh.

Thử:

```bash
find "$lab_find_dir" -type f -mtime 2 -print
find "$lab_find_dir" -type f -mtime +1 -print
```

Ngay sau chuẩn bị, cả hai đều chọn `archive/backup.tar` có tuổi 49 giờ. Những tệp còn lại dưới 24 giờ không khớp.

`-mtime 0` không có nghĩa “từ 00:00 hôm nay”. Nó là cửa sổ 24 giờ tính từ thời điểm đánh giá của lần tìm, trừ khi dùng tùy chọn thay cách tính. Những quy tắc khoảng tuổi được mô tả trong [GNU Findutils: Age Ranges](https://www.gnu.org/software/findutils/manual/html_node/find_html/Age-Ranges.html).

### Khi cần theo ngày lịch

GNU find có `-daystart`, tác động các kiểm tra thời gian phía sau nó. Một cách dễ đọc khác là dùng các mốc rõ với `-newermt`, được trình bày ở phần sau.

Ngày lịch phụ thuộc múi giờ và có thể không dài đúng 24 giờ khi môi trường có chuyển đổi giờ mùa hè. Không đánh đồng “một ngày lịch” với “86400 giây trước” trong mọi tình huống vận hành.

## 8. -mmin: tìm trong khoảng phút

Tìm tệp được sửa trong khoảng một giờ gần đây:

```bash
find "$lab_find_dir" -type f -mmin -60 -print
```

Ngay sau khi tạo dữ liệu, các kết quả gồm:

```text
docs/recent.txt
logs/service.LOG
.hidden.txt
empty.dat
```

Thứ tự in không phải điều kiện của bài; `find` không mặc định sắp xếp đường dẫn. Những tên trên là đường dẫn tương đối để đối chiếu, còn lệnh sẽ in kèm tiền tố thư mục lab.

Tìm tệp cũ hơn khoảng hai giờ:

```bash
find "$lab_find_dir" -type f -mmin +120 -print
```

Bộ mẫu chọn `docs/old.txt`, `docs/ghi chu.txt`, `archive/backup.tar` và `cache/skip.log`. Các tuổi được đặt xa ranh giới để ví dụ không phụ thuộc vài giây chạy lệnh.

`-mmin` có độ phân giải theo phút và các quy tắc biên của biểu thức tuổi. Không dùng một phép đo chỉ tới phút khi yêu cầu là so sánh chính xác đến giây hoặc cần hai lần tìm có cùng mốc tham chiếu. Hãy chuyển sang một mốc timestamp rõ trong trường hợp đó.

Với tệp có mtime tương lai do đồng hồ sai hoặc công cụ đặt thời gian, cụm “gần đây” cần được hiểu lại theo dữ liệu thực. Kiểm tra `stat` trước khi kết luận công cụ tìm kiếm sai.

## 9. So sánh với một mốc thời gian

### Mốc biểu diễn trực tiếp

GNU find hỗ trợ `-newermt`, so mtime của đối tượng với một thời điểm được phân tích từ chuỗi:

```bash
find "$lab_find_dir" -type f \
  -newermt '1 hour ago' -print
```

Ngay sau chuẩn bị, tập kết quả giống ví dụ gần một giờ ở trên, vì các timestamp không sát biên. Chuỗi tương đối được diễn giải ở lần chạy; hôm sau chạy lại không còn giữ cùng cửa sổ như hôm nay.

Ví dụ một khoảng thời gian cố định để đọc cú pháp:

```bash
find "$lab_find_dir" -type f \
  -newermt '2026-12-01 00:00:00 +0700' \
  ! -newermt '2026-12-02 00:00:00 +0700' -print
```

Hai ngày ở đây là **mốc minh họa**, không phải thời gian bắt buộc của các tệp lab. Phép thứ nhất đòi hỏi mtime lớn hơn mốc đầu; phủ định phép thứ hai giữ mtime nhỏ hơn hoặc bằng mốc cuối. Cửa sổ đúng của biểu thức là **(mốc đầu, mốc cuối]**, không phải một khoảng có dấu bằng ở đầu.

Khi công việc yêu cầu [đầu, cuối) hoặc xử lý bản ghi sát đúng ranh giới, phải thiết kế điều kiện phù hợp theo độ chính xác timestamp; không đổi cách diễn giải chỉ vì tên ngày trông đúng.

### Mốc bằng tệp tham chiếu

Tạo một tệp mốc ngoài các thư mục nội dung:

```bash
touch -m -d '1 hour ago' -- "$lab_find_dir/reference.marker"
```

So các tệp trong `docs` với mtime của mốc:

```bash
find "$lab_find_dir/docs" -type f \
  -newer "$lab_find_dir/reference.marker" -print
```

Kết quả là `docs/recent.txt`. `-newer` yêu cầu mới hơn, không nhận trường hợp bằng timestamp của tệp tham chiếu.

Từ bước này lab có thêm `reference.marker`. Khi đối chiếu số lượng toàn cây với bảng ban đầu, phải loại mục bổ sung hoặc giới hạn điểm bắt đầu như ví dụ. Một bộ dữ liệu thay đổi do chính bài tập cũng làm kết quả thay đổi.

## 10. Kích thước: byte, KiB, MiB và làm tròn

`-size` kiểm tra kích thước logic từ metadata, không trực tiếp đo số khối đang chiếm trên đĩa. Các hậu tố thông dụng của GNU find:

| Hậu tố | Đơn vị |
| --- | --- |
| `c` | 1 byte |
| `k` | 1024 byte, tức KiB |
| `M` | 1048576 byte, tức MiB |
| `G` | 1073741824 byte, tức GiB |
| Không có hậu tố | Khối 512 byte |

Các đơn vị lớn hơn byte được **làm tròn lên** trước khi so số đơn vị. Đồng thời:

- `n`: bằng n đơn vị sau làm tròn.
- `+n`: lớn hơn n đơn vị.
- `-n`: nhỏ hơn n đơn vị.

Không đưa dấu `=` vào trước số để biểu thị bằng. Quy tắc kích thước và các trường hợp tệp thưa được mô tả trong [find(1)](https://www.man7.org/linux/man-pages/man1/find.1.html).

### Một ví dụ biên dễ thấy

```bash
find "$lab_find_dir/docs" -type f -size 1k -print
```

Trong `docs`, `recent.txt` có 512 byte và `ghi chu.txt` có 64 byte đều được làm tròn lên thành 1 KiB để kiểm tra. `old.txt` có 1025 byte thành 2 KiB, nên không khớp.

Vì thế `-size 1k` không có nghĩa “đúng 1024 byte”. Muốn đúng 1024 byte:

```bash
find "$lab_find_dir" -type f -size 1024c -print
```

Tệp mẫu khớp là `logs/service.LOG`.

### Bẫy -size -1M

`-size -1M` chỉ khớp kích thước 0 trong tệp thường: một tệp không rỗng dù rất nhỏ đã được làm tròn lên ít nhất 1 MiB. Nó **không** có nghĩa mọi tệp nhỏ hơn 1048576 byte.

Muốn nhỏ hơn 1 MiB theo byte:

```bash
find "$lab_find_dir/docs" -type f -size -1048576c -print
```

Muốn lớn hơn 1 MiB:

```bash
find "$lab_find_dir" -type f -size +1048576c -print
```

Với bộ mẫu, lệnh thứ hai chọn `archive/backup.tar`. Dùng byte giúp người đọc thấy ranh giới chính xác, không phải đoán ý nghĩa làm tròn của đơn vị.

## 11. Viết khoảng kích thước chính xác

Tìm tệp có kích thước từ **1024 đến 1048576 byte, gồm cả hai đầu**:

```bash
find "$lab_find_dir" -type f \
  -size +1023c -size -1048577c -print
```

Giải thích:

- Lớn hơn 1023 byte nghĩa là ít nhất 1024 byte.
- Nhỏ hơn 1048577 byte nghĩa là nhiều nhất 1048576 byte.
- Hai điều kiện được kết hợp AND.

Các tệp mẫu khớp là `docs/old.txt` và `logs/service.LOG`; bản backup 2 MiB vượt cận trên. Nếu đã tạo tệp mốc hay cơ sở dữ liệu khác, một mục thêm có kích thước phù hợp cũng có thể khớp, nên cần dùng đúng phạm vi dữ liệu đang xét.

Có thể kiểm tra tệp rỗng bằng:

```bash
find "$lab_find_dir" -type f -empty -print
```

`-empty` dùng được cả cho thư mục rỗng; thêm `-type f` để câu hỏi chỉ nói về tệp. Với bộ ban đầu, kết quả là `empty.dat`. Tệp mốc tạo bằng `touch` sau đó cũng rỗng, nên cần hiểu vì sao nó xuất hiện nếu chạy ví dụ này muộn hơn.

Không dùng dung lượng in bởi `du` làm căn cứ duy nhất để bác bỏ `-size`: `du` thường phản ánh khối thực dùng, trong khi tệp thưa của lab có kích thước logic lớn nhưng ít khối được cấp phát.

## 12. Kết hợp tên, thời gian và kích thước

Câu hỏi: trong cây `logs`, tìm tệp có đuôi `.log` không phân biệt hoa/thường, được sửa trong một giờ gần đây và ít nhất 1024 byte.

```bash
find "$lab_find_dir/logs" -type f -iname '*.log' \
  -mmin -60 -size +1023c -print
```

Kết quả là `logs/service.LOG`. Thu hẹp điểm bắt đầu làm phạm vi rõ ràng và giảm việc duyệt các nhánh không liên quan.

Câu hỏi khác: tệp `.txt` trong `docs` trên 1000 byte và cũ hơn khoảng hai giờ:

```bash
find "$lab_find_dir/docs" -type f -name '*.txt' \
  -size +1000c -mmin +120 -print
```

Kết quả là `docs/old.txt`.

Để chẩn đoán khi không thấy mục mong đợi, không đổi cả bốn điều kiện cùng lúc. Giữ nguyên điểm bắt đầu, chạy kiểm tra loại/tên, thêm kích thước, rồi thêm thời gian. Bước nào loại mất tệp sẽ cho biết giả định cần kiểm tra.

Một tệp có thể thỏa lúc được duyệt nhưng bị tiến trình khác sửa ngay sau đó. Kết quả tìm kiếm không phải khóa dữ liệu và không phải cam kết thuộc tính còn giữ nguyên ở mọi bước tiếp theo.

## 13. Bỏ qua nhánh và giới hạn phạm vi duyệt

Nếu `cache` có nhiều dữ liệu không cần tìm, dùng `-prune`:

```bash
find "$lab_find_dir" \
  -path "$lab_find_dir/cache" -prune -o \
  -type f -iname '*.log' -print
```

Khi gặp đúng thư mục cache, nhánh đầu thực hiện prune, không đi sâu vào đó; nhánh sau xử lý các mục còn lại. Kết quả log là `logs/service.LOG`, không có `cache/skip.log`.

Viết `! -path '*/cache/*'` có thể loại những đường dẫn đó khỏi **kết quả**, nhưng không nhất thiết tránh việc duyệt cây cache. Sự khác nhau quan trọng khi nhánh đó rất lớn hoặc có lỗi truy cập.

GNU find còn có `-xdev` để tránh đi xuống filesystem khác khi duyệt. Nó hữu ích trong một số tác vụ quản trị nhưng không có nghĩa đã loại mọi đường dẫn không mong muốn, mọi bind mount hay mọi dữ liệu quan trọng. Tự chọn điểm bắt đầu và nhánh loại trừ vẫn là điều kiện nền.

Chế độ mặc định không đi theo symlink khi duyệt được biểu diễn bởi `-P`. `-L` đặt trước điểm bắt đầu yêu cầu đi theo liên kết và có thể đưa việc tìm sang cây mà người viết không dự kiến. Không bật `-L` chỉ để “tìm kỹ hơn” mà chưa hiểu cấu trúc liên kết.

Bài chỉ cần cây lab riêng, không có lý do quét toàn bộ `/proc`, `/sys`, thiết bị gắn ngoài hoặc thư mục người khác.

## 14. Đầu ra cho người đọc và cho chương trình

### In thuộc tính để hiểu kết quả

GNU `-printf` cho phép chọn trường:

```bash
find "$lab_find_dir/docs" -type f \
  -printf '%s byte\t%TY-%Tm-%Td %TH:%TM:%TS\t%P\n'
```

Ở đây:

- `%s`: kích thước byte.
- Các trường `%T...`: mtime theo định dạng đã chọn.
- `%P`: đường dẫn tương đối so với điểm bắt đầu.

Không có bảo đảm thứ tự sắp xếp. Tên chứa tab/newline có thể làm bảng văn bản khó đọc; bảng phù hợp để quan sát dữ liệu mẫu đã biết, không phải định dạng tuần tự hóa mọi tên tệp.

### Không tách đường dẫn tùy ý bằng khoảng trắng

Dữ liệu lab có `ghi chu.txt` để nhắc rằng một tên tệp có thể có dấu cách. Vì vậy mẫu `for item in $(find ...)` có thể tách một đường dẫn thành nhiều từ và không phù hợp để xử lý tên tùy ý.

Đầu ra cho công cụ nên có ranh giới không nhập nhằng. Dạng NUL dùng `-print0`:

```bash
find "$lab_find_dir/docs" -type f -print0 |
  xargs -0 -r stat --format='%s byte %n' --
```

Trong GNU `xargs`, `-0` đọc ranh giới NUL; `-r` tránh chạy lệnh khi không có đối số. NUL không thể nằm trong tên tệp Linux nên phân biệt tên chắc chắn hơn newline. Lệnh `stat` chỉ đọc thuộc tính; phần hiển thị của nó vẫn dành cho người xem.

Một cách không cần qua danh sách văn bản:

```bash
find "$lab_find_dir/docs" -type f \
  -exec stat --format='%s byte %n' -- {} +
```

`{}` nhận các tên tìm được; `+` gom nhiều đối số phù hợp vào từng lần gọi. Bài chỉ dùng lệnh đọc để minh họa truyền đường dẫn đúng. Đừng thay phần lệnh đó bằng xóa/sửa hàng loạt trước khi hiểu phạm vi, thứ tự biểu thức và các thay đổi có thể xảy ra giữa tìm và xử lý.

`-print0` và truyền đối số đúng không tự bảo vệ khỏi việc chọn sai cây hoặc chọn sai điều kiện. Chúng giải quyết cách biểu diễn tên, không quyết định mục tiêu công việc.

## 15. locate và chỉ mục tên tệp

Kiểm tra có công cụ nào:

```bash
command -v locate
command -v plocate
locate --version
```

Nếu không có `locate`, thông báo thiếu lệnh không phải bằng chứng rằng hệ thống không tìm tệp được: `find` vẫn dùng độc lập. Trên máy Ubuntu được phép cài phần mềm, có thể cài gói:

```bash
sudo apt install plocate
```

Cài gói là thay đổi quản trị riêng. Không cần quyền cao để chạy các truy vấn thông thường sau khi công cụ và chỉ mục phù hợp đã được chuẩn bị.

Ví dụ truy vấn:

```bash
locate 'sshd_config'
locate -b -i 'service.log'
locate -e 'sshd_config'
```

Các ví dụ này dùng chỉ mục toàn máy nên không có danh sách kết quả cố định:

- Chuỗi đơn giản thường được tìm như một phần của đường dẫn.
- `-b` chỉ khớp phần tên cuối; `-i` bỏ phân biệt hoa/thường theo khả năng của bản cài.
- `-e` kiểm tra sự tồn tại của các mục ứng viên tại thời điểm tra cứu.

Trong plocate, nếu mẫu có ký tự glob thì nó được xét như mẫu glob; vẫn phải quote để Bash không mở rộng trước. Nhiều mẫu trong một truy vấn plocate có nghĩa phải khớp tất cả, khác một số bản locate khác. Vì vậy xác định implementation bằng `--version` và đọc `man locate` trước khi dùng cú pháp nâng cao.

Các hành vi khớp mẫu và sự khác biệt với mlocate được mô tả trong [hướng dẫn chính thức plocate](https://plocate.sesse.net/plocate.1.html).

### Vì sao không thấy tệp vừa tạo?

Một truy vấn locate chỉ tìm trong dữ liệu đã được lập chỉ mục. Nó có thể:

- Chưa thấy tệp tạo sau lần cập nhật.
- Còn tên của tệp đã đổi tên hoặc bị xóa.
- Không có các thư mục bị cấu hình loại khỏi quá trình lập chỉ mục.
- Lọc kết quả theo quyền thấy đường dẫn của người gọi.

`locate -e` có thể loại ứng viên không còn tồn tại; nó không bổ sung tên mới chưa có trong chỉ mục. Không có kết quả chưa đủ kết luận tệp không tồn tại.

## 16. updatedb: cập nhật đúng phạm vi

`updatedb` xây dựng hoặc cập nhật cơ sở dữ liệu cho locate. Chỉ mục mặc định thường được cập nhật theo lịch của hệ thống; có thể dùng `systemctl list-timers --all` để xem các timer hiện có, thay vì đoán mọi máy chạy đúng cùng một thời điểm.

Nếu được phép cập nhật chỉ mục toàn máy, lệnh thường dùng là:

```bash
sudo updatedb
```

Nó có thể gây I/O đáng kể và vẫn tuân theo các cấu hình loại trừ. Không chạy lại sau mỗi truy vấn rỗng như một thói quen; trước hết xác định tuổi dữ liệu, phạm vi và quyền.

Trên Ubuntu dùng plocate, các biến như `PRUNEPATHS`, `PRUNEFS`, `PRUNENAMES` và chính sách bind mount kiểm soát phần nào được duyệt. Thư mục tạm có thể nằm trong diện bị loại, vì vậy không kỳ vọng chỉ mục mặc định luôn chứa lab của bài.

### Tùy chọn thực hành với chỉ mục riêng

Khi đã có **plocate cùng updatedb của nó**, có thể lập chỉ mục chỉ cây lab, không cần quét toàn máy. Lệnh sau đặt rõ các lựa chọn prune cho dữ liệu mẫu:

```bash
updatedb -l 0 \
  -U "$lab_find_dir" \
  -o "$lab_find_dir/lab-locate.db" \
  --prunepaths '' --prunefs '' --prunenames '' \
  --prune-bind-mounts no
```

Chỉ tiếp tục khi lệnh thành công. Đây là cơ sở dữ liệu riêng trong thư mục lab do mình sở hữu. `-l 0` bỏ cơ chế kiểm tra visibility của chỉ mục này; ai có thể đọc tệp cơ sở dữ liệu có thể biết các tên được lưu trong đó. Không dùng cách chia sẻ đó để lập chỉ mục dữ liệu riêng tư hoặc thư mục người khác.

Tra chỉ mục riêng:

```bash
locate -d "$lab_find_dir/lab-locate.db" -b 'recent.txt'
```

Nếu môi trường có `LOCATE_PATH` thêm cơ sở dữ liệu khác, giới hạn nó cho phép thử:

```bash
env -u LOCATE_PATH locate \
  -d "$lab_find_dir/lab-locate.db" -b 'recent.txt'
```

Tệp `docs/recent.txt` được tạo trước chỉ mục nên phải có thể được tìm trong cây lab đã lập chỉ mục đúng. Các tùy chọn lập chỉ mục riêng và chính sách loại trừ được mô tả trong [updatedb của plocate trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/updatedb.plocate.8.html).

Tạo một tên mới **sau** lần cập nhật:

```bash
touch -- "$lab_find_dir/docs/after-index.txt"
find "$lab_find_dir/docs" -type f -name 'after-index.txt' -print
```

`find` thấy ngay tên mới. Tra đúng chỉ mục cũ có thể chưa thấy:

```bash
env -u LOCATE_PATH locate \
  -d "$lab_find_dir/lab-locate.db" -b 'after-index.txt'
```

Chạy lại lệnh xây chỉ mục riêng, rồi truy vấn lần nữa để quan sát tên xuất hiện. Không cần xóa tệp nào để học sự chênh lệch này.

Từ phần này lab có thêm tệp marker, tệp chỉ mục và tệp sau-index; không dùng số “tám tệp ban đầu” để đánh giá mọi truy vấn toàn cây nữa.

## 17. Không có kết quả khác tìm kiếm thất bại

Với `find`, duyệt hoàn tất nhưng không có mục thỏa điều kiện vẫn có thể trả mã 0. Ngược lại, có vài dòng kết quả không chứng minh đã duyệt mọi nhánh nếu stderr đồng thời báo lỗi quyền hoặc lỗi filesystem.

Trên cây lab:

```bash
find "$lab_find_dir/docs" -type f -name 'khong-co-ten-nay' -print
lab_rc=$?
printf 'find status=%s\n' "$lab_rc"
```

Nếu không gặp lỗi vận hành, không có đường dẫn được in và mã vẫn là 0. Ý nghĩa là phép tìm đã thực hiện được, không phải “đã tìm thấy ít nhất một tệp”.

Plocate có thể dùng mã khác 0 khi không có kết quả, cũng như khi có lỗi. Đọc stderr và tài liệu implementation để phân biệt. Không mang quy tắc mã của `grep` hoặc `find` sang `locate` theo suy đoán.

Khi cần lưu lỗi của một lần tìm trong lab:

```bash
find "$lab_find_dir/docs" -type f -name '*.txt' \
  -print 2> "$lab_find_dir/find-errors.log"
lab_rc=$?
printf 'status=%s\n' "$lab_rc"
```

Tệp lỗi được đặt ngoài cây `docs` đang tìm để không tự trở thành một ứng viên trong truy vấn đó. Xem nội dung nếu mã báo lỗi. Đừng luôn thêm `2>/dev/null` rồi tuyên bố không còn lỗi; việc ẩn chẩn đoán không làm phép tìm đầy đủ hơn.

Nếu đưa `find` vào pipeline, `$?` mặc định có thể là mã của lệnh cuối, làm che lỗi của find. Khi cần đánh giá độ đầy đủ, dùng cơ chế kiểm tra trạng thái thích hợp của Bash như `pipefail` hoặc tránh thêm pipeline không cần thiết.

## 18. Bài tập dự đoán trước khi chạy

### Điều kiện

Dùng dữ liệu ngay sau phần chuẩn bị ban đầu hoặc giới hạn truy vấn theo đúng nhánh được nêu. Với câu theo thời gian, chạy khi tuổi của các tệp còn nằm xa ngưỡng. Bỏ qua thứ tự in; chỉ đối chiếu tập tên.

### Đề bài

1. Tìm mọi tệp `.txt` trong cây lab. Có lấy `.hidden.txt` không?
2. Tìm tệp `.log` không phân biệt hoa/thường. Thu hẹp kết quả bằng cách loại toàn bộ cây `cache` khỏi duyệt.
3. Trong `docs`, tệp nào khớp `-size 1k` và tệp nào khớp `-size 1024c`?
4. Viết bộ lọc tệp từ 1024 đến 1048576 byte, gồm cả hai biên.
5. Tệp 49 giờ tuổi có khớp `-mtime 1`, `-mtime 2`, `-mtime +1` không?
6. Tìm tệp trong `logs` vừa sửa trong một giờ và có kích thước ít nhất 1024 byte.
7. Tại sao `locate -e` vẫn không thấy một tệp vừa tạo sau lần lập chỉ mục?
8. Nếu không có kết quả từ `find`, làm sao phân biệt không có mục khớp với một lần duyệt thiếu do lỗi quyền?

### Hướng đối chiếu

**Câu 1:** Có bốn tệp theo bộ ban đầu: `.hidden.txt`, `docs/recent.txt`, `docs/old.txt`, `docs/ghi chu.txt`. GNU find áp mẫu `-name` cho cả tên bắt đầu dấu chấm; giữ `*.txt` trong quote.

**Câu 2:** Trước prune có `logs/service.LOG` và `cache/skip.log`. Dùng biểu thức `-path "$lab_find_dir/cache" -prune -o ... -print` để ngăn xuống cache; còn `logs/service.LOG`.

**Câu 3:** `recent.txt` và `ghi chu.txt` khớp `1k` vì làm tròn lên. Không tệp nào trong `docs` đúng 1024 byte; tệp đúng kích thước đó của bộ lab nằm ở `logs/service.LOG`.

**Câu 4:** Dùng `-type f -size +1023c -size -1048577c`. Theo dữ liệu ban đầu, `docs/old.txt` và `logs/service.LOG` nằm trong khoảng. Cần tính thêm các tệp phát sinh nếu truy vấn toàn cây sau các phần bổ sung.

**Câu 5:** Không khớp `-mtime 1`; khớp `-mtime 2` và `-mtime +1`. Tuổi 49 giờ nằm trong nhóm từ 48 đến trước 72 giờ.

**Câu 6:** `find "$lab_find_dir/logs" -type f -iname '*.log' -mmin -60 -size +1023c -print` chọn `service.LOG` ngay sau chuẩn bị.

**Câu 7:** `-e` chỉ kiểm tra ứng viên đã có trong cơ sở dữ liệu. Nó không duyệt lại để phát hiện tên chưa được chỉ mục; cần cập nhật đúng chỉ mục hoặc dùng `find` với phạm vi thích hợp.

**Câu 8:** Xem stderr, mã kết thúc và phạm vi quyền của lần duyệt. Không có mục khớp có thể vẫn là mã 0; có kết quả kèm lỗi không đủ chứng minh mọi nhánh đã được kiểm tra.

## 19. Áp dụng khi chẩn đoán Ubuntu

Khi điều tra tệp lớn, thay đổi gần một lần nâng cấp hoặc tìm bản cấu hình, bắt đầu từ cây liên quan và giữ phép tìm ở chế độ quan sát. Chọn tên, loại đối tượng, timestamp và đơn vị kích thước theo câu hỏi cụ thể.

Trước khi tin một kết quả rỗng, xem phạm vi duyệt, quyền, chữ hoa/thường, ranh giới thời gian và tuổi chỉ mục. Trước khi dùng danh sách cho chương trình khác, giữ đúng ranh giới tên bằng đối số trực tiếp hoặc NUL. Một phép tìm hữu ích không chỉ in ra đường dẫn; nó cần làm rõ dữ liệu nào đã được xét và điều kiện nào khiến đường dẫn đó được chọn.