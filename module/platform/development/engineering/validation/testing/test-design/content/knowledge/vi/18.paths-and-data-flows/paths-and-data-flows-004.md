# Đường đi không khả thi và số đường đi không bị chặn

## Mục tiêu và phạm vi

Khi kiểm thử một luồng xử lý, nhóm thường mô tả hệ thống bằng đồ thị gồm các bước, nhánh quyết định, trạng thái và luồng dữ liệu. Một đường đi là chuỗi các bước hoặc chuyển tiếp từ điểm bắt đầu đến một điểm kết thúc. Với chương trình đơn giản không có vòng lặp, số đường đi có thể hữu hạn và dễ liệt kê. Nhưng trong hệ thống thực tế, điều kiện rẽ nhánh, vòng lặp, retry, đệ quy, sự kiện bất đồng bộ và các tổ hợp dữ liệu có thể làm số đường đi tăng rất nhanh, thậm chí không có giới hạn hữu hạn.

Không phải mọi đường đi nhìn thấy trên sơ đồ đều có thể xảy ra khi chạy hệ thống. Một đường có thể không khả thi vì các điều kiện trên đường đó mâu thuẫn, trạng thái không thể đạt tới, dữ liệu không thể đồng thời thỏa các ràng buộc, hoặc một sự kiện không thể xuất hiện trong ngữ cảnh đã cho. Ngược lại, một đường đi chưa được kiểm thử không đồng nghĩa với đường không khả thi. Phân biệt đúng hai trường hợp này rất quan trọng: loại bỏ đường không khả thi có bằng chứng giúp tập trung nguồn lực; loại bỏ đường chỉ vì khó kiểm thử có thể che giấu rủi ro.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào việc nhận diện đường đi không khả thi, phân tích nguyên nhân số đường đi không bị chặn, kiểm soát vòng lặp và chọn chiến lược bao phủ phù hợp. Người kiểm thử cần biến từng đường đi được giữ lại thành test case có điều kiện đầu vào, dữ liệu, kết quả mong đợi và liên kết truy vết. Khi không thể chứng minh một đường là bất khả thi, cần ghi nhận trạng thái chưa xác định thay vì tự loại khỏi phạm vi.

Sau bài học, người học có thể:

- Mô tả đường đi trong đồ thị điều khiển, mô hình trạng thái và luồng dữ liệu.
- Phân biệt đường đi khả thi, không khả thi, chưa xác định và chưa được kiểm thử.
- Xây dựng điều kiện đường đi từ các nhánh và guard.
- Phát hiện điều kiện mâu thuẫn, trạng thái không thể đạt tới và dữ liệu không thể thỏa đồng thời.
- Phân tích vì sao vòng lặp, retry, đệ quy và sự kiện đồng thời làm số đường đi không bị chặn.
- Phân biệt đường đi đơn giản với chuỗi thực thi cho phép lặp trạng thái hoặc cạnh.
- Chọn giới hạn vòng lặp và giới hạn độ dài đường đi dựa trên yêu cầu và rủi ro.
- Áp dụng bounded path coverage, basis path, transition coverage và các chiến lược giảm tổ hợp.
- Sử dụng phân tích tĩnh, symbolic execution, SAT/SMT hoặc model checking đúng phạm vi.
- Ghi bằng chứng cho quyết định loại đường không khả thi.
- Thiết kế test case từ đường đi khả thi và báo cáo rõ phần còn chưa bao phủ.

## 1. Đường đi trong mô hình kiểm thử

Đường đi (path) là một chuỗi có thứ tự gồm các nút và cạnh trong mô hình. Nút có thể biểu diễn một bước xử lý, trạng thái hoặc điểm quyết định; cạnh biểu diễn luồng điều khiển, chuyển trạng thái hoặc quan hệ dữ liệu.

Ví dụ một quy trình đăng nhập:

~~~text
Bắt đầu
  -> Nhận thông tin đăng nhập
  -> Kiểm tra dữ liệu
  -> [Dữ liệu hợp lệ?]
       Có -> Kiểm tra thông tin xác thực
                -> [Thông tin đúng?]
                     Có -> Tạo phiên -> Thành công
                     Không -> Tăng bộ đếm lỗi -> Thất bại
       Không -> Trả lỗi dữ liệu -> Kết thúc
~~~

Một số đường đi khác nhau:

- Dữ liệu không hợp lệ → trả lỗi dữ liệu.
- Dữ liệu hợp lệ và thông tin đúng → tạo phiên → thành công.
- Dữ liệu hợp lệ nhưng thông tin sai → tăng bộ đếm lỗi → thất bại.

Đường đi được mô tả theo mục tiêu kiểm thử. Có thể quan tâm đường đi từ đầu vào đến phản hồi, từ trạng thái ban đầu đến trạng thái cuối, hoặc một chuỗi các thao tác và sự kiện trong nhiều thành phần.

### 1.1. Nút, cạnh và điều kiện

Đối với mỗi nút và cạnh, cần biết:

- Nút biểu diễn thao tác, trạng thái hay quyết định nào?
- Cạnh được đi qua khi điều kiện nào đúng?
- Có dữ liệu nào được đọc hoặc thay đổi?
- Cạnh có tạo side effect không?
- Có giới hạn thời gian hoặc quyền truy cập không?
- Điểm bắt đầu và điểm kết thúc của đường đi là gì?

Một sơ đồ chỉ có mũi tên mà không ghi điều kiện có thể chưa đủ để đánh giá tính khả thi. Đặc biệt với nhánh if/else, guard của state machine hoặc điều kiện lọc dữ liệu, cần ghi biểu thức và dữ liệu mà biểu thức sử dụng.

### 1.2. Đường đi đơn giản và đường đi có lặp

Trong lý thuyết đồ thị, đường đi đơn giản (simple path) thường không lặp lại nút. Trong kiểm thử phần mềm, một chuỗi thực thi có thể đi qua cùng một nút hoặc cạnh nhiều lần, ví dụ retry thanh toán ba lần hoặc đọc từng phần tử của danh sách.

Vì vậy, khi nói về path coverage, cần xác định rõ đang đo:

- Đường đi đơn giản không lặp nút.
- Đường đi thực thi có thể lặp nút/cạnh.
- Đường đi từ điểm bắt đầu đến điểm kết thúc.
- Đường đi trong một phạm vi độ dài hoặc số vòng lặp đã giới hạn.

Nếu không nêu định nghĩa, hai báo cáo có thể dùng cùng tên “path coverage” nhưng có mẫu số khác nhau.

### 1.3. Đường đi hoàn chỉnh và đường đi một phần

Đường đi hoàn chỉnh (complete path) đi từ điểm bắt đầu đến một điểm kết thúc được xác định. Đường đi một phần có thể chỉ bao phủ một đoạn, ví dụ từ trạng thái chờ đến trạng thái thất bại.

Trong kiểm thử, đường đi một phần vẫn hữu ích khi:

- Một dịch vụ ngoài không thể được điều khiển toàn bộ.
- Một trạng thái ban đầu được thiết lập trực tiếp.
- Mục tiêu là kiểm tra một chuyển tiếp cụ thể.
- Đường đi đầy đủ quá dài hoặc phụ thuộc nhiều hệ thống.

Test case phải ghi rõ điểm bắt đầu và điểm kết thúc của phạm vi kiểm tra để không báo cáo một đoạn đường như thể đã bao phủ toàn bộ luồng.

## 2. Phân loại đường đi

Trước khi chọn đường để kiểm thử, phân loại chúng theo khả năng xảy ra và trạng thái thực hiện.

### 2.1. Đường đi khả thi (Feasible Path)

Đường đi khả thi là đường có ít nhất một tổ hợp đầu vào, trạng thái ban đầu và điều kiện môi trường hợp lệ để hệ thống thực sự đi qua toàn bộ chuỗi đó.

Ví dụ:

- Số dư ban đầu là 1.000.000 đồng.
- Người dùng yêu cầu rút 200.000 đồng.
- Tài khoản đang hoạt động.
- Giao dịch được xác thực.
- Hệ thống ghi nợ và trả kết quả thành công.

Nếu tất cả điều kiện đều có thể cùng đúng, đường đi này khả thi.

### 2.2. Đường đi không khả thi (Infeasible Path)

Đường đi không khả thi là đường không thể được thực hiện trong phạm vi mô hình và ràng buộc đã xác định. Nguyên nhân thường là:

- Điều kiện nhánh mâu thuẫn.
- Trạng thái đích không thể đạt tới từ trạng thái ban đầu.
- Một biến không thể đồng thời có hai giá trị loại trừ nhau.
- Guard của các chuyển tiếp không thể cùng thỏa.
- Một sự kiện không thể xuất hiện trong trạng thái đó theo hợp đồng.
- Ràng buộc dữ liệu hoặc môi trường loại trừ tổ hợp.

Ví dụ, cùng một biến x không bị thay đổi trên đường đi, nhưng đường yêu cầu đồng thời x > 10 và x < 5. Không có giá trị x nào thỏa cả hai, nên đường đó không khả thi.

### 2.3. Đường đi chưa xác định (Unknown / Undetermined)

Có trường hợp chưa đủ thông tin để kết luận:

- Điều kiện phụ thuộc dữ liệu ngoài chưa được mô tả.
- Guard gọi dịch vụ ngoài có kết quả không xác định.
- Quy tắc về sự kiện đến muộn chưa được phê duyệt.
- Mô hình thiếu quan hệ giữa hai trạng thái.
- Không biết biến có thể thay đổi giữa hai nhánh hay không.

Không nên gọi các đường này là không khả thi. Ghi trạng thái chưa xác định và xác định thông tin cần bổ sung.

### 2.4. Đường đi chưa được kiểm thử (Not Executed)

Một đường khả thi nhưng chưa có test hoặc chưa được chạy là đường chưa được kiểm thử. Nó có thể nằm trong backlog do chi phí, môi trường hoặc mức ưu tiên.

Không được đưa đường chưa kiểm thử vào danh sách infeasible để làm đẹp coverage. Báo cáo phải phân biệt rõ:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Feasible and covered | Có thể xảy ra và đã có bằng chứng thực thi | Ghi kết quả pass/fail |
| Feasible, not covered | Có thể xảy ra nhưng chưa có test hoặc chưa chạy | Thiết kế test hoặc ghi lý do hoãn |
| Infeasible | Có bằng chứng đường không thể xảy ra trong phạm vi | Lưu điều kiện mâu thuẫn và căn cứ loại |
| Unknown | Chưa đủ thông tin để kết luận | Làm rõ yêu cầu hoặc mô hình |
| Out of scope | Không thuộc phạm vi được phê duyệt | Ghi ranh giới phạm vi |

### 2.5. Không khả thi theo mô hình và không thể chạy trong môi trường

Cần phân biệt thêm:

- **Không khả thi theo nghiệp vụ/mô hình:** quy tắc hệ thống cấm hoặc điều kiện logic không thể thỏa.
- **Không khả dụng trong môi trường kiểm thử:** đường có thể xảy ra trong sản phẩm nhưng môi trường hiện tại không có thiết bị, tài khoản, dịch vụ hoặc quyền cần thiết.
- **Bị chặn tạm thời:** test không chạy được do lỗi môi trường, dữ liệu hoặc dependency.

Thiếu môi trường không chứng minh đường không thể xảy ra trong sản phẩm. Trường hợp đó nên ghi Blocked hoặc Not executed, không đánh dấu Infeasible.

## 3. Điều kiện đường đi và tính khả thi

Để xác định một đường có thể xảy ra hay không, cần kết hợp điều kiện của tất cả nhánh và guard trên đường.

### 3.1. Path condition

Path condition là biểu thức logic mô tả các điều kiện phải đồng thời đúng để đường đi được thực hiện.

Ví dụ:

~~~text
if amount > 0:
    if amount <= balance:
        debit(amount)
    else:
        reject_insufficient_funds()
else:
    reject_invalid_amount()
~~~

Đường đi đến debit có điều kiện:

~~~text
amount > 0 AND amount <= balance
~~~

Đường đi đến reject_insufficient_funds có điều kiện:

~~~text
amount > 0 AND amount > balance
~~~

Đường đi đến reject_invalid_amount có điều kiện:

~~~text
amount <= 0
~~~

Nếu amount và balance là số nguyên, đường đầu có thể khả thi khi amount = 100 và balance = 500. Đường thứ hai có thể khả thi khi amount = 600 và balance = 500. Đường thứ ba có thể khả thi khi amount = 0.

### 3.2. Kết hợp điều kiện trên cùng một biến

Ví dụ một đường yêu cầu:

~~~text
x >= 10
AND x < 10
~~~

Nếu x không thay đổi giữa hai điều kiện, path condition mâu thuẫn. Đường không khả thi.

Nhưng nếu x có thể thay đổi giữa hai điểm, ví dụ một thao tác cập nhật x, cần biểu diễn giá trị trước và sau:

~~~text
x_before >= 10
AND update_x()
AND x_after < 10
~~~

Không được kết luận mâu thuẫn chỉ vì tên biến giống nhau khi dữ liệu có thể bị cập nhật.

### 3.3. Điều kiện đường đi qua nhiều biến

Ví dụ:

- Người dùng có vai trò Admin.
- Tài khoản ở trạng thái Active.
- Yêu cầu có chữ ký hợp lệ.
- Giao dịch thuộc tổ chức mà Admin quản lý.

Path condition:

~~~text
role = Admin
AND account_status = Active
AND signature_valid = true
AND transaction.organization_id = admin.organization_id
~~~

Một tổ hợp có thể không khả thi nếu các ràng buộc khác quy định Admin chỉ quản lý tổ chức A nhưng giao dịch thuộc tổ chức B. Khi phân tích cần đưa cả ràng buộc miền dữ liệu và quan hệ vào điều kiện, không chỉ xét từng biến độc lập.

### 3.4. Điều kiện nhánh có phủ định

Khi đi qua nhánh else, phải ghi điều kiện phủ định của nhánh if theo đúng logic của chương trình.

Ví dụ:

~~~text
if age >= 18 AND age <= 60:
    allow()
else:
    reject()
~~~

Nhánh else tương ứng:

~~~text
NOT(age >= 18 AND age <= 60)
~~~

Theo định luật De Morgan:

~~~text
age < 18 OR age > 60
~~~

Không được thay bằng age < 18 AND age > 60. Biểu thức sai có thể làm phân loại đường đi khả thi thành không khả thi hoặc ngược lại.

### 3.5. Điều kiện đường đi phụ thuộc trạng thái

Với state machine, điều kiện không chỉ là giá trị dữ liệu mà còn gồm trạng thái hiện tại và lịch sử sự kiện.

Ví dụ:

~~~text
state = PAYMENT_FAILED
AND attempts < max_attempts
AND order_not_expired = true
AND event = retry_payment
~~~

Nếu trạng thái hiện tại đã là PAID, đường retry không khả thi theo mô hình, dù attempts vẫn nhỏ hơn giới hạn. Cần kết hợp điều kiện trạng thái với guard và sự kiện.

## 4. Nguyên nhân thường làm đường đi không khả thi

### 4.1. Điều kiện nhánh mâu thuẫn

Một biến không đổi bị yêu cầu thỏa hai miền loại trừ nhau.

Ví dụ:

- Nhánh thứ nhất yêu cầu score >= 80.
- Nhánh sau yêu cầu score < 50.
- Không có thao tác nào thay đổi score giữa hai điểm.

Đường chứa cả hai điều kiện là không khả thi.

### 4.2. Trạng thái không thể đạt tới

Một trạng thái có thể xuất hiện trong sơ đồ nhưng không có đường hợp lệ từ trạng thái bắt đầu. Có thể do:

- Thiếu chuyển tiếp đi vào.
- Tất cả guard đi vào đều không thể thỏa.
- Trạng thái khởi đầu không đúng.
- Sự kiện cần thiết không thể phát sinh.
- Trạng thái chỉ thuộc một luồng ngoài phạm vi.

Phải đối chiếu yêu cầu trước khi loại trạng thái. Một trạng thái không thể đạt tới trong đồ thị hiện tại có thể cho thấy mô hình thiếu cạnh, chứ không phải yêu cầu sai.

### 4.3. Ràng buộc dữ liệu không thể cùng thỏa

Ví dụ dữ liệu đơn hàng có quy tắc:

- total >= 0.
- discount <= total.
- net = total - discount.
- net > total.

Nếu không có khoản phụ thu hoặc phép biến đổi khác, các điều kiện này mâu thuẫn vì discount không âm và net không thể lớn hơn total.

Cần kiểm tra đơn vị, phép làm tròn và các bước biến đổi trước khi kết luận. Nếu total hoặc discount được thay đổi giữa các bước, cần dùng biến phiên bản hoặc biểu thức trạng thái tương ứng.

### 4.4. Ràng buộc giữa các tham số

Ví dụ:

- Phương thức thanh toán là Wallet.
- Khu vực là quốc gia không hỗ trợ Wallet.
- Yêu cầu lại giả định giao dịch được xử lý thành công.

Nếu hợp đồng quy định Wallet không khả dụng tại khu vực đó, đường thành công không khả thi. Nhưng tổ hợp Wallet + khu vực không hỗ trợ vẫn có thể là đầu vào âm khả thi: hệ thống nhận request và phải từ chối. Không loại đầu vào âm chỉ vì không thể đi đến nhánh thành công.

### 4.5. Guard loại trừ chuyển tiếp

Một đường đi có thể không khả thi vì guard trên cạnh không thể đạt. Ví dụ:

- Chỉ cho retry khi attempts < 3.
- Đường đi bắt đầu với attempts = 3.
- Không có thao tác giảm attempts trước khi retry.

Đường retry không khả thi trong trạng thái đó. Test tương ứng vẫn có thể cần thiết để xác minh hệ thống từ chối retry đúng cách; điều không khả thi là đường đi đến nhánh retry thành công, không phải request retry.

### 4.6. Điều kiện thời gian

Ví dụ:

- Đơn hết hạn tại thời điểm T.
- Một đường yêu cầu thời điểm hiện tại lớn hơn T.
- Một guard khác trên cùng đường yêu cầu thời điểm hiện tại nhỏ hơn hoặc bằng T.
- Không có thay đổi đồng hồ hoặc thời điểm tham chiếu giữa hai kiểm tra.

Đường đi mâu thuẫn về thời gian. Nhưng nếu hai dịch vụ dùng đồng hồ khác nhau hoặc giá trị thời gian được đọc ở hai thời điểm, cần mô hình hóa nguồn thời gian và sai lệch đồng hồ trước khi kết luận.

### 4.7. Sự kiện không thể xuất hiện trong ngữ cảnh

Một sự kiện có thể hợp lệ ở trạng thái này nhưng không thể phát sinh ở trạng thái khác theo giao thức.

Ví dụ, sự kiện refund_approved chỉ được phát ra sau khi có yêu cầu hoàn tiền. Nếu mô hình cho phép nó ngay sau khi đơn mới được tạo mà không có quy trình tạo yêu cầu, đường có thể là đường thừa hoặc thiếu điều kiện.

Cần xác minh sự kiện đến từ người dùng, dịch vụ ngoài hay hệ thống nội bộ; không tự giả định nguồn phát sinh.

## 5. Phân tích đường đi bằng đồ thị

Đồ thị giúp nhìn thấy cấu trúc, nhưng cần chọn thuật toán phù hợp với loại câu hỏi.

### 5.1. Kiểm tra khả năng đạt tới (Reachability)

Reachability trả lời liệu có đường từ một nút bắt đầu đến một nút đích trong đồ thị hay không.

Có thể dùng để tìm:

- Trạng thái không thể đạt tới.
- Nhánh không có đường đến kết thúc.
- Bước xử lý không được gọi.
- Trạng thái chỉ có thể đạt tới qua một sự kiện ngoài.

Reachability thuần túy trên đồ thị chỉ xem cạnh có tồn tại hay không. Nó không xét điều kiện dữ liệu trên cạnh. Nếu hai cạnh có guard mâu thuẫn, đồ thị vẫn có thể báo đích reachable dù đường thực tế không khả thi.

### 5.2. Reachability có điều kiện

Để kiểm tra đường có thể xảy ra, phải xét cả guard và ràng buộc dữ liệu. Một chuỗi cạnh chỉ khả thi khi path condition của nó có ít nhất một nghiệm thỏa miền dữ liệu và các quy tắc liên quan.

Có thể biểu diễn:

\[
PC(p) = P_1 \land P_2 \land \cdots \land P_n
\]

Trong đó P1 đến Pn là các điều kiện được tích lũy trên đường p.

- Nếu PC(p) có nghiệm hợp lệ, đường có thể khả thi.
- Nếu PC(p) mâu thuẫn trong miền đã xác định, đường không khả thi.
- Nếu không đủ thông tin hoặc solver không kết luận được, trạng thái là Unknown.

Một đường có nghiệm về mặt số học vẫn có thể không khả thi trong hệ thống nếu còn ràng buộc nghiệp vụ, quyền, môi trường hoặc side effect chưa được mô hình hóa.

### 5.3. Đếm đường đi trong đồ thị không chu trình

Nếu đồ thị có hướng là DAG (Directed Acyclic Graph), số đường đi từ nguồn đến đích là hữu hạn. Có thể tính bằng quy hoạch động:

- Gán số đường đến nút nguồn bằng 1.
- Duyệt các nút theo thứ tự topo.
- Với mỗi cạnh u → v, cộng số đường đến u vào số đường đến v.
- Giá trị tại nút đích là số đường trong đồ thị.

Cách tính này đếm đường theo cấu trúc đồ thị. Nếu có guard hoặc ràng buộc dữ liệu, số đường khả thi có thể nhỏ hơn và cần phân tích điều kiện riêng.

### 5.4. Chu trình và số đường đi không bị chặn

Nếu có một chu trình có thể được đi qua tùy ý nhiều lần, và chu trình đó nằm trên một đường từ nguồn đến đích, thì số chuỗi thực thi từ nguồn đến đích có thể là vô hạn.

Ví dụ:

~~~text
START -> PROCESS -> DECIDE
                  | retry
                  +------> PROCESS
                  | done
                  +------> END
~~~

Nếu nhánh retry không có giới hạn và luôn có thể xảy ra, hệ thống có thể lặp PROCESS tùy ý nhiều lần trước khi kết thúc. Các chuỗi có 0, 1, 2, 3, ... lần retry là những đường thực thi khác nhau. Vì số lần lặp không bị chặn, không thể liệt kê hết.

Cần lưu ý: chu trình trong đồ thị chưa đủ để kết luận có vô hạn đường thực thi khả thi. Phải có điều kiện cho phép quay lại chu trình nhiều lần và vẫn có khả năng đi đến đích. Một chu trình bị guard loại sau lần đầu hoặc không thể quay lại có thể không tạo ra vô hạn chuỗi khả thi.

### 5.5. Chu trình không thể đi đến kết thúc

Nếu chu trình có thể lặp vô hạn nhưng không có đường thoát khả thi, nó biểu diễn khả năng hệ thống không kết thúc hoặc bị kẹt. Đây là rủi ro khác với số đường đi từ nguồn đến đích không bị chặn.

Cần phân biệt:

- Có vô hạn chuỗi đi đến kết thúc do số lần lặp không giới hạn.
- Có một chuỗi thực thi vô hạn không bao giờ kết thúc.
- Có chu trình trên sơ đồ nhưng không khả thi vì guard.
- Có chu trình chỉ lặp hữu hạn vì biến đếm hoặc timeout.

Các trường hợp cần chiến lược kiểm thử khác nhau.

## 6. Vì sao số đường đi tăng rất nhanh hoặc không có giới hạn?

### 6.1. Nhiều nhánh quyết định

Nếu có n điểm quyết định độc lập, mỗi điểm có hai nhánh, số tổ hợp nhánh tối đa có thể lên đến 2^n trước khi xét các ràng buộc.

Ví dụ 10 điều kiện nhị phân có tối đa 1.024 chuỗi lựa chọn nhánh. Nhưng không phải tất cả đều khả thi, và một số chuỗi có thể dẫn đến cùng hành vi cần kiểm tra.

### 6.2. Vòng lặp không giới hạn

Vòng lặp có thể chạy số lần tùy thuộc dữ liệu hoặc điều kiện bên ngoài:

- Đọc từng phần tử đến khi hết danh sách.
- Retry đến khi thành công.
- Chờ callback đến khi timeout.
- Tiếp tục xử lý khi còn bản ghi.
- Lặp cho đến khi người dùng dừng.

Nếu không có giới hạn số vòng lặp trong mô hình, số chuỗi thực thi có thể không bị chặn.

### 6.3. Vòng lặp lồng nhau

Với hai vòng lặp, số bước có thể tăng theo tích số lần lặp. Nếu vòng ngoài chạy m lần và vòng trong chạy n lần mỗi vòng, số lượt xử lý bên trong xấp xỉ m × n. Với nhiều vòng lặp lồng nhau, tổ hợp đường đi tăng nhanh.

Nếu giới hạn mỗi vòng lặp là L1, L2, ..., Lk, số tổ hợp số lần lặp có thể lên đến tích (L1 + 1) × (L2 + 1) × ... × (Lk + 1), chưa tính các nhánh khác. Đây là một ước lượng cấu trúc, không phải số test tối thiểu.

