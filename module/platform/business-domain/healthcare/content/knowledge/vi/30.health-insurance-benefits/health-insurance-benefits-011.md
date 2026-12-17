# Xử lý chưa xác minh được quyền lợi mà người bệnh vẫn tiếp tục sử dụng dịch vụ

> **Trọng tâm:** “Chưa xác minh” không có nghĩa là “bị từ chối”, “được chấp nhận” hay “người bệnh đang nợ”. Hệ thống phải giữ được trạng thái chưa biết thay vì điền một kết luận thuận tiện. **Nguyên tắc cốt lõi:** chỉ cập nhật kết luận hành chính trong đúng phạm vi có căn cứ và phiên bản được phê duyệt; sự kiện tiếp tục dịch vụ là đầu vào độc lập, không do trạng thái quyền lợi hoặc phân bổ tài chính điều khiển.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân tách trạng thái xác minh quyền lợi, trạng thái sử dụng dịch vụ và trạng thái phân bổ tài chính.
- Thiết kế hồ sơ theo dõi có người phụ trách, phạm vi bằng chứng, phiên bản và hạn rà soát hành chính.
- Đối chiếu các khoản đã có căn cứ với phần còn chưa xác định mà không tự chuyển phần chênh lệch sang người bệnh.
- Xử lý phản hồi muộn, phản hồi trùng, hủy dịch vụ và thay đổi định danh mà không làm mất lịch sử.
- Kiểm chứng quyền đề xuất, quyền phê duyệt và dấu vết nguồn của từng thay đổi mà không truy cập nội dung chuyên môn không cần thiết.

## 1. Phạm vi: quản lý điều chưa biết, không điều khiển việc cung cấp dịch vụ

Trong vận hành cơ sở y tế, trạng thái xác minh quyền lợi có thể chưa hoàn tất khi hệ thống vẫn nhận sự kiện về dịch vụ đang được sử dụng. Nguyên nhân có thể là phản hồi chưa về, thiếu dữ liệu hành chính hoặc bằng chứng đang cần đối chiếu. Bài toán của BA là thiết kế cách theo dõi phần chưa rõ, giao đúng người xử lý và cập nhật kết quả có lưu vết.

**Việc người bệnh tiếp tục sử dụng dịch vụ là đầu vào độc lập của tình huống này.** Phân hệ quyền lợi chỉ đọc các sự kiện được hệ thống có thẩm quyền cung cấp; không quyết định tiếp nhận, chăm sóc, xử trí cấp cứu, thực hiện dịch vụ hoặc ra viện. Không có nhánh “đóng tiền rồi mới tiếp tục”, không sinh lệnh dừng dịch vụ khi quá hạn xác minh và không suy luận tình trạng chuyên môn từ dữ liệu tài chính.

Toàn bộ mã, số tiền và bằng chứng bên dưới đều là dữ liệu giả lập để học phân tích nghiệp vụ. Các phân bổ chỉ minh họa cách lưu quyết định hành chính đã được phê duyệt ở nguồn độc lập. Chúng không mô tả quyền lợi bảo hiểm thật, không hướng dẫn chẩn đoán, điều trị, thu tiền, tư vấn pháp lý hoặc tài chính.

## 2. Những đối tượng phải phân biệt

| Đối tượng | Vai trò trong tình huống | Không được đánh đồng với |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể và lịch sử liên kết đã được kiểm soát | Một lần sử dụng dịch vụ hoặc một thẻ bảo hiểm |
| Lịch hẹn | Dự kiến thời gian, địa điểm, nguồn lực | Bằng chứng người bệnh đã sử dụng dịch vụ |
| Lượt khám/lượt tiếp nhận | Bối cảnh vận hành liên kết nhiều hoạt động | Một lần tra cứu quyền lợi |
| Chỉ định dịch vụ | Yêu cầu dịch vụ có mã và phiên bản | Dịch vụ đã hoàn thành hoặc đã được bên chi trả chấp nhận |
| Sự kiện sử dụng dịch vụ | Dữ kiện được nguồn nghiệp vụ có thẩm quyền cung cấp | Quyết định của phân hệ quyền lợi |
| Kết quả dịch vụ | Tài liệu hoặc dữ liệu có phiên bản từ hệ thống nguồn | Bằng chứng quyền lợi tự động có hiệu lực |
| Hồ sơ xác minh quyền lợi | Đối tượng theo dõi yêu cầu, bằng chứng, phản hồi, vấn đề cần xử lý | Đơn yêu cầu thanh toán hoặc khoản phải thu |
| Bản phân bổ hành chính | Ảnh chụp các phần giá trị đã có căn cứ phân bổ và phần chưa xác định | Dòng tiền thực thu hoặc nghĩa vụ đã được xác lập ngoài đời |

Một lượt có thể có nhiều hồ sơ xác minh vì các dịch vụ, kỳ áp dụng, bên chi trả hoặc phiên bản dữ liệu khác nhau. Ngược lại, một phản hồi có thể nêu nhiều dòng, nhưng chỉ được áp dụng vào đúng phạm vi đã kiểm tra. Không dùng nhãn “đã xác minh” ở cấp hồ sơ người bệnh để bao phủ mọi dịch vụ của họ.

### Ba câu hỏi độc lập

1. **Dịch vụ đang ở đâu?** Đọc từ nguồn vận hành, không sửa tại phân hệ quyền lợi.
2. **Bằng chứng quyền lợi đã đủ để ghi nhận kết luận hành chính nào?** Theo dõi ở từng phạm vi dịch vụ và thời điểm.
3. **Giá trị đang được phân bổ thế nào?** Chỉ ghi nhận phần có căn cứ riêng; phần còn lại tiếp tục nằm ở vùng chưa xác định.

Một phản hồi tra cứu thành công về mặt kỹ thuật chỉ trả lời rằng thông điệp đã được xử lý. Nó chưa tự trả lời câu hỏi thứ hai hoặc thứ ba.

## 3. Hợp đồng trạng thái: không dùng một cột cho mọi việc

### 3.1. Trạng thái hồ sơ xác minh

Các mã dưới đây là quy ước thiết kế của bài học, không phải bộ mã bắt buộc của một hệ thống bảo hiểm.

| Trạng thái | Ý nghĩa | Công việc hành chính tiếp theo |
|---|---|---|
| `PENDING` | Đã tạo hồ sơ, chưa có phản hồi dùng được | Theo dõi yêu cầu và thời điểm kiểm tra tiếp |
| `NEEDS_INFORMATION` | Còn thiếu dữ liệu hành chính đã được chỉ rõ | Giao tác vụ bổ sung đúng trường, đúng quyền |
| `WAITING_EXTERNAL` | Đã chuyển yêu cầu đến nguồn xác minh được phép nhưng chưa có phản hồi | Theo dõi yêu cầu hiện hữu, tránh tạo bản trùng |
| `PARTIALLY_RECONCILED` | Một phần phạm vi đã được đối chiếu, phần khác còn mở | Tách rõ các dòng đã xử lý và phần chưa biết |
| `CONFLICT_REVIEW` | Bằng chứng không khớp hoặc phản hồi không cùng phạm vi | Đưa vào hàng đợi rà soát, giữ nguyên bản đã phê duyệt |
| `RECONCILED` | Phạm vi và kết luận hành chính đã được người có quyền chấp nhận, đủ căn cứ theo quy trình mô phỏng | Ghi phiên bản được áp dụng và bàn giao đối chiếu |
| `SUPERSEDED` | Hồ sơ/phiên bản được thay thế có liên kết rõ ràng | Giữ để truy vết, không sử dụng cho phân bổ mới |

