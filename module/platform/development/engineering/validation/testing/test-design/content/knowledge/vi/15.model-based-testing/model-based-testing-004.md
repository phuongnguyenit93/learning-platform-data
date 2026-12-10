# Sinh đường đi có giới hạn để tránh bùng nổ số test

Kiểm thử theo mô hình (model-based testing) dùng mô hình hành vi của hệ thống để xác định các trạng thái, sự kiện, điều kiện và chuyển tiếp có thể xảy ra. Từ mô hình đó, nhóm có thể sinh các đường đi (paths) rồi chuyển chúng thành test case có thể thực thi. Cách tiếp cận này giúp kiểm tra hành vi theo luồng và đánh giá độ bao phủ một cách có hệ thống.

Khi hệ thống có nhiều trạng thái, nhánh rẽ, vòng lặp và sự kiện bất đồng bộ, số đường đi có thể tăng rất nhanh. Nếu cố sinh mọi đường đi có thể, tập test sẽ lớn, khó chạy và khó bảo trì. Vì vậy, cần đặt giới hạn đường đi có chủ đích, chọn tiêu chí bao phủ phù hợp và ưu tiên những đường đi có giá trị kiểm thử cao.

Giới hạn đường đi không có nghĩa là bỏ qua hành vi quan trọng. Người thiết kế cần nêu rõ giới hạn áp dụng ở đâu, đường đi nào bị loại, rủi ro nào được bao phủ và phần nào còn nằm ngoài phạm vi. Một tập test nhỏ hơn chỉ có ý nghĩa khi vẫn đáp ứng tiêu chí bao phủ đã thống nhất.

## 1. Mô hình hành vi và đường đi kiểm thử

Mô hình hành vi mô tả cách một đối tượng hoặc quy trình thay đổi khi nhận sự kiện. Một mô hình trạng thái hữu hạn thường có:

- **Trạng thái (state):** tình trạng hiện tại của đối tượng, ví dụ Nháp, Chờ thanh toán, Đã thanh toán.
- **Sự kiện (event):** điều kích hoạt xử lý, ví dụ Gửi đơn, Xác nhận thanh toán, Hủy.
- **Guard:** điều kiện phải đạt để cho phép chuyển tiếp.
- **Hành động (action):** công việc hệ thống thực hiện khi chuyển tiếp xảy ra.
- **Chuyển tiếp (transition):** quan hệ từ trạng thái nguồn sang trạng thái đích khi có sự kiện và guard phù hợp.
- **Trạng thái đầu và trạng thái kết thúc:** điểm bắt đầu và những trạng thái mà quy trình có thể kết thúc theo mô hình.

Một đường đi là chuỗi chuyển tiếp liên tiếp hợp lệ trong mô hình. Đường đi bắt đầu từ một trạng thái xác định; trạng thái đích của chuyển tiếp trước phải là trạng thái nguồn của chuyển tiếp tiếp theo.

Ví dụ:

~~~text
Nháp
  | T1: Gửi đơn [thông tin hợp lệ]
  v
Chờ thanh toán
  | T2: Xác nhận thanh toán [giao dịch hợp lệ]
  v
Đã thanh toán
  | T3: Bắt đầu chuẩn bị [đã giữ đủ hàng]
  v
Đang chuẩn bị
  | T4: Bàn giao vận chuyển [có vận đơn]
  v
Đang giao
~~~

Đường đi T1 → T2 → T3 → T4 là một chuỗi chuyển tiếp từ Nháp đến Đang giao. Mỗi bước có thể được kiểm tra bằng dữ liệu, sự kiện và kết quả mong đợi cụ thể.

### 1.1. Đường đi khác với test case

Đường đi mô tả trình tự hành vi trong mô hình. Test case mô tả cách thiết lập dữ liệu, thực hiện trình tự đó và xác minh kết quả.

| Thành phần | Mô tả |
|---|---|
| Đường đi | T1 → T2 → T3 |
| Trạng thái đầu | Nháp |
| Trạng thái qua các bước | Chờ thanh toán → Đã thanh toán → Đang chuẩn bị |
| Dữ liệu | Đơn hợp lệ, giao dịch đã xác minh, hàng đã được giữ |
| Bước thực hiện | Gửi đơn, xác nhận thanh toán, bắt đầu chuẩn bị |
| Kết quả mong đợi | Trạng thái cuối là Đang chuẩn bị; giao dịch và tác vụ kho được ghi nhận đúng |

Một đường đi có thể cần nhiều test case nếu cần kiểm tra các giá trị dữ liệu khác nhau hoặc các kết quả quan sát độc lập. Ngược lại, một test case có thể bao phủ nhiều chuyển tiếp liên tiếp trong cùng một lần chạy.

### 1.2. Định nghĩa độ dài đường đi

Trong bài học này, độ dài đường đi được tính bằng **số chuyển tiếp** đã đi qua. Nếu đường đi có \(L\) chuyển tiếp thì có \(L+1\) lần xuất hiện trạng thái, tính cả trạng thái đầu và trạng thái cuối.

Ví dụ:

- Nháp → Chờ thanh toán: độ dài 1.
- Nháp → Chờ thanh toán → Đã thanh toán: độ dài 2.
- Nháp → Chờ thanh toán → Đã thanh toán → Đang chuẩn bị: độ dài 3.

Một số công cụ hoặc tài liệu có thể đếm số trạng thái thay vì số chuyển tiếp. Khi dùng công cụ, hãy ghi rõ quy ước để tránh hiểu sai giới hạn.

## 2. Vì sao số đường đi tăng nhanh?

Mỗi trạng thái có thể có nhiều chuyển tiếp đi ra. Một nhánh có thể dẫn đến nhiều nhánh khác; vòng lặp có thể quay lại trạng thái đã đi qua; sự kiện bất đồng bộ có thể đến theo nhiều thứ tự. Số chuỗi cần xem xét vì vậy tăng theo độ dài đường đi và số lựa chọn tại mỗi bước.

Nếu mỗi bước có tối đa \(b\) lựa chọn và giới hạn đường đi là \(L\) chuyển tiếp, số chuỗi đường đi lý thuyết có thể tăng đến:

\[
1 + b + b^2 + \ldots + b^L
\]

Khi \(b \ne 1\), tổng này bằng:

\[
\frac{b^{L+1}-1}{b-1}
\]

Đây là cận trên minh họa khi mỗi bước đều có cùng số lựa chọn và chưa loại các chuỗi không hợp lệ. Mô hình thực tế thường có ít đường đi hơn do trạng thái đích, guard và ràng buộc.

