# Given, When, Then và vai trò của từng phần

Trong **VALIDATION_TESTING_TEST_DESIGN**, đặc tả bằng ví dụ giúp chuyển quy tắc nghiệp vụ thành các tình huống cụ thể mà người làm nghiệp vụ, phát triển và kiểm thử có thể cùng đọc và xác nhận. Cấu trúc **Given, When, Then** tổ chức một ví dụ theo ba câu hỏi: bối cảnh ban đầu là gì, sự kiện hoặc hành động nào xảy ra, và kết quả quan sát được phải như thế nào.

Khi dùng đúng, cấu trúc này làm rõ tiền điều kiện, hành động kích hoạt và kết quả mong đợi. Nó cũng giúp tạo dữ liệu kiểm thử có thể truy vết về yêu cầu. Khi dùng sai, kịch bản dễ biến thành danh sách thao tác giao diện, lặp lại chi tiết triển khai hoặc mô tả kết quả mơ hồ như “thành công”.

Sau bài học, người học có thể:

- Giải thích vai trò riêng của Given, When và Then.
- Viết kịch bản tập trung vào hành vi nghiệp vụ và kết quả quan sát được.
- Dùng And, But, Background và Scenario Outline đúng mục đích.
- Chuyển quy tắc nghiệp vụ thành các ví dụ bao phủ luồng chính, nhánh thay thế và ngoại lệ.
- Nhận diện kịch bản khó hiểu, phụ thuộc quá nhiều vào giao diện hoặc không có expected result kiểm chứng được.
- Duy trì liên kết giữa ví dụ, yêu cầu, test case và kết quả thực thi.

## 1. Given, When, Then là gì?

Given, When, Then là cách tổ chức một ví dụ theo cấu trúc điều kiện và kết quả:

| Phần | Vai trò | Câu hỏi |
|---|---|---|
| **Given** | Mô tả bối cảnh, trạng thái ban đầu và các tiền điều kiện cần thiết | Hệ thống đang ở trạng thái nào trước khi hành động xảy ra? |
| **When** | Mô tả sự kiện hoặc hành động kích hoạt hành vi cần kiểm tra | Điều gì xảy ra để hệ thống thực hiện quy tắc? |
| **Then** | Mô tả kết quả có thể quan sát và xác minh sau hành động | Điều gì phải đúng sau khi hành động hoàn tất? |

Một kịch bản thường có dạng:

~~~gherkin
Scenario: Khách hàng Gold được giảm giá thành viên
  Given khách hàng có hạng Gold
  And giá trị hàng hóa trong giỏ là 650000 đồng
  When khách hàng xem tổng tiền đơn hàng
  Then mức giảm thành viên là 65000 đồng
  And phí vận chuyển không được dùng để tính mức giảm
~~~

Ví dụ chỉ có giá trị khi các con số và quy tắc đã được xác nhận. Với dữ liệu trên, 10% của 650.000 đồng là 65.000 đồng. Kịch bản nêu rõ điều kiện, hành động và kết quả thay vì chỉ nói rằng khách hàng được giảm giá.

Given, When, Then không phải ba nhãn trang trí. Mỗi phần đảm nhận một vai trò logic. Nếu đặt sai thông tin, người đọc khó biết điều kiện nào cần thiết, sự kiện nào đang được kiểm tra và đâu là kết quả cần đối chiếu.

## 2. Given: thiết lập bối cảnh và tiền điều kiện

Given mô tả những điều phải đúng trước khi hành động trong When xảy ra. Nội dung có thể gồm:

- Trạng thái ban đầu của đối tượng, ví dụ đơn hàng đang ở trạng thái Chờ thanh toán.
- Vai trò hoặc quyền của người thực hiện, ví dụ người dùng có quyền phê duyệt.
- Dữ liệu đã tồn tại, ví dụ giỏ hàng có hai mặt hàng và tồn kho còn đủ.
- Cấu hình hoặc điều kiện nghiệp vụ, ví dụ mã ưu đãi còn hiệu lực.
- Sự kiện trước đó đã hoàn tất, ví dụ giao dịch đã được nhà cung cấp ghi nhận.

