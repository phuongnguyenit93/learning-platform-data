# Tạo, sao chép, di chuyển và xóa tệp bằng các lệnh cơ bản

Quản trị Linux thường bắt đầu bằng những việc rất cụ thể: tạo thư mục làm việc, ghi một tệp ghi chú, sao chép trước khi sửa, chuyển kết quả sang thư mục lưu trữ và bỏ dữ liệu thử không còn cần. Các lệnh ngắn như `touch`, `mkdir`, `cp`, `mv`, `rm` và `rmdir` làm được những việc đó, nhưng kết quả phụ thuộc mạnh vào đường dẫn và trạng thái đã tồn tại của đích.

Bài thuộc chương Tệp và thư mục, thực hành bằng **Bash và GNU Coreutils trên Ubuntu**. Mục tiêu là đọc được nguồn–đích, dự đoán tên đường dẫn sau thao tác và kiểm tra kết quả. Tất cả ví dụ ghi hoặc xóa dữ liệu đều nằm trong thư mục tạm do người học tạo riêng; không cần `sudo` và không dùng tệp cấu hình thật của hệ thống để thử.

## 1. Hiểu đối tượng và đường dẫn trước khi dùng lệnh

Một **tệp thông thường** chứa dữ liệu. Một **thư mục** chứa các tên gắn với những đối tượng bên trong. Đường dẫn chỉ ra vị trí của một đối tượng trong cây thư mục.

Ví dụ:

```text
thu-muc-lab/
├── source/
│   ├── draft.txt
│   └── ghi chu.txt
├── copies/
└── archive/
```

`source/draft.txt` và `copies/draft.txt` là hai đường dẫn khác nhau dù cùng phần tên cuối. Khi sao chép, cả hai có thể tồn tại; khi di chuyển, đường dẫn nguồn có thể không còn nữa.

Một số nguyên tắc nền:

- Đường dẫn bắt đầu bằng `/` là đường dẫn tuyệt đối.
- Đường dẫn tương đối được hiểu từ thư mục hiện tại của tiến trình.
- Tên trên các hệ thống tệp Linux thông thường phân biệt hoa/thường: `Report.txt` khác `report.txt`.
- Dấu cách là một phần hợp lệ của tên, nhưng cần quote để shell truyền cả đường dẫn thành một đối số.
- Tên bắt đầu bằng `.` được các công cụ liệt kê thông thường xem là tên ẩn; không có nghĩa tệp được bảo vệ khỏi sao chép hoặc xóa.

Lệnh không hiểu rằng `draft.txt` là “bản quan trọng”. Nó làm việc với các đối số được cung cấp và quyền truy cập thực tế. Vì thế, trước thao tác cần xác định **đối tượng nào đang có**, **đích có tồn tại không** và **đích là tệp hay thư mục**.

## 2. Tạo một khu vực lab mới

Trong Bash trên Ubuntu:

```bash
lab_files_dir=$(mktemp -d) &&
  printf 'Thu muc lab: %s\n' "$lab_files_dir"
```

Chỉ tiếp tục khi lệnh thành công và đã in ra đường dẫn thư mục mới. `mktemp -d` tạo một thư mục riêng, không tái sử dụng thư mục dự án đang có. Giữ nguyên giá trị `lab_files_dir` trong cùng phiên Bash trong suốt bài.

Tạo ba thư mục con:

```bash
mkdir -- "$lab_files_dir/source" \
  "$lab_files_dir/copies" \
  "$lab_files_dir/archive"
```

Kiểm tra:

```bash
ls -ld -- "$lab_files_dir"
ls -la -- "$lab_files_dir"
```

`ls -ld` xem chính đối tượng thư mục, thay vì liệt kê nội dung bên trong nó. `ls -la` bao gồm các tên ẩn trong danh sách. Không cần cài `tree` để thực hiện các bước của bài.

Các lệnh dùng `--` để kết thúc phần tùy chọn; các đường dẫn phía sau được xem là đối số tên. Quote và `--` giải quyết hai việc khác nhau: quote giữ ranh giới đối số, còn `--` ngăn tên bắt đầu bằng `-` bị chương trình đọc thành tùy chọn.

Những ví dụ tiếp theo giả định phần chuẩn bị đã hoàn tất. Nếu một lệnh báo lỗi, hãy đọc và giải quyết lỗi ở bước đó trước khi tiếp tục; không chạy cả bài như một chuỗi không quan sát kết quả.

## 3. mkdir: tạo thư mục và đường dẫn cha

### Tạo một thư mục

```bash
mkdir -- "$lab_files_dir/empty-dir"
```

Đường dẫn cha phải tồn tại và người dùng cần có quyền tạo mục trong đó. Nếu `empty-dir` đã tồn tại, `mkdir` thông thường báo lỗi thay vì giả định đó là một kết quả tạo mới.