Ví dụ, nếu mỗi bước có tối đa 3 lựa chọn và cho phép đường đi dài tối đa 5 chuyển tiếp, số chuỗi tiền tố lý thuyết từ một điểm bắt đầu có thể lên đến:

\[
1 + 3 + 9 + 27 + 81 + 243 = 364
\]

Nếu tăng giới hạn lên 8, số chuỗi có thể tăng mạnh dù mô hình không thay đổi. Khi có vòng lặp, một chuỗi có thể tiếp tục quay lại cùng trạng thái với số lần lặp khác nhau.

### 2.1. Những nguyên nhân thường gây bùng nổ

- **Nhiều nhánh:** một trạng thái có nhiều sự kiện hoặc nhiều kết quả guard.
- **Vòng lặp:** một trạng thái có thể quay lại chính nó hoặc quay lại trạng thái trước.
- **Nhiều trạng thái trung gian:** quy trình có nhiều bước chờ, xác minh hoặc phê duyệt.
- **Sự kiện bất đồng bộ:** thông báo, timeout hoặc callback có thể đến theo nhiều thứ tự.
- **Tham số dữ liệu:** cùng một chuyển tiếp có thể được thực hiện với nhiều lớp dữ liệu.
- **Vai trò và cấu hình:** người dùng, quyền, thiết bị hoặc môi trường tạo ra các biến thể.
- **Tương tác giữa đối tượng:** trạng thái của đơn hàng, kho, thanh toán và vận chuyển có thể phụ thuộc lẫn nhau.

Không phải mọi biến thể đều cần được biểu diễn thành một trạng thái riêng. Mô hình quá chi tiết có thể làm tăng số đường đi mà không tăng giá trị kiểm thử. Cần chọn mức trừu tượng phù hợp với mục tiêu.

## 3. Xác định giới hạn đường đi

Giới hạn đường đi (path bound) xác định phạm vi chuỗi chuyển tiếp được sinh hoặc được kiểm tra. Giới hạn có thể dựa trên số chuyển tiếp, số lần lặp, số lần ghé một trạng thái, thời gian hoặc số sự kiện.

Các dạng giới hạn thường dùng:

| Loại giới hạn | Ý nghĩa | Ví dụ |
|---|---|---|
| Độ dài tối đa | Số chuyển tiếp tối đa trong một đường đi | Không quá 6 chuyển tiếp |
| Số lần lặp tối đa | Số lần một vòng lặp được đi qua | Kiểm tra tối đa 2 lần retry |
| Số lần ghé trạng thái | Số lần đường đi được vào một trạng thái | Không ghé Chờ thanh toán quá 3 lần |
| Giới hạn thời gian | Khoảng thời gian mô hình được phép tiến triển | Không quá 15 phút mô phỏng |
| Số sự kiện | Tổng số sự kiện được xử lý | Không quá 10 sự kiện |
| Giới hạn độ sâu tìm kiếm | Số bước thuật toán tìm kiếm được mở rộng | Duyệt sâu tối đa 5 mức |
| Giới hạn tài nguyên | Ngân sách tạo hoặc chạy đường đi | Tối đa 100 test case hoặc 20 phút chạy |

Các giới hạn này giải quyết những vấn đề khác nhau. Ví dụ, giới hạn độ sâu tìm kiếm của thuật toán không nhất thiết bằng giới hạn độ dài của test case. Hãy ghi rõ giới hạn nào được dùng để sinh, giới hạn nào dùng để thực thi và giới hạn nào thuộc nghiệp vụ.

### 3.1. Chọn giới hạn theo mục tiêu bao phủ

Không nên chọn giới hạn chỉ vì muốn có một tập test nhỏ. Hãy bắt đầu từ câu hỏi cần trả lời:

- Cần đi qua mọi trạng thái hay mọi chuyển tiếp?
- Cần kiểm tra các cặp chuyển tiếp liên tiếp không?
- Có vòng lặp nào cần thử 0, 1 và nhiều lần không?
- Có quy trình nào cần đi đến trạng thái kết thúc không?
- Có nhánh lỗi hoặc phục hồi nào cần kiểm tra?
- Có chuỗi dài nào mang rủi ro nghiệp vụ đặc biệt không?

Ví dụ, nếu mục tiêu là bao phủ mọi chuyển tiếp đơn lẻ, đường đi ngắn nhất đến từng chuyển tiếp có thể đủ để xây dựng một tập cơ sở. Nếu mục tiêu là kiểm tra hai chuyển tiếp liên tiếp, giới hạn đường đi cần đủ dài để chứa các cặp chuyển tiếp đó và trạng thái ban đầu cần cho phép tạo chuỗi hợp lệ.

### 3.2. Giới hạn phải giữ được đường đi quan trọng

Giả sử một quy trình chỉ đạt trạng thái Hoàn tất sau 7 chuyển tiếp. Nếu đặt giới hạn 5, mọi đường đi kết thúc thành công đều bị loại. Tập test vẫn có thể bao phủ nhiều chuyển tiếp riêng lẻ nhưng không kiểm tra được luồng hoàn tất.

Trước khi chốt giới hạn, hãy xác định đường đi nghiệp vụ dài nhất cần thiết hoặc những chuyển tiếp quan trọng cần kết hợp. Nếu đường đi quan trọng dài hơn giới hạn, hãy tăng giới hạn hoặc thiết kế test riêng cho đường đi đó.

## 4. Mô hình ví dụ có vòng lặp và nhiều kết quả

Xét quy trình xử lý đơn hàng với các trạng thái và chuyển tiếp sau:

| ID | Trạng thái nguồn | Sự kiện | Guard | Trạng thái đích |
|---|---|---|---|---|
| T1 | Nháp | Gửi đơn | Thông tin đơn hợp lệ | Chờ thanh toán |
| T2 | Chờ thanh toán | Xác nhận thanh toán | Giao dịch hợp lệ và đủ tiền | Đã thanh toán |
| T3 | Chờ thanh toán | Kiểm tra lại thanh toán | Chưa có kết quả và số lần kiểm tra còn trong giới hạn | Chờ thanh toán |
| T4 | Chờ thanh toán | Hủy đơn | Đơn chưa được thanh toán | Đã hủy |
| T5 | Chờ thanh toán | Hết thời gian chờ | Đã hết hạn giữ đơn | Hết hạn |
| T6 | Đã thanh toán | Bắt đầu chuẩn bị | Đã giữ đủ hàng | Đang chuẩn bị |
| T7 | Đang chuẩn bị | Bàn giao vận chuyển | Có vận đơn hợp lệ | Đang giao |
| T8 | Đang giao | Xác nhận giao hàng | Có bằng chứng giao hợp lệ | Hoàn tất |

