# Khảo sát dữ liệu giao dịch, sự kiện, CRM, khảo sát và nguồn bên ngoài

Một nhóm kinh doanh hỏi: “Vì sao yêu cầu thuê được xác nhận chậm, và nên ưu tiên cải tiến ở đâu?”. Dữ liệu giao dịch có thể cho biết **yêu cầu nào được xác nhận đúng hạn**; nhật ký sự kiện cho biết **người dùng thao tác qua những bước nào**; CRM bổ sung **bối cảnh khách hàng**; khảo sát phản ánh **trải nghiệm được người trả lời thuật lại**; còn dữ liệu bên ngoài giúp xem xét **thời tiết, lịch nghỉ hoặc biến động thị trường**. Tuy nhiên, không nguồn nào tự động trả lời trọn vẹn câu hỏi.

Trong **Data Analytics**, trước khi khám phá dữ liệu bằng Python hoặc R, phân khúc người dùng, kiểm định giả thuyết, đánh giá thử nghiệm hoặc dự báo, người phân tích phải khảo sát nguồn dữ liệu: nguồn ghi nhận điều gì, ở cấp độ nào, cập nhật khi nào, có thể nối với nguồn khác không và giới hạn suy luận đến đâu. Khảo sát nguồn là bước chuyển từ nhu cầu kinh doanh sang **kế hoạch phân tích có căn cứ**, chứ không chỉ là lập danh sách bảng.

Sau bài học, người học có thể:

- Phân biệt mục đích, cấu trúc và hạn chế của **dữ liệu giao dịch**, **sự kiện**, **CRM**, **khảo sát** và **nguồn bên ngoài**.
- Tạo danh mục nguồn (*source inventory*) thể hiện chủ sở hữu, đơn vị quan sát, khóa định danh, lịch sử, độ trễ, chất lượng và điều kiện sử dụng.
- Xác định nguồn dữ liệu chính (*source of truth*) cho từng khái niệm và kiểm tra chênh lệch khi nhiều nguồn cùng ghi nhận một hoạt động.
- Thiết kế bước nối nguồn tránh đếm trùng, ghép sai đối tượng, lệch mốc thời gian và làm lộ thông tin không cần thiết.
- Tách điều dữ liệu **đo được**, điều mới chỉ là **giả thuyết**, và điều chưa thể kết luận để đề xuất bước phân tích tiếp theo.

## 1. Khảo sát nguồn bắt đầu từ quyết định cần hỗ trợ

Không có một loại dữ liệu “tốt nhất” cho mọi câu hỏi. Chất lượng một nguồn chỉ có ý nghĩa khi xét đối với **mục đích sử dụng cụ thể**.

Ví dụ, cùng vấn đề tỷ lệ xác nhận yêu cầu thuê thấp:

| Câu hỏi phân tích | Nguồn phù hợp ưu tiên | Vì sao cần nguồn đó? |
| --- | --- | --- |
| Bao nhiêu yêu cầu hợp lệ được xác nhận trong 24 giờ? | Hệ thống giao dịch hoặc trạng thái nghiệp vụ có lịch sử thời gian | Cần biết chính xác yêu cầu nào được tạo, xác nhận lúc nào và hợp lệ theo quy tắc nào. |
| Người dùng bị gián đoạn ở màn hình hoặc thao tác nào? | Event tracking trên web/app, kết hợp dữ liệu lỗi kỹ thuật | Cần chuỗi hành vi và lỗi xảy ra trước khi gửi yêu cầu. |
| Vấn đề tập trung ở khách mới hay khách lâu năm? | Giao dịch + CRM hoặc dữ liệu tài khoản có lịch sử | Cần định nghĩa phân khúc khách hàng tại thời điểm phát sinh yêu cầu. |
| Khách nhận xét lý do bỏ quy trình là gì? | Khảo sát, phỏng vấn hoặc phản hồi hỗ trợ | Ghi nhận nhận thức và trải nghiệm, cần xem xét thiên lệch người trả lời. |
| Tình trạng có liên quan đến ngày lễ hoặc điều kiện thời tiết không? | Nguồn ngoài có thời gian, địa bàn và xuất xứ rõ ràng | Cung cấp bối cảnh, nhưng tương quan không tự chứng minh nguyên nhân. |
| Thay đổi giao diện có gây cải thiện không? | Dữ liệu phân nhóm thử nghiệm + giao dịch + sự kiện | Cần thiết kế nhận diện tác động, không thể suy ra chỉ từ dashboard trước–sau. |

Cách làm hiệu quả là **viết câu hỏi con trước, rồi ghép từng câu hỏi với nguồn và trường dữ liệu cần thiết**. Nếu cần kiểm định tác động mà hệ thống không có lịch sử phân nhóm thí nghiệm, phải nêu khoảng trống này ngay trong kế hoạch.

### Bốn câu hỏi nền tảng cho mọi nguồn

1. **Đơn vị quan sát là gì?** Một yêu cầu, đơn thuê, người dùng, phiên truy cập, sự kiện, lần trả lời hay một ngày ở một địa bàn?
2. **Thời gian nào đang được ghi?** Lúc hoạt động xảy ra, lúc hệ thống nhận dữ liệu, lúc bản ghi có hiệu lực hay lúc dữ liệu được xuất?
3. **Nguồn đại diện cho ai?** Toàn bộ khách hàng, người tạo giao dịch, người đồng ý theo dõi, người nhận khảo sát hay chỉ khách đã trả lời?
4. **Nguồn được dùng để kết luận điều gì?** Trạng thái nghiệp vụ, hành vi đo bằng sự kiện, hồ sơ quan hệ, ý kiến tự thuật hay yếu tố bối cảnh?

## 2. Bảng so sánh nhanh năm nhóm nguồn

| Nhóm nguồn | Đơn vị thường gặp | Thế mạnh | Điểm cần cảnh giác |
| --- | --- | --- | --- |
| **Giao dịch** | Yêu cầu thuê, đơn, thanh toán, hoàn tiền | Trạng thái và kết quả nghiệp vụ; thường có ID và quy tắc xác nhận | Chỉnh sửa trạng thái, hoàn/hủy, lịch sử thiếu, giao dịch chưa hoàn tất, bảng có nhiều phiên bản cùng đơn |
| **Sự kiện** | Một sự kiện tương tác hoặc hệ thống | Chuỗi hành vi, phễu, thời điểm thao tác, lỗi kỹ thuật | Mất sự kiện, gửi lặp, lệch thời gian, phiên bản SDK, chặn theo dõi, ID không khớp |
| **CRM** | Khách hàng, lead, tài khoản, lần tương tác | Phân khúc, vòng đời, kênh chăm sóc, lịch sử quan hệ | Dữ liệu nhập tay, trùng hồ sơ, trường thay đổi theo thời gian, khác định danh với sản phẩm |
| **Khảo sát** | Người trả lời, lời đáp, câu hỏi, đợt khảo sát | Động cơ tự thuật, mức hài lòng, lý do người dùng nêu | Không phản hồi, chọn mẫu không đại diện, hiệu ứng câu hỏi, tự nhớ sai, cỡ mẫu nhỏ |
| **Bên ngoài** | Ngày–địa bàn, chỉ số thị trường, thời tiết, lịch sự kiện | Bối cảnh bổ sung cho mô tả và dự báo | Khác phạm vi/độ phân giải, thay đổi phương pháp, bản sửa về sau, điều kiện cấp phép |

