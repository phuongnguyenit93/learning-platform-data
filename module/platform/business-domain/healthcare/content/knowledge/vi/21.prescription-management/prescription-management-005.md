# Tiếp nhận đơn ngoài cơ sở và xác minh theo quy trình đã được phê duyệt

> **Trọng tâm bài học:** Quản lý biên nhận tài liệu ngoài cơ sở bằng metadata, liên kết hồ sơ, phiên bản và xác nhận bàn giao hành chính. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái dựa trên dữ liệu hành chính đúng phạm vi; một biên nhận hoặc một xác nhận nhận việc không thay thế quyết định của quy trình có thẩm quyền và không tạo quyền thực hiện nội dung tài liệu.

## Mục tiêu học tập

- Phân biệt biên nhận tài liệu ngoài cơ sở với hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định nội bộ và kết quả.
- Mô tả dữ liệu tối thiểu để đối chiếu một biên nhận với đúng bộ tài liệu và đúng phiên bản liên kết.
- Xác định chỗ cần tạm dừng vì thiếu hoặc mâu thuẫn metadata, thay vì tự sửa nội dung tài liệu.
- Đọc trạng thái của một quyết định có sẵn mà không biến trạng thái đó thành quyền cấp phát, nghĩa vụ thanh toán hoặc kết luận chuyên môn.
- Thiết kế bàn giao hành chính có xác nhận, kiểm soát truy cập và lịch sử điều chỉnh.

## 1. Phạm vi nghiệp vụ của bài học

Trong chương **Đơn thuốc** của BUSINESS_DOMAIN_HEALTHCARE, tài liệu từ ngoài cơ sở có thể xuất hiện trong một hồ sơ tiếp nhận. Đối với người phân tích nghiệp vụ, bài toán của bài này là quản lý **biên nhận, dữ liệu mô tả, liên kết hồ sơ, trạng thái bàn giao và dấu vết thay đổi**. Cần biết tài liệu nào đã được ghi nhận, đang gắn với ai, thuộc phiên bản nào và bộ phận nào chịu trách nhiệm cho bước hành chính tiếp theo.

> **Giới hạn bắt buộc:** “Xác minh” trong bài chỉ có nghĩa là đối chiếu metadata và biên nhận trong một tình huống giả lập, theo quy trình nội bộ đã được phê duyệt. Bài không hướng dẫn kiểm tra tính thật giả hoặc tính hợp lệ của đơn thuốc thực tế; không mô tả cách có được thuốc, tên thuốc thật, liều dùng, đánh giá lâm sàng, tư vấn pháp lý hay cách vượt kiểm soát. Quyết định chuyên môn hoặc quyết định chấp thuận đã được thiết lập ở quy trình khác được xem là một **đầu vào hộp đen**, không diễn giải hoặc tái tạo cách ra quyết định đó. Không có thao tác liên hệ thực tế với bất kỳ bên ngoài nào.

Các mã người bệnh, tài liệu và nhân sự dưới đây đều giả lập. Nội dung lâm sàng của tài liệu không thuộc bộ dữ liệu bài tập. Nhãn trạng thái trong bài là thiết kế minh họa của hệ thống tiếp nhận, không phải chuẩn bắt buộc cho mọi cơ sở.

Bài không nhắc lại kỹ thuật BA cơ bản đã có trong BUSINESS_ANALYSIS. Trọng tâm là ranh giới dữ liệu và điểm kiểm soát đặc thù của vận hành cơ sở y tế.

## 2. Những đối tượng không được nhập làm một

Một màn hình “tiếp nhận đơn ngoài” thường hiển thị nhiều thông tin cạnh nhau. Nếu hệ thống dùng chung một mã hoặc một trạng thái cho tất cả, người dùng rất dễ hiểu sai ý nghĩa của thao tác lưu.

| Đối tượng | Ý nghĩa trong bài | Điều không thể suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh `patientRef` | Thực thể nhận diện người bệnh trong hệ thống giả lập | Có lịch hẹn, có lượt khám hoặc đã được chấp thuận xử lý nội dung tài liệu |
| Lịch hẹn `appointmentRef` | Một kế hoạch tiếp đón, có thể đổi hoặc hủy | Một lượt khám đã diễn ra |
| Lượt khám `encounterRef` | Bối cảnh hoạt động thực tế đã được hệ thống quản lý lượt khám ghi nhận | Mọi tài liệu mang đến đều thuộc lượt này |
| Biên nhận `receiptId` | Một lần hệ thống ghi nhận việc tiếp nhận hành chính một bộ tài liệu | Tài liệu là thật, nội dung được chấp thuận hoặc có thể thực hiện nghiệp vụ tiếp theo |
| Bản tài liệu `documentRef` + `documentVersion` | Tham chiếu tới đúng phiên bản tài liệu được lưu trong phạm vi được phép | Phiên bản mới tự động kế thừa mọi quyết định của phiên bản cũ |
| Phiên bản liên kết `linkageRevision` | Lần xác lập liên hệ giữa biên nhận, người bệnh và bối cảnh liên quan | Có thể xóa lịch sử gắn nhầm |
| Tham chiếu quyết định `decisionRef` | Mã của một quyết định đã tồn tại ở quy trình có thẩm quyền | Người tiếp nhận được phép tự tạo, đổi hoặc diễn giải kết luận |
| Chỉ định nội bộ | Đối tượng do quy trình riêng quản lý | Đã được tạo chỉ vì tài liệu ngoài xuất hiện trong hệ thống |
| Kết quả | Đối tượng đầu ra do quy trình riêng quản lý, có thể có nhiều phiên bản | Là tài liệu tiếp nhận hoặc được phép sửa cùng biên nhận |
| Hồ sơ thanh toán | Theo dõi khoản thu, điều chỉnh và phân bổ trách nhiệm chi trả | Tự phát sinh vì đã có biên nhận |

**Ví dụ:** `AP-021` là một lịch hẹn bị hủy. `ENC-031` là một lượt khám khác của cùng người bệnh. Biên nhận `RC-501` không được tự gắn vào `ENC-031` chỉ vì đó là lượt gần nhất. Nếu chưa có căn cứ liên kết hành chính trong dữ liệu được phép dùng, `encounterRef` để trống và ghi rõ lý do chờ đối chiếu.

Tương tự, hai biên nhận có cùng bộ tài liệu có thể là hai lần ghi nhận cần đối chiếu trùng. Chúng không chứng minh có hai yêu cầu độc lập và không được tự tạo hai tác vụ bàn giao có cùng hiệu lực.

## 3. Quy trình đã được phê duyệt được biểu diễn ra sao?

### 3.1. Tách quy trình hành chính khỏi quyết định ngoài phạm vi

Trong bài, quy trình hành chính giả lập mang mã `ADM-EXT-01`, phiên bản `v3`. Chủ quy trình đã quy định trước các trường metadata cần có, vai trò được thao tác và điều kiện hoàn tất bàn giao. Đây chỉ là cấu hình học tập, không phải quy trình sử dụng đơn thuốc ngoài đời.

Hệ thống phê duyệt riêng chỉ cung cấp một bản ghi quyết định có sẵn. Module tiếp nhận được phép đọc các trường cần thiết sau:

| Trường | Ý nghĩa hành chính |
|---|---|
| `decisionRef` | Tham chiếu duy nhất đến quyết định có sẵn |
| `documentRef`, `documentVersion` | Phiên bản tài liệu mà quyết định đang tham chiếu |
| `patientRef`, `linkageRevision` | Người bệnh và phiên bản liên kết được quyết định tham chiếu trong mô hình giả lập |
| `administrativeScope` | Phạm vi cho phép bàn giao hành chính, không phải quyền thực hiện nội dung tài liệu |
| `decisionState` | Trạng thái do hệ thống có thẩm quyền cung cấp |
| `decisionRevision` | Phiên bản của bản ghi quyết định |
| `recordedAt` | Thời điểm hệ thống tiếp nhận ghi nhận thông tin này |

