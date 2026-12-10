# Thiết kế điều kiện sau và yêu cầu dọn tài nguyên

## Mục tiêu học tập

Sau bài học, bạn có thể xác định trạng thái hệ thống cần tồn tại sau khi một test case chạy, phân biệt điều kiện sau với kết quả mong đợi và hoạt động dọn tài nguyên, thiết kế cách khôi phục dữ liệu và môi trường an toàn, kiểm chứng việc dọn dẹp, và ghi nhận lỗi dọn dẹp mà không làm sai lệch kết quả kiểm thử. Những kỹ năng này giúp test case có đầu vào, kỳ vọng, trạng thái kết thúc và khả năng truy vết rõ ràng.

## 1. Vì sao test case cần điều kiện sau và yêu cầu dọn tài nguyên?

Một test case không kết thúc ở thời điểm người kiểm thử nhìn thấy kết quả trên màn hình. Trong quá trình thực thi, hệ thống có thể tạo bản ghi, giữ chỗ, mở phiên, ghi tệp, gửi thông điệp, cấp khóa hoặc thay đổi dữ liệu dùng chung. Nếu không xác định trạng thái sau khi chạy và cách xử lý các tài nguyên đó, lần kiểm thử tiếp theo có thể nhận dữ liệu sai, bị chặn hoặc tạo ra kết quả không ổn định.

Ví dụ, một ca kiểm thử tạo thành công lịch hẹn có thể xác minh lịch hẹn ở trạng thái đã xác nhận. Sau khi kiểm tra xong, lịch hẹn thử nghiệm cần được hủy và khung giờ được giải phóng để các ca khác dùng lại. Hai việc này có mục đích khác nhau:

- **Điều kiện sau (postcondition)** mô tả trạng thái nghiệp vụ hoặc trạng thái hệ thống phải có sau khi hành động được kiểm tra hoàn tất.
- **Dọn tài nguyên (cleanup)** mô tả cách xử lý dữ liệu, phiên, khóa, tệp và tài nguyên thử nghiệm sau khi đã thu thập kết quả, để môi trường sẵn sàng cho lần chạy tiếp theo.

Điều kiện sau cho biết hành vi của hệ thống có đúng không. Dọn tài nguyên bảo đảm việc thực thi không để lại tác động ngoài phạm vi dự kiến. Một test case tốt cần xác định cả hai khi có thay đổi trạng thái hoặc tạo tài nguyên.

## 2. Phân biệt tiền điều kiện, kết quả mong đợi, điều kiện sau và cleanup

Bốn phần này thường bị gộp vào một mục, khiến người thực thi không biết cần kiểm tra điều gì và cần khôi phục điều gì.

| Thành phần | Câu hỏi cần trả lời | Ví dụ với chức năng đặt lịch |
|---|---|---|
| Tiền điều kiện (precondition) | Điều gì phải đúng trước khi chạy? | Khách hàng đang hoạt động; khung giờ còn trống; môi trường dùng cổng thanh toán giả lập. |
| Kết quả mong đợi (expected result) | Hành động vừa thực hiện phải trả về hoặc thể hiện điều gì? | Hệ thống hiển thị mã đặt lịch và thông báo xác nhận thành công. |
| Điều kiện sau (postcondition) | Sau khi luồng được kiểm tra hoàn tất, trạng thái nghiệp vụ phải là gì? | Lịch hẹn tồn tại ở trạng thái CONFIRMED và khung giờ được giữ cho lịch hẹn đó. |
| Dọn tài nguyên (cleanup/teardown) | Sau khi đã kiểm tra và lưu bằng chứng, cần khôi phục hoặc giải phóng điều gì? | Hủy lịch hẹn thử nghiệm, giải phóng khung giờ và xóa dữ liệu khách hàng tạm nếu ca đã tạo dữ liệu đó. |

Expected result thường tập trung vào phản hồi hoặc kết quả có thể quan sát ngay tại bước kiểm tra. Postcondition tập trung vào trạng thái cuối của đối tượng và các bất biến liên quan, kể cả khi trạng thái đó cần được xác minh qua API, cơ sở dữ liệu hoặc màn hình quản trị.

