# Luồng dữ liệu tuần hoàn (CSDF)

## Mục tiêu bài học

Trong **Dataflow Programming**, đồ thị biểu diễn các tác vụ bằng nút và quan hệ truyền dữ liệu bằng cạnh. Một số ứng dụng có lượng dữ liệu được xử lý **thay đổi theo từng lần kích hoạt**, nhưng sự thay đổi ấy lặp lại theo một **chu kỳ cố định đã biết trước**. **Cyclo-Static Dataflow (CSDF)** là mô hình được thiết kế để diễn tả trường hợp này.

Sau bài học, người học có thể:

- Giải thích CSDF và phân biệt nó với **Synchronous Dataflow (SDF)** và dataflow có tốc độ phụ thuộc dữ liệu.
- Biểu diễn một actor bằng các **pha (phase)**, cùng số token tiêu thụ/sinh ra ở mỗi cổng trong từng pha.
- Tính tổng tốc độ theo chu kỳ, lập **phương trình cân bằng token** và tìm số lần kích hoạt lặp lại cho mỗi actor.
- Xây dựng, mô phỏng một **lịch thực thi tuần hoàn** thỏa điều kiện token sẵn có và dung lượng bộ đệm.
- Nhận diện sự khác nhau giữa **cân bằng tốc độ**, **khả năng chạy không deadlock** và **bộ nhớ hữu hạn**.
- Hiện thực mô phỏng CSDF tối giản bằng Java và xác định cách tích hợp với pipeline, executor, Reactive Streams hay hệ xử lý phân tán.

## 1. Vì sao cần CSDF?

Trong **SDF**, mỗi lần một actor được kích hoạt (firing), số token mà nó đọc ở từng cổng đầu vào và ghi ở từng cổng đầu ra là **hằng số**. Nhờ vậy, có thể phân tích trước tốc độ dữ liệu, số lần kích hoạt và nhu cầu bộ đệm.

Tuy nhiên, một số bước xử lý có hành vi tuần hoàn:

- Bộ xử lý tín hiệu tạo **2 mẫu** ở một bước, rồi **1 mẫu** ở bước kế tiếp, sau đó lặp lại 2–1–2–1…
- Một phép đóng gói dữ liệu tiêu thụ lần lượt **1 gói**, rồi **2 gói** trong một chu kỳ cố định.
- Một pipeline đa tốc độ có các giai đoạn tiêu thụ/sản xuất theo những nhịp lặp đã xác định từ thiết kế.

Nếu cố gắng mô hình actor đầu tiên bằng SDF với “1,5 token/lần”, ta đã dùng một tốc độ **không nguyên**, không thể mô tả chính xác từng lần firing. Nếu gom hai bước thành một tác vụ SDF duy nhất tạo 3 token, ta có thể mất thông tin về **thời điểm token trung gian trở nên sẵn sàng**.

CSDF giải quyết vấn đề bằng cách khai báo **một dãy tốc độ nguyên, hữu hạn và tuần hoàn** cho mỗi actor:

~~~text
SDF:    A sản xuất [2], [2], [2], [2], ...
CSDF:   A sản xuất [2], [1], [2], [1], ...
                          ^ lặp lại ^
~~~

Trong CSDF, tốc độ không cố định ở mọi firing, nhưng **mẫu thay đổi là cố định theo pha**. Vì thế vẫn có thể thực hiện nhiều phép phân tích tĩnh quan trọng của dataflow.

> **Ý chính:** CSDF mô tả biến thiên **theo chu kỳ xác định trước**. Nếu số token thay đổi tùy nội dung bản ghi, kết quả phép so sánh hoặc một nhánh xử lý động, đó thường là bài toán cần mô hình dataflow động hoặc một cơ chế mở rộng khác.

## 2. Các khái niệm cốt lõi

### Actor, token, cạnh và FIFO

Một đồ thị CSDF có các thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Actor** | Đơn vị xử lý có thể được kích hoạt nhiều lần | Bộ đọc, bộ lọc, bộ tổng hợp, bộ ghi |
| **Firing** | Một lần actor thực hiện công việc tại pha hiện tại | Bộ lọc đọc 2 token, ghi 1 token |
| **Phase** | Vị trí trong chu kỳ tốc độ của actor | Pha 0, pha 1, pha 2 |
| **Token** | Đơn vị dữ liệu logic truyền qua cạnh | Mẫu âm thanh, bản ghi, khối dữ liệu |
| **Channel/FIFO** | Cạnh có hướng lưu token theo thứ tự đến | Hàng đợi từ A sang B |
| **Initial token/delay** | Token có sẵn trên cạnh trước lần kích hoạt đầu tiên | Trạng thái ban đầu của vòng phản hồi |
| **Periodic schedule** | Chuỗi firing được lặp lại và khôi phục trạng thái pha/bộ đệm phù hợp | A₀, B₀, A₁, B₁, C₀, rồi lặp |

Một token là **đơn vị logic** của mô hình: có thể chứa một số, một object, một batch hay metadata. Vì vậy “sinh 2 token” không nhất thiết có nghĩa sinh hai byte. Kích thước byte trên mỗi token phải được xét thêm khi tính bộ nhớ thực tế.