### 6.4. Đệ quy

Một hàm hoặc quy trình có thể gọi lại chính nó. Nếu không có điều kiện dừng hữu hạn được bảo đảm, độ sâu đệ quy có thể không bị chặn. Trong kiểm thử, cần xem xét:

- Điều kiện dừng.
- Độ sâu tối đa được hỗ trợ.
- Dữ liệu gây đệ quy sâu.
- Stack hoặc tài nguyên.
- Hành vi khi đạt giới hạn.
- Trạng thái dữ liệu sau khi lỗi hoặc rollback.

### 6.5. Sự kiện bất đồng bộ và thứ tự xen kẽ

Hai hoặc nhiều sự kiện có thể được xử lý theo các thứ tự khác nhau. Ví dụ:

- Thanh toán thành công và timeout.
- Hủy đơn và bàn giao vận chuyển.
- Hai yêu cầu cập nhật cùng một bản ghi.
- Callback lặp từ nhà cung cấp.
- Worker xử lý message theo thứ tự khác nhau.

Nếu có n sự kiện độc lập, số thứ tự tuyến tính có thể lên đến n! trước khi xét ràng buộc thứ tự. Với nhiều tiến trình và vòng lặp, số lịch thực thi có thể lớn hơn nữa.

Không phải mọi thứ tự đều khác nhau về mặt nghiệp vụ. Có thể nhóm các thứ tự tương đương nếu chúng không tạo khác biệt quan sát được và có bằng chứng về tính độc lập. Tuy nhiên, không gộp các thứ tự có thể gây race condition hoặc thay đổi side effect.

### 6.6. Tổ hợp dữ liệu và trạng thái

Một đường đi có thể phụ thuộc đồng thời vào:

- Vai trò.
- Trạng thái tài khoản.
- Loại dữ liệu.
- Giá trị biên.
- Khu vực.
- Cấu hình.
- Thời gian.
- Kết quả dịch vụ ngoài.

Số đường kết hợp giữa luồng điều khiển và dữ liệu có thể tăng nhanh hơn số đường trên sơ đồ thuần túy. Cần dùng phân lớp tương đương, giá trị biên và kỹ thuật tổ hợp để chọn đại diện có căn cứ.

## 7. Kiểm soát vòng lặp bằng giới hạn có căn cứ

Khi số đường không bị chặn do vòng lặp, kiểm thử thường dùng giới hạn để tạo tập đường hữu hạn. Giới hạn phải có cơ sở, không chọn tùy ý chỉ để làm test suite nhỏ.

### 7.1. Giới hạn từ yêu cầu

Nguồn giới hạn có thể là:

- Số lần retry tối đa.
- Số bản ghi tối đa trong một lô.
- Độ sâu cây hoặc cấu trúc lồng nhau.
- Thời hạn xử lý.
- Số lần người dùng được thử.
- Giới hạn tài nguyên hoặc hợp đồng API.

Ví dụ yêu cầu cho phép tối đa 3 lần thử thanh toán. Khi đó, cần kiểm tra các trường hợp quanh giới hạn:

- Chưa thử lần nào.
- Thử lần đầu.
- Thử lần thứ hai.
- Thử lần thứ ba.
- Yêu cầu thử lần thứ tư bị từ chối.

Cần làm rõ “3 lần thử” tính số lần gửi request, số giao dịch đã tạo hay số lần thanh toán thất bại. Cách đếm khác nhau sẽ tạo đường đi và expected result khác nhau.

### 7.2. Giới hạn kiểm thử khi yêu cầu không đặt giới hạn

Nếu nghiệp vụ cho phép lặp không giới hạn, nhóm vẫn cần một phạm vi kiểm thử hữu hạn. Có thể chọn:

- 0 lần lặp.
- 1 lần lặp.
- 2 lần lặp.
- Một số lần lặp lớn hơn đại diện.
- Trường hợp đạt điều kiện dừng.
- Trường hợp không đạt điều kiện dừng trong thời hạn quan sát.
- Trường hợp vượt ngưỡng tài nguyên đã được định nghĩa.

Đây là giới hạn kiểm thử (test bound), không phải giới hạn sản phẩm. Phải ghi rõ mục tiêu và rủi ro còn lại. Không được mô tả rằng hệ thống chỉ hỗ trợ hai lần retry nếu hai lần chỉ là giới hạn của bộ test.

### 7.3. Kiểm thử vòng lặp theo các điểm quan trọng

Một cách chọn cơ bản cho vòng lặp:

| Trường hợp | Mục tiêu |
|---|---|
| 0 lần lặp | Xác minh điều kiện ban đầu không vào vòng lặp |
| 1 lần lặp | Xác minh một lượt xử lý bình thường |
| 2 lần lặp | Xác minh quay lại vòng lặp và cập nhật trạng thái |
| N lần lặp | Xác minh hành vi ở số lần đại diện |
| Đúng giới hạn | Xác minh điều kiện dừng tại ngưỡng |
| Vượt giới hạn | Xác minh từ chối hoặc xử lý vượt giới hạn |
| Điều kiện dừng ngay sau một lượt | Xác minh vòng lặp thoát đúng thời điểm |
| Không bao giờ đạt điều kiện dừng | Kiểm tra timeout, bảo vệ tài nguyên hoặc phát hiện treo theo hợp đồng |

N là giá trị đại diện theo yêu cầu và rủi ro. Với vòng lặp qua danh sách, các kích thước 0, 1, 2 và kích thước lớn có thể giúp phát hiện lỗi chỉ số hoặc xử lý phần tử cuối.

### 7.4. Phân biệt giới hạn vòng lặp và giới hạn thời gian

Vòng lặp có thể dừng theo số lần hoặc theo thời gian. Hai loại giới hạn không tương đương:

- Tối đa 3 lần thử không nhất thiết kết thúc trong 3 giây.
- Timeout 30 giây không nhất thiết chỉ cho phép 3 lần thử.
- Retry có backoff làm thời gian tổng phụ thuộc số lần và lịch chờ.
- Thời gian xử lý dịch vụ ngoài có thể làm một lượt kéo dài.

Nếu hệ thống có cả maxAttempts và deadline, cần kiểm tra tương tác giữa hai điều kiện, bao gồm trường hợp hết lượt trước deadline và deadline đến trước khi hết lượt.

### 7.5. Vòng lặp lồng nhau

Với vòng lặp lồng nhau, không nhất thiết kiểm tra toàn bộ tích các giá trị lặp. Có thể:

- Kiểm tra từng vòng độc lập ở các điểm biên.
- Kiểm tra một số tổ hợp đại diện.
- Kiểm tra trường hợp vòng trong rỗng.
- Kiểm tra vòng ngoài có một phần tử.
- Kiểm tra giới hạn tổng số thao tác.
- Bổ sung tổ hợp khi vòng trong và vòng ngoài có phụ thuộc dữ liệu.

Ví dụ xử lý đơn hàng gồm nhiều kiện, mỗi kiện có nhiều sản phẩm. Test cần xem xét đơn không có kiện, kiện rỗng, một kiện một sản phẩm, nhiều kiện và sản phẩm ở kiện cuối. Nếu giới hạn tổng sản phẩm khác giới hạn sản phẩm mỗi kiện, cần kiểm tra cả hai.

## 8. Các chiến lược giảm số đường cần kiểm thử

Không có một kỹ thuật duy nhất phù hợp mọi mô hình. Chọn theo cấu trúc luồng, rủi ro và mức bằng chứng cần đạt.

### 8.1. Statement và branch coverage

- **Statement coverage:** kiểm tra các câu lệnh hoặc bước xử lý cần thiết đã được thực thi.
- **Branch coverage:** kiểm tra mỗi nhánh quyết định đã được đi qua ít nhất một lần.

Branch coverage thường mạnh hơn statement coverage đối với logic điều kiện, nhưng không bảo đảm mọi chuỗi kết hợp nhánh đều được kiểm tra.

Một test suite có thể đạt 100% branch coverage nhưng vẫn bỏ sót lỗi chỉ xuất hiện khi hai nhánh được thực hiện theo một thứ tự cụ thể.

### 8.2. Condition coverage và MC/DC

Nếu điều kiện quyết định gồm nhiều biểu thức con, có thể dùng condition coverage hoặc Modified Condition/Decision Coverage (MC/DC) theo yêu cầu dự án.

Ví dụ:

~~~text
allow = is_admin AND account_active AND within_limit
~~~

