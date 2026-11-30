# Theo dõi vị trí đọc, log rotation và tệp bị truncate

Thu thập log không kết thúc ở việc Agent đọc được file lần đầu. Khi ứng dụng xoay vòng file, thu nhỏ file hoặc Agent khởi động lại, cần xác định nó sẽ tiếp tục ở đâu và những byte nào còn tồn tại để đọc. Nếu chỉ kiểm tra “có log mới trên Datadog”, bạn có thể bỏ sót một khoảng dữ liệu mất hoặc một lô bị đọc lại.

Bài này tập trung vào file log do Datadog Agent theo dõi. Ví dụ về inode và file descriptor dùng mô hình Linux; trên Windows hoặc filesystem mạng, cơ chế nhận diện và vòng đời file có khác biệt cần kiểm chứng theo nền tảng.

## 1. Đường dẫn không phải toàn bộ danh tính file

Một đường dẫn như `/var/log/checkout/app.log` là tên dùng để tìm file. Sau rotation, cùng đường dẫn đó có thể trỏ đến một file mới.

| Khái niệm | Ý nghĩa |
|---|---|
| Path | Tên đường dẫn được cấu hình để tìm file |
| File identity | Cách hệ điều hành hoặc collector phân biệt file thực tế |
| Inode trên Linux | Một thành phần nhận diện đối tượng file trong filesystem |
| File descriptor | Handle mà tiến trình đã mở để đọc hoặc ghi |
| Offset | Vị trí byte trong nội dung file |
| Checkpoint hoặc registry | Trạng thái được lưu để biết nên tiếp tục từ đâu |

Không dùng mỗi số inode làm danh tính toàn cục: còn có filesystem, khả năng tái sử dụng và các chi tiết của collector. Tùy phiên bản, Agent có thể dùng thêm thông tin nhận diện nội dung. Khi điều tra, ghi cả path, filesystem, identity quan sát được và phiên bản Agent.

Một trường hợp phổ biến:

```text
Trước rotation:
app.log       → file A

Sau rename và create:
app.log.1     → file A
app.log       → file B
```

Tiến trình đã mở file A có thể tiếp tục làm việc với file A trên Linux sau khi tên của nó đổi. Vì vậy, ứng dụng hoặc Agent “đang dùng app.log” theo cấu hình chưa chắc đang cầm handle tới file hiện nằm dưới tên app.log.

## 2. Vị trí đang đọc khác checkpoint đã lưu

Một log đi qua nhiều bước:

```mermaid
flowchart LR
    A["Ứng dụng ghi và flush"] --> B["Byte trong file"]
    B --> C["Tailer đọc từ offset"]
    C --> D["Ghép dòng, decode, xử lý"]
    D --> E["Gửi payload"]
    E --> F["Cập nhật trạng thái tiếp tục"]
    F --> G["Lưu registry"]
```

Đây là mô hình khái niệm để điều tra, không phải danh sách mọi thread nội bộ. Có thể tồn tại dữ liệu đã được đọc vào bộ nhớ nhưng chưa đi hết các bước gửi và lưu trạng thái.

Ví dụ:

```text
Kích thước file:             200.000 byte
Đã đọc vào tiến trình:       180.000 byte
Checkpoint được lưu:        160.000 byte
```

Ba con số này không cùng nghĩa. Không chỉnh checkpoint thành 180.000 chỉ vì thấy tailer đã đọc đến đó; phần giữa 160.000 và 180.000 có thể chưa hoàn tất luồng xử lý.

