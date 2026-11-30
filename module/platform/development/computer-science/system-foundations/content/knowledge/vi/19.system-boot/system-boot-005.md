# Phụ thuộc dịch vụ, khởi động song song và trạng thái sẵn sàng

Khi máy tính khởi động, hệ điều hành phải đưa nhiều thành phần vào hoạt động: filesystem, mạng, dịch vụ định danh, cơ sở dữ liệu, hàng đợi thông điệp và ứng dụng. Một dịch vụ có thể cần dịch vụ khác trước khi làm việc. Ví dụ, API đơn hàng cần cơ sở dữ liệu; worker cần message broker; một ứng dụng tải cấu hình từ mạng cần giao diện mạng được cấu hình. Nếu khởi động sai thứ tự, dịch vụ có thể thất bại dù mọi chương trình đều tồn tại trên máy.

Một trình quản lý dịch vụ hiện đại mô hình hóa các quan hệ này thành đồ thị phụ thuộc. Những dịch vụ không có ràng buộc thứ tự có thể được khởi động song song, giúp rút ngắn thời gian boot. Tuy nhiên, “tiến trình đã được tạo” không đồng nghĩa “ứng dụng đã sẵn sàng nhận yêu cầu”. Thiết kế đúng cần phân biệt phụ thuộc kích hoạt, thứ tự khởi động, readiness, khả năng phục hồi và phụ thuộc trong thời gian chạy.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối firmware, bootloader, kernel, init system, tiến trình, mạng, filesystem và hệ phân tán. Ta sẽ mô hình hóa dependency graph, hiểu critical path, đọc các chỉ thị systemd, xây dựng unit mẫu và chẩn đoán vì sao một dịch vụ khởi động chậm hoặc báo active quá sớm.

## 1. Các giai đoạn khởi động hệ thống

Một máy tính đi qua nhiều giai đoạn trước khi người dùng có thể sử dụng dịch vụ:

1. **Firmware:** BIOS hoặc UEFI khởi tạo phần cứng cơ bản, thực hiện kiểm tra cần thiết và chọn thiết bị khởi động.
2. **Bootloader:** nạp kernel và thường cả initramfs/initrd, sau đó chuyển quyền điều khiển cho kernel.
3. **Kernel:** khởi tạo CPU, bộ nhớ, driver nền tảng, scheduler và các subsystem; gắn root filesystem hoặc chuẩn bị để gắn nó.
4. **Initramfs:** nếu được dùng, chạy môi trường user space tối thiểu để tìm và gắn root filesystem thật, giải mã volume hoặc chuẩn bị storage.
5. **Init/system manager:** tiến trình PID 1 khởi tạo các dịch vụ, mount, socket, target và tác vụ hệ thống theo dependency graph.
6. **Dịch vụ ứng dụng:** database, network service, agent, API và worker được kích hoạt theo nhu cầu và thứ tự cần thiết.
7. **Readiness:** các dịch vụ hoàn tất khởi tạo nội bộ, mở tài nguyên cần thiết và thông báo có thể nhận công việc.

```mermaid
flowchart TD
    A["Firmware BIOS/UEFI"] --> B["Bootloader"]
    B --> C["Kernel + initramfs"]
    C --> D["Gắn root filesystem"]
    D --> E["Init / service manager"]
    E --> F["Mounts, sockets, targets"]
    F --> G["System services"]
    G --> H["Application services"]
    H --> I["Readiness / hệ thống phục vụ"]
```

Trình tự cụ thể phụ thuộc hệ điều hành và cấu hình. Linux thường dùng systemd làm init system, nhưng cũng có các hệ thống dùng SysV init, OpenRC, runit hoặc cơ chế khác. Những nguyên tắc về dependency, thứ tự và readiness vẫn áp dụng dù cú pháp cấu hình khác nhau.

## 2. Phụ thuộc dịch vụ và thứ tự khởi động là hai quan hệ khác nhau

Khi dịch vụ A cần dịch vụ B, ta phải trả lời hai câu hỏi:

- **Activation dependency:** khi A được yêu cầu khởi động, B có cần được kích hoạt theo không?
- **Ordering dependency:** nếu cả A và B đều được khởi động, dịch vụ nào phải bắt đầu trước?

Hai quan hệ này không đồng nhất. Trong systemd, `Wants=` hoặc `Requires=` biểu diễn quan hệ phụ thuộc kích hoạt; `After=` hoặc `Before=` biểu diễn quan hệ thứ tự. Chỉ khai báo `After=` không tự kích hoạt dịch vụ kia. Ngược lại, `Requires=` không tự bảo đảm thứ tự nếu không có quan hệ ordering phù hợp.

