# Chuyển trạng thái tiếp nhận, đang phục vụ, hoàn tất và hủy lượt

> **Trọng tâm bài học:** chuyển trạng thái lượt là xác nhận một sự kiện vận hành có bằng chứng, đúng quyền và đúng mốc thời gian. **Nguyên tắc cốt lõi:** hủy trước phục vụ phải khác kết thúc sớm sau khi đã phục vụ; hoàn tất lượt không thay thế việc đối soát tiền hoặc quản lý phiên bản kết quả.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt, yêu cầu dịch vụ, bản ghi thực hiện, kết quả và hồ sơ tài chính qua các mã liên kết.
- Thiết kế điều kiện, bằng chứng và quyền cho từng chuyển trạng thái `RECEIVED`, `IN_SERVICE`, `FINISHED`, `CANCELLED_PRE_START`.
- Xử lý yêu cầu kết thúc sớm, dữ liệu đến muộn và xung đột phiên bản mà không xóa phần đã phục vụ.
- Tính thời gian chờ, khoảng phục vụ, khoản phải hoàn và phần phải thu từng bên từ dữ kiện giả lập.
- Kiểm chứng luồng lịch trùng, hồ sơ nghi trùng, hủy dịch vụ đã thu và sửa kết quả sau khi lượt đã đóng bằng tiêu chí chấp nhận.

## 1. Phạm vi: trạng thái lượt là lời khẳng định có bằng chứng

Trong vận hành cơ sở y tế, một nút **Hoàn tất lượt** có thể đồng thời ảnh hưởng hàng chờ, danh sách công việc, báo cáo thời gian phục vụ và cách các bộ phận tìm lại hồ sơ. Vì vậy, BA không chỉ liệt kê bốn nhãn trạng thái. Cần xác định mỗi nhãn khẳng định điều gì đã xảy ra, ai có quyền xác nhận, mốc thời gian nào được dùng và phần việc nào vẫn còn mở.

Bài này thuộc phạm vi phân tích nghiệp vụ y tế: từ đặt lịch, tiếp nhận, quản lý lượt đến bàn giao dịch vụ, trả kết quả và đối chiếu viện phí. Không trình bày lại kỹ thuật BA cơ bản, không hướng dẫn phân loại chuyên môn, chẩn đoán hoặc điều trị. Mọi mã, người dùng, thời điểm, mức phí và quyền lợi dưới đây là **dữ liệu giả lập**, không phải quy định áp dụng cho một cơ sở hay chương trình bảo hiểm thực tế.

Hủy lượt không xóa phần đã phục vụ; hoàn tất lượt không đồng nghĩa tất toán; sửa kết quả không làm mất phiên bản đã phát hành. Các quyết định về trạng thái cần được kiểm tra trên những trục độc lập đó.

## 2. Đặt đúng ranh giới đối tượng trước khi dựng luồng

| Đối tượng | Câu hỏi nghiệp vụ | Mã giả lập | Không được suy diễn |
|---|---|---|---|
| Hồ sơ người bệnh | Các lần tương tác đang được liên kết với định danh nào? | `P-104` | Có hồ sơ không có nghĩa đã có lượt hôm nay |
| Lịch hẹn | Đã thống nhất khung giờ và nguồn lực nào? | `A-701` | Đến giờ hẹn không tự biến thành đã tiếp nhận |
| Lượt khám | Lần phục vụ thực tế này đang ở mốc nào? | `E-1204` | Một lượt không phải toàn bộ lịch sử của người bệnh |
| Chỉ định/yêu cầu dịch vụ | Dịch vụ nào được yêu cầu và còn hiệu lực không? | `SR-B` | Còn yêu cầu không chứng minh đã thực hiện |
| Bản ghi thực hiện | Đơn vị nào đã nhận, bắt đầu, hoàn thành hay dừng công việc? | `W-B` | Đã thu phí không chứng minh đã làm dịch vụ |
| Kết quả | Đã có phiên bản nào được xác nhận và phát hành? | `R-A/v1` | Hoàn tất lượt không làm mọi kết quả tự thành chính thức |
| Hồ sơ tài chính | Phí hợp lệ, phần từng bên chịu, tiền thực nhận và tiền phải hoàn là bao nhiêu? | `ACC-1204` | Hoàn tất phục vụ không đồng nghĩa hết công nợ |

Các đối tượng liên kết bằng mã ổn định. Đổi trạng thái một đối tượng không phải lệnh đổi đồng loạt các đối tượng khác. Nếu hệ thống phải tạo việc cho bộ phận khác, việc đó có trạng thái, người phụ trách và kết quả riêng.

FHIR R4 tách `Appointment` dùng cho việc lên lịch với `Encounter` dùng cho lượt thực tế; thời điểm có mặt không nhất thiết là thời điểm lượt bắt đầu. Đây là căn cứ để BA tránh dùng chung một trường cho lịch và lượt, không phải quy định rằng mọi cơ sở có cùng mốc tiếp nhận. [HL7 FHIR R4: Encounter, Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html).

## 3. Bộ trạng thái nội bộ và ý nghĩa được chốt cho bài

### 3.1. Bốn trạng thái chính

Quy ước của **cơ sở giả lập** là: tiếp nhận vẫn thuộc giai đoạn trước phục vụ; lượt bắt đầu phục vụ khi đơn vị có trách nhiệm xác nhận đã bắt đầu tương tác cung cấp dịch vụ cho người bệnh. Cơ sở khác có thể chọn ranh giới khác, nhưng phải công bố rõ và kiểm chứng được ranh giới đó.

| Trạng thái nội bộ | Khẳng định được phép đưa ra | Không khẳng định |
|---|---|---|
| `RECEIVED` — Đã tiếp nhận | Nhân viên đã xác minh bộ thông tin định danh theo quy trình và ghi nhận người bệnh vào hàng chờ của lượt xác định | Chưa khẳng định đã bắt đầu phục vụ, đã thu đủ tiền hay đã xác nhận quyền lợi bảo hiểm |
| `IN_SERVICE` — Đang phục vụ | Có bằng chứng bắt đầu phục vụ, có đơn vị chịu trách nhiệm và mốc bắt đầu thực tế | Không có nghĩa mọi dịch vụ con đều đang chạy hoặc mọi kết quả đã có |
| `FINISHED` — Hoàn tất lượt | Phần phục vụ của lượt đã kết thúc; công việc còn lại đã được xử lý hoặc bàn giao theo quy tắc đóng lượt | Không có nghĩa đã thanh toán đủ, đã nhận tiền bảo hiểm hay không thể sửa sai hồ sơ |
| `CANCELLED_PRE_START` — Hủy trước phục vụ | Lượt bị chấm dứt trước khi có hoạt động phục vụ thực tế; có lý do và xác nhận điều kiện hủy | Không xóa lịch sử tiếp nhận, phiếu thu hay yêu cầu hoàn tiền |

Trước `RECEIVED` có thể mới chỉ tồn tại lịch hẹn hoặc lượt dự kiến. Không bắt buộc tạo lượt cho mọi lịch. Khi mô hình có lượt dự kiến, cần đặc tả riêng bước tạo/tiếp nhận, thay vì coi lịch đã đặt là lượt đã đến.

### 3.2. Không nhập nhằng “hủy” với “kết thúc sớm”

