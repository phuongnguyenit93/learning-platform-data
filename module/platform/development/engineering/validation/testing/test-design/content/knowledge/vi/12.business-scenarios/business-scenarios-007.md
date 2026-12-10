# Chọn điểm quan sát cho từng mốc quan trọng

Một kịch bản nghiệp vụ thường đi qua nhiều bước, nhiều vai trò và có thể liên quan đến nhiều hệ thống. Người dùng tạo yêu cầu, hệ thống kiểm tra dữ liệu, người quản lý phê duyệt, dịch vụ bên ngoài xử lý giao dịch rồi hệ thống cập nhật kết quả. Nếu chỉ quan sát màn hình cuối cùng, nhóm kiểm thử có thể biết quy trình thành công hay thất bại nhưng không xác định được bước nào đã sai, dữ liệu nào bị cập nhật sai hoặc tác động phụ nào đã xảy ra.

Vì vậy, khi thiết kế test theo kịch bản nghiệp vụ, cần chọn các **điểm quan sát (observation points/checkpoints)** tại những mốc có ý nghĩa. Mỗi điểm quan sát xác định điều gì cần được xác minh, ở đâu có thể lấy bằng chứng và kết quả nào chứng minh quy tắc nghiệp vụ đã được thực hiện đúng. Chọn điểm quan sát phù hợp giúp test có khả năng phát hiện lỗi, khoanh vùng nguyên nhân và truy vết mà không phải kiểm tra mọi chi tiết kỹ thuật ở mọi bước.

Trong **VALIDATION_TESTING_TEST_DESIGN**, một kịch bản tốt phải liên kết được mục tiêu nghiệp vụ, điều kiện ban đầu, hành động, kết quả kỳ vọng và bằng chứng. Bài viết này trình bày cách xác định mốc quan trọng, chọn dữ liệu cần quan sát và tổ chức checkpoint trong các luồng đầu cuối.

## 1. Kịch bản nghiệp vụ và điểm quan sát

Kịch bản nghiệp vụ mô tả một mục tiêu mà người dùng hoặc hệ thống cần hoàn thành trong bối cảnh thực tế. Kịch bản thường gồm actor, mục tiêu, tiền điều kiện, dữ liệu, luồng chính, nhánh thay thế, ngoại lệ và kết quả cuối.

Ví dụ, kịch bản “Nhân viên gửi đề nghị chi phí và nhận khoản thanh toán” có thể đi qua các mốc:

1. Nhân viên tạo đề nghị và nhập các khoản chi.
2. Hệ thống xác thực dữ liệu và tiếp nhận đề nghị.
3. Quản lý xem xét và phê duyệt.
4. Kế toán xác nhận hồ sơ đủ điều kiện thanh toán.
5. Dịch vụ thanh toán xử lý giao dịch.
6. Hệ thống cập nhật kết quả và thông báo cho nhân viên.

Mỗi bước là một hành động hoặc sự kiện. Không phải bước nào cũng cần một checkpoint riêng. Điểm quan sát nên đặt tại nơi có một kết quả quan trọng cần xác nhận, chẳng hạn dữ liệu được chấp nhận, quyền được áp dụng, trạng thái chuyển đổi, giao dịch được ghi nhận hoặc thông báo được phát đi.

### 1.1. Phân biệt bước thực hiện và điểm quan sát

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Bước thực hiện (action) | Người dùng hoặc hệ thống làm gì? | Nhân viên nhấn “Gửi đề nghị” |
| Sự kiện (event) | Điều gì xảy ra trong hệ thống? | `ExpenseSubmitted` được phát sinh |
| Điểm quan sát (checkpoint) | Cần xác minh điều gì sau mốc này? | Đề nghị có mã định danh, trạng thái `Chờ duyệt` và dữ liệu dòng chi được lưu đúng |
| Bằng chứng (evidence) | Dựa vào đâu để kết luận? | Phản hồi API, màn hình chi tiết, bản ghi nghiệp vụ hoặc event log theo hợp đồng |

Một hành động không tự chứng minh rằng kết quả mong đợi đã xảy ra. Nhấn nút gửi chỉ là thao tác; checkpoint cần xác nhận hệ thống đã tiếp nhận đề nghị, lưu đúng dữ liệu và chuyển sang trạng thái phù hợp. Tương tự, thông báo “Đã gửi” trên giao diện có thể chỉ phản ánh phản hồi tức thời; nếu quy trình bất đồng bộ, cần kiểm tra trạng thái sau khi xử lý hoàn tất.

