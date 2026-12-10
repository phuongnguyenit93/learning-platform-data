# Điều kiện đơn và quyết định gồm nhiều điều kiện

Trong **VALIDATION_TESTING_TEST_DESIGN**, một quyết định nghiệp vụ thường được xác định bởi một hoặc nhiều điều kiện. Ví dụ, người dùng chỉ được tải hóa đơn khi tài khoản đang hoạt động, người dùng là chủ đơn hàng hoặc có quyền kế toán, và tài khoản không bị khóa. Nếu chỉ kiểm tra từng điều kiện riêng lẻ mà không xem xét cách chúng kết hợp, test có thể bỏ sót lỗi logic khiến hệ thống cho phép hoặc từ chối sai.

Điều kiện đơn (simple condition) là một biểu thức Boolean có kết quả đúng hoặc sai. Quyết định gồm nhiều điều kiện (compound decision) kết hợp nhiều điều kiện đơn bằng các toán tử logic như AND, OR và NOT. Thiết kế test cần xác định từng điều kiện, cách kết hợp, thứ tự ưu tiên và kết quả mong đợi cho các tổ hợp quan trọng.

Sau bài học, người học có thể:

- Phân biệt điều kiện đơn, điều kiện nguyên tử và quyết định phức hợp.
- Đọc và diễn giải các toán tử AND, OR, NOT và các biểu thức điều kiện.
- Dùng bảng chân trị để kiểm tra các tổ hợp Boolean.
- Chuyển câu chữ nghiệp vụ thành biểu thức logic có ngoặc rõ ràng.
- Thiết kế test cho từng điều kiện và cho kết quả của toàn quyết định.
- Phân biệt condition coverage, decision coverage, condition/decision coverage và MC/DC.
- Kết hợp kiểm thử logic với phân lớp tương đương, giá trị biên và bảng quyết định.
- Nhận diện điều kiện thiếu, mơ hồ, bị phủ định sai hoặc có giá trị chưa xác định.

## 1. Điều kiện đơn và quyết định phức hợp

Một điều kiện là biểu thức có thể được đánh giá thành đúng hoặc sai trong một ngữ cảnh xác định. Điều kiện thường được xây dựng từ dữ liệu, phép so sánh hoặc trạng thái:

- Số lượng lớn hơn 0.
- Tài khoản đang hoạt động.
- Giao dịch đã được thanh toán.
- Ngày hết hạn lớn hơn hoặc bằng ngày hiện tại.
- Người dùng có quyền phê duyệt.

Ví dụ:

~~~text
quantity > 0
accountStatus = ACTIVE
paymentStatus = CAPTURED
~~~

Mỗi biểu thức trên là một điều kiện đơn trong phạm vi quy tắc tương ứng. Khi nhiều điều kiện được kết hợp, ta có quyết định phức hợp:

~~~text
quantity > 0 AND accountStatus = ACTIVE
~~~

Quyết định trả về đúng chỉ khi cả số lượng hợp lệ và tài khoản đang hoạt động.

### Điều kiện nguyên tử và điều kiện đơn

Trong thiết kế test, có thể dùng “điều kiện nguyên tử” để chỉ một thành phần Boolean nhỏ nhất được xem xét độc lập trong biểu thức. Ví dụ:

~~~text
amount >= 500000 AND memberLevel = GOLD
~~~

Hai điều kiện nguyên tử là:

- C1: amount lớn hơn hoặc bằng 500.000.
- C2: memberLevel bằng GOLD.

Mỗi điều kiện nguyên tử có thể được đánh giá độc lập là đúng hoặc sai. Một điều kiện đơn đôi khi chứa nhiều chi tiết dữ liệu, chẳng hạn phép so sánh một trường với ngưỡng; điều quan trọng là xác định đúng các thành phần Boolean có thể làm thay đổi quyết định.

### Quyết định (decision)

Quyết định là biểu thức Boolean cuối cùng được dùng để chọn hành động hoặc nhánh xử lý. Ví dụ:

~~~text
CAN_REFUND = paymentCaptured AND refundWindowOpen AND hasRefundPermission
~~~

Nếu quyết định đúng, hệ thống cho phép yêu cầu hoàn tiền. Nếu sai, hệ thống từ chối hoặc đi theo nhánh khác theo chính sách.

Không nên gọi từng điều kiện đầu vào là kết quả quyết định. Cần phân biệt:

- Điều kiện: một yếu tố được đánh giá.
- Quyết định: kết quả kết hợp của các điều kiện.
- Hành động: việc hệ thống thực hiện dựa trên kết quả quyết định.

## 2. Các toán tử logic cơ bản

