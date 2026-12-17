# Liên kết đơn với người bệnh, lượt khám và người có thẩm quyền kê

> **Trọng tâm:** phân tích tính toàn vẹn của liên kết hành chính quanh một hồ sơ đơn đã được hệ thống nguồn cung cấp. **Nguyên tắc cốt lõi:** chỉ chấp nhận bộ tham chiếu nhất quán theo đúng phiên bản và kết quả xác nhận từ nguồn có trách nhiệm; thiếu hoặc mâu thuẫn thì giữ ngoại lệ, không đoán lượt khám hay thay người chịu trách nhiệm.

Bài học không hướng dẫn lập, ký, kê, cấp phát hoặc sử dụng thuốc; không đánh giá nội dung chuyên môn hay xác định thẩm quyền theo pháp luật. Mọi mã, tổ chức, thời điểm và số tiền dưới đây đều là dữ liệu giả lập.

## Mục tiêu học tập

- Phân biệt ít nhất sáu đối tượng: hồ sơ người bệnh, lịch hẹn, lượt khám, hồ sơ đơn, chỉ định dịch vụ và kết quả.
- Đặc tả bộ khóa liên kết có nguồn dữ liệu, phiên bản và phạm vi tổ chức rõ ràng.
- Phân loại các trường hợp khớp, mâu thuẫn, thiếu bằng chứng và xung đột phiên bản bằng mã lý do cụ thể.
- Tách người thao tác hệ thống khỏi người chịu trách nhiệm được cung cấp trong hồ sơ nguồn.
- Kiểm chứng lịch sử điều chỉnh liên kết mà không ghi đè dữ kiện nguồn, tự gộp hồ sơ hoặc tự thay đổi nghĩa vụ thanh toán.

## 1. Bối cảnh và đầu ra nghiệp vụ

Trong phân hệ Đơn thuốc, một tài liệu có thể hiển thị đúng tên người bệnh nhưng vẫn gắn nhầm lượt khám, nhận nhầm người nhập liệu là người chịu trách nhiệm, hoặc sử dụng vai trò thuộc cơ sở khác. Những lỗi này làm sai lịch sử hồ sơ, phân quyền và đối soát dù nội dung tài liệu không bị thay đổi.

Người phân tích nghiệp vụ cần trả lời được bốn câu hỏi:

1. Hồ sơ đơn này thuộc đúng định danh người bệnh nào, kể cả khi có hồ sơ trùng đã được xử lý?
2. Đơn gắn với lượt khám cụ thể nào, thay vì chỉ gắn với một lịch hẹn hoặc một ngày?
3. Ai là người chịu trách nhiệm được nguồn có thẩm quyền xác nhận, và ai chỉ nhập hoặc chuyển dữ liệu?
4. Có thể tái dựng các câu trả lời trên theo đúng phiên bản tại thời điểm ghi nhận hay không?

Các kỹ thuật BA nền tảng đã được học ở BUSINESS_ANALYSIS. Ở đây chỉ áp dụng chúng vào dữ liệu và ranh giới trách nhiệm đặc thù của vận hành cơ sở y tế.

## 2. Phân biệt các đối tượng trước khi nối dữ liệu

| Đối tượng | Vai trò trong bài | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh vận hành của một người trong miền dữ liệu xác định | Trùng tên hoặc số điện thoại chưa chứng minh là cùng người |
| Lịch hẹn | Dự kiến thời gian, cơ sở và nguồn lực | Có lịch hẹn chưa chứng minh đã phát sinh lượt khám |
| Lượt khám | Ngữ cảnh nghiệp vụ cụ thể gắn với người bệnh và cơ sở | Cùng ngày không có nghĩa là cùng lượt |
| Hồ sơ đơn | Tài liệu/nhóm hồ sơ từ nguồn, có định danh và phiên bản | Có tài liệu chưa chứng minh liên kết đã được chấp nhận |
| Chỉ định dịch vụ | Một yêu cầu dịch vụ được quản lý độc lập | Không phải mã định danh thay thế cho đơn hoặc lượt khám |
| Kết quả | Đầu ra của một dịch vụ, có thể có phiên bản điều chỉnh | Có kết quả không tự tạo hoặc thay đổi đơn |
| Cá nhân chịu trách nhiệm | Danh tính được nguồn nghiệp vụ cung cấp | Tài khoản đang đăng nhập không mặc nhiên là người này |
| Vai trò tại tổ chức | Ngữ cảnh cá nhân, vai trò và tổ chức được tham chiếu | Tên chức danh hoặc vai trò tại cơ sở A không tự áp dụng tại cơ sở B |
| Bằng chứng xác nhận thẩm quyền | Kết quả đầu vào từ bên quản trị có trách nhiệm | Phân hệ liên kết không tự cấp quyền, diễn giải ủy quyền hay kết luận pháp lý |

Một người có thể có nhiều lịch hẹn và nhiều lượt khám. Một lượt có thể liên quan nhiều hồ sơ đơn. Số lượng và ý nghĩa của các tài liệu trong một nhóm đơn phải được hợp đồng dữ liệu quy định, không suy từ số dòng trên màn hình.

Trong mô hình nội bộ của bài, `PrescriptionEnvelope` chỉ là vỏ metadata của tài liệu nhận vào. Nội dung thuốc được đặt ngoài phạm vi và không được dùng làm dữ kiện để đoán người bệnh, lượt khám hoặc thẩm quyền.

## 3. Mô hình liên kết tối thiểu

### 3.1. Bộ dữ liệu cần mô tả

| Nhóm thông tin | Trường minh họa | Ý nghĩa và nguồn chịu trách nhiệm |
|---|---|---|
| Tài liệu nguồn | `sourceSystem`, `prescriptionId`, `sourceRevision` | Phân biệt cùng mã hiển thị ở nhiều nguồn và các phiên bản của tài liệu |
| Chủ thể nguyên gốc | `originalPatientRef` | Tham chiếu người bệnh như metadata nguồn đã ghi |
| Chủ thể được phân giải | `resolvedPatientRef`, `identityDecisionRef` | Kết quả từ quản trị định danh; không tự tính bằng so khớp tên |
| Lượt khám | `encounterRef`, `encounterRevision` | Lượt được chỉ rõ và phiên bản đã dùng để đối chiếu |
| Tổ chức | `organizationRef` | Phạm vi cơ sở theo hợp đồng liên kết |
| Người chịu trách nhiệm | `responsibleActorRef`, `responsibleRoleRef` | Tham chiếu nhận từ nguồn; không lấy từ người nhập liệu |
| Người thao tác | `recordingAccountRef`, `recordedAt` | Ai ghi nhận metadata và khi nào |
| Xác nhận thẩm quyền | `authorityDecisionRef`, `authorityDecisionRevision` | Đầu vào đã xác nhận cho đúng ngữ cảnh; không chứa logic xác định thẩm quyền trong bài |
| Phiên bản liên kết | `linkId`, `linkRevision`, `previousLinkRevision` | Phân biệt lịch sử liên kết với lịch sử tài liệu nguồn |
| Trạng thái liên kết | `linkState`, `reasonCode` | Chỉ phản ánh đối chiếu metadata hành chính |
| Truy vết | `sourceEventRef`, `auditEventRef`, `recordedByService` | Tái dựng nguồn, lần tiếp nhận và thay đổi |

Khóa tham chiếu phải có miền định danh. Ví dụ `SRC-A:RX-01` khác `SRC-B:RX-01`; mã in trên giấy không nhất thiết duy nhất toàn hệ thống. Những trường chỉ dùng để hiển thị như họ tên hoặc tên khoa không thay thế khóa quan hệ.

### 3.2. Quan hệ trong mô hình học tập

