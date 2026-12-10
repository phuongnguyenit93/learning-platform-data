# Tránh test dài kiểm tra nhiều hành vi không liên quan

Một test case dài không tự động là một test case tốt. Nếu một lần chạy vừa kiểm tra đăng nhập, cập nhật hồ sơ, ghi danh, thanh toán, nhận email và cấp chứng chỉ, chỉ cần một bước ở giữa thất bại thì các bước sau có thể không chạy. Báo cáo cuối cùng thường chỉ cho biết cả kịch bản thất bại, trong khi người đọc phải lần theo nhiều hành động để tìm nguyên nhân. Khi một quy tắc thay đổi, test cũng trở nên khó sửa vì nhiều mục tiêu bị buộc vào cùng một luồng.

Một test case dễ hiểu nên có **một mục tiêu kiểm thử chính** và một kết quả đủ rõ để xác định đạt hay không đạt. Các bước có thể nhiều, và một mục tiêu có thể cần nhiều khẳng định, nhưng tất cả phải cùng phục vụ một hành vi hoặc một quy tắc có liên quan. Tách test theo mục tiêu giúp lỗi được khoanh vùng nhanh, dữ liệu dễ chuẩn bị, khả năng chạy độc lập cao hơn và truy vết rõ hơn.

Điều này không có nghĩa phải tách mọi bước thành một test riêng. Một giao dịch nghiệp vụ có thể tạo nhiều thay đổi liên quan mà cần được xác minh cùng nhau để chứng minh tính nhất quán. Điều cần tránh là ghép nhiều hành vi độc lập chỉ vì chúng xuất hiện nối tiếp trong cùng một hành trình người dùng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện test case có nhiều mục tiêu hoặc hành vi không liên quan.
- Xác định một mục tiêu kiểm thử chính và phạm vi kết quả mong đợi phù hợp.
- Tách một kịch bản dài thành các test case nhỏ, có ý nghĩa và truy vết được.
- Phân biệt nhiều bước của cùng một hành vi với nhiều hành vi độc lập.
- Thiết kế test case có tiền điều kiện, dữ liệu, bước thực hiện, kết quả và hậu điều kiện rõ ràng.
- Giữ test case độc lập, có khả năng chạy lại và không phụ thuộc thứ tự ngoài ý muốn.
- Dùng fixture, helper và thiết lập dùng chung để giảm lặp mà không che khuất mục tiêu.
- Biết khi nào cần giữ một luồng đầu cuối hoặc một chuỗi chuyển trạng thái trong cùng test.

## 1. Thế nào là một test case tập trung?

Test case là mô tả có cấu trúc về điều kiện, dữ liệu, bước thực hiện và kết quả mong đợi để xác minh một mục tiêu kiểm thử. Một test case tập trung giúp người đọc trả lời nhanh:

1. Test đang xác minh hành vi hoặc quy tắc nào?
2. Cần trạng thái ban đầu và dữ liệu gì?
3. Hành động nào kích hoạt hành vi đó?
4. Kết quả nào chứng minh test đạt?
5. Nếu test thất bại, phạm vi cần điều tra là gì?

**Một mục tiêu kiểm thử chính** là một hành vi hoặc một quyết định có ý nghĩa mà test muốn xác minh. Ví dụ: “Từ chối ghi danh khi khóa học đã đủ chỗ” là một mục tiêu rõ. Test có thể kiểm tra đồng thời mã lỗi, bản ghi ghi danh, số chỗ và sự kiện liên quan vì tất cả đều chứng minh cùng quyết định từ chối.

Ngược lại, “đăng nhập, sửa hồ sơ, đổi mật khẩu, ghi danh và thanh toán” là một tập hợp các hành vi khác nhau. Chúng có thể thuộc cùng hành trình người dùng, nhưng mỗi hành vi có quy tắc, điều kiện lỗi và bằng chứng riêng.

### 1.1. Nhiều bước không đồng nghĩa với nhiều mục tiêu

Một test case có thể cần nhiều bước để thiết lập và xác minh một hành vi. Ví dụ, kiểm tra người học bị từ chối ghi danh khi khóa học hết chỗ có thể cần:

- Tạo khóa học với sức chứa xác định.
- Tạo đủ số người học đã ghi danh.
- Tạo người học thử chưa ghi danh.
- Gửi yêu cầu ghi danh.
- Kiểm tra phản hồi và dữ liệu sau xử lý.

