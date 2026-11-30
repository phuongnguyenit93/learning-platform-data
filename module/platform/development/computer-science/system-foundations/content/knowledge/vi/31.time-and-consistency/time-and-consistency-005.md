# Nhất quán tuyến tính và nhất quán tuần tự

## 1. Vì sao hệ thống cần mô hình nhất quán?

Trong hệ thống đồng thời và hệ phân tán, nhiều tiến trình có thể đọc hoặc ghi cùng một dữ liệu. Các thao tác diễn ra xen kẽ, message đi qua mạng có độ trễ khác nhau và bản sao dữ liệu có thể được cập nhật ở những thời điểm khác nhau. Vì vậy, câu hỏi “giá trị hiện tại là gì?” không phải lúc nào cũng có một câu trả lời đơn giản.

**Mô hình nhất quán (consistency model)** mô tả những kết quả mà một hệ thống cho phép khi nhiều thao tác đọc và ghi diễn ra đồng thời. Mô hình này là hợp đồng giữa hệ thống lưu trữ và ứng dụng: ứng dụng có thể dựa vào những quan hệ thứ tự nào, và hệ thống được phép trả về kết quả cũ trong những tình huống nào.

Hai mô hình quan trọng là:

- **Nhất quán tuần tự (sequential consistency)**: kết quả tương đương với một thứ tự tuần tự duy nhất của tất cả thao tác, trong đó thứ tự thao tác của từng tiến trình được giữ nguyên.
- **Nhất quán tuyến tính (linearizability)**: ngoài các yêu cầu trên, thứ tự tuần tự còn phải tôn trọng thứ tự thời gian thực giữa các thao tác không chồng lấn.

Linearizability đặt ra yêu cầu mạnh hơn sequential consistency. Khác biệt cốt lõi là linearizability quan tâm đến việc một thao tác đã hoàn tất trước khi thao tác khác bắt đầu hay chưa. Sequential consistency chỉ yêu cầu giữ thứ tự chương trình bên trong từng tiến trình; nó có thể sắp xếp lại các thao tác của những tiến trình khác nhau ngay cả khi chúng không chồng lấn theo thời gian thực.

Trong Computer Science System Foundations, chủ đề này kết nối đồng bộ hóa, bộ nhớ dùng chung, replication, giao tiếp mạng và hệ phân tán. Hiểu đúng hai mô hình giúp lựa chọn cách đọc/ghi, thiết kế API và đánh giá đánh đổi giữa tính đúng đắn, độ trễ và khả năng phục vụ khi có sự cố.

## 2. Từ thao tác đơn lẻ đến lịch sử thực thi

Để mô tả nhất quán, trước hết cần ghi lại lịch sử các thao tác trên một đối tượng dùng chung, chẳng hạn một thanh ghi có thể đọc và ghi.

Một thao tác thường có hai sự kiện:

- **Invocation**: tiến trình gọi thao tác.
- **Response**: thao tác trả kết quả hoặc hoàn tất.

Ví dụ, `read(x)` có invocation khi client gửi yêu cầu đọc và response khi client nhận giá trị. `write(x, 5)` có invocation khi bắt đầu ghi và response khi hệ thống xác nhận thao tác ghi hoàn tất.

Một **history** (lịch sử) là chuỗi các invocation và response của nhiều tiến trình, có thể xen kẽ nhau. Lịch sử thể hiện thao tác nào chồng lấn, thao tác nào hoàn tất trước khi thao tác khác bắt đầu, và mỗi thao tác trả kết quả gì.

### 2.1. Thứ tự thời gian thực

Ta nói thao tác A xảy ra trước thao tác B theo thời gian thực nếu response của A xuất hiện trước invocation của B. Có thể viết:

~~~text
response(A) < invocation(B)
~~~

Điều đó có nghĩa A đã hoàn tất trước khi B bắt đầu. Hai thao tác như vậy **không chồng lấn** (non-overlapping).

Nếu invocation của B xảy ra trước response của A, hai thao tác có thể chồng lấn. Khi đó, chỉ nhìn thời điểm bắt đầu hoặc kết thúc không đủ để kết luận thao tác nào phải đứng trước trong một thứ tự tuần tự hợp lệ.

~~~mermaid
sequenceDiagram
    participant P1 as Tiến trình P1
    participant P2 as Tiến trình P2
    P1->>P1: Invocation A
    P1->>P1: Response A
    P2->>P2: Invocation B
    P2->>P2: Response B
    Note over P1,P2: A hoàn tất trước khi B bắt đầu
~~~

Trong ví dụ này, mọi thứ tự tuần tự tôn trọng thời gian thực phải đặt A trước B.

### 2.2. Thứ tự chương trình

Mỗi tiến trình có thứ tự thao tác riêng. Nếu P1 gọi A rồi mới gọi B, một mô hình nhất quán phải giữ A trước B trong thứ tự quan sát của P1.

~~~text
P1: write(x, 1) -> read(x)
P2: read(x) -> write(y, 1)
~~~

Sequential consistency bảo toàn thứ tự thao tác bên trong mỗi tiến trình, nhưng không nhất thiết giữ thứ tự thời gian giữa hai tiến trình khác nhau.

### 2.3. Đặc tả tuần tự

Một đối tượng thường có **sequential specification** (đặc tả tuần tự) mô tả hành vi khi các thao tác được thực hiện lần lượt, không chồng lấn. Ví dụ với thanh ghi ban đầu bằng 0:

| Thao tác | Hành vi theo đặc tả |
|---|---|
| `write(x, v)` | Đặt giá trị của x thành v |
| `read(x)` | Trả về giá trị hiện tại của x |

Một lịch sử đồng thời hợp lệ phải có thể giải thích bằng một thứ tự tuần tự mà từng thao tác vẫn tuân thủ đặc tả này. Hai mô hình đang xét khác nhau ở các ràng buộc đặt lên thứ tự tuần tự đó.

