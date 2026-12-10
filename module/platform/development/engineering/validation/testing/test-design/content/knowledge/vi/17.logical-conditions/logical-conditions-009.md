# Giữ khả năng giải thích vì sao từng test cần xuất hiện

Một bộ test có thể chạy ổn định và đạt nhiều chỉ số bao phủ nhưng vẫn khó đánh giá nếu không ai giải thích được vì sao từng test được đưa vào. Khi yêu cầu thay đổi, nhóm không biết test nào cần sửa; khi một test thất bại, người đọc không biết quy tắc nào đang được bảo vệ; khi muốn loại test trùng lặp, nhóm không biết test đó có đóng góp riêng hay không.

Mỗi test case cần có một lý do tồn tại rõ ràng. Lý do đó phải liên kết được với yêu cầu, quy tắc nghiệp vụ, điều kiện logic, rủi ro hoặc lỗi đã biết. Nó giải thích điều gì sẽ được phát hiện nếu hành vi sai và vì sao dữ liệu được chọn có thể kiểm tra hành vi đó.

Bài học này tập trung vào khả năng giải thích và truy vết của test case trong thiết kế điều kiện logic. Nội dung giúp người kiểm thử phân rã biểu thức điều kiện, chọn các trường hợp có mục tiêu, giải thích vai trò của từng test, nhận diện test trùng lặp và duy trì lý do kiểm thử khi yêu cầu hoặc mã nguồn thay đổi.

## 1. Một test cần trả lời được câu hỏi “Vì sao?”

Một test case không chỉ là dữ liệu đầu vào và các bước thao tác. Người đọc cần hiểu mục tiêu kiểm tra, quy tắc được bảo vệ và bằng chứng cho thấy hành vi đúng.

Ví dụ, một test có tên test_discount_01 và dữ liệu giỏ hàng 600.000 VND chưa giải thích được nó tồn tại để kiểm tra điều gì. Test có thể đang kiểm tra ngưỡng giảm giá, trạng thái tài khoản, hiệu lực mã hoặc phép tính tiền. Nếu không ghi rõ mục tiêu, người khác khó biết test có thể được thay thế hay cần giữ riêng.

Một test có thể được giải thích bằng các câu hỏi:

- **Quy tắc nào?** Yêu cầu hoặc điều kiện logic nào được bảo vệ?
- **Vì sao dữ liệu này?** Giá trị đại diện cho lớp tương đương, giá trị biên, trạng thái hoặc tổ hợp điều kiện nào?
- **Điều gì cần xảy ra?** Kết quả mong đợi nào được xác minh?
- **Lỗi nào sẽ bị phát hiện?** Nếu một điều kiện, toán tử hoặc hành động bị thay đổi, test có thất bại không?
- **Test đóng góp gì?** Nó bao phủ điều kiện, nhánh, quy tắc, chuyển tiếp hoặc rủi ro nào?
- **Vì sao cần test riêng?** Mục tiêu của nó có khác test hiện có hay không?

Một lý do tốt có thể ngắn, nhưng phải cụ thể. Ví dụ: “Kiểm tra tài khoản đang hoạt động là điều kiện bắt buộc để áp dụng mã giảm giá; test phải từ chối khi tài khoản bị khóa dù các điều kiện còn lại đều đạt.”

## 2. Bắt đầu từ yêu cầu và biểu thức logic

Một yêu cầu nghiệp vụ thường chứa nhiều điều kiện. Trước khi viết test, hãy chuyển yêu cầu thành các điều kiện có thể đánh giá.

Giả sử hệ thống chỉ áp dụng mã giảm giá khi:

1. Tài khoản đang hoạt động.
2. Giá trị hàng hóa đạt ít nhất 500.000 VND.
3. Mã giảm giá còn hiệu lực.
4. Khách hàng chưa sử dụng mã.

Đặt các biến Boolean:

- A: Tài khoản đang hoạt động.
- B: Giá trị hàng hóa đạt ngưỡng.
- C: Mã còn hiệu lực.
- D: Khách hàng chưa sử dụng mã.

Quyết định áp dụng mã có thể biểu diễn:

\[
Decision = A \land B \land C \land D
\]

Khi mọi điều kiện đều đúng, quyết định là đúng và hệ thống áp dụng mã. Nếu một điều kiện sai, quyết định tổng thể là sai. Tuy nhiên, chỉ biểu thức logic chưa mô tả hết cách hệ thống phản hồi khi nhiều điều kiện cùng sai. Nếu thứ tự ưu tiên thông báo có ý nghĩa, cần mô hình hóa riêng.

### 2.1. Tách điều kiện độc lập

Một điều kiện nên có ý nghĩa rõ và có thể thay đổi độc lập trong phạm vi nghiệp vụ. Tránh gộp “tài khoản hợp lệ” thành một biến nếu nó thực chất gồm trạng thái hoạt động, quyền sử dụng mã và trạng thái xác minh, trong khi các thành phần đó có thể dẫn đến kết quả khác nhau.

Ví dụ:

| Điều kiện | Câu hỏi cần xác định | Nguồn dữ liệu |
|---|---|---|
| A – Tài khoản hoạt động | Tài khoản có đang ở trạng thái cho phép giao dịch? | Hồ sơ tài khoản |
| B – Đạt ngưỡng | Tổng giá trị hàng hóa có từ 500.000 VND? | Giỏ hàng sau quy tắc tính giá |
| C – Mã còn hiệu lực | Mã có được kích hoạt và còn trong thời hạn? | Dữ liệu chương trình khuyến mãi |
| D – Chưa sử dụng | Khách hàng đã dùng mã trong phạm vi áp dụng chưa? | Lịch sử sử dụng mã |

Nếu một điều kiện phụ thuộc vào điều kiện khác, hãy ghi nhận quan hệ đó. Ví dụ, không thể kiểm tra lịch sử sử dụng mã nếu mã không tồn tại. Điều này ảnh hưởng đến việc tạo dữ liệu và tính khả thi của tổ hợp.

### 2.2. Phân biệt điều kiện, quyết định và hành động

Ba khái niệm này cần được ghi riêng:

- **Điều kiện:** sự kiện hoặc thuộc tính được đánh giá, như tài khoản đang hoạt động.
- **Quyết định:** kết quả của biểu thức logic, như cho phép áp dụng mã.
- **Hành động:** tác động hệ thống thực hiện, như tính giảm giá và cập nhật tổng thanh toán.

Một test chỉ kiểm tra quyết định tổng thể có thể bỏ qua hành động tính tiền. Một test chỉ kiểm tra hành động ở luồng thành công có thể không chứng minh các điều kiện từ chối được áp dụng đúng. Hãy xác định test cần bảo vệ phần nào.

## 3. Tạo lý do kiểm thử cho từng tổ hợp điều kiện

Khi biểu thức có nhiều điều kiện, không nên chọn dữ liệu ngẫu nhiên. Mỗi tổ hợp được chọn cần trả lời một câu hỏi cụ thể về điều kiện hoặc quyết định.

Với biểu thức \(A \land B\), bảng chân trị là:

| A | B | Quyết định A AND B |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Sai | Đúng | Sai |
| Sai | Sai | Sai |

Nếu mục tiêu chỉ là kiểm tra quyết định có thể trả về đúng và sai, có thể cần ít trường hợp hơn bốn tổ hợp. Nếu mục tiêu là chứng minh từng điều kiện độc lập ảnh hưởng đến quyết định, cần chọn test có chủ đích hơn.

Ví dụ, ba test:

| Test | A | B | Quyết định | Lý do cần có |
|---|---|---|---|---|
| TC-AND-01 | Đúng | Đúng | Đúng | Xác minh luồng được phép khi mọi điều kiện đạt |
| TC-AND-02 | Sai | Đúng | Sai | Xác minh riêng A là điều kiện bắt buộc |
| TC-AND-03 | Đúng | Sai | Sai | Xác minh riêng B là điều kiện bắt buộc |

Trong tập này, mỗi điều kiện được thay đổi độc lập so với trường hợp cơ sở A=Đúng, B=Đúng. Đây là cách giải thích trực quan cho mục tiêu MC/DC với hai điều kiện độc lập trong ví dụ đơn giản.

Trường hợp A=Sai, B=Sai vẫn có thể cần nếu nghiệp vụ quy định phản hồi khi cả hai cùng sai, hoặc nếu có rủi ro về ưu tiên lỗi. Nhưng nó không tự động cần thiết chỉ vì còn một dòng trong bảng chân trị.

## 4. Giải thích test bằng Condition Coverage và MC/DC

Condition coverage và Modified Condition/Decision Coverage (MC/DC) là những tiêu chí khác nhau. Chúng có thể giúp giải thích vì sao một test được chọn, nhưng cần dùng đúng định nghĩa.

### 4.1. Condition coverage

Condition coverage yêu cầu mỗi điều kiện Boolean riêng lẻ nhận cả giá trị đúng và sai ít nhất một lần trong tập test.

Với quyết định \(A \land B\), hai test sau chưa đủ:

| Test | A | B | Kết quả |
|---|---|---|---|
| TC-COND-01 | Đúng | Đúng | Đúng |
| TC-COND-02 | Sai | Sai | Sai |

A đã có cả đúng và sai; B cũng đã có cả đúng và sai. Vì vậy, condition coverage có thể đạt. Nhưng hai điều kiện luôn thay đổi cùng nhau, nên chưa chứng minh được tác động độc lập của từng điều kiện đến quyết định.

Điểm này cho thấy chỉ ghi “đạt condition coverage” chưa giải thích đầy đủ bộ test có kiểm tra sự độc lập của điều kiện hay không.

### 4.2. MC/DC trong ví dụ hai điều kiện

MC/DC yêu cầu chứng minh mỗi điều kiện con có thể làm thay đổi kết quả quyết định khi các điều kiện còn lại được giữ phù hợp và không đổi.

Với \(Decision = A \land B\), một tập test minh họa là:

| Test | A | B | Decision | Mục đích |
|---|---|---|---|---|
| TC-MCDC-01 | Đúng | Đúng | Đúng | Trường hợp cơ sở |
| TC-MCDC-02 | Sai | Đúng | Sai | Chỉ thay A, chứng minh A ảnh hưởng |
| TC-MCDC-03 | Đúng | Sai | Sai | Chỉ thay B, chứng minh B ảnh hưởng |

So sánh TC-MCDC-01 với TC-MCDC-02 cho thấy thay A làm quyết định đổi từ đúng sang sai khi B giữ nguyên. So sánh TC-MCDC-01 với TC-MCDC-03 cho thấy thay B cũng làm quyết định đổi.

Trong các biểu thức phức tạp, tiêu chuẩn MC/DC có thể có quy tắc cụ thể về điều kiện độc lập, masking và cách xử lý biểu thức có short-circuit. Hãy theo đúng tiêu chuẩn hoặc công cụ được dự án áp dụng; bảng trên chỉ minh họa trường hợp đơn giản.

### 4.3. Không thêm test chỉ vì còn một tổ hợp Boolean

Mục tiêu kiểm thử phải quyết định tổ hợp nào cần thiết. Một tổ hợp bổ sung có thể đáng giữ nếu:

- Nó kiểm tra một thông báo hoặc hành động khác.
- Nó kích hoạt quy tắc ưu tiên khi nhiều điều kiện sai.
- Nó đại diện cho một lớp dữ liệu hoặc trạng thái có rủi ro riêng.
- Nó kiểm tra một giá trị biên hoặc lỗi đã từng xảy ra.
- Nó cần thiết theo tiêu chuẩn bao phủ đã cam kết.

Nếu tổ hợp không tạo thêm bằng chứng có ý nghĩa, hãy ghi rõ nó không được chọn và lý do. Không cần biến mọi dòng của bảng chân trị thành một test case chỉ để có đủ số lượng.

## 5. Ví dụ đầy đủ: giải thích bộ test áp dụng mã giảm giá

Dùng bốn điều kiện A, B, C, D đã xác định ở phần trước:

\[
Decision = A \land B \land C \land D
\]

Giả sử quy tắc đã được xác nhận: mã chỉ được áp dụng khi cả bốn điều kiện đều đạt. Nếu có nhiều điều kiện không đạt, hệ thống trả lý do đầu tiên theo thứ tự A, B, C, D.

### 5.1. Tập test cơ sở

| Test ID | A | B | C | D | Kết quả mong đợi | Vì sao cần test |
|---|---|---|---|---|---|---|
| TC-DISC-01 | Đúng | Đúng | Đúng | Đúng | Áp dụng giảm giá | Xác minh trường hợp mọi điều kiện đạt |
| TC-DISC-02 | Sai | Đúng | Đúng | Đúng | Từ chối do tài khoản | Chứng minh A là điều kiện bắt buộc |
| TC-DISC-03 | Đúng | Sai | Đúng | Đúng | Từ chối do ngưỡng | Chứng minh B là điều kiện bắt buộc |
| TC-DISC-04 | Đúng | Đúng | Sai | Đúng | Từ chối do mã hết hiệu lực | Chứng minh C là điều kiện bắt buộc |
| TC-DISC-05 | Đúng | Đúng | Đúng | Sai | Từ chối do đã sử dụng | Chứng minh D là điều kiện bắt buộc |

Bộ năm test này có một trường hợp cơ sở và bốn trường hợp thay đổi từng điều kiện. Mỗi test có một đóng góp rõ ràng: TC-DISC-01 xác minh quyết định chấp nhận; mỗi test còn lại xác minh một điều kiện bắt buộc.

### 5.2. Dữ liệu và assertion cụ thể

| Test ID | Dữ liệu chính | Assertion quan trọng |
|---|---|---|
| TC-DISC-01 | Tài khoản hoạt động; giỏ 600.000 VND; mã còn hạn; chưa dùng | Mã được chấp nhận; giảm đúng 60.000 VND; phí vận chuyển không bị giảm nếu quy tắc quy định |
| TC-DISC-02 | Tài khoản bị khóa; các điều kiện khác đạt | Mã bị từ chối; lý do tài khoản; không thay đổi tổng tiền |
| TC-DISC-03 | Giỏ 499.999 VND; các điều kiện khác đạt | Mã bị từ chối do chưa đạt ngưỡng |
| TC-DISC-04 | Mã đã hết hạn; các điều kiện khác đạt | Mã bị từ chối do hết hạn |
| TC-DISC-05 | Lịch sử cho thấy khách đã dùng mã; các điều kiện khác đạt | Mã bị từ chối do đã sử dụng; không ghi nhận lần dùng mới |

Nếu ngưỡng là “từ 500.000 VND trở lên”, TC-DISC-03 chỉ kiểm tra phía dưới ngưỡng. Cần thêm trường hợp đúng 500.000 VND nếu chưa có test xác minh biên. Lý do bổ sung phải ghi rõ: bảo vệ toán tử bao gồm biên, không chỉ tăng coverage.

