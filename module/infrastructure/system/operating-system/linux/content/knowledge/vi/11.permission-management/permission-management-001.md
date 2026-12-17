# Quyền đọc, ghi, thực thi trên tệp và thư mục

Trên Linux, cùng ba ký hiệu `r`, `w`, `x` nhưng tác dụng phụ thuộc đối tượng là tệp hay thư mục. Quyền đọc một tệp cho phép đọc nội dung; quyền đọc một thư mục liên quan đến danh sách tên bên trong. Quyền ghi tệp liên quan đến dữ liệu của tệp; quyền ghi thư mục liên quan đến những mục tên được tạo, xóa hoặc đổi.

Hiểu sự khác biệt này giúp giải thích những tình huống tưởng như mâu thuẫn: tệp có quyền đọc nhưng không mở được, thư mục không liệt kê được nhưng vẫn truy cập được một tệp đã biết tên, hoặc tệp không cho ghi nội dung nhưng vẫn bị xóa.

Bài học dùng Ubuntu và Bash để minh họa. Trọng tâm là mô hình quyền cơ bản của người dùng thông thường trên hệ thống tệp Linux như ext4. ACL, các bit đặc biệt và cơ chế bảo vệ khác được nhận diện khi chúng làm thay đổi kết luận, không triển khai chi tiết trong bài này.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc ba nhóm quyền của chủ sở hữu, nhóm sở hữu và người khác.
- Giải thích `r`, `w`, `x` trên tệp thông thường và trên thư mục.
- Kiểm tra quyền đi qua các thư mục của một đường dẫn.
- Phân biệt sửa nội dung, tạo mới, xóa tên và đổi tên tệp.
- Phân tích quyền cần thiết cho một thao tác cụ thể thay vì đánh giá chung là “có quyền”.
- Thực hành trong một thư mục riêng và đối chiếu kết quả bằng danh tính hiện tại.

## 1. Bắt đầu từ danh tính thực hiện thao tác

Hệ điều hành kiểm tra quyền của tiến trình đang thao tác, chẳng hạn tiến trình `cat` hoặc trình soạn thảo. Một tài khoản được cấp nhóm mới không có nghĩa mọi tiến trình cũ đã nhận danh sách nhóm mới.

Trong các ví dụ cơ bản, dùng:

```bash
id
id -u
id -G
```

Ghi lại UID và các GID của phiên. Trên Linux, kiểm tra tệp sử dụng filesystem UID/GID và nhóm bổ sung; các filesystem ID thông thường trùng effective ID. Bài học xét trường hợp thông thường đó, không có thay đổi danh tính đặc biệt. [credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html)

Tệp và thư mục đều có UID chủ sở hữu, GID nhóm sở hữu và các bit mode. Tên người dùng hoặc nhóm được hiển thị là kết quả phân giải các số ID. [inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html)

Vì vậy, một bài toán quyền luôn cần ít nhất ba dữ kiện:

1. Tiến trình đang mang danh tính nào?
2. Nó yêu cầu thao tác nào?
3. Những đối tượng nào tham gia vào đường dẫn và thao tác đó?

Chỉ nhìn tên người dùng đăng nhập hoặc chỉ nhìn một dòng mode của tệp cuối thường chưa đủ.

## 2. Đọc chuỗi quyền cơ bản

Ví dụ đầu ra giả định:

```text
-rw-r----- 1 lan reports 120 Dec 15 09:00 summary.txt
drwxr-x--- 2 lan reports 4096 Dec 15 09:00 reports
```

Tách phần đầu dòng thứ nhất:

```text
-   rw-   r--   ---
|    |     |     |
|    |     |     +-- others: người không khớp hai lớp trước
|    |     +-------- group: lớp nhóm sở hữu
|    +-------------- owner: chủ sở hữu
+------------------- loại đối tượng
```

Trong phạm vi bài:

| Vị trí | Ý nghĩa |
|---|---|
| Ký tự đầu `-` | Tệp thông thường |
| Ký tự đầu `d` | Thư mục |
| Bộ ba thứ nhất | Quyền của chủ sở hữu |
| Bộ ba thứ hai | Quyền của lớp nhóm |
| Bộ ba thứ ba | Quyền của người khác |
| `r` | Có quyền đọc |
| `w` | Có quyền ghi |
| `x` | Có quyền thực thi hoặc tìm kiếm, tùy loại đối tượng |
| `-` trong bộ ba | Bit quyền tương ứng chưa được đặt |

Các vị trí `r`, `w`, `x` luôn có thứ tự cố định. `r-x` là đọc và thực thi/tìm kiếm, không phải ba loại quyền được sắp xếp tùy ý.

Dùng lệnh quan sát:

```bash
ls -l summary.txt
ls -ld reports
ls -ln summary.txt
```

