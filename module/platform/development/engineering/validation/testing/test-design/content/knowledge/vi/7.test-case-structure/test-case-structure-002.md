# Ghi điều kiện trước và trạng thái khởi tạo tối thiểu

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case chỉ có thể cho kết quả đáng tin khi điều kiện chạy và dữ liệu ban đầu được xác định rõ. Cùng một thao tác có thể cho kết quả khác nhau tùy người dùng có quyền gì, đối tượng đang ở trạng thái nào, dữ liệu liên quan ra sao và hệ thống đang chạy trong môi trường nào. Nếu những điều kiện này chỉ được ngầm hiểu, người thực hiện có thể chuẩn bị dữ liệu khác nhau, khiến test khó tái hiện hoặc báo lỗi không đúng nguyên nhân.

Điều kiện trước (preconditions) mô tả những điều phải đúng trước khi bắt đầu bước hành động của test. Trạng thái khởi tạo (initial state) mô tả tình trạng cụ thể của đối tượng và dữ liệu tại thời điểm đó. Ghi rõ hai phần giúp test case có thể được chuẩn bị nhất quán, chạy độc lập và liên kết với kết quả mong đợi.

## 1. Phân biệt điều kiện trước và trạng thái khởi tạo

Hai khái niệm có liên quan nhưng không đồng nghĩa:

- **Điều kiện trước (precondition):** tập hợp điều kiện về tác nhân, quyền, môi trường, cấu hình, dịch vụ phụ thuộc và bối cảnh cần thỏa mãn trước khi thực hiện test.
- **Trạng thái khởi tạo (initial state):** dữ liệu và trạng thái cụ thể của các đối tượng liên quan ngay trước hành động được kiểm thử.

Ví dụ với test đặt hàng:

| Nội dung | Phân loại | Lý do |
|---|---|---|
| Người dùng đã đăng nhập | Điều kiện trước | Xác định ngữ cảnh xác thực trước khi đặt hàng |
| Người dùng có quyền mua hàng | Điều kiện trước | Xác định quyền của tác nhân |
| Dịch vụ đặt hàng đang hoạt động trong môi trường test | Điều kiện trước | Xác định khả năng thực hiện test |
| Đơn hàng ORD-TEST-001 đang ở trạng thái DRAFT | Trạng thái khởi tạo | Là trạng thái cụ thể của đối tượng cần kiểm thử |
| Giỏ hàng chứa 2 sản phẩm A | Trạng thái khởi tạo | Là dữ liệu cụ thể tại thời điểm bắt đầu |
| Sản phẩm A có 5 đơn vị khả dụng | Trạng thái khởi tạo | Là dữ liệu nền ảnh hưởng đến quyết định đặt hàng |

Một số điều kiện có thể được diễn đạt theo cả hai góc nhìn. “Người dùng có quyền đặt hàng” là điều kiện trước ở mức khái quát; “tài khoản U-TEST-01 có role CUSTOMER và quyền order:create” mô tả cách điều kiện đó được thiết lập trong môi trường test. Khi viết test case, cần đủ cụ thể để người khác có thể xác minh, nhưng không cần lặp lại cùng thông tin ở nhiều trường.

### Không nhầm điều kiện trước với bước thực hiện

Điều kiện trước phải đúng trước khi test bắt đầu thực hiện hành động chính. Bước thực hiện mô tả thao tác mà test muốn kiểm tra. Ví dụ:

- “Người dùng đã đăng nhập” là điều kiện trước.
- “Mở trang giỏ hàng” có thể là bước chuẩn bị hoặc thao tác điều hướng.
- “Nhấn Đặt hàng” là hành động chính nếu mục tiêu test là kiểm tra việc tạo đơn.

Nếu mục tiêu test là kiểm tra luồng đăng nhập, việc đăng nhập không thể được giả định là điều kiện trước. Nó chính là hành động cần kiểm thử. Một bước có thể là điều kiện trước trong test này nhưng là hành động trong test khác; vai trò phụ thuộc vào mục tiêu.

