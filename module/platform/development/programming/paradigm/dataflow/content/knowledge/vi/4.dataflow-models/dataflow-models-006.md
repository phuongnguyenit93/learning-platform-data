# Mô hình có tốc độ phụ thuộc dữ liệu và nhánh điều kiện

Trong lập trình **dataflow**, đồ thị biểu diễn các nút xử lý và các cạnh truyền dữ liệu giữa chúng. Mỗi lần một nút được kích hoạt (*firing*), nút có thể **tiêu thụ** token từ các đầu vào và **phát** token đến đầu ra. Ở mô hình đơn giản, số token trên mỗi cổng được cố định: một lần xử lý nhận một bản ghi, tạo một bản ghi. Trong nhiều ứng dụng thực tế, số token lại phụ thuộc vào **giá trị dữ liệu** hoặc **nhánh điều kiện**: một bản ghi không hợp lệ bị loại, sự kiện nghi vấn đi qua quy trình kiểm tra bổ sung, hoặc một đơn hàng sinh ra nhiều dòng chi tiết.

Bài này thuộc chương **Các mô hình dataflow** của `DATAFLOW_PROGRAMMING`. Chúng ta sẽ tìm hiểu **data-dependent rates** (tốc độ tiêu thụ/phát token phụ thuộc dữ liệu), cách biểu diễn điều kiện bằng các nút **switch/select**, sự khác nhau với synchronous dataflow (SDF), và hệ quả đối với lập lịch, thiết kế pipeline, backpressure, thực thi phân tán. Ví dụ Java minh họa cách chọn nhánh bất đồng bộ với `CompletableFuture` và liên hệ đến Reactive Streams.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tốc độ token **cố định**, **thay đổi theo pha xác định trước** và **phụ thuộc giá trị dữ liệu**.
2. Đọc một đồ thị có nhánh điều kiện và mô tả đúng số token được tiêu thụ/phát trên mỗi cạnh.
3. Giải thích quy tắc kích hoạt của **switch**, **select**, **filter** và **flatMap**; đặc biệt là vì sao nhánh không được chọn không phải phát token.
4. Nhận diện các rủi ro về đồng bộ tín hiệu điều khiển, dữ liệu đến lệch thứ tự, tắc nghẽn, mất dữ liệu và deadlock.
5. Chọn phương án triển khai bằng `CompletableFuture`, Java Stream hoặc Reactive Streams phù hợp với loại công việc và giới hạn tài nguyên.

## 1. Tốc độ token là gì?

Trong mô hình actor-based dataflow, gọi **tốc độ tiêu thụ** (*consumption rate*) của một cổng là số token nút lấy từ cổng đó trong một firing; **tốc độ phát** (*production rate*) là số token nút đặt lên cổng đầu ra trong một firing.

Một nút `double` đơn giản có thể có:

\[
c_{in}=1,\qquad p_{out}=1
\]

Khi có token `3` ở đầu vào, một firing tiêu thụ `3` và phát `6`. Hai token tiếp theo `5`, `8` sẽ được xử lý bởi các firing tiếp theo, với cùng quy tắc tiêu thụ/phát.

Ở một nút `filter(x > 0)`, mỗi firing vẫn có thể tiêu thụ một token, nhưng số token đầu ra thay đổi:

\[
c_{in}=1,\qquad
p_{out}(x)=\begin{cases}1,&x>0\\0,&x\le 0\end{cases}
\]

Với đầu vào `[-2, 4, 0, 7]`, các lần firing có tốc độ phát tương ứng `[0, 1, 0, 1]`; đầu ra là `[4, 7]`. **Cùng một actor, cùng một cạnh**, nhưng số token được phát ở từng lần xử lý khác nhau.

### So sánh các họ mô hình

| Mô hình | Tốc độ tiêu thụ/phát | Ví dụ | Khả năng phân tích lịch |
| --- | --- | --- | --- |
| **Synchronous Dataflow (SDF)** | Cố định theo actor và cổng qua các firing | Mỗi firing lấy 2 mẫu, tạo 1 mẫu đã tổng hợp | Có thể phân tích cân bằng token và lập lịch tĩnh khi đồ thị hợp lệ. |
| **Cyclo-static Dataflow (CSDF)** | Thay đổi theo **chu kỳ pha đã biết trước** | Pha 1 lấy 2 mẫu, pha 2 lấy 1 mẫu, rồi lặp lại | Vẫn có cấu trúc chu kỳ dự đoán được. |
| **Boolean/conditional dataflow** | Chọn nhánh hoặc tốc độ theo **token điều khiển Boolean** | `riskHigh ? review : approve` | Phụ thuộc dữ liệu; có thể phân tích theo các quy tắc đặc thù của mô hình. |
| **Dynamic Dataflow (DDF)** | Quy tắc hoặc tốc độ có thể phụ thuộc dữ liệu/trạng thái trong lúc chạy | `flatMap(order -> order.lines)` tạo số dòng tùy đơn | Thường cần lập lịch và điều tiết tại runtime; khó xác định tổng quát mức sử dụng buffer. |