### 5.3. Khi nhiều điều kiện cùng sai

Giả sử tài khoản bị khóa và mã cũng đã hết hạn. Theo thứ tự ưu tiên A trước C, hệ thống phải trả lý do tài khoản. Một test riêng có thể được thêm:

| Test ID | A | B | C | D | Kết quả mong đợi | Lý do |
|---|---|---|---|---|---|---|
| TC-DISC-06 | Sai | Đúng | Sai | Đúng | Từ chối do tài khoản | Kiểm tra thứ tự ưu tiên khi nhiều điều kiện cùng sai |

TC-DISC-06 không nhằm chứng minh A là điều kiện bắt buộc; TC-DISC-02 đã làm việc đó. Test mới kiểm tra quy tắc ưu tiên thông báo. Nếu hệ thống không cam kết thứ tự ưu tiên, không nên đặt assertion cho lý do cụ thể này.

## 6. Viết phần “Lý do kiểm thử” trong test case

Một phần lý do kiểm thử (test rationale) nên giải thích mục tiêu, căn cứ và đóng góp của test. Nó không cần lặp lại toàn bộ bước thực hiện.

Mẫu nội dung:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Requirement / Rule ID | Test xuất phát từ yêu cầu hoặc quy tắc nào? |
| Điều kiện logic | Điều kiện hoặc quyết định nào đang được kiểm tra? |
| Mục tiêu | Test cần chứng minh điều gì? |
| Lựa chọn dữ liệu | Vì sao chọn giá trị hoặc trạng thái này? |
| Kết quả cần phân biệt | Hành vi đúng khác hành vi sai ở điểm nào? |
| Rủi ro / lỗi liên quan | Lỗi nào sẽ được phát hiện hoặc ngăn ngừa? |
| Đóng góp bao phủ | Điều kiện, nhánh, tổ hợp hoặc chuyển tiếp nào được bao phủ? |
| Quan hệ với test khác | Test này bổ sung điều gì mà test hiện có chưa chứng minh? |

Ví dụ viết ngắn gọn:

**TC-DISC-03 — Từ chối mã khi giỏ hàng thấp hơn ngưỡng**

- **Requirement ID:** REQ-DISC-02.
- **Điều kiện:** B – Tổng giá trị hàng hóa đạt ít nhất 500.000 VND.
- **Lý do kiểm thử:** Xác minh điều kiện ngưỡng là bắt buộc và việc không đạt B làm quyết định áp dụng mã trở thành sai khi các điều kiện khác đều đạt.
- **Dữ liệu:** 499.999 VND; tài khoản hoạt động; mã còn hạn; khách chưa sử dụng mã.
- **Kết quả mong đợi:** Mã bị từ chối do chưa đạt ngưỡng; tổng tiền không bị giảm.
- **Đóng góp:** Nhánh B sai trong quyết định áp dụng mã; lớp dữ liệu dưới ngưỡng.
- **Lỗi có thể phát hiện:** Toán tử ngưỡng bị đổi hoặc điều kiện B bị bỏ qua.

Lý do này cho phép người đọc hiểu tại sao test cần có và điều gì sẽ mất nếu xóa nó.

## 7. Phân biệt mục tiêu test với tên test và bước thực hiện

Tên test tốt giúp nhận diện hành vi, nhưng không thay thế phần lý do. Tương tự, các bước thực hiện mô tả cách chạy test chứ không giải thích vì sao test cần xuất hiện.

Ví dụ:

- Tên yếu: test_discount_03.
- Tên mô tả hành vi: test_rejects_discount_when_cart_is_below_minimum.
- Lý do: “Kiểm tra điều kiện B là bắt buộc bằng cách giữ A, C, D đúng và chỉ làm B sai.”
- Bước thực hiện: “Tạo giỏ 499.999 VND, đăng nhập bằng tài khoản hoạt động, nhập mã còn hạn và gửi yêu cầu áp dụng.”

Một test case hoàn chỉnh cần cả ba: tên dễ hiểu, lý do kiểm thử và các bước thực hiện có thể tái hiện.

## 8. Chọn test tối thiểu nhưng vẫn giải thích được

Khi có nhiều điều kiện, số tổ hợp tăng theo cấp số nhân. Không phải lúc nào cũng cần kiểm tra mọi tổ hợp. Có thể chọn tập test theo tiêu chí bao phủ và rủi ro, nhưng mỗi test được giữ phải có đóng góp rõ.

Các cách chọn thường dùng:

- **Trường hợp cơ sở:** mọi điều kiện đạt để xác minh hành vi chấp nhận.
- **Thay đổi từng điều kiện:** giữ các điều kiện khác ổn định và thay một điều kiện để chứng minh tác động.
- **Giá trị biên:** kiểm tra ngay dưới, đúng tại và ngay trên ngưỡng.
- **Bảng quyết định:** bao phủ từng quy tắc có hành động khác nhau.
- **Pairwise hoặc t-way:** bao phủ tương tác giữa các tham số khi có cơ sở.
- **Kiểm thử theo rủi ro:** thêm trường hợp cho tương tác có hậu quả lớn.
- **Hồi quy lỗi:** giữ test tái hiện lỗi đã xảy ra.

