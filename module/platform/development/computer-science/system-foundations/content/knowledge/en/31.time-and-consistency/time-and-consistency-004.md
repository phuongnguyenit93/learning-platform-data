# Thứ tự toàn phần, thứ tự nhân quả và các sự kiện đồng thời

Trong hệ phân tán, nhiều máy có thể xử lý sự kiện cùng lúc mà không chia sẻ một đồng hồ hoàn hảo. Một máy nhận được thông điệp muộn hơn chưa chắc sự kiện gửi thông điệp xảy ra muộn hơn theo thời gian thực; hai sự kiện ở hai máy cũng có thể không có quan hệ trước–sau nào có thể suy ra từ thông tin hệ thống. Vì vậy, khi mô tả lịch sử của một hệ thống phân tán, cần phân biệt **thứ tự nhân quả**, **các sự kiện đồng thời** và **thứ tự toàn phần**.

Bài học thuộc chương **Thời gian và nhất quán** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Chủ đề kết nối đồng hồ logic, trao đổi thông điệp, sao chép dữ liệu và cách các node phối hợp để quan sát cùng một lịch sử. Đây là nền tảng để hiểu causal consistency, total-order broadcast, thứ tự ghi trong cơ sở dữ liệu phân tán và sự khác nhau giữa một thứ tự hợp lệ với một thứ tự phản ánh thời gian thực.

Sau bài này, bạn có thể:

- Định nghĩa quan hệ *happens-before* và xác định khi nào hai sự kiện đồng thời.
- Phân biệt thứ tự từng tiến trình, thứ tự nhân quả, thứ tự toàn phần và thứ tự thời gian thực.
- Tính và diễn giải Lamport logical clock.
- Dùng vector clock để phát hiện quan hệ nhân quả hoặc tính đồng thời.
- Giải thích causal consistency và vì sao các ghi đồng thời có thể được quan sát theo nhiều thứ tự.
- Mô tả cách hệ thống tạo thứ tự toàn phần bằng sequencer, consensus hoặc total-order broadcast.
- Phân biệt total order, sequential consistency và linearizability.
- Phân tích ví dụ sao chép dữ liệu, nhật ký sự kiện và xử lý xung đột.

## 1. Vì sao thứ tự sự kiện khó trong hệ phân tán?

Trong một chương trình chạy trên một máy, CPU và hệ điều hành cung cấp thứ tự thực thi có thể quan sát được trong phạm vi luồng hoặc tiến trình, dù tối ưu hóa và chạy song song làm thứ tự nội bộ phức tạp hơn. Trong hệ phân tán, mỗi node có đồng hồ riêng, độ trễ mạng thay đổi và thông điệp có thể đến trễ, lặp hoặc mất trước khi được truyền lại.

Hãy xét hai node A và B:

- A cập nhật giá trị một đơn hàng rồi gửi thông báo cho B.
- B nhận thông báo và tạo bản ghi giao hàng.
- Một node C đồng thời cập nhật hồ sơ khách hàng mà không trao đổi thông điệp với A hoặc B.

Ta có cơ sở để nói cập nhật đơn hàng ở A xảy ra trước hành động ở B vì thông điệp nối hai sự kiện. Nhưng nếu C không có bất kỳ đường thông tin nào liên hệ với hai sự kiện đó, ta không thể kết luận C xảy ra trước hay sau chỉ từ thứ tự cục bộ trên C.

### 1.1. Đồng hồ vật lý không tạo ra thứ tự tuyệt đối

Mỗi máy có đồng hồ vật lý riêng. Đồng hồ có thể lệch do sai số bộ dao động, drift, đồng bộ NTP/PTP, điều chỉnh thời gian hoặc khác biệt giữa thời điểm ghi nhận. Nếu máy A ghi timestamp 10:00:00.100 và máy B ghi 10:00:00.090, không thể tự động kết luận sự kiện ở B xảy ra trước sự kiện ở A; độ lệch đồng hồ có thể lớn hơn chênh lệch 10 ms.

Đồng bộ thời gian giúp giảm sai số và hỗ trợ vận hành, nhưng không biến các đồng hồ độc lập thành một đồng hồ toàn cục hoàn hảo. Để biểu diễn quan hệ nhân quả, hệ phân tán thường dùng **đồng hồ logic** và thông tin trao đổi thông điệp thay vì chỉ dựa vào timestamp vật lý.

### 1.2. Sự kiện là gì?

Trong bài này, *event* là một hành động có thể xác định trong mô hình hệ thống, chẳng hạn:

- Một tiến trình ghi dữ liệu vào bộ nhớ cục bộ.
- Một node gửi thông điệp.
- Một node nhận thông điệp.
- Một replica áp dụng một cập nhật.
- Một dịch vụ xác nhận giao dịch.

Kết luận về thứ tự phụ thuộc vào cách ta xác định sự kiện và mô hình giao tiếp. Một sự kiện có thể được xem là nguyên tử trong mô hình trừu tượng, dù triển khai thực tế gồm nhiều thao tác.