```mermaid
erDiagram
    PATIENT_RECORD ||--o{ ENCOUNTER : "chu_the_cua_luot"
    PRESCRIPTION_ENVELOPE ||--o{ LINK_REVISION : "lich_su_lien_ket"
    PATIENT_RECORD ||--o{ LINK_REVISION : "chu_the_da_phan_giai"
    ENCOUNTER ||--o{ LINK_REVISION : "ngu_canh"
    ACTOR_ROLE ||--o{ LINK_REVISION : "nguoi_chiu_trach_nhiem"
    AUTHORITY_DECISION ||--o{ LINK_REVISION : "bang_chung_dau_vao"
    LINK_REVISION ||--o{ LINK_AUDIT : "luu_vet"
```

Sơ đồ biểu diễn bản ghi liên kết đầy đủ trong mô hình bài tập. Một yêu cầu chưa đủ bằng chứng vẫn có thể nằm ở hàng đợi đối chiếu, chưa trở thành liên kết được chấp nhận. Không hiểu quan hệ trên là yêu cầu mọi hệ thống ngoài đời phải lưu cùng một cấu trúc cơ sở dữ liệu.

Hai dòng thời gian cần tách biệt:

- **Thời điểm của dữ kiện nguồn:** tài liệu, lượt khám hoặc xác nhận được nguồn ghi nhận ở thời điểm nào.
- **Thời điểm hệ thống tiếp nhận:** dữ kiện đến phân hệ liên kết ở thời điểm nào.

Dữ liệu đến muộn không cho phép sửa giờ tiếp nhận hoặc giả lập rằng hệ thống đã biết thông tin từ trước. Hợp đồng tích hợp phải xác định rõ phiên bản nào đang được áp dụng.

## 4. Các bất biến của liên kết hành chính

Những quy tắc dưới đây là thiết kế giả lập để học, không phải quy định chung về kê đơn.

### 4.1. Chủ thể của tài liệu và chủ thể của lượt phải nhất quán

Trong phạm vi bài này:

```text
resolvedSubject(prescription.originalPatientRef, identityDecisionRevision)
    = resolvedSubject(encounter.patientRef, identityDecisionRevision)
```

`resolvedSubject` ở đây biểu diễn kết quả do quản trị định danh cung cấp, không phải thuật toán người học phải triển khai. Nếu chưa có kết quả đáng tin cậy cho một tham chiếu, ghi nhận chưa phân giải được, không thay bằng người có tên gần giống.

Một hồ sơ nghi trùng chưa được phê duyệt gộp vẫn là hai bản ghi phân biệt. Khi nhận quyết định gộp đã được con người có trách nhiệm phê duyệt từ quy trình định danh, bản liên kết mới có thể tham chiếu định danh chuẩn theo quyết định đó. Phải giữ `originalPatientRef`, mã quyết định, phiên bản ánh xạ và lịch sử trước đó.

### 4.2. Lượt khám được chỉ rõ, không chọn theo suy đoán

Nếu một người có hai lượt trong ngày, cả hai đều cùng tên và cơ sở thì vẫn không đủ để chọn lượt thay cho nguồn. Bản ghi không có `encounterRef` theo hợp đồng giả lập được giữ ở trạng thái chờ đối chiếu.

Một lịch hẹn trùng chỉ là ngoại lệ của lịch hẹn. Không dùng việc có hai lịch để tạo thêm một đơn, sao chép liên kết hoặc chuyển đơn sang lịch còn lại. Liên kết đã có phải dựa trên lượt được chỉ rõ trong metadata nguồn.

### 4.3. Người chịu trách nhiệm và người thao tác là hai dữ kiện khác nhau

Giao diện nên phân biệt:

- **Người chịu trách nhiệm theo hồ sơ nguồn:** `responsibleActorRef` và `responsibleRoleRef`.
- **Người ghi nhận/chuyển metadata:** `recordingAccountRef`.
- **Nguồn xác nhận:** tham chiếu kết quả kiểm tra được bên quản trị cung cấp.

Quyền nhập metadata không bao hàm quyền thay tên người chịu trách nhiệm. Tài khoản kỹ thuật tiếp nhận dữ liệu cũng không trở thành người chịu trách nhiệm chuyên môn. Khi metadata nguồn mâu thuẫn, ghi nhận ngoại lệ và chuyển đúng đầu mối; không chọn tên người đang trực để làm dữ liệu khớp.

### 4.4. Thẩm quyền là đầu vào được cung cấp, không được suy ra trong bài

Nguồn quản trị có trách nhiệm cung cấp một kết quả xác nhận đã áp dụng chính sách của họ. Phân hệ chỉ kiểm tra kết quả đó có nguồn tin cậy, đủ thông tin và áp dụng đúng ngữ cảnh liên kết hay không.

Ví dụ một **phiếu dữ liệu minh họa**, không phải thông điệp FHIR hay thông tin xác thực thực:

```json
{
  "authorityDecisionRef": "ADM-A:DEC-501",
  "authorityDecisionRevision": "1",
  "decision": "CONFIRMED_FOR_ADMIN_LINKAGE",
  "prescriptionRef": "SRC-A:RX-A/1",
  "resolvedPatientRef": "MPI:P-201",
  "encounterRef": "ORG-A:E-11",
  "responsibleActorRef": "STAFF:P-31",
  "responsibleRoleRef": "ORG-A:ROLE-71",
  "organizationRef": "ORG-A",
  "identityDecisionRevision": "IDMAP-7",
  "policyVersionRef": "ADM-A:POLICY-7",
  "authorityEvidenceRef": "ADM-A:EVIDENCE-908"
}
```

Mã `EVIDENCE-908` là tham chiếu đóng, có thể bao gồm dữ kiện ủy quyền do bên quản trị xử lý. Bài không mở, đánh giá chuỗi, thiết lập hoặc suy diễn điều kiện ủy quyền. Không dùng tên vai trò, cờ `active`, chữ ký hiển thị hay một mã bằng chứng đơn lẻ để tự kết luận người đó được phép kê.

Nếu kết quả không có, không xác minh được nguồn, đã bị nguồn thay thế/thu hồi hoặc không áp dụng cho phiên bản đang xét, hồ sơ liên kết phải chờ xác nhận lại. Không có nhánh cho phép quản trị viên tự điền một mã khác để vượt kiểm tra.

`CONFIRMED_FOR_ADMIN_LINKAGE` chỉ là tên kết quả đầu vào của bài tập. Chấp nhận metadata không xác nhận tính phù hợp chuyên môn của đơn, không thay thế đánh giá thẩm quyền của bên chịu trách nhiệm và không cho phép hành động về thuốc.

### 4.5. Một thay đổi đầu vào không được làm mất lịch sử

Cần lưu riêng phiên bản tài liệu nguồn và phiên bản liên kết:

- Nhận lại cùng sự kiện và cùng nội dung: trả về kết quả liên kết đã có; không tạo thêm tài liệu hoặc nghĩa vụ thu tiền.
- Cùng mã sự kiện nhưng nội dung khác: giữ nguyên bản đã nhận và tạo ngoại lệ về dữ liệu không nhất quán.
- Có phiên bản tài liệu mới: đối chiếu theo bộ đầu vào mới; không tự tái sử dụng xác nhận chỉ dành cho phiên bản cũ.
- Có thay đổi ánh xạ định danh: tạo lịch sử liên kết có tham chiếu quyết định thay đổi, không xóa mã hồ sơ nguyên gốc.
- Hai người cùng ghi từ một `linkRevision`: lần ghi đến sau phát hiện xung đột phiên bản, không đè lần ghi trước.

