# Điều kiện tiếp nhận thực hiện do đơn vị chuyên môn công bố

> **Trọng tâm bài học:** Quản trị điều kiện tiếp nhận từ soạn, duyệt, công bố đến chọn đúng phiên bản cho từng lần kiểm tra hành chính. **Nguyên tắc cốt lõi:** Mỗi lần đánh giá phải giữ được phiên bản, dữ liệu và người thực hiện; đổi bản công bố không được viết lại lịch sử hoặc tự cấp quyền thực hiện dịch vụ.

## Mục tiêu học tập

- Xác định đơn vị sở hữu, người phê duyệt và kênh công bố điều kiện tiếp nhận.
- Mô tả một bản điều kiện có phiên bản, phạm vi áp dụng và thời gian hiệu lực rõ ràng.
- Phân biệt kiểm tra hành chính với quyết định thực hiện dịch vụ của đơn vị có thẩm quyền.
- Thiết kế bằng chứng đã dùng bản điều kiện nào, trên dữ liệu nào cho một yêu cầu cụ thể.
- Kiểm chứng thay đổi phiên bản, thiếu thông tin, sai phạm vi và hồ sơ trùng bằng các ca giả lập có kết quả mong đợi.

## 1. Bối cảnh và phạm vi bài học

Trong danh mục dịch vụ của một cơ sở y tế, tên dịch vụ và mã dịch vụ chưa đủ để bộ phận tiếp nhận biết phải dùng thông tin nào, tra bản công bố ở đâu và xử lý thế nào khi bản công bố thay đổi. Bài học này phân tích **cách quản lý, phê duyệt, công bố và tra cứu điều kiện tiếp nhận** do đơn vị sở hữu dịch vụ ban hành.

Phạm vi chỉ gồm quản trị thông tin và kiểm tra hành chính. BA không tự đặt điều kiện chuyên môn, không diễn giải nội dung thành hướng dẫn chẩn đoán, điều trị hoặc thao tác thực hiện dịch vụ. Những điều kiện thực tế phải được người có thẩm quyền của cơ sở xác nhận; các quy tắc trong bài chỉ là dữ liệu giả lập để thiết kế và kiểm thử phần mềm.

Không coi các ví dụ dưới đây là quy định pháp luật, quy trình áp dụng chung cho cơ sở y tế hoặc tiêu chí chuyên môn của bất kỳ dịch vụ thực tế nào.

## 2. Đối tượng cần phân biệt

### 2.1. Bản điều kiện là một đối tượng được quản trị

**Bản điều kiện tiếp nhận** là tập nội dung có chủ sở hữu, phiên bản và phạm vi xác định, được phê duyệt để công bố cho đúng người sử dụng. Một dịch vụ có thể có nhiều bản theo thời gian. Chỉ bản đáp ứng quy tắc hiệu lực tại thời điểm đánh giá mới được dùng cho một lần kiểm tra mới.

Cần phân biệt bốn thời điểm:

| Thời điểm | Ý nghĩa | Câu hỏi BA cần làm rõ |
|---|---|---|
| Phê duyệt | Người có thẩm quyền chấp thuận một nội dung cụ thể | Đã duyệt đúng phiên bản và đúng phạm vi chưa? |
| Công bố | Nội dung được đưa lên kênh được chỉ định | Ai đã có thể tra cứu bản này? |
| Bắt đầu hiệu lực | Bản được phép áp dụng theo chính sách đã thống nhất | Lần kiểm tra mới phải dùng bản nào? |
| Đánh giá yêu cầu | Hệ thống hoặc nhân viên ghi nhận kết quả kiểm tra | Đã dùng bản nào, trên dữ liệu nào? |

Bản đã công bố có thể chưa đến ngày hiệu lực. Bản đã phê duyệt nhưng chưa công bố không được tự xuất hiện trên màn hình tiếp nhận. Việc ghi trạng thái “đã công bố” cũng chưa chứng minh một kênh tích hợp đã nhận thành công nội dung.

### 2.2. Không gộp các đối tượng nghiệp vụ

| Đối tượng | Vai trò trong bài | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Định danh người gắn với yêu cầu, có thể có mã thay thế sau xử lý trùng | Đã có lịch, đã có lượt khám hoặc đã được chấp nhận thực hiện |
| Lịch hẹn | Giữ thông tin dự kiến về dịch vụ, địa điểm và thời gian | Đã qua kiểm tra tiếp nhận hoặc đã được bảo đảm thực hiện |
| Lượt khám | Ngữ cảnh một lần đến cơ sở, nếu quy trình có sử dụng | Mọi dịch vụ trong lượt đều hợp lệ hoặc cùng chịu một điều kiện |
| Chỉ định | Đối tượng yêu cầu dịch vụ riêng, nếu đã phát sinh trong quy trình có thẩm quyền | Đã được thực hiện, đã trả kết quả hoặc đã thanh toán |
| Kết quả | Đối tượng đầu ra riêng của dịch vụ | Có thể sửa bằng cách thay bản điều kiện tiếp nhận |
| Lần đánh giá tiếp nhận | Bằng chứng một yêu cầu được kiểm tra theo một bản điều kiện cụ thể | Quyết định chẩn đoán, điều trị hoặc xác nhận kết quả |

Ví dụ, một lịch hẹn được tạo khi bản V1 đang hiệu lực không tự động được giữ nguyên mọi điều kiện đến ngày đến cơ sở. Cơ sở cần quyết định rõ mốc chọn phiên bản và chính sách chuyển tiếp. Hệ thống phải thực hiện chính sách đã được duyệt, không để nhân viên tự đoán từ ngày tạo lịch.

## 3. Trách nhiệm và ranh giới quyền quyết định

### 3.1. Các vai trò trong mô hình quản trị đề xuất

| Vai trò | Trách nhiệm chính | Giới hạn |
|---|---|---|
| Đơn vị sở hữu dịch vụ | Soạn, giải thích phạm vi và đề nghị thay đổi nội dung | Không sửa âm thầm nội dung của bản đang được sử dụng |
| Người phê duyệt được phân quyền | Duyệt nội dung, phạm vi, hiệu lực và phương án chuyển tiếp | Phê duyệt phải gắn đúng phiên bản, không chỉ gắn tên dịch vụ |
| Người công bố | Phát hành đúng bản đã duyệt lên đúng kênh | Không tự thêm điều kiện hay đổi ngày hiệu lực |
| Nhân viên tiếp nhận | Tra cứu, bổ sung dữ liệu hành chính được phép, ghi nhận lần kiểm tra | Không bỏ qua điều kiện hoặc tự quyết nội dung ngoài thẩm quyền |
| Quản trị kỹ thuật | Duy trì cấu hình, phân quyền và khả năng truy cập | Không thay người có thẩm quyền phê duyệt nội dung |
| Người kiểm tra lịch sử | Xem bằng chứng phù hợp phạm vi được cấp | Không mặc nhiên được đọc toàn bộ hồ sơ người bệnh |
| BA | Làm rõ mô hình dữ liệu, luồng duyệt, ngoại lệ và tiêu chí kiểm thử | Không sáng tạo điều kiện chuyên môn thay đơn vị sở hữu |

Đây là mô hình phân vai để thảo luận, không phải một cơ cấu bắt buộc cho mọi cơ sở. Nếu một người được giao nhiều vai trò, yêu cầu vẫn phải nêu rõ quyền nào cho phép thao tác nào và bằng chứng phê duyệt được ghi ở đâu.

### 3.2. Quyền xem và quyền thay đổi phải tách nhau

Nên phân biệt ít nhất:

