# Ghi nhận người đã xem, người đã nhận và lần in kết quả

> **Trọng tâm bài học:** Thiết kế dấu vết tách riêng lượt xem, biên nhận kỹ thuật, xác nhận nghiệp vụ và từng mốc in/bàn giao cho đúng phiên bản kết quả. **Nguyên tắc cốt lõi:** Chỉ ghi nhận trạng thái ở mức bằng chứng đã có, kiểm tra quyền cho hành động mới và không biến thông điệp gửi lại thành lượt xem, bản giấy hay khoản thu mới.

## Mục tiêu học tập

1. Phân loại một dòng bằng chứng vào xem, nhận kỹ thuật, xác nhận nghiệp vụ, yêu cầu in, hoàn thành in hoặc bàn giao giấy.
2. Thiết kế dấu vết gắn với người thực hiện, người nhận, phạm vi quyền và phiên bản cụ thể.
3. Đối soát một ca có thông điệp lặp, hết quyền và phản hồi máy in bị mất mà không tự nâng trạng thái.
4. Tách số lượt tiếp cận khỏi số bản giấy và nghĩa vụ tài chính, tránh thu hai lần cho một dịch vụ giả lập.

> **Phạm vi:** Bài học thuộc vận hành dữ liệu y tế, chỉ mô hình hóa hành chính trên dữ liệu giả. Nhật ký xem, nhận và in giúp truy vết việc cung cấp đúng phiên bản cho đúng đối tượng có quyền. Chúng không chứng minh người nhận đã hiểu nội dung, không thay thế trách nhiệm chuyên môn và không được dùng để suy luận chẩn đoán hoặc điều trị.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một bảng kết quả có thể được mở trên màn hình, chuyển tới một hệ thống khác, xác nhận nhận bởi một người và in thành giấy. Nếu gộp tất cả thành một cờ `đã nhận = true`, đơn vị sẽ không trả lời được:

- Ai đã được hệ thống cho phép tiếp cận phiên bản nào?
- Biên nhận đến từ cổng tiếp nhận hay từ đúng người có trách nhiệm?
- Người dùng thực sự mở tài liệu hay chỉ mở danh sách thông báo?
- Máy in mới nhận yêu cầu hay đã có bằng chứng tạo bản giấy?
- Bản giấy đã được bàn giao cho đối tượng được phép nhận chưa?
- Một sự kiện gửi lại có làm tăng số lượt, số bản hoặc số tiền phải thu không?

Khái niệm phân tích yêu cầu, tác nhân và tiêu chí nghiệm thu nền tảng đã nằm trong BUSINESS_ANALYSIS. Ở đây tập trung vào ngữ nghĩa vận hành riêng của vòng đời kết quả, không lặp lại một quy trình BA tổng quát.

Hồ sơ người bệnh là đích định danh; lịch hẹn là kế hoạch; lượt hành chính là lần tiếp nhận thực tế; yêu cầu/chỉ định dịch vụ là đối tượng công việc; kết quả là sản phẩm có phiên bản; hóa đơn và chứng từ thu là đối tượng tài chính riêng. Nhật ký của bài liên kết tới các đối tượng cần thiết bằng mã, không dùng một cờ “đã xem kết quả” để hoàn thành lịch hẹn, đóng lượt, gộp hồ sơ hoặc coi hóa đơn đã thanh toán. Nội dung chuyên môn của kết quả được coi là dữ liệu đóng gói không diễn giải (opaque).

## 2. Sáu loại sự kiện không được đánh đồng

| Loại sự kiện | Bằng chứng được ghi nhận | Chưa đủ để kết luận |
|---|---|---|
| Xem theo quyền | Ứng dụng có sự kiện mở/hiển thị tài liệu cụ thể trong phiên đã xác thực, sau quyết định cho phép | Người dùng đã đọc hết, hiểu, đồng ý hoặc thực hiện một hành động chuyên môn |
| Nhận kỹ thuật | Hệ thống đích hoặc kênh truyền xác nhận nhận thông điệp/tài liệu theo hợp đồng trao đổi | Đúng cá nhân đã mở, đã nhận trách nhiệm hoặc đã nhận giấy |
| Xác nhận nghiệp vụ | Chủ thể có quyền chủ động xác nhận một nội dung nhận đã định nghĩa, cho phiên bản và vai trò cụ thể | Nội dung đã được hiểu đầy đủ; tất cả công việc liên quan đã hoàn thành |
| Yêu cầu in | Có yêu cầu được phép, chỉ rõ tài liệu, phiên bản, nơi in và số bản | Thiết bị đã in, bản in đủ trang hoặc đã được bàn giao |
| Hoàn thành in có bằng chứng | Có bằng chứng đầu ra theo quy ước của cơ sở giả lập, gắn đúng công việc in | Bản giấy đã tới tay người nhận; mọi trang đều đã được người nhận kiểm tra |
| Bàn giao giấy | Có ghi nhận giao nhận phù hợp chính sách, đúng đối tượng và phiên bản | Người nhận hiểu nội dung; không còn bản sao ở nơi khác |

Các từ “đã xem”, “đã nhận”, “đã in” trên giao diện phải có chú giải chính xác. Nếu chỉ biết máy chủ trả tài liệu thành công thì nên hiển thị “đã cung cấp tài liệu cho phiên truy cập”, không khẳng định một con người đã đọc. Nếu chỉ biết bộ đệm in nhận công việc thì hiển thị “đã vào hàng đợi in”, không hiển thị “đã bàn giao”.

Một lượt xem trang danh sách không phải lượt xem tài liệu kết quả. Tạo bản PDF trước khi người dùng mở cũng không phải bằng chứng xem. Việc tải xuống là một hành động riêng; không tự đồng nhất với xem toàn bộ nội dung trên màn hình.

