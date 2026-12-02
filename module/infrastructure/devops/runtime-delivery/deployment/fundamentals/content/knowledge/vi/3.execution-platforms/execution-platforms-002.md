# Triển khai tiến trình qua hệ thống quản lý dịch vụ

Một ứng dụng chạy ổn khi được khởi động thủ công trong terminal chưa chắc vẫn vận hành ổn sau khi máy chủ khởi động lại, người triển khai đăng xuất hoặc tiến trình gặp lỗi. Trong môi trường thật, ứng dụng thường cần chạy nền, tự khởi động cùng hệ điều hành, được giám sát, dừng có trật tự và khởi động lại theo chính sách đã định.

Hệ thống quản lý dịch vụ của hệ điều hành đảm nhiệm vòng đời đó. Trên Linux, công cụ phổ biến là **systemd**; trên Windows, vai trò tương ứng do **Service Control Manager (SCM)** đảm nhiệm. Khi triển khai ứng dụng dưới dạng service, đội ngũ khai báo cách chạy ứng dụng, danh tính thực thi, cấu hình, phụ thuộc, chính sách khởi động và cách xử lý khi tiến trình dừng. Service manager dùng khai báo này để quản lý tiến trình nhất quán qua các lần khởi động và phát hành.

## 1. Service manager giải quyết vấn đề gì?

Một tiến trình là một chương trình đang chạy với không gian địa chỉ, tài nguyên và trạng thái riêng. Nếu người vận hành chạy lệnh trực tiếp trong terminal, vòng đời tiến trình thường gắn với phiên làm việc đó. Khi phiên kết thúc, máy khởi động lại hoặc tiến trình thoát bất thường, ứng dụng có thể ngừng hoạt động mà không có cơ chế phục hồi phù hợp.

Service manager là thành phần của hệ điều hành quản lý các dịch vụ và tiến trình nền. Tùy nền tảng, nó có thể cung cấp những khả năng sau:

- Khởi động dịch vụ khi hệ điều hành boot hoặc khi một điều kiện phụ thuộc được đáp ứng.
- Dừng, khởi động lại và theo dõi tiến trình theo một định nghĩa thống nhất.
- Khởi động lại tiến trình khi thoát lỗi, kèm giới hạn để tránh vòng lặp restart liên tục.
- Thiết lập tài khoản, nhóm, quyền truy cập, thư mục làm việc và biến môi trường.
- Điều phối thứ tự khởi động giữa các dịch vụ.
- Áp dụng giới hạn tài nguyên hoặc các ràng buộc bảo mật do nền tảng hỗ trợ.
- Thu thập trạng thái và chuyển log đến hệ thống ghi nhận của hệ điều hành.
- Gửi tín hiệu dừng hoặc thông điệp điều khiển để ứng dụng đóng tài nguyên có trật tự.

Nhờ đó, cách chạy ứng dụng được mô tả thành cấu hình có thể quản lý, kiểm tra và đưa vào quy trình triển khai. Đội ngũ không cần dựa vào một terminal đang mở hay lệnh khởi chạy do từng cá nhân ghi nhớ.

### Service, process và service manager

Ba khái niệm có liên quan nhưng khác nhau:

- **Process (tiến trình):** một lần thực thi chương trình đang hoạt động trên hệ điều hành.
- **Service (dịch vụ):** một thành phần phần mềm được cung cấp để phục vụ công việc nền hoặc yêu cầu từ thành phần khác; nó thường được quản lý theo một vòng đời dài hạn.
- **Service manager:** thành phần của hệ điều hành quản lý việc đăng ký, khởi động, giám sát và dừng service.

Một service có thể tạo một tiến trình chính hoặc nhiều tiến trình con. Service manager cần biết chính xác tiến trình nào thuộc dịch vụ để xác định trạng thái và áp dụng chính sách dừng. Nếu ứng dụng tự daemonize, fork rồi để tiến trình cha thoát, cấu hình giám sát không phù hợp có thể khiến service manager theo dõi nhầm tiến trình. Vì vậy, nên dùng chế độ chạy foreground khi nền tảng hỗ trợ và khai báo đúng kiểu service.

