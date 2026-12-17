# Thông báo xác nhận và xử lý số liên hệ không nhận được tin

> **Trọng tâm bài học:** Thiết kế thông báo xác nhận lịch và xử lý liên hệ không nhận được tin mà không làm sai trạng thái lịch hẹn. **Nguyên tắc cốt lõi:** Tách bằng chứng đã đặt, đã bàn giao, đã gửi, đã giao, đã đọc và phản hồi xác nhận; chỉ sửa liên hệ hoặc gửi lại sau khi kiểm đúng người, đúng quyền, đúng phạm vi và phiên bản lịch hiện hành.

> **Phạm vi:** Phân tích nghiệp vụ thông báo trong quy trình đặt lịch của cơ sở y tế. Toàn bộ tên, mã, địa chỉ và sự kiện trong bài là giả lập; không gửi email, SMS hoặc gọi điện thật. Bài không đề cập quyết định chẩn đoán hay điều trị.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập bảng trạng thái tách được lịch hẹn, yêu cầu thông báo, lần gửi, kết quả giao và phản hồi xác nhận.
2. Phân loại một lỗi liên hệ thành sai địa chỉ, lỗi tạm thời, lỗi chưa rõ kết quả hoặc nghi ngờ sai người nhận, rồi xác định bước xử lý phù hợp.
3. Mô tả đủ điều kiện kiểm quyền, kiểm đúng người và kiểm mục đích trước khi đổi điểm liên hệ hay gửi lại.
4. Viết tiêu chí nghiệm thu cho chống lặp, dừng tin cũ, đối soát và bảo vệ nội dung tối thiểu.
5. Kiểm chứng bằng dữ liệu mô phỏng rằng lỗi thông báo không tự ý hủy lịch, tạo lượt khám hoặc thay đổi viện phí.

## 1. Vì sao phải tách việc đặt lịch khỏi việc nhận tin?

Một lịch hẹn có thể đã được giữ chỗ thành công trong khi tin xác nhận vẫn đang chờ gửi. Ngược lại, một tin cũ có thể đã được giao đến thiết bị dù lịch vừa được đổi hoặc hủy. Nếu nhân viên dùng một nhãn chung “đã xác nhận” cho cả hai, người bệnh có thể mất chỗ vì lỗi liên lạc hoặc nhận hướng dẫn của lịch không còn hiệu lực.

Trong chương Đặt lịch, **thông báo là thông tin về lịch hẹn**, không phải chính lịch hẹn. Cần phân biệt tối thiểu:

- **Đã đặt:** hệ thống nghiệp vụ đã ghi nhận lịch hẹn và phần sức chứa tương ứng.
- **Đã bàn giao:** kênh gửi mới tiếp nhận yêu cầu và trả tham chiếu; chưa đủ căn cứ ghi đã gửi, giao hoặc đọc.
- **Đã gửi:** có bằng chứng kênh đã phát đi hoặc bàn giao sang chặng chuyển tiếp theo định nghĩa của kênh; chưa chứng minh tin đến nơi. Việc nhà cung cấp mới tiếp nhận yêu cầu phải hiển thị riêng là “đã bàn giao/được tiếp nhận”, chưa tự nâng thành đã gửi.
- **Đã giao:** kênh gửi báo giao thành công theo khả năng của kênh. Không chứng minh đúng người đã đọc.
- **Đã đọc:** có tín hiệu mở/xem mà kênh hỗ trợ. Không mặc nhiên chứng minh người đọc là người bệnh, người đại diện hợp lệ hoặc đã đồng ý với lịch.
- **Người nhận đã phản hồi xác nhận lịch:** hành động nghiệp vụ riêng, có cơ chế xác thực và ghi vết phù hợp. Không được suy ra từ trạng thái đã giao hay từ một lần mở liên kết.

Vì vậy, câu “người bệnh đã được xác nhận” phải được thay bằng phát biểu cụ thể, chẳng hạn: “Lịch HEN-G011 đã đặt; SMS xác nhận chưa có kết quả giao; chưa có phản hồi của người nhận”.

## 2. Các đối tượng không được đánh đồng

| Đối tượng | Vai trò trong tình huống | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể; lưu liên hệ và quan hệ đại diện theo quyền | Một số điện thoại trùng nhau không có nghĩa hai hồ sơ là một người |
| Lịch hẹn | Thời gian, địa điểm, dịch vụ dự kiến, trạng thái giữ chỗ | Tin gửi lỗi không tự biến lịch thành chưa đặt |
| Lượt khám | Được tạo/ghi nhận theo quy trình tiếp nhận riêng | Mở tin, trả lời tin hay đến giờ hẹn không tự chứng minh đã tiếp nhận |
| Chỉ định dịch vụ | Đối tượng nghiệp vụ khác, nếu có ở bước phù hợp | Tin đặt lịch không phải chỉ định và không cấp quyền xem chỉ định |
| Kết quả dịch vụ | Có quyền xem, phiên bản và quy trình trả kết quả riêng | Một liên kết xác nhận lịch không được mở rộng thành quyền xem kết quả |
| Yêu cầu thông báo | Ý định thông báo một sự kiện cụ thể của lịch | Không thay thế bản ghi lịch làm nguồn sự thật |
| Lần gửi | Một lần chuyển yêu cầu qua một kênh | Một yêu cầu có nhiều lần gửi không có nghĩa có nhiều lịch |
| Điểm liên hệ | Địa chỉ của người nhận theo kênh và vai trò đã xác minh | Liên hệ được nhập đúng định dạng chưa chắc còn thuộc đúng người |

HL7 FHIR R4 mô tả Appointment là bản ghi đặt hẹn, có thể dẫn tới một hoặc nhiều Encounter; tài liệu cũng tách phản hồi tham gia khỏi trạng thái tổng của lịch. Đây là căn cứ tham khảo để giữ ranh giới đối tượng, không phải ánh xạ trực tiếp mọi nhãn minh họa trong bài sang mã FHIR. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html)

Không giải quyết lỗi liên lạc bằng cách tạo một lịch hẹn mới hoặc một hồ sơ người bệnh mới. Nếu phát hiện hai hồ sơ có thể trùng, chuyển sang quy trình rà soát hồ sơ trùng có phê duyệt và lưu vết; nhân viên gửi tin không tự gộp hồ sơ.

## 3. Mô hình trạng thái nhiều lớp

### 3.1. Trạng thái lịch hẹn và yêu cầu phản hồi

