# Thủ tục kiểm thử, kịch bản và bộ kiểm thử

Một ca kiểm thử mô tả điều cần kiểm tra, nhưng để thực hiện nhất quán trong một nhóm, người kiểm thử còn cần biết chuẩn bị gì, thao tác theo thứ tự nào, quan sát kết quả ở đâu và tổ chức các ca thành nhóm ra sao. Một kịch bản kiểm thử giúp mô tả tình huống hoặc mục tiêu ở mức nghiệp vụ; thủ tục kiểm thử hướng dẫn cách thực hiện; bộ kiểm thử tập hợp những ca có quan hệ hoặc mục đích chung. Khi phân biệt và kết nối đúng các thành phần này, nhóm có thể kiểm thử lặp lại, chia sẻ công việc, tự động hóa và báo cáo phạm vi rõ ràng.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách mô tả kịch bản, xây dựng thủ tục thực thi và tổ chức các ca kiểm thử thành bộ có thể quản lý, tái sử dụng và duy trì.

Sau bài học, người học có thể:

- Phân biệt test scenario, test condition, test case, test procedure, test script và test suite.
- Chọn mức chi tiết phù hợp khi mô tả tình huống, ca kiểm thử và các bước thực hiện.
- Viết thủ tục kiểm thử có tiền điều kiện, dữ liệu, bước thao tác, kết quả mong đợi và điều kiện kết thúc rõ ràng.
- Tổ chức test suite theo mục tiêu, cấp độ, loại kiểm thử, rủi ro hoặc phạm vi thay đổi.
- Quản lý phụ thuộc, thứ tự chạy, thiết lập và dọn dẹp dữ liệu để các ca độc lập và có thể tái lập.
- Chọn ca cho smoke test, regression suite và các đợt kiểm thử theo tác động thay đổi.
- Kết hợp thủ công, tự động hóa, dữ liệu tham số hóa và test script phù hợp.
- Bảo trì testware, truy vết yêu cầu, ghi nhận kết quả và cải thiện chất lượng bộ kiểm thử.

## 1. Từ yêu cầu đến cách thực hiện kiểm thử

Một yêu cầu thường mô tả khả năng hoặc quy tắc mà sản phẩm phải đáp ứng. Người kiểm thử phân tích yêu cầu để xác định các điều kiện cần kiểm tra, sau đó thiết kế ca kiểm thử và chuẩn bị cách thực hiện. Những thành phần này liên kết với nhau nhưng không thay thế nhau.

Ví dụ, yêu cầu “học viên đủ điều kiện có thể đăng ký khóa học còn chỗ” có thể được triển khai thành:

1. **Kịch bản (test scenario):** học viên đăng ký thành công khi đủ điều kiện và khóa học còn chỗ.
2. **Điều kiện kiểm thử (test condition):** tài khoản hoạt động, đã hoàn thành tiên quyết, khóa học đang mở và còn sức chứa.
3. **Ca kiểm thử (test case):** học viên A có đủ tiên quyết; khóa học K còn một chỗ; gửi yêu cầu đăng ký; mong đợi một lượt đăng ký được xác nhận và số chỗ giảm một.
4. **Thủ tục kiểm thử (test procedure):** hướng dẫn tạo dữ liệu, đăng nhập bằng A, mở khóa học K, gửi yêu cầu, kiểm tra phản hồi và xác minh trạng thái dữ liệu.
5. **Test script:** mã hoặc chuỗi thao tác được công cụ thực thi để thực hiện thủ tục hoặc một phần thủ tục.
6. **Bộ kiểm thử (test suite):** tập hợp ca kiểm thử liên quan đến đăng ký, chẳng hạn thành công, thiếu tiên quyết, hết chỗ, gửi lại và tranh chỗ cuối.

Chuỗi này giúp đi từ nhu cầu đến bằng chứng. Một kịch bản có thể sinh ra nhiều ca; một ca có thể được thực hiện bằng một thủ tục thủ công hoặc script tự động; nhiều ca có thể được nhóm vào một hoặc nhiều suite tùy mục tiêu.

## 2. Phân biệt các khái niệm chính

Thuật ngữ có thể được định nghĩa hơi khác giữa tiêu chuẩn, công cụ hoặc tổ chức. Vì vậy, nhóm nên thống nhất cách dùng trong dự án. Bảng sau đưa ra cách phân biệt thực dụng.

| Thành phần | Mục đích | Mức chi tiết | Ví dụ |
| --- | --- | --- | --- |
| **Test scenario – Kịch bản kiểm thử** | Mô tả tình huống, luồng hoặc mục tiêu cần đánh giá. | Thường ở mức cao, tập trung vào hành vi hoặc mục tiêu. | Học viên đăng ký khóa học còn chỗ. |
| **Test condition – Điều kiện kiểm thử** | Một khía cạnh có thể kiểm tra được của test basis. | Có thể là một quy tắc, trạng thái, điều kiện hoặc rủi ro. | Hệ thống từ chối khi học viên chưa hoàn thành tiên quyết. |
| **Test case – Ca kiểm thử** | Xác định đầu vào, tiền điều kiện, hành động hoặc bước chính và kết quả mong đợi. | Đủ cụ thể để xác định điều gì được kiểm tra và Pass/Fail dựa trên đâu. | Với học viên A chưa đủ tiên quyết, gửi yêu cầu và mong đợi bị từ chối, không giữ chỗ. |
| **Test procedure – Thủ tục kiểm thử** | Mô tả trình tự thực hiện một hoặc nhiều ca, gồm chuẩn bị, bước chạy và dọn dẹp. | Chi tiết vận hành, có thể do người hoặc công cụ thực hiện. | Tạo tài khoản, cấu hình khóa học, đăng nhập, gửi request, kiểm tra dữ liệu và reset. |
| **Test script – Kịch bản lệnh kiểm thử** | Chỉ dẫn hoặc mã thực thi các thao tác kiểm thử. | Có thể là script tự động hoặc chuỗi thao tác thủ công được ghi lại. | Mã API test tạo khóa học, gửi request và xác minh response. |
| **Test suite – Bộ kiểm thử** | Tập hợp các ca kiểm thử được quản lý hoặc thực thi cùng nhau vì một mục đích. | Cấp nhóm, có phạm vi, tiêu chí chọn và cách chạy. | Bộ hồi quy chức năng đăng ký khóa học. |

### 2.1. Kịch bản không phải lúc nào cũng là một ca kiểm thử