## 2. Quan hệ happens-before

Lamport định nghĩa quan hệ **happens-before**, thường ký hiệu là `a → b`, để mô tả khi nào sự kiện `a` có quan hệ nhân quả đứng trước sự kiện `b`.

Quan hệ này được xây dựng từ ba quy tắc:

1. **Cùng một tiến trình:** nếu hai sự kiện xảy ra trong cùng tiến trình và `a` đứng trước `b` theo thứ tự cục bộ, thì `a → b`.
2. **Gửi–nhận thông điệp:** nếu `a` là sự kiện gửi một thông điệp và `b` là sự kiện nhận chính thông điệp đó, thì `a → b`.
3. **Bắc cầu:** nếu `a → b` và `b → c`, thì `a → c`.

Nếu không có quan hệ `a → b` và cũng không có quan hệ `b → a`, hai sự kiện được gọi là **đồng thời** (*concurrent*), ký hiệu `a || b`.

### 2.1. Ví dụ trong một tiến trình

```text
Process A:
  a1: đọc cấu hình
  a2: tính giá trị mới
  a3: ghi giá trị vào bộ nhớ

Thứ tự cục bộ:
  a1 -> a2 -> a3
```

Vì các sự kiện nằm trong cùng tiến trình và theo thứ tự chương trình, ta có `a1 → a2`, `a2 → a3` và theo tính bắc cầu `a1 → a3`.

### 2.2. Ví dụ qua thông điệp

```text
Process A                         Process B
  a1: cập nhật đơn hàng
  a2: gửi thông báo -------------> b1: nhận thông báo
                                  b2: tạo việc giao hàng

Quan hệ:
  a1 -> a2 -> b1 -> b2
```

Sự kiện gửi thông điệp xảy ra trước sự kiện nhận thông điệp tương ứng. Vì vậy, mọi sự kiện nhân quả đứng trước thao tác gửi cũng đứng trước thao tác nhận và các sự kiện sau nhận.

### 2.3. Không có quan hệ nhân quả nghĩa là đồng thời trong mô hình

```text
Process A                         Process B
  a1: cập nhật bộ đếm              b1: cập nhật hồ sơ
  a2: ghi log cục bộ               b2: ghi log cục bộ

Không có thông điệp hoặc chuỗi phụ thuộc nối hai tiến trình:
  a1 || b1
```

“Đồng thời” ở đây không nhất thiết có nghĩa hai thao tác diễn ra đúng cùng một nanosecond. Nó có nghĩa mô hình không có đủ quan hệ nhân quả để xác định thao tác nào đứng trước thao tác kia. Hai sự kiện có thể xảy ra trên hai máy ở thời điểm vật lý khác nhau mà vẫn đồng thời theo quan hệ happens-before.

## 3. Thứ tự từng phần và thứ tự toàn phần

Quan hệ `→` được định nghĩa ở trên là một **thứ tự từng phần nghiêm ngặt** (*strict partial order*): nó có tính bắc cầu và bất phản xạ (không có sự kiện nào xảy ra trước chính nó). Nếu bổ sung trường hợp bằng nhau, ta có quan hệ không nghiêm ngặt `a ≤ b` khi `a = b` hoặc `a → b`; quan hệ này có tính phản xạ, phản đối xứng và bắc cầu.

Điểm quan trọng: không phải mọi cặp sự kiện đều so sánh được. Với hai sự kiện đồng thời, cả `a → b` lẫn `b → a` đều không đúng.

Một **thứ tự toàn phần** (*total order*) sắp xếp mọi cặp sự kiện khác nhau: với hai sự kiện bất kỳ `a` và `b`, phải có đúng một quan hệ `a < b` hoặc `b < a`. Thứ tự toàn phần vì thế bổ sung một lựa chọn trước–sau cho cả những cặp vốn đồng thời theo nhân quả.

### 3.1. Minh họa thứ tự từng phần

```text
          a1
          |
          v
          a2 ---------> b1
                         |
                         v
                         b2

          c1 ---------> c2

Nhánh c1-c2 không có quan hệ nhân quả với chuỗi a1-a2-b1-b2.
```

Ta biết thứ tự bên trong mỗi chuỗi và các cạnh được nối. Nhưng không có căn cứ để kết luận c1 xảy ra trước hay sau b1. Quan hệ này là partial order vì một số cặp không so sánh được.

### 3.2. Tạo một thứ tự toàn phần

Ta có thể chọn một thứ tự phù hợp với các quan hệ đã biết:

```text
a1 < a2 < b1 < b2 < c1 < c2
```

Hoặc, nếu không vi phạm các cạnh nhân quả:

```text
c1 < a1 < a2 < b1 < c2 < b2
```

Hai thứ tự trên có thể đều hợp lệ nếu `c1` và `c2` độc lập với chuỗi A/B. Việc chọn một thứ tự giữa các sự kiện đồng thời là một quy ước bổ sung; nó không chứng minh sự kiện được xếp trước đã xảy ra sớm hơn theo thời gian vật lý.