Ví dụ trạng thái lịch: `DA_DAT`, `DA_DOI`, `DA_HUY`. Nếu cơ sở yêu cầu người nhận xác nhận lại, lưu thêm `CHO_PHAN_HOI`, `DA_PHAN_HOI_XAC_NHAN`, `TU_CHOI` hoặc `QUA_HAN_PHAN_HOI` trong lớp nghiệp vụ phù hợp, không dùng thay cho trạng thái giao tin.

Quy định có giữ hay giải phóng chỗ khi quá hạn phản hồi phải là chính sách đặt lịch riêng, được công bố và kiểm tra đủ điều kiện. **Lỗi gửi tin hoặc thiếu biên nhận không phải bằng chứng người bệnh từ chối.** Trong tình huống bài này, lỗi liên hệ không tự hủy lịch và không đánh dấu vắng hẹn.

### 3.2. Trạng thái yêu cầu thông báo

| Trạng thái minh họa | Ý nghĩa | Bước tiếp theo điển hình |
|---|---|---|
| `CHO_GUI` | Có yêu cầu hợp lệ, chưa chuyển kênh | Kiểm phiên bản lịch, quyền liên hệ, giới hạn gửi |
| `DANG_XU_LY` | Đã giữ quyền xử lý một lần gửi | Chờ kết quả bàn giao, tránh hai tiến trình gửi cùng lúc |
| `DA_BAN_GIAO` | Kênh gửi đã nhận yêu cầu và có mã tham chiếu | Chưa khẳng định đã phát đi; chờ/đối soát bước gửi |
| `DA_GUI` | Có bằng chứng đã phát đi/bàn giao chặng tiếp theo theo kênh | Chờ kết quả giao; không ghi đã giao hoặc đọc |
| `CAN_DOI_SOAT` | Chưa biết kênh đã nhận/giao hay chưa | Tra soát theo mã tham chiếu trước khi quyết định gửi lại |
| `TAM_GIU` | Chặn vì sai liên hệ, chưa đủ quyền hoặc nghi ngờ sai người | Chuyển người có thẩm quyền xử lý |
| `KHONG_CON_HIEU_LUC` | Yêu cầu gắn với phiên bản lịch đã bị thay thế | Không gửi nội dung cũ; vẫn giữ lịch sử |
| `KET_THUC` | Hoàn tất hoặc dừng theo lý do được ghi nhận | Giữ kết quả từng lần gửi, không xóa dấu vết lỗi |

`KET_THUC` không đồng nghĩa `DA_GIAO`: một yêu cầu dừng vì sai người nhận cũng đã kết thúc xử lý nhưng chưa giao hợp lệ.

### 3.3. Kết quả giao, đọc và phản hồi

Kết quả giao của **từng lần gửi** có thể là `CHUA_CO_KET_QUA`, `DA_GIAO`, `THAT_BAI_TAM_THOI`, `THAT_BAI_KHONG_TU_KHOI_PHUC`, hoặc `KHONG_XAC_DINH`. Khả năng báo đọc được lưu riêng: `KHONG_HO_TRO`, `CHUA_CO_BANG_CHUNG`, `CO_TIN_HIEU_DOC`.

- Không hỗ trợ báo đọc khác với người nhận chưa đọc.
- Hết thời gian chờ khác với chắc chắn gửi thất bại.
- Kênh nhận yêu cầu khác với giao đến thiết bị/hộp thư.
- Tín hiệu đọc khác với xác thực đúng chủ thể và phản hồi xác nhận lịch.
- Biên nhận của lần gửi cũ chỉ cập nhật lần gửi cũ; không được làm phiên bản lịch cũ hoạt động trở lại.

