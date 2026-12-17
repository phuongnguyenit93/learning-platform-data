# Phân biệt đơn thuốc, dòng thuốc, lần cấp phát và sự kiện sử dụng thuốc

> **Trọng tâm bài học:** Phân biệt đầu đơn, dòng, bản ghi cấp phát và bản ghi sự kiện sử dụng để truy vết đúng đối tượng, đúng nguồn và đúng phiên bản. **Nguyên tắc cốt lõi:** Chỉ ghi nhận điều nguồn có thẩm quyền đã công bố; số hồ sơ, biến động tồn và tiền thu phải đối chiếu riêng, không dùng miền này để tự suy ra miền khác.

## Mục tiêu học tập

- Phân loại đúng bốn đối tượng và bản khai được báo cáo trong một tập dữ liệu hành chính giả lập.
- Mô hình hóa quan hệ một đơn có nhiều dòng, một dòng có nhiều bản ghi cấp phát mà không tự tạo sự kiện sử dụng.
- Truy vết một bản ghi đến hồ sơ người bệnh, lượt khám, nguồn và phiên bản đã biết tại thời điểm ghi nhận.
- Tính riêng tồn trừu tượng, trách nhiệm từng bên, tiền nhận ròng và công nợ trong ca hủy sau thu tiền.
- Thiết kế tiêu chí kiểm thử nhận lại dữ liệu, sửa phiên bản và truy cập theo vai trò mà không mở nội dung chuyên môn kín.

## 1. Phạm vi của bài học

Trong hệ thống vận hành cơ sở y tế, một màn hình có thể trình bày đơn thuốc, thông tin cấp phát và thông tin sử dụng cạnh nhau. Điều đó không làm chúng trở thành một đối tượng nghiệp vụ. Nếu dùng chung một mã và một trạng thái, hệ thống dễ đếm trùng, ghi sai tồn, phân bổ sai viện phí hoặc báo rằng người bệnh đã sử dụng chỉ vì có dữ liệu cấp phát.

Bài học tập trung vào **hồ sơ hành chính của bốn đối tượng**: đơn thuốc, dòng thuốc, bản ghi lần cấp phát và bản ghi sự kiện sử dụng thuốc. Nội dung chuyên môn được coi là đầu vào kín từ hệ thống có thẩm quyền, chỉ tham chiếu bằng mã và phiên bản. Bài không mô tả cách kê đơn, cấp phát thực tế hay thực hiện sử dụng thuốc; không đưa tên thuốc thật, liều, đường dùng, quy trình chuyên môn hoặc hướng dẫn chẩn đoán, điều trị.

Toàn bộ mã, khoản tiền, thời điểm tương đối và đơn vị tồn dưới đây là giả lập. `ĐVT_TỒN` chỉ là đơn vị đếm tồn kho trừu tượng trong bộ dữ liệu kiểm thử, không phải đơn vị dùng cho người bệnh và không có quy tắc quy đổi sang thông tin chuyên môn.

Kiến thức BA nền tảng đã có ở BUSINESS_ANALYSIS. Ở đây chỉ áp dụng vào ranh giới dữ liệu vận hành y tế.

## 2. Bốn đối tượng trả lời bốn câu hỏi khác nhau

### 2.1. Đơn thuốc: hồ sơ tập hợp có định danh

Trong mô hình nội bộ của bài, **đơn thuốc** là hồ sơ đầu mối tập hợp các dòng từ một đầu vào chuyên môn có thẩm quyền. Hồ sơ này có mã đơn, tham chiếu người bệnh, ngữ cảnh lượt khám, cơ sở quản lý, nguồn dữ liệu, phiên bản và dấu vết thay đổi. Nó giúp người dùng trả lời: “Tập hồ sơ nào đang được tra cứu?”.

Mã đơn không phải mã người bệnh, mã lịch hẹn hay mã lượt khám. Một người bệnh có thể có nhiều đơn. Một lượt khám có thể liên quan đến nhiều tập hồ sơ theo quy định riêng của cơ sở. Không tự đặt quy tắc “mỗi lượt khám chỉ có một đơn” nếu nghiệp vụ chưa xác nhận.

### 2.2. Dòng thuốc: một mục có vòng đời riêng trong đơn

**Dòng thuốc** là một mục định danh độc lập thuộc đơn. Bài chỉ dùng mã mặt hàng giả lập và tham chiếu đầu vào chuyên môn kín, không diễn giải nội dung bên trong.

Mã dòng phải ổn định. Số thứ tự hiển thị “1, 2, 3” không đủ làm định danh vì người dùng có thể sắp xếp lại màn hình. Hai dòng có cùng mã mặt hàng cũng không mặc nhiên là trùng: chúng có thể thuộc hai hồ sơ, hai phiên bản hoặc hai ngữ cảnh khác nhau. BA không dùng việc giống mã mặt hàng để tự gộp dòng.

Một dòng có thể đã có bản ghi cấp phát trong khi dòng khác của cùng đơn chưa có. Vì vậy trạng thái tổng hợp trên đầu đơn phải cho biết cách tính và không thay thế trạng thái từng dòng.

### 2.3. Bản ghi lần cấp phát: một sự kiện dữ liệu về cung ứng

**Bản ghi lần cấp phát** lưu thông tin do nguồn nghiệp vụ có thẩm quyền gửi đến về một lần cung ứng. Nó có mã sự kiện, liên kết dòng, nguồn, trạng thái do nguồn công bố và dấu thời gian liên quan. Trong mô hình đơn giản của bài, mỗi bản ghi liên kết một dòng; một chứng từ tổng có nhiều dòng sẽ chứa nhiều bản ghi con.

Một dòng có thể liên quan đến không, một hoặc nhiều bản ghi cấp phát. Một bản ghi đang chờ xử lý dữ liệu hoặc bị ghi nhận nhầm không được tự tính như một sự kiện đã hoàn tất. Bài không thiết kế điều kiện chuyên môn để thực hiện cấp phát. Tác động tồn trong ví dụ chỉ được nhập từ sự kiện kho riêng, đã có thẩm quyền, thay vì suy từ việc đơn đang có hiệu lực.

Theo phân loại của HL7 FHIR R4, `MedicationDispense` là tài nguyên liên quan đến cung ứng, tách biệt với yêu cầu và sự kiện sử dụng. Các trường như `authorizingPrescription` giúp liên hệ về yêu cầu liên quan. Đây là tham chiếu trao đổi dữ liệu, không phải hướng dẫn thao tác cấp phát. [HL7 FHIR R4: MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html)

### 2.4. Bản ghi sự kiện sử dụng: nguồn thông tin độc lập

Trong bài, **bản ghi sự kiện sử dụng thuốc** là bản ghi nhận từ nguồn có thẩm quyền về một sự kiện sử dụng; phần chuyên môn nằm ngoài phạm vi bài. Hệ thống hành chính chỉ quản lý mã sự kiện, nguồn, phiên bản, ngữ cảnh và liên kết được nguồn cung cấp. Việc có bản ghi cấp phát không cho phép tự tạo bản ghi này.

Cần phân biệt thêm **bản khai/thông tin được báo cáo về sử dụng** với bản ghi một sự kiện cụ thể. Hai loại dữ liệu phải có nhãn nguồn và loại bản ghi riêng. Không đổi bản khai thành một sự kiện đã xác nhận chỉ để đủ dữ liệu báo cáo.