Kịch bản thường mô tả một luồng hoặc tình huống ở mức tổng quát. Để kiểm tra đầy đủ, kịch bản có thể cần nhiều ca với dữ liệu và kết quả khác nhau.

Ví dụ kịch bản “học viên đăng ký khóa học” có thể bao gồm:

- Đăng ký thành công khi đủ điều kiện và còn chỗ.
- Bị từ chối khi chưa đủ tiên quyết.
- Bị từ chối khi khóa học đã đóng đăng ký.
- Bị từ chối khi hết chỗ.
- Gửi lại cùng yêu cầu mà không tạo bản ghi trùng.
- Hai học viên tranh chỗ cuối.

Nếu chỉ có một test case thành công, nhóm chưa kiểm tra hết các điều kiện và ngoại lệ của kịch bản. Kịch bản giúp định hướng phạm vi; ca kiểm thử cụ thể hóa các trường hợp cần xác minh.

### 2.2. Ca kiểm thử không nhất thiết chứa toàn bộ hướng dẫn thao tác

Một ca kiểm thử có thể mô tả dữ liệu, tiền điều kiện và kết quả mong đợi mà không lặp lại hướng dẫn tạo môi trường dài. Thủ tục kiểm thử có thể tham chiếu các bước dùng chung, fixture hoặc hướng dẫn chuẩn bị dữ liệu.

Ví dụ, nhiều ca cùng cần một tài khoản học viên đang hoạt động. Thay vì viết lại toàn bộ quy trình tạo tài khoản trong từng ca, nhóm có thể dùng fixture `active_student` và mô tả cách fixture được tạo, kiểm tra và làm sạch trong thủ tục chung.

Tách phần mô tả điều cần kiểm tra khỏi phần hướng dẫn thực hiện giúp test case dễ đọc, còn thủ tục dễ tái sử dụng. Tuy nhiên, mọi phụ thuộc phải được liên kết rõ để người chạy không phải đoán.

### 2.3. Test procedure và test script

Thủ tục là cách tổ chức công việc thực hiện. Test script là một dạng biểu diễn có thể thực thi hoặc hướng dẫn thao tác. Thủ tục có thể bao gồm nhiều script, thao tác thủ công và bước xác minh; một script có thể hỗ trợ một bước trong thủ tục.

Ví dụ, thủ tục kiểm tra đăng ký có thể yêu cầu:

1. Chạy script tạo dữ liệu.
2. Đăng nhập bằng tài khoản thử nghiệm.
3. Gửi request đăng ký bằng API test script.
4. Truy vấn trạng thái qua công cụ quản trị hoặc assertion tự động.
5. Lưu kết quả và dọn dữ liệu.

Như vậy, không nên đồng nhất thủ tục với một file mã duy nhất.

## 3. Xác định kịch bản kiểm thử từ yêu cầu

Kịch bản tốt bắt đầu từ test basis rõ ràng. Test basis có thể là yêu cầu, user story, tiêu chí chấp nhận, quy tắc nghiệp vụ, thiết kế, hợp đồng API, mô hình trạng thái hoặc rủi ro đã nhận diện.

### 3.1. Tìm hành vi và điều kiện quan trọng

Khi đọc yêu cầu, hãy hỏi:

- Ai là tác nhân và họ muốn hoàn thành mục tiêu gì?
- Điều kiện nào phải đúng trước khi thao tác?
- Hành động hoặc sự kiện nào kích hoạt xử lý?
- Kết quả nào phải quan sát được?
- Những điều kiện nào làm hệ thống từ chối hoặc chuyển sang nhánh khác?
- Có ranh giới số, thời gian, quyền hoặc trạng thái nào không?
- Thành phần hoặc hệ thống phụ thuộc nào có thể ảnh hưởng?
- Hậu quả nào nghiêm trọng nếu hành vi sai?

Từ câu trả lời, xác định test condition. Một yêu cầu lớn có thể có nhiều điều kiện kiểm thử, còn một điều kiện có thể được kiểm tra bởi nhiều ca.

### 3.2. Bao gồm trường hợp thành công, thất bại và biên

Đừng chỉ viết kịch bản happy path. Tùy rủi ro, cần xem xét:

- Trường hợp thông thường và phổ biến.
- Điều kiện không hợp lệ hoặc thiếu.
- Giá trị biên ngay trước, đúng tại và ngay sau ranh giới.
- Trạng thái trước và sau thao tác.
- Thao tác lặp, gửi lại và hủy.
- Quyền của tác nhân khác nhau.
- Tích hợp lỗi, timeout hoặc phụ thuộc không sẵn sàng.
- Đồng thời và tranh chấp tài nguyên.
- Dữ liệu lớn, rỗng, Unicode hoặc giá trị đặc biệt.

Không phải mọi kịch bản đều cần tất cả nhóm. Hãy chọn theo yêu cầu và mức rủi ro, đồng thời ghi lý do khi loại trừ tình huống quan trọng.

### 3.3. Viết kịch bản ở mức phù hợp

Một kịch bản có thể được viết bằng câu ngắn hoặc dạng Given–When–Then. Ví dụ:

```gherkin
Feature: Đăng ký khóa học

Scenario: Học viên đủ điều kiện đăng ký khóa học còn chỗ
  Given tài khoản học viên đang hoạt động
    And học viên đã hoàn thành các học phần tiên quyết
    And khóa học đang mở đăng ký và còn chỗ
  When học viên gửi yêu cầu đăng ký
  Then hệ thống xác nhận một lượt đăng ký
    And số chỗ còn lại giảm đúng một
```

Scenario nêu mục tiêu và điều kiện ở mức có thể hiểu chung. Test case cụ thể có thể bổ sung mã tài khoản, mã khóa học, số chỗ ban đầu, dữ liệu tiên quyết, bước gọi API và cách xác minh bản ghi.

### 3.4. Đặt tên kịch bản có ý nghĩa

Tên nên thể hiện hành vi và điều kiện phân biệt. Ví dụ:

- `Đăng ký thành công khi đủ điều kiện và còn chỗ`.
- `Từ chối đăng ký khi khóa học đã hết chỗ`.
- `Không tạo đăng ký trùng khi gửi lại cùng yêu cầu`.
- `Chỉ một học viên được nhận chỗ cuối khi có hai yêu cầu đồng thời`.

Tránh tên chung như `Test đăng ký 1`, `Case 02` hoặc `Kiểm tra chức năng`. ID có thể ngắn và ổn định, nhưng tiêu đề nên giúp người đọc hiểu mục tiêu mà không cần mở chi tiết.