Cleanup diễn ra sau khi postcondition đã được xác minh và bằng chứng cần thiết đã được lưu. Nếu mục tiêu của test case là kiểm tra thao tác hủy lịch, trạng thái CANCELLED chính là postcondition cần giữ lại để xác minh. Sau đó, môi trường thử nghiệm có thể dùng cơ chế quản trị hoặc khôi phục fixture để đưa dữ liệu về trạng thái ban đầu. Không được xóa lịch trước khi xác minh hành vi hủy mà ca đang kiểm tra.

Cleanup không có nghĩa là xóa mọi thay đổi. Có những thay đổi phải được giữ lại vì chúng là kết quả của bài kiểm thử, cần cho ca tiếp theo hoặc phải được lưu làm bằng chứng. Phạm vi lưu giữ và thời điểm kết thúc phải được mô tả rõ.

## 3. Xác định những gì có thể cần dọn dẹp

Hãy xem lại từng bước của test case và liệt kê tài nguyên được tạo, thay đổi, chiếm giữ hoặc chia sẻ. Một thao tác đơn giản trên giao diện có thể tạo nhiều tác động phía sau.

| Nhóm tài nguyên | Ví dụ | Việc cần cân nhắc |
|---|---|---|
| Dữ liệu nghiệp vụ | Tài khoản thử nghiệm, đơn hàng, lịch hẹn, giao dịch giả lập | Xóa, hủy, lưu trữ hoặc khôi phục trạng thái ban đầu theo mục tiêu kiểm thử. |
| Dữ liệu liên quan | Chi tiết đơn hàng, dòng tồn kho, bản ghi liên kết, lịch sử trạng thái | Xác định thứ tự xử lý và quan hệ phụ thuộc. |
| Phiên và xác thực | Session, token thử nghiệm, cookie, quyền tạm thời | Thu hồi hoặc đăng xuất; tránh để phiên tồn tại ngoài thời gian cần thiết. |
| Tài nguyên đồng thời | Khóa, lease, reservation, slot, mutex | Giải phóng đúng chủ sở hữu và xác minh tài nguyên có thể được dùng lại. |
| Tệp và bộ nhớ | Tệp tải lên, tệp tạm, ảnh, cache, thư mục làm việc | Xóa đúng đường dẫn hoặc phạm vi thử nghiệm; tránh ảnh hưởng dữ liệu dùng chung. |
| Hàng đợi và tác vụ nền | Message, job, webhook giả lập, tác vụ định kỳ | Chờ xử lý hoặc hủy theo quy tắc; xác minh không còn tác vụ ngoài dự kiến. |
| Tài nguyên hạ tầng | Container, database tạm, bucket, máy ảo, môi trường thử nghiệm | Thu hồi theo mã định danh, nhãn hoặc chủ sở hữu đã gán cho lần chạy. |
| Cấu hình tạm | Feature flag, cấu hình thử nghiệm, dữ liệu giả lập dịch vụ ngoài | Khôi phục giá trị trước đó và ghi lại ai sở hữu thay đổi. |

Không phải ca nào cũng cần dọn tất cả các nhóm. Chỉ ghi các tài nguyên thực sự được tạo hoặc thay đổi, cùng những tài nguyên có nguy cơ bị chiếm giữ. Nếu một ca không tạo ra tác động lâu dài, có thể ghi rõ “không có tài nguyên cần dọn dẹp” thay vì để trống khiến người đọc không biết đã xem xét hay chưa.

## 4. Thiết kế postcondition rõ ràng

Postcondition cần mô tả trạng thái có thể quan sát và xác minh. Câu “hệ thống ở trạng thái đúng” không đủ cụ thể để người khác đánh giá.

Một postcondition tốt nên làm rõ:

1. **Đối tượng:** trạng thái của bản ghi, tài khoản, đơn hàng, phiên hoặc tài nguyên nào?
2. **Giá trị hoặc trạng thái:** trường nào phải có giá trị gì, trạng thái nào được mong đợi?
3. **Phạm vi:** trạng thái áp dụng cho một đối tượng hay cho các đối tượng liên quan?
4. **Thời điểm:** kiểm tra ngay sau thao tác hay sau khi tác vụ bất đồng bộ hoàn tất?
5. **Tính nhất quán:** những bất biến nào phải được duy trì giữa các thành phần?
6. **Điều kiện áp dụng:** postcondition có khác nhau giữa luồng thành công, thất bại và bị hủy không?

