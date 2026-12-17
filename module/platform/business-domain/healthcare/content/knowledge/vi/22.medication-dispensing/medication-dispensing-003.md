# Đối chiếu đúng người nhận với hồ sơ và giấy ủy quyền nếu có

> **Trọng tâm bài học:** Biểu diễn chuỗi tham chiếu từ nhiệm vụ rà soát đến hồ sơ chuẩn, lượt khám, yêu cầu và người nhận dự kiến trong dữ liệu giả lập. **Nguyên tắc cốt lõi:** Chỉ kết luận metadata nhất quán trong đúng phạm vi và bộ phiên bản đang xét; trạng thái chấp nhận đầu vào, quan hệ với hồ sơ hay số tiền đã thu không tự thay thế các điều kiện còn lại.

> **Phạm vi bài học:** Phân tích dữ liệu và trạng thái hành chính trong quy trình cấp phát thuốc của một cơ sở y tế giả lập. “Đối chiếu” ở đây là đối chiếu **các tham chiếu nội bộ đã được cung cấp trong bộ dữ liệu học tập**, không phải xác minh một con người ngoài đời. “Giấy ủy quyền” chỉ được biểu diễn bằng bản ghi metadata giả lập và trạng thái xét duyệt đầu vào. Bài không đưa mẫu giấy, cách kiểm tra giấy tờ thật, cách nhận thuốc, tên thuốc, liều lượng, hướng dẫn chẩn đoán, điều trị hay tư vấn pháp lý.

## Mục tiêu học tập

1. Phân biệt chủ thể hồ sơ, người nhận dự kiến, người liên quan và nhân viên xử lý.
2. Lập chuỗi tham chiếu từ nhiệm vụ đến hồ sơ chuẩn và lượt khám bằng các mã nội bộ.
3. Phân loại trường hợp thiếu metadata, sai phạm vi hoặc đổi phiên bản vào trạng thái chờ có lý do.
4. Viết điều kiện nghiệm thu cho nhánh tự nhận, nhận thay và cập nhật đồng thời bằng dữ liệu giả lập.
5. Kiểm chứng rằng thay đổi trạng thái rà soát không tự đổi phân bổ chi trả hoặc cấp thêm quyền đọc hồ sơ.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một hồ sơ người bệnh có thể liên quan đến nhiều lịch hẹn, nhiều lượt khám và nhiều nhiệm vụ cấp phát. Người gắn với hồ sơ không nhất thiết trùng với người nhận được khai báo trong một nhiệm vụ hành chính. Ngược lại, một người liên quan đến hồ sơ chưa đương nhiên có phạm vi nhận thay cho mọi nhiệm vụ của hồ sơ đó.

Bài toán của BA là làm rõ hệ thống đang nối **đúng đối tượng, đúng nhiệm vụ, đúng phạm vi và đúng phiên bản dữ liệu** hay chưa. Không thể trả lời bằng một ô “đã kiểm tra” dùng chung cho cả hồ sơ.

Ví dụ trong dữ liệu học tập:

- Hồ sơ chuẩn `SIM-P-021` có hai lượt khám `SIM-E-041` và `SIM-E-042`.
- Nhiệm vụ `SIM-D-057` thuộc lượt `SIM-E-041`, không thuộc mọi hoạt động của `SIM-P-021`.
- Người liên quan `SIM-R-008` được chọn làm người nhận thay trong nhiệm vụ này.
- Bản ghi ủy quyền giả lập `SIM-A-014/v2` chỉ tham chiếu `SIM-D-057`.
- Một nhiệm vụ khác của cùng hồ sơ không được suy ra là nằm trong phạm vi của `SIM-A-014/v2`.

## 2. Không dùng một mã để thay thế mọi đối tượng

| Đối tượng | Câu hỏi mà đối tượng trả lời | Dữ liệu mô phỏng tối thiểu |
|---|---|---|
| Hồ sơ người bệnh | Các hoạt động được quy về hồ sơ nội bộ nào? | `patientRecordId`, `canonicalPatientRecordId`, phiên bản |
| Lịch hẹn | Một vị trí dự kiến trong lịch thuộc hồ sơ nào? | `appointmentId`, liên kết hồ sơ, trạng thái |
| Lượt khám | Hoạt động tiếp nhận thực tế thuộc lượt nào? | `encounterId`, liên kết hồ sơ, trạng thái |
| Chỉ định | Yêu cầu nghiệp vụ đầu nguồn nào được tham chiếu? | `requestId`, lượt khám, phiên bản, trạng thái |
| Kết quả | Bản ghi đầu ra nào có quan hệ với chỉ định? | `resultId`, `requestId`, phiên bản, quan hệ thay thế |
| Nhiệm vụ cấp phát | Công việc hành chính nào đang được rà soát? | `taskId`, `requestId`, hồ sơ, lượt khám, trạng thái |
| Người nhận dự kiến | Đối tượng nội bộ nào được khai báo cho nhiệm vụ? | `recipientRef`, loại `SELF` hoặc `DELEGATE` |
| Quan hệ với hồ sơ | Có bản ghi liên quan nào trong hệ thống mô phỏng? | `relatedPersonRef`, `patientRecordId`, trạng thái |
| Ủy quyền giả lập | Phạm vi nhận thay được mô hình hóa bằng bản ghi nào? | mã bản ghi, phiên bản, phạm vi, trạng thái xét duyệt |
| Quyết định đối chiếu | Lần rà soát đã dựa trên những dữ liệu nào? | mã quyết định, các phiên bản nguồn, kết quả, lý do |

**Các giới hạn cần giữ:**

- Mã lịch hẹn không thay thế mã lượt khám; đặt trùng lịch không tự sinh thêm một nhiệm vụ cấp phát.
- Mã lượt khám không thay thế mã chỉ định; nhiều chỉ định có thể cùng thuộc một lượt.
- Kết quả được điều chỉnh không phải là chỉ định mới, cũng không tự thay đổi người nhận dự kiến.
- Người thanh toán, người có quan hệ với hồ sơ và người nhận dự kiến là ba vai trò có thể khác nhau.
- Trạng thái “đang sử dụng” của bản ghi quan hệ không đồng nghĩa với “phạm vi nhận thay đã được duyệt”.