`OVERDUE` nên là cờ thời hạn của tác vụ, không phải kết luận về quyền lợi. Một hồ sơ có thể đồng thời là `WAITING_EXTERNAL` và quá hạn rà soát nội bộ. Hệ thống chuyển tác vụ cho đầu mối xử lý, không đổi trạng thái dịch vụ hay mặc định bên nào phải trả.

### 3.2. Ba trục không kéo nhau tự động

```text
service_state_ref       = trạng thái chỉ đọc từ hệ thống vận hành
verification_state      = trạng thái xử lý bằng chứng quyền lợi
allocation_snapshot_ref = phiên bản phân bổ đã được ghi nhận hành chính
```

Không tạo quy tắc kiểu:

```text
verification_timeout -> patient_debt
verification_unknown -> deny_service
service_completed     -> benefits_confirmed
```

Quy tắc đúng cho bài học là:

```text
verification_timeout -> administrative_review_task
new_service_event    -> refresh_tracking_scope
new_evidence         -> validate_scope_then_review
```

Ngay cả `RECONCILED` cũng chỉ có nghĩa theo phạm vi, nguồn và phiên bản được lưu. Nó không đồng nghĩa với tiền đã về, yêu cầu thanh toán chắc chắn được duyệt hoặc toàn bộ lượt không còn nội dung phải đối chiếu.

## 4. Dữ liệu tối thiểu của hồ sơ theo dõi

| Nhóm | Dữ liệu cần có | Lý do nghiệp vụ |
|---|---|---|
| Liên kết | Mã hồ sơ theo dõi, mã người bệnh, lượt, dòng chỉ định, dịch vụ, phiên bản danh mục | Tránh áp nhầm phản hồi hoặc giá trị |
| Phạm vi thời gian | Mốc sử dụng dịch vụ được nguồn vận hành ghi nhận, mốc gửi yêu cầu, mốc phản hồi, kỳ áp dụng của bằng chứng | Không lấy ngày nhận phản hồi thay cho phạm vi áp dụng |
| Định danh hành chính | Tham chiếu thông tin bảo hiểm ở phiên bản được dùng khi tra cứu | Đối chiếu được khi thông tin về sau thay đổi |
| Yêu cầu | Mã yêu cầu, mã tương quan, nguồn nhận, lần thử và quan hệ với yêu cầu gốc | Phân biệt gửi lại kỹ thuật với hồ sơ mới |
| Bằng chứng | Nguồn, tham chiếu tài liệu, phiên bản, phạm vi, thời điểm, người ghi nhận | Truy được vì sao có kết luận |
| Công việc | Lý do chưa rõ, người/nhóm phụ trách, thời hạn rà soát nội bộ, lần kiểm tra kế tiếp | Không để hồ sơ mất chủ sở hữu |
| Giá trị theo dõi | Giá trị dịch vụ đang xét, phần đã có căn cứ phân bổ, phần chưa xác định | Đối chiếu mà không tạo khoản nợ giả |
| Kiểm soát | Người đề xuất, người phê duyệt, phiên bản trước/sau, lý do thay đổi | Giữ lịch sử, tách nhiệm vụ |

Không sao chép toàn bộ hồ sơ chuyên môn hoặc nội dung kết quả vào tác vụ quyền lợi. Chỉ lưu tham chiếu và dữ liệu hành chính cần thiết, với quyền truy cập tương ứng. Nhật ký phải tránh lộ số định danh đầy đủ khi không cần thiết.

### Mẫu bản ghi đang chờ

```json
{
  "trackingId": "BEN-DEMO-011",
  "patientRef": "PAT-DEMO-072",
  "encounterRef": "ENC-DEMO-215",
  "serviceLineRefs": ["SL-DEMO-01", "SL-DEMO-02", "SL-DEMO-03"],
  "verificationState": "WAITING_EXTERNAL",
  "requestRef": "REQ-DEMO-008",
  "evidenceRef": null,
  "allocationSnapshotRef": "ALLOC-DEMO-V1",
  "patientShareDetermination": "UNDETERMINED",
  "patientShareAmount": null,
  "ownerQueue": "BENEFIT_REVIEW_DEMO",
  "nextReviewAt": "2030-05-07T10:00:00+07:00",
  "serviceStateRef": "READ_ONLY_SOURCE_EVENT"
}
```

Mốc thời gian trên là dữ liệu giả lập. `null` nghĩa là chưa xác định, không phải 0 đồng và không phải cho phép thu một số tiền thay thế. Bản ghi này không có trường cho phép hoặc chặn sử dụng dịch vụ.

## 5. Luồng xử lý hành chính khi dịch vụ vẫn tiếp tục

```mermaid
flowchart TD
    A["Nhận sự kiện từ nguồn vận hành độc lập"] --> B["Liên kết đúng người bệnh, lượt và dòng dịch vụ"]
    B --> C["Tìm hồ sơ xác minh theo phạm vi và phiên bản"]
    C --> D{"Có bằng chứng dùng được?"}
    D -->|Chưa có| E["Ghi phần chưa xác định và giao người phụ trách"]
    E --> F["Theo dõi tác vụ và hạn rà soát hành chính"]
    F --> G["Nhận dữ liệu bổ sung hoặc phản hồi"]
    D -->|Có| H["Kiểm tra định danh, phạm vi, thời điểm, phiên bản"]
    G --> H
    H --> I{"Phù hợp và đủ căn cứ?"}
    I -->|Chưa| J["Giữ phần chưa biết hoặc chuyển rà soát xung đột"]
    J --> F
    I -->|Có| K["Người có quyền phê duyệt kết luận hành chính"]
    K --> L["Tạo phiên bản phân bổ mới và lịch sử thay đổi"]
    L --> M["Đối chiếu phạm vi và bàn giao công việc còn mở"]
```

Sơ đồ chỉ biểu diễn công việc hành chính. Nó không có cổng kiểm soát tiếp nhận, chăm sóc, cấp cứu hoặc ra viện.

### Bước 1. Nhận đúng bối cảnh đang diễn ra

Đối chiếu mã người bệnh, lượt và dòng dịch vụ. Nếu thiếu liên kết hoặc phát hiện hồ sơ có khả năng trùng, tạo tác vụ xác minh định danh. Không tự gộp hồ sơ để làm cho yêu cầu tra cứu chạy được. Việc hợp nhất, nếu có, phải do luồng riêng có người phê duyệt và có bản đồ mã cũ sang mã mới.

### Bước 2. Ghi điều chưa biết thành dữ liệu có cấu trúc

Không dùng ghi chú “chờ bảo hiểm” làm nơi duy nhất chứa thông tin. Ghi rõ thiếu gì, phạm vi nào còn mở, ai đang xử lý và bằng chứng nào đang chờ. Phân biệt “chưa có phản hồi” với “đã có phản hồi nhưng chưa đủ căn cứ áp dụng”.

### Bước 3. Cập nhật phạm vi khi nhận sự kiện mới

Sự kiện dịch vụ bổ sung, hủy, điều chỉnh số lượng hoặc sửa giá trị phải tạo phiên bản phạm vi mới. Phản hồi cho phiên bản trước không tự động bao phủ phần mới. Phân hệ theo dõi chỉ cập nhật đối chiếu dựa trên sự kiện được nguồn độc lập xác thực, không tự phát sinh việc hủy hay thêm dịch vụ.