Ví dụ, với ca đặt lịch thành công:

- Bản ghi lịch hẹn có mã định danh duy nhất.
- Trạng thái lịch hẹn là CONFIRMED.
- Lịch hẹn tham chiếu đúng khách hàng và khung giờ đã chọn.
- Khung giờ được đánh dấu không còn trống trong khoảng thời gian tương ứng.
- Chỉ có một lịch hẹn được tạo cho yêu cầu đó, nếu quy tắc nghiệp vụ yêu cầu tính duy nhất.

Postcondition không nhất thiết chỉ có một trạng thái. Có thể ghi điều kiện sau cho từng nhánh:

| Nhánh thực thi | Postcondition minh họa |
|---|---|
| Đặt lịch thành công | Lịch hẹn ở trạng thái CONFIRMED và khung giờ được giữ. |
| Khách hàng không đủ điều kiện | Không có lịch hẹn mới được tạo; khung giờ vẫn còn trống. |
| Dịch vụ đặt lịch trả lỗi trước khi ghi dữ liệu | Không có bản ghi lịch hẹn hoặc reservation ngoài dự kiến. |
| Yêu cầu bị timeout nhưng kết quả xử lý chưa rõ | Chưa kết luận trạng thái; cần truy vấn theo mã tương quan hoặc mã yêu cầu trước khi chạy lại để tránh tạo bản ghi trùng. |

Với xử lý bất đồng bộ, cần xác định thời hạn chờ và điều kiện hoàn tất. Nếu trạng thái có thể chuyển sau một khoảng thời gian, hãy dùng cơ chế chờ có giới hạn và truy vấn trạng thái thay vì kiểm tra ngay một lần rồi kết luận lỗi. Giới hạn chờ phải dựa trên yêu cầu hoặc thỏa thuận môi trường.

## 5. Viết yêu cầu cleanup có thể thực hiện và kiểm chứng

Cleanup không nên chỉ ghi “xóa dữ liệu test”. Người thực thi cần biết dữ liệu nào, được xác định bằng cách nào, ai sở hữu, dùng phương thức gì và làm sao biết việc dọn đã thành công.

Một yêu cầu cleanup nên có các phần sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Tài nguyên | Chính xác cần xử lý bản ghi, tệp, phiên hoặc khóa nào? |
| Định danh | Dùng test run ID, correlation ID, mã fixture, tag hay khóa định danh nào để tìm đúng tài nguyên? |
| Hành động | Xóa, hủy, thu hồi, giải phóng, khôi phục hay lưu trữ? |
| Thứ tự | Có phụ thuộc giữa tài nguyên cha/con hoặc giữa các dịch vụ không? |
| Thời điểm | Dọn ngay sau khi xác minh, sau khi tác vụ nền hoàn tất hay theo lịch? |
| Chủ sở hữu | Ca kiểm thử, fixture, pipeline hay người vận hành chịu trách nhiệm? |
| Xác minh | Kiểm tra trạng thái, số lượng bản ghi, khả năng dùng lại hay log nào? |
| Xử lý lỗi | Nếu cleanup thất bại, retry, báo lỗi, cách ly tài nguyên hay chuyển cho người vận hành? |

Mỗi test case nên ghi rõ phạm vi cleanup và cách xác minh tối thiểu. Ví dụ: “Hủy lịch hẹn có mã tạo từ test run hiện tại; xác minh trạng thái CANCELLED và khung giờ trở lại AVAILABLE; chỉ xóa khách hàng fixture nếu không còn bản ghi nào tham chiếu.”

### 5.1. Dọn theo đúng chủ sở hữu và phạm vi

Gắn một định danh riêng cho tài nguyên do lần chạy tạo ra, chẳng hạn test run ID hoặc tiền tố dữ liệu thử nghiệm. Cleanup phải truy vấn theo định danh đó và xác minh quyền sở hữu trước khi thay đổi.

Không dùng lệnh xóa rộng như xóa toàn bộ bản ghi trong bảng, xóa mọi tệp trong thư mục chia sẻ hoặc thu hồi tất cả session của một môi trường. Những thao tác đó có thể ảnh hưởng tới dữ liệu của nhóm khác.