Mục đích là xác định hệ thống đang lưu quan hệ nào và vì sao. Đây không phải quy trình chỉnh sửa nội dung đơn.

## 5. Trạng thái liên kết tách khỏi trạng thái đơn

Dùng bộ trạng thái nội bộ sau cho bài tập:

| `linkState` | Khi sử dụng | Ý nghĩa giới hạn |
|---|---|---|
| `PENDING_EVIDENCE` | Thiếu tham chiếu hoặc chưa có xác nhận đáng tin cậy | Chưa kết luận liên kết đầy đủ |
| `BLOCKED_MISMATCH` | Có mâu thuẫn về người bệnh, lượt, tổ chức hoặc dữ kiện trách nhiệm | Không chấp nhận bộ metadata hiện tại |
| `ACCEPTED_METADATA` | Bộ tham chiếu nhất quán và bằng chứng đầu vào áp dụng đúng ngữ cảnh | Chỉ chấp nhận liên kết hành chính |
| `REVIEW_REQUIRED` | Nguồn thay đổi, bị thu hồi hoặc phát hiện sai sót sau khi đã chấp nhận | Cần đối chiếu lại; không dùng bản cũ để khẳng định hiện tại đã xác nhận |
| `SUPERSEDED_LINK` | Một phiên bản liên kết mới đã thay thế bản này | Bản cũ chỉ phục vụ lịch sử |

Ví dụ mã lý do: `PATIENT_MISMATCH`, `ENCOUNTER_MISSING`, `ORG_MISMATCH`, `ACTOR_SOURCE_CONFLICT`, `AUTHORITY_INPUT_UNAVAILABLE`, `SOURCE_REVISION_CHANGED`, `LINK_REVISION_CONFLICT`.

Sơ đồ chỉ mô tả vòng đời đối chiếu metadata:

```mermaid
flowchart TD
    A[Metadata nhan tu nguon] --> B{Tham chieu day du?}
    B -- Khong --> P[PENDING_EVIDENCE]
    B -- Co --> C{Chu the luot va to chuc nhat quan?}
    C -- Khong --> M[BLOCKED_MISMATCH]
    C -- Co --> D{Xac nhan dau vao dang ap dung dung ngu canh?}
    D -- Chua ro --> P
    D -- Co --> E[ACCEPTED_METADATA]
    E --> F{Nguon hoac bang chung thay doi?}
    F -- Co --> R[REVIEW_REQUIRED]
    R --> G[Doi chieu theo bo phien ban moi]
    G --> H{Co lien ket moi duoc chap nhan?}
    H -- Co --> S[Ban cu SUPERSEDED_LINK]
```

Không ánh xạ trực tiếp các trạng thái này sang trạng thái chuyên môn của đơn. Ví dụ `REVIEW_REQUIRED` không có nghĩa đơn bị hủy, và `ACCEPTED_METADATA` không có nghĩa đã cấp phát hoặc đã thanh toán. Trạng thái đơn, trạng thái dịch vụ, trạng thái kết quả và trạng thái viện phí thuộc các miền riêng.

## 6. Sản phẩm mẫu: cùng người, nhiều tham chiếu

### 6.1. Dữ kiện giả lập

Ngày dữ liệu: 15/11/2026; các mốc giờ nếu có đều dùng UTC+07:00. Không sử dụng tên người bệnh thật.

| Mã | Dữ kiện được nguồn cung cấp |
|---|---|
| `MPI:P-201` | Hồ sơ người bệnh A |
| `MPI:P-202` | Hồ sơ người bệnh B; khác người với A |
| `MPI:P-099` | Hồ sơ nghi trùng với P-201; ban đầu chưa được gộp |
| `AP-11`, `AP-12` | Hai lịch hẹn của P-201 trùng cùng khung giờ tại ORG-A; đang được quy trình lịch hẹn xử lý |
| `ORG-A:E-11` phiên bản 3 | Lượt cụ thể của P-201 tại ORG-A |
| `ORG-A:E-12` phiên bản 1 | Lượt của P-202 tại ORG-A |
| `ORG-B:E-13` phiên bản 1 | Lượt khác của P-201 tại ORG-B |
| `STAFF:P-31` | Cá nhân chịu trách nhiệm được nêu trong metadata nguồn |
| `ORG-A:ROLE-71` | Tham chiếu vai trò của P-31 tại ORG-A |
| `ORG-B:ROLE-72` | Tham chiếu vai trò khác của P-31 tại ORG-B; không thay thế ROLE-71 |
| `IAM:U-07` | Tài khoản được cấp quyền ghi nhận metadata trong phạm vi bài tập |
| `SRC-A:RX-A/1` | Vỏ metadata đơn: P-201, E-11, P-31, ROLE-71, ORG-A; nội dung thuốc không có trong bộ dữ liệu |
| `ADM-A:DEC-501/1` | Kết quả xác nhận đúng bộ tham chiếu RX-A/1 như mục 4.4; nguồn xác nhận kết quả này đang áp dụng tại thời điểm tiếp nhận |

`IDMAP-7` là phiên bản định danh ban đầu: chưa có quyết định gộp P-099 với P-201. Mỗi tình huống thay đổi ở mục 6.3 là một phép thử độc lập, trừ nhánh lịch sử được nêu riêng tại mục 6.4. Không cộng chúng thành nhiều đơn thực tế.

### 6.2. Nhánh chuẩn của liên kết RX-A/1

1. Phân hệ tiếp nhận sự kiện nguồn `SRC-A:EV-1001`, chỉ gồm metadata được cho phép xem.
2. Bộ tham chiếu chỉ rõ RX-A/1 thuộc P-201 và E-11. Lượt E-11/3 cũng có chủ thể P-201, tổ chức ORG-A.
3. Người chịu trách nhiệm và vai trò đúng metadata nguồn; U-07 chỉ được ghi ở vai trò người thao tác.
4. DEC-501/1 được đối chiếu đúng tài liệu, phiên bản, người bệnh, lượt, vai trò, tổ chức và phiên bản định danh. Sự tồn tại của quyết định được kiểm chứng qua kênh nguồn đã thống nhất, không qua chuỗi văn bản do người dùng tự nhập.
5. Hệ thống ghi `LINK-A/1 = ACCEPTED_METADATA`, kèm sự kiện, phiên bản và mã vết kiểm toán. Hệ thống không đọc hoặc sửa nội dung thuốc.
6. Nếu EV-1001 đến lại với cùng nội dung, hệ thống tham chiếu LINK-A/1. Hai lịch hẹn trùng vẫn được xử lý riêng, không tạo LINK-A thứ hai.

Đầu ra mong đợi: một liên kết hiện hành cho bộ nguồn RX-A/1 trong ngữ cảnh giả lập, có đủ dữ kiện để tái dựng; không phát sinh thay đổi chuyên môn hoặc tài chính.

### 6.3. Các nhánh ngoại lệ phải phân biệt