## 4. Thiết kế một ca kiểm thử rõ ràng

Một test case cần cung cấp đủ thông tin để người khác xác định điều kiện kiểm tra và kết quả mong đợi. Cấu trúc có thể thay đổi theo công cụ, nhưng các thành phần cốt lõi thường gồm:

| Trường | Nội dung cần ghi |
| --- | --- |
| ID | Định danh duy nhất và ổn định. |
| Tên/mục tiêu | Hành vi hoặc điều kiện được kiểm tra. |
| Tham chiếu | Yêu cầu, tiêu chí chấp nhận, quy tắc, defect hoặc rủi ro liên quan. |
| Mức ưu tiên/rủi ro | Mức độ quan trọng và lý do. |
| Tiền điều kiện | Trạng thái cần có trước khi thực hiện. |
| Dữ liệu | Giá trị đầu vào và dữ liệu liên quan. |
| Bước hoặc hành động | Những thao tác cần thực hiện. |
| Kết quả mong đợi | Kết quả quan sát được cho từng điểm kiểm tra quan trọng. |
| Môi trường | Phiên bản, cấu hình hoặc nền tảng cần thiết nếu có. |
| Hậu điều kiện/dọn dẹp | Trạng thái cần khôi phục hoặc tác động cần xử lý. |
| Nhãn phân loại | Cấp độ, loại, component, nền tảng hoặc nhóm suite. |

### 4.1. Viết kết quả mong đợi có thể kiểm chứng

Kết quả mong đợi không nên chỉ là “hoạt động đúng”, “hiển thị tốt” hoặc “không có lỗi”. Hãy mô tả điều quan sát được:

| Cách viết yếu | Cách viết rõ hơn |
| --- | --- |
| Đăng ký thành công. | Response thể hiện trạng thái `CONFIRMED`; có đúng một bản ghi cho cặp học viên/khóa học; số chỗ giảm một. |
| Hệ thống báo lỗi. | Request bị từ chối theo mã lỗi đã thống nhất; không tạo đăng ký xác nhận và không giảm số chỗ. |
| Trang tải nhanh. | p95 thời gian phản hồi của API trong hồ sơ tải và môi trường đã duyệt không vượt ngưỡng quy định. |
| Người khác không xem được dữ liệu. | Tài khoản không có quyền nhận phản hồi từ chối và không đọc được các trường dữ liệu được bảo vệ qua API. |

Kết quả mong đợi cần dựa trên test oracle như yêu cầu đã duyệt, quy tắc nghiệp vụ, hợp đồng API, bất biến dữ liệu hoặc ngưỡng chất lượng. Nếu oracle chưa rõ, ghi câu hỏi mở thay vì tự đặt kết quả.

### 4.2. Một ca kiểm thử nên có phạm vi vừa đủ

Nếu một test case kiểm tra quá nhiều hành vi độc lập, khi Fail sẽ khó xác định nguyên nhân và khó tái sử dụng. Nếu chia quá nhỏ, nhóm có thể tạo nhiều ca trùng lặp và tốn công quản lý.

Một nguyên tắc thực dụng là mỗi ca nên có một mục tiêu chính và một kết quả kết luận rõ. Có thể có nhiều assertion hỗ trợ cùng một bất biến, ví dụ response, bản ghi và số chỗ sau đăng ký. Nhưng nếu ca đồng thời kiểm tra đăng ký, hủy, hoàn tiền và gửi email, hãy cân nhắc tách thành các ca riêng hoặc một kịch bản đầu cuối có các checkpoint rõ ràng.

### 4.3. Dùng tham số hóa khi các ca chỉ khác dữ liệu

Khi nhiều trường hợp có cùng bước và khác giá trị đầu vào, có thể dùng bảng dữ liệu hoặc Scenario Outline.

```gherkin
Scenario Outline: Từ chối đăng ký khi điều kiện không đạt
  Given học viên có trạng thái "<trang_thai_tien_quyet>"
    And khóa học đang mở đăng ký và còn chỗ
  When học viên gửi yêu cầu đăng ký
  Then hệ thống trả kết quả "<ket_qua>"

Examples:
  | trang_thai_tien_quyet | ket_qua       |
  | CHUA_HOAN_THANH       | TU_CHOI       |
  | DANG_HOC              | TU_CHOI       |
  | DA_HOAN_THANH         | CHAP_NHAN     |
```

Ví dụ này chỉ hợp lệ nếu chính sách nghiệp vụ xác định các trạng thái như trên. Tham số hóa giúp giảm lặp, nhưng mỗi dòng dữ liệu vẫn cần có ý nghĩa rõ và kết quả mong đợi được xác nhận.

## 5. Viết thủ tục kiểm thử

Thủ tục kiểm thử mô tả cách chuẩn bị, thực hiện, quan sát và kết thúc một hoạt động. Thủ tục tốt giúp nhiều người thực hiện nhất quán, giảm phụ thuộc vào trí nhớ và hỗ trợ tự động hóa.

### 5.1. Thành phần của một thủ tục

Một thủ tục có thể gồm:

1. **Mục đích và phạm vi:** ca hoặc nhóm ca nào được thực hiện, vì sao.
2. **Vai trò và quyền:** ai thực hiện, tài khoản nào cần dùng.
3. **Môi trường:** build, URL/endpoint, thiết bị, cấu hình và dịch vụ phụ thuộc.
4. **Tiền điều kiện:** trạng thái hệ thống trước khi chạy.
5. **Chuẩn bị dữ liệu:** cách tạo, xác minh và định danh dữ liệu.
6. **Các bước thực hiện:** hành động theo thứ tự, gồm điểm kiểm tra.
7. **Kết quả mong đợi:** kết quả của từng checkpoint và kết quả cuối.
8. **Xử lý sai lệch:** cách lưu bằng chứng, dừng hoặc tiếp tục khi có failure.
9. **Hậu điều kiện và dọn dẹp:** cách khôi phục dữ liệu, đóng phiên và giải phóng tài nguyên.
10. **Liên kết:** test case, test script, defect và tài liệu liên quan.

Không phải thủ tục nào cũng cần nhiều trang. Một thủ tục cho unit test có thể rất ngắn; thủ tục kiểm thử tích hợp nhiều hệ thống có thể cần cấu hình, bước phục hồi và hướng dẫn xử lý lỗi chi tiết.

