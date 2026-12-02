# Khởi động lại, tắt máy có trật tự và bảo toàn dữ liệu

Khởi động lại hoặc tắt máy là một quy trình phối hợp giữa ứng dụng, dịch vụ hệ thống, kernel, hệ thống tệp, thiết bị lưu trữ và firmware. Một thao tác shutdown đúng cách cho các thành phần thời gian hoàn tất công việc đang dở, ghi dữ liệu cần thiết xuống thiết bị, đóng tài nguyên và đưa hệ thống về trạng thái có thể khởi động lại an toàn. Nếu nguồn điện bị ngắt đột ngột hoặc máy bị reset cưỡng bức, dữ liệu còn trong bộ nhớ đệm có thể mất và cấu trúc đang cập nhật có thể cần phục hồi.

Bài học thuộc chương **Khởi động hệ thống** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Chủ đề kết nối quản lý tiến trình, tín hiệu, system call, bộ nhớ đệm, hệ thống tệp, cơ sở dữ liệu và thiết bị lưu trữ để giải thích vì sao “đóng ứng dụng”, “ghi file”, “tắt máy” và “dữ liệu đã bền vững” là những trạng thái khác nhau. Hiểu quy trình này giúp vận hành máy chủ, máy trạm và dịch vụ container an toàn hơn.

Sau bài này, bạn có thể:

- Phân biệt restart, shutdown, poweroff, halt và reset cưỡng bức.
- Mô tả các giai đoạn tắt máy có trật tự từ ứng dụng tới firmware.
- Giải thích cách service manager yêu cầu dịch vụ dừng và xử lý timeout.
- Phân biệt dữ liệu trong page cache với dữ liệu đã được lưu bền vững.
- Giải thích vai trò của fsync, writeback, journal, flush và FUA.
- Mô tả WAL, checkpoint và recovery của cơ sở dữ liệu.
- Phân biệt filesystem consistency với application-level transaction durability.
- Thiết kế quy trình graceful shutdown cho ứng dụng và container.
- Chọn cách restart/tắt máy phù hợp và kiểm tra trạng thái sau khi máy lên lại.

## 1. Restart và shutdown có nghĩa gì?

**Shutdown có trật tự** (*graceful shutdown*) là quá trình hệ điều hành chủ động yêu cầu các thành phần dừng hoạt động, hoàn tất hoặc hủy có kiểm soát công việc đang dở, đồng bộ dữ liệu và đóng tài nguyên trước khi chuyển sang trạng thái cuối. **Restart/reboot** thực hiện quy trình dừng hệ điều hành tương tự, sau đó khởi động lại máy. **Poweroff** yêu cầu nền tảng đưa máy về trạng thái tắt nguồn phù hợp.

Các thuật ngữ gần nhau nhưng không hoàn toàn đồng nghĩa:

| Thuật ngữ | Ý nghĩa khái quát | Kết quả |
| --- | --- | --- |
| Shutdown | Kết thúc phiên hoạt động của hệ điều hành theo quy trình dừng | Máy đi tới trạng thái tắt hoặc trạng thái được nền tảng chọn |
| Reboot / Restart | Dừng hệ điều hành có trật tự rồi khởi động lại | Máy bắt đầu chu trình boot mới |
| Poweroff | Dừng hệ điều hành và yêu cầu tắt nguồn | Máy chuyển sang trạng thái nguồn tắt |
| Halt | Dừng thực thi hệ thống | Tùy hệ điều hành/nền tảng, máy có thể vẫn còn cấp nguồn |
| Reset cưỡng bức | Khởi động lại phần cứng mà không hoàn tất quy trình shutdown thông thường | Công việc và dữ liệu đang đệm có thể mất |
| Power loss | Mất nguồn điện ngoài ý muốn | Không có cơ hội chạy quy trình shutdown |

Tên gọi và hành vi cụ thể phụ thuộc hệ điều hành, firmware, thiết bị và cấu hình. Trên máy chủ, reboot và poweroff thường là các yêu cầu quản trị riêng; nút nguồn vật lý cũng có thể được cấu hình để yêu cầu shutdown mềm thay vì cắt điện ngay.

### 1.1. Graceful shutdown và forced shutdown

Trong graceful shutdown, hệ thống có cơ hội:

- Ngừng nhận công việc mới.
- Hoàn tất hoặc từ chối request đang xử lý.
- Lưu trạng thái và checkpoint.
- Ghi các buffer cần thiết.
- Đóng socket, file descriptor và thiết bị.
- Unmount filesystem theo thứ tự phù hợp.

Trong forced shutdown, một hoặc nhiều bước này bị bỏ qua hoặc bị cắt ngắn. Ví dụ giữ nút nguồn cho tới khi máy tắt có thể cắt nguồn phần cứng mà không cho ứng dụng hay kernel hoàn tất việc ghi dữ liệu.

### 1.2. Tắt ứng dụng khác với tắt máy

