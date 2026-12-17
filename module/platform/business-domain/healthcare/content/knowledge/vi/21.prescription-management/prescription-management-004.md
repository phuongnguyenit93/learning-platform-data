# Thông tin vận hành cần chuyển từ đơn thuốc sang quầy cấp phát

> **Trọng tâm:** Bài học chỉ mô tả bộ siêu dữ liệu hành chính đi kèm một tài liệu đơn thuốc được niêm phong và cách chứng minh gói thông tin đã đến đúng hàng đợi giả lập. Không mở, tạo, suy diễn hoặc đánh giá nội dung chuyên môn trong tài liệu. Xác nhận nhận gói không phải xác nhận đơn phù hợp, được phép thực hiện hay đã cấp phát.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt ít nhất sáu đối tượng: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ, kết quả và tài liệu đơn thuốc.
2. Lập bảng thông tin chuyển giao có nguồn chịu trách nhiệm, định danh và phiên bản rõ ràng.
3. Phân biệt ba sự kiện: gửi đi, nhận được gói và đóng công việc chuyển thông tin.
4. Viết tiêu chí chấp nhận cho gửi lặp, thay thế phiên bản, đổi liên kết hồ sơ có phê duyệt và cập nhật viện phí.
5. Đối chiếu khoản người bệnh chịu, bên bảo hiểm chịu, tiền thực thu và tiền phải hoàn trong một sổ giả lập mà không suy ra quyền lợi thực tế.

## 1. Bối cảnh và phạm vi

Trong phân tích vận hành cơ sở y tế, tên gọi “chuyển đơn sang quầy” thường che khuất nhiều câu hỏi khác nhau: đang nói đến người bệnh nào, lượt khám nào, phiên bản tài liệu nào, hàng đợi nào và số liệu viện phí được chụp tại thời điểm nào? Nếu chỉ chuyển một tệp không có ngữ cảnh, nơi nhận khó phân biệt bản hiện hành với bản gửi lại hoặc bản đã được thay thế.

Bài này thuộc chương **Đơn thuốc** của BUSINESS_DOMAIN_HEALTHCARE. Phạm vi là hợp đồng thông tin hành chính giữa hệ thống nguồn và **hàng đợi quầy giả lập**, không phải quy trình kê đơn, thẩm định chuyên môn, cấp phát, sử dụng hay tìm mua thuốc. Tài liệu chuyên môn luôn là một khối niêm phong; bài không có tên thuốc, liều lượng, đường dùng, lịch dùng, người nhận thật hoặc địa chỉ hệ thống thật.

Các mã, số tiền và quy ước trạng thái dưới đây là **thiết kế học tập**, không phải quy định bắt buộc của HL7, quy định bảo hiểm hay chính sách áp dụng tại một cơ sở thật.

## 2. Giữ đúng ranh giới giữa các đối tượng

| Đối tượng | Câu hỏi mà định danh trả lời | Không được suy ra từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Gói đang liên kết với hồ sơ nào trong miền định danh nào? | Hai người trùng tên là cùng một người; hai mã tương tự có thể tự gộp |
| Lịch hẹn | Kế hoạch tiếp nhận nào tạo ra ngữ cảnh ban đầu? | Đã phát sinh lượt khám hoặc đã có tài liệu đơn thuốc |
| Lượt khám | Tài liệu thuộc lần tương tác nghiệp vụ nào đã được hệ thống nguồn ghi nhận? | Mọi lịch hẹn của hồ sơ đều thuộc cùng lượt này |
| Chỉ định dịch vụ | Yêu cầu dịch vụ độc lập nào được tham chiếu, nếu có? | Một chỉ định dịch vụ đồng nhất với đơn thuốc |
| Kết quả | Tài liệu kết quả và phiên bản nguồn nào có liên hệ, nếu được công bố trong siêu dữ liệu? | Nội dung kết quả hoặc hệ quả chuyên môn đối với đơn thuốc |
| Tài liệu đơn thuốc | Khối tài liệu nguồn nào, phiên bản nào đang được tham chiếu? | Đã hoàn tất công việc ở quầy hoặc đã phát sinh giao nhận vật chất |
| Gói chuyển giao | Lần phát hành siêu dữ liệu nào được gửi đến hàng đợi nào? | Một gói là một đơn mới hoặc một khoản thu mới |
| Sổ viện phí | Ảnh chụp nghĩa vụ thanh toán nào được nguồn tài chính công bố? | Đã nhận đủ tiền, đã được bảo hiểm chấp nhận hoặc đủ điều kiện chuyên môn |

Lịch hẹn là tham chiếu tùy chọn khi nguồn cho biết có lịch hẹn. Không tạo một mã lịch hẹn giả chỉ để điền đủ biểu mẫu. Lượt khám phải lấy từ nguồn quản lý lượt khám; không tự dựng lượt mới từ một bản gửi lại.

Đối với hồ sơ trùng, bộ chuyển giao chỉ sử dụng liên kết đã được bộ phận có thẩm quyền phê duyệt trong hệ thống quản lý định danh. Nó không phải công cụ gộp hồ sơ và không được tự chọn hồ sơ đích dựa trên tên hoặc ngày sinh.

## 3. Hai lớp thông tin: vỏ hành chính và tài liệu niêm phong

### 3.1. Vỏ hành chính

Vỏ hành chính giúp các hệ thống biết **gói nào, thuộc ngữ cảnh nào, đang ở phiên bản nào, ai chịu trách nhiệm về dữ liệu và phản hồi về đâu trong mô phỏng**. Nó có thể được hiển thị cho các vai trò vận hành được cấp quyền theo mục đích công việc.

Ngay cả mã hồ sơ và số tiền cũng là thông tin cần bảo vệ. “Chỉ là siêu dữ liệu” không có nghĩa là được đưa lên màn hình công cộng, sao chép vào nhóm trò chuyện hoặc cho mọi nhân viên xem.

### 3.2. Khối chuyên môn niêm phong

Trong mô hình học tập, `sealedDocumentRef` chỉ là mã tham chiếu bất hoạt, không phải đường dẫn có thể truy cập. Hệ thống chuyển giao không giải mã, hiển thị, trích xuất, sửa hay phân tích khối này. Một dấu kiểm tra toàn vẹn chỉ phục vụ nhận biết khối có bị thay đổi trên đường truyền; nó không chứng minh tính đúng đắn chuyên môn hoặc quyền thực hiện bất kỳ hoạt động nào.

Việc thay đổi nội dung tài liệu nguồn thuộc quy trình chuyên môn riêng, ngoài bài học. Khi nguồn phát hành phiên bản mới, lớp chuyển giao nhận **thông báo phiên bản** và giữ liên kết lịch sử. Nó không tự tạo phiên bản chuyên môn thay cho nguồn.

