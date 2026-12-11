# Phân biệt nhiều TIME-WAIT với rò rỉ CLOSE-WAIT

Khi kiểm tra máy chủ TCP, bạn có thể thấy hàng nghìn socket ở trạng thái `TIME-WAIT` hoặc một nhóm socket `CLOSE-WAIT` tồn tại rất lâu. Hai trạng thái này đều xuất hiện trong giai đoạn đóng kết nối, nhưng ý nghĩa vận hành rất khác nhau.

`TIME-WAIT` thường là trạng thái bình thường ở phía chủ động đóng kết nối. Kernel giữ trạng thái này trong một khoảng thời gian để xử lý segment cũ còn trên mạng và có thể gửi lại ACK cuối nếu FIN bị truyền lại. Nhiều `TIME-WAIT` có thể phản ánh ứng dụng tạo và đóng nhiều kết nối ngắn.

`CLOSE-WAIT` xuất hiện sau khi máy cục bộ nhận FIN từ peer. TCP đã báo cho ứng dụng biết peer kết thúc chiều gửi, nhưng ứng dụng cục bộ chưa đóng socket hoặc vẫn còn tham chiếu giữ socket. Nếu `CLOSE-WAIT` tăng liên tục và tồn tại lâu, đây thường là dấu hiệu cần điều tra đường xử lý EOF, lỗi hoặc cleanup trong ứng dụng.

Sau bài học, bạn có thể:

- Giải thích điều kiện chuyển vào `TIME-WAIT` và `CLOSE-WAIT`.
- Phân biệt trạng thái TCP còn trong kernel với file descriptor/handle do tiến trình giữ.
- Nhận biết vì sao nhiều `TIME-WAIT` không tự động đồng nghĩa rò rỉ socket.
- Khoanh vùng nguyên nhân khiến socket bị giữ ở `CLOSE-WAIT`.
- Dùng `ss`, `lsof`, `netstat`, PowerShell và Wireshark để tìm tiến trình và quan sát FIN/ACK.
- Chọn cách khắc phục dựa trên bằng chứng thay vì tùy tiện giảm timeout hoặc khởi động lại dịch vụ.

## 1. Hai trạng thái, hai ý nghĩa

TCP là giao thức hai chiều. Mỗi đầu cuối có thể kết thúc chiều gửi của mình độc lập với chiều gửi của peer. Khi một đầu cuối gửi FIN, nó báo rằng không còn dữ liệu cần gửi theo chiều đó. Peer xác nhận FIN bằng ACK và khi ứng dụng đọc hết dữ liệu đã nhận, thao tác đọc thường trả về EOF.

Hai trạng thái cần phân biệt:

| Trạng thái | Điều gì đã xảy ra? | Điều gì còn chờ? |
|---|---|---|
| `TIME-WAIT` | Máy cục bộ đã hoàn tất bước đóng cuối và đang giữ trạng thái TCP sau khi chủ động đóng | Hết thời gian chờ để xử lý segment cũ và FIN retransmission |
| `CLOSE-WAIT` | Máy cục bộ đã nhận FIN từ peer và ACK FIN đó | Ứng dụng cục bộ cần kết thúc chiều gửi/đóng socket khi đã xử lý xong |

`TIME-WAIT` thường là kết quả của một kết nối đã được đóng đúng quy trình. `CLOSE-WAIT` kéo dài thường cho thấy ứng dụng chưa phản ứng hoàn tất với việc peer đóng chiều gửi.

## 2. Đường đi đến TIME-WAIT

Trong quy trình đóng thông thường, phía chủ động đóng gửi FIN trước. Sau khi FIN được ACK và nhận FIN từ peer, nó gửi ACK cuối rồi vào `TIME-WAIT`.

```mermaid
sequenceDiagram
    participant A as Đầu chủ động đóng
    participant B as Peer
    A->>B: FIN
    B->>A: ACK
    Note over B: B có thể vẫn gửi dữ liệu
    B->>A: FIN
    A->>B: ACK cuối
    Note over A: TIME-WAIT
```

