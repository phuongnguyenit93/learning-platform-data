# Điều kiện hồ sơ, phạm vi và giới hạn được cơ sở xác nhận với bên chi trả

> **Trọng tâm bài học:** Tách kết quả kiểm tra thành phần hồ sơ tại cơ sở khỏi bằng chứng quyết định đã được nguồn mô phỏng cung cấp. **Nguyên tắc cốt lõi:** Chỉ xác minh trên đúng đối tượng, phạm vi và phiên bản; giữ nguyên mã quyết định, giới hạn cùng lịch sử nguồn, không biến trạng thái hồ sơ thành một cam kết chi trả.

## Mục tiêu học tập

- Phân biệt bộ hồ sơ đầy đủ, bằng chứng hợp lệ về nguồn, phạm vi khớp và kết quả quyết định được nguồn mô phỏng cung cấp.
- Xác định một xác nhận đang gắn với hồ sơ người bệnh, lịch hẹn, lượt khám hay chỉ định nào.
- Thiết kế trường dữ liệu cho điều kiện hồ sơ, phạm vi, giới hạn và phiên bản mà không tự tạo quy tắc quyền lợi.
- Nhận diện trường hợp cần dừng sử dụng ảnh chụp xác nhận vì thay đổi đối tượng, phiên bản hoặc nguồn bằng chứng.
- Mô tả quyền đọc, kiểm tra và ghi nhận; giữ được dấu vết khi bổ sung hồ sơ, hủy dịch vụ hoặc điều chỉnh kết quả.

## 1. Bài toán vận hành và ranh giới của bài học

Ở quầy tiếp nhận, một nhân viên có thể nhìn thấy ba thông tin cùng lúc: bộ hồ sơ đã đủ thành phần, đã có một bản phản hồi và lượt khám đang mở. Ba thông tin đó chưa chứng minh bản phản hồi đang áp dụng cho đúng chỉ định hiện tại. Bản phản hồi có thể thuộc lượt khám khác, tham chiếu phiên bản chỉ định cũ hoặc chỉ có phạm vi cho một tập dịch vụ nhỏ hơn tập đang hiển thị.

Bài học tập trung vào cách cơ sở y tế **ghi nhận bằng chứng, kiểm tra độ đầy đủ và đối chiếu phạm vi của một xác nhận với bên chi trả**. Sản phẩm của quy trình là một ảnh chụp thông tin có nguồn, phiên bản và giới hạn sử dụng rõ ràng. Đây không phải quy trình tự xác định quyền lợi bảo hiểm.

> **Phạm vi mô phỏng:** Tất cả tổ chức, định danh, thành phần hồ sơ, phản hồi và quy tắc trong bài đều do bài tập giả lập đặt ra. Một phản hồi được coi là có thẩm quyền chỉ trong mô hình học tập vì bộ dữ liệu đã gán nguồn đó là nguồn quyết định. Nội dung quyết định và giới hạn được giữ nguyên như dữ liệu đầu vào, không suy diễn hoặc tính lại. Bài không sử dụng hợp đồng thật, điều khoản thật, hồ sơ người bệnh thật; không hướng dẫn lập hoặc nộp yêu cầu thanh toán, đàm phán bảo hiểm, tư vấn pháp lý, tài chính, chẩn đoán hay điều trị. Không có giao dịch hoặc thanh toán thực tế.

## 2. Tách bốn câu hỏi trước khi thiết kế trạng thái

Một nhãn “đã xác nhận” chung thường che mất câu hỏi mà nhân viên thực sự cần trả lời.

| Câu hỏi vận hành | Bằng chứng cần có trong mô hình | Điều không được suy ra |
|---|---|---|
| Bộ hồ sơ có đủ thành phần cho lần kiểm tra này không? | Danh mục thành phần và phiên bản danh mục; mỗi thành phần có mã, trạng thái và nguồn | Đủ hồ sơ không đồng nghĩa có quyền lợi hoặc được chi trả |
| Bản phản hồi có đúng nguồn và nguyên vẹn không? | Mã nguồn được cấu hình trong bộ mô phỏng, định danh phản hồi, phiên bản và dấu kiểm tra toàn vẹn | Nhận được phản hồi không đồng nghĩa nội dung phản hồi đã chấp thuận |
| Phạm vi phản hồi có khớp đối tượng đang xem không? | Các liên kết và phiên bản của lượt khám, chỉ định, nhóm dịch vụ, cơ sở, bên chi trả | Khớp một dòng dịch vụ không cho phép áp dụng sang mọi dòng khác |
| Nguồn quyết định đã trả về nội dung nào? | Mã quyết định và nguyên văn nội dung từ dữ liệu mô phỏng | Hệ thống cơ sở không được tự diễn giải thành tỷ lệ, số tiền hoặc nghĩa vụ thanh toán |

Bốn câu hỏi có bốn kết quả độc lập. Ví dụ, `completeness = COMPLETE` có thể đi cùng `scopeCheck = MISMATCH` nếu bộ hồ sơ đủ nhưng bản phản hồi thuộc phiên bản chỉ định cũ. `scopeCheck = MATCH` cũng có thể đi cùng `authorityDecision = NOT_RECEIVED` nếu mới có bản kê phạm vi mà chưa có quyết định.

Nên hiển thị rõ bốn trục thay vì dùng màu xanh duy nhất. Người dùng cần biết mình đang nhìn thấy **kết quả kiểm tra tại cơ sở** hay **nội dung được nguồn quyết định cung cấp**.

## 3. Đối tượng nghiệp vụ và liên kết đúng cấp

### 3.1. Năm đối tượng không thay thế cho nhau

| Đối tượng | Ý nghĩa trong bài | Cách liên hệ với xác nhận |
|---|---|---|
| Hồ sơ người bệnh `PAT-SIM-201` | Định danh nội bộ giả lập của một người | Xác định đối tượng thông tin; không chứa sẵn một xác nhận dùng chung cho mọi lượt |
| Lịch hẹn `APT-SIM-410` | Dự kiến thời gian và điểm tiếp nhận | Chỉ là ngữ cảnh trước tiếp nhận; không đại diện cho lượt thực tế |
| Lượt khám `ENC-SIM-510` | Một lần tiếp nhận đã được tạo trong mô hình | Là một phần khóa phạm vi của bộ hồ sơ và phản hồi |
| Chỉ định `ORD-SIM-610/v1` | Một dòng yêu cầu dịch vụ giả lập, có trạng thái và phiên bản | Là mục tiêu cụ thể được bản phản hồi tham chiếu |
| Kết quả `RES-SIM-710/v1` | Đối tượng đầu ra của dịch vụ, có lịch sử phiên bản riêng | Nếu bộ thành phần yêu cầu tham chiếu kết quả thì phải ghi đúng phiên bản; không dùng nội dung kết quả để tự xét quyền lợi |

