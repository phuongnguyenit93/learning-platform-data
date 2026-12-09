# Suy diễn tiến, suy diễn lùi và ảnh hưởng của chiến lược thực thi

Trong lập trình logic, ta mô tả sự kiện và quy tắc để hệ thống suy ra kết luận. Ví dụ, ta có thể khai báo một khách hàng đủ điều kiện nhận ưu đãi nếu người đó là thành viên đang hoạt động, không bị khóa và có tổng chi tiêu đạt ngưỡng. Thay vì viết từng bước kiểm tra và gán biến, ta mô tả quan hệ logic giữa dữ kiện và kết luận.

Engine cần một chiến lược để áp dụng các quy tắc. Hai cách tiếp cận phổ biến là **suy diễn tiến (forward chaining)** và **suy diễn lùi (backward chaining)**. Suy diễn tiến bắt đầu từ dữ kiện hiện có rồi áp dụng quy tắc để sinh thêm kết luận. Suy diễn lùi bắt đầu từ một mục tiêu cần chứng minh rồi tìm các quy tắc và dữ kiện có thể hỗ trợ mục tiêu đó.

Hai chiến lược có thể dùng cùng một tập quy tắc nhưng khác cách tổ chức công việc, lượng kết quả trung gian, khả năng dừng sớm và đặc tính hiệu năng. Trong một số hệ thống, chúng có thể cho cùng tập kết luận logic; trong hệ thống khác, chiến lược thực thi còn ảnh hưởng đến thứ tự câu trả lời, việc có tìm được kết luận trong giới hạn tài nguyên hay không, hoặc tác dụng phụ được kích hoạt.

## 1. Mô hình quy tắc: dữ kiện, điều kiện và kết luận

Một quy tắc logic thường có dạng:

```text
head :- condition_1, condition_2, ..., condition_n.
```

Có thể đọc là: kết luận `head` đúng nếu tất cả điều kiện ở vế phải đúng. Dấu `:-` được dùng trong Prolog và một số ngôn ngữ logic; trong tài liệu này nó minh họa quan hệ “nếu”.

Ví dụ mô hình quan hệ gia đình:

```prolog
parent(mai, an).
parent(an, binh).
parent(mai, chi).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
```

Ba dòng đầu là sự kiện (facts). Quy tắc cuối nói rằng X là ông/bà của Z nếu tồn tại Y sao cho X là cha/mẹ của Y và Y là cha/mẹ của Z.

Truy vấn:

```prolog
?- grandparent(mai, Who).
```

Engine có thể tìm `Who = binh` thông qua hai quan hệ `parent`. Quy tắc không liệt kê sẵn mọi cặp ông/bà và cháu; nó mô tả cách kết luận được suy ra từ dữ kiện.

### Quy tắc có thể kết hợp thành chuỗi suy luận

Ví dụ một chính sách ưu đãi:

```prolog
active_member(Customer) :-
    member(Customer),
    account_status(Customer, active).

eligible_for_reward(Customer) :-
    active_member(Customer),
    annual_spending(Customer, Amount),
    Amount >= 10000000.
```

Để chứng minh `eligible_for_reward(Customer)`, engine cần biết khách hàng là thành viên, tài khoản đang hoạt động và chi tiêu năm đạt ngưỡng. Kết luận `active_member` lại phụ thuộc vào hai dữ kiện khác. Các quy tắc tạo thành quan hệ phụ thuộc, có thể được thực thi theo nhiều chiến lược.

### Biến và unification

Trong lập trình logic, biến thường đại diện cho giá trị chưa biết. Engine dùng **unification (hợp nhất)** để tìm cách làm cho hai term khớp nhau bằng cách gán giá trị cho biến.

Ví dụ:

```prolog
parent(mai, an).

?- parent(mai, Child).
```

Unification khớp `parent(mai, Child)` với sự kiện `parent(mai, an)` và tạo phép thế `Child = an`. Đây không đơn giản là so sánh hai chuỗi; nó là quá trình tìm phép gán nhất quán cho biến và cấu trúc term.

## 2. Suy diễn tiến: bắt đầu từ dữ kiện

### Cách hoạt động

Suy diễn tiến (forward chaining) là chiến lược data-driven. Engine bắt đầu với tập sự kiện đã biết, tìm các quy tắc có điều kiện được thỏa mãn, rồi thêm kết luận mới vào tập dữ kiện. Kết luận mới có thể kích hoạt những quy tắc khác.

Quy trình khái quát:

1. Nạp dữ kiện ban đầu vào bộ nhớ làm việc (working memory).
2. Tìm các quy tắc mà mọi điều kiện cần thiết hiện đã được thỏa mãn.
3. Đưa các lần kích hoạt (activations) vào agenda.
4. Chọn một activation theo chiến lược giải quyết xung đột.
5. Thực thi quy tắc và thêm, sửa hoặc rút dữ kiện/kết luận theo ngữ nghĩa engine.
6. Cập nhật các quy tắc bị ảnh hưởng và tiếp tục đến khi không còn activation cần xử lý hoặc đạt điều kiện dừng.