Lưu ý: “giao dịch” không mặc nhiên chính xác hơn “sự kiện” ở mọi câu hỏi. Bảng giao dịch có thể là nguồn chuẩn cho **trạng thái đơn cuối cùng**, nhưng không thể cho biết chính xác **người dùng đã nhìn thấy nút nào** nếu hành vi đó chỉ tồn tại trong event tracking. Ngược lại, sự kiện “payment_success” trên ứng dụng không nhất thiết là bằng chứng cuối cùng rằng tiền đã được ghi nhận trong hệ thống thanh toán.

## 3. Khảo sát dữ liệu giao dịch

Dữ liệu giao dịch mô tả sự thay đổi có ý nghĩa nghiệp vụ: tạo yêu cầu thuê, chấp thuận, xác nhận, hủy, thanh toán, hoàn tiền, giao/nhận tài sản hoặc hoàn tất đơn.

### 3.1. Kiểm tra mô hình nghiệp vụ trước khi đếm

Một hệ thống có thể lưu riêng:

- **Yêu cầu thuê** (*request*): người dùng gửi mong muốn thuê.
- **Đơn thuê** (*order/booking*): yêu cầu được chuyển thành giao dịch theo quy trình.
- **Thanh toán** (*payment*): một đơn có thể có nhiều lần thử thanh toán, giao dịch trả tiền hoặc hoàn tiền.
- **Lịch sử trạng thái**: một yêu cầu có thể đi qua nhiều trạng thái và xuất hiện trên nhiều dòng.

Vì vậy, một dòng trong bảng thanh toán chưa chắc tương đương một đơn thuê và một dòng lịch sử trạng thái chưa chắc tương đương một yêu cầu duy nhất.

| Trường cần hỏi | Ví dụ cần xác nhận |
| --- | --- |
| Khóa nghiệp vụ | request_id, booking_id, payment_id có quan hệ một–một hay một–nhiều? |
| Cấp độ bảng (*grain*) | Một dòng mỗi yêu cầu hiện tại, hay một dòng mỗi lần trạng thái thay đổi? |
| Trạng thái | Đơn hủy sau khi được xác nhận có còn được tính “từng được xác nhận” không? |
| Thời điểm | created_at và confirmed_at là thời điểm thực tế, thời điểm nhận hay thời điểm sửa? |
| Điều chỉnh | Hoàn tiền, đổi lịch, hủy và khôi phục đơn được phản ánh như thế nào? |
| Lưu trữ lịch sử | Có thể lấy trạng thái tại một thời điểm trong quá khứ không? |
| Độ trễ | Có quy trình xử lý theo lô khiến trạng thái đến muộn không? |

### 3.2. Phân biệt bảng trạng thái hiện tại với nhật ký lịch sử

Giả sử lúc đầu một đơn ở trạng thái **confirmed**, về sau bị **cancelled**. Nếu bảng chỉ lưu trạng thái hiện tại, truy vấn “có từng được xác nhận trong 24 giờ?” không thể luôn trả lời bằng trường status hiện tại. Cần lịch sử chuyển trạng thái, trường first_confirmed_at đáng tin cậy hoặc một nguồn tương đương.

Tương tự, doanh thu ghi nhận, giá trị đơn đã đặt và dòng tiền thực thu là những khái niệm khác nhau. Khi đo doanh thu, phải xác nhận cách tính thuế, phí, hoàn tiền, đơn vị tiền tệ và kỳ ghi nhận.

### 3.3. Các kiểm tra ban đầu

- ID giao dịch rỗng hoặc trùng ngoài mong đợi.
- Sự kiện kết thúc xảy ra trước thời điểm bắt đầu.
- Trạng thái bất hợp lệ so với quy trình nghiệp vụ.
- Giao dịch bị xóa mềm hoặc được bổ sung muộn.
- Phân bố đơn theo ngày, trạng thái và địa bàn; phát hiện đột biến do thay đổi hệ thống.
- Tính đối chiếu với báo cáo vận hành hoặc sổ cái thích hợp, khi mục tiêu phân tích đòi hỏi.

Nếu cần tính tỷ lệ thành công theo cohort, phải giữ **các giao dịch không thành công** ở mẫu số theo điều kiện nghiệp vụ đã xác định. Chỉ truy vấn các dòng “thành công” rồi lấy làm quần thể ban đầu sẽ tạo thiên lệch.

## 4. Khảo sát dữ liệu sự kiện (*event tracking*)

Sự kiện thường mô tả một hành động tại thời điểm cụ thể: mở trang, nhấn nút, bắt đầu nhập, gửi yêu cầu, gặp lỗi hoặc hoàn thành một bước.

Một bản ghi có thể chứa:

| Trường | Ý nghĩa | Kiểm tra cần làm |
| --- | --- | --- |
| event_id | ID của một lần ghi sự kiện | Có đảm bảo duy nhất qua các lần gửi lại không? |
| event_name | Tên hành động | Có thay đổi tên khi cập nhật ứng dụng không? |
| event_time | Thời điểm hành động | Theo đồng hồ client hay server; có lệch giờ không? |
| received_at | Thời điểm hệ thống nhận | Có dữ liệu đến muộn hoặc nhận không theo thứ tự không? |
| user_id / anonymous_id | Định danh người dùng | Khi đăng nhập, có quy tắc nối danh tính trước–sau không? |
| session_id | Phiên tương tác | Thời gian timeout và phiên đa thiết bị được xử lý ra sao? |
| request_id | Khóa tham chiếu nghiệp vụ | Có mặt trên tất cả sự kiện quan trọng, có khớp hệ giao dịch không? |
| source / app_version | Nơi phát sinh và phiên bản | Các bản app có ghi cùng sơ đồ sự kiện không? |

### 4.1. Sự kiện gửi đi không đồng nghĩa hành động đã thành công

Ví dụ:

- **rental_submit_clicked**: người dùng nhấn gửi.
- **rental_submit_requested**: hệ thống nhận yêu cầu tạo đơn.
- **rental_request_created**: máy chủ xác nhận tạo một yêu cầu hợp lệ.
- **rental_request_confirmed**: quy trình nghiệp vụ xác nhận yêu cầu.