Toán tử logic xác định cách các điều kiện được kết hợp. Cần hiểu chính xác bảng chân trị trước khi chuyển yêu cầu thành test.

### AND — tất cả điều kiện đều đúng

Biểu thức A AND B chỉ đúng khi cả A và B đều đúng.

| A | B | A AND B |
|---|---|---|
| Sai | Sai | Sai |
| Sai | Đúng | Sai |
| Đúng | Sai | Sai |
| Đúng | Đúng | Đúng |

Ví dụ, yêu cầu hoàn tiền chỉ được chấp nhận khi giao dịch đã thu tiền **và** còn trong thời hạn:

~~~text
ALLOW_REFUND = paymentCaptured AND refundWindowOpen
~~~

Chỉ cần một điều kiện sai, quyết định cuối cùng là sai.

### OR — ít nhất một điều kiện đúng

Biểu thức A OR B đúng khi ít nhất một trong hai điều kiện đúng. OR thông thường là OR bao hàm: cả A và B cùng đúng thì kết quả vẫn đúng.

| A | B | A OR B |
|---|---|---|
| Sai | Sai | Sai |
| Sai | Đúng | Đúng |
| Đúng | Sai | Đúng |
| Đúng | Đúng | Đúng |

Ví dụ, người dùng có thể được phép xem báo cáo nếu là quản trị viên **hoặc** chủ sở hữu báo cáo:

~~~text
CAN_VIEW = isAdmin OR isOwner
~~~

Nếu người dùng vừa là quản trị viên vừa là chủ sở hữu, quyết định vẫn đúng.

### NOT — phủ định một điều kiện

NOT đảo giá trị đúng/sai của một điều kiện:

| A | NOT A |
|---|---|
| Sai | Đúng |
| Đúng | Sai |

Ví dụ:

~~~text
CAN_LOGIN = credentialsValid AND NOT accountLocked
~~~

Tài khoản bị khóa sẽ làm NOT accountLocked trở thành sai và quyết định đăng nhập không được chấp nhận.

### XOR — chính xác một điều kiện đúng

XOR (exclusive OR) đúng khi chỉ một trong hai điều kiện đúng:

| A | B | A XOR B |
|---|---|---|
| Sai | Sai | Sai |
| Sai | Đúng | Đúng |
| Đúng | Sai | Đúng |
| Đúng | Đúng | Sai |

Chỉ dùng XOR khi quy tắc nghiệp vụ thực sự yêu cầu “chính xác một”. Câu “A hoặc B” thường được hiểu là OR bao hàm, không tự động có nghĩa XOR.

Ví dụ, một biểu mẫu có thể yêu cầu người dùng chọn đúng một trong hai cách nhận hàng. Nếu chọn cả hai hoặc không chọn cách nào đều bị từ chối, quy tắc có thể được mô tả bằng XOR.

### Kéo theo (implication)

Quy tắc “nếu A thì phải có B” có thể biểu diễn:

~~~text
A => B
~~~

Biểu thức này tương đương với:

~~~text
NOT A OR B
~~~

Bảng chân trị:

| A | B | A => B |
|---|---|---|
| Sai | Sai | Đúng |
| Sai | Đúng | Đúng |
| Đúng | Sai | Sai |
| Đúng | Đúng | Đúng |

Ví dụ, nếu loại khách hàng là doanh nghiệp thì mã số thuế phải được cung cấp:

~~~text
customerType = BUSINESS => taxIdPresent
~~~

Khi khách hàng là cá nhân, điều kiện này không yêu cầu taxId. Khi khách hàng là doanh nghiệp nhưng thiếu taxId, quy tắc bị vi phạm.

## 3. Kết hợp nhiều điều kiện và dùng ngoặc

Quyết định phức hợp có thể chứa nhiều toán tử. Ngoặc xác định nhóm điều kiện được đánh giá cùng nhau và giúp tránh hiểu nhầm.

Ví dụ:

~~~text
CAN_DOWNLOAD =
    accountActive
    AND (isOrderOwner OR hasBillingPermission)
    AND NOT accountLocked
~~~

Diễn giải:

1. Tài khoản phải đang hoạt động.
2. Người dùng phải là chủ đơn hàng hoặc có quyền kế toán.
3. Tài khoản không được bị khóa.

Ba yêu cầu đều phải được thỏa mãn. Trong nhóm giữa, chỉ cần một trong hai điều kiện quyền đúng.

### Thứ tự ưu tiên toán tử

Trong nhiều ngôn ngữ lập trình và biểu thức logic thông dụng, thứ tự ưu tiên thường là:

1. NOT.
2. AND.
3. OR.