Given nên chỉ chứa dữ kiện cần thiết để hiểu và tái tạo tình huống. Tránh đưa vào những chi tiết không ảnh hưởng đến hành vi đang kiểm tra, vì chúng làm kịch bản dài và khó duy trì.

### Given phải đủ để tái lập

Nếu một kịch bản phụ thuộc vào trạng thái đơn hàng, hãy nêu trạng thái đó rõ ràng. Nếu phụ thuộc vào quyền, hãy nêu vai trò hoặc quyền đã được cấp. Không nên viết “Given người dùng đã đăng nhập” nếu kết quả còn phụ thuộc vào việc người dùng có quyền hoàn tiền hay không.

Ví dụ chưa đủ:

~~~gherkin
Scenario: Nhân viên hoàn tiền
  Given nhân viên đã đăng nhập
  When nhân viên yêu cầu hoàn tiền
  Then yêu cầu được xử lý
~~~

Ví dụ rõ hơn:

~~~gherkin
Scenario: Nhân viên có quyền hoàn tiền cho giao dịch đã thanh toán
  Given nhân viên có quyền hoàn tiền
  And giao dịch đang ở trạng thái Đã thanh toán
  And giao dịch chưa được hoàn tiền
  When nhân viên gửi yêu cầu hoàn toàn bộ số tiền
  Then giao dịch chuyển sang trạng thái Đã hoàn tiền
~~~

Kịch bản thứ hai xác định các điều kiện có ảnh hưởng trực tiếp đến quyết định của hệ thống. Kết quả vẫn cần bổ sung các chi tiết như số tiền hoàn, bản ghi hoàn tiền và sự kiện phát ra nếu chúng thuộc phạm vi kiểm tra.

### Không biến Given thành một kịch bản khác

Given có thể nhắc tới kết quả của một sự kiện trước đó, nhưng không nên chứa toàn bộ quy trình dài không liên quan. Nếu cần thiết lập dữ liệu phức tạp, dùng fixture, bước chuẩn bị hoặc API hỗ trợ của môi trường kiểm thử. Kịch bản vẫn phải thể hiện trạng thái nghiệp vụ mà người đọc cần biết.

## 3. When: xác định hành động hoặc sự kiện kích hoạt

When mô tả hành động hoặc sự kiện mà kịch bản muốn kiểm tra. Đây là điểm chuyển từ bối cảnh ban đầu sang hành vi cần quan sát.

Ví dụ:

- Khách hàng gửi đơn hàng.
- Nhân viên phê duyệt yêu cầu.
- Dịch vụ thanh toán gửi thông báo giao dịch thành công.
- Thời hạn ưu đãi kết thúc.
- Hệ thống nhận được yêu cầu hủy đơn.

When nên tập trung vào một hành động hoặc một sự kiện chính. Nếu một kịch bản có nhiều When không liên quan, người đọc khó xác định điều gì đã gây ra kết quả ở Then. Với quy trình nhiều bước, hãy cân nhắc tách thành các kịch bản riêng hoặc dùng một kịch bản mô tả rõ một hành động nghiệp vụ có ý nghĩa.

### Hành động ở mức nghiệp vụ

Ưu tiên mô tả điều người dùng hoặc hệ thống làm theo ngôn ngữ nghiệp vụ:

~~~gherkin
When khách hàng gửi đơn hàng
~~~

Thay vì mô tả từng thao tác kỹ thuật:

~~~gherkin
When khách hàng nhấn nút màu xanh ở góc dưới bên phải
And chờ màn hình tải
And nhấn vào dòng thứ ba trong bảng
~~~

