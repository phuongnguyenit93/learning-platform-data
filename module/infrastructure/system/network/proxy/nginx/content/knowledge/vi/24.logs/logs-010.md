# Xoay vòng log, mở lại tệp và quản lý dung lượng

## 1. Vì sao phải xoay vòng log?

Trong chương **Nhật ký** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Phạm vi module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Nginx ghi access log và error log liên tục khi xử lý request. Nếu không có chính sách quản lý, file log sẽ tăng dần cho tới khi chiếm hết filesystem. Khi ổ đĩa đầy, Nginx có thể không ghi được log mới; các thành phần khác trên cùng filesystem cũng có thể không ghi được file tạm, cache, PID hoặc dữ liệu cần thiết để hoạt động.

**Log rotation** là quy trình định kỳ chuyển log hiện tại thành file lưu trữ, tạo file mới cho Nginx tiếp tục ghi và áp dụng chính sách nén, giữ lại hoặc xóa các bản cũ. Một chính sách tốt cần bảo đảm:

- Nginx tiếp tục ghi vào file hiện tại sau mỗi lần rotation.
- Log cũ vẫn đọc được để điều tra và kiểm toán.
- File cũ được nén hoặc chuyển tới nơi lưu trữ phù hợp.
- Số bản và thời gian lưu tuân theo yêu cầu vận hành.
- Dung lượng và inode không bị sử dụng hết.
- Quyền truy cập log vẫn đúng sau khi tạo file mới.
- Quá trình rotation không làm mất log ngoài khoảng rủi ro đã được đánh giá.

Nginx có thể mở lại log files bằng tín hiệu `USR1`. Trên Linux, công cụ `logrotate` thường thực hiện việc đổi tên file, tạo file mới và gửi tín hiệu này sau rotation. Với Nginx, đây là quy trình phù hợp hơn `copytruncate`.

Sau bài này, bạn có thể:

1. Giải thích vì sao file log đang mở không thể chỉ đổi tên là đủ.
2. Mô tả quy trình rename, create và reopen bằng `USR1`.
3. Cấu hình `logrotate` theo thời gian hoặc kích thước.
4. Chọn `rotate`, `compress`, `delaycompress`, `dateext`, `missingok` và `notifempty`.
5. Phân biệt rename/create với `copytruncate`.
6. Kiểm tra `postrotate`, `sharedscripts` và quyền filesystem.
7. Ước lượng dung lượng log theo lưu lượng request và retention.
8. Phát hiện disk-full, inode exhaustion và file đã xóa nhưng còn mở.
9. Quản lý log trong container và hệ thống centralized logging.
10. Kiểm thử rotation trên một Nginx instance lab độc lập.

## 2. Vòng đời của một log file

### 2.1. Nginx giữ file descriptor đang mở

Khi Nginx mở một access log hoặc error log, process giữ một file descriptor trỏ tới inode của file. Tên file trên filesystem chỉ là một đường dẫn tới inode đó.

Nếu một công cụ đổi tên file từ `access.log` thành `access.log.1`, file descriptor Nginx đang giữ vẫn trỏ tới inode cũ. Nginx có thể tiếp tục ghi vào file đã đổi tên. Việc tạo một file mới tên `access.log` không tự động chuyển file descriptor hiện tại sang file mới.

Đây là lý do rotation cần thông báo cho Nginx mở lại file.

### 2.2. Quy trình rename + create + reopen

```mermaid
sequenceDiagram
    participant R as logrotate
    participant FS as Filesystem
    participant M as Nginx master
    participant W as Nginx workers
    R->>FS: Rename access.log thành access.log.1
    R->>FS: Create access.log mới
    R->>M: Gửi USR1
    M->>FS: Mở lại log files và đặt owner theo worker user
    M->>FS: Đóng descriptor cũ của master
    M->>W: Yêu cầu reopen log files
    W->>FS: Mở access.log mới
    W->>FS: Đóng descriptor của inode cũ
    Note over R,FS: access.log.1 sẵn sàng nén/lưu trữ
```

Các bước:

1. Đổi tên file log đang hoạt động thành tên archive.
2. Tạo file mới với đúng owner, group và mode.
3. Gửi `USR1` tới Nginx master process.
4. Master mở lại log files, đặt owner theo user không đặc quyền của worker và đóng các descriptor cũ của master.
5. Master gửi yêu cầu để worker mở lại log files; worker mở đường dẫn hiện tại và đóng descriptor cũ.
6. File archive có thể được nén hoặc chuyển tới nơi lưu trữ.

Nginx ghi tài liệu chính thức rằng sau khi nhận `USR1`, master và worker mở lại log files; file cũ được đóng để có thể xử lý tiếp như nén hoặc lưu trữ.

### 2.3. Vì sao chỉ rename là chưa đủ?

Giả sử:

- Nginx đang ghi vào inode A qua `access.log`.
- Logrotate đổi tên đường dẫn thành `access.log.1`.
- Logrotate tạo `access.log` mới, inode B.
- Nginx vẫn giữ descriptor tới inode A.

Khi request tiếp tục tới, Nginx vẫn ghi vào inode A, tức file `access.log.1`. File `access.log` mới có thể vẫn rỗng. Khi đó log mới không đi vào file mà người vận hành mong đợi.