### 8.1. Mỗi test nên có đóng góp có thể chỉ ra

Có thể lập ma trận:

| Test ID | Yêu cầu | Điều kiện / tổ hợp | Lớp dữ liệu | Rủi ro | Đóng góp riêng |
|---|---|---|---|---|---|
| TC-DISC-01 | REQ-DISC-01 | A,B,C,D đều đúng | Miền hợp lệ | Cao | Chứng minh luồng áp dụng |
| TC-DISC-02 | REQ-ACC-01 | A sai, B,C,D đúng | Tài khoản bị khóa | Cao | Chứng minh chặn theo trạng thái tài khoản |
| TC-DISC-03 | REQ-DISC-02 | B sai, A,C,D đúng | Dưới ngưỡng | Trung bình | Chứng minh điều kiện giá trị giỏ |
| TC-DISC-04 | REQ-DISC-03 | C sai, A,B,D đúng | Mã hết hạn | Cao | Chứng minh kiểm tra hiệu lực |
| TC-DISC-05 | REQ-DISC-04 | D sai, A,B,C đúng | Mã đã dùng | Cao | Chứng minh giới hạn sử dụng |

Khi rà soát, hãy chỉ ra test nào chứng minh điều kiện hoặc quy tắc nào. Nếu hai test có cùng đầu vào logic và cùng assertion, cần kiểm tra xem chúng có khác nhau ở kênh, trạng thái, rủi ro hoặc yêu cầu tích hợp hay không.

### 8.2. Không loại test chỉ vì có phần bao phủ trùng

Hai test có thể bao phủ cùng một nhánh nhưng vẫn có lý do giữ riêng:

- Một test kiểm tra API, test kia kiểm tra giao diện.
- Một test xác minh kết quả tính toán, test kia xác minh trạng thái lưu.
- Một test dùng dữ liệu hợp lệ thông thường, test kia tái hiện lỗi hồi quy.
- Một test xác minh quyền người dùng, test kia xác minh quy tắc nghiệp vụ.
- Một test chạy đơn vị, test kia kiểm tra tích hợp qua dịch vụ phụ thuộc.

Trùng một phần bao phủ không đồng nghĩa trùng mục tiêu. Chỉ nên xem xét gộp hoặc loại khi các test thực sự không có đóng góp khác biệt và việc loại bỏ không làm giảm bằng chứng cần thiết.

## 9. Dùng ma trận truy vết để giải thích toàn bộ bộ test

Khả năng giải thích không chỉ nằm trong từng test. Nhóm cần xem được mối quan hệ từ yêu cầu đến điều kiện, test case và bằng chứng thực thi.

Một ma trận truy vết có thể gồm:

| Requirement ID | Rule / Condition ID | Test case | Kết quả cần xác minh | Trạng thái |
|---|---|---|---|---|
| REQ-DISC-01 | RULE-DISC-01 | TC-DISC-01 | Áp dụng giảm giá đúng | Đã thiết kế |
| REQ-ACC-01 | COND-A | TC-DISC-02 | Từ chối tài khoản bị khóa | Đã thiết kế |
| REQ-DISC-02 | COND-B | TC-DISC-03 | Từ chối dưới ngưỡng | Đã thiết kế |
| REQ-DISC-03 | COND-C | TC-DISC-04 | Từ chối mã hết hạn | Đã thiết kế |
| REQ-DISC-04 | COND-D | TC-DISC-05 | Từ chối mã đã sử dụng | Đã thiết kế |
| REQ-DISC-05 | RULE-PRIORITY-01 | TC-DISC-06 | Trả đúng lý do ưu tiên | Đã thiết kế |

Trong dự án thực tế, hãy dùng ID yêu cầu và quy tắc đã tồn tại. Không tạo mã giả rồi coi đó là liên kết chính thức. Một test có thể liên kết với nhiều yêu cầu, nhưng cần chỉ rõ assertion nào xác minh từng yêu cầu.

### 9.1. Truy vết hai chiều

Truy vết hai chiều có nghĩa:

- Từ yêu cầu có thể tìm được các test bảo vệ yêu cầu đó.
- Từ test có thể tìm được yêu cầu hoặc rủi ro giải thích lý do tồn tại.

Nếu một yêu cầu không có test, đó là khoảng trống cần đánh giá. Nếu một test không có yêu cầu, rủi ro, lỗi hồi quy hoặc mục tiêu kỹ thuật được ghi nhận, cần xem xét liệu test có thực sự cần thiết.

Không phải mọi test đơn vị đều phải ánh xạ trực tiếp tới một yêu cầu sản phẩm. Một test có thể bảo vệ bất biến nội bộ, hợp đồng thành phần hoặc lỗi kỹ thuật đã biết. Khi đó, hãy ghi loại căn cứ phù hợp thay vì để lý do trống.

## 10. Nhận diện test trùng lặp và test không có lý do

