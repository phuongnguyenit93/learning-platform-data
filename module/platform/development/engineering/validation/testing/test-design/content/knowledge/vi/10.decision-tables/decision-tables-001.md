# Chọn decision table cho quy tắc có nhiều điều kiện

Trong **VALIDATION_TESTING_TEST_DESIGN**, nhiều lỗi xuất hiện khi kết quả nghiệp vụ phụ thuộc đồng thời vào nhiều điều kiện. Một thao tác có thể được chấp nhận khi người dùng có quyền, tài khoản đang hoạt động và dữ liệu hợp lệ; chỉ cần một điều kiện không đạt, hệ thống có thể từ chối hoặc chọn một cách xử lý khác. Nếu viết test theo từng điều kiện riêng lẻ, nhóm dễ bỏ sót tổ hợp quan trọng hoặc không nhận ra hai điều kiện đang tương tác.

Bảng quyết định (decision table) biểu diễn các tổ hợp điều kiện và hành động tương ứng. Kỹ thuật này đặc biệt phù hợp khi cần kiểm tra một quy tắc có nhiều nhánh, mỗi nhánh được xác định bởi một tổ hợp điều kiện rõ ràng. Tuy nhiên, không phải mọi bài toán nhiều đầu vào đều cần bảng quyết định. Cần chọn đúng phạm vi, độ hạt và dạng bảng để bảng phản ánh quy tắc thực tế mà vẫn có thể chuyển thành test case hữu ích.

## 1. Bảng quyết định giải quyết vấn đề gì?

Bảng quyết định là cách mô tả logic nghiệp vụ bằng các hàng điều kiện và hành động, cùng các cột quy tắc. Mỗi cột quy tắc biểu diễn một tổ hợp điều kiện và hành động phải xảy ra khi tổ hợp đó được thỏa mãn.

Một bảng thường có bốn phần:

- **Condition stub:** danh sách các điều kiện ảnh hưởng đến quyết định.
- **Condition entries:** giá trị của từng điều kiện trong mỗi quy tắc, ví dụ Có/Không hoặc một giá trị trong tập lựa chọn.
- **Action stub:** các hành động hoặc kết quả có thể xảy ra.
- **Action entries:** hành động nào phải được thực hiện theo từng quy tắc.

Ví dụ đơn giản:

| Điều kiện / Hành động | R1 | R2 | R3 |
|---|---|---|---|
| Người dùng đã xác thực? | Có | Có | Không |
| Người dùng có quyền? | Có | Không | – |
| Cho phép truy cập | Có | Không | Không |
| Trả lỗi quyền | Không | Có | Không |
| Trả lỗi xác thực | Không | Không | Có |

Trong ví dụ này, mỗi cột mô tả một quy tắc. Bảng giúp nhìn thấy cả điều kiện cần thỏa mãn và kết quả tương ứng. Khi có nhiều điều kiện hơn, bảng thể hiện những tổ hợp mà một danh sách test rời rạc có thể bỏ sót.

### Phân biệt điều kiện và hành động

Điều kiện là dữ kiện được đánh giá trước hoặc trong lúc ra quyết định. Hành động là kết quả hệ thống phải thực hiện sau khi xác định quy tắc phù hợp.

| Điều kiện | Hành động |
|---|---|
| Tài khoản đang hoạt động | Cho phép tiếp tục xử lý |
| Số dư khả dụng đủ | Ghi nhận giao dịch |
| Mã khuyến mại còn hiệu lực | Áp dụng mức giảm giá |
| Người dùng không có quyền | Từ chối truy cập và trả kết quả theo hợp đồng |

Không nên đưa một hành động như “gửi email xác nhận” vào phần điều kiện. Cũng không nên ghi một trạng thái đầu vào như “đơn đang chờ thanh toán” thành hành động. Nếu một giá trị vừa được dùng để quyết định vừa được cập nhật sau đó, hãy phân biệt rõ giá trị trước hành động và hành động cập nhật.

## 2. Khi nào nên chọn decision table?

Chọn bảng quyết định khi một quyết định nghiệp vụ phụ thuộc vào nhiều điều kiện và nhóm cần kiểm tra sự kết hợp giữa chúng.