## 3. Nhất quán tuần tự (sequential consistency)

Sequential consistency yêu cầu kết quả của một chương trình đồng thời tương đương với việc tất cả thao tác được thực hiện theo một thứ tự tuần tự duy nhất, đồng thời thứ tự thao tác của từng tiến trình được giữ nguyên.

Có hai điều kiện chính:

1. Có thể sắp xếp tất cả thao tác thành một thứ tự toàn phần (total order).
2. Thứ tự đó bảo toàn thứ tự chương trình của từng tiến trình và phù hợp với đặc tả tuần tự của đối tượng.

Sequential consistency **không yêu cầu** thứ tự toàn phần phải giữ thứ tự thời gian thực giữa các tiến trình khác nhau. Một thao tác đọc có thể được đặt trước một thao tác ghi trong thứ tự tuần tự, dù trên đồng hồ thực thao tác ghi đã hoàn tất trước khi thao tác đọc bắt đầu.

### 3.1. Ví dụ một thanh ghi

Ban đầu `x = 0`.

~~~text
P1: write(x, 1)   // hoàn tất
P2: read(x)       // bắt đầu sau đó, trả về 0
~~~

Kết quả đọc 0 có thể thỏa sequential consistency nếu thứ tự tuần tự được chọn là:

~~~text
read_P2(x) -> write_P1(x, 1)
~~~

Thứ tự chương trình của mỗi tiến trình vẫn được giữ vì mỗi tiến trình chỉ có một thao tác. Sequential consistency không đặt ràng buộc rằng thao tác ghi của P1 phải đứng trước thao tác đọc của P2 chỉ vì nó hoàn tất trước trên thời gian thực.

Đây là điểm nhiều người thấy bất ngờ: sequential consistency không đồng nghĩa với “mọi client luôn thấy dữ liệu mới nhất đã được ghi trước khi họ bắt đầu đọc”.

### 3.2. Ví dụ hai biến: kết quả không thể giải thích bằng một thứ tự tuần tự

Ban đầu `x = 0`, `y = 0`. Hai tiến trình chạy:

~~~text
P1: write(x, 1)
    write(y, 1)

P2: read(y) -> 1
    read(x) -> 0
~~~

Không có thứ tự tuần tự nào vừa giữ thứ tự chương trình của P1 và P2 vừa tạo ra hai kết quả đọc trên:

- P1 yêu cầu `write(x, 1)` đứng trước `write(y, 1)`.
- P2 đọc `y = 1`, nên `write(y, 1)` phải đứng trước lần đọc y.
- P2 đọc `x = 0`, nên lần đọc x phải đứng trước `write(x, 1)` nếu không có lần ghi khác.
- P2 yêu cầu lần đọc y đứng trước lần đọc x.

Ghép các ràng buộc:

~~~text
write(x, 1)
    < write(y, 1)
    < read(y) -> 1
    < read(x) -> 0
    < write(x, 1)
~~~

Ta có một chu trình thứ tự, nên không thể tạo ra thứ tự toàn phần hợp lệ. Lịch sử này vi phạm sequential consistency.

Ví dụ cho thấy sequential consistency vẫn ngăn những kết quả mâu thuẫn với thứ tự chương trình, dù nó cho phép một số lần đọc cũ giữa các tiến trình.

## 4. Nhất quán tuyến tính (linearizability)

Linearizability yêu cầu mỗi thao tác có thể được xem như có hiệu lực tại một thời điểm tức thời nằm giữa invocation và response của chính thao tác đó. Thời điểm trừu tượng này gọi là **linearization point**.

Các thao tác có thể chồng lấn trong thực tế, nhưng hệ thống phải giải thích kết quả như thể chúng xảy ra theo một thứ tự tuần tự duy nhất. Thứ tự đó phải:

- Tuân thủ đặc tả tuần tự của đối tượng.
- Bảo toàn thứ tự chương trình của từng tiến trình.
- Bảo toàn thứ tự thời gian thực: nếu A hoàn tất trước khi B bắt đầu thì A phải đứng trước B.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Đối tượng dùng chung
    C->>S: Invocation write(x, 7)
    Note over S: Linearization point
    S-->>C: Response OK
    Note over C,S: Hiệu lực được xem như xảy ra tại một điểm giữa invocation và response
~~~

Linearization point là khái niệm trừu tượng. Nó không nhất thiết là một lệnh máy cụ thể hoặc một timestamp được ghi lại; nó chỉ cần tồn tại trong khoảng thời gian thao tác đang diễn ra và giúp chứng minh tính đúng đắn.

### 4.1. Ví dụ đọc sau ghi

Ban đầu `x = 0`.

~~~text
P1: write(x, 1) -> hoàn tất
P2: read(x)     -> bắt đầu sau khi P1 hoàn tất
~~~

Vì lần ghi đã hoàn tất trước khi lần đọc bắt đầu, linearizability buộc lần ghi phải đứng trước lần đọc trong thứ tự tuyến tính. Do đó `read(x)` phải trả về 1, giả sử không có lần ghi nào khác xen vào.

Kết quả trả về 0 vi phạm linearizability, ngay cả khi nó có thể được giải thích theo sequential consistency.

### 4.2. Hai thao tác chồng lấn

Ban đầu `x = 0`:

~~~text
P1: invoke write(x, 1) ---------------- response
P2:       invoke write(x, 2) -- response
~~~

Hai lần ghi chồng lấn vì P2 bắt đầu trước khi P1 hoàn tất. Linearizability có thể chọn một trong hai thứ tự nếu mỗi thứ tự phù hợp với thời điểm invocation/response và đặc tả:

- P1 trước P2: giá trị cuối là 2.
- P2 trước P1: giá trị cuối là 1.