Nếu đã có hoạt động phục vụ, cơ sở giả lập không cho chuyển sang `CANCELLED_PRE_START`. Người có trách nhiệm phải rà từng công việc con rồi kết thúc lượt với:

- `status = FINISHED`.
- `completionOutcome = EARLY_END`, khác `NORMAL`.
- Lý do kết thúc sớm, phần việc đã làm và phần chưa làm.
- Bàn giao, xử lý dịch vụ dở dang và tài chính tương ứng.

`FINISHED` ở đây xác nhận lượt đã kết thúc, không tuyên bố mọi dịch vụ dự kiến đều được cung cấp. Nếu chưa xác định phần đang làm đã dừng thế nào, lượt vẫn ở `IN_SERVICE` và xuất hiện trong danh sách cần xử lý; không được đổi trạng thái cho sạch hàng chờ.

Nếu phần mềm nhập sai một lượt không nên tồn tại, đó là luồng **đính chính bản ghi nhập sai**, không phải hủy một lượt hợp lệ. Luồng này cần thẩm quyền, bằng chứng, liên kết bản ghi thay thế và bảo toàn lịch sử. Không dùng nhãn nhập sai để che một lần phục vụ có thật.

### 3.3. Đối chiếu FHIR có kiểm soát phiên bản

Trong FHIR R4, `arrived` mô tả đã có mặt nhưng chưa gặp người phục vụ, `in-progress` mô tả lượt đã bắt đầu, `finished` là đã kết thúc, còn `cancelled` là kết thúc trước khi bắt đầu. `entered-in-error` là bản ghi không nên thuộc hồ sơ của người bệnh. [HL7 FHIR R4: EncounterStatus](https://hl7.org/fhir/R4/codesystem-encounter-status.html).

Vì vậy, **trong phạm vi mô hình giả lập này**, có thể xem xét ánh xạ `RECEIVED → arrived`, `IN_SERVICE → in-progress`, `FINISHED → finished`, `CANCELLED_PRE_START → cancelled`. Phải kiểm tra định nghĩa tiếp nhận thực tế và hồ sơ tích hợp trước khi phê duyệt ánh xạ; không ánh xạ chỉ dựa vào bản dịch nhãn. `EARLY_END` là kết quả kết thúc nội bộ, không phải mã trạng thái Encounter mới của FHIR R4. Bài không suy rộng bảng này sang phiên bản FHIR khác.

## 4. Máy trạng thái và điều kiện đóng lượt

```mermaid
flowchart TD
    A["Xác minh định danh và tiếp nhận"] --> R["RECEIVED"]
    R --> B{"Đủ quyền và bằng chứng bắt đầu?"}
    B -->|Có| S["IN_SERVICE"]
    B -->|Chưa đủ| R
    R --> C["Đề nghị hủy trước phục vụ"]
    C --> G{"Đủ xác nhận chưa phục vụ và xử lý nghĩa vụ liên quan?"}
    G -->|Có| X["CANCELLED_PRE_START"]
    G -->|Chưa đủ hoặc có xung đột| H["Giữ trạng thái hiện hành và rà soát bằng chứng"]
    S --> K["Rà dịch vụ, kết quả, lý do kết thúc và bàn giao"]
    K --> D{"Đạt cổng đóng và đúng quyền?"}
    D -->|Có| F["FINISHED với NORMAL hoặc EARLY_END"]
    D -->|Chưa đủ| S
```

Sơ đồ có bốn trạng thái chính; các nút xác minh, đề nghị và rà soát là bước công việc, không phải trạng thái lượt mới. Nhánh chưa đủ điều kiện giữ nguyên trạng thái hiện hành; nếu phát hiện hoạt động đã bắt đầu, phải xử lý xung đột theo bằng chứng, không mặc định trả về `RECEIVED`. Sơ đồ mô tả luồng nghiệp vụ thông thường, không phải cơ chế xóa rồi tạo lại lịch sử. Các trường hợp sửa mốc nhập sai, đổi người liên kết do sai định danh hoặc mở lại lượt cần luồng ngoại lệ được phê duyệt riêng. Bài này không cho phép người dùng tự mở lại bằng cách sửa trực tiếp `status`.

### 4.1. Cổng kiểm soát trước khi hoàn tất

Trước `IN_SERVICE → FINISHED`, người xác nhận phải rà danh sách công việc của lượt:

1. Mọi dịch vụ đã hoàn thành có xác nhận thực hiện và liên kết bằng chứng tương ứng.
2. Dịch vụ chưa bắt đầu nhưng không tiếp tục phải được hủy/thu hồi đúng quyền, có lý do và xử lý phí tương ứng.
3. Dịch vụ đang thực hiện không được biến thành đã hủy trước bắt đầu. Phải có kết luận phần đã làm, phần dừng, người xác nhận và cách bàn giao.
4. Kết quả chưa đến hạn trả chỉ được để mở sau khi đóng lượt nếu quy trình cơ sở cho phép, có mã công việc, bộ phận nhận, hạn xử lý và kênh trả kết quả. Nếu thiếu điều kiện này, chặn đóng lượt.
5. Khoản phải thu, phải hoàn hoặc quyền lợi còn chờ phải có hồ sơ theo dõi riêng. Không dùng trạng thái tài chính để giả lập trạng thái phục vụ.
6. Bộ phận nhận việc phải xác nhận bàn giao theo quy tắc đã thỏa thuận. Tạo một dòng “đã gửi” chưa đủ nếu chính sách yêu cầu xác nhận nhận việc.

Nếu một hệ thống con không cung cấp được trạng thái hiện tại, không kết luận “không có dịch vụ đang làm”. Ghi rõ **chưa đủ bằng chứng**, tạo việc kiểm tra và giữ yêu cầu đóng ở trạng thái chờ, thay vì thay đổi lượt dựa trên dữ liệu thiếu.

### 4.2. Cổng kiểm soát trước khi hủy lượt

Để hủy trước phục vụ, cần đồng thời có:

- Lượt đang `RECEIVED`, chưa có sự kiện bắt đầu có hiệu lực.
- Đối soát thấy không có hoạt động thực hiện nào đã bắt đầu, kể cả sự kiện mới đến từ hệ thống khác.
- Các hàng chờ, giữ chỗ và yêu cầu dịch vụ liên quan đã được rà theo phạm vi hủy được phê duyệt.
- Mỗi khoản đã thu được đánh giá riêng: không thu, không cần hoàn, chờ xác minh hoặc đã lập nghĩa vụ hoàn. **Đã thu tiền không đồng nghĩa đã phục vụ**, nhưng cũng không được vì chưa phục vụ mà xóa phiếu thu.
- Có lý do nghiệp vụ, người thực hiện đủ quyền và bản ghi sự kiện hủy.

Việc hủy có thể tạo nhiều yêu cầu xử lý liên quan, nhưng không được công bố “đã hủy toàn bộ” khi còn bộ phận chưa xác nhận dừng công việc. Yêu cầu hủy đang chờ là một hồ sơ công việc, chưa phải trạng thái cuối của lượt.

## 5. Ma trận bằng chứng, quyền và mốc thời gian

Ma trận sau là phương án kiểm soát cho ca học tập, cần được cơ sở thật thẩm định. Tên chức danh không tự tạo quyền: phạm vi cơ sở, đơn vị phụ trách, mục đích sử dụng và thời hạn phân quyền đều phải được kiểm tra.

| Chuyển/hoạt động | Bằng chứng tối thiểu | Vai trò đề xuất và giới hạn | Mốc phải lưu | Hành vi không được xảy ra |
|---|---|---|---|---|
| Chưa tiếp nhận → `RECEIVED` | Định danh đã kiểm tra; lịch liên quan nếu có; kết quả rà trùng; đơn vị tiếp nhận | Tiếp nhận trong cơ sở được giao; không tự hợp nhất hồ sơ nghi trùng | Giờ có mặt nếu thu thập; giờ tiếp nhận thực tế; giờ hệ thống ghi nhận | Tạo thêm lượt khi bấm lại; tự sửa lịch sử người bệnh |
| `RECEIVED → IN_SERVICE` | Xác nhận bắt đầu từ đơn vị phục vụ; người/đơn vị chịu trách nhiệm; phiên bản lượt hiện hành | Nhân sự có quyền bắt đầu tại đơn vị được phân công | Giờ bắt đầu thực tế và giờ ghi nhận | Dùng giờ thu tiền thay giờ bắt đầu; bắt đầu lượt đã hủy |
| `IN_SERVICE → FINISHED`, `NORMAL` | Danh sách dịch vụ đã rà; phần còn mở đủ điều kiện bàn giao; xác nhận đóng | Người có trách nhiệm kết thúc lượt; bộ phận nhận xác nhận việc còn lại | Giờ kết thúc thực tế; giờ xác nhận; hạn các việc bàn giao | Tự chuyển mọi dịch vụ thành hoàn thành; tự đánh dấu đã thu đủ |
| `IN_SERVICE → FINISHED`, `EARLY_END` | Lý do; phần đã thực hiện; quyết định từng dịch vụ dở dang; bàn giao cần thiết | Người được giao xử lý kết thúc sớm; bổ sung phê duyệt khi chính sách yêu cầu | Giờ chấm dứt phục vụ và mốc xử lý ngoại lệ | Chuyển toàn bộ sang chưa bắt đầu hoặc hoàn toàn chưa thực hiện |
| `RECEIVED → CANCELLED_PRE_START` | Đủ bằng chứng chưa phục vụ; lý do; phạm vi việc bị dừng; danh sách nghĩa vụ tiền | Tiếp nhận theo quyền hủy; trường hợp có tiền cần bộ phận tài chính tiếp nhận hồ sơ | Giờ quyết định hủy; giờ ghi nhận; mốc tạo nghĩa vụ hoàn nếu có | Hủy lan lượt khác cùng người bệnh; xóa chứng từ đã thu |
| Đề nghị sửa mốc hoặc trạng thái nhập sai | Sự kiện gốc; bằng chứng sửa; lý do; đề xuất cũ/mới | Người đề nghị và người phê duyệt có thẩm quyền theo chính sách | Mốc thực tế được sửa và mốc phê duyệt/ghi nhận sửa | Ghi đè không truy ra bản cũ; lùi giờ để giảm thời gian chờ |
| Xử lý hồ sơ nghi trùng | Kết quả xác minh định danh; phạm vi liên kết cần đổi; đánh giá ảnh hưởng | Quản trị định danh được phân quyền, có phê duyệt con người | Giờ đề nghị, phê duyệt và áp dụng liên kết | Lễ tân tự gộp theo tên/điện thoại; xóa hồ sơ nguồn |
| Hủy dịch vụ, hoàn tiền, điều chỉnh kết quả | Hồ sơ nghiệp vụ tương ứng, độc lập với quyền đóng lượt | Chủ quản dịch vụ; tài chính; người duyệt kết quả theo từng quyền riêng | Mốc của từng nghiệp vụ, không lấy giờ đóng lượt thay thế | Người đóng lượt mặc nhiên có tất cả quyền này |

Nhân viên thu ngân chỉ cần thấy dịch vụ, mã tính phí, phần người bệnh chịu, phần bên chi trả và bằng chứng phục vụ cần thiết cho đối soát; không mặc nhiên được đọc toàn bộ nội dung kết quả. Tiếp nhận cần định danh và lịch, không mặc nhiên có quyền điều chỉnh kết quả. Nhân sự bảo hiểm chỉ truy cập dữ liệu trong phạm vi hồ sơ quyền lợi được giao. Sau khi lượt kết thúc hoặc người dùng đổi đơn vị, quyền truy cập vẫn phải được đánh giá lại, không giữ vĩnh viễn chỉ vì từng tham gia lượt.

## 6. Mốc thực tế, mốc ghi nhận và chống chuyển trạng thái hai lần

### 6.1. Hai loại thời điểm phải tách

- **Thời điểm hiệu lực nghiệp vụ (`effectiveAt`)**: sự kiện thực sự diễn ra lúc nào.
- **Thời điểm ghi nhận (`recordedAt`)**: hệ thống tiếp nhận sự kiện lúc nào.

Ví dụ: đơn vị xác nhận bắt đầu lúc `08:20+07:00` nhưng nhập lúc `08:24+07:00`. Thời gian chờ phục vụ dùng mốc bắt đầu thực tế đã được xác nhận, không tự lấy `08:24`. Độ trễ nhập liệu là bốn phút và cần đo riêng. Người nhập không được tự lùi mốc nếu thiếu bằng chứng hoặc vượt thẩm quyền sửa.

Với ngày giả lập `2026-05-12`, tiếp nhận lúc `08:00`, bắt đầu `08:20`, kết thúc `09:10`, cùng múi giờ UTC+07:00:

- Thời gian chờ từ tiếp nhận đến bắt đầu: **20 phút**.
- Khoảng thời gian từ bắt đầu đến kết thúc: **50 phút**.
- Khoảng từ tiếp nhận đến kết thúc: **70 phút**.

Không gọi 50 phút là thời gian lao động trực tiếp của từng nhân sự: khoảng này có thể chứa chờ giữa các công việc. Lượt bị hủy trước bắt đầu không có thời lượng phục vụ bằng cách lấy giờ hủy trừ giờ tiếp nhận; đó là thời gian chờ trước hủy và phải báo cáo riêng.

### 6.2. Dữ liệu tối thiểu của sự kiện chuyển trạng thái

```text
transitionId, encounterId, patientReferenceAtEvent
fromStatus, toStatus, completionOutcome, reasonCode, reasonText
actorId, actorRole, organizationId, responsibleUnitId
requestedAt, effectiveAt, recordedAt
expectedRevision, acceptedRevision, correlationId, requestKey
evidenceReferences, approvalReference, openWorkReferences
```

Đây là mô hình dữ liệu nghiệp vụ gợi ý, không phải cấu trúc bắt buộc của FHIR. Những trường không áp dụng được để trống có kiểm soát, không bịa mốc. Liên kết bằng chứng cũng chịu giới hạn quyền xem và chính sách lưu giữ; nhật ký không nên sao chép cả nội dung nhạy cảm chỉ để chứng minh có chuyển trạng thái.

Các quy tắc cần diễn đạt thành tiêu chí chấp nhận:

- Bấm lại hoặc gửi lại cùng `requestKey` không tạo thêm lượt, thêm lần đóng hoặc thêm nghĩa vụ hoàn. Trả lại kết quả đã chấp nhận khi cùng nội dung; cùng khóa nhưng nội dung khác phải báo xung đột.
- Chỉ chấp nhận thay đổi dựa trên phiên bản hiện hành. Nếu hai người cùng đọc phiên bản 3 rồi một người bắt đầu và một người hủy, yêu cầu đến sau phải tải lại trạng thái, không được ghi đè phiên bản 4.
- Kiểm soát xung đột chỉ trong bản ghi lượt chưa đủ nếu đơn vị dịch vụ khởi động công việc ở hệ thống khác. Quy trình phải có cơ chế xác nhận/giữ quyền xử lý liên quan trước khi hủy và xử lý sự kiện đến muộn.
- Sự kiện bắt đầu đến muộn cho thấy hoạt động đã xảy ra trước quyết định hủy phải được chuyển rà soát xung đột. Không bỏ sự kiện để giữ báo cáo đẹp, không tự sửa lịch sử như chưa từng hủy.
- Khi sự kiện đã được chấp nhận, thông báo cho các hệ thống liên quan phải có mã theo dõi và trạng thái nhận. Lỗi thông báo tạo việc gửi lại/đối soát, không làm phát sinh một lượt mới.

Lịch sử trạng thái phục vụ tính thời gian và đối soát khác với nhật ký an ninh ghi việc ai truy cập hay thực hiện hành động. FHIR R4 có `statusHistory` trong Encounter; `AuditEvent` phục vụ ghi nhật ký an ninh và kiểm tra hành vi sử dụng. Hai nhu cầu không nên bị thay thế bằng một ô ghi chú tự do. [HL7 FHIR R4: Encounter, Status Management](https://hl7.org/fhir/R4/encounter.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 7. Không dùng trạng thái lượt thay trạng thái dịch vụ hoặc tiền

### 7.1. Các trục vận hành độc lập

| Trục | Ví dụ tại cùng một thời điểm | Lượt hoàn tất có thay đổi tự động không? |
|---|---|---|
| Lượt | `FINISHED / NORMAL` | Chính trạng thái đang được xác nhận |
| Yêu cầu dịch vụ B | Đã thu hồi do không tiếp tục | Không tạo bằng chứng đã thực hiện B |
| Thực hiện dịch vụ A | Đã hoàn thành | Giữ nguyên bằng chứng và đơn vị thực hiện |
| Kết quả A | Bản v1 đã phát hành; có thể phát sinh v2 điều chỉnh | Không khóa vĩnh viễn luồng điều chỉnh hợp lệ |
| Thanh toán của người bệnh | Đã thu; còn khoản hoàn chờ xử lý | Không tự chuyển khoản hoàn thành đã trả |
| Quyền lợi bên chi trả | Mới xác nhận phân bổ giả lập, chưa nhận tiền | Không coi phần dự kiến bên chi trả chịu là tiền đã thu |

FHIR phân biệt yêu cầu dịch vụ (`ServiceRequest`) với công việc thực hiện (`Task`) và tài liệu/sự kiện đầu ra. Sự tách biệt này hỗ trợ BA không đồng nhất “có chỉ định” với “đã làm”. Máy trạng thái thực hiện và cách triển khai tại cơ sở vẫn cần đặc tả riêng. [HL7 FHIR R4: ServiceRequest, Boundaries and Relationships](https://hl7.org/fhir/R4/servicerequest.html).

### 7.2. Hủy một dịch vụ không phải hủy lượt

Nếu dịch vụ A đã làm nhưng B chưa làm và bị hủy:

1. Giữ A và bằng chứng phục vụ của A.
2. Người có quyền xác nhận phạm vi hủy B, kiểm tra B chưa bắt đầu.
3. Loại B khỏi phần công việc phải tiếp tục, nhưng giữ yêu cầu và lịch sử hủy.
4. Tính điều chỉnh phí B theo dữ liệu giá/quyền lợi được phê duyệt cho tình huống.
5. Lập việc hoàn hoặc điều chỉnh công nợ tương ứng; giữ phiếu thu gốc và tham chiếu đối ứng.
6. Rà các công việc khác trước khi hoàn tất lượt. Không kéo cả lượt hoặc các dịch vụ độc lập vào trạng thái hủy.

Nếu B đã bắt đầu thì phải đánh giá phần đã thực hiện và cách dừng theo quy trình được người có thẩm quyền xác nhận. Bài không tự đặt tỷ lệ phí cho phần dở dang. Nếu thiếu chính sách này, BA ghi nhận câu hỏi cần chốt, không mặc định hoàn 100% hoặc thu 100%.

## 8. Sản phẩm mẫu: đóng lượt, hủy dịch vụ đã thu và điều chỉnh kết quả

### 8.1. Bối cảnh và dữ kiện độc lập

Cơ sở giả lập `CS-MO-PHONG` có hồ sơ `P-104`. Hai lịch do hai kênh tạo là `A-701` từ `08:00–08:20` và `A-702` từ `08:10–08:30`, cùng ngày `2026-05-12`, cùng loại nguồn lực. Hệ thống cảnh báo khoảng giao nhau; nhân viên xác minh đây là yêu cầu trùng của cùng một lần đến. Sau khi xác nhận với người bệnh trong tình huống giả lập, giữ `A-701`, hủy `A-702` với lý do trùng, rồi tạo/tiếp nhận đúng một lượt `E-1204`. Không hủy mọi lịch cùng ngày của `P-104`.

Một hồ sơ khác `P-901` được cảnh báo **nghi trùng** với `P-104`. Tiếp nhận không tự gộp; dùng định danh `P-104` đã xác minh cho lượt này và gửi hồ sơ rà soát cho quản trị định danh. Chỉ sau khi có đủ bằng chứng và phê duyệt con người mới áp dụng liên kết hợp nhất, giữ mã nguồn, người duyệt và dấu vết các tham chiếu cũ. Nếu chưa xác minh được người đúng, phải xử lý ngoại lệ định danh, không tùy chọn một hồ sơ để tiếp tục.

Ba dịch vụ hoàn toàn giả lập, đơn giá và phân bổ đã được chốt cho bài, đơn vị VND:

| Dịch vụ | Phí ban đầu | Người bệnh chịu | Bên bảo hiểm giả lập chịu | Tiền người bệnh đã thu và phân bổ |
|---|---:|---:|---:|---:|
| A (`SR-A`) | 300.000 | 100.000 | 200.000 | 100.000 |
| B (`SR-B`) | 500.000 | 200.000 | 300.000 | 200.000 |
| C (`SR-C`) | 200.000 | 200.000 | 0 | 200.000 |
| **Tổng** | **1.000.000** | **500.000** | **500.000** | **500.000** |

Giả định riêng của ca: B được hủy trước thực hiện, không phát sinh phí B; phải hoàn toàn bộ **phần người bệnh đã trả cho B là 200.000**, không hoàn 500.000 vì 300.000 còn lại chưa hề thu từ bảo hiểm. Bên bảo hiểm chưa thanh toán bất kỳ khoản nào và hồ sơ B chưa gửi đi. Đây là giả định số học của bài, không phải quy tắc quyền lợi thực tế.

### 8.2. Chuỗi sự kiện và bằng chứng

| Mốc UTC+07:00 | Sự kiện giả lập | Trạng thái/hồ sơ cần có | Kiểm soát quan trọng |
|---|---|---|---|
| 08:00 | Tiếp nhận `P-104` vào `E-1204` | Lượt `RECEIVED`; gắn `A-701` | Giữ bằng chứng xử lý `A-702`; lượt gắn định danh đã kiểm tra |
| 08:15 | Thu người bệnh 500.000, phân bổ theo bảng | Phiếu thu `RC-01`; lượt vẫn `RECEIVED` | Thu tiền không tự bắt đầu lượt |
| 08:20 | Đơn vị xác nhận bắt đầu phục vụ | `IN_SERVICE`; có đơn vị phụ trách | Giữ mốc thực tế dù nhập muộn |
| 08:30 | Xác nhận không tiếp tục B; bộ phận thực hiện chứng minh B chưa bắt đầu | Thu hồi/hủy B; điều chỉnh phí; nghĩa vụ hoàn `RF-01` 200.000 | Không hủy A, C hoặc cả lượt; loại 300.000 phần B khỏi hồ sơ bảo hiểm chưa gửi |
| 09:00 | A và C đã làm xong; kết quả A bản `R-A/v1` được người có quyền phát hành | Bằng chứng A, C; liên kết kết quả A | Không tạo kết quả giả cho B |
| 09:10 | Rà đủ cổng đóng, tài chính xác nhận nhận việc `RF-01` | Lượt `FINISHED / NORMAL`; hoàn tiền vẫn chờ | Giữ trách nhiệm và hạn hoàn theo thỏa thuận giả lập là trước 10:00 cùng ngày |
| 09:20 | Quản trị định danh hoàn tất xác minh, được phê duyệt hợp nhất liên kết `P-901` về hồ sơ chủ `P-104` | Hồ sơ quyết định và ánh xạ mã nguồn | Không xóa các lần tham chiếu cũ; không sinh thêm lượt từ việc hợp nhất |
| 09:30 | Tài chính xác nhận đã trả người bệnh 200.000 | Chứng từ hoàn liên kết `RF-01` và `RC-01` | Lượt vẫn hoàn tất; không ghi nhận một lần hoàn thứ hai khi nhận thông báo lặp |
| Ngày hôm sau, 10:00 | Phát hiện lỗi ghi chép cần điều chỉnh kết quả A; người có quyền duyệt bản `R-A/v2` | v2 liên kết v1, lý do, người duyệt, phạm vi phát hành lại và dấu vết thông báo | Không ghi đè v1; không tự mở lại lượt hoặc đổi A thành chưa làm |

Trước khi v2 được duyệt, bản v1 vẫn là phiên bản đã từng phát hành; hệ thống thể hiện đúng tình trạng rà soát theo quy trình, không âm thầm thay nội dung. Sau khi duyệt v2, màn hình thường dùng phải cho biết bản hiện hành và cảnh báo về bản được thay thế; quyền xem lại v1 được kiểm soát. Trong FHIR R4, `corrected` là điều chỉnh lỗi sau khi đã có bản `final`, khác với hủy báo cáo. Bài chỉ phân tích kiểm soát phiên bản và phát hành, không quyết định nội dung chuyên môn của điều chỉnh. [HL7 FHIR R4: DiagnosticReportStatus](https://hl7.org/fhir/R4/codesystem-diagnostic-report-status.html).

### 8.3. Đối soát số tiền sau khi hủy B

Phí hợp lệ còn A + C:

```text
Phí hợp lệ = 300.000 + 200.000 = 500.000 VND
Người bệnh chịu = 100.000 + 200.000 = 300.000 VND
Bảo hiểm giả lập chịu = 200.000 + 0 = 200.000 VND
Tổng phân bổ = 300.000 + 200.000 = 500.000 VND
```

Tại 09:10, lượt đã hoàn tất nhưng tài chính chưa kết thúc:

- Tiền thực thu của người bệnh: 500.000.
- Nghĩa vụ hoàn người bệnh đang mở: 200.000.
- Phần người bệnh phải chịu sau điều chỉnh: 300.000.
- Phải thu bảo hiểm: 200.000; đã nhận từ bảo hiểm: 0.
- Đối chiếu: phí hợp lệ 500.000 = tiền đã thu 500.000 − nghĩa vụ hoàn 200.000 + phải thu bảo hiểm 200.000.

Tại 09:30, sau chứng từ hoàn:

```text
Tiền người bệnh thực giữ ròng = 500.000 - 200.000 = 300.000 VND
Tiền bảo hiểm thực nhận = 0 VND
Khoản phải thu bảo hiểm còn lại = 200.000 VND
Phí hợp lệ 500.000 = tiền ròng 300.000 + phải thu 200.000
Nghĩa vụ hoàn người bệnh còn mở = 0 VND
```

Như vậy, **lượt hoàn tất, dịch vụ B đã hủy, tiền người bệnh đã hoàn, bảo hiểm vẫn còn phải thu** có thể đồng thời đúng. Khi hạch toán thực tế phải áp dụng quy định và hệ thống tài chính của cơ sở; các đẳng thức trên chỉ dùng để kiểm tra tình huống giả lập này.

### 8.4. Những điểm thiết kế ca này buộc phải có

- Cảnh báo lịch trùng không tự quyết định hủy, và xử lý lịch trùng không tự gộp hồ sơ người bệnh.
- Có màn hình/hồ sơ đóng lượt thể hiện riêng A đã làm, B hủy, C đã làm và `RF-01` đang mở.
- Quyền đóng lượt, hủy B, duyệt hoàn và duyệt bản kết quả v2 được kiểm tra độc lập.
- Liên kết ngược từ chứng từ hoàn đến khoản thu và dịch vụ B; không sửa tổng tiền đã thu để làm như chỉ từng thu 300.000.
- Bảng công việc sau hoàn tất vẫn theo dõi hoàn tiền, thu bảo hiểm, sửa kết quả và các thông báo phát hành lại.

Ba lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Tách `status` và `completionOutcome`:** giữ được bằng chứng lượt đã bắt đầu và đã kết thúc, đồng thời phân biệt phục vụ bình thường với kết thúc sớm. Nếu dùng một nhãn hủy chung, báo cáo sẽ bỏ mất hoạt động đã diễn ra.
2. **Đóng lượt theo cổng bàn giao, không theo số dư bằng không:** bộ phận phục vụ có thể kết thúc công việc trong khi tài chính tiếp tục hoàn và thu công nợ. Điều kiện có người nhận và hạn xử lý giúp việc còn mở không biến mất khỏi danh sách trách nhiệm.
3. **Giữ chứng từ gốc và chuỗi phiên bản:** hoàn 200.000 là một nghiệp vụ đối ứng với `RC-01`; v2 là điều chỉnh có phê duyệt của v1. Thiết kế này cho phép giải thích lại tình trạng ở từng mốc, thay vì chỉ biết số dư hoặc nội dung mới nhất.

### 8.5. Tiêu chí chấp nhận và nhánh ngoại lệ

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Gửi hai lần cùng yêu cầu tiếp nhận `A-701` | Chỉ có một lượt được chấp nhận; lần lặp trả lại mã `E-1204` |
| Thu đủ 500.000 lúc lượt chưa bắt đầu | Lượt vẫn `RECEIVED` cho đến khi có xác nhận bắt đầu đúng quyền |
| Đề nghị hủy cả lượt sau 08:20 | Không cho dùng luồng hủy trước phục vụ; yêu cầu rà phần đã làm, dùng kết thúc sớm nếu đủ điều kiện |
| B chưa bắt đầu nhưng đã phân bổ tiền | Hủy B đúng quyền, lập nghĩa vụ hoàn 200.000; A và C không đổi |
| B thực tế đã bắt đầu nhưng sự kiện chưa về | Chặn kết luận B chưa làm khi chưa đủ xác nhận; nếu phát hiện sau quyết định, mở hồ sơ xung đột và điều chỉnh có phê duyệt |
| B chưa được đơn vị thực hiện xác nhận dừng | Không tuyên bố đã hủy B chỉ vì người dùng gửi yêu cầu |
| Đóng lượt khi thiếu người nhận việc hoàn tiền | Chặn theo quy tắc giả lập, yêu cầu hoàn tất bàn giao; không đánh dấu hoàn tiền đã xong |
| Khoản 200.000 bảo hiểm vẫn chờ trả | Không chặn chỉ vì còn phải thu nếu cổng bàn giao tài chính đã đạt; giữ công nợ mở |
| Hồ sơ quyền lợi B đã được gửi ngoài hệ thống, khác giả định ban đầu | Cần luồng điều chỉnh/thu hồi hồ sơ chi trả và xác nhận nhận; không chỉ sửa số tiền trên màn hình nội bộ |
| Điều chỉnh `R-A/v1` sau khi lượt đóng | Cho người đủ quyền làm luồng phiên bản; không mở lại lượt chỉ để ghi đè kết quả |

### 8.6. Đầu ra bàn giao đã điền cho ca mẫu

Đây là phiếu đóng lượt tại **09:10 ngày 2026-05-12 UTC+07:00**, không phải biểu mẫu FHIR bắt buộc. Phiếu phải cho phép mở bằng chứng theo quyền, không sao chép toàn bộ nội dung kết quả vào màn hình thu ngân.

| Trường nghiệm thu | Giá trị đã xác nhận |
|---|---|
| Lượt và lịch giữ lại | `E-1204`, `A-701`; `A-702` hủy do trùng sau xác minh |
| Định danh tại thời điểm đóng | `P-104` đã xác minh; `P-901` còn trong quy trình rà soát, chưa áp dụng hợp nhất tại 09:10 |
| Trạng thái và bằng chứng | `FINISHED / NORMAL`; tiếp nhận 08:00, bắt đầu 08:20, kết thúc 09:10; xác nhận thực hiện A, C và hủy trước thực hiện B |
| Kết quả | `R-A/v1` đã phát hành lúc 09:00; không có kết quả B |
| Nghĩa vụ tài chính | Phí hợp lệ 500.000; người bệnh chịu 300.000, đã trả 500.000; bảo hiểm chịu 200.000 và chưa trả |
| Việc hoàn đã bàn giao | `RF-01` 200.000 tham chiếu `RC-01` và B; tài chính đã nhận, hạn trước 10:00; chưa ghi đã hoàn |
| Việc sau đóng | Theo dõi phải thu bảo hiểm 200.000; kết quả và định danh tiếp tục qua luồng có quyền riêng |

Lúc 09:30, chứng từ trả 200.000 đóng nghĩa vụ `RF-01`, không đổi mốc kết thúc lượt. Ngày hôm sau, hồ sơ điều chỉnh v2 bổ sung liên kết về v1 và lịch sử thông báo, không làm phiếu 09:10 trở thành bằng chứng rằng v2 đã tồn tại từ lúc đóng lượt.

## Lỗi thường gặp và cách sửa

| Yêu cầu hoặc thiết kế dễ sai | Hậu quả vận hành | Cách diễn đạt lại |
|---|---|---|
| “Đã thanh toán thì tự chuyển đang phục vụ” | Báo sai thời gian chờ; coi tiền là bằng chứng đã phục vụ | Chỉ sự kiện bắt đầu từ đơn vị có trách nhiệm mới đổi trạng thái lượt |
| “Hủy lượt là hủy hết các dòng liên quan” | Mất phần đã làm, hủy sai kết quả hoặc chứng từ | Rà từng đối tượng, từng trạng thái, từng quyền; không hủy lan |
| “Không đến thì hủy lượt” mà không kiểm tra tồn tại lượt | Trộn vắng hẹn với hủy sau tiếp nhận | Xử lý vắng hẹn ở lịch; chỉ xử lý lượt nếu lượt thực sự tồn tại và có căn cứ |
| “Một người chỉ được có một lượt mỗi ngày” | Chặn các lần phục vụ độc lập hợp lệ | Rà theo phạm vi loại lượt, khung giờ, nguồn lực và chính sách, không theo ngày đơn thuần |
| “Hoàn tất khi không thấy việc đang mở” | Đóng dựa trên dữ liệu hệ thống con bị trễ | Yêu cầu xác nhận mức đầy đủ và độ mới của bằng chứng, có nhánh chưa đủ dữ liệu |
| “Xóa lượt trùng cho sạch” | Đứt liên kết tiền, kết quả và lịch sử truy cập | Xác minh trùng thật, áp dụng đính chính có phê duyệt, giữ liên kết nguồn |
| “Sửa trực tiếp giờ bắt đầu” | Không phân biệt sửa nhập liệu với thực tế phục vụ | Lưu mốc cũ/mới, lý do, bằng chứng, người duyệt, giờ ghi nhận sửa |
| “Đóng lượt là cấm mọi cập nhật” | Không sửa được kết quả hoặc giải quyết hoàn tiền hợp lệ | Khóa luồng thường nhưng cho phép luồng điều chỉnh độc lập, có kiểm soát |
| “Hủy B 500.000 nên hoàn 500.000 cho người bệnh” | Hoàn vượt phần đã thu từ người bệnh | Tách phí dịch vụ, phần từng bên chịu, tiền từng bên đã trả và nghĩa vụ hoàn tương ứng |

## Bài thực hành

Các bài là những ca độc lập, toàn bộ dữ liệu đều giả lập. Không cộng các khoản tiền giữa các bài hoặc với ca `E-1204`.

### Bài 1. Xác định trạng thái và thời gian

Ngày `2026-06-03`, cùng UTC+07:00, lượt `E-TH-02` tiếp nhận 09:00, thu tiền 09:05. Đơn vị xác nhận bắt đầu thực tế 09:12, nhập sự kiện lúc 09:16; kết thúc thực tế 09:40, nhập lúc 09:43. Mọi bằng chứng, quyền và cổng đóng đều hợp lệ.

**Đầu ra:** bảng trạng thái tại 09:06 và 09:20; tính thời gian chờ, khoảng bắt đầu đến kết thúc và độ trễ ghi nhận từng sự kiện bắt đầu/kết thúc. Nêu vì sao 09:05 không phải mốc bắt đầu.

### Bài 2. Đề nghị hủy khi thiếu xác nhận

Lượt `E-TH-03` đang `RECEIVED`, phiên bản 5. Tiếp nhận có quyền đề nghị hủy trong cơ sở được giao. Người bệnh đã trả 180.000 VND. Hệ thống dịch vụ chỉ có ảnh trạng thái “chưa bắt đầu” từ 15 phút trước, kết nối hiện tại bị gián đoạn; chưa nhận được xác nhận mới của đơn vị thực hiện. Chưa xác định chính sách phí/hoàn cho ca này.

**Đầu ra:** viết ba quyết định về trạng thái lượt, công việc xác minh và xử lý tiền. Liệt kê tối thiểu bốn dữ liệu cần giữ để theo dõi đề nghị; không tự thêm giả định rằng dịch vụ chắc chắn chưa bắt đầu.

### Bài 3. Xung đột phiên bản khi hủy lượt

Dùng ca riêng sau, không cộng số tiền với ca `E-1204`:

- Lượt `E-TH-01` được tiếp nhận lúc `13:00`; tại mốc đó chưa xác nhận bắt đầu.
- Dịch vụ X có phí giả lập 240.000 VND, người bệnh chịu toàn bộ và đã trả đủ.
- Lúc `13:10`, tiếp nhận đề nghị hủy. Màn hình của họ đang ở phiên bản lượt 2.
- Lúc `13:09`, đơn vị phục vụ đã xác nhận bắt đầu và hệ thống lượt đã nhận sự kiện, nâng lên phiên bản 3.
- Người gửi yêu cầu hủy không có quyền quyết định phần phí của dịch vụ đã bắt đầu. Chưa có chính sách hoặc phê duyệt cho khoản hoàn trong nhánh này.

**Đầu ra:** đặc tả phản hồi yêu cầu hủy gồm điều kiện bị vi phạm, trạng thái cần hiển thị sau khi tải lại, việc cần giao tiếp, bằng chứng cần giữ và các hành vi tài chính không được tự động thực hiện.

### Bài 4. Hoàn tiền và đóng lượt là hai quyết định

Lượt `E-TH-04` có dịch vụ D phí 400.000 VND, người bệnh chịu 150.000 và bảo hiểm giả lập chịu 250.000; dịch vụ E phí 100.000, người bệnh chịu toàn bộ. Đã thu người bệnh 250.000, bảo hiểm chưa trả gì. D đã thực hiện; E được xác nhận hủy trước thực hiện, quy tắc riêng đã duyệt cho ca này là không thu phí E và hoàn toàn bộ phần người bệnh đã trả cho E. Mọi cổng khác đã đạt; tài chính đã nhận việc hoàn với hạn được xác nhận, nhưng chưa trả tiền.

**Đầu ra:** bảng phí hợp lệ, phần từng bên chịu, tiền đã thu, nghĩa vụ hoàn và phải thu trước/sau trả hoàn; quyết định có thể đóng lượt hay không. Viết một tiêu chí chấp nhận khi cùng thông báo hoàn được gửi lại hai lần.

### Bài 5. Thiết kế quyền và điều chỉnh sau đóng

Lượt `E-TH-05` đã `FINISHED / NORMAL`. Báo cáo `R-05/v1` đã phát hành. Thu ngân chỉ được truy cập dữ liệu tính phí, yêu cầu mở toàn bộ nội dung v1 và sửa trực tiếp thành v2 để “khớp phiếu thu”. Người duyệt kết quả được giao đúng phạm vi đã nhận hồ sơ đề nghị sửa lỗi ghi chép, nhưng chưa duyệt. Không có quyết định thay đổi phí hay mở lại lượt.

**Đầu ra:** ma trận cho phép/từ chối đối với xem nội dung, đề nghị sửa, duyệt và phát hành; danh sách tối thiểu năm dữ liệu lưu vết của bản điều chỉnh; ba tiêu chí chấp nhận cho trước duyệt, sau duyệt và yêu cầu mở lại lượt. Chỉ đặc tả quy trình hồ sơ, không đề xuất nội dung chuyên môn của báo cáo.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

**Bài 1.** Tại 09:06 là `RECEIVED`; tại 09:20 là `IN_SERVICE` vì sự kiện bắt đầu đã được ghi nhận lúc 09:16 và có hiệu lực từ 09:12. Chờ 12 phút, khoảng phục vụ 28 phút, trễ ghi nhận bắt đầu 4 phút và kết thúc 3 phút. Thu tiền 09:05 không chứng minh đã bắt đầu phục vụ. Không gọi 28 phút là tổng thời gian lao động của từng người.

**Bài 2.** Chưa chấp nhận chuyển sang `CANCELLED_PRE_START`; trạng thái cuối đã xác nhận vẫn là `RECEIVED` kèm cảnh báo đang xác minh. Tạo việc lấy xác nhận hiện tại từ đơn vị thực hiện, có người phụ trách và hạn kiểm tra, vì ảnh cũ không đủ chứng minh chưa có hoạt động. Giữ phiếu thu 180.000; chưa tự lập số tiền hoàn cuối cùng hoặc ghi đã hoàn khi thiếu căn cứ. Lưu mã lượt, phiên bản 5, người/quyền đề nghị, thời điểm đề nghị, lý do, mốc ảnh trạng thái cũ, lỗi kết nối và mã việc xác minh. Nếu xác minh thấy đã bắt đầu, chuyển xử lý theo bằng chứng và luồng kết thúc sớm, không dùng hủy trước phục vụ.

**Bài 3.** Yêu cầu hủy dựa trên phiên bản cũ phải bị từ chối/xác định xung đột, tải lại `IN_SERVICE` phiên bản 3. Không được ghi đè thành hủy trước phục vụ. Người có trách nhiệm cần rà phần đã thực hiện, phần dừng và điều kiện kết thúc sớm; quyền của tiếp nhận không thay quyền này. Giữ cả đề nghị hủy, sự kiện bắt đầu, mốc thực tế/ghi nhận, người thao tác và phiên bản. Không xóa phiếu thu, không tự hoàn 240.000 và không mặc định giữ toàn bộ khoản đó khi chưa có quyết định phù hợp. Cả xung đột phiên bản và bằng chứng bắt đầu đều chặn đường hủy đang yêu cầu.

**Bài 4.** Đơn vị VND:

| Chỉ tiêu | Trước trả hoàn | Sau trả hoàn |
|---|---:|---:|
| Phí hợp lệ chỉ còn D | 400.000 | 400.000 |
| Người bệnh chịu | 150.000 | 150.000 |
| Bảo hiểm giả lập chịu | 250.000 | 250.000 |
| Tổng tiền người bệnh đã nộp theo phiếu thu gốc | 250.000 | 250.000 |
| Tiền hoàn đã trả | 0 | 100.000 |
| Tiền thực giữ ròng từ người bệnh | 250.000 | 150.000 |
| Nghĩa vụ hoàn còn mở | 100.000 | 0 |
| Tiền bảo hiểm đã nhận | 0 | 0 |
| Phải thu bảo hiểm | 250.000 | 250.000 |

Trước trả hoàn: 400.000 = 250.000 − 100.000 + 250.000. Sau trả hoàn: 400.000 = 150.000 + 250.000. Có thể đóng lượt theo giả định mọi cổng và xác nhận nhận việc đều đạt, nhưng giữ việc hoàn mở. **Cho trước** một chứng từ hoàn đã chấp nhận cùng khóa và nội dung, **khi** thông báo được gửi lặp, **thì** trả lại kết quả đã ghi nhận, không tạo chứng từ hay lần chi thứ hai. Giữ phiếu thu gốc để truy vết, không sửa thành 150.000.

**Bài 5.** Ma trận tối thiểu:

| Hoạt động | Thu ngân trong dữ kiện đề bài | Người duyệt kết quả đúng phạm vi |
|---|---|---|
| Xem dữ liệu tính phí | Cho phép trong phạm vi đã giao | Không tự suy quyền từ quyền duyệt kết quả |
| Xem toàn bộ nội dung kết quả | Từ chối vì không có quyền này | Cho phép trong phạm vi hồ sơ được giao |
| Gửi thông tin nghi sai | Có thể chuyển đề nghị đến đầu mối được phép bằng dữ liệu tối thiểu; không coi đó là quyền sửa | Tiếp nhận, rà soát theo quy trình |
| Duyệt điều chỉnh | Từ chối | Cho phép nếu thỏa đầy đủ điều kiện phê duyệt |
| Phát hành lại | Từ chối | Chỉ thực hiện nếu có quyền phát hành riêng hoặc giao cho đầu mối có quyền đó |

Lưu mã báo cáo, v1/v2 và quan hệ thay thế, lý do sửa, người đề nghị/người duyệt, thời điểm đề nghị/duyệt/phát hành, phạm vi người nhận, trạng thái thông báo và nhật ký truy cập. **Trước duyệt:** vẫn thể hiện v1 từng được phát hành, v2 chưa được coi là bản chính thức. **Sau duyệt và phát hành hợp lệ:** bản hiện hành là v2, v1 được đánh dấu đã thay thế và chỉ xem lại theo quyền. **Khi yêu cầu mở lại lượt chỉ để sửa báo cáo:** từ chối đường tắt, dùng luồng điều chỉnh độc lập; trạng thái lượt không tự đổi và phí không tự đổi. Quyền duyệt không mặc nhiên bao gồm quyền tài chính hoặc quyền phát hành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch bị vắng hẹn chưa đủ để kết luận có lượt cần hủy?
2. `FINISHED / EARLY_END` khẳng định điều gì và không khẳng định điều gì về các dịch vụ đã dự kiến?
3. “Không có dữ liệu đang làm” khác “đã xác nhận không có công việc đang làm” ở điểm nào?
4. Vì sao phải giữ cả `effectiveAt` và `recordedAt` khi tính thời gian chờ?
5. Một khoản bảo hiểm dự kiến chịu có phải tiền cơ sở đã thu không? Điều gì xảy ra nếu coi hai giá trị đó là một?
6. Vì sao lịch sử trạng thái lượt và nhật ký truy cập không nên thay thế lẫn nhau?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Lịch là cam kết thời gian, lượt là bản ghi lần phục vụ theo ranh giới cơ sở. Có thể chưa hề tạo lượt, nên vắng hẹn được xử lý ở lịch; chỉ hủy lượt khi có đúng bản ghi và đủ điều kiện hủy.
2. Khẳng định lượt đã bắt đầu rồi kết thúc sớm, phần việc đã được rà và bàn giao đúng quy tắc. Không khẳng định mọi dịch vụ đều hoàn thành hoặc chưa từng được làm; cần xem từng bản ghi thực hiện.
3. Trường hợp đầu có thể do dữ liệu thiếu, trễ hoặc mất kết nối. Trường hợp sau có xác nhận đủ phạm vi và đủ mới từ các đầu mối chịu trách nhiệm, nên mới có thể dùng làm bằng chứng cho cổng đóng/hủy.
4. `effectiveAt` phản ánh mốc vận hành đã xác minh, `recordedAt` phản ánh lúc hệ thống nhận thông tin. Gộp chúng sẽ biến độ trễ nhập thành thời gian chờ, đồng thời che giấu chất lượng ghi nhận sự kiện.
5. Không. Phần chịu được xác nhận cho ca giả lập vẫn khác khoản đã thực nhận; coi là đã thu sẽ làm thiếu công nợ phải theo dõi và có thể hoàn vượt tiền từng bên đã trả.
6. Lịch sử trạng thái cho biết diễn tiến, hiệu lực và thời gian của lượt; nhật ký truy cập cho biết ai đã truy cập hoặc thao tác để phục vụ kiểm toán. Thay bằng một ô ghi chú sẽ thiếu cấu trúc và không kiểm tra được đầy đủ cả hai nhu cầu.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được mã hồ sơ, lịch, lượt, yêu cầu dịch vụ, thực hiện, kết quả và tài chính; không dùng chung trạng thái cho các đối tượng.
- [ ] Mỗi đường chuyển có bằng chứng, vai trò, phạm vi quyền và mốc thời gian tương ứng trong ma trận.
- [ ] Hủy trước phục vụ bị chặn khi đã có hoạt động hoặc chưa xác nhận đầy đủ tình trạng thực hiện.
- [ ] Kết thúc sớm dùng `FINISHED / EARLY_END`, giữ phần đã làm và quyết định đối với công việc dở dang.
- [ ] Cổng đóng kiểm tra người nhận, hạn và trạng thái bàn giao cho kết quả, hoàn tiền hoặc công nợ còn mở.
- [ ] Tách mốc thực tế/ghi nhận, có múi giờ, lý do và bằng chứng khi sửa mốc; không sửa lịch sử âm thầm.
- [ ] Kiểm thử yêu cầu lặp, khóa trùng khác nội dung, xung đột phiên bản và sự kiện bắt đầu đến muộn.
- [ ] Phí hợp lệ bằng tổng phần từng bên chịu; tiền đã nhận, tiền phải hoàn và phải thu được đối soát riêng.
- [ ] Lịch trùng được xác minh theo lần đến; hồ sơ nghi trùng chỉ hợp nhất sau phê duyệt con người, giữ ánh xạ nguồn.
- [ ] Kết quả điều chỉnh có chuỗi v1/v2, quyền duyệt/phát hành và thông báo; không mở lại lượt hoặc đổi phí tự động.
- [ ] Màn hình thu ngân, tiếp nhận và bảo hiểm chỉ lộ dữ liệu được phép; nhật ký không chép thừa nội dung nhạy cảm.
- [ ] Toàn bộ tình huống dùng dữ liệu giả lập, không suy quy tắc bảo hiểm thực tế hoặc hướng dẫn chẩn đoán/điều trị từ bài học.

## Tài liệu tham khảo

Các trang dưới đây là tài liệu chính thức đã đối chiếu để phân biệt đối tượng và thuật ngữ. Những ma trận quyền, cổng đóng lượt, luồng bàn giao và số tiền trong bài là **đề xuất thiết kế cho tình huống giả lập**, không phải yêu cầu bắt buộc được trích từ FHIR.

1. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): ranh giới lịch/lượt và lịch sử trạng thái.
2. [HL7 FHIR R4 — EncounterStatus](https://hl7.org/fhir/R4/codesystem-encounter-status.html): phân biệt đã đến, đang diễn ra, đã kết thúc, hủy trước bắt đầu và nhập sai.
3. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): phân biệt yêu cầu dịch vụ với theo dõi thực hiện và đầu ra.
4. [HL7 FHIR R4 — DiagnosticReportStatus](https://hl7.org/fhir/R4/codesystem-diagnostic-report-status.html): trạng thái bản báo cáo, bao gồm điều chỉnh sau phát hành chính thức.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): nhật ký an ninh, truy cập và thao tác cần kiểm toán.

Khi áp dụng ở cơ sở thật, BA cần chốt mốc bắt đầu/kết thúc theo từng loại lượt, người có thẩm quyền, chính sách bàn giao, quy tắc phí dở dang, điều kiện hoàn và phạm vi chia sẻ dữ liệu. Không lấy tên trạng thái hoặc ví dụ giả lập thay cho các quyết định nghiệp vụ đó.
