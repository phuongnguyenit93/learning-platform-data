# Đặt mục tiêu và tên test thể hiện hành vi cần bảo vệ

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case cần cho người đọc biết rõ hành vi nào đang được kiểm tra, vì sao hành vi đó quan trọng và kết quả nào chứng minh hệ thống đáp ứng yêu cầu. Mục tiêu và tên test là hai phần đầu tiên truyền đạt thông tin này. Nếu mục tiêu mơ hồ hoặc tên chỉ ghi “kiểm tra chức năng”, nhóm khó đánh giá phạm vi bao phủ, khó tìm test liên quan khi có lỗi và dễ bỏ sót hành vi quan trọng.

Tên test tốt mô tả hành vi cần bảo vệ trong một điều kiện có ý nghĩa. Mục tiêu test giải thích lý do kiểm tra và phạm vi cần xác minh. Hai phần phải nhất quán với yêu cầu, quy tắc nghiệp vụ, rủi ro và expected result. Chúng là nền tảng để xây dựng test case có đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng.

Sau bài học, người học có thể:

- Viết mục tiêu test cụ thể, có thể liên kết với yêu cầu hoặc rủi ro.
- Đặt tên test phản ánh đối tượng, điều kiện và hành vi mong đợi.
- Phân biệt tên test, mục tiêu, bước thực hiện và expected result.
- Chọn mức độ chi tiết phù hợp để mỗi test case có một mục tiêu rõ ràng.
- Áp dụng quy ước đặt tên nhất quán cho kiểm thử thủ công và tự động.
- Nhận diện và cải thiện tên test chung chung, trùng lặp hoặc gắn chặt với chi tiết triển khai.

## 1. Mục tiêu test case dùng để làm gì?

Mục tiêu test case (test objective) là phát biểu ngắn gọn về hành vi, quy tắc hoặc rủi ro mà test case cần xác minh. Nó trả lời câu hỏi: **Test này tồn tại để bảo vệ điều gì?**

Ví dụ:

- Xác minh khách hàng Gold được giảm đúng 10% giá trị hàng hóa, không tính phí vận chuyển và không vượt mức trần.
- Xác minh đơn hàng không được xác nhận khi nhà cung cấp thanh toán trả kết quả từ chối.
- Xác minh thông báo thanh toán gửi lặp không tạo thêm giao dịch thành công.
- Xác minh người không có quyền không thể phê duyệt yêu cầu hoàn tiền.

Các mục tiêu này nói rõ hành vi cần bảo vệ. Chúng giúp người đọc hiểu lý do test tồn tại ngay cả khi chưa xem dữ liệu và các bước thực hiện.

### Mục tiêu test khác với các phần còn lại

| Thành phần | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Tên test | Test kiểm tra hành vi nào trong điều kiện nào? | Thanh toán - Không ghi nhận trùng khi nhận lại thông báo thành công |
| Mục tiêu | Vì sao cần kiểm tra hành vi này? | Bảo đảm xử lý thông báo lặp không tạo khoản thu hoặc giao dịch trùng. |
| Tiền điều kiện | Điều gì phải đúng trước khi chạy? | Đơn đã xác nhận và giao dịch GD-100 đã được ghi nhận. |
| Dữ liệu đầu vào | Dùng dữ liệu cụ thể nào? | Mã đơn DH-100, mã giao dịch GD-100. |
| Bước thực hiện | Người kiểm thử hoặc hệ thống làm gì? | Gửi lại thông báo thành công với cùng mã giao dịch. |
| Expected result | Điều gì phải đúng sau khi thực hiện? | Chỉ có một bản ghi thành công và đơn vẫn ở trạng thái Đã xác nhận. |

Tên test và mục tiêu không thay thế các phần khác. Một tên rõ không có nghĩa test case đã đủ dữ liệu hoặc expected result. Ngược lại, các bước chi tiết cũng không thể bù cho một mục tiêu không xác định được hành vi cần bảo vệ.

## 2. Cấu trúc của một mục tiêu test tốt