Các dấu hiệu phù hợp:

- Yêu cầu có nhiều cụm “nếu”, “và”, “hoặc”, “trừ khi”, “chỉ khi”.
- Một kết quả thay đổi theo tổ hợp của nhiều điều kiện.
- Có nhiều hành động hoặc kết quả khác nhau tùy quy tắc.
- Các điều kiện có thể biểu diễn thành giá trị rời rạc hoặc các nhóm đã xác định.
- Nhóm cần chứng minh đã xem xét các tổ hợp hợp lệ, không hợp lệ và ngoại lệ.
- Lỗi có thể phát sinh do điều kiện bị bỏ qua, kết hợp sai hoặc thứ tự ưu tiên không đúng.

Ví dụ phù hợp:

- Phê duyệt giao dịch dựa trên trạng thái tài khoản, số dư và hạn mức.
- Áp dụng ưu đãi dựa trên hạng thành viên, loại sản phẩm và mã khuyến mại.
- Cho phép truy cập dựa trên vai trò, quyền và quyền sở hữu tài nguyên.
- Xác định phí giao hàng dựa trên khu vực, giá trị giỏ hàng và loại hàng.
- Chọn cách xử lý hồ sơ dựa trên tính đầy đủ, trạng thái xác minh và loại yêu cầu.

### Kiểm tra câu hỏi lựa chọn

Trước khi lập bảng, hãy trả lời:

1. Có một quyết định hoặc nhóm hành động cụ thể cần mô tả không?
2. Có thể liệt kê các điều kiện ảnh hưởng trực tiếp đến quyết định không?
3. Giá trị của từng điều kiện có thể xác định trước khi chọn quy tắc không?
4. Các tổ hợp điều kiện có làm thay đổi hành động hoặc kết quả quan sát được không?
5. Có thể xác định tổ hợp hợp lệ, không thể xảy ra và tổ hợp cần ưu tiên không?

Nếu câu trả lời chủ yếu là có, decision table thường là lựa chọn tốt. Nếu bài toán chỉ có một trường với các khoảng giá trị rõ ràng, phân lớp tương đương và giá trị biên có thể đơn giản hơn. Nếu kết quả phụ thuộc vào chuỗi trạng thái theo thời gian, mô hình chuyển trạng thái thường phù hợp hơn. Nhiều bài toán cần kết hợp kỹ thuật thay vì ép toàn bộ vào một bảng.

## 3. Khi nào không nên dùng bảng quyết định làm kỹ thuật chính?

Bảng quyết định không phải lựa chọn tối ưu cho mọi dạng đầu vào hoặc hành vi.

| Đặc điểm bài toán | Kỹ thuật phù hợp hơn hoặc cần kết hợp | Lý do |
|---|---|---|
| Một trường có miền số liên tục và lỗi tập trung quanh giới hạn | Phân lớp tương đương và giá trị biên | Bảng tổ hợp không mô tả tốt từng giá trị sát ngưỡng |
| Hành vi phụ thuộc thứ tự sự kiện và trạng thái trước đó | State transition testing | Cần kiểm tra đường đi và chuyển trạng thái |
| Đầu vào có nhiều biến cấu hình, chủ yếu quan tâm tương tác cặp | Pairwise / combinatorial testing | Bảng toàn phần có thể bùng nổ tổ hợp |
| Hành vi là luồng xử lý tuần tự nhiều bước | Flow / end-to-end testing | Cần kiểm tra trình tự và điểm tích hợp |
| Đầu ra là công thức số học phức tạp | Kiểm thử công thức, oracle tham chiếu và giá trị biên | Bảng chỉ thể hiện điều kiện, không thay thế phép tính |
| Yêu cầu còn mơ hồ hoặc các quy tắc mâu thuẫn | Làm rõ đặc tả trước | Không thể tạo expected result đáng tin từ giả định |

Ví dụ, nếu hệ thống áp dụng phí theo số km với nhiều ngưỡng, hãy dùng phân lớp và giá trị biên để kiểm tra các mốc khoảng cách. Nếu phí còn phụ thuộc loại khách hàng và khu vực, có thể dùng decision table để thể hiện cách các nhóm điều kiện kết hợp, rồi áp dụng kiểm tra biên cho từng ngưỡng phí.

