# Truyền tệp và đồng bộ dữ liệu bằng rsync

`rsync` là công cụ sao chép và cập nhật dữ liệu giữa hai vị trí cục bộ hoặc giữa các máy. Nó đặc biệt hữu ích khi cần chạy lại cùng một tác vụ nhiều lần: so sánh nguồn với đích, truyền những tệp cần cập nhật và giữ các thuộc tính được yêu cầu. Tuy vậy, “đồng bộ” không tự có nghĩa là hai chiều, giữ lịch sử phiên bản hoặc xóa mọi tệp thừa.

Trong quản trị Ubuntu, có thể dùng `rsync` để đưa dữ liệu lên máy chủ, lấy dữ liệu về hoặc cập nhật một cây thư mục lưu trữ. Bài hướng dẫn cách đọc đúng chiều truyền, dự đoán cấu trúc đích và kiểm tra kế hoạch trước khi ghi. Phần thực hành dùng các thư mục tạm của tài khoản thường; không cần quyền root hoặc máy chủ từ xa.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết lệnh `rsync` với nguồn và đích rõ ràng.
- Giải thích tác dụng của dấu `/` cuối đường dẫn nguồn.
- Chọn các tùy chọn cơ bản như `-a`, `-n`, `-i` và `--stats`.
- Phân biệt cập nhật tệp với xóa tệp thừa bằng `--delete`.
- Truyền một chiều qua SSH với tài khoản và cổng kết nối phù hợp.
- Đọc mã thoát và kiểm chứng kết quả, thay vì chỉ dựa vào số dòng được in.
- Nhận biết giới hạn của so sánh mặc định, bảo toàn metadata và sao chép dữ liệu đang thay đổi.

## 1. Xác định nguồn, đích và chiều truyền

Dạng cơ bản:

```text
rsync [tuy_chon ...] -- NGUON DICH
```

Nguồn được đặt trước, đích đặt sau. Đọc thành một câu: “cập nhật đích từ nguồn theo các tùy chọn này”.

Ví dụ khái niệm:

```text
rsync -a -- /du-lieu/nguon/ /du-lieu/dich/
```

Đường dẫn trong ví dụ là chỗ giữ chỗ, cần thay bằng dữ liệu được giao thao tác. Bài thực hành sẽ tạo các đường dẫn thật trong thư mục tạm.

### Ba điều không tự xảy ra

- **Không tự đồng bộ hai chiều:** thay đổi ở đích không tự được gửi về nguồn.
- **Không tự giữ phiên bản cũ:** một tệp đích có thể được cập nhật bằng nội dung nguồn; không có lịch sử phục hồi nếu bạn chưa thiết kế nó.
- **Không mặc định bỏ tệp thừa ở đích:** cần tùy chọn xóa tương ứng nếu muốn phản chiếu phạm vi đang đồng bộ.

Chạy cùng lệnh nhiều lần là một cách cập nhật lặp lại, không phải cơ chế theo dõi thời gian thực. Nếu hai phía cùng có người chỉnh dữ liệu, `rsync` cũng không cung cấp một quy trình hợp nhất xung đột như công cụ quản lý phiên bản.

Trước khi viết tùy chọn, hãy trả lời: nguồn nào là dữ liệu có thẩm quyền, đích có dữ liệu riêng cần giữ không, và tác vụ có được phép xóa hay chỉ thêm/cập nhật. Các câu trả lời này quyết định cách đồng bộ.

### Kiểm tra công cụ

```bash
command -v rsync
rsync --version
rsync --help
```

Không giả định mọi ảnh Ubuntu tối giản đều có `rsync`. Nếu công cụ chưa có, cần cài bằng quy trình quản lý gói được áp dụng cho môi trường đó. Các ví dụ bên dưới giả định đã có phiên bản hỗ trợ các tùy chọn được dùng. Khi truyền qua remote shell, phía từ xa cũng cần chương trình `rsync` có thể được gọi.

## 2. Dấu / cuối nguồn quyết định cấp thư mục được chép

Đây là một trong những chi tiết quan trọng nhất của `rsync`. Giả sử `source` có nội dung:

```text
source/
├── notes.txt
└── docs/
    └── guide.txt
```

Giả sử thư mục `dest` đã tồn tại và đang rỗng.

| Lệnh khái niệm | Cấu trúc nội dung dưới dest |
|---|---|
| `rsync -a -- source dest/` | `dest/source/notes.txt`, `dest/source/docs/guide.txt` |
| `rsync -a -- source/ dest/` | `dest/notes.txt`, `dest/docs/guide.txt` |