## 2. Xác định điều kiện trước cần thiết

Để tìm preconditions, hãy đọc yêu cầu và hỏi điều gì phải đúng để hành động được thực hiện trong đúng phạm vi. Xem xét các nhóm sau:

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| Tác nhân | Ai thực hiện test? | Khách hàng, quản trị viên, nhân viên hỗ trợ |
| Xác thực và quyền | Người dùng đã xác thực và có quyền cần thiết chưa? | Tài khoản có quyền order:create |
| Môi trường | Test chạy ở môi trường nào và có cấu hình gì? | Staging với cổng thanh toán sandbox |
| Dịch vụ phụ thuộc | Thành phần ngoài nào cần sẵn sàng? | Dịch vụ tồn kho phản hồi được |
| Dữ liệu nền | Có dữ liệu tham chiếu cần tồn tại trước không? | Sản phẩm A đang được bán |
| Tính năng và cấu hình | Cờ tính năng hoặc chính sách nào phải được bật? | Chức năng đặt hàng trực tuyến được bật |
| Thời gian | Có điều kiện về ngày, giờ hoặc thời hạn không? | Đơn còn trong thời hạn thanh toán |
| Trạng thái liên quan | Đối tượng liên quan phải ở giai đoạn nào? | Tài khoản đang hoạt động |

Không đưa tất cả nhóm vào mọi test case. Chỉ ghi điều kiện ảnh hưởng đến tính hợp lệ của kịch bản hoặc kết quả. Ví dụ, test kiểm tra phép tính tổng tiền có thể không cần mô tả chi tiết trạng thái dịch vụ email nếu email không tham gia luồng đó.

### Viết điều kiện trước có thể kiểm tra được

Tránh các mô tả mơ hồ:

| Mô tả chưa đủ rõ | Mô tả có thể xác minh |
|---|---|
| Người dùng hợp lệ | Tài khoản U-TEST-01 đã xác thực, đang hoạt động và có quyền order:create |
| Sản phẩm sẵn sàng | Sản phẩm SKU-A đang được bán và có 5 đơn vị khả dụng trong kho WH-01 |
| Hệ thống sẵn sàng | API đặt hàng của môi trường staging truy cập được và cấu hình sandbox đang hoạt động |
| Đơn hàng hợp lệ | Đơn ORD-TEST-001 thuộc người dùng U-TEST-01, đang ở trạng thái DRAFT |
| Chưa hết hạn | Thời điểm kiểm thử nằm trước thời hạn thanh toán được thiết lập cho đơn |

Không cần ghi thông tin bí mật như mật khẩu thật, token hoặc dữ liệu cá nhân thật vào test case. Dùng tài khoản, dữ liệu giả lập và cơ chế cấp thông tin xác thực được phê duyệt cho môi trường test.

## 3. Mô tả trạng thái khởi tạo tối thiểu nhưng đủ

Trạng thái khởi tạo phải chứa những dữ liệu có ảnh hưởng đến nhánh xử lý, kết quả mong đợi hoặc tác dụng phụ mà test đang kiểm tra. “Tối thiểu” có nghĩa là chỉ chuẩn bị những gì cần thiết để kịch bản có ý nghĩa và có thể tái hiện; không có nghĩa là bỏ qua một dữ liệu quan trọng.

Ví dụ, để kiểm tra đơn hàng bị từ chối do không đủ hàng:

**Điều kiện trước:** Người dùng U-TEST-01 đã xác thực và có quyền đặt hàng.

**Trạng thái khởi tạo:**

- Giỏ hàng chứa 2 đơn vị SKU-A.
- Kho WH-01 chỉ có 1 đơn vị SKU-A khả dụng.
- Chưa có đơn hàng nào được tạo cho yêu cầu thử nghiệm.