Nếu dùng sự kiện nhấn nút để đếm số yêu cầu thuê tạo thành công, các cú nhấn lặp và trường hợp mạng lỗi sẽ làm tăng số liệu. Cần chọn nguồn sự thật theo ý nghĩa của KPI: sự kiện client phục vụ phân tích thao tác; bản ghi server/giao dịch phục vụ xác nhận kết quả nghiệp vụ.

### 4.2. Những nguyên nhân khiến log khó tin cậy

Các hệ thống tracking có thể gửi lại sự kiện (*at-least-once delivery*), mất sự kiện vì mạng, bị công cụ bảo vệ quyền riêng tư chặn, ghi nhận theo phiên bản SDK khác nhau hoặc gửi sự kiện đến theo thứ tự không đúng thực tế. Đồng hồ thiết bị sai có thể làm event_time lệch đáng kể so với received_at.

Trước khi vẽ phễu cần kiểm tra:

1. Tên và ý nghĩa từng bước phễu đã chuẩn hóa theo phiên bản app hay chưa?
2. Tỷ lệ thiếu request_id/user_id có tập trung ở thiết bị hoặc phiên bản nào không?
3. Một người có thể lặp bước hoặc quay lại bước trước không? Quy tắc chọn lần đầu/lần cuối là gì?
4. Các sự kiện có phải là điều kiện **bắt buộc** của hành trình hay có nhánh hợp lệ đi vòng qua bước?
5. Số lượng sự kiện cấp server có đối chiếu được với nghiệp vụ tương ứng không?
6. Có khả năng tracking mới được cài khiến số lượt ghi tăng mà hành vi thật không đổi không?

**Phễu sự kiện** cho biết hành vi được ghi nhận ở từng bước; nó không tự nói vì sao một người bỏ bước đó. Phát hiện điểm rơi lớn là đầu mối để kiểm tra kỹ thuật, khảo sát hoặc thiết kế thí nghiệm.

## 5. Khảo sát dữ liệu CRM

CRM lưu thông tin quan hệ và tương tác với khách: lead, liên hệ, tổ chức, vòng đời khách hàng, nguồn tiếp cận, lịch sử hỗ trợ, nhân viên phụ trách và chiến dịch chăm sóc.

### 5.1. Bài toán định danh

Một người có thể có:

- Một **product_user_id** trong ứng dụng.
- Nhiều **contact_id** trong CRM vì nhập trùng, thay đổi email hoặc tạo lại hồ sơ.
- Một **account_id** nếu khách thuộc tổ chức.
- Nhiều **ticket_id** trong hệ chăm sóc.

Không thể nối dữ liệu chỉ vì hai trường cùng tên “customer_id”. Phải xác nhận chúng cùng hệ định danh và quan hệ một–một, một–nhiều hay nhiều–nhiều.

Bảng ánh xạ định danh (*identity mapping*) cần nêu nguồn ánh xạ, độ tin cậy, thời điểm có hiệu lực và trường hợp không khớp. Khi nhiều hồ sơ cùng trỏ về một khách, cần có quy tắc hợp nhất đã được phê duyệt. Không nên tự nối dựa trên tên hoặc địa chỉ email gần giống vì có thể ghép nhầm người.

### 5.2. Hồ sơ CRM thường thay đổi theo thời gian

Trạng thái “khách VIP” vào tháng 12 không chứng minh người đó đã là VIP vào tháng 3. Khi phân khúc giao dịch lịch sử, nên dùng **trạng thái có hiệu lực tại thời điểm giao dịch** nếu câu hỏi yêu cầu quan điểm lịch sử (*point-in-time join*).

| Thuộc tính CRM | Cần xác minh |
| --- | --- |
| acquisition_channel | Nguồn gốc đầu tiên hay kênh tương tác gần nhất? Có bị ghi đè không? |
| customer_tier | Mốc ngày và lịch sử thay đổi cấp độ? |
| owner / sales_stage | Nhập thủ công hay tự động? Có quy tắc chuẩn giữa các nhóm không? |
| region | Nơi cư trú, khu vực phụ trách hay địa điểm giao dịch? |
| consent / contact_preference | Được dùng để liên hệ, khảo sát hoặc phân tích trong phạm vi nào? |

CRM rất hữu ích để **mô tả phân khúc** và đặt giả thuyết. Tuy nhiên, phân khúc dựa trên trường được cập nhật *sau* kết quả có thể gây **rò rỉ thông tin tương lai** hoặc đảo ngược quan hệ thời gian.

## 6. Khảo sát dữ liệu khảo sát người dùng

Khảo sát có thể giải thích điều người dùng **cảm nhận và tự thuật**, đặc biệt khi hành vi quan sát không nói rõ động cơ. Nhưng kết quả khảo sát không mặc nhiên đại diện cho toàn bộ khách.

### 6.1. Khảo sát được gửi cho ai?

Cần xem:

1. **Quần thể mục tiêu:** Tất cả khách từng gửi yêu cầu, khách hủy, hay chỉ khách đã hoàn tất đơn?
2. **Khung chọn mẫu:** Danh sách người có thể được mời. Có thiếu khách chưa đăng nhập hoặc không có email không?
3. **Cách chọn và mời:** Ngẫu nhiên, theo quota, chỉ mời khách hỗ trợ, hay hiển thị trong ứng dụng?
4. **Số mời và số trả lời hợp lệ:** Tỷ lệ phản hồi; trường hợp trả lời trùng hoặc bỏ dở.
5. **Thời điểm khảo sát:** Ngay sau trải nghiệm hay nhiều tuần sau; có sai lệch trí nhớ không?
6. **Thiết kế câu hỏi:** Có dẫn dắt, thiếu lựa chọn “khác”, thay đổi câu chữ giữa các đợt không?
7. **Điều kiện riêng tư và quyền dùng:** Người trả lời được thông báo và dữ liệu được sử dụng đúng mục đích chưa?

Ví dụ, nếu 200 khách được mời và 48 người trả lời hợp lệ, **tỷ lệ phản hồi là 48/200 = 24%**. Nếu 30/48 người trả lời nói “thời gian xác nhận lâu”, chỉ có thể phát biểu **62,5% người trả lời hợp lệ nêu lý do này**, chưa thể nói 62,5% của toàn bộ khách hàng gặp cùng vấn đề.

### 6.2. Thiên lệch chọn mẫu và không phản hồi

Khách bực bội có thể có xu hướng trả lời nhiều hơn; khách hài lòng cũng có thể dễ hợp tác hơn. Nếu chỉ khảo sát khách đã hoàn thành đơn, nhóm khách từ bỏ giữa chừng không nằm trong khung khảo sát. Quy mô mẫu lớn không tự khắc phục thiếu đại diện.

Có thể so sánh cơ cấu người trả lời với quần thể mục tiêu theo thiết bị, khu vực, loại khách hoặc trạng thái đơn. Nếu phù hợp, sử dụng trọng số hoặc phương pháp điều chỉnh không phản hồi; đồng thời nêu giả định và giới hạn. Không nên dùng trọng số như một cách bảo đảm xóa hết thiên lệch khi nguyên nhân không phản hồi chưa được quan sát.

