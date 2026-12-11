# Không gian cổng TCP và UDP độc lập với nhau

Một số dịch vụ mạng dùng cùng một số cổng cho cả TCP lẫn UDP. Chẳng hạn, DNS thường nhận truy vấn trên cổng 53 qua UDP và cũng hỗ trợ TCP trên cổng 53; HTTP/3 dùng QUIC trên UDP cổng 443, trong khi HTTP/1.1 và HTTP/2 thường dùng TCP cổng 443 khi chạy HTTPS. Điều này hoạt động vì **không gian cổng TCP và không gian cổng UDP được phân biệt theo giao thức vận chuyển**.

Vì vậy, khi nói một dịch vụ chạy trên “cổng 443”, thông tin đó chưa đủ để xác định điểm cuối mạng. Cần biết cả giao thức vận chuyển, địa chỉ IP và cổng. `TCP/443` và `UDP/443` là hai điểm cuối khác nhau, có thể được xử lý bởi hai socket và thậm chí hai tiến trình khác nhau trên cùng một máy.

## 1. Cổng xác định ứng dụng ở tầng vận chuyển

IP định tuyến gói tin đến một máy. Khi gói tin đến nơi, hệ điều hành còn cần xác định dữ liệu thuộc về ứng dụng hoặc socket nào. TCP và UDP cung cấp số cổng nguồn và số cổng đích trong header để thực hiện việc phân phối này.

Mỗi trường cổng có độ dài 16 bit, nên có thể biểu diễn các giá trị từ 0 đến 65535. Số cổng không tự mang ý nghĩa toàn cục. Nó được diễn giải trong ngữ cảnh của giao thức vận chuyển và địa chỉ IP tại một đầu giao tiếp. Header IP cũng cho biết gói tin đang mang TCP hay UDP: IPv4 dùng trường Protocol, còn IPv6 dùng trường Next Header.

Một điểm cuối ở tầng vận chuyển thường được mô tả bằng bộ ba:

```text
giao thức vận chuyển + địa chỉ IP + số cổng
```

Ví dụ `TCP + 192.0.2.10 + 443` mô tả điểm cuối TCP cổng 443 trên máy có địa chỉ `192.0.2.10`. Điểm cuối `UDP + 192.0.2.10 + 443` là một điểm cuối khác dù IP và số cổng giống hệt nhau.

Để mô tả một luồng giao tiếp giữa hai máy, người ta thường dùng bộ năm giá trị (5-tuple):

1. Địa chỉ IP nguồn.
2. Cổng nguồn.
3. Địa chỉ IP đích.
4. Cổng đích.
5. Giao thức vận chuyển, chẳng hạn TCP hoặc UDP.

Giao thức là thành phần cần thiết của bộ định danh này. Nếu bỏ giao thức khỏi mô tả, `192.0.2.10:443` vẫn chưa cho biết gói tin thuộc TCP hay UDP.

## 2. Vì sao TCP/443 và UDP/443 có thể cùng tồn tại?

Hệ điều hành quản lý socket theo loại socket và giao thức. Socket TCP và socket UDP sử dụng các cơ chế vận chuyển khác nhau, vì thế việc một socket đã chiếm cổng TCP 443 không tự động chiếm cổng UDP 443.

Trên cùng một máy và cùng một địa chỉ IP, ứng dụng có thể bind một socket TCP vào cổng 9000, đồng thời bind một socket UDP khác vào chính cổng 9000. Hệ điều hành phân biệt hai socket dựa trên giao thức. Quy tắc xung đột cổng thường xảy ra giữa các socket cùng giao thức và cùng phạm vi địa chỉ; các tùy chọn như `SO_REUSEADDR` hoặc `SO_REUSEPORT` có thể thay đổi cách chia sẻ cổng trong những trường hợp cụ thể.

Ví dụ sau minh họa việc tạo hai socket riêng biệt trên cùng số cổng bằng Python:

```python
import socket

port = 9000

tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
tcp_socket.bind(("0.0.0.0", port))
tcp_socket.listen()

udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp_socket.bind(("0.0.0.0", port))
```

`SOCK_STREAM` ở đây tạo socket TCP; `SOCK_DGRAM` tạo socket UDP. Hai socket có cùng địa chỉ bind wildcard `0.0.0.0` và cùng số cổng, nhưng chúng nhận hai loại lưu lượng khác nhau. Ví dụ chỉ minh họa thao tác bind; một máy chủ thực tế còn phải xử lý dữ liệu đến trên từng socket.

Điều đó cũng có nghĩa là một tiến trình đang `listen` trên TCP/9000 không tự động nhận được datagram gửi đến UDP/9000. Muốn phục vụ cả hai giao thức, chương trình phải tạo và xử lý socket cho từng giao thức.

## 3. Cùng số cổng không có nghĩa là cùng một dịch vụ

Số cổng thường được dùng theo quy ước để khách hàng biết nơi gửi yêu cầu. Tuy nhiên, cổng chỉ là một phần của địa chỉ dịch vụ; nó không xác nhận ứng dụng thực tế đang chạy hay giao thức ứng dụng nào được hỗ trợ.