### 1.2. Điểm quan sát phải gắn với một quy tắc

Mỗi checkpoint nên trả lời ít nhất một câu hỏi nghiệp vụ cụ thể:

- Dữ liệu có được xác thực theo yêu cầu không?
- Actor có đúng quyền và phạm vi không?
- Đối tượng có chuyển sang đúng trạng thái không?
- Giá trị tiền, số lượng hoặc thông tin quan trọng có được tính và lưu đúng không?
- Một tác động bên ngoài có được thực hiện đúng một lần không?
- Người dùng hoặc hệ thống tiếp theo có nhận được thông tin cần thiết không?
- Khi một bước thất bại, dữ liệu và các tác động trước đó được giữ, hoàn tác hoặc bù trừ đúng quy tắc không?

Nếu không có quy tắc hoặc rủi ro cụ thể để giải thích vì sao cần quan sát, checkpoint có thể không tạo thêm giá trị. Tránh biến kịch bản thành danh sách dài các thao tác giao diện mà không nêu rõ kết quả cần xác minh.

## 2. Xác định các mốc quan trọng trong luồng nghiệp vụ

Các mốc quan trọng thường xuất hiện khi quyền kiểm soát, trạng thái, dữ liệu hoặc trách nhiệm xử lý thay đổi. Khi đọc yêu cầu và sơ đồ quy trình, hãy đánh dấu các điểm sau:

| Loại mốc | Khi nào cần quan sát? | Ví dụ |
|---|---|---|
| Tiếp nhận đầu vào | Dữ liệu đi từ người dùng hoặc hệ thống ngoài vào hệ thống | Tạo hồ sơ, gửi biểu mẫu, nhận webhook |
| Hoàn tất xác thực | Dữ liệu được chấp nhận hoặc bị từ chối theo quy tắc | Kiểm tra trường bắt buộc, hạn mức, định dạng |
| Thay đổi trạng thái | Đối tượng chuyển sang giai đoạn nghiệp vụ mới | Nháp → Chờ duyệt |
| Bàn giao trách nhiệm | Actor hoặc bộ phận tiếp theo tiếp nhận công việc | Quản lý nhận nhiệm vụ duyệt |
| Quyết định có tác động lớn | Phê duyệt, từ chối, hủy, khóa hoặc phát hành | Quản lý duyệt khoản chi |
| Tích hợp bên ngoài | Hệ thống gửi hoặc nhận yêu cầu với dịch vụ khác | Cổng thanh toán xác nhận giao dịch |
| Ghi nhận tài chính hoặc dữ liệu quan trọng | Số tiền, tồn kho, công nợ hoặc quyền được cập nhật | Ghi nhận khoản thanh toán |
| Hoàn tất hoặc đóng quy trình | Mục tiêu nghiệp vụ đạt được | Đề nghị đã thanh toán |
| Nhánh lỗi và phục hồi | Quy trình thất bại, thử lại hoặc bù trừ | Giao dịch timeout, hồ sơ bị từ chối |

Không phải kịch bản nào cũng có đủ các loại mốc trên. Hãy chọn mốc dựa trên luồng thực tế, mức độ ảnh hưởng nếu xảy ra lỗi và khả năng quan sát được kết quả.

### 2.1. Ưu tiên checkpoint ở ranh giới nghiệp vụ

Ranh giới nghiệp vụ là nơi một bước hoàn thành và một trách nhiệm hoặc quy tắc mới bắt đầu. Ví dụ, sau khi quản lý phê duyệt, đề nghị có thể được chuyển sang hàng đợi kế toán. Đây là mốc quan trọng vì hệ thống phải đồng thời cập nhật trạng thái, lưu người phê duyệt, ghi thời điểm và làm cho hồ sơ xuất hiện trong danh sách xử lý tiếp theo.

Nếu chỉ kiểm tra trạng thái `Đã duyệt`, test có thể bỏ sót việc hồ sơ không được bàn giao cho kế toán. Nếu chỉ kiểm tra hồ sơ xuất hiện trong hàng đợi kế toán, test có thể bỏ sót việc thông tin người duyệt hoặc lịch sử bị ghi sai. Hãy xác định các kết quả liên quan cần được xác minh tại mốc bàn giao.