Agent lưu thông tin offset trong registry để khôi phục vị trí. Mã nguồn auditor thể hiện registry chứa offset và trạng thái liên quan tại runtime path của logs. Đây là dữ liệu vận hành của Agent, không phải một file cấu hình để sửa thủ công thường xuyên. [Logs auditor của Datadog Agent](https://github.com/DataDog/datadog-agent/blob/main/comp/logs/auditor/impl/auditor.go).

Không coi checkpoint là bằng chứng mỗi log đã được index và tìm kiếm được theo bộ lọc hiện tại. Truyền, xử lý, routing và indexing là các bước cần đối chiếu riêng nếu log không xuất hiện.

## 3. start_position không luôn ghi đè offset cũ

Với nguồn `type: file`, một cấu hình lab đơn giản:

```yaml
logs:
  - type: file
    path: /var/log/dd-position-lab/app.log
    service: log-position-lab
    source: log-position-lab
    start_position: beginning
    tags:
      - env:lab
```

Giả định log collection đã bật trong cấu hình Agent, đường dẫn tồn tại và tài khoản dịch vụ đọc được file.

Các chế độ được tài liệu mô tả:

| start_position | Ý định | Khi đã có offset được lưu |
|---|---|---|
| `beginning` | Đọc từ đầu khi chưa có trạng thái tiếp tục phù hợp | Offset lưu được ưu tiên |
| `end` | Bắt đầu ở cuối khi chưa có trạng thái tiếp tục phù hợp | Offset lưu được ưu tiên |
| `forceBeginning` | Buộc dùng đầu file | Ghi đè lựa chọn tiếp tục từ offset |
| `forceEnd` | Buộc dùng cuối file | Ghi đè lựa chọn tiếp tục từ offset |

Mặc định file tailing dùng end; beginning không hỗ trợ path có wildcard theo tài liệu hiện hành. Không áp dụng nguyên quy tắc file này cho mọi loại input: container và journald có hành vi, điều kiện hỗ trợ riêng. [Host Agent Log Collection: Start Position](https://docs.datadoghq.com/agent/logs/#start-position).

Vì offset được ưu tiên với beginning/end, đổi từ end sang beginning rồi restart không phải cách chắc chắn để đọc lại toàn bộ file đã theo dõi.

Ngược lại, giữ forceBeginning trong cấu hình lâu dài có thể làm dữ liệu được đọc lại khi tailer được khởi tạo lại. ForceEnd có thể bỏ qua phần dữ liệu chưa gửi. Chỉ dùng khi mục tiêu replay hoặc bỏ qua đã được xác định và kiểm chứng bằng lô thử.

## 4. Rotation đổi tên rồi tạo file mới

Một chu trình thường gặp:

1. Đổi tên app.log thành app.log.1.
2. Tạo app.log mới.
3. Yêu cầu ứng dụng đóng handle cũ và mở file mới.
4. Giữ file cũ đủ lâu để các bên còn đọc hoàn tất.
5. Nén hoặc xóa file cũ theo chính sách lưu giữ.

Agent có cơ chế tiếp tục đọc file cũ đồng thời theo dõi file mới trong mô hình rotation thông thường. Tuy nhiên, thời gian giữ file cũ để đọc còn bị giới hạn; nó không chờ vô thời hạn. [Mechanisms to Ensure Logs Are Not Lost](https://docs.datadoghq.com/logs/guide/mechanisms-ensure-logs-not-lost/).

Một lỗi ứng dụng quan trọng là không reopen sau rename:

```text
app.log.1  ← ứng dụng vẫn ghi vào handle cũ
app.log    ← file mới tồn tại nhưng không tăng
```

Lúc này, chỉ nhìn kích thước app.log hoặc thử restart Agent chưa đủ. Cần xem ứng dụng đang ghi vào file nào và cơ chế reopen của logger hoặc service.

Trong lab, kiểm tra cả hai đầu: file mới có thêm log không và file cũ đã ngừng nhận dữ liệu chưa. Nếu file cũ vẫn tăng sau rotation, xác định đó là hành vi dự kiến trong một khoảng chuyển tiếp hay lỗi reopen.

## 5. copy-truncate có rủi ro khác

Một cơ chế khác giữ nguyên file gốc:

```text
Bước 1: sao chép app.log sang app.log.1
Bước 2: thu nhỏ app.log về 0 byte
Bước 3: ứng dụng tiếp tục ghi cùng file gốc
```

Vì file gốc được giữ, ứng dụng không nhất thiết phải reopen. Nhưng copy và truncate không tạo thành một giao dịch nguyên tử với việc ứng dụng đang ghi.

Giả sử:

- Collector đã đọc tới byte 80.000.
- File có 100.000 byte.
- File bị truncate về 0 trước khi collector đọc phần còn lại.

Các byte chưa đọc có thể không còn ở file gốc. Nếu bản sao tồn tại nhưng không nằm trong phạm vi thu thập hoặc đã bị xóa, checkpoint không thể tạo lại nội dung đó.

Một tình huống khác là file bị thu nhỏ rồi tăng rất nhanh. Nếu chỉ quan sát kích thước sau cùng, bạn có thể bỏ qua thời điểm file từng nhỏ hơn offset. Cơ chế phát hiện và nhận diện của collector cần được kiểm tra trên đúng Agent và filesystem đang dùng.

Khi phát hiện truncate, collector cần xử lý việc offset cũ không còn tương ứng nội dung hiện tại. Không hứa rằng mọi chiến lược copy-truncate đều đảm bảo không mất và không trùng log. Thiết kế rotation phải được thử với tần suất và tải đại diện.

Trong bài thực hành, tách riêng rename-create và copy-truncate. Hai cách có thể cùng tạo ra file app.log.1 nhưng thay đổi danh tính và nội dung file theo những cách khác nhau.

## 6. File bị truncate khác log message bị cắt

Thuật ngữ truncated xuất hiện ở nhiều ngữ cảnh:

| Trường hợp | Điều bị cắt | Cách điều tra |
|---|---|---|
| File truncate | Nội dung file trên filesystem bị thu nhỏ | Size, offset, rotation và lịch sử ghi |
| Message truncate | Một bản ghi quá dài bị giới hạn khi xử lý | Kích thước dòng, multiline và giới hạn message |
| Hiển thị rút gọn | Giao diện chỉ trình bày một phần text | Mở chi tiết log và đối chiếu payload |
| Xóa file cũ | Đối tượng chứa log không còn truy cập được | Retention, thời điểm xóa và tiến độ đọc |

Tag liên quan truncated của log message không tự chứng minh file bị truncate. Ngược lại, file từng bị thu nhỏ không có nghĩa mỗi log mới sẽ có tag truncated.

Datadog có tùy chọn gắn ngữ cảnh cho các message bị cắt do single-line hoặc multiline quá dài. Nó thuộc xử lý bản ghi, khác vấn đề offset của file. [Automatic Multi-line Detection](https://docs.datadoghq.com/agent/logs/auto_multiline_detection/).

Phân biệt đúng ngay từ đầu giúp tránh tăng giới hạn message để xử lý một lỗi thực chất do logrotate hoặc thay đổi file.

## 7. Đọc phần còn lại sau rotation có thời hạn

Trong mô hình file rotation thông thường, `logs_config.close_timeout` kiểm soát thời gian Agent tiếp tục đọc file đã rotate; tài liệu nêu mặc định 60 giây. Nếu còn byte chưa đọc khi hết thời gian, dữ liệu còn lại có thể bị mất khỏi luồng thu thập.

Một ví dụ cấu hình để thử sau khi đã xác định nguyên nhân:

```yaml
logs_config:
  close_timeout: 180
```

Đây là cấu hình chính của Agent, không phải một mục đặt bên trong từng phần tử `logs:`. Không coi 180 giây là giá trị khuyến nghị cho mọi hệ thống. Nền tảng hoặc profile filesystem đặc biệt có thể có quy tắc riêng; kiểm tra phiên bản và cấu hình hiệu lực.

Agent có thể ghi cảnh báo chứa cụm `After rotation close timeout` cùng số byte còn lại. Đó là bằng chứng cụ thể hơn việc chỉ thấy thiếu một đoạn trong Log Explorer. [Troubleshoot Missing Log Bytes](https://docs.datadoghq.com/agent/troubleshooting/missing_log_bytes/).

Tăng timeout có thể giúp khi Agent cần thêm thời gian hoàn tất file cũ, nhưng cũng giữ file descriptor và tài nguyên lâu hơn. Nếu tốc độ phát log liên tục lớn hơn năng lực đọc hoặc gửi, một timeout dài hơn không tự giải quyết được backlog ngày càng tăng.

Tìm nguyên nhân chậm ở từng chặng: đọc file, multiline, xử lý, CPU, encoding, nén, mạng, proxy hoặc gửi tới intake. Giữ lại timestamp cảnh báo và file liên quan để đối chiếu với rotation.

## 8. Permission phải đúng cả sau khi tạo file mới

Một file hiện tại đọc được không bảo đảm file sau rotation có cùng owner, group hoặc ACL.

Ví dụ:

```text
Trước rotation:
app.log    owner=checkout group=logs-readers mode=0640

Sau rotation:
app.log    owner=checkout group=checkout mode=0600
```

Nếu tài khoản Agent chỉ có quyền qua logs-readers, file mới sẽ không đọc được. Triệu chứng có thể trông giống “Agent không phát hiện rotation”, trong khi nguyên nhân là access denied.

Trên Linux có công cụ phù hợp, kiểm tra đọc trước và sau rotation:

```bash
stat -c '%d:%i %s %a %U:%G %n' /var/log/checkout/app.log
namei -l /var/log/checkout/app.log
getfacl /var/log/checkout
getfacl /var/log/checkout/app.log
```

Đây là lệnh đọc thông tin. Quyền cần được kiểm tra bằng tài khoản dịch vụ thực tế, không chỉ bằng tài khoản quản trị.

Giải pháp có thể nằm ở cấu hình create của logrotate, group được quản lý hoặc default ACL của thư mục. Default ACL tác động tới file mới theo điều kiện filesystem; không tự sửa quyền của mọi file cũ. [Setting File Permissions for Rotating Logs](https://docs.datadoghq.com/logs/guide/setting-file-permissions-for-rotating-logs/).

Không tạo thêm một quy tắc logrotate trùng đường dẫn chỉ để thêm ACL. Sửa tại nơi đang sở hữu rotation hoặc phối hợp cùng cấu hình ứng dụng để tránh hai cơ chế cùng quản lý một file.

## 9. Wildcard, file archive và số lượng file đang tail

Một wildcard rộng có thể kéo cả file active, file backup và các bản copy vào cùng phạm vi:

```yaml
logs:
  - type: file
    path: /var/log/checkout/*
    service: checkout-api
    source: checkout
```

Cấu hình này cần được xem xét kỹ hơn một đường dẫn active tường minh. Nó có thể khớp file không phải log hoặc các bản lưu được tạo trong rotation.

Một mẫu phạm vi hẹp hơn:

```yaml
logs:
  - type: file
    path: /var/log/checkout/*.log
    exclude_paths:
      - /var/log/checkout/debug.log
    service: checkout-api
    source: checkout
    tags:
      - env:prod
```

Chọn pattern theo tên file thực tế. `*.log` có thể không khớp `app.log.1`; việc Agent còn đọc file cũ qua tailer đã mở khác với việc phát hiện lại file archive sau restart.

Agent có giới hạn số file tail đồng thời. Khi wildcard khớp nhiều hơn giới hạn, cơ chế lựa chọn file và thứ tự ưu tiên có thể khiến một số file chưa được đọc. Xem `open_files_limit` và cấu hình lựa chọn file nếu có bằng chứng thuộc trường hợp này. [Advanced Log Collection](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#tail-directories-using-wildcards).

Không mặc định Agent giải nén archive .gz để bù dữ liệu chưa đọc. Nếu cần replay archive, thiết kế một luồng riêng có phạm vi, bộ lọc thời gian và cách nhận diện dữ liệu replay rõ ràng.

## 10. Container cần lưu cả log và trạng thái đọc

Có hai phần cần sống đủ lâu:

1. Nội dung log còn truy cập được.
2. Trạng thái tiếp tục của collector còn được lưu và nhận diện đúng.

Nếu container Agent bị thay thế và runtime directory của nó chỉ nằm trong lớp lưu trữ tạm, trạng thái đọc có thể không đi theo container mới. Nếu file log nguồn biến mất cùng container ứng dụng, một checkpoint còn nguyên cũng không giúp đọc lại dữ liệu đã mất.

Tài liệu Docker của Datadog dùng volume cho runtime directory, ví dụ `/opt/datadog-agent/run`, để giữ vị trí thu thập qua vòng đời Agent container. Cần đối chiếu đường dẫn với bản triển khai của bạn. [Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

Với file log được mount vào Agent, mount thư mục giúp nhìn thấy file mới sau rename-create. Một bind mount riêng file có thể tiếp tục trỏ tới đối tượng cũ trong khi ứng dụng đã tạo file mới dưới cùng tên ở host. Kiểm chứng bằng cách xem danh tính và nội dung từ bên trong container Agent.

Với stdout/stderr qua runtime, đừng chỉnh trực tiếp file nội bộ của runtime để thử rotation. Dùng cơ chế được runtime hỗ trợ và kiểm tra cả retention của runtime lẫn độ trễ thu thập.

## 11. Restart Agent không đồng nghĩa đọc lại từ đầu

Khi có trạng thái tiếp tục hợp lệ và nguồn còn tồn tại, Agent có thể dùng offset đã lưu để tiếp tục. Cần thử ít nhất hai tình huống:

| Thử nghiệm | Điều muốn xác minh |
|---|---|
| Restart sạch, không rotate | Tiếp tục đọc, không mất đoạn sau restart hoặc replay ngoài dự kiến |
| Rotate gần thời điểm restart | Agent nhận diện đúng file cũ/mới và phần dữ liệu còn giữ được |

Xóa registry để “làm mới Agent” sẽ thay đổi nền tảng đối chiếu. Nó có thể làm file được coi như chưa có trạng thái, dẫn tới đọc lại hoặc bỏ qua tùy start_position.

Nếu cần replay, dùng một quy trình chủ đích: xác định file nào, đoạn nào, phạm vi timestamp nào, service/source/tag nào và lượng dữ liệu dự kiến. Tránh làm replay hòa vào một phép đo sự kiện sản phẩm mà không biết có trùng.

Không bảo đảm exactly-once chỉ vì registry tồn tại. Crash, trạng thái chưa được lưu, retry, thay đổi danh tính file và cấu hình replay đều cần được kiểm chứng bằng ID sự kiện.

## 12. Dùng sequence ID để phát hiện mất và trùng

Chuẩn bị log lab mỗi dòng là một JSON event có newline, ví dụ:

```json
{"message":"rotation test","lab_run":"rotation-01","seq":1,"phase":"before"}
{"message":"rotation test","lab_run":"rotation-01","seq":2,"phase":"before"}
{"message":"rotation test","lab_run":"rotation-01","seq":3,"phase":"after"}
```

`lab_run` nhận diện lần thử, `seq` tăng liên tục trong toàn lần thử. Không reset seq khi file đổi; dùng phase để đánh dấu trước/sau thao tác.

Nếu phát từ seq 1 tới 1.000:

- Seq xuất hiện thiếu gợi ý có gap cần điều tra.
- Cùng seq xuất hiện nhiều lần gợi ý trùng hoặc ứng dụng đã phát lặp.
- Đủ tổng 1.000 bản ghi chưa chứng minh đủ 1.000 seq khác nhau.
- Min bằng 1 và max bằng 1.000 cũng chưa chứng minh không thiếu seq ở giữa.

Truy vấn tìm lô thử:

```text
service:log-position-lab env:lab @lab_run:rotation-01
```

Đối chiếu số lượng, nhóm theo seq hoặc xuất kết quả có phạm vi phù hợp để kiểm tra. Tính đến giới hạn hiển thị/export và thời gian indexing; đừng chỉ đếm các dòng đang thấy trên màn hình. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Đặt ID lần thử trong nội dung giúp phân biệt dữ liệu phát mới với dữ liệu replay. Đây là bằng chứng tốt hơn việc so một message giống nhau trước và sau restart.

## 13. Bài thực hành với file lab riêng

Chỉ dùng một thư mục và nguồn log chuyên cho lab. Việc truncate sẽ làm mất nội dung file nên không thực hiện trên log sản phẩm.

### Thử A: đọc lần đầu và resume

1. Chuẩn bị file có một số dòng sequence trước lúc Agent bắt đầu theo dõi.
2. Cấu hình path tường minh với beginning.
3. Chờ Agent gửi, xác nhận lô thử.
4. Ghi thêm sequence mới.
5. Restart sạch Agent, ghi tiếp và đối chiếu các ID.
6. Giải thích vì sao beginning không tự buộc đọc lại file đã có offset.

### Thử B: rename-create

1. Phát một dải sequence trước rotation.
2. Thực hiện rotation bằng công cụ lab hoặc logger đã chọn.
3. Xác nhận file cũ và mới khác nhau theo identity quan sát được.
4. Cho ứng dụng mở file mới và phát tiếp sequence.
5. Kiểm tra cả file cũ, file mới, Agent log và Datadog.
6. Lặp lại với tải đại diện để xem phần cuối file cũ có được đọc kịp không.

### Thử C: copy-truncate

1. Dùng một lab_run mới.
2. Phát sequence, thực hiện copy-truncate trên file lab.
3. Ghi lại size và identity trước/sau.
4. Phát tiếp sequence, không đổi phạm vi tìm kiếm giữa chừng.
5. Kiểm tra ID thiếu hoặc trùng, đặc biệt quanh ranh giới truncate.
6. So kết quả với rename-create và giải thích các giới hạn của phép thử.

### Thử D: quyền file mới và runtime state

Kiểm tra một lần tạo file mới với quyền không giống file cũ trong lab để nhận ra triệu chứng. Sau đó khôi phục quyền qua cấu hình sở hữu đúng. Nếu Agent chạy container, xác minh state volume còn nguyên qua lần recreate đã được cho phép.

Không xóa registry để làm cho bài thử “chạy được”. Nếu gặp vấn đề, giữ trạng thái và bằng chứng để tìm nguyên nhân.

## 14. Khoanh vùng theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên |
|---|---|
| Có file nhưng không thấy log cũ | start_position, offset đã lưu và thời điểm bắt đầu tail |
| Đổi beginning nhưng vẫn không replay | Offset cũ đang được ưu tiên |
| Sau rotation app.log không tăng | Ứng dụng chưa reopen, đang ghi vào file cũ |
| App.log có dữ liệu mới nhưng Agent không đọc | Quyền file mới, path, mount và discovery |
| Mất đoạn cuối file cũ | Rotation timeout, tốc độ đọc/gửi, file bị nén hoặc xóa sớm |
| Copy-truncate có khoảng mất | Byte bị xóa trước khi đọc và cách collector nhận diện thay đổi |
| Nhiều log trùng sau restart | State không được giữ, forceBeginning, cấu hình thu thập chồng lấn |
| Agent không theo dõi mọi file wildcard | Số file so với open_files_limit và thứ tự lựa chọn |
| Dòng cuối chưa xuất hiện | Chưa có newline hoặc đang chờ xử lý multiline |
| Log có tag truncated | Phân biệt message quá dài với file bị thu nhỏ |

Khi nguyên nhân nằm ở backpressure, tăng retention của file giúp tạo thêm thời gian nhưng không thay thế việc khôi phục năng lực gửi. Khi nguyên nhân nằm ở quyền, tăng timeout cũng không giúp đọc được file bị từ chối truy cập.

## 15. Ghi lại hợp đồng vận hành

Một nguồn log quan trọng nên có mô tả ngắn:

```text
Path và pattern:
Ứng dụng sở hữu file:
Cơ chế rotation:
Cách ứng dụng reopen:
Retention trước khi nén hoặc xóa:
Quyền và ACL của file mới:
Tần suất và lưu lượng cao điểm:
Start position:
Vị trí lưu state của Agent:
Cách kiểm chứng restart và rotation:
Bằng chứng sequence không thiếu/trùng trong lab:
Giới hạn đã biết:
```

Câu hỏi tự kiểm tra:

- Vì sao cùng path có thể là một file mới sau rotation?
- Offset đang đọc và checkpoint được lưu khác nhau thế nào?
- Khi đã có offset, beginning có buộc đọc lại từ đầu không?
- Tại sao copy-truncate có thể làm mất dữ liệu mà checkpoint không khôi phục được?
- Vì sao cần kiểm tra ứng dụng đã reopen sau rename?
- Tăng close_timeout giải quyết được trường hợp nào và không giải quyết được trường hợp nào?
- Vì sao Agent container cần giữ runtime state qua recreate?
- Tổng số log bằng kỳ vọng đã đủ chứng minh không mất và không trùng chưa?
- Tag truncated của message khác file truncate ra sao?
- Tại sao thay đổi registry cần được xem là thay đổi hành vi thu thập?

Một luồng file log có thể vận hành tin cậy cần giữ nội dung đủ lâu, nhận diện đúng file sau thay đổi và lưu trạng thái tiếp tục phù hợp. Bằng chứng phải bao phủ cả lúc bình thường, rotation, truncate và restart.