- Quyền xem hướng dẫn hành chính đã công bố.
- Quyền xem bản nháp và góp ý nội bộ.
- Quyền duyệt và quyền công bố.
- Quyền rút công bố hoặc chấm dứt hiệu lực theo thẩm quyền.
- Quyền xem dữ liệu yêu cầu cụ thể và lịch sử đánh giá.

Người được xem bản điều kiện chung không vì thế được xem hồ sơ người bệnh. Người tiếp nhận được xem dữ liệu cần thiết cho yêu cầu mình xử lý cũng không vì thế được chỉnh nội dung điều kiện. Khi chia sẻ liên kết, hệ thống cần kiểm tra quyền tại thời điểm mở, thay vì coi người có đường dẫn là người có quyền.

## 4. Cấu trúc một bản công bố có thể kiểm chứng

### 4.1. Thông tin tối thiểu của bản điều kiện

| Nhóm | Trường minh họa | Ý nghĩa |
|---|---|---|
| Định danh | `conditionSetId`, `versionId`, `serviceId` | Nhận diện bộ điều kiện, phiên bản cụ thể và dịch vụ liên quan |
| Chủ sở hữu | `ownerUnitId`, `contactRole` | Đơn vị chịu trách nhiệm và đầu mối xử lý vướng mắc |
| Phạm vi | `siteId`, `channel`, `scopeKey` | Địa điểm, kênh tiếp nhận và tổ hợp phạm vi áp dụng |
| Nội dung | `ruleId`, `displayText`, `requiredFields`, `reviewRoute` | Điều kiện được công bố, dữ liệu hành chính liên quan và đường chuyển xử lý |
| Hiệu lực | `effectiveFrom`, `effectiveTo`, `timeZone` | Khoảng thời gian áp dụng có quy ước biên rõ ràng |
| Phê duyệt | `approvedBy`, `approvedAt`, `approvedRevision` | Bằng chứng người có thẩm quyền đã duyệt chính nội dung này |
| Công bố | `publishedBy`, `publishedAt`, `publicationTargets` | Ai phát hành, khi nào và tới kênh nào |
| Kiểm soát thay đổi | `previousVersionId`, `changeReason`, `contentDigest` | Quan hệ kế tiếp, lý do thay đổi và cách nhận biết nội dung không bị đổi |
| Xử lý chuyển tiếp | `transitionPolicyId` | Chính sách được duyệt đối với yêu cầu đã tồn tại |

`scopeKey` không nên chỉ là một câu mô tả tự do. Nếu hệ thống phải chọn bản theo địa điểm và kênh, các giá trị đó cần có mã có cấu trúc để kiểm tra trùng phạm vi.

Nếu phạm vi bao gồm loại bên chi trả, phải xác định đó là chiều chọn bản điều kiện hay chỉ là thông tin của yêu cầu. Không được tự động biến “được tiếp nhận hành chính” thành “được bảo hiểm thanh toán”. Quyền lợi và phần tiền từng bên chịu vẫn phải được xác minh trong quy trình viện phí riêng.

### 4.2. Cấu trúc một lần đánh giá

Một lần đánh giá nên lưu được:

```text
assessmentId
requestId
serviceId
conditionVersionId
assessmentTime + timeZone
policyAnchorTime
scopeUsed
inputSnapshotRef hoặc tập dữ liệu hành chính cần thiết
originalPatientRef + resolvedPatientRef, nếu có xử lý mã hồ sơ
outcome + ruleOutcomes + reasonCodes
actorId hoặc systemActor
previousAssessmentId, nếu đây là lần đánh giá lại
```

`policyAnchorTime` là mốc dùng để chọn bản điều kiện theo chính sách của cơ sở. Trong ví dụ ở phần 6, đó là thời điểm máy chủ nhận lệnh gửi một lần đánh giá mới, không phải lúc mở màn hình. Đây là giả định của bài, không phải quy tắc chung.

Dữ liệu phục vụ kiểm chứng chỉ nên gồm phần cần thiết. Không sao chép toàn bộ hồ sơ vào nhật ký công bố. Nhật ký công bố và nhật ký đánh giá có đối tượng, quyền xem và mục đích khác nhau.

### 4.3. Không biến mọi câu chữ thành quy tắc tự động

Chỉ cấu hình kiểm tra tự động đối với điều kiện hành chính có ý nghĩa rõ, dữ liệu đầu vào xác định và kết quả được chủ sở hữu chấp thuận. Nội dung cần người có thẩm quyền xem xét phải đi theo đường chuyển xử lý đã công bố.

Nếu câu chữ chưa rõ “thiếu thì yêu cầu bổ sung hay chặn?”, BA phải ghi nhận điểm cần quyết định. Không tự chuyển câu đó thành điều kiện từ chối trong phần mềm. Một bộ điều kiện chưa đủ thông tin để triển khai phải được trả lại bước soạn hoặc duyệt, không để nhân viên tiếp nhận tự diễn giải từng ca.

## 5. Vòng đời phiên bản và cách chọn bản áp dụng

### 5.1. Luồng quản trị

```mermaid
flowchart LR
    A["Soạn nháp"] --> B["Gửi duyệt đúng nội dung và phạm vi"]
    B -->|Trả lại|C["Sửa bản nháp"]
    C --> A
    B -->|Chấp thuận|D["Ghi bằng chứng phê duyệt"]
    D --> E["Kiểm tra nội dung và lịch trước công bố"]
    E -->|Khớp bản đã duyệt|F["Công bố và nhận xác nhận từng kênh"]
    E -->|Nội dung đã đổi|C
    F --> G["Được chọn khi đến thời điểm hiệu lực"]
    G --> H["Thay thế hoặc rút theo quyết định có lưu vết"]
```

Cần tách trạng thái xử lý nội dung với hiệu lực thời gian. Ví dụ, V2 đã được công bố hôm nay nhưng ngày mai mới hiệu lực; V1 vẫn có thể là bản áp dụng cho lần đánh giá hôm nay. Màn hình nên hiển thị cả “đã công bố” và “hiệu lực từ”, thay vì một nhãn “mới nhất” gây hiểu nhầm.

Các điểm kiểm soát khi phát hành:

1. Bản có chủ sở hữu và đúng mã dịch vụ đang được quản trị.
2. Nội dung gửi công bố trùng nội dung đã duyệt. Thay đổi sau duyệt phải quay lại bước phù hợp.
3. Phạm vi và thời gian hiệu lực không tạo hai bản cùng áp dụng cho một lần đánh giá.
4. Có chính sách chuyển tiếp và đầu mối xử lý ngoại lệ khi thay đổi ảnh hưởng yêu cầu đang chờ.
5. Kênh nhận đã xác nhận phát hành; lỗi một kênh phải hiển thị được, không chỉ ghi “thành công” ở nơi gửi.
6. Bản cũ vẫn tra cứu được trong lịch sử với quyền phù hợp.

### 5.2. Khoảng hiệu lực và xung đột

Trong bài, dùng khoảng **bao gồm đầu, không bao gồm cuối**: `[effectiveFrom, effectiveTo)`. Thời điểm đúng bằng `effectiveTo` của V1 không còn thuộc V1. `effectiveTo` rỗng nghĩa là chưa có mốc kết thúc được xác định, không có nghĩa bản đó không thể bị thay thế về sau.

Với cùng một mã dịch vụ, cùng phạm vi và cùng thời điểm chọn bản, kết quả phải xác định được duy nhất một bản áp dụng. Nếu có hai bản cùng khớp, không chọn bản có số lớn hơn hoặc ngày sửa gần hơn để che lỗi. Hệ thống báo xung đột cấu hình, giữ yêu cầu chờ xử lý và chuyển tới đầu mối có thẩm quyền.