Tuy nhiên, tài liệu yêu cầu và công cụ có thể dùng cú pháp khác. Khi viết test, nên dùng ngoặc tường minh thay vì dựa vào việc người đọc nhớ thứ tự ưu tiên.

Hai biểu thức sau có thể cho kết quả khác nhau:

~~~text
A OR (B AND C)
(A OR B) AND C
~~~

Với A = Đúng, B = Sai, C = Sai:

- A OR (B AND C) = Đúng.
- (A OR B) AND C = Sai.

Nếu yêu cầu không xác định nhóm điều kiện, cần làm rõ trước khi chốt expected result.

### Luật De Morgan

Khi phủ định một nhóm điều kiện, cần đổi toán tử:

~~~text
NOT (A AND B) = (NOT A) OR (NOT B)
NOT (A OR B) = (NOT A) AND (NOT B)
~~~

Ví dụ:

~~~text
NOT (isAdmin OR isOwner)
~~~

tương đương:

~~~text
NOT isAdmin AND NOT isOwner
~~~

Nghĩa là người dùng vừa không phải quản trị viên, vừa không phải chủ sở hữu. Chỉ phủ định một trong hai điều kiện sẽ làm thay đổi logic.

## 4. Chuyển yêu cầu nghiệp vụ thành biểu thức logic

Không nên viết biểu thức trước khi xác định chính xác ý nghĩa câu chữ. Hãy tách yêu cầu thành điều kiện có thể kiểm chứng.

### Bước 1: Xác định hành động được quyết định

Ví dụ: hệ thống quyết định có cho phép tải hóa đơn hay không.

### Bước 2: Tách các điều kiện nguyên tử

Từ yêu cầu:

“Người dùng chỉ được tải hóa đơn nếu tài khoản đang hoạt động, người dùng là chủ đơn hoặc có quyền kế toán, và tài khoản không bị khóa.”

Tách thành:

- C1: Tài khoản đang hoạt động?
- C2: Người dùng là chủ đơn?
- C3: Người dùng có quyền kế toán?
- C4: Tài khoản bị khóa?

### Bước 3: Xác định toán tử và nhóm điều kiện

Biểu thức:

~~~text
ALLOW_DOWNLOAD = C1 AND (C2 OR C3) AND NOT C4
~~~

### Bước 4: Xác định nguồn dữ liệu cho từng điều kiện

| Condition ID | Điều kiện | Nguồn dữ liệu hoặc cách xác định |
|---|---|---|
| C1 | Tài khoản đang hoạt động | Trạng thái tài khoản |
| C2 | Người dùng là chủ đơn | Quan hệ userId với order.customerId |
| C3 | Có quyền kế toán | Quyền hoặc vai trò được cấp |
| C4 | Tài khoản bị khóa | Cờ hoặc trạng thái khóa |

Nguồn dữ liệu cần rõ để test có thể chuẩn bị trạng thái ban đầu và quan sát kết quả.

### Bước 5: Xác định kết quả và hành động

- Nếu ALLOW_DOWNLOAD đúng: cho phép tải đúng hóa đơn của đơn hàng.
- Nếu ALLOW_DOWNLOAD sai: từ chối theo hợp đồng.
- Khi từ chối: không tiết lộ dữ liệu hóa đơn và không ghi nhận lượt tải thành công.

Nếu các điều kiện sai có lý do hoặc mã lỗi khác nhau, cần thêm quy tắc quyết định hoặc bảng quyết định để mô tả thứ tự và nội dung phản hồi.

### Bước 6: Xác nhận câu chữ chưa rõ

Các từ như “và”, “hoặc”, “trừ khi”, “chỉ khi”, “ít nhất một” và “chính xác một” có ý nghĩa logic khác nhau. Ví dụ:

- “A và B” thường tương ứng AND.
- “A hoặc B” thường là OR bao hàm.
- “Chính xác một trong A và B” tương ứng XOR.
- “Chỉ khi A” thường mô tả A là điều kiện cần; cần xác định có phải điều kiện đủ hay không.
- “Nếu A thì B” tương ứng A kéo theo B.

Không chuyển câu chữ tự động nếu ngữ cảnh nghiệp vụ có thể mang ý nghĩa khác. Xác nhận với chủ sở hữu yêu cầu khi cần.

## 5. Bảng chân trị cho quyết định gồm nhiều điều kiện

Bảng chân trị liệt kê các tổ hợp đúng/sai của điều kiện nguyên tử và kết quả quyết định. Đây là công cụ hữu ích để kiểm tra biểu thức có được diễn giải nhất quán hay không.

Xét biểu thức:

~~~text
D = A AND (B OR C)
~~~

Trong đó:

- A: Tài khoản đang hoạt động.
- B: Người dùng là chủ sở hữu.
- C: Người dùng có quyền được ủy quyền.
- D: Cho phép thực hiện hành động.

### Bảng chân trị đầy đủ

| A | B | C | B OR C | D = A AND (B OR C) |
|---|---|---|---|---|
| Sai | Sai | Sai | Sai | Sai |
| Sai | Sai | Đúng | Đúng | Sai |
| Sai | Đúng | Sai | Đúng | Sai |
| Sai | Đúng | Đúng | Đúng | Sai |
| Đúng | Sai | Sai | Sai | Sai |
| Đúng | Sai | Đúng | Đúng | Đúng |
| Đúng | Đúng | Sai | Đúng | Đúng |
| Đúng | Đúng | Đúng | Đúng | Đúng |

Bảng có \(2^3 = 8\) tổ hợp vì có ba điều kiện Boolean độc lập. Kết quả đúng chỉ xuất hiện khi A đúng và ít nhất một trong B hoặc C đúng.

### Đọc bảng để phát hiện lỗi logic

Nếu implementation cho phép khi A sai nhưng B đúng, có thể điều kiện A bị bỏ qua. Nếu implementation từ chối khi A đúng, B sai, C đúng, có thể OR bị viết nhầm thành AND hoặc điều kiện C không được xét.

Bảng chân trị cũng giúp xác định các trường hợp tương đương về kết quả. Tuy nhiên, các tổ hợp có cùng kết quả vẫn có thể cần test riêng để bao phủ từng điều kiện nguyên tử.

### Khi số điều kiện tăng

Với n điều kiện Boolean, bảng đầy đủ có \(2^n\) hàng. Khi có 8 điều kiện sẽ có 256 tổ hợp; với 12 điều kiện là 4.096 tổ hợp. Không nhất thiết phải chạy mọi hàng nếu mục tiêu và rủi ro cho phép dùng tiêu chí bao phủ khác.

Trước khi giảm số tổ hợp, hãy xác định:

- Điều kiện nào độc lập và điều kiện nào phụ thuộc?
- Có tổ hợp không thể xảy ra không?
- Có điều kiện nào không ảnh hưởng trong một nhánh?
- Rủi ro nào đòi hỏi kiểm tra toàn bộ hoặc kiểm tra chuyên biệt?

## 6. Thiết kế test cho điều kiện đơn và quyết định phức hợp

Một bộ test logic cần chứng minh cả điều kiện thành phần lẫn quyết định cuối. Có một số mức bao phủ thường dùng.

### Condition coverage — bao phủ điều kiện

Mỗi điều kiện nguyên tử phải nhận giá trị Đúng ít nhất một lần và Sai ít nhất một lần trong bộ test.

Với D = A AND (B OR C), cần bảo đảm A, B và C đều được quan sát ở cả hai giá trị.

Condition coverage không tự bảo đảm quyết định D đã nhận cả Đúng và Sai. Ví dụ, một bộ test có thể làm từng điều kiện thay đổi nhưng do cách kết hợp, kết quả quyết định vẫn chỉ là Sai.

### Decision coverage — bao phủ quyết định

Quyết định tổng thể phải nhận cả hai kết quả:

- Đúng: nhánh cho phép hoặc hành động được thực hiện.
- Sai: nhánh từ chối hoặc hành động không được thực hiện.

Decision coverage xác minh cả hai nhánh kết quả, nhưng không chứng minh từng điều kiện nguyên tử có ảnh hưởng tới quyết định.

### Condition/decision coverage

Condition/decision coverage kết hợp hai yêu cầu:

- Mỗi điều kiện nguyên tử được quan sát ở cả Đúng và Sai.
- Quyết định tổng thể được quan sát ở cả Đúng và Sai.

Đây là mức bao phủ hữu ích cho nhiều quy tắc nghiệp vụ. Tuy nhiên, với biểu thức phức tạp, nó vẫn có thể chưa chứng minh mỗi điều kiện độc lập làm thay đổi quyết định.

### MC/DC — Modified Condition/Decision Coverage

MC/DC yêu cầu chứng minh mỗi điều kiện nguyên tử có thể độc lập làm thay đổi kết quả quyết định, trong khi các điều kiện còn lại được giữ phù hợp để cô lập ảnh hưởng.

Với:

~~~text
D = A AND (B OR C)
~~~

Có thể dùng bốn tổ hợp sau:

| Test | A | B | C | D | Điều kiện được chứng minh |
|---|---|---|---|---|---|
| T1 | Đúng | Đúng | Sai | Đúng | Điểm nền |
| T2 | Sai | Đúng | Sai | Sai | A thay đổi độc lập so với T1 |
| T3 | Đúng | Sai | Sai | Sai | B thay đổi độc lập so với T1 |
| T4 | Đúng | Sai | Đúng | Đúng | C thay đổi độc lập so với T3 |

Các cặp chứng minh:

- A: T1 và T2; B, C giữ nguyên, đổi A làm D đổi.
- B: T1 và T3; A, C giữ nguyên, đổi B làm D đổi.
- C: T3 và T4; A, B giữ nguyên, đổi C làm D đổi.

Bốn test này cũng làm mỗi điều kiện nhận cả Đúng và Sai, đồng thời D có cả Đúng và Sai. Chúng bao phủ các ảnh hưởng độc lập của từng điều kiện trong biểu thức minh họa mà không cần chạy đủ tám tổ hợp.

MC/DC thường được dùng khi rủi ro hoặc tiêu chuẩn ngành yêu cầu mức kiểm chứng logic cao. Không phải mọi dự án đều cần MC/DC; lựa chọn mức bao phủ phải dựa trên hậu quả nếu quyết định sai, yêu cầu hợp đồng và tiêu chuẩn áp dụng.

## 7. Ví dụ thực hành: quyết định quyền tải hóa đơn

Giả sử chính sách:

- Tài khoản phải đang hoạt động.
- Người dùng phải là chủ đơn hoặc có quyền kế toán.
- Tài khoản không được bị khóa.

Biểu thức:

~~~text
ALLOW_DOWNLOAD = ACTIVE AND (OWNER OR BILLING_PERMISSION) AND NOT LOCKED
~~~

### Bộ test đại diện theo logic

| Test ID | ACTIVE | OWNER | BILLING_PERMISSION | LOCKED | Expected |
|---|---|---|---|---|---|
| TC-LOG-01 | Đúng | Đúng | Sai | Sai | Cho phép tải hóa đơn |
| TC-LOG-02 | Sai | Đúng | Sai | Sai | Từ chối vì tài khoản không hoạt động |
| TC-LOG-03 | Đúng | Sai | Đúng | Sai | Cho phép do có quyền kế toán |
| TC-LOG-04 | Đúng | Sai | Sai | Sai | Từ chối vì không phải chủ đơn và không có quyền |
| TC-LOG-05 | Đúng | Đúng | Sai | Đúng | Từ chối vì tài khoản bị khóa |
| TC-LOG-06 | Đúng | Đúng | Đúng | Sai | Cho phép; cả hai điều kiện quyền cùng đúng vẫn thỏa OR |

Các trường hợp trên bao phủ các nhánh nghiệp vụ quan trọng. Nếu cần MC/DC cho cả bốn điều kiện, phải chọn thêm các cặp test giữ các điều kiện còn lại phù hợp để chứng minh độc lập từng điều kiện. Không kết luận MC/DC chỉ từ việc bảng có cả Đúng và Sai.

### Expected result cần kiểm tra những gì?

Khi được phép:

- Người dùng nhận đúng hóa đơn thuộc đơn hàng được phép truy cập.
- Tệp hoặc dữ liệu trả về có định danh đơn hàng phù hợp.
- Không trả dữ liệu của đơn khác.

Khi bị từ chối:

- Hành động tải bị chặn theo hợp đồng.
- Không trả nội dung hóa đơn.
- Không ghi nhận lượt tải thành công.
- Trạng thái đơn và dữ liệu hóa đơn không bị thay đổi.

Nếu hệ thống trả cùng một thông báo cho nhiều lý do từ chối vì bảo mật, test vẫn có thể kiểm tra từng điều kiện bằng cách quan sát kết quả và dữ liệu nội bộ phù hợp. Không yêu cầu thông báo công khai tiết lộ quyền hoặc trạng thái nhạy cảm nếu chính sách không cho phép.

## 8. Kết hợp điều kiện logic với giá trị biên

Điều kiện Boolean thường được tạo từ phép so sánh số, ngày hoặc chuỗi. Khi đó, cần kiểm thử cả logic kết hợp và giá trị làm điều kiện chuyển từ Sai sang Đúng.

Ví dụ, ưu đãi áp dụng khi:

~~~text
ELIGIBLE = subtotal >= 500000 AND memberLevel = GOLD
~~~

Hai điều kiện:

- C1: subtotal lớn hơn hoặc bằng 500.000 VND.
- C2: memberLevel bằng GOLD.

Test cần kiểm tra:

| Test ID | subtotal | memberLevel | C1 | C2 | Expected |
|---|---:|---|---|---|---|
| TC-BOUND-LOG-01 | 499.999 | GOLD | Sai | Đúng | Không đủ điều kiện |
| TC-BOUND-LOG-02 | 500.000 | GOLD | Đúng | Đúng | Đủ điều kiện |
| TC-BOUND-LOG-03 | 500.001 | GOLD | Đúng | Đúng | Đủ điều kiện |
| TC-BOUND-LOG-04 | 500.000 | SILVER | Đúng | Sai | Không đủ điều kiện |

Ba giá trị 499.999, 500.000 và 500.001 kiểm tra ngay dưới, đúng tại và ngay trên ngưỡng. Các test cũng xác minh điều kiện thành viên độc lập.

Nếu chính sách có thêm mã ưu đãi hoặc loại sản phẩm, biểu thức có thể trở thành quyết định phức hợp. Hãy dùng bảng chân trị hoặc bảng quyết định để kiểm tra tương tác, đồng thời giữ test biên cho từng điều kiện số.

## 9. Điều kiện có giá trị thiếu, null hoặc chưa xác định

Trong mô hình Boolean cơ bản, mỗi điều kiện chỉ có Đúng hoặc Sai. Nhưng dữ liệu thực tế có thể thiếu, null hoặc không xác định.

Ví dụ:

- Không có trạng thái tài khoản.
- Quyền người dùng chưa được tải.
- Trường xác minh danh tính có giá trị null.
- Cơ sở dữ liệu trả về UNKNOWN khi so sánh với NULL.

Không tự coi các trường hợp này là Sai nếu hợp đồng chưa quy định. Trong SQL, phép so sánh với NULL thường cho kết quả UNKNOWN theo logic ba giá trị, không phải TRUE hoặc FALSE. Các ngôn ngữ và framework khác có thể xử lý null khác nhau.

### Xác định cách xử lý giá trị chưa biết

Với mỗi điều kiện có thể thiếu hoặc chưa tải, xác định:

- Hệ thống chờ dữ liệu?
- Từ chối theo nguyên tắc fail closed?
- Dùng giá trị mặc định đã công bố?
- Trả lỗi dữ liệu không đầy đủ?
- Đánh giá lại khi dữ liệu đến?

Với quyền truy cập và hành động nhạy cảm, chính sách thường cần xác định rõ cách từ chối an toàn khi không thể xác minh điều kiện. Tuy nhiên, expected cụ thể vẫn phải căn cứ vào yêu cầu của hệ thống.

### Test riêng cho trạng thái chưa xác định

| Test ID | Điều kiện | Giá trị | Mục tiêu |
|---|---|---|---|
| TC-UNKNOWN-01 | accountActive | Thiếu | Xác minh xử lý khi trạng thái tài khoản chưa có |
| TC-UNKNOWN-02 | hasPermission | null/chưa tải | Xác minh không cấp quyền ngoài hợp đồng |
| TC-UNKNOWN-03 | paymentStatus | Không xác định | Xác minh không suy ra đã thanh toán |

Nếu hệ thống có ba giá trị logic, cần mô hình hóa riêng và xây dựng expected cho UNKNOWN. Không ép mọi giá trị thành Boolean trước khi hiểu quy tắc.

## 10. Đánh giá điều kiện ngắn mạch và thứ tự đánh giá

Một số ngôn ngữ sử dụng short-circuit evaluation:

- Với AND, nếu vế trái đã Sai thì vế phải có thể không được đánh giá.
- Với OR, nếu vế trái đã Đúng thì vế phải có thể không được đánh giá.

Ví dụ:

~~~text
accountExists AND account.hasPermission
~~~

Nếu accountExists là Sai, ngôn ngữ có short-circuit có thể không truy cập account.hasPermission.

### Khi nào thứ tự đánh giá quan trọng?

- Vế phải có thể gây lỗi nếu vế trái chưa được thỏa mãn.
- Điều kiện có lời gọi dịch vụ, truy vấn hoặc tác động phụ.
- Yêu cầu quy định thứ tự kiểm tra và thứ tự lỗi.
- Hiệu năng phụ thuộc vào việc đánh giá điều kiện tốn kém.

### Điều cần lưu ý khi thiết kế test

Ở mức kiểm thử nghiệp vụ, tập trung vào kết quả quyết định và tác động quan sát được. Nếu thứ tự đánh giá là một yêu cầu kỹ thuật, cần test riêng bằng log, spy, mock hoặc bằng chứng phù hợp.

