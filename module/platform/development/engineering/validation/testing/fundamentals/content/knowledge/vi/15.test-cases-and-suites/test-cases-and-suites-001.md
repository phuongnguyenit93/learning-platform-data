# Ca kiểm thử là một phép kiểm chứng có mục tiêu rõ ràng

Một test case tốt không chỉ ghi lại vài thao tác để người kiểm thử làm theo. Nó xác định **một mục tiêu kiểm chứng cụ thể**, điều kiện cần có, dữ liệu cần dùng, hành động phải thực hiện và bằng chứng/kết quả nào sẽ cho biết hệ thống đáp ứng hay không đáp ứng tiêu chí. Khi mục tiêu không rõ, người thực hiện có thể chạy đúng các bước nhưng vẫn không biết mình vừa chứng minh điều gì.

Ví dụ, câu “đăng nhập và kiểm tra hoạt động” không cho biết tài khoản nào, trạng thái nào, hành vi nào cần xác minh hoặc kết quả mong đợi là gì. Một ca có mục tiêu rõ hơn là: **“Xác minh tài khoản đang hoạt động đăng nhập thành công khi cung cấp đúng thông tin xác thực.”** Ca này có thể xác định tài khoản thử, trạng thái ban đầu, dữ liệu, bước đăng nhập và expected result: phiên đăng nhập được tạo, người dùng đến trang phù hợp và danh tính/role được nhận diện đúng.

Bài học thuộc chương **Ca kiểm thử và bộ kiểm** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung tập trung vào ý nghĩa của một test case, cách xác định mục tiêu, ranh giới giữa test case và các khái niệm liên quan, cấu trúc một ca kiểm chứng, tiêu chí chất lượng, khả năng lặp lại, tính độc lập, truy vết và cách duy trì test case qua nhiều lần thay đổi.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao test case là một phép kiểm chứng có mục tiêu rõ ràng.
2. Phân biệt test case với test condition, test scenario, test procedure, test script và test execution.
3. Viết mục tiêu test case thể hiện rõ hành vi, thuộc tính hoặc rủi ro cần kiểm chứng.
4. Xác định tiền điều kiện, dữ liệu, bước thực hiện, expected result, hậu điều kiện và bằng chứng.
5. Đánh giá một test case theo tính rõ ràng, tính tập trung, khả năng lặp lại, độc lập, truy vết và khả năng chẩn đoán.
6. Chọn mức độ chi tiết phù hợp cho ca kiểm thử thủ công hoặc tự động.
7. Phân biệt đặc tả test case với kết quả của một lần thực thi.
8. Review, cập nhật và tổ chức test case để bộ kiểm duy trì được giá trị khi sản phẩm thay đổi.

## 2. Test case là một phép kiểm chứng có mục tiêu

**Test case (ca kiểm thử)** là một tập hợp điều kiện, dữ liệu, hành động và kết quả mong đợi được xác định nhằm kiểm tra một mục tiêu cụ thể đối với sản phẩm hoặc hệ thống. Một test case tốt cho biết rõ:

- **Điều gì cần được kiểm chứng?** Một hành vi, quy tắc, trạng thái, thuộc tính hoặc rủi ro.
- **Trong điều kiện nào?** Phiên bản, môi trường, vai trò, trạng thái ban đầu và tiền điều kiện.
- **Dùng dữ liệu gì?** Giá trị đầu vào, dữ liệu tham chiếu và dữ liệu liên quan.
- **Thực hiện thế nào?** Các bước, thao tác hoặc request cần gửi.
- **Kết quả đúng là gì?** Expected result có căn cứ và có thể quan sát.
- **Bằng chứng nào được giữ?** Actual result, response, trạng thái, log, ảnh hoặc số đo.

Mục tiêu cụ thể giúp người kiểm thử tập trung vào một câu hỏi có thể trả lời. Ví dụ:

| Mục tiêu chưa rõ | Mục tiêu có thể kiểm chứng |
|---|---|
| Kiểm tra đăng nhập | Xác minh người dùng có tài khoản đang hoạt động đăng nhập được bằng mật khẩu đúng |
| Kiểm tra giỏ hàng | Xác minh số lượng sản phẩm trong giỏ được cập nhật sau khi khách thay đổi số lượng |
| Kiểm tra phân quyền | Xác minh khách A không thể xem tài nguyên thuộc khách B |
| Kiểm tra thanh toán | Xác minh một callback thành công lặp lại không tạo thêm giao dịch logic |
| Kiểm tra tìm kiếm | Xác minh kết quả chỉ chứa chuyến phù hợp với ga đi, ga đến và ngày đã nhập |

Một test case không cần kiểm tra toàn bộ sản phẩm. Nó cần kiểm chứng đúng mục tiêu đã xác định trong phạm vi của nó.

### 2.1. Vì sao mục tiêu phải rõ?

Mục tiêu rõ giúp:

1. **Chọn đúng dữ liệu:** dữ liệu được tạo để làm lộ hành vi cần kiểm tra.
2. **Chọn đúng expected:** người thực hiện biết kết quả nào cần so sánh.
3. **Tránh assertion thừa:** không kiểm tra những chi tiết không liên quan đến mục tiêu.
4. **Chẩn đoán dễ hơn:** khi fail, nhóm biết sai lệch gắn với điều kiện nào.
5. **Truy vết được:** test case có thể liên kết với requirement, acceptance criteria hoặc risk.
6. **Duy trì được:** khi yêu cầu đổi, nhóm xác định được ca nào cần sửa.
7. **Chia sẻ kiến thức:** người khác hiểu tại sao ca này tồn tại và khi nào nên chạy.

Nếu tên test chỉ nói “test màn hình A” hoặc “test chức năng B”, người đọc chưa biết mục tiêu kiểm chứng. Hãy viết tên theo hành vi hoặc quy tắc được bảo vệ.

### 2.2. Một test case có thể có nhiều assertion

Một mục tiêu chính có thể cần nhiều expected result liên quan. Ví dụ, mục tiêu “xác minh đăng nhập thành công” có thể kiểm tra:

- API trả trạng thái thành công theo contract.
- Phiên đăng nhập được tạo.
- Danh tính người dùng đúng.
- Role được nạp đúng.
- Người dùng được chuyển đến trang phù hợp.

Các assertion này cùng chứng minh một mục tiêu chính. Tuy nhiên, nếu ca thử bắt đầu kiểm tra thêm đổi mật khẩu, khóa tài khoản, cập nhật hồ sơ và đăng xuất, nó có thể đã gom nhiều mục tiêu độc lập và trở nên khó chẩn đoán.

Nguyên tắc hữu ích là **một mục tiêu kiểm chứng chính cho mỗi test case**, không phải một assertion duy nhất cho mỗi test case.