### Chu kỳ pha

Mỗi actor `v` có số pha `θ_v` (theta) cố định. Nếu pha được đánh số từ 0, tại firing thứ `k` của chính actor đó:

~~~text
phase(v, k) = k mod θ_v
~~~

Ví dụ actor A có hai pha:

~~~text
          Firing #0  #1  #2  #3  #4  #5
Pha A            0   1   0   1   0   1
Số token sinh    2   1   2   1   2   1
~~~

Pha của A chỉ tiến khi **A thực sự firing**. Nếu actor B chạy xen giữa hai firing của A, điều đó không thay đổi vị trí pha của A. Các actor khác nhau có thể có độ dài chu kỳ khác nhau.

Tại mỗi pha, actor quy định **số token nguyên không âm ở từng cổng**:

- `c_{v,e}[i]`: số token actor `v` tiêu thụ trên cạnh đầu vào `e` ở pha `i`.
- `p_{v,e}[i]`: số token actor `v` sản xuất trên cạnh đầu ra `e` ở pha `i`.
- `i ∈ {0, 1, ..., θ_v − 1}`.

Một actor có nhiều đầu vào/đầu ra sẽ có **dãy tốc độ riêng cho từng cổng**, nhưng các dãy đó được chỉ số hóa theo cùng pha firing của actor. Tốc độ có thể bằng **0** ở một pha; ví dụ một pha cập nhật trạng thái nội bộ mà không phát dữ liệu ra cổng nào.

### Khi nào actor có thể firing?

Theo cách mô phỏng FIFO thông dụng, firing tại pha hiện tại được phép khi:

1. Tất cả cạnh đầu vào có **đủ token** cho lượng tiêu thụ ở pha đó.
2. Nếu hệ thống áp dụng FIFO có giới hạn, các cạnh đầu ra có **đủ chỗ** để lưu token sẽ sản xuất, hoặc runtime có cơ chế đặt chỗ/điều tiết tương đương.
3. Tác vụ được scheduler cấp tài nguyên thực thi.

Trong phép mô hình hóa trừu tượng, một firing tiêu thụ đúng số token của pha, thực hiện phép xử lý, rồi tạo đúng số token đầu ra. Runtime thực tế có thể chồng lấp tính toán hoặc xử lý I/O, nhưng phải giữ đúng quan hệ phụ thuộc, thứ tự pha và số token quan sát được.

**Lưu ý:** giới hạn dung lượng FIFO là điều kiện của triển khai có bộ nhớ hữu hạn; nhiều phân tích lý thuyết ban đầu giả sử FIFO có thể lớn tùy ý rồi mới tìm giới hạn an toàn.

## 3. Ví dụ xuyên suốt: ba actor A → B → C

Xét một pipeline xử lý các token đầu vào theo nhịp tuần hoàn:

~~~mermaid
flowchart LR
    A["A · Source<br/>sinh 2, rồi 1 token"] -->|FIFO e1| B["B · Transform<br/>đọc 1, rồi 2<br/>mỗi pha sinh 1"]
    B -->|FIFO e2| C["C · Sink<br/>mỗi lần đọc 2 token"]
~~~

Ý nghĩa các nút:

- **A** là nguồn có hai pha. Pha A₀ sinh 2 token; pha A₁ sinh 1 token.
- **B** có hai pha. B₀ tiêu thụ 1 token và tạo 1 token kết quả; B₁ tiêu thụ 2 token và tạo 1 token kết quả.
- **C** là sink có một pha, mỗi lần tiêu thụ 2 token từ B.

Đây chỉ là một ví dụ toán học để phân tích tốc độ. Token B phát ra có thể là **một kết quả nhóm**, chứa dữ liệu được tổng hợp từ một hoặc hai token đầu vào. Số token không đồng nghĩa số phần tử nghiệp vụ bên trong mỗi token.

| Actor | Độ dài chu kỳ `θ` | Tiêu thụ từ upstream theo pha | Sản xuất sang downstream theo pha | Tổng trong một chu kỳ |
|---|---:|---|---|---|
| A | 2 | Không có đầu vào | `e1: [2, 1]` | e1: 3 |
| B | 2 | `e1: [1, 2]` | `e2: [1, 1]` | e1 đọc 3; e2 ghi 2 |
| C | 1 | `e2: [2]` | Không có đầu ra | e2 đọc 2 |

### Diễn tiến của một chu kỳ

Ban đầu hai FIFO rỗng. Một lịch chạy hợp lệ:

~~~text
A₀  →  B₀  →  A₁  →  B₁  →  C₀
~~~

Bảng theo dõi số token **sau từng firing**:

| Bước | Firing | Thay đổi FIFO A→B | Thay đổi FIFO B→C | Số token A→B | Số token B→C |
|---:|---|---|---|---:|---:|
| 0 | Ban đầu | — | — | 0 | 0 |
| 1 | A₀ | +2 | 0 | 2 | 0 |
| 2 | B₀ | −1 | +1 | 1 | 1 |
| 3 | A₁ | +1 | 0 | 2 | 1 |
| 4 | B₁ | −2 | +1 | 0 | 2 |
| 5 | C₀ | 0 | −2 | 0 | 0 |