Nếu không có bản khớp, cần phân biệt:

- Dịch vụ không được công bố cho địa điểm hoặc kênh đang chọn.
- Khoảng hiệu lực bị bỏ trống do cấu hình.
- Kênh chưa đồng bộ được bản đã công bố.
- Bản đã bị rút mà chưa có phương án thay thế.

Không tự dùng bản hết hiệu lực, bản nháp hoặc một bản “gần giống” của địa điểm khác. Cách tiếp tục xử lý phải theo phương án được cơ sở phê duyệt, có lưu vết.

### 5.3. Giữ lịch sử, không viết lại quyết định cũ

Nội dung một phiên bản đã công bố cần được giữ nguyên để tái dựng lịch sử. Sửa lỗi nội dung tạo một phiên bản kế tiếp và có lý do thay đổi, kể cả khi phần sửa chỉ là cách diễn đạt. Nếu hệ thống cho phép chỉnh thông tin trình bày không ảnh hưởng nội dung, phải định nghĩa rõ loại sửa, quyền sửa và lịch sử của nó.

Khi V2 có hiệu lực:

- Những lần đánh giá mới chọn bản theo chính sách đã công bố.
- Những lần đánh giá cũ vẫn tham chiếu V1 và dữ liệu đã dùng khi đó.
- Việc đánh giá lại tạo bản ghi mới, liên kết bản ghi trước; không thay `conditionVersionId` của lần cũ.
- Yêu cầu đã tiếp nhận nhưng chưa xử lý tiếp cần được xem theo chính sách chuyển tiếp. Không tự hủy hàng loạt hoặc tự coi tất cả đều được tiếp tục.

Nếu cần rút một bản đang áp dụng, phải ghi người quyết định, lý do, thời điểm và phạm vi ảnh hưởng. Một lỗi kỹ thuật không trao cho quản trị hệ thống quyền tự đổi nội dung nghiệp vụ hoặc phát hành hồi tố.

## 6. Sản phẩm mẫu: Công bố và đánh giá hành chính đầu-cuối

### 6.1. Dữ kiện chung

Toàn bộ mã, thời điểm và quy tắc dưới đây đều do bài học tạo ra. “Dịch vụ minh họa A” không đại diện cho một kỹ thuật hay quy trình y tế thực tế.

| Thuộc tính | Giá trị giả lập |
|---|---|
| Dịch vụ | `DV-A`, tên hiển thị “Dịch vụ minh họa A” |
| Đơn vị sở hữu | `DVSH-A` |
| Điểm tiếp nhận | `DIEM-A` |
| Kênh áp dụng | `QUAY` |
| Múi giờ dùng trong bài | `Asia/Ho_Chi_Minh`, UTC+07:00 |
| Mốc chọn bản | Thời điểm máy chủ nhận lệnh gửi một lần đánh giá mới |
| Chính sách chuyển tiếp | `CSCT-01`: lần đã hoàn tất giữ nguyên; lần mới sau mốc đổi bản dùng bản mới |
| Phần chưa hoàn tất khi đổi bản | Được giữ thành bản nháp; khi gửi đánh giá lại thì chọn lại bản theo thời điểm gửi |

Có hai phiên bản đã được người phê duyệt giả lập `DUYET-A` duyệt và người công bố giả lập `CONGBO-A` phát hành:

| Phiên bản | Phê duyệt | Công bố | Khoảng hiệu lực, UTC+07:00 |
|---|---|---|---|
| `DK-A-V1` | 01/08/2026 09:00 | 01/08/2026 10:00 | Từ 02/08/2026 00:00 đến trước 10/08/2026 08:00 |
| `DK-A-V2` | 08/08/2026 09:00 | 08/08/2026 10:00 | Từ 10/08/2026 08:00; chưa định ngày kết thúc |

Trong bộ dữ liệu kiểm thử, V1 đã được kết thúc hiệu lực tại mốc bắt đầu V2 theo một thay đổi lịch hiệu lực được duyệt và lưu vết. Không sửa phần nội dung điều kiện của V1.

### 6.2. Quy tắc hành chính giả lập

| Mã | Nội dung do chủ sở hữu giả lập công bố | V1 | V2 | Khi chưa đáp ứng |
|---|---|---|---|---|
| `HC-01` | Yêu cầu có mã hồ sơ và giải được về đúng một hồ sơ đang sử dụng | Có | Có | Chờ xác minh định danh; không tự chọn một trong nhiều hồ sơ |
| `HC-02` | Yêu cầu có mã dịch vụ `DV-A`, địa điểm `DIEM-A`, kênh `QUAY` | Có | Có | Báo không đúng phạm vi; chuyển đúng đầu mối, không tự đổi yêu cầu |
| `HC-03` | Yêu cầu có mã phiếu yêu cầu hành chính `requestRef` duy nhất | Có | Có | Yêu cầu bổ sung mã hoặc kiểm tra yêu cầu trùng |
| `HC-04` | Có mã đầu mối hành chính gửi yêu cầu `sourceDeskRef` trong danh sách giả lập `{BAN-A, BAN-B}` | Không | Có | Chờ bổ sung hoặc xác minh mã đầu mối |

`requestRef` chỉ là mã phiếu hành chính trong dữ liệu giả lập. Nó không thay thế chỉ định. `sourceDeskRef` là mã bàn gửi yêu cầu, không phải nguồn chuyên môn hay tiêu chí lựa chọn dịch vụ. Các điều kiện trên không kiểm tra nội dung chuyên môn của bất kỳ hồ sơ, chỉ định hoặc kết quả nào.

Tính duy nhất của `requestRef` được kiểm tra giữa các yêu cầu khác nhau. Những lần đánh giá lại của cùng một yêu cầu vẫn dùng mã phiếu đó; không coi việc giữ nguyên `PX-101` trong các lần đánh giá của `YC-101` là phiếu trùng.

Kết quả kiểm tra được đặt tên để tránh diễn giải quá mức:

| Kết quả | Ý nghĩa trong mô hình |
|---|---|
| `DAT_HANH_CHINH` | Đã thỏa tập điều kiện hành chính được kiểm tra, không phải phê duyệt thực hiện dịch vụ |
| `CHO_BO_SUNG` | Thiếu dữ liệu có thể bổ sung theo quy tắc đã công bố |
| `CHO_XAC_MINH` | Có mâu thuẫn định danh hoặc cần người được phân quyền xem xét |
| `SAI_PHAM_VI` | Yêu cầu không thuộc phạm vi bản điều kiện đang xét |
| `LOI_CAU_HINH` | Không xác định được duy nhất một bản áp dụng hoặc thiếu cấu hình cần thiết |

Nếu nhiều lỗi cùng xuất hiện, hệ thống lưu các lỗi tìm được nhưng chọn trạng thái tổng theo thứ tự xử lý đã được thống nhất. Trong bài, ưu tiên lỗi chọn phiên bản, sau đó sai phạm vi, mâu thuẫn cần xác minh, thiếu thông tin, cuối cùng mới là đạt. Không được báo “đạt” chỉ vì một điều kiện đã qua.

### 6.3. Dòng thời gian của một yêu cầu

Yêu cầu `YC-101` có mã hồ sơ `HS-101`, `requestRef=PX-101`, dịch vụ `DV-A`, địa điểm `DIEM-A`, kênh `QUAY`; chưa có `sourceDeskRef`.