Ví dụ, API cần database:

```ini
[Unit]
Requires=database.service
After=database.service
```

`Requires=` yêu cầu systemd kéo `database.service` vào khi kích hoạt API và tạo quan hệ phụ thuộc mạnh hơn `Wants=`. `After=` yêu cầu job khởi động API được sắp sau job khởi động database nếu cả hai cùng được đưa vào transaction. Cấu hình này vẫn chưa chứng minh database đã sẵn sàng nhận truy vấn; điều đó phụ thuộc kiểu service và tín hiệu readiness của database.

### Ví dụ phân biệt

| Cấu hình | Điều nó thể hiện | Điều nó không bảo đảm |
|---|---|---|
| `After=database.service` | Nếu cả hai cùng khởi động, job của service hiện tại được sắp sau database | Không tự kéo database vào; không chứng minh database đã nhận truy vấn |
| `Requires=database.service` | Kích hoạt database cùng service hiện tại; quan hệ phụ thuộc mạnh | Không tự xác định thứ tự khởi động nếu thiếu `After=` |
| `Wants=database.service` | Thử kích hoạt database như một phụ thuộc yếu | Database thất bại không nhất thiết làm service hiện tại thất bại |
| `Requires=` kết hợp `After=` | Vừa kéo dependency vào, vừa đặt thứ tự khởi động | Không thay thế readiness protocol ở cấp ứng dụng |

Một dịch vụ có thể phụ thuộc nhiều thành phần. Ví dụ API đơn hàng cần database và cấu hình mạng; worker cần broker và thư mục chứa dữ liệu. Hãy mô tả chính xác điều kiện cần thiết thay vì thêm mọi dịch vụ vào danh sách phụ thuộc một cách máy móc.

## 3. Dependency graph và thứ tự topo

Có thể mô hình hóa các dịch vụ thành một đồ thị có hướng. Mỗi node là một unit; cạnh thể hiện một quan hệ phụ thuộc hoặc thứ tự. Trong sơ đồ bên dưới, mũi tên đi từ prerequisite (thành phần cần có trước) đến service phụ thuộc vào nó. Nếu đồ thị không có chu trình, nó là DAG (Directed Acyclic Graph). Một thứ tự khởi động hợp lệ có thể được tạo bằng topological sort: mọi node phụ thuộc phải được xử lý trước node cần nó theo quan hệ đã khai báo.

Ví dụ một máy chủ ứng dụng:

```mermaid
flowchart TD
    K["Kernel và root filesystem"] --> N["Network configuration"]
    K --> D["Database storage / mount"]
    D --> DB["Database service"]
    N --> API["Orders API"]
    DB --> API
    N --> MQ["Message broker"]
    MQ --> W["Background worker"]
    DB --> W
    API --> R["Readiness của ứng dụng"]
    W --> R
```

Trong đồ thị này, API phải chờ database và mạng theo nhu cầu triển khai; worker cần broker và database. API và broker có thể khởi động song song nếu không có quan hệ thứ tự giữa chúng. Database storage/mount cần sẵn sàng trước database process.

### Chu trình phụ thuộc

Một đồ thị như sau không có thứ tự khởi động hợp lệ:

```mermaid
flowchart LR
    A["Service A"] --> B["Service B"]
    B --> C["Service C"]
    C --> A
```

Nếu A là prerequisite của B, B là prerequisite của C và C là prerequisite của A, không node nào có thể thỏa điều kiện ban đầu. System manager có thể phát hiện dependency cycle và báo lỗi hoặc loại bỏ một số job khỏi transaction. Cần sửa mô hình phụ thuộc, tách bước khởi tạo hoặc chuyển một quan hệ thành phụ thuộc runtime có retry.

Không nên dùng quan hệ khởi động để biểu diễn một phụ thuộc chỉ cần khi xử lý một loại request hiếm. Điều đó làm đồ thị boot lớn hơn và có thể tạo chu trình không cần thiết.

## 4. Khởi động song song và critical path

Nếu hai dịch vụ không có ràng buộc thứ tự, system manager có thể khởi động chúng đồng thời. Điều này giảm tổng thời gian boot so với việc khởi động tuần tự tất cả dịch vụ.

Giả sử:

- Network configuration mất 4 giây.
- Database mất 8 giây.
- Message broker mất 5 giây.
- API mất 3 giây sau khi network và database sẵn sàng.
- Worker mất 2 giây sau khi database và broker sẵn sàng.