**CSDF không đồng nghĩa với điều kiện phụ thuộc dữ liệu.** Trong CSDF, pha tiếp theo đã được quy định bởi chu kỳ của actor; ở nhánh điều kiện, một token có giá trị `true` hoặc `false` mới quyết định đường đi. Boolean dataflow thường được xem là một dạng dataflow có điều khiển động với các toán tử điều kiện; định nghĩa và khả năng phân tích chi tiết phụ thuộc từng biến thể lý thuyết/runtime.

Không nên xem tên gọi **dataflow động** là cam kết rằng mọi hệ thống luôn đổi hình dạng đồ thị. Có thể giữ nguyên đồ thị nút/cạnh, trong khi **lượng token và nhánh hoạt động** thay đổi theo từng sự kiện.

## 2. Ví dụ xuyên suốt: kiểm tra giao dịch có rủi ro

Giả sử hệ thống nhận một luồng giao dịch. Sau khi kiểm tra định dạng, bộ phân loại tính điểm `risk`:

- Nếu `risk < 70`, giao dịch đi qua nhánh **xử lý thông thường**.
- Nếu `risk >= 70`, giao dịch đi qua nhánh **kiểm tra bổ sung**.
- Mỗi giao dịch hợp lệ cuối cùng tạo đúng **một** quyết định được gắn với `transactionId` của chính nó.

```mermaid
flowchart LR
    S["Nguồn giao dịch"] --> C["Phân loại: giao dịch + cờ b"]
    C -->|"giao dịch"| W{"Switch theo b"}
    C -.->|"b điều khiển Switch"| W
    W -->|"b=0"| N["Xử lý thông thường"]
    W -->|"b=1"| H["Kiểm tra bổ sung"]
    N --> J["Select theo b"]
    H --> J
    C -.->|"b điều khiển Select"| J
    J --> O["Quyết định cuối cùng"]
```

Ký hiệu `b = 1` nghĩa là `risk >= 70`, còn `b = 0` là nhánh thông thường. **Tín hiệu điều khiển cần được gửi đến cả switch và select** theo một cơ chế broadcast/chia sẻ phù hợp; không được tự giả định hai nút cùng đọc một token theo kiểu tiêu thụ độc quyền rồi vẫn đều nhận được token đó. Trong thiết kế phân tán, nên kèm `transactionId` hoặc một định danh tương quan để nối đúng điều khiển với dữ liệu.

Các hình thoi và đường nét đứt ở đây diễn giải **quy tắc logic**. Chúng không tự quyết định việc vận chuyển qua mạng, cấp phát queue, thứ tự kết quả hay độ song song; runtime phải hiện thực các điều đó.

## 3. Switch: phát token vào nhánh được chọn

Giả sử `Switch` có hai đầu vào: một **token dữ liệu** `x` và một **token điều khiển** `b`. Một lần firing lấy một `x`, một `b`, rồi phát chính `x` sang **một trong hai cạnh đầu ra**:

\[
\begin{aligned}
c_{data} &= 1,\qquad c_{control}=1,\\
p_{normal}(b) &= 1-b,\\
p_{review}(b) &= b,\qquad b\in\{0,1\}.
\end{aligned}
\]

| Token điều khiển `b` | Token đi đến `normal` | Token đi đến `review` | Tổng token được phát |
| --- | ---: | ---: | ---: |
| `0` | 1 | 0 | 1 |
| `1` | 0 | 1 | 1 |

Điều quan trọng là **tốc độ phát trên từng cạnh phụ thuộc dữ liệu** dù tổng token đầu ra trong ví dụ luôn là một. Không có lý do để nhánh **không được chọn** chờ một token: nhánh ấy không nhận token trong firing này.

Giả mã cho một firing đơn giản:

```text
switch.fire(dataToken x, controlToken b):
    if b == 0:
        emit(normal, x)
    else:
        emit(review, x)
```