Cần kiểm tra mỗi điều kiện con có thể nhận true/false và ảnh hưởng độc lập đến kết quả quyết định theo tiêu chí MC/DC. Kỹ thuật này hữu ích trong các miền cần bằng chứng logic mạnh, nhưng không thay thế kiểm thử đường đi hoặc dữ liệu.

### 8.3. Basis path testing

Basis path testing chọn một tập đường đi độc lập dựa trên cấu trúc đồ thị điều khiển. Độ phức tạp chu trình (cyclomatic complexity) thường được dùng để ước lượng số đường độc lập cần cho một tập basis.

Với đồ thị một thành phần liên thông, công thức thường dùng:

\[
V(G) = E - N + 2
\]

Trong đó:

- E là số cạnh.
- N là số nút.
- V(G) là độ phức tạp chu trình.

Với P thành phần liên thông độc lập, công thức tổng quát là:

\[
V(G) = E - N + 2P
\]

Chỉ số này giúp ước lượng số đường độc lập theo cấu trúc, không phải số lượng tất cả đường thực thi. Nó không chứng minh mọi đường khả thi hoặc mọi tổ hợp dữ liệu đã được kiểm tra.

### 8.4. Bounded path coverage

Bounded path coverage giới hạn đường đi theo một tiêu chí rõ ràng, ví dụ:

- Tối đa k cạnh.
- Tối đa n lần lặp.
- Tối đa m chuyển tiếp.
- Tối đa một số lần retry.
- Chỉ xét đường từ trạng thái đầu đến trạng thái cuối trong một phạm vi.

Khi báo cáo, ghi rõ bound. Ví dụ: “bao phủ các đường đi có tối đa hai lần retry” khác hoàn toàn với “bao phủ toàn bộ đường đi”.

### 8.5. Transition và transition-pair coverage

Với state machine:

- Transition coverage kiểm tra mỗi chuyển tiếp cần thiết ít nhất một lần.
- Transition-pair coverage kiểm tra các cặp chuyển tiếp liên tiếp có thể xảy ra.

Hai tiêu chí này thường hữu ích hơn việc liệt kê toàn bộ path trong mô hình có nhiều vòng lặp. Tuy vậy, vẫn cần bổ sung các đường dài hơn khi nghiệp vụ có phụ thuộc chuỗi nhiều bước.

### 8.6. Pairwise hoặc t-way cho tham số

Khi đường đi kết hợp nhiều tham số, dùng pairwise hoặc t-way để chọn các tổ hợp dữ liệu đại diện. Kỹ thuật này giảm số tổ hợp nhưng không tự bao phủ mọi đường điều khiển.

Cần kết hợp hai góc nhìn:

- Path coverage để chọn luồng thực thi.
- Combinatorial testing để chọn giá trị tham số trên luồng đó.

Không dùng pairwise để loại các đường đi bắt buộc theo yêu cầu hoặc lịch sử lỗi.

### 8.7. Risk-based path selection

Ưu tiên đường đi dựa trên:

- Tác động nếu lỗi xảy ra.
- Khả năng lỗi.
- Mức độ thường xuyên của đường.
- Lịch sử lỗi.
- Thay đổi gần đây.
- Độ phức tạp và phụ thuộc hệ thống ngoài.
- Khả năng phát hiện và phục hồi.

Đường liên quan đến tiền, quyền truy cập, dữ liệu nhạy cảm, mất dữ liệu hoặc trạng thái không thể đảo ngược thường cần ưu tiên cao.

## 9. Phân tích đường đi không khả thi bằng công cụ

Có thể dùng các kỹ thuật phân tích tự động để kiểm tra path condition. Công cụ hỗ trợ tăng tốc nhưng kết quả phải được diễn giải trong phạm vi mô hình và giả định của nó.

### 9.1. Phân tích tĩnh (Static Analysis)

Phân tích tĩnh đọc mã hoặc mô hình mà không cần thực thi toàn bộ hệ thống. Nó có thể phát hiện:

- Nhánh không thể xảy ra theo biểu thức cục bộ.
- Mã chết hoặc trạng thái không được tham chiếu.
- Điều kiện luôn true hoặc luôn false.
- Giá trị có thể null hoặc ngoài miền.
- Một số lỗi luồng dữ liệu.

Giới hạn: phân tích tĩnh có thể không biết dữ liệu runtime, cấu hình, dịch vụ ngoài hoặc hành vi phản xạ. Một cảnh báo “unreachable” cần được kiểm tra với cấu hình và phạm vi thực tế.

### 9.2. Symbolic Execution

Symbolic execution thực thi chương trình với biến tượng trưng thay vì giá trị cụ thể. Mỗi nhánh bổ sung điều kiện vào path condition. Khi điều kiện mâu thuẫn, đường có thể được đánh dấu không khả thi trong mô hình thực thi.

Ví dụ:

~~~text
Input: x is symbolic

if x > 10:
    if x < 5:
        action_A()
    else:
        action_B()
else:
    action_C()
~~~

Đường đến action_A có path condition:

~~~text
x > 10 AND x < 5
~~~

Không có nghiệm trên miền số thông thường, nên đường này không khả thi nếu x không bị thay đổi giữa hai điều kiện.

Symbolic execution có thể gặp path explosion vì mỗi nhánh tạo thêm đường. Các giới hạn solver, vòng lặp và lời gọi ngoài có thể khiến kết quả là unknown hoặc bị cắt theo bound.

### 9.3. SAT/SMT Solver

SAT/SMT solver kiểm tra liệu một tập điều kiện có nghiệm hay không. SMT hỗ trợ các miền như số nguyên, số thực, bit-vector, mảng hoặc các cấu trúc khác tùy solver.

Quy trình:

1. Chuyển điều kiện trên đường thành biểu thức.
2. Thêm miền dữ liệu và ràng buộc nghiệp vụ.
3. Gửi biểu thức cho solver.
4. Nếu SAT, đọc nghiệm và kiểm tra nó có hợp lệ trong hệ thống không.
5. Nếu UNSAT, lưu bằng chứng hoặc tập điều kiện mâu thuẫn.
6. Nếu UNKNOWN hoặc timeout, không tự kết luận đường không khả thi.

Solver chỉ giải quyết biểu thức đã mô hình hóa. Nếu thiếu guard, thiếu ràng buộc hoặc dùng sai kiểu số, kết quả có thể không phản ánh hệ thống thực.

### 9.4. Model checking

Model checking kiểm tra một mô hình trạng thái hữu hạn hoặc mô hình được trừu tượng hóa với các thuộc tính đã biểu diễn.

Có thể kiểm tra:

- Một trạng thái có thể đạt tới không?
- Một bất biến có luôn đúng không?
- Một trạng thái lỗi có thể xuất hiện không?
- Một quy trình có thể kết thúc không?
- Có đường đi dẫn tới deadlock không?

Với mô hình có không gian trạng thái lớn hoặc vô hạn, thường cần trừu tượng hóa, giới hạn hoặc kỹ thuật giảm trạng thái. Kết luận chỉ có giá trị đối với mô hình, thuộc tính và giả định đã đưa vào công cụ.

### 9.5. Test data generation

Khi path condition khả thi, công cụ có thể tạo dữ liệu đầu vào để đi qua đường đó. Dữ liệu sinh ra cần được kiểm tra:

- Có đúng kiểu và miền không?
- Có thỏa constraint nghiệp vụ không?
- Có thể thiết lập trạng thái ban đầu không?
- Có tạo được dữ liệu phụ thuộc trong hệ thống không?
- Có ổn định và tái sử dụng được không?
- Có chứa dữ liệu nhạy cảm hoặc không phù hợp môi trường không?

Nếu solver tạo nghiệm lý thuyết nhưng không thể tạo fixture thực tế, đường có thể khả thi về logic nhưng test bị blocked do setup. Ghi riêng hai trạng thái.

## 10. Ví dụ: đường đi không khả thi trong kiểm tra hạn mức

Giả sử một chức năng duyệt yêu cầu rút tiền có logic minh họa:

~~~text
if amount <= 0:
    reject_invalid_amount()
else:
    if amount > balance:
        reject_insufficient_balance()
    else:
        if account_status == "ACTIVE":
            approve()
        else:
            reject_inactive_account()
~~~

### 10.1. Các đường chính

| Path ID | Điều kiện đường đi | Kết quả |
|---|---|---|
| P-01 | amount <= 0 | Từ chối số tiền |
| P-02 | amount > 0 AND amount > balance | Từ chối vượt số dư |
| P-03 | amount > 0 AND amount <= balance AND account_status = ACTIVE | Duyệt |
| P-04 | amount > 0 AND amount <= balance AND account_status != ACTIVE | Từ chối tài khoản |

