# Sơ đồ trạng thái và cách đọc chuyển trạng thái

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao TCP duy trì trạng thái riêng ở mỗi endpoint.
- Nhận diện các trạng thái chính từ CLOSED đến LISTEN, SYN_SENT, SYN_RECEIVED, ESTABLISHED và các trạng thái đóng kết nối.
- Đọc sơ đồ chuyển trạng thái theo sự kiện như nhận SYN, ACK, FIN, RST hoặc hết thời gian chờ.
- Phân biệt trạng thái bình thường với dấu hiệu có thể cần điều tra như SYN_SENT, CLOSE_WAIT hoặc FIN_WAIT_2 kéo dài.
- Kết hợp trạng thái socket với packet capture để chẩn đoán kết nối TCP.

## 1. Trạng thái TCP mô tả điều gì?

TCP là giao thức hướng kết nối. Hai endpoint phải ghi nhớ tiến trình thiết lập, truyền dữ liệu và đóng kết nối để xử lý đúng sequence number, acknowledgment, retransmission và các cờ điều khiển. Máy trạng thái TCP (TCP state machine) mô tả cách endpoint thay đổi trạng thái khi ứng dụng hoặc mạng tạo ra một sự kiện.

Một điểm quan trọng: **trạng thái được lưu riêng ở mỗi đầu kết nối**. Trạng thái của máy khách không phải lúc nào cũng giống trạng thái của máy chủ. Ví dụ, sau khi máy khách gửi FIN và máy chủ nhận FIN, máy khách có thể ở FIN_WAIT_1 trong khi máy chủ ở CLOSE_WAIT. Cả hai trạng thái đều hợp lệ vì mỗi bên đang nhìn kết nối từ góc độ cục bộ của mình.

Trạng thái giúp TCP biết cần phản hồi như thế nào khi nhận segment. Chẳng hạn, một SYN đến socket đang LISTEN có thể tạo kết nối mới; một FIN đến socket ESTABLISHED báo rằng peer đã kết thúc chiều gửi; một RST hợp lệ có thể hủy trạng thái kết nối.

## 2. Các trạng thái TCP chính

| Trạng thái | Ý nghĩa ở endpoint cục bộ | Tình huống thường gặp |
|---|---|---|
| CLOSED | Không có TCP control block hoạt động cho kết nối này. | Chưa mở socket kết nối hoặc kết nối đã kết thúc. |
| LISTEN | Socket máy chủ đang chờ kết nối đến trên một địa chỉ/cổng. | Dịch vụ đang lắng nghe TCP. |
| SYN_SENT | Endpoint đã chủ động gửi SYN và đang chờ phản hồi. | Máy khách bắt đầu mở kết nối. |
| SYN_RECEIVED (SYN_RCVD) | Đã nhận SYN và đã gửi SYN-ACK; đang chờ ACK hoàn tất bắt tay. | Phía máy chủ nhận yêu cầu kết nối hoặc một bên trong simultaneous open. |
| ESTABLISHED | Bắt tay hoàn tất; hai chiều luồng byte có thể trao đổi dữ liệu. | Kết nối đang hoạt động. |
| FIN_WAIT_1 | Endpoint đã gửi FIN và đang chờ ACK cho FIN hoặc FIN từ peer. | Bắt đầu đóng chủ động. |
| FIN_WAIT_2 | FIN cục bộ đã được ACK; endpoint đang chờ peer kết thúc chiều gửi còn lại. | Một nửa kết nối đã đóng. |
| CLOSE_WAIT | Endpoint đã nhận FIN và ACK; ứng dụng cục bộ chưa yêu cầu đóng chiều gửi của mình. | Peer đã gửi EOF, ứng dụng cần xử lý phần còn lại. |
| CLOSING | Endpoint đã gửi FIN và nhận FIN của peer trước khi nhận ACK cho FIN của chính mình. | Hai phía đóng gần như đồng thời. |
| LAST_ACK | Endpoint đã nhận FIN, sau đó gửi FIN của mình và đang chờ ACK cuối. | Phía đóng thụ động hoàn tất việc đóng. |
| TIME_WAIT | Endpoint chờ để xử lý FIN truyền lại và để segment cũ hết hạn. | Thường là phía đóng chủ động sau khi gửi ACK cuối. |