## 2. Vòng đời service trong quá trình triển khai

Một service thường đi qua các trạng thái như chưa được đăng ký, đã cài đặt, đang dừng, đang khởi động, đang hoạt động và thất bại. Tên trạng thái cụ thể phụ thuộc hệ điều hành, nhưng quy trình triển khai có thể chia thành các giai đoạn sau.

1. **Chuẩn bị artifact:** tạo binary, package hoặc image từ phiên bản đã xác định; kiểm tra tính toàn vẹn và nguồn gốc.
2. **Đặt artifact vào vị trí ổn định:** triển khai vào thư mục release có phiên bản, hoặc cài package theo quy ước của máy chủ.
3. **Chuẩn bị cấu hình:** xác định đường dẫn thực thi, tham số, thư mục làm việc, biến môi trường, secret và quyền truy cập.
4. **Đăng ký hoặc cập nhật định nghĩa service:** tạo mới hay sửa unit/service definition để service manager biết cách chạy phiên bản.
5. **Nạp lại cấu hình quản lý:** yêu cầu service manager đọc định nghĩa mới nếu nền tảng cần bước này.
6. **Khởi động hoặc restart:** đưa tiến trình vào hoạt động theo đúng chính sách.
7. **Xác minh:** kiểm tra trạng thái tiến trình, readiness, log, endpoint và hành trình nghiệp vụ quan trọng.
8. **Ghi nhận kết quả:** lưu phiên bản, cấu hình, thời điểm, kết quả kiểm tra và quyết định tiếp tục hay phục hồi.

Việc đăng ký service và việc chạy service là hai hành động khác nhau. Chẳng hạn, trên systemd, `enable` cấu hình service được gọi trong các lần boot thích hợp; `start` khởi động service ở thời điểm hiện tại. Lệnh `enable --now` thực hiện cả hai. Một service đã được enable không có nghĩa là nó đang chạy, và một service đang chạy không có nghĩa là nó sẽ tự khởi động sau reboot.

## 3. Khai báo service trên Linux với systemd

systemd quản lý các unit. Unit có thể đại diện cho service, mount, socket, timer, target và nhiều loại tài nguyên hệ thống khác. Một service unit thường được đặt trong thư mục cấu hình như `/etc/systemd/system/` khi do quản trị viên hoặc đội triển khai quản lý.

Một file unit thường có ba nhóm cấu hình:

- `[Unit]`: mô tả service và quan hệ phụ thuộc, thứ tự với unit khác.
- `[Service]`: cách khởi chạy, danh tính thực thi, hành vi restart, thời gian chờ và các giới hạn.
- `[Install]`: cách liên kết service với target khi enable.

Ví dụ một unit cho API đặt hàng:

```ini
[Unit]
Description=Orders API
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders-api/current
ExecStart=/opt/orders-api/current/Orders.Api --urls=http://127.0.0.1:8080
EnvironmentFile=/etc/orders-api/orders-api.env
Restart=on-failure
RestartSec=5
TimeoutStartSec=60
TimeoutStopSec=30
KillSignal=SIGTERM
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
StateDirectory=orders-api
ReadWritePaths=/var/lib/orders-api

[Install]
WantedBy=multi-user.target
```

Các thiết lập trên thể hiện một số quyết định quan trọng:

- `Type=simple` phù hợp với ứng dụng chạy foreground và để systemd theo dõi tiến trình được khởi chạy. Nếu chương trình cần thông báo rõ rằng nó đã sẵn sàng, có thể cân nhắc `Type=notify` khi ứng dụng tích hợp giao thức thông báo của systemd.
- `User` và `Group` chạy ứng dụng bằng tài khoản riêng. Service không nên chạy bằng quyền root nếu không có yêu cầu đặc biệt.
- `WorkingDirectory`, `ExecStart` và `EnvironmentFile` xác định thư mục làm việc, lệnh chạy và nguồn cấu hình.
- `Restart=on-failure` yêu cầu systemd khởi động lại khi tiến trình kết thúc do lỗi. `RestartSec` tạo khoảng nghỉ trước lần thử tiếp theo.
- `TimeoutStopSec` cho ứng dụng thời gian đóng kết nối và hoàn tất công việc trước khi service manager buộc dừng tiến trình.
- `NoNewPrivileges`, `PrivateTmp`, `ProtectSystem` và `ProtectHome` là các lớp giới hạn quyền truy cập; cần kiểm tra ứng dụng có đủ quyền ghi vào các thư mục dữ liệu cần thiết hay không.
- `Wants` và `After` lần lượt thể hiện quan hệ phụ thuộc mong muốn và thứ tự khởi động. `After` chỉ sắp xếp thứ tự, tự nó không bảo đảm unit được khởi động.

`network-online.target` cũng không chứng minh rằng một dịch vụ bên ngoài như database đã sẵn sàng nhận truy vấn. Nếu ứng dụng phụ thuộc vào database hoặc message broker, ứng dụng vẫn cần xử lý retry, timeout và mất kết nối trong thời gian chạy. Việc chỉ sắp xếp thứ tự boot không thay thế khả năng phục hồi ở cấp ứng dụng.

### Cài đặt và vận hành unit

Giả sử file được lưu thành `orders-api.service`. Quy trình minh họa:

```bash
sudo install -o root -g root -m 0644 orders-api.service /etc/systemd/system/orders-api.service
sudo systemd-analyze verify /etc/systemd/system/orders-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now orders-api.service
sudo systemctl status orders-api.service
```

Ý nghĩa từng lệnh:

- `install` chép unit vào vị trí cấu hình với owner và mode xác định.
- `systemd-analyze verify` kiểm tra cú pháp và một số vấn đề trong định nghĩa unit.
- `daemon-reload` yêu cầu systemd đọc lại các file unit sau khi chúng được thêm hoặc sửa.
- `enable --now` vừa cấu hình tự khởi động theo target, vừa khởi động service hiện tại.
- `status` cho biết trạng thái, thông tin tiến trình và một phần log gần đây.

Các lệnh kiểm tra thường dùng:

```bash
sudo systemctl is-enabled orders-api.service
sudo systemctl is-active orders-api.service
sudo systemctl restart orders-api.service
sudo systemctl stop orders-api.service
sudo journalctl -u orders-api.service --since "15 minutes ago"
sudo journalctl -u orders-api.service -f
```

Cần phân biệt ba thao tác dễ nhầm:

- `systemctl daemon-reload` nạp lại định nghĩa unit của systemd.
- `systemctl reload orders-api` yêu cầu ứng dụng đang chạy nạp lại cấu hình nếu unit đã khai báo cơ chế `ExecReload` hoặc hỗ trợ reload tương ứng.
- `systemctl restart orders-api` dừng rồi khởi động lại service.

Không phải ứng dụng nào cũng hỗ trợ reload. Nếu unit không định nghĩa hành động reload, lệnh reload có thể thất bại. Khi thay đổi file unit, hãy chạy `daemon-reload`; khi thay đổi binary hoặc cấu hình mà ứng dụng không thể nạp nóng, hãy thực hiện restart theo quy trình đã kiểm tra.

### Chính sách restart và vòng lặp lỗi

Tự khởi động lại giúp service phục hồi sau một số lỗi tiến trình, nhưng restart vô hạn với khoảng nghỉ quá ngắn có thể làm hệ thống quá tải và che khuất nguyên nhân gốc. systemd có các giới hạn khởi động lại như `StartLimitIntervalSec` và `StartLimitBurst` để giới hạn số lần thử trong một khoảng thời gian.

