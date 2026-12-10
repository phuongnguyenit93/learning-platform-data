# Xác định coverage item theo kỹ thuật thiết kế

Coverage item là đơn vị cụ thể mà nhóm kiểm thử muốn bao phủ và có thể xác định đã được kiểm tra hay chưa. Item có thể là một lớp tương đương, một giá trị biên, một quy tắc trong bảng quyết định, một chuyển trạng thái, một tổ hợp tham số, một điều kiện logic hoặc một nhánh xử lý. Khi xác định đúng item, nhóm có thể giải thích vì sao một test case tồn tại, test đang bao phủ điều gì và còn khoảng trống nào trong yêu cầu.

Nếu chỉ đếm số test case, nhóm không biết liệu các test có kiểm tra đủ quy tắc hay chỉ lặp lại cùng một hành vi. Nếu dùng một tỷ lệ coverage chung mà không định nghĩa mẫu số, con số đó cũng không có ý nghĩa. Thiết kế coverage bắt đầu bằng việc xác định item theo kỹ thuật phù hợp, đặt mã nhận diện, liên kết item với yêu cầu và test case, rồi ghi nhận kết quả bằng chứng.

Bài học này trình bày cách xác định coverage item theo các kỹ thuật thiết kế test. Trọng tâm là biến yêu cầu, quy tắc nghiệp vụ, miền dữ liệu, bảng quyết định, mô hình trạng thái và cấu trúc logic thành các item hữu hạn, quan sát được và có thể truy vết. Nội dung cũng hướng dẫn chọn mức chi tiết, xác định mẫu số, phân tích khoảng trống, ưu tiên theo rủi ro và báo cáo coverage mà không nhầm tỷ lệ bao phủ với chất lượng tổng thể.

## 1. Coverage item là gì?

Coverage item là một đơn vị kiểm tra được xác định trước để đánh giá mức độ bao phủ của một phạm vi. Item phải đủ cụ thể để người kiểm thử biết cần tạo điều kiện nào và cần quan sát kết quả gì.

Ví dụ, yêu cầu “mã giảm giá chỉ áp dụng cho đơn hàng đủ điều kiện” còn quá rộng. Khi phân tích, có thể xác định các item:

- Mã giảm giá tồn tại.
- Mã giảm giá không tồn tại.
- Mã đã hết hạn.
- Đơn hàng đạt giá trị tối thiểu.
- Đơn hàng thấp hơn giá trị tối thiểu.
- Người dùng đã dùng hết lượt áp dụng.
- Mã chỉ áp dụng cho một nhóm sản phẩm.
- Mã không áp dụng cho nhóm sản phẩm bị loại trừ.

Mỗi item tương ứng với một điều kiện hoặc một lớp hành vi có thể được kiểm tra. Một test case có thể bao phủ nhiều item; một item cũng có thể cần nhiều test case nếu có nhiều biến thể hoặc nhiều đường thực thi.

### 1.1. Phân biệt requirement, test condition, coverage item và test case

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Requirement | Điều hệ thống phải đáp ứng | Đơn hàng phải đạt giá trị tối thiểu mới được dùng mã |
| Test condition | Khía cạnh cần kiểm tra được suy ra từ yêu cầu | Điều kiện giá trị đơn hàng |
| Coverage item | Đơn vị cụ thể dùng để đánh giá bao phủ | Giá trị đơn hàng nhỏ hơn ngưỡng |
| Test case | Bộ tiền điều kiện, dữ liệu, bước và kết quả mong đợi | Tạo đơn 99.000 đồng khi ngưỡng là 100.000 đồng, áp mã và xác minh bị từ chối |
| Evidence | Bằng chứng test đã thực hiện và kết quả | Request, response, trạng thái đơn và báo cáo chạy |

Một requirement thường sinh ra nhiều test condition. Một test condition có thể được chia thành nhiều coverage item. Test case thực hiện một hoặc nhiều item và tạo bằng chứng về kết quả.

### 1.2. Một item tốt cần có đặc điểm gì?

Coverage item nên:

- Có nguồn gốc từ requirement, quy tắc nghiệp vụ, mô hình hoặc tiêu chí coverage đã chọn.
- Có mô tả rõ, không phụ thuộc vào cách diễn giải cá nhân.
- Có điều kiện kích hoạt hoặc dữ liệu nhận diện được.
- Có expected behavior hoặc oracle để đánh giá.
- Có mã định danh ổn định.
- Có thể liên kết với một hoặc nhiều test case.
- Có trạng thái bao phủ được ghi nhận bằng bằng chứng.
- Có phạm vi và tiêu chí loại trừ rõ ràng nếu không áp dụng.

Không phải mọi câu trong tài liệu yêu cầu đều cần trở thành một item riêng. Mục tiêu là biểu diễn các khác biệt có ý nghĩa đối với hành vi hoặc rủi ro.

### 1.3. Coverage item không đồng nghĩa với test case

Ví dụ, một test case đăng ký khóa học với người học hợp lệ có thể đồng thời bao phủ:

- Lớp dữ liệu người học hợp lệ.
- Trạng thái khóa học đang mở.
- Quy tắc người học chưa đăng ký.
- Nhánh đăng ký thành công.
- Chuyển trạng thái từ chưa đăng ký sang đã đăng ký.

Vì vậy, số test case và số item được bao phủ không nhất thiết bằng nhau. Một test case dài có thể chạm nhiều item nhưng vẫn thiếu các item ở nhánh lỗi. Ngược lại, nhiều test case có thể chỉ kiểm tra lặp lại cùng một item.

## 2. Bắt đầu từ phạm vi và nguồn thông tin

Trước khi xác định item, cần biết phạm vi coverage đang đo. Không có một danh sách item duy nhất đúng cho mọi dự án.

Các nguồn thường dùng:

- Requirement chức năng và phi chức năng.
- User story và acceptance criteria.
- Quy tắc nghiệp vụ.
- Đặc tả API và schema dữ liệu.
- Miền dữ liệu và ràng buộc trường.
- State machine hoặc workflow.
- Bảng quyết định.
- Mô hình tương tác giữa các thành phần.
- Thiết kế kiến trúc và giao diện tích hợp.
- Mã nguồn khi cần structural coverage.
- Risk register, lỗi production và lịch sử thay đổi.

### 2.1. Đọc requirement để tìm khác biệt hành vi

Đọc yêu cầu và đánh dấu:

- Điều kiện đầu vào.
- Điều kiện tiền đề.
- Quy tắc cho phép và từ chối.
- Ngưỡng và giới hạn.
- Vai trò hoặc quyền.
- Trạng thái hiện tại.
- Sự kiện kích hoạt.
- Kết quả và tác động phụ.
- Thứ tự hoặc thời gian.
- Ngoại lệ và cách xử lý lỗi.

Mỗi khác biệt có thể làm thay đổi kết quả cần được xem xét như một ứng viên coverage item.

Ví dụ, câu “người học có thể đăng ký khi khóa học còn chỗ và đang mở” chứa ít nhất hai điều kiện độc lập: trạng thái khóa học và sức chứa. Nếu yêu cầu còn có điều kiện người học đủ điều kiện, số điều kiện sẽ tăng thêm.

### 2.2. Làm rõ yêu cầu mơ hồ trước khi lập item

Nếu requirement dùng từ như “nhanh”, “hợp lệ”, “thường xuyên”, “đủ điều kiện” hoặc “trong thời gian hợp lý”, cần tìm tiêu chí đo hoặc quy tắc cụ thể.

Không nên tự biến giả định thành item chính thức mà không ghi rõ. Có thể tạo mục cần làm rõ, ghi câu hỏi, người chịu trách nhiệm và trạng thái quyết định. Khi quy tắc được xác nhận, cập nhật item và liên kết tới quyết định đó.

### 2.3. Xác định ranh giới coverage

Mỗi báo cáo cần chỉ rõ:

- Module, tính năng hoặc release nào nằm trong phạm vi.
- Loại coverage đang đo.
- Phiên bản requirement hoặc mô hình.
- Những item được đưa vào mẫu số.
- Item không áp dụng và lý do.
- Những khu vực chưa có đặc tả hoặc chưa thể kiểm tra.

Không trộn coverage requirement, coverage kỹ thuật và coverage code thành một tỷ lệ duy nhất.

## 3. Quy trình chung để xác định coverage item

Có thể dùng quy trình sau cho từng requirement hoặc nhóm quy tắc:

1. Xác định hành vi và phạm vi cần kiểm tra.
2. Tách các điều kiện, dữ liệu, trạng thái và kết quả có ý nghĩa.
3. Chọn kỹ thuật thiết kế phù hợp với cấu trúc quy tắc.
4. Liệt kê item theo kỹ thuật.
5. Loại bỏ item trùng hoặc không có ý nghĩa kiểm tra.
6. Ghi expected behavior và nguồn requirement.
7. Gán ID ổn định cho item.
8. Liên kết item với test case hiện có hoặc test case cần tạo.
9. Xác định bằng chứng đủ để đánh dấu item đã được bao phủ.
10. Rà soát khoảng trống và ưu tiên theo rủi ro.

### 3.1. Chọn kỹ thuật theo hình dạng của yêu cầu

| Đặc điểm yêu cầu | Kỹ thuật phù hợp | Item thường sinh ra |
|---|---|---|
| Đầu vào chia thành các nhóm có hành vi tương tự | Equivalence partitioning | Lớp hợp lệ và không hợp lệ |
| Có giới hạn, ngưỡng hoặc điểm chuyển miền | Boundary value analysis | Giá trị sát dưới, tại và sát trên biên |
| Kết quả phụ thuộc nhiều điều kiện | Decision table testing | Quy tắc hoặc cột trong bảng quyết định |
| Hành vi phụ thuộc trạng thái hiện tại và sự kiện | State transition testing | Trạng thái, chuyển trạng thái hợp lệ và không hợp lệ |
| Nhiều tham số có thể kết hợp | Pairwise hoặc combinatorial testing | Cặp hoặc tổ hợp giá trị |
| Kết quả phụ thuộc biểu thức logic | Condition/decision coverage, MC/DC | Điều kiện nguyên tử và kết quả quyết định |
| Quy trình có luồng chính, luồng thay thế và ngoại lệ | Use-case/scenario testing | Luồng hoặc điểm quyết định trong kịch bản |
| Có mô hình đầu vào, hành động và trạng thái | Model-based testing | Trạng thái, chuyển đổi, đường đi hoặc bất biến |
| Có quan hệ giữa nhiều lần chạy | Metamorphic testing | Quan hệ kết quả giữa các input liên quan |
| Cần kiểm tra cấu trúc code | Structural coverage | Statement, branch, condition hoặc path |

Một requirement có thể cần nhiều kỹ thuật. Ví dụ, trường số tiền có thể dùng phân lớp tương đương và giá trị biên; quy tắc áp mã giảm giá có thể cần decision table; vòng đời mã giảm giá có thể cần state transition.

## 4. Xác định item bằng phân lớp tương đương

Phân lớp tương đương chia miền đầu vào thành các lớp mà các giá trị trong cùng lớp được kỳ vọng có hành vi tương tự theo quy tắc đang kiểm tra. Mỗi lớp là một ứng viên coverage item.

### 4.1. Xác định miền và quy tắc phân lớp

Với mỗi input:

1. Xác định kiểu dữ liệu và miền giá trị.
2. Xác định điều kiện hợp lệ.
3. Xác định điều kiện không hợp lệ.
4. Tìm các nhóm có cùng kết quả hoặc cùng cách xử lý.
5. Tách lớp nếu một nhóm có thể đi qua nhánh xử lý khác.
6. Chọn giá trị đại diện cho từng lớp.

Ví dụ, trường số lượng đăng ký cho phép số nguyên từ 1 đến 30:

| Item | Lớp tương đương | Giá trị đại diện | Hành vi |
|---|---|---:|---|
| EP-QTY-01 | Số nguyên trong miền hợp lệ | 5 | Chấp nhận |
| EP-QTY-02 | Số nguyên nhỏ hơn 1 | 0 | Từ chối |
| EP-QTY-03 | Số nguyên lớn hơn 30 | 31 | Từ chối |
| EP-QTY-04 | Số âm | -2 | Từ chối theo miền |
| EP-QTY-05 | Số thập phân | 2.5 | Từ chối nếu chỉ nhận integer |
| EP-QTY-06 | Chuỗi không chuyển được thành số | abc | Từ chối |
| EP-QTY-07 | Null hoặc absent | null / không gửi trường | Xử lý theo schema |

Nếu lớp số âm đã nằm trong lớp nhỏ hơn 1 và cùng một quy tắc từ chối, có thể gộp. Tuy nhiên, nếu hệ thống có thông báo lỗi hoặc nhánh xử lý khác cho số âm, nên tách item để kiểm tra khác biệt đó.

### 4.2. Phân lớp nhiều chiều

Một đối tượng có thể có nhiều trường. Không nên gộp tất cả tổ hợp trường thành một lớp nếu các trường độc lập.

Ví dụ đăng ký khóa học:

- Trạng thái học viên: active, suspended, archived.
- Trạng thái khóa học: open, closed.
- Thanh toán: paid, unpaid.
- Số chỗ: available, full.

Mỗi chiều có các lớp riêng. Decision table hoặc combinatorial testing có thể được dùng sau đó để kiểm tra tương tác giữa chúng.

### 4.3. Lớp hợp lệ và không hợp lệ

Một lớp không hợp lệ có thể gồm nhiều giá trị nhưng cùng bị từ chối. Ví dụ, chuỗi rỗng, chuỗi chỉ có khoảng trắng và chuỗi sai định dạng có thể cùng không được chấp nhận. Tuy nhiên, nếu validation phân biệt required, format và length, hãy tách chúng thành các item khác nhau.

### 4.4. Khi nào cần chia nhỏ lớp?

Tách một lớp khi:

- Các giá trị đi qua nhánh code hoặc quy tắc nghiệp vụ khác nhau.
- Mã lỗi hoặc phản hồi khác nhau.
- Tác động dữ liệu khác nhau.
- Rủi ro khác nhau.
- Có một boundary nằm trong lớp.
- Lịch sử lỗi cho thấy một giá trị đặc biệt cần theo dõi riêng.

Không chia lớp chỉ vì có thể nghĩ ra nhiều giá trị. Item cần phản ánh khác biệt có ý nghĩa.

## 5. Xác định item bằng phân tích giá trị biên

Giá trị biên tập trung vào ranh giới giữa các lớp tương đương. Lỗi thường xuất hiện ở phép so sánh, làm tròn, chuyển kiểu hoặc cách tính giới hạn.

Với miền hợp lệ từ min đến max, các giá trị đại diện thường là:

- min - 1.
- min.
- min + 1.
- Một giá trị bình thường bên trong.
- max - 1.
- max.
- max + 1.

Mỗi vị trí có thể là một coverage item nếu nó kiểm tra một hành vi biên riêng.

### 5.1. Ví dụ ngưỡng số lượng

Giả sử một lớp cho phép tối đa 30 người học.

| Item | Giá trị | Kỳ vọng |
|---|---:|---|
| BVA-CAP-01 | 29 | Còn chỗ |
| BVA-CAP-02 | 30 | Đạt giới hạn, không vượt sức chứa |
| BVA-CAP-03 | 31 | Từ chối hoặc không cho vượt giới hạn |

Nếu miền bắt đầu từ 1, bổ sung 0 và 1 để kiểm tra biên dưới. Không cần tạo nhiều test cùng một giá trị nếu chúng chỉ lặp lại cùng item và cùng oracle.

### 5.2. Biên không chỉ là số nguyên

Có thể xác định item biên cho:

- Độ dài chuỗi.
- Kích thước file.
- Số phần tử trong mảng.
- Ngày và thời gian.
- Tỷ lệ phần trăm.
- Số tiền và scale thập phân.
- Số lần retry.
- Số kết nối đồng thời.
- Kích thước trang và offset.
- Giới hạn quota.

Ví dụ với trường tên có độ dài tối đa 100 ký tự, cần biết hệ thống đếm ký tự Unicode, code point, grapheme cluster hay byte. Item biên phải dựa trên cách hệ thống thực sự định nghĩa giới hạn.

### 5.3. Biên theo thời gian

Với token hết hạn tại thời điểm E:

- Ngay trước E.
- Đúng E.
- Ngay sau E.

Cần ghi precision của clock và cách so sánh, ví dụ token hợp lệ khi now nhỏ hơn E. Nếu hệ thống chỉ lưu timestamp đến giây, không tạo kỳ vọng dựa trên nanosecond mà nền tảng không hỗ trợ.

### 5.4. Biên nhiều chiều

Nếu có hai input cùng có biên, kiểm tra tất cả giá trị biên có thể làm số test tăng nhanh. Có thể:

- Kiểm tra biên từng chiều trong khi giữ các chiều khác ở giá trị bình thường.
- Kiểm tra các tổ hợp biên có rủi ro cao.
- Dùng pairwise hoặc combinatorial testing cho tương tác.
- Dùng risk analysis để chọn các góc đặc biệt.

