# Đối chiếu trạng thái hai đầu qua một phiên kết nối

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao cùng một kết nối TCP có thể được hai endpoint biểu diễn bằng hai trạng thái khác nhau.
- Đối chiếu trạng thái của máy khách và máy chủ trong quá trình bắt tay, truyền dữ liệu và đóng kết nối.
- Phân biệt socket LISTEN với socket kết nối cụ thể trên máy chủ.
- Dựng lại trạng thái ở hai đầu từ một chuỗi SYN, SYN-ACK, ACK, dữ liệu, FIN và RST.
- Dùng bảng socket và Wireshark để tìm điểm mà trạng thái hai đầu không tiến triển như mong đợi.

## 1. Một kết nối, hai góc nhìn cục bộ

TCP lưu trạng thái tại từng endpoint. Mỗi máy theo dõi socket và trạng thái cục bộ của mình dựa trên những sự kiện mà nó đã xử lý: lời gọi từ ứng dụng, segment nhận được và bộ định thời. Vì vậy, một kết nối không có một nhãn trạng thái duy nhất dùng chung cho cả hai máy.

Ví dụ, khi máy khách gửi FIN để kết thúc chiều gửi, máy khách có thể chuyển sang `FIN_WAIT_1`. Khi máy chủ nhận FIN và xác nhận nó, máy chủ chuyển sang `CLOSE_WAIT`. Hai trạng thái khác nhau này cùng mô tả một kết nối hợp lệ: máy khách đang chờ phía máy chủ kết thúc chiều gửi còn lại, còn máy chủ đã nhận EOF nhưng ứng dụng máy chủ chưa đóng chiều gửi.

Khi đối chiếu, trước hết xác định đúng hai endpoint và chiều quan sát. Một kết nối TCP thường được nhận diện bằng 5-tuple của chiều gói: giao thức TCP, IP nguồn, cổng nguồn, IP đích và cổng đích. Ở chiều ngược lại, địa chỉ và cổng nguồn/đích đổi chỗ. Chỉ so sánh socket có cùng cặp endpoint mới tránh nhầm hai kết nối khác nhau.

~~~mermaid
flowchart LR
    A[Máy khách A<br/>TCP local endpoint] <-->|Một kết nối TCP<br/>hai luồng byte độc lập| B[Máy chủ B<br/>TCP remote endpoint]
    A --> SA[Trạng thái cục bộ A]
    B --> SB[Trạng thái cục bộ B]
~~~

Trạng thái mà công cụ như `ss` hoặc `Get-NetTCPConnection` hiển thị là trạng thái cục bộ của socket trên máy đang chạy công cụ. Máy khách không thể đọc trực tiếp state table của máy chủ chỉ bằng cách xem socket cục bộ; cần quyền truy cập máy chủ hoặc suy luận từ packet capture và log.

## 2. Phân biệt socket lắng nghe và socket kết nối trên máy chủ

Máy chủ thường có một socket lắng nghe trên cổng dịch vụ, chẳng hạn TCP/443. Socket này ở trạng thái `LISTEN`. Khi SYN đến, TCP tạo trạng thái cho kết nối mới; socket lắng nghe vẫn tiếp tục chờ các kết nối khác.

Với một yêu cầu kết nối đang xử lý, máy chủ có thể có socket/TCB riêng ở `SYN_RECEIVED`. Sau khi bắt tay hoàn tất, socket kết nối được chấp nhận (accepted socket) ở `ESTABLISHED`. Socket lắng nghe vẫn ở `LISTEN` cho đến khi ứng dụng đóng nó.

~~~mermaid
flowchart TD
    L[Socket dịch vụ TCP/443<br/>LISTEN]
    S1[Kết nối khách A<br/>SYN_RECEIVED rồi ESTABLISHED]
    S2[Kết nối khách B<br/>SYN_RECEIVED rồi ESTABLISHED]
    C1[Máy khách A]
    C2[Máy khách B]
    C1 --> S1
    C2 --> S2
    L --> S1
    L --> S2
~~~

Vì vậy, trên cùng máy chủ có thể đồng thời thấy một socket `LISTEN` và nhiều socket `ESTABLISHED`, mỗi socket kết nối có cặp địa chỉ/cổng riêng. Không nên so sánh trạng thái `LISTEN` của socket dịch vụ với trạng thái kết nối phía máy khách như thể chúng là hai đầu của cùng một TCB.