### Bước 4. Giao và theo dõi công việc

Tác vụ có người phụ trách chính, mốc rà soát tiếp theo và đường chuyển cấp hành chính khi quá hạn. Quá hạn không được kết thúc bằng cách gắn nhãn “người bệnh tự chi trả” hoặc đóng hồ sơ cho đẹp báo cáo. Nếu đầu mối cũ vắng mặt, lưu sự kiện bàn giao thay vì xóa người phụ trách cũ.

### Bước 5. Kiểm tra phản hồi trước khi áp dụng

Kiểm tra tối thiểu: đúng người, đúng tham chiếu yêu cầu, đúng dịch vụ và phiên bản, đúng phạm vi thời gian, không trùng thông điệp đã xử lý. Phản hồi có giá trị mô tả nhưng chưa đủ để phân bổ vẫn được lưu làm bằng chứng, kèm trạng thái cần rà soát.

### Bước 6. Phê duyệt và tạo phiên bản mới

Người có quyền kiểm tra kết luận và dữ liệu đối chiếu trước khi chấp nhận. Lưu phần thay đổi, căn cứ và người thực hiện. Không ghi đè bản cũ, không sửa ngược ngày để phản hồi đến muộn trông như đã có từ đầu.

### Bước 7. Đóng đúng phạm vi, giữ phần việc còn lại

Chỉ đánh dấu hoàn tất phạm vi đã đủ điều kiện hành chính. Hồ sơ xác minh có thể hoàn tất trong khi đối chiếu thanh toán còn mở ở quy trình khác. Ngược lại, dịch vụ đã kết thúc không làm hồ sơ xác minh tự hoàn tất. Việc đóng một đối tượng theo dõi không phải quyết định ra viện hoặc kết luận tài chính đối với người bệnh.

## 6. Theo dõi phần viện phí từng bên chịu mà không biến phần chưa biết thành nợ

Trong bài học, “giá trị dịch vụ đang xét” là số liệu hành chính giả lập do nguồn tính giá cung cấp, sau các điều chỉnh đã được chấp nhận. Đây không phải đơn giá thật hoặc khoản đề nghị người bệnh thanh toán.

Đặt:

- `T`: tổng giá trị dịch vụ thuộc phạm vi phiên bản đang xét.
- `B`: phần đã có căn cứ phân bổ cho bên bảo hiểm trong mô phỏng.
- `N`: phần đã có căn cứ phân bổ cho người bệnh trong mô phỏng.
- `K`: phần đã có căn cứ phân bổ cho bên khác hoặc điều chỉnh được cơ sở phê duyệt, với các loại tách riêng ở dữ liệu chi tiết.
- `U`: phần chưa xác định được nơi phân bổ.

Đối chiếu một ảnh chụp hợp lệ:

```text
T = B + N + K + U
```

Đây là phương trình kiểm soát tính đầy đủ của ảnh chụp, không phải công thức suy ra trách nhiệm chi trả. Không được dùng `N = T - B` khi còn thành phần chưa rõ. Các cột `B`, `N`, `K` trong bảng tổng hợp chỉ cộng phần đã có căn cứ, còn trường kết luận tổng thể về phần người bệnh có thể vẫn là `UNDETERMINED`.

Ví dụ: `N = 0` trong bảng tổng hợp có nghĩa là chưa có giá trị nào được ghi nhận có căn cứ vào nhóm đó. Nó chưa chứng minh tổng phần người bệnh bằng 0. Nếu `U > 0`, giao diện phải thể hiện rõ “còn phần chưa xác định”, không trình bày tổng phần người bệnh như kết luận cuối cùng.

Nếu các phần được đề xuất vượt `T`, hoặc không cùng kỳ/phiên bản, đánh dấu xung đột để rà soát. Không ép `U` về 0, không cắt bớt số tùy tiện và không bù sai lệch sang một bên chỉ để phương trình cân bằng.

### Tách phân bổ, chứng từ và dòng tiền

- **Phân bổ:** ghi giá trị nào đang được xếp vào nhóm nào, dựa trên căn cứ nào.
- **Chứng từ:** có vòng đời và quyền phê duyệt riêng; kết quả tra cứu không tự tạo chứng từ phải thu.
- **Dòng tiền:** ghi nhận giao dịch thực tế theo nguồn độc lập. Đã nhận tiền không chứng minh quyền lợi đã xác minh; có phần phân bổ không chứng minh đã nhận tiền.
- **Điều chỉnh hoặc hoàn:** nếu nhận tham chiếu lệnh đã được phê duyệt ở quy trình khác, liên kết để đối chiếu. Bài học này không tính số cần thu, không phát lệnh thu/hoàn và không đề xuất ai phải trả trước.

Thông điệp theo dõi phù hợp trong mô phỏng là: “Thông tin quyền lợi cho các dòng SL-DEMO-01 và SL-DEMO-02 đang được đối chiếu. Phần chưa xác định chưa được dùng để kết luận trách nhiệm thanh toán.” Đây là mẫu hiển thị nội bộ hoặc mẫu đã được cơ sở phê duyệt, không phải cam kết quyền lợi.

## 7. Sản phẩm mẫu: tình huống xuyên suốt có số liệu giả lập

### 7.1. Dữ kiện ban đầu

Người bệnh giả lập `PAT-DEMO-072`, lượt `ENC-DEMO-215`, có ba dòng dịch vụ. Mã dịch vụ không mang ý nghĩa chuyên môn. Trạng thái sử dụng dịch vụ được cung cấp độc lập từ nguồn vận hành; việc tiếp tục dịch vụ không thuộc quyền quyết định của phân hệ này.

| Dòng | Giá trị giả lập | Trạng thái ở nguồn vận hành lúc nhận dữ liệu | Phạm vi xác minh |
|---|---:|---|---|
| SL-DEMO-01 | 600.000 đồng | Có sự kiện sử dụng dịch vụ | Chờ phản hồi |
| SL-DEMO-02 | 1.000.000 đồng | Có sự kiện sử dụng dịch vụ | Chờ phản hồi |
| SL-DEMO-03 | 800.000 đồng | Đang theo dõi theo nguồn vận hành | Chờ phản hồi |
| **Tổng** | **2.400.000 đồng** | Không diễn giải lại tình trạng chuyên môn | Chưa có căn cứ phân bổ |

Yêu cầu `REQ-DEMO-008` đã được ghi nhận. Hồ sơ ở `WAITING_EXTERNAL`; `patientShareAmount = null`. Chủ sở hữu tác vụ là nhóm giả lập `BENEFIT_REVIEW_DEMO`.

Ảnh chụp `ALLOC-DEMO-V1`:

```text
T = 2.400.000
B = 0; N = 0; K = 0; U = 2.400.000
Kết luận tổng thể phần người bệnh: CHƯA XÁC ĐỊNH
```

Chưa có khoản nào đủ căn cứ phân bổ. Không biến 2.400.000 đồng thành số người bệnh phải trả, cũng không ghi “bảo hiểm sẽ trả toàn bộ”.

### 7.2. Quá hạn rà soát nhưng nguồn vận hành tiếp tục có sự kiện

Hạn rà soát hành chính đến mà chưa có phản hồi. Hệ thống tạo cờ quá hạn và bàn giao tác vụ cho đầu mối dự phòng. Các sự kiện dịch vụ mới vẫn được ghi nhận từ nguồn độc lập.

Kết quả mong đợi:

- `verificationState` vẫn mô tả đúng việc đang chờ, không đổi thành từ chối.
- Không phát thông điệp chặn tiếp nhận, dừng dịch vụ, giữ ra viện hoặc yêu cầu thanh toán.
- Bản phân bổ không đổi chỉ vì đồng hồ đã qua hạn.
- Nhật ký ghi việc chuyển cấp và thời điểm rà soát tiếp, không ghi kết luận quyền lợi không có căn cứ.

### 7.3. Nhận sự kiện hủy một dòng từ nguồn độc lập

Nguồn vận hành gửi sự kiện hủy `SL-DEMO-03` đã được phê duyệt theo quy trình riêng. Nguồn tính giá gửi giá trị điều chỉnh tương ứng 800.000 đồng. Phân hệ theo dõi không quyết định việc hủy và không suy ra chỉ từ trạng thái “chưa xác minh”.

Tạo `ALLOC-DEMO-V2`, liên kết với V1 và sự kiện điều chỉnh:

```text
T = 2.400.000 - 800.000 = 1.600.000
B = 0; N = 0; K = 0; U = 1.600.000
```

V1 vẫn lưu nguyên vẹn. Phạm vi hiện hành chỉ còn SL-DEMO-01 và SL-DEMO-02. Nếu trong một ca khác dòng bị hủy đã có giao dịch tiền, tác vụ này chỉ liên kết tham chiếu giao dịch và tác vụ điều chỉnh/hoàn ở quy trình riêng; không lấy số hủy làm lệnh hoàn tự động.

### 7.4. Phản hồi muộn chỉ giải quyết một phần

Phản hồi `RESP-DEMO-014` đến cho yêu cầu gốc. Người rà soát kiểm tra phạm vi và chấp nhận bằng chứng hành chính mô phỏng cho phần phân bổ bảo hiểm 1.100.000 đồng của hai dòng còn hiệu lực. Phần 500.000 đồng còn lại chưa có căn cứ phân bổ. Phản hồi không được áp trở lại dòng đã hủy.

`ALLOC-DEMO-V3`:

```text
T = 1.600.000
B = 1.100.000; N = 0; K = 0; U = 500.000
1.600.000 = 1.100.000 + 0 + 0 + 500.000
Kết luận tổng thể phần người bệnh: CHƯA XÁC ĐỊNH
```

Hồ sơ ở `PARTIALLY_RECONCILED`. Không gọi 500.000 đồng là “phần người bệnh còn thiếu”. Đây vẫn là giá trị chưa xác định. Gửi lại cùng `RESP-DEMO-014` không cộng thêm 1.100.000 đồng lần nữa.

### 7.5. Nhận quyết định phân bổ độc lập đã được phê duyệt

Để hoàn tất bài tập, đề cung cấp một đầu vào mới: bản quyết định hành chính giả lập `DEC-DEMO-022`, đã được người có thẩm quyền ở quy trình độc lập phê duyệt. Đầu vào xác định 200.000 đồng thuộc phần người bệnh trong phạm vi mô phỏng và 300.000 đồng là điều chỉnh do cơ sở chấp nhận. Bài học không suy ra các số này từ tỷ lệ, loại thẻ, phản hồi từ chối hoặc quy tắc pháp lý nào.

Sau khi kiểm tra đúng phạm vi, hệ thống tạo `ALLOC-DEMO-V4`:

| Thành phần | Giá trị | Căn cứ mô phỏng |
|---|---:|---|
| Bảo hiểm | 1.100.000 đồng | RESP-DEMO-014 đã được rà soát, liên kết phê duyệt |
| Người bệnh | 200.000 đồng | DEC-DEMO-022, không phải số dư tự suy ra |
| Điều chỉnh cơ sở | 300.000 đồng | DEC-DEMO-022, lưu loại điều chỉnh riêng |
| Chưa xác định | 0 đồng | Đã đối chiếu đủ phạm vi hiện hành |
| **Tổng** | **1.600.000 đồng** | Khớp giá trị hiện hành của hai dòng |

Có thể chuyển phạm vi này sang `RECONCILED` sau phê duyệt hành chính. V4 chỉ là kết quả ghi nhận phân bổ trong ca học tập, không phải chỉ dẫn thu 200.000 đồng, không tạo khoản phải thu và không cho biết đã phát sinh giao dịch tiền nào.

### 7.6. Dấu vết phải tìm lại được

Người kiểm tra cần đi từ V4 về V3, V2 và V1; từ mỗi phiên bản tìm được sự kiện nguồn, bằng chứng, người phê duyệt và lý do thay đổi. Phản hồi muộn phải có cả thời điểm nhận thực tế và phạm vi áp dụng. Không xóa V1 vì nó giải thích vì sao từng có 2.400.000 đồng ở nhóm chưa xác định.

### 7.7. Các lựa chọn thiết kế và sản phẩm bàn giao

Bộ sản phẩm hoàn chỉnh của ca này gồm bản ghi đang chờ ở mục 4, chuỗi V1–V4 ở mục 7, bảng phân quyền ở mục 9 và điều kiện nghiệm thu ở mục 10. Khi bàn giao, các mã phản hồi, quyết định và sự kiện nguồn phải mở được đúng tham chiếu trong môi trường giả lập theo quyền, không chỉ nằm trong một ghi chú tự do.

| Điểm thiết kế | Vì sao lựa chọn | Cách kiểm chứng trong ca |
|---|---|---|
| Tách trạng thái xác minh khỏi nguồn dịch vụ | Quá hạn hành chính không cung cấp thông tin về quyết định vận hành của nguồn độc lập | Chạy nhánh 7.2: có tác vụ chuyển cấp nhưng không có thông điệp dừng dịch vụ, chặn tiếp nhận hoặc yêu cầu tiền |
| Lưu phần chưa rõ bằng U và kết luận tổng thể riêng | N = 0 trong phần đã có căn cứ không chứng minh tổng phần người bệnh bằng 0 | Tại V3 vẫn hiển thị U = 500.000, kết luận tổng thể UNDETERMINED và patientShareAmount = null |
| Tạo ảnh chụp bất biến theo phiên bản phạm vi | Phản hồi đến sau sự kiện hủy phải được rà soát trên phạm vi hiện hành mà không viết lại quá khứ | Tìm lại được V1, V2 và mã hủy; V3 không khôi phục SL-DEMO-03 |
| Tách căn cứ phân bổ, phê duyệt và giao dịch | Phân hệ này ghi nhận quyết định độc lập, không tự tạo trách nhiệm hoặc lệnh thanh toán | V4 liên kết DEC-DEMO-022 cho N và K, nhưng không tạo khoản phải thu hay giao dịch tiền |

Ba tiêu chí Given–When–Then cho người kiểm thử:

1. **Given** V1 đang chờ và tác vụ quá hạn; **When** nguồn vận hành gửi sự kiện mới hợp lệ; **Then** ghi nhận đúng phạm vi mới và tác vụ hành chính, không phát lệnh điều khiển dịch vụ hoặc thu tiền.
2. **Given** V2 đã loại dòng hủy; **When** RESP-DEMO-014 đến muộn rồi được gửi lại; **Then** chỉ áp một lần sau rà soát cho hai dòng còn hiệu lực, V3 giữ U = 500.000 và lịch sử nhận lại không làm tăng B.
3. **Given** V3 còn phần chưa biết; **When** nhận DEC-DEMO-022 đúng phạm vi và được kiểm tra thẩm quyền; **Then** tạo V4 khớp bảng phân bổ, giữ V3 để truy vết, không tạo chứng từ phải thu từ kết quả này.

