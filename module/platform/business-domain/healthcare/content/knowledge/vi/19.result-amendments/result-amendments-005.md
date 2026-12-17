# Liên kết phiên bản thay thế và chỉ rõ thời điểm có hiệu lực

> **Trọng tâm bài học:** Liên kết bản thay thế đến đúng tiền nhiệm bất biến và xác định bản được phép trả tại từng mốc hiệu lực hành chính. **Nguyên tắc cốt lõi:** Chỉ một quyết định chuyển hợp lệ mới thay đổi bản đang dùng; số phiên bản, thời gian tải lên và trạng thái gửi thông báo không thay thế quyết định đó.

> **Phạm vi:** Phân tích nghiệp vụ quản lý phiên bản của bản kết quả đã phát hành trong cơ sở y tế. Bài học chỉ xét liên kết thay thế, hiệu lực hành chính, quyền truy cập, lưu vết và ảnh hưởng đối soát. Toàn bộ mã, thời điểm và số tiền là giả lập. Không trình bày nội dung chuyên môn của kết quả, cách chẩn đoán, cách thực hiện dịch vụ hay hướng dẫn điều trị.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt mã chuỗi kết quả, mã phiên bản nghiệp vụ, mã hiện vật và phiên bản kỹ thuật của tài nguyên.
2. Thiết kế quan hệ thay thế đúng chiều, cùng phạm vi và không tạo vòng lặp hoặc hai bản cùng hiệu lực.
3. Xác định bản được chọn tại biên khoảng hiệu lực có múi giờ; phân biệt lịch áp dụng với thời điểm hệ thống thực sự chuyển.
4. Đặc tả cách xử lý hủy lịch, thu hồi, tiền nhiệm đã cũ và thông điệp đến sai thứ tự mà vẫn giữ lịch sử.
5. Viết tiêu chí nghiệm thu tách quyền truy cập, sự kiện phân phối và hiệu lực của phiên bản.
6. Đối soát phần nghĩa vụ của từng bên và chứng minh việc sửa thông tin hành chính không tự tạo thu, hoàn hoặc công nợ mới.

## 1. Vấn đề vận hành cần giải quyết

Một bản kết quả đã được phát hành, sau đó có yêu cầu sửa tên đơn vị phát hành trên phần đầu trang. Nếu hệ thống chỉ tải một tệp mới đè lên tệp cũ, nhân viên trả kết quả không thể biết người bệnh đã nhận bản nào. Nếu chỉ thêm nhãn “bản mới nhất”, một bản nháp vừa lưu có thể bị hiểu nhầm là bản đang có hiệu lực. Nếu thay thế được phê duyệt nhưng chưa đến giờ áp dụng, việc ẩn ngay bản đang dùng cũng tạo ra khoảng trống vận hành.

Bài toán cần trả lời được đồng thời bốn câu hỏi:

1. Bản này thay thế chính xác bản nào, trong cùng chuỗi kết quả nào?
2. Tại một thời điểm xác định, bản nào có hiệu lực hành chính để trả cho người có quyền nhận?
3. Tổ chức đã biết và đã phân phối phiên bản đó vào lúc nào?
4. Những bản đã phân phối trước đó được nhận diện, thông báo và đối chiếu như thế nào mà không xóa lịch sử?

**Nguyên tắc xuyên suốt:** Một phiên bản thay thế cần có đích thay thế bất biến, quyết định hợp lệ và thời điểm hiệu lực rõ ràng. Số phiên bản lớn hơn, thời gian tải lên muộn hơn hay thông báo gửi thành công đều không tự tạo ra hiệu lực.

“Có hiệu lực” trong bài này là trạng thái hành chính dùng để lựa chọn phiên bản trong quy trình trả kết quả. Nó không phải khẳng định về giá trị chuyên môn, tính phù hợp chẩn đoán hoặc hiệu lực pháp lý của mọi loại tài liệu. Những nội dung đó thuộc quy trình và thẩm quyền riêng của cơ sở.

## 2. Xác định đúng đối tượng được thay thế

### 2.1. Không nối phiên bản bằng mã người bệnh hoặc ngày hẹn

| Đối tượng | Vai trò trong tình huống | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `NB-042` | Xác định chủ thể trong phạm vi được cấp quyền | Mọi bản kết quả của người này thuộc cùng một chuỗi thay thế |
| Lịch hẹn `LH-042` | Ghi nhận kế hoạch đến sử dụng dịch vụ | Đổi hoặc trùng lịch hẹn làm phát sinh phiên bản kết quả mới |
| Lượt khám `LK-042` | Ngữ cảnh tiếp nhận thực tế | Mỗi lượt chỉ có một kết quả |
| Chỉ định dịch vụ `CD-042` | Nguồn yêu cầu dịch vụ liên quan | Mã chỉ định đủ để chỉ ra phiên bản kết quả cụ thể |
| Chuỗi kết quả `KQ-042` | Nhận diện nghiệp vụ ổn định xuyên các lần thay thế | Mã chuỗi là mã của một tệp cụ thể |
| Phiên bản `KQ-042-V02` | Bản phát hành xác định, có quan hệ với bản trước | Nó có hiệu lực chỉ vì mang số `02` |
| Hiện vật `TL-042-V02-PDF` | Tệp hoặc gói nội dung gắn với phiên bản | Được ghi đè tại cùng địa chỉ mà vẫn giữ nguyên danh tính |

Một chỉ định có thể dẫn đến nhiều báo cáo khác nhau. Vì vậy khóa của chuỗi cần đủ để phân biệt cơ sở phát hành, kết quả nghiệp vụ và phạm vi tài liệu, thay vì mặc định `một chỉ định = một chuỗi`. Cách tổ chức cụ thể do cơ sở thống nhất trong danh mục và hợp đồng liên thông.

Khi phát hiện hồ sơ người bệnh trùng, việc gộp hồ sơ phải qua quy trình riêng có người duyệt và lưu vết. Lịch sử phiên bản tiếp tục giữ tham chiếu nguồn và quyết định ánh xạ đã được duyệt; không tự nối hai chuỗi chỉ vì hồ sơ vừa được gộp. Nếu nghi ngờ kết quả gắn sai người, dừng phát hành theo quy trình xử lý sai liên kết, không dùng thao tác “thay thế phiên bản” để che giấu việc đổi chủ thể.

### 2.2. Phân biệt bốn kiểu thay đổi

| Kiểu thay đổi | Ý nghĩa nghiệp vụ | Cách xử lý trong phạm vi bài |
|---|---|---|
| Thay thế toàn bộ bản phát hành | Bản mới đứng vào vị trí của một bản cũ trong cùng chuỗi | Tạo phiên bản mới và quan hệ `replaces` đến đúng bản trước |
| Bổ sung phụ lục | Tài liệu mới cần được đọc cùng tài liệu trước | Quan hệ bổ sung riêng; không mặc nhiên chấm dứt hiệu lực bản gốc |
| Chuyển định dạng | Tạo bản thể hiện khác của cùng nội dung đã duyệt | Quản lý hiện vật và bằng chứng tương đương; không tự coi là một lần thay thế nghiệp vụ |
| Sửa lỗi kỹ thuật của bản ghi | Chẳng hạn cập nhật nhật ký phân phối | Lịch sử kỹ thuật thay đổi nhưng không tự tăng phiên bản nội dung nghiệp vụ |

Đối với bản thay thế, ví dụ trong bài chọn **mô hình bản đầy đủ**: mỗi phiên bản chứa đủ phần thông tin cần trả, không bắt người nhận ghép các đoạn chênh lệch. Quan hệ đến bản trước phục vụ truy vết. Nếu cơ sở dùng mô hình phụ lục, cần đặc tả riêng cách hiển thị cả tập tài liệu, không áp dụng máy móc quy tắc chọn một bản của bài này.