### 2.2. Quan sát trước và sau hành động có rủi ro

Với hành động khó đảo ngược hoặc có ảnh hưởng lớn, nên ghi nhận trạng thái trước và sau hành động. Ví dụ, trước khi phát lệnh thanh toán, xác minh hồ sơ đã được duyệt và số tiền đúng. Sau khi xử lý, xác minh mã giao dịch, số tiền, trạng thái và số lần phát sinh giao dịch.

Việc quan sát trước hành động giúp xác nhận tiền điều kiện. Việc quan sát sau hành động giúp xác nhận kết quả và phát hiện tác động ngoài ý muốn. Nếu hành động bị từ chối, checkpoint sau đó cần xác nhận dữ liệu không bị thay đổi ngoài quy tắc.

## 3. Chọn nội dung cần quan sát tại mỗi checkpoint

Không nên kiểm tra tất cả trường dữ liệu tại mọi mốc. Hãy chọn những thông tin chứng minh trực tiếp quy tắc đang được kiểm tra.

### 3.1. Trạng thái và dữ liệu nghiệp vụ

Quan sát trạng thái hiện tại, trạng thái trước đó nếu cần, cùng các trường dữ liệu có ý nghĩa đối với mốc. Ví dụ, sau khi phê duyệt, cần kiểm tra trạng thái, người duyệt, thời điểm phê duyệt và phiên bản hồ sơ. Với thanh toán, cần kiểm tra số tiền, tiền tệ, mã giao dịch và quan hệ giữa giao dịch với đơn hàng.

Nếu dữ liệu được tính toán, hãy kiểm tra cả giá trị đầu vào liên quan và kết quả. Nếu dữ liệu có độ chính xác hoặc quy tắc làm tròn, dùng expected result theo đúng đơn vị và scale đã xác nhận.

### 3.2. Quyền và actor

Tại mốc bàn giao hoặc quyết định, xác minh đúng người hoặc hệ thống thực hiện hành động. Có thể cần kiểm tra:

- Actor thực hiện có đúng vai trò và phạm vi không?
- Người tạo có bị cấm tự phê duyệt theo chính sách không?
- Người nhận tiếp theo có được giao đúng hồ sơ không?
- Quyền của actor có được ghi lại để truy vết không?
- Một actor không có quyền có bị từ chối mà không tạo tác động phụ không?

Khi kiểm tra quyền, nên dùng một trường hợp được phép và một trường hợp bị từ chối có cùng dữ liệu nghiệp vụ, chỉ thay đổi actor hoặc phạm vi. Cách này giúp xác định rõ kết quả đến từ quy tắc phân quyền.

### 3.3. Tác động phụ và tích hợp

Một hành động nghiệp vụ có thể kích hoạt nhiều tác động phụ: gửi email, tạo thông báo, cập nhật tồn kho, ghi sổ cái, phát sinh giao dịch hoặc gửi thông điệp sang hệ thống khác. Chỉ quan sát trạng thái chính có thể không phát hiện side effect bị thiếu hoặc lặp.

Hãy chọn các tác động quan trọng theo hợp đồng tích hợp. Ví dụ, khi thanh toán thành công, cần xác minh một giao dịch được ghi nhận, một biên nhận được tạo và thông báo được phát đi theo chính sách. Nếu callback bị gửi lại, các tác động không được nhân đôi.

### 3.4. Thời gian và thứ tự

Với quy trình có thời hạn hoặc bất đồng bộ, quan sát cần bao gồm mốc thời gian nghiệp vụ, thời điểm hệ thống tiếp nhận và thứ tự sự kiện nếu các yếu tố này ảnh hưởng kết quả. Dùng clock cố định hoặc giả lập khi kiểm tra hạn chót. Với callback đến trễ, ghi mã sự kiện, phiên bản hoặc timestamp do nguồn sự kiện cung cấp.

Không dùng thời gian chờ cố định làm bằng chứng rằng xử lý đã hoàn tất. Hãy chờ điều kiện có thể quan sát được trong giới hạn timeout đã xác định, ví dụ trạng thái chuyển sang `Đã thanh toán` hoặc thông điệp được xác nhận đã xử lý.

