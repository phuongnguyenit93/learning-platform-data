# Đo thời gian chờ bằng mốc đến thực tế và mốc bắt đầu phục vụ

> **Trọng tâm bài học:** Đo khoảng chờ của đúng lượt, đúng công đoạn bằng hai sự kiện đến thực tế và bắt đầu phục vụ có bằng chứng. **Nguyên tắc cốt lõi:** Không thay hai mốc này bằng giờ hẹn, giờ gọi số hoặc giờ nhập dữ liệu; luôn công bố mẫu số cùng lượt còn chờ, rời/hủy và lỗi mốc để tránh diễn giải sai báo cáo.

> **Phạm vi:** Phân tích vận hành hàng đợi trong cơ sở y tế, không đánh giá tình trạng sức khỏe, không quyết định thứ tự ưu tiên lâm sàng và không hướng dẫn chẩn đoán hoặc điều trị. Tất cả mã định danh, thời gian, khoản tiền và ngưỡng minh họa trong bài đều là dữ liệu giả lập. Quy tắc đo phải được cơ sở xác nhận trước khi áp dụng thực tế.

## Mục tiêu học tập

- Thống nhất điểm đến, công đoạn phục vụ, đơn vị đếm và hai mốc đo.
- Phân biệt thời điểm sự việc xảy ra với thời điểm dữ liệu được ghi nhận.
- Tính thời gian chờ cho lượt đủ dữ kiện, đồng thời tách lượt còn chờ, bỏ về và thiếu dữ liệu.
- Công bố đúng tử số, mẫu số, kỳ lấy lượt và thời điểm chốt của từng chỉ số.
- Đặt quy tắc kiểm chứng dữ liệu khi gọi lại, chuyển hàng đợi, gộp hồ sơ và sửa mốc thời gian.

## 1. Câu hỏi nghiệp vụ cần trả lời

Một cơ sở giả lập muốn biết: **Từ lúc người bệnh thực sự có mặt tại điểm đến đã quy định đến lúc thực sự bắt đầu được phục vụ ở công đoạn đang đo, họ đã chờ bao lâu?**

Câu hỏi này khác với “đã qua bao lâu từ khi đặt lịch”, “nhân viên ghi sổ lúc nào” hoặc “hệ thống đã gọi số lúc nào”. Nếu dùng sai mốc, báo cáo có thể trông tốt hơn mà trải nghiệm chờ không thay đổi.

Không cần học lại kỹ thuật BA tổng quát. Trọng tâm ở đây là các quyết định nghiệp vụ khiến cùng một dữ liệu hàng đợi có thể tạo ra những con số rất khác nhau.

## 2. Khóa phạm vi trước khi viết công thức

### 2.1. Một đơn vị đo không phải một người bệnh

Trong bài, đơn vị đo là **một lượt đến cho công đoạn phục vụ đầu tiên thuộc phạm vi báo cáo**. Mỗi lượt có `queue_episode_id` ổn định. Một người bệnh có thể có nhiều lượt ở những ngày khác nhau; một lượt khám cũng có thể đi qua nhiều công đoạn.

| Đối tượng | Ý nghĩa đối với phép đo |
|---|---|
| Hồ sơ người bệnh | Định danh người bệnh; không phải khóa đếm thời gian chờ |
| Lịch hẹn | Kế hoạch về thời gian và dịch vụ; có thể hủy, đổi hoặc bị tạo trùng |
| Lượt khám | Ngữ cảnh thực tế của lần đến; không đồng nhất với lịch hẹn |
| Lượt hàng đợi/công đoạn | Đơn vị tính của chỉ số đã định nghĩa; phải liên kết đúng lượt khám |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ; không chứng minh dịch vụ đã bắt đầu |
| Kết quả | Đầu ra có thể được trả hoặc điều chỉnh sau đó; không phải mốc bắt đầu phục vụ |

Không nối trực tiếp một lượt hàng đợi với nhiều dòng chỉ định, nhiều phiên bản kết quả hoặc nhiều giao dịch thu tiền rồi đếm số dòng sau phép nối. Một lượt có ba kết quả vẫn có thể chỉ có **một** khoảng chờ của công đoạn đang đo.

### 2.2. Điểm đến và điểm bắt đầu phải cụ thể

Ví dụ hợp đồng đo của bài:

- **Điểm đến:** quầy tiếp nhận ngoại trú giả lập của cơ sở A, nơi xác nhận người bệnh đã có mặt cho lượt đang xét.
- **Điểm bắt đầu phục vụ:** thời điểm nhân viên tại bàn phục vụ đầu tiên trong phạm vi thực sự bắt đầu tương tác nghiệp vụ với người bệnh.
- **Khoảng đo:** từ đến thực tế đến bắt đầu phục vụ đầu tiên, bao gồm cả thời gian làm thủ tục trước đó.
- **Đối tượng:** lượt đến thực tế, gồm có hẹn và không hẹn; báo cáo thêm theo hai nhóm này.
- **Không bao gồm:** cuộc hẹn chưa có bằng chứng đến, dòng thử nghiệm, bản ghi nhập nhầm đã xác nhận.

Nếu cần đo hàng đợi của một điểm dịch vụ ở phía sau, phải định nghĩa thêm thời điểm người bệnh đến hoặc sẵn sàng tại **đúng điểm đó**. Không lấy giờ đến toàn cơ sở để gọi là “chờ riêng tại quầy trả kết quả”. Ngược lại, cũng không lấy giờ vào hàng đợi sau làm mất thời gian đã chờ trước đó khi báo cáo toàn hành trình.