Chi tiết giao diện có thể cần trong kiểm thử giao diện chuyên biệt, nhưng không nên chi phối đặc tả hành vi nghiệp vụ. Một thay đổi bố cục không nên buộc nhóm sửa toàn bộ ví dụ nếu quy tắc nghiệp vụ vẫn giữ nguyên.

### Phân biệt hành động với tiền điều kiện

Nếu người dùng đã đăng nhập trước khi bắt đầu, đó là Given. Nếu hành động đăng nhập chính là hành vi cần kiểm tra, nó thuộc When. Tương tự, đơn hàng đã được thanh toán là Given khi kiểm tra hoàn tiền; gửi yêu cầu thanh toán là When khi kiểm tra quy trình thanh toán.

## 4. Then: mô tả kết quả có thể kiểm chứng

Then là phần xác định tiêu chí để kết luận hành vi đúng hay sai. Kết quả nên cụ thể, quan sát được và dựa trên yêu cầu đã xác nhận.

Một Then có thể kiểm tra:

- Giá trị hoặc dữ liệu trả về.
- Trạng thái nghiệp vụ sau thao tác.
- Bản ghi được tạo, cập nhật hoặc không được tạo.
- Số lượng sự kiện hoặc thông điệp được phát.
- Quyền được chấp nhận hoặc từ chối.
- Tác động phụ phải có hoặc bị cấm.
- Thời gian hoàn thành theo ngưỡng đã quy định.

Then yếu:

~~~gherkin
Then đơn hàng được xử lý thành công
~~~

Then có thể xác minh:

~~~gherkin
Then đơn hàng có trạng thái Đã xác nhận
And tổng tiền phải thanh toán là 615000 đồng
And hệ thống tạo đúng một bản ghi đơn hàng
~~~

Kết quả mong đợi cần chỉ rõ đối tượng và giá trị. Nếu yêu cầu quy định rằng thao tác thất bại không được thay đổi dữ liệu, Then nên nêu rõ dữ liệu phải giữ nguyên. Nếu một sự kiện chỉ được phát một lần, cần kiểm tra số lần phát thay vì chỉ kiểm tra sự kiện có xuất hiện.

### Then không nên mô tả cách triển khai

Đặc tả nghiệp vụ nên nói kết quả cần có, không áp đặt cơ chế nội bộ nếu yêu cầu không quy định:

- Nên viết: “Then số dư khả dụng giảm 100.000 đồng”.
- Tránh viết: “Then hệ thống gọi hàm updateBalance() với tham số 100000”.

Nếu hợp đồng tích hợp hoặc giao thức là đối tượng kiểm thử, tên endpoint, mã phản hồi và cấu trúc thông điệp có thể là kết quả cần kiểm tra. Hãy chỉ đưa chi tiết đó vào khi nó thuộc yêu cầu của thành phần đang kiểm thử.

## 5. And và But: nối các điều kiện và kết quả

And và But nối thêm một điều kiện hoặc kết quả vào phần Given, When hoặc Then gần nhất. Chúng giúp tránh lặp lại từ khóa và làm kịch bản dễ đọc.

~~~gherkin
Scenario: Từ chối mã ưu đãi đã hết hạn
  Given khách hàng có giỏ hàng hợp lệ
  And mã ưu đãi đã hết hạn
  When khách hàng áp dụng mã ưu đãi
  Then hệ thống từ chối mã
  And tổng tiền không thay đổi
  But giỏ hàng vẫn được giữ nguyên
~~~

Trong ví dụ này:

- And sau Given bổ sung dữ kiện về mã.
- And sau Then bổ sung kết quả cần xác minh.
- But nhấn mạnh một kết quả quan trọng không xảy ra: giỏ hàng không bị xóa hoặc thay đổi.

And và But không tạo ra một loại logic mới. Chúng kế thừa vai trò của phần mà chúng nối vào. Không dùng But chỉ để tạo điểm nhấn văn phong; nội dung vẫn phải là một điều kiện hoặc kết quả có thể kiểm chứng.

