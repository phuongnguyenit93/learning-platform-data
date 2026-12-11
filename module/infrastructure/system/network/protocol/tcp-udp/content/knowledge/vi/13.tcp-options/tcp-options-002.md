# Window Scale và phạm vi áp dụng sau bắt tay

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích giới hạn 16 bit của trường Window trong header TCP và lý do cần Window Scale.
- Nhận diện tùy chọn Window Scale trong SYN và SYN-ACK.
- Tính receive window hiệu dụng từ giá trị Window và shift count đã thương lượng.
- Xác định đúng shift count áp dụng cho từng chiều truyền dữ liệu.
- Giải thích vì sao trường Window trong các segment SYN không được scale và tùy chọn không thể thương lượng lại giữa kết nối.
- Đọc Window Scale trong Wireshark và đánh giá tác động của nó đối với flow control, BDP và hiệu năng.

## 1. Giới hạn của trường Window cơ bản

TCP dùng trường **Window** dài 16 bit trong header để quảng bá lượng dữ liệu mà endpoint gửi segment sẵn sàng tiếp nhận từ peer. Trường 16 bit có thể biểu diễn giá trị từ 0 đến 65.535 byte.

Giới hạn này có thể quá nhỏ đối với đường truyền tốc độ cao hoặc có RTT lớn. Để sử dụng hiệu quả một đường truyền, sender thường cần có đủ dữ liệu đang bay (bytes in flight) trong khoảng một Bandwidth-Delay Product (BDP):

`BDP = băng thông × RTT`

Ví dụ, đường truyền 100 Mbit/s với RTT 40 ms có BDP:

`100.000.000 bit/s × 0,040 s = 4.000.000 bit = 500.000 byte`

Nếu receive window chỉ có thể quảng bá tối đa 65.535 byte, bên gửi có thể bị giới hạn bởi flow control trước khi lấp đầy đường truyền. Khi đó, ngay cả khi mạng còn khả năng chuyển thêm dữ liệu, sender vẫn phải chờ receiver xác nhận byte và mở rộng cửa sổ.

**Window Scale** là tùy chọn TCP giúp diễn giải trường Window với một hệ số nhân, cho phép quảng bá receive window lớn hơn 65.535 byte. Tùy chọn này được thương lượng trong quá trình bắt tay TCP và áp dụng cho các segment sau khi bắt tay hoàn tất.

## 2. Cấu trúc tùy chọn Window Scale

Window Scale có các trường:

| Trường | Giá trị | Ý nghĩa |
|---|---:|---|
| Kind | 3 | Nhận diện tùy chọn Window Scale. |
| Length | 3 byte | Tổng độ dài option gồm Kind, Length và shift count. |
| Shift count | 0–14 | Số bit dịch trái để diễn giải trường Window trong các segment không phải SYN do endpoint gửi. |

Có thể hình dung option như sau:

~~~text
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Kind = 3      | Length = 3    |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Shift count   |
  +-+-+-+-+-+-+-+-+
~~~

Nếu shift count là `s`, receive window hiệu dụng được tính bằng:

`Receive Window hiệu dụng = Window trong header × 2^s`

Ví dụ, với trường Window bằng 8.000 và shift count bằng 4:

`8.000 × 2^4 = 8.000 × 16 = 128.000 byte`

Shift count càng lớn thì cùng một giá trị 16 bit có thể biểu diễn cửa sổ càng lớn. Giá trị shift count tối đa theo TCP Window Scale là 14; do đó giá trị tối đa có thể biểu diễn bằng trường Window 65.535 là:

`65.535 × 2^14 = 1.073.725.440 byte`

Đây là giới hạn biểu diễn của cơ chế, không có nghĩa mọi hệ điều hành đều cấp hoặc quảng bá receive buffer lớn đến mức đó. Kích thước thực tế còn phụ thuộc cấu hình socket, bộ nhớ hệ thống và cách triển khai TCP.

## 3. Thương lượng trong three-way handshake

Window Scale chỉ được thương lượng trong các segment có SYN. Mỗi endpoint gửi shift count của chính mình trong SYN mà nó phát:

- Máy khách quảng bá shift count mà máy chủ phải dùng để diễn giải trường Window trong các segment do máy khách gửi sau bắt tay.
- Máy chủ quảng bá shift count mà máy khách phải dùng để diễn giải trường Window trong các segment do máy chủ gửi sau bắt tay.