Các bước chuẩn bị không phải mục tiêu kiểm thử riêng. Chúng tạo trạng thái cần thiết để kiểm tra một quyết định. Tương tự, một test cho quy trình đổi mật khẩu có thể gồm yêu cầu mã xác minh, nhập mã, đặt mật khẩu mới và đăng nhập bằng mật khẩu mới nếu toàn bộ chuỗi đó là hành vi cần xác minh.

### 1.2. Nhiều khẳng định vẫn có thể cùng một mục tiêu

Một thao tác ghi danh thành công có thể cần xác minh:

- Phản hồi trả mã thành công.
- Có đúng một bản ghi ghi danh.
- Trạng thái ghi danh là Đã ghi danh.
- Sức chứa giảm đúng một.
- Một sự kiện EnrollmentCreated được phát.

Đây là nhiều khẳng định nhưng cùng xác minh hành vi “ghi danh thành công được ghi nhận nhất quán”. Không cần tách thành năm test case chỉ vì có năm khẳng định.

Hãy tách khi các khẳng định thuộc những quy tắc độc lập, có thể thất bại riêng và cần kết quả báo cáo riêng. Nếu một thao tác nghiệp vụ được yêu cầu phải nguyên tử, các thay đổi liên quan nên được xác minh cùng nhau để phát hiện trạng thái một phần.

## 2. Dấu hiệu của test case quá dài hoặc quá rộng

Một test case có thể cần xem xét lại khi có một hoặc nhiều dấu hiệu sau:

| Dấu hiệu | Vì sao gây khó khăn | Câu hỏi để quyết định tách |
|---|---|---|
| Có nhiều hành động nghiệp vụ khác nhau | Khó xác định hành động nào gây lỗi | Mỗi hành động có quy tắc và kết quả riêng không? |
| Có nhiều mục tiêu trong phần mô tả | Báo cáo không chỉ ra mục tiêu nào đạt hoặc thất bại | Có thể đặt tiêu đề riêng cho từng mục tiêu không? |
| Có nhiều điểm kiểm tra độc lập | Một lỗi nhỏ có thể làm cả test thất bại | Các khẳng định có thể được xác minh và báo cáo riêng không? |
| Bước sau phụ thuộc dữ liệu do bước trước tạo ra | Một lỗi đầu làm nhiều bước sau thất bại dây chuyền | Có thể thiết lập dữ liệu trực tiếp cho từng hành vi không? |
| Có nhiều nhánh điều kiện trong cùng test | Khó biết nhánh nào đã chạy và nhánh nào bị bỏ qua | Các nhánh đại diện cho những quy tắc khác nhau không? |
| Tên test chứa nhiều động từ hoặc nhiều kết quả | Phạm vi test có thể đang quá rộng | Có thể diễn đạt thành một câu mục tiêu ngắn không? |
| Thời gian chạy dài bất thường | Phản hồi chậm và khó chạy thường xuyên | Phần nào có thể kiểm tra ở cấp thấp hơn? |
| Một test thất bại làm nhiều test khác không thể chạy | Test phụ thuộc thứ tự hoặc trạng thái dùng chung | Có thể cô lập dữ liệu và tiền điều kiện không? |

Không dùng số bước hoặc thời gian chạy làm tiêu chí duy nhất. Một test tích hợp có thể cần nhiều bước và thời gian chờ để xác minh một giao dịch xuyên dịch vụ. Ngược lại, một test chỉ có hai bước vẫn có thể quá rộng nếu nó kiểm tra hai quy tắc độc lập.

## 3. Xác định ranh giới của một hành vi

Trước khi tách test, hãy xác định ranh giới nghiệp vụ. Một hành vi thường có thể mô tả bằng:

**Tác nhân + điều kiện ban đầu + hành động + kết quả chính + các bất biến liên quan.**

Ví dụ:

“Người học đã đăng nhập, đã hoàn thành môn tiên quyết và khóa học còn chỗ; khi gửi yêu cầu ghi danh, hệ thống tạo một bản ghi ghi danh duy nhất và giảm số chỗ đúng một.”

Đây là một hành vi ghi danh thành công. Các kiểm tra như thay đổi ảnh đại diện, đổi mật khẩu hoặc thanh toán học phí không thuộc ranh giới này, trừ khi chúng là điều kiện bắt buộc trực tiếp của chính quyết định ghi danh.

### 3.1. Dùng quy tắc và mã nguồn để xác định ranh giới