## 6. Background: dùng chung bối cảnh cho nhiều kịch bản

Background xác định các điều kiện chung áp dụng cho mọi Scenario trong cùng một Feature. Nó hữu ích khi nhiều ví dụ cùng cần một bối cảnh, chẳng hạn khách hàng đã có tài khoản và giỏ hàng đang mở.

~~~gherkin
Feature: Áp dụng ưu đãi thành viên

  Background:
    Given khách hàng đã đăng nhập
    And giỏ hàng có giá trị hàng hóa 500000 đồng

  Scenario: Khách hàng Gold được giảm giá
    Given khách hàng có hạng Gold
    When khách hàng xem tổng tiền
    Then mức giảm thành viên là 50000 đồng

  Scenario: Khách hàng Silver không được giảm giá Gold
    Given khách hàng có hạng Silver
    When khách hàng xem tổng tiền
    Then mức giảm thành viên là 0 đồng
~~~

Background nên ngắn và chứa bối cảnh thật sự chung. Nếu mỗi Scenario cần một bối cảnh khác nhau hoặc Background chứa quá nhiều bước, hãy chuyển dữ liệu riêng về Given của từng Scenario. Điều này giúp từng ví dụ có thể được đọc và hiểu độc lập.

Không dùng Background để giấu những tiền điều kiện quan trọng. Người đọc vẫn cần nhận ra các yếu tố quyết định kết quả của từng tình huống.

## 7. Scenario Outline và Examples: kiểm tra nhiều bộ dữ liệu

Scenario Outline cho phép mô tả một mẫu hành vi rồi chạy mẫu đó với nhiều dòng dữ liệu trong Examples. Phương pháp này phù hợp khi cấu trúc điều kiện và kết quả giống nhau, chỉ thay đổi dữ liệu.

~~~gherkin
Feature: Tính mức giảm thành viên

  Scenario Outline: Tính mức giảm theo hạng và giá trị hàng hóa
    Given khách hàng có hạng "<hang>"
    And giá trị hàng hóa là <gia_tri> đồng
    When hệ thống tính mức giảm thành viên
    Then mức giảm là <muc_giam> đồng

    Examples:
      | hang   | gia_tri | muc_giam |
      | Gold   | 500000  | 50000    |
      | Gold   | 1200000 | 100000   |
      | Silver | 500000  | 0        |
~~~

Mỗi dòng Examples là một lần thực thi với bộ giá trị tương ứng. Cần bảo đảm từng dòng có expected đúng theo quy tắc đã xác nhận.

### Khi nào nên dùng Scenario Outline?

- Nhiều trường hợp có cùng cấu trúc hành vi.
- Dữ liệu đầu vào và expected thay đổi theo một quy tắc rõ ràng.
- Các trường hợp cùng cần kiểm tra một mục tiêu.

### Khi nào nên tách Scenario?

- Các đường đi có hành động hoặc kết quả khác nhau đáng kể.
- Một trường hợp cần tiền điều kiện riêng phức tạp.
- Các nhánh có cách xử lý ngoại lệ khác nhau.
- Bảng Examples trở nên khó đọc hoặc chứa quá nhiều cột ít liên quan.

Không nên dùng Scenario Outline để nhồi mọi tổ hợp dữ liệu vào một bảng lớn. Với nhiều điều kiện kết hợp, bảng quyết định có thể phù hợp hơn để phân tích trước khi chọn các ví dụ đại diện.

## 8. Từ quy tắc nghiệp vụ đến ví dụ Given, When, Then

Để viết kịch bản có căn cứ, hãy đi từ quy tắc đã xác nhận:

1. Tách quy tắc thành điều kiện, hành động và kết quả.
2. Xác định dữ liệu, trạng thái và vai trò cần có trước hành động.
3. Chọn một sự kiện hoặc hành động chính.
4. Xác định kết quả quan sát được và các tác động không mong muốn cần ngăn chặn.
5. Viết một ví dụ cụ thể cho mỗi đường đi quan trọng.
6. Đối chiếu với nguồn yêu cầu và kiểm tra tính nhất quán của dữ liệu.