### 5.2. Viết bước thực hiện rõ ràng

Mỗi bước nên:

- Dùng động từ cụ thể như tạo, đăng nhập, gửi, chọn, truy vấn, xác minh.
- Nêu đối tượng và dữ liệu cần dùng.
- Chỉ rõ nơi thực hiện khi có nhiều giao diện hoặc công cụ.
- Có kết quả mong đợi tại checkpoint quan trọng.
- Tránh từ chủ quan như “nhanh chóng”, “bình thường”, “đúng cách”.
- Tránh gộp nhiều thao tác có thể thất bại độc lập vào một bước dài.

Ví dụ bước yếu: “Tạo khóa học và đăng ký học viên”.

Ví dụ rõ hơn:

1. Tạo khóa học K với sức chứa tối đa là 1 và trạng thái mở đăng ký.
2. Tạo học viên A ở trạng thái hoạt động và ghi nhận đã hoàn thành các học phần tiên quyết của K.
3. Xác minh A chưa có bản ghi đăng ký cho K.
4. Đăng nhập bằng A và gửi yêu cầu đăng ký K.
5. Xác minh response có trạng thái `CONFIRMED`.
6. Truy vấn dữ liệu và xác minh chỉ có một bản ghi đăng ký cho A/K.
7. Xác minh số chỗ còn lại bằng 0.

### 5.3. Thiết kế bước dọn dẹp

Test có thể tạo dữ liệu, gửi thông báo, giữ chỗ hoặc thay đổi trạng thái. Nếu không dọn dẹp đúng cách, test sau có thể thất bại do side effect của test trước.

Thủ tục cần nêu:

- Dữ liệu nào được xóa, hoàn nguyên hoặc đánh dấu hết hiệu lực.
- Tài khoản hoặc token tạm có cần thu hồi không.
- Queue, cache hoặc file tạm có cần reset không.
- Có cần giữ dữ liệu khi test Fail để điều tra không.
- Cleanup có an toàn khi test bị dừng giữa chừng không.

Không nên cleanup ngay khi failure xuất hiện nếu việc đó làm mất bằng chứng. Có thể lưu trạng thái, log và snapshot trước, sau đó mới chạy bước dọn dẹp.

### 5.4. Thủ tục cho người và cho công cụ

Thủ tục thủ công cần hướng dẫn dễ theo dõi, có checkpoint và kết quả quan sát được. Thủ tục tự động cần định nghĩa fixture, cấu hình, timeout, assertion, cleanup và cách báo cáo lỗi.

Không nhất thiết phải duy trì hai bản mô tả hoàn toàn riêng. Một test case có thể là nguồn chung về mục tiêu và kết quả; thủ tục thủ công và script tự động là hai cách thực hiện được liên kết tới cùng test case.

## 6. Tổ chức bộ kiểm thử (test suite)

Test suite là tập hợp các test case được nhóm theo một mục tiêu, phạm vi hoặc cách thực thi chung. Suite giúp người kiểm thử chọn đúng nhóm ca cho một hoạt động, phân công, chạy tự động và báo cáo.

Ví dụ suite trong nền tảng đăng ký:

- `ENROLLMENT_SMOKE`: kiểm tra nhanh các luồng cốt lõi sau khi triển khai.
- `ENROLLMENT_FUNCTIONAL`: kiểm tra quy tắc đăng ký, tiên quyết, sức chứa và hủy.
- `ENROLLMENT_REGRESSION`: bảo vệ các hành vi đã hoạt động trước thay đổi.
- `ENROLLMENT_SECURITY`: kiểm tra xác thực, phân quyền và bảo vệ dữ liệu.
- `ENROLLMENT_PERFORMANCE`: kiểm tra độ trễ và thông lượng theo hồ sơ tải.
- `ENROLLMENT_ACCEPTANCE`: các kịch bản nghiệp vụ dành cho người nghiệm thu.

Một ca có thể thuộc nhiều suite. Ví dụ `TC-ENR-VALID-001` có thể nằm trong functional suite và smoke suite nếu đó là luồng quan trọng cần chạy nhanh sau triển khai.

### 6.1. Các cách nhóm suite

| Cách nhóm | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Theo cấp độ | Phân tách phạm vi kiểm thử và môi trường. | Component suite, integration suite, system suite. |
| Theo loại | Tập trung vào thuộc tính chất lượng. | Functional suite, security suite, performance suite. |
| Theo tính năng | Quản lý test theo khu vực nghiệp vụ. | Enrollment suite, payment suite, profile suite. |
| Theo rủi ro | Ưu tiên các ca có hậu quả cao. | Critical transaction suite, access-control suite. |
| Theo mục đích chạy | Hỗ trợ quyết định nhanh hoặc sâu. | Smoke suite, sanity suite, regression suite. |
| Theo nền tảng/cấu hình | Kiểm tra tổ hợp môi trường hỗ trợ. | Browser matrix suite, mobile compatibility suite. |
| Theo mốc phát hành | Tập hợp bằng chứng cho một bản phát hành. | Release candidate suite. |

Không nên tạo suite cho mọi cách phân loại nếu chúng không giúp quản lý hoặc ra quyết định. Nhãn và truy vấn động trong công cụ có thể phù hợp hơn việc sao chép cùng ca vào quá nhiều bộ tĩnh.

### 6.2. Smoke suite

Smoke suite là tập kiểm thử nhỏ, chạy nhanh để xác nhận build hoặc môi trường đủ điều kiện cho kiểm thử tiếp theo. Nó thường tập trung vào các luồng cốt lõi và lỗi chặn nghiêm trọng.

Ví dụ:

- Ứng dụng khởi động và API sức khỏe phản hồi.
- Người dùng có thể đăng nhập.
- Danh sách khóa học có thể tải.
- Một học viên đủ điều kiện có thể đăng ký khóa học thử nghiệm.
- Trạng thái giao dịch có thể được truy vấn.

Smoke suite không chứng minh sản phẩm đã được kiểm thử đầy đủ. Nó chỉ là cổng kiểm tra nhanh. Nếu smoke thất bại, nhóm có thể dừng các suite tốn kém hơn và điều tra build hoặc môi trường.

### 6.3. Sanity suite

Sanity testing thường là kiểm tra hẹp, tập trung vào một khu vực hoặc thay đổi cụ thể để xác nhận bản sửa hoặc build có vẻ hoạt động trong phạm vi liên quan. Cách dùng thuật ngữ có thể khác giữa tổ chức; hãy định nghĩa rõ trong quy trình.