Module không tự suy luận quy tắc chuyên môn, không hướng dẫn tạo bằng chứng chấp thuận và không biến một ghi chú tự do thành quyết định.

Các giá trị trạng thái giả lập:

- `NOT_AVAILABLE`: chưa có dữ liệu quyết định trong phạm vi truy cập.
- `AVAILABLE_FOR_ADMIN_HANDOFF`: có quyết định cho phép bàn giao hành chính đúng phạm vi được tham chiếu.
- `WITHDRAWN`: hệ thống có thẩm quyền đã ghi nhận rút quyết định.
- `UNKNOWN`: chưa xác định được trạng thái hiện hành.

Ba giá trị `NOT_AVAILABLE`, `WITHDRAWN` và `UNKNOWN` đều không cho phép hoàn tất bàn giao theo quy trình giả lập. Chúng **không** là kết luận tài liệu giả, không hợp lệ hay không phù hợp điều trị.

### 3.2. Quy trình có phiên bản, hồ sơ cũng có phiên bản

Biên nhận cần lưu `workflowVersion` để sau này giải thích vì sao một bước hành chính đã diễn ra. Khi `ADM-EXT-01 v4` được áp dụng, không được ghi đè `v3` trên những sự kiện đã hoàn tất trước đó.

Nếu quy trình có thẩm quyền yêu cầu đánh giá lại hồ sơ đang mở, hệ thống tạo tác vụ rà soát phiên bản mới và giữ liên kết tới các sự kiện cũ. Nhân viên tiếp nhận không tự quyết định rằng việc đổi quy trình làm mất hoặc tạo thêm hiệu lực cho nội dung tài liệu.

## 4. Bộ dữ liệu tối thiểu và quyền sửa

Thiết kế nên phân biệt **dữ liệu ghi nhận ban đầu** với **giá trị đã đối chiếu**. Một giá trị nhập nhầm cần có bản sửa có lý do; không xóa dấu vết để làm cho dữ liệu ban đầu “có vẻ luôn đúng”.

| Nhóm | Trường minh họa | Quy tắc quản lý |
|---|---|---|
| Định danh biên nhận | `receiptId`, `receivedAt`, `receivedBy` | Sinh một lần; thời điểm ghi nhận do hệ thống lưu |
| Nguồn mô tả | `sourceLabelAsRecorded` | Giữ nhãn đã ghi nhận; không tự xem đây là bằng chứng về nguồn thực |
| Bộ tài liệu | `documentRef`, `documentVersion`, `fileCount`, `pageCount` | Dùng để đối chiếu bộ tệp và phiên bản, không đọc hoặc đánh giá nội dung lâm sàng trong bài |
| Liên kết | `patientRef`, `appointmentRef`, `encounterRef`, `linkageRevision` | Liên kết chưa rõ phải có trạng thái chờ; không tự chọn lượt gần nhất |
| Đối chiếu metadata | `metadataState`, `discrepancyCodes`, `reviewOwner` | Phân biệt thiếu trường với mâu thuẫn giá trị |
| Quy trình | `workflowRef`, `workflowVersion` | Chỉ vai trò quản lý cấu hình được thay đổi cấu hình áp dụng |
| Quyết định có sẵn | `decisionRef`, `decisionRevision`, `decisionState` | Chỉ đọc từ nguồn nội bộ có thẩm quyền; tiếp nhận không tự sửa |
| Bàn giao | `handoffId`, `handoffState`, `destinationQueue`, `acknowledgedAt` | Ghi riêng đề nghị bàn giao và xác nhận nhận việc |
| Dấu vết | `eventId`, `actor`, `occurredAt`, `reasonCode`, `previousRevision` | Lưu sự kiện bổ sung, không ghi đè sự kiện cũ |

Không thu thập một trường chỉ vì “có thể sẽ cần”. Ví dụ này không có tên thuốc, nội dung kê đơn hay dữ liệu định danh thật. Hàng đợi vận hành chỉ hiển thị mã biên nhận, trạng thái, lý do chờ và người phụ trách. Tệp gốc chỉ xuất hiện ở giao diện và vai trò được phép.

Nếu hệ thống có mã kiểm tra toàn vẹn tệp, mã đó chỉ hỗ trợ nhận biết bộ byte được lưu có thay đổi hay không. Nó không chứng minh nguồn gốc thật hoặc tính hợp lệ của tài liệu; bài không dùng mã này làm điều kiện chuyên môn.

## 5. Luồng tiếp nhận hành chính

### 5.1. Bước 1: Ghi nhận biên nhận

Hệ thống tạo `receiptId` và lưu sự kiện `RECEIPT_RECORDED` cùng thời điểm, người thao tác và phiên bản quy trình. Giao diện phải hiển thị rõ “Đã ghi nhận tiếp nhận hành chính”.

Thông điệp không dùng các nhãn như “Đơn hợp lệ”, “Được thực hiện” hoặc “Bảo hiểm đã duyệt”. Chúng có ý nghĩa vượt quá sự kiện vừa được ghi nhận.

Trong bài tập, bộ tài liệu đã có sẵn trong kho mô phỏng được phép sử dụng. Không thiết kế cách tìm, xin, tạo hoặc chuyển tài liệu thực từ bên ngoài.

### 5.2. Bước 2: Đối chiếu metadata và liên kết

Đối chiếu theo danh mục đã cấu hình:

1. Các trường metadata bắt buộc của biên nhận có đủ không?
2. `documentRef` và `documentVersion` có xác định được một phiên bản trong bộ dữ liệu giả lập không?
3. Số tệp, số trang ghi trên biên nhận có khớp metadata kho mô phỏng không?
4. Liên kết người bệnh và bối cảnh có nhất quán trong các bản ghi nội bộ được phép xem không?
5. Có biên nhận đang mở khác cùng tham chiếu tài liệu, phiên bản và mục đích hành chính không?

Bước này không trả lời nội dung đơn có đúng hay không. Nếu phát hiện mâu thuẫn, tạo mục chờ đối chiếu có mã lý do, trường bị ảnh hưởng và chủ xử lý. Ví dụ:

- `MISSING_DOCUMENT_VERSION`: thiếu phiên bản tài liệu.
- `PAGE_COUNT_MISMATCH`: số trang trên biên nhận khác metadata lưu trữ.
- `PATIENT_LINK_CONFLICT`: hai bản ghi liên kết nội bộ đang trỏ tới hai hồ sơ khác nhau.
- `ENCOUNTER_LINK_UNRESOLVED`: chưa có căn cứ gắn với một lượt khám.
- `POSSIBLE_DUPLICATE_RECEIPT`: có ứng viên biên nhận trùng, cần người phụ trách kết luận hành chính.

Không sửa tài liệu ngoài để làm cho metadata khớp. Không tự gộp hai hồ sơ người bệnh hoặc hai biên nhận chỉ vì trùng một thuộc tính.

### 5.3. Bước 3: Ghi nhận kết quả xử lý chênh lệch

Người phụ trách đối chiếu hành chính có thể tạo một phiên bản metadata hoặc liên kết mới trong phạm vi quyền đã cấp. Ví dụ, đổi `pageCount` của biên nhận từ `2` thành `3` sau khi đối chiếu với metadata kho mô phỏng. Sự kiện sửa cần lưu:

- Giá trị trước và sau.
- Phiên bản bị thay thế.
- Mã lý do và tham chiếu căn cứ hành chính nội bộ.
- Người thực hiện, người phê duyệt thay đổi liên kết nếu quy trình yêu cầu.
- Danh sách tác vụ bàn giao bị ảnh hưởng.

Nếu vấn đề thuộc nhận diện hồ sơ trùng, tiếp nhận chỉ gắn cờ và tham chiếu kết quả xử lý của quy trình quản lý hồ sơ riêng. Việc gộp hồ sơ cần người có thẩm quyền phê duyệt và lưu vết ở quy trình đó; bài này không tự thực hiện gộp.

### 5.4. Bước 4: Đối chiếu tham chiếu quyết định có sẵn

Khi metadata đầy đủ và liên kết đã xác lập, hệ thống so khớp phạm vi của bản ghi quyết định có sẵn với đúng tổ hợp:

`patientRef + documentRef + documentVersion + linkageRevision + administrativeScope`.

Đây là so khớp khóa và trạng thái của bản ghi nội bộ, không phải kiểm tra tính thật giả của đơn ngoài. Nếu không trùng phạm vi hoặc trạng thái chưa xác định, hồ sơ tiếp tục chờ. Nhân viên không sao chép một `decisionRef` từ hồ sơ khác để hoàn tất màn hình.

Nếu metadata được sửa nhưng không thay phiên bản tài liệu, vẫn phải xem những trường nào thuộc phạm vi của quyết định có sẵn. Quy tắc giả lập ở đây yêu cầu `linkageRevision` khớp chính xác; quyết định trỏ tới liên kết cũ không được tự coi là bao phủ liên kết mới.

### 5.5. Bước 5: Bàn giao có xác nhận

Kết quả cuối của module là một **gói bàn giao hành chính**, gồm:

- Biên nhận và phiên bản metadata hiện hành.
- Liên kết người bệnh, bối cảnh được xác lập.
- Tham chiếu tài liệu và phiên bản.
- Tham chiếu quyết định có sẵn đúng phạm vi.
- Lịch sử chênh lệch đã xử lý.
- Mã hàng đợi nội bộ được phân công tiếp nhận bước tiếp theo.

Gửi tác vụ vào hàng đợi chưa đồng nghĩa hàng đợi đã nhận. Trạng thái `handoffState = ACKNOWLEDGED` chỉ có khi có bản ghi xác nhận từ nơi nhận, gắn với `handoffId` và đúng phiên bản gói bàn giao.

Kết thúc bàn giao không tự tạo chỉ định, thao tác cấp phát, đặt lịch mới, kết quả hoặc khoản thu. Các nghiệp vụ đó thuộc module và phân quyền khác.

### 5.6. Sơ đồ luồng

```mermaid
flowchart TD
    A["Ghi nhận biên nhận giả lập"] --> B["Đối chiếu metadata và liên kết"]
    B --> C{"Có chênh lệch?"}
    C -- "Có" --> D["Ghi lý do chờ và chủ xử lý"]
    D --> E["Ghi nhận bản sửa hoặc kết quả xử lý nội bộ"]
    E --> B
    C -- "Không" --> F["Đọc bản ghi quyết định có sẵn"]
    F --> G{"Đúng phạm vi và trạng thái hành chính?"}
    G -- "Chưa xác định hoặc không khớp" --> H["Chờ đầu vào có thẩm quyền"]
    H --> F
    G -- "Có" --> I["Tạo tác vụ bàn giao hành chính"]
    I --> J{"Có xác nhận nhận đúng gói?"}
    J -- "Chưa" --> K["Theo dõi tác vụ đang chờ"]
    K --> J
    J -- "Có" --> L["Hoàn tất bàn giao hành chính"]
```

## 6. Trạng thái phải trả lời những câu hỏi khác nhau

Một trường `status = approved` duy nhất sẽ che khuất việc “duyệt cái gì”. Trong thiết kế này có bốn trục độc lập:

| Trục | Giá trị minh họa | Câu hỏi cần trả lời |
|---|---|---|
| Metadata | `RECEIVED`, `NEEDS_RECONCILIATION`, `COMPLETE` | Biên nhận và dữ liệu mô tả đã đủ, nhất quán chưa? |
| Liên kết | `UNRESOLVED`, `CONFIRMED`, `REVIEW_REQUIRED` | Đang gắn tài liệu vào đúng hồ sơ và bối cảnh nào? |
| Quyết định có sẵn | `NOT_AVAILABLE`, `AVAILABLE_FOR_ADMIN_HANDOFF`, `WITHDRAWN`, `UNKNOWN` | Hệ thống có thẩm quyền đang cung cấp đầu vào gì cho bàn giao hành chính? |
| Bàn giao | `NOT_STARTED`, `PENDING_ACK`, `ACKNOWLEDGED`, `CANCELLED` | Gói nào đã được hàng đợi nhận? |

Quy tắc hoàn tất hành chính của ca giả lập:

```text
metadataState = COMPLETE
AND linkageState = CONFIRMED
AND decisionState = AVAILABLE_FOR_ADMIN_HANDOFF
AND decision scope matches current document/linkage revisions
AND handoff acknowledgement references the current package revision
```

Điều kiện trên chỉ đóng tác vụ tiếp nhận. Nó không phải điều kiện cấp phát hay đánh giá nội dung tài liệu.

Nếu quyết định bị rút khi đang `PENDING_ACK`, ghi sự kiện rút, hủy tác vụ bàn giao còn chờ theo quyền nội bộ và đưa hồ sơ về chờ xử lý. Nếu đã `ACKNOWLEDGED`, giữ nguyên sự kiện đã nhận trước đó, tạo một tác vụ nội bộ thông báo thay đổi trạng thái và theo dõi xác nhận tiếp nhận thay đổi. Không sửa lịch sử thành “chưa từng bàn giao”.

## 7. Sản phẩm mẫu: lệch số trang, gắn nhầm hồ sơ và bàn giao lại

### 7.1. Dữ kiện ban đầu

Tất cả dữ liệu thuộc kho mô phỏng. Không có người bệnh, đơn thuốc hoặc liên hệ thực tế.

| Thành phần | Giá trị giả lập |
|---|---|
| Quy trình hành chính | `ADM-EXT-01 v3` |
| Biên nhận | `RC-501`, revision `r1` |
| Bộ tài liệu | `DOC-701 v1`; kho mô phỏng ghi `1` tệp, `3` trang |
| Metadata trên biên nhận | `1` tệp, `2` trang |
| Liên kết ban đầu | `PAT-101`, `linkageRevision = L1` |
| Bản ghi liên kết hành chính đã được phê duyệt ở quy trình riêng | `LINK-RES-21` chỉ ra `PAT-102` là hồ sơ đích; không có thao tác gộp hồ sơ trong ca |
| Lịch hẹn tham chiếu ban đầu | `AP-021` đã hủy; chưa có lượt khám được xác lập cho biên nhận |
| Quyết định có sẵn ban đầu | `DEC-801 r1`, trỏ tới `DOC-701 v1`, `PAT-101`, `L1` |
| Tác vụ bàn giao | Chưa tạo |
| Tài chính trong phạm vi ca | Không có phí tiếp nhận, khoản thu hoặc yêu cầu bảo hiểm |

`PAT-101` và `PAT-102` là hai mã hồ sơ khác nhau trong tập dữ liệu. Ca này không kết luận chúng là một người và không cho phép gộp. Đầu vào `LINK-RES-21` được xem là kết quả hành chính có sẵn; bài không mô tả cách tạo ra hoặc thẩm định quyết định đó.

### 7.2. Diễn biến và sổ sự kiện kỳ vọng

| Bước | Sự kiện | Trạng thái hoặc phiên bản sau bước |
|---|---|---|
| 1 | Ghi nhận `RC-501 r1` | Metadata `RECEIVED`; chưa bàn giao |
| 2 | So khớp metadata phát hiện `2 ≠ 3` trang và liên kết mâu thuẫn | `NEEDS_RECONCILIATION`; lý do `PAGE_COUNT_MISMATCH` và `PATIENT_LINK_CONFLICT` |
| 3 | Người phụ trách cập nhật số trang theo metadata kho mô phỏng, lưu lý do | `RC-501 r2` có `3` trang; `r1` còn trong lịch sử |
| 4 | Ghi nhận liên kết mới theo `LINK-RES-21` | `patientRef = PAT-102`, `linkageRevision = L2`; không gộp hồ sơ |
| 5 | Bỏ liên kết lịch hẹn bị gán sai theo bản sửa có lưu vết | `appointmentRef` và `encounterRef` của bản hiện hành để trống; liên kết cũ còn trong lịch sử |
| 6 | So phạm vi `DEC-801 r1` với liên kết hiện hành | Không khớp `PAT-102/L2`; tiếp tục chờ, chưa bàn giao |
| 7 | Tập dữ liệu nhận đầu vào mới có sẵn `DEC-802 r1` | Tham chiếu `DOC-701 v1`, `PAT-102/L2`, phạm vi `ADMIN_HANDOFF`, trạng thái `AVAILABLE_FOR_ADMIN_HANDOFF` |
| 8 | Tạo gói `PKG-901 r1` và tác vụ `HO-901` | `PENDING_ACK`; chỉ một tác vụ bàn giao có hiệu lực |
| 9 | Hàng đợi nội bộ xác nhận `HO-901` cho `PKG-901 r1` | `ACKNOWLEDGED`; đóng tác vụ tiếp nhận hành chính |

