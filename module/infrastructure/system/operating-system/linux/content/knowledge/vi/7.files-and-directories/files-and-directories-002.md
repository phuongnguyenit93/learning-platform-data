# Duyệt và kiểm tra tệp bằng ls, file, stat và realpath

Một đường dẫn tồn tại chưa cho biết đó là tệp thường, thư mục hay liên kết tượng trưng. Một tên kết thúc bằng `.png` chưa chứng minh dữ liệu bên trong là ảnh. Một dòng thời gian cũng chưa cho biết đó là thời điểm tạo tệp hay lần đổi metadata gần nhất. Khi quản trị Ubuntu, cần ghép những loại thông tin này để hiểu đúng đối tượng trước khi đọc, sao chép hoặc thay đổi nó.

Bốn công cụ trong bài trả lời các câu hỏi bổ sung cho nhau: `ls` cho cái nhìn về tên và thông tin liệt kê; `file` nhận diện dạng dữ liệu; `stat` hiển thị metadata; `realpath` phân giải đường dẫn. Bài dùng các thao tác quan sát trên Linux và một thư mục thực hành riêng. Không cần `sudo`, cài gói hay thay đổi cấu hình hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Duyệt một thư mục, bao gồm các tên ẩn, và phân biệt liệt kê nội dung với xem chính thư mục.
- Đọc những trường quan trọng trong kết quả `ls -l`.
- Dùng `file` để kiểm tra dạng nội dung thay vì suy đoán từ phần mở rộng.
- Dùng `stat` để xem kích thước byte, inode, chủ sở hữu và các mốc thời gian.
- Phân biệt metadata của liên kết tượng trưng với metadata của đích liên kết.
- Dùng `realpath -e` khi cần yêu cầu đường dẫn đích tồn tại, và hiểu giới hạn của kết quả phân giải.

## 1. Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ nên bắt đầu |
|---|---|
| Trong thư mục có những tên nào? | `ls` |
| Chính thư mục này có quyền và chủ sở hữu nào? | `ls -ld` hoặc `stat` |
| Tệp có vẻ chứa văn bản, ảnh, chương trình hay dữ liệu khác? | `file` |
| Kích thước chính xác theo byte là bao nhiêu? | `stat -c '%s'` |
| Inode, số liên kết cứng và thời gian thay đổi là gì? | `stat` |
| Đường dẫn này cuối cùng phân giải tới đâu? | `realpath` |
| Có chắc mọi thành phần và đích liên kết đang tồn tại không? | `realpath -e`, kết hợp đọc lỗi và mã thoát |

Không công cụ nào ở trên xác nhận đầy đủ “tệp này an toàn và đúng với nghiệp vụ”. Ví dụ, `file` nhận diện là PDF không chứng minh tài liệu không độc hại; `realpath` in một đường dẫn không chứng minh ứng dụng có quyền đọc nội dung ở đó.

### Môi trường công cụ trên Ubuntu

