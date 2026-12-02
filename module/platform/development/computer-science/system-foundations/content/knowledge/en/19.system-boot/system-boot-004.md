# Tiến trình đầu tiên và trình quản lý dịch vụ

Sau khi firmware và bootloader hoàn tất công việc ban đầu, kernel được nạp vào bộ nhớ và bắt đầu khởi tạo CPU, bộ nhớ, driver cùng các cấu trúc của hệ điều hành. Nhưng một kernel đã khởi tạo chưa đủ để người dùng đăng nhập hoặc ứng dụng hoạt động. Hệ thống còn cần một tiến trình đầu tiên để tiếp tục khởi động không gian người dùng, gắn các hệ thống tệp cần thiết và khởi chạy những dịch vụ nền.

Trên Linux, tiến trình đầu tiên trong không gian người dùng thường có PID 1 và thường là một **init system** như systemd. Tiến trình này có vai trò đặc biệt: tiếp nhận các tiến trình mồ côi cần được nhận nuôi, thu hồi trạng thái tiến trình con đã kết thúc và phối hợp vòng đời các dịch vụ. Một **service manager** hiện đại còn quản lý phụ thuộc, thứ tự khởi động, giám sát tiến trình, khởi động lại khi lỗi, socket, timer và quá trình shutdown.

## 1. Từ kernel tới tiến trình đầu tiên

Chuỗi khởi động Linux có thể khái quát như sau:

1. Firmware BIOS/UEFI khởi tạo phần cứng cơ bản và chọn thiết bị khởi động.
2. Bootloader nạp kernel cùng các tham số khởi động; thường nạp thêm initramfs/initrd nếu hệ thống cần.
3. Kernel giải nén (nếu cần), khởi tạo bộ nhớ, scheduler, driver và các subsystem quan trọng.
4. Kernel gắn initramfs làm root filesystem tạm thời nếu được cung cấp, rồi chạy chương trình `/init` trong initramfs; hoặc trực tiếp tìm và chạy chương trình init trên root filesystem thật.
5. Tiến trình init thiết lập môi trường không gian người dùng, tìm root filesystem thật, chuyển sang root đó nếu cần và khởi chạy init system chính.
6. Init system khởi động các dịch vụ cần thiết để đưa máy tới trạng thái vận hành mong muốn.

```mermaid
flowchart TD
    A[BIOS / UEFI] --> B[Bootloader]
    B --> C[Kernel + tham số boot]
    C --> D[Khởi tạo kernel và driver]
    D --> E{Có initramfs?}
    E -->|Có| F[Chạy /init trong initramfs]
    F --> G[Phát hiện và mount root filesystem thật]
    G --> H[switch_root / pivot_root và chạy init chính]
    E -->|Không| H
    H --> I[Init system, thường là PID 1]
    I --> J[Mount, device, network và dịch vụ]
    J --> K[Login, desktop hoặc workload máy chủ]
```

Đây là mô hình phổ biến, không phải mọi bản phân phối hoặc thiết bị đều có initramfs. Một số hệ thống nhúng dùng root filesystem đã có sẵn và kernel có thể chạy init trực tiếp. Chi tiết chuyển root cũng phụ thuộc cách đóng gói initramfs và công cụ userspace.

### Initramfs và init chính

**initramfs** là một filesystem ban đầu được đưa vào RAM để cung cấp những công cụ cần thiết trước khi root filesystem thật sẵn sàng. Nó có thể chứa driver, module, công cụ mở khóa ổ đĩa mã hóa, logic RAID/LVM hoặc chương trình tìm root filesystem trên mạng.

Nếu kernel chạy `/init` trong initramfs, chương trình đó trở thành tiến trình đầu tiên trong môi trường userspace ban đầu. Sau khi tìm và mount root filesystem thật, initramfs có thể dùng `switch_root` hoặc `pivot_root` theo cách triển khai để chuyển sang root mới và chạy init system chính. PID 1 tiếp tục tồn tại qua quá trình chuyển này nếu chương trình chuyển tiếp bằng `exec`; không nhất thiết tạo một tiến trình PID 1 hoàn toàn mới.