Với tài nguyên dùng chung, cần có quy tắc phân quyền và cơ chế phối hợp. Nếu không xác định được quyền sở hữu, không tự ý xóa hoặc giải phóng; ghi lại tài nguyên và chuyển cho chủ sở hữu hoặc người vận hành có thẩm quyền.

### 5.2. Dọn theo thứ tự phụ thuộc

Khi một tài nguyên tham chiếu tài nguyên khác, thường cần xử lý đối tượng phụ thuộc trước. Ví dụ, có thể hủy lịch hẹn trước khi xóa khách hàng fixture; giải phóng reservation trước khi xóa dữ liệu phiên; thu hồi job trước khi xóa tệp mà job đang sử dụng.

Thứ tự chính xác phụ thuộc vào thiết kế hệ thống và ràng buộc dữ liệu. Hãy ghi thứ tự vào procedure để người thực thi không phải đoán.

### 5.3. Làm cho cleanup có thể chạy lại an toàn

Cleanup có thể được gọi nhiều lần do retry, pipeline bị gián đoạn hoặc người vận hành chạy lại. Vì vậy, thao tác nên có tính lặp an toàn (idempotent): nếu tài nguyên đã được dọn, lần gọi tiếp theo vẫn kết thúc ở trạng thái sạch và không gây tác động ngoài ý muốn.

Ví dụ, “nếu reservation còn tồn tại và thuộc test run này thì giải phóng; nếu đã giải phóng thì xác minh trạng thái AVAILABLE; nếu thuộc test run khác thì dừng và báo xung đột”. Quy tắc này an toàn hơn việc luôn xóa hoặc cập nhật theo một câu lệnh không kiểm tra chủ sở hữu.

### 5.4. Không xóa bằng chứng cần thiết

Trước khi cleanup, hãy lưu những bằng chứng cần cho việc đánh giá như mã giao dịch giả lập, log, ảnh chụp, phản hồi API, trạng thái trước/sau và correlation ID. Nếu xóa dữ liệu ngay sau thao tác, nhóm có thể mất khả năng phân tích lỗi.

Với dữ liệu phải được lưu theo chính sách hoặc cần cho audit, dùng cơ chế lưu trữ phù hợp. Không đưa dữ liệu thật hoặc bí mật vào log chỉ để tiện truy vết; tuân theo quy định bảo vệ dữ liệu của môi trường.

## 6. Ví dụ xuyên suốt: đặt lịch và giải phóng khung giờ

Giả sử một hệ thống đặt lịch có các quy tắc đã được xác nhận trong môi trường kiểm thử:

- Khách hàng đang hoạt động có thể đặt một khung giờ còn trống.
- Khi đặt thành công, lịch hẹn ở trạng thái CONFIRMED và khung giờ được giữ cho lịch hẹn.
- Hủy lịch hẹn thành công làm lịch hẹn chuyển sang CANCELLED và khung giờ trở lại AVAILABLE.
- Dữ liệu kiểm thử được tạo trong namespace riêng của test run.

Đây là ví dụ minh họa. Khi áp dụng vào hệ thống thật, phải dùng quy tắc và tên trạng thái đã được chủ sở hữu nghiệp vụ xác nhận.

### 6.1. Test case kiểm tra đặt lịch thành công

| Trường | Nội dung |
|---|---|
| Test case ID | TC-BOOKING-POST-01 |
| Mục tiêu | Xác minh lịch hẹn được tạo và khung giờ được giữ sau khi đặt thành công. |
| Truy vết | Yêu cầu đặt lịch; quy tắc chỉ đặt khung giờ còn trống. |
| Tiền điều kiện | Môi trường kiểm thử cô lập; khách hàng fixture đang hoạt động; khung giờ fixture ở trạng thái AVAILABLE. |
| Dữ liệu | Customer ID và Slot ID thuộc test run hiện tại. |
| Hành động | Gửi yêu cầu đặt lịch cho khách hàng và khung giờ đã chuẩn bị. |
| Kết quả mong đợi | Phản hồi thành công có booking ID; thông tin khung giờ và khách hàng đúng. |
| Postcondition | Bản ghi lịch hẹn ở trạng thái CONFIRMED; khung giờ được giữ bởi đúng booking ID; không phát sinh lịch hẹn trùng ngoài quy tắc. |
| Cleanup | Sau khi lưu bằng chứng, hủy booking thuộc test run hiện tại; xác minh trạng thái CANCELLED và khung giờ AVAILABLE; xóa fixture khách hàng nếu không còn quan hệ phụ thuộc. |