Cần chọn chính sách theo đặc điểm ứng dụng:

- `Restart=on-failure` thường phù hợp với service dài hạn cần phục hồi khi thoát lỗi.
- `Restart=always` có thể phù hợp với một số tiến trình phải luôn tồn tại, kể cả khi thoát với mã 0; cần cân nhắc hành vi khi quản trị viên chủ động stop service.
- `Restart=no` phù hợp khi hệ thống giám sát hoặc bộ điều phối bên ngoài chịu trách nhiệm quyết định khởi động lại.

Một service liên tục restart là dấu hiệu cần điều tra. Hãy xem exit code, log, cấu hình, quyền truy cập, phụ thuộc và giới hạn tài nguyên thay vì chỉ tăng số lần thử.

## 4. Quản lý service trên Windows với Service Control Manager

Windows Service Control Manager (SCM) là thành phần hệ điều hành chịu trách nhiệm quản lý các dịch vụ Windows. SCM lưu thông tin đăng ký service, khởi động và dừng dịch vụ, theo dõi trạng thái mà service báo cáo và hỗ trợ các hành động phục hồi được cấu hình.

Một Windows service cần được xây dựng để tích hợp với cơ chế điều khiển dịch vụ của Windows. Chương trình chạy như một console app thông thường không tự động trở thành service chỉ vì được đăng ký với SCM. Với ứng dụng .NET Worker Service, có thể tích hợp hosting lifetime dành cho Windows Service để ứng dụng nhận và xử lý các lệnh điều khiển đúng cách.

Ví dụ tạo và vận hành một service đã được chuẩn bị dưới dạng executable tương thích với Windows Service:

```powershell
New-Service -Name "OrdersApi" `
  -DisplayName "Orders API" `
  -BinaryPathName "C:\Services\OrdersApi\Orders.Api.exe" `
  -StartupType Automatic