| Phép thử độc lập | Dữ kiện thay đổi so với nhánh chuẩn | Kết quả metadata mong đợi | Cách diễn đạt nghiệp vụ |
|---|---|---|---|
| X1 | Tham chiếu lượt bị gửi thành E-12 của P-202 | `BLOCKED_MISMATCH / PATIENT_MISMATCH` | Người bệnh của tài liệu và lượt khác nhau; không tự đổi người bệnh |
| X2 | Chỉ có AP-11, không có E-11 | `PENDING_EVIDENCE / ENCOUNTER_MISSING` | Lịch hẹn không thay được lượt khám trong hợp đồng bài này |
| X3 | Vai trò bị đổi thành ROLE-72 tại ORG-B | `BLOCKED_MISMATCH / ORG_MISMATCH` | Cùng cá nhân nhưng khác phạm vi tổ chức; không lấy vai trò gần giống |
| X4 | Không nhận được DEC-501/1 hoặc nguồn không xác nhận được kết quả | `PENDING_EVIDENCE / AUTHORITY_INPUT_UNAVAILABLE` | Chưa có đầu vào xác nhận áp dụng; không suy từ chức danh |
| X5 | U-07 bị gán vào `responsibleActorRef`, khác nguồn RX-A/1 | `BLOCKED_MISMATCH / ACTOR_SOURCE_CONFLICT` | Người thao tác không được thay thế người chịu trách nhiệm |
| X6 | Nguồn gửi RX-A/2 nhưng bằng chứng vẫn chỉ áp dụng RX-A/1 | `PENDING_EVIDENCE / SOURCE_REVISION_CHANGED` cho bộ mới | Không mượn xác nhận của phiên bản cũ; giữ lịch sử LINK-A/1 |
| X7 | Lần ghi dựa trên LINK-A/1 nhưng đã có LINK-A/2 | Không ghi đè; phản hồi `LINK_REVISION_CONFLICT` | Yêu cầu đối chiếu lại phiên bản hiện hành |

Ở X6, bản hiện hành nếu đã bị ảnh hưởng bởi thay đổi nguồn phải hiển thị cần rà soát theo hợp đồng, không âm thầm quảng bá bản cũ là đã xác nhận cho nội dung mới. Bản lịch sử vẫn giữ đúng kết quả và bộ đầu vào từng được ghi nhận.

Một ca kiểm thử có thể có nhiều lỗi đồng thời. Đặc tả cần nêu rõ danh sách lỗi có thể trả về và quy tắc ưu tiên hiển thị, thay vì coi mã lỗi đầu tiên là toàn bộ nguyên nhân. Bảng trên cố tình thay từng yếu tố để người học nhận ra sự khác nhau.

### 6.4. Nhánh hồ sơ trùng đã được phê duyệt từ bên ngoài

Đây là tài liệu khác, `SRC-A:RX-B/1`, có metadata gốc P-099 và lượt E-11 của P-201. Không dùng DEC-501 dành cho RX-A.

- **Trước quyết định gộp:** P-099 và P-201 chưa có quan hệ chuẩn hóa được phê duyệt. RX-B nằm ở đối chiếu định danh, không tự nối vì tên hoặc ngày sinh giống nhau.
- **Sau quyết định `MPI:MERGE-41`:** quy trình định danh có con người phê duyệt cung cấp `IDMAP-8`, xác nhận P-099 được phân giải về P-201. Bài chỉ tiêu thụ sự kiện đã phê duyệt, không mô tả hoặc thực hiện việc gộp.
- **Bộ bằng chứng mới:** nguồn quản trị cung cấp `ADM-A:DEC-502/1` dành riêng RX-B/1, E-11, P-201, ROLE-71, ORG-A và IDMAP-8; nguồn xác nhận kết quả đang áp dụng.
- **Bản ghi liên kết mới:** giữ `originalPatientRef = MPI:P-099`, lưu `resolvedPatientRef = MPI:P-201`, MERGE-41, IDMAP-8, DEC-502/1 và phiên bản liên kết. Bản đối chiếu trước đó không bị xóa.

Nếu quyết định gộp bị sửa hoặc thu hồi, bộ phận quản trị định danh phải cung cấp quyết định thay thế. Phân hệ đánh dấu các liên kết bị ảnh hưởng để đối chiếu lại, giữ dấu vết và phạm vi truy cập; không tự tách hồ sơ hay chuyển tài liệu sang người khác.

### 6.5. Phiếu đầu ra hoàn chỉnh của nhánh chuẩn

Để hoàn thiện phiếu nghiệm thu, bổ sung các giá trị giả lập: hệ thống ghi nhận nhánh chuẩn lúc `2026-11-15T09:30:00+07:00`, mã vết `AUDIT:AL-1001`, dịch vụ ghi `SYS:LINK-SVC-1`. Đây là thời điểm tiếp nhận, không thay thế thời điểm của tài liệu nguồn. Các tham chiếu quyết định chỉ được chép từ đầu vào đã xác nhận ở mục 4.4, không do phân hệ tự phát hành.

| Nhóm đầu ra | Giá trị chốt cho nhánh RX-A/1 |
|---|---|
| Nguồn và tài liệu | `sourceSystem = SRC-A`; `prescriptionId = RX-A`; `sourceRevision = 1` |
| Chủ thể nguyên gốc / phân giải | `originalPatientRef = MPI:P-201`; `resolvedPatientRef = MPI:P-201` |
| Dữ kiện định danh đã dùng | `identityDecisionRevision = IDMAP-7`; `identityDecisionRef = null` vì nhánh này không dùng quyết định gộp |
| Lượt và tổ chức | `encounterRef = ORG-A:E-11`; `encounterRevision = 3`; `organizationRef = ORG-A` |
| Trách nhiệm theo nguồn | `responsibleActorRef = STAFF:P-31`; `responsibleRoleRef = ORG-A:ROLE-71` |
| Xác nhận đầu vào | `authorityDecisionRef = ADM-A:DEC-501`; `authorityDecisionRevision = 1` |
| Tham chiếu đóng từ xác nhận | `policyVersionRef = ADM-A:POLICY-7`; `authorityEvidenceRef = ADM-A:EVIDENCE-908` |
| Phiên bản liên kết | `linkId = LINK-A`; `linkRevision = 1`; `previousLinkRevision = null` vì đây là lần đầu |
| Kết quả đối chiếu | `linkState = ACCEPTED_METADATA`; `reasonCode = null` vì không có ngoại lệ trong nhánh chuẩn |
| Tài khoản và thời điểm ghi | `recordingAccountRef = IAM:U-07`; `recordedAt = 2026-11-15T09:30:00+07:00` |
| Nguồn sự kiện và vết | `sourceEventRef = SRC-A:EV-1001`; `auditEventRef = AUDIT:AL-1001`; `recordedByService = SYS:LINK-SVC-1` |

Các tham chiếu đóng chỉ được lưu/hiển thị theo phạm vi đã cấp, không mở nội dung hồ sơ thẩm quyền. Khi EV-1001 đến lại với cùng nội dung, phiếu kết quả vẫn tham chiếu LINK-A/1; có thể ghi thêm vết tiếp nhận trùng nhưng không nhân đôi liên kết. Khi xảy ra X1–X7, đầu ra là ngoại lệ tương ứng ở mục 6.3, không sửa phiếu chuẩn để che đi sự khác biệt.

### 6.6. Vì sao chọn thiết kế này?

1. **Khóa có miền và phiên bản:** bộ SRC-A/RX-A/1 cùng E-11/3 cho biết chính xác dữ kiện nào đã được đối chiếu. Chỉ ghi mã RX-A hoặc chỉ ghi ngày sẽ không tái dựng được việc dùng nhầm phiên bản.
2. **Hai loại tác nhân tách riêng:** P-31/ROLE-71 thể hiện trách nhiệm theo nguồn, U-07 thể hiện thao tác hệ thống. Nhờ vậy đổi người nhập liệu không làm thay đổi trách nhiệm của tài liệu.
3. **Xác nhận là đầu vào đóng:** DEC-501/1 ràng buộc đúng ngữ cảnh và được nguồn xác nhận đang áp dụng. Phân hệ không biến cấu trúc vai trò hoặc mã bằng chứng thành kết luận thẩm quyền mới.
4. **Lịch sử bất biến, trạng thái hiện hành rõ ràng:** thay đổi nguồn tạo lần đối chiếu mới và có thể yêu cầu rà soát, thay vì viết đè LINK-A/1. Điều này giữ được lịch sử mà không trình bày xác nhận cũ như xác nhận cho phiên bản mới.

