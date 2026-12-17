# Người bệnh hủy lịch và điều kiện giải phóng tài nguyên

> **Trọng tâm bài học:** Chuyển ý định hủy của người bệnh thành quyết định có kiểm soát, phân biệt lịch đã hủy với tài nguyên đã nhả và tiền đã hoàn. **Nguyên tắc cốt lõi:** Chỉ nhả đúng phần phân bổ còn thuộc lịch, đúng một lần sau khi phân xử với tiếp nhận; mọi khoản hoàn phải đối chiếu giao dịch đã nhận và đúng bên đã trả.

## Mục tiêu học tập

- Phân biệt tác động của hủy lịch lên hồ sơ người bệnh, lượt tiếp nhận, chỉ định, kết quả và giao dịch tài chính.
- Lập bảng quyết định trước/sau tiếp nhận, gồm trường hợp hủy và tiếp nhận cùng cập nhật một lịch.
- Kiểm chứng điều kiện chủ sở hữu, phiên bản và chống lặp cho từng phân bổ tài nguyên.
- Tính năng lực còn lại và số tiền hoàn theo từng bên, tách khoản đã nhận khỏi khoản dự kiến thu.
- Viết tiêu chí nghiệm thu cho nhả chậm, sự kiện lịch cũ và thông báo chưa xác nhận hoàn tiền.

## 1. Phạm vi của bài học

Người bệnh bấm “Hủy lịch” không đồng nghĩa với việc toàn bộ phòng, nhân sự, thiết bị, chỉ định và khoản tiền liên quan đều có thể được trả về trạng thái ban đầu. Yêu cầu đó cần được gắn với đúng lịch hẹn, đúng người có quyền, đúng trạng thái tiếp nhận và đúng phần tài nguyên lịch hẹn còn sở hữu.

Bài học tập trung vào nghiệp vụ thay đổi lịch của cơ sở y tế: nhận yêu cầu hủy, xác thực quyền yêu cầu, quyết định nhánh trước hoặc sau tiếp nhận, giải phóng phần đặt chỗ hợp lệ và chuyển xử lý tài chính riêng. Không trình bày lại kỹ thuật BA nền tảng đã có trong module BUSINESS_ANALYSIS.

> **Ranh giới cần giữ:** Hủy lịch là kết thúc một cam kết đặt chỗ. Hủy dịch vụ, dừng một lượt đang diễn ra, điều chỉnh chứng từ và hoàn tiền là các nghiệp vụ liên quan nhưng không phải cùng một hành động. Hủy lịch không xóa dấu vết đã phát sinh và không tự cho phép hoàn tiền cho bất kỳ người nào nhận thông báo.

Tất cả mã, thời gian, giá, phân bổ trách nhiệm và điều kiện xử lý bên dưới là **giả lập để học thiết kế nghiệp vụ**. Chúng không mô tả chính sách của một cơ sở, quy định bảo hiểm, quyền hoàn tiền theo pháp luật hay tư vấn chẩn đoán, điều trị. Khi áp dụng, BA phải làm rõ chính sách đã được cơ sở phê duyệt và phân quyền thực tế.

Sau khi học, người học cần lập được điều kiện xử lý cho một yêu cầu hủy, chỉ ra phần tài nguyên nào được nhả hoặc phải giữ, giải thích cách tránh nhả hai lần và phân biệt được khoản đã nhận với khoản dự kiến bên thứ ba sẽ chi trả.

## 2. Phân biệt các đối tượng trước khi nói “đã hủy”

| Đối tượng | Vai trò trong quy trình | Khi người bệnh hủy lịch |
|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh và liên kết các giao dịch phù hợp | Không xóa hồ sơ; không gộp hồ sơ trùng trong lệnh hủy |
| Lịch hẹn | Cam kết thời gian, địa điểm, người tham gia và tài nguyên dự kiến | Là đích của yêu cầu hủy; cần mã và phiên bản cụ thể |
| Lượt khám/lượt tiếp nhận | Theo dõi lần cơ sở đã hoặc dự kiến tiếp nhận người bệnh | Kiểm tra trạng thái thực tế; không suy ra đã bắt đầu chỉ từ việc có mã lượt |
| Chỉ định/yêu cầu dịch vụ | Theo dõi dịch vụ được yêu cầu, chuẩn bị hoặc thực hiện | Không tự hủy hàng loạt; từng dòng phải qua quy trình tương ứng |
| Kết quả | Ghi nhận đầu ra và lịch sử phiên bản | Không xóa kết quả vì hủy lịch; sai sót đi theo luồng điều chỉnh có lưu vết |
| Phân bổ tài nguyên | Bản ghi một lịch đang giữ phần năng lực cụ thể nào | Là đơn vị kiểm soát quyền sở hữu và việc nhả tài nguyên |
| Khoản thu, công nợ, hoàn tiền | Theo dõi nghĩa vụ và luồng tiền theo từng bên | Chuyển hồ sơ đối chiếu, không mặc nhiên đổi thành “đã hoàn” |

Một lịch có thể giữ đồng thời thời gian nhân sự, phòng và thiết bị. Ngược lại, một khung năng lực dùng chung có thể phục vụ nhiều lịch. Vì vậy, “lịch đã hủy” và “toàn bộ khung giờ đã trống” là hai phát biểu khác nhau.

HL7 FHIR R4 mô tả `Appointment` là đối tượng đặt hẹn có thể dẫn tới một hoặc nhiều `Encounter`. Đây là cơ sở tham khảo để không đồng nhất lịch hẹn với lượt; không phải quy định về thời điểm cơ sở bắt buộc phải tạo lượt. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html)

### 2.1. Người bệnh là ai không đủ để xác định lịch cần hủy

Một hồ sơ có thể có nhiều lịch trong cùng ngày, nhiều dịch vụ và lịch thay thế sau đổi lịch. Lệnh “hủy lịch mới nhất của người bệnh” không đủ rõ. Màn hình xác nhận cần thể hiện tối thiểu:

- Mã lịch và cơ sở thực hiện.
- Ngày, giờ, múi giờ hiển thị, địa điểm và loại dịch vụ ở mức cần thiết.
- Trạng thái hiện tại, phiên bản dùng khi xác nhận.
- Phạm vi hủy: lịch cụ thể này, không phải mọi lịch của người bệnh hoặc cả chuỗi lặp.
- Cảnh báo nếu đã tiếp nhận hoặc có công việc liên quan đang cần đối chiếu.

Nếu người bệnh muốn đổi giờ, hệ thống phải phân biệt ý định **đổi lịch** với **hủy không đặt lại**. Không tự tạo lịch khác chỉ vì lịch cũ bị hủy; cũng không tự hủy lịch thay thế khi nhận lại sự kiện của lịch cũ.

### 2.2. Không dùng sai trạng thái để né quy trình

Hủy theo yêu cầu không phải vắng hẹn. Bản ghi được tạo đúng rồi bị hủy cũng không phải bản ghi nhập nhầm cần loại khỏi sử dụng. FHIR R4 phân biệt các mã `cancelled`, `noshow`, `entered-in-error`; `fulfilled` chỉ ra giai đoạn lập kế hoạch của lịch đã hoàn tất, phần diễn tiến được theo dõi ở lượt liên quan. Không dùng các mã này thay thế tùy tiện. [HL7 FHIR R4: AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html)

Các tên trạng thái viết hoa trong những phần sau là **nhãn nội bộ giả lập**, không phải bộ mã FHIR hoặc ánh xạ tích hợp hoàn chỉnh.

## 3. Tiếp nhận ý định hủy và xác thực người yêu cầu

### 3.1. Tách ghi nhận yêu cầu khỏi chấp nhận hủy

Yêu cầu có thể đến từ cổng người bệnh, quầy, điện thoại hoặc người đại diện. Một cuộc gọi chưa xác thực vẫn có thể được ghi nhận là “đề nghị cần xác minh”, nhưng không được đổi lịch hay công khai chi tiết lịch cho người gọi.

Mô hình giả lập dùng các bước:

1. Xác thực người thao tác bằng cơ chế phù hợp với kênh đã được cơ sở chấp thuận.
2. Xác định họ đang yêu cầu cho bản thân hay đại diện người khác.
3. Kiểm tra phạm vi đại diện còn hiệu lực và có bao gồm thay đổi lịch này hay không.
4. Tra lịch trong đúng phạm vi được phép; đối chiếu mã, cơ sở, thời gian và phiên bản.
5. Hiển thị hoặc đọc lại thông tin tối thiểu để người có quyền xác nhận.
6. Chỉ sau đó mới đánh giá điều kiện hủy và tài nguyên.