### Ví dụ: quy tắc thanh toán

Giả sử yêu cầu đã xác nhận:

- Đơn hàng ở trạng thái Chờ thanh toán.
- Khi nhà cung cấp xác nhận thanh toán thành công, đơn chuyển sang Đã xác nhận.
- Một giao dịch chỉ được ghi nhận thành công một lần.
- Nếu cùng một thông báo thành công được gửi lại, hệ thống không tạo thêm giao dịch hoặc đơn mới.

Kịch bản cho thông báo thành công lần đầu:

~~~gherkin
Feature: Xác nhận thanh toán đơn hàng

  Scenario: Xác nhận đơn sau khi thanh toán thành công
    Given đơn hàng DH-100 đang ở trạng thái Chờ thanh toán
    And chưa có giao dịch thanh toán thành công cho đơn hàng
    When nhà cung cấp gửi thông báo thanh toán thành công cho giao dịch GD-100
    Then đơn hàng DH-100 chuyển sang trạng thái Đã xác nhận
    And hệ thống ghi nhận giao dịch GD-100 đúng một lần
~~~

Kịch bản cho thông báo lặp:

~~~gherkin
  Scenario: Không ghi nhận trùng khi nhận lại thông báo thanh toán
    Given đơn hàng DH-100 đã ở trạng thái Đã xác nhận
    And giao dịch GD-100 đã được ghi nhận thành công
    When nhà cung cấp gửi lại thông báo thành công cho giao dịch GD-100
    Then đơn hàng DH-100 vẫn ở trạng thái Đã xác nhận
    And hệ thống vẫn chỉ có một bản ghi thành công cho giao dịch GD-100
~~~

Hai kịch bản có cùng đối tượng nghiệp vụ nhưng kiểm tra hai tình huống khác nhau. Kịch bản thứ hai không chỉ kiểm tra phản hồi thành công; nó xác minh tính idempotent của xử lý thông báo theo quy tắc đã nêu.

### Ví dụ: nhánh bị từ chối

~~~gherkin
Scenario: Không xác nhận đơn khi thanh toán bị từ chối
  Given đơn hàng DH-200 đang ở trạng thái Chờ thanh toán
  And chưa có giao dịch thanh toán thành công
  When nhà cung cấp thông báo giao dịch bị từ chối
  Then đơn hàng không chuyển sang trạng thái Đã xác nhận
  And không có bản ghi thanh toán thành công cho giao dịch
~~~

Expected result ở Then thể hiện cả điều phải giữ nguyên và tác động bị cấm. Nếu yêu cầu còn quy định giải phóng hàng đã giữ hoặc thông báo cho khách hàng, có thể bổ sung các kết quả đó.

## 9. Viết kịch bản rõ ràng và dễ duy trì

Một kịch bản Given, When, Then tốt thường có các đặc điểm:

- **Tập trung một hành vi:** kịch bản có một mục tiêu nghiệp vụ rõ ràng.
- **Dữ liệu cụ thể:** giá trị và trạng thái đủ để tái lập.
- **Điều kiện có ý nghĩa:** Given chỉ chứa các tiền điều kiện liên quan.
- **Sự kiện rõ ràng:** When nêu hành động hoặc sự kiện kích hoạt.
- **Kết quả quan sát được:** Then không dùng từ mơ hồ như “đúng”, “tốt” hoặc “thành công” mà không giải thích.
- **Ngôn ngữ nghiệp vụ:** người làm nghiệp vụ có thể hiểu mà không cần biết chi tiết mã nguồn.
- **Có thể truy vết:** Scenario hoặc Feature liên kết với yêu cầu, quy tắc hoặc tiêu chí chấp nhận.

### Tránh các anti-pattern thường gặp