### 3.3. Thứ tự toàn phần phải tôn trọng nhân quả khi yêu cầu có tính nhân quả

Trong nhiều hệ thống, thứ tự toàn phần mong muốn phải **mở rộng** thứ tự nhân quả: nếu `a → b` thì thứ tự toàn phần cũng phải đặt `a` trước `b`. Khi đó, các sự kiện đồng thời được phân xử bằng một quy tắc bổ sung, ví dụ timestamp logic kèm node ID hoặc thứ tự do sequencer quyết định.

Không phải mọi thứ tự toàn phần bất kỳ đều tự động bảo toàn nhân quả. Một bộ sắp xếp chỉ dựa trên timestamp vật lý có thể đặt sai thứ tự nếu đồng hồ lệch. Cơ chế tạo total order cần bảo đảm các ràng buộc mà ứng dụng yêu cầu.

## 4. Lamport logical clock

**Lamport clock** là đồng hồ logic dạng số nguyên dùng để gán timestamp sao cho quan hệ nhân quả được phản ánh trong thứ tự timestamp. Nó không đo thời gian thực và không cho biết chính xác khoảng cách thời gian giữa hai sự kiện.

Mỗi tiến trình giữ một bộ đếm logic `L`. Quy tắc cập nhật:

1. Khởi tạo bộ đếm của tiến trình bằng 0.
2. Trước mỗi sự kiện nội bộ hoặc gửi thông điệp, tăng bộ đếm lên 1; timestamp của sự kiện là giá trị mới.
3. Khi gửi thông điệp, đính kèm giá trị Lamport clock hiện tại.
4. Khi nhận thông điệp mang timestamp `t`, cập nhật `L = max(L, t) + 1` rồi gán giá trị đó cho sự kiện nhận.

Với các quy tắc này, nếu `a → b` thì `L(a) < L(b)`.

### 4.1. Ví dụ tính Lamport clock

Giả sử A và B bắt đầu với clock bằng 0:

```text
Process A                         Process B
  a1: local event, L=1
  a2: send m, L=2 -------------> b1: receive m, L=max(0,2)+1=3
                                  b2: local event, L=4
```

Ta có `L(a2)=2` và `L(b1)=3`, phù hợp với quan hệ gửi–nhận `a2 → b1`. Đồng hồ logic ở B nhảy lên 3 vì thông điệp mang bằng chứng rằng một sự kiện có timestamp 2 đã xảy ra trước sự kiện nhận.

### 4.2. Lamport clock không phát hiện chính xác mọi quan hệ nhân quả

Chiều đúng của tính chất Lamport là:

```text
a -> b  implies  L(a) < L(b)
```

Chiều ngược lại không luôn đúng:

```text
L(a) < L(b)  does not imply  a -> b
```

Hai sự kiện không liên quan có thể nhận timestamp 1 và 4 chỉ vì một tiến trình có nhiều sự kiện cục bộ hơn. Timestamp nhỏ hơn không chứng minh có đường thông điệp hoặc phụ thuộc nhân quả.

### 4.3. Dùng Lamport timestamp để tạo total order

Để mọi node có thể sắp xếp nhất quán các sự kiện, có thể dùng khóa sắp xếp:

```text
(Lamport timestamp, process ID)
```

So sánh theo thứ tự từ điển: trước hết so timestamp; nếu bằng nhau thì so process ID theo một quy tắc cố định. Nếu `a → b`, Lamport timestamp của a nhỏ hơn b, nên cặp khóa cũng đặt a trước b. Với hai sự kiện đồng thời có timestamp bằng nhau, process ID phá hòa.

Ví dụ:

| Sự kiện | Lamport time | Node ID | Khóa |
| --- | ---: | --- | --- |
| a1 | 5 | A | (5, A) |
| b1 | 5 | B | (5, B) |
| c1 | 6 | C | (6, C) |

Nếu quy tắc định danh sắp A trước B, total order là `a1 < b1 < c1`. Thứ tự giữa a1 và b1 chỉ là tie-break; nó không khẳng định có quan hệ nhân quả giữa hai sự kiện.

Một lưu ý quan trọng: tất cả node phải có cùng thông tin về sự kiện và cùng quy tắc sắp xếp. Chỉ tự sắp xếp những thông điệp đã nhận ở mỗi node không bảo đảm mọi node nhìn thấy cùng một tập sự kiện tại cùng thời điểm hoặc giao cùng một thứ tự. Muốn có total-order broadcast, hệ thống còn cần giao thức phân phối, xử lý lỗi và điều kiện giao hàng nhất quán.

## 5. Vector clock

Lamport clock bảo đảm thứ tự nhân quả theo một chiều nhưng không thể phân biệt chính xác mọi cặp sự kiện đồng thời. **Vector clock** lưu một vector bộ đếm, mỗi thành phần theo dõi tiến độ logic của một tiến trình. Với tập tiến trình cố định `N`, vector có `N` thành phần.

