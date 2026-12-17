# Đánh dấu vắng hẹn sau khi hết thời hạn xác nhận đến

> **Trọng tâm bài học:** Đặc tả quyết định vắng hẹn dựa trên đúng lần hẹn, cửa sổ đến và tập bằng chứng đã đối soát, thay vì chỉ dựa vào đồng hồ hoặc phản hồi tin nhắn. **Nguyên tắc cốt lõi:** Chỉ ghi vắng khi lịch còn hiệu lực, đủ hạn, đủ nguồn và các điều kiện vẫn đúng tại lúc ghi; bằng chứng bổ sung phải dẫn tới bản sửa có lưu vết, không tự gây tác động tài chính.

Mọi cơ sở, mã, thời điểm, quy tắc và khoản tiền bên dưới đều là giả lập để kiểm thử nghiệp vụ, không phải chính sách y tế, bảo hiểm hay quy định thu phí thực tế. Bài không suy luận tình trạng sức khỏe, không hướng dẫn chẩn đoán hoặc điều trị.

## Mục tiêu học tập

- Phân biệt xác nhận sẽ tham dự với bằng chứng đã có mặt tại điểm tiếp nhận.
- Xác định mốc xét, cửa sổ đến và khoảng chờ đồng bộ trên cùng một trục thời gian có múi giờ.
- Lập bảng quyết định loại trừ lịch hủy, lịch cũ đã được thay, lượt đã đến và trường hợp thiếu dữ liệu.
- Mô tả cách xử lý cập nhật đồng thời, bằng chứng đến muộn và sửa nhãn mà không xóa lịch sử.
- Đối chiếu báo cáo vắng hẹn mà không đếm trùng lịch đổi, không tự sinh phí hoặc yêu cầu bảo hiểm.

## 1. Bối cảnh và phạm vi áp dụng

Người phân tích cần đặc tả được một quyết định có thể giải thích: **lịch nào, phiên bản nào, đến hạn nào, đã kiểm tra những nguồn nào và vì sao được đánh dấu vắng hẹn**. Một tác vụ chạy quá giờ không tự nó chứng minh người bệnh không đến.

Kiến thức BA nền tảng không được trình bày lại ở đây. Trọng tâm là dữ liệu và ngoại lệ của luồng thay đổi lịch tại cơ sở y tế giả lập.

## 2. Vắng hẹn là kết luận về một lần hẹn, không phải về con người

### 2.1. Tách các đối tượng dễ bị nhập làm một

| Đối tượng | Ý nghĩa trong bài | Khi vắng hẹn có tự thay đổi không? |
|---|---|---|
| Hồ sơ người bệnh `patient_id` | Liên kết định danh người sử dụng dịch vụ | Không khóa hồ sơ, không gộp hồ sơ, không gán nhãn vĩnh viễn cho người bệnh |
| Lịch hẹn `appointment_id` | Cam kết thời gian, cơ sở, bên tham gia của một lần hẹn | Là đối tượng được đánh giá; phải chỉ rõ phiên bản thời gian |
| Khung lịch `slot_id` | Năng lực có thể phân bổ | Có quy tắc giải phóng riêng; nhãn vắng không cho phép đặt chồng tự động |
| Lượt tiếp nhận/lượt khám `encounter_id` | Ghi nhận quá trình phục vụ thực tế hoặc bản ghi chuẩn bị theo mô hình hệ thống | Không tạo lượt đã phục vụ chỉ vì chạy tác vụ vắng hẹn; bản ghi chuẩn bị chưa chứng minh đã đến |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ, nếu đã có trong luồng khác | Không bị hủy chỉ bằng thao tác đánh dấu vắng |
| Kết quả dịch vụ | Sản phẩm đầu ra có nguồn gốc và phiên bản | Không được tạo, xóa hoặc sửa bởi tác vụ đánh dấu vắng |
| Hồ sơ tài chính | Khoản thu, công nợ, hoàn tiền, phân bổ bên trả | Không tự khấu trừ hay chuyển trách nhiệm thanh toán |

FHIR R4 mô tả `Appointment` là một lần hẹn có thời gian và có thể dẫn tới một hoặc nhiều `Encounter`. Điều này hỗ trợ việc giữ lịch hẹn và lượt phục vụ thành các đối tượng riêng, thay vì dùng chung một trạng thái cho tất cả. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html)

Nếu hồ sơ trùng định danh được phát hiện, đưa về luồng xác minh và gộp có phê duyệt của con người. Không gộp tự động để tìm bằng chứng đến. Trong thời gian chưa xác minh liên kết lịch với đúng người, chặn kết luận tự động.

### 2.2. Ba tín hiệu không tương đương

1. **Xác nhận sẽ tham dự:** người bệnh bấm “Tôi sẽ đến” hôm trước. Lịch vẫn chưa có bằng chứng hiện diện.
2. **Đã đến:** quầy hoặc thiết bị tiếp nhận có quyền ghi nhận sự có mặt và gắn đúng lịch.
3. **Hoàn tất thủ tục tiếp nhận:** các bước hành chính của điểm tiếp nhận đã hoàn tất. Có thể xảy ra sau khi người bệnh đã chờ một thời gian.

