# Tệp, thư mục, đường dẫn và bộ mô tả tài nguyên

> **Chương:** Hệ điều hành  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Khi một chương trình gọi `open("logs/app.log", "a")`, điều gì thực sự xảy ra? Chuỗi `"logs/app.log"` chỉ là **tên đường dẫn**. Hệ điều hành phải xác định thư mục nào là `logs`, tìm đối tượng mang tên `app.log`, kiểm tra quyền và trạng thái của đối tượng, thiết lập một **lần mở** để chương trình có thể ghi, rồi trả về một **tay nắm tài nguyên**. Khi ứng dụng thực hiện `write`, nó tác động qua tay nắm này chứ không nhất thiết tìm lại đường dẫn từ đầu.

Từ ví dụ ngắn đó, ta gặp bốn ý tưởng cốt lõi:

1. **Tệp** (*file*) là một trừu tượng lưu/trao đổi dữ liệu có metadata; không chỉ là “một cái tên”.
2. **Thư mục** (*directory*) tổ chức các tên và quan hệ tới các đối tượng trong hệ thống tệp.
3. **Đường dẫn** (*path*) là một biểu thức dùng để **tra cứu tên** trong một không gian tên, có ngữ cảnh như thư mục làm việc, điểm gắn kết và liên kết ký hiệu.
4. **Bộ mô tả tài nguyên** (*file descriptor*, thường gọi tắt **FD**) là một định danh để tiến trình tham chiếu đến **tài nguyên đang mở**; trên POSIX, FD là số nguyên nhỏ và có thể tham chiếu tới tệp, pipe, socket hoặc thiết bị.

Sự khác nhau giữa **tên**, **đối tượng** và **lần mở** là chìa khóa để hiểu vì sao đổi tên tệp đang mở không nhất thiết làm thao tác đọc hiện tại thất bại; tại sao hai tiến trình có thể mở cùng một tệp nhưng có vị trí đọc riêng; và vì sao xóa một tên tệp chưa luôn có nghĩa dữ liệu lập tức biến mất khỏi mọi tiến trình.

Sau bài này, bạn có thể:

- Phân biệt tệp thường, thư mục, liên kết cứng, liên kết ký hiệu, thiết bị và các đối tượng I/O khác.
- Đọc và tự giải thích đường dẫn **tuyệt đối, tương đối**, các thành phần `.`, `..` và thư mục làm việc hiện tại.
- Phân biệt **đường dẫn văn bản**, **tên trong thư mục**, **đối tượng hệ thống tệp** và **file descriptor**.
- Giải thích `open`, `read`, `write`, `lseek`, `close`, `rename`, `unlink`, `stat`, `fsync` ở mức khái niệm POSIX.
- Hiểu sự khác nhau giữa **FD của tiến trình** và **open file description** được kernel quản lý, bao gồm chia sẻ offset sau `dup` hoặc `fork`.
- Biết cách xử lý **lỗi, quyền truy cập, race condition, symlink, path traversal, giới hạn tài nguyên và độ bền dữ liệu**.
- Liên hệ khái niệm với Python, hệ điều hành, cơ sở dữ liệu, xử lý log, tải dữ liệu mạng và thiết kế ứng dụng an toàn.

## 1. Tệp là một trừu tượng, không đồng nhất với tên hay vùng đĩa

Một tệp thường (*regular file*) có thể được nhìn dưới nhiều góc:

| Góc nhìn | Đối tượng quan tâm | Ví dụ |
|---|---|---|
| Người dùng | Tên và nội dung | `notes.txt` chứa ghi chú |
| Chương trình | Dãy byte và thao tác I/O | `read(fd, buffer, n)` |
| Hệ thống tệp | Metadata và vùng dữ liệu | Kích thước, quyền, chủ sở hữu, khối dữ liệu |
| Kernel | Đối tượng mở và trạng thái I/O | Chế độ mở, offset, tham chiếu |
| Thiết bị lưu trữ | Khối/sector và trạng thái ghi | Dữ liệu trên SSD/HDD |

Điểm xuất phát đúng là: **không nên đồng nhất một file với một đường dẫn cụ thể**. Một đối tượng dữ liệu có thể có nhiều tên, một tên có thể được thay đổi để trỏ tới đối tượng khác, và một tiến trình có thể tiếp tục dùng đối tượng qua handle đã mở ngay cả khi tên thay đổi.

### 1.1. Nội dung và metadata

Với tệp thường, nội dung thường được mô hình hóa như một **dãy byte**:

\[
F=b_0,b_1,\ldots,b_{n-1}.
\]

Kích thước logic là \(n\) byte. Bên cạnh đó, hệ thống tệp lưu hoặc quản lý **metadata** như:

- Loại đối tượng: tệp thường, thư mục, symlink, v.v.
- Kích thước logic và các thời điểm liên quan.
- Chủ sở hữu, nhóm, quyền hoặc ACL.
- Thông tin nhận diện đối tượng trong một hệ thống tệp.
- Vị trí hoặc cấu trúc ánh xạ tới dữ liệu lưu trữ.
- Thông tin mở rộng tùy hệ thống, như extended attributes.

Không phải mọi hệ thống tệp lưu **cùng tập metadata** hay có cùng độ chính xác thời gian. Ví dụ inode là cách diễn đạt quen thuộc trên nhiều hệ thống kiểu Unix, nhưng không phải mô hình vật lý phổ quát cho mọi hệ thống lưu trữ.

### 1.2. Vì sao nội dung là byte chứ không phải “văn bản”?

Giả sử chương trình Python ghi:

~~~python
text = "Xin chào"
raw = text.encode("utf-8")
assert isinstance(raw, bytes)
~~~

Đĩa lưu **byte**; việc giải nghĩa chúng thành chuỗi phụ thuộc **encoding**. Một `"á"` trong Unicode không nhất thiết chiếm một byte trong UTF-8. Tệp `.txt` không tự mang một cam kết chắc chắn rằng nội dung luôn hợp lệ theo encoding mà chương trình chọn.

Các tệp ảnh, database, chương trình thực thi và dữ liệu nén cũng là byte, nhưng được hiểu theo **định dạng nội dung** khác nhau. **Phần mở rộng tên tệp** như `.txt`, `.png` chỉ là một quy ước tên phổ biến, không tự quyết định kernel phải đọc và hiểu nội dung thế nào.

### 1.3. Tệp không nhất thiết tương ứng một vùng vật lý liền kề

Hệ thống tệp có thể phân mảnh dữ liệu, dùng extent, indirect blocks, copy-on-write, sparse file hoặc nén. Một tệp 1 GiB theo kích thước logic chưa chắc chiếm đúng 1 GiB khối vật lý, và cũng không thể suy ra nó nằm liên tục trên đĩa.

Vì vậy, **mô hình byte logic** hữu ích cho lập trình, còn ánh xạ dữ liệu xuống thiết bị là trách nhiệm của hệ thống tệp và tầng lưu trữ.

## 2. Thư mục: không gian tên có cấu trúc

Một **thư mục** tổ chức **tên của các mục bên trong** và mối liên hệ tới những đối tượng tương ứng. Trong mô hình hệ thống tệp kiểu Unix, có thể hình dung thư mục như tập các mục `tên → đối tượng`; phần biểu diễn thực tế được tối ưu riêng bởi mỗi hệ thống tệp.

Ví dụ:

~~~text
/
├── home
│   └── learner
│       ├── notes.txt
│       ├── projects
│       │   ├── app.py
│       │   └── data.csv
│       └── logs
│           └── app.log
├── etc
│   └── app.conf
└── tmp
~~~

Các thư mục `home`, `learner`, `projects`, `logs` tạo **cấu trúc phân cấp**. Một đường dẫn như `/home/learner/projects/app.py` dẫn từ gốc qua từng tên thành phần tới một tệp thường.

### 2.1. Thư mục cũng là một đối tượng của hệ thống tệp

Thư mục không chỉ là “một đoạn chuỗi đứng trước tên file”. Nó có metadata riêng, quyền truy cập riêng và có thể bị tạo, đổi tên hoặc xóa theo các quy tắc đặc biệt. Trong POSIX, `mkdir` tạo thư mục; `rmdir` xóa **thư mục rỗng**. Gọi `unlink` lên một thư mục thường không thay thế `rmdir` theo những quy tắc API phổ biến.

### 2.2. Một tên không bằng một đối tượng

Trong thư mục `/home/learner`, tên `notes.txt` có thể:

- Được đổi thành `archive.txt`.
- Được xóa khỏi thư mục.
- Được thay bằng một mục khác mang cùng tên.
- Có thêm một **hard link** mang tên khác (nếu hệ thống tệp cho phép).

Đối tượng có thể tồn tại độc lập với từng **tên riêng lẻ** trong một khoảng thời gian. Điều này quan trọng với xử lý log, ghi tệp tạm và đồng thời.

### 2.3. Thư mục không nhất thiết nằm trên cùng thiết bị

Một cây tên thống nhất có thể bao gồm nhiều **filesystem được mount** dưới các vị trí khác nhau. Ví dụ `/mnt/archive` có thể là điểm gắn một hệ thống tệp khác. Cấu trúc tên có vẻ liền mạch không bảo đảm mọi đối tượng thuộc cùng hệ thống tệp vật lý.

## 3. Đường dẫn: một phép tra cứu theo tên

**Đường dẫn** (*pathname*) mô tả cách tìm đối tượng bằng các thành phần tên và dấu phân cách. Nó **không phải địa chỉ bộ nhớ RAM** và cũng không phải số inode được mã hóa thẳng vào chuỗi.

### 3.1. Đường dẫn tuyệt đối

Trên POSIX, một đường dẫn bắt đầu bằng `/` thường được hiểu là **tuyệt đối** đối với root của không gian tên hiện hành của tiến trình:

~~~text
/home/learner/projects/app.py
~~~

Các thành phần được tra lần lượt từ gốc hiện hành. Root này có thể bị ảnh hưởng bởi **mount namespace**, `chroot` hoặc cơ chế cô lập khác; không nhất thiết mọi tiến trình trên cùng máy đều nhìn thấy một cây thư mục giống hệt nhau.

### 3.2. Đường dẫn tương đối

Đường dẫn không bắt đầu từ root được diễn giải tương đối với một **thư mục cơ sở**, thường là **current working directory (CWD)**:

~~~text
projects/app.py
./projects/app.py
logs/app.log
~~~

Nếu CWD đang là `/home/learner`, đường dẫn `projects/app.py` hướng tới `/home/learner/projects/app.py`.

Nếu CWD chuyển thành `/tmp`, **cùng chuỗi** `projects/app.py` sẽ tìm dưới `/tmp`. Vì vậy một tên tương đối **chưa chỉ định đối tượng đầy đủ nếu thiếu ngữ cảnh thư mục cơ sở**.

### 3.3. `.` và `..`

Trong hệ thống kiểu POSIX:

- `.`: thư mục hiện tại trong quá trình giải đường dẫn.
- `..`: đi lên thư mục cha theo ngữ nghĩa tra cứu đường dẫn.

Ví dụ khi CWD là `/home/learner/projects`:

~~~text
./app.py          → /home/learner/projects/app.py
../notes.txt      → /home/learner/notes.txt
../logs/app.log   → /home/learner/logs/app.log
~~~

Nhưng **đơn giản hóa chuỗi** bằng cách loại `..` trước khi truy cập tệp không phải lúc nào tương đương **giải đường dẫn thật**, vì đường dẫn có thể chứa **symlink, mount point hoặc chính sách namespace**. Đây là chỗ dễ tạo lỗi bảo mật.

### 3.4. Dấu `/` và `\` không giống nhau trên mọi hệ điều hành