Một lần đọc bắt đầu sau khi cả hai lần ghi hoàn tất phải thấy giá trị của thao tác được xếp sau trong thứ tự tuyến tính. Hệ thống không được tùy tiện chọn kết quả không thể giải thích bằng một trong hai thứ tự hợp lệ.

### 4.3. Linearization point trong các cấu trúc dữ liệu

Một số ví dụ trực quan:

| Cấu trúc hoặc thao tác | Linearization point có thể nằm ở đâu |
|---|---|
| Thanh ghi nguyên tử | Thời điểm thao tác atomic load/store có hiệu lực |
| Compare-and-swap (CAS) | Thời điểm phép CAS thành công hoặc thất bại được quyết định nguyên tử |
| Bộ đếm nguyên tử | Thời điểm phép fetch-add cập nhật giá trị |
| Hàng đợi đồng thời | Điểm một phần tử được thêm vào hoặc lấy ra theo thuật toán |
| Khóa mutex | Điểm luồng nhận quyền sở hữu khóa hoặc nhả khóa theo hợp đồng |

Với cấu trúc dữ liệu lock-free, linearization point đôi khi là một phép CAS trên con trỏ hoặc trạng thái nội bộ. Việc tìm ra điểm này giúp chứng minh các thao tác đồng thời tương đương một lịch sử tuần tự.

## 5. So sánh trực tiếp hai mô hình

| Thuộc tính | Sequential consistency | Linearizability |
|---|---|---|
| Có một thứ tự toàn phần của thao tác | Có | Có |
| Giữ thứ tự chương trình trong từng tiến trình | Có | Có |
| Phù hợp đặc tả tuần tự của đối tượng | Có | Có |
| Giữ thứ tự thời gian thực giữa các thao tác không chồng lấn | Không bắt buộc | Bắt buộc |
| Có thể trả về giá trị cũ sau khi một ghi đã hoàn tất trước khi đọc bắt đầu | Có thể | Không, nếu không có ghi mới hơn trong thứ tự hợp lệ |
| Ràng buộc mạnh hơn | Yếu hơn | Mạnh hơn |

Mối quan hệ:

~~~text
Linearizability  =>  Sequential consistency
Sequential consistency  -X->  Linearizability
~~~

Mọi lịch sử tuyến tính đều thỏa sequential consistency vì nó đã giữ thứ tự chương trình và còn giữ thêm thứ tự thời gian thực. Chiều ngược lại không đúng: ví dụ đọc giá trị cũ ở mục 3.1 có thể tuần tự nhưng không tuyến tính.

### 5.1. Thứ tự toàn phần không có nghĩa mọi thao tác thực sự chạy lần lượt

Cả hai mô hình đều cho phép các thao tác chạy đồng thời và chồng lấn. “Tuần tự” ở đây nói về khả năng giải thích kết quả bằng một thứ tự trừu tượng, không có nghĩa hệ thống phải khóa toàn bộ hoạt động và thực thi từng thao tác một.

Một thuật toán đồng thời có thể xử lý nhiều thao tác cùng lúc nhưng vẫn linearizable nếu mỗi thao tác có một linearization point và có thể sắp xếp chúng thành thứ tự hợp lệ. Linearizability là thuộc tính về kết quả quan sát được, không phải yêu cầu triển khai phải chạy tuần tự.

### 5.2. Một bảng kết quả đọc

Giả sử một thanh ghi ban đầu bằng 0, chỉ có một lần ghi `write(x, 1)` và một lần đọc `read(x)`:

| Quan hệ thời gian | Kết quả đọc | Sequential consistency | Linearizability |
|---|---:|---|---|
| Ghi hoàn tất trước khi đọc bắt đầu | 1 | Hợp lệ | Hợp lệ |
| Ghi hoàn tất trước khi đọc bắt đầu | 0 | Có thể hợp lệ | Không hợp lệ |
| Ghi và đọc chồng lấn | 0 | Có thể hợp lệ | Có thể hợp lệ |
| Ghi và đọc chồng lấn | 1 | Có thể hợp lệ | Có thể hợp lệ |

Khi thao tác chồng lấn, linearizability có thể đặt linearization point của lần đọc trước hoặc sau lần ghi, miễn là điểm đó nằm trong khoảng invocation-response của từng thao tác và thứ tự cuối cùng hợp lệ.

## 6. Mô tả hình thức bằng history

Một cách kiểm tra chính xác là xem history có thể được sắp xếp thành một sequential history hợp lệ hay không.

Gọi:

- `H` là history quan sát được của hệ thống.
- `S` là một sequential history, trong đó các thao tác không chồng lấn.
- `po` là thứ tự chương trình của từng tiến trình.
- `rt` là quan hệ thời gian thực giữa các thao tác không chồng lấn.

Với sequential consistency, cần tìm một thứ tự S:

1. Chứa các thao tác hoàn tất trong H.
2. Bảo toàn thứ tự chương trình `po`.
3. Tuân thủ sequential specification của đối tượng.

Với linearizability, S phải thỏa các điều kiện đó và thêm:

4. Bảo toàn thứ tự thời gian thực `rt`.

Nói cách khác, linearizability tìm một thứ tự tuần tự nằm trong khoảng thời gian mà các thao tác thực tế có thể xảy ra, còn sequential consistency chỉ cần một thứ tự toàn phần giữ trật tự riêng của từng tiến trình.

### 6.1. Thao tác đang chờ khi lịch sử kết thúc

Một history có thể kết thúc trong khi một số thao tác đã được gọi nhưng chưa có response. Chẳng hạn client gửi yêu cầu ghi rồi mất kết nối trước khi nhận kết quả. Ta không biết thao tác đã có hiệu lực hay chưa.

Trong định nghĩa hình thức, việc kiểm tra có thể xem xét cách hoàn tất hoặc loại bỏ các thao tác đang chờ, miễn là history sau xử lý vẫn thỏa các ràng buộc của mô hình. Trong hệ thống thực tế, trạng thái không rõ kết quả này rất quan trọng: client không nên tự kết luận thao tác thất bại chỉ vì response bị mất.