Mục 9 chuyển sản phẩm mẫu thành các tiêu chí nghiệm thu có thể quan sát; số tiền và phiên bản kết quả liên quan được đối chiếu độc lập tại mục 8.

## 7. Phân quyền và ranh giới xem dữ liệu

Phân quyền phải trả lời cả “được làm gì” lẫn “trên hồ sơ nào”. Ma trận dưới đây là giả định thiết kế của bài, không mô tả đầy đủ quyền của một chức danh thực tế.

| Nhóm tài khoản giả lập | Dữ liệu tối thiểu được xem | Hành động metadata được giao | Giới hạn |
|---|---|---|---|
| Tiếp nhận hành chính | Định danh cần thiết, mã lượt, trạng thái đối chiếu trong cơ sở | Gửi yêu cầu làm rõ tham chiếu | Không xem nội dung thuốc qua màn hình liên kết; không đổi người chịu trách nhiệm |
| Nhập/chuyển metadata | Các trường liên kết trong phạm vi được cấp | Ghi nhận bộ tham chiếu từ nguồn và sửa dữ liệu nhập sai theo luồng có vết | Không sửa tài liệu nguồn, không tự tạo bằng chứng thẩm quyền |
| Quản trị định danh | Dữ liệu cần cho quy trình định danh riêng | Cung cấp tham chiếu quyết định đã phê duyệt | Không tự sửa trách nhiệm của đơn chỉ vì đã gộp hồ sơ |
| Đầu mối quản trị thẩm quyền | Dữ kiện cần cho nhiệm vụ quản trị riêng | Cung cấp hoặc cập nhật kết quả xác nhận và tham chiếu bằng chứng | Bài không mô tả cách xác lập thẩm quyền hoặc cơ chế ủy quyền |
| Thu ngân/đối soát | Mã người bệnh, lượt và chứng từ thuộc phạm vi công việc | Tra cứu liên kết phục vụ đối chiếu chứng từ | Không cần nội dung thuốc hoặc toàn bộ hồ sơ bằng chứng nhân sự |
| Kiểm toán được cấp quyền | Phiên bản, tác nhân, thời điểm, mã quyết định theo mục đích được duyệt | Đọc chuỗi sự kiện và lịch sử liên kết | Không mặc nhiên có quyền sửa hoặc xuất toàn bộ dữ liệu |

Đường dẫn lịch sử và chức năng xuất dữ liệu phải áp dụng cùng giới hạn với màn hình hiện hành. Việc gộp hai hồ sơ không tự mở rộng quyền cho người từng được xem một hồ sơ sang toàn bộ dữ liệu còn lại.

Thông báo lỗi cho người không được xem hồ sơ không nên tiết lộ tên người bệnh khác. Nhật ký vận hành dùng mã tương quan và mã lý do; thông tin định danh chi tiết chỉ có ở kênh được phép truy cập.

## 8. Không để liên kết làm thay đổi viện phí hoặc kết quả

Liên kết đơn là một quan hệ dữ liệu, không phải bằng chứng thu tiền, quyết định hưởng bảo hiểm hoặc xác nhận hoàn tiền. Mỗi miền cần tham chiếu rõ nguồn chịu trách nhiệm:

- Hệ thống viện phí cung cấp khoản người bệnh chịu, bên bảo hiểm chịu và các chứng từ.
- Quy trình dịch vụ cung cấp sự kiện hủy đã được phê duyệt; quy trình tài chính cung cấp trạng thái hoàn tiền thực tế.
- Hệ thống kết quả cung cấp phiên bản hiện hành và quan hệ thay thế giữa các phiên bản.
- Phân hệ liên kết chỉ giữ các tham chiếu cần cho truy vết; không tự thực hiện những thay đổi trên.

Ví dụ cùng lượt E-11 có một hóa đơn dịch vụ giả lập, độc lập với nội dung đơn:

| Chỉ tiêu do hệ thống viện phí cung cấp | Trước điều chỉnh | Sau sự kiện hủy dịch vụ đã thu tiền |
|---|---:|---:|
| Tổng nghĩa vụ ròng | 600.000 đồng | 450.000 đồng |
| Phần người bệnh chịu | 200.000 đồng | 150.000 đồng |
| Phần bên bảo hiểm chịu | 400.000 đồng | 300.000 đồng |
| Tiền người bệnh đã nộp lũy kế | 200.000 đồng | 200.000 đồng |
| Hoàn tiền người bệnh đã xác nhận | 0 đồng | 50.000 đồng |
| Tiền ròng đã giữ từ người bệnh | 200.000 đồng | 150.000 đồng |
| Phần bên bảo hiểm chưa thanh toán | 400.000 đồng | 300.000 đồng |

Giả định không có khoản thu khác; phân bổ giảm 150.000 đồng thành 50.000 đồng phần người bệnh và 100.000 đồng phần bảo hiểm đã được nguồn tài chính cung cấp. Kiểm tra: `450.000 = 150.000 + 300.000`; tiền người bệnh ròng `200.000 - 50.000 = 150.000`. Liên kết RX-A với E-11 không tạo thêm 450.000 đồng doanh thu và không chứng minh bên bảo hiểm đã trả 300.000 đồng.

Nếu lượt E-11 có kết quả `RES-11/v1` được nguồn thay bằng `RES-11/v2`, lịch sử vẫn giữ v1 và quan hệ thay thế do nguồn cung cấp. Sự điều chỉnh kết quả không tự chuyển đơn sang lượt khác hoặc thay người chịu trách nhiệm. Mọi ảnh hưởng chuyên môn, nếu có, nằm ngoài bài này và không được suy ra từ thao tác metadata.

## 9. Đặc tả nghiệm thu cho quan hệ dữ liệu

Các tiêu chí dưới đây chỉ nghiệm thu phân hệ liên kết hành chính:

| Mã | Điều kiện và sự kiện | Đầu ra có thể kiểm chứng |
|---|---|---|
| LK-01 | Nhận RX-A/1 và toàn bộ bộ tham chiếu chuẩn | Một LINK-A/1 có trạng thái ACCEPTED_METADATA, đầy đủ phiên bản và vết nguồn |
| LK-02 | Nhận lại EV-1001 không đổi nội dung | Không tăng số tài liệu, số liên kết hiện hành hoặc số chứng từ tài chính |
| LK-03 | Tài liệu P-201 nhưng lượt E-12 của P-202 | Không có liên kết được chấp nhận; lưu mã PATIENT_MISMATCH và mã tương quan |
| LK-04 | Chỉ có lịch AP-11 | Không tự suy E-11; yêu cầu nằm ở PENDING_EVIDENCE |
| LK-05 | Đổi ROLE-71 thành ROLE-72 | Không chấp nhận bộ tham chiếu ngoài tổ chức; không đổi người chịu trách nhiệm |
| LK-06 | Thiếu bằng chứng hoặc chỉ có tham chiếu bằng chứng không xác minh được nguồn | Không coi chuỗi mã là xác nhận hợp lệ; ghi rõ AUTHORITY_INPUT_UNAVAILABLE |
| LK-07 | Nhận MERGE-41, IDMAP-8 và DEC-502 đúng ngữ cảnh của RX-B | Bản liên kết mới giữ P-099 nguyên gốc, P-201 phân giải và toàn bộ mã quyết định |
| LK-08 | Nguồn báo bằng chứng từng dùng không còn áp dụng | Bản hiện hành thể hiện cần rà soát; lịch sử không bị xóa và không giả mạo xác nhận mới |
| LK-09 | Ghi dựa trên phiên bản liên kết cũ | Phản hồi xung đột, không ghi đè phiên bản mới |
| LK-10 | Người chỉ được xem metadata hành chính mở liên kết lịch sử | Giữ nguyên giới hạn truy cập; không lộ nội dung thuốc hoặc hồ sơ người khác |