Ví dụ, sau khi sửa lỗi hiển thị số chỗ còn lại, sanity suite có thể kiểm tra hiển thị, cập nhật sau đăng ký và cập nhật sau hủy. Nó không thay thế regression suite cho toàn bộ luồng đăng ký.

### 6.4. Regression suite

Regression suite tập hợp các ca giúp phát hiện tác động phụ của thay đổi. Suite nên được chọn theo phân tích tác động và rủi ro, sau đó cập nhật khi yêu cầu, kiến trúc hoặc defect thay đổi.

Không nên biến regression suite thành một danh sách tăng vô hạn. Ca trùng lặp, lỗi thời hoặc ít giá trị có thể làm thời gian chạy dài và giảm khả năng bảo trì. Hãy định kỳ xem xét độ bao phủ, thời gian, độ ổn định và giá trị phát hiện lỗi.

### 6.5. Suite thủ công và suite tự động

Suite có thể chứa các ca thủ công, tự động hoặc hỗn hợp. Một suite tự động cần có cấu hình thực thi, môi trường, fixture, timeout, cleanup và báo cáo. Suite thủ công cần hướng dẫn, quyền truy cập và cách ghi bằng chứng thống nhất.

Không nên gắn nhãn suite là “tự động” nếu chỉ một phần ca được tự động hóa. Hãy theo dõi trạng thái từng ca và phần còn thực hiện thủ công.

## 7. Xác định thứ tự và phụ thuộc trong suite

Lý tưởng nhất, các test case độc lập và có thể chạy theo bất kỳ thứ tự nào. Tuy nhiên, một số quy trình có phụ thuộc thật, chẳng hạn cần tạo dữ liệu trước khi kiểm tra cập nhật hoặc cần xác nhận một trạng thái sau bước trước.

### 7.1. Ưu tiên tính độc lập

Test độc lập giúp:

- Chạy song song mà không tranh chấp dữ liệu.
- Chạy riêng một ca khi điều tra defect.
- Tái sử dụng ca trong nhiều suite.
- Tránh kết quả phụ thuộc thứ tự hoặc trạng thái còn sót.
- Giảm thời gian phục hồi khi một test thất bại.

Mỗi ca nên tự khai báo hoặc tạo tiền điều kiện cần thiết, và dọn dẹp trạng thái do chính nó tạo ra. Nếu không thể độc lập, cần ghi rõ phụ thuộc và cách điều phối.

### 7.2. Quản lý phụ thuộc thật

Ví dụ một quy trình nhiều bước cần tạo tài khoản trước, sau đó xác minh tài khoản, rồi mới đăng ký khóa học. Có thể tổ chức thành một kịch bản đầu cuối hoặc tách thành các test độc lập dùng fixture tạo trạng thái.

Nếu suite có phụ thuộc tuần tự, hãy ghi:

- ID của ca hoặc bước tiền đề.
- Điều kiện để bước sau được chạy.
- Cách xử lý khi bước trước Fail hoặc Blocked.
- Cách khôi phục trạng thái nếu quy trình dừng giữa chừng.
- Có thể thay phụ thuộc bằng fixture hay API setup không.

Không nên dùng một test case để âm thầm tạo dữ liệu cho nhiều test khác mà không ghi nhận. Khi test đó bị bỏ qua, các ca phía sau có thể thất bại khó hiểu.

### 7.3. Sắp xếp thứ tự chạy

Khi cần ưu tiên, có thể xếp các ca theo:

1. Khả năng phát hiện lỗi chặn build.
2. Mức rủi ro và tác động nghiệp vụ.
3. Thời gian chạy và chi phí môi trường.
4. Phụ thuộc dữ liệu hoặc hệ thống.
5. Khả năng cô lập và chẩn đoán.

Smoke test thường chạy trước suite mở rộng. Các ca rủi ro cao có thể được ưu tiên trong pipeline. Tuy nhiên, thứ tự ưu tiên không được thay thế yêu cầu bao phủ; ca chạy sau vẫn cần được thực hiện theo kế hoạch hoặc có lý do loại trừ.

## 8. Chọn suite cho từng lần chạy

Không phải lần chạy nào cũng cần thực hiện toàn bộ test suite. Phạm vi được chọn nên phù hợp mục tiêu, thay đổi và rủi ro.

### 8.1. Sau mỗi commit hoặc pull request

Thường chọn các kiểm tra nhanh, ổn định và có giá trị phản hồi sớm:

- Static analysis và kiểm tra chất lượng mã.
- Unit/component tests liên quan.
- Contract hoặc integration tests trọng yếu.
- Smoke/regression suite ngắn cho vùng thay đổi.

Các test cần môi trường đặc biệt hoặc thời gian dài có thể chạy ở pipeline khác hoặc theo lịch, nhưng phải được đưa vào kế hoạch trước phát hành.

### 8.2. Sau khi triển khai môi trường kiểm thử

Chạy smoke suite để xác nhận môi trường, cấu hình và các dịch vụ cốt lõi sẵn sàng. Nếu smoke thất bại do môi trường, ghi rõ để tránh tạo nhiều defect sản phẩm sai nguyên nhân.

### 8.3. Sau khi sửa defect

Chạy ca xác nhận defect trước, sau đó chọn regression suite theo vùng tác động. Nếu defect ở cơ chế phân quyền dùng chung, phạm vi hồi quy có thể bao gồm nhiều tính năng và vai trò, không chỉ màn hình nơi lỗi được phát hiện.

### 8.4. Trước phát hành

Chạy các suite cần thiết theo rủi ro và tiêu chí phát hành, có thể gồm functional, regression, security, performance, compatibility, system integration và acceptance. Phải báo cáo ca chưa chạy, bị chặn và giới hạn bằng chứng.

### 8.5. Phân tích tác động để chọn test

Quy trình chọn suite có thể gồm:

1. Xác định file, thành phần, API, dữ liệu và cấu hình đã thay đổi.
2. Tìm các yêu cầu, test condition và test case liên quan.
3. Xem các thành phần phụ thuộc trực tiếp và gián tiếp.
4. Xem lịch sử defect và khu vực có rủi ro cao.
5. Chọn smoke, confirmation và regression phù hợp.
6. Ghi phần không chạy cùng lý do và rủi ro tồn dư.

Ma trận truy vết và nhãn trong công cụ quản lý test giúp tự động hóa việc chọn ca. Nếu tác động không rõ, mở rộng phạm vi hoặc nhờ chuyên gia kiến trúc đánh giá.