Kết quả:

- A đã chạy **đủ hai pha** và sinh tổng cộng 3 token.
- B đã chạy **đủ hai pha**, đọc 3 token và tạo 2 token.
- C đã chạy **một lần**, tiêu thụ 2 token.
- Cả hai FIFO trở về mức ban đầu **0 token**; pha của A, B, C cũng trở về pha đầu chu kỳ.
- **Mức đầy lớn nhất** trong lịch này là 2 token ở FIFO A→B và 2 token ở FIFO B→C.

Ta có thể lặp lại lịch `A₀, B₀, A₁, B₁, C₀` trên các token tiếp theo để xử lý liên tục mà không tăng tồn đọng FIFO qua từng chu kỳ, nếu thời gian/tài nguyên thực thi cho phép.

Một lịch cố gắng gọi `B₁` ngay sau `A₀, B₀` sẽ **không hợp lệ**: lúc đó FIFO A→B chỉ còn 1 token trong khi B₁ cần 2.

## 4. Phương trình cân bằng token

Một pipeline lặp vô hạn cần tránh việc một cạnh có **tồn đọng tăng mãi theo số chu kỳ**. Với mỗi cạnh `e: u → v`, tổng số token sản xuất trong một lần lặp toàn đồ thị phải cân bằng với tổng số token tiêu thụ.

Đặt:

- `θ_u`, `θ_v`: số pha của actor nguồn `u` và actor đích `v`.
- `P_{u,e} = Σ_{i=0}^{θ_u−1} p_{u,e}[i]`: số token `u` sản xuất trên cạnh `e` trong **một chu kỳ đầy đủ của u**.
- `C_{v,e} = Σ_{j=0}^{θ_v−1} c_{v,e}[j]`: số token `v` tiêu thụ trên cạnh `e` trong **một chu kỳ đầy đủ của v**.
- `m_u`, `m_v`: số **chu kỳ đầy đủ** của hai actor trong một lần lặp của lịch toàn đồ thị.

Điều kiện cân bằng trên từng cạnh:

~~~text
m_u × P_(u,e) = m_v × C_(v,e)
~~~

Vì `m` đếm **chu kỳ actor**, số lần firing của actor `v` trong một lần lặp là:

~~~text
q_v = m_v × θ_v
~~~

Đây là điểm dễ nhầm: không được coi `m_v` (số chu kỳ) và `q_v` (số firing) là cùng một đại lượng khi actor có nhiều pha.

### Tính cho đồ thị A → B → C

Trên cạnh e1 (A→B):

~~~text
m_A × (2 + 1) = m_B × (1 + 2)
3 m_A = 3 m_B
=> m_A = m_B
~~~

Trên cạnh e2 (B→C):

~~~text
m_B × (1 + 1) = m_C × 2
2 m_B = 2 m_C
=> m_B = m_C
~~~

Nghiệm nguyên dương nhỏ nhất cho số chu kỳ:

~~~text
m_A = m_B = m_C = 1
~~~

Suy ra số firing trong một lần lặp:

~~~text
q_A = 1 × 2 = 2
q_B = 1 × 2 = 2
q_C = 1 × 1 = 1

Repetition vector theo số firing: q = (2, 2, 1)
~~~

Số firing và thứ tự firing là **hai câu hỏi khác nhau**. Vector `q` cho biết mỗi actor phải chạy bao nhiêu lần để cân bằng; nó **không tự bảo đảm** rằng mọi hoán vị của các firing đó đều hợp lệ.

### Dùng tốc độ trung bình có được không?

Tốc độ sản xuất trung bình của A là `(2+1)/2 = 1,5 token/firing`. Tốc độ tiêu thụ trung bình của B trên e1 cũng là `1,5 token/firing`. Ta có thể dùng các giá trị trung bình này để kiểm tra **cân bằng lâu dài**, nhưng **không được làm tròn thành 1 hoặc 2 token** cho một firing.

Với tính toán chính xác, dùng **tổng số nguyên theo chu kỳ** và nghiệm nguyên cho `m`/`q` sẽ tránh được việc biến quan hệ token thành đại lượng phân số.

### Cân bằng không đồng nghĩa chạy được

Phương trình cân bằng là **điều kiện cần** để một lịch tuần hoàn giữ nguyên số token tồn trên các cạnh, nhưng **chưa đủ** để kết luận:

- Có một thứ tự firing không bị **deadlock**.
- Có thể thực thi với **dung lượng FIFO hữu hạn cụ thể**.
- Pipeline đáp ứng yêu cầu **throughput/latency**.
- Các actor trả kết quả chính xác về mặt nghiệp vụ.

Để trả lời các câu hỏi đó, phải xét **token ban đầu**, trình tự pha, điều kiện đủ token, dung lượng và tài nguyên thực thi.

## 5. Lịch thực thi CSDF và dung lượng bộ đệm

### Định nghĩa lịch tuần hoàn

Một **periodic schedule** là chuỗi firing hợp lệ có thể lặp lại sao cho sau mỗi lần lặp:

1. Pha của từng actor trở về đúng trạng thái bắt đầu tương ứng.
2. Số token trên từng FIFO trở về trạng thái bắt đầu (có thể **khác 0** nếu đồ thị có initial tokens).
3. Không có firing nào tiêu thụ khi thiếu token hoặc vượt giới hạn dung lượng áp dụng cho FIFO.

Với ví dụ ở phần 3, chuỗi:

~~~text
S = [A₀, B₀, A₁, B₁, C₀]
~~~

là một lịch tuần hoàn khả thi cho hai FIFO có dung lượng tối thiểu 2 token theo lịch này.

### Công thức tồn đọng token

Với một cạnh `e`, sau `t` firing trong một lịch:

~~~text
occupancy_e(t)
  = initial_e
  + tổng token được sản xuất lên e trong các firing 1..t
  - tổng token được tiêu thụ từ e trong các firing 1..t
~~~

Lịch hợp lệ phải thỏa:

~~~text
0 ≤ occupancy_e(t) ≤ capacity_e
~~~

cho **mọi tiền tố** của lịch, nếu FIFO có dung lượng hữu hạn. Ở cuối chu kỳ tuần hoàn:

~~~text
occupancy_e(end) = occupancy_e(start)
~~~

Trong ví dụ:

- `max occupancy_(A→B) = 2`.
- `max occupancy_(B→C) = 2`.
- Dung lượng **2 token mỗi FIFO** đủ cho lịch đã chọn.

Con số 2 là **đỉnh tồn đọng của lịch cụ thể**, không phải một bảo đảm rằng mọi scheduler thực thi cùng đồ thị đều dùng tối đa 2 token. Nếu runtime cho A chạy cả hai pha liên tiếp, FIFO A→B có thể lên tới **3 token** trước khi B đọc, đòi dung lượng lớn hơn hoặc bị chặn bởi backpressure.

### Phân biệt bộ đệm logic và bộ nhớ thực tế

“Dung lượng 2 token” chỉ là **đơn vị token**. Nếu mỗi token chứa ảnh 4 MiB, hai token đã chiếm ít nhất khoảng 8 MiB payload, chưa kể object, header, hàng đợi và dữ liệu trung gian trong actor. Cần đánh giá cả kích thước token lớn nhất hoặc phân phối kích thước thực tế.

### Một cách lên lịch cơ bản

Pseudocode cho scheduler mô phỏng, sau khi đã xác định số firing mỗi actor:

~~~text
remaining[v] = q[v] cho mọi actor v
phase[v] = pha đầu được xác định trước

while tồn tại actor có remaining[v] > 0:
    tìm actor v với remaining[v] > 0 và đủ token đầu vào
                  và đủ chỗ ở các FIFO đầu ra
    nếu không tìm thấy:
        báo không có firing hợp lệ ở trạng thái hiện tại
    thực hiện v tại phase[v]
    remaining[v] -= 1
    phase[v] = (phase[v] + 1) mod θ_v

kiểm tra occupancy và phase đã trở về trạng thái đầu
~~~

Đây là thuật toán **tham lam để mô phỏng** một lịch cụ thể, không phải thuật toán đầy đủ để chứng minh rằng không tồn tại lịch khác: lựa chọn actor ở một bước có thể dẫn tới trạng thái kẹt trong khi một lựa chọn khác vẫn chạy được. Để phân tích tổng quát hơn có thể dùng mô hình trạng thái và thuật toán tìm lịch phù hợp với ràng buộc.

### Deadlock trong chu trình phản hồi

Xét hai actor X và Y:

~~~mermaid
flowchart LR
    X["X: consume 1, produce 1"] -->|eXY| Y["Y: consume 1, produce 1"]
    Y -->|eYX| X
~~~

Mỗi actor tiêu thụ 1 token từ upstream và sản xuất 1 token cho downstream ở mọi firing. Phương trình cân bằng có nghiệm `m_X = m_Y = 1`, nhưng **nếu cả hai FIFO ban đầu đều rỗng**, không actor nào có thể firing: hệ thống deadlock ngay từ đầu.

Nếu đặt **một initial token trên eXY**, Y có thể firing trước, phát token lên eYX, sau đó X firing và khôi phục initial token trên eXY. Như vậy, cùng một hệ tốc độ nhưng **đánh dấu ban đầu (initial marking)** khác dẫn tới khả năng chạy khác.

Trong hệ có FIFO giới hạn, deadlock còn có thể xuất hiện khi producer không được ghi vì FIFO đầy, trong lúc các actor cần giải phóng FIFO lại đang chờ dữ liệu ở cạnh khác. Vì vậy phân tích deadlock phải xét cả phụ thuộc dữ liệu và giới hạn tài nguyên.

## 6. Biểu diễn tốc độ và pha trong thiết kế thực tế

### Phân tích theo cổng, không chỉ theo actor

Một actor có thể có hai cổng vào và một cổng ra, ví dụ:

~~~text
                +------------+
Events -------->| in1        |
Metadata ------>| in2  Join  |------> Enriched
                +------------+
~~~

Actor Join có ba pha:

| Pha | Đọc Events | Đọc Metadata | Ghi Enriched |
|---:|---:|---:|---:|
| 0 | 2 | 1 | 2 |
| 1 | 1 | 0 | 1 |
| 2 | 2 | 1 | 2 |
| **Tổng chu kỳ** | **5** | **2** | **5** |