Một hồ sơ nghiệm thu nên nêu được bộ đầu vào, phiên bản đã dùng, đầu ra kỳ vọng và bằng chứng quan sát. “Màn hình lưu thành công” chưa chứng minh liên kết đúng nếu dữ liệu đã bị tự điền bằng một lượt gần nhất.

## 10. Giới hạn áp dụng của mô hình tham chiếu

`PrescriptionEnvelope`, `LINK-A`, các trường quyết định thẩm quyền và bộ trạng thái `linkState` trong bài là mô hình nội bộ minh họa, không phải resource FHIR hay thông điệp tích hợp hoàn chỉnh. Một tài liệu đơn có thể được biểu diễn bằng nhiều thành phần tùy hồ sơ triển khai; không mặc định một vỏ tài liệu bằng đúng một MedicationRequest.

Kết quả mong đợi của việc phân tích là một liên kết hành chính có thể giải thích và truy vết: đúng chủ thể, đúng lượt được chỉ rõ, đúng tham chiếu trách nhiệm do nguồn cung cấp, có bằng chứng áp dụng đúng ngữ cảnh và không vượt sang quyết định chuyên môn, pháp lý hoặc tài chính. Phần tài liệu tham khảo cuối bài dùng FHIR R4 để tra từ vựng dữ liệu, không biến quy tắc giả lập thành yêu cầu của chuẩn.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Dùng họ tên làm khóa nối | Gắn nhầm hồ sơ cùng tên | Dùng tham chiếu có miền định danh; thiếu khóa thì chờ làm rõ |
| Chọn lượt mới nhất trong ngày | Chuyển lịch sử sang lượt khác | Yêu cầu tham chiếu lượt từ nguồn theo hợp đồng |
| Xem lịch hẹn là lượt khám | Tạo liên kết cho ngữ cảnh chưa xác định | Tách AP và E; không sinh thêm đơn từ lịch trùng |
| Dùng người đăng nhập làm người chịu trách nhiệm | Mất dấu nguồn trách nhiệm | Lưu riêng actor nguồn, vai trò nguồn và tài khoản thao tác |
| Coi chức danh/active là đủ thẩm quyền | Bỏ qua kết quả quản trị có trách nhiệm | Tiêu thụ xác nhận đúng ngữ cảnh, không suy luận thẩm quyền |
| Dùng bằng chứng của bản 1 cho bản 2 | Khẳng định sai phạm vi đã xác nhận | Đối chiếu phiên bản và lấy đầu vào xác nhận mới khi cần |
| Gộp nghi trùng ngay trên màn hình liên kết | Thay chủ thể khi chưa có quyết định | Chờ quyết định định danh có con người phê duyệt từ quy trình riêng |
| Cập nhật mã chuẩn rồi xóa mã gốc | Không tái dựng được lịch sử | Giữ cả mã nguyên gốc, mã phân giải và quyết định ánh xạ |
| Chấp nhận metadata đồng nghĩa được thanh toán | Trùng khoản thu hoặc hiểu sai công nợ | Giữ trạng thái liên kết và tài chính độc lập |
| Chỉ kiểm soát quyền ở màn hình mới nhất | Lộ dữ liệu qua lịch sử hoặc file xuất | Áp dụng phạm vi truy cập cho mọi đường đọc |

## Bài thực hành

Mỗi bài là một bộ kiểm chứng độc lập. Chỉ xử lý metadata giả lập được nêu; không bổ sung nội dung thuốc, suy đoán lượt hoặc tạo kết quả xác nhận thẩm quyền.

### Bài 1. Lập bảng phân loại ngoại lệ

Bộ dữ liệu riêng: `SRC-C:RX-C/1` có người bệnh `MPI:P-301`, lượt `ORG-C:E-21/2`, tổ chức ORG-C, người chịu trách nhiệm `STAFF:P-41`, vai trò `ORG-C:ROLE-81`; tài khoản nhập metadata là `IAM:U-08`. Lượt E-21 thuộc P-301; E-22 thuộc người khác là P-302. AP-21 là lịch hẹn của P-301, không phải lượt. Nguồn xác nhận `ADM-C:DEC-601/1` đang áp dụng và chỉ dành cho bộ RX-C/1, P-301, E-21/2, P-41, ROLE-81, ORG-C và ảnh chụp định danh IDMAP-C1. Không có thay đổi hay thu hồi khác.

Phân loại bốn phép thử độc lập, mỗi phép bắt đầu từ bộ dữ liệu chuẩn trên:

1. T1 nhận đầy đủ bộ chuẩn.
2. T2 chỉ nhận AP-21, không có tham chiếu lượt.
3. T3 nhận E-22 của P-302 thay cho E-21.
4. T4 nhận RX-C/2 nhưng xác nhận vẫn chỉ dành cho RX-C/1.

**Đầu ra:** bảng có mã thử, người bệnh nguồn, chủ thể của lượt, tổ chức, người chịu trách nhiệm, phạm vi xác nhận, trạng thái và mã lý do. Chỉ rõ dữ kiện thiếu/mâu thuẫn; giữ U-08 riêng khỏi người chịu trách nhiệm. Ở T3, bộ xác nhận còn lệch lượt nên cần ghi cả nguyên nhân phụ bằng mô tả, không xem mã ưu tiên là toàn bộ lỗi.

### Bài 2. Kiểm tra ranh giới tài chính

RX-A/1 đã có LINK-A/1 được chấp nhận. Nguồn viện phí báo sau một sự kiện hủy dịch vụ đã thu tiền: nghĩa vụ ròng 450.000 đồng, phần người bệnh 150.000 đồng, phần bảo hiểm 300.000 đồng; người bệnh đã nộp lũy kế 200.000 đồng, đã xác nhận hoàn 50.000 đồng; bảo hiểm chưa thanh toán khoản nào. Trước điều chỉnh, nghĩa vụ là 600.000 đồng gồm 200.000 đồng của người bệnh và 400.000 đồng của bảo hiểm. Không có khoản thu khác.

Một báo cáo ghi “RX-A đã liên kết thành công nên bên bảo hiểm đã thanh toán 300.000 đồng”. **Đầu ra:** tính mức giảm nghĩa vụ và phần giảm của từng bên, tiền người bệnh ròng, công nợ bảo hiểm; chỉ ra kết luận không được hỗ trợ và viết lại thành hai câu độc lập về metadata và công nợ. Không dùng việc đã hoàn tiền người bệnh để suy ra bảo hiểm đã trả.

### Bài 3. Tái dựng lịch sử sau hợp nhất định danh

RX-B/1 có chủ thể gốc P-099 và lượt E-11 của P-201. Với IDMAP-7, chưa có quan hệ chuẩn hóa được phê duyệt. Sau đó nguồn định danh gửi MERGE-41 đã có con người phê duyệt và IDMAP-8, phân giải P-099 về P-201. Nguồn quản trị gửi DEC-502/1 đúng bộ RX-B/1, P-201, E-11, P-31, ROLE-71, ORG-A và IDMAP-8, đang áp dụng; các tham chiếu khác đều khớp. Sau khi bản liên kết mới đã được chấp nhận, nguồn báo thu hồi DEC-502/1 và chưa có xác nhận thay thế.

**Đầu ra:** bảng lịch sử ba mốc trước gộp, sau đủ đầu vào và sau thu hồi. Liệt kê trường gốc phải giữ, trường phân giải phản ánh quyết định mới, sự kiện/phiên bản cần lưu, trạng thái hiện hành ở mốc cuối và giới hạn hiển thị lịch sử. Không đề xuất cách gộp/tách hồ sơ hoặc xác lập thẩm quyền.