Một mục tiêu hữu ích thường thể hiện ba yếu tố:

1. **Đối tượng hoặc quy tắc:** chức năng, dữ liệu, trạng thái, vai trò hoặc quy trình cần kiểm tra.
2. **Điều kiện hoặc tình huống:** bối cảnh khiến hành vi được kích hoạt.
3. **Hành vi cần bảo vệ:** kết quả hoặc giới hạn mà hệ thống phải tuân thủ.

Có thể dùng mẫu câu:

**Xác minh [đối tượng/quy tắc] [hành vi mong đợi] khi [điều kiện].**

Ví dụ:

“Xác minh đơn hàng vẫn ở trạng thái Chờ thanh toán khi nhà cung cấp từ chối giao dịch.”

Hoặc:

“Xác minh hệ thống chỉ ghi nhận một giao dịch khi nhận lại thông báo thành công có cùng mã định danh.”

Không phải mục tiêu nào cũng cần đủ ba yếu tố trong một câu. Tuy nhiên, người đọc phải xác định được phạm vi và hành vi chính mà test hướng tới.

### Mục tiêu phải có thể kiểm chứng

Tránh những từ chung chung nếu không có tiêu chí cụ thể:

- “Kiểm tra chức năng hoạt động tốt.”
- “Đảm bảo hệ thống ổn định.”
- “Kiểm tra luồng đặt hàng.”
- “Xác minh dữ liệu chính xác.”

Thay bằng phát biểu có đối tượng và điều kiện:

- “Xác minh tổng tiền đơn hàng bằng giá trị hàng hóa cộng phí vận chuyển trừ mức giảm hợp lệ.”
- “Xác minh hệ thống từ chối mã ưu đãi đã hết hạn và giữ nguyên tổng tiền.”
- “Xác minh hai yêu cầu giữ đồng thời một đơn vị hàng không thể cùng xác nhận vượt tồn kho.”

Một mục tiêu không nhất thiết phải chứa con số expected. Nhưng nó cần đủ cụ thể để nhóm xác định được dữ liệu, bước thực hiện và kết quả cần kiểm tra.

### Mục tiêu gắn với yêu cầu hoặc rủi ro

Mục tiêu nên liên kết tới ít nhất một nguồn có thẩm quyền:

- Mã yêu cầu hoặc tiêu chí chấp nhận.
- Quy tắc nghiệp vụ đã được xác nhận.
- Quy tắc trạng thái hoặc hợp đồng tích hợp.
- Risk ID và biện pháp kiểm soát.
- Lỗi đã phát hiện cần có kiểm thử hồi quy.

Ví dụ:

| Nguồn | Mục tiêu test |
|---|---|
| REQ-ORDER-04 | Xác minh đơn chỉ được xác nhận khi thanh toán thành công. |
| BR-DISCOUNT-02 | Xác minh phí vận chuyển không tham gia cơ sở tính giảm giá thành viên. |
| R-PAY-07 | Xác minh timeout sau khi nhà cung cấp ghi nhận giao dịch không tạo khoản thu trùng. |
| BUG-218 | Xác minh sửa lỗi tính tổng không làm thay đổi kết quả của đơn không có mã ưu đãi. |

Khi nguồn thay đổi, nhóm có thể tìm các test case chịu ảnh hưởng thông qua liên kết này.

## 3. Đặt tên test thể hiện hành vi cần bảo vệ

Tên test là nhãn ngắn để nhận diện một trường hợp trong danh sách, báo cáo, bộ kiểm thử hoặc lịch sử tự động hóa. Tên tốt giúp người đọc phân biệt test này với test khác mà không cần mở toàn bộ nội dung.

Một cấu trúc dễ áp dụng:

**[Đối tượng hoặc quy trình] - [Hành vi mong đợi] khi [điều kiện quan trọng]**

Ví dụ:

- Đăng nhập - Từ chối mật khẩu sai khi tài khoản đang hoạt động.
- Đơn hàng - Không xác nhận đơn khi thanh toán bị từ chối.
- Ưu đãi - Giữ nguyên mức giảm khi chỉ thay đổi phí vận chuyển.
- Hoàn tiền - Từ chối yêu cầu khi nhân viên không có quyền.
- Tồn kho - Chỉ xác nhận một yêu cầu khi hai khách cùng mua đơn vị hàng cuối.

Tên có thể được rút gọn khi đối tượng đã rõ trong nhóm hoặc Feature. Tuy nhiên, không rút gọn tới mức mất điều kiện phân biệt hoặc hành vi cần bảo vệ.

### Những yếu tố nên xuất hiện trong tên

Tùy tình huống, tên test có thể chứa:

- **Đối tượng:** đơn hàng, giao dịch, mã ưu đãi, tài khoản, tồn kho.
- **Hành vi:** chấp nhận, từ chối, tính, giữ nguyên, cập nhật, không tạo, chỉ phát một lần.
- **Điều kiện phân biệt:** khi mã hết hạn, khi vai trò không đủ quyền, khi nhận thông báo lặp.
- **Kết quả quan trọng:** trạng thái giữ nguyên, không phát sinh giao dịch mới, tổng tiền đạt mức trần.

Không cần đưa mọi dữ liệu cụ thể vào tên. Mã đơn, số tiền, email, ngày chạy và dữ liệu biến đổi thường thuộc phần dữ liệu test. Tên nên mô tả loại hành vi, còn dữ liệu cụ thể nằm trong test case hoặc Examples.

### Tên test nên đọc được trong báo cáo

Tên nên:

- Ngắn đủ để quét nhanh trong danh sách.
- Dùng từ ngữ nghiệp vụ quen thuộc trong nhóm.
- Có cách diễn đạt nhất quán giữa các test cùng loại.
- Không phụ thuộc tên nút, vị trí màn hình hoặc tên hàm nội bộ nếu đó không phải mục tiêu kiểm tra.
- Không chứa thông tin nhạy cảm hoặc dữ liệu cá nhân thật.
- Không dùng trạng thái môi trường như “test trên máy A hôm nay” làm phần tên cố định.

## 4. Phân biệt tên test với tên chức năng

Tên chức năng cho biết khu vực sản phẩm, chẳng hạn “Thanh toán” hoặc “Quản lý đơn hàng”. Tên test phải cho biết hành vi cụ thể trong khu vực đó.

| Tên chung chung | Tên thể hiện hành vi |
|---|---|
| Kiểm tra đăng nhập | Đăng nhập - Từ chối mật khẩu sai và giữ nguyên phiên chưa xác thực |
| Test thanh toán | Thanh toán - Không tạo khoản thu thứ hai khi nhận lại yêu cầu cùng mã giao dịch |
| Kiểm tra giảm giá | Ưu đãi - Áp dụng mức giảm tối đa khi 10% giá trị hàng hóa vượt giới hạn |
| Test hoàn tiền | Hoàn tiền - Từ chối yêu cầu khi giao dịch chưa được thanh toán |
| Test tồn kho | Tồn kho - Không xác nhận vượt số lượng khả dụng khi có yêu cầu đồng thời |
| Kiểm tra API | API đơn hàng - Trả lỗi xác thực khi thiếu token hợp lệ |

Tên “Kiểm tra thanh toán” có thể phù hợp với tên một nhóm hoặc Feature, nhưng không đủ để nhận diện từng test case. Trong một nhóm có thể có kiểm thử thành công, bị từ chối, timeout, gửi lặp, sai số tiền và hoàn tiền.

## 5. Chọn độ chi tiết phù hợp cho một test case

Một test case nên có một mục tiêu chính. Điều này giúp xác định nguyên nhân khi test thất bại và biết chính xác yêu cầu nào bị ảnh hưởng.

Tuy nhiên, một mục tiêu có thể cần nhiều phép kiểm tra liên quan. Ví dụ, mục tiêu “Không ghi nhận trùng khi nhận lại thông báo thanh toán” có thể xác minh đồng thời trạng thái đơn, số bản ghi giao dịch và số lần phát sự kiện. Đây là nhiều assertion nhưng cùng bảo vệ một hành vi nghiệp vụ.