## 9. Dữ liệu, môi trường và fixture trong thủ tục

Test case tốt vẫn có thể cho kết quả không ổn định nếu dữ liệu hoặc môi trường không được quản lý. Thủ tục cần chỉ rõ cách chuẩn bị và xác minh điều kiện trước khi thực hiện.

### 9.1. Dữ liệu kiểm thử

Dữ liệu có thể được tạo thủ công, bằng script, fixture, factory hoặc snapshot. Dù chọn cách nào, cần bảo đảm:

- Có thể nhận diện và truy xuất dữ liệu của từng test run.
- Trạng thái ban đầu đúng với tiền điều kiện.
- Dữ liệu không xung đột giữa test chạy song song.
- Có thể tạo lại sau khi cleanup.
- Dữ liệu nhạy cảm được thay thế hoặc bảo vệ.
- Dữ liệu biên và dữ liệu lỗi có chủ đích, không phát sinh ngẫu nhiên ngoài kiểm soát.

Ví dụ fixture `course_with_one_seat` tạo khóa học đang mở với sức chứa còn một chỗ. Fixture `eligible_student` tạo học viên hoạt động đã hoàn thành tiên quyết. Khi dùng fixture, test case vẫn phải ghi rõ ý nghĩa và điều kiện được thiết lập.

### 9.2. Thiết lập và dọn dẹp

Setup chuẩn bị môi trường và dữ liệu; teardown hoặc cleanup khôi phục trạng thái sau test. Setup và cleanup cần đáng tin cậy ngay cả khi test Fail hoặc bị hủy giữa chừng.

Ví dụ pseudocode:

```text
beforeEach:
    student = createEligibleStudent()
    course = createCourse(remainingSeats = 1)

test:
    result = enroll(student, course)
    assert result.status == CONFIRMED
    assert countEnrollments(student, course) == 1
    assert remainingSeats(course) == 0

afterEach:
    captureFailureEvidenceIfNeeded()
    deleteTestEnrollment(student, course)
    deleteTestCourse(course)
    deactivateTestStudent(student)
```

Đây là minh họa, không phải mã có thể chạy trực tiếp. Trong hệ thống thực, cleanup phải xử lý an toàn khi một bước setup chỉ hoàn thành một phần. Nếu cần giữ dữ liệu để điều tra, thủ tục phải hỗ trợ giữ lại có kiểm soát.

### 9.3. Môi trường và cấu hình

Thủ tục nên tham chiếu môi trường theo tên hoặc cấu hình có phiên bản, không ghi bí mật trực tiếp. Các yếu tố cần lưu gồm build, endpoint, phiên bản database/schema, feature flag, trình duyệt, thiết bị, cấu hình dịch vụ phụ thuộc và quyền truy cập.

Không nên giả định mọi môi trường giống nhau. Nếu test chỉ chạy trên staging, báo cáo không nên tuyên bố đã xác nhận mọi hành vi trên production. Hãy ghi rõ khác biệt có thể ảnh hưởng kết quả.

## 10. Kết hợp thủ công và tự động hóa

Một test case có thể được thực hiện thủ công hoặc tự động. Lựa chọn phụ thuộc mục tiêu, tần suất, độ ổn định, khả năng quan sát, chi phí bảo trì và mức rủi ro.

| Trường hợp | Cách thực hiện thường phù hợp | Lý do |
| --- | --- | --- |
| Luồng khám phá mới hoặc yêu cầu đang thay đổi | Thủ công có định hướng | Người kiểm thử có thể điều chỉnh theo quan sát. |
| Quy tắc tính toán lặp lại, oracle rõ | Tự động | Chạy nhanh và so sánh nhất quán. |
| Kiểm tra API theo hợp đồng | Tự động | Dễ kiểm tra schema, status và dữ liệu. |
| Đánh giá khả năng sử dụng | Thủ công với người dùng mục tiêu | Cần quan sát hành vi và phản hồi. |
| Hồi quy nhiều lần trong pipeline | Tự động cho phần ổn định | Giảm thao tác lặp và cung cấp phản hồi sớm. |
| Kiểm thử bảo mật chuyên sâu | Kết hợp công cụ và chuyên gia | Công cụ hỗ trợ phát hiện, con người đánh giá bối cảnh. |

### 10.1. Chọn ứng viên tự động hóa

Một ca phù hợp để tự động hóa thường có:

- Mục tiêu và kết quả mong đợi rõ.
- Dữ liệu và môi trường có thể kiểm soát.
- Tần suất chạy đủ cao hoặc rủi ro đủ lớn để bù chi phí.
- Kết quả có thể quan sát bằng assertion ổn định.
- Chi phí bảo trì chấp nhận được.
- Không phụ thuộc quá nhiều vào phán đoán chủ quan.

Không nên tự động hóa chỉ vì một thao tác có thể viết bằng mã. Nếu test thường xuyên thay đổi cùng giao diện, selector không ổn định hoặc oracle chưa rõ, chi phí bảo trì có thể cao hơn giá trị.

### 10.2. Tổ chức script và thủ tục tự động

Test script nên tách cấu hình, dữ liệu và logic kiểm tra ở mức hợp lý. Tránh sao chép cùng một chuỗi thao tác vào nhiều file. Có thể dùng helper, fixture, page object, API client hoặc thư viện assertion dùng chung, nhưng không nên trừu tượng hóa quá mức khiến bước kiểm thử khó hiểu.

Mỗi lần chạy tự động cần lưu test run ID, build, môi trường, dữ liệu, trạng thái, log và artifact cần thiết. Nếu có retry, giữ kết quả của từng attempt để không che giấu flaky test.

## 11. Quản lý và bảo trì test suite

Test suite là tài sản sống. Yêu cầu, kiến trúc, dữ liệu và giao diện thay đổi theo thời gian; suite cần được xem xét để giữ tính chính xác và giá trị.

### 11.1. Quy ước định danh và nhãn

ID nên ổn định, duy nhất và không phụ thuộc quá nhiều vào tên màn hình có thể đổi. Ví dụ:

- `TC-ENR-001`: ca kiểm thử đăng ký.
- `TP-ENR-001`: thủ tục thực hiện nhóm ca đăng ký.
- `TS-ENR-SMOKE`: bộ smoke cho đăng ký.
- `TS-ENR-REG`: bộ hồi quy cho đăng ký.