## 4. Chọn phạm vi và độ hạt của bảng

Một bảng quyết định hữu ích cần mô tả một quyết định có ranh giới rõ. Bảng quá rộng sẽ có nhiều điều kiện không liên quan, khó đọc và khó truy vết. Bảng quá nhỏ có thể bỏ lỡ tương tác giữa các điều kiện.

### Chọn một điểm quyết định

Hãy xác định:

- **Đối tượng:** quyết định áp dụng cho đơn hàng, tài khoản, giao dịch hay hồ sơ nào?
- **Thời điểm:** quyết định xảy ra tại bước nào của quy trình?
- **Tác nhân:** ai hoặc hệ thống nào khởi tạo?
- **Kết quả:** hệ thống cần chọn hành động hoặc trạng thái nào?
- **Phạm vi yêu cầu:** quy tắc nào tạo ra quyết định đó?

Ví dụ, “có cho phép rút tiền không?” là một điểm quyết định rõ. Không nên đưa luôn cả đăng nhập, mở tài khoản, xác minh danh tính, chuyển tiền liên ngân hàng và gửi thông báo vào cùng một bảng nếu chúng thuộc các quyết định riêng.

### Chọn điều kiện có ảnh hưởng

Chỉ đưa vào bảng các điều kiện có thể làm thay đổi hành động hoặc kết quả thuộc phạm vi. Nếu một điều kiện luôn đúng trong bối cảnh test hoặc không ảnh hưởng đến quyết định đang xét, có thể ghi nó thành precondition thay vì thêm một hàng điều kiện.

Ví dụ, khi kiểm tra quyết định có cho phép rút tiền hay không, môi trường sandbox có thể được cố định trong precondition. Không cần biến trạng thái sandbox thành một chiều của bảng nếu nó không phải quy tắc nghiệp vụ đang kiểm tra.

### Chọn độ hạt vừa đủ

Không nên gộp điều kiện có ý nghĩa khác nhau chỉ để giảm số hàng. Ví dụ “tài khoản hợp lệ” có thể cần tách thành “đang hoạt động” và “đã xác minh danh tính” nếu hai điều kiện có thể thay đổi độc lập hoặc dẫn đến kết quả khác nhau.

Ngược lại, không cần tách một điều kiện thành nhiều chi tiết kỹ thuật nếu các chi tiết đó không làm thay đổi quyết định. Độ hạt nên theo quy tắc nghiệp vụ và hành vi quan sát được.

## 5. Chọn dạng bảng theo kiểu điều kiện

Có hai dạng thường gặp:

### Bảng điều kiện giới hạn (limited-entry)

Dùng khi mỗi điều kiện có số lựa chọn nhỏ, thường là Có/Không hoặc Đúng/Sai.

Ví dụ:

| Điều kiện / Hành động | R1 | R2 | R3 |
|---|---|---|---|
| Tài khoản đang hoạt động? | Có | Không | Có |
| Danh tính đã xác minh? | Có | – | Không |
| Cho phép tạo giao dịch? | Có | Không | Không |

Dạng này dễ đọc khi các điều kiện là boolean. Tuy nhiên, cần tránh dùng Có/Không để che giấu nhiều trạng thái khác nhau. Ví dụ tài khoản có thể là ACTIVE, SUSPENDED, CLOSED hoặc PENDING; nếu các trạng thái dẫn đến hành động khác nhau, hãy giữ các giá trị riêng.

### Bảng điều kiện mở rộng (extended-entry)

Dùng khi một điều kiện có nhiều giá trị rời rạc, khoảng giá trị hoặc loại dữ liệu.

Ví dụ:

| Điều kiện / Hành động | R1 | R2 | R3 |
|---|---|---|---|
| Hạng thành viên | GOLD | SILVER | BASIC |
| Mức ưu đãi | 10% | 5% | 0% |

Với giá trị liên tục, nên xác định các khoảng rõ ràng trước khi lập bảng. Các cận có bao gồm hay không phải được ghi chính xác. Sau đó dùng kiểm thử giá trị biên để kiểm tra ngay tại cận và hai phía của cận.