Cách tách siêu dữ liệu tham chiếu khỏi tài liệu có thể tham khảo từ [HL7 FHIR R4 DocumentReference](https://hl7.org/fhir/R4/documentreference.html). Đây là tham khảo về quản lý tài liệu, không phải tuyên bố rằng gói minh họa trong bài là một tài nguyên FHIR hợp lệ.

## 4. Bộ thông tin hành chính cần làm rõ

### 4.1. Định danh và nguồn gốc

| Trường thiết kế | Ý nghĩa vận hành | Nguồn chịu trách nhiệm | Khi thiếu hoặc mâu thuẫn |
|---|---|---|---|
| `facilityScope` | Miền cơ sở/đơn vị sở hữu dữ liệu | Danh mục tổ chức | Chuyển ngoại lệ hành chính; không đoán đơn vị |
| `sourceSystemRef` | Mã hệ thống nguồn giả lập | Quản trị tích hợp | Chưa ghi nhận gói là đến từ nguồn đã biết |
| `patientRefAtSource` | Mã hồ sơ được nguồn ghi tại thời điểm phát hành | Quản lý hồ sơ | Không thay bằng kết quả tìm theo tên |
| `canonicalPatientRef` | Hồ sơ đích hiện hành nếu có liên kết đã được phê duyệt | Quản lý định danh | Giữ nguyên dữ kiện nguồn và ghi ngoại lệ nếu chưa xác định |
| `identityLinkVersion` | Phiên bản liên kết định danh đang được dùng | Quản lý định danh | Không âm thầm dùng bản liên kết cũ |
| `mergeApprovalRef` | Tham chiếu quyết định gộp khi đã có quyết định | Bộ phận quản lý hồ sơ | Không có quyết định thì không tự gộp |
| `encounterRef` | Lượt khám mà nguồn gắn với tài liệu | Quản lý lượt khám | Không suy ra từ lịch hẹn gần nhất |
| `appointmentRef` | Lịch hẹn liên quan nếu nguồn công bố | Đặt lịch | Có thể không có; không thay cho `encounterRef` |
| `sourceDocumentRef` và `sourceDocumentVersion` | Định danh tài liệu nguồn và phiên bản cụ thể | Kho tài liệu nguồn | Không dùng tham chiếu “bản mới nhất” không xác định phiên bản |
| `sourcePublicationEventRef` | Sự kiện nguồn công bố tham chiếu tài liệu | Hệ thống nguồn | Ghi nhận thiếu chứng cứ nguồn thay vì tự bổ sung |

Các tham chiếu chỉ có ý nghĩa cùng miền định danh. `SYN-P-017` ở hai cơ sở khác nhau không mặc nhiên là một hồ sơ.

### 4.2. Định tuyến và theo dõi gói

| Trường thiết kế | Nội dung cần thống nhất |
|---|---|
| `handoffId` | Mã công việc chuyển thông tin ổn định qua các lần sửa vỏ hành chính |
| `envelopeRevision` | Số phiên bản vỏ; tăng khi dữ liệu trong vỏ thay đổi |
| `targetQueueRef` | Mã hàng đợi nội bộ giả lập; không chứa người nhận thật hoặc địa chỉ thật |
| `senderRoleRef` | Vai trò/hệ thống phát hành vỏ được phép trong mô phỏng |
| `purposeCode` | Mục đích xử lý siêu dữ liệu, không phải quyền đọc khối niêm phong |
| `schemaVersion` | Phiên bản cấu trúc vỏ mà hai phía đã thỏa thuận |
| `createdAt`, `sentAt`, `receivedAt` | Mốc sự kiện chuyển thông tin; không phải lịch sử dụng thuốc |
| `correlationRef` | Mã nối yêu cầu và phản hồi để điều tra một lần chuyển |
| `replacesEnvelopeRevision` | Phiên bản vỏ bị thay thế, nếu có |
| `ackRef`, `acknowledgedRevision` | Mã biên nhận và phiên bản mà phía nhận thực sự xác nhận |
| `deliveryExceptionCode` | Lý do lỗi truyền/siêu dữ liệu theo danh mục, tránh ghi tự do nội dung nhạy cảm |

**Khóa chống tạo trùng được đề xuất:** tổ hợp `facilityScope + handoffId + envelopeRevision + targetQueueRef`. Gửi lại đúng tổ hợp và đúng nội dung chỉ là thử truyền lại. Cùng tổ hợp nhưng nội dung khác phải trở thành xung đột dữ liệu; không ghi đè bản đã nhận. Khi thay đổi hàng đợi, phải có dấu vết đổi định tuyến và thu hồi hiệu lực của gói đến hàng đợi cũ, thay vì coi hai nơi đều là nơi nhận hiện hành.

### 4.3. Tham chiếu tài liệu và trạng thái hành chính

Tối thiểu cần phân biệt:

- `sealedDocumentRef`: tham chiếu khối niêm phong bất hoạt trong môi trường học tập.
- `sourceDocumentVersion`: phiên bản do nguồn quản lý, không phải phiên bản vỏ.
- `integrityMarkerRef`: tham chiếu dấu kiểm tra toàn vẹn; không chứa nội dung tài liệu.
- `sourceStatusSnapshot`: trạng thái tài liệu do nguồn công bố, kèm thời điểm chụp; không do phía chuyển giao tự suy diễn.
- `identitySnapshotVersion`: phiên bản liên kết hồ sơ đã dùng khi tạo vỏ.
- `financialSnapshotRef`: ảnh chụp viện phí riêng, nếu mục đích và quyền truy cập cho phép.
- `dependencyNoticeRef`: thông báo thay đổi đối tượng liên quan, nếu có; không sao chép nội dung kết quả vào hàng đợi.

Phiên bản vỏ tăng không có nghĩa tài liệu chuyên môn thay đổi. Ngược lại, nguồn đổi phiên bản tài liệu phải được biểu diễn rõ; không giấu trong một dòng ghi chú của vỏ cũ.

### 4.4. Thông tin viện phí theo mức cần thiết

Nếu vai trò nhận được phép xem tình trạng tài chính, vỏ chỉ cần tham chiếu ảnh chụp sổ và tóm tắt đúng phạm vi được duyệt:

| Thông tin | Ý nghĩa phải thống nhất |
|---|---|
| Mã tài khoản viện phí, phiên bản sổ, đơn vị tiền | Cho biết số liệu thuộc sổ nào và tại phiên bản nào |
| Tổng nghĩa vụ ròng của nhóm chi phí được tham chiếu | Không phải toàn bộ viện phí của mọi lượt khám |
| Phần người bệnh chịu | Nghĩa vụ đã phân bổ tại ảnh chụp, chưa chắc là tiền đã thu |
| Phần bên bảo hiểm chịu | Khoản phân bổ giả lập, chưa chắc được bên bảo hiểm chấp nhận hoặc đã trả |
| Phần bên khác chịu | Phải có nhóm riêng nếu có; không giấu vào phần người bệnh |
| Tiền thực thu theo từng bên | Chỉ lấy sự kiện đã ghi sổ, tách khỏi nghĩa vụ |
| Khoản điều chỉnh, phải hoàn và đã hoàn | Ba khái niệm riêng; hủy một dịch vụ không chứng minh tiền đã hoàn |
| Nguồn và thời điểm ảnh chụp | Giúp nhận diện dữ liệu cũ khi nhận gói muộn |

Số tiền không tạo ra quyền chuyên môn. Bài học không đặt quy tắc “đã trả tiền thì được cấp phát” hoặc “chưa trả tiền thì tự động dừng chăm sóc”. Mọi chính sách thực tế phải được cơ sở làm rõ trong phạm vi nghiệp vụ phù hợp; lớp chuyển giao không tự quyết định.

## 5. Ai được xem và chịu trách nhiệm về điều gì?

| Vai trò giả lập | Phạm vi công việc trong bài | Giới hạn |
|---|---|---|
| Điều phối hồ sơ | Xem tham chiếu hồ sơ/lượt, xử lý ngoại lệ liên kết theo quyền | Không đọc tài liệu niêm phong, không tự gộp hồ sơ |
| Điều phối hàng đợi | Xem mã gói, phiên bản, hàng đợi, trạng thái nhận | Không suy ra đã cấp phát; không xem số tiền nếu không cần |
| Vai trò tài chính | Xem sổ và phân bổ nghĩa vụ trong phạm vi được giao | Không sửa khối niêm phong hoặc kết luận chuyên môn |
| Hệ thống nguồn | Công bố tham chiếu tài liệu và thay đổi phiên bản từ quy trình riêng | Không dùng biên nhận gói thay cho sự kiện chuyên môn |
| Kiểm soát truy cập | Áp quyền theo vai trò, mục đích, cơ sở và phạm vi hồ sơ | Có tài khoản không đồng nghĩa được xem mọi gói |
| Kiểm toán được phân quyền | Đọc chuỗi sự kiện liên quan vụ việc | Không sửa/xóa lịch sử để làm đẹp báo cáo |

Hàng đợi là một đích logic, không phải một người nhận. Quyền đọc vỏ, quyền xem ảnh chụp viện phí và quyền truy cập tài liệu niêm phong là các phạm vi độc lập. Bài chỉ mô phỏng hai phạm vi đầu; phạm vi cuối không được thực hiện.

Nếu quyền đối với hồ sơ bị thu hồi, quyền đọc lại siêu dữ liệu phải được đánh giá theo chính sách hiện hành; một biên nhận cũ không cấp quyền vĩnh viễn. Nhật ký vẫn phải được bảo vệ và lưu theo chính sách cơ sở, không mặc nhiên cho người bị thu hồi quyền tiếp tục truy cập.

## 6. Vòng đời của việc chuyển thông tin

[HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html) mô tả cách theo dõi công việc và trạng thái của công việc, tách khỏi đối tượng mà công việc tham chiếu. Bài áp dụng ý tưởng đó cho **công việc chuyển vỏ hành chính**. Những mã dưới đây là quy ước riêng, không phải bộ mã FHIR.

```mermaid
flowchart TD
    A["Soạn vỏ hành chính từ nguồn đã biết"] --> B{"Đủ liên kết và đúng cấu trúc vỏ?"}
    B -->|Chưa đủ| X["Ngoại lệ hành chính có người chịu trách nhiệm"]
    B -->|Đủ| C["Ghi sự kiện gửi phiên bản cụ thể"]
    C --> D{"Biên nhận khớp mã gói, phiên bản và đích?"}
    D -->|Chưa có| E["Theo dõi lần truyền; dùng lại khóa nếu gửi lại đúng bản"]
    E --> D
    D -->|Có| F["Đã nhận vỏ hành chính"]
    F --> J{"Đủ bằng chứng thay thế hoặc rút các bản cũ?"}
    J -->|Đủ hoặc không có bản cũ| G["Đóng công việc chuyển thông tin"]
    J -->|Chưa đủ| K["Giữ mở việc đối chiếu hiệu lực các bản cũ"]
    K --> J
    C --> H["Nguồn phát hành thông báo thay thế hoặc rút vỏ"]
    F --> H
    H --> I["Giữ lịch sử; bản cũ không còn là vỏ hiện hành ở nơi gửi"]
    I --> K
```

Sơ đồ dừng ở bàn giao dữ liệu. Không có cạnh nào từ “đã nhận vỏ” đến cấp phát, sử dụng thuốc hoặc hoàn tất chăm sóc.

### 6.1. Bảng trạng thái vỏ đề xuất

| Trạng thái | Sự kiện chứng minh | Không được diễn giải thành |
|---|---|---|
| `DRAFT_METADATA` | Vỏ chưa phát hành | Tài liệu chuyên môn đang được soạn |
| `SENT_METADATA` | Hệ thống gửi đã ghi nhận sự kiện gửi | Hàng đợi đã nhận |
| `RECEIVED_METADATA` | Biên nhận khớp mã gói, phiên bản và đích | Đã đánh giá chuyên môn hoặc đã cấp phát |
| `METADATA_EXCEPTION` | Thiếu liên kết, cấu trúc không hỗ trợ hoặc xung đột vỏ | Đơn không phù hợp về chuyên môn |
| `SUPERSEDED_METADATA` | Có phiên bản vỏ thay thế có nguồn gốc rõ | Tài liệu nguồn bị hủy |
| `WITHDRAWN_METADATA` | Có sự kiện rút vỏ từ chủ thể được phép | Đã đảo mọi giao dịch vật chất/tài chính |
| `HANDOFF_CLOSED` | Đã ghi nhận đủ bằng chứng kết thúc công việc chuyển vỏ | Hoàn tất toàn bộ quy trình ở quầy |

Cần lưu hai chiều độc lập: **sự kiện đã xảy ra** và **hiệu lực hiện hành của phiên bản**. Ví dụ, r1 đã được nhận trước khi r2 ra đời: lịch sử “r1 đã nhận” vẫn đúng, nhưng r1 hiện là bản bị thay thế. Một biên nhận đến muộn không được làm r1 trở lại hiện hành.

### 6.2. Những quy tắc cần chốt trong yêu cầu nghiệp vụ

1. Chỉ hệ thống nguồn chịu trách nhiệm mới công bố định danh và phiên bản tài liệu nguồn.
2. Mỗi vỏ tham chiếu chính xác một phiên bản tài liệu niêm phong trong ví dụ này. Nếu triển khai gói nhiều tài liệu, phải đặc tả mô hình riêng, không tự mở rộng ngầm.
3. Định danh hồ sơ được sử dụng cùng miền và phiên bản liên kết. Đổi liên kết cần căn cứ phê duyệt và giữ tham chiếu nguồn ban đầu.
4. Mỗi công việc chỉ có một vỏ và một hàng đợi **hiện hành** theo quy ước bài học; lịch sử có thể chứa nhiều phiên bản.
5. Gửi lại đúng bản không tạo đơn, lượt khám, khoản thu hay công việc mới.
6. Biên nhận phải chỉ ra phiên bản được nhận, không chỉ ghi “thành công”.
7. Cùng khóa nhưng khác nội dung là xung đột cần ghi nhận, không phải bản cập nhật hợp lệ.
8. Thông báo rút/thay thế phải được truyền và đối chiếu riêng; chỉ đổi trạng thái ở nơi gửi chưa chứng minh nơi nhận đã biết.
9. Cập nhật viện phí không tự thay đổi tài liệu nguồn. Hai dòng phiên bản phải được nối bằng tham chiếu, không nhập làm một.
10. Khi nguồn gốc, phiên bản hoặc quyền truy cập chưa rõ, ghi ngoại lệ hành chính và chuyển đúng đầu mối được phép; không tự suy diễn nội dung niêm phong để giải quyết.

## 7. Sản phẩm mẫu: đổi liên kết hồ sơ và điều chỉnh sổ

### 7.1. Dữ kiện giả lập đầy đủ

Toàn bộ ví dụ diễn ra trong cơ sở mô phỏng `SYN-FAC-A`, không có người nhận thật. Tài liệu nguồn là `SYN-DOC-071`, phiên bản `S7`; khối niêm phong có mã bất hoạt `SYN-SEALED-071-S7`. Không có nội dung thuốc trong bộ dữ liệu.

| Đối tượng | Giá trị giả lập |
|---|---|
| Hệ thống nguồn | `SYN-SOURCE-A` |
| Hồ sơ ở thời điểm nguồn phát hành | `SYN-P-OLD` |
| Hồ sơ đích sau quyết định gộp | `SYN-P-MAIN` |
| Quyết định gộp đã được phê duyệt | `SYN-MERGE-05` |
| Phiên bản liên kết trước/sau quyết định | `IL1` / `IL2` |
| Lượt khám | `SYN-ENC-044` |
| Lịch hẹn nguồn tham chiếu | `SYN-APT-031` |
| Công việc chuyển vỏ | `SYN-HANDOFF-071` |
| Hàng đợi duy nhất trong ca | `SYN-QUEUE-A` |
| Sổ liên quan | `SYN-LEDGER-071` |

Các mốc T0, T1, T2 chỉ là thứ tự sự kiện hành chính. Không dùng làm lịch dùng thuốc.

Ảnh chụp sổ `L1` có nhóm nghĩa vụ giả lập 300.000 VND, gồm người bệnh chịu 120.000 VND và bên bảo hiểm chịu 180.000 VND. Người bệnh đã trả 120.000 VND; bên bảo hiểm chưa trả khoản nào. Không có bên trả thứ ba, giảm trừ hay số dư đầu kỳ khác.

Sau đó hệ thống tài chính ghi nhận hủy **một dịch vụ độc lập** `SYN-SVC-X`. Phần điều chỉnh đã được phê duyệt là 60.000 VND, gồm giảm nghĩa vụ người bệnh 24.000 VND và giảm nghĩa vụ bên bảo hiểm 36.000 VND. Đây là số liệu được cung cấp sẵn, không phải phép tính quyền lợi từ đơn thuốc. Việc hủy dịch vụ này không đồng nghĩa hủy tài liệu niêm phong.

### 7.2. Chuỗi sự kiện và quyết định thiết kế

| Mốc | Dữ kiện nguồn | Biểu diễn ở lớp chuyển giao | Bằng chứng cần giữ |
|---|---|---|---|
| T0 | Tài liệu S7 gắn hồ sơ `SYN-P-OLD`, liên kết IL1, sổ L1 | Phát hành vỏ r1 đến `SYN-QUEUE-A` | Nguồn, phiên bản vỏ, bản chụp IL1/L1 và sự kiện gửi |
| T1 | Quản lý hồ sơ công bố quyết định `SYN-MERGE-05`, liên kết IL2 | Phát hành r2 thay r1, giữ mã hồ sơ ở nguồn và bổ sung mã đích được duyệt | Quan hệ r2 thay r1, quyết định gộp, thông báo thay thế đến hàng đợi |
| T2 | Sổ L2 ghi giảm nghĩa vụ 60.000 VND; khoản phải hoàn người bệnh 24.000 VND chưa trả | Phát hành r3 tham chiếu L2; r2 hết hiệu lực hiện hành | Quan hệ L1 → L2 và sự kiện điều chỉnh; không ghi “đã hoàn” |
| T3 | Biên nhận r2 đến muộn | Ghi biên nhận cho r2 trong lịch sử; r3 vẫn là bản hiện hành | Phiên bản được xác nhận và thời điểm hệ thống nhận phản hồi |
| T4 | Sổ L3 ghi nhận đã hoàn 24.000 VND | Phát hành r4 tham chiếu L3; r3 bị thay thế | Sự kiện tài chính nguồn và quan hệ r4 thay r3 |
| T5 | Hàng đợi trả biên nhận r4 đúng đích | Ghi `RECEIVED_METADATA` cho r4, đóng công việc chuyển vỏ khi đủ dấu vết thay thế | Biên nhận r4 và kết quả đối chiếu thông báo các bản cũ |

Trong toàn chuỗi, tài liệu nguồn vẫn là **S7**. r1 đến r4 chỉ là các phiên bản vỏ. Không có bước tạo đơn mới, thay nội dung đơn, thẩm định chuyên môn hoặc thực hiện cấp phát.

Nếu chưa có bằng chứng hàng đợi nhận thông báo thay thế, công việc đối chiếu phiên bản còn mở. Giao diện không được tuyên bố “mọi nơi đã cập nhật” chỉ dựa vào việc nơi gửi đã có r4.

### 7.3. Đối chiếu viện phí, công nợ và tiền thực thu

| Chỉ tiêu (VND) | L1 | L2 sau điều chỉnh, chưa hoàn | L3 sau ghi nhận hoàn |
|---|---:|---:|---:|
| Tổng nghĩa vụ ròng | 300.000 | 240.000 | 240.000 |
| Người bệnh chịu | 120.000 | 96.000 | 96.000 |
| Bên bảo hiểm chịu | 180.000 | 144.000 | 144.000 |
| Tiền đã thu từ người bệnh, trước hoàn | 120.000 | 120.000 | 120.000 |
| Tiền đã hoàn người bệnh | 0 | 0 | 24.000 |
| Tiền thu ròng từ người bệnh | 120.000 | 120.000 | 96.000 |
| Khoản còn phải hoàn người bệnh | 0 | 24.000 | 0 |
| Tiền đã nhận từ bên bảo hiểm | 0 | 0 | 0 |
| Công nợ bên bảo hiểm theo sổ giả lập | 180.000 | 144.000 | 144.000 |

Đối chiếu tại L3:

- Nghĩa vụ ròng: `300.000 - 60.000 = 240.000`.
- Phân bổ: `(120.000 - 24.000) + (180.000 - 36.000) = 96.000 + 144.000 = 240.000`.
- Tiền thực thu ròng: `120.000 - 24.000 = 96.000`.
- Nghĩa vụ ròng được biểu diễn bởi `96.000 tiền thu ròng + 144.000 công nợ = 240.000` trong đúng giả định của ca này.

Tại L2, chênh lệch 24.000 VND là tiền phải hoàn, không phải nguồn thu bổ sung. Không cộng nghĩa vụ L1, L2, L3 với nhau vì đó là các ảnh chụp kế tiếp của cùng một sổ.

### 7.4. Tiêu chí chấp nhận của ca

Đây là bộ tiêu chí đầu ra để đội vận hành nghiệm thu toàn chuỗi; chỉ dùng các tham chiếu và số liệu giả lập đã cho, không cần mở tài liệu nguồn.

| Mã | Given — tiền đề | When — sự kiện | Then — kết quả kiểm chứng được |
|---|---|---|---|
| AC-01 | r1 giữ mã hồ sơ nguồn `SYN-P-OLD` | Nguồn công bố `SYN-MERGE-05` và IL2 | r2 giữ `patientRefAtSource = SYN-P-OLD`, bổ sung `SYN-P-MAIN`, IL2 và quyết định gộp; không xóa định danh ban đầu |
| AC-02 | L2 giảm nghĩa vụ và chưa có sự kiện hoàn tiền | Phát hành r3 tham chiếu L2 | Vỏ thể hiện **còn phải hoàn 24.000 VND**, không ghi hoàn tất hoàn tiền |
| AC-03 | L3 ghi đã hoàn 24.000 VND, tài liệu vẫn S7 | Phát hành r4 | r4 tham chiếu L3 và S7, thay r3, có đúng một đích hiện hành `SYN-QUEUE-A` |
| AC-04 | r2 đã bị thay thế; r3 là bản hiện hành tại T3 | Biên nhận r2 đến muộn | Lưu biên nhận cho r2 trong lịch sử; r3 vẫn hiện hành, không tạo công việc hay sự kiện tài chính mới |
| AC-05 | r4 đã được nhận đúng | Truyền lại cùng khóa và cùng nội dung r4 | Trả cùng kết quả nhận hoặc chỉ bổ sung dấu vết lần truyền; không tạo bản nghiệp vụ trùng |
| AC-06 | Đã có biên nhận r4 và đủ bằng chứng thông báo thay thế các bản cũ | Kết thúc đối chiếu chuyển vỏ | Báo cáo ghi “đã nhận vỏ r4”, không dùng “đã cấp phát”; nếu còn thiếu bằng chứng thay thế thì việc đối chiếu vẫn mở |

### 7.5. Vì sao chọn thiết kế này?

1. **Giữ mã nguồn song song với liên kết hiện hành:** quyết định gộp làm thay đổi cách liên kết hồ sơ, không viết lại ngữ cảnh tài liệu S7 đã được công bố. Cặp mã và IL2 giúp kiểm toán giải thích r1 khác r2 ở đâu.
2. **Tách bốn dòng phiên bản:** S7 thuộc tài liệu, r1–r4 thuộc vỏ, IL1–IL2 thuộc liên kết và L1–L3 thuộc sổ. Nhờ vậy một lần hoàn tiền không bị hiểu thành sửa tài liệu chuyên môn; từng nguồn chỉ chịu trách nhiệm dữ liệu của mình.
3. **Biên nhận gắn revision và đích:** phản hồi đến muộn là nhánh ngoại lệ thực tế, không phải lệnh chọn lại bản hiện hành. Đối chiếu thêm thông báo thay thế ngăn báo cáo đóng quá sớm khi hàng đợi vẫn có bản cũ chưa được xác nhận mất hiệu lực.
4. **Tách nghĩa vụ khỏi dòng tiền:** L2 giảm nghĩa vụ nhưng chưa hoàn, L3 mới có tiền hoàn. Tham chiếu sổ theo phiên bản cho phép đọc đúng khoản người bệnh/bảo hiểm chịu mà không biến một số tiền thành điều kiện chuyên môn.

## 8. Các nhánh ngoại lệ độc lập cần kiểm chứng

Các nhánh dưới đây là ca kiểm tra độc lập, không cộng số tiền hoặc phiên bản vào ca ở mục 7.

### 8.1. Hai lịch hẹn nghi trùng

`SYN-APT-B1` và `SYN-APT-B2` cùng xuất hiện trong danh sách kế hoạch của một hồ sơ. Nguồn lượt khám chỉ công bố `SYN-ENC-B1`, còn tài liệu niêm phong tham chiếu lượt này.

Lớp chuyển giao giữ `SYN-ENC-B1` theo nguồn và đưa nghi vấn lịch hẹn vào ngoại lệ đặt lịch. Nó không phát hành hai công việc chuyển cùng tài liệu chỉ vì có hai lịch hẹn. Nếu nguồn chưa xác định lượt khám nào, yêu cầu được trả về đầu mối quản lý lượt để làm rõ liên kết hành chính; không tự chọn theo thời gian gần nhất.

### 8.2. Gộp hồ sơ chưa được phê duyệt

Hai mã hồ sơ có dữ kiện giống nhau nhưng không có quyết định gộp. Kết quả mong đợi là giữ riêng hai mã và ghi việc cần xác minh cho đầu mối được phép. Không đổi `canonicalPatientRef`, không dùng gói chuyển giao để hợp thức hóa một quyết định gộp chưa tồn tại.

### 8.3. Kết quả liên quan có phiên bản điều chỉnh

Nguồn kết quả công bố `SYN-RESULT-C1` từ v1 sang v2 và một thông báo điều chỉnh có lưu vết. Lớp chuyển giao chỉ ghi tham chiếu thông báo, nguồn phát hành và phiên bản liên quan theo quyền. Không mở nội dung kết quả, không suy ra tài liệu đơn thuốc phải thay đổi, không tự sửa khối niêm phong.

Nếu hệ thống nguồn tài liệu sau đó công bố một phiên bản tài liệu mới từ quy trình riêng, đó là một sự kiện nguồn khác và phải được theo dõi bằng tham chiếu phiên bản mới. Một thông báo kết quả v2 tự nó không phải chứng cứ rằng phiên bản tài liệu đơn thuốc đã thay đổi.

### 8.4. Không có biên nhận hoặc biên nhận sai đích

Không có biên nhận chỉ chứng minh thiếu bằng chứng nhận. Nhân viên vận hành nhìn thấy mã công việc, lần truyền và đầu mối xử lý ngoại lệ; không nhìn thấy khối niêm phong. Nếu phản hồi ghi đúng mã gói nhưng sai hàng đợi hoặc sai phiên bản, phản hồi được giữ làm bằng chứng bất nhất, không đóng công việc như đã nhận đúng.

### 8.5. Cùng khóa nhưng vỏ khác nội dung

Hai thông điệp cùng `handoffId`, revision và đích nhưng khác phiên bản sổ hoặc khác liên kết hồ sơ. Kết quả cần có là ngoại lệ xung đột, giữ cả dấu vết lần gửi và yêu cầu nguồn phát hành revision mới nếu thay đổi là hợp lệ. Không lấy “bản đến sau thắng” làm quy tắc xử lý.

## 9. Truy vết: biết gói đến từ đâu và ai đã truy cập

Hai lớp bằng chứng phục vụ hai câu hỏi khác nhau:

- **Nguồn gốc phiên bản:** vỏ nào được tạo từ tài liệu nguồn nào, ảnh chụp định danh nào và sổ nào; thay thế vỏ nào; chủ thể/hệ thống nào chịu trách nhiệm. Có thể tham khảo khái niệm này trong [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html).
- **Sự kiện truy cập và xử lý:** vai trò nào đọc vỏ, gửi, nhận, bị từ chối truy cập hoặc ghi ngoại lệ; kết quả và thời điểm ghi nhận ra sao. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) mô tả tài nguyên phục vụ nhật ký kiểm toán, đặc biệt cho mục đích an ninh và giám sát sử dụng dữ liệu.