Mỗi tiến trình duy trì vector `V`:

1. Khởi tạo mọi thành phần bằng 0.
2. Trước sự kiện nội bộ hoặc gửi, tăng thành phần của chính tiến trình lên 1.
3. Khi gửi, đính kèm toàn bộ vector hiện tại.
4. Khi nhận vector `W`, lấy max theo từng thành phần giữa vector cục bộ và `W`, sau đó tăng thành phần của tiến trình nhận lên 1.

### 5.1. So sánh hai vector

Với hai vector `V(a)` và `V(b)`:

- `V(a) < V(b)` nếu mọi thành phần của V(a) nhỏ hơn hoặc bằng thành phần tương ứng của V(b), và có ít nhất một thành phần nhỏ hơn.
- Nếu `V(a) < V(b)`, sự kiện a có quan hệ nhân quả đứng trước b trong mô hình vector clock.
- Nếu không có `V(a) < V(b)` và cũng không có `V(b) < V(a)`, hai sự kiện là đồng thời.

### 5.2. Ví dụ hai tiến trình độc lập

Giả sử có hai node A và B, vector được viết theo thứ tự [A, B]:

```text
A thực hiện một sự kiện:
  a1: [1, 0]

B thực hiện một sự kiện độc lập:
  b1: [0, 1]
```

So sánh [1, 0] với [0, 1]:

- Thành phần A: 1 lớn hơn 0.
- Thành phần B: 0 nhỏ hơn 1.

Không vector nào nhỏ hơn vector kia theo quan hệ thành phần. Do đó a1 và b1 đồng thời.

### 5.3. Ví dụ sau khi trao đổi thông điệp

Node A gửi một thông điệp tới B:

```text
A: event a1 -> vector [1, 0]
A: send m  -> vector [2, 0]
B: receive m
   max([0, 0], [2, 0]) = [2, 0]
   tăng thành phần B -> [2, 1]
```

Sự kiện nhận ở B có vector [2, 1], lớn hơn vector của sự kiện gửi [2, 0]. Vector thể hiện B đã biết các sự kiện trước đó của A và sự kiện nhận mới của chính B.

### 5.4. So sánh Lamport clock và vector clock

| Đặc điểm | Lamport clock | Vector clock |
| --- | --- | --- |
| Dạng | Một số nguyên cho mỗi tiến trình | Vector có một thành phần cho mỗi tiến trình |
| Bảo toàn chiều nhân quả | Có: a → b thì L(a) < L(b) | Có: a → b tương ứng V(a) < V(b) trong mô hình chuẩn |
| Phát hiện đồng thời chính xác | Không | Có, khi vector được duy trì đầy đủ theo mô hình |
| Kích thước metadata | Nhỏ, O(1) mỗi sự kiện | O(N) thành phần với N tiến trình |
| Phù hợp | Sắp xếp, tie-break, ghi nhận thứ tự logic | Phát hiện concurrent update và quan hệ nhân quả |

Vector clock có chi phí metadata tăng theo số node. Hệ có membership thay đổi, node tạm thời hoặc hàng nghìn replica có thể dùng dotted version vector, version vector rút gọn, causal context hoặc cơ chế chuyên biệt khác.

## 6. Sự kiện đồng thời và xung đột cập nhật

Hai cập nhật đồng thời có thể xuất phát từ hai client làm việc độc lập trên cùng một bản ghi. Không có quan hệ nhân quả giữa chúng nếu không có thông điệp hoặc phụ thuộc nối hai thao tác. Hệ thống cần quyết định cách hợp nhất hoặc phân xử.

Ví dụ hai replica cùng lưu hồ sơ:

```text
Replica A                         Replica B
  name = "Lan"                      name = "Lan"
  cập nhật city = "Hà Nội"          cập nhật phone = "090..."
  vector [2,0]                      vector [1,1]
```

Nếu hai thay đổi độc lập trên hai trường khác nhau, hệ thống có thể hợp nhất cả hai. Nếu cả hai cùng thay đổi trường city thành hai giá trị khác nhau, cần chính sách xử lý xung đột.

### 6.1. Cách xử lý concurrent update

Một số chiến lược:

- **Last-write-wins (LWW):** chọn cập nhật có timestamp hoặc phiên bản lớn hơn theo quy tắc. Dễ triển khai nhưng có thể làm mất một cập nhật hợp lệ; timestamp vật lý lệch có thể ảnh hưởng kết quả.
- **Application merge:** áp dụng quy tắc theo nghiệp vụ, ví dụ hợp nhất các trường độc lập, cộng bộ đếm hoặc giữ cả hai giá trị cần người dùng quyết định.
- **Conflict record:** lưu cả hai phiên bản để ứng dụng hoặc người dùng giải quyết sau.
- **CRDT:** dùng kiểu dữ liệu và phép hợp nhất được thiết kế để các replica hội tụ khi nhận đủ cập nhật, với các điều kiện của kiểu CRDT đó.