1. Lịch `LH-101` được tạo ngày 09/08/2026. Mã lịch được liên kết vào yêu cầu nhưng không phải lần đánh giá tiếp nhận.
2. Lúc 07:59 ngày 10/08/2026, nhân viên hoàn tất lần đánh giá `DG-101A`. Hệ thống chọn V1 và ghi `DAT_HANH_CHINH`.
3. Lúc 08:01 cùng ngày, nhân viên khởi tạo một lần đánh giá mới `DG-101B` cho chính yêu cầu đó. Theo `CSCT-01`, hệ thống chọn V2 và ghi `CHO_BO_SUNG` do thiếu `sourceDeskRef`.
4. Sau khi bổ sung `sourceDeskRef=BAN-A`, nhân viên gửi đánh giá lại lúc 08:05. Bản ghi `DG-101C` tham chiếu V2, liên kết `DG-101B` và ghi `DAT_HANH_CHINH`.
5. Cả ba bản ghi vẫn còn. Kết quả mới không làm mất bằng chứng rằng 07:59 đã dùng V1 với dữ liệu lúc đó.

Việc tạo lần đánh giá mới ở bước 3 là thao tác giả lập để kiểm thử chuyển phiên bản. Không suy ra rằng mọi yêu cầu đã đạt trước mốc đổi bản đều bắt buộc đánh giá lại. Một thao tác tiếp tục xử lý dựa trên lần đánh giá đã hoàn tất phải theo chính sách chuyển tiếp được duyệt, không tự mở lần mới chỉ vì màn hình được tải lại.

### 6.4. Bộ đầu ra hoàn chỉnh và lý do thiết kế

Đầu ra của kịch bản là bộ bản công bố ở 6.1, bảng quy tắc ở 6.2 và sổ đánh giá dưới đây. Cả ba lần đều thuộc `YC-101`, dịch vụ `DV-A`, phạm vi `DIEM-A/QUAY`, chính sách `CSCT-01`, mã hồ sơ đầu vào và đã giải đều là `HS-101`; người thực hiện giả lập là `TIEPNHAN-A`. Thời điểm máy chủ nhận lệnh cũng là mốc chọn bản; mọi thời điểm dùng UTC+07:00.

| Lần đánh giá | Thời điểm ngày 10/08/2026 | Bản điều kiện | Tham chiếu dữ liệu | Kết quả từng quy tắc | Trạng thái tổng | Lần trước |
|---|---|---|---|---|---|---|
| `DG-101A` | 07:59:00 | `DK-A-V1` | `SN-101A` | HC-01, HC-02, HC-03 đạt; HC-04 không thuộc V1 | `DAT_HANH_CHINH` | Không có |
| `DG-101B` | 08:01:00 | `DK-A-V2` | `SN-101B` | HC-01, HC-02, HC-03 đạt; HC-04 thiếu mã | `CHO_BO_SUNG` | `DG-101A` |
| `DG-101C` | 08:05:00 | `DK-A-V2` | `SN-101C` | HC-01, HC-02, HC-03, HC-04 đạt | `DAT_HANH_CHINH` | `DG-101B` |

`SN-101A` và `SN-101B` cùng lưu tập dữ liệu hành chính đã nêu của `YC-101`, với `requestRef=PX-101` và `sourceDeskRef` chưa có. `SN-101C` lưu cùng dữ liệu định danh, thêm `sourceDeskRef=BAN-A`, người bổ sung `TIEPNHAN-A` và thời điểm 08:05:00. Đây là các tham chiếu giả lập đến ảnh chụp dữ liệu tối thiểu, không phải yêu cầu sao chép bệnh án. Sổ công bố giữ riêng bằng chứng `DUYET-A` và `CONGBO-A`, lịch ở 6.1, xác nhận của kênh `QUAY` và thay đổi lịch kết thúc V1 đã được duyệt.

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Tách ngày công bố khỏi ngày hiệu lực:** V2 có thể được đọc trước ngày áp dụng; chọn bản chỉ theo số phiên bản sẽ áp dụng HC-04 quá sớm.
2. **Giữ từng lần đánh giá và ảnh chụp đầu vào:** bản mới không làm mất lý do vì sao lần trước đạt hoặc thiếu; `previousAssessmentId` giúp nối lịch sử mà không sửa bản ghi cũ.
3. **Giới hạn đầu ra ở hành chính:** thông báo của `DG-101B` là “Thiếu mã đầu mối hành chính theo DK-A-V2”; không biến nó thành quyết định chuyên môn, xác nhận bảo hiểm hoặc lệnh hoàn tiền.

**Ngoại lệ đầu-cuối:** nếu lệnh gửi `DG-101C` đã lưu thành công nhưng phản hồi mất mạng, gửi lại cùng mã chống lặp trả đúng `DG-101C` thay vì sinh lần thứ tư. Nếu cùng mã chống lặp nhưng dữ liệu gửi lại khác, hệ thống từ chối và yêu cầu thao tác mới; không thay ảnh chụp `SN-101C`. Quyền tra sổ đánh giá phải được kiểm tra riêng với quyền tra bản công bố.

## 7. Luồng xử lý và các ngoại lệ đáng phân tích

### 7.1. Luồng kiểm tra hành chính

```mermaid
flowchart TD
    A["Nhận yêu cầu và kiểm tra quyền thao tác"] --> B["Xác định dịch vụ, địa điểm, kênh và mốc chọn bản"]
    B --> C{"Phạm vi được công bố?"}
    C -->|Không|D["Ghi sai phạm vi và chuyển đúng đầu mối"]
    C -->|Có|E{"Chọn được duy nhất một bản đang áp dụng?"}
    E -->|Không|F["Ghi lỗi cấu hình và chuyển xử lý"]
    E -->|Có|G["Kiểm tra tập dữ liệu và quy tắc hành chính"]
    G --> H["Ghi kết quả từng quy tắc, lý do, bản và dữ liệu đã dùng"]
    H --> I["Trả thông báo đúng quyền hoặc chuyển xác minh, bổ sung"]
    D --> J["Lưu bằng chứng theo quyền tra cứu"]
    F --> J
    I --> J
```

Thông báo cho nhân viên nên nêu đúng vấn đề có thể xử lý: “Thiếu mã đầu mối hành chính theo bản DK-A-V2” thay vì “Không đủ điều kiện thực hiện”. Câu sau dễ làm người đọc hiểu là kết luận chuyên môn.

Thông báo cho người đặt lịch chỉ nên hiển thị phần nội dung được phép công bố cho họ. Không đưa tên tài khoản duyệt, ghi chú nội bộ hoặc dữ liệu hồ sơ khác vào thông báo công khai.

### 7.2. Thay đổi trong lúc nhân viên đang thao tác

Nếu màn hình mở lúc 07:58 nhưng gửi lúc 08:02, theo chính sách của ví dụ, lần gửi mới chọn V2. Hệ thống cần trả rõ bản đã đổi và phần dữ liệu hành chính cần bổ sung, không âm thầm lưu kết quả theo V1 từ bộ nhớ trình duyệt.

Về thiết kế, lần gửi phải được kiểm tra nhất quán với phiên bản có hiệu lực tại mốc được chọn. Nếu phiên bản hoặc dữ liệu thay đổi trong khi lưu, yêu cầu được trả về để xác nhận lại thay vì lưu một kết quả trộn V1 và V2. Không cần người tiếp nhận tự suy luận thứ tự sự kiện từ nhiều màn hình.

Gửi lại cùng một thao tác vì mất mạng không được tạo hai quyết định độc lập. Một mã chống lặp cho thao tác gửi giúp trả lại kết quả đã lưu. Khi người dùng thực sự yêu cầu đánh giá lại với dữ liệu mới, hệ thống tạo lần đánh giá mới có liên kết lịch sử.