### Tạo nhiều cấp bằng -p

```bash
mkdir -p -- "$lab_files_dir/project/logs/current"
```

`-p` tạo các thư mục cha còn thiếu. Nếu các thư mục phù hợp đã tồn tại, lệnh không báo lỗi chỉ vì chúng tồn tại.

Nhưng `-p` không biến một tệp thành thư mục. Nếu một thành phần giữa đường dẫn đang là tệp thông thường, không thể dùng nó như thư mục cha. `-p` cũng không tự cấp mọi quyền còn thiếu hoặc bỏ qua hệ thống tệp chỉ đọc.

Theo [hướng dẫn mkdir](https://man7.org/linux/man-pages/man1/mkdir.1.html), quyền của thư mục mới chịu các quy tắc tạo tệp, trong đó có `umask`. Bài này không cần đổi quyền rộng để việc tạo thư mục thành công; thư mục lab do chính người dùng sở hữu đã đủ.

Tên thư mục là lựa chọn tổ chức. `mkdir` không tự tạo tệp cấu hình ứng dụng hoặc cài dịch vụ chỉ vì ta đặt tên thư mục là `nginx`, `apt` hay `logs`.

## 4. Tạo tệp rỗng bằng touch

```bash
touch -- "$lab_files_dir/source/placeholder.txt"
ls -l -- "$lab_files_dir/source/placeholder.txt"
```

Nếu tên chưa tồn tại, `touch` thông thường tạo một tệp rỗng. Nếu tệp đã tồn tại, nó cập nhật thời gian truy cập và sửa đổi theo hành vi của lệnh, **không xóa nội dung cũ**.

Ví dụ:

```bash
printf '%s\n' 'du lieu van con' > "$lab_files_dir/source/keep.txt"
touch -- "$lab_files_dir/source/keep.txt"
cat -- "$lab_files_dir/source/keep.txt"
```

Dòng `du lieu van con` vẫn còn. Mục đích gốc của `touch` là thao tác timestamp; khả năng tạo tệp chưa có là hành vi đi kèm hữu ích. Các trường hợp tạo và cập nhật thời gian được mô tả trong [touch(1)](https://www.man7.org/linux/man-pages/man1/touch.1.html).

`touch` không tạo các thư mục cha còn thiếu. Ví dụ muốn có `project/notes/todo.txt` thì cần tạo `project/notes` trước, rồi mới tạo tệp.

Một tùy chọn cần nhận diện là `touch -c`: không tạo tệp khi tên chưa tồn tại. Không dùng `-c` nếu mục tiêu của bước thực hành là chắc chắn tạo ra tệp mới.

## 5. Tạo tệp có nội dung bằng redirection

Tạo bản nháp và tệp có dấu cách trong tên:

```bash
printf '%s\n' 'Phien ban 1' 'Ghi chu quan tri Ubuntu' \
  > "$lab_files_dir/source/draft.txt"

printf '%s\n' 'Noi dung co ten tep chua dau cach' \
  > "$lab_files_dir/source/ghi chu.txt"

printf '%s\n' 'nhan du lieu an cua lab' \
  > "$lab_files_dir/source/.lab-note"
```

Dấu `>` được shell xử lý: tạo tệp nếu chưa có, hoặc cắt nội dung cũ rồi ghi lại nếu tệp đích đã có và thao tác được phép. Đây không phải cú pháp riêng của `printf`.

Nối thêm một dòng bằng `>>`:

```bash
printf '%s\n' 'Dong bo sung' >> "$lab_files_dir/source/draft.txt"
cat -- "$lab_files_dir/source/draft.txt"
```

Kết quả có ba dòng, theo thứ tự:

```text
Phien ban 1
Ghi chu quan tri Ubuntu
Dong bo sung
```

So sánh:

| Cách làm | Khi tên chưa tồn tại | Khi tệp đã có nội dung |
| --- | --- | --- |
| `touch file` | Thường tạo tệp rỗng | Giữ nội dung, thay timestamp |
| `printf ... > file` | Tạo và ghi nội dung | Có thể ghi đè nội dung cũ |
| `printf ... >> file` | Tạo và ghi nội dung | Nối vào cuối |

Không dùng `>` như cách “đọc rồi ghi lại cùng tệp” trong một pipeline, vì tệp có thể bị cắt trước khi lệnh đọc được nội dung. Bài tập này luôn chọn đích tạo riêng và giữ rõ ý định ghi đè hay nối thêm.

Nếu cần soạn nội dung dài, có thể dùng trình soạn thảo; kỹ năng dùng editor là bước riêng. Các ví dụ `printf` giúp ta có dữ liệu ngắn và biết chính xác nội dung để kiểm chứng thao tác tệp.

## 6. cp: sao chép một tệp sang tên mới

Dạng cơ bản:

```text
cp [tuy_chon] NGUON DICH
```

Sao chép bản nháp:

```bash
cp -v -- "$lab_files_dir/source/draft.txt" \
  "$lab_files_dir/copies/draft-copy.txt"
```

Sau khi lệnh thành công:

- `source/draft.txt` vẫn tồn tại.
- `copies/draft-copy.txt` là bản sao ở đường dẫn mới.
- Hai tệp có cùng nội dung ở thời điểm sao chép, nhưng chỉnh sửa một bản sau đó không tự đồng bộ bản còn lại trong trường hợp sao chép tệp thông thường này.

`-v` in thông tin thao tác để dễ quan sát. Nó không phải chế độ chạy thử và không ngăn ghi đè.

Đối chiếu nội dung bằng công cụ phù hợp:

```bash
if cmp -s -- "$lab_files_dir/source/draft.txt" \
    "$lab_files_dir/copies/draft-copy.txt"; then
    printf '%s\n' 'Hai tep co noi dung giong nhau'
else
    printf '%s\n' 'Noi dung khac nhau hoac khong so sanh duoc' >&2
fi
```

`cmp -s` không in nội dung khi so sánh, chỉ dùng trạng thái kết thúc. Hai tên cùng xuất hiện trong `ls` chưa đủ chứng minh dữ liệu giống nhau.

Với dữ liệu đang được một chương trình khác ghi liên tục, sao chép một lần không bảo đảm có một ảnh nhất quán về mặt ứng dụng. Bài dùng tệp lab tĩnh; sao lưu cơ sở dữ liệu hoặc hệ thống đang chạy cần phương pháp phù hợp riêng.

## 7. Đích là thư mục: giữ tên nguồn

Khi đối số đích là một thư mục đã có, `cp` thường chép tệp vào bên trong và giữ phần tên cuối của nguồn:

```bash
cp -v -- "$lab_files_dir/source/draft.txt" \
  "$lab_files_dir/copies/"
```

Kết quả là `copies/draft.txt`, khác bản `copies/draft-copy.txt` ở phần trước.

Có thể chép nhiều nguồn vào một thư mục:

```bash
cp -iv -- "$lab_files_dir/source/ghi chu.txt" \
  "$lab_files_dir/source/placeholder.txt" \
  "$lab_files_dir/copies/"
```

Khi có nhiều nguồn, đích phải là một thư mục phù hợp. `-i` yêu cầu hỏi trước khi ghi đè một đích đã tồn tại; nếu các tên chưa có thì không cần hỏi.

Dạng GNU cho phép nói rõ đích bằng `-t`:

```bash
cp -iv -t "$lab_files_dir/archive" -- \
  "$lab_files_dir/source/draft.txt" \
  "$lab_files_dir/source/ghi chu.txt"
```

`-t` hữu ích khi muốn đọc đích trước danh sách nguồn. Không hoán đổi nguồn–đích theo thói quen từ một lệnh khác. Các dạng gọi `cp` và tùy chọn liên quan được nêu trong [cp(1)](https://man7.org/linux/man-pages/man1/cp.1.html).

Dấu `/` cuối đích ở ví dụ cho người đọc thấy ý định là thư mục. Nó không tạo thư mục bị thiếu thay cho `mkdir`.

## 8. Khi đích đã có: chọn chính sách trước

Sao chép mặc định có thể ghi đè một tệp đích hiện có mà không hỏi. Để thấy tình huống trong lab:

```bash
printf '%s\n' 'Noi dung rieng tai dich' \
  > "$lab_files_dir/copies/existing.txt"

cp -iv -- "$lab_files_dir/source/draft.txt" \
  "$lab_files_dir/copies/existing.txt"
```

Ở lần này, đọc prompt và chọn câu trả lời **không đồng ý ghi đè** theo ngôn ngữ prompt đang dùng, thường là `n` trong tiếng Anh. Sau đó:

```bash
cat -- "$lab_files_dir/copies/existing.txt"
```

Nội dung riêng tại đích phải còn nguyên nếu đã từ chối đúng. Không tự động trả lời “yes” cho mọi câu hỏi, vì như vậy phần hỏi không còn giúp kiểm soát từng đích.

Một số lựa chọn thường gặp:

| Lựa chọn | Ý nghĩa cần nhớ |
| --- | --- |
| Đổi sang tên đích mới | Dễ đối chiếu bản cũ và bản mới |
| `cp -i` | Hỏi trước khi ghi đè |
| `cp -b` | Yêu cầu tạo bản sao lưu của đích cũ theo quy tắc backup của GNU |
| `cp -n` | Chế độ không ghi đè; chi tiết và mã trả về cần đối chiếu phiên bản |

Không ghép các tùy chọn có chính sách xung đột rồi đoán tùy chọn nào thắng. Các bản GNU Coreutils có thay đổi ở nhóm tùy chọn không ghi đè/cập nhật; dùng `man cp` trên máy đích và kiểm tra cả kết quả thực tế khi viết script.

Tương tự, mã 0 không luôn chứng minh mọi nguồn đã thay thế đích: thao tác bỏ qua theo một chính sách có thể là kết quả hợp lệ. Khi yêu cầu là “đã có bản sao đúng”, cần xác minh đường dẫn và dữ liệu tương ứng.

Một bản sao ở cùng đĩa thuận tiện cho thao tác lab nhưng không tự là chiến lược backup chống hỏng đĩa, xóa nhầm diện rộng hoặc sự cố máy chủ.

## 9. Sao chép thư mục: trạng thái của đích làm khác cây kết quả

Tạo thêm một thư mục con và một tệp mẫu:

```bash
mkdir -- "$lab_files_dir/source/assets"
printf '%s\n' 'du lieu asset lab' \
  > "$lab_files_dir/source/assets/item.txt"
```

### Đích chưa tồn tại

```bash
cp -R -- "$lab_files_dir/source" \
  "$lab_files_dir/source-copy"
```

`-R` sao chép đệ quy cây thư mục. Vì `source-copy` chưa có, nó trở thành bản sao của `source`, có các tệp ngay bên trong như:

```text
source-copy/
├── draft.txt
├── ghi chu.txt
├── placeholder.txt
├── keep.txt
├── .lab-note
└── assets/
    └── item.txt
```

### Đích đã là thư mục

```bash
cp -R -- "$lab_files_dir/source" \
  "$lab_files_dir/copies/"
```

Lần này cây được đưa vào `copies/source/`. Thư mục đích đã tồn tại nên `source` trở thành một thư mục con của nó.

Chạy lại một lệnh với trạng thái đích đã thay đổi có thể cho cấu trúc khác hoặc trộn/ghi đè các mục đã có. Không đánh giá một lệnh sao chép thư mục chỉ từ tên lệnh mà bỏ qua trạng thái hiện tại của đích.

### Chép nội dung bên trong, gồm tên ẩn

Tạo đích riêng:

```bash
mkdir -- "$lab_files_dir/content-copy"
cp -a -- "$lab_files_dir/source/." \
  "$lab_files_dir/content-copy/"
```

Mẫu `source/.` biểu thị nội dung thư mục nguồn trong cách dùng này, nên các tệp như `.lab-note` cũng được bao gồm. Nó tránh việc dùng `source/*` rồi vô tình bỏ sót tên ẩn theo cấu hình glob thông thường.

`-a` là chế độ archive của GNU `cp`: sao chép đệ quy và cố giữ các thuộc tính, cấu trúc liên kết theo khả năng của lệnh, quyền và hệ thống tệp đích. Nó không phải lời bảo đảm mọi thuộc tính trên mọi filesystem đều được lưu đầy đủ. Đọc chẩn đoán khi sao chép và xác minh những thuộc tính mà công việc thực sự yêu cầu.

### Nguồn là liên kết cần được nhận diện

Một symlink không giống tệp dữ liệu mà nó trỏ tới. Hành vi sao chép liên kết phụ thuộc cách gọi và các tùy chọn như `-P`, `-L`, `-a`. Khi gặp liên kết trong dữ liệu thật, dùng `ls -l` để nhận diện rồi chọn rõ muốn giữ liên kết hay chép dữ liệu đích.

Không thêm `-L` chỉ để “lấy đủ dữ liệu”: đi theo liên kết có thể mở rộng phạm vi ngoài cây mà người viết đang nghĩ tới. Bài thực hành cơ bản không tạo liên kết nên cây kết quả đã cho không phụ thuộc tình huống này.

## 10. mv: đổi tên và di chuyển là cùng một nhóm thao tác

### Đổi tên trong cùng thư mục

```bash
mv -iv -- "$lab_files_dir/copies/draft-copy.txt" \
  "$lab_files_dir/copies/draft-renamed.txt"
```

Khi thành công và tên đích chưa có, đường dẫn `draft-copy.txt` không còn; nội dung được tìm bằng `draft-renamed.txt`.

`mv` không tự giữ một bản thứ hai như `cp`. Muốn có cả hai tên dưới dạng hai bản dữ liệu độc lập thì dùng sao chép.

### Di chuyển sang thư mục khác

```bash
mv -iv -- "$lab_files_dir/copies/draft-renamed.txt" \
  "$lab_files_dir/archive/"
```

Kết quả là `archive/draft-renamed.txt`. Kiểm tra:

```bash
ls -l -- "$lab_files_dir/archive/draft-renamed.txt"
ls -la -- "$lab_files_dir/copies"
```

Một lệnh đã in thông tin verbose vẫn cần được xem cùng mã kết thúc và trạng thái đường dẫn. Nếu người dùng từ chối ghi đè ở prompt thì nguồn có thể vẫn ở chỗ cũ.

### Đổi tên thư mục

```bash
mv -iv -- "$lab_files_dir/source-copy" \
  "$lab_files_dir/renamed-tree"
```

Không cần `-R` cho `mv` để di chuyển một thư mục. Nếu `renamed-tree` chưa có, đây là đổi tên cây; các mục bên trong được truy cập qua đường dẫn mới.

Nếu đích đã là một thư mục khác, nguồn thường được đưa vào bên trong nó, tương tự quy tắc nhận diện thư mục đích. Không mặc định `mv folder1 folder2` luôn có nghĩa “đổi folder1 thành tên folder2” trong mọi trạng thái.

GNU `mv` có `-T` để không coi đích như một thư mục chứa nguồn. Đây là lựa chọn cần đọc khi viết quy trình yêu cầu chính xác một tên đích, không phải tùy chọn bảo đảm sẽ xóa/ghi đè được mọi đối tượng. Những dạng gọi và tùy chọn cơ bản được nêu trong [mv(1)](https://www.man7.org/linux/man-pages/man1/mv.1.html).

## 11. Di chuyển cùng filesystem và khác filesystem

Trong cùng hệ thống tệp, một thao tác đổi tên/di chuyển thường được thực hiện bằng cách cập nhật mục tên thay vì chép toàn bộ byte. Vì vậy đổi tên một thư mục lớn có thể rất nhanh.

Khi nguồn và đích nằm trên các filesystem khác nhau, GNU `mv` có thể phải sao chép rồi loại bỏ nguồn sau khi sao chép thành công. Khi đó:

- Thời gian phụ thuộc dung lượng dữ liệu và thiết bị.
- Đích cần có đủ chỗ trống.
- Quyền và khả năng lưu thuộc tính tại đích có thể gây lỗi.
- Không thể coi toàn bộ quá trình như một lần đổi tên nguyên tử trong cùng filesystem.

Không rút USB hoặc tắt phiên chỉ vì một đường dẫn đích đã xuất hiện; cần chờ lệnh kết thúc và kiểm tra trạng thái. Cơ chế di chuyển qua ranh giới filesystem được giải thích trong [hướng dẫn GNU mv](https://www.gnu.org/software/coreutils/manual/coreutils.html#mv-invocation).

Bài dùng một thư mục tạm nên không buộc người học tạo phân vùng, gắn thiết bị hay di chuyển dữ liệu qua đĩa thật. Điều cần nhớ là `mv` không đồng nghĩa mọi trường hợp đều nhanh hoặc không cần dung lượng tạm tại đích.

Với nhiều nguồn, một lệnh có thể hoàn thành một số mục rồi thất bại ở mục khác. Không có quy tắc tự hoàn tác tất cả các mục trước đó. Khi gặp lỗi giữa chừng, kiểm tra từng đường dẫn thay vì chạy lại mù quáng.

## 12. rm: xóa một tệp cụ thể

Trước khi xóa, xác nhận đối tượng đã chọn:

```bash
ls -l -- "$lab_files_dir/source/placeholder.txt"
```

Tệp này chỉ là mẫu rỗng đã tạo trong lab. Xóa có hỏi:

```bash
rm -i -- "$lab_files_dir/source/placeholder.txt"
```

Chỉ đồng ý khi prompt đúng đường dẫn mẫu. Nếu đồng ý và thao tác thành công, mục tên đó không còn trong `source`. Các bản `placeholder.txt` đã chép vào `copies` hoặc cây sao chép khác không tự biến mất.

`rm` không chuyển tệp vào Trash theo hành vi mặc định của trình quản lý tệp đồ họa. Không có một lệnh “undo rm” tổng quát bảo đảm lấy lại dữ liệu. Khi cần khả năng khôi phục, phải có bản sao hoặc cơ chế quản lý phiên bản/backup từ trước.

Một số tùy chọn:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `-i` | Hỏi trước mỗi lần xóa |
| `-I` của GNU | Hỏi một lần khi xóa đệ quy hoặc khi có hơn ba đối số tệp |
| `-r` hoặc `-R` | Xóa đệ quy thư mục cùng nội dung |
| `-f` | Bỏ một số kiểm tra/nhắc hỏi, bỏ qua tên không tồn tại; không cấp quyền mới |

Không mặc định `-I` sẽ hỏi cho mọi lệnh có một tệp. Không lấy `-f` làm bước đầu xử lý lỗi quyền, vì nó không vượt qua kiểm soát truy cập của hệ thống. Các hành vi hỏi và xóa được mô tả trong [rm(1)](https://www.man7.org/linux/man-pages/man1/rm.1.html).

Xóa tệp là loại bỏ một liên kết tên tới đối tượng; nó cũng không phải thao tác ghi đè an toàn nội dung trên thiết bị lưu trữ. Tình huống hard link, tệp đang mở và hủy dữ liệu là các chủ đề sâu hơn, không nên suy từ việc tên biến mất trong `ls`.

## 13. rmdir: xóa thư mục rỗng một cách rõ ý định

Thư mục `empty-dir` được tạo ở phần đầu và chưa có nội dung:

```bash
rmdir -- "$lab_files_dir/empty-dir"
```

Nếu thư mục có mục bên trong, `rmdir` báo không rỗng và giữ lại thư mục. Đây là hành vi có ích khi ý định của ta là “chỉ bỏ nó nếu đã không còn dữ liệu”.

Tên ẩn cũng là nội dung. Nếu `ls` không có `-a` trông như trống nhưng `rmdir` vẫn báo không rỗng, hãy xem:

```text
ls -la -- DUONG_DAN_THU_MUC_CAN_KIEM_TRA
```

Dòng trên là mẫu cú pháp cần thay bằng đường dẫn đã xác minh, không phải tên một thư mục trong lab. Không chuyển ngay từ lỗi `rmdir` sang lệnh xóa đệ quy mà chưa biết mục nào còn bên trong.

`rmdir` không dùng để xóa tệp thông thường. Dùng lệnh theo loại đối tượng giúp diễn đạt ý định và làm lỗi sai đối tượng xuất hiện sớm hơn.

## 14. Xóa một cây mẫu có kiểm soát

Tạo cây **chỉ để bỏ đi**:

```bash
mkdir -p -- "$lab_files_dir/disposable/sub"
printf '%s\n' 'du lieu chi dung de tap xoa' \
  > "$lab_files_dir/disposable/sub/sample.txt"
```

Đầu tiên xác minh đường dẫn và nội dung:

```bash
printf 'Goc lab: %s\n' "$lab_files_dir"
realpath -e -- "$lab_files_dir/disposable"
ls -la -- "$lab_files_dir/disposable/sub"
```

Đường dẫn đã giải quyết phải là `disposable` bên trong đúng thư mục tạm vừa tạo, không phải thư mục tài liệu hay dự án có sẵn. Nếu giá trị khác dự kiến, dừng và sửa nguyên nhân trước khi dùng lệnh xóa.

Sau khi đã đối chiếu, chạy khối sau để đổi vào lab rồi chỉ xóa một tên con cụ thể:

```bash
(
    cd -- "${lab_files_dir:?Chua co duong dan lab}" || exit
    rm -ri -- ./disposable
)
```

`${lab_files_dir:?...}` ngăn trường hợp biến chưa đặt hoặc rỗng. `cd ... || exit` ngăn tiếp tục xóa nếu không vào được thư mục lab. Cặp ngoặc tròn giới hạn thay đổi thư mục trong shell con.

`rm -ri` hỏi khi duyệt/xóa các mục; đọc đường dẫn từng lần và chỉ chấp nhận dữ liệu mẫu đã kiểm tra. Không thêm `-f`, không mở rộng đối số sang thư mục gốc của lab hoặc thư mục cha chỉ để giảm số prompt.

Đây không phải cơ chế chống mọi tình huống thay đổi đường dẫn giữa kiểm tra và thao tác. Nó là bài thực hành trên cây riêng do chính người học tạo, không có tiến trình khác cùng sửa. Các công việc tự động hóa hoặc thư mục do nhiều người kiểm soát cần thiết kế phạm vi và kiểm soát đồng thời riêng.

Không cần xóa toàn bộ thư mục lab ở cuối bài. Có thể giữ các bản sao để đối chiếu và dọn bằng phương thức quen thuộc sau khi đã kiểm tra xong.

## 15. Dấu cách, dấu gạch đầu và wildcard

### Dấu cách

Đường dẫn trong ví dụ luôn được quote:

```bash
cp -iv -- "$lab_files_dir/source/ghi chu.txt" \
  "$lab_files_dir/archive/ghi chu-copy.txt"
```

Không quote có thể làm shell tách nó thành nhiều đối số. Lệnh có thể báo thiếu tệp hoặc làm việc với một tập nguồn–đích khác dự kiến.

### Tên bắt đầu bằng dấu gạch đầu

Nếu một tệp trong thư mục hiện tại mang tên `-draft`, dùng dạng `./-draft` hoặc `--` khi công cụ hỗ trợ. Quote `"-draft"` chỉ giữ một đối số, không tự ngăn chương trình đọc nó như tùy chọn.

Bài không yêu cầu tạo tên đặc biệt này. Quy tắc được nêu để người học hiểu vì sao các ví dụ có `--` dù đường dẫn lab thông thường đã bắt đầu bằng `/`.

### Wildcard do shell mở rộng trước khi lệnh chạy

Mẫu `*.txt` có thể trở thành nhiều đường dẫn. Với cấu hình Bash thông thường, mẫu đó không lấy tên ẩn như `.lab-note`.

Trước một thao tác hàng loạt, có thể xem các đối số dự kiến bằng:

```bash
printf '<%s>\n' "$lab_files_dir/source"/*.txt
```

Đây là lệnh quan sát, không xóa. Nếu không có tệp khớp, kết quả còn phụ thuộc các tùy chọn glob; không xem một dòng chứa dấu `*` là tên thật đã tìm được.

Trong bài cơ bản này, chọn các tên cụ thể thay vì xóa hàng loạt theo wildcard. Quoting một biến giúp tránh tách từ và glob ngoài ý muốn, nhưng không chứng minh giá trị biến trỏ đúng nơi; `${bien:?}` cũng chỉ bắt biến rỗng/chưa đặt, không xác nhận đường dẫn đúng nghiệp vụ.

## 16. Khi lệnh báo lỗi, kiểm tra điều gì?

| Thông báo hoặc tình huống | Hướng kiểm tra |
| --- | --- |
| `No such file or directory` | Nguồn có thật không, thư mục cha của đích có chưa, hoa/thường và dấu cách có đúng không? |
| `Not a directory` | Có thành phần đường dẫn đang là tệp nhưng bị dùng như thư mục không? |
| `Is a directory` hoặc thiếu tùy chọn đệ quy | Đối tượng là thư mục; chọn `cp -R`, `rmdir` hoặc `rm -r` theo đúng ý định |
| `File exists` từ `mkdir` | Tên đã có; xác định loại đối tượng trước khi chọn `-p` |
| `Directory not empty` | Có nội dung thường hoặc tên ẩn; kiểm tra bằng `ls -la` |
| `Permission denied` | Quyền trên tệp, thư mục cha, quyền đi qua các cấp và chính sách truy cập |
| `Read-only file system` | Đích đang chỉ đọc; không giải quyết bằng thêm `-f` |
| `No space left on device` | Dung lượng hoặc tài nguyên filesystem có thể đã cạn; đích có thể chỉ ghi được một phần |

Đối với tạo/xóa/đổi tên, quyền của thư mục chứa mục tên là yếu tố quan trọng. Một tệp không cho ghi nội dung chưa chắc không thể bị xóa nếu người dùng có quyền phù hợp trên thư mục; các cơ chế như sticky bit và ACL có thể bổ sung điều kiện.

Không dùng `chmod -R 777` hoặc thêm `sudo` làm phản xạ đầu tiên cho mọi lỗi. Trên lab do chính mình tạo, lỗi quyền thường là dấu hiệu cần xem lại đường dẫn, cách tạo hoặc môi trường đang dùng. Khi thao tác hệ thống thật, quyền cao phải gắn với một công việc quản trị cụ thể và đích đã xác minh.

Mã kết thúc phản ánh thành công/thất bại của lệnh theo quy tắc của nó. Nếu cần lưu mã, thực hiện ngay sau lệnh bằng `lab_rc=$?`; một lệnh in thông báo xen giữa có thể thay `$?`. Với nhiều đối tượng, kiểm tra những mục đã thực hiện, vì không có bảo đảm hoàn tác cả lô khi một mục sau thất bại.

## 17. Bài thực hành độc lập

### Đề bài

Trong thư mục lab đang có, tạo thêm một nhánh mới `exercise`. Không sửa các bản dữ liệu của những phần trước.

1. Tạo `exercise/inbox`, `exercise/archive` và `exercise/empty`.
2. Tạo tệp `exercise/inbox/bao cao.txt` gồm hai dòng: `Ubuntu lab` và `Ban goc`.
3. Sao chép tệp sang `exercise/archive/bao cao-copy.txt`. Giữ nguyên nguồn.
4. Nối dòng `Da doi chieu` vào **bản sao**, rồi chứng minh nguồn vẫn có hai dòng và bản sao có ba dòng.
5. Đổi tên bản sao thành `bao cao-final.txt`.
6. Tạo một tệp rỗng `exercise/inbox/to-remove.txt`, xác minh đúng tên rồi xóa nó với chế độ hỏi.
7. Xóa thư mục `exercise/empty` bằng lệnh chỉ chấp nhận thư mục rỗng.
8. Mô tả hai kết quả khác nhau khi chép một thư mục vào đích chưa tồn tại và vào một thư mục đích đã tồn tại.

### Hướng thực hiện và đối chiếu

Tạo cấu trúc:

```bash
mkdir -p -- "$lab_files_dir/exercise/inbox" \
  "$lab_files_dir/exercise/archive" \
  "$lab_files_dir/exercise/empty"
```

Tạo dữ liệu, chép và chỉnh bản sao:

```bash
printf '%s\n' 'Ubuntu lab' 'Ban goc' \
  > "$lab_files_dir/exercise/inbox/bao cao.txt"

cp -iv -- "$lab_files_dir/exercise/inbox/bao cao.txt" \
  "$lab_files_dir/exercise/archive/bao cao-copy.txt"

printf '%s\n' 'Da doi chieu' \
  >> "$lab_files_dir/exercise/archive/bao cao-copy.txt"
```

Đếm dòng và đọc nội dung:

```bash
wc -l < "$lab_files_dir/exercise/inbox/bao cao.txt"
wc -l < "$lab_files_dir/exercise/archive/bao cao-copy.txt"
cat -- "$lab_files_dir/exercise/inbox/bao cao.txt"
cat -- "$lab_files_dir/exercise/archive/bao cao-copy.txt"
```

Số dòng lần lượt là 2 và 3. Nguồn không có dòng `Da doi chieu`. Nếu chạy lại bước nối thêm, bản sao sẽ tăng dòng; cần hiểu trạng thái hiện tại thay vì cho rằng bài tự trở về ban đầu.

Đổi tên:

```bash
mv -iv -- "$lab_files_dir/exercise/archive/bao cao-copy.txt" \
  "$lab_files_dir/exercise/archive/bao cao-final.txt"
```

Tạo, quan sát và xóa đúng tệp mẫu:

```bash
touch -- "$lab_files_dir/exercise/inbox/to-remove.txt"
ls -l -- "$lab_files_dir/exercise/inbox/to-remove.txt"
rm -i -- "$lab_files_dir/exercise/inbox/to-remove.txt"
```

Xóa thư mục rỗng:

```bash
rmdir -- "$lab_files_dir/exercise/empty"
```

Sau khi đồng ý xóa tệp ở prompt và các lệnh hoàn thành, nhánh bài tập còn các tệp chính:

```text
exercise/
├── inbox/
│   └── bao cao.txt          # hai dòng
└── archive/
    └── bao cao-final.txt    # ba dòng
```

Câu 8: đích chưa tồn tại có thể trở thành bản sao mang tên đích; đích đã là thư mục thường nhận thêm một thư mục con mang tên nguồn. Trước khi chép, phải xác định trạng thái của đích để dự đoán đúng cây kết quả.

## 18. Tự kiểm tra kiến thức

1. **`touch` trên tệp có dữ liệu có làm tệp rỗng không?** Không theo hành vi thông thường; nó cập nhật timestamp, khác redirection `>`.
2. **`cp source target` có luôn tạo một tên target độc lập không?** Không; nếu target là thư mục có sẵn, nguồn được chép vào bên trong theo quy tắc đích thư mục.
3. **`cp -v` có phải chạy thử không?** Không; nó thực hiện sao chép và in thêm thông tin.
4. **`mv` có để lại bản gốc như `cp` không?** Không khi di chuyển hoàn thành; nếu cần cả hai bản, chọn sao chép.
5. **Có cần `mv -R` để chuyển thư mục không?** Không; không áp tùy chọn đệ quy của `cp` sang `mv` theo suy đoán.
6. **`rmdir` từ chối thư mục không rỗng có phải lỗi cần ép bỏ qua ngay không?** Không; đó là thông tin rằng điều kiện “chỉ xóa khi rỗng” chưa đạt.
7. **Quote có chứng minh đường dẫn đúng không?** Không; nó giữ ranh giới đối số. Vẫn phải kiểm tra giá trị và loại đối tượng.
8. **Tệp biến mất sau `rm` có nghĩa dữ liệu đã được hủy an toàn không?** Không; loại bỏ tên và hủy dữ liệu trên thiết bị là những vấn đề khác nhau.

Trước mỗi thao tác, hãy nói rõ tên nguồn, tên đích và trạng thái đích. Sau thao tác, kiểm tra đúng bằng chứng: đường dẫn còn hay mất, số dòng/nội dung, và các thuộc tính cần giữ. Thói quen này giúp các lệnh cơ bản trở thành công cụ quản trị Ubuntu có thể dự đoán và kiểm chứng.