Không có `/` cuối nguồn thư mục: mang tên thư mục nguồn vào cây chuyển. Có `/` cuối nguồn: chuyển nội dung của thư mục đó vào đích. Quy tắc này và các trường hợp đổi tên đích được trình bày trong [hướng dẫn rsync chính thức](https://rsync.samba.org/ftp/rsync/rsync.1).

Trong các ví dụ của bài, ta luôn tạo đích trước và viết đích như một thư mục để tránh mơ hồ giữa sao chép vào thư mục với đặt tên mới cho một đối tượng. Nếu dùng một đích chưa tồn tại hoặc sao chép đúng một mục, phải xem thêm quy tắc tạo tên đích, không suy rộng mọi trường hợp từ bảng trên.

### Không thay source/ bằng source/* theo thói quen

Với `source/*`, Bash có thể khai triển mẫu thành danh sách các tên trước khi `rsync` chạy. Các tên ẩn bắt đầu bằng dấu chấm thường bị mẫu `*` bỏ qua; một thư mục rỗng cũng có thể gây tình huống không khớp. Phạm vi `--delete` còn phụ thuộc thư mục mà `rsync` được yêu cầu đồng bộ.

Với `source/`, chính `rsync` duyệt nội dung thư mục theo chế độ và bộ lọc đã chọn, bao gồm các tên ẩn thông thường nếu không loại trừ chúng. Khi mục tiêu là chuyển cả nội dung cây, chỉ định thư mục nguồn thường thể hiện đúng ý định hơn đưa một glob vào thay thế.

Dấu nháy cũng quan trọng:

```bash
rsync -a -- "$thu_muc_nguon/" "$thu_muc_dich/"
```

Cách viết trên bảo toàn đường dẫn có khoảng trắng. Nó giả định hai biến đã chứa đúng đường dẫn bạn muốn dùng; dấu nháy không xác minh biến có giá trị đúng hay ngăn việc chọn nhầm nguồn, đích.

## 3. Các tùy chọn cơ bản và giới hạn của archive mode

| Tùy chọn | Tác dụng chính |
|---|---|
| `-a`, `--archive` | Sao chép đệ quy cùng tập thuộc tính thường dùng của chế độ archive |
| `-n`, `--dry-run` | Lập kế hoạch thử, không thực hiện các cập nhật dữ liệu đã dự kiến |
| `-i`, `--itemize-changes` | In thông tin các thay đổi dự kiến hoặc được thực hiện |
| `-v`, `--verbose` | Tăng thông tin trình bày |
| `--stats` | In thống kê của lượt chạy |
| `-c`, `--checksum` | Thay cách quyết định tệp cần cập nhật bằng phép so sánh checksum tương ứng |
| `--delete` | Xóa các mục thừa ở phía nhận trong phạm vi thư mục được đồng bộ |

Tùy chọn ngắn có thể gộp, ví dụ `-ani` là `-a -n -i`. Cách viết gộp không thay đổi ý nghĩa nguồn và đích.

### 3.1. Archive giữ những gì?

`-a` tương đương tập `-rlptgoD`: đệ quy, giữ symlink như liên kết, quyền, thời gian sửa đổi, nhóm, chủ sở hữu và xử lý các loại tệp đặc biệt tương ứng. Việc giữ được một thuộc tính còn phụ thuộc quyền tài khoản, khả năng của hệ thống tệp và cấu hình hai phía.

`-a` không bao gồm mọi loại metadata. Các quan hệ hard link cần `-H`, ACL cần `-A`, extended attributes cần `-X` khi chúng thực sự thuộc yêu cầu và được môi trường hỗ trợ. Không chọn thêm chỉ để làm một chuỗi tùy chọn trông đầy đủ hơn. Phần định nghĩa archive được nêu trong [trang hướng dẫn rsync của Ubuntu](https://manpages.ubuntu.com/manpages/resolute/man1/rsync.1.html).

Trong bài thực hành, mọi tệp thường do cùng tài khoản tạo và nằm trong thư mục tạm. Nếu chuyển dữ liệu hệ thống bằng tài khoản thường, không mặc định chủ sở hữu và nhóm từ nguồn sẽ được khôi phục nguyên vẹn. Một số hệ thống tệp đích cũng không biểu diễn quyền Linux như hệ thống tệp nguồn.

### 3.2. Symlink và hard link không phải bản sao cùng nghĩa

Theo archive mode, symlink được sao chép dưới dạng symlink; `rsync` không mặc định lấy nội dung đích của mọi liên kết ấy. Một symlink tương đối có thể tiếp tục hoạt động nếu cấu trúc cần thiết được giữ; một symlink tuyệt đối vẫn có thể trỏ tới đường dẫn của môi trường cũ.

Nếu nguồn có hai tên hard link tới cùng dữ liệu nhưng không yêu cầu giữ quan hệ bằng `-H`, đích có thể có hai đối tượng độc lập. Vì vậy, “đọc thấy cùng nội dung” chưa đủ chứng minh quan hệ metadata cũng được giữ đúng.

Không dùng `--copy-links` chỉ để làm symlink hỏng biến mất khỏi kết quả mong đợi. Lựa chọn theo symlink làm thay đổi tập dữ liệu thực sự được đọc và truyền, có thể vượt ra ngoài cây bạn đang hình dung.

## 4. Chạy thử và đọc kế hoạch trước khi ghi

Mẫu lệnh quan sát cho hai thư mục đã xác định:

```bash
rsync -ani --stats -- "$thu_muc_nguon/" "$thu_muc_dich/"
```

Chỉ bỏ `-n` sau khi xem kết quả và xác nhận cấu trúc đích đúng ý định:

```bash
rsync -ai --stats -- "$thu_muc_nguon/" "$thu_muc_dich/"
```

Giữa hai câu lệnh, cần giữ nguyên nguồn, đích và các tùy chọn còn lại. Nếu trong lúc chuyển từ chạy thử sang chạy thật bạn còn đổi dấu `/`, bộ lọc hoặc thêm `--delete`, kế hoạch trước đó không còn mô tả đầy đủ tác vụ mới.

### 4.1. Nhận biết các dòng thay đổi

Itemized output thường có một chuỗi ký hiệu cùng tên tương đối trong cây chuyển. Ví dụ minh họa:

```text
>f+++++++++ notes.txt
cd+++++++++ docs/
*deleting   old.txt
```

Không cần học thuộc mọi vị trí ngay từ đầu. Trước hết phân biệt:

- Một tệp mới hoặc tệp cần truyền.
- Một thư mục mới hoặc metadata cần cập nhật.
- Một yêu cầu xóa ở đích.

Dòng `*deleting` trong dry-run là dự kiến, chưa phải bằng chứng tệp đã bị xóa. Với kết nối và hướng truyền khác nhau, một số ký hiệu có thể khác; đọc tên và loại thay đổi trong ngữ cảnh của lệnh hiện tại.

### 4.2. Dry-run không phải ảnh chụp giao dịch

Chạy thử vẫn cần duyệt dữ liệu, kiểm tra đường dẫn và có thể cần kết nối SSH. Nó không chứng minh rằng lần chạy thật chắc chắn còn cùng dữ liệu, cùng dung lượng trống hoặc cùng quyền ở thời điểm ghi.

Nguồn có thể bị sửa sau khi chạy thử. Đích cũng có thể có dữ liệu mới. Nếu có thay đổi đáng kể xen giữa, chạy thử lại đúng lệnh sẽ thực hiện. Thống kê byte của dry-run không đại diện cho lưu lượng của lần truyền thật, vì dữ liệu tệp chưa được gửi theo cùng cách.

Một lượt `rsync` cũng không tự tạo giao dịch nguyên tử cho cả cây thư mục. Trong quá trình chạy, có thể có tệp đã cập nhật và tệp chưa cập nhật. Nếu người dùng khác hoặc một ứng dụng cần một bộ dữ liệu nhất quán, cần cách chuẩn bị và công bố dữ liệu phù hợp bên ngoài thao tác sao chép.

## 5. Chọn tệp cần truyền: thời gian, kích thước và checksum

Theo cách kiểm tra nhanh thông thường, `rsync` dựa vào kích thước và thời gian sửa đổi để quyết định một tệp đích có cần cập nhật dữ liệu không. Giữ thời gian bằng `-a` giúp lần sau nhận diện các tệp đã phù hợp mà không nhất thiết truyền lại nội dung.

Điều đó tạo ra hai điều cần tách:

1. **Có cần truyền tệp này không?** Đây là bước so sánh trước truyền.
2. **Nếu truyền, cần gửi bao nhiêu dữ liệu?** Đây là câu hỏi về cơ chế truyền và điều kiện của lượt chạy.

Một thay đổi nhỏ trong tệp không đồng nghĩa mọi trường hợp chỉ truyền đúng số byte vừa gõ. Với truyền từ xa, thuật toán delta có thể tận dụng dữ liệu đã có ở đích. Với sao chép cục bộ, whole-file transfer thường là mặc định. Cấu trúc dữ liệu, tùy chọn và phiên bản cũng ảnh hưởng hiệu quả.

### Khi nào cân nhắc --checksum?

Nếu nghi dữ liệu khác nhau dù kích thước và mtime giống nhau, có thể chạy thử với checksum:

```bash
rsync -anic -- "$thu_muc_nguon/" "$thu_muc_dich/"
```

`-c` yêu cầu đọc nội dung để tính phép so sánh tương ứng, nên có thể tăng đáng kể I/O và thời gian trên cây lớn. Không coi nó là tùy chọn miễn phí phải thêm vào mọi lệnh.

Phép checksum để chọn cập nhật khác với kiểm tra khi truyền. Nó cũng không tự chứng minh nguồn là bản đúng về nghiệp vụ, không thay thế xác thực nguồn dữ liệu hoặc chữ ký của một gói phát hành. Các cơ chế so sánh và truyền được phân biệt trong [hướng dẫn rsync trên Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/rsync.1.html).

Để kiểm chứng một lần thực hành nhỏ, có thể vừa đọc nội dung đích, vừa chạy lại lệnh thử cùng chính sách. Nếu yêu cầu là kiểm chứng nội dung sâu hơn, chọn checksum hoặc công cụ so sánh phù hợp; chỉ thấy một lượt chạy không có tệp mới chưa đủ cho mọi loại kiểm chứng.

## 6. --delete: cập nhật đích thành bản phản chiếu có điều kiện

Nếu nguồn không còn `old.txt` nhưng đích vẫn còn, lệnh sao chép thông thường không mặc định xóa `old.txt`. Thêm `--delete` yêu cầu loại bỏ các mục thừa ở phía nhận trong các thư mục đang được đồng bộ.

```bash
rsync -ani --delete -- "$thu_muc_nguon/" "$thu_muc_dich/"
```

Chạy thử đặc biệt hữu ích ở đây: đọc từng dòng xóa và xác nhận tệp đó đúng là dữ liệu thừa trong phạm vi được phép phản chiếu. Sau khi đúng kế hoạch, câu lệnh thật bỏ `-n` và giữ phần còn lại.

### 6.1. Xóa phía nào?

```text
NGUỒN ── chính sách đồng bộ ──> ĐÍCH
                                ↑
                    --delete xử lý mục thừa ở đây
```

Nếu đảo nguồn và đích, bạn đảo cả nơi dữ liệu được cập nhật và nơi có thể bị xóa. Trước khi chạy, hãy đọc đầy đủ hai đường dẫn; không dựa vào một biến có tên gợi nhớ nhưng chưa kiểm tra giá trị.

`--delete` không phải `--remove-source-files`. Tùy chọn sau liên quan bỏ tệp ở phía gửi khi đáp ứng điều kiện riêng và không dùng trong bài này. Không thêm nó khi mục tiêu là giữ nguyên dữ liệu nguồn.

### 6.2. Nguồn trống hợp lệ khác với nguồn bị thiếu

Nếu bạn chọn nhầm một thư mục nguồn vẫn tồn tại nhưng đang trống, phản chiếu có thể yêu cầu xóa nhiều dữ liệu ở đích. Điều này đặc biệt đáng chú ý khi nguồn đáng lẽ nằm trên một mount chưa được gắn: thư mục điểm mount còn đó không chứng minh dữ liệu đúng đã có.

Kiểm tra đường dẫn thực tế và trạng thái dữ liệu mong đợi trước. Không dùng các tùy chọn bỏ qua lỗi để ép một lượt có vấn đề vẫn tiếp tục xóa.

Một bản phản chiếu cũng phản chiếu những thay đổi không mong muốn ở nguồn. Nếu cần khôi phục phiên bản cũ sau ghi nhầm hoặc xóa nhầm, cần thêm thiết kế lịch sử, snapshot hoặc bản sao lưu độc lập. `rsync --delete` đơn lẻ không đáp ứng yêu cầu đó.

## 7. Loại trừ dữ liệu khỏi phạm vi đồng bộ

Ví dụ một cây nguồn có thư mục `cache` ở ngay gốc của phạm vi chuyển:

```bash
rsync -ani --exclude='/cache/' -- "$thu_muc_nguon/" "$thu_muc_dich/"
```

Dấu `/` đầu mẫu neo vào gốc cây chuyển của `rsync`, không phải gốc `/` của toàn máy. Dấu `/` cuối mẫu biểu thị thư mục. Các dấu nháy giữ mẫu khỏi bị shell bên ngoài diễn giải theo cách không mong muốn.

Một bộ lọc có thể làm đích không bao gồm toàn bộ nguồn, nên lúc đó không gọi kết quả là bản sao chính xác mọi dữ liệu. Phần bị loại cần được mô tả cùng chính sách đồng bộ.

Với exclude thông thường áp dụng hai phía, các mục bị exclude cũng thường được bảo vệ khỏi xóa bởi `--delete`. Thêm `--delete-excluded` hoặc dùng quy tắc có modifier riêng có thể thay đổi điều đó. Không thêm tùy chọn ấy nếu chưa chủ động muốn xóa dữ liệu loại trừ ở đích. Thứ tự quy tắc và gốc cây chuyển đều có ý nghĩa; tham khảo [hướng dẫn rsync, phần FILTER RULES](https://www.samba.org/ftp/rsync/rsync.1).

Khi bộ lọc phức tạp, trước hết dùng dry-run để quan sát tên nào được truyền hoặc bị bỏ. Một mẫu viết đúng cú pháp vẫn có thể chọn sai phạm vi nếu bạn đã đổi dấu `/` ở nguồn.

## 8. Truyền qua SSH

### 8.1. Dữ kiện cần có

Đối với truyền qua SSH, cần xác định:

- Máy từ xa và tài khoản đăng nhập đúng.
- Khả năng xác thực SSH và xác minh máy chủ theo quy trình đang dùng.
- `rsync` ở cả hai phía, với tùy chọn tương thích.
- Tài khoản gửi đọc được dữ liệu nguồn và tài khoản nhận ghi được đích.
- Đường dẫn nguồn, đích và chiều truyền được cho phép.

Các ví dụ dưới đây dùng `student@lab-server` và `/srv/lab-data` làm tên minh họa, không phải một máy chủ có sẵn để kết nối. Thay bằng môi trường được cấp trước khi thực hiện. Có thể luyện toàn bộ phần cốt lõi bằng sao chép cục bộ mà không cần máy từ xa.

### 8.2. Đẩy dữ liệu lên và kéo dữ liệu về

Đẩy từ máy đang dùng lên máy từ xa, chạy thử:

```text
rsync -ani -e ssh -- ./source/ student@lab-server:/srv/lab-data/
```

Kéo từ máy từ xa về một thư mục cục bộ đã chuẩn bị, chạy thử:

```text
rsync -ani -e ssh -- student@lab-server:/srv/lab-data/ ./received/
```

Trong cú pháp một dấu `:`, phần trước dấu ấy chọn máy từ xa, phần sau là đường dẫn được xử lý ở máy đó. Đường dẫn bắt đầu bằng `/` giúp thể hiện ý định tuyệt đối rõ hơn một đường dẫn phụ thuộc thư mục mặc định của phiên từ xa.

Đây là `rsync` qua SSH, không phải gọi `scp` hoặc SFTP ở bên dưới. SSH cung cấp kênh kết nối; các tiến trình rsync hai phía trao đổi dữ liệu của giao thức tương ứng.

Cú pháp có `host::module` hoặc `rsync://` là cơ chế truy cập daemon riêng. Không mặc định những dạng đó được mã hóa như SSH. Bài chỉ dùng `-e ssh` cho kết nối từ xa.

### 8.3. Cổng SSH và quyền của hai phía

Với cổng SSH minh họa `2222`:

```text
rsync -ani -e 'ssh -p 2222' -- ./source/ student@lab-server:/srv/lab-data/
```

`-p` nằm trong chuỗi lệnh SSH chỉ cổng kết nối. `rsync -p` ở cấp tùy chọn rsync lại liên quan bảo toàn quyền. Không nhầm hai lớp phân tích đối số. Cú pháp chọn cổng được mô tả trong [OpenSSH ssh(1)](https://man.openbsd.org/ssh.1).

Thêm `sudo` trước rsync cục bộ không làm tài khoản từ xa tự có quyền root. Khi đẩy lên, máy nhận vẫn mở đích bằng tài khoản và ngữ cảnh được thiết lập từ xa. Nếu bị từ chối ghi, kiểm tra quyền đích và tài khoản nhận; không tự đổi thành quyền rộng cho mọi người.

Đường dẫn từ xa có khoảng trắng hoặc ký tự đặc biệt còn liên quan cách đối số được chuyển qua remote shell và phiên bản rsync. Với môi trường thực hành đầu tiên, chọn đường dẫn đơn giản. Khi yêu cầu cần tên phức tạp, đọc cơ chế bảo vệ đối số của bản đang dùng và chạy thử trên đúng cặp máy.

## 9. Dữ liệu lớn, gián đoạn và tính nhất quán

Có thể dùng tùy chọn quan sát như `--info=progress2` nếu phiên bản hỗ trợ để xem tiến độ tổng. Số tiến độ giúp theo dõi tác vụ, không xác nhận mọi tệp đã hoàn tất thành công; cần mã thoát và phần lỗi cuối lượt chạy.

`--partial` hoặc `--partial-dir` giúp giữ dữ liệu truyền dở theo chính sách tương ứng để phục vụ lần chạy tiếp theo. Chạy lại một lệnh vẫn cần kiểm tra nguồn, đích và metadata; không hiểu đó là bảo đảm luôn tiếp tục chính xác từ một số byte cho mọi loại tệp. Không dùng `--inplace` chỉ để thử tăng tốc: cập nhật trực tiếp có thể để lại một tệp đang có ở trạng thái chưa đầy đủ khi gián đoạn, và có ảnh hưởng tới các tên hard link cùng inode.

Nén bằng `-z` có thể hữu ích trên một số kết nối và dữ liệu; tệp vốn đã nén có thể hưởng ít lợi ích, trong khi CPU vẫn phải làm việc. Chọn dựa trên loại dữ liệu và đo đạc thực tế thay vì ghép vào mọi lệnh mặc định.

Một cây dữ liệu đang được ứng dụng ghi không tự trở thành snapshot nhất quán chỉ vì rsync trả `0`. Ví dụ, hai tệp của cùng một cơ sở dữ liệu có thể được đọc ở hai thời điểm khác nhau. Với loại dữ liệu này, cần bản xuất, cơ chế backup hoặc snapshot được ứng dụng và hệ thống hỗ trợ.

Không xóa nguồn sau truyền chỉ vì đã thấy tệp xuất hiện ở đích. Nếu mục tiêu là di chuyển hoặc lưu trữ lâu dài, còn phải có tiêu chí kiểm chứng và khả năng khôi phục phù hợp với dữ liệu.

## 10. Thực hành cục bộ có thể kiểm chứng

### 10.1. Chuẩn bị

Trong Bash trên Ubuntu bằng tài khoản thường, tạo ba thư mục cùng cấp. `source` và `dest` tách biệt, không đặt đích bên trong nguồn.

```bash
if thu_muc_lab=$(mktemp -d); then
    mkdir -- "$thu_muc_lab/source" "$thu_muc_lab/dest" "$thu_muc_lab/wrapped"
    mkdir -- "$thu_muc_lab/source/docs"
    printf 'version=1\n' > "$thu_muc_lab/source/notes.txt"
    printf 'id,total\n1,100\n' > "$thu_muc_lab/source/report.csv"
    printf 'mode=lab\n' > "$thu_muc_lab/source/.settings"
    printf 'guide v1\n' > "$thu_muc_lab/source/docs/guide.txt"
    printf 'destination only\n' > "$thu_muc_lab/dest/only-local.txt"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu các thao tác chuẩn bị thành công. Giữ biến trong cùng phiên shell. Nguồn có bốn tệp thường, gồm một tên ẩn và một tệp trong thư mục con. Đích ban đầu có một tệp riêng tên `only-local.txt`.

### 10.2. Đề bài A: quan sát dấu / và dry-run

Chạy thử hai cách, chưa ghi dữ liệu:

```bash
rsync -ani -- "$thu_muc_lab/source/" "$thu_muc_lab/dest/"
rsync -ani -- "$thu_muc_lab/source" "$thu_muc_lab/wrapped/"
```

Dự đoán:

1. Lệnh đầu đặt `notes.txt` ngay dưới `dest` hay dưới `dest/source`?
2. Lệnh sau đặt tệp ở đâu dưới `wrapped`?
3. Tệp `.settings` có thuộc phạm vi nguồn không?
4. Sau dry-run, `wrapped` đã có bản sao nào chưa?

### 10.3. Đề bài B: truyền thật và chạy lại

```bash
rsync -ai --stats -- "$thu_muc_lab/source/" "$thu_muc_lab/dest/"
ma_rsync=$?
printf 'Ma lan truyen dau: %d\n' "$ma_rsync"

ls -la -- "$thu_muc_lab/dest"
cat -- "$thu_muc_lab/dest/notes.txt"
rsync -ani -- "$thu_muc_lab/source/" "$thu_muc_lab/dest/"
```

Chỉ tiếp tục nếu lần truyền thật thành công. Đếm số tệp thường theo đúng tập dữ liệu đã tạo, không đếm thư mục hoặc các mục `.` và `..`. `only-local.txt` có còn không? Lượt chạy thử tiếp theo có cần truyền lại nội dung bốn tệp nguồn nếu không có thay đổi xen giữa không?

### 10.4. Đề bài C: sửa nguồn và đồng bộ không xóa

Chủ động thay đổi đúng dữ liệu thực hành:

```bash
printf 'version=2-updated\n' > "$thu_muc_lab/source/notes.txt"
printf 'new data\n' > "$thu_muc_lab/source/new.txt"
rm -- "$thu_muc_lab/source/report.csv"

rsync -ani -- "$thu_muc_lab/source/" "$thu_muc_lab/dest/"
rsync -ai -- "$thu_muc_lab/source/" "$thu_muc_lab/dest/"
```

Đầu ra `notes.txt` mới dài khác bản cũ, giúp quan sát thay đổi mà không phụ thuộc một độ phân giải mtime rất nhỏ. Đối chiếu:

```bash
cat -- "$thu_muc_lab/dest/notes.txt"
ls -la -- "$thu_muc_lab/dest"
```

Đích có còn `report.csv` dù nguồn đã bỏ tên ấy không? Tổng số tệp thường ở nguồn và ở đích lúc này khác nhau ra sao?

### 10.5. Đề bài D: phản chiếu có xóa trong đúng thư mục lab

Trước hết in hai đường dẫn để đối chiếu, sau đó chạy thử:

```bash
printf 'Nguon: %s\nDich: %s\n' "$thu_muc_lab/source/" "$thu_muc_lab/dest/"
rsync -ani --delete -- "$thu_muc_lab/source/" "$thu_muc_lab/dest/"
```

Với đúng dữ kiện của bài, chỉ có hai tệp thường thừa cần bỏ ở đích: `only-local.txt` và `report.csv`. Có thể còn thông tin cập nhật metadata thư mục, nhưng không được có yêu cầu xóa một tệp nguồn đang có trong phạm vi.

Nếu danh sách đúng và hai đường dẫn vẫn thuộc thư mục tạm của bài, thực hiện cùng chính sách:

```bash
rsync -ai --delete -- "$thu_muc_lab/source/" "$thu_muc_lab/dest/"
ma_rsync=$?
printf 'Ma phan chieu: %d\n' "$ma_rsync"
```

Không chạy tiếp nếu bước thật báo lỗi. Khi thành công, kiểm tra nội dung và chạy thử lại có checksum:

```bash
cat -- "$thu_muc_lab/dest/notes.txt"
rsync -anic --delete -- "$thu_muc_lab/source/" "$thu_muc_lab/dest/"
```

Trong điều kiện dữ liệu không đổi, lượt cuối không nên có thêm yêu cầu truyền nội dung, tạo tên hoặc xóa tên. Nếu có thay đổi metadata, đọc rõ loại thay đổi; nếu thấy tệp cần truyền, xác định nguyên nhân thay vì gọi mọi dòng thông báo là cùng một hiện tượng.

## 11. Phần tự đối chiếu

| Giai đoạn | Kết quả theo đúng dữ liệu của bài |
|---|---|
| A, nguồn có `/` | `notes.txt` sẽ nằm trực tiếp trong `dest` khi truyền thật |
| A, nguồn không có `/` | Cây dự kiến là `wrapped/source/...`; vì chỉ dry-run nên `wrapped` vẫn rỗng |
| A, tên ẩn | `.settings` được đưa vào phạm vi do truyền cả thư mục, không dùng glob `*` để chọn nguồn |
| B | Bốn tệp nguồn có ở đích, `only-local.txt` vẫn còn; đích có năm tệp thường |
| B, chạy lại | Không cần truyền lại nội dung nếu dữ liệu và thuộc tính đã phù hợp, không có thay đổi xen giữa |
| C | Nguồn có bốn tệp: bỏ `report.csv` và thêm `new.txt`; đích có sáu tệp vì vẫn giữ hai tệp thừa |
| D | Hai tệp thừa bị bỏ; đích còn bốn tệp tương ứng nguồn trong phạm vi của bài |

Nội dung `notes.txt` sau C và D phải là `version=2-updated`. `.settings` và `docs/guide.txt` vẫn được giữ. Kết quả phản chiếu không tạo một bản lịch sử của `notes.txt` phiên bản 1; phần bị thay thế không còn được bài lưu ở một phiên bản riêng.

Các số thống kê byte truyền, đường dẫn ngẫu nhiên, UID, thời gian và biểu diễn itemized output có thể khác theo môi trường. Yêu cầu chính là đúng tập tên, đúng nội dung, đúng chiều cập nhật và đúng phạm vi xóa.

### Dọn dữ liệu đã tạo

Sau khi hoàn thành đúng các giai đoạn, nguồn và đích đều có bốn tệp; `wrapped` chưa nhận dữ liệu thật. Khi biến vẫn trỏ đúng thư mục tạm, dọn từng tên:

```bash
rm -- "$thu_muc_lab/source/notes.txt" "$thu_muc_lab/source/new.txt" "$thu_muc_lab/source/.settings" "$thu_muc_lab/source/docs/guide.txt"
rm -- "$thu_muc_lab/dest/notes.txt" "$thu_muc_lab/dest/new.txt" "$thu_muc_lab/dest/.settings" "$thu_muc_lab/dest/docs/guide.txt"
rmdir -- "$thu_muc_lab/source/docs" "$thu_muc_lab/dest/docs"
rmdir -- "$thu_muc_lab/source" "$thu_muc_lab/dest" "$thu_muc_lab/wrapped"
rmdir -- "$thu_muc_lab"
```

Nếu chưa hoàn thành một giai đoạn hoặc đã thử thêm dữ liệu, tập tên có thể khác. Kiểm tra các tên còn lại; `rmdir` không loại bỏ thư mục vẫn có dữ liệu. Không cần mở rộng thành lệnh xóa đệ quy để hoàn tất bài.

## 12. Mã thoát và chẩn đoán theo từng lớp

Lưu mã ngay sau `rsync`, trước khi một lệnh khác ghi đè `$?`:

```bash
rsync -ai -- "$thu_muc_nguon/" "$thu_muc_dich/"
ma_rsync=$?
printf 'Rsync status: %d\n' "$ma_rsync"
```

| Mã thường gặp | Ý nghĩa để bắt đầu kiểm tra |
|---|---|
| `0` | Lượt chạy hoàn tất thành công theo phạm vi và tùy chọn đã chọn |
| `1` | Lỗi cú pháp hoặc cách dùng |
| `11` | Lỗi I/O tệp |
| `12` | Lỗi luồng dữ liệu giao thức |
| `23` | Truyền không đầy đủ do lỗi |
| `24` | Truyền không đầy đủ vì một số nguồn biến mất trong lúc xử lý |
| `30` | Hết thời gian chờ trong trao đổi dữ liệu |

Đây là một phần các mã của `rsync`, không phải bảng đầy đủ mọi lỗi từ SSH hoặc chương trình được gọi bên ngoài. Tham khảo [rsync(1), phần EXIT VALUES](https://www.man7.org/linux/man-pages/man1/rsync.1.html).

Với lỗi quyền, xác định phía gửi không đọc được hay phía nhận không ghi được, và lỗi chỉ ở dữ liệu hay ở bước giữ metadata. Với lỗi mạng, kiểm tra kết nối và tài khoản SSH trước khi đổi tùy chọn sao chép. Với lỗi nguồn biến mất, xem tác vụ có đang chạy trên dữ liệu thay đổi liên tục không.

Mã `0` không chứng minh bạn đã chọn đúng thư mục nghiệp vụ; một lệnh đúng cú pháp nhưng đảo nguồn và đích vẫn có thể hoàn tất theo chính sách của nó. Vì thế, cách sử dụng đáng tin cậy là xác định chiều truyền, chạy thử đúng lệnh, kiểm tra kết quả thật và giữ lại chẩn đoán cần thiết cho lần chạy đó.