Sau khi gửi `USR1`, Nginx mở lại `access.log` và ghi vào inode B. Descriptor cũ tới inode A được đóng.

### 2.4. Không xóa file đang mở để giải phóng dung lượng

Nếu xóa `access.log.1` khi Nginx vẫn giữ descriptor tới inode cũ, tên file biến mất khỏi thư mục nhưng dữ liệu chưa được giải phóng. Dung lượng chỉ được trả lại khi descriptor cuối cùng đóng.

Trên Linux, có thể gặp trường hợp `df` báo filesystem gần đầy nhưng `du` không tìm thấy file lớn tương ứng. Nguyên nhân có thể là file đã bị unlink nhưng vẫn được process giữ mở.

Kiểm tra bằng:

```bash
sudo lsof +L1
```

Nếu phát hiện log đã xóa nhưng còn mở, xác định process giữ file và thực hiện reopen/close theo quy trình phù hợp. Không kill process tùy tiện khi chưa đánh giá ảnh hưởng dịch vụ.

## 3. Gửi tín hiệu reopen cho Nginx

### 3.1. USR1 là tín hiệu mở lại log

Nginx hỗ trợ tín hiệu `USR1` cho master process để mở lại log files. Trên Linux/POSIX, có thể gửi trực tiếp tới PID master:

```bash
sudo kill -USR1 "$(cat /run/nginx.pid)"
```

Đường dẫn PID là ví dụ. Kiểm tra directive `pid` trong cấu hình Nginx hoặc service unit để xác định đúng PID file. Không gửi tín hiệu tới worker PID khi mục tiêu là yêu cầu master điều phối reopen cho toàn bộ worker.

Có thể dùng command wrapper của Nginx:

```bash
sudo nginx -s reopen
```

Nếu chạy nhiều Nginx instance hoặc dùng file cấu hình riêng, chỉ rõ cấu hình tương ứng:

```bash
sudo nginx -c /etc/nginx/nginx.conf -s reopen
```

Wrapper phải đọc đúng cấu hình/PID file của instance cần reopen. Với nhiều instance, không dùng một lệnh mặc định rồi giả định nó gửi tín hiệu đúng master.

### 3.2. Phân biệt reopen với reload

| Hành động | Mục đích | Tác động |
| --- | --- | --- |
| `USR1` / `nginx -s reopen` | Mở lại log files | Worker tiếp tục hoạt động và chuyển sang file mới |
| `HUP` / `nginx -s reload` | Nạp lại cấu hình | Master kiểm tra cấu hình, tạo worker mới và graceful shutdown worker cũ |
| `QUIT` / `nginx -s quit` | Graceful shutdown | Dừng nhận kết nối mới và hoàn tất kết nối đang xử lý |
| `TERM` / `nginx -s stop` | Fast shutdown | Dừng nhanh, có thể ngắt kết nối đang xử lý |

Rotation thông thường chỉ cần reopen. Không reload cấu hình sau mỗi lần xoay log nếu không có thay đổi cấu hình.

### 3.3. Kiểm tra sau reopen

Sau khi rotation:

1. Kiểm tra file log mới đã được tạo.
2. Gửi một request thử.
3. Xác nhận request xuất hiện trong file mới.
4. Kiểm tra archive cũ không còn tăng kích thước.
5. Kiểm tra error log nếu reopen thất bại.
6. Xác nhận owner, group và mode của file mới.

Ví dụ:

```bash
ls -l /var/log/nginx/
stat /var/log/nginx/access.log
tail -n 5 /var/log/nginx/access.log
tail -n 20 /var/log/nginx/error.log
```

Không chỉ nhìn thấy file mới là đủ; phải xác nhận Nginx thực sự ghi vào file đó.

## 4. logrotate quản lý rotation như thế nào?

### 4.1. logrotate là công cụ của hệ điều hành

`logrotate` là công cụ phổ biến trên Linux để:

- Xoay file theo ngày, tuần, tháng hoặc khi vượt ngưỡng dung lượng.
- Giữ lại một số bản archive.
- Nén các bản cũ.
- Tạo file mới với mode, owner và group xác định.
- Chạy script trước/sau rotation.
- Ghi trạng thái để tránh xoay một file quá thường xuyên ngoài chính sách.

Nginx không tự chạy `logrotate`. Trên Linux, logrotate thường được gọi bởi cron hoặc `logrotate.timer` của systemd. Kiểm tra lịch chạy thực tế của distribution thay vì cài thêm một lịch trùng lặp.

### 4.2. File cấu hình logrotate

Cấu hình thường được đặt trong:

- `/etc/logrotate.conf`: chính sách chung.
- `/etc/logrotate.d/`: các file cấu hình riêng cho dịch vụ.

Ví dụ một file cấu hình riêng cho Nginx có thể là `/etc/logrotate.d/nginx`. Tên file chỉ là quy ước; điều quan trọng là file đó được cấu hình chính của logrotate include.

### 4.3. Cấu hình rotation cơ bản

Ví dụ:

```text
/var/log/nginx/*.log {
    daily
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    dateext
    create 0640 nginx adm
    sharedscripts
    postrotate
        if [ -s /run/nginx.pid ]; then
            kill -USR1 "$(cat /run/nginx.pid)"
        fi
    endscript
}
```