Không giả định kiểm tra min và max riêng lẻ đã bao phủ tương tác min-min hoặc max-max nếu quy tắc có phụ thuộc giữa hai trường.

## 6. Xác định item bằng bảng quyết định

Decision table phù hợp khi kết quả phụ thuộc vào tổ hợp nhiều điều kiện. Mỗi cột quy tắc biểu diễn một tổ hợp điều kiện và hành động tương ứng.

### 6.1. Tách điều kiện và hành động

Ví dụ quy tắc đăng ký khóa học:

- Học viên phải active.
- Khóa học phải open.
- Học viên chưa có đăng ký active.
- Khóa học còn chỗ.

Hành động: chấp nhận đăng ký hoặc từ chối với lý do phù hợp.

Bảng điều kiện:

| Điều kiện | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Học viên active? | Y | N | Y | Y | Y |
| Khóa học open? | Y | Y | N | Y | Y |
| Chưa đăng ký? | Y | Y | Y | N | Y |
| Còn chỗ? | Y | Y | Y | Y | N |
| **Hành động** |  |  |  |  |  |
| Chấp nhận | Y | N | N | N | N |
| Lý do từ chối | — | Học viên | Khóa học | Trùng đăng ký | Hết chỗ |

Mỗi cột là một ứng viên coverage item: R1 đến R5. Nếu hệ thống có thêm hành động hoặc điều kiện, mở rộng bảng.

### 6.2. Quy tắc không thể xảy ra

Một số tổ hợp có thể không hợp lệ theo mô hình. Ví dụ, học viên archived không thể có session đăng nhập active nếu trạng thái được đồng bộ nghiêm ngặt. Có thể đánh dấu tổ hợp đó là impossible hoặc không áp dụng, nhưng phải có lý do.

Không được âm thầm bỏ qua một cột khó kiểm thử. Ghi trạng thái và căn cứ để người review biết item đã được phân tích.

### 6.3. Rút gọn bảng quyết định

Có thể gộp các cột có cùng hành động nếu điều kiện khác biệt không tạo ra hành vi cần kiểm tra riêng. Tuy nhiên, nếu lý do từ chối hoặc audit khác nhau, cần giữ riêng các item.

Ví dụ, học viên inactive và khóa học closed đều bị từ chối, nhưng hệ thống có mã lỗi và thông báo khác nhau. Chúng cần hai item riêng.

### 6.4. Coverage item từ decision table

Có thể đo:

- Rule coverage: số quy tắc được kiểm tra / tổng số quy tắc áp dụng.
- Condition coverage: số điều kiện đã nhận cả hai giá trị cần thiết / tổng số điều kiện được xét.
- Action coverage: số hành động đã được kích hoạt / tổng số hành động được định nghĩa.

Cần nêu rõ đang dùng tiêu chí nào. Bao phủ mọi rule không nhất thiết đồng nghĩa mọi condition đã được kiểm tra độc lập.

## 7. Xác định item bằng chuyển trạng thái

State transition testing phù hợp với hệ thống có trạng thái và sự kiện làm thay đổi trạng thái. Item có thể là trạng thái, chuyển đổi, sự kiện, guard hoặc chuỗi chuyển đổi.

### 7.1. Liệt kê trạng thái

Ví dụ vòng đời đăng ký khóa học:

- Not Enrolled.
- Pending Payment.
- Enrolled.
- Cancelled.
- Completed.

Mỗi trạng thái cần có định nghĩa và điều kiện tồn tại rõ. Tránh tạo hai tên khác nhau cho cùng một trạng thái hoặc dùng một trạng thái cho nhiều ý nghĩa.

### 7.2. Liệt kê chuyển trạng thái

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái kế tiếp |
|---|---|---|---|
| Not Enrolled | Submit enrollment | Đủ điều kiện | Pending Payment |
| Pending Payment | Payment success | Giao dịch hợp lệ | Enrolled |
| Pending Payment | Payment failed | Theo chính sách | Not Enrolled hoặc Payment Failed |
| Enrolled | Cancel | Còn trong thời hạn hủy | Cancelled |
| Enrolled | Finish course | Đạt điều kiện hoàn tất | Completed |
| Completed | Cancel | Không cho phép | Không đổi trạng thái, trả lỗi |

Các hàng có thể trở thành transition item. Nếu cùng một sự kiện có nhiều guard, mỗi nhánh guard cần được xem xét riêng.

### 7.3. Các loại coverage

- State coverage: mỗi trạng thái được ghé thăm.
- Transition coverage: mỗi chuyển đổi được thực hiện.
- Transition-pair coverage: mỗi cặp hai chuyển đổi liên tiếp hợp lệ được thực hiện.
- Transition coverage with invalid transitions: kiểm tra cả chuyển đổi không được phép.
- Path coverage: kiểm tra các chuỗi chuyển đổi được chọn.

State coverage không đảm bảo transition coverage. Một test có thể ghé thăm mọi trạng thái nhưng bỏ qua một chuyển đổi khác dẫn vào cùng trạng thái.

### 7.4. Chuyển đổi không hợp lệ

Ví dụ, trạng thái Completed không được chuyển về Pending Payment. Đây có thể là item quan trọng vì lỗi có thể làm workflow lùi trạng thái.

Test cần xác minh:

- Request bị từ chối theo contract.
- Trạng thái không đổi.
- Không phát event hoặc tác động phụ sai.
- Audit ghi nhận đúng nếu yêu cầu.
- Retry không làm thay đổi kết quả ngoài chính sách.

### 7.5. Trạng thái thời gian và sự kiện bất đồng bộ

Một số trạng thái chuyển theo timer hoặc event đến trễ. Cần xác định item cho:

- Sự kiện đúng thứ tự.
- Sự kiện trùng.
- Sự kiện đến trễ.
- Timeout.
- Retry.
- Hủy trong lúc đang xử lý.
- Hai sự kiện cạnh tranh.
- Trạng thái terminal.

## 8. Xác định item bằng kiểm thử tổ hợp tham số

Một tính năng có thể nhận nhiều tham số. Kiểm tra toàn bộ tổ hợp có thể bùng nổ theo cấp số nhân.

Nếu có 4 tham số, mỗi tham số có 3 giá trị, toàn bộ tổ hợp là 3^4 = 81. Với nhiều tham số hơn, số lượng tăng rất nhanh.

### 8.1. Pairwise testing

Pairwise testing chọn tập test sao cho mọi cặp giá trị giữa hai tham số đều xuất hiện ít nhất một lần, trong phạm vi các tổ hợp hợp lệ.

Ví dụ:

- Browser: Chrome, Firefox.
- Role: Admin, Learner.
- Locale: vi, en.
- Payment: Paid, Unpaid.

Thay vì thử toàn bộ 2 × 2 × 2 × 2 = 16 tổ hợp, pairwise có thể tạo một tập nhỏ hơn nhưng vẫn bao phủ mọi cặp giá trị. Số test thực tế phụ thuộc ràng buộc và thuật toán sinh.

Coverage item có thể là từng cặp giá trị, ví dụ Browser=Chrome cùng Role=Admin.

### 8.2. Khi pairwise chưa đủ

Pairwise không đảm bảo phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện cùng xảy ra. Cần dùng higher-order combination hoặc kiểm tra tổ hợp rủi ro cao khi:

- Quy tắc có phụ thuộc ba chiều trở lên.
- Lỗi trước đây xuất hiện ở một tổ hợp cụ thể.
- Có tương tác bảo mật hoặc quyền.
- Các tham số có quan hệ chặt.
- Một tổ hợp hiếm có tác động lớn.

### 8.3. Ràng buộc giữa tham số

Không phải mọi tổ hợp đều hợp lệ. Ví dụ, payment method = Bank Transfer có thể không hỗ trợ currency = một loại tiền nhất định.

Cần ghi:

- Tổ hợp hợp lệ.
- Tổ hợp bị loại bởi constraint.
- Lý do không áp dụng.
- Những tổ hợp cần kiểm tra lỗi validation.

Không tính các tổ hợp không thể xảy ra vào mẫu số mà không giải thích.

### 8.4. Coverage item theo tổ hợp

Có thể theo dõi:

- Parameter value coverage.
- Pairwise coverage.
- t-wise coverage với t lớn hơn 2.
- Coverage các constraint.
- Coverage các tổ hợp rủi ro được chọn.

Báo cáo cần ghi rõ strength (pairwise, 3-wise...) và tập tổ hợp hợp lệ được tính.