Các đường trên đều có thể khả thi nếu miền dữ liệu cho phép.

### 10.2. Đường không khả thi được thêm vào mô hình giả định

Giả sử sơ đồ hoặc tài liệu kiểm thử vô tình mô tả một đường:

~~~text
amount > 0
AND amount > balance
AND amount <= balance
~~~

Hai điều kiện cuối mâu thuẫn. Không có giá trị amount và balance nào làm đường này khả thi nếu hai biến không đổi giữa các điều kiện.

Bảng phân tích:

| Path ID | Điều kiện | Kết luận | Lý do |
|---|---|---|---|
| P-01 | amount <= 0 | Feasible | Có thể nhập 0 hoặc số âm |
| P-02 | amount > 0 AND amount > balance | Feasible | Có thể amount = 200, balance = 100 |
| P-03 | amount > 0 AND amount <= balance AND ACTIVE | Feasible | Có thể amount = 100, balance = 200 |
| P-04 | amount > 0 AND amount <= balance AND not ACTIVE | Feasible | Có thể tài khoản LOCKED |
| P-05 | amount > balance AND amount <= balance | Infeasible | Điều kiện mâu thuẫn |

P-05 không cần được tính vào số đường khả thi. Tuy nhiên, cần kiểm tra vì sao nó xuất hiện: lỗi vẽ sơ đồ, lỗi sinh test, nhầm điều kiện hoặc thiếu cập nhật biến.

### 10.3. Tạo test case cho các đường khả thi

| Test ID | amount | balance | account_status | Đường | Expected result |
|---|---:|---:|---|---|---|
| TC-WD-01 | 0 | 500 | ACTIVE | P-01 | Từ chối số tiền |
| TC-WD-02 | 200 | 100 | ACTIVE | P-02 | Từ chối vượt số dư |
| TC-WD-03 | 100 | 200 | ACTIVE | P-03 | Duyệt |
| TC-WD-04 | 100 | 200 | LOCKED | P-04 | Từ chối tài khoản |

Các giá trị chỉ minh họa. Trong dự án thật, cần dùng giới hạn và trạng thái theo yêu cầu. Có thể bổ sung biên amount = balance, số tiền ngay dưới hoặc trên số dư và giá trị tối thiểu nếu chúng thuộc phạm vi.

### 10.4. Kiểm tra nhánh riêng biệt

Dù P-05 không khả thi, các điều kiện amount > balance và amount <= balance vẫn cần được kiểm tra trên những đường riêng. Không được bỏ hai nhánh đó khỏi coverage chỉ vì tổ hợp mâu thuẫn của chúng không thể xảy ra cùng lúc.

## 11. Ví dụ: số đường đi không bị chặn do retry

Giả sử quy trình thanh toán có vòng lặp:

~~~text
PENDING
  -> gửi yêu cầu thanh toán
  -> nhận kết quả
       SUCCESS -> PAID
       FAILURE -> PENDING (retry)
~~~

Nếu không có giới hạn retry và dịch vụ có thể thất bại tùy ý nhiều lần trước khi thành công, số đường đi đến PAID không bị chặn:

- Thành công ngay lần đầu.
- Thất bại một lần rồi thành công.
- Thất bại hai lần rồi thành công.
- Thất bại ba lần rồi thành công.
- ...

Có vô hạn số chuỗi như vậy. Nếu dịch vụ có thể thất bại mãi mãi, còn có chuỗi thực thi không kết thúc.

### 11.1. Nếu yêu cầu đặt giới hạn ba lần thử

Giả sử quy tắc xác nhận:

- Tối đa ba lần gửi yêu cầu thanh toán.
- Nếu thành công ở bất kỳ lần nào, chuyển sang PAID.
- Nếu cả ba lần đều thất bại, chuyển sang PAYMENT_FAILED_FINAL.
- Không cho retry sau trạng thái cuối.

Khi đó, số lần retry được chặn. Có thể thiết kế các đường đại diện:

| Path ID | Kết quả các lần thử | Trạng thái cuối |
|---|---|---|
| R-01 | Thành công lần 1 | PAID |
| R-02 | Thất bại lần 1, thành công lần 2 | PAID |
| R-03 | Thất bại hai lần, thành công lần 3 | PAID |
| R-04 | Thất bại cả ba lần | PAYMENT_FAILED_FINAL |
| R-05 | Gửi retry lần 4 | Bị từ chối; giữ trạng thái cuối |

Nếu có nhiều loại lỗi từ nhà cung cấp, cần phân lớp lỗi và bổ sung tổ hợp theo rủi ro. Không mặc định mọi thất bại đều được retry; lỗi xác thực, lỗi cấu hình hoặc giao dịch bị từ chối có thể cần xử lý khác.

### 11.2. Xác định chính xác cách đếm

Cần làm rõ ba lần thử là:

- Ba lần người dùng bấm nút.
- Ba request được gửi đến nhà cung cấp.
- Ba giao dịch thanh toán được tạo.
- Ba lần phản hồi thất bại được ghi nhận.

Nếu hệ thống tự retry ở tầng mạng, một thao tác người dùng có thể tạo nhiều request. Mô hình phải xác định biến đếm và ranh giới đếm chính xác.

### 11.3. Test biên vòng lặp

Các test quan trọng:

- Thành công ở lần đầu.
- Thành công ở lần cuối được phép.
- Thất bại đến giới hạn.
- Yêu cầu retry vượt giới hạn.
- Timeout ở lần cuối.
- Callback thành công đến muộn sau khi trạng thái đã kết thúc.
- Request lặp không làm tăng số lần thử ngoài quy tắc.

Các test này vừa kiểm tra vòng lặp vừa kiểm tra trạng thái và side effect.

## 12. Số đường đi trong luồng dữ liệu

Đường đi không chỉ là luồng điều khiển. Dữ liệu có thể được truyền, biến đổi, lọc, lưu và đọc lại qua nhiều bước.

### 12.1. Data flow path

Một data flow path theo dõi biến từ điểm định nghĩa đến điểm sử dụng:

- Define: biến được gán giá trị.
- Use: biến được đọc trong biểu thức hoặc thao tác.
- Kill/Overwrite: giá trị bị ghi đè hoặc không còn hợp lệ.

Ví dụ:

~~~text
discount = 0                 # define
if membership == "GOLD":
    discount = subtotal * 0.1 # redefine
net_total = subtotal - discount # use
save_order(net_total)
~~~

Đường dữ liệu cần xem xét:

- Giá trị mặc định có được dùng khi không phải Gold không?
- Giá trị discount có được ghi đè đúng không?
- Nếu subtotal null hoặc âm thì xử lý ra sao?
- Có nhánh nào dùng discount trước khi khởi tạo không?
- Giá trị sau khi lưu có khớp giá trị tính toán không?

### 12.2. Definition-use pairs

Một cặp define-use (DU pair) nối điểm định nghĩa biến với điểm sử dụng mà không có định nghĩa khác ghi đè trên đường đi.

Kiểm thử data flow có thể chọn:

- All-definitions: mỗi định nghĩa được đi đến ít nhất một use phù hợp.
- All-uses: mỗi định nghĩa được kiểm tra với các use liên quan.
- All-DU-paths: kiểm tra các đường DU theo tiêu chí đã chọn, thường cần giới hạn nếu có vòng lặp.

Các tiêu chí này có thể tạo nhiều đường, đặc biệt khi biến được gán lại trong vòng lặp hoặc nhiều nhánh.

### 12.3. Đường dữ liệu không khả thi

Một DU path có thể không khả thi nếu:

- Điểm use chỉ có thể được đi tới khi biến chưa được define.
- Một nhánh ghi đè biến khiến giá trị cũ không thể tới use.
- Điều kiện đường đi mâu thuẫn.
- Kiểu dữ liệu hoặc ràng buộc làm giá trị không thể được tạo.

Ví dụ, một đường yêu cầu biến status vẫn là NEW sau khi đã đi qua thao tác luôn gán status = CLOSED. Nếu không có thao tác khôi phục, đường đó không khả thi.

Không nhầm đường dữ liệu không khả thi với lỗi dùng biến chưa khởi tạo. Lỗi chưa khởi tạo là một hành vi cần kiểm thử hoặc phát hiện; đường mô tả việc đọc giá trị không tồn tại có thể chính là đường lỗi hợp lệ cần bao phủ.

## 13. Đường đi trong hệ thống đồng thời và phân tán