T3 là vòng lặp tự chuyển từ Chờ thanh toán về Chờ thanh toán. Mỗi lần kiểm tra lại có thể tăng bộ đếm số lần kiểm tra. Giả sử hệ thống cho phép tối đa hai lần kiểm tra lại trước khi chuyển sang nhánh hết hạn hoặc xử lý khác theo yêu cầu.

Một số đường đi hợp lệ:

| Path ID | Chuỗi chuyển tiếp | Độ dài | Mục tiêu |
|---|---|---:|---|
| P1 | T1 → T2 | 2 | Tạo đơn và thanh toán thành công |
| P2 | T1 → T4 | 2 | Hủy đơn trước thanh toán |
| P3 | T1 → T3 → T2 | 3 | Kiểm tra thanh toán chưa có kết quả rồi thành công |
| P4 | T1 → T3 → T3 → T2 | 4 | Hai lần kiểm tra lại rồi thanh toán thành công |
| P5 | T1 → T3 → T3 → T5 | 4 | Hết hạn sau số lần kiểm tra tối đa |
| P6 | T1 → T2 → T6 → T7 → T8 | 5 | Luồng hoàn tất đơn hàng |

Các đường đi trên chỉ hợp lệ khi trạng thái và guard cho phép từng bước. Ví dụ, T4 chỉ hợp lệ khi đơn chưa thanh toán; không thể ghép T2 rồi T4 nếu mô hình không định nghĩa hủy sau thanh toán.

### 4.1. Đặt giới hạn cho vòng lặp

Với T3, nếu không giới hạn số lần kiểm tra lại thì mô hình cho phép chuỗi T1 → T3 lặp vô hạn. Để sinh test hữu hạn, có thể quy định:

- Không kiểm tra lại: đi trực tiếp sang kết quả khác nếu điều kiện cho phép.
- Một lần kiểm tra lại: T1 → T3 → T2.
- Hai lần kiểm tra lại: T1 → T3 → T3 → T2.
- Vượt số lần cho phép: hệ thống không được tiếp tục lặp không giới hạn; xử lý theo nhánh hết hạn hoặc lỗi đã đặc tả.

Cần phân biệt giới hạn kiểm thử và giới hạn nghiệp vụ. Nếu nghiệp vụ cho phép tối đa hai lần retry, mô hình nên biểu diễn bộ đếm hoặc điều kiện guard tương ứng. Nếu nhóm chỉ giới hạn đường đi ở hai lần lặp để tiết kiệm test, phải ghi đó là giới hạn sinh test và nêu phần chưa kiểm tra.

## 5. Chọn tiêu chí bao phủ trước khi sinh đường đi

Giới hạn đường đi chỉ có ý nghĩa khi gắn với tiêu chí bao phủ. Các tiêu chí thường dùng gồm:

| Tiêu chí | Điều cần bao phủ | Khi phù hợp |
|---|---|---|
| Bao phủ trạng thái | Mỗi trạng thái khả thi được đi qua ít nhất một lần | Mô hình nhỏ, cần xác minh các trạng thái |
| Bao phủ chuyển tiếp | Mỗi chuyển tiếp khả thi được thực hiện ít nhất một lần | Cần kiểm tra mọi hành động hoặc sự kiện |
| Bao phủ cặp chuyển tiếp | Mỗi cặp chuyển tiếp liên tiếp khả thi được kiểm tra | Lỗi phụ thuộc vào thứ tự hai bước |
| Bao phủ đường đi độ dài k | Các chuỗi chuyển tiếp khả thi có độ dài k trong phạm vi | Cần kiểm tra hành vi nhiều bước |
| Bao phủ đường đi có giới hạn | Các đường đi khả thi trong giới hạn đã chọn | Mô hình nhỏ hoặc cần chứng minh phạm vi hữu hạn |
| Bao phủ vòng lặp | Các số lần lặp mục tiêu được kiểm tra | Retry, polling, nhập lại hoặc chờ |
| Bao phủ đường đi rủi ro cao | Các luồng có tác động lớn được kiểm tra | Hệ thống có nhánh tài chính, quyền hoặc dữ liệu quan trọng |

Bao phủ trạng thái không đồng nghĩa bao phủ chuyển tiếp. Một test có thể đi qua mọi trạng thái nhưng bỏ sót một sự kiện khác cũng dẫn đến cùng trạng thái. Tương tự, bao phủ chuyển tiếp không bảo đảm mọi cặp chuyển tiếp liên tiếp đều đã được kiểm tra.

### 5.1. Bao phủ đường đi có giới hạn

Nếu tiêu chí là bao phủ tất cả đường đi khả thi có độ dài không vượt quá \(L\), cần:

1. Xác định trạng thái bắt đầu.
2. Xác định các chuyển tiếp khả thi từ trạng thái đó.
3. Mở rộng đường đi cho đến độ dài tối đa \(L\).
4. Dừng mở rộng ở trạng thái kết thúc nếu mô hình không cho phép chuyển tiếp tiếp.
5. Áp dụng guard và ràng buộc để loại chuỗi không thể xảy ra.
6. So sánh tập đường đi mục tiêu với tập test đã sinh.

Với mô hình hữu hạn và độ dài bị chặn, số đường đi là hữu hạn nếu mỗi trạng thái có số chuyển tiếp đi ra hữu hạn. Tuy nhiên, số lượng vẫn có thể rất lớn. Việc giới hạn độ dài không tự động làm tập test nhỏ đủ để thực thi; vẫn cần chọn tiêu chí và ưu tiên.

### 5.2. Bao phủ cặp chuyển tiếp

Bao phủ cặp chuyển tiếp yêu cầu mọi cặp chuyển tiếp liên tiếp có thể xảy ra đều xuất hiện trong ít nhất một đường đi.

Ví dụ, T1 → T2 và T2 → T6 là hai cặp khác nhau. Một tập test chỉ chạy T1 → T2 có thể bao phủ cả T1 và T2 nhưng chưa bao phủ cặp T2 → T6.

Tiêu chí này thường phát hiện lỗi phụ thuộc vào trạng thái sau một hành động, ví dụ cập nhật trạng thái thanh toán xong nhưng bước chuẩn bị không nhận đúng dữ liệu.