### 6.2. Test case kiểm tra hủy lịch

| Trường | Nội dung |
|---|---|
| Test case ID | TC-BOOKING-POST-02 |
| Mục tiêu | Xác minh thao tác hủy giải phóng khung giờ. |
| Tiền điều kiện | Có booking fixture ở trạng thái CONFIRMED và khung giờ đang được booking đó giữ. |
| Hành động | Gửi yêu cầu hủy booking theo đúng vai trò được phép. |
| Kết quả mong đợi | Hệ thống xác nhận thao tác hủy thành công. |
| Postcondition | Booking ở trạng thái CANCELLED; khung giờ trở lại AVAILABLE và có thể được đặt theo quy tắc. |
| Cleanup | Lưu bằng chứng của trạng thái CANCELLED; xóa hoặc lưu trữ booking fixture theo chính sách môi trường; khôi phục khách hàng fixture nếu ca đã thay đổi dữ liệu của khách hàng. |

Hai ca có postcondition khác nhau. Ở ca thứ nhất, postcondition cần chứng minh đặt lịch thành công nên lịch hẹn phải còn CONFIRMED cho đến khi kiểm tra xong. Ở ca thứ hai, trạng thái CANCELLED và khung giờ AVAILABLE là chính hành vi đang được kiểm tra. Cleanup có thể dùng cơ chế fixture hoặc công cụ quản trị để khôi phục dữ liệu sau khi bằng chứng đã được lưu.

### 6.3. Danh sách tài nguyên và thứ tự cleanup

| Tài nguyên | Được tạo/thay đổi bởi | Hành động cleanup | Cách xác minh |
|---|---|---|---|
| Booking fixture | TC-BOOKING-POST-01 | Hủy booking theo ID thuộc test run. | Booking là CANCELLED. |
| Slot fixture | Được giữ bởi booking | Giải phóng thông qua luồng hủy đã xác nhận. | Slot là AVAILABLE và không còn booking giữ. |
| Customer fixture | Fixture chuẩn bị trước hoặc ca tạo mới | Xóa hoặc giữ lại theo chính sách fixture và quan hệ tham chiếu. | Không còn quan hệ ngoài dự kiến; fixture ở trạng thái đã định nghĩa. |
| Session thử nghiệm | Đăng nhập khi thực thi | Thu hồi session hoặc đăng xuất. | Session không còn hiệu lực. |
| Log và bằng chứng | Hệ thống tạo khi chạy ca | Lưu theo test run ID và chính sách lưu trữ. | Có thể truy xuất bằng correlation ID. |

Nếu một ca kiểm thử nhiều bước thất bại giữa chừng, cleanup vẫn phải xử lý các tài nguyên đã tạo ở những bước trước. Vì vậy, procedure nên ghi lại ID tài nguyên ngay khi tạo thành công, thay vì đợi tới cuối luồng mới thu thập.

## 7. Xử lý cleanup khi test thất bại hoặc bị gián đoạn

Cleanup phải được thiết kế cho cả ba tình huống: test đạt, test không đạt và quá trình thực thi bị gián đoạn.

### Test đạt

- Xác minh expected result và postcondition.
- Lưu bằng chứng cần thiết.
- Thực hiện cleanup.
- Xác minh trạng thái tài nguyên sau cleanup.
- Ghi nhận trạng thái cleanup độc lập với trạng thái test.

### Test không đạt

- Giữ lại thông tin đủ để tái hiện lỗi.
- Thu thập log, dữ liệu đầu vào, trạng thái thực tế và mã tương quan.
- Thực hiện cleanup an toàn sau khi bằng chứng đã được lưu, trừ khi nhóm chủ động giữ môi trường để điều tra.
- Nếu giữ lại tài nguyên, gắn người sở hữu, lý do, thời hạn và kế hoạch thu hồi.
- Ghi nhận cleanup thành công hay thất bại riêng với kết quả test.