Đóng một cửa sổ ứng dụng không nhất thiết dừng toàn bộ tiến trình nền; dừng một dịch vụ không nhất thiết dừng các dịch vụ phụ thuộc; và kết thúc một tiến trình không tự bảo đảm dữ liệu của nó đã bền vững trên thiết bị. Shutdown là quy trình ở cấp toàn hệ thống, điều phối nhiều thành phần theo thứ tự.

## 2. Vì sao cần tắt máy có trật tự?

Máy tính sử dụng nhiều tầng đệm để tăng hiệu năng. Dữ liệu có thể đang nằm trong:

- Buffer của ứng dụng.
- Bộ đệm thư viện runtime.
- Page cache của kernel.
- Hàng đợi ghi của block layer.
- Cache bên trong SSD, HDD hoặc bộ điều khiển lưu trữ.

Một lệnh ghi thành công có thể chỉ có nghĩa dữ liệu đã được sao chép vào một tầng đệm dễ mất khi mất điện. Shutdown có trật tự giúp các tầng đệm thực hiện writeback và yêu cầu thiết bị hoàn tất những thao tác cần thiết theo giao thức lưu trữ.

### 2.1. Điều gì có thể xảy ra nếu tắt đột ngột?

Giả sử ứng dụng cập nhật một file:

1. Ứng dụng thay đổi dữ liệu trong buffer.
2. Runtime chuyển dữ liệu sang kernel.
3. Kernel đánh dấu page cache là dirty.
4. Kernel lên lịch ghi xuống thiết bị sau đó.
5. Thiết bị có thể tiếp tục giữ dữ liệu trong cache nội bộ trước khi ghi vào media.

Nếu mất nguồn ở bước giữa, nội dung mới có thể chưa tới vùng lưu trữ bền vững. File có thể còn dữ liệu cũ, dữ liệu mới một phần hoặc trạng thái phụ thuộc filesystem và thiết bị. Nếu nhiều file hoặc metadata được cập nhật cùng lúc, ứng dụng có thể thấy một trạng thái không nhất quán về mặt nghiệp vụ.

### 2.2. Consistency và durability là hai thuộc tính khác nhau

- **Consistency của filesystem:** cấu trúc filesystem vẫn thỏa các bất biến nội bộ, ví dụ metadata và tham chiếu block không bị hỏng theo cách filesystem không thể phục hồi.
- **Durability của ứng dụng:** dữ liệu mà ứng dụng đã xác nhận commit vẫn tồn tại sau sự cố theo mức bảo đảm mà ứng dụng cam kết.

Filesystem journal có thể giúp khôi phục metadata sau crash nhưng không tự bảo đảm mọi giao dịch nghiệp vụ đã được ghi đầy đủ. Ngược lại, ứng dụng có WAL có thể phục hồi giao dịch đã commit ngay cả khi một số data page chưa được ghi về vị trí cuối cùng.

## 3. Các giai đoạn của shutdown có trật tự

Quy trình cụ thể khác nhau giữa Linux, Windows, macOS và hệ thống nhúng. Một mô hình khái quát:

```mermaid
flowchart TD
    A["Người dùng / quản trị yêu cầu shutdown hoặc reboot"] --> B["Service manager bắt đầu dừng hệ thống"]
    B --> C["Ngừng nhận công việc mới"]
    C --> D["Dừng ứng dụng và dịch vụ có thứ tự"]
    D --> E["Hoàn tất giao dịch, flush buffer, đóng file/socket"]
    E --> F["Unmount filesystem và kết thúc thiết bị"]
    F --> G["Kernel thực hiện bước cuối"]
    G --> H{"Chế độ yêu cầu"}
    H -->|Reboot| I["Reset / khởi động lại nền tảng"]
    H -->|Poweroff| J["Yêu cầu firmware / ACPI tắt nguồn"]
    I --> K["Boot sequence mới"]
```

Sơ đồ thể hiện luồng logic; hệ điều hành có thể thực hiện một số bước song song, lặp lại hoặc theo thứ tự riêng. Một số dịch vụ phải dừng trước dịch vụ khác, ví dụ ứng dụng cần database còn hoạt động để hoàn tất giao dịch.

### 3.1. Nhận yêu cầu shutdown

Yêu cầu có thể đến từ giao diện người dùng, lệnh quản trị, service manager, lịch bảo trì, nút nguồn hoặc chính sách nguồn. Hệ điều hành xác định chế độ cần thực hiện: restart, poweroff, sleep hay hibernate.

Một yêu cầu shutdown hợp lệ thường đi qua API hệ thống và bộ quản lý dịch vụ để thông báo cho các tiến trình. Reset phần cứng hoặc mất điện không đi qua toàn bộ con đường này.

### 3.2. Dừng nhận công việc mới

Dịch vụ nên chuyển sang trạng thái draining:

- Đánh dấu instance không còn sẵn sàng nhận request mới.
- Ngừng nhận kết nối mới hoặc ngừng lấy message từ queue.
- Giữ các kết nối đang hoạt động trong khoảng thời gian có giới hạn.
- Hoàn tất request có thể hoàn tất an toàn; từ chối hoặc hủy request còn lại theo chính sách.
- Ngừng tạo background job mới.