Quy ước trên chỉ là ví dụ. Dự án có thể dùng ID từ công cụ quản lý test. Không tái sử dụng ID của ca đã xóa cho một mục tiêu khác vì sẽ làm đứt truy vết lịch sử.

Nhãn có thể biểu thị cấp độ, loại, rủi ro, component, nền tảng, thời gian chạy hoặc trạng thái tự động hóa. Hãy dùng tập nhãn có định nghĩa rõ và tránh tạo nhiều nhãn đồng nghĩa.

### 11.2. Truy vết và lịch sử thay đổi

Mỗi ca nên liên kết tới yêu cầu, tiêu chí, rủi ro hoặc defect liên quan. Khi yêu cầu thay đổi:

1. Xác định ca và thủ tục bị ảnh hưởng.
2. Kiểm tra kết quả mong đợi còn đúng không.
3. Cập nhật dữ liệu, script và fixture.
4. Xem xét suite chứa ca đó.
5. Chạy xác nhận và hồi quy phù hợp.
6. Lưu lịch sử thay đổi và phiên bản đã dùng cho từng test run.

Nếu không cập nhật test basis, suite có thể tiếp tục xác minh hành vi cũ và báo Pass sai ý nghĩa.

### 11.3. Phát hiện ca trùng lặp và lỗi thời

Các dấu hiệu cần xem xét:

- Nhiều ca có cùng tiền điều kiện, bước và kết quả.
- Một ca không còn tham chiếu tới yêu cầu hiện hành.
- Test luôn bị bỏ qua hoặc không còn áp dụng.
- Test thất bại do selector, dữ liệu hoặc môi trường đã lỗi thời.
- Suite chạy quá lâu nhưng ít phát hiện lỗi hoặc ít hỗ trợ quyết định.
- Nhiều test kiểm tra cùng một hành vi ở cùng phạm vi mà không có lý do rủi ro.

Không xóa test chỉ vì nó ít chạy. Có thể test bảo vệ một rủi ro hiếm nhưng nghiêm trọng. Trước khi loại bỏ, xem lịch sử defect, mức tác động và bằng chứng khác có thay thế được không.

### 11.4. Theo dõi chất lượng suite

Một số chỉ số hữu ích:

- Thời gian chạy của từng suite và từng ca.
- Tỷ lệ Pass, Fail, Blocked và Flaky.
- Tỷ lệ ca được duy trì và cập nhật sau thay đổi.
- Mức bao phủ yêu cầu và rủi ro.
- Số defect được phát hiện bởi suite và mức nghiêm trọng.
- Tỷ lệ test bị bỏ qua hoặc không còn áp dụng.
- Thời gian chẩn đoán failure và chi phí bảo trì.

Không nên dùng số lượng test làm thước đo duy nhất. Một suite nhỏ, ổn định và bao phủ rủi ro cao có thể hữu ích hơn một suite rất lớn nhưng trùng lặp và khó tin cậy.

## 12. Ví dụ hoàn chỉnh: bộ kiểm thử đăng ký khóa học

Giả sử nhóm cần kiểm tra chức năng đăng ký. Bộ kiểm thử được chia thành các kịch bản, ca, thủ tục và suite.

### 12.1. Kịch bản cấp cao

| Scenario ID | Kịch bản |
| --- | --- |
| SC-ENR-01 | Học viên đủ điều kiện đăng ký khóa học còn chỗ. |
| SC-ENR-02 | Hệ thống từ chối khi học viên chưa đủ điều kiện. |
| SC-ENR-03 | Hệ thống từ chối khi khóa học hết chỗ hoặc đóng đăng ký. |
| SC-ENR-04 | Gửi lại yêu cầu không tạo đăng ký trùng. |
| SC-ENR-05 | Hai học viên tranh một chỗ cuối. |
| SC-ENR-06 | Học viên chỉ xem được dữ liệu đăng ký thuộc quyền. |

### 12.2. Các ca kiểm thử

| Test case ID | Scenario | Dữ liệu/điều kiện chính | Kết quả mong đợi |
| --- | --- | --- | --- |
| TC-ENR-001 | SC-ENR-01 | Tài khoản hoạt động, đủ tiên quyết, còn 2 chỗ | Một đăng ký xác nhận; còn 1 chỗ. |
| TC-ENR-002 | SC-ENR-02 | Thiếu một tiên quyết | Từ chối; không giữ chỗ. |
| TC-ENR-003 | SC-ENR-03 | Số chỗ còn lại bằng 0 | Từ chối; không tạo đăng ký xác nhận. |
| TC-ENR-004 | SC-ENR-03 | Khóa học đã đóng | Từ chối theo quy tắc thời gian. |
| TC-ENR-005 | SC-ENR-04 | Cùng request ID được gửi hai lần | Chỉ một giao dịch logic. |
| TC-ENR-006 | SC-ENR-05 | Hai học viên, một chỗ | Tối đa một đăng ký được xác nhận. |
| TC-ENR-007 | SC-ENR-06 | Học viên A truy cập bản ghi của B | Từ chối và không lộ dữ liệu được bảo vệ. |

### 12.3. Thủ tục cho TC-ENR-001

**Mục tiêu:** xác minh luồng đăng ký thành công khi mọi điều kiện đạt.

**Tiền điều kiện:** môi trường test sẵn sàng; tài khoản học viên A đang hoạt động; A đã hoàn thành các tiên quyết; khóa học K đang mở và còn 2 chỗ; A chưa có đăng ký cho K.

**Các bước:**

1. Xác minh build và môi trường đúng phiên bản của đợt chạy.
2. Tạo hoặc khôi phục dữ liệu học viên A và khóa học K theo fixture đã định nghĩa.
3. Xác minh số chỗ ban đầu là 2 và chưa có bản ghi đăng ký A/K.
4. Đăng nhập bằng tài khoản A.
5. Mở khóa học K và gửi yêu cầu đăng ký.
6. Ghi lại response và test run ID.
7. Truy vấn trạng thái đăng ký và số chỗ còn lại.

**Kết quả mong đợi:** response thể hiện xác nhận; có đúng một bản ghi `CONFIRMED`; số chỗ còn lại bằng 1.

**Dọn dẹp:** lưu bằng chứng; xóa hoặc hoàn nguyên dữ liệu thử nghiệm theo chính sách; xác minh fixture đã được giải phóng.

### 12.4. Tổ chức suite

