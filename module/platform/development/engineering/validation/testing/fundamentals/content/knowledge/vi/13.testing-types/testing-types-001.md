# Loại kiểm thử và sự khác nhau với cấp độ kiểm thử

Khi lập kế hoạch kiểm thử, nhóm thường nghe những cụm từ như “unit test”, “system test”, “functional test”, “performance test”, “regression test” hoặc “security test”. Các cụm từ này đều mô tả hoạt động kiểm thử, nhưng chúng không trả lời cùng một câu hỏi. Một số cho biết **phạm vi phần mềm được kiểm tra**, một số nói về **mục tiêu hoặc thuộc tính cần đánh giá**, và một số mô tả **cách thiết kế test case**.

Nếu không phân biệt các khái niệm, nhóm có thể lập kế hoạch thiếu phạm vi. Ví dụ, nói “đã chạy system test” chưa cho biết nhóm đã kiểm tra chức năng, hiệu năng, bảo mật hay khả năng sử dụng. Ngược lại, nói “đã kiểm thử hiệu năng” chưa cho biết phép đo được thực hiện ở cấp thành phần, tích hợp hay toàn hệ thống.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung phân biệt loại kiểm thử với cấp độ kiểm thử, đồng thời kết nối chúng với kỹ thuật thiết kế và cách chọn phạm vi phù hợp.

Sau bài học, người học có thể:

- Giải thích cấp độ kiểm thử trả lời câu hỏi gì và loại kiểm thử trả lời câu hỏi gì.
- Nhận diện các cấp độ component, component integration, system, system integration và acceptance.
- Phân biệt các loại kiểm thử chức năng, phi chức năng, cấu trúc và liên quan đến thay đổi.
- Phân biệt loại kiểm thử với kiểm thử tĩnh/động, cách tiếp cận hộp đen/hộp trắng và kỹ thuật thiết kế test case.
- Kết hợp nhiều chiều phân loại để mô tả chính xác một hoạt động kiểm thử.
- Chọn cấp độ, loại và kỹ thuật kiểm thử theo yêu cầu, tác động thay đổi và rủi ro.
- Thiết kế ví dụ kiểm thử, xác định bằng chứng và tránh các cách hiểu sai thường gặp.

## 1. Hai câu hỏi khác nhau: kiểm tra ở đâu và kiểm tra điều gì?

Khi mô tả một hoạt động kiểm thử, hãy tách ít nhất hai câu hỏi:

1. **Cấp độ kiểm thử (test level):** kiểm tra phần mềm ở phạm vi nào, từ một thành phần nhỏ đến hệ thống hoàn chỉnh hoặc hệ thống đã tích hợp với hệ thống khác?
2. **Loại kiểm thử (test type):** kiểm tra khía cạnh nào của sản phẩm, chẳng hạn chức năng, hiệu năng, bảo mật, cấu trúc hoặc tác động của thay đổi?

Ví dụ, nhóm có thể thực hiện kiểm thử hiệu năng ở cấp thành phần bằng cách đo thời gian xử lý của một hàm hoặc truy vấn; ở cấp tích hợp bằng cách đo độ trễ khi nhiều dịch vụ phối hợp; và ở cấp hệ thống bằng cách đo trải nghiệm đầu cuối dưới tải đại diện. Cùng là loại kiểm thử hiệu năng, nhưng cấp độ và phạm vi khác nhau.

Ngược lại, tại cấp system test, nhóm có thể thực hiện kiểm thử chức năng để xác nhận luồng nghiệp vụ, kiểm thử bảo mật để đánh giá quyền truy cập, kiểm thử khả năng sử dụng để quan sát người dùng và kiểm thử hiệu năng để đo độ trễ. Cùng một cấp độ, có thể có nhiều loại kiểm thử.

### 1.1. Bảng phân biệt nhanh

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cấp độ kiểm thử** | Kiểm tra ở phạm vi nào? | Component, component integration, system, system integration, acceptance. |
| **Loại kiểm thử** | Thuộc tính hoặc mục tiêu nào cần được đánh giá? | Functional, non-functional, structural, change-related. |
| **Cách tiếp cận kiểm thử** | Dựa trên cơ sở nào để thiết kế và chọn tình huống? | Hộp đen, hộp trắng, dựa trên kinh nghiệm. |
| **Kỹ thuật kiểm thử** | Tạo test condition và test case bằng cách nào? | Phân vùng tương đương, giá trị biên, bảng quyết định, chuyển trạng thái, bao phủ nhánh. |
| **Cách thực hiện** | Kiểm tra bằng hoạt động nào? | Thủ công, tự động, review, phân tích tĩnh hoặc thực thi động. |

Các chiều này có thể kết hợp trong một hoạt động. Chẳng hạn: “kiểm thử chức năng ở cấp system, dùng kỹ thuật bảng quyết định, thực thi tự động qua giao diện API”. Mô tả này rõ hơn nhiều so với chỉ nói “đã test API”.

## 2. Các cấp độ kiểm thử

Cấp độ kiểm thử được tổ chức theo phạm vi và mức độ kết hợp của phần mềm. Tên gọi có thể khác nhau đôi chút giữa các quy trình, nhưng năm cấp độ thường gặp là component, component integration, system, system integration và acceptance.

### 2.1. Kiểm thử thành phần (component testing)

Kiểm thử thành phần tập trung vào một thành phần riêng lẻ, chẳng hạn hàm, lớp, module hoặc service được xem như một đơn vị trong kiến trúc. Mục tiêu là xác minh logic và hành vi của thành phần theo trách nhiệm của nó. Các phụ thuộc có thể được cô lập bằng stub, mock hoặc fake.

Ví dụ với nền tảng đăng ký khóa học:

- Kiểm tra hàm xác định học viên đã hoàn thành đủ học phần tiên quyết.
- Kiểm tra phép tính số chỗ còn lại.
- Kiểm tra hàm ánh xạ mã lỗi nội bộ sang kết quả nghiệp vụ.