Không đặt hành động có tác động phụ vào một điều kiện Boolean nếu có thể tránh. Việc một biểu thức không đánh giá vế phải không nên là cơ chế duy nhất bảo vệ dữ liệu hoặc quyền. Các kiểm tra bảo mật và toàn vẹn quan trọng cần được thực hiện rõ ràng ở ranh giới thích hợp.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Nhầm điều kiện với hành động | Biểu thức và expected không rõ | Tách condition, decision và action |
| Dùng OR khi nghiệp vụ cần AND | Cho phép khi chỉ một điều kiện đúng | Viết bảng chân trị và kiểm tra từng tổ hợp |
| Dùng AND khi nghiệp vụ cần OR | Từ chối trường hợp hợp lệ | Xác nhận ý nghĩa “hoặc” bao hàm hay loại trừ |
| Dùng XOR cho câu “A hoặc B” | Loại trường hợp cả A và B cùng đúng dù chính sách cho phép | Chỉ dùng XOR khi yêu cầu nói chính xác một |
| Thiếu ngoặc | Biểu thức bị hiểu theo thứ tự ưu tiên ngoài ý muốn | Viết ngoặc tường minh |
| Phủ định sai nhóm điều kiện | Điều kiện từ chối hoặc cho phép bị đảo | Áp dụng đúng luật De Morgan |
| Chỉ kiểm tra quyết định cuối | Có thể bỏ sót một điều kiện không được đánh giá | Bổ sung condition coverage hoặc MC/DC theo rủi ro |
| Chỉ kiểm tra từng điều kiện riêng | Bỏ sót lỗi kết hợp | Kiểm tra decision coverage và các tổ hợp quan trọng |
| Coi null là false | Kết quả sai khi dữ liệu chưa xác định | Mô hình hóa missing/null/unknown riêng |
| Kết luận MC/DC từ condition coverage | Không chứng minh từng điều kiện độc lập làm đổi quyết định | Tạo cặp test giữ các điều kiện khác cố định |
| Bỏ qua giá trị biên bên trong điều kiện | Bỏ sót lỗi tại ngưỡng | Kết hợp phân lớp và boundary value analysis |

## 12. Mẫu ghi nhận điều kiện và test

### Mẫu đặc tả quyết định

| Trường | Nội dung |
|---|---|
| Decision ID | Mã quyết định |
| Hành động được quyết định | Hành động cho phép, từ chối hoặc nhánh xử lý |
| Condition ID | Mã từng điều kiện nguyên tử |
| Biểu thức | Công thức logic có ngoặc |
| Nguồn dữ liệu | Trường, trạng thái hoặc dịch vụ cung cấp điều kiện |
| Giá trị có thể có | Đúng/Sai hoặc thêm Unknown nếu cần |
| Hành động khi Đúng | Kết quả của quyết định đúng |
| Hành động khi Sai | Kết quả của quyết định sai |
| Yêu cầu nguồn | Requirement ID và Rule ID |
| Rủi ro | Hậu quả nếu quyết định sai |

### Mẫu test case

~~~text
Test ID:
Tên:
Decision ID:
Mục tiêu:
Requirement / Rule / Risk ID:

Biểu thức:

Điều kiện đầu vào:
- C1:
- C2:
- C3:

Trạng thái ban đầu:
Dữ liệu:
Thao tác:
1.
2.

Expected result:
- Giá trị từng điều kiện:
- Kết quả quyết định:
- Hành động hệ thống:
- Trạng thái/dữ liệu sau thao tác:
- Tác động không được xảy ra:

Mức bao phủ:
- Condition / Decision / Condition-Decision / MC/DC

Bằng chứng:
~~~

### Ma trận bao phủ

| Decision ID | Condition ID | Test ID | Điều kiện Đúng | Điều kiện Sai | Decision Đúng | Decision Sai |
|---|---|---|---|---|---|---|
| DEC-DOWNLOAD-01 | C1: ACTIVE | TC-LOG-01, TC-LOG-02 | Có | Có | Có | Có |
| DEC-DOWNLOAD-01 | C2: OWNER | TC-LOG-01, TC-LOG-04 | Có | Có | Có | Có |
| DEC-DOWNLOAD-01 | C3: BILLING_PERMISSION | TC-LOG-03, TC-LOG-04 | Có | Có | Có | Có |
| DEC-DOWNLOAD-01 | C4: LOCKED | TC-LOG-01, TC-LOG-05 | Có | Có | Có | Có |

Ma trận này là ví dụ condition/decision coverage ở mức tập test minh họa; để tuyên bố MC/DC, cần ghi rõ các cặp test độc lập cho từng điều kiện như phần trước.

## 13. Chọn mức bao phủ theo rủi ro