### Bài 4. Thiết kế nghiệm thu xung đột và quyền đọc

Bộ riêng: LINK-D/5 hiện hành đã liên kết RX-D/3 với P-401, E-41 tại ORG-D. Hai tài khoản metadata A và B có cùng phạm vi, cùng đọc phiên bản 5. A ghi điều chỉnh tham chiếu sự kiện hợp lệ, tạo LINK-D/6; B gửi yêu cầu khác vẫn dựa trên phiên bản 5. Sau đó nguồn gửi RX-D/4 nhưng xác nhận DEC-D/3 chỉ bao phủ RX-D/3, không có xác nhận mới. Một nguồn độc lập báo kết quả RES-D/v1 được thay bằng v2, cùng lượt E-41. Tài khoản C chỉ được xem metadata của E-41, không được xem nội dung thuốc hoặc hồ sơ thẩm quyền chi tiết. Không có sự kiện thu tiền hay thay đổi nghĩa vụ tài chính.

**Đầu ra:** viết ít nhất năm tiêu chí Given–When–Then cho: A ghi hợp lệ; B ghi dựa bản cũ; nguồn RX-D đổi phiên bản; kết quả thay phiên bản; C xem lịch sử và xuất dữ liệu. Với mỗi tiêu chí nêu đầu ra quan sát, dữ kiện cần giữ và hành động không được tự phát sinh. Tách lỗi thao tác ghi khỏi trạng thái liên kết, không đặt `LINK_REVISION_CONFLICT` làm trạng thái mới.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

**Bài 1.** Bảng kết quả tối thiểu:

| Thử | Người bệnh nguồn / chủ thể lượt | Tổ chức; trách nhiệm | Phạm vi xác nhận và điểm kiểm | Trạng thái / mã lý do ưu tiên |
|---|---|---|---|---|
| T1 | P-301 / P-301 | ORG-C; P-41/ROLE-81 | DEC-601/1 khớp RX-C/1 và E-21/2 | `ACCEPTED_METADATA` / không có mã lỗi |
| T2 | P-301 / chưa có dữ kiện lượt | ORG-C; P-41/ROLE-81 | Xác nhận có sẵn không thay thế tham chiếu lượt đang thiếu | `PENDING_EVIDENCE / ENCOUNTER_MISSING` |
| T3 | P-301 / P-302 | ORG-C; P-41/ROLE-81 | Lệch chủ thể; DEC-601/1 cũng không bao phủ E-22 | `BLOCKED_MISMATCH / PATIENT_MISMATCH` và lưu mô tả lệch phạm vi lượt của xác nhận |
| T4 | P-301 / P-301 | ORG-C; P-41/ROLE-81 | DEC-601/1 chỉ xác nhận RX-C/1, không phải RX-C/2 | `PENDING_EVIDENCE / SOURCE_REVISION_CHANGED` cho bộ mới |

U-08 chỉ nằm ở trường người thao tác trong cả bốn phép thử. Lý do là xác nhận phải khớp toàn bộ ngữ cảnh; có cùng người bệnh hoặc có một mã quyết định chưa đủ để chấp nhận bộ tham chiếu mới. Nếu T4 đã có liên kết cũ bị ảnh hưởng, bản hiện hành phải thể hiện cần rà soát, còn lịch sử giữ kết quả của đúng bộ phiên bản cũ.

**Bài 2.** Nghĩa vụ giảm `600.000 - 450.000 = 150.000` đồng, gồm người bệnh giảm `200.000 - 150.000 = 50.000` đồng và bảo hiểm giảm `400.000 - 300.000 = 100.000` đồng. Tiền người bệnh ròng `200.000 - 50.000 = 150.000` đồng; công nợ bảo hiểm vẫn 300.000 đồng vì chưa có khoản thanh toán. Tổng nghĩa vụ mới khớp `150.000 + 300.000 = 450.000` đồng. Hai câu thay thế: “RX-A/1 có liên kết hành chính LINK-A/1 được chấp nhận.” “Theo nguồn viện phí sau điều chỉnh, người bệnh đã thanh toán ròng 150.000 đồng và bảo hiểm còn phải thanh toán 300.000 đồng.” Liên kết đúng không phải chứng từ thu tiền.

**Bài 3.** Ba mốc có kết quả:

| Mốc | Dữ kiện và trạng thái cần thể hiện | Vì sao |
|---|---|---|
| Trước gộp | Giữ P-099 nguyên gốc; chưa có ánh xạ được phê duyệt về P-201; không chấp nhận liên kết, ghi ngoại lệ định danh | Không được tự đồng nhất hai hồ sơ nghi trùng |
| Sau đủ đầu vào | Giữ P-099; ghi P-201 đã phân giải, MERGE-41, IDMAP-8, DEC-502/1 và phiên bản liên kết mới `ACCEPTED_METADATA` | Nguồn định danh và nguồn xác nhận đã cung cấp đúng bộ đầu vào; bản đối chiếu trước vẫn còn |
| Sau thu hồi | Bản hiện hành `REVIEW_REQUIRED`; giữ nguyên DEC-502/1 từng dùng cùng sự kiện thu hồi và thời điểm tiếp nhận; chưa có xác nhận mới | Thu hồi không cho phép tiếp tục trình bày xác nhận cũ là đang áp dụng hoặc tự cấp một xác nhận khác |

Giữ thêm RX-B/1, E-11, P-31, ROLE-71, ORG-A, người ghi, thời điểm, mã sự kiện và quan hệ phiên bản để tái dựng. Không sửa chủ thể nguồn thành P-201, không tự tách/gộp lại, không mở rộng quyền sau gộp. Người đọc lịch sử chỉ xem được dữ liệu trong phạm vi đã cấp, với nhãn lịch sử và trạng thái hiện hành phân biệt rõ.

**Bài 4.** Một bộ năm tiêu chí phù hợp:

| Mã | Given–When–Then | Bằng chứng quan sát / điều không tự phát sinh |
|---|---|---|
| D-01 | Given LINK-D/5 hiện hành và A được quyền ghi, When điều chỉnh metadata hợp lệ được chấp nhận, Then tạo LINK-D/6 có tiền nhiệm 5 | Còn bản 5 và vết A; không sửa RX-D/3 hay nội dung thuốc |
| D-02 | Given bản 6 đã hiện hành, When B gửi thao tác dựa bản 5, Then từ chối ghi với `LINK_REVISION_CONFLICT` | Bản 6 không đổi; có mã tương quan cho thao tác B; không tạo bản 7 từ yêu cầu lỗi hoặc đổi trạng thái thành mã lỗi |
| D-03 | Given xác nhận chỉ bao phủ RX-D/3, When RX-D/4 đến, Then bộ mới ở `PENDING_EVIDENCE / SOURCE_REVISION_CHANGED` và bản hiện hành bị ảnh hưởng được đánh dấu `REVIEW_REQUIRED` | Giữ nguồn 3, nguồn 4 và xác nhận cũ theo phiên bản; không mượn DEC-D/3 cho bản 4 |
| D-04 | Given nguồn kết quả báo RES-D/v2 thay v1 trong E-41, When ghi tham chiếu kết quả, Then giữ cả hai phiên bản cùng quan hệ thay thế do nguồn cung cấp | Không đổi E-41 hoặc người chịu trách nhiệm của tài liệu đơn; không tạo khoản thu, hoàn tiền hay suy luận chuyên môn |
| D-05 | Given C chỉ được xem metadata E-41, When C mở lịch sử hoặc xuất dữ liệu, Then vẫn áp dụng cùng phạm vi dữ liệu được cấp | Không lộ nội dung thuốc, bằng chứng thẩm quyền chi tiết hay hồ sơ khác qua đường đọc cũ; không tự cấp thêm quyền |

