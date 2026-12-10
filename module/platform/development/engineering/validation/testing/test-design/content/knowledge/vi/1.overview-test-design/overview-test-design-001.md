# Thiết kế kiểm thử là gì và bài toán lựa chọn tình huống cần kiểm tra

Thiết kế kiểm thử (test design) là hoạt động chuyển yêu cầu, quy tắc nghiệp vụ và các ràng buộc của hệ thống thành những tình huống kiểm tra có thể thực hiện và đánh giá được. Mỗi tình huống cần làm rõ dữ liệu đầu vào, điều kiện ban đầu, thao tác cần thực hiện và kết quả mong đợi. Khi được liên kết với yêu cầu tương ứng, bộ kiểm thử còn cho biết vì sao một trường hợp được chọn và phần nào của sản phẩm đã được kiểm tra.

Trong công việc kiểm thử phần mềm, thiết kế kiểm thử giúp trả lời ba câu hỏi:

- **Cần kiểm tra điều gì?** Xác định điều kiện, quy tắc, luồng xử lý và rủi ro cần được kiểm chứng.
- **Kiểm tra bằng cách nào?** Chọn dữ liệu, trạng thái ban đầu, bước thực hiện và kết quả mong đợi.
- **Làm sao biết đã kiểm tra đủ những phần quan trọng?** Theo dõi độ bao phủ, mức ưu tiên và mối liên hệ giữa yêu cầu với test case.

Mục tiêu không phải là tạo ra số lượng test case lớn nhất. Mục tiêu là chọn được tập trường hợp đủ tốt để phát hiện lỗi có ý nghĩa trong giới hạn thời gian, dữ liệu và môi trường kiểm thử.

## 1. Thiết kế kiểm thử nằm ở đâu trong hoạt động kiểm thử?

Thiết kế kiểm thử là một phần của quy trình kiểm thử, thường được thực hiện sau khi nhóm đã hiểu mục tiêu và phân tích cơ sở kiểm thử.

| Hoạt động | Câu hỏi chính | Kết quả thường có |
|---|---|---|
| Phân tích kiểm thử | Phần nào cần được kiểm tra? | Điều kiện kiểm thử, quy tắc và rủi ro |
| Thiết kế kiểm thử | Cần kiểm tra bằng trường hợp nào? | Test case, dữ liệu và kết quả mong đợi |
| Chuẩn bị kiểm thử | Cần sắp xếp gì để thực hiện? | Bộ test, thủ tục, dữ liệu và môi trường |
| Thực thi kiểm thử | Hệ thống thực tế phản hồi ra sao? | Kết quả Pass/Fail, bằng chứng và lỗi |

Các hoạt động có thể lặp lại khi yêu cầu thay đổi hoặc khi một lần chạy kiểm thử phát hiện điểm chưa rõ. Dù vậy, cần phân biệt rõ điều kiện kiểm thử với test case:

- **Điều kiện kiểm thử (test condition)** mô tả một khía cạnh cần xác minh, ví dụ: hệ thống chỉ chấp nhận mã giảm giá khi đơn hàng đạt giá trị tối thiểu.
- **Kịch bản kiểm thử (test scenario)** mô tả một luồng hoặc tình huống ở mức tổng quát, ví dụ: khách hàng áp dụng mã giảm giá hợp lệ khi thanh toán.
- **Test case** cụ thể hóa tình huống bằng tiền điều kiện, dữ liệu, bước thực hiện và kết quả mong đợi.

Một test case tốt đủ rõ để một thành viên khác có thể thực hiện và hiểu kết quả mà không phải tự đoán quy tắc nghiệp vụ.

## 2. Cơ sở để thiết kế kiểm thử

Test case cần bắt nguồn từ cơ sở kiểm thử (test basis), chẳng hạn:

- Yêu cầu chức năng và phi chức năng.
- User story, tiêu chí chấp nhận và quy tắc nghiệp vụ.
- Đặc tả API, hợp đồng dữ liệu và mô hình dữ liệu.
- Luồng giao diện, sơ đồ quy trình và sơ đồ chuyển trạng thái.
- Lỗi đã từng xảy ra, phản hồi người dùng và các ràng buộc vận hành.

Trước khi viết test case, hãy đọc kỹ điều kiện, đối tượng áp dụng, ngoại lệ và cách hệ thống phản hồi. Một yêu cầu như “đơn hàng đủ điều kiện được dùng mã giảm giá” chưa đủ để thiết kế chính xác nếu chưa biết “đủ điều kiện” nghĩa là gì, giá trị đơn hàng được tính trước hay sau phí vận chuyển, mã hết hạn vào thời điểm nào, và người dùng có được dùng lại mã hay không.

Khi thông tin chưa rõ, hãy ghi nhận câu hỏi hoặc giả định và xác nhận với người có thẩm quyền về nghiệp vụ. Không tự biến một cách hiểu chưa được xác nhận thành kết quả mong đợi. Các giả định đã được chấp thuận nên được lưu cùng test case hoặc tài liệu liên quan để người thực hiện và người rà soát dùng chung một cách hiểu.

### Ví dụ xuyên suốt: áp dụng mã giảm giá

Giả sử yêu cầu của một cửa hàng trực tuyến quy định:

1. Tài khoản khách hàng phải đang hoạt động.
2. Giá trị hàng hóa trong giỏ phải từ 500.000 VND trở lên.
3. Mã giảm giá phải đang hoạt động và còn trong thời hạn sử dụng.
4. Mỗi khách hàng chỉ được sử dụng mã một lần.
5. Mã hợp lệ giảm 10% giá trị hàng hóa; phí vận chuyển không thuộc cơ sở tính giảm giá.

Đây là bộ quy tắc giả định để minh họa cách thiết kế. Trong dự án thực tế, nhóm cần xác nhận cách tính giá trị giỏ hàng, thời điểm kết thúc hiệu lực và cách xử lý khi nhiều điều kiện cùng không đạt.

Từ yêu cầu trên, có thể xác định các điều kiện kiểm thử như trạng thái tài khoản, giá trị giỏ hàng, trạng thái mã, thời hạn mã và lịch sử sử dụng mã. Mỗi điều kiện có thể cần nhiều test case để kiểm tra cả trường hợp hợp lệ, không hợp lệ và các điểm dễ phát sinh lỗi.

## 3. Vì sao phải lựa chọn tình huống kiểm tra?

Một chức năng thường có nhiều đầu vào và trạng thái. Nếu thử mọi tổ hợp, số trường hợp có thể tăng rất nhanh. Ví dụ, chỉ cần năm điều kiện, mỗi điều kiện có hai trạng thái, đã có thể tạo ra 32 tổ hợp. Khi số điều kiện tăng, việc kiểm tra toàn bộ tổ hợp thường không khả thi trong thời gian dự án.

Vì vậy, thiết kế kiểm thử cần chọn trường hợp đại diện dựa trên:

- **Mức độ quan trọng của yêu cầu:** chức năng cốt lõi, quy tắc tính tiền, quyền truy cập hoặc dữ liệu quan trọng thường cần được ưu tiên.
- **Khả năng xảy ra lỗi:** logic mới, xử lý phức tạp, tích hợp nhiều thành phần hoặc khu vực thường xuyên thay đổi có thể có rủi ro cao.
- **Mức độ ảnh hưởng:** lỗi có thể gây mất tiền, lộ dữ liệu, sai lệch dữ liệu hoặc làm gián đoạn hoạt động cần được xem xét sớm.
- **Độ đa dạng của đầu vào và trạng thái:** những miền giá trị, điểm biên, nhánh quyết định và chuyển trạng thái khác nhau cần có đại diện phù hợp.
- **Chi phí kiểm tra:** dữ liệu, môi trường, thao tác thủ công và thời gian chạy đều ảnh hưởng đến số lượng trường hợp có thể thực hiện.