Tên trạng thái trong công cụ có thể viết hoa, viết thường hoặc rút gọn. Ví dụ `SYN_RECEIVED` và `SYN_RECV` thường chỉ cùng một trạng thái.

## 3. Sơ đồ trạng thái tổng quát

Sơ đồ dưới đây tập trung vào các đường chuyển trạng thái thường gặp. Nhãn trên mũi tên nêu sự kiện ở endpoint đang được mô tả; một số phản hồi như gửi SYN-ACK hoặc ACK diễn ra đồng thời với việc chuyển trạng thái.

~~~mermaid
flowchart TD
    C[CLOSED]
    L[LISTEN]
    SS[SYN_SENT]
    SR[SYN_RECEIVED]
    E[ESTABLISHED]
    F1[FIN_WAIT_1]
    F2[FIN_WAIT_2]
    CW[CLOSE_WAIT]
    CL[CLOSING]
    LA[LAST_ACK]
    TW[TIME_WAIT]
    C -->|Ứng dụng passive open| L
    C -->|Ứng dụng active open, gửi SYN| SS
    L -->|Nhận SYN, gửi SYN-ACK| SR
    L -->|Ứng dụng close| C
    SS -->|Nhận SYN-ACK hợp lệ, gửi ACK| E
    SS -->|Nhận SYN trong simultaneous open, gửi SYN-ACK| SR
    SR -->|Nhận ACK hợp lệ| E
    SR -->|Ứng dụng close, gửi FIN| F1
    E -->|Ứng dụng close, gửi FIN| F1
    E -->|Nhận FIN, gửi ACK| CW
    F1 -->|Nhận ACK cho FIN cục bộ| F2
    F1 -->|Nhận FIN trước ACK của FIN cục bộ| CL
    F1 -->|Nhận FIN kèm ACK cho FIN cục bộ| TW
    F2 -->|Nhận FIN, gửi ACK| TW
    CW -->|Ứng dụng close, gửi FIN| LA
    CL -->|Nhận ACK cho FIN cục bộ| TW
    LA -->|Nhận ACK cho FIN cục bộ| C
    TW -->|Hết 2 MSL| C
~~~

RST hợp lệ có thể kết thúc kết nối ở nhiều trạng thái, nhưng việc chấp nhận RST phụ thuộc quy tắc kiểm tra sequence/acknowledgment của TCP và trạng thái hiện tại. Ví dụ, RST nhận trong LISTEN thường bị bỏ qua; trong SYN_SENT, RST chỉ được chấp nhận khi ACK của nó xác nhận SYN đã gửi. Không nên xem mọi gói có cờ RST là bằng chứng rằng một kết nối hợp lệ đã bị đóng; phải xác định đúng luồng và kiểm tra segment có hợp lệ với kết nối đó hay không.

## 4. Đọc quá trình mở kết nối

TCP có hai cách bắt đầu phổ biến:

- **Active open:** ứng dụng gọi connect; endpoint gửi SYN và chuyển từ CLOSED sang SYN_SENT.
- **Passive open:** ứng dụng máy chủ bind và listen; socket chuyển sang LISTEN để chờ SYN đến.

### Bắt tay thông thường

Giả sử máy khách chủ động mở kết nối đến máy chủ đang LISTEN:

1. Máy khách gửi SYN và chuyển sang SYN_SENT.
2. Máy chủ nhận SYN, tạo trạng thái cho kết nối mới, gửi SYN-ACK và chuyển sang SYN_RECEIVED. Socket lắng nghe vẫn có thể nhận kết nối khác.
3. Máy khách nhận SYN-ACK hợp lệ, gửi ACK và chuyển sang ESTABLISHED.
4. Máy chủ nhận ACK hợp lệ và chuyển từ SYN_RECEIVED sang ESTABLISHED.

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    Note over C: CLOSED
    Note over S: LISTEN
    C->>S: SYN
    Note over C: SYN_SENT
    Note over S: SYN_RECEIVED, gửi SYN-ACK
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: ESTABLISHED
~~~