Đây là quy tắc **route**. Đừng nhầm với **broadcast**, nơi cả hai nhánh cùng nhận dữ liệu; hoặc **work sharing**, nơi nhiều worker thực hiện cùng một loại việc và chỉ một worker nhận mỗi phần tử. Với nhánh điều kiện, sự khác nhau giữa hai nhánh mang ý nghĩa nghiệp vụ.

### Switch khác filter như thế nào?

- **Switch** có nhiều đầu ra: phần tử đi theo đường được chọn, có thể được xử lý ở một bước khác rồi ghép về.
- **Filter** chỉ chuyển tiếp các phần tử thỏa điều kiện: khi điều kiện sai, một token bị tiêu thụ và **không có token đầu ra** trên cạnh ấy.
- **FlatMap** có thể phát từ `0` đến nhiều token tùy nội dung một đầu vào: ví dụ giao dịch chứa ba dòng chi tiết tạo ba token dòng; giao dịch không có dòng tạo không token nào.

Sự khác biệt này quyết định liệu consumer có thể mong chờ **một đầu ra cho mỗi đầu vào** hay phải chấp nhận **ít hơn/nhiều hơn**.

## 4. Select: chỉ đợi token ở nhánh được chọn

Sau hai nhánh, ta muốn khôi phục một luồng kết quả. `Select` trong mẫu Boolean dataflow nhận một token điều khiển `b` và **một token dữ liệu từ cổng được chọn**. Nó **không** phải đợi đồng thời cả `normal` và `review`.

\[
\begin{aligned}
c_{control} &= 1,\\
c_{normal}(b) &= 1-b,\\
c_{review}(b) &= b,\\
p_{out} &= 1.
\end{aligned}
\]

| Điều khiển `b` | Token cần từ `normal` | Token cần từ `review` | Điều kiện firing |
| --- | ---: | ---: | --- |
| `0` | 1 | 0 | Có điều khiển `0` và token của nhánh `normal` tương ứng. |
| `1` | 0 | 1 | Có điều khiển `1` và token của nhánh `review` tương ứng. |

```text
select.fire(control b, normalQueue, reviewQueue):
    if b == 0:
        wait until matching normal token is available
        emit(out, consume(normal))
    else:
        wait until matching review token is available
        emit(out, consume(review))
```

Nói `matching` là có chủ đích: nếu nhiều giao dịch chạy xen kẽ, **chỉ đủ số lượng token trên một cạnh chưa chắc đã đủ ghép đúng giao dịch**. Trong hệ theo FIFO, điều khiển phải đồng bộ với thứ tự dữ liệu của từng nhánh; trong hệ có xử lý song song hoặc kết quả đến đảo thứ tự, cần key/tag hoặc cấu trúc giữ kết quả để đối chiếu.

**Sai lầm phổ biến:** thay `Select` bằng một `join` luôn đợi cả hai nhánh. Khi `b=0`, nhánh `review` không hề nhận token, nên `join` sẽ chờ vô hạn nếu không có tín hiệu đặc biệt hay chính sách hoàn tất. Tương tự, nhánh bị lọc bỏ không thể bất ngờ tạo token chỉ để thỏa một phép `zip` không phù hợp.

### Khi nào không thể dùng Select 1-vào/1-ra như trên?

Hợp đồng `Select` ở ví dụ giả định **mỗi nhánh được chọn cuối cùng phát đúng một token kết quả cho mỗi giao dịch**. Nếu nhánh `review` có thể loại giao dịch mà không phát gì, hoặc `flatMap` thành nhiều kết quả, điều kiện này không còn đúng. Có thể giải quyết bằng cách:

1. Phát **một token kết quả có trạng thái** (`Approved`, `Rejected`, `Failed`) cho mỗi giao dịch, kể cả khi nghiệp vụ từ chối, để giữ hợp đồng 1-vào/1-ra; hoặc
2. Dùng toán tử merge/flatMap và chính sách hoàn tất thích hợp để chấp nhận số lượng đầu ra biến thiên; hoặc
3. Quy định một thông điệp kết thúc/đánh dấu riêng để consumer biết nhánh không sinh kết quả.

Lựa chọn phụ thuộc yêu cầu ứng dụng. Không thể áp đặt `Select` chờ một token khi nhánh được chọn có quyền phát `0` token mà không có quy ước báo hoàn tất.

## 5. Mô phỏng từng token đi qua đồ thị

Xét bốn giao dịch đến theo thứ tự:

| Thứ tự | `transactionId` | `risk` | `b` | Nhánh được chọn |
| ---: | --- | ---: | ---: | --- |
| 1 | `TX-11` | 15 | `0` | `normal` |
| 2 | `TX-12` | 92 | `1` | `review` |
| 3 | `TX-13` | 9 | `0` | `normal` |
| 4 | `TX-14` | 75 | `1` | `review` |

Sau bốn firing của `Switch`, nếu hai nhánh giữ thứ tự nội bộ, ta có:

```text
control for Select = [0(TX-11), 1(TX-12), 0(TX-13), 1(TX-14)]
normal result      = [N(TX-11), N(TX-13)]
review result      = [R(TX-12), R(TX-14)]
```

Nếu `Select` tiêu thụ lần lượt các cờ điều khiển và đợi **đúng kết quả** theo nhánh tương ứng, các firing có thể tạo:

```text
Select #1: control=0, consume N(TX-11) -> emit Decision(TX-11)
Select #2: control=1, consume R(TX-12) -> emit Decision(TX-12)
Select #3: control=0, consume N(TX-13) -> emit Decision(TX-13)
Select #4: control=1, consume R(TX-14) -> emit Decision(TX-14)
```

Trong mô hình đồng bộ theo thứ tự, `Select` có thể đảm bảo thứ tự phát theo các cờ; nhưng **giữ thứ tự có chi phí**. Nếu `TX-12` chờ kiểm tra bổ sung quá lâu, kết quả `TX-13` có sẵn ở nhánh `normal` vẫn có thể phải nằm chờ `TX-12` tại bộ ghép. Hiện tượng này gọi là **head-of-line blocking**.

Ngược lại, nếu chấp nhận trả kết quả ngay khi nhánh nào xong trước, output có thể là `TX-11`, `TX-13`, `TX-14`, `TX-12`. Khi đó consumer phải dùng `transactionId` để nhận diện và không được nhầm sự thay đổi thứ tự là thay đổi giá trị. Cần chọn rõ **giữ thứ tự đầu vào** hay **ưu tiên độ trễ** trước khi triển khai.

## 6. Điều kiện firing và tác động đến scheduler

Trong SDF, khi actor cố định tiêu thụ `c_i` token trên mỗi cổng và phát `p_j` token trên mỗi đầu ra, scheduler có thể dùng các tốc độ này để tính lịch lặp và mức sử dụng buffer trong một số điều kiện. Với mô hình phụ thuộc dữ liệu, scheduler không biết trước token nào sẽ đi qua cạnh nào cho đến khi có thông tin điều khiển.

```mermaid
flowchart TD
    A["Actor nhận dữ liệu và điều khiển"] --> B{"Đủ token đầu vào bắt buộc?"}
    B -->|"Không"| W["Chờ token hoặc tín hiệu hoàn tất"]
    B -->|"Có"| C["Đọc điều kiện / chọn nhánh"]
    C --> D{"Đầu ra cần phát có sức chứa?"}
    D -->|"Không"| Q["Chờ / truyền backpressure"]
    D -->|"Có"| F["Thực hiện firing"]
    F --> E["Tiêu thụ và phát số token theo nhánh"]
```

Sơ đồ chỉ minh họa một scheduler có kiểm tra sức chứa; mỗi runtime có thể dùng cơ chế đặt chỗ output, blocking send, push hoặc pull khác nhau. Một **firing enabled** theo dữ liệu không đảm bảo nút chạy ngay nếu scheduler chưa cấp tài nguyên. Với nhánh điều kiện, những cổng **không được chọn** không nằm trong tập đầu vào bắt buộc của firing đó.

### Điều kiện có thể biết muộn

Ví dụ, để quyết định `b`, một nút có thể phải tính mô hình chấm điểm rủi ro hoặc gọi dịch vụ ngoài. Trong thời gian đó, dữ liệu đã đến nhưng đường đi **chưa xác định**. Nếu producer tiếp tục phát nhanh, các token có thể tồn đọng trước nút phân loại. Không thể dùng tốc độ phát trên từng cạnh của một sự kiện tương lai khi chưa biết điều kiện.

### Khả năng phân tích tĩnh và giới hạn

Một đồ thị SDF có tốc độ cố định có thể cho phép lập lịch tĩnh, tính toán điều kiện cân bằng token và xác định bộ đệm cần thiết **khi đồ thị thỏa các giả định liên quan**. Trong dataflow động, tổng số firing, nhánh và số token có thể phụ thuộc những giá trị chưa biết ở thời điểm biên dịch, nên lịch thường cần điều chỉnh ở runtime.