| Suite | Ca được chọn | Khi chạy |
| --- | --- | --- |
| `TS-ENR-SMOKE` | TC-ENR-001, TC-ENR-003 | Sau triển khai hoặc build mới. |
| `TS-ENR-FUNCTIONAL` | TC-ENR-001 đến TC-ENR-005 | Khi thay đổi quy tắc đăng ký. |
| `TS-ENR-CONCURRENCY` | TC-ENR-006 và các biến thể tải | Khi thay đổi sức chứa hoặc transaction. |
| `TS-ENR-SECURITY` | TC-ENR-007 và các biến thể vai trò | Khi thay đổi xác thực, phân quyền hoặc dữ liệu. |
| `TS-ENR-REGRESSION` | Các ca chức năng và ca liên quan theo phân tích tác động | Trước phát hành hoặc sau bản sửa có ảnh hưởng rộng. |

Các suite có thể chia sẻ ca. Khi một ca thay đổi, cập nhật mọi suite tham chiếu hoặc dùng nhãn động để tránh bản sao lệch nhau.

## 13. Báo cáo thực thi và xử lý lỗi trong suite

Mỗi test run cần được ghi nhận độc lập. Một ca có thể Pass ở build này và Fail ở build khác; không ghi đè kết quả lịch sử.

Các trạng thái thường dùng:

- **Pass:** kết quả thực tế phù hợp với kết quả mong đợi.
- **Fail:** có khác biệt đã được xác nhận giữa thực tế và mong đợi.
- **Blocked:** không thể thực hiện hoặc kết luận do phụ thuộc, dữ liệu hay môi trường.
- **Not run:** chưa thực hiện trong đợt này.
- **Not applicable:** không áp dụng cho phạm vi hoặc cấu hình đã xác định.
- **Inconclusive:** đã chạy nhưng bằng chứng hoặc oracle chưa đủ để kết luận.

Khi một ca Fail trong suite:

1. Lưu bằng chứng trước khi cleanup.
2. Xác minh test basis, dữ liệu, môi trường và thủ tục.
3. Tạo defect hoặc liên kết tới defect đã có.
4. Đánh giá các ca khác có thể bị ảnh hưởng.
5. Chạy xác nhận sau sửa và hồi quy phù hợp.
6. Cập nhật trạng thái suite và báo cáo rủi ro.

Không nên tự động đánh dấu suite Pass nếu test Fail nhưng bị retry đến khi thành công. Báo cáo phải giữ lịch sử từng attempt và phân loại flaky khi chưa xác định được nguyên nhân.

## 14. Những sai lầm thường gặp

- **Gộp scenario, case, procedure và suite thành một khái niệm:** khiến tài liệu khó dùng và khó truy vết.
- **Kịch bản chỉ có happy path:** bỏ qua điều kiện từ chối, biên và ngoại lệ.
- **Ca kiểm thử thiếu oracle:** người chạy không biết kết quả nào được xem là đúng.
- **Thủ tục phụ thuộc trí nhớ:** người mới không thể thực hiện nhất quán.
- **Bước kiểm thử quá dài:** khó xác định failure xuất hiện ở đâu.
- **Thiếu cleanup:** dữ liệu của ca trước làm sai kết quả ca sau.
- **Suite chứa quá nhiều ca không liên quan:** thời gian chạy tăng và báo cáo khó diễn giải.
- **Suite trùng lặp:** cùng một ca bị sao chép thành nhiều bản và dần lệch nhau.
- **Phụ thuộc thứ tự ngầm:** chạy riêng thì Pass, chạy cả suite lại Fail.
- **Tự động hóa quá sớm:** yêu cầu hoặc oracle chưa ổn định khiến script phải sửa liên tục.
- **Không cập nhật suite khi yêu cầu thay đổi:** test tiếp tục xác minh hành vi cũ.
- **Chỉ đo số lượng test:** không phản ánh mức bao phủ và rủi ro.
- **Retry che giấu failure:** dashboard xanh nhưng lịch sử có lỗi chưa điều tra.

## 15. Checklist xây dựng và duy trì testware

### Kịch bản và ca kiểm thử

- [ ] Mỗi scenario có mục tiêu hoặc luồng nghiệp vụ rõ.
- [ ] Scenario được phân rã thành các test condition và case phù hợp.
- [ ] Có trường hợp thành công, từ chối, biên và ngoại lệ theo rủi ro.
- [ ] Mỗi case có tiền điều kiện, dữ liệu, hành động và kết quả mong đợi.
- [ ] Oracle dựa trên yêu cầu hoặc quy tắc đã xác nhận.
- [ ] ID và tên giúp nhận diện, truy vết và bảo trì.

### Thủ tục và script

- [ ] Thủ tục nêu môi trường, quyền, dữ liệu và setup.
- [ ] Bước thực hiện cụ thể, có thứ tự và checkpoint.
- [ ] Kết quả quan sát được và có thể thu thập bằng chứng.
- [ ] Cleanup an toàn và xử lý được trường hợp Fail giữa chừng.
- [ ] Script được phiên bản hóa và có thể chạy lại.
- [ ] Test retry không che khuất lịch sử failure.

### Bộ kiểm thử

- [ ] Mỗi suite có mục tiêu, phạm vi và điều kiện chạy rõ.
- [ ] Ca được chọn theo rủi ro và tác động thay đổi.
- [ ] Phụ thuộc và thứ tự chạy được khai báo.
- [ ] Dữ liệu và môi trường được cô lập khi cần chạy song song.
- [ ] Ca trùng lặp hoặc lỗi thời được rà soát định kỳ.
- [ ] Kết quả, giới hạn và rủi ro chưa kiểm tra được báo cáo.
- [ ] Thay đổi yêu cầu dẫn đến cập nhật case, procedure, script và suite liên quan.

## Kết luận

Kịch bản kiểm thử mô tả tình huống hoặc mục tiêu cần đánh giá; ca kiểm thử cụ thể hóa điều kiện, dữ liệu, hành động và kết quả mong đợi; thủ tục hướng dẫn cách chuẩn bị, thực hiện và dọn dẹp; test script hỗ trợ thực thi; còn test suite tổ chức nhiều ca theo mục tiêu hoặc phạm vi chung. Khi các thành phần được đặt tên, liên kết và duy trì rõ ràng, nhóm có thể chọn đúng phạm vi cho smoke, regression và các đợt kiểm thử theo rủi ro, tái sử dụng dữ liệu và thủ tục, tự động hóa có chọn lọc, đồng thời giữ được bằng chứng đáng tin cậy qua từng lần chạy.
