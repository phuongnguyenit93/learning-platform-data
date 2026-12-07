# Quan hệ giữa lịch thực thi và kết quả quan sát được

## Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả mô hình **Kahn Process Network (KPN)** với các process xác định và các kênh FIFO truyền token.
- Giải thích vì sao trong KPN cổ điển, thay đổi lịch chạy hoặc mức độ xen kẽ giữa các process không làm thay đổi chuỗi giá trị được phát trên từng kênh đầu ra.
- Phân biệt **kết quả logic**, **thứ tự trên một kênh**, **thứ tự xen kẽ giữa nhiều kênh** và **thời điểm kết quả xuất hiện**.
- Nhận diện các giả định tạo nên tính xác định: process tuần tự, đọc blocking, ghi không chặn trên kênh không giới hạn và không quan sát trạng thái rỗng của kênh.
- Phân tích vai trò của fairness, deadlock, vòng phản hồi, buffer hữu hạn và backpressure đối với tiến triển của mạng.
- Nhận biết khi nào `select`, trạng thái dùng chung, tác dụng phụ hoặc dữ liệu ngoài làm kết quả phụ thuộc lịch thực thi.
- Hiện thực một ví dụ KPN nhỏ bằng Java với các kênh FIFO và giải thích giới hạn khi chuyển sang hệ thống streaming thực tế.

Trong **Dataflow Programming**, các process giao tiếp bằng dữ liệu thay vì gọi trực tiếp nhau theo một trình tự điều khiển cố định. Một câu hỏi quan trọng là: **nếu bộ lập lịch thay đổi thứ tự chạy các process, chương trình có còn tạo ra cùng kết quả không?** Mô hình **Kahn Process Networks (KPN)** đưa ra một cách trả lời mạnh: với những giả định nhất định, mạng có thể chạy bất đồng bộ, các process được xen kẽ theo nhiều lịch khác nhau, nhưng chuỗi dữ liệu đầu ra trên từng kênh vẫn giống nhau.

Tính chất này rất hữu ích khi thiết kế hệ thống song song và phân tán. Nó cho phép tách việc chứng minh kết quả logic khỏi việc tối ưu lịch thực thi. Tuy nhiên, cần phân biệt **giá trị đầu ra cuối cùng** với thời điểm giá trị xuất hiện, thứ tự log giữa nhiều process và những tác dụng phụ bên ngoài đồ thị.

## 1. Mô hình Kahn Process Network

Một KPN gồm:

- **Process:** một thành phần xử lý tuần tự, nhận token từ các kênh đầu vào, tính toán và ghi token ra các kênh đầu ra.
- **Channel:** một kênh truyền một chiều có thứ tự FIFO (*first in, first out*). Token được đọc theo đúng thứ tự đã ghi.
- **Network:** tập process được nối với nhau bằng các channel, có thể tạo thành DAG hoặc có chu trình phản hồi.
- **Scheduler:** cơ chế quyết định process nào được chạy tại một thời điểm.

Trong mô hình cổ điển, channel thường là kết nối **điểm-điểm** từ một process ghi đến một process đọc. Nếu nhiều nguồn cần hợp nhất, ta biểu diễn phép hợp nhất bằng một process riêng thay vì ngầm coi một channel là nơi nhiều writer có thể ghi đồng thời.

```mermaid
flowchart LR
    SRC_A["Process A"] -->|"FIFO channel"| JOIN["Process C"]
    SRC_B["Process B"] -->|"FIFO channel"| JOIN
    JOIN -->|"FIFO channel"| SINK["Process D"]
```

Trong mô hình KPN cổ điển:

1. Mỗi process có hành vi **xác định**: cùng các chuỗi token đầu vào thì tạo cùng các chuỗi token đầu ra.
2. Process đọc token theo thứ tự FIFO; nếu kênh chưa có token, thao tác đọc **bị chặn** cho đến khi có dữ liệu.
3. Ghi token vào channel không bị chặn bởi dung lượng kênh vì mô hình lý thuyết giả định **buffer không giới hạn**.
4. Process không được kiểm tra “kênh hiện có bao nhiêu token” hoặc chọn đọc kênh nào chỉ vì kênh đó đang sẵn sàng. Nó thực hiện thao tác đọc trên một đầu vào theo logic tuần tự đã định nghĩa.
5. Các process có thể chạy xen kẽ hoặc đồng thời; thứ tự lập lịch không phải một phần của dữ liệu nghiệp vụ.

Các giả định trên là nền tảng của kết quả về **schedule independence**. Nếu thay đổi một giả định, ví dụ cho phép process chọn ngẫu nhiên kênh đang sẵn sàng, kết quả có thể không còn xác định.

### 1.1. Process là phép biến đổi trên luồng

Có thể xem một process như một hàm biến đổi từ các luồng đầu vào thành luồng đầu ra:

\[
P : (S_1,S_2,\ldots,S_n) \rightarrow (T_1,T_2,\ldots,T_m)
\]

`S_i` và `T_j` là các chuỗi token, không phải chỉ một giá trị đơn. Process có thể đọc nhiều token trước khi phát một token, hoặc phát nhiều token cho một lần nhận dữ liệu, tùy thuật toán.

Ví dụ process cộng theo cặp:

```text
Đọc một token từ A
Đọc một token từ B
Phát tổng ra C
Lặp lại
```

Process này ghép token theo **vị trí trong mỗi luồng**. Nếu A phát `1, 2, 3` và B phát `10, 20, 30`, đầu ra là `11, 22, 33`. Việc token của A và B đến sớm hay muộn không làm thay đổi cặp thứ nhất, thứ hai, thứ ba vì mỗi channel giữ thứ tự FIFO và process luôn đọc theo cùng quy tắc.

### 1.2. Blocking read và non-blocking write

Đây là điểm khác biệt quan trọng giữa KPN lý thuyết và nhiều pipeline dùng queue hữu hạn:

| Thao tác | KPN cổ điển | Ý nghĩa |
| --- | --- | --- |
| Đọc từ channel có token | Trả token đầu hàng đợi | Không thay đổi thứ tự FIFO |
| Đọc từ channel rỗng | Chờ đến khi có token | Process không tự chọn kênh khác chỉ vì kênh kia đang có dữ liệu |
| Ghi vào channel | Thêm token vào cuối hàng đợi, không chờ dung lượng | Channel được giả định không giới hạn |
| Ghi vào channel hữu hạn đã đầy | Không thuộc giả định KPN cổ điển | Có thể làm process bị chặn khi ghi |

Một process có thể bị chặn vì **đang cần dữ liệu chưa đến**. Điều này không có nghĩa scheduler đã chọn sai; có thể process nguồn chưa được chạy hoặc mạng có phụ thuộc vòng chưa được khởi tạo.

## 2. Vì sao thay đổi lịch thực thi không đổi chuỗi đầu ra?

Xét ba process:

- `A` phát luồng `[1, 2, 3]`.
- `B` phát luồng `[10, 20, 30]`.
- `C` đọc một token từ A, một token từ B, rồi phát tổng ra O.

```mermaid
flowchart LR
    A["A: 1, 2, 3"] --> CA["Channel A"]
    B["B: 10, 20, 30"] --> CB["Channel B"]
    CA --> C["C: đọc A rồi B, cộng"]
    CB --> C
    C --> OUT["O: 11, 22, 33"]
```

Hai lịch chạy có thể rất khác nhau.

**Lịch 1 — A chạy trước:**

```text
1. A ghi 1, 2, 3 vào channel A.
2. C đọc 1 từ A rồi đọc 10 từ B; phát 11.
3. C đọc 2 từ A rồi đọc 20 từ B; phát 22.
4. C đọc 3 từ A rồi đọc 30 từ B; phát 33.
```

**Lịch 2 — C và B được xen kẽ trước khi A hoàn tất:**

```text
1. C bắt đầu đọc A và chờ vì channel A đang rỗng.
2. B ghi 10 vào channel B.
3. A ghi 1 vào channel A.
4. C nhận 1 từ A, nhận 10 từ B; phát 11.
5. A và B tiếp tục ghi các token còn lại; C xử lý từng cặp.
```

Thời điểm process bị chặn và được đánh thức khác nhau, nhưng thứ tự token trên mỗi channel không đổi. Process C vẫn đọc cặp `(1,10)`, `(2,20)`, `(3,30)`. Vì vậy, chuỗi đầu ra của O vẫn là:

\[
[11,22,33]
\]

### 2.1. Lập luận bằng các chuỗi tiền tố

Giả sử process `C` đã đọc được `k` token từ A và `k` token từ B. Do hai channel FIFO, các token đã đọc là đúng `k` phần tử đầu của từng luồng. Vì logic của C xác định, nó đã phát đúng `k` kết quả đầu tiên.

Lịch chạy chỉ quyết định **khi nào** C có thể đọc thêm token thứ `k+1`; lịch không thể thay đổi token nào đứng ở vị trí `k+1` trên mỗi channel. Do đó, mọi lịch chạy hợp lệ đều tạo cùng các tiền tố đầu ra, miễn là process được cấp cơ hội tiếp tục chạy và các đầu vào cần thiết cuối cùng xuất hiện.

Với mạng tổng quát, các process xác định được xem như những phép biến đổi luồng. Ngữ nghĩa mạng có thể mô tả bằng các phương trình luồng và nghiệm cố định nhỏ nhất (*least fixed point*) của chúng. Kết quả lý thuyết cốt lõi là **ngữ nghĩa luồng không phụ thuộc vào thứ tự lập lịch** khi các giả định KPN được giữ nguyên. Không cần mọi process chạy đồng thời; chạy tuần tự theo một lịch hợp lệ cũng có thể cho cùng chuỗi giá trị.

### 2.2. Điều gì vẫn có thể thay đổi?

Schedule independence nói về **chuỗi giá trị trên từng kênh đầu ra**. Nó không khẳng định mọi khía cạnh quan sát đều giống nhau:

| Đại lượng quan sát | Có thể đổi theo lịch? | Giải thích |
| --- | --- | --- |
| Chuỗi token trên một channel | Không, theo giả định KPN | FIFO và process xác định bảo toàn thứ tự/giá trị |
| Kết quả logic của process downstream | Không, nếu chỉ phụ thuộc các luồng đó | Cùng chuỗi đầu vào tạo cùng chuỗi đầu ra |
| Thời điểm token xuất hiện | Có | Scheduler và tốc độ process khác nhau |
| Số token đang chờ trong buffer | Có | Một lịch có thể chạy producer trước, lịch khác chạy consumer trước |
| Thứ tự xen kẽ log từ nhiều process | Có | Các process có thể ghi log theo thứ tự thời gian khác nhau |
| Độ trễ đầu-cuối và throughput thực tế | Có | Phụ thuộc tài nguyên, queue, I/O và lịch |
| Kết quả của tác dụng phụ dùng chung | Không được KPN bảo đảm | Phụ thuộc hợp đồng của tài nguyên bên ngoài |

Ví dụ, nếu A ghi log `A1`, `A2` và B ghi log `B1`, `B2`, log tổng hợp có thể là `A1, B1, A2, B2` hoặc `B1, A1, B2, A2`. Điều đó không mâu thuẫn với tính xác định của KPN nếu log không phải là một channel dữ liệu được định nghĩa trong ngữ nghĩa mạng.

## 3. Điều kiện để tính xác định được giữ

Không thể chỉ nhìn thấy các mũi tên trên sơ đồ rồi kết luận mạng có kết quả độc lập với lịch. Cần kiểm tra các điều kiện sau.

### 3.1. Process xác định và tuần tự

Mỗi process phải có quy tắc rõ ràng về:

- Cổng nào được đọc và thứ tự đọc.
- Cách tính toán dựa trên token đã đọc.
- Cổng nào được ghi và thứ tự phát token.
- Cách xử lý trạng thái nội bộ và điều kiện kết thúc.

Nếu cùng một luồng đầu vào nhưng process dùng số ngẫu nhiên, đồng hồ hiện tại hoặc trạng thái chia sẻ thay đổi theo thread, nó không còn là một phép biến đổi xác định chỉ từ luồng đầu vào.

Một process có thể có trạng thái nội bộ mà vẫn xác định: trạng thái ban đầu và quy tắc chuyển trạng thái phải cố định, đồng thời mọi cập nhật phải được thực hiện theo thứ tự do ngữ nghĩa process quy định.

### 3.2. Kênh FIFO

FIFO bảo đảm consumer nhận các token theo đúng thứ tự producer ghi. Nếu transport đổi thứ tự, bỏ token hoặc nhân đôi token mà không có lớp khôi phục, giả định kênh không còn được giữ.

Với hệ thống phân tán, cần biết thứ tự được bảo đảm ở phạm vi nào:

- Theo từng partition?
- Theo từng key?
- Theo từng producer?
- Hay toàn bộ topic?

Không nên suy ra thứ tự toàn cục nếu nền tảng chỉ bảo đảm thứ tự trong một partition.

### 3.3. Không quan sát trạng thái rỗng hoặc chọn kênh theo availability

Trong KPN cổ điển, process đọc từ một channel cụ thể và chờ nếu channel chưa có token. Process không được viết logic như:

```text
Nếu A đang có dữ liệu thì đọc A
Ngược lại nếu B đang có dữ liệu thì đọc B
```

Điều kiện “A đang có dữ liệu” khiến hành vi phụ thuộc lịch chạy của producer và trạng thái tạm thời của buffer. Một process dùng `select` để đọc kênh sẵn sàng trước có thể tạo chuỗi đầu ra khác khi scheduler thay đổi.

### 3.4. Không đưa side effect không xác định vào phép tính

Các nguồn làm kết quả phụ thuộc môi trường gồm:

- `now()` hoặc đọc đồng hồ hệ thống trong lúc process chạy.
- Số ngẫu nhiên không được seed/cấp từ đầu vào.
- Đọc một cấu hình hoặc bản ghi database thay đổi giữa các lần chạy.
- Nhiều process ghi vào một biến dùng chung mà không có thứ tự nghiệp vụ.
- Gửi thanh toán, email hoặc lệnh điều khiển có tác dụng phụ và bị retry.

Cách thiết kế thường tốt hơn là biến dữ liệu môi trường thành **token đầu vào có phiên bản**, giữ phép tính lõi xác định, rồi đặt các thao tác I/O tại ranh giới có chính sách retry/idempotency rõ ràng.

## 4. Một ví dụ làm mất tính xác định: merge theo kênh sẵn sàng

Giả sử A phát `[A1, A2]`, B phát `[B1, B2]`. Process M chọn đọc bất kỳ kênh nào đang có dữ liệu:

```text
while còn dữ liệu:
    channel = select_channel_that_is_ready(A, B)
    output.write(channel.read())
```

Nếu A được chạy trước, một kết quả có thể là:

```text
A1, A2, B1, B2
```

Nếu B được chạy trước, kết quả có thể là:

```text
B1, A1, B2, A2
```

Các token trên từng channel vẫn theo FIFO, nhưng **chuỗi hợp nhất M** phụ thuộc lịch. Đây là một process không xác định theo mô hình KPN cổ điển vì nó quan sát channel nào sẵn sàng.

```mermaid
flowchart LR
    A["A: A1, A2"] --> M["M: select kênh sẵn sàng"]
    B["B: B1, B2"] --> M
    M --> OUT["Chuỗi interleaving"]
```

### 4.1. Làm cho merge có quy tắc xác định