Biết mã hồ sơ, số điện thoại hoặc quan hệ gia đình không tự chứng minh quyền hủy. Tài khoản từng thanh toán cũng không mặc nhiên có quyền thay đổi lịch của người bệnh. Ngược lại, người được ủy quyền hủy không tự có quyền nhận tiền hoàn.

### 3.2. Dữ liệu cần giữ và dữ liệu không nên sao chép

| Nhóm thông tin | Ví dụ dữ liệu nghiệp vụ cần thiết | Kiểm soát |
|---|---|---|
| Đích xử lý | `appointment_id`, `expected_version`, cơ sở | Không lấy lại đích bằng truy vấn “lịch gần nhất” khi chạy tác vụ nền |
| Chủ thể yêu cầu | Mã người bệnh, mã tài khoản/đại diện, căn cứ quyền | Lưu tham chiếu xác minh, không lưu mật khẩu hay mã xác thực dùng một lần |
| Người thực hiện | Tài khoản tiếp nhận, vai trò, đơn vị, kênh | Nhân viên hỗ trợ phải hành động theo quyền của chính mình |
| Ý định | Hủy toàn lịch đã chọn, mã lý do, thời điểm người bệnh đề nghị | Lý do tự do là tùy chọn theo thiết kế, tránh thu thập nội dung sức khỏe không cần thiết |
| Quyết định | Trước/sau tiếp nhận, phiên bản chính sách giả lập, người duyệt nếu có | Ghi nhận lý do chấp nhận, từ chối hoặc chuyển xử lý |
| Khả năng chống lặp | Mã yêu cầu, dấu nội dung yêu cầu, mã quyết định hủy | Cùng mã yêu cầu nhưng khác đích/nội dung phải bị từ chối |

Thời điểm gửi, nhận và chấp nhận hủy phải được phân biệt. Quy tắc giả lập có thể dùng thời điểm chấp nhận để quyết định nhánh, nhưng không được áp ngầm cho mọi cơ sở. Dù chọn mốc nào, BA vẫn phải nêu rõ cách xử lý khi có tiếp nhận hoặc đổi lịch xảy ra trong lúc yêu cầu đang chờ.

## 4. Chốt ranh giới trước và sau tiếp nhận

### 4.1. Trước tiếp nhận: nhánh hủy đặt chỗ

Trong mô hình giả lập, nhánh xử lý trực tiếp chỉ áp dụng khi **đồng thời** thỏa mãn:

- Đích lịch và phiên bản vẫn đúng như lúc xác nhận.
- Người yêu cầu và người thao tác có quyền tương ứng.
- Lịch còn ở trạng thái cho phép hủy theo chính sách được cấu hình.
- Chưa ghi nhận tiếp nhận thực tế; không có dấu hiệu công việc liên quan đã bắt đầu mà chưa được đối chiếu.
- Mọi phân bổ dự định nhả vẫn thuộc lịch này và chưa chuyển cho lịch khác.
- Phạm vi tác động đã được xác định: lịch, tài nguyên, thông báo và hồ sơ đối chiếu tài chính.

Việc có sẵn một lượt ở trạng thái kế hoạch không tự chứng minh người bệnh đã đến. Ngược lại, cổng người bệnh còn hiển thị “đã đặt” không đủ chứng minh chưa tiếp nhận nếu quầy đã cập nhật ở hệ thống khác. Phải lấy trạng thái có thẩm quyền tại thời điểm chốt và có cơ chế phát hiện xung đột.

### 4.2. Sau tiếp nhận: không còn là nhả toàn bộ đặt chỗ

Nếu đã ghi nhận người bệnh đến, hoàn tất thủ tục hoặc bắt đầu công việc liên quan, yêu cầu đi sang nhánh điều phối sau tiếp nhận. Nhánh này chỉ mô tả quyết định vận hành:

- Xác định phần đã hoàn tất, đang sử dụng, chưa bắt đầu và không còn cần giữ.
- Chuyển cho vai trò có trách nhiệm đối chiếu lượt, hàng đợi, chỉ định và tài nguyên liên quan.
- Chỉ giải phóng phần tương lai được xác nhận là có thể kết thúc hoặc không còn cần dùng.
- Giữ nguyên lịch sử thời gian đã sử dụng, bản ghi lượt, chỉ định và kết quả đã tồn tại.
- Chuyển dòng dịch vụ/viện phí sang luồng điều chỉnh tương ứng, không coi là hệ quả tự động của trạng thái lịch.

Người phụ trách vận hành không được biến một lựa chọn hủy trên cổng thành quyết định chuyên môn. Tài nguyên đang phục vụ hoặc có điều kiện sẵn sàng chưa hoàn thành không được tự quảng bá là trống. Người có thẩm quyền xử lý phần chuyên môn theo quy trình của cơ sở; bài này không hướng dẫn nội dung đó.

### 4.3. Bảng quyết định giả lập

| Dữ kiện ở thời điểm chốt | Xử lý yêu cầu | Tác động tài nguyên |
|---|---|---|
| Chưa xác thực hoặc không đủ quyền | Chờ xác minh/từ chối theo kênh | Không thay đổi |
| Chưa tiếp nhận, lịch và phiên bản hợp lệ | Có thể chấp nhận hủy theo quy tắc giả lập | Nhả từng phân bổ đủ điều kiện |
| Đã tạo lượt kế hoạch nhưng chưa tiếp nhận thực tế | Kiểm tra thêm trạng thái công việc, không suy luận từ sự tồn tại của mã lượt | Chỉ nhả phần được xác minh còn giữ cho lịch |
| Đã tiếp nhận, chưa rõ tài nguyên nào đang dùng | Chuyển điều phối, chưa báo đã giải phóng xong | Giữ nguyên cho đến khi có quyết định từng phần |
| Có phần đã dùng, phần tương lai không còn cần | Chấp nhận phương án xử lý sau tiếp nhận bởi vai trò được quyền | Giữ lịch sử phần đã dùng; nhả phần tương lai được duyệt |
| Lịch đã hoàn tất giai đoạn hẹn và có lượt đang diễn tiến | Không dùng lệnh hủy đặt chỗ đơn giản | Đi theo xử lý lượt/công việc liên quan |
| Lịch đã hủy bởi chính quyết định đó | Trả lại kết quả đã có | Không nhả lần nữa |
| Lịch đã bị thay thế hoặc thay đổi phiên bản | Tải lại và đối chiếu, không suy đoán đích mới | Không tác động lịch thay thế |

### 4.4. Tranh chấp hủy và tiếp nhận cùng lúc

Giả sử cổng đọc phiên bản `v6` của lịch, sau đó quầy tiếp nhận tạo `v7`. Nếu cổng vẫn ghi hủy theo `v6`, hệ thống có thể nhả phòng mà quầy vừa đưa vào sử dụng.

Điều kiện nghiệp vụ phải yêu cầu kiểm tra phiên bản và ranh giới tiếp nhận **ngay lúc chấp nhận thay đổi**, không chỉ lúc mở màn hình. Nếu tiếp nhận và lịch nằm ở các hệ thống khác nhau, kiểm tra một trường phiên bản lịch là chưa đủ: cần cơ chế phối hợp, khóa logic hoặc xác nhận lại từ bên nắm trạng thái tiếp nhận. Khi không xác định được trạng thái hiện hành, chuyển “chờ đối chiếu”, không trả kết quả thành công giả.

Nếu hủy thắng trước, lần tiếp nhận sau phải thấy lịch đã hủy và xử lý ngoại lệ được phân quyền. Nếu tiếp nhận thắng trước, yêu cầu hủy chuyển nhánh sau tiếp nhận hoặc yêu cầu xác nhận lại. Không giải quyết bằng cách xóa bản ghi của bên ghi trước.

## 5. Điều kiện giải phóng tài nguyên: đúng chủ, đúng phần, đúng một lần

### 5.1. Giữ đặt chỗ theo phân bổ, không chỉ bằng cờ bận/rảnh

Mỗi phân bổ giả lập lưu:

```text
allocation_id
owner_appointment_id
owner_generation
resource_id
resource_time_segment
quantity
allocation_version
allocation_state
release_decision_id
```

`owner_generation` là dấu lần sở hữu trong thiết kế giả lập. Nó giúp phân biệt hai lần sử dụng cùng tài nguyên và cùng khung giờ. Đây không phải trường chuẩn FHIR và không thay thế toàn bộ kiểm soát phiên bản.