### 6.3. Trả lời mở và kết quả định tính

Các câu trả lời tự do có thể được mã hóa thành nhóm vấn đề, phân tích văn bản hoặc kết hợp nghiên cứu định tính. Nên giữ nguyên ngữ cảnh, định nghĩa quy tắc gán nhãn, xử lý nhiều chủ đề trong một câu trả lời và kiểm tra độ nhất quán giữa người mã hóa khi cần.

Một trích dẫn hay chủ đề xuất hiện nhiều lần **không tương đương bằng chứng nhân quả**. Nó giúp hình thành hoặc ưu tiên giả thuyết để kiểm định.

## 7. Khảo sát dữ liệu bên ngoài

Nguồn bên ngoài có thể gồm: lịch nghỉ lễ, thời tiết, dân số khu vực, chỉ số kinh tế, giá thị trường, dữ liệu giao thông, thời điểm sự kiện lớn hoặc thông tin công khai từ cơ quan thống kê. Mức độ hữu ích phụ thuộc trực tiếp vào câu hỏi đang phân tích.

| Thành phần cần kiểm tra | Câu hỏi thực hành |
| --- | --- |
| Nhà cung cấp và phương pháp | Ai công bố, dữ liệu đo hay ước lượng, định nghĩa có thay đổi không? |
| Độ phân giải | Dữ liệu theo giờ, ngày, tháng; theo phường, quận, tỉnh hay cả nước? |
| Phạm vi bao phủ | Có đầy đủ khu vực và khoảng thời gian mà giao dịch đang xét không? |
| Mốc công bố và sửa đổi | Tại thời điểm ra quyết định trước đây, dữ liệu này đã được công bố chưa? Có bản chỉnh sửa sau không? |
| Đơn vị và quy ước | °C, mm mưa, %, đơn vị tiền tệ, ngày địa phương, mã vùng? |
| Thiếu dữ liệu và ngoại lệ | Ngày không có bản ghi có nghĩa là 0, hay là chưa đo? |
| Giấy phép và quyền sử dụng | Có được lưu trữ, tái phân phối, đào tạo mô hình hoặc đưa vào sản phẩm không? |

### 7.1. Nối theo thời gian và địa lý

Nếu muốn đánh giá tương quan giữa mưa và số yêu cầu thuê, cần thống nhất **ngày địa phương** và **vùng địa lý thực sự liên quan tới giao dịch**. Thời tiết nơi khách mở ứng dụng có thể khác nơi tài sản được thuê.

Ghép thời tiết hằng ngày của cả thành phố vào từng giao dịch là một cách bổ sung bối cảnh, nhưng mọi giao dịch cùng ngày sẽ dùng chung giá trị thời tiết. Khi kiểm định thống kê cần xem xét các quan sát dùng chung điều kiện và các yếu tố khác như cuối tuần, mùa vụ, quảng cáo.

**Không suy luận tác động nhân quả chỉ vì doanh số ngày mưa thấp hơn.** Nhu cầu, khuyến mại và tính sẵn có của tài sản có thể cùng biến động với thời tiết.

### 7.2. Không dùng dữ liệu “từ tương lai” để đánh giá dự báo quá khứ

Ví dụ, dự báo đặt thuê cho ngày 10/05 được lập từ ngày 09/05 chỉ có thể sử dụng **dự báo thời tiết khả dụng ngày 09/05**, chứ không được dùng quan sát mưa thực tế của ngày 10/05 như thể đã biết. Với chỉ số kinh tế được điều chỉnh sau công bố, đánh giá dự báo nghiêm túc phải xét dữ liệu **theo phiên bản đã có tại thời điểm ra dự báo** nếu bản sửa có ảnh hưởng đáng kể.

Đây là nguyên tắc tránh **data leakage**: một biến có vẻ dự báo tốt trên dữ liệu lịch sử nhưng không tồn tại khi hệ thống cần ra quyết định thực.

## 8. Lập danh mục nguồn (*source inventory*) trước khi truy vấn sâu

Mỗi nguồn nên có một phiếu thông tin gọn, đủ để người khác hiểu và đánh giá khả năng sử dụng.

| Trường danh mục | Nội dung cần ghi |
| --- | --- |
| Tên nguồn và người phụ trách | Hệ thống, bảng/API, đội sở hữu, đầu mối giải đáp ngữ nghĩa |
| Mục đích và khái niệm đo | Ghi hành vi, trạng thái nghiệp vụ, hồ sơ khách, ý kiến hay bối cảnh? |
| Đơn vị quan sát (*grain*) | Một dòng là một đơn, trạng thái, sự kiện, khách, câu trả lời hay ngày–vùng? |
| Khóa và quan hệ | Khóa chính, khóa tham chiếu, khả năng trùng và ánh xạ danh tính |
| Mốc thời gian | event time, created_at, updated_at, thời gian hiệu lực, thời điểm nạp |
| Độ bao phủ và độ trễ | Từ ngày nào, đến ngày nào, có hoàn chỉnh cho giai đoạn phân tích không? |
| Chất lượng và thay đổi | Tỷ lệ thiếu/trùng, bất thường, thay đổi schema, lịch sử sửa chữa |
| Quyền truy cập và điều kiện sử dụng | Vai trò được phép truy cập, mục đích sử dụng, thời hạn lưu giữ |
| Nguồn chuẩn cho trường nào | Giao dịch chuẩn cho trạng thái đơn; sự kiện chuẩn cho thao tác giao diện... |
| Các giới hạn | Không đo nguyên nhân, mẫu khảo sát không đại diện, dữ liệu ngoài chỉ có cấp tỉnh... |

Ví dụ danh mục tối giản cho quyết định về xác nhận đơn:

| Nguồn | Grain / khóa | Vai trò | Rủi ro ưu tiên |
| --- | --- | --- | --- |
| requests | 1 yêu cầu / request_id | Mẫu số, thời điểm tạo, trạng thái hợp lệ | Khóa trùng, thời gian tạo, yêu cầu bị sửa |
| request_status_history | 1 lần đổi trạng thái / status_event_id | Thời điểm xác nhận đầu tiên | Bỏ sót lịch sử, thứ tự sự kiện |
| app_events | 1 sự kiện / event_id | Phễu hành vi và lỗi thao tác | Gửi lặp, thiếu request_id, khác phiên bản app |
| crm_contacts | 1 hồ sơ / contact_id | Phân khúc khách hàng | Trùng contact, thuộc tính hiện tại thay cho lịch sử |
| survey_responses | 1 lượt trả lời / response_id | Động cơ và phản hồi | Không phản hồi, chọn mẫu, không có consent |
| weather_daily | 1 ngày–vùng / region_id + local_date | Bối cảnh điều kiện bên ngoài | Khác vùng, độ trễ công bố, nguồn không tương thích |