Lựa chọn có chủ đích giúp tránh hai vấn đề. Thứ nhất là bỏ sót trường hợp quan trọng vì chỉ kiểm tra luồng thành công. Thứ hai là tạo nhiều test case gần như trùng nhau trong khi các rủi ro chính vẫn chưa được kiểm tra.

## 4. Những kỹ thuật thường dùng để chọn test case

Không có một kỹ thuật duy nhất phù hợp cho mọi yêu cầu. Hãy chọn kỹ thuật theo cấu trúc của quy tắc và loại lỗi cần phát hiện.

### 4.1. Phân lớp tương đương

Phân lớp tương đương (equivalence partitioning) chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý theo cùng một quy tắc. Thay vì thử mọi giá trị, người kiểm thử chọn một hoặc một số giá trị đại diện từ mỗi lớp.

Với điều kiện giá trị giỏ hàng tối thiểu là 500.000 VND, có thể xác định:

| Lớp đầu vào | Ví dụ đại diện | Kết quả mong đợi |
|---|---:|---|
| Nhỏ hơn 500.000 | 300.000 | Không áp dụng mã |
| Từ 500.000 trở lên | 700.000 | Đạt điều kiện giá trị giỏ |

Các điều kiện khác cũng có thể được chia lớp. Ví dụ, trạng thái tài khoản gồm lớp đang hoạt động và lớp bị khóa; trạng thái mã gồm lớp đang hoạt động và lớp không hoạt động. Khi phân lớp, cần bảo đảm các lớp bao phủ miền đầu vào liên quan và mỗi lớp có cách xử lý được xác định rõ. Nếu một lớp chứa các giá trị có hành vi khác nhau, cần tách lớp.

### 4.2. Phân tích giá trị biên

Lỗi thường xuất hiện tại ranh giới giữa hai lớp, chẳng hạn dùng nhầm toán tử lớn hơn thay cho lớn hơn hoặc bằng. Phân tích giá trị biên (boundary value analysis) tập trung vào các giá trị ở ngay dưới, đúng tại và ngay trên ranh giới.

Với ngưỡng 500.000 VND, ba giá trị cần kiểm tra là:

| Giá trị | Mục đích | Kết quả mong đợi |
|---:|---|---|
| 499.999 | Ngay dưới ngưỡng | Không áp dụng mã |
| 500.000 | Đúng ngưỡng | Được áp dụng mã |
| 500.001 | Ngay trên ngưỡng | Được áp dụng mã |

Nếu miền dữ liệu có giá trị tối thiểu hoặc tối đa, hãy xem xét cả biên ngoài của miền hợp lệ. Với thời hạn mã, cần xác định rõ thời điểm bắt đầu và kết thúc có được tính là hợp lệ hay không, sau đó kiểm tra ngay trước, đúng tại và ngay sau từng mốc. Độ chính xác của dữ liệu thời gian (giây, mili giây hoặc ngày) cũng phải phù hợp với đặc tả.

### 4.3. Bảng quyết định

Bảng quyết định (decision table) phù hợp khi kết quả phụ thuộc vào nhiều điều kiện kết hợp. Mỗi cột biểu diễn một quy tắc hoặc một tổ hợp điều kiện; các hàng ghi điều kiện và hành động tương ứng.

Với ví dụ mã giảm giá, bảng rút gọn sau minh họa các trường hợp đạt toàn bộ điều kiện và từng trường hợp không đạt một điều kiện:

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---|---|---|---|---|---|
| Tài khoản đang hoạt động? | Có | Không | Có | Có | Có | Có |
| Giỏ hàng đạt ngưỡng? | Có | Có | Không | Có | Có | Có |
| Mã đang hoạt động? | Có | Có | Có | Không | Có | Có |
| Mã còn hiệu lực? | Có | Có | Có | Có | Không | Có |
| Mã chưa được sử dụng? | Có | Có | Có | Có | Có | Không |
| Áp dụng giảm giá? | Có | Không | Không | Không | Không | Không |