Ý nghĩa:

- `daily`: xét rotation theo chu kỳ ngày.
- `rotate 14`: giữ 14 bản archive; không có nghĩa tự động giữ đúng 14 ngày nếu lịch chạy hoặc điều kiện rotation thay đổi.
- `missingok`: không báo lỗi nếu file không tồn tại.
- `notifempty`: không xoay file rỗng.
- `compress`: nén archive, mặc định thường dùng gzip.
- `delaycompress`: hoãn nén archive mới nhất sang chu kỳ sau.
- `dateext`: dùng hậu tố ngày thay cho số thứ tự.
- `create 0640 nginx adm`: tạo file mới với mode, owner và group được chỉ định.
- `sharedscripts`: chạy `postrotate` một lần cho cả nhóm file trong stanza.
- `postrotate`: gửi `USR1` sau khi đổi tên và tạo file mới.

Thay `nginx`, `adm`, đường dẫn PID và thư mục log theo distribution, user/group thực tế. Không sao chép nguyên cấu hình nếu Nginx chạy dưới service account khác.

### 4.4. Vì sao dùng delaycompress?

Sau rotation, Nginx cần reopen file và đóng descriptor cũ. `delaycompress` trì hoãn nén archive mới nhất đến chu kỳ rotation sau. Cách này tạo thêm khoảng an toàn nếu process hoặc quy trình đóng file chưa hoàn tất như dự kiến.

Nginx thường đóng file cũ sau khi reopen thành công, nên có thể dùng compression ngay khi đã xác minh quy trình. Tuy nhiên, `delaycompress` là lựa chọn thận trọng và thường hữu ích khi có nhiều process hoặc collector cùng đọc file archive.

### 4.5. Chú ý quyền file mới

`create` cho phép chỉ định mode, owner và group của file log mới. Worker cần có quyền ghi thông qua file descriptor sau khi Nginx reopen. Nhóm vận hành có thể cần quyền đọc.

Theo quy trình reopen được Nginx tài liệu hóa, master mở lại log files và đặt owner thành user không đặc quyền mà worker đang chạy. Vì vậy, giá trị owner trong `create` nên tương thích với worker user; group và mode phải cho phép worker ghi cũng như collector đọc theo chính sách. Kiểm tra owner/group/mode thực tế sau rotation trên đúng bản phân phối và mô hình chạy.

Nếu logrotate chạy dưới user/group không đủ quyền, rotation có thể thất bại. `su user group` trong stanza có thể chỉ định danh tính logrotate sử dụng để thao tác file; chỉ chọn danh tính có quyền cần thiết và bảo đảm thư mục cha an toàn. Lưu ý các script `postrotate`/`prerotate` vẫn chạy dưới user/group đã gọi logrotate, không tự chuyển sang danh tính `su`; user gọi logrotate phải có quyền gửi signal tới Nginx master.

### 4.6. postrotate và sharedscripts

`postrotate` chạy sau khi logrotate xoay file và trước khi nén archive. Đây là vị trí phù hợp để gửi `USR1` cho Nginx.

`sharedscripts` khiến script chạy một lần cho cả nhóm file khớp pattern nếu có ít nhất một file cần rotation. Nếu không có `sharedscripts`, script có thể chạy nhiều lần, ví dụ một lần cho access log và một lần cho error log. Một lần reopen là đủ cho toàn bộ log files của cùng Nginx instance.

Nếu `postrotate` thất bại, logrotate có thể báo lỗi và các thao tác tiếp theo của stanza bị ảnh hưởng. Kiểm tra exit status và log của logrotate; không bỏ qua lỗi signal.

### 4.7. Tránh pattern quá rộng

Không dùng pattern như `/var/log/nginx/*` nếu thư mục có archive, file nén hoặc file khác không phải log đang hoạt động. Wildcard quá rộng có thể khiến logrotate xử lý lại file đã xoay.

Ưu tiên pattern cụ thể:

```text
/var/log/nginx/*.log {
    ...
}
```

Nếu archive nằm cùng thư mục và có hậu tố `.log.1`, `.log-20261206` hoặc `.gz`, kiểm tra pattern thực tế và dùng `olddir` hoặc tên file cụ thể để tránh match nhầm.

## 5. Chọn chu kỳ, kích thước và retention

### 5.1. Rotation theo thời gian

Các tiêu chí thường gặp:

- `daily`: mỗi ngày.
- `weekly`: mỗi tuần.
- `monthly`: mỗi tháng.
- `yearly`: mỗi năm.

Logrotate dùng file state để biết lần xoay trước và quyết định khi nào tới kỳ tiếp theo. Việc cấu hình `daily` không bảo đảm file được xoay đúng lúc nửa đêm; còn phụ thuộc thời điểm timer/cron chạy và điều kiện file.

### 5.2. Rotation theo kích thước

Các directive phổ biến:

| Directive | Ý nghĩa |
| --- | --- |
| `size 100M` | Xoay khi file lớn hơn ngưỡng; tiêu chí size thay cho tiêu chí thời gian |
| `minsize 100M` | Chỉ xoay nếu vừa tới kỳ thời gian vừa đạt ngưỡng size |
| `maxsize 100M` | Có thể xoay khi vượt ngưỡng size dù chưa tới kỳ thời gian |