Một dòng nhật ký hành chính minh họa có thể chứa:

```text
Event: SYN-EVT-204
Action: METADATA_ACK_RECORDED
ActorRole: SYN-QUEUE-SERVICE
Facility: SYN-FAC-A
Handoff: SYN-HANDOFF-071
EnvelopeRevision: r2
CurrentRevisionAtRecordTime: r3
Outcome: HISTORICAL_ACK_ONLY
Correlation: SYN-CORR-204
PayloadIncludedInLog: NO
```

Ví dụ trên cố ý không có nội dung đơn thuốc, họ tên, địa chỉ hoặc token truy cập. Nhật ký không nên sao chép nguyên thông điệp nhạy cảm chỉ để thuận tiện gỡ lỗi. Việc truy vấn nhật ký cũng cần giới hạn phạm vi và được theo dõi theo chính sách cơ sở.

Khi sửa một sai sót hành chính, bổ sung sự kiện điều chỉnh và quan hệ phiên bản thay vì xóa dấu vết cũ. Thời điểm sự kiện xảy ra tại nguồn và thời điểm hệ thống nhận sự kiện có thể khác nhau; cần lưu đủ để giải thích phản hồi đến muộn.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả vận hành | Cách đặc tả lại |
|---|---|---|
| Dùng họ tên làm khóa chuyển giao | Lẫn hồ sơ hoặc mất liên kết sau gộp | Dùng mã có miền, liên kết phiên bản và quyết định được phê duyệt |
| Dùng một mã cho cả lượt khám và lịch hẹn | Tạo lượt/gói trùng khi sửa lịch | Tách mã và nguồn quản lý từng đối tượng |
| Chỉ truyền tệp, không truyền phiên bản | Không biết bản nào được nhận | Vỏ tham chiếu chính xác tài liệu và phiên bản |
| Hiểu ACK là hoàn tất mọi công việc ở quầy | Báo cáo sai trạng thái thực tế | Ghi rõ “đã nhận siêu dữ liệu”; không suy ra hoạt động khác |
| Coi bản gửi lại là đơn hoặc khoản thu mới | Nhân đôi dữ liệu vận hành và tài chính | Khóa chống trùng ổn định cho đúng revision |
| Sửa vỏ nhưng giữ nguyên revision | Không tái hiện được lịch sử | Mỗi thay đổi nội dung vỏ phát hành revision mới |
| Đổi mã hồ sơ và xóa mã cũ | Mất nguồn gốc sau gộp | Giữ mã nguồn, mã đích và chứng cứ liên kết |
| Hiển thị “đã thanh toán” từ số tiền được phân bổ | Nhầm nghĩa vụ với dòng tiền | Tách phải chịu, đã nhận, phải hoàn, đã hoàn và công nợ |
| Coi hủy dịch vụ đã thu tiền là hủy tài liệu nguồn | Làm sai chuỗi đối tượng độc lập | Tham chiếu từng sự kiện nguồn; không lan truyền hủy bằng suy đoán |
| Mở tài liệu để tự xử lý ngoại lệ vỏ | Vượt phạm vi truy cập và nội dung bài | Chuyển ngoại lệ hành chính đến đúng đầu mối; giữ khối niêm phong |