Số đường thực thi có thể tăng rất lớn khi nhiều thành phần chạy đồng thời.

### 13.1. Thứ tự sự kiện

Giả sử hai sự kiện A và B có thể đến theo hai thứ tự:

- A rồi B.
- B rồi A.

Nếu cả hai thứ tự đều có thể xảy ra và tạo trạng thái hoặc side effect khác nhau, cần kiểm thử riêng.

Với ba sự kiện độc lập, có thể có đến 3! = 6 thứ tự tuyến tính. Với nhiều sự kiện, số thứ tự tăng nhanh. Tuy nhiên, một số sự kiện có quan hệ phụ thuộc, ví dụ B chỉ phát sinh sau A. Khi đó không phải mọi hoán vị đều khả thi.

### 13.2. Các thứ tự tương đương

Hai lịch thực thi có thể tương đương nếu các sự kiện độc lập, không đọc/ghi cùng dữ liệu và tạo cùng kết quả quan sát được. Có thể chọn một đại diện thay vì chạy mọi hoán vị, nhưng cần có cơ sở xác định tính độc lập.

Không gộp các thứ tự khi:

- Hai thao tác cập nhật cùng bản ghi.
- Một thao tác đọc dữ liệu do thao tác kia ghi.
- Có side effect không giao hoán.
- Có khóa, transaction hoặc race condition.
- Kết quả phụ thuộc thời điểm.
- Có thứ tự bắt buộc theo hợp đồng.

### 13.3. Kiểm thử cạnh tranh và đồng thời

Với các sự kiện cạnh tranh, có thể thiết kế:

- A hoàn tất trước B.
- B hoàn tất trước A.
- A và B bắt đầu gần đồng thời.
- A bị trì hoãn trong khi B hoàn tất.
- Một sự kiện được gửi lại.
- Một tiến trình lỗi giữa chừng rồi phục hồi.

Expected result cần xác định bất biến phải giữ, ví dụ không thu tiền hai lần, không giao hai lần hoặc không ghi đè cập nhật mới bằng dữ liệu cũ.

### 13.4. Partial order reduction

Trong kiểm thử hoặc model checking, partial order reduction giảm số lịch cần xét bằng cách tránh lặp lại các thứ tự tương đương của những hành động độc lập.

Kỹ thuật này hữu ích khi có nhiều tiến trình, nhưng cần mô hình đúng quan hệ phụ thuộc. Nếu khai báo nhầm hai thao tác là độc lập trong khi chúng cùng cập nhật một tài nguyên, việc giảm lịch có thể loại bỏ đúng tình huống gây lỗi.

## 14. Chọn đường kiểm thử theo rủi ro và mục tiêu bao phủ

Không thể kiểm thử mọi đường khi số đường không bị chặn. Mục tiêu là chọn tập hữu hạn có thể giải thích, bảo vệ các quy tắc quan trọng và ghi rõ giới hạn còn lại.

### 14.1. Ưu tiên đường quan trọng

Có thể xếp hạng theo:

- Tác động nghiệp vụ nếu sai.
- Khả năng đường được sử dụng.
- Khả năng xảy ra lỗi.
- Độ phức tạp của điều kiện.
- Mức độ phụ thuộc dịch vụ ngoài.
- Thay đổi gần đây.
- Lịch sử incident.
- Khả năng khôi phục.

Ví dụ:

| Nhóm đường | Rủi ro | Ưu tiên |
|---|---|---|
| Thanh toán thành công và ghi sổ | Rất cao | P0 |
| Thanh toán thất bại rồi retry | Cao | P1 |
| Callback trùng hoặc đến muộn | Cao | P1 |
| Đường hiển thị thông báo phụ | Thấp | P2 |
| Đường chỉ có thể xảy ra trong cấu hình không hỗ trợ | Theo phạm vi | Review |

Mức ưu tiên phải theo thang dự án. Bảng chỉ minh họa cách cân nhắc.

### 14.2. Tạo tập đường đại diện

Một tập test có thể gồm:

- Đường thành công danh định.
- Đường lỗi chính.
- Đường biên tại điều kiện quyết định.
- Đường lặp 0, 1, nhiều lần và đạt giới hạn.
- Đường có side effect quan trọng.
- Đường sự kiện sai thứ tự.
- Đường có quyền không đủ.
- Đường dữ liệu không hợp lệ.
- Đường từng gây defect.

Mỗi đường cần có mục tiêu riêng. Nếu hai đường chỉ khác dữ liệu nhưng cùng lớp, cùng điều kiện và cùng kết quả, có thể chọn đại diện. Nếu khác trạng thái, side effect hoặc điều kiện biên, cân nhắc giữ cả hai.

### 14.3. Kết hợp nhiều tiêu chí coverage

Một kế hoạch kiểm thử có thể kết hợp:

- Statement/branch coverage cho logic.
- Transition coverage cho state machine.
- Bounded path coverage cho đường có vòng lặp.
- Data-flow coverage cho define-use.
- Pairwise hoặc t-way cho tổ hợp tham số.
- Risk-based tests cho luồng quan trọng.

Không cộng các tỷ lệ này thành một phần trăm tổng hợp nếu mẫu số và mục tiêu khác nhau. Báo cáo từng tiêu chí riêng để người đọc hiểu phần nào đã được bao phủ.

## 15. Ghi nhận quyết định loại đường không khả thi

Đường không khả thi nên có hồ sơ để reviewer kiểm tra lại. Không chỉ ghi “không thể xảy ra”.

### 15.1. Thông tin cần lưu

- Path ID.
- Model hoặc graph version.
- Điểm bắt đầu và kết thúc.
- Chuỗi nút/cạnh.
- Path condition.
- Miền dữ liệu và constraint được áp dụng.
- Kết quả phân tích: SAT, UNSAT, Unknown hoặc kết luận thủ công.
- Bằng chứng hoặc điều kiện mâu thuẫn.
- Công cụ và phiên bản nếu có.
- Người review.
- Phạm vi loại trừ.
- Ngày đánh giá và điều kiện tái đánh giá.

### 15.2. Ví dụ log đường không khả thi

| Field | Giá trị minh họa |
|---|---|
| Path ID | PATH-017 |
| Model version | ORDER-MODEL-v2 |
| Path | CHECK_BALANCE → APPROVE → REJECT |
| Path condition | amount <= balance AND amount > balance |
| Result | UNSAT |
| Reason | Cùng một amount và balance không thay đổi trên đường |
| Evidence | Điều kiện guard của hai nhánh |
| Scope | Luồng duyệt rút tiền |
| Decision | Loại khỏi executable path coverage |
| Review status | Confirmed |

Nếu biến có thể thay đổi giữa hai nhánh, log này không còn hợp lệ. Khi đó phải cập nhật path condition theo giá trị trước và sau thao tác.

### 15.3. Không xóa dấu vết

Khi loại một đường:

- Giữ Path ID hoặc tham chiếu.
- Ghi lý do.
- Ghi ai xác nhận.
- Cập nhật mẫu số coverage.
- Kiểm tra lại khi model hoặc requirement thay đổi.
- Giữ test khám phá nếu đường từng bị nghi ngờ có thể xảy ra trong implementation.

Một đường không khả thi theo model version cũ có thể trở nên khả thi khi điều kiện hoặc trạng thái thay đổi.

## 16. Quy trình thực hành từ mô hình đến tập đường hữu hạn

1. **Xác định phạm vi:** chọn chức năng, luồng, điểm bắt đầu và điểm kết thúc.
2. **Đọc nguồn:** xác định requirement, rule và phiên bản mô hình.
3. **Lập đồ thị:** liệt kê nút, cạnh, guard, dữ liệu và side effect.
4. **Xác định chu trình:** tìm vòng lặp, retry, đệ quy và sự kiện có thể lặp.
5. **Xác định path condition:** kết hợp các điều kiện nhánh và guard trên từng đường.
6. **Phân tích khả thi:** kiểm tra mâu thuẫn, trạng thái và ràng buộc dữ liệu.
7. **Phân loại đường:** feasible, infeasible, unknown, not executed hoặc out of scope.
8. **Xác định bound:** dùng giới hạn nghiệp vụ hoặc test bound có giải thích.
9. **Chọn coverage:** branch, transition, basis path, bounded path, data flow hoặc t-way.
10. **Ưu tiên theo rủi ro:** giữ các đường có tác động cao, biên và lịch sử lỗi.
11. **Sinh test data:** tạo dữ liệu thỏa path condition và điều kiện setup.
12. **Viết test case:** ghi precondition, input, steps, expected result và oracle.
13. **Ghi quyết định loại trừ:** lưu path condition và bằng chứng cho đường không khả thi.
14. **Thực thi và báo cáo:** tách design coverage, execution, blocked và infeasible.
15. **Đánh giá lại:** cập nhật khi requirement, model, dữ liệu hoặc cấu hình thay đổi.

