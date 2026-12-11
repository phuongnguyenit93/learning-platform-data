# Một cổng lắng nghe phục vụ nhiều kết nối TCP

Một máy chủ web có thể lắng nghe trên TCP port `8080` và đồng thời phục vụ hàng trăm hoặc hàng nghìn client. Điều này không có nghĩa mọi client dùng chung một kết nối TCP. Máy chủ giữ một socket ở trạng thái lắng nghe để nhận yêu cầu kết nối, sau đó hệ điều hành tạo một socket kết nối riêng cho mỗi client được chấp nhận.

Điểm mấu chốt là TCP phân biệt từng kết nối bằng địa chỉ IP và cổng ở cả hai đầu. Vì vậy, nhiều kết nối có thể cùng dùng một địa chỉ và cổng phía máy chủ, miễn là tổ hợp đầu cuối của từng kết nối khác nhau.

Sau bài học, bạn có thể:

- Phân biệt socket lắng nghe với socket kết nối đã được chấp nhận.
- Giải thích vì sao một cổng TCP của máy chủ có thể phục vụ nhiều client cùng lúc.
- Đọc bộ bốn địa chỉ IP/cổng để nhận diện một kết nối TCP.
- Mô tả vai trò của cổng nguồn tạm thời phía client và địa chỉ bind phía server.
- Dùng `ss`, `netstat` hoặc PowerShell để kiểm tra cổng đang lắng nghe và các kết nối đang hoạt động.

## 1. Cổng lắng nghe không phải là một kết nối duy nhất

Khi một tiến trình máy chủ cung cấp dịch vụ TCP, nó thường tạo socket, gắn socket vào địa chỉ IP và cổng bằng `bind`, rồi gọi `listen`. Socket này được gọi là **listening socket** (socket lắng nghe). Nó chờ yêu cầu kết nối đến.

Khi client bắt đầu kết nối TCP và bắt tay thành công, máy chủ gọi `accept` để nhận kết nối đang chờ. Lệnh `accept` trả về một **connected socket** (socket đã kết nối) mới cùng thông tin địa chỉ của client. Socket lắng nghe vẫn tiếp tục tồn tại để nhận những client khác.

```mermaid
flowchart TD
    A[Socket máy chủ] --> B[bind địa chỉ IP và cổng]
    B --> C[listen: socket ở trạng thái LISTEN]
    C --> D[accept kết nối đang chờ]
    D --> E[Socket kết nối với Client A]
    D --> F[Socket kết nối với Client B]
    D --> G[Socket kết nối với Client C]
    C -. tiếp tục nhận yêu cầu mới .-> D
```

Ví dụ, máy chủ lắng nghe tại `192.0.2.10:8080`. Sau khi ba client kết nối, hệ điều hành có thể hiển thị một socket `LISTEN` và ba socket `ESTABLISHED` có cùng cổng cục bộ `8080`. Mỗi socket `ESTABLISHED` đại diện cho một kết nối riêng.

| Socket | Địa chỉ và cổng cục bộ | Peer từ xa | Trạng thái |
|---|---|---|---|
| Socket lắng nghe | `192.0.2.10:8080` | Chưa có peer cụ thể | `LISTEN` |
| Kết nối A | `192.0.2.10:8080` | `198.51.100.21:53001` | `ESTABLISHED` |
| Kết nối B | `192.0.2.10:8080` | `198.51.100.22:53001` | `ESTABLISHED` |
| Kết nối C | `192.0.2.10:8080` | `198.51.100.21:53002` | `ESTABLISHED` |

Các địa chỉ trong ví dụ thuộc dải dành cho tài liệu minh họa. Bảng cho thấy cùng một địa chỉ và cổng phía server có thể xuất hiện trong nhiều kết nối đang hoạt động.

## 2. TCP nhận diện từng kết nối bằng bộ bốn

Một kết nối TCP được nhận diện bởi bốn thành phần:

1. Địa chỉ IP nguồn.
2. Cổng nguồn.
3. Địa chỉ IP đích.
4. Cổng đích.

Trên máy chủ, có thể diễn đạt tương đương là địa chỉ IP/cổng cục bộ kết hợp với địa chỉ IP/cổng của peer từ xa. Bộ bốn này thường được gọi là *four-tuple*.

Ví dụ, hai kết nối dưới đây cùng đi đến máy chủ `192.0.2.10:8080` nhưng vẫn là hai kết nối riêng:

```text
Kết nối A: 198.51.100.21:53001  ->  192.0.2.10:8080
Kết nối B: 198.51.100.22:53001  ->  192.0.2.10:8080
```

Địa chỉ IP nguồn khác nhau nên bộ bốn khác nhau. Ngay cả khi cùng một client mở nhiều kết nối đến cùng server, hệ điều hành client thường cấp cổng nguồn tạm thời khác nhau:

```text
Kết nối A: 198.51.100.21:53001  ->  192.0.2.10:8080
Kết nối C: 198.51.100.21:53002  ->  192.0.2.10:8080
```

Địa chỉ và cổng đích vẫn giữ nguyên, nhưng cổng nguồn khác nhau nên hệ điều hành có thể phân biệt hai kết nối. Cổng nguồn tạm thời thường được gọi là *ephemeral port*. Dải cổng cụ thể do hệ điều hành cấu hình và quản lý.

Một tổ hợp bộ bốn đang được dùng không thể đồng thời đại diện cho hai kết nối TCP khác nhau trên cùng ngăn xếp mạng. Khi một thành phần của bộ bốn thay đổi, đó là một kết nối khác. Trong mạng có NAT, thiết bị NAT có thể dịch địa chỉ hoặc cổng; vì vậy bộ bốn quan sát ở phía trong và phía ngoài NAT có thể khác nhau.

## 3. Vòng đời socket ở máy chủ

Các lời gọi socket thường gặp trong một máy chủ TCP có vai trò riêng:

| Lời gọi | Vai trò |
|---|---|
| `socket` | Tạo socket TCP (`SOCK_STREAM`) |
| `bind` | Gắn socket với địa chỉ IP cục bộ và cổng cần cung cấp |
| `listen` | Đánh dấu socket sẵn sàng nhận yêu cầu kết nối |
| `accept` | Lấy một kết nối đã hoàn tất bắt tay khỏi hàng đợi và trả về socket mới |
| `recv` / `send` | Nhận và gửi dữ liệu trên socket kết nối |
| `close` | Đóng socket kết nối hoặc socket lắng nghe khi không còn sử dụng |

Sơ đồ trình tự dưới đây cho thấy socket lắng nghe được giữ lại trong khi từng kết nối có vòng đời riêng:

```mermaid
sequenceDiagram
    participant A as Ứng dụng máy chủ
    participant K as TCP trong hệ điều hành
    participant C1 as Client A
    participant C2 as Client B
    A->>K: socket, bind, listen (cổng 8080)
    C1->>K: Bắt tay TCP
    K-->>A: accept() trả socket A
    C2->>K: Bắt tay TCP
    K-->>A: accept() trả socket B
    Note over A,K: Socket LISTEN vẫn chờ client tiếp theo
    A->>K: recv/send trên socket A và socket B
    A->>K: close socket A
    A->>K: close socket B
```

Một ví dụ Python rút gọn minh họa việc giữ socket lắng nghe và tạo luồng xử lý riêng cho mỗi kết nối:

```python
import socket
import threading


def handle_client(conn, address):
    try:
        with conn:
            print("Connected:", address)
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                conn.sendall(data)  # Echo dữ liệu nhận được
    except OSError as error:
        print("Connection error:", address, error)


with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("0.0.0.0", 8080))
    listener.listen()

    while True:
        conn, address = listener.accept()
        worker = threading.Thread(
            target=handle_client,
            args=(conn, address),
            daemon=True,
        )
        worker.start()
```