## Bài thực hành

Bốn bài độc lập dưới đây tăng dần từ nhận diện dữ liệu đến đặc tả ngoại lệ và quyền truy cập. Không cộng số tiền hoặc dùng lẫn mã giữa các bài.

### Bài tập 1: Thiết kế hợp đồng tối thiểu

Một gói chỉ có `patientName`, `documentId`, `sent = true` và `amount`. Không có dữ liệu thật hoặc tài liệu mở được.

Hãy nêu ít nhất tám trường/nhóm trường còn thiếu, chỉ ra nguồn chịu trách nhiệm cho từng trường và giải thích vì sao chúng cần thiết cho chuyển giao hành chính. Không bổ sung trường nội dung chuyên môn.

### Bài tập 2: Biên nhận đến muộn

Vỏ r5 của `SYN-HANDOFF-EX2` đã được gửi. Sau đó r6 thay thế r5 do cập nhật liên kết hồ sơ đã có quyết định phê duyệt. Hệ thống nhận được biên nhận r5 rồi mới đến biên nhận r6. Hàng đợi không đổi.

Hãy viết ba điều phải đúng sau hai biên nhận và hai tiêu chí phát hiện lỗi triển khai. Không kết luận bất kỳ hoạt động chuyên môn nào đã diễn ra.