Trạng thái SYN_RECEIVED thường tồn tại trong thời gian ngắn. Nếu ACK cuối không đến, máy chủ có thể truyền lại SYN-ACK theo bộ định thời. Nếu có quá nhiều kết nối ở SYN_RECEIVED, hãy kiểm tra packet capture, tải kết nối và cơ chế bảo vệ backlog/SYN flood của hệ thống.

### Simultaneous open

Trong trường hợp ít gặp hơn, hai endpoint cùng chủ động mở kết nối và gửi SYN gần như đồng thời. Mỗi bên đang ở SYN_SENT, nhận SYN từ peer, gửi SYN-ACK và chuyển sang SYN_RECEIVED. Khi nhận ACK hợp lệ, mỗi bên chuyển sang ESTABLISHED. Vì vậy, không phải mọi kết nối đều bắt đầu bằng mô hình một phía LISTEN và một phía SYN_SENT.

## 5. Đọc quá trình đóng kết nối

Khi ứng dụng yêu cầu đóng chiều gửi, TCP gửi FIN. Các trạng thái tiếp theo phụ thuộc endpoint là bên phát FIN trước hay bên nhận FIN trước.

### Đóng chủ động

Endpoint gửi FIN trước chuyển từ ESTABLISHED sang FIN_WAIT_1. Sau khi FIN được ACK, nó chuyển sang FIN_WAIT_2 và chờ peer gửi FIN. Khi nhận FIN của peer và gửi ACK, endpoint đi vào TIME_WAIT.

### Đóng thụ động

Endpoint nhận FIN trong ESTABLISHED gửi ACK và chuyển sang CLOSE_WAIT. Ứng dụng có thể đọc hết dữ liệu đã nhận, xử lý EOF và tiếp tục gửi phản hồi nếu cần. Khi ứng dụng đóng chiều gửi, TCP gửi FIN và chuyển sang LAST_ACK. Nhận ACK cho FIN sẽ đưa endpoint về CLOSED.

### Đóng đồng thời

Nếu hai bên gửi FIN gần như cùng lúc, một endpoint có thể nhận FIN khi vẫn ở FIN_WAIT_1 và chưa nhận ACK cho FIN của mình. Nó gửi ACK và chuyển sang CLOSING. Khi nhận ACK cho FIN cục bộ, nó chuyển sang TIME_WAIT. Nếu FIN đến cùng một segment có ACK xác nhận FIN cục bộ, endpoint có thể chuyển thẳng từ FIN_WAIT_1 sang TIME_WAIT.

## 6. Sự kiện, trạng thái và hành động cần hiểu

| Trạng thái hiện tại | Sự kiện nhận được hoặc hành động ứng dụng | Kết quả thường gặp |
|---|---|---|
| CLOSED | Ứng dụng gọi listen | Tạo socket lắng nghe, vào LISTEN. |
| CLOSED | Ứng dụng gọi connect | Gửi SYN, vào SYN_SENT. |
| LISTEN | Ứng dụng đóng socket lắng nghe | Vào CLOSED; không có kết nối đã thiết lập nào cần đóng. |
| LISTEN | Nhận SYN hợp lệ | Gửi SYN-ACK, tạo kết nối mới ở SYN_RECEIVED. |
| SYN_SENT | Nhận SYN-ACK có ACK xác nhận SYN cục bộ | Gửi ACK, vào ESTABLISHED. |
| SYN_SENT | Nhận SYN trong simultaneous open | Gửi SYN-ACK, vào SYN_RECEIVED. |
| SYN_RECEIVED | Nhận ACK xác nhận SYN-ACK | Vào ESTABLISHED. |
| SYN_RECEIVED | Ứng dụng yêu cầu đóng trước khi bắt tay hoàn tất | Gửi FIN, vào FIN_WAIT_1. |
| ESTABLISHED | Ứng dụng yêu cầu đóng chiều gửi | Gửi FIN, vào FIN_WAIT_1. |
| ESTABLISHED | Nhận FIN từ peer | Gửi ACK, vào CLOSE_WAIT. |
| FIN_WAIT_1 | Nhận ACK xác nhận FIN cục bộ | Vào FIN_WAIT_2. |
| FIN_WAIT_1 | Nhận FIN trước ACK cho FIN cục bộ | Gửi ACK, vào CLOSING. |
| FIN_WAIT_1 | Nhận FIN đồng thời xác nhận FIN cục bộ | Gửi ACK, vào TIME_WAIT. |
| FIN_WAIT_2 | Nhận FIN từ peer | Gửi ACK, vào TIME_WAIT. |
| CLOSE_WAIT | Ứng dụng yêu cầu đóng chiều gửi | Gửi FIN, vào LAST_ACK. |
| CLOSING | Nhận ACK xác nhận FIN cục bộ | Vào TIME_WAIT. |
| LAST_ACK | Nhận ACK xác nhận FIN cục bộ | Vào CLOSED. |
| TIME_WAIT | Hết thời gian chờ 2 MSL | Vào CLOSED. |