Điều đó không có nghĩa mọi mô hình điều kiện đều không thể phân tích: nếu điều kiện bị giới hạn, nhánh có số token biết trước hoặc có quy tắc kích hoạt hình thức rõ ràng, vẫn có thể chứng minh các thuộc tính ở mức phù hợp. Ngược lại, không thể tự động suy ra hệ thống có bộ đệm hữu hạn chỉ vì **mỗi lần firing** của từng nút đều có số output tối đa hữu hạn.

## 7. Dữ liệu đến lệch, lỗi và tính nhất quán nhánh

### Đồng bộ token điều khiển với dữ liệu

Xét hai dòng điều khiển và dữ liệu:

```text
data       : [TX-11, TX-12, TX-13]
control b  : [0,     1,     0    ]
```

Nếu các kênh FIFO duy trì tương quan vị trí, `Switch` có thể ghép từng cặp theo vị trí. Nhưng nếu có retry, xử lý song song hoặc gửi qua nhiều partition, điều khiển và dữ liệu **có thể đến khác thứ tự**. Cách thiết kế bền vững hơn trong hệ phân tán là gửi **cùng một envelope**:

```json
{
  "transactionId": "TX-12",
  "risk": 92,
  "route": "REVIEW",
  "payload": { "amount": 420000 }
}
```

Hoặc khi bắt buộc tách control và payload, cả hai cần cùng khóa tương quan, quy tắc lưu chờ, giới hạn thời gian và xử lý dữ liệu bị thiếu. Nếu ghép sai điều khiển của `TX-12` với payload của `TX-11`, một giao dịch có thể đi sai quy trình mà không gây lỗi kiểu dữ liệu.

### Khi một nhánh thất bại

Nếu `review(TX-12)` phát lỗi thay vì quyết định, `Select` cần một chính sách rõ: phát token kết quả `Failed`, chuyển lỗi tới downstream, retry có giới hạn, hoặc đưa vào kênh xử lý lỗi riêng. Chỉ chờ mãi một token thành công không thể khiến giao dịch hoàn tất. Đồng thời phải xác định token đang chờ ở buffer có được dọn khi hủy, hết hạn hoặc xử lý lại hay không.

**Một lần firing logic không bảo đảm tác dụng phụ xảy ra đúng một lần.** Khi một nhánh gọi API thanh toán hay ghi cơ sở dữ liệu, lỗi mạng và retry có thể khiến thao tác được thử lại. Cần khóa idempotency, giao dịch hoặc bảo đảm giao nhận phù hợp với yêu cầu nghiệp vụ, nhất là khi đưa graph lên nhiều máy.

### Deadlock, starvation và chờ hợp lệ

- **Chờ hợp lệ:** nhánh được chọn đang tính toán hoặc chờ kết quả nguồn có thể đến sau.
- **Deadlock:** có vòng phụ thuộc mà không actor nào có thể tiến triển, ví dụ một `join` sai đợi token của nhánh chưa từng được chọn; các chu trình khác cũng có thể cần token khởi tạo.
- **Starvation:** nhánh có công việc nhưng luôn thiếu cơ hội chạy vì lịch thực thi, ưu tiên hoặc tài nguyên bị các nhánh khác chiếm.

Không thể kết luận deadlock chỉ vì chưa có firing trong một khoảng ngắn. Cần kiểm tra tập token đang có, điều kiện chọn nhánh, nguồn có còn hoạt động, dung lượng buffer và khả năng tiến triển của actor upstream.

## 8. Backpressure và giới hạn bộ đệm ở từng nhánh

Giả sử hệ thống nhận đều **1.000 giao dịch/giây**, trong đó khoảng **20%** có rủi ro cao. Sau `Switch`, lưu lượng dự kiến nếu tỷ lệ giữ nguyên là:

\[
\lambda_{normal}\approx 800\ \text{token/s},\qquad
\lambda_{review}\approx 200\ \text{token/s}.
\]

Nếu nhánh `review` chỉ xử lý bền vững **150 token/giây**, số token chờ ở nhánh đó có thể tăng xấp xỉ:

\[
\Delta q=(200-150)\times 120=6000\ \text{token sau 120 giây}.
\]

Đó là phép tính **minh họa trong điều kiện tải và năng lực ổn định, không có giới hạn hoặc điều tiết**. Tỷ lệ nhánh có thể đổi đột ngột khi có tấn công hoặc dịp cao điểm; lấy trung bình 20% không đủ để bảo đảm chịu được một đợt 90% giao dịch chuyển vào `review`.