Cách kiểm tra và thứ tự các tiêu chí ảnh hưởng kết quả. `size` có thể ghi đè tiêu chí thời gian; `minsize` và `maxsize` được dùng để kết hợp với chu kỳ. Xem man page của phiên bản logrotate đang cài.

Ví dụ xoay hàng ngày nhưng chỉ khi file đạt ít nhất 100 MB:

```text
/var/log/nginx/*.log {
    daily
    minsize 100M
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    create 0640 nginx adm
    sharedscripts
    postrotate
        if [ -s /run/nginx.pid ]; then
            kill -USR1 "$(cat /run/nginx.pid)"
        fi
    endscript
}
```

Nếu file log tăng 2 GB trong vài giờ, `daily + minsize` có thể chưa xoay ngay. Với tải biến động mạnh, cân nhắc `maxsize` và lịch chạy logrotate đủ thường xuyên.

### 5.3. Retention theo số bản

`rotate 14` giữ 14 archive theo chính sách rotation. Nếu xoay mỗi ngày và mỗi ngày đều phát sinh rotation, số này tương đương xấp xỉ 14 chu kỳ ngày.

Nếu dùng `size`, một ngày có thể xoay nhiều lần khi logrotate chạy thường xuyên. Khi đó 14 bản có thể chỉ bao phủ vài giờ. Retention theo số bản không đồng nghĩa retention theo thời gian cố định.

### 5.4. Retention theo thời gian

`maxage` có thể giới hạn tuổi của archive cũ, nhưng logrotate kiểm tra/xóa các file cũ trong quá trình xử lý file log đang được rotate; nó không phải một công cụ độc lập quét toàn bộ archive mỗi ngày bất kể file hiện tại có được xoay hay không.

Với yêu cầu lưu giữ theo ngày chính xác, thiết kế chính sách retention cùng lịch rotation, `dateext`, storage lifecycle hoặc collector retention. Đảm bảo chính sách phù hợp với yêu cầu pháp lý và điều tra.

### 5.5. dateext và tên archive

`dateext` đặt hậu tố ngày vào tên file thay cho số thứ tự. Ví dụ:

```text
access.log
access.log-20261206
access.log-20261205.gz
access.log-20261204.gz
```

Tên archive dễ đọc và xác định thời gian. Nếu một file cần rotate nhiều lần trong cùng ngày, định dạng ngày mặc định có thể không đủ phân biệt; kiểm tra `dateformat` hoặc chọn cơ chế đặt tên phù hợp.

## 6. Rename/create so với copytruncate

### 6.1. Rename/create + reopen là lựa chọn phù hợp với Nginx

Quy trình:

1. Rename file đang hoạt động.
2. Create file mới với quyền phù hợp.
3. Gửi `USR1` cho Nginx master.
4. Xác nhận Nginx đã mở file mới.
5. Nén hoặc lưu archive.

Ưu điểm:

- Nginx biết cần mở lại file.
- Không cần copy toàn bộ file lớn trước khi tiếp tục ghi.
- File archive cũ tách khỏi file mới.
- Tránh khoảng copy/truncate có thể làm mất log.
- Có thể xử lý archive ngay khi process đã đóng descriptor cũ.

### 6.2. copytruncate hoạt động như thế nào?

`copytruncate` sao chép nội dung file hiện tại sang archive, sau đó truncate file gốc về 0 byte. Process vẫn ghi vào cùng inode và không cần reopen.

Ví dụ:

```text
/var/log/legacy-app/app.log {
    daily
    rotate 7
    missingok
    notifempty
    compress
    copytruncate
}
```

Cách này có thể dùng cho ứng dụng không hỗ trợ reopen log file hoặc không thể nhận signal. Tuy nhiên, giữa thời điểm copy và truncate có một khoảng thời gian nhỏ. Dữ liệu ghi trong khoảng này có thể bị mất khỏi cả bản copy lẫn file sau truncate.

### 6.3. Không ưu tiên copytruncate cho Nginx

Nginx hỗ trợ reopen bằng `USR1`, vì vậy không cần chấp nhận khoảng mất log của `copytruncate`. Dùng rename/create/reopen cho Nginx trừ khi có một ràng buộc triển khai cụ thể đã được kiểm chứng.

### 6.4. Không dùng copytruncate và create cùng một ý nghĩa

Với `copytruncate`, file gốc vẫn ở nguyên vị trí và bị truncate sau khi copy. Tùy chọn `create` không có tác dụng trong chế độ này vì file hiện tại không được thay bằng một file mới.

## 7. Nén log và xử lý archive

### 7.1. compress

`compress` bật nén các archive cũ. Mặc định logrotate thường dùng gzip:

```text
compress
```

File archive có thể có hậu tố `.gz`. Có thể dùng `zcat`, `zgrep` hoặc `zless` để đọc mà không cần giải nén thủ công.

### 7.2. delaycompress

`delaycompress` trì hoãn nén archive mới nhất đến chu kỳ kế tiếp. Dùng cùng `compress`:

```text
compress
delaycompress
```

