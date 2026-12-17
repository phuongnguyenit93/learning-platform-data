# Tính ngân sách băng thông và giới hạn số người chơi

> **Trọng tâm bài học:** Tính ngân sách băng thông từ byte mỗi thông điệp, nhịp phát và đồ thị người nhận, rồi tìm số người chơi ứng viên qua cả bốn chiều truyền.
> **Nguyên tắc cốt lõi:** Chốt cùng một ranh giới đếm byte và kiểm tra riêng trung bình, cửa sổ ngắn cùng CPU; một cổng không đạt đủ để loại ứng viên, còn tất cả cổng mô hình đạt chưa chứng minh sức chứa của sản phẩm thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt byte dữ liệu trò chơi với số byte được tính tại ranh giới truyền tải đã chọn.
- Vẽ được quan hệ ai gửi cho ai, thay vì nhân số người chơi một cách tùy ý.
- Tính riêng bốn hướng: máy chủ gửi, máy chủ nhận, một máy khách gửi và một máy khách nhận.
- Đưa tần suất, đóng gói, dữ liệu lúc vào phòng và khoảng dự phòng vào cùng một hợp đồng tính toán.
- Kiểm tra cả tốc độ trung bình lẫn một cửa sổ ngắn, đồng thời giữ ràng buộc CPU độc lập.
- Giải thích vì sao giảm người nhận có thể chuyển nút thắt từ chiều gửi sang chiều nhận.
- Viết kiểm thử số học cho các điểm sát biên trước khi mang giả thuyết đi đo trong sản phẩm.

## 1. Bối cảnh và kiến thức cần có

Một phòng chơi không chịu được 16 người chỉ vì máy chủ từng chạy ổn với 8 người. Khi mọi người đều nhìn thấy nhau, số bản sao trạng thái phải gửi có thể tăng gần theo bình phương số người chơi. Ngay cả khi lưu lượng trung bình còn thấp, một lượt hai người cùng vào vườn vẫn có thể làm hàng đợi gửi phình lên.

Bài này xây dựng một bảng ngân sách có thể kiểm tra bằng phép tính và một chương trình JavaScript chạy hoàn toàn trong bộ nhớ. Tình huống là trò chơi hợp tác chăm sóc vườn: người chơi đi lại, tưới cây và quan sát trạng thái chung. Không có kết nối mạng thật, không tạo lưu lượng thử nghiệm và không triển khai giao thức truyền tải.

**Kết quả của bài là giới hạn ứng viên theo các giả định đã công bố, không phải chứng nhận sức chứa của một máy chủ thật.** Muốn chốt số người chơi cho sản phẩm, nhóm vẫn phải kiểm chứng bản build, thiết bị, cảnh đông và điều kiện đường truyền mà trò chơi thực sự hỗ trợ.

Bạn cần biết phép chia làm tròn, mảng JavaScript và ý nghĩa của vòng lặp cập nhật. Không cần biết API mạng của engine. Trong ví dụ, **tick mô phỏng**, **nhịp gửi snapshot** và **nhịp gửi input** là ba nhịp khác nhau, lần lượt 30, 20 và 30 lần/giây. Không suy ra một nhịp từ nhịp còn lại.

## 2. Chốt đơn vị và ranh giới trước khi nhân

### 2.1. Byte, bit và “mỗi giây”

Trong toàn bài:

| Ký hiệu | Nghĩa |
|---|---|
| B | Byte |
| bit | Bit; 1 B = 8 bit |
| B/s | Byte mỗi giây, cơ số thập phân |
| kB/s | 1.000 B/s |
| KiB | 1.024 B |
| Hz | Số lần phát sinh mỗi giây |
| µs | Micro giây; 1 giây = 1.000.000 µs |
| N | Số máy khách kết nối, không tính dedicated server |
| kᵢ | Số thực thể người chơi từ xa được gửi cho máy khách i |
| W | Độ dài cửa sổ ngắn dùng kiểm tra burst |

Ví dụ, 250.000 B/s tương đương 2.000.000 bit/s, không phải 250.000 bit/s và không phải 250 KiB/s. Giao diện dịch vụ có thể công bố Mbps, còn profiler có thể hiển thị KiB/s. Hãy đổi cả hai về cùng đơn vị trước khi so sánh.

Tốc độ trung bình chỉ có nghĩa khi biết khoảng lấy mẫu. Một đợt 6.552 B xuất hiện mỗi hai giây có trung bình 3.276 B/s; nó vẫn có thể dồn cả 6.552 B vào một cửa sổ 100 ms nếu không được điều phối.

### 2.2. Đếm tại đúng một ranh giới

Một thông điệp có thể đi qua nhiều lớp:

```text
dữ liệu trò chơi
+ header của thông điệp trò chơi
+ header/pipeline của transport
+ bảo vệ, xác nhận hoặc đóng khung nếu có
+ UDP/IP hoặc lớp truyền tải được chọn
+ các lớp khác nếu ranh giới đo yêu cầu
```

Chọn một điểm đếm và giữ nhất quán. Ví dụ:

- Nếu đo tại bộ đệm serializer, bạn đang thấy dữ liệu ứng dụng, chưa chắc thấy transport và IP.
- Nếu đếm datagram ở một lớp bên dưới, một phần header có thể đã được tính.
- Nếu hóa đơn dịch vụ, relay và profiler đếm tại các lớp khác nhau, không cộng các con số đó vào nhau như những phần rời.

Trong mô hình này, **envelope 80 B/datagram là giả định bao trùm phần ngoài thông điệp trò chơi tại ranh giới đã chọn**. Con số 80 không phải hằng số chuẩn của UDP, không phải số đo từ Unity/Godot và không đảm bảo đủ cho mọi pipeline. Nó đã bao gồm các thành phần bên ngoài ứng dụng mà mô hình muốn tính; không cộng thêm 8 B UDP và 40 B IPv6 lần nữa.