Không có một chính sách phù hợp cho mọi dữ liệu. Ví dụ, bộ đếm lượt xem có thể dùng counter CRDT; nội dung hợp đồng hoặc số dư tài khoản thường cần quy tắc nghiệp vụ và kiểm soát giao dịch nghiêm ngặt hơn.

### 6.2. Không phải concurrent nghĩa là xảy ra đúng cùng thời điểm

Hai thao tác có thể cách nhau vài giây theo đồng hồ vật lý nhưng vẫn đồng thời theo happens-before nếu không có đường nhân quả nối chúng. Ngược lại, hai thao tác có timestamp vật lý rất gần nhau vẫn có thể có quan hệ nhân quả nếu một thao tác gửi thông điệp dẫn tới thao tác kia.

Vì vậy, từ “đồng thời” trong hệ phân tán là một khái niệm quan hệ, không phải một phép đo độ trùng khớp đồng hồ.

## 7. Causal consistency

**Causal consistency** yêu cầu mọi replica quan sát các thao tác có quan hệ nhân quả theo cùng một thứ tự. Nếu thao tác B được thực hiện dựa trên kết quả của thao tác A, một replica không được hiển thị B như thể A chưa từng xảy ra.

Ví dụ:

1. Alice đăng bài viết.
2. Bob đọc bài viết đó.
3. Bob bình luận dựa trên nội dung vừa đọc.

Bình luận của Bob có quan hệ nhân quả với bài viết. Một replica phục vụ người dùng khác không nên hiển thị bình luận trước bài viết gốc.

### 7.1. Causal consistency cho phép điều gì?

Các thao tác đồng thời không có quan hệ nhân quả có thể được quan sát theo thứ tự khác nhau ở các replica, miễn các ràng buộc nhân quả được giữ. Đây là điểm khác với total-order consistency, nơi hệ thống chọn một thứ tự chung cho tất cả thao tác được sắp thứ tự.

```text
Replica 1 có thể thấy:  A, B
Replica 2 có thể thấy:  B, A

Điều này có thể hợp lệ nếu A và B concurrent.

Nhưng nếu A -> C:
mọi replica phải giữ A trước C.
```

### 7.2. Vì sao causal consistency hữu ích?

- Giữ được các quan hệ phụ thuộc mà người dùng kỳ vọng, như bài viết trước bình luận.
- Có thể giảm chi phí phối hợp toàn cục so với việc ép mọi thao tác vào một total order.
- Phù hợp với một số hệ thống cộng tác, mạng xã hội, lưu trữ phân tán và ứng dụng đa vùng.

Đổi lại, hệ thống phải mang hoặc suy ra causal context, theo dõi dependency và có thể trì hoãn hiển thị một cập nhật cho tới khi các cập nhật nhân quả trước đó có mặt.

## 8. Total-order broadcast

Trong một nhóm replica, **total-order broadcast** (còn gọi atomic broadcast trong nhiều tài liệu) là một trừu tượng truyền thông điệp với các thuộc tính về giao hàng. Cách diễn đạt cụ thể thay đổi theo mô hình lỗi, nhưng thường quan tâm:

- **Validity:** nếu tiến trình đúng phát một thông điệp, thông điệp cuối cùng được giao theo điều kiện liveness của mô hình.
- **Agreement:** nếu một tiến trình đúng giao thông điệp, các tiến trình đúng khác cuối cùng cũng giao thông điệp đó.
- **Integrity:** không giao thông điệp không được phát hoặc giao lặp ngoài quy tắc.
- **Total order:** mọi tiến trình đúng giao các thông điệp theo cùng một thứ tự.

Khi ứng dụng cần mọi replica áp dụng cùng một chuỗi cập nhật, total-order broadcast giúp tạo lịch sử thống nhất.

### 8.1. Sequencer

Một cách dễ hình dung là dùng một sequencer:

1. Các node gửi yêu cầu cập nhật tới sequencer.
2. Sequencer gán số thứ tự tăng dần.
3. Thông điệp cùng số thứ tự được phát tới các replica.
4. Replica áp dụng theo thứ tự số đã cấp.

```text
Node A ----\
            \
Node B ------> Sequencer: 101, 102, 103
            /       |
Node C ----/        v
               Replica group
          mọi node áp dụng 101 -> 102 -> 103
```

Sequencer tạo một điểm quyết định rõ ràng nhưng có thể trở thành nút cổ chai hoặc điểm lỗi. Hệ thống cần dự phòng, bầu chọn sequencer mới và bảo đảm không cấp hai lịch sử thứ tự mâu thuẫn.

### 8.2. Consensus và total order

Các giao thức consensus như Raft hoặc Paxos có thể giúp một nhóm node thống nhất giá trị/entry tiếp theo trong log. Khi các entry được commit theo một thứ tự log chung, state machine replication có thể áp dụng chúng theo cùng thứ tự để tạo trạng thái nhất quán.