## 4. Chọn nơi lấy bằng chứng

Một quy tắc có thể quan sát ở nhiều lớp: giao diện, API, cơ sở dữ liệu, event stream, nhật ký hoặc hệ thống tích hợp. Hãy chọn nguồn bằng chứng gần với hợp đồng mà test cần xác minh nhất.

| Nguồn quan sát | Phù hợp để xác minh | Lưu ý |
|---|---|---|
| Giao diện người dùng | Nội dung hiển thị, khả năng thao tác, thông báo và trải nghiệm theo vai trò | Không suy ra dữ liệu backend đã lưu đúng chỉ từ thông báo trên màn hình |
| API / response | Hợp đồng request-response, mã lỗi, dữ liệu trả về và trạng thái công khai | Kiểm tra schema, giá trị và quyền truy cập theo API contract |
| Cơ sở dữ liệu nghiệp vụ | Dữ liệu đã lưu, quan hệ, số lượng bản ghi và tính nhất quán | Chỉ truy vấn dữ liệu cần thiết; tránh phụ thuộc cấu trúc nội bộ dễ thay đổi nếu không thuộc phạm vi test |
| Event hoặc message queue | Sự kiện được phát, payload, khóa tương quan và việc xử lý thông điệp | Phân biệt sự kiện đã phát với sự kiện đã được consumer xử lý |
| Audit log | Actor, thời điểm, hành động và kết quả phục vụ truy vết | Log có thể bất đồng bộ; không mặc nhiên là nguồn dữ liệu quyết định nghiệp vụ |
| Hệ thống bên ngoài / sandbox | Kết quả bàn giao, xác nhận hoặc giao dịch tích hợp | Dùng môi trường thử nghiệm và định danh tương quan để đối chiếu |
| Báo cáo hoặc thông báo | Kết quả tổng hợp mà người dùng nhận được | Kiểm tra độ trễ cập nhật và nguồn dữ liệu của báo cáo |

Nếu yêu cầu quy định kết quả nhìn thấy từ phía người dùng, cần có kiểm tra giao diện hoặc API công khai. Nếu cần xác minh việc ghi nhận giao dịch, có thể cần đối chiếu bản ghi nghiệp vụ hoặc phản hồi sandbox. Một test đầu cuối có thể dùng nhiều nguồn bằng chứng, nhưng mỗi nguồn phải có lý do rõ ràng.

### 4.1. Ưu tiên nguồn dữ liệu có thẩm quyền

Một hệ thống có thể hiển thị trạng thái qua cache, cập nhật báo cáo theo lô hoặc đồng bộ với dịch vụ ngoài theo cơ chế bất đồng bộ. Trước khi chọn checkpoint, xác định nguồn nào là nguồn dữ liệu có thẩm quyền cho quy tắc đang kiểm tra. Ví dụ, trạng thái đơn hàng có thể được quyết định trong hệ thống đơn hàng; trạng thái giao dịch được xác nhận bởi dịch vụ thanh toán; báo cáo tài chính được tổng hợp sau đó.

Khi các nguồn cập nhật không đồng thời, hãy xác định độ trễ được chấp nhận và điều kiện hoàn tất. Không kết luận lỗi chỉ vì một bản sao đọc chưa cập nhật nếu yêu cầu cho phép eventual consistency trong một khoảng thời gian. Ngược lại, không bỏ qua độ trễ nếu quy trình yêu cầu dữ liệu phải nhất quán ngay trước khi cho phép bước tiếp theo.

### 4.2. Tránh phụ thuộc quá mức vào chi tiết nội bộ

Kiểm tra cơ sở dữ liệu hoặc message queue có thể giúp chẩn đoán, nhưng nếu mục tiêu là xác minh hành vi sản phẩm, hãy ưu tiên hợp đồng quan sát công khai. Test phụ thuộc vào tên bảng, cột hoặc cấu trúc nội bộ có thể hỏng khi kiến trúc được tái cấu trúc dù hành vi nghiệp vụ vẫn đúng.

Có thể dùng kiểm tra nội bộ trong test tích hợp hoặc kiểm thử kỹ thuật khi đó là mục tiêu rõ ràng. Hãy phân biệt bằng chứng xác nhận hành vi với dữ liệu hỗ trợ chẩn đoán, và chỉ kiểm tra những trường cần thiết.