## 8. Các nhánh ngoại lệ cần làm rõ khi phân tích

### 8.1. Phản hồi kỹ thuật thành công nhưng không có dữ liệu quyền lợi

Ghi nhận thông điệp đã nhận, giữ trạng thái chờ hoặc yêu cầu bổ sung với lý do cụ thể. Không chuyển thành `RECONCILED` chỉ vì giao thức trả về thành công. Không coi trường rỗng là quyền lợi bằng 0.

### 8.2. Phản hồi có nội dung không chấp nhận một phần yêu cầu

Lưu đúng nội dung, phạm vi và nguồn, rồi giao người có quyền rà soát. Việc một nguồn không chấp nhận một phần yêu cầu không tự xác lập phần đó thuộc trách nhiệm người bệnh. Các yếu tố phân bổ khác vẫn có thể chưa được xác định trong mô phỏng. Giữ `U` cho đến khi có căn cứ phân bổ riêng.

### 8.3. Có nhiều bên chi trả

Tạo chi tiết theo từng bên, từng phạm vi và phiên bản. Không cộng hai đề xuất cùng bao phủ một giá trị rồi coi phần âm là khoản được hoàn. Chồng lấn bằng chứng dẫn đến `CONFLICT_REVIEW`; người có quyền giải quyết trước khi tạo ảnh chụp được chấp nhận.

### 8.4. Đặt trùng lịch hoặc trùng sự kiện dịch vụ

Hai lịch hẹn không chứng minh có hai dịch vụ. Khóa chống trùng phải bám vào mã sự kiện nguồn và phiên bản dòng dịch vụ. Nếu nguồn gửi sửa đổi, áp quan hệ thay thế; nếu là sự kiện gửi lại, không tăng `T` và không mở thêm yêu cầu độc lập không cần thiết.

### 8.5. Gộp hồ sơ người bệnh trùng

Chỉ cập nhật liên kết sau khi nhận quyết định hợp nhất đã được phê duyệt từ quy trình định danh. Giữ mã được sử dụng trong yêu cầu cũ và bản đồ mã mới. Phản hồi mang mã cũ được đưa qua bước kiểm tra liên kết; không từ chối máy móc và cũng không tự áp dụng cho mọi lượt của hồ sơ sau hợp nhất.

### 8.6. Kết quả dịch vụ được điều chỉnh

Nguồn kết quả lưu phiên bản cũ và mới theo quy trình riêng. Phân hệ quyền lợi chỉ nhận biết tài liệu tham chiếu đã đổi và đánh giá lại tác động hành chính của phạm vi bằng chứng. Không đọc nội dung kết quả để đưa ra quyết định chuyên môn, tự hủy dịch vụ hoặc tự thay đổi bên chịu phí. Chỉ phiên bản bằng chứng được chấp nhận mới tham gia bản phân bổ mới.

### 8.7. Nguồn giá trị và nguồn quyền lợi cập nhật đồng thời

Không áp kết luận trên ảnh chụp đã lỗi thời. So sánh phiên bản phạm vi lúc đề xuất với phiên bản hiện hành trước khi phê duyệt. Nếu khác, giữ đề xuất cũ để truy vết và yêu cầu rà soát lại. Không ghi đè im lặng bằng người lưu sau cùng.

## 9. Phân quyền và trao đổi thông tin

| Vai trò giả lập | Có thể thực hiện | Không được mặc định cho phép |
|---|---|---|
| Nhân viên tiếp nhận | Xem trạng thái hành chính tối thiểu, ghi yêu cầu bổ sung định danh được giao | Chốt trách nhiệm chi trả, xem toàn bộ kết quả chuyên môn |
| Nhân viên xác minh quyền lợi | Đối chiếu bằng chứng trong phạm vi được giao, đề xuất kết luận | Sửa sự kiện dịch vụ, sửa giá, phát lệnh thu hoặc chặn dịch vụ |
| Người phê duyệt phân bổ | Chấp nhận hoặc trả lại đề xuất theo thẩm quyền đã cấu hình | Xóa bằng chứng cũ, mở rộng quyền truy cập tùy tiện |
| Đầu mối đối chiếu tài chính | Xem ảnh chụp và chứng từ liên quan theo nhiệm vụ | Tự chuyển `U` thành khoản người bệnh chịu |
| Bộ phận cung cấp dịch vụ | Gửi hoặc xem thông tin vận hành cần thiết theo quyền nguồn | Bị hệ thống quyền lợi điều khiển quyết định chuyên môn |
| Kiểm tra nội bộ | Đọc lịch sử, nguồn và sự kiện phê duyệt theo phạm vi | Thay đổi giao dịch hoặc kết luận đã lưu |

Tách quyền đề xuất và quyền phê duyệt theo thiết kế kiểm soát của cơ sở mô phỏng. Mọi hành vi truy cập, thay đổi liên kết, thay bằng chứng hoặc phê duyệt phải gắn người thực hiện và lý do cần thiết. Báo cáo điều phối nên dùng mã giả lập hoặc mã che bớt, không hiển thị nội dung kết quả dịch vụ nếu nhiệm vụ không cần.

Giao diện cần phân biệt ba nhãn dễ hiểu: “đang xác minh”, “đã đối chiếu một phần” và “đã đối chiếu phạm vi này”. Khi còn `U`, luôn hiển thị phạm vi chưa rõ cùng thời điểm kiểm tra tiếp theo. Không dùng màu đỏ với nhãn “nợ” để biểu diễn hồ sơ chờ xác minh.

## 10. Chỉ số vận hành và điều kiện nghiệm thu

### Chỉ số phù hợp

- Số hồ sơ đang mở theo lý do chưa rõ và người phụ trách.
- Tuổi hồ sơ, thời gian từ nhận sự kiện đến tạo tác vụ và tỷ lệ quá hạn rà soát hành chính.
- Tổng `U` của các phạm vi hiện hành, tách khỏi tổng phần đã có căn cứ phân bổ cho người bệnh.
- Tỷ lệ phản hồi trùng, sai liên kết, khác phạm vi hoặc cần xem xét phiên bản.
- Số lần hồ sơ mở lại do bằng chứng mới và tỷ lệ phiên bản truy vết đủ nguồn.

Không đo “hiệu quả” bằng cách giảm `U` bằng mọi giá hoặc chuyển nhanh số chưa rõ sang người bệnh. Không dùng chỉ số tài chính này để tự động thay đổi việc tiếp nhận, chăm sóc, cấp cứu hoặc ra viện.

### Điều kiện nghiệm thu cụ thể

