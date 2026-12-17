# Mở lượt khám tại thời điểm cơ sở quy định và ghi người chịu trách nhiệm

> **Trọng tâm bài học:** đặc tả mốc mở lượt hành chính bằng sự kiện có chứng cứ, phiên bản quy tắc và phân công có hiệu lực tại lúc sự kiện xảy ra. **Nguyên tắc cốt lõi:** tách thời điểm xảy ra khỏi thời điểm ghi nhận, tách người thao tác khỏi người chịu trách nhiệm và chỉ chuyển trách nhiệm khi cơ chế nhận bàn giao đã được xác nhận; hai lịch hẹn không tự sinh hai lượt cho cùng một lần tiếp nhận.

## Mục tiêu học tập

- Viết một quy tắc mở lượt có sự kiện kích hoạt, phạm vi áp dụng, chứng cứ, phiên bản và người phê duyệt.
- Phân biệt người thao tác, người chịu trách nhiệm hành chính và người đang xử lý một đầu việc.
- Ghi riêng thời điểm sự kiện thực sự xảy ra và thời điểm hệ thống tiếp nhận bản ghi; tính độ trễ khi hai dấu thời gian đủ chính xác.
- Phân biệt gửi lại cùng yêu cầu với một lượt mới hợp lệ; xác định nhánh cần người có thẩm quyền phân xử.
- Mô tả cách mở lượt tạm, nhập bù hoặc sửa sai mà không xóa dấu vết và không tự suy ra quyền lợi tài chính.

## 1. Bài toán nghiệp vụ: mốc mở phải có nghĩa và có người nhận việc

Một cơ sở có thể ghi nhận người bệnh đã đặt lịch, đến quầy, được xác minh thông tin, có số thứ tự và có khoản tạm thu ở những thời điểm khác nhau. Nếu mỗi bộ phận tự chọn một thời điểm làm “mở lượt”, cùng một lần tiếp nhận có thể sinh nhiều lượt hoặc một lượt không ai theo dõi.

Bài học này tập trung vào việc xác định **một mốc mở hành chính có chứng cứ**, lưu đúng thời điểm và giao trách nhiệm vận hành cho lượt đó. Mốc mở hành chính không xác nhận rằng một hoạt động chuyên môn đã bắt đầu, một dịch vụ đã thực hiện hoặc một khoản tiền đã trở thành nghĩa vụ thanh toán.

Tất cả mã, thời điểm, đơn vị, hạn xử lý và số tiền trong bài đều là **dữ liệu giả lập** của **Cơ sở Sao Mây**. Quy tắc ở đây là quyết định thiết kế dùng để học, không phải quy định áp dụng chung, yêu cầu pháp lý hay hướng dẫn chẩn đoán, điều trị. Việc hoàn thiện hành chính không được làm trì hoãn chăm sóc theo quy trình độc lập mà cơ sở đã phê duyệt.

## 2. Giữ ranh giới giữa các đối tượng

| Đối tượng | Câu hỏi nó trả lời | Quan hệ với mở lượt |
|---|---|---|
| Hồ sơ người bệnh | Đang quản lý thông tin của chủ thể nào? | Lượt tham chiếu mã hồ sơ đã được xác minh trong phạm vi cần thiết hoặc mã tạm có kiểm soát; tạo hồ sơ không tự mở lượt. |
| Lịch hẹn | Dự kiến phục vụ vào thời điểm, địa điểm nào? | Là đầu vào tham khảo; một lịch hẹn tương lai chưa chứng minh đã đủ điều kiện mở lượt. |
| Lượt khám | Lần tiếp nhận và phối hợp công việc nào đang được theo dõi? | Có mã riêng, mốc mở hành chính, trạng thái và trách nhiệm vận hành. |
| Chỉ định/yêu cầu dịch vụ | Công việc cụ thể nào đã được người có thẩm quyền yêu cầu? | Có vòng đời riêng; bài này không quy định nội dung chuyên môn hay tự sinh chỉ định khi mở lượt. |
| Kết quả | Đầu ra nào thuộc yêu cầu dịch vụ nào và phiên bản nào? | Phải giữ liên kết và lịch sử riêng; đổi trách nhiệm hành chính của lượt không được sửa kết quả. |
| Khoản thu, phân bổ nghĩa vụ | Ai chịu phần nào, đã thu hoặc hoàn bao nhiêu? | Cần chứng cứ tài chính riêng; mở lượt không đồng nghĩa đã thu đủ hay bảo hiểm đã chấp nhận. |

Ví dụ: `PAT-SM-042` là hồ sơ giả lập, `APT-SM-061` là lịch hẹn, `ENC-SM-318` là lượt. Dù dùng chung một chủ thể, ba mã này không thay thế cho nhau. Hai lịch hẹn nghi trùng chưa đủ để kết luận phải gộp hai lượt; hai hồ sơ nghi trùng cũng không cho phép hệ thống tự hợp nhất hồ sơ và sửa toàn bộ liên kết.