Các dãy tốc độ lần lượt là:

~~~text
consumeEvents   = [2, 1, 2]
consumeMetadata = [1, 0, 1]
produceEnriched = [2, 1, 2]
~~~

Ở pha 1, actor không yêu cầu token mới từ Metadata; nó có thể dùng **metadata đã lưu trong state**, nếu ngữ nghĩa nghiệp vụ được thiết kế như vậy. CSDF chỉ quy định **bao nhiêu token phải đi qua các cổng**; nó không tự định nghĩa giá trị metadata nào được dùng hay cách join nghiệp vụ hoạt động.

Nếu pha 1 thực tế có thể cần 0 hoặc 1 token Metadata tùy bản ghi đang đến, dãy `[1,0,1]` không còn là mô tả đúng cho mọi trường hợp. Khi đó cần thay đổi thiết kế, bổ sung protocol token cố định, hoặc chọn mô hình xử lý động thích hợp.

### Pha không phải cửa sổ thời gian

Một **pha** của CSDF là vị trí trong chu kỳ các lần firing; nó **không nhất thiết** tương ứng một giây, một frame hay một cửa sổ thời gian cố định. Nếu một actor chạy chậm, pha tiếp theo cũng đến chậm. Ngược lại, cửa sổ dữ liệu theo event time là khái niệm của xử lý luồng, có thể cần watermark và chính sách late event riêng.

### Pha có thể có thời gian tính toán khác nhau

Ví dụ A₀ sinh 2 token và mất 5 ms, A₁ sinh 1 token và mất 1 ms. Tốc độ token CSDF đã cố định, nhưng thời gian mỗi pha khác nhau sẽ ảnh hưởng throughput và độ trễ. Nếu cần phân tích thời gian, ta phải gắn thêm **thời gian thực thi của từng pha**, thông tin scheduler và ràng buộc tài nguyên.

Nếu thời gian chạy thay đổi không dự đoán được vì mạng, cache hoặc tải CPU, phân tích thời gian tĩnh chỉ cung cấp **giới hạn hoặc ước lượng theo các giả định**, không thay thế đo đạc runtime.

## 7. Hiện thực mô phỏng CSDF bằng Java 17+

Ví dụ sau dùng FIFO trong bộ nhớ và **lịch chạy tĩnh** từ phần 3. Mục tiêu là quan sát phase index, số token vào/ra và kiểm tra giới hạn bộ đệm. Đây là một bộ mô phỏng dễ kiểm tra; hệ thống production có thể dùng thread pool, actor runtime hoặc một scheduler phức tạp hơn.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

public class CsdfDemo {
    // A có 2 pha: lần lượt sinh 2 và 1 token.
    static final int[] A_PRODUCE = {2, 1};

    // B có 2 pha: lần lượt tiêu thụ 1 và 2 token; mỗi lần tạo 1 token.
    static final int[] B_CONSUME = {1, 2};

    static final int CAP_AB = 2;
    static final int CAP_BC = 2;

    static int phaseA = 0;
    static int phaseB = 0;
    static int nextId = 1;

    static final Deque<Integer> ab = new ArrayDeque<>();
    // Mỗi phần tử của bc là MỘT token chứa một danh sách dữ liệu.
    static final Deque<List<Integer>> bc = new ArrayDeque<>();

    static void requireSpace(Deque<?> fifo, int willAdd,
                             int capacity, String edge) {
        if (fifo.size() + willAdd > capacity) {
            throw new IllegalStateException(
                "FIFO " + edge + " không đủ dung lượng");
        }
    }

    static void fireA() {
        int produce = A_PRODUCE[phaseA];
        requireSpace(ab, produce, CAP_AB, "A->B");

        for (int i = 0; i < produce; i++) {
            ab.addLast(nextId++);
        }
        phaseA = (phaseA + 1) % A_PRODUCE.length;
    }

    static void fireB() {
        int consume = B_CONSUME[phaseB];
        if (ab.size() < consume) {
            throw new IllegalStateException("B thiếu token đầu vào");
        }
        requireSpace(bc, 1, CAP_BC, "B->C");

        List<Integer> group = new ArrayList<>();
        for (int i = 0; i < consume; i++) {
            group.add(ab.removeFirst());
        }
        bc.addLast(List.copyOf(group)); // Đúng 1 output token.
        phaseB = (phaseB + 1) % B_CONSUME.length;
    }

    static void fireC() {
        if (bc.size() < 2) {
            throw new IllegalStateException("C cần 2 token");
        }
        List<List<Integer>> result =
            List.of(bc.removeFirst(), bc.removeFirst());
        System.out.println("C stored: " + result);
    }

    public static void main(String[] args) {
        // Một lần lặp = 2 firing A + 2 firing B + 1 firing C.
        for (int cycle = 0; cycle < 2; cycle++) {
            fireA(); // A0: +2 vào AB
            fireB(); // B0: -1 AB, +1 BC
            fireA(); // A1: +1 AB
            fireB(); // B1: -2 AB, +1 BC
            fireC(); // C0: -2 BC

            if (!ab.isEmpty() || !bc.isEmpty()
                    || phaseA != 0 || phaseB != 0) {
                throw new IllegalStateException(
                    "Không trở về trạng thái đầu chu kỳ");
            }
        }
    }
}
~~~