## 9. Xác định item bằng điều kiện logic

Một quyết định có thể dựa trên biểu thức boolean. Ví dụ:

~~~text
canEnroll = learnerActive AND courseOpen AND hasCapacity AND NOT alreadyEnrolled
~~~

Mỗi điều kiện nguyên tử có thể ảnh hưởng đến kết quả. Coverage item có thể được xác định từ các điều kiện và kết quả quyết định.

### 9.1. Condition coverage

Condition coverage yêu cầu mỗi điều kiện nguyên tử nhận cả true và false ít nhất một lần.

Với bốn điều kiện, cần thiết kế dữ liệu để từng điều kiện độc lập được kiểm tra cả hai giá trị, trong khi các điều kiện khác được giữ phù hợp.

### 9.2. Decision coverage

Decision coverage yêu cầu kết quả của toàn bộ biểu thức quyết định nhận cả true và false.

Một test đăng ký thành công có thể làm decision true; một test từ chối có thể làm decision false. Nhưng chỉ hai test đó chưa chắc đã bao phủ từng điều kiện nguyên tử.

### 9.3. MC/DC

Modified Condition/Decision Coverage (MC/DC) yêu cầu chứng minh mỗi điều kiện có thể độc lập làm thay đổi kết quả quyết định, trong khi các điều kiện khác được kiểm soát phù hợp.

Ví dụ với biểu thức AND gồm A, B, C:

| Test | A | B | C | Decision |
|---|---|---|---|---|
| T1 | T | T | T | T |
| T2 | F | T | T | F |
| T3 | T | F | T | F |
| T4 | T | T | F | F |

Mỗi cặp T1-T2, T1-T3 và T1-T4 cho thấy một điều kiện thay đổi độc lập làm thay đổi kết quả, với các điều kiện còn lại giữ true.

MC/DC có nhiều biến thể và cách diễn giải tùy chuẩn. Cần thống nhất tiêu chí được áp dụng, nhất là khi có short-circuit, điều kiện phụ thuộc hoặc biểu thức phức tạp.

### 9.4. Condition combination và short-circuit

Nếu ngôn ngữ dừng đánh giá sau khi một điều kiện AND là false, một số condition có thể không được thực thi trong test đó. Phải phân biệt:

- Condition được gán giá trị trong dữ liệu.
- Condition thực sự được đánh giá.
- Condition độc lập làm thay đổi decision.
- Nhánh thực thi trong code.

Không suy ra MC/DC chỉ từ việc bảng dữ liệu có đủ true và false.

## 10. Xác định item bằng use case và kịch bản nghiệp vụ

Use case mô tả mục tiêu người dùng và tương tác với hệ thống. Các luồng chính, thay thế và ngoại lệ có thể trở thành coverage item.

Ví dụ use case “Đăng ký khóa học”:

- Main flow: người học chọn khóa, xác nhận điều kiện, đăng ký thành công.
- Alternate flow: khóa học miễn phí, bỏ qua thanh toán.
- Exception flow: hết chỗ.
- Exception flow: người học không đủ điều kiện.
- Exception flow: thanh toán timeout.
- Alternate flow: người học đã có đăng ký.
- Recovery flow: retry sau khi trạng thái thanh toán được tra cứu.

Mỗi flow hoặc điểm rẽ có thể là item. Cần phân biệt item theo mục tiêu nghiệp vụ với item theo từng bước giao diện; không phải mỗi click đều cần một item độc lập.

### 10.1. Coverage của kịch bản

Có thể theo dõi:

- Main flow coverage.
- Alternate flow coverage.
- Exception flow coverage.
- Actor/role coverage.
- Business outcome coverage.
- Recovery path coverage.

Một test case end-to-end có thể bao phủ nhiều bước, nhưng cần ghi rõ flow nào đã chạy và kết quả nào đã được xác minh.

### 10.2. Luồng dừng giữa chừng

Các kịch bản thường bỏ sót:

- Người dùng hủy giữa quy trình.
- Session hết hạn.
- Mất kết nối sau khi submit.
- Người dùng mở lại quy trình.
- Request được gửi hai lần.
- Một bước phụ thuộc thất bại.
- Người dùng không có quyền ở bước cuối.

Các item này đặc biệt quan trọng khi có dữ liệu được tạo dần qua nhiều bước.

## 11. Xác định item bằng model-based testing

Model-based testing dùng mô hình trừu tượng để mô tả trạng thái, thao tác, sự kiện và kết quả. Coverage item được sinh từ mô hình và tiêu chí coverage đã chọn.

Mô hình có thể là:

- State machine.
- Decision model.
- Workflow graph.
- Data flow model.
- Protocol model.
- Sequence model.

### 11.1. Các loại item trong mô hình

- Trạng thái.
- Transition.
- Guard condition.
- Event.
- Action.
- State invariant.
- Transition pair.
- Path hoặc sequence.
- Error state.
- Recovery transition.

### 11.2. Coverage phụ thuộc mục tiêu mô hình

Một mô hình có thể có hàng trăm đường đi. Không nhất thiết phải chạy tất cả nếu mục tiêu chỉ là transition coverage. Ngược lại, nếu yêu cầu bảo đảm một chuỗi sự kiện cụ thể, chỉ bao phủ mọi transition riêng lẻ có thể chưa đủ.

Cần ghi rõ mô hình, phiên bản, tiêu chí coverage và giới hạn độ sâu đường đi.

### 11.3. Model phải phản ánh đúng hợp đồng

Mô hình sai có thể tạo ra coverage cao nhưng test không có giá trị. Mỗi state, guard và transition cần truy vết tới requirement hoặc quyết định nghiệp vụ.

Nếu có một hành vi chưa được đặc tả, đánh dấu khoảng trống cần xác nhận thay vì tự đưa vào mô hình như quy tắc chắc chắn.

## 12. Xác định item bằng quan hệ biến hình (Metamorphic Testing)

Trong một số bài toán, khó biết expected output chính xác cho từng input. Metamorphic testing kiểm tra quan hệ giữa kết quả của nhiều lần chạy với input có quan hệ xác định.

Ví dụ:

- Sắp xếp danh sách rồi sắp xếp lại phải giữ cùng thứ tự kết quả.
- Thêm một phần tử không liên quan không làm thay đổi kết quả tìm kiếm theo khóa khác.
- Chuẩn hóa dữ liệu hai lần phải cho cùng kết quả với một lần nếu phép chuẩn hóa idempotent.
- Với một bộ lọc, thu hẹp tập đầu vào không được làm số kết quả tăng nếu quy tắc lọc đơn điệu.

Coverage item có thể là từng quan hệ biến hình, ví dụ “thêm phần tử ngoài điều kiện không làm thay đổi kết quả truy vấn”.

Cần kiểm tra tiền đề của quan hệ. Không phải mọi phép tính đều đơn điệu hoặc idempotent; làm tròn, thứ tự, ngẫu nhiên và trạng thái có thể làm quan hệ thay đổi.

## 13. Xác định item bằng fuzzing và property-based testing

Fuzzing và property-based testing sinh nhiều đầu vào để kiểm tra thuộc tính. Coverage item có thể gắn với:

- Property hoặc invariant.
- Lớp dữ liệu.
- Nhóm mutation.
- Nhánh parser hoặc validator.
- Seed corpus.
- Giới hạn kích thước và độ sâu.
- Loại lỗi được kỳ vọng.

Không nên coi số lượng input được sinh là coverage item. Chạy một triệu input không nói rõ những quy tắc nào đã được kiểm tra nếu không có phân loại và oracle.

### 13.1. Property coverage

Ví dụ property cho tính toán học phí:

- Tổng học phí không âm.
- Giảm giá không vượt số tiền trước giảm.
- Kết quả làm tròn theo chính sách tiền tệ.
- Mã không hợp lệ không tạo giao dịch.
- Cùng input và cùng cấu hình cho cùng output nếu hàm deterministic.

Mỗi property là một item hoặc một nhóm item, tùy độ phức tạp. Cần liên kết property với requirement nguồn.

### 13.2. Coverage của dữ liệu sinh

Có thể đo xem generator đã tạo được:

- Các lớp tương đương.
- Giá trị biên.
- Kiểu dữ liệu đặc biệt.
- Tổ hợp tham số.
- Cấu trúc lồng nhau.
- Trạng thái lỗi.
- Các nhánh validation.

Coverage của generator khác với coverage của code. Generator có thể tạo đủ lớp nhưng oracle yếu; code có thể được chạy qua nhánh nhưng kết quả không được xác minh.

## 14. Structural coverage và coverage từ mã nguồn