Nếu không dùng initramfs, kernel tìm chương trình init theo tham số `init=` hoặc các đường dẫn mặc định tùy kernel và cấu hình. Nếu không tìm thấy chương trình init hợp lệ, quá trình boot thường dừng với lỗi không thể khởi chạy init.

## 2. PID 1 là gì?

Trong Linux, **PID (process identifier)** là số định danh tiến trình trong một PID namespace. Tiến trình đầu tiên của hệ thống ban đầu có PID 1. Khi tạo một PID namespace mới, tiến trình đầu tiên bên trong namespace đó cũng nhìn thấy PID 1 trong namespace của nó.

Trên máy Linux thông thường, PID 1 là init system, ví dụ systemd, SysV init hoặc một init tối giản. PID 1 không phải một tiến trình ứng dụng bình thường vì kernel và quy tắc quản lý tiến trình dành cho nó một số hành vi đặc biệt.

Các trách nhiệm thường gặp:

- Khởi chạy và quản lý các tiến trình/dịch vụ nền.
- Nhận nuôi tiến trình mồ côi theo quy tắc reparenting.
- Thu hồi trạng thái của tiến trình con đã kết thúc bằng cách gọi `wait()` hoặc API tương đương.
- Điều phối shutdown và yêu cầu các dịch vụ dừng theo thứ tự phù hợp.
- Duy trì trạng thái hệ thống và cung cấp công cụ quản trị dịch vụ.

Không phải PID 1 nào cũng cung cấp toàn bộ chức năng của một service manager lớn. Trong container hoặc hệ thống nhúng, PID 1 có thể chỉ là một chương trình nhỏ với nhiệm vụ khởi chạy một ứng dụng và thu hồi tiến trình con.

## 3. Vì sao PID 1 phải thu hồi tiến trình con?

Khi một tiến trình kết thúc, kernel giải phóng phần lớn tài nguyên của nó nhưng vẫn giữ một bản ghi trạng thái tối thiểu để tiến trình cha có thể biết tiến trình con đã kết thúc như thế nào. Bản ghi này được giữ cho tới khi cha gọi `wait()`, `waitpid()` hoặc một API tương đương. Trong thời gian đó, tiến trình được gọi là **zombie**.

Zombie không còn chạy và không tiếp tục tiêu thụ CPU như một tiến trình hoạt động, nhưng vẫn chiếm một mục trong bảng tiến trình. Nếu cha không thu hồi con đã kết thúc, các zombie có thể tích tụ và làm cạn số PID hoặc giới hạn tiến trình.

Ví dụ C đơn giản:

```c
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void)
{
    pid_t pid = fork();

    if (pid == 0) {
        _exit(0);              /* tiến trình con kết thúc */
    }

    if (pid > 0) {
        waitpid(pid, NULL, 0); /* cha thu hồi trạng thái con */
    }

    return 0;
}
```

Nếu tiến trình cha kết thúc trước con, tiến trình con trở thành **orphan process** (tiến trình mồ côi). Trên Linux, tiến trình mồ côi được chuyển cho một tiến trình phù hợp để nhận nuôi: thông thường là init của PID namespace đang quản lý nó, hoặc một tiến trình đã đăng ký làm child subreaper gần nhất.

Khi tiến trình mồ côi sau đó kết thúc, tiến trình nhận nuôi phải thu hồi trạng thái của nó. Đây là lý do init system cần thực hiện vòng lặp `wait()`/`waitpid()` hoặc cơ chế tương đương để xử lý các tiến trình con đã kết thúc.

### Phân biệt zombie và orphan

| Trạng thái | Ý nghĩa | Cần xử lý gì? |
| --- | --- | --- |
| Orphan | Tiến trình còn chạy nhưng tiến trình cha ban đầu đã kết thúc | Kernel chuyển nó cho init hoặc subreaper phù hợp. |
| Zombie | Tiến trình đã kết thúc nhưng trạng thái chưa được cha thu hồi | Tiến trình cha cần gọi `wait()` để thu hồi. |