Một người có hai lịch hẹn không đồng nghĩa hai lịch hẹn dùng chung một lượt. Một lượt có nhiều chỉ định không đồng nghĩa mọi chỉ định có cùng phạm vi xác nhận. Một kết quả được điều chỉnh không thay đổi định danh chỉ định theo cách ngầm định.

### 3.2. Khóa phạm vi

Một ảnh chụp phạm vi tối thiểu của bài tập gồm:

- `patientReference`: định danh hồ sơ và phiên bản ánh xạ định danh.
- `encounterReference`: lượt khám cụ thể.
- `orderReference`: chỉ định cụ thể cùng phiên bản.
- `facilityReference`: cơ sở được phản hồi nhắc đến.
- `payerReference`: bên chi trả giả lập mà bằng chứng được gán cho.
- `serviceReference`: mã dịch vụ giả lập cùng phiên bản danh mục.
- `requestSnapshotVersion`: phiên bản bộ thông tin đã được chụp để đối chiếu.

Đây là khóa đối chiếu dữ liệu, không phải công thức xác định quyền lợi. Phạm vi nào bị bỏ trống phải mang nghĩa rõ ràng. `null` không được ngầm hiểu là “mọi cơ sở”, “mọi lượt” hoặc “mọi dịch vụ”. Nếu nguồn mô phỏng không cung cấp đủ trường để đối chiếu thì kết quả tại cơ sở là `INDETERMINATE`, không phải `MATCH`.

## 4. Điều kiện hồ sơ: mô tả đủ, thiếu và chưa kiểm tra

### 4.1. Danh mục thành phần của bộ mô phỏng

Trong tình huống này, danh mục `DOCSET-SIM-A/v1` quy định ba thành phần học tập. Đây không phải danh sách giấy tờ áp dụng cho bất kỳ chương trình bảo hiểm thật nào.

| Mã thành phần giả lập | Dữ liệu cần ghi nhận | Mục đích kiểm tra |
|---|---|---|
| `CMP-IDLINK` | Tham chiếu định danh giả lập và phiên bản liên kết | Bộ thông tin thuộc đúng hồ sơ đang đối chiếu |
| `CMP-ENCOUNTER` | Mã lượt và bản chụp chỉ định hiện hành | Phạm vi đang dùng có đúng ngữ cảnh nghiệp vụ |
| `CMP-SCOPE` | Bản kê phạm vi dịch vụ giả lập, nguồn tạo và phiên bản | Có đủ dữ liệu để so sánh với phản hồi được cung cấp |

Chỉ lưu loại thành phần, trạng thái, tham chiếu giả lập và lý do thiếu khi cần thiết. Bài tập không cần ảnh giấy tờ tùy thân, bệnh sử, nội dung kết quả chuyên môn hay thông tin thẻ bảo hiểm thật.

### 4.2. Trạng thái của từng thành phần

- `NOT_CHECKED`: chưa có người hoặc tiến trình thực hiện kiểm tra.
- `PRESENT`: có thành phần đúng loại và đúng tham chiếu theo danh mục mô phỏng.
- `MISSING`: thiếu thành phần được danh mục của lần kiểm tra yêu cầu.
- `INVALID_REFERENCE`: có thành phần nhưng mã đối tượng hoặc phiên bản không khớp.
- `NOT_REQUIRED`: danh mục mô phỏng xác định thành phần này không thuộc lần kiểm tra; phải có tham chiếu tới mục cấu hình tương ứng.

Không dùng một ô trống để đại diện cho cả “không cần” và “chưa kiểm tra”. Khi thiếu bằng chứng cấu hình cho `NOT_REQUIRED`, giữ trạng thái chưa xác định và đưa về bước kiểm tra, không tự miễn thành phần.

### 4.3. Tổng hợp độ đầy đủ

Kết quả tổng hợp phải chỉ ra phiên bản danh mục đã dùng:

- `COMPLETE`: mọi thành phần được yêu cầu tại phiên bản danh mục đã được kiểm tra và có tham chiếu phù hợp.
- `INCOMPLETE`: có ít nhất một thành phần bắt buộc bị thiếu hoặc sai tham chiếu.
- `UNCHECKED`: chưa đủ kết quả kiểm tra để kết luận độ đầy đủ.

Mọi thay đổi danh mục đều tạo phiên bản mới. Bộ hồ sơ đủ theo `DOCSET-SIM-A/v1` không tự động trở thành đủ theo `v2`. Không xóa kết quả cũ; lưu lần kiểm tra cũ và tạo lần mới nếu ngữ cảnh sử dụng yêu cầu phiên bản khác.

Thông báo tốt: “Thiếu CMP-SCOPE theo DOCSET-SIM-A/v1, lần kiểm tra CK-SIM-031”. Thông báo kém: “Không đủ điều kiện bảo hiểm”. Thông báo thứ hai đã vượt từ kiểm tra thành phần hồ sơ sang phán quyết không được mô hình cho phép.

## 5. Phạm vi và giới hạn: lưu nguyên văn, kiểm tra đúng ngữ cảnh

### 5.1. Phạm vi là tập đối tượng được nêu rõ

Bản phản hồi giả lập `EVD-SIM-901/v1` chỉ tham chiếu:

```text
Hồ sơ: PAT-SIM-201, ánh xạ định danh IDMAP-SIM-01/v1
Lượt khám: ENC-SIM-510
Chỉ định: ORD-SIM-610/v1
Cơ sở: FAC-SIM-A
Bên chi trả: PAY-SIM-A
Dịch vụ: DV-SIM-A, danh mục CAT-SIM-04/v1
Bản chụp đầu vào: SNAP-SIM-031/v1
Nguồn quyết định của bộ mô phỏng: AUTH-SIM-A
Mã quyết định giữ nguyên: DEC-SIM-701
Nội dung quyết định: có trong fixture DEC-SIM-701, không diễn giải ở cơ sở
Giới hạn giữ nguyên: LIM-SIM-201/v1
Bản phản hồi thay thế: chưa được cung cấp
```

Các mã `DEC-SIM-701` và `LIM-SIM-201/v1` là dữ liệu opaque: hệ thống bài tập giữ và hiển thị theo phân quyền, không phân tích mã để suy ra “được duyệt”, “bị từ chối”, tỷ lệ chi trả hay hạn mức còn lại. Việc mã chứa số lớn hay nhỏ không có ý nghĩa nghiệp vụ.

### 5.2. Tách ba loại giới hạn