Engine thường không phải quét lại mọi quy tắc từ đầu sau mỗi thay đổi. Nó có thể duy trì chỉ mục, bộ nhớ khớp mẫu và các phụ thuộc để cập nhật tập activation hiệu quả.

### Ví dụ: phân loại khách hàng

Giả sử có dữ kiện:

```text
member(mai)
account_status(mai, active)
annual_spending(mai, 15000000)
```

Và quy tắc:

```text
active_member(X) :- member(X), account_status(X, active).
gold_member(X) :- active_member(X), annual_spending(X, Amount), Amount >= 10000000.
priority_support(X) :- gold_member(X).
```

Suy diễn tiến có thể tạo ra chuỗi kết luận:

```text
member(mai) + account_status(mai, active)
                |
                v
        active_member(mai)
                |
                + annual_spending(mai, 15000000)
                |
                v
          gold_member(mai)
                |
                v
       priority_support(mai)
```

Sau khi nạp dữ kiện, engine có thể suy ra `active_member(mai)`, rồi `gold_member(mai)`, rồi `priority_support(mai)`. Một kết luận mới trở thành đầu vào cho quy tắc khác.

### Khi nào suy diễn tiến phù hợp?

- Có nhiều dữ kiện mới được đưa vào và hệ thống cần cập nhật các kết luận liên quan.
- Cần suy ra nhiều kết luận từ cùng một tập dữ kiện.
- Muốn duy trì trạng thái phân loại, cảnh báo hoặc chính sách khi dữ liệu thay đổi.
- Có thể tận dụng cơ chế khớp mẫu và cập nhật gia tăng để tránh tính lại toàn bộ.

Ví dụ, hệ thống phát hiện gian lận có thể nhận sự kiện giao dịch, thiết bị, vị trí và lịch sử tài khoản. Khi dữ kiện mới đến, engine kích hoạt các quy tắc để sinh tín hiệu rủi ro, liên kết tài khoản hoặc tạo cảnh báo.

### Hạn chế của suy diễn tiến

Nếu tập dữ kiện lớn và có nhiều quy tắc, engine có thể sinh ra rất nhiều kết luận trung gian dù ứng dụng chỉ cần trả lời một câu hỏi. Một thay đổi dữ kiện cũng có thể làm nhiều quy tắc được kích hoạt. Cần có chỉ mục, chiến lược khớp mẫu, điều kiện giới hạn miền dữ liệu và chính sách thu hồi kết luận khi dữ kiện thay đổi.

Nếu quy tắc có vòng lặp hoặc tự kích hoạt lại chính nó, engine có thể tiếp tục sinh cùng kết luận hoặc lặp vô hạn nếu không kiểm soát trùng lặp và điều kiện dừng.

## 3. Suy diễn lùi: bắt đầu từ mục tiêu

### Cách hoạt động

Suy diễn lùi (backward chaining) là chiến lược goal-driven. Thay vì suy ra mọi điều có thể từ dữ kiện, engine bắt đầu bằng một mục tiêu cần chứng minh. Nó tìm quy tắc có phần kết luận khớp mục tiêu, rồi biến các điều kiện của quy tắc thành các mục tiêu con.

Quy trình khái quát:

1. Nhận mục tiêu ban đầu, ví dụ `eligible_for_reward(mai)`.
2. Tìm quy tắc có kết luận có thể thống nhất với mục tiêu.
3. Tạo các mục tiêu con từ điều kiện của quy tắc.
4. Tiếp tục chứng minh từng mục tiêu con bằng dữ kiện hoặc quy tắc khác.
5. Nếu mọi mục tiêu con được chứng minh, mục tiêu ban đầu thành công.
6. Nếu một nhánh thất bại, thử quy tắc hoặc phép gán khác theo chiến lược tìm kiếm của engine.

Suy diễn lùi chỉ khám phá phần quy tắc liên quan tới mục tiêu, nên có thể tránh tạo nhiều kết luận không cần thiết.

### Ví dụ truy vấn một khách hàng

Với các quy tắc ở trên, mục tiêu:

```prolog
?- eligible_for_reward(mai).
```

được triển khai thành cây mục tiêu:

```text
eligible_for_reward(mai)?
  |
  +-- active_member(mai)?
  |     |
  |     +-- member(mai)?
  |     +-- account_status(mai, active)?
  |
  +-- annual_spending(mai, Amount)?
        |
        +-- Amount >= 10000000?
```

Engine kiểm tra các dữ kiện cần thiết. Nếu `member(mai)` và `account_status(mai, active)` tồn tại, mục tiêu con `active_member(mai)` thành công. Nếu chi tiêu là 15.000.000, điều kiện ngưỡng cũng đúng và mục tiêu ban đầu được chứng minh.

### Khi nào suy diễn lùi phù hợp?