Nginx thường đóng file cũ sau khi reopen thành công. Tuy vậy, trì hoãn nén giúp an toàn hơn nếu có process hoặc pipeline chưa đóng file cũ ngay.

### 7.3. Kiểm tra archive

Ví dụ:

```bash
ls -lh /var/log/nginx/
zcat /var/log/nginx/access.log-20261205.gz | tail -n 20
zgrep -n ' 502 ' /var/log/nginx/*.gz
```

Chỉ chạy lệnh với pattern archive đúng. Đừng giải nén toàn bộ log lớn vào filesystem đang thiếu dung lượng.

### 7.4. Lưu trữ dài hạn

Nếu cần giữ log lâu hơn thời gian lưu trên máy, chuyển archive tới storage tập trung hoặc object storage theo chính sách. Kiểm tra:

- Truyền file có xác thực và mã hóa.
- Quyền đọc và xóa archive.
- Integrity/checksum nếu yêu cầu.
- Retention/lifecycle ở storage đích.
- Khả năng truy vấn log trong thời gian điều tra.
- Backup và khả năng phục hồi.

Không xóa archive local trước khi xác nhận bản sao tập trung đã được nhận và có thể đọc theo quy trình.

## 8. Ước lượng dung lượng log

### 8.1. Công thức ước lượng

Một phép tính ban đầu:

```text
daily raw log bytes
≈ requests_per_second
  × average_log_bytes_per_request
  × 86,400
```

Ví dụ:

- 100 request/giây.
- Trung bình 500 byte access log cho mỗi request.
- Một ngày có 86.400 giây.

```text
100 × 500 × 86,400
= 4,320,000,000 bytes
≈ 4.32 GB/ngày
```

Đây chỉ là access log ước lượng. Error log, log ứng dụng, burst, request dài và format nhiều trường có thể làm dung lượng tăng thêm.

### 8.2. Ước lượng retention sau nén

Giả sử gzip giữ lại 30% dung lượng thô (tỷ lệ phải đo từ dữ liệu thật) và lưu 14 ngày:

```text
4.32 GB/day × 0.30 × 14 days
≈ 18.14 GB
```

Cộng thêm file đang hoạt động, error log, log khác, metadata filesystem và headroom. Không chọn disk chỉ bằng phép tính trung bình; traffic burst và log format có thể làm tăng kích thước đáng kể.

### 8.3. Đo tốc độ tăng thật

Đo kích thước file theo thời gian:

```bash
stat /var/log/nginx/access.log
du -sh /var/log/nginx
df -h /var/log/nginx
```

Nếu lấy hai lần đo cách nhau một khoảng thời gian:

```text
growth rate
≈ (size_after - size_before) / elapsed_seconds
```

Dùng tốc độ tăng thực tế trong giờ cao điểm để dự báo khi nào file hoặc filesystem chạm ngưỡng.

### 8.4. Theo dõi inode

Filesystem có thể còn dung lượng byte nhưng hết inode nếu tạo quá nhiều file nhỏ:

```bash
df -i /var/log/nginx
```

Rotation tạo archive mới, vì vậy retention quá dài hoặc rotation quá thường xuyên có thể làm tăng số lượng file. Kiểm tra cả dung lượng và inode.

### 8.5. df và du có thể khác nhau

- `df` cho biết dung lượng filesystem đã cấp phát.
- `du` tính kích thước các file còn được liên kết trong cây thư mục.

Nếu `df` cao hơn `du` đáng kể, kiểm tra file đã bị xóa nhưng process còn mở:

```bash
sudo lsof +L1
```

Nginx có thể tiếp tục ghi vào inode cũ nếu archive bị xóa trước khi worker reopen/close descriptor. Hãy sửa quy trình rotation và reopen; không chỉ xóa thêm file để xử lý tạm thời.

## 9. Quyền truy cập và an toàn khi rotation

### 9.1. Quyền thư mục và file

Logrotate cần quyền đổi tên và tạo file trong thư mục log. Nginx master/worker cần quyền mở và ghi log theo mô hình process của hệ thống. Nhóm vận hành hoặc agent thu thập log cần quyền đọc phù hợp.

Kiểm tra:

```bash
namei -l /var/log/nginx/access.log
stat /var/log/nginx/access.log
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
```

Không dùng `chmod 777`. Chọn owner/group/mode theo user chạy master, worker và collector.

### 9.2. Thư mục log phải được bảo vệ

Không đặt log trong web root. Access log có thể chứa IP, URI, username và dữ liệu request. Error log có thể chứa đường dẫn nội bộ, địa chỉ upstream và thông tin chẩn đoán.

Chỉ cấp quyền đọc cho nhóm vận hành cần thiết. Bảo vệ bản archive, bản sao lưu và log collector như dữ liệu nhạy cảm.

### 9.3. Kiểm tra sau mỗi lần tạo file mới

Sau rotation, xác nhận:

- File mới tồn tại.
- Owner/group/mode phù hợp.
- Nginx ghi được vào file mới.
- Collector đọc được file nếu cần.
- Archive cũ không còn tăng kích thước.
- Compression hoàn tất và file archive đọc được.

### 9.4. Không chỉnh sửa hoặc xóa file đang hoạt động thủ công