Consensus không đơn giản là “chọn timestamp lớn nhất”. Giao thức cần xử lý node lỗi, mạng phân vùng, leader thay đổi và điều kiện quorum. Tính chất an toàn thường được ưu tiên để tránh hai lịch sử commit xung đột; tính sống còn phụ thuộc giả định về mạng và số node còn hoạt động.

### 8.3. Total order không tự động bảo đảm causal order nếu giao thức không ràng buộc

Một total-order protocol có thể chọn thứ tự giữa các thông điệp đồng thời, nhưng nếu không được thiết kế để bảo toàn quan hệ nhân quả thì không thể mặc định nó luôn làm vậy. Với nhiều hệ thống, thứ tự toàn phần được yêu cầu phải tương thích với causal order; giao thức cần đảm bảo thông điệp nhân quả trước được giao trước thông điệp phụ thuộc.

## 9. Total order, sequential consistency và linearizability

Ba khái niệm này thường bị dùng lẫn nhau, nhưng chúng áp đặt các ràng buộc khác nhau.

### 9.1. Total order

Total order là quan hệ sắp xếp mọi cặp phần tử trong tập đang xét. Khi áp dụng vào sự kiện phân tán, một total order có thể được chọn để mọi replica xử lý cùng thứ tự. Bản thân khái niệm total order chưa nói thứ tự đó phải phản ánh thời gian thực hay chỉ cần tôn trọng quan hệ nhân quả.

### 9.2. Sequential consistency

Một hệ thống là **sequentially consistent** nếu kết quả thực thi tương đương với một thứ tự tuần tự duy nhất của các thao tác, và thứ tự đó bảo toàn thứ tự chương trình của từng tiến trình. Tuy nhiên, thứ tự tuần tự chung không nhất thiết phải bảo toàn thứ tự thời gian thực giữa các thao tác ở các tiến trình khác nhau.

Ví dụ, thao tác của tiến trình P có thể hoàn tất trước khi thao tác của Q bắt đầu theo đồng hồ thực, nhưng sequential consistency không nhất thiết buộc thứ tự tổng phải đặt P trước Q nếu không có quan hệ thứ tự chương trình tương ứng.

### 9.3. Linearizability

**Linearizability** yêu cầu mỗi thao tác có vẻ xảy ra tại một thời điểm tức thời nằm giữa lúc gọi và lúc trả về, đồng thời thứ tự tuần tự được chọn phải tôn trọng **real-time order**: nếu thao tác A hoàn tất trước khi thao tác B bắt đầu, A phải đứng trước B trong thứ tự tuyến tính.

Vì vậy:

- Sequential consistency bảo toàn thứ tự chương trình của từng tiến trình.
- Linearizability bảo toàn thứ tự chương trình và ràng buộc thời gian thực giữa các thao tác.
- Một hệ thống linearizable cũng sequentially consistent theo mô hình chuẩn, nhưng chiều ngược lại không đúng.

### 9.4. Bảng so sánh

| Thuộc tính | Causal consistency | Sequential consistency | Linearizability |
| --- | --- | --- | --- |
| Giữ thứ tự nhân quả | Có | Không nhất thiết ngoài thứ tự chương trình | Có, khi nhân quả được phản ánh qua thứ tự thực thi |
| Giữ thứ tự chương trình từng tiến trình | Có | Có | Có |
| Giữ real-time order giữa thao tác không chồng lấp | Không yêu cầu | Không yêu cầu | Có |
| Buộc mọi thao tác có một thứ tự toàn phần chung | Không; concurrent có thể khác thứ tự | Có thứ tự tuần tự chung | Có thứ tự tuyến tính chung |
| Mức phối hợp thường cần | Tùy hệ thống, có thể thấp hơn | Tùy triển khai | Thường cần phối hợp mạnh hơn trong hệ phân tán |

Lưu ý: “total order” là thuộc tính của một quan hệ thứ tự; sequential consistency và linearizability là các mô hình nhất quán bộ nhớ/thao tác có thêm điều kiện. Không nên coi ba thuật ngữ là ba tên gọi cho cùng một thứ.

## 10. Ví dụ: hai người cập nhật cùng một tài khoản

Giả sử hai node đọc số dư ban đầu là 100:

- Node A xử lý khoản nạp 20.
- Node B xử lý khoản chi 30.

Nếu hai thao tác độc lập được thực hiện đồng thời trên hai replica và cả hai ghi giá trị dựa trên số dư cũ, kết quả LWW có thể chỉ giữ một cập nhật. Hệ thống có thể kết thúc ở 120 hoặc 70 thay vì 90.

```text
Ban đầu: balance = 100

Replica A: read 100 -> add 20 -> write 120
Replica B: read 100 -> subtract 30 -> write 70

Nếu ghi đè theo last-write-wins:
  kết quả có thể là 120 hoặc 70

Nếu áp dụng đúng hai giao dịch:
  100 + 20 - 30 = 90
```