Test trùng lặp là những test không đóng góp thêm bằng chứng cần thiết cho phạm vi đã chọn. Việc nhận diện cần dựa trên mục tiêu, dữ liệu, assertion và bối cảnh thực thi, không chỉ dựa vào tên hoặc số dòng.

Dấu hiệu cần xem xét:

- Hai test dùng cùng dữ liệu, cùng bước và cùng assertion.
- Hai test có tên khác nhau nhưng kiểm tra cùng một điều kiện.
- Một test không có Requirement ID, Rule ID, rủi ro hoặc lỗi hồi quy liên quan.
- Assertion chỉ kiểm tra điều kiện quá chung, không xác minh hành vi.
- Test luôn Pass dù kết quả nghiệp vụ thay đổi.
- Test không thể tạo trạng thái hoặc dữ liệu mà nó mô tả.
- Không ai giải thích được lý do giữ test sau khi yêu cầu đã thay đổi.

### 10.1. Câu hỏi trước khi gộp hoặc xóa test

Trước khi loại một test, hãy hỏi:

1. Test có kiểm tra kênh hoặc lớp tích hợp khác không?
2. Test có bảo vệ một lỗi hồi quy cụ thể không?
3. Test có kiểm tra giá trị biên hoặc trạng thái khác không?
4. Assertion có xác minh một tác động riêng không?
5. Test có cần thiết cho tiêu chí bao phủ hoặc yêu cầu tuân thủ không?
6. Việc xóa test có làm mất bằng chứng dễ chẩn đoán không?
7. Có thể giữ mục tiêu bằng một test khác rõ ràng và ổn định hơn không?

Nếu không có đóng góp riêng, có thể gộp hoặc xóa theo quy trình quản lý test. Hãy cập nhật ma trận truy vết và ghi lý do thay đổi để người khác hiểu quyết định.

### 10.2. Test không có liên kết chưa chắc là test vô ích

Một test thăm dò, test kỹ thuật hoặc test tái hiện lỗi có thể chưa có Requirement ID chính thức. Điều đó không tự động khiến test cần xóa. Hãy ghi mục tiêu kỹ thuật, rủi ro hoặc mã lỗi liên quan và xác định người sở hữu. Vấn đề là thiếu khả năng giải thích, không phải thiếu một loại mã ID cụ thể.

## 11. Giải thích test trong bối cảnh thay đổi yêu cầu

Khi yêu cầu thay đổi, lý do kiểm thử giúp xác định test nào còn đúng, test nào cần sửa và test nào không còn cần thiết.

Ví dụ, ngưỡng giảm giá thay đổi từ 500.000 lên 600.000 VND. Những test liên quan đến điều kiện B cần được rà soát:

- Test ở 499.999 VND vẫn kiểm tra phía dưới ngưỡng.
- Test đúng 500.000 VND không còn kiểm tra biên mới.
- Test ở 600.000 VND trở thành test đúng ngưỡng.
- Test ở 600.001 VND kiểm tra phía trên ngưỡng.
- Test tài khoản bị khóa có thể vẫn giữ nguyên nếu mục tiêu A không thay đổi.

Nếu test chỉ ghi dữ liệu mà không ghi lý do, người sửa có thể thay tất cả số tiền theo cách máy móc và làm mất mục tiêu ban đầu. Rationale giúp cập nhật đúng những trường hợp chịu ảnh hưởng.

### 11.1. Rà soát khi điều kiện logic thay đổi

Khi biểu thức thay đổi từ:

\[
A \land B \land C
\]

sang:

\[
A \land (B \lor C)
\]

ý nghĩa của các test cũng thay đổi. Trước đây, B sai luôn làm quyết định sai; sau thay đổi, C đúng có thể cho phép quyết định đúng dù B sai.

Cần rà soát:

- Test nào kiểm tra B là điều kiện bắt buộc theo logic cũ?
- Test nào kiểm tra C?
- Có tổ hợp mới được phép không?
- Có tổ hợp cũ trở thành bị từ chối không?
- Thông báo hoặc hành động có thay đổi không?
- Các test biên và test hồi quy nào cần cập nhật?

Không nên chỉ cập nhật kết quả mong đợi của test cũ mà không kiểm tra xem mục tiêu của nó còn phù hợp không.

## 12. Dùng lý do kiểm thử để hỗ trợ phân tích lỗi

Khi test thất bại, rationale giúp xác định phạm vi điều tra. Nếu test được viết để chứng minh “điều kiện C sai phải chặn quyết định”, lỗi có thể nằm ở dữ liệu mã, thời gian, cách đánh giá hiệu lực hoặc thứ tự kiểm tra.

Một báo cáo lỗi có thể ghi:

- Test ID và Requirement ID.
- Điều kiện hoặc quy tắc đang được kiểm tra.
- Giá trị thực tế của từng điều kiện.
- Quyết định và hành động mong đợi.
- Quyết định và hành động thực tế.
- Bằng chứng như phản hồi, trạng thái hoặc log.
- Test liên quan có cùng điều kiện.
- Mức ảnh hưởng và rủi ro.