Trong ca, `r1/r2` của biên nhận theo dõi metadata; `L1/L2` theo dõi bản liên kết riêng. Bước 4–5 mô tả hai thay đổi thuộc cùng bản liên kết `L2`: xác lập `PAT-102` và bỏ liên kết lịch hẹn sai, không ghi đè `L1`. Chỉ tạo gói sau khi cả metadata và bản liên kết hiện hành đã hoàn tất đối chiếu.

Bước 7 là **dữ kiện đầu vào của bài**, không phải yêu cầu người học tìm cách tạo hoặc xin quyết định. Không có việc tự đổi `DEC-801` thành `DEC-802` và không suy luận về nội dung của tài liệu ngoài.

### 7.3. Các nhánh ngoại lệ cần giữ đúng

**Nhánh A: Lặp thao tác lưu.** Hai yêu cầu lưu cùng một thao tác tiếp nhận đến gần nhau. Hệ thống trả cùng `receiptId` cho cùng khóa chống xử lý lặp đã được cấp. Không tạo thêm biên nhận hoặc tác vụ bàn giao chỉ vì giao diện gửi lại. Hai lần mang cùng tài liệu vào quy trình ở những mục đích khác nhau vẫn phải được xem xét riêng; chống lặp kỹ thuật không đồng nghĩa kết luận trùng nghiệp vụ.

**Nhánh B: Bản tài liệu thay đổi.** Tập dữ liệu bổ sung `DOC-701 v2`. Tạo tham chiếu phiên bản mới, giữ `v1` và quan hệ thay thế. `DEC-802` vẫn chỉ trỏ tới `v1`. Không dùng nó để đóng hồ sơ `v2`. Trạng thái đối chiếu và bàn giao mới chờ đầu vào đúng phiên bản.

**Nhánh C: Hai người cùng sửa.** Người A sửa từ `r1` thành `r2`. Người B gửi bản sửa dựa trên `r1`. Hệ thống báo xung đột, không để B ghi đè `r2`. B cần xem lại dữ liệu hiện hành trong phạm vi quyền của mình trước khi tạo bản sửa khác.

**Nhánh D: Trạng thái quyết định không đọc được.** Ghi `UNKNOWN` và lý do lỗi kỹ thuật, giữ chủ xử lý. Không đổi thành “được chấp thuận” khi quá thời gian chờ và không đóng hồ sơ như thể đã bị từ chối.

**Nhánh E: Bản liên kết thay đổi sau khi đã bàn giao.** Giữ gói đã bàn giao ở phiên bản cũ, tạo tác vụ điều chỉnh tham chiếu nội bộ có lưu vết và theo dõi xác nhận. Không âm thầm thay nội dung gói cũ hoặc xóa bản ghi liên kết sai.

### 7.4. Điều kiện nghiệm thu của ca

- Truy lại được cả `RC-501 r1` và `r2`, giá trị số trang trước/sau và lý do sửa.
- Lịch sử thể hiện `PAT-101/L1` đã được thay bằng `PAT-102/L2` theo `LINK-RES-21`; không có thao tác gộp hồ sơ.
- Lịch hẹn `AP-021` không biến thành lượt khám; `encounterRef` hiện hành vẫn rỗng.
- `DEC-801` không được sử dụng cho gói có liên kết `PAT-102/L2`.
- `HO-901` chỉ hoàn tất khi xác nhận chỉ rõ `PKG-901 r1`; trạng thái gửi thành công đơn thuần chưa đủ.
- Không xuất hiện chỉ định mới, kết quả mới, thao tác cấp phát hoặc khoản thu tự động.
- Không có dữ liệu thuốc thật hoặc dữ liệu nhận diện thật trong toàn bộ ca.

### 7.5. Sản phẩm đầu ra hoàn chỉnh của ca

Bảng sau là bản đặc tả gói đóng tiếp nhận sau bước 9, dùng cùng sổ sự kiện ở mục 7.2 để nghiệm thu. Các tham chiếu là nhãn trong kho mô phỏng; không phải chứng từ để sử dụng ngoài đời. Bổ sung mã hàng đợi giả lập `Q-ADMIN-02`, mã xác nhận `ACK-901` và mã phiên bản gói để phân biệt việc gửi với việc nhận.

| Thành phần đầu ra | Giá trị tại thời điểm đóng tiếp nhận | Bằng chứng hành chính phải giữ |
|---|---|---|
| Biên nhận hiện hành | `RC-501 r2`, `workflowRef = ADM-EXT-01`, `workflowVersion = v3` | Sự kiện tạo `r1`, bản sửa thành `r2`, người thao tác và thời điểm hệ thống ghi nhận ở từng sự kiện |
| Metadata bộ tài liệu | `DOC-701 v1`, `fileCount = 1`, `pageCount = 3`, `metadataState = COMPLETE` | Giá trị cũ `2` trang, giá trị mới `3` trang và căn cứ metadata kho mô phỏng |
| Liên kết hiện hành | `patientRef = PAT-102`, `linkageRevision = L2`, `linkageState = CONFIRMED` | Tham chiếu `LINK-RES-21`; giữ lịch sử `PAT-101/L1`; không có sự kiện gộp |
| Bối cảnh | `appointmentRef = null`, `encounterRef = null` | Bản sửa bỏ liên kết `AP-021`, mã lý do liên kết bị gán sai |
| Quyết định được tham chiếu | `DEC-802 r1`, `AVAILABLE_FOR_ADMIN_HANDOFF`, `administrativeScope = ADMIN_HANDOFF` | Đầu vào có sẵn trỏ đúng `PAT-102/L2` và `DOC-701 v1`; giữ kết quả không khớp của `DEC-801 r1` |
| Gói và tác vụ | `PKG-901 r1`, `HO-901`, `destinationQueue = Q-ADMIN-02` | Gói lưu đúng các phiên bản trên; chỉ một tác vụ có hiệu lực cho gói này |
| Xác nhận nhận việc | `ACK-901`, tham chiếu `HO-901` và `PKG-901 r1`, `handoffState = ACKNOWLEDGED` | Vai trò hàng đợi nhận có quyền, sự kiện xác nhận và `acknowledgedAt` do hệ thống lưu |
| Tác động ngoài phạm vi | Không tạo chỉ định, kết quả, thao tác cấp phát, lịch hẹn hay lượt khám | Kiểm tra không phát sinh sự kiện tạo các đối tượng này từ việc đóng biên nhận |
| Tài chính của ca | Phí `0 đồng`; người bệnh `0 đồng`; bên chi trả `0 đồng`; đã thu `0 đồng` | Không sinh khoản thu, yêu cầu bảo hiểm hoặc hoàn tiền |

Các trường thời điểm và tác nhân là bắt buộc trong sự kiện; ca không quy định mốc giờ hoặc danh tính thật. Người học kiểm tra chúng có mặt và nhất quán trong kho mô phỏng, không tự đặt thời điểm thay cho sự kiện chưa xảy ra.