| Tình huống kiểm chứng | Kết quả phải quan sát được |
|---|---|
| Quá hạn mà chưa có phản hồi | Có tác vụ chuyển cấp, trạng thái chưa biết được giữ; không có lệnh thay đổi dịch vụ hoặc thu tiền |
| Nhận phản hồi trùng | Một bằng chứng nguồn được liên kết đúng một lần cho cùng tác động; giá trị không bị cộng lặp |
| Phản hồi cho V1 sau khi dòng dịch vụ đã hủy ở V2 | Kiểm tra lại phạm vi, không phục hồi dòng hủy hoặc áp phân bổ vào dòng đó |
| Chỉ có 1.100.000 đồng đủ căn cứ trên T = 1.600.000 đồng | U = 500.000 đồng, tổng phần người bệnh vẫn chưa xác định |
| Nhận quyết định giả lập DEC-DEMO-022 | Tạo V4 có căn cứ cho 200.000 và 300.000 đồng; không sinh lệnh thu hoặc phải thu |
| Hai người cùng sửa phạm vi | Phát hiện khác phiên bản, không mất cập nhật; đề xuất lỗi thời không tự được phê duyệt |
| Gộp hồ sơ hoặc điều chỉnh kết quả | Tìm được liên kết cũ/mới và lịch sử; không tự thay kết luận chuyên môn hay trách nhiệm chi trả |
| Kiểm tra lịch sử | Truy được V4 → V1 và nguồn từng thay đổi, gồm cả mốc nhận phản hồi muộn |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Quá hạn xác minh thì gắn nhãn “bị từ chối” hoặc “người bệnh nợ” | Trộn cờ công việc với kết luận quyền lợi; hồ sơ thiếu căn cứ bị biến thành kết luận tài chính | Giữ WAITING_EXTERNAL, thêm cờ quá hạn, chủ sở hữu dự phòng và hạn rà soát; không đổi phân bổ chỉ vì hết hạn |
| Ghi patientShareAmount = 0 khi chưa biết, hoặc lấy T − B làm phần người bệnh | Nhầm số tổng hợp đã có căn cứ với kết luận tổng thể; giao diện thể hiện một con số chắc chắn giả | Dùng UNDETERMINED và null cho kết luận tổng thể; giữ phần chưa có căn cứ trong U, hiển thị rõ phạm vi chưa xác định |
| Nhận phản hồi thành công kỹ thuật là đóng cả lượt | Chỉ kiểm tra thông điệp mà bỏ qua dòng, thời gian và phiên bản; dịch vụ chưa có bằng chứng bị bao phủ nhầm | Kiểm tra phạm vi từng dòng và kết quả rà soát; chỉ đóng phần đã đủ căn cứ, giữ phần còn lại mở |
| Gửi lại cùng phản hồi thì cộng B thêm một lần | Không phân biệt nhật ký nhận thông điệp với tác động nghiệp vụ; số tổng hợp bị phóng đại | Đối chiếu nguồn, mã phản hồi và phạm vi/phiên bản tác động; lưu lần nhận lại nhưng không tạo tác động phân bổ thứ hai |
| Áp phản hồi cũ lên dòng đã hủy hoặc lên mọi lượt sau gộp hồ sơ | Dùng định danh hiện tại thay cho liên kết có lịch sử; phạm vi cũ bị mở rộng không hợp lệ | Kiểm tra bản đồ mã đã phê duyệt và phạm vi hiện hành; giữ yêu cầu gốc, không khôi phục dòng hủy, không tự phủ các lượt khác |
| Đọc nội dung kết quả để tự đổi bên chịu phí | Vượt nhu cầu hành chính và quyền truy cập; lẫn quyết định chuyên môn với theo dõi bằng chứng | Chỉ dùng tham chiếu phiên bản cần thiết; giao rà soát tác động hành chính, chờ căn cứ phân bổ độc lập được phê duyệt |
| Xóa bản cũ để báo cáo chỉ còn phiên bản cuối | Mất dấu việc đã biết tại thời điểm phản hồi muộn; không giải thích được thay đổi | Giữ V1–V4, người thực hiện, thời điểm nhận, căn cứ và quan hệ thay thế; báo cáo tổng hiện hành riêng với lịch sử |

## Bài thực hành

Bốn bài dưới đây là các ca giả lập độc lập, không cộng số liệu với nhau hoặc với sản phẩm mẫu. Không suy luận quyết định cung cấp dịch vụ, quyền lợi thật hoặc khoản phải thu từ dữ liệu bài tập.

### Bài 1. Ảnh chụp và tác vụ quá hạn

Một lượt giả lập khác, không cộng với ca ở mục 7, có giá trị phạm vi hiện hành 900.000 đồng. Bằng chứng đã được người có quyền chấp nhận chỉ hỗ trợ ghi nhận 400.000 đồng cho bên bảo hiểm. Chưa có căn cứ phân bổ cho người bệnh hoặc bên khác. Nguồn vận hành tiếp tục gửi sự kiện sử dụng dịch vụ độc lập. Tác vụ xác minh đã quá hạn rà soát nội bộ.

Hãy lập một bảng trạng thái và mô tả bốn việc:

1. Xác định `T`, `B`, `N`, `K`, `U` và giá trị của trường kết luận tổng thể phần người bệnh.
2. Chỉ rõ tác vụ nào được tạo khi quá hạn, đối tượng nào không được tự động thay đổi.
3. Mô tả xử lý nếu nhận lại cùng phản hồi bảo hiểm, rồi nhận một phản hồi khác không nêu đúng dòng dịch vụ.
4. Liệt kê bằng chứng cần có trước khi đóng phần còn mở. Không tự bịa quyết định phân bổ để cân số.

### Bài 2. Lịch hẹn trùng, phản hồi trùng và sai liên kết

**Đầu vào:** Lượt ENC-EX2 có hai lịch APT-EX2-A và APT-EX2-B trùng nhau nhưng nguồn chỉ có một dòng SL-EX2 trị giá giả lập 450.000 đồng ở phạm vi S1. Sự kiện EV-EX2-01 được giao hai lần với cùng nội dung. Chưa có bằng chứng phân bổ. RESP-EX2-01 trả về không có dữ liệu quyền lợi; RESP-EX2-02 lại tham chiếu ENC-OTHER và SL-OTHER, chưa có bản đồ liên kết được phê duyệt.

**Đầu ra:** Lập bảng năm bước nhận hai lịch, nhận hai lần sự kiện, nhận hai phản hồi; chỉ rõ T và U cuối cùng, trạng thái/cờ cần lưu, dữ liệu cần bổ sung. Giải thích vì sao không có hai dịch vụ và không được dùng RESP-EX2-02 để đóng hồ sơ.

### Bài 3. Hủy dòng đã có giao dịch và bằng chứng đến muộn

**Đầu vào:** Phạm vi S1 của ENC-EX3 có SL-EX3-A = 500.000 đồng và SL-EX3-B = 300.000 đồng; tất cả còn U. Nguồn giao dịch độc lập có TX-EX3 liên quan dòng B, nhưng đề không cung cấp quyết định điều chỉnh/hoàn. Sau đó nhận sự kiện hủy B đã được nguồn vận hành phê duyệt và điều chỉnh giá trị tương ứng 300.000 đồng, tạo phạm vi S2. Phản hồi đến muộn cho S1 nêu tổng đề xuất bảo hiểm 600.000 đồng cho cả A và B, không tách số theo dòng.

**Đầu ra:** Lập ảnh chụp trước/sau hủy; mô tả cách lưu phản hồi, tác vụ rà soát và tham chiếu TX-EX3. Nêu bằng chứng còn thiếu, ba kiểm tra nghiệm thu và những hành động không được tự phát sinh. Không tự tách 600.000 đồng sang dòng A hoặc tính lệnh hoàn.

### Bài 4. Gộp định danh, sửa kết quả và đề xuất lỗi thời

**Đầu vào:** BEN-EX4 theo dõi đúng một dòng SL-EX4, T = U = 700.000 đồng ở S1, mã người bệnh cũ PAT-EX4-OLD. Một quyết định hợp nhất đã phê duyệt xác lập mã đích PAT-EX4-NEW nhưng vẫn giữ yêu cầu gốc. Nguồn kết quả gửi thay thế tham chiếu RES-EX4-V1 bằng V2, không gửi thay đổi dịch vụ, giá trị hoặc quyết định phân bổ. S2 là phạm vi tham chiếu đã cập nhật sau hai sự kiện trên. Nhân viên xác minh đề xuất đóng hồ sơ dựa trên S1, không kèm bằng chứng phân bổ mới; họ đồng thời yêu cầu xem toàn văn kết quả và tự phê duyệt dù vai trò chỉ được đề xuất. Nguồn vận hành tiếp tục gửi sự kiện độc lập.

