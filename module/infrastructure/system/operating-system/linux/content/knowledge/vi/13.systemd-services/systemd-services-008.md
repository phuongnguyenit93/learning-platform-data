# Socket activation, path units và dịch vụ khởi chạy theo sự kiện

Một chương trình không nhất thiết phải chạy từ lúc boot và chờ suốt ngày để nhận công việc. systemd có thể giữ một socket lắng nghe hoặc theo dõi một điều kiện filesystem, rồi yêu cầu khởi động service khi xuất hiện nhu cầu.

Cách tổ chức này tạo hai thành phần cần đọc riêng: **unit theo dõi sự kiện** và **service thực hiện công việc**. Khi socket đang active mà service inactive, hệ thống có thể đang chờ yêu cầu đúng như thiết kế. Khi một path unit liên tục kích hoạt service, nguyên nhân có thể là điều kiện vẫn còn đúng sau mỗi lần xử lý.

Bài học dùng Ubuntu và systemd. Các tên ứng dụng và đường dẫn triển khai là minh họa. Hai nhánh thực hành dùng user manager, UNIX socket và dữ liệu tạm do người học tạo; không thay cấu hình SSH hoặc mở một dịch vụ TCP công khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò riêng của socket/path unit và service được kích hoạt.
- Phân biệt socket đang nghe với daemon đã chạy.
- Chọn mô hình Accept=no hoặc Accept=yes phù hợp giao diện chương trình.
- Nhận ra yêu cầu ứng dụng phải hỗ trợ nhận socket được truyền vào.
- Dùng các điều kiện path theo đúng ý nghĩa.
- Thiết kế worker xử lý dữ liệu hiện có thay vì đếm sự kiện filesystem.
- Kiểm tra trigger, unit đích, log và kết quả công việc.
- Dừng cả nguồn kích hoạt lẫn công việc liên quan theo phạm vi cần thiết.
- Nhận ra giới hạn của activation đối với độ tin cậy, backlog và dữ liệu đang được ghi.

## 1. Từ chạy thường trực đến chạy khi có nhu cầu

Mô hình daemon thường trực:

```text
Start service
     |
Daemon mở socket hoặc theo dõi dữ liệu
     |
Chờ công việc
     |
Xử lý
```

Mô hình activation:

```text
Start unit theo dõi
     |
Manager giữ socket hoặc theo dõi path
     |
Điều kiện kích hoạt xuất hiện
     |
Manager yêu cầu start service
     |
Service nhận tài nguyên hoặc đọc trạng thái hiện có
     |
Xử lý và tiếp tục chạy hoặc kết thúc theo thiết kế
```

Activation giúp tách việc **chờ nhu cầu** khỏi vòng đời chương trình xử lý. Nó không tự làm một chương trình bất kỳ hiểu socket được truyền vào hoặc biến một thư mục thành hàng đợi bền vững.

### Hai unit, hai vòng đời

| Unit | Vai trò | Một trạng thái bình thường có thể gặp |
|---|---|---|
| `report.socket` | Giữ endpoint và chờ traffic phù hợp | active (listening) |
| `report.service` | Chạy daemon xử lý những kết nối | inactive trước yêu cầu đầu tiên |
| `import.path` | Theo dõi điều kiện đường dẫn | active (waiting) |
| `import.service` | Xử lý công việc khi được yêu cầu | inactive giữa các lần chạy oneshot |

Đây là ví dụ, không phải mọi substate bắt buộc giống nhau ở mọi phiên bản.

Chỉ nhìn service inactive chưa trả lời được cơ chế kích hoạt có sẵn sàng không. Chỉ nhìn trigger active cũng chưa chứng minh ứng dụng xử lý thành công.

## 2. Socket activation: manager giữ endpoint trước

Với socket activation, systemd tạo và quản lý socket theo cấu hình của `.socket` unit. Khi có nhu cầu phù hợp, manager khởi động service và chuyển tài nguyên socket cho chương trình.

Đối với dạng thông dụng Accept=no:

```text
Client ---- kết nối ----> socket do manager giữ
                                  |
                                  | yêu cầu start khi cần
                                  v
                             service daemon
                                  |
                                  | nhận FD socket
                                  v
                         accept và xử lý kết nối
```

Điều quan trọng: socket đã được tạo trước khi daemon tự bắt đầu xử lý.

### Không cần daemon sống mới thấy endpoint

Có thể quan sát:

```text
catalog.socket:  active (listening)
catalog.service: inactive (dead)
```

rồi khi client gửi yêu cầu:

```text
catalog.socket:  active
catalog.service: active (running)
```

Điều này phù hợp một service khởi động theo nhu cầu. Đừng start lại daemon chỉ để mọi dòng đều có chữ running nếu thiết kế vốn không cần vậy.

### Socket activation không phải một proxy hiểu giao thức

Manager không tự:

- Biết request ứng dụng đã hợp lệ hay chưa.
- Thực hiện xác thực người dùng của API.
- Chuyển một chương trình HTTP thông thường sang giao diện nhận FD.
- Bảo đảm client chờ vô hạn đến khi service khởi động xong.
- Phục hồi mọi kết nối đã bị đóng do ứng dụng lỗi.

Kernel và socket có hàng đợi/buffer theo giới hạn tương ứng. Khi startup chậm hoặc tải vượt khả năng, client vẫn có thể timeout hoặc bị từ chối.

### Chương trình phải hỗ trợ giao diện socket được nhận

Có hai nhóm giao diện thường gặp:

1. **Native socket passing:** chương trình nhận các FD và dùng cơ chế như `sd_listen_fds` hoặc thư viện tương thích.
2. **Kiểu inetd:** chương trình xử lý một kết nối qua stdin/stdout với cấu hình phù hợp, chẳng hạn `StandardInput=socket`.

Không chỉ đặt một ListenStream rồi giữ nguyên daemon luôn tự bind cùng endpoint mà kỳ vọng nó hoạt động. Daemon có thể báo “address already in use” vì manager đã giữ socket.