Danh mục không thay thế việc đọc định nghĩa từ chủ sở hữu. Hai bảng có thể cùng tên trường request_id nhưng một bảng chứa ID phía khách và bảng khác chứa ID phía nhà cung cấp. Trước khi join cần biết chính xác mối quan hệ.

## 9. Nối các nguồn: khóa, mức chi tiết và thời điểm

Một lỗi nguy hiểm trong Data Analytics là kết hợp bảng mà không kiểm soát số dòng tăng sau khi nối (*join fanout*).

Giả sử:

- Bảng **requests** có một dòng mỗi yêu cầu.
- Bảng **events** có năm sự kiện cho một yêu cầu.
- Bảng **survey_responses** có hai câu trả lời liên quan đến một yêu cầu.

Nối trực tiếp cả ba bảng có thể tạo **5 × 2 = 10 dòng** cho một yêu cầu. Nếu cộng giá trị đơn thuê sau khi nối, tổng có thể bị nhân lên mười lần.

### 9.1. Các bước nối an toàn

1. **Xác định bảng gốc và đơn vị phân tích.** Ví dụ, KPI theo yêu cầu thuê có requests làm bảng gốc, một dòng mỗi request_id.
2. **Kiểm tra khóa của từng bên.** Đếm số dòng, số khóa phân biệt, số giá trị thiếu và các khóa trùng.
3. **Tổng hợp nguồn một–nhiều về đúng grain trước khi join.** Ví dụ, một dòng mỗi request_id chứa first_submit_event_at, số lần nhấn gửi, có gặp lỗi hay không.
4. **Kiểm tra quan hệ sau nối.** Số dòng bảng gốc có còn giữ nguyên? Bao nhiêu ID không nối được? Có bản ghi ngoài quần thể không?
5. **Kiểm tra thời gian.** Thuộc tính CRM phải có hiệu lực tại thời điểm yêu cầu nếu câu hỏi liên quan lịch sử; sự kiện không thể xảy ra trước khi người dùng có cơ hội thực hiện.
6. **Báo cáo độ bao phủ và khả năng sai lệch.** Người dùng không có CRM hoặc sự kiện có khác có hệ thống với người còn lại không?

Tùy mục tiêu, join **LEFT** từ bảng quần thể chính giúp giữ cả những đơn vị không có dữ liệu phụ trợ. Nhưng khi tính phân tích theo phân khúc bổ sung, cần xử lý nhóm “không có thông tin” riêng và phân biệt thiếu dữ liệu với đặc tính thật.

### 9.2. Phân biệt ID không khớp với hành vi không xảy ra

Không tìm thấy sự kiện “submit_clicked” cho một yêu cầu **không chứng minh** người dùng đã bỏ qua nút. Có thể event tracking thiếu, request_id không được truyền, sự kiện đến muộn hoặc đơn được tạo qua API khác.

Tương tự, không có contact CRM không có nghĩa khách là “khách mới”; có thể chưa đồng bộ hoặc khách sử dụng ẩn danh. Mỗi bước join cần cho phép kết quả **không xác định** khi thiếu chứng cứ.

### 9.3. Point-in-time join và tránh dùng thông tin sau kết quả

Nếu phân tích khả năng khách hoàn tất đơn, không được dùng nhãn “khách trung thành” đã được gán **sau khi** khách hoàn tất đơn để mô tả khả năng tại thời điểm gửi yêu cầu. Với dữ liệu CRM có lịch sử hiệu lực, nguyên tắc là:

**Chọn bản ghi CRM có thời điểm bắt đầu hiệu lực không sau mốc của yêu cầu và thời điểm kết thúc hiệu lực sau mốc đó**; nếu có nhiều bản hợp lệ, phải kiểm tra chất lượng quy tắc ghi lịch sử thay vì chọn tùy tiện.

Đây là yêu cầu quan trọng cho phân khúc lịch sử, dự báo và kiểm định giả thuyết có sử dụng biến giải thích.

## 10. Khảo sát chất lượng bằng những phép đo có thể lặp lại

Nên ưu tiên một lượt **data profiling** ngắn trước khi chạy phân tích chính. Chất lượng là khái niệm nhiều chiều; không nên rút về một điểm số tùy ý.

| Khía cạnh | Phép kiểm tra gợi ý | Ý nghĩa đối với phân tích |
| --- | --- | --- |
| **Đầy đủ** (*completeness*) | % thiếu ID, timestamp, trạng thái, phân khúc | Thiếu trường thiết yếu có thể làm sai tử số, mẫu số hoặc join |
| **Duy nhất** (*uniqueness*) | Số dòng / số khóa duy nhất; số khóa trùng | Nhận diện đếm lặp và quan hệ chưa đúng grain |
| **Hợp lệ** (*validity*) | Kiểu dữ liệu, mã trạng thái, thứ tự thời gian, giá trị trong miền | Phát hiện dữ liệu không tuân hợp đồng |
| **Nhất quán** (*consistency*) | Đối chiếu cùng khái niệm giữa giao dịch và sự kiện | Phát hiện tracking thiếu, lệch định nghĩa hoặc lỗi đồng bộ |
| **Kịp thời** (*timeliness*) | Phân bố received_at − event_time, độ trễ nạp | Biết cohort nào có thể chốt và thời gian nào chỉ là tạm thời |
| **Bao phủ** (*coverage*) | % giao dịch có event/CRM; % ngày/vùng có dữ liệu ngoài | Biết phân tích liên nguồn đại diện cho bao nhiêu quần thể |
| **Độ ổn định** (*stability*) | So sánh số dòng, tỷ lệ null, schema theo phiên bản và theo ngày | Nhận ra điểm gãy đo lường do thay đổi hệ thống |

Một số công thức hữu ích:

- **Tỷ lệ thiếu một trường** = số bản ghi thiếu trường / tổng số bản ghi được kiểm tra.
- **Tỷ lệ bao phủ khóa phụ trợ** = số đơn vị gốc có ít nhất một bản ghi phụ trợ khớp / số đơn vị gốc đủ điều kiện.
- **Tỷ lệ phản hồi khảo sát** = số người trả lời hợp lệ / số người được mời thuộc khung mẫu, theo quy tắc đã chốt.
- **Độ trễ ghi nhận** = received_at − event_time, chỉ tính được khi hai mốc dùng cùng quy chiếu thời gian đáng tin cậy.

Cần quan sát **phân bố lỗi theo ngày, thiết bị, địa bàn, phiên bản app và trạng thái nghiệp vụ**, bởi 5% bản ghi thiếu có thể nguy hiểm hơn nhiều nếu gần như toàn bộ tập trung vào một nhóm đang được so sánh.

### Kết quả khảo sát cần có ba nhãn

Với mỗi phát hiện, nên ghi:

- **Xác nhận được:** Dữ liệu, định nghĩa, phạm vi và phép kiểm tra hỗ trợ trực tiếp phát biểu.
- **Giả thuyết:** Có dấu hiệu nhưng chưa phân biệt được giải thích thay thế hoặc chưa nhận diện nhân quả.
- **Chưa biết / không đo được:** Thiếu trường, thời gian quan sát, quyền sử dụng, khả năng nối hoặc thiết kế đo.

Cách phân loại này giúp kết luận của nhà phân tích cân xứng với chất lượng bằng chứng.

## 11. Tình huống thực hành: Đối chiếu năm nguồn cho một quyết định

*Toàn bộ con số trong tình huống dưới đây đều là giả định minh họa và không phải dữ liệu của tổ chức thực tế.*

Một nền tảng thuê tài sản muốn đánh giá nguyên nhân **yêu cầu thuê không được xác nhận trong 24 giờ**. Người ra quyết định cần xác định có nên ưu tiên sửa luồng gửi trên ứng dụng, cải thiện quy trình phía nhà cung cấp hay tổ chức thử nghiệm trước khi mở rộng.

Nhóm chọn cohort **1.000 yêu cầu thuê hợp lệ** được tạo từ 01–07/05/2027 theo múi giờ Việt Nam. Giả sử toàn bộ yêu cầu trong cohort đã đủ 24 giờ quan sát và dữ liệu trạng thái đã nạp hoàn chỉnh ở mốc chốt.

### 11.1. Dữ liệu ghi nhận được

| Nguồn | Dữ kiện giả định sau kiểm tra sơ bộ | Điều có thể kết luận ban đầu |
| --- | --- | --- |
| Giao dịch | 1.000 request_id duy nhất; 650 yêu cầu được xác nhận hợp lệ trong 24 giờ | Tỷ lệ xác nhận đúng hạn của cohort = **650 / 1.000 = 65%** |
| Sự kiện app | 1.180 dòng rental_submit, tương ứng 1.040 request_id phân biệt | Có sự kiện lặp; không dùng số dòng sự kiện làm số yêu cầu |
| Đối chiếu event–giao dịch | Trong 1.040 request_id ở event: 950 khớp cohort giao dịch, 90 không khớp; còn 50 yêu cầu giao dịch không có event khớp | Độ bao phủ event theo yêu cầu giao dịch = **950 / 1.000 = 95%** |
| CRM | 920 trong 1.000 yêu cầu nối được đến hồ sơ CRM theo quy tắc danh tính đã chọn | Độ bao phủ hồ sơ theo yêu cầu = **92%**; cần kiểm tra 80 yêu cầu còn thiếu |
| Khảo sát | 200 khách trong quần thể phù hợp được mời; 48 câu trả lời hợp lệ | Tỷ lệ phản hồi = **48 / 200 = 24%**, chưa đại diện mặc định cho mọi khách |
| Bên ngoài | Có bảng thời tiết theo ngày–địa bàn và lịch nghỉ | Có thể bổ sung biến bối cảnh sau khi xác minh vùng, thời gian và nguồn |

Kiểm tra chênh lệch sự kiện:

- **1.180 − 1.040 = 140** dòng sự kiện vượt số request_id phân biệt; cần điều tra gửi lặp, retry hoặc nhiều thao tác hợp lệ.
- **950 + 90 = 1.040** request_id phân biệt trong nguồn sự kiện.
- **950 + 50 = 1.000** yêu cầu thuộc cohort giao dịch.
- 90 event request_id không khớp **có thể thuộc thời kỳ hoặc phạm vi khác**, do lỗi đồng bộ hoặc khóa không hợp lệ; chưa đủ bằng chứng để coi tất cả là dữ liệu lỗi.

Các con số **1.000 yêu cầu** và **1.040 ID sự kiện** không được cộng lại: chúng có thể mô tả cùng một đối tượng qua hai hệ ghi nhận.

### 11.2. Phát hiện nào đủ và chưa đủ để đề xuất hành động?

- **Đủ để báo cáo hiện trạng:** 65% yêu cầu trong cohort được xác nhận đúng hạn, nếu định nghĩa hợp lệ và mốc thời gian đã kiểm chứng.
- **Đủ để mở điều tra tracking:** 5% yêu cầu giao dịch không có event tương ứng; chưa thể phân biệt thiếu thao tác với thiếu ghi nhận.
- **Đủ để cảnh báo phân khúc:** 8% yêu cầu không nối được CRM, vì vậy kết quả theo hồ sơ CRM có thể bị lệch nếu nhóm thiếu khác với nhóm có hồ sơ.
- **Chưa đủ để tuyên bố nguyên nhân:** Không thể nói “95% khách gửi yêu cầu đúng quy trình” từ độ bao phủ tracking, hay “CRM làm tăng xác nhận” chỉ vì hai nguồn có tương quan.
- **Chưa đủ để suy rộng phản hồi:** 48 người trả lời không đại diện mặc định cho 1.000 yêu cầu; khảo sát được mời theo khách còn KPI theo yêu cầu, hai mẫu có **đơn vị khác nhau**.

### 11.3. Kế hoạch kiểm tra tiếp

| Ưu tiên | Việc cần kiểm tra | Sản phẩm bàn giao |
| --- | --- | --- |
| 1 | Xác minh 1.000 yêu cầu, trạng thái xác nhận, độ trưởng thành và quy tắc loại trừ | Định nghĩa KPI, bảng đối chiếu giao dịch |
| 2 | Điều tra 140 sự kiện vượt ID duy nhất, 90 ID event không khớp và 50 giao dịch thiếu event | Báo cáo tracking theo ngày, nền tảng, phiên bản và luồng tạo |
| 3 | Kiểm tra 80 yêu cầu thiếu CRM và lịch sử phân khúc tại thời điểm tạo | Ma trận coverage và cảnh báo thiên lệch |
| 4 | Đánh giá danh sách người được mời khảo sát, tỷ lệ phản hồi theo nhóm | Tóm tắt nhận thức người trả lời, giới hạn suy rộng |
| 5 | Đánh giá nguồn thời tiết/lịch nghỉ có khớp ngày và địa bàn | Bộ biến bối cảnh có tài liệu xuất xứ |
| 6 | Hình thành giả thuyết và đề xuất thử nghiệm hay khảo sát bổ sung | Khuyến nghị có điều kiện, nêu độ bất định và người phụ trách |

Kết quả của bước khảo sát nguồn có thể là “chưa đủ dữ liệu để quy nguyên nhân cho giao diện”; đó vẫn là kết quả hữu ích, vì giúp doanh nghiệp tránh đầu tư theo một kết luận sai.

## 12. Ví dụ kiểm tra độ bao phủ bằng Python

Giả sử hai DataFrame **requests** và **app_events** đã được đọc từ những bảng giả định đã mô tả, với trường request_id. Đoạn mã **minh họa** dưới đây giữ requests làm quần thể gốc. Nó không yêu cầu chạy toàn bộ hệ thống trong bài học và không phải số liệu thu được từ môi trường thực.