Bảng mô tả các chuyển trạng thái cốt lõi, không liệt kê mọi trường hợp lỗi hoặc mọi quy tắc xử lý segment không hợp lệ. Khi một packet không khớp trạng thái hiện tại, TCP có thể bỏ qua hoặc phản hồi theo quy tắc của giao thức thay vì chuyển trạng thái như mong đợi.

## 7. Dùng trạng thái để khoanh vùng sự cố

Trạng thái là manh mối để đặt câu hỏi tiếp theo, không phải kết luận nguyên nhân duy nhất.

| Dấu hiệu | Cách diễn giải | Việc cần kiểm tra |
|---|---|---|
| Không có socket LISTEN trên cổng đích | Không có tiến trình đang lắng nghe tại endpoint đó, hoặc dịch vụ bind vào địa chỉ khác. | Kiểm tra địa chỉ bind, cổng, giao thức và tiến trình dịch vụ. |
| Máy khách ở SYN_SENT lâu | SYN đã được gửi nhưng chưa nhận được phản hồi hoàn tất bắt tay. | Kiểm tra định tuyến, firewall, máy chủ, packet capture hai đầu và retransmission SYN. |
| Máy chủ có nhiều SYN_RECEIVED | Đã nhận SYN và gửi SYN-ACK nhưng chưa hoàn tất bắt tay. | Kiểm tra ACK cuối có quay về không, backlog, tải và khả năng SYN flood. |
| Kết nối ở ESTABLISHED | Bắt tay đã hoàn tất. | Nếu ứng dụng vẫn lỗi, kiểm tra dữ liệu, ACK, cửa sổ nhận, retransmission và log ứng dụng. |
| Nhiều CLOSE_WAIT kéo dài | Peer đã gửi FIN nhưng ứng dụng cục bộ chưa đóng socket/chiều gửi. | Kiểm tra logic đọc EOF, đóng socket, xử lý lỗi và vòng đời kết nối trong ứng dụng. |
| FIN_WAIT_2 kéo dài | FIN cục bộ đã được ACK nhưng peer chưa gửi FIN chiều ngược. | Kiểm tra ứng dụng peer, half-close có chủ đích và timeout của hệ điều hành. |
| Nhiều TIME_WAIT | Máy đang giữ trạng thái chờ sau khi đóng chủ động. | Đánh giá tốc độ kết nối ngắn, phía nào chủ động đóng, tái sử dụng kết nối và cổng tạm. |
| RST xuất hiện bất ngờ | Một endpoint hoặc thiết bị trung gian đặt lại kết nối. | Xác định nguồn phát RST, tính hợp lệ của sequence number, log ứng dụng và firewall/load balancer. |

Ví dụ: nếu máy khách liên tục ở SYN_SENT, đừng chỉ kết luận máy chủ tắt. SYN có thể bị firewall bỏ, đường về có thể lỗi, máy chủ có thể không phản hồi hoặc capture có thể được đặt ở vị trí không thấy SYN-ACK. So sánh bản bắt ở máy khách và máy chủ sẽ giúp xác định segment dừng ở đâu.