Nếu cần kết quả ổn định, có thể chọn một quy tắc không dựa vào thời điểm đến:

- **Luân phiên theo thứ tự cố định:** đọc một token từ A, rồi một token từ B, lặp lại. Process có thể chờ A dù B đã có dữ liệu; đổi lại chuỗi kết quả xác định.
- **Ghép theo khóa:** chờ `A(key)` và `B(key)` rồi phát cặp cùng key.
- **Sắp xếp theo sequence/event time:** lưu dữ liệu tạm và phát theo thứ tự được định nghĩa, cần biết điều kiện an toàn để phát phần tử tiếp theo.
- **Dùng watermark hoặc tín hiệu hoàn tất:** khi đã biết không còn phần tử sớm hơn theo hợp đồng, có thể phát kết quả có thứ tự.

Mỗi cách có trade-off. Luân phiên cố định có thể làm một nhánh chậm giữ nhịp cả merge; ghép theo khóa cần buffer và timeout; sắp xếp theo thời gian cần lưu state và chấp nhận độ trễ.

## 5. Lịch thực thi, fairness và tiến triển

Schedule independence không có nghĩa scheduler không quan trọng. Lịch vẫn ảnh hưởng đến **tiến triển (liveness)** và hiệu năng.

### 5.1. Fairness

Một scheduler công bằng (*fair scheduler*) không để một process liên tục đủ điều kiện chạy bị bỏ đói vô hạn. Nếu một process luôn có dữ liệu cần thiết và có thể tiếp tục, fairness giúp nó cuối cùng được thực thi.

Nếu scheduler cứ chạy một process khác mãi, kết quả đúng về mặt lý thuyết có thể không bao giờ được phát ra trong thực tế. Đây là khác biệt giữa:

- **Safety:** những kết quả đã phát có đúng theo ngữ nghĩa không?
- **Liveness:** hệ thống có tiếp tục tạo tiến triển và cuối cùng phát kết quả cần thiết không?

KPN tập trung vào ngữ nghĩa xác định của luồng. Một runtime vẫn cần chính sách lập lịch để đảm bảo tiến triển và sử dụng tài nguyên hợp lý.

### 5.2. Deadlock trong mạng có chu trình

Xét hai process:

```text
P1: đọc A, rồi ghi B
P2: đọc B, rồi ghi A
```

Nếu cả hai channel A và B ban đầu rỗng, P1 chờ đọc A, P2 chờ đọc B. Không process nào có thể tạo token đầu tiên:

```mermaid
flowchart LR
    P1["P1: read A"] -->|"write B"| B["Channel B"]
    B --> P2["P2: read B"]
    P2 -->|"write A"| A["Channel A"]
    A --> P1
```

Mạng bị deadlock do không có token khởi tạo và mỗi process chờ đầu vào trước khi phát đầu ra. Thêm **token khởi tạo (seed)** hoặc thay đổi logic để một process có thể phát token ban đầu có thể phá vòng chờ, nếu điều đó phù hợp ý nghĩa thuật toán.

Deadlock không chứng minh kết quả phụ thuộc lịch. Trong ví dụ này, mạng không tiến triển dưới điều kiện khởi tạo đã cho. **Tính xác định không đồng nghĩa với bảo đảm kết thúc.**

### 5.3. Kết thúc, quiescence và chờ dữ liệu

Với luồng hữu hạn, cần có ngữ nghĩa báo kết thúc hoặc số lượng token dự kiến. Nếu một process chờ token thứ tư nhưng nguồn chỉ phát ba token rồi kết thúc mà không gửi tín hiệu đóng, consumer có thể chờ mãi.

Trong hệ thống thực tế, cần phân biệt:

- Nguồn chưa phát token tiếp theo nhưng vẫn còn hoạt động.
- Nguồn đã kết thúc bình thường.
- Nguồn thất bại trước khi phát đủ dữ liệu.
- Một process bị chặn do chờ channel khác trong chu trình.
- Mạng không còn công việc đang chạy nhưng còn token chưa ghép.

Một giao thức kết thúc có thể dùng end-of-stream marker, completion signal, số lượng phần tử dự kiến hoặc trạng thái partition đã đóng. Không được coi “queue đang rỗng tại thời điểm kiểm tra” là bằng chứng rằng nguồn đã kết thúc.

## 6. Kênh không giới hạn và hệ thống có buffer hữu hạn

KPN cổ điển giả định channel có dung lượng không giới hạn và thao tác ghi không chặn. Hệ thống triển khai thật thường dùng queue hữu hạn để giới hạn bộ nhớ. Sự thay đổi này có ảnh hưởng quan trọng.

```mermaid
flowchart LR
    P["Producer"] --> Q["Buffer hữu hạn"]
    Q --> C["Consumer"]
    Q --> FULL{"Queue đầy?"}
    FULL -->|"Có"| BLOCK["Producer bị chặn khi ghi"]
    FULL -->|"Không"| C
```

Khi queue đầy, producer có thể bị chặn ở thao tác **ghi**, tạo thêm một phụ thuộc ngược từ consumer về producer. Điều này không tồn tại trong mô hình KPN với ghi không chặn.

### 6.1. Ví dụ về thay đổi tiến triển

Một mạng có chu trình có thể chạy được với channel không giới hạn nhưng deadlock khi channel hữu hạn:

1. P1 và P2 đã có dữ liệu đầu vào để tiếp tục.
2. P1 ghi nhiều token vào channel B; P2 cũng ghi nhiều token vào channel A.
3. Nếu cả hai channel có dung lượng nhỏ và đầy trước khi process quay lại thao tác đọc, cả hai có thể bị chặn khi ghi.
4. Không process nào đọc để giải phóng chỗ; mạng deadlock.

Đây là lý do **không thể mặc nhiên thay channel KPN không giới hạn bằng bounded queue rồi tuyên bố mọi tính chất tiến triển vẫn giữ nguyên**.

Với một DAG hữu hạn, bounded queue thường có thể được sử dụng an toàn hơn nếu có consumer tiếp tục chạy và không có phụ thuộc vòng. Nhưng vẫn cần xem xét dung lượng, burst, việc consumer lỗi và các ràng buộc tài nguyên.

### 6.2. Backpressure và thay đổi ngữ nghĩa quan sát

Backpressure hữu ích để kiểm soát memory và tải, nhưng nó làm producer phải chờ khả năng tiếp nhận. Nếu chỉ thêm chặn ghi mà giữ nguyên process xác định, thứ tự token có thể vẫn được bảo toàn trong một số cấu hình; tuy nhiên, **thời điểm phát, khả năng tiến triển và deadlock** có thể khác. Nếu overflow policy bỏ token hoặc thay bằng giá trị mới nhất, chuỗi dữ liệu đầu ra chắc chắn có thể thay đổi.

| Cơ chế | Tác động chính |
| --- | --- |
| Bounded FIFO + block | Giới hạn bộ nhớ; có thể tạo phụ thuộc chặn ghi và deadlock |
| Backpressure theo demand | Điều tiết tốc độ phát; latency có thể tăng |
| Drop latest/drop oldest | Thay đổi tập hoặc chuỗi token được xử lý |
| Coalesce/latest-value | Nhiều cập nhật được hợp nhất thành một giá trị |
| Durable queue/log | Tách nhịp producer-consumer, đổi lại cần quản lý retention và replay |

Vì vậy, khi nói “kết quả không đổi theo lịch”, phải nêu rõ **đang xét KPN lý thuyết** hay **một runtime có buffer hữu hạn và overflow policy cụ thể**.

## 7. Java: minh họa process xác định với FIFO channel