| Vấn đề | Hệ quả | Cách xử lý cần xem xét |
| --- | --- | --- |
| Nhánh hiếm nhưng xử lý chậm | Hàng đợi nhánh đó tăng nhanh khi tỷ lệ rủi ro tăng | Giới hạn queue, tăng năng lực, giảm tốc nguồn hoặc quản lý độ ưu tiên. |
| `Select` giữ thứ tự toàn cục | Nhánh chậm giữ các kết quả của nhánh nhanh phía sau | Cho phép output ngoài thứ tự theo key hoặc đặt timeout/chính sách kết quả thiếu. |
| `flatMap` tạo nhiều token | Một input có thể sinh hàng nghìn output và làm đầy downstream | Giới hạn fan-out, đặt batch, điều tiết concurrent inner stream. |
| Nhánh không được chọn không sinh token | Phép ghép đợi sai đầu vào có thể treo | Dùng `select` theo control hoặc hợp đồng merge có nhận biết nhánh. |
| Consumer chỉ nhận ít token | Sự kiện có thể vẫn được tính/buffer upstream | Kiểm tra demand xuyên suốt, prefetch, nguồn nóng, chính sách tràn. |

**Backpressure là thuộc tính thực thi/giao thức, không tự sinh ra từ hình mũi tên của đồ thị.** Trong Reactive Streams, `Subscription.request(n)` giới hạn số `onNext` được giao theo demand còn lại, nhưng không đảm bảo mọi phần tử upstream đều chỉ bắt đầu tính khi consumer yêu cầu; một nguồn có sẵn, buffer hoặc thao tác prefetch có thể tạo dữ liệu sớm.

## 9. Ví dụ Java: chỉ khởi chạy nhánh được chọn với `CompletableFuture`