| Loại giới hạn | Cách biểu diễn trong bài | Cách xử lý tại cơ sở |
|---|---|---|
| Giới hạn phạm vi đối tượng | Danh sách tham chiếu do phản hồi cung cấp | So khớp định danh và phiên bản, báo thiếu dữ liệu hoặc khác biệt |
| Giới hạn của bằng chứng | Phiên bản phản hồi, liên kết thay thế và điều kiện sử dụng được nguồn mô phỏng nêu rõ | Không dùng bản đã bị thay thế hoặc không còn khớp bản chụp hiện tại |
| Nội dung giới hạn quyền lợi | Tham chiếu `limitReference` cùng nội dung nguyên gốc từ fixture | Chỉ lưu hoặc hiển thị nguyên bản theo quyền; không tính toán hoặc bổ sung điều kiện |

Nếu fixture có trường thời hạn thì giữ nguyên giá trị và cách hiểu được cung cấp trong fixture. Nếu không có trường đó, không tự gán số ngày hiệu lực. Nếu thiếu ngữ nghĩa đủ rõ để quyết định khả năng dùng lại bằng chứng, đánh dấu chưa xác định và chờ dữ liệu mô phỏng bổ sung. Không coi “không ghi thời hạn” là “vô thời hạn”.

### 5.3. Phiên bản là một phần của phạm vi

Sửa chỉ định từ `ORD-SIM-610/v1` thành `v2` tạo ra ngữ cảnh khác với phản hồi đang tham chiếu `v1`. Hệ thống được phép phát hiện khác phiên bản. Hệ thống không được tự kết luận quyết định của nguồn vẫn áp dụng cho `v2` chỉ vì tên dịch vụ không đổi.

Tương tự, `LIM-SIM-201/v2` phải được lưu như một phiên bản khác. Không ghi đè nội dung `v1`; không ghép phần quyết định của phản hồi cũ với phần giới hạn của phản hồi mới thành một xác nhận chưa từng tồn tại.

## 6. Mô hình dữ liệu tối thiểu

Tách dữ liệu thành các bản ghi có trách nhiệm rõ ràng:

| Bản ghi | Trường chính | Bất biến cần giữ |
|---|---|---|
| `EvidenceBundle` | `bundleId`, `documentSetVersion`, các thành phần, `snapshotId`, `snapshotVersion` | Mỗi lần kiểm tra tham chiếu đúng một bản chụp |
| `CompletenessCheck` | `checkId`, `bundleVersion`, kết quả từng thành phần, tổng hợp, người kiểm tra, mốc sự kiện | Kết quả tổng hợp truy ngược được về các thành phần |
| `AuthorityEvidence` | `evidenceId`, `sourceId`, `sourceEvidenceVersion`, `decisionReference`, `limitReference`, `supersedesEvidenceId` | Nội dung nguồn và liên kết thay thế không bị sửa tại chỗ |
| `ScopeSnapshot` | Các tham chiếu hồ sơ, lượt, chỉ định, cơ sở, bên chi trả và danh mục | Không tự mở rộng trường thiếu thành phạm vi bao trùm |
| `FacilityVerification` | `verificationId`, `checkId`, `evidenceId`, `scopeCheck`, lý do, người ghi nhận | Xác minh tại cơ sở không thay đổi quyết định nguồn |
| `AuditEvent` | Đối tượng, hành động, phiên bản trước/sau, tác nhân, mốc sự kiện và lý do | Có thể dựng lại trình tự mà không cần sửa lịch sử |

Ví dụ bản ghi đã kiểm tra ngữ cảnh, chỉ dùng dữ liệu giả lập:

```json
{
  "verificationId": "VER-SIM-081",
  "bundleReference": "BND-SIM-031/v2",
  "documentSetReference": "DOCSET-SIM-A/v1",
  "snapshotReference": "SNAP-SIM-031/v1",
  "completeness": "COMPLETE",
  "evidenceReference": "EVD-SIM-901/v1",
  "sourceReference": "AUTH-SIM-A",
  "decisionReference": "DEC-SIM-701",
  "limitReference": "LIM-SIM-201/v1",
  "scopeCheck": "MATCH",
  "versionCheck": "CURRENT_FOR_SNAPSHOT",
  "facilityState": "CONTEXT_VERIFIED",
  "useMode": "EVIDENCE_DISPLAY_ONLY",
  "paymentResponsibility": "NOT_DETERMINED_BY_THIS_RECORD"
}
```

`CURRENT_FOR_SNAPSHOT` chỉ nói bằng chứng đang khớp ảnh chụp được nêu, không bảo đảm hiệu lực cho một tình huống tương lai. `CONTEXT_VERIFIED` chỉ ghi nhận kết quả kiểm tra của cơ sở. Nó không phải mã quyền lợi và không cho phép thu tiền, phân bổ tiền hay ghi nhận nghĩa vụ của bất kỳ bên nào.

Không chèn dữ liệu chưa có nguồn vào `decisionReference` hoặc `limitReference`. Khi chưa có phản hồi, hai trường này để trống có chủ đích và trạng thái nguồn là `NOT_RECEIVED`. Tuyệt đối không điền một giá trị mặc định có vẻ giống quyết định của bên chi trả.

## 7. Luồng nghiệp vụ tại cơ sở

```mermaid
flowchart TD
    A["Chụp ngữ cảnh hồ sơ, lượt và chỉ định giả lập"] --> B["Kiểm tra thành phần theo danh mục có phiên bản"]
    B --> C{"Đủ thành phần?"}
    C -- Chưa đủ --> D["Ghi rõ thành phần thiếu hoặc sai tham chiếu"]
    D --> A
    C -- Đủ --> E["Đối chiếu bằng chứng nguồn được cung cấp trong mô phỏng"]
    E --> F{"Đúng nguồn, phạm vi và phiên bản?"}
    F -- Thiếu dữ liệu --> G["Giữ chưa xác định"]
    F -- Khác hoặc xung đột --> H["Đánh dấu không dùng cho ngữ cảnh hiện tại"]
    F -- Khớp --> I["Ghi nhận xác minh ngữ cảnh tại cơ sở"]
    I --> J["Hiển thị tham chiếu quyết định và giới hạn nguyên bản theo quyền"]
    I --> K{"Ngữ cảnh có thay đổi?"}
    K -- Có --> H
    K -- Không --> J
```

Bước “đối chiếu bằng chứng nguồn” chỉ đọc fixture của bài tập, không gửi yêu cầu tới tổ chức hay hệ thống thực tế. Trong phạm vi thiết kế này không có thao tác nộp hồ sơ bảo hiểm.

### 7.1. Điểm ghi nhận cần tách riêng