Không cần tạo thêm lịch sử mua hàng, địa chỉ giao hàng phụ hoặc hàng chục sản phẩm khác nếu chúng không ảnh hưởng đến quy tắc đang kiểm tra. Tuy nhiên, nếu hệ thống bắt buộc có địa chỉ giao hàng mới cho phép đặt đơn, địa chỉ hợp lệ phải được đưa vào trạng thái chuẩn bị hoặc điều kiện trước.

### Các thành phần thường có trong initial state

- **Định danh đối tượng:** mã người dùng, mã đơn, mã sản phẩm hoặc mã giao dịch.
- **Trạng thái nghiệp vụ:** DRAFT, PENDING_PAYMENT, ACTIVE hoặc trạng thái được quy định.
- **Thuộc tính ảnh hưởng đến kết quả:** số lượng, số dư, giá, quyền sở hữu, ngày hết hạn.
- **Quan hệ giữa đối tượng:** đơn thuộc người dùng nào, dòng hàng tham chiếu sản phẩm nào.
- **Dữ liệu liên quan:** tồn kho, hạn mức, cấu hình hoặc bản ghi tham chiếu.
- **Điều kiện không tồn tại:** chưa có giao dịch, chưa có bản ghi hoặc chưa có sự kiện thành công nếu điều đó là một phần của kịch bản.

Trạng thái “không có bản ghi” cũng là một phần của initial state. Ví dụ, test tạo tài khoản với email mới cần xác nhận email đó chưa được sử dụng trước khi gửi yêu cầu đăng ký.

## 4. Chọn mức thiết lập phù hợp với cấp kiểm thử

Cách chuẩn bị dữ liệu phụ thuộc vào mục tiêu và ranh giới của test. Không có một phương thức thiết lập phù hợp cho mọi cấp.

| Cấp kiểm thử | Cách thiết lập thường dùng | Điều cần chú ý |
|---|---|---|
| Unit test | Fixture nhỏ, object builder, mock hoặc stub cho phụ thuộc | Chỉ chuẩn bị trạng thái cần thiết của đơn vị đang kiểm tra |
| Integration test | API thiết lập, factory dữ liệu, database test hoặc container dịch vụ | Giữ các ranh giới tích hợp thật trong phạm vi cần xác minh |
| API test | Gọi API chuẩn bị dữ liệu hoặc seed dữ liệu được kiểm soát | Xác minh dữ liệu đã sẵn sàng trước khi gọi API mục tiêu |
| UI / end-to-end test | Tạo dữ liệu qua giao diện hoặc API hỗ trợ, sau đó thao tác qua UI | Tránh phụ thuộc vào dữ liệu dùng chung và thứ tự chạy test |
| Performance test | Bộ dữ liệu có quy mô, phân bố và trạng thái đại diện | Ghi rõ kích thước, cách sinh dữ liệu và mức tải |

Ví dụ, unit test cho quy tắc chuyển trạng thái có thể tạo trực tiếp một đối tượng đơn hàng ở trạng thái PENDING_PAYMENT. Test tích hợp cần xác minh dữ liệu được lưu và đọc qua ranh giới tích hợp thực tế. Test đầu cuối có thể tạo đơn qua API chuẩn bị rồi thực hiện thanh toán qua giao diện nếu mục tiêu là kiểm tra luồng người dùng thanh toán.

Nếu dùng truy cập cơ sở dữ liệu trực tiếp để thiết lập, hãy bảo đảm đó là cơ chế được phép ở cấp test tương ứng và không làm test bỏ qua chính ranh giới cần kiểm tra. Test nghiệm thu thường nên quan sát dữ liệu qua giao diện hoặc hợp đồng được hỗ trợ.

## 5. Quy trình chuẩn bị trạng thái ban đầu

Một quy trình rõ ràng giúp giảm lỗi do dữ liệu và làm cho test dễ chạy lại:

1. **Đọc mục tiêu test.** Xác định hành vi, nhánh quyết định hoặc chuyển tiếp cần kiểm tra.
2. **Liệt kê điều kiện bắt buộc.** Ghi tác nhân, quyền, môi trường và dịch vụ phụ thuộc.
3. **Xác định đối tượng liên quan.** Chỉ liệt kê những đối tượng có ảnh hưởng đến kết quả.
4. **Thiết lập dữ liệu nền.** Tạo hoặc chọn dữ liệu có định danh rõ ràng, giá trị xác định và quan hệ đúng.
5. **Đưa đối tượng về trạng thái yêu cầu.** Thiết lập trạng thái nguồn và các thuộc tính ảnh hưởng đến guard.
6. **Xác minh setup.** Đọc lại trạng thái qua kênh quan sát phù hợp trước khi thực hiện hành động chính.
7. **Ghi lại dữ liệu thực tế đã dùng.** Lưu mã định danh và các giá trị cần thiết để tái hiện.
8. **Thực hiện test.** Chỉ bắt đầu hành động chính khi setup đã đạt.
9. **Thu thập kết quả và dọn dẹp.** Lưu bằng chứng; xóa hoặc hoàn nguyên dữ liệu thử nghiệm theo chính sách môi trường.

Sơ đồ tổng quát:

~~~mermaid
flowchart TD
    A[Đọc mục tiêu và yêu cầu] --> B[Xác định preconditions]
    B --> C[Mô tả initial state tối thiểu]
    C --> D[Thiết lập dữ liệu và môi trường]
    D --> E{Setup đã được xác minh?}
    E -- Chưa --> F[Sửa setup hoặc đánh dấu BLOCKED]
    F --> D
    E -- Rồi --> G[Thực hiện hành động kiểm thử]
    G --> H[So sánh actual với expected]
    H --> I[Lưu bằng chứng]
    I --> J[Dọn dẹp hoặc hoàn nguyên]
~~~

Không tiếp tục kết luận lỗi sản phẩm nếu điều kiện trước chưa được đáp ứng. Hãy phân loại trường hợp đó là lỗi setup, môi trường hoặc test bị chặn tùy theo bằng chứng.

## 6. Viết preconditions và initial state trong test case

Nên tách thành hai trường để người thực hiện dễ đọc:

**Điều kiện trước**

- Môi trường và cấu hình.
- Tác nhân, trạng thái xác thực và quyền.
- Dịch vụ phụ thuộc.
- Điều kiện thời gian hoặc dữ liệu tham chiếu.

**Trạng thái khởi tạo**

- Mã đối tượng.
- Trạng thái và thuộc tính cụ thể.
- Dữ liệu liên quan và quan hệ.
- Những đối tượng hoặc tác dụng phụ chưa tồn tại trước hành động.

Mẫu có thể dùng:

~~~text
ID: TC-ORDER-005
Mục tiêu: Từ chối đặt hàng khi tồn kho không đủ
Yêu cầu: REQ-ORDER-02

Điều kiện trước:
  - Môi trường: staging, cấu hình kho thử nghiệm đã bật.
  - Tác nhân: U-TEST-01 đã đăng nhập và có quyền order:create.
  - Dịch vụ tồn kho và đặt hàng sẵn sàng.

Trạng thái khởi tạo:
  - Giỏ hàng CART-TEST-05 thuộc U-TEST-01.
  - Giỏ hàng có 2 đơn vị SKU-A.
  - Kho WH-01 có 1 đơn vị SKU-A khả dụng.
  - Không có đơn hàng được tạo từ CART-TEST-05.

Hành động:
  - Gửi yêu cầu đặt hàng từ giỏ CART-TEST-05.

Kết quả mong đợi:
  - Yêu cầu bị từ chối theo hợp đồng.
  - Không có đơn hàng mới được tạo.
  - Tồn kho khả dụng vẫn là 1.
  - Không phát sự kiện tạo đơn thành công.

