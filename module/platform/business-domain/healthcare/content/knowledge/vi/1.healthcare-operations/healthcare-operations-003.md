# Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả

> **Trọng tâm bài học:** Phân biệt năm đối tượng hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả theo mã, quan hệ và vòng đời riêng. **Nguyên tắc cốt lõi:** Mọi thay đổi phải tác động đúng đối tượng, giữ nguồn gốc và được kiểm soát quyền; trạng thái vận hành không thay thế trạng thái kết quả hoặc nghĩa vụ viện phí.

## Mục tiêu học tập

- Phân loại đúng năm đối tượng trong một hành trình ngoại trú và truy liên kết từ phiên bản kết quả về đúng người bệnh.
- Mô hình hóa quan hệ giữa lịch hẹn, lượt khám, chỉ định, kết quả và lớp tài chính mà không dùng chung một trạng thái hoàn tất.
- Kiểm chứng đặt trùng lịch và tiếp nhận gửi lại để không sinh thêm lịch xác nhận hoặc lượt khám ngoài ý muốn.
- Thiết kế quy tắc gộp hồ sơ, hủy dịch vụ đã thu và sửa kết quả có lịch sử, điều kiện quyền và nhánh thất bại rõ ràng.
- Tính nghĩa vụ hiện hành, thu ròng và phần còn phải thu của từng bên chi trả từ dữ kiện giả lập, không suy đoán quyền lợi bảo hiểm.

## 1. Vì sao năm khái niệm này không thể dùng thay nhau?

Trong bản đồ vận hành một cơ sở y tế, câu “người bệnh đã có hồ sơ” chưa cho biết họ đã đặt lịch, đã đến tiếp nhận, đã được yêu cầu thực hiện dịch vụ hay đã có kết quả. Mỗi thông tin đó thuộc một đối tượng nghiệp vụ khác nhau, có mã, thời điểm phát sinh, người chịu trách nhiệm và vòng đời riêng.

Bài học này thuộc phạm vi phân tích nghiệp vụ y tế của `BUSINESS_DOMAIN_HEALTHCARE`: nối được hành trình đặt lịch, tiếp nhận, khám, chỉ định dịch vụ, trả kết quả, cấp phát thuốc và viện phí mà không trộn dữ liệu. Nội dung chỉ mô tả vận hành; không hướng dẫn chẩn đoán, lựa chọn dịch vụ chuyên môn hoặc điều trị. Các tên, mã, thời gian, mức phí và quy tắc kiểm chứng bên dưới đều là giả lập, không phải quy định áp dụng cho mọi cơ sở.

Sau bài học, người học cần giải thích được:

- Người bệnh là ai, đang có lịch nào và thực tế đã phát sinh lượt khám nào?
- Dịch vụ được yêu cầu trong lượt nào, đã thực hiện đến đâu và kết quả nào đang có hiệu lực?
- Khi hủy, gộp hoặc điều chỉnh một đối tượng, những đối tượng nào phải giữ nguyên?
- Ai được xem hoặc thay đổi dữ liệu, ai chịu phần viện phí và bằng chứng nào chứng minh được việc đó?

## 2. Định nghĩa và ranh giới dữ liệu

### 2.1. Hồ sơ người bệnh: trục định danh theo thời gian

**Hồ sơ người bệnh** là điểm quy chiếu để nhận biết một người trong phạm vi hệ thống của cơ sở, liên kết dữ liệu hành chính và những lần sử dụng dịch vụ của họ theo thời gian. Hồ sơ có thể tồn tại trước lần khám đầu tiên và tiếp tục tồn tại sau khi nhiều lượt khám đã kết thúc.

Trong bài này, `patient_id` là khóa nội bộ ổn định; `patient_code` là mã hồ sơ hiển thị cho nhân viên. Cơ sở có thể có nhiều hệ thống hoặc mã cũ, vì vậy không mặc định mã hồ sơ là mã định danh toàn ngành. Số điện thoại, họ tên, giấy tờ hay thông tin người liên hệ là thuộc tính đối chiếu, không nên dùng thay khóa nội bộ.

Cần phân biệt hồ sơ người bệnh theo nghĩa trục dữ liệu trong bài với hồ sơ bệnh án hoặc tài liệu chuyên môn được lập theo một đợt chăm sóc. Việc tạo một bản ghi người bệnh không có nghĩa mọi tài liệu chuyên môn của một lượt đã được lập đủ.

Ví dụ: `P-001 / NB-0001` được đăng ký ngày 02/06. Người này có thể có ba lịch hẹn và hai lượt khám trong tháng, vẫn chỉ quy về một người bệnh đã được xác minh. Hai người cùng tên không vì thế trở thành một hồ sơ.

### 2.2. Lịch hẹn: cam kết dự kiến về thời gian và nguồn lực

**Lịch hẹn** ghi nhận kế hoạch người bệnh sẽ sử dụng một dịch vụ hoặc đến một điểm tiếp nhận tại thời điểm nhất định. Nó có thể giữ chỗ cho người thực hiện, phòng hoặc thiết bị theo quy tắc cơ sở. Lịch hẹn không phải bằng chứng người bệnh đã đến, đã được khám hay đã thanh toán.

Ví dụ: `A-101` giữ khung 08:00–08:30 ngày 12/06/2030 cho `P-001` tại phòng `R-01`. Khi người bệnh đổi lịch, cần xác định đây là sửa khung giờ có lưu vết hay hủy lịch cũ và tạo lịch mới có liên kết. Không tự sinh một lượt khám chỉ vì lịch đã được xác nhận.

Một số cơ sở cho giữ lịch khi chưa hoàn tất hồ sơ. Nếu có luồng này, phải thể hiện trạng thái định danh tạm và điều kiện hoàn thiện trước khi tiếp nhận. Trong tình huống thực hành của bài, mỗi lịch đã xác nhận phải gắn với một `patient_id`.

### 2.3. Lượt khám: một lần tiếp nhận và xử lý thực tế

**Lượt khám** là đơn vị vận hành cho một lần người bệnh được cơ sở tiếp nhận và xử lý trong phạm vi đã định. Nó trả lời: lần đến này được mở khi nào, tại đâu, thuộc người bệnh nào, ai phụ trách và hiện đã kết thúc hay chưa?

Không đồng nhất lượt khám với lịch hẹn, ngày trên lịch hoặc mã xếp hàng. Người đến trực tiếp có thể phát sinh lượt không có lịch. Người có lịch nhưng không đến có thể không phát sinh lượt nào. Hai lượt cùng ngày cũng không tự động là trùng, nếu chúng phục vụ hai lần tiếp nhận hợp lệ theo quy tắc cơ sở.

Ví dụ: `E-201` được mở lúc 07:50 ngày 12/06/2030 từ lịch `A-101`. Lượt này tập hợp các chỉ định, kết quả và chứng từ viện phí liên quan. Việc đóng lượt là một chuyển trạng thái nghiệp vụ, không có nghĩa xóa dữ liệu, mọi kết quả đều đã phát hành hoặc toàn bộ công nợ đã được quyết toán.

### 2.4. Chỉ định: yêu cầu thực hiện, chưa phải việc đã thực hiện

**Chỉ định** ghi nhận yêu cầu chuyên môn được người có quyền lập trong ngữ cảnh một lượt khám. Nó xác định dịch vụ được yêu cầu, người yêu cầu, thời điểm, đơn vị nhận thực hiện và thông tin phục vụ xử lý. Trong mô hình bài học, một dòng chỉ định tương ứng một dịch vụ; nhiều dòng có thể nằm trong một nhóm yêu cầu.

Ví dụ: `O-301` yêu cầu dịch vụ giả lập `DV-A` trong lượt `E-201`. Khi yêu cầu vừa được lập, chưa thể kết luận dịch vụ đã được thực hiện, kết quả đã có, phí đã thu hay quyền lợi bảo hiểm đã được chấp thuận.