## 5. Đặt checkpoint trong kịch bản đầu cuối

Một kịch bản có thể có nhiều bước nhưng chỉ cần một số checkpoint được chọn. Bảng dưới minh họa luồng đề nghị chi phí:

| Mốc | Hành động | Điểm quan sát | Nguồn bằng chứng gợi ý |
|---|---|---|---|
| CP-01 — Tạo nháp | Nhân viên tạo đề nghị và nhập khoản chi | Đề nghị được tạo với mã duy nhất; dữ liệu dòng chi và tổng tiền đúng; trạng thái là `Nháp` | Response API và trang chi tiết |
| CP-02 — Gửi đề nghị | Nhân viên gửi hồ sơ | Dữ liệu bắt buộc được xác thực; trạng thái chuyển sang `Chờ duyệt`; thời điểm gửi được ghi nhận | Response API và trạng thái nghiệp vụ |
| CP-03 — Bàn giao quản lý | Hệ thống phân công người duyệt | Đúng quản lý theo quan hệ tổ chức nhận hồ sơ; hồ sơ xuất hiện trong hàng đợi của người đó | API danh sách theo vai trò và dữ liệu phân công |
| CP-04 — Phê duyệt | Quản lý phê duyệt | Actor đúng quyền; trạng thái chuyển sang `Đã duyệt`; người duyệt, thời điểm và lý do được ghi nhận | Response API, chi tiết hồ sơ và lịch sử nghiệp vụ |
| CP-05 — Bàn giao kế toán | Hệ thống chuyển hồ sơ sang xử lý thanh toán | Hồ sơ đủ điều kiện xuất hiện trong hàng đợi kế toán; số tiền và thông tin người nhận nhất quán | API kế toán hoặc hợp đồng message |
| CP-06 — Xử lý thanh toán | Kế toán hoặc dịch vụ thanh toán phát lệnh | Yêu cầu gửi đúng số tiền, tiền tệ, người nhận và mã tham chiếu; chỉ có một yêu cầu theo quy tắc | Request/response tích hợp và sandbox |
| CP-07 — Ghi nhận kết quả | Dịch vụ thanh toán trả kết quả thành công | Giao dịch liên kết đúng đề nghị; trạng thái là `Đã thanh toán`; số tiền và mã giao dịch chính xác | API nghiệp vụ và bản ghi giao dịch |
| CP-08 — Thông báo hoàn tất | Hệ thống gửi thông báo cho nhân viên | Thông báo đúng người nhận, nội dung và liên kết; không gửi trùng | Kênh thông báo thử nghiệm và event log |

Các checkpoint trên là ví dụ. Nếu sản phẩm không có hàng đợi kế toán riêng hoặc không gửi thông báo, hãy bỏ hoặc thay mốc tương ứng. Điểm quan sát phải phản ánh quy trình thực tế, không phải một khuôn mẫu bắt buộc.

## 6. Quan sát các nhánh lỗi và phục hồi

Một kịch bản nghiệp vụ đầy đủ cần xem xét các điểm có thể thất bại và hành vi sau lỗi. Hãy đặt checkpoint ở nơi lỗi được phát hiện, nơi hệ thống quyết định dừng hoặc thử lại và nơi quy trình phục hồi.

| Tình huống | Điểm quan sát cần có | Kết quả kỳ vọng cần xác minh |
|---|---|---|
| Thiếu trường bắt buộc khi gửi | Response xác thực và trạng thái hồ sơ | Có lỗi phù hợp; hồ sơ vẫn ở `Nháp`; không tạo yêu cầu duyệt |
| Người không có quyền phê duyệt | Kết quả từ chối và lịch sử | Không thay đổi trạng thái; không ghi nhận người duyệt trái phép |
| Quản lý từ chối hồ sơ | Trạng thái, lý do và thông báo cho người tạo | Hồ sơ chuyển đúng nhánh từ chối; lý do được lưu và người tạo được thông báo |
| Dịch vụ thanh toán timeout | Yêu cầu gửi đi, trạng thái giao dịch và kết quả đối soát | Không tự kết luận thất bại nếu chưa biết giao dịch đã được nhận; retry theo cơ chế chống trùng |
| Callback thanh toán đến lặp | Trạng thái, số giao dịch và side effect | Chỉ một giao dịch được ghi nhận; không gửi thông báo hoặc phát hành biên nhận trùng |
| Callback đến muộn sau khi hồ sơ bị hủy | Trạng thái hồ sơ, giao dịch và quy trình đối soát | Không ghi đè trạng thái tùy tiện; xử lý theo quy tắc giao dịch đến muộn |
| Thông báo thất bại sau khi thanh toán thành công | Trạng thái thanh toán và trạng thái gửi thông báo | Giao dịch vẫn thành công; thông báo có thể được thử lại độc lập |