Không nên để lỗi cleanup ghi đè lỗi chức năng ban đầu. Ví dụ, nếu hệ thống không tạo booking như mong đợi nhưng thao tác xóa fixture cũng thất bại, cần ghi cả hai vấn đề. Lỗi chính của test và lỗi cleanup có thể có nguyên nhân khác nhau.

### Test bị gián đoạn

- Dùng test run ID để tìm tài nguyên đã tạo trước thời điểm gián đoạn.
- Kiểm tra trạng thái hiện tại trước khi quyết định hành động tiếp theo.
- Không gửi lại yêu cầu tạo tài nguyên khi chưa biết yêu cầu trước đã được xử lý hay chưa.
- Chạy cleanup theo cách lặp an toàn và có giới hạn.
- Nếu không xác định được quyền sở hữu hoặc trạng thái, cách ly tài nguyên và chuyển cho người vận hành.

Với pipeline tự động, nên đặt cleanup trong cơ chế luôn được gọi sau khi test kết thúc, kể cả khi assertion hoặc bước thực thi phát sinh lỗi. Tuy nhiên, cleanup chỉ được chạy sau khi các bằng chứng cần thiết đã được thu thập hoặc lưu ở vị trí an toàn.

## 8. Quản lý tài nguyên bất đồng bộ và dùng chung

Một số tài nguyên không được giải phóng ngay lập tức. Queue có thể còn message, job có thể đang chạy, cache có thể hết hạn sau một khoảng thời gian, hoặc dịch vụ khác cần thời gian đồng bộ trạng thái.

Trong các trường hợp này:

- Xác định sự kiện báo hiệu tài nguyên đã hoàn tất hoặc có thể giải phóng.
- Dùng polling có giới hạn hoặc callback theo cơ chế của hệ thống; tránh chờ vô hạn.
- Ghi timeout và trạng thái quan sát được nếu quá thời hạn.
- Phân biệt “đã gửi yêu cầu cleanup” với “đã xác minh cleanup thành công”.
- Với tài nguyên có TTL, ghi rõ thời gian hết hạn và ai chịu trách nhiệm xác minh sau đó.
- Với tài nguyên chia sẻ, dùng lease hoặc cơ chế khóa có chủ sở hữu và thời hạn nếu hệ thống hỗ trợ.

Không nên coi việc gửi lệnh xóa là bằng chứng tài nguyên đã được dọn. Hãy kiểm tra trạng thái cuối hoặc khả năng sử dụng lại theo tiêu chí cụ thể.

## 9. Tổ chức test case và procedure để cleanup không bị bỏ sót

Một test case có thể chứa mục Cleanup riêng hoặc tham chiếu tới một test procedure dùng chung. Cách tổ chức nào cũng được, miễn là người thực thi biết trách nhiệm dọn tài nguyên thuộc về ai và làm thế nào để xác minh.

Mẫu cấu trúc có thể gồm:

| Trường test case | Nội dung |
|---|---|
| ID / Name | Mã và mục tiêu ca kiểm thử. |
| Requirement / Traceability | Yêu cầu, quy tắc và condition liên quan. |
| Preconditions | Trạng thái ban đầu và dữ liệu cần có. |
| Test data | Đầu vào và định danh tài nguyên fixture. |
| Steps | Hành động theo thứ tự. |
| Expected results | Phản hồi hoặc kết quả cần quan sát ở từng bước. |
| Postconditions | Trạng thái nghiệp vụ/hệ thống phải tồn tại sau luồng. |
| Cleanup requirements | Tài nguyên cần xử lý, hành động, thứ tự, chủ sở hữu và cách xác minh. |
| Evidence | Log, ảnh, mã giao dịch và trạng thái trước/sau. |
| Execution record | Kết quả test và trạng thái cleanup. |

Nếu nhiều ca dùng chung một fixture, phải quy định ca nào tạo, ca nào sử dụng và ca nào chịu trách nhiệm dọn. Không để hai ca cùng nghĩ ca kia sẽ xóa tài nguyên. Với suite chạy song song, mỗi lần chạy nên có namespace hoặc định danh riêng để tránh dọn nhầm tài nguyên của ca khác.

Một số nhóm giữ dữ liệu sau test để phục vụ kiểm tra thủ công hoặc chạy ca phụ thuộc. Khi đó, ghi rõ trạng thái chuyển giao, người hoặc job nhận tài nguyên, thời hạn giữ và điều kiện cleanup cuối cùng.