Một khung giờ có hai chỗ đã đặt không được trở thành hai chỗ trống chỉ vì một người hủy. Với tài nguyên độc quyền, còn một chủ sử dụng hợp lệ thì tài nguyên vẫn bận. Với tài nguyên theo sức chứa, chỉ trừ lượng của phân bổ đủ điều kiện rồi tính lại khả năng nhận lịch mới.

FHIR R4 cho phép `Slot` có nhiều lịch phân bổ và có thể được đánh dấu bận ngay cả khi không gắn lịch. Vì vậy không nên suy từ việc hủy một lịch thành ghi cứng `Slot.status = free` trong mọi tình huống. [HL7 FHIR R4: Slot](https://hl7.org/fhir/R4/slot.html)

### 5.2. Điều kiện nhả một phân bổ

Một phân bổ chỉ được chuyển sang đã nhả khi kiểm chứng được các điều kiện tương ứng:

1. Được liệt kê trong phạm vi quyết định hủy đã chấp nhận.
2. Chủ sở hữu hiện tại vẫn là đúng lịch và đúng lần sở hữu đó.
3. Phiên bản và trạng thái phân bổ cho phép chuyển đổi.
4. Chưa nhả, chưa chuyển giao và không thuộc phần đang dùng/đã dùng phải giữ lịch sử.
5. Khoảng thời gian, số lượng được phép nhả đã xác định; không mở rộng sang cả ca hoặc cả phòng nếu chỉ giữ một đoạn.
6. Những điều kiện giữ chặn độc lập vẫn được tôn trọng, chẳng hạn lịch bảo trì hoặc công việc vận hành chưa xác nhận xong.

Nếu một trong các điều kiện không khớp, phải giữ nguyên bản ghi hiện hành và đưa sai lệch vào đối chiếu. Không dùng lệnh “đặt tất cả tài nguyên của người bệnh thành trống”.

| Thành phần | Đơn vị kiểm soát giả lập | Khi đủ điều kiện hủy | Điều không được suy diễn |
|---|---|---|---|
| Thời gian nhân sự | Đoạn thời gian của phân bổ nhân sự | Nhả đoạn chưa dùng thuộc lịch bị hủy | Không mở trống cả buổi làm việc |
| Phòng độc quyền | Phân bổ phòng theo thời gian | Nhả đúng đoạn của lịch khi phòng được xác nhận sẵn sàng | Không nhả phòng đang được lượt khác sử dụng |
| Thiết bị dùng chung | Số chỗ/đơn vị năng lực của phân bổ | Giảm đúng lượng lịch đang giữ | Không xóa lượng giữ của lịch khác |
| Khoảng chặn độc lập | Bản ghi chặn vận hành riêng | Giữ nguyên nếu không thuộc phạm vi quyết định | Hủy lịch không xóa lịch bảo trì |
| Phần đã sử dụng | Dấu vết sử dụng thực tế | Giữ lịch sử, không “trả lại quá khứ” | Không biến thành công suất còn đặt được |

“Nhả đặt chỗ” và “tài nguyên đủ điều kiện nhận người tiếp theo” có thể là hai bước khác nhau. Nếu còn khoảng chặn hợp lệ, bản ghi phân bổ có thể đã được nhả nhưng tài nguyên vẫn không hiển thị khả dụng.

### 5.3. Chống thực thi lặp

Một người có thể bấm hủy nhiều lần; tác vụ nền cũng có thể gửi lại sau lỗi mạng. Mục tiêu không phải giả định thông điệp chỉ đến một lần, mà là **hiệu ứng giải phóng và hiệu ứng tài chính không bị nhân đôi**.

- Mã yêu cầu gắn với đích và nội dung; gửi lại đúng yêu cầu trả cùng kết quả đã ghi.
- Quyết định hủy có mã ổn định. Các tác vụ giải phóng con gắn với quyết định và từng `allocation_id`.
- Chuyển trạng thái phân bổ phải có điều kiện. Bản ghi đã nhả không được tiếp tục tăng năng lực trống.
- Hai mã yêu cầu khác nhau cùng hủy một lịch vẫn phải gặp cùng bất biến: chỉ một chuyển đổi hợp lệ từ trạng thái đang giữ của cùng phân bổ.
- Mã yêu cầu bị tái sử dụng cho lịch khác phải bị từ chối, không trả nhầm kết quả cũ.
- Sự kiện tài chính chỉ tạo hoặc tham chiếu cùng hồ sơ đối chiếu, không tạo một lệnh hoàn mới mỗi lần nhận lại sự kiện.

Với xử lý phân tán, quyết định hủy và danh sách tác vụ cần được lưu bền vững cùng nhau hoặc có cơ chế đảm bảo tương đương. Nhân viên cần thấy “hủy đã chấp nhận, đang đồng bộ tài nguyên” nếu bên tài nguyên chưa phản hồi. Trong thời gian đó, không công bố năng lực trống dựa trên một thông báo đã gửi nhưng chưa được áp dụng.

Nếu giải phóng một trong ba phân bổ thất bại, phải hiển thị đúng phần còn chờ, cho phép thử lại có kiểm soát và đối chiếu. Không tự mở lại lịch đã hủy chỉ để che trạng thái đồng bộ chưa xong. Hoàn tác, nếu cần, là quyết định mới có kiểm tra năng lực, không phải xóa quyết định cũ.

### 5.4. Chống nhả nhầm lịch thay thế

Tình huống độc lập: lịch `AP-OLD` đã được đổi sang `AP-NEW`. Cùng một người bệnh và có thể cùng thiết bị, nhưng các phân bổ hiện hành thuộc `AP-NEW`.

Một sự kiện hủy cũ của `AP-OLD` đến muộn phải mang danh sách phân bổ/phiên bản của `AP-OLD`. Bộ xử lý chỉ xem các phân bổ đó. Nó không tìm “phân bổ hiện tại của người bệnh” rồi nhả thay.

Có hai thiết kế hợp lệ nếu mô tả rõ:

- **Tạo phân bổ mới:** phân bổ cũ đã kết thúc; lịch mới có `allocation_id` mới. Sự kiện cũ là thao tác không thay đổi dữ liệu đối với phần đã kết thúc.
- **Chuyển giao có kiểm soát:** cùng tài nguyên được chuyển chủ; lần sở hữu/phiên bản đã thay đổi. Điều kiện của sự kiện cũ không còn khớp nên không được nhả.

Liên kết “thay thế cho” chỉ dùng truy vết nguồn gốc và xác định bối cảnh, không mở rộng quyền hủy. Nếu người bệnh thật sự muốn hủy lịch mới, cần một yêu cầu có đích, phiên bản và xác nhận riêng cho `AP-NEW`.

## 6. Luồng vận hành từ yêu cầu đến xác nhận

```mermaid
flowchart TD
    A["Nhận yêu cầu hủy đúng mã lịch"] --> B{"Xác thực và đủ quyền?"}
    B -->|Không| C["Chờ xác minh hoặc từ chối; không đổi tài nguyên"]
    B -->|Có| D["Đọc trạng thái hiện hành và đối chiếu phiên bản"]
    D --> E{"Đã có quyết định tương ứng?"}
    E -->|Có| F["Trả kết quả cũ; không tạo hiệu ứng mới"]
    E -->|Chưa| G{"Xung đột phiên bản hoặc đích?"}
    G -->|Có| H["Tải lại và xác nhận lại; không suy sang lịch thay thế"]
    G -->|Không| I{"Đã tiếp nhận hoặc có công việc phát sinh?"}
    I -->|Chưa| J["Đánh giá hủy đặt chỗ trước tiếp nhận"]
    I -->|Có hoặc chưa rõ| K["Điều phối đối chiếu từng phần"]
    J --> L["Chốt quyết định và phạm vi phân bổ đủ điều kiện"]
    K --> M{"Phương án từng phần được duyệt?"}
    M -->|Chưa| N["Chờ xử lý; giữ chặn cần thiết"]
    M -->|Có| L
    L --> O["Áp dụng giải phóng có điều kiện; ghi dấu chống lặp"]
    O --> P["Tính lại năng lực; theo dõi phần còn chờ"]
    L --> Q["Tạo hồ sơ đối chiếu phí và các bên đã trả"]
    P --> R["Thông báo đúng trạng thái thực tế"]
    Q --> R
```

Các hộp chốt quyết định và áp dụng tài nguyên biểu diễn trách nhiệm nghiệp vụ; không khẳng định mọi hệ thống đều dùng chung một giao dịch cơ sở dữ liệu. Nếu tách hệ thống, cần cơ chế theo dõi xác nhận từng bên. Không lấy việc gửi được sự kiện làm bằng chứng tài nguyên đã được giải phóng.

### 6.1. Những gì cần ghi trong quyết định

Quyết định hủy nên đủ để trả lời một lần đối chiếu về sau:

- Ai yêu cầu, ai thực hiện/duyệt, cho ai, qua kênh nào?
- Lịch nào, phiên bản nào, mốc tiếp nhận nào được dùng để quyết định?
- Lý do và điều kiện chính sách nào được áp dụng?
- Phân bổ nào được nhả, giữ, đã sử dụng hoặc đang chờ; vì sao?
- Công việc, lượt, chỉ định, kết quả nào được giữ nguyên và chuyển ai xử lý?
- Hồ sơ tài chính và thông báo nào được tạo, trạng thái phản hồi ra sao?
- Yêu cầu nào là gửi lại của quyết định cũ?

Bản ghi truy vết không được mở rộng quyền đọc hồ sơ sức khỏe. Lễ tân cần thấy lịch và trạng thái liên quan; thu ngân cần chứng từ và phân bổ theo bên trả; bộ phận tài nguyên cần phần đặt chỗ. Không phải ai xem được lịch sử hủy cũng xem được toàn bộ kết quả.

### 6.2. Thông báo không gộp ba kết luận

Thông báo nên phân biệt:

1. **Yêu cầu đã được nhận:** chưa có nghĩa hủy đã chấp nhận.
2. **Lịch đã hủy:** nêu rõ mã và thời gian lịch; tài nguyên có thể còn đang đồng bộ.
3. **Hoàn tiền đã xác nhận:** chỉ dùng sau khi có kết quả tài chính được đối chiếu.

Ví dụ giả lập: “Lịch AP-C01 đã hủy. Đang đối chiếu khoản đã thanh toán; chưa có xác nhận hoàn tiền.” Không nhắn “Hủy thành công, sẽ hoàn 750.000 đồng cho bạn” khi chỉ mới biết giá niêm yết và chưa xác định ai đã trả.

Thông báo gửi tới kênh đã xác minh, tối thiểu thông tin cần thiết. Việc gửi lỗi không tự đảo ngược quyết định hủy; nó tạo tác vụ gửi lại hoặc hỗ trợ theo phân quyền.

## 7. Ranh giới giữa hủy lịch, hủy dịch vụ và hoàn tiền

### 7.1. Ba sổ theo dõi phải tách được

| Sổ theo dõi | Câu hỏi chính | Bằng chứng hoàn tất |
|---|---|---|
| Lịch và tài nguyên | Lịch còn hiệu lực không? Phần năng lực nào còn bị giữ? | Quyết định hủy và phản hồi giải phóng từng phân bổ |
| Dịch vụ và nghĩa vụ phí | Phần nào đã phát sinh? Khoản nào cần hủy/điều chỉnh? | Quyết định dòng dịch vụ và chứng từ điều chỉnh phù hợp |
| Thu, công nợ và hoàn | Đã nhận của ai? Còn phải thu hay phải hoàn cho bên nào? | Giao dịch gốc, phê duyệt, kết quả hoàn và đối chiếu |

Một chỉ định đã có kết quả không bị xóa theo lịch. Nếu có sai sót cần điều chỉnh kết quả, phải giữ liên kết phiên bản, lý do và người có quyền phê duyệt theo luồng riêng. Nếu có nghi ngờ hồ sơ người bệnh bị trùng, chuyển đối chiếu định danh; không tự gộp trong lúc hủy để “dọn dữ liệu”.

### 7.2. Đúng bên đã trả, không phải người đang yêu cầu

Thiết kế giả lập dùng các nguyên tắc kiểm soát sau:

- Đối chiếu từng giao dịch đã nhận, người nộp/bên trả và phương thức gốc.
- Phân biệt phần dự kiến bảo hiểm hoặc tổ chức chi trả với số tiền cơ sở thực sự đã nhận.
- Số tiền hoàn đề xuất không vượt số đã nhận còn có thể hoàn sau các hoàn/điều chỉnh trước.
- Phê duyệt nghiệp vụ hoàn và xác nhận hoàn thực tế là hai mốc khác nhau.
- Yêu cầu chuyển khoản hoàn sang người khác đi theo thẩm quyền, bằng chứng và phê duyệt riêng; không làm chỉ vì người hủy nhập một số tài khoản.
- Nếu thanh toán đang chờ hoặc đã có yêu cầu tranh chấp/hoàn ở kênh khác, phải đối chiếu trước để tránh hoàn trùng.

Các nguyên tắc này là yêu cầu thiết kế kiểm soát trong ví dụ, không tuyên bố một phương thức hoàn cụ thể luôn bắt buộc ngoài thực tế. Quy tắc khấu trừ, phí hủy, thời hạn và chứng từ phải do chính sách hợp lệ của cơ sở xác định. Không đặt mặc định “trước tiếp nhận hoàn hết, sau tiếp nhận không hoàn” nếu chưa được phê duyệt.

### 7.3. Phân quyền tối thiểu trong mô hình giả lập

| Vai trò | Được làm trong bài | Không tự được làm |
|---|---|---|
| Người bệnh/đại diện hợp lệ | Gửi và xác nhận ý định trong phạm vi được cấp | Hủy lịch người khác, xóa lượt/kết quả, tự duyệt hoàn |
| Nhân viên tiếp nhận | Xác minh, xử lý lịch trước tiếp nhận theo quyền | Bỏ qua xung đột hoặc sửa quyền lợi chi trả |
| Điều phối có thẩm quyền | Duyệt phương án tài nguyên sau tiếp nhận | Thay quyết định chuyên môn hoặc xóa dấu vết sử dụng |
| Thu ngân/kế toán được phân quyền | Đối chiếu phí, bên trả, trình/ghi nhận hoàn | Giả định khoản bảo hiểm dự kiến là tiền đã nhận |
| Bộ xử lý tài nguyên | Áp dụng đúng quyết định với điều kiện sở hữu | Tự mở rộng sang lịch mới hoặc tài nguyên ngoài danh sách |

## 8. Sản phẩm mẫu: ca giả lập hủy trước tiếp nhận

### 8.1. Dữ kiện ban đầu

Cơ sở giả lập An Hòa có lịch `AP-C01` cho người bệnh `NB-021`, vào ngày giả lập 18/12/2026, 09:00–09:30, múi giờ `Asia/Ho_Chi_Minh`. Lịch ở trạng thái `BOOKED`, phiên bản `v6`; chưa tiếp nhận thực tế. Lượt `LK-021` mới ở kế hoạch; chưa có chỉ định hoặc kết quả phát sinh.

Các phân bổ đang giữ:

| Phân bổ | Tài nguyên/đoạn thời gian | Chủ hiện tại | Số lượng | Trạng thái |
|---|---|---|---:|---|
| `AL-C01` | Nhân sự NS-08, 09:00–09:30 | AP-C01, lần sở hữu 1 | 1 | RESERVED |
| `AL-C02` | Phòng P-03, 09:00–09:30 | AP-C01, lần sở hữu 1 | 1 | RESERVED |
| `AL-C03` | Khung năng lực TB-04, 09:00–09:30 | AP-C01, lần sở hữu 1 | 1 | RESERVED |
| `AL-X01` | Cùng khung TB-04 | AP-X01 của người khác | 1 | RESERVED |

Khung TB-04 có sức chứa **2 đơn vị**, hiện dùng 2, còn 0. Nhân sự và phòng trong ví dụ là độc quyền. Không có khoảng chặn vận hành khác trong các đoạn thời gian này.

Tổng nghĩa vụ dự kiến của riêng lịch AP-C01 là **750.000 đồng**, phân bổ giả lập:

| Bên chịu/trả dự kiến | Nghĩa vụ trước hủy | Tiền đã nhận | Còn dự kiến thu |
|---|---:|---:|---:|
| Người bệnh | 300.000 | 300.000, giao dịch `RC-NB01` | 0 |
| Doanh nghiệp hỗ trợ | 200.000 | 200.000, giao dịch `RC-DN01` | 0 |
| Bên bảo hiểm giả lập | 250.000 | 0 | 250.000 |
| **Tổng** | **750.000** | **500.000** | **250.000** |

Chính sách **chỉ cho ca học tập này**: nếu hủy trước tiếp nhận và chưa có dịch vụ phát sinh, nghĩa vụ phí về 0; hoàn lại khoản đã nhận cho đúng các bên trả sau khi được duyệt và đối chiếu. Bảo hiểm trong bảng là phần dự kiến, chưa phải tiền đã thu hay xác nhận quyền lợi thật.

### 8.2. Diễn tiến

1. Lúc 08:00, người bệnh đăng nhập kênh đã xác minh, chọn AP-C01 v6, xác nhận hủy. Mã yêu cầu là `CQ-C01`.
2. Hệ thống đối chiếu quyền, phiên bản, trạng thái tiếp nhận hiện hành và ba phân bổ của AP-C01. Không có xung đột hoặc công việc đã bắt đầu.
3. Quyết định `CD-C01` được ghi: hủy AP-C01 theo yêu cầu người bệnh; phạm vi giải phóng chỉ gồm AL-C01, AL-C02, AL-C03. Tạo hồ sơ đối chiếu tài chính `FR-C01`.
4. Nhân sự và phòng xác nhận nhả thành công. TB-04 chưa phản hồi nên AL-C03 ở trạng thái chờ giải phóng; giao diện chưa được tính thêm chỗ trống của AL-C03.
5. Bộ xử lý gửi lại tác vụ AL-C03 với cùng mã quyết định. Sau khi bên tài nguyên xác nhận, AL-C03 chuyển đã nhả, năng lực TB-04 được tính lại.
6. Người bệnh bấm hủy lại với CQ-C01. Hệ thống trả CD-C01, không tăng thêm công suất, không tạo FR-C01 thứ hai.
7. Tài chính đối chiếu và duyệt hoàn 300.000 cho giao dịch RC-NB01, 200.000 cho RC-DN01; hủy khoản dự kiến thu 250.000 của bên bảo hiểm giả lập. Chỉ khi các giao dịch hoàn được xác nhận mới ghi “đã hoàn”.

### 8.3. Kết quả đối chiếu

- AP-C01 đã hủy; hồ sơ NB-021 giữ nguyên. LK-021 kế hoạch được chuyển xử lý hành chính theo quy tắc giả lập, không xóa dấu vết đã tồn tại.
- Ba phân bổ AP-C01 được nhả đúng một lần. AL-X01 không đổi.
- Khung TB-04: đã dùng `2 - 1 = 1`, còn `2 - 1 = 1` đơn vị; **không phải còn 2**. Việc còn nhận được loại lịch nào vẫn theo quy tắc đặt chỗ của khung đó.
- Nghĩa vụ phí của AP-C01 sau điều chỉnh là 0. Khoản phải thu dự kiến 250.000 bị hủy, không tạo giao dịch hoàn 250.000.
- Trước khi các hoàn thành công, tiền thực đã nhận vẫn là 500.000 và tồn tại nghĩa vụ hoàn chờ xử lý 500.000. Không báo tiền đã rời quỹ khi mới duyệt.
- Khi xác nhận hoàn đủ: hoàn người bệnh 300.000, doanh nghiệp 200.000, tổng 500.000; thu ròng `500.000 - 500.000 = 0`. Không trả 750.000 cho người bệnh.

Để nghiệm thu ca này, BA cần đối chiếu cả trạng thái lịch, từng phân bổ, công suất khung TB-04 và hai giao dịch hoàn. Chỉ kiểm tra dòng chữ “đã hủy” là chưa đủ.

### 8.4. Bộ tiêu chí nghiệm thu và lý do thiết kế

Đầu ra mẫu là bộ quy tắc dưới đây, dùng cùng bảng phân bổ, bảng tài chính và diễn tiến ở trên. Mỗi dòng phải có bằng chứng riêng trong dữ liệu giả lập; không lấy thông báo thành công làm bằng chứng thay cho tất cả các sổ.

| Mã | Given — dữ kiện đã có | When — sự kiện | Then — kết quả kiểm chứng được |
|---|---|---|---|
| AC-01 | Người bệnh có quyền hủy AP-C01 v6; trạng thái có thẩm quyền vẫn chưa tiếp nhận | CQ-C01 được chấp nhận sau kiểm tra xung đột tại thời điểm chốt | Ghi CD-C01 gắn AP-C01 v6 và căn cứ quyền; phạm vi chỉ AL-C01, AL-C02, AL-C03; tham chiếu duy nhất FR-C01 |
| AC-02 | CD-C01 đã ghi; AL-C01, AL-C02 đã được xác nhận nhả, AL-C03 chưa có phản hồi | Người dùng xem tiến độ | Lịch hiển thị đã hủy, AL-C03 còn chờ; TB-04 chưa được tính thêm chỗ khả dụng; không tuyên bố nhả xong |
| AC-03 | AL-C03 vẫn đúng chủ AP-C01, lần sở hữu 1 và đủ điều kiện chuyển trạng thái | Phản hồi nhả hợp lệ được áp dụng, rồi tác vụ được gửi lại | AL-C03 chỉ chuyển đã nhả một lần; TB-04 còn 1 đơn vị; AL-X01 vẫn giữ 1; lần gửi lại không tăng công suất |
| AC-04 | CQ-C01/CD-C01 đã có kết quả | Gửi lại cùng CQ-C01 và nội dung | Trả quyết định cũ; không tạo FR-C01 thứ hai, không tạo thêm hiệu ứng hoàn tiền |
| AC-05 | Chính sách ca chính đưa nghĩa vụ về 0; chỉ RC-NB01 và RC-DN01 đã nhận tiền | Tài chính đối chiếu, duyệt rồi nhận xác nhận hoàn | Trước xác nhận chỉ ghi chờ hoàn; sau xác nhận ghi 300.000 cho người bệnh và 200.000 cho doanh nghiệp; khoản bảo hiểm 250.000 bị hủy dự kiến thu, không có giao dịch hoàn |
| AC-06 | Nhánh độc lập: quầy đã tiếp nhận và nâng phiên bản trước lúc CQ-C01 được chốt | Cổng gửi hủy dựa trên v6 | Không áp AC-01 để nhả toàn bộ; ghi xung đột và chuyển đối chiếu sau tiếp nhận theo mục 9.1 |
| AC-07 | Nhánh độc lập: CD-C01 được chốt trước khi quầy ghi tiếp nhận | Quầy cố tiếp nhận theo trạng thái cũ | Phát hiện lịch đã hủy; không tiếp nhận bình thường từ ảnh chụp cũ; chuyển ngoại lệ được phân quyền và giữ lịch sử quyết định |

Các điểm phân tích thiết kế:

1. **Quyết định bất biến, phạm vi tường minh:** CD-C01 giữ đích, phiên bản và ba phân bổ thay vì tra lại theo người bệnh. Nhờ vậy tác vụ gửi lại không vô tình nhả lịch mới hoặc AL-X01.
2. **Chấp nhận hủy khác hoàn tất nhả:** AC-02 giữ được trạng thái chờ của AL-C03. Thiết kế này không bán thêm năng lực trước khi tài nguyên xác nhận và vẫn cho phép theo dõi lỗi từng phần.
3. **Chống lặp ở cả yêu cầu lẫn phân bổ:** CQ-C01 ngăn sinh lại quyết định cùng yêu cầu; điều kiện chuyển từng phân bổ ngăn hai yêu cầu khác mã cùng nhả một lượng. Chỉ chống bấm hai lần ở giao diện không bảo vệ được tác vụ nền.
4. **Phân xử hủy/tiếp nhận trước tác động không đảo ngược:** AC-06 và AC-07 là hai thứ tự độc lập, không cộng dồn. Bên thua phải đọc quyết định hiện hành; không xóa dữ liệu bên thắng để hợp thức hóa yêu cầu cũ.
5. **Tài chính theo bên và bằng chứng thực nhận:** FR-C01 tham chiếu RC-NB01, RC-DN01 để phân biệt 500.000 đã nhận với 250.000 dự kiến. Nhờ đó không hoàn vượt tiền đã thu, không trả cả phần doanh nghiệp cho người bệnh và không ghi đã hoàn khi mới duyệt.

## 9. Các nhánh ngoại lệ cần giữ nguyên ý nghĩa nghiệp vụ

### 9.1. Tiếp nhận xảy ra trước khi quyết định hủy được chốt

Dùng lại dữ kiện ban đầu của ca AP-C01 nhưng **không cộng dồn với kết quả ca chính**. Trước lúc quyết định CD-C01 được ghi, quầy đã ghi nhận tiếp nhận và nâng phiên bản lịch. Yêu cầu dùng v6 phải dừng nhánh trực tiếp, đối chiếu lại và chuyển xử lý sau tiếp nhận; không nhả ba phân bổ theo ảnh chụp cũ.

Giả sử phương án vận hành được duyệt xác nhận một phần đã hoàn tất và được ghi nhận phí giả lập **150.000 đồng**, phần còn lại **600.000 đồng** chưa phát sinh được hủy. Quy tắc phân bổ đã duyệt cho nhánh độc lập này giao toàn bộ 150.000 cho người bệnh; không tính phí cho doanh nghiệp/bảo hiểm. Khi đó:

| Bên | Đã nhận ban đầu | Nghĩa vụ còn lại sau đối chiếu | Đề xuất hoàn | Khoản dự kiến thu bị hủy |
|---|---:|---:|---:|---:|
| Người bệnh | 300.000 | 150.000 | 150.000 | 0 |
| Doanh nghiệp | 200.000 | 0 | 200.000 | 0 |
| Bảo hiểm giả lập | 0 | 0 | 0 | 250.000 |
| **Tổng** | **500.000** | **150.000** | **350.000** | **250.000** |

Sau khi hoàn 350.000 được xác nhận, tiền thu ròng là 150.000, khớp nghĩa vụ còn lại. Đây là cách kiểm tra số học của **một chính sách giả lập đã cho**, không phải khuyến nghị cơ sở được giữ khoản phí nào ngoài thực tế. Nếu chưa có quyết định phí hợp lệ, phải giữ hồ sơ ở trạng thái chờ đối chiếu thay vì tự chọn quy tắc này.

Tương tự, phần tài nguyên đã dùng được giữ lịch sử; phần đang dùng không bị mở trống bởi thao tác trên cổng. Chỉ đoạn tương lai được điều phối xác nhận không còn cần mới được nhả. Quyết định tài chính không thay thế xác nhận sẵn sàng của tài nguyên.

### 9.2. Sự kiện lịch cũ đến sau khi đã đổi lịch

Ca độc lập có `AP-OLD` đã kết thúc do đổi lịch, `AP-NEW` đang hiệu lực. Tác vụ cũ đích AP-OLD đến muộn sau khi tài nguyên đã có chủ AP-NEW.

Kết quả đúng: ghi nhận tác vụ cũ đã được xử lý hoặc không còn khớp điều kiện; không nhả phân bổ của AP-NEW. Dù AP-OLD và AP-NEW cùng người bệnh, việc nhả dựa trên chủ sở hữu/lần sở hữu của từng phân bổ, không dựa trên người bệnh hay khung giờ giống nhau.

### 9.3. Có dịch vụ đã thu tiền hoặc kết quả đã tồn tại

Ghi nhận yêu cầu hủy không làm biến mất giao dịch đã thu hay chứng minh mọi dịch vụ chưa thực hiện. Cần đối chiếu từng dòng, trạng thái công việc và tài chính. Dịch vụ được chấp thuận hủy đi theo luồng hủy dịch vụ và điều chỉnh khoản phải thu/hoàn tương ứng; dịch vụ đã phát sinh giữ lịch sử. Kết quả có sai sót đi theo luồng điều chỉnh có nguồn gốc và phiên bản, không bị xóa để làm lịch “sạch”.

### 9.4. Lỗi kết nối tạo kết quả không chắc chắn

Nếu màn hình hết thời gian chờ sau khi người bệnh xác nhận, không tự tạo một yêu cầu hủy mới bằng mã khác. Tra lại theo mã yêu cầu hoặc quyết định đã lưu. Nếu chưa xác định được đã chấp nhận hay chưa, hiển thị đang kiểm tra; giữ tài nguyên chưa có bằng chứng nhả và chuyển đối chiếu. Lỗi thông báo cũng không phải bằng chứng quyết định hủy thất bại.

## 10. Các tình huống kiểm chứng thiết kế

Những tình huống sau giúp kiểm tra yêu cầu nghiệp vụ, không phải hướng dẫn chạy thử trên dữ liệu người bệnh thật.

| Tình huống đầu vào | Kết quả cần quan sát |
|---|---|
| Người chỉ biết mã hồ sơ gọi hủy | Không tiết lộ lịch hoặc thay đổi tài nguyên trước khi xác minh quyền |
| Người đại diện có quyền xem nhưng không có quyền thay đổi | Không cho hủy chỉ vì xem được lịch |
| CQ-C01 gửi lại cùng nội dung | Trả quyết định cũ; số phân bổ đã nhả và số hồ sơ tài chính không tăng |
| CQ-C01 được dùng cho mã lịch khác | Báo xung đột mã yêu cầu, không tác động lịch nào mới |
| Hai yêu cầu hợp lệ khác mã cùng hủy AP-C01 | Mỗi phân bổ chỉ chuyển từ đang giữ sang đã nhả một lần |
| Quầy tiếp nhận thắng trước lệnh hủy | Yêu cầu hủy theo phiên bản cũ không nhả tài nguyên; chuyển đối chiếu |
| Một tác vụ nhả thiết bị chậm | Lịch có thể đã hủy nhưng tài nguyên còn chờ; không công bố chỗ trống sớm |
| Hủy một chỗ của khung sức chứa 2 đang kín | Chỉ tăng phần còn trống thêm 1; chỗ của lịch khác giữ nguyên |
| Có khoảng chặn bảo trì cùng khung | Nhả phân bổ lịch không xóa khoảng chặn; không mặc nhiên nhận lịch mới |
| Sự kiện AP-OLD đến sau khi có AP-NEW | AP-NEW và chủ sở hữu hiện hành không đổi |
| Mới duyệt hoàn, chưa có phản hồi thanh toán | Hiển thị chờ hoàn; không ghi nhận đã trả tiền |
| Bảo hiểm mới là khoản dự kiến, chưa nhận tiền | Điều chỉnh nghĩa vụ/khoản dự kiến theo quyết định; không phát sinh hoàn tiền chưa từng nhận |

## Lỗi thường gặp và cách sửa

### “Hủy là đặt tất cả tài nguyên về rảnh”

Sai ở chỗ tài nguyên có thể dùng chung, có chủ mới hoặc đang bị chặn độc lập; hậu quả là công bố thừa năng lực và nhận lịch trùng. Sửa thành: đánh giá và kết thúc từng phân bổ đúng chủ; sau đó tính lại khả dụng từ trạng thái thực tế. Ví dụ, nhả một chỗ của TB-04 đang kín hai chỗ chỉ tạo một chỗ trống, không phải hai.

### “Đã hủy lịch thì xóa luôn lượt, chỉ định và kết quả”

Sai vì làm mất bằng chứng công việc đã phát sinh và có thể phá truy vết tài chính. Sửa thành: giữ đối tượng và lịch sử, ghi rõ trạng thái/luồng xử lý liên quan; chỉ nghiệp vụ được quyền mới thay đổi đối tượng đó.

### “Người hủy là người nhận hoàn”

Sai vì người đại diện, doanh nghiệp hoặc bên thanh toán có vai trò khác nhau; hậu quả là trả sai người dù tổng tiền có thể đúng. Sửa thành: tách quyền thay đổi lịch khỏi quyền phê duyệt hoàn; đối chiếu từng giao dịch và bên đã trả trước khi đề xuất hoàn. Với AP-C01, 200.000 của doanh nghiệp không nhập vào khoản hoàn 300.000 cho người bệnh.

### “Kiểm tra chưa tiếp nhận một lần ở đầu là đủ”

Sai khi quầy và cổng cập nhật đồng thời; hậu quả là nhả tài nguyên mà lượt vừa tiếp nhận đang sử dụng. Sửa thành: chốt bằng dữ liệu hiện hành và cơ chế phát hiện xung đột tại thời điểm chấp nhận; nếu thiếu xác nhận liên hệ thống thì chuyển trạng thái chờ, không đoán.

### “Bỏ qua sự kiện cũ bằng cách tìm lịch mới nhất”

Sai vì sẽ nhả nhầm lịch thay thế. Sửa thành: sự kiện luôn giữ đích lịch, danh sách phân bổ và phiên bản/lần sở hữu ban đầu; không mở rộng phạm vi bằng truy vấn theo người bệnh.

### “Gửi lệnh hoàn là đã hoàn”

Sai vì có thể bị từ chối, đang chờ hoặc đã hoàn ở kênh khác. Sửa thành: tách đề xuất, duyệt, thực hiện và xác nhận; đối chiếu phản hồi theo giao dịch gốc và chống lặp độc lập với tác vụ hủy lịch.

## Câu hỏi BA cần chốt với cơ sở trước khi triển khai

1. Những trạng thái nào cho phép tự hủy, trạng thái nào cần nhân viên/điều phối? Mốc chuyển nhánh trước và sau tiếp nhận được ghi ở hệ thống nào?
2. Người đại diện có quyền gì, trong khoảng hiệu lực nào? Kênh nào được dùng để xác minh và gửi kết quả?
3. Lịch hẹn giữ từng loại tài nguyên ở cấp khung, phân đoạn hay số chỗ? Có phân bổ dùng chung và khoảng chặn độc lập không?
4. Khi đổi lịch, hệ thống tạo phân bổ mới hay chuyển giao? Làm sao phát hiện sự kiện cũ không còn quyền sở hữu?
5. Khi hủy và tiếp nhận cùng diễn ra, bên nào nắm quyết định có thẩm quyền và bên thua được báo ra sao?
6. Nếu hủy đã chấp nhận nhưng chưa nhả đủ tài nguyên, ai đối chiếu, thời điểm nào cần can thiệp và người bệnh thấy thông tin gì?
7. Điều kiện hủy từng dòng dịch vụ và cách điều chỉnh khoản phải thu là gì? Chứng từ nào cần liên kết và ai duyệt?
8. Khoản nào thực nhận từ người bệnh, tổ chức, bảo hiểm; khoản nào chỉ dự kiến? Ai được xác nhận số có thể hoàn và đúng bên nhận?
9. Có trường hợp kết quả, đơn cấp phát hoặc giao dịch viện phí liên quan không? Luồng nào xử lý chúng mà không xóa lịch sử?
10. Bằng chứng nào đủ để nói “đã hủy”, “đã giải phóng”, “đã hoàn”? Các trạng thái chưa xong có được nhìn thấy riêng không?

Không cần câu trả lời giống nhau giữa các cơ sở. Điều quan trọng là quy tắc đã được quyết định rõ, có chủ thể chịu trách nhiệm và kiểm chứng được bằng dữ liệu giả lập trước khi vận hành thật.

## Bài thực hành

Các bài độc lập, không cộng dồn số lượng hoặc tiền giữa các bài và không dùng dữ liệu người bệnh thật. Mọi khoản tiền là đồng Việt Nam giả lập; chỉ dùng chính sách đã nêu trong từng đề.

### Bài 1. Nhả đặt chỗ và tính lại năng lực

**Đầu vào:** AP-P31 ở BOOKED v2, chưa tiếp nhận, người yêu cầu đã xác minh đủ quyền. CQ-P31 được chấp nhận thành CD-P31; AL-P31 giữ độc quyền phòng P-31 và AL-T31 giữ 1 đơn vị khung T-31. Khung T-31 có sức chứa 3, đang giữ đủ 3 gồm 1 của AP-P31 và 2 của lịch khác. Không có khoảng chặn độc lập. Phòng xác nhận nhả trước, tác vụ T-31 chưa có phản hồi; sau đó T-31 xác nhận và cùng tác vụ được gửi lại một lần.

**Yêu cầu đầu ra:** Lập bảng ba mốc: phòng đã nhả/T-31 chờ, T-31 đã xác nhận, gửi lại. Với mỗi mốc, ghi trạng thái hai phân bổ, số chỗ T-31 được công bố còn khả dụng và bằng chứng cần dùng; xác định phần không được tác động.

### Bài 2. Phân xử hai thứ tự hủy và tiếp nhận

**Đầu vào:** AP-T42 ở BOOKED v3, đang giữ phòng AL-R42. Người hủy đủ quyền; quầy và cổng cùng đọc v3. Xét riêng hai nhánh: A, quầy chốt tiếp nhận thành v4 trước khi lệnh hủy chốt; B, quyết định hủy hợp lệ được chốt trước khi quầy ghi tiếp nhận. Quy tắc giả lập: sau tiếp nhận phải chuyển điều phối; quầy không được tiếp nhận bình thường một lịch đã hủy. Chưa có dữ kiện về phần việc đã dùng hoặc quyết định phí.

**Yêu cầu đầu ra:** Viết bảng hai dòng gồm bên thắng, phản hồi cho bên thua, điều kiện xử lý AL-R42 và trạng thái đối chiếu tài chính. Liệt kê ít nhất bốn dữ kiện cần lưu để giải thích thứ tự quyết định; không tự đặt phí hay tự mở lại lịch.

### Bài 3. Đối chiếu hoàn một phần đã xác nhận

**Đầu vào:** AP-M53 đã hủy hợp lệ trước tiếp nhận, chưa có dịch vụ phát sinh; chính sách riêng của bài đưa nghĩa vụ 900.000 về 0. Trước hủy: người bệnh chịu 350.000 và đã trả đủ qua RC-NB53; doanh nghiệp chịu 250.000 và đã trả đủ qua RC-DN53; bảo hiểm dự kiến chịu 300.000 nhưng chưa trả. Không có hoàn trước đó. Tại mốc báo cáo, hoàn 350.000 của RC-NB53 đã xác nhận; hoàn 250.000 của RC-DN53 mới được duyệt, chưa có xác nhận. Khoản dự kiến thu bảo hiểm đã được hủy.

**Yêu cầu đầu ra:** Lập bảng theo từng bên gồm đã nhận, nghĩa vụ sau điều chỉnh, đã hoàn xác nhận và còn chờ hoàn. Tính thu ròng tại mốc báo cáo và sau khi khoản doanh nghiệp hoàn thành; viết một câu thông báo trạng thái cho doanh nghiệp không chứa dữ liệu thanh toán của người bệnh.

### Bài 4. Thiết kế nghiệm thu chống nhả nhầm lịch thay thế

**Đầu vào:** AP-OLD64 đã được đổi sang AP-NEW64. Phân bổ AL-64 từng thuộc AP-OLD64, lần sở hữu 1; nay đã chuyển hợp lệ sang AP-NEW64, lần sở hữu 2, trạng thái RESERVED. Tác vụ cũ REL-64 đến muộn, mang quyết định CD-OLD64 và điều kiện chủ AP-OLD64/lần 1. Người đại diện hiện tại chỉ có quyền xem AP-NEW64, không có quyền thay đổi. Không có dữ kiện thanh toán hoặc dịch vụ đã phát sinh.

**Yêu cầu đầu ra:** Viết bốn tiêu chí Given–When–Then cho: tác vụ cũ, gửi lại tác vụ cũ, người đại diện yêu cầu hủy lịch mới, và người có quyền thực sự muốn hủy lịch mới. Mỗi tiêu chí nêu kết quả tài nguyên và bằng chứng quyền/phiên bản cần kiểm tra; chỉ ra thông tin tài chính còn thiếu thay vì kết luận sẽ hoàn tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Mốc | AL-P31 | AL-T31 | T-31 còn khả dụng được công bố | Bằng chứng |
|---|---|---|---:|---|
| Phòng xác nhận, T-31 chờ | Đã nhả | Chờ nhả | 0 | Phản hồi phòng gắn CD-P31; chưa có xác nhận áp dụng cho T-31 |
| T-31 xác nhận nhả | Đã nhả | Đã nhả | 1 | Phản hồi đúng AL-T31/chủ/lần sở hữu; số giữ còn 2 |
| Gửi lại tác vụ T-31 | Đã nhả | Đã nhả, không chuyển lần nữa | 1 | Kết quả cũ và trạng thái đã áp dụng cùng quyết định |

Không tác động 2 đơn vị của lịch khác. Vì không có khoảng chặn khác, phòng đã nhả có thể được tính lại khả dụng theo lịch phòng; việc đó không thay thế xác nhận riêng của T-31. Số chỗ T-31 không tăng khi chỉ mới gửi lệnh hoặc nhận lại thông điệp.

**Bài 2.**

| Nhánh | Bên thắng và phản hồi cho bên thua | AL-R42 | Tài chính |
|---|---|---|---|
| A | Tiếp nhận v4 thắng; cổng nhận xung đột với v3 và chuyển điều phối | Không nhả theo lệnh cũ; xác định phần đang dùng/tương lai trước quyết định từng phần | Chờ dữ kiện dịch vụ, giao dịch, bên trả và quyết định phí; chưa kết luận số hoàn |
| B | Hủy thắng; quầy phát hiện đã hủy, chuyển ngoại lệ được phân quyền | Chỉ nhả nếu đúng chủ, phiên bản, phạm vi và chưa dùng; phải chờ phản hồi trước khi công bố trống | Tách hồ sơ đối chiếu; chưa đủ dữ kiện để kết luận có khoản hoàn |

Lưu ít nhất: mã yêu cầu/quyết định, đích AP-T42 và phiên bản đọc, phiên bản/trạng thái được chấp nhận, thời điểm chốt có thẩm quyền, chủ thể/quyền thao tác, phân bổ và phản hồi của từng bên. Thời điểm bấm trên thiết bị không đủ chứng minh bên thắng; cần căn cứ thứ tự chốt tại nguồn trạng thái có thẩm quyền.

**Bài 3.**

| Bên | Đã nhận | Nghĩa vụ sau điều chỉnh | Đã hoàn xác nhận | Còn chờ hoàn |
|---|---:|---:|---:|---:|
| Người bệnh | 350.000 | 0 | 350.000 | 0 |
| Doanh nghiệp | 250.000 | 0 | 0 | 250.000 |
| Bảo hiểm giả lập | 0 | 0 | 0 | 0 |
| Tổng | 600.000 | 0 | 350.000 | 250.000 |

Thu ròng hiện tại là `600.000 - 350.000 = 250.000`, đi kèm nghĩa vụ hoàn chờ 250.000 chứ không phải doanh thu được giữ. Sau khi hoàn doanh nghiệp xác nhận, thu ròng bằng 0. Khoản dự kiến thu 300.000 chỉ được hủy, không hoàn vì chưa nhận. Thông báo tới kênh doanh nghiệp đã xác minh: “Lịch AP-M53 đã hủy; khoản hoàn 250.000 đồng thuộc giao dịch RC-DN53 của quý doanh nghiệp đã được duyệt, đang chờ xác nhận hoàn tiền.” Không đưa số đã trả hoặc đã hoàn của người bệnh vào thông báo này.

**Bài 4.**

| Tiêu chí | Given | When | Then |
|---|---|---|---|
| 1 | AL-64 thuộc AP-NEW64/lần 2; REL-64 mang AP-OLD64/lần 1 | Áp dụng tác vụ cũ | Điều kiện sở hữu không khớp; AL-64 vẫn RESERVED cho AP-NEW64; ghi kết quả không tác động và các giá trị đối chiếu |
| 2 | REL-64 đã ghi kết quả không tác động | Gửi lại cùng tác vụ | Trả/ghi nhận kết quả cũ, không nhả, không tăng chỗ trống; giữ tham chiếu quyết định và lần sở hữu |
| 3 | Đại diện chỉ có quyền xem | Đại diện yêu cầu hủy AP-NEW64 | Không chấp nhận thay đổi; AL-64 không đổi; ghi căn cứ thiếu quyền, không tiết lộ thêm dữ liệu |
| 4 | Chủ thể đã được xác minh có quyền thay đổi lịch mới | Xác nhận yêu cầu riêng cho AP-NEW64 và phiên bản hiện hành | Kiểm tra lại tiếp nhận, quyền, phiên bản và phạm vi phân bổ trước khi chốt; chỉ nhả AL-64 có điều kiện sau quyết định mới, không tái dùng quyền của CD-OLD64 |

Đề thiếu nghĩa vụ phí đã duyệt, giao dịch thực nhận, bên trả, hoàn/tranh chấp trước và trạng thái công việc; vì thế không thể hứa hoàn tiền. Việc cùng một người bệnh hay cùng một tài nguyên không làm quyết định cũ có quyền tác động chủ mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sự tồn tại của mã lượt chưa đủ để chọn nhánh “sau tiếp nhận”?
2. `cancelled`, `noshow` và `entered-in-error` khác nhau ở ý nghĩa nào đối với lịch hẹn?
3. Nếu đổi mã yêu cầu hủy ở mỗi lần thử lại, chỉ chống lặp theo mã yêu cầu có bảo đảm nhả đúng một lần không? Vì sao?
4. Điều gì xảy ra nếu chỉ kiểm tra phiên bản lịch trong khi trạng thái tiếp nhận do hệ thống khác quản lý?
5. Vì sao tài nguyên có thể chưa nhận lịch mới dù phân bổ của lịch bị hủy đã được nhả?
6. Vì sao quyền hủy lịch, quyền duyệt hoàn và quyền nhận hoàn phải được kiểm tra riêng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lượt có thể mới ở kế hoạch. Cần kiểm tra tiếp nhận thực tế và trạng thái công việc tại nguồn có thẩm quyền, vì suy từ mã lượt có thể chặn sai nhánh hoặc nhả sai tài nguyên.
2. `cancelled` biểu thị lịch bị hủy; `noshow` biểu thị người tham gia không đến; `entered-in-error` biểu thị bản ghi vốn không nên thuộc hồ sơ đó. Không đổi mã tùy ý để bỏ qua quy trình hoặc xóa lịch sử.
3. Không. Hai mã khác nhau có thể vượt kiểm tra chống lặp cấp yêu cầu; phải có điều kiện chuyển trạng thái từng phân bổ và bảo vệ hiệu ứng tài chính để cùng một phần năng lực không bị trả hai lần.
4. Có thể bỏ sót một tiếp nhận đã được chốt mà phiên bản lịch chưa phản ánh. Cần phối hợp hoặc xác nhận lại với hệ thống nắm tiếp nhận; nếu chưa xác định được thì chờ đối chiếu, không báo hủy/nhả xong.
5. Còn có thể có phân bổ của lịch khác, khoảng bảo trì hoặc điều kiện sẵn sàng chưa hoàn thành. Khả dụng được tính lại từ toàn bộ ràng buộc hiện hành, không từ riêng cờ nhả của một lịch.
6. Ba quyền thuộc ba tác động khác nhau. Người đại diện có thể được phép đổi lịch nhưng không được duyệt chi; bên đã trả có thể là doanh nghiệp chứ không phải người hủy. Kiểm tra riêng giúp tránh thay đổi trái quyền và trả sai bên.

</details>

## Checklist trước khi xuất bản

- [ ] Yêu cầu chỉ rõ mã lịch, phiên bản, cơ sở, thời gian/múi giờ và phạm vi hủy; không chọn “lịch mới nhất”.
- [ ] Xác minh chủ thể và quyền thay đổi còn hiệu lực; quyền xem hoặc thanh toán không tự được coi là quyền hủy.
- [ ] Bảng quyết định phân biệt trước tiếp nhận, sau tiếp nhận và chưa xác định được trạng thái có thẩm quyền.
- [ ] Kiểm chứng cả hai thứ tự hủy thắng/tiếp nhận thắng, kể cả khi trạng thái nằm ở hai hệ thống.
- [ ] Mỗi phân bổ nhả đều khớp chủ, lần sở hữu, phiên bản, số lượng, đoạn thời gian và phạm vi quyết định.
- [ ] Gửi lại cùng yêu cầu hoặc hai yêu cầu khác mã không làm tăng năng lực hay tạo hoàn tiền hai lần.
- [ ] Tài nguyên chưa phản hồi vẫn được theo dõi chờ; tính lại công suất không xóa phân bổ lịch khác hoặc khoảng chặn độc lập.
- [ ] Sự kiện AP-OLD không tác động AP-NEW; hồ sơ, lượt, chỉ định và kết quả đã có giữ được nguồn gốc và lịch sử.
- [ ] Bảng tài chính tách nghĩa vụ, thực nhận, khoản dự kiến thu, đã hoàn xác nhận và còn chờ theo từng bên trả.
- [ ] Tổng hoàn không vượt số thực nhận còn có thể hoàn; ví dụ AP-C01 hoàn 300.000 cho người bệnh và 200.000 cho doanh nghiệp, không hoàn 250.000 chưa nhận của bảo hiểm.
- [ ] Thông báo không gộp đã nhận yêu cầu, đã hủy, đã nhả và đã hoàn; nội dung gửi từng bên đúng quyền và tối thiểu cần thiết.
- [ ] Toàn bộ mã và chính sách được ghi rõ là giả lập; không suy diễn thành quy định phí, quyền lợi bảo hiểm hoặc hướng dẫn chẩn đoán/điều trị.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở để đối chiếu thuật ngữ và mô hình đặt hẹn; chúng không quy định phí hủy hay chính sách hoàn tiền trong các ca giả lập:

- [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): tham khảo ranh giới lịch hẹn với lượt và đối tượng liên quan.
- [HL7 FHIR R4 — AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html): phân biệt mã trạng thái hủy, vắng hẹn, nhập nhầm và hoàn tất giai đoạn hẹn.
- [HL7 FHIR R4 — Slot](https://hl7.org/fhir/R4/slot.html): tham khảo khung thời gian và khả năng nhiều lịch cùng phân bổ.

Cơ chế phân bổ, lần sở hữu, chống lặp, phối hợp trạng thái và bảng phân quyền trong bài là thiết kế minh họa. Khi tích hợp FHIR phải chọn đúng phiên bản/profile và thống nhất ánh xạ; khi quyết định chính sách vận hành hoặc tài chính phải dùng quy định thực tế đã được phê duyệt, không lấy số liệu học tập làm chính sách thật.
