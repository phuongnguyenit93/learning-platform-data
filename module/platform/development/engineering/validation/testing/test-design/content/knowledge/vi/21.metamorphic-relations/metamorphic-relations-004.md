# Quan hệ tăng giảm, tỷ lệ và giới hạn áp dụng

Trong nhiều hệ thống, tester không dễ biết trước chính xác kết quả cho mọi đầu vào. Một phép tính có thể kết hợp giá, thuế, chiết khấu, hạn mức, làm tròn và nhiều quy tắc theo từng nhóm khách hàng. Khi không có một expected result cụ thể cho từng trường hợp, ta vẫn có thể kiểm tra quan hệ giữa kết quả của hai hoặc nhiều lần chạy. Ví dụ, nếu số lượng hàng tăng trong khi các yếu tố khác giữ nguyên, tổng tiền trước chiết khấu thường không được giảm; nếu một đại lượng được nhân đôi trong một miền tuyến tính, kết quả tương ứng có thể tăng gấp đôi; nếu kết quả có mức trần, tăng đầu vào vượt ngưỡng không được làm kết quả vượt trần.

Đây là nền tảng của **metamorphic testing (kiểm thử quan hệ biến đổi)**. Thay vì chỉ hỏi “kết quả của đầu vào này là bao nhiêu?”, tester đặt câu hỏi “khi đầu vào thay đổi theo cách xác định, kết quả phải thay đổi theo quan hệ nào?”. Bài học này tập trung vào ba nhóm quan hệ quan trọng: **tăng giảm (monotonicity)**, **tỷ lệ (proportionality)** và **giới hạn áp dụng (applicability limits)**.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, các quan hệ này giúp biến quy tắc nghiệp vụ thành test có đầu vào, expected relation và khả năng truy vết rõ ràng. Chúng đặc biệt hữu ích cho phép tính, xử lý dữ liệu, xếp hạng, phân bổ, định giá và các chức năng có nhiều tổ hợp đầu vào. Tuy nhiên, quan hệ chỉ đúng trong miền và điều kiện đã xác định. Nếu bỏ qua ngưỡng, mức trần, điều kiện đủ tư cách hoặc quy tắc làm tròn, tester có thể tạo ra một oracle sai và báo lỗi nhầm.

## 1. Metamorphic relation là gì?

**Metamorphic relation (MR, quan hệ biến đổi)** mô tả mối quan hệ được kỳ vọng giữa kết quả của một đầu vào ban đầu và kết quả của một hoặc nhiều đầu vào được biến đổi từ nó.

Gọi hàm được kiểm thử là \(f\), đầu vào ban đầu là \(x\), và phép biến đổi đầu vào là \(T\). Quan hệ biến đổi có thể viết tổng quát:

\[
R(f(x), f(T(x)))
\]

Trong đó:

- \(x\): đầu vào nguồn (source input).
- \(T(x)\): đầu vào được tạo bằng phép biến đổi có chủ đích.
- \(f(x)\): kết quả nguồn.
- \(f(T(x))\): kết quả sau biến đổi.
- \(R\): quan hệ mà hai kết quả phải thỏa mãn.

MR không nhất thiết yêu cầu hai kết quả bằng nhau. Chúng có thể tăng, giảm, giữ nguyên, thay đổi theo tỷ lệ hoặc nằm trong một khoảng xác định.

Ví dụ, với hàm tính tổng giá trị giỏ hàng trước giảm giá:

\[
total(items) = \sum_{i=1}^{n} price_i \times quantity_i
\]

Nếu thêm một sản phẩm có giá dương và số lượng dương, tổng mới phải lớn hơn tổng cũ:

\[
total(items + item) > total(items)
\]

Quan hệ này cho phép kiểm tra mà không cần biết trước tổng tiền cụ thể của mọi giỏ hàng, miễn là điều kiện về giá, số lượng, tiền tệ và trạng thái tính giá được thỏa mãn.

### 1.1. Metamorphic testing giải quyết vấn đề oracle như thế nào?

Trong một số bài toán, việc tính expected result độc lập rất khó:

- Mô hình dự báo có đầu ra xác suất.
- Tìm kiếm có thứ hạng phức tạp.
- Phân tích dữ liệu với tập dữ liệu lớn.
- Tối ưu hóa có nhiều nghiệm gần tương đương.
- Hệ thống định giá có nhiều tầng quy tắc.
- Bộ chuyển đổi hoặc xử lý ảnh có đầu ra khó so sánh trực tiếp.

Nếu không có oracle chính xác, tester có thể kiểm tra các thuộc tính hoặc quan hệ đã được xác nhận. Ví dụ, khi chỉ tăng số lượng bản ghi đầu vào, số bản ghi hợp lệ được đếm không nên giảm nếu không có bộ lọc hoặc giới hạn nào thay đổi.

MR không thay thế oracle nghiệp vụ. Nó là một dạng oracle quan hệ, cần được suy ra từ yêu cầu, đặc tả thuật toán hoặc bất biến đã xác nhận.

### 1.2. Một quan hệ cần có điều kiện áp dụng

Không nên phát biểu “đầu vào tăng thì đầu ra tăng” nếu chưa chỉ rõ:

- Đại lượng đầu vào nào tăng?
- Các đầu vào khác có được giữ nguyên không?
- Tăng trong miền dữ liệu nào?
- Có ngưỡng miễn phí, mức trần hoặc bậc giá không?
- Có điều kiện đủ tư cách hay trạng thái nào không?
- Kết quả có được làm tròn hoặc chuẩn hóa không?

Một MR đầy đủ phải nêu cả quan hệ và tiền điều kiện. Có thể biểu diễn:

\[
C(x) \land C(T(x)) \Rightarrow R(f(x), f(T(x)))
\]

Trong đó \(C\) là điều kiện để cả đầu vào nguồn và đầu vào biến đổi thuộc miền mà quan hệ được xác định.

## 2. Quan hệ tăng giảm (monotonicity)

**Monotonicity (tính đơn điệu)** mô tả cách đầu ra thay đổi khi một đầu vào thay đổi theo một chiều, trong khi các yếu tố liên quan khác được giữ cố định.

Đây là quan hệ phổ biến trong các chức năng tính tổng, số lượng, mức tiêu thụ, điểm số, chi phí, hạn mức và xếp hạng.

### 2.1. Đơn điệu không giảm

Hàm \(f\) không giảm (non-decreasing) trên miền \(D\) nếu:

\[
x_1 \le x_2 \Rightarrow f(x_1) \le f(x_2)
\]

Khi đầu vào tăng hoặc giữ nguyên, đầu ra không được giảm.

Ví dụ:

- Số lượng sản phẩm tăng không làm tổng tiền hàng trước giảm giá giảm.
- Số phút sử dụng tăng không làm số phút tính phí giảm.
- Số hồ sơ hợp lệ trong tập dữ liệu tăng không làm tổng số hồ sơ hợp lệ giảm, nếu điều kiện lọc không đổi.
- Dung lượng sử dụng tăng không làm bộ đếm dung lượng đã sử dụng giảm.

Không giảm không có nghĩa là luôn tăng. Đầu ra có thể giữ nguyên ở một số đoạn do làm tròn, ngưỡng, mức trần hoặc các bậc tính phí.