Network, database và broker có thể bắt đầu song song. API bắt đầu sau network và database; worker bắt đầu sau database và broker. Tổng thời gian đến khi cả API và worker sẵn sàng là khoảng 11 giây theo mô hình đơn giản: database 8 giây, sau đó API cần 3 giây; worker có thể sẵn sàng sau database 8 giây nếu broker đã hoàn tất ở giây 5, nên nhánh API là critical path.

```mermaid
gantt
    title Ví dụ khởi động song song (đơn vị: giây)
    dateFormat X
    axisFormat %s
    section Nền tảng
    Network          :n1, 0, 4
    Database         :d1, 0, 8
    Message broker   :m1, 0, 5
    section Ứng dụng
    Orders API       :a1, 8, 3
    Worker           :w1, 8, 2
```

**Critical path** là chuỗi phụ thuộc có tổng thời gian dài nhất quyết định thời điểm mục tiêu cuối cùng có thể hoàn thành. Tối ưu một dịch vụ không nằm trên critical path có thể không làm thời gian boot tổng giảm. Ngược lại, giảm thời gian khởi tạo database hoặc cho phép database sẵn sàng sớm hơn có thể rút ngắn thời gian API phục vụ.

Khởi động song song không có nghĩa là càng nhiều tiến trình cùng chạy càng tốt. Nếu hàng chục dịch vụ cùng đọc đĩa, CPU hoặc giải nén dữ liệu, chúng có thể tranh chấp I/O và CPU, làm thời gian từng dịch vụ tăng lên. Scheduler, giới hạn tài nguyên và khả năng thiết bị cũng ảnh hưởng thời gian thực tế.

### Đánh đổi khi tăng mức song song

- **Lợi ích:** tận dụng CPU nhiều lõi, chồng lấp I/O, giảm thời gian chờ tuần tự.
- **Chi phí:** tranh chấp CPU, storage, lock và network; tăng peak memory; log khó đọc theo thứ tự thời gian.
- **Rủi ro:** race condition trong script khởi tạo, nhiều dịch vụ cùng sửa một trạng thái hoặc giả định thứ tự không được khai báo.
- **Giải pháp:** khai báo dependency thực sự, dùng transaction/lock cho trạng thái chia sẻ, đặt giới hạn tài nguyên và đo critical path.

## 5. Các kiểu dependency phổ biến trong systemd

systemd có nhiều chỉ thị để mô tả quan hệ giữa unit. Những chỉ thị thường gặp trong `[Unit]` gồm:

| Chỉ thị | Ý nghĩa khái quát | Trường hợp sử dụng |
|---|---|---|
| `Wants=` | Kích hoạt các unit được liệt kê như phụ thuộc yếu | Thành phần hữu ích nhưng không bắt buộc |
| `Requires=` | Kích hoạt unit được yêu cầu; thất bại khi khởi động có thể làm unit hiện tại không khởi động nếu thứ tự phù hợp | Phụ thuộc bắt buộc trong giai đoạn khởi động |
| `Requisite=` | Kiểm tra unit được liệt kê đã active; không tự kích hoạt unit đó | Chỉ khởi động nếu dependency đã được đưa lên trước |
| `BindsTo=` | Phụ thuộc mạnh hơn `Requires`; unit hiện tại bị dừng khi unit được bind biến mất hoặc dừng | Vòng đời phải gắn chặt với thiết bị hoặc unit khác |
| `PartOf=` | Truyền thao tác stop/restart từ unit được liệt kê sang unit hiện tại | Gom vòng đời của các unit liên quan |
| `After=` | Đặt thứ tự hiện tại sau unit được liệt kê | Điều khiển thứ tự khởi động và dừng |
| `Before=` | Đặt thứ tự hiện tại trước unit được liệt kê | Định nghĩa thứ tự theo chiều ngược lại |
| `Conflicts=` | Hai unit không nên active đồng thời; kích hoạt một unit có thể kéo theo stop unit xung đột | Chọn một trong nhiều chế độ/dịch vụ loại trừ nhau |

`Wants=`, `Requires=`, `BindsTo=` và `PartOf=` mô tả các loại phụ thuộc với hành vi vòng đời khác nhau. `After=` và `Before=` chỉ điều khiển thứ tự. Cần đọc `man systemd.unit` của phiên bản đang chạy vì các tương tác giữa dependency, ordering, job transaction và trạng thái unit có chi tiết cụ thể.

### Dependency và ordering không thay thế nhau

Một cấu hình như:

```ini
[Unit]
Wants=cache.service
After=cache.service
```

nghĩa là systemd thử kích hoạt cache cùng service hiện tại và sắp service hiện tại khởi động sau cache. Nếu cache không khởi động được, service hiện tại vẫn có thể khởi động vì `Wants=` là phụ thuộc yếu.

Trong khi đó:

```ini
[Unit]
Requires=database.service
After=database.service
```

thể hiện database là phụ thuộc bắt buộc trong transaction khởi động. Nếu database không khởi động thành công và API được sắp sau database, API sẽ không được khởi động thành công theo quan hệ này. Dù vậy, database service được xem là đã start khi nào còn phụ thuộc `Type=` và readiness của chính unit đó.

## 6. Thứ tự khởi động và dừng trong systemd

`After=` quy định thứ tự start: unit hiện tại được start sau unit được nêu. Khi dừng, thứ tự được đảo ngược để unit hiện tại thường dừng trước dependency mà nó cần. `Before=` thiết lập quan hệ ngược lại.

Ví dụ:

```ini
[Unit]
Requires=database.service
After=database.service
```

Khi khởi động, database được xử lý trước API. Khi dừng theo transaction phù hợp, API được dừng trước database để không còn client nội bộ sử dụng database trong lúc dependency bị dừng.

Không có `After=` thì systemd không tự suy ra thứ tự từ `Requires=`. Nếu hai unit cùng được kích hoạt và không có ordering relation, chúng có thể được start song song.

### Target và WantedBy

Target là unit dùng để nhóm hoặc tạo mốc đồng bộ cho một tập unit. Ví dụ `multi-user.target` thường đại diện hệ thống đã vào chế độ đa người dùng với các dịch vụ nền cần thiết.

Một unit service có thể chứa:

```ini
[Install]
WantedBy=multi-user.target
```

`WantedBy=` là thông tin dùng khi enable unit. `systemctl enable` tạo symlink để target kéo service vào lúc target được kích hoạt; chỉ thị này không tự khởi động service ngay tại thời điểm chạy lệnh. Dùng `systemctl enable --now example.service` nếu muốn vừa enable vừa start ngay.

`Wants=` và `Requires=` là dependency được áp dụng khi unit được kích hoạt. `WantedBy=` thường tạo quan hệ ngược thông qua symlink trong thư mục `.wants/` của target.

## 7. Trạng thái started không đồng nghĩa readiness

Một vấn đề phổ biến khi khởi động dịch vụ là nhầm lẫn giữa ba mốc:

1. **Process created:** tiến trình đã được tạo.
2. **Service started:** system manager xem unit đã vượt qua điều kiện start theo `Type=`.
3. **Application ready:** ứng dụng đã hoàn thành khởi tạo và có thể phục vụ loại công việc cần thiết.

Ba mốc này có thể cách nhau đáng kể. Một server có thể đã mở process nhưng còn đang đọc cấu hình, khôi phục database, chạy migration, nạp model hoặc tạo connection pool. Nếu client kết nối ngay khi socket chưa listen hoặc backend chưa sẵn sàng, request có thể thất bại.

### Các loại Type= của systemd

| `Type=` | Khi nào systemd xem service đã start | Lưu ý |
|---|---|---|
| `simple` | Sau khi tiến trình chính được khởi chạy theo cơ chế đơn giản của systemd | Không chờ ứng dụng hoàn tất khởi tạo; lỗi `execve()` có thể khó được phát hiện sớm hơn so với `exec` |
| `exec` | Sau khi chương trình chính đã được `execve()` thành công | Chứng minh chương trình đã được thực thi, không chứng minh ứng dụng đã sẵn sàng |
| `forking` | Sau khi tiến trình ban đầu fork và tiến trình cha thoát theo mô hình daemon | Thường cần `PIDFile=` để systemd xác định main process rõ ràng |
| `oneshot` | Sau khi lệnh `ExecStart=` hoàn tất thành công | Phù hợp tác vụ khởi tạo ngắn; có thể dùng `RemainAfterExit=yes` để unit ở trạng thái active sau khi lệnh kết thúc |
| `notify` | Sau khi ứng dụng gửi thông báo readiness `READY=1` qua cơ chế sd_notify | Phù hợp ứng dụng biết chính xác thời điểm sẵn sàng |
| `dbus` | Sau khi service có được tên bus D-Bus được cấu hình | Dùng cho dịch vụ đăng ký tên trên D-Bus |

`Type=notify` cho phép ứng dụng báo readiness sau khi hoàn thành các bước cần thiết. Ứng dụng có thể gửi thông báo qua thư viện `sd_notify()` hoặc công cụ phù hợp. Chỉ khi ứng dụng gửi `READY=1`, systemd mới xem startup đã hoàn tất theo kiểu này.

Luồng khởi tạo ở mức khái niệm:

```text
load_configuration()
connect_required_database()
run_required_initialization()
open_listening_socket()
sd_notify(0, "READY=1")
```