## 3. Đối chiếu trạng thái trong quá trình bắt tay

Giả sử máy khách A chủ động kết nối đến máy chủ B đang lắng nghe. Bảng dưới mô tả trạng thái của **kết nối cụ thể** tại từng thời điểm, không phải socket LISTEN của B.

| Sự kiện vừa xảy ra | Trạng thái phía A (máy khách) | Trạng thái phía B (kết nối máy chủ) | Giải thích |
|---|---|---|---|
| Trước khi mở kết nối | CLOSED | LISTEN trên socket dịch vụ | A chưa có kết nối; B chờ kết nối mới. |
| A gửi SYN | SYN_SENT | LISTEN; kết nối mới chưa được tạo ở B nếu SYN chưa đến | A đang chờ phản hồi. |
| B nhận SYN và gửi SYN-ACK | SYN_SENT | SYN_RECEIVED | B đã tạo trạng thái kết nối và chờ ACK cuối. |
| A nhận SYN-ACK, gửi ACK | ESTABLISHED | SYN_RECEIVED cho đến khi ACK đến B | A đã hoàn tất phía cục bộ; B chưa xử lý ACK cuối. |
| B nhận ACK cuối | ESTABLISHED | ESTABLISHED | Cả hai endpoint đã hoàn tất bắt tay. |

~~~mermaid
sequenceDiagram
    participant A as Máy khách A
    participant B as Máy chủ B
    Note over A: CLOSED
    Note over B: LISTEN
    A->>B: SYN
    Note over A: SYN_SENT
    B->>A: SYN-ACK
    Note over B: SYN_RECEIVED
    A->>B: ACK
    Note over A: ESTABLISHED
    Note over B: ESTABLISHED sau khi nhận ACK
~~~

Điểm dễ bỏ sót là sau khi A gửi ACK cuối, A có thể đã ở `ESTABLISHED` trong khi B vẫn ở `SYN_RECEIVED` cho đến khi ACK thực sự đến và được xử lý. Nếu ACK bị mất, B có thể truyền lại SYN-ACK; A đang `ESTABLISHED` có thể phản hồi ACK lại. Đây là lý do một bản capture chỉ ở một đầu đôi khi không cho thấy chính xác thời điểm chuyển trạng thái ở đầu kia.

## 4. Đối chiếu trạng thái khi truyền dữ liệu

Sau khi bắt tay hoàn tất, cả A và B thường ở `ESTABLISHED`. Mỗi chiều có sequence number và acknowledgment number riêng. Một ACK do A gửi xác nhận dữ liệu B gửi; ACK do B gửi xác nhận dữ liệu A gửi.

Ví dụ, A gửi 400 byte dữ liệu đến B. B nhận đủ và gửi ACK xác nhận byte tiếp theo. Cả hai vẫn ở `ESTABLISHED`; việc một chiều đang gửi dữ liệu không tạo trạng thái TCP mới.

| Tình huống | Trạng thái A | Trạng thái B | Cách hiểu |
|---|---|---|---|
| Không có dữ liệu đang truyền | ESTABLISHED | ESTABLISHED | Kết nối mở và sẵn sàng trao đổi dữ liệu. |
| A gửi dữ liệu, B nhận và ACK | ESTABLISHED | ESTABLISHED | ACK tiến triển trong luồng byte; trạng thái kết nối không đổi. |
| B gửi dữ liệu đồng thời | ESTABLISHED | ESTABLISHED | TCP hỗ trợ truyền hai chiều độc lập. |
| Một bên đang retransmit segment | Thường vẫn ESTABLISHED | Thường vẫn ESTABLISHED | Retransmission xử lý dữ liệu thiếu, không tự chuyển trạng thái kết nối. |

Nếu công cụ hiển thị trạng thái `ESTABLISHED`, điều đó chỉ cho biết TCP đã thiết lập kết nối. Nó không chứng minh ứng dụng đang xử lý yêu cầu đúng, dữ liệu đã đến logic nghiệp vụ hay không có retransmission. Hãy kiểm tra thêm ACK, receive window, thời gian phản hồi và log ứng dụng.

## 5. Đối chiếu trạng thái khi đóng một chiều