~~~python
import pandas as pd

# requests: mỗi request_id trong cohort phải duy nhất.
# app_events: một request_id có thể có nhiều dòng sự kiện.
assert requests["request_id"].notna().all()
assert requests["request_id"].is_unique

submit_events = app_events.loc[
    app_events["event_name"].eq("rental_submit"),
    ["request_id", "event_time"]
].copy()

# Xác định độ thiếu ID trước khi khử trùng.
missing_event_ids = submit_events["request_id"].isna().sum()
valid_events = submit_events.dropna(subset=["request_id"])

event_ids = valid_events[["request_id"]].drop_duplicates()

# Outer join cho phép nhìn thấy cả ba nhóm:
# chỉ ở transactions, có ở cả hai, chỉ ở events.
reconciliation = requests[["request_id"]].merge(
    event_ids,
    on="request_id",
    how="outer",
    indicator=True,
    validate="one_to_one"
)

counts = reconciliation["_merge"].value_counts()
matched = int(counts.get("both", 0))
requests_without_event = int(counts.get("left_only", 0))
events_without_request = int(counts.get("right_only", 0))

coverage = matched / len(requests) if len(requests) else float("nan")

print({
    "missing_event_ids": int(missing_event_ids),
    "matched_requests": matched,
    "requests_without_event": requests_without_event,
    "event_ids_outside_cohort": events_without_request,
    "event_coverage": coverage
})
~~~

Với số liệu giả định của tình huống, kết quả mong đợi là **matched_requests = 950**, **requests_without_event = 50**, **event_ids_outside_cohort = 90** và **event_coverage = 0,95** khi đầu vào được lọc và định danh đúng.

**Giới hạn của đoạn mã:**

- Nó chỉ đối chiếu **sự hiện diện khóa**, chưa kiểm tra sự kiện có đúng mốc thời gian hoặc đúng hành vi nghiệp vụ không.
- Phải lọc đúng event_name, phạm vi kỳ, hệ thống sản phẩm và quy tắc định danh **trước** khi tính. Nếu nguồn app_events chứa cả nhiều kỳ, số ID “ngoài cohort” có thể cao hoàn toàn hợp lệ.
- Việc drop_duplicates chỉ phù hợp để đo **coverage theo khóa**, không được dùng để chọn bản ghi sự kiện chính xác khi cần timestamp; khi đó phải xem sự kiện lặp có xung đột và quy tắc chọn đầu/ cuối.
- Kiểm tra ID không đủ để chứng minh độ bao phủ có tính đại diện. Cần so sánh nhóm có/không có event theo các biến quan trọng.

Có thể thực hiện nguyên tắc tương tự trong R bằng join có kiểm tra cardinality, và tách bước đếm ID, kiểm tra lỗi, đối chiếu tổng trước khi kết luận.

## 13. Bảo vệ quyền riêng tư và điều kiện sử dụng dữ liệu

Khi nối giao dịch, CRM và khảo sát, nguy cơ xác định lại một cá nhân có thể tăng. Một bản phân tích hoàn chỉnh phải cân nhắc:

- **Mục đích sử dụng:** Chỉ thu thập và dùng trường cần để trả lời quyết định đã thống nhất.
- **Quyền truy cập:** Phân biệt người được phép đọc dữ liệu thô chứa thông tin cá nhân và người chỉ cần tổng hợp.
- **Giảm thiểu dữ liệu:** Ưu tiên ID nội bộ đã quản lý, kết quả tổng hợp và trường đã được ẩn hoặc biến đổi phù hợp; không đưa email/số điện thoại vào notebook hay bản xuất khi không cần.
- **Quyền và sự đồng ý phù hợp:** Đối chiếu chính sách, phạm vi đồng ý và quy định áp dụng trước khi dùng dữ liệu cho liên hệ khảo sát, chia sẻ hoặc huấn luyện.
- **Điều kiện cấp phép nguồn ngoài:** Kiểm tra quyền lưu trữ, sử dụng thương mại, tái phân phối và thời hạn sử dụng.
- **Lưu giữ và truy vết:** Ghi nguồn, thời điểm trích xuất, chủ sở hữu, quyền truy cập và quy trình xóa/hạn lưu theo quy định của tổ chức.

Việc loại bỏ tên không bảo đảm dữ liệu đã được ẩn danh: ngày giờ, khu vực và một chuỗi giao dịch có thể kết hợp thành dấu vết nhận diện. Khi bàn giao, chỉ công bố mức chi tiết cần thiết để kiểm chứng và ra quyết định.

## 14. Mẫu kết quả khảo sát nguồn để bàn giao

Một *source assessment* ngắn nên giúp người phê duyệt biết **có thể phân tích gì ngay**, **cần xác minh gì** và **quyết định nào còn thiếu bằng chứng**.

| Mục | Nội dung cần bàn giao |
| --- | --- |
| Quyết định và câu hỏi | Các lựa chọn kinh doanh, KPI và câu hỏi con ưu tiên |
| Danh sách nguồn | Tên nguồn, chủ sở hữu, grain, khóa, lịch sử, độ cập nhật |
| Ánh xạ dữ liệu | Nguồn nào cung cấp trường nào cho từng câu hỏi phân tích |
| Nguồn chuẩn | Nguồn được chọn cho kết quả nghiệp vụ; lý do lựa chọn và nguồn đối chiếu |
| Phép kiểm tra chất lượng | Số dòng, số ID, trùng, thiếu, độ trễ, điểm gãy schema |
| Kết quả đối chiếu | Tỷ lệ join được, số bản ghi không khớp, sai khác theo phân khúc |
| Giới hạn và thiên lệch | Không phản hồi khảo sát, khác quần thể, dữ liệu quan sát, dữ liệu đến muộn |
| Quyền sử dụng | Điều kiện truy cập, chia sẻ, giữ/xóa và giấy phép nếu có |
| Phương án phân tích tiếp | Mô tả, phễu, phân khúc, thử nghiệm, dự báo hay thu thập bổ sung |
| Người xác nhận và mốc thời gian | Chủ sở hữu dữ liệu, người phân tích, người quyết định, hạn chốt |

### Khi nào có thể chuyển sang phân tích chính?

Có thể triển khai khi nhóm đã xác nhận:

1. Nguồn có khả năng trả lời câu hỏi cốt lõi và quần thể đo phù hợp với quyết định.
2. Grain, khóa, thời gian, điều kiện đủ tư cách và nguồn chuẩn đã rõ.
3. Độ thiếu, trùng, độ trễ và tỷ lệ join đã được định lượng hoặc có phương án xử lý được phê duyệt.
4. Các trường không thể đo được và giới hạn nhân quả đã được thông báo.
5. Quyền sử dụng dữ liệu cho mục đích phân tích đã được kiểm tra.
6. Đầu ra, hạn hoàn thành và người nghiệm thu đã thống nhất.