Kiểm thử thành phần thường nhanh và dễ khoanh vùng lỗi. Tuy nhiên, nó không chứng minh các thành phần phối hợp đúng với nhau hoặc toàn bộ luồng người dùng hoạt động chính xác.

### 2.2. Kiểm thử tích hợp thành phần (component integration testing)

Cấp độ này kiểm tra tương tác giữa các thành phần bên trong một subsystem hoặc hệ thống. Trọng tâm là giao diện, hợp đồng, lời gọi, dữ liệu trao đổi, thứ tự xử lý, trạng thái và cách xử lý lỗi.

Ví dụ:

- `EnrollmentService` gọi `EligibilityPolicy` và sử dụng đúng kết quả.
- `CapacityManager` giữ chỗ và `EnrollmentRepository` lưu đăng ký theo cơ chế giao dịch.
- `EventPublisher` phát sự kiện đúng thời điểm sau khi đăng ký được xác nhận.

Một thành phần có thể vượt qua component test nhưng tương tác vẫn sai, ví dụ service truyền nhầm mã khóa học hoặc phát sự kiện thành công trước khi giao dịch được commit.

### 2.3. Kiểm thử hệ thống (system testing)

Kiểm thử hệ thống đánh giá hành vi của hệ thống hoàn chỉnh trong phạm vi xác định. Nhóm kiểm tra các luồng nghiệp vụ và đặc tính chất lượng trong môi trường đại diện.

Ví dụ:

- Học viên đăng nhập, tìm khóa học, xem điều kiện và đăng ký.
- Nhân viên đào tạo xem danh sách đăng ký và xử lý trường hợp bị từ chối.
- Hệ thống bảo vệ dữ liệu đăng ký theo quyền người dùng.
- Hệ thống đáp ứng ngưỡng thời gian phản hồi trong mô hình tải đã thống nhất.

Kiểm thử hệ thống thường dựa trên yêu cầu và hành vi quan sát được, không cần biết toàn bộ cấu trúc bên trong. Tuy nhiên, nhóm vẫn có thể sử dụng log, metric và trace để điều tra khi có failure.

### 2.4. Kiểm thử tích hợp hệ thống (system integration testing)

Kiểm thử tích hợp hệ thống tập trung vào giao tiếp giữa hệ thống đang kiểm thử với các hệ thống độc lập khác. Các vấn đề thường gặp gồm hợp đồng API, xác thực giữa hệ thống, schema dữ liệu, timeout, retry, đồng bộ và xử lý lỗi phụ thuộc.

Ví dụ:

- Nền tảng khóa học trao đổi thông tin thanh toán với cổng thanh toán.
- Dịch vụ quản lý học viên đồng bộ hồ sơ với hệ thống định danh của trường.
- Nền tảng gửi thông báo qua nhà cung cấp email bên ngoài.

Nếu một module thông báo nằm trong cùng ứng dụng, kiểm tra tương tác giữa module đó và service đăng ký có thể thuộc component integration. Nếu gửi dữ liệu sang nhà cung cấp email độc lập, phần trao đổi qua ranh giới hệ thống thuộc system integration. Phạm vi phụ thuộc vào kiến trúc và cách tổ chức sản phẩm.

### 2.5. Kiểm thử chấp nhận (acceptance testing)

Kiểm thử chấp nhận đánh giá liệu sản phẩm có đáp ứng nhu cầu, mục tiêu nghiệp vụ và điều kiện chấp nhận của bên liên quan hay không. Người dùng, chủ sở hữu sản phẩm, khách hàng hoặc đại diện vận hành có thể tham gia tùy mục tiêu.

Ví dụ:

- Nhân viên đào tạo xác nhận quy trình đăng ký hỗ trợ công việc mở lớp và quản lý danh sách.
- Đại diện nghiệp vụ xác nhận các quy tắc về tiên quyết, sức chứa và thời hạn.
- Nhóm vận hành xác nhận khả năng triển khai, sao lưu, giám sát và khôi phục theo tiêu chí vận hành.

Kiểm thử chấp nhận có thể bao gồm nhiều góc nhìn. Một số hình thức thường gặp là:

- **User acceptance testing (UAT):** người dùng hoặc đại diện nghiệp vụ xác nhận sản phẩm đáp ứng nhu cầu công việc.
- **Operational acceptance testing (OAT):** đánh giá khả năng vận hành, giám sát, sao lưu, phục hồi và hỗ trợ.
- **Contractual hoặc regulatory acceptance:** xác nhận các điều kiện hợp đồng hoặc quy định được đáp ứng.
- **Alpha testing:** thử nghiệm có kiểm soát tại tổ chức phát triển hoặc môi trường do tổ chức quản lý.
- **Beta testing:** thử nghiệm với nhóm người dùng bên ngoài hoặc trong bối cảnh sử dụng gần thực tế trước khi phát hành rộng.

Các hình thức này mô tả bối cảnh và mục tiêu nghiệm thu; cách tổ chức cụ thể phụ thuộc sản phẩm và hợp đồng.

### 2.6. So sánh các cấp độ

| Cấp độ | Phạm vi | Đối tượng thường tham gia | Ví dụ câu hỏi |
| --- | --- | --- | --- |
| Component | Một thành phần riêng | Developer, tester | Hàm tính số chỗ có trả kết quả đúng không? |
| Component integration | Tương tác giữa các thành phần nội bộ | Developer, tester | Service có giữ chỗ và lưu dữ liệu đúng thứ tự không? |
| System | Hệ thống hoàn chỉnh | Tester, QA, nhóm sản phẩm | Luồng đăng ký có hoạt động đúng từ đầu đến cuối không? |
| System integration | Giao tiếp giữa các hệ thống độc lập | Tester, nhóm tích hợp, nhà cung cấp liên quan | Cổng thanh toán có nhận và phản hồi giao dịch đúng không? |
| Acceptance | Mức đáp ứng nhu cầu và điều kiện nghiệm thu | Người dùng, khách hàng, chủ sản phẩm, vận hành | Quy trình có giải quyết đúng công việc và điều kiện bàn giao không? |