Đối với số dư tài khoản, việc chỉ chọn timestamp mới hơn thường không đủ. Hệ thống cần transaction/consensus hoặc một mô hình cập nhật có kiểm soát để bảo toàn bất biến nghiệp vụ. Ví dụ này cho thấy thứ tự toàn phần có thể giúp các replica áp dụng cùng chuỗi giao dịch, nhưng bản thân việc sắp thứ tự không thay thế kiểm tra số dư, tính nguyên tử và quy tắc nghiệp vụ.

### 10.1. Cùng thứ tự không đồng nghĩa cùng kết quả nếu thao tác không xác định

Để state machine replication tạo cùng trạng thái, các replica phải áp dụng cùng thứ tự và thao tác phải xác định (deterministic) đối với cùng trạng thái đầu vào. Nếu lệnh phụ thuộc thời gian cục bộ, số ngẫu nhiên riêng từng node hoặc trạng thái môi trường không được đồng bộ, cùng thứ tự vẫn có thể tạo kết quả khác nhau.

Hệ thống thường đưa các giá trị không xác định vào log như một phần dữ liệu đầu vào đã được thống nhất, hoặc thiết kế thao tác sao cho kết quả xác định trên mọi replica.

## 11. Chọn cơ chế theo yêu cầu ứng dụng

Không phải mọi hệ thống đều cần total order hoặc linearizability. Chọn mô hình dựa trên loại dữ liệu, mức độ phụ thuộc giữa thao tác và chi phí phối hợp:

| Nhu cầu | Cơ chế có thể phù hợp | Lý do |
| --- | --- | --- |
| Xem bài viết trước bình luận dựa trên bài | Causal consistency | Giữ thứ tự nhân quả của nội dung và phản hồi |
| Phát hiện hai replica sửa cùng một đối tượng | Vector clock/version vector | Nhận biết phiên bản có quan hệ hoặc concurrent |
| Mọi replica áp dụng cùng một chuỗi lệnh | Total-order broadcast hoặc replicated log | Thống nhất thứ tự áp dụng |
| Đọc/ghi một số dư với ngữ nghĩa giao dịch nghiêm ngặt | Transaction/consensus với mô hình mạnh phù hợp | Bảo toàn bất biến và thứ tự thao tác |
| Ghi telemetry độc lập, chấp nhận thứ tự gần đúng | Timestamp, Lamport clock hoặc partitioned ordering | Tránh chi phí phối hợp toàn cục khi không cần |

Một hệ thống có thể dùng nhiều mô hình ở các phần khác nhau. Ví dụ, metadata cấu hình có thể cần thứ tự mạnh, trong khi telemetry có thể được gom theo partition và xử lý bất đồng bộ.

## 12. Các giới hạn và lưu ý triển khai

### 12.1. Lamport timestamp không phải timestamp vật lý

Giá trị Lamport 100 không có nghĩa sự kiện xảy ra ở giây thứ 100 hoặc cách sự kiện Lamport 90 đúng 10 đơn vị thời gian. Nó chỉ mã hóa thứ tự logic theo các quy tắc tăng bộ đếm và trao đổi thông điệp.

### 12.2. Vector clock cần quản lý danh tính tiến trình

Vector clock chuẩn giả định biết các thành phần tương ứng với tiến trình nào. Khi node tham gia/rời nhóm, thay đổi membership hoặc tái sử dụng ID, cần quy tắc quản lý epoch và causal context để tránh so sánh sai.

### 12.3. Mất thông điệp và node lỗi ảnh hưởng liveness

Một thuật toán sắp xếp có thể đúng về thứ tự nhưng không giao được thông điệp nếu node quyết định thứ tự bị lỗi hoặc mạng không đáp ứng giả định. Total-order broadcast và consensus cần cơ chế phục hồi, timeout, quorum hoặc leader election tùy mô hình.

### 12.4. Timestamp vật lý vẫn hữu ích

Đồng hồ vật lý hữu ích cho log vận hành, thời hạn, lịch chạy và phân tích gần đúng. Nhưng khi cần chứng minh phụ thuộc nhân quả hoặc thống nhất thứ tự cập nhật, cần bổ sung causal metadata hoặc giao thức nhất quán phù hợp. Hybrid Logical Clock kết hợp phần thời gian vật lý với bộ đếm logic trong một số hệ thống, nhưng cũng không thay thế mọi yêu cầu của consensus hoặc linearizability.

