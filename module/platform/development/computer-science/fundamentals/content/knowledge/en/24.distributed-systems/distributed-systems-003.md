# Độ trễ, đồng hồ khác nhau và thiếu góc nhìn toàn cục tức thời

Một người dùng đặt hàng qua ứng dụng. Máy chủ A nhận yêu cầu, ghi đơn hàng vào cơ sở dữ liệu rồi gửi thông điệp cho máy chủ B để trừ tồn kho. Trong vài mili giây hoặc vài giây, giao diện, database và dịch vụ kho có thể hiển thị **những trạng thái khác nhau**. Nếu đồng hồ A chạy nhanh hơn đồng hồ B, log của B thậm chí có thể ghi thời gian **sớm hơn** log của A dù B chỉ hành động sau khi nhận thông điệp từ A. Một timeout ở phía người dùng cũng không chứng minh đơn hàng chưa được tạo: phản hồi có thể đã bị thất lạc sau khi ghi thành công.

Đây không nhất thiết là lỗi “máy tính chạy sai”. Đó là những hệ quả của ba sự thật căn bản:

1. **Truyền thông có độ trễ:** thông tin cần thời gian để đi từ một nút đến nút khác và có thể chờ trong hàng đợi.
2. **Mỗi nút có đồng hồ và trạng thái riêng:** đồng hồ có sai lệch, điều chỉnh và mức độ không chắc chắn khác nhau; process chỉ thấy những gì nó đã quan sát.
3. **Không tồn tại góc nhìn toàn cục tức thời được cung cấp miễn phí:** một nút không tự biết đồng thời tất cả trạng thái và sự kiện ở các nút khác.

Trong chương **Hệ thống phân tán**, chúng ta sẽ kết nối tư duy logic, đồ thị, thuật toán, cấu trúc dữ liệu, hệ điều hành, mạng và cơ sở dữ liệu để hiểu cách thiết kế chương trình **không nhầm dấu thời gian với quan hệ nhân quả**, không nhầm timeout với thất bại và không giả định rằng mọi bản sao đều luôn thấy cùng một trạng thái.

**Mục tiêu học tập:** sau bài này, bạn có thể phân biệt độ trễ truyền tin, đồng hồ vật lý và logic; phân tích clock offset/drift; dùng quan hệ *happens-before*, Lamport clock và vector clock để suy luận thứ tự; hiểu snapshot nhất quán; và áp dụng các nguyên tắc đó cho timeout, deadline, lease, log, replication, transaction và API thực tế.

## 1. Hệ thống phân tán: nhiều process, nhiều bộ nhớ, nhiều góc nhìn

Một **hệ thống phân tán** gồm các thành phần tính toán giao tiếp qua các cơ chế truyền thông và phối hợp để cung cấp chức năng chung. Các thành phần có thể nằm trên nhiều máy vật lý, VM, container hay process; điều quan trọng là **chúng không có một trạng thái bộ nhớ chia sẻ tức thời với bảo đảm tùy ý** và thường phải trao đổi thông điệp qua những ranh giới.

### Một ví dụ ba dịch vụ

```mermaid
flowchart LR
    U["Ứng dụng người dùng"] --> A["A: Order API"]
    A --> D[("Database")]
    A --> B["B: Inventory service"]
    B --> C["C: Notification service"]
    C --> U
```

Tại thời điểm A vừa ghi đơn vào DB:

- A có thể biết kết quả của lệnh ghi.
- B **chưa chắc** đã nhận thông điệp trừ kho.
- C **chưa chắc** đã biết có đơn hàng mới.
- Người dùng có thể đang nhìn giao diện cũ vì HTTP response chưa tới.

Tập trạng thái mà mỗi nút quan sát được phụ thuộc **thông tin đã đến, đã được xử lý và cơ chế nhất quán** của từng thành phần.

### “Nút” và “trạng thái” có nhiều mức

Một nút có thể có:

- Trạng thái RAM riêng của process.
- Bản ghi đã commit trong database.
- Hàng đợi message đã nhận nhưng chưa xử lý.
- Cache của người dùng hoặc reverse proxy.
- Log được ghi vào buffer nhưng chưa đồng bộ xuống lưu trữ.

Do đó câu “A biết sự kiện X” phải được làm rõ: **process A đã nhận message, đã parse, đã lưu, đã commit hay đã phát sinh hiệu ứng nghiệp vụ?**

### Không có bộ quan sát vạn năng

Một dashboard tập trung cũng phải nhận metric/log qua mạng. Khi nó hiển thị “tất cả node đang khỏe”, thực chất nó có **các quan sát theo thời điểm khác nhau**, có thể đã trễ. Dashboard không vượt qua giới hạn truyền tin chỉ vì dữ liệu được trình bày chung trong một màn hình.

## 2. Độ trễ: thông điệp không đến ngay khi được gửi

Một yêu cầu từ A sang B phải đi qua runtime, kernel, NIC, liên kết, router/switch, tầng vận chuyển, hàng đợi ứng dụng và lịch xử lý của B. Có thể dùng mô hình khái niệm:

\[
T_{\mathrm{end\ to\ end}}
=T_{\mathrm{client}}+T_{\mathrm{network}}+T_{\mathrm{server}}
+T_{\mathrm{dependencies}}+T_{\mathrm{return}}.
\]

Đây là cách **phân rã latency của một giao dịch**, không phải tất cả bước luôn chạy tuần tự hoặc không chồng lấp; kết quả thực có thể chứa parallelism, retries, queueing và nhiều tầng buffer.

### Bốn thành phần độ trễ trên một chặng mạng

\[
d_{\mathrm{hop}}
=d_{\mathrm{processing}}+d_{\mathrm{queue}}
+d_{\mathrm{transmission}}+d_{\mathrm{propagation}}.
\]

- **Processing:** kiểm tra header, định tuyến hoặc áp chính sách.
- **Queueing:** chờ những packet khác khi tài nguyên bận.
- **Transmission:** thời gian đưa `L` bit lên link tốc độ `R`, xấp xỉ `L/R`.
- **Propagation:** tín hiệu lan trên khoảng cách `d` với tốc độ `v`, xấp xỉ `d/v`.

Ngoài độ trễ mạng, một service có thể chậm vì GC pause, thiếu CPU, thread bị block, connection pool cạn hoặc database lock.

### Ví dụ định lượng

Giả sử một lời gọi có:

| Thành phần | Thời gian giả định |
| --- | ---: |
| Chuẩn bị request phía A | 2 ms |
| Mạng A→B | 12 ms |
| Xếp hàng ở B | 8 ms |
| B xử lý và đọc DB | 30 ms |
| Mạng B→A | 15 ms |

Trong mô hình tuần tự:

\[
T=2+12+8+30+15=\boxed{67\ \mathrm{ms}}.
\]

Không nên suy rằng độ trễ mạng luôn là yếu tố lớn nhất: **38 ms ở B** trong ví dụ đã vượt 27 ms mạng hai chiều.

## 3. RTT không cho biết chính xác độ trễ một chiều

**Round-trip time (RTT)** là thời gian từ lúc A gửi một probe/yêu cầu tới lúc A nhận phản hồi thích hợp. Nó không bằng “độ trễ A→B” nếu không có thêm giả định.

Trong mô hình:

\[
\mathrm{RTT}=d_{A\to B}+t_{\mathrm{B\ processing}}+d_{B\to A}.
\]

Đường đi và đường về có thể **không đối xứng**; B còn cần thời gian xử lý trước khi gửi phản hồi.

### Ví dụ

Đo RTT = 80 ms không có nghĩa A→B = 40 ms. Có thể:

- A→B = 10 ms.
- B xử lý = 5 ms.
- B→A = 65 ms.

Hoặc những phân bố khác với tổng bằng 80 ms.

### Đo one-way delay cần đồng bộ đồng hồ

Nếu A ghi timestamp khi gửi và B ghi timestamp khi nhận, muốn lấy hiệu hai giá trị làm **thời gian truyền một chiều**, phải biết hai đồng hồ có chung thang thời gian và sai lệch nằm trong giới hạn phù hợp. Nếu không, kết quả có thể **âm** dù gói tin đã đến sau khi gửi.

Vì thế, **đo RTT bằng cùng đồng hồ ở A** thường dễ hơn đo one-way delay giữa A và B; dù RTT vẫn có nhiễu về xử lý, network queue và endpoint.

### Phân bố quan trọng hơn một giá trị

Một lời gọi có RTT trung bình 20 ms nhưng thỉnh thoảng vọt lên 2.000 ms. Với timeout 200 ms, những lần vọt đó có thể gây retry và bão hòa dịch vụ. Cần đo **p50, p95, p99, tỷ lệ timeout và phân bố theo tải**, không chỉ con số trung bình.

## 4. Timeline cục bộ: từng node nhìn thấy những sự kiện nào?

Hãy xét A gửi yêu cầu, B nhận rồi trả lời:

```mermaid
sequenceDiagram
    participant A as Node A
    participant B as Node B
    Note over A,B: Mỗi node có đồng hồ và hàng đợi riêng
    A->>B: M1: request
    Note right of B: B nhận M1 và xử lý
    B-->>A: M2: response
    Note left of A: A nhận M2
```

Từ giao thức này, ta chắc chắn một số quan hệ **nhân quả**:

1. A gửi M1 **trước** B nhận M1.
2. B nhận M1 **trước** B gửi M2 nếu response được tạo để trả lời M1.
3. B gửi M2 **trước** A nhận M2.

Ta biết những quan hệ này **dù đồng hồ A và B hiển thị khác nhau**.

### Sự kiện độc lập

Giả sử C ghi một file không liên quan trong lúc A gửi M1. Nếu không có bất cứ đường thông điệp/quan hệ điều khiển nào liên kết C với chuỗi A–B, ta chưa có cơ sở nói hành động C **xảy ra trước theo nghĩa nhân quả** hay sau hành động A. Hai sự kiện có thể được xem là **concurrent** theo mô hình quan hệ nhân quả.

**Concurrent trong lý thuyết sự kiện không nhất thiết nghĩa là hai CPU thực hiện cùng đúng một nanosecond.** Nó nghĩa là từ thông tin nhân quả hiện có, không có quan hệ `a\to b` hoặc `b\to a` được xác lập.

## 5. Đồng hồ vật lý và đồng hồ cục bộ của máy

Mỗi máy thường có những nguồn thời gian và cơ chế cung cấp thời gian khác nhau:

- **Wall-clock (thời gian lịch):** biểu diễn thời điểm như ngày/giờ UTC, phục vụ log, lịch biểu, chứng chỉ, timestamp dữ liệu.
- **Monotonic clock:** thang thời gian phục vụ đo khoảng thời gian và deadline, được thiết kế để không bị lùi do chỉnh giờ lịch thông thường theo hợp đồng OS/runtime.
- **CPU/performance counters:** đếm chu kỳ hoặc cung cấp đo thời gian với những giả định/hạn chế riêng.

### Wall-clock có thể nhảy

Wall-clock có thể được điều chỉnh vì NTP, cài đặt lại đồng hồ, VM migration, lỗi nguồn thời gian hoặc thao tác quản trị. Nếu đồng hồ bị chỉnh lùi:

```text
Trước điều chỉnh:  12:00:10
Sau điều chỉnh:    12:00:02
```

thì hiệu hai lần đọc wall-clock có thể âm, dù chương trình vẫn chạy tiến tới. Do đó **wall-clock không phải lựa chọn tốt mặc định để đo timeout/elapsed time**.

### Monotonic clock không phải lịch UTC

Monotonic time có thể cho phép tính `t_end - t_start` đáng tin hơn trước việc chỉnh giờ lịch. Nhưng một giá trị `monotonic() = 123456.7` của máy A **không có ý nghĩa so sánh trực tiếp** với giá trị trên máy B; epoch/thang đồng hồ cục bộ không được thống nhất giữa host.

Ngoài ra, tùy API/OS, thời gian monotonic có thể có quy tắc khác nhau về **thời gian máy suspend**, điều chỉnh tốc độ và độ phân giải; cần đọc hợp đồng API cụ thể nếu các trường hợp ấy quan trọng.

### Python: đo thời lượng bằng monotonic

```python
import time

start = time.monotonic()
# ... thực hiện một thao tác ...
elapsed_seconds = time.monotonic() - start
print(f"Elapsed: {elapsed_seconds:.3f}s")
```

`time.time()` cung cấp wall-clock time theo Unix epoch ở nhiều môi trường; dùng nó để **ghi thời điểm sự kiện**, không mặc định dùng để đo duration chính xác trước thay đổi đồng hồ. Khi cần timestamp timezone-aware, nên dùng một định dạng và nguồn UTC rõ ràng ở tầng ứng dụng.

## 6. Clock offset, skew, drift và độ không chắc chắn

Hai đồng hồ vật lý có thể được mô hình hóa gần đúng:

\[
C_A(t)=t+\theta_A(t),\qquad
C_B(t)=t+\theta_B(t),
\]

trong đó `t` là thời gian tham chiếu lý tưởng và `\theta_i(t)` là **offset** (sai lệch đồng hồ) của node `i`.

### Offset: sai khác tại một thời điểm

Giả sử tại thời điểm tham chiếu `t=100.000` s:

- A hiển thị `100.008` s.
- B hiển thị `99.995` s.

Offset so với tham chiếu lần lượt:

\[
\theta_A=+8\ \mathrm{ms},\qquad
\theta_B=-5\ \mathrm{ms}.
\]

Do đó A đang **nhanh hơn B 13 ms**. Không có nghĩa một message A→B phải mất 13 ms.

### Skew: thuật ngữ có thể mơ hồ

Trong nhiều tài liệu, **clock skew** được dùng để nói sự khác biệt giữa hai clock ở một thời điểm; nơi khác dùng `skew` gần nghĩa chênh lệch tốc độ. Vì vậy nên viết rõ **offset (ms)** và **drift/rate error (ppm)** khi đo, tránh tranh luận chỉ từ tên gọi.

### Drift: tốc độ không bằng nhau

Một đồng hồ có thể chạy nhanh/chậm một phần nhỏ theo thời gian. Sai số tốc độ thường mô tả bằng **parts per million (ppm)**:

\[
1\ \mathrm{ppm}=10^{-6}\ \text{tỷ lệ tương đối}.
\]

Nếu đồng hồ chạy nhanh `20\ \mathrm{ppm}` so với tham chiếu ổn định, sau một giờ độ lệch do tốc độ xấp xỉ:

\[
3600\times20\times10^{-6}
=0.072\ \mathrm{s}
=72\ \mathrm{ms}.
\]

Đây là **ước lượng** với rate error không đổi, bỏ qua điều chỉnh đồng hồ. Khi không đồng bộ thường xuyên, offset có thể tiếp tục tăng.

### Độ chính xác, độ phân giải và độ không chắc chắn

- **Resolution:** bước nhỏ nhất API/clock có thể thể hiện.
- **Precision/repeatability:** mức phân tán khi đo.
- **Accuracy:** mức gần với thời gian tham chiếu thật.
- **Uncertainty bound:** khoảng sai lệch được bảo đảm hoặc ước lượng theo mô hình.

Một API hiển thị nanosecond **không có nghĩa** thời gian đó chính xác đến một nanosecond so với UTC ở máy khác.

## 7. Đồng bộ giờ qua mạng: NTP, PTP và những giới hạn

Các máy có thể điều chỉnh đồng hồ bằng **Network Time Protocol (NTP)**, **Precision Time Protocol (PTP)** hoặc cơ chế đồng bộ khác. Mục tiêu là giảm sai lệch với nguồn thời gian tham chiếu, chứ không làm toàn bộ hệ thống có cùng một “bây giờ” tuyệt đối và quan sát trạng thái tức thời.

### NTP ước lượng offset và delay

Một mô hình trao đổi thời gian dùng bốn dấu thời gian:

- `t_1`: client A gửi yêu cầu theo clock A.
- `t_2`: server B nhận yêu cầu theo clock B.
- `t_3`: server B gửi phản hồi theo clock B.
- `t_4`: client A nhận phản hồi theo clock A.