Structural coverage đo phần cấu trúc chương trình được thực thi bởi test. Đây là loại coverage khác với coverage dựa trên requirement và kỹ thuật thiết kế.

Các tiêu chí phổ biến:

| Tiêu chí | Đơn vị được đo | Câu hỏi |
|---|---|---|
| Statement coverage | Câu lệnh | Câu lệnh nào đã chạy? |
| Branch coverage | Nhánh quyết định | Mỗi nhánh true/false đã được đi qua chưa? |
| Condition coverage | Điều kiện nguyên tử | Mỗi điều kiện đã nhận true và false chưa? |
| MC/DC | Ảnh hưởng độc lập của điều kiện | Mỗi điều kiện có thể độc lập làm đổi decision không? |
| Function coverage | Hàm hoặc method | Hàm nào đã được gọi? |
| Path coverage | Đường thực thi | Những đường đi nào đã được chạy? |

### 14.1. Tạo item từ code

Nếu mục tiêu là branch coverage, mỗi nhánh quyết định là một item. Ví dụ:

~~~text
if learner.isActive:
    allowEnrollment()
else:
    rejectEnrollment()
~~~

Có thể tạo:

- BR-ENR-01: nhánh learner active.
- BR-ENR-02: nhánh learner inactive.

Nếu code thay đổi, ID branch có thể không ổn định. Nên liên kết item với requirement hoặc component và để công cụ coverage ánh xạ tới dòng/branch theo từng build.

### 14.2. Structural coverage không chứng minh yêu cầu đúng

Một nhánh có thể được chạy nhưng assertion không kiểm tra kết quả. Statement coverage cao cũng không chứng minh các quy tắc nghiệp vụ đã được xác minh.

Ví dụ, test gọi hàm tính giảm giá nhưng không kiểm tra số tiền sau giảm. Code được thực thi, nhưng yêu cầu tính đúng discount chưa có bằng chứng.

### 14.3. Path coverage có thể không khả thi toàn phần

Số đường đi có thể tăng rất nhanh do vòng lặp, recursion và tổ hợp điều kiện. Một số đường không thể xảy ra do constraint.

Cần xác định tiêu chí thực tế: bounded path, basis path hoặc các đường rủi ro cao. Ghi rõ giới hạn thay vì báo “100% path coverage” khi công cụ chỉ đo một phạm vi nhỏ.

## 15. Chọn mức chi tiết của coverage item

Item quá rộng khiến coverage khó đánh giá; item quá nhỏ khiến danh sách phình to và khó duy trì.

### 15.1. Item quá rộng

Ví dụ: “Đăng ký khóa học hoạt động đúng.”

Không rõ đã kiểm tra điều kiện học viên, trạng thái khóa học, sức chứa, thanh toán hay retry. Item này không giúp xác định khoảng trống.

### 15.2. Item quá nhỏ

Ví dụ, tách mỗi giá trị bình thường 5, 6, 7, 8 thành item riêng dù chúng thuộc cùng lớp và cùng hành vi. Danh sách sẽ dài nhưng không tăng đáng kể độ phân biệt.

### 15.3. Quy tắc chọn granularity

Tách item khi có ít nhất một khác biệt có ý nghĩa:

- Expected behavior khác.
- Nhánh hoặc rule khác.
- Mức rủi ro khác.
- Tác động dữ liệu khác.
- Phản hồi hoặc mã lỗi khác.
- Boundary hoặc transition riêng.
- Yêu cầu audit hoặc truy vết riêng.

Gộp item khi các giá trị chỉ là đại diện thay thế trong cùng lớp, cùng hành vi và cùng oracle.

### 15.4. Ví dụ trước và sau khi điều chỉnh

| Item rộng hoặc trùng | Item có thể đánh giá |
|---|---|
| Đăng ký thành công | Học viên active, khóa học open, còn chỗ và chưa đăng ký |
| Kiểm tra số lượng | Giá trị dưới min, tại min, trong miền, tại max và trên max |
| Kiểm tra trạng thái | Mỗi transition hợp lệ và các transition bị cấm quan trọng |
| Kiểm tra quyền | Mỗi vai trò với hành động được phép và bị từ chối |
| Test API | Request hợp lệ, thiếu field bắt buộc, sai kiểu và lỗi xác thực |

## 16. Đặt ID và mô tả coverage item

ID nên ngắn, ổn định và thể hiện nhóm kỹ thuật hoặc đối tượng. Tránh nhúng thông tin dễ thay đổi như số dòng code hoặc thứ tự test case.

Ví dụ:

| Prefix | Nhóm item | Ví dụ |
|---|---|---|
| EP | Equivalence partition | EP-LEARNER-VALID |
| BVA | Boundary value | BVA-CAPACITY-MAX |
| DT | Decision table | DT-ENROLL-RULE-04 |
| ST | State transition | ST-PAYMENT-REFUND |
| PAIR | Pairwise combination | PAIR-ROLE-BROWSER |
| COND | Logical condition | COND-ENROLL-HAS-CAPACITY |
| UC | Use case flow | UC-ENROLL-ALTERNATE-02 |
| MBT | Model-based item | MBT-ORDER-TRANSITION-07 |
| META | Metamorphic relation | META-FILTER-MONOTONIC |
| SC | Structural coverage | SC-VALIDATOR-BRANCH-02 |

### 16.1. Trường thông tin của item

Một item register có thể gồm:

| Trường | Nội dung |
|---|---|
| Item ID | Mã ổn định |
| Item name | Tên ngắn, phân biệt |
| Technique | EP, BVA, DT, ST, pairwise... |
| Source ID | Requirement, rule, model hoặc code reference |
| Description | Điều kiện hoặc hành vi được bao phủ |
| Input/condition | Dữ liệu hoặc điều kiện kích hoạt |
| Expected behavior | Kết quả hoặc invariant |
| Risk | Mức rủi ro |
| Applicability | Applicable, N/A hoặc pending clarification |
| Test case IDs | Các test case liên kết |
| Evidence | Run ID, report, trace hoặc artifact |
| Status | Planned, covered, failed, blocked, waived |
| Version | Phiên bản requirement hoặc mô hình |

Không phải dự án nào cũng cần tất cả trường. Chọn tối thiểu đủ để duy trì truy vết và giải thích kết quả.

### 16.2. ID ổn định qua thay đổi

Khi requirement đổi câu chữ nhưng hành vi vẫn giữ nguyên, có thể giữ item ID và cập nhật version hoặc mô tả. Nếu semantics thay đổi đáng kể, tạo item mới hoặc ghi quan hệ supersedes.

Không tái sử dụng ID cũ cho một hành vi khác vì sẽ làm đứt lịch sử test và báo cáo.

## 17. Liên kết coverage item với test case

Quan hệ giữa item và test case thường là nhiều-nhiều:

- Một test case có thể bao phủ nhiều item.
- Một item có thể được kiểm tra bởi nhiều test case.
- Một item có thể cần test dương, âm và boundary.
- Một test case có thể bị vô hiệu nếu dữ liệu hoặc môi trường không đáp ứng tiền điều kiện.

### 17.1. Coverage matrix

Ví dụ:

| Coverage item | TC-01 | TC-02 | TC-03 | TC-04 |
|---|---|---|---|---|
| EP-LEARNER-ACTIVE | X |  |  | X |
| BVA-CAPACITY-MAX |  | X |  |  |
| DT-ENROLL-RULE-01 | X |  |  |  |
| DT-ENROLL-RULE-04 |  | X |  |  |
| ST-ENROLL-PENDING |  |  | X |  |
| ST-ENROLL-CANCELLED |  |  | X |  |

Ma trận giúp nhìn thấy item chưa có test, test case không liên kết item hoặc item được kiểm tra ở nhiều nơi.

### 17.2. Liên kết phải có căn cứ

Không đánh dấu X chỉ vì tên test case có từ khóa tương tự item. Cần xác minh:

- Tiền điều kiện tạo được item.
- Test thực sự thực hiện hành vi tương ứng.
- Assertion kiểm tra expected behavior.
- Bằng chứng có thể truy xuất.
- Test chạy trên phiên bản phù hợp.

Nếu test chỉ đi qua code mà không xác minh kết quả, item có thể được đánh dấu executed nhưng chưa covered theo tiêu chí xác minh.

### 17.3. Phân biệt planned, executed và covered

Các trạng thái nên tách rõ:

- Planned: đã xác định item và dự kiến có test.
- Implemented: test case đã được tạo.
- Executed: test đã chạy.
- Covered: test đã chạy và có bằng chứng đạt tiêu chí bao phủ.
- Failed: test chạy và phát hiện vi phạm.
- Blocked: không thể chạy vì dependency hoặc môi trường.
- Not applicable: item không áp dụng với căn cứ.
- Waived: có quyết định chấp nhận rủi ro và người phê duyệt.

Một test Fail vẫn có thể chứng minh item đã được thực thi và phát hiện lỗi. Báo cáo nên phân biệt execution coverage với passing coverage.

## 18. Tính coverage và xác định mẫu số

Coverage percentage chỉ có ý nghĩa khi tử số, mẫu số và quy tắc loại trừ được định nghĩa.

Công thức tổng quát:

\[
Coverage = \frac{Số\ item\ được\ bao\ phủ}{Tổng\ số\ item\ áp\ dụng} \times 100\%
\]

Cần xác định “được bao phủ” có nghĩa là test đã chạy, assertion đã đạt hay chỉ có test case được liên kết.

### 18.1. Ví dụ tính coverage

Một danh sách có 40 item:

- 30 item có test đã chạy và đạt.
- 4 item có test chạy nhưng Fail.
- 3 item Blocked.
- 2 item chưa có test.
- 1 item được xác nhận Not Applicable.

Nếu đo execution coverage, có thể tính 34/39 item áp dụng đã được thực thi. Nếu đo passing coverage, chỉ 30/39 item đạt. Cần ghi rõ định nghĩa trong báo cáo.

Item Not Applicable không nằm trong mẫu số nếu quyết định loại trừ hợp lệ được ghi nhận. Item Blocked vẫn nằm trong mẫu số vì chưa có bằng chứng bao phủ.

### 18.2. Không loại item khó khỏi mẫu số

Không được loại item chỉ vì:

- Chưa có môi trường.
- Khó tự động hóa.
- Test chạy lâu.
- Dependency không sẵn sàng.
- Test đang Fail.
- Chưa có người phụ trách.

Các trường hợp đó cần được ghi là blocked, deferred hoặc risk accepted theo quyết định có thẩm quyền, không được đổi thành N/A.

### 18.3. Nhiều loại coverage cần báo riêng

Ví dụ:

| Loại coverage | Tỷ lệ | Mẫu số |
|---|---:|---|
| Requirement coverage | 92% | Requirement áp dụng |
| Equivalence class coverage | 88% | Lớp tương đương đã xác định |
| Boundary coverage | 75% | Boundary item |
| Decision rule coverage | 100% | Rule hợp lệ |
| State transition coverage | 90% | Transition áp dụng |
| Branch coverage | 84% | Branch trong build |

Không cộng hoặc lấy trung bình các tỷ lệ này nếu chưa có phương pháp tổng hợp được định nghĩa. Chúng đo các đối tượng khác nhau.

## 19. Coverage theo rủi ro

Không phải mọi item có mức quan trọng ngang nhau. Có thể dùng risk coverage để biết các item rủi ro cao đã được kiểm tra tới đâu.

### 19.1. Gán rủi ro cho item

Có thể đánh giá:

- Severity: mức độ hậu quả nếu lỗi xảy ra.
- Likelihood: khả năng lỗi xảy ra.
- Exposure: số người dùng, giao dịch hoặc dữ liệu bị ảnh hưởng.
- Detectability: khả năng phát hiện trước khi tác động lan rộng.
- Recovery cost: chi phí và thời gian phục hồi.

Một thang điểm hoặc ma trận rủi ro phải được định nghĩa cho dự án. Không dùng điểm số giả chính xác nếu chưa có căn cứ.

### 19.2. Ưu tiên coverage item

Ví dụ:

| Item | Rủi ro | Ưu tiên |
|---|---|---|
| Chặn đăng ký vượt sức chứa | Cao | Kiểm tra nhiều lịch và boundary |
| Không cho học viên archived đăng ký | Cao | Kiểm tra positive/negative và quyền |
| Hiển thị mô tả khóa học | Thấp hơn | Kiểm tra nội dung và fallback |
| Gửi email thông báo chậm | Theo SLA thông báo | Kiểm tra retry và backlog |

### 19.3. Risk-weighted coverage

Có thể tính tỷ lệ trọng số nếu tổ chức đã thống nhất cách gán trọng số:

\[
Risk\ Coverage = \frac{\sum trọng\ số\ item\ đã\ bao\ phủ}{\sum trọng\ số\ item\ áp\ dụng} \times 100\%
\]

Cần công bố cách gán trọng số, cách xử lý Fail và Blocked, cũng như cách loại trừ N/A. Risk-weighted coverage bổ sung cho tỷ lệ item đơn giản; không thay thế nó và không nên che giấu item quan trọng chưa được kiểm tra.

## 20. Phân tích khoảng trống coverage

Coverage gap là item áp dụng nhưng chưa có bằng chứng đạt tiêu chí bao phủ. Phân tích gap giúp nhóm quyết định cần tạo test mới, sửa test, làm rõ requirement hay xử lý giới hạn môi trường.

### 20.1. Các loại gap

- Requirement chưa có test condition.
- Test condition chưa được tách thành item.
- Item chưa có test case.
- Test case có nhưng chưa chạy.
- Test bị blocked.
- Test chạy nhưng assertion chưa kiểm tra item.
- Test Fail.
- Item có test nhưng không có traceability.
- Item có test nhưng dùng dữ liệu hoặc phiên bản sai.
- Mô hình hoặc requirement đã thay đổi nhưng test chưa cập nhật.

### 20.2. Cách điều tra

Với mỗi gap:

1. Xác minh item còn áp dụng không.
2. Kiểm tra requirement nguồn và version.
3. Kiểm tra test case đã liên kết.
4. Xác minh tiền điều kiện và dữ liệu.
5. Kiểm tra môi trường hoặc dependency.
6. Xác định có cần test mới hay chỉnh test hiện tại.
7. Đánh giá rủi ro nếu chưa thể bao phủ.
8. Gán owner và thời hạn xử lý.
9. Cập nhật trạng thái sau khi có bằng chứng.

### 20.3. Ví dụ gap register

| Gap ID | Coverage item | Nguyên nhân | Hành động |
|---|---|---|---|
| GAP-01 | BVA-CAPACITY-MAX | Chưa có dữ liệu đúng tại ngưỡng | Tạo fixture boundary |
| GAP-02 | DT-ENROLL-RULE-04 | Test chỉ kiểm tra response, chưa kiểm tra không tạo đăng ký | Bổ sung assertion database |
| GAP-03 | ST-PAYMENT-REFUND | Sandbox không hỗ trợ trạng thái refund cần thiết | Virtualize lỗi và bổ sung contract test |
| GAP-04 | BR-AUTH-ADMIN | Branch mới chưa có test | Tạo test quyền admin và learner |

## 21. Coverage trong quá trình thay đổi requirement

Coverage không phải danh sách tĩnh. Khi requirement hoặc thiết kế thay đổi, item có thể được thêm, sửa, gộp hoặc loại bỏ.

### 21.1. Phân loại thay đổi

- Requirement mới: xác định item mới.
- Điều kiện mới: cập nhật decision table hoặc logic item.
- Ngưỡng thay đổi: cập nhật boundary item và expected value.
- Trạng thái mới: thêm state và transition.
- API field mới: xem xét equivalence class, contract và combination.
- Rule bị xóa: đánh dấu item superseded hoặc retired.
- Refactor code: cập nhật structural mapping nếu tiêu chí code coverage thay đổi.

### 21.2. Impact analysis

Với mỗi thay đổi, xác định:

- Requirement hoặc rule bị ảnh hưởng.
- Coverage item liên quan.
- Test case cần sửa hoặc thêm.
- Test regression cần chạy.
- Bằng chứng cũ có còn hợp lệ không.
- Mẫu số coverage có thay đổi không.

Không giữ coverage 100% bằng cách xóa item cũ mà không lưu lịch sử. Cần ghi lý do retire và version hiệu lực.

### 21.3. Versioning

Nên lưu version hoặc revision của:

- Requirement.
- Decision table.
- State model.
- Coverage item register.
- Test case.
- Build hoặc release.
- Kết quả thực thi.

Nhờ đó, nhóm có thể trả lời coverage của release nào được tính theo bộ quy tắc nào.

## 22. Coverage của dữ liệu, API và miền nghiệp vụ

Một số phạm vi cần item chuyên biệt.

### 22.1. Dữ liệu

Có thể xác định item cho:

- Kiểu dữ liệu.
- Required, optional, nullable và default.
- Độ dài và miền giá trị.
- Unique và referential integrity.
- Encoding và Unicode.
- Null, empty và absent.
- Giá trị lịch sử.
- Dữ liệu trùng hoặc lỗi.
- Quan hệ giữa bản ghi.