Các bản Ubuntu có thể cung cấp `ls`, `stat`, `realpath` từ GNU Coreutils hoặc uutils Coreutils, tùy phiên bản và cấu hình. Từ Ubuntu 25.10, uutils trở thành provider mặc định cho nhiều tiện ích; các provider cũ vẫn có thể được cung cấp. Tra bản đang cài thay vì mặc định đầu ra giống hệt một ảnh chụp cũ. Tham khảo [tài liệu Ubuntu về các tiện ích hệ thống thay thế](https://ubuntu.com/os/docs/latest/reference/system-utilities/sudo-rs/).

Các lệnh quan sát:

```bash
type -a ls file stat realpath
ls --version
stat --version
realpath --version
file --version
```

`type -a` còn giúp phát hiện alias hoặc hàm shell cùng tên. Ví dụ, alias `ls` có thể bật màu hay thêm tùy chọn mà bạn không gõ trực tiếp. Các ví dụ sau giả định không có alias hoặc hàm làm thay đổi ý nghĩa của lệnh. Nếu có khác biệt, xem `--help` và trang `man` cài trên máy trước khi kết luận lỗi dữ liệu.

Trong các khối lệnh, dấu `--` kết thúc danh sách tùy chọn đối với các công cụ đang dùng. Dấu nháy kép quanh một biến đường dẫn giữ tên có khoảng trắng thành một đối số.

## 2. Dùng ls để duyệt tên và xem một đối tượng

### 2.1. Thư mục hiện tại và thư mục được chỉ định

```bash
pwd
ls
ls -- /etc
```

`pwd` cho biết thư mục làm việc. `ls` không có toán hạng thường liệt kê thư mục hiện tại. `ls /etc` liệt kê nội dung trực tiếp của `/etc`, không tự chuyển thư mục của shell.

Trên terminal, `ls` có thể bố trí nhiều cột; khi đầu ra được chuyển hướng, dạng trình bày có thể khác. Muốn mỗi mục trên một dòng để dễ quan sát:

```bash
ls -1 -- /etc
```

Ký tự ở tùy chọn trên là số **1**, khác với chữ **l** của tùy chọn dạng dài.

### 2.2. Tên ẩn và các mục dấu chấm

Trong Linux, tên bắt đầu bằng `.` thường được gọi là tên ẩn theo quy ước hiển thị. Nó không tự có quyền bảo vệ đặc biệt.

```bash
ls -a -- /etc
ls -A -- /etc
```

- `-a` bao gồm các tên bắt đầu bằng dấu chấm, kể cả `.` và `..` khi liệt kê thư mục theo cách thông thường.
- `-A` cũng bao gồm các tên ẩn, nhưng bỏ hai mục đặc biệt `.` và `..`.

Một thư mục trông trống với `ls` có thể vẫn chứa `.config`. Trước khi kết luận thư mục không có dữ liệu, hãy xét cả tên ẩn. Các tùy chọn này được mô tả trong [hướng dẫn ls của uutils](https://uutils.org/coreutils/docs/utils/ls.html).

### 2.3. Liệt kê nội dung khác với xem chính thư mục

```bash
ls -l -- /etc
ls -ld -- /etc
```

Lệnh đầu liệt kê thông tin các mục bên trong `/etc`. Lệnh sau dùng `-d` để xem bản thân đối tượng thư mục `/etc`.

Đây là khác biệt quan trọng khi kiểm tra quyền truy cập. Bạn có thể cần biết chủ sở hữu và quyền của thư mục chứa tệp, chứ không chỉ các tệp bên trong nó. `-d` cũng không có nghĩa là “chỉ lọc thư mục trong mọi danh sách đầu vào”; nó thay đổi cách xử lý toán hạng thư mục, thay vì đi vào liệt kê nội dung.

Có thể xem đồng thời hai thư mục mà không duyệt vào trong:

```bash
ls -ld -- /etc /var
```

Không cần thêm `sudo` chỉ vì một đường dẫn là thư mục hệ thống. Nếu thao tác quan sát thông thường được phép, hãy dùng quyền hiện có. Khi bị từ chối, đọc thông báo và xác định thành phần đường dẫn có vấn đề trước.

## 3. Đọc kết quả ls -l có chọn lọc

Một dòng minh họa cho tệp thường:

```text
-rw-r----- 1 linh devops 11 Dec 15 10:30 notes.txt
```

Đây là dữ liệu giả để giải thích trường, không phải kết quả cố định bạn phải thu được.

| Phần | Cách đọc |
|---|---|
| `-` đầu tiên | Loại đối tượng: ở đây là tệp thường |
| `rw-r-----` | Các bit quyền theo ba nhóm chủ sở hữu, nhóm và người khác |
| `1` | Số liên kết cứng tới inode theo thông tin được trả về |
| `linh` | Tên chủ sở hữu |
| `devops` | Tên nhóm sở hữu |
| `11` | Kích thước biểu kiến của tệp thường, trong dạng hiển thị byte thông thường |
| `Dec 15 10:30` | Thời gian được hiển thị; mặc định thông thường là mtime |
| `notes.txt` | Tên của mục |

Các ký tự loại đối tượng thường gặp:

| Ký tự | Loại đối tượng |
|---|---|
| `-` | Tệp thường |
| `d` | Thư mục |
| `l` | Liên kết tượng trưng |
| `b` | Thiết bị khối |
| `c` | Thiết bị ký tự |
| `p` | FIFO, hay named pipe |
| `s` | Socket |

Sau phần quyền có thể còn có ký hiệu bổ sung liên quan tới ACL hoặc thông tin bảo vệ khác. Không dùng bảng đơn giản này để suy ra toàn bộ khả năng truy cập của một tài khoản. Với thiết bị khối hoặc thiết bị ký tự, phần thường hiển thị kích thước có thể là cặp số thiết bị; không diễn giải nó như số byte tệp thường.

### 3.1. Kích thước dễ đọc và kích thước chính xác

```bash
ls -lh -- /etc
```

`-h` làm các kích thước phù hợp trong dạng dài dễ đọc hơn bằng đơn vị như K hoặc M. Đó là cách trình bày có quy đổi và làm tròn, không phải lựa chọn tốt nhất để đối chiếu chính xác số byte.

Khi cần một con số byte rõ ràng cho một tệp, dùng:

```bash
stat -c '%s' -- /etc/os-release
```

Nếu `/etc/os-release` là liên kết tượng trưng trên máy, cần quyết định bạn muốn kích thước của liên kết hay của đích; phần về liên kết phía sau sẽ giải thích `stat -L`.

Kích thước của chính một thư mục không phải tổng kích thước các tệp nằm trong cây thư mục đó. Dòng `total` khi liệt kê dài cũng liên quan đến không gian cấp phát của các mục được liệt kê và đơn vị hiển thị, không phải phép cộng đơn giản mọi byte trong toàn bộ cây. Khi nhu cầu là dung lượng sử dụng, đó là câu hỏi khác với kích thước biểu kiến của từng tệp.

### 3.2. Sắp xếp để kiểm tra nhanh

```bash
ls -lt -- /etc
ls -lS -- /etc
```

- `-t` thường sắp xếp theo thời gian sửa đổi, mới trước, nếu không có tùy chọn thời gian khác can thiệp.
- `-S` sắp xếp theo kích thước, lớn trước.
- `-r` đảo thứ tự sắp xếp đang dùng, ví dụ `ls -ltr` đưa các mục cũ hơn lên trước theo cách chọn thời gian tương ứng.

Các thao tác này giúp quan sát, không thay thế một công cụ theo dõi thay đổi. Nhiều mục có thể có cùng thời gian hoặc kích thước. Định dạng ngày tháng còn phụ thuộc locale, tuổi của mốc thời gian và cấu hình hiển thị. Tham khảo [trang hướng dẫn GNU ls trên Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man1/ls.1.html).

Màu sắc cũng có thể tùy chỉnh hoặc biến mất khi chuyển đầu ra sang công cụ khác. Dùng loại đối tượng và metadata rõ ràng thay vì chỉ ghi nhớ “màu này là loại tệp này”.

## 4. Dùng file để nhận diện dạng dữ liệu

Tên tệp và nội dung là hai nguồn thông tin khác nhau. Một người có thể đổi tên văn bản thành `photo.png` mà không biến nó thành ảnh.

```bash
file -- /etc/os-release
file -- /bin/sh
```

`file` dùng các phép kiểm tra trên hệ thống tệp, dấu hiệu dữ liệu được nhận biết và đặc điểm văn bản để phân loại. Nó không chỉ nhìn phần mở rộng. Kết quả có thể cho biết văn bản, dữ liệu nén, ảnh, tệp thực thi, liên kết hay loại chưa được nhận diện rõ.

Hai cách hiển thị thường dùng:

```bash
file -b -- /etc/os-release
file --mime-type -- /etc/os-release
```

- `-b` bỏ tiền tố tên tệp trong dòng kết quả.
- `--mime-type` trả kiểu MIME theo khả năng nhận diện, ví dụ `text/plain` cho nhiều loại văn bản thuần.

Với một liên kết, kết quả còn phụ thuộc việc có theo đích hay không; không dùng các ví dụ đường dẫn hệ thống trên để mặc định mọi máy sẽ trả đúng một chuỗi. Tùy chọn theo liên kết được trình bày ở phần sau.

### Giới hạn của kết luận từ file

`file` đưa ra kết quả phân loại theo dữ liệu và cơ sở nhận diện của phiên bản đang dùng. Một tệp bị cắt ngắn hoặc định dạng đặc biệt có thể chỉ được gọi là `data`; kết quả này không tự chứng minh tệp đã hỏng. Một đoạn văn bản cũng có thể được nhận diện cụ thể hơn nếu chứa các dấu hiệu đặc trưng.

`file` không thực thi chương trình chỉ vì đối tượng được nhận diện là executable. Tuy nhiên, việc đọc và phân tích dữ liệu không tương đương kiểm tra toàn vẹn hoặc kiểm tra nội dung an toàn. Muốn biết tệp tải xuống có đúng bản mong đợi hay không, cần cơ chế kiểm chứng tương ứng như checksum hoặc chữ ký từ nguồn đã xác định.

Cách phân loại và các tùy chọn được mô tả trong [trang hướng dẫn file của Ubuntu](https://manpages.ubuntu.com/manpages/resolute/man1/file.1.html).

## 5. Dùng stat để đọc metadata chi tiết

```bash
stat -- /etc
stat -- /etc/os-release
```

`stat` có thể hiển thị loại đối tượng, kích thước, thông tin cấp phát, thiết bị, inode, số liên kết, quyền, chủ sở hữu và các mốc thời gian. Dạng trình bày có thể khác nhẹ theo provider và locale.

Một số khái niệm cần tách riêng:

- **Size:** kích thước biểu kiến theo byte, phù hợp để hỏi nội dung tệp thường dài bao nhiêu.
- **Blocks:** thông tin các khối được cấp phát; nó không nhất thiết bằng Size chia một hằng số rồi làm tròn trong mọi trường hợp.
- **Inode:** số nhận diện một đối tượng trong phạm vi hệ thống tệp tại thời điểm quan sát.
- **Device:** thông tin thiết bị/hệ thống tệp giúp đặt inode vào đúng phạm vi.
- **Links:** số liên kết cứng, không phải số liên kết tượng trưng đang trỏ tới tên đó.

Hai đường dẫn cùng cặp thiết bị và inode có thể đang tham chiếu cùng đối tượng. Chỉ so sánh số inode giữa hai hệ thống tệp khác nhau không đủ; inode cũng có thể được tái sử dụng sau khi đối tượng cũ bị xóa. Việc chẩn đoán ở đây là một quan sát theo thời điểm, không phải mã định danh vĩnh viễn.

### 5.1. Chỉ lấy các trường cần thiết

Ví dụ định dạng một dòng để người quản trị đọc:

```bash
stat -c 'name=%n size=%s inode=%i device=%d links=%h' -- /etc/os-release
```

Các chuỗi định dạng thường dùng với trạng thái tệp:

| Mã định dạng | Thông tin |
|---|---|
| `%n` | Tên toán hạng |
| `%F` | Loại đối tượng |
| `%s` | Kích thước theo byte |
| `%i` | Số inode |
| `%d` | Số thiết bị ở dạng thập phân |
| `%h` | Số liên kết cứng |
| `%a` | Quyền ở dạng bát phân |
| `%A` | Quyền ở dạng dễ đọc |
| `%U`, `%G` | Tên chủ sở hữu và nhóm |
| `%y` | Thời điểm sửa dữ liệu, dạng dễ đọc |

`-c` cho phép đặt định dạng và tự kết thúc mỗi bản ghi bằng ký tự xuống hàng theo cách dùng thông thường. Đừng nhầm mã của trạng thái tệp với chế độ `stat -f` dành cho hệ thống tệp: ý nghĩa một số mã định dạng thay đổi giữa hai chế độ. Xem [hướng dẫn stat của uutils](https://uutils.org/coreutils/docs/utils/stat.html).

Một tên tệp có thể chứa ký tự xuống hàng hoặc ký tự đặc biệt, nên dòng có nhãn ở trên phục vụ quan sát các tên thông thường trong bài; nó không tự tạo thành một định dạng trao đổi an toàn cho mọi tên tệp.

### 5.2. Hiểu đúng bốn loại thời gian

| Tên thường thấy | Thuật ngữ | Ý nghĩa chính |
|---|---|---|
| Access | atime | Mốc truy cập theo cơ chế cập nhật của hệ thống tệp |
| Modify | mtime | Mốc sửa dữ liệu tệp; với thư mục, thay đổi danh sách mục có thể làm mtime đổi |
| Change | ctime | Mốc thay đổi trạng thái inode, chẳng hạn nội dung hoặc metadata |
| Birth | btime | Mốc tạo nếu hệ thống có cung cấp thông tin này |

**ctime không có nghĩa là creation time.** Việc đổi quyền hoặc chủ sở hữu có thể làm ctime thay đổi mà không phải là tạo mới tệp. Khi không biết thời điểm tạo, `stat` có thể hiển thị `-` ở Birth; không dùng ctime làm dữ liệu thay thế rồi gọi đó là ngày tạo.

atime chịu ảnh hưởng của các thiết lập như `relatime` hoặc `noatime`, vì vậy một lần đọc không bảo đảm tạo một giá trị atime mới như bạn dự đoán. Các khái niệm thời gian được giải thích trong [Linux inode(7)](https://www.man7.org/linux/man-pages/man7/inode.7.html).

Khi đối chiếu hai bản chụp metadata, giữ lại múi giờ và độ chính xác hiển thị. Hai sự kiện rất gần nhau có thể trông giống nhau ở một cách hiển thị rút gọn. Metadata thời gian cũng không cho biết tài khoản nào đã thực hiện thao tác; câu hỏi đó cần nguồn nhật ký phù hợp.

## 6. Kiểm tra liên kết tượng trưng và đích của nó

Một symlink chứa một đường dẫn đích. Đường dẫn ấy có thể là tương đối, có thể là tuyệt đối và có thể trỏ tới một tên không tồn tại. Liên kết vẫn là một đối tượng riêng ngay cả khi đích đã mất.

Giả sử thư mục thực hành có:

```text
notes-link → notes.txt
```

Có hai câu hỏi khác nhau: “liên kết này là gì?” và “đích cuối của nó là gì?”.

| Lệnh | Đối tượng được quan sát theo cách dùng trong bảng |
|---|---|
| `ls -ld -- notes-link` | Liên kết được chỉ định, thường hiển thị cả `-> notes.txt` |
| `stat -- notes-link` | Metadata của chính liên kết |
| `stat -L -- notes-link` | Metadata của đích sau khi theo liên kết |
| `file -h -- notes-link` | Nhận diện chính liên kết, không theo đích |
| `file -L -- notes-link` | Theo đích để nhận diện đối tượng/dữ liệu đích |
| `realpath -e -- notes-link` | Phân giải đường dẫn đích, yêu cầu các thành phần tồn tại |

Với `file`, dùng rõ `-h` hoặc `-L` khi cần kiểm soát cách xử lý liên kết; hành vi mặc định có thể liên quan thiết lập môi trường. Với `stat`, `-L` là tùy chọn theo liên kết. Các dạng này được trình bày trong [hướng dẫn file](https://manpages.ubuntu.com/manpages/resolute/man1/file.1.html) và [hướng dẫn stat trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/stat.1.html).

Kích thước của một symlink trên Linux thường phản ánh độ dài đường dẫn được lưu trong liên kết, không phải kích thước nội dung tệp đích. Hai con số khác nhau không tự chứng minh dữ liệu bị thiếu.

Với liên kết hỏng, `stat` không theo liên kết có thể thành công vì bản thân liên kết vẫn có đó, trong khi `stat -L` thất bại vì không tìm được đích. Đây là hai kết quả tương thích với nhau, không phải mâu thuẫn giữa các công cụ.

Khi muốn xem chính liên kết, tránh tùy tiện thêm dấu `/` sau tên. Dấu gạch chéo cuối đường dẫn mang yêu cầu xử lý đường dẫn như thư mục và có thể làm thay đổi hành vi phân giải.

## 7. Dùng realpath để phân giải đường dẫn

`realpath` giúp chuyển một đường dẫn thành dạng tuyệt đối đã được phân giải theo chế độ lựa chọn, xử lý các thành phần như `.`, `..` và symlink. Nó không đổi thư mục của shell, không đổi tên đối tượng và không tạo ra tệp ở đường dẫn được in.

Ví dụ không yêu cầu ghi dữ liệu:

```bash
realpath -- .
realpath -e -- /etc/os-release
```

Lệnh thứ nhất giúp quan sát đường dẫn của thư mục hiện tại sau phân giải. Lệnh thứ hai có thể trả một đường dẫn khác `/etc/os-release` nếu đối tượng đó là liên kết.

### 7.1. Chọn điều kiện tồn tại một cách tường minh

| Cách dùng | Ý nghĩa cần nhớ |
|---|---|
| `realpath duong-dan` | Trong cách dùng thông thường của các provider nêu trong bài, các thành phần trước thành phần cuối phải tồn tại; thành phần cuối có thể chưa tồn tại |
| `realpath -e duong-dan` | Yêu cầu tất cả thành phần và đích được phân giải tồn tại |
| `realpath -m duong-dan` | Cho phép phân giải cả khi một số thành phần chưa tồn tại |

Nếu cần kiểm tra một đích hiện có, dùng `-e` để biểu đạt ý định. Nếu chỉ dựng một đường dẫn dự kiến, `-m` có thể phù hợp, nhưng kết quả in ra không xác nhận thư mục đích có thật hoặc có thể ghi được. Các chế độ này được mô tả trong [hướng dẫn realpath của uutils](https://uutils.org/coreutils/docs/utils/realpath.html).

Một lỗi phân giải cần được quan sát cùng mã thoát:

```bash
realpath -e -- /duong-dan-chua-duoc-tao/trong-bai
ma_thoat=$?
printf 'Ma thoat: %d\n' "$ma_thoat"
```

Đường dẫn trên là minh họa cho trường hợp chưa được tạo, không phải một vị trí phải tạo trên hệ thống. Lỗi có thể liên quan tên không tồn tại, thiếu quyền duyệt hoặc vòng liên kết; đọc chẩn đoán cụ thể thay vì coi mọi lỗi là “tệp đã bị xóa”.

### 7.2. Không chỉ là xóa văn bản ../

Nếu một thành phần là symlink, việc đi qua nó rồi xử lý `..` có thể khác với việc xóa hai đoạn ký tự trong chuỗi. `realpath` có chế độ xử lý liên kết theo thứ tự vật lý hoặc logic; chế độ thông thường là phân giải liên kết khi gặp.

Vì vậy, không tự rút gọn một đường dẫn có liên kết bằng cách xóa `ten/..` rồi kết luận đó chắc chắn là cùng một đối tượng. Khi cần xử lý nâng cao, tra các tùy chọn `-P`, `-L` và `-s` của bản đang cài. [Hướng dẫn GNU realpath](https://manpages.debian.org/trixie/coreutils/realpath.1.en.html) phân biệt các lựa chọn này.

Một kết quả `realpath -e` là quan sát ở thời điểm chạy. Đối tượng có thể bị thay hoặc đổi liên kết sau đó; công cụ cũng không cấp thêm quyền truy cập. Nó hữu ích để hiểu đường dẫn, nhưng không thay thế cơ chế kiểm soát mở tệp của ứng dụng.

## 8. Thực hành với tệp ẩn, tên gây nhầm và liên kết hỏng

### 8.1. Chuẩn bị dữ liệu riêng

Trong Bash trên Ubuntu bằng tài khoản thường:

```bash
if thu_muc_lab=$(mktemp -d); then
    mkdir -- "$thu_muc_lab/data"
    mkdir -- "$thu_muc_lab/data/archive"
    printf 'alpha\nbeta\n' > "$thu_muc_lab/data/notes.txt"
    printf 'plain text\n' > "$thu_muc_lab/data/image.png"
    printf 'role=lab\n' > "$thu_muc_lab/data/.config"
    touch -- "$thu_muc_lab/data/empty.bin"
    ln -s -- notes.txt "$thu_muc_lab/data/notes-link"
    ln -s -- missing.txt "$thu_muc_lab/data/broken-link"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu các thao tác chuẩn bị không báo lỗi và biến chứa đúng thư mục tạm được tạo. Dữ liệu chỉ nằm dưới thư mục ấy. Hai liên kết chứa đường dẫn tương đối; đích được hiểu từ thư mục chứa liên kết, nên `notes-link` trỏ tới `notes.txt` cùng thư mục.

Tập dữ liệu có bảy mục trực tiếp trong `data`:

```text
.config
archive/
broken-link -> missing.txt
empty.bin
image.png
notes-link -> notes.txt
notes.txt
```

Danh sách trên là sơ đồ giải thích; dấu `/` và mũi tên không phải ký tự thuộc các tên tương ứng. Tệp `missing.txt` chưa được tạo. Các chuỗi nội dung được viết bằng ký tự ASCII để số byte trong bài có thể đối chiếu rõ ràng.

### 8.2. Đề bài A: liệt kê và kiểm tra chính thư mục

Chạy:

```bash
ls -1 -- "$thu_muc_lab/data"
ls -1A -- "$thu_muc_lab/data"
ls -ld -- "$thu_muc_lab/data"
```

Trả lời:

1. Vì sao lệnh đầu không hiện `.config`?
2. Lệnh thứ hai có bao nhiêu mục theo tập dữ liệu đã cho?
3. Lệnh thứ ba đang mô tả thư mục `data` hay các tệp bên trong?
4. Có thể lấy số kích thước của `data` làm tổng byte của toàn bộ dữ liệu trong đó không?

### 8.3. Đề bài B: kiểm tra nội dung có phù hợp với tên không

```bash
file -- "$thu_muc_lab/data/image.png" "$thu_muc_lab/data/empty.bin"
file --mime-type -- "$thu_muc_lab/data/image.png"
```

Giải thích vì sao tên `.png` không đủ để khẳng định đó là ảnh và tên `.bin` không đủ để khẳng định có dữ liệu nhị phân bên trong. Không cần mở hai tệp bằng ứng dụng đồ họa để trả lời.

### 8.4. Đề bài C: lấy số byte và metadata của liên kết

```bash
stat -c 'size=%s name=%n' -- "$thu_muc_lab/data/notes.txt"
stat -c 'type=%F size=%s inode=%i device=%d' -- "$thu_muc_lab/data/notes-link"
stat -L -c 'type=%F size=%s inode=%i device=%d' -- "$thu_muc_lab/data/notes-link"
stat -c 'type=%F size=%s inode=%i device=%d' -- "$thu_muc_lab/data/notes.txt"
```

Dự đoán kích thước của `notes.txt` từ nội dung đã tạo. Sau đó đối chiếu cặp inode/thiết bị của `notes-link` khi có và không có `-L`. Không cần số inode giống nhau giữa máy của bạn và máy người khác.

### 8.5. Đề bài D: phân biệt liên kết còn tồn tại với đích đã mất

```bash
stat -- "$thu_muc_lab/data/broken-link"
stat -L -- "$thu_muc_lab/data/broken-link"
ma_thoat=$?
printf 'Ma stat theo dich: %d\n' "$ma_thoat"

file -h -- "$thu_muc_lab/data/notes-link"
file -L -- "$thu_muc_lab/data/notes-link"
```

Lưu mã thoát ngay sau lệnh cần kiểm tra để một lệnh in thông báo không ghi đè nó. Giải thích vì sao lệnh đầu với `broken-link` có thể thành công trong khi lệnh theo đích lại thất bại.

### 8.6. Đề bài E: phân giải đích tồn tại và đích dự kiến

```bash
realpath -e -- "$thu_muc_lab/data/notes-link"
realpath -e -- "$thu_muc_lab/data/broken-link"
ma_thoat=$?
printf 'Ma realpath voi lien ket hong: %d\n' "$ma_thoat"

realpath -m -- "$thu_muc_lab/data/new/sub/report.txt"
```

So sánh đường dẫn được in ở lệnh đầu với đường dẫn `notes.txt` đã tạo. Lệnh cuối có tạo `new`, `sub` hoặc `report.txt` không?

## 9. Phần tự đối chiếu thực hành

**A:** Lệnh `ls -1` thông thường bỏ tên bắt đầu bằng dấu chấm, nên chỉ thấy sáu mục của tập dữ liệu. `ls -1A` đưa `.config` vào và cho bảy mục, không cộng `.` và `..`. `ls -ld` mô tả chính thư mục `data`; kích thước của thư mục không phải tổng byte mọi tệp trong cây.

**B:** `image.png` chứa chuỗi văn bản `plain text` và ký tự xuống hàng, nên kết quả phải thể hiện dạng văn bản tương ứng, không phải ảnh PNG chỉ dựa vào tên. MIME thường là `text/plain`. `empty.bin` có kích thước 0 và thường được nhận diện là tệp rỗng. Cách diễn đạt chính xác của thông báo có thể khác theo phiên bản và locale.

**C:** `notes.txt` có 11 byte: `alpha` là 5 byte, `beta` là 4 byte và có hai ký tự LF, mỗi ký tự 1 byte. Vì thế `%s` phải cho `11`. `notes-link` lưu chuỗi `notes.txt` dài 9 byte trên hệ thống Linux thông thường của bài; số đó không phải chiều dài nội dung đích. Khi thêm `-L`, cặp inode/thiết bị và kích thước phải khớp với khi kiểm tra trực tiếp `notes.txt`, nếu không có thay đổi dữ liệu xen giữa.

**D:** Bản thân `broken-link` đã được tạo, nên metadata của nó tồn tại. Đích `missing.txt` chưa có, vì vậy `stat -L` báo lỗi và trả mã khác `0`. Với `notes-link`, `file -h` nhận diện liên kết; `file -L` theo tới tệp văn bản. Không dùng một thông báo của liên kết làm mô tả nội dung đích nếu chưa quyết định chế độ theo liên kết.

**E:** `realpath -e` của `notes-link` kết thúc ở đường dẫn tuyệt đối tới `data/notes.txt`. Với `broken-link`, yêu cầu mọi thành phần tồn tại không được đáp ứng, nên lệnh thất bại. `realpath -m` có thể in đường dẫn tuyệt đối dự kiến tới `new/sub/report.txt`; nó không tạo các thư mục hoặc tệp ấy.

Các quyền, tên tài khoản sở hữu, số inode, thời gian và đường dẫn ngẫu nhiên của `mktemp` phụ thuộc máy. Không cần thay chúng để ép đầu ra giống một ví dụ. Điểm cần đối chiếu là loại quan hệ giữa các kết quả và các con số được dữ liệu đầu vào quyết định.

### Dọn dữ liệu đã tạo

Khi biến vẫn trỏ đúng thư mục thực hành, xóa từng tên đã tạo rồi bỏ các thư mục rỗng:

```bash
rm -- "$thu_muc_lab/data/notes.txt" "$thu_muc_lab/data/image.png" "$thu_muc_lab/data/.config" "$thu_muc_lab/data/empty.bin" "$thu_muc_lab/data/notes-link" "$thu_muc_lab/data/broken-link"
rmdir -- "$thu_muc_lab/data/archive"
rmdir -- "$thu_muc_lab/data"
rmdir -- "$thu_muc_lab"
```

`rm` với tên symlink ở đây xóa chính liên kết, không theo nó để xóa tệp đích. Không có lệnh xóa đệ quy; nếu thư mục còn dữ liệu khác, `rmdir` từ chối loại bỏ nó. Kiểm tra dữ liệu còn lại thay vì mở rộng phạm vi xóa theo suy đoán.

## 10. Ghép các quan sát để chẩn đoán

Một tình huống thường gặp là ứng dụng báo không đọc được một tệp cấu hình. Quy trình quan sát có thể là:

1. Xác định đường dẫn ứng dụng thực sự dùng, đặc biệt nếu đó là đường dẫn tương đối.
2. Dùng `ls -ld` xem chính đối tượng và các thư mục liên quan khi cần.
3. Dùng `stat` để biết loại đối tượng, quyền và chủ sở hữu; quyết định có cần theo liên kết không.
4. Dùng `realpath -e` để kiểm tra đường dẫn sau phân giải.
5. Dùng `file -L` nếu cần kiểm tra loại dữ liệu mà một liên kết dẫn tới.
6. Đối chiếu kết quả với tài khoản chạy ứng dụng và thông báo lỗi cụ thể.

Chạy các lệnh thành công bằng tài khoản của bạn không chứng minh tài khoản dịch vụ cũng có cùng quyền. Ngược lại, một lỗi quyền không nên được xử lý bằng cách đổi ngay thành quyền rộng cho mọi người. Mỗi công cụ cung cấp một phần bằng chứng để xác định đúng đối tượng và đúng nguyên nhân.

Kết quả `ls` được tối ưu để người dùng quan sát, có thể chứa màu, dấu nháy, nhiều cột hoặc tên có ký tự đặc biệt. Khi viết script, không tách các cột của `ls -l` để lấy tên tệp hay metadata. Dùng trực tiếp các toán hạng, vòng lặp/mảng bảo toàn tên và định dạng hoặc giao diện phù hợp với dữ liệu cần thu.

Khi đã tách được tên, nội dung, metadata và đường dẫn sau phân giải, bạn có thể kiểm tra tệp trên Ubuntu bằng những câu hỏi cụ thể. Kết luận quản trị lúc đó dựa trên nhiều quan sát phù hợp, thay vì chỉ một phần mở rộng, một màu hiển thị hoặc một dòng thời gian.