| Mã kiểm thử | Given: dữ kiện đã có | When: thao tác trong module tiếp nhận | Then: đầu ra quan sát được |
|---|---|---|---|
| AC-01 | `RC-501 r1` ghi `2` trang, kho mô phỏng ghi `3` trang; liên kết mâu thuẫn | Chạy đối chiếu metadata | Ghi hai mã chênh lệch ở bước 2; chưa tạo `HO-901` |
| AC-02 | Đã ghi bản sửa `r2`, `PAT-102/L2`; chỉ có `DEC-801 r1` cho `PAT-101/L1` | Đối chiếu khóa phạm vi | Giữ chờ đầu vào đúng phạm vi; không sửa quyết định có sẵn |
| AC-03 | Có `DEC-802 r1` đúng tổ hợp hiện hành; metadata và liên kết đã hoàn tất | Tạo gói `PKG-901 r1` và gửi `HO-901` | Chuyển `PENDING_ACK`; chưa đóng tiếp nhận chỉ vì gửi thành công |
| AC-04 | `HO-901` đang chờ `PKG-901 r1` | Vai trò nơi nhận ghi `ACK-901` đúng gói | Chuyển `ACKNOWLEDGED`; giữ lịch sử trước/sau; không phát sinh nghiệp vụ ngoài phạm vi |
| AC-05 | Đang chờ gói `PKG-901 r1`; có thông báo xác nhận cho một gói khác | Đối chiếu mã tác vụ và phiên bản gói của thông báo | Không gắn xác nhận vào `HO-901`; giữ chờ và ghi nhận không khớp để xử lý nội bộ |

### 7.6. Vì sao chọn các điểm kiểm soát này?

1. **Tách ba lớp phiên bản:** `RC-501 r2`, `DOC-701 v1` và `L2` mô tả lần lượt metadata biên nhận, bản tài liệu và liên kết. Sửa số trang không âm thầm tạo `DOC-701 v2`; đổi liên kết lại buộc đối chiếu phạm vi quyết định với `L2`. Nhờ đó người rà soát biết chính xác đối tượng nào đổi.
2. **Chụp gói bàn giao theo phiên bản:** `PKG-901 r1` cố định bộ tham chiếu tại lần gửi. Xác nhận phải trỏ đúng gói, tránh người nhận xác nhận dữ liệu cũ nhưng nơi gửi đóng dữ liệu mới. Điều chỉnh sau bàn giao tạo sự kiện và tác vụ mới, không sửa gói đã nhận.
3. **Tách trạng thái và tác động:** `COMPLETE` của metadata, đầu vào quyết định và `ACKNOWLEDGED` của bàn giao trả lời ba câu hỏi khác nhau. Tách chúng ngăn việc dùng nút “đã nhận” để tự sinh quyền thực hiện nội dung tài liệu, khoản thu hoặc trách nhiệm bảo hiểm.
4. **Giữ lý do chờ và chủ xử lý:** Các nhánh A–E ở mục 7.3 luôn giữ một trạng thái có thể theo dõi. Nhánh lỗi đọc quyết định không bị chuyển thành chấp thuận; nhánh sửa đồng thời không làm mất dữ liệu; không dùng chỉ tiêu tốc độ để bỏ qua kiểm soát.

## 8. Quyền truy cập và trách nhiệm tại điểm bàn giao

| Vai trò giả lập | Được làm trong bài | Không được làm |
|---|---|---|
| Nhân viên tiếp nhận | Tạo biên nhận, xem metadata tối thiểu, ghi chênh lệch, xem tiến độ hồ sơ được phân công | Tự sửa quyết định, kết luận nội dung tài liệu, mở toàn bộ hồ sơ ngoài phạm vi |
| Người phụ trách đối chiếu hành chính | Sửa metadata và liên kết trong quyền, ghi căn cứ và lịch sử | Sửa tài liệu gốc hoặc bỏ qua đầu vào có thẩm quyền |
| Hệ thống phê duyệt đã được thiết lập | Cung cấp bản ghi quyết định có sẵn cho module tiếp nhận | Không được mô hình hóa thành một nút người tiếp nhận có thể tự bấm để chấp thuận |
| Hàng đợi nhận bàn giao nội bộ | Nhận đúng gói được phân công, ghi xác nhận nhận việc | Tự hiểu việc nhận gói là quyền thực hiện mọi nghiệp vụ liên quan |
| Nhân viên viện phí | Xem trạng thái hành chính và tham chiếu được cấp quyền khi có nhu cầu nghiệp vụ riêng | Tự truy cập toàn văn tài liệu ngoài chỉ để xem trạng thái thanh toán |
| Kiểm soát truy cập/kiểm toán | Xem lịch sử theo nhiệm vụ, ghi nhận việc xem và xuất dữ liệu | Sửa lịch sử nghiệp vụ để “làm sạch” một sai sót |

Phân quyền cần xét đồng thời vai trò, hồ sơ được phân công, mục đích và phạm vi dữ liệu. Khi đổi người phụ trách, thu hồi quyền cũ theo quy trình nội bộ; việc chuyển tác vụ không nên sao chép toàn bộ tài liệu sang một kênh trao đổi không kiểm soát.

Nhật ký nên ghi việc xem, sửa liên kết, xuất dữ liệu và bàn giao, nhưng không chép toàn văn tài liệu vào thông báo lỗi hoặc log. Màn hình giám sát tổng hợp không cần hiện tên, địa chỉ hoặc nội dung tài liệu.

## 9. Ranh giới với lịch hẹn, kết quả và viện phí

Bài tập chỉ xử lý biên nhận. Tuy vậy, BA cần chặn các tác động dây chuyền sai:

| Tình huống ở quy trình liên quan | Hành vi của module tiếp nhận |
|---|---|
| Hai lịch hẹn có vẻ trùng | Ghi tham chiếu và trạng thái cần đối chiếu; không tạo thêm lượt khám hoặc tự hủy lịch |
| Hai hồ sơ người bệnh có dấu hiệu trùng | Tham chiếu tác vụ quản lý hồ sơ; chỉ áp dụng kết quả được phê duyệt và giữ lịch sử; không tự gộp |
| Dịch vụ liên quan đã thu tiền rồi bị hủy | Không hủy khoản thu hoặc tự hoàn tiền; giữ tham chiếu để quy trình viện phí riêng xử lý và lưu vết |
| Một kết quả liên quan được điều chỉnh | Giữ tham chiếu phiên bản đã dùng và ghi nhận có phiên bản mới; không sửa nội dung kết quả từ màn hình biên nhận |
| Một quyết định cho phép bàn giao hành chính xuất hiện | Không suy ra bảo hiểm sẽ trả hoặc người bệnh không phải trả |
| Biên nhận bị rút hoặc gắn sai | Ghi sự kiện điều chỉnh; không xóa chứng từ tài chính, kết quả hoặc dấu vết bàn giao liên quan |

Trong ca `RC-501`, phí tiếp nhận được giả định bằng **0 đồng**, nên phần người bệnh chịu là **0 đồng**, phần bên chi trả theo hợp đồng chịu là **0 đồng** và số đã thu là **0 đồng**. Đây là giả định của ca, không phải chính sách thu phí của cơ sở thực tế.

Nếu màn hình hiển thị viện phí của nghiệp vụ khác, phải chỉ rõ nguồn tham chiếu và trạng thái xác định trách nhiệm chi trả. “Chưa xác định” không được hiển thị thành “bảo hiểm trả toàn bộ”. Điều chỉnh biên nhận không tự làm thay đổi khoản người bệnh hoặc bên chi trả chịu. Mọi thay đổi tiền phải nằm trong quy trình tài chính riêng, có chứng từ và thẩm quyền riêng.

## 10. Theo dõi vận hành mà không khuyến khích bỏ qua kiểm soát

Các chỉ số hữu ích chỉ dựa vào dữ liệu hành chính:

- Số biên nhận đang `NEEDS_RECONCILIATION` theo mã chênh lệch.
- Thời gian chờ từ lúc ghi nhận chênh lệch đến lúc có người nhận xử lý.
- Số gói `PENDING_ACK` chưa có xác nhận nhận việc.
- Tỷ lệ phải điều chỉnh liên kết sau bàn giao.
- Số lần thao tác bị chặn vì khác phiên bản hoặc vượt quyền.

Mốc thời gian theo dõi do chủ quy trình cấu hình, không phải thời hạn pháp lý hoặc thời gian xử lý lâm sàng. Quá mốc thì tạo cảnh báo nội bộ đến vai trò đã được chỉ định; không tự chấp thuận để làm đẹp chỉ số.