| Điểm cuối | Ví dụ sử dụng | Ý nghĩa |
|---|---|---|
| UDP/53 | Truy vấn DNS thông thường | Gửi truy vấn và nhận phản hồi DNS bằng datagram UDP |
| TCP/53 | DNS cần trao đổi qua kết nối TCP | Dùng khi truyền vùng DNS hoặc trong các trường hợp DNS cần TCP |
| TCP/443 | HTTPS phổ biến với HTTP/1.1 hoặc HTTP/2 | TLS thường chạy trên kết nối TCP |
| UDP/443 | HTTP/3 qua QUIC | QUIC chạy trên UDP và tự cung cấp các cơ chế vận chuyển cần thiết |

Ví dụ, việc máy chủ có TCP/443 đang hoạt động không chứng minh rằng máy chủ đã bật HTTP/3 trên UDP/443. Tương tự, mở UDP/443 trong tường lửa không tự làm cho ứng dụng hỗ trợ QUIC. Dịch vụ phải bind socket phù hợp, cấu hình giao thức ứng dụng và xử lý lưu lượng đó.

DNS là ví dụ rõ về việc một dịch vụ ứng dụng sử dụng cả TCP và UDP cùng số cổng. Truy vấn DNS thông thường thường dùng UDP để tránh chi phí thiết lập kết nối. TCP vẫn cần thiết cho các tình huống như truyền vùng (zone transfer) và các trường hợp giao thức yêu cầu hoặc chuyển sang TCP. Do đó, chỉ cho phép UDP/53 có thể khiến một số hoạt động DNS không thực hiện được.

## 4. Số cổng được đăng ký theo giao thức

Không gian số cổng của TCP và UDP đều có giá trị 0–65535, nhưng việc đăng ký dịch vụ gắn với giao thức vận chuyển. IANA duy trì sổ đăng ký số cổng dịch vụ, trong đó một mục được xem xét cùng giao thức tương ứng. Một tên dịch vụ hoặc số cổng được đăng ký cho TCP không mặc nhiên có cùng ý nghĩa hay được đăng ký cho UDP.

Các nhóm cổng thường được mô tả như sau:

| Phạm vi | Tên thường dùng | Mục đích |
|---|---|---|
| 0–1023 | System / Well-Known Ports | Các dịch vụ phổ biến, có quy ước rộng rãi |
| 1024–49151 | User / Registered Ports | Dịch vụ được đăng ký để sử dụng bởi ứng dụng |
| 49152–65535 | Dynamic / Private Ports | Thường dành cho sử dụng động hoặc riêng tư |

Cổng 0 được dành riêng và không dùng như một cổng dịch vụ thông thường. Trong API socket, ứng dụng có thể bind vào cổng 0 để yêu cầu hệ điều hành tự chọn một cổng nguồn tạm thời còn trống. Dải cổng tạm thời thực tế do hệ điều hành cấu hình và có thể khác với dải Dynamic/Private trong phân loại của IANA.

Máy khách thường dùng cổng nguồn tạm thời khi mở kết nối, còn máy chủ thường nhận yêu cầu tại cổng dịch vụ đã biết. Việc chọn cổng nguồn cũng được xét theo giao thức; TCP và UDP có thể sử dụng cùng một con số cổng nguồn mà không làm chúng trở thành cùng một luồng.

## 5. Tường lửa, NAT và quy tắc mạng phải xét giao thức

Do TCP và UDP có không gian cổng độc lập, quy tắc mạng cũng cần chỉ rõ giao thức. Một quy tắc cho phép TCP đích cổng 443 không đồng nghĩa với việc cho phép UDP đích cổng 443.

Điều này áp dụng cho tường lửa trên máy, tường lửa mạng, bộ định tuyến, NAT và security group trên nền tảng đám mây. Khi tạo quy tắc, cần kiểm tra tối thiểu:

- Giao thức: TCP hay UDP.
- Địa chỉ IP nguồn và đích, nếu quy tắc giới hạn địa chỉ.
- Cổng nguồn hoặc cổng đích được áp dụng.
- Chiều lưu lượng và trạng thái kết nối mà thiết bị tường lửa theo dõi.

NAT cũng duy trì ánh xạ theo giao thức. Một ánh xạ cho TCP/5000 không tự động tạo ánh xạ cho UDP/5000. Khi ứng dụng dùng cả TCP lẫn UDP, cấu hình NAT và firewall phải đáp ứng cả hai loại lưu lượng. Nếu chỉ mở một giao thức, triệu chứng có thể là một phần chức năng hoạt động trong khi phần còn lại thất bại.

## 6. Kiểm tra riêng từng không gian cổng

Khi kiểm tra một dịch vụ, hãy luôn ghi rõ giao thức. Câu hỏi “cổng 53 có mở không?” còn thiếu thông tin; nên hỏi “TCP/53 có nhận kết nối không?” hoặc “UDP/53 có nhận và phản hồi datagram không?”.

### Trên Linux

Lệnh sau liệt kê socket đang lắng nghe hoặc đang được bind, kèm giao thức và tiến trình khi có đủ quyền:

```bash
sudo ss -lntup
```

Các tùy chọn chính gồm `-l` (socket đang lắng nghe hoặc được bind), `-n` (hiển thị số), `-t` (TCP), `-u` (UDP) và `-p` (tiến trình). Để tập trung vào cổng 443, có thể dùng:

```bash
sudo ss -lntp 'sport = :443'
sudo ss -lnup 'sport = :443'
```

Hai lệnh tách riêng TCP và UDP để dễ đối chiếu. Với UDP, trạng thái socket không giống trạng thái `LISTEN` của TCP; socket UDP thường được bind vào cổng để nhận datagram.

### Trên Windows

PowerShell có các lệnh riêng cho TCP và UDP:

```powershell
Get-NetTCPConnection -State Listen |
    Where-Object LocalPort -eq 443

Get-NetUDPEndpoint -LocalPort 443
```

`Get-NetTCPConnection` hiển thị kết nối TCP và trạng thái của chúng. `Get-NetUDPEndpoint` liệt kê các endpoint UDP đã bind. Có thể dùng `netstat -ano -p tcp` và `netstat -ano -p udp` để xem riêng từng giao thức; cột PID giúp liên hệ socket với tiến trình.

### Khi kiểm tra từ máy khác

Với TCP, phép thử kết nối có thể quan sát việc bắt tay TCP:

```bash
nmap -sT -p 443 example.com
```

Với UDP, có thể dùng:

```bash
nmap -sU -p 443 example.com
```

Diễn giải kết quả UDP cần thận trọng. Nhiều dịch vụ UDP không trả lời với dữ liệu thăm dò không hợp lệ; thiết bị lọc cũng có thể loại bỏ gói mà không gửi thông báo. Vì thế, công cụ có thể báo `open|filtered`, nghĩa là chưa phân biệt được cổng đang mở nhưng im lặng hay gói tin đã bị lọc. Không thể suy ra trạng thái UDP chỉ từ việc không nhận được phản hồi.

Trong Wireshark, dùng bộ lọc `tcp.port == 443` và `udp.port == 443` để quan sát riêng hai giao thức. Có thể ghép điều kiện, ví dụ `tcp.port == 53 || udp.port == 53`, để so sánh lưu lượng DNS trên cả hai. Khi phân tích, kiểm tra địa chỉ nguồn/đích, cổng, giao thức và nội dung gói tin thay vì chỉ nhìn vào con số cổng.

## 7. Những nhầm lẫn thường gặp

**“Cổng 443 đã mở” có nghĩa là HTTPS hoạt động.** Chưa chắc. Cần xác định đó là TCP/443 hay UDP/443, có tiến trình phù hợp đang bind hay không, firewall có cho phép lưu lượng và ứng dụng có thực sự phục vụ HTTPS hoặc HTTP/3 hay không.

**Một tiến trình chiếm TCP/9000 thì không thể có ai dùng UDP/9000.** Không đúng. Hai socket thuộc hai giao thức khác nhau có thể bind cùng số cổng trên cùng địa chỉ IP. Xung đột cần xét cả giao thức và phạm vi địa chỉ.

**TCP và UDP có cùng số cổng thì dữ liệu sẽ đến cùng một socket.** Không đúng. Hệ điều hành phân loại gói tin theo giao thức trước khi phân phối đến socket phù hợp. TCP/53 được xử lý bởi socket TCP; UDP/53 được xử lý bởi socket UDP.

**UDP không có trạng thái `LISTEN` nên không thể kiểm tra cổng UDP.** Không đúng. Có thể kiểm tra socket UDP đã bind bằng `ss`, `Get-NetUDPEndpoint` hoặc công cụ tương đương. Tuy nhiên, việc socket đã bind không chứng minh ứng dụng sẽ phản hồi mọi datagram nhận được.

**Chỉ cần kiểm tra số cổng, không cần kiểm tra giao thức.** Không đúng. Cấu hình ứng dụng, firewall, NAT, công cụ kiểm tra và bản bắt gói đều phải phân biệt TCP với UDP. Ghi đầy đủ dạng `TCP/443` hoặc `UDP/443` giúp tránh chẩn đoán sai.

## 8. Cách ghi nhận và chẩn đoán chính xác

Khi ghi tài liệu vận hành hoặc báo cáo sự cố, hãy ghi điểm cuối theo định dạng có giao thức, chẳng hạn `TCP 192.0.2.10:443` hoặc `UDP 192.0.2.10:443`. Khi kiểm tra một dịch vụ dùng cả hai giao thức, thực hiện phép kiểm tra và xem log riêng cho từng socket. Sau đó đối chiếu với firewall, NAT và bản bắt gói để xác định gói tin có đến đúng endpoint hay không.

Hãy nhớ rằng số cổng là một phần của định danh tầng vận chuyển. TCP và UDP có các không gian cổng độc lập; cùng một số cổng có thể đại diện cho hai endpoint riêng biệt, với socket, hành vi và quy tắc mạng khác nhau. Chỉ khi xác định đủ giao thức, địa chỉ IP và số cổng, ta mới mô tả chính xác dịch vụ đang được kiểm tra.