Không nên gộp mọi lỗi vào một checkpoint cuối. Nếu thanh toán timeout, cần quan sát trạng thái yêu cầu gửi đi và kết quả giao dịch trước khi quyết định thử lại. Nếu thông báo thất bại sau khi thanh toán thành công, lỗi thông báo không được làm giao dịch quay về thất bại.

## 7. Thiết kế checkpoint có thể đo và tái lập

Một checkpoint tốt cần mô tả được điều kiện quan sát, thời điểm, nguồn bằng chứng và tiêu chí đạt. Tránh các expected result mơ hồ như “hệ thống xử lý thành công”, “dữ liệu được cập nhật” hoặc “thông báo được gửi”.

| Thành phần | Nội dung cần ghi |
|---|---|
| Checkpoint ID | Mã duy nhất, ví dụ `CP-04` |
| Mốc nghiệp vụ | Bước hoặc sự kiện mà checkpoint theo dõi |
| Quy tắc / yêu cầu | Mã yêu cầu, quy tắc hoặc rủi ro được xác minh |
| Điều kiện quan sát | Trạng thái, giá trị, số lượng, actor hoặc sự kiện cần thấy |
| Thời điểm / timeout | Khi nào bắt đầu chờ và giới hạn chờ tối đa |
| Nguồn bằng chứng | UI, API, dữ liệu nghiệp vụ, event, audit hoặc sandbox |
| Giá trị kỳ vọng | Giá trị chính xác, đơn vị, trạng thái hoặc điều kiện đạt |
| Tương quan | ID hồ sơ, transaction ID, correlation ID hoặc event ID |
| Kết quả thực tế | Giá trị quan sát được khi chạy test |
| Kết luận | Pass/fail và bằng chứng hỗ trợ |

Ví dụ, thay vì ghi “chờ thanh toán thành công”, hãy ghi: “Sau khi sandbox trả callback thành công cho `transactionRef` đã tạo, trong vòng 60 giây hệ thống đơn hàng phải chuyển sang `Đã thanh toán`, lưu đúng `transactionRef` và số tiền 1.250.000 VND; số bản ghi thanh toán thành công liên kết với đơn phải bằng một.” Thời gian và số tiền chỉ là dữ liệu minh họa, cần thay bằng hợp đồng thực tế.

### 7.1. Dùng điều kiện chờ thay vì sleep cố định

Trong quy trình bất đồng bộ, xử lý có thể hoàn tất sau một khoảng thời gian thay đổi. Dùng `sleep(30 giây)` không chứng minh sự kiện đã được xử lý và có thể làm test chậm hoặc chập chờn. Nên chờ một điều kiện quan sát được, ví dụ trạng thái chuyển sang giá trị mong đợi hoặc event có correlation ID tương ứng xuất hiện, với timeout hữu hạn.

Khi timeout, ghi lại trạng thái cuối quan sát được, thời gian đã chờ và các định danh tương quan. Không tiếp tục gửi lại hành động có tác động tài chính chỉ vì checkpoint chưa thấy kết quả; trước hết phải xác định liệu yêu cầu ban đầu đã được tiếp nhận hay chưa.

### 7.2. Xác minh số lượng và tính duy nhất

Với các tác động cần xảy ra đúng một lần, expected result nên nêu số lượng cụ thể. Ví dụ, một đơn hàng có đúng một giao dịch thành công, một biên nhận và một thông báo hoàn tất. Kiểm tra “có giao dịch” chưa đủ vì hệ thống có thể tạo hai giao dịch.