Giả sử A chủ động kết thúc chiều gửi trước, nhưng B cần gửi nốt phản hồi. Đây là một ví dụ half-close:

1. A gửi FIN và chuyển sang `FIN_WAIT_1`.
2. B nhận FIN, gửi ACK và chuyển sang `CLOSE_WAIT`.
3. A nhận ACK cho FIN của mình và chuyển sang `FIN_WAIT_2`.
4. B vẫn có thể gửi dữ liệu phản hồi; A vẫn nhận được dữ liệu đó dù chiều gửi A→B đã đóng.
5. Khi B hoàn tất, B gửi FIN và chuyển sang `LAST_ACK`.
6. A nhận FIN, gửi ACK và chuyển sang `TIME_WAIT`.
7. B nhận ACK cuối và chuyển sang `CLOSED`; A ở `TIME_WAIT` cho đến khi hết thời gian chờ.

~~~mermaid
sequenceDiagram
    participant A as Máy khách A
    participant B as Máy chủ B
    Note over A,B: ESTABLISHED / ESTABLISHED
    A->>B: FIN
    Note over A: FIN_WAIT_1
    Note over B: CLOSE_WAIT sau khi nhận FIN
    B-->>A: ACK cho FIN
    Note over A: FIN_WAIT_2
    B->>A: Dữ liệu phản hồi cuối
    A-->>B: ACK dữ liệu
    B->>A: FIN
    Note over B: LAST_ACK
    Note over A: TIME_WAIT sau khi gửi ACK
    A-->>B: ACK cuối
    Note over B: CLOSED
~~~

| Mốc | Trạng thái A | Trạng thái B | Điều cần nhớ |
|---|---|---|---|
| Kết nối đang hoạt động | ESTABLISHED | ESTABLISHED | Hai chiều đều mở. |
| A gửi FIN, B nhận FIN | FIN_WAIT_1 | CLOSE_WAIT | A đóng chiều gửi; B đã nhận EOF từ A. |
| B xác nhận FIN | FIN_WAIT_2 | CLOSE_WAIT | A chờ FIN của B; ứng dụng B vẫn có thể gửi dữ liệu. |
| B gửi FIN | TIME_WAIT sau khi A nhận FIN và ACK | LAST_ACK | B đã đóng chiều gửi và chờ ACK cuối. |
| B nhận ACK cuối | TIME_WAIT | CLOSED | A giữ trạng thái chờ; B đã kết thúc. |
| Hết 2 MSL ở A | CLOSED | CLOSED | Không còn trạng thái kết nối hoạt động ở hai đầu. |

Các mốc trên mô tả trình tự phổ biến. ACK có thể được gộp với dữ liệu hoặc FIN; nếu gói bị mất, retransmission và thời gian chờ sẽ làm các trạng thái tồn tại lâu hơn.

## 6. Khi hai bên đóng gần như đồng thời

Nếu cả A và B cùng gọi close gần như đồng thời, mỗi bên có thể gửi FIN khi đang `ESTABLISHED`. Khi mỗi bên nhận FIN của peer trước khi nhận ACK cho FIN của chính mình, cả hai có thể chuyển sang `CLOSING`. Khi ACK cho FIN cục bộ đến, mỗi bên chuyển sang `TIME_WAIT`.

Trong trường hợp FIN của peer đến trong một segment đồng thời ACK xác nhận FIN cục bộ, endpoint có thể chuyển thẳng từ `FIN_WAIT_1` sang `TIME_WAIT`. Vì thế, không phải mọi kết nối đều có một phía ở `FIN_WAIT_2` và phía kia ở `CLOSE_WAIT`.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN (A: FIN_WAIT_1)
    B->>A: FIN (B: FIN_WAIT_1)
    Note over A,B: Mỗi bên nhận FIN trước ACK cho FIN của mình
    A-->>B: ACK (A: CLOSING)
    B-->>A: ACK (B: CLOSING)
    Note over A,B: Khi ACK FIN cục bộ được xử lý, mỗi bên vào TIME_WAIT
~~~

Đóng đồng thời không phải lỗi. Khi điều tra, cần phân biệt nó với tình huống một phía gửi FIN rồi phía kia chờ ứng dụng xử lý trong `CLOSE_WAIT`.

## 7. Đối chiếu khi có RST hoặc bắt tay không hoàn tất