Bằng chứng:
  - Phản hồi API.
  - Kết quả tra cứu đơn hàng.
  - Trạng thái tồn kho qua API nghiệp vụ.
~~~

Các mã và giá trị trong ví dụ chỉ minh họa. Test thực tế phải dùng mã, quy tắc và trạng thái được xác nhận trong sản phẩm.

## 7. Tránh trạng thái ngầm và dữ liệu dùng chung

Test phụ thuộc vào trạng thái ngầm thường chạy được trên máy người viết nhưng thất bại ở môi trường khác. Một số nguồn trạng thái ngầm phổ biến:

- Tài khoản hoặc bản ghi được tạo bởi test chạy trước.
- Dữ liệu mẫu thay đổi theo lần triển khai.
- Bộ đếm hoặc số thứ tự tăng dần giữa các lần chạy.
- Cấu hình cá nhân trên máy người thực hiện.
- Ngày giờ thực tế làm thay đổi điều kiện hết hạn.
- Thứ tự test hoặc dữ liệu còn sót từ lần chạy trước.
- Tài nguyên dùng chung bị một test khác cập nhật đồng thời.

Để giảm phụ thuộc:

- Mỗi test tạo hoặc chọn dữ liệu có định danh riêng.
- Không giả định test khác đã chạy trước.
- Không phụ thuộc vào thứ tự thực thi trừ khi đó là mục tiêu của test.
- Dùng đồng hồ giả lập hoặc mốc thời gian được kiểm soát khi kiểm tra timeout và hạn sử dụng.
- Khởi tạo lại dữ liệu có thể thay đổi trước mỗi lần chạy.
- Tách tài khoản, giỏ hàng, đơn hàng và tài nguyên giữa các test song song.
- Ghi rõ cấu hình và phiên bản dữ liệu nền.

### Dùng dữ liệu định danh riêng

Nếu nhiều test cùng dùng một email hoặc mã đơn cố định, một lần chạy có thể làm lần chạy tiếp theo thất bại vì dữ liệu đã tồn tại. Hãy dùng namespace, mã định danh dành riêng cho test hoặc cơ chế factory tạo dữ liệu duy nhất.

Không nên dựa vào giá trị ngẫu nhiên mà không lưu lại. Nếu mã được sinh tự động, test cần ghi nhận mã thực tế để truy vết và kiểm tra kết quả.

## 8. Kiểm tra setup trước khi thực hiện hành động chính

Setup có thể thất bại giống như sản phẩm. Ví dụ, test cần một tài khoản có quyền nhưng dữ liệu seed không gán quyền đúng. Nếu test tiếp tục gọi API đặt hàng rồi báo sản phẩm từ chối, kết luận sẽ sai nguyên nhân.

Trước hành động chính, xác minh các điều kiện quan trọng:

- Tài khoản đúng và có quyền cần thiết.
- Đối tượng tồn tại và thuộc đúng chủ sở hữu.
- Trạng thái hiện tại đúng trạng thái nguồn.
- Giá trị biên hoặc số dư/tồn kho có đúng giá trị dự kiến.
- Không có bản ghi trùng hoặc tác dụng phụ cũ làm nhiễu.
- Dịch vụ phụ thuộc và cấu hình ở trạng thái phù hợp.

Nếu setup không đạt, test nên dừng ở bước chuẩn bị và báo rõ điều kiện nào không thỏa. Không ghi nhận đó là lỗi của hành động đang được kiểm tra.

Một cách viết rõ ràng:

~~~text
Setup assertion:
  account.status == ACTIVE
  account.permissions contains "order:create"
  cart.ownerId == account.id
  inventory.available(SKU-A, WH-01) == 1
  no order exists for test correlation key

Nếu bất kỳ điều kiện nào sai:
  Dừng test với trạng thái BLOCKED/SETUP_FAILED.
~~~

## 9. Tính cô lập, dọn dẹp và khả năng chạy lại