Hai chiều có thể dùng shift count khác nhau. Việc một endpoint gửi Window Scale option không tự động bật scaling cho cả kết nối: **cả hai đầu phải quảng bá Window Scale trong các segment SYN tương ứng**. Nếu một đầu không gửi option này, Window Scale không được sử dụng trên kết nối đó.

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: SYN + Window Scale (shift = 7)
    Note over C,S: Shift 7 là hệ số cho Window do máy khách quảng bá sau bắt tay
    S->>C: SYN-ACK + Window Scale (shift = 8)
    Note over C,S: Shift 8 là hệ số cho Window do máy chủ quảng bá sau bắt tay
    C->>S: ACK
    Note over C,S: Cả hai đã thương lượng thành công
    S->>C: Segment sau bắt tay, Window được diễn giải với shift 8
    C->>S: Segment sau bắt tay, Window được diễn giải với shift 7
~~~

Điểm cần nhớ là shift count được áp dụng theo **chiều của segment quảng bá Window**. Khi đọc một segment do máy chủ gửi, dùng shift count mà máy chủ đã gửi trong SYN-ACK. Khi đọc một segment do máy khách gửi, dùng shift count mà máy khách đã gửi trong SYN.

## 4. Trường Window trong SYN không được scale

Một quy tắc quan trọng của TCP Window Scale là trường Window trong mọi segment có SYN đều được diễn giải theo giá trị 16 bit nguyên bản, không nhân với shift count. Điều này áp dụng cho cả SYN đầu tiên và SYN-ACK.

Shift count chỉ dùng để diễn giải trường Window trong các segment không có SYN, sau khi quá trình thương lượng đã diễn ra. ACK cuối của bắt tay và các segment dữ liệu/ACK tiếp theo có thể mang Window đã scale.

Ví dụ, máy chủ gửi SYN-ACK với:

- Window = 32.768
- Window Scale shift = 8

Receive window được quảng bá trong chính SYN-ACK là 32.768 byte, không phải 8.388.608 byte. Nếu sau đó máy chủ gửi một ACK thông thường với Window = 32.768, trường Window có thể được diễn giải thành:

`32.768 × 2^8 = 8.388.608 byte`

Không áp dụng shift count cho SYN/SYN-ACK là cần thiết để hai đầu có thể thương lượng trước khi bắt đầu dùng giá trị scale.

## 5. Ví dụ tính độc lập cho hai chiều

Giả sử máy khách và máy chủ thương lượng như sau:

| Endpoint gửi option | Shift count | Hệ số |
|---|---:|---:|
| Máy khách | 7 | 128 |
| Máy chủ | 8 | 256 |

Sau bắt tay:

- Máy khách gửi một ACK thông thường với Window = 12.000. Máy chủ dùng shift 7 để tính cửa sổ máy khách quảng bá: `12.000 × 128 = 1.536.000 byte`.
- Máy chủ gửi một ACK thông thường với Window = 10.000. Máy khách dùng shift 8 để tính cửa sổ máy chủ quảng bá: `10.000 × 256 = 2.560.000 byte`.

| Segment gửi từ | Window thô | Shift count áp dụng | Receive Window hiệu dụng |
|---|---:|---:|---:|
| Máy khách → máy chủ | 12.000 | 7 (máy khách đã quảng bá) | 1.536.000 byte |
| Máy chủ → máy khách | 10.000 | 8 (máy chủ đã quảng bá) | 2.560.000 byte |

Không được dùng shift count của đầu nhận để tính Window trong segment. Hãy xác định ai là người gửi segment, rồi lấy shift count mà chính endpoint đó đã quảng bá trong SYN của nó.

## 6. Khi Window Scale không được thương lượng

Window Scale chỉ có hiệu lực khi cả hai endpoint đều gửi tùy chọn này trong SYN. Có một số trường hợp không bật được scaling:

- Máy khách gửi Window Scale nhưng máy chủ không gửi trong SYN-ACK.
- Máy chủ gửi Window Scale nhưng máy khách không gửi trong SYN.
- Capture bắt đầu sau handshake nên người phân tích không nhìn thấy các option đã thương lượng; điều này không có nghĩa kết nối không dùng scaling, chỉ có nghĩa capture hiện tại thiếu bằng chứng để xác định.

Nếu không thương lượng thành công, trường Window trong các segment tiếp theo vẫn được diễn giải trực tiếp như giá trị 16 bit, không có shift. Vì vậy, một kết nối có thể bị giới hạn bởi receive window tối đa 65.535 byte dù đường truyền có BDP lớn hơn.

### Ví dụ không có Window Scale