Mỗi dòng cần đối chiếu dữ liệu đọc lại và vết quan sát. D-02 là kết quả của một thao tác thất bại, còn D-03 diễn tả trạng thái metadata sau thay đổi nguồn, nên không gộp chúng thành một trường trạng thái.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch hẹn và một lượt khám cùng ngày vẫn không thể dùng thay nhau trong liên kết này?
2. `sourceRevision` khác `linkRevision` ở điểm nào? Vì sao chỉ lưu một trong hai làm thiếu lịch sử?
3. Hai bản ghi PractitionerRole cùng trỏ tới P-31 nhưng khác tổ chức có thay thế nhau được không? Vì sao?
4. Kết quả `CONFIRMED_FOR_ADMIN_LINKAGE` cho phép kết luận gì và không cho phép kết luận gì về hồ sơ đơn?
5. Vì sao người chỉ được xem metadata hiện hành không được mặc nhiên xem đầy đủ bằng chứng trong bản lịch sử?
6. Nếu sự kiện nguồn được tiếp nhận muộn, có được sửa `recordedAt` lùi về thời điểm nguồn tạo dữ liệu không? Cần giữ những mốc nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Lịch hẹn mô tả dự kiến, còn lượt là ngữ cảnh cụ thể được nguồn chỉ rõ. Cùng ngày hoặc cùng tên không cung cấp khóa lượt; dùng thay có thể nối nhầm hoặc tạo trùng liên kết khi có hai lịch.
2. `sourceRevision` xác định bản tài liệu nguồn đã dùng; `linkRevision` xác định bản quan hệ hành chính. Nguồn có thể không đổi trong khi metadata liên kết được điều chỉnh, hoặc nguồn đổi trước khi có liên kết mới được chấp nhận; thiếu một loại phiên bản sẽ mất căn cứ tái dựng.
3. Không. Cá nhân giống nhau không làm phạm vi tổ chức và vai trò giống nhau; phải giữ tham chiếu đúng nguồn và kết quả xác nhận đúng ngữ cảnh, không lấy vai trò gần giống.
4. Đây chỉ là kết quả đầu vào xác nhận cho đối chiếu hành chính trong đúng phạm vi được cung cấp. Nó không xác nhận nội dung chuyên môn phù hợp, không tạo kết luận pháp lý mới, không cho phép hành động về thuốc và không chứng minh thanh toán.
5. Quyền áp dụng theo dữ liệu, mục đích và phạm vi, không theo việc màn hình là hiện hành hay lịch sử. Đường lịch sử hoặc xuất dữ liệu không được trở thành lối đọc thêm hồ sơ thẩm quyền hoặc nội dung ngoài quyền.
6. Không. Phải giữ thời điểm dữ kiện nguồn và thời điểm thực tế hệ thống ghi nhận/tiếp nhận riêng, cùng phiên bản liên quan. Lùi giờ sẽ làm sai nhận định hệ thống đã biết dữ kiện nào ở thời điểm ra kết quả đối chiếu.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt rõ hồ sơ người bệnh, lịch hẹn, lượt, tài liệu đơn, chỉ định và kết quả; không dùng một mã thay thế đối tượng khác.
- [ ] Bộ khóa tài liệu có miền định danh và phiên bản nguồn; lượt có tham chiếu cùng phiên bản dùng đối chiếu.
- [ ] Kiểm chứng chủ thể tài liệu và chủ thể lượt theo cùng phiên bản ánh xạ; thiếu kết quả thì không đoán.
- [ ] Giữ riêng cá nhân/vai trò theo nguồn với tài khoản thao tác; không đổi trách nhiệm để làm dữ liệu khớp.
- [ ] Đối chiếu xác nhận đầu vào đúng ngữ cảnh và phiên bản, giữ tham chiếu đóng; có nhánh thiếu, thay thế hoặc thu hồi.
- [ ] Ca nhận lại cùng sự kiện không tăng số liên kết hiện hành; cùng mã nhưng khác nội dung được ghi ngoại lệ.
- [ ] Kiểm thử xung đột phiên bản không ghi đè; lịch sử giữ bản trước, sự kiện nguồn và mã vết cần thiết.
- [ ] Quyết định gộp chỉ được tiêu thụ sau phê duyệt từ quy trình riêng; giữ mã gốc và không tự mở rộng quyền.
- [ ] Quyền xem metadata, lịch sử và xuất dữ liệu cùng giới hạn, không tiết lộ nội dung thuốc hoặc hồ sơ khác.
- [ ] Số liệu viện phí khớp phần từng bên chịu; liên kết, hoàn tiền, thanh toán bảo hiểm và điều chỉnh kết quả được kiểm chứng độc lập bằng nguồn tương ứng.
- [ ] Sản phẩm mẫu và các nhánh ngoại lệ có đầu ra quan sát; toàn bộ bài tập/câu hỏi có đáp án khớp và được thu gọn.
- [ ] Nội dung chỉ mô tả nghiệp vụ hành chính bằng dữ liệu giả lập; không có hướng dẫn chuyên môn, xác lập thẩm quyền, kê/cấp phát hay sử dụng thuốc.

## Tài liệu tham khảo

Phần này dùng **FHIR R4, bản 4.0.1** để đối chiếu từ vựng dữ liệu. Đây là phiên bản tham chiếu cố định của bài, không khẳng định là phiên bản mới nhất hoặc quy định phải áp dụng tại mọi cơ sở.

- `MedicationRequest.subject` tham chiếu chủ thể; `encounter` liên hệ ngữ cảnh lượt; `requester` và `recorder` biểu diễn các vai trò khác nhau. Trong chuẩn cơ sở R4, `subject` có lực lượng 1..1, còn `encounter` và `requester` là 0..1. Việc bài tập yêu cầu đầy đủ tham chiếu lượt và người chịu trách nhiệm là ràng buộc nội bộ, không phải lực lượng bắt buộc chung của FHIR. [HL7 FHIR R4: MedicationRequest definitions](https://hl7.org/fhir/R4/medicationrequest-definitions.html).
- `Encounter.subject` giúp đối chiếu chủ thể của lượt. Bất biến so sánh hai chủ thể trong bài là quy tắc thiết kế của tình huống học tập, không được trình bày thành một phép kiểm tra FHIR mặc định. [HL7 FHIR R4: Encounter definitions](https://hl7.org/fhir/R4/encounter-definitions.html).
- `PractitionerRole` có thể thể hiện cá nhân, tổ chức và thời kỳ của vai trò. Cấu trúc này hữu ích để mô tả ngữ cảnh, nhưng sự hiện diện của một bản ghi vai trò không thay thế kết quả xác nhận thẩm quyền từ bên có trách nhiệm. [HL7 FHIR R4: PractitionerRole definitions](https://hl7.org/fhir/R4/practitionerrole-definitions.html).
- `Provenance` mô tả nguồn gốc và tác nhân ảnh hưởng tới bản ghi; `target`, `recorded`, `agent.who` và `agent.onBehalfOf` hỗ trợ mô tả vết dữ liệu. Trường `onBehalfOf` tự nó không chứng minh ủy quyền hợp lệ. Không ánh xạ máy móc mọi tài khoản nhập liệu thành `MedicationRequest.recorder`; loại tham chiếu và ý nghĩa cần được đặc tả riêng. [HL7 FHIR R4: Provenance definitions](https://hl7.org/fhir/R4/provenance-definitions.html).