FHIR R4 phân biệt các trạng thái `booked`, `arrived`, `checked-in`, `fulfilled`, `cancelled` và `noshow`. Bài học chỉ dùng những khái niệm này để đối chiếu ý nghĩa, không xem FHIR là quy định về số phút chờ. [HL7 FHIR R4: AppointmentStatus](https://hl7.org/fhir/R4/valueset-appointmentstatus.html)

Trong tên bài, **“hết thời hạn xác nhận đến” là hết thời hạn ghi nhận đã có mặt**, không phải hết hạn trả lời tin nhắn nhắc lịch. Tin nhắn không được giao, người bệnh không mở ứng dụng hoặc không bấm nút xác nhận đều không đủ để kết luận vắng hẹn.

## 3. Hợp đồng thời gian giả lập

### 3.1. Một cấu hình duy nhất dùng xuyên suốt ví dụ

Cơ sở giả lập `CS-MO-PHONG-A` dùng cấu hình `NS-DEMO-v3` cho lịch tại quầy trực tiếp. Lịch `LH-901`, người bệnh giả lập `NB-701`, có giờ bắt đầu:

```text
scheduled_start = 2027-01-12T09:00:00+07:00
arrival_open    = 2027-01-12T08:30:00+07:00
arrival_cutoff  = 2027-01-12T09:20:00+07:00
sync_wait      = 5 phút
first_evaluate = 2027-01-12T09:25:00+07:00
```

Các quy ước của bài:

- Bằng chứng đến trong khoảng **[08:30:00, 09:20:00]**, kể cả hai đầu, được phân loại đến trong cửa sổ của ví dụ.
- Tác vụ chỉ bắt đầu được xét vắng khi `evaluated_at >= first_evaluate`. Đúng 09:25:00 được xét nếu mọi điều kiện khác đã đủ; 09:24:59 chưa được xét.
- Năm phút là khoảng chờ để tập hợp dữ liệu, **không kéo dài giờ đến trong cửa sổ từ 09:20 thành 09:25**.
- Có bằng chứng thực sự đến lúc 09:22 thì đã biết người bệnh có mặt nhưng đến sau cửa sổ. Đưa sang xử lý đến muộn; không kết luận “không đến” chỉ do đã quá 09:20.
- Một sự kiện có giờ trước 08:30, sai ngày hoặc lệch đồng hồ không được tự động coi là có mặt cho `LH-901`. Nếu có khả năng liên quan, cần đối soát và chặn nhãn tự động trong lúc xác minh.

Cấu hình khác có thể chọn cửa sổ khác. BA phải ghi rõ nơi áp dụng, loại lịch, phiên bản và thời điểm hiệu lực, không biến ví dụ 20 phút và 5 phút thành mặc định cho cơ sở thật.

### 3.2. Hai thời điểm của một bằng chứng

| Trường | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| `occurred_at` | Người bệnh được nguồn có thẩm quyền ghi nhận có mặt khi nào? | 09:18 |
| `received_at` | Hệ thống tập trung nhận sự kiện khi nào? | 09:24 |
| `evaluated_at` | Quyết định đã sử dụng dữ liệu nhìn thấy tại lúc nào? | 09:25 |
| `recorded_at` của quyết định | Quyết định được lưu khi nào? | 09:25:01 |

Sự kiện xảy ra lúc 09:18 nhưng nhận lúc 09:24 vẫn thuộc cửa sổ. Dùng `received_at` làm giờ có mặt sẽ gán sai “đến muộn”. Tuy vậy, không được tin mọi `occurred_at` do thiết bị tự khai: phải biết nguồn, quyền ghi, sai lệch đồng hồ và trạng thái xác minh.

Phải lưu ngày đầy đủ, độ chính xác và múi giờ, không so sánh chuỗi “09:20” tách rời ngày. Cấu hình thay đổi sau khi lịch đã đến hạn không được âm thầm áp dụng ngược; tái tính quá khứ phải có phạm vi, lý do và phiên bản báo cáo riêng.

## 4. Kiểm tra bằng chứng đã đến trước khi gán nhãn

### 4.1. Danh mục nguồn là một phần của đặc tả

Trong mô hình giả lập này, luồng quầy và kiosk là hai nguồn bằng chứng đến bắt buộc phải đối soát. Hệ thống lịch là nguồn có thẩm quyền về hủy/đổi lịch. Nếu một cơ sở không dùng kiosk, cấu hình của chính cơ sở đó phải xác nhận nguồn này không áp dụng; không được tùy ý bỏ qua lúc nguồn đang lỗi.

| Nguồn/tín hiệu | Giá trị sử dụng | Điều kiện tối thiểu |
|---|---|---|
| Quầy tiếp nhận | Bằng chứng có mặt khi nhân viên được phép xác nhận | Đúng lịch, người bệnh, cơ sở, ngày, người ghi và giờ sự kiện |
| Kiosk đã hoàn thành bước ghi nhận có mặt | Bằng chứng có mặt sau xác thực theo mô hình | Mã sự kiện duy nhất, gắn đúng lần hẹn, không chỉ mở màn hình hoặc quét thử |
| Hệ thống lịch có thẩm quyền | Kiểm tra lịch còn hiệu lực, lịch thay thế, bản sửa giờ | Đọc phiên bản mới nhất; không lấy bản cache cũ làm kết luận |
| Bản ghi lượt chuẩn bị trước | Gợi ý cần kiểm tra liên kết, chưa đủ để nói đã đến | Phải tìm sự kiện tiếp nhận thực; không suy từ việc có `encounter_id` |
| Cuộc gọi nói “tôi đang ở quầy” | Đầu mối xác minh | Tạo yêu cầu đối soát; chỉ nhân viên có quyền mới xác nhận bằng chứng đã đến |
| Đã đọc SMS, đã thanh toán trước, chấp nhận lịch | Không chứng minh hiện diện | Không dùng độc lập để chuyển sang đã đến hoặc vắng hẹn |

Khóa liên kết bằng chứng gồm `appointment_id`, người bệnh đã đối chiếu, cơ sở và phiên bản thời gian liên quan. Cùng người bệnh có hai lịch trong ngày không có nghĩa một lần quét kiosk hoàn thành cả hai. Sự kiện thiếu mã lịch được đưa vào hàng chờ ghép thủ công; nếu có khả năng thuộc lịch đang xét thì phải giữ lịch chờ xác minh.

Đối với nhiều người tham gia, phải biết vai trò nào vắng. Bài này chỉ xét người bệnh được hẹn. Việc nhân sự cơ sở không có mặt không được ghi thành người bệnh vắng hẹn.

### 4.2. Phân biệt “không có bằng chứng” và “không đọc được bằng chứng”

Một nguồn bắt buộc được coi là đủ dữ liệu cho lần xét khi:

- Nguồn đang hoạt động hoặc đã hoàn thành đối soát phần gián đoạn.
- Đã xác nhận xử lý dữ liệu ít nhất đến `arrival_cutoff` trong phạm vi cơ sở/thiết bị áp dụng.
- Không còn lô sự kiện đến đang tồn đọng hoặc lỗi liên kết có thể liên quan lịch đang xét.
- Không có sự kiện cần xác minh vì đồng hồ lệch, trùng người hay xung đột cơ sở.

Có thể lưu `processed_through` để biểu thị nguồn đã xử lý dữ liệu đến mốc nào. Đây là bằng chứng vận hành về độ đầy đủ tại lúc xét, không bảo đảm tuyệt đối rằng sau đó không bao giờ xuất hiện bản sửa hoặc sự kiện bổ sung.

Ví dụ: 09:25 kiosk báo chỉ đồng bộ đến 09:12. Kết quả đúng là **chờ đối soát nguồn**, không phải vắng hẹn. Chờ thêm năm phút mà kiosk vẫn lỗi cũng không biến dữ liệu thiếu thành dữ liệu đầy đủ. Cần cảnh báo hàng chờ cho người phụ trách; không đóng hàng loạt lịch để làm sạch màn hình.

## 5. Mô hình trạng thái tách lịch khỏi kết quả tham dự

Để phân tích rõ, bài dùng hai chiều nội bộ. Đây là thiết kế giả lập, không phải danh mục mã FHIR:

- `schedule_state`: `ACTIVE`, `CANCELLED`, `REPLACED`, `ENTERED_IN_ERROR`.
- `attendance_outcome`: `UNASSESSED`, `ARRIVED_IN_WINDOW`, `ARRIVED_LATE`, `NO_SHOW`, `UNDER_REVIEW`.

Thủ tục tiếp nhận có trạng thái riêng. `UNDER_REVIEW` là kết quả đang chờ đối soát, không phải đồng nghĩa với vắng. Hệ thống có thể giữ trạng thái tham dự đã xác nhận và đặt một cờ rà soát bổ sung, thay vì xóa thông tin “đã đến” trong lúc xử lý tranh chấp.

Không nên nhét mọi tổ hợp vào một danh sách tuyến tính. Khi ánh xạ sang FHIR, phải lập bảng chuyển đổi theo hồ sơ triển khai; không gửi `REPLACED` hay `UNDER_REVIEW` như thể đó là mã `Appointment.status` chuẩn.

```mermaid
flowchart TD
    A["Đọc lịch và phiên bản mới nhất"] --> B{"Còn hiệu lực cho lần hẹn này?"}
    B -->|Không: hủy, thay thế, ghi nhầm| X["Loại khỏi xét vắng"]
    B -->|Có| C{"Có bằng chứng đến đã xác minh?"}
    C -->|Trong cửa sổ| D["Giữ hoặc ghi đã đến trong cửa sổ"]
    C -->|Sau cửa sổ| E["Luồng tiếp nhận đến muộn"]
    C -->|Chưa có| F{"Đã đến first_evaluate?"}
    F -->|Chưa| G["Chưa đủ hạn"]
    F -->|Rồi| H{"Nguồn đầy đủ và không có tranh chấp?"}
    H -->|Không| I["Chờ đối soát, không gán vắng"]
    H -->|Có| J["Kiểm tra lại phiên bản trước khi ghi"]
    J --> K{"Dữ liệu vẫn không đổi?"}
    K -->|Không| A
    K -->|Có| L["Ghi NO_SHOW và bằng chứng quyết định"]
    L --> M["Nếu phát sinh chứng cứ mới: luồng sửa có lưu vết"]
```

### Bảng quyết định tối thiểu

Áp dụng từ trên xuống sau khi dữ liệu đã được xác minh; khi nguồn mâu thuẫn, chuyển rà soát thay vì cưỡng ép một dòng.

| Điều kiện quan sát | Kết quả |
|---|---|
| Lịch đã hủy hợp lệ hoặc bản cũ đã được thay thế | Không xét vắng lịch cũ |
| Lịch còn hiệu lực, bằng chứng đến hợp lệ trong cửa sổ | Đã đến; không đợi hết hạn để công nhận |
| Đã có mặt sau cửa sổ, liên kết lịch được xác minh | Luồng đến muộn; không tự cam kết còn năng lực tiếp nhận |
| Chưa có mặt, chưa tới `first_evaluate` | Chưa đủ hạn |
| Chưa có bằng chứng đến, nguồn thiếu hoặc còn yêu cầu đối soát | Chờ xác minh |
| Đủ hạn, đủ nguồn, không bằng chứng đến, không hủy/đổi, không tranh chấp | Được ghi `NO_SHOW` |
| Đã có `NO_SHOW` nhưng nhận bằng chứng mới | Mở sửa/đối soát; không xóa quyết định trước |

## 6. Quy trình vận hành từ danh sách ứng viên đến quyết định

### Bước 1: Tạo danh sách ứng viên

Lọc lịch tại đúng cơ sở, ngày hẹn, loại lịch và phiên bản cấu hình đã đến `first_evaluate`. Chưa được coi danh sách này là danh sách vắng. Lịch chờ xếp giờ chưa có mốc bắt đầu rõ không đủ đầu vào cho quy tắc của bài.

### Bước 2: Loại lịch không còn phải đến

Đọc trạng thái mới nhất và liên kết thay thế:

- Lịch đã hủy trước thời điểm đánh giá được loại khỏi luồng đánh dấu vắng. Hủy muộn có loại báo cáo riêng nếu cấu hình cần, không đổi thành vắng để phạt.
- Lịch đã đổi tạo lần hẹn mới: lịch cũ có `replaced_by`, không còn là ứng viên; lịch mới có thời hạn riêng.
- Nếu hệ thống giữ cùng ID khi đổi giờ: phải xác định phiên bản lịch áp dụng, vô hiệu hóa tác vụ dùng giờ cũ và tính lại theo giờ mới.
- Bản ghi nhập nhầm không được tạo nghĩa vụ tham dự. Việc xác nhận nhập nhầm cần quyền và lý do, không phải lối tắt để làm giảm tỷ lệ vắng.

Có yêu cầu hủy/đổi chưa được xử lý hoặc hai nguồn bất đồng thì giữ chờ đối soát. Không tự công nhận yêu cầu chưa được duyệt thành hủy thành công; cũng không phớt lờ nó rồi tự đánh dấu vắng.

### Bước 3: Hợp nhất bằng chứng đến

Đọc sự kiện quầy, kiosk và các yêu cầu đối soát còn mở. Loại bản gửi lại dựa trên mã sự kiện của nguồn, nhưng không xóa bản gốc. Phân biệt sự kiện đã bị thu hồi vì ghi nhầm với sự kiện vẫn còn hiệu lực. Giờ nhận sớm hơn không khiến nguồn đó luôn đúng hơn nguồn khác.

### Bước 4: Kiểm chứng độ đầy đủ

Lưu ảnh chụp thông tin nguồn tại lần xét: nguồn nào áp dụng, mốc đã xử lý, thời điểm nhận báo cáo tình trạng hoạt động nguồn và các lỗi tồn. Nếu thiếu một nguồn bắt buộc, trả kết quả có lý do `SOURCE_NOT_READY`; đẩy vào hàng chờ có người phụ trách.

### Bước 5: Ghi quyết định với kiểm tra phiên bản

Giữa lúc đọc lịch và lúc ghi, nhân viên có thể tiếp nhận người bệnh hoặc hoàn tất đổi lịch. Điều kiện ghi phải bảo đảm **toàn bộ đầu vào quyết định vẫn còn đúng tại ranh giới cam kết**: trạng thái lịch, phiên bản giờ, bằng chứng tham dự và các yêu cầu đang mở.

Ví dụ tác vụ đọc lịch phiên bản 8. Quầy ghi đã đến, tạo phiên bản 9. Tác vụ cố ghi vắng dựa trên phiên bản 8 phải bị từ chối do xung đột; sau đó đọc lại và kết thúc với đã đến. Không dùng “tác vụ hệ thống luôn thắng”.

Nếu bằng chứng được lưu ở luồng khác, chỉ kiểm tra phiên bản dòng lịch chưa đủ. Thiết kế phải có cơ chế phối hợp theo lịch, phiên bản tập bằng chứng hoặc hàng đợi xử lý thống nhất để sự kiện vừa nhận không bị bỏ qua trong cùng lần quyết định. Đây là yêu cầu cần kiểm thử cùng nhóm kỹ thuật, không phải lời hứa rằng quét dữ liệu một lần sẽ hết tranh chấp.

Tính nhất quán còn bao gồm trạng thái nguồn và yêu cầu đối soát: nếu chúng thay đổi trước lúc ghi thì không được giữ kết luận dựa trên ảnh chụp cũ. Khi triển khai trao đổi FHIR, mục *Managing Resource Contention* mô tả cập nhật theo phiên bản để tránh ghi đè. Cơ chế đó cho một tài nguyên không tự bảo đảm nhất quán giữa lịch và kho bằng chứng riêng; cần xác nhận khả năng hỗ trợ của hệ thống và kiểm thử phạm vi phối hợp. [HL7 FHIR R4: RESTful API](https://hl7.org/fhir/R4/http.html)

### Bước 6: Phát hành sự kiện và theo dõi ngoại lệ

Sau khi lưu thành công, phát sự kiện nghiệp vụ duy nhất `AttendanceMarkedNoShow` có mã quyết định. Tác vụ chạy lại không sinh thêm quyết định tương đương, không gửi trùng thông báo và không tính thêm một lần vắng.

Không gửi thông báo cho người bệnh chỉ vì đã lập danh sách ứng viên. Nếu hệ thống có luồng thông báo đã được cho phép riêng, thông điệp phải đúng mức chắc chắn và có đường yêu cầu sửa; trước lúc gửi cần kiểm tra quyết định còn là bản hiện hành. Nội dung nhắc lịch không chứa thông tin dịch vụ nhạy cảm không cần thiết. Bài này không thực hiện gửi thông báo ra ngoài.

## 7. Sản phẩm mẫu: dữ liệu đến muộn và lịch đã đổi

### 7.1. Dữ kiện ban đầu

Ngày giả lập 12/01/2027, mọi giờ dùng UTC+07:00, cấu hình `NS-DEMO-v3`. Bốn lịch ban đầu đều bắt đầu lúc 09:00, trừ lịch mới được ghi rõ khác giờ.

| Lịch | Hồ sơ giả lập | Dữ kiện cần đối soát |
|---|---|---|
| `LH-901` | `NB-701` | Quầy xác nhận đến lúc 09:18, hệ thống trung tâm nhận lúc 09:24 |
| `LH-902` | `NB-702` | Đổi hợp lệ lúc 08:50 sang `LH-912` bắt đầu 14:00; lịch cũ đánh dấu đã được thay |
| `LH-903` | `NB-703` | Không thấy bằng chứng có mặt; ban đầu các nguồn báo đã xử lý tới 09:20 |
| `LH-904` | `NB-704` | Kiosk thuộc phạm vi phục vụ bị gián đoạn, chỉ xác nhận đồng bộ tới 09:12 |

`LH-912` có cửa sổ tương ứng 13:30 đến 14:20, sớm nhất được xét lúc 14:25. Không mang thời hạn 09:25 của lịch cũ sang lịch mới.

**Giả định phạm vi nguồn để ca tự nhất quán:** danh mục tiếp nhận có thẩm quyền quy định `LH-901` và `LH-903` chỉ dùng quầy/kiosk khu A; `LH-904` dùng quầy/kiosk khu B. Lúc 09:25, mọi nguồn bắt buộc khu A báo xử lý hết đến 09:20, còn kiosk khu B mới đến 09:12. Bằng chứng của khu B không thể thuộc các lịch khu A theo cấu hình phân tuyến đã xác minh. Nếu thực tế có tiếp nhận chéo khu hoặc không chứng minh được giới hạn này, lỗi khu B cũng chặn xét tự động `LH-903`; không được chia phạm vi tùy tiện chỉ để ghi được vắng.

Sự kiện đến của `LH-901` mang mã `EV-901-A`. Bản bổ sung cho `LH-903` mang mã `EV-903-A`, xảy ra 09:19 và nhận lần đầu lúc 09:32. Ngoài việc đổi `LH-902` đã hoàn tất, không có yêu cầu hủy/đổi hay tranh chấp liên kết còn mở; liên kết định danh và quyền thao tác hợp lệ tại lúc ghi, trừ các nhánh kiểm thử thay thế bên dưới.

### 7.2. Chạy lúc 09:25

- `LH-901`: sự kiện nhận 09:24 đã có trước lần xét; dùng giờ xảy ra 09:18. Kết quả `ARRIVED_IN_WINDOW`. Không ghi vắng.
- `LH-902`: lịch cũ đã được thay; loại khỏi danh sách. `LH-912` chưa tới hạn. Không tạo hai cơ hội vắng cho cùng lần đổi.
- `LH-903`: tại dữ liệu đang có, lịch còn hiệu lực, không tranh chấp, các nguồn đáp ứng cấu hình. Ghi quyết định `DEC-903-1`, kết quả `NO_SHOW` và lưu thông tin nguồn đã kiểm tra.
- `LH-904`: chờ đối soát do kiosk thiếu dữ liệu; không suy rằng không đến. Đưa vào hàng chờ của giám sát tiếp nhận.

Điểm thiết kế quan trọng: danh sách ứng viên có thể có bốn lịch, nhưng chỉ một lịch được ghi vắng. Tác vụ không được cập nhật cả danh sách bằng một lệnh không kiểm tra từng lịch.

### 7.3. Bổ sung lúc 09:32

Một lô đã được nguồn báo hoàn tất trước đó nay có bản bổ sung: quầy chứng minh `NB-703` đã có mặt lúc 09:19 cho đúng `LH-903`. Nhân viên đã xác minh việc bỏ sót chuyển dữ liệu. Cần thực hiện đồng thời hai nhánh nghiệp vụ:

1. Sửa kết quả `LH-903` thành `ARRIVED_IN_WINDOW` bằng quyết định mới `DEC-903-2`, dẫn chiếu `DEC-903-1`, sự kiện gốc, người duyệt và lý do. Không viết lại giờ nhận thành 09:19 và không xóa nhãn cũ khỏi lịch sử.
2. Mở sự cố chất lượng dữ liệu vì xác nhận nguồn “đã đầy đủ” lúc 09:25 không chính xác. Điều chỉnh cách theo dõi nguồn; không quy lỗi cho người bệnh.

Báo cáo tại ảnh chụp 09:25 cho thấy một quyết định vắng, kèm một lịch chờ đối soát. Báo cáo hiện hành sau sửa lúc 09:32 cho thấy không còn lịch vắng đã xác nhận trong nhóm này, nhưng `LH-904` vẫn chưa kết luận. Không được viết “cả nhóm đều đã đến” vì dữ liệu của `LH-904` còn thiếu.

### 7.4. Các nhánh thay đổi độc lập để kiểm thử

Các nhánh này thay thế một phần dữ kiện, không cộng dồn với nhau:

| Nhánh | Điều kiện thay thế | Kết quả kỳ vọng |
|---|---|---|
| A | Quầy ghi `LH-903` đã đến lúc 09:20:00 | Tính trong cửa sổ, không vắng |
| B | Quầy ghi đến lúc 09:20:01, đã xác minh đúng lịch | Đến muộn; chuyển điều phối xem khả năng tiếp nhận, không tự từ chối phục vụ |
| C | Lịch `LH-903` đã hủy hợp lệ lúc 09:23 | Loại khỏi xét vắng; có thể phân tích hủy muộn riêng theo cấu hình giả lập |
| D | Tác vụ đọc `LH-903` phiên bản 8; điều phối đổi giờ thành công ở phiên bản 9 trước khi tác vụ ghi | Từ chối ghi dựa trên phiên bản cũ; tính lại hạn theo bản mới |
| E | Chỉ có SMS “sẽ đến”, mọi nguồn đến đầy đủ và không có mặt lúc xét | Vẫn đủ điều kiện xét vắng nếu các điều kiện khác đạt |
| F | Có sự kiện quầy nhưng gắn hồ sơ trùng chưa xác minh | Chờ đối soát liên kết, không gộp hồ sơ tự động và không kết luận vắng |

Tiêu chí chấp nhận của ca mẫu: kết quả từng lịch đúng với bảng; không có lịch hủy/đã thay bị ghi vắng; tác vụ lặp không tạo bản ghi trùng; lịch có nguồn thiếu luôn có lý do chờ; mọi bản sửa đều truy ra quyết định trước và bằng chứng mới.

### 7.5. Bộ đầu ra nghiệp vụ hoàn chỉnh

Bảng dưới là bản đối chiếu cần bàn giao, không phải tài nguyên FHIR. Mỗi dòng lưu kèm cơ sở `CS-MO-PHONG-A`, cấu hình `NS-DEMO-v3`, phiên bản lịch và tập bằng chứng đã dùng. Các mốc dưới đây cùng ngày và múi giờ đã nêu.

| Lịch | Kết quả tại 09:25 | Đầu ra/việc cần làm | Bản hiện hành sau 09:32 |
|---|---|---|---|
| `LH-901` | `ARRIVED_IN_WINDOW` | Liên kết `EV-901-A`; giờ xảy ra 09:18, giờ nhận 09:24 | Giữ đã đến trong cửa sổ |
| `LH-902` | Loại do `REPLACED` | Giữ liên kết `replaced_by=LH-912`; không phát quyết định vắng | Vẫn loại lịch cũ |
| `LH-912` | Chưa đủ hạn | Theo dõi riêng giờ mới; không đưa vào mẫu số lúc 09:25 | Vẫn chưa đủ hạn |
| `LH-903` | `NO_SHOW`, `DEC-903-1` | Lưu ảnh chụp nguồn khu A, kết quả kiểm phiên bản; chỉ phát một sự kiện `AttendanceMarkedNoShow` | `ARRIVED_IN_WINDOW`, `DEC-903-2` thay `DEC-903-1`; liên kết `EV-903-A`, giữ nhận lúc 09:32; mở sự cố nguồn |
| `LH-904` | `UNDER_REVIEW` | Lý do `SOURCE_NOT_READY`; giám sát tiếp nhận phụ trách đối soát kiosk khu B | Tiếp tục chờ, không tự chuyển thành vắng |

Ở ảnh chụp 09:25, mẫu số đã phân loại chỉ gồm `LH-901` và `LH-903`: `1/2 = 50%` vắng. Sau sửa là `0/2 = 0%`, vẫn công bố 1 lịch chờ; `LH-902` bị loại và `LH-912` chưa đến hạn. Đây là nhóm ca mẫu, độc lập với tập 10 lịch tại mục 11. Không đầu ra nào ở bảng tự tạo thu, giữ tiền, hoàn tiền hay phân bổ bảo hiểm; khoản `PT-903` phải theo mục 10.

### 7.6. Lý do thiết kế và tiêu chí nghiệm thu

1. **Tách giờ sự kiện khỏi giờ nhận:** giữ sự thật người bệnh đến lúc nào và giải thích tại sao bản xét trước chưa biết; không chỉnh ngược dấu thời gian để che lỗi truyền.
2. **Chứng minh phạm vi nguồn:** chỉ cô lập lỗi khu B khi phân tuyến có căn cứ. Nếu dữ liệu có thể liên quan khu A thì đặt chờ, tránh kết luận sai do giả định phạm vi.
3. **Kiểm tra tại ranh giới ghi:** phiên bản lịch và tập bằng chứng phải cùng còn hợp lệ để không ghi đè việc tiếp nhận hoặc đổi lịch vừa thành công.
4. **Tách bản hiện hành, lịch sử và tài chính:** bản sửa đổi chỉ số hiện hành nhưng giữ quyết định cũ; tiền đã thu không trở thành doanh thu hay khoản phải hoàn chỉ từ nhãn.

| Mã | Given (đầu vào) | When (sự kiện) | Then (kết quả kiểm chứng được) |
|---|---|---|---|
| AC-01 | `LH-903` còn hiệu lực, chưa có bằng chứng, nguồn đủ | Xét lúc 09:24:59 rồi 09:25:00, không đổi dữ kiện | Lần đầu chưa đủ hạn; lần sau mới được ghi `NO_SHOW`; đúng 09:25:00 là biên được xét |
| AC-02 | Nhánh A hoặc B, bằng chứng đúng lịch đã có trước lúc xét | So giờ xảy ra với 09:20:00 | A đến trong cửa sổ; B đến muộn; cả hai không ghi “chưa có mặt” |
| AC-03 | Tác vụ đang giữ phiên bản 8 | Nhánh D đổi lịch thành công sang phiên bản 9 trước lúc ghi | Từ chối kết quả theo bản 8, đọc lại giờ mới; không phát sự kiện vắng cho lần ghi bị từ chối |
| AC-04 | `DEC-903-1` đã tồn tại | Nhận `EV-903-A` lúc 09:32, giám sát xác minh và duyệt sửa; lô được gửi lại | Tạo một `DEC-903-2` có liên kết bản cũ, không nhân đôi bản sửa hoặc số đếm do gửi lại; báo cáo hiện hành 0/2, ảnh chụp 1/2 vẫn truy xuất được |

## 8. Sửa nhãn và xử lý đến sau khi đã ghi vắng

### 8.1. Hai trường hợp phải tách

**Ghi sai do thiếu dữ liệu:** có bằng chứng hợp lệ cho thấy đến trong cửa sổ. Sửa kết quả hiện hành và giữ nguyên lịch sử quyết định cũ.

**Thực tế đến sau cửa sổ:** ghi giờ đến thật và kết quả `ARRIVED_LATE` theo mô hình giả lập khi đã xác minh liên kết. Không giả vờ đến đúng giờ; đồng thời không giữ nhãn hiện hành “không có mặt” như thể chưa biết người bệnh đã đến. Việc còn nhận vào lịch cũ, xếp lượt khác hay lập lịch mới thuộc luồng điều phối riêng, không được cam kết từ tác vụ đánh dấu vắng.

Nếu người đến thực ra sử dụng một lịch mới độc lập, không sửa lịch cũ chỉ dựa trên việc cùng người bệnh có mặt. Phải chứng minh sự kiện đến thuộc lần hẹn nào. Giữ nguyên dấu thời gian khi đến và khi xử lý để phân biệt sự thật với thời điểm biết sự thật.

### 8.2. Bản sửa tối thiểu cần chứa gì?

| Nhóm | Trường phân tích đề xuất |
|---|---|
| Định danh | `decision_id`, `appointment_id`, phiên bản lịch, phiên bản cấu hình |
| Quyết định | Kết quả trước/sau, giờ xét ban đầu, giờ sửa, lý do mã hóa và giải thích cần thiết |
| Bằng chứng | Mã sự kiện, nguồn, giờ xảy ra, giờ nhận, trạng thái xác minh |
| Trách nhiệm | Người đề nghị, người xác minh/phê duyệt, vai trò và cơ sở được phép |
| Liên kết lịch sử | `supersedes_decision_id`, tham chiếu bản trước; không xóa quyết định ban đầu |
| Hệ quả | Báo cáo cần tái tính, thông báo cần dừng/đính chính theo luồng cho phép, hồ sơ tài chính cần rà soát riêng nếu có |

FHIR R4 `Provenance` cho phép mô tả hoạt động tạo hoặc sửa phiên bản tài nguyên, các tác nhân và thực thể liên quan. Đây là điểm tham khảo cho truy nguồn bản sửa, không thay thế thiết kế quyền duyệt và nhật ký nghiệp vụ của cơ sở. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html)

Không dùng `entered-in-error` như cách chung để sửa mọi nhãn vắng. Bản lịch có thật nhưng kết luận tham dự sai thường cần sửa kết luận cùng lịch sử. Việc xóa nghĩa toàn bộ bản lịch chỉ phù hợp khi đã xác minh bản đó vốn không nên tồn tại trong ngữ cảnh tương ứng và đúng quy tắc triển khai.

## 9. Phân quyền và giới hạn dữ liệu

| Vai trò trong mô phỏng | Được làm | Không được làm bằng quyền này |
|---|---|---|
| Tác vụ đánh giá tự động | Đọc dữ liệu tối thiểu, kiểm điều kiện, ghi quyết định có bằng chứng | Sửa giờ đến nguồn gốc, bỏ qua nguồn lỗi, thu tiền, sửa kết quả dịch vụ |
| Nhân viên tiếp nhận | Ghi sự kiện có mặt cho đúng cơ sở và lịch trong phạm vi | Tự xóa lịch sử vắng hoặc thay quyền xác minh hồ sơ trùng |
| Giám sát tiếp nhận | Xử lý hàng chờ, duyệt sửa theo phân quyền mô phỏng | Sửa ngược dữ kiện gốc để đẹp chỉ số |
| Điều phối lịch | Xử lý hủy/đổi và năng lực lịch theo quyền | Dùng đổi lịch để xóa quyết định đã có mà không để lại liên kết |
| Thu ngân/kế toán | Rà soát tài chính độc lập nếu có yêu cầu hợp lệ | Đổi nhãn tham dự để giữ khoản thu |
| Người xem báo cáo | Xem số liệu trong phạm vi cơ sở được cấp | Xem toàn bộ hồ sơ hoặc bằng chứng cá nhân không cần cho công việc |

Danh sách vận hành chỉ cần mã lịch, định danh hiển thị tối thiểu, giờ hẹn, nguồn thiếu, lý do và người phụ trách. Không đưa chẩn đoán hoặc kết quả dịch vụ vào bảng xét vắng. Nhật ký có dữ liệu định danh cần cùng giới hạn truy cập với mục đích sử dụng, không phát tán qua bảng tính chia sẻ rộng.

Thao tác sửa quan trọng cần kiểm tra quyền tại lúc ghi. Quyền đã bị thu hồi sau khi mở màn hình không còn hợp lệ để duyệt bản sửa. Ghi nhật ký cả truy cập nhạy cảm và các thay đổi; truy nguồn quyết định và theo dõi ai đã xem dữ liệu là hai nhu cầu khác nhau.

## 10. Tài chính là luồng độc lập với nhãn tham dự

Giả sử `LH-903` có một khoản thu trước **300.000 đồng giả lập**, chứng từ `PT-903`. Đây chưa phải kết luận doanh thu, phí vắng hay phần bảo hiểm phải trả.

| Tình huống | Nhãn tham dự thay đổi thế nào? | Tài chính được phép suy ra từ nhãn? |
|---|---|---|
| Ghi `NO_SHOW` lúc 09:25 | Có quyết định vắng tại thời điểm xét | Không tự giữ 300.000 đồng; chưa đủ dữ kiện xác định hoàn hay khấu trừ |
| Sửa thành đã đến trong cửa sổ lúc 09:32 | Bản hiện hành được điều chỉnh, bản cũ còn trong lịch sử | Nếu đã có đề nghị xử lý tiền, phải rà soát lại bằng hồ sơ riêng; không tự ghi một khoản hoàn trùng |
| Có yêu cầu hủy dịch vụ đã thu tiền | Lịch và dịch vụ cần được đối chiếu riêng | Kiểm tra dịch vụ đã thực hiện hay chưa, thẩm quyền và chứng từ trong luồng hủy/hoàn độc lập |
| Lịch đổi sang 14:00 | Lịch cũ được thay, lịch mới có hạn riêng | Chuyển liên kết khoản thu cần quy tắc và lưu vết; không tự nhân đôi 300.000 đồng |

Để xác định số tiền người bệnh, bên bảo hiểm hoặc tổ chức khác chịu, còn cần căn cứ quyền lợi, dịch vụ, thỏa thuận và quyết định tài chính được phép áp dụng. Bài không cung cấp các căn cứ đó, nên **không phân bổ 300.000 đồng cho bất kỳ bên nào chỉ từ nhãn vắng**. Không tự tạo dịch vụ đã thực hiện hoặc hồ sơ yêu cầu bảo hiểm nhằm cân bằng khoản thu.

## 11. Báo cáo: đừng làm tỷ lệ vắng đẹp lên bằng cách bỏ dữ liệu khó

Mỗi báo cáo phải công bố:

- Khoảng ngày hẹn, cơ sở và loại lịch.
- Phiên bản quy tắc, thời điểm dữ liệu được chốt và thời điểm chạy báo cáo.
- Cách xác định lần hẹn hiện hành, cách loại lịch hủy/đã thay/nhập nhầm.
- Số đang chờ đối soát, số đã sửa và cách xử lý bản chụp trước sửa.

Một công thức **chỉ để minh họa trong bài**:

```text
Mẫu số hiện hành đã phân loại
  = lịch đã đến hạn và còn hiệu lực
    có kết quả đã đến trong cửa sổ, đến muộn hoặc vắng được xác nhận

Tỷ lệ vắng trên các lịch đã phân loại
  = số lịch hiện hành có NO_SHOW / mẫu số hiện hành đã phân loại
```

Không đưa `UNDER_REVIEW` vào nhóm vắng. Tuy nhiên cũng không giấu chúng: hiển thị số chờ bên cạnh và ghi rõ tỷ lệ chỉ tính trên phần đã phân loại. Lịch được phục vụ sớm vẫn phải được tính vào tập đến hạn của ngày khi lập báo cáo cuối ngày; không chỉ đếm những dòng còn `booked` tại lúc chạy.

Nếu mẫu số bằng 0, hiển thị “chưa có lịch đủ điều kiện đã phân loại”, không tính phép chia và không gán tỷ lệ 0%. Vẫn công bố số chờ và số loại trừ để người xem biết vì sao chưa có chỉ số.

Ví dụ một tập dữ liệu độc lập có 10 lịch đến hạn theo giờ gốc: 2 hủy, 1 lịch cũ đã được thay, 1 đang chờ đối soát, 4 đã đến và 2 vắng. Mẫu số đã phân loại là `4 + 2 = 6`, tỷ lệ là `2/6 = 33,33%`; phải hiển thị thêm 1 lịch chờ và 3 lịch loại trừ cùng lý do. Không dùng `2/10` rồi gọi đó là cùng một chỉ số. Lịch thay thế tương lai chưa tới hạn không được thêm vào mẫu số hiện tại.

Nếu một trong hai lịch vắng được sửa thành đã đến, bản hiện hành có 5 đã đến và 1 vắng, mẫu số vẫn 6, tỷ lệ `1/6 = 16,67%`. Giữ bản chụp báo cáo cũ để giải thích vì sao số thay đổi; không tuyên bố báo cáo 33,33% chưa từng tồn tại.

Nhãn đánh giá tham dự phải phân biệt với chỉ số đến đúng cửa sổ. Một lịch đến muộn có thể không còn là vắng trong báo cáo hiện hành nhưng vẫn không đạt chỉ số đúng cửa sổ. Không đổi định nghĩa giữa các kỳ để so sánh thành tích.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa đặc tả |
|---|---|---|
| Hết hạn trả lời SMS là vắng | Gán sai người đã đến nhưng không dùng điện thoại | Tách trạng thái phản hồi nhắc lịch và bằng chứng hiện diện |
| Đến 09:25 là cập nhật mọi lịch chưa hoàn tất thủ tục | Gán vắng người đang chờ tại quầy | Kiểm tra bằng chứng đã đến trước, không đợi hoàn tất tiếp nhận |
| Kiosk lỗi được hiểu là không có ai đến | Tạo vắng hàng loạt sai | Cổng kiểm tra đầy đủ nguồn và hàng chờ đối soát |
| Dùng giờ nhận thay giờ có mặt | Người đến đúng cửa sổ bị tính muộn/vắng | Lưu hai mốc; xác minh nguồn và độ tin cậy giờ sự kiện |
| Đếm lịch 09:00 đã đổi và lịch 14:00 như hai lần vắng | Báo cáo phóng đại | Liên kết bản thay thế, loại bản cũ, xét hạn riêng cho bản mới |
| Chỉ kiểm tra dữ liệu một lần đầu tác vụ | Ghi đè vừa tiếp nhận hoặc vừa hủy | Điều kiện cam kết theo phiên bản và kiểm tra lại các đầu vào |
| Sửa nhãn bằng xóa lịch sử | Không chứng minh được cơ sở quyết định | Bản sửa có tham chiếu bản trước và bằng chứng mới |
| Tự tịch thu tiền thu trước khi vắng | Sai phân bổ, hoàn trùng hoặc sai chứng từ | Luồng tài chính riêng, không có tác động tiền mặc định |
| Tự điền lý do “không hợp tác” | Tạo suy diễn mang tính phán xét | Ghi sự kiện và lý do trung tính như “chưa có bằng chứng đến sau đối soát” |

## Bài thực hành

### Bài tập 1: Phân loại từng lịch

Dùng cấu hình `NS-DEMO-v3` và lịch bắt đầu 09:00 ngày 12/01/2027. Thời điểm xét là 09:25, cùng múi giờ. Mọi nguồn đầy đủ trừ chỗ ghi khác.

1. `TH-01`: đã chấp nhận lịch hôm trước, không có bằng chứng đến.
2. `TH-02`: sự kiện đến 09:20:00, nhận 09:24:59, đã xác minh đúng lịch.
3. `TH-03`: không có sự kiện, nguồn quầy chỉ xử lý tới 09:10.
4. `TH-04`: lịch cũ được thay lúc 08:55; lịch mới bắt đầu 10:30.
5. `TH-05`: có mặt 09:23, được quầy xác nhận cho đúng lịch.

Với mỗi lịch, ghi kết quả, lý do và có được thu phí tự động hay không.

### Bài tập 2: Cạnh tranh cập nhật

Tác vụ đọc lịch phiên bản 11 lúc 09:25:00. Đến 09:25:01, quầy ghi bằng chứng có mặt lúc 09:19, cập nhật phiên bản 12. Tác vụ định ghi vắng lúc 09:25:02.

Hãy nêu kết quả được phép, điều kiện ngăn ghi đè và dữ liệu cần giữ nếu tác vụ chạy lại. Nếu sự kiện quầy nằm trong kho riêng chưa làm tăng phiên bản lịch, đặc tả cần bổ sung ràng buộc gì?

### Bài tập 3: Sửa và đối chiếu

Một nhóm độc lập có 8 lịch đến hạn: 1 hủy, 1 đã thay bằng lịch tương lai, 1 chờ đối soát, 3 đã đến, 2 vắng. Sau đó một lịch vắng có bằng chứng đến trong cửa sổ và được duyệt sửa.

Tính mẫu số, tử số và tỷ lệ trước/sau sửa theo công thức của bài; nêu rõ số chờ. Mô tả tối thiểu nội dung bản sửa. Nếu một lịch đã thu trước 300.000 đồng, số liệu tham dự này đã đủ để quyết định bên nào phải trả bao nhiêu chưa?

### Bài tập 4: Thiết kế bộ kiểm thử ngoại lệ và quyền sửa

Một cơ sở giả lập khác có lịch `KT-41` bắt đầu 10:00 ngày 13/01/2027, cửa sổ [09:30:00, 10:20:00], sớm nhất xét 10:25:00, cùng UTC+07:00. Các nhánh **độc lập**, không cộng dồn; lịch còn hiệu lực và các nguồn đầy đủ, trừ dữ kiện được thay thế:

| Nhánh | Dữ kiện cần xử lý |
|---|---|
| A | Xét lúc 10:24:59; chưa có bằng chứng đến |
| B | Xét lúc 10:25:00; một sự kiện xảy ra 10:19:59 và nhận 10:24:30, nhưng chỉ có `patient_id`; người này có hai lịch cùng cơ sở và chưa xác minh sự kiện thuộc lịch nào |
| C | Xét lúc 10:25:00; không có sự kiện, kiosk bắt buộc mới xử lý đến 10:18:00 |
| D | Đã có quyết định vắng `D-41-1` lúc 10:25; nhận bằng chứng đúng `KT-41` lúc 10:31, giờ đến là 10:20:00. Nhân viên `NV-X` mở màn hình sửa lúc 10:32, bị thu hồi quyền duyệt lúc 10:33 nhưng bấm lưu 10:34. Giám sát `NV-Y` còn quyền duyệt tại cơ sở này có thể xử lý từ 10:35; sự kiện sau đó được gửi lại cùng mã nguồn |

Lập bốn hàng Given–When–Then, chỉ rõ đầu ra tham dự hoặc hàng chờ, việc được/chưa được ghi. Với D, nêu kết quả của lần lưu bởi `NV-X` và của lượt duyệt hợp lệ bởi `NV-Y`, dữ liệu bản sửa cần giữ, cùng điều kiện chống lặp. Thiết kế đầu ra không tạo dịch vụ hoặc bút toán tài chính.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** `TH-01` đủ điều kiện ghi vắng nếu không có tranh chấp và mọi đầu vào còn đúng tại lúc ghi. `TH-02` đã đến trong cửa sổ vì mốc 09:20:00 được tính. `TH-03` chờ đối soát, không vắng. `TH-04` loại lịch cũ, lịch mới có hạn xét 10:55 nếu cùng cấu hình và chưa thay đổi thêm. `TH-05` đến muộn, chuyển luồng điều phối chứ không tự hứa còn chỗ. Không trường hợp nào tự sinh phí từ kết quả này.

**Bài 2:** Ghi dựa trên phiên bản 11 bị từ chối, đọc lại phiên bản 12 và công nhận bằng chứng đến 09:19. Giữ mã sự kiện, mốc xảy ra/nhận, kết quả xung đột và khóa chống lặp cho lần xử lý. Nếu bằng chứng ở kho riêng, cần phối hợp theo cùng lịch hoặc kiểm phiên bản tập bằng chứng tại lúc cam kết; so sánh riêng phiên bản lịch là chưa đủ.

**Bài 3:** Trước sửa, mẫu số `3 + 2 = 5`, tử số 2, tỷ lệ 40%; có 1 lịch chờ và 2 lịch loại. Sau sửa, 4 đã đến và 1 vắng, mẫu số vẫn 5, tỷ lệ 20%; lịch chờ vẫn 1. Bản sửa liên kết quyết định cũ, kết quả trước/sau, sự kiện, nguồn, các thời điểm, người duyệt và lý do. Khoản thu trước không đủ căn cứ phân bổ trách nhiệm hoặc hoàn/khấu trừ; cần hồ sơ tài chính riêng.

**Bài 4:** Một bộ tiêu chí đạt có thể là:

| Nhánh | Given–When–Then gợi ý và lý do |
|---|---|
| A | Given lịch đủ điều kiện khác; When xét 10:24:59; Then chưa được ghi vắng vì chưa tới 10:25:00. Không thay mốc xét bằng cách làm tròn phút. |
| B | Given sự kiện có thể thuộc `KT-41` hoặc lịch còn lại; When xét 10:25:00; Then chờ xác minh liên kết, chưa ghi đến và chưa ghi vắng. Đúng giờ sự kiện nhưng chỉ đúng người chưa chứng minh đúng lần hẹn. |
| C | Given kiosk bắt buộc chỉ đầy đủ đến 10:18; When xét 10:25; Then `UNDER_REVIEW`, lý do `SOURCE_NOT_READY`, giao người đối soát. Đồng hồ đã đủ hạn không khắc phục nguồn thiếu. |
| D | Given bằng chứng đúng lịch đến đúng biên 10:20; When `NV-X` lưu 10:34 sau khi mất quyền; Then từ chối duyệt, ghi nhật ký lần thử và giữ yêu cầu sửa chờ xử lý, không âm thầm xóa quyết định cũ. When `NV-Y` xác minh và duyệt từ 10:35 bằng quyền hiện hành; Then tạo một bản sửa sang `ARRIVED_IN_WINDOW` tham chiếu `D-41-1`, vì biên cuối được tính. |

Bản sửa nhánh D lưu mã lịch và phiên bản, mã sự kiện/nguồn, giờ xảy ra 10:20 và nhận 10:31, giờ duyệt/lưu thực tế, kết quả trước/sau, người xác minh/duyệt và lý do. Giữ nhật ký lần bị từ chối tách với bản sửa được duyệt. Kiểm tra quyết định hiện hành và mã sự kiện đã xử lý tại lúc cam kết; gửi lại không được tạo bản sửa tương đương hoặc cộng số đếm. Không nhánh nào tự tạo chỉ định, kết quả dịch vụ hoặc tác động tiền vì đây chỉ là luồng tham dự.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nút “Tôi sẽ đến” không thay thế bằng chứng đã đến?
2. Khoảng chờ đồng bộ có làm người đến lúc 09:23 thành đến trong cửa sổ không?
3. Đã quá giờ nhưng kiosk bắt buộc vẫn lỗi thì quyết định nào phù hợp?
4. Cần xử lý lịch cũ thế nào khi lịch mới được tạo do đổi giờ?
5. Vì sao không xóa quyết định vắng khi có bằng chứng bổ sung?
6. Một khoản thu trước có tự thành phí vắng hoặc trách nhiệm của bảo hiểm không?

<details>
<summary>Đáp án ngắn</summary>

1. Nút thể hiện dự định tham dự, không xác thực hiện diện cho đúng lần hẹn.
2. Không. Hạn đến là 09:20; năm phút chỉ để tập hợp dữ liệu. Đã đến 09:23 thì xử lý đến muộn khi được xác minh.
3. Chờ đối soát, nêu nguồn thiếu và người phụ trách; thời gian trôi qua không chứng minh dữ liệu đầy đủ.
4. Đánh dấu bản cũ đã được thay và loại khỏi xét vắng; bản mới có giờ, phiên bản và thời hạn riêng.
5. Cần giải thích quyết định đã có tại thời điểm trước, tác nhân và căn cứ sửa; bản hiện hành thay đổi nhưng lịch sử còn nguyên.
6. Không. Nhãn tham dự không đủ căn cứ xác định dịch vụ, quyền lợi, chứng từ hay trách nhiệm thanh toán.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết luận gắn một lịch, phiên bản giờ, cơ sở và người tham gia cần xét.
- [ ] Phân biệt xác nhận sẽ tham dự, đã đến và hoàn tất thủ tục tiếp nhận.
- [ ] Cấu hình có cửa sổ, quy tắc biên, múi giờ và thời điểm hiệu lực rõ ràng.
- [ ] Lưu riêng thời điểm xảy ra, thời điểm nhận và thời điểm đánh giá.
- [ ] Nguồn bắt buộc được khai báo; lỗi nguồn dẫn đến chờ đối soát, không phải vắng.
- [ ] Có kiểm tra lịch hủy, lịch đã thay và yêu cầu đang tranh chấp.
- [ ] Ghi quyết định kiểm lại phiên bản cùng tập bằng chứng; cập nhật đồng thời không bị ghi đè.
- [ ] Chạy lại không tạo quyết định, số đếm hoặc thông báo trùng.
- [ ] Đến muộn và bằng chứng đến trong cửa sổ nhận muộn có hai cách xử lý rõ ràng.
- [ ] Bản sửa giữ được chuỗi quyết định và thẩm quyền, không xóa giờ gốc.
- [ ] Báo cáo loại lịch hủy/đã thay khỏi mẫu số, công bố số chờ, số loại trừ và phiên bản dữ liệu.
- [ ] Nhãn không tự tạo phí, hoàn tiền, dịch vụ đã thực hiện hay hồ sơ yêu cầu bảo hiểm.

## Tài liệu tham khảo

Các trang chính thức dưới đây đã được mở để kiểm tra nội dung khi soạn bài. Bài cố định tham chiếu **FHIR R4 v4.0.1**, không mặc định đây là bản mới nhất.

- [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html): đối chiếu ý nghĩa lịch hẹn và quan hệ với lượt phục vụ.
- [HL7 FHIR R4: AppointmentStatus](https://hl7.org/fhir/R4/valueset-appointmentstatus.html): đối chiếu thuật ngữ trạng thái.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo truy nguồn hoạt động và phiên bản.
- [HL7 FHIR R4: RESTful API, Managing Resource Contention](https://hl7.org/fhir/R4/http.html): tra cứu cập nhật theo phiên bản và giới hạn tránh ghi đè một tài nguyên; không thay thế phối hợp nghiệp vụ giữa nhiều kho dữ liệu.

Mốc 20 phút, khoảng chờ 5 phút, trạng thái nội bộ, quyền duyệt, công thức báo cáo và khoản thu trước trong bài là **lựa chọn mô hình giả lập của tác giả**. Các nguồn trên không ban hành chúng thành quy định thực tế. Khi áp dụng tại một đơn vị, cần thu thập quy tắc được đơn vị có thẩm quyền phê duyệt và lập ánh xạ dữ liệu riêng, không sao chép ví dụ thành chính sách.