Bảng này tạo ra các test case cho luồng thành công và từng lý do từ chối. Nó chưa đại diện cho mọi tổ hợp có nhiều điều kiện cùng sai. Nếu nghiệp vụ quy định thứ tự ưu tiên thông báo lỗi, hoặc hệ thống cần xử lý riêng các tổ hợp đó, hãy bổ sung cột và test case tương ứng. Không nên tự giả định hệ thống phải hiển thị một lý do cụ thể khi yêu cầu chưa định nghĩa.

### 4.4. Kiểm thử chuyển trạng thái

Kiểm thử chuyển trạng thái (state transition testing) phù hợp với chức năng có trạng thái và quy tắc chuyển trạng thái, ví dụ đơn hàng, tài khoản, phiếu hỗ trợ hoặc quy trình phê duyệt.

Một đơn hàng có thể đi qua luồng:

~~~text
Chờ thanh toán -> Đã thanh toán -> Đang xử lý -> Đã giao -> Hoàn tất
       |
       +-> Đã hủy
~~~

Từ mô hình trạng thái, hãy thiết kế kiểm tra cho:

- Mỗi trạng thái có thể được tạo ra đúng điều kiện hay không.
- Mỗi chuyển trạng thái hợp lệ có được chấp nhận hay không.
- Chuyển trạng thái không hợp lệ có bị từ chối hay không.
- Sự kiện lặp lại có gây cập nhật hoặc tính phí hai lần hay không.
- Dữ liệu và tác động phụ (thông báo, thanh toán, tồn kho) có nhất quán sau chuyển trạng thái hay không.

Ví dụ, khi đơn hàng đã hoàn tất, một yêu cầu chuyển ngược về “Đang xử lý” cần bị từ chối nếu mô hình nghiệp vụ không cho phép. Test case nên kiểm tra cả trạng thái cuối cùng và các tác động liên quan, thay vì chỉ kiểm tra thông báo trên giao diện.

### 4.5. Thiết kế theo rủi ro

Kiểm thử theo rủi ro (risk-based testing) dùng mức độ rủi ro để quyết định trường hợp nào cần được thiết kế và thực hiện trước. Có thể đánh giá rủi ro bằng hai yếu tố cơ bản:

- **Khả năng xảy ra:** lỗi có dễ phát sinh trong chức năng hoặc thay đổi này không?
- **Mức độ ảnh hưởng:** nếu lỗi xảy ra, hậu quả đối với người dùng, dữ liệu, tài chính hoặc hoạt động là gì?

Một cách làm đơn giản là xếp từng rủi ro vào mức cao, trung bình hoặc thấp dựa trên hai yếu tố trên, đồng thời ghi rõ lý do. Ví dụ:

| Rủi ro | Khả năng / ảnh hưởng | Ưu tiên kiểm thử |
|---|---|---|
| Mã giảm giá bị áp dụng cho tài khoản không hợp lệ | Trung bình / Cao | Cao |
| Mã bị sử dụng hai lần và trừ tiền sai | Trung bình / Cao | Cao |
| Sai điều kiện tại ngưỡng giá trị giỏ | Cao / Cao | Cao |
| Nội dung mô tả mã chưa căn đều | Thấp / Thấp | Thấp |

Đánh giá rủi ro giúp phân bổ thời gian hợp lý, nhưng cần được cập nhật khi có thay đổi về phạm vi, dữ liệu, kiến trúc hoặc lịch sử lỗi. Mức ưu tiên thấp không đồng nghĩa với việc trường hợp đó không cần kiểm tra; quyết định loại bỏ hoặc hoãn phải có lý do và được thống nhất.

## 5. Viết một test case có thể thực hiện và đánh giá