**Đầu ra:** Thiết kế bảng quyết định cho bốn yêu cầu: cập nhật liên kết định danh, cập nhật tham chiếu kết quả, phê duyệt đề xuất S1, xem toàn văn kết quả. Mỗi hàng cần điều kiện kiểm tra, kết quả, người xử lý và dấu vết. Chốt ảnh chụp hiện hành, công việc còn mở và ba tiêu chí nghiệm thu bảo vệ phạm vi/quyền truy cập. Không đọc nội dung kết quả để suy ra phân bổ.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.**

| Thành phần bảng trạng thái | Kết quả |
|---|---|
| Phạm vi hiện hành | T = 900.000; B = 400.000; N = 0; K = 0; U = 500.000 |
| Kết luận tổng thể phần người bệnh | UNDETERMINED; patientShareAmount = null |
| Xác minh | PARTIALLY_RECONCILED vì đã có một phần được chấp nhận, vẫn còn phần mở |
| Công việc | Cờ quá hạn; giao đầu mối rà soát/chuyển cấp và thời điểm kiểm tra tiếp |
| Nguồn dịch vụ | Chỉ đọc sự kiện độc lập, không phát lệnh thay đổi từ kết quả xác minh |

- Ảnh chụp có `T = 900.000`, `B = 400.000`, `N = 0`, `K = 0`, `U = 500.000`; kết luận tổng thể phần người bệnh là chưa xác định, số tiền kết luận tổng thể để `null`.
- Quá hạn tạo tác vụ rà soát/chuyển cấp hành chính với người nhận rõ ràng. Không đổi trạng thái dịch vụ, không tự sinh khoản phải thu và không kết luận mất quyền lợi.
- Phản hồi trùng không tạo tác động lần hai. Phản hồi không khớp dòng được lưu với lý do cần rà soát, không áp vào phạm vi hiện hành.
- Cần dữ liệu đúng liên kết, thời gian, phiên bản, căn cứ phân bổ cho từng phần và phê duyệt có thẩm quyền. Không đủ dữ liệu thì hồ sơ còn mở, dù dịch vụ đã kết thúc ở hệ thống nguồn.

**Bài 2.**

| Bước | Tiếp nhận và xử lý | T và U sau bước |
|---|---|---|
| 1 | Nhận hai lịch, đánh dấu trùng lịch để nguồn lịch rà soát; chưa coi là dòng đã sử dụng | Chưa có ảnh chụp giá trị dịch vụ từ lịch |
| 2 | Nhận EV-EX2-01 lần đầu cho SL-EX2 tại S1; tạo một tác động dòng | T = U = 450.000 |
| 3 | Nhận lại cùng EV-EX2-01; lưu lần nhận, không tạo thêm dòng | T = U = 450.000 |
| 4 | Nhận RESP-EX2-01 thiếu dữ liệu dùng được; giữ phần chưa biết và tác vụ bổ sung | T = U = 450.000 |
| 5 | Nhận RESP-EX2-02 sai liên kết; chuyển rà soát xung đột, không áp phân bổ | T = U = 450.000 |

T = 450.000, B = N = K = 0, U = 450.000; kết luận tổng thể phần người bệnh UNDETERMINED, số tiền null. Hai lịch chỉ là dự kiến; một dòng nguồn hợp lệ mới tạo phạm vi giá trị. Lần nhận lại EV-EX2-01 không tăng T. RESP-EX2-01 được lưu là phản hồi thiếu dữ liệu dùng được, không phải quyền lợi bằng 0; tiếp tục tác vụ bổ sung/rà soát. RESP-EX2-02 đưa vào rà soát sai liên kết, không áp vào ENC-EX2. Nhật ký lưu cả hai lần nhận sự kiện và hai phản hồi, nhưng chỉ một tác động tạo dòng. Cần xác nhận đúng yêu cầu, người/lượt/dòng và phạm vi thời gian/phiên bản trước khi dùng bằng chứng; không tự ghép mã để làm hồ sơ hoàn tất.

**Bài 3.** S1 có T = U = 800.000, B = N = K = 0. Sau sự kiện hủy và giá trị được nguồn riêng xác nhận, S2 có T = U = 500.000, B = N = K = 0; giữ S1 và liên kết sự kiện hủy. Lưu phản hồi 600.000 với phạm vi gốc S1 nhưng không áp dụng vì chưa có số liệu tách cho dòng A còn hiệu lực và còn bao gồm B đã hủy; giao CONFLICT_REVIEW. Không dùng 600.000 để tạo U âm hoặc kết luận hoàn tiền. Cần bằng chứng đúng phạm vi S2, phân bổ theo dòng có căn cứ và phê duyệt trước khi có ảnh chụp mới. Liên kết TX-EX3 với tác vụ đối chiếu riêng, không thay trạng thái giao dịch hoặc phát lệnh thu/hoàn. Ba kiểm tra: dòng SL-EX3-B không hồi sinh; phản hồi lặp không đổi giá trị; tìm được S2 → S1, sự kiện hủy và TX-EX3 theo đúng quyền. Kết luận tổng thể phần người bệnh vẫn UNDETERMINED với số tiền null vì chưa có căn cứ phân bổ.

**Bài 4.** Bảng quyết định có thể trình bày như sau:

| Yêu cầu | Kiểm tra và kết quả | Người xử lý / dấu vết |
|---|---|---|
| Liên kết PAT-EX4-OLD sang PAT-EX4-NEW | Kiểm tra quyết định hợp nhất đúng chủ thể; lưu mã nguồn và bản đồ mã, không mở rộng sang lượt khác | Vai trò được giao quản lý liên kết; lưu quyết định, người thực hiện, thời điểm và quan hệ cũ/mới |
| Tham chiếu RES-EX4-V1 sang V2 | Kiểm tra nguồn, dòng, quan hệ thay thế; lưu V1 và V2, tạo S2 để rà soát tác động hành chính, không đọc nội dung chuyên môn | Nhân viên xác minh trong phạm vi được giao; lưu sự kiện nguồn và phiên bản |
| Đóng/phê duyệt đề xuất S1 | Không chấp nhận: sai phiên bản hiện hành, thiếu căn cứ phân bổ và người yêu cầu không có quyền phê duyệt | Trả đề xuất để rà soát trên S2; người phê duyệt độc lập chỉ xem xét khi đủ căn cứ; lưu lý do trả |
| Xem toàn văn kết quả | Không cấp chỉ vì đang xử lý quyền lợi; đề chỉ cho nhu cầu tham chiếu phiên bản | Kiểm tra quyền tại chức năng đọc; chỉ hiển thị tham chiếu cần thiết và ghi nhật ký truy cập theo thiết kế |