- Ứng dụng thường hỏi các câu hỏi cụ thể thay vì cần toàn bộ kết luận.
- Cần giải thích một kết luận dựa trên các dữ kiện hoặc quy tắc nào.
- Không gian dữ kiện lớn nhưng mỗi mục tiêu chỉ liên quan đến một phần nhỏ.
- Có thể dùng chỉ mục theo vị từ và đối số để tìm nhanh các dữ kiện phù hợp.

Ví dụ, một hệ thống tư vấn có thể hỏi “khách hàng này có đủ điều kiện vay không?” rồi chỉ kiểm tra thu nhập, lịch sử tín dụng, độ tuổi và các quy tắc liên quan. Nó không cần tính mọi kết luận về mọi khách hàng trước khi nhận câu hỏi.

### Hạn chế của suy diễn lùi

Nếu mục tiêu có nhiều nhánh hoặc quy tắc đệ quy không có điều kiện dừng phù hợp, engine có thể đi vào nhánh tìm kiếm rất sâu hoặc lặp vô hạn. Chiến lược chọn mục tiêu con và thứ tự thử quy tắc có thể ảnh hưởng mạnh đến việc tìm được nghiệm trong thời gian hữu hạn.

Một mục tiêu có thể có nhiều lời giải. Engine có thể trả lời lần lượt qua backtracking; nếu người gọi chỉ lấy lời giải đầu tiên, thứ tự tìm kiếm trở thành một phần của hành vi quan sát được dù tập lời giải logic không đổi.

## 4. So sánh hai chiến lược

| Khía cạnh | Suy diễn tiến | Suy diễn lùi |
|---|---|---|
| Điểm bắt đầu | Dữ kiện đã biết | Mục tiêu cần chứng minh |
| Hướng suy luận | Dữ kiện → quy tắc → kết luận | Mục tiêu → quy tắc hỗ trợ → mục tiêu con |
| Câu hỏi điển hình | “Từ dữ kiện này có thể suy ra điều gì?” | “Có chứng minh được kết luận này không?” |
| Kết quả trung gian | Có thể sinh nhiều kết luận có thể dùng lại | Thường chỉ khám phá nhánh liên quan tới mục tiêu |
| Cách dừng | Không còn quy tắc mới được kích hoạt hoặc đạt trạng thái dừng | Mục tiêu được chứng minh, thất bại hoặc hết tài nguyên |
| Điểm mạnh | Cập nhật gia tăng và suy ra nhiều kết luận | Tránh tính các kết luận không cần cho truy vấn |
| Rủi ro | Bùng nổ kết luận/activation, cần quản lý dữ kiện thay đổi | Đệ quy sâu, lặp nhánh, phụ thuộc thứ tự tìm kiếm |

Hai chiến lược không phải hai định nghĩa khác nhau của logic. Chúng là cách tổ chức việc tìm kiếm và áp dụng quy tắc. Tuy nhiên, để khẳng định chúng cho kết quả tương đương, cần xét ngữ nghĩa của ngôn ngữ, loại quy tắc, điều kiện dừng và giới hạn thực thi.

## 5. Chiến lược thực thi có thể ảnh hưởng đến điều gì?

### Tập kết luận logic

Trong một hệ quy tắc xác định, hữu hạn và có ngữ nghĩa khai báo rõ ràng, hai chiến lược có thể tính cùng một tập kết luận. Chẳng hạn, với Datalog dương (không có phủ định hoặc cập nhật làm thay đổi kết luận), suy diễn tiến có thể tính điểm bất động nhỏ nhất của các quy tắc. Một truy vấn suy diễn lùi đúng ngữ nghĩa có thể chứng minh cùng các kết luận khi được đánh giá đầy đủ.

Hai khái niệm giúp đánh giá điều này là **soundness (tính đúng đắn)** và **completeness (tính đầy đủ)**:

- Một chiến lược là sound nếu mọi kết luận nó trả về đều được suy ra hợp lệ từ dữ kiện và quy tắc theo ngữ nghĩa đã chọn.
- Một chiến lược là complete đối với phạm vi bài toán nếu nó có thể tìm ra mọi kết luận được ngữ nghĩa đó cho phép, khi được chạy với đủ tài nguyên và các giả định cần thiết.

Một engine có thể sound nhưng không complete trong một lần chạy: mọi câu trả lời tìm được đều đúng, nhưng nó chưa khám phá hết các nhánh vì timeout hoặc giới hạn độ sâu. Với Prolog dùng depth-first search, một nhánh đệ quy vô hạn có thể ngăn engine đi tới nhánh khác có lời giải. Với Datalog dương trên miền hữu hạn, đánh giá đến điểm bất động có thể bảo đảm tìm đủ tập kết luận. Vì vậy, khi đổi chiến lược, hãy xét cả tính sound, tính complete và điều kiện kết thúc, không chỉ so sánh một vài ví dụ trả về.