Danh mục dịch vụ `DV-A` không phải bản thân chỉ định `O-301`. Danh mục mô tả loại dịch vụ; chỉ định là một lần yêu cầu cụ thể. Thực hiện lại cùng loại dịch vụ cần có lần yêu cầu hoặc lần thực hiện được định danh rõ theo quy tắc, không ghi đè để mất dấu lần trước.

Đối với thuốc, yêu cầu sử dụng thuốc và giao dịch cấp phát cũng là hai việc khác nhau. Không suy ra “đã nhận thuốc” từ việc đã lập yêu cầu; giao dịch cấp phát cần ghi số lượng thực giao, thời gian và người thực hiện. Bài này không đi vào nội dung kê đơn hay sử dụng thuốc.

### 2.5. Kết quả: đầu ra có nguồn gốc, trạng thái và phiên bản

**Kết quả** là đầu ra được ghi nhận từ việc thực hiện dịch vụ, gắn với đúng yêu cầu và ngữ cảnh. Kết quả có thể là dữ liệu cấu trúc, báo cáo hoặc tệp đính kèm. Nó cần phân biệt trạng thái nhập nháp, đã kiểm tra và đã phát hành. “Có dữ liệu” không đồng nghĩa “được phép trả cho người bệnh”.

Ví dụ: `R-401` thuộc `O-301`; phiên bản 1 được phát hành lúc 10:00. Nếu có sai sót được phép sửa sau phát hành, tạo phiên bản 2 kèm lý do và liên kết phiên bản bị thay thế. Giữ được bản cũ để truy vết, đồng thời hiển thị rõ bản nào đang có hiệu lực.

Không đồng nhất phiếu kết quả với một chỉ số đơn lẻ hoặc với toàn bộ lượt khám. Một chỉ định có thể có nhiều đầu ra; một báo cáo có thể gồm nhiều mục. Việc gộp báo cáo trên giao diện không được làm mất quan hệ với từng chỉ định gốc.

## 3. Bảng phân biệt nhanh

| Tiêu chí | Hồ sơ người bệnh | Lịch hẹn | Lượt khám | Chỉ định | Kết quả |
|---|---|---|---|---|---|
| Câu hỏi chính | Người này là ai? | Dự kiến đến khi nào, dùng nguồn lực nào? | Lần tiếp nhận thực tế nào? | Yêu cầu làm gì trong lần này? | Đầu ra nào, phiên bản nào có hiệu lực? |
| Mã ví dụ | P-001 | A-101 | E-201 | O-301 | R-401, v1 |
| Thời điểm phát sinh | Khi đăng ký hoặc định danh | Khi giữ chỗ/đặt lịch | Khi đủ điều kiện tiếp nhận | Khi yêu cầu được lập | Khi ghi nhận đầu ra |
| Phạm vi thời gian | Xuyên nhiều lần sử dụng dịch vụ | Một kế hoạch có thể đổi/hủy | Một lần tiếp nhận trong phạm vi cơ sở định nghĩa | Một yêu cầu và các bước xử lý của nó | Một đầu ra cùng lịch sử phiên bản |
| Không được suy ra | Đã đặt lịch, đã khám | Đã đến, đã hoàn tất dịch vụ | Mọi dịch vụ đã xong hoặc đã trả đủ phí | Đã thực hiện, đã có kết quả | Đã trả cho người bệnh hoặc đã quyết toán |
| Khi hủy/điều chỉnh | Không xóa lịch sử liên quan | Giải phóng chỗ theo quy tắc | Giữ dấu mở/đóng/hủy | Giữ lý do, trạng thái thực hiện và tài chính | Giữ bản cũ và dấu thay thế |

Một câu mô tả đúng là: “Người bệnh `P-001` có lịch `A-101`, đã được tiếp nhận thành lượt `E-201`; lượt có chỉ định `O-301`, kết quả `R-401 v2` đang có hiệu lực.” Câu “hồ sơ `A-101` đã có kết quả” gây nhập nhằng mã và làm khó truy vết.

## 4. Quan hệ giữa các đối tượng

### 4.1. Mô hình tối thiểu cho tình huống ngoại trú giả lập

```mermaid
erDiagram
    PATIENT ||--o{ APPOINTMENT : "có kế hoạch"
    PATIENT ||--o{ ENCOUNTER : "có lượt thực tế"
    APPOINTMENT |o--o| ENCOUNTER : "có thể dẫn tới"
    ENCOUNTER ||--o{ SERVICE_REQUEST : "gồm yêu cầu"
    SERVICE_REQUEST ||--o{ RESULT : "có đầu ra"
    RESULT ||--|{ RESULT_VERSION : "giữ phiên bản"
    SERVICE_REQUEST ||--o{ FEE_LINE : "làm căn cứ phí"
    FEE_LINE ||--o{ PAYER_ALLOCATION : "phân bổ nghĩa vụ"
    FEE_LINE ||--o{ PAYMENT_TRANSACTION : "liên kết thu hoặc hoàn"
```

Trong sơ đồ, `PATIENT` là hồ sơ định danh; `ENCOUNTER` là lượt khám; `SERVICE_REQUEST` là dòng chỉ định; `RESULT_VERSION` là phiên bản kết quả. `FEE_LINE`, `PAYER_ALLOCATION` và `PAYMENT_TRANSACTION` tách giá trị dịch vụ, trách nhiệm từng bên và tiền thực dịch chuyển. Ký hiệu quan hệ biểu diễn mô hình giả lập của bài, không phải sơ đồ triển khai bắt buộc của một tiêu chuẩn.

Các ràng buộc của mô hình thực hành:

1. Mỗi lịch hẹn và mỗi lượt khám thuộc đúng một người bệnh ở góc nhìn hiện hành.
2. Lượt khám có thể không tham chiếu lịch; trong tình huống này một lịch dẫn đến tối đa một lượt. Thao tác tiếp nhận lặp không được sinh hai lượt từ cùng lịch.
3. Một lượt có thể có nhiều chỉ định. Mỗi dòng chỉ định thuộc đúng một lượt; người bệnh được xác định qua lượt, không nhập lại tự do.
4. Mỗi kết quả trong bài liên kết đúng một dòng chỉ định. Nếu hệ thống thực tế dùng báo cáo chung cho nhiều chỉ định, phải có bảng liên kết rõ, không gán tùy tiện một mã đại diện.
5. Mỗi phiên bản kết quả có định danh riêng và thứ tự. Với một kết quả đã phát hành còn hiệu lực, chỉ một phiên bản được đánh dấu hiện hành tại một thời điểm.
6. Các chứng từ tài chính liên kết tới dòng phí/dịch vụ và bên chi trả, không thay thế cho mã kết quả hoặc mã lịch.