Với dữ liệu tổng hợp, xác minh cả quan hệ và tổng số. Ví dụ, tổng các dòng chi phải bằng tổng đề nghị; tổng khoản thanh toán phải khớp số tiền đã duyệt; mỗi giao dịch phải liên kết với đúng hồ sơ. Đây là các điểm quan sát có khả năng phát hiện lỗi tích lũy qua nhiều bước.

## 8. Chọn số lượng checkpoint phù hợp

Quá ít checkpoint khiến lỗi khó khoanh vùng; quá nhiều checkpoint làm kịch bản mong manh, tốn thời gian và phụ thuộc chi tiết không liên quan. Hãy ưu tiên checkpoint theo giá trị kiểm chứng.

Một checkpoint nên được giữ lại khi có ít nhất một lý do:

- Xác minh một yêu cầu hoặc quy tắc nghiệp vụ quan trọng.
- Đánh dấu ranh giới trạng thái, quyền hoặc trách nhiệm.
- Kiểm tra dữ liệu tài chính, dữ liệu nhạy cảm hoặc dữ liệu khó phục hồi.
- Xác minh một tích hợp hoặc side effect có thể thất bại độc lập.
- Giúp khoanh vùng lỗi trong một luồng dài hoặc bất đồng bộ.
- Chứng minh hành vi phục hồi, chống lặp hoặc tính nhất quán.

Có thể gộp các kiểm tra nhỏ ở cùng một mốc nếu chúng cùng xác minh một kết quả nghiệp vụ và không làm mất khả năng chẩn đoán. Ngược lại, nên tách checkpoint khi một bước có nhiều side effect độc lập hoặc khi lỗi ở một side effect không được làm hỏng kết quả chính.

## 9. Truy vết từ yêu cầu đến checkpoint và test case

Điểm quan sát không nên tồn tại độc lập. Hãy liên kết nó với yêu cầu, mốc nghiệp vụ, test case và bằng chứng thực thi. Một ma trận truy vết đơn giản có thể có dạng:

| Yêu cầu | Mốc nghiệp vụ | Checkpoint | Test case | Bằng chứng |
|---|---|---|---|---|
| REQ-EXP-01: Chỉ hồ sơ hợp lệ mới được gửi | Gửi đề nghị | CP-02 | EXP-VALID-01, EXP-INVALID-01 | Response API, trạng thái hồ sơ |
| REQ-EXP-02: Quản lý đúng phạm vi mới được duyệt | Phê duyệt | CP-04 | EXP-AUTH-01, EXP-AUTH-02 | Actor, response, lịch sử nghiệp vụ |
| REQ-EXP-03: Thanh toán đúng số tiền đã duyệt | Xử lý thanh toán | CP-06, CP-07 | EXP-PAY-01, EXP-PAY-02 | Request tích hợp, transaction record |
| REQ-EXP-04: Callback lặp không tạo giao dịch trùng | Ghi nhận kết quả | CP-07 | EXP-IDEMP-01 | Số giao dịch, event ID, transaction ID |
| REQ-EXP-05: Người tạo được thông báo sau khi hoàn tất | Thông báo hoàn tất | CP-08 | EXP-NOTIFY-01 | Kênh thông báo thử nghiệm, người nhận |

Các mã trong bảng là ví dụ. Khi áp dụng, dùng mã yêu cầu và test ID thực tế. Truy vết hai chiều giúp phát hiện yêu cầu chưa có test, checkpoint không gắn với quy tắc hoặc test không có mục tiêu rõ ràng.