Ví dụ sau dùng `LinkedBlockingQueue` không khai báo capacity, đại diện gần đúng cho FIFO không giới hạn trong một JVM. Hai source phát luồng số; process cộng đọc tuần tự một phần tử từ mỗi kênh; sink in kết quả.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnScheduleDemo {
    record Token(int value) {}

    static void source(BlockingQueue<Token> output, int... values) {
        for (int value : values) {
            output.offer(new Token(value)); // FIFO, queue khong gioi han
        }
    }

    static void addPairs(
        BlockingQueue<Token> left,
        BlockingQueue<Token> right,
        BlockingQueue<Token> output,
        int count
    ) throws InterruptedException {
        for (int i = 0; i < count; i++) {
            int a = left.take().value();   // Blocking read
            int b = right.take().value();  // Blocking read
            output.offer(new Token(a + b));
        }
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<Token> channelA = new LinkedBlockingQueue<>();
        BlockingQueue<Token> channelB = new LinkedBlockingQueue<>();
        BlockingQueue<Token> output = new LinkedBlockingQueue<>();

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            Future<?> sourceA = pool.submit(
                () -> source(channelA, 1, 2, 3));
            Future<?> sourceB = pool.submit(
                () -> source(channelB, 10, 20, 30));
            Future<?> adder = pool.submit(() -> {
                addPairs(channelA, channelB, output, 3);
                return null;
            });

            for (int i = 0; i < 3; i++) {
                System.out.println(output.take().value());
            }

            sourceA.get();
            sourceB.get();
            adder.get();
        } finally {
            pool.shutdown();
        }
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac KpnScheduleDemo.java
java KpnScheduleDemo
```

Kết quả:

```text
11
22
33
```

Thread scheduler có thể chạy source A trước, source B trước hoặc xen kẽ chúng. Process `addPairs` luôn đọc phần tử tiếp theo của A rồi phần tử tiếp theo của B, nên kết quả vẫn là `11, 22, 33`.

**Giới hạn của ví dụ:**

- `LinkedBlockingQueue` không truyền capacity có dung lượng thực tế rất lớn nhưng vẫn bị giới hạn bởi tài nguyên bộ nhớ JVM; nó không phải channel toán học vô hạn.
- Số phần tử `count` được biết trước nên ví dụ không cần end-of-stream marker. Với luồng hữu hạn thực tế cần giao thức kết thúc và xử lý độ dài hai luồng khác nhau.
- Ví dụ chỉ minh họa một process đọc theo thứ tự cố định. Nó không cài đặt toàn bộ mô hình KPN, đặc biệt ngữ nghĩa tiến trình, kênh phân tán và xử lý lỗi.
- `offer` không chờ capacity trong queue này, nhưng điều đó không có nghĩa việc cấp phát bộ nhớ không thể thất bại.

## 8. `CompletableFuture`, Reactive Streams và KPN

KPN là một **mô hình ngữ nghĩa** cho mạng process và channel. `CompletableFuture` và Reactive Streams là các API/mô hình lập trình có thể biểu diễn một số quan hệ dataflow, nhưng không tự động trở thành KPN.

| Đặc điểm | KPN cổ điển | `CompletableFuture` | Reactive Streams |
| --- | --- | --- | --- |
| Đơn vị dữ liệu | Chuỗi token trên channel | Kết quả bất đồng bộ hữu hạn | Chuỗi phần tử |
| Đọc/chờ dữ liệu | Blocking read trên FIFO | Kết hợp kết quả future | Subscriber nhận theo demand |
| Ghi/phát | Không chặn bởi capacity lý thuyết | Hoàn tất future | Publisher phát theo giao thức và demand |
| Backpressure | Không có trong giả định kênh vô hạn | Không tích hợp cho future đơn | Có `request(n)` |
| Schedule independence | Tính chất ngữ nghĩa khi đủ giả định | Có thể giữ với hàm thuần và kết hợp đúng | Phụ thuộc operator, thứ tự, demand và hợp đồng |
| Vòng lặp/luồng vô hạn | Có thể mô hình hóa bằng process và channel | Không phải mô hình stream vô hạn tự nhiên | Phù hợp với luồng phần tử liên tục |

### 8.1. `CompletableFuture`: lịch khác nhau, kết quả thuần vẫn giống

Hai future độc lập có thể hoàn tất theo thứ tự khác nhau:

```java
CompletableFuture<Integer> a =
    CompletableFuture.supplyAsync(() -> 5);
CompletableFuture<Integer> b =
    CompletableFuture.supplyAsync(() -> 6);

CompletableFuture<Integer> result =
    a.thenCombine(b, Integer::sum);
```

Nếu hai phép tính là thuần và `thenCombine` kết hợp đúng hai future, kết quả vẫn là `11` bất kể future nào hoàn tất trước. Nhưng `CompletableFuture` không tự tạo FIFO stream cho vô hạn token, cũng không tự giới hạn số tác vụ đang chờ. Nếu callback ghi vào trạng thái dùng chung hoặc gọi API có tác dụng phụ, thứ tự thực thi vẫn có thể ảnh hưởng hệ thống.

### 8.2. Reactive Streams: demand thay đổi thời điểm phát

Reactive Streams có backpressure qua `Subscription.request(n)`. Subscriber yêu cầu phần tử khi có khả năng nhận; publisher và các operator trung gian phải tuân thủ giao thức. Điều này kiểm soát lượng dữ liệu đang bay, nhưng **không tự bảo đảm schedule independence** cho mọi operator:

- `map` với hàm thuần thường giữ quan hệ giá trị theo từng phần tử.
- `merge` nhiều nguồn có thể xen kẽ phần tử theo lịch đến.
- `zip` ghép theo vị trí, cần xác định quy tắc khi một nguồn kết thúc.
- `combineLatest` dùng giá trị mới nhất; thời điểm cập nhật một nguồn ảnh hưởng tổ hợp được phát.
- `flatMap` với tác vụ bất đồng bộ có thể phát kết quả theo thứ tự hoàn tất nếu không chọn biến thể bảo toàn thứ tự.

Muốn kết quả ổn định, cần chọn operator phù hợp với ngữ nghĩa, định nghĩa key/sequence/event time và kiểm soát side effect. Backpressure chủ yếu giải quyết **tốc độ và lượng dữ liệu đang chờ**, không thay thế quy tắc ghép dữ liệu.

## 9. Tính xác định và tác dụng phụ trong hệ thống thực tế

Một process trong mạng có thể tính đúng chuỗi đầu ra nhưng hệ thống vẫn quan sát được kết quả khác do tác dụng phụ bên ngoài.

Ví dụ hai process cùng ghi vào một tài khoản:

```text
Số dư ban đầu = 100

P1: cộng 20
P2: nhân 2
```

Nếu P1 chạy trước P2: `(100 + 20) × 2 = 240`. Nếu P2 chạy trước P1: `100 × 2 + 20 = 220`. Nếu cả hai cùng đọc rồi ghi không có cơ chế tuần tự hóa, có thể xảy ra lost update. Đây không phải phép tính KPN xác định trên các luồng token độc lập; hai process đang tranh chấp một trạng thái ngoài channel.

Các biện pháp thường dùng:

1. **Đưa trạng thái thành token:** thay vì đọc/ghi biến toàn cục, biểu diễn giá trị state và sự kiện thành luồng có thứ tự.
2. **Tuần tự hóa theo khóa:** các cập nhật cùng `accountId` được xử lý theo sequence xác định.
3. **Giữ hàm tính toán thuần:** tách tính toán quyết định khỏi bước ghi database hoặc gọi dịch vụ.
4. **Dùng idempotency key:** retry cùng một tác vụ không tạo thêm hiệu ứng nghiệp vụ ngoài dự kiến.
5. **Chụp phiên bản đầu vào:** cấu hình, tỷ giá, mô hình hoặc timestamp được đưa vào dữ liệu cùng phiên bản để replay có thể tái lập.

### 9.1. Thời gian và thứ tự quan sát

Ngay cả khi các process thuần, thời điểm phát token có thể khác nhau. Nếu một downstream quyết định bằng cách lấy **kết quả đến đầu tiên**, nó đã đưa timing vào ngữ nghĩa. Nếu downstream đợi đủ kết quả và ghép theo khóa, timing chỉ quyết định độ trễ.

Ví dụ:

```text
Nhánh A: kết quả R-1 sau 10 ms
Nhánh B: kết quả R-1 sau 80 ms
```

Một phép `first-completed-wins` có thể cho kết quả A hoặc B tùy lịch và độ trễ. Một phép join chờ cả A và B rồi tính `f(A,B)` cho cùng kết quả logic nếu đầu vào xác định.

### 9.2. Retry và exactly-once effect

KPN lý thuyết không mô tả đầy đủ lỗi máy, mất mạng hoặc tác dụng phụ không thể đảo ngược. Trong hệ thống thực tế, một process có thể đã ghi database thành công nhưng chưa kịp xác nhận với upstream. Khi replay, nó có thể ghi lại lần nữa.

Do đó, tính xác định của luồng dữ liệu không tự bảo đảm **exactly-once effect**. Cần checkpoint, transaction, idempotency, deduplication hoặc outbox tùy hệ thống. Phải xác định phạm vi bảo đảm: một channel, một partition, một database transaction hay toàn bộ workflow.

## 10. Phân biệt safety, liveness và hiệu năng

| Khía cạnh | Câu hỏi | Ví dụ kiểm tra |
| --- | --- | --- |
| **Determinism / safety** | Các token đã phát có đúng và nhất quán với đầu vào không? | Chạy nhiều lịch, so sánh chuỗi đầu ra từng channel |
| **Liveness / progress** | Process có được chạy và có thể tiếp tục khi dữ liệu đến không? | Phát hiện starvation, deadlock, queue bị khóa |
| **Termination** | Luồng hữu hạn có hoàn tất không? | Kiểm tra end-of-stream và điều kiện dừng |
| **Performance** | Throughput, latency và memory ra sao? | Đo thời gian chờ, queue depth, CPU, buffer |
| **Fault tolerance** | Hệ thống khôi phục thế nào khi process chết? | Kill/restart, replay và kiểm tra side effect |

Một mạng có thể **xác định nhưng chậm**, hoặc xác định nhưng deadlock. Một lịch có thể cho kết quả đúng trong lần chạy thử nhưng starvation ở tải cao. Không nên dùng một phép kiểm tra output duy nhất để kết luận toàn bộ hệ thống đã an toàn khi vận hành.

### 10.1. Quan sát hệ thống

Các chỉ số hữu ích:

- Số token đã đọc/ghi theo từng channel.
- Queue depth và tuổi token đang chờ.
- Thời gian process ở trạng thái running, ready, blocked-on-read hoặc blocked-on-write.
- Số lần timeout, retry, duplicate và dead-letter.
- Throughput/latency theo từng process và theo luồng đầu-cuối.
- Số lần scheduler đánh thức process và thời gian chờ được lập lịch.

Nếu runtime chỉ có bounded queue, cần đo cả **blocked write time**. Đây là một trạng thái không thuộc giả định ghi không chặn của KPN cổ điển, nhưng lại rất quan trọng để tìm nút thắt trong triển khai thực tế.

## 11. Quy trình thiết kế và kiểm chứng tính độc lập với lịch

Khi xây một mạng process, có thể thực hiện theo các bước:

1. **Định nghĩa channel:** schema/token, FIFO order, khóa tương quan, điều kiện kết thúc.
2. **Định nghĩa process:** đầu vào được đọc theo thứ tự nào, phép tính nào thuần, đầu ra được phát ra sao.
3. **Tách trạng thái:** mọi state cần thiết được biểu diễn tường minh hoặc có quy tắc tuần tự hóa.
4. **Kiểm tra lựa chọn theo availability:** tránh `select` hoặc kiểm tra queue rỗng nếu cần ngữ nghĩa KPN xác định.
5. **Phân tích vòng phản hồi:** token khởi tạo, điều kiện dừng và khả năng deadlock.
6. **Chọn runtime channel:** nếu dùng bounded queue, phân tích blocking write, backpressure và buffer cần thiết.
7. **Kiểm thử nhiều lịch:** thay đổi độ trễ hoặc thứ tự khởi chạy process; so sánh chuỗi output trên từng channel.
8. **Kiểm thử fairness và lỗi:** xác nhận process không bị starvation; kiểm tra replay, retry và idempotency ở sink.

### 11.1. Một bộ test schedule independence

Với một mạng có đầu vào hữu hạn:

- Chạy baseline với lịch thực thi tuần tự.
- Chạy lại với các process chạy trên thread pool và độ trễ giả lập khác nhau.
- Chạy với source A phát hết trước B, rồi B phát hết trước A.
- Chạy với A/B xen kẽ theo các batch nhỏ.
- Thu thập riêng chuỗi token của từng output channel.
- So sánh nội dung và thứ tự token trên từng channel; không so thứ tự log tổng hợp nếu nó không thuộc hợp đồng.

Nếu output channel khác nhau, kiểm tra process có dùng state ngoài, đọc dữ liệu theo availability, ghép sai khóa hoặc có race hay không. Nếu output giống nhau nhưng thời gian hoàn tất khác, đó thường là khác biệt hiệu năng/lập lịch chứ không phải sai khác ngữ nghĩa.

## 12. Bài tập thực hành

### Bài 1: xác định đầu ra theo hai lịch

Cho:

```text
A phát: 2, 4, 6
B phát: 1, 3, 5
C: đọc một token A, rồi một token B, phát A + B
```

1. Viết chuỗi đầu ra của C.
2. Nếu A chạy hết trước khi B bắt đầu, chuỗi đầu ra có đổi không?
3. Nếu C đổi thành đọc kênh nào đang sẵn sàng trước, điều gì có thể xảy ra?

### Bài 2: nhận diện giả định KPN

Một process có hai đầu vào `A` và `B`. Nó kiểm tra queue nào không rỗng rồi đọc queue đó. Hãy giải thích vì sao process này không còn tuân theo giả định KPN cổ điển. Nêu một cách sửa nếu muốn kết quả ổn định.

### Bài 3: deadlock và token khởi tạo

Hai process:

```text
P1: đọc A, ghi B
P2: đọc B, ghi A
```

Ban đầu A và B đều rỗng.

1. Mạng có tiến triển không? Vì sao?
2. Điều gì xảy ra nếu đưa một token khởi tạo vào A?
3. Việc thêm token có luôn bảo đảm thuật toán kết thúc không? Giải thích.

### Bài 4: bounded buffer

Một mạng KPN được triển khai bằng hai channel capacity `1`. Producer P phát hai token liên tiếp; consumer C đọc token đầu, sau đó thực hiện một tác vụ dài trước khi đọc token tiếp theo.

1. Producer có thể bị chặn ở thao tác nào?
2. Sự chặn này khác giả định nào của KPN cổ điển?
3. Nếu mạng có chu trình và nhiều channel đầy, điều gì có thể xảy ra?

### Bài 5: phân biệt kết quả và thời điểm

Hai process độc lập phát kết quả lên hai channel `X` và `Y`. Mỗi channel giữ cùng chuỗi token trong mọi lịch chạy, nhưng log chung có thứ tự `X1,Y1,X2,Y2` ở lần chạy này và `Y1,X1,Y2,X2` ở lần chạy khác.

1. Điều này có vi phạm tính xác định của KPN không?
2. Nếu downstream chọn kết quả đầu tiên đến giữa X và Y, kết quả nghiệp vụ có còn độc lập với lịch không?
3. Nếu cần một thứ tự toàn cục, phải bổ sung thông tin hoặc quy tắc nào?

### Đáp án tham khảo

- **Bài 1:** C phát `[3, 7, 11]`. Nếu A chạy hết trước B, C có thể chờ B nhưng vẫn đọc đúng các cặp theo vị trí nên output không đổi. Nếu C chọn kênh sẵn sàng, thứ tự xen kẽ giữa A/B có thể thay đổi và output có thể khác.
- **Bài 2:** Việc kiểm tra queue nào không rỗng làm lựa chọn đầu vào phụ thuộc trạng thái tạm thời và lịch producer. Có thể đọc A rồi B theo thứ tự cố định, hoặc ghép theo khóa/sequence để kết quả không phụ thuộc thời điểm đến.
- **Bài 3:** Ban đầu cả hai process chờ đọc channel rỗng nên deadlock. Một token seed ở A cho phép P1 đọc rồi phát sang B, từ đó P2 có thể chạy. Token seed tạo khả năng bắt đầu nhưng không bảo đảm mọi thuật toán kết thúc; vòng lặp có thể tiếp tục vô hạn hoặc chờ một điều kiện khác.
- **Bài 4:** P có thể bị chặn khi ghi token thứ hai vào channel đã đầy. KPN cổ điển giả định ghi không chặn trên channel không giới hạn. Trong mạng có chu trình, các process có thể cùng bị chặn khi ghi và không còn process nào đọc để giải phóng buffer.
- **Bài 5:** Không vi phạm nếu hợp đồng chỉ xác định chuỗi trên từng channel; thứ tự log tổng hợp là interleaving do lịch. Nếu downstream chọn kết quả đến trước, kết quả phụ thuộc lịch. Muốn thứ tự toàn cục cần sequence/epoch chung, timestamp với watermark hoặc một quy tắc điều phối xác định và cơ chế xử lý dữ liệu trễ.

## Tổng kết

Trong **Kahn Process Network**, lịch thực thi quyết định process nào chạy trước và khi nào token xuất hiện, nhưng không quyết định **chuỗi giá trị trên từng channel** nếu process xác định, đọc blocking theo thứ tự cố định và channel FIFO có ghi không chặn theo giả định không giới hạn. Điều này tách tính đúng đắn logic khỏi tối ưu lập lịch. Tuy vậy, schedule independence không bảo đảm fairness, tiến triển, kết thúc hay hiệu năng; deadlock, buffer hữu hạn, `select` theo availability và side effect ngoài channel có thể làm thay đổi hành vi quan sát được. Khi triển khai bằng `CompletableFuture`, Reactive Streams hoặc queue thực tế, cần nêu rõ hợp đồng thứ tự, demand, buffer, trạng thái và lỗi thay vì mặc nhiên áp dụng mọi kết quả của KPN cổ điển.