### 6.2. Kiểm tra bằng ràng buộc thứ tự

Với lịch sử nhỏ, có thể tạo đồ thị ràng buộc:

- Cạnh từ A đến B nếu thứ tự chương trình yêu cầu A trước B.
- Với linearizability, thêm cạnh A đến B nếu response của A xảy ra trước invocation của B.
- Thêm ràng buộc từ đặc tả tuần tự, ví dụ trong history chỉ có một lần ghi từ giá trị ban đầu 0 sang 1, lần đọc trả 0 phải đứng trước lần ghi đó.

Nếu đồ thị có chu trình, không tồn tại thứ tự toàn phần thỏa mọi ràng buộc. Nếu không có chu trình, cần tìm thứ tự topo và kiểm tra lần lượt kết quả của từng thao tác theo đặc tả đối tượng.

Với history lớn và nhiều thao tác đồng thời, checker thường dùng tìm kiếm/backtracking hoặc thuật toán chuyên biệt; chỉ đếm số lần đọc cũ không đủ để chứng minh hay bác bỏ mọi mô hình.

## 7. Linearizability có tính compositional

Một thuộc tính hữu ích của linearizability là tính **compositional** (có thể ghép theo từng đối tượng). Nếu mỗi đối tượng trong hệ thống là linearizable, thì hợp các history của các đối tượng đó cũng có thể được xem xét theo từng đối tượng mà không cần tìm một thứ tự toàn cục mới cho tất cả thao tác độc lập.

Ví dụ, một dịch vụ có hai thanh ghi độc lập `account_name` và `last_login`. Nếu thao tác trên từng thanh ghi đều linearizable, mỗi đối tượng có thể được kiểm tra riêng.

Tuy nhiên, điều này không tự tạo ra transaction nguyên tử trên nhiều đối tượng. Giả sử thao tác chuyển tiền cần giảm số dư tài khoản A và tăng số dư tài khoản B. Nếu hai cập nhật riêng lẻ đều linearizable, một client khác vẫn có thể quan sát trạng thái trung gian sau khi A đã bị trừ nhưng B chưa được cộng.

Muốn chuyển tiền là một thao tác nguyên tử, hệ thống cần một giao dịch hoặc primitive bao trùm cả hai tài khoản, chẳng hạn transaction có isolation và commit phù hợp. Linearizability của từng object không thay thế atomic transaction nhiều object.

## 8. Triển khai linearizability trong hệ phân tán

Một cách triển khai phổ biến là dùng một leader điều phối thứ tự ghi. Client gửi thao tác đến leader; leader đưa thao tác vào log, sao chép đến các replica theo giao thức và chỉ xác nhận khi thao tác đạt điểm commit mà hệ thống cam kết.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F1 as Follower 1
    participant F2 as Follower 2
    C->>L: write(x, 9)
    L->>F1: Replicate log entry
    L->>F2: Replicate log entry
    F1-->>L: Acknowledge
    F2-->>L: Acknowledge
    Note over L,F2: Entry đạt điều kiện commit
    L-->>C: Success
~~~

Nếu hệ thống dùng consensus như Raft hoặc Paxos, các replica có thể thống nhất thứ tự log và điểm commit. Để bảo đảm linearizability cho thao tác ghi, client phải nhận success sau khi ghi đã commit theo quy tắc an toàn của giao thức.

### 8.1. Vì sao đọc từ leader vẫn cần quy tắc?

Một leader vừa được bầu có thể chưa biết hết các thao tác đã commit trong term trước hoặc chưa biết mình còn là leader hợp lệ. Nếu nó trả kết quả đọc từ trạng thái cục bộ quá sớm, kết quả có thể cũ so với một thao tác đã hoàn tất trước đó.

Các hệ thống consensus thường có cơ chế đọc tuyến tính như:

- **Read index / quorum read barrier**: leader xác nhận quyền điều phối hiện tại với quorum và chỉ đọc sau khi trạng thái đã bắt kịp commit index cần thiết.
- **Lease-based read**: leader phục vụ đọc trong thời hạn lease khi các giả định về đồng hồ, gia hạn và quyền lãnh đạo được bảo đảm.
- **Read qua log**: đưa thao tác đọc vào thứ tự log khi cần cách đơn giản hơn về mặt chứng minh, đổi lại có thêm chi phí.

Chỉ gửi request đến node đang được gắn nhãn leader không tự động bảo đảm linearizable read. Cần biết giao thức xử lý chuyển leader, commit index, read barrier và clock assumption như thế nào.

### 8.2. Sequential consistency và đọc từ replica gần

Sequential consistency có thể cho phép hệ thống phục vụ đọc từ replica khác leader nếu replica và giao thức phối hợp bảo đảm một thứ tự toàn phần nhất quán với thứ tự chương trình của từng client. Tuy nhiên, không phải cứ đọc local là có sequential consistency.

Ví dụ, một client ghi xong rồi đọc lại từ replica chưa nhận bản ghi có thể thấy giá trị cũ. Nếu thứ tự chương trình của cùng client yêu cầu write trước read, kết quả đó vi phạm sequential consistency. Hệ thống cần session ordering, đồng bộ replica hoặc cơ chế tương đương để giữ thứ tự này.

## 9. Sequential consistency trong hệ thống đa bộ xử lý

Sequential consistency không chỉ xuất hiện trong cơ sở dữ liệu phân tán. Nó còn là mô hình bộ nhớ trong kiến trúc máy tính.

Trong chương trình đa luồng, nhiều lõi CPU có thể đọc và ghi các vị trí bộ nhớ chung. Bộ xử lý và compiler tối ưu bằng cách sắp xếp lại hoặc giữ thao tác trong store buffer. Vì vậy, thứ tự thao tác mà một lõi quan sát không nhất thiết giống thứ tự mà lõi khác quan sát.