Máy khách gửi SYN không có Window Scale. Máy chủ gửi SYN-ACK cũng không có Window Scale. Sau bắt tay, máy chủ gửi ACK với Window = 60.000. Cửa sổ được quảng bá là 60.000 byte; không có phép nhân với 2^s.

Nếu máy chủ gửi Window = 0, đó là Zero Window. Window Scale không biến giá trị 0 thành một cửa sổ khác 0; `0 × 2^s` vẫn bằng 0.

## 7. Window Scale không thể thương lượng lại giữa kết nối

Window Scale là tùy chọn thương lượng trong SYN. Sau khi kết nối đã thiết lập, hai endpoint không thể gửi một option Window Scale mới trong segment dữ liệu để thay đổi shift count của kết nối đang hoạt động.

Nếu ứng dụng cần receive buffer lớn hơn hoặc nhỏ hơn trong khi kết nối đang chạy, hệ điều hành có thể thay đổi cách quảng bá Window theo buffer và chính sách nội bộ, nhưng vẫn phải sử dụng shift count đã thương lượng từ đầu. Ứng dụng không thể yêu cầu TCP đổi shift count giữa phiên.

Điều này cũng có nghĩa một bản capture chỉ chứa dữ liệu giữa phiên không đủ để tự suy ra chắc chắn shift count, trừ khi công cụ đã có ngữ cảnh handshake hoặc thông tin kết nối tương ứng.

## 8. Mối quan hệ với flow control và congestion control

Window Scale chỉ mở rộng cách biểu diễn **Receive Window (`rwnd`)**. Nó không tăng trực tiếp băng thông vật lý, không thay thế congestion control và không thay đổi congestion window (`cwnd`).

Sender TCP bị giới hạn bởi cả khả năng tiếp nhận của receiver và tình trạng tắc nghẽn trên mạng. Ở mức khái niệm:

`Dữ liệu chưa được ACK đang bay ≤ min(rwnd, cwnd)`

- `rwnd` do receiver quảng bá, nhằm bảo vệ receive buffer.
- `cwnd` do sender điều chỉnh, nhằm tránh làm quá tải mạng.
- Pacing rate, RTT, MSS, ACK và thuật toán congestion control tiếp tục ảnh hưởng nhịp truyền thực tế.

Nếu `rwnd` nhỏ hơn `cwnd`, flow control có thể là giới hạn chính. Window Scale cho phép `rwnd` lớn hơn 65.535 byte để không trở thành nút thắt giả tạo trên đường truyền có BDP lớn. Nếu `cwnd` nhỏ hơn `rwnd`, congestion control vẫn có thể giới hạn lượng dữ liệu đang bay dù receiver quảng bá một cửa sổ lớn.

## 9. Ví dụ BDP: vì sao cửa sổ lớn hữu ích

Giả sử một đường truyền có:

- Băng thông nút thắt: 1 Gbit/s.
- RTT nền: 50 ms = 0,05 s.

BDP là:

`1.000.000.000 × 0,05 = 50.000.000 bit`

`50.000.000 / 8 = 6.250.000 byte ≈ 6,25 MB`

Để giữ khoảng 6,25 MB dữ liệu đang bay, receive window cần đủ lớn, nếu không sender có thể bị flow control giới hạn. Một trường Window 16 bit không scale chỉ biểu diễn tối đa 65.535 byte, nhỏ hơn nhiều so với BDP ví dụ. Với shift count 7, giá trị Window 48.828 có thể biểu diễn khoảng:

`48.828 × 128 = 6.249.984 byte`

Con số này xấp xỉ BDP 6,25 MB. Đây là minh họa cho khả năng biểu diễn, không có nghĩa cấu hình cửa sổ đúng bằng BDP luôn tối ưu trong mọi mạng. Cần tính cả buffer, congestion window, lưu lượng cạnh tranh và đặc tính đường truyền.

## 10. Đọc Window Scale trong Wireshark

Để xác định đúng hệ số, cần xem handshake của TCP stream:

1. Lọc SYN đầu tiên và mở **Transmission Control Protocol → Options**.
2. Ghi lại Window Scale shift count do máy khách gửi.
3. Mở SYN-ACK và ghi lại shift count do máy chủ gửi.
4. Xác nhận cả hai segment đều có tùy chọn Window Scale. Nếu thiếu ở một đầu, không được giả định scaling đã được thương lượng thành công.
5. Với segment không có SYN, xác định endpoint gửi rồi áp dụng shift count do chính endpoint đó quảng bá.
6. Đối chiếu Window thô với calculated window size của Wireshark nếu capture có đủ handshake.