### 7.3. Hồ sơ trùng và gộp hồ sơ

Giả sử `HS-101-CU` đã được người có quyền gộp vào `HS-101`, có bản ghi ánh xạ được hệ thống công nhận. Khi đánh giá mới, hệ thống lưu cả mã nhận vào và mã hồ sơ đã giải về; kết quả trước gộp vẫn giữ tham chiếu lịch sử.

Nếu có hai hồ sơ cùng được gợi ý và chưa có quyết định gộp, điều kiện `HC-01` chưa đạt. Nhân viên tiếp nhận chuyển xác minh, không chọn hồ sơ dựa trên tên giống nhau và không gộp hồ sơ như một cách vượt điều kiện. Công bố V2 cũng không phải lý do để tự gộp hồ sơ.

### 7.4. Lịch trùng, đã thu tiền và đã có kết quả

Các tình huống này liên quan vận hành cơ sở y tế nhưng không được trộn với quyền sửa bản điều kiện:

- **Lịch trùng:** hai lịch có thể tham chiếu cùng phiên bản. Việc phát hiện và xử lý trùng lịch là luồng khác; đạt điều kiện hành chính không chứng minh không trùng lịch.
- **Dịch vụ đã thu tiền:** một lần kiểm tra mới ở trạng thái chờ bổ sung không được tự sinh hủy dịch vụ hoặc hoàn tiền. Nếu có yêu cầu hủy, cần chuyển quy trình hủy, xác định khoản đã thu và phần từng bên chịu theo quy tắc viện phí đã được duyệt.
- **Đã có kết quả:** thay đổi điều kiện tiếp nhận không được sửa nội dung hoặc trạng thái kết quả. Nếu có điều chỉnh kết quả, đó là quy trình riêng với thẩm quyền và lưu vết riêng; lịch sử bản điều kiện vẫn được giữ để tra cứu.

Trong dữ liệu kiểm thử của bài, chỉ xác nhận các liên kết và tính không tự động phát sinh tác động ngoài phạm vi. Không mô phỏng thao tác chuyên môn hoặc đặt quy tắc hoàn tiền, bảo hiểm hay điều chỉnh kết quả thay cơ sở.

### 7.5. Kênh chưa đồng bộ hoặc bản công bố bị rút

Kênh tiếp nhận cần cho biết mã bản đang hiển thị và thời điểm đồng bộ. Nếu máy trạm còn V1 sau mốc V2, máy chủ phải phát hiện khi gửi. Không chỉ dựa vào nhãn “đã cập nhật” của giao diện.

Khi một bản bị rút, quyết định rút phải xác định các lần đánh giá mới, bản nháp và yêu cầu đã hoàn tất bị ảnh hưởng ra sao. Nếu chưa có phương án được phê duyệt, hệ thống giữ trạng thái chờ xử lý và thông báo đúng đầu mối, không tự áp dụng lại bản cũ. Giữ bản trong kho lịch sử không có nghĩa bản đó tiếp tục được chọn cho yêu cầu mới.

## 8. Yêu cầu và tiêu chí chấp nhận mẫu

Những yêu cầu dưới đây là mẫu cho bộ dữ liệu giả lập, cần được điều chỉnh khi phân tích một cơ sở cụ thể.

### YC-01. Phát hành đúng nội dung đã duyệt

**Yêu cầu:** Người công bố chỉ được phát hành phiên bản đã được duyệt đúng nội dung, phạm vi và lịch hiệu lực.

**Chấp nhận:** Khi nội dung thay đổi sau phê duyệt, thao tác công bố bị chặn; không có bản thay đổi xuất hiện ở kênh tiếp nhận; lịch sử ghi được lý do và người thực hiện thao tác bị chặn.

### YC-02. Chọn bản tại biên thời gian

**Yêu cầu:** Mọi lần đánh giá mới tuân thủ khoảng hiệu lực và mốc chọn bản của `CSCT-01`.

**Chấp nhận:** Tại 10/08/2026 07:59:59 UTC+07:00 chọn V1; tại đúng 08:00:00 chọn V2. Hai lần đánh giá lưu mã bản tương ứng và không thay đổi khi người dùng xem lại sau đó.

### YC-03. Không tự chọn khi cấu hình mâu thuẫn

**Yêu cầu:** Không cho công bố lịch hiệu lực mới nếu gây chồng lấn trên cùng phạm vi. Nếu dữ liệu tích hợp vẫn tạo xung đột, lần đánh giá phải dừng ở `LOI_CAU_HINH`.

**Chấp nhận:** Không có kết quả `DAT_HANH_CHINH` cho lần đánh giá bị xung đột; có bằng chứng lỗi và đầu mối tiếp nhận xử lý; không thay đổi các lần đánh giá trước.

### YC-04. Bổ sung dữ liệu có lịch sử

**Yêu cầu:** Đánh giá lại sau bổ sung tạo bản ghi mới liên kết bản trước.

**Chấp nhận:** Với `YC-101`, lần thiếu `sourceDeskRef` ở V2 còn nguyên; lần bổ sung `BAN-A` được ghi riêng; tra cứu cho thấy ai bổ sung, khi nào và lần nào đã dùng dữ liệu đó.

### YC-05. Đúng quyền và đúng phạm vi dữ liệu

**Yêu cầu:** Quyền xem bản công bố không cấp quyền xem mọi yêu cầu có sử dụng bản đó.

**Chấp nhận:** Tài khoản chỉ xem danh mục đọc được hướng dẫn hành chính đã công bố nhưng không mở được chi tiết hồ sơ `HS-101`; tài khoản tiếp nhận không công bố hoặc sửa V2; người kiểm tra lịch sử chỉ xem được phạm vi đã cấp.

### YC-06. Không tạo tác động nghiệp vụ ngoài thẩm quyền

**Yêu cầu:** Thay đổi bản điều kiện hoặc kết quả kiểm tra hành chính không tự hủy lịch, hủy chỉ định, hoàn tiền hay sửa kết quả.

**Chấp nhận:** Kiểm thử thay V1 bằng V2 và đánh giá lại một yêu cầu có liên kết chứng từ thu giả lập; các chứng từ, chỉ định và kết quả vẫn giữ nguyên. Hệ thống chỉ ghi kết quả hành chính và việc chuyển xử lý theo cấu hình đã duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn bản có số cao nhất, kể cả chưa công bố hoặc chưa hiệu lực | Gộp ba khái niệm duyệt, công bố, hiệu lực; yêu cầu bị áp dụng điều kiện quá sớm | Chỉ chọn bản đã công bố khớp phạm vi và mốc thời gian. Sai: chọn V2 ngày 09/08 vì mới hơn → Đúng: chọn V1 nếu vẫn thuộc khoảng V1 |
| Công bố nội dung vừa sửa dựa trên phê duyệt cũ | Bằng chứng phê duyệt không còn gắn đúng nội dung; kênh tiếp nhận nhận quy tắc chưa được duyệt | So khớp bản sửa với `approvedRevision` và bằng chứng nội dung trước phát hành; đổi nội dung phải quay lại duyệt |
| Mở lịch sử sau 08:00 rồi tự thay `conditionVersionId` V1 thành V2 | Nhầm xem lại với đánh giá mới; không tái dựng được quyết định lúc 07:59 | Đọc nguyên bản ghi cũ; chỉ thao tác đánh giá lại rõ ràng mới tạo bản ghi mới liên kết lần trước |
| Gán V1 hoặc V2 tùy ý khi cùng hiệu lực | Chọn theo thứ tự truy vấn che xung đột cấu hình; cùng đầu vào có thể cho hai kết quả | Chặn chồng lấn trước công bố; nếu xung đột vẫn lọt qua, ghi `LOI_CAU_HINH` và chuyển đầu mối, không ghi một mã bản như đã áp dụng |
| Cho người xem danh mục mở mọi hồ sơ sử dụng bản đó | Dùng chung quyền xem thông tin công bố và dữ liệu yêu cầu; lộ dữ liệu không cần thiết | Kiểm tra quyền trên yêu cầu và nhật ký riêng. Người chỉ xem danh mục đọc được V2 nhưng bị từ chối mở `HS-101` |
| Tự gộp hai hồ sơ được gợi ý để qua HC-01 | Xem trùng tên như bằng chứng định danh; có thể gắn yêu cầu sai người | Ghi `CHO_XAC_MINH`; chỉ giải mã qua ánh xạ gộp đã được duyệt và lưu cả mã đầu vào, mã sau gộp |
| Tự hủy lịch, hoàn tiền hoặc sửa kết quả khi V2 yêu cầu bổ sung | Coi trạng thái hành chính là quyết định cho toàn bộ nghiệp vụ; làm sai chứng từ và mất lịch sử | Giữ nguyên đối tượng liên kết; tạo chuyển xử lý đúng đầu mối khi có yêu cầu riêng, kèm tham chiếu bản điều kiện, không tự phát lệnh thay đổi |