1. **Tạo bản chụp:** khóa các tham chiếu và phiên bản làm đầu vào cho một lần kiểm tra.
2. **Kiểm tra thành phần:** lưu kết quả riêng cho từng thành phần, không chỉ lưu kết luận tổng.
3. **Ghi nhận bằng chứng:** lưu nguồn, phiên bản, mã quyết định và giới hạn như dữ liệu đầu vào bất biến.
4. **Đối chiếu phạm vi:** so tham chiếu của bằng chứng với bản chụp; mọi khác biệt có lý do cụ thể.
5. **Ghi nhận xác minh:** liên kết kết quả tại cơ sở với cả bản chụp và bằng chứng nguồn.
6. **Theo dõi thay đổi:** đánh dấu bản xác minh cũ là không phù hợp ngữ cảnh mới khi đối tượng hoặc phiên bản liên quan thay đổi.

### 7.2. Trạng thái tổng hợp của xác minh tại cơ sở

| Trạng thái | Điều đã biết | Hành động trong mô phỏng |
|---|---|---|
| `DRAFT` | Có ngữ cảnh nhưng chưa kiểm tra | Hoàn thiện bản chụp và thành phần |
| `NEEDS_COMPONENTS` | Có thành phần thiếu hoặc sai tham chiếu | Ghi đúng thành phần cần bổ sung, giữ lịch sử |
| `AWAITING_EVIDENCE` | Đủ thành phần, chưa có bằng chứng nguồn | Chờ fixture được cung cấp, không đoán kết quả |
| `CONTEXT_VERIFIED` | Đủ thành phần và bằng chứng khớp bản chụp | Cho phép xem dấu vết và nội dung nguyên bản theo quyền |
| `RECHECK_REQUIRED` | Một tham chiếu hoặc phiên bản liên quan đã thay đổi | Tạo lần kiểm tra mới, không mở rộng bản cũ |
| `CONFLICT_REVIEW` | Có các bằng chứng xung đột mà chưa có quan hệ thay thế rõ | Giữ cả hai, chặn việc chọn tùy ý |

Các trạng thái này thuộc **quy trình kiểm tra hồ sơ của cơ sở**. Chúng không thay thế các mã quyết định của nguồn. Không ánh xạ `CONTEXT_VERIFIED` sang một trạng thái “được bảo hiểm trả” trong giao diện hoặc báo cáo.

## 8. Ví dụ hoàn chỉnh: xác minh và kiểm tra lại sau đổi phiên bản

### 8.1. Dữ kiện độc lập của ca mô phỏng

Cơ sở `FAC-SIM-A` có hồ sơ `PAT-SIM-201`, lịch hẹn `APT-SIM-410`, lượt `ENC-SIM-510` và chỉ định `ORD-SIM-610/v1` cho dịch vụ giả lập `DV-SIM-A` thuộc `CAT-SIM-04/v1`. Bên chi trả được tham chiếu là `PAY-SIM-A`.

Bộ thành phần đang áp dụng là `DOCSET-SIM-A/v1`. Bộ dữ liệu nguồn quy định `AUTH-SIM-A` cung cấp bằng chứng `EVD-SIM-901/v1`, mã quyết định `DEC-SIM-701` và giới hạn `LIM-SIM-201/v1`. Bài không giải thích nội dung kinh tế của các mã này. Không có số tiền, tỷ lệ, hạn mức còn lại hoặc giao dịch trong ca.

### 8.2. Diễn tiến và kết quả cần lưu

| Mốc giả lập | Sự kiện | Cách ghi nhận đúng |
|---|---|---|
| `T01` | Có `CMP-IDLINK`, `CMP-ENCOUNTER`; thiếu `CMP-SCOPE` | `completeness = INCOMPLETE`; ghi thiếu `CMP-SCOPE`, không đưa ra kết luận quyền lợi |
| `T02` | Bổ sung `CMP-SCOPE` đúng ngữ cảnh | Tạo `BND-SIM-031/v2`; giữ `v1`; kiểm tra theo cùng danh mục `DOCSET-SIM-A/v1` |
| `T03` | Bộ mô phỏng cung cấp `EVD-SIM-901/v1` khớp `SNAP-SIM-031/v1` | Ghi `scopeCheck = MATCH`, `facilityState = CONTEXT_VERIFIED`, giữ nguyên mã quyết định và giới hạn |
| `T04` | Chỉ định được thay thành `ORD-SIM-610/v2` | Tạo bản chụp mới; bản xác minh cũ giữ nguyên cho lịch sử nhưng không dùng cho `v2`; chuyển ngữ cảnh hiện tại sang `RECHECK_REQUIRED` |
| `T05` | Fixture bổ sung `EVD-SIM-902/v1`, nêu rõ thay `EVD-SIM-901/v1` và tham chiếu `ORD-SIM-610/v2` | Lưu quan hệ thay thế; kiểm tra thành phần và phạm vi của bản chụp mới trước khi ghi xác minh mới |

### 8.3. Tiêu chí chấp nhận

- Tại `T01`, giao diện chỉ ra đúng thành phần thiếu, không hiển thị một kết luận về quyền lợi.
- Tại `T03`, xem được chính xác bộ thành phần, bản chụp, bằng chứng, nguồn và các phiên bản đã tạo nên lần xác minh.
- Tại `T04`, truy vấn ngữ cảnh `ORD-SIM-610/v2` không trả bản xác minh cũ như bằng chứng hiện hành của `v2`.
- Tại `T05`, lịch sử vẫn có `EVD-SIM-901/v1`. Bằng chứng mới không bị trộn trường với bằng chứng cũ.
- Không mốc nào tạo ra phần viện phí do người bệnh, bên chi trả hoặc cơ sở chịu. Trách nhiệm tài chính chưa được xác định bởi quy trình này; nếu màn hình có trường đó, phải ghi rõ chưa xác định thay vì tự lấy một giá trị từ trạng thái hồ sơ.

### 8.4. Các nhánh ngoại lệ phải kiểm thử

**Lịch hẹn trùng:** Một lịch hẹn mới `APT-SIM-411` có cùng người và cùng khung giờ mô phỏng. Không gắn bằng chứng của `ENC-SIM-510` cho một lượt khác chỉ vì lịch hẹn giống nhau. Cần giải quyết liên kết lịch hẹn và lượt; phạm vi xác nhận vẫn dựa trên lượt và chỉ định được nêu rõ.