### 5.3. Bao phủ đường đi độ dài k

Với k bằng 2, nhóm kiểm tra chuỗi gồm hai chuyển tiếp liên tiếp. Với k bằng 3, kiểm tra chuỗi ba chuyển tiếp liên tiếp. Khi k tăng, số chuỗi cần xem xét thường tăng nhanh.

Không nên nhầm bao phủ mọi chuỗi con độ dài k với bao phủ mọi đường đi từ đầu đến cuối có độ dài tối đa k. Hãy ghi rõ định nghĩa dùng trong dự án hoặc công cụ để báo cáo có thể kiểm chứng.

## 6. Thuật toán sinh đường đi có giới hạn

Có nhiều cách duyệt mô hình để sinh đường đi. Lựa chọn phụ thuộc vào kích thước mô hình, tiêu chí bao phủ và cách ưu tiên test.

### 6.1. Duyệt theo chiều rộng (BFS)

BFS mở rộng các đường đi theo thứ tự độ dài tăng dần. Các đường đi ngắn được tìm trước.

Phù hợp khi:

- Cần tìm đường đi ngắn nhất đến một trạng thái hoặc chuyển tiếp.
- Muốn bao phủ chuyển tiếp với chi phí thiết lập thấp.
- Cần giới hạn số bước rõ ràng.
- Mô hình đủ nhỏ để lưu hàng đợi đường đi.

Ưu điểm là dễ kiểm soát độ dài và thường tìm được đường đi ngắn nhất trong mô hình không trọng số. Nhược điểm là có thể dùng nhiều bộ nhớ khi số nhánh lớn.

### 6.2. Duyệt theo chiều sâu có giới hạn (bounded DFS)

DFS đi sâu theo một nhánh trước, nhưng dừng khi đạt giới hạn độ dài.

Phù hợp khi:

- Cần khám phá các chuỗi dài trong giới hạn.
- Muốn kiểm tra nhánh sâu hoặc đường đi đến trạng thái kết thúc.
- Có thể kiểm soát vòng lặp bằng bộ đếm hoặc tập trạng thái đã thăm phù hợp.

DFS có thể tìm được một đường đi dài nhanh, nhưng thứ tự nhánh ảnh hưởng mạnh đến kết quả. Nếu chỉ dùng DFS với một thứ tự cố định, một số nhánh có thể ít được ưu tiên. Nên kết hợp sắp xếp theo rủi ro hoặc duyệt lặp giới hạn.

### 6.3. Duyệt tăng dần giới hạn (iterative deepening)

Phương pháp này chạy tìm kiếm với giới hạn nhỏ trước, sau đó tăng dần:

- Lần 1: tối đa 1 chuyển tiếp.
- Lần 2: tối đa 2 chuyển tiếp.
- Lần 3: tối đa 3 chuyển tiếp.
- Tiếp tục đến giới hạn đã chọn.

Cách này giúp có kết quả sớm ở độ dài ngắn và mở rộng dần khi cần. Tuy nhiên, các đường đi ngắn có thể được duyệt lại nhiều lần. Với mô hình lớn, cần cân nhắc chi phí tính toán.

### 6.4. Sinh đường đi theo mục tiêu bao phủ

Thay vì sinh mọi đường đi, có thể chọn một mục tiêu chưa được bao phủ, rồi tìm đường đi ngắn nhất hoặc rủi ro phù hợp để đạt mục tiêu đó.

Ví dụ:

1. Liệt kê các chuyển tiếp chưa được bao phủ.
2. Tìm đường từ trạng thái đầu đến trạng thái nguồn của chuyển tiếp.
3. Tạo dữ liệu để guard đạt.
4. Thực hiện chuyển tiếp mục tiêu.
5. Ghi nhận chuyển tiếp đã được bao phủ.
6. Chọn mục tiêu tiếp theo.

Cách này thường giảm số test hơn việc sinh toàn bộ đường đi trong mô hình lớn. Tuy nhiên, nếu mục tiêu là bao phủ cặp chuyển tiếp, phải tìm đường đi chứa đúng cặp cần kiểm tra, không chỉ đi qua từng chuyển tiếp riêng lẻ.

## 7. Xử lý vòng lặp và chu trình

Vòng lặp là nguyên nhân lớn làm số đường đi tăng. Một trạng thái có thể được ghé nhiều lần, hoặc mô hình có chu trình qua nhiều trạng thái.

Các cách kiểm soát:

- Đặt số lần lặp tối đa cho từng vòng lặp.
- Đặt số lần ghé tối đa cho từng trạng thái.
- Dùng bộ đếm trong trạng thái mô hình.
- Dừng ở trạng thái kết thúc hoặc trạng thái không còn mục tiêu cần kiểm tra.
- Chọn các mức lặp đại diện theo rủi ro.
- Sinh riêng test cho trường hợp lặp quá giới hạn.

### 7.1. Các mức lặp thường cần kiểm tra

Với một vòng retry tối đa hai lần, có thể chọn:

| Mức lặp | Mục tiêu |
|---|---|
| 0 lần | Quy trình không cần retry vẫn hoạt động |
| 1 lần | Retry thông thường hoạt động |
| 2 lần | Đúng giới hạn retry vẫn được phép |
| 3 lần | Vượt giới hạn bị từ chối hoặc chuyển nhánh theo quy tắc |

Các mức này phải dựa trên giới hạn thực tế. Nếu hệ thống cho phép số lần lặp không giới hạn nhưng nhóm chỉ chọn 0, 1 và 2 để kiểm tra, hãy ghi rõ đây là các mức đại diện chứ không phải chứng minh mọi số lần lặp đều đúng.

### 7.2. Tránh cắt vòng lặp làm mất lỗi quan trọng

Một giới hạn quá thấp có thể bỏ qua lỗi chỉ xuất hiện sau nhiều lần retry, ví dụ bộ đếm bị tràn, dữ liệu lịch sử tăng sai hoặc tài nguyên không được giải phóng sau lần lặp cuối.

Hãy xem xét:

- Có lỗi đã biết liên quan đến số lần lặp lớn không?
- Bộ đếm có giới hạn kiểu dữ liệu không?
- Mỗi lần lặp có tạo bản ghi hoặc tác động phụ không?
- Có thời gian chờ tăng dần hoặc chính sách backoff không?
- Hành vi tại lần cuối có khác những lần trước không?