Một bản khảo sát nguồn tốt không cần hứa “mọi nguồn đều sạch”. Nó cần nói chính xác **nguồn nào đủ để đo điều gì, phần nào chưa đáng tin, và việc kiểm tra tiếp có giúp quyết định thay đổi hay không**.

## 15. Bài tập tự kiểm tra

*Dữ kiện sau là tình huống học tập độc lập, không cộng với các con số trong phần 11.*

Một nhóm phân tích muốn giải thích vì sao một số khách không hoàn tất đơn thuê. Trong một tuần có **600 yêu cầu thuê hợp lệ, duy nhất** theo bảng giao dịch. Sau khi đối chiếu dữ liệu trạng thái đúng kỳ, có **390 yêu cầu được xác nhận trong 24 giờ**. Log ứng dụng ghi **710 sự kiện** tên rental_submit, ứng với **630 request_id phân biệt**; trong số đó **570 ID** khớp với 600 yêu cầu giao dịch. CRM có hồ sơ liên kết hợp lệ cho **480 trên 600 yêu cầu**. Một khảo sát mời **150 người dùng**, nhận **45 phản hồi hợp lệ**.

Hãy trả lời:

1. Nguồn nào nên được chọn làm cơ sở tính tỷ lệ xác nhận 24 giờ? Tỷ lệ là bao nhiêu, với giả định toàn bộ 600 yêu cầu đã đủ thời gian quan sát?
2. Độ bao phủ sự kiện trên yêu cầu giao dịch là bao nhiêu? Có bao nhiêu yêu cầu không có sự kiện khớp và bao nhiêu event request_id không thuộc tập 600?
3. Việc log có 710 dòng chứng minh đã có 710 yêu cầu mới không? Nêu hai nguyên nhân có thể tạo chênh lệch.
4. Độ bao phủ CRM theo yêu cầu là bao nhiêu? Có thể gắn nhãn 120 yêu cầu thiếu CRM là “khách mới” không?
5. Tỷ lệ phản hồi khảo sát là bao nhiêu? Nếu 25/45 người phản hồi nói giao diện khó dùng, nhóm có thể kết luận bao nhiêu phần trăm **tất cả** khách thấy giao diện khó dùng không?
6. Nếu muốn xem yếu tố thời tiết, cần tối thiểu những điều kiện gì để nối dữ liệu một cách có ý nghĩa?
7. Hai kiểm tra nào cần thực hiện trước khi dùng những dữ liệu này để đánh giá tác động của một thay đổi giao diện?

### Gợi ý tự đối chiếu

1. Dùng **bảng giao dịch cùng lịch sử xác nhận** theo định nghĩa nghiệp vụ làm nguồn chính; tỷ lệ là **390/600 = 65%**. Phải xác nhận đủ thời gian quan sát và độ hoàn chỉnh dữ liệu.
2. Độ bao phủ event **570/600 = 95%**; có **600 − 570 = 30** yêu cầu giao dịch thiếu event; **630 − 570 = 60** event request_id ngoài tập giao dịch đang xét. Chưa thể kết luận 60 ID này đều là lỗi.
3. **Không.** Có **710 − 630 = 80** dòng vượt số ID phân biệt; có thể do thao tác lặp hoặc cơ chế retry. Cũng có thể event đến từ luồng/thời kỳ không thuộc cohort nếu lọc chưa chính xác.
4. Độ bao phủ CRM là **480/600 = 80%**. Không được tự gắn 120 yêu cầu còn lại là khách mới: thiếu do đồng bộ, định danh hoặc dữ liệu hồ sơ chưa đầy đủ đều có thể xảy ra.
5. Tỷ lệ phản hồi **45/150 = 30%**. **25/45 ≈ 55,56%** chỉ là tỷ lệ trong **những người trả lời hợp lệ** nêu nhận định đó; chưa thể suy ra tỷ lệ của toàn bộ khách.
6. Cần vùng địa lý liên quan đến giao dịch, ngày/giờ và múi giờ tương thích, độ phân giải và phạm vi đủ bao phủ, nguồn đáng tin cùng quyền sử dụng phù hợp. Khi phân tích phải xem yếu tố gây nhiễu.
7. Cần tối thiểu **thiết kế so sánh có thể nhận diện tác động** (ví dụ phân nhóm ngẫu nhiên và theo dõi nhóm đối chứng) và **kiểm tra định nghĩa/độ bao phủ tracking, KPI, eligibility trước khi xem kết quả**. Chỉ đối chiếu trước–sau hoặc giữa các nhóm tự chọn không đủ để khẳng định tác động nhân quả.

## 16. Checklist khảo sát nguồn trước khi phân tích

- [ ] Câu hỏi kinh doanh được tách thành câu hỏi con và nhu cầu dữ liệu tương ứng.
- [ ] Mỗi nguồn có chủ sở hữu, mô tả, grain, khóa và khoảng thời gian bao phủ.
- [ ] Nguồn chuẩn cho từng khái niệm đã được xác nhận cùng bên nghiệp vụ.
- [ ] Dữ liệu giao dịch có quy tắc trạng thái, hoàn/hủy, khóa và lịch sử thay đổi.
- [ ] Event tracking có định nghĩa sự kiện, ID, phiên bản, thời điểm và kiểm tra gửi lặp.
- [ ] CRM có ánh xạ danh tính và quy tắc lấy thuộc tính theo thời điểm thích hợp.
- [ ] Khảo sát có quần thể, cách chọn mẫu, số được mời, số phản hồi và giới hạn đại diện.
- [ ] Nguồn ngoài có xuất xứ, độ phân giải, mốc công bố, giấy phép và phương pháp nối.
- [ ] Trước join đã kiểm tra cardinality, ID trùng và mức chi tiết của từng bảng.
- [ ] Sau join đã đối chiếu số dòng, độ bao phủ, các ID không khớp và các nhóm thiếu dữ liệu.
- [ ] Cửa sổ dữ liệu, độ trễ, dữ liệu đến muộn và tránh rò rỉ tương lai đã được xem xét.
- [ ] Các phát biểu mô tả, giả thuyết và kết luận nhân quả được phân biệt rõ.
- [ ] Quyền riêng tư, phạm vi sử dụng và mức chi tiết đầu ra được kiểm tra.
- [ ] Kết quả khảo sát nguồn nêu rõ khoảng trống dữ liệu, người xử lý và bước phân tích tiếp theo.

**Ghi nhớ:** Dữ liệu giao dịch, sự kiện, CRM, khảo sát và nguồn bên ngoài phản ánh **những góc nhìn khác nhau** về cùng một hoạt động. Giá trị của việc khảo sát nguồn nằm ở khả năng ghép các góc nhìn đó theo **đúng đơn vị, đúng thời gian, đúng quần thể và đúng giới hạn sử dụng**, từ đó xây dựng kế hoạch phân tích có thể kiểm chứng và khuyến nghị kinh doanh có căn cứ.