Đầu chủ động đóng thường đi qua các trạng thái:

```text
ESTABLISHED
    |
    | gửi FIN
    v
FIN-WAIT-1
    |
    | FIN được ACK
    v
FIN-WAIT-2
    |
    | nhận FIN từ peer, gửi ACK cuối
    v
TIME-WAIT
    |
    | hết thời gian chờ
    v
CLOSED
```

`TIME-WAIT` có hai mục tiêu quan trọng:

1. **Cho segment cũ hết thời gian lưu thông:** TCP tránh để segment trễ của một kết nối cũ bị nhầm với dữ liệu thuộc một kết nối mới dùng lại cùng bộ bốn địa chỉ/cổng.
2. **Có thể xác nhận lại FIN cuối:** nếu ACK cuối bị mất và peer truyền lại FIN, đầu ở `TIME-WAIT` còn trạng thái để gửi lại ACK.

Theo mô hình TCP truyền thống, thời gian chờ thường được mô tả là 2 MSL (Maximum Segment Lifetime). Thời gian thực tế và cách hiển thị phụ thuộc TCP stack và hệ điều hành. Ứng dụng không nên giả định một con số cố định cho mọi máy.

### 2.1. Vì sao TIME-WAIT thường không phải rò rỉ file descriptor?

Sau khi ứng dụng đóng socket, file descriptor hoặc socket handle của tiến trình có thể đã được giải phóng. Kernel vẫn giữ một cấu trúc trạng thái TCP trong `TIME-WAIT` cho đến khi hết thời gian cần thiết. Do đó, socket `TIME-WAIT` không nhất thiết còn là một descriptor mà ứng dụng có thể đọc/ghi.

Nếu dịch vụ tạo kết nối ngắn liên tục và là phía chủ động đóng, số lượng `TIME-WAIT` có thể cao. Đây có thể là tải bình thường. Hãy kiểm tra tốc độ kết nối mới, số peer, cổng nguồn tạm thời và tài nguyên thực tế trước khi kết luận có leak.

## 3. Đường đi đến CLOSE-WAIT

`CLOSE-WAIT` xuất hiện ở phía nhận FIN. Khi peer gửi FIN, TCP của máy cục bộ xác nhận FIN và báo EOF cho ứng dụng khi dữ liệu đã nhận được đọc hết. Kết nối vẫn có thể gửi dữ liệu theo chiều ngược lại, vì FIN chỉ kết thúc chiều gửi của peer.

```mermaid
sequenceDiagram
    participant P as Peer
    participant A as Ứng dụng cục bộ / TCP
    P->>A: FIN
    A->>P: ACK
    Note over A: TCP chuyển CLOSE-WAIT
    Note over A: Ứng dụng đọc dữ liệu còn lại và nhận EOF
    A->>P: FIN khi ứng dụng đóng chiều gửi/socket
    P->>A: ACK
```

Ở phía cục bộ, trạng thái thường chuyển từ `ESTABLISHED` sang `CLOSE-WAIT`. Khi ứng dụng gọi `close()` hoặc hoàn tất shutdown phù hợp, TCP phát FIN và chuyển tiếp sang `LAST-ACK`. Sau khi FIN được xác nhận, trạng thái kết nối kết thúc.

Điều quan trọng là kernel không thể tự quyết định thời điểm ứng dụng đã xử lý xong giao thức. Ứng dụng có thể cần đọc dữ liệu cuối, ghi log, hoàn tất công việc hoặc gửi phản hồi trước khi đóng. Nếu code quên đóng socket, giữ socket trong một cấu trúc lâu dài hoặc bị kẹt trong xử lý, `CLOSE-WAIT` có thể tồn tại lâu.

## 4. Vì sao nhiều CLOSE-WAIT là dấu hiệu đáng điều tra?