Nếu có rủi ro, bổ sung test chuyên biệt cho số lần lặp cao hoặc kiểm tra giới hạn bộ đếm. Không cần tăng độ dài mọi đường đi chỉ để kiểm tra một vòng lặp; có thể tạo test riêng tập trung vào vòng đó.

## 8. Kiểm tra tính khả thi của đường đi

Một chuỗi chuyển tiếp nối được về mặt đồ thị chưa chắc thực sự xảy ra được. Guard, dữ liệu và ràng buộc nghiệp vụ có thể làm một đường đi không khả thi.

Ví dụ, đường đi T1 → T2 → T4 có thể nối trạng thái theo một sơ đồ giản lược, nhưng T4 yêu cầu trạng thái Chờ thanh toán trong khi T2 đã đưa đơn sang Đã thanh toán. Đường đi này không hợp lệ theo guard và trạng thái nguồn.

Trước khi sinh test case, cần xác minh:

- Trạng thái đích của mỗi bước khớp trạng thái nguồn của bước kế tiếp.
- Guard của mỗi chuyển tiếp có thể được thỏa mãn.
- Dữ liệu sau hành động trước đủ để bước tiếp theo thực hiện.
- Các ràng buộc nghiệp vụ không bị vi phạm.
- Các sự kiện có thể xảy ra theo thứ tự đó.
- Tài nguyên cần thiết còn khả dụng.
- Quyền của tác nhân vẫn hợp lệ ở từng bước.

### 8.1. Guard phụ thuộc dữ liệu

Một guard có thể phụ thuộc vào số tiền, quyền, số lần retry, thời hạn hoặc trạng thái của dịch vụ bên ngoài. Khi sinh đường đi, cần xác định giá trị dữ liệu tương ứng.

Ví dụ, để đi qua T2, cần giao dịch đã được xác minh và đủ tiền. Để đi qua T3, cần chưa có kết quả và bộ đếm retry còn trong giới hạn. Hai nhánh có thể cần fixture khác nhau.

Nếu công cụ sinh đường đi chỉ xét trạng thái mà không xét guard, nó có thể tạo chuỗi không thực thi được. Hãy thêm ràng buộc hoặc kiểm tra khả thi sau khi sinh.

### 8.2. Trạng thái cần chứa biến dữ liệu khi có ảnh hưởng

Nếu hai lần đến cùng một trạng thái có bộ đếm retry khác nhau, chúng có thể không tương đương về hành vi. Ví dụ:

- Chờ thanh toán với retryCount = 0.
- Chờ thanh toán với retryCount = 2.

Cả hai có cùng nhãn trạng thái nhưng guard của T3 có thể cho kết quả khác nhau. Mô hình cần biểu diễn biến dữ liệu có ảnh hưởng đến hành vi, hoặc phân biệt chúng thành các trạng thái trừu tượng riêng.

Không cần đưa mọi trường dữ liệu vào trạng thái mô hình. Chỉ đưa những biến làm thay đổi chuyển tiếp, guard hoặc kết quả cần kiểm tra.

## 9. Giảm số đường đi mà vẫn giữ mục tiêu bao phủ

Sau khi sinh đường đi trong giới hạn, có thể vẫn còn quá nhiều test case. Cần giảm tập bằng cách loại trùng và chọn các đường đi đóng góp nhiều mục tiêu bao phủ.

### 9.1. Loại đường đi trùng

Hai đường đi trùng hoàn toàn về chuỗi Transition ID thường chỉ cần một đại diện cho mục tiêu bao phủ chuyển tiếp, nếu dữ liệu và điều kiện tương đương. Tuy nhiên, nếu chúng dùng dữ liệu hoặc vai trò khác nhau để kiểm tra guard, chúng có thể là hai test case cần thiết.

Không nên xóa test chỉ vì chuỗi trạng thái giống nhau. Hai đường đi có thể dùng chuyển tiếp khác nhau để đến cùng trạng thái hoặc tạo ra dữ liệu khác nhau.

### 9.2. Gom các trạng thái tương đương có căn cứ

Có thể trừu tượng hóa hoặc gom trạng thái nếu chúng có cùng hành vi đối với phạm vi kiểm thử. Ví dụ, hai trạng thái lỗi có thể được gom thành nhóm “Không thể tiếp tục” cho một mục tiêu giao diện.

Chỉ gom khi:

- Các chuyển tiếp liên quan giống nhau.
- Guard và hành động có ý nghĩa tương đương.
- Kết quả quan sát cần kiểm tra giống nhau.
- Việc gom không che mất khác biệt nghiệp vụ hoặc rủi ro.

Nếu trạng thái khác nhau về quyền, dữ liệu, thời hạn hoặc hành động tiếp theo, không nên gom chỉ để giảm số đường đi.

### 9.3. Loại đường đi bị bao phủ bởi đường đi khác

Một đường đi dài có thể bao phủ nhiều chuyển tiếp hoặc cặp chuyển tiếp hơn một đường ngắn. Có thể ưu tiên đường dài nếu nó bao phủ được nhiều mục tiêu và không làm tăng quá mức chi phí thực thi.

Tuy nhiên, đường dài không phải lúc nào cũng thay thế được đường ngắn. Một lỗi có thể bị che bởi trạng thái hoặc dữ liệu đã thay đổi ở các bước trước. Đường ngắn giúp cô lập lỗi; đường dài giúp xác minh tích hợp luồng. Có thể giữ cả hai nếu chúng phục vụ mục tiêu khác nhau.

### 9.4. Tránh gộp trạng thái chỉ dựa vào nhãn

Khi tìm kiếm, một thuật toán có thể gặp cùng một trạng thái từ nhiều đường đi khác nhau. Nếu chỉ lưu trạng thái đã thăm rồi bỏ qua các lần gặp sau, thuật toán có thể làm mất các cặp chuyển tiếp hoặc lịch sử cần kiểm tra.

Ví dụ, trạng thái Chờ thanh toán có thể được đến từ T1 hoặc từ vòng lặp T3. Chuyển tiếp tiếp theo giống nhau về trạng thái nguồn nhưng cặp chuyển tiếp trước–sau khác nhau. Nếu mục tiêu là bao phủ cặp chuyển tiếp, cần giữ thông tin về chuyển tiếp trước hoặc mục tiêu bao phủ đã đạt, không chỉ trạng thái hiện tại.

## 10. Ưu tiên đường đi theo rủi ro

Khi không thể chạy mọi đường đi trong giới hạn, hãy ưu tiên theo rủi ro và giá trị bao phủ.