Orphan không đồng nghĩa với zombie. Một tiến trình mồ côi có thể chạy bình thường; nó chỉ trở thành zombie sau khi kết thúc và trước khi tiến trình nhận nuôi thu hồi trạng thái.

## 4. PID 1 có hành vi tín hiệu đặc biệt

Trong Linux, tiến trình init của một PID namespace có vai trò đặc biệt đối với việc quản lý namespace. Một số tín hiệu mà hành động mặc định là kết thúc tiến trình sẽ không thể kết thúc PID 1 theo cách thông thường; PID 1 vẫn có thể xử lý tín hiệu nếu cài đặt handler phù hợp và có quyền gửi tín hiệu. Quy tắc này giúp tránh việc vô tình làm namespace mất tiến trình quản lý duy nhất.

Điều đó có nghĩa lệnh `kill -9 1` không phải cách shutdown thông thường đáng tin cậy cho hệ thống. Với init system thật, cần dùng giao diện quản trị của nó để yêu cầu dừng hoặc reboot. Trong container, PID 1 nên được thiết kế để xử lý tín hiệu dừng, chuyển yêu cầu tới tiến trình ứng dụng và thu hồi các tiến trình con.

Một chương trình đơn giản chạy làm PID 1 trong container có thể không xử lý tín hiệu và zombie đúng như mong đợi. Vì vậy, image container thường dùng init nhỏ như `tini` hoặc chạy ứng dụng có khả năng xử lý PID 1 đúng cách; lựa chọn phụ thuộc workload và runtime.

## 5. Init system và service manager

**Init system** là thành phần userspace khởi động sau kernel và duy trì các tiến trình hệ thống. **Service manager** là phần quản lý vòng đời các dịch vụ: khởi chạy, theo dõi, dừng, khởi động lại và quản lý phụ thuộc.

Hai thuật ngữ thường được dùng gần như đồng nghĩa trong Linux hiện đại vì systemd vừa là PID 1 vừa là service manager. Tuy nhiên, một số thiết kế tách init tối giản khỏi supervisor hoặc service manager khác.

Các ví dụ phổ biến:

| Hệ thống | Cách tổ chức điển hình |
| --- | --- |
| systemd | Init system và service manager tích hợp, quản lý unit, dependency graph, socket, timer, mount và nhiều tài nguyên khác. |
| SysV init | Khởi động các script dịch vụ theo runlevel và thứ tự được cấu hình. |
| OpenRC | Quản lý dịch vụ và dependency, thường dùng với các init system khác nhau tùy bản phân phối. |
| BusyBox init | Init nhỏ gọn, thường dùng trong hệ thống nhúng; cấu hình đơn giản qua `/etc/inittab`. |

Không phải Linux distribution nào cũng dùng systemd. Khi quản trị máy, trước tiên cần xác định init system đang chạy rồi mới dùng đúng công cụ như `systemctl`, `service`, `rc-service` hoặc công cụ của nền tảng.

Các hệ điều hành khác có mô hình riêng. macOS dùng `launchd` để quản lý daemon và agent; Windows dùng Service Control Manager (SCM) để quản lý Windows services. Các khái niệm phụ thuộc, giám sát và vòng đời dịch vụ vẫn tương tự ở mức ý tưởng, nhưng API và cấu hình không giống Linux.

## 6. Service manager quản lý dịch vụ như thế nào?

Một dịch vụ (service) thường là tiến trình nền cung cấp chức năng cho hệ thống hoặc ứng dụng khác, ví dụ máy chủ SSH, đồng bộ thời gian, logging, mạng hoặc cơ sở dữ liệu.

Service manager thường thực hiện các công việc:

1. Đọc cấu hình dịch vụ và xác định lệnh khởi chạy.
2. Chuẩn bị môi trường như biến môi trường, thư mục làm việc, quyền người dùng và giới hạn tài nguyên.
3. Khởi chạy tiến trình và theo dõi PID hoặc cgroup chứa dịch vụ.
4. Xác định dịch vụ đã khởi động thành công theo tiêu chí phù hợp.
5. Thu thập trạng thái thoát, log và thông tin lỗi.
6. Khởi động lại khi chính sách cho phép hoặc dừng các dịch vụ phụ thuộc.
7. Gửi tín hiệu dừng và chờ dịch vụ kết thúc khi shutdown.

Quản lý theo nhóm tiến trình giúp service manager kiểm soát cả tiến trình con do dịch vụ tạo ra, thay vì chỉ theo dõi một PID ban đầu. systemd dùng cgroup để nhóm và quản lý tài nguyên của các tiến trình thuộc một unit.

## 7. Dependency graph và thứ tự khởi động

Các dịch vụ thường phụ thuộc vào tài nguyên hoặc dịch vụ khác. Ví dụ, một ứng dụng có thể cần filesystem đã mount, network đã cấu hình và cơ sở dữ liệu đã sẵn sàng.

Service manager biểu diễn các quan hệ đó thành một **dependency graph**. Các node là dịch vụ hoặc mục tiêu hệ thống; cạnh thể hiện quan hệ phụ thuộc hoặc thứ tự.

```mermaid
flowchart TD
    A[Local filesystems] --> B[Network configuration]
    B --> C[Database service]
    C --> D[Application service]
    D --> E[API endpoint]
    F[Logging service] --> C
    F --> D
```

Nếu các dependency độc lập, service manager có thể khởi động song song để rút ngắn thời gian boot. Nếu có chu trình phụ thuộc hoặc cấu hình thứ tự mâu thuẫn, dịch vụ có thể không được khởi động như mong đợi.

### Phụ thuộc và thứ tự là hai việc khác nhau trong systemd

Trong systemd, một số directive quan trọng:

- `Wants=`: kéo unit được liệt kê vào cùng transaction theo quan hệ phụ thuộc yếu; nếu unit được kéo vào thất bại, unit hiện tại không nhất thiết thất bại theo.
- `Requires=`: tạo quan hệ phụ thuộc mạnh hơn; nếu unit được yêu cầu không thể kích hoạt, unit hiện tại thường không thể kích hoạt thành công theo transaction đó.
- `After=`: quy định thứ tự khởi động sau unit được nêu nếu cả hai cùng được đưa vào transaction; bản thân nó không kéo unit kia vào.
- `Before=`: quy định thứ tự trước unit được nêu; cũng không tự tạo dependency.

Ví dụ, `After=network.target` không có nghĩa systemd tự khởi động dịch vụ mạng. Nó chỉ sắp xếp thứ tự nếu `network.target` đã được đưa vào transaction. Đối với ứng dụng cần mạng thực sự hoạt động, cần hiểu target phù hợp của bản phân phối và cơ chế network manager đang dùng; `network-online.target` có ngữ nghĩa khác với việc chỉ có `network.target`.

Không nên dùng `After=` như một phép kiểm tra ứng dụng đã sẵn sàng. Một database service có thể đã được khởi chạy nhưng chưa hoàn tất khôi phục dữ liệu hoặc chưa nhận kết nối. Ứng dụng cần cơ chế readiness, retry có giới hạn hoặc health check phù hợp.

## 8. systemd unit và các loại unit

systemd mô tả tài nguyên được quản lý bằng các **unit**. Unit được cấu hình trong file có phần mở rộng tương ứng:

| Loại unit | Mục đích |
| --- | --- |
| `.service` | Quản lý một dịch vụ hoặc tiến trình. |
| `.target` | Gom nhóm unit và biểu diễn một trạng thái/mốc hệ thống. |
| `.socket` | Mở socket và có thể kích hoạt service khi có kết nối hoặc dữ liệu đến. |
| `.timer` | Kích hoạt unit theo lịch hoặc sau một khoảng thời gian. |
| `.mount` | Quản lý điểm mount của filesystem. |
| `.automount` | Kích hoạt mount khi đường dẫn được truy cập. |
| `.path` | Theo dõi thay đổi tại một đường dẫn để kích hoạt unit. |
| `.device` | Đại diện cho thiết bị được systemd nhận diện. |
| `.slice` | Tổ chức nhóm unit theo phân cấp cgroup và giới hạn tài nguyên. |

Unit có thể phụ thuộc lẫn nhau. Một target như `multi-user.target` thường kéo các dịch vụ máy chủ cần thiết vào transaction boot. Target không nhất thiết tương ứng với một tiến trình riêng; nó là một nhóm/mốc điều phối.

## 9. Ví dụ cấu hình một systemd service

Giả sử có ứng dụng web nằm tại `/opt/example/bin/server`. Một unit service đơn giản có thể là:

```ini
[Unit]
Description=Example web service
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=example
Group=example
WorkingDirectory=/opt/example
ExecStart=/opt/example/bin/server --config /etc/example/server.yaml
Restart=on-failure
RestartSec=3s
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
```

Ý nghĩa các phần:

- `[Unit]` mô tả dịch vụ và quan hệ với unit khác.
- `Description=` cung cấp tên dễ đọc.
- `Wants=` kéo `network-online.target` vào transaction dưới dạng phụ thuộc yếu.
- `After=` yêu cầu dịch vụ được sắp thứ tự sau target đó nếu cả hai cùng khởi động.
- `[Service]` định nghĩa cách chạy tiến trình.
- `Type=simple` phù hợp với chương trình chạy foreground; systemd theo dõi tiến trình chính.
- `User=` và `Group=` chạy dịch vụ bằng tài khoản riêng thay vì quyền root.
- `ExecStart=` là lệnh khởi chạy.
- `Restart=on-failure` yêu cầu systemd thử khởi động lại khi dịch vụ kết thúc bất thường theo quy tắc của loại service.
- `RestartSec=` đặt thời gian chờ trước khi thử lại.
- `NoNewPrivileges=true` ngăn tiến trình nhận thêm đặc quyền qua một số cơ chế thực thi.
- `[Install]` xác định liên kết được tạo khi enable unit.
- `WantedBy=multi-user.target` cho biết target nào kéo dịch vụ vào khi enable theo cơ chế install.

Ví dụ giả định ứng dụng hỗ trợ chạy foreground và có thể được khởi động bằng lệnh trên. Cấu hình thực tế cần điều chỉnh đường dẫn, tài khoản, quyền tệp, readiness, giới hạn tài nguyên và chính sách bảo mật.

### Start, enable và restart khác nhau

```bash
sudo systemctl daemon-reload
sudo systemctl start example.service
sudo systemctl enable example.service
sudo systemctl enable --now example.service
sudo systemctl restart example.service
sudo systemctl stop example.service
```

- `daemon-reload` yêu cầu systemd đọc lại unit file sau khi cấu hình thay đổi.
- `start` khởi động dịch vụ ngay lúc đó.
- `enable` cấu hình liên kết để dịch vụ được kéo vào ở lần boot phù hợp; bản thân lệnh này không nhất thiết khởi động dịch vụ ngay.
- `enable --now` vừa enable vừa start.
- `restart` dừng rồi khởi động lại dịch vụ.
- `stop` yêu cầu dịch vụ dừng.

`disable` gỡ liên kết enable nhưng không nhất thiết dừng dịch vụ đang chạy. Muốn dừng ngay, dùng `stop` hoặc lệnh kết hợp phù hợp.

## 10. Các kiểu service trong systemd

Directive `Type=` cho systemd biết cách xác định trạng thái khởi động của dịch vụ. Một số kiểu thường gặp:

- **`simple`:** systemd xem dịch vụ bắt đầu khi tiến trình được tạo; tiến trình chạy foreground và được theo dõi.
- **`exec`:** tương tự simple nhưng xác nhận việc thực thi binary thành công trước khi xem lệnh start hoàn tất; hỗ trợ phụ thuộc phiên bản systemd.
- **`forking`:** dành cho daemon tự fork và đưa tiến trình cha ban đầu thoát; thường cần `PIDFile=` để nhận diện tiến trình chính một cách rõ ràng.
- **`oneshot`:** chạy một lệnh ngắn để thực hiện tác vụ rồi kết thúc; có thể dùng `RemainAfterExit=yes` để unit được xem là active sau khi lệnh hoàn tất.
- **`notify`:** ứng dụng gửi thông báo readiness qua giao thức notify, thường bằng `sd_notify()`, để báo khi đã sẵn sàng phục vụ.
- **`idle`:** trì hoãn việc thực thi lệnh tới khi các job khác hoàn tất; ít dùng cho service thông thường.

Với ứng dụng mới, nên ưu tiên chạy foreground và để service manager quản lý vòng đời. Tự fork thành daemon có thể làm việc theo dõi PID và trạng thái phức tạp hơn nếu không có cấu hình đúng.

## 11. Giám sát tiến trình và chính sách khởi động lại

Service manager có thể phát hiện tiến trình chính kết thúc, ghi nhận exit status và áp dụng chính sách restart. Với systemd, một số lựa chọn của `Restart=` gồm:

- `no`: không tự khởi động lại.
- `on-success`: khởi động lại khi tiến trình kết thúc thành công.
- `on-failure`: khởi động lại khi thoát lỗi, bị tín hiệu bất thường hoặc timeout theo định nghĩa của systemd.
- `always`: luôn khởi động lại khi tiến trình kết thúc, ngoại trừ một số trường hợp dừng có chủ đích theo quy tắc systemd.

Restart tự động hữu ích khi lỗi tạm thời, nhưng có thể tạo vòng lặp khởi động liên tục nếu cấu hình sai hoặc lỗi không thể phục hồi. systemd có cơ chế giới hạn tốc độ restart như `StartLimitIntervalSec=` và `StartLimitBurst=` để tránh một dịch vụ lỗi chiếm tài nguyên bằng cách khởi động lại quá dày.

Khởi động lại tiến trình không thay thế việc sửa nguyên nhân gốc. Dịch vụ cần log đủ rõ, xử lý shutdown đúng cách và có khả năng khởi tạo lại trạng thái an toàn. Nếu dịch vụ thực hiện giao dịch hoặc cập nhật dữ liệu, phải thiết kế để xử lý trường hợp bị dừng giữa chừng.

## 12. Socket activation và timer activation

Service manager có thể kích hoạt dịch vụ khi có nhu cầu thay vì chạy liên tục từ lúc boot.

### Socket activation

Với systemd, một `.socket` unit có thể mở socket và giữ nó sẵn sàng. Khi có kết nối hoặc dữ liệu đến, systemd kích hoạt `.service` tương ứng và chuyển socket đã mở cho dịch vụ. Cách này giúp:

- Trì hoãn khởi chạy dịch vụ tới khi có yêu cầu.
- Giữ cổng/socket ổn định trong lúc dịch vụ được restart.
- Tách việc sở hữu socket khỏi tiến trình phục vụ.

Socket activation cần ứng dụng hỗ trợ nhận file descriptor được truyền vào hoặc dùng thư viện tương thích. Không phải ứng dụng nào cũng tự động hoạt động với socket activation.

### Timer activation

`.timer` unit có thể kích hoạt một service theo thời điểm lịch, tương tự cron nhưng tích hợp với dependency và trạng thái của systemd. Timer có thể dùng thời điểm monotonic (tính từ một sự kiện hệ thống) hoặc realtime (theo đồng hồ lịch), tùy nhu cầu.

Timer phù hợp với tác vụ định kỳ như dọn dẹp tệp tạm, đồng bộ dữ liệu hoặc tạo báo cáo. Nếu máy tắt tại thời điểm lịch, tùy chọn như `Persistent=true` có thể giúp chạy bù một lần khi timer được kích hoạt lại, tùy loại timer và cấu hình.