Không nên xem các cấp độ như những giai đoạn cứng buộc phải chạy tuần tự trong mọi dự án. Trong phát triển lặp, nhóm có thể thực hiện nhiều cấp độ trong mỗi increment, tùy phần mềm và phụ thuộc đã sẵn sàng.

## 3. Các loại kiểm thử phổ biến

Loại kiểm thử mô tả mục tiêu hoặc thuộc tính được đánh giá. Một cách phân loại phổ biến gồm kiểm thử chức năng, kiểm thử phi chức năng, kiểm thử cấu trúc và kiểm thử liên quan đến thay đổi.

### 3.1. Kiểm thử chức năng (functional testing)

Kiểm thử chức năng đánh giá hệ thống có thực hiện các chức năng và quy tắc nghiệp vụ như yêu cầu hay không. Nó tập trung vào hành vi, đầu vào, đầu ra, trạng thái và tương tác mà sản phẩm phải cung cấp.

Các câu hỏi thường gặp:

- Người dùng có thực hiện được hành động được phép không?
- Với dữ liệu đầu vào cụ thể, kết quả có chính xác không?
- Hệ thống có áp dụng đúng quy tắc nghiệp vụ không?
- Trạng thái có chuyển đổi đúng không?
- Trường hợp không hợp lệ có bị từ chối theo yêu cầu không?

Ví dụ với chức năng đăng ký:

- Học viên đủ tiên quyết và còn chỗ có thể đăng ký.
- Học viên thiếu tiên quyết bị từ chối với lý do phù hợp.
- Không tạo đăng ký trùng cho cùng một học viên và khóa học.
- Số lượt đăng ký xác nhận không vượt sức chứa.

Kiểm thử chức năng không chỉ là kiểm tra giao diện. Có thể kiểm tra ở unit, API, integration hoặc system tùy phạm vi và mục tiêu.

### 3.2. Kiểm thử phi chức năng (non-functional testing)

Kiểm thử phi chức năng đánh giá các đặc tính chất lượng và điều kiện vận hành của hệ thống, tức là hệ thống hoạt động tốt đến mức nào trong bối cảnh cụ thể.

Các nhóm thường gặp:

| Đặc tính | Câu hỏi kiểm thử | Ví dụ |
| --- | --- | --- |
| **Hiệu năng (performance efficiency)** | Hệ thống phản hồi và sử dụng tài nguyên thế nào dưới tải? | Đo p95 thời gian phản hồi, thông lượng, CPU, bộ nhớ và tỷ lệ lỗi. |
| **Tải (load)** | Hệ thống đáp ứng thế nào ở tải dự kiến? | Tăng số phiên đồng thời theo hồ sơ sử dụng thông thường. |
| **Sức chịu đựng (stress)** | Khi vượt tải hoặc thiếu tài nguyên, hệ thống suy giảm và phục hồi ra sao? | Tăng tải vượt mức dự kiến để quan sát ngưỡng và cách phục hồi. |
| **Độ tin cậy (reliability)** | Hệ thống duy trì hoạt động và phục hồi lỗi thế nào? | Mô phỏng mất kết nối dịch vụ phụ thuộc, khởi động lại và kiểm tra tính nhất quán. |
| **Bảo mật (security)** | Dữ liệu và chức năng có được bảo vệ đúng quyền không? | Thử truy cập bản ghi của người khác, kiểm tra xác thực và phân quyền. |
| **Khả năng sử dụng (usability)** | Người dùng có hiểu và hoàn thành nhiệm vụ không? | Quan sát người dùng đăng ký khóa học, ghi nhận lỗi thao tác và thời gian. |
| **Khả năng tiếp cận (accessibility)** | Người dùng có thể tương tác bằng các phương thức hỗ trợ cần thiết không? | Kiểm tra bàn phím, focus, nhãn và trình đọc màn hình. |
| **Tương thích (compatibility)** | Sản phẩm hoạt động với nền tảng và hệ thống liên quan thế nào? | Kiểm tra ma trận trình duyệt, thiết bị, hệ điều hành và API. |
| **Khả năng bảo trì (maintainability)** | Sản phẩm có dễ phân tích, sửa đổi và kiểm thử không? | Review cấu trúc, độ phức tạp, log và khả năng cô lập thành phần. |
| **Khả năng chuyển đổi (portability)** | Sản phẩm có thể triển khai hoặc chuyển môi trường được không? | Thử cài đặt, nâng cấp và chuyển cấu hình sang môi trường được hỗ trợ. |

Một yêu cầu phi chức năng cần điều kiện và tiêu chí đo rõ. “Trang phải nhanh” chưa đủ để kết luận. Ví dụ: “Với 300 phiên đồng thời trong môi trường đã thống nhất, p95 của API danh sách khóa học không vượt quá 1,5 giây và tỷ lệ lỗi máy chủ dưới 1% trong thời gian đo ổn định.” Các ngưỡng phải được xác nhận theo nhu cầu và năng lực sản phẩm; số liệu minh họa không phải chuẩn chung.

Kiểm thử phi chức năng có thể diễn ra ở nhiều cấp độ. Có thể đo hiệu năng của một thành phần, kiểm tra độ tin cậy khi tích hợp dịch vụ hoặc đánh giá khả năng sử dụng trên hệ thống hoàn chỉnh.

### 3.3. Kiểm thử cấu trúc (structural testing)

Kiểm thử cấu trúc sử dụng hiểu biết về cấu trúc bên trong của phần mềm để thiết kế kiểm thử và đánh giá mức độ thực thi. Nó thường được gọi là kiểm thử dựa trên cấu trúc hoặc hộp trắng (white-box/structure-based testing).

Một số tiêu chí bao phủ thường dùng:

- **Statement coverage:** tỷ lệ câu lệnh có thể thực thi đã được chạy.
- **Branch coverage:** tỷ lệ nhánh quyết định (ví dụ true/false) đã được đi qua.
- **Condition coverage:** tỷ lệ điều kiện con trong biểu thức Boolean đã nhận các giá trị cần kiểm tra.
- **Path coverage:** mức độ các đường đi trong luồng điều khiển được thực thi; toàn bộ đường đi có thể không khả thi khi số tổ hợp rất lớn hoặc có vòng lặp.

Ví dụ:

```text
if (eligible && seatsAvailable) {
    confirmEnrollment();
} else {
    rejectEnrollment();
}
```

Để đạt branch coverage cho quyết định trên, cần có ít nhất một lần đi nhánh xác nhận và một lần đi nhánh từ chối. Tuy nhiên, chỉ chạy hai nhánh chưa chắc đã kiểm tra đầy đủ từng điều kiện con. Nhóm có thể cần các test riêng cho `eligible = false`, `seatsAvailable = false` và các tổ hợp liên quan.

Bao phủ cấu trúc giúp tìm phần mã chưa được thực thi và hỗ trợ đánh giá chất lượng bộ test. Nhưng 100% statement hoặc branch coverage không chứng minh phần mềm đúng: test có thể chạy qua câu lệnh mà không xác minh kết quả, hoặc oracle có thể sai. Chỉ số này cần kết hợp với bao phủ yêu cầu, rủi ro và kết quả mong đợi.

### 3.4. Kiểm thử liên quan đến thay đổi (change-related testing)

Khi phần mềm được sửa hoặc thay đổi, nhóm cần kiểm tra hai mục tiêu:

- **Kiểm thử xác nhận (confirmation testing/retesting):** xác minh defect cụ thể đã được sửa và hành vi sai trước đó không còn xuất hiện trong điều kiện tái hiện.
- **Kiểm thử hồi quy (regression testing):** tìm tác động phụ ngoài dự kiến do thay đổi gây ra ở những khu vực đã hoạt động.

Ví dụ, defect khiến học viên đăng ký trùng đã được sửa. Confirmation test gửi lại cùng yêu cầu và xác nhận chỉ còn một bản ghi. Regression test tiếp tục kiểm tra luồng đăng ký bình thường, hủy đăng ký, cập nhật sức chứa và thông báo vì những khu vực này có thể bị ảnh hưởng.

Confirmation và regression không phải hai cấp độ. Chúng có thể được thực hiện ở component, integration, system hoặc acceptance tùy nơi lỗi phát sinh và phạm vi tác động.

## 4. Những khái niệm thường bị nhầm với loại kiểm thử

Ngoài cấp độ và loại kiểm thử, nhóm còn sử dụng các chiều phân loại khác. Phân biệt chúng giúp báo cáo và thiết kế kiểm thử chính xác.

### 4.1. Kiểm thử tĩnh và kiểm thử động

- **Kiểm thử tĩnh (static testing):** đánh giá sản phẩm công việc mà không thực thi phần mềm, ví dụ review yêu cầu, review thiết kế, review mã hoặc phân tích tĩnh.
- **Kiểm thử động (dynamic testing):** thực thi phần mềm với dữ liệu và điều kiện cụ thể để quan sát hành vi.

Kiểm thử tĩnh có thể bắt đầu từ khi có yêu cầu hoặc thiết kế, trước khi mã nguồn chạy được. Nó giúp tìm mơ hồ, thiếu sót, mâu thuẫn và vấn đề trong mã. Kiểm thử động cần một phiên bản có thể thực thi và môi trường phù hợp.

Static/dynamic mô tả cách đánh giá sản phẩm công việc, không phải cấp độ như component hoặc system. Một review có thể đánh giá yêu cầu hệ thống; một test động có thể chạy ở cấp thành phần hoặc toàn hệ thống.

### 4.2. Hộp đen, hộp trắng và hộp xám

Đây là các cách tiếp cận thiết kế kiểm thử, dựa trên mức độ sử dụng thông tin về cấu trúc bên trong:

- **Hộp đen (black-box/specification-based):** thiết kế test dựa trên yêu cầu, đầu vào, đầu ra và hành vi quan sát được; không cần biết cấu trúc bên trong.
- **Hộp trắng (white-box/structure-based):** sử dụng cấu trúc mã, nhánh, điều kiện, đường đi hoặc luồng dữ liệu để thiết kế kiểm thử.
- **Hộp xám (gray-box):** kết hợp hiểu biết một phần về cấu trúc bên trong với quan sát hành vi bên ngoài.

Ví dụ, kiểm tra API trả lỗi khi thiếu quyền có thể là hộp đen nếu chỉ dựa trên hợp đồng. Nếu người kiểm thử dùng hiểu biết về middleware phân quyền và các nhánh mã để chọn trường hợp, cách tiếp cận có yếu tố hộp trắng. Một hoạt động có thể kết hợp cả hai.

Không nên đồng nhất “hộp trắng” với “kiểm thử đơn vị”. Hộp trắng là cách tiếp cận thiết kế; nó có thể được dùng ở cấp thành phần hoặc ở phạm vi khác nếu có thông tin cấu trúc phù hợp.

### 4.3. Kỹ thuật thiết kế kiểm thử

Kỹ thuật là cách tạo test condition, test data và test case. Một số kỹ thuật phổ biến:

| Kỹ thuật | Mục đích | Ví dụ |
| --- | --- | --- |
| Phân vùng tương đương | Chia đầu vào thành nhóm được kỳ vọng xử lý giống nhau. | Số chỗ còn lại: âm/không hợp lệ, bằng 0, dương. |
| Phân tích giá trị biên | Kiểm tra quanh ranh giới. | Còn 1 chỗ, còn 0 chỗ và trường hợp vừa vượt sức chứa. |
| Bảng quyết định | Bao phủ tổ hợp điều kiện và hành động. | Đủ tiên quyết? Còn chỗ? Tài khoản hoạt động? |
| Chuyển trạng thái | Kiểm tra trạng thái và sự kiện chuyển đổi. | `PENDING` sang `CONFIRMED`, `REJECTED` hoặc `CANCELLED`. |
| Bao phủ câu lệnh/nhánh | Đánh giá mức thực thi cấu trúc. | Chạy cả nhánh cho phép và từ chối đăng ký. |
| Kiểm thử thăm dò | Khám phá hành vi và tìm tình huống chưa được mô tả. | Thử gửi lại, đổi vai trò hoặc thao tác liên tiếp trong luồng đăng ký. |
| Kiểm thử dựa trên kinh nghiệm | Sử dụng kinh nghiệm và lịch sử lỗi để chọn tình huống. | Tập trung vào trường nhập liệu, quyền truy cập hoặc vùng từng có defect. |

Một kỹ thuật có thể hỗ trợ nhiều loại kiểm thử và nhiều cấp độ. Ví dụ, phân tích giá trị biên có thể dùng để kiểm tra số chỗ ở cấp thành phần, tích hợp hoặc hệ thống.

### 4.4. Thủ công và tự động

Thủ công và tự động mô tả cách thực hiện, không phải cấp độ hay loại kiểm thử.

- Kiểm thử thủ công phù hợp khi cần khám phá, đánh giá trải nghiệm hoặc phán đoán theo bối cảnh.
- Kiểm thử tự động phù hợp với phép kiểm tra lặp lại, oracle rõ và môi trường có thể kiểm soát.

Ví dụ, một kiểm thử chức năng ở cấp system có thể được thực hiện thủ công bởi người dùng hoặc tự động bằng API/UI test. Kiểm thử hiệu năng thường dùng công cụ tự động tạo tải, nhưng vẫn cần con người phân tích kết quả và xác nhận mô hình tải có đại diện hay không.

## 5. Kết hợp cấp độ, loại và kỹ thuật kiểm thử

Để mô tả đầy đủ một hoạt động, hãy kết hợp các chiều phân loại. Bảng dưới đây đưa ra một số ví dụ cho nền tảng đăng ký khóa học.

| Cấp độ | Loại kiểm thử | Kỹ thuật/cách tiếp cận có thể dùng | Ví dụ mục tiêu |
| --- | --- | --- | --- |
| Component | Chức năng | Hộp đen, phân vùng tương đương, giá trị biên | Hàm kiểm tra điều kiện tiên quyết trả kết quả đúng. |
| Component | Cấu trúc | Hộp trắng, branch coverage | Các nhánh cho phép và từ chối được thực thi. |
| Component integration | Chức năng | Hộp đen hoặc hộp xám, bảng quyết định | Service phối hợp policy và capacity đúng quy tắc. |
| Component integration | Phi chức năng/độ tin cậy | Fault injection, quan sát trạng thái | Repository lỗi thì reservation được rollback hoặc bù trừ. |
| System | Chức năng | Hộp đen, chuyển trạng thái | Học viên hoàn tất luồng đăng ký và hủy. |
| System | Phi chức năng/hiệu năng | Load test, đo p95 và thông lượng | Luồng đăng ký đáp ứng ngưỡng ở tải đại diện. |
| System | Phi chức năng/bảo mật | Kiểm thử quyền, kiểm thử thăm dò | Học viên không đọc được hồ sơ của người khác. |
| System integration | Chức năng/tích hợp | Contract test, kiểm thử lỗi giao tiếp | Hệ thống thanh toán trả kết quả giao dịch theo hợp đồng. |
| Acceptance | Chức năng và khả năng sử dụng | Kịch bản nghiệp vụ, quan sát người dùng | Nhân viên đào tạo hoàn thành quy trình mở lớp và quản lý đăng ký. |
| Acceptance | Phi chức năng/vận hành | Checklist vận hành, thử nghiệm phục hồi | Nhóm vận hành xác nhận giám sát và khôi phục đáp ứng tiêu chí. |

Một hoạt động có thể mang nhiều nhãn. Chẳng hạn kiểm thử tích hợp hệ thống với cổng thanh toán có thể vừa kiểm tra chức năng giao dịch, vừa kiểm tra độ tin cậy khi timeout và bảo mật xác thực. Hãy ghi mục tiêu chính và các mục tiêu phụ để phạm vi không bị mơ hồ.

## 6. Ví dụ phân loại một yêu cầu qua nhiều chiều

Giả sử yêu cầu là: “Học viên đủ điều kiện có thể đăng ký khóa học còn chỗ; hệ thống không vượt sức chứa và phản hồi trong ngưỡng thời gian đã thống nhất.” Từ yêu cầu này, nhóm có thể tách thành nhiều mục tiêu kiểm thử.

### 6.1. Kiểm tra logic điều kiện

- **Cấp độ:** component.
- **Loại:** chức năng.
- **Kỹ thuật:** phân vùng tương đương và bảng quyết định.
- **Cách thực hiện:** tự động.
- **Mục tiêu:** xác nhận policy trả kết quả đúng với tài khoản, tiên quyết và trạng thái khóa học.

### 6.2. Kiểm tra phối hợp giữ chỗ và lưu đăng ký

- **Cấp độ:** component integration.
- **Loại:** chức năng và độ tin cậy.
- **Kỹ thuật:** kiểm tra hợp đồng, lỗi giữa chừng và trạng thái giao dịch.
- **Cách thực hiện:** tự động với repository và capacity manager phù hợp.
- **Mục tiêu:** khi lưu thất bại, không để lại reservation mồ côi hoặc sự kiện xác nhận sai.

### 6.3. Kiểm tra luồng đăng ký hoàn chỉnh

- **Cấp độ:** system.
- **Loại:** chức năng.
- **Kỹ thuật:** hộp đen, chuyển trạng thái và giá trị biên.
- **Cách thực hiện:** tự động cho hồi quy, thủ công cho khám phá.
- **Mục tiêu:** người dùng có thể đăng ký, nhận trạng thái và xem kết quả đúng.