Một yêu cầu lớn có thể chứa nhiều quy tắc:

- REQ-USER-01: Người dùng đăng nhập bằng thông tin xác thực hợp lệ.
- REQ-PROFILE-02: Người dùng cập nhật được tên hiển thị.
- REQ-ENROLL-03: Người học đủ điều kiện có thể ghi danh.
- REQ-PAY-04: Thanh toán thành công chuyển giao dịch sang Đã thanh toán.
- REQ-CERT-05: Người học đạt điều kiện được cấp chứng chỉ.

Nếu một test case kiểm tra tất cả các quy tắc trên, việc truy vết và chẩn đoán sẽ khó. Có thể tạo test case riêng cho từng quy tắc, đồng thời duy trì một số test đầu cuối để xác minh hành trình quan trọng khi cần.

### 3.2. Khi nào nhiều kết quả thuộc cùng một hành vi?

Hãy giữ các kết quả trong cùng test khi chúng là những phần không thể tách rời của một cam kết nghiệp vụ. Ví dụ, khi yêu cầu ghi danh thất bại do hết chỗ, kết quả mong đợi có thể gồm:

- Trả lỗi CAPACITY_REACHED.
- Không tạo bản ghi ghi danh.
- Không giảm sức chứa.
- Không phát sự kiện ghi danh thành công.

Các khẳng định này cùng chứng minh một quyết định từ chối được thực hiện đúng và không để lại thay đổi một phần. Tách chúng thành các test độc lập mà mỗi test tự gửi lại cùng yêu cầu có thể làm tăng chi phí và tạo ra những lần thực thi không tương đương.

Nếu muốn kiểm tra riêng hợp đồng sự kiện, có thể có thêm test chuyên biệt ở cấp tích hợp. Test chuyên biệt đó có mục tiêu riêng, không thay thế việc xác minh bất biến của quyết định từ chối.

## 4. Quy trình tách một test case dài

Khi gặp một test case chứa nhiều hành vi, hãy thực hiện theo quy trình:

1. **Đọc tiêu đề và mục tiêu hiện tại.** Xác định test đang tuyên bố kiểm tra điều gì.
2. **Liệt kê từng hành động nghiệp vụ.** Đánh dấu các thao tác làm thay đổi đối tượng hoặc tạo ra quyết định riêng.
3. **Liệt kê các khẳng định.** Nhóm khẳng định theo quy tắc hoặc kết quả mà chúng chứng minh.
4. **Tìm ranh giới độc lập.** Xác định hành vi nào có thể thiết lập trạng thái ban đầu và kiểm tra riêng.
5. **Giữ các khẳng định cùng một cam kết.** Không tách các bất biến cần được xác minh trong cùng giao dịch hoặc cùng quyết định.
6. **Tạo test case mới.** Mỗi test có tiêu đề, mục tiêu, tiền điều kiện, dữ liệu, bước thực hiện, kết quả và truy vết riêng.
7. **Loại bỏ phụ thuộc thứ tự.** Mỗi test phải tự chuẩn bị dữ liệu cần thiết hoặc dùng fixture dùng chung có thể tái tạo.
8. **Rà soát phạm vi hồi quy.** Đảm bảo các quy tắc cũ vẫn được bao phủ sau khi tách và không có hành vi bị bỏ sót.

Không chỉ chia một kịch bản thành các đoạn ngắn hơn mà giữ nguyên phụ thuộc. Nếu test B chỉ chạy được sau test A vì A tạo dữ liệu cho B, cần xem xét tạo dữ liệu trực tiếp trong tiền điều kiện của B hoặc dùng một fixture có thể tái sử dụng.

## 5. Ví dụ: tách một test ghi danh quá rộng

Giả sử nhóm có một test case ban đầu:

**TC-ALL-001: Người học hoàn tất toàn bộ hành trình học tập**

1. Đăng nhập bằng tài khoản người học.
2. Cập nhật tên hiển thị.
3. Đổi mật khẩu.
4. Tìm kiếm khóa học.
5. Ghi danh vào khóa học.
6. Thanh toán học phí.
7. Mở bài học và đánh dấu hoàn thành.
8. Làm bài kiểm tra cuối khóa.
9. Xem và tải chứng chỉ.
10. Kiểm tra email xác nhận và email chứng chỉ.