Một test case nên có đủ thông tin để người khác thực hiện lại và so sánh kết quả. Tùy quy trình của nhóm, các trường phổ biến gồm:

| Thành phần | Nội dung cần ghi |
|---|---|
| ID và tên | Mã duy nhất và mô tả ngắn gọn tình huống |
| Liên kết yêu cầu | ID yêu cầu, tiêu chí chấp nhận hoặc quy tắc liên quan |
| Mục tiêu / mức ưu tiên | Điều cần xác minh và mức độ quan trọng |
| Tiền điều kiện | Trạng thái tài khoản, dữ liệu có sẵn, cấu hình và quyền cần thiết |
| Dữ liệu kiểm thử | Giá trị đầu vào cụ thể, kể cả dữ liệu biên |
| Các bước thực hiện | Thao tác theo thứ tự để tái hiện tình huống |
| Kết quả mong đợi | Trạng thái, dữ liệu, thông báo và tác động cần quan sát |
| Kết quả thực tế | Ghi sau khi thực thi, kèm bằng chứng nếu cần |

Ví dụ dưới đây minh họa cách viết test case cho ngưỡng giảm giá:

**TC-VCH-01 — Áp dụng mã tại đúng ngưỡng tối thiểu**

- **Yêu cầu liên quan:** Mã chỉ áp dụng khi giá trị hàng hóa trong giỏ từ 500.000 VND trở lên.
- **Tiền điều kiện:** Tài khoản đang hoạt động; mã đang hoạt động, còn hiệu lực và chưa được sử dụng; giỏ hàng có thể thanh toán.
- **Dữ liệu:** Giá trị hàng hóa là 500.000 VND; mã giảm 10%; phí vận chuyển được tính riêng.
- **Bước thực hiện:** Đăng nhập, thêm hàng hóa có tổng giá trị 500.000 VND, nhập mã và xem phần tổng kết thanh toán.
- **Kết quả mong đợi:** Mã được chấp nhận; tiền giảm là 50.000 VND; số tiền hàng hóa sau giảm là 450.000 VND; phí vận chuyển không bị giảm; mã được ghi nhận đã sử dụng theo đúng quy tắc.

Một test case khác có thể dùng giá trị 499.999 VND và kỳ vọng mã bị từ chối, tổng tiền không bị giảm. Khi kiểm tra, hãy quan sát dữ liệu lưu trữ hoặc phản hồi API nếu đó là nguồn xác nhận đáng tin cậy; chỉ nhìn thông báo trên giao diện có thể chưa đủ để phát hiện lỗi tính tiền hoặc cập nhật dữ liệu.

### Kết quả mong đợi phải đo được

Cụm từ như “hệ thống hoạt động đúng”, “hiển thị hợp lý” hoặc “xử lý thành công” thường quá chung chung. Hãy mô tả điều có thể quan sát hoặc xác minh:

- Trạng thái nào được trả về hoặc lưu lại?
- Giá trị nào phải bằng bao nhiêu?
- Bản ghi nào được tạo, cập nhật hoặc giữ nguyên?
- Thông báo nào xuất hiện và trong điều kiện nào?
- Có tác động phụ nào không được phép xảy ra, chẳng hạn trừ tiền hai lần?

Kết quả mong đợi cần xuất phát từ yêu cầu đã thống nhất. Nếu chưa có tiêu chí xác định Pass/Fail, test case chưa sẵn sàng để thực thi đáng tin cậy.

## 6. Truy vết để biết phần nào đã được kiểm tra

Truy vết kiểm thử (test traceability) liên kết yêu cầu với điều kiện kiểm thử, test case và kết quả thực thi. Mối liên kết này giúp nhóm xác định yêu cầu nào chưa có kiểm tra, test case nào cần cập nhật khi yêu cầu đổi, và lỗi được phát hiện ảnh hưởng đến phần nào.

Ví dụ ma trận truy vết rút gọn:

| Yêu cầu | Điều kiện kiểm thử | Test case minh họa |
|---|---|---|
| REQ-01: Tài khoản phải hoạt động | Tài khoản hợp lệ và không hợp lệ | TC-VCH-02, TC-VCH-03 |
| REQ-02: Giỏ hàng từ 500.000 VND | Dưới ngưỡng, tại ngưỡng, trên ngưỡng | TC-VCH-04, TC-VCH-01, TC-VCH-05 |
| REQ-03: Mã còn hiệu lực | Trước, trong và sau thời hạn | TC-VCH-06, TC-VCH-07 |
| REQ-04: Mỗi khách hàng dùng một lần | Chưa dùng và đã dùng | TC-VCH-08, TC-VCH-09 |

ID trong bảng chỉ là ví dụ minh họa. Trong dự án, hãy dùng ID thật từ hệ thống quản lý yêu cầu và test case. Một yêu cầu có thể liên kết với nhiều test case; một test case cũng có thể kiểm tra nhiều yêu cầu nếu mối liên hệ đó rõ ràng và không làm test case quá khó hiểu.

Ma trận truy vết có ích theo cả hai chiều:

- **Từ yêu cầu đến test case:** xác định yêu cầu nào chưa có trường hợp kiểm tra.
- **Từ test case về yêu cầu:** giải thích lý do tồn tại của một trường hợp và đánh giá tác động khi yêu cầu thay đổi.

Khi yêu cầu thay đổi, cần xem lại các test case liên quan, dữ liệu, kết quả mong đợi và mức ưu tiên. Khi test case bị bỏ hoặc hoãn, ghi lại lý do để người rà soát hiểu phần độ bao phủ bị ảnh hưởng.

## 7. Đánh giá độ bao phủ và chất lượng thiết kế

Độ bao phủ (coverage) cho biết những phần nào của cơ sở kiểm thử đã được đại diện trong bộ test. Tùy loại hệ thống, nhóm có thể theo dõi:

- **Độ bao phủ yêu cầu:** tỷ lệ yêu cầu có ít nhất một test case liên kết.
- **Độ bao phủ điều kiện và quyết định:** các điều kiện hoặc nhánh kết quả quan trọng đã được kiểm tra.
- **Độ bao phủ giá trị biên:** các ranh giới cần thiết đã có dữ liệu kiểm tra.
- **Độ bao phủ trạng thái và chuyển trạng thái:** các trạng thái, chuyển đổi hợp lệ và chuyển đổi cần từ chối đã được xem xét.
- **Độ bao phủ rủi ro:** các rủi ro quan trọng đã có biện pháp kiểm tra tương ứng.

Cần xác định rõ mẫu số và phạm vi trước khi báo cáo một tỷ lệ. Ví dụ, “100% yêu cầu được bao phủ” chỉ có ý nghĩa khi danh sách yêu cầu trong phạm vi đã được chốt và mỗi liên kết có test case phù hợp. Tỷ lệ cao không tự chứng minh bộ test có chất lượng: một yêu cầu có thể được liên kết với test case quá chung, kết quả mong đợi không rõ hoặc dữ liệu không chạm đến trường hợp dễ lỗi.

Chất lượng thiết kế còn phụ thuộc vào tính đúng đắn của test oracle (cơ sở xác định kết quả đúng), khả năng tái hiện, tính độc lập của dữ liệu, mức độ rõ ràng và khả năng phát hiện lỗi. Hãy rà soát xem test case có kiểm tra đúng quy tắc, có thể thực hiện lặp lại, có kết quả đo được và có giá trị riêng so với các trường hợp khác hay không.

## 8. Quy trình thực hành thiết kế kiểm thử

Có thể áp dụng quy trình sau cho một yêu cầu hoặc một chức năng:

1. **Thu thập cơ sở kiểm thử:** đọc yêu cầu, tiêu chí chấp nhận, quy tắc, luồng và các lỗi đã biết.
2. **Làm rõ phạm vi:** xác định đối tượng, dữ liệu, điều kiện trước, ngoại lệ và các điểm chưa được đặc tả.
3. **Tách điều kiện kiểm thử:** chuyển yêu cầu thành các điều kiện có thể quan sát và xác minh.
4. **Đánh giá rủi ro:** xem xét khả năng xảy ra và mức độ ảnh hưởng để xác định thứ tự ưu tiên.
5. **Chọn kỹ thuật:** dùng phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái hoặc kết hợp nhiều kỹ thuật.
6. **Viết test case:** ghi tiền điều kiện, dữ liệu, bước thực hiện và kết quả mong đợi cụ thể.
7. **Thiết lập truy vết:** liên kết test case với yêu cầu và điều kiện kiểm thử tương ứng.
8. **Rà soát và cập nhật:** tìm trường hợp thiếu, trùng lặp, giả định chưa xác nhận và dữ liệu không phù hợp; cập nhật khi yêu cầu thay đổi.

Trước khi bàn giao bộ test, hãy tự kiểm tra:

- Mỗi yêu cầu trong phạm vi có điều kiện kiểm thử và liên kết phù hợp chưa?
- Đã có luồng thành công, luồng thất bại và trường hợp ngoại lệ quan trọng chưa?
- Các ngưỡng, tổ hợp điều kiện và chuyển trạng thái có rủi ro đã được xem xét chưa?
- Dữ liệu và tiền điều kiện có đủ để tái hiện tình huống không?
- Kết quả mong đợi có cụ thể, đo được và thống nhất với quy tắc nghiệp vụ không?
- Mức ưu tiên và lý do chọn trường hợp có rõ ràng không?

## 9. Những sai sót thường gặp

**Chỉ kiểm tra luồng thành công:** Bộ test có thể bỏ qua đầu vào không hợp lệ, quyền không phù hợp, dữ liệu thiếu và trạng thái bất thường. Hãy chủ động thiết kế các trường hợp từ chối và ngoại lệ có liên quan.

**Chọn dữ liệu tùy ý:** Một vài giá trị thông thường không đủ để kiểm tra quy tắc có ngưỡng hoặc nhiều lớp đầu vào. Hãy xác định lớp tương đương và điểm biên trước khi chọn dữ liệu.

**Viết kết quả mong đợi mơ hồ:** Người thực hiện có thể đánh giá cùng một kết quả theo nhiều cách. Hãy mô tả trạng thái, giá trị và tác động cần xác minh.

**Bỏ qua truy vết:** Khi yêu cầu thay đổi, nhóm khó biết test case nào bị ảnh hưởng và phần nào chưa được kiểm tra. Hãy duy trì liên kết hai chiều giữa yêu cầu và test case.

**Đồng nhất số lượng test case với độ bao phủ:** Nhiều trường hợp lặp lại có thể tạo cảm giác đầy đủ nhưng vẫn bỏ sót quy tắc quan trọng. Hãy đánh giá theo điều kiện, ranh giới, quyết định, trạng thái và rủi ro thực tế.

**Không cập nhật sau thay đổi:** Test case cũ có thể không còn phản ánh hành vi mong muốn. Mỗi thay đổi yêu cầu cần kéo theo việc rà soát các liên kết, dữ liệu và kết quả mong đợi liên quan.

## Kết luận

Thiết kế kiểm thử biến yêu cầu và quy tắc nghiệp vụ thành những trường hợp có thể thực hiện, đánh giá và truy vết. Người kiểm thử cần hiểu cơ sở kiểm thử, xác định điều kiện, lựa chọn kỹ thuật phù hợp, viết kết quả mong đợi đo được và ưu tiên theo rủi ro. Một bộ test có giá trị là bộ test bao phủ có chủ đích những hành vi quan trọng, giúp nhóm nhận biết rõ điều đã kiểm tra và phần còn cần xác minh.
