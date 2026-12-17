# Đọc nội dung bằng cat, less, head và tail

## Mục tiêu bài học

Khi chẩn đoán Ubuntu, bạn thường cần đọc một cấu hình ngắn, xem log dài, kiểm tra vài dòng đầu hoặc theo dõi dữ liệu mới được ghi. Chọn đúng công cụ giúp giữ được ngữ cảnh mà không làm terminal tràn hàng nghìn dòng.

Sau bài học, bạn có thể:

- Chọn `cat`, `less`, `head` hoặc `tail` theo nhiệm vụ cụ thể.
- Đọc tệp có dấu cách hoặc tên giống tùy chọn bằng đường dẫn rõ ràng.
- Di chuyển và tìm kiếm trong `less`, thoát đúng cách.
- Chọn phần đầu, phần cuối hoặc một đoạn theo số dòng.
- Theo dõi log đang tăng và hiểu sự khác nhau giữa `tail -f` và `tail -F`.
- Giải thích giới hạn khi đọc tệp lớn, tệp đang thay đổi hoặc dữ liệu không phải văn bản.

Ví dụ dùng Bash cùng các công cụ GNU thường gặp trên Ubuntu. Phần thực hành tạo văn bản mẫu trong thư mục tạm riêng, không cần đọc log đặc quyền và không sửa cấu hình hệ thống.

## 1. Chọn công cụ theo cách bạn muốn đọc

| Nhu cầu | Công cụ phù hợp | Hành vi chính |
|---|---|---|
| In toàn bộ một tệp văn bản nhỏ | `cat` | Gửi nội dung ra stdout rồi kết thúc |
| Đọc tương tác, đi tới/lùi và tìm kiếm | `less` | Phân trang trong terminal |
| Kiểm tra phần đầu | `head` | In một số dòng đầu rồi kết thúc |
| Kiểm tra phần cuối | `tail` | In một số dòng cuối rồi kết thúc |
| Chờ dữ liệu mới ghi thêm | `tail -f` hoặc `tail -F` | Hiển thị bổ sung và tiếp tục chờ |

Một tệp cấu hình ngắn thường thuận tiện để xem bằng `cat`. Một log dài cần xem ngữ cảnh phù hợp hơn với `less`. Nếu chỉ muốn biết log vừa ghi gì, `tail -n 30` cho một điểm bắt đầu rõ ràng.

Chữ “đọc” trong bài không có nghĩa tự động giải mã hoặc diễn giải mọi định dạng. Một database, ảnh, tệp nén hay journal nhị phân cần công cụ phù hợp; gửi nguyên byte của nó ra terminal có thể cho kết quả khó đọc hoặc làm hiển thị bị xáo trộn.

### Kiểm tra đối tượng trước khi mở

```bash
ls -lh -- "duong dan/tep van ban.txt"
```

Đây là mẫu cú pháp; thay bằng một đường dẫn thật mà bạn được phép đọc. Nếu cần nhận diện loại tệp và có công cụ `file`, có thể dùng `file -- duong_dan`. Kết quả nhận diện hỗ trợ lựa chọn công cụ, không bảo đảm nội dung hoàn toàn an toàn hoặc luôn đúng kiểu.

Giữ biến đường dẫn trong nháy kép khi gọi lệnh:

```bash
cat -- "$file_path"
```

`--` kết thúc phần tùy chọn ở các công cụ trong bài. Với tệp có tên đúng là `-`, dùng đường dẫn như `./-` vì một số công cụ coi toán hạng `-` là stdin ngay cả sau dấu kết thúc tùy chọn.

## 2. cat: đưa toàn bộ nội dung ra stdout

Cú pháp cơ bản:

```bash
cat -- notes.txt
```

`cat` đọc tệp và gửi nội dung ra đầu ra chuẩn. Nó không mở một giao diện phân trang và không chờ bạn bấm phím để sang trang.

Dùng cho tệp ngắn khi bạn muốn thấy toàn bộ nội dung trong lịch sử terminal. Nếu không biết kích thước hoặc tệp có thể rất lớn, xem bằng `head` hoặc `less` trước.