Test này có nhiều hành vi độc lập: xác thực, quản lý hồ sơ, tìm kiếm, ghi danh, thanh toán, tiến độ học, đánh giá, cấp chứng chỉ và thông báo. Nếu bước thanh toán thất bại, các bước kiểm tra tiến độ và chứng chỉ không chạy. Nếu email không đến, báo cáo chung không cho biết các quy tắc nghiệp vụ trước đó có đạt hay không.

### 5.1. Nhóm lại theo mục tiêu

| Mục tiêu | Quy tắc cần xác minh | Phạm vi test phù hợp |
|---|---|---|
| Đăng nhập thành công | Thông tin xác thực hợp lệ tạo phiên đăng nhập | Đăng nhập và kiểm tra phiên |
| Cập nhật hồ sơ | Tên hiển thị được lưu đúng | Cập nhật và đọc lại hồ sơ |
| Đổi mật khẩu | Mật khẩu mới được áp dụng; mật khẩu cũ không còn dùng được | Đổi mật khẩu và xác thực lại |
| Tìm kiếm khóa học | Từ khóa và bộ lọc trả kết quả phù hợp | Tìm kiếm và kiểm tra danh sách |
| Ghi danh | Người học đủ điều kiện được ghi danh đúng một lần | Thiết lập điều kiện và gửi yêu cầu ghi danh |
| Thanh toán | Giao dịch hợp lệ chuyển sang Đã thanh toán | Tạo thanh toán và đối soát giao dịch |
| Hoàn thành bài học | Tiến độ được cập nhật theo quy tắc | Mở bài học, hoàn thành và đọc lại tiến độ |
| Đánh giá cuối khóa | Bài nộp được chấm theo quy tắc | Nộp bài và xác minh điểm/kết quả |
| Cấp chứng chỉ | Chỉ người học đủ điều kiện mới được cấp | Thiết lập trạng thái hoàn thành và yêu cầu cấp chứng chỉ |
| Thông báo | Thông báo đúng loại được tạo hoặc gửi | Kiểm tra notification store hoặc hộp thư thử nghiệm |

### 5.2. Bộ test case sau khi tách

| Mã test case | Mục tiêu chính | Tiền điều kiện tiêu biểu | Kết quả mong đợi |
|---|---|---|---|
| TC-AUTH-001 | Đăng nhập bằng thông tin hợp lệ | Tài khoản đang hoạt động; thông tin xác thực đúng | Phiên được tạo; người dùng được xác thực |
| TC-PROFILE-001 | Cập nhật tên hiển thị | Người dùng đã đăng nhập | Tên mới được lưu và đọc lại chính xác |
| TC-AUTH-002 | Đổi mật khẩu | Người dùng đã đăng nhập; mật khẩu hiện tại đúng | Mật khẩu mới dùng được; mật khẩu cũ bị từ chối theo chính sách |
| TC-SEARCH-001 | Tìm khóa học theo từ khóa | Có bộ dữ liệu khóa học đã chuẩn bị | Danh sách phù hợp với từ khóa và bộ lọc |
| TC-ENR-001 | Ghi danh khi đủ điều kiện và còn chỗ | Người học đủ điều kiện; khóa học đang mở và còn chỗ | Có một ghi danh; sức chứa cập nhật đúng |
| TC-PAY-001 | Thanh toán thành công | Có ghi danh cần thanh toán; phương thức thanh toán thử hợp lệ | Giao dịch có trạng thái và số tiền theo hợp đồng |
| TC-PROGRESS-001 | Cập nhật tiến độ sau khi hoàn thành bài | Người học có quyền truy cập bài học | Tiến độ được cập nhật đúng theo quy tắc |
| TC-ASSESS-001 | Nộp bài đánh giá cuối khóa | Đã đáp ứng điều kiện làm bài | Bài nộp được ghi nhận và chấm theo quy tắc |
| TC-CERT-001 | Cấp chứng chỉ khi đủ điều kiện | Người học đã hoàn thành mọi điều kiện bắt buộc | Chứng chỉ được tạo đúng người học và khóa học |
| TC-NOTIFY-001 | Tạo thông báo xác nhận thanh toán | Có giao dịch thanh toán thành công | Thông báo đúng loại được tạo theo hợp đồng |