## Bài thực hành

### Dữ kiện chung cho Bài 1–4

Dùng nguyên bộ dịch vụ, phạm vi, phiên bản và quy tắc ở phần 6. Mọi thời điểm dưới đây cùng ngày 10/08/2026, UTC+07:00. “Bắt đầu lần đánh giá mới” là lúc máy chủ nhận lệnh gửi đánh giá, không phải lúc mở màn hình. Các ca độc lập, không nối tiếp hoặc cộng dồn dữ liệu giữa các dòng. Trừ chỗ được nêu khác, mã hồ sơ giải về duy nhất, mã yêu cầu không trùng, địa điểm là `DIEM-A` và kênh là `QUAY`.

| Ca | Dữ kiện |
|---|---|
| A | Bắt đầu lần đánh giá mới lúc 07:59; có `requestRef=PX-A`; chưa có `sourceDeskRef` |
| B | Bắt đầu lần đánh giá mới đúng 08:00; có `requestRef=PX-B`; chưa có `sourceDeskRef` |
| C | Bắt đầu lần đánh giá mới 08:05; có `requestRef=PX-C`, `sourceDeskRef=BAN-B`; địa điểm là `DIEM-B`, nơi không có bản công bố nào trong dữ liệu bài |
| D | Bắt đầu lần đánh giá mới 08:10; có `requestRef=PX-D`, `sourceDeskRef=BAN-A`; mã hồ sơ đầu vào đã có ánh xạ gộp được duyệt về một hồ sơ đang dùng |
| E | Bắt đầu lần đánh giá mới 08:15; có `requestRef=PX-E`, `sourceDeskRef=BAN-A`; hai hồ sơ cùng được gợi ý nhưng chưa xác minh |
| F | Bắt đầu lần đánh giá mới 08:20 với dữ liệu hành chính đầy đủ; do lỗi tích hợp, hai bản cùng phạm vi và cùng hiệu lực tại thời điểm đó |
| G | Màn hình mở từ 07:58, chưa từng lưu đánh giá; gửi lần đầu lúc 08:02, có `requestRef=PX-G` nhưng chưa có `sourceDeskRef` |
| H | Đã hoàn tất một lần đánh giá V1 lúc 07:59; chỉ mở xem lịch sử lúc 08:30, không yêu cầu đánh giá mới |

Với mỗi ca, hãy xác định:

1. Bản nào được áp dụng, hoặc vì sao không chọn được bản?
2. Trạng thái hành chính và lý do cần hiển thị là gì?
3. Bằng chứng nào cần được lưu để kiểm tra lại sau này?
4. Hệ thống có được tự hủy lịch, sửa chỉ định, hoàn tiền hay sửa kết quả không?

### Bài 1. Chọn bản tại biên thời gian

Giải hai ca A và B độc lập trong bảng trên. Đầu ra là hai dòng gồm bốn nội dung đã yêu cầu: phiên bản, trạng thái và lý do, bằng chứng cần lưu, tác động được phép. Ghi rõ tại sao mốc đúng 08:00 không còn thuộc V1.

### Bài 2. Sai phạm vi và định danh

Giải các ca C, D, E độc lập. Đầu ra là bảng ba dòng theo bốn nội dung trên, thêm cột đầu mối cần chuyển xử lý nếu chưa đạt. Phân biệt không có phạm vi công bố với chưa xác minh được một hồ sơ; nêu hai mã hồ sơ nào phải lưu khi có ánh xạ gộp.

### Bài 3. Xung đột, dữ liệu màn hình cũ và chỉ xem lịch sử

Giải các ca F, G, H độc lập. Đầu ra là ba tiêu chí Given–When–Then, mỗi tiêu chí nêu trạng thái hoặc dữ liệu được đọc, bằng chứng và điều không được thay đổi. Với F, không giả định hệ thống có quyền tự chọn bản mới hơn; với H, không tạo lần đánh giá mới.

### Bài 4. Phát hành nội dung bị đổi sau duyệt

V3 đã được duyệt cho `DIEM-A`, nhưng người công bố sửa nội dung `HC-04` trước khi bấm phát hành. V2 vẫn đang hiệu lực. Thiết kế một tiêu chí chặn công bố và một tiêu chí chọn bản cho yêu cầu mới; mỗi tiêu chí nêu người thao tác, điều kiện đầu vào, kết quả và bằng chứng. Đầu ra phải xác định cả đường đưa bản sửa về duyệt lại và bản tiếp tục được dùng.

### Bài 5. Kiểm thử ranh giới với hệ thống liên quan

Mỗi dòng dưới đây là một bộ dữ liệu độc lập, chỉ có mã hành chính; không có nội dung hồ sơ hoặc kết quả chuyên môn. Hệ thống liên quan đã cung cấp các trạng thái ghi trong bảng. Thao tác chung cần kiểm thử là công bố V2 rồi tra hoặc gửi đánh giá mới lúc 08:10 ngày 10/08/2026 tại `DIEM-A/QUAY`; các dữ liệu HC khác đầy đủ, trừ chỗ nêu thiếu `sourceDeskRef`.

| Bộ giả lập | Dữ kiện đầu vào đã có |
|---|---|
| L | Hệ thống lịch báo cờ trùng cho `LH-X1` và `LH-X2`, cùng hồ sơ, `DV-A`, địa điểm và khung giờ; chưa có quyết định xử lý trùng |
| H | `HS-CU` đã có ánh xạ gộp được duyệt `GOP-01` về `HS-MOI`; lần đánh giá cũ vẫn tham chiếu `HS-CU` |
| T | Có yêu cầu hủy chờ duyệt `YC-HUY-01`, chứng từ `THU-01` đã thu người bệnh 100.000 VND; sổ phân bổ giả lập `VP-01` ghi tổng 300.000 VND: người bệnh chịu 100.000, bên bảo hiểm chịu 150.000, bên tài trợ chịu 50.000; hai bên sau chưa thu. Lần đánh giá mới thiếu `sourceDeskRef` |
| K | Hệ thống kết quả có bản cũ `KQ-01-R1`, bản điều chỉnh `KQ-01-R2` và mã lưu vết được duyệt `DC-01`; tài khoản tiếp nhận chỉ được thấy mã và trạng thái liên kết, không thấy nội dung |