Mô hình bộ nhớ sequentially consistent yêu cầu kết quả có thể được giải thích bằng một thứ tự toàn phần duy nhất của các thao tác bộ nhớ, bảo toàn thứ tự chương trình của từng luồng.

### 9.1. Ví dụ store buffering

Ban đầu x và y đều bằng 0:

~~~text
Thread 1:                 Thread 2:
write(x, 1)               write(y, 1)
r1 = read(y)              r2 = read(x)
~~~

Nếu cả hai thread đều đọc được 0, ta có:

- Thread 1 ghi x trước khi đọc y.
- Thread 2 ghi y trước khi đọc x.
- Hai lần đọc đều thấy giá trị ban đầu, nên trong một thứ tự tuần tự, mỗi lần đọc phải đứng trước lần ghi tương ứng.

Các ràng buộc tạo thành chu trình:

~~~text
write(x, 1) < read(y, 0)
            < write(y, 1)
            < read(x, 0)
            < write(x, 1)
~~~

Do đó kết quả cả hai đọc 0 không phù hợp với sequential consistency. Một số kiến trúc hoặc mô hình bộ nhớ yếu có thể cho phép kết quả này nếu không có fence hoặc thao tác atomic với memory ordering đủ mạnh.

### 9.2. Memory fence và atomic operation

**Memory fence** (hàng rào bộ nhớ) hạn chế việc sắp xếp lại thao tác bộ nhớ qua một ranh giới theo quy tắc của kiến trúc hoặc ngôn ngữ. Atomic operation với thứ tự `sequentially consistent` có thể cung cấp một thứ tự tổng thể nhất quán cho các thao tác atomic thuộc phạm vi được quy định.

Không nên cho rằng mọi biến thường trong chương trình đa luồng tự động có sequential consistency. Ngôn ngữ lập trình có memory model riêng; cần dùng mutex, atomic và memory ordering đúng cách để tránh data race và hành vi không xác định.

### 9.3. Phân biệt mô hình bộ nhớ và mô hình dịch vụ phân tán

Ý tưởng thứ tự tuần tự tương tự nhau, nhưng phạm vi khác:

- Trong mô hình bộ nhớ, thao tác thường là load/store/atomic trên vị trí bộ nhớ.
- Trong hệ phân tán, thao tác có thể là đọc/ghi object qua mạng, RPC hoặc database.
- Trong cả hai, sequential consistency giữ thứ tự chương trình nhưng không nhất thiết giữ thứ tự thời gian thực giữa các tiến trình/luồng khác nhau.

## 10. Linearizability, serializability và strict serializability

Các khái niệm này đều dùng thứ tự tuần tự để mô tả tính đúng đắn, nhưng chúng áp dụng cho những đơn vị khác nhau.

| Khái niệm | Đơn vị được sắp xếp | Ràng buộc chính |
|---|---|---|
| Sequential consistency | Các thao tác của nhiều tiến trình | Một thứ tự toàn phần giữ thứ tự chương trình |
| Linearizability | Các thao tác trên đối tượng đồng thời | Một thứ tự tuần tự giữ thứ tự thời gian thực |
| Serializability | Các transaction cơ sở dữ liệu | Kết quả tương đương một lịch chạy tuần tự của transaction |
| Strict serializability | Các transaction cơ sở dữ liệu | Serializability cộng với thứ tự thời gian thực giữa transaction không chồng lấn |

**Serializability** không tự bảo đảm transaction hoàn tất trước phải đứng trước transaction bắt đầu sau. Strict serializability thêm ràng buộc thời gian thực đó.

Linearizability thường được trình bày cho các thao tác trên một đối tượng như thanh ghi, hàng đợi hoặc bộ đếm. Strict serializability thường được dùng cho transaction có thể đọc/ghi nhiều bản ghi. Hai khái niệm gần nhau về yêu cầu thời gian thực, nhưng cần xác định rõ đơn vị nguyên tử và phạm vi transaction trước khi so sánh.

Một database có transaction serializable có thể vẫn cho phép một client đọc từ replica cũ sau khi transaction trước đã được xác nhận. Nếu yêu cầu ứng dụng cần đọc phản ánh mọi thao tác đã hoàn tất trước khi đọc bắt đầu, cần mức bảo đảm thời gian thực phù hợp, chẳng hạn strict serializability hoặc API linearizable.

## 11. So sánh với eventual consistency và causal consistency

Sequential consistency và linearizability là hai mô hình tương đối mạnh. Các hệ thống phân tán cũng có thể cung cấp những mô hình yếu hơn để giảm phối hợp giữa replica.

### 11.1. Eventual consistency

**Eventual consistency** thường cam kết rằng nếu không còn cập nhật mới và quá trình đồng bộ tiếp tục, các replica cuối cùng sẽ hội tụ về cùng một giá trị. Mô hình này không nhất thiết quy định mọi lần đọc phải thấy cùng một thứ tự cập nhật trong lúc hệ thống đang hội tụ.

Ví dụ, một người dùng đổi ảnh đại diện. Trong một khoảng thời gian, một máy chủ trả ảnh mới còn máy chủ khác vẫn trả ảnh cũ. Sau khi replication hoàn tất, các máy chủ sẽ cùng có phiên bản mới.

Eventual consistency phù hợp với dữ liệu mà độ trễ hội tụ có thể chấp nhận, như số lượt xem, một số feed hoặc bản sao đọc. Nó không đủ nếu nghiệp vụ cần đọc ngay kết quả mới nhất của một thao tác đã xác nhận.

### 11.2. Causal consistency

**Causal consistency** bảo toàn thứ tự nhân quả giữa các thao tác có quan hệ phụ thuộc. Nếu thao tác B được thực hiện dựa trên kết quả của A, mọi tiến trình quan sát B cũng phải quan sát A trước B.