Trong Java, `thenCompose` hữu ích khi **kết quả của stage trước quyết định stage bất đồng bộ nào sẽ chạy tiếp**. Mã sau dùng Java 17+, chấm điểm rủi ro có sẵn trong `Transaction`, chỉ tạo tác vụ bất đồng bộ cho **một** nhánh trên mỗi giao dịch, rồi trả kết quả về đúng thứ tự danh sách đầu vào khi in.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ConditionalDataflowDemo {
    record Transaction(String id, int risk, long amount) {}
    record Decision(String id, String route, long amount) {}

    static Decision processNormal(Transaction tx) {
        return new Decision(tx.id(), "NORMAL", tx.amount());
    }

    static Decision processReview(Transaction tx) {
        // Ví dụ tối giản: nghiệp vụ thực tế có thể kiểm tra nhiều bước.
        return new Decision(tx.id(), "REVIEW", tx.amount());
    }

    static CompletableFuture<Decision> process(
            Transaction tx, ExecutorService executor) {
        CompletableFuture<Transaction> source =
                CompletableFuture.completedFuture(tx);

        // Chỉ nhánh được chọn mới được nộp vào executor.
        return source.thenCompose(item -> {
            if (item.risk() >= 70) {
                return CompletableFuture.supplyAsync(
                        () -> processReview(item), executor);
            }
            return CompletableFuture.supplyAsync(
                    () -> processNormal(item), executor);
        });
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            List<Transaction> items = List.of(
                    new Transaction("TX-11", 15, 100_000L),
                    new Transaction("TX-12", 92, 420_000L),
                    new Transaction("TX-13", 9, 50_000L),
                    new Transaction("TX-14", 75, 70_000L));

            List<CompletableFuture<Decision>> futures = items.stream()
                    .map(item -> process(item, executor))
                    .toList();

            CompletableFuture.allOf(futures.toArray(new CompletableFuture<?>[0]))
                    .join(); // Chờ tất cả nhánh đã chọn hoàn thành.

            for (CompletableFuture<Decision> future : futures) {
                System.out.println(future.join());
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Kết quả (thứ tự in theo danh sách `futures`, dù thứ tự hoàn tất trên executor có thể khác):

```text
Decision[id=TX-11, route=NORMAL, amount=100000]
Decision[id=TX-12, route=REVIEW, amount=420000]
Decision[id=TX-13, route=NORMAL, amount=50000]
Decision[id=TX-14, route=REVIEW, amount=70000]
```

Các điểm cần đọc đúng:

- `thenCompose` chọn **một dependency bất đồng bộ** theo `risk`. Nó không tạo cả hai future rồi đợi kết quả của một future trong khi future còn lại vẫn chạy.
- `supplyAsync` nộp nhánh được chọn vào executor; việc xử lý có thể chạy trên thread khác, nhưng không có bảo đảm thứ tự hoàn tất.
- `allOf(...).join()` đợi tất cả future hoàn tất; nếu có future lỗi, `join()` có thể ném `CompletionException`. Mẫu này chưa triển khai timeout hoặc chính sách lỗi theo từng giao dịch.
- `CompletableFuture` đại diện một kết quả bất đồng bộ; đoạn mã tạo **một future cho mỗi phần tử của danh sách hữu hạn**. Nó **không** tự cài đặt hàng đợi backpressure hay một luồng nhiều phần tử vô hạn.
- Đoạn mã cho thấy **đường nhánh được chọn**, chưa phải một runtime Boolean dataflow có `Switch`/`Select` token riêng biệt. Không nên đồng nhất hai API với cùng một ngữ nghĩa hình thức.

### Liên hệ đến Java Stream và Reactive Streams

Trong Java Stream, `filter` loại phần tử và `flatMap` biến một phần tử thành **không, một hoặc nhiều phần tử**, phù hợp để diễn giải số output phụ thuộc dữ liệu. `Stream` với các bước trung gian thường lazy: đến terminal operation mới bắt đầu duyệt nguồn. Ví dụ:

```java
import java.util.List;

public class VariableRateDemo {
    record Order(String id, List<String> lines) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A", List.of("apple", "pear")),
                new Order("B", List.of()),
                new Order("C", List.of("orange")));

        List<String> result = orders.stream()
                .flatMap(order -> order.lines().stream()
                        .map(line -> order.id() + ":" + line))
                .toList();

        System.out.println(result); // [A:apple, A:pear, C:orange]
    }
}
```

`Order A` phát `2` dòng, `Order B` phát `0`, `Order C` phát `1`: đây là **tốc độ phát phụ thuộc dữ liệu**, dù pipeline Java Stream không tự trở thành runtime DDF hình thức chỉ nhờ dùng `flatMap`.

Với `java.util.concurrent.Flow` hoặc thư viện Reactive Streams, các toán tử tương tự có thể nhận nhiều token qua thời gian và truyền nhu cầu (*demand*) giữa các stage. Nút `flatMap` có thể sinh nhiều phần tử cho một đầu vào, khiến nhu cầu đầu ra và nhu cầu upstream **không tương ứng một-một**. Cần kiểm soát số inner publisher đang hoạt động, prefetch, buffer, lỗi và hủy tùy thư viện cụ thể.

## 10. Thiết kế và kiểm thử pipeline có nhánh điều kiện

Khi thiết kế một đồ thị điều kiện, hãy mô tả **hợp đồng trên mỗi cổng** trước khi chọn công cụ:

| Câu hỏi thiết kế | Vì sao quan trọng? | Ví dụ câu trả lời |
| --- | --- | --- |
| Điều kiện được tính từ đâu? | Tránh đánh giá điều kiện quá muộn hoặc dựa vào dữ liệu không ổn định | `risk >= 70` từ cùng phiên bản dữ liệu giao dịch. |
| Mỗi firing tiêu thụ/phát bao nhiêu token? | Xác định khi nào nút đủ điều kiện và nơi nào có thể không phát token | Switch lấy `1` data + `1` control, phát `1` vào một nhánh. |
| Nhánh được chọn có bắt buộc trả một kết quả? | Tránh `Select` chờ mãi nếu nhánh có quyền phát `0` | `Review` luôn trả `Approved/Rejected/Failed`. |
| Control đi đến các nơi nào? | Không để switch và select mất đồng bộ | Broadcast control kèm `transactionId`. |
| Có cần giữ thứ tự kết quả? | Quyết định buffer, chi phí chờ và độ trễ | Giữ theo số thứ tự hoặc trả theo key ngoài thứ tự. |
| Nếu một nhánh chậm hơn nhiều thì sao? | Tránh queue và bộ nhớ tăng vô hạn | Giới hạn queue, concurrency, timeout, demand. |
| Nếu retry làm chạy lại nhánh thì sao? | Tránh ghi/trừ tiền trùng | Dùng khóa idempotency, chính sách xử lý lỗi. |

### Các ca kiểm thử tiêu biểu

1. **Chỉ nhánh `normal`:** mọi cờ `b=0`, kiểm tra nhánh `review` không bị yêu cầu token và không bị gọi sai.
2. **Chỉ nhánh `review`:** mọi cờ `b=1`, `Select` không đợi dữ liệu ở `normal`.
3. **Xen kẽ `0,1,0,1`:** xác minh output đúng `transactionId`, số lượng output theo hợp đồng và thứ tự nếu có yêu cầu.
4. **Nhánh `review` rất chậm:** đo kích thước buffer, thời gian chờ và cách truyền backpressure.
5. **Nhánh lỗi hoặc không phát kết quả:** xác minh timeout/failure signaling, tránh token điều khiển tồn đọng mãi.
6. **Dữ liệu đảo thứ tự, trùng hoặc đến muộn:** đảm bảo tương quan key, xử lý retry và loại trùng theo hợp đồng.
7. **Giá trị fan-out cực lớn:** kiểm tra memory, giới hạn số tác vụ, sự công bằng giữa các nhánh và chính sách hủy.

## 11. Tự kiểm tra

**Câu 1.** Một actor `filter` xử lý năm token `[2, -1, 0, 5, -3]`, giữ phần tử dương. Tốc độ tiêu thụ và phát tương ứng ra sao?

**Đáp án:** Mỗi firing tiêu thụ `1`; tốc độ phát theo từng token là `[1,0,0,1,0]`; tổng đầu ra có hai token `[2,5]`.

**Câu 2.** `Switch` với cờ `b=0` đưa dữ liệu vào nhánh `normal`. `Select` nhận cùng cờ. Nó có cần chờ token từ `review` không?

**Đáp án:** **Không.** Theo hợp đồng select có điều kiện, nó chỉ cần token ở nhánh `normal` và token control phù hợp. Đợi cả hai nhánh sẽ gây lỗi chờ trên nhánh không được chọn.

**Câu 3.** Một actor phát lần lượt `1,2,1,2` token trên bốn firing theo chu kỳ cố định, bất kể giá trị input. Đây có nhất thiết là data-dependent dataflow không?

**Đáp án:** **Không.** Đây là ví dụ của **tốc độ theo pha/chu kỳ định sẵn** (gần với CSDF), khác với nhánh/tốc độ thay đổi theo dữ liệu runtime.

**Câu 4.** `review` tạo quyết định cho `TX-14` trước `TX-12`; consumer đòi giữ thứ tự `TX-11`, `TX-12`, `TX-13`, `TX-14`. Hệ thống có thể giao ngay `TX-14` không?

**Đáp án:** Nếu **bắt buộc giữ thứ tự toàn cục**, chưa thể giao `TX-14` trước `TX-12`; cần buffer hoặc thiết kế lại hợp đồng. Nếu **cho phép ngoài thứ tự**, có thể giao ngay cùng `transactionId` để consumer tự tương quan.

**Câu 5.** 1.000 sự kiện/giây, 20% vào `review`, năng lực `review` 150 sự kiện/giây, không giới hạn queue hay điều tiết. Backlog dự kiến tăng bao nhiêu sau hai phút khi tải giữ nguyên?

**Đáp án:** Lưu lượng `review` là `200/s`, vượt năng lực `150/s` đúng `50/s`; sau `120` giây backlog tăng khoảng **6.000 token**. Nếu tỷ lệ rủi ro thay đổi, cần tính lại theo tải thực tế.

## Ghi nhớ

- **Tốc độ phụ thuộc dữ liệu:** số token mà một actor tiêu thụ/phát ở mỗi cổng có thể phụ thuộc giá trị hoặc nhánh điều kiện; không nhất thiết cố định như trong SDF.
- **Switch** đưa dữ liệu vào **một nhánh được chọn**; **Select** nhận dữ liệu từ **nhánh được chọn**, không chờ cả hai đầu vào.
- **Control và payload phải tương quan đúng** theo thứ tự hoặc khóa; trong hệ phân tán và khi xử lý song song, chỉ dựa vào thứ tự đến thường không đủ.
- **Lập lịch và phân tích buffer khó hơn khi tốc độ biến thiên**. Dù mỗi firing có giới hạn output, một nhánh chậm vẫn có thể gây backlog dài hạn.
- **`CompletableFuture`, Java Stream và Reactive Streams** có thể thể hiện lựa chọn nhánh hoặc lượng output biến thiên, nhưng mỗi API có ngữ nghĩa thực thi, lưu đệm và bảo đảm riêng.

Khi đọc một đồ thị có điều kiện, đừng chỉ hỏi **nút nào nối với nút nào**. Hãy xác định **token điều khiển là gì, mỗi nhánh phát bao nhiêu token, khi nào nút downstream được firing và điều gì xảy ra khi một nhánh chậm hoặc không có kết quả**. Đó là nền tảng để thiết kế pipeline dataflow vừa đúng về dữ liệu, vừa vận hành được dưới tải thực tế.