HL7 FHIR R4 phân biệt nhật ký an toàn thông tin với bản ghi truyền đạt thông tin: AuditEvent phục vụ ghi vết sự kiện, còn Communication có phạm vi ghi nhận trao đổi giữa các bên. Không nên dùng một bản ghi duy nhất để ngụ ý mọi mức bằng chứng. Xem [AuditEvent](https://hl7.org/fhir/R4/auditevent.html) và [Communication](https://hl7.org/fhir/R4/communication.html).

## 3. Chọn đơn vị theo dõi trước khi đặt tên trạng thái

### 3.1. Không chỉ có một “mã kết quả”

Một thiết kế có thể cần các khóa sau:

| Khóa | Vai trò trong bài tập |
|---|---|
| `report_id` | Định danh logic của bảng kết quả, ví dụ `SIM-RPT-009` |
| `report_version` | Phiên bản nghiệp vụ đã phát hành, ví dụ `v1`, `v2` |
| `artifact_id`, `artifact_revision` | Bản biểu diễn cụ thể, như PDF được tạo từ phiên bản kết quả |
| `artifact_digest` | Dấu kiểm tra nội dung để hỗ trợ đối chiếu đúng tệp; không tự chứng minh danh tính hay thẩm quyền |
| `delivery_id` | Một lần giao theo mục đích/kênh/người nhận đã xác định |
| `view_event_id` | Một sự kiện truy cập; không dùng mã người dùng làm mã sự kiện |
| `ack_id` | Một xác nhận nghiệp vụ có nội dung và phạm vi rõ ràng |
| `print_request_id` | Một ý định in đã được chấp thuận |
| `print_job_id`, `attempt_id` | Công việc thực hiện và lần thử kỹ thuật của công việc đó |
| `handover_id` | Bằng chứng bàn giao giấy |
| `charge_id` | Một khoản tính phí theo dịch vụ được phép, nếu chính sách giả lập có quy định |

Một `report_id` có thể có nhiều phiên bản. Một phiên bản có thể có nhiều lần xem hợp lệ và nhiều lần giao. Không lấy số dòng nhật ký làm số người nhận hay số bản giấy.

Nếu thay đổi bố cục PDF mà không đổi nội dung nghiệp vụ, vẫn phải xác định đó là bản biểu diễn nào của phiên bản nào. Nếu thay đổi nội dung kết quả thì quản lý qua quy trình phiên bản có thẩm quyền, không lặng lẽ thay tệp dưới cùng một mã rồi giữ nguyên bằng chứng nhận cũ.

### 3.2. Khóa chống lặp phải phù hợp từng loại sự kiện

- Cùng `source_system + source_event_id` được gửi lại: một sự kiện logic, có thể nhiều lần tiếp nhận kỹ thuật.
- Cùng người mở lại cùng phiên bản ở thời điểm khác: có thể là lượt xem thực sự mới, không phải trùng chỉ vì cùng `actor_id`.
- Hai hệ thống cùng ghi dấu một lượt giao: hai nguồn bằng chứng liên quan, không tự xóa một nguồn và không tự đếm thành hai lần giao.
- Yêu cầu in lặp cùng khóa chống lặp: trả lại công việc hiện hữu hoặc trạng thái của nó, không sinh công việc vật lý thứ hai.
- Yêu cầu in thêm đã được chấp thuận: ý định mới, mã yêu cầu mới, có lý do và chính sách phí riêng.

Lưu dấu lần tiếp nhận lặp bằng quan hệ tới sự kiện gốc để điều tra. Bảng tổng hợp chỉ đếm sự kiện nghiệp vụ duy nhất theo quy tắc đã công bố. Không “chống trùng” bằng cách xóa các nhật ký đa nguồn có giá trị đối soát.

## 4. Mô hình trạng thái tách biệt

### 4.1. Nhận và xác nhận không phải một đường thẳng bắt buộc

Có thể có nhận giấy mà không có nhận điện tử; một người có thể mở trên cổng hợp lệ trước khi bản ghi biên nhận liên hệ thống tới nơi. Vì vậy, nên theo dõi các chiều độc lập:

| Chiều | Trạng thái gợi ý trong bài tập |
|---|---|
| Lần giao kỹ thuật | `CREATED`, `SENT`, `TECH_RECEIVED`, `FAILED`, `UNKNOWN` |
| Lượt truy cập | Sự kiện `ALLOWED` hoặc `DENIED`, kèm kết quả hiển thị theo bằng chứng |
| Nghĩa vụ xác nhận | `NOT_REQUIRED`, `PENDING`, `ACKNOWLEDGED`, `CANCELLED_WITH_REASON` |
| Yêu cầu in | `REQUESTED`, `AUTHORIZED`, `REJECTED`, `CANCELLED` |
| Thực hiện in | `QUEUED`, `RUNNING`, `OUTPUT_CONFIRMED`, `FAILED_CONFIRMED`, `OUTCOME_UNKNOWN` |
| Bàn giao giấy | `NOT_HANDED_OVER`, `HANDED_OVER`, `VOIDED_WITH_REASON` |

Đây là từ vựng thiết kế của tình huống học tập, không phải bộ mã trạng thái FHIR. Khi tích hợp thực tế cần profile và hợp đồng ánh xạ cụ thể; không gửi nguyên những mã tự đặt như mã chuẩn.

`OUTCOME_UNKNOWN` nghĩa là chưa đủ bằng chứng để biết đã tạo bản giấy hay chưa. Nó không đồng nghĩa với thất bại và không cho phép tự động in lại. Việc xác nhận đầu ra có thể dựa trên trạng thái thiết bị đủ tin cậy kết hợp đối soát có thẩm quyền; mức bằng chứng phải được quy định, không mặc định mọi máy in đều cung cấp được.

### 4.2. Luồng in với phản hồi không chắc chắn

```mermaid
flowchart TD
    A["Yêu cầu in: phiên bản, số bản, lý do"] --> B{"Quyền hiện tại và chính sách cho phép?"}
    B -->|Không| C["Từ chối, lưu lý do tối thiểu"]
    B -->|Có| D["Tạo hoặc lấy công việc theo khóa chống lặp"]
    D --> E["Gửi công việc đến nơi in được phép"]
    E --> F{"Có bằng chứng kết quả?"}
    F -->|Đầu ra được xác nhận| G["Ghi nhận số bản thực tế và bằng chứng"]
    F -->|Thất bại đã xác minh| H["Ghi thất bại; quyết định thử lại có kiểm soát"]
    F -->|Mất phản hồi| I["Chưa rõ kết quả, không tự tạo bản mới"]
    I --> J["Người có thẩm quyền đối soát công việc gốc"]
    J --> F
    G --> K["Bàn giao đúng đối tượng, ghi nhận riêng"]
    K --> L["Đối soát số bản và phí theo chính sách"]
```

Nhánh đối soát không phải vòng lặp tự động in lại. Nếu cuối cùng không thể xác định đầu ra, giữ rõ trạng thái chưa chắc chắn và chuyển người phụ trách xử lý theo quy trình cơ sở giả lập.

Task trong FHIR R4 là một mô hình theo dõi thực hiện công việc đến thành công hoặc thất bại. Nó có thể hỗ trợ trao đổi công việc hành chính, nhưng không tự cung cấp bằng chứng giấy đã được in hoặc được bàn giao. Xem [Task](https://hl7.org/fhir/R4/task.html).

## 5. Quyền truy cập và trách nhiệm phải đi cùng dấu vết

### 5.1. Tách người thao tác, người nhận và tổ chức

Ví dụ một nhân viên bàn giao giấy thay mặt bộ phận không trở thành người nhận kết quả. Tài khoản tích hợp của tổ chức nhận được thông điệp không biến thành cá nhân đã xác nhận.

Một sự kiện nên cho biết, tùy loại:

- **Actor:** tài khoản hoặc tiến trình thực hiện hành động.
- **Vai trò tại thời điểm hành động:** tiếp nhận, điều phối kết quả, người nhận được ủy quyền, tài chính hoặc quản trị nhật ký.
- **On behalf of:** đơn vị được đại diện nếu có.
- **Intended recipient:** đối tượng được phép nhận theo mục đích đang xét.
- **Recorder:** người nhập lại bằng chứng giấy, nếu khác người thực hiện.
- **Verifier:** người đối soát khi xử lý kết quả không rõ, nếu quy trình yêu cầu.

Không dùng tên hiển thị làm định danh duy nhất. Không để một tài khoản dùng chung được diễn giải thành bằng chứng chắc chắn về một cá nhân. Khi mức bảo đảm danh tính chưa đủ, thể hiện đúng giới hạn của bằng chứng.

### 5.2. Ma trận quyền mẫu

| Vai trò giả lập | Xem nội dung | Ghi nhận nhận | In/bàn giao | Xem nhật ký |
|---|---|---|---|---|
| Nhân viên điều phối `U-A` | Trong phạm vi công việc được cấp | Ghi nhận bằng chứng bàn giao; không tự nhận thay bên nhận điện tử | Có, đúng phiên bản và điểm in được cấp | Phần cần cho công việc |
| Người nhận `U-B` hoặc `U-D` | Chỉ hồ sơ và thời hạn được cấp | Xác nhận cho chính phạm vi được phép | Theo quyền riêng nếu được cấp; không mặc định có quyền in | Lịch sử giao nhận được phép xem |
| Tiến trình `APP-X` | Chỉ dữ liệu tối thiểu của giao diện được cấp | Biên nhận kỹ thuật, không xác nhận thay con người | Không tự phát sinh quyền in | Ghi sự kiện thuộc giao diện |
| Nhân viên tài chính `U-F` | Không có nội dung kết quả trong ví dụ | Không | Không | Chỉ mã dịch vụ, chứng từ, số tiền cần đối soát |
| Người quản lý nhật ký `U-L` | Không mặc định được mở nội dung kết quả | Không | Không | Nhật ký theo phân quyền điều tra, có ghi vết truy cập |

Đây là ma trận giả định để học; không phải phân quyền mặc định cho mọi cơ sở.

Quyết định cho phép cần dựa trên quyền hiện tại, đối tượng, mục đích, hành động, phiên bản và thời hạn. Kiểm tra cả khi lấy nội dung và khi thực hiện hành động mới như in/bàn giao. Khi quyền hết hạn lúc công việc đang chờ, đưa công việc về trạng thái giữ để người có thẩm quyền xử lý, không tự tiếp tục chỉ vì đã kiểm tra lúc tạo yêu cầu.

Giữ tham chiếu tới quyết định quyền và phiên bản chính sách tại thời điểm sự kiện để giải thích lịch sử. Tham chiếu này không phải vé truy cập cho lần sau. Thu hồi quyền chặn truy cập mới theo hiệu lực, nhưng không thể được báo cáo như đã xóa mọi bản giấy hay bản tải xuống trước đó.

FHIR không phải cơ chế cấp quyền hoàn chỉnh. Hệ thống cần xác thực, quyết định quyền và quản lý an toàn riêng; mô hình dữ liệu không thay thế các lớp đó. Xem [FHIR R4 Security](https://www.hl7.org/fhir/R4/security.html).

## 6. Dữ liệu dấu vết tối thiểu và tính toàn vẹn

### 6.1. Mẫu bản ghi minh họa

Ví dụ dưới đây là mô hình nội bộ giả lập, không phải JSON của một tài nguyên FHIR:

```json
{
  "event_id": "SIM-EVT-V03",
  "event_type": "REPORT_VIEW",
  "source_system": "SIM-PORTAL",
  "source_event_id": "SIM-SRC-903",
  "report_id": "SIM-RPT-009",
  "report_version": "v2",
  "artifact_id": "SIM-PDF-009-v2-r1",
  "actor_id": "SIM-U-D",
  "actor_role": "AUTHORIZED_RECIPIENT",
  "intended_recipient_id": "SIM-RCV-009",
  "purpose_code": "SIM_RESULT_RECEIPT",
  "authorization_decision_id": "SIM-AUTH-905",
  "policy_version": "SIM-ACCESS-01",
  "occurred_at": "2026-10-06T09:06:00+07:00",
  "recorded_at_source": "2026-10-06T09:06:01+07:00",
  "received_at": "2026-10-06T09:06:03+07:00",
  "outcome": "DISPLAY_CONFIRMED",
  "correlation_id": "SIM-FLOW-009"
}
```

Đối với sự kiện bị từ chối, không tạo thêm một sự kiện xem thành công. Ghi mã lý do đủ cho kiểm soát, tránh lộ tài liệu có tồn tại hay thông tin chi tiết cho người không có quyền.

Với bản in, bổ sung mã công việc, số bản yêu cầu, số bản xác nhận, điểm in giả lập, loại bằng chứng và người đối soát. Với xác nhận nghiệp vụ, bổ sung nội dung xác nhận, người xác nhận, phạm vi được đại diện, phiên bản đã nhận và tham chiếu bằng chứng. Không chỉ lưu `acknowledged = true`.

### 6.2. Thời gian có nhiều nghĩa

- `occurred_at`: lúc hành động xảy ra theo nguồn có trách nhiệm.
- `recorded_at_source`: lúc nguồn lưu sự kiện.
- `received_at`: lúc hệ thống tổng hợp nhận sự kiện.
- `verified_at`: lúc người có thẩm quyền hoàn thành đối soát, nếu có.
- `effective_at`: hiệu lực của quyền/chính sách hoặc thay đổi trạng thái, nếu khác thời điểm ghi.

Không dùng thời gian nhận thông điệp muộn để sửa thành thời gian người nhận đã thao tác. Khi nhập bằng chứng giấy sau ca làm, giữ cả thời điểm hành động được khai báo và thời điểm nhập, cùng giới hạn độ tin cậy. Không giả mạo mốc chính xác khi chỉ biết một khoảng thời gian.

Dùng mốc có múi giờ và nguồn đồng hồ; có cơ chế phát hiện lệch đồng hồ, sự kiện đến sai thứ tự. Báo cáo “tại thời điểm” phải phân biệt những gì đã biết lúc đó với bằng chứng chỉ nhận được về sau. Theo hướng dẫn an toàn FHIR, đồng hồ cần đồng bộ và hệ thống phải chịu được đồng hồ sai; cách xử lý cụ thể thuộc thiết kế triển khai. [FHIR R4 Security](https://www.hl7.org/fhir/R4/security.html).

### 6.3. Bảo vệ dấu vết thay vì biến dấu vết thành kho nội dung

Nhật ký nên chứa mã liên kết giả danh và metadata tối thiểu, không sao chép toàn bộ nội dung kết quả, mật khẩu, mã truy cập hoặc đường dẫn có thông tin xác thực. Truy cập nhật ký cũng cần phân quyền và được ghi nhận.

Khi nhập nhầm người nhận, không sửa đè cho lịch sử trông như chưa từng có lỗi. Thêm bản ghi điều chỉnh có người chịu trách nhiệm, lý do, thời điểm và liên hệ tới bản ghi bị điều chỉnh. Bảng tổng hợp có thể loại sự kiện bị vô hiệu theo quy tắc, nhưng vẫn truy lại được diễn biến và căn cứ.

Thiết kế biện pháp chống sửa trái phép, đối soát giữa nguồn, sao lưu và phát hiện thiếu dòng. Thời hạn lưu, tiêu hủy có kiểm soát và việc tạm giữ phục vụ điều tra phải theo chính sách áp dụng, không tự đặt một số năm chung cho mọi nơi. Không hứa “bất biến tuyệt đối” chỉ vì có một cột hash.

## 7. Sản phẩm mẫu: bộ quy tắc và đối soát đầu-cuối trên dữ liệu giả

### 7.1. Bối cảnh và chính sách đã biết trước

Tất cả mã, ngày giờ và khoản tiền sau đây đều mô phỏng; không có người bệnh thật hoặc nội dung chỉ số xét nghiệm.

- Cơ sở giả lập `SIM-FAC-01` quản lý kết quả `SIM-RPT-009`, gắn lượt hành chính `SIM-VISIT-009`.
- `v1` được phát hành lúc 08:00 ngày 06/10/2026, múi giờ UTC+07.
- `v2` được phát hành lúc 09:00 cùng ngày để sửa một thông tin hành chính; bài tập không mô tả nội dung chuyên môn.
- `U-A` là nhân viên điều phối đủ quyền. `U-B` là người nhận điện tử ban đầu; quyền của U-B kết thúc lúc 09:03. `U-D` được cấp quyền thay thế có hiệu lực từ 09:05.
- `APP-X` là cổng của tổ chức nhận. Biên nhận của APP-X chỉ là biên nhận kỹ thuật.
- Chính sách giả lập `SIM-PRINT-01`: bản giấy đầu và bản thay thế do sửa thông tin hành chính được cung cấp không thu thêm; một bản bổ sung tự chọn có phí 10.000 đồng/bản sau khi được chấp thuận và bàn giao thành công. Khoản này do đối tượng thanh toán giả lập `SIM-PAYER-009` chịu 100%; bên bảo hiểm chịu 0 đồng.
- Đây chỉ là điều kiện bài tập về đối soát, không phải biểu phí thực tế hay khuyến nghị thu phí cung cấp kết quả. Phí dịch vụ ban đầu của lượt không nằm trong bài toán.

### 7.2. Diễn biến và bằng chứng

| Thời điểm UTC+07 | Sự kiện | Diễn giải đúng |
|---|---|---|
| 08:03 | `D01`: APP-X xác nhận nhận v1 | Nhận kỹ thuật v1 = 1; chưa có xác nhận con người |
| 08:05 | `V01`: U-B mở v1 sau kiểm tra quyền | Một lượt xem thành công của tài khoản U-B |
| 08:05:10 | Nguồn gửi lại chính V01 | Tiếp nhận lặp, không tăng lượt xem |
| 08:07 | `V02`: U-B mở lại v1 bằng hành động mới | Lượt xem thứ hai; vẫn chỉ một tài khoản xem |
| 08:08 | `A01`: U-B chủ động xác nhận nhận v1 | Xác nhận nghiệp vụ v1 = 1, không suy rộng tới v2 |
| 08:10 | `P01`: U-A yêu cầu một bản v1 | Yêu cầu hợp lệ; chưa được tính là in thành công |
| 08:11 | Phản hồi công việc P01 bị mất | `OUTCOME_UNKNOWN`; không tự in lại |
| 08:14 | U-A đối soát bằng chứng của công việc gốc P01 | Xác nhận một bản đã ra giấy; ghi cả thời điểm xác minh, không bịa giờ ra giấy nếu chưa biết |
| 08:16 | `H01`: bàn giao bản P01 đúng người được phép | Một lần bàn giao v1, phí thêm 0 đồng |
| 09:00 | Phát hành v2, quan hệ thay thế v1 | Bằng chứng v1 còn nguyên; nghĩa vụ nhận phiên bản hiện hành được mở cho v2 |
| 09:02 | `D02`: APP-X xác nhận nhận v2 | Nhận kỹ thuật v2 = 1; A01 không trở thành xác nhận v2 |
| 09:04 | U-B yêu cầu mở v2 khi quyền đã hết | Từ chối và lưu dấu; không tính vào lượt xem thành công |
| 09:06 | `V03`: U-D có quyền mở v2 | Một lượt xem v2 của một tài khoản |
| 09:08 | `A02`: U-D xác nhận nhận v2 đúng phạm vi | Xác nhận nghiệp vụ cho v2 = 1 |
| 09:10–09:13 | `P02`: một bản thay thế v2, đầu ra xác nhận và `H02` bàn giao | Một bản v2 được bàn giao; phí thêm 0 đồng |
| 09:20 | `P03`: yêu cầu một bản bổ sung v2; điều kiện phí được chấp thuận | Chưa có phí được ghi nhận phải thu theo mốc bài tập |
| 09:21 | Phản hồi công việc P03 bị mất | Giữ chưa rõ kết quả; ứng dụng tra cứu cùng mã thay vì tạo công việc in mới |
| 09:24–09:25 | Đối soát P03 xác nhận một bản; `H03` bàn giao thành công | Đủ điều kiện lập khoản phí bổ sung duy nhất |
| 09:26 | `PAY01`: thu đủ 10.000 đồng cho khoản `C01` của P03 | Công nợ C01 về 0 đồng |
| 09:27 | Callback hoàn thành P03 được gửi lại | Không thêm bản, không tạo C02, không thu thêm |

Việc phát hành v2 không xóa bằng chứng U-B đã nhận v1. Màn hình phiên bản hiện hành cần cho thấy v2 có người nhận khác, không thay tên U-B trong lịch sử v1 bằng U-D.

Nếu bản v1 còn tồn tại trên giấy sau v2, ghi nhận tình trạng và quy trình thông báo/thay thế trong phạm vi được phép; không khẳng định phần mềm đã thu hồi được giấy. Tình huống trên giả định v2 có nghĩa vụ giao nhận riêng, không mặc định mọi sửa đổi tại mọi cơ sở đều đòi cùng một quy trình.

### 7.3. Đối soát tại các mốc

**Tại 08:12, với bằng chứng đã biết lúc 08:12:**

- v1 có hai lượt xem thành công của một tài khoản; sự kiện gửi lại không tăng số.
- Có một nhận kỹ thuật và một xác nhận nghiệp vụ.
- Có một yêu cầu in P01 nhưng **chưa xác nhận số bản ra giấy**; một công việc chưa rõ kết quả.
- Chưa có bàn giao giấy; phí bổ sung đã ghi nhận phải thu = 0 đồng.

Không báo “0 bản đã in thực tế” vì có thể P01 đã ra giấy. Cách viết đúng là “0 bản đã xác nhận đầu ra; 1 công việc chưa rõ kết quả”.

**Tại 09:27, sau khi đã đối soát đầy đủ:**

| Chỉ tiêu | v1 | v2 | Tổng hai phiên bản |
|---|---:|---:|---:|
| Nhận kỹ thuật duy nhất | 1 | 1 | 2 |
| Lượt xem thành công duy nhất | 2 | 1 | 3 |
| Tài khoản xem thành công | 1 | 1 | 2 tài khoản khác nhau trong ca |
| Xác nhận nghiệp vụ hợp lệ | 1 | 1 | 2 |
| Yêu cầu in được phép | 1 | 2 | 3 |
| Công việc có đầu ra xác nhận | 1 | 2 | 3 |
| Số bản giấy đầu ra xác nhận | 1 | 2 | 3 |
| Bàn giao thành công | 1 | 2 | 3 |
| Công việc chưa rõ kết quả còn mở | 0 | 0 | 0 |

Ngoài bảng có **một yêu cầu truy cập bị từ chối** đối với v2. Không cộng nó vào ba lượt xem thành công. “Hai tài khoản” trong ca không phải bằng chứng phổ quát về hai con người duy nhất; mức xác thực và ủy quyền quyết định giới hạn của báo cáo.

Màn hình mặc định cho v2 có thể hiển thị: “1 tài khoản đã xem, 1 lần xem; 1 biên nhận kỹ thuật; 1 xác nhận nghiệp vụ; 2 bản giấy đã xác nhận và bàn giao”. Có nút xem lịch sử v1 theo quyền, không cộng cả hai phiên bản rồi gắn nhãn “v2”.

### 7.4. Đối soát tiền không dựa trên số dòng nhật ký

Bảng tính phí được chấp thuận trong bài tập:

| Khoản | Căn cứ | Số lượng tính phí | Thành tiền |
|---|---|---:|---:|
| P01: bản đầu v1 | Bao gồm theo chính sách giả lập | 0 | 0 đồng |
| P02: thay thế do sửa hành chính | Miễn phí theo chính sách giả lập | 0 | 0 đồng |
| C01 gắn P03 và H03 | Bản bổ sung tự chọn, đã chấp thuận và bàn giao | 1 × 10.000 | 10.000 đồng |

Kết quả: tổng phải thu thêm 10.000 đồng; SIM-PAYER-009 chịu 10.000 đồng; bảo hiểm 0 đồng; đã thu qua PAY01 là 10.000 đồng; hoàn tiền 0 đồng; còn phải thu 0 đồng.

Khóa nghiệp vụ của C01 liên kết với **dịch vụ bổ sung được chấp thuận**, không phải với callback, từng lần bấm mở, từng lần thử gửi hoặc từng dòng audit. Hai callback của P03 vẫn chỉ một dịch vụ. Một yêu cầu in mới chưa đồng nghĩa một dịch vụ có phí mới: phải xét lý do, thẩm quyền, chính sách và bằng chứng hoàn thành.

Nếu phát hiện đã thu hai lần, cần giữ cả hai chứng từ, xác định khoản trùng và xử lý điều chỉnh/hoàn tiền qua quy trình được phê duyệt. Không xóa giao dịch để số dư trông đúng. Không cộng khoản in bổ sung vào phí gốc của lượt hoặc phần bảo hiểm nếu chưa có căn cứ nghiệp vụ tương ứng.

### 7.5. Vì sao chọn các ranh giới thiết kế này?

1. **Khóa đích là phiên bản, không chỉ mã kết quả:** A01 chỉ chứng minh việc xác nhận v1. Cách chọn này giữ lịch sử người nhận U-B và buộc v2 có bằng chứng riêng của U-D, thay vì làm sai báo cáo phiên bản hiện hành.
2. **Tách ý định in, công việc, đầu ra và bàn giao:** P01/P03 có lúc chưa rõ đầu ra. Theo dõi riêng cho phép tra cứu công việc cũ mà không tạo giấy hoặc phí lần hai; mốc xác minh cũng không bị giả làm mốc giấy thực sự ra máy.
3. **Tổng hợp sự kiện logic nhưng giữ nguồn bằng chứng:** V01 gửi lại chỉ tính một lượt, V02 là hành động mới vẫn được tính. Nhờ vậy số liệu không tăng do truyền tải lặp mà điều tra vẫn tìm được các bản ghi nguồn.
4. **Khoản thu gắn dịch vụ và người chịu phí:** C01 được lập sau H03 theo SIM-PRINT-01, không theo callback. U-F có thể đối soát 10.000 đồng qua C01/PAY01 bằng metadata, không được mở nội dung kết quả và không đẩy phí sang bảo hiểm.

### 7.6. Bộ tiêu chí Given–When–Then cho sản phẩm mẫu

Bộ bảng số liệu ở 7.3–7.4 và các quy tắc dưới đây là đầu ra nghiệm thu của ca SIM-RPT-009; các mã trạng thái vẫn chỉ là thiết kế nội bộ giả lập.

| Mã | Given: dữ kiện đã có | When: hành động/sự kiện mới | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | V01 đã được ghi nhận và tính một lượt | Nguồn gửi lại cùng khóa V01 lúc 08:05:10 | Giữ liên kết tiếp nhận lặp; không tăng lượt; V02 lúc 08:07 vẫn là lượt mới |
| AC-02 | P01 đã gửi, phản hồi bị mất; chưa có đối soát | Lập báo cáo với bằng chứng đã biết lúc 08:12 | Hiển thị 0 bản đã xác nhận đầu ra và 1 công việc chưa rõ; không tự in lại, không khẳng định 0 bản thực tế |
| AC-03 | v2 có nghĩa vụ nhận riêng, A01 thuộc v1 | Ghi nhận D02 lần đầu cho v2 | Chỉ tăng nhận kỹ thuật v2; chưa coi v2 đã có xác nhận nghiệp vụ cho đến A02; truy vấn màn hình không tạo thêm bằng chứng nhận |
| AC-04 | Quyền U-B hết lúc 09:03 | U-B yêu cầu mở v2 lúc 09:04 | Từ chối truy cập mới, lưu dấu tối thiểu, không tăng lượt xem; bằng chứng v1 hợp lệ trước đó được giữ |
| AC-05 | P03 chỉ có một dịch vụ bổ sung đã chấp thuận; H03 đã bàn giao | PAY01 thu 10.000 đồng, sau đó callback P03 lặp | Có duy nhất C01; phải thu 10.000, đã thu 10.000, còn 0; không thêm bản hoặc khoản thu |
| AC-06 | v1 từng được in và bàn giao, nay v2 thay thế | Hiển thị trạng thái phiên bản hiện hành | Giữ lịch sử v1 theo quyền, hiển thị số liệu riêng v2 và tình trạng xử lý bản cũ; không tuyên bố đã thu hồi giấy chỉ vì đổi phiên bản |

## Lỗi thường gặp và cách sửa

| Tình huống và biểu hiện sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cổng trả “delivered”, người nhận chưa mở nhưng bị đánh dấu đã xem/đã xác nhận | Gộp biên nhận kỹ thuật với hành động con người làm đóng nhầm nghĩa vụ nhận | Giữ nhận kỹ thuật; nhiệm vụ xác nhận vẫn theo chính sách đã định, chỉ đổi khi có xác nhận hợp lệ |
| Tài liệu mở thất bại sau khi được phép nhưng vẫn tính xem thành công | Nhầm quyết định quyền với bằng chứng hiển thị làm số lượt xem cao hơn thực tế | Ghi quyết định quyền và kết quả cung cấp/hiển thị riêng; lượt hiển thị thất bại không tăng bộ đếm thành công |
| Người được ủy quyền nhận thay nhưng ghi như chính chủ tự nhận | Mất danh tính người thao tác và căn cứ đại diện, khó giải trình ai đã nhận | Lưu chủ thể thao tác, phạm vi đại diện và đối tượng được nhận thay; không thay actor bằng chính chủ |
| Hết quyền trong lúc chờ in nhưng dùng quyết định quyền cũ để tiếp tục | Xem quyền cũ như quyền vô thời hạn có thể dẫn đến cung cấp ngoài phạm vi | Giữ công việc, kiểm tra hiệu lực cho hành động mới và chuyển người có thẩm quyền xử lý |
| Biên nhận v1 đến muộn bị gắn vào v2 trên màn hình | Ghép theo “phiên bản mới nhất” làm v2 có bằng chứng nhận giả và sai báo cáo tại thời điểm | Ghép đúng mã, phiên bản và lần giao gốc; giữ cả thời điểm nguồn và thời điểm nhận |
| Mất phản hồi máy in rồi in lại ngay hoặc thu thêm một lần | Nhầm chưa rõ với thất bại có thể tạo hai bản giấy và hai khoản thu cho một dịch vụ | Đánh dấu chưa rõ, đối soát mã công việc và bằng chứng đầu ra; thử lại có kiểm soát chỉ sau quyết định phù hợp |
| Kẹt giấy, có phần đầu ra nhưng ghi đủ số bản yêu cầu | Lấy số lượng yêu cầu thay số thực tế dẫn đến bàn giao/đối soát thiếu | Ghi số lượng đã xác minh và phần chưa rõ; xử lý giấy lỗi an toàn theo chính sách, không tự coi phần giấy lỗi là bản hoàn chỉnh |
| Bàn giao sai người hoặc nhập nhầm rồi sửa đè lịch sử | Che mất sai lệch gốc, không phân biệt lỗi nhập liệu với sự cố cung cấp sai đối tượng | Kích hoạt xử lý sai lệch theo thẩm quyền, thêm điều chỉnh có lý do và bằng chứng liên quan; nếu giao sai thật thì xử lý sự cố riêng |
| Hai nguồn ghi cùng một sự kiện bị đếm hai lần hoặc xóa một nguồn | Không phân biệt hành động nghiệp vụ với bằng chứng đa nguồn; báo cáo sai hoặc mất dữ liệu điều tra | Giữ hai nguồn, liên kết cùng hành động đã xác minh và áp dụng quy tắc tổng hợp duy nhất |
| Xóa tùy tiện log để “dọn dữ liệu” hoặc hứa lưu vĩnh viễn | Không có căn cứ lưu/giữ/tiêu hủy làm mất bằng chứng hoặc giữ quá phạm vi cần thiết | Áp dụng chính sách được phê duyệt, kiểm tra yêu cầu giữ phục vụ điều tra và ghi bằng chứng tiêu hủy có kiểm soát |

Không dùng nhật ký làm công cụ xem lén nội dung ngoài phạm vi. Đối soát một sự cố không tự tạo quyền mới; người xử lý chỉ được đọc phần cần thiết theo phân công.

## Bài thực hành

Bốn bài dưới đây là bốn ca độc lập, không cộng số liệu với nhau hoặc với SIM-RPT-009. Chỉ xử lý metadata hành chính, không mở hay diễn giải nội dung chuyên môn.

### Bài tập 1: Phân loại mức bằng chứng

Kết quả giả lập SIM-RPT-W chỉ có v1. Theo thứ tự: U-W mở danh sách thông báo; hệ thống tạo PDF trước; U-W đủ quyền mở tài liệu với bằng chứng hiển thị thành công; APP-W gửi biên nhận kỹ thuật; U-W tạo một yêu cầu in một bản với quyền in đã được kiểm tra và cho phép; máy in nhận công việc đó vào hàng đợi; sau đó người có thẩm quyền xác minh một bản hoàn chỉnh. Chưa có hành động xác nhận nghiệp vụ, chưa bàn giao và không có khoản thu. Mỗi hành động chỉ xảy ra một lần, không có thông điệp lặp.

**Đầu ra:** Lập bảng sáu nhóm bằng chứng ở mục 2, ghi số lượng tương ứng và phân biệt số bản đã xác nhận với số bàn giao. Giải thích vì sao mở danh sách và tạo PDF không tăng lượt xem tài liệu.

### Bài tập 2: Biên nhận đến muộn và quyền hết hạn

Dùng một ca mới, không cộng với ca SIM-RPT-009:

- Kết quả `SIM-RPT-X` có v1 lúc 10:00 và v2 lúc 11:00.
- Một thông điệp giao v1 có biên nhận nguồn lúc 10:05 nhưng đến kho tổng hợp lúc 11:10.
- U-X có quyền đến 11:02, đã mở v1 lúc 10:06 và xác nhận v1 lúc 10:07.
- U-X thử mở v2 lúc 11:03, bị từ chối.
- Chính sách giả lập yêu cầu một xác nhận nghiệp vụ riêng cho mỗi phiên bản; v2 đang chờ xác nhận. Chưa có người nhận khác, chưa có bản in hoặc khoản thu.

Hãy xác định: biên nhận thuộc phiên bản nào; số lượt xem thành công mỗi phiên bản; nghĩa vụ xác nhận v2; cách báo cáo “đã biết lúc 11:05”; và dữ liệu thời gian cần giữ.

### Bài tập 3: Hai công việc hay một?

Một yêu cầu bổ sung `SIM-PX` được phép in một bản, giá giả lập 8.000 đồng chỉ phát sinh sau bàn giao. Công việc `SIM-JX` mất phản hồi. Ứng dụng gửi lại yêu cầu với cùng khóa chống lặp và nhận lại SIM-JX. Nhân viên đủ quyền đối soát một bản ra giấy và bàn giao bằng `SIM-HX`. Sau đó có ba callback cùng `source_event_id` báo hoàn thành. Không có yêu cầu in thêm nào khác; chưa thu tiền.

Hãy tính số yêu cầu nghiệp vụ, công việc duy nhất, bản đầu ra đã xác minh, khoản phải thu, tiền đã thu và công nợ. Nêu điều không được suy đoán trong giai đoạn mất phản hồi.

### Bài tập 4: Thiết kế báo cáo và điều chỉnh có kiểm soát

Ca SIM-RPT-Z có v1 lúc 14:00 và v2 sửa thông tin hành chính lúc 15:00 cùng ngày, UTC+07. Mỗi phiên bản cần xác nhận riêng. U-Z1 hết quyền lúc 14:59, U-Z2 có quyền từ 15:00. Dữ liệu v1 đã lưu riêng, bài này chỉ báo cáo v2 tại 15:20:

- APP-Z có một biên nhận kỹ thuật v2. U-Z1 thử mở v2 lúc 15:01, bị từ chối.
- U-Z2 mở v2 một lần lúc 15:03; hai nguồn S-A và S-B ghi hai audit ID khác nhau nhưng có cùng mã hành động ZACT1 và đã đối soát là cùng lượt mở. U-Z2 chủ động xác nhận v2 lúc 15:04.
- PZ1 là một bản thay thế miễn phí, có bằng chứng đầu ra và bàn giao HZ1 cho U-Z2. Khi nhập HZ1, nhân viên gõ nhầm mã người nhận thành U-Z1; chứng cứ giao nhận đã được xác minh thể hiện thực tế người nhận là U-Z2, không phải giao nhầm giấy.
- PZ2 được chấp thuận cho hai bản bổ sung, đơn giá giả lập 12.000 đồng/bản, chỉ phát sinh phải thu sau bàn giao. Phản hồi PZ2 bị mất, chưa rõ có đầu ra không, chưa có bàn giao hoặc khoản thu. Người trả giả lập chịu 100%, bảo hiểm 0 đồng nếu dịch vụ đủ điều kiện tính phí.

**Đầu ra:** (a) Bảng số đếm v2 gồm nhận kỹ thuật, lượt xem, truy cập bị từ chối, xác nhận nghiệp vụ, bản đã xác nhận, bàn giao, công việc chưa rõ và số bản yêu cầu của công việc đó; (b) phải thu, đã thu, còn phải thu hiện tại, tách giá trị dự kiến khỏi công nợ; (c) mẫu trường cho bản ghi điều chỉnh HZ1 và ít nhất bốn tiêu chí Given–When–Then kiểm chứng quyền, đa nguồn, phiên bản, điều chỉnh hoặc in chưa rõ. Không dùng điều chỉnh nhập liệu để xóa dấu vết gốc hay để tuyên bố một sự cố giao sai đã được giải quyết.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** Sáu nhóm lần lượt là xem tài liệu thành công 1, nhận kỹ thuật 1, xác nhận nghiệp vụ 0, yêu cầu in 1, hoàn thành in có bằng chứng 1 và bàn giao giấy 0. Có 1 bản giấy được xác nhận đầu ra nhưng chưa có bàn giao. Mở danh sách chỉ chứng minh truy cập danh sách; tạo PDF là xử lý nền, nên cả hai không chứng minh U-W đã mở tài liệu. Sự kiện vào hàng đợi có thể lưu riêng nhưng không tạo thêm lần hoàn thành in.

**Bài 2:** Biên nhận gắn v1 và lần giao gốc; v1 có một lượt xem thành công, v2 có 0. Xác nhận v1 không chuyển sang v2; nghĩa vụ v2 còn chờ theo giả định có yêu cầu xác nhận. Lúc 11:05 kho tổng hợp chưa biết biên nhận đến lúc 11:10, nên không được hồi tố nó thành thông tin đã biết ở báo cáo tại 11:05. Giữ thời điểm nguồn, thời điểm nhận, múi giờ, liên kết phiên bản và hiệu lực quyền. Nhật ký từ chối 11:03 không phải một lượt xem thành công.

**Bài 3:** Một yêu cầu nghiệp vụ, một công việc, một bản đầu ra được xác minh và một bàn giao. Một khoản phải thu 8.000 đồng, đã thu 0 đồng, còn phải thu 8.000 đồng. Ba callback cùng nguồn/sự kiện không tạo thêm dịch vụ. Trong lúc mất phản hồi, chưa biết đầu ra vật lý; không được mặc định thất bại, thành công, hoặc tự in thêm. Mức phí là giả định của bài, không áp dụng ngoài tình huống này.

**Bài 4:** Bảng v2 có nhận kỹ thuật 1; xem thành công 1 (hai nguồn cùng ZACT1); truy cập bị từ chối 1; xác nhận nghiệp vụ 1; bản đầu ra xác nhận 1; bàn giao thành công 1; công việc chưa rõ 1 với 2 bản yêu cầu. Không cộng 2 bản chưa rõ vào đầu ra, cũng không nói chúng chắc chắn chưa được in. Hiện phải thu 0 đồng, đã thu 0 đồng, còn phải thu 0 đồng; 2 × 12.000 = 24.000 đồng chỉ là giá trị dự kiến nếu đủ điều kiện bàn giao, chưa là công nợ. Bảo hiểm hiện không có khoản phải chịu trong ca.

Bản điều chỉnh có thể chứa: correction_id SIM-COR-Z1; target_id HZ1; trường sai recipient_id; giá trị đã nhập U-Z1; giá trị đúng U-Z2; lý do “lỗi nhập mã”; evidence_ref tham chiếu chứng cứ được phép; recorder_id, approver_id và corrected_at có múi giờ; liên kết phiên bản v2. Bản HZ1 gốc được giữ; chỉ người có quyền đọc bằng chứng liên quan. Đây là sửa metadata theo chứng cứ, không phải cấp quyền hồi tố cho U-Z1.

Các tiêu chí có thể kiểm thử: Given quyền U-Z1 đã hết, When yêu cầu mở v2, Then từ chối và không tăng lượt xem; Given S-A/S-B cùng ZACT1 đã đối soát, When tổng hợp, Then tính một lượt nhưng giữ hai audit; Given có xác nhận v1 bất kỳ, When báo cáo v2, Then chỉ dùng xác nhận riêng v2; Given HZ1 nhập nhầm nhưng chứng cứ đúng U-Z2, When điều chỉnh được duyệt, Then thêm bản điều chỉnh và vẫn truy được bản gốc; Given PZ2 mất phản hồi, When báo cáo tại 15:20, Then hiển thị chưa rõ, không tự in lại hay lập khoản phải thu. Các quy tắc giữ đúng giới hạn bằng chứng và không thu trước mốc của bài tập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biên nhận của tài khoản tích hợp không phải xác nhận của người nhận?
2. Cùng một người mở hai lần và cùng một sự kiện gửi lại hai lần khác nhau thế nào?
3. Khi sửa thành v2, những bằng chứng nào của v1 cần giữ và những nghĩa vụ nào cần xét lại?
4. “Máy in nhận công việc” khác “có giấy” và “đã bàn giao” ở đâu?
5. Tại sao quyền lúc tạo công việc chưa đủ cho một hành động mới diễn ra sau khi quyền hết hạn?
6. Đơn vị nào quyết định khoản phí hợp lệ: sự kiện audit, callback hay dịch vụ được chấp thuận?

<details>
<summary>Định hướng trả lời</summary>

1. Chủ thể kỹ thuật chỉ chứng minh mức tiếp nhận thuộc hợp đồng hệ thống; chưa có hành động con người xác nhận theo phạm vi nghiệp vụ.
2. Hai hành động mới có hai mã sự kiện hợp lệ có thể tạo hai lượt; gửi lại cùng mã là lặp truyền tải, không thêm lượt nghiệp vụ.
3. Giữ người thao tác, thời điểm, phiên bản, quyền và bằng chứng gốc v1. Đánh giá việc thông báo/giao/xác nhận v2 theo loại thay đổi và chính sách, không sao chép trạng thái v1.
4. Ba mốc có ba loại bằng chứng; nhận vào hàng đợi không bảo đảm đầu ra, đầu ra không bảo đảm đúng người nhận.
5. Quyền có phạm vi và hiệu lực; lịch sử cho phép không cấp quyền tiếp tục vô thời hạn.
6. Dịch vụ được chấp thuận và điều kiện tính phí đã định. Sự kiện kỹ thuật chỉ là bằng chứng hỗ trợ; không tự sinh khoản thu lặp.

</details>

## Checklist nghiệm thu

Các tiêu chí sau áp dụng cho mô hình giả lập trong bài:

- [ ] Kiểm chứng **đạt/không đạt**: **Phân loại đúng bằng chứng:** nhận kỹ thuật không tự làm tăng lượt xem, xác nhận nghiệp vụ hoặc bàn giao.
- [ ] Kiểm chứng **đạt/không đạt**: **Không nâng trạng thái khi thiếu bằng chứng:** quyền cho phép, tài liệu trả thành công, hiển thị, đầu ra giấy và bàn giao được phân biệt.
- [ ] Kiểm chứng **đạt/không đạt**: **Ràng buộc phiên bản:** mọi lượt xem/xác nhận/in có đích phiên bản; A01 của v1 không hoàn thành nghĩa vụ v2.
- [ ] Kiểm chứng **đạt/không đạt**: **Quyền hiện hành:** U-B bị từ chối lúc 09:04; lịch sử U-B hợp lệ trước 09:03 vẫn còn.
- [ ] Kiểm chứng **đạt/không đạt**: **Chống lặp đúng mức:** gửi lại V01 không tăng lượt xem; V02 mới vẫn tăng; callback P03 không tăng bản hay phí.
- [ ] Kiểm chứng **đạt/không đạt**: **Đối soát tình trạng chưa rõ:** ở 08:12 không khẳng định thất bại hoặc số bản thực tế bằng 0.
- [ ] Kiểm chứng **đạt/không đạt**: **Sửa sai có dấu vết:** điều chỉnh người nhận/số bản giữ được bản ghi gốc, lý do và người xử lý.
- [ ] Kiểm chứng **đạt/không đạt**: **Minh bạch tài chính:** ba bản giấy không biến thành ba khoản 10.000 đồng; tổng thu thêm duy nhất là 10.000 đồng trong ca.
- [ ] Kiểm chứng **đạt/không đạt**: **Phân quyền báo cáo:** U-F đối soát C01/PAY01 bằng metadata được phép, không cần nội dung kết quả.
- [ ] Kiểm chứng **đạt/không đạt**: **Tái lập báo cáo:** cùng phạm vi phiên bản và mốc hiểu biết cho cùng số đếm; sự kiện đến muộn có nguồn và cách hiệu chỉnh rõ ràng.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở và đối chiếu trên trang chính thức theo phiên bản **FHIR R4, v4.0.1**. Bài dùng chúng để phân biệt vai trò mô hình, không khẳng định toàn bộ quy trình giả lập đã là một profile tuân thủ FHIR:

- [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): phạm vi nhật ký an toàn, nhiều bên cùng ghi một hành động, bảo vệ tính toàn vẹn và kiểm soát truy cập nhật ký.
- [HL7 FHIR R4 Communication](https://hl7.org/fhir/R4/communication.html): bản ghi thông tin truyền giữa bên gửi và bên nhận, khác với nhật ký tổng quát của mọi thao tác.
- [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html): mô hình theo dõi thực hiện công việc, không thay thế bằng chứng đầu ra vật lý.
- [HL7 FHIR R4 Security](https://www.hl7.org/fhir/R4/security.html): xác thực, phân quyền, audit, đồng bộ thời gian và trách nhiệm áp dụng chính sách an toàn.
- [HL7 FHIR R4 DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): mô hình tài liệu kết quả và các bản biểu diễn. Bài này chỉ sử dụng khía cạnh định danh/liên kết vận hành, không diễn giải nội dung kết quả.

Các mã trạng thái, cách tính phí, phân công vai trò và mốc thời gian trong ví dụ đều là thiết kế học tập có chủ đích. Trước triển khai thật cần xác lập chính sách, hợp đồng trao đổi, thẩm quyền và yêu cầu bảo vệ thông tin tại nơi áp dụng; không suy ra tính hợp pháp chỉ từ việc có nhật ký hoặc dùng FHIR.
