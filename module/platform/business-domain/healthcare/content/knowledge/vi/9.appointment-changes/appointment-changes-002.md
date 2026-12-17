# Đổi phòng hoặc nhân sự phục vụ khi lịch đã xác nhận

> **Trọng tâm:** Lịch đã xác nhận là một cam kết dịch vụ, không chỉ là một ô thời gian. **Nguyên tắc cốt lõi:** Phân biệt thay phân công nội bộ với thay cam kết đã thông báo; chỉ áp dụng phương án qua đủ cổng nguồn lực và chấp thuận, đồng thời giữ khớp lịch, quyền truy cập, thông báo, tiền và lịch sử thay đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại được một yêu cầu đổi nguồn lực là thay nội bộ, thay cam kết cần chấp thuận hay chưa đủ dữ liệu để quyết định; nêu rõ trường cam kết bị ảnh hưởng.
- Lập được điều kiện chọn phòng và nhân sự thay thế gồm hiệu lực phân công, địa điểm, dịch vụ, khả năng đáp ứng yêu cầu đã ghi nhận, công suất và xung đột thời gian.
- Mô tả luồng giữ chỗ, chấp thuận, cập nhật có kiểm soát phiên bản, thông báo và phục hồi khi có lỗi mà không tạo hai lịch hiệu lực cho cùng một yêu cầu.
- Đối chiếu được số tiền dự kiến từng bên chịu, số đã thu, khoản cần thu thêm hoặc hoàn; không coi thay phân công là phát sinh dịch vụ mới.
- Chỉ ra bằng chứng nghiệm thu cho một ca đổi thành công, một ca ứng viên bị loại và một ca cần tái xác nhận nhưng người bệnh chưa đồng ý.

Bài thuộc chương **Thay đổi lịch** của module **BUSINESS_DOMAIN_HEALTHCARE**, tập trung vào vận hành cơ sở y tế. Kiến thức BA nền tảng đã có trong BUSINESS_ANALYSIS nên bài đi thẳng vào các quyết định nghiệp vụ của việc đổi phòng, đổi người phục vụ sau xác nhận. Mọi mã, thời điểm, số tiền và chính sách dưới đây đều là dữ liệu giả lập. Bài không xác định ai đủ năng lực hành nghề, không quy định bố trí nhân lực thật và không hướng dẫn chẩn đoán hoặc điều trị. Điều kiện chuyên môn thực tế phải do đơn vị có thẩm quyền xác lập; hệ thống điều phối chỉ kiểm tra cấu hình đã được phê duyệt, còn hiệu lực.

## 1. Đổi đối tượng nào, giữ đối tượng nào?

Một lịch có thể tham chiếu phòng và người tham gia, nhưng danh tính người bệnh, lần đặt hẹn và hoạt động thực tế là các đối tượng khác nhau.

| Đối tượng | Ý nghĩa trong thay đổi lịch | Ranh giới phải giữ |
|---|---|---|
| Hồ sơ người bệnh | Định danh người nhận dịch vụ, kênh liên hệ đã xác minh | Không tạo hồ sơ mới hoặc gộp hồ sơ chỉ vì đổi phòng/người |
| Lịch hẹn | Cam kết về thời gian, địa điểm, dịch vụ và các lựa chọn đã xác nhận | Giữ mã lịch; tăng phiên bản khi thay đổi theo chính sách giả lập trong bài |
| Phân công nguồn lực | Phòng, nhân sự theo vai trò, khoảng thời gian chiếm dụng | Lưu trước/sau; một phiên bản hiệu lực tại một thời điểm |
| Yêu cầu thay đổi | Lý do, người đề nghị, phương án, phê duyệt và chấp thuận | Có vòng đời riêng, kể cả khi bị từ chối hoặc hết hạn |
| Lượt khám/lượt phục vụ | Hoạt động thực tế sau tiếp nhận | Không mặc định tạo lại hoặc chuyển trạng thái khi chỉ sửa lịch |
| Chỉ định dịch vụ | Yêu cầu dịch vụ có chủ thể và thẩm quyền riêng | Không tự hủy, nhân bản hoặc thay người yêu cầu vì đổi người được phân công |
| Kết quả | Đầu ra có người tạo, người xác nhận, phiên bản và nguồn gốc | Không đổi tác giả hoặc sửa kết quả cũ theo phân công mới |
| Hồ sơ tài chính | Báo giá, tạm thu, nghĩa vụ từng bên, thanh toán và hoàn tiền | Không thu lần hai hay xóa lịch sử thu do đổi nguồn lực |

Trong FHIR R4, Appointment mô tả một cuộc hẹn có người tham gia; trạng thái của cuộc hẹn và trạng thái tham gia là các dữ liệu riêng. Đây là tham chiếu về mô hình trao đổi, không phải quy tắc cho phép thay bất kỳ người tham gia nào. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html).

Trong bài này, giữ cùng mã lịch là **quy ước của hệ thống giả lập**. Nếu một tích hợp thực tế bắt buộc hủy lịch cũ và tạo lịch thay thế thì BA phải yêu cầu quan hệ thay thế hai chiều, chỉ một lịch hiệu lực, chuyển tham chiếu tài chính có kiểm soát và không tạo lượt phục vụ trùng. Không xóa lịch cũ để che thay đổi.

## 2. Thay phân công nội bộ hay thay cam kết?

### 2.1. Lưu bản chụp cam kết trước khi quyết định

Khi xác nhận lịch, cần giữ bản chụp những gì đã được chấp thuận: dịch vụ, thời gian, cơ sở, người phục vụ cụ thể nếu có cam kết đích danh, điều kiện địa điểm đã hứa, giá và phân bổ dự kiến. Tách rõ:

- **Thuộc tính cam kết:** thay đổi có thể cần người bệnh hoặc người đại diện được phép chấp thuận lại.
- **Thuộc tính điều phối:** có thể thay nội bộ theo đúng chính sách đã công bố và phê duyệt.
- **Thông tin chỉ dẫn:** dù không phải cam kết lựa chọn, thay đổi vẫn có thể phải thông báo để người bệnh tìm đúng nơi.

Không có dữ liệu về cam kết không đồng nghĩa với không có cam kết. Nếu xác nhận cũ không lưu được người bệnh đã chọn dịch vụ theo nhóm hay theo người cụ thể, yêu cầu phải chuyển sang làm rõ, không tự xếp vào thay nội bộ.

### 2.2. Bảng quyết định