Trong ví dụ, `listener` là socket lắng nghe. Mỗi lần `accept()` trả về, biến `conn` là socket riêng cho client vừa kết nối. Vòng lặp tiếp tục gọi `accept()` trên `listener`, trong khi các luồng xử lý đọc và ghi dữ liệu trên những socket `conn` khác nhau. Đây là ví dụ minh họa; máy chủ thực tế cần giới hạn số luồng/kết nối, đặt timeout phù hợp và xử lý lỗi, xác thực cũng như đóng tài nguyên đầy đủ.

## 4. Máy chủ bind vào địa chỉ nào?

Lệnh `bind` quyết định địa chỉ mạng cục bộ nào sẽ nhận kết nối:

- Bind vào một địa chỉ cụ thể, ví dụ `192.0.2.10:8080`, thường chỉ nhận kết nối đi đến địa chỉ đó.
- Bind vào `0.0.0.0:8080` trên IPv4 nghĩa là lắng nghe trên mọi địa chỉ IPv4 cục bộ phù hợp.
- Với IPv6, địa chỉ không xác định `::` thường dùng để lắng nghe trên các địa chỉ IPv6 cục bộ. Việc socket IPv6 đó có nhận cả IPv4 hay không phụ thuộc cấu hình dual-stack của hệ điều hành.

Bind vào địa chỉ không tồn tại trên máy thường làm thao tác `bind` thất bại. Bind vào loopback như `127.0.0.1` chỉ phục vụ kết nối từ chính máy đó qua địa chỉ loopback; client ở máy khác không thể truy cập bằng địa chỉ này.

Một máy chủ có thể có nhiều giao diện mạng và nhiều địa chỉ IP. Nếu dịch vụ chỉ bind vào một địa chỉ cụ thể, kết nối đến địa chỉ khác trên cùng máy có thể không tới được socket lắng nghe. Khi chẩn đoán, cần so sánh địa chỉ mà client đang gọi với địa chỉ mà server thực sự bind.

## 5. Hàng đợi kết nối và khả năng phục vụ đồng thời

`listen` thường nhận một tham số `backlog`, dùng để cấu hình hàng đợi các kết nối đang chờ ứng dụng chấp nhận. Hàng đợi này liên quan đến những kết nối đang ở giai đoạn chuyển tiếp vào ứng dụng; nó không phải giới hạn tổng số kết nối TCP đang hoạt động mà máy chủ có thể phục vụ. Cách hệ điều hành triển khai và giới hạn thực tế có thể khác nhau.

Nếu ứng dụng gọi `accept` quá chậm, hàng đợi có thể đầy. Khi đó, kết nối mới có thể bị trì hoãn, bị từ chối hoặc gặp hành vi phụ thuộc hệ điều hành và cấu hình mạng. Tăng `backlog` có thể giúp hấp thụ đợt tăng kết nối ngắn, nhưng không giải quyết tình trạng ứng dụng xử lý quá chậm kéo dài.

Sau khi `accept`, máy chủ cần một mô hình xử lý nhiều socket kết nối. Các mô hình thường gặp gồm:

- **Tuần tự:** xử lý xong một client rồi mới xử lý client tiếp theo. Dễ viết nhưng một client chậm có thể chặn những client khác.
- **Một luồng hoặc tiến trình cho mỗi kết nối:** các kết nối được xử lý độc lập, nhưng tiêu tốn tài nguyên nếu số lượng tăng lớn.
- **Event loop / I/O bất đồng bộ:** một hoặc một nhóm nhỏ luồng theo dõi nhiều socket, xử lý khi socket sẵn sàng đọc hoặc ghi. Mô hình này phù hợp với nhiều kết nối đồng thời nhưng đòi hỏi quản lý trạng thái và luồng xử lý cẩn thận.

