# Phát hiện tệp đã xóa nhưng tiến trình vẫn giữ mở

Một tệp log lớn đã được xóa khỏi thư mục, nhưng `df` vẫn báo hệ thống tệp gần đầy. Trong khi đó, ứng dụng tiếp tục chạy và có thể tiếp tục ghi vào chính đối tượng tệp không còn tên đó. Đây là một tình huống bình thường về vòng đời tệp trên Linux, dù nó thường xuất hiện như một sự cố vận hành.

Bài học hướng dẫn cách xác định đúng tệp và tiến trình đang giữ nó, đánh giá dung lượng, bảo toàn dữ liệu khi cần rồi chọn cách giải phóng theo cơ chế ứng dụng. Ubuntu là môi trường thực hành; các lệnh mẫu dùng Bash. Mọi PID, số descriptor và đường dẫn ở ví dụ chẩn đoán đều là giả định, phải thay bằng dữ kiện vừa kiểm tra trên máy thực tế.

## 1. Mục tiêu và phạm vi

Sau bài học, người học có thể:

- Giải thích vì sao xóa tên chưa chắc kết thúc vòng đời đối tượng tệp.
- Phân biệt đường dẫn đã mất với đối tượng còn được tiến trình tham chiếu.
- Dùng `lsof` để tìm ứng viên và `/proc` để đối chiếu chi tiết.
- Liên hệ PID, descriptor, inode và hệ thống tệp đang bị đầy.
- Không đếm trùng một tệp được nhiều descriptor hoặc tiến trình giữ.
- Phân biệt phục hồi nội dung còn truy cập được với giải phóng dung lượng.
- Chọn reopen log, hoàn tất công việc hoặc dừng dịch vụ có kiểm soát theo đúng ứng dụng.
- Thực hành bằng một shell tự giữ tệp lab, không tác động tới dịch vụ thật.

Bài không yêu cầu kết thúc tiến trình của người khác, ép truncate một descriptor, gỡ mount hoặc khởi động lại máy. Những thao tác đó không phải bước mặc định để phát hiện vấn đề.

Phần lab chỉ dùng tài khoản thường và tệp nhỏ trong thư mục mới. Phần chẩn đoán toàn máy có thể cần quyền quản trị để nhìn thấy dữ kiện, nhưng quyền quan sát không tự cấp quyền dừng công việc.

## 2. Vì sao tệp đã xóa vẫn tồn tại?

### 2.1. Tên trong thư mục và đối tượng tệp là hai lớp

Mô hình đơn giản trước khi xóa:

```text
Tên /var/log/demo/app.log
                │
                ▼
          Đối tượng tệp
                ▲
                │
        Descriptor của tiến trình
```