Chạy bằng Java 17+:

~~~text
javac CsdfDemo.java
java CsdfDemo
~~~

Kết quả:

~~~text
C stored: [[1], [2, 3]]
C stored: [[4], [5, 6]]
~~~

**Giải thích kết quả:** Ở mỗi chu kỳ, B₀ tiêu thụ 1 số nguyên và phát một token chứa danh sách có 1 số; B₁ tiêu thụ 2 số và phát một token chứa danh sách có 2 số. C đọc **2 token** từ FIFO B→C, nên in một danh sách gồm hai danh sách con. Dữ liệu bên trong mỗi token có kích thước khác nhau, trong khi tốc độ token của B→C vẫn cố định **1 token cho mỗi pha B**.

Mô phỏng trên cố ý dùng lịch cố định để tránh sự không xác định của scheduler khi giải thích bài toán. Để chuyển thành engine chạy concurrent, cần đồng bộ thao tác cập nhật FIFO và pha, tránh race khi nhiều firing của cùng actor cùng chạm vào state, và bảo đảm chính sách cấp quyền thực thi không làm sai thứ tự pha.

### Liên hệ với CompletableFuture

`CompletableFuture` biểu diễn một công việc bất đồng bộ và quan hệ phụ thuộc giữa các kết quả. Nó có thể giúp chạy actor hoặc các nhánh độc lập, nhưng **không tự hiểu** actor CSDF đang ở pha nào, phải đọc bao nhiêu token hoặc cách chứng minh lịch không deadlock.

Để sử dụng `CompletableFuture` cho CSDF, một lớp điều phối phải theo dõi **phase index, số token FIFO, lịch firing, trạng thái lỗi và giới hạn concurrency**. Nếu mỗi future tương ứng một batch rồi bỏ qua dữ liệu còn chờ trong FIFO, rất dễ làm lệch nhịp producer/consumer giữa các chu kỳ.

### Liên hệ với Reactive Streams

Với Reactive Streams, `Publisher` phát token, `Processor` có thể thực hiện biến đổi, và `Subscriber` tiêu thụ ở sink. Cơ chế `request(n)` giúp downstream công bố **nhu cầu nhận**, tạo điều kiện cho backpressure.

Tuy nhiên:

- **CSDF** quy định chính xác **số token theo từng pha firing** và cho phép phân tích lịch/bộ đệm từ mô hình tĩnh.
- **Reactive Streams** quy định một **giao thức bất đồng bộ** giữa các bên phát/nhận, bao gồm subscription, demand, tín hiệu dữ liệu và lỗi/hoàn tất.
- `request(2)` là yêu cầu nhận hai phần tử từ publisher theo protocol; nó **không có nghĩa** subscriber đang ở “pha 0” của một actor CSDF.

Có thể xây actor CSDF trên một thư viện Reactive Streams, nhưng phải cài đặt **logic chu kỳ** và cách xử lý đúng token rate. Những toán tử như `buffer(2)` hoặc `window` tự chúng chưa chứng minh toàn bộ graph có phương trình cân bằng CSDF.

## 8. Thiết kế throughput, backpressure và hệ phân tán

### Đường dữ liệu phải đồng bộ nhịp

Giả sử A chạy chu kỳ nhanh hơn B. Dù tổng token trên từng chu kỳ A và B tương thích về mặt **tỷ lệ cân bằng**, nếu A được kích hoạt liên tục mà B không được cấp CPU, FIFO A→B vẫn phình to hoặc chạm giới hạn dung lượng.

Do đó cần phân biệt:

1. **Consistency về tốc độ:** có vector số lần lặp cân bằng số token trên các cạnh không?
2. **Liveness:** có lịch firing khả thi với initial tokens và giới hạn đã chọn không?
3. **Boundedness:** có thể giữ số token tồn đọng hữu hạn khi thực thi lâu dài không?
4. **Throughput:** actor có xử lý đủ nhanh để đáp ứng nhu cầu thực tế không?
5. **Latency:** từ khi token đi vào A đến khi kết quả liên quan đi ra C mất bao lâu?

Một lịch tuần hoàn cân bằng giúp phân tích (1)–(3); (4)–(5) cần thêm thông tin về thời gian xử lý và tài nguyên.

### Backpressure trong triển khai FIFO hữu hạn

Khi B không thể nhận tiếp do thiếu chỗ ở FIFO đầu ra B→C, B có thể bị chặn; khi đó A cũng có thể bị chặn vì FIFO A→B đầy. Đây là phản hồi áp lực từ sink đi ngược upstream. Các cơ chế triển khai:

- FIFO có dung lượng xác định và quyền ghi có điều kiện.
- Semaphore/credit cho số token được phép tạo.
- Reactive Streams demand nếu tất cả thành phần hỗ trợ giao thức phù hợp.
- Queue lưu bền khi cần chịu các đợt tăng tải, kèm chính sách kiểm soát backlog.