## 13. Target và các trạng thái boot

Trong systemd, **target** là unit nhóm những unit khác thành một trạng thái vận hành. Một số target phổ biến trên Linux:

- `basic.target`: mốc hệ thống cơ bản sau khi các thành phần nền tảng cần thiết đã sẵn sàng.
- `multi-user.target`: môi trường nhiều người dùng với dịch vụ hệ thống, thường không tự mở giao diện đồ họa.
- `graphical.target`: môi trường có giao diện đồ họa, thường kéo `multi-user.target` vào trước.
- `rescue.target`: môi trường cứu hộ với tập dịch vụ hạn chế.
- `emergency.target`: môi trường tối thiểu để xử lý sự cố nghiêm trọng.

Target mặc định có thể được kiểm tra và thay đổi bằng các lệnh như:

```bash
systemctl get-default
sudo systemctl set-default multi-user.target
systemctl list-dependencies multi-user.target
```

Tên target và cách chúng được cấu hình có thể khác giữa bản phân phối. Không nên giả định mọi máy Linux đều dùng cùng target hoặc cùng tập dịch vụ.

## 14. Shutdown: dừng dịch vụ theo thứ tự

Khởi động là đưa tài nguyên và dịch vụ vào trạng thái sẵn sàng; shutdown là quá trình đi ngược lại một cách có kiểm soát.

Khi nhận yêu cầu shutdown hoặc reboot, init system/service manager thường:

1. Ngăn hoặc hạn chế khởi chạy thêm công việc mới.
2. Dừng các dịch vụ theo thứ tự phù hợp với quan hệ phụ thuộc.
3. Gửi tín hiệu yêu cầu tiến trình kết thúc, thường bắt đầu bằng `SIGTERM`.
4. Chờ trong khoảng thời gian cấu hình để dịch vụ đóng kết nối, ghi dữ liệu và giải phóng tài nguyên.
5. Nếu tiến trình không dừng, có thể gửi `SIGKILL` theo chính sách timeout.
6. Unmount filesystem, đồng bộ dữ liệu và thực hiện hành động poweroff/reboot.

Ứng dụng nên xử lý tín hiệu kết thúc, ngừng nhận yêu cầu mới, hoàn tất hoặc hủy công việc đang chạy theo chính sách, flush dữ liệu và thoát trong thời gian cho phép. Nếu bỏ qua tín hiệu hoặc shutdown quá chậm, service manager có thể buộc kết thúc tiến trình.

## 15. Chẩn đoán dịch vụ không khởi động

Khi một dịch vụ không hoạt động, nên kiểm tra trạng thái và log thay vì khởi động lại liên tục.

```bash
systemctl status example.service
journalctl -u example.service -b
journalctl -u example.service -b -p warning
systemctl cat example.service
systemctl list-dependencies example.service
```

Các câu hỏi cần kiểm tra:

- Unit file có cú pháp hợp lệ và systemd đã `daemon-reload` sau khi sửa chưa?
- Binary trong `ExecStart=` có tồn tại và có quyền thực thi không?
- `User=`, `Group=`, quyền thư mục và quyền đọc cấu hình có đúng không?
- Dịch vụ có thể bind cổng, mở tệp hoặc truy cập thiết bị cần thiết không?
- Có dependency bắt buộc nào thất bại hoặc thứ tự khởi động chưa phù hợp không?
- Tiến trình có thoát ngay sau khi chạy, fork sai cách hoặc báo lỗi cấu hình không?
- Restart limit có bị chạm do dịch vụ liên tục thất bại không?

Trên hệ thống không dùng systemd, dùng công cụ tương ứng của init system, chẳng hạn `service`, `rc-service` hoặc log theo cấu hình của bản phân phối.

## 16. PID 1 trong container