### Đánh số và làm rõ ký tự

```bash
cat -n -- notes.txt
cat -b -- notes.txt
cat -T -E -- notes.txt
```

- `-n` đánh số mọi dòng đầu ra.
- `-b` chỉ đánh số dòng không rỗng; dòng chỉ có dấu cách vẫn không phải chuỗi rỗng.
- `-T` biểu diễn tab thành `^I`.
- `-E` hiện dấu `$` ở vị trí kết thúc dòng có newline.

Các số và ký hiệu được thêm vào đầu ra để quan sát, không ghi ngược vào tệp nguồn. Tham khảo tùy chọn tại [GNU cat manual page](https://manpages.debian.org/bookworm/coreutils/cat.1.en.html).

Ví dụ với dữ liệu mẫu có tab và một dòng rỗng, `cat -T -E` giúp phân biệt tab với nhiều dấu cách. Dấu `$` là ký hiệu hiển thị, không phải ký tự mới được thêm vào tệp.

`cat -A` còn biểu diễn thêm nhiều ký tự không in được. Với văn bản có ký tự ngoài ASCII, cách biểu diễn này có thể làm nội dung nhìn khó hiểu hơn; đừng kết luận tệp đã bị hỏng chỉ vì dạng hiển thị khác.

### Nhiều tệp được nối theo thứ tự đối số

```bash
cat -- part1.txt part2.txt
```

Đầu ra là nội dung phần 1 rồi phần 2. `cat` không tự chèn dòng phân cách hoặc tên tệp. Nếu `part1.txt` không kết thúc bằng newline, đầu phần 2 có thể xuất hiện liền sau ký tự cuối của phần 1.

Lệnh trên không tạo tệp hợp nhất khi stdout vẫn là terminal. Nếu thêm chuyển hướng, bạn đang thực hiện một thao tác ghi riêng và cần kiểm tra đích. Đặc biệt, không dùng `cat file.txt > file.txt`: shell có thể làm rỗng tệp trước khi `cat` đọc.

### cat không có tên tệp có thể đang chờ stdin

Chạy `cat` một mình khiến nó đọc đầu vào chuẩn. Trong terminal tương tác, nhập văn bản rồi Enter sẽ đưa văn bản đó ra stdout. Nhấn `Ctrl+D` ở dòng nhập trống để kết thúc đầu vào; `Ctrl+C` thường dùng để ngắt lệnh.

Một chương trình đang chờ bạn nhập chưa chắc là chương trình bị treo. Kiểm tra câu lệnh đã truyền tên tệp hay chưa trước khi xử lý như sự cố.

## 3. less: đọc theo trang và giữ quyền điều hướng

Mở tệp:

```bash
less -- app.log
```

Bạn đang ở trong chương trình `less`, chưa trở lại dấu nhắc shell. Các phím điều khiển lúc này được `less` xử lý.

### Những phím cần nhớ

| Phím hoặc thao tác | Công dụng thông thường |
|---|---|
| `Space` | Tiến khoảng một màn hình |
| `b` | Lùi khoảng một màn hình |
| `Enter` | Tiến một dòng hiển thị theo chế độ hiện tại |
| `g` | Về đầu |
| `G` | Đến cuối |
| `/ERROR` rồi Enter | Tìm về phía trước theo mẫu ERROR |
| `?ERROR` rồi Enter | Tìm về phía sau |
| `n` | Lặp tìm theo hướng tìm trước đó |
| `N` | Lặp tìm theo hướng ngược lại |
| `h` | Xem trợ giúp |
| `q` | Thoát về shell |

Phím chữ hoa và chữ thường có thể có tác dụng khác. `g` không giống `G`; `n` không giống `N`. Các thao tác và tùy chọn được mô tả trong [less manual page](https://manpages.debian.org/bookworm/less/less.1.en.html).

### Tìm một thông báo nhưng vẫn đọc ngữ cảnh

Giả sử log có một dòng ERROR. Gõ `/ERROR`, nhấn Enter rồi đọc cả những dòng xung quanh. Một dòng lỗi riêng lẻ thường chưa đủ để biết nguyên nhân; sự kiện chuẩn bị, cảnh báo hoặc lần thử trước có thể nằm ngay phía trên.

Tìm kiếm của `less` thường dùng biểu thức chính quy. Những ký tự như dấu chấm hoặc ngoặc có thể có ý nghĩa mẫu, không luôn là ký tự cố định. Với người mới, bắt đầu bằng một từ đơn giản như `ERROR`; khi mẫu không cho kết quả mong đợi, kiểm tra cú pháp thay vì kết luận thông báo không có.

`n` tiếp tục theo hướng của lần tìm trước. Nếu vừa dùng `?ERROR`, `n` tiếp tục tìm ngược, không tự đổi sang phía cuối tệp.

### Hiện số dòng và xử lý dòng dài

```bash
less -N -- app.log
less -S -- app.log
```

`-N` hiển thị số dòng. `-S` cắt phần vượt bề ngang màn hình thay vì xuống dòng hiển thị; dùng các phím mũi tên trái/phải để dịch ngang khi phù hợp.

Một dòng trong tệp có thể chiếm nhiều hàng màn hình khi bị xuống dòng hiển thị. Đừng lấy số hàng bạn nhìn thấy làm số dòng vật lý của tệp. Chế độ hiển thị không tự thay newline trong dữ liệu nguồn.

Để tới một dòng cụ thể, có thể nhập số rồi `g`, chẳng hạn `120g` để đến dòng 120 nếu đầu vào có dòng đó. Với tệp lớn hoặc dữ liệu từ pipe, việc nhảy xa có thể cần đọc thêm đầu vào và không lập tức hoàn thành.

### Theo dõi trong less

Trong khi đọc một tệp đang tăng, `F` có thể chuyển sang chế độ chờ dữ liệu mới. Nhấn `Ctrl+C` để dừng chờ và trở lại khả năng điều hướng, sau đó dùng `q` để thoát.

Các bước này khác với việc gõ `F` ở dấu nhắc shell. Hãy xác định bạn đang ở shell hay pager trước khi nhập phím. Không cần dùng chức năng gọi trình soạn thảo hoặc chạy lệnh ngoài của pager để hoàn thành bài đọc tệp.

Nếu `less` không có trên một bản cài tối giản, ghi nhận giới hạn đó và dùng các công cụ hiện có cho phần khảo sát; không mặc định mọi môi trường đều có cùng bộ gói.

## 4. head: xem phần đầu có giới hạn

```bash
head -- app.log
head -n 20 -- app.log
```

Mặc định GNU `head` in tối đa 10 dòng đầu. `-n 20` chọn tối đa 20 dòng. Nếu tệp chỉ có 3 dòng, lệnh không tạo thêm 17 dòng cho đủ số yêu cầu.

Công cụ này hữu ích để kiểm tra đầu tệp, tiêu đề, định dạng hoặc những bản ghi đầu tiên. Ý nghĩa chính xác của các tùy chọn được nêu tại [GNU head manual page](https://manpages.debian.org/bookworm/coreutils/head.1.en.html).

Ví dụ với một tệp CSV, `head -n 5` cho biết tiêu đề và vài bản ghi đầu để bạn định hướng. Nó chưa chứng minh phần còn lại đều có cùng cấu trúc hoặc không có lỗi.

### Dòng khác byte

```bash
head -c 100 -- sample.txt
```

`-c` chọn byte thay vì dòng. Với dữ liệu UTF-8, giới hạn byte có thể cắt giữa một ký tự nhiều byte. Nếu mục tiêu là đọc vài dòng văn bản, dùng `-n` sẽ dễ hiểu hơn.

Khi có nhiều tệp đầu vào, `head` thường thêm phần tiêu đề cho từng tệp. Nếu muốn xử lý kết quả như dữ liệu, cần tính đến những dòng trình bày này. Với việc học cơ bản, mở từng tệp giúp giữ ngữ cảnh rõ ràng.

`head` không kiểm tra toàn bộ nội dung trước khi báo một phần đầu hợp lệ. Vì vậy, nó là công cụ xem nhanh, không phải công cụ xác nhận tệp đầy đủ hoặc không hỏng.

## 5. tail: xem phần cuối và chọn điểm bắt đầu

```bash
tail -- app.log
tail -n 30 -- app.log
```

Mặc định `tail` in tối đa 10 dòng cuối. `-n 30` yêu cầu phần cuối dài tối đa 30 dòng.

Dùng nó khi cần biết những bản ghi được ghi gần cuối tệp. “Cuối tệp” không luôn đồng nghĩa “sự kiện có thời gian mới nhất”: log có thể nhận sự kiện trễ, được ghép từ nhiều nguồn hoặc được sắp xếp khác. Đọc dấu thời gian và ngữ cảnh nếu dữ liệu có những trường đó.

### Dấu cộng thay đổi ý nghĩa của số

```bash
tail -n 5 -- app.log
tail -n +5 -- app.log
```

Dòng đầu lấy 5 dòng cuối. Dòng sau bắt đầu từ dòng thứ 5 rồi in phần còn lại, với số dòng được tính từ 1. Đừng bỏ qua dấu `+` khi sao chép lệnh từ tài liệu.

Ví dụ minh họa với tệp đúng 12 dòng:

| Lệnh | Các dòng được chọn |
|---|---|
| `head -n 3` | 1 đến 3 |
| `tail -n 3` | 10 đến 12 |
| `tail -n +3` | 3 đến 12 |

Các cú pháp `tail`, gồm theo dõi và điểm bắt đầu, có tại [GNU tail manual page](https://manpages.debian.org/bookworm/coreutils/tail.1.en.html).

### Xem một đoạn ở giữa

Với tệp văn bản ổn định, có thể chọn dòng 11 đến 15 bằng:

```bash
head -n 15 -- app.log | tail -n 5
```

`head` tạo phần gồm các dòng 1 đến 15, rồi `tail` chọn 5 dòng cuối của phần đó. Nếu tệp ngắn hơn dự tính, phạm vi sẽ khác; phải biết giả định về số dòng.

Đối với đọc tương tác, `less -N` và nhảy đến dòng cần xem thường thuận tiện hơn việc liên tục thay hai con số. Khi tệp đang thay đổi, số dòng và nội dung cũng có thể thay đổi giữa những lần đọc.

## 6. Theo dõi log: -f và -F là hai lựa chọn có khác biệt

### Theo tệp đang mở bằng -f

```bash
tail -n 20 -f -- app.log
```

Lệnh in phần cuối hiện tại rồi chờ dữ liệu ghi thêm. Không thấy dấu nhắc quay lại là hành vi chủ ý. Nhấn `Ctrl+C` để dừng lệnh theo dõi ở foreground và trở lại shell.

`tail -f` mặc định theo file descriptor, tức đối tượng tệp đã mở. Nếu một công cụ đổi tên tệp log rồi tạo tệp mới tại đường dẫn cũ, watcher có thể tiếp tục bám tệp cũ thay vì tệp mới mà bạn đang quan tâm.

### Theo tên và thử mở lại bằng -F

```bash
tail -n 20 -F -- app.log
```

Trong GNU `tail`, `-F` tương đương `--follow=name --retry`. Nó theo tên đường dẫn và tiếp tục thử khi cần mở lại, phù hợp với nhiều tình huống log bị đổi tên hoặc tạo mới.

Không dùng `-F` chỉ để che một lỗi đường dẫn hoặc quyền. Nếu công cụ báo không mở được, vẫn phải kiểm tra tên, quyền và cách dịch vụ ghi log. Việc tiếp tục chờ không chứng minh lỗi đã được xử lý.

### Chỉ quan sát dữ liệu mới

```bash
tail -n 0 -f -- app.log
```

`-n 0` không in phần cuối đã có lúc bắt đầu đọc, sau đó lệnh theo dõi dữ liệu mới. Nó hữu ích khi muốn quan sát những bản ghi phát sinh sau một thao tác kiểm thử đã chuẩn bị.

Tuy nhiên, `tail` không thay thế hệ thống thu thập log có bảo đảm lưu trữ. Tốc độ nhận dữ liệu còn phụ thuộc ứng dụng ghi, bộ đệm, thông báo thay đổi hệ thống tệp và cách xoay vòng log. Một tệp bị thay hoặc cắt trong lúc theo dõi có thể tạo giới hạn quan sát.

### Không áp dụng cho mọi định dạng log

Log văn bản có thể đọc bằng những công cụ này. Nếu dữ liệu là systemd journal nhị phân, dùng công cụ như `journalctl` theo quyền và phạm vi phù hợp. Tệp nén cần công cụ đọc hoặc giải nén tương ứng. Đuôi `.log` cũng không tự chứng minh nội dung là văn bản thông thường.

Việc dừng `tail` đang quan sát một tệp không phải thao tác dừng dịch vụ đang ghi tệp đó. Hai tiến trình có vai trò khác nhau; bài lab sẽ cho bạn nhìn thấy sự tách biệt này.

## 7. Đọc có ngữ cảnh và giữ dữ liệu nguyên vẹn

### Đầu ra hiển thị không phải bản sửa tệp

Các lệnh đọc trong bài không ghi lại nội dung vào nguồn khi dùng theo các ví dụ chỉ xem. `cat -n` không lưu số dòng vào nguồn; `less -N` chỉ thay cách hiển thị; `head` và `tail` không tự cắt tệp gốc.

Nếu thêm `>` hoặc `>>`, bạn đã thay đổi đích stdout và có thể tạo hoặc ghi đè một tệp. Hãy phân biệt “chọn phần nội dung để in” với “sửa nội dung của tệp”.

### Một phần đầu hoặc cuối không đại diện cho toàn bộ tệp

Không thấy ERROR trong 10 dòng cuối không chứng minh toàn bộ tệp không có lỗi. Hãy mở rộng ngữ cảnh hoặc dùng tìm kiếm theo câu hỏi điều tra. Ngược lại, thấy một ERROR không tự chứng minh trạng thái hiện tại còn lỗi nếu đã có bản ghi phục hồi sau đó.

### Quyền và nội dung nhạy cảm

Nếu nhận `Permission denied`, xác nhận bạn đang đọc đúng đối tượng và có vai trò phù hợp. Không chuyển mọi lệnh sang `sudo` mà chưa kiểm tra. Log và cấu hình có thể chứa tên người dùng, token, địa chỉ nội bộ hoặc dữ liệu cá nhân; chỉ chia sẻ phần cần thiết đã xử lý phù hợp.

Nếu chữ hiển thị bị lỗi, kiểm tra mã hóa của nội dung, locale và terminal. `cat` không tự đổi mọi mã hóa thành UTF-8. Việc thấy ký tự lạ có thể là vấn đề hiển thị hoặc do bạn đang mở dữ liệu nhị phân, chưa đủ để kết luận ổ đĩa hỏng.

### Tệp đang ghi không phải ảnh chụp cố định

Hai lần chạy `tail` có thể thấy hai phần cuối khác nhau vì dịch vụ vẫn hoạt động. Một số báo cáo điều tra cần bản dữ liệu ổn định có thời điểm thu thập rõ ràng; khi đó hãy dùng quy trình thu thập phù hợp thay vì giả định một cửa sổ theo dõi là toàn bộ bằng chứng.

## 8. Thực hành với dữ liệu giả lập

### 8.1. Tạo thư mục và log mẫu

Trong Bash, tạo thư mục riêng:

```bash
lab_root="$(mktemp -d "${TMPDIR:-/tmp}/linux-readers.XXXXXX")"
printf 'Thu muc lab: %s\n' "$lab_root"
```

Chỉ tiếp tục khi lệnh thành công và biến trỏ đến thư mục mới. Nếu lỗi hoặc biến rỗng, dừng; không dùng một thư mục có tài liệu thật để thay thế.

Tạo tệp ngắn có tab và dòng rỗng:

```bash
printf 'name\tstatus\n\nworker-a\tok\n' > "$lab_root/short notes.txt"
```

Tạo log 30 dòng. Đây là dữ liệu học tập, không phải log thật của hệ thống:

```bash
for ((line_no=1; line_no<=30; line_no++)); do
    if ((line_no == 7 || line_no == 23)); then
        printf 'event=%02d level=ERROR message=sample_failure\n' "$line_no"
    else
        printf 'event=%02d level=INFO message=sample_ok\n' "$line_no"
    fi
done > "$lab_root/app.log"
```

Nếu chạy lại khối tạo log, dấu `>` làm tệp mẫu có lại 30 dòng ban đầu. Không chạy lại khối đó trong lúc bạn đang cần giữ kết quả ghi thêm ở phần theo dõi.

### 8.2. Đọc tệp ngắn

```bash
cat -- "$lab_root/short notes.txt"
cat -n -- "$lab_root/short notes.txt"
cat -b -- "$lab_root/short notes.txt"
cat -T -E -- "$lab_root/short notes.txt"
```

Trước khi đọc phần hướng dẫn, trả lời:

- Dòng rỗng có được đánh số bởi `-n` không?
- Với `-b`, dòng dữ liệu `worker-a` có số mấy?
- Tab được biểu diễn thế nào?
- Các ký hiệu hiển thị có tự được ghi vào nguồn không?

### 8.3. Xem đầu, cuối và đoạn giữa

```bash
head -n 3 -- "$lab_root/app.log"
tail -n 3 -- "$lab_root/app.log"
head -n 15 -- "$lab_root/app.log" | tail -n 5
```

Dự đoán các giá trị `event` được in ở mỗi lệnh. Sau đó so sánh:

```bash
tail -n 5 -- "$lab_root/app.log"
tail -n +28 -- "$lab_root/app.log"
```

Hai lệnh chọn số dòng khác nhau dù đều có dữ liệu gần cuối.

### 8.4. Đọc và tìm trong less

Trong terminal tương tác có `less`:

```bash
less -N -- "$lab_root/app.log"
```

Thực hiện lần lượt:

1. Gõ `g` để về đầu.
2. Gõ `/ERROR` rồi Enter, ghi lại số event tại kết quả đầu.
3. Gõ `n`, ghi lại kết quả tiếp theo.
4. Gõ `N` để quay theo hướng ngược lại.
5. Gõ `G` để đến cuối, rồi `g` để về đầu.
6. Gõ `q` để thoát.

Không cần gõ chữ `q` kèm Enter ở dấu nhắc shell. Nếu pager tự thoát hoặc có hành vi khác, xem tùy chọn phiên, cấu hình `LESS` và môi trường terminal; đừng mặc định nó vẫn đang mở.

### 8.5. Theo dõi dữ liệu ghi thêm bằng hai terminal

Trong terminal A, in đường dẫn để dùng ở terminal B, rồi bắt đầu theo dõi:

```bash
printf 'Duong dan cho terminal B: %s\n' "$lab_root/app.log"
tail -n 3 -f -- "$lab_root/app.log"
```

Bạn sẽ thấy ba bản ghi cuối hiện có rồi lệnh tiếp tục chờ. Giữ terminal A đang chạy.

Trong terminal B, lấy đúng đường dẫn tuyệt đối đã in ở A. Có thể nhập qua `read` để giữ nguyên chuỗi, dán đường dẫn không kèm các dấu nháy dùng để minh họa:

```bash
IFS= read -r -p 'Dan duong dan app.log tu terminal A: ' lab_log
ls -l -- "$lab_log"
head -n 1 -- "$lab_log"
```

Nếu đường dẫn không đúng tệp lab hoặc bất kỳ bước kiểm tra nào thất bại, dừng và sửa đường dẫn trước khi ghi. Khi đã xác nhận đúng tệp mẫu, ghi thêm:

```bash
printf 'event=31 level=INFO message=appended_from_terminal_b\n' >> "$lab_log"
```

Quan sát A nhận bản ghi mới. Trong A, nhấn `Ctrl+C` để dừng theo dõi. Sau đó ở B ghi tiếp:

```bash
printf 'event=32 level=INFO message=after_watcher_stopped\n' >> "$lab_log"
```

Quay lại A:

```bash
tail -n 2 -- "$lab_root/app.log"
```

Nếu bạn thực hiện đúng một lần mỗi lệnh ghi thêm, phần cuối phải chứa event 31 và 32. Điều này chứng minh dừng tiến trình đọc ở A không ngăn một tiến trình khác tiếp tục ghi tệp.

Có thể thử `F` trong `less` để quan sát thêm, nhưng không cần mở thêm một tiến trình ghi tự động. Khi kết thúc chờ, dùng `Ctrl+C`, rồi quay lại chế độ đọc và `q` theo trạng thái hiện tại.

### 8.6. Báo cáo ngắn

Ghi công cụ đã chọn cho bốn nhiệm vụ: đọc tệp ngắn, tìm ERROR trong log, lấy ba dòng cuối và theo dõi bản ghi mới. Với mỗi nhiệm vụ, nêu một thao tác và bằng chứng quan sát.

Không xóa log thật hoặc thư mục hệ thống để dọn sau bài. Bài không yêu cầu xóa đệ quy thư mục lab; dữ liệu tạm có thể được hệ thống dọn về sau và không nên dùng làm nơi lưu lâu dài.

## 9. Bài tập tự giải

### Câu 1 — Chọn công cụ

Chọn công cụ phù hợp nhất và nêu lý do:

1. Một cấu hình văn bản 8 dòng cần nhìn toàn bộ.
2. Một tệp 100.000 dòng cần đi lên/xuống và tìm một thông báo.
3. Kiểm tra 5 dòng đầu của một tệp xuất dữ liệu.
4. Xem 30 dòng cuối của log.
5. Quan sát phần ghi mới trong một log thường bị đổi tên rồi tạo lại khi luân chuyển.

### Câu 2 — Tính phần được chọn

Tệp ổn định có đúng 50 dòng, mỗi dòng kết thúc bằng newline. Những lệnh sau chọn dòng nào?

```bash
head -n 4 -- sample.txt
tail -n 4 -- sample.txt
tail -n +47 -- sample.txt
head -n 20 -- sample.txt | tail -n 6
```

### Câu 3 — Tìm trong less

Bạn đã dùng `?ERROR` để tìm ngược. Sau đó nhấn `n`. Công cụ tiếp tục theo hướng nào? Muốn lặp tìm theo hướng ngược lại với lần trước thì dùng phím gì? Muốn thoát pager thì dùng gì?

### Câu 4 — Log được luân chuyển

`tail -f` đang mở `app.log`. Công cụ khác đổi tên tệp thành `app.log.1` rồi tạo `app.log` mới để ghi. Vì sao watcher có thể không hiện bản ghi của tệp mới? `-F` thay đổi lựa chọn theo dõi như thế nào?

### Câu 5 — Không thấy lỗi

Người học chạy `tail -n 10` và không thấy ERROR, rồi kết luận toàn bộ log không có lỗi. Kết luận thiếu dữ kiện gì? Nêu một cách đọc tiếp để điều tra mà vẫn giữ ngữ cảnh.

### Câu 6 — Tệp nguồn có bị thay đổi?

Sau khi chạy `cat -n`, người học muốn “xóa số dòng vừa thêm trong tệp”. Vì sao thường không cần làm vậy? Trường hợp nào trong dòng lệnh có thể biến việc xem đầu ra thành một thao tác ghi riêng?

### Câu 7 — Byte và ký tự

Vì sao `head -c 10` không luôn tương đương lấy 10 ký tự tiếng Việt? Nếu chỉ cần vài dòng văn bản để đọc, nên chọn cách giới hạn nào?

## 10. Hướng dẫn tự đối chiếu

### Kết quả lab trước khi ghi thêm

| Lệnh hoặc thao tác | Kết quả chính |
|---|---|
| `cat -n` với tệp ngắn | Đánh số cả dòng rỗng; dòng worker-a là số 3 |
| `cat -b` với tệp ngắn | Dòng rỗng không nhận số; dòng worker-a là số 2 |
| `cat -T -E` | Tab hiện thành `^I`; các dòng có newline hiện dấu kết thúc `$` |
| `head -n 3` trên log ban đầu | Event 01, 02, 03 |
| `tail -n 3` trên log ban đầu | Event 28, 29, 30 |
| `head -n 15` rồi `tail -n 5` | Event 11 đến 15 |
| `tail -n 5` trên log ban đầu | Event 26 đến 30 |
| `tail -n +28` trên log ban đầu | Event 28 đến 30 |
| `/ERROR` từ đầu trong less | Kết quả đầu ở event 07 |
| `n` sau tìm xuôi đó | Đến event 23 |
| `N` sau đó | Quay về event 07 |

Sau bước ghi thêm đúng một lần, tệp có thêm event 31 và 32. Nếu chạy lặp các lệnh append, có thể có các bản ghi trùng; báo cáo theo điều thực tế đã làm thay vì tự sửa nguồn để che khác biệt.

### Gợi ý bài tập

**Câu 1.** Có thể chọn lần lượt `cat`, `less`, `head -n 5`, `tail -n 30` và `tail -F`. Với tệp ngắn vẫn có thể dùng pager, nhưng `cat` đủ đáp ứng yêu cầu nhìn toàn bộ. Với log luân chuyển, theo tên giúp bám đường dẫn cần quan sát, còn quyền và cơ chế ghi vẫn phải đúng.

**Câu 2.** Các phạm vi là 1–4; 47–50; 47–50; và 15–20. Lệnh cuối lấy phần 1–20 rồi chọn 6 dòng cuối của phần đó. Các kết quả dựa trên giả định tệp có đúng số dòng và ổn định trong lúc đọc.

**Câu 3.** `n` tiếp tục theo hướng tìm ngược của `?ERROR`. `N` lặp tìm theo hướng ngược với lần tìm trước; `q` thoát pager. Trước khi nhập, kiểm tra chương trình nào đang nhận phím.

**Câu 4.** `-f` mặc định theo file descriptor của đối tượng đã mở, nên có thể vẫn bám tệp đã đổi tên. `-F` theo tên và thử mở lại, hữu ích khi đường dẫn cũ được thay bằng một tệp mới. Nó không bảo đảm mọi sự kiện đều được thu đầy đủ trong mọi kiểu xoay vòng.

**Câu 5.** Mười dòng cuối chỉ là một phần nhỏ và không đại diện toàn bộ lịch sử. Dùng `less` để tìm rồi đọc các dòng xung quanh, hoặc chọn phạm vi rộng hơn theo thời điểm cần điều tra. Đọc cả dấu hiệu phục hồi sau lỗi nếu có.

**Câu 6.** Số dòng do `cat -n` thêm vào stdout, không sửa nguồn khi chỉ xem như ví dụ. Thêm chuyển hướng `>` hoặc `>>` có thể tạo một thao tác ghi vào đích; khi đó phải kiểm tra đường dẫn và tránh đích là chính nguồn.

**Câu 7.** `-c` đếm byte, còn một ký tự UTF-8 có thể dùng nhiều byte. Giới hạn có thể cắt giữa ký tự. Nếu mục tiêu là xem vài dòng, dùng `head -n` với số dòng rõ ràng; việc đọc ký tự còn phụ thuộc mã hóa và môi trường hiển thị.

Khi đọc một tệp, hãy biết bạn đang nhìn toàn bộ hay chỉ một phần, dữ liệu có đang thay đổi hay không và thao tác nào đưa bạn trở lại shell. Những điều đó giúp biến phần văn bản hiển thị thành bằng chứng chẩn đoán đúng phạm vi.