Mỗi test case có thể chạy độc lập bằng dữ liệu riêng. Ví dụ, TC-CERT-001 không cần đăng nhập, ghi danh và thanh toán bằng giao diện trong cùng test nếu có thể tạo trạng thái hoàn thành hợp lệ bằng fixture hoặc API hỗ trợ. Tuy nhiên, cần có test đầu cuối riêng để xác minh một hành trình đại diện từ ghi danh đến chứng chỉ nếu đây là rủi ro hoặc mục tiêu sản phẩm quan trọng.

### 5.3. Giữ một test đầu cuối có mục tiêu rõ

Không cần xóa toàn bộ kịch bản hành trình. Có thể giữ một test đầu cuối như:

**TC-E2E-001: Người học đã thanh toán hoàn thành khóa học và xem được chứng chỉ**

Test này tập trung vào một hành trình xuyên hệ thống: từ ghi danh đã thanh toán đến hoàn thành khóa học và truy cập chứng chỉ. Các bước đăng nhập, ghi danh, thanh toán và hoàn thành bài là các bước tạo trạng thái để kiểm tra kết quả cuối của hành trình. Không cần kiểm tra thêm việc sửa hồ sơ hoặc đổi mật khẩu trong cùng test vì chúng không cần thiết cho mục tiêu này.

Test đầu cuối nên có phạm vi được lựa chọn theo rủi ro và được bổ sung bằng các test chuyên biệt ở cấp thành phần, API hoặc tích hợp. Test đầu cuối xác minh sự phối hợp của hệ thống; test chuyên biệt giúp kiểm tra nhánh và nguyên nhân cụ thể.

## 6. Cấu trúc của một test case rõ ràng

Một mẫu test case có thể gồm các trường sau:

| Trường | Mục đích | Hướng dẫn |
|---|---|---|
| Mã test case | Định danh ổn định | Dùng mã duy nhất, dễ truy vết |
| Tiêu đề | Nêu hành vi chính | Bắt đầu bằng hành động hoặc kết quả cụ thể |
| Mục tiêu | Nói rõ điều cần chứng minh | Một mục tiêu chính, tránh gom nhiều quy tắc độc lập |
| Nguồn / truy vết | Liên kết với yêu cầu hoặc quy tắc | Ghi mã và phiên bản nguồn |
| Mức ưu tiên / rủi ro | Hỗ trợ lập thứ tự thực thi | Dựa trên mức rủi ro đã thống nhất |
| Tiền điều kiện | Trạng thái phải có trước khi chạy | Nêu vai trò, trạng thái đối tượng và phụ thuộc |
| Dữ liệu kiểm thử | Giá trị đầu vào cần dùng | Ghi giá trị cụ thể hoặc quy tắc tạo dữ liệu |
| Bước thực hiện | Hành động để kích hoạt mục tiêu | Đánh số, rõ ràng và có thể lặp lại |
| Kết quả mong đợi | Điều phải xảy ra và điều phải vắng mặt | Có oracle quan sát được |
| Hậu điều kiện | Trạng thái cần có sau test | Nêu cả trạng thái nghiệp vụ và cleanup nếu liên quan |
| Bằng chứng | Cách kiểm tra và lưu kết quả | Log, phản hồi, snapshot, ảnh hoặc báo cáo |

Không phải dự án nào cũng cần mọi trường trong mọi test case. Hãy dùng mẫu thống nhất của nhóm và giữ đủ thông tin để một người khác có thể chuẩn bị, chạy và đánh giá kết quả mà không phải hỏi lại tác giả.

### 6.1. Ví dụ test case tập trung

| Trường | Nội dung |
|---|---|
| Mã | TC-ENR-001 |
| Tiêu đề | Ghi danh thành công khi người học đủ điều kiện và khóa học còn chỗ |
| Mục tiêu | Xác minh một yêu cầu hợp lệ tạo đúng một ghi danh và cập nhật sức chứa nhất quán |
| Truy vết | REQ-ENR-01, REQ-ENR-02 |
| Tiền điều kiện | Người học đã đăng nhập, đã hoàn thành môn tiên quyết; khóa học đang mở và còn 2 chỗ |
| Dữ liệu | learner_id và course_id dành riêng cho test |
| Bước 1 | Ghi nhận số chỗ và số bản ghi ghi danh ban đầu |
| Bước 2 | Gửi yêu cầu ghi danh |
| Kết quả 1 | API trả kết quả thành công theo hợp đồng |
| Kết quả 2 | Có đúng một bản ghi ghi danh của người học |
| Kết quả 3 | Số chỗ còn lại giảm từ 2 xuống 1 |
| Bằng chứng | Phản hồi API, truy vấn trạng thái ghi danh và sức chứa trước/sau |