## 3. Phân biệt test case với các khái niệm liên quan

Các thuật ngữ thường xuất hiện cùng nhau nhưng biểu thị những mức thông tin khác nhau.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Test basis** | Dựa vào tài liệu/quy tắc nào để kiểm thử? | Yêu cầu đăng nhập, API contract, chính sách khóa tài khoản |
| **Test condition** | Khía cạnh nào cần kiểm tra? | Tài khoản bị khóa không được đăng nhập |
| **Test scenario** | Tình huống hoặc luồng sử dụng nào được xem xét? | Người dùng đăng nhập sau nhiều lần nhập sai mật khẩu |
| **Test case** | Điều kiện, dữ liệu, bước và expected cụ thể là gì? | Tài khoản LOCKED, nhập đúng mật khẩu, expected bị từ chối |
| **Test procedure** | Trình tự thực hiện một hay nhiều test case như thế nào? | Tạo tài khoản, thiết lập trạng thái, gọi API, kiểm tra kết quả |
| **Test script** | Các bước/kiểm tra được mô tả hoặc tự động hóa bằng mã/công cụ ra sao? | Script gửi request đăng nhập và assert response |
| **Test data** | Những dữ liệu nào dùng để thiết lập và thực hiện? | User ID, trạng thái tài khoản, mật khẩu thử |
| **Test oracle** | Dựa vào đâu để biết kết quả đúng? | Yêu cầu và chính sách khóa tài khoản đã duyệt |
| **Test execution/run** | Một lần thực thi cụ thể diễn ra trong điều kiện nào? | Chạy TC-AUTH-004 trên build 2.5.1 ở staging |
| **Actual result** | Hệ thống thực sự trả về/đạt trạng thái nào? | API trả 200 và tạo session |
| **Test result/status** | Lần chạy được đánh giá thế nào? | PASS, FAIL, BLOCKED, NOT RUN |

### 3.1. Từ test condition đến test case

Test condition thường ở mức khái quát. Một condition có thể cần nhiều test case để kiểm tra các giá trị hoặc trạng thái khác nhau.

Ví dụ condition: **“Tài khoản bị khóa không thể đăng nhập.”**

Có thể thiết kế các test case:

- Tài khoản bị khóa, nhập đúng mật khẩu.
- Tài khoản bị khóa, nhập sai mật khẩu.
- Tài khoản bị khóa nhưng token cũ còn tồn tại.
- Tài khoản được mở khóa, đăng nhập lại theo chính sách.

Các ca trên không nhất thiết phải được gom vào một test case vì chúng kiểm tra những điều kiện và rủi ro khác nhau.

### 3.2. Test scenario không phải test case

Scenario mô tả luồng ở mức tổng quát, ví dụ “Khách mua vé từ tìm chuyến đến nhận vé”. Để biến thành test case có thể chạy, cần cụ thể hóa:

- Tài khoản và quyền.
- Chuyến tàu, ghế, ngày đi và giá.
- Trạng thái ghế ban đầu.
- Phương thức thanh toán.
- Các bước thao tác.
- Kết quả mong đợi ở booking, payment và vé.

Một scenario có thể được triển khai thành nhiều test case cho thành công, từ chối, timeout, hủy và retry.

### 3.3. Test case và test execution là hai thứ khác nhau

Test case là đặc tả mục tiêu và cách kiểm chứng; test execution là một lần chạy cụ thể. Cùng một test case có thể được chạy nhiều lần trên các build hoặc môi trường khác nhau.

Ví dụ:

| Thuộc tính | Đặc tả test case | Lần chạy 1 | Lần chạy 2 |
|---|---|---|---|
| Test ID | TC-AUTH-001 | TC-AUTH-001 | TC-AUTH-001 |
| Build | Không cố định trong đặc tả | 2.5.0 | 2.5.1 |
| Environment | Môi trường phù hợp | Staging-A | Staging-B |
| Expected | Đăng nhập thành công, tạo session đúng user | Giữ nguyên | Giữ nguyên |
| Actual | Chưa có trước khi chạy | Đúng | API trả sai role |
| Status | Chưa thực thi | PASS | FAIL |

Không ghi đè actual của lần chạy trước khi chạy lại. Lịch sử execution giúp biết lỗi xuất hiện từ build nào, trong môi trường nào và đã được xác nhận sửa hay chưa.

## 4. Cấu trúc của một test case

Mẫu test case có thể khác nhau giữa các công cụ và tổ chức. Những trường dưới đây thường đủ để mô tả một ca có thể thực hiện và đánh giá.

| Trường | Mục đích | Ví dụ |
|---|---|---|
| **Test ID** | Định danh duy nhất, ổn định | TC-AUTH-001 |
| **Title** | Nêu hành vi cần kiểm chứng | Đăng nhập thành công với tài khoản đang hoạt động |
| **Objective** | Giải thích mục tiêu chính | Xác minh credential hợp lệ tạo phiên cho đúng người dùng |
| **Requirement/Risk ID** | Truy vết test basis | REQ-AUTH-01, RISK-AUTH-02 |
| **Priority** | Xác định thứ tự theo rủi ro | High |
| **Preconditions** | Trạng thái cần có trước khi chạy | Tài khoản ACTIVE, chưa bị khóa |
| **Environment/build** | Điều kiện kỹ thuật | Build 2.5.1, staging, API v2 |
| **Test data** | Giá trị đầu vào cụ thể | Username thử, password thử |
| **Steps/actions** | Thao tác hoặc request | Gửi request đăng nhập |
| **Expected result** | Kết quả cần đạt | Response thành công, session thuộc đúng user |
| **Postconditions/cleanup** | Trạng thái sau chạy và dọn dữ liệu | Thu hồi session thử |
| **Evidence** | Bằng chứng cần lưu | Request/response, timestamp, log đã ẩn bí mật |
| **Automation/manual** | Cách thực thi dự kiến nếu cần quản lý | API automation |
| **Owner/tag** | Người/nhóm duy trì và phân loại | Authentication team, smoke |

Không phải dự án nào cũng cần mọi trường cho mọi test. Một ca exploratory có thể dùng session charter thay vì từng bước cố định; một unit test tự động có thể lấy environment từ pipeline. Tuy nhiên, mục tiêu, expected và truy vết vẫn cần rõ.

### 4.1. Test ID và tên ca kiểm thử

Test ID nên ổn định và không phụ thuộc vào vị trí của test trong một danh sách có thể sắp xếp lại. Có thể dùng cấu trúc:

~~~text
TC-<DOMAIN>-<SEQUENCE>

TC-AUTH-001
TC-ORDER-014
TC-PAY-008
~~~

Tên test nên nêu **điều kiện và hành vi**, ví dụ:

- “Tài khoản ACTIVE đăng nhập thành công với mật khẩu đúng”.
- “Tài khoản LOCKED bị từ chối kể cả khi mật khẩu đúng”.
- “Retry cùng idempotency key không tạo giao dịch thứ hai”.

Tránh tên mơ hồ như “Login test 1”, “Test case mới” hoặc “Kiểm tra màn hình”.

### 4.2. Tiền điều kiện (preconditions)

Tiền điều kiện mô tả trạng thái phải tồn tại trước khi thực hiện ca:

- Tài khoản và role đã được tạo.
- Dữ liệu nghiệp vụ có trạng thái cụ thể.
- Dịch vụ phụ thuộc sẵn sàng.
- Build/configuration đúng.
- Thời gian, locale hoặc feature flag đã được thiết lập.

Tiền điều kiện cần **có thể xác minh và tái lập**. Nếu ghi “dữ liệu hợp lệ” mà không mô tả dữ liệu hoặc cách tạo, người khác không thể biết trạng thái đã đúng chưa.

Không đặt sẵn kết quả mà test cần chứng minh. Nếu mục tiêu là kiểm tra tài khoản bị khóa từ chối đăng nhập, precondition có thể thiết lập trạng thái LOCKED; expected mới kiểm tra hành vi từ chối. Không thể chỉ quan sát trạng thái đã khóa trước test rồi kết luận chức năng đăng nhập đã được kiểm chứng.

### 4.3. Test data

Test data cần:

- Phù hợp với mục tiêu.
- Có giá trị cụ thể hoặc quy tắc tạo rõ.
- Bao gồm lớp hợp lệ/không hợp lệ và biên khi liên quan.
- Có thể tái tạo hoặc seed/reset.
- Không dùng dữ liệu cá nhân/bí mật thật ngoài chính sách được phép.
- Được cô lập khi test chạy song song.

Ví dụ, để kiểm tra khách A không xem được đơn của khách B, cần hai tài khoản độc lập, hai đơn có ID phân biệt và token tương ứng. Chỉ dùng một tài khoản admin không đủ để kiểm tra ranh giới quyền giữa khách.

### 4.4. Steps/actions

Các bước cần mô tả hành động đủ cụ thể để người khác thực hiện:

1. Thiết lập trạng thái ban đầu.
2. Thực hiện thao tác hoặc gửi request.
3. Quan sát phản hồi.
4. Kiểm tra trạng thái/tác động liên quan.
5. Dọn dữ liệu nếu cần.

Với API, ghi method, endpoint, headers quan trọng, body hoặc tham chiếu dữ liệu. Với UI, nêu màn hình, trường, thao tác và điểm quan sát. Tránh ghi quá nhiều chi tiết không liên quan khiến test khó bảo trì, nhưng không bỏ thông tin ảnh hưởng kết quả.

### 4.5. Expected result

Expected result phải trả lời chính xác hệ thống cần làm gì:

- Status code và schema nào?
- Giá trị, đơn vị và định dạng nào?
- Trạng thái nào được tạo hoặc giữ nguyên?
- Người dùng nhìn thấy thông báo gì?
- Tác động phụ nào phải xảy ra hoặc không được xảy ra?
- Có giới hạn thời gian hoặc tolerance nào?

Không viết “hoạt động bình thường”, “hiển thị đúng”, “không lỗi” nếu chưa định nghĩa thế nào là đúng. Expected phải dựa trên test oracle đáng tin như yêu cầu đã duyệt, API contract, quy tắc nghiệp vụ, bất biến hoặc phép tính độc lập.

### 4.6. Postconditions và cleanup

Postcondition mô tả trạng thái sau khi ca hoàn thành. Cleanup mô tả cách dọn dữ liệu hoặc đưa môi trường về trạng thái có thể dùng lại.

Ví dụ:

- Session thử được thu hồi.
- Booking sandbox được hủy hoặc đánh dấu test.
- Dữ liệu tạm được xóa theo quy trình.
- Không để lại giao dịch thật hoặc thông báo đến người dùng thật.

Cleanup không được làm mất bằng chứng cần điều tra. Nếu cần giữ dữ liệu sau test fail, lưu ID và trạng thái trước khi dọn theo quy định.

## 5. Xác định mục tiêu kiểm chứng

Một mục tiêu tốt thường mô tả **điều kiện → hành động → hành vi/thuộc tính cần xác nhận**. Mục tiêu có thể bắt nguồn từ yêu cầu, acceptance criteria, defect, rủi ro, tiêu chuẩn hoặc một bất biến của miền nghiệp vụ.

### 5.1. Cấu trúc mục tiêu

Có thể dùng mẫu:

> Xác minh rằng **[đối tượng/hệ thống]**, khi **[điều kiện hoặc dữ liệu]**, thực hiện **[hành động]** và tạo ra **[kết quả/hành vi mong đợi]**.

Ví dụ:

- Xác minh tài khoản bị khóa không tạo phiên đăng nhập mới dù người dùng nhập đúng mật khẩu.
- Xác minh đơn hàng đã thanh toán không bị thu tiền lần thứ hai khi callback được gửi lặp.
- Xác minh trường số lượng từ 1 đến 99 được chấp nhận, còn giá trị ngoài miền bị từ chối theo contract.
- Xác minh khi dịch vụ thông báo tạm thời không sẵn sàng, booking đã xác nhận vẫn giữ trạng thái hợp lệ và thông báo được xử lý theo chính sách.

### 5.2. Mục tiêu cần gắn với test basis

Mục tiêu không nên chỉ xuất phát từ suy nghĩ của người kiểm thử. Ghi nguồn:

| Nguồn | Cách tạo mục tiêu |
|---|---|
| Requirement | Xác minh hành vi được mô tả |
| Acceptance criteria | Kiểm tra điều kiện nghiệm thu cụ thể |
| Business rule | Kiểm tra quy tắc tính toán/quyền/trạng thái |
| Risk | Kiểm tra tình huống có hậu quả đáng kể |
| Defect/incident | Ngăn lỗi đã gặp tái diễn |
| API contract | Kiểm tra cấu trúc, status, schema và semantics |
| Quality attribute | Đo hoặc quan sát đặc tính chất lượng |

Nếu nguồn mâu thuẫn hoặc chưa rõ, ghi câu hỏi và làm rõ trước khi chốt expected. Không tự chọn quy tắc có vẻ hợp lý rồi dùng làm oracle.

### 5.3. Mục tiêu quá rộng và quá hẹp

**Quá rộng:** “Kiểm tra toàn bộ checkout”. Mục tiêu này có thể bao gồm đăng nhập, địa chỉ, mã giảm giá, tồn kho, thanh toán, hoàn tiền và thông báo. Một test như vậy khó xác định phạm vi và nguyên nhân khi fail.