Container thường có PID namespace riêng. Tiến trình đầu tiên bên trong namespace có PID 1 và chịu trách nhiệm quản lý tiến trình trong namespace đó. Nếu container chỉ chạy một ứng dụng, ứng dụng đó có thể trở thành PID 1.

Điều này tạo ra hai yêu cầu quan trọng:

- Ứng dụng PID 1 cần xử lý tín hiệu dừng từ container runtime để thoát đúng cách.
- Nếu ứng dụng tạo tiến trình con hoặc có tiến trình mồ côi, PID 1 cần thu hồi trạng thái zombie hoặc dùng init nhỏ làm tiến trình nhận nuôi.

Ví dụ, một container chạy shell script làm PID 1 rồi khởi chạy server ở background có thể không chuyển tiếp tín hiệu đúng cách hoặc không thu hồi tiến trình con. Dùng `exec` trong script để thay shell bằng tiến trình server, hoặc dùng một init nhỏ chuyên dụng nếu cần quản lý nhiều tiến trình.

Ví dụ Dockerfile:

```dockerfile
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["/app/server"]
```

`tini` làm PID 1 trong container, chuyển tiếp tín hiệu và thu hồi tiến trình con mồ côi theo thiết kế của nó. Nếu image hoặc runtime đã cung cấp init phù hợp, không cần thêm một lớp init khác.

## 17. Ví dụ tổng hợp: một máy chủ khởi động dịch vụ API

Giả sử một máy chủ Linux cần cung cấp API phụ thuộc vào filesystem dữ liệu, mạng và database:

1. Firmware và bootloader khởi chạy kernel.
2. Kernel khởi tạo thiết bị và chạy initramfs để tìm root filesystem.
3. Initramfs mount root thật và chuyển sang init system chính.
4. systemd (PID 1) khởi tạo target nền tảng và các unit cần thiết.
5. Các filesystem được mount; thiết bị và network manager được khởi động.
6. Database service được khởi chạy và báo trạng thái sẵn sàng theo cơ chế của nó.
7. API service được kích hoạt theo dependency; tiến trình chạy dưới tài khoản riêng và được systemd theo dõi.
8. Nếu API kết thúc bất thường, chính sách restart có thể khởi chạy lại; log được lưu để chẩn đoán.
9. Khi shutdown, API dừng trước database nếu API còn phụ thuộc database; sau đó các dịch vụ và filesystem được dừng theo thứ tự phù hợp.

Điều quan trọng là dependency graph mô tả cả việc kéo unit vào transaction lẫn thứ tự khởi động. Để biết database thật sự nhận truy vấn được hay chưa, API vẫn nên dùng health check hoặc retry có giới hạn thay vì chỉ dựa vào thứ tự unit.

## Ghi nhớ

- Sau kernel, init system là thành phần userspace tiếp tục khởi động dịch vụ; trên Linux thông thường nó là PID 1.
- Initramfs có thể chạy `/init` tạm thời để tìm root filesystem thật rồi chuyển sang init chính.
- PID 1 nhận nuôi tiến trình mồ côi và thu hồi trạng thái tiến trình con đã kết thúc; orphan và zombie là hai trạng thái khác nhau.
- Service manager quản lý vòng đời dịch vụ, phụ thuộc, thứ tự khởi động, restart, log và shutdown.
- Trong systemd, `Wants=`/`Requires=` mô tả dependency; `After=`/`Before=` chỉ mô tả thứ tự và không tự kéo unit khác vào.
- Unit systemd gồm service, target, socket, timer, mount, path, device và các loại khác.
- `start` khởi chạy ngay, `enable` cấu hình tự khởi động ở lần boot phù hợp; `enable --now` làm cả hai.
- Hardening, tài khoản dịch vụ riêng, restart limit và readiness giúp dịch vụ an toàn, dễ giám sát hơn.
- PID 1 trong container cũng cần chuyển tiếp tín hiệu và thu hồi tiến trình con; không nên giả định ứng dụng nào cũng xử lý đúng vai trò này.