Các thao tác độc lập, không có quan hệ nhân quả, có thể được quan sát theo thứ tự khác nhau ở các replica. Causal consistency vì vậy giữ được một phần thứ tự quan trọng mà không nhất thiết tạo một thứ tự toàn phần toàn cục như sequential consistency.

Ví dụ, người dùng đăng một bài viết rồi một người khác bình luận vào bài đó. Hệ thống cần bảo đảm người đọc thấy bài viết trước bình luận phụ thuộc vào bài viết, dù các cập nhật độc lập khác có thể đến theo thứ tự khác.

### 11.3. Bảng định hướng

| Mô hình | Bảo đảm nổi bật | Điều không nhất thiết được bảo đảm |
|---|---|---|
| Linearizability | Thứ tự tuần tự và thứ tự thời gian thực | Không bắt buộc mọi thao tác đa object là một transaction |
| Sequential consistency | Một thứ tự toàn phần giữ thứ tự chương trình | Không bắt buộc giữ thứ tự thời gian thực giữa tiến trình |
| Causal consistency | Giữ thứ tự giữa các thao tác có quan hệ nhân quả | Không tạo thứ tự toàn phần cho mọi thao tác độc lập |
| Eventual consistency | Replica hội tụ nếu cập nhật dừng và đồng bộ tiếp tục | Không bảo đảm lần đọc hiện tại thấy giá trị mới nhất hoặc cùng thứ tự |

Tên gọi và mức cam kết cụ thể có thể khác nhau giữa các sản phẩm. Khi chọn database hoặc dịch vụ lưu trữ, cần đọc hợp đồng consistency của API thay vì dựa vào nhãn “strong” hoặc “eventual” một cách chung chung.

## 12. Chi phí và đánh đổi khi chọn linearizability

Linearizability đơn giản hóa suy luận của ứng dụng: khi một thao tác trả thành công, thao tác đọc bắt đầu sau đó phải quan sát trạng thái phù hợp với thao tác đã hoàn tất. Điều này hữu ích cho các dữ liệu cần một trạng thái hiện hành duy nhất.

Để bảo đảm thứ tự thời gian thực trên nhiều replica, hệ thống thường phải phối hợp giữa các node:

- Ghi có thể cần leader và quorum hoặc một giao thức consensus.
- Đọc có thể cần xác nhận leader còn hợp lệ, chờ commit index hoặc dùng read barrier.
- Khi mạng phân vùng, một số phía có thể phải từ chối hoặc chờ thay vì trả kết quả có nguy cơ cũ.
- Mỗi vòng phối hợp qua mạng có thể làm tăng latency, nhất là khi các replica ở xa nhau.

Sequential consistency bỏ yêu cầu thời gian thực giữa các tiến trình khác nhau, vì vậy hệ thống có thêm tự do trong cách sắp xếp và phục vụ thao tác. Tuy nhiên, nó vẫn yêu cầu một thứ tự toàn phần giữ thứ tự chương trình. Không nên mặc định sequential consistency luôn rẻ hoặc luôn có thể phục vụ đọc local; chi phí thực tế phụ thuộc giao thức, phạm vi đối tượng và cách hệ thống quản lý thứ tự.

### 12.1. CAP và network partition

Trong CAP theorem, chữ C thường được hiểu là **linearizability** (nhất quán kiểu atomic/linearizable), A là availability theo định nghĩa lý thuyết và P là khả năng tiếp tục hoạt động khi mạng bị phân vùng. Availability ở đây có nghĩa mỗi yêu cầu gửi đến một node không bị lỗi phải nhận được phản hồi trong thời gian hữu hạn, không phải chỉ là một chỉ số uptime chung.

Khi partition xảy ra, các node ở hai phía không thể trao đổi thông tin. Nếu cả hai phía đều trả lời thành công mọi yêu cầu đọc/ghi, chúng có thể tạo ra lịch sử không thể giải thích bằng một thứ tự tuyến tính duy nhất. Để giữ linearizability, hệ thống phải hạn chế một số thao tác, chẳng hạn chỉ cho phía có quorum tiếp tục hoặc trả lỗi/chờ ở phía còn lại.

Điều này không có nghĩa mọi hệ thống phải luôn chọn một nhãn CP hoặc AP cố định. Hành vi phụ thuộc loại thao tác, trạng thái quorum, cấu hình và định nghĩa availability trong từng tình huống. CAP cũng không nói rằng hệ thống chỉ có thể chọn hai thuộc tính trong mọi thời điểm bình thường; giới hạn nổi bật xuất hiện khi có network partition.

### 12.2. Khi nào linearizability đáng giá?

Linearizability thường phù hợp khi kết quả cũ có thể gây sai nghiệp vụ:

- Kiểm tra và trừ tồn kho khi số lượng còn lại thấp.
- Cấp số thứ tự hoặc ID cần duy nhất.
- Điều phối quyền sở hữu tài nguyên hoặc leader.
- Cập nhật số dư, trạng thái thanh toán hoặc hạn mức.
- Kiểm tra trạng thái trước khi thực hiện một thao tác không thể đảo ngược.

Với dữ liệu có thể chấp nhận độ trễ hội tụ, mô hình yếu hơn có thể giảm chi phí và tăng khả năng phục vụ trong điều kiện mạng không ổn định.

## 13. Các tình huống cần phân biệt

### 13.1. Đọc ngay sau khi ghi trong cùng tiến trình

~~~text
P1:
    write(x, 10) -> success
    read(x)      -> 10
~~~

Thứ tự chương trình yêu cầu write trước read. Cả sequential consistency và linearizability đều phải giữ thứ tự này. Nếu đọc trả giá trị cũ, lịch sử vi phạm cả hai mô hình.

### 13.2. Tiến trình khác đọc sau khi ghi đã hoàn tất