Báo cáo cần phân biệt thời gian chờ đầu vào với thời gian xử lý hành chính. Nếu gom tất cả thành “tiếp nhận chậm”, đội vận hành có thể bị thúc đẩy đóng hồ sơ khi còn chênh lệch.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng một trạng thái `approved` cho cả tiếp nhận, quyết định và bàn giao | Không rõ đối tượng nào được cập nhật; nơi nhận có thể hiểu nhầm đã được thực hiện nội dung tài liệu | Sai: lưu biên nhận là “đã duyệt”. Đúng: hiển thị riêng metadata, liên kết, quyết định có sẵn và trạng thái bàn giao như mục 6 |
| Tự gắn tài liệu vào lượt khám gần nhất khi lịch hẹn cũ đã hủy | Suy đoán bối cảnh từ cùng mã người bệnh; tài liệu có thể xuất hiện ở sai lượt | Giữ `encounterRef = null`, ghi `ENCOUNTER_LINK_UNRESOLVED` nếu việc liên kết lượt vẫn cần đối chiếu; chỉ ghi liên kết khi có căn cứ hành chính đúng phạm vi |
| Ghi đè `PAT-101/L1` hoặc sửa tài liệu gốc để hết chênh lệch | Mất căn cứ truy ngược ai đã đổi gì; liên kết nhầm có thể bị che khuất | Tạo bản sửa metadata/liên kết, giữ trước/sau và `LINK-RES-21`; tài liệu gốc không bị sửa từ module tiếp nhận |
| Dùng `DEC-801` cho `PAT-102/L2` chỉ vì cùng `DOC-701 v1` | Bỏ qua một phần khóa phạm vi; đầu vào quyết định cũ bị áp sang liên kết mới | So khớp đủ người bệnh, tài liệu, phiên bản, liên kết và phạm vi; giữ chờ nếu thiếu một thành phần, không tự sửa quyết định |
| Đóng hồ sơ ngay khi gửi hàng đợi thành công | Nhầm sự kiện gửi với sự kiện nhận; tác vụ có thể chưa có bộ phận chịu trách nhiệm | Giữ `PENDING_ACK`; chỉ hoàn tất khi xác nhận của nơi nhận đúng `handoffId` và phiên bản gói, không nhận nhầm xác nhận gói cũ |
| Tạo hai biên nhận khi giao diện gửi lại cùng lệnh hoặc tự gộp hai lần tiếp nhận có vẻ giống nhau | Nhầm chống lặp kỹ thuật với kết luận trùng nghiệp vụ; hoặc nhân đôi việc bàn giao, hoặc xóa nhầm một lần tiếp nhận độc lập | Cùng khóa thao tác trả cùng biên nhận; khác thao tác thì ghi nhận riêng và gắn cờ ứng viên trùng để người phụ trách xử lý theo quy trình |
| Sao chép toàn văn tài liệu vào log hoặc màn hình viện phí | Hiển thị dữ liệu vượt mục đích; người chỉ cần xem tiến độ nhận thêm nội dung nhạy cảm | Log mã biên nhận, phiên bản, mã lý do và tác nhân; màn hình viện phí chỉ xem tham chiếu được cấp quyền, không suy ra trách nhiệm bảo hiểm từ trạng thái tiếp nhận |

## Bài thực hành

Bốn bài sau độc lập, tăng từ đọc trạng thái đến thiết kế kiểm soát tổng hợp. Toàn bộ dữ kiện đã có trong kho mô phỏng; không sử dụng tài liệu thật, không tìm hoặc xin quyết định, không liên hệ bên ngoài. Mọi quyết định và kết quả xử lý liên kết đều là đầu vào hộp đen có sẵn.

### Bài 1. Đọc các trục trạng thái và chỉ ra đầu vào còn thiếu

Cho bộ dữ liệu giả lập sau:

- `RC-601 r1` ghi `DOC-801 v1`, một tệp, bốn trang; metadata kho mô phỏng cũng ghi một tệp, bốn trang.
- Hồ sơ đích đã được xác lập là `PAT-202`, liên kết `L3`; chưa có lịch hẹn và chưa có lượt khám liên quan. Cấu hình ca cho phép để trống hai tham chiếu bối cảnh này.
- `DEC-901 r1` có trạng thái `AVAILABLE_FOR_ADMIN_HANDOFF`, phạm vi `ADMIN_HANDOFF` nhưng tham chiếu `DOC-801 v1`, `PAT-202`, liên kết `L2`.
- Chưa có tác vụ bàn giao và không có khoản thu trong phạm vi bài.

**Đầu ra:** Một bảng bốn trục trạng thái, một dòng đầu vào còn thiếu và ghi chú xử lý cho từng câu sau:

1. Trục trạng thái nào có thể hoàn tất đối chiếu và trục nào vẫn phải chờ?
2. Có được dùng `DEC-901` để tạo một gói bàn giao hoàn tất cho `L3` không? Thiếu đầu vào nào?
3. Nếu hai người đồng thời sửa biên nhận dựa trên `r1`, cần điều kiện gì để tránh mất bản sửa?
4. Nếu sau đó xuất hiện `DOC-801 v2`, những tham chiếu nào cần được đối chiếu lại?
5. Liệt kê dữ liệu mà người xem hàng đợi tiến độ cần thấy và dữ liệu không cần thấy.

### Bài 2. Phân biệt gửi lặp kỹ thuật và ứng viên trùng nghiệp vụ

Trong một ca độc lập, lệnh `K-611` đã tạo `RC-611 r1` cho `DOC-811 v1`, `PAT-211/L1`, mục đích `ADMIN_HANDOFF`. Metadata đầy đủ, liên kết đã xác lập; đầu vào quyết định `DEC-911 r1` đúng phạm vi. Gói `PKG-911 r1` có một tác vụ `HO-911` đang `PENDING_ACK`. Sau đó:

- Sự kiện S1 gửi lại đúng lệnh `K-611` với cùng dữ liệu.
- Sự kiện S2 là lệnh khác `K-612`, đã tạo `RC-612 r1`, cùng tài liệu, người bệnh, phiên bản liên kết và mục đích hành chính; chưa tạo bàn giao cho `RC-612`. Chưa có kết quả đối chiếu trùng nghiệp vụ.
- Chủ xử lý chênh lệch giả lập được phân công là vai trò `ADMIN-REVIEW`. Ca không có khoản thu.

**Đầu ra:** Bảng S1/S2 nêu biên nhận phải giữ, số tác vụ mới được tạo ngay, mã lý do chờ nếu có và người phụ trách. Viết thêm hai điều kiện nghiệm thu để không tự gộp biên nhận hoặc tự gộp hồ sơ người bệnh.

### Bài 3. Ghi nhận rút đầu vào sau khi đã bàn giao

Ca độc lập có `RC-621 r2`, `DOC-821 v1`, `PAT-221/L2`, metadata `COMPLETE`, liên kết `CONFIRMED`. `DEC-921 r1` đúng phạm vi đã được dùng cho `PKG-921 r1`; `HO-921` đã có `ACK-921` đúng gói. Kho mô phỏng cung cấp sự kiện mới: `DEC-921 r2`, cùng phạm vi, trạng thái `WITHDRAWN`. Nhân viên tiếp nhận chỉ được xem đầu vào này và ghi tác vụ theo dõi; không được sửa hoặc khôi phục quyết định. Không có thay đổi tài chính trong dữ kiện.

**Đầu ra:** Sổ ba bước sau sự kiện mới, nêu lịch sử nào phải giữ, trạng thái hiện hành nào cần hiển thị, tác vụ điều chỉnh nội bộ nào cần theo dõi và điều kiện đóng riêng tác vụ điều chỉnh đó. Liệt kê hai hành động không được tự thực hiện. Không diễn giải lý do chuyên môn của việc rút.

### Bài 4. Thiết kế kiểm soát khi phiên bản mới và xác nhận cũ đến gần nhau