### 2.2. Đơn điệu không tăng

Hàm \(f\) không tăng (non-increasing) nếu:

\[
x_1 \le x_2 \Rightarrow f(x_1) \ge f(x_2)
\]

Khi đầu vào tăng, đầu ra không được tăng.

Ví dụ:

- Số tiền mua hàng tăng có thể làm tỷ lệ phí xử lý giảm theo bậc.
- Điểm rủi ro giảm có thể làm mức hạn chế tài khoản không tăng.
- Số lượng bản ghi bị lỗi giảm không được làm tỷ lệ bản ghi hợp lệ giảm, nếu mẫu số và cách phân loại được giữ cố định.

Cần phân biệt đại lượng đầu vào và đại lượng đầu ra. Một quy tắc “số tiền đơn tăng thì phần trăm chiết khấu không giảm” khác với “số tiền chiết khấu tuyệt đối không giảm”.

### 2.3. Đơn điệu nghiêm ngặt

Hàm tăng nghiêm ngặt (strictly increasing) nếu:

\[
x_1 < x_2 \Rightarrow f(x_1) < f(x_2)
\]

Hàm giảm nghiêm ngặt được định nghĩa tương tự với chiều bất đẳng thức ngược lại.

Không nên mặc định một quy tắc không giảm là tăng nghiêm ngặt. Ví dụ, một bộ đếm bị giới hạn ở 100 có thể giữ nguyên 100 khi đầu vào tăng từ 100 lên 101. Nếu yêu cầu chỉ quy định “không vượt quá 100”, test đòi đầu ra phải tăng ở mọi bước là sai.

### 2.4. Giữ các yếu tố khác cố định

Khi kiểm tra tính đơn điệu theo một biến, phải kiểm soát các biến có thể ảnh hưởng đến kết quả.

Ví dụ, muốn xác minh tổng tiền tăng theo số lượng sản phẩm, hãy giữ nguyên:

- Đơn giá.
- Tiền tệ.
- Loại khách hàng.
- Voucher.
- Thuế và phí.
- Trạng thái sản phẩm.
- Cấu hình giá.
- Thời điểm áp dụng bảng giá.

Nếu vừa tăng số lượng vừa thay voucher hoặc chuyển loại khách hàng, kết quả không còn cô lập được quan hệ đang kiểm tra.

### 2.5. Quan hệ đơn điệu với nhiều đầu vào

Với hàm nhiều biến, tính đơn điệu thường được xác định theo từng biến hoặc theo một thứ tự bộ phận.

Ví dụ:

\[
f(quantity, unitPrice) = quantity \times unitPrice
\]

Nếu giữ unitPrice cố định, tăng quantity không làm f giảm. Nếu giữ quantity cố định, tăng unitPrice cũng không làm f giảm khi cả hai đều không âm.

Không thể suy ra mọi cách thay đổi đồng thời của hai biến đều tạo ra kết quả tăng. Nếu quantity tăng nhưng unitPrice giảm đủ lớn, tổng có thể giảm. MR phải xác định rõ biến nào được thay đổi và biến nào được giữ nguyên.

## 3. Thiết kế test cho quan hệ tăng giảm

Để kiểm tra monotonicity, cần tạo một cặp hoặc một chuỗi đầu vào có thứ tự, rồi so sánh đầu ra theo quan hệ đã định nghĩa.

### 3.1. Mẫu quan hệ

Với một đầu vào \(x\) và mức tăng \(\Delta > 0\):

\[
x' = x + \Delta
\]

Nếu hàm được yêu cầu không giảm trên miền đang xét:

\[
f(x') \ge f(x)
\]

Một test có thể ghi:

- Đầu vào nguồn: x.
- Phép biến đổi: tăng x thêm \(\Delta\).
- Tiền điều kiện: x và x' đều hợp lệ; các biến khác không đổi.
- Expected relation: kết quả sau không nhỏ hơn kết quả trước.
- Bằng chứng: hai đầu vào, hai đầu ra và điều kiện môi trường.

### 3.2. Ví dụ tổng tiền giỏ hàng

Giả sử tổng tiền hàng trước giảm giá được tính từ đơn giá và số lượng:

\[
subtotal = \sum price_i \times quantity_i
\]

Test:

| Test | Giỏ hàng | Phép biến đổi | Quan hệ mong đợi |
|---|---|---|---|
| TC-MON-01 | 2 sản phẩm, đơn giá 100.000 | Tăng số lượng lên 3 | Subtotal mới lớn hơn subtotal cũ |
| TC-MON-02 | 3 sản phẩm, đơn giá 100.000 | Giữ số lượng | Subtotal bằng subtotal cũ |
| TC-MON-03 | 3 sản phẩm, đơn giá 100.000 | Tăng số lượng lên 4 | Subtotal mới không nhỏ hơn subtotal cũ |

TC-MON-02 là phép biến đổi đồng nhất (identity transformation), hữu ích để phát hiện hệ thống cho kết quả không ổn định với cùng đầu vào và trạng thái.

Ví dụ trên áp dụng cho subtotal trước giảm giá, không tự động áp dụng cho tổng tiền sau voucher, thuế hoặc phí nếu các quy tắc đó có ngưỡng và giới hạn riêng.

### 3.3. Chuỗi giá trị có thứ tự

Thay vì chỉ kiểm tra hai điểm, có thể chọn một dãy:

\[
x_1 < x_2 < x_3 < \ldots < x_n
\]

Với hàm không giảm, cần có:

\[
f(x_1) \le f(x_2) \le \ldots \le f(x_n)
\]

Chuỗi giúp phát hiện lỗi không ổn định ở một đoạn hoặc một bậc. Nên chọn điểm đầu, điểm giữa, điểm sát ngưỡng và điểm sau ngưỡng theo nghiệp vụ.

### 3.4. Phân biệt quan hệ đầu ra với cách hiển thị

Nếu hệ thống hiển thị giá theo đơn vị làm tròn, hai giá trị nội bộ khác nhau có thể hiển thị bằng nhau. Khi đó, MR có thể được kiểm tra ở:

- Giá trị lưu hoặc giá trị tính toán chính xác.
- Giá trị đã làm tròn theo quy tắc.
- Giá trị hiển thị cho người dùng.

Phải chọn đúng lớp quan sát. Không so sánh một giá trị thô với một giá trị đã định dạng rồi kết luận quan hệ bị vi phạm.

## 4. Quan hệ tỷ lệ (proportionality)

**Proportionality (tính tỷ lệ)** mô tả trường hợp đầu ra thay đổi theo cùng một hệ số với đầu vào hoặc một đại lượng tham chiếu.

Với hàm tỷ lệ thuận qua gốc:

\[
f(kx) = kf(x), \quad k > 0
\]

Ví dụ, nếu thuế là một tỷ lệ cố định của giá tính thuế, trước khi làm tròn:

\[
tax(amount, rate) = amount \times rate
\]

Khi amount được nhân với k và rate không đổi:

\[
tax(k \times amount, rate) = k \times tax(amount, rate)
\]

### 4.1. Tỷ lệ thuận khác với tăng cùng chiều

Một hàm có thể không giảm nhưng không tỷ lệ thuận.

Ví dụ:

\[
f(x) = x + 100
\]

Khi x tăng từ 10 lên 20, f tăng từ 110 lên 120. Hàm không giảm, nhưng:

\[
f(20) \ne 2f(10)
\]

Do có khoản cố định 100, quan hệ tỷ lệ qua gốc không đúng.

Vì vậy, test monotonicity và test proportionality là hai mục tiêu khác nhau.

### 4.2. Tỷ lệ tuyến tính có hệ số chặn

Một số quy tắc có dạng:

\[
f(x) = ax + b
\]

Trong đó b là khoản cố định. Khi đầu vào được nhân k:

\[
f(kx) - b = k(f(x) - b)
\]

Quan hệ tỷ lệ chỉ áp dụng cho phần biến đổi sau khi tách khoản cố định b.

Ví dụ phí dịch vụ gồm phí cố định 10.000 đồng và 2% giá trị giao dịch. Nếu giá trị giao dịch tăng gấp đôi, tổng phí không nhất thiết tăng gấp đôi vì phần cố định không đổi.

### 4.3. Ví dụ thuế theo tỷ lệ

Giả sử thuế suất cố định 10%, không có miễn giảm và chưa xét làm tròn:

| Giá tính thuế | Thuế suất | Thuế |
|---:|---:|---:|
| 100.000 | 10% | 10.000 |
| 200.000 | 10% | 20.000 |
| 300.000 | 10% | 30.000 |

MR:

\[
tax(2a, r) = 2 \times tax(a, r)
\]

Điều kiện áp dụng:

- Cùng loại hàng hóa hoặc dịch vụ.
- Cùng thuế suất.
- Cùng quy tắc xác định giá tính thuế.
- Không có ngưỡng miễn thuế hoặc mức trần.
- So sánh trước làm tròn hoặc áp dụng dung sai làm tròn được quy định.

Nếu hệ thống làm tròn thuế đến đơn vị tiền nhỏ nhất, quan hệ có thể chỉ đúng trong một sai số giới hạn. Không yêu cầu bằng nhau tuyệt đối khi đặc tả cho phép làm tròn.

### 4.4. Tỷ lệ của dữ liệu tổng hợp

Một số quan hệ tỷ lệ xuất hiện khi nhân toàn bộ dữ liệu với cùng hệ số.

Ví dụ, nếu tất cả giao dịch có giá trị được nhân đôi, tổng giá trị giao dịch cũng phải tăng gấp đôi khi không có giới hạn hoặc quy tắc phi tuyến.

Nếu chỉ nhân đôi một phần bản ghi, quan hệ này không còn áp dụng cho tổng toàn tập. Phép biến đổi cần được mô tả chính xác.

## 5. Quan hệ bất biến khi thay đổi tỷ lệ

Không phải mọi quan hệ biến đổi đều làm đầu ra tăng hoặc giảm. Một số đại lượng cần giữ nguyên khi đầu vào thay đổi theo một cách nhất định.

Ví dụ:

- Nhân đôi mọi giá trị và số quan sát trong một tập dữ liệu có thể giữ nguyên giá trị trung bình.
- Đổi thứ tự các phần tử không làm thay đổi tổng nếu phép cộng có tính giao hoán và không có sai số số học đáng kể.
- Thêm một bản ghi trùng vào tập dữ liệu có thể không thay đổi kết quả nếu hàm loại trùng theo khóa.
- Thay đổi định dạng hiển thị không làm thay đổi giá trị số được lưu.

### 5.1. Bất biến trung bình khi nhân bản toàn bộ tập dữ liệu

Với tập \(X = \{x_1, \ldots, x_n\}\), trung bình:

\[
mean(X) = \frac{\sum x_i}{n}
\]

Nếu tạo tập \(X'\) bằng cách lặp lại toàn bộ X đúng một lần:

\[
mean(X \cup X) = mean(X)
\]

Quan hệ này chỉ áp dụng nếu mỗi bản ghi được tính với cùng trọng số và không có giới hạn số lượng, deduplication hoặc bộ lọc thay đổi hành vi.

### 5.2. Bất biến theo thứ tự

Với hàm tổng trên một danh sách các giá trị và không có tác dụng phụ phụ thuộc thứ tự:

\[
sum([a,b,c]) = sum([c,a,b])
\]

Đây là quan hệ hoán vị. Nó có thể phát hiện lỗi phụ thuộc thứ tự xử lý hoặc lỗi bỏ sót phần tử.

Tuy nhiên, nếu hàm xử lý theo thứ tự, áp dụng giới hạn sau từng bước hoặc dùng phép toán không giao hoán, quan hệ bất biến có thể không đúng. Cần xác nhận ngữ nghĩa trước khi sử dụng.

## 6. Quan hệ giới hạn: mức sàn, mức trần và bão hòa

Nhiều quy tắc nghiệp vụ giới hạn kết quả trong một khoảng hoặc chặn kết quả tại một ngưỡng.

### 6.1. Giới hạn dưới (floor)

Một kết quả có mức tối thiểu L phải thỏa:

\[
f(x) \ge L
\]

Ví dụ:

- Phí dịch vụ tối thiểu 5.000 đồng.
- Điểm chất lượng không nhỏ hơn 0.
- Hạn mức còn lại không âm.

Nếu đầu vào giảm, kết quả có thể giảm đến L rồi giữ nguyên. Quan hệ đơn điệu có thể vẫn đúng nhưng không còn tăng nghiêm ngặt.

### 6.2. Giới hạn trên (cap)

Một kết quả có mức tối đa U phải thỏa:

\[
f(x) \le U
\]

Ví dụ:

- Điểm thưởng tối đa 10.000 điểm mỗi kỳ.
- Phí giao dịch không vượt 50.000 đồng.
- Chiết khấu tối đa 30% giá trị đủ điều kiện.
- Số lần retry không vượt giới hạn cấu hình.

Khi kết quả chạm mức trần, tăng đầu vào thêm có thể không làm đầu ra tăng.

### 6.3. Hàm chặn trong một khoảng

Một hàm có thể được chặn:

\[
g(x) = \min(U, \max(L, f(x)))
\]

Kết quả luôn nằm trong khoảng \([L,U]\).

Nếu f không giảm, g cũng không giảm. Tuy nhiên, g có thể giữ nguyên ở mức L hoặc U trong một vùng đầu vào.

### 6.4. Ví dụ điểm thưởng có mức trần

Giả sử mỗi đơn hợp lệ tạo 100 điểm, nhưng tổng điểm thưởng trong kỳ tối đa là 1.000:

\[
points(n) = \min(100n, 1000)
\]

| Số đơn hợp lệ | Điểm |
|---:|---:|
| 0 | 0 |
| 1 | 100 |
| 5 | 500 |
| 10 | 1.000 |
| 11 | 1.000 |
| 15 | 1.000 |

Các quan hệ cần kiểm tra:

- Tăng số đơn không làm điểm giảm.
- Điểm không vượt 1.000.
- Trước khi chạm trần, mỗi đơn hợp lệ tăng thêm 100 điểm.
- Sau khi chạm trần, điểm giữ nguyên ở 1.000.
- Số đơn không hợp lệ không được làm điểm tăng.

Chỉ kiểm tra monotonicity là chưa đủ. Cần kiểm tra cả mức trần và quy tắc tăng theo từng đơn trong miền chưa bão hòa.

## 7. Quan hệ theo từng đoạn và ngưỡng áp dụng

Một hàm nghiệp vụ có thể tuân theo quy tắc khác nhau ở các miền đầu vào. Đây là hàm từng đoạn (piecewise function).

Ví dụ, phí giao dịch:

\[
fee(x) =
\begin{cases}
5.000, & 0 < x \le 100.000 \\
0, & x > 100.000
\end{cases}
\]

Nếu chính sách quy định miễn phí từ trên 100.000 đồng, phí giảm đột ngột tại ngưỡng. Quan hệ không giảm không áp dụng; quan hệ không tăng có thể đúng trên miền này.

Một ví dụ khác là phí theo trọng lượng:

\[
fee(w) =
\begin{cases}
20.000, & 0 < w \le 2 \\
30.000, & 2 < w \le 5 \\
50.000, & w > 5
\end{cases}
\]

Hàm không giảm theo trọng lượng, nhưng không tỷ lệ thuận với trọng lượng.

### 7.1. Xác định từng miền

Với mỗi quy tắc từng đoạn, ghi:

- Điều kiện bắt đầu và kết thúc của miền.
- Biên có bao gồm hay không.
- Công thức trong miền.
- Quan hệ giữa các miền.
- Mức trần hoặc mức sàn.
- Trường hợp đầu vào không hợp lệ.
- Điều kiện chuyển từ miền này sang miền khác.

### 7.2. Kiểm tra ngay dưới, tại và ngay trên ngưỡng

Nếu ngưỡng là T, chọn các điểm:

\[
T-\epsilon,\quad T,\quad T+\epsilon
\]

Với số nguyên, \(\epsilon\) thường là 1 đơn vị. Với số thập phân, cần dùng độ chính xác được quy định. Với thời gian, cần xác định độ phân giải và timezone.

Ví dụ ngưỡng miễn phí 100.000 đồng:

| Test | Giá trị | Mục tiêu |
|---|---:|---|
| TC-LIM-01 | 99.999 | Xác minh miền chịu phí |
| TC-LIM-02 | 100.000 | Xác minh biên có bao gồm |
| TC-LIM-03 | 100.001 | Xác minh miền miễn phí |

Không suy ra điều kiện biên chỉ từ cách diễn đạt “từ 100.000 trở lên” nếu hệ thống dùng đơn vị tiền, thuế hoặc làm tròn khác. Hãy dùng quy tắc đã được xác nhận.

### 7.3. Không kéo dài MR qua ranh giới miền

Một quan hệ có thể đúng trong từng miền nhưng sai khi so sánh hai đầu vào nằm ở hai miền khác nhau. Ví dụ, phí giảm khi đơn đạt ngưỡng miễn phí. Nếu tester áp dụng giả định “tăng tổng tiền phải làm phí tăng” xuyên qua ngưỡng, test oracle sẽ sai.

Có thể thiết kế:
- MR trong cùng một miền.
- MR riêng cho chuyển miền.
- Test biên để xác minh điểm chuyển.
- Test mức trần hoặc sàn sau khi chuyển miền.

## 8. Giới hạn đủ điều kiện và điều kiện loại trừ

Một số quy tắc chỉ áp dụng khi đối tượng đủ điều kiện. Ví dụ:

- Voucher chỉ áp dụng cho sản phẩm thuộc danh mục nhất định.
- Chiết khấu chỉ dành cho khách hàng có hạng thành viên phù hợp.
- Hạn mức chỉ áp dụng cho giao dịch đã xác minh.
- Phí vận chuyển chỉ được tính cho khu vực phục vụ.
- Điểm thưởng không áp dụng cho đơn bị hủy hoặc hoàn tiền.

Trong những trường hợp này, không thể chỉ xem đầu vào số lượng hoặc giá trị. MR cần bao gồm điều kiện đủ tư cách.

### 8.1. Điều kiện áp dụng là một phần của MR

Ví dụ, số lượng sản phẩm tăng thì điểm thưởng không giảm, nhưng chỉ khi:

- Sản phẩm đủ điều kiện nhận điểm.
- Đơn ở trạng thái hợp lệ.
- Chương trình điểm đang hoạt động.
- Không vượt hạn mức điểm trong kỳ.

Có thể viết:

\[
Eligible(x) \land Eligible(T(x))
\Rightarrow points(T(x)) \ge points(x)
\]

Nếu phép biến đổi làm đối tượng mất điều kiện đủ tư cách, quan hệ có thể không còn đúng. Điều này cần được kiểm tra bằng một MR khác hoặc decision table.

### 8.2. Phân biệt không áp dụng với kết quả bằng 0

Một chức năng có thể biểu diễn điều kiện không đủ tư cách bằng:

- Giá trị 0.
- Null hoặc không có kết quả.
- Mã trạng thái NOT_ELIGIBLE.
- Lỗi validation.
- Không tạo bản ghi.

Các biểu diễn này không tương đương. Expected result phải phản ánh hợp đồng thực tế. Không nên gộp “không áp dụng” và “áp dụng nhưng giá trị bằng 0”.

### 8.3. Điều kiện loại trừ

Ví dụ voucher bị loại trừ với sản phẩm giảm giá sẵn. Khi thêm một sản phẩm loại trừ vào giỏ, tổng chiết khấu có thể giảm dù tổng giá trị hàng tăng.

Đây không nhất thiết là vi phạm monotonicity vì điều kiện áp dụng của voucher đã thay đổi. Tester cần xác định MR cho:
- Tổng giá trị hàng trước voucher.
- Giá trị đủ điều kiện.
- Mức giảm giá.
- Tổng tiền phải trả.

Mỗi đại lượng có thể có quan hệ khác nhau.

## 9. Phân biệt tăng giảm của đầu vào và đầu ra nghiệp vụ

Một lỗi thiết kế test thường gặp là dùng từ “tăng” hoặc “giảm” mà không xác định đại lượng nào đang được so sánh.

Ví dụ với chương trình chiết khấu:

- Giá trị giỏ hàng tăng.
- Tỷ lệ chiết khấu tăng hoặc giữ nguyên.
- Số tiền chiết khấu tăng.
- Tổng tiền phải trả tăng hoặc giảm.

Đây là bốn đại lượng khác nhau.

### 9.1. Ví dụ chiết khấu theo phần trăm

Giả sử chiết khấu 10% cho toàn bộ giỏ hàng đủ điều kiện:

\[
discount = 0.1 \times eligibleSubtotal
\]

Khi eligibleSubtotal tăng, discount tăng theo tỷ lệ nếu không có mức trần và không có thay đổi điều kiện.

Tổng tiền phải trả:

\[
payable = subtotal - discount
\]

Nếu chỉ tăng eligibleSubtotal và tỷ lệ cố định 10%, payable vẫn tăng, nhưng tốc độ tăng khác subtotal. Nếu voucher có mức giảm tối đa, quan hệ sẽ thay đổi khi chạm trần.

### 9.2. Ví dụ tỷ lệ giảm theo bậc

Một chính sách có thể tăng tỷ lệ chiết khấu theo giá trị đơn:

| Giá trị đủ điều kiện | Tỷ lệ giảm |
|---|---:|
| Dưới 500.000 | 0% |
| Từ 500.000 đến dưới 1.000.000 | 5% |
| Từ 1.000.000 trở lên | 10% |

Khi giá trị đơn tăng qua ngưỡng, tỷ lệ giảm có thể tăng theo bậc. Nhưng số tiền phải trả không nhất thiết giảm khi giá trị đơn tăng, vì phần hàng mua thêm vẫn có giá.

Test cần kiểm tra riêng:
- Tỷ lệ chiết khấu không giảm khi giá trị đủ điều kiện tăng, nếu đó là quy tắc.
- Số tiền chiết khấu đúng theo tỷ lệ và mức trần.
- Tổng tiền phải trả đúng công thức.
- Biên của mỗi bậc được áp dụng đúng.

## 10. Giới hạn do làm tròn, độ chính xác và đơn vị

Quan hệ toán học trên số thực có thể không giữ nguyên khi hệ thống làm việc với số nguyên, decimal, tiền tệ hoặc định dạng hiển thị.

### 10.1. Làm tròn

Giả sử thuế được tính:

\[
tax = round(amount \times rate)
\]

Khi amount tăng gấp đôi, tax sau làm tròn có thể chênh một đơn vị so với hai lần tax ban đầu. Vì vậy, MR cần xác định:
- Làm tròn ở từng dòng hay trên tổng.
- Quy tắc half-up, half-even hoặc quy tắc khác.
- Đơn vị nhỏ nhất được phép.
- Dung sai được chấp nhận.

Không tự đặt dung sai chỉ để test pass. Dung sai phải dựa trên quy tắc tài chính hoặc đặc tả.

### 10.2. Đơn vị và chuyển đổi

Một quan hệ tăng giảm chỉ có ý nghĩa khi đơn vị nhất quán. Ví dụ:
- 1 kg và 1.000 g biểu diễn cùng khối lượng.
- 1 giờ và 60 phút biểu diễn cùng thời lượng.
- Giá trị tiền ở hai loại tiền tệ không thể so sánh trực tiếp nếu chưa có tỷ giá và thời điểm quy đổi.

Có thể tạo MR cho chuyển đổi đơn vị:

\[
convert(kg \times 1000, g) = convert(kg, kg)
\]

Nhưng cần xác định độ chính xác và quy tắc làm tròn ở đích.

### 10.3. Tràn số và giới hạn kỹ thuật

Khi đầu vào tăng rất lớn, kiểu dữ liệu có thể tràn, mất độ chính xác hoặc bị từ chối. Quan hệ đơn điệu trên miền nghiệp vụ không được kéo dài vượt miền kỹ thuật hợp lệ.

Cần xác định:
- Miền giá trị hợp lệ.
- Kiểu số và độ chính xác.
- Giá trị lớn nhất được chấp nhận.
- Hành vi khi vượt giới hạn.
- Có dùng decimal hoặc số nguyên theo đơn vị nhỏ nhất không.

## 11. Quan hệ trên dữ liệu nhiều chiều

Nhiều chức năng có nhiều biến đầu vào và không thể áp dụng một quan hệ đơn giản cho toàn bộ dữ liệu.

### 11.1. Chọn một chiều để biến đổi

Với hàm \(f(x_1, x_2, \ldots, x_n)\), chọn một biến \(x_i\) để thay đổi, giữ các biến còn lại cố định:

\[
x_i' \ge x_i
\]

Sau đó xác định quan hệ giữa:

\[
f(x_1,\ldots,x_i,\ldots,x_n)
\]

và

\[
f(x_1,\ldots,x_i',\ldots,x_n)
\]

Ví dụ, trong tính phí vận chuyển, có thể kiểm tra:
- Khối lượng tăng, giữ nguyên khu vực và phương thức giao.
- Khoảng cách tăng, giữ nguyên khối lượng và vùng giá.
- Số kiện tăng, giữ nguyên loại dịch vụ và điều kiện đóng gói.

Không thay đổi tất cả biến cùng lúc nếu mục tiêu là xác minh quan hệ theo một chiều.

### 11.2. Tương tác giữa các biến

Có thể có quy tắc khiến quan hệ phụ thuộc vào một biến khác. Ví dụ, phí tăng theo khoảng cách ở giao hàng tiêu chuẩn nhưng giữ nguyên trong gói giao hàng trọn gói.

Khi đó, MR cần điều kiện:

\[
service = STANDARD \Rightarrow fee(distance_2) \ge fee(distance_1)
\]

Quan hệ khác có thể áp dụng cho service = FLAT_RATE.

### 11.3. Dùng bảng quyết định để quản lý điều kiện

| Dịch vụ | Khu vực | Trọng lượng | Quan hệ cần kiểm tra |
|---|---|---|---|
| STANDARD | Trong vùng | Tăng | Phí không giảm |
| STANDARD | Ngoài vùng | Tăng | Phí không giảm trong miền được hỗ trợ |
| FLAT_RATE | Trong vùng | Tăng | Phí giữ nguyên trong giới hạn gói |
| FLAT_RATE | Ngoài vùng | Tăng | Có thể không áp dụng hoặc phụ phí theo chính sách |

Bảng này cho thấy cùng một phép biến đổi có thể tạo quan hệ khác nhau tùy điều kiện. Cần xác nhận từng ô theo yêu cầu.

## 12. Thiết kế metamorphic relation có thể kiểm chứng

Một MR hữu ích cần được viết đủ chính xác để tester khác có thể tạo đầu vào, thực thi và đánh giá kết quả.

### 12.1. Các thành phần bắt buộc

| Thành phần | Nội dung |
|---|---|
| MR ID | Mã định danh quan hệ |
| Mục tiêu | Thuộc tính cần kiểm tra |
| Hàm hoặc chức năng | Đầu ra được quan sát |
| Source input | Đầu vào nguồn |
| Transformation | Phép biến đổi đầu vào |
| Preconditions | Điều kiện áp dụng |
| Expected relation | Quan hệ giữa các kết quả |
| Tolerance | Dung sai nếu có căn cứ |
| Observable outputs | Đại lượng cần so sánh |
| Evidence | Dữ liệu và kết quả của cả hai lần chạy |
| Requirement / Rule | Nguồn xác nhận quan hệ |

### 12.2. Phân biệt phép biến đổi và quan hệ kết quả

Phép biến đổi nói đầu vào thay đổi như thế nào. MR nói đầu ra phải liên hệ ra sao.

Ví dụ:

- Transformation: nhân số lượng sản phẩm đủ điều kiện lên 2 lần.
- Preconditions: đơn giá, danh mục, trạng thái, voucher và cấu hình giữ nguyên; không có mức trần; số lượng mới hợp lệ.
- Expected relation: subtotal trước giảm giá tăng gấp đôi.

Nếu chỉ ghi “test số lượng tăng gấp đôi” mà không ghi expected relation, test chưa có oracle.

### 12.3. Một MR có thể có nhiều phép biến đổi

Ví dụ kiểm tra tính đơn điệu có thể dùng:
- Tăng đầu vào một đơn vị.
- Tăng đầu vào theo tỷ lệ.
- Chọn giá trị ngẫu nhiên lớn hơn.
- Tăng đến sát ngưỡng.
- Tăng vượt mức trần.

Mỗi phép biến đổi cần giữ điều kiện áp dụng. Không nên gộp các kết quả khác nhau vào một assertion mơ hồ.

## 13. Quy trình thiết kế test theo quan hệ tăng giảm, tỷ lệ và giới hạn

Có thể áp dụng quy trình sau để chuyển quy tắc nghiệp vụ thành test.

### Bước 1: Xác định đại lượng đầu vào và đầu ra

Ghi rõ biến nào được thay đổi và đại lượng nào được quan sát. Phân biệt subtotal, discount, fee, tax, payable, quota, count hoặc score.

### Bước 2: Xác nhận quy tắc từ nguồn có thẩm quyền

Lấy quan hệ từ yêu cầu, công thức đã phê duyệt, hợp đồng API, chính sách hoặc chủ sở hữu nghiệp vụ. Không suy ra quy tắc chỉ từ hành vi hiện tại của phần mềm.

### Bước 3: Xác định miền áp dụng

Ghi điều kiện hợp lệ, loại khách hàng, trạng thái, khu vực, cấu hình, ngưỡng, mức trần, mức sàn và ngoại lệ.

### Bước 4: Chọn loại quan hệ

Xác định quan hệ là:
- Không giảm hoặc không tăng.
- Tăng/giảm nghiêm ngặt.
- Tỷ lệ thuận hoặc tỷ lệ nghịch.
- Tuyến tính có hệ số chặn.
- Bất biến.
- Bị chặn trong khoảng.
- Quan hệ từng đoạn hoặc có điều kiện.

### Bước 5: Chọn đầu vào nguồn

Chọn giá trị đại diện trong miền hợp lệ, bao gồm vùng thấp, giữa, cao và các trạng thái cần thiết.

### Bước 6: Tạo đầu vào biến đổi

Áp dụng phép biến đổi có kiểm soát. Giữ các yếu tố khác cố định hoặc ghi rõ những yếu tố thay đổi đồng thời.

### Bước 7: Xác định expected relation

Viết bất đẳng thức, tỷ lệ, phép bằng hoặc khoảng dung sai cụ thể. Không dùng mô tả như “kết quả hợp lý” hoặc “tăng tương ứng” nếu chưa định lượng được.

### Bước 8: Kiểm tra biên và điều kiện chuyển miền

Tạo test sát dưới, đúng tại và sát trên ngưỡng; kiểm tra mức trần, mức sàn và điều kiện đủ tư cách.

### Bước 9: Thực thi cặp hoặc chuỗi test

Chạy đầu vào nguồn và các biến thể trong cùng cấu hình. Ghi kết quả, trạng thái, thời điểm và dữ liệu phụ thuộc.

### Bước 10: Đánh giá và truy vết

So sánh kết quả với MR, phân loại pass/fail/blocked, lưu bằng chứng và liên kết Requirement ID, Rule ID, MR ID và Test Case ID.

## 14. Ví dụ xuyên suốt: tính phí sử dụng có miễn phí và mức trần

Giả sử một dịch vụ tính phí theo số đơn vị sử dụng trong kỳ:

- 100 đơn vị đầu tiên miễn phí.
- Mỗi đơn vị vượt mức miễn phí có giá 200 đồng.
- Tổng phí không vượt quá 10.000 đồng.
- Chỉ tính phí với tài khoản ACTIVE.
- Đơn vị sử dụng phải là số nguyên không âm.

Hàm tính phí:

\[
billable(u) = \max(0, u - 100)
\]

\[
fee(u) = \min(10.000, 200 \times billable(u))
\]

### 14.1. Miền và các đoạn áp dụng

| Miền số đơn vị u | Công thức | Hành vi |
|---|---|---|
| 0 đến 100 | 0 | Miễn phí |
| 101 đến 149 | 200 × (u − 100) | Tăng tuyến tính |
| Từ 150 trở lên | 10.000 | Chạm mức trần |

Tại 150 đơn vị, phí bằng 10.000 đồng. Với 151 đơn vị, phí vẫn là 10.000 đồng.

### 14.2. Các quan hệ cần kiểm tra

**MR-01 — Không giảm theo số đơn vị**

Với tài khoản ACTIVE và cùng kỳ tính phí:

\[
u_1 \le u_2 \Rightarrow fee(u_1) \le fee(u_2)
\]

**MR-02 — Miễn phí trong ngưỡng**

\[
0 \le u \le 100 \Rightarrow fee(u) = 0
\]

**MR-03 — Tăng theo đơn giá trong miền chưa chạm trần**

Với \(100 < u_1 \le u_2 \le 150\):

\[
fee(u_2)-fee(u_1)=200(u_2-u_1)
\]

**MR-04 — Giới hạn trên**

\[
fee(u) \le 10.000
\]

**MR-05 — Bão hòa sau mức trần**

Với \(u_1 \ge 150\) và \(u_2 \ge u_1\):

\[
fee(u_2)=fee(u_1)=10.000
\]

**MR-06 — Tài khoản không đủ điều kiện**

Nếu chính sách quy định tài khoản không ACTIVE không phát sinh phí, cần kiểm tra đầu ra theo đúng biểu diễn hợp đồng, chẳng hạn trả mã NOT_ELIGIBLE hoặc không tạo charge record. Không mặc định đầu ra phải bằng 0 nếu API dùng trạng thái riêng.

### 14.3. Bộ test biên và biến đổi

| Test ID | Đầu vào nguồn | Đầu vào biến đổi | Quan hệ cần xác minh |
|---|---:|---:|---|
| TC-FEE-01 | 50 | 100 | Cả hai phí bằng 0 |
| TC-FEE-02 | 100 | 101 | Phí tăng từ 0 lên 200 |
| TC-FEE-03 | 120 | 130 | Phí tăng thêm 2.000 |
| TC-FEE-04 | 149 | 150 | Phí tăng thêm 200 |
| TC-FEE-05 | 150 | 151 | Phí giữ nguyên ở 10.000 |
| TC-FEE-06 | 151 | 200 | Phí vẫn không vượt 10.000 |

Các test này vừa kiểm tra quan hệ tăng giảm, vừa kiểm tra ngưỡng miễn phí và mức trần.

### 14.4. Expected result độc lập

Ngoài quan hệ giữa hai lần chạy, cần kiểm tra một số giá trị cụ thể bằng phép tính độc lập:

- u = 100: fee = 0.
- u = 101: fee = 200.
- u = 120: fee = 4.000.
- u = 150: fee = 10.000.
- u = 200: fee = 10.000.

Nếu chỉ kiểm tra quan hệ mà cả hai lần chạy cùng sai theo một cách, test vẫn có thể pass. Một vài giá trị chuẩn độc lập giúp phát hiện lỗi chung của cả hai kết quả.

## 15. Ví dụ khác theo từng dạng quan hệ

### 15.1. Số lượng và tổng tiền

Quy tắc: đơn giá cố định, số lượng nguyên dương, không có chiết khấu hoặc giới hạn.

MR:

\[
subtotal(q_2) \ge subtotal(q_1), \quad q_2 \ge q_1
\]

Nếu đơn giá dương và không có làm tròn theo dòng, có thể yêu cầu tăng nghiêm ngặt khi số lượng tăng.

### 15.2. Khoảng cách và phí giao hàng

Quy tắc: phí tăng theo từng bậc khoảng cách.

- Trong cùng một vùng giá, phí giữ nguyên.
- Khi vượt ngưỡng, phí có thể tăng.
- Với khu vực không phục vụ, không áp dụng công thức phí.

MR cần xét theo từng miền. Không đòi phí tăng ở mọi khoảng cách nếu bảng giá dùng bậc.

### 15.3. Tỷ lệ chiết khấu và số tiền giảm

Quy tắc: phần trăm giảm cố định, không có mức trần.

\[
discount(amount, p) = amount \times p
\]

Khi amount tăng gấp đôi, discount trước làm tròn cũng tăng gấp đôi. Nếu có mức giảm tối đa, quan hệ chỉ đúng trước khi chạm mức trần.

### 15.4. Tập dữ liệu và số lượng kết quả

Quy tắc: đếm số bản ghi thỏa một điều kiện cố định.

Nếu thêm một bản ghi thỏa điều kiện và không thay đổi dữ liệu cũ, count phải tăng đúng một. Nếu thêm bản ghi không thỏa điều kiện, count giữ nguyên.

Đây là hai MR khác nhau. Cần xác định bộ lọc, deduplication và phân trang có ảnh hưởng hay không.

### 15.5. Hạn mức còn lại

Quy tắc: quota còn lại bằng quota được cấp trừ lượng đã sử dụng, không nhỏ hơn 0.

\[
remaining = \max(0, quota - used)
\]

- Tăng used không làm remaining tăng.
- Tăng quota không làm remaining giảm nếu used giữ nguyên.
- remaining không âm.
- Khi used vượt quota, remaining giữ ở 0.

Các quan hệ này kiểm tra cả chiều giảm và giới hạn dưới.

## 16. Quan hệ biến đổi không hợp lệ và các nguyên nhân dễ gây hiểu nhầm

Một test MR có thể fail vì phần mềm sai, nhưng cũng có thể fail vì quan hệ được phát biểu sai hoặc phép biến đổi không giữ các điều kiện cần thiết.

### 16.1. Thay đổi nhiều yếu tố cùng lúc

Nếu tăng số lượng nhưng đồng thời thay đơn giá, voucher và loại khách hàng, không thể quy kết thay đổi kết quả cho số lượng.

Cách xử lý:
- Cô lập một biến.
- Hoặc ghi rõ phép biến đổi nhiều chiều và xây dựng MR cho toàn bộ tổ hợp.
- Kiểm tra điều kiện đủ tư cách trước và sau biến đổi.

### 16.2. Vượt qua ngưỡng hoặc mức trần

Một quan hệ tỷ lệ có thể đúng trước mức trần nhưng sai sau mức trần. Một quan hệ tăng có thể chuyển thành giữ nguyên.

Cách xử lý:
- Xác định miền áp dụng.
- Tách MR theo từng đoạn.
- Kiểm tra biên.
- Không ngoại suy công thức ngoài miền đã xác nhận.

### 16.3. Dữ liệu hoặc trạng thái thay đổi giữa hai lần chạy

Nếu bảng giá, tỷ giá, quota, tồn kho hoặc trạng thái tài khoản thay đổi giữa hai lần chạy, kết quả không còn so sánh được.

Cách xử lý:
- Dùng snapshot hoặc fixture cố định.
- Ghi thời điểm và phiên bản cấu hình.
- Đóng băng các dependency cần thiết.
- Reset trạng thái khi cần.
- Dùng dữ liệu mới tương đương nếu hệ thống không cho phép tái sử dụng.

### 16.4. Sai số số học và làm tròn

Phép nhân hoặc chia có thể tích lũy sai số. Không nên dùng so sánh dấu phẩy động tuyệt đối nếu hợp đồng cho phép sai số.

Cách xử lý:
- Dùng kiểu dữ liệu phù hợp với tiền tệ.
- So sánh theo độ chính xác được quy định.
- Đặt tolerance có căn cứ.
- Kiểm tra quy tắc làm tròn riêng.

### 16.5. MR chỉ đúng với dữ liệu hợp lệ

Nếu phép biến đổi tạo ra dữ liệu ngoài miền, quan hệ có thể không còn ý nghĩa. Ví dụ tăng số lượng từ 999 lên 1.000 khi giới hạn tối đa là 999 sẽ kiểm tra validation, không phải monotonicity trong miền hợp lệ.

Cần phân biệt:
- Test quan hệ trong miền hợp lệ.
- Test từ chối khi vượt giới hạn.
- Test biên tại giá trị tối đa.

## 17. Chọn dữ liệu nguồn và biến đổi có tính đại diện

Một MR có thể đúng trên nhiều điểm nhưng test chỉ dùng một cặp đầu vào thì phạm vi bằng chứng còn hạn chế.

### 17.1. Chọn điểm trong từng miền

Với mỗi miền:
- Chọn một điểm gần đầu miền.
- Chọn một điểm giữa miền.
- Chọn một điểm gần cuối miền.
- Chọn điểm ngay trước, tại và ngay sau biên.
- Chọn điểm sau mức trần hoặc sàn nếu có.

### 17.2. Chọn hệ số biến đổi

Với quan hệ tỷ lệ, có thể thử:
- k = 2 để nhân đôi.
- k = 3 để nhân ba.
- Một hệ số không nguyên nếu miền dữ liệu cho phép.
- Hệ số gần 1 để kiểm tra độ nhạy.
- Hệ số khiến kết quả chạm ngưỡng hoặc mức trần.

Không phải mọi hệ số đều hợp lệ. Nếu số lượng phải là số nguyên, k và đầu vào phải tạo ra số nguyên hợp lệ.

### 17.3. Sinh dữ liệu có kiểm soát

Có thể kết hợp property-based testing để sinh nhiều đầu vào nguồn và phép biến đổi. Mỗi lần chạy cần lưu seed hoặc dữ liệu cụ thể để tái hiện.

Ví dụ thuộc tính không giảm:

~~~javascript
for (const x of generatedValidInputs) {
  const larger = transformToLargerValidInput(x);
  const before = calculate(x);
  const after = calculate(larger);

  assert(after >= before);
}
~~~

Đây là mã minh họa. Hàm transform phải bảo đảm đầu vào sau lớn hơn trong đúng miền áp dụng và các điều kiện khác được giữ cố định.

## 18. Kết hợp quan hệ biến đổi với kỹ thuật test design khác

MR có thể làm oracle quan hệ cho các kỹ thuật test design khác.

| Kỹ thuật | Cách kết hợp |
|---|---|
| Phân lớp tương đương | Xác định miền mà MR đúng và miền có hành vi khác |
| BVA | Chọn các điểm sát ngưỡng để kiểm tra MR có đổi dạng đúng không |
| Decision table | Ghi điều kiện đủ tư cách và các trường hợp loại trừ |
| State transition | Kiểm tra MR chỉ áp dụng ở trạng thái nào |
| Pairwise / t-way | Khám phá tương tác giữa cấu hình khi quan hệ phụ thuộc nhiều tham số |
| Risk-based testing | Ưu tiên quan hệ có tác động tài chính, bảo mật hoặc dữ liệu |
| Property-based testing | Sinh nhiều đầu vào và kiểm tra MR tự động |
| Regression testing | Giữ lại các cặp nguồn–biến đổi đã phát hiện lỗi |

### 18.1. Kết hợp với decision table

Nếu MR chỉ đúng khi tài khoản ACTIVE và voucher còn hiệu lực, decision table giúp phân tách:
- ACTIVE + voucher hợp lệ.
- ACTIVE + voucher hết hạn.
- LOCKED + voucher hợp lệ.
- LOCKED + voucher hết hạn.

Chỉ áp dụng MR ở các hàng đủ điều kiện theo chính sách.

### 18.2. Kết hợp với state transition

Một giao dịch có thể tính phí theo trạng thái PENDING, SUCCEEDED hoặc REFUNDED. Quan hệ tăng giảm có thể chỉ áp dụng trước khi giao dịch được chốt.

Cần ghi trạng thái trước/sau và không so sánh kết quả của hai lần chạy ở trạng thái khác nhau nếu MR không quy định.

### 18.3. Kết hợp với risk-based testing

Ưu tiên MR khi:
- Kết quả ảnh hưởng trực tiếp đến tiền hoặc hạn mức.
- Có nhiều ngưỡng và bậc giá.
- Lỗi có thể gây rò rỉ dữ liệu hoặc sai phân quyền.
- Dữ liệu lớn hoặc nhiều chiều làm oracle cụ thể khó xây dựng.
- Đã có lỗi lịch sử liên quan đến trần, sàn, làm tròn hoặc điều kiện đủ tư cách.

## 19. Báo cáo và truy vết kết quả MR

Một báo cáo tốt cần cho thấy đầu vào nguồn, phép biến đổi, điều kiện áp dụng và quan hệ kết quả. Chỉ ghi “MR pass” là chưa đủ để review.

### 19.1. Mẫu ghi nhận

| Trường | Nội dung |
|---|---|
| MR ID | Mã quan hệ biến đổi |
| Requirement / Rule ID | Yêu cầu hoặc quy tắc nguồn |
| Function / Feature | Hàm hoặc chức năng |
| Relation type | Monotonic, proportional, invariant, bounded, piecewise |
| Source input | Đầu vào nguồn |
| Transformation | Cách biến đổi |
| Preconditions | Miền và điều kiện áp dụng |
| Source output | Kết quả nguồn |
| Follow-up input | Đầu vào sau biến đổi |
| Follow-up output | Kết quả sau biến đổi |
| Expected relation | Bất đẳng thức, tỷ lệ, phép bằng hoặc khoảng |
| Actual relation | Quan hệ thực tế |
| Tolerance | Dung sai và căn cứ |
| Result | Pass, fail, blocked hoặc inconclusive |
| Evidence | Log, response, record và dữ liệu tái hiện |

### 19.2. Phân loại kết quả

- **PASS:** cả hai đầu vào hợp lệ, điều kiện MR thỏa mãn và quan hệ được đáp ứng.
- **FAIL:** điều kiện áp dụng đã thỏa mãn nhưng quan hệ kết quả bị vi phạm.
- **BLOCKED:** không thể thực thi do môi trường, dependency hoặc dữ liệu.
- **INCONCLUSIVE:** chưa xác định được oracle, miền áp dụng hoặc tính ổn định của kết quả.

Không ghi FAIL nếu đầu vào biến đổi nằm ngoài miền áp dụng của MR. Trường hợp đó có thể là một test validation riêng.

### 19.3. Liên kết truy vết

Nên liên kết:

\[
Requirement \rightarrow Rule \rightarrow MR \rightarrow Test\ Case \rightarrow Evidence
\]

Liên kết này cho biết:
- Vì sao quan hệ được yêu cầu.
- Điều kiện nào giới hạn việc áp dụng.
- Test nào kiểm tra quan hệ.
- Bằng chứng nào chứng minh kết quả.
- Khi quy tắc thay đổi, những test nào cần xem xét lại.

## 20. Checklist review quan hệ tăng giảm, tỷ lệ và giới hạn

**Định nghĩa quan hệ**
- Đã xác định rõ đầu vào nào được thay đổi chưa?
- Đầu ra nào được quan sát đã được phân biệt chưa?
- MR có dạng toán học hoặc mô tả kiểm chứng được không?
- Đã phân biệt không giảm với tăng nghiêm ngặt chưa?
- Đã phân biệt monotonicity với proportionality chưa?

**Miền áp dụng**
- Miền dữ liệu hợp lệ đã được ghi chưa?
- Các biến khác có được giữ cố định không?
- Điều kiện đủ tư cách, trạng thái và cấu hình đã rõ chưa?
- Ngưỡng, mức trần, mức sàn và quy tắc từng đoạn đã được xác định chưa?
- Có trường hợp không áp dụng cần biểu diễn riêng không?

**Độ chính xác**
- Quy tắc làm tròn và đơn vị có rõ không?
- Dung sai có căn cứ không?
- Có nguy cơ overflow hoặc mất độ chính xác không?
- Giá trị so sánh có cùng nguồn và cùng thời điểm không?

**Thực thi và truy vết**
- Có đầu vào nguồn và đầu vào biến đổi cụ thể không?
- Có expected relation cho từng cặp hoặc chuỗi không?
- Có kiểm tra ngay dưới, tại và ngay trên ngưỡng không?
- Có bằng chứng cho cả hai kết quả không?
- MR ID, Rule ID, Test Case ID và Evidence có liên kết không?
- Kết quả inconclusive hoặc blocked có được phân biệt với fail không?

## 21. Kết luận

Quan hệ tăng giảm, tỷ lệ và giới hạn áp dụng là những dạng metamorphic relation quan trọng để kiểm tra cách kết quả phản ứng khi đầu vào thay đổi. Monotonicity xác định chiều thay đổi; proportionality xác định quan hệ theo hệ số; bất biến mô tả điều không đổi; floor, cap và các quy tắc từng đoạn xác định vùng kết quả bị giới hạn.

Các quan hệ này chỉ có giá trị khi miền áp dụng và tiền điều kiện được nêu rõ. Tester cần phân biệt đại lượng đầu vào với đầu ra, giữ các yếu tố khác ổn định, xác định ngưỡng và điều kiện đủ tư cách, đồng thời xử lý chính xác làm tròn và đơn vị. Khi mỗi MR có ID, phép biến đổi, expected relation, bằng chứng và liên kết tới quy tắc nghiệp vụ, nhóm có thể kiểm tra nhiều trường hợp mà không cần tính trước mọi kết quả cụ thể, đồng thời tránh ngoại suy một quy luật ra ngoài phạm vi mà nó thực sự đúng.