Không phải mọi kết nối đều đi qua `ESTABLISHED`. Một số kết nối bị từ chối hoặc bị hủy trước khi bắt tay xong.

| Quan sát ở phía A | Quan sát ở phía B hoặc trên đường truyền | Cách diễn giải có thể có |
|---|---|---|
| A ở SYN_SENT và liên tục gửi lại SYN | B không thấy SYN | Gói có thể bị mất hoặc bị lọc trước khi đến B; kiểm tra tuyến đường và firewall. |
| A ở SYN_SENT | B nhận SYN nhưng không có dịch vụ lắng nghe và gửi RST | A thường nhận RST và connect thất bại; kiểm tra cổng và địa chỉ bind. |
| A ở SYN_SENT | B gửi SYN-ACK nhưng A không nhận được | Đường về hoặc firewall có thể làm mất SYN-ACK; B có thể retransmit SYN-ACK. |
| A đã ESTABLISHED | B vẫn SYN_RECEIVED trong một khoảng ngắn | ACK cuối đã được A gửi nhưng chưa đến hoặc chưa được xử lý tại B. |
| A và B đều ESTABLISHED rồi một bên nhận RST hợp lệ | RST được phát bởi peer hoặc thiết bị trung gian | Kết nối bị đặt lại; xác định nguồn phát và ngữ cảnh ứng dụng. |

RST không có cùng ý nghĩa với FIN. FIN đóng có trật tự một chiều; RST hủy trạng thái kết nối. Khi thấy RST trong capture, cần xác định đúng 5-tuple, chiều gói và tính hợp lệ của sequence number. Một thiết bị firewall hoặc load balancer cũng có thể phát RST, nên địa chỉ nguồn của gói cần được đối chiếu với topology.

## 8. Cách dựng lại trạng thái hai đầu từ packet capture

Wireshark không đọc trực tiếp state table của kernel ở hai máy. Nó hiển thị các segment quan sát được; người phân tích suy ra trạng thái dựa trên thứ tự sự kiện. Quy trình sau giúp tránh nhầm chiều hoặc ghép hai kết nối khác nhau:

1. **Xác định luồng:** ghi IP nguồn/đích, cổng nguồn/đích và giao thức. Dùng `tcp.stream` để giữ các segment cùng một kết nối.
2. **Chọn một endpoint làm A:** cố định A là máy khách hoặc một địa chỉ cụ thể. Khi đọc gói ngược chiều, đổi vị trí source/destination nhưng giữ nguyên danh tính endpoint.
3. **Tạo timeline:** sắp xếp SYN, SYN-ACK, ACK, dữ liệu, FIN và RST theo thời gian. Chú ý capture có thể không chứa tất cả packet.
4. **Cập nhật trạng thái riêng cho từng đầu:** chỉ chuyển trạng thái của endpoint đã phát hoặc nhận sự kiện tương ứng. Ví dụ, B nhận FIN thì B vào CLOSE_WAIT; A chỉ rời FIN_WAIT_1 khi sự kiện ACK/FIN phù hợp đến A.
5. **Đối chiếu sequence và ACK:** SYN và FIN tiêu thụ một số thứ tự; ACK cho FIN thường bằng `Seq(FIN) + 1`. Điều này giúp xác định ACK có xác nhận đúng FIN hay không.
6. **Kiểm tra retransmission và timeout:** FIN hoặc SYN lặp có thể làm timeline kéo dài; không nên xem segment lặp như một kết nối mới nếu 5-tuple và số thứ tự cho thấy nó thuộc phiên cũ.
7. **So sánh với socket trên hai máy:** nếu có quyền, lấy trạng thái bằng `ss` hoặc `Get-NetTCPConnection` ở cả A và B, rồi so sánh cùng thời điểm và endpoint.

