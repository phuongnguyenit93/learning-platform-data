# Đổi lịch thực hiện khi thiết bị không sẵn sàng

> **Trọng tâm bài học:** đặc tả quy trình đổi lịch từ tín hiệu nguồn lực có thẩm quyền đến giữ chỗ, xác nhận, thông báo và đối soát, đồng thời giữ nguyên liên kết hồ sơ, lượt, yêu cầu dịch vụ và tiền ứng trước. **Nguyên tắc cốt lõi:** chỉ cam kết phương án còn đủ quyền, phiên bản và công suất tại lúc xác nhận; người nhận đã đồng ý hoặc thiết bị được mở lịch trở lại đều không tự thay thế các kiểm tra này.

## Mục tiêu học tập

- Phân biệt tình trạng cho phép xếp lịch với hiệu lực đặt chỗ của từng lịch hẹn.
- Xác định tập lịch bị ảnh hưởng theo khoảng thời gian và bộ nguồn lực.
- Mô tả giữ chỗ có hạn, xác nhận theo phiên bản và xử lý tranh chỗ.
- Thiết kế thông báo theo quyền và chuyển giao trách nhiệm có xác nhận.
- Đối soát số lịch, số chỗ và tiền ứng trước mà không phát sinh thu hoặc yêu cầu thanh toán trùng.

## 1. Phạm vi bài học

Trong chương **Điều phối dịch vụ** của `BUSINESS_DOMAIN_HEALTHCARE`, thiết bị là một nguồn lực được đặt chỗ cùng thời gian, địa điểm và các nguồn lực liên quan. Khi nguồn lực này không còn được phép nhận lịch, điều phối viên phải xử lý các lịch bị ảnh hưởng mà không làm mất liên kết giữa hồ sơ, lịch hẹn, lượt tiếp nhận, chỉ định, kết quả và khoản tiền đã ghi nhận.

Bài học tập trung vào câu hỏi nghiệp vụ: **Ai được phát tín hiệu tình trạng, lịch nào mất hiệu lực thực hiện, ai có quyền đổi lịch, và làm sao chứng minh mỗi lịch đã được xử lý đúng?** Kiến thức nền về yêu cầu, vai trò, quy tắc và tiêu chí chấp nhận đã nằm trong BUSINESS_ANALYSIS; ở đây áp dụng các khái niệm đó vào một quy trình vận hành y tế giả lập.

Toàn bộ mã, thời điểm, chính sách, mức tiền và thời hạn trong bài là dữ liệu học tập. Các trạng thái viết hoa là trạng thái thiết kế nội bộ, không mặc nhiên là mã chuẩn FHIR.

**Giới hạn bắt buộc:** hệ thống điều phối chỉ sử dụng tín hiệu tình trạng được nguồn có thẩm quyền cung cấp. Bài không hướng dẫn đánh giá, vận hành, thử, sửa chữa hoặc xác nhận an toàn thiết bị; không quyết định phương án chuyên môn, chẩn đoán hay điều trị. Nếu đổi thiết bị, địa điểm hoặc thời điểm cần quyết định chuyên môn, quy trình dừng ở việc chuyển yêu cầu đến người có thẩm quyền, không tự suy luận từ tên hay cấu hình thiết bị.

## 2. Tình huống nghiệp vụ và các đối tượng cần tách

Một lịch đang hiển thị “đã xác nhận” chưa đủ chứng minh rằng lịch đó còn thực hiện được. Tín hiệu mới có thể làm một nguồn lực không còn khả dụng trong khoảng đã đặt. Ngược lại, trạng thái thiết bị được mở lại cũng không tự xác nhận mọi lịch cũ: thời gian, người tham gia, chỗ mới và phản hồi của người nhận dịch vụ có thể đã thay đổi.

HL7 FHIR R4 mô tả `Appointment` như thông tin đặt hẹn; cuộc hẹn có thể dẫn tới một hoặc nhiều `Encounter`. Chuẩn cũng lưu ý rằng thấy thời gian trống chưa bảo đảm đặt hẹn thành công vì còn các điều kiện khác. Điều này hỗ trợ việc tách thông tin hẹn khỏi bằng chứng tiếp nhận hoặc thực hiện. [Nguồn: HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html).

| Đối tượng | Vai trò trong đổi lịch | Điều không được làm tự động |
|---|---|---|
| Hồ sơ người sử dụng dịch vụ | Xác định đúng người, đầu mối liên hệ và quyền đại diện | Tạo hồ sơ mới chỉ vì đổi ngày |
| Lịch hẹn | Lưu thời gian, địa điểm, nguồn lực và phiên bản hiện hành | Ghi đè làm mất lịch sử lịch cũ |
| Lượt tiếp nhận | Ghi nhận việc đã đến hoặc đang được tiếp nhận | Xóa lượt đã có để làm như chưa từng đến |
| Chỉ định/yêu cầu dịch vụ | Liên kết nội dung dịch vụ đã được người có thẩm quyền tạo | Tự thay nội dung hoặc tự hủy chỉ định vì thiết bị không sẵn sàng |
| Đặt chỗ nguồn lực | Ghi nhận quyền sử dụng một đơn vị công suất theo khoảng thời gian | Giữ hai chỗ xác nhận cho cùng một nhu cầu trong ca không cho phép |
| Kết quả | Lưu đầu ra, phiên bản và nguồn gốc nếu đã tồn tại | Xóa hoặc trả kết quả về trạng thái chưa có khi đổi lịch phần việc còn lại |
| Hồ sơ tài chính | Theo dõi ứng trước, điều chỉnh, hoàn tiền và dự kiến bên chi trả | Thu lại chỉ vì phát sinh phiên bản lịch mới |
| Hồ sơ điều phối | Tập hợp sự kiện ảnh hưởng, phương án, phản hồi, chủ sở hữu và hạn xử lý | Đóng vụ việc chỉ vì đã gửi một tin nhắn |

Nếu cần tạo lịch hẹn mới thay vì sửa phiên bản của lịch cũ, thiết kế phải lưu liên kết thay thế hai chiều và bảo đảm chỉ có một lịch có hiệu lực cho cùng nhu cầu. Trong tình huống chính của bài, dùng **một mã lịch với nhiều phiên bản** để dễ theo dõi.

## 3. Tín hiệu tình trạng được phép sử dụng

### 3.1. Hợp đồng dữ liệu của tín hiệu

Điều phối viên không kết luận thiết bị “đã dùng được” từ một tin nhắn không rõ nguồn, một lần cập nhật màn hình hoặc việc đã hết giờ dự kiến. Hệ thống cần hợp đồng dữ liệu giữa nguồn quản lý tình trạng và hệ thống lịch.

Một tín hiệu phục vụ điều phối tối thiểu có:

| Trường | Ý nghĩa |
|---|---|
| `eventId` | Định danh duy nhất để nhận lại sự kiện không tạo xử lý trùng |
| `resourceId` | Mã nguồn lực cụ thể, không chỉ tên dòng thiết bị |
| `schedulingState` | Ví dụ: được nhận lịch, tạm không nhận lịch, chưa đủ thông tin |
| `effectiveFrom`, `effectiveUntil` | Khoảng hiệu lực đã được công bố; có thể chưa biết điểm kết thúc |
| `sourceId`, `authorizedActor` | Nguồn và người/vai trò được quyền công bố theo chính sách |
| `sourceVersion` | Phiên bản do nguồn có thẩm quyền quản lý |
| `recordedAt`, `receivedAt` | Thời điểm nguồn ghi nhận và thời điểm hệ thống lịch nhận |
| `replacesEventId` | Liên kết sự kiện bị sửa hoặc thay thế nếu có |
| `reasonCode`, `visibilityClass` | Lý do điều phối và phạm vi được xem, không phải toàn bộ hồ sơ kỹ thuật |

`receivedAt` chỉ phản ánh lúc nhận; không dùng riêng trường này để quyết định sự kiện nào là mới nhất. Một sự kiện cũ có thể đến muộn. Nếu các nguồn không dùng chung chuỗi phiên bản, phải xác định nguồn có thẩm quyền và quy tắc hòa giải; không so sánh số phiên bản giữa hai nguồn độc lập.

### 3.2. Ba lớp thông tin khác nhau

1. **Tình trạng cho phép xếp lịch:** nguồn có thẩm quyền công bố nguồn lực được hoặc không được nhận lịch trong khoảng nào.
2. **Lịch công suất:** trong khoảng được phép, còn chỗ nào sau khi tính các lịch và giữ chỗ đang có hiệu lực.
3. **Hiệu lực của một lịch hẹn:** lịch đó đã đáp ứng đủ điều kiện xác nhận và còn phù hợp với phiên bản hiện hành hay chưa.

Thiết bị có trạng thái “được nhận lịch” nhưng chỗ đã kín thì vẫn không đặt được. Một chỗ không có lịch chiếm cũng chưa đặt được nếu nguồn lực đang bị chặn.