### 6.4. Kiểm tra tranh chỗ cuối

- **Cấp độ:** component integration hoặc system, tùy phạm vi thành phần được triển khai.
- **Loại:** chức năng và độ tin cậy.
- **Kỹ thuật:** kiểm thử đồng thời và xác minh bất biến dữ liệu.
- **Cách thực hiện:** tự động với đồng bộ luồng có kiểm soát.
- **Mục tiêu:** hai yêu cầu cùng tranh một chỗ chỉ tạo tối đa một đăng ký xác nhận.

### 6.5. Kiểm tra thời gian phản hồi

- **Cấp độ:** system.
- **Loại:** phi chức năng/hiệu năng.
- **Kỹ thuật:** kiểm thử tải và đo phân vị độ trễ.
- **Cách thực hiện:** công cụ tạo tải, có người phân tích báo cáo.
- **Mục tiêu:** p95 và tỷ lệ lỗi đáp ứng ngưỡng đã duyệt trong môi trường đại diện.

### 6.6. Kiểm tra nhu cầu nghiệp vụ

- **Cấp độ:** acceptance.
- **Loại:** chức năng và khả năng sử dụng.
- **Kỹ thuật:** kịch bản tác vụ và quan sát người dùng.
- **Cách thực hiện:** thủ công với đại diện người dùng.
- **Mục tiêu:** quy trình hỗ trợ công việc thực tế và thông báo đủ dễ hiểu.

Những ví dụ trên cho thấy một yêu cầu không được kiểm chứng bằng một test duy nhất. Nhóm cần chọn nhiều cấp độ và loại phù hợp để thu thập bằng chứng từ logic nội bộ đến hành vi người dùng.

## 7. Chọn loại và cấp độ kiểm thử theo rủi ro

Không phải dự án nào cũng cần mọi loại kiểm thử ở mọi cấp độ. Việc lựa chọn cần dựa trên yêu cầu, kiến trúc, hậu quả khi lỗi, khả năng xảy ra và chi phí thu thập bằng chứng.

Một mô hình ưu tiên đơn giản:

\[
\text{Mức rủi ro} = \text{Khả năng xảy ra} \times \text{Mức tác động}
\]

Đây là công cụ hỗ trợ thảo luận, không phải phép đo chính xác tuyệt đối. Nhóm cần thống nhất thang điểm và cách đánh giá.

### 7.1. Những yếu tố cần xem xét

- **Tác động nghiệp vụ:** lỗi có làm mất giao dịch, sai dữ liệu, gián đoạn công việc hoặc ảnh hưởng quyền lợi người dùng không?
- **Bảo mật và riêng tư:** dữ liệu nhạy cảm hoặc chức năng quan trọng có thể bị truy cập trái phép không?
- **Độ phức tạp tích hợp:** có nhiều phụ thuộc, giao thức, schema hoặc cơ chế bất đồng bộ không?
- **Mức thay đổi:** phần mã, dữ liệu hoặc cấu hình nào đã thay đổi và các thành phần nào phụ thuộc?
- **Lịch sử lỗi:** khu vực này từng có defect lặp lại hoặc failure sau phát hành không?
- **Khả năng phát hiện:** lỗi có dễ quan sát trước khi gây tác động hay không?
- **Điều kiện sử dụng:** tải, nền tảng, vai trò và môi trường thực tế có đa dạng không?

### 7.2. Ma trận quyết định tham khảo

| Rủi ro hoặc đặc điểm | Cấp độ nên cân nhắc | Loại kiểm thử nên cân nhắc |
| --- | --- | --- |
| Logic tính toán quan trọng, nhiều nhánh | Component | Chức năng, cấu trúc |
| Nhiều module cùng cập nhật dữ liệu | Component integration | Chức năng, độ tin cậy, cấu trúc khi cần |
| Luồng người dùng quan trọng | System | Chức năng, khả năng sử dụng, bảo mật |
| Tích hợp với nhà cung cấp bên ngoài | System integration | Chức năng, độ tin cậy, bảo mật, tương thích |
| Sản phẩm cần nghiệm thu theo quy trình nghiệp vụ | Acceptance | Chức năng, khả năng sử dụng, vận hành |
| Hệ thống có tải cao hoặc SLA | Component, integration và system tùy điểm nghẽn | Hiệu năng, tải, sức chịu đựng |
| Bản sửa ảnh hưởng vùng đã hoạt động | Cấp độ nơi lỗi từng xuất hiện và vùng phụ thuộc | Confirmation và regression |

Đây là gợi ý, không phải quy tắc cứng. Một rủi ro có thể cần nhiều cấp độ: kiểm tra logic ở component để phản hồi nhanh, kiểm tra phối hợp ở integration và xác nhận hành vi thực tế ở system.

### 7.3. Xác định phạm vi tối thiểu và phần mở rộng

Nhóm có thể xác định:

1. **Bằng chứng tối thiểu:** các test bắt buộc theo tiêu chí chấp nhận, chính sách và rủi ro cao.
2. **Bằng chứng bổ sung:** kiểm thử sâu hơn cho vùng phức tạp, thay đổi lớn hoặc lịch sử defect.
3. **Phần chưa kiểm tra:** ghi lý do, tác động và người quyết định chấp nhận rủi ro.

Không nên chọn phạm vi chỉ dựa vào thời gian còn lại. Nếu không đủ thời gian kiểm tra mọi thứ, hãy ưu tiên theo hậu quả và công khai giới hạn.

## 8. Thiết kế test case và ghi nhận kết quả

Khi đã chọn cấp độ và loại kiểm thử, cần biến mục tiêu thành test condition và test case có thể thực hiện.

Một test case nên có:

- ID và mục tiêu.
- Yêu cầu, rủi ro hoặc defect tham chiếu.
- Cấp độ và loại kiểm thử.
- Cách tiếp cận hoặc kỹ thuật thiết kế.
- Tiền điều kiện và dữ liệu.
- Các bước thực hiện.
- Kết quả mong đợi và test oracle.
- Kết quả thực tế, trạng thái và bằng chứng.
- Phiên bản phần mềm và môi trường thực thi.