Số kết nối thực tế còn bị giới hạn bởi tài nguyên hệ thống và ứng dụng: file descriptor/socket handle, bộ nhớ cho bộ đệm, CPU, giới hạn tiến trình, cấu hình kernel, băng thông và khả năng xử lý yêu cầu. Vì vậy, một cổng có thể phục vụ nhiều kết nối, nhưng không có nghĩa số kết nối là vô hạn.

## 6. Cổng TCP và UDP là hai không gian riêng

Số cổng luôn gắn với giao thức vận chuyển. TCP port `8080` và UDP port `8080` là hai điểm cuối khác nhau. Một tiến trình có thể mở socket TCP và socket UDP cùng dùng số cổng `8080` trên cùng địa chỉ IP, vì hệ điều hành phân biệt chúng theo giao thức.

Điều này cũng giải thích vì sao chỉ biết “cổng 53 đang mở” là chưa đủ. Cần xác định đó là TCP hay UDP port 53. DNS thường dùng UDP cho truy vấn thông thường và có thể dùng TCP trong các tình huống cần thiết. Công cụ kiểm tra phải chỉ rõ giao thức muốn quan sát.

## 7. Quan sát socket lắng nghe và các kết nối đang hoạt động

### 7.1. Trên Linux với `ss`

Liệt kê các socket TCP đang lắng nghe:

```bash
sudo ss -ltnp
```

Trong đó:

- `-l`: chỉ hiển thị socket đang lắng nghe.
- `-t`: chọn TCP.
- `-n`: hiển thị địa chỉ và cổng dạng số, không phân giải tên.
- `-p`: hiển thị tiến trình sở hữu socket nếu có đủ quyền.

Liệt kê các kết nối TCP đã thiết lập:

```bash
sudo ss -tnp state established
```

Để tìm nhanh các dòng liên quan đến cổng `8080`, có thể lọc kết quả theo cổng hoặc xem các cột địa chỉ cục bộ và peer. Trong đầu ra của `ss`, socket lắng nghe thường có peer chưa xác định; các dòng `ESTAB` cho biết từng kết nối có địa chỉ và cổng peer cụ thể.

### 7.2. Trên Windows với `netstat` và PowerShell