Display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.stream == 0` | Lọc một kết nối cụ thể. |
| `tcp.flags.syn == 1` | Tìm SYN và SYN-ACK. |
| `tcp.flags.fin == 1` | Tìm các segment kết thúc một chiều. |
| `tcp.flags.reset == 1` | Tìm segment đặt lại kết nối. |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện. |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK. |

Trên Linux, dùng `ss -tanp` để xem endpoint, trạng thái và tiến trình nếu có quyền. Trên Windows, dùng:

    Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

Chạy công cụ trên cả hai máy ở thời điểm gần nhau nếu muốn đối chiếu trực tiếp. Nếu chỉ có quyền trên một máy, hãy ghi rõ trạng thái nào được quan sát trực tiếp và trạng thái nào chỉ là suy luận từ capture.

## 9. Bài tập đọc timeline

Giả sử một capture có các sự kiện theo thứ tự sau:

| Thứ tự | Gói hoặc sự kiện |
|---:|---|
| 1 | A → B: SYN |
| 2 | B → A: SYN-ACK |
| 3 | A → B: ACK |
| 4 | A → B: dữ liệu ứng dụng |
| 5 | B → A: ACK xác nhận dữ liệu |
| 6 | A → B: FIN |
| 7 | B → A: ACK xác nhận FIN |
| 8 | B → A: dữ liệu phản hồi |
| 9 | B → A: FIN |
| 10 | A → B: ACK cuối |

Hãy tự điền trạng thái của A và B sau mỗi sự kiện. Kết quả mong đợi:

| Sau sự kiện | Trạng thái A | Trạng thái B |
|---:|---|---|
| 1 | SYN_SENT | LISTEN (socket dịch vụ); kết nối cụ thể chưa nhận SYN |
| 2 | SYN_SENT | SYN_RECEIVED |
| 3 | ESTABLISHED sau khi A gửi ACK | SYN_RECEIVED cho đến khi ACK đến B; sau đó ESTABLISHED |
| 4–5 | ESTABLISHED | ESTABLISHED |
| 6 | FIN_WAIT_1 | CLOSE_WAIT sau khi B nhận FIN |
| 7 | FIN_WAIT_2 | CLOSE_WAIT |
| 8 | FIN_WAIT_2 | CLOSE_WAIT |
| 9 | TIME_WAIT sau khi A nhận FIN và gửi ACK | LAST_ACK |
| 10 | TIME_WAIT | CLOSED sau khi B nhận ACK |

Socket LISTEN của B vẫn tồn tại độc lập với socket kết nối trong ví dụ, cho đến khi ứng dụng đóng dịch vụ lắng nghe. Khi hết thời gian TIME_WAIT, A chuyển về CLOSED.

## 10. Những nhầm lẫn thường gặp

- **“Hai đầu luôn có cùng trạng thái.”** Mỗi endpoint chuyển trạng thái khi chính nó xử lý sự kiện; độ trễ mạng khiến trạng thái hai đầu có thể khác nhau.
- **“Máy chủ chỉ có một trạng thái cho cổng dịch vụ.”** Socket LISTEN và từng socket kết nối được accept có trạng thái riêng.
- **“A gửi ACK cuối thì B lập tức đã ESTABLISHED.”** A có thể đã chuyển trạng thái trước khi ACK đến và được xử lý ở B.
- **“CLOSE_WAIT ở máy khách có nghĩa máy chủ đang lỗi.”** CLOSE_WAIT là trạng thái tại máy đang hiển thị nó; cần xác định endpoint nào đã nhận FIN và ứng dụng nào chưa đóng chiều gửi.
- **“FIN từ một phía làm mất khả năng gửi dữ liệu chiều ngược.”** FIN chỉ kết thúc chiều gửi của bên phát; half-close cho phép chiều còn lại tiếp tục.
- **“Một packet capture đủ để biết chính xác state table của cả hai kernel.”** Capture chỉ cho thấy packet tại điểm quan sát; cần socket table hoặc log ở từng máy để xác nhận trạng thái nội bộ.

## Ghi nhớ

Khi đọc một phiên TCP, hãy theo dõi hai state machine riêng nhưng đặt chúng trên cùng một timeline. Bắt tay thường làm A đi qua SYN_SENT trong khi B đi qua SYN_RECEIVED; sau đó cả hai vào ESTABLISHED. Khi A gửi FIN, A có thể ở FIN_WAIT_1/FIN_WAIT_2 còn B ở CLOSE_WAIT; khi B gửi FIN, B vào LAST_ACK trong khi A vào TIME_WAIT. Đối chiếu đúng endpoint, chiều gói, sequence/ACK, FIN/RST và trạng thái socket trên cả hai máy sẽ giúp xác định chính xác điểm kết nối đang dừng.