### Không trộn giá trị không cùng ý nghĩa

Một ô điều kiện nên dùng cách biểu diễn nhất quán. Nếu điều kiện là “số dư đủ”, hãy định nghĩa đủ so với số tiền giao dịch và quy tắc giữ phí. Nếu điều kiện là “hạng thành viên”, hãy dùng các giá trị hạng đã được xác nhận. Không dùng “Có” trong một cột và “GOLD” trong cột khác nếu chưa giải thích ý nghĩa.

## 6. Quy trình xây dựng decision table

Thực hiện theo trình tự sau:

1. **Chốt quy tắc nguồn.** Xác định yêu cầu, phiên bản và chủ sở hữu quyết định.
2. **Chọn điểm quyết định.** Viết rõ câu hỏi mà hệ thống phải trả lời.
3. **Liệt kê điều kiện.** Tách các mệnh đề ảnh hưởng đến quyết định.
4. **Xác định miền giá trị.** Chọn Có/Không, tập trạng thái hoặc các khoảng đã được đặc tả.
5. **Liệt kê hành động.** Ghi mọi kết quả có ý nghĩa, gồm phản hồi, trạng thái và tác dụng phụ.
6. **Tạo các quy tắc.** Mỗi cột là một tổ hợp điều kiện và tập hành động tương ứng.
7. **Đánh dấu tổ hợp không thể xảy ra.** Ghi rõ lý do loại bỏ thay vì âm thầm bỏ cột.
8. **Kiểm tra tính đầy đủ và nhất quán.** Tìm quy tắc bị thiếu, trùng, mâu thuẫn hoặc chồng lấn.
9. **Rút gọn có căn cứ.** Gộp các cột chỉ khi hành động và ý nghĩa kiểm thử thực sự tương đương.
10. **Sinh test case và truy vết.** Mỗi quy tắc cần có test phù hợp hoặc lý do không kiểm thử riêng.

## 7. Ví dụ đầy đủ: quyết định cho phép dùng thử dịch vụ

Giả sử yêu cầu minh họa quy định:

- Người dùng phải có tài khoản đang hoạt động.
- Danh tính phải được xác minh.
- Phương thức thanh toán phải hợp lệ.
- Chỉ khi cả ba điều kiện đều đạt, hệ thống mới cho phép bắt đầu dùng thử.
- Nếu bất kỳ điều kiện nào không đạt, hệ thống không tạo lượt dùng thử.

Đây là quyết định có ba điều kiện boolean. Với ba điều kiện độc lập, bảng đầy đủ có \(2^3 = 8\) tổ hợp.

### Bảng đầy đủ

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| Tài khoản hoạt động? | Có | Có | Có | Có | Không | Không | Không | Không |
| Danh tính xác minh? | Có | Có | Không | Không | Có | Có | Không | Không |
| Thanh toán hợp lệ? | Có | Không | Có | Không | Có | Không | Có | Không |
| Cho bắt đầu dùng thử | Có | Không | Không | Không | Không | Không | Không | Không |
| Tạo lượt dùng thử | Có | Không | Không | Không | Không | Không | Không | Không |

Bảng cho thấy chỉ R1 được phép bắt đầu dùng thử. Tuy nhiên, nếu mọi trường hợp từ chối có cùng hành vi và không cần phân biệt nguyên nhân, có thể rút gọn bảng.

### Bảng rút gọn

Ký hiệu **–** nghĩa là điều kiện không ảnh hưởng đến hành động trong quy tắc đó.

| Điều kiện / Hành động | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Tài khoản hoạt động? | Không | Có | Có | Có |
| Danh tính xác minh? | – | Không | Có | Có |
| Thanh toán hợp lệ? | – | – | Không | Có |
| Cho bắt đầu dùng thử | Không | Không | Không | Có |
| Tạo lượt dùng thử | Không | Không | Không | Có |