FHIR R4 mô tả `RelatedPerson` là người liên quan đến người bệnh và có tham chiếu tới `Patient`. Tài nguyên này giúp hiểu cách tách đối tượng liên quan khỏi chủ thể hồ sơ; không nên suy diễn từ sự tồn tại của bản ghi quan hệ sang quyền thực hiện một công việc cụ thể. Đây là kết luận thiết kế của tình huống học tập, không phải quy trình xác minh người nhận trong thực tế. Xem [HL7 FHIR R4 RelatedPerson](https://hl7.org/fhir/R4/relatedperson.html).

## 3. Metadata của “giấy ủy quyền nếu có”

### 3.1. Phân biệt các trạng thái đầu vào

Không dùng một giá trị rỗng để chứa mọi ý nghĩa:

| Tình huống | Giá trị mô phỏng | Cách hệ thống bài tập hiểu |
|---|---|---|
| Nhánh tự nhận, không áp dụng bản ghi nhận thay | `NOT_APPLICABLE` | Không yêu cầu tham chiếu ủy quyền trong nhánh này |
| Nhánh nhận thay, thiếu metadata | `MISSING` | Không đủ dữ liệu để kết luận nhất quán; chuyển chờ |
| Có bản ghi, đang chờ đầu vào xét duyệt | `PENDING_REVIEW` | Không coi là đã được chấp nhận |
| Có trạng thái chấp nhận trong bộ dữ liệu | `ACCEPTED_FIXTURE` | Tiếp tục kiểm tra quan hệ, phạm vi và phiên bản |
| Bản ghi bị rút lại hoặc thay thế | `REVOKED` / `SUPERSEDED` | Không sử dụng kết quả đối chiếu cũ cho lần đóng mới |

`ACCEPTED_FIXTURE` là một giá trị **được cấp sẵn trong bộ dữ liệu giả lập**. Nó không thể hiện rằng bài học đã xác minh giấy tờ, danh tính, chữ ký hoặc hiệu lực pháp lý ngoài đời.

### 3.2. Những trường thực sự cần cho bài toán tham chiếu

| Trường thiết kế nội bộ | Mục đích | Ví dụ giả lập |
|---|---|---|
| `authorizationRef` | Phân biệt bản ghi được tham chiếu | `SIM-A-014` |
| `authorizationVersion` | Biết phiên bản nào đã được dùng | `2` |
| `subjectRecordRef` | Liên kết tới hồ sơ chuẩn trong tình huống | `SIM-P-021` |
| `delegateRef` | Liên kết tới người nhận thay đã khai báo | `SIM-R-008` |
| `scopeTaskRef` | Giới hạn nhiệm vụ trong bài tập | `SIM-D-057` |
| `purposeCode` | Không lẫn phạm vi nhận thay với mục đích khác | `SIM_RECEIPT_REVIEW` |
| `reviewStatus` | Đầu vào xét duyệt của bộ dữ liệu | `ACCEPTED_FIXTURE` |
| `effectiveInFixture` | Điều kiện hiệu lực được cấp sẵn tại mốc mô phỏng | `true` |
| `sourceVersion` | Phát hiện dữ liệu nguồn đổi sau lúc tải | `2` |

Không lưu ảnh giấy tờ, số định danh thật, chữ ký, địa chỉ hay dữ liệu sinh trắc học để giải bài. Không thiết kế biểu mẫu có thể bị nhầm là giấy ủy quyền dùng được ngoài đời.

Trường `effectiveInFixture` chỉ là kết quả đầu vào của tình huống. BA cần mô tả cách hệ thống xử lý khi giá trị này đổi, không tự đặt tiêu chuẩn pháp lý để tính giá trị đó.

## 4. Quy tắc nhất quán cho mô hình học tập

Các quy tắc dưới đây là lựa chọn thiết kế của hệ thống mô phỏng, không phải bộ quy định áp dụng chung cho cơ sở y tế.

| Mã | Quy tắc | Khi không thỏa mãn |
|---|---|---|
| R01 | Nhiệm vụ phải tham chiếu đúng hồ sơ chuẩn và lượt khám của yêu cầu đầu nguồn | Chờ rà soát sai liên kết |
| R02 | Một nhiệm vụ đang rà soát chỉ có một người nhận dự kiến ở một phiên bản | Chờ xử lý xung đột |
| R03 | Nhánh `SELF` dùng tham chiếu chủ thể hồ sơ từ nguồn mô phỏng; không suy ra từ người thanh toán | Chờ làm rõ metadata |
| R04 | Nhánh `DELEGATE` có bản ghi ủy quyền giả lập được tham chiếu rõ ràng | Thiếu dữ liệu thì chờ |
| R05 | Hồ sơ, người nhận thay, nhiệm vụ và mục đích trong bản ghi phải cùng khớp với nhiệm vụ đang xét | Chờ rà soát phạm vi |
| R06 | Trạng thái xét duyệt và hiệu lực mô phỏng phải phù hợp tại lần đánh giá hiện tại | Không kế thừa kết quả cũ |
| R07 | Quyết định lưu các phiên bản nguồn đã đọc; nguồn thay đổi thì đánh giá lại trước khi đóng mô phỏng | Chặn đóng bằng phiên bản cũ |
| R08 | Hồ sơ nghi trùng chưa có kết quả hợp nhất được duyệt không được tự động gộp | Chờ bộ phận quản trị hồ sơ |
| R09 | Trạng thái tài chính được lưu độc lập với trạng thái đối chiếu người nhận | Không dùng “đã thu” làm bằng chứng thay thế |
| R10 | Nhiệm vụ đã hủy không được chuyển thành hoàn tất nhờ một kết quả đối chiếu trước đó | Giữ hủy và lưu lịch sử |
| R11 | Lần gửi lặp cùng mã yêu cầu không tạo thêm một lần đóng mô phỏng | Trả lại kết quả đã ghi |
| R12 | Điều chỉnh sau khi đã đóng được ghi thành sự kiện mới có liên kết bản cũ | Không xóa dấu vết ban đầu |

Cần viết rõ **chờ vì lý do gì**. `HOLD_SCOPE_MISMATCH`, `HOLD_SOURCE_CHANGED` và `HOLD_MISSING_METADATA` có cùng tác dụng chưa đóng, nhưng thuộc các hàng đợi xử lý khác nhau.

Không biến lỗi kết nối thành một kết luận thuận lợi. Nếu nguồn metadata chưa trả về trạng thái hiện tại, hệ thống chỉ biết “chưa xác định”, không biết “vẫn còn hiệu lực”.

## 5. Luồng trạng thái hành chính

Bài tập dùng một máy trạng thái riêng cho **rà soát metadata**. Không có bước cấp phát vật phẩm thực tế.

```mermaid
flowchart TD
    A["Nhận nhiệm vụ mô phỏng"] --> B["Đọc hồ sơ chuẩn và phiên bản nguồn"]
    B --> C{"Chuỗi tham chiếu nhất quán?"}
    C -- Không hoặc chưa rõ --> H["HOLD: chờ rà soát có lý do"]
    C -- Có --> D{"Loại người nhận dự kiến"}
    D -- SELF --> E["Đối chiếu tham chiếu chủ thể trong bộ dữ liệu"]
    D -- DELEGATE --> F["Đối chiếu metadata ủy quyền giả lập"]
    E --> G{"Đủ điều kiện dữ liệu?"}
    F --> G
    G -- Không --> H
    G -- Có --> I["METADATA_CONSISTENT"]
    I --> J{"Phiên bản nguồn còn khớp khi ghi?"}
    J -- Không --> H
    J -- Có --> K["CLOSED_SIMULATED và lưu quyết định"]
    H --> L["Nguồn có phiên bản mới được xử lý đúng vai trò"]
    L --> B
```

### Ý nghĩa của các trạng thái

- `REVIEW_PENDING`: đã có nhiệm vụ nhưng chưa kết luận về dữ liệu.
- `HOLD`: có vấn đề hoặc thiếu dữ kiện; bắt buộc kèm mã lý do và nơi xử lý.
- `METADATA_CONSISTENT`: dữ liệu đọc tại một thời điểm nhất quán theo quy tắc mô phỏng; đây là trạng thái trung gian.
- `CLOSED_SIMULATED`: đã ghi kết quả bài tập với bộ phiên bản nguồn nhất quán. Không mang ý nghĩa đã giao thuốc thật.
- `CANCELLED`: nhiệm vụ bị hủy theo sự kiện đầu nguồn; không chuyển ngược bằng cách sửa một ô kết quả.

Có thể tham khảo cách FHIR `Task` tách việc theo dõi một hoạt động và trạng thái của nó khỏi chi tiết thực hiện nghiệp vụ. Các trạng thái tiếng Anh trong bài là trạng thái nội bộ do bài tập định nghĩa, **không phải bảng mã Task.status của FHIR**. Xem [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html).

## 6. Một quyết định cần lưu được “đã dựa vào đâu”

Ví dụ hợp đồng dữ liệu sau chỉ mô tả đầu ra rà soát hành chính của bài tập, không phải tài nguyên FHIR hay API cấp phát:

```json
{
  "simulationOnly": true,
  "reviewId": "SIM-REV-057-02",
  "taskRef": "SIM-D-057",
  "taskVersion": 4,
  "canonicalPatientRecordRef": "SIM-P-021",
  "patientRecordVersion": 6,
  "encounterRef": "SIM-E-041",
  "requestRef": "SIM-Q-009",
  "requestVersion": 3,
  "recipient": {
    "mode": "DELEGATE",
    "recipientRef": "SIM-R-008",
    "relatedPersonVersion": 2
  },
  "authorization": {
    "ref": "SIM-A-014",
    "version": 2,
    "reviewStatus": "ACCEPTED_FIXTURE",
    "effectiveInFixture": true,
    "scopeTaskRef": "SIM-D-057"
  },
  "decision": "METADATA_CONSISTENT",
  "reasonCode": "SIM_REFERENCES_MATCH",
  "reviewerRole": "SIM_ADMIN_REVIEWER",
  "ruleSetVersion": "SIM-RULES-1",
  "correlationId": "SIM-CORR-057"
}
```

Một bản ghi chỉ có `decision: OK` không đủ để giải thích vì sao hệ thống kết luận như vậy. Tối thiểu phải truy ra nhiệm vụ, hồ sơ chuẩn, người nhận dự kiến, phiên bản nguồn và bộ quy tắc được dùng.

Không dùng `correlationId` thay cho khóa chống gửi lặp. Mã tương quan nối các sự kiện cùng luồng; khóa chống gửi lặp phân biệt một lệnh logic với những lần thử gửi lại của chính lệnh đó.

### Ghi nhận đồng thời

Giả sử màn hình đang giữ `SIM-A-014/v2`. Nguồn đã đổi sang `v3` trước lúc lưu. Nếu chỉ kiểm tra trên màn hình rồi ghi kết quả, hệ thống có thể đóng bằng dữ liệu đã cũ.

Yêu cầu thiết kế cần nêu:

1. Lệnh lưu mang theo phiên bản dự kiến của nhiệm vụ và các nguồn có ảnh hưởng.
2. Hệ thống chỉ ghi kết quả nếu bộ phiên bản liên quan vẫn phù hợp tại thời điểm cam kết.
3. Nếu có thay đổi, trả trạng thái xung đột và yêu cầu đọc lại; không tự phục hồi giá trị cũ.
4. Một lần ghi thành công tạo quyết định và sự kiện truy vết gắn với cùng mã tương quan.
5. Với nguồn nằm ở dịch vụ khác, cần xác định cơ chế bảo đảm tính nhất quán phù hợp; không giả định một lần đọc HTTP riêng lẻ tạo thành giao dịch nguyên tử xuyên hệ thống.

Đây là yêu cầu chống dùng dữ liệu lỗi thời. Nó không phải cách xác minh danh tính hoặc hiệu lực giấy tờ.

## 7. Sản phẩm mẫu: đúng tham chiếu nhưng sai phiên bản

### 7.1. Dữ kiện đầu vào

Toàn bộ mã và trạng thái sau đều do hệ thống học tập tạo ra:

| Dữ kiện | Giá trị |
|---|---|
| Hồ sơ chuẩn | `SIM-P-021/v6` |
| Hồ sơ cũ đã được hợp nhất sau phê duyệt mô phỏng | `SIM-P-119` chuyển tham chiếu về `SIM-P-021`, vẫn giữ lịch sử |
| Lượt khám của nhiệm vụ | `SIM-E-041`, thuộc `SIM-P-021` |
| Yêu cầu đầu nguồn | `SIM-Q-009/v3`, thuộc `SIM-E-041`, trạng thái mô phỏng đang hoạt động |
| Nhiệm vụ đang rà soát | `SIM-D-057/v4`, trạng thái `REVIEW_PENDING` |
| Người nhận dự kiến | `SIM-R-008`, nhánh `DELEGATE` |
| Metadata ủy quyền tại lúc tải | `SIM-A-014/v2`, đúng hồ sơ, đúng nhiệm vụ, `ACCEPTED_FIXTURE`, hiệu lực mô phỏng bằng `true` |
| Nhiệm vụ khác ngoài phạm vi bản ghi | `SIM-D-058`, cùng hồ sơ nhưng không thuộc `scopeTaskRef` |
| Tài chính | Nghĩa vụ người bệnh và bên chi trả khác được theo dõi ở sổ riêng; không phải đầu vào xác nhận người nhận |

Quyết định hợp nhất hồ sơ đã có sẵn trong dữ liệu. Bài này không tự thực hiện hay hướng dẫn xác minh điều kiện gộp hồ sơ.

### 7.2. Diễn biến

**Mốc T1:** Hệ thống đọc bộ dữ liệu và thấy các tham chiếu nhất quán. Kết quả tạm là `METADATA_CONSISTENT`; chưa đóng nhiệm vụ mô phỏng.

**Mốc T2:** Nguồn ủy quyền cập nhật `SIM-A-014/v3` sang `REVOKED`. Đây là sự kiện đầu vào của bài tập; không thay đổi lịch sử của `v2`.

**Mốc T3:** Một yêu cầu lưu vẫn mang phiên bản dự kiến `v2`. Hệ thống phát hiện xung đột, không đóng nhiệm vụ, tạo `HOLD_SOURCE_CHANGED` và ghi lại phiên bản đã đọc cùng phiên bản hiện tại.

**Mốc T4:** Sau khi đọc lại, hệ thống nhận trạng thái rút lại tại `v3`. Kết quả là `HOLD_AUTHORIZATION_STATE`, được chuyển đúng hàng đợi quản trị metadata. Không cho người rà soát tự sửa trạng thái nguồn để làm mất cảnh báo.

### 7.3. Kết quả chấp nhận được

- `SIM-D-057` chưa có `CLOSED_SIMULATED` từ lệnh dựa trên `v2`.
- Lịch sử có lần đọc `v2`, sự kiện nguồn chuyển `v3`, lần lưu xung đột và lý do chờ hiện tại.
- Không phát sinh nhiệm vụ mới chỉ vì nguồn được cập nhật.
- Không sửa người nhận của `SIM-D-058` theo bản ghi chỉ có phạm vi `SIM-D-057`.
- Sổ tài chính không tự hoàn tiền, thu thêm hoặc chuyển trách nhiệm chi trả do lỗi đối chiếu metadata.

**Nhánh thay thế độc lập:** Nếu không xảy ra T2, mọi nguồn vẫn đúng phiên bản và nhiệm vụ chưa bị hủy, một lần ghi có thể kết thúc ở `CLOSED_SIMULATED`. Gửi lại cùng lệnh logic trả lại quyết định đã có, không thêm lần đóng. Hai nhánh này không được cộng thành hai lần hoàn tất cho cùng nhiệm vụ.

### 7.4. Bộ điều kiện nghiệm thu đầu-cuối

Sản phẩm bàn giao của BA gồm bảng dữ kiện ở 7.1, chuỗi sự kiện T1–T4, hợp đồng dữ liệu ở mục 6 và các điều kiện dưới đây. `HOLD` là trạng thái nhiệm vụ, còn mã `HOLD_*` giải thích nguyên nhân; không cần tạo một trạng thái riêng cho từng lý do.

| Mã | Given (đầu vào) | When (sự kiện) | Then (đầu ra kiểm chứng được) |
|---|---|---|---|
| AC01 | Bộ dữ liệu 7.1 còn nguyên tại T1 | Rà soát các tham chiếu | Có kết luận trung gian `METADATA_CONSISTENT`, gắn `SIM-D-057/v4` và bộ phiên bản nguồn; chưa có lần đóng |
| AC02 | Đã đọc `SIM-A-014/v2`, nguồn thành `v3` tại T2 | Lưu với phiên bản dự kiến `v2` | Không có quyết định đóng mới; nhiệm vụ chuyển `HOLD`, lý do `HOLD_SOURCE_CHANGED`; lưu vết phiên bản đã đọc và phiên bản hiện tại |
| AC03 | Đọc lại được `v3` với đầu vào `REVOKED` | Đánh giá lại metadata | Nhiệm vụ vẫn `HOLD`, lý do hiện tại `HOLD_AUTHORIZATION_STATE`, chuyển hàng đợi quản trị metadata; giữ cả sự kiện xung đột trước đó |
| AC04 | Nhánh độc lập không có T2, mọi điều kiện còn khớp, nhiệm vụ chưa hủy | Lưu lần đầu bằng một khóa chống gửi lặp | Có đúng một quyết định `CLOSED_SIMULATED`, lưu bộ phiên bản, vai trò và mã tương quan; không có thao tác vật phẩm |
| AC05 | AC04 đã ghi thành công | Gửi lại cùng khóa và cùng nội dung lệnh | Trả quyết định đã có, tổng số lần đóng vẫn là một; nếu cùng khóa nhưng nội dung khác thì báo xung đột lệnh, không ghi đè |
| AC06 | Bất kỳ nhánh nào ở trên | Đối chiếu các đối tượng ngoài nhiệm vụ | `SIM-D-058` không đổi; phần người bệnh chịu, phần bên chi trả khác chịu và số tiền đã nhận/hoàn không tự thay đổi |

**Vì sao chọn thiết kế này?**

1. **Giới hạn theo nhiệm vụ:** `scopeTaskRef` ngăn một kết quả rà soát lan sang mọi công việc của cùng hồ sơ. Vì vậy `SIM-D-058` là đối chứng bắt buộc, không phải bản sao của `SIM-D-057`.
2. **Tách kết luận trung gian khỏi lần ghi cuối:** T1 chỉ mô tả ảnh chụp dữ liệu đã đọc; kiểm tra phiên bản tại lần ghi ngăn T3 dùng ảnh chụp lỗi thời. Với nguồn phân tán, cơ chế nhất quán phải được đặc tả như mục 6, không giả định kiểm tra trên màn hình là đủ.
3. **Giữ chuỗi quyết định và lý do:** T3 và T4 có lý do khác nhau, phục vụ hai bước xử lý khác nhau. Cập nhật lý do hiện tại không được xóa sự kiện đã có.
4. **Tách rà soát, quyền truy cập và tài chính:** Trạng thái metadata không cấp thêm quyền đọc, không tự tạo hoàn tiền và không chuyển nghĩa vụ giữa các bên. Mỗi luồng dùng nguồn thẩm quyền và sự kiện riêng.

## 8. Điểm nối với các luồng vận hành khác

| Luồng liên quan | Ảnh hưởng cần phân tích | Điều không được suy diễn |
|---|---|---|
| Đặt trùng lịch | Hai lịch hẹn có thể dẫn tới cảnh báo trùng trước khi xác định lượt khám | Hai lịch hẹn không đồng nghĩa hai lượt khám hay hai quyền nhận |
| Hồ sơ nghi trùng | Chuyển chờ quản trị hồ sơ nếu chưa có ánh xạ chuẩn được phê duyệt | Không gộp chỉ vì nhãn hiển thị tương tự |
| Hồ sơ đã hợp nhất | Dùng ánh xạ chuẩn đã được duyệt, giữ mã nguồn cũ và quyết định hợp nhất | Không xóa lịch sử để làm các tham chiếu “có vẻ khớp” |
| Dịch vụ đã thu tiền bị hủy | Hủy nhiệm vụ liên quan theo sự kiện đúng phạm vi; lập luồng đối chiếu hoàn tiền riêng | Tiền đã thu không làm nhiệm vụ hủy trở thành hợp lệ |
| Kết quả có phiên bản điều chỉnh | Giữ liên kết bản cũ, bản thay thế và phạm vi được truy cập | Không ghi đè kết quả, tự tạo yêu cầu hay tự đổi người nhận |
| Điều chỉnh người nhận dự kiến | Tạo phiên bản nhiệm vụ mới và làm mất hiệu lực kết luận trung gian cũ | Không sửa lặng lẽ người nhận trong một quyết định đã đóng |

Đối với tài chính, cần tách ít nhất ba chiều: nghĩa vụ phần người bệnh chịu, nghĩa vụ phần bên chi trả khác chịu và dòng tiền đã nhận/đã hoàn. Đó là thông tin đối chiếu của sổ tài chính, không phải bằng chứng cho quan hệ nhận thay. Quyết định metadata cũng không tự chuyển nghĩa vụ từ bên này sang bên kia.

Nếu nhiệm vụ đã `CLOSED_SIMULATED` rồi mới nhận sự kiện hủy hoặc sửa nguồn, phải ghi nhận sự kiện đến sau và mở công việc xử lý ngoại lệ. Không quay lui bằng cách xóa quyết định cũ. Phần xử lý vật phẩm và chuyên môn không thuộc bài học.

## 9. Vai trò, quyền truy cập và trách nhiệm xử lý

| Vai trò trong hệ thống giả lập | Được làm | Không được tự làm |
|---|---|---|
| Nhân viên rà soát hành chính | Xem dữ liệu tối thiểu của nhiệm vụ được giao, ghi kết quả rà soát | Sửa kết quả đầu nguồn xét duyệt ủy quyền |
| Bộ phận quản trị hồ sơ | Xử lý hàng đợi sai liên kết, cập nhật ánh xạ theo quyết định được duyệt | Tự chuyển nhiệm vụ thành hoàn tất thay bước rà soát |
| Vai trò quản trị metadata ủy quyền | Cung cấp phiên bản và trạng thái đầu vào trong mô hình | Xóa bản cũ để che lý do từng được sử dụng |
| Bộ phận tài chính | Xem trạng thái cần đối chiếu và phân bổ nghĩa vụ phù hợp nhiệm vụ | Xem toàn bộ dữ liệu hồ sơ hoặc dùng thanh toán để vượt trạng thái chờ |
| Người kiểm tra truy vết | Xem chuỗi sự kiện trong phạm vi được phân công | Chỉnh sửa quyết định và nhật ký đã phát sinh |
| Quản trị hệ thống | Quản lý quyền theo chức năng được giao | Mặc nhiên có quyền sửa mọi trạng thái nghiệp vụ |

Quyền nhận thay trong một nhiệm vụ không có nghĩa là quyền đọc toàn bộ hồ sơ, toàn bộ kết quả hoặc phần chi trả của các bên. Giao diện bài tập chỉ cần hiển thị mã mô phỏng, phạm vi nhiệm vụ, trạng thái và lý do liên quan; không cần nội dung chuyên môn của kết quả.

Cần ghi sự kiện khi truy cập, khi đối chiếu không thành công, khi thay đổi người nhận dự kiến và khi ghi quyết định. Nhật ký phải có vai trò/tài khoản nội bộ giả lập, thời điểm hệ thống, đối tượng bị tác động, kết quả và mã tương quan. Không nhét dữ liệu nhạy cảm vào thông báo lỗi hoặc văn bản tự do.

FHIR phân biệt `AuditEvent`, phục vụ ghi nhận sự kiện kiểm toán, với `Provenance`, ghi nhận hoạt động và tác nhân tạo ra hoặc sửa một phiên bản dữ liệu. Sự phân biệt này hữu ích khi thiết kế cả nhật ký truy cập lẫn nguồn gốc quyết định; không có nghĩa rằng chỉ tạo hai loại bản ghi là đã đáp ứng mọi yêu cầu thực tế. Xem [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) và [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html).

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Hậu quả trong mô hình | Cách diễn đạt yêu cầu tốt hơn |
|---|---|---|
| Chỉ lưu tên hiển thị người nhận | Không phân biệt hai đối tượng nội bộ có cùng nhãn | Lưu `recipientRef` ổn định cùng phiên bản nhiệm vụ, không dùng nhãn làm khóa |
| Gộp “người liên quan” với “người nhận đã được khai báo” | Mọi người liên quan có thể bị hiểu là cùng phạm vi | Tách quan hệ, `recipientRef` và `scopeTaskRef`; thử cùng hồ sơ nhưng khác nhiệm vụ phải chuyển chờ |
| Đặt mặc định mọi trạng thái trống là đạt | Thiếu dữ liệu bị che thành kết luận hợp lệ | Phân biệt `NOT_APPLICABLE`, `MISSING`, `PENDING_REVIEW`; nhánh nhận thay thiếu metadata phải có lý do chờ |
| Chỉ kiểm tra khi mở màn hình | Đóng bằng dữ liệu đã bị cập nhật | Mang phiên bản dự kiến vào lệnh ghi; thử nguồn `v2 → v3` phải chặn lệnh dùng `v2` |
| Cho nhân viên xử lý tự sửa đầu vào để hết cảnh báo | Mất phân tách vai trò và nguyên nhân chờ | Chuyển hàng đợi nguồn, từ chối quyền sửa không có và ghi sự kiện thay vì đổi `PENDING_REVIEW` thành được chấp nhận |
| Dùng “đã thu tiền” thay kiểm tra tham chiếu | Lẫn trách nhiệm tài chính với phạm vi nhận thay | Giữ hai trạng thái và hai nguồn thẩm quyền độc lập; ca đã thu nhưng sai phạm vi vẫn phải chờ |
| Thay mã hồ sơ bằng thao tác sửa trực tiếp toàn bộ lịch sử | Không biết quyết định cũ dùng hồ sơ nào | Giữ `SIM-P-119 → SIM-P-021` cùng phiên bản và quyết định hợp nhất được duyệt, không viết lại quyết định cũ |
| Xóa sự kiện thất bại vì cuối cùng đã xử lý xong | Không tái hiện được quá trình giải quyết | Bổ sung sự kiện kết quả mới có mã tương quan, giữ lần thất bại và lý do trước đó để tái hiện luồng |

## 10. Bộ tình huống kiểm thử hành chính

Mọi đầu vào là fixture nội bộ, không sử dụng dữ liệu người thật.

| Mã | Dữ kiện kiểm thử | Kết quả mong đợi |
|---|---|---|
| TC01 | Nhánh `SELF`, tham chiếu chủ thể khớp, không áp dụng nhận thay, nguồn giữ nguyên | Có thể đóng mô phỏng và lưu bộ phiên bản |
| TC02 | Nhánh `DELEGATE`, mọi tham chiếu khớp nhưng trạng thái là `PENDING_REVIEW` | Chờ xét đầu vào, chưa kết luận nhất quán |
| TC03 | Metadata được chấp nhận cho `SIM-D-057`, áp dụng vào `SIM-D-058` | `HOLD_SCOPE_MISMATCH` |
| TC04 | Bản ghi quan hệ đang hoạt động nhưng thiếu metadata ủy quyền nhận thay | `HOLD_MISSING_METADATA` |
| TC05 | Nguồn đổi phiên bản giữa lúc đọc và ghi | Không đóng bằng dữ liệu cũ; ghi xung đột |
| TC06 | Nhiệm vụ bị hủy dù đối chiếu trước đó nhất quán | Giữ hủy; không tạo hoàn tất mới |
| TC07 | Hồ sơ nghi trùng chưa có ánh xạ chuẩn được duyệt | Chờ quản trị hồ sơ, không tự gộp |
| TC08 | Gửi lặp một lệnh đã ghi thành công | Trả lại kết quả cũ, không nhân đôi quyết định đóng |
| TC09 | Nhân viên tài chính yêu cầu sửa trạng thái ủy quyền | Từ chối thao tác ngoài quyền và ghi sự kiện |
| TC10 | Kết quả đầu nguồn được thay bằng phiên bản điều chỉnh | Giữ quan hệ phiên bản; không tự đổi người nhận hay phần chi trả |

Khi nghiệm thu, không chỉ nhìn màu trạng thái trên màn hình. Cần đối chiếu số quyết định được ghi, các tham chiếu và phiên bản nguồn, lý do chờ, nơi tiếp nhận xử lý, lịch sử sự kiện và việc không có thay đổi ngoài phạm vi.

## Bài thực hành

Mỗi bài dưới đây là một fixture độc lập. Không nối mã hay cộng số tiền giữa các bài; mọi trạng thái nguồn đều được cấp sẵn, không yêu cầu người học xác minh người hoặc giấy tờ.

### Bài 1: Trùng lịch không phải trùng nhiệm vụ

Hai lịch hẹn `SIM-AP-061` và `SIM-AP-062` được đánh dấu nghi trùng. Bộ dữ liệu chỉ có một lượt khám `SIM-E-071`, một yêu cầu `SIM-Q-031` và một nhiệm vụ `SIM-D-094`.

**Đầu ra:** Vẽ chuỗi tham chiếu bằng danh sách hoặc sơ đồ ngắn, nêu số nhiệm vụ hiện có và quyết định có tạo thêm nhiệm vụ chỉ vì lịch thứ hai hay không. Chỉ ra luồng nào tiếp nhận cảnh báo lịch trùng.

### Bài 2: Cùng hồ sơ, khác phạm vi

`SIM-R-011` liên quan tới `SIM-P-033`. Metadata `SIM-A-022/v1` có trạng thái `ACCEPTED_FIXTURE`, hiệu lực mô phỏng bằng `true`, chỉ có phạm vi `SIM-D-090`. Nhân viên đang rà soát `SIM-D-091`, cũng thuộc `SIM-P-033`.

**Đầu ra:** Viết một dòng quyết định gồm trạng thái nhiệm vụ, mã lý do, nơi chuyển xử lý và ít nhất bốn trường nhật ký cần giữ. Giải thích vì sao bản ghi liên quan đến cùng hồ sơ vẫn chưa đủ.

### Bài 3: Nguồn chưa trả lời

`SIM-D-103/v2` đang `REVIEW_PENDING`, nhánh `DELEGATE`. Màn hình giữ bản đọc cũ `SIM-A-031/v1` với `ACCEPTED_FIXTURE`. Lần đọc nguồn hiện tại bị hết thời gian chờ; fixture không cho biết phiên bản hay trạng thái mới nhất. Các tham chiếu khác khớp, chưa có quyết định đóng.

**Đầu ra:** Nêu điều hệ thống biết và chưa biết; đề xuất một mã lý do chờ nội bộ và hàng đợi xử lý phù hợp. Viết hai điều kiện Given–When–Then để chứng minh không dùng bản lưu cũ làm kết luận hiện tại và không ghi nguồn thành `REVOKED` chỉ vì mất kết nối.

### Bài 4: Chuyển nhánh người nhận

Trong fixture riêng, `SIM-D-120/v3` đang `METADATA_CONSISTENT` theo nhánh `DELEGATE`. Nguồn cập nhật người nhận dự kiến thành nhánh `SELF`, làm phiên bản nhiệm vụ tăng lên `v4`. Lệnh đóng vẫn mang `v3`; chưa có lần đóng thành công.

**Đầu ra:** Mô tả điều kiện chặn, bộ dữ liệu phải đọc lại và cách giữ kết luận trung gian cũ. Viết ba bước đọc–đánh giá–ghi lại, không tự coi nhánh `SELF` mới là đã đạt.

### Bài 5: Hủy nhiệm vụ khi các luồng đang chạy

`SIM-D-135/v2` đang rà soát, bộ metadata nhất quán. Trước lần ghi cuối, sự kiện đầu nguồn đã đưa nhiệm vụ sang `CANCELLED/v3`. Sổ tài chính giả lập ghi tổng nghĩa vụ `300.000 đồng`, gồm người bệnh `120.000 đồng` và bên chi trả khác `180.000 đồng`; đã nhận của người bệnh `120.000 đồng`, chưa nhận của bên chi trả khác. Chưa có bút toán hoàn hay điều chỉnh nghĩa vụ. Người kiểm tra chỉ được xem nhiệm vụ được giao, không có quyền sửa sổ tài chính.

**Đầu ra:** Lập bảng gồm kết quả lệnh đóng dựa trên `v2`, sự kiện cần giữ, dữ liệu tài chính vẫn giữ nguyên tại thời điểm từ chối và công việc đối chiếu phải tách riêng. Thêm hai điều kiện nghiệm thu về quyền truy cập và không chuyển nghĩa vụ tự động. Không tính khoản hoàn được duyệt vì fixture chưa cung cấp quyết định đó.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Giữ hai mã lịch hẹn và cờ nghi trùng, sau đó thể hiện liên kết tới `SIM-E-071 → SIM-Q-031 → SIM-D-094` theo fixture. Chỉ có **một** nhiệm vụ; không sinh thêm từ số lịch hẹn vì lịch dự kiến không phải yêu cầu nghiệp vụ mới. Cảnh báo chuyển luồng điều phối lịch, không tự tạo lượt khám hoặc nhiệm vụ khác.
2. **Bài 2:** `SIM-D-091 → HOLD / HOLD_SCOPE_MISMATCH → hàng đợi quản trị metadata ủy quyền`. Nhật ký giữ nhiệm vụ đang xét, hồ sơ `SIM-P-033`, người nhận `SIM-R-011`, `SIM-A-022/v1`, phạm vi `SIM-D-090`, vai trò, mốc hệ thống và mã tương quan. Phạm vi được khai báo không chứa `SIM-D-091`, nên cùng hồ sơ không làm quyết định trở thành nhất quán.
3. **Bài 3:** Biết giá trị bản cũ `v1`, chưa biết trạng thái và phiên bản hiện tại. Có thể dùng `HOLD / HOLD_SOURCE_UNAVAILABLE`, chuyển hàng đợi lỗi tích hợp nguồn metadata, giữ dấu vết timeout và bản đã đọc. **GWT 1:** Given chỉ có bản cũ, When lần đọc hiện tại timeout, Then không tạo `CLOSED_SIMULATED` và không kết luận trạng thái hiện tại vẫn được chấp nhận. **GWT 2:** Given không có sự kiện thay đổi nguồn, When gặp timeout, Then không ghi `REVOKED` hay sửa dữ liệu nguồn. Mất kết nối là thiếu bằng chứng hiện tại, không phải bằng chứng nguồn đã rút lại.
4. **Bài 4:** Chặn lệnh mang `v3` bằng xung đột phiên bản, giữ `HOLD_SOURCE_CHANGED` trong lịch sử và không có quyết định đóng mới. **Đọc lại:** `SIM-D-120/v4`, người nhận dự kiến, tham chiếu chủ thể hồ sơ và các nguồn liên quan. **Đánh giá lại:** nhánh `SELF` dùng tham chiếu chủ thể; metadata nhận thay là `NOT_APPLICABLE` cho lần rà soát này, không sửa trạng thái nguồn và không kế thừa kết luận nhánh cũ. **Ghi lại:** chỉ khi các điều kiện hiện tại còn khớp tại lần cam kết; nếu không thì giữ chờ có lý do. Kết luận trung gian `v3` vẫn tồn tại, được đánh dấu đã bị thay thế bởi lần rà soát mới, không sửa thành kết quả của `v4`.
5. **Bài 5:** Bảng kết quả tối thiểu như sau:

   | Hạng mục | Kết quả gợi ý |
   |---|---|
   | Lệnh đóng dựa trên `v2` | Bị từ chối; giữ `CANCELLED/v3`, không có lần đóng mới; không đổi hủy thành `HOLD` |
   | Truy vết | Giữ kết luận trung gian, sự kiện hủy, phiên bản dự kiến/hiện tại, lần ghi bị từ chối, vai trò và mã tương quan |
   | Sổ tại thời điểm từ chối | Nghĩa vụ vẫn `300.000 = 120.000 + 180.000 đồng`; đã nhận `120.000 đồng`, đã hoàn `0`, còn chưa nhận theo sổ `180.000 đồng` |
   | Công việc riêng | Tạo yêu cầu đối chiếu hủy/điều chỉnh tài chính cho vai trò tài chính; chưa ghi kết quả hoàn hoặc phân bổ mới khi chưa có quyết định đầu vào |

   **GWT về quyền:** Given vai trò rà soát không có quyền sửa sổ, When gửi lệnh sửa phân bổ, Then từ chối và ghi sự kiện ngoài quyền. **GWT về nghĩa vụ:** Given sự kiện hủy nhiệm vụ, When xử lý sự kiện ở luồng rà soát, Then không chuyển `180.000 đồng` của bên chi trả khác sang người bệnh. Số dư trên là ảnh chụp sổ trước đối chiếu, không kết luận nghĩa vụ cuối cùng sau hủy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sự tồn tại của `RelatedPerson` không đủ để kết luận một nhiệm vụ nằm trong phạm vi nhận thay?
2. `METADATA_CONSISTENT` khác `CLOSED_SIMULATED` ở bằng chứng nào, và trạng thái sau có nói rằng đã giao vật phẩm không?
3. Nếu gộp `NOT_APPLICABLE`, `MISSING` và `PENDING_REVIEW` thành giá trị rỗng, hệ thống mất thông tin gì?
4. Hai sự kiện có cùng `correlationId` có luôn là hai lần gửi của cùng một lệnh không? Vì sao cần khóa chống gửi lặp riêng?
5. Nhật ký truy cập và nguồn gốc hình thành một phiên bản quyết định trả lời hai câu hỏi khác nhau nào?
6. Khi hồ sơ cũ được ánh xạ sang hồ sơ chuẩn theo quyết định đã duyệt, vì sao không sửa mọi mã trong lịch sử và mở quyền đọc toàn bộ hồ sơ cho người nhận dự kiến?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `RelatedPerson` biểu diễn đối tượng liên quan tới hồ sơ; phạm vi nhiệm vụ là một điều kiện riêng của mô hình. Phải đọc metadata được cấp sẵn và đối chiếu phạm vi, không suy ra quyền từ quan hệ.
2. Trạng thái thứ nhất mô tả kết luận trên bộ dữ liệu đã đọc; trạng thái thứ hai cần lần ghi cuối thỏa điều kiện phiên bản và lưu được quyết định. Cả hai chỉ thuộc rà soát hành chính giả lập, không xác nhận giao vật phẩm.
3. Mất khả năng phân biệt nhánh không cần metadata, nhánh thiếu đầu vào và nhánh đang chờ xét. Ba trường hợp có cách xử lý khác nhau nên một ô rỗng dễ biến thiếu dữ liệu thành kết quả đạt.
4. Không. Một mã tương quan có thể nối nhiều sự kiện và nhiều lệnh trong cùng luồng. Khóa chống gửi lặp xác định một lệnh logic với nội dung tương ứng; gửi lại lệnh đã thành công trả kết quả cũ, còn cùng khóa nhưng khác nội dung phải bị báo xung đột.
5. Nhật ký truy cập trả lời ai đã truy cập hoặc thực hiện thao tác gì, vào thời điểm nào, với kết quả gì. Nguồn gốc phiên bản trả lời quyết định được tạo/sửa từ những dữ liệu, phiên bản và tác nhân nào; cần cả hai để truy lại sự kiện và cơ sở của kết luận.
6. Sửa toàn bộ mã cũ sẽ che mất dữ kiện đã dùng trong quyết định trước; phải giữ ánh xạ cùng lịch sử. Hợp nhất tham chiếu cũng không mở rộng phạm vi công việc hoặc quyền đọc, nên chỉ hiển thị dữ liệu tối thiểu của nhiệm vụ được phân quyền.

</details>

## Checklist nghiệm thu

- [ ] Tách rõ mã hồ sơ, lịch hẹn, lượt khám, yêu cầu, kết quả và nhiệm vụ; không tự tạo nhiệm vụ từ lịch trùng.
- [ ] Mỗi kết luận xác định đúng một người nhận dự kiến và đúng phiên bản nhiệm vụ.
- [ ] Nhánh `SELF` và `DELEGATE` có điều kiện đầu vào riêng; phân biệt đủ ba trường hợp không áp dụng, thiếu và chờ xét.
- [ ] Dùng trạng thái xét duyệt/hiệu lực do fixture cấp sẵn; không thu thập giấy tờ thật hoặc tự xác định hiệu lực ngoài đời.
- [ ] Thử sai phạm vi, nguồn không phản hồi và nguồn đổi phiên bản; không trường hợp nào tự đóng bằng dữ liệu cũ.
- [ ] Thử hủy trước lần ghi cuối và sự kiện đến sau khi đã đóng; không ghi đè hoặc xóa quyết định cũ.
- [ ] Thử gửi lại cùng lệnh đã thành công và cùng khóa nhưng khác nội dung; không tạo thêm lần đóng hoặc sửa kết quả cũ.
- [ ] Nhật ký giữ phiên bản nguồn, phiên bản nhiệm vụ, vai trò, thời điểm hệ thống, kết quả, mã lý do và mã tương quan.
- [ ] Vai trò ngoài quyền bị từ chối và được ghi nhận; metadata nhận thay không cấp quyền xem toàn bộ hồ sơ/kết quả.
- [ ] Kiểm tra phần người bệnh chịu, bên chi trả khác chịu, số đã nhận/hoàn độc lập; lỗi metadata không tự chuyển nghĩa vụ hoặc hoàn tiền.
- [ ] Ánh xạ hồ sơ đã hợp nhất và quan hệ thay thế kết quả còn truy được; chỉ dùng dữ liệu giả lập, không có tên thuốc/liều hay quy trình xác minh giấy tờ thực tế.

## 11. Tóm tắt

Điểm cốt lõi không phải thêm một ô xác nhận, mà là biểu diễn đúng quan hệ giữa **hồ sơ chuẩn → lượt khám → yêu cầu → nhiệm vụ → người nhận dự kiến → phạm vi metadata ủy quyền nếu áp dụng**. Mỗi kết luận phải giải thích được nó dựa vào phiên bản nào, do vai trò nào ghi và vì sao kết quả vẫn phù hợp tại lần lưu.

## Tài liệu tham khảo

Các mô hình trạng thái, mã lý do và cấu trúc JSON trong bài là thiết kế minh họa riêng. Những tài liệu chính thức dưới đây cung cấp khái niệm tham khảo về biểu diễn quan hệ, nhiệm vụ và truy vết dữ liệu, không cung cấp quy trình xác minh người nhận hoặc căn cứ pháp lý:

1. [HL7 FHIR R4 RelatedPerson](https://hl7.org/fhir/R4/relatedperson.html): phân biệt đối tượng liên quan và hồ sơ người bệnh được tham chiếu.
2. [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html): tham khảo việc theo dõi nhiệm vụ và trạng thái công việc.
3. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo ghi nhận các sự kiện phục vụ kiểm toán và kiểm soát truy cập.
4. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo mô tả nguồn gốc hình thành, sửa đổi một phiên bản dữ liệu.