```mermaid
sequenceDiagram
    participant A as Clock A
    participant B as Clock B
    Note left of A: t1: gửi
    A->>B: NTP request
    Note right of B: t2: nhận
    Note right of B: t3: gửi
    B-->>A: NTP response
    Note left of A: t4: nhận
```

Trong mô hình chuẩn đơn giản, ước lượng **offset của B so với A**:

\[
\widehat{\theta}_{B-A}
=\frac{(t_2-t_1)+(t_3-t_4)}{2}.
\]

Và ước lượng **network round-trip delay** không tính thời gian B xử lý:

\[
\widehat{\delta}
=(t_4-t_1)-(t_3-t_2).
\]

Hai công thức giả định tốc độ đồng hồ gần như ổn định trong lần trao đổi và ước lượng offset theo **độ trễ hai chiều gần đối xứng**. Nếu chiều A→B và B→A lệch nhau, offset ước lượng có thể bị bias.

### Ví dụ bốn timestamp

Cho (cùng đơn vị ms trên hai clock như mô hình trao đổi):

\[
t_1=1000,\quad t_2=1020,\quad t_3=1025,\quad t_4=1045.
\]

Khi đó:

\[
\widehat{\theta}_{B-A}
=\frac{(1020-1000)+(1025-1045)}{2}=0\ \mathrm{ms},
\]

\[
\widehat{\delta}
=(1045-1000)-(1025-1020)=40\ \mathrm{ms}.
\]

Đây chỉ là **một phép đo**, không chứng minh đồng hồ đồng bộ hoàn hảo. Tải mạng, việc timestamp ở tầng nào và nhiều mẫu đo theo thời gian vẫn quan trọng.

### Sai số do bất đối xứng

Giả sử delay A→B là 10 ms còn B→A là 30 ms. Nếu thuật toán giả định hai chiều bằng nhau, sai lệch ước lượng offset do bất đối xứng có độ lớn **10 ms** trong mô hình lý tưởng đó:

\[
\left|\frac{10-30}{2}\right|=10\ \mathrm{ms}.
\]

Do vậy RTT nhỏ **không đủ** để suy ra timestamp liên máy chính xác tới dưới 1 ms.

### NTP khác PTP ở mức trừu tượng

PTP thường được dùng trong môi trường cần đồng bộ chính xác hơn, với thiết kế và khả năng dùng **hardware timestamping**/thiết bị mạng hỗ trợ theo cấu hình. PTP không tự bảo đảm mọi hệ đạt microsecond hoặc nanosecond; kết quả tùy phần cứng, topology, độ bất đối xứng, nguồn thời gian và cấu hình.

### Leap second, timezone và clock smear

- **UTC** là hệ quy chiếu thời gian dùng rộng rãi.
- **Timezone** là quy tắc hiển thị giờ địa phương; không nên lưu timestamp chỉ dạng `2026-11-29 09:00` mà thiếu timezone nếu trao đổi xuyên khu vực.
- **Leap second** và những chính sách xử lý như clock smear có thể làm cách biểu diễn/thang thời gian giữa hệ thống khác nhau.
- **Unix timestamp** không phải mô hình vật lý đầy đủ của mọi hiện tượng lịch/UTC; cần quy ước chính xác khi làm hệ thống nhạy thời gian.

Với log ứng dụng phổ thông, định dạng timestamp **UTC với offset rõ ràng**, cùng thông tin đồng bộ clock và request ID, thường hữu ích hơn chỉ hiển thị giờ địa phương không có offset.

## 8. Vì sao timestamp vật lý không tự xác định thứ tự nhân quả?

Giả sử A gửi message cho B. Khi gửi, A ghi:

```text
A: send event at 12:00:00.120
```

Khi nhận, đồng hồ B đang chạy chậm hơn A 200 ms nên B ghi:

```text
B: receive event at 11:59:59.950
```

Nếu sắp log theo timestamp thô, sự kiện B nhận có thể đứng **trước** sự kiện A gửi. Điều đó không chứng minh B nhận dữ liệu trước khi A gửi; nó chứng minh rằng **hai clock không tạo ra một thứ tự thời gian vật lý đáng tin với sai số đang có**.

### Hai loại thứ tự khác nhau

1. **Physical/real-time order:** sự kiện nào xảy ra trước theo thời gian thật; muốn suy luận bằng timestamp phải có clock bounds đủ mạnh.
2. **Causal order:** sự kiện nào có thể ảnh hưởng sự kiện kia thông qua thứ tự thực thi và truyền thông.

Sự kiện nhận một message luôn đến **sau sự kiện gửi** theo quan hệ nhân quả thông thường, dù giá trị wall-clock ở bên nhận nhỏ hơn.

### Không thể sửa bằng cách thêm vài mili giây vào log

Nếu lấy timestamp B rồi cộng 200 ms theo một offset đo tại đầu ngày, đồng hồ có thể đã drift hoặc NTP đã điều chỉnh. Số cộng cố định không giải quyết:

- Clock rate thay đổi.
- Delay bất đối xứng.
- Timestamp được tạo ở các tầng khác nhau.
- Nhiều vùng thời gian và hệ biểu diễn.
- Thứ tự của những sự kiện **không có quan hệ nhân quả**.

Giải pháp cần dựa vào **đúng loại câu hỏi**: muốn đo duration thì dùng monotonic; muốn kiểm tra causality thì dùng metadata logic; muốn lập thứ tự giao dịch cần một cơ chế điều phối/commit phù hợp.

## 9. Quan hệ happens-before của Lamport

Trong mô hình message-passing, Leslie Lamport đưa ra quan hệ **happens-before**, ký hiệu:

\[
a\to b.
\]

Quan hệ này được xây dựng từ ba quy tắc:

1. **Thứ tự cục bộ:** nếu hai sự kiện `a` rồi `b` được thực hiện theo thứ tự trong cùng một process, thì `a\to b`.
2. **Gửi và nhận:** nếu `a` là việc gửi message và `b` là việc nhận message tương ứng, thì `a\to b`.
3. **Bắc cầu:** nếu `a\to b` và `b\to c` thì `a\to c`.

Nếu `a\not\to b` và `b\not\to a`, hai sự kiện là **concurrent trong quan hệ nhân quả**:

\[
a\parallel b.
\]

### Sơ đồ minh họa

```mermaid
sequenceDiagram
    participant P as Process P
    participant Q as Process Q
    participant R as Process R
    Note left of P: a: chuẩn bị
    P->>Q: m1
    Note right of Q: b: nhận m1
    Q->>R: m2
    Note right of R: c: nhận m2
```

Theo quan hệ này, `a\to b` và `b\to c` nên `a\to c`, dù P và R chưa từng giao tiếp trực tiếp.

### Concurrency không phải lỗi

Hai người cập nhật hai hồ sơ hoàn toàn khác nhau mà không có phụ thuộc thì các sự kiện có thể concurrent. Không cần áp một thứ tự toàn cục cho chúng chỉ để đảm bảo đúng nghiệp vụ.

Ngược lại, hai người sửa **cùng một số dư** là trường hợp cần cơ chế xác định kết quả và ràng buộc; chỉ biết “hai thao tác concurrent” **chưa** nói được phép cộng của chúng được áp dụng đúng.

### Happens-before không phải timestamp

Quan hệ `a\to b` là **định nghĩa dựa trên cấu trúc sự kiện/truyền thông**, không phải phép so số mili giây trong log. Nó là một **partial order**, vì có thể có hai sự kiện không thể so sánh theo nhân quả.

## 10. Logical clock: sắp thứ tự mà không cần đồng hồ UTC

Một **logical clock** gán nhãn logic cho sự kiện nhằm phản ánh một số quan hệ thứ tự. Không phải đồng hồ để biết “hôm nay là ngày nào”.

### Lamport scalar clock

Mỗi process `P_i` giữ số nguyên `L_i`, ban đầu 0. Một biến thể quy tắc thông dụng:

1. **Trước mỗi sự kiện cục bộ** hoặc gửi message, tăng `L_i:=L_i+1`.
2. Khi gửi message, đính kèm giá trị `L_i`.
3. Khi nhận message mang timestamp `t`, đặt `L_i:=\max(L_i,t)+1` để timestamp sự kiện nhận.

### Ví dụ ba sự kiện

```text
P1: L=0
  event a: L=1
  send m: L=2; m carries 2

P2: L=0
  event x: L=1
  receive m: L=max(1,2)+1=3
  event y: L=4
```

Ta có:

\[
\text{send}(m)\to\text{receive}(m),\qquad
L(\text{send}(m))=2<3=L(\text{receive}(m)).
\]

### Tính chất quan trọng và giới hạn

Nếu:

\[
a\to b,
\]

thì:

\[
L(a)<L(b).
\]

**Chiều ngược lại không đúng**: `L(a)<L(b)` không chứng minh `a\to b`. Hai sự kiện độc lập có thể nhận các số logic khác nhau chỉ vì process đã xử lý những sự kiện cục bộ khác.

Lamport clock giúp áp một **thứ tự tương thích với causality**, nhưng không tự phát hiện concurrency bằng cách so hai số.

### Total order bằng tie-breaker

Có thể sắp các sự kiện theo cặp:

\[
(L(e),\mathrm{processId}(e))
\]

với một thứ tự cố định trên process ID, tạo ra một thứ tự toàn phần cho các nhãn sự kiện trong điều kiện định danh duy nhất và quy tắc thích hợp.

Nhưng **một phép sort toàn phần trên log không tự biến hai thao tác độc lập thành thao tác đã được đồng bộ**, và không tự bảo đảm linearizability hay transaction correctness.

## 11. Cài đặt minh họa Lamport clock

Ví dụ Python dưới đây làm rõ ba thao tác `tick`, `send` và `receive`. Đây là logic trong bộ nhớ, không có socket thật và không xử lý crash/persist/replay.

```python
class LamportClock:
    def __init__(self) -> None:
        self.value = 0

    def tick(self) -> int:
        self.value += 1
        return self.value

    def send(self) -> int:
        return self.tick()

    def receive(self, remote_timestamp: int) -> int:
        if type(remote_timestamp) is not int or remote_timestamp < 0:
            raise ValueError("Logical timestamp không hợp lệ")
        self.value = max(self.value, remote_timestamp) + 1
        return self.value


a = LamportClock()
b = LamportClock()

assert a.tick() == 1
stamp = a.send()
assert stamp == 2
assert b.tick() == 1
assert b.receive(stamp) == 3
```

### Một lưu ý về tính bền vững

Nếu process restart và đặt logical clock lại 0 trong khi những message cũ vẫn có thể đến, việc gán nhãn sự kiện trong nhiều “thế hệ process” cần **epoch/incarnation ID, lưu bền counter hoặc quy tắc riêng** theo protocol. Không thể áp vô điều kiện tính chất thứ tự giữa nhiều restart chỉ bằng số đếm RAM.

### Một lưu ý về bảo mật

Timestamp logic nhận từ mạng có thể do peer không tin cậy gửi. Nếu attacker gửi số cực lớn để buộc clock tăng bất thường, cấu trúc dữ liệu và logic có thể gặp vấn đề về giới hạn/rate. Giao thức phải xác thực message và kiểm soát miền/định danh khi thiết kế sản xuất.

## 12. Vector clocks: biết được quan hệ nhân quả và concurrency

Lamport clock scalar chỉ bảo đảm `a\to b\implies L(a)<L(b)`. Để phân biệt hai sự kiện **có quan hệ nhân quả hay concurrent**, một công cụ kinh điển là **vector clock** trong mô hình process/message-passing xác định.

Với `n` process, mỗi process `P_i` giữ vector gồm `n` số nguyên:

\[
V_i=[v_1,v_2,\ldots,v_n].
\]

Các thành phần theo dõi kiến thức về số bước logic đã biết ở những process tương ứng.

### Quy tắc cơ bản

Trong một biến thể chuẩn:

1. Khi `P_i` có sự kiện cục bộ/gửi, tăng `V_i[i]`.
2. Khi gửi message, gửi kèm bản sao vector hiện hành.
3. Khi `P_j` nhận vector `V_m`, lấy **max theo từng thành phần** với vector của nó rồi tăng `V_j[j]` cho sự kiện nhận.

### Phép so sánh

`V(a)\le V(b)` nghĩa là **mọi thành phần** của `V(a)` không lớn hơn thành phần tương ứng của `V(b)`. Ta định nghĩa:

\[
V(a)<V(b)
\iff \bigl(V(a)\le V(b)\bigr)\land \bigl(V(a)\ne V(b)\bigr).
\]

Trong mô hình vector clock chuẩn với định danh process cố định và cập nhật sự kiện đúng:

\[
a\to b \iff V(a)<V(b).
\]

Nếu hai vector **không so sánh được** theo phép ≤ từng thành phần, hai sự kiện concurrent theo mô hình ấy.

### Ví dụ hai process

```text
P1 khởi tạo [0,0]       P2 khởi tạo [0,0]

P1 event a: [1,0]       P2 event b: [0,1]

Hai vector không so sánh được:
[1,0] ≰ [0,1] và [0,1] ≰ [1,0]
=> a và b concurrent.

P1 gửi m ở [2,0] -------> P2 nhận:
                            max([0,1],[2,0]) = [2,1]
                            tăng thành phần P2 => [2,2].
```

`V(a)=[1,0]<[2,2]`, phản ánh `a\to\text{receive}(m)`. Còn sự kiện `b` tại P2 xảy ra trước khi nhận M nhưng có thể concurrent với `a` ở P1.

### Chi phí của vector clock

Vector có thể cần **`O(n)` metadata** cho mỗi timestamp/message nếu có `n` process độc lập. Với hàng trăm nghìn node động, quản lý membership, restart và vector size không hề đơn giản. Vì vậy hệ thống thực có thể dùng **dotted version vectors, version vectors theo replica, hybrid clocks hoặc cơ chế khác** theo nhu cầu.

Đừng áp vector clock cho mọi log chỉ vì nó biểu diễn causality tốt hơn: phải cân nhắc **metadata, topology, identity/epoch và semantics**.

## 13. Ví dụ Python: so sánh vector clock

Đoạn mã sau minh họa cách so hai vector và kết luận một trong ba trường hợp **before**, **after** hoặc **concurrent**. Với hai vector bằng nhau, đó là hai nhãn có cùng giá trị vector; **không được tự suy rằng hai sự kiện độc lập thực tế là cùng một sự kiện**.

```python
from collections.abc import Sequence


def compare_vectors(a: Sequence[int], b: Sequence[int]) -> str:
    if len(a) != len(b):
        raise ValueError("Hai vector phải cùng số chiều")
    if any(type(x) is not int or x < 0 for x in [*a, *b]):
        raise ValueError("Thành phần vector phải là số nguyên không âm")

    a_le_b = all(x <= y for x, y in zip(a, b))
    b_le_a = all(y <= x for x, y in zip(a, b))
    if a_le_b and b_le_a:
        return "equal"
    if a_le_b:
        return "before"
    if b_le_a:
        return "after"
    return "concurrent"


assert compare_vectors([1, 0], [0, 1]) == "concurrent"
assert compare_vectors([1, 0], [2, 2]) == "before"
assert compare_vectors([3, 2], [2, 2]) == "after"
assert compare_vectors([2, 2], [2, 2]) == "equal"
```

Để áp dụng đúng cho mạng thực, phải biết **thành phần thứ `i` ứng với replica/process nào**, và xử lý membership/epoch/restart. Nếu hai hệ thống đánh số thành phần khác nhau mà vẫn so vector, kết luận không còn đáng tin.

### Hai thao tác ghi concurrent

Giả sử replica A và B cùng giữ tài liệu ban đầu. A sửa trường `title`, B sửa trường `description` khi chưa nhận sửa đổi của nhau:

```text
Replica A: version [2,1], edit title
Replica B: version [1,2], edit description
```