Một tiến trình mở tệp sẽ nhận một file descriptor, tức số nhỏ không âm trong bảng descriptor của chính tiến trình đó. Các thao tác tiếp theo có thể dùng descriptor để đọc hoặc ghi mà không cần mở lại tên ban đầu. [Tài liệu open](https://man7.org/linux/man-pages/man2/open.2.html)

Khi người dùng xóa tên khỏi thư mục:

```text
Tên app.log đã bị gỡ

          Đối tượng tệp
                ▲
                │
        Descriptor vẫn còn mở
```

Nếu đó là tên liên kết cuối nhưng tiến trình vẫn giữ mở, đối tượng còn tồn tại cho tới khi tham chiếu mở cuối cùng được giải phóng. Xóa tên không tự thu hồi descriptor của ứng dụng. [Tài liệu unlink](https://man7.org/linux/man-pages/man2/unlink.2.html)

Vì vậy, việc `ls` không còn liệt kê tệp không mâu thuẫn với việc nó vẫn chiếm dung lượng.

### 2.2. Tiến trình không cần quyền ghi để giữ dung lượng

Một tiến trình chỉ mở đọc cũng có thể giữ tệp còn tồn tại sau khi tên cuối bị xóa. Người giữ tệp không nhất thiết là người đã tạo, đã ghi hoặc đã xóa tên đó.

Điều này quan trọng khi phân công xử lý. Thấy một tiến trình trong danh sách không đủ để kết luận nó là nguyên nhân tạo ra log lớn hoặc là chương trình thực hiện xóa.

Cần tách:

- Ai sinh dữ liệu.
- Ai giữ tham chiếu hiện tại.
- Ai đã thay đổi tên trong thư mục.
- Ai có trách nhiệm và quyền kết thúc việc sử dụng.

### 2.3. Tạo lại cùng tên không nối lại tệp cũ

Giả sử log cũ mất tên, sau đó một tệp mới được tạo tại đúng chuỗi đường dẫn `/var/log/demo/app.log`:

```text
Tiến trình A ── descriptor ──► tệp cũ, không còn tên

Tên /var/log/demo/app.log ──► tệp mới
```

Tệp mới không tự thay thế đối tượng trong descriptor đã mở của A. A có thể tiếp tục ghi vào tệp cũ trong khi người quản trị xem tệp mới và thấy nó không tăng.

Cùng chuỗi tên không chứng minh cùng đối tượng. Phải đối chiếu hệ thống tệp và inode tại thời điểm quan sát, cùng descriptor thực sự của tiến trình.

### 2.4. Đổi tên và xóa khác nhau

Đổi tên một tệp log sang tên lưu trữ không nhất thiết làm link count thành `0`. Nếu tên mới vẫn tồn tại, tệp còn có một tên bình thường trong cây thư mục.

Một chương trình tiếp tục ghi vào log đã đổi tên là vấn đề chuyển log cần xử lý, nhưng chưa chắc xuất hiện trong bộ lọc chỉ tìm đối tượng không còn liên kết tên.

Ngược lại, nếu tệp đã đổi tên bị dọn mất trước khi ứng dụng đóng, lúc đó có thể phát sinh đối tượng không còn tên nhưng vẫn được giữ.

Không dùng bộ lọc tệp đã unlink làm kiểm tra duy nhất cho mọi lỗi log rotation.

### 2.5. Tham chiếu có thể phức tạp hơn một số FD

Một tệp có thể được mở nhiều lần, descriptor có thể được sao chép hoặc truyền cho tiến trình khác. Đóng một số FD chưa chắc kết thúc mọi bên giữ.

Ngoài descriptor thông thường, ánh xạ bộ nhớ còn có vòng đời riêng. Một mapping có thể tiếp tục hợp lệ sau khi descriptor dùng để tạo nó đã đóng. [Tài liệu mmap](https://man7.org/linux/man-pages/man2/mmap.2.html)

Vì vậy, phần bài dùng mô hình “FD giữ tệp” để thực hành tình huống phổ biến; khi chẩn đoán chuyên sâu, cần xét cả mapping và các tham chiếu thực sự được công cụ báo.

## 3. Nhận biết triệu chứng mà chưa kết luận vội

### 3.1. So sánh đúng phạm vi

Một ví dụ quan sát:

```bash
findmnt --target /var/log -o TARGET,SOURCE,FSTYPE,OPTIONS
df -h -- /var/log
sudo du -x -h -s -- /var/log
```

`df` báo trạng thái dung lượng của hệ thống tệp chứa đường được hỏi. `du` duyệt các đối tượng còn đi tới được trong phạm vi tên thư mục đã chọn để ước lượng dung lượng. [Tài liệu df](https://man7.org/linux/man-pages/man1/df.1.html), [tài liệu du](https://man7.org/linux/man-pages/man1/du.1.html)

Nếu `/var/log` chỉ là một thư mục trên hệ thống tệp gốc, `df /var/log` phản ánh cả hệ thống tệp gốc, còn `du /var/log` chỉ phản ánh cây log. Hai con số không có cùng phạm vi.

Chỉ mở rộng phép đo sau khi xác định đúng mount. Không quét toàn máy nhiều lần hoặc chạy trên các mount mạng không liên quan chỉ vì đang tìm một log.

### 3.2. Chênh lệch có nhiều nguyên nhân

| Dữ kiện | Cách diễn giải ban đầu |
|---|---|
| Đã xóa tệp lớn, dung lượng chưa giảm | Có thể còn tham chiếu; cần kiểm tra |
| `df` cao hơn tổng `du` của một thư mục con | Có thể khác phạm vi, chưa đủ bằng chứng |
| `du` báo lỗi quyền | Phép duyệt chưa đầy đủ |
| Có dữ liệu bị mount khác che | Cần quan sát đúng lớp, không xóa mount để thử |
| Có snapshot, nén hoặc chia sẻ dữ liệu | Số liệu cần công cụ hiểu hệ thống tệp |
| Dung lượng trống còn nhưng không tạo được tệp | Có thể quota, hết inode hoặc điều kiện khác |

Tệp đã xóa còn mở là một nhánh điều tra, không phải lời giải mặc định cho mọi chênh lệch.

Nếu có thông báo hết dung lượng, ghi lại đầy đủ lỗi và đường công việc đang dùng. `No space left on device` trong ứng dụng không tự xác định mount nào hoặc loại tài nguyên nào hết.

### 3.3. Mức độ khẩn cấp cần gắn với dịch vụ

Một filesystem gần đầy có thể ảnh hưởng nhiều ứng dụng cùng lúc. Trước khi thay đổi trạng thái, xác định:

- Dịch vụ nào đang lỗi hoặc sắp bị ảnh hưởng.
- Dữ liệu nào cần giữ cho công việc, kiểm toán hoặc điều tra.
- Có thể giảm nguồn ghi bằng cơ chế ứng dụng không.
- Có vùng lưu trữ khác để bảo toàn nội dung nếu cần không.
- Ai chịu trách nhiệm cho thao tác reopen, dừng hoặc khởi động lại.

Không xóa thêm log liên tục khi chưa hiểu cơ chế, vì có thể chỉ tạo thêm tệp không còn tên mà vẫn được giữ, đồng thời làm mất khả năng tiếp cận thuận tiện qua đường dẫn.

## 4. Tìm ứng viên bằng lsof

### 4.1. Tìm trên máy quản lý thực tế

Lệnh tương tác thường dùng:

```bash
sudo lsof -nP +L1
```

`+L1` chọn đối tượng mở có link count nhỏ hơn `1`. `-nP` tránh việc tra tên mạng và tên dịch vụ. Khi kết hợp nhiều điều kiện, `-a` dùng phép giao; ví dụ dưới đây giới hạn vào một PID. [Tài liệu lsof](https://man7.org/linux/man-pages/man8/lsof.8.html)

```bash
sudo lsof -nP -a -p 2468 +L1
```

PID `2468` là ví dụ giả định. Dùng PID vừa xác minh, không lấy từ một báo cáo cũ.

Nếu không có `lsof`, dùng nhánh kiểm tra `/proc` với PID và descriptor đã biết. Không coi công cụ chưa cài là bằng chứng không có tệp mở; việc cài gói trên máy vận hành cần tuân theo quyền và quy trình quản lý gói của môi trường.

### 4.2. Đọc một kết quả giả định

Ví dụ rút gọn để giải thích:

```text
COMMAND   PID USER   FD TYPE DEVICE  SIZE/OFF NLINK NODE   NAME
appdemo  2468 app    7w  REG  8,2   268435456     0 900123 /var/log/demo/app.log (deleted)
```

Từ dòng này, lập phiếu điều tra thay vì chạy ngay một lệnh tác động:

| Dữ kiện cần giữ | Giá trị giả định |
|---|---|
| Tiến trình cần xác minh | PID `2468`, tên rút gọn `appdemo` |
| Descriptor cần đối chiếu | Số `7`; hậu tố chữ không phải một phần số FD |
| Kiểu đối tượng | Tệp thường, ký hiệu `REG` |
| Quan hệ tên | Link count `0` ở lần quan sát |
| Nhận diện dữ liệu | Thiết bị `8,2` và inode `900123` |
| Gợi ý đường dẫn trước đó | `/var/log/demo/app.log` |

`SIZE/OFF` có thể là kích thước hoặc offset tùy đối tượng và chế độ hiển thị. Không cộng cột này để lập tổng dung lượng thu hồi. Với tệp thường đã chọn, đọc size và blocks qua `stat` để phân tích tiếp.

Dòng giả định chưa trả lời ai có quyền dừng ứng dụng, dữ liệu còn cần giữ hay không, có thêm PID nào giữ cùng tệp và có mapping nào liên quan.

### 4.3. Dấu deleted là gợi ý, không là hành động

Không dùng một pipeline tìm chuỗi `deleted` rồi tự động kill PID. Tên tệp có thể chứa chữ đó; định dạng đầu ra còn phụ thuộc loại đối tượng và công cụ.

Bộ lọc theo link count cùng kiểm tra metadata của đối tượng là nền tảng tốt hơn cho ca tệp thường không còn tên. Sau đó vẫn phải xác nhận danh tính tiến trình và hệ thống tệp.

Không cố gõ lại nguyên tên có hậu tố `(deleted)` như đường dẫn để mở tệp. Phần hiển thị không tự tạo lại một tên trên filesystem.

### 4.4. Kết quả rỗng có giới hạn

Một lần quan sát chỉ phản ánh thời điểm và phạm vi công cụ nhìn thấy. Quyền truy cập, PID namespace, mount namespace, cấu hình `/proc` và tiến trình thay đổi trong lúc đọc có thể ảnh hưởng kết quả.

Nếu `lsof` in cảnh báo, đọc và giữ lại cảnh báo liên quan. Không tắt mọi cảnh báo rồi kết luận “không còn tệp nào” chỉ vì đầu ra chính rỗng.

Trên máy chủ chạy container, kiểm tra từ đúng cấp quản lý. PID trong container có thể không trùng PID nhìn từ host; không dùng số PID của một bên làm đối số tác động ở bên kia theo suy đoán.

## 5. Đối chiếu PID và descriptor qua proc

### 5.1. Xác minh tiến trình trước

Với PID giả định đã tìm được:

```bash
pid=2468
ps -p "$pid" -o pid,ppid,user,lstart,comm
```

Đối chiếu chủ sở hữu, thời điểm bắt đầu và quan hệ với dịch vụ đang điều tra. Tên lệnh ngắn không đủ phân biệt mọi ứng dụng hoặc mọi phiên chạy.

Nếu máy dùng systemd, có thể xem unit chứa PID:

```bash
systemctl status "$pid" --no-pager
```

`systemctl status` nhận PID để tìm unit chứa tiến trình theo cơ chế của systemd. Nó không tự cấp quyền thay đổi trạng thái unit đó. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

Một tiến trình thuộc phiên người dùng, container hoặc trình quản lý khác có thể cần quy trình xác định chủ quản tương ứng. Không đoán tên service bằng cách thêm `.service` vào cột COMMAND.

### 5.2. Đường proc chỉ tới descriptor đang có

Với tệp thường giả định ở FD `7`:

```bash
fd=7
sudo readlink -- "/proc/$pid/fd/$fd"
```

`/proc/PID/fd` có các mục theo số descriptor của tiến trình; quyền đọc hoặc đi theo chúng chịu kiểm tra truy cập. Đây là giao diện tham chiếu hiện tại, không phải bản sao lưu bất biến. [Tài liệu proc_pid_fd](https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html)

Có thể thấy một tên cũ kèm dấu đã xóa. Tuy vậy, trước khi đọc nội dung hoặc xử lý, phải xem kiểu và metadata của **đích được tham chiếu**:

```bash
sudo stat -L \
  -c 'type=%F dev=%d inode=%i links=%h size=%s blocks=%b block_unit=%B' \
  -- "/proc/$pid/fd/$fd"
```

`-L` yêu cầu đi theo mục tham chiếu để xem đối tượng tệp. Các trường giúp kiểm tra tệp thường, link count, danh tính và dung lượng được hạch toán. [Tài liệu stat](https://man7.org/linux/man-pages/man1/stat.1.html)

Không bỏ `-L` rồi dùng metadata của chính mục liên kết proc làm kích thước dữ liệu nguồn.

### 5.3. Phân biệt các đại lượng

Giả sử stat trả về:

```text
type=regular file dev=2050 inode=900123 links=0
size=268435456 blocks=524288 block_unit=512
```

Đây là ví dụ số học giả định:

- Kích thước logic là `268435456` byte, tức `256 MiB`.
- Lượng được hạch toán từ hai trường blocks là `524288 × 512 = 268435456` byte trong ví dụ này.
- Link count bằng `0` phù hợp với tình huống không còn tên hard link.
- Cặp thiết bị và inode giúp so các dòng tham chiếu tới cùng đối tượng ở cùng thời điểm.

Không yêu cầu size và lượng cấp phát luôn bằng nhau. Sparse, nén, cấp phát trước, chia sẻ dữ liệu và đặc tính hệ thống tệp có thể tạo chênh lệch.

Đây cũng chưa phải cam kết khi đóng FD sẽ thu hồi đúng số byte trên. Có thể còn tham chiếu khác hoặc dữ liệu còn được đối tượng lưu trữ khác giữ.

### 5.4. Xem fdinfo khi cần liên hệ mount và vị trí

```bash
sudo cat -- "/proc/$pid/fdinfo/$fd"
```

Với đối tượng phù hợp, `fdinfo` có thể có vị trí hiện tại, flags, mount ID và thông tin khác tùy phiên bản. Flags được biểu diễn dạng bát phân, không phải một số thập phân để đoán trực tiếp. [Tài liệu proc_pid_fdinfo](https://man7.org/linux/man-pages/man5/proc_pid_fdinfo.5.html)

Mount ID có thể đối chiếu với thông tin mount trong môi trường của chính tiến trình:

```bash
sudo cat -- "/proc/$pid/mountinfo"
```

`mountinfo` mô tả mount namespace của PID tương ứng; ID, gốc và đích mount giúp phân biệt những đường trình bày dữ liệu khác nhau. [Tài liệu proc_pid_mountinfo](https://man7.org/linux/man-pages/man5/proc_pid_mountinfo.5.html)

Không chỉ nhìn tên cũ bắt đầu bằng `/var/log` rồi kết luận tệp nằm trên mount `/var/log` đang nhìn từ terminal. Tiến trình có thể có root hoặc namespace khác.

### 5.5. PID và số FD có thể được dùng lại

Giữa hai lệnh, ứng dụng có thể đóng FD, mở một tệp khác vào cùng số, thoát hoặc được khởi động lại. PID cũng có thể được tái sử dụng theo thời gian.

Do đó, trước thao tác sao chép hoặc thay đổi ứng dụng:

1. Kiểm tra lại tiến trình hiện tại và thời điểm bắt đầu.
2. Kiểm tra lại kiểu, thiết bị, inode và link count của đối tượng.
3. Xác nhận đối tượng vẫn là thứ đã chọn.
4. Giữ giới hạn rằng các lệnh quan sát riêng rẽ không tạo một ảnh trạng thái nguyên tử.

Nếu dữ liệu quan trọng và ứng dụng vẫn thay đổi nhanh, cần cơ chế phối hợp của ứng dụng hoặc quy trình quản trị chuyên biệt. Lặp lại hai lệnh stat không biến đường proc thành handle cố định bảo đảm không đua.

### 5.6. Không phải mục nào trong proc cũng là tệp thường cần copy

Có thể gặp pipe, socket, anonymous inode, memfd, thư viện hoặc tệp thực thi được ánh xạ. Chúng có vai trò và cách xử lý khác nhau.

Không chạy `cat`, `cp` hoặc `dd` lên mọi mục descriptor chỉ vì tên có dấu đã xóa. Đọc pipe có thể tiêu thụ luồng dữ liệu hoặc chờ; sao chép một đối tượng đặc biệt không có cùng ý nghĩa với lấy nội dung tệp thường.

Bài này chỉ đưa quy trình copy trong lab cho một tệp thường, ổn định, do chính shell của người học giữ. Phục hồi dữ liệu ứng dụng thật cần phân loại riêng.

## 6. Xác định lượng dung lượng đang bị giữ

### 6.1. Một tệp có thể xuất hiện nhiều dòng

Giả sử kết quả quan sát cho thấy:

```text
PID 2468, FD 7   → dev A, inode X
PID 2468, FD 12  → dev A, inode X
PID 2510, FD 4   → dev A, inode X
```

Đây có thể là ba tham chiếu tới một đối tượng, không phải ba tệp dữ liệu riêng. Nếu size mỗi dòng là 256 MiB, không được cộng thành 768 MiB chỉ theo số dòng.

Lập bảng theo đối tượng trước:

| Đối tượng cần xem | Các bên giữ | Kích thước logic | Cấp phát được báo | Ghi chú |
|---|---|---:|---:|---|
| dev A, inode X | PID 2468 FD 7/12; PID 2510 FD 4 | 256 MiB | Cần đọc metadata | Chưa biết mapping khác |
| dev A, inode Y | Một tham chiếu khác | 64 MiB | Cần đọc metadata | Đối tượng khác |

Cặp nhận diện chỉ dùng theo bối cảnh hệ thống tệp và thời điểm đang quan sát. Không biến nó thành mã tài sản vĩnh viễn.

### 6.2. Chỉ chọn đối tượng thuộc filesystem đang cần giải phóng

Nếu tệp không còn tên nằm trên một filesystem khác, giải phóng nó không trực tiếp tăng dung lượng trống của filesystem đang đầy.

Đối chiếu mount và thiết bị, nhất là khi:

- Log ở một volume riêng.
- Container ghi vào lớp overlay hoặc volume.
- Cùng một thư mục được bind sang nhiều vị trí.
- Dữ liệu nằm trên hệ thống tệp mạng.
- Tên cũ được trình bày khác với đường hiện tại.

Không chạy tác động chỉ vì thấy một tệp lớn trong toàn danh sách. Mục tiêu là giải quyết đúng tài nguyên đang cạn, đồng thời bảo vệ dữ liệu và dịch vụ.

### 6.3. Có thể vẫn tăng sau lần đo

Một writer còn hoạt động có thể làm tệp vô danh tiếp tục tăng. Hai lần quan sát cách nhau một khoảng có thể cho size và blocks khác nhau.

Nếu cần theo dõi, ghi lại thời điểm cùng metadata của đúng đối tượng. Không mở tệp lớn liên tục chỉ để nhìn tốc độ; dùng dữ kiện nhẹ trước và phối hợp giảm nguồn ghi.

Nếu đang xử lý sự cố dung lượng, dành chỗ cho thao tác quản trị và bản sao cần giữ. Một lần copy cứu dữ liệu vào chính filesystem gần đầy có thể làm tình hình tệ hơn.

### 6.4. Đóng một FD chưa bảo đảm giải phóng hết

Một descriptor đóng chỉ làm mất một tham chiếu tương ứng; vòng đời kết thúc phụ thuộc các bên giữ còn lại. [Tài liệu close](https://man7.org/linux/man-pages/man2/close.2.html)

Việc điều tra phải bao phủ mọi bên liên quan mà mình có thể quan sát và phối hợp, không chỉ PID đầu tiên xuất hiện.

Khi ứng dụng có nhiều worker, thao tác reopen của master có thể cần thời gian hoặc có thể thất bại ở một worker. Sau thao tác phải kiểm tra lại trạng thái, không chỉ kiểm tra master còn sống.

## 7. Hai mục tiêu xử lý: giữ dữ liệu và thu hồi dung lượng

### 7.1. Quyết định thứ tự theo giá trị dữ liệu

| Tình huống | Ưu tiên trước |
|---|---|
| Tệp chứa kết quả công việc duy nhất | Bảo toàn nội dung ổn định trước khi mất tham chiếu cuối |
| Log phục vụ điều tra sự cố | Xác định phần cần giữ và điểm lưu phù hợp |
| Tệp tạm có thể tái tạo, không còn cần | Hoàn tất công việc và giải phóng qua ứng dụng |
| Tệp ứng dụng đang ghi dữ liệu có cấu trúc | Dùng quy trình nhất quán của ứng dụng |
| Mapping của thư viện cũ sau cập nhật | Đánh giá dịch vụ và kế hoạch nạp phiên bản mới |
| Không biết dữ liệu là gì | Tiếp tục xác minh, chưa đóng hoặc truncate tùy tiện |

Nếu dừng tiến trình trước khi bảo toàn một tệp không còn tên và không còn bản khác, có thể mất đường truy cập còn lại. Ngược lại, giữ tiến trình vô hạn để “còn có dữ liệu” không giải quyết sự cố. Cần chọn điểm bàn giao và hành động rõ ràng.

### 7.2. Phục hồi qua proc có điều kiện

Với **tệp thường còn được tham chiếu**, quyền phù hợp có thể cho phép mở đường proc để đọc dữ liệu vào một tên mới. Nhưng cần:

- Xác nhận đúng PID, FD và đối tượng ngay trước thao tác.
- Bảo đảm dữ liệu không tiếp tục thay đổi, hoặc chấp nhận và ghi rõ giới hạn.
- Chuẩn bị đích mới, đủ dung lượng và không thay thế dữ liệu sẵn có.
- Giữ quyền đích phù hợp vì tệp có thể chứa thông tin nhạy cảm.
- Kiểm tra kết quả copy và nội dung cần thiết trước khi đóng tham chiếu nguồn.

Bản copy từ một tệp cơ sở dữ liệu đang được sửa không tự trở thành bản sao nhất quán. Một luồng ghi liên tục cũng có thể làm nội dung copy không tương ứng một thời điểm duy nhất.

Không hứa khôi phục được mọi byte hoặc mọi metadata chỉ vì một đường proc còn mở. Dữ liệu còn trong bộ đệm riêng của ứng dụng mà chưa được ghi ra đối tượng không tự xuất hiện trong bản copy.

### 7.3. Sao chép không tự gắn lại tên cũ

Copy từ descriptor sang một tên mới tạo một bản dữ liệu mới theo công cụ. Nó không tự nối writer đang chạy sang bản đó và không sửa cấu hình log của dịch vụ.

Sau khi lấy bản cần giữ, vẫn phải hoàn tất thao tác ứng dụng để ngừng giữ hoặc ngừng ghi đối tượng cũ. Xem hai công việc này là hai bước độc lập trong kế hoạch.

Nếu nội dung cần giữ rất lớn, ưu tiên một đích trên filesystem khác đã xác minh, hoặc phương án lưu trữ do người quản trị phê duyệt. Không tạo thư mục mang tên “recovery” trên cùng ổ gần đầy rồi mặc định đã có nơi an toàn.

### 7.4. Ưu tiên ứng dụng tự đóng hoặc reopen

Các hướng thường phù hợp, theo khả năng ứng dụng:

1. Kết thúc tác vụ hoặc đóng tài liệu bình thường.
2. Dùng chức năng reopen log đã được ứng dụng công bố.
3. Áp dụng quy trình rotation có phối hợp giữa trình quản lý log và writer.
4. Dừng hoặc khởi động lại dịch vụ theo kế hoạch khi không có cơ chế nhẹ hơn phù hợp.
5. Đánh giá phương án khẩn cấp nếu dịch vụ không phản hồi, với phạm vi và tác động rõ ràng.

Không có một tín hiệu chung vừa bảo đảm reopen cho mọi ứng dụng vừa không gây dừng. Không gửi HUP, USR1 hoặc TERM theo thói quen chỉ vì đã dùng tín hiệu đó với phần mềm khác.

## 8. Ca thường gặp: log rotation chưa phối hợp

### 8.1. Vì sao xóa log không làm writer chuyển sang tệp mới?

Writer đã mở descriptor tới đối tượng cũ. Dọn tên cũ hoặc tạo lại tên log chỉ thay đổi cây thư mục, không tự đổi descriptor trong tiến trình.

Nếu công cụ rotation đổi tên rồi tạo log mới, writer phải có cơ chế chuyển sang tệp mới. Nếu writer chưa chuyển mà tệp cũ bị xóa, phần dữ liệu tiếp tục ghi có thể không còn thấy qua tên bình thường.

Vì thế, cần kiểm tra cả cấu hình rotation và hành vi writer. Đừng chỉ giảm số ngày giữ log rồi coi vấn đề đã được giải quyết.

### 8.2. Ví dụ ứng dụng có cơ chế reopen riêng

Tài liệu Nginx mô tả `USR1` dùng để mở lại log trong quy trình của Nginx, còn các tín hiệu khác có mục tiêu khác. Đây là ví dụ về việc phải dùng cơ chế đúng ứng dụng và đúng master/instance. [Tài liệu điều khiển Nginx](https://nginx.org/en/docs/control.html)

Bài không yêu cầu gửi tín hiệu cho Nginx thật. Nếu đang quản trị một ứng dụng cụ thể, đọc tài liệu phiên bản và cách đóng gói đang dùng, xác định instance cùng quy trình quản lý trước khi thao tác.

Một yêu cầu gửi thành công chưa chứng minh mọi log đã reopen đúng. Cần đối chiếu descriptor cũ đã mất, tên log hiện tại đúng quyền và log mới tiếp tục nhận dữ liệu hợp lệ.

### 8.3. copytruncate có đánh đổi

`logrotate` có cách copy rồi truncate tại chỗ cho một số writer không thể được yêu cầu đóng log. Tài liệu công cụ nêu khoảng đua giữa copy và truncate, có thể làm mất một phần log. [Tài liệu logrotate](https://man7.org/linux/man-pages/man8/logrotate.8.html)

Do đó, không đổi mọi cấu hình sang `copytruncate` như một cách chữa chung. Phải xác định mức chấp nhận mất dữ liệu, đặc điểm writer, nhu cầu lưu log và các lựa chọn ứng dụng hỗ trợ.

Trên máy có quản lý cấu hình, sửa đúng nguồn cấu hình được quản lý và kiểm thử phạm vi cụ thể. Không chạy force rotation toàn bộ log chỉ để thử một thay đổi chưa đánh giá.

### 8.4. Reload, reopen và restart không là một từ

- Reload thường liên quan việc nạp lại cấu hình theo cơ chế dịch vụ.
- Reopen là ứng dụng đóng/mở lại tài nguyên như log theo giao thức nó hỗ trợ.
- Restart kết thúc rồi khởi tạo lại phần dịch vụ được quản lý, với tác động tới công việc.

Có ứng dụng gộp một số hành vi, có ứng dụng không. Không kết luận một lệnh `systemctl reload` sẽ đóng mọi tệp vô danh. Đọc cấu hình và tài liệu của chính unit/application.

Nếu phải restart, xác minh tình trạng và dữ liệu sau restart, không chỉ xem tiến trình mới đã xuất hiện.

## 9. Những cách xử lý dễ làm mất dữ liệu hoặc sai mục tiêu

### 9.1. Không truncate qua proc như bước mặc định

Ghi rỗng hoặc truncate `/proc/PID/fd/N` có thể làm thay đổi chính đối tượng ứng dụng đang dùng. Nó không bảo toàn nội dung và không tự làm ứng dụng đóng descriptor.

Nếu writer không dùng chế độ append, vị trí ghi hiện tại của nó còn có thể nằm xa đầu tệp sau khi bị truncate từ bên ngoài. Lần ghi sau có thể tạo khoảng trống lớn hoặc gây hành vi không phù hợp với định dạng.

Với cơ sở dữ liệu, tệp ánh xạ bộ nhớ hoặc cấu trúc ứng dụng, thao tác này có thể gây hỏng dữ liệu hoặc lỗi tiến trình. Bài không đưa lệnh truncate descriptor để người học sao chép như cách chữa disk full.

### 9.2. Không kill mọi PID từ danh sách

Một PID có thể phục vụ nhiều tài nguyên và nhiều người dùng. Kết thúc mạnh có thể làm mất công việc chưa ghi, ngắt giao dịch hoặc bỏ qua xử lý đóng tài nguyên của ứng dụng.

Danh sách lsof là dữ kiện để phân tích. Nó không phải danh sách mục tiêu được phép dừng. Nếu cần dừng dịch vụ, dùng cơ chế quản lý đúng phạm vi và kế hoạch đã được cấp quyền.

Sau một lần restart, kiểm tra có worker cũ hoặc tiến trình ngoài unit vẫn giữ tệp không. Đừng giả định tất cả PID có tên giống nhau thuộc cùng một lần chạy.

### 9.3. Xóa mục proc không phải đóng FD từ xa

Các mục trong `/proc/PID/fd` là giao diện quan sát và truy cập tham chiếu của tiến trình. Không dùng lệnh xóa mục đó với kỳ vọng sẽ đóng descriptor trong bảng của ứng dụng.

Muốn ứng dụng đóng tài nguyên, ưu tiên chính ứng dụng thực hiện hoặc kết thúc phần công việc theo cơ chế quản lý. Các kỹ thuật sửa trạng thái tiến trình từ ngoài cần chuyên môn và không thuộc quy trình cơ bản này.

### 9.4. Không xóa cache hay sửa filesystem để chữa một tham chiếu còn sống

Tệp vẫn được tiến trình dùng không phải chỉ là cache có thể xóa để thu hồi. Thao tác đồng bộ cũng không tự đóng người dùng tài nguyên.

Không chạy fsck trên filesystem đang phục vụ công việc chỉ vì `df` và `du` lệch nhau. Trước hết xác định mô hình dữ liệu, phạm vi đo và tham chiếu hiện tại.

Khởi động lại cả máy có thể làm nhiều tham chiếu biến mất, nhưng ảnh hưởng rộng và làm mất đường truy cập dữ liệu cần phục hồi. Nó không thay thế điều tra nguyên nhân và sửa quy trình log.

## 10. Thực hành: shell giữ tệp sau khi mất tên

### 10.1. Thiết kế lab

Một phiên Bash sẽ:

1. Tạo tệp dữ liệu 8 MiB trong thư mục lab mới.
2. Mở tệp bằng một descriptor do Bash cấp.
3. Ghi nhận danh tính đối tượng.
4. Xóa tên tệp nhưng giữ descriptor.
5. Dùng lsof hoặc proc để quan sát.
6. Tạo tệp mới tại cùng tên cũ và so sánh hai đối tượng.
7. Sao chép nội dung còn được giữ sang tên phục hồi trong lab.
8. Đóng descriptor của chính shell.
9. Xác minh và dọn các tên lab cụ thể.

Không có tiến trình nền ghi liên tục, không có tín hiệu gửi tới dịch vụ, không có dữ liệu vận hành. Tệp là dữ liệu nhị phân; không dùng cat để in nó lên terminal.

### 10.2. Điều kiện

- Đang dùng Bash tương tác dưới tài khoản thường.
- Có ít nhất vài chục MiB trống cho tệp nguồn và bản phục hồi.
- Có quyền tạo một thư mục mới trong thư mục cá nhân.
- Có các công cụ `mktemp`, `dd`, `stat`, `readlink`, `cp`, `cmp`.
- Có `lsof` nếu muốn quan sát bằng công cụ này; nếu thiếu, vẫn có thể dùng proc của chính shell.
- Giữ nguyên phiên Bash trong suốt lab.

Không dùng sudo trong lab. Nếu môi trường ngăn truy cập proc của chính tiến trình, ghi nhận giới hạn và dừng nhánh đó. Không gỡ chính sách bảo vệ máy để ép bài chạy.

Không dán cả bài vào một script tự động. Sau mỗi nhóm, xác nhận lệnh thành công và trạng thái đúng rồi mới làm tiếp.

### 10.3. Mở một phiên Bash riêng cho lab

Có thể bắt đầu một shell riêng để giới hạn các biến và descriptor:

```bash
bash --noprofile --norc
```

Từ đây, làm các lệnh sau trong chính shell mới đó. Cuối bài mới thoát shell. Đừng chuyển sang terminal khác rồi dùng `/proc/self` như thể nó vẫn chỉ shell đang giữ tệp.

Bash hỗ trợ mở descriptor bằng cú pháp gắn biến và đóng descriptor trong chính shell. Đây là tính năng Bash, không phải cú pháp có thể dùng nguyên cho mọi shell. [Tài liệu Bash về redirection](https://man7.org/linux/man-pages/man1/bash.1.html)

### 10.4. Tạo thư mục mới và ghi nhận filesystem

```bash
lab=$(mktemp -d "$HOME/deleted-open-lab.XXXXXX")
printf 'Thu muc lab: %s\n' "$lab"
ls -ld -- "$lab"
```

Chỉ tiếp tục nếu đường trả về đúng mẫu dưới thư mục cá nhân và là thư mục mới. Không thay biến thành đường dẫn đã có dữ liệu.

```bash
findmnt --target "$lab" -o TARGET,SOURCE,FSTYPE,OPTIONS
df -B1 -- "$lab"
du -B1 -s -- "$lab"
```

Các số này là mốc quan sát. Tác vụ khác trên cùng filesystem có thể làm `df` thay đổi; không coi lab nhỏ là phép đo toàn hệ thống cô lập.

### 10.5. Tạo một tệp 8 MiB

```bash
file="$lab/held.bin"

dd if=/dev/urandom of="$file" bs=1M count=8 conv=excl status=none
```

`if=/dev/urandom` là nguồn đọc, `of` là tệp lab. `conv=excl` làm thao tác từ chối khi đích đã tồn tại thay vì ghi đè nó.

Chỉ dùng kích thước nhỏ. Dữ liệu ngẫu nhiên giúp giảm yếu tố nén mạnh như tệp toàn 0, nhưng lab không kiểm tra tính ngẫu nhiên hay sức khỏe thiết bị.

Xem thông tin:

```bash
stat -c 'type=%F dev=%d inode=%i links=%h size=%s blocks=%b block_unit=%B' -- "$file"
du -B1 -- "$file"
```

Kích thước logic dự kiến là `8388608` byte. Link count dự kiến là `1` trong cây lab mới. Nếu kết quả khác, dừng để tìm nguyên nhân trước khi xóa tên.

### 10.6. Mở tệp và lưu đúng PID shell

Mở tệp đọc/ghi mà không truncate:

```bash
exec {held_fd}<>"$file"
holder_pid=$BASHPID
fd_path="/proc/$holder_pid/fd/$held_fd"

printf 'PID shell=%s, FD=%s\n' "$holder_pid" "$held_fd"
readlink -- "$fd_path"
stat -L -c 'type=%F dev=%d inode=%i links=%h size=%s' -- "$fd_path"
```

`held_fd` chứa số descriptor do Bash cấp. Đừng giả định nó luôn là `10` hoặc một con số mẫu.

`holder_pid` được gán trực tiếp trong shell đang giữ tệp. Không dùng đường `/proc/self/fd/...` trong một lệnh ngoài rồi mặc định self là shell: với lệnh ngoài, self có thể là chính chương trình đang truy cập proc.

Ghi nhận danh tính để đối chiếu:

```bash
held_identity=$(stat -L -c '%d:%i' -- "$fd_path")
printf 'Doi tuong dang giu: %s\n' "$held_identity"
```

Các lệnh ngoài có thể tạm thừa kế tài nguyên theo cách shell/công cụ xử lý; không khởi chạy công việc nền trong lab. Mục tiêu là giữ phiên đơn giản và để các lệnh quan sát kết thúc trước bước sau.

### 10.7. Xóa đúng tên lab

Kiểm tra lại đường trước khi xóa:

```bash
printf 'Ten se xoa: %s\n' "$file"
stat -c 'dev=%d inode=%i links=%h size=%s' -- "$file"
```

Sau khi đối chiếu với `held_identity` và xác nhận đó là tệp lab, thực hiện:

```bash
rm -- "$file"
```

`rm` ở đây chỉ gỡ tên tệp đã chỉ định, không dùng wildcard và không dùng xóa đệ quy.

Kiểm tra tên đã mất và đối tượng còn được giữ:

```bash
ls -l -- "$file"
readlink -- "$fd_path"
stat -L -c 'type=%F dev=%d inode=%i links=%h size=%s blocks=%b block_unit=%B' -- "$fd_path"
```

Kỳ vọng:

- `ls` báo không có tên tệp đó.
- `readlink` có thể hiển thị tên cũ kèm dấu đã xóa.
- `stat -L` qua descriptor vẫn xem được tệp thường.
- Danh tính cặp thiết bị/inode giữ nguyên.
- Link count trở thành `0`.

Lỗi `ls` ở bước này là kết quả dự kiến; lỗi truy cập proc hoặc danh tính thay đổi là tình huống cần dừng điều tra.

### 10.8. Dùng lsof cho chính shell nếu có

```bash
lsof -nP -a -p "$holder_pid" +L1
```

Đối chiếu số FD, inode và kiểu. Không thêm sudo để quét mọi ứng dụng nếu mục tiêu hiện tại chỉ là lab của chính mình.

Nếu công cụ không có, dùng các dữ kiện proc vừa thu thập. Đừng báo lsof “không tìm thấy tệp” khi thực tế là chương trình lsof không tồn tại.

### 10.9. So sánh thư mục và trạng thái filesystem

```bash
du -B1 -s -- "$lab"
df -B1 -- "$lab"
```

`du` không thể đi qua tên đã gỡ trong cây lab. Đối tượng còn được shell giữ vẫn tồn tại và có cấp phát được báo qua stat.

Mức giảm hoặc giữ nguyên của `df` có thể khó nhìn trên một filesystem lớn đang hoạt động. Tiêu chí chính là trạng thái đối tượng có link count `0` vẫn truy cập được qua descriptor, không phải một mức chênh chính xác bắt buộc.

Không tăng kích thước lab tới hàng chục GiB chỉ để làm con số `df` dễ thấy hơn.

### 10.10. Tạo lại cùng tên cũ

Tạo một tệp văn bản nhỏ ở đường tên đã mất:

```bash
printf 'Day la tep moi o cung ten cu.\n' > "$file"
```

Xem cả hai:

```bash
stat -c 'dev=%d inode=%i links=%h size=%s name=%n' -- "$file"
stat -L -c 'dev=%d inode=%i links=%h size=%s name=%n' -- "$fd_path"
```

Kỳ vọng tệp mới khác inode, có tên và link count `1`, kích thước nhỏ. Tệp được giữ qua descriptor vẫn là đối tượng 8 MiB, link count `0`.

Đây là bằng chứng rằng tạo lại cùng đường dẫn không gắn descriptor cũ sang tệp mới. Không cần viết thêm vào tệp cũ để chứng minh mối quan hệ đã khác.

### 10.11. Bảo toàn nội dung còn được giữ

Lab dùng tệp thường ổn định, không có writer đang sửa, và đã biết trước kích thước nhỏ. Chuẩn bị tên phục hồi mới trong cùng thư mục lab:

```bash
recovered="$lab/recovered.bin"
```

Xác nhận tên này chưa tồn tại:

```bash
ls -ld -- "$recovered"
```

Không tồn tại là trạng thái dự kiến; nếu đã có đối tượng, dừng để chọn quy trình phù hợp, không ghi đè.

Kiểm tra lại tệp nguồn:

```bash
current_identity=$(stat -L -c '%d:%i' -- "$fd_path")
printf 'Ban dau=%s hien tai=%s\n' "$held_identity" "$current_identity"
stat -L -c 'type=%F links=%h size=%s' -- "$fd_path"
```

Chỉ tiếp tục nếu vẫn là đúng tệp thường 8 MiB đã giữ, link count `0`. Tạo đích mới bằng chế độ từ chối clobber, sau đó để cat đọc tệp nguồn ổn định:

```bash
(
  umask 077
  set -o noclobber
  cat -- "$fd_path" > "$recovered"
)
```

Nếu lệnh lỗi, kiểm tra đích thực tế và không coi bản phục hồi đạt. Tệp đích có thể đã được tạo nhưng chưa đủ dữ liệu nếu bước đọc/ghi thất bại. Đây không phải phép copy nguyên tử.

Trong lab, nguồn và đích cùng filesystem vì có đủ chỗ và dữ liệu nhỏ. Với sự cố disk full thực tế, phải chọn đích đủ dung lượng phù hợp trước; không áp dụng nguyên lựa chọn vị trí này.

Kiểm tra:

```bash
stat -c 'type=%F links=%h size=%s name=%n' -- "$recovered"
cmp -- "$fd_path" "$recovered"
```

Nội dung bằng nhau và lệnh thành công là bằng chứng của lần đọc kiểm tra này. Nó không tự bảo toàn ACL, thời gian hoặc mọi metadata của tệp cũ. Tệp lab nhị phân không cần in nội dung lên terminal.

### 10.12. Đóng descriptor trong chính shell

Sau khi không cần giữ đối tượng cũ và đã kiểm tra bản phục hồi:

```bash
exec {held_fd}>&-
```

Lệnh đóng descriptor được ghi trong biến `held_fd` của chính Bash. Nó không phải cách đóng FD của một PID bất kỳ từ xa.

Kiểm tra đường descriptor cũ đã lưu:

```bash
readlink -- "$fd_path"
stat -L -- "$fd_path"
```

Trong lab không có bên giữ khác, đường cũ thường không còn tham chiếu hợp lệ. Nếu nó xuất hiện trở lại với đối tượng khác, có thể số FD đã được dùng lại; đối chiếu danh tính thay vì chỉ kiểm tra tên mục tồn tại.

Không lặp thao tác đóng bằng một số FD đoán được. Biến và đường đã lưu chỉ phục vụ phiên lab hiện tại.

### 10.13. Xác minh nội dung mới và bản phục hồi còn độc lập

```bash
cat -- "$file"
stat -c 'type=%F dev=%d inode=%i links=%h size=%s name=%n' -- "$file" "$recovered"
df -B1 -- "$lab"
du -B1 -s -- "$lab"
```

Tệp nhỏ ở tên cũ và bản phục hồi vẫn tồn tại. Dữ liệu đối tượng đã unlink không còn cần cho lab sau khi tham chiếu cuối kết thúc, nhưng đích phục hồi vẫn chiếm chỗ.

Vì có bản phục hồi 8 MiB trên cùng filesystem, đừng kỳ vọng kết quả cuối `df` trở về đúng trước lúc tạo tệp nguồn. Những tệp còn tên cũng có dung lượng thực cần tính.

### 10.14. Dọn các đối tượng đã biết

Nếu descriptor còn mở do bỏ qua bước đóng, đóng đúng descriptor của lab trước. Kiểm tra lại:

```bash
printf 'Thu muc se don: %s\n' "$lab"
ls -la -- "$lab"
```

Chỉ khi còn đúng các tệp lab đã tạo:

```bash
rm -- "$file" "$recovered"
rmdir -- "$lab"
```

Nếu bản phục hồi chưa được tạo ở nhánh đã làm, chỉ xóa tên thực sự có và đã xác minh. Nếu `rmdir` báo chưa rỗng, dừng để xem nội dung; không chuyển sang xóa đệ quy.

Sau khi hoàn tất, thoát shell lab:

```bash
exit
```

Thoát shell làm mất trạng thái phiên lab. Không dùng nó như giải pháp chung cho dịch vụ thật; lab được thiết kế để chính shell là bên giữ và có vòng đời do người học kiểm soát.

## 11. Khi kết quả không giống tình huống log đơn giản

### 11.1. Chỉ còn mapping, không có FD số tương ứng

Một tiến trình có thể giữ mapping của tệp sau khi descriptor ban đầu đã đóng. Khi đó, tìm trong `/proc/PID/fd` không nhất thiết thấy một số để copy như ví dụ.

`/proc/PID/maps` mô tả các vùng ánh xạ, gồm thông tin thiết bị, inode và đường dẫn khi có. Dấu đã xóa trong phần pathname cần được diễn giải cùng dữ kiện khác, không phải một đường dẫn phục hồi tự động. [Tài liệu proc_pid_maps](https://man7.org/linux/man-pages/man5/proc_pid_maps.5.html)

Nếu đối tượng là thư viện hoặc chương trình cũ sau cập nhật, việc tiến trình còn dùng phiên bản đã nạp không tự chứng minh rò rỉ FD. Cần đánh giá kế hoạch nạp lại phiên bản và tác động của dịch vụ theo quy trình bảo trì.

Không truncate một tệp được mapping để thử giải phóng dung lượng. Không áp dụng quy trình copy FD cho một entry `mem` hoặc `txt` như thể đó luôn là số descriptor thông thường.

### 11.2. Tệp tạm vô danh có thể là chủ đích

Ứng dụng có thể cố ý tạo tệp tạm, bỏ tên và tiếp tục dùng nó qua descriptor. Đây là kỹ thuật quản lý vòng đời, không mặc định là lỗi.

Đánh giá mức dung lượng, thời gian tồn tại, mức tăng trưởng và nhu cầu ứng dụng. Tệp nhỏ ổn định phục vụ công việc hợp lệ khác với log tăng vô hạn do rotation sai.

Nếu muốn theo dõi lặp lại, xây dựng quan sát theo đối tượng và dịch vụ, có ngưỡng phù hợp. Không tạo cảnh báo cho mọi entry không còn tên mà không xét vai trò.

### 11.3. Không đủ quyền xem proc

Cấu hình proc như `hidepid` và các kiểm tra quyền có thể làm người dùng không thấy hoặc không đọc được dữ liệu tiến trình khác. Quyền root trong một môi trường con cũng không tự đồng nghĩa nhìn toàn host. [Tài liệu proc](https://man7.org/linux/man-pages/man5/proc.5.html)

Kết quả `Permission denied` là giới hạn quan sát. Không sửa mount proc, giảm chính sách bảo vệ hoặc mở rộng sudo chỉ để chạy được một ví dụ.

Thu thập phần bằng chứng được phép, xác định cấp quản lý cần hỗ trợ và chuyển yêu cầu cụ thể: PID trong môi trường nào, filesystem nào đang đầy, phép quan sát nào bị chặn.

### 11.4. Đối tượng biến mất giữa các lệnh

Nếu FD hoặc PID biến mất, có thể ứng dụng vừa đóng, thay tài nguyên hoặc thoát. Không suy ra dữ liệu đã được lưu đúng nơi chỉ vì đường proc không còn.

Kiểm tra dịch vụ và dung lượng sau đó. Nếu cần phục hồi nội dung, sự biến mất có thể làm mất đường truy cập còn lại; ghi nhận giới hạn, không bịa một bản phục hồi đã có.

Nếu mục tiêu là giải phóng dung lượng, xác nhận filesystem liên quan và nguồn ghi hiện tại. Có thể đối tượng cũ đã mất nhưng một đối tượng mới đang tăng nhanh.

### 11.5. Không tìm thấy ứng viên nhưng filesystem vẫn đầy

Quay lại cây giả thuyết:

1. Có đang quan sát đúng filesystem và đúng host không?
2. Quyền quét và proc có đầy đủ không?
3. Phạm vi `du` có bằng filesystem cần so không?
4. Có tệp còn tên ở ngoài thư mục đã đo không?
5. Có dữ liệu bị mount che hoặc có snapshot/chia sẻ lưu trữ không?
6. Có vấn đề inode, quota hoặc hạch toán riêng của hệ thống tệp không?
7. Dữ liệu có thay đổi mạnh giữa hai lần đo không?

Không tiếp tục xóa hoặc restart nhiều dịch vụ một cách thử sai. Mỗi hành động cần gắn với một giả thuyết và bằng chứng kiểm tra được.

## 12. Quy trình vận hành để bàn giao

### 12.1. Phiếu xác minh ban đầu

Một phiếu điều tra có thể gồm:

```text
Thời điểm quan sát:
Máy / môi trường / namespace:
Filesystem bị ảnh hưởng:
Đường dùng để kiểm tra df:
Triệu chứng ứng dụng:

PID và thời điểm bắt đầu:
Tài khoản / unit / chủ quản:
FD hoặc loại tham chiếu:
Kiểu đối tượng:
Thiết bị / inode:
Link count:
Kích thước logic:
Khối cấp phát và đơn vị:

Các bên khác giữ cùng đối tượng:
Dữ liệu có cần bảo toàn không:
Giới hạn quyền hoặc phạm vi quan sát:
Hành động tiếp theo đã được cấp quyền:
```

Không cần đăng toàn bộ lsof của máy lên kênh công khai. Đầu ra có thể chứa tên người dùng, đường dẫn nội bộ, thông tin dịch vụ hoặc dữ liệu nhạy cảm.

### 12.2. Chọn và thực hiện hành động

Trước hành động, đối chiếu lại danh tính tiến trình và đối tượng. Nếu cần giữ dữ liệu, hoàn thành bản sao có kiểm tra và ghi rõ giới hạn nhất quán trước khi mất tham chiếu cuối.

Với hành động ứng dụng:

- Ghi tên cơ chế chính thức sẽ dùng.
- Xác định instance hoặc unit cụ thể.
- Biết tác động tới công việc và cách quan sát thành công.
- Có phương án xử lý khi reopen hoặc restart thất bại.
- Chỉ thực hiện trong phạm vi đã được phép.

Một lệnh hợp lệ cú pháp không thay thế quyết định nghiệp vụ về việc có thể ngắt dịch vụ lúc đó hay không.

### 12.3. Xác minh sau hành động

Cần kiểm tra song song ba lớp:

| Lớp | Dấu hiệu cần xem |
|---|---|
| Đối tượng cũ | Còn PID/FD/mapping giữ không; danh tính còn đúng không |
| Dung lượng | Filesystem cần xử lý đã thay đổi ra sao; số liệu có cùng đơn vị và phạm vi không |
| Ứng dụng | Hoạt động bình thường, công việc tiếp tục, log mới hoặc dữ liệu mới đúng đích |

Nếu chỉ thấy `df` giảm mà ứng dụng không ghi được log mới, chưa thể coi sự cố đã xử lý hoàn chỉnh. Nếu ứng dụng chạy nhưng tệp cũ vẫn tăng, chưa đạt mục tiêu giải phóng và khắc phục nguyên nhân.

Một số cơ chế thu hồi/hạch toán cần thời gian hoặc công cụ chuyên biệt. Ghi nhận trạng thái sau thao tác và giới hạn, không hứa số byte chính xác mà dữ kiện chưa chứng minh.

### 12.4. Ngăn lặp lại

Các việc cải thiện thường nằm ở quy trình:

- Dùng đúng cơ chế reopen log của ứng dụng.
- Kiểm tra cấu hình rotation, quyền tạo log mới và xử lý lỗi của hook liên quan.
- Theo dõi dung lượng, inode và tốc độ tăng ở filesystem cần thiết.
- Cảnh báo tệp không còn tên đang tăng bất thường theo dịch vụ.
- Kiểm thử việc chuyển log trong môi trường thử nghiệm.
- Có hướng dẫn bảo toàn dữ liệu trước khi dừng ứng dụng khi mất tên là sự cố.

Không cần restart định kỳ một dịch vụ chỉ để che hiện tượng khi nguyên nhân là rotation sai. Một thay đổi quy trình có kiểm chứng thường giải quyết bền hơn việc dọn sự cố lặp lại.

## 13. Tình huống tự phân tích

Mỗi tình huống độc lập. Trước khi đọc phần tự đối chiếu, nêu kết luận có thể rút ra và dữ kiện cần thu thập thêm.

### Tình huống 1 — Đã xóa log nhưng df không giảm

Một người xóa log 3 GiB. Tên biến mất khỏi thư mục, `df` của filesystem chứa log vẫn gần đầy. `lsof` cho thấy tệp thường có link count `0` và một writer còn giữ.

**Cần trả lời:** Vì sao tình trạng có thể xảy ra? Nên làm gì trước nếu log cần phục vụ điều tra?

### Tình huống 2 — Ba dòng giống nhau

Danh sách có ba dòng ở hai PID, cùng thiết bị và inode, mỗi dòng hiển thị size 1 GiB.

**Cần trả lời:** Có thể báo tổng cần giải phóng là 3 GiB không? Đóng FD đầu tiên đã đủ chưa?

### Tình huống 3 — Tạo lại app.log

Ứng dụng giữ log cũ đã unlink. Người quản trị tạo tệp mới tại cùng tên và chỉnh quyền đúng, nhưng tệp mới không tăng.

**Cần trả lời:** Vì sao cùng tên chưa đủ? Dữ kiện nào phân biệt hai tệp và cơ chế nào cần tìm ở ứng dụng?

### Tình huống 4 — lsof không có dòng nào

Một tài khoản thường chạy lsof trong container và không thấy tệp đã xóa. Filesystem của host vẫn đầy.

**Cần trả lời:** Có thể kết luận host không có tệp dạng này không? Cần xác định phạm vi nào?

### Tình huống 5 — Chỉ có mapping thư viện

Sau cập nhật phần mềm, một tiến trình dùng thư viện đã bị thay tên/xóa khỏi đường cũ. Công cụ báo tham chiếu ánh xạ nhưng không có FD số phù hợp trong danh sách proc.

**Cần trả lời:** Vì sao điều đó có thể hợp lệ? Có nên áp dụng lệnh copy hoặc truncate FD theo mẫu không?

### Tình huống 6 — Mất đường proc

Trong lúc điều tra, FD `7` biến mất rồi xuất hiện lại, nhưng inode khác. Người quản trị định dùng đường proc đã lưu để sao chép nội dung cũ.

**Cần trả lời:** Rủi ro là gì? Cần xử lý báo cáo và bước tiếp theo ra sao?

### Tình huống 7 — Đĩa đầy và đích recovery cùng đĩa

Một tệp không còn tên 20 GiB cần giữ. Người quản trị dự định copy vào thư mục `recovery` mới trên chính filesystem chỉ còn 100 MiB trống.

**Cần trả lời:** Vì sao tên thư mục mới không giải quyết dung lượng? Cần chuẩn bị gì trước khi copy?

### Tình huống 8 — Restart xong nhưng chưa hết bên giữ

Master mới đã chạy, nhưng một worker cũ vẫn còn giữ tệp vô danh. Người quản trị xem trạng thái master và kết luận đã xong.

**Cần trả lời:** Còn thiếu phép xác minh nào? Vì sao PID mới không tự chứng minh tham chiếu cũ đã mất?

### Tình huống 9 — Log đã đổi tên nhưng chưa unlink

Ứng dụng tiếp tục ghi `app.log.1` sau rotation. Tệp còn tên và link count `1`. Bộ lọc `+L1` không chọn nó.

**Cần trả lời:** Bộ lọc có sai không? Tình huống cần điều tra theo hướng nào?

### Tình huống 10 — Chỉ mở đọc

Một công cụ phân tích mở đọc tệp lớn. Writer đã thoát, tên tệp bị xóa, nhưng dung lượng chưa thu hồi. Công cụ phân tích vẫn giữ tệp.

**Cần trả lời:** Một reader có thể là bên giữ cuối không? Có cần kết luận reader đã tạo ra tệp lớn không?

## 14. Tự đối chiếu các tình huống

### Tình huống 1

Xóa tên cuối không tự đóng descriptor. Đối tượng còn được writer giữ nên vẫn tồn tại, thậm chí còn tăng nếu writer tiếp tục ghi.

Nếu log cần giữ, xác minh đúng tệp, đưa nội dung cần thiết sang đích đủ chỗ theo quy trình nhất quán phù hợp trước khi mất tham chiếu cuối. Sau đó chọn cơ chế reopen hoặc kết thúc sử dụng của đúng ứng dụng và xác minh lại.

### Tình huống 2

Không cộng theo số dòng. Ba tham chiếu cùng đối tượng cần được gộp theo danh tính trong lần quan sát. Size logic cũng chưa phải lượng vật lý chắc chắn thu hồi.

Đóng một FD chưa đủ nếu hai tham chiếu còn lại hoặc mapping khác vẫn tồn tại. Cần phối hợp mọi bên giữ liên quan.

### Tình huống 3

Tệp mới ở cùng tên là đối tượng khác. Descriptor writer đã mở vẫn chỉ tệp cũ; tạo tên mới không thay bảng descriptor của nó.

Đối chiếu thiết bị, inode và link count của tên mới với đối tượng qua proc. Tìm cơ chế reopen log hoặc quy trình ứng dụng hỗ trợ, không tiếp tục chỉnh quyền lặp lại khi vấn đề là writer chưa chuyển đối tượng.

### Tình huống 4

Không thể kết luận cho host. Lệnh chỉ quan sát trong phạm vi PID, mount và quyền của môi trường đang chạy, còn có thể chịu giới hạn proc.

Cần quan sát từ cấp quản lý host hoặc môi trường có quyền phù hợp, đối chiếu đúng filesystem và cách ánh xạ PID. Không dùng số PID trong container để tác động lên host theo suy đoán.

### Tình huống 5

Mapping có thể tiếp tục sau khi FD dùng để tạo mapping đã đóng. Thư viện cũ được dùng sau cập nhật cũng cần được đánh giá theo vòng đời tiến trình, không tự coi là rò rỉ FD.

Không áp dụng mẫu FD số khi không có đối tượng phù hợp. Đánh giá bảo trì dịch vụ và phiên bản đang nạp; không truncate tệp mapping để thu hồi.

### Tình huống 6

Số FD đã được dùng lại cho đối tượng khác. Đường proc giống nhau không bảo đảm nội dung cũ.

Dừng thao tác copy theo thông tin cũ, ghi rõ đối tượng đã thay đổi và xem còn tham chiếu nào tới inode cũ trong phạm vi được phép không. Không báo khôi phục thành công nếu đã copy một đối tượng mới không liên quan.

### Tình huống 7

Một thư mục mới trên cùng filesystem vẫn dùng cùng quỹ dung lượng. Copy có thể thất bại giữa chừng hoặc làm cạn thêm tài nguyên.

Chuẩn bị đích đủ chỗ trên nơi phù hợp, xác minh mount thực tế và bảo mật đích. Nếu không có chỗ, cần quyết định bảo toàn và giảm nguồn ghi theo kế hoạch, không khởi động copy lớn rồi mới tính tiếp.

### Tình huống 8

Cần kiểm tra tham chiếu tới đối tượng cũ trên tất cả bên giữ liên quan và tình trạng filesystem, đồng thời kiểm tra hoạt động ứng dụng.

Master mới không tự đóng tài nguyên của worker cũ còn sống. Phải xác định vòng đời worker đó và xử lý bằng cơ chế đúng ứng dụng, không kill hàng loạt dựa vào tên giống nhau.

### Tình huống 9

Bộ lọc đúng mục tiêu link count nhỏ hơn `1`; tệp còn một tên không thuộc nhóm ấy.

Đây là vấn đề chuyển log/rotation. Cần xem writer đang ghi đối tượng nào, quy trình reopen và thứ tự xử lý tên lưu trữ, thay vì chỉ quét tệp đã unlink.

### Tình huống 10

Reader có thể giữ đối tượng sống sau khi tên cuối bị gỡ. Việc giữ không yêu cầu nó còn ghi.

Không suy ra reader là nguồn sinh dữ liệu hoặc người đã xóa tên. Phối hợp kết thúc việc đọc theo công việc, bảo toàn dữ liệu nếu cần, rồi kiểm tra tham chiếu cuối và dung lượng.

## 15. Danh sách kiểm tra trước khi kết luận

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Có đúng vấn đề filesystem không? | Mount, đường đo, lỗi ứng dụng và phạm vi df/du |
| Có đúng tệp không còn tên không? | Tệp thường, link count, thiết bị/inode, trạng thái tham chiếu |
| Có đúng tiến trình không? | PID hiện tại, thời điểm bắt đầu, người dùng và chủ quản |
| Có đếm trùng không? | Nhiều FD/PID cùng một đối tượng |
| Có thể còn tham chiếu khác không? | Worker, tiến trình khác, mapping và giới hạn quan sát |
| Dữ liệu cần giữ chưa? | Đích phù hợp, nội dung ổn định, bản sao có kiểm tra |
| Hành động có đúng ứng dụng không? | Reopen/hoàn tất công việc/dừng theo cơ chế hỗ trợ |
| Sau xử lý đã đạt chưa? | Tham chiếu cũ, dung lượng và ứng dụng đều được kiểm tra |
| Có ngăn lặp lại chưa? | Rotation, quyền log mới, cảnh báo và hướng dẫn vận hành |

Phát hiện tệp đã xóa còn mở là công việc theo dõi **đối tượng đang sống**, không chỉ tìm một chuỗi đường dẫn đã mất. Khi liên hệ đúng tiến trình, tham chiếu và filesystem, người quản trị có thể bảo toàn phần dữ liệu cần thiết, giải phóng tài nguyên bằng cơ chế phù hợp và sửa nguyên nhân mà không biến một sự cố dung lượng thành mất dữ liệu.