Start-Service -Name "OrdersApi"
Get-Service -Name "OrdersApi"
Restart-Service -Name "OrdersApi"
Stop-Service -Name "OrdersApi"
```

Các thuộc tính quan trọng cần xác định khi cấu hình service gồm:

- **Binary path và arguments:** file thực thi cùng tham số khởi chạy.
- **Startup type:** tự động, tự động có độ trễ, thủ công hoặc disabled tùy chính sách.
- **Service account:** danh tính chạy service và quyền truy cập tài nguyên. Ưu tiên tài khoản dịch vụ có quyền tối thiểu cần thiết.
- **Dependencies:** các service khác cần hoạt động trước hoặc trong thời gian service chạy.
- **Recovery actions:** hành động khi service thất bại, ví dụ thử khởi động lại theo số lần và khoảng nghỉ được cấu hình.
- **Service description và display name:** thông tin giúp người vận hành nhận diện đúng dịch vụ.

SCM có thể báo service đang ở trạng thái Running, nhưng điều đó chỉ cho biết service đã báo trạng thái hoạt động. Nó không xác nhận endpoint trả kết quả đúng hoặc nghiệp vụ hoàn tất. Ứng dụng cần báo trạng thái hợp lệ cho SCM và đồng thời cung cấp health endpoint, log hoặc metric để hệ thống giám sát kiểm tra sâu hơn.

Khi dừng, service cần xử lý yêu cầu stop, ngừng nhận công việc mới, hoàn tất hoặc hủy công việc đang xử lý theo chính sách, đóng kết nối và báo trạng thái dừng. Nếu ứng dụng không phản hồi trong thời gian chờ, thao tác dừng có thể bị kéo dài hoặc bị buộc kết thúc, làm tăng nguy cơ mất công việc đang xử lý.

## 5. Thiết kế ứng dụng để service manager quản lý an toàn

Service manager chỉ có thể điều phối tốt khi ứng dụng tuân thủ hợp đồng vòng đời. Một ứng dụng nền cần xác định rõ cách khởi tạo, báo sẵn sàng, xử lý lỗi và đóng lại.

### Khởi động và readiness

Khởi động tiến trình không đồng nghĩa với sẵn sàng nhận yêu cầu. Ứng dụng có thể cần nạp cấu hình, tạo connection pool, kiểm tra schema, kết nối message broker hoặc nạp cache trước khi phục vụ lưu lượng.

Nên phân biệt:

- **Process started:** tiến trình đã được tạo và đang thực thi.
- **Application initialized:** các thành phần nội bộ cần thiết đã khởi tạo.
- **Ready:** ứng dụng có thể xử lý loại yêu cầu được giao.
- **Healthy:** ứng dụng vẫn hoạt động trong các điều kiện vận hành đã định.

Với systemd, `Type=notify` có thể giúp service thông báo trạng thái khởi tạo hoàn tất nếu ứng dụng hỗ trợ giao thức tương ứng. Với các hệ thống khác, readiness thường được kiểm tra qua endpoint hoặc cơ chế riêng. Không nên đánh dấu sẵn sàng chỉ vì cổng TCP đã mở nếu các phụ thuộc bắt buộc vẫn chưa dùng được.

### Dừng có trật tự

Khi nhận yêu cầu dừng, ứng dụng nên:

1. Ngừng nhận yêu cầu hoặc công việc mới.
2. Rút khỏi cơ chế nhận lưu lượng nếu có load balancer hoặc service discovery.
3. Hoàn tất công việc đang xử lý trong giới hạn thời gian.
4. Commit hoặc giải phóng tài nguyên theo đúng ngữ nghĩa giao dịch.
5. Đóng kết nối database, broker, socket và thread pool.
6. Kết thúc tiến trình trước khi hết thời gian chờ của service manager.

Trên Linux, systemd thường gửi tín hiệu dừng như SIGTERM rồi chờ trong khoảng `TimeoutStopSec`; nếu tiến trình không kết thúc, nó có thể bị buộc dừng. Trên Windows, ứng dụng nhận lệnh điều khiển stop từ SCM và cần phản hồi trạng thái phù hợp. Thời gian chờ phải đủ cho quá trình drain bình thường nhưng cũng cần có giới hạn để tránh service treo vô thời hạn.

### Tách cấu hình và bảo vệ secret

Đường dẫn binary, tham số, cấu hình theo môi trường và secret cần được quản lý có chủ đích:

- Đưa cấu hình thay đổi theo môi trường ra khỏi artifact để cùng một artifact có thể triển khai ở nhiều môi trường.
- Lưu secret trong secret manager hoặc cơ chế credential phù hợp; giới hạn quyền đọc theo danh tính service.
- Tránh ghi secret vào command line, log, file unit hoặc repository.
- Thiết lập owner, group và file permission rõ ràng cho file cấu hình.
- Xác minh service có thể đọc cấu hình nhưng không có quyền sửa các file triển khai hoặc secret ngoài phạm vi cần thiết.

Nếu cấu hình sai khiến service không khởi động, log lỗi cần chỉ ra tên cấu hình hoặc thành phần bị thiếu nhưng không tiết lộ giá trị bí mật.

## 6. Bố trí artifact và phát hành phiên bản có thể phục hồi

Một cách triển khai dễ quản lý là giữ mỗi phiên bản trong một thư mục riêng, ví dụ:

```text
/opt/orders-api/
  releases/
    2026.12.01/
    2026.12.02/
  current -> releases/2026.12.02/

/etc/orders-api/
  orders-api.env

/var/lib/orders-api/
  ...