Trong hệ thống nhiều instance, load balancer hoặc orchestrator cần loại instance khỏi luồng traffic trước khi tiến trình dừng hoàn toàn. Nếu chỉ gửi tín hiệu dừng mà vẫn nhận request mới, thời gian shutdown có thể kéo dài hoặc request bị lỗi giữa chừng.

### 3.3. Dừng dịch vụ theo quan hệ phụ thuộc

Các dịch vụ có dependency cần được dừng theo thứ tự phù hợp. Ví dụ:

```text
Ứng dụng web
    |
    v
Message broker / cache
    |
    v
Database / storage service

Khi dừng:
  ứng dụng ngừng nhận request và flush công việc
  -> worker ngừng lấy message
  -> broker/database được dừng sau khi client hoàn tất
```

Đây chỉ là ví dụ phụ thuộc; thứ tự thực tế do cấu hình service manager và kiến trúc ứng dụng quyết định. Dừng database trước khi ứng dụng hoàn tất có thể làm các request đang xử lý thất bại.

### 3.4. Đồng bộ dữ liệu và tháo filesystem

Sau khi tiến trình dừng, kernel và các dịch vụ hệ thống hoàn tất writeback cần thiết, đóng thiết bị và unmount filesystem. Filesystem có thể được chuyển về trạng thái chỉ đọc trước khi tháo, tùy hệ thống và quy trình.

### 3.5. Chuyển trạng thái nguồn

Sau bước cuối của kernel, hệ điều hành yêu cầu nền tảng reset hoặc chuyển sang trạng thái tắt nguồn. Trên PC hiện đại, ACPI và firmware tham gia điều khiển trạng thái nguồn. Chi tiết phụ thuộc bo mạch, firmware, driver và nền tảng; không phải mọi thiết bị đều có cùng trình tự phần cứng.

## 4. Tiến trình và tín hiệu khi dừng dịch vụ

Trên hệ Unix-like, service manager thường dùng signal để yêu cầu tiến trình kết thúc. Signal là cơ chế thông báo bất đồng bộ; ứng dụng có thể cài handler cho một số signal và thực hiện cleanup phù hợp.

### 4.1. SIGTERM và SIGKILL

- **SIGTERM:** yêu cầu tiến trình kết thúc. Tiến trình có thể bắt signal, dừng nhận công việc, hoàn tất phần đang xử lý và giải phóng tài nguyên.
- **SIGKILL:** buộc kernel kết thúc tiến trình. Tiến trình không thể bắt, chặn hoặc bỏ qua signal này nên không có cơ hội chạy cleanup handler.

Các signal khác có ý nghĩa riêng; ví dụ SIGINT thường gắn với ngắt từ terminal. Không nên coi mọi signal đều là yêu cầu shutdown mềm.

### 4.2. Quy trình dừng dịch vụ mẫu

Một dịch vụ server có thể xử lý SIGTERM theo các bước:

1. Đặt cờ shutting_down để ngăn tạo công việc mới.
2. Rút instance khỏi readiness/health check.
3. Ngừng accept kết nối mới và ngừng lấy message mới.
4. Chờ request đang chạy trong giới hạn thời gian.
5. Commit hoặc rollback giao dịch đang mở.
6. Flush log và trạng thái bền vững cần thiết.
7. Đóng file, socket, thread và các tài nguyên.
8. Thoát tiến trình với mã trạng thái phù hợp.

Ví dụ giả mã:

```python
def graceful_shutdown_coordinator():
    server.set_ready(False)
    server.stop_accepting()
    worker_queue.stop_fetching()

    worker_queue.wait_for_inflight(timeout=20)
    database.close_after_transactions()
    logger.flush()
    server.close_connections()
    exit_process()
```

Đây là giả mã mô tả trình tự của bộ điều phối shutdown, không phải API có sẵn của một framework cụ thể. Signal handler thực tế cần tuân thủ quy tắc an toàn của runtime; nhiều ứng dụng chỉ đặt một cờ hoặc đánh thức event loop trong handler rồi để bộ điều phối thực hiện cleanup ở ngữ cảnh an toàn.

### 4.3. Timeout và kết thúc cưỡng bức

Service manager không thể chờ vô hạn một dịch vụ bị treo. Nó thường cho tiến trình một khoảng grace period. Khi hết thời gian, hệ thống có thể gửi SIGKILL hoặc dùng cơ chế tương đương để kết thúc tiến trình.

Timeout quá ngắn có thể giết dịch vụ trước khi hoàn tất giao dịch hoặc flush dữ liệu. Timeout quá dài có thể khiến cả máy chậm tắt, kéo dài thời gian bảo trì. Cần đặt timeout dựa trên thời gian xử lý thực tế và có metric để phát hiện shutdown chậm.

### 4.4. Tiến trình con và tài nguyên còn sót

Tiến trình cha cần quản lý worker và tiến trình con của mình. Nếu chỉ kết thúc tiến trình cha mà không phối hợp với worker, công việc nền có thể bị cắt giữa chừng hoặc để lại trạng thái chưa hoàn tất. Trên Unix, tiến trình init/service manager còn có vai trò nhận nuôi và thu hồi tiến trình mồ côi; tuy nhiên, việc reaping không thay thế cleanup nghiệp vụ của ứng dụng.