| Cách viết chưa tốt | Vấn đề | Cách cải thiện |
|---|---|---|
| Given người dùng ở màn hình trang chủ | Thiếu dữ liệu và trạng thái nghiệp vụ | Nêu vai trò, trạng thái và dữ liệu liên quan |
| When nhấn nút xanh | Phụ thuộc bố cục giao diện | Mô tả hành động nghiệp vụ; chỉ giữ thao tác UI trong test giao diện |
| When nhập dữ liệu, lưu, đăng xuất và đăng nhập lại | Quá nhiều hành động trong một bước | Tách theo mục tiêu hoặc mô tả rõ chuỗi sự kiện cần kiểm tra |
| Then xử lý thành công | Không có tiêu chí pass/fail | Nêu trạng thái, giá trị và tác động cụ thể |
| Given hệ thống chạy đúng | Tiền điều kiện dựa trên kết luận cần kiểm tra | Thiết lập trạng thái ban đầu có thể xác minh |
| Background chứa toàn bộ quy trình | Che giấu điều kiện và khó hiểu từng Scenario | Chỉ giữ dữ kiện thực sự chung |
| Scenario Outline có nhiều tổ hợp không liên quan | Khó đọc và khó truy vết | Chia nhóm theo hành vi hoặc dùng bảng quyết định |
| Then gọi tên hàm nội bộ | Gắn đặc tả nghiệp vụ với triển khai | Mô tả kết quả bên ngoài; dùng chi tiết nội bộ khi kiểm thử hợp đồng kỹ thuật |

### Tránh viết kịch bản quá dài

Nếu một Scenario có nhiều bước Given, nhiều hành động When và hàng loạt Then cho các mục tiêu khác nhau, hãy xem xét tách kịch bản. Mỗi Scenario nên mô tả một ví dụ dễ hiểu từ bối cảnh đến kết quả.

Không cần tách máy móc mọi Then thành Scenario riêng. Nhiều kết quả có thể cùng thuộc một hành vi, ví dụ trạng thái đơn, bản ghi giao dịch và thông báo xác nhận sau một lần thanh toán. Hãy giữ chúng cùng nhau khi chúng là các phần của cùng tiêu chí chấp nhận.

## 10. Gắn ví dụ với test case và khả năng truy vết

Đặc tả bằng ví dụ có thể là nguồn tạo test case tự động hoặc tài liệu trao đổi giữa các vai trò. Dù thực thi tự động hay thủ công, mỗi Scenario nên có dấu vết tới yêu cầu và kết quả kiểm thử.

Một bảng liên kết có thể gồm:

| Feature / Scenario | Yêu cầu hoặc quy tắc | Dữ liệu | Expected chính |
|---|---|---|---|
| Xác nhận thanh toán / Thành công lần đầu | PAY-01 | Đơn Chờ thanh toán, giao dịch thành công | Đơn Đã xác nhận, một giao dịch được ghi nhận |
| Xác nhận thanh toán / Thông báo lặp | PAY-02 | Giao dịch đã ghi nhận, thông báo gửi lại | Không tạo bản ghi trùng |
| Xác nhận thanh toán / Bị từ chối | PAY-03 | Đơn Chờ thanh toán, giao dịch bị từ chối | Đơn chưa xác nhận, không có thanh toán thành công |

Khi một quy tắc thay đổi:

1. Xác định Feature và Scenario liên quan.
2. Kiểm tra Given, When, Then có còn phản ánh đúng quy tắc không.
3. Cập nhật dữ liệu Examples và expected result nếu bị ảnh hưởng.
4. Chạy lại các Scenario liên quan và lưu kết quả.
5. Cập nhật phiên bản nguồn và dấu vết thay đổi.

Không sửa Scenario chỉ để làm cho kiểm thử tự động pass. Mọi thay đổi expected phải có căn cứ từ yêu cầu hoặc quyết định nghiệp vụ đã được xác nhận.

## 11. Tổ chức kịch bản Gherkin trong dự án