HL7 FHIR R4 phân biệt lịch dự kiến với lượt thực tế và ghi nhận mốc bắt đầu lượt tùy quy trình tổ chức. Đặc tả Appointment còn cho phép một lịch dẫn đến một hoặc nhiều lượt; vì vậy quy tắc “một lần đến, hai lịch trùng, một lượt” ở bài này chỉ đúng trong phạm vi Sao Mây đã xác minh, không phải ràng buộc chung của FHIR. Xem [Encounter, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html) và [Appointment, Scope and Usage](https://hl7.org/fhir/R4/appointment.html).

Đơn vị chịu trách nhiệm hành chính của lượt khác với người chịu trách nhiệm cho từng công việc chuyên môn. Bài này chỉ xác lập **trách nhiệm vận hành hành chính**, không mặc định người mở lượt có quyền xem toàn bộ dữ liệu hoặc có trách nhiệm chuyên môn.

## 3. Quy tắc giả lập tại Cơ sở Sao Mây

### 3.1. Chọn một sự kiện đủ rõ

Quy tắc `OPEN-SM-v3` áp dụng cho tiếp nhận ngoại trú hành chính tại cơ sở `SM-A` trong ca được cấu hình:

> Mở lượt chính thức khi nhân viên tiếp nhận được phân quyền xác nhận hoàn tất tiếp nhận cho một lần đến, đã có chứng cứ xác minh hành chính tối thiểu theo quy trình của cơ sở và đã xác định được đơn vị cùng người chịu trách nhiệm hành chính có hiệu lực. Hệ thống ghi sự kiện `RECEPTION_CONFIRMED` và mã chứng cứ đi kèm.

“Sự kiện có thể quan sát” trong quy tắc này là thao tác xác nhận tiếp nhận hợp lệ đã được hệ thống chấp nhận, hoặc xác nhận trên phiếu dự phòng được phép khi mất kết nối. Không dùng việc người bệnh đi qua cửa, nhấn nút lấy số, đến giờ hẹn hay nộp tiền làm sự kiện thay thế.

Những điều kiện trên áp dụng cho luồng hành chính thông thường. Khi thiếu dữ liệu hoặc hệ thống gián đoạn, nhân viên thực hiện nhánh ngoại lệ đã được phê duyệt ở phần 9; không dùng màn hình báo thiếu thông tin để giữ người bệnh lại hoặc trì hoãn chăm sóc.

### 3.2. Mẫu đặc tả để các bộ phận cùng ký nhận

| Thuộc tính | Giá trị giả lập cần ghi trong đặc tả |
|---|---|
| Mã và phiên bản | `OPEN-SM-v3`, hiệu lực từ `2026-08-01T00:00:00+07:00` |
| Phạm vi | Tiếp nhận ngoại trú hành chính tại `SM-A`; nhánh khác phải có quy tắc riêng, không tự suy rộng. |
| Sự kiện kích hoạt | `RECEPTION_CONFIRMED`, gắn với một lần tiếp nhận và chứng cứ tương ứng. |
| Điều kiện thông thường | Tham chiếu hồ sơ, nguồn lần đến, địa điểm, chứng cứ tối thiểu, người mở có quyền, chủ trách nhiệm có hiệu lực. |
| Nguồn chứng cứ | Bản ghi xác nhận tiếp nhận hoặc phiếu dự phòng có mã; chỉ lưu tham chiếu và thông tin tối thiểu cần thiết. |
| Kết quả | Một mã lượt, một sự kiện mở có phiên bản quy tắc, một phân công hành chính có hiệu lực và một dấu vết kiểm toán. |
| Người phê duyệt quy tắc | Vai trò quản lý vận hành được cơ sở chỉ định; tài khoản giả lập `QLVH-SM-01`. |
| Ngoại lệ | Mã tạm, nhập bù, nghi trùng, chưa có phân công, sai phạm vi; có đầu mối xử lý riêng. |

Ngày hiệu lực của phiên bản quy tắc dùng để xác định quy tắc nào giải thích quyết định tại thời điểm sự kiện. Nhập bù sau ngày đổi quy tắc phải được người có thẩm quyền kiểm tra ngữ cảnh, không âm thầm áp quy tắc mới rồi viết lại lịch sử.

### 3.3. Không trộn mốc mở với chỉ số khác

Nếu một cơ sở muốn đo thời gian từ khi đến cửa đến lúc tiếp nhận xong, phải lưu thêm sự kiện đến và xác định cách thu thập. Không lấy `opened_at` để tự coi là thời điểm đến. Tương tự, thời gian chờ công việc tiếp theo cần sự kiện nhận việc riêng, không suy ra từ thao tác mở lượt.

Quy tắc mở phải thống nhất giữa các màn hình và kênh tích hợp. Nếu một kênh chỉ tạo yêu cầu tiếp nhận, giao diện phải nói rõ “đã gửi yêu cầu”, chưa hiển thị “đã mở lượt” trước khi có kết quả chấp nhận.

## 4. Ai thao tác, ai chịu trách nhiệm, ai nhận việc tiếp theo?

### 4.1. Tách các vai trò

| Vai trò | Trách nhiệm trong bài toán | Không được suy ra |
|---|---|---|
| Người mở lượt | Xác nhận dữ kiện hành chính, chọn đúng lần tiếp nhận, gửi yêu cầu trong quyền được cấp. | Không tự trở thành người chịu trách nhiệm chuyên môn. |
| Chủ trách nhiệm hành chính | Theo dõi ngoại lệ, tính đầy đủ và bàn giao của lượt trong thời gian được phân công. | Không mặc nhiên là người thu tiền hoặc người có quyền xem kết quả. |
| Người nhận đầu việc | Thực hiện một tác vụ cụ thể như kiểm tra lịch hẹn hoặc bổ sung mã chứng cứ. | Nhận một tác vụ không đồng nghĩa nhận toàn bộ trách nhiệm của lượt. |
| Người phê duyệt ngoại lệ | Cho phép xử lý nhập bù, phân biệt lượt độc lập hay bản ghi trùng, điều chỉnh liên kết theo quyền. | Không được dùng phê duyệt hành chính để sửa kết quả hoặc khoản thu ngoài quy trình tương ứng. |
| Hệ thống | Kiểm tra quyền, quy tắc, ghi sự kiện và nhật ký; chuyển tiếp thông báo phân công. | Gửi thông báo không chứng minh con người đã đọc và nhận việc. |

### 4.2. Phân công phải có hiệu lực chứ không chỉ có tên

Một phân công tối thiểu gồm:

- `owner_unit_id`: đơn vị chịu trách nhiệm hành chính.
- `owner_user_id` hoặc người trực được xác định từ lịch phân công đã phê duyệt.
- `effective_from`, `effective_to`: khoảng thời gian chịu trách nhiệm.
- `assignment_source`: nguồn phân công, ví dụ lịch trực đã được xác nhận hoặc bàn giao được duyệt.
- `assigned_by`, `assigned_at`, `assignment_reason`: ai phân công, khi nào, vì sao.
- `handoff_status`: trạng thái bàn giao/nhận việc khi phát sinh chuyển trách nhiệm.

Tại Sao Mây, ca tiếp nhận có phân công thường trực đã được người trực chấp nhận trước ca. Vì vậy, lúc mở lượt hệ thống có thể gắn ngay người chịu trách nhiệm từ phân công có hiệu lực; không phải chờ từng người bấm nhận từng lượt thông thường. Nếu không tìm được phân công hợp lệ, hệ thống không tùy chọn một tài khoản bất kỳ.

Luồng ngoại lệ giả lập chuyển trách nhiệm hành chính tạm cho **đầu mối trực vận hành đã được chỉ định và chấp nhận trực trước đó**, đồng thời tạo việc cần bổ sung phân công. Nếu cả cấu hình trực dự phòng bị thiếu, dùng quy trình liên hệ trực vận hành và phiếu dự phòng theo cơ sở; ghi sự cố cấu hình. Không tạo một lượt “hoàn tất tiếp nhận thông thường” với tên người chịu trách nhiệm bịa đặt, và không để lỗi hành chính cản trở chăm sóc.

### 4.3. Bàn giao không sửa ngược lịch sử

Giả sử `TN-SM-01` chịu trách nhiệm từ 07:00 đến 11:30. `TN-SM-02` nhận bàn giao có hiệu lực lúc 11:30. Lịch sử giữ cả hai khoảng; lượt được mở lúc 07:10 vẫn cho biết người phụ trách tại thời điểm mở là `TN-SM-01`. Khoảng hiệu lực dùng đầu bao gồm, cuối không bao gồm: `[07:00, 11:30)` và `[11:30, thời điểm kết thúc kế tiếp)`; tại đúng 11:30 chỉ có người mới phụ trách khi bàn giao đã hợp lệ.

Trong quy tắc giả lập, người cũ vẫn chịu trách nhiệm đến khi bàn giao có hiệu lực theo phân công đã phê duyệt. Nếu người mới chưa nhận và người cũ hết khả năng xử lý, đầu mối trực vận hành tiếp nhận qua nhánh ngoại lệ. Chỉ gửi thông báo hay đổi trường tên trên giao diện không hoàn thành một cuộc bàn giao.

## 5. Ghi hai loại thời điểm và nguồn chứng cứ

### 5.1. Hai câu hỏi khác nhau

- **Thời điểm xảy ra (`occurred_at`)**: khi sự kiện xác nhận tiếp nhận thực sự diễn ra theo chứng cứ.
- **Thời điểm ghi nhận (`recorded_at`)**: khi hệ thống lưu bền vững sự kiện vào nhật ký. Giá trị này lấy từ nguồn thời gian hệ thống được quản lý, không cho người nhập sửa tùy ý.

Ở luồng trực tuyến bình thường, hai thời điểm có thể gần nhau. Với nhập bù, chúng có thể cách xa nhau và phải giữ nguyên sự khác biệt.

Ví dụ giả lập:

Đây là ví dụ nhập bù độc lập: người xác nhận trên phiếu là `TN-SM-01`, người nhập là `TN-SM-03`. Không dùng hai vai trò này để thay dữ kiện của nhánh trực tuyến tại mục 10.

```text
reception_event_id = RCP-SM-071
occurred_at       = 2026-08-12T07:10:00+07:00
recorded_at       = 2026-08-12T07:42:16+07:00
evidence_ref      = OFFLINE-SM-023
recording_mode    = BACK_ENTRY
entered_by        = TN-SM-03
confirmed_by      = TN-SM-01
reason_code       = NETWORK_UNAVAILABLE
```

Phiếu dự phòng cho biết tiếp nhận được xác nhận lúc 07:10; đến 07:42:16 dữ liệu mới được nhập. Người nhập bù và người xác nhận trên phiếu có thể khác nhau. Không ghi `recorded_at = 07:10` để làm cho dữ liệu trông như nhập đúng giờ; cũng không đổi `occurred_at = 07:42:16` chỉ vì đó là lúc kết nối trở lại.

### 5.2. Mức độ chắc chắn của thời gian

Nếu phiếu chỉ ghi “khoảng 07:10”, dữ liệu cần lưu mức chính xác và nguồn, không tự biến thành một giây chính xác. Nếu không thể xác minh thời điểm, giữ trạng thái cần xác minh và nêu rõ phần chưa biết; không điền giờ hẹn thay thế cho giờ tiếp nhận. Khi dữ liệu yêu cầu có múi giờ, lưu độ lệch rõ ràng như `+07:00` và có quy tắc quy đổi cho báo cáo.

Độ trễ ghi nhận được tính từ hai thời điểm khi chúng đủ chính xác để so sánh. Nếu `occurred_at` muộn hơn `recorded_at` ngoài mức lệch đồng hồ được cơ sở cho phép, tạo cảnh báo kiểm tra nguồn thời gian và dữ kiện. Cảnh báo không phải lý do sửa thầm một trong hai giá trị.

### 5.3. Sửa sai bằng sự kiện hiệu chỉnh

Khi phát hiện giờ trên phiếu bị nhập nhầm, người có quyền tạo bản hiệu chỉnh gồm giá trị cũ, giá trị mới, mã chứng cứ bổ sung, lý do, người duyệt và thời điểm hiệu chỉnh. Lưu quan hệ `corrects_event_id` hoặc cơ chế tương đương để dựng lại diễn biến. Nhật ký ban đầu vẫn tồn tại.

Báo cáo phải nói rõ đang dùng giá trị hiện hành đã hiệu chỉnh hay giá trị được biết tại một thời điểm quá khứ. Không âm thầm đổi số liệu đã chốt mà không có phiên bản và cơ chế đối chiếu.

## 6. Hợp đồng dữ liệu của một lần mở lượt

Các trường sau là mô hình nghiệp vụ giả lập, không phải cấu trúc bắt buộc của một tiêu chuẩn tích hợp:

| Nhóm | Dữ liệu cần thể hiện | Điều kiện nghiệp vụ |
|---|---|---|
| Định danh | `encounter_id`, `patient_ref`, `facility_id` | Mã lượt riêng; không dùng mã lịch hẹn làm mã lượt; mã tạm phải được nhận diện rõ. |
| Nguồn lần đến | `arrival_source`, `appointment_ref` nếu có, `reception_event_id` | Tiếp nhận không hẹn vẫn có thể hợp lệ theo quy tắc; không bắt buộc bịa lịch hẹn. |
| Cơ sở quyết định | `opening_rule_id`, `rule_version`, `evidence_ref` | Truy được vì sao lượt được mở; không đính kèm tràn lan dữ liệu riêng tư. |
| Thời gian | `occurred_at`, `recorded_at`, `time_source`, `time_precision` | Tách sự kiện thực tế khỏi việc nhập dữ liệu. |
| Tác nhân | `opened_by`, `confirmed_by`, `recording_mode` | Phân biệt người nhập, người xác nhận và tài khoản tích hợp nếu có. |
| Trách nhiệm | `owner_assignment_ref`, đơn vị, người và thời gian hiệu lực | Truy được người chịu trách nhiệm tại từng thời đoạn. |
| Kiểm soát trùng | `request_id`, `idempotency_key`, `source_system` | Khóa chống gửi lại có phạm vi, thời hạn và quy tắc xử lý xung đột rõ ràng. |
| Theo dõi ngoại lệ | `administrative_status`, `exception_ref`, `supersedes_ref` khi cần | Không che việc dữ liệu chưa hoàn tất; không tự gộp lượt hoặc xóa dấu vết. |

Chỉ các vai trò cần cho tiếp nhận và điều phối mới được xem các trường tương ứng. Người tổng hợp báo cáo có thể chỉ cần số lượng và độ trễ; không vì có quyền xem thống kê mà được mở nội dung kết quả. Nhật ký cũng phải có quyền đọc và thời hạn lưu theo chính sách cơ sở được xác nhận trong dự án; bài này không đặt ra thời hạn lưu pháp lý.

## 7. Mở một lần, gửi lại không tạo thêm lượt

### 7.1. Phân biệt ba loại “trùng”

1. **Gửi lại kỹ thuật:** người dùng bấm hai lần hoặc hệ thống gửi lại sau hết thời gian chờ. Cùng yêu cầu, cùng nội dung, cùng phạm vi khóa thì trả lại mã lượt đã tạo, không tạo lượt thứ hai.
2. **Nghi trùng nghiệp vụ:** hai quầy nhận cùng một lần đến bằng hai yêu cầu khác nhau. Hệ thống đưa ra lượt ứng viên và chứng cứ để nhân viên có quyền xác minh, không chỉ dựa vào khóa kỹ thuật.
3. **Hai lượt độc lập hợp lệ:** cùng người bệnh trong cùng ngày nhưng khác lần tiếp nhận hoặc phạm vi đã được phép. Phải có căn cứ phân biệt; không đặt ràng buộc “mỗi người chỉ được một lượt mỗi ngày” cho mọi tình huống.

Hai lượt khác mã hồ sơ vẫn có thể liên quan hồ sơ nghi trùng. Điều này cần chuyển quy trình đối soát hồ sơ, không cho phép nhân viên mở lượt tự gộp hồ sơ vì thấy tên giống nhau. Thông báo nghi trùng chỉ hiển thị dữ liệu tối thiểu trong quyền người xử lý.

### 7.2. Quy tắc chấp nhận yêu cầu

```text
Nếu khóa gửi lại đã được xử lý:
    Cùng nội dung nghiệp vụ: trả lại encounter_id và kết quả trước đó.
    Khác nội dung nghiệp vụ: báo xung đột, không cập nhật lượt cũ ngầm.
Nếu là yêu cầu mới:
    Kiểm tra phạm vi quyền, chứng cứ, quy tắc mở và phân công có hiệu lực.
    Kiểm tra lượt ứng viên của cùng lần tiếp nhận trong phạm vi cho phép.
    Nếu cần phân xử: chuyển đầu mối có quyền, dùng nhánh hành chính tạm khi cần.
    Nếu đủ điều kiện: ghi lượt + sự kiện mở + phân công + nhật ký nhất quán.
```

“Nhất quán” nghĩa là hệ thống không báo thành công với một lượt thiếu sự kiện mở hoặc thiếu phân công bắt buộc. Nếu ghi thất bại giữa chừng, phản hồi phải nói rõ trạng thái; khi thử lại hệ thống xác minh kết quả trước đó thay vì yêu cầu nhân viên tạo mới ngay. Đồng thời, nhánh phục vụ độc lập vẫn tiếp tục theo quy trình cơ sở khi hành chính bị gián đoạn.

Hết thời gian chờ chỉ có nghĩa chưa nhận được phản hồi, chưa đủ kết luận chưa có lượt. Màn hình cần cho phép tra cứu bằng mã yêu cầu và nguồn tiếp nhận. Quy tắc lưu khóa, phạm vi khóa và cách xử lý yêu cầu gửi lại sau thời hạn lưu phải được đặc tả với bên tích hợp, không để mỗi kênh tự hiểu.

### 7.3. Trùng lịch hẹn không tự tạo trùng lượt

`APT-SM-061` và `APT-SM-062` cùng bị giữ cho một lần đến. Nhân viên xác minh đó là lịch bị đặt trùng và ghi lý do chọn lịch chính theo quyền. Sự kiện mở chỉ liên kết một lượt hợp lệ cho lần tiếp nhận đã xác nhận; lịch còn lại được xử lý theo quy trình lịch hẹn và giữ lịch sử. Không tạo hai lượt rồi hy vọng cuối ngày sẽ xóa một lượt cho cân báo cáo.

Nếu chứng cứ cho thấy hai lần tiếp nhận độc lập, người có thẩm quyền xác nhận căn cứ mở lượt khác. Hệ thống giữ lý do phân biệt thay vì cố gộp vì trùng người và trùng ngày.

## 8. Luồng mở lượt thông thường

```mermaid
flowchart TD
    A[Nhận yêu cầu tiếp nhận] --> B[Kiểm tra quyền và nguồn chứng cứ]
    B --> C{Cùng yêu cầu đã xử lý?}
    C -->|Có và cùng nội dung| D[Trả lại mã lượt đã có]
    C -->|Khóa giống nhưng nội dung khác| E[Ghi xung đột và chuyển xử lý]
    C -->|Chưa có| F{Có lượt nghi trùng nghiệp vụ?}
    F -->|Có| G[Xác minh trong phạm vi quyền]
    G --> H{Đủ căn cứ quyết định?}
    H -->|Chưa| I[Nhánh ngoại lệ hành chính có chủ trách nhiệm]
    H -->|Dùng lại lượt đã có| D
    H -->|Lượt độc lập được chấp nhận| J[Kiểm tra quy tắc mở và phân công hiệu lực]
    F -->|Không| J
    J --> K{Đủ điều kiện thông thường?}
    K -->|Có| L[Ghi nhất quán lượt, sự kiện, phân công, nhật ký]
    K -->|Không| I
    L --> M[Trả mã lượt và chuyển đầu việc tiếp theo]
```

Đây là luồng xử lý hành chính. Mọi nhánh chờ xác minh trong sơ đồ chỉ giữ phần việc hành chính cần làm rõ; không phải cổng phê duyệt việc chăm sóc hoặc chỉ dẫn ưu tiên chuyên môn. Đầu việc tiếp theo phải được giao theo quyền và quy tắc riêng, không tự coi việc có mã lượt là bằng chứng đã hoàn thành công việc đó.

## 9. Ngoại lệ cần thiết kế trước khi triển khai

| Tình huống | Xử lý hành chính giả lập | Dấu vết và chủ trách nhiệm |
|---|---|---|
| Chưa có lịch hẹn | Dùng nguồn `WALK_IN` nếu thuộc phạm vi tiếp nhận của cơ sở; không tạo lịch hẹn lùi giờ để hợp thức hóa. | Ghi nguồn lần đến và người xác nhận. |
| Chưa xác minh xong định danh | Dùng mã tạm theo quy trình đã duyệt, gắn cờ cần xác minh và hạn chế truy cập; không tự gộp với người có tên gần giống. | Đầu mối tiếp nhận phụ trách đối soát; lưu lịch sử khi nối sang hồ sơ đã xác minh. |
| Đứt mạng | Dùng phiếu dự phòng có mã và người chịu trách nhiệm tại thời điểm xảy ra; nhập bù khi hệ thống phục hồi. | Giữ hai thời điểm, nguồn chứng cứ và người nhập bù; đối soát chống nhập lặp. |
| Không có phân công hợp lệ | Áp dụng đầu mối trực vận hành dự phòng đã được phê duyệt; báo lỗi cấu hình và hoàn thiện phân công. | Không gán tài khoản ngẫu nhiên; lưu thời gian trách nhiệm tạm và lần bàn giao. |
| Yêu cầu hết thời gian chờ | Tra trạng thái yêu cầu hoặc gửi lại cùng khóa theo hợp đồng; không bấm “tạo mới” để thử vận may. | Liên kết lần gửi lại với kết quả ban đầu. |
| Mở nhầm hồ sơ hoặc cơ sở | Khóa thao tác hành chính có nguy cơ làm lan sai liên kết theo quyền, chuyển người có thẩm quyền xác minh; dùng quy trình phục vụ độc lập khi cần. | Giữ bản gốc, lý do và quyết định xử lý; rà soát liên kết dịch vụ, kết quả và tài chính trong phạm vi được cấp. |
| Người bệnh rời đi sau khi mở | Ghi sự kiện rời đi/hủy tiếp nhận phù hợp với trạng thái thực tế; không xóa dấu mở đã xảy ra. | Người phụ trách xác minh công việc đã phát sinh trước khi kết thúc hành chính. |
| Hủy dịch vụ đã thu tiền | Mở lượt vẫn là sự kiện lịch sử; tạo yêu cầu hủy và đối soát hoàn tiền riêng nếu đủ điều kiện. | Không coi đóng lượt là bằng chứng đã hoàn tiền. |
| Kết quả được điều chỉnh | Xử lý theo vòng đời kết quả, giữ phiên bản và quyền phát hành riêng. | Không sửa giờ mở lượt hoặc đổi người phụ trách để che lịch sử điều chỉnh. |

Các hạn xử lý ngoại lệ phải được thỏa thuận rõ trong từng cơ sở. Nếu dùng một hạn giả lập cho kiểm thử, cần ghi đây là hạn xử lý **hành chính**, không phải thời gian chờ chăm sóc hay tiêu chí ưu tiên chuyên môn.

## 10. Sản phẩm mẫu: một lần đến, hai lịch hẹn, một lượt

### 10.1. Dữ kiện

Tại `SM-A`, ngày giả lập 12/08/2026, hồ sơ `PAT-SM-042` có hai lịch hẹn `APT-SM-061` và `APT-SM-062` được tạo do gửi lại thao tác đặt lịch. Nhân viên xác minh đây là cùng một lần đến và giữ lịch sử xử lý lịch trùng theo quyền được cấp.

Phân công ca đã được phê duyệt: đơn vị `TN-SM-A`, người chịu trách nhiệm hành chính `TN-SM-01`, hiệu lực 07:00–11:30. Quy tắc mở là `OPEN-SM-v3`. Không có dữ liệu người bệnh thật và không ghi nội dung chuyên môn.

| Thời điểm có múi giờ `+07:00` | Sự kiện | Hệ quả hành chính |
|---|---|---|
| 06:55:00 | Người bệnh đến, nhận số thứ tự giả lập. | Chưa đạt mốc `RECEPTION_CONFIRMED`; chưa tính là mở lượt. |
| 07:10:00 | `TN-SM-03` xác nhận tiếp nhận; chứng cứ `RCP-SM-071`; liên kết lịch chính `APT-SM-061`. | Đủ điều kiện mở theo `OPEN-SM-v3`. |
| 07:10:02 | Hệ thống ghi bền vững yêu cầu `REQ-SM-318`, khóa `OPEN-SM-A-071`. | Tạo `ENC-SM-318`; lưu `occurred_at = 07:10:00`, `recorded_at = 07:10:02`. |
| 07:10:05 | Máy quầy gửi lại cùng khóa và cùng dữ liệu do chưa thấy phản hồi. | Trả `ENC-SM-318`, không tạo lượt thứ hai. |
| 07:14:00 | Tạo và ghi nhận khoản tạm thu giả lập 300.000 đồng. | Theo dõi giao dịch riêng; không đổi mốc mở lượt thành 07:14. |
| 11:30:00 | Bàn giao có hiệu lực cho `TN-SM-02` theo phân công và nhận bàn giao đã xác nhận. | Đóng khoảng trách nhiệm cũ, mở khoảng mới; giữ lịch sử người phụ trách lúc mở. |

Thời gian ghi nhận trễ ở lần mở trực tuyến là 2 giây. Đây chỉ là chênh lệch giữa hai dấu thời gian đã biết trong tình huống, không phải thời gian chờ của người bệnh, thời lượng dịch vụ hay chỉ tiêu bắt buộc của mọi cơ sở.

### 10.2. Kết quả mong đợi và chứng cứ cần đối chiếu

- Có đúng một lượt cho lần tiếp nhận `RCP-SM-071`, với hai lần gửi kỹ thuật truy về cùng yêu cầu.
- Việc chọn `APT-SM-061` và xử lý lịch trùng `APT-SM-062` có lý do, người thực hiện và lịch sử riêng.
- Mốc mở dựa trên xác nhận tiếp nhận, không dựa vào giờ lấy số hoặc khoản tạm thu.
- `TN-SM-03` là người mở; `TN-SM-01` là người chịu trách nhiệm hành chính lúc mở. Các vai trò này không bị tráo cho nhau.
- Từ 11:30, tra cứu trách nhiệm hiện tại trả `TN-SM-02`; tra cứu trách nhiệm lúc mở vẫn trả `TN-SM-01`.
- Khoản 300.000 đồng không chứng minh mức viện phí cuối cùng, phần người bệnh phải chịu hay phần bảo hiểm thanh toán. Các khoản đó cần dữ kiện và quy trình đối soát riêng.

### 10.3. Nhánh biến thể độc lập: nhập bù khi mất kết nối

Thay cho nhánh trực tuyến ở trên, giả sử xác nhận lúc 07:10:00 được ghi trên phiếu `OFFLINE-SM-023`, hệ thống chỉ nhận lúc 07:42:16. Đây là **biến thể độc lập**, không tạo thêm lượt để cộng với tình huống trực tuyến.

Người nhập tra phiếu, yêu cầu và lượt ứng viên trước khi mở hoặc nối bản ghi. Dữ liệu lưu thời điểm xảy ra 07:10:00, thời điểm ghi nhận 07:42:16, chế độ nhập bù và hai tác nhân xác nhận/nhập bù. Nếu lần tiếp nhận đã được đồng bộ từ kênh khác thì nối đúng chứng cứ vào lượt đã có theo quyền, không tạo lượt thứ hai.

Phân công lúc 07:10 được tra từ lịch sử ca. Không lấy người đang trực lúc 07:42 để viết lại người chịu trách nhiệm lúc sự kiện xảy ra. Nếu lịch sử phân công không đủ căn cứ, ghi ngoại lệ cần xác minh thay vì bịa tên người.

### 10.4. Bộ đầu ra để bàn giao và nghiệm thu

Bảng sau là bản đối chiếu nghiệp vụ hoàn chỉnh cho **nhánh trực tuyến**. Đây không phải tài nguyên JSON FHIR hay bộ dữ liệu cần nhập vào hệ thống thật.

| Thành phần đầu ra | Giá trị và chứng cứ cần tồn tại |
|---|---|
| Lượt | `ENC-SM-318`, hồ sơ `PAT-SM-042`, cơ sở `SM-A`, nguồn có hẹn; trạng thái hành chính đã mở theo `OPEN-SM-v3`. |
| Sự kiện mở | `RECEPTION_CONFIRMED`, mã `RCP-SM-071`, xảy ra `2026-08-12T07:10:00+07:00`, ghi nhận `2026-08-12T07:10:02+07:00`; người mở/xác nhận `TN-SM-03`. |
| Liên kết lịch | Lịch chính `APT-SM-061`; `APT-SM-062` có quyết định xử lý lịch trùng, người xử lý và lý do; không xóa lịch hoặc tạo thêm lượt từ lịch đó. |
| Phân công ban đầu | `TN-SM-A` / `TN-SM-01`, nguồn là phân công ca đã chấp nhận; hiệu lực `[07:00, 11:30)` ngày giả lập. |
| Nhận bàn giao | `TN-SM-02` đã nhận theo cơ chế phê duyệt, hiệu lực từ `2026-08-12T11:30:00+07:00`; giữ sự kiện bàn giao và khoảng trách nhiệm cũ. |
| Gửi lại | `REQ-SM-318`, khóa `OPEN-SM-A-071`, nguồn hệ thống quầy Sao Mây; lần gửi lại 07:10:05 trả `ENC-SM-318`. Nhật ký kỹ thuật có thể có nhiều dòng nhưng chỉ một sự kiện mở nghiệp vụ được chấp nhận. |
| Tài chính | Tham chiếu giao dịch tạm thu 300.000 đồng lúc 07:14, được lưu ở luồng tài chính riêng. Phân bổ người bệnh/bảo hiểm và viện phí cuối: chưa đủ dữ kiện, không điền suy đoán. |
| Kiểm toán và quyền | Tra được người thao tác, nguồn chứng cứ, phiên bản quy tắc, kết quả từng yêu cầu; tiếp nhận chỉ thấy dữ liệu cần cho nhiệm vụ, không tự có quyền xem nội dung kết quả. |

**Tiêu chí chấp nhận Given–When–Then:**

| Mã | Given: điều kiện đã có | When: tác động kiểm thử | Then: bằng chứng đạt |
|---|---|---|---|
| AC-01 | Hai lịch đã được xác minh cùng lần đến; `RCP-SM-071` đủ chứng cứ, phân công và quyền hợp lệ. | Chấp nhận yêu cầu mở theo `OPEN-SM-v3`. | Có đúng `ENC-SM-318`, sự kiện và phân công nhất quán; lịch trùng có dấu vết xử lý riêng. |
| AC-02 | Yêu cầu đã thành công, nguồn và khóa còn trong phạm vi/thời hạn xử lý gửi lại. | Gửi lại cùng khóa, cùng nội dung nghiệp vụ. | Trả cùng mã lượt; số lượt và số sự kiện mở nghiệp vụ không tăng, vẫn giữ nhật ký lần gửi lại. |
| AC-03 | Nguồn và khóa như AC-02. | Gửi lại nhưng đổi hồ sơ hoặc chứng cứ tiếp nhận. | Trả xung đột, không sửa ngầm lượt cũ; đưa việc cho người có quyền, không lộ dữ liệu ngoài quyền. |
| AC-04 | Phân công cũ hợp lệ, người mới đã nhận bàn giao hiệu lực 11:30. | Tra trách nhiệm ở 11:29:59, 11:30 và lúc mở 07:10. | Lần lượt trả `TN-SM-01`, `TN-SM-02`, `TN-SM-01`; thời điểm ghi nhận sự kiện mở không đổi. |
| AC-05 | Biến thể nhập bù độc lập: phiếu xác nhận 07:10, hệ thống ghi 07:42:16. | Đối soát phiếu, yêu cầu và lượt ứng viên trước khi nhập. | Lưu hai thời điểm, độ trễ 32 phút 16 giây và tác nhân tương ứng; nếu kênh khác đã tạo lượt thì nối chứng cứ theo quyền thay vì tạo thêm. |
| AC-06 | Chưa có phân công hợp lệ hoặc chưa đủ căn cứ phân xử trùng. | Xử lý phần hành chính thiếu dữ kiện. | Tạo việc ngoại lệ, chuyển đầu mối dự phòng đã nhận trực hoặc dùng phiếu dự phòng nếu thiếu cấu hình; không báo hoàn tất thông thường sai sự thật, không trì hoãn chăm sóc. |

**Bốn lựa chọn thiết kế và lý do:**

1. **Gắn mốc mở với sự kiện, không với khoản thu:** cho phép tái dựng lần tiếp nhận và tránh đếm người nộp tiền như lượt mới; tài chính vẫn phải đối soát nghĩa vụ riêng.
2. **Giữ hai dấu thời gian:** báo cáo theo lúc xảy ra và kiểm tra chậm nhập cho ra hai câu trả lời khác nhau. Biến thể mất mạng không được ghi ngược thời gian hệ thống để che độ trễ.
3. **Phân công theo khoảng hiệu lực và chứng cứ nhận bàn giao:** truy được ai theo dõi ngoại lệ tại từng thời đoạn; không biến người nhập bù thành chủ trách nhiệm quá khứ.
4. **Kết hợp chống gửi lại với xác minh lần tiếp nhận:** khóa kỹ thuật xử lý lần gửi lại cùng yêu cầu; trường hợp hai khóa khác nhau cần đối chiếu nghiệp vụ. Nếu hai yêu cầu mới đến đồng thời cho cùng lần tiếp nhận đã xác minh, cơ chế ghi phải phát hiện xung đột trước khi báo thành công hai lượt; không thay bằng ràng buộc một người/một ngày.

Nguồn tham khảo giúp phân biệt dấu thời gian hoạt động với dấu ghi nhận và truy nguồn phiên bản là [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) và [Provenance](https://hl7.org/fhir/R4/provenance.html). Các tên trường, cơ chế bàn giao và `OPEN-SM-v3` trong sản phẩm mẫu là thiết kế nghiệp vụ giả lập, không phải phép ánh xạ FHIR đã được kiểm chứng.

## 11. Câu hỏi cần làm rõ với cơ sở và bên tích hợp

1. Trong từng loại tiếp nhận, sự kiện nào là mốc mở hành chính? Ai phê duyệt và quản lý phiên bản quy tắc?
2. Chứng cứ tối thiểu nào được chấp nhận? Những dữ kiện nào được để tạm thiếu mà không cản trở luồng phục vụ độc lập?
3. Người chịu trách nhiệm được phân theo cơ sở, quầy, ca hay loại tiếp nhận? Khi không có người hợp lệ, ai trực dự phòng và đã nhận trách nhiệm bằng cơ chế nào?
4. Khi nhập bù, ai được xác nhận thời điểm xảy ra? Độ chính xác và nguồn thời gian được lưu ra sao?
5. Khi hai kênh đồng thời mở cùng lần tiếp nhận, cách nhận diện và phân xử là gì? Ai có quyền xác nhận hai lượt độc lập?
6. Sau khi mở nhầm, những liên kết nào cần rà soát? Phạm vi dữ liệu nào mỗi bên được phép xem và sửa?
7. Các báo cáo đếm lượt theo thời điểm xảy ra, thời điểm ghi nhận hay giá trị đã hiệu chỉnh? Cách thông báo khi số liệu thay đổi sau đối soát là gì?
8. Khi hủy sau thu tiền hoặc khi kết quả được hiệu chỉnh, ai sở hữu phần việc tương ứng? Chứng cứ nào xác nhận đã hoàn tất mà không dùng trạng thái lượt để suy đoán?

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy giờ hẹn, lấy số hay giờ tạm thu làm mốc mở. | Tiện dùng trường sẵn có nhưng đếm sai lần tiếp nhận và sai chỉ số thời gian. | Sai: mở 07:14 vì có tiền. Đúng: theo `RECEPTION_CONFIRMED` lúc 07:10 cùng chứng cứ; thu tiền là sự kiện riêng. |
| Nhập bù rồi đặt cả hai dấu thời gian bằng giờ trên phiếu. | Mất khả năng biết dữ liệu được ghi lúc nào, che độ trễ và sai đối soát báo cáo. | Giữ `occurred_at` theo chứng cứ, `recorded_at` theo lúc lưu bền vững; lưu nguồn, độ chính xác và chế độ nhập bù. |
| Gắn người nhập bù hoặc tài khoản tích hợp làm chủ trách nhiệm quá khứ. | Nhầm tác nhân ghi dữ liệu với phân công, dẫn đến truy trách nhiệm sai ca. | Tra lịch sử phân công tại lúc xảy ra; lưu người nhập riêng. Nếu thiếu lịch sử, tạo ngoại lệ cần xác minh, không tự điền tên. |
| Đổi tên chủ trách nhiệm ngay khi đã gửi thông báo bàn giao. | Thông báo có thể chưa được đọc; đầu việc ngoại lệ bị bỏ trống hoặc giao cho người chưa nhận. | Ghi cơ chế chấp nhận và thời điểm hiệu lực; nếu chưa nhận, dùng trách nhiệm cũ hoặc đầu mối dự phòng theo quy trình đã duyệt. |
| Mỗi lịch hẹn hay mỗi lần hết thời gian chờ đều tạo lượt mới. | Một lần đến bị nhân đôi, luồng kết quả và viện phí dễ gắn nhầm. | Xác minh lần tiếp nhận; tra yêu cầu trước khi tạo lại, gửi lại cùng khóa/nội dung trong phạm vi hợp đồng, trả cùng mã lượt. |
| Chặn mọi lượt thứ hai của cùng hồ sơ trong một ngày. | Dùng điều kiện chống trùng quá rộng làm mất lượt độc lập hợp lệ. | Đối chiếu lần đến, sự kiện, phạm vi và chứng cứ; người có quyền phân xử. Chỉ chặn trùng theo phạm vi nghiệp vụ đã thống nhất. |
| Đánh dấu hoàn tất bình thường dù thiếu phân công, hoặc giữ người bệnh chờ sửa cấu hình. | Che lỗi vận hành hoặc biến hành chính thành cổng cản trở chăm sóc. | Dùng nhánh ngoại lệ có đầu mối/phiếu dự phòng, ghi sự cố và phần còn thiếu; luồng chăm sóc độc lập vẫn thực hiện theo quy trình cơ sở. |

## Bài thực hành

Các bài dưới đây là bốn ca **độc lập**; không cộng số lượt, khoản thu hoặc thời gian của bài này sang bài khác.

### Bài 1: phân loại mốc mở

Cơ sở giả lập vẫn dùng `OPEN-SM-v3`. Một người đến lúc 08:00, lấy số lúc 08:02, được xác nhận tiếp nhận có chứng cứ lúc 08:09 và nộp tạm thu lúc 08:15. Hệ thống lưu sự kiện xác nhận lúc 08:09:03. Phân công hành chính có hiệu lực đã được xác minh.

Đầu ra: bảng gồm mốc mở, thời điểm ghi nhận, căn cứ mở, độ trễ ghi nhận và những kết luận tài chính chưa được phép đưa ra. Nêu cách lưu sự kiện đến nếu muốn đo thời gian từ lúc đến đến khi hoàn tất tiếp nhận; giả định các giờ trên đủ chính xác, cùng ngày và múi giờ `+07:00`.

### Bài 2: bàn giao và nhập bù

Phiếu dự phòng giả lập ghi xác nhận tiếp nhận lúc 11:20, cùng ngày và múi giờ `+07:00`. `TN-SM-01` phụ trách đến 11:30, sau đó bàn giao hợp lệ cho `TN-SM-02`. Dữ liệu được hệ thống lưu bền vững lúc 11:45, do `TN-SM-04` nhập; phiếu đủ chứng cứ nhưng đề không cho mã người đã ký xác nhận trên phiếu.

Đầu ra: xác định người nhập, chủ trách nhiệm tại mốc mở, chủ trách nhiệm hiện tại lúc 11:45, hai dấu thời gian và độ trễ. Ghi riêng dữ kiện người xác nhận còn cần tra. Giải thích vì sao không thay thời điểm ghi nhận bằng 11:20 hoặc dùng người nhập làm chủ trách nhiệm mặc định.

### Bài 3: hai yêu cầu không cùng khóa

Hai quầy tạo hai yêu cầu khác khóa cho cùng hồ sơ vào 09:20 và 09:21. Chưa đủ thông tin để biết đây là cùng một lần đến hay hai lần tiếp nhận độc lập; chưa có quyết định của người được phân quyền xử lý nghi trùng.

Đầu ra: lập bảng hai nhánh quyết định “cùng lần tiếp nhận” / “hai lần độc lập”, nêu chứng cứ cần đối chiếu, vai trò quyết định và đầu việc tạm khi chưa đủ căn cứ. Không dùng “trùng người, trùng ngày” làm kết luận; không tự gộp hồ sơ; không để xác minh hành chính trì hoãn chăm sóc.

### Bài 4: thiết kế nghiệm thu gửi lại và sửa sai

Ca giả lập riêng tại `SM-B`: sự kiện `RCP-SM-B-901` có đủ quyền, chứng cứ, phân công và đúng phạm vi quy tắc được phê duyệt. Yêu cầu khóa `K-B-901` đã tạo `ENC-SM-B-901` nhưng màn hình mất phản hồi. Lần gửi lại thứ nhất dùng cùng nguồn, khóa và nội dung trong thời hạn lưu khóa; lần gửi lại thứ hai vẫn khóa đó nhưng đổi sang hồ sơ khác. Sau đối soát, chứng cứ có duyệt cho thấy giờ xảy ra ban đầu 13:05 phải là 13:04; hệ thống đã ghi sự kiện ban đầu lúc 13:05:03, người có quyền ghi hiệu chỉnh lúc 13:20. Tất cả thời điểm cùng ngày, múi giờ `+07:00`; chưa phát sinh chứng cứ tài chính hay kết quả.

Đầu ra: viết bốn tiêu chí Given–When–Then cho gửi lại đúng, xung đột nội dung, hiệu chỉnh có lưu vết và truy cập nhật ký. Kèm bộ trường hiệu chỉnh tối thiểu để phân biệt bản gốc, giá trị hiện hành và lần ghi hiệu chỉnh; nêu những gì không được tự thay đổi ở lịch hẹn, kết quả và nghĩa vụ viện phí.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Mốc mở/`occurred_at` là 08:09; `recorded_at` là 08:09:03; độ trễ ghi nhận là 3 giây. Căn cứ là xác nhận tiếp nhận có chứng cứ theo `OPEN-SM-v3` và phân công có hiệu lực, không phải giờ lấy số hay tạm thu. Không kết luận viện phí cuối, phần người bệnh/bảo hiểm chịu hoặc đã thanh toán đủ. Muốn đo từ khi đến phải giữ sự kiện đến 08:00 kèm nguồn và độ chính xác; với các giả định trong đề, khoảng đến–xác nhận là 9 phút, khác 3 giây trễ ghi nhận và không phải thời gian chờ chăm sóc.

**Bài 2.** Người nhập là `TN-SM-04`; chủ trách nhiệm tại 11:20 là `TN-SM-01`, tại 11:45 là `TN-SM-02` vì đã có bàn giao hiệu lực. `occurred_at = 11:20`, `recorded_at = 11:45`, độ trễ là 25 phút. Tra chữ ký/mã người xác nhận trên phiếu để ghi `confirmed_by`, không suy từ người đang trực. Lùi giờ ghi nhận sẽ che quá trình nhập bù; lấy người nhập làm chủ trách nhiệm sẽ viết sai lịch sử phân công.

**Bài 3.** Cần đối chiếu chứng cứ xác nhận, mã lần đến/phiếu, nguồn yêu cầu, cơ sở, phạm vi tiếp nhận và các lượt ứng viên trong quyền. Không đủ căn cứ thì chuyển người được phân quyền phân xử, giao đầu mối hành chính tạm hoặc phiếu dự phòng theo chính sách; không tự tuyên bố đã có hai lượt hợp lệ.

| Kết quả xác minh | Quyết định và chứng cứ |
|---|---|
| Cùng lần tiếp nhận | Dùng lượt hợp lệ đã có hoặc chỉ mở một lượt khi chưa có; nối yêu cầu và chứng cứ theo quyền, giữ lý do. Nếu đã lỡ sinh hai lượt, chuyển quy trình xử lý trùng có phê duyệt và rà soát liên kết, không tự xóa/gộp. |
| Hai lần tiếp nhận độc lập | Có thể chấp nhận hai lượt nếu từng lượt đủ điều kiện theo quy tắc; lưu căn cứ phân biệt do người có quyền xác nhận. |

Hai khóa khác nhau chỉ loại trừ trường hợp gửi lại cùng khóa, không chứng minh hai lần đến. Việc phân xử không được cản luồng chăm sóc độc lập.

**Bài 4.** Một bộ tiêu chí đạt có thể là:

1. Given đã tạo `ENC-SM-B-901`, When gửi lại cùng nguồn/khóa/nội dung trong thời hạn, Then trả cùng mã và không thêm sự kiện mở nghiệp vụ, nhưng giữ nhật ký lần gửi lại.
2. Given khóa đã dùng, When nội dung đổi hồ sơ, Then báo xung đột và không đổi hồ sơ của lượt cũ hoặc tạo lượt mới qua đường gửi lại.
3. Given chứng cứ hiệu chỉnh có duyệt, When người có quyền ghi lúc 13:20, Then giữ sự kiện gốc và tạo hiệu chỉnh trỏ về nó; giá trị xảy ra hiện hành là 13:04, giá trị gốc 13:05 vẫn truy được. `recorded_at` gốc 13:05:03 không bị đổi; lần hiệu chỉnh có dấu ghi nhận 13:20 riêng. Báo cáo nêu rõ dùng giá trị gốc hay đã hiệu chỉnh.
4. Given vai trò tiếp nhận chỉ cần kết quả xử lý, When yêu cầu đọc nhật ký chi tiết ngoài quyền, Then từ chối truy cập phần đó và ghi dấu quyết định; người kiểm toán được phân quyền có thể xem lịch sử cần thiết.

Bộ trường tối thiểu: mã hiệu chỉnh, `corrects_event_id`, trường được sửa, giá trị cũ/mới, lý do, mã chứng cứ, người yêu cầu/người phê duyệt/người ghi theo quyền và thời điểm ghi hiệu chỉnh. Không sửa dấu ghi nhận gốc hay ngầm lan thay đổi sang lịch hẹn, kết quả hoặc phân bổ viện phí; các đối tượng đó cần sự kiện, quyền và chứng cứ riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thời điểm đến cơ sở và thời điểm mở lượt không luôn trùng nhau?
2. Trong phạm vi nào hai lịch hẹn có thể dẫn tới một lượt? Vì sao không biến điều đó thành quy tắc một-một cho mọi cơ sở?
3. Điều gì phân biệt `recorded_at` với `occurred_at` khi nhập bù hoặc sửa sai?
4. Thông báo bàn giao đã gửi có đủ chứng minh người mới chịu trách nhiệm không? Cần tra thêm gì?
5. Vì sao cùng hồ sơ và cùng ngày chưa đủ để từ chối một lượt mới?
6. Có nhiều dòng nhật ký gửi lại thì có phải đã mở nhiều lượt không? Cần đếm đối tượng nào?
7. Tại sao khoản tạm thu không chứng minh phần bảo hiểm phải thanh toán và mở lượt không cho phép xem toàn bộ kết quả?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Sự kiện đến chỉ chứng minh đã xuất hiện; mốc mở theo sự kiện và điều kiện cơ sở phê duyệt. Sao Mây chọn xác nhận tiếp nhận có chứng cứ, nên phải lưu hai sự kiện riêng nếu muốn đo khoảng giữa chúng.
2. Khi đã xác minh hai lịch là trùng cho cùng lần tiếp nhận trong phạm vi `OPEN-SM-v3`, không cần tạo hai lượt. Phạm vi và mức tổng hợp lượt khác nhau giữa cơ sở/quy trình, không suy rộng từ ca Sao Mây sang mọi mô hình FHIR.
3. `occurred_at` mô tả lúc sự kiện xảy ra theo chứng cứ; `recorded_at` gốc mô tả lúc hệ thống lưu bền vững sự kiện đó. Nhập bù giữ cả hai; hiệu chỉnh tạo dấu ghi riêng và liên kết bản gốc, không viết đè giờ ghi gốc.
4. Chưa đủ. Cần chứng cứ người mới đã nhận theo cơ chế đã duyệt và thời điểm hiệu lực; nếu chưa hoàn tất phải áp dụng trách nhiệm cũ/dự phòng đúng quy trình thay vì để khoảng trống.
5. Có thể có hai lần tiếp nhận độc lập hợp lệ. Phải đối chiếu lần đến, phạm vi và chứng cứ; chặn theo người/ngày quá rộng sẽ loại nhầm lượt thật.
6. Không. Đếm mã lượt và sự kiện mở nghiệp vụ được chấp nhận, đồng thời dùng nhật ký để truy các lần gửi kỹ thuật; một yêu cầu có thể được nhiều thành phần ghi log.
7. Tạm thu chỉ là giao dịch, chưa xác định nghĩa vụ từng bên hoặc chấp nhận của bảo hiểm. Quyền xem kết quả gắn với vai trò, nhiệm vụ và chính sách truy cập riêng; quyền mở lượt không bao hàm quyền đọc mọi nội dung.

</details>

## Checklist nghiệm thu

- [ ] Quy tắc mở có mã, phiên bản, thời gian hiệu lực, phạm vi và người phê duyệt.
- [ ] Mốc mở đối chiếu được với sự kiện xác nhận và chứng cứ; không dùng giờ hẹn, lấy số hay thu tiền thay thế.
- [ ] Hồ sơ, lịch hẹn, lượt, yêu cầu dịch vụ và kết quả giữ mã/vòng đời riêng; lịch trùng được xử lý có lưu vết.
- [ ] Lưu riêng thời điểm xảy ra và ghi nhận, múi giờ, nguồn và mức chính xác; thử được nhánh nhập bù.
- [ ] Hiệu chỉnh giữ giá trị gốc, giá trị mới, lý do, chứng cứ, quyền phê duyệt và dấu ghi hiệu chỉnh.
- [ ] Người mở/xác nhận, người nhập bù và chủ trách nhiệm được phân biệt; truy được chủ trách nhiệm tại lúc xảy ra.
- [ ] Bàn giao có chứng cứ nhận và thời điểm hiệu lực; tại biên ca không chồng trách nhiệm chính hoặc để trống ngoài quy trình dự phòng.
- [ ] Gửi lại cùng nguồn/khóa/nội dung trong hợp đồng không tăng lượt; cùng khóa khác nội dung trả xung đột, không sửa ngầm.
- [ ] Hai yêu cầu khác khóa hoặc đến đồng thời được kiểm tra theo lần tiếp nhận; không chặn mọi lượt cùng người/cùng ngày.
- [ ] Mất mạng, thiếu định danh/phân công và chưa phân xử trùng có đầu mối hành chính hoặc phiếu dự phòng; không trì hoãn chăm sóc.
- [ ] Giao diện và nhật ký chỉ hiện dữ liệu trong quyền; người làm báo cáo không tự được mở nội dung kết quả.
- [ ] Tạm thu, hủy/hoàn tiền và phân bổ người bệnh/bảo hiểm có chứng cứ riêng; đóng/mở lượt không tự đổi nghĩa vụ hay phiên bản kết quả.

## 12. Tóm tắt ứng dụng

Một lượt mở đúng về nghiệp vụ cần trả lời được: **vì sự kiện nào, theo quy tắc phiên bản nào, dựa trên chứng cứ gì, xảy ra khi nào, được ghi khi nào và ai chịu trách nhiệm hành chính trong từng khoảng thời gian**.

Khi các câu hỏi đó được tách rõ, hệ thống có thể chống tạo trùng, xử lý nhập bù và bàn giao có lưu vết. Các công việc lịch hẹn, hồ sơ người bệnh, yêu cầu dịch vụ, kết quả và viện phí vẫn giữ vòng đời, quyền truy cập và chứng cứ riêng; không ép chúng cùng thay đổi chỉ vì lượt đã được mở.

## Tài liệu tham khảo

Các nguồn dưới đây được mở đối chiếu ở bản **HL7 FHIR R4 v4.0.1**; tên trường và chính sách Sao Mây là mô hình học tập, không phải chỉ thị triển khai, quy định pháp lý hay hướng dẫn chuyên môn.

1. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): tra mục Scope and Usage, Boundaries and Relationships để phân biệt lượt với lịch hẹn và xác định giới hạn khi chuẩn hóa mốc bắt đầu theo quy trình cơ sở.
2. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): tra quan hệ kế hoạch đặt lịch với lượt phát sinh; dùng để tránh áp đặt quan hệ một lịch–một lượt cho mọi tình huống.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra `period`, `recorded`, `agent`, kết quả sự kiện và giới hạn truy cập nhật ký; phân biệt dấu hoạt động với dấu ghi nhận, nhiều dòng log với số lượt.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra nguồn tạo/hiệu chỉnh phiên bản, `target`, hoạt động và tác nhân để thiết kế truy nguồn chứng cứ, không xóa lịch sử khi sửa dữ liệu.