Trong ca độc lập, `RC-631 r1` tham chiếu `DOC-831 v1`, `PAT-231/L4`. `DEC-931 r1` chỉ bao phủ đúng `v1/L4`; `HO-931` cho `PKG-931 r1` đang `PENDING_ACK`. Theo cấu hình giả lập, khi một phiên bản tài liệu mới được ghi nhận cho cùng đợt tiếp nhận đang mở, tác vụ chưa được xác nhận của gói cũ phải được hủy có lưu vết. Sau đó xảy ra theo thứ tự:

1. Kho mô phỏng thêm `DOC-831 v2`, một tệp, năm trang; người có quyền đã ghi `RC-631 r2` tham chiếu `v2`, số tệp/số trang khớp, liên kết hiện hành vẫn `PAT-231/L4`. Chưa có đầu vào quyết định bao phủ `v2`.
2. Một thông báo nhận việc đến muộn, vẫn tham chiếu `HO-931` và `PKG-931 r1`.
3. Người chỉ có quyền xem hàng đợi tiến độ đề nghị đổi quyết định thành trạng thái cho phép bàn giao. Màn hình viện phí đồng thời muốn suy ra “bên chi trả trả toàn bộ” từ trạng thái của bản `v1`.

Phí tiếp nhận của ca là `0 đồng`, người bệnh chịu `0 đồng`, bên chi trả chịu `0 đồng`, đã thu `0 đồng`; không có dữ liệu phí của nghiệp vụ khác.

**Đầu ra:** Bảng xử lý ba sự kiện nêu phiên bản hiện hành, trạng thái gói cũ, trạng thái chờ mới, dữ liệu được hiển thị và thao tác bị chặn. Viết bốn tiêu chí Given–When–Then phủ phiên bản mới, xác nhận cũ, quyền sửa và tác động tài chính. Không yêu cầu tạo hoặc xin đầu vào quyết định.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Trục | Kết luận từ dữ kiện | Giải thích |
|---|---|---|
| Metadata | `COMPLETE` | Số tệp/số trang nhất quán và đã có phiên bản tài liệu |
| Liên kết | `CONFIRMED` cho `PAT-202/L3` | Dữ kiện đã xác lập liên kết; ca cho phép không có lịch hẹn/lượt khám |
| Quyết định có sẵn | Vẫn ghi đúng trạng thái nguồn `AVAILABLE_FOR_ADMIN_HANDOFF` của `DEC-901 r1`, kèm kết quả so khớp phạm vi là không khớp | Không đổi trạng thái nguồn thành `UNKNOWN` hoặc từ chối chỉ vì `L2` khác `L3` |
| Bàn giao | `NOT_STARTED`, chờ đầu vào đúng phạm vi | Chưa có quyết định có sẵn bao phủ liên kết hiện hành nên chưa tạo gói hoàn tất |

1. Hai trục đầu hoàn tất đối chiếu theo dữ kiện; hai trục sau chưa đủ điều kiện đóng tiếp nhận. Trạng thái nguồn và kết quả so khớp phạm vi phải hiển thị riêng để tránh hiểu nhầm.
2. Không dùng `DEC-901` cho `L3`. Thiếu đầu vào quyết định có sẵn đúng `DOC-801 v1`, `PAT-202/L3`, phạm vi `ADMIN_HANDOFF` và trạng thái cho phép bàn giao hành chính; chờ không đồng nghĩa bị từ chối. Không tự sửa quyết định.
3. Mỗi cập nhật gắn phiên bản cơ sở. Chỉ một bản sửa dựa trên `r1` được chấp nhận trước; bản còn lại báo xung đột và giữ dữ liệu đã lưu, vì ghi đè sẽ làm mất lịch sử.
4. Với `v2`, đối chiếu lại metadata, liên kết, phạm vi quyết định và phiên bản gói bàn giao tương ứng. Không xóa lịch sử `v1`, không tự kế thừa quyết định chỉ bao phủ `v1`.
5. Hàng đợi cần mã biên nhận, trạng thái, lý do chờ, chủ xử lý và tuổi tác vụ. Không cần toàn văn tài liệu hoặc dữ liệu nhận diện ngoài mục đích được cấp quyền; đó là cách giới hạn dữ liệu theo nhiệm vụ.

### Bài 2

| Sự kiện | Biên nhận và tác vụ | Lý do, chủ xử lý |
|---|---|---|
| S1 | Trả lại `RC-611 r1`; tạo `0` tác vụ mới; giữ `HO-911` đang chờ | Cùng khóa thao tác và dữ liệu nên là gửi lặp kỹ thuật, không phải lần tiếp nhận mới; không tạo chênh lệch hoặc đổi chủ tác vụ hiện có |
| S2 | Giữ riêng `RC-612 r1`; tạo `0` tác vụ bàn giao mới ngay; không tự hủy `HO-911` | Ghi `POSSIBLE_DUPLICATE_RECEIPT` cho hồ sơ cần đối chiếu, giao `ADMIN-REVIEW`; lệnh khác nên không thể kết luận chỉ bằng khóa chống lặp |

- Given hai biên nhận của hai lệnh khác nhau chưa có kết quả xử lý trùng, When đối chiếu thấy cùng bộ tham chiếu, Then chỉ gắn cờ và chờ; không xóa hoặc gộp hai biên nhận để làm mất lần ghi nhận.
- Given cả hai trỏ `PAT-211/L1`, When phát hiện ứng viên biên nhận trùng, Then không sinh thao tác gộp hồ sơ người bệnh. Trùng biên nhận là vấn đề khác với nhận diện hai hồ sơ người bệnh.

### Bài 3

1. Ghi sự kiện nhận `DEC-921 r2 = WITHDRAWN`, tác nhân hệ thống ghi nhận và thời điểm; giữ `r1` cùng tham chiếu mà `PKG-921 r1` đã dùng. Hiển thị trạng thái quyết định hiện hành đã rút để không tạo thêm bàn giao từ đầu vào cũ.
2. Giữ `HO-921/ACK-921` là sự kiện nhận việc đã xảy ra. Tạo tác vụ nội bộ theo dõi thay đổi trạng thái, liên kết `DEC-921 r2`, gói cũ và hàng đợi nhận; trạng thái tác vụ điều chỉnh mới là đang chờ xác nhận. Việc rút không làm lịch sử biến thành chưa từng bàn giao.
3. Chỉ đóng tác vụ điều chỉnh khi có xác nhận từ vai trò được phân công đúng tác vụ và đúng phiên bản thay đổi. Xác nhận này chỉ chứng minh đã nhận thông tin điều chỉnh, không tự quyết định tác động chuyên môn ở quy trình khác.

Không được tự khôi phục `DEC-921` hoặc sửa `ACK-921` để xóa lần nhận trước. Cũng không tự đảo khoản thu, sửa kết quả hay thực hiện nội dung tài liệu vì các hành động đó ngoài phạm vi dữ kiện và phân quyền.

### Bài 4

| Sự kiện | Xử lý kỳ vọng | Hiển thị và chặn |
|---|---|---|
| 1 | Hiện hành là `RC-631 r2 / DOC-831 v2 / PAT-231/L4`; metadata `COMPLETE`, liên kết `CONFIRMED`; hủy có lưu vết `HO-931` theo cấu hình ca, giữ nguyên nội dung `PKG-931 r1` | Ghi chờ đầu vào đúng `v2`; `DEC-931 r1` vẫn là dữ kiện của `v1`, không dùng cho `v2` |
| 2 | Lưu thông báo đến muộn như sự kiện gắn với gói cũ; không mở lại tác vụ đã hủy và không đóng đợt tiếp nhận hiện hành | Hàng đợi thấy lý do chờ `v2`; không đổi biên nhận `r2` thành đã bàn giao vì thông báo chỉ trỏ `r1` |
| 3 | Từ chối thao tác sửa quyết định của người chỉ xem tiến độ; không sửa dữ liệu nguồn | Chỉ hiện mã, trạng thái, lý do và chủ xử lý theo quyền. Viện phí giữ các số `0 đồng` của ca, không suy ra bảo hiểm trả toàn bộ hoặc tạo khoản thu mới |