Hai vector không so sánh được, nên hai phiên bản **concurrent**. Cách gộp có thể là:

- **Merge theo field** nếu nghiệp vụ cho phép và thao tác không xung đột.
- **Giữ sibling versions** và yêu cầu người dùng/ứng dụng giải quyết.
- **CRDT hoặc cấu trúc hội tụ** với quy tắc cụ thể.
- **Chọn một phiên bản** theo chính sách, chấp nhận mất một số cập nhật nếu đó là hợp đồng.

Vector clock giúp **phát hiện quan hệ**, không tự biết nội dung hai bản có thể hợp nhất mà không làm sai nghiệp vụ.

## 14. Hybrid Logical Clock (HLC) và timestamp có giới hạn

Hệ thống đôi khi muốn timestamp:

1. Tương đối gần thời gian vật lý để tiện quan sát.
2. Phản ánh thứ tự nhân quả khi các sự kiện gửi/nhận message liên kết nhau.

**Hybrid Logical Clock (HLC)** là một họ cơ chế kết hợp thành phần thời gian vật lý với bộ đếm logic, ví dụ nhãn dạng:

\[
\mathrm{HLC}=(\mathrm{physicalPart},\mathrm{logicalPart}).
\]

Các quy tắc cập nhật đảm bảo thành phần logic phân biệt sự kiện khi clock vật lý không tiến đủ hoặc khi nhận timestamp từ peer. Chi tiết phải theo **một thuật toán HLC cụ thể**.

### Ví dụ trực giác

```text
A: wall-clock millis = 1000
A: event 1 => HLC (1000, 0)
A: event 2 => HLC (1000, 1)

A gửi m mang (1000, 1)
B: wall-clock millis = 997
B nhận m => HLC có physicalPart ít nhất 1000
                  và logicalPart tăng phù hợp
```

Nhờ thành phần logic, B có thể gán nhãn sau nhãn message đã nhận dù wall-clock B đang lùi.

### HLC không đồng nghĩa đồng hồ tuyệt đối

HLC không tự cung cấp **số mili giây đúng tuyệt đối**, không tự đảm bảo mọi node có time uncertainty nhỏ, không tự tạo global snapshot và không tự đảm bảo linearizable transaction.

Nếu clock peer bị lệch rất xa về tương lai, HLC có thể bị kéo theo timestamp lớn; protocol thường cần **chính sách giới hạn clock skew, xử lý peer không tin cậy, membership và persistence**.

### Đồng hồ có khoảng bất định

Một số kiến trúc mô hình hóa thời gian thật tại máy bằng khoảng:

\[
T_{\mathrm{true}}\in[\mathrm{earliest},\mathrm{latest}].
\]

Với hai sự kiện `a` và `b`, nếu:

\[
\mathrm{latest}(a)<\mathrm{earliest}(b),
\]

ta có thể suy ra `a` xảy ra trước `b` **theo những bảo đảm uncertainty được giả định đúng**. Nếu hai khoảng chồng lấn, chỉ timestamp vật lý chưa đủ phân biệt thứ tự thật.

**Khoảng bất định** là một bảo đảm phải được tạo/duy trì bằng hạ tầng và thuật toán; không thể tùy tiện đặt `±1 ms` cho mọi server.

## 15. Không có “global now”: vì sao không thể chụp tức thời mọi node bằng một lệnh?

Trong một process đơn, ta có thể đọc nhiều biến liên tiếp khi giữ khóa thích hợp. Trong hệ phân tán, gửi “hãy trả trạng thái của bạn ngay bây giờ” tới nhiều node vẫn cần **thời gian truyền**, và chúng không nhận/lấy snapshot cùng một thời điểm vật lý.

### Một ví dụ tiền chuyển giữa hai tài khoản

Giả sử A giữ 100 đơn vị, B giữ 0. A chuyển 30 sang B:

1. A trừ 30, còn 70.
2. Message “cộng 30” đi trên mạng.
3. B nhận và cộng 30, thành 30.

Tại một thời điểm trung gian, hai balance **đang hiển thị** là 70 và 0. Nếu chỉ cộng số dư, được 70, nhưng 30 còn lại có thể nằm **trong thông điệp đang truyền**, không mất đi.

### Vì sao quét từng node gây sai?

Một bộ giám sát đọc:

- A trước khi trừ: 100.
- B sau khi cộng: 30.

Kết quả 130 là **một tổ hợp trạng thái từ hai thời điểm khác nhau**; không đại diện cho tổng tài sản của một global state hợp lệ nếu giao thức chuyển tiền bảo toàn tổng 100.

Mặt khác, đọc A sau trừ và B trước cộng cho tổng 70, vì không đếm **in-flight message**.

### “Thiếu góc nhìn tức thời” không phải “không thể biết gì”

Ta vẫn có thể:

- Dùng transaction/consensus cho những thao tác cần đồng bộ nghiêm ngặt.
- Tính **consistent snapshot** theo giao thức.
- Ghi event log với causal/trace metadata.
- Chấp nhận kết quả stale có đánh dấu độ mới cho các bài toán không cần tuyệt đối.

Điều không có miễn phí là **tập trạng thái đồng thời, mới nhất và nhất quán của mọi nơi** trong khi mạng còn độ trễ và thành phần liên tục thay đổi.

## 16. Consistent cut: ảnh chụp toàn cục hợp lệ về nhân quả

Mô hình **cut** chọn một điểm trong lịch sử sự kiện cục bộ của từng process. Một **consistent cut** phải đóng theo quan hệ nhân quả:

\[
b\in C\land a\to b\quad\Longrightarrow\quad a\in C.
\]

Nghĩa là nếu snapshot chứa sự kiện `b`, thì **mọi sự kiện nhân quả dẫn tới `b` cũng phải được chứa**.

### Ví dụ không nhất quán

```text
Process A:  send(m)  --------->
Process B:                    receive(m)

Cut chọn A trước send(m), nhưng B sau receive(m).
```

Snapshot ấy chứa **receive mà không chứa send**, nên **không phải consistent cut**.

### Ví dụ snapshot có message đang truyền

```text
Process A:  send(m)  ---- |snapshot A| ----->
Process B:               |snapshot B| ---- receive(m)
```

Nếu cut chứa send nhưng chưa chứa receive, đó **có thể là consistent cut**. Khi chụp global state theo mô hình message-passing, message `m` đang nằm trong **trạng thái kênh (in transit)** và cần được tính nếu bất biến hệ thống phụ thuộc nó.

### Consistent không nhất thiết nghĩa cùng một giây UTC

Snapshot hợp lệ về nhân quả không bắt buộc mọi local snapshot có timestamp vật lý y hệt nhau. Tính nhất quán của cut là một **thuộc tính của thứ tự sự kiện và message**, không phải phép so hai giá trị đồng hồ.

## 17. Thuật toán Chandy–Lamport: snapshot khi hệ thống vẫn chạy

**Chandy–Lamport distributed snapshot algorithm** là ví dụ kinh điển về cách thu một global state nhất quán **không cần dừng tất cả process** trong mô hình message-passing có các giả định phù hợp, điển hình là:

- Các process/communication channels thuộc tập xác định trong lần snapshot.
- Channel **FIFO** và message được truyền đáng tin trong mô hình.
- Process có thể ghi nhận local state và xử lý marker theo thuật toán.
- Hoạt động ứng dụng tiếp tục trong lúc thu snapshot.

### Ý tưởng marker

Một process bắt đầu snapshot:

1. Ghi lại **local state** của mình.
2. Gửi **marker** trên các kênh đi ra trước các message ứng dụng gửi sau bước ghi local state.
3. Bắt đầu ghi message đến trên từng kênh liên quan cho đến khi nhận marker của kênh đó.

Khi một process **nhận marker đầu tiên**:

- Nó ghi local state của mình.
- Ghi nhận trạng thái kênh nhận marker đầu tiên là **rỗng** trong thuật toán FIFO chuẩn.
- Chuyển marker sang các kênh đi ra.
- Với những kênh vào chưa nhận marker, tiếp tục lưu các message đến cho tới khi marker của từng kênh xuất hiện.

### Kết quả gồm hai phần

\[
\mathrm{GlobalSnapshot}
=\{\mathrm{LocalState}_i\}
\cup\{\mathrm{ChannelState}_{i\to j}\}.
\]

Không chỉ gồm RAM của các node; còn gồm **message đang bay** trên những kênh liên quan, vì chúng góp vào trạng thái hệ thống.

### Vì sao FIFO quan trọng?

Marker ngăn cách message “trước snapshot” và “sau snapshot” trên kênh FIFO. Nếu message đi không theo thứ tự hoặc có thể mất, thuật toán nguyên bản không thể áp dụng nguyên xi; cần **biến thể/giao thức bổ sung**.

### Snapshot không tự là backup transaction

Thu được một consistent cut là kết quả về trạng thái theo mô hình và thuật toán. Để biến thành backup phục hồi được còn cần:

- Serialization và ghi bền local/channel states.
- Khả năng tái tạo trạng thái process/database/thiết bị.
- Đồng nhất phiên bản code/schema.
- Quy tắc khôi phục in-flight messages mà không làm trùng hiệu ứng.

Đây là lý do nhiều database và stream processor có **checkpoint protocol chuyên dụng** thay vì chỉ sao chép file tại thời điểm tùy ý.

## 18. Quan sát trạng thái qua mạng luôn có độ cũ

Giả sử dashboard hỏi năm service xem CPU load và số request:

```text
Dashboard request vào lúc 10:00:00.000
A trả dữ liệu đo lúc 09:59:59.980
B trả dữ liệu đo lúc 09:59:59.300
C timeout
D trả dữ liệu đo lúc 10:00:00.010
E trả dữ liệu cached từ 09:59:57.000
```

Một bảng tổng hợp xuất hiện lúc `10:00:00.500` có thể chứa **quan sát lệch nhau hàng giây**, và thiếu dữ liệu từ C.

### Dấu thời gian có nhiều nghĩa

| Tên | Nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện xảy ra ở nguồn theo định nghĩa | Cảm biến đo nhiệt độ |
| **Processing time** | Khi hệ thống xử lý bản ghi | Worker tính tổng |
| **Ingestion/receive time** | Khi hạ tầng nhận record | Gateway nhận message |
| **Commit time** | Khi giao dịch đạt điểm commit theo hệ thống | DB ghi nhận transaction |
| **Display time** | Khi dashboard dựng kết quả | UI render |

Đừng dùng tất cả dưới một tên `timestamp` mà không có mô tả. Chênh lệch giữa event và ingestion time có thể phản ánh **mạng chậm, cache, thiết bị offline hoặc đồng hồ nguồn sai**.

### Dữ liệu giám sát có thể sai cả về độ mới lẫn thứ tự

Khi timestamp nguồn bị lệch hoặc nhận message trễ, một biểu đồ sắp theo event time có thể cho thấy “sự kiện của tương lai”. Khi sắp theo ingestion time, ta có thể mất quan hệ thời gian thật giữa các sự kiện nguồn. Trong hệ thống phân tích sự kiện, cần **watermark, late-event policy, retention và giả định clock** theo nghiệp vụ.

### Không nhận phản hồi không chứng minh node đã chết

Một node im lặng có thể vì:

- Node thật sự crash hoặc mất điện.
- Mạng bị partition, packet mất, firewall chặn.
- Queue/server quá tải khiến phản hồi rất trễ.
- Runtime pause, thiếu CPU hoặc thread đang chờ lock.
- Request/response còn đang đi hoặc bị giữ ở proxy.

Một timeout chỉ là **không có quan sát hoàn tất trước deadline**, không tự xác định nguyên nhân duy nhất.

## 19. Timeout và failure detector: nghi ngờ khác biết chắc

Trong một hệ thống mà delay có thể kéo dài tùy ý, **không có phản hồi** trong một khoảng hữu hạn có thể do node lỗi hoặc chỉ vì message/scheduling quá chậm. Một observer không thể phân biệt hai trường hợp chỉ từ sự im lặng.

### Failure detector

Một **failure detector** dùng heartbeat, timeout hoặc tín hiệu khác để **nghi ngờ** node không còn hoạt động. Một ví dụ:

```text
Node B gửi heartbeat mỗi 1 giây.
Node A chưa nhận heartbeat mới trong 5 giây.
Node A đánh dấu B = SUSPECTED.
```

Điều này không chứng minh B đã crash. B có thể đang bị network partition hoặc có GC pause kéo dài.

### Chọn timeout là đánh đổi

- Timeout **quá ngắn**: phát hiện sớm nhưng tạo nhiều false positive khi mạng chậm.
- Timeout **quá dài**: ít false positive hơn nhưng khôi phục chậm khi node thực sự chết.
- Timeout thích nghi: dùng lịch sử RTT/heartbeat và mô hình tải để cân bằng, nhưng vẫn không xóa được tính không chắc chắn.

Một số thuật toán phân tán có bảo đảm liveness dưới giả định **partial synchrony** hoặc **eventual timeliness**: sau một giai đoạn nào đó, delay và xử lý ổn định đủ để tiến triển. Phải ghi rõ giả định, không tuyên bố “chỉ cần timeout là biết chắc lỗi”.

### Liên hệ với consensus

Consensus protocols có thể dùng leader election và timeout để tiến triển trong những giả định cụ thể. Timeout **không phải bằng chứng** leader cũ đã dừng; vì vậy cần cơ chế như **term/epoch, quorum, log validation và fencing** để tránh hai leader cùng tạo hiệu ứng trái phép.

## 20. Latency, tail latency và hiệu ứng khuếch đại

Trong một hệ phân tán, request có thể cần **nhiều dịch vụ phụ thuộc**. Latency toàn request phụ thuộc cách những công việc chạy nối tiếp hay song song.

### Chuỗi tuần tự

```text
API -> Auth -> Inventory -> Payment -> DB -> response
```

Nếu mỗi chặng sau bắt đầu khi chặng trước hoàn tất, latency xấp xỉ tổng thời gian chặng:

\[
T_{\mathrm{serial}}=\sum_{i=1}^{n}T_i.
\]

Thêm một chặng mạng không chỉ thêm serialization/propagation mà có thể thêm **queue, TLS/connection setup, retry và server compute**.

### Fan-out song song

Một request cần kết quả từ 20 shard chạy đồng thời; thời gian hoàn tất gần đúng **shard chậm nhất**:

\[
T_{\mathrm{fanout}}\approx\max(T_1,\dots,T_{20})+T_{\mathrm{merge}}.
\]

Nếu 20 shard độc lập và mỗi shard có xác suất **1% chậm hơn ngưỡng `t`**, xác suất ít nhất một shard chậm theo mô hình độc lập là:

\[
1-(1-0.01)^{20}
=1-0.99^{20}
\approx18.2\%.
\]

Trong thực tế độ trễ shard thường **có tương quan** do dùng chung network/storage và tải, nên kết quả này chỉ là ví dụ về tail amplification dưới giả định độc lập, không phải xác suất thực tế.

### Percentile không cộng tuyến tính

Không thể nói “p99 của A là 100 ms, p99 của B là 200 ms, vậy p99 tổng luôn 300 ms”. Percentile của tổng phụ thuộc **phân phối chung và tương quan**. Có thể cộng tổng thời gian từng request thật, rồi tính percentile trên kết quả đo end-to-end.

### Head-of-line blocking

Một request chậm có thể giữ lock, connection, queue hoặc thread và làm request phía sau phải chờ. Vì vậy bottleneck có thể **lan truyền độ trễ** sang những tác vụ không trực tiếp gây ra nó.

## 21. Deadline khác timeout ở từng chặng

Giả sử người dùng yêu cầu phản hồi trong tối đa **500 ms**, còn API phải gọi ba dịch vụ tuần tự.

Nếu mỗi dịch vụ tự đặt timeout 500 ms, toàn request có thể kéo dài **hơn 1,5 giây** chỉ vì chờ từng chặng; chưa kể network và xử lý khác. Đây là lỗi **không chia sẻ ngân sách thời gian**.

### Deadline tuyệt đối theo monotonic clock cục bộ