| Tình huống | Phân loại theo chính sách giả lập | Điều kiện trước khi có hiệu lực |
|---|---|---|
| Đổi phòng trong cùng cơ sở, giữ toàn bộ điều kiện đã hứa, không đổi giờ hay tiền; số phòng chỉ là chỉ dẫn | Thay nội bộ có thông báo | Phòng đủ điều kiện, nguồn lực còn lại tương thích, người có quyền xác nhận phân công |
| Đổi người trong nhóm vai trò đã được chấp thuận, không cam kết đích danh và chính sách cho phép thay nội bộ | Thay nội bộ có kiểm soát | Vai trò và phân công tại đúng địa điểm còn hiệu lực, lịch trống, bàn giao và quyền truy cập phù hợp |
| Đổi người đã được cam kết đích danh | Thay cam kết | Có phương án đủ điều kiện và chấp thuận mới gắn đúng người, đúng phiên bản; im lặng không phải đồng ý |
| Đổi sang cơ sở khác, đổi giờ, mất điều kiện tiếp cận đã hứa hoặc làm tăng phần người bệnh chịu | Thay cam kết hoặc phương án không hợp lệ | Đánh giá lại từng điều kiện; yêu cầu không được phép bỏ qua thì phải loại phương án, không chỉ xin đồng ý chung |
| Chưa rõ quy tắc thay thế, hiệu lực phân công hoặc điều kiện chi trả | Chưa đủ điều kiện | Tạm dừng xác nhận phương án; chuyển người có thẩm quyền làm rõ |
| Đã tiếp nhận hoặc hoạt động thực tế đã bắt đầu | Ngoài luồng đổi phân công trước tiếp nhận của bài | Chuyển quy trình bàn giao đang phục vụ; không sửa lịch rồi coi như đã bàn giao xong |

**Đủ điều kiện trong hệ thống không có nghĩa là đương nhiên được thay.** Điều kiện nguồn lực và điều kiện chấp thuận là hai cổng độc lập. Một người có cấu hình vai trò phù hợp vẫn có thể không thay được người đã cam kết đích danh. Ngược lại, người bệnh đồng ý cũng không làm cho một nguồn lực bị khóa hoặc hết hiệu lực trở nên hợp lệ.

## 3. Kiểm tra nguồn lực thay thế theo cấu hình

BA không tự định nghĩa tiêu chuẩn nhân lực thực tế. BA xác định dữ liệu và bằng chứng để hệ thống kiểm tra các quy tắc đã được chủ sở hữu nghiệp vụ phê duyệt.

| Nhóm kiểm tra | Phòng thay thế | Nhân sự thay thế |
|---|---|---|
| Hiệu lực | Phòng đang được phép sử dụng, không bị khóa trong khoảng cần dùng | Phân công vai trò còn hiệu lực trong toàn bộ khoảng phục vụ |
| Phạm vi | Được cấu hình cho dịch vụ tại cơ sở đó | Được phân công đúng vai trò, dịch vụ và địa điểm; có mặt trong lịch làm việc đã duyệt |
| Yêu cầu đã ghi nhận | Đáp ứng thuộc tính địa điểm cần giữ, như lối tiếp cận đã được xác nhận | Đáp ứng thuộc tính phục vụ đã được cấu hình cho yêu cầu; điểm chưa rõ phải chuyển người có thẩm quyền |
| Công suất | Sức chứa, thiết bị phụ thuộc và thời gian chuẩn bị theo cấu hình | Không vượt số lịch song song được phép trong cấu hình |
| Thời gian | Trống cả khoảng sử dụng và phần đệm đã cấu hình | Không trùng lịch, nghỉ hoặc thời gian di chuyển bắt buộc theo cấu hình |
| Tương thích | Người, phòng và dịch vụ có cùng phạm vi được phép | Không chọn một người trống ở cơ sở khác nhưng không kịp đáp ứng tại cơ sở này |
| Quyền dữ liệu | Bảng phòng chỉ cần thông tin điều phối tối thiểu | Có căn cứ phân quyền đúng nhiệm vụ, đúng thời điểm; không cấp toàn bộ hồ sơ vì được đưa vào danh sách ứng viên |