Một quy tắc hoặc chương trình **đơn điệu (monotonic)** nếu bổ sung dữ kiện mới không làm mất đi những kết luận đã suy ra trước đó. Quy tắc Datalog dương có tính chất này: thêm sự kiện có thể tạo thêm kết luận, không làm một kết luận cũ trở thành sai. Phủ định theo giả định thế giới đóng, cập nhật/xóa dữ kiện hoặc quy tắc ưu tiên ghi đè có thể làm hệ thống không còn đơn điệu; khi đó, việc duy trì và thu hồi kết luận cần được định nghĩa cẩn thận.

Nhưng trong thực tế, engine có thể áp dụng giới hạn độ sâu, timeout, giới hạn số kết quả hoặc dừng sau câu trả lời đầu tiên. Khi đó, hai chiến lược có thể không trả cùng số kết quả trong một lần chạy vì chúng khám phá không gian tìm kiếm theo thứ tự khác nhau.

### Thứ tự câu trả lời

Logic thường xác định một tập câu trả lời, không nhất thiết xác định thứ tự. Nếu một truy vấn có nhiều nghiệm, engine có thể trả chúng theo thứ tự của dữ kiện, chỉ mục, quy tắc hoặc chiến lược tìm kiếm. Thay đổi chiến lược có thể đổi thứ tự câu trả lời đầu tiên.

Nếu ứng dụng cần kết quả theo thứ tự như “khách hàng có chi tiêu cao nhất”, phải biểu đạt việc sắp xếp hoặc tối ưu riêng. Không suy ra rằng lời giải đầu tiên do engine tìm thấy là lời giải tốt nhất, trừ khi thuật toán và đặc tả bảo đảm điều đó.

### Hiệu năng và lượng bộ nhớ

Suy diễn tiến có thể phù hợp khi dữ kiện mới liên tục đến và nhiều kết luận được tái sử dụng. Nhưng nếu chỉ cần một kết luận, nó có thể tính dư. Suy diễn lùi có thể tránh phần lớn kết luận không liên quan, nhưng có thể lặp lại cùng một mục tiêu con qua nhiều nhánh nếu không có memoization hoặc tabling.

Chi phí còn phụ thuộc chỉ mục, thứ tự join trong thân quy tắc, độ chọn lọc của điều kiện, số biến chưa ràng buộc và cấu trúc dữ kiện. Một chiến lược hợp lý không thể bù hoàn toàn cho mô hình dữ liệu hoặc quy tắc được thiết kế kém.

### Tác dụng phụ và thứ tự thực thi

Quy tắc thuần chỉ suy ra quan hệ mới thường dễ thay đổi chiến lược thực thi hơn quy tắc có tác dụng phụ. Nếu khi một quy tắc được kích hoạt nó gửi email, ghi file, trừ tiền hoặc gọi API, thứ tự và số lần kích hoạt trở nên quan trọng.

Ví dụ, hai quy tắc cùng gửi thông báo khi điều kiện đúng có thể được kích hoạt theo thứ tự khác nhau trong agenda. Một quy tắc có thể được thử lại hoặc kích hoạt lại khi dữ kiện thay đổi. Nếu tác dụng phụ không idempotent, kết quả vận hành có thể khác dù kết luận logic cuối giống nhau.

Nên tách phần suy luận thuần khỏi phần thực hiện tác dụng phụ: engine tạo ra quyết định hoặc sự kiện có cấu trúc; một tầng xử lý riêng kiểm tra quyền, ghi nhận idempotency và thực hiện hành động theo transaction hoặc workflow đã định nghĩa.

## 6. Agenda và giải quyết xung đột trong suy diễn tiến

Trong hệ production rules, nhiều quy tắc có thể cùng đủ điều kiện kích hoạt. Engine thường đưa chúng vào **agenda** — danh sách hoặc cấu trúc quản lý các activation đang chờ thực thi.

Ví dụ:

```text
rule high_spending:
    IF annual_spending(Customer, Amount) AND Amount >= 10000000
    THEN add gold_member(Customer)

rule active_account:
    IF member(Customer) AND account_status(Customer, active)
    THEN add active_member(Customer)
```

Khi cả hai quy tắc cùng có đủ dữ kiện, engine cần quyết định quy tắc nào chạy trước. Một số chiến lược giải quyết xung đột thường gặp:

- **Salience/priority:** quy tắc có mức ưu tiên cao hơn được chọn trước.
- **Recency:** ưu tiên activation liên quan đến dữ kiện mới hơn.
- **Specificity:** ưu tiên quy tắc có điều kiện cụ thể hơn theo định nghĩa engine.
- **Refraction:** tránh thực thi lặp cùng một activation với cùng tổ hợp dữ kiện nếu chưa có thay đổi cho phép kích hoạt lại.
- **Thứ tự đưa vào agenda:** dùng thứ tự phát hiện hoặc thứ tự quy tắc làm tiêu chí phụ.

Tên gọi và chi tiết thuật toán khác nhau giữa các rule engine. Không nên dựa vào một chiến lược mặc định nếu thứ tự có ý nghĩa nghiệp vụ; hãy cấu hình và kiểm thử rõ ràng.