**Quá hẹp:** “Kiểm tra nút màu xanh có hiển thị”. Nếu yêu cầu thực sự là khách có thể hoàn tất thanh toán, chỉ kiểm tra màu nút không cung cấp bằng chứng về mục tiêu nghiệp vụ.

Chọn phạm vi theo một hành vi/thuộc tính có ý nghĩa. Một ca có thể chứa nhiều bước và assertion liên quan, nhưng không nên gom các mục tiêu độc lập chỉ vì chúng xuất hiện trên cùng một màn hình.

## 6. Đặc tính của một test case chất lượng

### 6.1. Rõ ràng (clear)

Người thực hiện hiểu mục tiêu, dữ liệu, bước và expected mà không phải tự đoán. Tên và mô tả không mơ hồ.

### 6.2. Có căn cứ (grounded)

Test case liên kết với test basis hoặc rủi ro có thẩm quyền. Expected result có oracle xác định, không phải ý kiến cá nhân.

### 6.3. Tập trung (focused)

Ca có một mục tiêu chính. Assertion có liên quan đến mục tiêu đó và không kiểm tra những hành vi không liên quan.

### 6.4. Có thể lặp lại (repeatable)

Khi chạy lại trong điều kiện tương đương, test cho kết quả có thể giải thích và không phụ thuộc dữ liệu rác hoặc thứ tự chạy ngoài ý muốn.

### 6.5. Độc lập (independent)

Test không phụ thuộc kết quả của test khác, trừ khi chuỗi trạng thái là một phần có chủ đích của scenario. Setup và cleanup được kiểm soát.

### 6.6. Có thể quan sát và chẩn đoán (observable/diagnosable)

Test có điểm quan sát đủ để xác định pass/fail và hỗ trợ điều tra: response, trạng thái, log, trace, thông báo hoặc số đo.

### 6.7. Có thể bảo trì (maintainable)

Test không phụ thuộc quá mức vào chi tiết dễ thay đổi nhưng không thuộc mục tiêu. Khi yêu cầu đổi, có thể xác định ca nào cần cập nhật qua truy vết.

### 6.8. Có thể truy vết (traceable)

Test có liên kết đến requirement, risk, defect, feature hoặc tiêu chí chất lượng. Người đọc biết vì sao ca tồn tại và phần nào được bảo vệ.

### 6.9. Có giá trị phát hiện (effective)

Dữ liệu và assertion có khả năng phân biệt hành vi đúng với các cách triển khai sai có thể xảy ra. Test không chỉ chạy qua đường thuận lợi.

## 7. Một mục tiêu – nhiều góc quan sát

Để kiểm chứng mục tiêu, cần xác định những quan sát thực sự chứng minh hành vi.

Ví dụ mục tiêu: **“Khách A không thể xem đơn hàng của khách B.”**

Các expected có liên quan:

- Request từ token của A đến tài nguyên của B bị từ chối theo contract.
- Response không chứa dữ liệu nhạy cảm của B.
- Không có thay đổi dữ liệu hoặc tác động phụ.
- Sự kiện audit được ghi theo yêu cầu nếu hệ thống quy định.

Chỉ kiểm tra UI không hiển thị đơn B chưa đủ; backend vẫn có thể trả dữ liệu nếu gọi API trực tiếp. Ngược lại, chỉ kiểm tra API bị từ chối cũng chưa đánh giá được UI có vô tình hiển thị dữ liệu cache hay không nếu đó là rủi ro trong phạm vi.

### 7.1. Phân biệt assertion bắt buộc và thông tin phụ

**Assertion bắt buộc** là điều kiện quyết định mục tiêu pass/fail. **Thông tin phụ** giúp điều tra hoặc cung cấp bối cảnh nhưng không nhất thiết là điều kiện pass.

Ví dụ:

| Quan sát | Vai trò |
|---|---|
| API trả 403 theo contract | Assertion chính |
| Response không chứa email/địa chỉ của B | Assertion bảo mật |
| Correlation ID được ghi vào log | Bằng chứng/quan sát theo yêu cầu logging |
| Timestamp request | Metadata của lần chạy |
| Thời gian thực thi | Assertion nếu có tiêu chí performance; nếu không thì metadata |

Không biến mọi metadata thành assertion. Nếu test fail chỉ vì một timestamp hoặc thứ tự hiển thị không được đặc tả, test có thể tạo false failure.

### 7.2. Kiểm tra cả điều phải xảy ra và điều không được xảy ra

Một test case có thể cần kiểm tra:

- **Positive outcome:** phiên được tạo cho đúng người dùng.
- **Negative outcome:** không tạo phiên khi tài khoản bị khóa.
- **No side effect:** không tạo giao dịch hoặc thay đổi dữ liệu ngoài ý muốn.

Các điều kiện “không xảy ra” rất quan trọng trong quyền, thanh toán, xóa dữ liệu và giao dịch. Cần có cách quan sát đủ tin cậy để chứng minh, ví dụ kiểm tra số giao dịch hoặc trạng thái dữ liệu sau thao tác.

## 8. Viết test case theo các dạng phổ biến

### 8.1. Test case dạng bước thủ công

Phù hợp khi cần mô tả thao tác cụ thể hoặc có người thực hiện:

| Step | Action | Expected result |
|---:|---|---|
| 1 | Mở trang đăng nhập | Trang đăng nhập hiển thị |
| 2 | Nhập username/password của tài khoản ACTIVE | Dữ liệu được nhập vào đúng trường |
| 3 | Chọn Đăng nhập | Request được gửi |
| 4 | Quan sát kết quả | Người dùng được đăng nhập, session thuộc đúng tài khoản |

### 8.2. Given–When–Then

Định dạng này mô tả bối cảnh, hành động và kết quả bằng ngôn ngữ gần nghiệp vụ:

~~~gherkin
Feature: Đăng nhập

  Scenario: Tài khoản đang hoạt động đăng nhập thành công
    Given tài khoản thử nghiệm có trạng thái ACTIVE
    And thông tin xác thực là hợp lệ
    When người dùng gửi yêu cầu đăng nhập
    Then hệ thống xác thực thành công
    And tạo phiên cho đúng tài khoản
    And trả về thông tin người dùng theo contract
~~~

Given–When–Then không thay thế việc xác định dữ liệu, môi trường và oracle. Nó là cách diễn đạt test case/scenario rõ ràng, đặc biệt hữu ích khi product, BA, developer và tester cùng review.

### 8.3. Test case dạng dữ liệu tham số

Khi cùng một mục tiêu được kiểm tra với nhiều dữ liệu, có thể dùng bảng:

| Account state | Credential | Expected |
|---|---|---|
| ACTIVE | Đúng | Đăng nhập thành công |
| ACTIVE | Sai | Từ chối theo contract |
| LOCKED | Đúng | Từ chối |
| DISABLED | Đúng | Từ chối |