- Given `v2` đã thành phiên bản hiện hành và chỉ có quyết định cho `v1`, When đánh giá điều kiện bàn giao mới, Then giữ chờ đầu vào đúng phạm vi và không sửa quyết định cũ.
- Given `HO-931` đã hủy theo cấu hình ca, When thông báo của `PKG-931 r1` đến muộn, Then lưu sự kiện ở gói cũ và không đóng tiếp nhận `r2`.
- Given vai trò chỉ xem hàng đợi, When yêu cầu đổi `decisionState`, Then chặn thao tác và ghi sự kiện truy cập phù hợp, không cập nhật đầu vào quyết định.
- Given ca không có phí và không có dữ liệu viện phí khác, When trạng thái bàn giao cũ xuất hiện trên màn hình, Then giữ phần người bệnh/bên chi trả/đã thu đều `0 đồng` và không phát sinh nghĩa vụ chi trả mới. Trạng thái hành chính không phải căn cứ phân bổ tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có `receiptId` không đồng nghĩa tài liệu đã được chấp thuận hoặc đã có chỉ định nội bộ?
2. `documentVersion` khác `linkageRevision` ở điểm nào? Sửa liên kết có nhất thiết làm thay đổi tài liệu không?
3. Một bản ghi quyết định đang `AVAILABLE_FOR_ADMIN_HANDOFF` nhưng không khớp phiên bản liên kết có cần đổi trạng thái nguồn thành `UNKNOWN` không? Vì sao?
4. Điều gì xảy ra nếu tất cả biên nhận chờ quá mốc theo dõi đều được tự đóng để giảm tồn đọng?
5. Nhật ký tạo bản sửa và nhật ký xem dữ liệu giúp trả lời hai câu hỏi khác nhau nào?
6. Vì sao một sự kiện hủy dịch vụ đã thu tiền hoặc sửa kết quả liên quan không được xử lý bằng cách xóa biên nhận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `receiptId` chỉ xác định lần ghi nhận hành chính. Chỉ định và quyết định có thẩm quyền thuộc đối tượng, quy trình và phân quyền riêng; tạo biên nhận không tự tạo các đối tượng đó.
2. `documentVersion` nhận diện bản tài liệu; `linkageRevision` nhận diện lần xác lập liên hệ với hồ sơ/bối cảnh. Có thể sửa liên kết mà tài liệu vẫn giữ nguyên, nhưng phải đối chiếu lại phạm vi quyết định nếu khóa liên kết thay đổi.
3. Không. Giữ đúng trạng thái mà nguồn cung cấp, đồng thời ghi kết quả so khớp phạm vi không đạt và lý do chờ. `UNKNOWN` dùng khi chưa xác định được trạng thái hiện hành, không dùng thay cho một khóa tham chiếu không khớp đã biết rõ.
4. Có thể đóng khi còn chênh lệch hoặc chưa có xác nhận nhận việc, làm mất trách nhiệm xử lý và sai lịch sử. Quá mốc chỉ tạo cảnh báo nội bộ theo cấu hình và giữ chủ xử lý; không sinh chấp thuận hoặc từ chối tự động.
5. Lịch sử tạo bản sửa giải thích dữ liệu hiện hành hình thành từ phiên bản nào, ai sửa và vì sao. Nhật ký xem dữ liệu giúp kiểm tra ai đã truy cập dữ liệu nào cho nhiệm vụ được phép. Hai loại bổ sung nhau, không thay thế nội dung hoặc hiệu lực của quyết định có sẵn.
6. Xóa biên nhận sẽ làm mất liên kết chứng từ và dấu vết bàn giao nhưng không xử lý đúng tiền hay phiên bản kết quả. Module chỉ ghi nhận điều chỉnh tham chiếu; hủy/hoàn tiền và điều chỉnh kết quả có quy trình, thẩm quyền và lịch sử riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Biên nhận, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả có mã/tham chiếu riêng; không tự tạo nhau khi lưu biên nhận.
- [ ] Mỗi lần tiếp nhận lưu `workflowRef/workflowVersion`; thay cấu hình không ghi đè phiên bản của sự kiện cũ.
- [ ] Metadata ghi rõ bản tài liệu, số tệp/số trang; trường thiếu hoặc mâu thuẫn có mã lý do và chủ xử lý.
- [ ] Bản sửa giữ giá trị trước/sau, phiên bản cơ sở, người thao tác và thời điểm; cập nhật từ revision cũ bị chặn ghi đè.
- [ ] Liên kết chưa rõ không tự chọn lượt gần nhất; gộp hồ sơ chỉ được tham chiếu từ quy trình riêng đã phê duyệt, có lưu vết.
- [ ] So khớp đủ `patientRef`, tài liệu/phiên bản, `linkageRevision` và phạm vi của đầu vào quyết định; không tự sửa hoặc diễn giải đầu vào đó.
- [ ] Gói bàn giao cố định các phiên bản; `PENDING_ACK` chỉ đổi sang `ACKNOWLEDGED` khi xác nhận đúng tác vụ và đúng gói.
- [ ] Gửi lặp cùng khóa không nhân đôi biên nhận/tác vụ; ứng viên trùng của lệnh khác vẫn chờ đối chiếu nghiệp vụ riêng.
- [ ] Nhánh thay tài liệu, rút đầu vào hoặc đổi liên kết giữ lịch sử gói cũ và theo dõi tác vụ điều chỉnh đúng cấu hình; xác nhận cũ không đóng gói mới.
- [ ] Màn hình tiến độ và log chỉ chứa dữ liệu theo vai trò/mục đích; vai trò xem tiến độ không sửa quyết định hoặc mở tệp ngoài quyền.
- [ ] Phần người bệnh/bên chi trả/đã thu của ca `RC-501` đều đối chiếu được là `0 đồng`; không phát sinh thu, hoàn tiền hoặc suy luận bảo hiểm từ trạng thái bàn giao.
- [ ] Tất cả mã và tình huống là giả lập; không có tên thuốc thật, liều dùng, nội dung lâm sàng, hướng dẫn xác thực đơn thực, liên hệ bên ngoài hoặc cách vượt kiểm soát.

## Ghi nhớ

**Điểm chốt:** Một hồ sơ tiếp nhận tốt cho biết chính xác đã nhận và bàn giao phiên bản dữ liệu nào, gắn với liên kết nào, theo quyết định có sẵn nào và ai chịu trách nhiệm tiếp theo. Nó không biến một biên nhận hành chính thành kết luận về đơn thuốc, quyền thực hiện nghiệp vụ hoặc nghĩa vụ thanh toán.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ mô hình hóa **metadata, phiên bản, công việc và nhật ký**. Chúng không phải quy trình chấp thuận đơn ngoài, không xác định quyền cấp phát và không thay thế quy định nội bộ hoặc quyết định của người có thẩm quyền. Các mã trạng thái, tên trường và ca minh họa ở trên là thiết kế học tập, không phải bản ánh xạ FHIR hoàn chỉnh.

- [HL7 FHIR R4, DocumentReference](https://hl7.org/fhir/R4/documentreference.html): tham khảo cách mô tả và quản lý tham chiếu tài liệu, chủ thể và quan hệ giữa các bản tài liệu. Nguồn cũng phân biệt tài liệu với bản ghi tham chiếu tài liệu.
- [HL7 FHIR R4, Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo cách ghi nhận hoạt động tạo hoặc thay đổi một phiên bản và các đối tượng, tác nhân liên quan. Trong bài, chỉ vận dụng cho lịch sử hình thành dữ liệu.
- [HL7 FHIR R4, AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký sự kiện phục vụ an ninh và giám sát truy cập; không dùng nhật ký này để suy ra nội dung tài liệu đã được chấp thuận.
- [HL7 FHIR R4, Task](https://hl7.org/fhir/R4/task.html): tham khảo việc theo dõi trạng thái hoàn thành tác vụ tách khỏi chi tiết nghiệp vụ của đối tượng được tham chiếu.