### Khi nên tách test case

- Các trường hợp có mục tiêu hoặc quy tắc khác nhau.
- Các điều kiện dẫn tới những nhánh xử lý độc lập.
- Mỗi trường hợp có expected result khác nhau đáng kể.
- Một lỗi ở bước này làm các bước sau không thể cung cấp kết luận rõ ràng.
- Cần ưu tiên, chạy lại hoặc báo cáo từng rủi ro riêng.

Ví dụ, “Thanh toán thành công”, “Thanh toán bị từ chối” và “Timeout sau khi đã ghi nhận giao dịch” nên là các test case riêng vì chúng kiểm tra những kết quả khác nhau.

### Khi có thể giữ cùng một test case

- Nhiều assertion cùng xác minh một kết quả nghiệp vụ.
- Các bước tạo ra một hành vi xuyên suốt, không có mục tiêu độc lập khác.
- Một Scenario Outline có cùng cấu trúc hành vi và chỉ thay dữ liệu.

Ví dụ, sau khi thanh toán thành công, kiểm tra đơn chuyển sang Đã xác nhận và chỉ có một bản ghi thanh toán là hai xác minh bổ sung của cùng hành vi xác nhận đơn.

### Tránh test case quá lớn

Một test case gồm đăng nhập, tạo khách hàng, tạo sản phẩm, cập nhật kho, đặt hàng, thanh toán, hoàn tiền và hủy tài khoản có thể thất bại ở nhiều điểm. Khi lỗi xảy ra, khó biết hành vi nào cần điều tra. Hãy chia theo mục tiêu và dùng dữ liệu chuẩn bị hoặc fixture để thiết lập bối cảnh.

## 6. Ví dụ chuyển tên và mục tiêu từ mơ hồ sang rõ ràng

### Ví dụ 1: giảm giá thành viên

Mô tả ban đầu: “Test giảm giá Gold”.

Thông tin nghiệp vụ:

- Khách hàng Gold được giảm 10% giá trị hàng hóa.
- Phí vận chuyển không tham gia cơ sở tính.
- Mức giảm tối đa là 100.000 đồng.

Có thể tách thành các test case:

| Test ID | Tên test | Mục tiêu |
|---|---|---|
| TC-DIS-01 | Ưu đãi - Tính giảm 10% trên giá trị hàng hóa cho khách Gold | Xác minh cơ sở tính và tỷ lệ giảm đúng quy tắc. |
| TC-DIS-02 | Ưu đãi - Không thay đổi mức giảm khi phí vận chuyển thay đổi | Xác minh phí vận chuyển không tham gia cơ sở tính. |
| TC-DIS-03 | Ưu đãi - Giới hạn mức giảm ở 100.000 đồng | Xác minh hệ thống áp dụng mức trần khi số tiền giảm thô vượt giới hạn. |

Ba test có thể cùng thuộc Feature “Ưu đãi thành viên”, nhưng mỗi test bảo vệ một phần quy tắc có thể sai độc lập.

### Ví dụ 2: quyền hoàn tiền

Tên chưa tốt: “Test quyền admin”.

Tên rõ hơn:

- Hoàn tiền - Cho phép nhân viên có quyền hoàn tiền giao dịch đã thanh toán.
- Hoàn tiền - Từ chối nhân viên không có quyền hoàn tiền.
- Hoàn tiền - Không thay đổi trạng thái khi giao dịch chưa thanh toán.

Các tên làm rõ đối tượng, hành vi và điều kiện. Chúng cũng giúp báo cáo cho biết nhánh quyền nào chưa được kiểm thử.

### Ví dụ 3: xử lý thông báo lặp

Tên chưa tốt: “Kiểm tra callback”.

Tên rõ hơn: “Thanh toán - Không tạo giao dịch mới khi nhận lại callback thành công cùng mã định danh”.

Mục tiêu: bảo vệ tính duy nhất của giao dịch và trạng thái đơn khi nhà cung cấp gửi lại thông báo do không nhận được phản hồi trước đó.