HL7 FHIR R4 tách `MedicationAdministration`, tài nguyên mô tả sự kiện sử dụng, khỏi `MedicationStatement`, tài nguyên ghi nhận thông tin sử dụng được báo cáo hoặc tổng hợp. Sự tồn tại của bản khai không tương đương một bản ghi sự kiện cụ thể. Bài chỉ dùng sự phân biệt dữ liệu này. [HL7 FHIR R4: MedicationAdministration](https://hl7.org/fhir/R4/medicationadministration.html), [HL7 FHIR R4: MedicationStatement](https://hl7.org/fhir/R4/medicationstatement.html)

### 2.5. Bảng phân biệt nhanh

| Đối tượng | Câu hỏi hành chính chính | Mã giả lập | Điều không được suy ra chỉ từ đối tượng này |
|---|---|---|---|
| Đơn thuốc | Đang tra cứu tập hồ sơ nào, của ai và ngữ cảnh nào? | `RX-101` | Tất cả dòng đã có cấp phát, đã thanh toán hoặc đã sử dụng |
| Dòng thuốc | Đang theo dõi mục nào trong tập hồ sơ, ở phiên bản nào? | `RXL-101-A` | Mục có cùng mã mặt hàng là bản trùng |
| Bản ghi lần cấp phát | Nguồn nào ghi nhận sự kiện cung ứng nào liên quan đến dòng? | `DSP-101-A1` | Đã có sự kiện sử dụng hoặc đã tất toán |
| Bản ghi sự kiện sử dụng | Nguồn nào ghi nhận sự kiện sử dụng cụ thể nào? | `UEV-DEMO-01` | Đã phát sinh đúng một lần cấp phát hoặc đúng một khoản thu |

## 3. Ranh giới với hồ sơ người bệnh, lịch hẹn, lượt khám và kết quả

Một bộ hồ sơ cần lưu các tham chiếu có ý nghĩa khác nhau:

| Đối tượng liên quan | Vai trò | Ranh giới cần giữ |
|---|---|---|
| Hồ sơ người bệnh `PAT-101` | Định danh chủ thể trong phạm vi cơ sở/hệ thống | Không dùng họ tên làm khóa; không gộp tự động khi chỉ có dấu hiệu giống nhau |
| Lịch hẹn `APT-101` | Cam kết về thời gian, nguồn lực của một cuộc hẹn | Có lịch hẹn không chứng minh đã phát sinh lượt khám hay đơn |
| Lượt khám `ENC-101` | Ngữ cảnh tiếp nhận/thực hiện nghiệp vụ của một lần đến | Không dùng trạng thái lịch hẹn thay trạng thái lượt khám |
| Chỉ định dịch vụ `SRV-101` | Hồ sơ yêu cầu dịch vụ ở miền nghiệp vụ tương ứng | Không đồng nhất mọi chỉ định dịch vụ với dòng thuốc |
| Kết quả `RES-101@v1` | Một phiên bản kết quả được nguồn chuyên môn quản lý | Bản sửa kết quả không tự sửa đơn hoặc các sự kiện đã có |

Ví dụ: lịch hẹn `APT-102` trùng khung với `APT-101` phải được xử lý trong miền lịch hẹn. Việc đó không làm `RX-101` thành đơn trùng. Tương tự, việc con người có thẩm quyền quyết định gộp `PAT-102` vào `PAT-101` không cho phép xóa các mã nguồn cũ khỏi lịch sử đơn.

Đối với điều chỉnh kết quả, hệ thống có thể nhận thông báo rằng `RES-101@v2` thay thế `RES-101@v1`. Quan hệ tham chiếu đã ghi trong `RX-101@v1` vẫn phải tái dựng được. Nếu nguồn có thẩm quyền cung cấp phiên bản hồ sơ mới, phiên bản ấy được quản lý độc lập và có liên kết lịch sử. Hệ thống hành chính không diễn giải nội dung kết quả để tự thay đổi đầu vào chuyên môn.

## 4. Mô hình quan hệ ở mức hồ sơ

```mermaid
erDiagram
    PATIENT_RECORD ||--o{ ENCOUNTER : "co ngu canh"
    PATIENT_RECORD ||--o{ PRESCRIPTION : "chu the"
    ENCOUNTER o|--o{ PRESCRIPTION : "ngu canh neu co"
    PRESCRIPTION ||--|{ PRESCRIPTION_LINE : "gom"
    PRESCRIPTION_LINE ||--o{ DISPENSE_RECORD : "duoc tham chieu"
    PRESCRIPTION_LINE o|--o{ USE_EVENT_RECORD : "lien ket neu nguon cung cap"
    PRESCRIPTION_LINE ||--o{ CHARGE_ALLOCATION : "phan bo rieng"
```

Sơ đồ là mô hình nội bộ giả lập, không phải sơ đồ quan hệ bắt buộc của mọi cơ sở hoặc toàn bộ chuẩn FHIR. Trong ví dụ, một đơn được tiếp nhận đầy đủ có ít nhất một dòng. Những hồ sơ tiếp nhận chưa đủ dữ liệu nằm ở trạng thái xử lý dữ liệu riêng, không được trình bày như đơn đầy đủ.

Các quyết định cần chốt trong tài liệu yêu cầu:

1. **Mã dòng độc lập với mã đơn.** Không nối chuỗi số thứ tự hiển thị để thay khóa nguồn ổn định.
2. **Liên kết đến phiên bản cụ thể.** `DSP-101-A1` liên quan `RXL-101-A@v1`, không tự chuyển sang phiên bản mới nhất.
3. **Chủ thể và ngữ cảnh phải rõ.** Khi nguồn gửi dữ liệu không khớp hồ sơ người bệnh hoặc lượt khám, đưa vào hàng chờ xử lý dữ liệu; không tự ghép theo tên.
4. **Không bắt buộc một sự kiện sử dụng phải có một lần cấp phát cục bộ.** Có thể hệ thống chỉ nhận một phần dữ liệu liên thông. Khi thiếu liên kết, thể hiện “chưa có liên kết trong dữ liệu nhận được”, không bịa bản ghi bổ sung.
5. **Chứng từ tổng không bằng sự kiện con.** Một chứng từ có ba dòng cấp phát không phải ba đơn thuốc.

Ở mức trao đổi FHIR R4, một `MedicationRequest` chỉ yêu cầu một mục thuốc. Nhiều mục có thể được biểu diễn bằng nhiều tài nguyên và có thể liên hệ qua `groupIdentifier`. Vì vậy, “đơn nhiều dòng” trên màn hình nội bộ không mặc nhiên ánh xạ thành một `MedicationRequest`. Cần ghi rõ phiên bản chuẩn và hồ sơ triển khai của tích hợp. [HL7 FHIR R4: MedicationRequest](https://hl7.org/fhir/R4/medicationrequest.html)

## 5. Bộ trường tối thiểu để truy vết hành chính

Bảng dưới đây là đề xuất dữ liệu học tập của bài, không phải lược đồ JSON FHIR và không phải một đơn đủ điều kiện sử dụng ngoài thực tế.

| Nhóm | Trường minh họa | Ý nghĩa hành chính |
|---|---|---|
| Đầu đơn | `prescriptionId`, `versionId` | Định danh hồ sơ và phiên bản |
| Ngữ cảnh | `patientRef`, `encounterRef`, `organizationRef` | Chủ thể, lượt khám nếu có và cơ sở quản lý |
| Dòng | `lineId`, `prescriptionVersionRef`, `opaqueItemRef` | Mục độc lập và liên kết đúng phiên bản; mã mục giả lập |
| Đầu vào kín | `professionalInputRef`, `sourceVersionRef` | Chỉ tham chiếu đầu vào chuyên môn do nguồn quản lý |
| Bản ghi cấp phát | `dispenseRecordId`, `lineVersionRef`, `sourceEventId` | Định danh sự kiện từ nguồn và liên kết dòng |
| Bản ghi sử dụng | `useRecordId`, `sourceRecordType`, `sourceEventId`, `lineVersionRef` nếu có | Phân biệt sự kiện cụ thể với bản khai; liên kết không được suy đoán |
| Thời gian | `sourceOccurredAt`, `receivedAt`, `recordedAt` | Thời điểm nguồn công bố sự kiện, thời điểm nhận và thời điểm lưu |
| Phiên bản | `supersedesVersionRef`, `correctionReasonCode` | Phiên bản bị thay thế và lý do điều chỉnh dữ liệu |
| Truy vết | `sourceSystemId`, `actorRef`, `auditRef` | Nguồn, tác nhân được phép và dấu vết |
| Tài chính | `chargeRef`, `payerAllocationRef` | Chỉ liên kết hồ sơ tính phí, không dùng thay trạng thái nghiệp vụ |

`sourceOccurredAt` không đồng nghĩa `receivedAt`. Một bản ghi được nhận muộn không được tự chuyển thời điểm sự kiện sang thời điểm nhập hệ thống. Nếu nguồn chỉ có độ chính xác ngày hoặc thiếu thời điểm, phải giữ độ chính xác/nhãn thiếu tương ứng, không tự điền một giờ giả tạo.

Tham chiếu chuyên môn kín không phải cách bỏ qua kiểm soát chuyên môn. Nó biểu thị giới hạn của hệ thống/bài học: nguồn có thẩm quyền chịu trách nhiệm nội dung; phần hành chính không thay thế hoặc tự sửa nội dung ấy.

## 6. Tách trạng thái nguồn, trạng thái xử lý dữ liệu và số liệu tổng hợp

### 6.1. Ba lớp không dùng chung một cột

- **Trạng thái nghiệp vụ do nguồn công bố:** lưu kèm hệ mã và phiên bản của nguồn. Hệ thống không tự công bố một sự kiện chuyên môn đã xảy ra.
- **Trạng thái xử lý dữ liệu nội bộ:** cho biết bản ghi đã nhận, chờ làm rõ liên kết, đã lưu hay đã được thay thế bởi bản sửa.
- **Chỉ số tổng hợp:** cho biết số dòng, số bản ghi hợp lệ trong tập dữ liệu hoặc số tiền còn phải thu theo quy tắc đã công bố.

Ví dụ, `dataStatus=RECORDED` chỉ nghĩa hệ thống đã lưu bản ghi; nó không tự có nghĩa sự kiện cấp phát hoặc sử dụng có trạng thái hoàn tất. Các nhãn xử lý dữ liệu minh họa dưới đây là quy ước riêng của bài:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: nhan du lieu tu nguon
    RECEIVED --> LINK_REVIEW: thieu hoac mau thuan tham chieu
    RECEIVED --> RECORDED: du dieu kien tiep nhan hanh chinh
    LINK_REVIEW --> RECORDED: co ket qua xu ly du lieu duoc phep
    RECORDED --> SUPERSEDED: nhan phien ban sua co tham chieu
    RECORDED --> VOIDED: nguon xac nhan ban ghi nham
```

Sơ đồ chỉ mô tả vòng đời **bản ghi trong hệ thống**, không mô tả quy trình kê đơn, cấp phát hay sử dụng thuốc. Cả `SUPERSEDED` và `VOIDED` đều giữ được lịch sử, lý do, phiên bản trước và thẩm quyền thay đổi. Trạng thái nguồn được bảo toàn ở trường riêng.

### 6.2. Các suy luận không hợp lệ

| Dữ kiện đang có | Suy luận sai | Cách biểu diễn đúng trong hệ thống hành chính |
|---|---|---|
| Đơn đã tiếp nhận | Tất cả dòng đã có cấp phát | Hiển thị số bản ghi cấp phát theo từng dòng |
| Một dòng có hai bản ghi cấp phát | Đã có hai sự kiện sử dụng | Hiển thị riêng dữ liệu sử dụng nhận được; có thể chưa có |
| Tiền đã thu | Sự kiện sử dụng đã xảy ra | Giữ trạng thái thu tiền trong miền tài chính |
| Không nhận được sự kiện sử dụng | Chắc chắn người bệnh chưa sử dụng | Ghi “chưa có dữ liệu sự kiện sử dụng trong phạm vi này” |
| Đã hủy một dòng | Xóa mọi lịch sử liên quan | Giữ lịch sử và trạng thái từng bản ghi theo nguồn |
| Có phiên bản kết quả mới | Tự cập nhật toàn bộ nội dung đơn cũ | Giữ phiên bản tham chiếu và liên kết thay thế nếu được cung cấp |

## 7. Tách sổ tồn trừu tượng khỏi hồ sơ và sổ tiền

Có ba phép đếm khác nhau cần trình bày riêng:

1. **Đếm hồ sơ:** bao nhiêu đơn, dòng, sự kiện từ nguồn và phiên bản.
2. **Đối chiếu tồn:** bao nhiêu `ĐVT_TỒN` biến động theo sổ kho giả lập được cấp quyền.
3. **Đối chiếu tiền:** khoản phải trả của từng bên, khoản đã nhận, khoản hoàn và khoản còn phải thu.

Đơn hoặc dòng tồn tại không làm giảm tồn. Bản ghi cấp phát cũng không được trừ tồn lần nữa nếu sổ kho đã ghi cùng sự kiện. Hệ thống phải công bố nguồn sổ tồn nào là đầu mối; các màn hình khác chỉ đọc hoặc liên kết về cùng bút toán.

Tương tự, phí liên quan đến một dòng có thể được chia cho người bệnh và bên bảo hiểm theo phân bổ đã được xác lập trong dữ liệu giả lập. Việc có tham chiếu bảo hiểm không tự chứng minh bên bảo hiểm sẽ thanh toán. Báo cáo phải tách nghĩa vụ đã xác định, tiền thực nhận, công nợ và trường hợp chờ xác định trách nhiệm.

Đối với hủy sau khi đã thu tiền, ba câu hỏi phải được đối chiếu độc lập:

- Hồ sơ nguồn công bố trạng thái nào, áp dụng cho đối tượng và phiên bản nào?
- Có chứng từ tài chính nào điều chỉnh khoản phải thu, hoàn tiền hoặc giảm công nợ?
- Có sự kiện kho độc lập nào được ghi nhận hay không?

Không lấy việc hủy để tự tạo bút toán nhập tồn hoặc khẳng định đã có hoàn tiền. Nếu dữ kiện chỉ có yêu cầu hoàn, giao diện phải ghi “chờ hoàn”, chưa ghi “đã hoàn”.

## 8. Sản phẩm mẫu: bộ đối chiếu hành chính đầu-cuối

### 8.1. Dữ kiện ban đầu

Cơ sở giả lập `ORG-DEMO-21` có hồ sơ `PAT-101`, lịch hẹn `APT-101` và lượt khám `ENC-101`. Hệ thống nhận tập hồ sơ `RX-101@v1` từ nguồn `SRC-A` với hai dòng:

| Dòng | Mã mục giả lập | Đầu vào kín | Khoản thu liên kết giả lập | Người bệnh chịu | Bên bảo hiểm chịu |
|---|---|---|---:|---:|---:|
| `RXL-101-A@v1` | `ITEM-DEMO-A` | `OPAQUE-A@v1` | 120.000 đồng | 48.000 đồng | 72.000 đồng |
| `RXL-101-B@v1` | `ITEM-DEMO-B` | `OPAQUE-B@v1` | 80.000 đồng | 32.000 đồng | 48.000 đồng |
| **Tổng** | | | **200.000 đồng** | **80.000 đồng** | **120.000 đồng** |

Các khoản này chỉ là số tiền học tập, không phải giá thuốc hay quyền lợi bảo hiểm thực tế. Trong ca, trách nhiệm từng bên đã được nguồn tài chính xác lập. Không suy ra tỷ lệ này cho ca khác.

Đã có phiếu thu `RCPT-P-01` từ người bệnh 80.000 đồng, phân bổ A 48.000 và B 32.000. Bên bảo hiểm đã chuyển 40.000 đồng, được phân bổ toàn bộ cho A qua `RCPT-I-01`; chưa có tiền bảo hiểm nhận cho B.

Tồn đầu giả lập: A là 9 `ĐVT_TỒN`; B là 7 `ĐVT_TỒN`. Không có nhập tồn, điều chỉnh hoặc trả tồn nào khác trong ca.

### 8.2. Chuỗi bản ghi được nhận

| Mốc | Dữ liệu hệ thống nhận/ghi | Phạm vi tác động hành chính |
|---|---|---|
| `T0` | `RX-101@v1`, hai dòng A và B, nguồn và phiên bản đầy đủ | Lưu đầu đơn và hai dòng; không tự phát sinh bản ghi cấp phát hoặc sử dụng |
| `T1` | `DSP-101-A1` liên kết A; sổ kho nguồn có `STK-01` xuất 2 `ĐVT_TỒN` của A | Lưu bản ghi; chỉ đối chiếu một biến động tồn `STK-01` |
| `T2` | `DSP-101-A2` liên kết A; sổ kho nguồn có `STK-02` xuất 1 `ĐVT_TỒN` của A | A có hai bản ghi cấp phát độc lập; chưa có dữ liệu sử dụng |
| `T3` | Nguồn gửi lại đúng `DSP-101-A2`, cùng mã sự kiện, cùng phiên bản và nội dung | Nhận diện gửi lại; không thêm sự kiện hay bút toán kho |
| `T4` | Nguồn có thẩm quyền công bố B bị hủy khi chưa có bản ghi cấp phát; tài chính lập điều chỉnh giảm 80.000 đồng và xác nhận hoàn người bệnh 32.000 đồng | Giữ B trong lịch sử; liên kết chứng từ giảm khoản thu và chứng từ hoàn; không đổi tồn B |
| `T5` | Nhận `USE-101-X`, loại bản khai được báo cáo từ `SRC-B`, chỉ tham chiếu A | Lưu ở nhóm bản khai; không tính thành sự kiện sử dụng cụ thể |

Tại `T5`, dữ liệu có **một đơn, hai dòng, hai bản ghi cấp phát của A, một bản khai và không có bản ghi sự kiện sử dụng cụ thể**. Đây là đếm dữ liệu nhận được, không phải kết luận về tình trạng hoặc hành vi thực tế của người bệnh.

Mã `USE-101-X` chỉ minh họa định danh nội bộ; loại bản ghi mới quyết định nó thuộc nhóm bản khai. Thiết kế tốt nên dùng nhãn rõ trên giao diện để người dùng không dựa vào tiền tố mã mà đoán nội dung.

### 8.3. Đối chiếu tồn

```text
A: tồn cuối = 9 - 2 - 1 = 6 ĐVT_TỒN
B: tồn cuối = 7             = 7 ĐVT_TỒN
```

Bản gửi lại ở `T3` không tạo lần xuất thứ ba. Hủy B và hoàn tiền ở `T4` không làm B tăng thành 8 hoặc giảm thành 6. Bản khai ở `T5` không làm thay đổi tồn. Không có phép quy đổi từ các con số tồn này sang mức sử dụng cho người bệnh.

### 8.4. Đối chiếu tiền sau khi hủy B và hoàn đã xác nhận

| Chỉ tiêu | Người bệnh | Bên bảo hiểm | Tổng |
|---|---:|---:|---:|
| Trách nhiệm ban đầu | 80.000 | 120.000 | 200.000 |
| Giảm trách nhiệm do hủy B | 32.000 | 48.000 | 80.000 |
| Trách nhiệm còn lại | 48.000 | 72.000 | 120.000 |
| Tiền đã nhận ban đầu | 80.000 | 40.000 | 120.000 |
| Tiền đã hoàn được xác nhận | 32.000 | 0 | 32.000 |
| Tiền nhận ròng | 48.000 | 40.000 | 88.000 |
| Còn phải thu | 0 | 32.000 | 32.000 |

Kiểm tra cân đối: `200.000 - 80.000 = 120.000`; `120.000 - 32.000 = 88.000` tiền nhận ròng; `88.000 + 32.000 = 120.000` trách nhiệm còn lại. Không hoàn cho bảo hiểm ở nhánh này vì chưa nhận tiền bảo hiểm cho B. Giảm công nợ 48.000 đồng khác với hoàn tiền 48.000 đồng.

Nếu chứng từ hoàn mới ở trạng thái yêu cầu, bảng phải tách khoản phải hoàn 32.000 đồng; chưa được trình bày 88.000 đồng là tiền nhận ròng thực tế. Bài đang dùng nhánh **đã có xác nhận hoàn**.

### 8.5. Những ngoại lệ cùng ngữ cảnh cần kiểm chứng

- **Đặt trùng lịch:** `APT-102` được gửi cho cùng hồ sơ và khung nguồn lực với `APT-101`. Miền lịch hẹn đánh dấu xung đột theo quy tắc đặt lịch; không vì vậy tự tạo hoặc hủy `RX-101`.
- **Hồ sơ trùng:** `PAT-102` bị nghi là bản trùng `PAT-101`. Trước quyết định gộp có người có thẩm quyền phê duyệt, các tham chiếu vẫn riêng và không sao chép sự kiện để “bổ sung cho đủ”. Sau quyết định giả lập `MERGE-01`, hệ thống giữ ánh xạ định danh và nhật ký; truy vấn hợp nhất không đếm lại cùng sự kiện nguồn.
- **Kết quả được sửa:** nguồn kết quả công bố `RES-101@v2` thay thế `RES-101@v1`. Hệ thống giữ cả lịch sử và thông báo dữ liệu liên quan; không tự sửa `OPAQUE-A@v1`, `RX-101@v1`, bản ghi kho hoặc các khoản thu.
- **Cùng mã sự kiện nhưng khác nội dung:** nếu một bản gửi lại tự nhận là cùng phiên bản nhưng dữ liệu khác, lưu dấu vết xung đột và đưa vào hàng chờ làm rõ dữ liệu. Không coi là một sự kiện mới và không âm thầm ghi đè.
- **Bản ghi sử dụng thiếu dòng liên quan:** giữ nguồn và nhãn thiếu liên kết theo phạm vi tiếp nhận đã thỏa thuận; không ghép về “lần cấp phát gần nhất”.

### 8.6. Bộ đầu ra và tiêu chí nghiệm thu

Sản phẩm bàn giao của ca là bộ đối chiếu tại `T5`: sổ liên kết ở mức phiên bản, bảng đếm hồ sơ, bảng tồn tại mục 8.3, bảng tiền tại mục 8.4 và nhật ký ngoại lệ. Không có phần đầu ra chuyên môn hoặc hướng dẫn thực hiện cấp phát/sử dụng.

| Thành phần đầu ra | Nội dung chốt tại `T5` | Dấu vết phải tra được |
|---|---|---|
| Sổ liên kết | `RX-101@v1` gắn `PAT-101`, `ENC-101`; A/B giữ mã dòng độc lập; A giữ `OPAQUE-A@v1` | Nguồn, phiên bản, thời điểm tiếp nhận và tác nhân xử lý dữ liệu |
| Bảng đếm | 1 đơn, 2 dòng còn trong lịch sử; 2 bản ghi cấp phát; 1 bản khai; 0 bản ghi sự kiện sử dụng cụ thể | `DSP-101-A1`, `DSP-101-A2`; loại bản ghi của `USE-101-X` là bản khai |
| Đối chiếu tồn | A = 6, B = 7 `ĐVT_TỒN` | Chỉ `STK-01`, `STK-02`; bản gửi lại `T3` không sinh biến động |
| Đối chiếu tiền | Trách nhiệm còn 120.000; nhận ròng 88.000; phải thu bảo hiểm 32.000 đồng | `RCPT-P-01`, `RCPT-I-01`, chứng từ giảm và chứng từ xác nhận hoàn của `T4` |
| Ngoại lệ dữ liệu | Hủy B giữ lịch sử; dữ liệu gửi lại và bản khai có nhãn riêng | Lý do, thẩm quyền, đối tượng/phiên bản bị tác động; không mở đầu vào kín |

Bốn lựa chọn thiết kế giải thích tính nhất quán của bộ đầu ra:

1. **Chốt mức hạt trước khi nối:** bảng đếm dựa trên sự kiện đã khử gửi lại; bảng tiền dựa trên chứng từ và phân bổ. Nhờ vậy hai bản ghi cấp phát của A không nhân đôi tiền của A.
2. **Giữ liên kết phiên bản thay vì tra “mới nhất”:** A tiếp tục trỏ `OPAQUE-A@v1`; bản sửa kết quả không làm đổi quá khứ. Có thể giải thích dữ liệu mà báo cáo đã dùng ở thời điểm chốt.
3. **Tách giảm trách nhiệm khỏi tiền hoàn:** hủy B giảm trách nhiệm người bệnh 32.000 và bảo hiểm 48.000; chỉ phần người bệnh đã thu mới có hoàn xác nhận trong ca. Vì vậy không ghi nhầm hoàn bảo hiểm 48.000 đồng.
4. **Giữ ranh giới nguồn và quyền:** người đối chiếu chỉ đọc loại, mã và liên kết được cấp. Khi thiếu sự kiện sử dụng hoặc thiếu liên kết, hệ thống nêu phần chưa biết thay vì diễn giải nội dung kín.

| Mã | Given: dữ kiện đã có | When: đầu vào/thao tác kiểm thử | Then: kết quả hành chính cần đạt |
|---|---|---|---|
| AC-01 | Đã lưu `DSP-101-A2` và liên kết `STK-02` ở `T2` | Nhận lại nguyên vẹn ở `T3` | Vẫn 2 bản ghi cấp phát, A vẫn 6; chỉ thêm dấu tiếp nhận nếu chính sách yêu cầu |
| AC-02 | B chưa có bản ghi cấp phát; đã thu người bệnh 32.000 cho B | Nhận dữ kiện hủy, giảm trách nhiệm và xác nhận hoàn ở `T4` | B còn trong lịch sử; tồn B vẫn 7; nhận ròng người bệnh còn 48.000; công nợ bảo hiểm còn 32.000 |
| AC-03 | Đã có hai bản ghi cấp phát của A | Nhận `USE-101-X` có loại bản khai | Bảng đếm bản khai tăng lên 1, sự kiện sử dụng cụ thể vẫn 0; nhãn không khẳng định hành vi thực tế |
| AC-04 | Cùng nguồn, loại, mã sự kiện và phiên bản đã lưu | Nhận nội dung khác dưới cùng khóa | Gắn xung đột, giữ cả dấu tiếp nhận để làm rõ; không ghi đè bản đã chốt hoặc sinh thêm tồn/tiền |
| AC-05 | Báo cáo có liên kết `RES-101@v1`; nguồn công bố `RES-101@v2` | Tra lại báo cáo trước sửa | Vẫn truy ra v1 và quan hệ thay thế; không tự đổi `RX-101@v1`, đầu vào kín hay chứng từ |

Nhánh biên về **hoàn đang chờ**: nếu `T4` chỉ có yêu cầu hoàn, trách nhiệm vẫn giảm theo chứng từ đã xác lập nhưng tiền nhận thực tế chưa giảm. Báo cáo phải ghi tiền nhận hiện có 120.000 đồng, phải hoàn người bệnh 32.000 đồng và phải thu bảo hiểm 32.000 đồng; cân đối khi đó là `120.000 + 32.000 - 32.000 = 120.000`. Chỉ sau xác nhận hoàn mới chuyển sang bảng nhận ròng 88.000 đồng ở mục 8.4.

## 9. Quyền truy cập và trách nhiệm dữ liệu

Quyền cần xét đồng thời vai trò, cơ sở, quan hệ công việc với hồ sơ và mục đích truy cập. Ma trận dưới là phương án minh họa, không phải quy định pháp lý hoặc phân quyền mặc định của mọi cơ sở.

| Vai trò hệ thống | Được thấy hoặc thực hiện trong phạm vi được cấp | Không được mặc định làm |
|---|---|---|
| Tiếp nhận | Định danh hành chính, lịch hẹn, lượt khám và nhãn có hồ sơ liên quan | Xem toàn bộ đầu vào chuyên môn kín, tự gộp hồ sơ hoặc sửa dòng |
| Nhóm quản trị dữ liệu được ủy quyền | Xử lý ánh xạ, nguồn, mã và xung đột dữ liệu có nhật ký | Tự diễn giải hoặc thay nội dung chuyên môn |
| Hệ thống nguồn có thẩm quyền | Công bố bản ghi/phiên bản thuộc phạm vi được tích hợp | Ghi đè lịch sử của hệ thống khác không qua hợp đồng dữ liệu |
| Nhân sự đối chiếu kho được cấp quyền | Mã tham chiếu và biến động tồn trừu tượng cần cho đối chiếu | Tạo sự kiện sử dụng từ số tồn hoặc số cấp phát |
| Thu ngân/kế toán | Khoản thu, phân bổ trách nhiệm, chứng từ thu, giảm và hoàn | Sửa trạng thái chuyên môn để khớp tiền; truy cập phần không cần cho thanh toán |
| Nhân sự đối chiếu bảo hiểm | Dữ liệu tối thiểu phục vụ trách nhiệm chi trả trong hồ sơ được phân công | Coi khoản đã phân bổ là đã nhận tiền hoặc chia sẻ toàn bộ hồ sơ |
| Kiểm toán viên được phân quyền | Lịch sử truy cập, phiên bản và chứng từ trong phạm vi kiểm tra | Chỉnh sửa sự kiện hoặc xuất dữ liệu ngoài phạm vi được cho phép |

Nhật ký cần phân biệt người/nguồn phát sinh bản ghi với người vận hành thao tác tiếp nhận dữ liệu. Những lần xem, sửa liên kết, gộp định danh, thay thế phiên bản, xuất dữ liệu và điều chỉnh tài chính đều cần dấu vết thích hợp. Thu hồi quyền không xóa dấu vết lịch sử.

Màn hình thu ngân có thể hiển thị “có dữ liệu cấp phát liên quan” cùng mã cần đối chiếu, thay vì mở toàn bộ hồ sơ chi tiết. Quyền xem tài chính không kéo theo quyền xem mọi dữ liệu sử dụng hoặc kết quả.

## 10. Quy tắc tiếp nhận, phiên bản và báo cáo

### 10.1. Nhận lại dữ liệu không làm tăng số sự kiện

Định danh chống ghi lặp nên có phạm vi nguồn, chẳng hạn `(sourceSystemId, recordType, sourceEventId, sourceVersion)`. Khóa này phân biệt sự kiện ở hai nguồn khác nhau và tách phiên bản sửa khỏi bản gửi lại nguyên vẹn. Quy tắc hợp nhất nguồn phải được xác lập riêng; không mặc nhiên hai nguồn gửi cùng chuỗi mã là cùng một sự kiện.

Một thông điệp gửi lại nguyên vẹn chỉ tạo dấu vết tiếp nhận bổ sung nếu cần. Khi có phiên bản sửa hợp lệ từ nguồn, giữ bản cũ và quan hệ thay thế. Báo cáo hiện tại chọn phiên bản có hiệu lực theo quy tắc đã công bố; báo cáo lịch sử có thể tái dựng dữ liệu đã biết tại thời điểm chốt.

### 10.2. Không nhân bản số liệu khi nối bảng

Giả sử A có hai bản ghi cấp phát và hai bản ghi phân bổ tài chính. Nếu nối trực tiếp hai tập theo mã dòng, kết quả có thể thành bốn hàng. Cộng tiền hoặc đếm cấp phát trên bốn hàng đó làm sai cả hai chỉ tiêu.

Thiết kế báo cáo cần chốt mức hạt trước: một hàng cho đơn, dòng, sự kiện hay chứng từ. Tổng hợp từng tập về đúng mức hạt trước khi liên kết. Không khắc phục bằng cách bỏ bừa các hàng có cùng số tiền vì hai chứng từ khác nhau có thể có cùng giá trị.

### 10.3. Các chỉ tiêu phải có tên và mẫu số rõ ràng

- “Số đơn có ít nhất một bản ghi cấp phát hợp lệ trong dữ liệu” khác “số bản ghi cấp phát”.
- “Số dòng bị hủy theo nguồn” khác “số khoản thu đã được hoàn”.
- “Số bản khai về sử dụng” tách khỏi “số bản ghi sự kiện sử dụng cụ thể”.
- “Chưa nhận dữ liệu sử dụng” là độ phủ dữ liệu, không phải chỉ số khẳng định chưa sử dụng.
- “Công nợ bên bảo hiểm” chỉ gồm phần trách nhiệm đang xác định theo trạng thái đối chiếu được công bố, không gộp các khoản chờ xác định mà không chú thích.

Mỗi chỉ tiêu cần kèm phạm vi cơ sở, thời gian nghiệp vụ/thời gian nhận, quy tắc phiên bản và cách xử lý bản ghi nhầm. Thay đổi định nghĩa chỉ tiêu cũng cần phiên bản để giải thích chênh lệch báo cáo.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong ca giả lập | Cách sửa mô hình yêu cầu |
|---|---|---|
| Dùng một bảng có một trạng thái cho tất cả | Hủy B làm A mất lịch sử hoặc bị coi là chưa có cấp phát | Tách đầu đơn, dòng, sự kiện nguồn và phân bổ tiền |
| Dùng số thứ tự màn hình làm mã dòng | Đổi thứ tự khiến `DSP-101-A1` trỏ sai dòng | Dùng mã dòng ổn định và liên kết phiên bản |
| Trừ kho khi nhận đơn rồi trừ tiếp khi nhận sự kiện | Tồn A bị giảm hai lần | Chỉ định một sổ tồn đầu mối, liên kết cùng mã biến động |
| Tạo sự kiện sử dụng từ bản ghi cấp phát | Báo cáo có sự kiện không có nguồn xác nhận | Chỉ nhận từng loại bản ghi từ nguồn và ghi rõ loại |
| Xóa B sau khi hủy | Không đối chiếu được thu 32.000 đồng và chứng từ hoàn | Giữ B và lịch sử; liên kết chứng từ điều chỉnh |
| Đồng nhất giảm công nợ với hoàn tiền | Báo hoàn cho bảo hiểm khi chưa nhận tiền cho B | Tách trách nhiệm, tiền thực nhận, hoàn và phải thu |
| Gộp người bệnh bằng tên giống nhau | Ghép sai lịch sử hoặc nhân đôi sự kiện | Chờ phê duyệt gộp, giữ mã cũ, ánh xạ và nhật ký |
| Lấy phiên bản mới nhất cho mọi liên kết cũ | Không giải thích được báo cáo đã chốt | Lưu tham chiếu phiên bản và thời điểm dữ liệu được biết |

## Bài thực hành

### Bài A: phân loại và đếm

Dùng đúng ca `RX-101` đến `T5`, không thêm giả định chuyên môn:

1. Liệt kê mã đơn, hai mã dòng, hai bản ghi cấp phát và bản khai được báo cáo.
2. Đếm số bản ghi sự kiện sử dụng cụ thể đã nhận. Viết một nhãn giao diện không suy diễn về thực tế sử dụng.
3. Giải thích vì sao `T3` không làm tăng số bản ghi cấp phát hoặc giảm tồn thêm một lần.
4. Tính tồn cuối A, B và công nợ còn lại của từng bên.
5. Nếu chỉ mới có yêu cầu hoàn 32.000 đồng thay vì xác nhận hoàn, phần nào của báo cáo tiền phải thay đổi cách trình bày?

### Bài B: thiết kế truy vết dữ liệu

Một nhánh độc lập, không cộng vào ca A: hệ thống nhận bản ghi `DSP-X@v1`, rồi bản sửa `DSP-X@v2` có tham chiếu thay thế v1. Cả hai cùng trỏ một dòng giả lập. Nguồn không gửi sự kiện sử dụng. Hãy chỉ ra:

- Những liên kết tối thiểu để tra được cả bản cũ và bản mới.
- Cách đếm bản ghi hiện hành so với số phiên bản đã lưu.
- Dữ kiện còn thiếu trước khi kết luận về tác động kho, tiền hoặc sử dụng.

### Bài C: xử lý gửi lại và xung đột dữ liệu

Ca độc lập, không cộng vào A/B: dòng `RXL-C@v1` có tồn đầu 10 `ĐVT_TỒN`. Nguồn `SRC-C` đã công bố `DSP-C1@v1` liên kết bút toán xuất `STK-C1` là 2 `ĐVT_TỒN`. Sau đó nhận lại nguyên vẹn cùng bản ghi. Lần nhận tiếp theo vẫn mang cùng nguồn, loại, mã và phiên bản nhưng thay tham chiếu từ `STK-C1` sang `STK-C9`; chưa có chứng từ kho mới hay bản sửa hợp lệ. Nguồn không gửi sự kiện sử dụng hoặc dữ kiện tiền.

Yêu cầu đầu ra: lập bảng cho ba lần nhận gồm xử lý dữ liệu, số sự kiện được tính và tồn cuối; viết quy tắc phân biệt gửi lại nguyên vẹn với xung đột. Nêu rõ điều chưa được kết luận về tiền và sử dụng.

### Bài D: thiết kế báo cáo tối thiểu theo quyền

Ca độc lập: `PAT-D1` và `PAT-D2` bị nghi trùng nhưng chưa có phê duyệt gộp. Người dùng thu ngân `CASH-D` chỉ được xem dữ liệu thanh toán tại `ORG-D` cho hồ sơ được phân công. Hồ sơ `PAT-D1` có khoản phải trả đã xác lập 150.000 đồng: người bệnh 60.000, bảo hiểm 90.000; người bệnh đã nộp đủ, bảo hiểm chưa trả. Có hai bản ghi cấp phát nguồn khác nhau thuộc cùng một dòng, không phải bản gửi lại. Chưa có điều chỉnh, hoàn tiền hay dữ kiện tồn. `RES-D@v2` được nguồn công bố thay v1; liên kết cũ của dòng là v1. `CASH-D` yêu cầu mở đầu vào kín và gộp hai hồ sơ để xuất báo cáo.

Yêu cầu đầu ra: thiết kế một hàng tổng hợp tài chính không bị nhân đôi và ghi số bản ghi cấp phát riêng; quyết định cho phép/từ chối từng yêu cầu mở nội dung kín, gộp hồ sơ và tra thanh toán. Viết ba tiêu chí Given–When–Then cho phân quyền, chưa gộp và truy vết phiên bản; chỉ ra dữ kiện còn thiếu để kết luận tồn/sử dụng.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài A–D sau khi tự làm</summary>

**Bài A:** Có một đơn `RX-101`, hai dòng A/B; hai bản ghi `DSP-101-A1`, `DSP-101-A2`; một bản khai `USE-101-X`. Không có bản ghi sự kiện sử dụng cụ thể trong dữ liệu nhận được. Có thể hiển thị: “Chưa có dữ liệu sự kiện sử dụng cụ thể từ các nguồn trong phạm vi tra cứu; có một bản khai riêng”.

`T3` có cùng nguồn, loại, mã sự kiện, phiên bản và nội dung như bản đã nhận nên không tạo sự kiện mới. Tồn A là 6, B là 7 `ĐVT_TỒN`. Công nợ còn lại: người bệnh 0; bên bảo hiểm 32.000 đồng. Khi hoàn mới chỉ là yêu cầu, tiền đã nhận thực tế vẫn 120.000 đồng; cần thể hiện khoản phải hoàn 32.000 đồng riêng, chưa trình bày 88.000 đồng là tiền nhận ròng đã thực hiện.

**Bài B:** Cần mã nguồn, mã sự kiện, phiên bản, liên kết dòng/phiên bản dòng, quan hệ v2 thay thế v1, dấu thời gian và dấu vết tiếp nhận. Nếu v2 là phiên bản hiện hành theo quy tắc đã công bố thì có một bản ghi hiện hành và hai phiên bản lưu. Không có căn cứ tự thêm sự kiện sử dụng. Muốn giải thích kho hoặc tiền phải có liên kết và dữ liệu sổ tương ứng từ nguồn, không suy ra chỉ từ việc có bản sửa.


**Bài C:** Lần 1 ghi nhận 1 sự kiện, liên kết một bút toán xuất 2 nên tồn đối chiếu là 8 `ĐVT_TỒN`. Lần 2 là gửi lại nguyên vẹn, vẫn 1 sự kiện và tồn 8. Lần 3 là xung đột nội dung dưới cùng khóa, đưa vào hàng chờ và giữ dấu vết, không tính thêm sự kiện hoặc tự dùng `STK-C9`; số đã chốt vẫn 1 và tồn vẫn 8 theo sổ đã có. Khóa nhận dạng gồm nguồn, loại, mã và phiên bản; sau khi khớp khóa còn phải so nội dung để phân biệt gửi lại với xung đột. Không có dữ kiện tiền hoặc sử dụng nên không suy ra đã thanh toán hay đã sử dụng từ số tồn.

**Bài D:** Hàng tài chính là trách nhiệm 150.000, người bệnh nhận 60.000/còn phải thu 0, bảo hiểm nhận 0/còn phải thu 90.000; số bản ghi cấp phát là 2 ở chỉ tiêu riêng. Không nhân 150.000 thành 300.000 khi nối hai bản ghi. Cho tra thanh toán của `PAT-D1` trong phạm vi phân công, từ chối mở đầu vào kín và từ chối gộp vì vai trò chưa được cấp quyền, đồng thời chưa có phê duyệt gộp.

Ba tiêu chí mẫu: (1) Given `CASH-D` chỉ có quyền thanh toán, When yêu cầu mở đầu vào kín, Then từ chối và lưu dấu truy cập theo chính sách, không trả nội dung; (2) Given nghi trùng chưa được phê duyệt, When yêu cầu báo cáo, Then giữ hai định danh riêng và chỉ trả hồ sơ thuộc phạm vi được cấp, không sao chép sự kiện để hợp nhất; (3) Given liên kết cũ là `RES-D@v1` và đã có v2, When tra dấu vết của dòng cũ, Then vẫn truy được tham chiếu v1 và quan hệ thay thế qua quyền tra cứu phù hợp, không tự cập nhật nội dung dòng. Chưa có sổ kho và chưa có bản ghi sự kiện sử dụng nên không kết luận tồn hoặc hành vi sử dụng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không dùng một trạng thái duy nhất cho đơn, dòng, dữ liệu cấp phát và tiền đã nhận?
2. Một `MedicationRequest` trong FHIR R4 có mặc nhiên là cả đơn nhiều dòng trên màn hình nội bộ không? Vì sao phải chốt phiên bản chuẩn?
3. Bản khai được báo cáo và bản ghi sự kiện sử dụng cụ thể khác nhau ở điều gì khi đếm dữ liệu?
4. Khi `receivedAt` muộn hơn `sourceOccurredAt`, thời điểm nào giúp tái dựng dữ liệu đã biết tại lúc chốt báo cáo?
5. Vì sao cùng mã sự kiện và phiên bản vẫn chưa đủ để coi mọi lần nhận là gửi lại nguyên vẹn?
6. Hủy một dòng đã thu tiền có tự tạo hoàn tiền và bút toán nhập tồn không? Cần thêm bằng chứng nào?

<details>
<summary>Mở đáp án 6 câu tự kiểm tra</summary>

1. Các đối tượng có phạm vi và vòng đời độc lập: một dòng bị hủy không làm mất lịch sử dòng khác, còn tiền nhận phụ thuộc chứng từ riêng. Trạng thái tổng hợp phải kèm quy tắc tính, không thay trạng thái nguồn hoặc chứng từ.
2. Không. FHIR R4 cho phép mỗi `MedicationRequest` yêu cầu một mục; hồ sơ nội bộ nhiều dòng cần quy tắc ánh xạ các tài nguyên liên quan. Phải chốt phiên bản chuẩn và hồ sơ triển khai để không áp nhầm cấu trúc/trường của phiên bản khác. [HL7 FHIR R4: MedicationRequest](https://hl7.org/fhir/R4/medicationrequest.html)
3. Bản khai là thông tin được báo cáo hoặc tổng hợp, không tự là bản ghi một sự kiện cụ thể. Phải đếm riêng theo loại và nguồn; không suy từ một bản khai ra số sự kiện đã xảy ra. [HL7 FHIR R4: MedicationStatement](https://hl7.org/fhir/R4/medicationstatement.html)
4. Cần cả thời gian nguồn và thời gian nhận/lưu. `sourceOccurredAt` mô tả mốc nghiệp vụ, còn `receivedAt` cùng `recordedAt` cho biết dữ liệu đã có trong hệ thống khi nào; chỉ dùng mốc nguồn có thể đưa dữ liệu nhận muộn vào báo cáo lịch sử như thể đã biết từ trước.
5. Còn phải khớp phạm vi nguồn, loại bản ghi và nội dung. Cùng khóa nhưng nội dung khác là xung đột cần làm rõ, không phải căn cứ ghi đè hoặc thêm sự kiện mới.
6. Không. Cần chứng từ xác nhận hoàn để giảm tiền nhận ròng và sự kiện kho hợp lệ riêng để thay đổi tồn; dữ kiện hủy chỉ tác động đúng đối tượng và trách nhiệm được nguồn xác lập. Yêu cầu hoàn chưa hoàn tất phải trình bày là khoản phải hoàn.

</details>

## Checklist trước khi xuất bản

- [ ] Tách mã đầu đơn, mã dòng, mã sự kiện nguồn và phiên bản; không dùng số thứ tự màn hình làm khóa.
- [ ] Phân biệt rõ hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả; có nhánh đặt trùng lịch không tự sửa đơn.
- [ ] Hai sơ đồ chỉ mô tả dữ liệu hành chính, mỗi sơ đồ có ít nhất năm thực thể/trạng thái liên quan và không chứa bước chuyên môn.
- [ ] Bản ghi cấp phát không tự sinh sự kiện sử dụng; bản khai có loại và chỉ tiêu đếm riêng.
- [ ] Gửi lại nguyên vẹn không tăng đếm, tồn hoặc tiền; cùng khóa khác nội dung đi vào hàng chờ có dấu vết.
- [ ] Hủy sau thu tiền giữ lịch sử; bảng tiền tách trách nhiệm, khoản đã nhận, hoàn xác nhận, phải hoàn và còn phải thu.
- [ ] Kiểm chứng số liệu ca chính: A = 6, B = 7; nhận ròng 88.000 và phải thu bảo hiểm 32.000 đồng ở nhánh đã xác nhận hoàn.
- [ ] Chỉ lấy biến động tồn từ sổ được chỉ định; không quy đổi `ĐVT_TỒN` thành thông tin sử dụng thực tế.
- [ ] Gộp hồ sơ cần phê duyệt và ánh xạ có nhật ký; bản sửa kết quả giữ v1/v2, không tự sửa đầu vào kín hoặc chứng từ.
- [ ] Kiểm thử phân quyền theo vai trò/cơ sở/phân công; thu ngân không mở đầu vào chuyên môn kín và không tự gộp hồ sơ.
- [ ] Mỗi bài A–D và mỗi câu 1–6 có đáp án riêng, khớp dữ kiện và được ẩn trong thẻ chi tiết.
- [ ] Tài liệu chỉ dùng mã giả lập, nguồn chuẩn được ghi rõ phiên bản; không có thuốc thật, liều, đường dùng hoặc hướng dẫn kê/cấp/sử dụng.

## 11. Kết luận

Giữ ranh giới giữa đơn, dòng, lần cấp phát và sự kiện sử dụng giúp hệ thống trả lời đúng bốn câu hỏi: hồ sơ nào, mục nào, sự kiện cung ứng nào và dữ liệu sự kiện sử dụng nào đã được nguồn ghi nhận. Việc phân biệt này phải đi cùng định danh ổn định, phiên bản, nguồn, phân quyền và cách đếm nhất quán.

Trong mọi trường hợp, hồ sơ đã thu tiền không tự chứng minh đã cấp phát; dữ liệu cấp phát không tự chứng minh đã sử dụng; hủy một dòng không xóa lịch sử và không tự hoàn tiền hay đổi tồn. Hệ thống hành chính có trách nhiệm biểu diễn đúng dữ liệu và phần chưa biết, không thay thế quyết định chuyên môn.


## Tài liệu tham khảo

Các tài liệu dưới đây là đặc tả trao đổi dữ liệu **FHIR R4 v4.0.1**; bài chỉ dùng để phân biệt loại tài nguyên, phạm vi hồ sơ và liên kết. Không dùng các phần nội dung chuyên môn của đặc tả làm hướng dẫn thao tác trong bài.

1. [HL7 FHIR R4: MedicationRequest](https://hl7.org/fhir/R4/medicationrequest.html) — Tra phạm vi tài nguyên một mục, liên kết nhóm `groupIdentifier` và ranh giới giữa yêu cầu với sự kiện; dùng đối chiếu mô hình đầu đơn/dòng nội bộ.
2. [HL7 FHIR R4: MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html) — Tra định danh và liên kết `authorizingPrescription` để phân biệt bản ghi cung ứng với yêu cầu hoặc dữ liệu sử dụng.
3. [HL7 FHIR R4: MedicationAdministration](https://hl7.org/fhir/R4/medicationadministration.html) — Tra ranh giới tài nguyên sự kiện và các tài nguyên liên quan; không lấy sự hiện diện của bản ghi cấp phát làm bằng chứng về sự kiện này.
4. [HL7 FHIR R4: MedicationStatement](https://hl7.org/fhir/R4/medicationstatement.html) — Tra phạm vi bản khai/thông tin được báo cáo hoặc tổng hợp, tách khỏi bản ghi sự kiện cụ thể khi lập chỉ tiêu hành chính.