**Hồ sơ người bệnh trùng:** Phát hiện `PAT-SIM-202` có khả năng trùng `PAT-SIM-201`. Chỉ ghi nhận nghi vấn, không tự gộp. Nếu quy trình mô phỏng riêng đã có phê duyệt gộp của người có quyền, lưu phiên bản ánh xạ và quan hệ định danh cũ/mới; tạo lại kiểm tra phạm vi khi cần. Không sửa lịch sử bằng chứng thành định danh mới như thể nguồn đã phát hành như vậy.

**Chỉ định hủy:** Nếu `ORD-SIM-610/v2` bị hủy, giữ bằng chứng và đánh dấu không dùng cho chỉ định đang hoạt động. Nhánh nghiệp vụ hủy một dịch vụ đã được ghi nhận thu tiền trong hệ thống khác chỉ được tham chiếu bằng mã sự kiện giả lập. Bài này không thực hiện hoàn tiền, đối trừ hay suy ra phần từng bên chịu từ bằng chứng xác nhận.

**Điều chỉnh kết quả:** Nếu bộ thành phần của một ca khác có tham chiếu `RES-SIM-710/v1` và xuất hiện `v2`, chỉ kiểm tra phiên bản tham chiếu. Không đọc hoặc diễn giải nội dung chuyên môn. Giữ đường nối `v2` thay thế `v1`, nhận diện bộ hồ sơ nào còn trỏ `v1` và đánh dấu cần kiểm tra lại khi tham chiếu đó thuộc phạm vi xác nhận.

**Hai phản hồi mâu thuẫn:** Hai bản có cùng phạm vi nhưng không có quan hệ thay thế rõ không được giải quyết bằng cách chọn bản có thời điểm nhận muộn hơn. Ghi `CONFLICT_REVIEW`; người vận hành chỉ được tiếp tục khi bộ mô phỏng cung cấp dữ liệu làm rõ nguồn và quan hệ phiên bản.

### 8.5. Sản phẩm bàn giao đầu-cuối

Để kết thúc nhánh chính tại `T05`, fixture của ca cung cấp thêm các dữ kiện **giả lập đã có sẵn**, không phải kết quả do nhân viên suy ra: `EVD-SIM-902/v1` do `AUTH-SIM-A` phát hành, thay `EVD-SIM-901/v1`, gắn `SNAP-SIM-031/v2`, giữ mã quyết định `DEC-SIM-702` và giới hạn `LIM-SIM-202/v1`. Hai tham chiếu cuối chỉ là dữ liệu nguồn không diễn giải. Bản chụp mới giữ nguyên hồ sơ, lượt, cơ sở, bên chi trả và dịch vụ ở mục 8.1, chỉ thay tham chiếu chỉ định thành `ORD-SIM-610/v2`.

Người kiểm tra `USR-SIM-CHECK-01` được mô hình cấp quyền kiểm tra ngữ cảnh và xem tham chiếu. Tại `T05`, cả ba thành phần `CMP-IDLINK`, `CMP-ENCOUNTER`, `CMP-SCOPE` trong `BND-SIM-031/v3` đều là `PRESENT` theo `DOCSET-SIM-A/v1` và khớp bản chụp mới. Đầu ra lưu được là bản ghi sau; đây là mô hình nội bộ của bài, **không phải tài nguyên FHIR hay thông điệp gửi ra ngoài**:

```json
{
  "verificationId": "VER-SIM-082",
  "bundleReference": "BND-SIM-031/v3",
  "checkReference": "CK-SIM-032",
  "documentSetReference": "DOCSET-SIM-A/v1",
  "snapshotReference": "SNAP-SIM-031/v2",
  "patientReference": "PAT-SIM-201",
  "identityMappingReference": "IDMAP-SIM-01/v1",
  "encounterReference": "ENC-SIM-510",
  "orderReference": "ORD-SIM-610/v2",
  "facilityReference": "FAC-SIM-A",
  "payerReference": "PAY-SIM-A",
  "serviceReference": "DV-SIM-A",
  "catalogReference": "CAT-SIM-04/v1",
  "completeness": "COMPLETE",
  "evidenceReference": "EVD-SIM-902/v1",
  "sourceReference": "AUTH-SIM-A",
  "supersedesEvidenceReference": "EVD-SIM-901/v1",
  "decisionReference": "DEC-SIM-702",
  "limitReference": "LIM-SIM-202/v1",
  "scopeCheck": "MATCH",
  "versionCheck": "CURRENT_FOR_SNAPSHOT",
  "facilityState": "CONTEXT_VERIFIED",
  "useMode": "EVIDENCE_DISPLAY_ONLY",
  "paymentResponsibility": "NOT_DETERMINED_BY_THIS_RECORD",
  "checkedBy": "USR-SIM-CHECK-01",
  "eventMarker": "T05",
  "auditReference": "AUD-SIM-082"
}
```

`CK-SIM-032` lưu ba kết quả thành phần và tham chiếu bản chụp, không chỉ lưu cờ tổng hợp. `AUD-SIM-082` liên kết tác nhân, mốc `T05`, hành động tạo `VER-SIM-082` và lý do kiểm tra lại do đổi phiên bản chỉ định. `VER-SIM-081` vẫn truy xuất được trong lịch sử của `SNAP-SIM-031/v1`; bản ghi mới không ghi đè bản đó. Màn hình hiện tại hiển thị “Đã xác minh ngữ cảnh SNAP-SIM-031/v2; chỉ xem bằng chứng nguồn theo quyền”, không hiển thị “bên chi trả đã nhận chịu phí”.

| Kiểm thử chấp nhận | Given (dữ kiện) | When (thao tác trong mô phỏng) | Then (kết quả phải quan sát được) |
|---|---|---|---|
| `AC-01` Thiếu thành phần | Ca ở `T01`, thiếu `CMP-SCOPE` | Ghi nhận kết quả kiểm tra | `INCOMPLETE`, nêu đúng mã thiếu và danh mục; không tạo xác minh ngữ cảnh đạt |
| `AC-02` Bằng chứng khớp | Ca ở `T03`, bản chụp `v1`, ba thành phần đủ và bằng chứng `901/v1` khớp | Lưu xác minh | Tạo `VER-SIM-081`; quyết định `DEC-SIM-701` và giới hạn `LIM-SIM-201/v1` giữ nguyên |
| `AC-03` Thay chỉ định | Đã có `VER-SIM-081` cho chỉ định `v1` | Chuyển ngữ cảnh sang chỉ định `v2` tại `T04` | Hiện `RECHECK_REQUIRED`; không trả `VER-SIM-081` như xác minh hiện hành của `v2` |
| `AC-04` Hoàn tất kiểm tra lại | Đủ dữ kiện bổ sung tại `T05` như trên | Người được cấp quyền lưu lần kiểm tra mới | Tạo đúng `VER-SIM-082`, nối được `CK-SIM-032` và `AUD-SIM-082`; lịch sử cũ còn nguyên |
| `AC-05` Thu hồi quyền đọc | Có lịch sử xác minh nhưng quyền xem nội dung bằng chứng đã bị thu hồi | Mở liên kết từ màn hình hoặc lịch sử | Từ chối nội dung bị hạn chế theo quyền hiện tại; ghi nhận sự kiện truy cập, không dùng nhật ký làm đường vòng |