Expected result có thể gồm:

- Đơn vẫn ở trạng thái Đã xác nhận.
- Chỉ có một bản ghi giao dịch thành công cho mã định danh.
- Không phát thêm sự kiện xác nhận đơn.

Tên test mô tả hành vi cần bảo vệ; các chi tiết kiểm chứng nằm trong expected result.

## 7. Quy ước đặt tên cho kiểm thử thủ công và tự động

Một dự án có thể dùng nhiều công cụ quản lý test, ngôn ngữ và framework tự động hóa. Quy ước nên ổn định giữa các công cụ để người đọc nhận ra cùng một hành vi.

### Tách mã định danh khỏi tên mô tả

Mã định danh (Test ID) dùng để tham chiếu ổn định trong báo cáo, lỗi và ma trận truy vết. Tên mô tả giúp người đọc hiểu hành vi. Không dùng tên làm mã định danh nếu tên có thể thay đổi khi nghiệp vụ được diễn đạt lại.

Ví dụ:

| Test ID | Tên mô tả |
|---|---|
| TC-PAY-001 | Thanh toán - Xác nhận đơn sau khi nhận thông báo thành công |
| TC-PAY-002 | Thanh toán - Không ghi nhận trùng khi nhận lại thông báo thành công |
| TC-PAY-003 | Thanh toán - Giữ đơn ở trạng thái Chờ thanh toán khi giao dịch bị từ chối |

Nếu tên thay đổi để rõ nghĩa hơn, Test ID có thể giữ nguyên theo quy tắc quản lý của dự án. Nếu mục tiêu test thay đổi hoàn toàn, nhóm cần đánh giá xem đó là test mới hay một phiên bản sửa đổi của test cũ.

### Quy ước cho tên hàm kiểm thử tự động

Tên hàm tự động hóa có thể theo quy ước của ngôn ngữ và framework. Một số mẫu thường gặp:

~~~text
should_<expected_behavior>_when_<condition>
<action>_<condition>_returns_<expected_result>
test_<business_behavior>_<scenario>
~~~

Ví dụ:

~~~text
should_not_create_duplicate_payment_when_callback_is_replayed
should_reject_refund_when_user_lacks_permission
test_gold_discount_excludes_shipping_fee
~~~

Tên hiển thị trong báo cáo có thể dùng tiếng Việt hoặc ngôn ngữ thống nhất của nhóm. Điều quan trọng là cùng một quy tắc được áp dụng nhất quán và tên không chứa chi tiết dễ thay đổi như số dòng code hoặc vị trí nút.

### Dùng nhóm, nhãn và metadata

Tên test không cần gánh toàn bộ thông tin phân loại. Dùng thêm metadata khi công cụ hỗ trợ:

- Feature hoặc module: Đơn hàng, Thanh toán, Ưu đãi.
- Loại kiểm thử: chức năng, hồi quy, tích hợp, bảo mật, hiệu năng.
- Mức ưu tiên hoặc Risk ID.
- Nền tảng hoặc phạm vi áp dụng.
- Yêu cầu nguồn và phiên bản.

Ví dụ, tên “Thanh toán - Không ghi nhận trùng khi nhận lại thông báo thành công” có thể được gắn nhãn “integration”, “regression” và Risk ID “R-PAY-07”. Nhờ vậy tên vẫn ngắn, trong khi báo cáo có đủ thông tin lọc.

## 8. Liên kết mục tiêu test với mức ưu tiên và rủi ro

Tên và mục tiêu test nên phản ánh hành vi cần bảo vệ, còn mức ưu tiên cho biết khi nào cần thực hiện test. Hai phần có liên quan nhưng không đồng nghĩa.

Ví dụ:

| Test | Hành vi được bảo vệ | Rủi ro liên quan | Ưu tiên gợi ý |
|---|---|---|---|
| TC-ORD-001 | Tạo đơn hợp lệ và tính tổng tiền đúng | Sai tổng tiền ảnh hưởng nhiều đơn | Cao |
| TC-PAY-002 | Không tạo giao dịch trùng khi callback được gửi lại | Thu tiền hai lần | Rất cao |
| TC-SEC-004 | Từ chối hoàn tiền khi người dùng thiếu quyền | Hoàn tiền trái phép | Rất cao |
| TC-UI-011 | Hiển thị thông báo trợ giúp ở đúng vị trí | Bất tiện nhỏ trong giao diện | Thấp hoặc trung bình theo phạm vi |

Không nên nhồi điểm ưu tiên vào tên cố định nếu điểm có thể thay đổi theo đợt phát hành. Lưu ưu tiên trong trường riêng để dễ điều chỉnh và báo cáo.

Khi một lỗi mới xuất hiện, mục tiêu test hồi quy nên nói rõ hành vi bị lỗi và điều kiện tái hiện. Tên test nên đủ khác biệt để nhóm tìm được nhanh trong bộ kiểm thử.

## 9. Mẫu cấu trúc test case

Một mẫu gọn nhưng có thể truy vết:

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã ổn định, duy nhất |
| Tên test | Đối tượng + hành vi + điều kiện phân biệt |
| Mục tiêu | Hành vi hoặc rủi ro cần bảo vệ và lý do kiểm tra |
| Nguồn | Requirement ID, Rule ID, Risk ID hoặc lỗi liên quan |
| Ưu tiên | Mức ưu tiên và lý do |
| Tiền điều kiện | Trạng thái, vai trò, cấu hình và dữ liệu ban đầu |
| Dữ liệu | Giá trị cụ thể, đơn vị và nguồn dữ liệu |
| Bước thực hiện | Hành động theo trình tự |
| Expected result | Kết quả, trạng thái và tác động cần xác minh |
| Hậu điều kiện | Trạng thái cần có sau test hoặc cách dọn dữ liệu |
| Nhãn | Nhóm, loại kiểm thử, nền tảng hoặc phiên bản |

### Ví dụ hoàn chỉnh

~~~text
Test ID: TC-PAY-002
Tên test: Thanh toán - Không ghi nhận trùng khi nhận lại thông báo thành công

Mục tiêu:
Bảo vệ tính duy nhất của giao dịch và trạng thái đơn khi nhà cung cấp
gửi lại thông báo thành công với cùng mã định danh.

Nguồn:
PAY-02, R-PAY-07

Tiền điều kiện:
- Đơn DH-100 ở trạng thái Đã xác nhận.
- Giao dịch GD-100 đã được ghi nhận thành công.
- Không có giao dịch hoàn tiền hoặc giao dịch khác liên quan.

Dữ liệu:
- Mã đơn: DH-100
- Mã giao dịch: GD-100
- Nội dung callback: trạng thái thành công

Bước thực hiện:
1. Gửi lại callback thành công cho GD-100.
2. Chờ hệ thống xử lý callback.
3. Truy vấn trạng thái đơn và các bản ghi giao dịch liên quan.

Expected result:
- Đơn DH-100 vẫn ở trạng thái Đã xác nhận.
- Chỉ có một bản ghi giao dịch thành công cho GD-100.
- Không phát thêm sự kiện xác nhận đơn.
~~~

Tên test nêu hành vi chính. Mục tiêu giải thích rủi ro. Các trường còn lại cung cấp dữ liệu và bằng chứng để thực thi, đánh giá và truy vết.

## 10. Những lỗi thường gặp khi viết mục tiêu và tên test