Ứng dụng chỉ gửi `READY=1` sau khi các điều kiện bắt buộc đã được đáp ứng. Nếu dùng `WatchdogSec=`, ứng dụng còn phải gửi `WATCHDOG=1` theo chu kỳ phù hợp trong lúc hoạt động; watchdog heartbeat và readiness là hai thông báo có mục đích khác nhau.

`Type=exec` hữu ích để phát hiện lỗi thực thi chương trình sớm hơn `simple`, nhưng vẫn không phải health check. `Type=oneshot` phù hợp migration hoặc tạo thư mục; nó không nên được dùng để giả lập một daemon lâu dài nếu lệnh đã kết thúc.

## 8. Readiness ở cấp ứng dụng

Readiness nên mô tả khả năng thực hiện công việc mà dịch vụ cam kết, không chỉ việc process còn tồn tại.

Ví dụ, một API có thể chỉ ready khi:

- Đọc được cấu hình bắt buộc và secrets.
- Kết nối được database và kiểm tra schema tương thích.
- Khởi tạo xong connection pool.
- Nạp xong dữ liệu hoặc model cần cho request.
- Mở socket lắng nghe và đăng ký endpoint cần thiết.
- Hoàn tất các bước migration hoặc kiểm tra phiên bản theo quy trình triển khai.

Một dịch vụ có thể có nhiều mức readiness. Nó có thể sẵn sàng phục vụ health endpoint nhưng chưa sẵn sàng xử lý đơn hàng vì downstream payment gateway chưa kết nối. Cần định nghĩa readiness theo hợp đồng của dịch vụ và loại request được nhận.

### Readiness, liveness và startup probe

Trong các nền tảng điều phối ứng dụng, thường phân biệt:

- **Startup probe:** xác nhận ứng dụng đã hoàn tất giai đoạn khởi tạo ban đầu; trong lúc startup chưa thành công, hệ thống có thể trì hoãn các probe khác.
- **Readiness probe:** xác định ứng dụng có nên nhận traffic mới hay không.
- **Liveness probe:** xác định ứng dụng có còn hoạt động theo cách cần thiết hay nên được khởi động lại.

Readiness thất bại không nhất thiết có nghĩa process chết. Ví dụ, API còn chạy nhưng database tạm thời không truy cập được; hệ thống có thể ngừng gửi request mới đến API trong lúc phục hồi. Liveness probe quá nhạy có thể tạo restart loop khi dependency chậm, làm tình trạng tệ hơn.

## 9. Ví dụ unit systemd cho một API phụ thuộc database

Ví dụ dưới đây minh họa một API cần database và muốn đợi mốc network-online trước khi khởi động. Tên unit và đường dẫn chương trình chỉ là ví dụ; phải thay theo hệ thống triển khai.

```ini
[Unit]
Description=Orders API
Requires=database.service
After=database.service network-online.target
Wants=network-online.target

[Service]
Type=notify
User=orders
Group=orders
ExecStart=/usr/local/bin/orders-api
NotifyAccess=main
TimeoutStartSec=60s
Restart=on-failure
RestartSec=3s
WatchdogSec=30s

[Install]
WantedBy=multi-user.target
```

Giải thích:

- `Requires=database.service` yêu cầu database được kích hoạt cùng API.
- `After=database.service` đặt thứ tự start API sau database.
- `Wants=network-online.target` yêu cầu kéo target này vào như dependency yếu.
- `After=network-online.target` đặt API sau mốc online nếu target được đưa vào transaction.
- `Type=notify` yêu cầu ứng dụng thông báo `READY=1` khi thực sự sẵn sàng.
- `TimeoutStartSec=60s` giới hạn thời gian chờ startup notification.
- `Restart=on-failure` yêu cầu systemd thử khởi động lại khi service thất bại theo định nghĩa của chính sách restart.
- `WatchdogSec=30s` bật watchdog cho service hỗ trợ gửi heartbeat; ứng dụng cần gửi thông báo watchdog định kỳ.

Unit này chỉ là minh họa. Nếu API không hỗ trợ sd_notify, cần dùng `Type=exec` hoặc cơ chế phù hợp và triển khai readiness bằng health check ở lớp điều phối. Không khai báo `Type=notify` nếu chương trình không gửi readiness notification, vì service có thể chờ đến `TimeoutStartSec` rồi thất bại.

## 10. Network target và network-online.target

Hai target này thường bị hiểu nhầm:

- `network.target` chủ yếu là mốc thứ tự cho các dịch vụ liên quan mạng. Nó không có nghĩa địa chỉ IP đã được cấu hình hoặc đường truyền Internet đã hoạt động.
- `network-online.target` là mốc đồng bộ dành cho dịch vụ thực sự cần chờ cấu hình mạng hoàn tất. Để mốc này có ý nghĩa, cần có dịch vụ wait-online phù hợp với network manager đang dùng và được cấu hình/enable đúng.

Ngay cả khi `network-online.target` đã active, nó cũng không bảo đảm DNS bên ngoài, database từ xa hoặc API đối tác có thể truy cập. Nó chỉ thể hiện điều kiện online theo cách network manager định nghĩa. Một dịch vụ phụ thuộc endpoint cụ thể vẫn cần timeout, retry và health/readiness check ở cấp ứng dụng.

Không nên buộc mọi service đều chờ `network-online.target`. Việc chờ có thể làm chậm boot; nhiều dịch vụ có thể khởi động mà không cần mạng và tự kết nối khi cần. Chỉ dùng khi hợp đồng của dịch vụ thực sự yêu cầu mạng đã được cấu hình trước khi start.

## 11. Dependency khi khởi động và dependency trong thời gian chạy

Dependency graph của system manager chủ yếu giải quyết việc kích hoạt, thứ tự và vòng đời unit. Nó không tự bảo đảm dependency luôn khỏe trong suốt thời gian ứng dụng chạy.

Ví dụ, database có thể khởi động thành công rồi gặp lỗi ổ đĩa sau 20 phút. API không thể dựa vào `After=database.service` để bảo đảm mọi truy vấn tương lai đều thành công. Ứng dụng cần xử lý runtime failure:

- Thiết lập connection timeout và query timeout.
- Retry có giới hạn và backoff cho lỗi tạm thời.
- Reconnect pool khi connection bị đóng.
- Circuit breaker hoặc giới hạn concurrency khi dependency quá tải.
- Từ chối hoặc xếp hàng công việc khi không thể xử lý an toàn.
- Cung cấp readiness/health signal để ngừng nhận traffic khi không đủ điều kiện.

Một dependency có thể bị dừng có chủ đích trong lúc cập nhật. `BindsTo=` hoặc `PartOf=` có thể biểu diễn quan hệ vòng đời giữa unit, nhưng không thay thế logic phục hồi của ứng dụng khi kết nối mạng bị mất hoặc endpoint từ xa ngừng phản hồi.

## 12. Failure policy, restart và giới hạn khởi động lại

Nếu dịch vụ thất bại, system manager cần quyết định có restart hay không, chờ bao lâu và khi nào ngừng thử. Một số lựa chọn systemd thường dùng:

| Chỉ thị | Ý nghĩa |
|---|---|
| `Restart=no` | Không tự restart |
| `Restart=on-failure` | Restart khi service thoát với lỗi, bị signal bất thường hoặc điều kiện failure tương ứng |
| `Restart=always` | Restart sau khi service dừng, trừ một số trường hợp stop có chủ đích theo quy tắc systemd |
| `RestartSec=` | Khoảng chờ trước lần restart tiếp theo |
| `StartLimitIntervalSec=` | Cửa sổ thời gian dùng để đếm số lần start |
| `StartLimitBurst=` | Số lần start tối đa trong cửa sổ trước khi bị giới hạn |
| `TimeoutStartSec=` | Thời gian tối đa chờ unit hoàn thành startup |
| `TimeoutStopSec=` | Thời gian tối đa chờ unit dừng trước khi áp dụng hành động kết thúc theo cấu hình |

Restart vô hạn với khoảng chờ quá ngắn có thể tạo crash loop, tăng tải CPU và spam log. Một service có lỗi cấu hình cố định sẽ không tự hồi phục chỉ bằng restart. Cần giới hạn tần suất, ghi lại nguyên nhân và có cách quan sát trạng thái bị start-limit.

Với dependency từ xa, ứng dụng nên dùng retry có backoff và jitter để tránh nhiều client cùng reconnect đồng thời. Restart process không phải cách thay thế cho retry ở cấp request hoặc xử lý trạng thái chưa hoàn tất.

## 13. Socket activation và lazy startup

Không phải mọi dịch vụ đều cần khởi động ngay lúc boot. systemd hỗ trợ socket activation: một `.socket` unit mở socket và lắng nghe; service tương ứng chỉ được kích hoạt khi có kết nối đến.

```ini
# example.socket
[Unit]
Description=Example service socket

[Socket]
ListenStream=127.0.0.1:9000
Accept=no

[Install]
WantedBy=sockets.target
```

```ini
# example.service
[Unit]
Description=Example on-demand service

[Service]
ExecStart=/usr/local/bin/example-server
```