FHIR R4 phân biệt Appointment dùng cho việc lập lịch và Encounter phản ánh tương tác thực tế; tài liệu cũng nêu việc đã đến địa điểm không nhất thiết là đã bắt đầu Encounter. Điều đó hỗ trợ việc tách các khái niệm, nhưng không thay cơ sở quyết định ranh giới của chỉ số địa phương. [HL7 FHIR R4: Encounter, Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html#bnr)

## 3. Phân biệt các mốc thường bị đánh đồng

| Mốc | Định nghĩa trong tình huống giả lập | Không được tự thay bằng |
|---|---|---|
| `scheduled_at` | Giờ hẹn theo kế hoạch đang có hiệu lực | Giờ đến thực tế |
| `arrived_at` | Giờ thực tế có mặt tại điểm đến đã thống nhất, có nguồn xác nhận | Giờ tạo lịch, giờ mở màn hình hay giờ nhập bù |
| `registration_completed_at` | Giờ hoàn tất thủ tục tiếp nhận theo quy trình giả lập | Giờ đến hoặc giờ bắt đầu phục vụ ở bàn sau |
| `queue_entered_at` | Giờ được đưa vào hàng đợi của công đoạn | Giờ đến toàn cơ sở nếu hai sự kiện khác nhau |
| `called_at[]` | Danh sách các lần gọi số đến phục vụ | Bằng chứng đã thực sự bắt đầu phục vụ |
| `service_started_at` | Giờ thực tế bắt đầu phục vụ tại công đoạn đang đo, có sự kiện hợp lệ | Giờ gọi số, mở hồ sơ, thu tiền hoặc tạo chỉ định |
| `service_ended_at` | Giờ kết thúc công đoạn, nếu có | Giờ bắt đầu công đoạn |
| `recorded_at` | Giờ hệ thống tiếp nhận/lưu sự kiện | Thời điểm sự việc xảy ra trong thực tế |

Cụm “vào sổ nhận” rất dễ mơ hồ. BA cần hỏi đó là lúc bắt đầu nhập, lúc hoàn tất thủ tục hay một trường giờ đến được nhân viên nhập lại. Chỉ dùng tên trường kỹ thuật mà không có định nghĩa nghiệp vụ thì chưa đủ.

Trong FHIR R4, `Appointment.status = arrived` diễn đạt việc đã đến và đang chờ; `checked-in` diễn đạt việc công tác hành chính trước lượt đã hoàn tất. Hai ý nghĩa này không nên bị gộp thành một nút “đã tiếp nhận” thiếu lịch sử. Đây là tham chiếu ngữ nghĩa, không phải yêu cầu triển khai nguyên trạng màn hình của bài. [HL7 FHIR R4: AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html)

Tương tự, FHIR R4 phân biệt `Encounter.status = arrived` với `in-progress`. Tuy nhiên, trạng thái hiện tại không tự cung cấp đầy đủ giờ chuyển trạng thái, và phạm vi Encounter có thể rộng hơn công đoạn đang đo. Phải xác nhận ánh xạ sự kiện và lưu lịch sử; không mặc định bất kỳ lần chuyển `in-progress` nào cũng là mốc bắt đầu của mọi hàng đợi. [HL7 FHIR R4: EncounterStatus](https://hl7.org/fhir/R4/codesystem-encounter-status.html), [Encounter: Status Management](https://hl7.org/fhir/R4/encounter.html#statemachine)

### Ví dụ một lượt

```text
08:00  Đến thực tế tại điểm tiếp nhận
08:05  Hoàn tất ghi nhận tiếp nhận
08:07  Vào hàng đợi của bàn phục vụ
08:10  Gọi số lần đầu
08:11  Gọi lại
08:12  Bắt đầu phục vụ thực tế
08:28  Kết thúc công đoạn
```

- Chờ từ đến đến bắt đầu phục vụ: `08:12 - 08:00 = 12 phút`.
- Từ đến đến hoàn tất tiếp nhận: `5 phút`.
- Từ hoàn tất tiếp nhận đến bắt đầu phục vụ: `7 phút`.
- Từ vào hàng đợi công đoạn đến bắt đầu phục vụ: `5 phút`.
- Từ gọi lần đầu đến bắt đầu phục vụ: `2 phút`.
- Thời lượng phục vụ: `16 phút`, không phải thời gian chờ.

Không cộng tất cả các khoảng trên: một số khoảng nằm trong nhau. Các khoảng phân rã chỉ cộng được khi chúng không chồng lấn và phủ đúng hai đầu của khoảng tổng.

## 4. Công thức và những lựa chọn phải công bố

### 4.1. Công thức chính

Với lượt `i` có hai mốc thực tế hợp lệ:

```text
W_i = service_started_at_i - arrived_at_i
wait_minutes_i = W_i tính theo giây / 60
Điều kiện: service_started_at_i >= arrived_at_i
```

Lưu thời điểm đủ độ chính xác theo nguồn; tính bằng giây trước khi trình bày phút. Không làm tròn từng mốc về phút hoặc làm tròn từng lượt rồi mới tổng hợp. Nếu nguồn chỉ chính xác đến phút, phải công bố giới hạn này; giá trị 0 phút khi đó không chứng minh không chờ đến từng giây.

**Không dùng các cách sửa tiện tay sau:**

- `max(0, start - arrival)` để che thời gian âm.
- `abs(start - arrival)` để biến sai thứ tự thành khoảng chờ hợp lệ.
- Điền thời gian thiếu bằng `0`, giờ hẹn hoặc giờ lưu bản ghi.
- Chọn mốc đến muộn nhất sau khi gọi lại để làm thời gian chờ ngắn đi.
- Dùng `max(arrived_at, scheduled_at)` mà vẫn đặt tên chỉ số là “từ đến thực tế”.

### 4.2. Đến sớm, đến muộn và giờ hẹn

Nếu giờ hẹn là 08:30, đến lúc 08:10 và bắt đầu lúc 08:30, người bệnh đã chờ thực tế **20 phút** theo chỉ số của bài. Dịch vụ bắt đầu đúng giờ hẹn không làm khoảng này bằng 0.

Có thể tạo chỉ số phụ “độ trễ bắt đầu so với giờ hẹn”, với quy ước rõ về giá trị âm hoặc việc chỉ lấy phần trễ. Không thay chỉ số chính bằng chỉ số phụ mà giữ nguyên nhãn. Đến muộn cũng không cho phép tự chuyển mốc đến về giờ hẹn.

Các khoảng do người bệnh đến sớm, thủ tục tiếp nhận, chờ tài nguyên hay chuyển địa điểm có thể được phân tích nguyên nhân riêng. Chưa có bằng chứng thì không tự quy trách nhiệm cho người bệnh, tiếp nhận hoặc bàn phục vụ.

### 4.3. Tạm vắng và tạm dừng

Trong hợp đồng đo giả lập này, thời gian từ đến đến bắt đầu là **thời gian trôi qua nguyên trạng**, không tự trừ tạm vắng, nghỉ giao ca hoặc sự cố hệ thống.

Nếu cơ sở muốn thêm “thời gian chờ sau điều chỉnh”, cần đặc tả loại khoảng được trừ, ai xác nhận, cách xử lý chồng lấn và phiên bản quy tắc. Phải hiển thị riêng với thời gian nguyên trạng. Người dùng không được bấm “tạm dừng” chỉ để tránh một ngưỡng báo cáo. Bài không định nghĩa loại tạm dừng nào là yêu cầu chuyên môn hay lâm sàng.

### 4.4. Lượt chưa bắt đầu không có kết quả chờ cuối cùng

| Tình trạng tại thời điểm chốt | Cách biểu diễn |
|---|---|
| Đã bắt đầu và đủ cặp mốc hợp lệ | Tính thời gian chờ đã quan sát đến phục vụ |
| Còn chờ, có giờ đến hợp lệ | Tính thời gian đã trôi qua đến thời điểm chốt, ghi rõ “đang chờ” |
| Bỏ về/hủy trước phục vụ | Ghi kết cục và giờ rời/hủy; có thể tính thời gian trước khi rời, không coi là đã được phục vụ |
| Trạng thái báo đã phục vụ nhưng thiếu mốc bắt đầu | Lỗi dữ liệu cần đối soát, không gán 0 |
| Thiếu hoặc mâu thuẫn mốc đến | Chưa đủ điều kiện xác định khoảng chờ; ghi vào danh sách chất lượng dữ liệu |

Thời gian đang chờ là quan sát **chưa có điểm kết thúc phục vụ**. Không trộn các giá trị này vào trung bình của lượt đã bắt đầu, và cũng không làm chúng biến mất khỏi bảng điều hành. Nếu cần phân tích thống kê thời gian đến sự kiện cho cả lượt chưa kết thúc, phải thiết kế một phương pháp riêng; trung bình đơn giản của các lượt đã bắt đầu không trả lời câu hỏi đó.

## 5. Từ quy trình đến nhật ký sự kiện

```mermaid
flowchart TD
    A[Đến thực tế tại điểm đo] --> B[Hoàn tất tiếp nhận]
    B --> C[Vào hàng đợi công đoạn]
    C --> D[Gọi số]
    D --> E{Đã thực sự bắt đầu?}
    E -->|Chưa, gọi lại| D
    E -->|Có bằng chứng| F[Ghi mốc bắt đầu phục vụ]
    C --> G[Rời hoặc hủy trước phục vụ]
    D --> G
    F --> H[Tính chờ từ mốc đến gốc]
    G --> I[Báo kết cục riêng, không giả lập mốc bắt đầu]
```

Sơ đồ là luồng phổ biến của cơ sở giả lập, không có nghĩa mọi lượt bắt buộc có đủ sự kiện trung gian mới tính được chỉ số chính. Nếu một lượt có mốc đến và bắt đầu hợp lệ nhưng thiếu giờ gọi, vẫn có thể tính khoảng chờ chính, đồng thời báo thiếu sự kiện gọi ở kiểm soát riêng. Ngược lại, đủ giờ ghi sổ và giờ gọi chưa đủ thay cho hai đầu đo.

### 5.1. Dữ liệu tối thiểu của một sự kiện

| Trường | Mục đích |
|---|---|
| `event_id`, `source_system` | Nhận diện sự kiện và chống xử lý lại cùng một thông điệp |
| `queue_episode_id`, `stage_code` | Xác định đúng lượt và đúng công đoạn |
| `encounter_id` | Liên kết lượt khám; không thay thế khóa công đoạn |
| `event_type` | Đến, hoàn tất tiếp nhận, vào hàng đợi, gọi, bắt đầu, rời, hủy, sửa mốc |
| `occurred_at` | Thời điểm nghiệp vụ thực sự xảy ra |
| `recorded_at` | Thời điểm hệ thống ghi nhận |
| `actor_id` hoặc thiết bị nguồn | Truy vết người/thiết bị xác nhận |
| `evidence_method`, `time_precision` | Nguồn bằng chứng và độ chính xác của mốc |
| `supersedes_event_id`, lý do sửa | Liên kết sửa sai mà không xóa lịch sử |

Không cần đưa tên, chẩn đoán hay nội dung kết quả lên báo cáo thời gian chờ. `actor_id` dùng để kiểm tra ghi nhận, không mặc nhiên là người chịu trách nhiệm cho toàn bộ thời gian chờ.

Ví dụ cấu trúc sự kiện nghiệp vụ tự thiết kế, **không phải JSON resource FHIR**:

```json
{
  "event_id": "SIM-E-Q01-START-1",
  "source_system": "SIM-SERVICE-DESK",
  "queue_episode_id": "Q01",
  "stage_code": "FIRST_SERVICE",
  "encounter_id": "SIM-VISIT-001",
  "event_type": "SERVICE_STARTED",
  "occurred_at": "2026-04-06T08:12:00+07:00",
  "recorded_at": "2026-04-06T08:12:03+07:00",
  "actor_id": "SIM-STAFF-07",
  "evidence_method": "staff_confirmed",
  "time_precision": "second"
}
```

Đồng bộ thời gian và ghi cả ngày, giờ, độ lệch múi giờ. Chỉ lưu `08:12` không đủ phân biệt lượt qua ngày hoặc dữ liệu từ nguồn khác múi giờ. Khi dùng FHIR, cần tuân theo kiểu thời gian của trường tương ứng: R4 phân biệt `instant` cho mốc hệ thống chính xác và `dateTime` có thể có độ chính xác khác; giờ-phút trong `dateTime` đi kèm múi giờ. [HL7 FHIR R4: Primitive Types](https://hl7.org/fhir/R4/datatypes.html#primitive)

### 5.2. Các quy tắc xử lý không được làm mất dấu

1. **Thông điệp gửi lại:** cùng định danh sự kiện và cùng nguồn thì không tạo lượt hay lần bắt đầu thứ hai. Nếu cùng định danh nhưng nội dung khác, đưa vào xử lý xung đột thay vì âm thầm nhận bản đến sau.
2. **Hai sự kiện có mã khác nhưng cùng ý nghĩa:** cần đối soát trùng ngữ nghĩa; không chỉ khử theo thời gian gần nhau vì có thể là hai lượt thật.
3. **Gọi nhiều lần:** lưu từng lần gọi. Chỉ mốc bắt đầu có bằng chứng mới kết thúc khoảng chờ chính.
4. **Bắt đầu bị bấm nhầm:** người có thẩm quyền hủy hiệu lực sự kiện sai, nêu lý do và liên kết sự kiện đúng. Khi đó dùng lần bắt đầu thực tế hợp lệ, không giữ mốc sai chỉ vì nó sớm nhất.
5. **Chuyển bàn nhưng vẫn cùng công đoạn chờ đầu tiên:** giữ mốc đến gốc và lịch sử chuyển. Nếu tạo lượt con phục vụ thống kê tài nguyên, phải có liên kết để không tăng gấp đôi số lượt chính.
6. **Công đoạn mới hoặc quay lại thật sự:** xác định một đơn vị đo mới theo chính sách đã phê duyệt. Không tạo lượt mới chỉ vì gọi lại hoặc đổi phòng.
7. **Dữ liệu nhập bù:** lưu cả thời điểm thực tế đã xác minh và giờ nhập bù; không đưa giờ nhập bù vào công thức chính.

## 6. Hợp đồng chỉ số và mẫu số

Một tên “thời gian chờ trung bình” không đủ để nghiệm thu báo cáo. Hợp đồng đo giả lập cần có ít nhất:

| Thành phần | Quy định cho bài thực hành |
|---|---|
| Mã/phiên bản | `SIM-WAIT-ARRIVAL-START/v1` |
| Đơn vị đếm | Một lượt đến thực tế cho công đoạn đầu tiên đã định nghĩa |
| Kỳ lấy lượt | Theo mốc đến thực tế, khoảng nửa mở `[từ, đến)` |
| Múi giờ báo cáo | `+07:00`; phép trừ thực hiện trên thời điểm đã chuẩn hóa |
| Điểm kết thúc | Lần bắt đầu thực tế có hiệu lực của đúng công đoạn |
| Loại khoảng | Thời gian trôi qua nguyên trạng, không trừ tạm dừng |
| Điều kiện vào thống kê chờ hoàn tất | Hai mốc hợp lệ, không âm, bắt đầu không sau thời điểm chốt |
| Phân nhóm | Cơ sở, điểm phục vụ, công đoạn, có hẹn/không hẹn; nhóm chưa rõ hiển thị riêng |
| Cách làm tròn | Tính từ dữ liệu gốc; chỉ làm tròn kết quả hiển thị |
| Phiên bản dữ liệu | Thời điểm chốt nghiệp vụ và thời điểm dữ liệu được trích xuất |

### 6.1. Các chỉ số phải đứng cạnh nhau

Gọi `N_arrived` là số lượt có mốc đến hợp lệ nằm trong kỳ; `N_valid_started` là số trong đó đã bắt đầu với cặp mốc hợp lệ tại thời điểm chốt.

```text
Trung bình chờ của lượt đã bắt đầu
    = tổng wait_minutes hợp lệ / N_valid_started

Tỷ lệ chờ không quá T trong các lượt đã bắt đầu hợp lệ
    = số lượt có wait_minutes <= T / N_valid_started

Tỷ lệ đã có kết quả chờ hợp lệ tại thời điểm chốt
    = N_valid_started / N_arrived
```

Chỉ số thứ ba là mức bao phủ **kết quả quan sát tại thời điểm chốt**, không tự động là tỷ lệ đầy đủ dữ liệu: lượt còn chờ có thể hoàn toàn đúng dữ liệu nhưng chưa có điểm kết thúc.

Cần hiển thị thêm số lượt còn chờ, bỏ về/hủy trước phục vụ, lỗi cặp mốc và bản ghi chưa xác định được kỳ đến. Với lượt mà trạng thái khẳng định đã bắt đầu, có thể tính riêng tỷ lệ đủ cặp mốc hợp lệ trên nhóm trạng thái đó để kiểm soát dữ liệu.

- Mẫu số bằng 0: hiển thị “không có lượt đủ điều kiện”, không hiển thị 0 phút hay 0% như một kết quả đo được.
- Không lấy trung bình cộng các trung bình từng bàn. Nếu cần số chung, dùng tổng thời gian và tổng số lượt đủ điều kiện hoặc trọng số đúng theo số lượt.
- Công bố trung vị và một phân vị cao cùng số lượt để không che nhóm chờ dài. Quy ước phân vị phải cố định; bài dùng phương pháp thứ hạng gần nhất `P90 = x[ceil(0,9 × n)]` sau sắp tăng dần, đánh số từ 1.
- Mẫu nhỏ làm phân vị thay đổi mạnh. Không so sánh hai bàn chỉ bằng P90 mà bỏ qua số lượt, khung giờ và cơ cấu lượt.

### 6.2. Hai mốc chốt khác nhau

- **Thời điểm chốt nghiệp vụ:** chỉ nhận sự kiện thực tế xảy ra đến mốc này.
- **Thời điểm trích xuất dữ liệu:** những sự kiện nào đã đến hệ thống khi chạy báo cáo.

Ví dụ báo cáo chốt nghiệp vụ lúc 11:00, trích xuất lúc 11:05. Một mốc bắt đầu 10:20 nhập bù lúc 11:03 có thể được tính nếu đã xác minh và đáp ứng hợp đồng đo. Nếu đến 11:10 mới nhận được, báo cáo bản 11:05 chưa có nó; phiên bản hiệu chỉnh sau phải công bố thay đổi. Không lặng lẽ sửa số đã phát hành mà không lưu phiên bản.

Một lượt đến lúc 23:55 ngày D, bắt đầu 00:10 ngày D+1 có khoảng chờ **15 phút** và thuộc kỳ đến ngày D nếu hợp đồng lấy lượt theo ngày đến. Không trừ riêng phần giờ trên đồng hồ; không chuyển lượt sang ngày D+1 chỉ vì phục vụ sau nửa đêm.

## 7. Sản phẩm mẫu: Báo cáo chờ có đối soát đầu-cuối

### 7.1. Điều kiện chung

- Cùng cơ sở, cùng công đoạn đầu tiên; mọi ngày giờ trong bảng là ngày **06/04/2026**, múi giờ **+07:00**.
- Kỳ lấy lượt theo giờ đến: **[08:00, 10:00)**; chốt nghiệp vụ **11:00**; trích xuất **11:05**.
- Các mốc được ghi nhận hợp lệ và đã có trong bản trích xuất, trừ các ô thiếu hoặc lỗi được chỉ rõ.
- “Đã bắt đầu” là nhãn nghiệp vụ để đối soát, không tự thay cho sự kiện thời gian.
- Bảng có 12 bản ghi lượt cần đối soát; Q10 chưa xác định được có thuộc kỳ đến hay không.

| Lượt | Đến thực tế | Xong tiếp nhận | Gọi lần đầu | Bắt đầu phục vụ | Kết cục/ghi chú tại 11:00 |
|---|---|---|---|---|---|
| Q01 | 08:00 | 08:05 | 08:10 | 08:12 | Đã bắt đầu |
| Q02 | 08:10 | 08:12 | 08:25 | 08:30 | Đã bắt đầu; giờ hẹn 08:30 |
| Q03 | 08:20 | 08:28 | 08:32 | 08:35 | Đã bắt đầu; thông điệp bắt đầu gửi lại cùng `event_id` |
| Q04 | 08:30 | 08:40 | 08:55 | 09:00 | Đã bắt đầu |
| Q05 | 08:40 | 08:40 | 08:40 | 08:40 | Đã bắt đầu; nguồn chỉ có độ chính xác phút |
| Q06 | 08:50 | 08:54 | 09:40 | 10:20 | Đã bắt đầu; gọi lại 10:15, tạm vắng 09:00–09:10 |
| Q07 | 09:00 | 09:02 | 09:20 | Thiếu vì chưa bắt đầu | Bỏ về lúc 09:25 |
| Q08 | 09:10 | 09:14 | Chưa gọi | Chưa có | Đang chờ |
| Q09 | 09:20 | 09:25 | 09:35 | Thiếu không rõ lý do | Trạng thái khai đã bắt đầu; cần đối soát |
| Q10 | Thiếu | 09:32 | 09:40 | 09:45 | Trạng thái khai đã bắt đầu; chưa xác định kỳ đến |
| Q11 | 09:40 | 09:42 | 09:50 | 09:35 | Trạng thái khai đã bắt đầu; thời gian âm |
| Q12 | 09:50 | 09:54 | 10:00 | 10:05 | Đã bắt đầu; có hai lịch hẹn trùng, một lịch đã hủy |

Đối với Q12, kiểm tra xác nhận đây là một lần đến, một lượt khám và một công đoạn; hai lịch hẹn không tạo hai lượt chờ. Đối với Q03, thông điệp gửi lại không tạo thêm lần phục vụ. Không được suy rộng rằng mọi lịch hẹn giống nhau hoặc mọi lượt cùng người bệnh đều là trùng.

### 7.2. Tính toán cho bản báo cáo này

Các lượt tính được thời gian chờ đến phục vụ hợp lệ:

| Lượt | Phép tính | Chờ thực tế |
|---|---|---:|
| Q01 | 08:12 − 08:00 | 12 phút |
| Q02 | 08:30 − 08:10 | 20 phút |
| Q03 | 08:35 − 08:20 | 15 phút |
| Q04 | 09:00 − 08:30 | 30 phút |
| Q05 | 08:40 − 08:40 | 0 phút theo độ chính xác nguồn |
| Q06 | 10:20 − 08:50 | 90 phút |
| Q12 | 10:05 − 09:50 | 15 phút |

Q06 vẫn là 90 phút, không phải 5 phút sau lần gọi lại hoặc 80 phút sau trừ tạm vắng. Những con số kia trả lời câu hỏi khác với hợp đồng đo đang dùng.

```text
Danh sách đã sắp: 0, 12, 15, 15, 20, 30, 90
Số lượt hợp lệ: 7
Tổng thời gian: 182 phút
Trung bình: 182 / 7 = 26 phút
Trung vị: phần tử thứ 4 = 15 phút
P90, thứ hạng gần nhất: ceil(0,9 × 7) = 7 => 90 phút
```

Nếu dựng một bộ lọc giả lập `T = 30 phút`, có 6/7 lượt hợp lệ chờ không quá 30 phút, tương đương **85,71%**. Đây chỉ là giá trị minh họa để kiểm thử tử số và mẫu số, **không phải cam kết dịch vụ, tiêu chuẩn chất lượng, định mức nhân sự hay thời hạn an toàn lâm sàng**.

### 7.3. Đối chiếu toàn bộ mẫu số

| Nhóm loại trừ lẫn nhau trong kỳ đến | Số lượt | Xử lý |
|---|---:|---|
| Đã bắt đầu với cặp mốc hợp lệ | 7 | Dùng cho thống kê 26 phút ở trên |
| Bỏ về trước phục vụ | 1, Q07 | 25 phút trước khi rời; không có thời gian chờ đến phục vụ |
| Còn chờ tại 11:00 | 1, Q08 | Đã trôi qua 110 phút từ 09:10; chưa có kết quả chờ cuối cùng |
| Trạng thái đã bắt đầu nhưng cặp mốc lỗi/thiếu | 2, Q09 và Q11 | Không gán 0, không đưa vào trung bình |
| **Tổng có giờ đến hợp lệ thuộc kỳ** | **11** | **7 + 1 + 1 + 2 = 11** |

Ngoài nhóm đã xác định thuộc kỳ có **1 bản ghi Q10 chưa xác định được kỳ đến**. Không đưa Q10 vào mẫu số 11 bằng cách lấy 09:32 làm giờ đến; cũng không xóa Q10 khỏi báo cáo đối soát. “Chưa xác định kỳ” khác với “đã biết không thuộc kỳ”.

- Có kết quả chờ hợp lệ tại thời điểm chốt: `7/11 = 63,64%`.
- Trong 11 lượt thuộc kỳ, có 9 lượt mang trạng thái đã bắt đầu: 7 lượt hợp lệ, Q09 và Q11.
- Tỷ lệ đủ cặp mốc hợp lệ của nhóm khai đã bắt đầu thuộc kỳ: `7/9 = 77,78%`.
- Q10 được theo dõi riêng, không lẫn vào mẫu số 9 vì chưa xác định được kỳ đến.

Không viết “85,71% mọi người đến đều được phục vụ trong 30 phút”. Con số 85,71% chỉ mô tả **7 lượt đã bắt đầu có cặp mốc hợp lệ**. Bỏ về, còn chờ và lỗi dữ liệu có thể làm nhóm này khác toàn bộ lượt đến.

Thông điệp điều hành đúng hơn là: “Trong kỳ đến 08:00–trước 10:00, tại mốc chốt 11:00 có 7/11 lượt tính được khoảng chờ đến phục vụ; trung bình nhóm này là 26 phút. Một lượt vẫn chờ 110 phút, một lượt bỏ về và hai lượt cần đối soát mốc. Có thêm một bản ghi chưa xác định được kỳ đến.”

### 7.4. Bộ đầu ra bàn giao và tiêu chí nghiệm thu

Luồng đầu-cuối là: nhân viên ghi sự kiện → kiểm định khóa lượt, nguồn và cặp mốc → khử thông điệp gửi lại → phân nhóm tại mốc chốt → tính chỉ số → giám sát duyệt bản báo cáo và danh sách cần đối soát. Bản `SIM-WAIT-0604/v1` dùng hợp đồng `SIM-WAIT-ARRIVAL-START/v1`, kỳ đến `[2026-04-06T08:00:00+07:00, 2026-04-06T10:00:00+07:00)`, chốt `11:00`, trích xuất `11:05` cùng ngày.

| Đầu ra hoàn chỉnh | Giá trị phát hành |
|---|---|
| Tập tính chờ | Q01, Q02, Q03, Q04, Q05, Q06, Q12; 7 lượt; tổng 182 phút |
| Thống kê tập tính chờ | Trung bình 26 phút; trung vị 15 phút; P90 gần nhất 90 phút |
| Bộ lọc thử nghiệm không quá 30 phút | 6/7 = 85,71%; nhãn ghi rõ chỉ tính lượt đã bắt đầu hợp lệ |
| Bao phủ kết quả trong kỳ đến | 7/11 = 63,64%; không gọi đây là tỷ lệ dữ liệu đầy đủ |
| Đối soát nhóm khai đã bắt đầu trong kỳ | 7/9 = 77,78% có cặp mốc hợp lệ |
| Kết cục khác trong kỳ | Q07 rời sau 25 phút; Q08 đang chờ 110 phút; Q09 thiếu bắt đầu; Q11 cặp mốc âm |
| Chưa xác định kỳ | Q10; nhân viên tiếp nhận đối soát bằng chứng đến, không tự điền bằng giờ hoàn tất thủ tục |
| Kiểm soát phiên bản | Lưu bộ lọc, quy tắc, thời điểm trích xuất và người duyệt; sửa mốc chỉ tạo bản hiệu chỉnh có liên kết bản trước |

| Mã | Cho trước (Given) | Khi (When) | Kết quả phải đạt (Then) |
|---|---|---|---|
| AC01 | Q01 đủ mốc đến và bắt đầu | Tính theo hợp đồng | Chờ 12 phút, không phải 2 phút tính từ lần gọi |
| AC02 | Q03 gửi lại cùng `event_id` và cùng nội dung | Nạp lại thông điệp | Vẫn một lượt, 15 phút; tổng toàn tập vẫn 182 phút |
| AC03 | Q12 có hai lịch nhưng đã xác nhận một lần đến | Nối lịch với lượt để báo cáo | Vẫn một lượt chờ 15 phút, không nhân đôi theo dòng lịch |
| AC04 | Q08 còn chờ ở 11:00 | Chốt báo cáo | Hiện 110 phút đang chờ; không vào tập 7 lượt và không mang nhãn đã phục vụ |
| AC05 | Q09 thiếu bắt đầu, Q11 thời gian âm, Q10 thiếu đến | Kiểm định dữ liệu | Q09/Q11 nằm trong 11 lượt đến nhưng ngoài tập tính chờ; Q10 ở nhóm chưa xác định kỳ |
| AC06 | Mốc được sửa sau khi duyệt, có bằng chứng và đúng quyền | Phát hành hiệu chỉnh | Giữ dấu vết trước/sau và phiên bản; không đổi ngầm báo cáo cũ |

Nhánh ngoại lệ AC05 không dừng mọi thống kê cũng không bị bỏ qua: giám sát xem danh sách mã giả danh, giao Q09/Q11 cho người phụ trách nguồn mốc xác minh, giao Q10 cho tiếp nhận; khi chưa có bằng chứng vẫn giữ nguyên phân nhóm. Người phân tích chỉ nhận thông tin tối thiểu phục vụ đối soát, không được tự đọc hồ sơ hoặc kết quả đầy đủ.

### 7.5. Vì sao chọn các điểm thiết kế này?

1. **Khóa theo lượt–công đoạn thay vì lịch hoặc người bệnh:** Q03 và Q12 cho thấy một lượt có thể xuất hiện qua nhiều thông điệp/lịch. Khóa ổn định giữ đúng tổng lượt dù nguồn gửi lại hay hồ sơ được gộp có phê duyệt.
2. **Chia nhóm theo bằng chứng thay vì ép mọi dòng thành phút:** Q08 chưa có điểm kết thúc, Q09 thiếu dữ liệu còn Q10 chưa rõ kỳ. Tách ba ý nghĩa giúp giám sát không nhầm người đang chờ với người đã phục vụ tức thì hoặc với lịch chưa đến.
3. **Giữ cả mốc nghiệp vụ và mốc trích xuất:** báo cáo tái lập được khi sự kiện đến muộn; việc sửa sau duyệt có lý do và phiên bản thay vì làm biến mất sai lệch cũ.
4. **Đặt số lượt bên cạnh trung bình và ngưỡng thử:** 26 phút không đại diện đầy đủ cho Q08 đang chờ 110 phút. Cặp 7/11 và các nhóm loại trừ lẫn nhau làm rõ giới hạn diễn giải, không biến 30 phút thành định mức thực tế.

## 8. Xử lý ngoại lệ mà không làm đẹp số liệu

| Ngoại lệ | Quy tắc nghiệp vụ cần chốt | Kiểm chứng mong đợi |
|---|---|---|
| Không có bằng chứng đến | Không tạo `arrived_at` chỉ vì có lịch hoặc hóa đơn | Lịch vắng mặt không có khoảng chờ bằng 0 |
| Có đến nhưng thiếu hoàn tất tiếp nhận | Tách lỗi trung gian khỏi lỗi hai đầu đo | Có đủ đến và bắt đầu hợp lệ vẫn tính chỉ số chính |
| Gọi rồi không có người đáp | Chưa kết thúc chờ; ghi lần gọi và trạng thái tiếp theo | Nhiều lần gọi không sinh nhiều lượt hoàn tất |
| Người bệnh đến rồi rời | Ghi giờ rời và lý do nếu có; không gọi là vắng mặt chưa từng đến | Hiện ở nhóm bỏ về/hủy sau đến, không biến thành lịch no-show |
| Trạng thái đang phục vụ nhưng thiếu giờ bắt đầu | Đối soát bằng chứng; không lấy giờ đổi trạng thái hiện tại tùy tiện | Vẫn thấy lỗi dữ liệu và người xử lý |
| Bắt đầu trước giờ đến | Kiểm tra nhầm lượt, nhập sai ngày, múi giờ hoặc lệch đồng hồ | Không dùng trị tuyệt đối, không ép về 0 |
| Chờ rất dài nhưng dữ liệu đúng | Giữ trong thống kê, có cờ rà soát | Không xóa ngoại lệ chỉ vì vượt ngưỡng mong muốn |
| Thiếu múi giờ/độ chính xác không đủ | Đối chiếu nguồn; để chưa xác định khi không thể xác minh | Không suy ra mốc chính xác từ chuỗi giờ mơ hồ |
| Nguồn gửi muộn hoặc không đúng thứ tự | Sắp theo thời điểm nghiệp vụ có hiệu lực sau đối soát; lưu giờ nhận | Nhận sự kiện bắt đầu sau không làm đổi giờ đến gốc |
| Chuyển hàng đợi hoặc qua ngày | Giữ liên kết công đoạn và ngày giờ đầy đủ | Không mất thời gian trước chuyển, không đếm đôi |
| Sự kiện bắt đầu sau mốc chốt | Chưa tính là bắt đầu ở bản chốt cũ | Báo cáo cũ vẫn phản ánh đúng tại thời điểm đó |

Nếu toàn bộ lượt thiếu mốc bắt đầu vì một thiết bị ngừng gửi dữ liệu, không kết luận cơ sở không phục vụ ai hoặc phục vụ tức thì. Báo cáo phải thể hiện sự cố nguồn, phạm vi ảnh hưởng và mức dữ liệu có thể sử dụng.

## 9. Liên hệ với những nghiệp vụ y tế dễ làm sai khoảng chờ

### 9.1. Lịch hẹn trùng và gộp hồ sơ người bệnh

Một lịch hẹn trùng bị hủy không xóa lần đến thật. Ngược lại, hai người có thông tin gần giống không được tự gộp thành một lượt. Trước khi gộp hồ sơ nghi trùng, người có thẩm quyền kiểm tra và phê duyệt; hệ thống lưu mã cũ, mã đích, lý do, người thực hiện và thời điểm.

Việc gộp định danh người bệnh **không tự gộp các lượt khám hoặc lượt hàng đợi**. Các mốc gốc và liên kết nguồn vẫn được giữ để kiểm toán. Nếu thật sự có hai bản ghi hàng đợi cho cùng một lần đến, cần quyết định bản đại diện và liên kết bản trùng đã xác nhận; không xóa hàng loạt theo mã người bệnh sau gộp.

### 9.2. Hủy dịch vụ đã thu tiền

Tình huống độc lập, không cộng vào bộ Q01–Q12: một dịch vụ giả lập có giá 120.000 đồng, trong đó người bệnh dự kiến chịu 40.000 đồng và bên chi trả giả lập chịu 80.000 đồng. Cơ sở mới thu 40.000 đồng từ người bệnh; chưa nhận khoản nào từ bên chi trả. Dịch vụ bị hủy hợp lệ trước khi bắt đầu.

- Hàng đợi kết thúc bằng kết cục hủy trước phục vụ; không tự sinh mốc bắt đầu vì đã thu tiền.
- Nếu có giờ đến và giờ hủy, có thể báo thời gian trước hủy riêng.
- Theo quy tắc hoàn toàn bộ của tình huống, hoàn 40.000 đồng cho người bệnh; phần dự kiến 80.000 đồng chưa thu được hủy, không ghi thành khoản tiền hoàn đã chi.
- Trạng thái hoàn tiền và dấu vết tài chính độc lập với chất lượng mốc hàng đợi. Hoàn tiền thành công không chứng minh dữ liệu thời gian đã đúng.

Đây không phải quy định về quyền lợi bảo hiểm thực tế. BA phải phân biệt nghĩa vụ dự kiến, số đã thu, số đã hoàn và số còn phải thu của từng bên theo hợp đồng nghiệp vụ được xác nhận.

### 9.3. Điều chỉnh kết quả có lưu vết

Một kết quả trả lúc 10:40 và được điều chỉnh hợp lệ lúc 11:20 không làm mốc bắt đầu dịch vụ lúc 10:05 chuyển thành 11:20. Bản kết quả mới cần giữ liên kết với bản cũ và lý do điều chỉnh. Nếu phát sinh một lần phục vụ mới thật sự, ghi đối tượng/công đoạn mới có liên kết; không viết lại lịch sử lần trước để phản ánh việc sửa kết quả.

Các dấu vết tài chính, chỉ định, kết quả và hàng đợi có liên quan nhưng không phải cùng một đồng hồ. Thời gian chờ chính không được suy ra từ thời điểm phát hành hóa đơn, hoàn tiền hoặc công bố phiên bản kết quả mới.

## 10. Quyền ghi nhận, sửa sai và xem báo cáo

| Vai trò giả lập | Quyền cần thiết | Giới hạn |
|---|---|---|
| Nhân viên tiếp nhận | Xác nhận đến, hoàn tất thủ tục cho lượt được phân công | Không tùy ý sửa giờ bắt đầu của bàn khác |
| Nhân viên bàn phục vụ | Xác nhận bắt đầu thực tế của công đoạn được phân công | Không đặt lại giờ đến gốc để giảm thời gian chờ |
| Giám sát vận hành/người duyệt | Rà soát và phê duyệt sửa mốc theo phân quyền | Không xóa dấu vết cũ hoặc tự hợp thức hóa số âm |
| Nhân viên tài chính | Xem liên kết cần thiết để đối chiếu thu/hoàn | Không sửa mốc hàng đợi chỉ để khớp thời điểm thanh toán |
| Người phân tích | Xem dữ liệu tổng hợp hoặc mã giả danh đủ để truy vết được cấp quyền | Không mặc nhiên được đọc kết quả, chẩn đoán hay hồ sơ đầy đủ |

Sửa giờ cần có giá trị trước/sau, nguồn bằng chứng, người đề nghị, người duyệt khi quy trình yêu cầu, lý do, thời điểm sửa và các báo cáo bị ảnh hưởng. Bản tổng hợp công khai nội bộ theo vai trò không nên chứa tên người bệnh hoặc mã hồ sơ có thể đoán lại ngoài nhu cầu được phép.

Không thiết kế quyền cho phép một người vừa tùy ý đổi hai đầu đo vừa phát hành báo cáo không lưu vết. Mục tiêu là số liệu phản ánh việc đã xảy ra, không phải chỉ đạt một màu xanh trên màn hình.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Q02 được ghi chờ 0 vì bắt đầu đúng giờ hẹn | Lấy kế hoạch thay cho đến thực tế; giấu 20 phút đã chờ | Dùng 08:30 − 08:10 = 20; nếu cần, thêm chỉ số độ trễ so với hẹn với nhãn riêng |
| Q06 chỉ còn 5 phút sau khi gọi lại | Đặt lại đầu đo ở lần gọi cuối; làm mất lịch sử từ 08:50 | Giữ đến gốc, tính 90 phút; 5 phút chỉ mang nhãn “từ lần gọi cuối đến bắt đầu” |
| Q08 hoặc Q09 được điền bắt đầu bằng 11:00 để có đủ dòng tính | Nhầm chưa kết thúc với thiếu dữ liệu; trung bình trở thành hỗn hợp không có nghĩa | Q08 báo đang chờ 110 phút; Q09 báo lỗi thiếu mốc; không tự tạo sự kiện bắt đầu |
| Q11 được sửa bằng trị tuyệt đối thành 5 phút | Che sai thứ tự mốc; số sai trông như hợp lệ | Loại khỏi tập tính chờ, giữ trong kỳ đến và giao kiểm tra ngày, múi giờ, nguồn, khóa lượt; chỉ hiệu chỉnh khi có bằng chứng |
| Q03/Q12 bị đếm nhiều lần sau khi nối dữ liệu | Lẫn khóa thông điệp, lịch hẹn và lượt–công đoạn; làm lệch tổng và trọng số | Khử gửi lại theo nguồn + mã sự kiện; xác minh liên kết lịch trùng; tổng hợp đúng một dòng cho mỗi lượt–công đoạn |
| Báo “85,71% tất cả lượt đến chờ không quá 30 phút” | Đánh tráo mẫu số 7 với 11; bỏ qua bỏ về, đang chờ và lỗi | Ghi 6/7 trong nhóm hợp lệ, kèm 7/11 và từng nhóm còn lại; Q10 chưa xác định kỳ nằm riêng |
| Mốc nhập bù làm số cũ tự đổi mà không có phiên bản | Chỉ giữ giờ lưu mới hoặc ghi đè báo cáo; không tái lập được kết quả | Lưu cả xảy ra/ghi nhận, bằng chứng và người duyệt sửa; phát hành bản hiệu chỉnh liên kết bản trước |

## Bài thực hành

Năm bài dưới đây **độc lập**, không cộng dồn thay đổi giữa các bài. Bài 1, 3 và 4 dùng bản gốc Q01–Q12 ở mục 7; bài 2 và 5 dùng dữ kiện riêng. Mọi ngưỡng chỉ phục vụ kiểm thử, không phải định mức y tế.

### Bài 1: Hai màn hình cho hai con số

Một màn hình đo Q06 bằng lần gọi cuối 10:15 và mốc bắt đầu 10:20 nên hiện 5 phút. Màn hình khác hiện 90 phút. Hãy chỉ ra màn hình nào trả lời câu hỏi của bài và cách đổi nhãn nếu vẫn muốn giữ chỉ số còn lại. Nêu vì sao không tự trừ 10 phút tạm vắng.

### Bài 2: Qua ngày và một lượt chưa kết thúc

Bộ độc lập gồm R01 đến `2026-04-06T23:55:00+07:00`, bắt đầu `2026-04-07T00:10:00+07:00`; R02 đến `2026-04-06T23:50:00+07:00`, vẫn đang chờ. Hai lượt cùng phạm vi và đủ bằng chứng. Kỳ đến là `[2026-04-06T23:00:00+07:00, 2026-04-07T00:00:00+07:00)`, chốt `2026-04-07T00:30:00+07:00`, trích xuất `00:35` cùng ngày chốt; không có bản ghi khác. Hãy lập bảng kết quả từng lượt, tính trung bình chờ đã bắt đầu và tỷ lệ có kết quả chờ hợp lệ; xác định kỳ của R01.

### Bài 3: Sửa thiếu giờ bắt đầu

Sau khi báo cáo mục 7 đã phát hành, bằng chứng được người có thẩm quyền xác nhận Q09 thực sự bắt đầu lúc 10:00. Giữ nguyên kỳ đến, mốc chốt và mọi lượt khác. Hãy tính lại số lượt hợp lệ, trung bình, trung vị và tỷ lệ không quá ngưỡng giả lập 30 phút; nêu cách phát hành lại báo cáo. Đối chiếu cả tỷ lệ có kết quả trong kỳ và tỷ lệ đủ mốc của nhóm khai đã bắt đầu.

### Bài 4: Bắt đầu sau mốc chốt

Q08 thực sự bắt đầu lúc 11:10. Thông tin này được ghi nhận lúc 11:11. Không áp dụng thay đổi Q09 của bài 3. Hãy nêu Q08 xuất hiện như thế nào trong bản chốt 11:00 và trong bản chốt mới 11:15 nếu giữ nguyên kỳ đến [08:00, 10:00); bản mới được trích xuất lúc 11:20. Tính số lượt hợp lệ, tổng và trung bình của bản mới, rồi nêu vì sao không sửa bản cũ thành Q08 đã phục vụ.

### Bài 5: Thiết kế kiểm thử khi không có khoảng chờ hợp lệ

Dữ kiện độc lập ngày 06/04/2026, múi giờ +07:00: S01 chỉ có lịch hẹn 10:00, không có bằng chứng đến và không có lượt hàng đợi; S02 đến 10:05 nhưng sự kiện bắt đầu ghi 10:00, trạng thái khai đã bắt đầu; S03 đến 10:10, hủy trước phục vụ lúc 10:25. Mọi bản ghi đã có trong lần trích xuất 11:05; kỳ đến [10:00, 11:00), chốt 11:00, không có lượt khác. Theo hợp đồng của bài, hãy thiết kế một bảng đầu ra gồm tập lượt đến, tập tính chờ, lỗi, kết cục hủy, trung bình, tỷ lệ không quá ngưỡng thử 30 phút và tỷ lệ có kết quả chờ hợp lệ. Viết 3 tiêu chí Given–When–Then để ngăn gán 0 cho mốc thiếu/sai, suy giờ đến từ lịch, và sửa mốc không đúng quyền.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** 90 phút là khoảng từ đến thực tế đến bắt đầu phục vụ. Giá trị 5 phút có thể mang nhãn “từ lần gọi cuối đến bắt đầu”, chỉ có ý nghĩa khi lần gọi cuối được xác định đúng. Nó không thay thế thời gian chờ của lượt và không cho phép bỏ lịch sử các lần gọi trước. Không trừ tạm vắng vì hợp đồng hiện tại đo thời gian trôi qua nguyên trạng; 80 phút chỉ có thể là chỉ số khác theo một quy tắc điều chỉnh được phê duyệt riêng.

**Bài 2:** R01 có khoảng chờ cuối cùng 15 phút; R02 đang chờ 40 phút tại mốc chốt, chưa có khoảng chờ cuối cùng. Tập đến có 2 lượt, tập tính chờ có 1 lượt nên trung bình là 15/1 = 15 phút, tỷ lệ có kết quả là 1/2 = 50%. Không lấy (15 + 40)/2 vì 40 là quan sát chưa kết thúc. R01 thuộc kỳ đến ngày 06/04 dù bắt đầu ngày 07/04; phép trừ phải dùng đầy đủ ngày và múi giờ.

**Bài 3:** Q09 chờ 40 phút. Nhóm hợp lệ có 8 lượt, tổng 222 phút, trung bình 27,75 phút. Dãy sắp tăng là 0, 12, 15, 15, 20, 30, 40, 90; trung vị là 17,5 phút. Số không quá 30 phút vẫn là 6, tỷ lệ 6/8 = 75%. Mẫu số lượt đến vẫn là 11; mức có kết quả hợp lệ là 8/11 = 72,73%. Trong nhóm 9 lượt khai đã bắt đầu thuộc kỳ, 8/9 = 88,89% có cặp mốc hợp lệ. Q10 vẫn chưa xác định kỳ đến; Q11 vẫn lỗi. Phát hành phiên bản hiệu chỉnh với cùng mốc chốt nghiệp vụ, thời điểm trích xuất mới và lý do thay đổi; không ghi đè dấu vết phiên bản cũ vì cần tái lập được số đã phát hành.

**Bài 4:** Ở bản chốt 11:00, Q08 vẫn đang chờ và có thời gian đã trôi qua 110 phút. Bản chốt 11:15 có thể tính khoảng chờ cuối cùng của Q08 là 120 phút từ 09:10 đến 11:10, vì bản trích xuất 11:20 đã nhận sự kiện. Theo điều kiện bài 4 không sửa Q09: số hợp lệ tăng từ 7 lên 8, tổng 302 phút, trung bình 37,75 phút; mẫu số lượt đến vẫn là 11. Không đổi mốc bắt đầu về 11:00 và không sửa ngược bản chốt cũ thành đã được phục vụ lúc 11:00 vì sự kiện xảy ra sau mốc chốt đó.

**Bài 5:**

| Đầu ra | Kết quả và lý do |
|---|---|
| Tập đến | S02, S03: 2 lượt; S01 là lịch chưa có bằng chứng đến nên không tạo lượt chờ |
| Tập tính chờ | Rỗng; S02 có cặp mốc âm, S03 hủy trước phục vụ |
| Lỗi dữ liệu | S02 cần đối soát bằng chứng, ngày/giờ, nguồn và liên kết lượt; không dùng trị tuyệt đối |
| Hủy | S03: 15 phút trước hủy, không gọi là chờ đến phục vụ |
| Trung bình và tỷ lệ không quá 30 phút | “Không có lượt đủ điều kiện”; cả hai đều có mẫu số tập tính chờ bằng 0 |
| Tỷ lệ có kết quả chờ hợp lệ | 0/2 = 0%; khác với hai chỉ số không tính được ở dòng trên vì mẫu số lượt đến ở đây là 2 |

Ba tiêu chí mẫu: (1) **Given** S02 âm và S03 hủy chưa bắt đầu, **When** tính thống kê chờ hoàn tất, **Then** không sinh mốc bắt đầu hoặc khoảng 0 để lấp chỗ trống, tập hợp lệ vẫn rỗng. (2) **Given** S01 chỉ có lịch, **When** lọc lượt đến, **Then** không lấy giờ hẹn làm giờ đến và mẫu số vẫn 2. (3) **Given** người phân tích không có quyền sửa mốc, **When** yêu cầu đổi bắt đầu của S02, **Then** từ chối sửa dữ liệu, chuyển yêu cầu đối soát tới người có quyền; chỉ bản sửa đã xác minh/duyệt theo quy trình mới được dùng, có giá trị trước/sau và lý do. Các tiêu chí bảo vệ cả tính đúng của mẫu số lẫn quyền thay đổi lịch sử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa hồ sơ người bệnh không đủ làm khóa đếm khoảng chờ của công đoạn?
2. Một lượt đủ mốc đến và bắt đầu nhưng thiếu giờ gọi có nhất thiết bị loại khỏi chỉ số chính không?
3. Vì sao tỷ lệ có kết quả chờ hợp lệ tại mốc chốt không đồng nghĩa tỷ lệ dữ liệu đầy đủ?
4. Khi nào được đưa sự kiện nhập bù vào một báo cáo hiệu chỉnh giữ nguyên mốc chốt nghiệp vụ?
5. Gộp hồ sơ trùng có phê duyệt hoặc phát hành bản kết quả điều chỉnh có tự làm thay đổi khoảng chờ cũ không?
6. Có thể lấy trung bình cộng của thời gian chờ trung bình hai bàn khi số lượt hai bàn khác nhau không? Cần thêm thông tin gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không đủ vì cùng một người có thể có nhiều lượt khám và công đoạn. Phải nhận diện lượt–công đoạn theo hợp đồng đo; gộp định danh không có nghĩa gộp mọi lần đến.
2. Không nhất thiết. Chỉ số chính cần hai đầu đo hợp lệ của đúng công đoạn, không bắt buộc đủ mọi sự kiện trung gian; báo thiếu giờ gọi ở kiểm soát riêng thay vì làm sai mẫu số chính.
3. Lượt đang chờ có thể đủ dữ liệu đến hiện tại nhưng chưa có điểm kết thúc. Tỷ lệ bao phủ kết quả mô tả mức quan sát đã hoàn tất; kiểm soát thiếu mốc trong nhóm khai đã bắt đầu là chỉ số khác.
4. Khi thời điểm thực tế có hiệu lực không sau mốc chốt, đã được xác minh đúng lượt/công đoạn và dữ liệu có trong bản trích xuất mới. Phải công bố phiên bản hiệu chỉnh cùng lý do; sự kiện thực sự xảy ra sau chốt không được đưa ngược vào bản chốt đó.
5. Không tự thay đổi. Gộp hồ sơ giữ nguồn và liên kết, sửa kết quả giữ dòng phiên bản; chỉ một hiệu chỉnh mốc có bằng chứng đúng quyền mới thay số chờ, kèm dấu vết và bản báo cáo liên quan.
6. Không lấy trung bình không trọng số. Cần tổng thời gian và số lượt hợp lệ từng bàn, bảo đảm cùng quy tắc và không đếm trùng lượt; lấy tổng thời gian chia tổng lượt để mỗi lượt có trọng số đúng.

</details>

## Checklist trước khi xuất bản

- [ ] Hai đầu đo có định nghĩa, điểm đến và công đoạn cụ thể; không lẫn lịch hẹn với lần đến.
- [ ] Mốc đến, hoàn tất tiếp nhận, vào hàng đợi, gọi số và bắt đầu phục vụ được lưu/phân biệt thành các sự kiện riêng.
- [ ] Kỳ lấy lượt, múi giờ, mốc chốt nghiệp vụ, thời điểm trích xuất và phiên bản quy tắc xuất hiện trên đầu ra.
- [ ] Kiểm thử thời gian âm, thiếu mốc, gửi trùng, gọi lại, chuyển bàn, qua ngày và nhập bù cho ra đúng nhóm đã quy định.
- [ ] Từng chỉ số có tử số/mẫu số rõ ràng; trung bình của lượt đã bắt đầu đi cùng số lượt còn chờ, rời/hủy và lỗi dữ liệu.
- [ ] Bản sửa có nguồn bằng chứng và lưu vết; gộp hồ sơ, thu/hoàn tiền hoặc điều chỉnh kết quả không tự viết lại khoảng chờ.
- [ ] Ngưỡng thử nghiệm được ghi rõ không phải quy định chuyên môn, cam kết thực tế hay định mức lâm sàng.
- [ ] Bộ Q01–Q12 tái lập được 7 lượt hợp lệ, 182 phút, trung bình 26 phút, bao phủ 7/11 và Q10 chưa xác định kỳ riêng biệt.
- [ ] Trường hợp không có lượt hợp lệ hiển thị không tính được thay vì 0 phút; tỷ lệ có mẫu số khác 0 vẫn được tính đúng.
- [ ] Quyền ghi/sửa/duyệt và xem báo cáo được kiểm thử; đầu ra chỉ chứa mã giả danh và dữ liệu tối thiểu được cấp quyền.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của HL7, được dùng để đối chiếu khái niệm và kiểu dữ liệu. Công thức, dữ liệu mẫu, cách chọn kỳ, cách chia nhóm và ngưỡng giả lập trong bài là **hợp đồng đo minh họa của tình huống**, không phải một chỉ số thời gian chờ do FHIR quy định.

1. [HL7 FHIR R4: AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html) — phân biệt các trạng thái của lịch hẹn, gồm đã đến và hoàn tất thủ tục trước lượt.
2. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html) — phạm vi lượt thực tế, quan hệ với lịch hẹn và lịch sử trạng thái.
3. [HL7 FHIR R4: EncounterStatus](https://hl7.org/fhir/R4/codesystem-encounter-status.html) — phân biệt có mặt và đang diễn ra.
4. [HL7 FHIR R4: Data Types](https://hl7.org/fhir/R4/datatypes.html#primitive) — thời điểm, độ chính xác và múi giờ trong kiểu dữ liệu thời gian.