Bốn điểm phân tích thiết kế quyết định tính đúng của sản phẩm:

1. **Tách độ đầy đủ khỏi phạm vi:** Danh mục đủ chỉ chứng minh đã có thành phần cần kiểm tra. So khớp riêng giúp phát hiện bằng chứng của lượt khác dù số lượng thành phần giống nhau; `AC-01` và `AC-02` kiểm tra hai điều kiện khác nhau.
2. **Đóng băng ngữ cảnh, thêm bản mới thay vì sửa bản cũ:** Cặp `snapshotReference` và `evidenceReference` tái dựng được căn cứ của mỗi lần xác minh. Đây là lý do `AC-03` không thể dùng lại bản `081` cho chỉ định `v2` và `AC-04` phải có bản `082` riêng.
3. **Tách dữ liệu nguồn khỏi hành động nội bộ:** `DEC-SIM-702` và `LIM-SIM-202/v1` được chép nguyên từ fixture; cơ sở chỉ ghi `scopeCheck`, người kiểm tra và lịch sử. Cách tách này ngăn trạng thái đạt của cơ sở vô tình trở thành quyết định quyền lợi hoặc phân bổ viện phí.
4. **Kiểm tra quyền tại lần đọc hiện tại:** Có quyền xem lần xác minh không tự cấp quyền mở mọi thành phần. `AC-05` buộc kiểm tra cả đường đi từ lịch sử để tránh lộ nội dung qua liên kết cũ.

Nếu tại `T05` thiếu mã lượt trong bằng chứng, kết quả phải là `INDETERMINATE` và không được tạo bản xác minh đạt như trên. Nếu nguồn chưa nêu quan hệ thay thế, giữ hai bản và đi nhánh `CONFLICT_REVIEW` khi có xung đột; không nối `supersedesEvidenceReference` chỉ vì bản `902` có số lớn hơn.

## 9. Quyền truy cập và trách nhiệm

| Vai trò mô phỏng | Được thao tác | Giới hạn |
|---|---|---|
| Nhân viên tiếp nhận | Xem trạng thái thành phần, mã hồ sơ/lượt/chỉ định theo phạm vi công việc; ghi nhận thành phần đã có | Không sửa nội dung quyết định nguồn hoặc xem dữ liệu chuyên môn không cần thiết |
| Nhân viên kiểm tra bằng chứng | Kiểm tra nguồn, tham chiếu, phiên bản; ghi nhận kết quả tại cơ sở | Không tự tạo quyết định thay bên chi trả |
| Người giám sát | Xem lịch sử, xử lý sai liên kết bằng bản ghi điều chỉnh có lý do | Không xóa bản phản hồi cũ hoặc hợp thức hóa phạm vi thiếu dữ liệu |
| Nhân viên theo dõi viện phí | Xem trạng thái bằng chứng và tham chiếu được phép | Không dùng `COMPLETE` hoặc `CONTEXT_VERIFIED` làm căn cứ tự phân bổ nghĩa vụ tiền |
| Người kiểm tra dấu vết | Đọc chuỗi sự kiện và quan hệ phiên bản trong phạm vi được cấp | Không chỉnh sửa hồ sơ nguồn |

Quyền truy cập bản phản hồi không đồng nghĩa quyền đọc mọi tệp được liên kết. Danh sách kết quả nên chỉ hiển thị mã, trạng thái và lý do tác nghiệp cần thiết. Mỗi lần xem chi tiết hoặc thay đổi kết quả kiểm tra đều cần tác nhân và mốc sự kiện.

Khi quyền xem một thành phần bị thu hồi, giao diện phải tôn trọng quyền hiện tại. Bản ghi dấu vết vẫn giữ tham chiếu theo chính sách mô phỏng nhưng không được dùng làm đường vòng để mở nội dung đã bị hạn chế.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Một cờ `isApproved` cho toàn hồ sơ | Không phân biệt đầy đủ thành phần và quyết định nguồn | Tách trục đầy đủ, nguồn, phạm vi và quyết định |
| Tự đặt `MATCH` khi không có mã lượt | Bằng chứng trôi sang lượt khác của cùng người | Trường bắt buộc thiếu phải thành `INDETERMINATE` |
| Cho phép nhân viên sửa mã quyết định nguồn | Không còn phân biệt nguồn phát hành với ghi chú nội bộ | Bất biến hóa phần nguồn; ghi chú nằm trong bản ghi riêng |
| Dùng thời điểm nhận làm quan hệ thay thế | Phản hồi đến chậm có thể bị coi là mới hơn | Dựa vào phiên bản và liên kết thay thế được cung cấp; nếu chưa rõ thì giữ xung đột |
| Đổi danh mục nhưng giữ kết luận đủ cũ | Không biết đủ theo bộ yêu cầu nào | Gắn mọi lần kiểm tra với phiên bản danh mục |
| Dùng bản xác minh của chỉ định v1 cho v2 | Mở rộng phạm vi mà không có bằng chứng | Kiểm tra lại trên bản chụp mới |
| Gộp hồ sơ và sửa mã trên bằng chứng cũ | Mất nguồn gốc của bằng chứng | Giữ định danh gốc, thêm phiên bản ánh xạ sau phê duyệt |
| Thông báo “bên chi trả sẽ chịu phí” khi hồ sơ đủ | Tạo cam kết chưa có nguồn | Chỉ thông báo độ đầy đủ và trạng thái bằng chứng; chưa xác định trách nhiệm tiền |

## Bài thực hành

Các bài độc lập nhau, dùng fixture riêng và không cộng dồn với ca mục 8. Trình tự đi từ phân loại kết quả, xử lý phản hồi xung đột, quản lý phiên bản đến thiết kế đầu ra cùng quyền truy cập.

### Bài tập 1: Kết luận đúng cấp

Bộ hồ sơ `BND-SIM-X/v1` đủ mọi thành phần theo `DOCSET-SIM-X/v1`. Bằng chứng nguồn có mã lượt `ENC-SIM-X1`, trong khi màn hình hiện tại là `ENC-SIM-X2`. Các trường khác đều giống nhau.