Theo [RFC 768](https://www.rfc-editor.org/rfc/rfc768.html), header UDP có 8 B. [RFC 8200](https://www.rfc-editor.org/rfc/rfc8200.html) mô tả header IPv6 cố định 40 B; header mở rộng, nếu có, là phần khác. Tổng tối thiểu 48 B của hai phần này chưa đại diện cho toàn bộ phong bì của một trò chơi, đặc biệt khi có transport, relay hoặc bảo vệ bổ sung.

### 2.3. Ghi nguồn gốc cho từng tham số

Mỗi ô trong bảng tính nên có bốn thuộc tính: **giá trị, đơn vị, phạm vi và nguồn**.

| Tham số | Ví dụ nguồn hợp lệ | Câu hỏi cần trả lời |
|---|---|---|
| Byte/record | Bộ đếm serializer của schema cụ thể | Có tính ID, mask, timestamp, alignment chưa? |
| Số người nhận | Hợp đồng interest và cảnh biên | Đây là trung bình hay trần được thực thi? |
| Tần suất | Scheduler và chính sách gộp | Có phát bù sau frame chậm không? |
| Envelope | Cấu hình transport tại điểm đo | Mỗi gói hay mỗi thông điệp? |
| Ngân sách liên kết | Giới hạn dự án đã chọn | Chiều nào, chia sẻ với ai? |
| Chi phí CPU | Profiler của build và thiết bị đích | Trung bình, đỉnh tick hay cả hai? |

Ở bài tập này, mọi số đều là dữ kiện giả lập, không phải lời khuyên chọn cấu hình hạ tầng. Giữ nhãn “giả định” giúp nhóm không nhầm một mô hình đẹp với bằng chứng vận hành.

## 3. Đếm quan hệ gửi: N người chưa đủ để tính

### 3.1. Từ phòng chơi sang đồ thị người nhận

Dedicated server nhận input của từng máy khách và phát trạng thái xuống những người cần xem. Với i là người quan sát, hàng i liệt kê các thực thể người chơi từ xa có mặt trong snapshot của i. Sơ đồ sau minh họa bốn máy khách và hai chiều dữ liệu; các phép tính phía dưới dùng N theo từng ca, không cố định N bằng bốn.

```mermaid
flowchart LR
    A["Máy khách A"] -->|"input"| S["Dedicated server"]
    B["Máy khách B"] -->|"input"| S
    C["Máy khách C"] -->|"input"| S
    D["Máy khách D"] -->|"input"| S
    S -->|"thế giới + thực thể cần xem"| A
    S -->|"thế giới + thực thể cần xem"| B
    S -->|"thế giới + thực thể cần xem"| C
    S -->|"thế giới + thực thể cần xem"| D
```

Trong bài, người chơi không nhận record “người chơi từ xa” của chính mình. Trạng thái tự thân và trạng thái vườn chung được tính vào phần thế giới cố định theo hợp đồng riêng. Vì vậy, nếu mọi người thấy tất cả người còn lại:

```text
kᵢ = N − 1
tổng số record được giao mỗi nhịp = N × (N − 1)
```

Không lấy N × N rồi âm thầm bỏ một phần dữ liệu. Cũng không dùng N − 1 nếu giao thức thực tế vẫn gửi bản sao đầy đủ của chính người nhận.

Bản thân server không phải một người chơi trong N. Nếu đổi sang listen server, phải tính lại: host có thể có dữ liệu trực tiếp trong tiến trình, uplink khác và tải render riêng. Công thức của dedicated server không tự chuyển nguyên trạng sang host.

### 3.2. Một máy chủ gửi một trạng thái cho nhiều người vẫn là nhiều bản truyền

Nếu 12 record giống nhau cần đến 13 máy khách, việc serializer tái sử dụng một buffer không làm số byte qua các liên kết unicast biến thành một bản duy nhất. Tối ưu CPU chia sẻ buffer và tối ưu băng thông là hai việc khác nhau.

Ngược lại, server nhận một input rồi dùng nó trong mô phỏng, không có nghĩa server phải chuyển nguyên input đó cho mọi người. Bài này chỉ gửi trạng thái kết quả xuống. Nếu thiết kế thêm kênh chuyển tiếp input, phải thêm riêng lưu lượng ấy.

### 3.3. Interest group giảm dữ liệu có điều kiện

Nếu luật hiển thị bảo đảm mỗi người chỉ cần tối đa bốn thực thể từ xa, số record được giao có thể bị chặn bởi:

```text
kᵢ ≤ min(N − 1, 4)
tổng record mỗi nhịp ≤ N × min(N − 1, 4)
```

Đây là giới hạn được thiết kế và kiểm chứng, không phải kết luận từ việc “thường thì mọi người đứng xa nhau”. Khi cả phòng tập trung bên một luống cây, bộ lọc theo khoảng cách đơn thuần có thể cho kᵢ = N − 1.

Đoạn mã sau này dùng một vòng chỉ số để tạo ma trận có đúng số người nhận mong muốn. Đó là **fixture số học**, không phải thuật toán chia không gian, tìm hàng xóm hay quyền bỏ trạng thái quan trọng. Trong trò chơi thực, phải xác định dữ liệu nào luôn cần đồng bộ và cách giữ trải nghiệm đúng khi interest thay đổi.

### 3.4. Xét từng người nhận, không chỉ trung bình

Ba người có tập nhìn thấy lần lượt là [1], [0, 2], [0] tạo bốn cạnh giao dữ liệu. Người thứ hai nhận hai record, hai người còn lại chỉ nhận một. Không thể dùng 4/3 record để đóng một snapshot thật.

Tổng egress server dùng tổng theo từng hàng. Giới hạn download máy khách dùng hàng nặng nhất trong miền hỗ trợ, không dùng trung bình. Với hình học bất đối xứng, hai phép kiểm tra có thể cho hai nút thắt khác nhau.

## 4. Tính kích thước thông điệp và bước nhảy đóng gói

### 4.1. Hợp đồng dữ liệu của vườn

Mọi thông điệp dưới đây đều có envelope 80 B một lần cho **mỗi datagram**:

| Luồng | Dữ liệu trò chơi | Header ứng dụng | Tần suất |
|---|---:|---:|---:|
| Input từ một máy khách | 16 B | 8 B | 30 Hz |
| Snapshot tới một máy khách | 64 B thế giới + 28 B mỗi thực thể từ xa | 12 B mỗi datagram snapshot | 20 Hz |
| Batch sự kiện xác nhận | Tối đa 24 B | 12 B | 2 Hz |
| Điều khiển/giữ kết nối | 0 B trong mô hình | 8 B | 1 Hz mỗi chiều |

Batch sự kiện xác nhận mô tả các sự kiện vườn như hoàn tất thu hoạch. Bài giả định mỗi nhịp batch đủ chứa phần dữ liệu có ý nghĩa cần gửi. Nếu một thời điểm có nhiều sự kiện hơn 24 B, phải có hợp đồng khác về gộp, xếp hàng, giới hạn phát sinh hoặc bổ sung ngân sách. Không được cắt mất sự kiện rồi vẫn nói mô hình bảo đảm đồng bộ.

“2 Hz” ở đây là lịch phát theo chu kỳ có giới hạn, không phải trung bình của một luồng tùy ý. Các byte xác nhận hoặc truyền lại nằm ngoài phần đã liệt kê phải được đo và đưa vào cấu hình thực; khoảng dự phòng ở phần sau không tự chứng minh rằng mọi kiểu mất gói đều đã được bao phủ.

### 4.2. Chọn trần datagram tại cùng ranh giới

Giả sử trần mô hình là 1.200 B/datagram, **đã gồm envelope**. Đây là hợp đồng đóng gói cho bài toán, không phải khẳng định MTU mạng nào cũng cho phép 1.200 B tại mọi lớp.

Trong một datagram snapshot:

```text
byte cố định = 80 + 12 + 64 = 156 B
chỗ cho record = 1.200 − 156 = 1.044 B
số record tối đa = floor(1.044 / 28) = 37
```

Nếu có k record, số datagram và tổng byte cho một nhịp là:

```text
p(k) = max(1, ceil(k / 37))
S(k) = 28k + 156p(k)
```

Mỗi mảnh snapshot trong mô hình lặp lại cả header và 64 B thế giới. Cách này có chủ ý để phép tính rõ ràng. Một giao thức thực có thể chọn chia khác; khi đó phải thay serializer và công thức đồng thời.

| Record từ xa k | Datagram/nhịp | Byte/nhịp |
|---:|---:|---:|
| 0 | 1 | 156 |
| 7 | 1 | 352 |
| 37 | 1 | 1.192 |
| 38 | 2 | 1.376 |

k = 0 vẫn có gói thế giới chung. Chuyển từ 37 lên 38 record thêm 28 B dữ liệu nhưng đồng thời thêm 156 B cố định của datagram thứ hai. Công thức tuyến tính “mỗi người thêm 28 B” sẽ bỏ lỡ bước nhảy này.

Không cần tự triển khai phân mảnh trong bài. Khi tích hợp engine, dùng giới hạn payload và hành vi pipeline của transport đã chọn. [Tài liệu pipeline Unity Transport 2.4](https://docs.unity3d.com/Packages/com.unity.transport@2.4/manual/pipelines-usage.html) là ví dụ về lý do cấu hình pipeline ảnh hưởng khả năng chứa thông điệp. [RFC 8899](https://www.rfc-editor.org/rfc/rfc8899.html) cung cấp nền tảng về khám phá kích thước datagram theo đường đi; nó không biến 1.200 thành hằng số của mọi môi trường.

## 5. Tính trung bình theo từng chiều

### 5.1. Chiều máy khách gửi lên

Kích thước input đã đóng gói là 80 + 8 + 16 = 104 B. Điều khiển là 80 + 8 = 88 B.

```text
U = 104 × 30 + 88 × 1
  = 3.208 B/s cho một máy khách

server nhận cơ sở = N × 3.208 B/s
```

Không nhân uplink của một máy khách với N lần nữa khi so với uplink cá nhân. Chỉ tổng ingress server mới cộng N nguồn.

### 5.2. Chiều máy chủ gửi xuống

Một batch sự kiện có 80 + 12 + 24 = 116 B. Với kᵢ record từ xa:

```text
Dᵢ = S(kᵢ) × 20 + 116 × 2 + 88 × 1
server gửi cơ sở = tổng Dᵢ
download cơ sở nặng nhất = max(Dᵢ)
```

Khi k ≤ 37:

```text
D(k) = (156 + 28k) × 20 + 320
     = 3.440 + 560k B/s
```

Với N = 8 và mọi người thấy nhau, k = 7:

```text
snapshot = 352 B
download cơ sở mỗi máy khách = 7.360 B/s
server gửi cơ sở = 8 × 7.360 = 58.880 B/s
server nhận cơ sở = 8 × 3.208 = 25.664 B/s
```

Đây mới là luồng đều, chưa có người vào phòng và chưa áp dụng dự phòng.

### 5.3. Dự phòng khác với phần liên kết được phép dùng

Bài sử dụng hai chính sách tách biệt:

1. **Dự phòng nhu cầu 25%**: sau khi cộng đúng những byte đã mô hình hóa tại mỗi liên kết, nhân tổng với 1,25 và làm tròn lên.
2. **Chỉ phân bổ 70% tốc độ danh nghĩa**: nhân tốc độ danh nghĩa với 0,70 và làm tròn xuống để có giới hạn so sánh.

Công thức kiểm tra:

```text
nhu cầu kế hoạch = ceil(tổng nhu cầu mô hình × 1,25)
ngân sách sử dụng = floor(tốc độ danh nghĩa × 0,70)
đạt nếu nhu cầu kế hoạch ≤ ngân sách sử dụng
```

Hai tỷ lệ là lựa chọn của tình huống, không phải tiêu chuẩn mạng. Chúng không chứng minh trải nghiệm đạt độ trễ mong muốn. **25% dự phòng không đồng nghĩa 25% mất gói**: truyền lại, xác nhận và tương tác của cơ chế kiểm soát tắc nghẽn có hành vi riêng. Không diễn giải phép nhân này thành một mô phỏng transport.

| Liên kết | Danh nghĩa B/s | Được phân bổ B/s |
|---|---:|---:|
| Server gửi | 250.000 | 175.000 |
| Server nhận | 100.000 | 70.000 |
| Máy khách gửi | 8.000 | 5.600 |
| Máy khách nhận | 32.000 | 22.400 |

Chọn “được phân bổ” không đảm bảo luôn có bấy nhiêu thông lượng khả dụng ngoài đời. Nó là giới hạn nội bộ để thiết kế và kiểm tra trong mô hình này.

## 6. Người vào phòng: trung bình không thay thế lịch gửi

### 6.1. Tính baseline sau khi đóng gói

Một người mới cần 6.000 B **nội dung baseline**, ngoài header và envelope. Mỗi datagram baseline có header ứng dụng 12 B và envelope 80 B:

```text
sức chứa nội dung/mảnh = 1.200 − 12 − 80 = 1.108 B
số mảnh = ceil(6.000 / 1.108) = 6
tổng byte baseline = 6.000 + 6 × 92 = 6.552 B
```

Các datagram có kích thước [1.200, 1.200, 1.200, 1.200, 1.200, 552]. Mảnh cuối chứa 460 B nội dung; 460 + 92 = 552 B. Không lấy 6 × 1.200 vì datagram cuối không đầy.

Giả sử phòng cho phép một batch tối đa hai người bắt đầu nhận baseline mỗi hai giây. N là số người đã bao gồm những slot mới này; không cộng thêm hai người ngoài N. Khi thử một ứng viên N, mô hình dùng cả tải ổn định của N lẫn lượng baseline bổ sung, dù người mới có thể chưa hoạt động đầy đủ. Đây là lựa chọn bảo thủ.

```text
baseline trung bình thêm vào server egress
= 2 × 6.552 / 2 = 6.552 B/s

baseline phân bổ thêm cho một máy khách đang vào
= 6.552 / 2 = 3.276 B/s
```

Dòng thứ hai là phép phân bổ trong khoảng hai giây cho một lượt vào, không nói rằng một người đã vào xong tiếp tục nhận baseline mỗi hai giây. Trong phép kiểm tra download, ta cộng thêm khoản này vào đường xuống ổn định nặng nhất để tránh bỏ sót người nhận bất lợi. Các máy khách cũ không bị coi là đều nhận baseline.

### 6.2. Giới hạn phát theo cửa sổ

Chia thời gian kế hoạch thành cửa sổ 100 ms. Scheduler của ví dụ cho phép tối đa hai datagram baseline **mỗi người mới trong một cửa sổ**. Với sáu mảnh, mỗi người cần ba cửa sổ điều phối, tức 300 ms theo lịch mô hình.

- Trong một cửa sổ, một người mới nhận tối đa 2.400 B baseline.
- Hai người mới tạo tối đa 4.800 B baseline phía server trong cửa sổ đó.
- 300 ms nhỏ hơn chu kỳ batch hai giây, nên các batch không chồng nhau theo giả định lịch.

**300 ms không phải thời gian người dùng chắc chắn nhận đủ dữ liệu.** Đây chỉ là độ dài cần để scheduler phát hết sáu datagram khi không có trì hoãn bổ sung. RTT, mất gói, hàng đợi transport, xử lý nhận và phản hồi chưa được mô phỏng. Nếu thực tế có batch chưa hoàn tất khi batch mới đến, phải cập nhật mô hình hàng đợi; không tiếp tục dùng giả định không chồng.

Mã sẽ từ chối cấu hình khi số cửa sổ cần để phát hết baseline vượt chu kỳ batch. Nó không chứng minh rằng mọi cấu hình còn lại đều có độ trễ tốt.

### 6.3. Không “tối ưu” bằng cách giấu phần không vừa

Một hàng đợi có giới hạn cần chính sách rõ:

- Input hoặc snapshot liên tiếp có thể có ngữ nghĩa thay thế, nhưng chỉ được gộp khi thiết kế cho phép.
- Sự kiện thu hoạch đã xác nhận không được bỏ tùy ý như một snapshot cũ.
- Baseline đang nhận cần có quy tắc hoàn tất trước khi cho phép tương tác phụ thuộc dữ liệu đó.
- Khi không đủ ngân sách, giới hạn nhận người mới hoặc chia lịch là lựa chọn cần thiết kế, không phải lỗi của phép chia.

Dự phòng không thay cho kiểm soát tắc nghẽn. [RFC 8085](https://www.rfc-editor.org/rfc/rfc8085.html) giải thích trách nhiệm của ứng dụng dùng UDP, bao gồm kiểm soát lưu lượng và hạn chế burst. Bài này không triển khai thuật toán đó; các giới hạn lịch chỉ phục vụ bài toán dự toán.

## 7. Kiểm tra burst trên cửa sổ 100 ms

### 7.1. Đếm bao nhiêu thông điệp có thể rơi vào cửa sổ?

Với một luồng phát đều r Hz, không phát bù và xét cửa sổ nửa mở có độ dài W giây:

```text
số lần tối đa trong cửa sổ = ceil(r × W)
```

Nửa mở nghĩa là lấy đầu trái, không lấy đầu phải, để một thông điệp trên ranh giới không bị tính hai lần. Với W = 0,1 giây:

| Luồng | Tần suất | Số lần tối đa/cửa sổ |
|---|---:|---:|
| Input | 30 Hz | 3 |
| Snapshot | 20 Hz | 2 |
| Sự kiện | 2 Hz | 1 |
| Điều khiển | 1 Hz | 1 |

Một luồng 1 Hz có trung bình 0,1 thông điệp trong 100 ms, nhưng cửa sổ chứa lần phát thực sự vẫn có **một** thông điệp, không có 0,1 datagram. Đây là lý do không dùng B/s × 0,1 một cách máy móc cho mọi luồng.

Công thức không đúng nếu luồng chỉ có tốc độ trung bình nhưng được phép phát dồn. Nó cũng không bao phủ một scheduler chạy bù năm tick trong cùng frame. Hợp đồng ở đây buộc các luồng phát theo chu kỳ không chạy bù thành burst. Nếu engine dùng lịch khác, phải thay cận trên tương ứng.

### 7.2. Hai loại giới hạn phải cùng đạt

Với một hướng có tốc độ được phân bổ R và khoản burst bổ sung B, kiểm tra cửa sổ:

```text
ngân sách cửa sổ = floor(R × 0,1) + B
nhu cầu cửa sổ = ceil(byte mô hình trong cửa sổ × 1,25)
```

Có thể hiểu đây là phép kiểm tra theo phong bì rate-plus-burst. Nó không tự tạo một token bucket trong chương trình, không dự đoán độ trễ hàng đợi và không thay thế cổng kiểm tra trung bình. Nếu tốc độ dài hạn vượt R thì B không cứu được hệ thống mãi.

| Hướng | R B/s | B bổ sung | Ngân sách 100 ms |
|---|---:|---:|---:|
| Server gửi | 175.000 | 8.000 B | 25.500 B |
| Server nhận | 70.000 | 3.000 B | 10.000 B |
| Máy khách nhận | 22.400 | 3.000 B | 5.240 B |
| Máy khách gửi | 5.600 | 400 B | 960 B |

Các khoản B là giả định sức chứa ngắn hạn được nhóm chấp nhận trong tình huống. Không coi chúng là kích thước buffer thực, mức mất gói cho phép hay quyền dồn gói tùy ý.

### 7.3. Tính trường hợp tám người

Máy khách thấy bảy thực thể, nên snapshot 352 B:

```text
download đều trong cửa sổ = 2 × 352 + 116 + 88
                         = 908 B

download lúc vào = ceil((908 + 2.400) × 1,25)
                 = 4.135 B ≤ 5.240 B

server gửi cửa sổ = ceil((8 × 908 + 2 × 2.400) × 1,25)
                  = 15.080 B ≤ 25.500 B
```

Ở chiều ngược lại:

```text
upload một máy khách trước dự phòng = 3 × 104 + 88 = 400 B
upload sau dự phòng = 500 B ≤ 960 B
server nhận = 8 × 500 = 4.000 B ≤ 10.000 B
```

Trong ví dụ các số chia hết nên nhân riêng hay cộng rồi làm tròn có thể cho cùng kết quả. Hợp đồng chung vẫn là cộng nhu cầu tại liên kết rồi làm tròn **một lần**. Làm tròn từng thành phần trước có thể làm sai lệch biên với dữ kiện khác.

### 7.4. Điều gì xảy ra nếu gửi hết baseline ngay?

Ở N = 13, lịch hai mảnh/người/cửa sổ đạt cổng burst. Nếu đổi thành sáu mảnh/người/cửa sổ:

| Chỉ số tại 13 người | Hai mảnh/cửa sổ | Sáu mảnh/cửa sổ |
|---|---:|---:|
| Server gửi trung bình sau dự phòng | 173.290 B/s | 173.290 B/s |
| Server gửi trong 100 ms | 25.305 B | 35.685 B |
| Máy khách nhận trong 100 ms | 4.485 B | 9.675 B |

Trung bình giữ nguyên vì cùng số byte trong chu kỳ hai giây. Nhưng hai cổng burst đều hỏng ở phương án dồn. Nếu chỉ kiểm tra tốc độ trung bình, bảng dự toán sẽ phê duyệt một lịch không đáp ứng chính giới hạn ngắn hạn đã đặt.

Lịch phân cửa sổ chỉ có ý nghĩa khi hệ thống thực thi đúng cửa sổ, không ghép phần cuối và phần đầu thành một burst khác lớn hơn cận đang dùng. Khi đưa vào transport thực, kiểm tra cả cửa sổ trượt hoặc cận phát của scheduler thay vì mặc định biểu đồ theo bucket đã chứng minh mọi đoạn 100 ms.

## 8. Giữ CPU, tick và các ràng buộc khác độc lập

### 8.1. Mô hình CPU minh họa

Băng thông đạt chưa nói gì chắc chắn về thời gian mô phỏng. Bài dùng hệ số giả lập:

| Công việc | Hệ số giả định |
|---|---:|
| Mô phỏng nền mỗi tick | 800 µs |
| Mô phỏng thêm mỗi người mỗi tick | 60 µs |
| Xử lý một gói input/điều khiển nhận | 6 µs |
| Chuẩn bị một datagram gửi | 20 µs |
| Sao chép một record thực thể tới một người nhận | 3 µs |
| Xây một batch sự kiện cho một người nhận | 8 µs |
| Tần suất mô phỏng | 30 Hz |
| Ngân sách CPU phân bổ | 120.000 µs/giây |
| Dự phòng CPU riêng | 25% |

Chi phí gói ra tính cả snapshot, batch sự kiện, điều khiển và trung bình mảnh baseline. Chi phí record tính theo **số bản giao**, không chỉ số thực thể duy nhất trên server.

```text
CPU nền mỗi giây
= 30 × (800 + 60N)
+ 6 × N × (30 + 1)
+ 20 × số datagram ra đều/giây
+ 3 × số record giao/giây
+ 8 × N × 2

CPU kế hoạch
= ceil((CPU nền + CPU datagram baseline trung bình) × 1,25)
```

Các hệ số là số để học cách ghép ràng buộc. **Không phải benchmark engine, không đo CPU hiện tại và không khẳng định một lõi xử lý được N người.** Chi phí thật có thể phụ thuộc dữ liệu, cấp phát, mã hóa, nén, xác nhận và hàng đợi.

### 8.2. Trung bình CPU cũng có thể che đỉnh tick

120.000 µs/giây là phần thời gian CPU giả định được cấp cho công việc của mô hình. Nó không biến thành một bảo đảm rằng mỗi tick 30 Hz đều hoàn tất trong 33,33 ms. Một công việc nặng có thể dồn vào một tick dù tổng cả giây vẫn đạt.

Bởi vậy, kết quả tự động chỉ là ứng viên sau các cổng được mô hình hóa:

```text
ứng viên theo mô hình
= giá trị N đạt tất cả cổng trung bình,
  cổng byte cửa sổ và CPU trung bình giả lập

giới hạn phát hành
= quyết định sau khi thêm bằng chứng về tick xấu nhất,
  hàng đợi, bộ nhớ, trải nghiệm và môi trường thực
```

Không cần ép mọi tài nguyên vào một con số “dung lượng server”. Theo dõi chúng riêng:

- CPU: thời gian mỗi tick, độ trễ xử lý input, công việc serialize.
- Bộ nhớ: state, lịch sử, hàng đợi, baseline đang giữ.
- Máy khách: thời gian decode, render, số thực thể hiển thị.
- Mạng: cả bốn chiều, burst, thời gian hoàn tất baseline, backlog.
- Trải nghiệm: giật hình, trạng thái cũ, thời gian chờ vào phòng.

Nếu bộ nhớ hoặc tick xấu nhất chỉ cho 10 người, không công bố 13 chỉ vì ví dụ băng thông cho 13.

## 9. Chốt hợp đồng đầu vào của chương trình

Để đọc mã không phải đoán, đây là phạm vi mô hình:

1. Dedicated server và 1–64 máy khách; tìm ứng viên trong miền 2–32 vì batch mặc định có hai người mới.
2. Ma trận người nhận không chứa chính người quan sát, không lặp ID và không có ID ngoài phòng.
3. Mọi byte, nhịp và giới hạn là số nguyên an toàn; phép tính vượt miền số nguyên an toàn phải bị từ chối.
4. Trần 1.200 B tính tại cùng ranh giới với envelope 80 B; không thực hiện socket hay phân mảnh mạng.
5. Snapshot luôn mang phần thế giới 64 B; mỗi mảnh lặp phần cố định 156 B.
6. Mỗi luồng có nhịp tuần hoàn và không phát bù dồn gói. Batch sự kiện đã có cận kích thước và tốc độ hợp lệ.
7. Hai người mới nhận baseline 6.000 B nội dung mỗi người, tối đa hai mảnh mỗi người trong cửa sổ 100 ms; batch mới cách hai giây.
8. N bao gồm slot người mới; xét tải ổn định của N cùng baseline là lựa chọn bảo thủ.
9. Dự phòng byte 25% là chính sách lập kế hoạch, không mô phỏng mất gói; dự phòng CPU là tham số độc lập.
10. Tốc độ danh nghĩa chỉ được dùng 70%; mỗi chiều có khoản burst riêng.
11. Chi phí CPU là số giả định và chỉ kiểm tra tổng trung bình trong giây.
12. Không tính thêm voice, nội dung tải xuống, relay thứ hai, đăng nhập, lưu trữ, thiết bị di động hay hệ thống khác. Nếu sản phẩm có chúng, cần mở rộng ranh giới và dữ kiện.

Một cấu hình qua kiểm thử không được ngầm bổ sung các điều kiện ngoài danh sách này. Ngược lại, nếu thay schema hay chính sách interest, phải chạy lại phép tính thay vì giữ nguyên kết luận số người.

## 10. Ví dụ hoàn chỉnh: bộ tính ngân sách cho vườn hợp tác

Đoạn dưới chạy với Node.js có các tính năng JavaScript hiện đại và module chuẩn `node:assert/strict`. Có thể lưu nội dung code vào một tệp JavaScript trong môi trường học của bạn và chạy bằng Node. Nó không dùng thư viện bên ngoài, không mở kết nối, không tạo gói tin và không đọc dữ liệu hệ thống.

Các tên `serverUpNominalBps` và `serverDownNominalBps` lần lượt là chiều **server gửi ra** và **server nhận vào**. `visibleLimit = null` nghĩa là thấy mọi người còn lại; số 4 nghĩa là fixture có không quá bốn record từ xa mỗi người.

Chức năng quan trọng:

- `packRecords`: tính lại số datagram khi vượt sức chứa, gồm trường hợp không có record từ xa.
- `packBaseline`: đếm mảnh cuối không đầy và lặp chi phí từng datagram.
- `analyze`: tính nhu cầu, giới hạn và danh sách cổng không đạt, không sửa ma trận đầu vào.
- `findCap`: duyệt toàn miền đã chọn và lấy ứng viên lớn nhất đạt. Không dựa vào giả định đơn điệu để tìm kiếm nhị phân.
- Khối assertion kiểm tra số liệu chuẩn, biên đóng gói, ma trận bất đối xứng, dữ kiện sai và sự khác biệt giữa trung bình với burst.

### 10.1. Từ dữ kiện đến quyết định có thể kiểm tra

**Đầu vào:** Một vườn hợp tác dùng dedicated server, schema và ngân sách trong các bảng trên. Dữ kiện được khai báo đầy đủ trong `DEFAULTS`; `matrix(8)` tạo ca tám người, còn `findCap` duyệt 2–32 người cho hai chính sách thấy tất cả hoặc tối đa bốn record từ xa. Không cần tệp dữ liệu ngoài, engine hay kết nối dịch vụ.

**Cách chạy và đầu ra:** Lưu nguyên khối JavaScript dưới đây thành `ngan-sach-vuon.cjs`, rồi chạy `node ngan-sach-vuon.cjs` trong thư mục chứa tệp. Node phải hỗ trợ `Object.hasOwn` và module chuẩn `node:assert/strict`. Đầu ra là một JSON chứa toàn bộ nhu cầu của ca tám người, nhu cầu tại mỗi ứng viên lớn nhất và các cổng loại ứng viên kế tiếp. Với mã và hằng số nguyên vẹn, cần nhận `tests: 2346`, `allVisible.cap: 13`, `fourVisible.cap: 17`; `unpacedBaselineAt13` phải liệt kê hai cổng byte cửa sổ không đạt. Phần 11 đối chiếu các giá trị cụ thể và cách diễn giải, không suy từ JSON thành chứng nhận server thật.

**Vì sao chọn thiết kế này:**

1. **Giữ ma trận theo từng người quan sát** thay vì chỉ lưu k trung bình: tính được cả tổng server gửi và liên kết máy khách nặng nhất khi interest bất đối xứng.
2. **Tách từng cổng và trả `failures`** thay vì cộng byte với CPU thành một điểm tải: người đọc thấy đúng tài nguyên chặn ứng viên và không tối ưu nhầm chiều truyền.
3. **Tính lại đóng gói và baseline từ hằng số** thay vì nhân tỷ lệ trên tổng cũ: vượt 37 record hay đổi quota phát có thể tạo bước nhảy mà phép nội suy bỏ sót.
4. **Duyệt toàn miền nhỏ đã công bố** thay vì giả định mọi chính sách tương lai đều đơn điệu: ứng viên chỉ có ý nghĩa trong miền và hợp đồng đang xét; `null` nghĩa không có N nào trong miền đạt tất cả cổng.

**Nhánh biên và ngoại lệ:** Không có record từ xa vẫn cần snapshot thế giới chung; 37→38 record phải đổi từ một sang hai datagram. Không có người mới và baseline rỗng phải tạo không mảnh baseline. Dữ kiện tự tham chiếu, lặp ID, ID ngoài phòng, trường cấu hình lạ, số không an toàn hoặc lịch baseline chồng batch bị từ chối bằng exception; không âm thầm ép số hay bỏ người nhận để làm kết quả đạt. Quota theo cửa sổ cố định vẫn chưa là bảo đảm cho mọi cửa sổ trượt, và số CPU chỉ là hệ số giả lập.

### 10.2. Mã nguồn hoàn chỉnh

```javascript
"use strict";
const assert = require("node:assert/strict");
let tests = 0;
function eq(a, b) { assert.deepEqual(a, b); tests++; }
function ok(v) { assert.ok(v); tests++; }
function rejects(f) { assert.throws(f); tests++; }
function integer(v, lo, hi, label) {
  if (!Number.isSafeInteger(v) || v < lo || v > hi) {
    throw new RangeError(label);
  }
  return v;
}
function safe(v) {
  if (!Number.isSafeInteger(v) || v < 0) throw new RangeError("arithmetic");
  return v;
}
function ceilDiv(a, b) {
  safe(a); integer(b, 1, 1000000000, "divisor");
  return Math.floor(a / b) + (a % b === 0 ? 0 : 1);
}
function reserve(value, pct) {
  safe(value); integer(pct, 0, 100, "reservePct");
  return ceilDiv(safe(value * (100 + pct)), 100);
}
function usable(nominal, pct) {
  integer(nominal, 1, 1000000000, "nominal");
  integer(pct, 1, 100, "usablePct");
  return Math.floor(safe(nominal * pct) / 100);
}

const DEFAULTS = Object.freeze({
  datagramBytes: 1200, envelopeBytes: 80,
  snapshotHeaderBytes: 12, worldBytes: 64, entityBytes: 28,
  snapshotHz: 20,
  inputHeaderBytes: 8, inputPayloadBytes: 16, inputHz: 30,
  factHeaderBytes: 12, factPayloadBytes: 24, factHz: 2,
  controlHeaderBytes: 8, controlHz: 1,
  reservePct: 25, cpuReservePct: 25,
  windowMs: 100,
  joinClients: 2, baselineBytes: 6000, baselineHeaderBytes: 12,
  joinPeriodSec: 2, baselinePacketsPerWindow: 2,
  simulationHz: 30, fixedTickUs: 800, playerTickUs: 60,
  inputPacketUs: 6, outputPacketUs: 20, entityCopyUs: 3,
  factBuildUs: 8,
  serverUpNominalBps: 250000, serverDownNominalBps: 100000,
  clientUpNominalBps: 8000, clientDownNominalBps: 32000,
  usablePct: 70, serverBurstExtraBytes: 8000,
  clientBurstExtraBytes: 3000, serverInBurstExtraBytes: 3000,
  clientUpBurstExtraBytes: 400, cpuBudgetUsPerSec: 120000
});
function config(overrides = {}) {
  if (overrides === null || typeof overrides !== "object"
      || Array.isArray(overrides)) throw new TypeError("config");
  for (const key of Object.keys(overrides)) {
    if (!Object.hasOwn(DEFAULTS, key)) throw new TypeError("unknown key");
  }
  const c = { ...DEFAULTS, ...overrides };
  const zeroOK = new Set([
    "envelopeBytes", "snapshotHeaderBytes", "worldBytes",
    "inputHeaderBytes", "inputPayloadBytes", "factHeaderBytes",
    "factPayloadBytes", "controlHeaderBytes", "reservePct",
    "cpuReservePct", "joinClients", "baselineBytes",
    "baselineHeaderBytes", "fixedTickUs", "playerTickUs",
    "inputPacketUs", "outputPacketUs", "entityCopyUs", "factBuildUs",
    "serverBurstExtraBytes", "clientBurstExtraBytes",
    "serverInBurstExtraBytes", "clientUpBurstExtraBytes"
  ]);
  for (const [key, value] of Object.entries(c)) {
    integer(value, zeroOK.has(key) ? 0 : 1, 1000000000, key);
  }
  integer(c.datagramBytes, 128, 65535, "datagramBytes");
  integer(c.windowMs, 1, 1000, "windowMs");
  integer(c.joinClients, 0, 64, "joinClients");
  integer(c.reservePct, 0, 100, "reservePct");
  integer(c.cpuReservePct, 0, 100, "cpuReservePct");
  integer(c.usablePct, 1, 100, "usablePct");
  integer(c.joinPeriodSec, 1, 60, "joinPeriodSec");
  for (const key of ["snapshotHz", "inputHz", "factHz",
    "controlHz", "simulationHz"]) integer(c[key], 1, 1000, key);
  const snapshotRoom = c.datagramBytes - c.envelopeBytes
    - c.snapshotHeaderBytes - c.worldBytes;
  if (snapshotRoom < c.entityBytes) {
    throw new RangeError("one entity record cannot fit");
  }
  for (const appBytes of [
    c.inputHeaderBytes + c.inputPayloadBytes,
    c.factHeaderBytes + c.factPayloadBytes,
    c.controlHeaderBytes
  ]) {
    if (appBytes + c.envelopeBytes > c.datagramBytes) {
      throw new RangeError("fixed message cannot fit");
    }
  }
  if (c.baselineHeaderBytes + c.envelopeBytes >= c.datagramBytes) {
    throw new RangeError("baseline capacity");
  }
  return Object.freeze(c);
}
function packRecords(count, c) {
  integer(count, 0, 63, "record count");
  const capacity = Math.floor(
    (c.datagramBytes - c.envelopeBytes -
      c.snapshotHeaderBytes - c.worldBytes) / c.entityBytes
  );
  const packets = Math.max(1, ceilDiv(count, capacity));
  const bytes = safe(count * c.entityBytes + packets *
    (c.envelopeBytes + c.snapshotHeaderBytes + c.worldBytes));
  return { packets, bytes, capacity };
}
function packBaseline(c) {
  let remaining = c.baselineBytes;
  const bodyCapacity = c.datagramBytes - c.envelopeBytes
    - c.baselineHeaderBytes;
  const chunks = [];
  if (ceilDiv(remaining, bodyCapacity) > 10000) {
    throw new RangeError("baseline planning cap");
  }
  while (remaining > 0) {
    const body = Math.min(bodyCapacity, remaining);
    chunks.push(body + c.baselineHeaderBytes + c.envelopeBytes);
    remaining -= body;
  }
  return chunks;
}
function matrix(n, visibleLimit = null) {
  integer(n, 1, 64, "clients");
  if (visibleLimit !== null) integer(visibleLimit, 0, 63, "visibleLimit");
  const k = visibleLimit === null ? n - 1 : Math.min(n - 1, visibleLimit);
  return Array.from({ length: n }, (_, observer) =>
    Array.from({ length: k }, (_, j) => (observer + j + 1) % n));
}
function validateMatrix(m) {
  if (!Array.isArray(m)) throw new TypeError("matrix");
  integer(m.length, 1, 64, "matrix length");
  m.forEach((row, observer) => {
    if (!Array.isArray(row)) throw new TypeError("row");
    integer(row.length, 0, m.length - 1, "row length");
    const seen = new Set();
    for (const entity of row) {
      integer(entity, 0, m.length - 1, "entity");
      if (entity === observer || seen.has(entity)) {
        throw new RangeError("self or duplicate");
      }
      seen.add(entity);
    }
  });
}
function countInWindow(hz, ms) {
  return ceilDiv(safe(hz * ms), 1000);
}
function analyze(m, c) {
  validateMatrix(m);
  const n = m.length;
  if (c.joinClients > n) throw new RangeError("joinClients > clients");
  const baseline = packBaseline(c);
  const baselineBytes = baseline.reduce((a, b) => safe(a + b), 0);
  const maxPackets = c.baselinePacketsPerWindow;
  const maxJoinWindowBytes = baseline.slice().sort((a, b) => b - a)
    .slice(0, maxPackets).reduce((a, b) => safe(a + b), 0);
  const dispatchWindows = ceilDiv(baseline.length, maxPackets);
  const dispatchMs = safe(dispatchWindows * c.windowMs);
  if (c.joinClients > 0 && dispatchMs > c.joinPeriodSec * 1000) {
    throw new RangeError("baseline batches would overlap");
  }
  const inputBytes = c.envelopeBytes + c.inputHeaderBytes
    + c.inputPayloadBytes;
  const factBytes = c.envelopeBytes + c.factHeaderBytes + c.factPayloadBytes;
  const controlBytes = c.envelopeBytes + c.controlHeaderBytes;
  const baseUpBps = safe(inputBytes * c.inputHz
    + controlBytes * c.controlHz);
  const links = m.map(row => {
    const snap = packRecords(row.length, c);
    const baseDownBps = safe(snap.bytes * c.snapshotHz
      + factBytes * c.factHz + controlBytes * c.controlHz);
    const baseDownWindowBytes = safe(
      snap.bytes * countInWindow(c.snapshotHz, c.windowMs)
      + factBytes * countInWindow(c.factHz, c.windowMs)
      + controlBytes * countInWindow(c.controlHz, c.windowMs)
    );
    return { visible: row.length, ...snap, baseDownBps, baseDownWindowBytes };
  });
  const baselineBpsNumerator = safe(c.joinClients * baselineBytes);
  // Baseline bytes are amortized over a declared non-overlap period.
  // Reserve applies once after summing the modeled bytes at each link.
  const serverBaseOut = links.reduce((a, x) => safe(a + x.baseDownBps), 0);
  const serverOutBps = ceilDiv(
    safe((serverBaseOut * c.joinPeriodSec + baselineBpsNumerator) *
      (100 + c.reservePct)), 100 * c.joinPeriodSec);
  const worstSteadyDown = Math.max(...links.map(x => x.baseDownBps));
  const clientDownBps = ceilDiv(
    safe((worstSteadyDown * c.joinPeriodSec
      + (c.joinClients > 0 ? baselineBytes : 0)) * (100 + c.reservePct)),
    100 * c.joinPeriodSec);
  const serverInBps = reserve(safe(n * baseUpBps), c.reservePct);
  const clientUpBps = reserve(baseUpBps, c.reservePct);
  const baseUpWindowBytes = safe(
    inputBytes * countInWindow(c.inputHz, c.windowMs)
    + controlBytes * countInWindow(c.controlHz, c.windowMs));
  const clientUpWindowBytes = reserve(baseUpWindowBytes, c.reservePct);
  const serverInWindowBytes = reserve(
    safe(n * baseUpWindowBytes), c.reservePct);
  const serverOutWindowBytes = reserve(safe(
    links.reduce((a, x) => safe(a + x.baseDownWindowBytes), 0)
    + c.joinClients * maxJoinWindowBytes), c.reservePct);
  const clientDownWindowBytes = reserve(safe(
    Math.max(...links.map(x => x.baseDownWindowBytes))
    + (c.joinClients > 0 ? maxJoinWindowBytes : 0)), c.reservePct);

  const outputPacketsPerSec = links.reduce((a, x) =>
    safe(a + x.packets * c.snapshotHz + c.factHz + c.controlHz), 0);
  const entityCopiesPerSec = safe(
    m.reduce((a, row) => a + row.length, 0) * c.snapshotHz);
  const baseCpuUsPerSec = safe(
    c.simulationHz * (c.fixedTickUs + n * c.playerTickUs)
    + n * (c.inputHz + c.controlHz) * c.inputPacketUs
    + outputPacketsPerSec * c.outputPacketUs
    + entityCopiesPerSec * c.entityCopyUs
    + n * c.factHz * c.factBuildUs);
  const cpuUsPerSec = ceilDiv(safe(
    (baseCpuUsPerSec * c.joinPeriodSec
      + c.joinClients * baseline.length * c.outputPacketUs) *
    (100 + c.cpuReservePct)), 100 * c.joinPeriodSec);
  const limits = {
    serverOutBps: usable(c.serverUpNominalBps, c.usablePct),
    serverInBps: usable(c.serverDownNominalBps, c.usablePct),
    clientDownBps: usable(c.clientDownNominalBps, c.usablePct),
    clientUpBps: usable(c.clientUpNominalBps, c.usablePct),
    cpuUsPerSec: c.cpuBudgetUsPerSec
  };
  limits.serverOutWindowBytes = Math.floor(
    limits.serverOutBps * c.windowMs / 1000) + c.serverBurstExtraBytes;
  limits.clientDownWindowBytes = Math.floor(
    limits.clientDownBps * c.windowMs / 1000) + c.clientBurstExtraBytes;
  limits.serverInWindowBytes = Math.floor(
    limits.serverInBps * c.windowMs / 1000) + c.serverInBurstExtraBytes;
  limits.clientUpWindowBytes = Math.floor(
    limits.clientUpBps * c.windowMs / 1000) + c.clientUpBurstExtraBytes;
  const need = { serverOutBps, serverInBps, clientDownBps, clientUpBps,
    serverOutWindowBytes, clientDownWindowBytes, serverInWindowBytes,
    clientUpWindowBytes, cpuUsPerSec };
  const failures = Object.keys(need).filter(key => need[key] > limits[key]);
  return {
    clients: n, edges: m.reduce((a, row) => a + row.length, 0),
    need, limits, failures, pass: failures.length === 0,
    detail: {
      baseUpBps, worstSteadyDown, serverBaseOut,
      baselineBytes, baselinePackets: baseline.length,
      maxJoinWindowBytes, dispatchMs,
      outputPacketsPerSec, entityCopiesPerSec
    }
  };
}
function findCap(visibleLimit, c, upper = 32) {
  integer(upper, 1, 64, "upper");
  const first = Math.max(1, c.joinClients);
  const rows = [];
  for (let n = first; n <= upper; n++) {
    rows.push(analyze(matrix(n, visibleLimit), c));
  }
  const passed = rows.filter(x => x.pass);
  const candidate = passed.length ? Math.max(...passed.map(x => x.clients)) : null;
  return { candidate, checked: rows.length, rows };
}

const c = config();
eq(packRecords(7, c), { packets: 1, bytes: 352, capacity: 37 });
eq(packRecords(37, c), { packets: 1, bytes: 1192, capacity: 37 });
eq(packRecords(38, c), { packets: 2, bytes: 1376, capacity: 37 });
eq(packBaseline(c), [1200, 1200, 1200, 1200, 1200, 552]);
const eight = analyze(matrix(8), c);
eq(eight.detail.baseUpBps, 3208);
eq(eight.detail.worstSteadyDown, 7360);
eq(eight.detail.serverBaseOut, 58880);
eq(eight.detail.baselineBytes, 6552);
eq(eight.detail.dispatchMs, 300);
eq(eight.need.serverOutBps, 81790);
eq(eight.need.clientDownBps, 13295);
eq(eight.need.serverOutWindowBytes, 15080);
eq(eight.need.clientDownWindowBytes, 4135);
eq(eight.need.serverInWindowBytes, 4000);
eq(eight.need.clientUpWindowBytes, 500);
ok(eight.pass);

const all = findCap(null, c);
const four = findCap(4, c);
eq(all.candidate, 13);
eq(four.candidate, 17);
const a13 = analyze(matrix(13), c);
const a14 = analyze(matrix(14), c);
const f17 = analyze(matrix(17, 4), c);
const f18 = analyze(matrix(18, 4), c);
eq(a13.need.serverOutBps, 173290);
eq(a13.need.serverOutWindowBytes, 25305);
eq(a13.need.clientDownBps, 16795);
eq(a13.need.clientDownWindowBytes, 4485);
eq(a13.need.serverInWindowBytes, 6500);
eq(f17.need.serverInWindowBytes, 8500);
eq(a14.failures, ["serverOutBps", "serverOutWindowBytes"]);
eq(f17.need.serverOutBps, 128890);
eq(f17.need.serverInBps, 68170);
eq(f18.failures, ["serverInBps"]);
const burst = analyze(matrix(13), config({ baselinePacketsPerWindow: 6 }));
eq(burst.need.serverOutBps, a13.need.serverOutBps);
eq(burst.need.serverOutWindowBytes, 35685);
eq(burst.need.clientDownWindowBytes, 9675);
eq(burst.failures, ["serverOutWindowBytes", "clientDownWindowBytes"]);

for (let n = 2; n <= 32; n++) {
  const full = matrix(n);
  eq(full.reduce((s, row) => s + row.length, 0), n * (n - 1));
  eq(matrix(n, 4).reduce((s, row) => s + row.length, 0),
    n * Math.min(4, n - 1));
  for (let k = 0; k < n; k++) {
    const m = matrix(n, k);
    const before = JSON.stringify(m);
    const result = analyze(m, c);
    eq(JSON.stringify(m), before);
    eq(result.edges, n * k);
    const p = packRecords(k, c);
    eq(result.detail.serverBaseOut, n *
      (p.bytes * 20 + (80 + 12 + 24) * 2 + 88));
    ok(result.need.serverOutBps >= result.detail.serverBaseOut);
  }
}
for (let records = 0; records <= 63; records++) {
  const p = packRecords(records, c);
  const oraclePackets = records === 0 ? 1 :
    Array.from({ length: records }, (_, i) => Math.floor(i / 37))
      .reduce((s, v, i, a) => s + (i === 0 || v !== a[i - 1] ? 1 : 0), 0);
  eq(p.packets, oraclePackets);
  eq(p.bytes, records * 28 + p.packets * 156);
}
const irregular = [[1], [0, 2], [0]];
const irr = analyze(irregular, c);
eq(irr.edges, 4);
eq(irr.detail.serverBaseOut, 12560);
rejects(() => validateMatrix([[0]]));
rejects(() => validateMatrix([[1, 1], []]));
rejects(() => validateMatrix([[1], [2]]));
rejects(() => matrix(0));
rejects(() => matrix(8, -1));
rejects(() => config({ snapshotHz: 0 }));
rejects(() => config({ envelopeBytes: 1190 }));
rejects(() => config({ noSuchField: 1 }));
rejects(() => config({ baselineBytes: Number.MAX_SAFE_INTEGER }));
rejects(() => analyze(matrix(1), c));
rejects(() => analyze(matrix(8), config({
  baselineBytes: 100000, baselinePacketsPerWindow: 1
})));
eq(analyze(matrix(1, 0), config({
  joinClients: 0, baselineBytes: 0
})).detail.baselinePackets, 0);
eq(reserve(101, 25), 127);
eq(usable(1001, 70), 700);
console.log(JSON.stringify({
  tests,
  eight: eight.need,
  allVisible: { cap: all.candidate, needAtCap: a13.need,
    nextFailures: a14.failures },
  fourVisible: { cap: four.candidate, needAtCap: f17.need,
    nextFailures: f18.failures },
  unpacedBaselineAt13: burst.failures
}, null, 2));
```

## 11. Đọc kết quả: giới hạn nào thực sự chặn phòng?

Chương trình in JSON. Phần đầu có `"tests": 2346`: đó là số assertion trong bản mã đi kèm, không phải 2.346 người chơi hay 2.346 phép đo mạng.

Một số kết quả chính:

| Nhu cầu sau dự phòng | 8 người, thấy tất cả | 13 người, thấy tất cả | 17 người, tối đa 4 record |
|---|---:|---:|---:|
| Server gửi B/s | 81.790 | 173.290 | 128.890 |
| Server nhận B/s | 32.080 | 52.130 | 68.170 |
| Máy khách nhận B/s | 13.295 | 16.795 | 11.195 |
| Máy khách gửi B/s | 4.010 | 4.010 | 4.010 |
| Server gửi B/100 ms | 15.080 | 25.305 | 21.725 |
| Máy khách nhận B/100 ms | 4.135 | 4.485 | 3.925 |
| Server nhận B/100 ms | 4.000 | 6.500 | 8.500 |
| Máy khách gửi B/100 ms | 500 | 500 | 500 |
| CPU giả lập µs/giây | 58.970 | 81.858 | 87.568 |

Các hàng B/s đã gồm baseline trung bình theo cách phân bổ ở trên. Các hàng B/100 ms đã gồm lượng baseline tối đa trong một cửa sổ lịch. Đơn vị CPU khác hoàn toàn với byte; không cộng các hàng để tạo một “điểm tải” chung.

### 11.1. Vì sao ứng viên thấy tất cả là 13?

Với 13 người, k = 12:

```text
S(12) = 156 + 12 × 28 = 492 B
D(12) = 492 × 20 + 320 = 10.160 B/s

server gửi trung bình
= ceil((13 × 10.160 + 6.552) × 1,25)
= 173.290 B/s ≤ 175.000 B/s

server gửi trong cửa sổ
= ceil((13 × (2 × 492 + 116 + 88) + 4.800) × 1,25)
= 25.305 B ≤ 25.500 B
```

14 người có server gửi trung bình 195.790 B/s và cửa sổ 27.770 B. Cả hai vượt ngân sách tương ứng. CPU giả lập 86.885 µs/giây vẫn dưới 120.000; vậy CPU không phải lý do loại ứng viên 14 trong cấu hình này.

Miền duyệt là 2–32, không phải mọi giá trị số người có thể tưởng tượng. Kết luận chính xác là: **13 là N lớn nhất qua toàn bộ cổng đã mô hình hóa trong miền duyệt, với giả định thấy tất cả và dữ kiện hiện tại**. Vì chưa có bằng chứng về tick, hàng đợi thật hay độ trễ, chưa được gọi nó là “server chắc chắn hỗ trợ 13 người”.

### 11.2. Vì sao chặn interest ở bốn record cho ứng viên 17?

Khi N ≥ 5, mỗi người nhận k = 4 trong fixture:

```text
S(4) = 268 B
D(4) = 268 × 20 + 320 = 5.680 B/s
```

Tốc độ xuống một máy khách không còn tăng theo N trong fixture. Server vẫn có N người nhận, nên egress vẫn tăng theo N. Trong khi đó, chiều lên không đổi: từng máy khách vẫn gửi 3.208 B/s trước dự phòng.

Ở 17 người:

```text
server nhận = ceil(17 × 3.208 × 1,25) = 68.170 B/s
```

Ở 18 người:

```text
server nhận = ceil(18 × 3.208 × 1,25) = 72.180 B/s > 70.000 B/s
```

Nút thắt đã chuyển sang **server ingress trung bình**. Giảm thêm byte snapshot lúc này không tự giải quyết lý do 18 bị loại. Muốn thay đổi kết quả cần xem lại nguồn gây ingress, ngân sách được phân bổ hoặc thiết kế nhịp input, đồng thời giữ yêu cầu phản hồi. Không tự động giảm nhịp input nếu điều đó làm điều khiển kém đi.

Đặc biệt, “tối đa bốn record” chỉ được dùng cho dữ liệu thật sự có thể lọc theo hợp đồng. Nếu một cảnh yêu cầu nhìn thấy 16 người khác, dùng kết quả 17 của fixture để quảng bá sức chứa là sai.

[Tài liệu Godot 4.5 về MultiplayerSynchronizer](https://docs.godotengine.org/en/4.5/classes/class_multiplayersynchronizer.html) mô tả khả năng điều khiển visibility theo peer. Có công cụ lọc không có nghĩa nội dung tự có trần bốn người: nhóm vẫn phải thiết kế điều kiện hiển thị, dữ liệu toàn cục và cảnh biên.

### 11.3. Bình đẳng ở biên và ý nghĩa “còn dư”

Mã dùng điều kiện nhu cầu **lớn hơn** ngân sách để báo fail; bằng đúng ngân sách được coi là qua cổng toán học. Điều này không khuyên nhóm vận hành sát mép. Chính sách 70% và dự phòng 25% đã là hai lựa chọn của bài toán; ngoài sản phẩm có thể chọn biên khác từ số đo.

Tại 13 người, cổng server gửi 100 ms chỉ còn 195 B trong phong bì đã đặt. Đây là dấu hiệu cần quan tâm đến sai số envelope, scheduler và dữ liệu biên trước khi chấp nhận. Không nói “còn dư 1.710 B/s nên thoải mái” khi cổng ngắn hạn gần chạm hơn.

### 11.4. Điều kiểm thử khẳng định và không khẳng định

2.346 assertion kiểm tra rằng mã và bộ dữ kiện cho ra các quan hệ số học đã nêu. Chúng bao gồm phép đóng gói ở 37/38 record, nhiều ma trận cỡ 2–32, byte baseline, tính bất biến đầu vào, làm tròn và dữ kiện sai.

Chúng **không** chứng minh:

- Serializer thật tạo đúng 28 B/record hay envelope thật bằng 80 B.
- Transport đã xử lý xác nhận và mất gói trong 25% dự phòng.
- Bộ lọc interest của engine luôn cho tối đa bốn người.
- Cửa sổ lịch cố định tương đương mọi cửa sổ trượt.
- Baseline được giao đủ trong 300 ms ngoài đời.
- CPU thực tế bằng hệ số giả lập hoặc mọi tick đều kịp hạn.
- Cảnh đã được render, đồng bộ bằng engine hay chơi trên thiết bị thật.

Đây là phân biệt quan trọng giữa kiểm thử mô hình và kiểm chứng triển khai.

## 12. Chuyển từ mô hình sang bằng chứng sản phẩm

Không cần tạo lưu lượng mạng ngoài hệ thống hay viết công cụ phát gói để bắt đầu công việc này. Trước hết, dùng bộ đếm sẵn có của serializer, transport và profiler trong bản build được phép đánh giá của dự án.

### 12.1. Đo cùng thứ mà bảng đang tính

Một bản ghi đo hữu ích nên có: phiên bản build, schema, transport/pipeline, số người, số người nhận mỗi snapshot, kích thước tại ranh giới đếm, khoảng lấy mẫu và trạng thái người vào phòng. Nếu thiếu ranh giới, “12 kB/s” khó dùng để kiểm chứng điều gì.

Đối chiếu lần lượt:

1. **Kích thước**: đối chiếu payload thực với header, envelope, số datagram. Kiểm tra cả trạng thái nhiều thuộc tính thay đổi, không chỉ cảnh đứng yên.
2. **Tần suất**: phân biệt nhịp mô phỏng và nhịp phát thực. Kiểm tra chính sách khi frame chậm.
3. **Người nhận**: ghi tổng cạnh interest và max kᵢ, nhất là cảnh mọi người đứng gần nhau.
4. **Lưu lượng đều**: tách server out/in và máy khách out/in theo cùng đơn vị.
5. **Lượt vào**: byte baseline, số mảnh, lượng đang chờ, thời gian scheduler phát hết và thời gian bên nhận hoàn tất là các chỉ số khác nhau.
6. **Cửa sổ**: kiểm tra khoảng lấy mẫu cố định và những đoạn ngắn bất lợi quanh ranh giới lịch; đừng để biểu đồ trung bình che phần dồn.
7. **CPU**: tổng theo giây cùng phân bố thời gian tick và công việc serialize; tìm cả đỉnh chứ không chỉ trung bình.
8. **Trải nghiệm**: so với yêu cầu thiết kế về điều khiển, độ mới trạng thái và thời gian vào phòng.

Các điểm trên là kế hoạch đối chiếu dữ liệu của sản phẩm, không phải kết quả đã đo. Bài không cung cấp lệnh kiểm thử mạng thật.

### 12.2. Không suy trần hỗ trợ từ percentile sai chỗ

p50 cho biết trường hợp giữa, p95 mô tả phần lớn mẫu nhưng vẫn bỏ phần đuôi. Một giới hạn cứng theo tick hoặc kích thước datagram cần kiểm tra cực trị phù hợp với hợp đồng. Nếu 5% mẫu còn lại là lúc cả phòng cùng thay đổi trạng thái, nó có thể đúng là cảnh cần thiết kế cho.

Đồng thời, một giá trị max bất thường cần ngữ cảnh: lần khởi tạo, công việc debug hay lỗi lấy mẫu? Không tự xóa nó chỉ để số đẹp, cũng không tự nhân mọi chi phí lên theo một đỉnh không liên quan. Ghi rõ nguyên nhân và điều kiện tái hiện trong môi trường dự án.

### 12.3. Lặp lại theo một thay đổi có thể giải thích

Một vòng làm việc hợp lý:

```mermaid
flowchart TD
    A["Ghi hợp đồng: byte, nhịp, người nhận"] --> B["Tính bốn chiều và các cửa sổ"]
    B --> C["Kiểm tra CPU, tick, bộ nhớ riêng"]
    C --> D{"Có cổng không đạt?"}
    D -->|"Có"| E["Chọn thay đổi giữ đúng trải nghiệm"]
    E --> A
    D -->|"Chưa thấy"| F["Đối chiếu bản build và điều kiện hỗ trợ"]
    F --> G["Cập nhật dữ kiện và quyết định giới hạn"]
```

Ví dụ, nếu server egress chặn 14 người trong phương án thấy tất cả, ba hướng đáng cân nhắc là:

- Giảm dữ liệu không cần thiết trong record sau khi xác định độ chính xác cần giữ.
- Phân tầng nhịp cho dữ liệu trang trí chậm, nhưng giữ dữ liệu luật chơi đúng lúc.
- Thiết kế interest đúng với không gian và tương tác của vườn, kèm cận cảnh đông.

Mỗi hướng có đánh đổi. Nén thêm có thể tốn CPU. Giảm nhịp có thể tăng độ cũ trạng thái. Interest thay đổi liên tục có thể cần thêm baseline cho thực thể mới vào vùng thấy. Không dùng mô hình cũ nếu thay đổi làm phát sinh một loại lưu lượng mới.

Nếu nút thắt đã là server ingress ở 18 người, hãy nhìn dữ kiện chiều lên thay vì tiếp tục tối ưu cột chiều xuống cho có vẻ tiến bộ.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả quan sát được | Cách sửa cụ thể |
|---|---|---|
| Nhầm bit với byte | Dự toán thấp hơn một hệ số tám | Đổi mọi tốc độ về B/s trước khi tính |
| Trộn kB với KiB | Số gần đúng nhưng biên không khớp | Ghi cơ số và giữ đơn vị ở tên cột |
| Chỉ tính payload | Byte record đúng nhưng liên kết vượt dự tính | Liệt kê header/envelope theo datagram tại một ranh giới |
| Cộng envelope hai lần | Lưu lượng phình vô cớ | Chốt phần nào đã gồm trong số đo transport |
| Dùng N cho mọi người nhận | Lẫn dedicated server và người chơi | Vẽ đồ thị gửi, định nghĩa có gửi tự thân hay không |
| Quên phép nhân người nhận | Một snapshot dùng lại buffer bị tính là một bản truyền | Cộng từng liên kết unicast |
| Dùng k trung bình để xét máy khách | Máy khách ở cảnh đông bị quá tải | Xét max theo từng hàng và cảnh hỗ trợ |
| Coi interest là trần tự nhiên | Cảnh tụ tập phá giả định bốn record | Thực thi hợp đồng hoặc dùng cận thực của cảnh |
| Bỏ bước nhảy số datagram | 38 record bị tính như một gói | Tính ceil theo sức chứa, lặp phần cố định |
| Chia baseline cho hai giây rồi thôi | Trung bình đạt nhưng cửa sổ ngắn vượt | Tính kích thước từng mảnh và quota lịch |
| Nhân 0,1 cho mọi luồng | Có 0,1 gói điều khiển trong cửa sổ | Dùng cận số lần nguyên từ hợp đồng phát |
| Quên chiều nhận server | Interest giảm nhưng ứng viên vẫn không tăng | Kiểm tra cả server ingress và client upload |
| Coi 25% là mô hình mất gói | Tự nhận đã kiểm chứng transport | Giữ nhãn dự phòng và thu thập dữ kiện cơ chế thật |
| Lẫn dispatch với delivery | Công bố vào phòng chắc chắn sau 300 ms | Theo dõi phát hết, nhận đủ và sẵn sàng chơi riêng |
| CPU trung bình đạt nên bỏ tick | Một tick dài vẫn gây khựng | Kiểm tra phân bố thời gian tick độc lập |
| Chốt cap từ một lần chơi | Cảnh yên bị dùng đại diện cảnh biên | Kiểm tra bộ điều kiện hỗ trợ đã công bố |

## Bài thực hành

Hãy giải phần đề trước khi mở đáp án. Các ca dưới đây độc lập; không cộng người chơi, baseline hoặc lưu lượng từ ca này sang ca khác. Mọi tốc độ dùng B/s thập phân; làm tròn nhu cầu lên khi đã cộng toàn bộ các thành phần tại một liên kết.

### Bài 1. Đổi đơn vị và tránh đếm header hai lần

Một luồng giả lập có 25 thông điệp/giây. Mỗi thông điệp chứa 18 B dữ liệu, 10 B header ứng dụng và 80 B envelope đã gồm các lớp bên ngoài ứng dụng tại điểm đếm. Không có thông điệp khác, không có baseline.

1. Tính byte/giây và bit/giây trước dự phòng.
2. Sau dự phòng 25%, nhu cầu có vượt ngân sách 3.000 B/s không?
3. Có cộng thêm 8 B UDP và 40 B IPv6 vào mỗi thông điệp nữa không?

<details>
<summary>Đáp án và cách kiểm tra</summary>

Một thông điệp là 18 + 10 + 80 = 108 B.

- Nhu cầu cơ sở: 108 × 25 = 2.700 B/s.
- Đổi sang bit: 2.700 × 8 = 21.600 bit/s.
- Nhu cầu kế hoạch: ceil(2.700 × 1,25) = 3.375 B/s.
- 3.375 > 3.000, nên không đạt cổng trung bình đã cho.

Không cộng UDP/IPv6 lần nữa vì envelope đã bao gồm phần ngoài ứng dụng tại ranh giới của đề. Nếu envelope trong một dự án khác không bao gồm chúng, phải định nghĩa lại ranh giới trước; không sao chép cách cộng máy móc.

</details>

### Bài 2. Ma trận bất đối xứng

Có ba máy khách với ID 0, 1, 2. Các hàng người nhận thực thể lần lượt là:

```text
người 0 nhận record của [1]
người 1 nhận record của [0, 2]
người 2 nhận record của [0]
```

Mỗi nhịp snapshot của một người nhận có 156 B cố định và thêm 28 B/record. Tất cả đều vừa một datagram. Nhịp snapshot 20 Hz. Ngoài snapshot, mỗi người nhận 116 B sự kiện ở 2 Hz và 88 B điều khiển ở 1 Hz. Không baseline, không dự phòng trong bài này.

Tính tổng cạnh, download cơ sở từng máy khách, tổng server egress cơ sở và download cơ sở nặng nhất.

<details>
<summary>Đáp án và cách kiểm tra</summary>

Số record của từng hàng là [1, 2, 1], tổng cạnh bằng 4.

- k = 1: snapshot 184 B; download = 184 × 20 + 232 + 88 = 4.000 B/s.
- k = 2: snapshot 212 B; download = 212 × 20 + 232 + 88 = 4.560 B/s.
- Ba liên kết có tốc độ [4.000, 4.560, 4.000] B/s.
- Server gửi tổng 12.560 B/s.
- Máy khách nặng nhất nhận 4.560 B/s, không phải 12.560/3.

Mã chính có fixture `irregular` kiểm tra đúng tổng cạnh và server egress này. Chia đều tổng byte cho ba người chỉ dùng được như thống kê trung bình, không thay cho kiểm tra máy khách nặng nhất.

</details>

### Bài 3. Biên đóng gói

Một datagram snapshot có trần 1.200 B tính cả envelope 80 B, header ứng dụng 12 B và thế giới chung 64 B. Record thực thể là 28 B. Mỗi datagram đều lặp các phần cố định; snapshot phát 20 Hz. Chưa tính sự kiện, điều khiển hay dự phòng.

1. Tính số record vừa một datagram.
2. Với 37 và 38 record, tính số datagram/nhịp, byte/nhịp và B/s.
3. Vì sao thêm một record không chỉ thêm 560 B/s?

<details>
<summary>Đáp án và cách kiểm tra</summary>

Phần cố định là 80 + 12 + 64 = 156 B. Sức chứa record là floor((1.200 − 156)/28) = 37.

| Record | Datagram/nhịp | Byte/nhịp | B/s ở 20 Hz |
|---:|---:|---:|---:|
| 37 | 1 | 37 × 28 + 156 = 1.192 | 23.840 |
| 38 | 2 | 38 × 28 + 2 × 156 = 1.376 | 27.520 |

Mức tăng là 184 B/nhịp, tức 3.680 B/s. Trong đó có 28 B record mới và 156 B phần cố định của datagram thứ hai. Giá trị 560 B/s chỉ là 28 × 20, bỏ mất datagram mới.

</details>

### Bài 4. Baseline trung bình và burst

Mỗi người mới cần baseline 6.000 B nội dung. Trần mỗi datagram là 1.200 B, gồm envelope 80 B và header baseline 12 B. Có hai người mới mỗi batch; batch bắt đầu cách hai giây. Giới hạn lịch là hai datagram baseline mỗi người trong mỗi cửa sổ 100 ms.

Không tính lưu lượng đều hoặc dự phòng trong bài này.

1. Tính danh sách kích thước datagram và tổng byte một baseline.
2. Tính baseline trung bình server gửi thêm mỗi giây.
3. Tính lượng baseline tối đa server gửi trong một cửa sổ lịch.
4. Scheduler cần bao nhiêu cửa sổ để phát hết cho mỗi người? Có thể khẳng định bên nhận hoàn tất trong thời gian đó không?

<details>
<summary>Đáp án và cách kiểm tra</summary>

Sức chứa nội dung/mảnh là 1.200 − 80 − 12 = 1.108 B. Năm mảnh đầy mang 5.540 B nội dung; còn 460 B. Kích thước sáu datagram là [1.200, 1.200, 1.200, 1.200, 1.200, 552].

- Tổng một baseline: 6.552 B.
- Trung bình server: 2 × 6.552 / 2 = 6.552 B/s.
- Cửa sổ lịch nặng nhất: 2 người × 2 mảnh × 1.200 = 4.800 B.
- Mỗi người cần ceil(6/2) = 3 cửa sổ, tương ứng 300 ms theo lịch phát.

Không được kết luận nhận xong sau 300 ms: dữ kiện không chứa độ trễ, mất gói, hàng đợi transport hay xử lý bên nhận. Ngoài ra, quota theo cửa sổ cố định chưa tự chứng minh cận cho mọi cửa sổ trượt.

</details>

### Bài 5. Quyết định cho một phòng 10 người

Xét riêng dedicated server với 10 máy khách, mỗi người thấy chín người khác. Cho các dữ kiện đã đóng gói:

- Snapshot mỗi người: 408 B, 20 Hz.
- Batch sự kiện mỗi người: 116 B, 2 Hz.
- Điều khiển: 88 B, 1 Hz mỗi chiều.
- Input mỗi người: 104 B, 30 Hz.
- Hai người mới mỗi hai giây; mỗi baseline 6.552 B tổng cộng, tối đa 2.400 B/người trong một cửa sổ lịch 100 ms.
- N = 10 đã bao gồm người mới. Tính tải đều đủ 10 người cùng phần baseline thêm.
- Dự phòng byte 25%, cộng rồi làm tròn một lần.
- Ngân sách trung bình: server gửi 175.000; server nhận 70.000; máy khách nhận 22.400; máy khách gửi 5.600 B/s.
- Ngân sách cửa sổ: server gửi 25.500; server nhận 10.000; máy khách nhận 5.240; máy khách gửi 960 B.
- Các luồng tuần hoàn không phát bù: trong cửa sổ có tối đa hai snapshot, một batch sự kiện, một điều khiển và ba input.
- Bài này chỉ quyết định theo tám cổng byte, không có cổng CPU.

Tính nhu cầu cả bốn chiều ở trung bình và cửa sổ. Phòng này có qua các cổng đã cho không?

<details>
<summary>Đáp án và cách kiểm tra</summary>

Download cơ sở mỗi người là 408 × 20 + 116 × 2 + 88 = 8.480 B/s. Upload cơ sở là 104 × 30 + 88 = 3.208 B/s.

| Nhu cầu | Phép tính trước khi kết luận | Kết quả |
|---|---|---:|
| Server gửi trung bình | (10 × 8.480 + 2 × 6.552/2) × 1,25 | 114.190 B/s |
| Server nhận trung bình | 10 × 3.208 × 1,25 | 40.100 B/s |
| Máy khách nhận trung bình | (8.480 + 6.552/2) × 1,25 | 14.695 B/s |
| Máy khách gửi trung bình | 3.208 × 1,25 | 4.010 B/s |
| Server gửi cửa sổ | (10 × (2 × 408 + 116 + 88) + 4.800) × 1,25 | 18.750 B |
| Server nhận cửa sổ | 10 × (3 × 104 + 88) × 1,25 | 5.000 B |
| Máy khách nhận cửa sổ | (2 × 408 + 116 + 88 + 2.400) × 1,25 | 4.275 B |
| Máy khách gửi cửa sổ | (3 × 104 + 88) × 1,25 | 500 B |

Cả tám đều không vượt giới hạn tương ứng nên qua các cổng byte của đề. Kết luận không bao gồm CPU, tick, bộ nhớ, transport thật hay chất lượng chơi; các cổng ấy chưa được cho trong ca độc lập này.

</details>

### Bài 6. CPU thành cổng độc lập

Một mô hình vườn có 5–20 người, mỗi người nhận đúng bốn record từ xa. Sau khi cộng mọi công việc giả lập và baseline trung bình, CPU trước dự phòng là:

```text
CPU cơ sở = 24.120 + 2.702N µs/giây
CPU kế hoạch = ceil(CPU cơ sở × 1,25)
```

Ngân sách CPU là 80.000 µs/giây. Không xét cổng mạng trong bài này.

1. Tính CPU kế hoạch tại N = 14 và N = 15.
2. Tìm N lớn nhất đạt cổng CPU trong miền 5–20.
3. Nếu N = 14 đạt, có thể khẳng định mọi tick 30 Hz đều đúng hạn không?

<details>
<summary>Đáp án và cách kiểm tra</summary>

- N = 14: CPU cơ sở = 24.120 + 2.702 × 14 = 61.948 µs/giây; sau dự phòng = 77.435 µs/giây.
- N = 15: CPU cơ sở = 64.650 µs/giây; sau dự phòng = ceil(80.812,5) = 80.813 µs/giây.

Trong miền đã cho, biểu thức tăng theo N nên N lớn nhất đạt cổng CPU là 14. Có thể kiểm tra bằng bất đẳng thức ceil(30.150 + 3.377,5N) ≤ 80.000.

Không khẳng định mọi tick đúng hạn. Đây là tổng trung bình trong giây với hệ số giả lập, chưa chứa phân bố công việc theo tick. Cũng chưa có cổng mạng, bộ nhớ hoặc trải nghiệm nên không được gọi 14 là giới hạn hoàn chỉnh của sản phẩm.

</details>

## Câu hỏi tự kiểm tra

Trả lời ngắn bằng lời của bạn trước khi mở phần đối chiếu.

1. Vì sao một snapshot dùng chung buffer cho 12 máy khách vẫn có thể tốn 12 lượt truyền?
2. Khác biệt giữa số thực thể tồn tại và số bản record được giao là gì?
3. Khi nào công thức N × (N − 1) không còn mô tả đúng egress?
4. Vì sao 25% dự phòng không tương đương đã kiểm thử mất gói 25%?
5. Một trung bình 6.552 B/s có xác định được lượng byte trong 100 ms không?
6. Tại sao giảm snapshot chưa chắc tăng ứng viên trên 17 ở cấu hình interest bốn record?
7. Sau khi đổi pipeline transport, những ô nào cần xem lại?
8. Qua 2.346 assertion có chứng minh trò chơi thật hỗ trợ 13 người không?

<details>
<summary>Đối chiếu tự kiểm tra</summary>

1. Buffer dùng chung có thể giảm sao chép CPU. Mỗi người nhận unicast vẫn cần byte trên liên kết tương ứng.
2. Một thực thể có thể được giao cho nhiều người. Chi phí fan-out tính theo tổng bản giao, không chỉ số đối tượng duy nhất.
3. Khi không phải ai cũng thấy nhau, có tự gửi record của chính mình, có thực thể không gắn với người chơi, dùng mô hình host khác hoặc thay loại dữ liệu chuyển tiếp. Phải trở về đồ thị và giao thức thực.
4. Dự phòng chỉ là hệ số nhu cầu. Transport có xác nhận, truyền lại và điều khiển lưu lượng với hành vi không được mô phỏng bởi một phép nhân.
5. Không. Cần hợp đồng phát, kích thước từng datagram và lịch/burst; cùng trung bình có thể phân bố rất khác nhau.
6. 18 người bị chặn bởi server nhận trung bình 72.180 B/s > 70.000 B/s. Snapshot đi chiều xuống, không phải nguyên nhân trực tiếp của cổng đó.
7. Envelope tại ranh giới đo, giới hạn payload/datagram, số mảnh, xác nhận/truyền lại liên quan, CPU và lịch thực. Không chỉ đổi một ô byte payload.
8. Không. Assertion kiểm tra tính nhất quán của mô hình giả lập trong miền dữ kiện. Thiết bị, engine, mạng, tick và trải nghiệm chưa được chứng minh.

</details>

## Checklist nghiệm thu / rà soát

Dùng danh sách này cho một lần rà soát ngân sách của dự án:

- [ ] Đã ghi rõ N tính ai, có host hay dedicated server và dữ liệu tự thân được gửi ở đâu.
- [ ] Mỗi tốc độ có đơn vị, chiều truyền, điểm đếm và khoảng lấy mẫu.
- [ ] Payload và envelope không bị thiếu hoặc cộng hai lần.
- [ ] Từng loại thông điệp có cận kích thước, tần suất và ngữ nghĩa khi vượt cận.
- [ ] Có đồ thị hoặc cận người nhận đủ cho cảnh đông, không chỉ k trung bình.
- [ ] Đã tính số datagram bằng ceil và kiểm tra biên trước/sau khi thêm mảnh.
- [ ] Server out, server in, client out, client in được so với đúng ngân sách riêng.
- [ ] Baseline có byte sau đóng gói, quota lịch và giới hạn số lượt vào; N không cộng trùng.
- [ ] Trung bình và cửa sổ ngắn đều được kiểm tra; giới hạn cố định/trượt không bị lẫn.
- [ ] Dự phòng và tỷ lệ phân bổ là chính sách có nhãn, không được báo cáo như số đo mất gói.
- [ ] CPU trung bình, đỉnh tick, bộ nhớ và xử lý máy khách có bằng chứng riêng hoặc được đánh dấu chưa xác minh.
- [ ] Kết luận ghi rõ miền duyệt, giả định và cổng đang chặn ứng viên kế tiếp.
- [ ] Mọi thay đổi schema, interest, pipeline hay nhịp phát đều có bước tính lại.
- [ ] Chỉ công bố giới hạn hỗ trợ sau khi đối chiếu bản build và điều kiện trải nghiệm mục tiêu.

**Chốt lại:** Đừng bắt đầu bằng câu “một phòng nên có bao nhiêu người?”. Hãy bắt đầu bằng “mỗi loại dữ liệu đi từ ai tới ai, bao nhiêu byte, theo lịch nào và được so với giới hạn nào?”. Giới hạn số người chơi là kết quả của các hợp đồng đó cùng bằng chứng thực tế, không phải một con số lấy từ băng thông danh nghĩa.

## Tài liệu tham khảo

Các tài liệu sau dùng để đối chiếu nguyên lý và cấu hình. Chúng không cung cấp các số giả định của vườn trong bài.

1. [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768.html). Đối chiếu cấu trúc header UDP và phạm vi bảo đảm của giao thức; không dùng nó để coi toàn bộ overhead trò chơi chỉ là 8 B.
2. [RFC 8200 — Internet Protocol, Version 6 Specification](https://www.rfc-editor.org/rfc/rfc8200.html). Đối chiếu header IPv6 cố định và phân biệt phần mở rộng; số header không thay cho việc xác định ranh giới đo.
3. [RFC 8085 — UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085.html). Đọc các phần về kiểm soát lưu lượng, kích thước thông điệp và burst; bài toán ngân sách không thay việc transport phải tuân thủ cơ chế phù hợp.
4. [RFC 8899 — Packetization Layer Path MTU Discovery for Datagram Transports](https://www.rfc-editor.org/rfc/rfc8899.html). Nền tảng để hiểu vì sao kích thước datagram theo đường đi là vấn đề riêng; không có một trần payload chung cho mọi triển khai.
5. [Unity Transport 2.4 — Pipelines](https://docs.unity3d.com/Packages/com.unity.transport@2.4/manual/pipelines-usage.html). Ví dụ tài liệu engine/transport cần đối chiếu khi chọn pipeline, giới hạn payload và cách xử lý thông điệp lớn. Nội dung bài không triển khai hay kiểm chứng pipeline Unity.
6. [Godot 4.5 — MultiplayerSynchronizer](https://docs.godotengine.org/en/4.5/classes/class_multiplayersynchronizer.html). Đối chiếu các cơ chế visibility theo peer. Trần bốn record vẫn phải đến từ thiết kế và dữ kiện trò chơi, không tự xuất hiện vì dùng node này.