Khả năng nhận socket là một yêu cầu của ứng dụng và cách cấu hình nó. Tài liệu socket unit mô tả các mô hình này trong [systemd.socket](https://www.freedesktop.org/software/systemd/man/latest/systemd.socket.html).

## 3. Một socket unit gồm những gì?

Ví dụ giả định cho daemon có hỗ trợ native socket activation:

```ini
[Unit]
Description=Catalog API activation socket

[Socket]
ListenStream=127.0.0.1:18080
Accept=no

[Install]
WantedBy=sockets.target
```

Tệp có thể mang tên `catalog.socket`; mặc định service cùng tiền tố là `catalog.service`.

Service giả định:

```ini
[Unit]
Description=Catalog API

[Service]
Type=exec
User=svc-catalog
ExecStart=/opt/catalog/bin/catalogd --socket-activation
```

Cờ `--socket-activation` ở đây là giao diện **giả định của ứng dụng minh họa**. Không có một cờ chung được systemd thêm vào mọi binary.

Ví dụ chỉ đúng khi catalogd đã được thiết kế để nhận socket theo giao diện tương ứng. Không dùng một chương trình không hỗ trợ để thử mẫu này.

### ListenStream và địa chỉ

| Cấu hình minh họa | Loại endpoint |
|---|---|
| `ListenStream=/run/catalog/api.sock` | UNIX stream socket có tên trong filesystem |
| `ListenStream=127.0.0.1:18080` | TCP IPv4 loopback |
| `ListenStream=0.0.0.0:18080` | TCP IPv4 wildcard |
| `ListenStream=[::1]:18080` | TCP IPv6 loopback |

Dùng địa chỉ rõ ràng khi cần giới hạn phạm vi. Một số dạng cấu hình rút gọn chỉ có số cổng có quy tắc IPv6/IPv4 riêng; đừng suy từ số cổng rằng chỉ localhost được nghe.

`ListenDatagram=` dùng cho socket datagram phù hợp, như UDP hoặc UNIX datagram theo cách chỉ định địa chỉ. Không áp mô hình một service cho mỗi kết nối TCP sang mọi datagram.

Một endpoint TCP nghe rộng chưa tự được bảo vệ bởi việc service chạy dưới một user ít quyền. Xác thực ứng dụng và chính sách mạng vẫn là các phần riêng.

### Service= và tên mặc định

Với Accept=no, có thể dùng Service để chọn service khác:

```ini
[Socket]
ListenStream=127.0.0.1:18080
Accept=no
Service=catalog-api.service
```

Không nhầm Service của socket unit với Unit của path unit. Chúng có vai trò chọn đích nhưng thuộc các giao diện cấu hình khác nhau.

Giữ cùng tiền tố giữa trigger và service thường giúp dễ đọc. Nếu đổi mapping, ghi rõ vì sao để lúc chẩn đoán không hỏi sai unit.

### Enable trigger khác enable daemon

Trong mô hình on-demand, thông thường bạn đưa socket unit vào cơ chế kích hoạt phù hợp. Daemon service có thể không có phần Install riêng hoặc không cần enable độc lập.

Không dùng trạng thái static của service để kết luận socket activation bị hỏng. Điều cần kiểm tra là socket có được khởi động, service đích có đúng và chương trình có nhận tài nguyên được truyền không.

## 4. Accept=no và Accept=yes khác nhau ở đâu?

### Accept=no: một service nhận listening socket

Đây là mô hình phổ biến cho daemon xử lý nhiều kết nối.

```text
one.socket
   |
   +--- one.service
           |
           +--- nhận listening socket
           +--- tự accept và xử lý nhiều client
```

Manager khởi động service đích khi cần; một kết nối mới không tự tạo một instance service riêng nếu daemon đã hoạt động theo thiết kế này.

Nếu nhiều socket cùng kích hoạt một service, chương trình phải phân biệt đúng FD. Đừng mặc định thứ tự luôn là một quy ước đủ cho mọi cấu hình nhiều nguồn.

### Accept=yes: một instance cho mỗi kết nối stream

Mô hình này dùng service template:

```text
one.socket
   |
   +--- one@<instance-1>.service --- một kết nối
   |
   +--- one@<instance-2>.service --- một kết nối khác
```

Tệp service template thường có dạng:

```text
one@.service
```

Manager tạo instance khi nhận kết nối. Chương trình ở mỗi instance xử lý connection socket đã được accept, thay vì tự mở listening socket cho mọi client.

Mô hình này phù hợp một số chương trình kiểu inetd hoặc những công việc nhỏ trên từng kết nối. Không chọn chỉ vì thấy nó dễ viết hơn mà bỏ qua chi phí khởi tạo tiến trình và số kết nối đồng thời.

### So sánh

| Câu hỏi | Accept=no | Accept=yes |
|---|---|---|
| Đích thông thường | Service cố định | Template service |
| Tài nguyên nhận chính | Listening socket | Connection socket |
| Ai accept? | Chương trình service | Manager |
| Vòng đời thường gặp | Một daemon xử lý nhiều kết nối | Một instance xử lý một kết nối |
| Một client mới có tự là process mới không? | Không theo mô hình này | Thường có instance mới theo giới hạn cấu hình |
| Phải xem giới hạn tải nào? | Backlog, daemon và cấu hình liên quan | Thêm giới hạn instance/kết nối và chi phí startup |

Accept không biến UDP thành một chuỗi connection stream. Với datagram hoặc FIFO, giao diện có quy tắc riêng và một service xử lý traffic theo cấu hình tương ứng.

### Native FD và stdin/stdout không phải cùng giao thức

Giao diện native cung cấp FD bắt đầu từ vị trí quy định và metadata giúp chương trình xác định chúng. Một triển khai đúng phải kiểm tra các FD thuộc đúng lần thực thi và đúng loại tài nguyên; không chỉ lấy bừa FD 3 rồi coi là socket.

Ở kiểu inetd với StandardInput=socket, chương trình được thiết kế đọc/ghi connection qua stdio. Không bắt nó đồng thời chờ bộ biến LISTEN_FDS như native nếu cấu hình đang dùng một giao diện khác.

Tham khảo quy tắc FD và metadata ở [sd_listen_fds](https://www.freedesktop.org/software/systemd/man/latest/sd_listen_fds.html). Phần thực hành dùng stdio trên UNIX stream để giữ mô hình đơn giản, không tự viết một daemon native.

## 5. Quyền của UNIX socket và danh tính daemon

Với socket có tên trong filesystem:

```ini
[Socket]
ListenStream=/run/catalog/api.sock
SocketMode=0660
SocketUser=svc-catalog
SocketGroup=catalog-clients
```

Ví dụ này nói về node socket và khả năng truy cập từ client. Nó không tự thay User của service.

| Cấu hình | Đối tượng liên quan |
|---|---|
| `SocketUser=`, `SocketGroup=` | Ownership của node socket/FIFO phù hợp |
| `SocketMode=` | Mode của node được tạo |
| `User=` trong service | Danh tính chương trình xử lý |
| Quyền thư mục cha | Client có đi đến đường dẫn socket được không? |
| Xác thực ứng dụng | Client được yêu cầu thao tác gì sau khi kết nối? |

Một socket mode cho phép kết nối không tự cấp mọi quyền nghiệp vụ. Ngược lại, client có danh tính đúng vẫn có thể bị chặn do quyền đi qua thư mục cha.

Không làm socket world-writable để xử lý một lỗi chưa rõ. Xác định client nào cần được truy cập.

### Đừng để ứng dụng unlink listening socket do manager giữ

Với socket do manager quản lý, daemon cần tuân thủ vòng đời được tài liệu ứng dụng quy định. Tự xóa node socket hoặc bind lại cùng đường dẫn có thể làm mất endpoint mà manager đang quản lý.

Các thay đổi socket cũng có thể ảnh hưởng những bản sao FD tham chiếu cùng đối tượng. Restart daemon không tự là một lần tạo socket mới nếu socket unit vẫn giữ tài nguyên.

## 6. Path unit: theo dõi điều kiện filesystem

Path unit theo dõi một đường dẫn hoặc điều kiện bằng cơ chế như inotify, rồi kích hoạt unit đích.

Ví dụ giả định:

```ini
[Unit]
Description=Watch report inbox

[Path]
DirectoryNotEmpty=/srv/report/inbox
Unit=report-import.service

[Install]
WantedBy=multi-user.target
```

Service thực hiện:

```ini
[Service]
Type=oneshot
User=svc-report
ExecStart=/opt/report/bin/import-ready-files
```

Ở ví dụ, chương trình giả định phải biết tự quét inbox, nhận phần việc và xử lý. Path unit không tự truyền một danh sách đầy đủ mọi tệp mới làm đối số.

Sơ đồ:

```text
Inbox có dữ liệu đủ điều kiện
           |
           v
report-import.path yêu cầu start
           |
           v
report-import.service quét trạng thái thật
           |
           v
Xử lý / chuyển công việc ra khỏi vùng chờ
           |
           v
Kết thúc -> kiểm tra lại điều kiện
```

Đây là mô hình **đọc trạng thái hiện có**, không phải cơ chế bảo đảm một process cho từng sự kiện filesystem.

## 7. Chọn điều kiện path theo ý nghĩa cần theo dõi

| Cấu hình | Điều kiện hoặc kiểu thay đổi cần hiểu |
|---|---|
| `PathExists=` | Đường dẫn đang tồn tại |
| `PathExistsGlob=` | Có ít nhất một đường dẫn khớp mẫu |
| `DirectoryNotEmpty=` | Thư mục có nội dung được cơ chế quan sát tính đến |
| `PathChanged=` | Theo dõi thay đổi, gồm tình huống tệp mở để ghi được đóng |
| `PathModified=` | Theo dõi thay đổi, thêm các lần ghi đơn giản theo giao diện |

Những giá trị đường dẫn phải phù hợp quy tắc của path unit, thường là đường dẫn tuyệt đối. Dùng Unit để chỉ rõ đích khi không dùng service cùng tiền tố.

### Điều kiện tồn tại khác thay đổi đã xảy ra

Với PathExists hoặc DirectoryNotEmpty, nếu điều kiện đã đúng lúc path unit được start, service có thể được kích hoạt ngay.

Ví dụ:

```text
08:00: ready đã có trên đĩa
08:05: start import.path
08:05: import.service được yêu cầu start
```

Không cần một lần tạo tệp mới sau 08:05.

Ngược lại, PathChanged và PathModified không mang cùng ý nghĩa “đường dẫn đã có thì phải chạy ngay”. Chọn cấu hình theo câu hỏi: **còn công việc hiện có** hay **một dạng thay đổi vừa được quan sát**.

### PathChanged không bảo đảm mỗi lần ghi đều tạo một lần chạy

Các thao tác ứng dụng có thể dùng:

- Ghi nhiều lần vào một file đang mở.
- Tạo tệp tạm rồi đổi tên.
- Thay cả inode dưới cùng một đường dẫn.
- Ghi trong lúc service đang thực hiện lần chạy trước.

Không suy từ tên PathChanged rằng mọi thao tác write đều trở thành một job riêng. PathModified cũng không biến filesystem events thành một hàng đợi có danh tính và số lần xử lý bảo đảm.

Khi có nhiều sự kiện gần nhau, chúng có thể được hợp nhất hoặc xảy ra lúc unit đích đã active. Tác vụ cần quét trạng thái còn lại, không lấy “số lần service start” làm số lượng tệp đã đến.

### Unit đang active không tự nhân bản vì mỗi event

Một request start đối với service đang active không có nghĩa tạo thêm một bản song song của service đó.

Nếu mục tiêu là mỗi công việc có vòng đời riêng, cần một thiết kế queue/worker hoặc instance rõ ràng. Path unit thông thường chỉ là nguồn đánh thức.

### Path unit có giới hạn theo filesystem

Path unit dựa vào cơ chế quan sát filesystem của máy đang chạy. Nó không phải công cụ theo dõi mọi thay đổi từ máy khác trên remote filesystem.

Ví dụ, thay đổi do máy khác ghi trên NFS không được bảo đảm sẽ kích hoạt như thay đổi cục bộ. Ngoài ra, tên ẩn, việc thay thế cây thư mục và quyền truy cập cũng cần được xem theo quy tắc giao diện.

Không coi một path unit là cơ chế theo dõi đệ quy tổng quát cho mọi thư mục con. Nếu thiết kế cần điều đó, kiểm tra phạm vi quan sát thực tế và chọn công cụ phù hợp.

Hành vi điều kiện và giới hạn được mô tả trong [systemd.path](https://www.freedesktop.org/software/systemd/man/latest/systemd.path.html).

## 8. Tránh vòng lặp khi điều kiện vẫn đúng

Xét cấu hình:

```ini
[Path]
PathExists=/srv/import/ready
```

và service chỉ in:

```text
Đã nhận thông báo
```

rồi thoát, trong khi `/srv/import/ready` vẫn còn.

Sau khi service kết thúc, path unit có thể kiểm tra lại, thấy điều kiện vẫn đúng và yêu cầu một lần start mới. Dòng log “đã xử lý” không làm điều kiện tự biến mất.

Sơ đồ lỗi:

```text
ready tồn tại
     |
Start service
     |
Service không nhận/xử lý trạng thái chờ
     |
Service thoát
     |
ready vẫn tồn tại
     |
Kích hoạt lại
```

### Worker cần có quy tắc nhận và hoàn tất công việc

Một mô hình inbox thường cần:

1. Xác định tệp nào đã sẵn sàng.
2. Nhận phần việc theo cách không tranh chấp ngoài ý muốn.
3. Xử lý dựa trên dữ liệu đã nhận.
4. Ghi nhận thành công hoặc thất bại.
5. Đưa trạng thái chờ về đúng điều kiện còn việc/không còn việc.
6. Khi khởi chạy lại, đối chiếu phần việc chưa hoàn tất.

Cách thực hiện tùy ứng dụng: đổi tên sang vùng processing, dùng metadata, cơ sở dữ liệu queue hoặc cơ chế khác. Path unit không tự cung cấp transaction cho những bước này.

### Không xóa dữ liệu chỉ để watcher ngừng kích hoạt

Với dữ liệu thật, xóa tệp ngay đầu script có thể làm mất khả năng phục hồi khi xử lý lỗi.

Hãy phân biệt:

- **Nhận việc:** không để hai worker xử lý cùng đối tượng ngoài ý định.
- **Hoàn tất:** kết quả đã được lưu theo yêu cầu.
- **Dọn phần chờ:** điều kiện kích hoạt phản ánh đúng việc còn lại.
- **Retry:** dữ liệu cần được giữ và nhận diện như thế nào khi thất bại.

Ví dụ marker nhỏ trong bài thực hành chỉ là tín hiệu thử do người học tạo. Nó không phải mẫu xử lý một inbox quan trọng.

### Idempotency và chạy lại

Một worker có tính idempotent có thể nhận lại cùng công việc theo quy tắc thiết kế mà không tạo thêm hậu quả sai. Đây là thuộc tính của thao tác và dữ liệu, không phải một cờ được path unit tự đảm bảo.

Nếu một lần chạy đã ghi một phần kết quả rồi lỗi, activation tiếp theo phải xử lý trạng thái dở dang. Đừng chỉ đặt Restart rồi giả định hệ thống đã có semantics “đúng một lần”.

## 9. Tệp được tạo chưa chắc đã sẵn sàng để đọc

Nếu producer mở file đích rồi ghi dần:

```text
Tạo data.csv
     |
Ghi phần đầu
     |
Ghi phần giữa
     |
Ghi phần cuối và đóng
```

worker có thể được đánh thức khi dữ liệu chưa hoàn chỉnh, tùy điều kiện đã chọn.

PathChanged liên quan việc close của writer trong một số tình huống, nhưng điều đó chưa là giao thức hoàn tất toàn cục:

- Có thể có nhiều writer.
- Producer có thể mở lại file.
- Tệp có thể cần checksum hoặc metadata khác.
- Công việc có thể gồm nhiều file cần cùng phiên bản.

### Quy ước publish rõ ràng hơn

Một mô hình thường dùng:

```text
Producer ghi tệp tạm trong vùng phù hợp
          |
Đóng và hoàn tất kiểm tra
          |
Publish bằng đổi tên hoặc một marker ready theo giao thức
          |
Worker chỉ nhận những đối tượng đã publish
```

Đổi tên trong cùng filesystem hỗ trợ một bước chuyển tên nguyên tử, nhưng không tự bảo đảm độ bền dữ liệu qua mất điện hoặc hoàn tất một giao dịch nhiều tệp.

Khi chuyển qua filesystem khác, không coi một lệnh di chuyển bất kỳ là cùng một phép rename nguyên tử.

Trong thiết kế thật, thống nhất giao thức giữa producer và worker. Không chọn một loại path event để thay việc định nghĩa “dữ liệu đã sẵn sàng” là gì.

## 10. Activation khác dependency và restart policy

Ba câu hỏi riêng:

| Cơ chế | Câu hỏi |
|---|---|
| Socket/path activation | Khi nào cần yêu cầu service start? |
| Dependency và ordering | Unit nào cần có, và theo thứ tự nào? |
| Restart policy | Một service đã chạy rồi kết thúc theo kiểu nào thì manager thử lại? |

Chỉ đặt After không tự tạo một nguồn kích hoạt, và cũng không đồng nghĩa yêu cầu unit đứng trước phải được kéo vào mọi lúc.

Socket/path unit có một số ordering/dependency tự động theo loại của nó, nhưng không nên suy rằng có mọi quan hệ vòng đời hai chiều.

Ví dụ, socket có mapping đến service không có nghĩa mọi thao tác stop service đều tự stop socket.

### Stop service nhưng để trigger active

Nếu muốn daemon dừng hẳn để bảo trì mà chỉ dừng service:

```text
Service dừng
     |
Socket vẫn lắng nghe hoặc path vẫn có điều kiện
     |
Có traffic / điều kiện phù hợp
     |
Service có thể được kích hoạt lại
```

Đó là một nguồn “tự chạy lại” khác Restart policy. Không kết luận Restart=no sẽ ngăn mọi lần activation về sau.

### Dừng nguồn trước rồi xử lý công việc còn lại

Một trình tự có mục đích:

1. Xác định các trigger và service/instance liên quan.
2. Ngăn những activation mới theo phạm vi bảo trì.
3. Dừng hoặc để hoàn tất công việc đang chạy theo cơ chế phù hợp.
4. Kiểm tra endpoint, watcher và tiến trình còn lại.
5. Thực hiện bảo trì.
6. Khôi phục những nguồn kích hoạt đã chủ định tắt và kiểm tra lại.

Với Accept=yes, cần chú ý các instance kết nối đang chạy. Stop socket không nên bị hiểu là chắc chắn mọi instance đã bị kết thúc.

### Disable không tự stop

Bỏ enablement của socket/path unit thay đổi cách nó được kéo vào về sau, không tự bảo đảm unit đang active đã dừng.

Nếu mục tiêu là trạng thái hiện tại, phải xem active state; nếu mục tiêu là những lần boot hoặc kích hoạt sau, xem cả enablement và các dependency khác.

Không cần enable service lẫn trigger theo thói quen. Quyết định dựa trên thiết kế thường trực hay on-demand.

## 11. Giới hạn tốc độ giúp chặn vòng lặp, không sửa logic

Có hai nhóm giới hạn cần phân biệt:

- Giới hạn start của service.
- Giới hạn trigger ở socket/path unit khi phiên bản hỗ trợ và cấu hình áp dụng.

Nếu path liên tục thấy marker mà worker không xử lý, service có thể chạm start rate limit. Một số lỗi liên quan còn được truyền ngược làm path unit failed và ngừng theo dõi.

Tương tự, traffic kích hoạt quá nhanh có thể khiến socket unit chạm giới hạn phù hợp.

Không đặt mọi limit về vô hạn để làm trạng thái failed biến mất. Nếu nguyên nhân là điều kiện luôn đúng hoặc chương trình không nhận socket, việc bỏ giới hạn chỉ làm vòng lỗi nhanh hơn.

Các câu hỏi cần trả lời:

- Service có thực sự hoàn tất công việc không?
- Điều kiện chờ có được thay đổi theo giao thức không?
- Traffic có vượt thiết kế hay chương trình đang lỗi ngay khi start?
- Giới hạn nào đã bị chạm và ở unit nào?
- Sau khi sửa nguyên nhân, cần khôi phục unit nào đang failed?

Reset-failed không thực hiện thay việc sửa logic producer/worker hoặc cấu hình chương trình.

## 12. Quan sát quan hệ trigger và unit đích

Với bộ unit giả định:

```bash
systemctl status catalog.socket catalog.service --no-pager
systemctl list-sockets --all
systemctl show catalog.socket -p ActiveState -p SubState -p Triggers
systemctl show catalog.service -p ActiveState -p SubState -p TriggeredBy
```

Với path:

```bash
systemctl status report-import.path report-import.service --no-pager
systemctl show report-import.path \
  -p ActiveState -p SubState -p Triggers
systemctl show report-import.service \
  -p ActiveState -p SubState -p TriggeredBy -p Result
```

Một số phiên bản có list-paths để xem các path unit; dùng khi lệnh có trong phiên bản của máy. Các truy vấn status/show trực tiếp vẫn giúp kiểm tra đúng tên đã biết.

### Xem cấu hình thực tế

```bash
systemctl cat catalog.socket catalog.service
systemctl cat report-import.path report-import.service
```

Đọc cả drop-in, không chỉ nhớ một tệp ví dụ.

Kiểm tra:

| Câu hỏi | Dữ kiện |
|---|---|
| Socket nghe ở đâu? | ListenStream/ListenDatagram và endpoint thật |
| Accept theo mô hình nào? | Accept và dạng service/template |
| Đích có đúng không? | Service hoặc Unit cùng mapping mặc định |
| Worker có kiểu vòng đời phù hợp? | Type, ExecStart, RemainAfterExit, policy |
| Trigger đang active hay failed? | ActiveState/SubState/Result thích hợp |
| Lần chạy đã xảy ra chưa? | Journal, timestamp và instance cụ thể |

### Xem log của cả hai phía

```bash
journalctl -b -u catalog.socket -u catalog.service \
  -n 80 --no-pager
```

Với template, chọn đúng instance hoặc pattern được journalctl hỗ trợ để xem những lần thực thi liên quan:

```bash
journalctl -b -u 'echo-handler@*.service' -n 80 --no-pager
```

Không giả định status của template `echo-handler@.service` là trạng thái của mọi instance đã được tạo.

### Endpoint tồn tại chưa chứng minh ứng dụng khỏe

`ss` hoặc list-sockets có thể xác nhận đang có endpoint. Cần thêm một yêu cầu kiểm tra hợp lệ để biết service có được kích hoạt và trả kết quả mong đợi không.

Với path, việc có tên tệp cũng chưa chứng minh worker đã xử lý nó. Cần xem trạng thái đầu vào, đầu ra và bằng chứng hoàn tất.

## 13. Thực hành path activation bằng một marker riêng

Bài này dùng user unit, không cần sudo. Một marker ready do bạn tạo sẽ đánh thức một oneshot; script chuyển marker sang tên completed rồi ghi một dòng log.

Đây là mô hình quan sát một producer và một marker, không phải hàng đợi tổng quát.

### Bước A: kiểm tra tên chưa dùng

Trên Ubuntu có user manager hoạt động:

```bash
systemctl --user show event-path-lab.path \
  -p LoadState -p FragmentPath -p ActiveState
systemctl --user show event-path-lab.service \
  -p LoadState -p FragmentPath -p ActiveState
```

Chỉ tiếp tục nếu đã xác nhận cả hai tên chưa được dùng. Nếu có unit sẵn, chọn tiền tố mới và thay nhất quán mọi chỗ. Không stop hoặc ghi đè một unit cũ để lấy tên.

Chuẩn bị trong cùng Bash:

```bash
lab_dir=$(mktemp -d /tmp/path-activation.XXXXXX)
lab_unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
lab_path_file="$lab_unit_dir/event-path-lab.path"
lab_service_file="$lab_unit_dir/event-path-lab.service"
```

Nếu mktemp thất bại hoặc lab_dir rỗng, dừng trước khi ghi tệp. In đường dẫn và đối chiếu đó là thư mục mới của bài:

```bash
printf 'Thu muc: %s\nPath unit: %s\nService: %s\n' \
  "$lab_dir" "$lab_path_file" "$lab_service_file"
```

### Bước B: tạo worker nhỏ

```bash
cat > "$lab_dir/consume.sh" <<'EOF'
#!/usr/bin/bash
set -eu

lab_dir=$1

if [ -f "$lab_dir/ready" ]; then
    mv -- "$lab_dir/ready" "$lab_dir/completed"
    printf 'Da nhan marker cua bai thuc hanh\n'
else
    printf 'Khong con marker de nhan\n'
fi
EOF
chmod 600 -- "$lab_dir/consume.sh"
```

Script chỉ làm việc với marker trong thư mục bài. Nó được Bash đọc trực tiếp, không cần bit executable trên script.

Bài giả định completed chưa tồn tại và bạn chỉ publish một marker. Không dùng mẫu này nguyên xi cho nhiều producer hoặc dữ liệu cần transaction.

### Bước C: tạo hai unit mới

```bash
mkdir -p -- "$lab_unit_dir"

(
    set -o noclobber
    cat > "$lab_service_file" <<EOF
[Unit]
Description=Consume one practice marker
StartLimitIntervalSec=30s
StartLimitBurst=5

[Service]
Type=oneshot
ExecStart=/usr/bin/bash $lab_dir/consume.sh $lab_dir
EOF
)
```

Chỉ tiếp tục nếu việc ghi thành công và đúng tệp mới:

```bash
(
    set -o noclobber
    cat > "$lab_path_file" <<EOF
[Unit]
Description=Watch one practice marker

[Path]
PathExists=$lab_dir/ready
Unit=event-path-lab.service
EOF
)
```

Không có Install vì bài chỉ start thủ công. Không dùng RemainAfterExit=yes cho oneshot của bài: chúng ta muốn nó kết thúc để có thể được kích hoạt lại khi thực sự có vòng công việc mới.

### Bước D: kiểm tra rồi start watcher

```bash
systemd-analyze --user verify "$lab_service_file" "$lab_path_file"
systemctl --user daemon-reload
systemctl --user start event-path-lab.path
systemctl --user status event-path-lab.path \
  event-path-lab.service --no-pager
```

Nếu verify hoặc start có lỗi, đọc thông báo trước khi tạo marker. Không bỏ qua lỗi rồi coi việc chưa chạy là lỗi path event.

Khi ready chưa tồn tại, watcher có thể active và chờ, trong khi service chưa chạy hoặc inactive.

### Bước E: publish marker rồi quan sát kết quả

Trong đúng thư mục bài:

```bash
printf 'one practice request\n' > "$lab_dir/incoming.tmp"
mv -- "$lab_dir/incoming.tmp" "$lab_dir/ready"
```

Sau đó đọc:

```bash
systemctl --user show event-path-lab.path \
  -p ActiveState -p SubState
systemctl --user show event-path-lab.service \
  -p ActiveState -p SubState -p Result -p ExecMainStatus
ls -l -- "$lab_dir"
journalctl --user -u event-path-lab.service \
  -b -n 30 --no-pager
```

Activation có thể cần một khoảng ngắn để hoàn tất. Nếu đọc quá sớm, quan sát lại thay vì publish thêm marker chỉ để ép kết quả.

Kết quả dự kiến:

- Watcher vẫn chờ những điều kiện tương lai.
- ready đã được chuyển sang completed.
- Journal có dòng nhận marker.
- Oneshot đã kết thúc thành công và có thể inactive.

Dịch vụ inactive sau một lần xử lý xong không phải bằng chứng activation thất bại.

### Bước F: dừng nguồn kích hoạt rồi dọn

Dừng path trước để không có yêu cầu mới trong lúc dọn:

```bash
systemctl --user stop event-path-lab.path
systemctl --user stop event-path-lab.service
```

Xác nhận đúng đường dẫn của bài, rồi gỡ hai unit mới:

```bash
rm -- "$lab_path_file" "$lab_service_file"
systemctl --user daemon-reload
```

Dọn các tệp đã biết do bài tạo:

```bash
rm -- "$lab_dir/consume.sh"

for lab_name in incoming.tmp ready completed; do
    if [ -f "$lab_dir/$lab_name" ]; then
        rm -- "$lab_dir/$lab_name"
    fi
done

rmdir -- "$lab_dir"
unset lab_name lab_dir lab_unit_dir lab_path_file lab_service_file
```

Nếu thư mục không rỗng, xem lại nội dung trước khi quyết định dọn. Không xóa cả cây cấu hình user manager.

## 14. Thực hành socket activation bằng UNIX socket

Nhánh này độc lập với bài path. Nếu chưa dọn bài path, giữ riêng các biến và tài nguyên; cách đơn giản là hoàn tất cleanup nhánh trước rồi mới bắt đầu.

Mục tiêu:

- Start một socket unit nhưng chưa có chương trình echo đang chạy thường trực.
- Kết nối đến UNIX socket do bài tạo.
- Manager tạo một service instance.
- Chương trình đọc stdin và gửi lại đúng dữ liệu qua stdout.
- Kết nối kết thúc thì instance có thể kết thúc.

Điều kiện bổ sung là có Python 3 để tạo một client nhỏ. Python không làm server trong bài.

### Bước A: xác nhận công cụ và tên chưa dùng

```bash
test -x /usr/bin/cat
test -x /usr/bin/python3
systemctl --user list-unit-files \
  event-echo-lab.socket event-echo-lab@.service
systemctl --user list-units --all 'event-echo-lab@*.service'
```

Chỉ tiếp tục khi công cụ có sẵn và tiền tố chưa thuộc những unit khác. Nếu đã có, chọn một tiền tố riêng và sửa nhất quán các tệp cùng lệnh bài.

Nếu không có Python 3 hoặc user manager không dùng được, bỏ nhánh thực hành này; phần mô hình và tình huống vẫn giúp học cùng kiến thức.

Chuẩn bị:

```bash
lab_dir=$(mktemp -d /tmp/socket-activation.XXXXXX)
lab_unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
lab_socket_file="$lab_unit_dir/event-echo-lab.socket"
lab_template_file="$lab_unit_dir/event-echo-lab@.service"
```

Nếu lab_dir rỗng hoặc tạo thư mục thất bại, dừng. Đối chiếu các đường dẫn trước khi ghi.

Dùng đường dẫn socket ngắn trong thư mục tạm riêng giúp tránh giới hạn độ dài tên UNIX socket và không đụng endpoint của ứng dụng khác.

### Bước B: tạo service template xử lý stdio

```bash
mkdir -p -- "$lab_unit_dir"

(
    set -o noclobber
    cat > "$lab_template_file" <<'EOF'
[Unit]
Description=Echo one practice connection
CollectMode=inactive-or-failed

[Service]
Type=exec
ExecStart=/usr/bin/cat
StandardInput=socket
StandardOutput=socket
StandardError=journal
RuntimeMaxSec=15s
EOF
)
```

Các dòng chính:

| Cấu hình | Ý nghĩa trong bài |
|---|---|
| `event-echo-lab@.service` | Template để manager tạo instance cho mỗi kết nối |
| `/usr/bin/cat` | Đọc stdin rồi ghi stdout |
| `StandardInput=socket` | Gắn stdin với connection được truyền theo mô hình |
| `StandardOutput=socket` | Trả đầu ra qua socket của kết nối |
| `StandardError=journal` | Giữ thông báo lỗi ở journal |
| `RuntimeMaxSec=15s` | Đặt deadline cho một instance thực hành |
| `CollectMode=inactive-or-failed` | Cho phép thu hồi instance không còn chạy, kể cả trường hợp failed |

Deadline phục vụ một bài thử nhỏ. Nó không phải cấu hình thời hạn chung cho mọi chương trình socket activation.

### Bước C: tạo socket unit

Chỉ tiếp tục nếu template được tạo thành công:

```bash
(
    set -o noclobber
    cat > "$lab_socket_file" <<EOF
[Unit]
Description=Practice UNIX echo activation

[Socket]
ListenStream=$lab_dir/echo.sock
Accept=yes
SocketMode=0600
MaxConnections=4
EOF
)
```

Bài chỉ cho tài khoản hiện tại truy cập node socket trong thư mục riêng. Không có TCP port và không có phần Install vì chỉ start thủ công.

Kiểm tra:

```bash
systemd-analyze --user verify "$lab_socket_file" "$lab_template_file"
systemctl --user daemon-reload
systemctl --user start event-echo-lab.socket
```

Nếu có lỗi, dừng trước bước client và đọc cấu hình/log. Không gọi client liên tục để kiểm tra một socket chưa start được.

### Bước D: quan sát trước kết nối

```bash
systemctl --user status event-echo-lab.socket --no-pager
systemctl --user list-units --all 'event-echo-lab@*.service'
ss -xlpn
```

Tìm đúng đường dẫn echo.sock của bài trong đầu ra ss. Không suy mọi UNIX socket xuất hiện đều liên quan.

Bạn có thể thấy socket đang active/listening nhưng chưa có một instance echo nào đang chạy. Đây là trạng thái chờ nhu cầu.

Template không phải một daemon thường trực tên `event-echo-lab.service`. Với Accept=yes, hãy tìm instance có phần giữa dấu @ và hậu tố .service.

### Bước E: gửi một payload ngắn

Client chỉ kết nối đến endpoint mới do bạn vừa tạo:

```bash
/usr/bin/python3 - "$lab_dir/echo.sock" <<'PY'
import socket
import sys

payload = b"hello activation\n"

with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
    client.settimeout(5.0)
    client.connect(sys.argv[1])
    client.sendall(payload)
    client.shutdown(socket.SHUT_WR)

    chunks = []
    while True:
        block = client.recv(4096)
        if not block:
            break
        chunks.append(block)

response = b"".join(chunks)
print("response:", repr(response))
print("matched:", response == payload)
PY
```

Client đóng chiều gửi sau payload để cat có thể thấy EOF, hoàn tất việc sao chép rồi thoát. Đó là một phần của giao thức bài thử, không phải mọi giao thức mạng đều kết thúc như vậy.

Kết quả dự kiến:

```text
response: b'hello activation\n'
matched: True
```

Dữ liệu được gửi là nội dung cố định không nhạy cảm. Không thay thành một shell điều khiển qua socket.

### Bước F: đối chiếu activation và kết quả

```bash
systemctl --user status event-echo-lab.socket --no-pager
systemctl --user list-units --all 'event-echo-lab@*.service'
journalctl --user -b -u 'event-echo-lab@*.service' \
  -n 50 --no-pager
```

Instance có thể kết thúc nhanh và được thu hồi trước khi bạn liệt kê. Điều đó phù hợp với mô hình một kết nối ngắn; không phải bằng chứng chưa từng có instance.

Đối chiếu:

- Client nhận đúng payload.
- Socket vẫn sẵn sàng sau lần kết nối nếu chưa dừng.
- Log của service instance liên quan lần thực hiện.
- Không còn instance đang chờ nhập vì client đã kết thúc chiều gửi đúng cách.

Nếu client timeout, xem cả hai phía:

1. Socket unit có active không?
2. Node và đường dẫn có đúng không?
3. Template có đúng tên không?
4. Instance có lỗi exec hoặc thiết lập stdio không?
5. Chương trình có chờ EOF mà client chưa gửi không?
6. Deadline hoặc limit nào có tác động?

Không sửa bằng cách tăng quyền node socket cho mọi người hoặc tắt mọi timeout.

### Bước G: dừng nguồn và dọn

Dừng socket để không tạo kết nối mới:

```bash
systemctl --user stop event-echo-lab.socket
systemctl --user list-units --all 'event-echo-lab@*.service'
```

Nếu còn một instance đang chạy thuộc đúng bài vừa tạo, dùng tên instance thật được liệt kê để dừng nó qua user manager. Không dừng tất cả service của user hoặc gửi tín hiệu theo tên cat.

Chỉ tiếp tục cleanup khi các instance bài đã kết thúc. Gỡ đúng hai tệp mới:

```bash
rm -- "$lab_socket_file" "$lab_template_file"
systemctl --user daemon-reload
```

Node UNIX socket có thể còn tồn tại sau khi socket unit dừng. Khi đã xác minh endpoint này không còn được các thành phần bài sử dụng:

```bash
if [ -S "$lab_dir/echo.sock" ]; then
    rm -- "$lab_dir/echo.sock"
fi

rmdir -- "$lab_dir"
unset lab_dir lab_unit_dir lab_socket_file lab_template_file
```

Không coi node còn tên trên đĩa là bằng chứng nó vẫn lắng nghe. Ngược lại, không unlink một node đang được ứng dụng thật sử dụng chỉ để làm danh sách thư mục trống.

## 15. Chẩn đoán những hiện tượng thường gặp

| Hiện tượng | Những câu hỏi cần kiểm tra |
|---|---|
| Socket active, service inactive | Có thể đang chờ nhu cầu đúng thiết kế không? |
| Endpoint có nhưng request timeout | Service có start được, nhận đúng FD và xử lý giao thức không? |
| Service báo address already in use | Nó có đang tự bind lại endpoint manager đã giữ không? |
| Không thấy instance trong list-units | Instance có kết thúc/được thu hồi nhanh không? Đã hỏi đúng template chưa? |
| Stop service rồi nó chạy lại | Socket/path hoặc trigger nào còn active? |
| Path active nhưng không chạy worker | Điều kiện đã đúng chưa, đường dẫn/namespace/quyền có đúng không? |
| Worker chạy liên tục | Điều kiện còn đúng sau khi worker kết thúc không? |
| Path hoặc socket failed sau nhiều lần kích hoạt | Có chạm limit vì lỗi ứng dụng/vòng lặp không? |
| File tồn tại nhưng không có kết quả xử lý | Worker đã nhận việc hay đang lỗi ở bước nào? |
| Sự kiện từ remote filesystem không được thấy | Cơ chế quan sát có hỗ trợ nguồn thay đổi đó không? |
| Một tệp được xử lý thiếu hoặc hai lần | Producer/worker có giao thức ready, claim và phục hồi rõ chưa? |
| Disabled mà trigger vẫn làm việc | Unit hiện có còn active hoặc được dependency khác kéo vào không? |

### Đọc theo đường đi của một yêu cầu

Với socket:

```text
Client chọn đúng endpoint?
        |
Kết nối đến socket được manager giữ?
        |
Trigger có yêu cầu đúng service/instance?
        |
Chương trình exec được và hiểu socket?
        |
Giao thức có hoàn tất đúng?
        |
Kết quả có đạt yêu cầu?
```

Với path:

```text
Producer publish đúng dữ liệu/marker?
        |
Watcher có nhìn đúng path và điều kiện?
        |
Unit đích có được yêu cầu start?
        |
Worker quét và nhận đúng trạng thái?
        |
Xử lý thành công và ghi kết quả?
        |
Phần chờ còn lại phản ánh đúng công việc?
```

Theo đường đi giúp xác định tầng lỗi. “Không có kết quả cuối” chưa đủ nói rằng cơ chế event không chạy; worker có thể đã được kích hoạt nhưng lỗi sau đó.

## 16. Tình huống tự giải

Các tình huống dưới đây độc lập và có đủ dữ kiện để phân tích mà không cần truy cập máy thật.

### A. Endpoint đã nghe nhưng daemon chưa chạy

Dữ kiện:

```text
catalog.socket:
    ActiveState=active
    SubState=listening
    ListenStream=127.0.0.1:18080
    Accept=no

catalog.service:
    ActiveState=inactive

Ứng dụng có hỗ trợ nhận listening socket.
Chưa có client kết nối từ khi socket được start.
```

**Đề bài**

1. Có đủ căn cứ nói daemon lỗi vì service inactive không?
2. Cần làm gì để kiểm tra đường activation có hoạt động?
3. Chỉ thấy endpoint trong ss có chứng minh API trả dữ liệu đúng không?
4. Có cần enable service chỉ để hết inactive không?

**Tự đối chiếu**

1. Không. Đây có thể là trạng thái chờ nhu cầu đúng thiết kế.
2. Gửi một request hợp lệ vào đúng endpoint trong phạm vi được phép, rồi xem service, log và phản hồi.
3. Không. Nó xác nhận một phần socket, chưa xác nhận chức năng ứng dụng.
4. Không chỉ vì mục đích làm trạng thái đẹp hơn. Enablement cần phù hợp thiết kế on-demand hoặc thường trực.

### B. Service dừng rồi lại có PID mới

Dữ kiện:

- Socket unit vẫn active.
- Service có Restart=no.
- Người vận hành dừng service.
- Sau đó một client gửi yêu cầu vào endpoint.
- Manager tạo lần chạy mới của service.

**Đề bài**

1. Restart=no có mâu thuẫn với lần chạy mới này không?
2. Ai là nguồn kích hoạt?
3. Nếu cần bảo trì mà không có activation mới, cần xác định phạm vi nào?
4. Có nên gửi KILL lặp cho mọi PID mới không?

**Tự đối chiếu**

1. Không. Restart policy và start do trigger là hai cơ chế khác nhau.
2. Socket unit với nhu cầu mới từ client.
3. Xác định socket và những trigger/dependency khác, ngăn activation mới, rồi xử lý service và công việc đang tồn tại theo quy trình.
4. Không. Làm vậy bỏ qua nguồn tạo lần chạy và có thể gây lỗi công việc.

### C. Marker không được tiêu thụ

Cấu hình:

```ini
[Path]
PathExists=/srv/import/ready
Unit=import.service
```

Worker chỉ ghi log rồi thoát. Marker không bị chuyển hoặc thay đổi. Sau nhiều lần chạy, unit chạm start rate limit.

**Đề bài**

1. Vì sao một marker có thể dẫn đến nhiều lần activation?
2. Tăng limit vô hạn có giải quyết đúng nguyên nhân không?
3. Cần thiết kế lại trách nhiệm nào?
4. Nếu worker có tác động dữ liệu, vì sao chỉ thêm lệnh xóa marker ở đầu chưa đủ?

**Tự đối chiếu**

1. Điều kiện tồn tại vẫn đúng và được kiểm tra lại sau khi service kết thúc.
2. Không. Nó có thể chỉ làm vòng lặp tiếp tục lâu hơn.
3. Producer/worker cần giao thức ready, nhận việc, hoàn tất, cập nhật trạng thái chờ và phục hồi.
4. Nếu lỗi sau khi marker bị xóa, có thể mất dấu công việc chưa hoàn tất. Cần quy tắc bền vững phù hợp dữ liệu.

### D. Binary tự mở socket dù manager đã giữ

Dữ kiện:

- Socket unit Accept=no đã mở `127.0.0.1:18080`.
- ExecStart chạy một daemon không có chế độ nhận FD.
- Daemon luôn tự bind cùng địa chỉ/cổng.
- Log báo address already in use.

**Đề bài**

1. Đổi service sang Accept=yes có tự sửa daemon không?
2. Điều gì cần được xác nhận ở giao diện chương trình?
3. Vì sao kết thúc tiến trình manager giữ socket không phải hướng sửa cấu hình đúng?
4. Nếu daemon không hỗ trợ activation, còn hướng thiết kế nào?

**Tự đối chiếu**

1. Không. Accept=yes còn thay loại tài nguyên và vòng đời mà chương trình phải hiểu.
2. Nó có hỗ trợ native socket passing, stdio kiểu inetd hay một cơ chế được tài liệu quy định không.
3. Manager đang giữ tài nguyên theo thiết kế. Phá phần đó không bổ sung giao diện nhận socket cho daemon.
4. Có thể chạy daemon theo mô hình tự mở socket thông thường, hoặc dùng một adapter phù hợp được thiết kế và đánh giá riêng; không giả định một .socket unit đủ để chuyển đổi.

### E. Một trăm thay đổi nhưng chỉ vài lần service chạy

Dữ kiện:

- PathChanged theo dõi một đường dẫn.
- Producer có 100 thao tác cập nhật gần nhau.
- Service mỗi lần chạy quét toàn bộ công việc đã publish.
- Một số thay đổi xảy ra khi service đã active.
- Log chỉ có vài lần start.

**Đề bài**

1. Số lần start ít hơn số thay đổi có tự chứng minh mất 90 công việc không?
2. Có thể dùng số lần start làm số lượng đối tượng cần xử lý không?
3. Cần kiểm chứng tính đầy đủ bằng dữ liệu nào?
4. Vì sao worker cần đối chiếu trạng thái hiện có?

**Tự đối chiếu**

1. Không. Một lần chạy có thể xử lý nhiều công việc và activation không bảo đảm một lần cho từng event.
2. Không.
3. So danh tính các đối tượng đã publish, đã nhận, hoàn tất hoặc thất bại theo giao thức ứng dụng.
4. Trạng thái thật mới cho biết phần việc còn lại, thay vì phụ thuộc số event đã được báo.

### F. File được ghi dần

Dữ kiện:

- Producer tạo trực tiếp file đích rồi ghi trong 10 giây.
- Worker được đánh thức và bắt đầu đọc sau 1 giây.
- Không có marker ready hoặc giao thức hoàn tất khác.
- Worker yêu cầu file đầy đủ để xử lý.

**Đề bài**

1. Đây có nhất thiết là lỗi của systemd không?
2. Dữ kiện nào còn thiếu trong giao thức?
3. Chỉ đổi loại path event có bảo đảm giải quyết mọi trường hợp nhiều writer không?
4. Một hướng publish rõ ràng hơn là gì?

**Tự đối chiếu**

1. Không. Watcher có thể đang phản ứng đúng điều kiện đã cấu hình.
2. Producer chưa cung cấp tiêu chí công việc sẵn sàng để worker dùng.
3. Không. Các writer, reopen và nhiều file liên quan cần giao thức rõ hơn.
4. Ghi tạm, hoàn tất kiểm tra, rồi publish bằng cơ chế phù hợp hoặc marker có ý nghĩa; worker chỉ nhận phần đã publish và có quy tắc phục hồi.

## 17. Chọn cơ chế theo yêu cầu thật

| Nhu cầu | Hướng phù hợp để xem xét |
|---|---|
| Daemon nhận kết nối khi có nhu cầu và hỗ trợ FD | Socket activation Accept=no |
| Chương trình xử lý một stream qua stdio | Accept=yes với template phù hợp |
| Đánh thức worker vì còn marker hoặc inbox có việc | Path unit kết hợp worker quét trạng thái |
| Thực hiện theo mốc thời gian | Timer unit |
| Mỗi công việc cần danh tính, xác nhận và retry bền vững | Hàng đợi/cơ chế điều phối có thiết kế tương ứng |
| Theo dõi remote filesystem hoặc toàn cây với yêu cầu riêng | Công cụ quan sát phù hợp, kiểm tra giới hạn nguồn sự kiện |
| Dịch vụ phải chạy thường trực để duy trì trạng thái | Service có vòng đời thường trực theo thiết kế |

Activation là một phần tổ chức vòng đời, không tự thay mọi yêu cầu của hệ thống xử lý sự kiện.

Với dịch vụ thật, ghi rõ:

```text
Nguồn sự kiện:
Unit theo dõi:
Service hoặc template đích:
Giao diện nhận socket / cách quét dữ liệu:
Điều kiện được coi là sẵn sàng:
Vòng đời của một lần xử lý:
Giới hạn kích hoạt và kết nối:
Cách nhận việc, hoàn tất và retry:
Những unit cần dừng khi bảo trì:
Bằng chứng kết quả và cách khôi phục:
```

Mẫu này giúp người khác biết phần nào do systemd đảm nhiệm và phần nào thuộc trách nhiệm ứng dụng.

## 18. Tự kiểm tra kiến thức

1. Vì sao socket active cùng service inactive có thể là trạng thái tốt?
2. Accept=no truyền loại tài nguyên nào và chương trình phải làm gì?
3. Accept=yes cần template và vòng đời khác ra sao?
4. Vì sao một daemon tự bind không tự hỗ trợ socket activation?
5. SocketMode và User của service giải quyết hai loại quyền nào?
6. PathExists khác PathChanged ở tình huống điều kiện đã có trước lúc start ra sao?
7. Vì sao marker còn tồn tại có thể tạo vòng lặp?
8. Những lý do nào khiến một event không tương đương một lần xử lý dữ liệu?
9. Tại sao stop service chưa đủ ngăn activation mới?
10. Bằng chứng nào xác nhận cả nguồn kích hoạt lẫn kết quả ứng dụng đúng?

Bạn nắm được bài khi chỉ rõ được **ai giữ nguồn chờ, điều kiện nào yêu cầu start, chương trình nhận tài nguyên hoặc dữ liệu ra sao và trạng thái nào chứng minh công việc đã hoàn tất**.