## 5. Linux và systemd: một quy trình điển hình

Trên nhiều bản phân phối Linux dùng systemd, systemctl gửi yêu cầu tới systemd PID 1 để chuyển hệ thống tới target shutdown tương ứng. systemd dừng unit theo quan hệ dependency và thứ tự được cấu hình, rồi thực hiện các bước cuối của shutdown.

### 5.1. Các lệnh thường dùng

```bash
# Khởi động lại máy
sudo systemctl reboot

# Tắt nguồn máy
sudo systemctl poweroff

# Lên lịch tắt sau một phút
sudo shutdown -h +1

# Hủy một lịch shutdown còn chờ
sudo shutdown -c
```

Tên lệnh và quyền thực thi phụ thuộc hệ thống. Trước khi dùng trên máy từ xa, cần xác nhận đúng host, có quyền truy cập console hoặc phương án khôi phục và không có tác vụ quan trọng đang chạy. Các lệnh trên chỉ là ví dụ học tập; bài này không thực hiện lệnh trên máy.

### 5.2. systemd dừng unit

systemd quản lý service, mount, swap, socket, timer và các unit khác. Khi shutdown, nó chuyển qua các target và dừng unit theo dependency/order. Với service, các thuộc tính như TimeoutStopSec, KillMode và SendSIGKILL ảnh hưởng cách tiến trình được yêu cầu dừng và xử lý khi quá hạn.

Không nên giả định mọi service nhận cùng một chuỗi signal hoặc cùng timeout. Hành vi phụ thuộc unit file, phiên bản systemd và cấu hình service.

### 5.3. Kiểm tra dịch vụ trước khi bảo trì

Một số lệnh quan sát hữu ích:

```bash
systemctl --failed
systemctl status my-service
journalctl -u my-service --since "1 hour ago"
```

Các lệnh này chỉ đọc trạng thái và log. Chúng giúp xác định dịch vụ lỗi hoặc đang có hoạt động bất thường trước khi shutdown. Trên máy production, nên kết hợp health check của ứng dụng, trạng thái replication, hàng đợi và cảnh báo vận hành.

## 6. Windows và các hệ điều hành khác

Windows cũng thực hiện quy trình shutdown có trật tự: thông báo cho ứng dụng và dịch vụ, chờ chúng dừng, flush dữ liệu hệ thống cần thiết và chuyển nền tảng sang trạng thái nguồn tương ứng. Ứng dụng có thể nhận thông báo kết thúc phiên hoặc sự kiện dừng dịch vụ để cleanup.

Ví dụ lệnh quản trị Windows:

```powershell
# Tắt máy sau 60 giây
shutdown.exe /s /t 60

# Khởi động lại sau 60 giây
shutdown.exe /r /t 60

# Hủy yêu cầu shutdown đã lên lịch
shutdown.exe /a
```

Các tùy chọn thực tế còn có thể gồm force, reason và comment. Tùy chọn ép đóng ứng dụng có thể làm mất dữ liệu chưa lưu; chỉ sử dụng khi hiểu tác động. Giao diện và chính sách của Windows có thể khác theo phiên bản, domain policy và quyền người dùng.

Trên macOS, Linux, hệ điều hành nhúng và hypervisor, tên lệnh và quy trình dịch vụ khác nhau, nhưng các nguyên tắc chung vẫn giống nhau: ngừng nhận công việc, dừng dịch vụ, đồng bộ dữ liệu, đóng thiết bị và chuyển trạng thái nguồn.

## 7. Buffer, writeback và độ bền dữ liệu

Để hiểu vì sao shutdown cần đồng bộ dữ liệu, hãy theo dõi đường đi của một lần ghi file.

```text
Ứng dụng
  |
  | write()
  v
Kernel page cache (dirty pages)
  |
  | writeback
  v
Block layer / I/O queue
  |
  v
Controller / device cache
  |
  v
Flash cells / magnetic media
```

Một lần write() thành công thường không có nghĩa dữ liệu đã nằm trên media bền vững. Kernel có thể chỉ nhận dữ liệu vào page cache và ghi xuống thiết bị sau đó.

### 7.1. Dirty page và background writeback

Page cache giữ các trang dữ liệu file trong RAM. Khi ứng dụng ghi, kernel có thể đánh dấu trang là dirty và lên lịch writeback. Writeback chạy nền để giảm lượng dữ liệu chưa ghi và tránh phải chờ toàn bộ thời gian thiết bị trong mỗi lần ghi.

Nếu máy shutdown có trật tự, kernel có cơ hội hoàn tất các ghi cần thiết. Nếu mất điện đột ngột, dirty page chỉ có trong RAM sẽ mất. Cơ chế journaling hoặc copy-on-write có thể bảo vệ một số cấu trúc filesystem, nhưng không tự khôi phục dữ liệu ứng dụng chưa được ghi.

### 7.2. close() không đồng nghĩa durable