### Bài tập 3: Ảnh chụp sổ độc lập

Một sổ giả lập khác có tổng nghĩa vụ 500.000 VND: người bệnh 200.000 VND, bên bảo hiểm 300.000 VND. Đã thu người bệnh 200.000 VND, đã nhận bên bảo hiểm 100.000 VND. Sự kiện điều chỉnh giảm tổng nghĩa vụ 100.000 VND, gồm giảm phần người bệnh 40.000 VND và giảm phần bảo hiểm 60.000 VND. Khoản 40.000 VND phải hoàn người bệnh chưa được hoàn. Không có giao dịch khác.

Tính nghĩa vụ ròng mới, tiền thu ròng hiện có, khoản phải hoàn, công nợ bảo hiểm và số tiền thu ròng nếu sau đó ghi nhận hoàn đủ. Giải thích vì sao chỉ truyền trường `paid = true` không đủ. Không cộng ca này với mục 7.

### Bài tập 4: Đặc tả đối chiếu đích và thu hồi quyền

Trong cơ sở giả lập `SYN-FAC-D`, công việc `SYN-HANDOFF-D4` có vỏ r8, tài liệu niêm phong S2, một đích hiện hành `SYN-QUEUE-D`. Vai trò điều phối chỉ được xem mã gói, revision, đích và trạng thái; vai trò tài chính được xem thêm tham chiếu sổ trong phạm vi cơ sở. Cả hai không được truy cập khối niêm phong.