Đây là cấu hình minh họa cho `Accept=no`: service cùng tên được kích hoạt và chương trình nhận listening socket qua file descriptor do systemd truyền vào. Ứng dụng cần hỗ trợ giao thức socket activation, thường dùng `sd_listen_fds()` hoặc đọc các biến môi trường `LISTEN_PID` và `LISTEN_FDS`. Với `Accept=yes`, systemd có thể tạo một service instance cho mỗi kết nối; mô hình service và cách nhận socket sẽ khác.

Ưu điểm:

- Trì hoãn chi phí khởi động đến khi có nhu cầu.
- Có thể giảm số daemon luôn chạy và lượng RAM dùng lúc boot.
- Socket có thể được mở trước, giúp giữ yêu cầu chờ trong lúc service được khởi động theo giới hạn backlog.

Hạn chế:

- Request đầu tiên có thể chịu thêm startup latency.
- Service vẫn cần readiness và timeout đúng cách.
- Không phù hợp với dịch vụ phải thực hiện công việc nền liên tục ngay từ đầu.

Lazy startup chuyển chi phí từ thời điểm boot sang lần truy cập đầu tiên. Cần quyết định theo mục tiêu thời gian boot và latency của request đầu.

## 14. Mount, filesystem và dịch vụ phụ thuộc storage

Một service có thể cần thư mục dữ liệu nằm trên filesystem riêng, volume mã hóa hoặc mount mạng. Nếu service chạy trước khi mount hoàn tất, nó có thể ghi nhầm vào thư mục trống trên root filesystem hoặc thất bại vì đường dẫn chưa tồn tại.

systemd có các unit loại `.mount` và `.automount`. Quan hệ giữa mount và service có thể được tạo tự động theo đường dẫn, hoặc khai báo rõ trong unit bằng `RequiresMountsFor=`:

```ini
[Unit]
Description=Data processing worker
RequiresMountsFor=/srv/worker-data

[Service]
ExecStart=/usr/local/bin/worker
```

`RequiresMountsFor=` thêm các dependency cần thiết để những mount chứa đường dẫn chỉ định được kích hoạt. Nó hữu ích hơn việc tự đoán tên mount unit từ đường dẫn. Nếu dữ liệu nằm trên mạng, mount có thể còn phụ thuộc network và credential; ứng dụng vẫn cần xử lý trường hợp mount bị mất sau khi service đã chạy.

## 15. Quan sát và chẩn đoán quá trình boot bằng systemd

Khi máy boot chậm hoặc unit không active, hãy xác định unit nào nằm trên critical path, unit nào thất bại và dependency nào đã được kéo vào.

### Xem thời gian boot tổng thể

```bash
systemd-analyze time
```

Lệnh này hiển thị thời gian firmware, bootloader, kernel và userspace nếu nền tảng cung cấp các mốc tương ứng. Không phải firmware/bootloader nào cũng báo đầy đủ số liệu.

### Xem các unit tốn thời gian khởi động

```bash
systemd-analyze blame
```

`blame` sắp xếp unit theo thời gian startup mà systemd ghi nhận. Đây là manh mối, không phải bảng xếp hạng trực tiếp các nguyên nhân làm chậm boot tổng thể: nhiều unit chạy song song, nên một unit có thời gian riêng dài chưa chắc nằm trên critical path.

### Xem critical chain

```bash
systemd-analyze critical-chain
systemd-analyze critical-chain orders-api.service
```

Critical chain cho thấy chuỗi dependency và khoảng thời gian liên quan đến mốc đạt target/unit. Đây là điểm khởi đầu tốt để tìm nhánh quyết định thời điểm dịch vụ sẵn sàng.

### Xuất sơ đồ boot

```bash
systemd-analyze plot > boot.svg
```

File SVG giúp nhìn các unit chạy song song, chồng lấp và phụ thuộc theo thời gian. Cần mở file bằng trình xem ảnh/trình duyệt trên máy để quan sát.

### Xem dependency của unit

```bash
systemctl list-dependencies orders-api.service
systemctl list-dependencies --all multi-user.target
systemctl show orders-api.service -p Wants -p Requires -p BindsTo -p PartOf -p After -p Before
```

`list-dependencies` hiển thị cây dependency theo hướng truy vấn; `show` cho biết các thuộc tính unit đã được systemd nạp và tổng hợp. Có thể dùng `systemctl cat` để xem file unit cùng các override:

```bash
systemctl cat orders-api.service
```

### Kiểm tra trạng thái và log

```bash
systemctl status orders-api.service
journalctl -b -u orders-api.service
journalctl -b -p warning
```