Tránh:

- Xóa `access.log` đang mở bằng `rm`.
- Truncate log production mà không có quy trình.
- Di chuyển file bằng lệnh ngoài logrotate rồi quên gửi `USR1`.
- Chạy nhiều rotation scheduler cùng quản lý một file.
- Dùng wildcard match cả archive cũ.

Nếu cần thao tác thủ công trong tình huống khẩn cấp, xác định đúng PID, inode, file descriptor và quy trình reopen trước khi thực hiện.

## 10. Quản lý log trong container

### 10.1. Phân biệt file log và stdout/stderr

Nginx trong container thường được cấu hình ghi access log ra stdout và error log ra stderr:

```nginx
access_log /dev/stdout;
error_log  /dev/stderr warn;
```

Container runtime hoặc nền tảng điều phối thu thập các stream này và quản lý log theo driver/agent. Trong mô hình này, rotation thường thuộc trách nhiệm của Docker/container runtime, Kubernetes node logging hoặc centralized collector.

Không chạy logrotate bên trong container để xoay file stdout/stderr như file thông thường. Cấu hình rotation tại tầng runtime/host theo cách nền tảng hỗ trợ.

### 10.2. Tránh double rotation

Nếu Nginx ghi file riêng và host logrotate quản lý file đó, không đồng thời cấu hình runtime rotate cùng một file. Hai cơ chế có thể rename, truncate hoặc nén file ngoài dự kiến.

Chọn một chủ thể quản lý rotation cho mỗi log stream. Ghi rõ ai chịu trách nhiệm retention và dung lượng.

### 10.3. Container filesystem và ephemeral storage

Nếu log ghi vào filesystem writable layer của container, dữ liệu có thể mất khi container bị thay thế và có thể làm đầy node. Ưu tiên stdout/stderr hoặc volume/log agent được thiết kế cho log. Theo dõi giới hạn ephemeral storage và node disk.

## 11. Kiểm thử logrotate

### 11.1. Kiểm tra cấu hình mà không thay đổi file

Dùng debug mode:

```bash
sudo logrotate -d /etc/logrotate.d/nginx
```

`-d` hiển thị cách logrotate đánh giá cấu hình mà không thực hiện rotation. Kiểm tra pattern, điều kiện, quyền và script trước khi chạy thật.

Có thể dùng verbose mode để xem chi tiết:

```bash
sudo logrotate -v /etc/logrotate.d/nginx
```

Lệnh verbose thông thường vẫn thực hiện rotation nếu đã tới điều kiện. Không dùng nó như dry run; dùng `-d` để xem trước.

### 11.2. Force rotation trong môi trường thử nghiệm

Trong lab cô lập, có thể dùng:

```bash
logrotate -vf -s /tmp/nginx-logrotate-lab/status /tmp/nginx-logrotate-lab/logrotate.conf
```

- `-f`: buộc rotation dù chưa tới kỳ.
- `-v`: in chi tiết thao tác.
- `-s`: dùng state file riêng cho lab.

Không dùng `-f` trên cấu hình production chỉ để “thử xem”. Nó có thể xoay ngay các log đang hoạt động.

### 11.3. Kiểm tra state file

Logrotate lưu thời điểm xoay gần nhất trong state file. Tùy distribution, đường dẫn mặc định có thể là `/var/lib/logrotate.status` hoặc `/var/lib/logrotate/status`, hay một đường dẫn được chỉ định bằng `-s`. Không xóa state file để ép rotation nếu chưa hiểu ảnh hưởng; làm vậy có thể khiến nhiều log bị xem như chưa từng xoay.

### 11.4. Kiểm tra postrotate

Nếu archive được tạo nhưng Nginx vẫn ghi vào archive cũ, kiểm tra:

1. `postrotate` có chạy không.
2. PID file có trỏ đúng master process không.
3. Script có quyền gửi signal không.
4. Master có nhận `USR1` không.
5. File log mới có quyền phù hợp không.
6. Nginx error log có ghi lỗi mở file mới không.

## 12. Lab: xoay vòng log cho Nginx instance độc lập

Lab chạy Nginx trên loopback với PID và log files trong một thư mục riêng. Logrotate dùng state file riêng để thử rename/create/reopen mà không tác động log production.

### 12.1. Tạo thư mục lab

```bash
mkdir -p /tmp/nginx-logrotate-lab/logs
```

Chạy lab bằng user hiện tại để các file trong `/tmp` có quyền phù hợp. Không cần bind cổng privileged.

### 12.2. Tạo cấu hình Nginx

Tạo file `/tmp/nginx-logrotate-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-logrotate-lab/nginx.pid;
error_log /tmp/nginx-logrotate-lab/logs/error.log info;

events {
    worker_connections 128;
}

http {
    access_log /tmp/nginx-logrotate-lab/logs/access.log combined;

    server {
        listen 127.0.0.1:18091;
        server_name localhost;

        location / {
            return 200 "log rotation lab\n";
        }

        location = /not-found {
            return 404;
        }
    }
}
```

Cấu hình là một instance độc lập cấp `main`. Nếu Nginx binary trên máy không có sẵn trong PATH, dùng đường dẫn binary đã cài. Nếu thư mục lab thuộc user khác, điều chỉnh quyền trước khi chạy.