Một socket `CLOSE-WAIT` trong thời gian ngắn có thể hoàn toàn hợp lệ. Ứng dụng cần một khoảng thời gian để đọc hết dữ liệu, xử lý EOF và kết thúc chiều gửi. Vấn đề xuất hiện khi số lượng tăng dần, tuổi socket dài hoặc tiến trình sở hữu socket không giải phóng chúng.

Nguyên nhân thường gặp:

- **Không xử lý EOF:** vòng lặp `recv()` không nhận biết dữ liệu rỗng (EOF) hoặc không chuyển sang nhánh đóng socket.
- **Thiếu cleanup khi có exception:** code xử lý lỗi thoát khỏi hàm mà không chạy `finally`, context manager hoặc cơ chế RAII tương đương.
- **Socket bị giữ trong pool hoặc collection:** kết nối đã kết thúc từ peer nhưng ứng dụng vẫn giữ tham chiếu và không loại bỏ socket khỏi pool.
- **Worker bị kẹt:** luồng xử lý đang chờ I/O, khóa, hàng đợi hoặc tác vụ khác nên chưa chạy đến bước đóng.
- **Quản lý quyền sở hữu không rõ:** nhiều thành phần cùng dùng socket nhưng không có thành phần chịu trách nhiệm cuối cùng.
- **Descriptor được nhân bản hoặc kế thừa:** một tiến trình/worker khác còn giữ tham chiếu đến cùng socket, nên đóng một descriptor chưa làm socket kernel được giải phóng.

Khi `CLOSE-WAIT` tích lũy, số socket/descriptor tăng có thể dẫn đến cạn file descriptor, socket handle, bộ nhớ và tài nguyên liên quan. Ứng dụng cũng có thể tiếp tục nhận kết nối mới nhưng giảm khả năng phục vụ do tài nguyên bị giữ lại.

## 5. So sánh trong tình huống vận hành

| Quan sát | TIME-WAIT | CLOSE-WAIT |
|---|---|---|
| Ai gửi FIN trước? | Thường là đầu cục bộ chủ động đóng | Peer đã gửi FIN đến đầu cục bộ |
| Ứng dụng cục bộ đã gọi close? | Thường đã đóng tham chiếu ứng dụng | Thường chưa đóng socket hoặc còn tham chiếu |
| Còn descriptor của ứng dụng? | Thường không còn descriptor gắn với socket TCP đó | Thường còn socket gắn với tiến trình/descriptor |
| Có thể là bình thường? | Có, rất thường gặp với kết nối ngắn | Có thể trong thời gian cleanup ngắn |
| Khi nào đáng lo? | Khi số lượng gây áp lực cổng/tài nguyên hoặc bất thường so với tải | Khi socket tồn tại lâu, tăng dần hoặc tập trung ở tiến trình cụ thể |
| Hướng điều tra | Tốc độ tạo/đóng kết nối, tái sử dụng kết nối, phân bố client/server | Xử lý EOF, exception, worker, pool và tham chiếu socket |

Đừng dùng cùng một cách xử lý cho cả hai trạng thái. Khởi động lại ứng dụng có thể làm biến mất các socket `CLOSE-WAIT` thuộc tiến trình đó nhưng chỉ che lỗi cleanup; nó không giải quyết lý do code giữ socket. Với `TIME-WAIT`, khởi động lại ứng dụng thường không xóa trạng thái kernel đang chờ hết thời gian.

## 6. Ví dụ: dịch vụ API có nhiều TIME-WAIT

Một client gọi API bằng cách mở kết nối TCP mới cho từng yêu cầu, gửi một request nhỏ, nhận response rồi chủ động đóng kết nối. Khi có nhiều client, máy chủ hoặc client có thể hiển thị nhiều socket `TIME-WAIT`.

Điều tra nên xem:

1. Số kết nối mới mỗi giây và tỷ lệ kết nối được tái sử dụng.
2. Máy nào là phía chủ động đóng và vì sao.
3. Số lượng `TIME-WAIT` thay đổi thế nào theo tải và sau khi tải giảm.
4. Có cạn cổng nguồn tạm thời, lỗi bind hoặc lỗi mở kết nối mới không.
5. Có thể dùng keep-alive/connection pooling ở tầng ứng dụng để giảm việc tạo kết nối liên tục không.

Nếu số lượng `TIME-WAIT` tăng khi tải tăng rồi giảm theo thời gian, trong khi số descriptor mở và bộ nhớ ổn định, đây có thể là hành vi bình thường. Nếu gặp lỗi cạn cổng nguồn hoặc giới hạn tài nguyên, cần phân tích kiến trúc kết nối và giới hạn hệ thống cụ thể thay vì chỉ cố xóa trạng thái `TIME-WAIT`.

## 7. Ví dụ: server có nhiều CLOSE-WAIT

Một server nhận dữ liệu từ client. Client gửi FIN khi hoàn tất request. Server ACK FIN, nhưng code xử lý request chờ một tác vụ nền bị treo và không đóng socket. Khi nhiều client ngắt kết nối, các socket của server tích lũy ở `CLOSE-WAIT`.

Quy trình điều tra:

1. Lọc `CLOSE-WAIT` theo PID để xác định tiến trình sở hữu.
2. Kiểm tra tuổi socket và số lượng có tăng liên tục không.
3. Dùng log hoặc profiling để tìm worker đang xử lý kết nối.
4. Kiểm tra mọi nhánh `recv()` có xử lý EOF và mọi nhánh exception có đóng socket không.
5. Kiểm tra pool, queue và descriptor được chia sẻ giữa các worker.
6. Sửa cleanup rồi đo lại số lượng `CLOSE-WAIT` và descriptor theo thời gian.

Mã giả của vòng đọc cần có nhánh xử lý EOF và cleanup:

```python
def handle_connection(sock):
    try:
        while True:
            data = sock.recv(4096)
            if data == b"":
                # Peer đã kết thúc chiều gửi.
                # Xử lý dữ liệu đã nhận và thoát vòng đọc.
                break
            process(data)
    except OSError as error:
        log_io_error(error)
    finally:
        sock.close()
```

Đây là ví dụ rút gọn. Nếu giao thức cần gửi phản hồi sau EOF, ứng dụng có thể cần `shutdown(SHUT_WR)` hoặc gửi dữ liệu cuối trước khi `close()`. Điểm chính là mọi nhánh thoát đều phải giải phóng socket theo đúng giao thức.

## 8. Chẩn đoán trên Linux

### 8.1. Đếm trạng thái bằng ss

Xem tổng quan các socket TCP:

```bash
ss -tan
```

Đếm riêng hai trạng thái:

```bash
ss -tan state time-wait | wc -l
ss -tan state close-wait | wc -l
```

Liệt kê `CLOSE-WAIT` cùng tiến trình sở hữu:

```bash
sudo ss -tanp state close-wait
```

`ss` hiển thị trạng thái TCP hiện tại. Số dòng có thể bao gồm dòng tiêu đề tùy cách gọi; khi so sánh theo thời gian, hãy dùng cùng một lệnh và cùng điều kiện lọc.

### 8.2. Tìm tiến trình giữ socket bằng lsof

```bash
# Tìm socket TCP và tiến trình liên quan
sudo lsof -nP -iTCP

# Tập trung vào cổng dịch vụ ví dụ 8080
sudo lsof -nP -iTCP:8080
```

Kết hợp PID từ `ss` hoặc `lsof` với công cụ giám sát tiến trình và log ứng dụng. Nếu cần xem descriptor cụ thể trên Linux, có thể kiểm tra thư mục `/proc/<pid>/fd` với quyền phù hợp. Không đóng descriptor trực tiếp từ một tiến trình khác như một biện pháp sửa chữa thông thường; hãy xử lý quyền sở hữu trong ứng dụng.

### 8.3. Quan sát xu hướng

Chạy lệnh đếm theo chu kỳ ngắn trong lúc tái hiện sự cố:

```bash
watch -n 2 'ss -tan state time-wait | wc -l; ss -tan state close-wait | wc -l'
```

So sánh số lượng với tốc độ request, số tiến trình, file descriptor đang mở và thời điểm peer đóng. Một ảnh chụp đơn lẻ khó phân biệt tải bình thường với leak; xu hướng theo thời gian hữu ích hơn.

## 9. Chẩn đoán trên Windows

Liệt kê kết nối TCP và trạng thái:

```powershell
Get-NetTCPConnection |
    Group-Object State |
    Sort-Object Count -Descending |
    Format-Table Name, Count
```

Lọc `CLOSE-WAIT` và xem PID:

```powershell
Get-NetTCPConnection -State CloseWait |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
```

Lọc `TIME-WAIT`:

```powershell
Get-NetTCPConnection -State TimeWait |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State
```

Tra tiến trình từ PID:

```powershell
Get-Process -Id 4240
```

Hoặc dùng `netstat`:

```powershell
netstat -ano -p tcp
netstat -ano -p tcp | findstr CLOSE_WAIT
netstat -ano -p tcp | findstr TIME_WAIT
```

Thay PID minh họa bằng PID thực tế. Trên Windows, tên trạng thái trong đầu ra thường hiển thị `CLOSE_WAIT` và `TIME_WAIT` với dấu gạch dưới.

## 10. Xác nhận FIN và ACK bằng Wireshark

Khi đã xác định một kết nối đáng chú ý, bắt gói ở client hoặc server rồi lọc:

```text
tcp.flags.fin == 1
tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.stream == 0
```

Trong một TCP stream cụ thể, kiểm tra:

- Đầu nào phát FIN trước.
- FIN có được ACK hay không.
- Đầu còn lại có tiếp tục gửi dữ liệu sau khi nhận FIN không.
- FIN từ chiều ngược lại có xuất hiện không.
- Có RST, retransmission hoặc khoảng chờ bất thường không.

Nếu máy cục bộ nhận FIN và ACK nhưng ứng dụng vẫn giữ socket, trạng thái `CLOSE-WAIT` sẽ phù hợp với việc chưa đóng phía cục bộ. Nếu máy cục bộ gửi FIN, hoàn tất đóng rồi giữ `TIME-WAIT`, đó thường là quá trình đóng chủ động bình thường.

Capture một phía có thể không quan sát được toàn bộ trao đổi do gói bị mất, NAT, offload hoặc điểm bắt không nằm trên đường đi. Khi cần, so sánh capture hai đầu với trạng thái socket và log ứng dụng.

## 11. Những biện pháp xử lý nên cân nhắc

### Khi TIME-WAIT nhiều

- Xác định phía nào chủ động đóng và liệu hành vi đó có phù hợp thiết kế ứng dụng không.
- Cân nhắc HTTP keep-alive, connection pooling hoặc tái sử dụng kết nối nếu giao thức cho phép.
- Theo dõi cổng nguồn tạm thời, lỗi mở kết nối và tài nguyên kernel.
- Đo số lượng `TIME-WAIT` cùng tải thực tế trước khi thay đổi cấu hình TCP.
- Kiểm tra tài liệu hệ điều hành trước khi cân nhắc các tùy chọn tái sử dụng TIME-WAIT; hành vi và rủi ro phụ thuộc phiên bản và ngữ cảnh kết nối.

Không nên cố xóa hàng loạt `TIME-WAIT` hoặc giảm thời gian chờ một cách tùy tiện. Trạng thái này bảo vệ tính đúng đắn của TCP trước segment cũ và hỗ trợ xác nhận FIN cuối.

### Khi CLOSE-WAIT nhiều