Trong **cùng một process**, có thể tạo một deadline:

```python
import time


def time_remaining(deadline: float) -> float:
    return max(0.0, deadline - time.monotonic())


deadline = time.monotonic() + 0.5
# ... xử lý một bước ...
remaining = time_remaining(deadline)
```

Trong môi trường thực tế, còn phải kiểm tra APIs nào nhận **timeout duration**, cách cancellation hoạt động và chi phí cleanup.

### Không gửi raw monotonic timestamp giữa các máy

Giá trị `deadline = 81743.2` trên máy A **không thể** được so trực tiếp với `time.monotonic()` trên máy B: hai clock không có chung epoch/counter.

Các cách xử lý thường gặp:

- Gửi **remaining time budget** theo một protocol với quy tắc trừ thời gian đã tiêu tốn.
- Gửi **deadline theo UTC có uncertainty/skew assumptions** đủ rõ, kết hợp monotonic ở mỗi node để đo thời gian đã qua.
- Dùng RPC framework có cơ chế propagate deadline được xác định và kiểm thử.

Gửi thời lượng cũng bị “ăn mòn” trong thời gian message đi trên mạng; phía B cần quy định cách tính budget **tại lúc gửi, lúc nhận hay dựa trên timestamp được đồng bộ**.

### Timeout không tự hủy side effect

Nếu client timeout khi server đang xử lý, cancellation có thể **đến sau lúc server commit**, bị mất hoặc không được server hỗ trợ. Vì vậy code retry cần giả định kết quả trước có thể đã thành công.

## 22. Retry: không nên làm nghẽn hệ thống đang chậm

Retry có ích khi lỗi tạm thời, nhưng nếu mọi client retry ngay khi service chậm, lượng request có thể tăng, làm hàng đợi dài hơn và gây **retry storm**.

### Exponential backoff

Một lịch chờ tăng theo cấp số nhân có thể dùng:

\[
\Delta_k=\min(\Delta_{\max},\Delta_0 2^k).
\]

Ví dụ với `\Delta_0=100 ms`, mức trần `\Delta_{\max}=1.6 s`:

```text
Attempt 0 failed -> wait 100 ms
Attempt 1 failed -> wait 200 ms
Attempt 2 failed -> wait 400 ms
Attempt 3 failed -> wait 800 ms
Attempt 4 failed -> wait 1600 ms
```

### Jitter

Nếu hàng nghìn client dùng lịch giống nhau, chúng có thể dồn retry vào những mốc trùng nhau. **Jitter** phân tán thời điểm retry, ví dụ lựa chọn ngẫu nhiên trong một khoảng phù hợp theo chính sách đã thiết kế.

### Retry cần đủ bốn giới hạn

1. **Deadline tổng:** đừng retry mãi khi người dùng không còn chờ.
2. **Số lần hoặc budget retry:** tránh tăng tải vô hạn.
3. **Phân loại lỗi:** lỗi validation/authorization thường không cải thiện nhờ retry y hệt.
4. **Idempotency:** thao tác có side effect phải chịu được việc request trước đã thành công.

### Exactly-once không đến miễn phí từ mạng

Một số cơ chế message delivery cung cấp **at-most-once**, **at-least-once** hoặc những bảo đảm transaction/dedup theo **phạm vi định nghĩa**. Không có nghĩa mọi side effect bên ngoài hệ thống (email, chuyển tiền, gọi API khác) đều tự “exactly once” chỉ vì broker báo chế độ ấy.

Muốn nghiệp vụ không nhân đôi, thiết kế **idempotency key, bảng kết quả bền vững, unique constraint và transaction** theo đúng boundary.

## 23. Đồng hồ và thời hạn: TTL, session, token và certificate

Ứng dụng dùng thời gian vào nhiều chính sách:

- Cache entry hết hạn sau một TTL.
- Session/token có `expires_at`.
- TLS certificate có `notBefore`/`notAfter`.
- Một công việc có deadline.
- Một bản ghi có thời gian lưu giữ.

Nhưng có ít nhất hai cách mô hình hóa:

### Elapsed-duration expiration

“Sau 30 giây kể từ khi tạo ở **cùng process**” nên dựa trên **monotonic elapsed time** nếu chỉ cần đếm thời lượng cục bộ, tránh wall-clock jump.

### Absolute-time expiration

“Token không hợp lệ sau `2026-12-01T00:00:00Z`” cần **wall-clock UTC** và chính sách cho phép sai số, đồng bộ thời gian và xử lý sự kiện máy tính chỉnh đồng hồ.

### Khi token được kiểm tra ở máy khác

Nếu issuer nhanh hơn verifier 3 phút, token có `iat/nbf/exp` có thể bị xem là “chưa hợp lệ” hoặc hết hạn khác mong đợi. Một số hệ thống cho phép **clock leeway/skew tolerance** hợp lý, nhưng tăng leeway cũng có thể mở rộng cửa sổ chấp nhận token.

Không được dùng leeway để bỏ qua vấn đề đồng bộ giờ nghiêm trọng hoặc chấp nhận vô hạn token cũ.

### TTL không tự đồng nghĩa fresh data

Một cache entry có TTL 60 s và vừa được lấy từ một **replica vốn đã chậm 30 s** thì tuổi dữ liệu ở nguồn có thể lớn hơn 60 s tính từ sự kiện gốc, dù cache entry vừa được tạo. Cần phân biệt **TTL tính từ lúc cache**, **event time**, **replica lag** và hợp đồng độ mới end-to-end.

## 24. Lease và fencing: hết thời hạn không đủ ngăn chủ cũ ghi

Một **lease** là quyền sử dụng/điều khiển tài nguyên trong một khoảng thời gian theo các điều kiện giao thức. Nhiều thiết kế leader election hoặc distributed lock dùng lease để giới hạn thời gian một actor được phép làm việc.

### Rủi ro pause dài

Giả sử:

1. Worker A có lease sở hữu tài nguyên.
2. A bị pause lâu (GC, thiếu CPU, VM suspension).
3. Lease của A hết hạn ở hệ thống điều phối.
4. Worker B được cấp lease mới.
5. A tỉnh lại và tiếp tục gửi lệnh ghi bằng **thông tin cũ**.

Nếu nơi lưu trữ vẫn nhận lệnh A mà không kiểm tra gì, A và B có thể cùng sửa dữ liệu, dù hệ thống quản lý lock tin rằng chỉ B còn lease.

### Fencing token

Một cách giảm rủi ro là cấp **fencing token tăng đơn điệu** theo lần chủ sở hữu mới, và **resource server phải kiểm tra** không chấp nhận lệnh từ epoch/token đã cũ.

```text
Lease A -> token 41
Lease hết hạn
Lease B -> token 42

Storage ghi nhớ fencing token cao nhất đã chấp nhận.
Request ghi với token 41 đến sau token 42 => bị từ chối.
```

Quan trọng: fencing phải được **enforce ở tài nguyên nhận lệnh**, không chỉ được in ra log của worker. Một số tác động ngoài như gửi email có thể không có server hỗ trợ fencing; cần cơ chế nghiệp vụ khác.

### Clock assumptions

Lease cần quy tắc thời gian/đồng bộ tương ứng: bên cấp lease và bên dùng lease có thể dùng clock khác nhau, process bị pause, network delay và renewal message bị mất. Không nên định nghĩa “A tự thấy lease chưa hết trên wall-clock của mình nên chắc chắn vẫn là leader” nếu không có bảo đảm clock và protocol tương ứng.

## 25. Consistency: mỗi thao tác được quan sát lúc nào?

Khi nhiều replica giữ bản sao của cùng dữ liệu, từ “nhất quán” phải gắn với một **mô hình quan sát cụ thể**.

### Strong consistency và linearizability

**Linearizability** đòi các thao tác có thể được giải thích như xảy ra nguyên tử ở một điểm giữa **lúc gọi và lúc trả kết quả**, đồng thời bảo toàn thứ tự thời gian thật của những thao tác **không chồng lấp**.

Nếu ghi `x=1` hoàn tất trước khi một client bắt đầu đọc `x`, trong một mô hình object linearizable (và không có ghi xen vào thay giá trị), lần đọc phải trả `1`. Đây là điều kiện mạnh hơn chỉ “mọi replica cuối cùng sẽ cập nhật”.

Linearizability **không tự đồng nghĩa** mọi transaction nhiều khóa có serializability; hai khái niệm cần được xem trong mô hình object và giao dịch tương ứng.

### Sequential consistency

**Sequential consistency** yêu cầu tồn tại một total order của các thao tác bảo toàn thứ tự chương trình của từng participant, nhưng **không nhất thiết bảo toàn thứ tự wall-clock của thao tác ở các participant khác nhau**.

### Eventual consistency

**Eventual consistency** thường nói rằng nếu không có cập nhật mới và điều kiện giao tiếp/phục hồi cần thiết xảy ra, các bản sao cuối cùng có thể hội tụ theo mô hình hệ thống. Nó không định nghĩa một giới hạn thời gian hội tụ cố định hoặc đảm bảo lần đọc ngay sau ghi sẽ thấy mới nhất.

### Session guarantees

Những cam kết như:

- **Read-your-writes:** cùng phiên nhìn thấy những ghi của chính mình.
- **Monotonic reads:** sau khi đã thấy một phiên bản mới, không bị quay về phiên bản cũ theo điều kiện giao thức.
- **Monotonic writes:** ghi của một principal được áp theo thứ tự mong muốn.

có thể làm trải nghiệm dễ dự đoán hơn mà không buộc mọi read trên toàn hệ thống có linearizability đầy đủ.

### Timestamp không thay protocol consistency

Cho mỗi write một wall-clock timestamp rồi chọn “giá trị mới nhất” **không tự bảo đảm** linearizability, đặc biệt khi đồng hồ lệch, message delay và concurrent writes. Cần cơ chế đồng bộ, quorum/consensus/transaction hoặc thiết kế dữ liệu hội tụ theo yêu cầu thực tế.

## 26. Replication, stale read và cập nhật đồng thời

**Replication** tạo nhiều bản sao dữ liệu để tăng khả năng sẵn sàng, phân phối tải đọc hoặc phục hồi. Nhưng khi có nhiều nơi lưu trữ, cùng một key có thể tạm thời mang những phiên bản khác nhau.

### Ví dụ primary và replica

```mermaid
flowchart TD
    C["Client"] --> P[("Primary: x=2")]
    P -- "Replication message đang truyền" --> R[("Replica: x=1")]
    C -. "Read replica" .-> R
```

Giả sử client ghi `x=2` vào primary và được xác nhận, sau đó đọc từ replica vẫn thấy `x=1` vì replication chưa áp dụng xong. Kết quả là một **stale read** so với primary.

Lỗi này không nhất thiết là DB hỏng. Nó có thể là hành vi **được phép** dưới một consistency model có replica lag.

### Read-your-writes

Để người dùng thấy chính cập nhật vừa thực hiện, hệ thống có thể:

- Đọc từ nơi đã ghi hoặc từ replica đã xác nhận tới version cần.
- Sử dụng session token/version barrier phù hợp.
- Đợi replica bắt kịp tới log index/timestamp được chứng thực.
- Dùng mức consistency mạnh hơn cho endpoint cần thiết.

Nhưng mỗi cách có thể tăng latency hoặc giảm availability trong điều kiện mạng xấu. Cần ghi rõ **hợp đồng độ mới** theo hành vi ứng dụng.

### Last-write-wins (LWW) có thể làm mất cập nhật

Giả sử:

```text
Replica A: write "title=A" at physical timestamp 10:00:10.500
Replica B: write "title=B" at physical timestamp 10:00:10.200
```

Nếu clock A nhanh 2 giây, thuật toán chọn timestamp lớn có thể giữ **write xảy ra sớm hơn trong thực tế** và bỏ write B xảy ra sau. LWW là **quy tắc chọn chiến thắng**, không phải bằng chứng rằng giá trị thắng là thao tác người dùng thực hiện cuối cùng theo real-time.

### Causal consistency

Một mô hình **causal consistency** đảm bảo các thao tác có quan hệ nhân quả được quan sát theo thứ tự phù hợp, nhưng các thao tác concurrent có thể được quan sát theo thứ tự khác nhau tùy giao thức.

Nó mạnh hơn một mô hình eventual thuần không ràng buộc causality, nhưng không tự bắt buộc mọi thao tác concurrent phải có cùng real-time total order.

### CRDT chỉ giải quyết bài toán được định nghĩa

**Conflict-free Replicated Data Type (CRDT)** dùng những phép toán/trạng thái có tính chất hội tụ để có thể merge mà không mất sự hội tụ theo giả định mô hình. Counter tăng hoặc một số set/map có những CRDT cụ thể.

Nhưng “hai replica cuối cùng hội tụ” không đủ bảo đảm nghiệp vụ như **không bán âm hàng tồn kho** hoặc **không vượt hạn mức tín dụng**; những bất biến xuyên replica có thể đòi phối hợp/escrow/transaction hoặc giao thức khác.

## 27. Quorum, leader và sự đánh đổi khi phân vùng mạng

Một hệ lưu trữ replica có thể yêu cầu **nhiều node xác nhận** trước khi trả kết quả. Ví dụ một cụm có `N=5` replica, một dạng quorum majority là `3` node.

Nếu mọi quorum đọc/ghi đều là tập majority của **cùng membership** thì hai quorum bất kỳ giao nhau ít nhất một node:

\[
|Q_1\cap Q_2|\ge |Q_1|+|Q_2|-N.
\]

Với `N=5` và `|Q_1|=|Q_2|=3`:

\[
|Q_1\cap Q_2|\ge 3+3-5=1.
\]

### Giao nhau không đủ cho mọi bảo đảm

Quorum intersection là một điều kiện quan trọng, nhưng **không tự chứng minh dữ liệu linearizable**. Còn cần:

- Chọn đúng phiên bản/log entry và quy tắc cập nhật.
- Phát hiện/giới hạn leader cũ, epoch và fencing.
- Xử lý concurrent operations, log ordering, membership changes.
- Điều kiện commit/read protocol rõ ràng.

### Network partition

Nếu mạng tách cụm thành hai phía không liên lạc được, mỗi phía có thể chỉ nhìn thấy một phần node. Để tránh hai leader cùng commit những ghi mâu thuẫn, một hệ thống dựa trên majority thường cho phép phía có quorum tiến hành một số thao tác và **từ chối/chờ ở phía không đủ quorum**.

Hệ khác có thể cho cả hai phía nhận ghi rồi merge sau, chấp nhận consistency model và chính sách giải quyết xung đột khác.

### CAP không nên biến thành khẩu hiệu “chọn hai trong ba”

Trong mô hình phân vùng mạng liên quan, có đánh đổi giữa **một mức consistency cụ thể** và **khả năng trả lời mọi yêu cầu** khi partition tồn tại. Nhưng “CP/AP” là cách gắn nhãn có giới hạn; ứng dụng còn cần xét latency, durability, failure model, replica lag, SLA và từng loại operation.

Một hệ thống có thể cung cấp **read yếu khi partition** nhưng giới hạn một số write mạnh, nên một nhãn duy nhất thường không mô tả hết hành vi.

## 28. Thứ tự trong event log và message broker

Các ứng dụng dùng queue hoặc event log như:

```text
OrderCreated -> InventoryReserved -> PaymentCaptured
```

Để xử lý đúng, cần phân biệt nhiều dạng thứ tự:

1. **Order within producer:** ứng dụng phát sự kiện theo thứ tự nào?
2. **Order within partition:** broker đảm bảo thứ tự gì trong một partition/log?
3. **Order across partitions:** có total order xuyên các partition không?
4. **Order of processing:** consumer nào nhận và xử lý trước?
5. **Order of committed effects:** DB/external systems áp side effect theo thứ tự nào?

Một broker đảm bảo ordering trong từng partition **không tự đảm bảo** mọi consumer chạy một tác vụ đồng thời sẽ commit side effect cùng đúng thứ tự, hoặc mọi topic có một total order duy nhất.