Mỗi dòng có thể trở thành một lần thực thi riêng hoặc một data row trong parameterized test. Nếu expected khác nhau về thông báo, trạng thái hoặc side effect, cần ghi đủ chứ không chỉ một nhãn pass/fail.

### 8.4. Exploratory test charter

Không phải mọi phép kiểm chứng đều có thể viết trước thành từng bước cố định. Với exploratory testing, có thể dùng charter:

~~~text
Mục tiêu: Khám phá cách checkout xử lý khi kết nối chập chờn.
Phạm vi: Từ xác nhận đơn đến khi nhận kết quả thanh toán.
Rủi ro: Timeout, retry, callback lặp, trạng thái không nhất quán.
Thời lượng: 45 phút.
Bằng chứng: Các bước, dữ liệu, thời điểm, quan sát và giả thuyết.
~~~

Charter vẫn có mục tiêu và phạm vi. Nó khác test case thủ công chi tiết ở chỗ người kiểm thử có quyền điều chỉnh đường khám phá dựa trên quan sát.

## 9. Ví dụ hoàn chỉnh: kiểm chứng tài khoản bị khóa

Giả sử yêu cầu đã được phê duyệt:

**REQ-AUTH-07:** Tài khoản có trạng thái LOCKED không được tạo phiên đăng nhập mới, kể cả khi người dùng nhập đúng mật khẩu. API trả lỗi nghiệp vụ theo contract và không tiết lộ thông tin xác thực.

### 9.1. Xác định mục tiêu

**Mục tiêu:** Xác minh hệ thống từ chối tạo phiên mới cho tài khoản LOCKED khi credential đúng.

**Rủi ro:** Tài khoản đã bị khóa vẫn truy cập được dữ liệu bảo vệ.

**Test condition:** trạng thái LOCKED + mật khẩu đúng.

**Oracle:** REQ-AUTH-07 và API contract đã duyệt.

### 9.2. Test case

| Trường | Nội dung |
|---|---|
| Test ID | TC-AUTH-007 |
| Title | Từ chối đăng nhập khi tài khoản LOCKED dù mật khẩu đúng |
| Objective | Xác minh tài khoản LOCKED không tạo session |
| Requirement/Risk | REQ-AUTH-07 / RISK-AUTH-03 |
| Priority | High |
| Preconditions | Tài khoản test tồn tại, trạng thái LOCKED; chưa có session hợp lệ; API auth khả dụng |
| Environment | Build được chỉ định, staging, API version đã ghi |
| Test data | Username thử; mật khẩu đúng được lưu an toàn trong secret test |
| Steps | 1. Xác minh tài khoản có trạng thái LOCKED. 2. Gửi request đăng nhập bằng credential đúng. 3. Kiểm tra response và trạng thái session. |
| Expected | API trả lỗi theo contract; không cấp access/refresh token; không tạo session mới; response không tiết lộ mật khẩu hoặc dữ liệu bí mật |
| Postconditions | Tài khoản vẫn LOCKED; không có session mới; fixture được reset nếu cần |
| Evidence | Request/response đã che bí mật, account ID thử, timestamp, correlation ID và trạng thái session |

### 9.3. Vì sao đây là một test case có mục tiêu rõ?

- Chỉ kiểm tra một quy tắc chính: tài khoản LOCKED không được đăng nhập.
- Dữ liệu có điều kiện cụ thể: trạng thái LOCKED và mật khẩu đúng.
- Expected được lấy từ yêu cầu và contract.
- Có thể quan sát cả response và side effect là session.
- Có thể tái lập bằng fixture có trạng thái xác định.
- Có liên kết requirement/risk để biết vì sao ca cần tồn tại.

Các ca cho mật khẩu sai, tài khoản DISABLED, token cũ hoặc mở khóa là các test case bổ sung; không cần gom tất cả vào TC-AUTH-007.

## 10. Ví dụ test case chưa tốt và cách cải thiện

### 10.1. Ca quá mơ hồ

**Bản ban đầu:**

> Test đăng nhập. Nhập thông tin và xem có hoạt động không.

Vấn đề:

- Không rõ tài khoản và trạng thái.
- Không rõ credential đúng hay sai.
- Không có bước hoặc expected cụ thể.
- Không biết căn cứ nào quyết định pass.
- Không thể tái hiện nếu kết quả khác nhau.

**Bản cải thiện:**

> Xác minh tài khoản ACTIVE đăng nhập thành công với credential hợp lệ; expected là response thành công theo contract, session được tạo cho đúng user và role được nhận diện đúng.

### 10.2. Ca có nhiều mục tiêu không liên quan

**Bản ban đầu:**

> Đăng nhập, đổi mật khẩu, cập nhật email, đặt vé, thanh toán, hủy vé và đăng xuất.

Vấn đề: khi fail không rõ bước nào và mục tiêu nào bị sai; dữ liệu và trạng thái phụ thuộc nhiều thao tác; thời gian chạy và bảo trì cao.

**Cách cải thiện:** tách thành các test case theo mục tiêu đăng nhập, đổi mật khẩu, cập nhật email, đặt vé, thanh toán, hủy và đăng xuất. Có thể giữ một E2E scenario cho hành trình tổng thể nếu mục tiêu là kiểm tra luồng xuyên hệ thống.

### 10.3. Expected không thể đánh giá

**Bản ban đầu:**

> Tổng tiền hiển thị chính xác.

**Cải thiện:**

> Với tiền hàng 800.000đ, phí giao 30.000đ và quy tắc mã SAVE10 giảm 10% trên tiền hàng, tối đa 100.000đ, expected discount là 80.000đ và total là 750.000đ.

Các con số phải phù hợp test basis được duyệt. Việc ghi cụ thể giúp người thực hiện biết cần so sánh trường nào và giá trị nào.

### 10.4. Test phụ thuộc vào thứ tự

**Bản ban đầu:**

> Chạy test tạo đơn trước, sau đó chạy test hủy đơn. Không ghi cách thiết lập đơn.

Nếu test tạo đơn bị skip hoặc fail, test hủy đơn có thể không có dữ liệu để chạy. Kết quả phụ thuộc vào thứ tự ngoài ý muốn.

**Cải thiện:** mỗi test tự thiết lập fixture cần thiết hoặc ghi rõ dependency trong một scenario có chủ đích. Nếu ca hủy cần đơn đã tạo, setup có thể tạo đơn qua API/fixture riêng thay vì phụ thuộc một test khác đã chạy.

## 11. Độ lớn và ranh giới của test case

Một test case quá lớn khó chẩn đoán; một test case quá nhỏ có thể tạo ra số lượng khổng lồ mà không tăng giá trị.

### 11.1. Khi nào nên tách?

Tách khi:

- Các nhánh có expected result khác nhau đáng kể.
- Các điều kiện có thể fail độc lập.
- Mỗi nhánh bảo vệ một rủi ro hoặc requirement khác nhau.
- Một ca có quá nhiều tiền điều kiện và side effect.
- Khi fail, khó xác định bước/điều kiện gây sai lệch.

Ví dụ, “thanh toán thành công” và “thanh toán bị từ chối” nên là các ca riêng vì trạng thái cuối và side effect khác nhau.

### 11.2. Khi nào có thể giữ chung?

Có thể giữ chung khi:

- Nhiều assertion cùng phục vụ một mục tiêu.
- Các bước tạo thành một giao dịch/luồng không thể tách ý nghĩa.
- Cần kiểm tra trạng thái xuyên suốt của một scenario.
- Việc tách sẽ làm mất bối cảnh hoặc khiến setup phức tạp hơn mà không tăng khả năng chẩn đoán.

Ví dụ, test callback thanh toán lặp cần gửi cùng event hai lần rồi kiểm tra số giao dịch và vé cuối cùng. Đây là một mục tiêu idempotency, dù có nhiều bước.

### 11.3. Mục tiêu chính và assertion liên quan

Có thể dùng quy tắc:

- Một test case có một mục tiêu chính.
- Mọi assertion phải giúp chứng minh mục tiêu hoặc kiểm tra side effect trực tiếp.
- Nếu assertion có thể fail độc lập vì một requirement khác, cân nhắc tách.
- Nếu một bước phụ chỉ cung cấp dữ liệu để đạt mục tiêu, không cần biến nó thành mục tiêu riêng.

## 12. Tính độc lập, khả năng lặp lại và tính xác định

### 12.1. Độc lập với test khác

Test nên có khả năng chạy riêng:

- Tạo hoặc chuẩn bị dữ liệu của chính nó.
- Không phụ thuộc test trước để lại trạng thái.
- Không xóa dữ liệu của test khác.
- Có cleanup rõ hoặc fixture cô lập.
- Có thể chạy song song nếu dữ liệu và tài nguyên không xung đột.

Một test có dependency rõ ràng vẫn có thể hợp lệ nếu đó là một scenario nhiều bước. Khi ấy, mô tả dependency và cách chạy như một đơn vị.

### 12.2. Khả năng lặp lại

Một ca lặp lại được khi:

- Phiên bản và môi trường được xác định.
- Dữ liệu và trạng thái ban đầu có thể tái tạo.
- Thời gian, ngẫu nhiên và phụ thuộc được kiểm soát khi liên quan.
- Expected không thay đổi tùy ý.
- Bằng chứng của mỗi lần chạy được lưu riêng.

Không phải mọi test đều cần actual giống hệt từng byte. Với kết quả có tính ngẫu nhiên hoặc đo lường, expected có thể là khoảng, bất biến hoặc ngưỡng thống kê đã được duyệt.

### 12.3. Tính xác định và flaky test

Một test có thể flaky do timing, dữ liệu dùng chung, môi trường, mạng hoặc assertion quá chặt. Khi kết quả không ổn định:

1. Ghi lịch sử các lần chạy, build và môi trường.
2. Tìm điều kiện làm kết quả thay đổi.
3. Kiểm tra setup/cleanup, dữ liệu, clock và dependency.
4. Sửa nguyên nhân ở test hoặc sản phẩm.
5. Chạy lại trong điều kiện tương đương và xác nhận ổn định.

Không thêm retry vô hạn để che kết quả không ổn định. Nếu cần quarantine tạm thời, phải có owner, lý do, hạn xem xét và rủi ro bị che.

## 13. Chọn dữ liệu để mục tiêu được kiểm chứng thật sự

Dữ liệu tốt không chỉ hợp lệ; nó phải có khả năng làm lộ khác biệt giữa hành vi đúng và cách triển khai sai.

### 13.1. Dữ liệu đại diện

Dữ liệu đại diện giúp kiểm tra hành vi điển hình. Ví dụ, với chức năng đổi địa chỉ, dùng địa chỉ hợp lệ có đầy đủ trường theo contract.

### 13.2. Dữ liệu biên

Dữ liệu biên kiểm tra giới hạn và toán tử. Nếu số lượng cho phép từ 1 đến 99, chọn các giá trị 0, 1, 2, 98, 99 và 100 theo mục tiêu.

### 13.3. Dữ liệu phân biệt

Chọn dữ liệu sao cho cách triển khai sai và đúng cho kết quả khác nhau.

Ví dụ, nếu mục tiêu là kiểm tra phí giao hàng không bị giảm, dùng phí giao dương. Nếu phí giao bằng 0, công thức đúng và công thức sai có thể trả cùng kết quả, khiến test không phát hiện defect.

### 13.4. Dữ liệu trạng thái và quyền

Với test phân quyền, dữ liệu phải có ít nhất hai chủ thể và tài nguyên phân biệt. Với state transition, trạng thái ban đầu phải được xác minh. Với retry/idempotency, cần một key ổn định và có cách quan sát số giao dịch logic.

### 13.5. Bảo vệ dữ liệu

- Dùng tài khoản thử và dữ liệu tổng hợp/ẩn danh.
- Không ghi password, token hoặc secret vào test case/report.
- Không dùng thẻ hoặc giao dịch thật ngoài môi trường và chính sách được phép.
- Dọn dữ liệu theo quy trình, giữ lại bằng chứng cần điều tra.

## 14. Test case thủ công và test case tự động

Một test case có thể được thực hiện thủ công hoặc tự động. Mục tiêu và oracle vẫn phải rõ dù cách chạy khác nhau.

### 14.1. Khi phù hợp với kiểm thử thủ công

- Cần quan sát usability, cách hiểu và phản hồi của người dùng.
- Chức năng mới còn nhiều điều chưa biết.
- Test exploratory cần người kiểm thử điều chỉnh hướng đi.
- Môi trường/dữ liệu chưa ổn định để tự động hóa đáng tin.
- Kết quả cần chuyên gia đánh giá theo tiêu chí định tính.

### 14.2. Khi phù hợp với tự động hóa

- Test lặp thường xuyên trong CI/CD.
- Expected result rõ và có thể assert.
- Dữ liệu/môi trường có thể thiết lập và reset.
- Hành vi ổn định, có giá trị hồi quy cao.
- Chi phí tự động hóa và bảo trì thấp hơn lợi ích dài hạn.

### 14.3. Không phải test case nào cũng cần script

Một test case có thể được lưu ở dạng mô tả và thực hiện thủ công. Nếu tự động hóa, script là cách thực thi test case, không phải bản thân mục tiêu kiểm chứng.

Ví dụ:

~~~python
def test_locked_account_cannot_create_session(client, locked_account):
    response = client.post(
        "/api/login",
        json={
            "username": locked_account.username,
            "password": locked_account.test_password,
        },
    )

    assert response.status_code == 403
    assert "access_token" not in response.json()
    assert not session_exists_for(locked_account.id)
~~~

Đây là ví dụ minh họa; status code và contract thực tế phải theo đặc tả của hệ thống. Fixture locked_account cần tạo trạng thái LOCKED và mật khẩu thử an toàn; assertion cuối cần dùng điểm quan sát đáng tin cậy.

## 15. Truy vết test case và tổ chức bộ kiểm

Test case cần được liên kết với lý do tồn tại và phạm vi được bảo vệ.

### 15.1. Truy vết hai chiều

Ví dụ ma trận:

| Requirement/Risk | Test ID | Mục tiêu | Execution |
|---|---|---|---|
| REQ-AUTH-01 | TC-AUTH-001 | Tài khoản ACTIVE đăng nhập thành công | Chưa chạy |
| REQ-AUTH-07 | TC-AUTH-007 | Tài khoản LOCKED không tạo session | Chưa chạy |
| RISK-AUTH-03 | TC-AUTH-009 | Khách A không xem được tài nguyên của B | Chưa chạy |

**Truy vết xuôi:** từ yêu cầu/rủi ro tìm được test case tương ứng. **Truy vết ngược:** từ test case biết nó bảo vệ yêu cầu/rủi ro nào.

Một requirement có test link chưa có nghĩa là đã được kiểm chứng. Cần biết test đã chạy trên build nào, kết quả gì và điều kiện có hợp lệ không.

### 15.2. Thuộc tính quản lý test case

Có thể tổ chức và lọc test case theo:

- Module/feature.
- Test level: component, integration, system, acceptance.
- Test type: functional, performance, security, usability...
- Priority/risk.
- Manual/automated.
- Smoke, sanity, regression, critical.
- Owner, status và thời gian chạy dự kiến.
- Requirement, defect hoặc release liên quan.

Tag nên phản ánh mục tiêu thực tế. Không gắn smoke cho mọi test chỉ vì muốn chạy chúng ở pipeline đầu tiên.

### 15.3. Phân biệt trạng thái test case và trạng thái execution

**Trạng thái đặc tả test case** có thể là Draft, In Review, Approved, Deprecated. **Trạng thái một lần thực thi** có thể là PASS, FAIL, BLOCKED, NOT RUN hoặc INCONCLUSIVE.

Không nên đổi trạng thái đặc tả sang “PASS” sau khi chạy. Test case có thể Approved nhưng lần chạy hiện tại FAIL; hoặc một test case vẫn hợp lệ nhưng chưa được chạy ở build mới.

## 16. Review chất lượng test case

Trước khi đưa test case vào suite, hãy review theo các tiêu chí:

| Tiêu chí | Câu hỏi |
|---|---|
| Mục tiêu | Có nói rõ điều cần chứng minh không? |
| Căn cứ | Có requirement/risk/test basis và phiên bản không? |
| Phạm vi | Có một mục tiêu chính và ranh giới hợp lý không? |
| Tiền điều kiện | Có thể thiết lập và xác minh trạng thái ban đầu không? |
| Dữ liệu | Có cụ thể, an toàn, đại diện và phân biệt được hành vi không? |
| Bước | Người khác có thể thực hiện mà không phải đoán không? |
| Expected | Có giá trị/trạng thái/tolerance rõ và oracle đáng tin không? |
| Quan sát | Có đủ điểm kiểm tra để xác định kết quả không? |
| Hậu điều kiện | Có mô tả tác động phụ và cleanup không? |
| Lặp lại | Có phụ thuộc timing, random hoặc dữ liệu dùng chung không? |
| Chẩn đoán | Khi fail có thể xác định bước và sai lệch không? |
| Bảo trì | Khi yêu cầu thay đổi có biết test nào cần cập nhật không? |

### 16.1. Dấu hiệu test case cần viết lại

- Tên không nói được mục tiêu.
- Expected dùng từ “đúng”, “bình thường”, “như mong đợi” mà không giải thích.
- Thiếu tiền điều kiện hoặc dữ liệu cụ thể.
- Một test chứa nhiều mục tiêu độc lập.
- Test phụ thuộc test khác nhưng không khai báo.
- Expected sao chép actual hoặc logic của sản phẩm.
- Không có requirement/risk link.
- Bằng chứng không đủ để tái hiện.
- Assertion kiểm tra chi tiết không được đặc tả và thường thay đổi.

### 16.2. Review không đồng nghĩa phải làm test dài hơn

Mục tiêu là đủ thông tin để thực hiện và đánh giá, không phải ghi mọi thao tác chuột hoặc mọi chi tiết kỹ thuật. Với người có kinh nghiệm, một ca API có thể ngắn nếu contract, fixture và helper đã được định nghĩa rõ. Với người dùng nghiệp vụ, cần mô tả bước gần ngôn ngữ tác vụ hơn.

## 17. Bảo trì test case khi sản phẩm thay đổi

Test case cần được cập nhật khi test basis, giao diện, dữ liệu, contract hoặc rủi ro thay đổi.

### 17.1. Khi nào cần cập nhật?

- Yêu cầu/acceptance criteria thay đổi.
- API hoặc schema thay đổi.
- Vai trò, quyền hoặc trạng thái nghiệp vụ thay đổi.
- UI thay đổi làm bước thực hiện không còn đúng.
- Defect/incident cho thấy test chưa đủ sức phát hiện.
- Môi trường, nền tảng hoặc phụ thuộc thay đổi.
- Expected/oracle không còn đúng phiên bản.
- Test bị flaky hoặc khó tái lập.

### 17.2. Các quyết định bảo trì

| Quyết định | Khi dùng |
|---|---|
| Keep | Mục tiêu và căn cứ vẫn đúng, test ổn định |
| Update | Mục tiêu còn đúng nhưng dữ liệu, bước, expected hoặc môi trường đổi |
| Add | Có yêu cầu/rủi ro/nhánh mới chưa được kiểm tra |
| Split | Ca đang chứa nhiều mục tiêu độc lập |
| Merge | Các ca trùng mục tiêu và không tạo giá trị bao phủ khác biệt |
| Retire | Chức năng hoặc yêu cầu không còn hiệu lực, test không còn giá trị |
| Quarantine | Test flaky đang được điều tra, có owner và hạn xử lý |

Không xóa test chỉ vì nó fail sau một thay đổi. Trước tiên xác minh expected và test basis, rồi phân loại đó là defect sản phẩm, test lỗi thời, script lỗi hay môi trường không hợp lệ.

### 17.3. Ví dụ khi quy tắc thay đổi