Hệ thống nhận ba sự kiện độc lập để kiểm thử trên cùng dữ kiện ban đầu: (a) ACK r8 từ `SYN-QUEUE-OTHER`; (b) vai trò điều phối yêu cầu xem số tiền; (c) quyền đọc vỏ của một tài khoản bị thu hồi rồi tài khoản đó mở lại vỏ đã từng nhận. Không có sự kiện đổi đích, thay tài liệu hay thay sổ. Một nhánh kiểm thử thứ tư nhận ACK r8 đúng đích và đã đủ bằng chứng đối chiếu các bản cũ.

Viết bảng bốn tiêu chí Given–When–Then. Mỗi dòng phải nêu kết quả, phạm vi dữ liệu được phép hiển thị và dấu vết cần lưu; không gọi hệ thống thật hoặc thêm bước nghiệp vụ chuyên môn.

## Đáp án gợi ý bài thực hành

<details>
<summary>Gợi ý bài tập 1</summary>

Một bộ đáp án có thể gồm các nhóm sau; mỗi nhóm gắn nguồn chịu trách nhiệm thay vì để bên nhận tự suy đoán.

| Trường/nhóm trường | Nguồn chịu trách nhiệm | Lý do cần có |
|---|---|---|
| Miền cơ sở, mã hệ thống nguồn | Danh mục tổ chức, quản trị tích hợp | Phân biệt mã giống nhau giữa các miền và nguồn không xác định |
| Mã hồ sơ có miền | Quản lý hồ sơ | Không dùng tên làm khóa; giữ định danh tại lúc phát hành |
| Mã hồ sơ đích, phiên bản liên kết, quyết định gộp nếu có | Quản lý định danh | Chỉ cập nhật liên kết có phê duyệt và còn truy ngược được |
| Mã lượt khám; mã lịch hẹn nếu có | Quản lý lượt khám; đặt lịch | Tách tương tác đã ghi nhận khỏi kế hoạch tiếp nhận |
| Mã, phiên bản tài liệu, sự kiện công bố, tham chiếu niêm phong và dấu toàn vẹn | Kho tài liệu nguồn | Xác định chính xác tài liệu được tham chiếu mà không mở nội dung |
| Mã công việc, revision vỏ, quan hệ thay thế | Điều phối chuyển giao | Tách gửi lại cùng bản khỏi thay đổi nội dung vỏ |
| Đích hàng đợi, mã nối yêu cầu/phản hồi | Điều phối chuyển giao | Đối chiếu đúng nơi nhận và lần phản hồi |
| Vai trò, mục đích và phạm vi truy cập | Kiểm soát truy cập | Đọc vỏ không kéo theo quyền đọc sổ hay khối niêm phong |
| Phiên bản cấu trúc vỏ | Quản trị hợp đồng tích hợp | Phát hiện cấu trúc không hỗ trợ thay vì nhận mơ hồ |
| Ảnh chụp sổ, nghĩa vụ từng bên, tiền nhận, phải hoàn/đã hoàn | Tài chính | Trường `amount` không diễn đạt được trách nhiệm và dòng tiền |
| Mã biên nhận, revision, đích xác nhận, các mốc gửi/nhận | Bên nhận và nhật ký chuyển giao | `sent = true` không chứng minh đã nhận đúng bản |