Ví dụ, TC-DISC-04 thất bại vì mã hết hạn vẫn được áp dụng. Rationale cho biết mục tiêu là xác minh điều kiện C. Nhóm có thể tập trung vào nguồn thời gian, múi giờ, thời điểm đánh giá và dữ liệu trạng thái mã thay vì điều tra toàn bộ phép tính giảm giá.

## 13. Chọn mức chi tiết phù hợp cho rationale

Lý do kiểm thử cần đủ để người khác hiểu và bảo trì, nhưng không cần lặp lại toàn bộ đặc tả.

Có thể dùng ba mức:

| Mức | Khi phù hợp | Nội dung |
|---|---|---|
| Ngắn | Test đơn giản, mục tiêu hiển nhiên | Một câu nêu yêu cầu và hành vi |
| Vừa | Có nhiều điều kiện hoặc giá trị biên | Điều kiện được cô lập, dữ liệu đại diện và lỗi có thể phát hiện |
| Chi tiết | Rủi ro cao, logic phức tạp hoặc kiểm thử tuân thủ | Quy tắc, giả định, tiêu chí bao phủ, ràng buộc, bằng chứng và liên kết |

Ví dụ rationale ngắn: “Kiểm tra từ chối khi tài khoản bị khóa theo REQ-ACC-01.”

Ví dụ rationale vừa: “Giữ giá trị giỏ, mã và lịch sử sử dụng ở trạng thái hợp lệ; chỉ làm tài khoản bị khóa để chứng minh điều kiện A độc lập chặn việc áp dụng mã.”

Ví dụ rationale chi tiết có thể bao gồm thứ tự ưu tiên, dữ liệu fixture, thời điểm đánh giá và liên kết với một rủi ro tài chính.

## 14. Đánh giá chất lượng phần giải thích

Có thể rà soát mỗi test bằng checklist sau:

- Lý do có liên kết tới yêu cầu, quy tắc, rủi ro hoặc lỗi đã biết không?
- Điều kiện logic được kiểm tra có được gọi tên rõ không?
- Dữ liệu có giải thích được vì sao được chọn không?
- Các điều kiện không thuộc mục tiêu có được giữ ổn định không?
- Kết quả mong đợi có phân biệt được hành vi đúng và sai không?
- Assertion có thể phát hiện lỗi được nêu trong rationale không?
- Test có đóng góp riêng so với các test hiện có không?
- Nếu yêu cầu thay đổi, có thể nhận diện test bị ảnh hưởng không?
- Người khác có thể thực hiện test mà không phải hỏi tác giả về mục đích không?

Một test chỉ được coi là có lý do rõ khi rationale và nội dung thực tế nhất quán. Nếu rationale nói kiểm tra điều kiện B nhưng dữ liệu lại làm cả B và C sai, test không cô lập được mục tiêu như mô tả.

## 15. Quy trình xây dựng bộ test có thể giải thích

Có thể áp dụng quy trình sau:

1. **Đọc yêu cầu:** xác định hành vi, giới hạn và quy tắc nguồn.
2. **Phân rã logic:** đặt tên các điều kiện và biểu thức quyết định.
3. **Xác định tiêu chí:** chọn branch, condition, MC/DC, bảng quyết định, pairwise hoặc mức phù hợp khác.
4. **Chọn trường hợp cơ sở:** xác minh luồng khi các điều kiện cần thiết đều đạt.
5. **Thay đổi có chủ đích:** cô lập từng điều kiện hoặc tổ hợp có rủi ro.
6. **Chọn dữ liệu:** dùng lớp tương đương, giá trị biên và trạng thái có thể tái hiện.
7. **Viết rationale:** nêu quy tắc, mục tiêu, lý do chọn dữ liệu và lỗi có thể phát hiện.
8. **Viết assertion:** xác minh quyết định, hành động, dữ liệu và phản hồi cần thiết.
9. **Truy vết:** liên kết test với yêu cầu, điều kiện, quy tắc và rủi ro.
10. **Rà soát trùng lặp:** kiểm tra đóng góp riêng trước khi gộp hoặc loại.
11. **Thực thi:** ghi kết quả và bằng chứng.
12. **Bảo trì:** cập nhật rationale và liên kết khi yêu cầu hoặc biểu thức logic thay đổi.

### 15.1. Mẫu test case có rationale

| Trường | Nội dung |
|---|---|
| Test case ID | Mã duy nhất |
| Requirement ID | Yêu cầu nguồn |
| Rule / Condition ID | Quy tắc hoặc điều kiện logic |
| Mục tiêu | Hành vi cần xác minh |
| Lý do kiểm thử | Vì sao test cần xuất hiện |
| Tiền điều kiện | Trạng thái ban đầu và quyền |
| Dữ liệu | Giá trị cụ thể và lớp tương đương |
| Bước thực hiện | Thao tác theo thứ tự |
| Kết quả mong đợi | Quyết định, hành động và trạng thái |
| Assertion | Các thuộc tính được xác minh |
| Đóng góp bao phủ | Nhánh, điều kiện, tổ hợp hoặc biên |
| Rủi ro / lỗi liên quan | Tác động nếu hành vi sai |
| Test liên quan | Các trường hợp bổ sung hoặc cùng quy tắc |
| Bằng chứng | Phản hồi, bản ghi, log hoặc kết quả thực thi |