## 10. Kiểm tra chất lượng postcondition và cleanup

Trước khi đưa test case vào thực thi, hãy tự hỏi:

- Postcondition mô tả trạng thái cụ thể và có thể xác minh không?
- Có phân biệt được trạng thái nghiệp vụ cần giữ để chứng minh với trạng thái môi trường cần khôi phục không?
- Các nhánh thành công, thất bại và bị hủy có postcondition phù hợp không?
- Tài nguyên được tạo hoặc thay đổi đã được liệt kê đầy đủ chưa?
- Cleanup có định danh đủ hẹp để chỉ tác động tài nguyên của test run hiện tại không?
- Thứ tự cleanup có tuân theo quan hệ phụ thuộc không?
- Cleanup có thể chạy lại an toàn sau lỗi hoặc retry không?
- Bằng chứng cần thiết đã được lưu trước khi xóa hoặc khôi phục chưa?
- Có bước xác minh sau cleanup và thời hạn chờ cho tác vụ bất đồng bộ không?
- Lỗi cleanup được ghi nhận riêng, không che khuất lỗi test ban đầu không?
- Trách nhiệm dọn tài nguyên dùng chung hoặc fixture được giao rõ ràng không?
- Nếu tài nguyên được giữ lại, có chủ sở hữu, lý do và thời hạn thu hồi không?

## 11. Lỗi thường gặp

- **Bỏ trống postcondition:** người thực thi không biết trạng thái hệ thống cần kiểm tra sau luồng. Hãy mô tả trạng thái và đối tượng cụ thể.
- **Coi expected result là postcondition:** phản hồi thành công được kiểm tra nhưng trạng thái dữ liệu thực tế chưa được xác minh. Hãy xác định cả phản hồi và trạng thái cuối khi yêu cầu cần cả hai.
- **Cleanup trước khi xác minh:** dữ liệu bị xóa trước khi nhóm chứng minh hành vi cần kiểm tra. Hãy xác minh postcondition và lưu bằng chứng trước.
- **Cleanup quá rộng:** thao tác xóa ảnh hưởng tới dữ liệu của nhóm khác. Hãy dùng định danh theo test run và kiểm tra quyền sở hữu.
- **Chỉ dọn khi test đạt:** tài nguyên còn sót sau assertion thất bại. Hãy thiết kế cleanup cho mọi đường kết thúc.
- **Không kiểm tra kết quả dọn dẹp:** lệnh cleanup đã chạy nhưng tài nguyên vẫn bị giữ. Hãy xác minh trạng thái cuối.
- **Dùng lại dữ liệu không cô lập:** các test chạy song song ghi đè hoặc xóa dữ liệu của nhau. Hãy tách namespace và định danh.
- **Không lưu bằng chứng:** cleanup làm mất dữ liệu cần để điều tra. Hãy lưu bằng chứng trước khi khôi phục.
- **Không xử lý tài nguyên bất đồng bộ:** test kết thúc nhưng job hoặc reservation vẫn còn hoạt động. Hãy xác định tín hiệu hoàn tất, timeout và chủ sở hữu.
- **Để cleanup che lỗi chính:** báo cáo chỉ hiển thị lỗi teardown. Hãy ghi riêng kết quả test và kết quả cleanup.

## 12. Nguyên tắc thực hành

Mỗi test case có thay đổi trạng thái nên trả lời được hai câu hỏi: sau luồng cần kiểm tra, hệ thống phải ở trạng thái nào; và sau khi đã xác minh, tài nguyên thử nghiệm nào cần được giữ, khôi phục hoặc giải phóng? Ghi rõ postcondition giúp xác nhận hành vi nghiệp vụ. Ghi rõ cleanup giúp bảo vệ tính độc lập của các lần chạy và tránh để lại tác động ngoài dự kiến.

Hãy xác minh trạng thái cần kiểm tra trước, lưu bằng chứng, rồi dọn đúng tài nguyên thuộc lần chạy hiện tại. Nếu cleanup thất bại hoặc tài nguyên cần được giữ để điều tra, ghi rõ trạng thái, lý do và người chịu trách nhiệm. Cách làm này giúp test case có thể lặp lại, dễ vận hành và truy vết được từ yêu cầu đến trạng thái sau kiểm thử.