Một test tốt cần kiểm soát tác động của chính nó lên môi trường. Sau khi chạy, dữ liệu có thể còn lại và ảnh hưởng test sau. Có thể chọn một trong các chiến lược:

- **Tạo dữ liệu mới cho mỗi lần chạy:** phù hợp khi có thể tạo dữ liệu nhanh và dữ liệu không cần giữ lâu.
- **Hoàn nguyên trạng thái:** khôi phục đối tượng về snapshot ban đầu khi môi trường cho phép.
- **Giao dịch có rollback:** hữu ích cho một số test dữ liệu hoặc tích hợp, nhưng cần lưu ý tác động ngoài giao dịch.
- **Dọn dẹp theo namespace:** xóa các bản ghi có mã test hoặc correlation ID riêng.
- **Môi trường dùng một lần:** tạo môi trường hoặc container mới cho một nhóm test.

Không giả định rollback cơ sở dữ liệu sẽ hoàn tác email, webhook, giao dịch thanh toán hoặc sự kiện đã gửi ra ngoài. Các tác dụng phụ bên ngoài cần sandbox, fake endpoint hoặc quy trình bù trừ riêng.

Test cũng cần có thể chạy lại. Một test chỉ chạy được một lần vì dữ liệu bị tiêu thụ hoặc trạng thái không được khôi phục sẽ khó dùng cho hồi quy. Hãy xác định rõ điều kiện dọn dẹp và cách tái tạo trạng thái ban đầu.

## 10. Trường hợp thời gian và thao tác đồng thời

Một số preconditions phụ thuộc thời gian:

- Phiên đăng nhập còn hiệu lực.
- Đơn chưa đến hạn thanh toán.
- Mã xác minh chưa hết hạn.
- Hạn mức được làm mới theo chu kỳ.
- Tác vụ nền đã hoàn tất trước khi hành động tiếp theo bắt đầu.

Để test ổn định, hãy thiết lập mốc thời gian rõ ràng và dùng đồng hồ được kiểm soát nếu hệ thống hỗ trợ. Tránh dùng “ngày hôm nay” hoặc “chờ một lúc” mà không nêu thời điểm và thời hạn.

Với test đồng thời, initial state phải xác định tài nguyên dùng chung và giá trị ban đầu. Ví dụ, để kiểm tra hai khách hàng cùng mua sản phẩm chỉ còn một đơn vị, trạng thái ban đầu cần nêu rõ tồn kho là 1, cả hai giỏ hàng có sản phẩm đó và hai yêu cầu được gửi trong điều kiện cạnh tranh đã xác định.

Khi chạy test song song, mỗi test cần có dữ liệu độc lập hoặc cơ chế đồng bộ có chủ đích. Nếu nhiều test cùng sửa một bản ghi, kết quả có thể phụ thuộc vào thứ tự ngẫu nhiên.

## 11. Các lỗi thường gặp khi ghi điều kiện trước

1. **Ghi điều kiện quá chung.** “Người dùng hợp lệ” không cho biết tài khoản, quyền và trạng thái cần có.
2. **Đưa hành động kiểm thử vào precondition.** Nếu mục tiêu là kiểm tra đăng nhập, không thể giả định người dùng đã đăng nhập.
3. **Bỏ qua dữ liệu liên quan.** Test kiểm tra đặt hàng nhưng không ghi tồn kho, quyền sở hữu giỏ hàng hoặc trạng thái sản phẩm.
4. **Chuẩn bị quá nhiều dữ liệu.** Fixture lớn làm test chậm, khó hiểu và có thêm nhiều nguyên nhân thất bại.
5. **Dùng dữ liệu còn sót.** Test phụ thuộc vào lần chạy trước nên không tái hiện được.
6. **Không xác minh setup.** Khi setup sai, lỗi bị quy nhầm cho sản phẩm.
7. **Dùng chung tài nguyên giữa test song song.** Các test có thể ghi đè trạng thái của nhau.
8. **Không kiểm soát thời gian và cấu hình.** Test hết hạn hoặc chạy với feature flag khác nhau.
9. **Dọn dẹp không đầy đủ.** Dữ liệu hoặc tác dụng phụ còn lại làm nhiễu lần chạy sau.
10. **Ghi chi tiết nội bộ không cần thiết.** Test nghiệm thu bị ràng buộc vào tên bảng hoặc cách seed dữ liệu thay vì điều kiện nghiệp vụ có thể quan sát.