FHIR R4 có cấu trúc `DocumentReference.relatesTo`, gồm loại quan hệ và đích tài liệu, phục vụ biểu đạt quan hệ giữa các tài liệu. Khi thiết kế liên thông phải chọn đúng loại quan hệ, không dùng thay thế cho mọi thay đổi. Đây là điểm tham khảo về cấu trúc; quy tắc phê duyệt và hiệu lực dưới đây là quy ước vận hành của tình huống học tập. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference-definitions.html)

## 3. Mô hình liên kết phiên bản thay thế

### 3.1. Ba danh tính cần giữ riêng

- **`resultSeriesId`:** mã chuỗi nghiệp vụ ổn định, ví dụ `CS-MP/KQ-042`.
- **`businessVersionId`:** mã bất biến của bản phát hành, ví dụ `KQ-042-V02`; không tái sử dụng cho nội dung khác.
- **`artifactId`:** mã hiện vật cụ thể, ví dụ `TL-042-V02-PDF`, kèm dấu kiểm tra toàn vẹn của tệp khi cần.

Một bản nội dung có thể có nhiều hiện vật được quản lý, nhưng hiện vật đã phát hành không được đổi byte âm thầm dưới cùng định danh. Một bản sao đóng dấu trạng thái khi xem phải được phân biệt với tệp gốc được lưu giữ. Mã băm chỉ giúp phát hiện khác biệt nội dung tệp, không thay thế quyền phê duyệt, chữ ký, quyền đọc hay quyết định hiệu lực.