Đừng giả định một hàng đợi “không giới hạn” luôn an toàn: nguồn tăng tốc hoặc sink suy giảm có thể gây cạn RAM, dù về mặt phương trình tốc độ CSDF mỗi chu kỳ vẫn cân bằng.

### Khi một actor được phân tán

Trong môi trường nhiều worker, cần quản lý:

- **Thứ tự pha theo từng actor logic:** pha 0 và pha 1 không được bị đổi chỗ bởi retry hay sự kiện hoàn thành sớm nếu ngữ nghĩa yêu cầu tuần tự.
- **Khóa/partition:** khi nhân bản actor, mỗi replica có thể cần state pha độc lập theo khóa, hoặc một bộ điều phối chung nếu token rate được xác định ở mức toàn actor.
- **Truyền dữ liệu:** token có thể bị trễ trên mạng; lịch hợp lệ về số token không tự đảm bảo thời điểm token đến.
- **Định danh và retry:** thêm sequence/batch/phase ID để phát hiện gửi lặp, khôi phục từ checkpoint và tránh áp dụng side effect hai lần.
- **Tính bền vững của sink:** xác nhận một firing xử lý xong không đương nhiên có nghĩa kết quả đã được commit ở hệ thống đích.

CSDF hữu ích nhất khi **mẫu tốc độ đã biết và giữ ổn định**. Nếu một actor tùy tiện thay đổi số token theo điều kiện dữ liệu hoặc đổi cấu hình vận hành trong khi graph đang chạy, phần chứng minh cân bằng/lịch tĩnh phải được đánh giá lại.

## 9. CSDF so với các mô hình dataflow khác

| Mô hình | Quy tắc lượng token mỗi firing | Điểm mạnh | Điều cần lưu ý |
|---|---|---|---|
| **SDF** (Synchronous Dataflow) | Hằng số trên mỗi cổng ở mọi firing | Phân tích tĩnh đơn giản, dễ lập lịch | Khó mô tả tốc độ thay đổi tuần hoàn ở mức firing |
| **CSDF** (Cyclo-Static Dataflow) | Dãy hằng số nguyên theo **chu kỳ pha** | Diễn tả nhịp tuần hoàn mà vẫn phân tích tĩnh được | Không mô tả tự nhiên các nhánh có token rate phụ thuộc dữ liệu |
| **Parameterized dataflow** | Phụ thuộc tham số cấu hình theo quy tắc được kiểm soát | Hỗ trợ thay đổi chế độ/tốc độ giữa các đợt | Điều kiện cập nhật tham số và khả năng phân tích cần mô hình riêng |
| **Dynamic dataflow** | Có thể phụ thuộc giá trị token hoặc trạng thái runtime | Linh hoạt với nhánh điều kiện, tải không đều | Khó chứng minh lịch tĩnh và bộ đệm cho mọi dữ liệu |
| **Reactive Streams** | Giao thức phát/nhận theo `request(n)`; toán tử quyết định tốc độ | Phối hợp luồng bất đồng bộ và backpressure | Không tự cung cấp các phương trình pha CSDF |

SDF có thể xem là **trường hợp đặc biệt của CSDF** với một pha trên mỗi actor. Ngược lại, một actor CSDF nhiều pha đôi khi có thể được biểu diễn bằng tổ hợp actor SDF hoặc bằng cách **gộp một chu kỳ** thành tác vụ lớn hơn để hỗ trợ phân tích; nhưng phép biến đổi phải bảo toàn phụ thuộc token, hành vi FIFO và trạng thái. Gộp pha quá thô có thể làm mất cơ hội pipeline ở giữa chu kỳ.

## 10. Những nhầm lẫn thường gặp

1. **Nhầm CSDF là stream “cứ chạy vòng lặp”.** Yếu tố định nghĩa là **dãy token rate cố định theo pha**, không chỉ việc source phát liên tục.
2. **Xem một chu kỳ actor là một firing.** Actor A có hai pha tức cần **2 firing** để hoàn thành một chu kỳ; các biến `m` và `q` phải được phân biệt.
3. **Tính trung bình rồi làm tròn token.** Trung bình 1,5 token/firing không cho phép một firing thực tế đọc 1,5 token.
4. **Cân bằng tổng token nên cho rằng lịch nào cũng hợp lệ.** B₁ có thể thiếu token dù tổng cả chu kỳ cân bằng.
5. **Chỉ kiểm tra số token cuối chu kỳ.** Lịch có thể âm FIFO ở bước trung gian hoặc vượt dung lượng trước khi quay về mức ban đầu.
6. **Bỏ qua initial tokens trên vòng lặp.** Chu trình có phương trình cân bằng vẫn có thể deadlock vì không actor nào firing được đầu tiên.
7. **Cho phép các firing của cùng actor tự ý đổi pha.** Hai tác vụ chạy song song nhưng chia sẻ state pha có thể tạo sai token rate, dù mỗi tác vụ riêng lẻ xử lý đúng dữ liệu.
8. **Đồng nhất CSDF với CompletableFuture/Reactive Streams.** Chúng có thể được dùng để hiện thực, nhưng hợp đồng và phạm vi phân tích khác nhau.
9. **Nhầm số token với số byte.** Một token có thể chứa batch lớn; phân tích dung lượng token cần bổ sung kích thước payload.
10. **Cho rằng lịch tĩnh giải quyết toàn bộ reliability.** Checkpoint, retry, idempotency và sink commit vẫn cần được thiết kế riêng.