Các yếu tố có thể dùng:

- Ảnh hưởng nếu chuyển tiếp sai.
- Khả năng xảy ra lỗi.
- Số người dùng hoặc quy trình bị ảnh hưởng.
- Tác động tài chính hoặc dữ liệu.
- Mức độ bảo mật và quyền truy cập.
- Độ phức tạp của tích hợp.
- Lịch sử lỗi.
- Mức độ mới của chức năng.
- Khả năng phục hồi khi xảy ra lỗi.

Có thể phân nhóm:

| Mức ưu tiên | Đặc điểm | Cách chọn đường đi |
|---|---|---|
| Cao | Thanh toán, phân quyền, dữ liệu quan trọng, chuyển trạng thái không thể đảo ngược | Bao phủ cả nhánh thành công, từ chối và lỗi; kiểm tra cặp chuyển tiếp quan trọng |
| Trung bình | Luồng chính có thể phục hồi, tác động hạn chế | Bao phủ chuyển tiếp và các nhánh phổ biến |
| Thấp | Hành vi ít rủi ro, dễ khôi phục | Chọn đại diện theo tiêu chí bao phủ cơ bản |

Một đường đi có thể được ưu tiên vì nó bao phủ nhiều mục tiêu chưa có test. Có thể tính điểm lựa chọn dựa trên rủi ro và số mục tiêu mới mà đường đi đó bao phủ, nhưng công thức phải được thống nhất trong nhóm.

### 10.1. Chọn đường đi bao phủ nhiều mục tiêu

Giả sử còn các mục tiêu chưa bao phủ: T2, T3, cặp T3→T2 và cặp T6→T7. Một đường đi T1→T3→T2→T6→T7 có thể bao phủ cả bốn mục tiêu trong một lần chạy.

Tuy nhiên, nếu đường đi đó cần dữ liệu khó chuẩn bị hoặc có tác động ngoài không thể hoàn tác, có thể tách thành hai test ngắn hơn. Tối ưu số lượng test không nên làm tăng rủi ro dữ liệu hoặc khiến lỗi khó định vị.

## 11. Sinh đường đi từ mô hình thành test case

Mỗi đường đi được chọn cần chuyển thành test case với dữ liệu và kết quả mong đợi cụ thể.

Các bước chuyển đổi:

1. **Chọn Path ID:** gán mã ổn định cho đường đi.
2. **Ghi trạng thái bắt đầu:** xác định dữ liệu và cách thiết lập trạng thái ban đầu.
3. **Liệt kê Transition ID:** ghi đúng thứ tự các chuyển tiếp.
4. **Xác định guard:** mô tả dữ liệu cần để guard đạt hoặc không đạt.
5. **Chuẩn bị dữ liệu:** tạo tài khoản, đơn hàng, giao dịch, quyền và tài nguyên phù hợp.
6. **Mô tả hành động:** ghi thao tác người dùng, API hoặc sự kiện được gửi.
7. **Xác minh từng bước:** kiểm tra trạng thái và tác động sau mỗi chuyển tiếp quan trọng.
8. **Xác minh trạng thái cuối:** kiểm tra kết quả cuối cùng, dữ liệu và lịch sử.
9. **Ghi bằng chứng:** lưu phản hồi, ID giao dịch, log hoặc dữ liệu quan sát.
10. **Truy vết:** liên kết test case với yêu cầu, trạng thái và chuyển tiếp trong mô hình.

### 11.1. Mẫu test case theo đường đi

| Trường | Nội dung |
|---|---|
| Test case ID | Mã test case |
| Path ID | Mã đường đi trong mô hình |
| Requirement ID | Yêu cầu nguồn |
| State ban đầu | Trạng thái trước bước đầu |
| Transition sequence | Chuỗi Transition ID |
| Path length | Số chuyển tiếp |
| Guard data | Dữ liệu cần cho từng guard |
| Tiền điều kiện | Tài khoản, quyền, cấu hình và tài nguyên |
| Bước thực hiện | Chuỗi thao tác hoặc sự kiện |
| Kết quả từng bước | Trạng thái và tác động sau chuyển tiếp |
| Kết quả cuối | Trạng thái cuối và dữ liệu cần xác minh |
| Bằng chứng | Log, API, lịch sử, bản ghi |
| Dọn dẹp | Cách khôi phục dữ liệu cho lần chạy sau |

### 11.2. Ví dụ test case cho đường đi có retry

**TC-PATH-04 — Thanh toán thành công sau hai lần kiểm tra lại**

- **Path ID:** P4.
- **Yêu cầu liên quan:** Đơn hàng được xác nhận thanh toán khi giao dịch hợp lệ; hệ thống cho phép tối đa hai lần kiểm tra lại khi chưa có kết quả.
- **Trạng thái đầu:** Chờ thanh toán sau khi đơn được tạo.
- **Transition sequence:** T3 → T3 → T2.
- **Path length:** 3 chuyển tiếp trong đoạn kiểm tra thanh toán; nếu tính từ trạng thái Nháp và bao gồm T1 thì tổng là 4.
- **Tiền điều kiện:** Đơn hàng chưa thanh toán; giao dịch chưa có kết quả ở hai lần kiểm tra đầu; giao dịch được xác nhận thành công ở lần tiếp theo.
- **Dữ liệu:** Mã đơn duy nhất; giao dịch hợp lệ; bộ đếm kiểm tra ban đầu bằng 0.
- **Bước thực hiện:**
  1. Từ trạng thái Chờ thanh toán, phát sự kiện kiểm tra và nhận kết quả chưa có kết quả.
  2. Phát sự kiện kiểm tra lần hai và nhận kết quả chưa có kết quả.
  3. Cập nhật dịch vụ thanh toán thử nghiệm để trả về giao dịch đã xác minh và đủ tiền.
  4. Phát sự kiện kiểm tra tiếp theo theo mô hình.
- **Kết quả mong đợi:** Hai lần kiểm tra đầu giữ đơn ở Chờ thanh toán; lần xác nhận hợp lệ chuyển đơn sang Đã thanh toán; giao dịch chỉ được ghi nhận một lần; bộ đếm và lịch sử phản ánh đúng số lần kiểm tra.
- **Bằng chứng:** Transition ID đã thực hiện, phản hồi từng lần kiểm tra, trạng thái đơn hàng và bản ghi thanh toán.