Không dùng `meta.versionId`, số lần lưu bản ghi hoặc dấu thời gian cập nhật cơ sở dữ liệu làm số phiên bản nghiệp vụ. FHIR R4 phân biệt đọc trạng thái hiện tại, đọc một phiên bản xác định và truy xuất lịch sử của tài nguyên; những thao tác kỹ thuật đó không tự xác định bản phát hành được cơ sở cho phép sử dụng. [HL7 FHIR R4: RESTful API và versioning](https://hl7.org/fhir/R4/http.html)

### 3.2. Chiều của quan hệ

```text
KQ-042-V03 --replaces--> KQ-042-V02 --replaces--> KQ-042-V01
```

Đọc là “V03 thay thế V02”, không phải ngược lại. `replacesVersionId` nằm trên bản mới và trỏ đến mã bất biến của bản cũ. Giao diện có thể suy ra “V01 được thay thế bởi V02”, nhưng nếu lưu thêm chiều ngược thì phải kiểm soát tính nhất quán, không cho hai chiều kể hai câu chuyện khác nhau.

Các ràng buộc cần đặc tả:

1. Đích thay thế tồn tại, thuộc cùng cơ sở, chuỗi và phạm vi đã quy định.
2. Không cho tự thay thế chính mình hoặc tạo vòng lặp.
3. Bản mới không đổi chủ thể, chỉ định hay lượt khám một cách âm thầm. Sai các liên kết này cần tuyến xử lý riêng.
4. Mỗi bản thay thế trong mô hình tuyến tính chỉ có một tiền nhiệm trực tiếp. Nếu phải hợp nhất nhiều chuỗi, cần quy trình riêng, không bịa một tiền nhiệm đại diện.
5. Không cho hai quyết định thay thế cùng có hiệu lực trên cùng phạm vi và cùng khoảng thời gian.
6. Quan hệ trên bản nháp chỉ là đề xuất. Nó chưa làm bản đích hết hiệu lực.
7. Chỉ quyết định chuyển hiệu lực đã hoàn tất mới làm thay đổi bản được chọn cho trả kết quả.

Hủy một bản nháp không xóa bản đã phát hành mà nó từng dự định thay thế. Ngược lại, thu hồi một bản đã có hiệu lực là một sự kiện cần thẩm quyền riêng, không tương đương thao tác xóa nháp.

## 4. Phân biệt các mốc thời gian

### 4.1. Từ điển thời gian hành chính

| Thuộc tính gợi ý | Câu hỏi nó trả lời | Không được dùng thay cho |
|---|---|---|
| `createdAt` | Bản nháp được tạo lúc nào? | Thời điểm hiệu lực |
| `approvedAt` | Quyết định duyệt nội dung/phạm vi được ghi nhận lúc nào? | Thời điểm đã trả cho người nhận |
| `registeredAt` | Hồ sơ bản đã duyệt được đăng ký vào hệ thống lúc nào? | Thời điểm công bố ra kênh được phép |
| `effectiveFrom` | Theo quyết định hành chính, từ lúc nào bản được chọn thay bản trước? | Thời điểm phát sinh dịch vụ |
| `effectiveTo` | Từ lúc nào bản không còn nằm trong khoảng hiệu lực? | Lệnh xóa bản cũ |
| `activatedAt` | Hệ thống thực sự ghi nhận chuyển bản đang dùng lúc nào? | `effectiveFrom` trong trường hợp lỗi hoặc ghi nhận muộn |
| `distributedAt` | Phiên bản nào được giao cho một bên lúc nào? | Thời điểm mọi bên đã nhận |
| `acknowledgedAt` | Một bên xác nhận nhận phiên bản/thông báo lúc nào? | Phê duyệt nội dung hoặc cấp quyền đọc |
| `recordedAt` | Một sự kiện được lưu vào nhật ký lúc nào? | Thời điểm nghiệp vụ mà sự kiện mô tả |

`registeredAt` là mốc nội bộ của mô hình ví dụ, không phải trường chuẩn khẳng định bản đã được phát hành đến người nhận. Khi tích hợp hệ thống khác, phải thống nhất ngữ nghĩa từng mốc, không ánh xạ chỉ theo tên gần giống nhau.

Đặc biệt, `DiagnosticReport.effective[x]` trong FHIR R4 mô tả thời gian liên quan đến các giá trị được báo cáo, không phải “hiệu lực hành chính của phiên bản thay thế”. `DiagnosticReport.issued` mô tả lúc phiên bản báo cáo được cung cấp cho bên sử dụng theo định nghĩa của tài nguyên, cũng không đồng nhất với lần cập nhật kỹ thuật. Không đưa `effectiveFrom` của mô hình bài học vào `effective[x]` chỉ vì đều có từ “effective”. [HL7 FHIR R4: DiagnosticReport, effective và issued](https://hl7.org/fhir/R4/diagnosticreport-definitions.html)

### 4.2. Biểu diễn khoảng hiệu lực

Tình huống sử dụng khoảng **đóng ở đầu, mở ở cuối**:

```text
[effectiveFrom, effectiveTo)
```

Bản có hiệu lực tại `t` khi `effectiveFrom <= t` và `t < effectiveTo`; nếu chưa có điểm kết thúc được xác nhận thì đầu cuối để mở. Tại đúng thời điểm chuyển giao, bản cũ không còn được chọn, bản mới bắt đầu được chọn. Độ chính xác của dấu thời gian và cách xử lý các sự kiện đồng thời phải được thống nhất trên mọi hệ thống liên quan.

Ví dụ:

```text
V01: [2026-12-14T08:00:00+07:00, 2026-12-14T09:00:00+07:00)
V02: [2026-12-14T09:00:00+07:00, 2026-12-14T09:30:00+07:00)
V03: [2026-12-14T09:30:00+07:00, chưa xác định)
```

Theo lịch hiệu lực đã được xác nhận trong ví dụ, tại `08:59:59+07:00` chọn V01; đúng `09:00:00+07:00` chọn V02; đúng `09:30:00+07:00` chọn V03. Một yêu cầu xem nhận sau mốc chuyển giao phải được giải quyết theo thời gian đáng tin cậy của hệ thống, không theo đồng hồ trên máy người dùng.

Lưu thời điểm có múi giờ hoặc độ lệch UTC rõ ràng, chuẩn hóa phục vụ so sánh, và hiển thị múi giờ cho người đọc. Không lưu riêng chuỗi “9 giờ sáng” hoặc chỉ ngày nếu nghiệp vụ yêu cầu phân biệt phiên bản trong cùng ngày. Không sắp xếp dấu thời gian dưới dạng chuỗi ở nhiều định dạng, nhiều múi giờ khác nhau.

### 4.3. Hiệu lực dự kiến, hiệu lực thực tế và lịch sử đã biết

Một bản được duyệt lúc 08:40, đăng ký lúc 08:45 và có lịch áp dụng 09:00 vẫn là **chờ hiệu lực** trước 09:00. Bản cũ tiếp tục được chọn nếu không có quyết định thu hồi độc lập.

Trong luồng bình thường của bài học, quyết định chuyển hiệu lực và việc cập nhật bản đang dùng được ghi nhận nguyên tử tại mốc áp dụng. Nếu bộ xử lý trễ đến 09:02, phải ghi `effectiveFrom = 09:00`, `activatedAt = 09:02`, sự cố và các giao dịch bị ảnh hưởng. Không ghi giả rằng hệ thống đã chuyển lúc 09:00.

Cơ sở phải quy định trước cách kênh trả kết quả xử lý khoảng trễ: chặn trả bản cũ khi phát hiện mốc chuyển đã đến nhưng trạng thái chưa đồng bộ, rồi yêu cầu đối soát; không âm thầm tiếp tục phát bản cũ và cũng không tự chọn một bản nháp. Báo cáo lịch sử phải phân biệt:

- **Lịch hiệu lực được phê duyệt:** theo quyết định hành chính, bản nào được chỉ định áp dụng tại `t`?
- **Trạng thái hệ thống đã biết:** đến thời điểm ghi nhận `r`, hệ thống đã biết những quyết định nào?
- **Sự kiện phân phối thực tế:** đã giao đúng hiện vật nào, khi nào, cho ai?

Nếu cho phép hiệu lực hồi tố, đây là luồng ngoại lệ cần người có thẩm quyền phê duyệt lý do, thời điểm yêu cầu và phạm vi ảnh hưởng. Lưu cả thời điểm có hiệu lực được duyệt lẫn thời điểm hệ thống ghi nhận; không sửa lại nhật ký phân phối để biến bản đã gửi thành một bản khác. Tình huống chính bên dưới không dùng hồi tố.

## 5. Vòng đời và điều kiện chuyển hiệu lực

Mô hình dưới đây là trạng thái nội bộ phục vụ phân tích, không phải bộ mã FHIR dùng nguyên xi.

```mermaid
flowchart TD
    A[Nháp thay thế một bản xác định] --> B[Rà soát và duyệt theo thẩm quyền]
    B -->|Chưa đạt| A
    B --> C[Đăng ký bản đã duyệt và lịch hiệu lực]
    C --> D[Chờ hiệu lực]
    D -->|Hủy lịch trước khi áp dụng| E[Hủy lịch có lưu vết]
    D -->|Đến hạn và kiểm tra hợp lệ| F[Chuyển hiệu lực nguyên tử]
    F --> G[Bản mới đang có hiệu lực]
    F --> H[Bản trước đã bị thay thế]
    D -->|Xung đột hoặc thiếu bằng chứng| I[Chặn chuyển và đối soát]
    G -->|Có quyết định thu hồi riêng| J[Đã thu hồi]
```

Trước khi chuyển hiệu lực, cần kiểm tra tối thiểu:

- Nội dung và hiện vật đúng bản đã duyệt, không bị đổi sau khi duyệt.
- Danh tính người duyệt và quyền thực hiện hành động còn hợp lệ theo chính sách.
- Tiền nhiệm vẫn là bản hợp lệ để thay thế tại mốc dự kiến; chưa có lần chuyển cạnh tranh.
- Không có chồng lấn hoặc khoảng trống ngoài quyết định được duyệt.
- Lệnh áp dụng gắn đúng chuỗi, phiên bản và phạm vi, có định danh chống xử lý lặp.
- Các bản ghi hiệu lực, liên kết, dấu vết và sự kiện cần phân phối được cam kết nhất quán.

Việc cập nhật bản cũ thành “đã bị thay thế” và bản mới thành “đang có hiệu lực” phải là một kết quả nghiệp vụ thống nhất. Không để một tác vụ đã ẩn bản cũ trong khi tác vụ khác chưa kích hoạt được bản mới. Sự kiện thông báo có thể được gửi sau khi cam kết, nhưng phải được lưu bền để thử lại và theo dõi trạng thái.

Nếu thu hồi V03 mà chưa có bản thay thế, mô hình này trả về “chưa có bản có hiệu lực để trả”, kèm tuyến xử lý có thẩm quyền. Không tự hồi sinh V02. Muốn tái áp dụng nội dung trước phải có quyết định mới được lưu vết; không xóa V03 rồi giả vờ chưa từng có lần thay thế đó.

## 6. Dữ liệu tối thiểu cho một lần thay thế

### 6.1. Bản ghi và quyết định liên quan

| Nhóm | Dữ liệu gợi ý | Mục đích kiểm soát |
|---|---|---|
| Ngữ cảnh | Cơ sở, `resultSeriesId`, hồ sơ người bệnh, lượt khám, chỉ định | Không nối nhầm chuỗi |
| Danh tính bản | `businessVersionId`, số hiển thị, danh sách hiện vật | Chỉ đúng bản phát hành |
| Quan hệ | `relationType = replaces`, `replacesVersionId` | Truy vết tiền nhiệm |
| Lý do | Mã lý do hành chính, mô tả ngắn phạm vi thay đổi | Không mở rộng ngoài đề nghị |
| Phê duyệt | Mã yêu cầu, người đề nghị, người duyệt, thời điểm, căn cứ | Chứng minh thẩm quyền và quyết định |
| Hiệu lực | Mốc bắt đầu, kết thúc/sự kiện kết thúc, múi giờ | Chọn bản theo thời điểm |
| Kiểm soát đồng thời | Tiền nhiệm mong đợi, số sửa đổi kỹ thuật của quyết định | Phát hiện duyệt trên dữ liệu cũ |
| Nhật ký | Hành động, người/hệ thống thực hiện, kết quả, thời gian ghi nhận | Giải thích chuyện đã xảy ra |
| Phân phối | Bên nhận, kênh, phiên bản/hiện vật, lần gửi, xác nhận | Biết chính xác bên nào đã nhận bản nào |
| Tài chính | Liên kết khoản thu và kết luận có/không có thay đổi nghĩa vụ | Không phát sinh phí chỉ vì đổi bản |

Dữ liệu phiên bản đã phát hành được giữ bất biến. Điểm kết thúc hiệu lực hoặc trạng thái hiện tại có thể là dữ liệu suy ra từ các sự kiện đã cam kết. Nếu lưu chúng thành trường tra cứu nhanh, phải cập nhật nhất quán và vẫn giữ nguyên dấu vết quyết định ban đầu. Không chỉnh sửa ngược nội dung bản cũ để ghi thêm lý do thay thế; hiển thị lý do qua lớp lịch sử hoặc bản thể hiện được nhận diện riêng.

### 6.2. Ví dụ bản ghi mô tả, không phải payload FHIR

```json
{
  "facilityId": "CS-MP",
  "resultSeriesId": "CS-MP/KQ-042",
  "businessVersionId": "KQ-042-V02",
  "relationType": "replaces",
  "replacesVersionId": "KQ-042-V01",
  "changeScope": "Sửa nhãn đơn vị phát hành ở đầu trang",
  "approvalId": "PD-042-02",
  "approvedAt": "2026-12-14T08:40:00+07:00",
  "registeredAt": "2026-12-14T08:45:00+07:00",
  "effectiveFrom": "2026-12-14T09:00:00+07:00",
  "artifactId": "TL-042-V02-PDF",
  "expectedPredecessorId": "KQ-042-V01",
  "financialImpact": "NO_CHANGE"
}
```

Bản ghi rút gọn chưa thể hiện toàn bộ dữ liệu quyền truy cập, chữ ký hay phân phối. Không suy ra V02 đã có hiệu lực chỉ từ việc bản ghi tồn tại. Muốn biết hiệu lực tại một thời điểm phải đọc thêm quyết định chuyển, sự kiện kết thúc/thu hồi và trạng thái xử lý có liên quan.

## 7. Sản phẩm mẫu: ba phiên bản, một chuỗi

### 7.1. Dữ kiện cố định

Cơ sở giả lập Minh Phương có hồ sơ `NB-042`, lịch hẹn `LH-042`, lượt khám `LK-042`, chỉ định `CD-042` và chuỗi kết quả `CS-MP/KQ-042`. Nội dung chuyên môn không được đưa vào tình huống.

- V01 là bản đã phát hành và có hiệu lực từ 08:00 ngày 14/12/2026, múi giờ `+07:00`.
- V02 sửa nhãn đơn vị phát hành ở đầu trang từ “Bộ phận DV-A” thành “Bộ phận DV-B”. Không đổi chủ thể, lượt khám, chỉ định hay dữ liệu chuyên môn.
- V03 sửa mã tham chiếu hành chính trên chân trang. Đây là bản đầy đủ dựa trên V02, giữ nguyên phần sửa nhãn của V02.
- Mỗi bản có hiện vật riêng: `TL-042-V01-PDF`, `TL-042-V02-PDF`, `TL-042-V03-PDF`.
- Khoản phí giả lập của dịch vụ là 600.000 đồng: người bệnh chịu 200.000 đồng, đã thu đủ; bên bảo hiểm giả lập chịu 400.000 đồng, đang chờ đối soát. Đây là thỏa thuận trong bài tập, không phải quy tắc chi trả thực tế.
- Hai lần sửa hành chính không đổi dịch vụ, giá, quyền lợi hoặc nghĩa vụ thanh toán. Không phát sinh khoản thu mới, hoàn tiền hay tự điều chỉnh công nợ.

### 7.2. Diễn biến đúng

Tất cả thời điểm trong bảng cùng ngày 14/12/2026, múi giờ `+07:00`.

| Thời điểm | Sự kiện | Bản được chọn để trả | Dấu vết cần giữ |
|---|---|---|---|
| 08:00 | V01 bắt đầu có hiệu lực | V01 | Quyết định phát hành và hiện vật V01 |
| 08:20 | Cổng người bệnh đã giao V01 cho tài khoản có quyền | V01 | Bên nhận, kênh, giờ giao, mã V01 |
| 08:30 | Lập nháp V02, đề xuất thay V01 | V01 | Người đề nghị và lý do sửa nhãn |
| 08:40 | Duyệt V02, đặt hiệu lực 09:00 | V01 | `PD-042-02`, bản/hiện vật được duyệt |
| 08:45 | Đăng ký V02 ở trạng thái chờ hiệu lực | V01 | Thời gian đăng ký, đích thay V01 |
| 09:00 | Chuyển hiệu lực V01 → V02 thành công | V02 | Kết thúc V01 và bắt đầu V02 cùng mốc |
| 09:05 | Bên nhận được phép nhận thông báo có bản thay thế V02 | V02 | Thông báo không chứa nội dung kết quả; chưa mặc định là đã đọc |
| 09:10 | Lập V03 dựa trên V02 | V02 | Đích thay thế là V02, không phải V01 |
| 09:20 | Duyệt V03, đăng ký lịch hiệu lực 09:30 | V02 | Quyết định `PD-042-03` và hiện vật V03 |
| 09:30 | Chuyển hiệu lực V02 → V03 thành công | V03 | Khoảng V02 kết thúc đúng mốc V03 bắt đầu |
| 09:40 | Bên bảo hiểm đã được cấp phạm vi phù hợp nhận gói đối soát gắn V03 | V03 | Phiên bản tham chiếu của gói, không đổi số tiền |

Những lần gửi V01 trước 09:00 vẫn là sự kiện thật. Hệ thống không sửa bản ghi 08:20 thành V03. Nếu người bệnh mở lại đường dẫn tra cứu chuỗi lúc 09:45, giao diện chỉ bản đang có hiệu lực là V03 và cho biết có lịch sử theo quyền. Nếu họ mở liên kết cố định V01, hệ thống không âm thầm đổi nội dung thành V03: nó xác thực quyền, chỉ rõ V01 đã bị thay thế và cung cấp đường đến bản đang có hiệu lực nếu người dùng được phép.

### 7.3. Kết quả vận hành phải quan sát được

```text
Chuỗi: CS-MP/KQ-042
Bản đang có hiệu lực lúc 09:45: KQ-042-V03
Có hiệu lực từ: 14/12/2026 09:30:00 (UTC+07:00)
Thay thế: KQ-042-V02
Phạm vi sửa: mã tham chiếu hành chính trên chân trang
Tình trạng tài chính: không thay đổi nghĩa vụ thanh toán
Lịch sử: V03 thay V02; V02 thay V01
```

Tại màn hình lịch sử, người có quyền thấy V01 `[08:00,09:00)`, V02 `[09:00,09:30)` và V03 `[09:30,chưa xác định)`. Người không có quyền xem nội dung cũ không được tải chúng chỉ vì thấy một liên kết trong chuỗi.

Đối soát tài chính vẫn cho ra: `200.000 + 400.000 = 600.000 đồng`. Tiền người bệnh đã nộp là 200.000 đồng; khoản bên bảo hiểm giả lập còn chờ đối soát là 400.000 đồng. Không diễn giải việc gửi lại kết quả thành một lần thực hiện dịch vụ mới.

### 7.4. Các nhánh ngoại lệ trên ca này

**V03 còn trỏ về V01.** Hệ thống phát hiện tiền nhiệm mong đợi đã cũ khi V02 đang có hiệu lực. Chặn phê duyệt/chuyển theo quy tắc của cơ sở, yêu cầu lập lại bản dựa trên V02 và duyệt lại phần bị ảnh hưởng. Không tự đổi liên kết sang V02 mà vẫn giữ nguyên phê duyệt cũ.

**Hai nháp cùng định thay V02 lúc 09:30.** Chỉ một quyết định được cam kết cho cùng khoảng hiệu lực. Nhánh còn lại báo xung đột và chuyển lại người có trách nhiệm; không chọn nhánh thắng bằng mã số lớn hơn hoặc thời gian gói tin đến muộn hơn.

**Hủy lịch V03 lúc 09:25.** Nếu quyết định hủy được ghi nhận trước khi chuyển và đúng thẩm quyền, V02 tiếp tục có hiệu lực. Dự kiến kết thúc V02 lúc 09:30 không được coi là đã xảy ra. Lưu cả lịch cũ và sự kiện hủy, không xóa dấu vết.

**Gói tin V02 đến hệ thống nhận lúc 09:50, sau V03.** Hệ thống nhận lưu dấu vết xử lý và quan hệ nhưng không hạ bản đang dùng xuống V02. Nếu thiếu V02 trong chuỗi, đưa vào trạng thái chờ đối soát hoặc tiếp nhận theo hợp đồng đã thống nhất; không tự sáng tạo lịch sử thiếu.

**Thông báo V03 gửi thất bại.** V03 vẫn có hiệu lực sau lần chuyển thành công. Tạo công việc thử lại/theo dõi bên chưa nhận theo quy định; không quay ngược hiệu lực vì lỗi gửi. Mốc thông báo, xác nhận và hiệu lực vẫn tách biệt.

**V03 bị thu hồi lúc 10:00 và chưa có bản thay thế.** Chặn chức năng trả “bản hiện hành” của chuỗi, hiển thị trạng thái phù hợp quyền và chuyển xử lý. V02 không tự có hiệu lực trở lại; khoản thu không tự được hoàn.

### 7.5. Bộ tiêu chí nghiệm thu bàn giao

Bộ tiêu chí dưới đây áp dụng cho luồng chính ở mục 7.2. Mỗi nhánh ngoại lệ trong mục 7.4 là một kịch bản độc lập, không cộng dồn sự kiện hủy lịch vào kịch bản đã chuyển thành công.

| Mã | Given: điều kiện đã có | When: thao tác/sự kiện | Then: kết quả có thể kiểm chứng |
|---|---|---|---|
| AC-01 | V01 có hiệu lực; V02 đã duyệt, chờ 09:00 | Người có quyền tra cứu chuỗi lúc 08:59:59 | Trả đúng V01 và `TL-042-V01-PDF`; không lấy V02 chỉ vì đã đăng ký |
| AC-02 | Chuyển V01 → V02 được cam kết thành công lúc 09:00 | Tra cứu đúng 09:00:00 | Chỉ chọn V02; khoảng V01 kết thúc ở 09:00; nhật ký chuyển gắn quyết định `PD-042-02` |
| AC-03 | Hai lần chuyển của luồng chính đã hoàn tất; người xem có quyền | Tra cứu chuỗi lúc 09:45 và xem lịch sử lần giao 08:20 | Chuỗi trả V03; lần giao cũ vẫn ghi V01; cả hai hiển thị đúng mã hiện vật, không tráo nội dung |
| AC-04 | V03 đang hiệu lực; liên kết cố định V01 được mở | Kiểm tra quyền xem bản lịch sử | Nếu có quyền, hiển thị V01 với nhãn đã bị thay thế và đường đến V03 theo quyền; nếu không có quyền, không tải nội dung V01 |
| AC-05 | Trong nhánh ngoại lệ, V03 đã bị thu hồi lúc 10:00, chưa có bản thay thế | Người có quyền tra cứu bản đang dùng lúc 10:01 | Trả trạng thái chưa có bản hợp lệ và tuyến xử lý; không tự chọn V02, không tự hoàn phí |
| AC-06 | Dịch vụ không đổi; người bệnh chịu và đã nộp 200.000; bảo hiểm giả lập chịu 400.000 đang chờ đối soát | Chuyển sang V03 và gửi lại gói đối soát | Tổng nghĩa vụ vẫn 600.000; khoản đã thu vẫn 200.000; khoản chờ đối soát vẫn 400.000; lưu tham chiếu V03, không tạo dòng thu mới |

**Các điểm lựa chọn thiết kế và lý do:**

1. **Tách danh tính chuỗi, phiên bản và hiện vật:** Cho phép một đường tra cứu chuỗi thay đổi lựa chọn theo hiệu lực, trong khi liên kết cố định vẫn chỉ đúng bản từng giao. Điều này tránh mất bằng chứng khi nội dung đầu trang được sửa.
2. **Dùng khoảng đóng đầu, mở cuối và cam kết chuyển thống nhất:** Tại đúng 09:00 chỉ V02 được chọn, không có giây giao nhau giữa V01 và V02. Nếu chưa cam kết được thì chặn/đối soát theo chính sách, không giả rằng chuyển đã thành công.
3. **Tách lịch sử hiệu lực, quyền và phân phối:** Việc V03 thay V02 không cấp thêm quyền hoặc sửa lần giao V01 lúc 08:20. Có thể kiểm tra độc lập bản nào hợp lệ, ai được xem và bên nào thực sự đã nhận.
4. **Tách thay thế tài liệu khỏi sổ tài chính:** Hai lần sửa hành chính không tạo thêm dịch vụ. Tham chiếu gói đối soát đổi nhưng nghĩa vụ từng bên giữ nguyên, tránh thu trùng hoặc hoàn sai.

## 8. Quyền truy cập và cách trình bày lịch sử

| Vai trò giả lập | Quyền cần cho công việc | Giới hạn |
|---|---|---|
| Nhân viên lập yêu cầu điều chỉnh | Tạo nháp, chỉ ra bản đích và lý do trong phạm vi được giao | Không tự phê duyệt hoặc sửa tệp đã phát hành |
| Người duyệt hành chính được phân quyền | Duyệt phạm vi hành chính và lịch áp dụng | Không dùng quyền này để phê duyệt thay đổi chuyên môn |
| Bộ phận trả kết quả | Tra cứu bản được phép trả và trạng thái thay thế | Không đổi quan hệ, thời điểm hiệu lực hay quyền người nhận |
| Bộ phận viện phí | Xem tham chiếu phiên bản và ảnh hưởng đối soát cần thiết | Không mặc nhiên xem toàn bộ nội dung kết quả |
| Người bệnh/người đại diện hợp lệ | Xem, nhận các bản thuộc phạm vi được cấp | Không truy cập bản của người khác qua việc đoán mã |
| Đối tác bảo hiểm giả lập | Nhận dữ liệu và chứng từ đã được phép phục vụ đối soát | Không có quyền lịch sử vô hạn chỉ vì đã nhận một bản trước |
| Người kiểm tra được ủy quyền | Xem lịch sử và bằng chứng trong phạm vi nhiệm vụ | Việc xem cũng phải được ghi nhận theo chính sách |

“Bản mới có hiệu lực” và “người này có quyền đọc bản mới” là hai câu hỏi độc lập. Phiên bản thay thế không tự cấp quyền cho người đã từng nhận bản cũ. Kiểm tra lại quyền tại mỗi lần xem, tải hoặc phân phối; tôn trọng việc thu hồi quyền và giới hạn theo mục đích.

Giao diện trả kết quả cần thể hiện rõ mã bản, thời gian hiệu lực kèm múi giờ, trạng thái, liên kết thay thế theo quyền và ngày giờ giao thực tế nếu có. Màn hình bản lịch sử phải nổi bật trạng thái “đã bị thay thế”, không chỉ phân biệt bằng màu. Không gửi toàn bộ kết quả, định danh người bệnh hoặc lý do nhạy cảm trong thông báo ra ngoài; thông báo có thể dẫn đến khu vực xác thực để xem.

Địa chỉ tra cứu chuỗi và địa chỉ một bản cụ thể cần khác nghĩa:

- **Tra cứu chuỗi:** lựa chọn bản có hiệu lực theo thời điểm và quyền; không bảo đảm cố định nội dung qua thời gian.
- **Tra cứu phiên bản:** định vị đúng một bản/hiện vật bất biến; có thể bị từ chối vì quyền hoặc quyết định thu hồi, nhưng không được tráo nội dung.

Bản giấy hoặc tệp đã được người nhận lưu ngoài hệ thống không tự biến mất. Theo dõi bản đã phát hành, trạng thái thông báo và yêu cầu xử lý bản cũ theo quy trình được duyệt; không hứa có thể xóa mọi bản sao ngoài phạm vi kiểm soát.

## 9. Chọn bản trên các kênh và xử lý liên thông

### 9.1. Quy tắc chọn bản bằng ngôn ngữ nghiệp vụ

Với một chuỗi, phạm vi và thời điểm yêu cầu:

1. Xác thực người yêu cầu và xác định đúng ngữ cảnh.
2. Xác định các quyết định đã được ghi nhận trong phạm vi truy vấn; phân biệt truy vấn lịch sử với yêu cầu trả bản đang dùng.
3. Chọn các phiên bản có khoảng hiệu lực bao phủ thời điểm cần xét, không bị thu hồi tại thời điểm đó, và có chuyển hiệu lực hợp lệ.
4. Nếu có đúng một bản hợp lệ, kiểm tra quyền nhận hiện vật rồi trả đúng mã bản.
5. Nếu không có bản hợp lệ, trả trạng thái nghiệp vụ rõ ràng; không tự lấy bản trước hoặc bản nháp.
6. Nếu có nhiều bản hợp lệ, coi là xung đột dữ liệu và chặn trả tự động; không dùng sắp xếp thời gian cập nhật để che lỗi.

Đối với màn hình trả hiện tại, nếu lịch áp dụng đã đến nhưng trạng thái cam kết hoặc dữ liệu từ nguồn chưa xác minh được, hiển thị đang đối soát thay vì khẳng định một bản là hiện hành. Đối với lịch sử, trả cả giới hạn dữ liệu đã biết nếu không thể tái dựng đầy đủ.

### 9.2. Thông điệp tối thiểu giữa các hệ thống

Sự kiện thay thế cần có mã sự kiện, nguồn, mã chuỗi, mã bản mới, mã bản bị thay thế, thời điểm hiệu lực có múi giờ, định danh quyết định và tham chiếu hiện vật theo cơ chế cấp quyền. Nếu không cần nội dung cho nhiệm vụ nhận, chỉ truyền dữ liệu trạng thái tối thiểu.

Cần thống nhất trước:

- Gửi lại cùng mã sự kiện không tạo thêm phiên bản, thêm lần chuyển hay khoản phí.
- Trùng mã phiên bản nhưng nội dung/đích thay thế khác nhau phải báo xung đột, không ghi đè.
- Gói tin sai thứ tự không làm đảo chuỗi. Thời gian nhận không thay thế hiệu lực của nguồn có thẩm quyền.
- Thiếu tiền nhiệm, sai cơ sở hoặc khác chuỗi đi vào đối soát; không tự nối bằng tên người bệnh.
- Bộ nhớ đệm phải được làm mới hoặc kiểm tra hiệu lực trước khi trả bản; không chỉ đổi nhãn trên giao diện nhưng vẫn tải tệp cũ.
- Cần phân biệt đã tiếp nhận kỹ thuật, đã áp dụng trạng thái và bên nhận đã xác nhận. Một phản hồi vận chuyển thành công không chứng minh người nhận đã xem.

Trong triển khai dùng FHIR, kiểm soát cập nhật theo phiên bản tài nguyên (`version-aware update`) có thể hỗ trợ phát hiện ghi đè cạnh tranh; khả năng thực tế phụ thuộc máy chủ và hợp đồng triển khai. Nó hỗ trợ kiểm soát đồng thời, không thay thế ràng buộc duy nhất về hiệu lực nghiệp vụ. [HL7 FHIR R4: RESTful API, update và version-aware updates](https://hl7.org/fhir/R4/http.html)

## 10. Ranh giới tài chính và các quy trình liên quan

Thay một bản kết quả không đồng nghĩa phát sinh thêm một dịch vụ. Trong ca `KQ-042`, các dòng nghĩa vụ thanh toán giữ nguyên; chứng từ đối soát có thể thêm tham chiếu đến V03 nhưng vẫn giữ lịch sử gói từng được lập với V01/V02.

Nếu lần điều chỉnh làm lộ ra việc cần sửa thông tin thanh toán, chuyển sang quy trình điều chỉnh chứng từ được duyệt, có quan hệ đến chứng từ gốc và quyết định riêng. Không sửa số tiền đã ghi sổ chỉ bằng thao tác đổi phiên bản kết quả. Người chịu phí, số đã thu, số hoàn và công nợ còn lại phải được đối soát bằng dữ liệu tài chính, không suy ra từ nhãn “đã thay thế”.

| Tình huống phát sinh | Tuyến xử lý tách biệt | Điều chuỗi phiên bản cần giữ |
|---|---|---|
| Đặt trùng lịch | Đối soát lịch hẹn và năng lực tiếp nhận | Không tạo hay gộp chuỗi kết quả chỉ vì sửa lịch |
| Hồ sơ người bệnh trùng | Xác minh, duyệt gộp, lưu ánh xạ nguồn và quyền | Không mất quan hệ phiên bản hoặc truy xuất chéo ngoài quyền |
| Hủy dịch vụ đã thu tiền | Duyệt hủy, xác định nghĩa vụ các bên, hoàn/đối trừ theo chứng từ | Không coi thu hồi kết quả là bằng chứng đã hoàn tiền |
| Sửa thông tin chứng từ | Quy trình điều chỉnh chứng từ và đối soát riêng | Giữ bản kết quả và chứng từ từng được dùng tại thời điểm gửi |
| Thu hồi quyền truy cập | Quy trình quản lý quyền | Không thay đổi lịch sử hiệu lực nội dung hoặc giả lập rằng bản chưa từng được giao |

## Lỗi thường gặp và cách sửa

Mỗi hàng nêu một biểu hiện sai, hệ quả vận hành và cách sửa có thể đưa thẳng vào yêu cầu bàn giao.

| Cách mô tả dễ gây lỗi | Hệ quả | Cách diễn đạt cần có trong yêu cầu |
|---|---|---|
| “Luôn lấy bản mới nhất” | Có thể chọn nháp hoặc bản chưa đến hiệu lực | Chỉ rõ điều kiện phê duyệt, khoảng hiệu lực và trường hợp xung đột |
| “V02 thay V01” nhưng không có mã chuỗi | Có thể nối nhầm cơ sở hoặc kết quả | Ghi phạm vi, định danh bất biến và ràng buộc cùng chuỗi |
| “Có hiệu lực ngày 14/12” | Mỗi hệ thống hiểu một mốc khác nhau | Ghi thời điểm đầy đủ, múi giờ, độ chính xác và cách xử lý biên |
| “Đã gửi tức là đã áp dụng” | Trạng thái nguồn và bên nhận bị đánh đồng | Tách chuyển hiệu lực, phân phối, tiếp nhận và xác nhận |
| Ghi đè PDF tại cùng mã | Không tái dựng được bản từng giao | Giữ hiện vật bất biến và liên kết bản thay thế |
| Thu hồi bản mới rồi tự trả bản cũ | Bản cũ được dùng lại không qua quyết định | Trả trạng thái không có bản hợp lệ hoặc thực hiện quyết định tái áp dụng riêng |
| Cho người đã nhận V01 tải mọi phiên bản | Lộ thông tin sau khi quyền thay đổi | Kiểm tra quyền theo từng lần truy cập và từng phạm vi |
| Tạo phí mỗi lần tăng phiên bản | Thu trùng dù dịch vụ không đổi | Tách sự kiện phiên bản với sự kiện tài chính |
| Chỉ giữ trạng thái hiện tại | Không giải thích được bản đã dùng ở thời điểm trước | Giữ lịch sử quyết định, hiệu lực và phân phối |

Các yêu cầu bàn giao nên đủ để nhóm triển khai trả lời chắc chắn: bản nào được chọn tại đúng biên chuyển, ai được xem lịch sử, tiền nhiệm bị thay thế lúc nào, hệ thống làm gì khi trễ lịch hoặc nhận gói tin ngược thứ tự, và bằng chứng nào chứng minh bản từng được giao. Nếu chưa trả lời được, không dùng một cờ `isLatest` để lấp chỗ trống của quy tắc nghiệp vụ.

## Bài thực hành

Bốn bài dưới đây là các tình huống độc lập. Toàn bộ mã, quyền, thời điểm và số tiền đều giả lập; chỉ sửa thông tin hành chính, không thay đổi nội dung chuyên môn. Không suy ra quy định chi trả thực tế từ các số tiền trong bài.

### Bài 1. Dựng chuỗi và chọn đúng tại biên

**Đầu vào:** Chuỗi `CS-AN/KQ-A15` có A1 hiệu lực từ `2026-12-15T08:00:00+07:00`; A2 thay A1 từ `2026-12-15T09:00:00+07:00`; A3 thay A2 từ `2026-12-15T09:10:00+07:00`. Mỗi lần chuyển đã cam kết đúng hạn, không có thu hồi, người yêu cầu có quyền. A3 được lưu trong tài nguyên có `meta.versionId = 86`; A1, A2, A3 có hiện vật bất biến lần lượt T1, T2, T3.

**Đầu ra cần nộp:** (a) chuỗi quan hệ đúng chiều và ba khoảng hiệu lực; (b) bảng bản/hiện vật được trả tại 08:59:59, 09:00:00 và 09:10:00 cùng ngày, múi giờ `+07:00`; (c) bản được chọn tại `2026-12-15T02:10:00Z` và một câu giải thích vì sao số 86 không quyết định lựa chọn.

### Bài 2. Đối soát một lần chuyển muộn

**Đầu vào:** Chuỗi `CS-BINH/KQ-B16` có B1 đang dùng. B2 sửa tên bộ phận trên đầu trang, được duyệt lúc 13:40, đăng ký lúc 13:45, lịch hiệu lực 14:00 ngày 15/12/2026, múi giờ `+07:00`. Do sự cố, chuyển chỉ được cam kết lúc 14:03. Chính sách đã duyệt yêu cầu chặn trả khi đến hạn mà chưa xác minh được lần chuyển. Nhật ký ghi thực tế một lần giao nhầm hiện vật B1 lúc 14:01, được phát hiện khi đối soát lúc 14:04.

**Đầu ra cần nộp:** (a) bảng phân loại bốn mốc duyệt, đăng ký, hiệu lực theo quyết định và chuyển thực tế; (b) kết quả đúng của yêu cầu tra cứu lúc 14:01 nếu áp dụng chính sách và lúc 14:04 sau chuyển; (c) ít nhất bốn thông tin cần giữ cho lần giao sai và một bước xử lý tiếp theo. Không được sửa nhật ký thành B2 hoặc lùi giờ cam kết về 14:00.

### Bài 3. Chặn hai nhánh cạnh tranh và xử lý gửi lại

**Đầu vào:** Chuỗi `CS-CAM/KQ-C17` có C1. Hai đề nghị C2 và CX đều là bản đầy đủ, cùng định thay C1 lúc 15:00 ngày 15/12/2026, múi giờ `+07:00`. Quyết định cho C2 đã được kiểm tra và cam kết thành công; CX chưa được cam kết. Sự kiện `EV-C2` thông báo lần chuyển sang C2 được nhận lại lúc 15:10, cùng mã và cùng nội dung với lần đã xử lý. Gói lịch sử C1 đến lúc 15:20. Người xử lý có đủ quyền; dịch vụ và số tiền không thay đổi.

**Đầu ra cần nộp:** Bảng ba hàng cho CX, bản gửi lại `EV-C2` và gói C1, gồm quyết định tiếp nhận/chặn, bản đang dùng sau xử lý và bằng chứng lưu. Viết thêm một điều kiện chấp nhận để CX có thể trở thành một bản thay thế hợp lệ trong tương lai; không tự đổi tiền nhiệm mà giữ phê duyệt cũ.

### Bài 4. Tổng hợp hiệu lực, quyền và tài chính

**Đầu vào:** Chuỗi `CS-DUONG/KQ-D18` có D2 thay D1 được cam kết lúc 16:00 ngày 15/12/2026, múi giờ `+07:00`. D2 sửa mã tham chiếu hành chính, không đổi dịch vụ. Người đại diện R có quyền tra cứu chuỗi và xem D1/D2 cho đến khi quyết định thu hồi quyền có hiệu lực lúc 16:06. D2 bị thu hồi theo quyết định riêng lúc 16:10, chưa có bản mới. Nhân viên nội bộ N vẫn có quyền tra cứu trạng thái chuỗi. Phí thỏa thuận giả lập là 750.000 đồng: người bệnh chịu 250.000 và đã nộp đủ; bên bảo hiểm giả lập chịu 500.000, chưa thanh toán. Không có quyết định sửa chứng từ hoặc hoàn tiền.

**Đầu ra cần nộp:** (a) ma trận gồm R lúc 16:04, R lúc 16:07, N lúc 16:11, ghi riêng trạng thái hiệu lực và kết quả truy cập; (b) kết quả khi R mở lại liên kết cố định D1 lúc 16:07; (c) bảng nghĩa vụ, đã thu, còn chờ của từng bên sau 16:10; (d) ít nhất bốn nhóm bằng chứng cần giữ để giải thích các quyết định trên.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Quan hệ là `A3 → A2 → A1`, chiều mũi tên mang nghĩa `replaces`. Các khoảng là A1 `[08:00,09:00)`, A2 `[09:00,09:10)`, A3 `[09:10,chưa xác định)` ngày 15/12/2026, múi giờ `+07:00`. Tại 08:59:59 trả A1/T1; tại 09:00:00 trả A2/T2; tại 09:10:00 trả A3/T3. `02:10:00Z` bằng `09:10:00+07:00` nên cũng chọn A3/T3. Số 86 là phiên bản kỹ thuật của tài nguyên, không chứng minh quan hệ hay hiệu lực nghiệp vụ của A3.

**Bài 2.** `approvedAt = 13:40`, `registeredAt = 13:45`, `effectiveFrom = 14:00`, `activatedAt = 14:03`, cùng ngày và múi giờ đã cho. Lúc 14:01, kênh đúng chính sách phải chặn trả và báo đang đối soát, không khẳng định B1 vẫn là bản hiện hành hoặc phát B2 trước khi xác minh chuyển. Lúc 14:04, chuyển đã cam kết, tra cứu của người có quyền chọn B2. Giữ ít nhất mã chuỗi, mã B1/hiện vật đã giao, bên nhận/kênh, thời điểm giao 14:01, mốc phát hiện 14:04, quyết định hiệu lực và sự cố chuyển muộn. Tạo việc đối soát phạm vi ảnh hưởng và thông báo theo thẩm quyền cho bên đã nhận sai; lần giao thực tế vẫn là B1. Tách hai mốc 14:00 và 14:03 giúp giải thích lịch được duyệt và điều hệ thống thực sự đã làm.

**Bài 3.**

| Đối tượng | Quyết định | Bản đang dùng | Bằng chứng cần giữ |
|---|---|---|---|
| CX | Chặn chuyển do tiền nhiệm/khoảng hiệu lực xung đột với quyết định đã cam kết | C2 | Đề nghị CX, tiền nhiệm mong đợi C1, quyết định C2 thắng cam kết và lý do từ chối CX |
| Gửi lại `EV-C2` | Nhận diện đã xử lý; không tạo thêm bản, lần chuyển hoặc phí | C2 | Mã sự kiện, kết quả xử lý ban đầu và lần nhận lại 15:10 |
| Gói lịch sử C1 | Lưu/đối chiếu quan hệ lịch sử theo hợp đồng; không hạ bản đang dùng | C2 | Mã gói, mã C1, quan hệ, thời gian nhận 15:20 và kết quả xử lý |

Muốn CX được áp dụng về sau, phải lập lại hoặc rà soát lại trên C2 là tiền nhiệm phù hợp, giữ các sửa đổi đã được duyệt của C2 trong bản đầy đủ, xác định lịch mới không chồng lấn và được phê duyệt lại phần bị ảnh hưởng. Chỉ kiểm tra hợp lệ rồi cam kết mới được chuyển, không tự nối CX sang C2 dưới phê duyệt cũ.

**Bài 4.**

| Yêu cầu | Hiệu lực của chuỗi | Kết quả truy cập |
|---|---|---|
| R lúc 16:04 | D2 có hiệu lực | Được trả D2 sau xác thực và kiểm tra quyền |
| R lúc 16:07 | D2 vẫn có hiệu lực | Từ chối nội dung do quyền đã bị thu hồi; không vì thế thu hồi D2 khỏi chuỗi |
| N lúc 16:11 | D2 đã thu hồi, chưa có bản hợp lệ để trả | Được xem trạng thái theo quyền và chuyển xử lý; không tự trả D1 |

R mở liên kết cố định D1 lúc 16:07 vẫn phải kiểm tra quyền và bị từ chối nội dung; đường dẫn cũ không duy trì quyền đã thu hồi, cũng không được tráo sang D2.

| Bên chịu phí | Nghĩa vụ (đồng) | Đã thu (đồng) | Còn chờ thanh toán (đồng) |
|---|---:|---:|---:|
| Người bệnh | 250.000 | 250.000 | 0 |
| Bảo hiểm giả lập | 500.000 | 0 | 500.000 |
| Tổng | 750.000 | 250.000 | 500.000 |

Hoàn tiền là 0 vì không có quyết định tài chính. Giữ các nhóm bằng chứng: quan hệ D2 thay D1 và hiện vật bất biến; quyết định/mốc chuyển; quyết định/mốc thu hồi quyền R và nhật ký truy cập; quyết định thu hồi D2; dữ liệu nghĩa vụ, khoản thu và tham chiếu chứng từ. Nhờ tách các nhóm này có thể giải thích việc mất quyền không đổi hiệu lực, còn thu hồi phiên bản không tự đổi tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã chuỗi ổn định không đủ để chứng minh một người đã nhận chính xác tệp nào?
2. Khi nào quan hệ phụ lục không thể thay bằng `replaces` trong mô hình chọn một bản?
3. Mã băm của hiện vật khớp có chứng minh người phê duyệt có thẩm quyền và bản đã hiệu lực không? Vì sao?
4. Vì sao phải giữ cả thời điểm ghi nhận sự kiện lẫn thời điểm hiệu lực được duyệt trong một yêu cầu hồi tố?
5. Phản hồi tiếp nhận kỹ thuật thành công có đủ để đóng công việc theo dõi bên nhận đã xem bản thay thế không?
6. Vì sao bộ phận viện phí có thể cần mã phiên bản nhưng không cần quyền đọc toàn bộ nội dung kết quả?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã chuỗi có thể lựa chọn các phiên bản khác nhau theo thời gian. Muốn chứng minh lần giao phải giữ mã bản, hiện vật và sự kiện phân phối cụ thể; chỉ mã chuỗi sẽ không nhận diện được nội dung từng giao.
2. Khi tài liệu bổ sung phải đọc cùng bản gốc, bản gốc chưa đương nhiên hết hiệu lực. Gán `replaces` sẽ làm cơ chế chọn một bản ẩn mất phần còn cần đọc; phải đặc tả quan hệ bổ sung và cách hiển thị tập tài liệu riêng.
3. Không. Mã băm hỗ trợ đối chiếu toàn vẹn hiện vật; thẩm quyền phải kiểm tra qua phân quyền/quyết định, còn hiệu lực qua quyết định và lần chuyển hợp lệ. Ba loại bằng chứng không thay thế nhau.
4. Hai mốc trả lời hai câu hỏi khác nhau: quyết định chỉ định áp dụng từ lúc nào và hệ thống biết quyết định lúc nào. Giữ cả hai mới giải thích được giao dịch trong khoảng chưa biết, không viết lại lịch sử giao nhận theo một quyết định đến sau.
5. Không. Nó chỉ xác nhận một lớp tiếp nhận, chưa chứng minh trạng thái đã áp dụng hoặc người nhận đã xem. Tiêu chí đóng việc phải quy định rõ bằng chứng nào cần có và theo dõi xác nhận tương ứng.
6. Mã phiên bản giúp biết chứng từ đối soát đã tham chiếu bản nào. Nhiệm vụ tài chính có thể hoàn thành với dữ liệu tối thiểu đó; cấp toàn bộ nội dung khi không cần sẽ vượt phạm vi công việc và không làm phép tính nghĩa vụ chính xác hơn.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra mã cơ sở, chuỗi, chủ thể, lượt khám và chỉ định; không nối chuỗi chỉ bằng mã người bệnh hoặc ngày hẹn.
- [ ] Xác nhận mỗi quan hệ thay thế trỏ đúng tiền nhiệm bất biến, không tự trỏ, không vòng lặp và không nối nhầm phạm vi.
- [ ] Kiểm tra hiện vật đúng nội dung đã duyệt; tệp cũ và sự kiện từng giao không bị ghi đè.
- [ ] Ghi đủ mốc phê duyệt, đăng ký, lịch hiệu lực, chuyển thực tế và phân phối với múi giờ rõ ràng.
- [ ] Kiểm chứng tại đúng biên khoảng đóng đầu, mở cuối chỉ có một bản hợp lệ; nhiều bản phải chặn tự động.
- [ ] Kiểm chứng hủy lịch trước áp dụng, tiền nhiệm cũ và hai nhánh cạnh tranh không làm thay đổi bản đang dùng sai quyết định.
- [ ] Kiểm chứng chuyển muộn phải chặn/đối soát theo chính sách, giữ cả hiệu lực được duyệt và thời điểm cam kết thực tế.
- [ ] Kiểm chứng thu hồi bản mới không tự hồi sinh bản cũ; không có bản hợp lệ phải trả trạng thái và tuyến xử lý rõ ràng.
- [ ] Kiểm tra quyền riêng cho từng lần xem, tải và phân phối; liên kết bản cũ không vượt qua việc thu hồi quyền.
- [ ] Kiểm chứng sự kiện gửi lại, sai thứ tự và bộ nhớ đệm không đảo chuỗi, tráo hiện vật hoặc tạo phí trùng.
- [ ] Đối chiếu nghĩa vụ, đã thu, hoàn và còn chờ của từng bên; sửa hành chính chỉ đổi tham chiếu nếu không có quyết định tài chính riêng.
- [ ] Xác nhận tình huống chỉ dùng dữ liệu giả lập và phạm vi hành chính, không hướng dẫn chẩn đoán, thực hiện dịch vụ hoặc điều trị.

## Tài liệu tham khảo

Các trang dưới đây là tài liệu chính thức đã được mở đối chiếu cho bài học:

1. [HL7 FHIR R4: DocumentReference, detailed definitions](https://hl7.org/fhir/R4/documentreference-definitions.html): tham khảo danh tính tài liệu và cấu trúc quan hệ giữa tài liệu.
2. [HL7 FHIR R4: RESTful API](https://hl7.org/fhir/R4/http.html): tham khảo lịch sử phiên bản tài nguyên, đọc phiên bản xác định và kiểm soát cập nhật đồng thời.
3. [HL7 FHIR R4: DiagnosticReport, detailed definitions](https://hl7.org/fhir/R4/diagnosticreport-definitions.html): đối chiếu ngữ nghĩa `effective[x]`, `issued` để tránh nhầm với thời điểm hiệu lực hành chính.

Bài học cố ý dùng bản FHIR R4 được xuất bản cố định để minh họa ngữ nghĩa. Mô hình dữ liệu, mã trạng thái, khoảng hiệu lực và chính sách chặn/đối soát trong bài là đề xuất cho ca giả lập, không phải toàn bộ một hồ sơ triển khai FHIR, nghĩa vụ pháp luật hay quy trình chuyên môn y tế. Khi áp dụng thực tế phải thống nhất với cơ sở, hệ thống nguồn và các bên liên thông về thẩm quyền, lưu giữ, quyền truy cập, cách ký/xác thực và trách nhiệm đối soát.