Các display filter thường hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.options.wscale.shift` | Tìm packet có trường shift count của Window Scale. |
| `tcp.flags.syn == 1` | Hiển thị SYN và SYN-ACK để kiểm tra thương lượng. |
| `tcp.window_size_value` | Xem giá trị Window thô trong header. |
| `tcp.window_size` | Xem cửa sổ đã được Wireshark tính toán khi có đủ ngữ cảnh scale. |
| `tcp.window_size_value == 0` | Tìm segment quảng bá Window thô bằng 0. |
| `tcp.stream == 0` | Giới hạn phân tích vào một kết nối cụ thể. |

Tên trường và cách hiển thị có thể khác giữa các phiên bản Wireshark. Nếu filter không được nhận diện, hãy chọn packet và xem trực tiếp phần TCP Options, Window size value và Calculated window size.

Nếu capture bắt đầu giữa kết nối, Wireshark có thể không có shift count từ SYN/SYN-ACK. Khi đó, giá trị Window thô vẫn đọc được, nhưng cửa sổ hiệu dụng có thể không được tính chính xác. Hãy tìm capture đầy đủ từ lúc bắt tay hoặc lấy thông tin từ endpoint nếu cần kết luận.

## 11. Kiểm tra trên hệ điều hành và ứng dụng

Trên Linux, có thể xem một số thông tin TCP và trạng thái socket bằng:

~~~bash
ss -tin
~~~

Đầu ra chi tiết tùy kernel và phiên bản iproute2; nó có thể cung cấp RTT, thông tin congestion control, dữ liệu đang bay và một số thông tin cửa sổ. Để xem cấu hình receive buffer mặc định/tối đa ở mức hệ thống, có thể đọc:

~~~bash
sysctl net.core.rmem_default
sysctl net.core.rmem_max
~~~

Các giá trị này là giới hạn/cấu hình buffer của hệ thống, không trực tiếp cho biết Window Scale shift count của một kết nối cụ thể. Buffer thực tế còn phụ thuộc cấu hình socket và chính sách TCP autotuning.

Trên Windows, có thể dùng `Get-NetTCPConnection` để kiểm tra endpoint và trạng thái kết nối; để xem cửa sổ TCP và option đã thương lượng, packet capture thường cung cấp chi tiết phù hợp hơn. Công cụ hệ điều hành và phiên bản cụ thể có thể cung cấp thêm TCP statistics hoặc diagnostics.

## 12. Những nhầm lẫn thường gặp

- **“Window Scale là hệ số của bên nhận.”** Shift count được endpoint gửi quảng bá; peer dùng nó để diễn giải Window trong các segment do endpoint đó gửi.
- **“Window trong SYN-ACK cũng được scale.”** Trường Window trong mọi segment có SYN được giữ ở giá trị 16 bit nguyên bản.
- **“Chỉ một đầu gửi Window Scale là đủ.”** Cả hai endpoint phải quảng bá tùy chọn trong SYN để scaling được bật cho kết nối.
- **“Window Scale làm tăng congestion window.”** Nó mở rộng cách biểu diễn receive window; `cwnd` là đại lượng riêng do sender quản lý.
- **“Có thể thay shift count sau khi kết nối đã thiết lập.”** Shift count được thương lượng trong bắt tay và giữ nguyên trong suốt kết nối.
- **“Window thô 10.000 luôn có nghĩa receiver chỉ còn 10.000 byte.”** Nếu Window Scale đã được thương lượng, giá trị hiệu dụng có thể lớn hơn theo shift count của endpoint gửi segment.
- **“Capture giữa phiên không có Window Scale nghĩa là kết nối không dùng nó.”** Có thể capture đã bỏ lỡ SYN/SYN-ACK; cần đủ ngữ cảnh để kết luận.

## Ghi nhớ

Trường Window TCP dài 16 bit nên chỉ biểu diễn tối đa 65.535 byte nếu không mở rộng. Window Scale dùng tùy chọn Kind 3, Length 3 và shift count từ 0 đến 14 để nhân giá trị Window trong các segment không có SYN. Hai đầu phải quảng bá tùy chọn trong SYN; mỗi endpoint gửi shift count của chính mình, áp dụng cho Window mà nó quảng bá ở các segment sau bắt tay. Window trong SYN và SYN-ACK không được scale, và shift count không thể thương lượng lại giữa phiên. Window Scale mở rộng receive window (`rwnd`), không thay thế congestion window (`cwnd`) hay congestion control. Khi phân tích, luôn kiểm tra cả hai SYN và dùng shift count của endpoint gửi segment đang xem.