Gherkin là một ngôn ngữ đặc tả dạng văn bản có cú pháp từ khóa để mô tả Feature, Rule, Background, Scenario, Scenario Outline và Examples. Các công cụ BDD có thể đọc tệp Gherkin rồi ánh xạ từng bước sang mã thực thi.

Một tệp có thể tổ chức như sau:

~~~gherkin
Feature: Quản lý ưu đãi thành viên
  Rule: Chỉ khách hàng Gold được giảm 10% giá trị hàng hóa

  Background:
    Given khách hàng đã đăng nhập

  Scenario: Khách hàng Gold nhận ưu đãi
    Given khách hàng có hạng Gold
    And giá trị hàng hóa là 500000 đồng
    When khách hàng xem tổng tiền
    Then mức giảm thành viên là 50000 đồng

  Scenario: Khách hàng Silver không nhận ưu đãi Gold
    Given khách hàng có hạng Silver
    And giá trị hàng hóa là 500000 đồng
    When khách hàng xem tổng tiền
    Then mức giảm thành viên là 0 đồng
~~~

Trong cấu trúc này:

- **Feature** nêu khả năng nghiệp vụ đang mô tả.
- **Rule** nêu quy tắc nghiệp vụ chi phối các ví dụ.
- **Background** thiết lập bối cảnh chung.
- **Scenario** mô tả một ví dụ cụ thể.
- **Given, When, Then** chia bối cảnh, hành động và kết quả.

Các bước Gherkin cần được ánh xạ tới định nghĩa bước (step definitions) rõ ràng. Một định nghĩa bước nên tái sử dụng khi ý nghĩa nghiệp vụ giống nhau, không chỉ vì câu chữ tình cờ giống nhau. Tránh tạo một step chung quá rộng, chứa nhiều nhánh logic ẩn khiến người đọc không biết kịch bản thực sự đang làm gì.

Đặc tả bằng ví dụ không bắt buộc phải chạy tự động. Nhóm có thể dùng cấu trúc này để review yêu cầu, chuẩn bị dữ liệu và thực hiện kiểm thử thủ công. Nếu tự động hóa, cần quản lý dữ liệu, môi trường và trạng thái ban đầu để kịch bản chạy ổn định.

## 12. Checklist trước khi duyệt một Scenario

- [ ] Scenario có tên mô tả hành vi và kết quả cần kiểm tra.
- [ ] Given mô tả đủ trạng thái, vai trò và dữ liệu ban đầu.
- [ ] When xác định một hành động hoặc sự kiện kích hoạt rõ ràng.
- [ ] Then nêu kết quả quan sát được và tiêu chí pass/fail.
- [ ] And và But nối đúng phần logic mà chúng bổ sung.
- [ ] Background chỉ chứa bối cảnh thật sự dùng chung.
- [ ] Scenario Outline và Examples chỉ dùng khi các trường hợp có cùng cấu trúc hành vi.
- [ ] Kịch bản tập trung vào nghiệp vụ, không phụ thuộc chi tiết UI không cần thiết.
- [ ] Expected result có nguồn từ quy tắc hoặc oracle đã xác nhận.
- [ ] Các tác động phụ quan trọng và tác động bị cấm được mô tả.
- [ ] Scenario liên kết được với yêu cầu, quy tắc và test case.
- [ ] Các điểm mơ hồ được làm rõ thay vì tự giả định.

## Kết luận

Given, When, Then tạo một cấu trúc dễ đọc để mô tả bối cảnh, hành động và kết quả của một ví dụ nghiệp vụ. Given thiết lập tiền điều kiện, When nêu sự kiện kích hoạt và Then xác định bằng chứng cần quan sát. Khi kết hợp đúng với And, But, Background, Scenario Outline và Examples, nhóm có thể trao đổi yêu cầu rõ ràng, tạo test case có expected cụ thể và duy trì khả năng truy vết trong suốt quá trình thay đổi sản phẩm.