Tên và ngữ nghĩa mã trạng thái của từng nhà cung cấp phải được đối chiếu trước khi ánh xạ. Không mặc định SMS, email và ứng dụng đều cung cấp cùng loại bằng chứng. Chẳng hạn, tài liệu Twilio phân biệt tiếp nhận yêu cầu, gửi sang nhà mạng và nhận bằng chứng giao; khả năng báo đọc còn tùy kênh và thiết lập của người nhận. Các nhãn tiếng Việt trong bài là mô hình minh họa, không phải bảng mã của nhà cung cấp. [Twilio: Message Status values](https://www.twilio.com/docs/messaging/api/message-resource#message-status-values)

```mermaid
flowchart TD
    A["Lịch hẹn đã ghi nhận"] --> B["Tạo yêu cầu cho phiên bản lịch"]
    B --> C{"Đúng người nhận và được phép liên hệ?"}
    C -- Không hoặc chưa rõ --> D["Tạm giữ và tạo việc xử lý"]
    C -- Có --> E{"Yêu cầu còn hiệu lực và chưa xử lý lặp?"}
    E -- Không --> F["Dừng yêu cầu cũ hoặc trùng"]
    E -- Có --> G["Bàn giao kênh gửi mô phỏng"]
    G --> H{"Biết kết quả?"}
    H -- Chưa rõ --> I["Đối soát trước khi cân nhắc gửi lại"]
    H -- Có --> J["Lưu kết quả từng lần gửi"]
    I --> H
    J --> K["Hiển thị riêng giao, đọc và phản hồi"]
```

## 4. Chọn đúng người nhận và đúng điểm liên hệ

### 4.1. Dữ liệu tối thiểu cần quản lý

Một điểm liên hệ cần gắn với:

- Mã chủ thể nhận và vai trò: chính người bệnh hay người đại diện được phép nhận loại thông báo này.
- Kênh, địa chỉ được che khi hiển thị, phiên bản liên hệ và khoảng hiệu lực.
- Mục đích được phép sử dụng, lựa chọn kênh và bằng chứng chấp thuận/ủy quyền theo chính sách áp dụng.
- Trạng thái kiểm chứng: chưa kiểm chứng, đã kiểm chứng theo phương thức được duyệt, cần kiểm chứng lại, ngừng sử dụng hoặc báo sai người.
- Nguồn, thời điểm, người ghi nhận thay đổi và phạm vi liên hệ: cho lịch này hay cập nhật hồ sơ chung.

HL7 FHIR R4 ContactPoint cho phép mô tả kênh, giá trị, loại sử dụng như nhà riêng/công việc, thứ tự ưu tiên và khoảng thời gian sử dụng điểm liên hệ. Các trường này giúp tổ chức dữ liệu liên hệ nhưng không tự là bằng chứng địa chỉ thuộc đúng người hay đã được phép nhận thông báo; việc kiểm chứng và ủy quyền vẫn phải được thiết kế riêng. [HL7 FHIR R4: ContactPoint](https://hl7.org/fhir/R4/datatypes-definitions.html#ContactPoint)

Ba câu hỏi phải trả lời riêng: **có quyền dùng kênh không**, **địa chỉ có dùng được không**, **địa chỉ thuộc đúng người hoặc đại diện hợp lệ không**. Một mã xác minh kênh chỉ chứng minh mức kiểm soát kênh mà phương thức đó cho phép; không tự chứng minh quan hệ với hồ sơ người bệnh. Số liên hệ dùng chung trong gia đình cần quan hệ và phạm vi nhận thông báo rõ ràng; không tự gán quyền cho mọi hồ sơ có cùng số.

### 4.2. Quy trình sửa liên hệ

1. Nhận yêu cầu sửa và đánh giá nhân viên/tài khoản có quyền thực hiện loại thay đổi này không.
2. Kiểm tra danh tính chủ thể yêu cầu bằng quy trình được duyệt; nếu là đại diện, kiểm quan hệ, hiệu lực và phạm vi ủy quyền. Không dùng riêng mã lịch hẹn hoặc câu “tôi không nhận được tin” làm bằng chứng đủ.
3. Xác định phạm vi: sửa liên hệ cho một lịch, cho thông báo đặt lịch hay cho hồ sơ chung. Không âm thầm thay điểm liên hệ của hóa đơn, bảo hiểm hoặc kết quả dịch vụ.
4. Kiểm chứng điểm liên hệ mới theo quy trình an toàn của cơ sở; nếu cần bước xác minh kênh thì dùng luồng được phê duyệt. Trong bài học, bước này chỉ là dữ kiện mô phỏng, không gửi mã thật.
5. Lưu phiên bản liên hệ mới, căn cứ thay đổi, người duyệt khi cần và thời điểm hiệu lực; giữ lịch sử liên hệ cũ theo quyền lưu giữ.
6. Tạm dừng các yêu cầu chưa gửi đến liên hệ đã ngừng dùng; tạo yêu cầu thay thế chỉ sau khi kiểm tra phiên bản lịch hiện tại và quyền thông báo.
7. Ghi nhận việc gửi lại có lý do, gắn với yêu cầu cũ; đối soát phần đã được bàn giao trước thay đổi vì không thể hứa thu hồi mọi tin đã ra khỏi hệ thống.

Nếu người yêu cầu không vượt qua kiểm tra, không tiết lộ nội dung lịch hoặc các địa chỉ hiện có; chuyển hướng xử lý xác minh phù hợp. Không lấy một số mới do người gọi cung cấp rồi gửi chi tiết lịch ngay để “thử xem có nhận không”.

### 4.3. Khi có báo “gửi nhầm người”

Ưu tiên ngừng dùng điểm liên hệ nghi sai cho chủ thể/phạm vi đang xét, dừng tác vụ còn chờ và ghi nhận sự cố. Nhân viên được phân quyền rà soát các yêu cầu liên quan; không tự xóa lịch sử, gộp hồ sơ hay chặn mọi thành viên gia đình chỉ vì cùng số.

Đánh giá việc lộ thông tin và xử lý tiếp theo theo quy trình sự cố của cơ sở. Không yêu cầu người báo nhầm đọc lại chi tiết nhạy cảm và không gửi thêm thông tin về người bệnh để giải thích. Việc thông báo ra ngoài, nếu cần, phải do người có thẩm quyền quyết định và thực hiện theo quy trình, không phải tác vụ gửi lại tự động.

## 5. Nội dung tối thiểu và quyền truy cập

Tin xác nhận chỉ nên mang nội dung cần để người nhận biết có cập nhật và tìm nơi kiểm tra thông tin chính thức. Nội dung hiển thị trên màn hình khóa hoặc hộp thư có thể bị người khác nhìn thấy, kể cả khi địa chỉ đúng.

Mẫu giả lập theo cấu hình đã được cơ sở duyệt:

```text
[Lịch hẹn] Có cập nhật về lịch hẹn của bạn.
Vui lòng mở cổng hẹn để kiểm tra thông tin hiện hành.
Không gửi thông tin sức khỏe khi trả lời tin này.
```

Mẫu tối giản này không chứa tên người bệnh, tên dịch vụ nhạy cảm, lý do khám, kết quả, mã bảo hiểm, số giấy tờ hoặc số tiền viện phí. Nếu nghiệp vụ cần thêm thời gian hay địa điểm, BA phải xác định rõ mục đích, bối cảnh lộ thông tin, kênh và cấu hình được duyệt; không tự thêm cho mọi loại lịch.

Truy cập chi tiết qua cổng phải chịu cơ chế xác thực và phân quyền riêng. Không dùng đường dẫn chứa họ tên, số điện thoại hoặc nội dung dịch vụ. Liên kết được chuyển tiếp không được mặc nhiên cấp quyền xem hồ sơ. Liên kết hết hạn hoặc lịch đã đổi phải dẫn tới trạng thái phù hợp sau kiểm tra quyền, không hiển thị lại bản lịch cũ như còn hiệu lực.

Quyền xem trong nội bộ cũng cần tối thiểu: bộ phận theo dõi giao tin có thể chỉ cần mã yêu cầu, địa chỉ che, mã lỗi và thời hạn xử lý; không cần mở bệnh án hay kết quả. Nhật ký gửi tin không phải nơi sao chép toàn bộ hồ sơ hoặc nội dung thông báo nhạy cảm. Không đưa bí mật truy cập vào nhật ký hay báo cáo xuất ra.

Lựa chọn nhận thông báo vận hành không tự bao gồm quảng cáo. Không dùng lỗi liên hệ làm lý do chuyển sang kênh khác chưa được phép.

## 6. Xử lý các loại không nhận được tin

| Tình huống | Cách hiểu đúng | Xử lý nghiệp vụ | Không được làm |
|---|---|---|---|
| Địa chỉ thiếu/sai định dạng | Chưa đủ điều kiện sử dụng | Tạm giữ, tạo việc xác minh/sửa có kiểm quyền | Tự đoán chữ số hoặc sửa đuôi email rồi gửi |
| Kênh báo đích không tồn tại | Điểm liên hệ hiện tại không dùng được theo kết quả nhận | Dừng lặp ở đích đó; xác minh lại | Gửi nhiều lần cùng địa chỉ để thử vận may |
| Kênh lỗi tạm thời | Có thể khôi phục nhưng chưa chắc | Gửi lại có giới hạn, còn hiệu lực và đúng quyền; theo dõi thời hạn | Lặp vô hạn hoặc dồn nhiều tin khi kênh phục hồi |
| Mất phản hồi sau bàn giao | Có thể tin đã được nhận ở kênh gửi | Đối soát mã tham chiếu; chờ hoặc xử lý ngoại lệ | Coi ngay là thất bại và tạo lần gửi mới |
| Đã giao nhưng người bệnh nói chưa nhận | Chưa chứng minh đúng thiết bị/người có thể đọc | Xem bằng chứng của kênh, xác minh đúng người và lựa chọn hỗ trợ | Kết luận người bệnh khai sai hoặc đánh dấu đã đọc |
| Không có tín hiệu đọc | Có thể kênh không hỗ trợ hoặc tín hiệu thiếu | Ghi đúng mức bằng chứng; dùng quy trình phản hồi riêng nếu cần | Đánh dấu từ chối hay vắng hẹn |
| Báo sai người nhận | Nguy cơ liên hệ không thuộc đúng chủ thể | Tạm giữ, dừng đích liên quan, xử lý xác minh/sự cố | Gửi lại chi tiết để hỏi có phải người đó không |
| Người nhận yêu cầu ngừng kênh | Cần áp dụng phạm vi lựa chọn/đồng ý theo chính sách | Dừng kênh trong phạm vi hiệu lực; ghi nhận nhu cầu xử lý lịch | Tự hủy lịch hoặc tự chuyển sang kênh khác |
| Đã đến hạn xử lý mà vẫn không liên lạc được | Cần quyết định vận hành, không còn là lỗi gửi đơn thuần | Đưa vào hàng đợi người phụ trách lịch; áp dụng chính sách đã duyệt | Coi tin lỗi là lý do tự thu phí hoặc giải phóng chỗ |

Giới hạn gửi lại phải có cấu hình hữu hạn, thời gian chờ, thời điểm ngừng trước khi nội dung mất giá trị và đầu mối nhận việc quá hạn. Một cấu hình học tập có thể cho phép tối đa hai lần thử lại đối với lỗi tạm thời; đây chỉ là ví dụ, không phải chuẩn bắt buộc cho cơ sở y tế.

Mỗi lần thử lại phải kiểm lại trạng thái lịch, phiên bản, quyền liên hệ, yêu cầu ngừng kênh và số lần đã thử. Nếu đến lượt gửi lại mà lịch đã hủy hoặc đổi, không gửi tin xác nhận cũ. Thông báo mới, nếu có, phải phản ánh sự kiện hiện hành, dùng loại thông báo thích hợp và không mặc định bỏ qua kiểm quyền.

## 7. Chống lặp và xử lý sự kiện đến sai thứ tự

### 7.1. Phân biệt yêu cầu logic và lần gửi

Một sự kiện đặt lịch có thể được hệ thống chuyển đến bộ xử lý nhiều lần. Cần nhận diện một **yêu cầu logic** bằng tổ hợp như:

```text
mã lịch + phiên bản lịch + mục đích thông báo
+ chủ thể/vai trò nhận + kênh + phiên bản điểm liên hệ
```

Tổ hợp trên là ví dụ để làm rõ phạm vi, không phải công thức tự động cho phép gửi. Khi người dùng bấm gửi lại, tác vụ phải liên kết với yêu cầu gốc, có lý do, giới hạn và kiểm tra đang có lần gửi chưa rõ kết quả hay không. Không thêm thời điểm ngẫu nhiên vào khóa rồi coi mọi lần nhấn là một yêu cầu hoàn toàn mới.

Đổi phiên bản liên hệ cũng không mặc nhiên tạo quyền gửi lại. Chỉ sau khi quyền, danh tính, mục đích và phiên bản lịch được kiểm tra mới phê duyệt yêu cầu thay thế.

Một yêu cầu có thể có nhiều lần gửi có kiểm soát; mỗi lần cần mã riêng và mã tham chiếu của kênh gửi. Nếu kênh hỗ trợ chống lặp, ghi nhận rõ phạm vi và thời gian bảo vệ. Nếu không, phải thừa nhận rủi ro tin bị lặp khi kết quả không rõ, thay vì hứa “chắc chắn chỉ giao đúng một lần”.

### 7.2. Biên nhận lặp hoặc muộn

- Biên nhận trùng mã sự kiện không làm tăng số lần gửi hoặc số tin giao duy nhất.
- Biên nhận phải khớp mã lần gửi, kênh và mã tham chiếu; kết quả không khớp được đưa vào hàng đợi đối soát, không gán bằng cách tìm số điện thoại gần giống.
- Thứ tự nhận khác thứ tự phát sinh. Lưu thời điểm sự kiện ở nguồn nếu có và thời điểm hệ thống nhận, cùng nguồn bằng chứng.
- Không chỉ lấy “bản cập nhật đến sau cùng”. Cần quy tắc hợp nhất theo ngữ nghĩa của kênh; xung đột không giải được phải có trạng thái cần đối soát.
- Tin của phiên bản lịch trước có thể được báo đã giao sau khi lịch đổi. Lưu sự thật lịch sử đó, đồng thời giữ tin cũ ở trạng thái không còn hiệu lực đối với lịch hiện tại.
- Hai nhân viên cùng bấm gửi lại chỉ được tạo tác vụ hợp lệ theo giới hạn kiểm soát, không âm thầm tạo hai chuỗi gửi song song.

## 8. Sản phẩm mẫu: đã đặt nhưng liên hệ sai

### 8.1. Dữ kiện giả lập

Cơ sở `CS-MO-PHONG-08` ghi nhận hồ sơ `NB-G011`. Lịch `HEN-G011`, phiên bản `v1`, đã đặt một chỗ cho ngày 15/09/2030 lúc 09:00 tại quầy tiếp nhận `Q-GIA-LAP`. Chưa tạo lượt khám, chỉ định hay kết quả. Lịch không có khoản thu trong tình huống này; lỗi thông báo không tạo khoản phải thu cho người bệnh hoặc bên bảo hiểm.

Liên hệ `LH-G011-v1` ban đầu là `hopthu-cu@example.invalid`, vai trò người bệnh. Hậu tố `.invalid` chỉ dùng minh họa, không dùng để gửi thật. Kênh mô phỏng trả về các sự kiện sau:

| Bước | Sự kiện giả lập | Điều cần lưu |
|---|---|---|
| 1 | Lịch `v1` được ghi nhận | Trạng thái lịch đã đặt, giữ một chỗ |
| 2 | Tạo `TB-G011-v1`, bàn giao lần gửi `LG-G011-01` | Đã bàn giao, chưa biết giao/đọc |
| 3 | Kênh báo đích không tồn tại; cùng biên nhận xuất hiện hai lần | Một kết quả lỗi duy nhất, số lần gửi vẫn là một |
| 4 | Người tự nhận là người bệnh đề nghị đổi email | Chưa đủ căn cứ đổi; tạo việc xác minh |
| 5 | Nhân viên được phép xác minh đúng chủ thể theo quy trình mô phỏng | Ghi căn cứ và phạm vi thay đổi |
| 6 | Liên hệ mới `LH-G011-v2` được duyệt: `hopthu-moi@example.invalid` | Cũ ngừng dùng trong phạm vi này, có lịch sử phiên bản |
| 7 | Lịch được đổi sang 10:00, tạo `v2` trước lượt gửi tiếp | Yêu cầu xác nhận `v1` hết hiệu lực; lịch hiện hành là `v2` |
| 8 | Phê duyệt yêu cầu mới `TB-G011-v2` và bàn giao lần gửi `LG-G011-02` | Dùng liên hệ `v2`, nội dung cho lịch `v2`; có tham chiếu bàn giao |
| 9 | Kênh mô phỏng báo đã giao, không có khả năng báo đọc | Đã giao; đọc là không hỗ trợ; chưa có phản hồi xác nhận |

Không cần và không được thao tác với email thật để kiểm chứng chuỗi trên. Có thể dùng bảng sự kiện tĩnh hoặc bộ giả lập được cô lập, không cấu hình tài khoản/khoá gửi sản xuất.

### 8.2. Các điểm quyết định

**Tại bước 3:** giữ nguyên lịch đã đặt. Dừng tự động gửi đến địa chỉ lỗi, không sửa email theo suy đoán. Gán việc xử lý cho người phụ trách cùng thời hạn trước lịch hẹn.

**Tại bước 4:** người biết mã lịch chưa đương nhiên có quyền thay liên hệ. Chưa gửi chi tiết lịch tới email mới. Nếu không xác minh được, tiếp tục tạm giữ và chuyển đầu mối hỗ trợ theo chính sách.

**Tại bước 6:** việc đổi liên hệ không tạo thêm chỗ và không tự phát sinh thông báo. Phải kiểm tra yêu cầu cũ còn chờ, đã ra khỏi hệ thống hay chưa và phạm vi các thông báo chịu ảnh hưởng.

**Tại bước 7:** bỏ yêu cầu chờ của `v1`, không sửa nội dung lịch sử của `LG-G011-01`. Chỉ yêu cầu cho `v2` mới được xét gửi. Nếu tin `v1` đã ra khỏi hệ thống, ghi nhận rủi ro người nhận có thể thấy tin cũ; cổng phải hiển thị thông tin hiện hành sau kiểm quyền.

**Tại bước 9:** màn hình nghiệp vụ hiển thị “Lịch v2 đã đặt; email v2 đã giao theo kênh mô phỏng; không hỗ trợ báo đọc; chưa có phản hồi xác nhận”. Không ghi “người bệnh chắc chắn đã biết giờ mới”.

### 8.3. Kết quả chấp nhận của tình huống

- Chỉ có một lịch hẹn hiện hành và một chỗ được sử dụng; phiên bản `v2` mang giờ 10:00.
- Hai yêu cầu thông báo, hai lần gửi giả lập có dấu vết; biên nhận lặp không tạo lần gửi thứ ba.
- Liên hệ mới có căn cứ xác minh/kiểm quyền và hiệu lực rõ; liên hệ cũ không bị xóa khỏi lịch sử.
- Không có lượt khám, chỉ định, kết quả, khoản thu hoặc phân bổ bảo hiểm nào được tạo do xử lý lỗi thông báo.
- Không có nội dung dịch vụ nhạy cảm trong mẫu tin hay nhật ký xử lý thông thường.
- Không có email, SMS hoặc cuộc gọi thật được thực hiện trong bài thực hành.

### 8.4. Nhánh ngoại lệ độc lập

Các nhánh sau là biến thể của tình huống, không cộng vào số liệu hai lần gửi ở trên:

1. **Kênh không trả lời sau bước 2:** chuyển cần đối soát; không kết luận lỗi đích và không gửi lại ngay. Tra soát theo mã tham chiếu; nếu vẫn không rõ, người có quyền quyết định theo chính sách rủi ro gửi lặp.
2. **Có người báo địa chỉ cũ thuộc người khác:** tạm giữ phạm vi liên quan và chuyển sự cố; không chỉ phân loại thành lỗi không nhận được tin thông thường.
3. **Lịch bị hủy trong lúc yêu cầu mới còn chờ:** dừng xác nhận đặt lịch, giữ lịch sử; thông báo hủy nếu được phép phải là yêu cầu riêng. Lỗi gửi thông báo hủy không khôi phục lịch.
4. **Lịch có thu tiền trong một bài toán khác:** hủy lịch, hủy dịch vụ và hoàn tiền là các quyết định riêng, có đối tượng, quyền duyệt và đối soát tài chính. Không tự hoàn tiền vì email lỗi, không tự tăng phần người bệnh hoặc bảo hiểm chịu.

### 8.5. Bộ đầu ra bàn giao và lý do thiết kế

Sau bước 9, bảng sau là bản chốt để đối chiếu chuỗi sự kiện với các tiêu chí nghiệm thu ở mục 10. Không điền thêm trạng thái chỉ vì muốn màn hình trông đầy đủ.

| Đối tượng/lớp bằng chứng | Giá trị chốt của ca chính | Dấu vết phải nối được |
|---|---|---|
| Lịch hiện hành | `HEN-G011`, phiên bản `v2`, đã đặt lúc 10:00; một chỗ; chưa có phản hồi xác nhận | Thay đổi hợp lệ từ `v1` sang `v2`, không tạo lịch độc lập thứ hai |
| Liên hệ | `LH-G011-v1` ngừng dùng trong phạm vi thông báo lịch này; `LH-G011-v2` có hiệu lực | Chủ thể đã xác minh, người có quyền duyệt, căn cứ, phạm vi và phiên bản |
| Yêu cầu cũ | `TB-G011-v1`: `KHONG_CON_HIEU_LUC` đối với lịch hiện hành | Vẫn nối tới `LG-G011-01` và phiên bản lịch `v1` |
| Lần gửi cũ | `LG-G011-01`: đã bàn giao; kết quả giao thất bại do đích không tồn tại | Hai biên nhận cùng mã chỉ ghi một kết quả logic; không bịa bằng chứng đã gửi/đọc |
| Yêu cầu hiện hành | `TB-G011-v2`: đã xử lý xong việc thông báo theo biên nhận giao, không đóng thay việc chờ phản hồi lịch | Phê duyệt gửi cho lịch và liên hệ đều ở `v2` |
| Lần gửi hiện hành | `LG-G011-02`: đã bàn giao, có bằng chứng giao; đọc `KHONG_HO_TRO` | Lưu nguyên bằng chứng kênh; ca không cung cấp sự kiện `DA_GUI` độc lập thì không tạo giả sự kiện này |
| Tác động ngoài thông báo | Không phát sinh lượt khám, chỉ định, kết quả, khoản thu, hoàn tiền hay phân bổ bảo hiểm | Chỉ xử lý đặt lịch và thông báo trong phạm vi được giao |

**Bốn lựa chọn thiết kế cần giải thích khi bàn giao:**

1. **Gắn thông báo với phiên bản lịch:** vì thông báo đúng tại thời điểm tạo có thể đã lỗi thời khi đến lượt gửi; kiểm lại `v2` ngăn gửi giờ 09:00 sau khi lịch đổi.
2. **Giữ yêu cầu logic và lần gửi riêng:** vì cần vừa chống sự kiện lặp vừa điều tra từng lần bàn giao. Hai biên nhận không biến một lần gửi thành hai, còn lần gửi hợp lệ mới vẫn có mã riêng.
3. **Phiên bản hóa liên hệ và kiểm phạm vi:** vì thay điểm nhận thông báo đặt lịch không đủ căn cứ thay nơi nhận kết quả hoặc hóa đơn. Lịch sử cho biết tin cũ đã hướng đến đâu mà không xóa dấu vết.
4. **Tách giao, đọc và phản hồi:** vì mỗi lớp cần bằng chứng khác nhau. Cách tách này cho phép báo đúng tiến độ, không suy rằng người bệnh đã đồng ý giờ mới hoặc đã được tiếp nhận.

## 9. Hàng đợi xử lý và đối soát cuối vòng

Đối soát phải nối được: **phiên bản lịch → yêu cầu thông báo → lần gửi → bằng chứng kênh → phản hồi nghiệp vụ**. Bảng làm việc nên có mã lịch, phiên bản hiện hành, mục đích, người nhận theo vai trò, địa chỉ che, tình trạng xử lý, lỗi gần nhất, số lần thử, chủ sở hữu công việc, hạn xử lý và căn cứ đóng việc.

Người phụ trách phải thấy rõ ba nhóm:

1. Chưa gửi vì thiếu quyền, thiếu liên hệ hợp lệ hoặc yêu cầu đã lỗi thời.
2. Đã bàn giao nhưng chưa biết kết quả, cần đối soát chứ không bấm gửi lại đại trà.
3. Đã có kết quả nhưng chưa đạt nhu cầu vận hành, chẳng hạn đã giao nhưng cần người nhận phản hồi theo chính sách.

Ví dụ chỉ số cần định nghĩa mẫu số:

- Tỷ lệ yêu cầu đủ điều kiện đã được bàn giao trong thời hạn = số yêu cầu đủ điều kiện được bàn giao đúng hạn / số yêu cầu đủ điều kiện đến hạn.
- Tỷ lệ lần gửi có bằng chứng giao = số lần gửi duy nhất có bằng chứng giao / số lần gửi duy nhất đã bàn giao thuộc kỳ theo dõi, kèm số chưa rõ kết quả.
- Số yêu cầu lỗi liên hệ còn mở và quá hạn, tách theo đầu mối xử lý.
- Số sự kiện lặp bị loại và số trường hợp nghi gửi lặp cần xem xét. Hai chỉ số này khác nhau.
- Số phản hồi xác nhận lịch hợp lệ, báo riêng với giao và đọc.

Không dùng tỷ lệ giao tin làm tỷ lệ người bệnh đến khám. Không trộn một yêu cầu được thử ba lần thành ba người bệnh, và không giấu nhóm chưa rõ kết quả để làm tỷ lệ thành công đẹp hơn. Việc hoàn tất đối soát không đòi mở hồ sơ ngoài quyền cần thiết.

## 10. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Với dữ kiện | Khi xảy ra | Kết quả bắt buộc |
|---|---|---|---|
| AC-01 | Lịch đã đặt, tin đang chờ | Hết thời gian chờ kết quả gửi | Lịch vẫn đã đặt; giao tin chưa rõ; không tự hủy/thu phí |
| AC-02 | Kênh chỉ báo nhận yêu cầu | Nhân viên xem màn hình | Hiển thị đã bàn giao, không ghi đã gửi/giao/đọc |
| AC-03 | Kênh không hỗ trợ báo đọc | Nhận biên nhận giao | Giao thành công; đọc không hỗ trợ; phản hồi xác nhận chưa có |
| AC-04 | Một biên nhận có cùng mã được nhận hai lần | Xử lý cả hai sự kiện | Một cập nhật logic; không tăng số lần gửi, không tạo lịch mới |
| AC-05 | Điểm liên hệ báo sai người | Tác vụ gửi lại đến hạn | Tạm giữ đúng phạm vi, không gửi thêm, có việc xác minh/sự cố |
| AC-06 | Yêu cầu đổi email chưa xác minh chủ thể | Nhân viên nhập địa chỉ mới | Chưa kích hoạt để gửi chi tiết lịch; ghi nhận yêu cầu chờ |
| AC-07 | Đã kiểm quyền, đúng người và phạm vi | Phê duyệt liên hệ mới | Tạo phiên bản có lịch sử; không sửa quyền nhận kết quả ngoài phạm vi |
| AC-08 | Yêu cầu xác nhận v1 còn chờ | Lịch đã đổi sang v2 | Không gửi xác nhận v1; chỉ xét yêu cầu phù hợp v2 |
| AC-09 | Biên nhận v1 về muộn | Lịch hiện hành v2 | Lưu kết quả vào lần gửi v1, không đảo lịch hoặc trạng thái v2 |
| AC-10 | Hai nhân viên đồng thời gửi lại | Cùng yêu cầu chưa rõ kết quả | Không tạo hai chuỗi gửi tự do; trả trạng thái cần chờ/đối soát |
| AC-11 | Tin dùng mẫu tối thiểu | Xem bản mô phỏng và nhật ký | Không lộ danh tính, lý do khám, kết quả hoặc dữ liệu viện phí |
| AC-12 | Bài thực hành dùng địa chỉ giả lập | Chạy kiểm chứng bằng sự kiện mô phỏng | Không kết nối kênh gửi thật và không có thông điệp ra ngoài |

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gộp mọi lớp thành “đã xác nhận” ngay khi kênh nhận yêu cầu | Dùng một nhãn cho nhiều đối tượng khiến nhân viên tưởng người bệnh đã biết lịch; bỏ sót liên hệ lỗi | Tách đặt, bàn giao, gửi, giao, đọc, phản hồi và nguồn bằng chứng. Sai: `đã xác nhận`; đúng: `đã đặt, mới bàn giao, chưa có bằng chứng giao` |
| Đổi số/email ngay để giải quyết nhanh | Bỏ bước kiểm người yêu cầu và phạm vi có thể chuyển lịch hoặc thông tin của hồ sơ cho người không có quyền | Tạm giữ gửi, kiểm quyền và chủ thể/đại diện, duyệt phạm vi, lưu phiên bản liên hệ; thao tác gửi lại không được kiêm cập nhật hồ sơ âm thầm |
| Tự hủy, đánh dấu vắng hẹn hoặc thu phí vì thiếu biên nhận | Nhầm lỗi kỹ thuật với từ chối; gây mất chỗ và sai trách nhiệm tài chính | Giữ lịch và khoản thu hiện hành; chuyển hàng đợi người phụ trách. Hủy, hoàn tiền hay phân bổ viện phí chỉ thay theo quyết định nghiệp vụ có quyền riêng |
| Chỉ khóa nút gửi lại, không chống lặp ở các sự kiện khác | Sự kiện đặt lịch lặp, hai tiến trình đồng thời hoặc biên nhận lặp vẫn làm phình số lần gửi và chỉ số giao | Nhận diện yêu cầu logic, kiểm soát đồng thời, gắn mã mỗi lần gửi, khử biên nhận trùng; đối soát trước thử lại khi kết quả chưa rõ |
| Tự chuyển SMS sang email chưa được phép khi lỗi | Coi kênh thay thế là quyền mặc định, có thể dùng liên hệ cũ hoặc sai mục đích | Chỉ chọn kênh thay thế có quyền, đúng chủ thể và mục đích đang hiệu lực; chưa đủ thì tạm giữ và tạo việc hỗ trợ |
| Xem báo đọc là xác thực người bệnh và cho mở chi tiết | Hộp thư/thiết bị có thể dùng chung; tín hiệu kênh không chứng minh danh tính, đại diện hay chấp nhận giờ hẹn | Lưu tín hiệu đọc riêng; chi tiết qua cổng phải kiểm xác thực/phân quyền. Chỉ ghi phản hồi xác nhận khi có hành động nghiệp vụ hợp lệ |
| Thử bằng số/email thật của nhân viên hoặc người bệnh | Môi trường học có thể phát thông tin ra ngoài, làm lộ dữ liệu hoặc gây hiểu nhầm có lịch thật | Dùng bảng sự kiện và địa chỉ giả lập, không cấu hình kênh thật hoặc khóa sản xuất; kiểm đầu ra chỉ bằng dữ liệu tĩnh/bộ giả lập cô lập |

## Bài thực hành

Chỉ lập bảng, sơ đồ hoặc mô phỏng sự kiện bằng dữ liệu giả. Không gửi thật để kiểm tra đáp án.

### Bài tập 1: Bằng chứng nào đã đủ?

Có ba bản ghi độc lập:

- A: lịch đã đặt; kênh đã nhận yêu cầu; chưa có biên nhận giao.
- B: lịch đã đặt; kênh báo đã giao; không hỗ trợ báo đọc.
- C: lịch đã đổi; biên nhận đã giao của phiên bản cũ vừa về.

Hãy lập bảng trạng thái lịch, bằng chứng bàn giao/gửi, giao, đọc và phản hồi xác nhận cho từng bản ghi. Nêu điều chưa thể kết luận; không tự bổ sung một sự kiện gửi riêng khi đầu vào không cung cấp.

### Bài tập 2: Yêu cầu đổi người nhận

Một người biết mã lịch và đề nghị chuyển tin từ email hiện có sang `nguoinhan-moi@example.invalid`, nói rằng mình là người nhà. Chưa có dữ kiện về danh tính hoặc quyền đại diện. Hãy mô tả các bước được làm ngay, bước phải tạm giữ và điều kiện cho phép gửi thông tin lịch đến địa chỉ mới.

### Bài tập 3: Đối soát không cộng lặp

Một yêu cầu được bàn giao một lần. Có hai biên nhận giống mã báo đã giao, sau đó nhân viên bấm gửi lại trong khi màn hình chưa tải kết quả mới. Hãy xác định số lần gửi đã chứng minh, số kết quả giao duy nhất và cách xử lý thao tác gửi lại. Không tự giả định đã có lần gửi thứ hai chỉ vì có lần bấm nút.

### Bài tập 4: Ranh giới tài chính

Một lịch có khoản thu giả lập 300.000 đơn vị tiền tệ; SMS lỗi và người bệnh chưa phản hồi. Chưa có quyết định hủy lịch, hủy dịch vụ hoặc hoàn tiền. Hãy nêu những trạng thái tài chính nào chưa được phép tự đổi, ai cần xử lý tiếp nếu gần giờ hẹn, và bằng chứng nào phải được lưu. Thiết kế thêm ba tiêu chí Given–When–Then cho: lịch đang giữ chỗ, khoản đã thu và hàng đợi quá hạn; không tự giả định khoản 300.000 do người bệnh hay bảo hiểm chịu.

<details>
<summary>Gợi ý đối chiếu bài tập</summary>

1. A: lịch đã đặt, mới có bằng chứng bàn giao; chưa có bằng chứng gửi riêng, giao, đọc hay phản hồi. B: lịch đã đặt, đã giao theo kênh, đọc không hỗ trợ, chưa có bằng chứng phản hồi; ghi bàn giao/gửi theo dấu vết thực có, không tạo thêm sự kiện giả chỉ để đủ cột. C: lịch hiện hành đã đổi; giao thành công chỉ thuộc lần gửi/phiên bản cũ; chưa có dữ kiện về bàn giao/gửi/giao của phiên bản mới, khả năng báo đọc hoặc phản hồi. Cả ba đều chưa đủ căn cứ ghi người bệnh xác nhận phiên bản lịch hiện hành vì bằng chứng kênh không thay phản hồi nghiệp vụ.
2. Được ghi nhận yêu cầu và kiểm tra theo quyền tối thiểu. Tạm giữ thay đổi có hiệu lực/gửi chi tiết cho đến khi kiểm được chủ thể, quan hệ đại diện, phạm vi, hiệu lực và điểm liên hệ mới theo chính sách. Không tiết lộ địa chỉ hoặc chi tiết lịch để người yêu cầu “đối chiếu” khi chưa đủ quyền.
3. Có một lần gửi được chứng minh và một kết quả giao duy nhất. Biên nhận lặp không làm tăng số đếm. Thao tác gửi lại phải được đánh giá với trạng thái mới nhất, lý do và giới hạn; không tự phát sinh lần gửi mới do màn hình cũ.
4. Không tự đổi khoản đã thu, số phải thu, phần bên chi trả hoặc tạo hoàn tiền vì lỗi SMS. Lịch và phản hồi cần hàng đợi vận hành theo chính sách; quyết định hủy/hoàn là quy trình khác, có thẩm quyền. Lưu mã lịch/phiên bản, lần gửi, lỗi, việc xử lý và căn cứ quyết định; không đưa nội dung tài chính vào tin tối thiểu. Ba tiêu chí gợi ý: (a) Given lịch đang giữ chỗ, When SMS lỗi, Then giữ trạng thái lịch và không tự đánh dấu vắng hẹn; (b) Given đã thu 300.000, chưa có quyết định hoàn, When không nhận được phản hồi, Then giữ khoản thu, không tạo hoàn tiền hoặc tự gán bên chịu; (c) Given việc liên hệ đã đến hạn xử lý, When vẫn không có kết quả hợp lệ, Then chuyển cho người phụ trách lịch, lưu hạn và lý do chứ không tự giải phóng chỗ. Mỗi tiêu chí kiểm một ranh giới để lỗi thông báo không lan sang quy trình khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã giao” không chứng minh “đúng người đã đọc và xác nhận lịch”?
2. Vì sao cập nhật liên hệ phải phân biệt phạm vi một lịch với hồ sơ chung?
3. Nếu không biết kênh đã nhận yêu cầu hay chưa, vì sao không nên gửi lại tức thì?
4. Một tin phiên bản cũ được báo đã giao có làm phiên bản đó trở lại hiệu lực không?
5. Những đối tượng nào không được tạo hoặc thay đổi chỉ vì có lỗi gửi tin?

<details>
<summary>Gợi ý trả lời</summary>

1. Biên nhận chỉ có ngữ nghĩa theo kênh; thiết bị/hộp thư có thể dùng chung. Tín hiệu đọc không thay thế định danh, quyền đại diện hay phản hồi nghiệp vụ có xác thực.
2. Một thay đổi rộng có thể chuyển cả thông báo kết quả, thanh toán hoặc thông tin của phạm vi chưa được phép. Phải biết chủ thể, mục đích, quyền và hiệu lực của từng phạm vi.
3. Lần trước có thể đã được tiếp nhận. Gửi mới ngay có thể tạo tin lặp, làm người nhận hiểu có nhiều lịch; cần đối soát tham chiếu và áp dụng quyết định có kiểm soát.
4. Không. Chỉ cập nhật lịch sử lần gửi cũ; nguồn sự thật về lịch hiện hành vẫn là bản ghi lịch đã được thay đổi hợp lệ.
5. Không tự tạo hồ sơ/lịch thay thế, lượt khám, chỉ định, kết quả; không tự gộp hồ sơ, hủy lịch, đánh dấu vắng hẹn hoặc đổi khoản thu/phân bổ bảo hiểm/hoàn tiền do một lỗi thông báo.

</details>

## Checklist nghiệm thu

- [ ] Trạng thái đặt, bàn giao, gửi, giao, đọc và phản hồi được tách riêng, có nguồn bằng chứng.
- [ ] Định nghĩa lỗi tạm thời, lỗi dừng gửi và chưa rõ kết quả khớp với khả năng từng kênh.
- [ ] Người nhận, đại diện, mục đích, quyền liên hệ và địa chỉ được kiểm tra độc lập.
- [ ] Đổi liên hệ có kiểm quyền, xác minh đúng người, phạm vi, phiên bản và lịch sử.
- [ ] Tin chỉ chứa nội dung tối thiểu; quyền mở chi tiết được kiểm riêng.
- [ ] Gửi lại có giới hạn; tác vụ cũ, biên nhận lặp và thứ tự sự kiện được xử lý rõ.
- [ ] Có chủ sở hữu, hạn xử lý và đường chuyển việc đối với trường hợp chưa liên lạc được.
- [ ] Đối soát không biến số lần thử thành số lịch hoặc số người bệnh.
- [ ] Lỗi liên hệ không tự tạo tác động tiếp nhận, chuyên môn hoặc tài chính.
- [ ] Mọi kiểm chứng của bài dùng dữ liệu giả lập và không gửi email/SMS/cuộc gọi thật.

## Tài liệu tham khảo

1. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html)  
   Tra cứu ranh giới lịch hẹn với lượt khám, trạng thái lịch và phản hồi tham gia. Dùng để đối chiếu đối tượng nghiệp vụ, không coi trạng thái thông báo trong bài là bộ mã FHIR.
2. [Twilio: Messages resource, Message Status values](https://www.twilio.com/docs/messaging/api/message-resource#message-status-values)  
   Tra cứu ngữ nghĩa tiếp nhận, chờ gửi, gửi, giao và báo đọc theo kênh trước khi lập bảng ánh xạ trạng thái. Đây là ví dụ chính thức của một nhà cung cấp, không phải quy tắc chung cho mọi SMS/email.
3. [HL7 FHIR R4: ContactPoint, Detailed Descriptions](https://hl7.org/fhir/R4/datatypes-definitions.html#ContactPoint)  
   Tra cứu các thuộc tính kênh, giá trị, cách sử dụng, ưu tiên và thời kỳ dùng điểm liên hệ. Kết hợp quy trình kiểm chứng chủ thể và quyền liên hệ của cơ sở, không dùng dữ liệu liên hệ thay bằng chứng ủy quyền.