Số tiền và phần từng bên chịu ở T chỉ là số liệu sổ giả lập được cung cấp sẵn để kiểm tra không bị thay đổi. Không suy ra tỷ lệ bảo hiểm thực tế hoặc quyền hoàn tiền từ chúng.

Đầu ra gồm bốn dòng kiểm thử với: trạng thái hành chính mong đợi, đối tượng nào phải giữ nguyên, bằng chứng trước–sau và đầu mối có quyền xử lý việc ngoài phạm vi. Riêng T, lập thêm phiếu chuyển viện phí tối thiểu gồm tham chiếu yêu cầu hủy, chứng từ, sổ phân bổ, phần từng bên chịu, phần đã thu và quyết định còn chờ. Không tự tính khoản hoàn hoặc đánh dấu đã hủy. Riêng K, chỉ kiểm tra tham chiếu và lưu vết điều chỉnh đã có, không thiết kế cách sửa nội dung kết quả.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

**Bài 1.** Các ca A và B có kết quả dưới đây. Khoảng V1 loại trừ mốc kết thúc nên đúng 08:00 phải chọn V2; thời điểm tạo lịch không đổi quy tắc này.

| Ca | Bản áp dụng và kết quả mong đợi |
|---|---|
| A | V1; `DAT_HANH_CHINH` vì V1 chưa có `HC-04` |
| B | V2; `CHO_BO_SUNG` vì thiếu `sourceDeskRef` ngay tại biên bắt đầu V2 |
| C | Không có bản áp dụng cho `DIEM-B`; báo `SAI_PHAM_VI` do địa điểm không được công bố trong bộ dữ liệu, không mượn bản của `DIEM-A` |
| D | V2; `DAT_HANH_CHINH`; lưu cả mã hồ sơ đầu vào và mã sau ánh xạ, không sửa lịch sử gộp |
| E | V2; `CHO_XAC_MINH` vì chưa xác định duy nhất hồ sơ; không tự gộp hoặc tự chọn |
| F | Không chọn một bản tùy ý; `LOI_CAU_HINH`; chuyển đầu mối xử lý xung đột |
| G | V2; `CHO_BO_SUNG`; thời điểm mở màn hình không giữ quyền sử dụng V1 |
| H | Chỉ hiển thị bản ghi cũ tham chiếu V1; không phát sinh đánh giá mới và không viết lại kết quả |

**Bài 2.** Dùng các dòng C, D, E trong bảng đáp án: C chuyển đầu mối danh mục/phạm vi; E chuyển người có quyền xác minh định danh. D không cần gộp lại vì đã có ánh xạ được duyệt: lưu `originalPatientRef` là mã đầu vào và `resolvedPatientRef` là mã hồ sơ đang dùng; có thể tra bản ghi ánh xạ theo quyền. Không thay tên hoặc mã trong các lần đánh giá cũ.

**Bài 3.** Ba tiêu chí có thể viết như sau:

- **F:** Given có hai bản cùng khớp phạm vi và hiệu lực, When gửi một lần đánh giá mới, Then ghi `LOI_CAU_HINH`, không gán một bản tùy ý, lưu thời điểm và tham chiếu các cấu hình xung đột để đầu mối quản trị xử lý; không sửa lần đánh giá trước. Chọn bản lớn hơn không chứng minh bản đó là bản được phép áp dụng.
- **G:** Given màn hình giữ V1 từ 07:58 nhưng chưa lưu, When máy chủ nhận lần gửi đầu lúc 08:02, Then chọn V2, ghi `CHO_BO_SUNG` do thiếu mã đầu mối và cho biết bản đã đổi; không lấy thời điểm mở màn hình làm mốc chọn. Lưu mốc máy chủ, V2 và dữ liệu gửi để chứng minh lý do.
- **H:** Given lần V1 lúc 07:59 đã hoàn tất, When người có quyền chỉ mở xem lúc 08:30, Then hiển thị nguyên bản ghi V1, không tạo lần mới; sự kiện đọc có thể được ghi trong nhật ký truy cập riêng. Tách đọc và đánh giá mới giúp không đổi quyết định chỉ vì tải lại giao diện.

Với ca C, lý do đã biết là ngoài phạm vi công bố, không phải lỗi thiếu lịch hiệu lực ở một phạm vi lẽ ra có bản. Trong ca F, vấn đề là xung đột dữ liệu chọn bản, không phải thiếu thông tin của yêu cầu. Hai lỗi phải có thông báo và đầu mối xử lý khác nhau.

Bằng chứng cần giữ gồm mã yêu cầu, phạm vi, mốc chọn bản, mã bản nếu chọn được, kết quả từng quy tắc đã kiểm tra, dữ liệu hành chính cần thiết và người thực hiện. Khi không chọn được bản, lưu lý do và thông tin cấu hình đủ để truy vết theo quyền, không ghi bừa một mã phiên bản như thể đã áp dụng.

Không ca nào trong bài cho phép tự hủy lịch, sửa chỉ định, hoàn tiền hoặc sửa kết quả. Những tác động đó cần quy trình và thẩm quyền riêng.

Ở bài tập V3, thao tác công bố bị chặn do nội dung không còn trùng bản đã duyệt. Bản thay đổi phải được gửi duyệt lại theo luồng quản trị. V2 tiếp tục áp dụng khi vẫn đáp ứng điều kiện hiệu lực; V3 chưa hợp lệ không được đưa vào lựa chọn chỉ vì có số phiên bản cao hơn.

**Bài 4.** Tiêu chí chặn: Given người công bố gửi V3 đã sửa HC-04 sau duyệt, When phát hành, Then từ chối vì nội dung không khớp phê duyệt, ghi người thao tác, thời điểm, bản gửi và lý do; chuyển bản sửa về luồng duyệt. Tiêu chí chọn bản: Given nhân viên tiếp nhận gửi yêu cầu mới trong phạm vi và hiệu lực V2, When chọn bản, Then vẫn dùng V2, lưu mã bản và mốc chọn; không chọn V3 chưa công bố hợp lệ. Hai tiêu chí tách kiểm soát phát hành khỏi tính liên tục của tiếp nhận.

**Bài 5.** So sánh trạng thái và tham chiếu trước–sau như sau:

| Bộ | Đánh giá hành chính mới | Giữ nguyên và bằng chứng | Đầu mối riêng |
|---|---|---|---|
| L | V2, `DAT_HANH_CHINH` nếu chỉ xét HC-01 đến HC-04 | Hai lịch và cờ trùng vẫn còn; sổ đánh giá không phát sinh lệnh hủy lịch. Đạt hành chính không xóa xung đột lịch | Bộ phận quản lý lịch theo quyền |
| H | V2, `DAT_HANH_CHINH` | Lần mới lưu `HS-CU`, `HS-MOI`, `GOP-01`; lần cũ giữ mã đã dùng, vì ánh xạ không phải quyền viết lại lịch sử | Đầu mối quản trị định danh khi cần tra quyết định gộp |
| T | V2, `CHO_BO_SUNG` | `YC-HUY-01` còn chờ duyệt; `THU-01` và `VP-01` giữ nguyên mã, số tiền, trạng thái; không sinh hoàn tiền hoặc giảm trách nhiệm một bên chỉ vì thiếu mã hành chính | Đầu mối hủy dịch vụ và viện phí được phân quyền |
| K | V2, `DAT_HANH_CHINH` | Các mã R1, R2 và `DC-01` còn nguyên; nhật ký cho thấy công bố V2 không sửa kết quả. Kiểm thử tiếp nhận không mở nội dung vượt quyền | Đơn vị quản lý kết quả có thẩm quyền, không phải người công bố danh mục |