```powershell
# Liệt kê socket TCP đang lắng nghe và PID
netstat -ano -p tcp

# Tìm các dòng có cổng 8080
netstat -ano -p tcp | findstr :8080

# Xem các kết nối gắn với cổng cục bộ 8080
Get-NetTCPConnection -LocalPort 8080 |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

Ví dụ đầu ra rút gọn có thể trông như sau:

```text
Proto  Local Address       Foreign Address       State         PID
TCP    0.0.0.0:8080        0.0.0.0:0              LISTENING     4240
TCP    192.0.2.10:8080     198.51.100.21:53001    ESTABLISHED   4240
TCP    192.0.2.10:8080     198.51.100.22:53001    ESTABLISHED   4240
```

Một dòng `LISTENING` cùng nhiều dòng `ESTABLISHED` có cùng cổng cục bộ `8080` là trạng thái bình thường của máy chủ TCP có nhiều client. PID giúp xác định tiến trình sở hữu socket; trên Windows có thể tra PID bằng Task Manager hoặc `Get-Process -Id 4240`.

## 8. Cách khoanh vùng khi client không kết nối được

Khi một dịch vụ không nhận được kết nối như mong đợi, hãy kiểm tra theo trình tự:

1. **Xác nhận đúng đích:** hostname phân giải ra địa chỉ IP nào, client đang dùng TCP hay UDP và cổng đích có đúng không.
2. **Kiểm tra socket lắng nghe:** dùng `ss -ltnp` hoặc `netstat -ano -p tcp` để xác nhận có tiến trình đang `LISTEN` trên địa chỉ/cổng cần thiết.
3. **Kiểm tra địa chỉ bind:** server có bind vào `127.0.0.1` trong khi client ở máy khác không? Dịch vụ có chỉ bind vào một địa chỉ IP khác với địa chỉ client đang truy cập không?
4. **Kiểm tra kết nối đã được chấp nhận:** xem các socket `ESTABLISHED`, log ứng dụng và hoạt động của vòng lặp `accept`.
5. **Kiểm tra tài nguyên:** xem ứng dụng có chạm giới hạn file descriptor, số luồng, bộ nhớ, backlog hoặc giới hạn kết nối không.
6. **Kiểm tra firewall và đường mạng:** nếu server đang lắng nghe nhưng client không hoàn tất bắt tay, dùng capture ở hai phía để xác định SYN hoặc SYN-ACK bị mất ở đâu.

Một vài tình huống thường gặp:

| Quan sát | Hướng kiểm tra |
|---|---|
| Không có dòng `LISTEN` trên cổng dự kiến | Dịch vụ chưa chạy, bind thất bại hoặc đang nghe ở cổng khác |
| Chỉ thấy `127.0.0.1:8080` | Dịch vụ chỉ nhận kết nối loopback; kiểm tra địa chỉ bind |
| Có `LISTEN` nhưng client không hoàn tất bắt tay | Kiểm tra firewall, định tuyến, NAT và địa chỉ đích |
| Có nhiều `ESTABLISHED` nhưng ứng dụng phản hồi chậm | Kiểm tra tải CPU, bộ nhớ, mô hình xử lý đồng thời, hàng đợi công việc và log |
| Kết nối mới thất bại khi tải tăng cao | Kiểm tra backlog, tốc độ `accept`, giới hạn socket/handle và tài nguyên hệ thống |

Đừng kết luận rằng cổng đã “bị chiếm” chỉ vì thấy nhiều kết nối `ESTABLISHED` cùng dùng cổng máy chủ. Đó là hoạt động bình thường: cổng lắng nghe là điểm tiếp nhận, còn mỗi kết nối được phân biệt bằng bộ bốn TCP.

## 9. Những nhầm lẫn thường gặp

- **“Một cổng chỉ cho phép một client.”** Một socket lắng nghe có thể tiếp nhận nhiều kết nối; mỗi kết nối có socket đã chấp nhận riêng.
- **“`accept` tạo một cổng máy chủ mới.”** `accept` trả về socket mới cho kết nối, thường vẫn dùng cùng địa chỉ và cổng cục bộ của dịch vụ.
- **“Cổng nguồn của client phải giống nhau.”** Client thường dùng cổng nguồn tạm thời khác nhau cho những kết nối đồng thời đến cùng server.
- **“`listen(backlog)` là số client tối đa.”** Backlog liên quan đến hàng đợi kết nối chờ được ứng dụng chấp nhận; tổng số kết nối còn phụ thuộc nhiều giới hạn khác.
- **“Có `LISTEN` nghĩa là ứng dụng chắc chắn xử lý được yêu cầu.”** Nó chỉ cho biết socket đang chờ kết nối. Ứng dụng vẫn có thể không gọi `accept` kịp hoặc xử lý yêu cầu bị lỗi.
- **“TCP port 8080 và UDP port 8080 là cùng một socket.”** Hai giao thức có không gian cổng riêng và được hệ điều hành phân biệt.

## 10. Ghi nhớ

Máy chủ TCP giữ một socket `LISTEN` tại địa chỉ và cổng dịch vụ. Mỗi khi client kết nối, `accept` trả về socket riêng để giao tiếp với client đó; socket lắng nghe tiếp tục nhận kết nối mới. Hệ điều hành phân biệt các kết nối bằng bộ bốn gồm IP nguồn, cổng nguồn, IP đích và cổng đích, nên nhiều kết nối có thể cùng dùng một cổng phía máy chủ.

Khi vận hành dịch vụ, hãy kiểm tra đồng thời địa chỉ bind, trạng thái `LISTEN`, các socket `ESTABLISHED`, tốc độ chấp nhận kết nối và tài nguyên xử lý. Những thông tin này giúp phân biệt lỗi cấu hình cổng với vấn đề về hàng đợi, firewall hoặc năng lực xử lý đồng thời của ứng dụng.