## 12. Checklist trước khi chạy test case

- [ ] Mục tiêu test và hành động chính được xác định rõ.
- [ ] Preconditions chỉ gồm điều kiện phải đúng trước hành động.
- [ ] Initial state nêu rõ đối tượng, trạng thái, dữ liệu và quan hệ có ảnh hưởng.
- [ ] Dữ liệu khởi tạo là tối thiểu nhưng đủ để kích hoạt đúng kịch bản.
- [ ] Tác nhân, quyền, môi trường và dịch vụ phụ thuộc đã được xác minh.
- [ ] Không phụ thuộc vào test chạy trước hoặc dữ liệu dùng chung không kiểm soát.
- [ ] Mã định danh và dữ liệu cần thiết được ghi lại để tái hiện.
- [ ] Thời gian, cấu hình và điều kiện đồng thời được kiểm soát nếu có liên quan.
- [ ] Setup được xác minh trước khi thực hiện hành động chính.
- [ ] Có chiến lược dọn dẹp hoặc hoàn nguyên phù hợp.
- [ ] Khi setup không đạt, test báo lỗi chuẩn bị hoặc bị chặn thay vì kết luận sai về sản phẩm.

## 13. Bài tập áp dụng

Một test cần xác minh người dùng có thể hủy đơn hàng khi đơn đang chờ thanh toán. Hãy viết hai phần riêng:

**Điều kiện trước**

- Xác định môi trường và dịch vụ cần có.
- Xác định loại tài khoản, trạng thái xác thực và quyền cần thiết.
- Xác định chính sách thời gian có ảnh hưởng đến việc hủy.

**Trạng thái khởi tạo**

- Tạo mã người dùng và mã đơn dành riêng cho test.
- Thiết lập đơn thuộc đúng người dùng và đang ở trạng thái chờ thanh toán.
- Xác định dữ liệu hàng đã giữ, nếu chính sách có giữ hàng.
- Xác nhận đơn chưa bị hủy và chưa có yêu cầu vận chuyển.

Sau đó:

1. Viết bước chuẩn bị để tạo trạng thái ban đầu.
2. Viết assertion xác minh setup trước khi hủy.
3. Ghi hành động hủy và expected result.
4. Xác định tác dụng phụ cần kiểm tra, chẳng hạn giải phóng hàng đúng một lần.
5. Viết cách dọn dẹp hoặc hoàn nguyên dữ liệu để test có thể chạy lại.
6. Thử mô tả trường hợp setup sai và cách test phải báo BLOCKED/SETUP_FAILED.

**Tiêu chí tự đánh giá:** Người khác có thể chuẩn bị cùng một trạng thái mà không phải đoán; trạng thái ban đầu đủ để kích hoạt kịch bản; dữ liệu không phụ thuộc test khác; setup được xác minh; hành động và kết quả được phân biệt; test có thể chạy lại trong môi trường được kiểm soát.

Ghi điều kiện trước và trạng thái khởi tạo tối thiểu giúp mỗi test case bắt đầu từ một bối cảnh rõ ràng. Khi tác nhân, quyền, môi trường, dữ liệu và trạng thái nguồn được mô tả vừa đủ, người thực hiện có thể tái tạo kịch bản, phân biệt lỗi setup với lỗi sản phẩm và tạo ra bằng chứng kiểm thử nhất quán.