Không phải mọi quyết định đều cần cùng một mức bao phủ. Chọn mức dựa trên hậu quả nếu logic sai, độ phức tạp biểu thức, tần suất sử dụng và yêu cầu ngành.

- **Rủi ro thấp:** kiểm tra kết quả đúng/sai của quyết định và các điều kiện chính.
- **Rủi ro trung bình:** condition/decision coverage, bảng chân trị cho các tổ hợp quan trọng và giá trị biên.
- **Rủi ro cao:** cân nhắc MC/DC, kiểm tra điều kiện chưa xác định, tổ hợp lỗi, thứ tự ưu tiên và bằng chứng độc lập.

Ví dụ, một điều kiện hiển thị nhãn giao diện có thể chỉ cần decision coverage. Một quyết định cấp quyền, chuyển tiền hoặc phê duyệt có thể cần kiểm tra sâu hơn vì một điều kiện bị bỏ qua có thể dẫn đến truy cập hoặc giao dịch trái phép.

Mức bao phủ cao không thay thế chất lượng yêu cầu. Nếu biểu thức được xây dựng từ một quy tắc sai hoặc thiếu, test có thể bao phủ đầy đủ biểu thức nhưng vẫn xác minh sai hành vi. Luôn truy vết về nguồn yêu cầu đã được xác nhận.

## 14. Quy trình thiết kế test cho quyết định logic

1. **Xác định quyết định:** ghi hành động hoặc nhánh mà hệ thống phải chọn.
2. **Tách điều kiện:** xác định các điều kiện nguyên tử và nguồn dữ liệu.
3. **Diễn giải từ ngữ:** làm rõ AND, OR bao hàm, XOR, phủ định và điều kiện kéo theo.
4. **Viết biểu thức:** dùng ngoặc để thể hiện nhóm và thứ tự rõ ràng.
5. **Lập bảng chân trị:** kiểm tra logic của biểu thức với các tổ hợp Boolean.
6. **Xác định trạng thái chưa biết:** xử lý missing, null hoặc dữ liệu chưa tải nếu có.
7. **Chọn mức bao phủ:** condition, decision, condition/decision hoặc MC/DC theo rủi ro.
8. **Chọn dữ liệu:** tạo giá trị đại diện và biên cho các điều kiện số, ngày hoặc phân loại.
9. **Viết test case:** ghi tiền điều kiện, dữ liệu, thao tác, expected và tác động phụ.
10. **Truy vết và review:** liên kết Condition ID, Decision ID, Requirement ID và Risk ID; xác nhận không có giả định chưa duyệt.

## 15. Checklist trước khi hoàn tất

- [ ] Hành động được quyết định được nêu rõ.
- [ ] Mỗi điều kiện nguyên tử có định nghĩa và nguồn dữ liệu.
- [ ] Điều kiện đơn và quyết định phức hợp được phân biệt.
- [ ] AND, OR, NOT, XOR hoặc implication được dùng đúng ý nghĩa.
- [ ] Ngoặc được dùng để làm rõ nhóm và thứ tự ưu tiên.
- [ ] Các từ “và”, “hoặc”, “chỉ khi”, “nếu” được diễn giải rõ.
- [ ] Bảng chân trị được rà soát cho các tổ hợp cần thiết.
- [ ] Mỗi điều kiện được kiểm tra Đúng và Sai theo mức bao phủ chọn.
- [ ] Quyết định tổng thể có cả kết quả Đúng và Sai.
- [ ] MC/DC chỉ được tuyên bố khi từng điều kiện có cặp test chứng minh ảnh hưởng độc lập.
- [ ] Giá trị biên của điều kiện số/ngày được kiểm tra.
- [ ] Missing, null và unknown được xử lý theo hợp đồng.
- [ ] Expected result kiểm tra cả hành động và tác động dữ liệu liên quan.
- [ ] Mức bao phủ phù hợp với rủi ro và tiêu chuẩn áp dụng.
- [ ] Test liên kết với Decision ID, Condition ID và yêu cầu nguồn.

## Kết luận

Điều kiện đơn mô tả từng yếu tố đúng/sai; quyết định phức hợp kết hợp chúng để chọn hành động hoặc nhánh xử lý. Việc tách điều kiện nguyên tử, dùng đúng toán tử và ngoặc, lập bảng chân trị rồi chọn mức bao phủ phù hợp giúp phát hiện lỗi logic có hệ thống. Khi kết hợp condition/decision coverage hoặc MC/DC với giá trị biên, trạng thái dữ liệu chưa xác định và truy vết yêu cầu, test case có thể chứng minh rõ vì sao hệ thống phải cho phép hay từ chối một hành động.