### Ví dụ out-of-order delivery

```text
Producer phát:
  (account-7, version=5, balance=100)
  (account-7, version=6, balance=90)

Consumer quan sát:
  version=6 đến trước version=5
```

Nếu consumer áp version 5 sau cùng mà không kiểm tra version, trạng thái có thể **quay lui** từ 90 về 100. Với event dạng **state snapshot**, có thể bỏ record phiên bản cũ nếu protocol version monotonic phù hợp.

Với event dạng **delta** như “trừ 10”, bỏ hoặc lặp một event có thể gây sai kết quả; cần **deduplication, ordering hoặc cơ chế gộp** theo semantics.

### Event time, ingestion time và xử lý cửa sổ

Một stream processor có thể nhóm sự kiện theo 5 phút **event time**, nhưng message có thể đến sau khi cửa sổ đã “đóng” theo processing time. **Watermark** ước lượng/khẳng định tiến độ event time theo mô hình và cho phép định nghĩa late-event handling.

Watermark **không biến đồng hồ cảm biến sai thành đúng**, cũng không tự bảo đảm không bao giờ xuất hiện sự kiện trễ hơn nữa trong mọi nguồn. Cần chính sách về mức trễ cho phép và cách cập nhật kết quả đã phát hành.

## 29. Timestamp trong database và thứ tự commit

Một cột `created_at` do ứng dụng gán thường không phải **bằng chứng tuyệt đối về thứ tự commit** giữa các transaction.

Giả sử transaction T1 được bắt đầu trước, ghi timestamp 10:00:01 nhưng chờ lock. T2 bắt đầu sau, commit trước với timestamp 10:00:02. Sau đó T1 mới commit. Sort theo `created_at` có thể cho thứ tự bắt đầu, **không phải thứ tự commit**.

### Những loại thứ tự thường gặp

| Thông tin | Ý nghĩa có thể có | Không tự chứng minh |
| --- | --- | --- |
| `created_at` ứng dụng | Khi ứng dụng tạo đối tượng theo clock của nó | Real-time/commit order xuyên node |
| `updated_at` ứng dụng | Khi code đặt giá trị này | Giao dịch ghi bền hoặc update cuối theo causality |
| Transaction ID | Nhãn do DB cấp theo quy tắc riêng | Total commit order nếu DB không cam kết |
| WAL/LSN/log offset | Vị trí trong log của hệ thống cụ thể | Thứ tự thời gian thật ngoài phạm vi log |
| Commit sequence/version | Thứ tự commit theo hợp đồng DB | Mọi service ngoài DB đã xử lý |
| Logical/version clock | Thứ tự quan hệ được theo dõi | UTC accuracy hoặc thứ tự mọi thao tác concurrent |

### Optimistic concurrency với version

Giả sử mỗi record có `version` nguyên không âm. Client đọc `version=7` rồi muốn cập nhật:

```sql
UPDATE accounts
SET nickname = :new_nickname,
    version = version + 1
WHERE account_id = :account_id
  AND version = :expected_version;
```

Nếu `:expected_version=7` mà một giao dịch khác đã cập nhật record lên version 8, lệnh sẽ **không khớp record** trong mô hình phù hợp; ứng dụng phải kiểm tra **affected rows** và quyết định retry/merge/từ chối.

Version check giải quyết **lost update trên record đang được bảo vệ**, không tự xử lý mọi bất biến nhiều record nếu transaction isolation không phù hợp.

### Thứ tự đúng theo nghiệp vụ có thể khác thời gian ghi

Đơn hàng có thể được **tạo** lúc T1, **thanh toán** T2, **hoàn tiền** T3, nhưng các event có thể được **gửi lại/đến chậm**. Hệ thống cần state machine hợp lệ và ID/version của transition, không cho sự kiện `OrderCreated` đến muộn “quay ngược” một đơn đã được hoàn tiền.

## 30. Distributed tracing: nối các sự kiện qua ranh giới

Để hiểu một request qua A→B→C, timestamp riêng rẽ có thể gây nhầm khi đồng hồ lệch. **Distributed tracing** dùng các **trace ID, span ID và quan hệ parent/child/link** để gắn những hoạt động thuộc cùng yêu cầu.

```text
trace_id=7f... (giá trị minh họa)
  span API:         receive request -> send response
    span inventory: request -> response
    span database:  query -> result
  span notification: enqueue event
```

### Span mô tả sự kiện và phụ thuộc

Trong một process, span có thể đo duration bằng nguồn thời gian monotonic. Qua nhiều máy, trace backend có thể sắp xếp theo **metadata quan hệ và timestamp**, nhưng sơ đồ timeline có thể bị ảnh hưởng bởi clock skew.

Đừng dựa duy nhất vào việc “span B bắt đầu trước span A theo UTC” để kết luận B chạy trước A theo causality nếu A thực sự đã gọi B.

### Correlation ID và business ID

- **Trace ID:** nối các hoạt động của một request hoặc cây công việc.
- **Message ID/idempotency key:** giúp nhận diện một giao dịch/command và xử lý trùng.
- **Business entity ID:** chỉ đơn hàng, người dùng hoặc đối tượng nghiệp vụ.
- **Version/epoch:** mô tả thứ tự thay đổi trong phạm vi đã định.

Chúng có thể cùng xuất hiện nhưng **không thay thế nhau**. Trace ID không tự chống hai lần trừ tiền; idempotency key không tự cho biết đường đi của request qua mọi service.

### Log tốt nên có gì?

Một bản ghi điều tra có thể gồm:

```json
{
  "observed_at": "2026-11-29T03:00:00.123Z",
  "service": "inventory-api",
  "node_id": "inv-3",
  "trace_id": "trace-017",
  "operation": "ReserveInventory",
  "order_id": "OD-18",
  "event": "request_received",
  "version": 12
}
```

Timestamp cần ghi rõ timezone, nguồn clock và ý nghĩa. Log không được vô tình chứa token, mật khẩu hoặc dữ liệu nhạy cảm ngoài nhu cầu điều tra.

### Một timeline đo thời gian âm là tín hiệu chẩn đoán

Nếu trace hiển thị child span bắt đầu trước parent span ở máy khác, có thể do **clock skew hoặc cách instrument**. Không tự sửa bằng cách đảo thứ tự nghiệp vụ; dùng span relationships, local monotonic durations, server timing và kiểm tra đồng bộ NTP/PTP.

## 31. Những ranh giới không thể suy ra từ một HTTP response

Một response `200 OK` chỉ phản ánh một bước của **hợp đồng ứng dụng**. Nếu hệ thống sử dụng asynchronous messaging, worker sau đó vẫn có thể thất bại.

### Sự khác biệt giữa accepted và completed

```text
HTTP 202 Accepted
{
  "job_id": "J-42",
  "status": "queued"
}
```

`202 Accepted` thường được dùng khi server đã chấp nhận request để xử lý bất đồng bộ. Nó **không tự xác nhận công việc đã hoàn tất**.

Với một API, cần định nghĩa:

- **Accepted:** đã kiểm tra và ghi nhận yêu cầu ở đâu, có bền chưa?
- **Queued:** message đã nằm trong queue nào, có bảo đảm delivery gì?
- **Processing:** worker nào đang xử lý, có lease/epoch?
- **Succeeded:** side effect nào đã commit và được kiểm chứng?
- **Failed/Unknown:** retry/đối soát theo quy tắc nào?

### Không nhầm sự vắng mặt với kết quả phủ định

“Không thấy record trong replica” không luôn đồng nghĩa record chưa tồn tại ở primary; “không thấy worker phản hồi” không đồng nghĩa worker chưa chạy; “không có log” không đồng nghĩa sự kiện không xảy ra.

Từng kết luận phải dựa trên **nguồn quan sát và mức bảo đảm**:

- Đọc từ primary hay replica?
- Log đã flush chưa?
- Event nào được coi là commit?
- Query snapshot có mức isolation nào?
- Có khoảng thời gian delay được đảm bảo hay chỉ kỳ vọng?

Đây là cách tránh lỗi thiết kế khi hệ thống **thiếu góc nhìn toàn cục tức thời**.

## 32. Case study 1: tạo đơn hàng, mất response và retry

Hãy xét một dịch vụ bán hàng có endpoint:

```text
POST /orders
Idempotency-Key: client42-order-XYZ
Body: {"sku":"BOOK","quantity":1}
```

Client mong mỗi hành động đặt hàng hợp lệ chỉ tạo **một đơn**, nhưng request/response đi qua mạng có thể bị delay/loss.

### Timeline gây kết quả không chắc chắn

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: POST /orders, key=K
    A->>D: Transaction: create order(K)
    D-->>A: COMMIT success
    Note over A,C: Response bị mất/timeout
    C->>A: Retry POST /orders, key=K
    A->>D: Lookup existing result by K
    D-->>A: Same order ID/result
    A-->>C: Order đã tạo
```

Khi client timeout, ba khả năng đều có thể:

1. Request ban đầu chưa đến API.
2. API nhận nhưng chưa commit hoặc thất bại.
3. API commit rồi nhưng response không về.

Chỉ quan sát timeout **không phân biệt được ba trường hợp**.

### Tại sao retry ngay có thể tạo hai đơn?

Nếu server không nhận dạng hai request là cùng **ý định nghiệp vụ**, lần retry có thể chạy lại thao tác `INSERT` và trừ tồn kho lần hai. Độ trễ mạng biến một lỗi quan sát thành **rủi ro side effect trùng**.

### Thiết kế idempotency ở tầng giao dịch

Một phương án phổ biến:

- Client tạo một **idempotency key ổn định cho một ý định đặt hàng**.
- Server gắn key với danh tính và phạm vi thao tác phù hợp; không dùng chung toàn hệ cho mọi khách.
- Trong transaction, ghi key cùng kết quả/đơn hàng và thực thi unique constraint.
- Khi key đã tồn tại, trả lại kết quả đã lưu hoặc trạng thái phù hợp thay vì tạo đơn khác.
- Kiểm tra nếu cùng key nhưng payload khác thì **từ chối xung đột** theo hợp đồng.
- Đặt retention/idempotency window đủ dài và định nghĩa hành vi sau khi hết hạn.

Ví dụ mô hình dữ liệu:

```sql
CREATE TABLE order_requests (
    customer_id BIGINT NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    order_id BIGINT,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (customer_id, idempotency_key)
);
```

Đây chỉ là **schema minh họa**. Trong thực tế, cần transaction/isolation, xử lý cạnh tranh giữa hai request dùng cùng key, bảo vệ dữ liệu và định nghĩa trạng thái `IN_PROGRESS`/`SUCCEEDED`/`FAILED`, không chỉ “SELECT trước INSERT” thiếu đồng bộ.

### Sự kiện downstream

Nếu API commit đơn hàng rồi publish event sang queue nhưng thất bại trước publish, hệ thống có thể có đơn mà không trừ kho. Một kỹ thuật thường được cân nhắc là **transactional outbox**, trong đó thông tin event được ghi cùng transaction local với đơn, sau đó một publisher phát event; consumer cần dedup/semantics thích hợp vì event có thể phát lại.

**Kết luận case:** timestamp và timeout không cho biết giao dịch đã xảy ra. Cần một **nguồn kết quả bền vững**, nhận dạng yêu cầu lặp và protocol rõ về các bước commit.

## 33. Case study 2: giữ chỗ cuối cùng khi hai vùng mạng bị phân chia

Một hệ thống đặt vé chỉ còn **một chỗ**. Hai khu vực A và B mỗi nơi có bản sao tồn kho, cùng nhận request mua.

### Vấn đề phân tán

```mermaid
flowchart LR
    UA["Client ở vùng A"] --> A["Region A: stock=1"]
    UB["Client ở vùng B"] --> B["Region B: stock=1"]
    A -. "Network partition / replication delay" .- B