### 15.2. Ví dụ hoàn chỉnh

**TC-DISC-04 — Từ chối mã giảm giá đã hết hạn**

- **Requirement ID:** REQ-DISC-03.
- **Condition ID:** COND-C.
- **Mục tiêu:** Xác minh mã hết hạn không được áp dụng.
- **Lý do kiểm thử:** Điều kiện hiệu lực C là bắt buộc. Giữ tài khoản, giá trị giỏ và lịch sử sử dụng ở trạng thái đạt để cô lập ảnh hưởng của C.
- **Tiền điều kiện:** Tài khoản đang hoạt động; khách hàng chưa dùng mã; API hoặc giao diện áp dụng mã sẵn sàng.
- **Dữ liệu:** Giỏ hàng 600.000 VND; mã có thời điểm hết hạn đã qua theo nguồn thời gian được quy định.
- **Bước thực hiện:** Đăng nhập, tạo giỏ hàng, nhập mã và yêu cầu áp dụng.
- **Kết quả mong đợi:** Mã bị từ chối do hết hạn; không tạo khoản giảm giá; tổng thanh toán không thay đổi.
- **Assertion:** Phản hồi thể hiện mã hết hạn; giá trị giảm bằng 0; trạng thái mã không bị thay đổi thành đã sử dụng.
- **Đóng góp bao phủ:** Điều kiện C sai trong quyết định A AND B AND C AND D.
- **Lỗi có thể phát hiện:** Bỏ qua kiểm tra thời hạn, dùng sai mốc thời gian hoặc so sánh sai toán tử tại thời điểm hết hạn.
- **Bằng chứng:** Thời hạn mã, thời điểm kiểm tra, phản hồi và chi tiết tổng thanh toán.

## 16. Những sai sót thường gặp

**Chỉ ghi tên test mà không giải thích mục tiêu:** Tên dễ đọc không cho biết test bảo vệ quy tắc nào. Hãy thêm rationale gắn với yêu cầu hoặc rủi ro.

**Dùng “để tăng coverage” làm lý do duy nhất:** Coverage là đóng góp kỹ thuật, không phải mục tiêu nghiệp vụ. Hãy giải thích hành vi hoặc điều kiện mà test cần xác minh.

**Thay đổi nhiều điều kiện cùng lúc nhưng tuyên bố cô lập một điều kiện:** Test không chứng minh được điều kiện mục tiêu là nguyên nhân. Hãy giữ các điều kiện khác ổn định hoặc ghi rõ mục tiêu kiểm tra tương tác.

**Đồng nhất condition coverage với MC/DC:** Hai tiêu chí có yêu cầu khác nhau. Hãy ghi chính xác tiêu chí và cặp test chứng minh điều kiện độc lập.

**Viết rationale không khớp dữ liệu:** Phần giải thích nói kiểm tra một điều kiện nhưng fixture làm nhiều điều kiện sai. Hãy rà soát tính nhất quán giữa mục tiêu và dữ liệu.

**Xóa test vì trùng một nhánh:** Test có thể bảo vệ kênh, assertion, trạng thái hoặc lỗi hồi quy khác. Hãy so sánh đóng góp trước khi loại.

**Giữ test đã lỗi thời:** Yêu cầu thay đổi nhưng rationale và dữ liệu vẫn phản ánh quy tắc cũ. Hãy rà soát test theo liên kết truy vết.

**Đặt assertion không phát hiện lỗi đã nêu:** Rationale nói kiểm tra giá trị giảm nhưng assertion chỉ kiểm tra response không null. Hãy làm assertion đủ mạnh để phân biệt đúng và sai.

**Không ghi giả định và ràng buộc:** Một tổ hợp có thể bị hiểu nhầm là bất khả thi hoặc một thứ tự ưu tiên có thể bị áp đặt ngoài yêu cầu. Hãy ghi căn cứ và làm rõ phần chưa xác định.

**Không cập nhật liên kết khi đổi test:** Test được gộp hoặc xóa nhưng ma trận vẫn tham chiếu mã cũ. Hãy duy trì truy vết hai chiều và trạng thái chính xác.

## Kết luận

Khả năng giải thích giúp mỗi test case có một lý do tồn tại có thể kiểm tra lại. Người thiết kế cần liên kết test với yêu cầu, điều kiện logic, dữ liệu đại diện, kết quả mong đợi và rủi ro; chọn các tổ hợp có chủ đích để chứng minh điều kiện hoặc quyết định; và chỉ giữ test khi nó đóng góp bằng chứng cần thiết. Khi rationale nhất quán với dữ liệu và assertion, nhóm có thể hiểu vì sao test xuất hiện, phát hiện khoảng trống, loại trùng lặp có căn cứ và cập nhật bộ test chính xác khi quy tắc nghiệp vụ thay đổi.