Bảng rút gọn dùng bốn quy tắc thay vì tám. R1 bao phủ mọi trường hợp tài khoản không hoạt động, bất kể hai điều kiện còn lại. R2 chỉ áp dụng khi tài khoản hoạt động nhưng danh tính chưa xác minh. R3 chỉ áp dụng khi hai điều kiện đầu đạt nhưng phương thức thanh toán không hợp lệ. R4 là trường hợp tất cả điều kiện đều đạt.

**Điều kiện để rút gọn:** Các trường hợp được gộp phải có cùng hành động và không cần phân biệt chi tiết trong phạm vi test. Nếu hệ thống trả mã lỗi khác nhau cho tài khoản không hoạt động và danh tính chưa xác minh, hoặc phải hiển thị thông báo khác nhau, cần giữ các quy tắc riêng tương ứng.

### Test case suy ra từ bảng

| Test ID | Quy tắc | Trạng thái ban đầu | Kết quả mong đợi |
|---|---|---|---|
| TC-TRIAL-001 | R4 | Tài khoản hoạt động, danh tính đã xác minh, thanh toán hợp lệ | Cho bắt đầu và tạo đúng một lượt dùng thử |
| TC-TRIAL-002 | R1 | Tài khoản không hoạt động | Không cho bắt đầu, không tạo lượt dùng thử |
| TC-TRIAL-003 | R2 | Tài khoản hoạt động, danh tính chưa xác minh | Không cho bắt đầu, không tạo lượt dùng thử |
| TC-TRIAL-004 | R3 | Tài khoản hoạt động, danh tính đã xác minh, thanh toán không hợp lệ | Không cho bắt đầu, không tạo lượt dùng thử |

Mỗi test cần kiểm tra các điều kiện setup trước hành động. Với các quy tắc từ chối, xác minh cả trạng thái không thay đổi và không có tác dụng phụ tạo lượt dùng thử.

## 8. Khi nào dùng ký hiệu “không quan tâm” và khi nào không?