## 8. Quan sát trạng thái bằng công cụ

### Linux

Lệnh `ss` hiển thị socket và trạng thái TCP:

    ss -tan
    ss -tan state listening
    ss -tan state syn-sent
    ss -tan state close-wait

Thêm `-p` khi cần xem tiến trình sở hữu socket và có đủ quyền:

    sudo ss -tanp

### Windows PowerShell

`Get-NetTCPConnection` liệt kê endpoint, cổng, trạng thái và có thể cả PID:

    Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

Lọc một trạng thái cụ thể, ví dụ:

    Get-NetTCPConnection -State CloseWait

Tên trạng thái và cách hiển thị có thể khác giữa hệ điều hành. Một socket LISTEN cũng có thể xuất hiện dưới dạng một endpoint không có địa chỉ remote cụ thể, vì nó chưa đại diện cho một kết nối TCP đã thiết lập.

### Wireshark

Wireshark không trực tiếp đọc bảng trạng thái nội bộ của hệ điều hành. Nó cho thấy các segment trên dây; người phân tích suy ra trạng thái bằng cách theo dõi handshake, flags, ACK và FIN/RST trong cùng một stream.

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Tìm SYN mở kết nối ban đầu. |
| `tcp.flags.syn == 1 && tcp.flags.ack == 1` | Tìm SYN-ACK. |
| `tcp.flags.fin == 1` | Tìm các segment FIN. |
| `tcp.flags.reset == 1` | Tìm các segment RST. |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện. |
| `tcp.stream == 0` | Theo dõi một TCP stream cụ thể. |

Để đọc một kết nối, chọn một packet rồi dùng Follow TCP Stream. Tìm SYN đầu tiên, SYN-ACK, ACK cuối, các segment dữ liệu và FIN/RST. Kết hợp thứ tự thời gian với địa chỉ/cổng và chiều gói để suy ra trạng thái ở mỗi đầu.

## 9. Những nhầm lẫn thường gặp

- **“Một kết nối chỉ có một trạng thái chung.”** Mỗi endpoint có trạng thái riêng; hai phía có thể ở trạng thái khác nhau trong quá trình đóng.
- **“LISTEN là một kết nối đã thiết lập.”** LISTEN là socket chờ kết nối; mỗi kết nối được accept có trạng thái và endpoint riêng.
- **“SYN_SENT luôn có nghĩa máy chủ không hoạt động.”** Nó chỉ cho biết endpoint cục bộ chưa hoàn tất bắt tay; nguyên nhân có thể ở mạng, firewall hoặc máy chủ.
- **“CLOSE_WAIT là trạng thái của peer.”** CLOSE_WAIT là trạng thái cục bộ sau khi endpoint nhận FIN và ACK; ứng dụng cục bộ còn trách nhiệm đóng chiều gửi.
- **“TIME_WAIT là lỗi.”** TIME_WAIT là một phần bình thường của TCP, giúp xử lý FIN lặp và segment cũ.
- **“Wireshark hiển thị chính xác state table của kernel.”** Wireshark suy ra hành vi từ packet capture; trạng thái nội bộ cần xem bằng công cụ hệ điều hành.

## Ghi nhớ

TCP state machine mô tả cách từng endpoint phản ứng với lời gọi ứng dụng, segment điều khiển và bộ định thời. Mở kết nối thường đi qua SYN_SENT, SYN_RECEIVED rồi ESTABLISHED; đóng kết nối đi qua FIN_WAIT, CLOSE_WAIT, LAST_ACK và TIME_WAIT tùy vai trò của mỗi bên. Hãy đọc trạng thái cùng sự kiện gây chuyển trạng thái và đối chiếu với packet capture. Khi chẩn đoán, dùng trạng thái để khoanh vùng câu hỏi, sau đó xác minh bằng endpoint, flags, sequence/ACK, retransmission và log ứng dụng.