## 13. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Timestamp nhỏ hơn luôn có nghĩa sự kiện xảy ra trước.” | Đồng hồ vật lý có thể lệch; Lamport timestamp chỉ bảo đảm chiều nhân quả, không đo thời gian thực. |
| “Concurrent nghĩa là hai sự kiện xảy ra đúng cùng lúc.” | Concurrent nghĩa không có quan hệ happens-before theo mô hình. |
| “Nếu L(a) < L(b) thì a chắc chắn gây ra b.” | Lamport clock không có chiều suy luận ngược; hai sự kiện độc lập vẫn có thể có timestamp khác nhau. |
| “Vector clock chỉ là timestamp chính xác hơn.” | Vector clock biểu diễn causal context và có thể phát hiện concurrency; nó không đo thời gian vật lý. |
| “Total order tự động phản ánh thời gian thực.” | Total order chỉ sắp mọi sự kiện; muốn tôn trọng real-time order cần điều kiện mạnh hơn như linearizability. |
| “Mọi replica có cùng thứ tự là đủ để trạng thái giống nhau.” | Các thao tác còn phải xác định và áp dụng trên cùng trạng thái đầu vào; side effect cục bộ không đồng bộ có thể làm kết quả khác. |
| “Causal consistency buộc mọi cập nhật đồng thời có cùng thứ tự.” | Nó giữ thứ tự nhân quả; các cập nhật concurrent có thể được quan sát theo thứ tự khác nhau. |
| “Chọn timestamp lớn nhất luôn giải quyết xung đột an toàn.” | LWW có thể làm mất cập nhật và phụ thuộc chất lượng timestamp; cần chính sách phù hợp dữ liệu. |
| “Consensus chỉ là sắp xếp thông điệp theo ID.” | Consensus cần thống nhất quyết định trong điều kiện lỗi và mạng không đồng bộ, với các thuộc tính an toàn/liveness riêng. |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Hai sự kiện nằm trong cùng một tiến trình, sự kiện a đứng trước b theo thứ tự chương trình. Quan hệ happens-before là gì?

**Trả lời:** `a → b`. Thứ tự cục bộ của một tiến trình là một trong các quy tắc nền tảng của happens-before.

**Câu 2.** Node A gửi thông điệp m và node B nhận đúng thông điệp đó. Sự kiện gửi và nhận có quan hệ nào?

**Trả lời:** Sự kiện gửi xảy ra trước sự kiện nhận: `send(m) → receive(m)`.

**Câu 3.** Nếu không có `a → b` và cũng không có `b → a`, ta kết luận gì?

**Trả lời:** a và b đồng thời theo quan hệ happens-before, ký hiệu `a || b`. Điều này không khẳng định chúng xảy ra đúng cùng thời điểm vật lý.

**Câu 4.** Lamport clock bảo đảm điều gì khi a → b? Nó có bảo đảm chiều ngược lại không?

**Trả lời:** Bảo đảm `L(a) < L(b)`. Chiều ngược lại không đúng nói chung; timestamp tăng không chứng minh có quan hệ nhân quả.

**Câu 5.** Hai vector [2, 0] và [0, 3] có quan hệ thứ tự nào?

**Trả lời:** Không vector nào nhỏ hơn vector kia theo thứ tự từng thành phần, nên hai sự kiện tương ứng concurrent trong mô hình vector clock.

**Câu 6.** Vì sao hệ thống dùng total-order broadcast?

**Trả lời:** Để các tiến trình/replica đúng giao các thông điệp theo cùng một thứ tự, thường nhằm áp dụng cùng chuỗi cập nhật hoặc lệnh.

**Câu 7.** Linearizability mạnh hơn sequential consistency ở điểm nào?

**Trả lời:** Linearizability còn bảo toàn thứ tự thời gian thực: nếu thao tác A hoàn tất trước khi B bắt đầu, A phải đứng trước B trong thứ tự tuyến tính.

**Câu 8.** Hai replica cùng sửa một bản ghi mà không trao đổi thông tin trước khi sửa. Có thể dùng gì để phát hiện hai phiên bản concurrent?

**Trả lời:** Vector clock hoặc version vector, nếu hệ thống duy trì causal metadata đầy đủ cho các replica liên quan.

## Ghi nhớ

**Happens-before** biểu diễn quan hệ nhân quả: thứ tự trong cùng tiến trình, quan hệ gửi–nhận thông điệp và tính bắc cầu. Khi không có quan hệ theo cả hai chiều, hai sự kiện là **concurrent**. Đây là thứ tự từng phần vì không phải mọi cặp sự kiện đều so sánh được.

**Lamport clock** tạo timestamp logic bảo toàn chiều nhân quả nhưng không tự phát hiện concurrency. **Vector clock** lưu causal context để phân biệt sự kiện có quan hệ với sự kiện đồng thời. **Total order** bổ sung thứ tự cho mọi cặp sự kiện; khi được dùng trong hệ phân tán, giao thức cần bảo đảm các replica nhận cùng thứ tự và tôn trọng các ràng buộc nhân quả cần thiết.

Cuối cùng, hãy phân biệt total order với **sequential consistency** và **linearizability**. Một thứ tự toàn phần chung chưa chắc phản ánh thời gian thực; linearizability yêu cầu điều đó. Chọn mô hình phù hợp với dữ liệu và nghiệp vụ giúp hệ thống cân bằng giữa tính đúng đắn, độ trễ, khả năng chịu lỗi và chi phí phối hợp.