### 12.3. Kiểm tra và khởi động Nginx

```bash
nginx -t -c /tmp/nginx-logrotate-lab/nginx.conf
nginx -c /tmp/nginx-logrotate-lab/nginx.conf
```

Kỳ vọng Nginx xác nhận cấu hình hợp lệ. Nếu Nginx đang chạy bằng một instance khác, PID file lab phải độc lập như ví dụ.

### 12.4. Tạo traffic để sinh log

Gửi một số request:

```bash
curl -i http://127.0.0.1:18091/
curl -i http://127.0.0.1:18091/not-found
```

Xem file log:

```bash
ls -lh /tmp/nginx-logrotate-lab/logs
tail -n 10 /tmp/nginx-logrotate-lab/logs/access.log
tail -n 10 /tmp/nginx-logrotate-lab/logs/error.log
```

Request tới `/` trả 200; `/not-found` trả 404. Mục tiêu lab là tạo log để quan sát inode và rotation.

### 12.5. Tạo file cấu hình logrotate

Tạo `/tmp/nginx-logrotate-lab/logrotate.conf`:

```text
/tmp/nginx-logrotate-lab/logs/*.log {
    daily
    rotate 3
    missingok
    notifempty
    compress
    delaycompress
    create 0640
    sharedscripts
    postrotate
        if [ -s /tmp/nginx-logrotate-lab/nginx.pid ]; then
            kill -USR1 "$(cat /tmp/nginx-logrotate-lab/nginx.pid)"
        fi
    endscript
}
```

File mới kế thừa owner/group của file gốc nếu `create` không chỉ định rõ owner/group. Chạy logrotate dưới cùng user sở hữu log trong lab. Nếu dùng quyền khác, bổ sung owner/group phù hợp. Lab bỏ `dateext` để có thể force rotation nhiều lần trong cùng ngày mà không trùng hậu tố ngày.

### 12.6. Chạy dry run

```bash
logrotate -d -s /tmp/nginx-logrotate-lab/status /tmp/nginx-logrotate-lab/logrotate.conf
```

Đọc output để kiểm tra file pattern, điều kiện rotation và postrotate. Dry run không thay đổi log files.

### 12.7. Force rotation trong lab

```bash
logrotate -vf -s /tmp/nginx-logrotate-lab/status /tmp/nginx-logrotate-lab/logrotate.conf
```

Chỉ thực hiện force trong thư mục lab. Sau lệnh, kiểm tra file mới và archive:

```bash
ls -lh /tmp/nginx-logrotate-lab/logs
stat /tmp/nginx-logrotate-lab/logs/access.log
```

### 12.8. Gửi request sau rotation

Gửi request mới:

```bash
curl -i http://127.0.0.1:18091/after-rotation
tail -n 10 /tmp/nginx-logrotate-lab/logs/access.log
```

Request mới phải xuất hiện trong file `access.log` hiện tại. Archive cũ không nên tiếp tục tăng kích thước. Nếu request vẫn xuất hiện trong archive, kiểm tra postrotate, PID file và signal.

Để quan sát `delaycompress`, force rotation lần thứ hai trong lab:

```bash
logrotate -vf -s /tmp/nginx-logrotate-lab/status /tmp/nginx-logrotate-lab/logrotate.conf
ls -lh /tmp/nginx-logrotate-lab/logs
```

Archive từ chu kỳ trước sẽ được nén; archive mới nhất vẫn có thể ở dạng chưa nén cho tới chu kỳ tiếp theo.

### 12.9. Quan sát dung lượng và archive

```bash
du -sh /tmp/nginx-logrotate-lab/logs
df -h /tmp/nginx-logrotate-lab
df -i /tmp/nginx-logrotate-lab
```

Nếu archive đã nén, thử đọc:

```bash
zcat /tmp/nginx-logrotate-lab/logs/access.log.*.gz
```

Với lần rotation đầu và `delaycompress`, archive mới nhất có thể chưa được nén. Đây là hành vi dự kiến.

### 12.10. Dừng Nginx lab

```bash
nginx -s quit -c /tmp/nginx-logrotate-lab/nginx.conf
```

Chờ Nginx dừng graceful. Chỉ xóa thư mục lab sau khi xác nhận PID/process đã kết thúc và đây là dữ liệu thử nghiệm.

## 13. Bài tập thực hành

### Bài tập A — Vì sao phải gửi USR1?

Logrotate đã đổi tên `access.log` thành `access.log.1` và tạo file mới. Nhưng request tiếp theo vẫn xuất hiện trong `access.log.1`.

**Đáp án:** Nginx vẫn giữ file descriptor tới inode cũ. Gửi `USR1` tới master process để Nginx mở lại log files và chuyển sang inode của `access.log` mới.

### Bài tập B — Chọn rotation method

Nginx hỗ trợ reopen bằng signal. Nên dùng rename/create hay copytruncate?

**Đáp án:** Rename/create rồi gửi `USR1`. `copytruncate` có khoảng copy-truncate có thể làm mất log và phù hợp hơn với process không thể reopen.

### Bài tập C — Giải thích rotate 14

Cấu hình `daily` và `rotate 14`.