Ví dụ mẫu rút gọn:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| ID | SYS-FUNC-ENR-01 |
| Mục tiêu | Xác nhận học viên đủ điều kiện đăng ký khóa học còn chỗ. |
| Cấp độ | System |
| Loại | Functional |
| Kỹ thuật | Hộp đen, bảng quyết định và giá trị biên |
| Tiền điều kiện | Tài khoản hoạt động, đủ tiên quyết, khóa học đang mở và còn một chỗ. |
| Thao tác | Gửi yêu cầu đăng ký từ luồng người dùng. |
| Kết quả mong đợi | Một đăng ký được xác nhận; số chỗ giảm đúng một; trạng thái hiển thị chính xác. |
| Bằng chứng | Response, trạng thái đăng ký, số chỗ sau giao dịch và ảnh màn hình nếu cần. |

### 8.1. Chọn oracle phù hợp

Test oracle là nguồn để xác định kết quả mong đợi. Oracle có thể là quy tắc nghiệp vụ đã duyệt, hợp đồng API, phép tính độc lập, dữ liệu tham chiếu, bất biến trạng thái hoặc ngưỡng đo chất lượng.

Không nên lấy chính kết quả của chương trình đang kiểm thử làm chuẩn duy nhất để kết luận chương trình đúng. Với kiểm thử phi chức năng, oracle thường là chỉ số và ngưỡng đã thống nhất trong điều kiện đo cụ thể.

### 8.2. Ghi nhận failure và defect

Khi kết quả thực tế khác mong đợi, xác minh test basis, dữ liệu và môi trường trước khi kết luận. Báo cáo defect cần có:

- Bước tái hiện và tiền điều kiện.
- Kết quả mong đợi và thực tế.
- Phiên bản, cấp độ và loại kiểm thử.
- Môi trường, dữ liệu và cấu hình.
- Log, ảnh, trace hoặc số đo liên quan.
- Tần suất tái hiện và phạm vi ảnh hưởng.
- Mối liên hệ với test case và yêu cầu.

Ghi rõ cấp độ và loại giúp nhóm nhận diện lỗi xuất hiện ở ranh giới nào và khía cạnh chất lượng nào bị ảnh hưởng. Ví dụ, một lỗi bảo mật được phát hiện ở cấp system vẫn là defect bảo mật, không phải “lỗi system test” theo nghĩa một loại kiểm thử riêng.

## 9. Báo cáo bao phủ theo nhiều chiều

Một báo cáo kiểm thử tốt cần thể hiện cả cấp độ, loại và rủi ro. Nếu chỉ nói “đã chạy 500 test case”, người đọc không biết các test đó kiểm tra yêu cầu nào hoặc vùng nào còn thiếu bằng chứng.

Có thể theo dõi các ma trận sau:

### 9.1. Ma trận yêu cầu với cấp độ và loại

| Yêu cầu | Component | Component integration | System | System integration | Acceptance |
| --- | --- | --- | --- | --- | --- |
| Quy tắc đủ tiên quyết | Chức năng | Chức năng | Chức năng | Khi phụ thuộc hệ thống học vụ | Xác nhận nghiệp vụ |
| Không vượt sức chứa | Chức năng/cấu trúc | Chức năng/độ tin cậy | Chức năng | Nếu sức chứa đồng bộ liên hệ thống | Xác nhận quy trình |
| Bảo vệ dữ liệu cá nhân | Kiểm tra logic quyền | Tương tác xác thực/phân quyền | Bảo mật đầu cuối | Bảo mật giao tiếp liên hệ thống | Xác nhận chính sách và vận hành |
| Thời gian phản hồi | Đo thành phần | Đo độ trễ tích hợp | Hiệu năng đầu cuối | Hiệu năng phụ thuộc ngoài | Đánh giá theo mục tiêu dịch vụ |

Không phải ô nào cũng bắt buộc có test. Ma trận cho thấy nơi nào có bằng chứng và nơi nào không áp dụng hoặc chưa kiểm tra. Nhóm cần ghi lý do khi bỏ qua một ô có rủi ro đáng kể.

### 9.2. Phân biệt bao phủ yêu cầu và bao phủ mã

- **Bao phủ yêu cầu:** cho biết yêu cầu hoặc tiêu chí nào đã có test case và bằng chứng phù hợp.
- **Bao phủ cấu trúc/mã:** cho biết câu lệnh, nhánh hoặc điều kiện nào đã được thực thi.
- **Bao phủ rủi ro:** cho biết các rủi ro quan trọng nào đã có hoạt động kiểm thử và bằng chứng tương xứng.

Ba loại chỉ số trả lời những câu hỏi khác nhau. 100% branch coverage không chứng minh mọi yêu cầu đã được kiểm tra. 100% yêu cầu có test case không chứng minh test đã chạy. 100% bao phủ rủi ro theo một mô hình điểm không chứng minh không còn lỗi.

### 9.3. Trình bày giới hạn

Hãy ghi rõ:

- Cấp độ nào đã thực hiện và môi trường tương ứng.
- Loại kiểm thử nào nằm trong phạm vi.
- Test case chưa chạy, bị chặn hoặc không áp dụng.
- Thành phần được thay bằng stub hoặc mock.
- Nền tảng, tải hoặc tổ hợp chưa kiểm tra.
- Rủi ro tồn dư và người có thẩm quyền quyết định.

Thông tin giới hạn giúp người đọc hiểu phạm vi bằng chứng và tránh diễn giải quá mức kết quả.

## 10. Những nhầm lẫn thường gặp