Các nhóm có thể chia nhỏ thành nhiều trường trong đặc tả. Không thêm nội dung thuốc để bù thiếu định danh hoặc quyền truy cập.

</details>

<details>
<summary>Gợi ý bài tập 2</summary>

r6 vẫn là vỏ hiện hành; biên nhận r5 được lưu như sự kiện lịch sử; biên nhận r6 chỉ chứng minh r6 đã đến đúng hàng đợi. Các lần gửi/nhận không tạo thêm tài liệu nguồn hoặc khoản thu. Có thể phát hiện lỗi nếu biên nhận r5 làm r5 hiện hành trở lại, hoặc nếu hệ thống đóng công việc mà không chỉ ra revision nào đã được xác nhận. Bằng chứng thông báo thay thế vẫn phải được đối chiếu theo hợp đồng chuyển giao.

</details>

<details>
<summary>Gợi ý bài tập 3</summary>

Nghĩa vụ mới là 400.000 VND, gồm người bệnh 160.000 VND và bên bảo hiểm 240.000 VND. Tiền thu ròng trước hoàn vẫn là 300.000 VND vì đã nhận 200.000 + 100.000 và chưa hoàn. Khoản phải hoàn người bệnh là 40.000 VND; công nợ bảo hiểm là 240.000 - 100.000 = 140.000 VND. Sau ghi nhận hoàn đủ, tiền thu ròng còn 260.000 VND. Đối chiếu: 260.000 + 140.000 = 400.000 VND. Trước hoàn: 300.000 + 140.000 - 40.000 = 400.000 VND. `paid = true` che mất khác biệt giữa các bên, tiền đã nhận, nghĩa vụ còn lại và nghĩa vụ hoàn trả.

</details>

<details>
<summary>Gợi ý bài tập 4</summary>