Đóng file descriptor giải phóng tài nguyên của tiến trình và có thể làm runtime/kernel xử lý một số trạng thái. Tuy nhiên, close() thông thường không phải cam kết dữ liệu đã được lưu bền vững trên thiết bị. Ứng dụng cần dùng API đồng bộ phù hợp nếu yêu cầu durability.

### 7.3. fsync() và fdatasync()

Trên Unix-like:

- fsync(fd) yêu cầu đồng bộ dữ liệu file và metadata cần thiết để truy xuất dữ liệu đó.
- fdatasync(fd) tập trung vào dữ liệu và metadata cần thiết để đọc lại dữ liệu; metadata không ảnh hưởng khả năng truy xuất có thể không cần đồng bộ.

Kết quả thành công là bảo đảm theo hợp đồng của hệ điều hành và stack lưu trữ. Nếu thiết bị hoặc firmware báo hoàn tất sai trong khi dữ liệu vẫn ở cache volatile, mức bảo vệ thực tế có thể thấp hơn mong đợi.

Ví dụ C:

```c
int fd = open("state.bin", O_WRONLY | O_CREAT, 0600);
if (fd < 0) {
    /* xử lý lỗi */
}

if (write(fd, buffer, length) != length) {
    /* xử lý partial write và lỗi */
}

if (fsync(fd) < 0) {
    /* không được coi dữ liệu là durable */
}

if (close(fd) < 0) {
    /* xử lý lỗi đóng file */
}
```

Đây là ví dụ rút gọn. Mã thực tế phải xử lý partial write, EINTR, lỗi ở từng lần gọi, quyền file và trường hợp file đã tồn tại. Với file lớn, cần lặp write cho tới khi đủ dữ liệu.

### 7.4. Atomic rename và đồng bộ thư mục

Một mẫu cập nhật file an toàn thường là:

1. Ghi nội dung mới vào file tạm trong cùng filesystem.
2. fsync() file tạm để yêu cầu dữ liệu file được lưu bền vững.
3. Đổi tên file tạm sang tên chính bằng thao tác rename.
4. fsync() thư mục cha để đồng bộ thay đổi directory entry nếu cần durability qua crash.

```text
state.tmp --write + fsync--> file mới bền vững
    |
    | rename trong cùng filesystem
    v
state.dat --fsync parent directory--> tên mới được đồng bộ
```

Rename trong cùng filesystem thường có tính nguyên tử đối với quan sát namespace: người đọc thấy tên trỏ tới file cũ hoặc file mới, thay vì một tên ở trạng thái nửa cập nhật. Nhưng atomicity của rename không tự bảo đảm durability sau mất điện; cần đồng bộ file và thư mục theo hợp đồng hệ điều hành/filesystem.

### 7.5. Thiết bị lưu trữ và cache volatile

SSD, HDD và controller có thể có cache ghi riêng. Giao thức lưu trữ cung cấp lệnh flush hoặc cơ chế Force Unit Access (FUA) để yêu cầu dữ liệu tới vùng lưu trữ không mất khi mất nguồn theo hợp đồng thiết bị. Nếu thiết bị không tuân thủ lệnh hoặc firmware có lỗi, phần mềm không thể tự tạo ra bảo đảm vật lý tuyệt đối.

Thiết bị có power-loss protection (PLP) có thể dùng tụ điện hoặc nguồn dự phòng để hoàn tất ghi đang đệm khi mất điện. Đây là tính năng phần cứng hữu ích cho hệ thống yêu cầu durability, nhưng vẫn cần cấu hình và kiểm tra thiết bị phù hợp.

## 8. Journaling, filesystem và crash consistency

Filesystem phải cập nhật cả dữ liệu file lẫn metadata như inode, directory entry, allocation bitmap và extent. Nếu mất điện giữa các bước, cấu trúc có thể không nhất quán nếu không có cơ chế phục hồi.

### 8.1. Journaling

Filesystem journaling ghi một số thay đổi vào journal trước hoặc cùng quá trình cập nhật metadata chính. Sau crash, filesystem có thể replay hoặc loại bỏ giao dịch journal chưa hoàn tất để khôi phục các bất biến cấu trúc.

Các chế độ journaling khác nhau bảo vệ phạm vi khác nhau. Một số filesystem journal metadata nhưng dữ liệu file vẫn có thể bị cũ hoặc ghi một phần sau crash. Vì vậy, “filesystem journaled” không có nghĩa mọi lần ghi file đều được commit bền vững.

### 8.2. Metadata consistency và application consistency

Ví dụ một ứng dụng lưu đơn hàng gồm:

- File order.json.
- File payment.log.
- File index trỏ tới đơn hàng.

Filesystem có thể phục hồi metadata của cả ba file để cấu trúc thư mục hợp lệ, nhưng không đảm bảo ba nội dung phản ánh cùng một giao dịch. Nếu chỉ hai file được cập nhật trước khi mất điện, ứng dụng có thể thấy dữ liệu nghiệp vụ không đồng nhất.

Ứng dụng cần transaction, journal riêng, write protocol hoặc cơ chế atomic update để bảo toàn bất biến nghiệp vụ.