### 22.2. API contract

Có thể xác định item cho:

- HTTP method và endpoint.
- Request schema.
- Response schema.
- Status code.
- Authentication và authorization.
- Error format.
- Pagination.
- Idempotency.
- Rate limit.
- Version compatibility.
- Unknown field và null semantics.

Một test API có thể bao phủ nhiều item, nhưng cần kiểm tra đúng response và side effect. Chỉ xác minh status code 200 là chưa đủ.

### 22.3. Quy tắc nghiệp vụ

Có thể xác định item cho:

- Điều kiện cho phép.
- Điều kiện từ chối.
- Ưu tiên giữa nhiều quy tắc.
- Ngoại lệ.
- Tính toán và làm tròn.
- Giới hạn và quota.
- Thứ tự sự kiện.
- Trạng thái cuối.
- Tác động phụ.
- Quyền và phạm vi dữ liệu.

## 23. Tránh trùng lặp và tối ưu bộ test

Một item có thể được bao phủ bởi nhiều test vì lý do khác nhau. Tuy nhiên, test trùng lặp không có thêm giá trị làm tăng chi phí bảo trì.

### 23.1. Khi nào giữ nhiều test cho một item?

Giữ nhiều test nếu chúng cung cấp bằng chứng khác nhau, ví dụ:

- Unit test kiểm tra transform.
- Integration test kiểm tra database constraint.
- API test kiểm tra error contract.
- End-to-end test kiểm tra luồng người dùng.
- Resilience test kiểm tra retry sau timeout.

Chúng cùng liên quan một item nhưng xác minh ở các lớp khác nhau.

### 23.2. Khi nào có thể gộp?

Có thể xem xét gộp khi:

- Cùng input class và cùng oracle.
- Không có khác biệt rủi ro.
- Test không kiểm tra thêm tầng hoặc tác động nào.
- Việc gộp không làm setup quá phức tạp.
- Kết quả vẫn dễ chẩn đoán.

Không gộp quá nhiều item vào một test dài khiến khi Fail khó xác định nguyên nhân.

### 23.3. Chọn test suite tối thiểu

Có thể xem coverage matrix như một bài toán chọn tập test: chọn số test phù hợp để bao phủ toàn bộ item mục tiêu với chi phí hợp lý.

Tuy nhiên, không chỉ tối ưu số lượng test. Cần cân nhắc:

- Thời gian chạy.
- Mức cô lập.
- Khả năng chẩn đoán.
- Rủi ro khi test bị flaky.
- Tầng kiểm tra.
- Chi phí môi trường.
- Khả năng chạy song song.

Một test case bao phủ nhiều item có thể hiệu quả, nhưng nếu một lỗi setup làm toàn bộ test bị Blocked thì suite mất nhiều bằng chứng cùng lúc.

## 24. Báo cáo coverage và cách diễn giải

Báo cáo coverage nên giúp người đọc biết phạm vi, mẫu số, trạng thái và rủi ro còn lại.

### 24.1. Nội dung báo cáo tối thiểu

- Release hoặc build.
- Phiên bản requirement và item register.
- Loại coverage.
- Tổng item áp dụng.
- Số item có test.
- Số item đã thực thi.
- Số item đạt.
- Số item Fail.
- Số item Blocked.
- Số item N/A và lý do.
- Gap rủi ro cao.
- Giới hạn đo lường.
- Người phụ trách và quyết định chấp nhận rủi ro.

### 24.2. Ví dụ báo cáo

| Trạng thái | Số item |
|---|---:|
| Tổng item được xác định | 50 |
| Applicable | 48 |
| Covered và Pass | 38 |
| Executed nhưng Fail | 4 |
| Blocked | 3 |
| Chưa có test | 3 |
| Not Applicable | 2 |

Từ bảng này có thể tính:

- Passing coverage: 38/48.
- Execution coverage: 42/48 nếu cả 4 item Fail và 38 item Pass đều đã thực thi.
- Test implementation coverage có thể khác nếu tính item đã có test case nhưng chưa chạy.

Báo cáo phải ghi công thức và không gọi tất cả các tỷ lệ này bằng cùng một tên.

### 24.3. Không dùng coverage làm mục tiêu duy nhất

Tỷ lệ cao có thể đạt được bằng cách chọn item quá nhỏ, bỏ qua rủi ro hoặc đánh dấu N/A tùy tiện. Coverage là một chỉ báo về phạm vi kiểm tra, không phải bằng chứng rằng hệ thống không còn lỗi.

Cần kết hợp:

- Mức độ nghiêm trọng của lỗi còn mở.
- Risk coverage.
- Chất lượng assertion.
- Test data và môi trường.
- Kết quả regression.
- Lỗi production và phản hồi người dùng.
- Các giới hạn chưa kiểm tra.

## 25. Ví dụ thực hành tổng hợp: xác định coverage item cho đăng ký khóa học

Giả sử yêu cầu:

> Học viên active có thể đăng ký khóa học đang mở nếu chưa đăng ký trước đó và khóa học còn chỗ. Nếu khóa học có phí, học viên chỉ được xác nhận đăng ký sau khi thanh toán thành công. Một học viên không được có hai đăng ký active cho cùng khóa học.

### 25.1. Tách điều kiện

- Learner active?
- Course open?
- Already enrolled?
- Has capacity?
- Course paid?
- Payment successful?
- Existing active enrollment?

Các điều kiện này được nhóm theo quy tắc và mô hình. Không phải tất cả đều độc lập; ví dụ payment success chỉ có ý nghĩa với khóa học có phí.

### 25.2. Item phân lớp tương đương

| Item ID | Thuộc tính | Lớp |
|---|---|---|
| EP-LEARNER-01 | Trạng thái học viên | Active |
| EP-LEARNER-02 | Trạng thái học viên | Inactive hoặc suspended |
| EP-COURSE-01 | Trạng thái khóa học | Open |
| EP-COURSE-02 | Trạng thái khóa học | Closed |
| EP-ENROLL-01 | Đăng ký hiện tại | Chưa có |
| EP-ENROLL-02 | Đăng ký hiện tại | Đã có active enrollment |
| EP-PAY-01 | Thanh toán | Paid |
| EP-PAY-02 | Thanh toán | Failed hoặc pending |

### 25.3. Item giá trị biên

Giả sử khóa học có sức chứa 30:

| Item ID | Điều kiện | Giá trị |
|---|---|---:|
| BVA-CAP-01 | Một chỗ còn lại | 1 |
| BVA-CAP-02 | Vừa đạt sức chứa | 30 đăng ký |
| BVA-CAP-03 | Vượt sức chứa | 31 đăng ký nếu dữ liệu có thể tạo để kiểm tra bảo vệ |
| BVA-CAP-04 | Không còn chỗ | 0 chỗ còn lại |

Nếu sức chứa là một invariant được bảo vệ ở database, item BVA-CAP-03 có thể được kiểm tra qua request đồng thời hoặc dữ liệu seed không hợp lệ tùy tầng kiểm thử.

### 25.4. Item bảng quyết định

| Rule | Learner active | Course open | Chưa đăng ký | Còn chỗ | Kết quả |
|---|---|---|---|---|---|
| DT-ENR-01 | Y | Y | Y | Y | Cho phép bước đăng ký |
| DT-ENR-02 | N | Y | Y | Y | Từ chối |
| DT-ENR-03 | Y | N | Y | Y | Từ chối |
| DT-ENR-04 | Y | Y | N | Y | Từ chối trùng |
| DT-ENR-05 | Y | Y | Y | N | Từ chối hết chỗ |

Sau bước này, quy tắc thanh toán được áp dụng nếu khóa học có phí.

### 25.5. Item chuyển trạng thái

| Item ID | Trạng thái hiện tại | Sự kiện | Trạng thái kế tiếp |
|---|---|---|---|
| ST-ENR-01 | Not Enrolled | Submit hợp lệ | Pending Payment hoặc Enrolled |
| ST-ENR-02 | Pending Payment | Payment success | Enrolled |
| ST-ENR-03 | Pending Payment | Payment failed | Payment Failed hoặc Not Enrolled theo mô hình |
| ST-ENR-04 | Enrolled | Cancel hợp lệ | Cancelled |
| ST-ENR-05 | Completed | Submit cancel | Bị từ chối |

Cần xác nhận tên và trạng thái trung gian theo mô hình thực tế. Bảng ví dụ không thay thế quyết định nghiệp vụ.