Ba kết quả ở đây cùng xác minh một hành vi ghi danh thành công nhất quán. Nếu cần kiểm tra email xác nhận được gửi đúng mẫu, có thể tạo test thông báo riêng để dễ chẩn đoán nội dung, người nhận và xử lý bất đồng bộ.

## 7. Giữ test case độc lập và có thể chạy lại

Một test case tập trung vẫn có thể khó bảo trì nếu nó phụ thuộc vào kết quả của test khác. Test độc lập có thể được chạy riêng, chạy lại sau khi thất bại hoặc chạy song song mà không làm thay đổi kết quả.

### 7.1. Tránh phụ thuộc thứ tự

Không nên thiết kế:

1. Test A tạo tài khoản.
2. Test B cập nhật hồ sơ của tài khoản do A tạo.
3. Test C ghi danh tài khoản đó.
4. Test D cấp chứng chỉ cho tài khoản đó.

Nếu A thất bại, B, C và D đều có thể thất bại theo. Thay vào đó, mỗi test nên tạo hoặc nhận fixture của riêng mình:

- Test hồ sơ tạo tài khoản với dữ liệu ban đầu phù hợp.
- Test ghi danh tạo người học và khóa học đủ điều kiện.
- Test chứng chỉ thiết lập trạng thái hoàn thành hợp lệ theo hợp đồng.
- Test đầu cuối có thể tạo một bộ dữ liệu xuyên suốt vì chính hành trình là mục tiêu của nó.

### 7.2. Thiết lập dữ liệu trực tiếp và có thể tái tạo

Dữ liệu thử nên được chuẩn bị qua fixture, factory, API hỗ trợ hoặc script dữ liệu thuộc bộ kiểm thử. Cách chuẩn bị phải rõ ràng, có thể lặp lại và không phụ thuộc vào một lần chạy trước.

Ví dụ, để kiểm tra cấp chứng chỉ, có thể tạo người học, khóa học, các mục tiến độ và kết quả đánh giá ở trạng thái đã hoàn thành bằng fixture phù hợp. Sau đó gọi chức năng cấp chứng chỉ và xác minh kết quả. Nếu mục tiêu là kiểm tra toàn bộ hành trình học, dùng test đầu cuối riêng để thực hiện các bước từ đầu.

Không nên bỏ qua quy tắc nghiệp vụ khi thiết lập dữ liệu. Nếu API quản trị hoặc fixture có thể tạo trạng thái không hợp lệ, cần ghi rõ mục đích và không dùng dữ liệu đó để kết luận hành vi người dùng bình thường.

### 7.3. Dọn dẹp mà không che giấu lỗi

Cleanup giúp các test không ảnh hưởng lẫn nhau. Tuy nhiên:

- Cleanup cần chạy kể cả khi bước kiểm thử thất bại.
- Không xóa bằng chứng trước khi kết quả được ghi nhận.
- Không dùng dữ liệu chung có thể bị cleanup của test khác xóa.
- Không để cleanup làm trạng thái hệ thống trở nên hợp lệ giả sau khi test đã tạo ra lỗi.
- Nếu cleanup thất bại, báo rõ đó là lỗi dọn dữ liệu hoặc môi trường.

Một test case nên để lại trạng thái cuối được mô tả rõ hoặc dọn dữ liệu theo chính sách của bộ test. Điều quan trọng là lần chạy tiếp theo vẫn bắt đầu từ trạng thái xác định.

## 8. Dùng fixture, helper và tái sử dụng đúng cách

Tách test case không có nghĩa phải sao chép cùng một đoạn thiết lập dài vào mọi test. Có thể tái sử dụng phần chuẩn bị, nhưng mục tiêu và kết quả của từng test phải vẫn dễ đọc.

| Cách tái sử dụng | Nên dùng khi | Lưu ý |
|---|---|---|
| Fixture dữ liệu | Nhiều test cần cùng loại đối tượng ở trạng thái xác định | Tên fixture phải mô tả trạng thái hoặc mục đích |
| Factory | Cần tạo dữ liệu biến thể theo tham số | Giá trị mặc định phải rõ và không che điều kiện quan trọng |
| Helper hành động | Có thao tác lặp lại như đăng nhập hoặc gửi API | Không giấu nhiều hành vi nghiệp vụ trong một helper chung chung |
| Builder | Đối tượng có nhiều thuộc tính tùy chọn | Test nên chỉ rõ thuộc tính làm thay đổi kết quả |
| Hook setup/teardown | Cần chuẩn bị hoặc dọn tài nguyên chung | Tránh tạo trạng thái ẩn làm test phụ thuộc thứ tự |