## 10. Sai lầm thường gặp khi chọn điểm quan sát

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra màn hình cuối | Không biết bước nào sai hoặc side effect nào bị thiếu | Đặt checkpoint tại các ranh giới nghiệp vụ và tích hợp quan trọng |
| Mỗi thao tác đều tạo một checkpoint | Test dài, dễ hỏng và có nhiều kiểm tra ít giá trị | Chọn mốc theo quy tắc, rủi ro và khả năng chẩn đoán |
| Chỉ kiểm tra thông báo thành công | Giao diện có thể báo thành công trước khi dữ liệu được ghi đầy đủ | Đối chiếu nguồn dữ liệu có thẩm quyền theo yêu cầu |
| Chỉ kiểm tra trạng thái, bỏ qua dữ liệu liên quan | Trạng thái đúng nhưng số tiền, actor hoặc liên kết sai | Xác minh các trường và quan hệ quan trọng tại mốc |
| Không kiểm tra số lần side effect | Tác động có thể xảy ra trùng | Xác minh số lượng và tính duy nhất |
| Dùng sleep cố định cho xử lý bất đồng bộ | Test chậm hoặc chập chờn | Chờ điều kiện quan sát được với timeout hữu hạn |
| Dùng log làm nguồn sự thật duy nhất | Log có thể trễ hoặc không phải nguồn quyết định | Xác định nguồn dữ liệu có thẩm quyền và dùng log làm bằng chứng bổ trợ |
| Không ghi correlation ID | Khó nối dữ liệu giữa các hệ thống | Ghi ID đối tượng, yêu cầu, sự kiện và giao dịch xuyên suốt |
| Không có checkpoint cho nhánh lỗi | Không phát hiện dữ liệu dở dang hoặc phục hồi sai | Quan sát cả điểm phát hiện lỗi, trạng thái sau lỗi và bước phục hồi |

## 11. Quy trình chọn điểm quan sát

1. **Đọc kịch bản đầu cuối:** xác định actor, mục tiêu, tiền điều kiện, luồng chính, nhánh thay thế và kết quả cuối.
2. **Đánh dấu mốc quan trọng:** tìm nơi dữ liệu được tiếp nhận, xác thực, bàn giao, phê duyệt, tích hợp, ghi nhận và hoàn tất.
3. **Xác định quy tắc tại mỗi mốc:** nêu rõ điều gì phải đúng và hậu quả nếu sai.
4. **Chọn dữ liệu cần quan sát:** trạng thái, trường nghiệp vụ, actor, số lượng, thời gian và side effect có liên quan.
5. **Chọn nguồn bằng chứng:** ưu tiên hợp đồng UI/API hoặc nguồn dữ liệu có thẩm quyền; dùng log và dữ liệu nội bộ khi có lý do cụ thể.
6. **Đặt điều kiện chờ:** với xử lý bất đồng bộ, xác định điều kiện hoàn tất và timeout hữu hạn.
7. **Bao phủ nhánh lỗi:** kiểm tra từ chối, timeout, sự kiện lặp, đến muộn và phục hồi tại các mốc liên quan.
8. **Liên kết truy vết:** nối yêu cầu, mốc, checkpoint, test case và bằng chứng.
9. **Rà soát số lượng:** gộp kiểm tra trùng lặp, tách checkpoint có side effect độc lập và ưu tiên theo rủi ro.

Trước khi hoàn tất thiết kế, hãy kiểm tra:

- Mỗi checkpoint có quy tắc hoặc rủi ro cụ thể cần xác minh không?
- Điểm quan sát có nằm sau đúng mốc nghiệp vụ không?
- Có kiểm tra cả tiền điều kiện và kết quả sau hành động quan trọng không?
- Nguồn bằng chứng có thẩm quyền và đủ để kết luận không?
- Dữ liệu quan trọng, actor, trạng thái và side effect có được xác minh không?
- Xử lý bất đồng bộ có điều kiện chờ và timeout rõ ràng không?
- Nhánh lỗi và phục hồi có checkpoint phù hợp không?
- Mỗi checkpoint có liên kết với yêu cầu và test case không?

## 12. Kết luận

Điểm quan sát giúp biến một kịch bản nghiệp vụ dài thành các mốc có thể xác minh. Hãy đặt checkpoint tại những nơi quy tắc, trạng thái, trách nhiệm, dữ liệu quan trọng hoặc tác động tích hợp thay đổi. Với mỗi mốc, xác định điều cần quan sát, nguồn bằng chứng có thẩm quyền, giá trị kỳ vọng và điều kiện hoàn tất.

Một tập checkpoint có chất lượng cần đủ để xác nhận luồng nghiệp vụ và khoanh vùng lỗi, đồng thời tránh kiểm tra trùng lặp hoặc phụ thuộc không cần thiết vào chi tiết nội bộ. Khi liên kết checkpoint với yêu cầu, test case và bằng chứng, nhóm có thể đánh giá rõ quy trình đã đáp ứng mục tiêu đến đâu và phát hiện chính xác nơi phát sinh sai lệch.