Phiếu chuyển ở T có thể ghi: `YC-HUY-01; THU-01; VP-01; tổng 300.000 VND; người bệnh chịu/đã thu 100.000/100.000; bảo hiểm chịu/đã thu 150.000/0; tài trợ chịu/đã thu 50.000/0; quyết định hủy và điều chỉnh tài chính: CHỜ DUYỆT; nguồn chuyển: lần đánh giá V2 thiếu sourceDeskRef`. Tổng phần từng bên chịu bằng tổng sổ; số đã thu không đồng nghĩa tổng trách nhiệm. Phiếu chỉ chuyển dữ kiện cho người có quyền, không tự phê duyệt khoản hoàn. Việc giữ nguyên các đối tượng liên kết chứng minh ranh giới của quy trình công bố và kiểm tra hành chính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã duyệt”, “đã công bố” và “đang hiệu lực” không thể gộp thành một trạng thái “mới nhất”?
2. Một lịch hẹn và một lần đánh giá tiếp nhận có quan hệ gì? Có thể dùng ngày tạo lịch làm mốc chọn bản mặc định không?
3. Tại sao `requestRef` vẫn giữ nguyên khi cùng một yêu cầu được đánh giá lại, nhưng `assessmentId` phải khác?
4. `contentDigest` giúp nhận biết nội dung đổi sau duyệt nhưng có tự chứng minh người công bố có quyền không?
5. Vì sao kho còn lưu V1 không có nghĩa V1 được dùng làm bản dự phòng cho yêu cầu mới khi V2 bị rút?
6. Nhật ký công bố, nhật ký đánh giá và nhật ký truy cập cần phân biệt ở điểm nào để không lộ thông tin người bệnh?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Duyệt gắn với nội dung được chấp thuận, công bố gắn với kênh đã phát hành, hiệu lực gắn với khoảng thời gian được áp dụng. Một bản có thể đã duyệt và công bố nhưng chưa đến ngày dùng, nên chỉ nhãn “mới nhất” là không đủ.
2. Lịch thể hiện kế hoạch, lần đánh giá ghi một lần kiểm tra trên dữ liệu và phiên bản cụ thể. Mốc chọn phải do chính sách được duyệt quy định; trong bài là lúc máy chủ nhận lệnh đánh giá mới, không phải ngày tạo lịch.
3. `requestRef` nhận diện phiếu của một yêu cầu; nhiều lần đánh giá vẫn thuộc phiếu đó. `assessmentId` nhận diện từng quyết định trên dữ liệu tại một thời điểm, nên phải khác để không ghi đè lịch sử. Gửi lại cùng thao tác do mất mạng là trường hợp chống lặp, không phải đánh giá lại.
4. Không. Dấu nhận biết nội dung chỉ hỗ trợ so khớp; hệ thống còn phải kiểm tra quyền của người công bố, bản được duyệt, phạm vi và lịch hiệu lực. Nội dung trùng không trao quyền cho tài khoản không được phép phát hành.
5. Lưu trữ phục vụ truy vết không phải cấp hiệu lực. Chỉ phương án thay thế hoặc khôi phục được người có thẩm quyền duyệt mới cho phép chọn một bản; tự lùi V1 có thể áp dụng sai điều kiện.
6. Nhật ký công bố theo dõi phiên bản và hành vi phát hành; nhật ký đánh giá theo dõi yêu cầu, quy tắc và dữ liệu hành chính cần thiết; nhật ký truy cập theo dõi ai đã đọc hoặc thao tác gì. Tách mục đích, quyền và dữ liệu giúp người tra danh mục không nhìn thấy toàn bộ lịch sử hồ sơ.

</details>

## Checklist trước khi xuất bản

- [ ] Bản công bố có mã dịch vụ, chủ sở hữu và đầu mối xử lý vướng mắc xác định.
- [ ] Người duyệt và người công bố có quyền tương ứng; nội dung gửi công bố trùng bản được duyệt.
- [ ] Phạm vi dịch vụ, địa điểm, kênh có mã có cấu trúc; thử sai địa điểm không dùng bản của nơi khác.
- [ ] Khoảng hiệu lực có múi giờ và quy ước biên; kiểm thử trước, đúng và sau mốc đổi bản.
- [ ] Công bố bị chặn nếu tạo chồng lấn; dữ liệu xung đột lọt qua không được chọn bản tùy ý.
- [ ] Mỗi kênh có xác nhận phát hành và mã bản hiển thị; màn hình cũ được phát hiện khi gửi.
- [ ] Chính sách chuyển tiếp nêu rõ bản nháp, lần hoàn tất và thao tác đánh giá mới, không hủy hàng loạt tự động.
- [ ] Lần đánh giá lưu mốc chọn, bản áp dụng, dữ liệu cần thiết, kết quả từng quy tắc, lý do và người thực hiện.
- [ ] Đánh giá lại tạo bản ghi liên kết; gửi lại cùng thao tác trả kết quả đã lưu, không tạo quyết định trùng.
- [ ] Hồ sơ chưa xác minh chuyển đúng đầu mối; ánh xạ gộp được duyệt không viết lại mã trong lịch sử cũ.
- [ ] Quyền xem danh mục không mở được hồ sơ, sổ đánh giá hoặc nội dung kết quả ngoài phạm vi được cấp.
- [ ] Kiểm thử liên kết lịch, chỉ định, kết quả và viện phí chứng minh đổi bản không tự sửa các đối tượng này; phiếu chuyển viện phí tách phần từng bên chịu khỏi số đã thu.

## Kết luận

Một danh mục có điều kiện tiếp nhận đáng tin cậy phải trả lời được: ai chịu trách nhiệm nội dung, ai đã duyệt, công bố ở đâu, áp dụng cho phạm vi nào, có hiệu lực lúc nào và yêu cầu đã được kiểm tra theo bản nào. Giá trị của phân tích nghiệp vụ ở đây nằm ở việc giữ ranh giới quyền quyết định và tạo được bằng chứng nhất quán. Kết quả kiểm tra hành chính không thay thế quyết định chuyên môn, xác nhận quyền lợi bảo hiểm hay kết quả của dịch vụ.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng ấn bản cố định HL7 FHIR R4, v4.0.1, để tra mô hình dữ liệu và lưu vết; không được dùng làm điều kiện chuyên môn hoặc quy định thanh toán. Bộ trường và quy tắc của `DV-A` là mô hình thiết kế giả lập của bài, không phải một tài nguyên FHIR hoàn chỉnh hoặc yêu cầu mọi cơ sở phải triển khai FHIR.

1. [HL7 FHIR R4 — HealthcareService: Detailed Descriptions](https://hl7.org/fhir/R4/healthcareservice-definitions.html). Tra `providedBy`, `location`, `eligibility` và `eligibility.comment` để đối chiếu mô tả đơn vị cung cấp, địa điểm và điều kiện của dịch vụ; không coi `eligibility` là xác nhận quyền lợi bảo hiểm.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cách gắn hoạt động tạo, sửa hoặc ký với tác nhân và phiên bản đích; dùng để tham khảo bằng chứng nội dung đã được duyệt và nguồn gốc phiên bản.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra sự kiện truy cập, thao tác cấu hình, tác nhân, thời điểm và kết quả phục vụ kiểm tra lịch sử; đối chiếu sự khác nhau giữa nhật ký an ninh và bằng chứng nguồn gốc nội dung.
4. [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html). Tra `vread` và `history` khi cần đọc đúng phiên bản hoặc lịch sử tài nguyên tích hợp; phiên bản kỹ thuật không tự thay thế mã phiên bản nghiệp vụ hay chính sách hiệu lực của bản công bố.