Yêu cầu cũ: tài khoản bị khóa sau 5 lần đăng nhập sai. Yêu cầu mới: ngưỡng khóa thay đổi theo chính sách bảo mật và loại tài khoản.

Các việc cần làm:

1. Xác nhận quy tắc mới và các nhóm tài khoản.
2. Cập nhật test basis và expected.
3. Rà soát test cho lần sai thứ N-1, N và N+1.
4. Kiểm tra trạng thái khóa, thông báo và cách mở khóa.
5. Cập nhật fixture và test automation.
6. Chạy confirmation/regression phù hợp và lưu execution riêng.

Không chỉ đổi con số trong một test mà bỏ qua các test về trạng thái, thông báo, audit và quyền.

## 18. Bài tập thực hành

### Bài 1 – Viết mục tiêu rõ ràng

Viết lại mục tiêu “Kiểm tra chức năng đặt vé” thành ba mục tiêu kiểm chứng riêng.

**Gợi ý:** xác minh khách giữ được ghế còn trống; xác minh chỉ một booking xác nhận được cùng ghế/chuyến; xác minh thanh toán thành công tạo đúng một vé cho đúng khách.

### Bài 2 – Phân biệt scenario và test case

“Người dùng thay đổi mật khẩu” là scenario hay test case? Hãy nêu thông tin cần thêm để tạo một test case cho trường hợp mật khẩu hiện tại sai.

**Gợi ý:** Đây là scenario ở mức tổng quát. Cần trạng thái tài khoản, phiên, dữ liệu mật khẩu hiện tại sai, mật khẩu mới thỏa chính sách, bước gửi yêu cầu và expected: từ chối, credential không thay đổi, thông báo theo contract.

### Bài 3 – Đánh giá ranh giới

Một test case có mục tiêu “thanh toán thành công” nhưng chứa cả hoàn tiền, cập nhật email và đổi mật khẩu. Nên xử lý thế nào?

**Đáp án:** Tách các mục tiêu độc lập thành test case riêng; có thể giữ một E2E scenario mua hàng để kiểm tra hành trình tổng thể nếu đó là mục tiêu riêng.

### Bài 4 – Tìm expected mơ hồ

Test ghi expected “hệ thống xử lý đúng khi tài khoản bị khóa”. Hãy viết expected cụ thể hơn.

**Gợi ý:** API trả lỗi theo contract; không cấp access/refresh token; không tạo session; tài khoản vẫn LOCKED; response không tiết lộ credential. Mã lỗi chính xác phải lấy từ contract được duyệt.

### Bài 5 – Chọn dữ liệu phân biệt

Mục tiêu là kiểm tra phí giao hàng không bị giảm theo mã SAVE10. Vì sao nên chọn phí giao dương thay vì bằng 0?

**Đáp án:** Khi phí bằng 0, công thức đúng (chỉ giảm tiền hàng) và công thức sai (giảm tiền hàng cộng phí) có thể cho cùng kết quả. Phí dương giúp phân biệt hai cách triển khai.

### Bài 6 – Độc lập và lặp lại

Test hủy đơn chỉ chạy được sau test tạo đơn. Hãy nêu hai cách tổ chức để giảm phụ thuộc ngoài ý muốn.

**Gợi ý:** Test hủy tự tạo fixture đơn hàng ở trạng thái cần thiết; hoặc khai báo rõ một scenario nhiều bước được thực thi như một đơn vị với setup và cleanup được kiểm soát.

### Bài 7 – Phân biệt test case và execution

Một test case Approved đã PASS trên build 2.5.0 nhưng FAIL trên build 2.5.1. Có nên tạo test case mới không?

**Đáp án:** Không nhất thiết. Giữ cùng test case nếu mục tiêu và test basis không đổi; tạo execution record riêng cho build 2.5.1, ghi actual, evidence và defect nếu sai lệch thuộc sản phẩm.

### Bài 8 – Review một test case

Test:

> Mở trang tài khoản, kiểm tra thông tin đúng.

Hãy chỉ ra ít nhất năm thông tin cần bổ sung.

**Gợi ý:** tài khoản/role, trạng thái ban đầu, trường dữ liệu cụ thể, nguồn expected, bước thao tác, build/môi trường, quyền truy cập, actual/evidence và mục tiêu chính (ví dụ hiển thị đúng email đã xác minh).

## 19. Checklist tạo một test case có mục tiêu rõ ràng

- [ ] Tên test mô tả hành vi hoặc thuộc tính cần kiểm chứng.
- [ ] Mục tiêu chính có thể diễn đạt bằng một câu cụ thể.
- [ ] Có requirement/risk/test basis và phiên bản áp dụng.
- [ ] Phạm vi và các assertion liên quan đến cùng mục tiêu.
- [ ] Tiền điều kiện có thể thiết lập và xác minh.
- [ ] Dữ liệu cụ thể, an toàn và đủ phân biệt hành vi.
- [ ] Các bước thực hiện rõ ràng, không dựa vào giả định ẩn.
- [ ] Expected result có giá trị/trạng thái/tolerance và oracle đáng tin.
- [ ] Có điểm quan sát cho kết quả và side effect quan trọng.
- [ ] Hậu điều kiện và cleanup được mô tả khi cần.
- [ ] Có thể chạy độc lập hoặc dependency được khai báo rõ.
- [ ] Có thể lặp lại trong điều kiện tương đương.
- [ ] Có bằng chứng để chẩn đoán khi fail.
- [ ] Có owner/tag và cách quản lý execution phù hợp.
- [ ] Đã review độ rõ ràng, tính tập trung, truy vết và khả năng bảo trì.

## 20. Ghi nhớ

**Ca kiểm thử là một phép kiểm chứng có mục tiêu rõ ràng.** Nó xác định điều cần chứng minh, điều kiện ban đầu, dữ liệu, hành động, kết quả mong đợi và bằng chứng. Test case không phải chỉ là một danh sách thao tác, một scenario tổng quát hay một lần chạy cụ thể.

Một test case chất lượng cần rõ ràng, có căn cứ, tập trung, độc lập, lặp lại được, quan sát được, có thể chẩn đoán và truy vết. Một mục tiêu chính có thể cần nhiều assertion liên quan; nếu ca chứa nhiều mục tiêu độc lập, hãy cân nhắc tách để dễ hiểu và dễ bảo trì.

Hãy viết expected từ test oracle đáng tin, chọn dữ liệu có khả năng phân biệt hành vi đúng/sai và giữ riêng đặc tả test case với lịch sử execution. Khi sản phẩm thay đổi, rà soát test basis, dữ liệu, bước, expected và rủi ro để quyết định giữ, sửa, bổ sung, tách, hợp nhất hoặc retire. Bộ test có giá trị là bộ kiểm chứng đúng mục tiêu và tạo bằng chứng có thể giải thích.