## 17. Mẫu biểu dùng trong thực tế

### 17.1. Mẫu danh sách đường đi

| Path ID | Start | End | Path summary | Loop bound | Feasibility | Risk |
|---|---|---|---|---|---|---|
| PATH-001 | START | SUCCESS | Luồng thành công | 0 | Feasible | P1 |
| PATH-002 | START | ERROR | Dữ liệu không hợp lệ | 0 | Feasible | P1 |
| PATH-003 | RETRY | SUCCESS | Thất bại rồi thành công | Tối đa 2 retry | Feasible | P1 |
| PATH-004 | START | SUCCESS | Điều kiện mâu thuẫn | 0 | Infeasible | N/A |

### 17.2. Mẫu path condition

| Path ID | Branch / Guard | Điều kiện tích lũy | Biến có thể thay đổi? |
|---|---|---|---|
| PATH-001 | G1=True | amount > 0 | Không |
| PATH-001 | G2=True | amount > 0 AND amount <= balance | Không |
| PATH-002 | G1=True, G2=False | amount > 0 AND amount > balance | Không |
| PATH-003 | G1=True, G2=True | amount > 10 AND amount < 5 | Không |

### 17.3. Mẫu log infeasible path

| Field | Nội dung |
|---|---|
| Path ID | PATH-017 |
| Model version | MODEL-v1.0 |
| Path sequence | Node A → Node B → Node D |
| Path condition | Biểu thức điều kiện tích lũy |
| Data constraints | Miền và ràng buộc biến |
| Analysis result | UNSAT / Manual proof / Unknown |
| Evidence | Điều kiện mâu thuẫn hoặc kết quả solver |
| Scope | Phạm vi áp dụng |
| Decision owner | Người review |
| Status | Proposed / Confirmed / Recheck |

### 17.4. Mẫu test case cho đường khả thi

| Field | Nội dung |
|---|---|
| Test Case ID | TC-PATH-001 |
| Requirement ID | REQ-001 |
| Model version | MODEL-v1.0 |
| Path ID | PATH-001 |
| Initial state | Trạng thái ban đầu |
| Preconditions | Điều kiện môi trường, quyền và dữ liệu |
| Input | Dữ liệu thỏa path condition |
| Steps | Chuỗi thao tác hoặc sự kiện |
| Expected result | Kết quả và trạng thái cuối |
| Side effects | Bản ghi, thông báo hoặc sự kiện phải/không được tạo |
| Oracle | Requirement hoặc rule đã phê duyệt |
| Evidence | Log, response, state và dữ liệu sau chạy |

### 17.5. Mẫu báo cáo coverage

| Coverage metric | Scope / Bound | Covered | Total | Result |
|---|---|---:|---:|---|
| Branch coverage | Các nhánh trong phạm vi | 8 | 10 | 80% |
| Transition coverage | Chuyển tiếp hợp lệ | 12 | 12 | 100% |
| Bounded path coverage | Tối đa 2 lần retry | 14 | 18 | 77,8% |
| Data-flow coverage | DU pairs được chọn | 9 | 10 | 90% |
| Infeasible paths | Đã xác nhận | 3 | 3 | Tracked |

Số liệu trên chỉ minh họa. Báo cáo thật cần định nghĩa mẫu số, cách đếm, phiên bản mô hình và lý do loại trừ. Không đưa đường infeasible vào mẫu số đường khả thi, nhưng phải báo số lượng và trạng thái xác nhận riêng.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi đường chưa chạy là không khả thi | Coverage bị thổi phồng | Tách Not executed khỏi Infeasible |
| Loại đường chỉ vì khó tạo dữ liệu | Bỏ sót hành vi có thể xảy ra | Tìm constraint và thử tạo dữ liệu |
| Chỉ xét đồ thị, không xét guard | Đếm nhầm đường có thể thực thi | Phân tích path condition |
| Giả định biến không đổi dù có thao tác ghi | Kết luận sai về mâu thuẫn | Theo dõi define, update và use |
| Coi mọi chu trình đều tạo vô hạn đường khả thi | Đánh giá sai số đường | Kiểm tra điều kiện quay lại và đường thoát |
| Không đặt bound cho vòng lặp | Không thể liệt kê hoặc thực thi hết path | Dùng giới hạn nghiệp vụ hoặc test bound |
| Không ghi rõ bound | Người đọc hiểu nhầm coverage là đầy đủ | Báo số vòng lặp hoặc độ dài tối đa |
| Chỉ kiểm tra 0 và 1 lần lặp | Bỏ sót lỗi sau nhiều lượt | Thêm nhiều lượt, ngưỡng và vượt giới hạn |
| Dùng basis path như full path coverage | Tuyên bố coverage sai | Nêu rõ basis path là tập đường độc lập |
| Dùng solver nhưng không review constraint | Kết luận UNSAT sai do mô hình thiếu | Kiểm tra miền, kiểu dữ liệu và giả định |
| Gộp mọi thứ tự sự kiện đồng thời | Bỏ sót race condition | Chỉ giảm thứ tự khi chứng minh độc lập |
| Không lưu bằng chứng loại trừ | Không thể review lại quyết định | Duy trì infeasible path log |
| Dùng một tỷ lệ coverage tổng hợp | Che khuất mục tiêu chưa đạt | Báo riêng branch, transition, path và data flow |

## 19. Checklist trước khi bàn giao

- [ ] Phạm vi đồ thị và điểm bắt đầu/kết thúc được xác định.
- [ ] Nút, cạnh, guard và dữ liệu liên quan được mô tả.
- [ ] Định nghĩa path cho phép hay không cho phép lặp được nêu rõ.
- [ ] Đường khả thi, không khả thi, chưa xác định và chưa chạy được phân biệt.
- [ ] Path condition được tạo từ tất cả nhánh và guard trên đường.
- [ ] Biến có thể thay đổi được theo dõi qua các điểm define/update/use.
- [ ] Ràng buộc dữ liệu, trạng thái, quyền và thời gian được đưa vào phân tích.
- [ ] Đường không khả thi có bằng chứng hoặc điều kiện mâu thuẫn cụ thể.
- [ ] Chu trình và vòng lặp được xác định.
- [ ] Số đường không bị chặn được phân tích theo khả năng lặp và đường thoát.
- [ ] Giới hạn vòng lặp có nguồn yêu cầu hoặc được ghi rõ là test bound.
- [ ] Các điểm 0, 1, nhiều lần, đúng giới hạn và vượt giới hạn được xem xét.
- [ ] Vòng lặp lồng nhau, đệ quy và sự kiện đồng thời được đánh giá theo rủi ro.
- [ ] Tiêu chí coverage được chọn phù hợp và có bound rõ ràng.
- [ ] Đường rủi ro cao, lịch sử lỗi và side effect quan trọng được giữ lại.
- [ ] Test data thỏa path condition và có thể thiết lập trong môi trường.
- [ ] Expected result có oracle và requirement ID.
- [ ] Quyết định loại đường được lưu và có thể review.
- [ ] Design coverage, execution status và infeasible paths được báo cáo riêng.
- [ ] Mô hình và tập đường được đánh giá lại khi yêu cầu thay đổi.

## Kết luận

Đường đi không khả thi là đường không có tổ hợp đầu vào, trạng thái và điều kiện hợp lệ để thực hiện trong phạm vi mô hình đã xác định. Đường chưa được kiểm thử hoặc bị chặn bởi môi trường không thuộc nhóm này. Muốn loại đường khỏi phạm vi thực thi, cần có path condition và bằng chứng rõ ràng.

Số đường đi có thể tăng nhanh do nhiều nhánh, dữ liệu kết hợp, vòng lặp, retry, đệ quy và thứ tự sự kiện đồng thời. Khi số đường không bị chặn, nhóm cần đặt bound có căn cứ, chọn tiêu chí bao phủ phù hợp và ưu tiên theo rủi ro. Bounded path coverage chỉ có ý nghĩa khi giới hạn được ghi rõ. Mỗi đường được giữ lại cần trở thành test case có dữ liệu, expected result và truy vết; mỗi đường bị loại cần có lý do để có thể đánh giá lại khi mô hình hoặc yêu cầu thay đổi.