1. Ghi kết quả độ đầy đủ và kết quả đối chiếu phạm vi.
2. Viết một câu thông báo ngắn cho nhân viên, không kết luận quyền lợi.
3. Nêu dữ liệu nào phải giữ lại để xem lại lần kiểm tra này.

### Bài tập 2: Bản phản hồi đến sau

Fixture cung cấp hai bản `EVD-SIM-Y/v1` và `EVD-SIM-Z/v1` cho cùng chỉ định. Hai bản tham chiếu hai mã quyết định khác nhau. Bản Z được nhận sau nhưng không có trường thay thế và không có thông tin xác định quan hệ giữa hai bản.

1. Có được chọn bản Z làm bản hiện hành chỉ vì được nhận sau không?
2. Chọn trạng thái xác minh tại cơ sở phù hợp.
3. Nêu dữ liệu còn thiếu để giải quyết xung đột trong mô hình.

### Bài tập 3: Thay phiên bản thành phần

Bộ hồ sơ giả lập đang tham chiếu kết quả `RES-SIM-Q/v1`. Danh mục thành phần của ca này yêu cầu tham chiếu kết quả. Xuất hiện `RES-SIM-Q/v2` có quan hệ thay thế rõ, nhưng chưa có bằng chứng nguồn nào tham chiếu bản chụp mới.

1. Mô tả cách giữ hai phiên bản kết quả mà không đọc nội dung chuyên môn.
2. Nêu điều kiện khiến bản xác minh cũ không được trình bày là xác minh của bản chụp mới.
3. Có được tự chuyển quyết định nguồn cũ sang `v2` không? Giải thích bằng nguyên tắc phạm vi.

### Bài tập 4: Thiết kế kiểm tra và màn hình theo quyền

Fixture `FIX-SIM-W/v1` quy định `DOCSET-SIM-W/v1` yêu cầu `CMP-IDLINK`, `CMP-ENCOUNTER`, `CMP-SCOPE`; cả ba là `PRESENT` và khớp `SNAP-SIM-W/v1`. Bản chụp có `PAT-SIM-W`, ánh xạ `IDMAP-SIM-W/v1`, lượt `ENC-SIM-W`, chỉ định `ORD-SIM-W/v1`, cơ sở `FAC-SIM-W`, bên chi trả `PAY-SIM-W`, dịch vụ `DV-SIM-W` thuộc `CAT-SIM-W/v1`. Bằng chứng `EVD-SIM-W/v1` từ nguồn đã cấu hình `AUTH-SIM-W` khớp toàn bộ phạm vi và bản chụp; mã quyết định `DEC-SIM-W` và giới hạn `LIM-SIM-W/v1` chỉ được giữ nguyên. Không có bằng chứng khác, thay đổi ngữ cảnh hay dữ liệu tiền.

Người kiểm tra `USR-SIM-W1` được ghi nhận xác minh. Người xem `USR-SIM-W2` chỉ được xem mã tham chiếu, trạng thái và lý do tác nghiệp, không được mở nội dung bằng chứng; quyền đó đã được cấu hình rõ trong fixture.

1. Viết đầu ra tóm tắt của một lần xác minh cho `W1`, đủ truy về danh mục, bản chụp, bằng chứng, nguồn, quyết định, giới hạn và người kiểm tra.
2. Viết hai tiêu chí Given–When–Then: `W2` xem danh sách và `W2` mở nội dung qua liên kết lịch sử. Nêu sự kiện cần lưu dấu vết.
3. Viết thông báo về trách nhiệm viện phí của người bệnh, bên chi trả và cơ sở mà mô hình này được phép hiển thị.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở sau khi tự làm</summary>

- **Bài 1:** Độ đầy đủ là `COMPLETE` theo đúng danh mục đã nêu, phạm vi là `MISMATCH` vì khác lượt. Thông báo có thể là “Bộ thành phần đã đủ; bằng chứng đang tham chiếu ENC-SIM-X1, không khớp lượt ENC-SIM-X2”. Giữ bản chụp, phiên bản danh mục, kết quả từng thành phần, bằng chứng, khác biệt, tác nhân và mốc kiểm tra.
- **Bài 2:** Không được chọn theo thứ tự nhận. Dùng `CONFLICT_REVIEW`, giữ cả hai bản. Cần dữ liệu từ nguồn mô phỏng làm rõ phiên bản, quan hệ thay thế hoặc phạm vi riêng của từng bản; nhân viên không tự diễn giải mã quyết định.
- **Bài 3:** Giữ tham chiếu `v1`, tạo tham chiếu `v2` với đường nối thay thế, không sửa tại chỗ. Bản chụp mới khác phiên bản thành phần thuộc phạm vi kiểm tra nên cần lần kiểm tra mới. Quyết định cũ vẫn gắn bản chụp cũ; không tự chuyển sang `v2` khi chưa có bằng chứng cho ngữ cảnh mới.
- **Bài 4:** Đầu ra tóm tắt: `completeness=COMPLETE`, `scopeCheck=MATCH`, `versionCheck=CURRENT_FOR_SNAPSHOT`, `facilityState=CONTEXT_VERIFIED`; liên kết `DOCSET-SIM-W/v1`, `SNAP-SIM-W/v1`, `EVD-SIM-W/v1`, `AUTH-SIM-W`, giữ nguyên `DEC-SIM-W`, `LIM-SIM-W/v1`, ghi `checkedBy=USR-SIM-W1` cùng mã lần kiểm tra, mốc sự kiện và mã nhật ký mới. Cho phép ghi nhận vì các thành phần đủ, bằng chứng từ nguồn cấu hình và mọi tham chiếu khớp; không phải vì mã quyết định mang nghĩa được duyệt. **Tiêu chí 1:** Given `W2` có quyền xem danh sách, When mở danh sách, Then chỉ thấy mã, trạng thái và lý do được cấp; lưu tác nhân, đối tượng, hành động xem, mốc và kết quả. **Tiêu chí 2:** Given `W2` không có quyền nội dung, When mở liên kết bằng chứng từ lịch sử, Then từ chối nội dung và lưu sự kiện truy cập bị từ chối; quyền xem danh sách không lan sang tệp. Thông báo: “Quy trình này chưa xác định phần viện phí của người bệnh, bên chi trả hoặc cơ sở”; không ghi số 0 cho bất kỳ bên nào vì chưa xác định khác với không có nghĩa vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `COMPLETE` không đủ để chọn `CONTEXT_VERIFIED`?
2. Lịch hẹn và lượt khám khác nhau thế nào khi đối chiếu phạm vi bằng chứng?
3. Một trường cơ sở bị bỏ trống trong bằng chứng có được hiểu là áp dụng cho mọi cơ sở không? Vì sao?
4. Vì sao nhật ký thời điểm nhận hai phản hồi không tự chứng minh quan hệ thay thế?
5. `CURRENT_FOR_SNAPSHOT` bảo đảm điều gì và không bảo đảm điều gì khi chỉ định đổi phiên bản?
6. Vì sao quyền xem trạng thái kiểm tra không đồng nghĩa quyền mở nội dung bằng chứng hoặc tự ghi nghĩa vụ tiền?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `COMPLETE` chỉ nói các thành phần đã đủ theo danh mục có phiên bản. Còn phải kiểm tra nguồn, tính toàn vẹn, phạm vi và phiên bản bằng chứng; đủ thành phần nhưng sai lượt vẫn không đạt xác minh ngữ cảnh.
2. Lịch hẹn mô tả kế hoạch trước tiếp nhận, lượt khám là lần tiếp nhận cụ thể. Hai lịch giống nhau không chứng minh chung một lượt nên không dùng mã lịch hẹn thay khóa lượt của bằng chứng.
3. Không. Thiếu dữ liệu không phải phạm vi bao trùm; khi không có ngữ nghĩa rõ từ fixture, kết quả đối chiếu là `INDETERMINATE` để không mở rộng bằng chứng vượt dữ kiện nguồn.
4. Thứ tự nhận có thể khác thứ tự phát hành, và hai bản có thể có phạm vi khác nhau. Cần phiên bản cùng quan hệ thay thế do nguồn mô phỏng cung cấp; bản mâu thuẫn chưa rõ quan hệ phải được giữ để rà soát.
5. Nó chỉ ghi nhận bằng chứng khớp bản chụp đã nêu tại lần kiểm tra. Nó không áp dụng tự động cho bản chụp mới hoặc chỉ định phiên bản mới, cũng không xác định quyền lợi hay trách nhiệm thanh toán.
6. Mỗi quyền có đối tượng và hành động riêng. Người xem trạng thái có thể không được đọc tệp liên kết; người kiểm tra phạm vi không có thẩm quyền thay quyết định nguồn hoặc phân bổ viện phí, nên cả giao diện lẫn đường truy cập lịch sử phải giữ ranh giới đó.