## 11. Bài tập thực hành

### Bài 1 — Tính cân bằng trên một cạnh

Actor P có chu kỳ sản xuất `[1, 2, 3]` token; actor Q có chu kỳ tiêu thụ `[2, 2]` token. Hãy tìm nghiệm nguyên dương nhỏ nhất cho số chu kỳ `m_P, m_Q` sao cho hai phía cân bằng. Từ đó suy ra số firing `q_P, q_Q`.

**Gợi ý đáp án:**

~~~text
P sản xuất 1+2+3 = 6 token/chu kỳ.
Q tiêu thụ 2+2 = 4 token/chu kỳ.
6 m_P = 4 m_Q -> m_P = 2, m_Q = 3.
q_P = 2×3 = 6 firing; q_Q = 3×2 = 6 firing.
~~~

Lưu ý: hai actor có **6 firing** trong một lần lặp chung nhưng mỗi actor hoàn thành **số chu kỳ khác nhau**.

### Bài 2 — Kiểm tra lịch và FIFO

Dùng lại đồ thị A→B→C ở phần 3. Đánh giá hai lịch:

~~~text
Lịch 1: A₀, B₀, A₁, B₁, C₀
Lịch 2: A₀, A₁, B₀, B₁, C₀
~~~

Hãy trả lời:

- Mỗi lịch có thỏa **đủ token đầu vào** không, nếu FIFO không giới hạn?
- Nếu đặt dung lượng FIFO A→B là **2 token**, lịch nào chạy được?
- Đỉnh tồn đọng FIFO A→B trong mỗi lịch bằng bao nhiêu?

**Gợi ý:** lịch 1 có đỉnh 2. Lịch 2 cần chứa đồng thời 3 token sau A₁; nếu FIFO A→B có dung lượng 2 thì A₁ không thể firing ngay tại vị trí đó.

### Bài 3 — Cân bằng nhưng deadlock

Hai actor X và Y tạo thành vòng X→Y→X. Cả hai có một pha, mỗi firing tiêu thụ 1 token và sản xuất 1 token. Ban đầu hai FIFO đều rỗng. Hãy kiểm tra phương trình cân bằng và giải thích vì sao runtime không thể tiến thêm. Đề xuất trạng thái token ban đầu cho phép hai actor luân phiên.

**Gợi ý:** nghiệm cân bằng là một firing X và một firing Y. Thêm **một token ban đầu** lên cạnh X→Y thì Y có thể chạy trước, sau đó X.

### Bài 4 — Phân biệt CSDF với dataflow động

Actor R đọc lần lượt 1, 2, 1, 2, ... token theo một cấu hình cố định. Actor S đọc 1 token nếu bản ghi có `type="simple"`, đọc 3 token nếu có `type="complex"`. Hãy xác định actor nào phù hợp với CSDF hơn, và vì sao không thể gán một mẫu pha tĩnh đơn giản cho S nếu thứ tự loại bản ghi thay đổi tùy ý.

### Bài 5 — Thêm sink thực tế

Trong ví dụ Java, thay `System.out.println` bằng thao tác ghi batch vào database. Hãy nêu:

- Khi nào một firing của C được xem là thành công: lúc gọi API, lúc nhận response hay lúc commit bền vững?
- Nếu commit thành công nhưng response bị mất, retry theo khóa nào để tránh ghi trùng?
- Nếu sink chậm, cần giới hạn bao nhiêu token/bytes trong FIFO B→C trước khi source giảm tốc?

### Checklist thiết kế CSDF

Trước khi hoàn thiện một đồ thị CSDF, hãy xác nhận:

- Mỗi actor có chu kỳ pha và tốc độ token **ở từng cổng** được định nghĩa đầy đủ.
- Tốc độ token **không thay đổi tùy nội dung dữ liệu** trong các pha đã mô tả.
- Phương trình cân bằng có nghiệm nguyên dương cho số chu kỳ; số firing được suy ra đúng từ độ dài chu kỳ.
- Lịch thử nghiệm chỉ firing khi đủ input và đủ dung lượng output.
- Trạng thái pha và số token FIFO trở về trạng thái tương ứng sau một chu kỳ lịch chung.
- Với graph có vòng, initial tokens và khả năng liveness đã được xem xét.
- Bộ đệm được đo bằng cả **số token** lẫn kích thước dữ liệu thực.
- Runtime có chính sách backpressure, error handling, retry và giữ đúng thứ tự pha.
- Các giả định về tốc độ, tài nguyên và thời gian thực thi được tách khỏi tính đúng của phương trình cân bằng.

Khi nắm vững các điểm trên, bạn có thể dùng CSDF để thiết kế pipeline có nhịp sản xuất/tiêu thụ thay đổi tuần hoàn nhưng vẫn **dự đoán được sự cân bằng token, lịch thực thi và nhu cầu bộ đệm**. Đây là nền tảng hữu ích trước khi triển khai tối ưu scheduler, xử lý phân tán hay kết nối những actor đó với `CompletableFuture` và `Reactive Streams`.