```

Service unit trỏ đến đường dẫn ổn định `/opt/orders-api/current`. Khi phát hành, đội ngũ:

1. Chép artifact mới vào thư mục release riêng.
2. Xác minh file, quyền thực thi, checksum và cấu hình cần thiết.
3. Chạy kiểm tra trước khởi động nếu có thể.
4. Chuyển liên kết `current` sang release mới.
5. Restart service để tiến trình mới dùng artifact vừa chọn.
6. Kiểm tra trạng thái, readiness, log và hành trình quan trọng.
7. Chỉ dọn release cũ sau khi thời gian quan sát và chính sách lưu giữ cho phép.

Cách tổ chức này giúp giữ lại phiên bản trước để phục hồi nhanh. Nếu phiên bản mới gặp lỗi, chuyển `current` về release đã biết là tốt rồi restart service. Tuy nhiên, việc đổi lại binary không tự hoàn tác thay đổi schema hoặc dữ liệu. Migration phải được thiết kế tương thích ngược hoặc có phương án phục hồi riêng.

Với Windows, có thể dùng thư mục phiên bản riêng và cập nhật binary path hoặc nội dung thư mục cài đặt theo quy trình có kiểm soát. Cần bảo đảm không thay executable trong lúc service đang dùng file đó theo cách có thể làm hỏng lần khởi động tiếp theo; thường nên dừng hoặc drain service theo kế hoạch trước khi thay file, rồi khởi động và xác minh.

## 7. Kiểm tra sau khi service manager báo chạy

Trạng thái Running hoặc Active là một tín hiệu ở lớp quản lý tiến trình. Để xác nhận triển khai, cần kiểm tra sâu hơn theo từng lớp.

| Lớp | Câu hỏi | Bằng chứng phù hợp |
|---|---|---|
| Service manager | Service đã được đăng ký, enable và đang chạy? | systemctl status, Get-Service |
| Process | Đúng executable, arguments và danh tính? | PID, process command line, service configuration |
| Startup | Ứng dụng đã khởi tạo và sẵn sàng? | Readiness endpoint, startup log, notify state |
| Dependency | Database, broker và dịch vụ cần thiết có truy cập được? | Connection check, dependency metric |
| Application | API hoặc worker có xử lý đúng? | Smoke test, synthetic request, queue processing |
| Business | Kết quả nghiệp vụ có đúng? | Transaction verification, đối soát dữ liệu |

Trên Linux, `systemctl status` và `journalctl -u` giúp kiểm tra trạng thái cùng log. Trên Windows, có thể kiểm tra trạng thái bằng `Get-Service`, xem Event Viewer và log ứng dụng. Cần ghép thông tin thời điểm, phiên bản và correlation ID để nối lỗi ứng dụng với lần triển khai tương ứng.

Đối với worker xử lý hàng đợi, chỉ kiểm tra HTTP endpoint có thể không đủ. Cần xác minh worker đã kết nối broker, nhận được thông điệp thử nghiệm phù hợp và ghi nhận kết quả xử lý đúng. Với API, cần kiểm tra request mẫu qua đường đi thật, gồm xác thực, phụ thuộc và kết quả dữ liệu.

## 8. Lỗi thường gặp khi triển khai service

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Service không khởi động | Sai binary path, thiếu quyền execute, cấu hình lỗi hoặc thiếu thư viện | Kiểm tra service definition, exit code và startup log |
| Khởi động rồi dừng ngay | Ứng dụng thoát sớm, tham số sai hoặc không chạy foreground | Chạy kiểm tra có kiểm soát, xem process type và log |
| Restart liên tục | Lỗi cấu hình, phụ thuộc không sẵn sàng, crash hoặc health watchdog timeout | Xem log theo từng lần restart, exit status và giới hạn restart |
| Chạy được thủ công nhưng thất bại dưới service | Khác user, working directory, PATH, environment hoặc quyền file | So sánh môi trường thực thi và cấp quyền tối thiểu cần thiết |
| Service Active nhưng API không dùng được | Ứng dụng chưa ready, bind sai địa chỉ/cổng hoặc dependency lỗi | Kiểm tra readiness, socket, log và dependency |
| Dừng service quá lâu | Không drain công việc, deadlock hoặc timeout không phù hợp | Kiểm tra shutdown handler, công việc đang chạy và stop timeout |
| Phiên bản mới không được sử dụng | Service chưa restart, unit chưa reload hoặc đường dẫn release chưa đổi | Xác minh PID, executable path, phiên bản trả về từ ứng dụng |
| Rollback binary nhưng lỗi vẫn còn | Schema hoặc dữ liệu đã thay đổi theo cách không tương thích | Kiểm tra migration, dữ liệu và khả năng tương thích phiên bản |

Khi điều tra, hãy ghi nhận thời điểm và trạng thái trước khi thay đổi cấu hình. Việc restart lặp lại hoặc xóa log có thể làm mất bằng chứng về nguyên nhân đầu tiên. Nếu service bị giới hạn số lần khởi động, chỉ reset trạng thái lỗi sau khi đã xử lý nguyên nhân và có kế hoạch thử lại.

## 9. Service manager và bộ điều phối container

Service manager của hệ điều hành quản lý tiến trình trên một máy hoặc một hệ điều hành. Bộ điều phối container như Kubernetes quản lý workload ở phạm vi cluster, bao gồm placement, replica, rollout, service discovery và phục hồi pod.

Hai lớp có thể cùng tồn tại:

- Trên máy chủ Linux, systemd quản lý container runtime hoặc các daemon nền của máy.
- Kubernetes quản lý Pod và container thông qua controller, kubelet và container runtime.
- Ứng dụng trong container thường chạy foreground như tiến trình chính để runtime và orchestrator theo dõi; không cần chạy thêm một service manager đầy đủ bên trong container nếu không có yêu cầu kiến trúc rõ ràng.

Cần tránh tạo hai lớp giám sát cạnh tranh cùng khởi động lại một tiến trình mà không hiểu quan hệ của chúng. Ví dụ, nếu ứng dụng trong container tự daemonize và thoát khỏi tiến trình chính, container runtime có thể kết luận container đã kết thúc dù tiến trình con còn tồn tại. Thiết kế một tiến trình chính rõ ràng giúp trạng thái container, log và tín hiệu dừng được truyền đúng.

## 10. Checklist triển khai tiến trình qua service manager

Trước khi phát hành, hãy xác nhận:

- [ ] Artifact có phiên bản xác định, đúng kiến trúc hệ điều hành và đúng đường dẫn cài đặt.
- [ ] Service definition khai báo đúng executable, arguments, working directory và environment.
- [ ] Tài khoản service có quyền tối thiểu cần thiết để đọc cấu hình và ghi dữ liệu.
- [ ] Phụ thuộc và thứ tự khởi động được khai báo phù hợp; ứng dụng vẫn xử lý được dependency chưa sẵn sàng.
- [ ] Startup type, enablement và restart policy phù hợp với vai trò của service.
- [ ] Ứng dụng hỗ trợ readiness và dừng có trật tự trong thời gian chờ được cấu hình.
- [ ] Secret không bị lộ qua command line, repository hoặc log.
- [ ] Log và trạng thái có thể truy cập để điều tra sau triển khai.
- [ ] Smoke test xác nhận ứng dụng hoạt động qua đường đi thực tế.
- [ ] Phiên bản trước và phương án rollback đã được chuẩn bị; migration dữ liệu có kế hoạch riêng.

Service manager giúp tiến trình chạy ổn định qua vòng đời của máy chủ và cung cấp một giao diện vận hành nhất quán. Một lần triển khai chỉ hoàn tất khi định nghĩa service, artifact, quyền, cấu hình và hành vi vòng đời khớp nhau, đồng thời ứng dụng vượt qua các kiểm tra sau khởi động. Việc service báo Active hoặc Running là điểm bắt đầu của xác minh, không phải bằng chứng cuối cùng rằng ứng dụng đã sẵn sàng phục vụ người dùng.