| Lỗi | Tác động | Cách cải thiện |
|---|---|---|
| Tên chỉ ghi “Test chức năng X” | Không phân biệt được các hành vi trong chức năng | Thêm hành vi và điều kiện quan trọng |
| Mục tiêu chỉ ghi “đảm bảo chất lượng” | Không biết cần bảo vệ quy tắc nào | Viết mục tiêu theo đối tượng, điều kiện và hành vi |
| Tên mô tả từng thao tác UI | Dễ lỗi thời khi giao diện đổi | Dùng hành vi nghiệp vụ, trừ khi đang kiểm tra giao diện |
| Tên chỉ ghi expected như “Thành công” | Thiếu điều kiện và phạm vi | Nêu đối tượng, hành vi và điều kiện |
| Một test có nhiều mục tiêu độc lập | Khó phân tích lỗi và báo cáo bao phủ | Tách theo quy tắc hoặc đường đi |
| Tách từng assertion thành test riêng | Tăng số lượng và làm mất ngữ cảnh chung | Giữ assertion cùng mục tiêu trong một test |
| Dùng Test ID làm tên duy nhất | Người đọc phải mở test mới hiểu nội dung | Giữ ID riêng và thêm tên mô tả |
| Đưa ngày chạy hoặc môi trường vào tên cố định | Tạo tên trùng lặp và khó duy trì | Lưu môi trường và lần chạy trong metadata |
| Không liên kết nguồn | Không biết test bảo vệ yêu cầu nào | Gắn Requirement ID, Rule ID hoặc Risk ID |
| Tên trùng nhau nhưng kiểm tra hành vi khác | Dễ chạy nhầm hoặc bỏ sót | Bổ sung điều kiện phân biệt vào tên |

## 11. Quy trình review mục tiêu và tên test

Trước khi duyệt một test case, có thể review theo trình tự:

1. **Đọc tên:** người khác có đoán được hành vi và điều kiện chính không?
2. **Đọc mục tiêu:** có biết vì sao test tồn tại và quy tắc nào được bảo vệ không?
3. **Đối chiếu nguồn:** mục tiêu có liên kết tới yêu cầu hoặc rủi ro đã xác nhận không?
4. **Kiểm tra phạm vi:** test có một mục tiêu chính hay đang gộp nhiều hành vi độc lập?
5. **Đối chiếu expected:** kết quả mong đợi có chứng minh được mục tiêu không?
6. **Kiểm tra phân biệt:** tên có đủ khác với các test lân cận để tìm kiếm và báo cáo không?
7. **Kiểm tra khả năng duy trì:** tên có phụ thuộc chi tiết triển khai hoặc dữ liệu biến đổi không?

Một người review nên có thể trả lời được: test đang bảo vệ hành vi gì, trong điều kiện nào, nguồn nào yêu cầu hành vi đó và bằng chứng nào sẽ cho biết test pass hoặc fail.

## 12. Checklist trước khi hoàn tất test case

- [ ] Test ID duy nhất và ổn định theo quy ước dự án.
- [ ] Tên test nêu đối tượng, hành vi và điều kiện phân biệt.
- [ ] Tên ngắn, rõ, nhất quán và có thể tìm kiếm.
- [ ] Mục tiêu giải thích hành vi hoặc rủi ro cần bảo vệ.
- [ ] Mục tiêu liên kết tới yêu cầu, quy tắc hoặc Risk ID.
- [ ] Test case có một mục tiêu chính, dù có thể có nhiều assertion liên quan.
- [ ] Tiền điều kiện và dữ liệu đủ để tái lập tình huống.
- [ ] Expected result kiểm chứng trực tiếp mục tiêu.
- [ ] Tên không phụ thuộc chi tiết UI hoặc triển khai không cần thiết.
- [ ] Ưu tiên, loại kiểm thử và môi trường được lưu ở metadata phù hợp.
- [ ] Các test có hành vi khác nhau có tên đủ phân biệt.
- [ ] Người review có thể hiểu lý do tồn tại của test mà không cần suy đoán.

## Kết luận

Mục tiêu test giải thích hành vi nào cần được bảo vệ và vì sao; tên test giúp nhận diện nhanh hành vi đó trong bộ kiểm thử. Khi tên thể hiện đối tượng, điều kiện và kết quả mong đợi, còn mục tiêu liên kết với yêu cầu hoặc rủi ro, test case trở nên dễ đọc, dễ tìm, dễ review và dễ duy trì. Đây là nền tảng để đánh giá độ bao phủ có ý nghĩa trong **VALIDATION_TESTING_TEST_DESIGN**.