Khi đối chiếu với chuẩn trao đổi, [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html) cho phép một lịch dẫn đến một hoặc nhiều Encounter; [Encounter](https://hl7.org/fhir/R4/encounter.html) cũng có thể ở trạng thái dự kiến trước lần tiếp nhận. Vì vậy điều kiện “một lịch tối đa một lượt, chỉ mở lượt khi tiếp nhận” ở đây là quy tắc của ca học, không phải ràng buộc chung của FHIR.

Đây là lựa chọn để học cách tách đối tượng, không phải áp đặt mọi mô hình y tế vào cùng một sơ đồ. Trước khi áp dụng cho nội trú, nhiều cơ sở, chuyển khoa hoặc chương trình chăm sóc dài hạn, phải chốt lại “lượt” bao phủ những hoạt động nào và có cần đối tượng đợt điều trị riêng hay không.

### 4.2. Dữ liệu tối thiểu cần truy vết

| Đối tượng | Thuộc tính nghiệp vụ cần làm rõ | Liên kết quan trọng |
|---|---|---|
| Hồ sơ người bệnh | Mã nội bộ, dữ liệu định danh, trạng thái xác minh, mã thay thế sau gộp | Mã cũ, người liên hệ, lịch sử sửa định danh |
| Lịch hẹn | Khoảng bắt đầu/kết thúc, địa điểm, nguồn lực, trạng thái, kênh đặt | Người bệnh, lịch cũ/mới nếu đổi lịch, lượt phát sinh |
| Lượt khám | Mã lượt, thời điểm tiếp nhận, phạm vi dịch vụ, đơn vị phụ trách, trạng thái | Người bệnh, lịch nguồn nếu có, thông tin bên chi trả tại lượt |
| Chỉ định | Mã dòng, dịch vụ, người yêu cầu, đơn vị thực hiện, trạng thái và lý do hủy | Lượt, lần thực hiện, dòng phí, các kết quả |
| Kết quả | Mã kết quả, mã phiên bản, trạng thái, người nhập/kiểm tra/phát hành, thời điểm | Chỉ định, bản bị thay thế, tệp hoặc dữ liệu kèm theo |
| Dòng phí | Giá áp dụng, số lượng, giảm trừ được duyệt, phân bổ nghĩa vụ, trạng thái | Dịch vụ nguồn, bên chịu, thu/hoàn và điều chỉnh |

Các dữ liệu biến đổi như tên, địa chỉ, giá hoặc quyền lợi chi trả cần chính sách lịch sử. Ví dụ: giá hiện tại của danh mục thay đổi không được âm thầm đổi số tiền của chứng từ đã lập. Sửa tên hiện hành cũng không có nghĩa xóa nội dung đã được ký hoặc phát hành; hệ thống phải phân biệt thông tin hiện tại và thông tin được ghi nhận tại thời điểm nghiệp vụ.

## 5. Vòng đời độc lập và các điểm bàn giao

### 5.1. Trạng thái gợi ý để phân tích

| Đối tượng | Một chuỗi trạng thái minh họa | Nhánh cần phân biệt |
|---|---|---|
| Hồ sơ người bệnh | Tạm → đã xác minh → đang sử dụng | Mã trùng được gộp vào mã chủ, không xóa dấu vết |
| Lịch hẹn | Giữ chỗ → xác nhận → đã đến | Hết hạn giữ chỗ, đã hủy, không đến |
| Lượt khám | Đã tiếp nhận → đang xử lý → đã đóng | Hủy tiếp nhận sai theo quyền, mở lại theo quy tắc |
| Chỉ định | Đã lập → đã tiếp nhận thực hiện → đang thực hiện → hoàn tất | Từ chối hoặc hủy với lý do; không mặc định được hủy ở mọi bước |
| Kết quả | Nháp → đã kiểm tra → đã phát hành | Bản sửa đổi, bản bị thay thế, bản thu hồi nếu cơ sở có quy trình |

Trạng thái chỉ là nhãn cho một điều kiện đã được định nghĩa. BA cần xác định ai được chuyển, điều kiện trước, dữ liệu bắt buộc và tác động sau. Không dùng một cờ “hoàn tất” cho cả lượt, chỉ định, kết quả và viện phí.

Nên tách tối thiểu ba chiều theo dõi của một dịch vụ:

- **Thực hiện:** chưa bắt đầu, đang thực hiện, hoàn tất hoặc đã hủy.
- **Kết quả:** chưa có, nháp, đã phát hành hoặc đã có bản thay thế.
- **Tài chính:** chưa lập phí, còn phải thu, đã thu, chờ hoàn, đã hoàn hoặc chờ đối soát bên chi trả.

Một chỉ định có thể đã hủy nhưng tiền đang chờ hoàn. Một dịch vụ đã hoàn tất nhưng kết quả chưa được phép phát hành. Một lượt đã đóng có thể còn khoản chờ đối soát. Các tổ hợp này không được che bằng một trạng thái chung mơ hồ.

### 5.2. Dòng sự kiện minh họa

| Thời điểm giả lập | Sự kiện | Đối tượng thay đổi | Không được tự suy ra |
|---|---|---|---|
| 10/06/2030 09:00 | Đăng ký người bệnh | Tạo P-001 | Đã có lượt khám |
| 10/06/2030 09:05 | Xác nhận lịch 12/06 | Tạo A-101 gắn P-001 | Người bệnh đã đến |
| 12/06/2030 07:50 | Tiếp nhận từ lịch | Tạo E-201, liên kết A-101 | Đã thực hiện các dịch vụ |
| 12/06/2030 08:10 | Lập yêu cầu DV-A | Tạo O-301 thuộc E-201 | Đã thu tiền, đã có kết quả |
| 12/06/2030 08:20 | Thu phần người bệnh | Tạo giao dịch thu gắn dòng phí | Toàn bộ bên chi trả đã thanh toán |
| 12/06/2030 09:30 | Ghi nhận đầu ra | Tạo R-401 v1 ở nháp | Người bệnh được xem ngay |
| 12/06/2030 10:00 | Người có quyền phát hành | R-401 v1 có hiệu lực | Lượt đã đóng hoặc viện phí đã quyết toán |

Tiếp nhận hai lần bằng cách bấm lại hoặc gửi lại cùng yêu cầu phải được nhận diện là một sự kiện nghiệp vụ lặp, trả về lượt đã tạo thay vì tạo lượt thứ hai. Tương tự, gửi lại thao tác thu hoặc hủy không được tạo thêm một khoản thu/hoàn ngoài ý muốn.

## 6. Định danh đúng trước khi xử lý đúng

### 6.1. Tách “trùng người”, “trùng lịch” và “trùng chỉ định”

- **Nghi trùng hồ sơ:** hai mã có thể thuộc cùng một người. Cần quy trình xác minh và quyền gộp hồ sơ.
- **Trùng lịch:** hai yêu cầu cạnh tranh cùng khung thời gian/nguồn lực hoặc vi phạm quy tắc lịch của một người bệnh. Không giải quyết bằng cách gộp hồ sơ nếu chưa xác minh danh tính.
- **Nghi trùng lượt:** có thể do tiếp nhận lặp, nhưng cũng có thể là hai lần đến hợp lệ. Phải xem sự kiện nguồn và phạm vi lượt.
- **Nghi trùng chỉ định:** cùng loại dịch vụ xuất hiện nhiều lần chưa đủ kết luận sai. Có thể là yêu cầu thực hiện lại hợp lệ; việc xác nhận thuộc người có trách nhiệm chuyên môn.
- **Nhiều phiên bản kết quả:** thường là lịch sử của một kết quả, không phải nhiều lần thực hiện dịch vụ.

Không tự gộp chỉ định hoặc kết quả chỉ vì hai hồ sơ người bệnh vừa được gộp. Gộp định danh là nối về cùng một người, không xóa các sự kiện họ đã trải qua.

### 6.2. Các quy tắc toàn vẹn cần giữ

1. Không tạo kết quả “mồ côi”: phải truy được kết quả → chỉ định → lượt → người bệnh.
2. Khi chọn người bệnh/lượt khác trên giao diện, không giữ ngầm chỉ định hoặc tệp của người vừa thao tác trước đó.
3. Hủy một lịch không mặc định hủy lượt đã mở, chỉ định, kết quả hoặc phiếu thu. Phải có quy tắc xử lý riêng cho từng đối tượng.
4. Gộp hồ sơ không được làm phát sinh thu tiền mới, thay giá cũ, cộng gộp nghĩa vụ sai hoặc mất bên chi trả của từng lượt.
5. Hoàn tất kết quả không được tự quyết định quyền lợi bảo hiểm. Quyền lợi và phân bổ viện phí cần dữ kiện riêng.
6. Không được chuyển một kết quả đã phát hành sang lượt của người khác chỉ để sửa lỗi chọn nhầm. Đây là sự cố cần luồng kiểm tra, thu hồi/điều chỉnh và lưu vết theo quy tắc cơ sở.

## 7. Quyền truy cập phải theo đối tượng, hành động và ngữ cảnh

Biết tên vai trò chưa đủ để kết luận được quyền gì. Cùng là nhân viên chuyên môn nhưng có thể chỉ được truy cập người bệnh thuộc lượt mình xử lý hoặc đơn vị mình được phân công. Cùng một kết quả nhưng quyền xem nháp, kiểm tra, phát hành và sửa sau phát hành là các quyền khác nhau.

Bảng sau là phương án phân vai giả lập để phân tích, không phải quy định chuyên môn hay pháp lý:

| Vai trò | Quyền cần cho công việc | Giới hạn phải mô tả |
|---|---|---|
| Tiếp đón | Tìm hồ sơ trong phạm vi cho phép, sửa dữ liệu hành chính theo quyền, tạo lịch, tiếp nhận | Không mặc định được xem toàn bộ nội dung kết quả, phát hành hoặc gộp hồ sơ |
| Người phụ trách lượt | Xem dữ liệu được phép phục vụ lượt, lập yêu cầu theo phân quyền | Không mặc định sửa chứng từ thu hoặc trực tiếp hoàn tiền |
| Đơn vị thực hiện | Xem chỉ định được giao, ghi nhận thực hiện và kết quả liên quan | Không tự chuyển kết quả sang người bệnh/lượt khác |
| Người kiểm tra/phát hành | Xác nhận và phát hành đầu ra trong phạm vi được giao | Quyền sửa sau phát hành phải tách riêng và bắt buộc lý do |
| Thu ngân | Xem dữ liệu nhận diện tối thiểu và dòng phí, thu/hoàn trong hạn mức | Không cần toàn bộ nội dung chuyên môn chỉ để thu tiền; không tự quyết định mọi khoản hoàn |
| Nhân viên đối soát bảo hiểm | Xem dữ liệu cần cho xác định và đối chiếu phần chi trả | Không có quyền sửa kết quả hoặc kết luận quyền lợi chỉ từ việc người bệnh có thẻ |
| Người quản lý định danh | Xem dữ kiện cần xác minh, đề xuất/thực hiện gộp theo quyền | Gộp hồ sơ không phải quyền xóa lịch sử; có thể cần tách người duyệt và thực hiện |
| Người bệnh/người đại diện hợp lệ | Xem thông tin của mình hoặc phạm vi được ủy quyền, kết quả được phép công bố | Không xem nháp, dữ liệu của người khác hoặc bản cũ như bản hiện hành |

Các hành động nhạy cảm cần ghi vết tối thiểu gồm thay đổi định danh, gộp hồ sơ, đổi liên kết, hủy dịch vụ, điều chỉnh phí, hoàn tiền, phát hành và sửa kết quả. Nhật ký cần biết ai, lúc nào, trên đối tượng nào, hành động gì, trước/sau ra sao, lý do và mã tương quan. Quyền đọc nhật ký cũng cần kiểm soát vì nhật ký có thể chứa dữ liệu người bệnh.

Không sao chép toàn bộ nội dung nhạy cảm vào log kỹ thuật hoặc thông báo. Tài khoản quản trị kỹ thuật không mặc nhiên có quyền sử dụng dữ liệu chuyên môn cho mục đích khác. Nếu cơ sở có cơ chế truy cập ngoại lệ, phải làm rõ điều kiện, lý do bắt buộc và người rà soát, thay vì một quyền “xem tất cả” không kiểm soát.

## 8. Tách viện phí, phần bên chi trả và dòng tiền

Năm đối tượng chính chưa đủ để trả lời “ai còn nợ bao nhiêu”. Cần nối chúng với lớp tài chính, nhưng không nhét toàn bộ lớp này vào trạng thái lượt khám hoặc chỉ định.

Một dòng phí sau các giảm trừ được duyệt có thể phân bổ cho:

- Người bệnh.
- Bên bảo hiểm được xác nhận chịu theo quyền lợi, hạn mức và điều kiện áp dụng.
- Cơ sở y tế chịu theo chính sách đã duyệt.
- Một bên tài trợ hoặc bên chi trả khác có căn cứ.

Trong một mô hình đã chốt định nghĩa, tổng phần được phân bổ phải bằng giá trị cần phân bổ của dòng phí. Không tính trùng một khoản giảm giá vừa trừ khỏi giá vừa ghi thêm là phần cơ sở chịu, trừ khi quy tắc kế toán được thiết kế rõ để không cộng trùng.

```text
Giá trị cần phân bổ = phần người bệnh + phần bảo hiểm
                   + phần cơ sở + phần bên khác

Thu ròng của một bên = số đã thu từ bên đó - số đã hoàn cho bên đó
Số dư nghĩa vụ = phần bên đó phải chịu hiện hành - thu ròng của bên đó
```

Số dư dương là phần còn phải thu theo mô hình này; số dư âm thể hiện đã thu vượt hoặc khoản cần hoàn, không ép về 0 để che chênh lệch. Nếu có tạm ứng chưa phân bổ, phải theo dõi riêng và chỉ đưa vào phép tính khi đã xác định cách phân bổ.

Các câu hỏi phải làm rõ cho từng lượt:

1. Thông tin quyền lợi được ghi nhận ở thời điểm nào, nguồn nào và còn chờ xác minh điều gì?
2. Số tiền đang là ước tính, đã duyệt hay đã đối soát cuối cùng? Ai được chuyển trạng thái đó?
3. Nếu bên bảo hiểm không chấp nhận một khoản, ai chịu lại và cần thông báo/phê duyệt gì trước khi đổi nghĩa vụ?
4. Nếu chỉ định bị hủy sau thu, chứng từ nào giảm nghĩa vụ, chứng từ nào trả tiền và trạng thái đối soát nào phải đổi?
5. Nếu gộp hồ sơ, có giữ nguyên hợp đồng, bên chi trả và số dư của từng lượt hay không?

Trong bài này không mặc định cơ chế thanh toán hay tỷ lệ bảo hiểm theo một quốc gia. Phân bổ ở Bài 4 chỉ là dữ liệu giả lập. Có lịch hẹn, có thẻ, có chỉ định hoặc có kết quả đều không tự chứng minh một khoản đã được bên bảo hiểm nhận chi trả.

## 9. Cách diễn đạt yêu cầu để không làm sai đối tượng

Các phát biểu sau minh họa cách chuyển từ từ ngữ mơ hồ sang hành vi có thể kiểm chứng:

| Phát biểu mơ hồ | Phát biểu có thể kiểm chứng |
|---|---|
| “Hủy hồ sơ hôm nay” | Hủy lịch A-101 hay hủy lượt E-201? Nếu hủy lịch, không tự xóa người bệnh và không thay đổi các chứng từ đã phát sinh. |
| “Gộp hai bệnh nhân” | Sau xác minh cùng một người, chọn P-010 làm mã chủ, giữ P-011 là mã thay thế và bảo toàn lịch sử từng lượt. |
| “Dịch vụ đã xong” | O-301 đã hoàn tất thực hiện; R-401 vẫn đang chờ phát hành; dòng phí còn phần bảo hiểm chờ đối soát. |
| “Sửa kết quả” | Tạo bản sửa của R-430, lưu lý do, duyệt/phát hành theo quyền, giữ v1 và chỉ rõ v2 là bản hiện hành sau khi phát hành. |
| “Hoàn 500.000” | Điều chỉnh nghĩa vụ dòng phí 500.000 về 0, hoàn 200.000 đã thu người bệnh, giảm 300.000 bảo hiểm chưa thu; giữ liên kết chứng từ. |

Với một yêu cầu mới, hãy đi theo chuỗi ngắn: **đối tượng nào → trạng thái nào → sự kiện nào → ai có quyền → liên kết nào bị ảnh hưởng → bằng chứng nào cần giữ**. Cách này giữ trọng tâm vào nghiệp vụ y tế, không biến bài thành một danh sách chức năng màn hình.

## 10. Sản phẩm mẫu: nối toàn bộ hành trình

### 10.1. Bối cảnh và dữ kiện đầu vào

Cơ sở giả lập đã có hồ sơ `P-050`. Người này có lịch `A-150` lúc 09:00 ngày 20/06/2030. Tiếp đón mở lượt `E-250` từ lịch đó, thao tác bị gửi lại một lần do mạng chậm. Trong lượt có hai chỉ định `O-350` và `O-351`.

- `O-350`: phí 300.000 đồng, toàn bộ do người bệnh chịu; đã thu đủ. Dịch vụ chưa thực hiện và được phép hủy miễn phí, khoản thu đủ điều kiện hoàn.
- `O-351`: phí 400.000 đồng; người bệnh chịu 100.000, bảo hiểm chịu 300.000 theo dữ liệu đã chốt của bài. Người bệnh đã nộp 100.000, bảo hiểm chưa trả. Dịch vụ đã hoàn tất, kết quả `R-451 v1` đã phát hành.
- Sau đó người có quyền đề nghị điều chỉnh lỗi nhập mô tả hành chính của `R-451 v1`.
- Không có tạm ứng, giảm giá, khoản khác hoặc phí hủy. Giả sử khoản hoàn được thực hiện thành công sau khi điều chỉnh nghĩa vụ.

Bổ sung giả định để hoàn tất sản phẩm mẫu đầu-cuối: sau đề xuất sửa, v2 đã được người đủ quyền kiểm tra, phê duyệt và phát hành; cơ sở ghi nhận các nơi đã nhận v1 và xử lý thông báo theo kênh được phép. Sản phẩm bàn giao là bảng trạng thái/liên kết, bảng đối chiếu từng bên chi trả và bộ tiêu chí nghiệm thu dưới đây. Nhánh chính đã hoàn thành hủy, hoàn tiền và phát hành bản sửa. Trước sự kiện phát hành v2, v1 vẫn là bản hiện hành nếu không có quyết định thu hồi riêng. Không xóa dữ liệu để làm số dư khớp.

### 10.2. Kết quả đối chiếu của nhánh chính

- Chỉ có một `E-250`; lần gửi tiếp nhận lặp trả về cùng lượt. `A-150` liên kết lượt này, `P-050` không đổi.
- `O-350` được hủy, không có kết quả; giữ dòng phí gốc cùng điều chỉnh về 0 và chứng từ hoàn 300.000 đồng.
- `O-351` vẫn hoàn tất, không bị hủy theo chỉ định bên cạnh. `R-451 v1` không bị xóa; v2 đi qua quy trình sửa và chỉ thay bản hiện hành khi được phát hành hợp lệ.
- Tổng phí ban đầu 700.000 đồng; sau điều chỉnh còn 400.000 đồng. Phần người bệnh hiện hành 100.000 đồng, phần bảo hiểm 300.000 đồng.
- Người bệnh nộp tổng 400.000 đồng, đã được hoàn 300.000 đồng, thu ròng 100.000 đồng: không còn phải thu người bệnh trong dữ kiện này.
- Bảo hiểm chưa trả nên còn khoản chờ thu/đối soát 300.000 đồng. Không báo “toàn bộ viện phí đã thanh toán” chỉ vì người bệnh đã trả đủ phần mình.
- Nhật ký tối thiểu nối được lần tiếp nhận ban đầu/lặp, quyết định hủy, điều chỉnh nghĩa vụ, hoàn tiền, đề xuất và phát hành bản sửa. Quyền xem và thao tác được kiểm tra trên từng đối tượng.

### 10.3. Sản phẩm đầu ra: trạng thái, liên kết và tiền

| Đối tượng | Trạng thái hiện hành của nhánh chính | Liên kết và bằng chứng phải giữ |
|---|---|---|
| `P-050` | Hồ sơ đang dùng, định danh không đổi | Liên kết `A-150`, `E-250`; không tạo người bệnh mới do gửi lại |
| `A-150` | Đã đến/đã được tiếp nhận theo quy tắc cơ sở | Liên kết duy nhất tới `E-250`, giữ thời điểm hẹn và tiếp nhận |
| `E-250` | Đã tiếp nhận, đang xử lý nếu chưa có sự kiện đóng | Thuộc `P-050`, từ `A-150`; lần tiếp nhận gửi lại trả về cùng mã lượt |
| `O-350` | Đã hủy; chưa thực hiện, không có kết quả | Giữ `E-250`, lý do và phê duyệt; dòng phí gốc 300.000 đồng, điều chỉnh giảm 300.000 đồng, chứng từ hoàn thành công |
| `O-351` | Hoàn tất thực hiện | Giữ `E-250`, `R-451`, dòng phí 400.000 đồng và phân bổ riêng của chỉ định này |
| `R-451 v1` | Đã phát hành trước đó, nay bị thay thế; không còn là bản hiện hành | Giữ `O-351`, `E-250`, `P-050`, nội dung và thời điểm/người phát hành ban đầu; chỉ rõ v2 thay thế |
| `R-451 v2` | Đã phát hành, là bản hiện hành duy nhất trong nhánh chính | Tham chiếu thay thế `R-451 v1`; lưu nội dung trước/sau, lý do, người đề xuất/duyệt/phát hành và thời điểm; giữ lịch sử giai đoạn nháp, không công bố nháp cho người thiếu quyền |

| Bên chịu | Nghĩa vụ ban đầu | Điều chỉnh do hủy | Nghĩa vụ hiện hành | Đã thu | Đã hoàn | Thu ròng | Còn phải thu |
|---|---:|---:|---:|---:|---:|---:|---:|
| Người bệnh | 400.000 | -300.000 | 100.000 | 400.000 | 300.000 | 100.000 | 0 |
| Bảo hiểm | 300.000 | 0 | 300.000 | 0 | 0 | 0 | 300.000 |
| Cơ sở/bên khác | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Tổng, đồng** | **700.000** | **-300.000** | **400.000** | **400.000** | **300.000** | **100.000** | **300.000** |

Bảo hiểm ở ví dụ chỉ là bên đã được phân bổ nghĩa vụ theo dữ kiện giả lập. Số còn phải thu không đồng nghĩa khoản đã được bên chi trả thanh toán hoặc đối soát cuối cùng.

### 10.4. Bộ tiêu chí nghiệm thu đầu-cuối

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | `A-150` đã tiếp nhận thành `E-250` | Tiếp đón gửi lại cùng mã yêu cầu tiếp nhận | Trả về `E-250`, không tạo lượt thứ hai; lưu tương quan để nhận diện lần gửi lại |
| AC-02 | `O-350` chưa thực hiện, đã thu 300.000, được phê duyệt hủy miễn phí | Người có quyền xác nhận hủy | Chỉ định bị hủy, nghĩa vụ dòng này về 0; tạo yêu cầu hoàn 300.000 liên kết khoản thu, không xóa phiếu thu |
| AC-03 | Yêu cầu hoàn AC-02 còn chờ | Nhận bằng chứng hoàn tiền thành công | Ghi đã hoàn 300.000, thu ròng người bệnh còn 100.000; gửi lại sự kiện không sinh thêm lần hoàn |
| AC-04 | `R-451 v1` đã phát hành, v2 còn nháp | Người chỉ có quyền xem kết quả chính thức mở báo cáo | Hiển thị v1 hiện hành, không lộ v2; nếu phải thu hồi v1 thì đi qua quyết định thu hồi riêng |
| AC-05 | V2 có lý do, liên kết và được kiểm tra đầy đủ | Người có quyền phê duyệt/phát hành v2 | V2 là bản hiện hành duy nhất; v1 bị thay thế nhưng còn truy vết; tác vụ thông báo gửi đúng người nhận đã xác minh |
| AC-06 | Người bệnh hết nợ phần mình, bảo hiểm còn 300.000 chưa trả | Thu ngân xem tổng hợp viện phí | Hiển thị tách bên chi trả, không đánh dấu cả lượt đã thanh toán toàn bộ; quyền thu ngân không mở rộng sang sửa/phát hành kết quả |

### 10.5. Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Giữ một trục định danh, nhiều sự kiện riêng:** `P-050` không đổi nhưng lịch, lượt, chỉ định và phiên bản có mã khác nhau. Nhờ đó gửi lại tiếp nhận không bị hiểu nhầm là một lần khám mới.
2. **Tách hủy dịch vụ khỏi hoàn tiền:** Phê duyệt hủy làm giảm nghĩa vụ; giao dịch hoàn cần bằng chứng riêng. Thu ròng phản ánh tiền thực đi/đến thay vì lấy giá trị chỉ định làm số tiền phải hoàn.
3. **Phân bổ theo từng dòng và từng bên:** Hủy `O-350` không làm mất 300.000 đồng của bảo hiểm ở `O-351`. Tổng phân bổ hiện hành 400.000 khớp tổng giá trị còn lại, không đẩy phần chưa trả sang người bệnh vô căn cứ.
4. **Tách nháp khỏi bản đang có hiệu lực và phân quyền phát hành:** Bản sửa không tự xóa v1, không tự tạo dịch vụ/tiền mới. Nhật ký gắn người, đối tượng, thời điểm, lý do và mã tương quan; màn hình, tệp xuất và quyền truy cập đều phải nhất quán.

**Nhánh ngoại lệ kiểm chứng:** Nếu giao dịch hoàn 300.000 đồng thất bại hoặc hết thời gian chờ nhưng chưa rõ kết quả, `O-350` vẫn đã hủy và nghĩa vụ dòng này vẫn bằng 0. Khi chưa có khoản hoàn thành công, thu ròng người bệnh còn 400.000; số dư nghĩa vụ người bệnh là `100.000 - 400.000 = -300.000`, được hiển thị là khoản cần hoàn/chờ xác minh. Đối chiếu trạng thái giao dịch cũ trước khi thử lại bằng cùng mã yêu cầu; không mở lại dịch vụ, không tạo yêu cầu hoàn mới độc lập và không đánh dấu đã hoàn chỉ vì đã gửi lệnh. Khi nhận bằng chứng thành công, chuyển về nhánh chính AC-03.

## Lỗi thường gặp và cách sửa

| Lỗi: biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể (Sai → Đúng) |
|---|---|---|
| Dùng mã lịch làm mã lượt, tự tạo lượt khi lịch xác nhận | Trộn kế hoạch với tiếp nhận thực tế; người không đến vẫn bị ghi đã khám | “A-101 là lượt” → `A-101` chỉ là lịch; sự kiện tiếp nhận hợp lệ mới tạo `E-201` và liên kết hai mã |
| Chỉ kiểm tra chỗ trống lúc mở màn hình | Dữ liệu công suất có thể đổi trước khi xác nhận; hai nhân viên cùng đặt được một nguồn lực | “Màn hình trống nên chắc chắn đặt được” → kiểm tra lại và giữ chỗ nhất quán khi xác nhận; một yêu cầu thành công, yêu cầu kia nhận xung đột |
| Gộp hồ sơ chỉ vì trùng tên/điện thoại rồi xóa mã cũ | Có thể ghép hai người khác nhau; mất chứng từ, quyền đại diện hoặc nguồn gốc dữ liệu | “Xóa P-011” → xác minh trước, chọn mã chủ, giữ mã thay thế và nhật ký; không gộp các lượt/chỉ định theo định danh |
| Một nút hủy xóa cả dòng phí và đánh dấu đã hoàn | Không tách nghĩa vụ khỏi tiền thực thu; khó phát hiện hoàn thất bại hoặc hoàn thừa | “Hủy phí 500.000 tức hoàn 500.000” → giảm đúng phần từng bên, hoàn 200.000 thực thu trong Bài 4 và giảm 300.000 bảo hiểm chưa thu; giữ chứng từ điều chỉnh |
| Sửa đè kết quả đã phát hành hoặc cho người bệnh xem bản sửa đang nháp | Mất căn cứ bản đã gửi và không biết bản nào có hiệu lực; có thể lộ bản chưa duyệt | “Ghi lại v1” → tạo v2 liên kết v1, kiểm tra quyền và duyệt/phát hành; chỉ một bản hiện hành, bản cũ vẫn truy vết |
| Kết luận cả lượt đã thanh toán khi người bệnh trả đủ phần mình | Nhầm trách nhiệm người bệnh với toàn bộ các bên chi trả; che khoản bảo hiểm chưa thu | “Số dư người bệnh 0 = hết công nợ” → tính nghĩa vụ trừ thu ròng cho từng bên, hiển thị riêng khoản bảo hiểm chờ thu/đối soát |

## Bài thực hành

Năm bài độc lập, tăng từ nhận diện đối tượng đến kiểm chứng cạnh tranh, gộp định danh, tài chính và phiên bản kết quả. Không cộng dồn tiền hoặc dữ liệu giữa các bài. Mở phần đáp án sau khi đã tự lập đầu ra.

### Bài 1. Phân loại đối tượng và kiểm tra liên kết

**Dữ kiện:** `P-060` có lịch `A-160` đã xác nhận nhưng chưa đến. Người khác `P-061` đến trực tiếp, có lượt `E-261` không qua lịch; lượt này có yêu cầu `O-361` và đầu ra `R-461 v1` đang nháp. Không có giao dịch thu/hoàn trong bài. Một nhân viên đề nghị liên kết `R-461` sang `A-160` chỉ vì hai người trùng tên.

**Yêu cầu đầu ra:** Lập bảng năm loại đối tượng với mã tương ứng; nêu chuỗi liên kết hợp lệ của kết quả, quyết định với đề nghị chuyển liên kết và điều không được suy ra từ lịch đã xác nhận/kết quả nháp.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

| Loại đối tượng | Mã theo dữ kiện |
|---|---|
| Hồ sơ người bệnh | `P-060`, `P-061` là hai người, chưa có căn cứ gộp |
| Lịch hẹn | `A-160` thuộc `P-060` |
| Lượt khám | `E-261` thuộc `P-061`, không có lịch nguồn |
| Chỉ định | `O-361` thuộc `E-261` |
| Kết quả | `R-461 v1` là phiên bản nháp thuộc `O-361` |

Chuỗi hợp lệ là `R-461 v1 → O-361 → E-261 → P-061`. Từ chối chuyển kết quả sang `A-160`: lịch không thay thế lượt và trùng tên không chứng minh cùng người. `A-160` đã xác nhận không chứng minh `P-060` đã đến; bản nháp không chứng minh đã phát hành hoặc được trả cho người bệnh. Vì không có dữ kiện tiền, cũng không thể kết luận đã thanh toán.

</details>

### Bài 2. Xung đột lịch và hai yêu cầu đồng thời

**Dữ kiện**

- Nguồn lực `R-01` chỉ phục vụ một lịch tại một thời điểm, không cho đặt vượt công suất.
- Lịch `A-101` của `P-001` đã xác nhận, từ 08:00 đến 08:30 ngày 12/06/2030.
- Nhân viên thứ hai yêu cầu lịch `A-102` cho `P-002`, cùng `R-01`, từ 08:15 đến 08:45.
- Khoảng hẹn dùng quy ước `[bắt đầu, kết thúc)`: lịch kết thúc lúc 08:30 không chiếm thời điểm 08:30. Không có thời gian đệm trong ca này.
- Lịch đã xác nhận và chỗ đang được giữ còn hiệu lực đều chiếm công suất; lịch đã hủy không chiếm.

**Bài tập**

Xác định yêu cầu nào xung đột; thử lịch 08:30–09:00; giải thích vì sao kiểm tra trùng chỉ khi tải màn hình là chưa đủ. Sau đó xét hai nhân viên đồng thời cùng giữ một khung còn trống.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

Hai khoảng xung đột khi cùng nguồn lực và `bắt đầu A < kết thúc B` đồng thời `bắt đầu B < kết thúc A`. Vì vậy `A-102` bị từ chối do chồng lấn; 08:30–09:00 không xung đột với `A-101` trong quy ước đã nêu.

Kiểm tra và giữ chỗ phải là một thao tác nhất quán tại thời điểm xác nhận. Nếu cả hai cùng thấy chỗ trống, chỉ một yêu cầu được thành công; yêu cầu còn lại nhận thông báo hết chỗ, không tạo lịch đã xác nhận thứ hai. Một mã yêu cầu gửi lại không được tạo thêm lịch.

Kết quả mong đợi: không phát sinh lượt khám, chỉ định hay kết quả từ lần đặt bị từ chối; nhật ký lưu được yêu cầu và lý do xung đột ở mức cần thiết. Nếu cả hai lịch thuộc cùng một người nhưng dùng hai nguồn lực khác nhau, vẫn phải kiểm tra quy tắc lịch của người bệnh riêng, không chỉ kiểm tra phòng. Bài này không mặc định mọi lịch song song đều hợp lệ hay đều bị cấm.

</details>

### Bài 3. Gộp hai hồ sơ đã xác minh cùng một người

**Dữ kiện**

- `P-010 / NB-0010` có lượt đã đóng `E-210`, chỉ định `O-310`, kết quả đã phát hành `R-410 v1` và một phiếu thu 200.000 đồng.
- `P-011 / NB-0011` có lịch tương lai `A-111` và lượt đang xử lý `E-211`.
- Họ tên và số điện thoại giống nhau chỉ làm phát sinh cảnh báo nghi trùng. Người được phân quyền đã đối chiếu theo quy trình định danh của cơ sở và xác nhận hai hồ sơ là cùng một người.
- Quyết định gộp chọn `P-010` làm mã chủ; `P-011` trở thành mã thay thế, không bị xóa khỏi lịch sử.

**Bài tập**

Liệt kê liên kết cần nhìn thấy sau gộp. Có được gộp hai lượt thành một, đổi mã chỉ định/kết quả hoặc hủy phiếu thu cũ không? Cần chặn điều gì khi hai nhân viên đang cùng sửa hồ sơ?

<details>
<summary>Đáp án gợi ý Bài 3</summary>

Tra cứu bằng cả hai mã phải dẫn tới hồ sơ chủ với dấu cảnh báo phù hợp cho nhân viên. Cả `A-111`, `E-210` và `E-211` được quy về cùng người ở góc nhìn hiện hành; vẫn giữ mã và nguồn gốc từng sự kiện. Không nhập hai lượt thành một chỉ vì cùng người; không nhân đôi kết quả hoặc phiếu thu.

Bản gộp cần ghi mã nguồn, mã đích, bằng chứng xác minh theo chính sách, lý do, người yêu cầu/phê duyệt/thực hiện và thời điểm. Nhật ký hoặc liên kết lịch sử phải cho biết một chứng từ ban đầu được lập dưới mã nào. Tài liệu đã phát hành không bị âm thầm viết lại toàn bộ định danh; việc thể hiện tên/mã hiện hành và bản chụp tại thời điểm phát hành phải được quy định rõ.

Trong lúc gộp phải ngăn thao tác cạnh tranh làm phát sinh dữ liệu gắn vào một mã vừa mất hiệu lực, hoặc xử lý lại chúng nhất quán về mã chủ. Kiểm tra cả quyền truy cập và thông tin bên chi trả, không tự sao chép quyền đại diện của người liên hệ từ mã này sang mã khác. Nếu không đủ bằng chứng cùng người, giữ hai hồ sơ và chuyển sang xử lý nghi trùng, không gộp tự động.

Nếu phát hiện gộp sai về sau, phải có luồng khắc phục được phê duyệt, truy lại các đối tượng liên quan và tác động xuống hệ thống nhận dữ liệu; không coi thao tác “bỏ gộp” là việc đơn giản chỉ đổi một mã.

</details>

### Bài 4. Hủy dịch vụ đã thu tiền

**Dữ kiện**

- Trong lượt `E-220`, chỉ định `O-320` cho dịch vụ giả lập `DV-B` có phí 500.000 đồng, chưa thực hiện và chưa có kết quả.
- Phân bổ đã được ghi nhận cho ca thực hành: người bệnh 200.000 đồng, bên chi trả bảo hiểm 300.000 đồng; không có phần cơ sở hoặc bên khác chịu.
- Người bệnh đã nộp 200.000 đồng, bảo hiểm chưa thanh toán 300.000 đồng. Đối chiếu quyền lợi ngoài ca này chưa được giả định.
- Cơ sở cho phép hủy miễn phí trước thực hiện; người có quyền đã phê duyệt hủy. Toàn bộ khoản đã thu của dòng này đủ điều kiện hoàn.

**Bài tập**

Sau khi chấp nhận hủy, trạng thái nào thay đổi? Phải hoàn bao nhiêu và cho ai? Có được xóa dòng phí hoặc coi 500.000 đồng là tiền mặt phải hoàn không?

<details>
<summary>Đáp án gợi ý Bài 4</summary>

`O-320` chuyển sang đã hủy với lý do, thời điểm, người phê duyệt và người thực hiện. Lượt `E-220` không tự động hủy vì có thể còn dịch vụ khác. Không tạo kết quả giả để đóng chỉ định.

Dòng phí được điều chỉnh nghĩa vụ từ 500.000 về 0 đồng theo chính sách giả lập: giảm phần người bệnh 200.000 đồng và giảm khoản chờ bên bảo hiểm 300.000 đồng. Tiền thực thu chỉ là 200.000 đồng nên chỉ số đó được hoàn cho nguồn/người nhận hợp lệ theo quy trình. Khoản bảo hiểm 300.000 chưa thu không phải tiền mặt để hoàn cho người bệnh; phải loại khỏi hồ sơ yêu cầu chi trả hoặc ghi nhận điều chỉnh nếu đã gửi.

Giữ chứng từ thu ban đầu và tạo chứng từ điều chỉnh/hoàn liên kết. Ngay sau hủy có thể là “đã hủy dịch vụ, chờ hoàn tiền”. Chỉ chuyển tài chính sang “đã hoàn” khi có bằng chứng giao dịch hoàn thành. Nếu hoàn thất bại, vẫn giữ trạng thái chờ xử lý, không mở lại dịch vụ chỉ để làm khớp màn hình.

Đối chiếu cuối ca, sau khi hoàn thành: nghĩa vụ hiện hành người bệnh 0, bảo hiểm 0; tiền người bệnh nộp 200.000, đã hoàn 200.000, thu ròng 0 đồng. Bấm hủy hoặc hoàn lần thứ hai không tạo thêm khoản hoàn. Với dịch vụ đã bắt đầu thực hiện, không áp quy tắc miễn phí của ca này; cần một quyết định riêng về khả năng hủy và phần phí còn phải chịu.

</details>

### Bài 5. Điều chỉnh kết quả đã phát hành

**Dữ kiện**

- `R-430 v1` của `O-330`, lượt `E-230`, người bệnh `P-030` đã phát hành lúc 10:00 ngày 13/06/2030.
- Phát hiện lỗi nhập nội dung mô tả hành chính trong báo cáo; không đưa dữ liệu chẩn đoán hoặc điều trị vào tình huống.
- Người nhập đề xuất sửa lúc 10:15; người có quyền kiểm tra/phê duyệt phát hành phiên bản sửa lúc 10:25.
- Chính sách giả lập yêu cầu bảo toàn bản đã phát hành và ghi nhận nơi đã nhận bản cũ để xử lý thông báo theo phạm vi được phép.

**Bài tập**

Thiết kế dữ liệu phiên bản và cách hiển thị khi sửa còn chờ duyệt, sau khi sửa đã phát hành. Có cần tạo chỉ định mới hoặc thu tiền mới chỉ vì sửa báo cáo không?

<details>
<summary>Đáp án gợi ý Bài 5</summary>

Tạo `R-430 v2`, liên kết `replaces = R-430 v1`, giữ nguyên `O-330`, `E-230`, `P-030`. Bản sửa cần nội dung trước/sau hoặc khả năng đối chiếu hai bản, lý do, người đề xuất, người duyệt, người phát hành và các thời điểm.

Khi v2 còn nháp, không cho người không có quyền xem nháp như một kết quả chính thức. V1 vẫn có lịch sử phát hành; nếu lỗi đòi hỏi ngừng sử dụng bản cũ ngay, phải có trạng thái thu hồi và quy trình riêng, không tự coi bản nháp là bản thay thế đã có hiệu lực. Khi v2 được phát hành, đánh dấu v1 đã bị thay thế, v2 là bản hiện hành. Không để đồng thời hai phiên bản hiện hành.

Bản cũ phải được nhận biết là đã bị thay thế khi mở lại; bản tải về trước đó không thể tự sửa từ xa. Vì vậy cần ghi nhận kênh nhận và trạng thái xử lý thông báo cho các bên đã được phép nhận kết quả, tránh đánh dấu “đã thông báo” chỉ vì đã tạo tác vụ. Nếu không xác minh được người nhận, không gửi dữ liệu nhạy cảm tới một địa chỉ suy đoán.

Sửa nội dung báo cáo không tự động tạo dịch vụ mới, chỉ định mới hoặc khoản thu mới. Nếu có nhu cầu thực hiện lại dịch vụ, đó là quyết định và luồng riêng, với mã và căn cứ rõ ràng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số điện thoại không nên thay `patient_id` làm khóa liên kết các lượt khám?
2. Một lịch đã xác nhận nhưng người bệnh không đến có bắt buộc phải có lượt khám không? Cần ghi rõ phạm vi mô hình nào?
3. Vì sao đóng lượt không tự chứng minh mọi kết quả đã được trả và toàn bộ viện phí đã quyết toán?
4. Vì sao trùng tên dịch vụ ở hai chỉ định chưa đủ kết luận chỉ định bị lặp sai?
5. Nếu bản sửa v2 đang chờ duyệt, những điều kiện nào mới cho phép v2 trở thành bản hiện hành?
6. Vì sao cấp quyền “thu ngân” hoặc triển khai dữ liệu theo FHIR chưa đủ để xác định người đó được xem toàn bộ nội dung kết quả?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Điện thoại có thể đổi, dùng chung hoặc nhập sai; khóa nội bộ ổn định mới giữ liên kết qua thời gian. Điện thoại chỉ là dữ kiện đối chiếu định danh, không là bằng chứng duy nhất để gộp.
2. Trong mô hình giả lập này, không đến thì không tự tạo lượt vì lượt mở khi tiếp nhận hợp lệ; lịch có thể được đánh dấu không đến. Mô hình hệ thống khác có thể có lượt dự kiến, nên phải chốt định nghĩa và trạng thái thay vì áp quy tắc này cho mọi triển khai.
3. Lượt, chỉ định, phiên bản kết quả và tài chính có vòng đời độc lập. Đóng lượt chỉ chứng minh điều kiện đóng đã được đáp ứng theo chính sách; phát hành/trả kết quả và thu/hoàn/đối soát cần sự kiện, trạng thái và bằng chứng riêng.
4. Hai yêu cầu có thể là hai lần thực hiện hợp lệ, kể cả trong một ngày. Cần đối chiếu mã yêu cầu, sự kiện nguồn, mục đích và quyết định của người có trách nhiệm, không tự xóa vì cùng mã danh mục.
5. Phải có liên kết bản bị thay thế, lý do, nội dung đối chiếu, kiểm tra/phê duyệt và sự kiện phát hành của người đủ quyền. Khi chuyển hiệu lực, v2 là bản hiện hành duy nhất và v1 còn lịch sử nhưng mang dấu bị thay thế; bản nháp không tự đạt các điều kiện đó.
6. Quyền còn phụ thuộc đối tượng, hành động, đơn vị/lượt được giao và mục đích sử dụng. FHIR là mô hình và giao thức trao đổi, không tự ban quyền xem; thu ngân chỉ cần dữ liệu nhận diện và tài chính tối thiểu, quyền xem nháp/sửa/phát hành phải quy định riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi màn hình/chứng từ hiển thị đúng loại mã: người bệnh, lịch, lượt, chỉ định, kết quả và phiên bản không bị dùng thay nhau.
- [ ] Truy được mọi phiên bản kết quả qua chỉ định, lượt tới đúng người bệnh; thử chuyển nhầm ngữ cảnh phải bị chặn hoặc chuyển luồng xử lý sự cố có lưu vết.
- [ ] Thử lịch chồng lấn, giáp ranh và hai yêu cầu đồng thời theo công suất/thời gian đệm đã chốt; không có hai lịch xác nhận vượt công suất.
- [ ] Gửi lại cùng yêu cầu tiếp nhận, thu, hủy và hoàn không sinh thêm lượt, giao dịch hoặc khoản hoàn.
- [ ] Gộp hồ sơ yêu cầu bằng chứng cùng người và đúng quyền; mã cũ vẫn tra được, giữ các lượt/chỉ định/chứng từ và không tự sao chép quyền đại diện.
- [ ] Hủy dịch vụ có kiểm tra trạng thái thực hiện và phê duyệt; chỉ định bên cạnh và lượt không bị hủy ngoài phạm vi quyết định.
- [ ] Đối chiếu tổng phân bổ với giá trị dòng phí hiện hành; mỗi bên có phần phải chịu, đã thu, đã hoàn, thu ròng và số dư riêng.
- [ ] Phân biệt điều chỉnh giảm nghĩa vụ với hoàn tiền; thử hoàn thất bại/chưa rõ kết quả vẫn giữ chờ xác minh, không báo đã hoàn.
- [ ] Bản kết quả đã phát hành còn truy vết; bản sửa lưu lý do/người/thời điểm, không lộ nháp và chỉ một bản có hiệu lực sau phát hành.
- [ ] Kiểm thử quyền xem, gộp, hủy, điều chỉnh phí, hoàn và sửa/phát hành kết quả theo đối tượng/ngữ cảnh; nhật ký không chứa thừa dữ liệu nhạy cảm.
- [ ] Bản bị thay thế hiển thị rõ khi mở lại; tác vụ thông báo phân biệt đã tạo, đã gửi và kết quả xử lý, chỉ gửi cho người nhận hợp lệ đã xác minh.
- [ ] Các số tiền và quy tắc là giả lập; không biến phân bổ bảo hiểm mẫu thành quyền lợi áp dụng thực tế hoặc nội dung chẩn đoán/điều trị.

## 11. Những điểm cần nhớ

Hồ sơ trả lời **ai**; lịch hẹn trả lời **dự kiến khi nào và ở đâu**; lượt khám trả lời **lần tiếp nhận thực tế nào**; chỉ định trả lời **yêu cầu thực hiện gì**; kết quả trả lời **đầu ra nào đang có hiệu lực**.

Năm đối tượng liên kết chặt nhưng không thay thế nhau. Đặt lịch không tạo ra dịch vụ đã thực hiện; gộp hồ sơ không xóa các lượt; hủy chỉ định không tự hoàn tiền; sửa kết quả không xóa bản đã phát hành. Một mô hình vận hành đáng tin cậy phải truy được nguồn gốc, kiểm soát được quyền và đối chiếu được từng bên chịu viện phí mà không phải suy luận từ một trạng thái chung.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu chính thức **HL7 FHIR R4, phiên bản 4.0.1** để đối chiếu ranh giới dữ liệu; không khẳng định đây là phiên bản mới nhất. Mô hình trạng thái, phân quyền, gộp hồ sơ và viện phí của bài là lựa chọn phân tích giả lập, không phải yêu cầu triển khai FHIR đầy đủ hay quy định pháp lý tại Việt Nam.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html)  
   Tra cứu thông tin hành chính/định danh người bệnh và liên kết giữa các bản ghi; phân biệt hồ sơ định danh với lịch sử từng sự kiện dịch vụ.
2. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html)  
   Tra cứu sự kiện đặt lịch, nguồn lực/người tham gia và quan hệ với Encounter; một lịch trong chuẩn không bắt buộc chỉ dẫn tới một lượt.
3. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html)  
   Tra cứu phạm vi lượt, khác biệt giữa các bối cảnh, trạng thái dự kiến và quan hệ nhóm lượt; giúp chốt nghĩa “lượt khám” trước khi mô hình hóa.
4. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html)  
   Tra cứu yêu cầu dịch vụ và ranh giới với việc thực hiện, báo cáo/đầu ra; không dùng bản ghi yêu cầu làm bằng chứng đã hoàn thành.
5. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html)  
   Tra cứu cấu trúc báo cáo, liên kết yêu cầu, dữ liệu kết quả chi tiết và trạng thái báo cáo; không đồng nhất báo cáo với một chỉ số đơn lẻ hoặc cả lượt.
6. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html)  
   Tra cứu nguyên tắc xác thực, kiểm soát truy cập, audit và provenance; FHIR không tự là giao thức bảo mật hoặc tự quyết định quyền sử dụng dữ liệu.