### 8.3. fsck và recovery

Sau shutdown không sạch, hệ thống có thể:

- Replay filesystem journal tự động.
- Chạy kiểm tra filesystem khi phát hiện cần thiết.
- Đánh dấu filesystem cần kiểm tra.
- Khởi động vào chế độ recovery nếu lỗi nghiêm trọng.

Các công cụ như fsck có thể kiểm tra/sửa cấu trúc filesystem tùy loại filesystem và trạng thái mount. Không nên chạy lệnh sửa filesystem trên filesystem đang mount read-write trừ khi tài liệu công cụ cho phép rõ ràng.

## 9. Cơ sở dữ liệu: WAL, commit và checkpoint

Cơ sở dữ liệu thường cần bảo đảm giao dịch đã xác nhận không bị mất sau crash. Một kỹ thuật phổ biến là **Write-Ahead Logging (WAL)**.

### 9.1. Nguyên tắc write-ahead

WAL yêu cầu thông tin log đủ để phục hồi thay đổi được ghi bền vững trước khi data page tương ứng được ghi về vị trí cuối cùng. Khi commit, database ghi record commit vào log và đồng bộ log theo cấu hình durability. Sau crash, database dùng log để redo hoặc undo thay đổi cần thiết.

```text
Transaction
   |
   v
Ghi WAL records
   |
   v
Ghi commit record
   |
   v
Flush WAL theo durability policy
   |
   v
Trả xác nhận commit

Data pages có thể được ghi xuống sau đó
```

Đây là mô hình khái quát. Chi tiết khác nhau theo database, chế độ synchronous/asynchronous commit, group commit, replication và cấu hình lưu trữ.

### 9.2. Checkpoint

Checkpoint ghi nhận một điểm phục hồi và giúp giới hạn lượng WAL cần quét khi khởi động lại. Database có thể đẩy dirty data page xuống storage, ghi checkpoint record và cập nhật metadata liên quan.

Checkpoint không nhất thiết làm log cũ bị xóa ngay lập tức; database chỉ có thể tái sử dụng hoặc truncate log khi các điều kiện phục hồi, replication và backup cho phép.

### 9.3. Shutdown database

Khi được dừng có trật tự, database thường:

- Ngừng nhận kết nối hoặc transaction mới theo chính sách.
- Chờ hoặc hủy các transaction đang hoạt động.
- Ghi/flush WAL cần thiết.
- Thực hiện checkpoint hoặc shutdown checkpoint tùy engine.
- Đóng file và giải phóng lock.

Nếu database bị kill cưỡng bức hoặc mất nguồn, lần khởi động sau có thể chạy crash recovery. WAL giúp phục hồi transaction theo bảo đảm đã cấu hình; nó không có nghĩa mọi transaction chưa commit đều được giữ lại.

### 9.4. Đồng bộ WAL và replica

Một database replicated có thể xác nhận commit sau khi log được ghi ở node chính, hoặc sau khi một số replica xác nhận, tùy consistency/durability policy. Shutdown một node cần tính tới replication lag và quorum. Dừng đồng thời quá nhiều node có thể làm cụm mất khả năng phục vụ hoặc mất quorum dù từng node đã tắt sạch.

## 10. Shutdown trong dịch vụ, container và orchestration

Ứng dụng hiện đại thường chạy trong container và được quản lý bởi orchestrator. Shutdown của container là một phần của quy trình dừng service, không thay thế shutdown của host.

### 10.1. Container nhận SIGTERM

Khi runtime yêu cầu dừng container, tiến trình chính thường nhận SIGTERM trước. Runtime chờ trong khoảng grace period; nếu tiến trình không thoát đúng hạn, runtime có thể gửi SIGKILL.

Ứng dụng trong container cần:

- Xử lý SIGTERM trong tiến trình PID 1 hoặc init phù hợp.
- Chuyển readiness sang false.
- Ngừng nhận request/message mới.
- Hoàn tất hoặc rollback công việc đang chạy.
- Flush dữ liệu/log và đóng tài nguyên.
- Thoát trước khi hết grace period.

Nếu ứng dụng không xử lý signal, runtime có thể phải kết thúc cưỡng bức. Nếu PID 1 trong container là shell script không chuyển tiếp signal đúng cách, ứng dụng con có thể không nhận được yêu cầu dừng như mong muốn.

### 10.2. Kubernetes và termination grace period

Trong Kubernetes, khi Pod bị xóa hoặc thay thế, kubelet thực hiện quy trình termination. Hook preStop (nếu có) chạy trong giai đoạn dừng; container nhận tín hiệu kết thúc và được cấp thời gian theo terminationGracePeriodSeconds. Khi hết thời gian, tiến trình còn lại có thể bị kết thúc cưỡng bức.

Thời gian này phải đủ cho:

- Load balancer/service endpoint ngừng gửi traffic tới Pod.
- Ứng dụng drain request đang chạy.
- Worker hoàn tất message hoặc đưa message về queue an toàn.
- Database transaction và log được đóng đúng cách.