`-d` yêu cầu hiển thị chính thư mục, thay vì nội dung của nó. `-n` hiển thị UID/GID bằng số. [ls(1)](https://man7.org/linux/man-pages/man1/ls.1.html)

Nếu thấy ký tự loại `l` và mũi tên đến một đường dẫn, đó là liên kết tượng trưng; cần xem đối tượng đích theo thao tác đang xét. Nếu vị trí thực thi có `s`, `S`, `t` hoặc `T`, có bit đặc biệt liên quan. Không đọc chúng đơn giản như dấu `-`.

## 3. Chọn đúng lớp quyền, không cộng ba bộ lại

Trong mô hình chỉ có các bit quyền cơ bản:

1. Nếu UID của tiến trình khớp chủ sở hữu, xét bộ quyền owner.
2. Nếu không khớp owner nhưng nhóm sở hữu khớp nhóm của tiến trình, xét bộ quyền group.
3. Nếu không khớp hai lớp trên, xét bộ quyền others.

Đây không phải cơ chế “thử owner, thiếu quyền thì thử tiếp group, rồi others”. Khi đã khớp một lớp, không mượn thêm quyền từ lớp khác để bù.

Ví dụ giả định:

```text
----r----- 1 lan reports 120 Dec 15 09:00 summary.txt
```

Quyền là owner `---`, group `r--`, others `---`.

| Tiến trình | Lớp áp dụng | Có đọc được theo các bit đã cho không? |
|---|---|---|
| Lan, đúng UID chủ sở hữu, đồng thời thuộc `reports` | Owner | Không |
| Minh, UID khác, thuộc `reports` | Group | Có |
| Hoa, UID khác, không thuộc `reports` | Others | Không |

Lan khớp owner nên không chuyển sang lấy quyền group. Việc Lan là chủ có thể cho phép quản lý mode theo quy tắc riêng, nhưng không biến phép đọc hiện tại thành được cho phép khi bit owner-read đang thiếu.

Với ACL mở rộng, thuật toán còn có những mục và giới hạn khác. Bài toán chỉ dựa vào ba bộ bit cần nêu giả định không có ACL mở rộng tác động. [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html)

## 4. Ý nghĩa của `r`, `w`, `x` trên tệp thông thường

| Quyền trên tệp | Tác dụng chính | Điều không tự được cấp |
|---|---|---|
| `r` | Đọc nội dung tệp | Ghi nội dung, xóa tên, thực thi |
| `w` | Mở để ghi, sửa hoặc cắt ngắn nội dung theo thao tác | Đọc nội dung, tạo/xóa tên trong thư mục cha |
| `x` | Cho phép yêu cầu thực thi tệp như chương trình | Không tự cho đọc hoặc ghi nội dung |

Các quyền có thể kết hợp, nhưng ý nghĩa của từng quyền cần được giữ riêng.

### Đọc nội dung khác xem metadata

`cat summary.txt` yêu cầu đọc nội dung. Trong khi đó, xem metadata bằng `stat` không yêu cầu quyền đọc nội dung của chính tệp; vẫn cần quyền tìm kiếm trên các thư mục dẫn đến nó. Vì vậy bạn có thể thấy mode, kích thước và chủ sở hữu mà chưa được đọc dữ liệu bên trong. [stat(2)](https://man7.org/linux/man-pages/man2/stat.2.html)

Tên tệp có đuôi `.txt` cũng không tự cho quyền đọc. Các quyền không được suy ra từ phần mở rộng.

### Ghi có thể làm mất nội dung cũ

Xét một tệp đã tồn tại:

```bash
printf '%s\n' 'new content' > summary.txt
```

Dấu `>` thường mở tệp để ghi và cắt ngắn nội dung cũ khi mở thành công. `>>` thường ghi nối cuối. Đây đều là thao tác có thể yêu cầu quyền ghi, dù bạn không dùng trình soạn thảo. Cơ chế mở với các cờ như `O_WRONLY`, `O_TRUNC` và `O_APPEND` được mô tả trong [open(2)](https://man7.org/linux/man-pages/man2/open.2.html).

Một tiến trình chỉ được ghi có thể ghi dữ liệu mà không được đọc nội dung cũ. Tuy nhiên, ứng dụng cụ thể có thể yêu cầu thêm quyền đọc để thực hiện quy trình làm việc của nó.

Không dùng câu lệnh thử ghi lên tệp thật chỉ để “kiểm tra có quyền không”. Phần thực hành sẽ dùng dữ liệu riêng có thể bỏ.

### Thực thi cần nội dung phù hợp

Có bit `x` không làm một tệp văn bản bất kỳ trở thành chương trình hợp lệ. Với tệp script, đường thực thi trực tiếp còn liên quan đến dòng shebang và trình thông dịch; với tệp nhị phân, cần định dạng, kiến trúc và các thành phần chạy phù hợp. Việc thực thi có thể bị từ chối nếu thiếu quyền hoặc hệ thống tệp được gắn với `noexec`. [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html)

So sánh:

```bash
./report.sh
bash report.sh
```

Ở cách thứ nhất, bạn yêu cầu thực thi `report.sh`. Ở cách thứ hai, bạn thực thi Bash rồi để Bash đọc script như dữ liệu đầu vào. Vì vậy một script đọc được nhưng không có `x` vẫn có thể chạy bằng cách gọi trình thông dịch phù hợp. Bỏ bit `x` không phải biện pháp ngăn mọi khả năng diễn giải nội dung nếu người dùng vẫn đọc được nó.

Với shell script thông thường, trình thông dịch cũng cần đọc được nội dung. Không suy từ ví dụ một tệp nhị phân chỉ có `x` sang kết luận mọi script chỉ cần `x` là chạy được.

## 5. Ý nghĩa của `r`, `w`, `x` trên thư mục

Có thể hình dung thư mục chứa các mục ánh xạ **tên** đến đối tượng. Thao tác trên danh sách tên khác thao tác với nội dung tệp.

| Quyền trên thư mục | Tác dụng chính |
|---|---|
| `r` | Đọc danh sách tên các mục trong thư mục |
| `w` | Cho phép thay đổi các mục tên, thường phải kết hợp `x` để thao tác hữu ích |
| `x` | Tìm kiếm tên đã biết, đi qua thư mục và dùng thư mục làm một bước của đường dẫn |

### `r`: biết trong thư mục có những tên nào

Việc mở và đọc luồng thư mục cho phép chương trình lấy danh sách entry. Các giao diện thư mục được mô tả trong [opendir(3)](https://man7.org/linux/man-pages/man3/opendir.3.html) và [readdir(3)](https://man7.org/linux/man-pages/man3/readdir.3.html).

Quyền đọc thư mục không phải quyền đọc mọi tệp con. Một thư mục có thể cho bạn biết tên `secret.txt` nhưng tệp đó vẫn không cho bạn đọc nội dung.

Ngược lại, nếu thiếu `r` nhưng có `x`, không liệt kê được danh sách không đồng nghĩa mọi tệp con đều không truy cập được.

### `x`: tìm tên và đi qua thư mục

Với thư mục, `x` thường gọi là **search permission** hoặc quyền tìm kiếm. Nó cho phép tra một tên cụ thể trong thư mục để tiếp tục truy cập đối tượng đó.

Giả sử bạn biết đường dẫn:

```text
/srv/reports/daily.csv
```

Việc truy cập phải đi qua các thư mục dẫn đến `daily.csv`. Thiếu quyền tìm kiếm tại một bước có thể làm thao tác thất bại dù tệp cuối cho đọc. [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html)

`cd reports` cũng cần quyền tìm kiếm phù hợp. Nó không đòi hỏi bạn được phép liệt kê danh sách tất cả tên bên trong trước. [chdir(2)](https://man7.org/linux/man-pages/man2/chdir.2.html)

Do đó, `x` trên thư mục không có nghĩa “chạy thư mục như chương trình”. Đó là ý nghĩa khác với `x` trên tệp thông thường.

### `w` kết hợp `x`: thay đổi danh sách tên

Tạo một tệp mới, xóa một tên hoặc đổi tên trong thư mục đều làm thay đổi các entry. Trong trường hợp thông thường, cần `w` và `x` trên thư mục liên quan, cùng quyền đi qua các thư mục trước đó.

Không cần `r` trên thư mục chỉ để tạo hoặc xóa một tên đã biết. Bạn có thể được phép thay đổi một entry cụ thể mà không được liệt kê toàn bộ thư mục.

Một thư mục chỉ có `w` nhưng không có `x` thường không cho thực hiện những thao tác tên thông thường bạn muốn. Vì vậy, đừng hiểu “có write trên thư mục” là đã có đủ điều kiện tạo tệp.

## 6. Ma trận quyền thư mục trong trường hợp cơ bản

Giả sử các thư mục trước đó đều đi qua được, tên cần truy cập đã biết, không có ACL hoặc giới hạn bổ sung. “Đọc tệp con” trong bảng còn yêu cầu chính tệp cho phép đọc.

| Quyền đang có trên thư mục | Liệt kê tên | Truy cập tên đã biết | Tạo/xóa entry thông thường |
|---|---|---|---|
| `---` | Không | Không | Không |
| `r--` | Có thể lấy tên | Không đủ để tra metadata hoặc mở tệp con theo tên | Không |
| `--x` | Không | Có, rồi xét quyền của đối tượng con | Không |
| `r-x` | Có | Có | Không |
| `-wx` | Không | Có | Có, còn xét các điều kiện của thao tác |
| `rwx` | Có | Có | Có, còn xét các điều kiện của thao tác |

Ở trường hợp `r--`, một lệnh liệt kê dạng dài có thể in lỗi hoặc nhiều dấu hỏi khi cố lấy metadata của từng mục. Không nên dùng việc công cụ in lỗi metadata để kết luận nó chưa đọc được bất kỳ tên nào.

Ở trường hợp `--x`, muốn mở một tệp phải biết hoặc đoán đúng tên và tệp phải cho phép thao tác. Giấu danh sách tên không phải cách thay thế quyền bảo vệ nội dung.

## 7. Đường dẫn là một chuỗi kiểm tra

Xét cây giả định:

```text
/srv/
└── reports/
    └── 2026/
        └── daily.csv
```

Để mở `/srv/reports/2026/daily.csv` để đọc theo cách thông thường:

1. Tiến trình phải đi qua được các thư mục của đường dẫn.
2. Đến tệp cuối, quyền đọc của tệp phải cho phép.
3. Những lớp kiểm soát khác, nếu có, cũng phải cho phép.

Quyền của `daily.csv` không tự mở quyền đi qua `reports`. Ngược lại, quyền `r-x` trên `reports` không cấp quyền đọc nội dung `daily.csv`.

Ví dụ:

| Đối tượng | Chủ | Nhóm | Mode |
|---|---|---|---|
| `/srv` | root | root | `rwxr-xr-x` |
| `/srv/reports` | root | reports | `rwxr-x---` |
| `/srv/reports/2026` | root | reports | `rwxr-x---` |
| `daily.csv` | lan | reports | `rw-r-----` |

Giả sử `/` đi qua được, Minh thuộc nhóm `reports` và không phải chủ các đối tượng trên. Minh đi qua được các thư mục bằng quyền group-search và đọc tệp bằng group-read.

Hoa không thuộc `reports` bị chặn tại `/srv/reports` vì lớp others là `---`. Nếu chỉ đổi `daily.csv` để others-read có hiệu lực, Hoa vẫn chưa đi qua được thư mục đó.

Khi điều tra đường dẫn thật, dùng:

```bash
namei -l /srv/reports/2026/daily.csv
```

`namei` giúp lần theo từng thành phần và liên kết tượng trưng; tùy chọn `-l` hiển thị mode và chủ sở hữu để đối chiếu. [namei(1)](https://man7.org/linux/man-pages/man1/namei.1.html)

Không đổi quyền tất cả các thư mục thành mở rộng cho mọi người chỉ để vượt qua một bước bị chặn. Trước hết, xác định đúng danh tính nào cần đi qua và đúng đường dẫn nào ứng dụng đang dùng.

## 8. Sửa nội dung khác tạo, xóa và đổi tên

### Sửa một tệp đang tồn tại

Nếu tiến trình có quyền ghi vào tệp và đi qua được đường dẫn, nó có thể mở tệp để sửa nội dung dù thư mục cha không cho ghi.

Ví dụ giả định:

```text
dr-x------ 2 lan lan 4096 Dec 15 09:00 work
-rw------- 1 lan lan  120 Dec 15 09:00 work/note.txt
```

Với tiến trình của Lan và các thư mục trước đó đều đi qua được:

- Ghi trực tiếp vào nội dung `note.txt` được các bit quyền cho phép.
- Tạo một tên mới trong `work` không được cho phép vì thiếu directory-write.
- Xóa hoặc đổi tên `note.txt` cũng không được cho phép theo mô hình thông thường đó.

Điều này không có nghĩa mọi trình soạn thảo đều lưu được. Một số ứng dụng lưu bằng cách tạo tệp tạm rồi thay thế tên gốc; quy trình đó cần quyền trên thư mục cha. Cùng một mục tiêu “lưu văn bản” có thể được chương trình thực hiện bằng những thao tác hệ thống khác nhau.

### Tạo một tệp mới

Trước khi tệp tồn tại, chưa có mode riêng của tệp đó để bạn dựa vào. Việc tạo tên mới chủ yếu cần quyền trên thư mục chứa nó. Mode ban đầu còn được quyết định bởi yêu cầu của chương trình, umask và cơ chế kế thừa nếu có; không sao chép nguyên mode của thư mục xuống tệp.

Đây là điểm khác giữa hai trường hợp dùng `>`:

| Trường hợp | Quyền cơ bản cần chú ý |
|---|---|
| Tệp đã tồn tại và được mở để ghi trực tiếp | Quyền ghi của tệp cùng quyền đi qua đường dẫn |
| Tệp chưa tồn tại và phải được tạo | Quyền ghi + tìm kiếm trên thư mục cha cùng quyền đi qua đường dẫn |

### Xóa là bỏ một tên khỏi thư mục

Xóa tên một tệp bằng thao tác thông thường không yêu cầu tệp đó phải cho phép ghi nội dung. Điều quan trọng là quyền ghi và tìm kiếm trên thư mục chứa tên, cùng các điều kiện bổ sung nếu có. `unlink` mô tả việc xóa tên và những lỗi liên quan đến quyền thư mục. [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html)

Ví dụ:

```text
drwx------ 2 lan lan 4096 Dec 15 09:00 work
-r-------- 1 lan lan  120 Dec 15 09:00 work/locked.txt
```

Lan có thể không được ghi nội dung `locked.txt` bằng phép mở thông thường, nhưng vẫn được xóa tên đó trong `work` theo các bit đã cho.

Một chương trình `rm` có thể hỏi xác nhận khi thấy tệp không cho ghi. Đó là hành vi của công cụ, không làm quyền ghi tệp trở thành điều kiện bắt buộc của việc xóa tên. Tùy chọn bỏ hỏi không vượt qua quyền của nhân Linux.

Xóa tên cũng không bảo đảm dữ liệu được giải phóng ngay: còn có thể có liên kết khác hoặc tiến trình đang giữ tệp mở. Việc cần nhớ trong bài là không đồng nhất “bỏ tên” với “ghi nội dung”.

### Đổi tên thường kiểm tra các thư mục liên quan

Đổi `old.txt` thành `new.txt` trong cùng thư mục thay đổi entry trong thư mục đó. Đổi giữa hai thư mục trên cùng hệ thống tệp liên quan đến quyền ở cả thư mục nguồn và đích. Đổi tên không nhất thiết yêu cầu quyền ghi nội dung của tệp được đổi tên. [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html)

Di chuyển giữa hai hệ thống tệp có thể phải thực hiện bằng chép rồi xóa, nên yêu cầu quyền và các bước không còn giống một phép rename đơn thuần.

Khi phân tích thao tác, ghi rõ “đổi tên trong cùng thư mục”, “chuyển sang thư mục khác trên cùng hệ thống tệp” hay “chép sang hệ thống tệp khác”. Chỉ dùng một từ “move” dễ làm bỏ sót điều kiện.

## 9. Bảng suy luận theo thao tác

Bảng dưới xét người dùng thông thường, không có ACL mở rộng, bit đặc biệt hoặc lớp hạn chế khác. Mọi thao tác dùng đường dẫn còn cần quyền tìm kiếm trên các thư mục trước đối tượng.

| Thao tác | Trên tệp cuối | Trên thư mục chứa tên |
|---|---|---|
| Đọc nội dung tệp đã tồn tại | `r` | `x` để tìm tên; không bắt buộc `r` nếu đã biết tên |
| Ghi trực tiếp vào tệp đã tồn tại | `w` | `x` để tìm tên; không bắt buộc `w` của thư mục |
| Thực thi trực tiếp tệp | `x` và các điều kiện thực thi phù hợp | `x` |
| Liệt kê tên các mục | Không yêu cầu đọc nội dung từng tệp con | `r` của thư mục được liệt kê |
| Xem metadata của tệp đã biết tên | Không cần `r` của chính tệp | `x` |
| Tạo tệp mới | Chưa có quyền của tệp mới trước khi tạo | `w+x` |
| Xóa tên tệp thông thường | Không bắt buộc `w` trên tệp | `w+x` |
| Đổi tên tệp trong cùng thư mục | Không bắt buộc `w` trên tệp | `w+x` |
| Vào thư mục bằng `cd` | Đối tượng cuối là thư mục | `x` trên thư mục đích và các thư mục cần đi qua |

Bảng giúp tách thao tác, không thay thế toàn bộ quy tắc của mọi chương trình. Chẳng hạn chép tệp cần đọc nguồn và tạo hoặc ghi đích; một chương trình sao lưu có thể còn cần giữ metadata; trình soạn thảo có thể cần tạo tệp tạm.

## 10. Khi ba bộ quyền chưa giải thích hết kết quả

Trước khi kết luận Linux bỏ qua quyền, kiểm tra những yếu tố có thể làm mô hình cơ bản chưa đủ:

- **Đặc quyền:** root và capabilities có thể vượt qua một số kiểm tra quyền thông thường. Kiểm thử bằng `sudo` không phản ánh đúng người dùng bị từ chối. [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html)
- **ACL:** có thể có mục cấp quyền cụ thể và mask; chuỗi mode ngắn chưa mô tả đủ mọi quan hệ.
- **Sticky bit:** thường gặp trên thư mục dùng chung như `/tmp`, hạn chế xóa hoặc đổi tên mục của người khác dù có quyền ghi thư mục. [chmod(1)](https://man7.org/linux/man-pages/man1/chmod.1.html)
- **Trạng thái hệ thống tệp hoặc đối tượng:** gắn chỉ đọc, thuộc tính immutable hay các cơ chế hạn chế khác có thể chặn ghi/xóa.
- **Chính sách bảo vệ bổ sung:** cơ chế kiểm soát truy cập hoặc sandbox của ứng dụng có thể đặt thêm giới hạn.
- **Đường dẫn có liên kết:** cần phân biệt metadata của liên kết với đối tượng đích.

Trên Linux, mode `rwxrwxrwx` thường thấy ở liên kết tượng trưng thông thường không cấp toàn quyền lên tệp đích. Quyền của đích và việc đi qua đường dẫn vẫn cần được kiểm tra. [symlink(7)](https://man7.org/linux/man-pages/man7/symlink.7.html)

Một lưu ý về thời điểm: bỏ quyền khỏi mode không đồng nghĩa mọi tiến trình đã mở tệp trước đó lập tức mất khả năng dùng file descriptor đang có. Việc mở mới và việc dùng một tham chiếu đã được cấp là những trạng thái khác nhau. Khi thu hồi quyền trong hệ thống đang chạy, cần xét cả tiến trình và phiên liên quan.

## 11. Thực hành trong một thư mục mới

Phần này có tạo, sửa và xóa một số tệp thử. Chỉ thao tác trên thư mục mới do chính các lệnh dưới tạo ra; không thay đường dẫn bằng thư mục dữ liệu thật.

Dùng một tài khoản Ubuntu thông thường, không dùng `sudo` và không thực hiện trong phiên root. Chạy từng nhóm lệnh để quan sát; các lần báo thiếu quyền bên dưới là kết quả được dự đoán.

### Bước 1: tạo vùng thực hành

Kiểm tra danh tính:

```bash
id
id -u
```

Nếu UID là `0`, dùng phiên của người dùng thông thường cho bài thực hành. Root có thể làm kết quả kiểm tra khác với mô hình đang học.

Trong cùng một phiên Bash:

```bash
lab_root=$(mktemp -d "$HOME/linux-permissions.XXXXXX")
printf 'lab_root=%s\n' "$lab_root"
ls -ld -- "$lab_root"
```

Chỉ tiếp tục khi lệnh tạo thư mục thành công và đường dẫn in ra đúng là một thư mục mới dưới home của bạn. Giữ nguyên biến `lab_root` trong phiên này.

Tạo dữ liệu:

```bash
mkdir -- "$lab_root/box"
printf '%s\n' 'first line' > "$lab_root/note.txt"
printf '%s\n' 'known content' > "$lab_root/box/known.txt"
chmod u=rwx,go= -- "$lab_root" "$lab_root/box"
chmod u=rw,go= -- "$lab_root/note.txt" "$lab_root/box/known.txt"
```

Trong các lệnh `chmod` ở bài này, `u` là owner, `g` là group, `o` là others; `=` đặt các quyền được nêu cho lớp đã chỉ định. Các mode chỉ áp dụng vào đối tượng thử đã biết. Cú pháp được mô tả trong [chmod(1)](https://man7.org/linux/man-pages/man1/chmod.1.html).

### Bước 2: đọc được nhưng không ghi nội dung

```bash
chmod u=r,go= -- "$lab_root/note.txt"
cat -- "$lab_root/note.txt"
printf '%s\n' 'second line' >> "$lab_root/note.txt"
```

Dự đoán:

- `cat` đọc được `first line`.
- Phép ghi nối bị từ chối với người dùng thông thường trong mô hình đang xét.
- Việc tệp thuộc sở hữu của bạn không làm phép ghi tự được cho phép khi owner-write bị bỏ.

Khôi phục quyền ghi cho tệp thử và thử lại:

```bash
chmod u=rw,go= -- "$lab_root/note.txt"
printf '%s\n' 'second line' >> "$lab_root/note.txt"
cat -- "$lab_root/note.txt"
```

Lúc này tệp có hai dòng. Người sở hữu đã thay mode có chủ đích rồi mới ghi; đó là thao tác quản lý quyền riêng với thao tác ghi nội dung.

### Bước 3: thư mục có `r` nhưng thiếu `x`

```bash
chmod u=r,go= -- "$lab_root/box"
command ls -1 --color=never -- "$lab_root/box"
cat -- "$lab_root/box/known.txt"
```

Dự đoán:

- Phép liệt kê chỉ tên có thể lấy tên `known.txt`.
- `cat` bị từ chối vì không tra được tên tệp qua `box` khi thiếu search.
- Dùng `ls -l` có thể phát sinh thêm lỗi khi công cụ cố đọc metadata các mục con.

`command ls` tránh alias shell mang tên `ls`; `--color=never` giúp phép liệt kê không cần thêm hành vi màu dựa trên loại đối tượng. Đầu ra lỗi chi tiết có thể khác theo bản triển khai công cụ, nhưng cần phân biệt việc lấy tên với việc truy cập đối tượng con.

### Bước 4: thư mục có `x` nhưng thiếu `r`

```bash
chmod u=x,go= -- "$lab_root/box"
command ls -1 --color=never -- "$lab_root/box"
cat -- "$lab_root/box/known.txt"
```

Dự đoán:

- Liệt kê danh sách tên bị từ chối.
- `cat` vẫn đọc được tệp đã biết chính xác tên vì `box` cho tìm kiếm và `known.txt` cho đọc.

Bạn có thể kiểm tra vào thư mục bằng một shell con:

```bash
(
    cd -- "$lab_root/box" &&
    pwd
)
```

Dấu ngoặc tạo ngữ cảnh shell con để việc `cd` không đổi thư mục làm việc của shell cha. Việc vào được thư mục không có nghĩa được liệt kê mọi tên trong nó.

### Bước 5: `w+x` trên thư mục không cần `r` để thao tác tên đã biết

```bash
chmod u=wx,go= -- "$lab_root/box"
printf '%s\n' 'temporary' > "$lab_root/box/new.txt"
mv -- "$lab_root/box/new.txt" "$lab_root/box/renamed.txt"
rm -- "$lab_root/box/renamed.txt"
```

Các thao tác tạo, đổi tên và xóa entry đã biết được các quyền owner-write và owner-search cho phép. Bạn vẫn không có directory-read để liệt kê toàn bộ tên.

Khôi phục quyền để quan sát:

```bash
chmod u=rwx,go= -- "$lab_root/box"
ls -la -- "$lab_root/box"
```

Trong dữ kiện đã tạo, `known.txt` còn lại; tệp `renamed.txt` đã bị xóa.

### Bước 6: tệp không có `w` vẫn có thể bị xóa tên

Tạo một tệp riêng để xóa:

```bash
printf '%s\n' 'disposable' > "$lab_root/box/locked.txt"
chmod u=r,go= -- "$lab_root/box/locked.txt"
ls -l -- "$lab_root/box/locked.txt"
rm -f -- "$lab_root/box/locked.txt"
```

Lệnh `rm -f` ở đây chỉ nhắm đúng tệp thử vừa tạo; không xóa đệ quy. Nó tránh câu hỏi xác nhận của công cụ với tệp không cho ghi, không cấp thêm quyền hệ thống.

Vì owner có `w+x` trên `box`, việc bỏ tên được cho phép trong mô hình đã nêu. Sau đó:

```bash
if [ ! -e "$lab_root/box/locked.txt" ]; then
    printf '%s\n' 'locked.txt no longer has this name'
fi
```

Kết quả minh họa rằng file-write không phải quyền “chống xóa”. Muốn kiểm soát thay đổi tên phải xem thư mục chứa tên cùng những cơ chế liên quan.

### Bước 7: thực thi trực tiếp và đọc script bằng Bash

Tạo một script thử vô hại:

```bash
printf '%s\n' '#!/bin/bash' "printf '%s\n' 'script ran'" > "$lab_root/run.sh"
chmod u=rw,go= -- "$lab_root/run.sh"
"$lab_root/run.sh"
bash "$lab_root/run.sh"
```

Dự đoán:

- Chạy trực tiếp bị từ chối vì script chưa có bit thực thi.
- Bash đọc script và in `script ran`.

Thêm bit thực thi cho owner:

```bash
chmod u=rwx,go= -- "$lab_root/run.sh"
"$lab_root/run.sh"
```

Trong môi trường cho phép thực thi ở vị trí này, script chạy trực tiếp được. Nếu vẫn bị từ chối, kiểm tra quyền toàn đường dẫn và những giới hạn thực thi như `noexec`; không mở quyền cho group hoặc others theo phản xạ.

### Bước 8: dọn đúng các đối tượng đã tạo

Sau khi đã đối chiếu kết quả và không thêm dữ liệu riêng vào thư mục thử:

```bash
chmod u=rwx -- "$lab_root/box"
chmod u=rw -- "$lab_root/note.txt" "$lab_root/box/known.txt" "$lab_root/run.sh"
rm -- "$lab_root/note.txt" "$lab_root/box/known.txt" "$lab_root/run.sh"
rmdir -- "$lab_root/box"
rmdir -- "$lab_root"
unset lab_root
```

Nếu `rmdir` báo còn nội dung, kiểm tra đúng thư mục thử và xác định tên còn lại. Không thay lệnh bằng phép xóa đệ quy một đường dẫn chưa xác minh.

## 12. Bài tập đọc quyền và đường dẫn

### Dữ kiện

Các câu trong phần này là những phép hỏi độc lập; kết quả của một câu không làm thay đổi dữ liệu cho câu khác.

Ba tiến trình có danh tính:

| Tiến trình | UID | Nhóm |
|---|---|---|
| Lan | `1001` | `1001` và `2400` |
| Minh | `1002` | `1002` và `2400` |
| Hoa | `1003` | `1003` |

GID `2400` có tên `reports`. Các quyền và chủ sở hữu:

| Đối tượng | UID chủ | GID nhóm | Mode |
|---|---|---|---|
| `/lab` | `1001` | `2400` | `rwxr-x--x` |
| `/lab/open` | `1001` | `2400` | `rwxrwx--x` |
| `/lab/open/a.txt` | `1001` | `2400` | `r--r-----` |
| `/lab/open/b.txt` | `1001` | `2400` | `rw-------` |
| `/lab/open/job.sh` | `1001` | `2400` | `rwxr-----` |

Giả sử:

- `/` đi qua được với cả ba tiến trình.
- Không có ACL mở rộng, sticky bit, capabilities, thuộc tính đặc biệt, hệ thống tệp chỉ đọc hoặc chính sách khác làm thay đổi kết quả.
- Tất cả tên được hỏi đều đã biết chính xác.
- `job.sh` là script hợp lệ cho Bash; trình thông dịch sử dụng được.
- Khi hỏi tạo mới, tên mới chưa tồn tại.
- Khi hỏi đổi tên, chỉ đổi trong `/lab/open` sang tên chưa tồn tại.
- Các thao tác được xét đúng ở mức mô tả, không có bước tạo tệp tạm phụ của một trình soạn thảo.

### Câu hỏi

1. Minh có liệt kê được các tên trong `/lab/open` không?
2. Minh có đọc `a.txt` không? Có ghi trực tiếp nội dung nó không?
3. Minh có đọc hoặc ghi trực tiếp `b.txt` không?
4. Minh có xóa hoặc đổi tên `b.txt` không?
5. Hoa có đi qua `/lab` và `/lab/open` không? Có liệt kê được `/lab/open` không?
6. Hoa có đọc `a.txt` hoặc tạo `new.txt` trong `/lab/open` không?
7. Minh có chạy trực tiếp `job.sh` không? Nếu chạy `bash /lab/open/job.sh` thì sao?
8. Nếu chỉ thay mode `/lab/open` thành `rwxr-x--x`, quyền đọc `a.txt` và xóa tên `b.txt` của Minh thay đổi thế nào?

### Tự đối chiếu

1. Có. Minh không khớp owner nhưng thuộc GID `2400`; trên `open`, group có `rwx`.
2. Đọc được bằng group-read của tệp, không ghi nội dung vì group-write không có.
3. Không đọc hoặc ghi trực tiếp, vì bộ group của `b.txt` là `---`.
4. Có theo giả định bài: Minh có `w+x` trên thư mục `open`. Thiếu quyền nội dung `b.txt` không chặn thao tác tên đó.
5. Hoa đi qua được bằng others-search `--x` trên cả hai thư mục, nhưng không liệt kê được `open` vì thiếu others-read.
6. Hoa không đọc `a.txt` vì others của tệp là `---`; cũng không tạo được entry mới vì `open` không có others-write.
7. Không chạy trực tiếp vì group không có `x` trên script. Gọi Bash để đọc script thì được theo dữ kiện: Minh có group-read trên script và đi qua được đường dẫn.
8. Minh vẫn đọc `a.txt` vì đường dẫn còn group-search và tệp còn group-read. Minh mất quyền xóa tên `b.txt` vì `open` đã bỏ group-write.

## 13. Quy trình chẩn đoán một lỗi quyền

Khi gặp `Permission denied`, đi từ thao tác đến đúng đối tượng:

1. **Xác định danh tính:** xem `id` trong đúng phiên hoặc xác định danh tính của dịch vụ đang thực hiện lệnh.
2. **Ghi rõ thao tác:** đọc nội dung, mở để ghi, tạo mới, rename, xóa tên, liệt kê hay thực thi.
3. **Kiểm tra chủ và mode:** dùng `ls -l` hoặc `ls -ld` trên đúng đối tượng; khi cần đối chiếu bằng UID/GID số.
4. **Đi từng bước đường dẫn:** xem quyền tìm kiếm của mọi thư mục liên quan.
5. **Chọn đúng lớp:** owner, group hay others; không cộng quyền giữa các lớp.
6. **Xét quy trình của ứng dụng:** có cần tạo tệp tạm, ghi log hoặc chạm vào đường dẫn khác không?
7. **Xét lớp bổ sung:** ACL, sticky bit, thuộc tính tệp, mount và các chính sách bảo vệ liên quan.
8. **Chỉ thay đổi phần đã xác định:** kiểm tra lại bằng đúng danh tính và đúng thao tác cần dùng.

Ví dụ các lệnh chỉ đọc đối với một đường dẫn đã biết:

```bash
id
ls -ldn /srv /srv/reports
ls -ln /srv/reports/daily.csv
namei -l /srv/reports/daily.csv
```

Nếu có công cụ ACL và hệ thống tệp hỗ trợ:

```bash
getfacl -p /srv/reports /srv/reports/daily.csv
```

Một lần chạy thành công bằng `sudo` chỉ cho thấy danh tính đặc quyền đã làm được thao tác đó. Nó không chứng minh quyền của người dùng hoặc dịch vụ cần được cấp ra sao.

Đặt mọi nơi thành `rwx` cho tất cả mọi người cũng không phải bước chẩn đoán: nó thay đổi đồng thời nhiều lớp và có thể mở quyền đọc, ghi hoặc thay thế dữ liệu ngoài nhu cầu. Hãy mô tả kết quả cần đạt bằng hành động cụ thể rồi cấp đủ quyền tại đúng đối tượng.

## 14. Những nhầm lẫn cần tránh

| Nhận định | Cách hiểu chính xác hơn |
|---|---|
| “Tệp có `r` nên chắc chắn đọc được” | Còn phải chọn đúng lớp, đi qua được đường dẫn và thỏa các lớp kiểm soát khác |
| “Thư mục có `r` thì đọc được mọi tệp con” | `r` của thư mục cho danh sách tên; nội dung tệp con có quyền riêng |
| “Không liệt kê được thì không mở được tệp con” | Có search và biết tên có thể mở được nếu tệp cho phép |
| “Có `w` trên tệp thì xóa được” | Xóa tên xét thư mục chứa tên, không suy từ quyền ghi nội dung |
| “Tệp chỉ đọc không thể bị xóa” | Người có quyền phù hợp trên thư mục có thể bỏ tên theo điều kiện thao tác |
| “Có `x` trên thư mục là chạy được thư mục” | `x` là quyền tìm kiếm và đi qua thư mục |
| “Không có `x` trên script thì không thể chạy nội dung” | Trình thông dịch có thể đọc script nếu quyền và môi trường cho phép |
| “Owner thiếu quyền có thể lấy quyền others” | Mô hình cơ bản chọn lớp phù hợp; không rơi xuống lớp khác để bù |
| “Sửa được bằng một ứng dụng thì mọi ứng dụng đều lưu được” | Quy trình lưu có thể khác, đặc biệt khi dùng tệp tạm và rename |
| “Root thử được nên quyền người dùng đã đúng” | Danh tính đặc quyền không đại diện cho phép kiểm tra người dùng thông thường |

Một kết luận quyền tốt luôn có dạng: **danh tính nào, thực hiện thao tác gì, trên đối tượng nào, qua đường dẫn nào, dưới những giả định nào**. Cách diễn đạt đó giúp chuyển từ việc nhìn ký hiệu sang giải thích hành vi thực tế của hệ thống.