Ký hiệu **–** (don't care) có nghĩa giá trị của điều kiện không ảnh hưởng đến hành động trong quy tắc đó. Đây là công cụ rút gọn mạnh, nhưng dùng sai có thể che mất một nhánh nghiệp vụ.

Chỉ dùng don't care khi:

- Điều kiện đã được đánh giá không làm thay đổi kết quả của quy tắc.
- Mọi giá trị còn lại của điều kiện đều dẫn đến cùng hành động.
- Không có thông báo, mã lỗi, trạng thái hoặc tác dụng phụ cần phân biệt.
- Quy tắc nguồn cho phép bỏ qua điều kiện đó trong ngữ cảnh đang xét.

Không dùng don't care chỉ vì nhóm chưa biết giá trị của điều kiện. Nếu chưa biết hoặc chưa được đặc tả, hãy ghi rõ khoảng trống và làm rõ.

Ví dụ, nếu tài khoản không hoạt động thì hệ thống từ chối mọi yêu cầu dùng thử mà không kiểm tra danh tính hoặc thanh toán, hai điều kiện sau có thể là don't care cho hành động “có tạo lượt dùng thử hay không”. Nhưng nếu hệ thống phải ghi nhận nguyên nhân từ chối cụ thể, chúng có thể vẫn cần được đánh giá và kiểm thử riêng.

## 9. Kiểm tra tính đầy đủ, nhất quán và không chồng lấn

Một bảng quyết định cần được rà soát trước khi chuyển thành test case.

### Tính đầy đủ (completeness)

Mọi tổ hợp có thể xảy ra trong phạm vi cần xét phải được bao phủ bởi một quy tắc hoặc được đánh dấu rõ là ngoài phạm vi/không thể xảy ra.

Câu hỏi rà soát:

- Có tổ hợp điều kiện nào chưa xuất hiện không?
- Có giá trị trạng thái nào bị bỏ quên không?
- Có trường hợp mặc định nào khi không điều kiện nào khớp không?
- Các giá trị rỗng, không xác định hoặc dữ liệu thiếu đã được xem xét chưa?

### Tính nhất quán (consistency)

Một tổ hợp không được đồng thời dẫn đến các hành động mâu thuẫn nếu yêu cầu không quy định cách xử lý.

Ví dụ, cùng một tổ hợp không thể vừa “cho phép truy cập” vừa “từ chối truy cập”. Nếu có nhiều hành động độc lập, cần ghi rõ hành động nào có thể đồng thời xảy ra và hành động nào loại trừ nhau.

### Không chồng lấn (non-overlap)

Với bảng dùng điều kiện dạng khoảng hoặc quy tắc có wildcard, hai cột có thể cùng khớp một đầu vào. Nếu chúng cho kết quả khác nhau, cần xác định:

- Các điều kiện có thực sự loại trừ nhau không?
- Có thứ tự ưu tiên giữa quy tắc không?
- Có quy tắc cụ thể nào ghi đè quy tắc tổng quát không?
- Nếu nhiều quy tắc cùng khớp, hệ thống chọn một hay thực hiện nhiều hành động?

Không tự suy ra thứ tự ưu tiên từ thứ tự cột trong bảng nếu yêu cầu không quy định.

### Tính khả thi của quy tắc

Một cột có thể mô tả tổ hợp không thể xảy ra. Ví dụ, trạng thái “đã đóng” và “đang chờ xác minh” có thể loại trừ nhau theo mô hình tài khoản. Ghi chú lý do tổ hợp không khả thi để người đọc hiểu vì sao nó không được kiểm thử.

## 10. Rút gọn bảng mà không làm mất hành vi

Với \(n\) điều kiện boolean độc lập, bảng đầy đủ có \(2^n\) tổ hợp. Khi n tăng, số cột tăng nhanh. Có thể giảm độ phức tạp bằng cách:

- **Gộp cột tương đương:** hai hoặc nhiều cột có cùng hành động và khác biệt điều kiện không ảnh hưởng đến mục tiêu.
- **Dùng don't care:** bỏ qua điều kiện đã được chứng minh không ảnh hưởng trong quy tắc.
- **Loại tổ hợp không thể xảy ra:** ghi lý do dựa trên ràng buộc miền hoặc mô hình trạng thái.
- **Chia bảng theo quyết định:** tách các quyết định độc lập thành bảng riêng, sau đó kiểm tra luồng tích hợp giữa chúng.
- **Dùng điều kiện nhiều giá trị có cấu trúc:** nhóm các giá trị theo quy tắc nghiệp vụ thay vì liệt kê từng giá trị thô.
- **Ưu tiên theo rủi ro:** giữ lại tổ hợp có hậu quả lớn, lịch sử lỗi hoặc tương tác phức tạp.

Không rút gọn chỉ để bảng ngắn hơn. Nếu việc gộp làm mất khác biệt về phản hồi, mã lỗi, trạng thái, dữ liệu hoặc tác dụng phụ, bảng đã mất thông tin cần kiểm thử.

## 11. Decision table và các kỹ thuật khác

Decision table thường hoạt động tốt khi kết hợp với các kỹ thuật thiết kế test khác.

| Kỹ thuật | Vai trò | Cách kết hợp |
|---|---|---|
| Phân lớp tương đương | Chia giá trị của từng điều kiện thành nhóm | Dùng lớp làm giá trị của condition entry |
| Giá trị biên | Kiểm tra nơi kết quả đổi tại ngưỡng | Chọn giá trị ngay dưới, tại và ngay trên ngưỡng trong từng quy tắc |
| State transition | Mô tả trạng thái và sự kiện | Dùng bảng quyết định cho guard khi chuyển trạng thái |
| Pairwise | Giảm tổ hợp của nhiều yếu tố | Dùng khi cần kiểm tra tương tác cặp và rủi ro cho phép |
| Risk-based testing | Chọn quy tắc cần kiểm tra sâu | Ưu tiên tổ hợp có tác động và khả năng xảy ra cao |
| Cause-effect graph | Biểu diễn quan hệ logic phức tạp | Chuyển các quan hệ nguyên nhân-kết quả thành quy tắc dễ kiểm tra |

Ví dụ, một bảng quyết định tính phí giao hàng có điều kiện giá trị giỏ hàng từ 0 đến 500.000 và trên 500.000. Phân lớp tương đương xác định các khoảng; giá trị biên chọn 499.999, 500.000 và 500.001; bảng quyết định kết hợp với khu vực giao hàng để xác định phí cuối cùng.

Pairwise không thay thế bảng quyết định khi yêu cầu quy định một tổ hợp cụ thể có hành động bắt buộc. Nếu một lỗi chỉ xuất hiện khi ba điều kiện cùng đúng, pairwise có thể bỏ sót. Hãy dùng bảng đầy đủ hoặc bổ sung quy tắc quan trọng khi rủi ro yêu cầu.

## 12. Từ quy tắc đến test case và bằng chứng

Mỗi quy tắc cần được chuyển thành một hoặc nhiều test case có:

- **Rule ID:** mã quy tắc trong bảng.
- **Requirement ID:** mã yêu cầu hoặc quy tắc nghiệp vụ nguồn.
- **Preconditions:** tác nhân, quyền, môi trường và trạng thái liên quan.
- **Condition values:** các giá trị điều kiện của cột quy tắc.
- **Input/action:** dữ liệu và hành động kích hoạt quyết định.
- **Expected result:** phản hồi, trạng thái, dữ liệu và tác dụng phụ.
- **Evidence:** điểm quan sát và bằng chứng cần thu thập.

Ví dụ:

~~~text
Test ID: TC-TRIAL-003
Rule ID: R2
Requirement: REQ-TRIAL-01

Preconditions:
  - Tài khoản U-TEST-03 đang hoạt động.
  - Danh tính của tài khoản chưa được xác minh.
  - Phương thức thanh toán hợp lệ.
  - Chưa có lượt dùng thử được tạo cho tài khoản.

Action:
  - Gửi yêu cầu bắt đầu dùng thử.

Expected result:
  - Hệ thống từ chối theo quy tắc xác minh danh tính.
  - Không tạo lượt dùng thử.
  - Trạng thái tài khoản không bị thay đổi.

Evidence:
  - Phản hồi theo hợp đồng.
  - Kết quả tra cứu lượt dùng thử.
  - Trạng thái tài khoản qua kênh nghiệp vụ được hỗ trợ.
~~~

Không chỉ lưu PASS/FAIL. Ghi actual result, dữ liệu setup, rule đã kiểm tra và bằng chứng để có thể truy ngược khi yêu cầu thay đổi.

### Bao phủ quy tắc

Rule coverage đo tỷ lệ quy tắc cần kiểm tra đã có ít nhất một test thực thi. Có thể dùng công thức:

\[
\text{Rule coverage} =
\frac{\text{Số quy tắc đã thực thi}}
{\text{Tổng số quy tắc cần kiểm tra}} \times 100\%
\]

Mẫu số cần được xác định rõ: bảng đầy đủ, bảng rút gọn hay tập quy tắc đã được đánh giá là khả thi và thuộc phạm vi. Không tính các quy tắc bị loại bỏ mà không ghi lý do.

Rule coverage không tự chứng minh chất lượng expected result, tính đúng của dữ liệu hoặc khả năng phát hiện mọi lỗi. Cần xem cùng các tiêu chí như condition coverage, hành động, giá trị biên, rủi ro và bằng chứng thực tế.

## 13. Những lỗi thường gặp khi chọn và lập bảng quyết định

1. **Dùng bảng cho bài toán không có quyết định rõ.** Bảng trở thành danh sách đầu vào mà không có hành động hoặc kết quả xác định.
2. **Bỏ sót điều kiện phụ.** Một quy tắc có thể phụ thuộc vào quyền, trạng thái hoặc dữ liệu nền nhưng bảng chỉ xét đầu vào chính.
3. **Chọn điều kiện quá chi tiết.** Quá nhiều hàng làm bảng khó hiểu và tăng tổ hợp không cần thiết.
4. **Gộp các hành động khác nhau.** Cùng từ chối nhưng mã lỗi, trạng thái và tác dụng phụ khác nhau có thể cần quy tắc riêng.
5. **Dùng don't care tùy tiện.** Điều kiện bị bỏ qua có thể vẫn ảnh hưởng đến nguyên nhân từ chối hoặc hành động khác.
6. **Không phân biệt tổ hợp không thể xảy ra với tổ hợp chưa xét.** Cả hai đều biến mất khỏi bảng nhưng có ý nghĩa khác nhau.
7. **Bỏ qua thứ tự ưu tiên.** Các quy tắc chồng lấn có thể dẫn đến kết quả không xác định.
8. **Rút gọn trước khi xác minh.** Gộp cột quá sớm có thể che giấu nhánh nghiệp vụ.
9. **Không kiểm tra giá trị biên của điều kiện dạng khoảng.** Bảng có thể đúng về tổ hợp nhưng sai ở cận.
10. **Không truy vết đến test.** Bảng được lập nhưng không tạo test case hoặc không biết quy tắc nào chưa được thực thi.

## 14. Checklist chọn decision table

- [ ] Có một quyết định hoặc nhóm hành động cụ thể cần kiểm tra.
- [ ] Các điều kiện ảnh hưởng trực tiếp đến quyết định đã được xác định.
- [ ] Miền giá trị của từng điều kiện được lấy từ yêu cầu hoặc quy tắc.
- [ ] Đã chọn bảng limited-entry hoặc extended-entry phù hợp.
- [ ] Mỗi cột biểu diễn một quy tắc có thể giải thích.
- [ ] Các tổ hợp không thể xảy ra được ghi rõ lý do.
- [ ] Không có tổ hợp bị bỏ sót trong phạm vi cần kiểm tra.
- [ ] Các quy tắc chồng lấn, thứ tự ưu tiên và hành động mâu thuẫn đã được giải quyết.
- [ ] Don't care chỉ được dùng khi điều kiện thực sự không ảnh hưởng đến kết quả.
- [ ] Việc rút gọn không làm mất khác biệt về phản hồi, trạng thái hoặc tác dụng phụ.
- [ ] Giá trị biên được kiểm tra với điều kiện dạng khoảng.
- [ ] Mỗi quy tắc có test case, expected result và bằng chứng truy vết.
- [ ] Mức bao phủ và các giới hạn còn lại được ghi nhận.

## 15. Bài tập áp dụng

Một hệ thống quyết định có cho phép hoàn tiền hay không theo quy tắc minh họa:

- Đơn phải ở trạng thái đã thanh toán.
- Yêu cầu hoàn tiền phải nằm trong thời hạn cho phép.
- Sản phẩm không thuộc nhóm bị loại trừ khỏi chính sách hoàn tiền.
- Số tiền yêu cầu không vượt số tiền còn có thể hoàn.

Hãy thực hiện:

1. Xác định điểm quyết định và viết bốn điều kiện thành các mệnh đề có thể kiểm tra.
2. Chọn dạng bảng giới hạn hay mở rộng cho từng điều kiện và giải thích.
3. Lập bảng đầy đủ hoặc bảng rút gọn; ghi rõ tổ hợp không thể xảy ra nếu có.
4. Xác định hành động và tác dụng phụ cho trường hợp chấp nhận và từ chối.
5. Kiểm tra các quy tắc có chồng lấn hoặc cần thứ tự ưu tiên không.
6. Chọn giá trị biên cho thời hạn và số tiền còn có thể hoàn.
7. Sinh test case cho mỗi quy tắc quan trọng, gắn Rule ID và Requirement ID.
8. Đánh giá quy tắc nào cần kiểm thử toàn bộ vì tác động tài chính hoặc lịch sử lỗi.

**Tiêu chí tự đánh giá:** Bảng mô tả đầy đủ quyết định theo yêu cầu; mỗi quy tắc có kết quả không mâu thuẫn; các tổ hợp bị loại có lý do; việc rút gọn không che mất hành vi; test case có đầu vào, trạng thái ban đầu, expected result và bằng chứng.

Chọn decision table phù hợp giúp biến các quy tắc nhiều điều kiện thành tập hợp trường hợp rõ ràng, dễ rà soát và có thể truy vết. Khi phạm vi quyết định được xác định đúng, điều kiện và hành động được phân biệt, các tổ hợp được kiểm tra đầy đủ và việc rút gọn có căn cứ, nhóm có thể tạo test case tập trung vào những nhánh nghiệp vụ thực sự quan trọng.