```

Nếu cả A và B tự quyết định “tôi đang thấy stock=1 nên bán được”, hai bên có thể cùng bán chiếc vé duy nhất. Chọn timestamp nào lớn hơn sau khi đồng bộ **không lấy lại được vé đã hứa cho khách**.

### Ba hướng thiết kế

**1. Phối hợp để giữ bất biến mạnh.** Một nguồn quyết định tồn kho hoặc cơ chế transaction/consensus/quorum phù hợp xác nhận việc trừ hàng. Khi vùng không đủ điều kiện phối hợp, request có thể **chờ hoặc thất bại**, đánh đổi availability/latency để bảo vệ invariant.

**2. Phân chia quyền bán trước.** Phân bổ trước quota/escrow, ví dụ chỗ cuối được cấp quyền bán cho A và B không còn quota; hệ thống có thể bán cục bộ khi mạng gián đoạn trong giới hạn quota mà không bán quá tổng.

**3. Chấp nhận overbooking và bù trừ.** Trong một số ngành có thể cho đặt vượt hạn mức rồi xử lý hủy/hoàn tiền. Đó là **quyết định nghiệp vụ có chi phí**, không phải hệ thống cuối cùng hội tụ sẽ tự làm tất cả khách hài lòng.

### Lease không đủ nếu không fencing

Nếu chỉ có một “leader” được giữ quyền bán, cần xét trường hợp leader cũ bị pause rồi sống lại. Với stateful backend, một **epoch/fencing token** và cơ chế kiểm tra ở nơi commit giúp chặn lệnh cũ.

### Câu hỏi thiết kế bắt buộc

- “Bán thành công” có nghĩa **reserve**, **payment authorized** hay **ticket issued**?
- Tồn kho có cần không bao giờ âm, hay được phép overbooking?
- Một request còn chờ khi partition kéo dài bao lâu?
- Có cơ chế hoàn tiền nếu payment đã thành công nhưng reserve thất bại?
- Giao diện người dùng đọc từ replica có thể thấy **available** rồi thao tác thực tế bị từ chối không?

**Kết luận case:** Không có góc nhìn toàn cục tức thời là vấn đề về **thông tin và chính sách quyết định**; hệ thống cần chọn rõ bất biến nào phải bảo vệ và đánh đổi điều gì để bảo vệ nó.

## 34. Case study 3: cảm biến IoT, clock lệch và sự kiện đến muộn

Hệ thống có ba cảm biến nhiệt độ ở những vị trí khác nhau. Mỗi thiết bị tự ghi timestamp, rồi gửi qua gateway khi có mạng.

### Dữ liệu đầu vào

```json
[
  {"sensor":"S-A","measured_at":"2026-11-29T10:00:00Z","received_at":"2026-11-29T10:00:02Z","temp_c":25.0},
  {"sensor":"S-B","measured_at":"2026-11-29T10:01:05Z","received_at":"2026-11-29T10:00:03Z","temp_c":27.0},
  {"sensor":"S-C","measured_at":"2026-11-29T09:58:00Z","received_at":"2026-11-29T10:00:10Z","temp_c":24.0}
]
```

Các timestamp ví dụ giả định theo UTC, nhưng nhìn vào bản ghi `S-B`, thời gian đo lại **sau thời gian server nhận**. Những khả năng gồm:

- Clock cảm biến B chạy nhanh.
- Gateway/server có clock sai.
- Timestamp được tạo sai nguồn hoặc định dạng.
- Record bị giả mạo hoặc mapping schema sai.

Không nên tự động sắp thời gian và kết luận B đã “gửi dữ liệu từ tương lai” theo nghĩa vật lý.

### Tách ba trục thời gian

1. **Measured/event time:** do cảm biến định nghĩa.
2. **Gateway/ingestion time:** khi một hệ thống nhận message.
3. **Processing/commit time:** khi pipeline xử lý và lưu kết quả.

Để phân tích nhiệt độ tại thời điểm đo, event time có ý nghĩa; để giám sát độ trễ hệ thống, so ingestion/processing time có ích; nhưng cần chính sách **hiệu chỉnh clock** và quality flag.

### Sequence và boot epoch

Một bản ghi có thể có:

```json
{"sensor":"S-A","boot_id":"boot-47","sequence":1031,"measured_at":"2026-11-29T10:00:00Z","temp_c":25.0}
```

`sequence` tăng theo message trong một `boot_id`; với reboot, nó có thể reset. Cặp `(sensor_id,boot_id,sequence)` có thể giúp dedup khi gateway retry theo giao thức định danh đã xác thực. Nhưng nếu ID có thể bị tái sử dụng hoặc collision, cần thêm quy tắc.

### Late events và tính toán cửa sổ

Một stream tính trung bình nhiệt độ theo cửa sổ 5 phút:

- Dữ liệu đúng event time nhưng đến sau 10 phút có được cập nhật kết quả cũ không?
- Có xuất **preliminary result** rồi **correction** sau đó?
- Khi một sensor offline 1 giờ, dữ liệu gửi bù có làm dashboard “đảo ngược” thời gian không?
- Có cần giới hạn event time future skew để chống dữ liệu lỗi?

Các câu hỏi này là **hợp đồng dữ liệu và vận hành**, không thể chỉ giải bằng cách gọi `time.time()` trên server.

### Trường hợp điều khiển thiết bị thật

Nếu dữ liệu được dùng để bật/tắt thiết bị, cần chú ý **độ mới và deadline** hơn nhiều so với một bảng tổng hợp thống kê. Một lệnh “mở van” đến muộn không thể được xử lý như một phép đo nhiệt độ lịch sử đến muộn.

**Kết luận case:** phải phân biệt **thời gian sự kiện, thời gian quan sát, độ tin cậy của clock và quan hệ nhân quả**, rồi định nghĩa cách hệ thống hành động khi dữ liệu chậm hoặc không chắc chắn.

## 35. Những ngộ nhận phổ biến cần tránh

### “Đồng hồ hai server được NTP đồng bộ thì luôn bằng nhau”

Không. NTP giúp **ước lượng và điều chỉnh offset**, không xóa network delay, bất đối xứng, sai số nguồn và clock drift. Phải kiểm tra **uncertainty và độ lệch quan sát** nếu ứng dụng nhạy thời gian.

### “Timestamp có nanosecond nghĩa là chính xác tới nanosecond”

Không. Độ phân giải API khác độ chính xác so với thời gian tham chiếu UTC, đặc biệt khi so giữa các host.

### “Giờ hiển thị trên hai máy khác nhau vì timezone nên đồng hồ vật lý chắc chắn sai”

Không. Timezone có thể là **cách hiển thị cùng một thời điểm**. Khi so log phải chuẩn hóa timezone/offset và cả nguồn đồng hồ; khác múi giờ không tự là clock skew.

### “Wall-clock luôn tăng”

Không. OS có thể điều chỉnh tiến/lùi hoặc điều chỉnh tốc độ clock. Dùng monotonic clock để đo duration cục bộ theo hợp đồng API.

### “Monotonic timestamp của máy A có thể so với B”

Không mặc định. Hai clock monotonic có **epoch và quy tắc riêng**, không nên truyền số tuyệt đối rồi trừ như cùng một hệ tọa độ.

### “RTT 40 ms chứng minh one-way delay 20 ms”

Không. Hai chiều có thể khác nhau và peer có processing delay.

### “Message nhận tại B có timestamp nhỏ hơn lúc gửi ở A nghĩa là truyền ngược thời gian”

Không. Thường do clock offset/skew hoặc instrumentation. Quan hệ gửi→nhận theo causality vẫn đúng.

### “Timestamp vật lý lớn hơn chứng minh sự kiện xảy ra sau theo nhân quả”

Không khi đồng hồ khác nhau hoặc chưa có bounds thích hợp. Và dù clock hoàn hảo, **xảy ra sau theo thời gian** không đồng nghĩa sự kiện bị ảnh hưởng nhân quả bởi sự kiện trước.

### “Hai sự kiện concurrent nghĩa là diễn ra đúng cùng một microsecond”

Không. Concurrent theo happens-before nghĩa là **không có quan hệ nhân quả** theo mô hình; chúng có thể xảy ra ở hai thời điểm thật khác nhau.

### “Lamport clock là thời gian UTC do server cấp”

Không. Nó là **bộ đếm logic** phản ánh thứ tự một phần sự kiện.

### “Lamport timestamp nhỏ hơn luôn chứng minh happens-before”

Không. Chỉ có chiều `a→b` ⇒ `L(a)<L(b)`. Ngược lại không đúng.

### “Vector clock có thứ tự toàn phần”

Không. Hai vector có thể **không so sánh được**, qua đó biểu diễn concurrency theo mô hình.

### “Vector clock tự sửa xung đột nội dung”

Không. Vector xác định quan hệ version; merge và xử lý bất biến cần quy tắc nghiệp vụ/CRDT/transaction.

### “HLC cung cấp UTC chính xác tuyệt đối”

Không. Nó kết hợp thành phần vật lý và logic, có thể mang theo sai lệch clock và còn cần assumptions/protocol.

### “Một lệnh lấy trạng thái tất cả node sẽ chụp đúng một thời điểm”

Không. Mỗi request/response có độ trễ; node có thể tiếp tục đổi trạng thái trước, trong và sau lần lấy mẫu.

### “Cộng số dư local của mọi node luôn bằng tổng thực”

Không nếu bỏ qua **in-flight messages** hoặc các local state không tạo thành consistent cut.

### “Snapshot hợp lệ thì mọi local timestamp bằng nhau”

Không. Consistent cut được định nghĩa bằng **đóng theo nhân quả**, không cần cùng một UTC timestamp.

### “Chandy–Lamport hoạt động nguyên xi khi kênh mất gói và không FIFO”

Không. Thuật toán nguyên bản dựa trên giả định message channels đáng tin, FIFO và xử lý marker đúng; mô hình khác cần biến thể.

### “Dashboard trung tâm thấy tất cả node theo thời gian thật”

Không. Dashboard nhận **các quan sát ở những thời điểm khác nhau** và có thể còn dùng cache.

### “Không thấy heartbeat chắc chắn node đã chết”

Không. Node có thể chậm, bị partition, pause hoặc message bị mất; failure detector dùng **sự nghi ngờ** dưới giả định.

### “Timeout đã hủy giao dịch phía server”

Không. Timeout phía client chỉ cho biết client chưa nhận kết quả đúng hạn; server có thể đã commit.

### “Retry luôn chỉ tăng độ tin cậy và không có tác dụng phụ”

Không. Retry không giới hạn có thể gây **retry storm** và lặp side effect nếu thiếu idempotency.

### “Tổng timeout của một request bằng timeout của từng dependency”

Không. Khi gọi tuần tự nhiều dependency, tổng thời gian có thể vượt xa timeout của từng chặng. Cần **deadline budget end-to-end**.

### “Gửi raw monotonic deadline sang node khác là chuẩn”

Không. Monotonic clock giữa hai host thường không có chung epoch; cần truyền duration/budget hoặc deadline có quy ước thời gian và uncertainty phù hợp.

### “Lease hết hạn thì worker cũ chắc chắn đã dừng”

Không. Worker có thể bị pause rồi tỉnh lại. Cần fencing/epoch được **resource server enforce** khi thao tác có nguy cơ xung đột.

### “Last-write-wins theo wall-clock luôn chọn write thực sự mới nhất”

Không. Clock skew có thể làm write cũ có timestamp lớn hơn write mới về real-time.

### “Eventual consistency nghĩa là mọi replica cập nhật ngay trong vài mili giây”

Không. Eventual convergence không tự quy định thời gian hội tụ cố định.

### “Có quorum giao nhau thì chắc chắn hệ thống linearizable”

Không. Quorum intersection cần **protocol đọc/ghi, version, epoch, commit** tương ứng; nó không đủ một mình.

### “Có CRDT thì mọi bất biến nghiệp vụ không cần phối hợp”

Không. Hội tụ dữ liệu không tự đảm bảo invariant như “tồn kho không âm” hoặc “mỗi vé chỉ bán một lần”.

### “Timestamp DB là thứ tự commit duy nhất toàn hệ thống”

Không. Phải biết timestamp do **app, database hay transaction manager** đặt và ý nghĩa của nó. Không suy từ tên field.

### “Message broker đảm bảo thứ tự trong partition thì consumer không thể áp sai thứ tự”

Không. Processing parallelism, retry, commit side effect và nhiều partition có thể tạo thứ tự khác nhau nếu ứng dụng không ràng buộc.

### “Trace ID và idempotency key là cùng một thứ”

Không. Trace ID giúp nối hành trình request; idempotency key giúp nhận dạng **một ý định nghiệp vụ** qua retry.

### “HTTP 202 nghĩa là job đã hoàn tất”

Không. Đó thường là accepted-for-processing. Cần endpoint/trạng thái kết quả phù hợp.

### “CAP nghĩa là mọi hệ thống phải chọn cố định đúng hai chữ trong C/A/P”

Không. Đánh đổi phụ thuộc **partition, consistency definition, loại operation và availability**. Một nhãn giản lược không thay thiết kế protocol.

### “Giảm latency mạng là đủ loại bỏ mọi sai khác giữa các node”

Không. Cho dù network rất nhanh, process scheduling, clock offset, replication, cache, commit timing và lỗi từng phần vẫn khiến quan sát khác nhau.

## 36. Bài tập thực hành

Làm bài trước khi xem đáp án. Mỗi câu cần phân biệt **quan sát** với **sự thật được protocol bảo đảm**. Với bài toán tính toán, ghi đơn vị và giả định; với bài thiết kế, nêu rõ sự kiện nào có thể đã xảy ra trước khi timeout/partition.

**Bài 1 — Hệ phân tán.** Một ứng dụng có API, database, worker và message queue nằm ở bốn process khác nhau. Vì sao trạng thái ở bốn thành phần không mặc định đồng bộ tức thời?

**Bài 2 — Độ trễ end-to-end.** Một request qua các chặng tuần tự gồm client 3 ms, network đi 15 ms, server queue 8 ms, DB 42 ms, network về 12 ms. Theo mô hình cộng, tổng bao nhiêu ms?

**Bài 3 — RTT.** Một probe có RTT 100 ms. Có thể khẳng định one-way delay là 50 ms không? Nêu hai nguồn bất định.

**Bài 4 — Clock offset.** Tại cùng một thời điểm tham chiếu, A đang nhanh 8 ms, B chậm 7 ms. A nhanh hơn B bao nhiêu?

**Bài 5 — Clock drift.** Đồng hồ chạy nhanh ổn định 25 ppm. Nếu không đồng bộ trong 2 giờ, sai lệch tăng khoảng bao nhiêu ms do rate error?

**Bài 6 — Resolution.** API hiển thị timestamp ở độ phân giải nanosecond. Có chứng minh độ chính xác đồng bộ giữa máy A/B là 1 ns không? Vì sao?

**Bài 7 — NTP offset.** Dùng `t_1=1000`, `t_2=1018`, `t_3=1022`, `t_4=1040` (ms). Tính ước lượng offset B−A và network RTT không kể processing server theo công thức NTP đơn giản.

**Bài 8 — NTP bất đối xứng.** Forward delay 12 ms, reverse delay 32 ms. Trong mô hình offset NTP giả sử đối xứng, sai số độ lớn vì bất đối xứng bao nhiêu?

**Bài 9 — Monotonic.** Cần đo thời gian một request trong cùng process. Nên dùng wall-clock hay monotonic? Có nên gửi nguyên số `time.monotonic()` sang server khác để so?

**Bài 10 — Timestamp ngược.** A ghi log gửi `12:00:00.200`, B ghi log nhận `12:00:00.100`. Có phải message đi ngược thời gian? Kết luận chắc chắn nào vẫn đúng?

**Bài 11 — Happens-before.** A gửi message m cho B, B xử lý rồi gửi n cho C, C nhận n. Nêu quan hệ nhân quả giữa việc gửi m và nhận n.

**Bài 12 — Concurrency.** Hai process không trao đổi message và mỗi process có một local event. Từ mô hình happens-before, có thể nói một event ảnh hưởng event kia không?

**Bài 13 — Lamport clock.** P có `L=5` và nhận message timestamp `9`. Timestamp sự kiện nhận theo quy tắc phổ biến là bao nhiêu?

**Bài 14 — Lamport clock.** Hai sự kiện `a` và `b` có `L(a)=3` và `L(b)=7`. Có thể kết luận `a→b` không? Vì sao?

**Bài 15 — Lamport total order.** Hai sự kiện khác process có cùng Lamport timestamp 10. Làm sao định một thứ tự toàn phần ổn định? Thứ tự ấy có tự chứng minh causal dependency không?

**Bài 16 — Vector comparison.** So sánh `[2,1,0]` và `[2,2,0]`. Quan hệ nào được phản ánh theo phép so từng thành phần?

**Bài 17 — Concurrent vectors.** So sánh `[3,1]` với `[2,2]`. Vì sao chúng không được xếp theo causal before chỉ bằng một phép so số tổng?

**Bài 18 — Vector receive.** P2 có vector `[0,3]`, nhận message mang vector `[4,1]`. Theo quy tắc merge=max rồi tăng thành phần P2, vector mới là bao nhiêu?

**Bài 19 — Metadata cost.** Vector clock cho 1.000 process dùng mỗi thành phần unsigned 64-bit (8 byte), bỏ qua mọi overhead. Một timestamp vector nguyên vẹn dài bao nhiêu byte?

**Bài 20 — HLC.** A tạo hai sự kiện trong cùng millisecond vật lý và B nhận message của A trong khi wall-clock của B chậm. Vì sao chỉ một số milli UTC không đủ tạo nhãn causal phù hợp? HLC làm gì?

**Bài 21 — Consistent cut.** Một cut chứa sự kiện B nhận message nhưng không chứa A gửi message đó. Cut có nhất quán về nhân quả không?

**Bài 22 — In-flight message.** A đã trừ 30 từ 100 và gửi message chuyển tiền cho B; B chưa cộng. Tại cut nhất quán sau gửi trước nhận, cần tính 30 đang ở đâu để giữ bất biến tổng tiền?

**Bài 23 — Chandy–Lamport.** Thuật toán snapshot chuẩn vì sao quan tâm kênh FIFO và marker? Snapshot có yêu cầu mọi node chụp cùng UTC millisecond không?

**Bài 24 — Dashboard.** Một UI tập hợp trạng thái từ bốn service, nhưng mỗi service trả số đo ở thời điểm khác nhau và một service timeout. UI có thể khẳng định đó là trạng thái toàn cục tức thời không?

**Bài 25 — Failure detector.** Node A không nhận heartbeat từ B trong 10 giây. Có thể khẳng định B đã crash không? Nêu ba giả thuyết khác.

**Bài 26 — Tail amplification.** 10 shard được gọi song song, mỗi shard độc lập có 2% xác suất trễ vượt `t`. Xác suất ít nhất một shard chậm là bao nhiêu?

**Bài 27 — Timeout budget.** Request cần gọi ba service tuần tự, mỗi service timeout 400 ms, trong khi user deadline 500 ms. Rủi ro thiết kế là gì?

**Bài 28 — Retry.** Một service đang quá tải. Vì sao 10.000 client retry đồng thời ngay sau timeout có thể làm tình hình tệ hơn? Nêu các giới hạn cần có.

**Bài 29 — Idempotency.** Một lệnh đặt hàng đã được DB commit nhưng response mất. Client retry với idempotency key giống ban đầu. Server cần làm gì để tránh tạo hai đơn?

**Bài 30 — TTL.** Token tuyệt đối hết hạn tại `2026-12-01T00:00:00Z` và verifier có clock nhanh 3 phút. Điều gì có thể xảy ra? Có nên mở vô hạn skew tolerance không?

**Bài 31 — Lease.** Worker A có lease nhưng pause; lease hết và B được cấp quyền; A thức dậy và ghi. Vì sao fencing token cần được kiểm tra ở nơi ghi?

**Bài 32 — Stale read.** Client ghi x=2 ở primary rồi đọc x=1 ở replica chưa đồng bộ. Hợp đồng read-your-writes có được đáp ứng không? Một cách xử lý?

**Bài 33 — LWW.** A có clock nhanh 2 giây và viết trước B theo thời gian thật; timestamp A lớn hơn B. LWW chọn A. Có thể nói A là write mới nhất về real-time không?

**Bài 34 — Quorum.** Với 7 replica, hai quorum có kích thước 4. Chúng giao nhau ít nhất bao nhiêu node? Giao nhau tự đủ cho linearizability chưa?

**Bài 35 — Event log.** Consumer nhận bản ghi version 8 trước version 7 của cùng object. Nếu cả hai là snapshot state, nguy cơ gì khi áp bản version 7 cuối?

**Bài 36 — Event time.** Sensor gửi dữ liệu có `measured_at` chậm 15 phút so với `received_at`. Muốn tính trung bình nhiệt độ theo thời gian đo thì dùng thời gian nào? Cần chính sách gì?

**Bài 37 — Database.** Transaction T1 đặt timestamp trước T2 nhưng commit sau T2. Có thể sort `created_at` để khẳng định commit order không?

**Bài 38 — Trace.** Trace A→B hiển thị span B “bắt đầu” trước span A theo wall-clock. Có thể suy ra B tự làm trước khi A gọi không? Cần dữ liệu nào?

**Bài 39 — 202 Accepted.** API trả HTTP `202` với `job_id`. Có thể kết luận công việc đã hoàn thành không? Client nên được hỗ trợ cơ chế nào?

**Bài 40 — Bài toán tổng hợp.** Hai vùng A/B cùng thấy một vé cuối còn trống. Mạng bị partition, mỗi vùng tự bán một vé và hứa thành công. Vì sao đồng bộ và chọn timestamp lớn nhất sau đó không giải quyết được toàn bộ nghiệp vụ? Đề xuất ít nhất hai chiến lược hệ thống.

## 37. Đáp án và giải thích

### Bài 1 — Trạng thái phân tán

Mỗi process có **RAM, lịch xử lý, dữ liệu đã nhận và các cơ chế commit/cache** riêng. Message qua queue/network có thể chậm, mất, bị retry hoặc chưa được xử lý. Do đó trạng thái các nơi có thể khác nhau trong lúc hệ thống phối hợp, tùy consistency model.

### Bài 2 — Tổng độ trễ

\[
3+15+8+42+12=\boxed{80\ \mathrm{ms}}.
\]

Đây là mô hình tuần tự, chưa tính retry hoặc những công việc chồng lấp.

### Bài 3 — RTT không phải một chiều

**Không.** RTT 100 ms gồm chiều đi, xử lý bên nhận và chiều về. Đường có thể **bất đối xứng**, queueing thay đổi và server có processing delay. Muốn đo one-way qua hai máy cần giả định/giới hạn đồng bộ clock đủ chặt.

### Bài 4 — Offset hai máy

A nhanh `+8 ms` so với tham chiếu, B chậm `-7 ms`, vậy:

\[
\theta_A-\theta_B=8-(-7)=\boxed{15\ \mathrm{ms}}.
\]

A hiển thị thời gian sớm hơn B **15 ms** tại cùng thời điểm tham chiếu.

### Bài 5 — Drift

Hai giờ = `7200 s`. Với rate error `25 ppm` không đổi:

\[
7200\times25\times10^{-6}
=0.18\ \mathrm{s}=\boxed{180\ \mathrm{ms}}.
\]

Chưa tính offset ban đầu hoặc điều chỉnh clock trong giai đoạn ấy.

### Bài 6 — Resolution và accuracy

**Không.** Một API có thể trả số nanosecond nhưng phần cứng, OS, đồng bộ NTP/PTP và đường truyền có sai số lớn hơn nhiều. **Độ phân giải hiển thị không phải bảo đảm độ chính xác liên host**.

### Bài 7 — NTP

Với `t_1=1000`, `t_2=1018`, `t_3=1022`, `t_4=1040`:

\[
\widehat{\theta}_{B-A}
=\frac{(1018-1000)+(1022-1040)}{2}
=\boxed{0\ \mathrm{ms}}.
\]

\[
\widehat{\delta}
=(1040-1000)-(1022-1018)
=40-4=\boxed{36\ \mathrm{ms}}.
\]

Đây là ước lượng một lần trao đổi với giả định đồng hồ chạy gần ổn định/độ trễ gần đối xứng.

### Bài 8 — Sai số bất đối xứng

\[
\left|\frac{12-32}{2}\right|
=\boxed{10\ \mathrm{ms}}.
\]

Độ lệch này phát sinh nếu coi hai chiều bằng nhau khi chúng khác nhau 20 ms theo mô hình lý tưởng.

### Bài 9 — Chọn clock

Dùng **monotonic clock** để đo duration trong cùng process theo hợp đồng nền tảng. Không so thẳng một giá trị monotonic ở A với giá trị ở B, vì epoch/thang có thể khác. Với deadline xuyên host, cần **time budget/protocol** hoặc absolute time có assumptions rõ.

### Bài 10 — Log ngược thời gian

**Không** có bằng chứng message truyền ngược thời gian. Clock B có thể chậm hơn A, timestamp được lấy ở những tầng khác nhau hoặc clock vừa điều chỉnh. Với message đã nhận đúng giao thức, **gửi message xảy ra trước nhận message theo quan hệ nhân quả**.

### Bài 11 — Quan hệ bắc cầu

`send_A(m) → receive_B(m)`; sau đó B xử lý/gửi n, rồi C nhận. Theo thứ tự local, message và bắc cầu:

\[
\boxed{\mathrm{send}_A(m)\to\mathrm{receive}_C(n)}.
\]

Không cần A giao tiếp trực tiếp C để có quan hệ nhân quả.

### Bài 12 — Hai sự kiện độc lập

Nếu không có quan hệ thứ tự cục bộ chung hoặc chuỗi message liên kết, hai sự kiện **concurrent theo happens-before**. Không suy rằng một sự kiện có thể ảnh hưởng trực tiếp sự kiện kia chỉ từ wall-clock; cũng không suy rằng chúng phải chạy đúng cùng thời điểm vật lý.

### Bài 13 — Lamport receive

\[
L_{\mathrm{new}}=\max(5,9)+1=\boxed{10}.
\]

Phép tăng biểu diễn sự kiện nhận sau message mang timestamp 9.

### Bài 14 — Lamport không suy chiều ngược

**Không.** `L(a)=3<L(b)=7` là điều kiện tương thích với `a→b`, nhưng hai sự kiện có thể concurrent và được gán số logic khác nhau. Tính chất chỉ bảo đảm `a→b\implies L(a)<L(b)`.

### Bài 15 — Tie-breaker

Có thể sắp theo cặp `(Lamport timestamp, process ID)` với thứ tự ID cố định, bổ sung định danh sự kiện nếu cần uniqueness. Kết quả là một total order **được lựa chọn**, không chứng minh mỗi cặp sự kiện có causal dependency.

### Bài 16 — Vector before

`[2,1,0]≤[2,2,0]` ở mọi thành phần và có một thành phần tăng, nên:

\[
\boxed{[2,1,0]<[2,2,0]}.
\]

Theo mô hình vector clock chuẩn, nhãn trước phản ánh sự kiện **happens-before** sự kiện mang nhãn sau.

### Bài 17 — Vector concurrent

`[3,1]` lớn hơn theo chiều đầu nhưng nhỏ hơn theo chiều thứ hai so với `[2,2]`; không vector nào ≤ vector kia theo từng thành phần. Vì vậy **concurrent** trong mô hình vector clock chuẩn. Tổng các thành phần hoặc thứ tự từ điển **không phải phép kiểm tra causal order**.

### Bài 18 — Merge rồi tăng

P2 trước nhận: `[0,3]`. Message mang `[4,1]`:

\[
\max([0,3],[4,1])=[4,3].
\]

Tăng thành phần thứ hai (P2):

\[
\boxed{[4,4]}.
\]

### Bài 19 — Chi phí vector

`1000×8=8000 byte`, khoảng **8.000 byte thập phân**, trước overhead của serialization, process ID, network headers, metadata và cơ chế xử lý membership. Đây là minh họa lý do vector size có thể đáng kể trong hệ lớn.

### Bài 20 — HLC

Hai sự kiện trong cùng millisecond có thể cùng physical timestamp; peer chậm có thể ghi thời gian nhỏ hơn khi nhận. HLC kết hợp **physical component + logical counter** và quy tắc cập nhật khi nhận message để tạo nhãn tiến theo causality trong mô hình phù hợp, không biến clock vật lý thành đồng hồ tuyệt đối.

### Bài 21 — Cut không nhất quán

**Không.** Nếu cut chứa `receive(m)` mà bỏ `send(m)`, nó vi phạm điều kiện **đóng theo nhân quả**:

\[
b\in C\land a\to b\Rightarrow a\in C.
\]

### Bài 22 — Tiền đang truyền

A còn 70, B còn 0, còn **30 đơn vị trong message đang truyền**. Snapshot cần tính trạng thái kênh ấy để tổng vẫn là 100 trong mô hình chuyển tiền bảo toàn giá trị. Nếu bỏ qua in-flight message, phép cộng local state cho kết quả sai.

### Bài 23 — Marker/FIFO

Marker phân ranh các message trước/sau local snapshot trên kênh **FIFO**, nhờ đó process biết message nào phải được ghi như channel state. Thuật toán chuẩn không yêu cầu snapshot từng node có cùng UTC millisecond; cần **consistent cut và giả định truyền tin phù hợp**.

### Bài 24 — Dashboard stale

**Không.** Kết quả là tập các quan sát có **độ tuổi khác nhau**, thậm chí thiếu C do timeout. Dashboard nên hiển thị timestamp/độ mới/trạng thái thu thập và phân biệt `UNKNOWN` với `UNHEALTHY`, thay vì khẳng định snapshot toàn hệ đồng thời.

### Bài 25 — Failure suspicion

Không. Ba giả thuyết thay thế:

1. Network partition/drop khiến heartbeat không đến.
2. B còn sống nhưng quá tải hoặc GC pause.
3. Heartbeat/response bị queue, proxy hoặc scheduler làm trễ.

Failure detector chỉ **nghi ngờ** theo timeout, trừ khi có bảo đảm khác từ failure model/protocol.

### Bài 26 — Xác suất ít nhất một shard chậm

Với 10 shard độc lập và xác suất chậm mỗi shard `p=0.02`:

\[
P(\text{ít nhất một chậm})
=1-(1-p)^{10}
=1-0.98^{10}
\approx\boxed{18.29\%}.
\]

Kết quả phụ thuộc giả định **độc lập**; thực tế shared dependencies có thể khiến latency tương quan.

### Bài 27 — Timeout budget

Ba dependency tuần tự có thể khiến request chờ tới khoảng **1.200 ms** chỉ trong timeout các chặng, vượt user deadline 500 ms. Cần propagate **deadline/budget còn lại**, giới hạn queue/wait, cancellation theo khả năng và xử lý kết quả có thể đã commit.

### Bài 28 — Retry storm

Nếu 10.000 client phát lại cùng lúc, service đang nghẽn nhận thêm hàng loạt request, queue tăng, timeout tiếp và lặp vòng. Cần:

- Exponential backoff **có jitter**.
- Tổng deadline và retry budget.
- Phân loại lỗi nào đáng retry.
- Circuit breaker/load shedding/backpressure khi phù hợp.
- Idempotency cho tác vụ có side effect.

### Bài 29 — Idempotency

Server cần gắn key với **một ý định nghiệp vụ** và danh tính/scope, ghi kết quả trong transaction với unique constraint hoặc cơ chế tương đương. Khi retry cùng key, **tra kết quả đã lưu/trạng thái hiện có**, không tự tạo đơn mới. Khi key bị dùng lại với payload khác, xử lý xung đột theo contract.

### Bài 30 — Clock lệch và token

Verifier nhanh 3 phút có thể cho rằng `exp` đã qua trước thời điểm thật theo issuer, từ chối token sớm. Có thể cấu hình **skew leeway nhỏ, có kiểm soát** dựa trên hạ tầng đồng bộ và yêu cầu bảo mật; leeway vô hạn làm kéo dài cửa sổ token bị lạm dụng và phá hợp đồng hết hạn.

### Bài 31 — Fencing

A có thể vẫn giữ thông tin lease cũ khi tỉnh lại. **Nơi ghi dữ liệu** phải so fencing token/epoch với giá trị đã chấp nhận để từ chối lệnh của A sau khi B có token mới. Kiểm tra chỉ ở coordinator không ngăn một request cũ đang bay tới storage.

### Bài 32 — Read-your-writes

**Không** trong quan sát đã mô tả: client ghi `x=2` hoàn tất nhưng đọc ngay thấy `x=1`. Một cơ chế có thể bảo đảm read-your-writes là **đọc từ primary** hoặc chờ/đọc replica đã đạt **version/log index** mà ghi của client cần.

### Bài 33 — LWW và đồng hồ

Không. A viết trước về real-time nhưng clock nhanh nên timestamp A lớn; LWW chọn A theo **quy tắc timestamp**, không phải theo thứ tự thao tác thật. Nếu nghiệp vụ cần thứ tự mạnh, phải có protocol commit/version/consensus phù hợp.

### Bài 34 — Quorum intersection

Với 7 replica, hai quorum kích thước 4:

\[
|Q_1\cap Q_2|\ge 4+4-7=\boxed{1}.
\]

**Giao nhau không đủ** để đảm bảo linearizability; còn phải đảm bảo phiên bản/log đúng, fencing leader, read/write protocol, membership và commit semantics.

### Bài 35 — Consumer áp version cũ

Nếu áp state snapshot version 8 rồi version 7, state có thể **quay về phiên bản cũ**. Một cách là ghi nhận version cao nhất theo entity và chỉ chấp nhận snapshot mới hơn bằng phép kiểm tra nguyên tử thích hợp. Nếu event là delta thay vì snapshot, cần thiết kế ordering/dedup khác.

### Bài 36 — Event time của sensor

Muốn thống kê theo thời điểm **đo**, dùng `measured_at` sau khi áp chính sách kiểm tra/correct clock hợp lý. Cần watermark/late-event policy, ngưỡng future/past skew, xử lý cập nhật cửa sổ đã công bố và phân biệt độ lệch clock với network delay.

### Bài 37 — Created_at và commit

**Không.** T1 có timestamp sớm hơn nhưng commit sau T2. Nếu cần commit order phải dựa vào **cơ chế/metadata do DB bảo đảm** theo contract, không chỉ timestamp ứng dụng gán khi bắt đầu hoặc tạo object.

### Bài 38 — Tracing có clock lệch

Không thể suy rằng B tự chạy trước A. Parent/child span hoặc RPC message ID cho biết **quan hệ gọi/nhận**, còn timestamp hai host có thể bị skew. Cần span relationships, local monotonic duration, đồng bộ clock, log ở các boundary và dữ liệu mạng tương ứng.

### Bài 39 — HTTP 202

`202 Accepted` **không tự đảm bảo job completed**. API nên cung cấp `job_id`, endpoint hoặc kênh cập nhật trạng thái `PENDING/RUNNING/SUCCEEDED/FAILED`, quy tắc retry, idempotency và cách truy xuất kết quả bền khi hoàn tất.

### Bài 40 — Vé cuối và network partition

Hai vùng đã **hứa bán thành công cùng một tài nguyên duy nhất**. Chọn timestamp lớn nhất sau khi nối mạng có thể quyết định một record thắng, nhưng **không tự hủy lời hứa/side effect** với người còn lại.

Hai hoặc nhiều hướng:

1. **Quorum/consensus/transaction hoặc leader hợp lệ** để một quyết định commit được bảo vệ; phía mất quorum không thể hứa thành công, đánh đổi availability/latency.
2. **Phân bổ quota/escrow trước** để mỗi vùng chỉ được bán trong quyền đã cấp; với một vé cuối, chỉ một nơi giữ quyền bán.
3. **Cho overbooking có chủ đích**, có quy trình bù trừ/hoàn tiền, nếu nghiệp vụ cho phép, và thông báo rõ hợp đồng.

Thiết kế phải định nghĩa “đặt chỗ” khác “đã xuất vé”, trạng thái thanh toán, retry/idempotency và trách nhiệm bù trừ.

**Tổng kết bài tập:** Những kết quả sai thường bắt đầu từ việc **dùng timestamp làm bằng chứng nhân quả**, **dùng timeout làm bằng chứng thất bại**, hoặc **dùng trạng thái cục bộ làm sự thật toàn hệ**. Muốn hệ thống đúng, hãy nối từng nhận định với bảo đảm cụ thể của clock, message protocol, transaction và mô hình consistency.

## 38. Checklist: thiết kế hệ thống khi không có góc nhìn toàn cục tức thời

Một thiết kế hệ phân tán đáng tin cần trả lời những câu hỏi sau **trước khi triển khai**, nhất là khi có cập nhật dữ liệu, deadline, retry hoặc nhiều replica.

### A. Mô hình hệ thống và nguồn quan sát

1. **Có những process/node nào?** Ranh giới memory, network, database và dịch vụ ngoài ở đâu?
2. **Ai sở hữu trạng thái authoritative?** Có primary, leader hoặc nguồn kết quả cuối cùng không?
3. **Bản sao nào có thể stale?** Replica, cache, dashboard và log cập nhật trễ thế nào?
4. **Giao tiếp bằng message hay shared storage?** Mỗi kênh bảo đảm delivery/order gì?
5. **Trạng thái “thấy ở đây” có nghĩa gì?** Đã nhận, xử lý, commit, replicate hay publish?
6. **Có phân biệt observation time và event/commit time không?** Dữ liệu quan sát được có tuổi bao nhiêu?
7. **Có xác định failure model không?** Crash, partition, message loss/reordering, pause, clock skew và Byzantine behavior có nằm trong phạm vi yêu cầu?

### B. Độ trễ và hiệu năng

8. **Latency end-to-end gồm những chặng nào?** Network, queue, CPU, lock, DB, TLS hay dependency khác?
9. **Đang đo RTT hay one-way delay?** Đo across host có đủ clock uncertainty không?
10. **Dữ liệu latency có percentile không?** p50, p95, p99, timeout và spike theo tải?
11. **Có fan-out hoặc chuỗi tuần tự không?** Tail latency có bị khuếch đại bởi shard chậm nhất?
12. **Deadline được chia sẻ thế nào?** Mọi dependency có biết budget còn lại không?
13. **Có backpressure/load shedding không?** Service quá tải sẽ từ chối, xếp hàng hoặc phát lại thế nào?
14. **Retry có backoff+jitter và giới hạn không?** Tránh retry storm vào thời điểm sự cố.

### C. Đồng hồ và dấu thời gian

15. **Nguồn wall-clock là gì?** NTP, PTP, hypervisor, thiết bị hay đồng hồ của ứng dụng?
16. **Clock offset/drift được giám sát không?** Có ngưỡng chấp nhận sai lệch và cảnh báo?
17. **Độ chính xác được bảo đảm là bao nhiêu?** Đừng nhầm độ phân giải với accuracy.
18. **Dùng monotonic cho elapsed time chưa?** Có xử lý suspend và restart theo contract?
19. **Có gửi raw monotonic timestamp giữa host không?** Nếu có, cần sửa giao thức.
20. **Timestamp có timezone/epoch/unit không?** UTC, milliseconds vs seconds, leap-second policy và serialization đã rõ?
21. **Token/lease/TTL dựa trên clock nào?** Clock skew leeway có được giới hạn theo risk?

### D. Nhân quả và thứ tự

22. **Cần thứ tự nào?** Local program order, causal order, per-key order, total log order hay commit order?
23. **Có quan hệ send→receive nào chắc chắn?** Đã gắn message IDs và correlation metadata?
24. **Có dùng Lamport clock đúng chiều suy luận không?** `a→b` ⇒ `L(a)<L(b)`, không suy ngược.
25. **Có cần phát hiện concurrent writes không?** Vector/version clock, version check hay CRDT?
26. **Định danh process/epoch có rõ không?** Clock/state được xử lý thế nào khi restart hoặc membership thay đổi?
27. **Timestamp vật lý có đang quyết định winner không?** Có chấp nhận rủi ro LWW clock skew?
28. **Một total order chỉ để sort log hay để commit trạng thái?** Hai mục tiêu khác nhau.

### E. Nhất quán và snapshot

29. **Mô hình consistency nào được yêu cầu?** Linearizable, sequential, causal, eventual, session guarantees?
30. **Có bất biến nhiều replica không?** Tồn kho không âm, số dư bảo toàn hoặc mỗi vé chỉ bán một lần?
31. **Khi partition có được tiếp tục ghi không?** Quyết định về availability/consistency theo từng operation?
32. **Quorum có protocol cụ thể không?** Intersection không tự bảo đảm đúng.
33. **Replica lag được giới hạn/quan sát không?** User có được read-your-writes?
34. **Snapshot có consistent cut không?** Có message đang bay phải ghi nhận?
35. **Kênh truyền có FIFO/reliability khi dùng snapshot algorithm không?** Nếu không, dùng biến thể thích hợp.
36. **Có cơ chế merge conflict không?** Dữ liệu có thể dùng CRDT hay cần phối hợp?

### F. Thất bại, lease và side effect

37. **Timeout có được xử lý là UNKNOWN không?** Không tự xem request trước thất bại.
38. **Idempotency key gắn với phạm vi nào?** User, action, payload và lifetime đã rõ?
39. **Điểm commit được định nghĩa rõ chưa?** Accepted, queued, processed, durable và completed có phân biệt?
40. **Message delivery guarantee có giới hạn gì?** Broker “exactly once” có bao phủ side effect ngoài không?
41. **Có lưu bền kết quả để đối soát không?** Retry lookup được trạng thái cũ sau restart?
42. **Lease có fencing/epoch được tài nguyên kiểm tra không?** Worker cũ bị pause rồi tỉnh có bị từ chối?
43. **External side effect có bù trừ không?** Email, thanh toán, kho, vận chuyển không luôn rollback như một DB transaction.
44. **Có đường phục hồi sau network partition không?** Conflict, retry, backfill và trạng thái trung gian được xử lý thế nào?

### G. Quan sát và kiểm thử

45. **Trace/span/message IDs đủ để nối chuỗi nhân quả chưa?** Tránh dùng timestamp làm bằng chứng duy nhất.
46. **Có phân biệt clock skew với network delay không?** Log được chuẩn hóa UTC và theo dõi uncertainty?
47. **Dashboard có đánh dấu dữ liệu stale/unknown không?** Không “xanh” một node từ bản ghi quá cũ.
48. **Đã thử injected latency, packet loss và reordering chưa?** Hợp đồng còn đúng khi message chậm?
49. **Đã thử GC pause, worker restart và clock step chưa?** Đặc biệt với lease/deadline.
50. **Đã thử hai writer đồng thời và partition chưa?** Có overbooking, lost update hoặc double charge?
51. **Đã thử database commit thành công nhưng response mất chưa?** Retry có tạo lại side effect?
52. **Đã đo phục hồi, không chỉ thời gian bình thường chưa?** Tail latency, backlog drain, replica catch-up và replay?

### Bảng chẩn đoán nhanh

| Dấu hiệu | Kết luận vội cần tránh | Hướng kiểm tra |
| --- | --- | --- |
| Log B có thời gian trước log A dù B nhận message từ A | “B làm trước A” | Kiểm tra clock skew, trace linkage, send/receive causality |
| Request timeout | “Server chắc chắn chưa xử lý” | Tra idempotency key/trạng thái commit và log tương quan |
| Replica trả bản cũ | “Database mất dữ liệu” | Kiểm tra replication lag, consistency level, source của read |
| Một shard chậm làm API chậm | “Mọi shard đều chậm” | Phân tích fan-out, max latency và p99 từng dependency |
| Heartbeat thất lạc | “Node đã chết” | Kiểm tra network partition, pause, scheduler, failure detector |
| Hai leader cùng ghi | “Lease đã ngăn được rồi” | Kiểm tra term/epoch/fencing ở resource server |
| Dashboard hiển thị trạng thái mâu thuẫn | “Một node chắc có dữ liệu giả” | Kiểm tra observation times, snapshot consistency và in-flight messages |
| Event v8 đến trước v7 | “Broker làm hỏng dữ liệu” | Phân biệt per-partition order, parallel processing, version checks |
| Token bị từ chối trước dự kiến | “User thao tác sai” | Kiểm tra UTC, drift, NTP, leeway và TTL semantics |
| Hệ thống cho hai bên bán vé cuối khi partition | “Sắp timestamp là đủ” | Xác định invariant, quorum/escrow hoặc quy trình bù trừ |

### Một nguyên tắc kiểm tra câu nói về hệ thống

Mỗi khi tài liệu hoặc code nói:

> “Tại thời điểm đó, mọi node đều biết X.”

hãy chuyển thành một mệnh đề có thể kiểm chứng hơn:

> “Những node thuộc tập N đã xác nhận nhận/commit phiên bản V thông qua protocol P trước deadline D, dưới giả định lỗi F.”

Cách diễn đạt sau phơi bày các điều kiện mà giải pháp phụ thuộc. Nếu không thể chỉ ra `N, V, P, D` và failure assumptions, nhiều khả năng câu đầu chỉ là **một giả định chưa được kiểm chứng**.

## 39. Từ vựng cốt lõi và tổng kết

### Bảng thuật ngữ

| Khái niệm | Ý nghĩa ngắn |
| --- | --- |
| **Distributed system** | Nhiều process/node phối hợp qua giao tiếp và trạng thái phân tán |
| **End-to-end latency** | Thời gian từ lúc bắt đầu đến kết thúc một thao tác theo điểm đo |
| **RTT / one-way delay** | Thời gian khứ hồi / độ trễ truyền một chiều |
| **Tail latency** | Các trường hợp chậm nằm ở phần đuôi phân phối, như p99 |
| **Clock offset** | Sai lệch hiển thị giữa clock với tham chiếu ở một thời điểm |
| **Clock drift** | Sai lệch tốc độ clock tích lũy theo thời gian |
| **Wall-clock** | Nguồn thời gian lịch dùng cho UTC/timestamp |
| **Monotonic clock** | Nguồn thời gian thích hợp cho elapsed time cục bộ theo contract |
| **NTP / PTP** | Giao thức/hệ đồng bộ thời gian qua mạng với giả định cụ thể |
| **Time uncertainty** | Khoảng sai số được mô hình hóa/ước lượng khi gán thời gian |
| **Happens-before** | Quan hệ nhân quả qua thứ tự cục bộ, send/receive và tính bắc cầu |
| **Concurrent events** | Hai sự kiện không có quan hệ happens-before theo hai chiều |
| **Lamport clock** | Bộ đếm logic có thứ tự tương thích với causality |
| **Vector clock** | Vector metadata giúp so quan hệ nhân quả/concurrency trong mô hình |
| **Hybrid logical clock** | Nhãn kết hợp thành phần vật lý và logic |
| **Consistent cut** | Tập sự kiện snapshot đóng theo quan hệ nhân quả |
| **In-flight message** | Message đã gửi nhưng chưa nhận tại cut xét |
| **Chandy–Lamport snapshot** | Thuật toán snapshot phân tán dùng marker với giả định kênh phù hợp |
| **Failure detector** | Cơ chế nghi ngờ lỗi dựa trên quan sát/timeout theo mô hình |
| **Deadline / timeout** | Mốc hoàn tất mong muốn / giới hạn chờ một thao tác |
| **Exponential backoff / jitter** | Tăng khoảng chờ retry / phân tán thời điểm retry |
| **Idempotency key** | Định danh giúp xử lý lại cùng một ý định mà không lặp hiệu ứng ngoài ý muốn |
| **Lease / fencing token** | Quyền có thời hạn / thế hệ token để chặn actor cũ |
| **Replication lag / stale read** | Độ trễ cập nhật bản sao / đọc thấy phiên bản cũ |
| **Linearizability** | Mô hình object có thứ tự phù hợp với real-time của thao tác không chồng lấp |
| **Eventual / causal consistency** | Hội tụ dần / bảo toàn quan hệ nhân quả theo mô hình |
| **Quorum** | Tập đủ node cần tham gia/đồng thuận theo protocol |
| **CRDT** | Cấu trúc dữ liệu replica có cơ chế merge hội tụ theo định nghĩa |
| **Event time / processing time** | Lúc sự kiện xảy ra ở nguồn / lúc hệ xử lý |
| **Distributed trace / span** | Metadata nối đường đi của các công việc qua nhiều service |

### Sơ đồ tư duy tổng kết

```mermaid
flowchart TD
    A["Nhiều node có trạng thái riêng"] --> B["Network delay / loss / partition"]
    A --> C["Clock offset / drift / uncertainty"]
    B --> D["Mỗi node chỉ biết điều đã quan sát"]
    C --> D
    D --> E["Causality: happens-before, logical clocks"]
    D --> F["Consistency: replication, quorum, transactions"]
    D --> G["Timeout, retry, idempotency, lease"]
    E --> H["Snapshot / trace / ordering"]
    F --> I["Bảo vệ bất biến nghiệp vụ"]
    G --> I
    H --> J["Quan sát và gỡ lỗi có giới hạn"]
    I --> K["Hệ thống đúng theo hợp đồng"]
    J --> K