~~~text
P1: write(x, 10) -> success
P2:                    read(x) -> 0
~~~

Lần đọc bắt đầu sau khi lần ghi đã hoàn tất. Sequential consistency có thể xếp lần đọc trước lần ghi vì không có thứ tự chương trình chung giữa P1 và P2. Linearizability không thể làm vậy; nó phải xếp lần ghi trước lần đọc.

### 13.3. Hai thao tác chồng lấn

~~~text
P1: invoke write(x, 10) ---------------- response
P2:          invoke read(x) -> 0 -- response
~~~

Nếu thao tác đọc chồng lấn với thao tác ghi, linearizability có thể đặt lần đọc trước linearization point của lần ghi và trả về 0. Nếu lần đọc bắt đầu sau response của lần ghi, kết quả 0 không còn hợp lệ khi không có lần ghi mới hơn.

### 13.4. Client đổi replica giữa hai lần đọc

Client đọc từ replica A thấy giá trị mới, sau đó chuyển sang replica B chưa cập nhật và thấy giá trị cũ. Hành vi này có thể vi phạm thứ tự chương trình của client nếu hai lần đọc thuộc cùng một tiến trình/session và mô hình yêu cầu giữ thứ tự quan sát phù hợp.

Một hệ thống muốn cung cấp sequential consistency phải bảo đảm lịch sử toàn cục tương thích với thứ tự từng client. Chỉ giữ từng replica nhất quán cục bộ là chưa đủ.

### 13.5. Hai object được cập nhật riêng

Một thao tác cập nhật object A rồi object B có thể để client khác quan sát trạng thái trung gian nếu mỗi object được xử lý độc lập. Linearizability của từng object không tự biến hai thao tác thành một transaction. Nếu ứng dụng cần cả hai thay đổi xuất hiện cùng lúc, cần API giao dịch hoặc một object tổng hợp có thao tác nguyên tử.

## 14. Kiểm thử và kiểm chứng tính nhất quán

Không thể kết luận một hệ thống linearizable chỉ vì một số lần đọc thử luôn trả giá trị mới. Cần thu thập history và kiểm tra xem history đó có thể được giải thích bằng một thứ tự hợp lệ hay không.

### 14.1. Ghi lại history

Một test có thể ghi:

- Tên tiến trình hoặc client.
- Loại thao tác và tham số.
- Thời điểm invocation.
- Thời điểm response.
- Giá trị trả về hoặc lỗi.
- ID request để nối các sự kiện qua log và trace.

Nên dùng một đồng hồ đo thời gian đáng tin cậy trong môi trường kiểm thử để xác định quan hệ response-before-invocation. Nếu test phân tán ghi timestamp từ nhiều máy, clock skew có thể làm sai thứ tự thời gian quan sát; tốt hơn là ghi sự kiện ở harness điều phối hoặc đồng bộ nguồn thời gian và dành biên sai số phù hợp.

### 14.2. Linearizability checker

Checker nhận history, sequential specification và tìm cách đặt linearization point cho từng thao tác trong khoảng invocation-response:

1. Giữ các ràng buộc thời gian thực giữa thao tác không chồng lấn.
2. Thử các thứ tự cho thao tác chồng lấn.
3. Sau mỗi lựa chọn, mô phỏng trạng thái đối tượng theo sequential specification.
4. Loại thứ tự nào tạo kết quả không khớp response thực tế.
5. Nếu còn một thứ tự hoàn chỉnh hợp lệ, history có linearization; nếu không, history vi phạm linearizability.

Một checker sequential consistency bỏ ràng buộc real-time giữa các tiến trình, nhưng vẫn phải giữ thứ tự chương trình và đặc tả tuần tự.

### 14.3. Kiểm thử dưới sự cố

Với dịch vụ replicated, hãy thử:

- Tắt hoặc khởi động lại leader khi có ghi.
- Làm chậm, mất kết nối hoặc phân vùng một số replica.
- Để response bị mất sau khi server có thể đã commit.
- Chuyển leader trong khi client đang đọc và ghi.
- Gửi các thao tác đồng thời lên nhiều replica.
- Đọc lại sau khi thao tác đã trả thành công từ nhiều client khác nhau.

Các bài kiểm thử cần xác minh cả kết quả trả về và thứ tự lịch sử. Một hệ thống có thể phục vụ tốt khi không có lỗi nhưng vi phạm linearizability trong lúc chuyển leader hoặc khôi phục mạng.

### 14.4. Kiểm thử không thay thế chứng minh

Checker có thể tìm ra một history vi phạm, nhưng việc không tìm thấy lỗi trong một tập test hữu hạn không chứng minh mọi history đều hợp lệ. Với cấu trúc dữ liệu đồng thời, cần kết hợp kiểm thử, lập luận về linearization point, invariants và phân tích các đường thực thi.

## 15. Các lỗi hiểu và thiết kế thường gặp

| Nhầm lẫn hoặc cách làm sai | Vì sao sai | Cách hiểu hoặc sửa đúng |
|---|---|---|
| Cho rằng sequential consistency giữ thứ tự thời gian thực | SC chỉ giữ thứ tự chương trình của từng tiến trình | Thêm ràng buộc response-before-invocation khi cần linearizability |
| Cho rằng linearizability bắt buộc chạy tuần tự | Thao tác vẫn có thể chồng lấn và thực thi song song | Tìm linearization point trong mỗi khoảng invocation-response |
| Coi mọi lần đọc cũ là vi phạm linearizability | Nếu read chồng lấn write, nó có thể được tuyến tính hóa trước write | Kiểm tra quan hệ thời gian thực trước khi kết luận |
| Chỉ kiểm tra từng replica riêng lẻ | Replica cục bộ đúng chưa bảo đảm history toàn cục đúng | Kiểm tra history giữa nhiều client và replica |
| Nghĩ leader luôn trả được đọc tuyến tính | Leader có thể chưa xác nhận quyền lãnh đạo hoặc chưa bắt kịp commit | Dùng read barrier, lease an toàn hoặc đưa read qua log |
| Đồng nhất linearizability từng object với transaction nhiều object | Các thao tác riêng vẫn có thể để lộ trạng thái trung gian | Dùng transaction hoặc primitive nguyên tử bao trùm nhiều object |
| Dùng timestamp để sắp mọi thao tác mà bỏ qua clock skew | Đồng hồ các máy có thể lệch | Dùng quan hệ invocation/response, sequence hoặc metadata nhân quả phù hợp |
| Nghĩ serializability đồng nghĩa linearizability | Serializability không tự giữ thứ tự thời gian thực | Xác định có cần strict serializability hay không |
| Cho rằng đọc local luôn đạt sequential consistency | Client có thể chuyển replica và thấy thứ tự lùi | Giữ thứ tự session/program order xuyên replica |