- **Gọi mọi thứ là “system test”:** không cho biết đang kiểm tra chức năng hay đặc tính chất lượng nào.
- **Coi functional là một cấp độ:** functional là loại kiểm thử; component, integration và system mới là cấp độ.
- **Coi performance là một cấp độ:** hiệu năng có thể được đo ở nhiều cấp độ.
- **Coi regression là một cấp độ:** regression là mục tiêu liên quan đến thay đổi và có thể chạy ở nhiều cấp độ.
- **Đồng nhất hộp trắng với unit test:** hộp trắng là cách tiếp cận thiết kế, không phải phạm vi bắt buộc.
- **Đồng nhất static testing với review mã:** review mã là một dạng kiểm thử tĩnh; review yêu cầu và thiết kế cũng là kiểm thử tĩnh.
- **Coi test tự động là một loại kiểm thử:** tự động là cách thực hiện; có thể tự động hóa functional, performance, regression hoặc nhiều loại khác.
- **Dùng code coverage làm bằng chứng chất lượng duy nhất:** mã được chạy không có nghĩa kết quả được xác minh.
- **Chỉ kiểm thử ở một cấp độ:** bỏ sót lỗi logic nội bộ, lỗi tương tác hoặc vấn đề nhu cầu người dùng.
- **Không gắn test với rủi ro:** số lượng test nhiều nhưng các vùng hậu quả cao vẫn thiếu bằng chứng.

## 11. Bài tập thực hành

Một nhóm thay đổi chức năng đăng nhập để hỗ trợ xác thực đa yếu tố. Hãy phân loại các hoạt động dưới đây theo cấp độ, loại, cách tiếp cận hoặc kỹ thuật:

1. Kiểm tra hàm xác minh mã dùng một lần còn hiệu lực.
2. Kiểm tra dịch vụ đăng nhập phối hợp đúng với dịch vụ gửi mã và kho phiên.
3. Kiểm tra người dùng đăng nhập từ đầu đến cuối trên trình duyệt được hỗ trợ.
4. Đo thời gian phản hồi khi có nhiều người đăng nhập đồng thời.
5. Kiểm tra người dùng không thể dùng mã của tài khoản khác.
6. Review yêu cầu để phát hiện trường hợp mã hết hạn chưa được định nghĩa.
7. Sau khi sửa lỗi cho phép dùng lại mã, kiểm tra defect đã hết và các luồng đăng nhập khác không bị ảnh hưởng.
8. Nhân viên hỗ trợ xác nhận quy trình khôi phục tài khoản đáp ứng chính sách vận hành.

Gợi ý phân loại:

| Tình huống | Cấp độ có thể phù hợp | Loại hoặc cách phân loại | Ghi chú |
| --- | --- | --- | --- |
| 1 | Component | Chức năng; có thể dùng phân vùng tương đương/giá trị biên | Kiểm tra mã hợp lệ, hết hạn và sai. |
| 2 | Component integration | Chức năng và độ tin cậy | Kiểm tra giao diện giữa service, provider và kho phiên. |
| 3 | System | Chức năng và tương thích | Kiểm tra luồng người dùng trên nền tảng hỗ trợ. |
| 4 | System hoặc component/integration tùy mục tiêu đo | Phi chức năng/hiệu năng | Ghi rõ tải và điểm đo. |
| 5 | Component, integration hoặc system tùy ranh giới quyền | Phi chức năng/bảo mật | Cần kiểm tra cả API và giao diện khi có liên quan. |
| 6 | Không nhất thiết là test động ở một cấp độ | Kiểm thử tĩnh/review yêu cầu | Phát hiện mơ hồ trước khi thực thi. |
| 7 | Cấp độ nơi defect xuất hiện và các vùng phụ thuộc | Confirmation và regression | Hai mục tiêu khác nhau, có thể dùng nhiều cấp độ. |
| 8 | Acceptance | Nghiệm thu vận hành | Xác nhận quy trình và khả năng hỗ trợ. |

Một tình huống có thể có nhiều cách phân loại hợp lý tùy kiến trúc và mục tiêu. Khi báo cáo, hãy nêu phạm vi và lý do chọn để người đọc hiểu chính xác hoạt động đã thực hiện.

## 12. Checklist chọn và mô tả hoạt động kiểm thử

Trước khi lập kế hoạch hoặc báo cáo, hãy tự hỏi:

- [ ] Tôi đã xác định rõ thành phần hoặc hệ thống nằm trong phạm vi chưa?
- [ ] Cấp độ kiểm thử đã phản ánh đúng ranh giới cần xác minh chưa?
- [ ] Mục tiêu thuộc loại chức năng, phi chức năng, cấu trúc hay liên quan đến thay đổi?
- [ ] Có đang nhầm loại kiểm thử với cách tiếp cận hoặc kỹ thuật không?
- [ ] Đã xác định test basis, test oracle và kết quả mong đợi chưa?
- [ ] Kỹ thuật thiết kế có phù hợp với điều kiện, dữ liệu và trạng thái không?
- [ ] Có cần kiểm tra ở nhiều cấp độ để giảm rủi ro không?
- [ ] Có trường hợp biên, ngoại lệ, tích hợp và hồi quy phù hợp không?
- [ ] Dữ liệu, môi trường, phiên bản và bằng chứng có thể tái lập không?
- [ ] Phạm vi chưa kiểm tra và rủi ro tồn dư đã được ghi rõ chưa?

## Kết luận

Cấp độ kiểm thử cho biết phạm vi phần mềm được kiểm tra, còn loại kiểm thử cho biết thuộc tính hoặc mục tiêu chất lượng cần đánh giá. Functional, non-functional, structural và change-related là các nhóm loại thường gặp; component, component integration, system, system integration và acceptance là các cấp độ thường dùng. Static/dynamic, black-box/white-box, kỹ thuật thiết kế và manual/automation là những chiều khác, không nên gộp thành cùng một danh sách. Khi kết hợp rõ các chiều này và lựa chọn theo yêu cầu, tác động thay đổi và rủi ro, nhóm có thể thiết kế test case đầy đủ hơn, báo cáo chính xác hơn và nhận diện những vùng còn thiếu bằng chứng.