Ví dụ này giả định mô hình cho phép kiểm tra tiếp sau hai lần chưa có kết quả. Nếu quy tắc thực tế chuyển sang Hết hạn ngay sau lần thứ hai, cần điều chỉnh đường đi và kết quả mong đợi.

## 12. Kiểm soát trạng thái và dữ liệu giữa các test

Đường đi dài thường thay đổi nhiều dữ liệu. Nếu test không được cô lập, một lần chạy có thể ảnh hưởng lần tiếp theo.

Cần xác định:

- Trạng thái ban đầu được tạo mới hay khôi phục từ fixture.
- Dữ liệu có thể dùng lại hay phải tạo ID mới.
- Tài nguyên nào bị giữ hoặc tiêu thụ.
- Hành động nào không thể rollback trực tiếp.
- Cách làm sạch dữ liệu sau khi xác minh.
- Có cần kiểm tra lại trạng thái từ nguồn dữ liệu có thẩm quyền giữa các bước không.

Với đường đi có thanh toán, gửi thông báo hoặc thay đổi tồn kho, nên dùng dịch vụ giả lập hoặc môi trường thử nghiệm phù hợp. Không chạy test có tác động tài chính thực tế bằng dữ liệu thật nếu chưa có quy trình kiểm soát được phê duyệt.

### 12.1. Xác minh trạng thái trung gian

Không chỉ kiểm tra trạng thái cuối. Nếu đường đi gồm T1 → T2 → T6, hãy xác minh:

- Sau T1, đơn ở Chờ thanh toán.
- Sau T2, đơn ở Đã thanh toán.
- Sau T6, đơn ở Đang chuẩn bị.

Nếu chỉ kiểm tra trạng thái cuối là Đang chuẩn bị, một lỗi chuyển tiếp trung gian có thể bị che khuất bởi hành động sau đó hoặc bởi dữ liệu đã được sửa ngoài luồng.

### 12.2. Khôi phục sau test thất bại

Nếu một bước giữa đường đi thất bại, cần biết cách xử lý dữ liệu:

- Dừng đường đi tại bước lỗi.
- Ghi trạng thái và bằng chứng tại thời điểm dừng.
- Không tiếp tục bước sau nếu tiền điều kiện không còn đúng.
- Dọn dữ liệu theo chính sách.
- Giữ lại bản ghi cần thiết để phân tích lỗi.
- Tạo trạng thái ban đầu mới cho lần chạy tiếp theo.

Không nên tiếp tục thực thi các bước sau chỉ để hoàn thành đường đi nếu trạng thái thực tế đã khác mô hình.

## 13. Xử lý sự kiện bất đồng bộ và nhiều thứ tự sự kiện

Một số mô hình không có thứ tự sự kiện cố định. Ví dụ, thông báo thanh toán và timeout có thể đến gần nhau; sự kiện giao hàng có thể đến trước hoặc sau khi giao diện cập nhật.

Các chuỗi sự kiện khác nhau có thể tạo ra trạng thái khác nhau. Cần mô hình hóa các thứ tự có ý nghĩa và giới hạn số cách xen kẽ.

Ví dụ:

- PaymentConfirmed đến trước Timeout.
- Timeout đến trước PaymentConfirmed.
- Cả hai đến gần như đồng thời.
- PaymentConfirmed được gửi lặp.
- Callback đến sau khi đơn đã bị hủy.

Không cần sinh mọi hoán vị nếu có nhiều sự kiện. Hãy ưu tiên các thứ tự có thể làm thay đổi kết quả nghiệp vụ hoặc tạo trạng thái xung đột. Với các trường hợp đồng thời, cần kiểm soát cách đồng bộ để có thể tái hiện.

### 13.1. Giới hạn số thứ tự sự kiện

Có thể giới hạn số sự kiện được xen kẽ hoặc chỉ kiểm tra các cặp thứ tự có rủi ro. Ví dụ, nếu chỉ hai sự kiện có thể cạnh tranh cập nhật trạng thái thanh toán, hãy kiểm tra cả hai thứ tự và trường hợp đồng thời.

Giới hạn phải được ghi trong phạm vi kiểm thử. Nếu các thứ tự khác chưa được kiểm tra, không kết luận rằng mọi lịch xen kẽ đều an toàn.

## 14. Theo dõi độ bao phủ của tập đường đi

Báo cáo nên nêu rõ tiêu chí bao phủ, giới hạn sinh và mục tiêu đã đạt.

Có thể theo dõi các chỉ số:

- **State coverage:** số trạng thái khả thi đã được đi qua chia cho tổng trạng thái khả thi trong phạm vi.
- **Transition coverage:** số chuyển tiếp khả thi đã được thực hiện chia cho tổng chuyển tiếp khả thi.
- **Transition-pair coverage:** số cặp chuyển tiếp khả thi đã được kiểm tra chia cho tổng cặp khả thi.
- **Bounded path coverage:** số đường đi khả thi trong tập mục tiêu có test đại diện chia cho tổng đường đi khả thi trong giới hạn đã chọn.
- **Loop coverage:** số mức lặp mục tiêu đã được kiểm tra chia cho tổng mức lặp mục tiêu.
- **Risk-path coverage:** số đường đi rủi ro cao đã được kiểm tra chia cho tổng đường đi rủi ro cao trong phạm vi.

Công thức tổng quát:

\[
\text{Coverage} =
\frac{\text{Số mục tiêu bao phủ được}}
{\text{Tổng mục tiêu khả thi trong phạm vi}}
\times 100\%
\]

Mẫu số phải được xác định từ mô hình, guard và giới hạn đã chốt. Các đường đi bất khả thi cần được ghi riêng cùng lý do, không được tự ý loại để làm tăng tỷ lệ.

### 14.1. Báo cáo riêng thiết kế và thực thi

- **Bao phủ thiết kế:** đường đi đã có test case và dữ liệu dự kiến.
- **Bao phủ thực thi:** đường đi đã được chạy và có bằng chứng.
- **Tỷ lệ Pass:** test case thực thi đạt kết quả mong đợi.

Một test case Fail vẫn có thể đã bao phủ chuyển tiếp hoặc đường đi khi được thực thi. Một test case bị Blocked có thể thuộc thiết kế nhưng chưa thuộc thực thi. Hãy báo cáo riêng ba khía cạnh này.

### 14.2. Ghi nhận phần bị loại bởi giới hạn

Khi đặt giới hạn đường đi, hãy lưu:

- Giới hạn độ dài và cách đếm.
- Giới hạn số lần lặp.
- Trạng thái hoặc chuyển tiếp bị cắt khỏi phạm vi.
- Đường đi quan trọng dài hơn giới hạn.
- Rủi ro chưa được bao phủ.
- Lý do chọn giới hạn.
- Người xác nhận phạm vi nếu quy trình yêu cầu.

Điều này giúp người rà soát hiểu vì sao tập test không bao gồm một số chuỗi và đánh giá xem giới hạn có phù hợp hay không.

## 15. Quy trình sinh và chọn đường đi có giới hạn

Có thể áp dụng quy trình sau:

1. **Xác định mục tiêu:** chọn trạng thái, chuyển tiếp, cặp chuyển tiếp, vòng lặp hoặc đường đi rủi ro cần kiểm tra.
2. **Xây dựng mô hình:** định nghĩa trạng thái, sự kiện, guard, hành động, trạng thái đầu và trạng thái kết thúc.
3. **Xác nhận tính đúng của mô hình:** đối chiếu với yêu cầu và quy tắc nghiệp vụ.
4. **Định nghĩa giới hạn:** chọn độ dài tối đa, số lần lặp, số lần ghé trạng thái hoặc giới hạn thời gian.
5. **Xác định tính khả thi:** thêm guard, ràng buộc dữ liệu và thứ tự sự kiện.
6. **Sinh đường đi:** dùng BFS, bounded DFS, iterative deepening hoặc sinh theo mục tiêu bao phủ.
7. **Lọc đường đi:** loại chuỗi không khả thi, trùng lặp hoặc không đóng góp mục tiêu mới.
8. **Ưu tiên theo rủi ro:** giữ các đường đi có tác động cao, nhánh lỗi và đường đi có nhiều mục tiêu mới.
9. **Chuyển thành test case:** chuẩn bị dữ liệu, bước thực hiện và kết quả mong đợi.
10. **Thực thi và xác minh:** kiểm tra trạng thái trung gian, trạng thái cuối và tác động phụ.
11. **Đo bao phủ:** tính theo tiêu chí đã chọn, báo riêng thiết kế, thực thi và Pass.
12. **Rà soát giới hạn:** xem các đường đi bị cắt có rủi ro đáng kể hay không và điều chỉnh khi cần.

### 15.1. Checklist trước khi chốt tập test

- Mô hình có trạng thái đầu và các chuyển tiếp rõ ràng không?
- Guard và điều kiện dữ liệu có được mô tả không?
- Độ dài được tính theo số chuyển tiếp hay số trạng thái?
- Vòng lặp đã có giới hạn hoặc tiêu chí dừng chưa?
- Giới hạn có giữ được các đường đi nghiệp vụ quan trọng không?
- Các đường đi sinh ra có khả thi theo guard và dữ liệu không?
- Có mục tiêu nào bị mất do gộp trạng thái hoặc loại đường đi trùng không?
- Các nhánh thành công, từ chối và lỗi quan trọng đã được xem xét chưa?
- Test case có xác minh trạng thái trung gian không?
- Có cách reset và làm sạch dữ liệu an toàn không?
- Báo cáo có nêu phần bị loại bởi giới hạn không?

## 16. Những sai sót thường gặp

**Chọn giới hạn chỉ để giảm số test:** Giới hạn quá thấp có thể loại bỏ luồng hoàn tất hoặc nhánh lỗi dài. Hãy xác định mục tiêu bao phủ trước khi chọn giới hạn.

**Nhầm độ dài đường đi với số trạng thái:** Điều này làm sai phạm vi tìm kiếm và báo cáo. Hãy thống nhất cách đếm số chuyển tiếp.

**Bỏ qua vòng lặp:** Mô hình có chu trình có thể tạo vô số chuỗi nếu không giới hạn. Hãy đặt số lần lặp và kiểm tra các mức có ý nghĩa.

**Chỉ sinh đường đi theo đồ thị:** Chuỗi có thể nối được nhưng guard không thể đạt hoặc dữ liệu không thể tồn tại. Hãy kiểm tra tính khả thi.

**Gộp mọi lần đến cùng trạng thái:** Lịch sử chuyển tiếp có thể ảnh hưởng đến cặp chuyển tiếp, bộ đếm hoặc quyền. Hãy giữ đủ thông tin cho tiêu chí bao phủ đang dùng.

**Chỉ kiểm tra trạng thái cuối:** Lỗi ở bước trung gian có thể bị che khuất. Hãy xác minh các trạng thái và hành động quan trọng sau từng chuyển tiếp.

**Giữ quá nhiều đường đi tương đương:** Các đường đi lặp lại cùng mục tiêu làm tăng chi phí chạy. Hãy lọc theo đóng góp bao phủ nhưng giữ khác biệt dữ liệu hoặc guard có ý nghĩa.

**Loại đường đi dài mà không ghi nhận:** Nhóm có thể bỏ qua rủi ro quan trọng mà người rà soát không biết. Hãy lưu giới hạn và phần ngoài phạm vi.

**Đồng nhất bao phủ chuyển tiếp với bao phủ đường đi:** Mọi chuyển tiếp có thể đã được kiểm tra riêng nhưng các tổ hợp thứ tự vẫn còn thiếu. Hãy chọn đúng tiêu chí.

**Không kiểm soát dữ liệu giữa các lần chạy:** Một đường đi có thể giữ tài nguyên hoặc thay đổi trạng thái dùng chung. Hãy reset hoặc tạo dữ liệu riêng trước mỗi lần chạy.

**Tiếp tục sau khi trạng thái thực tế lệch mô hình:** Các bước sau có thể tạo thêm lỗi giả hoặc tác động ngoài ý muốn. Hãy dừng, lưu bằng chứng và khôi phục dữ liệu theo quy trình.

## Kết luận

Sinh đường đi có giới hạn giúp kiểm thử theo mô hình kiểm soát được số lượng chuỗi hành vi trong hệ thống có nhiều nhánh và vòng lặp. Người thiết kế cần xác định tiêu chí bao phủ, quy ước độ dài, giới hạn vòng lặp, guard và ràng buộc; sinh đường đi bằng thuật toán phù hợp; kiểm tra tính khả thi; rồi chọn các đường đi có giá trị theo mức rủi ro. Khi test case xác minh cả trạng thái trung gian, trạng thái cuối và tác động dữ liệu, đồng thời báo cáo rõ phần bị giới hạn, nhóm có thể giảm chi phí kiểm thử mà vẫn hiểu chính xác phạm vi bao phủ.