### Thứ tự agenda có làm thay đổi kết luận không?

Nếu quy tắc chỉ thêm các sự kiện mới theo kiểu đơn điệu và không có tác dụng phụ, nhiều thứ tự kích hoạt có thể hội tụ về cùng tập kết luận cuối cùng. Tuy nhiên, nếu quy tắc sửa hoặc xóa dữ kiện, dùng phủ định theo trạng thái hiện tại, hoặc hành động phụ thuộc vào việc một quy tắc chạy trước, thứ tự có thể làm thay đổi kết quả.

Ví dụ, một quy tắc đánh dấu khách hàng `eligible`, quy tắc khác đánh dấu `blocked`. Nếu quy tắc cuối cùng chỉ dựa trên việc thêm hai sự kiện độc lập, hệ thống cần một quy tắc ưu tiên hoặc mô hình trạng thái để xác định trạng thái cuối. Không nên để trạng thái phụ thuộc vào quy tắc nào chạy sau cùng một cách tình cờ.

### Ưu tiên không thay thế đặc tả

Salience cao hơn có thể khiến quy tắc chạy trước, nhưng không tự giải quyết mâu thuẫn nghiệp vụ. Nếu hai quy tắc đưa ra kết luận trái ngược, cần xác định rõ điều kiện loại trừ, mức ưu tiên có ý nghĩa nghiệp vụ, hoặc trạng thái xung đột phải được báo ra. Đừng dùng priority như một bản vá ẩn cho đặc tả thiếu nhất quán.

## 7. Điểm bất động và suy diễn lặp

### Vì sao suy diễn tiến cần điều kiện dừng?

Một hệ quy tắc có thể suy ra kết luận mới từ kết luận cũ. Nếu mỗi vòng lặp tiếp tục thêm kết luận chưa từng có, quá trình có thể dừng khi không còn kết luận mới. Trạng thái đó gọi là **điểm bất động (fixed point)**: áp dụng thêm các quy tắc không làm thay đổi tập kết luận.

Với Datalog dương trên miền dữ liệu hữu hạn, tập kết luận tăng đơn điệu và bị chặn bởi số sự kiện có thể có. Vì vậy, quá trình lặp đến điểm bất động sẽ kết thúc về mặt lý thuyết. Nếu miền giá trị không hữu hạn, quy tắc sinh giá trị mới không giới hạn hoặc engine không khử trùng lặp, quá trình có thể không dừng.

Ví dụ quan hệ tổ tiên:

```prolog
parent(mai, an).
parent(an, binh).
parent(binh, chi).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Z) :- parent(X, Y), ancestor(Y, Z).
```

Quy tắc đệ quy thứ hai cho phép kết luận tổ tiên qua nhiều thế hệ. Trên dữ liệu hữu hạn và quan hệ không sinh cá thể mới, số cặp `ancestor` bị giới hạn. Engine có thể lặp đến khi không còn cặp mới.

### Chu trình không luôn là lỗi

Trong đồ thị phụ thuộc công việc thông thường, chu trình có thể là lỗi vì không có nút nào sẵn sàng. Trong suy luận logic, chu trình có thể là một phần hợp lệ của quy tắc đệ quy. Điều quan trọng là ngữ nghĩa của engine có hỗ trợ lặp, khử trùng lặp và điều kiện dừng phù hợp hay không.

Ví dụ quy tắc:

```prolog
reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :- edge(X, Y), reachable(Y, Z).
```

Nếu đồ thị có chu trình, một cặp có thể được suy ra lặp lại. Engine cần tránh mở rộng vô hạn cùng trạng thái hoặc dùng chiến lược đánh giá phù hợp như tabling/fixed-point evaluation.

### Semi-naive evaluation

Trong suy diễn tiến trên Datalog, semi-naive evaluation là kỹ thuật chỉ dùng các sự kiện mới ở vòng lặp trước để tính phần kết luận mới, thay vì đánh giá lại toàn bộ quy tắc trên toàn bộ dữ kiện ở mỗi vòng. Cách này giảm phép tính lặp lại khi tập kết luận tăng dần.

Ý tưởng khái quát:

1. Bắt đầu với tập sự kiện ban đầu.
2. Tính các kết luận mới từ phần dữ kiện vừa được thêm.
3. Thêm kết luận chưa tồn tại vào tập kết quả.
4. Dùng phần mới đó làm đầu vào cho vòng tiếp theo.
5. Dừng khi không còn kết luận mới.

Đây là một tối ưu đánh giá, không làm thay đổi tập kết luận theo ngữ nghĩa Datalog dương được áp dụng.

## 8. Đệ quy, thứ tự mục tiêu và tabling trong suy diễn lùi

### Thứ tự mục tiêu con có thể ảnh hưởng đến hiệu năng