## 16. Quy trình chọn mô hình nhất quán

Khi thiết kế một API hoặc dịch vụ lưu trữ, hãy trả lời các câu hỏi:

1. Đối tượng nào cần một trạng thái hiện hành duy nhất?
2. Client có cần thấy một lần ghi đã hoàn tất khi bắt đầu lần đọc sau đó không?
3. Có chấp nhận đọc cũ giữa các tiến trình khác nhau không?
4. Thứ tự chương trình của một client/session phải được giữ ở phạm vi nào?
5. Các thao tác có cập nhật nhiều object cần transaction nguyên tử không?
6. Hệ thống sẽ làm gì khi leader mất kết nối hoặc mạng bị partition?
7. Đọc cần qua quorum, read barrier, lease hay có thể phục vụ từ replica gần?
8. Độ trễ bổ sung nào được chấp nhận để đạt mức nhất quán đã chọn?
9. History sẽ được ghi và kiểm tra như thế nào trong test?
10. API mô tả rõ điều gì được bảo đảm sau khi trả thành công chưa?

Một lựa chọn hợp lý bắt đầu từ yêu cầu nghiệp vụ. Nếu ứng dụng cần “đã ghi xong thì mọi lần đọc bắt đầu sau phải thấy ghi đó”, linearizability là hợp đồng trực tiếp. Nếu ứng dụng chỉ cần một thứ tự chung giữ thứ tự từng client nhưng chấp nhận khác biệt về thời gian thực giữa client, sequential consistency có thể đủ. Nếu dữ liệu có thể hội tụ sau, causal hoặc eventual consistency có thể phù hợp hơn.

## 17. Tự kiểm tra

1. Sequential consistency yêu cầu giữ những quan hệ thứ tự nào?
2. Linearizability bổ sung điều kiện gì?
3. Vì sao linearizability mạnh hơn sequential consistency?
4. Linearization point phải nằm ở đâu trong vòng đời một thao tác?
5. Khi hai thao tác chồng lấn, hệ thống có thể chọn thứ tự của chúng như thế nào?
6. Vì sao một lần đọc cũ sau khi lần ghi đã hoàn tất trước đó vi phạm linearizability?
7. Vì sao cùng kết quả đọc cũ đó vẫn có thể thỏa sequential consistency?
8. Làm thế nào để chứng minh lịch sử hai biến không thỏa sequential consistency?
9. Linearizability có tự bảo đảm transaction nguyên tử trên nhiều object không?
10. Vì sao đọc từ leader vẫn có thể cần read barrier?
11. Sequential consistency trong mô hình bộ nhớ đa lõi nói về điều gì?
12. Serializability khác strict serializability ra sao?
13. Eventual consistency và causal consistency bảo đảm những gì?
14. Checker linearizability cần thông tin nào từ history?

**Gợi ý trả lời:** SC cần một thứ tự toàn phần giữ thứ tự chương trình của từng tiến trình và đặc tả tuần tự; linearizability thêm thứ tự thời gian thực của thao tác không chồng lấn; linearizability mạnh hơn vì mọi lịch sử linearizable đều SC nhưng chiều ngược lại không đúng; linearization point nằm giữa invocation và response; thao tác chồng lấn có thể được xếp theo một trong các thứ tự hợp lệ; read bắt đầu sau response của write phải đứng sau write trong linearization; SC có thể xếp read trước write vì không giữ real-time order giữa tiến trình; chu trình ràng buộc chứng minh không có thứ tự toàn phần; từng object linearizable không tạo transaction nhiều object; leader cần xác nhận quyền và trạng thái commit trước khi đọc; mô hình bộ nhớ giữ thứ tự toàn phần của load/store theo thứ tự từng luồng; strict serializability thêm real-time order vào serializability; eventual yêu cầu hội tụ còn causal giữ thứ tự nhân quả; checker cần invocation, response, kết quả, tiến trình và sequential specification.

## 18. Kết luận

Sequential consistency yêu cầu mọi thao tác có thể được sắp xếp thành một thứ tự toàn phần giữ thứ tự chương trình của từng tiến trình và tuân thủ đặc tả tuần tự. Linearizability thêm ràng buộc thời gian thực: nếu một thao tác hoàn tất trước khi thao tác khác bắt đầu, nó phải đứng trước trong thứ tự tuyến tính. Vì vậy, linearizability cho phép ứng dụng suy luận trực tiếp hơn về trạng thái hiện hành, nhưng thường cần phối hợp leader, quorum hoặc read barrier và có thể tăng độ trễ hay hạn chế phục vụ khi mạng phân vùng. Sequential consistency vẫn giữ một thứ tự toàn cục nhưng cho phép đảo thứ tự giữa các tiến trình khác nhau khi thao tác không bị ràng buộc bởi thứ tự chương trình. Khi thiết kế hệ thống, cần xác định rõ đơn vị nguyên tử, phạm vi thứ tự, hành vi đọc sau ghi và hợp đồng khi sự cố xảy ra.