**Đáp án:** Giữ 14 archive theo chu kỳ rotation. Nếu mỗi ngày chỉ rotate một lần thì xấp xỉ 14 ngày; nếu rotation theo size và xảy ra nhiều lần/ngày thì thời gian bao phủ ngắn hơn.

### Bài tập D — Vì sao df cao hơn du?

`df -h` báo filesystem gần đầy nhưng `du -sh /var/log/nginx` thấp hơn nhiều.

**Đáp án:** Có thể có file đã unlink nhưng process vẫn giữ descriptor mở. Dùng `lsof +L1` để tìm process/file đang mở và xử lý reopen/close đúng cách.

### Bài tập E — Tại sao dùng delaycompress?

**Đáp án:** Hoãn nén archive mới nhất sang chu kỳ tiếp theo, tạo thêm thời gian để process đóng descriptor cũ. Nó hữu ích khi có nhiều process hoặc pipeline đọc/ghi log và không đóng file ngay.

### Bài tập F — File mới có mode sai

Sau rotation, `access.log` mới có mode không phù hợp.

**Đáp án:** Kiểm tra `create mode owner group`, `su`, quyền thư mục, user/group của Nginx master/worker và hành vi reopen trên bản Nginx đang chạy. Sửa đúng owner/group/mode tối thiểu, không dùng 777.

### Bài tập G — Container ghi log ra stdout

Nginx container ghi access log vào `/dev/stdout`, nhưng host runtime đã có chính sách rotation.

**Đáp án:** Để runtime/host quản lý rotation của stream log. Không chạy thêm logrotate trong container cho cùng stream; tránh hai cơ chế cùng thao tác một log.

## 14. Checklist vận hành rotation và dung lượng

- [ ] Đã xác định access/error log paths và process đang giữ file descriptor.
- [ ] Rotation dùng rename/create rồi gửi `USR1` tới đúng Nginx master.
- [ ] PID file hoặc cấu hình instance trong postrotate là chính xác.
- [ ] `postrotate` có exit status được kiểm tra.
- [ ] `sharedscripts` phù hợp với số log files trong stanza.
- [ ] File mới có owner/group/mode cho Nginx và collector.
- [ ] Archive cũ không tiếp tục tăng sau reopen.
- [ ] Không dùng `copytruncate` cho Nginx nếu có thể reopen.
- [ ] `daily`/`weekly`/`size`/`minsize`/`maxsize` phù hợp với tốc độ tăng log.
- [ ] `rotate` được hiểu là số archive, không mặc định là số ngày.
- [ ] `compress` và `delaycompress` phù hợp với thời điểm process đóng file.
- [ ] Pattern không match archive đã xoay hoặc file ngoài phạm vi.
- [ ] Logrotate state file và scheduler được kiểm tra.
- [ ] Dry run bằng `logrotate -d` trước khi triển khai.
- [ ] Force rotation chỉ dùng trong lab hoặc khi đã đánh giá ảnh hưởng.
- [ ] Dung lượng dự báo dựa trên tốc độ tăng thật và retention.
- [ ] Theo dõi cả `df -h` và `df -i`.
- [ ] Kiểm tra file đã unlink nhưng còn mở bằng `lsof +L1` khi df/du chênh lệch.
- [ ] Không xóa/truncate log đang mở bằng thao tác thủ công thiếu quy trình.
- [ ] Log archive, backup và collector có retention/quyền truy cập phù hợp.
- [ ] Container stdout/stderr chỉ có một tầng chịu trách nhiệm rotation.
- [ ] Có cảnh báo khi disk/inode gần đầy, rotation thất bại hoặc log ngừng ghi.
- [ ] Đã kiểm tra file mới nhận request sau mỗi lần rotation.

## 15. Tài liệu tham khảo

- [NGINX Controlling nginx](https://nginx.org/en/docs/control.html) — tín hiệu `USR1`, cách master/worker mở lại log files và quy trình rotating log files.
- [logrotate(8) — Linux manual page](https://man7.org/linux/man-pages/man8/logrotate.8.html) — rotation theo thời gian/kích thước, state file, force/debug và các tùy chọn quản lý archive.
- [logrotate.conf(5) — Linux manual page](https://man7.org/linux/man-pages/man5/logrotate.conf.5.html) — `create`, `copytruncate`, `compress`, `delaycompress`, `postrotate`, `sharedscripts` và quyền.
- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — access log, buffering và các tùy chọn ghi log.

---

### Ghi nhớ

Nginx tiếp tục ghi vào inode cũ sau khi logrotate rename file, vì process vẫn giữ file descriptor. Quy trình phù hợp là rename log cũ, tạo file mới với quyền đúng rồi gửi `USR1` tới master để Nginx reopen. Chỉ sau khi xác nhận descriptor cũ đã đóng mới nén hoặc xử lý archive.

Dùng logrotate để kiểm soát chu kỳ, số bản, compression và retention. `copytruncate` có thể làm mất log trong khoảng copy/truncate nên không phải lựa chọn ưu tiên cho Nginx. Theo dõi cả dung lượng byte và inode, kiểm tra file đã xóa nhưng còn mở, và để runtime quản lý rotation khi Nginx ghi log ra stdout/stderr trong container.