| Given | When | Then — kết quả và dữ liệu hiển thị | Dấu vết tối thiểu |
|---|---|---|---|
| r8 chỉ định `SYN-QUEUE-D`, không có quyết định đổi đích | ACK r8 đến từ `SYN-QUEUE-OTHER` | Giữ phản hồi làm ngoại lệ sai đích; không ghi nhận nhận đúng hoặc đóng công việc. Điều phối chỉ thấy mã, revision, đích và trạng thái ngoại lệ | Vai trò/hệ thống phản hồi, r8, đích phản hồi, đích dự kiến, kết quả bất nhất và thời điểm ghi nhận |
| Điều phối không có quyền tài chính | Vai trò này yêu cầu xem số tiền | Từ chối phần số tiền; chỉ giữ các trường điều phối được phép. Không tự nâng quyền vì đã có ACK | Chủ thể/vai trò, phạm vi yêu cầu, quyết định từ chối và mã liên kết vụ việc, không ghi số tiền bị che |
| Tài khoản đã bị thu hồi quyền đọc vỏ | Tài khoản mở lại gói từng nhận | Đánh giá quyền hiện hành và từ chối đọc lại vỏ; không hiển thị dữ liệu vỏ hoặc khối niêm phong. ACK cũ vẫn là chứng cứ lịch sử trong kho được bảo vệ | Quyết định truy cập bị từ chối, tài khoản/vai trò, tham chiếu đối tượng và thời điểm, không sao chép nội dung vỏ |
| Quyền điều phối còn hiệu lực; r8 hiện hành, đủ đối chiếu bản cũ | ACK r8 đến đúng `SYN-QUEUE-D` | Ghi nhận đã nhận vỏ r8 và đóng công việc chuyển thông tin; chỉ hiện bộ trường điều phối, không số tiền hay nội dung S2 | Biên nhận gắn mã công việc, r8, đích, kết quả đối chiếu bản cũ và sự kiện đóng |

Các nhánh không nối thành một chuỗi thay đổi quyền hay dữ liệu. Chỉ nhánh cuối đủ chứng cứ đóng, vì đúng revision nhưng sai đích vẫn chưa phải nhận đúng. Không nhánh nào kết luận đã có hoạt động chuyên môn hoặc giao nhận vật chất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai lịch hẹn không đủ để kết luận phải có hai gói chuyển cùng tài liệu?
2. Khi vỏ tăng từ r1 lên r2, điều gì chứng minh tài liệu nguồn có đổi phiên bản hay không?
3. Một dấu kiểm tra toàn vẹn và một biên nhận đúng revision chứng minh được gì, không chứng minh được gì?
4. Sau gộp hồ sơ có phê duyệt, vì sao vẫn giữ mã hồ sơ tại nguồn ban đầu?
5. Một thông báo kết quả điều chỉnh có tự làm thay đổi nội dung tài liệu niêm phong không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Lịch hẹn là kế hoạch; số công việc phải dựa trên tài liệu và lượt khám mà nguồn công bố, không dựa trên số dòng lịch hẹn.
2. Chỉ định danh và phiên bản tài liệu do nguồn công bố mới xác định việc đổi tài liệu; revision vỏ có thể chỉ đổi liên kết hoặc sổ.
3. Dấu kiểm tra phục vụ toàn vẹn dữ liệu, biên nhận phục vụ bằng chứng nhận đúng vỏ. Chúng không chứng minh tính đúng đắn chuyên môn, quyền thực hiện hoặc đã cấp phát.
4. Để tái hiện ngữ cảnh phát hành, truy vết quyết định gộp và giải thích sự khác biệt giữa lịch sử với liên kết hiện hành.
5. Không. Lớp chuyển giao ghi thông báo và nguồn gốc theo quyền; không suy diễn hoặc sửa khối niêm phong. Phiên bản tài liệu mới chỉ được ghi nhận khi nguồn công bố sự kiện riêng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Đã tách hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả, tài liệu nguồn và gói chuyển giao.
- [ ] Mỗi tham chiếu có miền định danh và nguồn chịu trách nhiệm phù hợp.
- [ ] Hồ sơ gộp có quyết định được phê duyệt; mã nguồn và chuỗi liên kết còn truy được.
- [ ] Phiên bản vỏ độc lập với phiên bản tài liệu, phiên bản liên kết và ảnh chụp sổ.
- [ ] Biên nhận chỉ rõ mã công việc, revision và hàng đợi, không suy ra hoạt động chuyên môn.
- [ ] Gửi lại đúng bản không tạo thêm dữ liệu nghiệp vụ; cùng khóa khác nội dung thành ngoại lệ.
- [ ] Có bằng chứng thông báo thay thế/rút vỏ và quy tắc xử lý phản hồi muộn.
- [ ] Thông tin tài chính tách nghĩa vụ từng bên, tiền nhận, công nợ, phải hoàn và đã hoàn.
- [ ] Quyền đọc vỏ, đọc sổ và truy cập tài liệu niêm phong không bị gộp thành một quyền.
- [ ] Nhật ký đủ truy vết nhưng không chứa khối niêm phong, thông tin thuốc hoặc bí mật truy cập.

## Tổng kết

Đầu ra của bài là một hợp đồng chuyển siêu dữ liệu có thể truy vết, không phải hướng dẫn làm công việc chuyên môn ở quầy. Gói đến đúng đích, đúng phiên bản và có số liệu viện phí rõ nghĩa mới giúp các bộ phận phối hợp mà không đánh đồng lịch hẹn, lượt khám, tài liệu, tiền và hoạt động thực tế.

## Tài liệu tham khảo

Các trang dưới đây được dùng làm nền tảng khái niệm. Tên trường, trạng thái, số tiền và tình huống của bài là mô hình giả lập cần đặc tả riêng, không được coi là bộ triển khai chuẩn có sẵn.

- [HL7 FHIR R4 DocumentReference, v4.0.1](https://hl7.org/fhir/R4/documentreference.html): tham chiếu và siêu dữ liệu quản lý tài liệu; hữu ích khi tách vỏ khỏi tài liệu được tham chiếu.
- [HL7 FHIR R4 Task, v4.0.1](https://hl7.org/fhir/R4/task.html): theo dõi công việc và trạng thái; dùng để hiểu ranh giới công việc chuyển thông tin.
- [HL7 FHIR R4 Provenance, v4.0.1](https://hl7.org/fhir/R4/provenance.html): mô tả nguồn gốc và các hoạt động tạo hoặc sửa một phiên bản tài nguyên.
- [HL7 FHIR R4 AuditEvent, v4.0.1](https://hl7.org/fhir/R4/auditevent.html): nhật ký sự kiện cho kiểm toán và giám sát truy cập, sử dụng dữ liệu.