Không nên giả định mọi nền tảng gửi signal, cập nhật endpoint và chạy hook theo cùng thời điểm chính xác. Ứng dụng nên chịu được việc request mới vẫn đến trong một khoảng chuyển tiếp ngắn.

### 10.3. Host shutdown và container shutdown

Khi host tắt, container runtime và orchestrator trên host cần dừng container theo chính sách. Nếu host mất nguồn hoặc bị reset cứng, container không có cơ hội xử lý SIGTERM. Vì vậy, dữ liệu bền vững cần được bảo vệ ở tầng ứng dụng, volume và storage; graceful shutdown chỉ giảm rủi ro chứ không thay thế backup hay crash recovery.

## 11. Restart ứng dụng, restart dịch vụ và reboot máy

Các thao tác restart có phạm vi khác nhau:

| Phạm vi | Điều được khởi động lại | Tác động chính |
| --- | --- | --- |
| Restart worker | Một tiến trình worker | Request/job đang xử lý cần được drain hoặc retry |
| Restart service | Một dịch vụ cùng các tiến trình liên quan | Kết nối và trạng thái trong bộ nhớ của dịch vụ bị tạo lại |
| Restart container/Pod | Container hoặc workload instance | Có thể đổi IP, node hoặc trạng thái local; volume có thể được giữ tùy cấu hình |
| Reboot host | Toàn bộ hệ điều hành trên máy | Mọi process và service trên host bị dừng rồi khởi động lại |
| Power cycle | Tắt nguồn rồi cấp nguồn lại | Tác động phần cứng mạnh hơn reboot logic, có thể làm mất cache volatile nếu không có bảo vệ |

Restart một service thường nhanh hơn và giới hạn phạm vi ảnh hưởng, nhưng không giải quyết lỗi ở kernel, driver hoặc phần cứng. Reboot host có thể cần khi cập nhật kernel, firmware hoặc xử lý trạng thái hệ thống không thể phục hồi bằng restart service.

### 11.1. Rolling restart

Với cụm nhiều node, có thể restart từng node theo đợt:

1. Kiểm tra health, quorum, replication lag và capacity.
2. Rút node khỏi traffic hoặc đánh dấu không sẵn sàng.
3. Drain request và dừng service có trật tự.
4. Restart node.
5. Kiểm tra service, replication và health sau khi node lên lại.
6. Đưa node trở lại traffic rồi chuyển sang node tiếp theo.

Rolling restart cần bảo đảm số node còn lại đủ capacity và quorum. Nếu ứng dụng chỉ chạy một instance hoặc database không có redundancy, restart có thể gây downtime.

## 12. Checklist trước và sau shutdown

### 12.1. Trước khi tắt hoặc reboot

- Xác nhận đúng máy, môi trường và cửa sổ bảo trì.
- Thông báo người dùng hoặc hệ thống phụ thuộc khi cần.
- Kiểm tra job, giao dịch, batch và hàng đợi đang chạy.
- Kiểm tra trạng thái database, replication, quorum và backup.
- Ngừng nhận traffic mới và drain kết nối.
- Đảm bảo ứng dụng có thời gian graceful shutdown phù hợp.
- Lưu cấu hình hoặc dữ liệu quan trọng theo quy trình của ứng dụng.
- Xác nhận có quyền truy cập console hoặc phương án khôi phục nếu máy không boot lại.

### 12.2. Sau khi máy khởi động lại

- Kiểm tra boot log và lỗi filesystem/recovery.
- Kiểm tra trạng thái service và tiến trình.
- Kiểm tra database recovery, WAL replay và replication lag.
- Kiểm tra mount, volume, dung lượng và quyền truy cập.
- Xác nhận health check và readiness.
- Kiểm tra log cho thấy shutdown trước đó có hoàn tất hay bị timeout/kill.
- Chạy kiểm tra nghiệp vụ hoặc smoke test phù hợp.

### 12.3. Dấu hiệu shutdown không sạch

Một số dấu hiệu:

- Log cho thấy tiến trình bị SIGKILL hoặc timeout.
- Database báo crash recovery hoặc WAL replay sau boot.
- Filesystem yêu cầu journal replay hoặc kiểm tra.
- Có file tạm, lock hoặc transaction chưa hoàn tất.
- Service không khởi động được do dependency hoặc dữ liệu chưa hợp lệ.
- Event log ghi nhận mất nguồn, bugcheck hoặc reset bất thường.

Crash recovery không nhất thiết có nghĩa dữ liệu đã hỏng; nhiều hệ thống được thiết kế để phục hồi sau crash. Tuy nhiên, cần kiểm tra trạng thái sau recovery và tìm nguyên nhân shutdown bất thường.