FHIR R4 tách `Schedule` khỏi chi tiết các cuộc hẹn, giúp tra cứu khả dụng mà không phải lộ danh sách người được hẹn. `Slot` thể hiện khoảng trống/bận và có thể bận dù không gắn với cuộc hẹn nào. Trong mô hình bài học, khoảng bị chặn do tín hiệu tình trạng thuộc công suất không được cấp, không phải một cuộc hẹn giả. [Nguồn: HL7 Schedule](https://hl7.org/fhir/R4/schedule.html), [HL7 Slot](https://hl7.org/fhir/R4/slot.html).

### 3.3. Chính sách khi thiếu hoặc hết hiệu lực thông tin

Đơn vị giả lập chọn nguyên tắc: nếu tín hiệu không đủ tin cậy, đã hết hạn xác nhận dữ liệu hoặc có mâu thuẫn chưa giải quyết, **không xác nhận lịch mới dựa trên nguồn lực đó**. Tạo việc xác minh với chủ sở hữu rõ ràng; không biến “chưa biết” thành “sẵn sàng”. Đây là chính sách thiết kế của tình huống, không phải kết luận về tình trạng thực tế của thiết bị.

Nếu thông báo không sẵn sàng ghi “dự kiến đến 12:00”, 12:00 không phải lệnh tự mở lịch. Hệ thống vẫn chờ sự kiện cho phép nhận lịch có thẩm quyền. Nếu nguồn chỉ cho phép một khoảng hữu hạn, phải kiểm tra khoảng của lịch đề xuất có nằm trong phạm vi được phép hay không.

## 4. Khoanh vùng ảnh hưởng

### 4.1. Quy tắc giao khoảng

Dùng khoảng thời gian nửa kín `[bắt đầu, kết thúc)` và ghi rõ múi giờ. Hai khoảng giao nhau khi:

```text
appointment.start < blocked.end
AND blocked.start < appointment.end
```

Vì vậy lịch kết thúc đúng lúc khoảng chặn bắt đầu không bị coi là giao nhau chỉ vì chung mốc biên. Nếu có thời gian đệm công suất, dùng **khoảng chiếm nguồn lực đã được cấu hình**, không tự rút ngắn hoặc ước lượng phần đệm để tìm chỗ.

Với khoảng chặn chưa biết thời điểm kết thúc, đánh dấu các lịch tương lai trong chân trời điều phối đã quy định và tiếp tục theo dõi phần ngoài chân trời. Không tuyên bố đã xử lý toàn bộ tương lai chỉ vì một trang kết quả tra cứu đã hết.

### 4.2. Phân loại sau khi tìm lịch

| Nhóm lịch | Cách xử lý về điều phối |
|---|---|
| Chưa đến, chưa có thực hiện | Chặn thực hiện theo lịch cũ, tạo hồ sơ đổi lịch và liên hệ |
| Đã đến, có lượt tiếp nhận nhưng chưa có thực hiện liên quan | Giữ lượt và dấu vết đến; chuyển đầu mối tại chỗ cùng người có thẩm quyền quyết định bước tiếp |
| Đã có phần việc hoặc kết quả | Khoanh riêng phần còn lại; không hồi tố xóa phần đã thực hiện, không tự dựng lịch làm lại |
| Đã hủy hoặc đã được thay thế trước sự kiện | Ghi nhận kết quả kiểm tra nhưng không mở lại lịch |
| Giữ chỗ chưa xác nhận | Thu hồi hoặc đánh dấu không còn hợp lệ, phát thông tin cho chủ giữ chỗ |
| Không đủ dữ liệu liên kết nguồn lực | Đưa vào hàng xác minh; không âm thầm bỏ qua khỏi báo cáo |

Danh sách ảnh hưởng cần có `eventId`, thời điểm lấy danh sách, điều kiện lọc và phiên bản lịch tại lúc chụp. Sau xử lý lượt đầu, chạy đối soát gia tăng để tìm lịch phát sinh hoặc thay đổi trong lúc danh sách ban đầu đang được xử lý.

Một lịch bị ảnh hưởng bởi hai nguồn lực không tạo thành hai người cần liên hệ độc lập. Có thể có nhiều liên kết nguyên nhân nhưng chỉ một hồ sơ điều phối đang mở cho cùng nhu cầu, với một chủ sở hữu chịu trách nhiệm tổng hợp.

## 5. Quyền quyết định và chuyển trách nhiệm

| Vai trò | Được làm trong phạm vi bài | Không được tự làm |
|---|---|---|
| Nguồn quản lý tình trạng có thẩm quyền | Công bố tín hiệu được phép dùng để xếp lịch và sửa phiên bản nguồn | Tự sửa phản hồi của người nhận dịch vụ |
| Điều phối viên | Lập danh sách ảnh hưởng, giữ chỗ, đề xuất phương án theo danh mục được duyệt | Công bố thiết bị sẵn sàng, tự quyết thay đổi chuyên môn hoặc miễn phí ngoài quyền |
| Đầu mối chuyên môn được phân quyền | Quyết định các ràng buộc chuyên môn khi cần; gửi kết quả cho phép/không cho phép điều phối | Việc này không được thay bằng suy luận của phần mềm lịch |
| Người nhận dịch vụ/đại diện đã xác minh | Chấp nhận hoặc từ chối phương án trong phạm vi được ủy quyền | Xem lịch và thông tin của người khác |
| Bộ phận tiếp nhận tại chỗ | Đối chiếu người đã đến, hiển thị lịch hiện hành và hướng dẫn hành chính đã được phê duyệt | Xóa dấu vết đã đến hoặc tự đánh dấu vắng mặt do lỗi nguồn lực |
| Bộ phận tài chính | Phê duyệt, thực hiện và đối soát điều chỉnh theo chính sách đã có | Ghi một khoản hoàn đã chi khi mới chỉ tạo yêu cầu |
| Trưởng ca điều phối | Nhận xử lý quá hạn, phân công lại, giải quyết ngoại lệ trong quyền | Chuyển trách nhiệm không để lại người đang chịu trách nhiệm |

Chuyển việc từ ca sáng sang ca chiều cần bốn bằng chứng: người giao, người nhận, phạm vi hồ sơ và thời điểm người nhận chấp nhận. Trong khoảng chờ chấp nhận, người giao vẫn là chủ sở hữu theo chính sách tình huống. Nếu người nhận từ chối hoặc không phản hồi, chuyển cấp quản lý ca, không để hồ sơ có hai chủ sở hữu cùng nghĩ bên kia đang làm.

Bàn giao không gửi lại toàn bộ hồ sơ y tế. Gói giao việc gồm mã hồ sơ điều phối, lịch và phiên bản hiện tại, phương án còn hiệu lực, thời hạn giữ chỗ, lần liên hệ gần nhất được phép xem, việc tài chính còn mở và hạn hành động kế tiếp.

## 6. Vòng đời điều phối và hiệu lực đặt chỗ

Không dùng một cột “trạng thái” để chứa mọi ý nghĩa. Một lịch có thể cần đổi nhưng người nhận dịch vụ chưa liên hệ được; một giao dịch đổi lịch đã xong nhưng tin nhắn thông báo vẫn đang chờ gửi lại.

| Chiều trạng thái nội bộ | Ví dụ | Câu hỏi trả lời |
|---|---|---|
| Hiệu lực lịch | `CONFIRMED`, `AFFECTED`, `CANCELLED` | Lịch hiện hành có được dùng để tiếp nhận theo kế hoạch không? |
| Hồ sơ điều phối | `OPEN`, `PROPOSING`, `WAITLISTED`, `RESOLVED` | Việc tìm phương án đã đến đâu? |
| Giữ chỗ | `HELD`, `COMMITTED`, `EXPIRED`, `RELEASED`, `INVALIDATED` | Quyền tạm giữ công suất còn tồn tại không? |
| Liên hệ | `NOT_CONTACTED`, `ATTEMPTED`, `DELIVERED`, `ACKNOWLEDGED` | Có bằng chứng gì về việc liên hệ? |
| Tài chính | `NO_CHANGE`, `REVIEW_REQUIRED`, `REFUND_PENDING`, `RECONCILED` | Khoản tiền liên quan đã được xử lý đến đâu? |

Các mã trên là mô hình nghiệp vụ tự chọn. Khi tích hợp phải lập bảng ánh xạ với mã của hệ thống đích; không gửi nguyên mã nội bộ rồi tuyên bố phù hợp chuẩn.

```mermaid
flowchart TD
    A["Nhận tín hiệu từ nguồn có thẩm quyền"] --> B{"Nguồn, phiên bản và phạm vi hợp lệ?"}
    B -->|Không| C["Tạo việc xác minh, không xác nhận thêm dựa trên dữ liệu này"]
    B -->|Có| D["Chặn công suất và khoanh lịch ảnh hưởng"]
    D --> E["Đánh dấu lịch AFFECTED, giao chủ sở hữu"]
    E --> F{"Có phương án đã đủ quyền và ràng buộc?"}
    F -->|Không| G["Danh sách chờ hoặc chuyển thẩm quyền"]
    F -->|Có| H["Giữ trọn bộ nguồn lực có hạn"]
    H --> I["Đề xuất đúng phiên bản cho người được quyền phản hồi"]
    I --> J{"Chấp nhận trước hạn và điều kiện vẫn đúng?"}
    J -->|Không| K["Giải phóng hoặc vô hiệu giữ chỗ, xử lý tiếp"]
    K --> F
    J -->|Có| L["Xác nhận một lần, lưu lịch sử và liên kết"]
    L --> M["Thông báo theo quyền, bàn giao và đối soát"]
```

Khi đánh dấu `AFFECTED`, đặt chỗ cũ không còn được dùng như bằng chứng cho phép thực hiện. Bản ghi cũ vẫn giữ trong lịch sử với nguyên nhân và khoảng bị ảnh hưởng. Khoảng nguồn lực bị chặn không trở thành chỗ trống được bán lại chỉ vì một lịch đã chuyển đi.

## 7. Tìm phương án, giữ chỗ và xác nhận

### 7.1. Điều kiện của một phương án

Một phương án không chỉ gồm thời gian mới. Nó gồm nguồn lực, địa điểm, phạm vi dịch vụ, các điều kiện đã được người có thẩm quyền cho phép, thời hạn phản hồi và tác động tài chính đã biết.

Cần kiểm tra đồng thời:

- Tín hiệu tình trạng cho phép xếp lịch bao phủ khoảng cần đặt.
- Bộ nguồn lực được phân công có công suất phù hợp theo cấu hình được phê duyệt.
- Những ràng buộc chuyên môn bắt buộc đã có quyết định từ đúng vai trò; nếu chưa có thì phương án chỉ là yêu cầu xem xét, chưa là lời hứa thực hiện.
- Không trùng lịch khác của người nhận dịch vụ trong phạm vi dữ liệu được phép tra cứu; nếu dữ liệu ngoài hệ thống chưa biết thì nêu rõ, không khẳng định toàn cục.
- Đầu mối liên hệ và phạm vi đại diện còn hợp lệ.
- Chính sách giá, bên chi trả và hiệu lực xác nhận tài chính còn phù hợp; thay đổi cần duyệt thì ghi chờ duyệt.

### 7.2. Giữ chỗ có thời hạn

Trong mô hình giả lập, một giữ chỗ có hạn năm phút và giữ cả bộ nguồn lực cần thiết. Với nguồn lực công suất một, tại mọi thời điểm:

```text
số đặt chỗ xác nhận đang hiệu lực
+ số giữ chỗ chưa hết hạn đang hiệu lực
<= 1
```

Đây là quy tắc của bài, không phải giới hạn chung cho mọi dịch vụ. Nguồn lực công suất nhiều phải có đơn vị công suất và giới hạn được cấu hình rõ.

Giữ chỗ phải lưu người sở hữu, lịch/phiên bản gốc, phương án/phiên bản, thời điểm hết hạn theo đồng hồ hệ thống có thẩm quyền và mã yêu cầu duy nhất. Thời điểm trên màn hình người dùng chỉ để hiển thị; quyết định hết hạn dùng thời điểm xử lý tại hệ thống đặt chỗ.

Chấp nhận đến sau hạn không được làm sống lại giữ chỗ cũ. Hệ thống kiểm tra chỗ lần nữa; nếu có thể đặt thì tạo giữ chỗ mới và một phương án có hiệu lực mới. Không gắn phản hồi cũ sang phương án đã đổi giờ, địa điểm hoặc phí mà người phản hồi chưa thấy.

### 7.3. Xác nhận có kiểm tra phiên bản

Lệnh xác nhận phải dựa trên các phiên bản đã biết: lịch, giữ chỗ, phương án và tín hiệu tình trạng. Phản hồi chấp nhận của người nhận dịch vụ là một điều kiện, không thay thế kiểm tra khả dụng tại lúc ghi nhận.

Giao dịch nghiệp vụ thành công cần thực hiện cùng một kết quả nhất quán:

1. Xác minh quyền thao tác và phiên bản lịch chưa đổi.
2. Xác minh giữ chỗ còn hạn, đúng chủ sở hữu và bộ nguồn lực chưa bị chặn.
3. Ghi phiên bản lịch mới, chuyển giữ chỗ thành đặt chỗ chính thức và kết thúc hiệu lực đặt chỗ cũ.
4. Lưu nguyên nhân, liên kết trước/sau, tác nhân và mã yêu cầu.
5. Ghi việc cần thông báo, đối soát và bàn giao; không coi các việc này đã hoàn tất chỉ vì giao dịch lịch thành công.

Nếu có cạnh tranh, một giao dịch thắng, giao dịch còn lại nhận kết quả “chỗ không còn” hoặc “phiên bản đã thay đổi”. Không giải quyết bằng cách xóa lịch của người thắng, cũng không ép vượt công suất. Khi hai người cùng sửa một lịch, phải tải lại phiên bản hiện hành và đánh giá lại, không tự ghi đè.

FHIR R4 có cơ chế cập nhật theo phiên bản qua `ETag`/`If-Match` để tránh mất cập nhật. Với cập nhật có `If-Match`, nếu phiên bản không khớp, máy chủ trả `412 Precondition Failed` thay vì cập nhật tài nguyên. Tuy nhiên, kiểm soát phiên bản một bản ghi chưa bảo đảm bất biến công suất của cả bộ nguồn lực; thiết kế triển khai phải có thêm cơ chế giữ chỗ và xác nhận nhất quán, đồng thời kiểm tra khả năng mà máy chủ thực sự hỗ trợ. [Nguồn: HL7 FHIR R4 HTTP, Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency).

### 7.4. Gửi lại và lỗi liên hệ thống

Một yêu cầu có cùng mã và cùng nội dung khi gửi lại phải trả về kết quả đã ghi, không tạo thêm lịch, khoản thu hay thông báo nghiệp vụ mới. Cùng mã nhưng nội dung khác phải bị từ chối để điều tra, không âm thầm dùng lại.

Nếu phía gọi mất kết nối sau khi gửi xác nhận, kết quả là **chưa biết**, không mặc nhiên thất bại. Tra cứu bằng mã yêu cầu trước khi tạo yêu cầu mới. Với nhiều hệ thống không thể ghi đồng thời, hồ sơ ở trạng thái đang đối soát; không phát thông báo “đã xác nhận” khi đặt chỗ vẫn chưa được hệ thống có thẩm quyền chấp nhận. Việc khắc phục phải bảo toàn lịch sử và đưa về một kết quả nghiệp vụ rõ ràng, không xóa dấu vết lỗi.

## 8. Thông báo theo quyền và phiên bản

Một thông báo chỉ cần giúp người nhận biết điều gì thay đổi và cần làm gì. Người nhận dịch vụ không cần nhận nhật ký kỹ thuật, danh sách người bị ảnh hưởng hoặc thông tin bảo hiểm của người khác.

| Người nhận | Nội dung tối thiểu phù hợp | Thông tin không tự đưa vào |
|---|---|---|
| Người nhận dịch vụ hoặc đại diện đúng phạm vi | Lịch liên quan, tình trạng cần đổi, phương án/hạn phản hồi, đầu mối hành chính | Chi tiết kỹ thuật nội bộ, lịch người khác, dữ liệu ngoài quyền đại diện |
| Điều phối viên phụ trách | Mã lịch, nguồn lực bị chặn, ràng buộc cần xử lý, trạng thái phản hồi | Toàn bộ kết quả không cần cho đổi lịch |
| Nhóm phụ trách nguồn lực | Mã nguồn lực, khoảng bị ảnh hưởng, số lịch cần điều phối | Danh tính và hồ sơ tài chính nếu không cần |
| Tiếp nhận tại địa điểm mới | Danh sách được phép tiếp nhận theo phiên bản mới và liên kết lượt nếu có | Danh sách lịch đã hủy ngoài nhiệm vụ |
| Tài chính | Mã dịch vụ/khoản tiền liên quan, tác động dự kiến, quyền phê duyệt | Toàn bộ nội dung hồ sơ chuyên môn |

Trước mỗi lần gửi phải kiểm tra lại quyền và kênh nhận hiện tại. Một đại diện đã bị thu hồi quyền sau lần liên hệ đầu không tiếp tục nhận thông tin chỉ vì còn nằm trong danh sách gửi cũ. Nếu không xác minh được người nhận, chuyển quy trình liên hệ an toàn do đơn vị quy định; không đọc thông tin nhạy cảm cho người nghe máy bất kỳ.

Mỗi thông báo gắn `appointmentId`, phiên bản lịch, phiên bản phương án, loại thông báo và đối tượng nhận. Trước khi gửi một thông báo đang xếp hàng, so với phiên bản hiện tại. Nếu đã bị thay thế, bỏ thông báo cũ có lưu vết và phát thông báo phù hợp. Nếu thông báo cũ đã ra ngoài, gửi đính chính theo quyền; không coi việc xóa trong hệ thống là đã thu hồi được tin nhắn người nhận đã đọc.

Phân biệt rõ: tạo thông báo, chuyển cho nhà cung cấp kênh, có bằng chứng giao, và có phản hồi chấp nhận. Trạng thái “đã giao tin nhắn” không tương đương đồng ý đổi lịch. Nội dung liên hệ không thành công cần có lần thử và hành động tiếp, không chỉ một cờ màu đỏ.

## 9. Sản phẩm mẫu: một nguồn lực bị chặn, hai điều phối viên tranh chỗ

### 9.1. Dữ kiện ban đầu

Tất cả thời gian dưới đây thuộc ngày giả lập **12/04/2030, UTC+07:00**. Chỉ dùng mã giả, không có người bệnh thật.

- Nguồn lực `D01` có sáu lịch A–F, mỗi lịch chiếm 30 phút, lần lượt từ 09:00 đến 12:00. Khoảng chiếm đã bao gồm toàn bộ thời gian được cấu hình cho tình huống.
- A gắn hồ sơ `P-A`, lịch `APT-A` phiên bản 7, yêu cầu dịch vụ `ORD-A`; chưa tiếp nhận, chưa có thực hiện hoặc kết quả.
- B–F cũng chưa tiếp nhận và chưa có thực hiện. Không có lịch khác trong tập tình huống này.
- 08:00, hệ thống nhận `EV-41`, phiên bản nguồn 41 từ nguồn được ủy quyền, chặn `D01` trong `[08:00, 12:00)`. Hết khoảng dự kiến vẫn cần tín hiệu mở lịch theo chính sách đã nêu.
- Nguồn lực `D02` có các chỗ 13:00–13:30 và 13:30–14:00. Mỗi chỗ có công suất một; phòng và đầu mối được phân công cũng trống theo dữ liệu có thẩm quyền.
- Bộ phận có quyền đã cho phép dùng các phương án D02 này cho A và B; điều phối viên không tự kết luận tương đương chuyên môn.
- Tín hiệu cho phép xếp lịch của D02 phiên bản 18 bao phủ các khoảng trên. Chính sách không cho vượt công suất; giữ chỗ có hạn năm phút; thời điểm hết hạn là không còn hiệu lực.
- Người nhận A và B đã xác minh đầu mối liên hệ. A đồng ý phương án 13:00; B có thể nhận phương án 13:30.

### 9.2. Diễn biến và bằng chứng mong đợi

| Thời điểm | Sự kiện | Kết quả nghiệp vụ |
|---|---|---|
| 08:00 | Nhận EV-41 | Chặn D01, sáu lịch vào tập ảnh hưởng; không có lịch nào bị gán vắng mặt |
| 08:01 | Tạo hồ sơ điều phối cho A | APT-A từ v7 sang v8, `AFFECTED`; lịch cũ chỉ còn giá trị lịch sử, ORD-A và P-A giữ nguyên |
| 08:04:00 | Điều phối viên X giữ chỗ D02 13:00 cho A | `H-A` có hiệu lực đến 08:09:00, gắn APT-A v8 và phương án A v1 |
| 08:04:02 | Điều phối viên Y cũng xin chỗ D02 13:00 cho B | Bị từ chối vì H-A đang hiệu lực; không tạo đặt chỗ thứ hai |
| 08:05 | Y giữ chỗ D02 13:30 cho B | `H-B` có hiệu lực đến 08:10, gắn phương án B v1 |
| 08:06 | A chấp nhận đúng phương án; X xác nhận | Kiểm tra lại nguồn D02 v18, H-A và APT-A v8; ghi APT-A v9 lúc 13:00; H-A thành đặt chỗ chính thức |
| 08:06:10 | Máy trạm X gửi lại cùng mã xác nhận | Trả kết quả APT-A v9 đã ghi, không tạo v10 hay thu tiền mới chỉ vì gửi lại |
| 08:07 | B chấp nhận và xác nhận phương án 13:30 | H-B thành đặt chỗ chính thức; không chiếm vào khoảng của A |
| Trước 12:00 | Hoàn tất phân loại còn lại | C chờ phương án, D hủy lịch theo yêu cầu hợp lệ, E và F chưa liên hệ được |

Trong ca chính, APT-A có đúng ba phiên bản được nhắc tới: v7 là lịch cũ đã xác nhận, v8 là lịch bị ảnh hưởng, v9 là lịch mới đã xác nhận. Đề xuất và giữ chỗ là đối tượng riêng, không tự thêm phiên bản lịch ở mỗi lần xem màn hình.

### 9.3. Kết quả đối soát của tập sáu lịch

```text
Tập lịch bị ảnh hưởng:                   6
Đã xác nhận lại:                         2  (A, B)
Đang chờ phương án:                      1  (C)
Đã hủy lịch theo yêu cầu hợp lệ:          1  (D)
Chưa liên hệ được, có người phụ trách:    2  (E, F)
Tổng các nhóm loại trừ nhau:             6
```

Cần đọc đúng mẫu số: “2/6 đã xác nhận lại” là chỉ số hoàn tất nhánh đổi lịch, không phải tỷ lệ đã liên hệ của cả tập. Hồ sơ D chỉ đóng phần lịch sau khi có bằng chứng hủy hợp lệ; khoản hoàn tiền của D có thể vẫn mở riêng. Hồ sơ E và F không được coi là đã xử lý xong chỉ vì có tin nhắn chờ gửi.

Tại D02, hai chỗ có tổng hai đặt chỗ chính thức, không còn giữ chỗ sống của A/B. Tại D01, khoảng chặn vẫn còn hiệu lực theo chính sách; sáu đặt chỗ cũ không còn được dùng để tiếp nhận. Không tạo cuộc hẹn “thiết bị hỏng” để lấp sáu chỗ.

### 9.4. Các nhánh phản chứng cần mô tả trong yêu cầu

- **A phản hồi lúc 08:09:00:** H-A đã hết hạn theo quy tắc biên. Không xác nhận bằng H-A, dù tin nhắn được gửi trước đó. Nếu chỗ còn, tạo đề xuất/giữ chỗ mới với dữ kiện hiện tại rồi lấy phản hồi phù hợp.
- **D02 bị chặn lúc 08:05:30:** H-A và H-B không còn đủ điều kiện. Thông báo đề xuất chưa gửi phải dừng; phản hồi đến sau không làm bỏ qua tín hiệu chặn. Chuyển về tìm phương án, không tự đổi sang thiết bị khác.
- **EV-40 đến sau EV-41:** ghi nhận đã nhận sự kiện cũ, không mở lại D01 bằng phiên bản thấp hơn trong cùng chuỗi nguồn.
- **A đã được nhân viên khác hủy ở v9 trước khi X xác nhận từ v8:** từ chối lệnh cũ. Không ghi đè việc hủy; đọc lại để xác định bước tiếp được phép.
- **A đã có lượt tiếp nhận từ trước:** không áp dụng nguyên trạng nhánh “chưa tiếp nhận”. Giữ lượt và bằng chứng đã đến, bàn giao đầu mối tại chỗ, chỉ cập nhật lịch/phần việc trong phạm vi đã được duyệt.
- **Nguồn phát tín hiệu đính chính rằng EV-41 sai:** lưu cả đính chính và nguyên nhân; không tự gửi lịch cũ cho A/B đã đổi. Từng lịch cần được đánh giá theo trạng thái hiện hành và quyền phản hồi.

### 9.5. Gói quy tắc đầu ra để bàn giao và nghiệm thu

Sản phẩm BA của ca này gồm bảng xử lý sau, sổ đối soát sáu lịch ở mục 9.3, đối soát riêng A/D ở mục 10 và các tiêu chí Cho trước–Khi–Thì ở mục 13. Không coi hai lịch đã đổi là toàn bộ vụ việc đã đóng.

| Điều kiện quan sát | Quyết định và đầu ra bắt buộc | Bằng chứng nghiệm thu |
|---|---|---|
| EV-41 hợp lệ, sáu lịch giao khoảng chặn D01 | Ghi sáu lịch bị ảnh hưởng, chủ hồ sơ và nguyên nhân; không xóa P-A, ORD-A hay tạo lượt mới | Tập A–F khớp tổng sáu, có nguồn 41 và ảnh chụp phiên bản |
| H-A còn hạn, APT-A v8, D02 v18 vẫn cho phép và A đồng ý phương án v1 | Xác nhận APT-A v9, H-A thành đặt chỗ, giữ liên kết ứng trước | Một đặt chỗ 13:00–13:30; lưu v7/v8/v9 và REQ-A-0806 |
| Y xin chỗ đang thuộc H-A | Từ chối yêu cầu tranh chỗ; chỉ đề xuất 13:30 sau khi H-B được giữ hợp lệ | Không có hai quyền chiếm chỗ 13:00; B xác nhận ở chỗ riêng |
| Hết hạn hoặc phiên bản thay đổi trước xác nhận | Từ chối lệnh cũ, giải phóng/vô hiệu đúng giữ chỗ, giao người tìm phương án hiện hành | Mã lý do, phiên bản được so sánh, không ghi đè lịch hay giữ chỗ của người khác |
| Gửi lại đúng REQ-A-0806 và nội dung | Trả kết quả đã ghi, không tạo phiên bản hoặc khoản thu mới | Vẫn chỉ APT-A v9; tổng tiền thực nhận không tăng |
| C chờ, D hủy hợp lệ, E/F chưa liên hệ | Giữ các chiều trạng thái riêng; việc tài chính D và liên hệ E/F tiếp tục có chủ xử lý, hạn và bằng chứng bàn giao | Không gắn E/F là đã đồng ý; khoản hoàn D chỉ được tính đã chi khi có chứng từ thực chi |

Các lựa chọn thiết kế cần bảo vệ khi rà soát:

1. **Tách nguyên nhân chặn khỏi đặt chỗ:** xóa hiệu lực đặt chỗ cũ không làm D01 tự mở công suất. Nhờ vậy, lịch chuyển đi không tạo cơ hội nhận thêm lịch vào khoảng vẫn bị chặn.
2. **Giữ chỗ có hạn rồi xác nhận lại điều kiện:** cuộc trao đổi có thể kéo dài trong lúc người khác cũng đặt lịch. Hạn giữ và kiểm tra đồng thời ngăn lời đồng ý cũ chiếm chỗ đã cấp cho người khác.
3. **Giữ mã lịch, tăng phiên bản và dùng mã yêu cầu:** v7/v8/v9 mô tả thay đổi nghiệp vụ; gửi lại do lỗi mạng không phải thay đổi mới. Liên kết này giúp tiếp nhận, thông báo và tài chính nhìn cùng một lịch hiện hành.
4. **Tách hoàn tất lịch khỏi liên hệ và tiền:** A đã đổi không có nghĩa mọi thông báo đã giao; D hủy không có nghĩa tiền đã hoàn. Mỗi việc còn mở phải có chủ thể và bằng chứng riêng thay vì một cờ “xong”.

## 10. Phí và trách nhiệm từng bên trong đối soát giả lập

Đổi lịch không đồng nghĩa hủy dịch vụ, ghi nhận đã thực hiện hoặc thu lại tiền. Cần tách giá trị dự kiến của dịch vụ, tiền đã nhận, trách nhiệm dự kiến của bên chi trả và khoản phải xử lý. Những con số sau là chính sách học tập của một đơn vị giả lập, không đại diện quyền lợi bảo hiểm, quy định pháp luật hay chuẩn ghi nhận kế toán thực tế.

Chỉ đối soát tài chính **hai lịch A và D**; không suy ra B, C, E, F có cùng mức thu.

| Khoản theo dõi | A: tiếp tục ở lịch mới | D: hủy theo yêu cầu hợp lệ |
|---|---:|---:|
| Giá dịch vụ dự kiến ban đầu | 600.000 đồng | 600.000 đồng |
| Phần người nhận dịch vụ dự kiến chịu | 200.000 đồng | 200.000 đồng |
| Phần bảo hiểm dự kiến chịu, chưa xác nhận quyền lợi cuối cùng | 400.000 đồng | 400.000 đồng |
| Tiền người nhận dịch vụ đã ứng trước | 200.000 đồng | 200.000 đồng |
| Ứng trước được liên kết tiếp, không nhận tiền thêm | 200.000 đồng | 0 đồng |
| Tiền hoàn thực chi sau phê duyệt và có bằng chứng chi | 0 đồng | 200.000 đồng |
| Dự kiến đề nghị bảo hiểm còn theo dõi sau xử lý | 400.000 đồng | 0 đồng |
| Tiền thực nhận từ bảo hiểm | 0 đồng | 0 đồng |

Giả định đã có phê duyệt chính sách: đổi lịch do nguồn lực không sẵn sàng không thu thêm phí người nhận dịch vụ. Chi phí xử lý nội bộ 30.000 đồng của vụ việc do đơn vị cung cấp chịu và theo dõi riêng; không tự thêm vào phần người nhận dịch vụ hoặc bảo hiểm chịu. D hủy lịch và bộ phận có thẩm quyền đồng thời xác nhận kết thúc nhu cầu tương ứng; vì thế dự kiến bảo hiểm của D được loại bỏ. Nếu chỉ hủy một lần hẹn nhưng vẫn cần dịch vụ, không được mặc nhiên áp dụng kết luận này.

Đối soát tiền ứng trước của A và D, khi khoản hoàn D đã chi thành công:

```text
Tổng tiền người nhận dịch vụ đã nộp: 200.000 + 200.000 = 400.000 đồng
Tổng hoàn thực chi:                                     200.000 đồng
Tiền còn giữ ròng:                   400.000 - 200.000 = 200.000 đồng
Ứng trước còn liên kết với nhu cầu A:                    200.000 đồng
Chênh lệch tiền ứng trước trong tập A, D:                      0 đồng
```

Khoản bảo hiểm 400.000 đồng của A chỉ là dự kiến theo dõi; tình huống chưa thực hiện dịch vụ, chưa nộp yêu cầu chi trả và chưa ghi công nợ bảo hiểm đã xác lập. Không cộng khoản này vào tiền đã nhận. Khoản ứng trước chuyển theo liên kết cũng không phải dòng tiền thu mới và chưa tự biến thành doanh thu chỉ vì lịch đổi thành công.

Nếu yêu cầu hoàn của D mới được duyệt nhưng chưa chi, báo cáo phải ghi: đã nhận 400.000 đồng, hoàn thực chi 0 đồng, còn giữ 400.000 đồng gồm 200.000 đồng gắn A và 200.000 đồng nghĩa vụ hoàn đang chờ. Không trình bày số dư sau hoàn như thể tiền đã ra khỏi tài khoản.

Một mã khoản thu gốc phải theo xuyên các phiên bản lịch. Điều chỉnh hoặc hoàn gắn mã giao dịch gốc, lý do, phê duyệt và bằng chứng thực hiện. Trường hợp đổi địa điểm làm thay giá hay quyền lợi cần xem xét lại phải được đưa sang nhánh duyệt, không âm thầm chuyển chênh lệch cho người nhận dịch vụ.

## 11. Nhật ký và bằng chứng hoàn tất

Một chuỗi lưu vết hữu ích cho BA và người nghiệm thu cần trả lời được:

1. Tín hiệu nào, nguồn nào và phiên bản nào làm phát sinh đổi lịch?
2. Danh sách ảnh hưởng được xác định theo khoảng thời gian, múi giờ và quy tắc nào?
3. Ai là người phụ trách ở mỗi khoảng thời gian, bao gồm lúc bàn giao?
4. Lịch cũ và mới khác nhau thế nào; mã chỉ định/lượt/khoản tiền nào được giữ liên kết?
5. Phương án nào đã đưa cho ai, qua kênh nào, với quyền tại thời điểm gửi?
6. Phản hồi thuộc phiên bản nào, có đến trong hạn giữ chỗ không?
7. Khi xác nhận, hệ thống đã dựa trên phiên bản lịch và tình trạng nào?
8. Các thao tác bị từ chối, hết hạn hoặc gửi lại có được ghi nhận mà không tạo tác động trùng không?
9. Khoản hoàn đang yêu cầu, được duyệt hay đã chi? Bằng chứng nào xác nhận?
10. Còn hồ sơ nào chưa kết thúc và ai phải hành động tiếp theo vào thời điểm nào?

Ví dụ một sự kiện điều phối rút gọn, không phải thông điệp FHIR chuẩn:

```json
{
  "eventType": "AppointmentRescheduled",
  "requestId": "REQ-A-0806",
  "coordinationCaseId": "CASE-A",
  "triggerEventId": "EV-41",
  "appointmentId": "APT-A",
  "fromVersion": 8,
  "toVersion": 9,
  "oldResourceId": "D01",
  "newResourceId": "D02",
  "newStart": "2030-04-12T13:00:00+07:00",
  "newEnd": "2030-04-12T13:30:00+07:00",
  "holdId": "H-A",
  "proposalVersion": 1,
  "availabilitySourceVersion": 18,
  "actorRole": "AUTHORIZED_COORDINATOR",
  "financialImpact": "CARRY_FORWARD_EXISTING_PREPAYMENT",
  "notificationState": "PENDING"
}
```

Nhật ký không cần chép nội dung kết quả chuyên môn vào sự kiện lịch. Quyền xem, khả năng sửa và thời hạn lưu phải tuân theo chính sách áp dụng của đơn vị; bài không tự đặt một thời hạn pháp lý chung.

## 12. Ngoại lệ thường gặp và cách đặc tả

| Ngoại lệ | Hành vi cần yêu cầu | Dấu vết và người nhận việc |
|---|---|---|
| Chưa có khoảng kết thúc đáng tin cậy | Không tự mở lịch sau một giờ dự kiến; đưa phần tương lai vào phạm vi theo dõi | Chủ nguồn dữ liệu và chủ điều phối |
| Lịch được tạo trong lúc xử lý sự cố | Kiểm tra lại điều kiện chặn khi xác nhận; đối soát gia tăng | Mã yêu cầu, phiên bản, kết quả kiểm tra |
| Một nguồn lực dùng ở nhiều lịch/phòng | Kiểm tra trên định danh nguồn lực dùng chung, không chỉ trên từng màn hình | Chủ lịch nguồn lực |
| Không đủ một phần bộ nguồn lực | Không hứa phương án như đã đủ; thu hồi giữ chỗ dở dang theo chính sách | Những phần đã giữ, phần thất bại, hành động giải phóng |
| Người nhận từ chối | Kết thúc giữ chỗ, lưu phản hồi; hỏi phương án tiếp hoặc chuyển chờ trong quyền | Chủ hồ sơ điều phối |
| Không liên hệ được | Ghi từng lần thử được phép, tạo hạn tiếp theo và bàn giao nếu đổi ca | Chủ hồ sơ và quản lý ca khi quá hạn |
| Có thông báo phiên bản cũ đã gửi | Phát đính chính đúng người, phân biệt đã gửi với đã hiểu | Mã thông báo cũ/mới, phiên bản liên quan |
| Hoàn tiền bị lỗi hoặc chưa xác định | Giữ nghĩa vụ hoàn đang mở, tra cứu giao dịch trước khi trả lại lần nữa | Tài chính, mã giao dịch gốc và mã hoàn |
| Sự kiện nguồn bị thu hồi/đính chính | Lưu chuỗi đính chính, đánh giá lại từng lịch hiện hành | Chủ nguồn và điều phối; không tự phục hồi hàng loạt |

Quy tắc công bằng của hàng chờ cần do đơn vị phê duyệt. Phần mềm không tự xếp ưu tiên chuyên môn từ dữ liệu người dùng nhập. Nếu có mức ưu tiên được người có thẩm quyền cung cấp, lưu nguồn, thời điểm hiệu lực và quy tắc áp dụng; điều phối viên không sửa để giành chỗ cho một người quen.

## 13. Các yêu cầu nghiệp vụ có thể nghiệm thu

Các yêu cầu sau minh họa cách viết kết quả quan sát được, không buộc dùng một công nghệ cụ thể.

### BR-01. Không xác nhận bằng nguồn lực đang bị chặn

**Cho trước:** D02 bị chặn từ 08:05:30 trong khoảng bao phủ phương án 13:00.

**Khi:** X xác nhận H-A lúc 08:06 dù A đã đồng ý.

**Thì:** hệ thống không tạo lịch đã xác nhận mới trên D02; H-A bị vô hiệu theo nguyên nhân, hồ sơ quay về tìm phương án và có người phụ trách. Không thông báo xác nhận thành công.

### BR-02. Tranh chỗ không làm vượt công suất

**Cho trước:** D02 13:00 có công suất một, chưa có đặt chỗ.

**Khi:** X và Y đồng thời xin giữ chỗ cho hai lịch khác nhau.

**Thì:** tối đa một giữ chỗ có hiệu lực được ghi nhận, người còn lại nhận kết quả không còn chỗ; không tạo lịch trùng, không xóa dữ liệu của người thắng.

### BR-03. Phản hồi cũ không ghi đè phiên bản mới

**Cho trước:** APT-A đã chuyển khỏi v8 bằng thao tác hợp lệ khác.

**Khi:** một lệnh xác nhận vẫn chỉ rõ v8.

**Thì:** từ chối cập nhật, trả thông tin cần tải lại trong phạm vi quyền; lịch hiện tại không bị thay thế và lệnh bị từ chối có lưu vết.

### BR-04. Gửi lại không thu thêm tiền

**Cho trước:** `REQ-A-0806` đã tạo APT-A v9 và liên kết ứng trước 200.000 đồng.

**Khi:** máy trạm gửi lại đúng mã và nội dung.

**Thì:** trả kết quả đã ghi; số lịch có hiệu lực, số đặt chỗ và tiền thu thực tế không tăng.

### BR-05. Quyền nhận tin được kiểm tra khi gửi

**Cho trước:** một đại diện đã mất quyền nhận thông tin trước lúc thông báo ra khỏi hàng đợi.

**Khi:** hệ thống xử lý thông báo chờ.

**Thì:** không gửi thông tin lịch tới đại diện đó; ghi nhận lý do dừng và giao đầu mối liên hệ hợp lệ xử lý, không để vụ việc biến mất.

### BR-06. Không đóng hồ sơ chưa có người nhận bàn giao

**Cho trước:** E chưa liên hệ được, ca sáng yêu cầu giao cho ca chiều nhưng người nhận chưa chấp nhận.

**Khi:** ca sáng kết thúc thao tác bàn giao.

**Thì:** hệ thống vẫn xác định được người chịu trách nhiệm hiện tại theo chính sách; có hạn và đường chuyển cấp. Không đưa E vào nhóm đã xác nhận lại.

### BR-07. Khoản hoàn yêu cầu khác khoản hoàn đã chi

**Cho trước:** D có yêu cầu hoàn 200.000 đồng đã duyệt nhưng chưa có xác nhận thực chi.

**Khi:** xem đối soát ứng trước tập A, D.

**Thì:** số tiền còn giữ theo bằng chứng hiện có trên sổ vẫn là 400.000 đồng; 200.000 đồng được tách là nghĩa vụ hoàn chờ, không hiển thị như đã trả. Nếu kết quả chi chưa biết, đánh dấu đang tra soát, không khẳng định số dư thực tế ngân hàng. Sau khi có bằng chứng chi thành công duy nhất, số giữ ròng trong tập mới là 200.000 đồng.

## 14. Chỉ số theo dõi có định nghĩa

- **Số lịch còn cần hành động:** lịch bị ảnh hưởng chưa xác nhận lại, chưa chờ theo thỏa thuận hoặc chưa kết thúc bằng nhánh hợp lệ; định nghĩa rõ nhóm nào được xem là đã giải quyết. Có thể báo riêng chờ phương án thay vì gộp thành hoàn tất.
- **Tuổi hồ sơ chưa liên hệ được:** tính từ khi tạo hồ sơ đến lần kiểm tra hiện tại, không tính từ lần thử gần nhất để làm số liệu có vẻ mới hơn.
- **Tỷ lệ giữ chỗ hết hạn:** số giữ chỗ hết hạn chia tổng giữ chỗ tạo trong cùng kỳ; tách hết hạn tự nhiên khỏi vô hiệu do tín hiệu mới.
- **Số xung đột công suất thực tế:** trường hợp có nhiều quyền chiếm đồng thời vượt giới hạn; phân biệt với yêu cầu bị từ chối đúng vì có tranh chỗ.
- **Thông báo quá phiên bản:** số thông báo chờ đã được chặn do cũ và số thông báo cũ đã phải đính chính; đây là hai sự kiện khác nhau.
- **Khoản hoàn tồn:** số tiền đã được duyệt nhưng chưa có bằng chứng hoàn thành, theo tuổi và chủ xử lý.

Các chỉ số chỉ phục vụ theo dõi hành chính; không dùng tỷ lệ đổi lịch để suy diễn chất lượng chuyên môn hoặc tình trạng thiết bị.

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Hậu quả | Cách đặc tả tốt hơn |
|---|---|---|
| Chỉ sửa giờ trên màn hình lịch | Mất nguyên nhân, mất phiên bản, hệ thống khác vẫn giữ lịch cũ | Lưu sự kiện điều phối, phiên bản và việc cập nhật liên quan |
| “Thiết bị đã mở” nên phục hồi toàn bộ lịch cũ | Trùng lịch đã đổi, gửi hai hướng dẫn mâu thuẫn | Đánh giá từng lịch hiện hành, không phục hồi hàng loạt |
| Giải phóng lịch cũ thành chỗ trống dù nguồn lực còn bị chặn | Nhận thêm lịch vào khoảng không được phép | Tách chặn công suất khỏi chiếm chỗ của cuộc hẹn |
| Nhìn thấy chỗ trống rồi gọi điện trước, chưa giữ chỗ | Chỗ bị người khác lấy khi đang trao đổi | Giữ chỗ có hạn, nói rõ hạn và xác nhận lại trước khi cam kết |
| Gửi được tin nhắn là hoàn tất | Người nhận chưa chấp nhận nhưng đã bị đổi lịch | Tách bằng chứng giao thông báo và phản hồi chấp thuận |
| Đổi lịch là hủy chỉ định/kết quả | Mất tính liên tục và dễ tạo thực hiện trùng | Giữ các đối tượng độc lập, chỉ thay đổi trong đúng quyền |
| Gắn mọi khoản tiền vào mã lịch phiên bản mới | Thu trùng, mất dấu hoàn tiền | Dùng mã giao dịch gốc và liên kết xuyên phiên bản |
| Bàn giao bằng một dòng “đã chuyển” | Không ai chịu trách nhiệm hồ sơ còn mở | Có người nhận chấp nhận, hạn và đường chuyển cấp |

## Bài thực hành

Không dùng dữ liệu thật. Năm bài dưới đây là **các ca độc lập**, không cộng số lịch hoặc tiền giữa các bài; mọi giờ thuộc cùng ngày giả lập và múi giờ UTC+07:00 trong từng ca. Các chính sách vận hành chỉ là giả định để luyện phân tích.

### Bài 1. Khoanh vùng theo khoảng nửa kín

**Đầu vào:** tín hiệu có thẩm quyền chặn D11 trong `[09:00, 10:00)`. Bốn lịch trên đúng D11, chưa tiếp nhận, có khoảng chiếm đã bao gồm phần đệm: L1 `[08:30, 09:00)`, L2 `[09:00, 09:30)`, L3 `[10:00, 10:30)`, L4 `[09:45, 10:15)`. Tín hiệu không phải quyết định cho phép nhận lịch sau 10:00.

**Đầu ra:** lập bảng bốn dòng có hai phép so sánh giao khoảng và kết luận có/không thuộc tập ảnh hưởng của tín hiệu này. Nêu một điều vẫn phải xác minh trước khi nhận lịch mới sau 10:00.

### Bài 2. Giữ chỗ hết hạn và tín hiệu đến muộn

**Đầu vào:** đây là biến thể không có lần xác nhận A lúc 08:06 của ca mẫu. APT-A v8 đang bị ảnh hưởng bởi EV-41 nguồn D01, còn D02 v18 được phép nhận lịch 13:00–13:30, công suất một. H-A giữ đúng chỗ này từ 08:04:00 đến trước 08:09:00. A phản hồi lúc 08:09:01. Ngay 08:09:00, điều phối viên khác đã giữ thành công H-G cho G tại chỗ đó đến trước 08:14:00. Sau đó EV-40 của cùng nguồn D01 đến muộn; D02 không có tín hiệu thay đổi.

**Đầu ra:** mô tả kết quả lệnh xác nhận A, trạng thái của APT-A/H-A/H-G/D01 và ít nhất sáu thông tin phải lưu để giải thích việc từ chối. Không xóa giữ chỗ của G để giữ lời hứa đã hết hạn với A.

### Bài 3. Tiếp nhận và bàn giao chưa được chấp nhận

**Đầu vào:** F đã đến lúc 07:55, có hồ sơ P-F, lịch APT-F, yêu cầu ORD-F và lượt ENC-F; chưa có thực hiện hoặc kết quả. Tín hiệu chặn hợp lệ lúc 08:00 làm APT-F bị ảnh hưởng. F từ chối phương án ngày khác, chưa hủy nhu cầu. Điều phối viên M yêu cầu giao cho N lúc 11:50, N chưa chấp nhận. Theo chính sách ca này, M còn là chủ sở hữu trước xác nhận nhận việc; hạn hành động kế tiếp là 12:00, quá hạn chuyển trưởng ca.

**Đầu ra:** liệt kê đối tượng giữ nguyên, trạng thái lịch/liên hệ, chủ sở hữu và đầu mối nhận việc tại chỗ. Soạn gói bàn giao tối thiểu có hạn và đường chuyển cấp; không tự đặt ra quyết định chuyên môn.

### Bài 4. Tiền hoàn chưa biết kết quả

**Đầu vào:** chỉ có A và D, mỗi người đã ứng trước 200.000 đồng cho dịch vụ dự kiến 600.000 đồng; mỗi phần bảo hiểm dự kiến là 400.000 đồng, chưa thu từ bảo hiểm. A đổi lịch, không thu thêm. D hủy và được xác nhận kết thúc nhu cầu, vì vậy dự kiến bảo hiểm D còn 0 đồng. Hoàn D 200.000 đồng đã được duyệt nhưng kết nối mất sau khi gửi mã lệnh REF-D-01; chưa có kết quả cuối cùng từ nơi chi.

**Đầu ra:** lập bảng đối soát tại thời điểm chưa biết kết quả và sau khi tra cứu có bằng chứng REF-D-01 đã chi thành công một lần. Tách số tiền đã xác nhận theo sổ khỏi số dư thực tế ngân hàng còn phải tra soát; nêu vì sao không gửi ngay lệnh hoàn mới với mã khác và không cộng bảo hiểm dự kiến vào tiền nhận.

### Bài 5. Thiết kế bộ tiêu chí phiên bản, quyền và hoàn tất

**Đầu vào:** APT-Z vừa đổi hợp lệ từ v3 sang v4, một thông báo đề xuất v3 còn chờ gửi. Đại diện R từng có quyền nhận nhưng đã bị thu hồi trước lúc hàng đợi chạy; đầu mối hiện hợp lệ là chính Z. Điều phối viên K đề nghị bàn giao cho T, T chưa nhận, K vẫn chịu trách nhiệm theo chính sách. Sau đó phía gọi gửi lại đúng mã yêu cầu và nội dung đã tạo v4. Không có thay đổi tài chính.

**Đầu ra:** viết bốn tiêu chí Cho trước–Khi–Thì, lần lượt kiểm tra thông báo cũ, quyền người nhận, bàn giao và gửi lại. Mỗi tiêu chí nêu kết quả bị cấm, kết quả đúng và bằng chứng cần lưu; đề xuất trạng thái các chiều lịch, liên hệ và chủ sở hữu trước khi gửi được tin mới cho Z.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

| Lịch | `start < 10:00` | `09:00 < end` | Giao khoảng chặn |
|---|---|---|---|
| L1 | Đúng | Sai | Không |
| L2 | Đúng | Đúng | Có |
| L3 | Sai | Đúng | Không |
| L4 | Đúng | Đúng | Có |

Tập ảnh hưởng theo khoảng tín hiệu là L2, L4. Quy ước nửa kín loại trường hợp chỉ chạm biên. Không giao với khoảng này chưa chứng minh được phép đặt lịch: trước khi nhận lịch sau 10:00 vẫn cần tín hiệu cho phép có thẩm quyền bao phủ khoảng mới, cùng kiểm tra công suất và các ràng buộc khác.

### Bài 2

Từ chối xác nhận bằng H-A vì đã hết hạn; APT-A vẫn ở v8 bị ảnh hưởng, không sinh v9 xác nhận. H-A là `EXPIRED`; H-G còn hiệu lực theo dữ kiện, không được xóa hay chiếm. EV-40 không thay EV-41 trong chuỗi nguồn D01, vì thứ tự nhận không phải thứ tự hiệu lực. A cần phương án và giữ chỗ mới theo dữ kiện hiện tại, không tái dùng phản hồi cho phương án đã đổi.

Nhật ký cần có mã lệnh, APT-A v8, H-A và hạn 08:09:00, giờ phản hồi 08:09:01 theo hệ thống, mã H-G còn hiệu lực, EV-41/EV-40 và phiên bản nguồn, kết quả từ chối cùng người phụ trách tiếp. Chỉ cho người đủ quyền xem chi tiết G; không tiết lộ danh tính G cho A để giải thích hết chỗ. Có phản hồi của A chưa đủ để khôi phục quyền giữ chỗ đã mất.

### Bài 3

Giữ P-F, ORD-F, ENC-F và dấu vết đến 07:55; APT-F vẫn cần xử lý do nguồn lực bị chặn, phương án ngày khác được ghi nhận từ chối. Không đổi thành vắng mặt, hủy nhu cầu hay tự tạo lượt mới. M vẫn chịu trách nhiệm khi N chưa nhận; bộ phận tiếp nhận tại chỗ phối hợp người có thẩm quyền xác định bước tiếp, không để F chỉ nằm trong hàng chờ gọi lại.

Gói bàn giao gồm mã hồ sơ điều phối, APT-F/phiên bản hiện tại, P-F/ORD-F/ENC-F qua liên kết đủ quyền, nguyên nhân chặn, phản hồi từ chối đúng phương án, các việc còn mở, người giao M/người nhận dự kiến N, thời điểm 11:50, hạn 12:00 và trưởng ca nhận chuyển cấp. Thời điểm N chấp nhận còn trống thì không ghi bàn giao hoàn tất. Việc từ chối phương án không xóa bằng chứng đã đến hay chuyển trách nhiệm tự động.

### Bài 4

| Khoản theo dõi chỉ trong A, D | Chưa biết kết quả REF-D-01 | Có bằng chứng chi thành công một lần |
|---|---:|---:|
| Tiền ứng trước đã nhận | 400.000 | 400.000 |
| Hoàn thực chi đã xác nhận theo bằng chứng | 0 | 200.000 |
| Tiền còn giữ theo sổ từ bằng chứng hiện có | 400.000 | 200.000 |
| Trong đó ứng trước còn liên kết A | 200.000 | 200.000 |
| Khoản D còn phải tra soát/hoàn chờ theo sổ | 200.000 | 0 |
| Bảo hiểm A dự kiến, chưa phải tiền nhận | 400.000 | 400.000 |
| Bảo hiểm D dự kiến sau kết thúc nhu cầu | 0 | 0 |

Đơn vị tiền là đồng. Ở cột đầu, số 0 hoàn đã xác nhận **không chứng minh ngân hàng chưa chi**; chỉ phản ánh chưa có bằng chứng để ghi hoàn tất. Số dư thực tế còn phải tra cứu theo REF-D-01, đồng thời giữ khoản D trong diện đang tra soát. Cột sau mới đủ cơ sở kết luận tiền giữ ròng trong tập là 200.000 đồng. Lệnh mới khác mã có thể hoàn hai lần nếu lệnh đầu đã thành công. Bảo hiểm chưa nộp yêu cầu/chưa nhận tiền vẫn là dự kiến, không bù vào dòng tiền thực thu. Ứng trước A giữ liên kết không tạo khoản thu mới.

### Bài 5

1. **Phiên bản:** Cho trước thông báo đề xuất v3 đang chờ và lịch hiện hành v4; khi hàng đợi xử lý; thì không gửi đề xuất cũ, ghi dừng do quá phiên bản và tạo việc thông báo phù hợp v4. Bằng chứng gồm mã thông báo, v3/v4, lý do dừng và việc thay thế; không sửa im lặng nội dung mà mất dấu phiên bản cũ.
2. **Quyền:** Cho trước R bị thu hồi và Z là đầu mối đã xác minh hiện tại; khi gửi thông báo v4; thì không gửi tới R, kiểm tra quyền/kênh của Z tại lúc gửi. Lưu kết quả kiểm tra và bằng chứng giao nếu có, không coi việc tạo thông báo là đã giao hay đã có phản hồi.
3. **Bàn giao:** Cho trước T chưa chấp nhận; khi K đề nghị chuyển việc; thì K vẫn là chủ sở hữu, có hạn và đường chuyển cấp theo chính sách, không đánh dấu hồ sơ đã được T nhận. Lưu người giao/nhận dự kiến, phạm vi và trạng thái chờ chấp nhận.
4. **Gửi lại:** Cho trước mã yêu cầu đã tạo v4 và nội dung không đổi; khi nhận lại cùng lệnh; thì trả kết quả v4 đã có, không sinh v5, không đặt thêm chỗ hoặc thêm thông báo nghiệp vụ mới. Lưu lần gửi lại và liên kết kết quả gốc.

Trước khi giao được tin v4 cho Z: lịch hiện hành v4 đã xác nhận, chiều liên hệ/thông báo còn chờ, chủ sở hữu vẫn K. Không đảo lịch thành thất bại chỉ vì gửi tin chưa xong, cũng không đóng các việc liên hệ còn mở.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái “được nhận lịch” của nguồn lực không đủ để xác nhận một lịch hẹn?
2. Vì sao `receivedAt` không thể thay thế `sourceVersion` trong cùng một chuỗi nguồn? Có được so phiên bản của hai nguồn độc lập không?
3. `If-Match` đúng trên một lịch có đủ bảo đảm cả bộ nguồn lực không bị đặt vượt công suất không? Vì sao?
4. Khi nguồn phát đính chính rằng tín hiệu chặn là sai, vì sao không tự phục hồi hàng loạt lịch cũ?
5. Người nhận đồng ý phương án và nhà cung cấp kênh báo “đã giao tin” là hai bằng chứng khác nhau thế nào?
6. Khi một lần hẹn bị hủy, điều kiện nào còn thiếu để kết luận nhu cầu dịch vụ và dự kiến bên chi trả đều kết thúc?
7. Một lịch đã có kết quả của phần việc trước đó nhưng phần còn lại cần đổi lịch: cần bảo toàn gì và chuyển ai quyết định phạm vi tiếp theo?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Tín hiệu chỉ cấp điều kiện dùng nguồn lực trong khoảng; vẫn phải kiểm tra chỗ, cả bộ nguồn lực, quyền, ràng buộc đã được duyệt, phiên bản và phản hồi. Nguồn lực được phép nhưng hết chỗ vẫn không nhận thêm lịch.
2. Sự kiện cũ có thể đến sau do đường truyền hoặc gửi lại. Dùng phiên bản trong chuỗi nguồn có thẩm quyền để nhận biết thay đổi; hai nguồn độc lập không có thứ tự chung chỉ vì cùng mang một con số, phải có quy tắc hòa giải được phê duyệt.
3. Không. Nó giúp ngăn ghi đè một tài nguyên đã đổi phiên bản, còn hai lịch khác nhau vẫn có thể cùng tranh một chỗ; cần quy tắc giữ/xác nhận công suất của cả bộ nguồn lực nhất quán.
4. Lịch đã đổi có thể đã được người nhận đồng ý, chỗ mới đã chiếm và lịch cũ không còn phù hợp. Giữ sự kiện đính chính và đánh giá từng lịch hiện hành thay vì tạo hai cam kết đồng thời.
5. Đồng ý cần gắn đúng người có quyền, phương án, phiên bản và thời điểm; “đã giao tin” chỉ chứng minh một mức giao thông báo của kênh. Không dùng bằng chứng giao để suy ra người nhận đã chấp nhận thay đổi.
6. Cần xác nhận kết thúc nhu cầu từ đúng vai trò và kiểm tra tác động tài chính theo chính sách. Hủy một lần hẹn có thể chỉ để đặt lần khác, không tự hủy chỉ định hoặc loại bỏ mọi dự kiến chi trả.
7. Giữ lượt, phần việc đã thực hiện, kết quả và phiên bản/nguồn gốc của chúng, cùng liên kết tài chính tương ứng. Chỉ khoanh phần còn lại để điều phối và chuyển người có thẩm quyền xác định ràng buộc; phần mềm lịch không tự yêu cầu làm lại hay thay quyết định chuyên môn.

</details>

## Checklist trước khi xuất bản

- [ ] Tách rõ hồ sơ, lịch/phiên bản, lượt, chỉ định, kết quả, giữ chỗ, hồ sơ điều phối và giao dịch tài chính; không hủy dây chuyền chỉ vì đổi lịch.
- [ ] Mỗi tín hiệu có nguồn được ủy quyền, mã sự kiện, phiên bản trong chuỗi nguồn, khoảng hiệu lực và dấu nhận; có nhánh dữ liệu cũ, thiếu hoặc đính chính.
- [ ] Tập ảnh hưởng dùng khoảng nửa kín, múi giờ và khoảng chiếm đã gồm phần đệm; có đối soát gia tăng cho lịch thay đổi sau ảnh chụp đầu.
- [ ] Quy tắc phân quyền chỉ rõ ai công bố khả dụng, ai đổi lịch và ai duyệt thay đổi cần thẩm quyền; không có hướng dẫn kỹ thuật thiết bị hoặc quyết định lâm sàng.
- [ ] Giữ chỗ có chủ sở hữu và hạn chính xác; kiểm thử phản hồi đúng mốc hết hạn, tranh chỗ và thiếu một phần bộ nguồn lực mà không vượt công suất.
- [ ] Xác nhận kiểm lại phiên bản lịch/phương án, giữ chỗ và tín hiệu hiện hành; lệnh cũ bị từ chối có lý do và không ghi đè.
- [ ] Gửi lại cùng mã/nội dung trả kết quả cũ; mất kết nối dẫn đến tra cứu kết quả thay vì tạo ngay lệnh xác nhận hoặc hoàn mới.
- [ ] Thông báo gắn phiên bản, kiểm lại quyền/kênh tại lúc gửi; có bằng chứng phân biệt chờ gửi, đã giao và đã được chấp nhận.
- [ ] Bàn giao có người giao/nhận, phạm vi, chấp nhận, hạn và chuyển cấp; hồ sơ chờ nhận vẫn xác định được người chịu trách nhiệm.
- [ ] Đối soát sáu lịch khớp `2 + 1 + 1 + 2 = 6`; công suất D02 chỉ có hai đặt chỗ riêng và không còn giữ chỗ sống của A/B sau ca chính.
- [ ] Đối soát tài chính chỉ gồm A/D, tách tiền thực nhận, khoản hoàn chưa rõ kết quả/đã chi và bảo hiểm dự kiến; số giữ ròng sau bằng chứng hoàn là 200.000 đồng, không thu mới cho A.
- [ ] Nhật ký đủ liên kết nguyên nhân và trước/sau nhưng không sao chép kết quả chuyên môn không cần thiết; toàn bộ mã, giờ, phí, SLA và chính sách được ghi là giả lập.

## 15. Tóm tắt

Đổi lịch khi nguồn lực không sẵn sàng là một quy trình bảo toàn liên kết và trách nhiệm: tiếp nhận tín hiệu đúng quyền, chặn đúng công suất, nhận diện đúng lịch, giữ chỗ có hạn, xác nhận theo phiên bản và thông báo đúng người. Đổi lịch thành công không tự hoàn tất phần liên hệ, bàn giao hay tiền còn chờ đối soát.

Các quy tắc năm phút, không vượt công suất, cách bàn giao và mức tiền trong bài là **thiết kế giả lập** để luyện phân tích. Chúng không được trình bày như quy định do HL7 ban hành.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây đã được mở và đối chiếu cho bài. Bài dùng bản công bố cố định FHIR R4 (v4.0.1), không mặc định đó là phiên bản mới nhất; khi tích hợp cần xác định phiên bản và khả năng hỗ trợ của bên nhận. Các nguồn hỗ trợ ranh giới đối tượng và cập nhật, không ban hành chính sách giữ chỗ năm phút, bàn giao hay mức tiền của tình huống.

1. [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html): đối tượng hẹn và quan hệ với lượt; điều kiện đặt hẹn không chỉ là nhìn thấy chỗ trống.
2. [HL7 FHIR R4 Schedule](https://hl7.org/fhir/R4/schedule.html): lịch khả dụng nguồn lực tách khỏi chi tiết người được hẹn.
3. [HL7 FHIR R4 Slot](https://hl7.org/fhir/R4/slot.html): khoảng công suất và các trạng thái trống/bận; giới hạn chỗ do mô hình triển khai quy định.
4. [HL7 FHIR R4 HTTP, Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency): kiểm soát cập nhật theo phiên bản; phải xác nhận khả năng hỗ trợ của hệ thống tích hợp.