Trên POSIX, dấu `/` là dấu phân tách các thành phần đường dẫn; dấu gạch ngược `\` thường không phải dấu phân tách của kernel. Trên Windows, có các kiểu đường dẫn **drive letter, UNC, rooted path và đường dẫn tương đối với ổ đĩa**, với những quy tắc riêng.

Ví dụ Windows:

~~~text
C:\Users\Learner\notes.txt
C:notes.txt
\\server\share\data.csv
~~~

`C:\Users\Learner\notes.txt` là kiểu đường dẫn tuyệt đối trên ổ C phổ biến. **`C:notes.txt` không đồng nghĩa `C:\notes.txt`**: dạng đầu có thể được diễn giải **tương đối với thư mục hiện hành của ổ C** theo quy tắc Win32. Đường dẫn UNC bắt đầu bằng hai dấu gạch ngược thường biểu diễn tài nguyên chia sẻ mạng.

**Không nên trộn cú pháp POSIX và Windows để suy ra một quy tắc duy nhất**. Khi lập trình đa nền tảng, hãy dùng API đường dẫn của ngôn ngữ và hiểu đúng ngữ nghĩa của nền tảng đích.

### 3.5. Chữ hoa, Unicode và tên có dấu cách

Hệ thống tệp khác nhau ở cách **so sánh tên**, case sensitivity, Unicode normalization và các tên được dành riêng. Ví dụ `Report.txt` và `report.txt` có thể là hai tên khác nhau trên một filesystem này, nhưng được so sánh như cùng tên trên filesystem khác theo cấu hình.

Không nên dựa vào việc “máy tôi chạy được” để khẳng định quy tắc tên portable. Một ứng dụng nhiều nền tảng cần kiểm thử ký tự Unicode, dấu cách, dấu chấm cuối, tên đặc biệt, độ dài đường dẫn và **trùng tên theo quy tắc so sánh** của filesystem đích.

## 4. Quá trình phân giải đường dẫn (*pathname resolution*)

Khi ứng dụng gọi:

~~~c
open("/home/learner/projects/app.py", O_RDONLY);
~~~

kernel phải tra lần lượt **mỗi thành phần**. Mô hình khái niệm:

~~~text
root "/"
   |
   +-- tìm "home"     → thư mục home
           |
           +-- tìm "learner"  → thư mục learner
                   |
                   +-- tìm "projects" → thư mục projects
                           |
                           +-- tìm "app.py" → đối tượng đích
~~~

Mỗi bước có thể cần kiểm tra **quyền tra cứu thư mục**, tìm metadata/cấu trúc chỉ mục, xử lý mount hoặc symlink và xác định đối tượng. **Việc đi qua đường dẫn** không nhất thiết nghĩa là đọc nội dung của các thư mục như một file text.

### 4.1. Phần đầu và thành phần cuối

Đối với đường dẫn `/home/learner/projects/app.py`:

- Thư mục cha là `/home/learner/projects`.
- Tên cuối là `app.py`.

Nhiều thao tác khác nhau xử lý **thành phần cuối** khác nhau: `open` thông thường theo symlink khi phù hợp, `lstat` lấy metadata **của chính symlink** thay vì đích, `unlink` xóa **mục tên** cuối, không tự đi xóa đối tượng symlink đang trỏ tới.

### 4.2. Quyền thực thi trên thư mục có nghĩa gì?

Trên POSIX, bit **execute/search** của một thư mục cho phép **đi qua và tra tên** trong thư mục đó theo quy tắc quyền; bit **read** cho phép liệt kê tên trong thư mục trong các điều kiện liên quan.

Vì thế, có thể xảy ra tình huống **biết chính xác tên tệp và đủ quyền traverse** nên truy cập được tệp, dù không được phép **liệt kê toàn bộ tên trong thư mục**. Ngược lại, quyền đọc tệp không đủ nếu một thành phần thư mục cha không cho phép tra cứu.

### 4.3. Thành phần tên không tồn tại

Nếu `projects` tồn tại nhưng `missing.txt` không có, `open` chỉ để đọc thường thất bại với lỗi **ENOENT** trong POSIX. Nếu mở để tạo bằng `O_CREAT` và các điều kiện hợp lệ, kernel có thể tạo tên đích trong thư mục cha.

Phải phân biệt **“tệp không tồn tại”** với **“đường dẫn không thể truy cập”**: một ứng dụng có thể nhận lỗi quyền **EACCES**, một thành phần trung gian không phải thư mục **ENOTDIR**, liên kết vòng **ELOOP**, hay lỗi khác.

### 4.4. Một đường dẫn không nhất thiết là chuỗi định danh bền vững

Ngay sau khi một tiến trình tra `/data/report.txt`, tiến trình khác có thể **rename/unlink/tạo lại** mục tên đó. Lần tra tiếp theo **cùng chuỗi** có thể dẫn tới một đối tượng khác. Muốn giữ đúng đối tượng đã mở, thao tác thông qua **descriptor/handle đang sở hữu** thường rõ hơn việc liên tục tra lại cùng chuỗi tên.

## 5. Liên kết cứng, inode và đồng nhất đối tượng

Trên nhiều filesystem kiểu Unix, một **inode** lưu metadata và thông tin để truy cập dữ liệu của đối tượng; mục thư mục ánh xạ **tên → số inode** trong phạm vi filesystem tương ứng.

Ví dụ:

~~~text
Directory /data:
    report.txt ───────┐
                      v
                 [inode #1201] → dữ liệu
                      ^
    latest.txt ───────┘
~~~

Hai tên có thể trỏ tới **cùng một đối tượng** bằng một **hard link**. Dù tên khác nhau, thay đổi nội dung qua một hard link có thể thấy qua hard link còn lại vì chúng cùng tham chiếu **một tệp dữ liệu**.

### 5.1. Ví dụ POSIX minh họa

~~~text
Tạo report.txt
Tạo hard link latest.txt → cùng inode
Ghi thêm dữ liệu vào latest.txt
Đọc report.txt → thấy dữ liệu mới
~~~

Lệnh shell thường dùng trong môi trường Unix:

~~~sh
printf 'hello\n' > report.txt
ln report.txt latest.txt
printf 'world\n' >> latest.txt
cat report.txt
~~~

Kết quả kỳ vọng về mặt nội dung:

~~~text
hello
world
~~~

Đây là **ví dụ để hiểu**; bài học không chạy shell. Không nên tạo hard link tùy ý trên tệp sản xuất vì nó có thể tạo **nhiều tên cùng thay một dữ liệu**, gây bất ngờ khi bảo trì.

### 5.2. Số liên kết và xóa tên

Trên filesystem hỗ trợ hard link và link count, metadata có thể lưu số mục tên đang tham chiếu tới inode. Khi gọi `unlink("report.txt")`, hệ thống **xóa một mục tên** và giảm số liên kết; dữ liệu vẫn có thể truy cập qua `latest.txt`.

Khi link count về 0, dữ liệu của inode chưa nhất thiết được giải phóng **ngay lập tức** nếu vẫn còn một **open file description/FD** đang tham chiếu tới nó; kernel có thể trì hoãn thu hồi đến khi không còn người dùng hợp lệ. Chi tiết được hiện thực tùy hệ thống.

### 5.3. Giới hạn của hard link

Trong các filesystem kiểu POSIX, hard link thông thường:

- Không được tạo từ một filesystem sang một filesystem khác.
- Không cho người dùng bình thường tạo hard link tùy ý tới **thư mục**, nhằm tránh phá cấu trúc cây và chu trình khó kiểm soát.
- Được quản lý theo quyền và các chính sách bảo vệ hard link hiện hành của kernel.

Không nên cho rằng số inode **duy nhất trên toàn hệ thống**. Một cách nhận diện đối tượng thường phải xem cả **device/filesystem ID** và **inode ID** tại thời điểm quan sát; ngay cả cặp ấy cũng có thể được **tái sử dụng sau khi đối tượng bị xóa**.

## 6. Liên kết ký hiệu (*symbolic link*): một mục tên trỏ bằng đường dẫn

**Symlink** là một đối tượng lưu một **chuỗi đích đường dẫn**, được hệ thống phân giải theo quy tắc khi sử dụng. Nó khác hard link:

~~~text
/data/current.log  --symlink--> /var/log/app-2026.log
                                    |
                                    v
                                 [tệp đích]
~~~

Thay vì hai tên trực tiếp cùng tham chiếu một inode của tệp thường, symlink có **đối tượng riêng** chứa tên đường dẫn đích. Đích có thể:

- Là đường dẫn tuyệt đối hoặc tương đối.
- Không tồn tại tại thời điểm tạo symlink (symlink “dangling”).
- Trỏ qua filesystem/mount point khác.
- Trỏ tới một symlink khác.

### 6.1. Đường dẫn tương đối bên trong symlink

Giả sử:

~~~text
/srv/app/
├── releases/
│   └── v2/
│       └── config.json
└── current -> releases/v2
~~~

Khi phân giải `/srv/app/current/config.json`, nội dung symlink `releases/v2` thường được hiểu **tương đối với thư mục chứa symlink** (`/srv/app`) trong quy tắc POSIX, không phải tương đối với CWD của tiến trình. Vì vậy nó hướng tới `/srv/app/releases/v2/config.json`.

### 6.2. `stat` và `lstat`

Trên POSIX:

- `stat(path)` thường **theo symlink thành phần cuối** để lấy thông tin **đích**.
- `lstat(path)` lấy thông tin **của chính symlink ở thành phần cuối**.

Do đó, nếu muốn biết một tên là symlink hay không, kiểm tra `stat` rồi kết luận “đây không phải symlink” có thể sai, vì `stat` có thể trả thông tin của tệp đích.

### 6.3. Đổi đích và race condition

Nếu một ứng dụng kiểm tra symlink rồi **mở lại bằng đường dẫn**, tiến trình khác có thể đổi mục tên hoặc symlink ở giữa hai bước. Bước kiểm tra và bước sử dụng có thể nói về **hai đối tượng khác nhau**.

Đó là một dạng lỗi **time-of-check to time-of-use (TOCTOU)**, sẽ được phân tích cùng các cách dùng descriptor-relative API an toàn hơn.

### 6.4. Đường dẫn symlink và `..`

Một quy tắc “xóa thành phần `folder/..` khỏi chuỗi trước khi mở” có thể cho kết quả khác quá trình phân giải thật nếu `folder` là symlink dẫn tới vị trí khác. Vì thế **chuẩn hóa từ vựng** (*lexical normalization*) và **tra cứu thực tế qua filesystem** là hai thao tác cần phân biệt.

## 7. Mount point, namespace và hệ thống tệp ảo

Hệ điều hành thường cung cấp một giao diện truy cập nhiều loại tài nguyên thông qua một cây tên. Một hệ thống tệp có thể được **gắn** (*mount*) tại một thư mục.

~~~text
/
├── home
├── proc        ← có thể là filesystem ảo
├── tmp
└── mnt
    └── backup  ← có thể là filesystem khác được mount tại đây
~~~

Trong Linux, ví dụ các filesystem ảo:

- **procfs** như `/proc`: cung cấp thông tin về tiến trình và kernel qua các tên/tệp ảo.
- **sysfs** như `/sys`: cung cấp mô hình thiết bị và thuộc tính kernel.
- **tmpfs**: lưu dữ liệu theo cơ chế dựa nhiều vào bộ nhớ và swap, không tương đương một tệp thường trên SSD.

Đọc một tệp trong procfs không nhất thiết giống đọc byte đã được lưu bền vững trên đĩa; nội dung có thể **được kernel tạo theo trạng thái hiện tại**.

### 7.1. Virtual File System (VFS)

**VFS** là tầng trừu tượng cho phép ứng dụng gọi những thao tác như `open/read/write/stat` mà không nhất thiết biết dữ liệu được lưu bằng ext4, XFS, tmpfs, NFS hay một loại filesystem khác.

~~~text
Ứng dụng
   |
   v
open/read/write/stat
   |
   v
VFS của hệ điều hành
   |
   +── filesystem trên đĩa
   +── filesystem mạng
   +── filesystem ảo
   +── các driver hoặc tầng tích hợp khác
~~~

**Tính thống nhất API không bảo đảm mọi đối tượng có hành vi y hệt.** Đọc dữ liệu từ mạng có thể bị trễ hoặc lỗi kết nối; filesystem ảo có thể tạo nội dung theo yêu cầu; một filesystem có thể có những ràng buộc atomicity và durability riêng.

### 7.2. Mount namespace và container

Trên Linux, **mount namespace** có thể khiến các tiến trình nhìn thấy **những cây mount khác nhau**. Một container có thể thấy `/app/config.json` như đường dẫn tuyệt đối, nhưng vị trí và nguồn dữ liệu của nó khác với cách máy chủ nhìn cùng chuỗi đường dẫn.

Đường dẫn tuyệt đối vì thế **tuyệt đối trong một không gian tên cụ thể**, không phải mã định danh không đổi trên toàn hệ thống và mọi tiến trình.

### 7.3. Rename không phải lúc nào đi qua mount được

Trên POSIX, `rename` trong cùng filesystem thường được thiết kế như thao tác thay đổi tên có tính nguyên tử theo ranh giới ngữ nghĩa filesystem. Nhưng nếu nguồn và đích thuộc **hai filesystem khác nhau**, yêu cầu đổi tên trực tiếp thường thất bại với lỗi **EXDEV**; ứng dụng có thể phải sao chép rồi xóa, không còn là một thao tác đổi tên nguyên tử.

Đây là một ví dụ vì sao việc một cây tên **trông liền mạch** không có nghĩa những thao tác trên toàn cây đều có cùng bảo đảm.

## 8. Bộ mô tả tệp (*file descriptor*): tay nắm tài nguyên của tiến trình

Trong giao diện POSIX, `open` thành công thường trả về một **số nguyên không âm** gọi là **file descriptor**, viết tắt `fd`. FD dùng để tham chiếu tới một **mục trong bảng descriptor của tiến trình**.

Ví dụ minh họa:

~~~c
int fd = open("notes.txt", O_RDONLY);
if (fd < 0) {
    /* Xử lý lỗi và errno. */
}
~~~

Giá trị FD có thể là 3, 4, 5... nhưng **không được giả định** tên tệp luôn ánh xạ tới cùng một số FD. Số nguyên đó có nghĩa trong **ngữ cảnh bảng descriptor của tiến trình hiện tại** và trong **khoảng đời descriptor đang còn mở**.

### 8.1. FD khác đường dẫn và inode

| Khái niệm | Là gì? | Có thể thay đổi ra sao? |
|---|---|---|
| **Đường dẫn** | Chuỗi dùng để tra cứu đối tượng theo tên | Cùng chuỗi có thể dẫn tới tệp khác sau rename/unlink |
| **Mục thư mục** | Quan hệ tên → đối tượng ở một thư mục | Có thể thêm, xóa, đổi tên |
| **Đối tượng tệp** | Nội dung/metadata của tệp trong hệ thống tệp | Có thể được mở qua nhiều tên |
| **Open file description** | Trạng thái **một lần mở** do kernel duy trì | Chứa offset, file status flags và thông tin tới đối tượng |
| **File descriptor** | Chỉ số trong **bảng FD của tiến trình** | Có thể `dup`, `close`, bị tái sử dụng |

Sơ đồ theo cách diễn giải của POSIX/Linux:

~~~text
Tiến trình A
  FD table
    fd=3 ────────┐
                 v
          [open file description #1]
          - file offset: 12
          - access/status flags
                 |
                 v
              [file object] ← tên /data/notes.txt
                 ^
                 |
          [open file description #2]
          - file offset: 0
          - access/status flags
                 ^
                 |
    fd=4 ────────┘

Tên đường dẫn không phải một phần bắt buộc của
hoạt động read/write sau khi FD đã được tạo.
~~~

Hai open file description cùng trỏ tới một **tệp**, nhưng có thể giữ **vị trí đọc/ghi khác nhau**. Đó là điều mà sơ đồ “FD là địa chỉ tệp” thường diễn giải thiếu.

### 8.2. Bảng FD là theo tiến trình

Giá trị `fd=3` trong tiến trình A và `fd=3` trong tiến trình B có thể chỉ tới **hai tài nguyên hoàn toàn khác nhau**. Số FD không phải mã định danh toàn cục của tài nguyên.

Khi một tiến trình đóng descriptor, kernel có thể tái sử dụng **cùng số FD** cho một lần mở khác. Một số FD từng đại diện tệp nhật ký có thể sau đó đại diện socket mạng; dùng lại số FD cũ sau `close` là lỗi quản lý vòng đời.

### 8.3. Trên Windows dùng “handle”

API Windows thường nói đến **handle** cho đối tượng hệ điều hành, ví dụ handle của tệp hoặc tiến trình. Handle và FD POSIX **không đồng nhất về kiểu, quy tắc và sở hữu** dù đều phục vụ ý tưởng “tham chiếu tài nguyên đang mở”.

Trong các runtime đa nền tảng, ví dụ Python hoặc thư viện C, có thể có **lớp bọc** cung cấp giao diện tệp đồng nhất; bên dưới nó có thể dùng FD POSIX hoặc handle Windows. Khi cần thao tác ở mức thấp, phải xét nền tảng đích.

## 9. `open`: từ đường dẫn tới một lần mở

Trong POSIX, `open(path, flags, mode)` thực hiện những công việc khái niệm:

1. **Phân giải đường dẫn** theo namespace của tiến trình.
2. Kiểm tra các quyền và điều kiện liên quan.
3. Mở đối tượng hiện có hoặc tạo tệp khi flag cho phép.
4. Thiết lập **open file description** với offset và status flags.
5. Cấp một **file descriptor** trong bảng FD của tiến trình.
6. Trả FD thành công hoặc báo lỗi nếu một bước thất bại.

### 9.1. Các chế độ mở POSIX thông dụng

| Flag | Ý nghĩa chính | Chú ý |
|---|---|---|
| `O_RDONLY` | Mở để đọc | Không cấp quyền ghi qua FD đó |
| `O_WRONLY` | Mở để ghi | Không cấp quyền đọc qua FD đó |
| `O_RDWR` | Mở để đọc/ghi | Vẫn chịu kiểm tra quyền và các điều kiện khác |
| `O_CREAT` | Tạo tệp nếu chưa tồn tại | Thường truyền thêm `mode`; còn chịu `umask`/ACL |
| `O_EXCL` cùng `O_CREAT` | Yêu cầu việc tạo thất bại nếu tên đích đã tồn tại | Hữu ích để tạo tên mới chống ghi đè theo hợp đồng |
| `O_TRUNC` | Có thể làm tệp thường bị cắt về kích thước 0 khi mở để ghi | Dễ gây mất dữ liệu nếu dùng nhầm |
| `O_APPEND` | Khi ghi, định vị tại cuối tệp theo ngữ nghĩa append | Không tự biến nhiều lời gọi write thành một bản ghi giao dịch |
| `O_CLOEXEC` | Đặt close-on-exec tại thời điểm mở (ở nền tảng hỗ trợ) | Giảm nguy cơ làm lộ FD qua chương trình con |

Chỉ định `O_WRONLY | O_CREAT | O_TRUNC` phù hợp với **mở để tạo hoặc ghi đè từ đầu**, không phù hợp với yêu cầu **giữ dữ liệu cũ và thêm dòng**.

### 9.2. Mã Python dùng API cấp thấp

~~~python
import os

fd = os.open(
    "example.txt",
    os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
    0o600,
)
try:
    raw = "Xin chào\n".encode("utf-8")
    view = memoryview(raw)
    while view:
        n = os.write(fd, view)
        if n <= 0:
            raise OSError("write made no progress")
        view = view[n:]
finally:
    os.close(fd)
~~~

Ví dụ này **tạo hoặc ghi đè** `example.txt` tại **CWD**. Đừng chạy trên một tên tệp đang chứa dữ liệu quan trọng; `O_TRUNC` có thể xóa nội dung hiện có trước khi ghi dòng mới.

Vòng `while` xử lý **partial write**: một lời gọi `write` không bắt buộc ghi toàn bộ bộ đệm trong mọi trường hợp. Một lỗi hệ điều hành như hết dung lượng có thể khiến `os.write` ném ngoại lệ. `finally` đóng descriptor theo đường bình thường của ví dụ, nhưng **đóng thành công không tự bảo đảm dữ liệu đã bền vững trên thiết bị**.

### 9.3. Tạo an toàn khi tên chưa tồn tại

Nếu yêu cầu là **chỉ tạo khi chưa có**, có thể dùng:

~~~python
import os

flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
try:
    fd = os.open("new-record.txt", flags, 0o600)
except FileExistsError:
    print("Tên đã tồn tại; không ghi đè.")
else:
    try:
        os.write(fd, b"first version\n")
    finally:
        os.close(fd)
~~~

Trên filesystem thông thường có hỗ trợ đúng ngữ nghĩa POSIX, việc kết hợp `O_CREAT | O_EXCL` giúp **kiểm tra tên tồn tại và tạo tệp trong cùng thao tác mở** thay vì tách “kiểm tra trước” và “tạo sau”. Điều này quan trọng đối với race condition. Khi chạy trên filesystem mạng hoặc môi trường có ngữ nghĩa đặc biệt, cần xác minh bảo đảm thực tế của nền tảng.

### 9.4. Kiểu `mode` khi tạo

Trong lời gọi `os.open(..., 0o600)`, `0o600` là một **mode quyền kiểu POSIX**: chủ sở hữu được đọc/ghi, nhóm và người khác không được cấp quyền qua các bit ấy.

**Không khẳng định** quyền thực tế luôn đúng chính xác `0600`: `umask`, ACL, quyền thư mục cha, filesystem hoặc chính sách khác có thể ảnh hưởng. Quan trọng hơn, đối với một file **đã tồn tại**, `mode` dùng cho `O_CREAT` không tự thay quyền hiện tại của nó.

## 10. `read`, `write` và **file offset**

Một **open file description** của tệp thường thường có **vị trí hiện tại** (*file offset*): nơi lần đọc/ghi tuần tự tiếp theo bắt đầu. Offset thường đo bằng **byte**, không phải số dòng, ký tự Unicode hay số bản ghi.

Giả sử nội dung tệp là:

~~~text
abcdef
~~~

Nếu offset ban đầu là 0:

| Lời gọi | Kết quả đọc | Offset sau |
|---|---|---:|
| `read(fd,2)` | `ab` | 2 |
| `read(fd,3)` | `cde` | 5 |
| `read(fd,2)` | `f` | 6 |
| `read(fd,2)` | Trả 0 byte tại EOF | 6 |

Đây là minh họa đối với **tệp thường không thay đổi nội dung trong quá trình đọc**. Trên pipe/socket/thiết bị, hành vi offset và EOF khác nhau.

### 10.1. EOF không phải một byte có giá trị đặc biệt trong file

Trong POSIX, `read(fd,buf,n)` trả **số byte thực đọc**. Trả 0 với yêu cầu đọc có kích thước dương từ **tệp thường đang ở cuối** thường biểu diễn **EOF**. Không có một “ký tự EOF” bắt buộc nằm ở cuối mọi tệp.

### 10.2. Đọc ngắn (*short read*)

Gọi `read(..., 4096)` có thể trả **ít hơn 4096 byte** mà không phải lỗi, đặc biệt khi nguồn là pipe, socket hoặc thiết bị. Trong một số tình huống trên tệp thường, đọc cũng có thể ngắn hơn yêu cầu, chẳng hạn sắp tới EOF.

Muốn đọc **đúng N byte** cho giao thức, ứng dụng phải lặp và xử lý EOF/lỗi theo hợp đồng, không tự giả định một lần `read` luôn đủ.

### 10.3. Ghi ngắn (*partial write*)

`write(fd,buf,n)` có thể ghi ít hơn n byte. Điều này quan trọng với socket, pipe, tệp đầy hoặc trường hợp gián đoạn. Ứng dụng cần theo dõi số byte đã ghi và tiếp tục phần còn lại, trừ khi yêu cầu nghiệp vụ cho phép ghi một phần.

**Cẩn trọng:** một lời gọi `write` thất bại sau khi có tác dụng một phần là vấn đề khác với yêu cầu “không được ghi bất kỳ byte nào nếu không đủ toàn bộ”. Thông thường **write không phải giao dịch nguyên tử của cả tài liệu**.

### 10.4. Mẫu đọc tới EOF bằng Python

~~~python
import os

def read_all_bytes(path: str) -> bytes:
    fd = os.open(path, os.O_RDONLY)
    try:
        chunks = []
        while True:
            part = os.read(fd, 64 * 1024)
            if not part:
                break
            chunks.append(part)
        return b"".join(chunks)
    finally:
        os.close(fd)
~~~

Mẫu này đọc cho đến khi **tệp trả EOF**, xử lý trường hợp mỗi lần nhận ít hơn kích thước yêu cầu. Nó vẫn có giới hạn: nối mọi dữ liệu vào RAM có thể khiến **hết bộ nhớ với tệp rất lớn**; khi đó nên xử lý **streaming** hoặc giới hạn kích thước.

### 10.5. `lseek`: thay đổi vị trí

Với một tệp thường hỗ trợ seek:

~~~c
lseek(fd, 0, SEEK_SET);  /* về đầu */
lseek(fd, 5, SEEK_CUR);  /* tiến từ offset hiện tại */
lseek(fd, 0, SEEK_END);  /* tới vị trí cuối */
~~~

`SEEK_SET`, `SEEK_CUR`, `SEEK_END` chọn **mốc tính offset**. Đối với pipe hoặc socket, `lseek` thường không dùng được và có thể lỗi **ESPIPE** vì chúng không có vị trí seek như tệp thường.

### 10.6. `pread` và `pwrite`

Các API như `pread(fd,buf,n,offset)` hoặc `pwrite(...,offset)` trên nền tảng phù hợp cho phép thao tác **ở offset chỉ định** mà không dùng/cập nhật offset tuần tự của open file description theo ngữ nghĩa cơ bản.

Điều này hữu ích khi nhiều luồng đọc các vùng khác nhau của một tệp chung. Tuy nhiên, việc ghi đồng thời lên **cùng byte**, kết hợp với `O_APPEND`, hoặc giả định về atomicity/durability vẫn phải xem đúng ngữ nghĩa của nền tảng.

## 11. Hai lần `open`, `dup` và **offset chia sẻ**

Một trong những khác biệt quan trọng nhất:

> **Mở cùng một đường dẫn hai lần** thường tạo **hai open file description khác nhau**; **nhân bản một FD bằng `dup`** tạo **hai FD cùng tham chiếu một open file description**.

### 11.1. Hai lần `open` độc lập

~~~text
open("data.bin") → fd=3 → OFD A (offset 0) ──┐
                                             ├──> cùng file object
open("data.bin") → fd=4 → OFD B (offset 0) ──┘
~~~

Nếu đọc 2 byte bằng fd 3, offset của **OFD A** tiến lên 2; offset của **OFD B** không bị thay đổi chỉ vì lần đọc này.

### 11.2. Một lần `open`, rồi `dup`

~~~text
open("data.bin") → fd=3 ──┐
                         ├──> OFD A (offset chung) → file object
dup(3)          → fd=4 ──┘
~~~

Nếu đọc bằng fd 3 và sau đó đọc bằng fd 4, hai lần đọc **tiếp nối trên cùng offset**.

### 11.3. Ví dụ Python về offset dùng chung

Giả sử `sample.bin` chứa chính xác các byte `abcdef` và không tiến trình nào sửa trong lúc chạy:

~~~python
import os

fd1 = os.open("sample.bin", os.O_RDONLY)
fd2 = os.dup(fd1)
try:
    a = os.read(fd1, 2)
    b = os.read(fd2, 2)
    assert a == b"ab"
    assert b == b"cd"
finally:
    os.close(fd2)
    os.close(fd1)
~~~

Đây là **kỳ vọng của ví dụ POSIX**, không phải báo cáo đã chạy test. Cần tạo tệp mẫu một cách chủ động nếu muốn thử.

### 11.4. Bảng so sánh

| Tình huống | Cùng đối tượng tệp? | Cùng open file description? | Offset có dùng chung? |
|---|---|---|---|
| `open(path)` hai lần, cùng đối tượng đích | Có, trong điều kiện tên không đổi | Không | Không |
| `dup(fd)` | Có | Có | Có |
| `fork()` kế thừa FD từ cha | Có | Có, với các FD được kế thừa | Có |
| Hai tiến trình mở độc lập cùng tên | Có nếu tên dẫn tới cùng đối tượng | Không theo mặc định | Không |
| Hard link khác tên, mỗi tên mở riêng | Có | Không | Không |

**Lưu ý:** chia sẻ offset **không phải chia sẻ con trỏ tệp Python riêng** một cách tùy tiện; Python có thể có **buffering của mỗi object**. Nếu kết hợp hai `file object` với `dup` hoặc xen kẽ thao tác cấp cao/cấp thấp, kết quả còn chịu ảnh hưởng của buffer người dùng.

### 11.5. File status flags và FD flags

Trong POSIX, những **file status flags** như `O_APPEND` thường gắn với **open file description** và có thể chia sẻ qua descriptor được nhân bản. Những **descriptor flags** như `FD_CLOEXEC` lại thuộc về **mục FD cụ thể**, không tự coi là một phần của offset chung.

Vì vậy, “hai FD trỏ cùng OFD” không có nghĩa **mọi thuộc tính của hai mục FD đều giống nhau**.

## 12. `fork`, `exec` và tính kế thừa descriptor

Trong mô hình POSIX:

- `fork()` tạo tiến trình con với bảng FD ban đầu được **sao chép về mặt ánh xạ**, các FD tương ứng thường tham chiếu tới **cùng open file description** của tiến trình cha.
- `exec` thay thế hình ảnh chương trình của tiến trình, và những FD **không bị đặt close-on-exec** có thể vẫn được mở trong chương trình mới.

### 12.1. Vì sao `fork` gây chia sẻ offset?

~~~text
Trước fork:
Parent fd3 → OFD #7, offset 10

Sau fork:
Parent fd3 ─┐
            ├→ OFD #7, offset 10
Child  fd3 ─┘
~~~

Nếu cha đọc thêm 5 byte qua FD ấy, offset chung có thể tiến lên 15; khi con đọc tiếp qua FD kế thừa, nó không bắt đầu lại từ offset 10. Tùy lập lịch hai tiến trình, **thứ tự các thao tác** có thể khác nhau.

### 12.2. Close-on-exec

Một chương trình mở file bí mật rồi khởi chạy chương trình con có thể **vô tình để chương trình con kế thừa quyền truy cập** nếu descriptor không được đóng hoặc đặt close-on-exec theo đúng cơ chế.

Các cách giảm nguy cơ trong POSIX/Linux:

- Mở với `O_CLOEXEC` khi hỗ trợ, để cờ được đặt **ngay cùng thao tác tạo FD**.
- Sử dụng API cấp cao tạo descriptor **non-inheritable** mặc định khi phù hợp.
- Chỉ truyền những FD được phép vào chương trình con.

Trong Python hiện đại, nhiều FD mới được tạo **không kế thừa theo mặc định**, nhưng không được suy rằng mọi thư viện, mọi handle Windows hoặc mọi cách spawn tiến trình đều có cùng chính sách. Kiểm tra API cụ thể.

### 12.3. Tại sao tránh “mở rồi mới bật CLOEXEC” trong mã có nhiều luồng?

Nếu chương trình đồng thời có luồng đang khởi chạy tiến trình con, một khoảng giữa **mở FD** và **bật cờ CLOEXEC** có thể tạo race cho việc kế thừa. Dùng thao tác **tạo FD cùng cờ close-on-exec** giảm kiểu race đó theo hợp đồng hệ thống.

### 12.4. Vòng đời và sở hữu

Một FD trong bảng của cha và FD tương ứng ở con có thể tham chiếu cùng OFD, nhưng **đóng FD ở cha không trực tiếp đóng mục FD của con**. Kernel quản lý tham chiếu tới đối tượng mở; khi mọi tham chiếu phù hợp biến mất, tài nguyên có thể được giải phóng.

## 13. `close`, vòng đời tài nguyên và giới hạn FD

`close(fd)` giải phóng **mục descriptor của tiến trình**, giảm các tham chiếu liên quan và cho phép số FD được tái sử dụng. Nó không nhất thiết **xóa tệp trên đĩa** và không bảo đảm **mọi dữ liệu đã được ghi bền vững**.

### 13.1. Rò rỉ descriptor (*FD leak*)

Mỗi lần xử lý request mà chương trình mở một tệp/socket nhưng quên đóng, số FD còn mở có thể tăng dần:

~~~text
Request 1 → open → fd3 (quên close)
Request 2 → open → fd4 (quên close)
Request 3 → open → fd5 (quên close)
...
Cuối cùng → hết hạn mức tài nguyên
~~~

Trên POSIX/Linux, hai lỗi thường gặp:

- **EMFILE:** tiến trình đạt giới hạn số FD mở của mình.
- **ENFILE:** giới hạn hệ thống đối với các mô tả/tệp đang mở hoặc tài nguyên liên quan theo hệ điều hành.

Thông điệp “Too many open files” thường liên quan một trong các giới hạn ấy, không có nghĩa ổ đĩa thiếu dung lượng chứa byte dữ liệu.

### 13.2. `with` trong Python

~~~python
from pathlib import Path

path = Path("notes.txt")
with path.open("r", encoding="utf-8") as stream:
    first_line = stream.readline()

# Khi rời khối bình thường hoặc do ngoại lệ, context manager
# sẽ cố đóng stream theo hợp đồng của nó.
~~~

Khối `with` là cách thuận tiện để quản lý **vòng đời file object**. Tuy nhiên, nó không tự thay thế **xử lý lỗi khi đọc/ghi/đóng**, cũng không tự cung cấp `fsync`.

### 13.3. Không sử dụng FD sau `close`

~~~text
fd = open(A)  → fd 3
close(fd)     → fd 3 đã không còn sở hữu A
fd2 = open(B) → kernel có thể tái sử dụng số 3
~~~

Nếu một thành phần vẫn giữ số nguyên `3` cũ và gọi `write(3,...)`, nó có thể ghi vào **B** thay vì A. Đây là lý do phải quản lý rõ **sở hữu, thời điểm đóng, và không tái sử dụng descriptor đã đóng**.

### 13.4. Không tự retry `close` một cách mù quáng

Trong một số hệ điều hành, `close` có thể báo lỗi liên quan dữ liệu ghi muộn, nhưng descriptor đã có thể **được giải phóng** để tái sử dụng. Gọi lại `close(fd)` bằng **số cũ** mà không biết trạng thái có thể đóng nhầm một FD khác được cấp lại. Cần tuân thủ **hợp đồng close cụ thể của nền tảng**, kiểm tra lỗi ghi/đồng bộ trước đó khi cần và không dùng retry bừa.

### 13.5. Tệp còn tồn tại khi mọi FD đóng?

Nếu đối tượng vẫn có mục tên trong thư mục, đóng hết FD **không xóa tệp**. Nếu **mọi tên đã bị unlink** và không còn tham chiếu mở cần giữ, hệ thống tệp có thể thu hồi vùng dữ liệu. **Tồn tại tên**, **còn handle** và **còn dữ liệu vật lý** là ba khái niệm khác nhau.

## 14. Descriptor cho stdin, stdout, stderr, pipe và socket

Tên “file descriptor” dễ khiến người mới tưởng nó chỉ mở **regular file**. Trên POSIX, nhiều tài nguyên I/O khác có thể được thao tác qua FD.

### 14.1. Ba luồng chuẩn

Theo quy ước POSIX phổ biến khi chương trình được khởi chạy bình thường:

| FD | Tên | Mục đích thông dụng |
|---:|---|---|
| **0** | `stdin` | Dữ liệu đầu vào |
| **1** | `stdout` | Dữ liệu đầu ra thông thường |
| **2** | `stderr` | Thông báo lỗi/diagnostic |

Tuy nhiên, ba FD này có thể **được chuyển hướng hoặc đóng**. Một chương trình không nên giả định `stdout` luôn là màn hình hoặc `stdin` luôn là bàn phím.

### 14.2. Chuyển hướng bằng shell

~~~sh
program < input.txt > output.txt 2> errors.txt
~~~

Ý nghĩa:

- FD 0 nhận dữ liệu từ `input.txt`.
- FD 1 ghi tới `output.txt`.
- FD 2 ghi tới `errors.txt`.

Shell tạo hoặc mở các tài nguyên rồi thiết lập bảng FD phù hợp trước khi chương trình chạy. Chương trình có thể dùng cùng lời gọi `read(0,...)` hoặc `write(1,...)` mà không cần biết đầu kia là terminal hay tệp thường.

### 14.3. Pipe: luồng byte giữa các tiến trình

~~~sh
producer | consumer
~~~

Trong pipeline shell thông thường, `stdout` của producer nối với **đầu ghi pipe**, còn `stdin` của consumer nối với **đầu đọc**.

~~~text
Producer                 Kernel pipe                Consumer
  fd1 --write--> [buffer chứa byte có thứ tự] --read--> fd0
~~~

Pipe không có offset seek tùy ý như tệp thường. Khi không còn đầu ghi nào, đầu đọc có thể quan sát **EOF** sau khi dữ liệu còn lại đã được đọc hết. Nếu không còn đầu đọc, ghi có thể gây **EPIPE/SIGPIPE** theo giao diện POSIX và xử lý tín hiệu.

### 14.4. Socket: descriptor cho giao tiếp mạng

Socket trên POSIX thường được đại diện bằng FD. Ví dụ:

~~~text
Ứng dụng server
    |
    v
socket() → bind()/listen()/accept()
    |
    v
FD của kết nối đã accept
    |
    +── read/recv → dữ liệu vào
    +── write/send → dữ liệu ra
~~~

Đầu kia có thể là một tiến trình khác qua mạng, không phải byte trong file trên đĩa. Với **TCP**, luồng dữ liệu là **byte stream**, không bảo tồn ranh giới các lần `send` như “mỗi lần send là một message” theo API cấp cao. Ứng dụng phải có **giao thức phân khung** nếu cần chia message.

### 14.5. Vì sao một giao diện FD thống nhất hữu ích?

Nó cho phép nhiều chương trình kết hợp:

- Đọc dữ liệu từ tệp **hoặc** từ pipe bằng những thao tác I/O gần giống nhau.
- Gửi đầu ra ứng dụng vào tệp hoặc chương trình khác.
- Xây event loop theo dõi nhiều FD sẵn sàng đọc/ghi bằng cơ chế thích hợp như `select/poll/epoll/kqueue`, tùy OS.

**Nhưng tính tương tự API không xóa khác biệt ngữ nghĩa:** không phải FD nào cũng `seek` được, không phải nguồn nào cũng có kích thước, và đọc từ socket không có nghĩa đọc hết một “gói” hoặc một record.

## 15. File object của ngôn ngữ và FD của kernel: không phải một

Trong Python:

~~~python
with open("notes.txt", "r", encoding="utf-8") as f:
    line = f.readline()
~~~

`f` là một **file object/stream object** ở tầng runtime. Nó bao bọc một tài nguyên cấp thấp hơn và có thể cung cấp:

- **Giải mã ký tự** từ byte sang chuỗi theo encoding.
- **Buffering** để giảm số lời gọi hệ điều hành.
- Phương thức `readline`, `read`, `write`, `flush`, `close`.
- Chế độ text hoặc binary và quy tắc xử lý newline.

Trên nền tảng hỗ trợ, `f.fileno()` thường trả về **FD cấp thấp** tương ứng. Nhưng không phải mọi đối tượng có giao diện file-like đều có FD thật: ví dụ `io.StringIO` là stream trong bộ nhớ và không cần FD hệ điều hành.

### 15.1. Text mode và binary mode

~~~python
with open("example.txt", "rb") as stream:
    raw = stream.read()             # bytes

with open("example.txt", "r", encoding="utf-8") as stream:
    text = stream.read()            # str
~~~

Ở chế độ binary, chương trình nhận byte. Ở chế độ text, lớp `TextIOWrapper` của Python giải mã byte theo encoding được chọn và có thể xử lý newline theo chế độ. **Byte offset và vị trí ký tự text không đồng nhất** khi encoding có ký tự nhiều byte.

### 15.2. `tell` ở chế độ text

Trên stream text Python, `tell()` có thể trả một **cookie vị trí opaque** để dùng với `seek`, không nhất thiết đơn giản là “số ký tự Unicode đã đọc” hoặc một offset byte mà bạn được tùy tiện cộng trừ.

Vì vậy, nếu ứng dụng cần xử lý offset byte chính xác (ví dụ định dạng tệp nhị phân hoặc giao thức mạng), hãy dùng **binary mode** và quản lý byte offset theo hợp đồng.

### 15.3. Buffer người dùng và offset kernel

Một thao tác `f.read(1)` có thể khiến runtime thực hiện `read(fd, 8192)` để nạp **buffer** rồi mới trả 1 ký tự/byte cho người gọi. Offset kernel của open file description có thể vì thế tiến xa hơn lượng dữ liệu mà ứng dụng đã **tiêu thụ về mặt file object**.

Nếu sau đó một thành phần khác dùng trực tiếp `os.read(f.fileno(),1)`, nó có thể đọc từ **offset kernel sau lần nạp buffer**, không phải ngay sau ký tự mà `f.read(1)` đã trả. Không trộn **buffered I/O và unbuffered I/O** trên cùng open file description nếu không hiểu đồng bộ trạng thái.

### 15.4. `flush` là gì?

`f.flush()` yêu cầu đẩy **buffer của file object/runtime** xuống tầng bên dưới. Nó không bảo đảm dữ liệu đã vào thiết bị lưu trữ bền vững. Để yêu cầu đồng bộ sâu hơn ở tầng OS, trên POSIX có thể cần `os.fsync(f.fileno())` sau khi `flush`, với các giả định và giới hạn riêng.

## 16. Quyền tệp, quyền thư mục, ACL và `umask`

Trên POSIX, nhiều đối tượng có quyền **read (r)**, **write (w)** và **execute (x)** cho ba nhóm chủ thể:

1. **Owner** (chủ sở hữu).
2. **Group** (nhóm).
3. **Others** (những người dùng khác).

Ví dụ:

~~~text
-rw-r-----   1 learner staff  2048 notes.txt
~~~

Đây là cách hiển thị kiểu Unix:

- `-`: tệp thường.
- `rw-` cho chủ sở hữu: đọc/ghi.
- `r--` cho nhóm: chỉ đọc.
- `---` cho người khác: không được cấp quyền bởi các bit ấy.

### 16.1. Trên thư mục, bit `x` không nghĩa “chạy thư mục”

| Bit trên thư mục | Ý nghĩa khái quát |
|---|---|
| `r` | Đọc danh sách các tên trong thư mục |
| `w` | Thay đổi các mục tên trong thư mục, khi kết hợp điều kiện truy cập phù hợp |
| `x` | **Search/traverse**: tra cứu tên và đi qua thư mục |

Để **xóa một tệp bằng `unlink`**, quyền quyết định thường gắn với **thư mục cha** (và những quy tắc bổ sung như sticky bit), không phải đơn thuần quyền ghi vào nội dung của tệp.

Vì vậy, một tệp có thể **không cho phép người dùng ghi nội dung**, nhưng người dùng có đủ quyền trên thư mục cha có thể **xóa tên tệp đó** theo chính sách filesystem.

### 16.2. `umask` ảnh hưởng quyền khi tạo

Giả sử chương trình tạo tệp bằng mode yêu cầu `0666` trong môi trường POSIX thông thường và `umask=0022`. Khi áp dụng các bit quyền truyền thống:

\[
0666\ \&\ \neg 0022=0644.
\]

Kết quả có thể là owner đọc/ghi, group và others đọc. Đây là ví dụ **quyền cơ sở**; ACL mặc định, filesystem và các chính sách khác có thể ảnh hưởng kết quả thực. **Không dùng `umask` như cơ chế thay thế toàn bộ kiểm tra quyền và ACL.**

### 16.3. ACL, nhóm, năng lực đặc quyền

Các hệ điều hành hiện đại còn có **Access Control Lists (ACL)**, vai trò, group membership, capabilities, sandbox, MAC policy và các cơ chế khác. Việc gọi `open` thành công phụ thuộc **quyền thực tế của tiến trình tại thời điểm kiểm tra**, không chỉ nhìn ba nhóm bit hiển thị trong `ls -l`.

### 16.4. TOCTOU trong kiểm tra quyền

Đoạn mã:

~~~python
import os

if os.access(path, os.W_OK):
    with open(path, "w") as f:
        f.write("data")
~~~

không bảo đảm an toàn. Giữa lúc `access` kiểm tra và `open` thực hiện, đường dẫn có thể đổi đối tượng; hiệu lực quyền cũng có thể khác. Thay vì **kiểm tra rồi tin rằng không đổi**, thường nên **thử đúng thao tác cần thực hiện và xử lý lỗi**, đồng thời dùng API an toàn theo descriptor nếu bài toán liên quan ranh giới tin cậy.

## 17. `stat`, `fstat` và metadata của đối tượng

Các API metadata phổ biến của POSIX:

- `stat(path)`: tra tên, theo symlink cuối nếu phù hợp, trả metadata đích.
- `lstat(path)`: lấy metadata của symlink cuối nếu đó là symlink.
- `fstat(fd)`: lấy metadata của **đối tượng đã được mở** qua FD, không cần tra lại tên.

### 17.1. Vì sao `fstat(fd)` đặc biệt hữu ích?

Giả sử bạn mở `/data/input.bin`, sau đó một tiến trình khác đổi tên tệp hoặc thay mục tên `input.bin` bằng một tệp khác. `fstat(fd)` vẫn mô tả **đối tượng mà FD đang tham chiếu**, trong khi `stat("/data/input.bin")` có thể mô tả **đối tượng mới**.

### 17.2. Kích thước tệp và độ bền dữ liệu

Trường `st_size` thường biểu thị **kích thước logic** của tệp thường theo byte. Nó không trực tiếp nói:

- Bao nhiêu byte dữ liệu được phân bổ vật lý.
- Dữ liệu đã được `fsync` chưa.
- Tệp có liên tục trên thiết bị không.
- Ứng dụng khác có đang ghi thêm không.

Đối với sparse file, kích thước logic có thể rất lớn trong khi số khối vật lý thực sự cấp phát ít hơn.

### 17.3. Timestamps không phải đồng hồ giao dịch hoàn hảo

Metadata có thể có **mtime** (thời điểm nội dung thay đổi), **ctime** trên POSIX (thời điểm trạng thái inode thay đổi), và **atime** (lần truy cập) tùy filesystem/chính sách mount.

**Không nhầm `ctime` với “creation time”** trên POSIX. Một số hệ thống cung cấp **birth/creation time** qua trường riêng; không có bảo đảm cùng tên trường trên mọi nền tảng.

Thời gian metadata có độ phân giải và độ chính xác khác nhau, và có thể bị ảnh hưởng bởi chính sách cập nhật, đồng hồ hệ thống hoặc cache. Để thiết kế thứ tự sự kiện nghiệp vụ, cần dùng **cơ chế phiên bản/giao dịch** phù hợp thay vì chỉ dựa vào `mtime`.

### 17.4. Kiểm tra loại đối tượng

Trong Python:

~~~python
import os
import stat

fd = os.open("example.txt", os.O_RDONLY)
try:
    metadata = os.fstat(fd)
    if not stat.S_ISREG(metadata.st_mode):
        raise ValueError("Expected a regular file")
finally:
    os.close(fd)
~~~

Ví dụ trên kiểm tra đối tượng **sau khi đã mở**, giúp ràng buộc bước kiểm tra với chính đối tượng FD. Nó vẫn không tự bảo đảm tệp không bị **tiến trình khác ghi đổi nội dung** khi ứng dụng đang đọc; cần mô hình đồng bộ hoặc snapshot nếu yêu cầu tính nhất quán cao.

## 18. `rename`, `unlink` và “xóa tệp đang mở”

Thao tác đổi tên và xóa tên xảy ra trong **không gian tên thư mục**.

### 18.1. `rename` là đổi mục tên

Trên cùng filesystem theo quy tắc POSIX phù hợp, `rename("temp.txt","current.txt")` đổi tên hoặc **thay tên đích** theo điều kiện API. Nó không nhất thiết sao chép toàn bộ byte dữ liệu qua một tệp mới.

Nếu một tiến trình đã mở `current.txt` trước khi tên ấy bị thay thế, descriptor hiện có vẫn có thể giữ **đối tượng cũ**, còn tiến trình mở tên `current.txt` sau thao tác có thể nhận **đối tượng mới**.

~~~text
Trước:
  current.txt → File A
  temp.txt    → File B
  FD cũ ───────> File A

Sau rename(temp.txt, current.txt):
  current.txt → File B
  FD cũ ───────> File A (nếu còn tham chiếu hợp lệ)
~~~

Khác với một số quy tắc Windows, POSIX cho phép nhiều trường hợp rename/unlink tệp đang mở. **Không suy rằng mọi nền tảng hỗ trợ y hệt**: chế độ chia sẻ handle, quyền và loại filesystem có thể làm rename/xóa thất bại.

### 18.2. `unlink` xóa tên, không phải “lệnh xóa mọi byte ngay”

Giả sử:

~~~text
fd = open("/tmp/work.dat")
unlink("/tmp/work.dat")
read(fd, ...)  # có thể còn đọc được từ đối tượng đang mở trên POSIX
close(fd)
~~~

Trên filesystem kiểu POSIX, sau `unlink`, đường dẫn cũ không còn dùng để mở mới, nhưng FD cũ có thể vẫn tham chiếu tới tệp đã mở. Khi không còn **mục tên** và **tham chiếu mở**, kernel/filesystem mới có thể thu hồi dữ liệu theo cơ chế quản lý tài nguyên.

**Điều này không phải xóa bảo mật dữ liệu (secure erase).** Thiết bị và filesystem có thể giữ những bản sao hoặc khối cũ trong snapshot, backup, cache, journal hay cơ chế wear-leveling; `unlink` chỉ nói về không gian tên và vòng đời đối tượng trong giao diện hệ điều hành.

### 18.3. Tại sao log rotation khó hơn tưởng tượng?

Một ứng dụng đang giữ FD tới `app.log`. Công cụ rotation đổi tên:

~~~text
app.log  → app.log.1
~~~

Sau khi đổi tên, ứng dụng **vẫn có thể ghi tiếp qua FD cũ** vào đối tượng giờ có tên `app.log.1`, chứ không tự đổi sang file `app.log` mới.

Muốn chuyển sang file mới, chương trình phải **đóng/mở lại** hoặc sử dụng một giao thức rotation phù hợp. Cách “copy-truncate” có những rủi ro mất/ghi trùng dữ liệu khi có ghi đồng thời; không thể coi đổi tên là tự giải quyết toàn bộ vòng đời log.

### 18.4. Rename không tự bảo đảm durability

Trong nhiều thiết kế tệp bền vững, ứng dụng:

1. Ghi nội dung mới vào **tệp tạm cùng filesystem**.
2. Đồng bộ nội dung tệp tạm khi yêu cầu.
3. **Rename** tệp tạm sang tên chính thức.
4. Đồng bộ **thư mục cha** nếu nền tảng/filesystem yêu cầu để tăng bảo đảm metadata tồn tại sau mất điện.

Điều này sẽ được giải thích kỹ ở phần atomicity và durability. **Rename nguyên tử về tên** không tự bảo đảm dữ liệu đã được lưu an toàn trên thiết bị.

## 19. Atomicity, consistency và durability: ba câu hỏi khác nhau

Khi ghi tệp, thường có ba câu hỏi:

1. **Atomicity (nguyên tử):** người quan sát khác có thấy trạng thái “nửa chừng” không?
2. **Consistency (nhất quán):** nội dung có thỏa quy tắc định dạng/bất biến ứng dụng không?
3. **Durability (bền vững):** sau mất điện hoặc crash, thay đổi đã được ghi nhận còn tồn tại không?

Ba thuộc tính này **không tự đồng nghĩa**.

### 19.1. Một `write` không phải giao dịch tài liệu

Nếu chương trình ghi một file JSON mới bằng:

~~~python
with open("settings.json", "w", encoding="utf-8") as f:
    f.write('{"enabled": true, "port": 8080}')
~~~

nó có thể **truncate tệp cũ ngay khi mở**. Nếu crash sau khi truncate nhưng trước khi ghi đủ nội dung, `settings.json` có thể rỗng hoặc không hoàn chỉnh. Dù một lời gọi `write` thành công, những lỗi khác vẫn có thể xảy ra ở lớp buffer, ghi đĩa hoặc cập nhật metadata.

### 19.2. Ghi vào tệp tạm rồi thay tên

Một chiến lược phổ biến để giảm cửa sổ quan sát nội dung không hoàn chỉnh là **viết tệp tạm trong cùng thư mục/filesystem**, đóng hoặc đồng bộ nó theo yêu cầu, rồi **`os.replace`**:

~~~python
from pathlib import Path
import os
import tempfile

def replace_text_file(path: Path, text: str) -> None:
    path = Path(path)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        dir=path.parent,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise
~~~

**Phạm vi của ví dụ:**

- `mkstemp` tạo tệp tạm với tên mới và FD được mở, tránh kiểu “đoán tên rồi mở” dễ race.
- Tệp tạm nằm **cùng thư mục** để giảm rủi ro đổi tên qua filesystem.
- `flush` đẩy buffer Python xuống hệ điều hành; `fsync` yêu cầu đồng bộ dữ liệu/metadata liên quan của tệp qua API.
- `os.replace` thay mục tên theo bảo đảm nền tảng.

Đây **không phải thư viện atomic write hoàn chỉnh, portable và crash-safe cho mọi filesystem**. Để nâng cao bảo đảm **tồn tại tên sau mất điện** trên POSIX phù hợp, thường cần còn **đồng bộ thư mục cha**; trên Windows hoặc filesystem mạng, ngữ nghĩa và quyền chia sẻ có thể khác. Mã chưa xử lý giữ nguyên mode/owner/ACL/extended attributes của tệp cũ, các lỗi khi cleanup hoặc hai writer đồng thời.

### 19.3. `fsync` làm được gì?

Trên POSIX, `fsync(fd)` yêu cầu đồng bộ dữ liệu và metadata cần thiết của tệp theo hợp đồng hệ điều hành/filesystem; nó khác `flush` của runtime. Nhưng mức bảo đảm cuối cùng còn phụ thuộc thiết bị, cache ghi, filesystem, cấu hình và cách xử lý lỗi.

`fsync` cho **tệp** không nhất thiết làm thay đổi **tên thư mục** mới được ghi bền vững trên mọi filesystem; một số quy trình yêu cầu `fsync` thư mục sau rename hoặc tạo file.

### 19.4. Atomic `rename` có nghĩa gì?

Trong phạm vi cùng filesystem và điều kiện POSIX thích hợp, thao tác rename thay tên thường có tính **atomic đối với tra cứu tên**: bên quan sát thấy tên đích trỏ tới đối tượng trước hoặc sau, không phải một chuỗi tên chưa hoàn chỉnh do rename đang dở.

Điều này **không** có nghĩa:

- Toàn bộ chuỗi **ghi tệp tạm → fsync → rename → fsync thư mục** là một giao dịch phân tán.
- Nội dung tệp mới chắc chắn có mặt sau mất điện nếu chưa đồng bộ phù hợp.
- Hai tiến trình cập nhật không thể **lost update** khi cùng thay một tên.
- Một tiến trình đã mở tệp cũ sẽ tự chuyển FD sang tệp mới.

### 19.5. `O_APPEND` và ghi log đồng thời

Trên POSIX phù hợp, `O_APPEND` khiến việc chọn vị trí cuối tệp và thao tác ghi có **quan hệ nguyên tử** đối với cách định vị ghi append theo hợp đồng của filesystem. Nhưng:

- Một **bản ghi log ứng dụng** có thể được phát bằng **nhiều** lời gọi `write`.
- Các luồng/tiến trình có thể ghi xen kẽ các phần của bản ghi nếu không có giao thức phù hợp.
- Filesystem mạng có thể có giới hạn hoặc cách mô phỏng append khiến bảo đảm khác.
- **Atomic append không đồng nghĩa durable append**.

Vì vậy, nếu cần log không cắt đôi hoặc thứ tự đáng tin cậy, nên thiết kế **một writer/giao thức log** rõ ràng, không chỉ bật `O_APPEND` rồi suy ra mọi cấp độ bảo đảm.

## 20. Lỗi I/O thường gặp và cách phân loại

Thao tác file là **tương tác với tài nguyên ngoài**, nên nhiều tình huống có thể khiến syscall thất bại hoặc chỉ hoàn tất một phần.

| Lỗi POSIX điển hình | Ý nghĩa khái quát | Tình huống minh họa |
|---|---|---|
| **ENOENT** | Không tìm thấy thành phần đường dẫn hoặc đích cần có | Mở file chưa tồn tại để đọc |
| **EACCES** | Không đủ quyền truy cập | Thiếu quyền traverse/đọc/ghi |
| **EPERM** | Thao tác không được phép bởi chính sách/quy tắc liên quan | Thay metadata bị cấm |
| **ENOTDIR** | Thành phần trung gian cần là thư mục nhưng không phải | `file.txt/child` |
| **EISDIR** | Đối tượng là thư mục trong thao tác yêu cầu tệp khác | Mở thư mục để ghi nội dung như file thường |
| **EEXIST** | Tên đã tồn tại trong thao tác yêu cầu tạo mới | `O_CREAT|O_EXCL` |
| **EBADF** | FD không hợp lệ hoặc không phù hợp với thao tác | Gọi read trên FD đã đóng |
| **EMFILE** | Tiến trình hết hạn mức FD | Rò rỉ descriptor |
| **ENFILE** | Hạn mức bảng/tài nguyên file mức hệ thống | Quá nhiều tài nguyên mở |
| **ENOSPC** | Không còn đủ chỗ trên thiết bị/filesystem | Ghi tệp khi đĩa đầy |
| **EDQUOT** | Vượt quota | Người dùng/nhóm hết quota |
| **EINTR** | Lời gọi bị ngắt bởi signal trong điều kiện tương ứng | I/O đang chờ |
| **EPIPE** | Ghi vào pipe không có bên đọc theo quy tắc | Consumer đã đóng đầu đọc |
| **ESPIPE** | Seek trên tài nguyên không hỗ trợ | `lseek` trên pipe |
| **EXDEV** | Thao tác yêu cầu cùng filesystem nhưng đích khác filesystem | Rename qua mount |
| **ELOOP** | Quá nhiều cấp liên kết hoặc vòng lặp symlink | Symlink cycle |

**Lưu ý:** lỗi chính xác, thời điểm báo lỗi và mã errno có thể khác theo syscall, filesystem và OS. Không dùng bảng như một lời hứa “một trường hợp chỉ có đúng một errno”. Chẳng hạn “không thấy file” có thể do thư mục cha không truy cập được và hệ điều hành trả lỗi quyền thay vì lộ sự tồn tại của tên.

### 20.1. Xử lý ngoại lệ Python

~~~python
from pathlib import Path

def read_configuration(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    # Không nuốt mọi OSError thành "không có cấu hình":
    # lỗi quyền, lỗi I/O và lỗi decode cần chính sách riêng.
~~~

Với hàm này, `None` có ý nghĩa **không tìm được file theo API này**, không phải một kết quả chung cho “mọi lỗi”. Nếu ứng dụng cần phân biệt “file không tồn tại” với “đang lỗi đĩa”, không được bắt `except Exception: return None` vì nó có thể che lỗi nghiêm trọng.

### 20.2. Thử lại không phải lúc nào an toàn

Một `read` có thể bị gián đoạn trước khi hoàn tất. Nhưng với `write`, nếu đã ghi **một phần** mà ứng dụng thử lại **nguyên cả bộ đệm**, dữ liệu có thể bị nhân đôi phần đã ghi. Phải dựa vào **số byte đã được xác nhận** hoặc hợp đồng thao tác để xác định phần còn thiếu.

Trên mạng/filesystem từ xa, mất phản hồi sau một thao tác không luôn cho biết thao tác **đã được ghi hay chưa**. Cần thiết kế **idempotency, transaction hoặc cơ chế xác nhận** ở cấp nghiệp vụ khi dữ liệu phải đúng tuyệt đối.

## 21. Path traversal và ranh giới tin cậy

Giả sử web service lưu ảnh tải lên trong thư mục:

~~~text
/srv/uploads/
~~~

API nhận tên file từ người dùng rồi nối thành đường dẫn:

~~~python
root = "/srv/uploads"
path = root + "/" + user_supplied_name
~~~

Nếu người dùng gửi `../../private/secrets.txt`, kết quả có thể **thoát ra khỏi thư mục dự định** khi được giải bằng các thành phần `..`. Kiểu lỗi này gọi là **path traversal**.

### 21.1. Chặn bằng `startswith` thường không đủ

Một cách làm dễ sai:

~~~python
if candidate_path.startswith("/srv/uploads"):
    open(candidate_path, "rb")
~~~

Chuỗi `/srv/uploads-private/file.txt` cũng bắt đầu bằng `/srv/uploads` nhưng **không phải một file bên trong thư mục `/srv/uploads`**. Ngoài ra, `..`, symlink, case rules và namespace có thể khiến **kiểm tra tiền tố chuỗi** không tương đương kiểm tra cấu trúc đường dẫn thực.

### 21.2. Chuẩn hóa đường dẫn và giới hạn của nó

Hàm `Path.resolve()` hoặc `realpath()` có thể giúp **phân giải symlink/đường dẫn theo trạng thái tại thời điểm gọi**. Nhưng nếu sau đó ứng dụng **mở lại bằng chuỗi đường dẫn**, một tác nhân khác có thể thay đổi cây thư mục giữa **check** và **use**.

Do đó:

> **Kiểm tra “đường dẫn đang nằm dưới root” tại một thời điểm không luôn bảo đảm “đối tượng được mở sau đó nằm dưới root” nếu cây tên có thể thay đổi đồng thời.**

Đây là vấn đề **TOCTOU ở cấp filesystem**.

### 21.3. Cách giảm bề mặt tấn công

Nếu chức năng chỉ cần một **tên file đơn** chứ không phải một đường dẫn con tùy ý, hãy:

1. Ràng buộc input phải là **một thành phần tên**.
2. Loại tên `.`, `..`, dấu phân cách, ký tự không cho phép.
3. Dùng **ID do server tạo** thay cho tên do người dùng kiểm soát khi phù hợp.
4. Mở tương đối với **descriptor của thư mục tin cậy**.
5. Giới hạn symlink ở thành phần cuối nếu yêu cầu.
6. Kiểm tra loại đối tượng **sau khi mở** bằng `fstat`.
7. Chạy dịch vụ với quyền OS **tối thiểu**.

Không có một danh sách ký tự bị cấm duy nhất áp dụng cho mọi hệ điều hành/encoding. Cách đơn giản nhất thường là **thiết kế tên an toàn có định dạng cố định**, ví dụ UUID do server sinh, thay vì cố “làm sạch” bất kỳ đường dẫn người dùng nhập.

### 21.4. `openat` và directory FD

Trên nhiều hệ POSIX, họ API *descriptor-relative* cho phép chỉ định **thư mục cơ sở bằng FD** và tên tương đối. Trên Python ở nền tảng có hỗ trợ:

~~~python
import os
import re
import stat

SAFE_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}\.txt\Z")

def open_trusted_record(root: str, name: str) -> int:
    if SAFE_NAME.fullmatch(name) is None:
        raise ValueError("Invalid record name")

    required = ("O_DIRECTORY", "O_NOFOLLOW")
    if not all(hasattr(os, flag) for flag in required):
        raise NotImplementedError("Requires compatible POSIX APIs")

    dirfd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fd = os.open(
            name,
            os.O_RDONLY | os.O_NOFOLLOW,
            dir_fd=dirfd,
        )
    finally:
        os.close(dirfd)

    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Not a regular file")
        return fd
    except BaseException:
        os.close(fd)
        raise
~~~

Ví dụ có **phạm vi giới hạn rõ**:

- Chỉ cho một tên dạng `ABC_123.txt`; **không cho dấu `/` hoặc thư mục lồng**.
- `dirfd` trỏ vào thư mục cơ sở đã mở, nên đường dẫn tên file không bị phụ thuộc CWD đang thay đổi.
- `O_NOFOLLOW` có thể ngăn việc theo **symlink cuối cùng** trên nền tảng hỗ trợ.
- `fstat(fd)` kiểm tra loại đối tượng được **mở thật**.
- **Người gọi nhận FD và chịu trách nhiệm đóng nó** bằng `os.close`.

Mã này **không phải sandbox filesystem tổng quát**: nó không kiểm soát mọi mount, hard link, quyền nội dung, thay đổi dữ liệu sau mở hoặc hệ thống có API/flag khác. Thư mục `root` phải được ứng dụng lựa chọn và bảo vệ thích hợp. Đối với đường dẫn con phức tạp, Linux còn có các API như `openat2` với các ràng buộc phân giải `RESOLVE_BENEATH`, `RESOLVE_IN_ROOT` hoặc `RESOLVE_NO_SYMLINKS` theo thiết kế cụ thể; không nên giả định Python `open` đơn giản cung cấp toàn bộ bảo đảm ấy.

### 21.5. Symlink race và `O_NOFOLLOW`

`O_NOFOLLOW` với `open` thường tập trung vào **thành phần đường dẫn cuối**, không tự bảo vệ mọi symlink trong **các thành phần trung gian**. Đó là lý do ví dụ chỉ nhận một tên file không chứa dấu phân cách và mở nó tương đối với dirfd tin cậy.

Nếu nhận một đường dẫn nhiều cấp, ứng dụng cần thiết kế cách **duyệt từng thành phần bằng descriptor** hoặc dùng API kernel có ràng buộc phân giải mạnh hơn, thay vì chỉ kiểm tra symlink của phần cuối.

## 22. Tài nguyên tạm, tệp được mở và vòng đời ứng dụng

Tệp tạm thường xuất hiện trong thao tác giải nén, tải lên, xuất báo cáo hoặc thay thế dữ liệu bền vững.

### 22.1. Tại sao không đoán tên `/tmp/data.tmp`?

Nếu nhiều tiến trình cùng tạo `/tmp/data.tmp`, chúng có thể **đè nhau**; trong một thư mục nhiều người dùng có quyền ghi, kẻ khác có thể tạo sẵn tên hoặc symlink trước khi ứng dụng mở. Một cách an toàn hơn là dùng **API tạo tệp tạm nguyên tử với tên mới**:

~~~python
import tempfile

with tempfile.TemporaryFile(mode="w+b") as stream:
    stream.write(b"temporary content")
    stream.seek(0)
    data = stream.read()
    assert data == b"temporary content"
~~~

Mô hình này quản lý một **tệp tạm qua file object** mà không cần ứng dụng tự đoán tên. Cách tạo/xóa tên thực tế tùy OS và triển khai Python, ví dụ có thể dùng tệp không tên hoặc tên sẽ được xóa khi đóng.

### 22.2. `NamedTemporaryFile` có khác gì?

`tempfile.NamedTemporaryFile` cung cấp **tên tệp tạm** có thể dùng bởi phần mềm khác; nhưng việc **mở lại, xóa khi đóng và chia sẻ file đang mở** có khác biệt quan trọng giữa POSIX và Windows. Khi một công cụ ngoài cần đọc tệp bằng tên, cần đọc hợp đồng tham số xóa và cách đóng/mở của nền tảng, không suy mọi hệ thống cho mở lại giống nhau.

### 22.3. Dùng tên tạm không có nghĩa dữ liệu tự biến mất khi crash

Một tệp tạm có tên tồn tại trên đĩa có thể còn sót sau khi tiến trình crash, trừ khi cơ chế OS/filesystem hoặc công cụ quản lý đã bảo đảm xóa/thu hồi. Cần chính sách **dọn dẹp định kỳ, hạn mức dung lượng và kiểm tra dữ liệu nhạy cảm** cho thư mục tạm.

### 22.4. Vòng đời yêu cầu ứng dụng

~~~text
HTTP upload
   |
   v
Nhận byte từ socket FD
   |
   v
Ghi dần vào tệp tạm (FD riêng)
   |
   v
Kiểm tra kích thước/định dạng/điều kiện nghiệp vụ
   |
   v
Đồng bộ nếu cần → rename/đăng ký tên chính thức
   |
   v
Ghi metadata nghiệp vụ → phản hồi client
~~~

Trong luồng này có **nhiều ranh giới lỗi**: socket có thể ngắt giữa chừng, tệp đầy, định dạng sai, rename thất bại, dữ liệu nghiệp vụ chưa được ghi, hoặc client không nhận phản hồi dù server đã hoàn tất. Không thể coi toàn bộ luồng là một syscall `write` nguyên tử.

## 23. File, database, WAL và giao dịch

Cơ sở dữ liệu cũng dùng những cơ chế lưu trữ mà hệ điều hành cung cấp: mở tệp, đọc/ghi khối/trang, đồng bộ, đổi tên, khóa, memory mapping hoặc direct I/O theo kiến trúc.

### 23.1. Database không phải “chỉ một file JSON lớn”

Một database cần giải quyết những yêu cầu như:

- Nhiều người dùng cập nhật đồng thời.
- Ràng buộc toàn vẹn và transaction.
- Phục hồi sau crash.
- Chỉ mục để đọc nhanh theo khóa.
- Duy trì thứ tự và khả năng quan sát dữ liệu hợp lệ.

Chỉ dùng `open`, `read`, `write` chưa tự đáp ứng các yêu cầu ấy.

### 23.2. Write-ahead logging (WAL)

Một kỹ thuật phổ biến là **ghi trước thông tin đủ để phục hồi** vào **write-ahead log** theo quy tắc của database, rồi quản lý thời điểm áp dụng/công bố các thay đổi dữ liệu.

~~~text
Transaction muốn đổi dữ liệu
       |
       v
Ghi thông tin log/phục hồi cần thiết
       |
       v
Đồng bộ log tại điểm bắt buộc theo chính sách durability
       |
       v
Xác nhận giao dịch / áp dụng cập nhật theo giao thức
       |
       v
Sau crash, dùng log để phục hồi trạng thái nhất quán
~~~

Đây là sơ đồ **khái niệm**, không mô tả một WAL engine cụ thể. Quy tắc “ghi trước” liên quan **thứ tự các cập nhật** để có thể phục hồi; cần thiết kế chính xác cho undo/redo, checkpoint và commit.

### 23.3. Tại sao một FD không tự là transaction?

FD chỉ giúp truy cập tài nguyên đang mở. Nó không tự cung cấp:

- Isolation giữa hai transaction.
- Atomic commit trên nhiều bản ghi/tệp.
- Rollback nghiệp vụ.
- Bảo đảm mọi máy đã nhận bản sao.

Ứng dụng phải dùng **database transaction** hoặc giao thức đặc biệt cho yêu cầu cần các thuộc tính đó. Việc tệp có `O_APPEND` hoặc `fsync` không tự tạo một giao dịch ACID hoàn chỉnh.

### 23.4. File lock và giới hạn

Trong các hệ thống kiểu Unix có thể có **advisory locks** như `flock` hoặc `fcntl`-based locking. Chúng có thể giúp phối hợp giữa những tiến trình **cùng tuân thủ quy tắc khóa**, nhưng nhiều loại khóa **không ngăn một tiến trình không tuân thủ** ghi trực tiếp vào file.

Ngữ nghĩa **khóa theo tiến trình, theo open file description, theo byte-range** và cách tương tác với `fork`, `close`, filesystem mạng khác nhau. Chọn một API khóa mà không hiểu phạm vi sở hữu hoặc việc release có thể gây deadlock hoặc race.

### 23.5. Memory mapping

`mmap` có thể ánh xạ nội dung tệp hoặc bộ nhớ vào không gian địa chỉ tiến trình để đọc/ghi như truy cập memory theo những chế độ hỗ trợ. Nhưng:

- Có thể phát sinh page fault khi trang chưa sẵn sàng.
- Không loại bỏ yêu cầu đồng bộ và nhất quán.
- Tương tác với thay đổi kích thước tệp đồng thời có thể nguy hiểm hoặc gây lỗi theo OS.
- Không có nghĩa các byte đã được ghi bền vững ngay khi CPU STORE vào một địa chỉ ánh xạ.

`mmap` là một cơ chế **ánh xạ**, không tự biến bộ nhớ của ứng dụng thành dữ liệu transaction-safe.

## 24. Chi phí truy cập tệp: từ đường dẫn tới dữ liệu

Độ trễ của một thao tác `open → read → close` có nhiều thành phần:

\[
T_{\text{total}}
=T_{\text{lookup}}
+T_{\text{open}}
+T_{\text{read}}
+T_{\text{close}}
+T_{\text{overhead}}.
\]

Đây là **phân rã khái niệm**, không phải đẳng thức đo chính xác mọi pipeline I/O: các công việc có thể chồng lấp, được cache hoặc bị trì hoãn.

### 24.1. Phân giải đường dẫn dài

Một đường dẫn có k thành phần có thể cần xử lý các bước tra cứu tên:

~~~text
/a/b/c/d/file
~~~

Trong mô hình đơn giản, số thành phần phải xét tỷ lệ với **k**; nhưng chi phí thật phụ thuộc **cache dentry/inode, cấu trúc chỉ mục thư mục, symlink, mount và filesystem mạng**. Không được suy “một đường dẫn có 5 thành phần luôn mất đúng 5 lần đọc đĩa”.

### 24.2. Dentry/inode cache và page cache

Kernel có thể cache:

- **Kết quả tra tên** của thư mục.
- **Metadata** của các đối tượng.
- **Trang dữ liệu** đã đọc.

Lần đọc thứ hai có thể nhanh hơn rất nhiều vì không cần yêu cầu từ SSD/HDD. Do đó benchmark “đọc file từ đĩa” có thể thực tế chỉ đo **đọc từ page cache**, trừ khi thí nghiệm kiểm soát được trạng thái cache và phương pháp đo.

### 24.3. Sequential và random I/O

Đọc tuần tự giúp nhiều filesystem và tầng lưu trữ có cơ hội **readahead/prefetch**. Đọc ngẫu nhiên nhiều vùng nhỏ có thể tạo nhiều lần lookup và I/O hơn, tùy thiết bị, cache và cách phân bổ dữ liệu.

Trên SSD, khác biệt so với HDD về seek cơ học rất lớn, nhưng **random I/O vẫn có overhead** về yêu cầu, flash translation layer, queue và cache; không tự trở thành miễn phí.

### 24.4. Gom thao tác I/O

Đọc từng byte bằng một syscall:

~~~text
read(fd, 1) × 1.000.000 lần
~~~

có thể tốn overhead kernel/user nhiều hơn đọc bằng các khối:

~~~text
read(fd, 64 KiB) cho đến EOF
~~~

nhưng kích thước khối tối ưu phụ thuộc dữ liệu, nguồn và độ trễ mục tiêu. Với stream mạng, đọc đến đủ message cần xem **framing và backpressure**, không chỉ cố giảm số syscall.

### 24.5. Chi phí tạo nhiều tệp nhỏ

Lưu mỗi sự kiện vào một file riêng có thể làm tăng:

- Số lượng directory entries và metadata.
- Chi phí lookup/create/unlink.
- Số lần đồng bộ tên và dữ liệu.
- Khả năng gây nhiều I/O ngẫu nhiên.

Với log, batch hoặc append theo định dạng có thể hiệu quả hơn; với hệ thống cần truy vấn theo khóa, một **database/index** có thể phù hợp. Chọn cấu trúc lưu trữ dựa trên **mẫu truy cập và bảo đảm cần thiết**, không chỉ độ dễ viết của `open`.

## 25. Một bài toán thực tế: xuất báo cáo an toàn và dễ kiểm chứng

Giả sử một dịch vụ cần tạo báo cáo CSV cho mỗi yêu cầu, với điều kiện:

1. Dữ liệu nguồn phải được xác định và kiểm tra.
2. Không ghi đè báo cáo của yêu cầu khác.
3. Trong quá trình tạo, người đọc không thấy file báo cáo **nửa chừng**.
4. Nếu quá trình lỗi, báo cáo cũ (nếu có) không bị phá bởi thao tác đang dở.
5. Tài nguyên tạm phải được đóng và dọn.

### 25.1. Thiết kế theo trách nhiệm

~~~text
Lấy dữ liệu từ database
          |
          v
Tạo CSV trong bộ nhớ hoặc stream theo từng dòng
          |
          v
Tạo tên báo cáo an toàn (ID do server cấp)
          |
          v
Tạo tệp tạm trong thư mục xuất đã tin cậy
          |
          v
Ghi dữ liệu → flush/fsync nếu chính sách yêu cầu
          |
          v
Đổi tên/tạo bản công bố theo hợp đồng
          |
          v
Ghi metadata nghiệp vụ và trả URL/ID
~~~

### 25.2. Bảng rủi ro và biện pháp

| Rủi ro | Nguồn gốc | Biện pháp thiết kế |
|---|---|---|
| Người dùng chọn `../../secret` | Path traversal | Chỉ cho ID/tên cố định, path handling an toàn |
| Hai yêu cầu cùng dùng tên tạm | Race tạo tệp | `mkstemp`, `O_EXCL` hoặc cơ chế sinh ID riêng |
| Crash giữa lúc ghi | File không hoàn chỉnh | Tạo tệp tạm rồi công bố bằng rename/replace khi phù hợp |
| Ghi đã xong nhưng mất điện | Buffer/cache chưa được đồng bộ | Chính sách fsync tệp/thư mục và kiểm tra lỗi |
| Tệp rất lớn | Hết RAM hoặc đầy đĩa | Stream, hạn mức và xử lý ENOSPC |
| Một request quên đóng FD | FD leak | Context manager/finally và kiểm thử lỗi |
| Hai writer cập nhật cùng report | Lost update | Versioning, lock hoặc transaction thích hợp |
| File xuất chứa dữ liệu nhạy cảm | Quyền quá rộng | Mode/ACL tối thiểu, cách ly người dùng, kiểm soát tải xuống |

### 25.3. Phân biệt hai kiểu đặt tên

**Kiểu A — mỗi yêu cầu có tên riêng** (`report-<ID>.csv`): dễ tránh ghi đè nếu ID duy nhất và thao tác tạo có kiểm tra tồn tại.

**Kiểu B — cập nhật `latest.csv`**: có thể dùng thay tên tệp được tạo hoàn chỉnh, nhưng người đọc mở tệp **trước hoặc sau rename** có thể thấy những phiên bản khác nhau; phải chấp nhận và ghi rõ chính sách versioning.

### 25.4. Khi nào nên dùng object storage thay vì filesystem nội bộ?

Nếu dịch vụ chạy trên nhiều máy hoặc cần chia sẻ file lớn, object storage có thể cung cấp **API đặt object theo key**, tính bền vững và điều kiện cập nhật theo hợp đồng dịch vụ. Tuy nhiên object key không đồng nhất với POSIX path, và những thao tác như rename/append có thể không tồn tại hoặc có ngữ nghĩa khác.

Không được bê nguyên mô hình `rename` trong filesystem cục bộ để suy rằng object storage hỗ trợ một phép đổi tên nguyên tử giống hệt.

## 26. Những ngộ nhận cần loại bỏ

| Ngộ nhận | Vì sao không đúng | Cách nghĩ chuẩn |
|---|---|---|
| “File là đường dẫn.” | Đường dẫn chỉ là cách tra tên | Tách tên, đối tượng, lần mở |
| “Hai tên khác nhau luôn là hai tệp khác nhau.” | Hard link có thể trỏ cùng inode | So sánh theo nhận diện đối tượng trong phạm vi hợp lệ |
| “Symlink giống hard link.” | Symlink lưu đường dẫn đích riêng | Hiểu cách phân giải symlink |
| “Đường dẫn tuyệt đối giống nhau trên mọi tiến trình.” | Namespace/mount và OS khác nhau | Gắn đường dẫn với môi trường giải |
| “`..` chỉ là chuỗi có thể xóa tùy ý.” | Symlink/mount có thể đổi kết quả | Phân biệt normalize và resolve |
| “Mở file trả số inode.” | POSIX open trả FD theo tiến trình | FD → OFD → file object |
| “FD 3 luôn là log của ứng dụng.” | Số FD có thể tái sử dụng | Quản lý đời và sở hữu |
| “Hai lần open cùng tên chia offset.” | Thường tạo OFD riêng | Phân biệt open với dup/fork |
| “Dup tạo copy độc lập của offset.” | Dup chia sẻ OFD | Đọc một FD có thể đẩy offset cho FD kia |
| “`close` xóa file.” | Close đóng FD, không xóa tên | `unlink` tác động tới mục tên |
| “`unlink` luôn xóa dữ liệu ngay.” | FD/hard link còn có thể tham chiếu | Phân biệt link count và open refs |
| “Mọi FD đều seek được.” | Pipe/socket không có offset seek kiểu regular file | Kiểm tra loại tài nguyên |
| “`read(n)` luôn trả đủ n byte.” | Có thể short read/EOF | Lặp theo hợp đồng giao thức |
| “`write(n)` luôn ghi đủ n byte.” | Có thể partial write/lỗi | Xử lý số byte ghi thực |
| “`flush` nghĩa là an toàn khi mất điện.” | Flush thường chỉ ở tầng runtime | Hiểu fsync và metadata |
| “Rename atomic nghĩa là durable.” | Bảo đảm tên khác độ bền đĩa | Phân biệt atomicity/durability |
| “O_APPEND biến mọi log record thành nguyên tử.” | Record có thể nhiều write, filesystem khác nhau | Thiết kế writer/giao thức |
| “Quyền ghi file quyết định duy nhất việc xóa tên.” | Quyền thư mục cha, sticky bit và chính sách khác | Hiểu quyền trên directory |
| “`stat(path)` luôn mô tả chính đối tượng đã open.” | Tên có thể đổi giữa hai lần gọi | Dùng `fstat(fd)` khi cần giữ cùng đối tượng |
| “`ctime` là ngày tạo trên POSIX.” | Thường là thời điểm metadata thay đổi | Xem trường creation/birth riêng |
| “Chỉ cần kiểm tra prefix để khóa thư mục.” | Path traversal/symlink/TOCTOU | Ràng buộc tên, dirfd và API phân giải |
| “`O_NOFOLLOW` bảo vệ mọi thành phần của đường dẫn.” | Thường chỉ cản symlink cuối | Xử lý intermediate components riêng |
| “Tạo tên tạm bằng timestamp là đủ an toàn.” | Có thể đụng độ/race | API tạo tệp tạm nguyên tử |
| “Có FD là có quyền làm mọi thao tác.” | Access mode, loại đối tượng, policy còn giới hạn | Dùng đúng quyền/loại |
| “File lớn bằng 1 GiB chắc chắn chiếm 1 GiB đĩa.” | Sparse/compression/dedup | Phân biệt logic size và physical usage |
| “Có file API nghĩa là có transaction.” | Không tự có isolation/rollback | Dùng DB/protocol phù hợp |
| “Một path chứa file là nơi file thật trên SSD.” | Cache/VFS/mount/memory FS có thể khác | Hiểu tầng trừu tượng |

## 27. Quy trình thiết kế chức năng làm việc với tệp và tài nguyên

Khi triển khai một chức năng **đọc cấu hình, ghi nhật ký, nhận upload hoặc tạo báo cáo**, hãy trả lời theo thứ tự:

**Bước 1 — Xác định loại tài nguyên.** Đó là regular file, thư mục, socket, pipe, thiết bị, object storage hay dữ liệu CSDL? Không áp dụng `lseek` hoặc ngữ nghĩa rename của regular file cho socket/object storage mà không có hợp đồng.

**Bước 2 — Xác định nguồn tên.** Đường dẫn đến từ cấu hình **đáng tin**, tên do ứng dụng sinh hay dữ liệu người dùng nhập? Nếu không tin cậy, cần đặt **ranh giới namespace và validation**.

**Bước 3 — Xác định thư mục cơ sở.** Tránh phụ thuộc CWD thay đổi bất ngờ. Nếu là chức năng nhạy cảm, cân nhắc dùng **dirfd** hoặc API theo capability thay vì chỉ nối chuỗi.

**Bước 4 — Chọn thao tác và chế độ mở.** Đọc, tạo mới, ghi đè, append hay mở hai chiều? Phân biệt `O_CREAT|O_EXCL`, `O_TRUNC` và `O_APPEND` theo yêu cầu chính xác.

**Bước 5 — Chọn quyền tối thiểu.** Dùng tài khoản ứng dụng có quyền hạn phù hợp; không tạo file có quyền quá rộng, không cấp toàn quyền chỉ để “sửa nhanh lỗi permission”.

**Bước 6 — Quy định vòng đời.** Thành phần nào sở hữu FD? Ai chịu trách nhiệm `close`? FD có được truyền cho tiến trình con không? Khi ngoại lệ, cleanup có chạy không?

**Bước 7 — Xác định ngữ nghĩa I/O.** Có phải đọc **đúng N byte** hay đọc tới EOF? Kết quả có thể partial không? Có cần `seek` hoặc `pread`? Có dùng buffer text/binary?

**Bước 8 — Quy định đồng thời.** Có nhiều reader/writer không? Có phiên bản tệp, locking, atomic creation, append semantics, transaction hay protocol tránh lost update không?

**Bước 9 — Phân biệt tính nguyên tử và độ bền.** Có cần tránh file nửa chừng khi công bố? Có cần bền vững sau mất điện? Khi nào cần `flush`, `fsync`, rename và đồng bộ metadata thư mục?

**Bước 10 — Xử lý các lỗi có ý nghĩa.** Tách không tồn tại, thiếu quyền, hết dung lượng/quota, lỗi kết nối, sai encoding, dữ liệu không hợp lệ và timeout. Không bắt mọi lỗi thành “file không tìm thấy”.

**Bước 11 — Kiểm thử cả ca biên.** Tệp rỗng, đường dẫn dài, symlink, không quyền, nhiều tiến trình, crash giữa chừng, dữ liệu lớn, input Unicode và thay thế tên khi FD đang mở.

**Bước 12 — Đo lường theo mục tiêu.** Phân tích số syscall, byte truy cập, cache, metadata operations, giới hạn FD và chi phí đồng bộ. Chọn file, DB hoặc object storage theo mẫu sử dụng.

### 27.1. Bảng lựa chọn nhanh

| Nhu cầu | Thiết kế nên cân nhắc |
|---|---|
| Đọc file cấu hình nhỏ | Context manager, encoding rõ, lỗi đọc phân loại |
| Đọc file nhị phân lớn | Stream theo block, giới hạn bộ nhớ, kiểm tra EOF |
| Tạo file với tên duy nhất | `O_CREAT|O_EXCL` hoặc API temp file an toàn |
| Công bố phiên bản file hoàn chỉnh | Tệp tạm cùng filesystem + replace, đồng bộ theo yêu cầu |
| Cập nhật bản ghi từ nhiều người dùng | CSDL/transaction hoặc giao thức đồng bộ rõ |
| Ghi log append từ nhiều nơi | Writer tập trung, định dạng record, xử lý rotation và durability |
| Chạy chương trình con | Quản lý stdin/stdout/stderr, chỉ kế thừa FD được phép |
| Mở file thuộc thư mục được phép | Tên giới hạn + dirfd + chống symlink phù hợp |
| Truyền byte qua mạng | Socket, framing, xử lý short read/write, timeout |
| Lưu tệp trên nhiều máy | Xem object storage/distributed filesystem và bảo đảm riêng |

### 27.2. Tư duy hợp đồng: dữ liệu vào, đầu ra, tác dụng phụ

Đối với một hàm `save_report(report_id, contents)`, cần trả lời:

- **Tiền điều kiện:** `report_id` hợp lệ? `contents` có giới hạn kích thước? Người gọi có quyền?
- **Tác dụng phụ:** tên nào được tạo/thay, dữ liệu nào được ghi, có thay metadata không?
- **Hậu điều kiện thành công:** tệp xuất có đủ nội dung và cách công bố như hợp đồng không?
- **Hậu điều kiện thất bại:** có giữ bản cũ không? Tệp tạm có thể còn không?
- **Đồng thời:** hai yêu cầu cùng ID được quyết định thế nào?
- **Durability:** “đã lưu” nghĩa là trong bộ nhớ kernel, qua `fsync`, hay đã commit ở hệ phân tán?
- **Nguồn sự thật:** metadata của báo cáo lưu trên DB hay filesystem? Hai nơi cập nhật có nhất quán không?

Nhìn `open/read/write` như những **thao tác có hợp đồng và hiệu ứng** sẽ hữu ích hơn việc coi chúng chỉ là cú pháp API.

## 28. Bài tập vận dụng

Các bài tập dùng mô hình **POSIX/Linux thông thường**, trừ khi đề chỉ rõ Windows hoặc Python. Nếu một hiện thực đặc biệt có ngữ nghĩa khác, hãy dựa trên phạm vi được nêu trong bài. Các ví dụ đều là **bài suy luận**, không yêu cầu truy cập file thật.

**Bài 1 — Tên hay đối tượng?** Vì sao `/data/report.txt` không phải bản thân đối tượng tệp? Nếu đổi tên thành `/data/report-old.txt`, dữ liệu có nhất thiết được sao chép sang một inode khác không?

**Bài 2 — Thư mục và đường dẫn.** Với cây:

~~~text
/home/minh/
├── docs/
│   └── lesson.txt
├── logs/
│   └── today.log
└── note.txt
~~~

và CWD=`/home/minh/docs`, hãy xác định đích của `../note.txt`, `./lesson.txt` và `../logs/today.log`.

**Bài 3 — CWD.** Cùng chuỗi `data.csv` có thể dẫn tới hai tệp khác nhau giữa hai lần chạy chương trình không? Hãy nêu hai ngữ cảnh.

**Bài 4 — Windows path.** Tại sao `C:report.txt` không nên được coi giống `C:\report.txt` trong cách diễn giải đường dẫn Win32?

**Bài 5 — Phần mở rộng.** Nếu một tệp có tên `photo.jpg` nhưng nội dung là văn bản UTF-8, hệ điều hành có buộc nó trở thành ảnh JPEG hợp lệ không?

**Bài 6 — Hard link.** Hai tên `a.txt` và `b.txt` cùng là hard link tới một tệp. Sau khi ghi `"new"` thông qua `b.txt`, đọc qua `a.txt` sẽ thấy gì? Sau khi `unlink("a.txt")`, tên `b.txt` có biến mất không?

**Bài 7 — Symlink.** `/app/current` là symlink có nội dung `releases/v2` và nằm trong `/app`. `/app/current/config.json` được giải tới đâu nếu các thư mục tồn tại?

**Bài 8 — Metadata symlink.** Cần xem thông tin của **chính symlink cuối** mà không theo đích, nên dùng `stat` hay `lstat` trong POSIX?

**Bài 9 — Mount.** Nếu `/mnt/archive` là một filesystem khác, `rename("/tmp/new","/mnt/archive/new")` có thể gặp lỗi gì? Vì sao không nên mô tả nó như một lần đổi tên nguyên tử trên cùng filesystem?

**Bài 10 — FD khác inode.** Một tiến trình mở `notes.txt` và nhận fd=3. FD=3 có phải số inode trên đĩa và có dùng làm ID toàn hệ thống được không?

**Bài 11 — Chế độ mở.** Muốn ghi đè tệp cũ từ đầu, bộ flag nào phù hợp hơn: `O_WRONLY|O_CREAT|O_TRUNC` hay `O_WRONLY|O_APPEND`? Nguy cơ chính của lựa chọn ghi đè là gì?

**Bài 12 — Tạo mới không ghi đè.** Muốn chỉ tạo `report.txt` khi tên chưa tồn tại, vì sao việc `exists(path)` rồi `open(path, O_CREAT)` có race? Cặp flag nào giải quyết bước kiểm tra–tạo phù hợp hơn?

**Bài 13 — Offset tuần tự.** File chứa chính xác `abcdefgh`, offset ban đầu 0. Đọc 3 byte rồi 2 byte từ một FD sẽ cho chuỗi gì và offset cuối bao nhiêu?

**Bài 14 — EOF.** Với một tệp thường đã đọc đến cuối, `read(fd, buffer, 100)` trả 0 có nghĩa trong file có một byte `0x00` ở cuối không? Giải thích.

**Bài 15 — Đọc ngắn.** Trên socket TCP, ứng dụng yêu cầu `recv(4096)` nhưng nhận 500 byte. Có thể kết luận kết nối đã đóng không? Ứng dụng nên làm gì nếu giao thức yêu cầu tổng 4096 byte?

**Bài 16 — Ghi ngắn.** Một lần `write(fd, payload, 1000)` trả đã ghi 600 byte. Nếu ứng dụng lập tức thử lại **đầy đủ 1000 byte**, lỗi logic nào có thể xuất hiện?

**Bài 17 — Hai lần open.** Mở hai lần độc lập cùng tệp chứa `abcdef`, tạo fd1 và fd2. Đọc 2 byte bằng fd1, rồi 2 byte bằng fd2. Trong điều kiện không ai khác thay đổi nội dung, kết quả mỗi lần là gì?

**Bài 18 — Dup.** Mở `abcdef` một lần thành fd1 rồi `dup(fd1)` thành fd2. Đọc 2 byte bằng fd1, rồi 2 byte bằng fd2. Kết quả khác Bài 17 thế nào?

**Bài 19 — Fork.** Sau `fork`, cha và con kế thừa FD từ cùng một lần open tệp thường. Vì sao đọc từ FD của cha có thể ảnh hưởng offset đọc sau đó của con?

**Bài 20 — Close-on-exec.** Nếu ứng dụng server mở một FD trỏ tới dữ liệu bí mật rồi chạy chương trình con, cờ `O_CLOEXEC` có vai trò gì? Nó có tự đóng FD khi `fork` không?

**Bài 21 — Close và tái sử dụng.** Vì sao ghi lại vào FD 3 sau khi đã `close(3)` là nguy hiểm nếu một luồng khác có thể vừa mở socket mới?

**Bài 22 — Standard streams.** Trong shell, `program < in.txt > out.txt 2> err.txt` liên hệ ba FD 0, 1, 2 với tài nguyên nào?

**Bài 23 — Pipe.** Vì sao `lseek` không dùng giống regular file trên pipe? Khi mọi đầu ghi pipe đều đóng và dữ liệu đã được đọc hết, đầu đọc có thể quan sát gì?

**Bài 24 — TCP stream.** Nếu một bên gọi `send` hai lần với `"ABC"` và `"DEF"`, bên nhận TCP có chắc nhận đúng hai lần `recv` với `"ABC"` rồi `"DEF"` không?

**Bài 25 — Text/binary.** Vì sao `tell()` trong file text Python không nên được hiểu tùy tiện là “số ký tự Unicode đã đọc”? Khi xử lý offset byte, nên chọn mode nào?

**Bài 26 — Quyền thư mục.** Người dùng có quyền đọc file nhưng không có quyền search/traverse trên một thư mục cha. Có thể chắc chắn mở file bằng đường dẫn tuyệt đối ấy thành công không?

**Bài 27 — Xóa tên.** Vì sao quyền ghi trên thư mục cha quan trọng đối với `unlink("file")`, ngay cả khi bản thân tệp có mode chỉ đọc?

**Bài 28 — `stat` và `fstat`.** Một tiến trình mở `/data/current` rồi tiến trình khác thay mục tên `current` bằng đối tượng mới. Lần `stat("/data/current")` và `fstat(fd)` có chắc mô tả cùng đối tượng không?

**Bài 29 — `ctime`.** Trên POSIX, tại sao không thể luôn diễn giải `st_ctime` là thời điểm tệp được tạo lần đầu?

**Bài 30 — Log rotation.** Ứng dụng đang ghi qua FD tới `app.log`. Tiến trình khác rename nó thành `app.log.1` rồi tạo `app.log` mới. Những lần ghi tiếp qua FD cũ thường đi đâu trên POSIX?

**Bài 31 — Unlink tệp đang mở.** Sau khi `unlink` đường dẫn cuối của một tệp, tại sao tiến trình còn FD hợp lệ vẫn có thể đọc tệp cũ?

**Bài 32 — Atomicity.** Khi mở trực tiếp `settings.json` bằng `"w"` rồi ghi nội dung mới, crash giữa chừng có thể tạo vấn đề gì? Viết thứ tự bước khái niệm để công bố tệp mới đầy đủ hơn.

**Bài 33 — Durability.** Phân biệt `file.flush()`, `os.fsync(fd)` và `os.replace(old,new)`. Nếu cần tăng bảo đảm metadata sau đổi tên tồn tại qua mất điện trên POSIX thích hợp, có thể còn cần thao tác nào?

**Bài 34 — `O_APPEND`.** Tại sao hai tiến trình cùng dùng `O_APPEND` chưa đủ để khẳng định mỗi **bản ghi log dài** là một thao tác nguyên tử?

**Bài 35 — Lỗi FD.** Phân biệt **EMFILE**, **ENFILE**, **ENOSPC** và **EDQUOT**. Một ứng dụng có hàng nghìn socket bị quên đóng sẽ dễ liên quan lỗi nào?

**Bài 36 — TOCTOU.** Một ứng dụng kiểm tra `path.startswith("/srv/uploads")` rồi mở file. Nêu hai cách có thể dẫn tới truy cập ngoài thư mục mong muốn và một hướng thiết kế tốt hơn.

**Bài 37 — Tên file không tin cậy.** Nếu ứng dụng chỉ cần tên dạng `ABC_123.txt` trong một thư mục cố định, tại sao nhận một **single filename** với allowlist và mở tương đối với dirfd thường dễ kiểm soát hơn chấp nhận đường dẫn con tùy ý?

**Bài 38 — Sparse file.** Một tệp có kích thước logic 2 GiB có nhất thiết sử dụng đủ 2 GiB dung lượng khối vật lý không? Nêu một cơ chế có thể gây khác biệt.

**Bài 39 — Database.** Vì sao `fsync` một file log không tự thay thế transaction, isolation và rollback của một database nhiều người dùng?

**Bài 40 — Thiết kế upload.** Một dịch vụ nhận file qua mạng rồi công bố ở tên chính thức. Hãy phác thảo các bước để giảm rủi ro path traversal, nội dung nửa chừng, rò rỉ FD và sai quyền. Nêu một giới hạn mà thiết kế ấy vẫn cần giải quyết thêm.

### Đáp án và lập luận đối chiếu

1. `/data/report.txt` là **chuỗi tên dùng tra cứu**; đối tượng dữ liệu và metadata do filesystem quản lý có thể được tham chiếu bằng hard link hoặc FD. Đổi tên trong cùng filesystem thông thường **thay mục tên**, không đòi sao chép nội dung sang inode khác.
2. Từ CWD=`/home/minh/docs`: `../note.txt` → **`/home/minh/note.txt`**; `./lesson.txt` → **`/home/minh/docs/lesson.txt`**; `../logs/today.log` → **`/home/minh/logs/today.log`**.
3. **Có.** Với CWD=`/srv/app`, `data.csv` chỉ `/srv/app/data.csv`; với CWD=`/tmp`, nó chỉ `/tmp/data.csv`. Ngoài CWD, các mount/namespace hoặc thay đổi mục tên cũng có thể làm kết quả khác.
4. Trên Win32, **`C:report.txt`** có thể được diễn giải tương đối với **thư mục hiện hành của ổ C**, còn **`C:\report.txt`** là đường dẫn bắt đầu từ **gốc ổ C**. Không thể bỏ dấu phân cách rồi cho rằng nghĩa giống nhau.
5. **Không.** Phần mở rộng `.jpg` chỉ là **tên**; định dạng thực được xác định bởi **nội dung byte và quy tắc bộ giải mã ứng dụng**, không phải tên file tự biến byte thành JPEG hợp lệ.
6. Vì hai hard link cùng chỉ tới **một đối tượng dữ liệu**, nội dung mới ghi qua `b.txt` có thể đọc qua `a.txt` theo ngữ nghĩa lưu trữ/đồng bộ phù hợp. `unlink("a.txt")` xóa **một tên**, không tự xóa `b.txt`.
7. Nội dung symlink `releases/v2` được giải **tương đối với thư mục chứa symlink** `/app`, nên đích là **`/app/releases/v2/config.json`**.
8. Dùng **`lstat`** để lấy metadata của **chính symlink cuối**. `stat` thông thường theo symlink cuối rồi trả metadata của tệp đích.
9. Có thể lỗi **EXDEV**, vì nguồn và đích ở **khác filesystem**. Một thao tác rename trực tiếp không thể giả định có bảo đảm atomicity qua hai filesystem; copy rồi unlink là chuỗi thao tác riêng.
10. **Không.** FD=3 là chỉ số bảng **descriptor của tiến trình**, có thể được tái sử dụng và không phải số inode. Tiến trình khác có FD=3 nhưng có thể trỏ tài nguyên khác.
11. **`O_WRONLY|O_CREAT|O_TRUNC`** phù hợp khi chủ ý tạo hoặc ghi đè từ đầu. Nguy cơ là `O_TRUNC` làm nội dung cũ về **0 byte ngay khi mở thành công**, nên crash hoặc chọn sai tên có thể gây mất dữ liệu.
12. Giữa `exists(path)` và `open`, tiến trình khác có thể **tạo tên trước**; đó là TOCTOU. Sử dụng **`O_CREAT|O_EXCL`** cùng chế độ mở thích hợp giúp **kiểm tra tồn tại và tạo trong một thao tác mở** theo hợp đồng nền tảng.
13. Lần đầu trả **`abc`**, offset trở thành 3. Lần hai trả **`de`**, offset trở thành **5**.
14. **Không.** Trả 0 byte với yêu cầu đọc có kích thước dương từ regular file tại cuối nghĩa là **EOF**, không phải trong file có thêm byte NUL `0x00`. Nếu có byte NUL, nó là dữ liệu có giá trị 0 và vẫn tính là **một byte được đọc**.
15. **Không thể kết luận chỉ từ 500 byte**: TCP có thể trả dữ liệu đang sẵn có ít hơn yêu cầu khi kết nối vẫn mở. Nếu giao thức cần 4096 byte, ứng dụng **lặp recv**, cộng dồn byte, xử lý EOF, lỗi, timeout và giới hạn kích thước.
16. Có **600 byte đã được ghi**. Thử lại toàn bộ 1000 byte có thể **ghi trùng 600 byte đầu**, làm hỏng định dạng hoặc nhân đôi dữ liệu. Phải tiếp tục từ **vị trí còn thiếu** theo hợp đồng thao tác.
17. Hai `open` độc lập tạo **offset riêng**. Đọc bằng fd1 trả **`ab`**, offset fd1=2; đọc bằng fd2 cũng trả **`ab`**, offset fd2=2.
18. `dup` cho **hai FD cùng open file description**. Lần đầu trả **`ab`**, offset chung lên 2; lần hai bằng fd2 trả **`cd`**, offset chung lên 4.
19. Sau `fork`, những FD được kế thừa thường **trỏ tới cùng open file description** của cha. Vị trí đọc thuộc về OFD ấy, nên các lần đọc của cha/con có thể dùng **cùng offset đang tiến lên**; thứ tự phụ thuộc lịch thực thi.
20. `O_CLOEXEC` đặt **close-on-exec ngay khi FD được tạo**, nhằm tránh descriptor không chủ ý còn mở khi chương trình bị **thay bằng exec**. Nó **không tự đóng FD ngay khi fork**; fork thường kế thừa FD trước khi exec xử lý close-on-exec.
21. Kernel có thể **cấp lại số FD=3** cho socket mới. Mã giữ số 3 cũ rồi `write(3,...)` có thể ghi **vào socket khác** thay vì file trước đây. Đây là lỗi **use-after-close** ở mức descriptor.
22. **FD 0** đọc từ `in.txt`; **FD 1** ghi tới `out.txt`; **FD 2** ghi tới `err.txt`. Những FD đó không còn nhất thiết tham chiếu terminal.
23. Pipe là **luồng byte có bộ đệm**, không cung cấp truy cập ngẫu nhiên theo vị trí như regular file; `lseek` thường lỗi **ESPIPE**. Khi tất cả đầu ghi đã đóng và dữ liệu đệm đã hết, đầu đọc có thể nhận **EOF**, tức lần đọc yêu cầu dữ liệu trả 0 byte.
24. **Không chắc.** TCP là **byte stream**, không bảo toàn ranh giới giữa các lần `send`. Bên nhận có thể nhận `ABCDEF` một lần, nhận nhiều mảnh, hoặc kết hợp khác mà **thứ tự byte vẫn được giữ** theo TCP. Giao thức ứng dụng cần delimiter, độ dài hoặc framing thích hợp.
25. Stream text có **decoder, buffering và xử lý newline**; cookie của `tell()` không nên xem là đếm ký tự đơn thuần. Nếu cần offset byte chính xác, dùng **binary mode** và làm việc trên `bytes`.
26. **Không chắc, thường thất bại** nếu thiếu quyền **search/traverse** trên thành phần thư mục cha. Đủ quyền đọc bản thân tệp không thay thế quyền **đi qua đường dẫn** theo quy tắc filesystem.
27. `unlink` sửa **mục tên trong thư mục cha**, nên quyền viết/traverse thư mục và những cơ chế như **sticky bit** quan trọng. Quyền ghi **nội dung tệp** không phải điều kiện duy nhất quyết định xóa tên.
28. **Không chắc.** `stat("/data/current")` phân giải **tên hiện tại** có thể chỉ file mới; `fstat(fd)` mô tả **đối tượng FD đã giữ từ trước**, có thể là file cũ.
29. Trên POSIX, `ctime` thường là **thời điểm metadata/trạng thái inode thay đổi**, ví dụ chmod hoặc thay link count; không đồng nghĩa thời điểm tạo. Một số filesystem có trường **birth/creation time** riêng.
30. FD cũ thường vẫn tham chiếu **đối tượng file cũ**, hiện có thể mang tên `app.log.1`. Những lần ghi tiếp **qua FD cũ** có thể vào file đã bị rename; cần mở lại để chuyển sang file `app.log` mới.
31. `unlink` xóa **mục tên**, nhưng file còn được giữ bởi **open file description/FD** hợp lệ. Kernel có thể tiếp tục cho truy cập qua FD đến khi tài nguyên không còn tham chiếu cần thiết; tên cũ không mở mới được.
32. Mở `"w"` có thể **truncate file cũ**, nên crash giữa chừng khiến file trống hoặc chứa nội dung mới chưa hoàn chỉnh. Một thiết kế là **tạo file tạm cùng filesystem → ghi đủ → flush/fsync nếu cần → replace/rename tên chính thức → đồng bộ metadata thư mục theo yêu cầu**.
33. `flush` đẩy **buffer runtime**; `fsync` yêu cầu **đồng bộ tệp với tầng lưu trữ** theo hợp đồng; `replace` thay **mục tên**, không tự bảo đảm dữ liệu durable. Trên POSIX/filesystem phù hợp có thể cần **mở FD thư mục cha và fsync thư mục** để tăng bảo đảm tên mới bền vững.
34. `O_APPEND` hỗ trợ **đặt vị trí ghi cuối tệp cùng thao tác ghi** theo ngữ nghĩa nền tảng. Một record lớn có thể được phát qua **nhiều write**, nên các tiến trình có thể xen kẽ các đoạn record; filesystem mạng có thể có giới hạn riêng. Dùng **writer/giao thức log phù hợp**.
35. **EMFILE:** hết FD theo giới hạn tiến trình. **ENFILE:** giới hạn tài nguyên file mở cấp hệ thống. **ENOSPC:** hết không gian lưu trữ. **EDQUOT:** vượt quota. Quên đóng socket dễ gây **EMFILE** trước, dù nguyên nhân chính xác phải xem trạng thái và giới hạn hệ thống.
36. Thứ nhất **prefix giả** như `/srv/uploads-private`; thứ hai `..` hoặc **symlink thay đổi giữa check/use**. Cách tốt hơn: nhận **tên đơn có allowlist**, mở **tương đối với dirfd tin cậy**, dùng hạn chế symlink/loại file phù hợp, đồng thời chạy với quyền tối thiểu.
37. Single filename giới hạn tránh **traversal qua nhiều thành phần và `..`**. Khi dùng dirfd tin cậy, thao tác không phụ thuộc CWD; `O_NOFOLLOW` và `fstat` có thể ràng buộc đối tượng cuối. Dù vậy vẫn phải kiểm soát **quyền thư mục, nội dung và dữ liệu đổi đồng thời**.
38. **Không nhất thiết.** Sparse file có những khoảng logic chưa được cấp phát khối; filesystem còn có thể **nén hoặc dedup**. Kích thước logic `st_size` không luôn bằng byte đã cấp phát vật lý.
39. `fsync` giúp đồng bộ dữ liệu/tệp; nó không tự quy định **isolation, thứ tự commit, rollback, khóa nhiều bản ghi hay phục hồi trạng thái nghiệp vụ**. Database cần giao thức transaction/WAL hoặc cơ chế khác cho các bảo đảm ấy.
40. Một luồng thiết kế: **xác thực và cấp ID do server tạo → mở thư mục lưu với quyền hạn chế → tạo tệp tạm an toàn → stream byte theo khối và giới hạn kích thước → kiểm tra định dạng/quyền → flush/fsync nếu cần → công bố bằng rename/replace hoặc giao thức lưu trữ phù hợp → cleanup/close mọi nhánh lỗi → trả metadata/ID**. Vẫn cần giải quyết **nhiều writer cạnh tranh, đồng bộ metadata DB với file, khả năng phục hồi sau crash và quản lý dữ liệu nhạy cảm** theo yêu cầu sản phẩm.

## 29. Checklist tự đánh giá

- [ ] Tôi phân biệt được **tên file, đường dẫn, đối tượng file, lần mở và FD**.
- [ ] Tôi hiểu **regular file** thường có nội dung là dãy byte; encoding thuộc lớp diễn giải.
- [ ] Tôi mô tả được vai trò **directory entries** trong không gian tên.
- [ ] Tôi phân biệt đường dẫn **tuyệt đối/tương đối**, CWD, `.` và `..`.
- [ ] Tôi biết đường dẫn POSIX và Windows có những quy tắc khác nhau.
- [ ] Tôi hiểu **normalize chuỗi** không luôn bằng **resolve đường dẫn thật**.
- [ ] Tôi biết **hard link** và **symlink** khác nhau về quan hệ với đối tượng đích.
- [ ] Tôi giải thích được một tên bị unlink mà FD cũ vẫn dùng được trong POSIX.
- [ ] Tôi hiểu **mount point, namespace và VFS** làm thay đổi ngữ cảnh phân giải.
- [ ] Tôi biết FD là **số nguyên theo tiến trình** trong POSIX, không phải số inode.
- [ ] Tôi phân biệt **FD** với **open file description** và **file offset**.
- [ ] Tôi suy luận đúng offset **độc lập sau hai lần open** và **chia sẻ sau dup/fork**.
- [ ] Tôi hiểu `O_RDONLY`, `O_WRONLY`, `O_RDWR`, `O_CREAT`, `O_EXCL`, `O_TRUNC` và `O_APPEND`.
- [ ] Tôi có thể viết một vòng lặp xử lý **partial read/write** và EOF đúng ngữ nghĩa.
- [ ] Tôi biết `lseek` không áp dụng giống nhau cho **tệp thường, pipe và socket**.
- [ ] Tôi hiểu **fd 0/1/2** và chuyển hướng stdin/stdout/stderr.
- [ ] Tôi biết socket có thể là FD nhưng TCP là **byte stream**, không bảo tồn message boundaries.
- [ ] Tôi phân biệt **file object Python**, **buffering**, **text mode**, **binary mode** và FD kernel.
- [ ] Tôi biết `flush` không tự đồng nghĩa **fsync/durability**.
- [ ] Tôi giải thích được quyền `r/w/x` của file **khác quyền của thư mục**.
- [ ] Tôi biết `umask`, ACL và quyền kernel có thể ảnh hưởng kết quả `open`.
- [ ] Tôi phân biệt `stat`, `lstat` và `fstat` khi symlink/tên thay đổi.
- [ ] Tôi phân biệt `rename`, `unlink` và `close`.
- [ ] Tôi biết vì sao **log rotation** có thể cần mở lại FD.
- [ ] Tôi phân biệt **atomic rename** với **đồng bộ bền vững sau mất điện**.
- [ ] Tôi biết cách dùng **tệp tạm và thao tác thay tên** để giảm file nửa chừng.
- [ ] Tôi phân loại được lỗi **ENOENT, EACCES, EMFILE, ENOSPC, EEXIST, EXDEV**.
- [ ] Tôi nhận ra rủi ro **TOCTOU, path traversal và symlink race**.
- [ ] Tôi biết **dirfd và descriptor-relative API** hỗ trợ kiểm soát namespace ra sao.
- [ ] Tôi quản lý đúng **vòng đời, close-on-exec, cleanup và tránh FD leak**.
- [ ] Tôi hiểu file API không tự bảo đảm **giao dịch CSDL hoặc đồng bộ liên máy**.
- [ ] Tôi biết phân tích **metadata, cache, sequential/random I/O và chi phí syscall**.
- [ ] Tôi có thể thiết kế chức năng upload/xuất báo cáo với **quyền tối thiểu, giới hạn tài nguyên và kế hoạch lỗi**.

**Điểm cốt lõi:** một **đường dẫn** là cách tìm một đối tượng theo **không gian tên**, còn **file descriptor** là cách một tiến trình tham chiếu **tài nguyên đã mở**. Hệ điều hành tách biệt tên, đối tượng dữ liệu, open file description và bảng FD để quản lý **quyền, offset, vòng đời và chia sẻ**. Nhờ đó cùng API đọc/ghi có thể làm việc với file, pipe và socket; nhưng từng tài nguyên có **hợp đồng khác nhau** về EOF, seek, buffering, atomicity và lỗi. Khi thiết kế phần mềm thực tế, hãy bảo vệ việc **giải đường dẫn**, quản lý **sở hữu FD**, phân biệt **tính nguyên tử với độ bền dữ liệu**, và ghi rõ các điều kiện **đồng thời, quyền và giới hạn tài nguyên**. Đây là cơ sở để hiểu vì sao một thao tác `open/read/write/close` ngắn trong mã nguồn có thể liên quan sâu tới filesystem, kernel, bảo mật, mạng và cơ sở dữ liệu.