`-b` giới hạn log trong lần boot hiện tại; `-u` lọc theo unit; `-p warning` lọc từ mức warning trở lên. Hãy xem log của dependency trước thời điểm API thất bại để xác định lỗi gốc.

### Kiểm tra unit file trước khi áp dụng

```bash
systemd-analyze verify /etc/systemd/system/orders-api.service
systemctl daemon-reload
systemctl enable --now orders-api.service
```

`verify` kiểm tra một số lỗi cú pháp và dependency của unit file. Sau khi sửa unit, `daemon-reload` yêu cầu systemd nạp lại cấu hình. `enable --now` vừa bật tự khởi động theo install target vừa start service ngay; chỉ chạy lệnh thay đổi này khi đã hiểu ảnh hưởng của unit trên máy.

## 16. Quy trình thiết kế dependency và readiness

Khi đưa một dịch vụ mới vào hệ thống, hãy thực hiện theo trình tự:

1. **Liệt kê tài nguyên cần có:** filesystem, secret, network, database, broker, device hoặc service khác.
2. **Phân loại phụ thuộc:** bắt buộc khi start, tùy chọn, chỉ cần ở runtime hay chỉ cần cho một loại request.
3. **Xác định thứ tự:** dịch vụ nào cần start trước; dịch vụ nào có thể chạy song song.
4. **Xác định readiness:** điều kiện quan sát được nào chứng minh service có thể nhận công việc.
5. **Chọn cơ chế thông báo:** `Type=notify`, socket activation, health endpoint hoặc giao thức readiness phù hợp.
6. **Thiết kế failure policy:** timeout, retry, restart, start limit và hành vi khi dependency không có.
7. **Xử lý runtime outage:** reconnect, backoff, circuit breaker, queue hoặc degraded mode.
8. **Đo critical path:** xem unit nào thực sự quyết định thời gian boot và loại bỏ dependency thừa.
9. **Kiểm tra dừng và restart:** bảo đảm dịch vụ phụ thuộc được dừng theo thứ tự phù hợp và không mất dữ liệu đang xử lý.
10. **Kiểm thử lỗi:** dependency khởi động chậm, không khởi động, mất kết nối sau startup và phục hồi sau restart.

## 17. Checklist đọc một unit service

- [ ] Unit có `Description=` rõ ràng và đúng vai trò không?
- [ ] Các dependency trong `Wants=` hoặc `Requires=` có thực sự cần kích hoạt cùng không?
- [ ] Có `After=`/`Before=` để xác định thứ tự cần thiết không?
- [ ] Có dependency nào chỉ cần ở runtime nhưng bị biến thành hard startup dependency không?
- [ ] `Type=` có phản ánh đúng cách chương trình báo đã khởi tạo xong không?
- [ ] Ứng dụng có thông báo readiness sau khi mở tài nguyên và hoàn thành bước bắt buộc không?
- [ ] `TimeoutStartSec=` có đủ cho cold start nhưng vẫn giới hạn lỗi treo không?
- [ ] Restart policy có backoff/giới hạn để tránh crash loop không?
- [ ] `network.target` hay `network-online.target` được dùng đúng mục đích không?
- [ ] Các mount và secret cần thiết đã sẵn sàng trước khi process đọc chưa?
- [ ] Dịch vụ có thể chạy song song với các unit không liên quan không?
- [ ] Có log, metric và lệnh chẩn đoán cho startup failure không?
- [ ] Hành vi khi dependency mất sau startup đã được thiết kế chưa?

## 18. Kết nối với tiến trình, mạng và độ tin cậy

Khởi động hệ thống là một quá trình điều phối nhiều tiến trình và tài nguyên. Init system tạo task, kích hoạt unit, sắp thứ tự và theo dõi trạng thái. Dependency graph xác định những gì cần khởi động cùng nhau; ordering relation xác định thứ tự; scheduler và I/O subsystem quyết định thời gian thực tế; readiness protocol xác nhận ứng dụng đã hoàn thành khởi tạo.

Khởi động song song giúp tận dụng CPU và I/O, nhưng thời gian boot cuối cùng vẫn bị quyết định bởi critical path và tranh chấp tài nguyên. Dependency quá chặt làm mất cơ hội song song; dependency quá lỏng khiến ứng dụng chạy trước khi tài nguyên sẵn sàng. Một service được system manager đánh dấu active cũng chưa chắc đã phục vụ request đúng cách. Vì vậy, hãy thiết kế riêng **điều kiện kích hoạt, thứ tự, readiness và phục hồi runtime**. Bốn lớp quyết định này giúp hệ thống boot nhanh mà vẫn giữ dịch vụ đúng trạng thái khi dependency chậm hoặc gặp lỗi.