</details>

## Checklist trước khi xuất bản

- [ ] Tách rõ bốn trục: độ đầy đủ, nguồn bằng chứng, phạm vi đối chiếu và quyết định nguồn; không còn cờ duyệt chung che mất lý do.
- [ ] Mỗi lần kiểm tra lưu phiên bản danh mục thành phần, bản chụp và kết quả của từng thành phần; tái dựng được kết luận tổng.
- [ ] Phân biệt hồ sơ, lịch hẹn, lượt, chỉ định và kết quả bằng tham chiếu riêng, không tái sử dụng bằng chứng chỉ do cùng người hoặc cùng khung hẹn.
- [ ] Khóa phạm vi có hồ sơ và ánh xạ định danh, lượt, chỉ định, cơ sở, bên chi trả, dịch vụ/danh mục và phiên bản bản chụp; trường thiếu không mặc định là mọi đối tượng.
- [ ] Quyết định và giới hạn chỉ giữ nguyên dữ liệu được fixture cấp; chưa có dữ liệu thì không tự điền hoặc tính thêm điều khoản, số tiền, tỷ lệ hay thời hạn.
- [ ] Kiểm thử chỉ định đổi phiên bản: bản xác minh cũ còn trong lịch sử nhưng không được trả như xác minh hiện hành của phiên bản mới.
- [ ] Hai phản hồi mâu thuẫn chưa rõ thay thế dẫn tới `CONFLICT_REVIEW`, không chọn bản đến sau hoặc ghép trường từ hai bản.
- [ ] Nhánh nghi trùng hồ sơ không tự gộp; chỉ dùng ánh xạ sau phê duyệt mô phỏng và giữ định danh nguồn của bằng chứng cũ.
- [ ] Nhánh hủy dịch vụ và điều chỉnh kết quả chỉ kiểm tra trạng thái/tham chiếu liên quan; không hoàn tiền hoặc diễn giải kết quả chuyên môn trong quy trình này.
- [ ] Kiểm thử quyền xem ở cả danh sách, liên kết nội dung và lịch sử; truy cập bị từ chối có tác nhân, đối tượng, hành động, mốc và kết quả.
- [ ] Màn hình ghi rõ trách nhiệm tiền của người bệnh, bên chi trả và cơ sở chưa được xác định bởi bản xác minh; không thay bằng số 0 hoặc lời cam kết chịu phí.
- [ ] Mọi ví dụ chỉ dùng định danh giả lập; đầu ra liên kết được bằng chứng, bản chụp, tác nhân và dấu vết mà không gửi hồ sơ hay thực hiện thanh toán thật.

## Kết luận

Một cơ sở kiểm soát tốt việc xác nhận với bên chi trả phải trả lời được: bộ hồ sơ đủ theo danh mục nào, bằng chứng đến từ nguồn nào, phạm vi gồm đối tượng và phiên bản nào, và nội dung nào chỉ được giữ nguyên từ quyết định nguồn. Tách các câu hỏi này giúp nhân viên xử lý hồ sơ thiếu, sai lượt, thay phiên bản và phản hồi xung đột mà không tạo ra một cam kết quyền lợi hoặc trách nhiệm thanh toán chưa có căn cứ.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả HL7 FHIR R4, dùng để tra cứu cách biểu diễn thông tin và dấu vết, không phải điều khoản bảo hiểm hay căn cứ xác định quyền lợi thực tế. Trạng thái, mã và bộ quy tắc trong bài là thiết kế mô phỏng nội bộ, không phải bộ mã hoặc hồ sơ triển khai FHIR đã được kiểm chứng tuân thủ.

1. [HL7 FHIR R4: CoverageEligibilityResponse, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): Tra cứu ranh giới của phản hồi thông tin từ bên chi trả và phân biệt với các loại tài nguyên khác; không suy quyết định tài chính từ trạng thái kiểm tra thành phần của cơ sở.
2. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html): Tra cứu siêu dữ liệu tài liệu, định danh theo phiên bản và quan hệ `relatesTo`/`replaces`; hỗ trợ phân biệt tài liệu nguồn với bản tham chiếu và giữ quan hệ thay thế.
3. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu việc ghi nguồn gốc, tác nhân, hoạt động và tham chiếu tới phiên bản đối tượng; hỗ trợ dựng lại căn cứ của từng lần xác minh.
4. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu dấu vết sự kiện và ranh giới với Provenance; tham khảo ghi nhận hành động truy cập, đối tượng, tác nhân, mốc sự kiện và kết quả theo quyền.