Một hồ sơ nhân sự có trạng thái hoạt động chưa chứng minh được có phân công vai trò đúng địa điểm và dịch vụ. PractitionerRole của FHIR R4 phân biệt vai trò theo tổ chức, địa điểm, dịch vụ và thời hạn; thông tin bằng cấp cũng không tự suy ra vai trò đang được phân công. [HL7 FHIR R4: PractitionerRole](https://hl7.org/fhir/R4/practitionerrole.html).

Tương tự, trống một lịch không đủ: hệ thống phải kiểm tra tất cả nguồn lực phụ thuộc. Schedule có thể gắn với nhiều tác nhân và việc đặt lịch có thể đòi hỏi đối chiếu nhiều lịch nguồn lực. [HL7 FHIR R4: Schedule](https://hl7.org/fhir/R4/schedule.html).

### Quy tắc thời gian giả lập

- Tất cả thời điểm nghiệp vụ trong ca dưới dùng múi giờ `Asia/Ho_Chi_Minh`, kèm độ lệch `+07:00` khi trao đổi.
- Khoảng chiếm dụng dùng dạng nửa mở `[bắt đầu, kết thúc)`: hai khoảng chỉ chạm điểm kết thúc không chồng lấn, nhưng phải cộng thời gian đệm trước khi so sánh.
- Phòng cần đệm 5 phút trước và sau; nhân sự trong ca không có đệm bổ sung. Đây là cấu hình bài tập, không phải khuyến nghị vận hành thực tế.
- Lịch phục vụ 09:00–09:30 chiếm phòng `[08:55, 09:35)` và nhân sự `[09:00, 09:30)`.
- Công suất mỗi nguồn lực trong ca là 1, không cho đặt vượt công suất. Không suy ra quy tắc này áp dụng cho mọi dịch vụ của cơ sở.

Slot trong FHIR R4 có thể trống, bận, bận tạm thời hoặc không sẵn sàng; một số hệ thống có thể cho nhiều phân bổ trên một slot. Vì vậy BA cần ghi rõ chính sách công suất, không đồng nhất một slot với một chỗ duy nhất trong mọi trường hợp. [HL7 FHIR R4: Slot](https://hl7.org/fhir/R4/slot.html).

## 4. Luồng thay đổi có kiểm soát

Các trạng thái `DRAFT`, `WAITING_CONSENT`, `READY`, `APPLIED`, `EXPIRED`, `REJECTED`, `FAILED` dưới đây thuộc **yêu cầu thay đổi nội bộ**, không phải mã trạng thái chuẩn của FHIR Appointment.

```mermaid
flowchart TD
    A[Nhận lý do và phiên bản lịch hiện tại] --> B{Còn trong luồng trước tiếp nhận?}
    B -->|Không| X[Chuyển quy trình bàn giao đang phục vụ]
    B -->|Có| C[Đọc cam kết và cấu hình còn hiệu lực]
    C --> D[Đánh giá ứng viên và toàn bộ lịch phụ thuộc]
    D --> E{Đủ điều kiện?}
    E -->|Không| Y[Loại phương án hoặc chuyển xử lý ngoại lệ]
    E -->|Có| F{Thay cam kết?}
    F -->|Có| G[Chờ chấp thuận đúng phương án và phiên bản]
    G --> H{Đồng ý và còn hạn?}
    H -->|Không| Z[Không áp dụng phương án; xử lý tiếp lịch bị ảnh hưởng]
    H -->|Có| I[Kiểm tra lại quyền, phiên bản, nguồn lực, tiền]
    F -->|Không| I
    I --> J{Vẫn hợp lệ và giữ được nguồn lực mới?}
    J -->|Không| Y
    J -->|Có| K[Ghi phân công mới và xử lý phân công cũ nhất quán]
    K --> L[Cập nhật điểm nhận việc và gửi thông báo]
    L --> M[Đối soát lịch, quyền, tiền, lịch sử và giao nhận]
```

### 4.1. Tiếp nhận và đánh giá ảnh hưởng

1. Tạo mã yêu cầu thay đổi; ghi người đề nghị, lý do nghiệp vụ và thời điểm phát hiện. Dùng lý do như `ROOM_UNAVAILABLE` hoặc `RESOURCE_UNAVAILABLE`; không đưa thông tin sức khỏe riêng của nhân sự vào thông báo người bệnh.
2. Đọc phiên bản lịch và trạng thái tiếp nhận mới nhất. Kiểm tra yêu cầu hủy/đổi khác đang chạy. Nếu lịch đã hủy hoặc hoàn tất thì không áp dụng luồng này.
3. Đánh dấu rủi ro phục vụ nếu nguồn lực cũ không còn dùng được. Lập danh sách bị ảnh hưởng từ phân công hiệu lực, không sửa hàng loạt theo danh sách đã tải từ lâu.
4. So sánh phương án với bản cam kết. Xác định cần ai phê duyệt nội bộ, ai chấp thuận thay cam kết và cần đối chiếu tài chính hay quyền lợi chi trả nào.

Nếu phòng cũ đã khóa, không được nói rằng “giữ nguyên lịch cũ” đồng nghĩa vẫn có khả năng phục vụ. Có thể giữ bản xác nhận lịch sử trong lúc điều phối, nhưng màn hình phải thể hiện thiếu nguồn lực và người chịu trách nhiệm xử lý. Không đánh dấu người bệnh vắng mặt vì cơ sở chưa thu xếp được nguồn lực.

### 4.2. Giữ chỗ và xin chấp thuận

- Giữ chỗ tạm cho đúng yêu cầu thay đổi, có thời hạn và người sở hữu. Giữ chỗ không phải phân công đã xác nhận.
- Nếu cần chấp thuận, trình bày rõ cái gì thay đổi, cái gì giữ nguyên, ảnh hưởng địa điểm/thời gian/tiền và cách từ chối. Chấp thuận phải gắn mã phương án, phiên bản lịch và thời hạn hiệu lực.
- Không dùng đồng ý với phương án A để áp dụng phương án B. Khi đổi người hoặc đổi giá thêm lần nữa, phải đánh giá lại phạm vi chấp thuận.
- Khi giữ chỗ hết hạn, chỉ giải phóng phần giữ chỗ của chính yêu cầu đó. Nếu người bệnh phản hồi sau hạn, phải kiểm tra và giữ lại nguồn lực mới; không lấy chỗ đã được lịch khác sử dụng.
- Nếu từ chối và nguồn lực cũ vẫn hợp lệ, giữ phân công cũ. Nếu nguồn lực cũ đã mất khả năng sử dụng, chuyển điều phối tìm lựa chọn khác hoặc xử lý hủy theo chính sách; không ép áp dụng phương án bị từ chối.

### 4.3. Áp dụng một lần, không mất liên kết

Ngay trước khi áp dụng, kiểm tra lại phiên bản lịch, hiệu lực phê duyệt, nguồn lực và công suất. Kiểm tra lúc tìm kiếm không thay thế cho kiểm tra lúc ghi nhận.

Kết quả nghiệp vụ cần đạt cùng nhau:

- Phân công mới có hiệu lực đúng khoảng, đúng dịch vụ và đúng lịch.
- Phân công cũ kết thúc hoặc được thay thế, không còn xuất hiện như phân công hiện tại.
- Phần công suất của các nguồn lực cũ không còn dùng được trả về đúng trạng thái. Phòng đang khóa bảo trì vẫn **không sẵn sàng**, không trở thành trống chỉ vì lịch đã rời đi.
- Nếu chỉ đổi phòng mà giữ nguyên người, giữ phân bổ của người đó; không nhả rồi đặt lại gây tranh chấp không cần thiết.
- Mã người bệnh, mã lịch, liên kết lượt phục vụ và chứng từ tài chính không bị nhân bản.
- Phiên bản mới và sự kiện thay đổi được lưu; thông báo mang đúng phiên bản đã áp dụng.

Với hệ thống phân tán không thể ghi mọi nơi trong một giao dịch, BA phải mô tả trạng thái chờ đồng bộ, nơi giữ thông tin gốc có thẩm quyền, thời hạn xử lý và bước bù trừ. Không hiển thị “đã hoàn tất” khi một hệ thống quan trọng còn phân công cũ. Nếu thay đổi đã áp dụng nhưng gửi tin lỗi, trạng thái là “đã áp dụng, thông báo cần xử lý”; không tự hoàn tác rồi gây lần đổi thứ hai.

Mỗi yêu cầu cần một khóa chống xử lý lặp. Gửi lại cùng yêu cầu sau mất kết nối phải trả về kết quả đã có, không tăng phiên bản, phân bổ hay khoản thu lần nữa. Hai yêu cầu cạnh tranh cùng phòng thì chỉ yêu cầu còn đáp ứng kiểm tra công suất tại thời điểm áp dụng được thành công.

## 5. Sản phẩm mẫu: đổi cả phòng và nhân sự trong phạm vi nội bộ

### 5.1. Dữ kiện ban đầu

| Thuộc tính | Giá trị giả lập |
|---|---|
| Người bệnh | `NB-GI-207`, đã đối chiếu đúng hồ sơ, không phải hồ sơ trùng cần gộp |
| Lịch hẹn | `LH-0902`, phiên bản `v3`, đã xác nhận, chưa tiếp nhận |
| Thời gian phục vụ | 15/01/2027, 09:00–09:30, `+07:00` |
| Dịch vụ | `DV-GI-01`, mã dịch vụ giả lập; bài chỉ dùng mã để kiểm tra điều phối |
| Cơ sở | `CS-A` |
| Phân công hiện tại | Phòng `P201`, người phục vụ `NS11` trong vai trò `VT-01` |
| Cam kết đã lưu | Cùng dịch vụ, cùng giờ, cùng cơ sở, thuộc tính tiếp cận `TC-01`; phục vụ theo nhóm vai trò `VT-01`, không cam kết cá nhân cụ thể |
| Phạm vi được thay nội bộ | Chính sách giả lập `POL-CHANGE-01/v2` cho phép đổi trong nhóm nguồn lực đã duyệt nếu giữ toàn bộ cam kết; phải thông báo chỉ dẫn phòng mới |
| Sự cố | `P201` bị khóa 08:00–12:00; `NS11` không sẵn sàng 09:00–10:00; lưu lý do nội bộ, không công bố chi tiết cá nhân |
| Tiền dự kiến | Tổng 600.000 đồng; người bệnh 240.000 đồng; bên chi trả giả lập `BH-GI` 360.000 đồng |
| Tiền thực nhận | Đã tạm thu của người bệnh 240.000 đồng; `BH-GI` chưa trả tiền; chưa ghi nhận khoản phải thu hay hồ sơ yêu cầu chi trả |
| Điều kiện chi trả giả lập | Phân bổ trên chỉ giữ nếu dịch vụ và cơ sở không đổi, cấu hình quyền lợi còn hiệu lực; chưa phải chấp nhận thanh toán từ bên chi trả |

### 5.2. Danh sách ứng viên tại thời điểm đánh giá

| Nguồn lực | Cấu hình và lịch giả lập | Kết luận |
|---|---|---|
| `P202` | `CS-A`, được phép cho `DV-GI-01`, có `TC-01`, trống 08:00–10:00, không bị khóa | Đủ điều kiện sơ bộ cho khoảng phòng 08:55–09:35 |
| `P203` | `CS-A`, trống nhưng không có `TC-01` | Loại; trống không bù được điều kiện bắt buộc |
| `NS12` | Phân công `VT-01` cho dịch vụ tại `CS-A` còn hiệu lực cả ngày, được đơn vị có thẩm quyền phê duyệt trong nhóm thay thế, trống 09:00–09:30 | Đủ điều kiện sơ bộ; phải kiểm tra lại lúc áp dụng |
| `NS13` | Vai trò phù hợp nhưng đã có lịch 09:15–09:45, công suất 1 | Loại do chồng lấn 15 phút với khoảng phục vụ |
| `NS14` | Trống nhưng phân công tại `CS-A` hết hiệu lực từ ngày 14/01/2027 | Loại; không lấy trạng thái hồ sơ nhân sự hoạt động để bỏ qua thời hạn |

Không suy luận rằng `NS12` và `NS11` có thể thay nhau cho mọi lịch. Kết luận chỉ có giá trị với dịch vụ, địa điểm, thời gian và chính sách trong ca này.

### 5.3. Diễn tiến và bằng chứng

1. Lúc 08:10 ngày 15/01/2027, điều phối viên được quyền xử lý `CS-A` tạo `YC-0902-01`, tham chiếu `LH-0902/v3`. Lịch được gắn cảnh báo thiếu nguồn lực, không tiếp tục chỉ dẫn người bệnh tới `P201`.
2. Điều phối viên đề xuất `P202 + NS12`, giữ tạm đúng các khoảng cần dùng. Người phê duyệt phân công kiểm tra cấu hình thay thế, xác nhận đây là thay nội bộ theo chính sách đã lưu, không phải thay người được cam kết đích danh.
3. Lúc áp dụng, hệ thống kiểm tra lại chưa có lượt tiếp nhận, không có yêu cầu hủy có hiệu lực và cả hai nguồn lực vẫn còn chỗ. Nếu người bệnh vừa được tiếp nhận, dừng luồng này và chuyển bàn giao đang phục vụ.
4. Áp dụng `LH-0902/v4`: `P202` chiếm 08:55–09:35, `NS12` chiếm 09:00–09:30. Kết thúc phân công cũ; `P201` vẫn bị khóa, `NS11` vẫn không sẵn sàng trong khoảng đã khai báo.
5. Cập nhật danh sách tiếp nhận, màn hình điều phối, danh sách việc của người nhận mới và cơ chế phân quyền theo nhiệm vụ. Thu hồi phần truy cập chỉ phát sinh từ phân công cũ, nhưng không xóa quyền khác vẫn có căn cứ hợp lệ hoặc lịch sử thao tác của `NS11`.
6. Thông báo chỉ dẫn `LH-0902/v4` cho đúng người nhận; hệ thống tiếp nhận hiển thị cùng phòng mới. Phiếu đã in mang `v3` được nhận diện là cũ khi tra cứu tại quầy.
7. Đối soát: một lịch hiệu lực, một bộ phân công hiện tại, không tạo lượt phục vụ mới, không có khoản thu mới, tổng và phần chịu dự kiến giữ nguyên. Yêu cầu đổi là `APPLIED`; phần giao nhận thông báo được theo dõi riêng.

Tiêu chí chấp nhận quan trọng: nếu `NS12` bị lịch khác chiếm trước lúc bước 4 hoàn tất thì **không** có trạng thái nửa đổi phòng, nửa giữ người cũ mà giao diện báo thành công. Phương án phải thất bại có kiểm soát hoặc ở trạng thái chờ điều phối rõ ràng, không tạo cam kết chưa thể đáp ứng.

### 5.4. Sản phẩm đầu ra và bộ tiêu chí nghiệm thu

Đây là bản ghi nghiệp vụ mẫu, không phải một resource FHIR. Để chốt đầu ra của ca thành công, giả định các điểm nhận việc quan trọng đã đồng bộ `v4`; kênh thông báo mới ghi nhận nhà cung cấp đã nhận tin, chưa có biên nhận phát.

| Nhóm dữ liệu | Đầu ra mong đợi |
|---|---|
| Yêu cầu và căn cứ | `YC-0902-01 = APPLIED`, tham chiếu `LH-0902/v3 → v4`; lưu lý do nguồn lực không sẵn sàng, người đề xuất, người duyệt và `POL-CHANGE-01/v2` |
| Cam kết giữ nguyên | `NB-GI-207`, `DV-GI-01`, `CS-A`, 15/01/2027 09:00–09:30 `+07:00`, `TC-01`, nhóm `VT-01`; không phát sinh cam kết đích danh |
| Phân công hiệu lực | `P202` chiếm `[08:55, 09:35)`, `NS12` chiếm `[09:00, 09:30)`; phân công cũ kết thúc, không xóa lịch sử |
| Nguồn lực cũ | `P201` vẫn khóa 08:00–12:00; `NS11` vẫn không sẵn sàng 09:00–10:00, không được giải phóng thành trống |
| Quyền và tiếp nhận | `NS12` nhận quyền theo nhiệm vụ; thu hồi phần quyền chỉ phát sinh từ phân công cũ của `NS11`; điểm tiếp nhận tra `v4`, phiếu `v3` được nhận diện là cũ |
| Tài chính | Tổng dự kiến 600.000; người bệnh 240.000; `BH-GI` 360.000; giữ tạm thu người bệnh 240.000; thu thêm 0, hoàn 0; tiền đã nhận từ `BH-GI` vẫn 0 |
| Thông báo | Chỉ dẫn phòng `P202` gắn `v4`, đúng người nhận và kênh đã xác minh; nhà cung cấp đã nhận, chưa được ghi “đã phát” hoặc “người bệnh đã biết” |
| Liên kết và dấu vết | Một lịch hiệu lực; không tạo hồ sơ, lượt phục vụ, chỉ định, kết quả hay chứng từ thu mới; giữ sự kiện trước/sau, kiểm tra cạnh tranh và bằng chứng phê duyệt |

Các quy tắc dưới dùng để kiểm thử nghiệp vụ; mỗi dòng có thể chạy độc lập từ tiền điều kiện nêu trong dòng đó.

| Mã | Given: tiền điều kiện | When: hành động | Then: kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | `v3`, chưa tiếp nhận, chính sách cho đổi nội bộ, ứng viên và quyền đều hợp lệ | Áp dụng `YC-0902-01` sau kiểm tra lại | Có đúng `v4` với cặp `P202 + NS12`, các khoản tiền giữ nguyên; lịch sử `v3` còn truy xuất được |
| AC-02 | Cùng dữ kiện ban đầu nhưng `NS12` vừa bị lịch khác chiếm | Thử áp dụng phương án đang giữ tạm | Không xác nhận phân công một phần, không chiếm vượt công suất; kết thúc chỗ giữ của yêu cầu theo kết quả xử lý và giao lại điều phối |
| AC-03 | Lịch cam kết đích danh `NS11`, chưa có chấp thuận đổi | Nhân viên có quyền duyệt phân công chọn `NS12` | Không áp dụng thay cam kết; lưu chờ chấp thuận và cảnh báo nguồn lực cũ thiếu, dù nhân viên đã duyệt nội bộ |
| AC-04 | `YC-0902-01` đã thành công, phản hồi tới giao diện bị mất | Gửi lại cùng mã yêu cầu và cùng nội dung | Trả kết quả `v4`, không tạo `v5`, không giữ chỗ hoặc thu tiền lần nữa; nội dung khác không được giả làm lần gửi lại |
| AC-05 | Phân công đã áp dụng nhưng giao nhận thông báo lỗi | Tác vụ gửi tin được xử lý lại | Giữ phân công `v4`, chỉ cập nhật giao nhận có căn cứ; chuyển người có quyền xử lý khi cần, không tự hoàn tác lịch |
| AC-06 | Lịch đã tiếp nhận sau lần đánh giá ứng viên | Kiểm tra ngay trước áp dụng phát hiện trạng thái mới | Dừng luồng đổi trước tiếp nhận, giữ bằng chứng yêu cầu và chuyển bàn giao; không tự sửa lượt phục vụ hoặc tác giả kết quả |

### 5.5. Vì sao chọn các điểm thiết kế này?

1. **Chụp cam kết và chính sách trước khi xét người thay:** cùng một cặp `NS11 → NS12` có thể là đổi nội bộ hoặc đổi cam kết. Lưu căn cứ giúp giải thích vì sao AC-01 được áp dụng còn AC-03 phải chờ.
2. **Kiểm tra lại toàn bộ cặp nguồn lực lúc áp dụng:** phòng hợp lệ không bù được người đang bận. Tính nhất quán của cả phương án ngăn màn hình báo thành công khi chỉ nửa phân công đã đổi; AC-02 là bằng chứng bắt buộc.
3. **Tách hiệu lực phân công khỏi giao nhận tin:** nhà cung cấp nhận tin không chứng minh người bệnh biết phòng mới. Trạng thái riêng giữ đúng thực tế, đồng thời không đổi lịch lần hai chỉ để sửa lỗi gửi tin.
4. **Giữ mã và liên kết tiền, đánh giá lại quyền theo nhiệm vụ:** đổi nguồn lực không tạo dịch vụ mới. Thiết kế này tránh thu trùng, cấp quyền quá mức hoặc biến người nhận việc mới thành tác giả dữ liệu cũ.

## 6. Các nhánh độc lập: không mặc định lúc nào cũng đổi được

Các nhánh dưới bắt đầu lại từ dữ kiện ban đầu, không cộng dồn với nhau hoặc với kết quả `v4` ở trên.

### 6.1. Lịch đã cam kết đích danh `NS11`

Thay riêng dữ kiện cam kết thành “phục vụ với `NS11`”. Dù `NS12` đủ cấu hình và đang trống, đây là thay cam kết. `YC-0902-01` phải chờ người bệnh hoặc người đại diện đúng thẩm quyền chấp thuận phương án nêu rõ `NS12`, giờ, địa điểm và tiền.

Khi chưa đồng ý, không đổi người trên lịch hiệu lực. Vì `NS11` không sẵn sàng, lịch đồng thời phải hiện cần điều phối; không tiếp tục khẳng định khả năng phục vụ theo cam kết cũ. Nếu người bệnh từ chối, tìm phương án khác hoặc xử lý đổi giờ/hủy theo chính sách, không xem việc đã gửi SMS là chấp thuận.

### 6.2. Phương án làm thay đổi tiền hoặc cơ sở

Nếu một phương án có giá mới 660.000 đồng và đã có **xác nhận giả lập** rằng bên chi trả vẫn dự kiến chịu 360.000 đồng thì người bệnh dự kiến chịu 300.000 đồng, tăng 60.000 đồng so với mức cũ. Khoản tạm thu 240.000 đồng vẫn liên kết lịch; chênh lệch dự kiến còn cần thu là 60.000 đồng, chưa phải tiền đã thu. Phải có báo giá, phê duyệt và chấp thuận tương ứng trước khi áp dụng, không tự ghi khoản thu 60.000 đồng.

Nếu chuyển cơ sở khiến điều kiện chi trả chưa rõ, không tiếp tục dùng con số 360.000 đồng như đã được bảo đảm. Đánh dấu phân bổ chờ xác minh, không hứa tổng tiền người bệnh phải trả cho đến khi có căn cứ. Người bệnh đồng ý đổi địa điểm không đồng nghĩa đồng ý mọi mức phí chưa được nêu.

### 6.3. Không có phương án phù hợp, người bệnh chọn hủy

Giả sử chính sách hủy của ca cho phép hủy không thu phí, dịch vụ chưa bắt đầu và người bệnh đã chọn hủy hợp lệ. Đây là quy trình hủy riêng liên kết yêu cầu đổi thất bại, không phải một thao tác xóa lịch:

| Chỉ tiêu | Trước hủy | Hủy đã được duyệt, đang chờ hoàn | Đã hoàn đủ |
|---|---:|---:|---:|
| Giá dịch vụ cuối cùng phải tính theo nhánh này | Chưa thực hiện, dự kiến 600.000 | 0 | 0 |
| Phần người bệnh dự kiến chịu | 240.000 | 0 | 0 |
| Phần `BH-GI` dự kiến chịu | 360.000 | 0 | 0 |
| Lũy kế đã tạm thu người bệnh | 240.000 | 240.000 | 240.000 |
| Lũy kế đã hoàn thực tế | 0 | 0 | 240.000 |
| Còn phải hoàn | 0 | 240.000 | 0 |
| Tiền thực giữ của người bệnh sau hoàn | 240.000 | 240.000 | 0 |

Không ghi “đã hoàn” chỉ vì yêu cầu hoàn được duyệt. Thu ngân được phân quyền thực hiện, đối soát giao dịch thực tế và giữ liên kết chứng từ gốc. `BH-GI` chưa chuyển tiền và chưa có khoản phải thu trong ca này nên không hoàn 360.000 đồng cho người bệnh, cũng không ghi đã thu từ bảo hiểm. Nếu thực tế đã có hóa đơn, khoản phải thu hoặc hồ sơ yêu cầu chi trả thì phải dùng quy trình điều chỉnh riêng; bảng giả lập không cho phép xóa các chứng từ đó.

## 7. Quyền, thông báo và lịch sử phải đi cùng thay đổi

### 7.1. Ma trận quyền nghiệp vụ giả lập

| Vai trò | Được làm trong phạm vi được giao | Không được suy rộng |
|---|---|---|
| Điều phối viên | Đề xuất phương án, xem công suất và điều kiện nguồn lực cần thiết | Không tự cấp quyền chuyên môn, sửa báo giá hoặc sửa kết quả |
| Người phê duyệt phân công | Chấp thuận phương án trong cấu hình, phạm vi cơ sở và hạn mức được giao | Không thay sự đồng ý của người bệnh khi đổi cam kết |
| Lễ tân | Xem chỉ dẫn hiện tại, ghi nhận người bệnh tới và chuyển xử lý phiếu cũ | Không tạo lịch mới để né xung đột hoặc ghi người bệnh đã đồng ý khi chưa có bằng chứng |
| Nhân sự nhận việc | Xác nhận nhận phần việc, truy cập dữ liệu đúng nhiệm vụ và thời hạn | Không kế thừa toàn bộ quyền của người cũ hoặc thành tác giả các kết quả cũ |
| Tài chính/thu ngân | Xác nhận tác động tiền, thu hoặc hoàn theo thẩm quyền | Không tự đổi phòng/người để hợp thức hóa thu tiền |
| Người bệnh/đại diện hợp lệ | Chấp thuận hoặc từ chối thay cam kết trong phạm vi đại diện | Không bỏ qua điều kiện nguồn lực bắt buộc bằng một xác nhận chung |

Tách quyền chọn nguồn lực khỏi quyền xem nội dung hồ sơ. Người tìm phòng trống có thể chỉ cần thấy mã nguồn lực, tình trạng và điều kiện phục vụ; không cần đọc kết quả hoặc ghi chú nhạy cảm. Khi thay người, đánh giá quyền theo nhiệm vụ và căn cứ hiện tại, không chỉ sao chép quyền cũ sang người mới.

### 7.2. Gửi tin không phải là người nhận đã biết

Thông báo chỉ dùng kênh đã xác minh và thông tin tối thiểu. Nội dung chỉ dẫn cho ca nội bộ có thể là: “Lịch LH-0902 ngày 15/01/2027 lúc 09:00 tại CS-A được chuyển sang phòng P202. Giờ hẹn và khoản dự kiến bạn thanh toán không đổi. Khi đến, vui lòng tra cứu tại quầy tiếp nhận.” Đây là mẫu học tập, không phải tin đã gửi.

Không đưa lý do sức khỏe của nhân sự, hồ sơ người bệnh, chi tiết kết quả hoặc quyền lợi nhạy cảm lên màn hình công cộng. Thông báo cho nhân sự nhận việc chứa dữ liệu nhận nhiệm vụ theo quyền, không dùng cùng bản tin công khai của người bệnh.

Theo dõi riêng: đã xếp hàng gửi, nhà cung cấp đã nhận, đã phát, người nhận đã xác nhận nếu kênh hỗ trợ, gửi lỗi và cần xử lý thủ công. Biên nhận phát không chứng minh người bệnh đồng ý đổi cam kết. Nếu tin chưa tới và sắp đến giờ hẹn, chuyển nhiệm vụ cho vai trò được phép liên hệ/đón tiếp theo quy trình; không tự kết luận hoàn tất truyền đạt.

### 7.3. Dấu vết tối thiểu

Mỗi thay đổi phải truy ngược được mã lịch, mã yêu cầu, phiên bản cũ/mới, phòng/người/vai trò trước và sau, thời điểm đề nghị–duyệt–áp dụng, lý do được chuẩn hóa, phiên bản chính sách, kết quả kiểm tra, người thực hiện, bằng chứng chấp thuận nếu cần, thay đổi quyền, tác động tiền và kết quả giao nhận thông báo.

Lưu riêng sự kiện thất bại hoặc bị từ chối, không chỉ sự kiện thành công. Lịch sử cần quyền xem phù hợp; không phát tán toàn bộ nhật ký cho lễ tân hoặc người bệnh. AuditEvent của FHIR R4 là tham chiếu cho nhật ký an ninh và truy cập; nhật ký đó không thay thế bản ghi yêu cầu thay đổi và bằng chứng nghiệp vụ. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

**Hai ranh giới liên quan:** Nếu phát hiện hai hồ sơ có thể trùng, tạm dừng thao tác nhạy cảm để đối chiếu theo quy trình định danh; chỉ gộp qua phê duyệt riêng, không gộp tự động trong luồng đổi phòng. Nếu phát hiện kết quả cần sửa, chuyển quy trình điều chỉnh kết quả với phiên bản và tác giả phù hợp; không ghi đè nguồn gốc kết quả khi chuyển người phục vụ.

## Lỗi thường gặp và cách sửa

| Sai sót | Hệ quả | Quy tắc cần ghi rõ |
|---|---|---|
| Chỉ tìm ô trống gần nhất | Chọn sai cơ sở, thiếu điều kiện hoặc hết hiệu lực vai trò | Kiểm tra điều kiện bắt buộc trước; kiểm tra lại khi áp dụng |
| Mặc định hai người cùng vai trò thay được nhau | Vi phạm lựa chọn đích danh hoặc phạm vi phân công | So sánh cam kết, chính sách và phân công đúng thời điểm; cam kết `NS11` phải chờ chấp thuận `NS12`, dù người duyệt nội bộ đã đồng ý |
| Nhả chỗ cũ rồi mới giữ chỗ mới | Mất cả phương án cũ lẫn mới | Giữ nguồn lực mới có thời hạn; chỉ chuyển hiệu lực sau kiểm tra; nếu nguồn lực cũ đã hỏng thì thể hiện rõ rủi ro |
| Đổi phòng xong để màn hình tiếp nhận dùng bản cũ | Người bệnh tới sai phòng | Gắn phiên bản trên bản tin/phiếu; nơi tiếp nhận tra cứu nguồn hiện tại |
| Nhân sự mới được tự động xem mọi hồ sơ | Vượt mục đích điều phối | Phân quyền theo nhiệm vụ, phạm vi và thời hạn; lưu lý do cấp/thu hồi |
| Sửa tên người trên kết quả đã có | Mất nguồn gốc và trách nhiệm | Giữ tác giả, chữ ký và phiên bản cũ; xử lý điều chỉnh riêng |
| Tạo lịch mới rồi thu lại tiền | Lịch và thanh toán trùng | Giữ quan hệ lịch–tạm thu; thay đổi phân công không tạo dịch vụ mới |
| Giải phóng phòng bảo trì thành trống | Lịch tiếp theo đặt vào phòng không dùng được | Kết thúc phân bổ tại `P201` nhưng giữ khóa 08:00–12:00; chỉ quy trình có thẩm quyền mới được mở khóa |
| Gửi lại yêu cầu khi mất mạng tạo thêm thay đổi | Tăng phiên bản, giữ chỗ hoặc thu tiền lặp | Một khóa yêu cầu, một kết quả nghiệp vụ; tra cứu trước khi thử lại |

## Bài thực hành

Dùng đúng dữ kiện giả lập của bài; các câu độc lập với nhau. Trước khi xem phần đối chiếu, hãy viết quyết định, dữ liệu thay đổi, dữ liệu phải giữ và bằng chứng kiểm tra.

### Bài 1. Đổi riêng phòng

Giả sử `NS11` vẫn sẵn sàng, chỉ `P201` bị khóa. Chọn giữa `P202` và `P203`. Nêu khoảng chiếm dụng phòng, xử lý lịch của `NS11` và trạng thái `P201` sau khi đổi. Có thu lại 240.000 đồng không?

### Bài 2. Chấp thuận muộn

Lịch có cam kết đích danh `NS11`. Phương án đổi sang `NS12` được giữ tới 08:20. Người bệnh đồng ý lúc 08:23, trong khi giữ chỗ đã hết hạn và `NS12` vừa được phân bổ cho lịch khác 09:00–09:30. Yêu cầu đổi được chuyển thẳng sang `APPLIED` không? Cần ghi gì để không mất dấu sự đồng ý?

### Bài 3. Thông báo lỗi và gửi lại yêu cầu

Ca nội bộ đã đổi thành `v4`, tiền không đổi, nhưng thông báo người bệnh gửi lỗi. Điều phối viên bấm lại cùng mã yêu cầu. Xác định phiên bản lịch mong đợi, số tiền thu thêm, cách xử lý thông báo và điều kiện để có thể kết luận người bệnh đã biết phòng mới.

### Bài 4. Đổi phương án làm tăng giá

Độc lập với ba bài trước: phương án mới giữ dịch vụ và cơ sở, có tổng dự kiến 660.000 đồng; cấu hình quyền lợi đã được kiểm tra và `BH-GI` vẫn dự kiến chịu 360.000 đồng. Cơ sở đã tạm thu 240.000 đồng của người bệnh cho lịch cũ. Các nguồn lực phù hợp nhưng chưa có chấp thuận giá mới. Lập bảng trước/sau gồm phần mỗi bên chịu, tiền đã thu, tiền dự kiến còn thu và điều kiện áp dụng. Nêu vì sao không được tự ghi nhận thêm tiền hoặc lấy im lặng làm đồng ý.

### Bài 5. Thiết kế nghiệm thu nhánh hủy và hoàn

Độc lập với các bài trước: từ `LH-0902/v3` ban đầu, không có ứng viên phù hợp; người bệnh chọn hủy qua người có thẩm quyền xác minh. Chính sách giả lập cho hủy miễn phí, dịch vụ chưa bắt đầu; đã tạm thu 240.000 đồng của người bệnh, chưa có hóa đơn, khoản phải thu hoặc hồ sơ chi trả; `BH-GI` chưa trả tiền. Lần kiểm tra thứ nhất, yêu cầu hoàn mới được duyệt; lần thứ hai, giao dịch hoàn đủ 240.000 đồng đã được đối soát thành công. Viết bốn tiêu chí Given–When–Then kiểm tra: hủy lịch và phân bổ nguồn lực; phê duyệt hoàn; hoàn thực tế; quyền và lịch sử. Kèm bảng hai lần kiểm tra có tổng phí cuối cùng, phần mỗi bên chịu, lũy kế đã thu/hoàn, tiền còn phải hoàn và tiền thực giữ. Không mở khóa `P201` chỉ vì hủy.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án Bài 1–5 và lý do</summary>

**Bài 1:** Chọn `P202` nếu còn đủ điều kiện tại lúc áp dụng; `P203` thiếu `TC-01` nên bị loại. Giữ phòng 08:55–09:35, giữ nguyên phân bổ `NS11` 09:00–09:30. Kết thúc phân bổ cũ của lịch tại `P201` nhưng phòng vẫn khóa tới 12:00. Không tạo lịch hay khoản tạm thu mới; 240.000 đồng đã thu vẫn giữ liên kết lịch, phần dự kiến của các bên không đổi.

**Bài 2:** Không áp dụng ngay. Lưu phản hồi đồng ý cùng phương án, phiên bản và thời điểm thực nhận, nhưng nguồn lực không còn sẵn sàng nên điều kiện áp dụng thất bại. Không chiếm chỗ của lịch khác và không coi đồng ý này bao phủ phương án khác. Chuyển điều phối đề xuất lại, ghi rõ lịch cũ thiếu nguồn lực; đánh giá lại chấp thuận nếu thay phương án.

**Bài 3:** Cùng mã yêu cầu không tạo `v5` hoặc khoản thu mới. Lịch vẫn `v4`, trạng thái giao nhận thông báo là lỗi/chờ xử lý. Thử gửi lại đúng phiên bản với cơ chế chống gửi lặp phù hợp hoặc chuyển xử lý theo quy trình đã được cho phép. Chỉ báo mức độ có bằng chứng: nhà cung cấp nhận, phát thành công hoặc người nhận xác nhận. Nếu yêu cầu phải xác nhận đã biết mà chưa có bằng chứng đó, công việc truyền đạt chưa hoàn tất.

**Bài 4:** Bảng đối chiếu dự kiến:

| Chỉ tiêu | Trước thay đổi | Phương án mới chưa áp dụng |
|---|---:|---:|
| Tổng dự kiến | 600.000 | 660.000 |
| Phần `BH-GI` dự kiến chịu | 360.000 | 360.000 |
| Phần người bệnh dự kiến chịu | 240.000 | 300.000 |
| Đã tạm thu thực tế của người bệnh | 240.000 | 240.000 |
| Người bệnh dự kiến còn cần trả | 0 | 60.000 |

Phần người bệnh mới là `660.000 − 360.000 = 300.000`, còn dự kiến thu `300.000 − 240.000 = 60.000` đồng. Báo giá mới chưa làm thay số tiền thực thu hoặc cam kết đang hiệu lực. Phải có phê duyệt, chấp thuận nêu rõ 60.000 đồng tăng thêm và kiểm tra nguồn lực/căn cứ chi trả còn hiệu lực trước áp dụng; thu tiền là giao dịch riêng có quyền và chứng từ. Im lặng không tạo bằng chứng chấp thuận.

**Bài 5:** Bốn tiêu chí mẫu:

1. **Given** hủy hợp lệ và chưa bắt đầu, **When** người có quyền xác nhận hủy, **Then** lịch không còn hiệu lực phục vụ, phân bổ của lịch kết thúc nhưng khóa `P201` và khoảng không sẵn sàng của `NS11` vẫn giữ. Chỗ hết phân bổ không đồng nghĩa nguồn lực đã dùng được.
2. **Given** đã tạm thu 240.000 đồng, chính sách miễn phí và yêu cầu hoàn hợp lệ, **When** phê duyệt hoàn, **Then** còn phải hoàn 240.000, đã hoàn thực tế 0, không đánh dấu đã chi tiền. Phê duyệt mới xác lập khoản cần xử lý.
3. **Given** hoàn đã duyệt, **When** giao dịch hoàn đủ được đối soát, **Then** lũy kế hoàn 240.000, còn phải hoàn 0, tiền thực giữ 0; không hoàn 360.000 dự kiến từ `BH-GI` vì chưa nhận khoản đó.
4. **Given** hủy làm kết thúc nhiệm vụ, **When** cập nhật quyền, **Then** thu hồi quyền chỉ do nhiệm vụ này tạo, giữ quyền khác còn căn cứ; lưu người hủy/duyệt/hoàn, chứng từ tạm thu, giao dịch hoàn, các phiên bản và thông báo. Không xóa lịch sử hoặc tự sửa kết quả cũ để khớp việc hủy.

| Chỉ tiêu | Lần 1: hoàn đã duyệt | Lần 2: hoàn đã đối soát |
|---|---:|---:|
| Phí cuối cùng / người bệnh chịu / `BH-GI` chịu | 0 / 0 / 0 | 0 / 0 / 0 |
| Lũy kế tạm thu người bệnh | 240.000 | 240.000 |
| Lũy kế hoàn thực tế | 0 | 240.000 |
| Còn phải hoàn | 240.000 | 0 |
| Tiền thực giữ | 240.000 | 0 |

Hủy, hoàn và đánh giá quyền có bằng chứng riêng; không có việc bù phần chi trả dự kiến thành tiền đã thu. Nếu phát hiện chứng từ ngoài giả định của đề thì phải chuyển đối soát riêng thay vì áp bảng này máy móc.

</details>

## Câu hỏi tự kiểm tra

1. Điều gì quyết định việc đổi cùng một người phục vụ là thay nội bộ hay thay cam kết? Vì sao chỉ nhìn chức danh là chưa đủ?
2. Vì sao người duyệt phân công và người bệnh đều đồng ý vẫn chưa đủ để áp dụng phương án?
3. Vì sao lịch hẹn, lượt phục vụ, chỉ định và kết quả không được sửa như một đối tượng duy nhất khi đổi phòng?
4. Trạng thái “nhà cung cấp đã nhận tin” chứng minh được điều gì? Có thay được bằng chứng chấp thuận không?
5. Nếu đối chiếu danh tính phát hiện hai hồ sơ có thể trùng ngay trước áp dụng, có nên tự gộp để khỏi chậm lịch không?
6. Tại sao phải giữ quyền còn căn cứ của người cũ và nguồn gốc kết quả, dù phân công mới đã có hiệu lực?

<details>
<summary>Xem đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Bản chụp cam kết, chính sách còn hiệu lực và phạm vi phân công quyết định phân loại. Cùng chức danh không chứng minh được phép thay lựa chọn đích danh, đủ phạm vi dịch vụ hoặc còn hiệu lực tại địa điểm đó.
2. Vẫn phải kiểm tra nguồn lực, công suất, thời hạn, phiên bản lịch, trạng thái tiếp nhận và căn cứ tài chính ngay lúc áp dụng. Đồng ý không làm phòng bị khóa hoặc người đang bận thành hợp lệ.
3. Mỗi đối tượng có vòng đời và thẩm quyền riêng. Đổi phân công không tạo hoạt động thực tế mới, không thay người yêu cầu dịch vụ và không đổi tác giả/phiên bản kết quả; sửa chung sẽ làm mất nguồn gốc hoặc phát sinh dịch vụ trùng.
4. Chỉ chứng minh nhà cung cấp đã tiếp nhận tác vụ gửi theo bằng chứng của kênh; chưa chứng minh đã phát, đã đọc hay đã đồng ý. Chấp thuận phải gắn đúng phương án, phiên bản và người có quyền nên cần bằng chứng riêng.
5. Không. Dừng thao tác nhạy cảm để đối chiếu định danh, chuyển luồng hồ sơ trùng có phê duyệt và nhật ký. Gộp tự động có thể gắn sai lịch, dữ liệu hoặc tiền cho người khác.
6. Quyền khác có thể xuất phát từ nhiệm vụ hợp lệ khác, còn tác giả là thông tin về việc đã xảy ra. Chỉ thu hồi quyền hết căn cứ, đánh giá quyền mới theo nhiệm vụ; giữ nguồn gốc để tra cứu trách nhiệm, không kế thừa chữ ký hay tác giả theo người được phân công hiện tại.

</details>

## Checklist trước khi xuất bản

- [ ] Bản chụp cam kết xác định rõ dịch vụ, giờ, cơ sở, điều kiện tiếp cận và có/không lựa chọn đích danh; dữ liệu thiếu không bị mặc định là đồng ý thay.
- [ ] Phân loại nội bộ/thay cam kết dựa trên phiên bản chính sách; quyền duyệt nội bộ không thay chấp thuận người bệnh khi cần.
- [ ] Mỗi ứng viên được đối chiếu cấu hình đã phê duyệt, thời hạn, địa điểm, dịch vụ, toàn bộ lịch phụ thuộc, phần đệm và công suất 1 của ca giả lập.
- [ ] Kiểm thử sát lúc áp dụng gồm tiếp nhận mới, hủy cạnh tranh, phiên bản cũ và nguồn lực vừa bị chiếm; không báo thành công cho phân công nửa vời.
- [ ] Giữ chỗ có chủ sở hữu và hạn; phản hồi sau hạn không chiếm lại chỗ của lịch khác hoặc áp dụng phương án ngoài phạm vi đồng ý.
- [ ] Gửi lại cùng yêu cầu cùng nội dung trả cùng kết quả, không thêm phiên bản lịch, lượt phục vụ, phân bổ hay khoản thu.
- [ ] Kết thúc phân bổ cũ không mở khóa `P201` và không xóa khoảng `NS11` không sẵn sàng; chỉ đổi phòng thì giữ phân bổ người còn hợp lệ.
- [ ] Quyền nhân sự mới theo nhiệm vụ/thời hạn; chỉ thu hồi quyền người cũ hết căn cứ và không đổi tác giả kết quả hoặc tự gộp hồ sơ trùng.
- [ ] Các điểm tiếp nhận/nhận việc quan trọng tra cùng phiên bản; phiếu cũ được nhận diện và trường hợp chờ đồng bộ có người chịu trách nhiệm.
- [ ] Đối soát riêng tổng phí, phần từng bên dự kiến chịu, tạm thu, hoàn thực tế; số 360.000 của `BH-GI` không bị ghi thành tiền đã nhận.
- [ ] Thông báo đúng kênh, người nhận, phiên bản và thông tin tối thiểu; trạng thái gửi/phát/xác nhận/chấp thuận không bị đánh đồng, gửi lỗi có tác vụ xử lý.
- [ ] Lưu trước/sau, lý do, người đề xuất–duyệt–áp dụng, căn cứ quyền/tiền, giao nhận và cả lần thất bại; mọi dữ kiện là giả lập, không khuyến nghị nhân lực thật hoặc chẩn đoán/điều trị.

## Tổng kết

Một đặc tả đổi phòng hoặc nhân sự sau xác nhận cần trả lời được: thay cái gì trong cam kết; nguồn lực mới được phép trong ngữ cảnh nào; ai có quyền quyết định; cần ai chấp thuận; chỗ được giữ đến bao giờ; kiểm tra cạnh tranh và phiên bản ở đâu; xử lý nguồn lực cũ thế nào; dữ liệu và quyền nào thay đổi; tiền dự kiến và tiền thực có khác nhau không; ai đã nhận thông báo; và khi thất bại thì ai chịu trách nhiệm xử lý tiếp.

Điểm kết thúc không phải chỉ là ô phòng hoặc tên người trên lịch đã khác. Điểm kết thúc là một phân công hiệu lực có căn cứ, không làm mất lịch sử hay cam kết, không tạo giao dịch trùng và có thể đối chiếu xuyên suốt từ điều phối đến tiếp nhận và tài chính.

## Tài liệu tham khảo

Các nguồn dưới được mở để kiểm tra mô hình dữ liệu FHIR R4; bài chủ động dùng một phiên bản cố định, không trộn tên trường giữa các phiên bản. Mọi chính sách thay thế, mức tiền, thời hạn và cấu hình nguồn lực trong ví dụ là thiết kế giả lập của bài, không phải quy định của FHIR, pháp luật hoặc hướng dẫn bố trí nhân lực.

- [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html): cuộc hẹn, người tham gia và trạng thái.
- [HL7 FHIR R4: PractitionerRole](https://hl7.org/fhir/R4/practitionerrole.html): vai trò theo tổ chức, dịch vụ, địa điểm và thời hạn.
- [HL7 FHIR R4: Schedule](https://hl7.org/fhir/R4/schedule.html): lịch nguồn lực và các tác nhân cần đối chiếu.
- [HL7 FHIR R4: Slot](https://hl7.org/fhir/R4/slot.html): trạng thái trống/bận và công suất theo quy tắc triển khai.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): nhật ký sự kiện an ninh, truy cập và giới hạn quyền xem.