Trong Prolog, một truy vấn thường được xử lý bằng cách chọn mục tiêu con theo thứ tự từ trái sang phải và thử các mệnh đề theo thứ tự chương trình. Engine phổ biến sử dụng tìm kiếm depth-first với backtracking. Do đó, thứ tự điều kiện trong thân quy tắc có thể ảnh hưởng rất lớn đến việc tìm kiếm.

Ví dụ:

```prolog
eligible(X) :-
    member(X),
    active(X),
    annual_spending(X, Amount),
    Amount >= 10000000.
```

Nếu `member(X)` chọn được rất nhiều khách hàng, engine có thể phải kiểm tra tiếp từng người. Nếu có điều kiện chọn lọc cao và chỉ mục phù hợp, việc đặt điều kiện đó sớm có thể giảm số nhánh. Tuy nhiên, không phải lúc nào cũng có thể đổi thứ tự tùy ý: một số built-in yêu cầu biến đã được gán đủ, và các phép phủ định hoặc phép so sánh số có thể phụ thuộc vào trạng thái ràng buộc.

### Depth-first có thể đi sâu vào nhánh vô hạn

Xét quy tắc đệ quy:

```prolog
path(X, Y) :- edge(X, Y).
path(X, Z) :- path(X, Y), edge(Y, Z).
```

Trong một số cách sắp xếp quy tắc và dữ liệu có chu trình, tìm kiếm depth-first có thể tiếp tục mở rộng một nhánh vô hạn trước khi thử nhánh khác có lời giải. Việc một mục tiêu có lời giải không đảm bảo engine sẽ tìm thấy lời giải đó với mọi thứ tự mục tiêu và chiến lược tìm kiếm.

### Tabling / memoization

Tabling lưu kết quả của các mục tiêu con đã được đánh giá. Khi cùng một mục tiêu xuất hiện lại, engine có thể dùng kết quả đã lưu thay vì mở rộng đệ quy từ đầu. Với một số lớp chương trình đệ quy, tabling giúp tránh lặp vô hạn và tính toán các quan hệ theo cách gần với fixed-point evaluation.

Tabling tốn bộ nhớ để lưu mục tiêu và câu trả lời, nên không phải lúc nào cũng miễn phí. Cần hiểu giới hạn, cách xử lý dữ kiện thay đổi và tính năng cụ thể của engine.

### Negation as failure

Trong Prolog, `\+ Goal` thường được hiểu là “không chứng minh được Goal” theo chiến lược tìm kiếm hiện tại (negation as failure), chứ không phải chứng minh phủ định cổ điển trong mọi mô hình.

Ví dụ:

```prolog
eligible(X) :- member(X), \+ suspended(X).
```

Quy tắc này thường có ý nghĩa hợp lý khi `X` đã được gán cụ thể và cơ sở dữ liệu sự kiện `suspended` được xem là đầy đủ trong phạm vi. Nếu `X` còn tự do, engine có thể không trả về mọi cá thể không bị đình chỉ theo cách người viết mong đợi. Sự vắng mặt của dữ kiện chỉ có thể được hiểu là phủ định khi giả định thế giới đóng và điều kiện đánh giá được xác định.

Với quy tắc có phủ định, thứ tự mục tiêu và việc dữ kiện có đầy đủ hay không có thể ảnh hưởng đến kết quả. Đây là một lý do không thể khẳng định mọi chiến lược thực thi đều tương đương nếu chưa xác định ngữ nghĩa phủ định.

## 9. Kết hợp suy diễn tiến và suy diễn lùi

Nhiều hệ thống thực tế dùng chiến lược lai (hybrid): một phần kết luận được tính trước hoặc duy trì gia tăng, phần khác chỉ được chứng minh khi có truy vấn.

Ví dụ trong hệ thống phát hiện gian lận:

- Suy diễn tiến cập nhật các đặc trưng tài khoản, thiết bị liên quan và điểm rủi ro khi giao dịch mới đến.
- Suy diễn lùi trả lời câu hỏi “giao dịch này có cần kiểm tra thủ công không?” bằng cách truy vết các điều kiện liên quan.
- Một lớp chính sách quyết định có chặn giao dịch, yêu cầu xác minh hoặc cho phép tiếp tục.

Mô hình lai có thể giảm chi phí tính toán lặp lại và vẫn tránh tạo mọi kết luận có thể. Nhưng cần quản lý tính nhất quán giữa dữ kiện đã suy ra trước và dữ kiện mới, thời điểm cập nhật, cache kết luận và việc thu hồi kết luận cũ.

### Materialization và truy vấn theo nhu cầu

Suy diễn tiến thường tạo hoặc materialize kết luận để truy vấn sau dùng lại. Suy diễn lùi có thể tính kết luận theo nhu cầu (on-demand). Một số hệ thống lưu kết quả trung gian (memoize) để tái sử dụng giữa nhiều truy vấn.

Quyết định materialize hay tính lại phụ thuộc:

- Kết luận có được hỏi thường xuyên không?
- Dữ kiện nguồn thay đổi với tần suất nào?
- Chi phí tính kết luận so với chi phí lưu và cập nhật ra sao?
- Có thể cập nhật gia tăng hoặc phải tính lại toàn bộ?
- Kết luận có cần nhất quán tức thời với dữ kiện nguồn không?

Nếu kết luận được materialize nhưng dữ kiện nguồn thay đổi mà không cập nhật hoặc thu hồi kết luận cũ, hệ thống có thể trả lời sai dù mỗi lần suy diễn riêng lẻ đều đúng.

## 10. Đo và kiểm thử chiến lược thực thi

### Kiểm thử ngữ nghĩa trước

Tạo bộ dữ kiện nhỏ có thể kiểm tra thủ công và xác định tập kết luận mong đợi. Kiểm tra cả:

- Trường hợp có một lời giải, nhiều lời giải và không có lời giải.
- Dữ kiện trùng lặp.
- Dữ kiện bị thiếu hoặc chưa biết.
- Quan hệ đệ quy có và không có chu trình.
- Quy tắc có phủ định hoặc điều kiện không đơn điệu.
- Dữ kiện được thêm, sửa hoặc rút lại.
- Xung đột giữa các quy tắc và hành động phụ.

Nếu so sánh forward và backward chaining, hãy so sánh tập câu trả lời theo cùng ngữ nghĩa, không chỉ so sánh câu trả lời đầu tiên hoặc thứ tự hiển thị.

### Kiểm tra kết thúc và giới hạn tài nguyên

Với suy diễn tiến, kiểm tra engine có đạt điểm bất động, có sinh kết luận trùng lặp hoặc tăng không giới hạn không. Với suy diễn lùi, kiểm tra đệ quy, độ sâu, backtracking, timeout và trường hợp có lời giải nhưng bị nhánh tìm kiếm khác chiếm hết thời gian.

Không nhầm “không có lời giải” với “chưa tìm được lời giải trong giới hạn thời gian”. Engine nên phân biệt trạng thái thành công, thất bại logic và dừng do giới hạn tài nguyên.

### Đo hiệu năng theo hình dạng dữ liệu

Không chỉ đo tổng số dữ kiện. Hãy thử nhiều phân bố:

- Dữ kiện có nhiều hay ít giá trị trùng.
- Quy tắc có một hay nhiều điều kiện join.
- Vị từ có độ chọn lọc cao hay thấp.
- Đồ thị quan hệ nông hay sâu, có chu trình hay không.
- Một mục tiêu có ít hay nhiều nhánh chứng minh.
- Nhiều truy vấn lặp lại cùng mục tiêu hay nhiều mục tiêu khác nhau.

Theo dõi số lần kích hoạt quy tắc, số mục tiêu con, số lần unification, số kết luận trung gian, bộ nhớ, thời gian suy luận và số lần truy cập chỉ mục. Các số đo này giúp giải thích vì sao một chiến lược phù hợp hơn trong một workload cụ thể.

### Kiểm tra tác dụng phụ riêng biệt

Nếu engine cho phép hành động khi quy tắc kích hoạt, hãy kiểm thử:

- Một activation có thể chạy lại bao nhiêu lần?
- Khi dữ kiện bị rút lại, hành động cũ có được bù trừ không?
- Nếu hai activation cùng sửa một trạng thái, ai thắng và theo quy tắc nào?
- Retry sau timeout có lặp gửi thông báo hoặc cập nhật dữ liệu không?
- Thay đổi thứ tự agenda có làm thay đổi hành động quan sát được không?

Ưu tiên để quy tắc tạo kết luận hoặc sự kiện thuần; thực hiện side effect qua tầng điều phối có transaction, idempotency key và log kiểm toán phù hợp.

## 11. Quy trình lựa chọn chiến lược

Có thể dùng các bước sau khi thiết kế một hệ quy tắc:

### Bước 1: Xác định câu hỏi chính

Nếu hệ thống cần phản ứng với dữ kiện mới và cập nhật nhiều kết luận, bắt đầu đánh giá suy diễn tiến. Nếu ứng dụng chủ yếu hỏi một số mục tiêu cụ thể trên tập dữ kiện lớn, đánh giá suy diễn lùi.

### Bước 2: Xác định ngữ nghĩa quy tắc

Làm rõ quy tắc có đơn điệu không, có phủ định không, có cập nhật/xóa dữ kiện không, có đệ quy không và miền dữ liệu có hữu hạn không. Đây là cơ sở để xác định chiến lược nào bảo đảm tính đúng và kết thúc.

### Bước 3: Xác định yêu cầu kết quả

Ứng dụng cần một câu trả lời hay mọi câu trả lời? Có cần thứ tự, lời giải tối ưu, giải thích đường suy luận hay cập nhật gia tăng? Không mặc định câu trả lời đầu tiên là tốt nhất.

### Bước 4: Chọn chiến lược và cấu trúc dữ liệu