Một helper như createEligibleLearner() có thể hữu ích nếu nó tạo đúng trạng thái người học đủ điều kiện. Nhưng helper completeEverythingAndPayAndEnroll() che giấu quá nhiều hành vi, khiến người đọc không biết test phụ thuộc vào điều gì.

Hãy ưu tiên tên helper mô tả trạng thái hoặc một thao tác rõ ràng. Các tham số quan trọng đối với mục tiêu test nên được truyền tường minh thay vì ẩn trong giá trị mặc định.

## 9. Khi nào nên giữ một chuỗi nhiều bước?

Một chuỗi dài vẫn hợp lý khi thứ tự và mối liên hệ giữa các bước chính là điều đang được kiểm tra. Ví dụ:

- Luồng xác thực nhiều bước cần kiểm tra mã xác minh được phát hành, xác minh và sử dụng đúng một lần.
- Quy trình thanh toán cần xác minh trạng thái từ Chờ xử lý sang Đã thanh toán hoặc Thất bại.
- Một saga cần kiểm tra hành động bù trừ sau khi bước phụ thuộc thất bại.
- Hành trình người học từ ghi danh đến xem chứng chỉ là mục tiêu đầu cuối đã được chọn.

Trong các trường hợp này, các bước không độc lập. Tách chúng có thể làm mất khả năng xác minh thứ tự, tính nhất quán hoặc kết quả cuối. Tuy nhiên, test vẫn cần một mục tiêu rõ, ví dụ “khi thanh toán thành công, ghi danh chuyển sang trạng thái đã xác nhận và chỉ một giao dịch được ghi nhận”.

### 9.1. Phân biệt chuỗi nghiệp vụ với chuỗi kiểm tra tiện tay

Hãy hỏi:

- Nếu bỏ một bước, mục tiêu kiểm thử còn ý nghĩa không?
- Các bước có cùng thuộc một cam kết nghiệp vụ hoặc một giao dịch không?
- Có cần xác minh thứ tự, tính nguyên tử hoặc bù trừ giữa các bước không?
- Mỗi bước có thể thất bại theo quy tắc riêng và cần báo cáo riêng không?
- Có thể thiết lập trạng thái ban đầu trực tiếp mà vẫn giữ được mục tiêu không?

Nếu các bước chỉ nối tiếp vì test tác giả đã dùng cùng một tài khoản hoặc cùng một phiên, đó thường là dấu hiệu cần tách. Nếu thứ tự là một phần của quy tắc, hãy giữ chuỗi và mô tả rõ lý do.

## 10. Tên test case và kết quả mong đợi

Tên test nên giúp người đọc hiểu điều kiện và hành vi chính mà không cần đọc toàn bộ bước. Một số mẫu:

- “Từ chối ghi danh khi khóa học đã đủ chỗ”.
- “Không tạo giao dịch thứ hai khi nhận lại callback thanh toán”.
- “Cấp chứng chỉ khi người học hoàn thành mọi điều kiện”.
- “Giữ nguyên số chỗ khi yêu cầu ghi danh bị từ chối”.

Tránh tên như “Kiểm tra chức năng khóa học”, “Test luồng chính” hoặc “Kiểm tra tất cả”. Tên quá chung làm khó việc tìm kiếm và truy vết.

Kết quả mong đợi nên cụ thể và có thể quan sát:

- Không rõ: “Hệ thống xử lý đúng”.
- Rõ hơn: “API trả CAPACITY_REACHED; không tạo enrollment cho learner_id; số chỗ còn lại giữ nguyên; không phát EnrollmentCreated”.

Nếu có nhiều khẳng định, nhóm chúng theo cùng mục tiêu và đánh số để báo cáo từng phần. Khi một khẳng định thất bại, ghi rõ khẳng định nào và bằng chứng nào không khớp.

## 11. Đánh giá test case sau khi viết