```

### Năm kết luận cần ghi nhớ

1. **Độ trễ không chỉ làm ứng dụng chậm:** nó khiến các node ở cùng một “lúc” theo giao diện có thể **biết những điều khác nhau**.
2. **Hai đồng hồ không nhất thiết đồng thuận:** wall-clock phục vụ thời điểm lịch, monotonic phục vụ duration cục bộ, còn quan hệ nhân quả cần **thông điệp và nhãn logic**.
3. **Happens-before là partial order:** Lamport clock bảo toàn một chiều nhân quả; vector clock có thể giúp nhận biết concurrency; không cơ chế nào tự giải quyết mọi xung đột nghiệp vụ.
4. **Không có snapshot toàn cục tức thời miễn phí:** các thuật toán consistent cut phải tính cả trạng thái cục bộ **và** message đang truyền, trong mô hình giao tiếp thích hợp.
5. **Timeout, retry, lease và replica phải có hợp đồng rõ:** không nhận phản hồi không chứng minh thất bại; đồng bộ lại không tự xóa double charge/overbooking; tính đúng cần **version, idempotency, transaction, fencing và các cơ chế nhất quán phù hợp**.

### Kết luận cuối bài

Hệ thống phân tán không vận hành trên một đồng hồ chung hoàn hảo, một mạng tức thời hay một bản trạng thái mà mọi nút đều nhìn thấy đồng thời. Mỗi nút chỉ có **quan sát cục bộ**, cùng thông tin được truyền qua những kênh có độ trễ, lỗi và thứ tự riêng. Đó là lý do việc đo thời gian, sắp xếp log và đưa ra quyết định về dữ liệu phải dựa trên **đúng loại bảo đảm**.

Khi thiết kế, hãy hỏi: **mình biết điều gì chắc chắn, biết nhờ cơ chế nào, và còn điều gì chưa quan sát được?** Dùng monotonic để đo thời lượng tại một process; dùng causality/logical clocks để suy luận thứ tự; dùng consistency protocol và transaction để giữ bất biến; dùng deadline, retry có kiểm soát và idempotency để đối mặt với sự chậm/mất phản hồi; dùng trace và snapshot để chẩn đoán trong giới hạn của chúng.

Đó là nền tảng để chuyển từ một chương trình chạy đúng trên một máy sang một hệ thống gồm nhiều máy vẫn có thể **giải thích, kiểm chứng và phục hồi khi thông tin đến chậm, đồng hồ khác nhau và trạng thái toàn cục không được nhìn thấy ngay lập tức**.