- Sửa nhánh đọc dữ liệu để xử lý EOF đúng cách.
- Đảm bảo cleanup chạy khi exception, timeout, hủy tác vụ và shutdown.
- Xác định và đóng các tham chiếu socket không còn sử dụng trong pool hoặc worker.
- Kiểm tra descriptor được kế thừa hoặc nhân bản giữa tiến trình.
- Đặt deadline cho worker và thao tác I/O để tránh giữ socket vô hạn.
- Thêm log cho sự kiện peer đóng, cleanup bắt đầu và cleanup hoàn tất.

Khởi động lại tiến trình có thể tạm thời giải phóng socket do tiến trình giữ, nhưng cần sửa nguyên nhân trong code hoặc vòng đời worker để lỗi không tái diễn.

## 12. Quy trình phân biệt nhanh

Khi thấy số lượng socket đóng tăng cao:

1. **Đếm theo trạng thái:** tách `TIME-WAIT` và `CLOSE-WAIT`, theo dõi xu hướng thay vì chỉ lấy một thời điểm.
2. **Xác định chủ sở hữu:** tìm PID/tiến trình cho `CLOSE-WAIT`; nhớ rằng `TIME-WAIT` thường không còn descriptor ứng dụng.
3. **Xác định chiều FIN:** dùng capture để biết đầu nào đóng trước và FIN đã được xác nhận chưa.
4. **Đối chiếu tải:** so sánh số kết nối mới, request/giây, kết nối tái sử dụng và số worker.
5. **Kiểm tra tài nguyên:** theo dõi file descriptor/handle, bộ nhớ, cổng nguồn tạm thời và lỗi mở socket.
6. **Sửa theo trạng thái:** tối ưu vòng đời kết nối nếu TIME-WAIT tăng theo tải; sửa cleanup ứng dụng nếu CLOSE-WAIT tồn tại lâu.
7. **Xác minh sau sửa:** đo lại trạng thái, descriptor, độ trễ và tỷ lệ lỗi dưới cùng điều kiện tải.

## 13. Những nhầm lẫn thường gặp

- **“Nhiều TIME-WAIT luôn là socket leak.”** TIME-WAIT thường là trạng thái kernel hợp lệ sau khi ứng dụng đã đóng socket.
- **“CLOSE-WAIT nghĩa là peer chưa đóng.”** Peer đã gửi FIN; máy cục bộ đang chờ ứng dụng xử lý và đóng chiều còn lại.
- **“TIME-WAIT và CLOSE-WAIT có thể xử lý giống nhau.”** TIME-WAIT liên quan đến bảo vệ TCP sau khi chủ động đóng; CLOSE-WAIT thường cần điều tra cleanup phía ứng dụng.
- **“Restart service là cách sửa lâu dài.”** Restart có thể giải phóng tài nguyên tạm thời nhưng không sửa đường code làm socket bị giữ.
- **“Có thể tắt TIME-WAIT để giải phóng cổng ngay.”** Làm vậy có thể ảnh hưởng xử lý segment cũ và tính đúng đắn của kết nối mới.
- **“CLOSE-WAIT xuất hiện là chắc chắn có bug.”** Một socket có thể ở trạng thái này trong thời gian ứng dụng đang xử lý EOF hợp lệ; cần xem tuổi và xu hướng.

## 14. Ghi nhớ

`TIME-WAIT` thường thuộc về phía chủ động đóng kết nối và được kernel giữ sau khi ứng dụng đã đóng tham chiếu. Nó giúp segment cũ hết thời gian lưu thông và cho phép gửi lại ACK nếu FIN cuối được truyền lại. Nhiều `TIME-WAIT` có thể là hệ quả bình thường của nhiều kết nối ngắn.

`CLOSE-WAIT` xuất hiện khi máy cục bộ nhận FIN từ peer nhưng ứng dụng chưa đóng socket hoặc vẫn còn tham chiếu. Nếu trạng thái này tích lũy và tồn tại lâu, hãy tìm PID, kiểm tra EOF/exception/cleanup và xem xét descriptor được chia sẻ. Dùng `ss`, `lsof`, PowerShell, Wireshark và log để xác định nguyên nhân trước khi điều chỉnh cấu hình TCP.