Trước khi đưa test case vào bộ kiểm thử, hãy rà soát:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Tập trung | Test có một mục tiêu chính có thể diễn đạt trong một câu không? |
| Đầy đủ | Tiền điều kiện, dữ liệu, bước và kết quả có đủ để thực thi không? |
| Rõ ràng | Người khác có thể chạy test mà không cần hỏi tác giả không? |
| Độc lập | Test có thể chạy riêng và chạy lại không? |
| Có thể quan sát | Kết quả mong đợi có oracle và bằng chứng phù hợp không? |
| Truy vết | Có mã yêu cầu hoặc quy tắc nguồn không? |
| Phù hợp cấp kiểm thử | Test đang kiểm tra đúng cấp thành phần, API, tích hợp hay đầu cuối không? |
| Chi phí bảo trì | Thay đổi một quy tắc có buộc sửa nhiều test không liên quan không? |

Không nên tối ưu test case chỉ để có ít dòng hoặc ít bước. Một test quá ngắn nhưng thiếu tiền điều kiện hoặc oracle vẫn khó sử dụng. Mục tiêu là cấu trúc vừa đủ để test rõ ràng, độc lập và đáng tin cậy.

### 11.1. Checklist nhanh

- [ ] Tiêu đề nêu một hành vi hoặc quy tắc chính.
- [ ] Mục tiêu không gom các hành vi độc lập.
- [ ] Mỗi bước có vai trò trong việc thiết lập, kích hoạt hoặc xác minh mục tiêu.
- [ ] Các khẳng định liên quan cùng chứng minh một cam kết nghiệp vụ.
- [ ] Tiền điều kiện và dữ liệu có thể tạo lại.
- [ ] Test không phụ thuộc vào thứ tự chạy ngoài ý muốn.
- [ ] Kết quả mong đợi cụ thể, bao gồm tác dụng phụ cần có hoặc cần vắng mặt.
- [ ] Có liên kết đến yêu cầu, quy tắc hoặc rủi ro.
- [ ] Test đầu cuối nhiều bước có lý do về hành trình hoặc thứ tự nghiệp vụ.
- [ ] Bằng chứng và cleanup được xác định.

## 12. Truy vết và duy trì bộ test sau khi tách

Sau khi tách test case, cần cập nhật ma trận truy vết để không mất liên kết với yêu cầu ban đầu:

| Mã yêu cầu | Hành vi | Test case mới | Mục tiêu bao phủ |
|---|---|---|---|
| REQ-AUTH-01 | Đăng nhập | TC-AUTH-001 | Xác thực hợp lệ và tạo phiên |
| REQ-PROFILE-02 | Cập nhật hồ sơ | TC-PROFILE-001 | Lưu và đọc lại tên hiển thị |
| REQ-ENROLL-03 | Ghi danh | TC-ENR-001 | Tạo ghi danh và cập nhật sức chứa |
| REQ-PAY-04 | Thanh toán | TC-PAY-001 | Ghi nhận giao dịch thành công |
| REQ-PROGRESS-05 | Tiến độ | TC-PROGRESS-001 | Cập nhật tiến độ bài học |
| REQ-CERT-06 | Chứng chỉ | TC-CERT-001 | Cấp chứng chỉ đúng điều kiện |

Nếu vẫn giữ test đầu cuối, ghi rõ mục tiêu của nó và các yêu cầu liên quan. Tránh để test đầu cuối trở thành nguồn bao phủ duy nhất cho mọi quy tắc; khi nó thất bại, các test tập trung sẽ giúp khoanh vùng nguyên nhân.

Khi yêu cầu thay đổi, chỉ những test có liên kết hoặc có phụ thuộc thực tế mới cần được xem xét. Việc tách test theo mục tiêu giúp phân tích tác động dễ hơn, nhưng không thay thế kiểm tra các thành phần dùng chung và luồng tích hợp.

## Kết luận

Test case tốt có một mục tiêu kiểm thử chính, các bước phục vụ mục tiêu đó và kết quả mong đợi có thể xác minh. Tách các hành vi độc lập giúp giảm phụ thuộc, cải thiện chẩn đoán lỗi và giữ truy vết rõ ràng. Các khẳng định thuộc cùng một cam kết nghiệp vụ vẫn nên được kiểm tra cùng nhau, và những chuỗi nhiều bước cần thiết cho thứ tự hoặc hành trình đầu cuối vẫn có chỗ đứng. Khi kết hợp ranh giới hành vi rõ ràng với fixture có thể tái tạo và báo cáo theo từng mục tiêu, bộ test sẽ dễ chạy, dễ hiểu và dễ bảo trì hơn.