### 25.6. Ma trận liên kết item và test case

| Test case | EP | BVA | DT | ST |
|---|---|---|---|---|
| TC-ENR-01: học viên hợp lệ, khóa còn chỗ | EP-LEARNER-01, EP-COURSE-01, EP-ENROLL-01 | BVA-CAP-01 | DT-ENR-01 | ST-ENR-01 |
| TC-ENR-02: học viên suspended | EP-LEARNER-02 |  | DT-ENR-02 |  |
| TC-ENR-03: khóa đã đóng | EP-COURSE-02 |  | DT-ENR-03 |  |
| TC-ENR-04: đã đăng ký | EP-ENROLL-02 |  | DT-ENR-04 |  |
| TC-ENR-05: hết chỗ |  | BVA-CAP-04 | DT-ENR-05 |  |
| TC-ENR-06: thanh toán thành công | EP-PAY-01 |  |  | ST-ENR-02 |
| TC-ENR-07: thanh toán thất bại | EP-PAY-02 |  |  | ST-ENR-03 |
| TC-ENR-08: hủy sau đăng ký |  |  |  | ST-ENR-04 |

Một test case có thể bao phủ nhiều item. Khi test chạy, cần kiểm tra từng assertion và lưu bằng chứng tương ứng. Nếu TC-ENR-01 chỉ xác minh HTTP 201 mà không kiểm tra đăng ký được tạo đúng, không nên đánh dấu tất cả item liên quan đã được bao phủ.

### 25.7. Phát hiện khoảng trống

Sau khi lập ma trận, có thể nhận thấy:

- Chưa có test transition bị cấm từ Completed sang Cancelled.
- Chưa có test thanh toán timeout với trạng thái chưa xác định.
- Chưa có test hai request tranh chỗ cuối.
- Chưa kiểm tra duplicate request hoặc idempotency.
- Chưa có assertion xác minh không tạo đăng ký khi thanh toán thất bại.

Đây là các gap có thể ưu tiên theo rủi ro, thay vì chỉ bổ sung test để tăng số lượng.

## 26. Các sai sót thường gặp khi xác định coverage item

**Đếm test case thay cho item:** Số lượng test không cho biết quy tắc nào được bao phủ. Hãy lập item register và coverage matrix.

**Đặt item quá rộng:** Item như “đăng ký hoạt động” không thể đánh giá. Hãy tách điều kiện, kết quả và trạng thái.

**Tách item quá nhỏ:** Mỗi giá trị bình thường trở thành một item làm danh sách khó duy trì. Hãy dùng equivalence partition để gộp giá trị cùng hành vi.

**Chỉ dùng một kỹ thuật:** Một requirement có thể có miền dữ liệu, boundary, rule và state. Hãy kết hợp kỹ thuật phù hợp.

**Nhầm condition coverage với decision coverage:** Bao phủ true/false của quyết định chưa chắc kiểm tra từng điều kiện độc lập.

**Nhầm state coverage với transition coverage:** Ghé thăm mọi trạng thái không đảm bảo mọi chuyển đổi đã được kiểm tra.

**Dùng pairwise cho mọi tương tác:** Lỗi có thể chỉ xuất hiện ở tổ hợp ba hoặc nhiều yếu tố. Hãy bổ sung t-wise hoặc tổ hợp theo rủi ro.

**Không ghi tổ hợp impossible:** Item bị bỏ qua mà không có lý do làm báo cáo thiếu minh bạch. Hãy ghi constraint và căn cứ.

**Đánh dấu covered chỉ vì test tồn tại:** Test cần chạy và có assertion cùng bằng chứng phù hợp với tiêu chí.

**Loại item Blocked khỏi mẫu số:** Việc chưa có môi trường không làm item biến mất. Hãy giữ trạng thái Blocked.

**Đánh dấu N/A tùy tiện:** Chỉ loại item khi có căn cứ phạm vi hoặc ràng buộc được xác nhận.

**Dùng structural coverage thay cho requirement coverage:** Code được chạy không chứng minh quy tắc nghiệp vụ đúng.

**Không cập nhật sau thay đổi:** Requirement đổi nhưng item và test không đổi sẽ tạo coverage ảo. Hãy chạy impact analysis.

**Chỉ báo một tỷ lệ tổng:** Các loại coverage có mẫu số khác nhau. Hãy báo riêng theo tiêu chí.

**Tối ưu số test quá mức:** Một test khổng lồ có thể khó chẩn đoán và dễ Blocked toàn bộ. Cân bằng số lượng, khả năng bảo trì và giá trị bằng chứng.

## 27. Quy trình duy trì coverage item

Sau khi item được xác định, cần duy trì qua các vòng phát triển và release.

1. Quản lý item trong register hoặc công cụ test management.
2. Lưu requirement và model version.
3. Liên kết test case với item.
4. Ghi kết quả từng lần chạy.
5. Tự động cập nhật execution evidence khi công cụ hỗ trợ.
6. Rà soát item Fail và Blocked.
7. Phân tích gap theo rủi ro.
8. Đánh giá thay đổi requirement và code.
9. Retire item không còn áp dụng với lý do.
10. Lưu snapshot coverage theo release.

### 27.1. Ai chịu trách nhiệm?

Tùy tổ chức, trách nhiệm có thể chia:

- Business analyst hoặc product owner làm rõ requirement và rule.
- Test designer xác định item và kỹ thuật thiết kế.
- Developer hỗ trợ structural coverage và test ở cấp code.
- QA engineer tạo test case, thực thi và ghi evidence.
- Test lead quản lý phạm vi, mẫu số và gap.
- Risk owner hoặc người có thẩm quyền quyết định chấp nhận rủi ro còn lại.

Một item cần có owner hoặc nhóm chịu trách nhiệm để gap không bị bỏ quên.

### 27.2. Công cụ quản lý

Coverage item có thể quản lý bằng:

- Bảng tính có ID và liên kết.
- Test management system.
- Issue tracker.
- Requirement management tool.
- Coverage report từ CI.
- Repository chứa model và test metadata.

Công cụ không thay thế quy tắc định nghĩa item. Trước khi tự động hóa báo cáo, cần thống nhất ID, trạng thái, mẫu số và tiêu chí covered.

## 28. Checklist xác định coverage item

- Phạm vi coverage và phiên bản requirement đã rõ chưa?
- Nguồn tạo item đã được xác định chưa?
- Các test condition đã được tách theo khác biệt hành vi chưa?
- Mỗi input domain có lớp tương đương hợp lệ và không hợp lệ phù hợp chưa?
- Boundary có giá trị sát dưới, tại và sát trên khi cần chưa?
- Decision table có đủ rule và action quan trọng chưa?
- Tổ hợp không thể xảy ra có được ghi lý do không?
- State model có trạng thái, event, guard và transition chưa?
- Transition không hợp lệ có được xem xét theo rủi ro không?
- Pairwise hoặc t-wise có constraint rõ không?
- Điều kiện logic có được phân biệt condition, decision và MC/DC không?
- Luồng chính, thay thế và ngoại lệ đã được xác định chưa?
- Model-based item có truy vết về requirement không?
- Structural coverage có được báo riêng với requirement coverage không?
- Item có granularity vừa đủ và ID ổn định không?
- Mỗi item có expected behavior hoặc oracle không?
- Test case liên kết có tiền điều kiện và assertion phù hợp không?
- Có bằng chứng thực thi cho item được đánh dấu covered không?
- Mẫu số có loại N/A đúng căn cứ và giữ Blocked không?
- Các loại coverage có được báo riêng theo tiêu chí không?
- Gap được ưu tiên theo rủi ro và có owner không?
- Thay đổi requirement có impact analysis không?
- Coverage snapshot có gắn với release và version không?

## Kết luận

Xác định coverage item là bước chuyển các yêu cầu và quy tắc thành đơn vị kiểm tra có thể đếm, truy vết và đánh giá. Người thiết kế chọn kỹ thuật theo cấu trúc vấn đề: phân lớp cho miền dữ liệu, giá trị biên cho ngưỡng, bảng quyết định cho tổ hợp điều kiện, chuyển trạng thái cho workflow, combinatorial testing cho tham số và coverage logic hoặc cấu trúc cho các tiêu chí tương ứng. Mỗi item cần ID, nguồn, expected behavior, liên kết test case và bằng chứng. Khi mẫu số, trạng thái và quy tắc loại trừ được định nghĩa rõ, báo cáo coverage sẽ chỉ ra phần đã kiểm tra, phần còn thiếu và rủi ro cần xử lý thay vì chỉ đưa ra một tỷ lệ khó diễn giải.