Ảnh chụp theo S2 giữ T = U = 700.000, B = N = K = 0 vì không có thay đổi giá trị/căn cứ phân bổ; kết luận tổng thể UNDETERMINED, số tiền null. Hồ sơ còn mở để đối chiếu bằng chứng đúng phiên bản; không có thông điệp điều khiển sự kiện dịch vụ độc lập. Ba tiêu chí: đề xuất S1 không ghi đè S2; vai trò chỉ đề xuất không tự phê duyệt hoặc đọc toàn văn; truy được mã cũ/mới và V1/V2 mà không áp kết luận sang lượt khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một hồ sơ có thể vừa WAITING_EXTERNAL vừa quá hạn mà không bị xem là từ chối quyền lợi?
2. N = 0 trong ảnh chụp khác patientShareAmount = 0 ở kết luận tổng thể thế nào khi U còn dương?
3. Vì sao nhận dữ liệu kỹ thuật thành công không đủ để đóng hồ sơ hoặc xác lập một khoản phải thu?
4. Phản hồi tra cứu đúng mã người bệnh nhưng khác dòng dịch vụ hoặc kỳ áp dụng có dùng ngay được không? Vì sao?
5. Có gì khác nhau giữa chứng cứ tạo ra V4 và nhật ký một nhân viên đọc V4? Hai loại dấu vết cần trả lời câu hỏi nào?
6. Nếu dịch vụ đã kết thúc ở nguồn vận hành nhưng U chưa được giải quyết, phân hệ quyền lợi phải xử lý phần việc còn lại ra sao?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. WAITING_EXTERNAL mô tả việc đang chờ bằng chứng; quá hạn là cờ của tác vụ hành chính. Hai trục độc lập nên kết quả là giao/chuyển cấp tác vụ với hạn mới, không suy ra chấp nhận, từ chối, nợ hoặc thay đổi việc cung cấp dịch vụ.
2. N = 0 chỉ nói chưa ghi nhận phần nào có căn cứ vào nhóm người bệnh. Khi U > 0, tổng phần người bệnh vẫn chưa xác định, phải dùng UNDETERMINED và null; số 0 tổng thể sẽ tạo ấn tượng đã kết luận đủ phạm vi.
3. Thành công kỹ thuật không kiểm chứng định danh, phạm vi và nội dung bằng chứng. Hồ sơ chỉ hoàn tất phạm vi đủ căn cứ, còn chứng từ phải thu thuộc quy trình riêng; kết quả tra cứu không tự tạo chứng từ hay giao dịch.
4. Không. Phạm vi áp dụng gồm dòng, thời gian và phiên bản chứ không chỉ chủ thể; lưu phản hồi và giao rà soát sai phạm vi, không suy rộng sang dịch vụ khác.
5. Chứng cứ nguồn gốc giải thích V4 được tạo từ dữ liệu nào, bởi hoạt động/người nào và thay thế phiên bản nào. Nhật ký đọc giải thích ai đã truy cập tài nguyên nào, lúc nào và kết quả kiểm soát truy cập ra sao. Lưu cả hai phục vụ truy vết thay đổi lẫn kiểm soát sử dụng, nhưng không sao chép nội dung chuyên môn không cần thiết.
6. Giữ tác vụ hành chính còn mở, giao người phụ trách, hạn rà soát và phần U chưa rõ; chỉ cập nhật khi có bằng chứng đúng phạm vi được phê duyệt. Kết thúc dịch vụ không tự chốt quyền lợi, trách nhiệm thanh toán, lệnh thu/hoàn hoặc quyết định vận hành nào khác.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra mỗi hồ sơ gắn đúng mã chủ thể, lượt, dòng, thời gian và phiên bản phạm vi; không dùng nhãn cấp người bệnh cho tất cả dịch vụ.
- [ ] Kiểm tra luồng quá hạn chỉ tạo/chuyển tác vụ có người nhận và hạn tiếp theo; không có thông điệp chặn dịch vụ hoặc yêu cầu tiền.
- [ ] Xác nhận ảnh chụp chỉ cộng B, N, K có căn cứ và luôn đối chiếu T = B + N + K + U trên cùng một phiên bản.
- [ ] Kiểm tra U còn dương hiển thị “còn phần chưa xác định”; trường kết luận tổng thể phần người bệnh giữ UNDETERMINED/null, không hiển thị là nợ.
- [ ] Gửi lại cùng sự kiện hoặc phản hồi và xác nhận chỉ một tác động nghiệp vụ; nhật ký vẫn phản ánh các lần nhận.
- [ ] Gửi phản hồi sai dòng, sai kỳ hoặc cho dòng đã hủy; xác nhận không áp nhầm, không hồi sinh dòng và có tác vụ rà soát.
- [ ] Kiểm tra gộp định danh và sửa tham chiếu kết quả có quyết định/sự kiện nguồn, lịch sử cũ/mới và không tự đổi bên chịu phí.
- [ ] Thử phê duyệt đề xuất trên phiên bản cũ; xác nhận bị trả để rà soát, không ghi đè ảnh chụp hiện hành.
- [ ] Thử vai trò chỉ đề xuất tự phê duyệt hoặc đọc toàn văn kết quả; xác nhận không được cấp ngoài phạm vi và có dấu vết kiểm soát.
- [ ] Truy từ ảnh chụp hiện hành về từng phiên bản, căn cứ, người phê duyệt và thời điểm nhận phản hồi; không xóa dấu vết cũ.
- [ ] Kiểm tra phân bổ, chứng từ và giao dịch tách biệt; hủy dòng có giao dịch chỉ liên kết tác vụ đối chiếu riêng, không tự phát lệnh thu/hoàn.
- [ ] Xác nhận ví dụ, dữ liệu hiển thị và kiểm thử đều giả lập, không suy ra quyền lợi thật, nghĩa vụ thanh toán hoặc quyết định chuyên môn.

## 11. Kết luận

Thiết kế tốt không che giấu trạng thái chưa rõ bằng một con số tạm gán cho người bệnh. Nó duy trì phạm vi dịch vụ đúng phiên bản, tách việc xác minh khỏi việc cung cấp dịch vụ, giao chủ sở hữu cho công việc hành chính và chỉ cập nhật phần phân bổ có căn cứ. Khi bằng chứng đến muộn hoặc thay đổi, hệ thống tạo lịch sử giải thích được điều gì đã biết ở từng thời điểm, mà không biến quy trình quyền lợi thành cổng quyết định chăm sóc hoặc một cơ chế thu tiền.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu mô hình dữ liệu và dấu vết hệ thống; không phải quy tắc xác định quyền lợi hoặc nghĩa vụ thanh toán tại một quốc gia. Bộ mã trạng thái, phương trình ảnh chụp và phân quyền trong bài là thiết kế học tập, không phải tuyên bố tuân thủ FHIR.

1. [HL7 FHIR R4: CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html). Tra cứu phạm vi phản hồi về thông tin quyền lợi, kỳ áp dụng và quan hệ với yêu cầu; mục Boundaries and Relationships phân biệt phản hồi tra cứu với ClaimResponse. Dùng để đặt đúng ranh giới đối tượng, không suy thành bảo đảm thanh toán.
2. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html). Tra cứu cách theo dõi công việc, chủ sở hữu, trạng thái và lịch sử thực hiện; hỗ trợ phân tích hàng đợi xác minh và tác vụ kéo dài, không biến tác vụ hành chính thành cổng cung cấp dịch vụ.
3. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu liên kết hoạt động, chủ thể tham gia và thực thể nguồn với phiên bản tài nguyên được tạo hoặc sửa; dùng để thiết kế truy ngược căn cứ của V1–V4.
4. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu nhật ký sử dụng tài nguyên và sự kiện bảo mật; phân biệt lịch sử nguồn gốc thay đổi với kiểm tra ai đã truy cập, giúp giới hạn việc xem dữ liệu và rà soát dấu vết truy cập.