## 13. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Đóng file là dữ liệu đã nằm trên SSD.” | close() không tự bảo đảm durability; cần API đồng bộ và thiết bị tuân thủ flush/FUA. |
| “Gọi sync một lần làm mọi giao dịch ứng dụng trở nên nguyên tử.” | Đồng bộ dữ liệu không tự tạo transaction atomicity giữa nhiều file hoặc nhiều thao tác. |
| “Filesystem journal bảo đảm không mất dữ liệu file.” | Journal thường bảo vệ một số bất biến filesystem; dữ liệu ứng dụng vẫn có thể cũ hoặc ghi một phần. |
| “SIGTERM và SIGKILL đều cho ứng dụng thời gian cleanup.” | SIGTERM có thể được xử lý; SIGKILL kết thúc tiến trình mà không chạy handler. |
| “Restart và power cycle là một.” | Reboot logic không nhất thiết cắt nguồn hoàn toàn; power cycle đưa phần cứng qua trạng thái mất nguồn/cấp nguồn. |
| “Database đã trả commit nghĩa là data page đã nằm đúng vị trí cuối.” | Với WAL, log commit có thể đã bền vững trong khi data page được ghi sau. |
| “Tắt host sạch sẽ luôn giữ được mọi dữ liệu.” | Shutdown giảm rủi ro; lỗi thiết bị, firmware, phần mềm hoặc cấu hình durability vẫn có thể gây mất dữ liệu. |
| “Container bị xóa thì dữ liệu volume luôn mất.” | Vòng đời dữ liệu phụ thuộc loại filesystem/volume và cấu hình storage; container writable layer khác persistent volume. |
| “Rolling restart chỉ cần reboot từng node.” | Cần kiểm tra quorum, capacity, replication, drain traffic và readiness giữa các bước. |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Shutdown có trật tự khác reset cưỡng bức ở điểm nào?

**Trả lời:** Shutdown có trật tự cho ứng dụng, dịch vụ, kernel và thiết bị thời gian dừng, đồng bộ dữ liệu và đóng tài nguyên. Reset cưỡng bức có thể bỏ qua các bước này.

**Câu 2.** Vì sao write() thành công chưa chắc dữ liệu đã bền vững?

**Trả lời:** Dữ liệu có thể mới được sao chép vào buffer runtime hoặc page cache của kernel, rồi được ghi xuống thiết bị sau đó.

**Câu 3.** SIGTERM khác SIGKILL như thế nào?

**Trả lời:** SIGTERM là yêu cầu kết thúc có thể được ứng dụng xử lý; SIGKILL không thể bị bắt hoặc bỏ qua và không cho tiến trình chạy cleanup handler.

**Câu 4.** fsync() có vai trò gì?

**Trả lời:** Yêu cầu hệ điều hành đồng bộ dữ liệu file và metadata cần thiết xuống tầng lưu trữ theo hợp đồng của hệ thống; durability thực tế còn phụ thuộc thiết bị và cache.

**Câu 5.** Vì sao cập nhật file bằng temp file, fsync, rename và fsync thư mục an toàn hơn ghi đè trực tiếp?

**Trả lời:** Cách này kết hợp durability của nội dung mới với tính nguyên tử của rename trong cùng filesystem và đồng bộ directory entry để tăng khả năng phục hồi sau crash.

**Câu 6.** WAL giúp database phục hồi như thế nào?

**Trả lời:** WAL ghi thông tin thay đổi và commit trước khi data page phải được ghi về vị trí cuối; khi khởi động, database dùng log để redo/undo theo quy tắc của engine.

**Câu 7.** Tại sao một filesystem có journal vẫn có thể để ứng dụng thấy dữ liệu nghiệp vụ không nhất quán?

**Trả lời:** Journal chủ yếu bảo vệ cấu trúc filesystem; nó không tự tạo transaction nguyên tử giữa nhiều file hoặc nhiều bước nghiệp vụ.

**Câu 8.** Khi Kubernetes dừng Pod, vì sao cần đặt termination grace period?

**Trả lời:** Để ứng dụng có thời gian ngừng nhận traffic, drain request, hoàn tất công việc, flush dữ liệu và thoát trước khi bị kết thúc cưỡng bức.

**Câu 9.** Reboot host có nhất thiết là biện pháp tốt nhất khi một service lỗi không?

**Trả lời:** Không. Nếu lỗi chỉ nằm trong service, restart service có thể đủ và giới hạn phạm vi ảnh hưởng. Reboot cần thiết hơn khi vấn đề liên quan kernel, driver, firmware hoặc trạng thái toàn hệ thống.

## Ghi nhớ

Shutdown có trật tự là một quy trình từ ứng dụng tới phần cứng: ngừng nhận việc mới, drain công việc, dừng dịch vụ theo dependency, đồng bộ dữ liệu, đóng tài nguyên, unmount filesystem và chuyển nền tảng sang trạng thái reboot hoặc poweroff. SIGTERM cho tiến trình cơ hội cleanup; SIGKILL và mất nguồn không cho cơ hội đó.

Một lần ghi thành công hoặc đóng file chưa chắc dữ liệu đã bền vững. Page cache, writeback, thiết bị cache, fsync, flush/FUA, filesystem journal và database WAL giải quyết các phần khác nhau của bài toán. Filesystem consistency không thay thế application transaction durability. Với dịch vụ và container, cần readiness/draining, timeout phù hợp và recovery an toàn. Sau khi máy lên lại, hãy kiểm tra log, filesystem, database, replication và health trước khi đưa hệ thống trở lại phục vụ.