Xem xét agenda, chỉ mục theo vị từ, thứ tự điều kiện, memoization/tabling, materialization và khả năng cập nhật gia tăng. Với hệ thống lai, quy định ranh giới giữa kết luận tính trước và truy vấn theo nhu cầu.

### Bước 5: Kiểm thử tính đúng và khả năng dừng

Dùng bộ dữ kiện đại diện, kiểm tra nhiều nghiệm, không nghiệm, chu trình, phủ định, dữ kiện thay đổi và timeout. Nếu có hai engine hoặc hai chế độ, so sánh tập kết luận theo hợp đồng.

### Bước 6: Đo workload thực tế

Đo số kết luận trung gian, số activation, nhánh tìm kiếm, bộ nhớ và độ trễ. Thay đổi chiến lược hoặc thứ tự điều kiện dựa trên số liệu và xác nhận không làm đổi ngữ nghĩa.

### Bước 7: Tách suy luận khỏi hành động

Đưa side effect ra khỏi phần suy luận thuần khi có thể. Nếu cần hành động theo quy tắc, định nghĩa rõ ưu tiên, tính idempotent, transaction, retry và bù trừ.

## 12. Những hiểu lầm thường gặp

**“Suy diễn tiến và suy diễn lùi là hai loại logic khác nhau.”** Không đúng. Chúng là hai chiến lược thực thi có thể áp dụng trên cùng một tập quy tắc với ngữ nghĩa phù hợp.

**“Suy diễn tiến luôn tính mọi kết luận có thể.”** Không nhất thiết. Engine có thể giới hạn miền dữ liệu, chỉ xử lý phần dữ kiện thay đổi hoặc dừng theo mục tiêu/chính sách cụ thể.

**“Suy diễn lùi luôn nhanh hơn vì chỉ xử lý mục tiêu.”** Không đúng. Mục tiêu có thể mở ra nhiều nhánh, lặp đệ quy hoặc yêu cầu tìm kiếm rất sâu. Một kết luận được tính trước có thể rẻ hơn khi nhiều truy vấn cùng hỏi.

**“Nếu hai chiến lược dùng cùng quy tắc thì thứ tự câu trả lời phải giống nhau.”** Không đúng. Tập lời giải có thể giống nhưng thứ tự khám phá và lời giải đầu tiên có thể khác.

**“Không chứng minh được một mệnh đề nghĩa là mệnh đề đó sai.”** Chỉ đúng dưới những giả định và ngữ nghĩa nhất định. Với dữ kiện chưa đầy đủ hoặc timeout, kết quả có thể chỉ là chưa chứng minh được.

**“Chu trình trong quy tắc luôn là lỗi.”** Không đúng. Đệ quy và fixed-point evaluation có thể xử lý chu trình có chủ đích; điều cần thiết là ngữ nghĩa dừng và khử trùng lặp phù hợp.

**“Priority trong agenda giải quyết mọi mâu thuẫn.”** Không đúng. Priority chỉ điều khiển thứ tự activation; mâu thuẫn nghiệp vụ cần được đặc tả và kiểm tra riêng.

**“Có thể gửi email hoặc cập nhật tài khoản trực tiếp trong mọi quy tắc.”** Không nên nếu không kiểm soát số lần kích hoạt, retry và thứ tự. Tách suy luận thuần khỏi side effect giúp hành vi dễ dự đoán và kiểm thử hơn.

## 13. Tự kiểm tra mức độ hiểu

1. Suy diễn tiến bắt đầu từ đâu và khi nào nó tạo ra kết luận mới?
2. Suy diễn lùi biến một mục tiêu thành các mục tiêu con như thế nào?
3. Với một hệ quy tắc phân loại khách hàng, trường hợp nào nên tính trước kết luận và trường hợp nào nên truy vấn theo nhu cầu?
4. Vì sao cùng tập quy tắc có thể cho cùng tập lời giải nhưng thứ tự trả lời khác nhau?
5. Điểm bất động là gì? Điều kiện nào giúp một hệ Datalog dương trên miền hữu hạn kết thúc?
6. Vì sao depth-first search có thể không tìm thấy lời giải dù lời giải tồn tại?
7. Tabling giúp gì cho quy tắc đệ quy và phải trả chi phí nào?
8. Vì sao negation as failure cần chú ý đến dữ kiện đầy đủ và thứ tự mục tiêu?
9. Nếu một rule engine gửi thông báo trong lúc kích hoạt quy tắc, cần kiểm soát retry và activation như thế nào?

Suy diễn tiến và suy diễn lùi cung cấp hai góc nhìn về cùng một nhiệm vụ suy luận: một bên lan truyền từ dữ kiện, bên kia truy ngược từ mục tiêu. Chọn chiến lược phù hợp giúp giảm công việc dư thừa và cải thiện khả năng phản hồi, nhưng chỉ bảo đảm kết quả đúng khi ngữ nghĩa quy tắc, điều kiện dừng, thứ tự quan sát được và tác dụng phụ được xác định rõ.
