# Mission-critical data

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **mission-critical data** (dữ liệu trọng yếu đối với nhiệm vụ/hoạt động cốt lõi) và xác định vì sao dữ liệu quan trọng với vận hành chưa chắc là dữ liệu mật.
- Phân biệt **mức độ trọng yếu nghiệp vụ** với **nhãn nhạy cảm/bảo mật**, đồng thời đánh giá tác động tới tính bí mật, toàn vẹn và sẵn sàng.
- Thực hiện đánh giá tác động nghiệp vụ ở mức phù hợp, xác định người sở hữu dữ liệu, các dịch vụ phụ thuộc, mức sai lệch có thể chấp nhận và mục tiêu phục hồi.
- Thiết kế bản ghi inventory và data map để theo dõi dữ liệu gốc, luồng đọc/ghi, bản sao, quyền, mục đích xử lý, retention, backup, khôi phục và xóa.
- Đề xuất kiểm soát phù hợp: bảo vệ thay đổi, xác minh tính đúng, phân quyền, audit, replication, backup, phục hồi, diễn tập và kiểm tra dữ liệu dẫn xuất.
- Nhận diện những sai lầm thường gặp khi tối thiểu hóa hoặc xóa dữ liệu có vai trò quyết định đối với tính liên tục của hoạt động.

Bài thuộc chương **Phân loại mức độ** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Trong phạm vi này, việc gắn nhãn nhạy cảm và giảm lượng dữ liệu thu thập phải đi cùng hiểu biết về **giá trị nghiệp vụ, tính đúng đắn, khả năng vận hành và vòng đời** của từng tài sản dữ liệu.

## 1. Mission-critical data là gì?

**Mission-critical data** là dữ liệu mà khi bị **mất, sai lệch, bị sửa trái phép hoặc không sẵn sàng trong một khoảng thời gian quan trọng**, hoạt động cốt lõi của tổ chức có thể bị gián đoạn nghiêm trọng, phát sinh thiệt hại lớn hoặc không còn đáp ứng cam kết và nghĩa vụ quan trọng.

Ví dụ:

- **Trạng thái đơn hàng và giao dịch thanh toán** có thể quyết định việc khách đã trả tiền hay chưa, đơn có được giao hay không. Bản ghi thiếu hoặc sai có thể dẫn đến giao trùng, hoàn tiền sai hoặc không thể đối soát.
- **Sổ cái kế toán và lịch sử nghiệp vụ có giá trị chứng cứ** phải duy trì tính toàn vẹn và khả năng truy vết. Một lần ghi sai có thể gây hệ quả khác với việc giao diện tạm không tải được.
- **Dữ liệu tồn kho gần thời gian thực** có thể quyết định việc nhận đơn. Tồn kho sai dẫn đến bán quá số lượng hoặc ngừng bán khi vẫn còn hàng.
- **Quy tắc cấu hình định tuyến hoặc danh sách dịch vụ bắt buộc** có thể là dữ liệu công khai hoặc nội bộ nhưng vẫn rất quan trọng với tính sẵn sàng của hệ thống.
- **Dữ liệu y tế dùng trong quyết định chăm sóc** hoặc dữ liệu vận hành công nghiệp có thể ảnh hưởng tới an toàn con người; hệ quả cần được đánh giá theo nghiệp vụ và quy định áp dụng.

Không có một danh sách cố định áp dụng cho mọi tổ chức. Cùng một bảng dữ liệu có thể là mission-critical với hệ thống xử lý giao dịch nhưng ít quan trọng hơn với một môi trường thử nghiệm tách biệt. Vai trò của dữ liệu cũng thay đổi theo thời điểm: trong đợt xử lý đơn hàng, dữ liệu trạng thái thanh toán có thể cần cập nhật ngay; trong quy trình lập báo cáo đã hoàn tất, yêu cầu sẵn sàng tức thời có thể khác.

> **Mission-critical mô tả mức độ ảnh hưởng tới nhiệm vụ và hoạt động khi dữ liệu không còn đáng tin cậy hoặc không sử dụng được. Nó không tự động là nhãn bí mật và không đồng nghĩa với yêu cầu giữ dữ liệu vô thời hạn.**

Tên gọi `mission-critical` thường là một **thuật ngữ quản trị rủi ro/vận hành** được tổ chức định nghĩa trong chính sách. Khi gắn vào hệ thống, cần ghi rõ tiêu chí và người phê duyệt, tránh cho rằng mọi ngành nghề sử dụng cùng một mức hoặc cùng mục tiêu khôi phục.

## 2. Phân biệt mức độ trọng yếu với mức độ nhạy cảm

Chính sách phân loại thông tin thường xem xét **hậu quả khi tiết lộ**, trong khi phân tích trọng yếu nghiệp vụ còn xem xét **hậu quả khi dữ liệu sai hoặc gián đoạn**. Hai cách đánh giá có liên quan nhưng không thay thế nhau.

| Câu hỏi | Nhãn nhạy cảm/bảo mật | Mức độ trọng yếu nghiệp vụ |
| --- | --- | --- |
| Đối tượng cần bảo vệ | Nội dung và khả năng tiết lộ/tiếp cận trái phép | Khả năng hoàn thành chức năng, quyết định và nghĩa vụ cốt lõi |
| Tác động chính cần đánh giá | Bị lộ, bị dùng sai mục đích, bị chia sẻ sai người | Bị mất, ghi sai, không sẵn sàng, không khôi phục đúng lúc |
| Ví dụ đầu ra | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` (mẫu nội bộ) | `LOW`, `MODERATE`, `HIGH`, `MISSION_CRITICAL` (mẫu nội bộ) |
| Cách xác định | Loại dữ liệu, đối tượng, quy định, mục đích, hậu quả tiết lộ | Business impact, phụ thuộc dịch vụ, thời gian chịu đựng gián đoạn, tác động sai dữ liệu |
| Kiểm soát liên quan | Quyền truy cập, masking, mã hóa, giới hạn chia sẻ | Xác minh dữ liệu, chống sửa sai, dự phòng, phục hồi, đối soát và diễn tập |
| Điều không thể suy ra | Nhãn mật không tự chứng minh dữ liệu là cốt lõi | Dữ liệu trọng yếu không tự chứng minh dữ liệu phải giữ bí mật cao |

### Ma trận hai trục minh họa

|  | Mức trọng yếu thấp hơn | Mission-critical |
| --- | --- | --- |
| **Nhạy cảm thấp hơn** | Brochure đã phát hành ít ảnh hưởng tới giao dịch | Cấu hình DNS công khai, bảng giá công khai đang được checkout tham chiếu: ít bí mật nhưng lỗi hoặc mất có thể khiến hệ thống ngừng hoạt động |
| **Nhạy cảm cao hơn** | Bản hồ sơ cá nhân cũ đã hết nhu cầu xử lý vận hành, vẫn cần bảo vệ và xử lý retention đúng chính sách | Sổ cái giao dịch chứa thông tin tài chính/định danh, hoặc hồ sơ phục vụ một quy trình quyết định có tác động cao |

Ví dụ **bảng giá công khai** có thể quan trọng với tính đúng của đơn hàng. Không nên đánh nhãn `RESTRICTED` cho bảng giá chỉ vì nó là mission-critical; thay vào đó cần bảo vệ quyền thay đổi, nguồn phát hành, kiểm tra tính toàn vẹn và độ sẵn sàng. Ngược lại, một hồ sơ nhạy cảm không còn nằm trong luồng nghiệp vụ thời gian thực vẫn phải được bảo vệ, lưu hoặc xóa theo quy định; việc giảm độ trọng yếu nghiệp vụ không đồng nghĩa được phép công khai.

### Đánh giá tính bí mật, toàn vẹn và sẵn sàng

Ba thuộc tính thường được dùng để phân tích dữ liệu:

- **Confidentiality (C — bí mật):** ai có thể xem hoặc nhận dữ liệu? Hậu quả nếu lộ ra ngoài phạm vi được phép?
- **Integrity (I — toàn vẹn):** dữ liệu có chính xác, đầy đủ, có nguồn gốc và không bị sửa trái phép không? Hậu quả nếu giá trị hoặc thứ tự sự kiện bị sai?
- **Availability (A — sẵn sàng):** người/hệ thống cần dữ liệu có thể truy cập đúng thời điểm không? Hậu quả nếu ngừng sử dụng?

Trong mission-critical data, **I và A thường đáng chú ý**, nhưng không phải lúc nào C cũng thấp. Ví dụ dữ liệu thanh toán có thể đồng thời đòi hỏi bí mật cao, toàn vẹn cao và sẵn sàng cao. Đánh giá cần nêu **tác động cho từng thuộc tính**, không ép về một số điểm tổng rồi đánh mất sự khác biệt.

## 3. Tiêu chí xác định dữ liệu mission-critical

Nên dùng tiêu chí có bằng chứng từ nghiệp vụ và vận hành, thay vì chỉ dựa vào kích thước dữ liệu, lượt truy cập hoặc cấp bậc người yêu cầu.

| Tiêu chí | Câu hỏi đánh giá | Dấu hiệu cần ưu tiên |
| --- | --- | --- |
| **Khả năng hoạt động cốt lõi** | Nếu dữ liệu này không dùng được, dịch vụ nào dừng hoặc quyết định nào không thể thực hiện? | Không xử lý được thanh toán, giao hàng, cấp cứu hoặc các giao dịch cốt lõi |
| **Tác động sai lệch** | Một giá trị sai/thiếu/ghi đúp có gây quyết định hoặc nghĩa vụ sai không? | Sổ cái sai, tồn kho âm, trạng thái giao dịch không nhất quán |
| **Thời gian chịu đựng gián đoạn** | Nghiệp vụ có thể chờ được bao lâu trước khi tác động vượt mức chấp nhận? | Phụ thuộc nghiệp vụ thời gian thực hoặc cửa sổ xử lý quan trọng |
| **Mức độ mất dữ liệu chịu được** | Có thể chấp nhận mất bao nhiêu cập nhật mới nhất khi khôi phục? | Không thể khôi phục chỉ từ bản backup cũ |
| **Khả năng xây dựng lại** | Dữ liệu có tái tạo đầy đủ từ nguồn đáng tin cậy không? | Dữ liệu gốc duy nhất, sự kiện không thể nhập lại, khóa không thể phục hồi |
| **Phạm vi phụ thuộc** | Có bao nhiêu quy trình/dịch vụ/đối tác sử dụng dữ liệu? | Một tài sản là nguồn quyết định cho nhiều luồng quan trọng |
| **Ảnh hưởng con người, nghĩa vụ, tài chính** | Sai lệch hoặc gián đoạn gây hậu quả gì? | An toàn, thiệt hại đáng kể, vi phạm nghĩa vụ trọng yếu |
| **Độ phức tạp khôi phục** | Phục hồi cần những hệ thống và điều kiện thứ tự nào? | Có ràng buộc giao dịch, đối soát liên hệ hệ thống khác |

Để gắn nhãn chính xác, cần người hiểu nghiệp vụ xác nhận **kịch bản tác động**. Security và SRE/operations hỗ trợ kiểm chứng khả năng phục hồi, data owner nắm nguồn và chất lượng dữ liệu, còn privacy/legal xác định các ràng buộc bảo vệ và lưu giữ có liên quan.

### Phân biệt dữ liệu gốc và dữ liệu có thể tái tạo

Một bản **cache** tạm có thể rất quan trọng với độ trễ nhưng thường có khả năng tái tạo nếu còn nguồn dữ liệu đáng tin cậy. Một **transaction log hoặc event ledger** có thể ít được người dùng truy cập trực tiếp nhưng lại không thể thay thế khi đối soát và phục hồi. Vì thế, không xác định criticality chỉ bằng câu hỏi “được đọc bao nhiêu lần?”.

Dữ liệu dẫn xuất như báo cáo, materialized view, chỉ mục tìm kiếm và embedding cần đánh giá trên cả hai khía cạnh: **tác động mất dữ liệu dẫn xuất** và **khả năng tái tạo an toàn từ nguồn**. Nếu có thể rebuild trong thời gian chấp nhận được, mục tiêu backup có thể khác dữ liệu gốc; nhưng việc rebuild không được bỏ qua quyền, nhãn và giới hạn mục đích của nguồn.

## 4. Business Impact Analysis (BIA) và mục tiêu khôi phục

**Business Impact Analysis (BIA)** phân tích hậu quả khi một hoạt động bị gián đoạn hoặc khi dữ liệu không còn chính xác. Dữ liệu được gắn với quy trình nghiệp vụ, tài nguyên phụ thuộc, mức tác động theo thời gian và ngưỡng chịu đựng được xác nhận.

Các khái niệm cần phân biệt:

- **RTO (Recovery Time Objective):** mục tiêu thời gian để khôi phục một dịch vụ/khả năng hoạt động sau sự cố.
- **RPO (Recovery Point Objective):** mức mất dữ liệu theo thời gian tối đa mà quy trình khôi phục đặt mục tiêu không vượt quá; ví dụ RPO 5 phút có nghĩa điểm khôi phục dự kiến không cũ hơn 5 phút so với thời điểm sự cố, theo giả định thiết kế.
- **Thời gian chịu đựng gián đoạn tối đa:** mức thời gian sau đó tác động nghiệp vụ không còn chấp nhận; đây là đầu vào để chọn RTO, không mặc nhiên là RTO.
- **Rủi ro sai dữ liệu:** có thể xảy ra dù dịch vụ không ngừng; RTO/RPO một mình không chứng minh toàn vẹn giao dịch.

**RTO và RPO là mục tiêu cần được phê duyệt, đo và kiểm thử**, không phải cam kết tự đạt được vì đã bật backup hay replication. RTO thường áp cho dịch vụ/quy trình phụ thuộc dữ liệu, còn RPO đánh giá khả năng phục hồi trạng thái dữ liệu.

### Ví dụ BIA giả lập

| Dữ liệu | Quy trình phụ thuộc | Hệ quả khi sai/gián đoạn | Mục tiêu minh họa cần thẩm định |
| --- | --- | --- | --- |
| Ledger thanh toán | Ghi nhận, hoàn tiền, đối soát | Lỗi số tiền, ghi đúp, không đối soát được | Toàn vẹn giao dịch đặc biệt cao; RPO rất thấp hoặc kiến trúc hướng tới không mất giao dịch được xác nhận |
| Trạng thái đơn hàng | Giao hàng và hỗ trợ | Giao sai, trùng hoặc treo đơn | RTO/RPO theo cửa sổ vận hành và khả năng đối soát |
| Tồn kho | Nhận đơn và xuất kho | Bán vượt số lượng, đình trệ | Cần kiểm tra độ tươi và tính nhất quán của dữ liệu |
| Tài liệu marketing đã công bố | Hiển thị thông tin | Mất hiển thị tạm thời, tác động tùy chiến dịch | Thường có thể phục hồi từ bản phát hành, đánh giá theo bối cảnh |
| Bản lưu trữ hồ sơ cần bảo vệ | Tra cứu/đáp ứng nghĩa vụ | Không truy xuất khi cần, mất chứng cứ | Mục tiêu theo yêu cầu thực tế, trọng tâm integrity và khả năng khôi phục |

Các giá trị trên chỉ diễn giải **logic lựa chọn mục tiêu**; không phải chuẩn số giờ/phút bắt buộc. Không tự đặt RTO, RPO hay thời hạn retention chỉ từ chữ `MISSION_CRITICAL`.

### Câu hỏi BIA cho người sở hữu nghiệp vụ

1. Nghiệp vụ nào dừng khi dữ liệu này thiếu, sai hoặc không đọc được?
2. Tác động tăng thế nào sau 5 phút, một giờ, một ngày hoặc qua kỳ đối soát?
3. Có phương án vận hành thay thế tạm thời không, và rủi ro khi vận hành thủ công là gì?
4. Cần khôi phục **tới điểm nào**, những cập nhật nào bắt buộc phải được đối soát?
5. Dữ liệu có thể rebuild từ nguồn đáng tin cậy không? Mất thời gian và có rủi ro sai khác không?
6. Có yêu cầu bảo mật, quyền riêng tư hoặc lưu trữ ràng buộc cách khôi phục không?

Không kết luận dữ liệu là không trọng yếu chỉ vì “có thể nhập lại bằng tay” nếu khối lượng và độ phức tạp khiến việc đó không khả thi trong thời gian nghiệp vụ cho phép.

## 5. Biểu diễn mission-critical data trong chính sách phân loại

Một thiết kế hữu ích là lưu **nhiều thuộc tính có ý nghĩa riêng**, tránh dùng một nhãn duy nhất cho mọi tình huống.

| Thuộc tính | Ví dụ giá trị | Vai trò |
| --- | --- | --- |
| `confidentiality_label` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` | Điều khiển tiếp cận, chia sẻ, masking |
| `business_criticality` | `LOW`, `MODERATE`, `HIGH`, `MISSION_CRITICAL` | Ưu tiên bảo vệ vận hành, phục hồi và giám sát |
| `integrity_impact` | `LOW`, `HIGH`, `CRITICAL` | Yêu cầu xác minh, đối soát, bảo vệ ghi sửa |
| `availability_impact` | `LOW`, `HIGH`, `CRITICAL` | Yêu cầu dự phòng và khôi phục dịch vụ |
| `processing_purpose` | `fulfill_order`, `reconcile_payment` | Xác định dữ liệu dùng đúng mục đích nào |
| `retention_policy_ref` | ID chính sách đã phê duyệt | Quản trị lưu giữ, xóa hoặc lưu theo nghĩa vụ |
| `data_owner` | Vai trò/nhóm chịu trách nhiệm | Phê duyệt đánh giá và xử lý thay đổi |

Bốn nhãn bí mật và bốn mức trọng yếu trên là **ví dụ do tổ chức tự định nghĩa**. Một số tổ chức áp chính sách ba mức hoặc nhiều hơn; yêu cầu cốt lõi là **tiêu chí, quyền ra quyết định và kiểm soát phải nhất quán**.

Mô hình hai trục cho phép đưa ra quyết định hợp lý hơn: dữ liệu **PUBLIC + MISSION_CRITICAL** cần tính toàn vẹn và sẵn sàng cao nhưng không vì thế phải che khỏi người dùng; dữ liệu **RESTRICTED + MISSION_CRITICAL** cần thêm phân quyền chặt, giảm chia sẻ và bảo vệ quyền riêng tư.

### Trạng thái chưa xác định

Nếu chưa có BIA hoặc chưa rõ chủ sở hữu, dùng trạng thái `REVIEW_REQUIRED` hoặc `UNASSESSED` cho **tình trạng đánh giá**. Không tự gắn `LOW` chỉ vì không tìm thấy nhãn. Đối với hành động làm tăng rủi ro như xuất dữ liệu hoặc xóa nguồn duy nhất, cần giới hạn/đưa vào review theo chính sách cho đến khi xác minh đủ thông tin.

## 6. Kiểm kê tài sản và mối phụ thuộc

Đánh giá trọng yếu phải có **data inventory** gắn với **data map**: biết dữ liệu nào là nguồn chân lý (source of truth), ai sở hữu, ứng dụng nào phụ thuộc và bản sao nào thực sự có thể phục hồi.

Một bản ghi nên có:

| Nhóm | Trường cần cân nhắc | Lý do |
| --- | --- | --- |
| Định danh | `asset_id`, tên, loại tài sản, owner, environment | Truy ra đúng dữ liệu và trách nhiệm |
| Giá trị nghiệp vụ | `business_processes`, `criticality`, `bia_ref` | Căn cứ gắn mức trọng yếu |
| Bảo mật | `classification`, `integrity_impact`, `availability_impact` | Không gộp bí mật và khả năng vận hành |
| Nguồn và quyền | `source_of_truth`, `writers`, `readers`, `tenant_scope` | Biết ai được phép đổi và ai đang phụ thuộc |
| Luồng | `upstream_dependencies`, `downstream_consumers`, `egress_points` | Biết tác động lan truyền và vị trí xuất dữ liệu |
| Phục hồi | `recovery_owner`, `rto_ref`, `rpo_ref`, `backup_policy_ref`, `restore_runbook_ref` | Quản trị mục tiêu và phương án khôi phục |
| Chất lượng | `integrity_checks`, `reconciliation_ref`, `audit_trail_ref` | Phát hiện thiếu, sửa sai, ghi đúp, không nhất quán |
| Vòng đời | `processing_purpose`, `retention_policy_ref`, `deletion_workflow_ref` | Giới hạn xử lý và xóa dữ liệu đúng phạm vi |
| Bằng chứng | `last_verified`, `test_evidence_ref`, `policy_version` | Xác nhận kiểm soát có hoạt động |

Cần phân biệt **nguồn chân lý** với replica, cache, data lake, chỉ mục tìm kiếm và báo cáo. Khi khôi phục, các bản dẫn xuất có thể cần rebuild từ nguồn; nhưng chỉ rebuild sau khi nguồn đã được xác minh chính xác và quyền đọc/sao chép còn phù hợp.

### Bản đồ phụ thuộc minh họa

```mermaid
flowchart LR
  API["Order API"] --> ORDER["Order database: trạng thái đơn"]
  PAY["Payment service"] --> LEDGER["Payment ledger: giao dịch"]
  STOCK["Inventory service"] --> INV["Stock ledger: tồn kho"]
  ORDER --> BUS["Event bus / outbox"]
  LEDGER --> BUS
  INV --> BUS
  BUS --> VIEW["Read model / báo cáo"]
  BUS --> NOTIFY["Thông báo"]
  ORDER --> BACK["Backup và restore"]
  LEDGER --> BACK
  INV --> BACK
  VIEW --> ANALYTICS["BI / dữ liệu tổng hợp"]
```

Mọi đường trên đều có thể tạo bản sao hoặc thay đổi độ trễ dữ liệu. Nếu event bus hoặc read model tạm gián đoạn, cần xác định quy trình nào có thể tiếp tục đọc nguồn chân lý, quy trình nào phải dừng an toàn và cách đồng bộ lại. Không xem một bản báo cáo chậm cập nhật là cùng trạng thái dữ liệu với ledger gốc.

## 7. Mẫu metadata cho một tài sản mission-critical

Ví dụ YAML sau là **hồ sơ quản trị minh họa**, không phải cấu hình bắt buộc của một sản phẩm hoặc bộ luật. Tên và định danh chỉ là dữ liệu giả.

```yaml
asset_id: ASSET-PAYMENT-LEDGER-01
name: payment-transaction-ledger
system: payment-service
owner:
  business_role: finance-operations
  technical_role: payments-platform
  security_role: security-engineering

classification:
  confidentiality: CONFIDENTIAL
  business_criticality: MISSION_CRITICAL
  integrity_impact: CRITICAL
  availability_impact: HIGH
  assessment_status: APPROVED
  bia_ref: "BIA-PAYMENTS-APPROVED"

processing:
  allowed_purposes:
    - record_payment
    - reconcile_payment
    - approved_audit
  prohibited_uses:
    - unrelated_marketing
    - unrestricted_test_copy
  source_of_truth: payment-ledger-primary

flows:
  writers:
    - payment-transaction-service
  approved_readers:
    - payment-reconciliation-service
    - authorized_finance-reporting
  downstream_assets:
    - payment-status-read-model
    - reconciliation-report
  external_egress_requires_review: true

integrity:
  append_or_correct_with_audit: true
  idempotency_required: true
  reconcile_with_authoritative_records: true
  change_approval_ref: "LEDGER-CHANGE-POLICY"

recovery:
  rto_policy_ref: "PAYMENTS-RECOVERY-OBJECTIVES"
  rpo_policy_ref: "PAYMENTS-RECOVERY-OBJECTIVES"
  backup_policy_ref: "PAYMENTS-BACKUP-POLICY"
  runbook_ref: "PAYMENTS-RESTORE-RUNBOOK"
  last_restore_evidence_ref: "RESTORE-TEST-EVIDENCE"

privacy_and_lifecycle:
  minimize_export_fields: true
  mask_account_identifiers_in_ui: true
  log_raw_transaction_payload: false
  test_data_policy: synthetic_preferred
  retention_policy_ref: "PAYMENTS-RETENTION-POLICY"
  deletion_workflow_ref: "PAYMENTS-LIFECYCLE-WORKFLOW"

review:
  owner_role: data-governance
  triggers:
    - change_business_purpose
    - change_payment_schema
    - change_source_of_truth
    - change_backup_or_region
    - new_processor_or_destination
```

`rto_policy_ref` và `rpo_policy_ref` trỏ tới **mục tiêu đã được quyết định ở nơi khác**. Bài không tự đặt thời gian cụ thể vì mỗi mục tiêu cần dựa trên BIA, tính khả thi và bằng chứng kiểm thử. `append_or_correct_with_audit` diễn đạt yêu cầu lưu dấu vết thay đổi; không khẳng định mọi ledger phải dùng một cơ chế lưu trữ duy nhất.

Ngoài ra, `assessment_status: APPROVED` là giá trị **minh họa** trong tài liệu đào tạo. Trên hệ thống thật phải có người quyết định, ngày đánh giá, evidence và phiên bản policy kèm theo; không thể coi một dòng YAML tự chứng minh việc phê duyệt đã diễn ra.

## 8. Thiết kế kiểm soát toàn vẹn (integrity)

Một hệ thống có dữ liệu mission-critical vẫn có thể chạy rất nhanh nhưng liên tục đưa ra quyết định sai nếu toàn vẹn dữ liệu kém. Đây là khác biệt giữa **dịch vụ sẵn sàng** và **dịch vụ đáng tin cậy**.

Các cơ chế thường dùng tùy bài toán:

1. **Chỉ định nguồn chân lý** và cách đồng bộ sang replica/read model. Tránh để nhiều hệ thống tự cập nhật giá trị cốt lõi mà không có cơ chế hòa giải.
2. **Ràng buộc schema và giao dịch:** kiểm tra kiểu, miền giá trị, uniqueness, quan hệ khóa và các bất biến nghiệp vụ; giao dịch nhiều bước cần xử lý nhất quán phù hợp thiết kế.
3. **Idempotency:** với thao tác có thể retry, dùng khóa idempotency hoặc cơ chế chống ghi đúp để không nhân đôi giao dịch.
4. **Audit thay đổi:** ghi tác nhân, thời điểm, hành động, phiên bản, lý do và liên hệ giao dịch; bảo vệ log khỏi sửa trái phép và không ghi secret.
5. **Đối soát (reconciliation):** so sánh ledger với thông tin từ các nguồn có thẩm quyền khác; phát hiện thiếu sự kiện, chênh lệch tổng, trạng thái mâu thuẫn.
6. **Kiểm tra dữ liệu truyền/khôi phục:** checksum, integrity verification hoặc chữ ký khi phù hợp, xác nhận bản backup không hỏng.
7. **Giới hạn quyền ghi:** nhiều người có thể cần đọc trạng thái, nhưng chỉ dịch vụ/nhóm được ủy quyền mới có thể ghi, sửa hoặc đảo bút toán.
8. **Quy trình sửa dữ liệu:** ưu tiên sửa qua nghiệp vụ có audit thay vì cập nhật thủ công không lưu dấu vết; khi phải sửa khẩn cấp cần kiểm soát và đối soát sau đó.

### Ví dụ lỗi ghi đúp

Người dùng nhấn thanh toán, kết nối timeout. Client retry cùng yêu cầu. Nếu backend ghi mỗi retry như một khoản thanh toán mới, ledger có thể bị ghi đúp dù cơ sở dữ liệu luôn sẵn sàng.

Một cách tiếp cận là liên kết request với `idempotency_key` và duy trì quyết định xử lý theo transaction. Tuy nhiên, khóa phải được **kiểm tra nhất quán với payload**, phạm vi người dùng/đơn hàng và thời hạn phù hợp; không chỉ thêm header là đủ. Các bước liên hệ cổng thanh toán ngoài cũng cần cơ chế đối soát, xử lý trạng thái không chắc chắn và phản hồi trùng.

### Không chỉ chống sửa trái phép

Tính toàn vẹn bao gồm cả sai do **bug, race condition, lỗi ETL, đồng bộ chậm, nhầm đơn vị tiền tệ, time-zone và thao tác vận hành**. Review phải kiểm thử các đường lỗi đó. Số lần thay đổi không phải thước đo duy nhất; một bản ghi có thể chưa từng bị sửa nhưng vẫn sai ngay từ lúc đầu.

## 9. Thiết kế khả năng sẵn sàng và phục hồi

Cần tách ba lớp:

- **High availability:** giảm khả năng một sự cố thành phần làm dừng dịch vụ.
- **Disaster recovery:** khôi phục khi sự cố vượt khả năng dự phòng thông thường; tuân thủ RTO/RPO đã định.
- **Data recoverability:** khả năng khôi phục **dữ liệu đúng và nhất quán** về trạng thái thích hợp, kể cả sau xóa nhầm, mã độc hoặc lỗi logic.

Replication giúp tăng sẵn sàng hoặc giảm thời gian chuyển đổi nhưng **không thay thế backup độc lập**: một lệnh xóa sai hoặc dữ liệu bị ghi sai có thể lan sang replica. Backup cũng không tự bảo đảm RTO/RPO nếu chưa kiểm thử tốc độ khôi phục, độ đầy đủ, thứ tự phục hồi và quyền truy cập.

### Mẫu luồng khôi phục

```mermaid
flowchart TD
  A["Phát hiện sự cố dữ liệu / dịch vụ"] --> B["Cô lập nguồn gây lỗi và đánh giá phạm vi"]
  B --> C["Xác định nguồn chân lý, thời điểm và trạng thái cần khôi phục"]
  C --> D["Chọn chiến lược: failover / restore / replay / rebuild"]
  D --> E["Khôi phục trong môi trường được kiểm soát"]
  E --> F{"Dữ liệu đầy đủ, nhất quán và hợp lệ?"}
  F -- "Không" --> G["Điều tra, đối soát và điều chỉnh kế hoạch"]
  G --> D
  F -- "Có" --> H["Chuyển quyền phục vụ có kiểm soát"]
  H --> I["Đối soát sau khôi phục và ghi bằng chứng"]
  I --> J["Cập nhật runbook, BIA và kiểm soát"]
```

Cần có danh sách **phụ thuộc khôi phục**: database, khóa/mã hóa, service discovery, schema version, event queue, cấu hình, tài khoản dịch vụ, các bảng tham chiếu và bên thứ ba. Khôi phục một database thành công không đủ nếu consumer đọc dữ liệu bằng schema khác hoặc dịch vụ thanh toán đã ghi tiếp giao dịch trong lúc khôi phục.

### Kiểm thử phục hồi

Các bài kiểm tra cần thực hiện theo mức rủi ro và môi trường phù hợp:

| Ca kiểm thử | Cần xác minh |
| --- | --- |
| Mất một node hoặc một vùng phục vụ | Failover đúng, các dịch vụ liên quan hoạt động trong mục tiêu |
| Xóa nhầm một nhóm bản ghi | Có thể khôi phục tới điểm phù hợp mà không làm mất những cập nhật hợp lệ khác |
| Backup bị hỏng / khóa khôi phục không sử dụng được | Phát hiện sớm; biết bản thay thế và điều kiện phục hồi |
| Replica bị lan truyền dữ liệu sai | Có khả năng trở về trạng thái đúng nhờ nguồn/backup độc lập |
| Replay sự kiện trùng | Không tạo đơn hoặc thanh toán trùng; consumer hỗ trợ idempotency |
| Tài khoản khôi phục thiếu quyền hoặc quá rộng | Runbook hoạt động với quyền cần thiết, không lộ dữ liệu cho người không có nhiệm vụ |
| Restore sang môi trường phụ | Nhãn, phân quyền, masking, retention và cách dọn dữ liệu được thực thi |
| Dữ liệu bị xóa theo policy sau khi backup | Kế hoạch restore không tái đưa dữ liệu bị hạn chế/xóa trái yêu cầu vào phục vụ |

**Kết quả test** phải bao gồm thời gian đạt trạng thái dùng được và **độ đúng dữ liệu sau khôi phục**. Không tuyên bố “đạt RTO” chỉ vì máy chủ khởi động trong mục tiêu nhưng bảng nghiệp vụ còn chưa đối soát.

## 10. Kiểm soát truy cập và thay đổi dữ liệu trọng yếu

Dữ liệu mission-critical cần được bảo vệ khỏi các thao tác **làm sai trạng thái nghiệp vụ**, song vẫn phải sẵn sàng cho những quy trình cần thiết. Quyền nên được phân theo action:

| Hành động | Câu hỏi bảo vệ |
| --- | --- |
| `read` | Ai cần xem trường nào, trong tenant và mục đích nào? |
| `create` / `update` | Dịch vụ nào được phép ghi, cần ràng buộc nghiệp vụ gì? |
| `approve` / `reverse` | Cần phân tách nhiệm vụ, phê duyệt hay quy trình bù trừ không? |
| `bulk_import` / `migration` | Tính đầy đủ, mapping schema, đối soát và rollback thế nào? |
| `delete` | Có đáp ứng retention/nghĩa vụ và quyền xóa không? Dữ liệu còn phụ thuộc gì? |
| `export` / `share` | Ai được đưa dữ liệu ra ngoài, có cần masking và giảm trường không? |
| `backup` / `restore` | Ai có thể tạo, tải, phục hồi; có log và phê duyệt theo rủi ro không? |
| `change_policy` | Ai có thẩm quyền đổi mức trọng yếu và yêu cầu kiểm soát? |

Phải kiểm tra **subject + resource + action + purpose + context + tenant/relationship** theo chính sách; nhãn `MISSION_CRITICAL` tự nó không biến mọi người dùng thành người được cấp quyền hoặc bị từ chối.

Ví dụ: nhân viên hỗ trợ có thể xem trạng thái giao dịch của ticket mình phụ trách, nhưng không được thay đổi ledger hay xuất danh sách tài khoản. Kỹ sư vận hành được quản lý backup nhưng không mặc nhiên cần xem toàn bộ nội dung nhận dạng khách hàng. Các quyền thực hiện sửa dữ liệu khẩn cấp cần bị giới hạn, kiểm toán và có quy trình xác minh sau thao tác.

### Nhãn thay đổi và luồng dữ liệu

Khi một bảng được nâng từ `HIGH` lên `MISSION_CRITICAL`, review cần xét **phạm vi hệ thống phụ thuộc**, mục tiêu khôi phục, quy trình thay đổi, backup, diễn tập, job ETL và kênh export. Chỉ đổi metadata trong catalog mà không cập nhật kiểm soát là chưa hoàn thành.

Ngược lại, hạ criticality phải dựa trên BIA mới và bằng chứng rằng các quy trình không còn phụ thuộc như cũ. Việc dữ liệu không còn mission-critical không làm biến mất nhãn bí mật hay nghĩa vụ retention của nó.

## 11. Tối thiểu hóa dữ liệu nhưng không phá vỡ nghiệp vụ

Một nguyên tắc quan trọng của mô-đun này là **không thu thập, chia sẻ và giữ quá mức cần thiết**. Với mission-critical data, cần xác định chính xác **những trường cần để quyết định và khôi phục đúng**.

Ví dụ, dịch vụ vận chuyển chỉ cần mã đơn, địa chỉ nhận và trạng thái giao hàng cần thiết; không nên gửi toàn bộ lịch sử thanh toán hoặc dữ liệu khách hàng dư thừa chỉ vì bảng order liên kết được với ledger. Hệ thống báo cáo doanh thu chỉ cần số liệu tổng hợp cho mục đích đã xác định; không nhất thiết cần xuất tất cả dòng giao dịch có định danh cá nhân sang BI.

Tuy nhiên, tối thiểu hóa cần thận trọng với thông tin dùng để bảo đảm **toàn vẹn và đối soát**:

- Không bỏ khóa liên kết hoặc mã giao dịch khiến sau này không thể phân biệt các lần ghi.
- Không xóa timestamp, version hoặc evidence cần thiết cho khôi phục/kiểm toán trong khi vẫn còn mục đích hoặc nghĩa vụ lưu hợp lệ.
- Không tự động loại bỏ sự kiện chưa đối soát chỉ vì dữ liệu ít được hiển thị.
- Không giữ nguyên bản scan/PII không cần thiết nếu mục đích có thể hoàn thành bằng trạng thái xác minh hoặc bản đã redaction.

**Minimization là giảm dữ liệu dư thừa theo mục đích**, không phải xóa ngẫu nhiên những trường ít được đọc. Cần business owner và data owner kiểm tra những bất biến nghiệp vụ trước khi thay schema, retention hoặc pipeline.

## 12. Retention và quyền xóa đối với mission-critical data

**Mission-critical không có nghĩa lưu vĩnh viễn.** Mức trọng yếu quyết định nhu cầu bảo vệ và khôi phục khi dữ liệu còn phục vụ nghiệp vụ; retention phải dựa trên mục đích, nghĩa vụ, yêu cầu kiểm toán và chính sách được duyệt.

Một quy trình vòng đời nên ghi:

1. **Mục đích đang có hiệu lực:** dữ liệu cần cho hoạt động nào và chủ thể nào được phép dùng?
2. **Mốc kết thúc:** hoàn tất giao dịch, đóng kỳ đối soát, kết thúc hợp đồng hoặc một sự kiện được quy định.
3. **Nghĩa vụ tiếp tục lưu nếu có:** phạm vi, loại dữ liệu, thời hạn, quyền truy cập bị hạn chế và cách áp dụng.
4. **Dữ liệu gốc và dữ liệu dẫn xuất:** nguồn, replica, báo cáo, log, archive, cache, index, backup và bản sao của processor.
5. **Điều kiện xóa/ẩn danh hóa:** phương thức, người phê duyệt, kiểm tra ảnh hưởng tới ràng buộc dữ liệu, bằng chứng hoàn thành.
6. **Đường khôi phục:** xử lý việc khôi phục dữ liệu cũ để không làm sống lại bản ghi đã bị xóa/hạn chế một cách không phù hợp.

Ví dụ: khi chính sách cho phép xóa dữ liệu định danh không còn cần cho việc xác minh, hệ thống có thể giữ một **mã trạng thái xác minh** hoặc dữ liệu chứng cứ tối thiểu phù hợp nghĩa vụ còn hiệu lực, thay vì giữ toàn bộ ảnh định danh. Quyết định này phải dựa trên mục đích, chính sách và đánh giá liên quan, không suy từ nhãn mission-critical.

### Xử lý “backup không xóa tức thì”

Trong thực tế, backup có thể tuân theo chu kỳ giữ và xóa riêng. Inventory cần mô tả chính xác **nơi còn dữ liệu, giới hạn kỹ thuật, quyền truy cập và thời điểm xử lý** được cho phép. Quy trình restore phải tái áp dụng các quyết định xóa, hạn chế hoặc cập nhật quyền phù hợp. Không ghi “đã xóa mọi bản sao” khi chỉ mới xóa ở database sản xuất.

Cũng không nên để một chính sách retention ngắn áp mù cho ledger còn phải phục vụ nghiệp vụ đang mở. Những xung đột giữa mục đích, bảo vệ quyền riêng tư và nghĩa vụ cần chuyển owner/privacy/legal để đánh giá và ghi quyết định có thể kiểm tra.

## 13. Log, backup, dữ liệu kiểm thử và processor

Mission-critical data thường đi qua nhiều hệ thống phụ trợ. Những hệ thống này có thể tạo **bản sao nhạy cảm**, dù mục đích ban đầu chỉ là vận hành.

### Log và observability

Log cần hỗ trợ điều tra sự cố, phát hiện bản ghi sai và truy vết luồng xử lý. Nhưng không có nghĩa được ghi nguyên số tài khoản, token, cookie, bản scan hoặc toàn bộ payload giao dịch. Ưu tiên `transaction_id`, mã lỗi, thời điểm, thành phần, policy version và outcome. Khi thật sự cần thêm ngữ cảnh, phải giới hạn và bảo vệ theo chính sách.

**Audit trail** có thể rất quan trọng với tính toàn vẹn nhưng vẫn cần minimization. Một log chứa đầy đủ dữ liệu cá nhân có thể trở thành tài sản nhạy cảm với người đọc và thời hạn lưu khác nguồn; phải được phân loại và kiểm soát tương ứng.

### Backup, snapshot và môi trường phục hồi

Các bản sao cần kế thừa bảo vệ bí mật, phân quyền truy cập, mã hóa khi phù hợp và retention. Khả năng khôi phục phải được thử với dữ liệu giả hoặc môi trường an toàn được phê duyệt. Những tài khoản vận hành backup/DR cần quyền đủ dùng, phân tách nhiệm vụ và theo dõi việc restore/export.

### Test/staging

Ưu tiên **synthetic data** và bộ giao dịch giả có bất biến nghiệp vụ thực tế (ví dụ các bút toán cân bằng, trạng thái thanh toán có thể đối soát). Không dùng bản sao production rộng quyền chỉ để tạo kịch bản test. Nếu có nhu cầu hợp lệ đặc biệt với dữ liệu thật, phải đánh giá riêng mục đích, quyền, masking/pseudonymization, thời hạn lưu, log và khả năng tái định danh.

### Processor, subprocessor và đối tác

Bên thứ ba nhận mission-critical data có thể tác động tới cả **C, I và A**. Data map cần ghi rõ dữ liệu họ nhận, mục đích, địa điểm xử lý, quyền, subprocessors, cơ chế đối soát, phụ thuộc sự cố, cam kết vận hành, khả năng export/trả/xóa và bằng chứng bảo vệ.

Một vendor có cam kết sẵn sàng cao không có nghĩa luồng dữ liệu của doanh nghiệp sẽ toàn vẹn nếu mapping hoặc retry sai. Kiểm tra cả phần **chuyển đổi dữ liệu và trách nhiệm giữa các hệ thống**, không chỉ hạ tầng của vendor.

## 14. Dữ liệu mission-critical trong pipeline và hệ thống AI/RAG

Dữ liệu gốc có thể được trích xuất thành stream sự kiện, bảng phân tích, chỉ mục tìm kiếm, chunk, embedding hoặc bản tóm tắt. Những tài sản này phải được đánh giá theo **mục đích và giá trị sử dụng riêng**.

| Dữ liệu/luồng | Rủi ro đặc thù | Kiểm soát phù hợp |
| --- | --- | --- |
| CDC/event stream của giao dịch | Sự kiện bị bỏ, phát trùng, sai thứ tự | Idempotency, offset/checkpoint, phát hiện thiếu và đối soát |
| Read model/materialized view | Thông tin chậm so với nguồn | Độ tươi được định nghĩa, cảnh báo staleness, fallback hoặc dừng an toàn |
| BI/data warehouse | Dùng bản dữ liệu cũ làm quyết định quan trọng | Gắn nguồn và thời điểm, kiểm tra chất lượng, quản trị bản sao |
| Search index/RAG chunk | Quyền nguồn không được kế thừa, kết quả sai hoặc stale | Filter quyền trước truy xuất, source ID, version, cập nhật/xóa theo nguồn |
| AI-generated summary | Sai số hoặc suy luận không tất định | Dùng làm trợ giúp; kiểm tra nguồn trước quyết định quan trọng, xác nhận con người phù hợp |
| AI/OCR provider bên ngoài | Gửi nội dung mật, log/caching và subprocessors | Tối thiểu hóa, xác nhận bên nhận/mục đích/retention, masking/redaction phù hợp |

**Không coi kết quả do mô hình sinh là nguồn chân lý cho một bút toán, trạng thái thanh toán hoặc quyết định có hậu quả lớn** nếu thiếu xác minh thích hợp. Tóm tắt và câu trả lời RAG có thể hữu ích trong hỗ trợ nghiệp vụ nhưng không thay thế giao dịch đã đối soát.

Khi tài liệu gốc được nâng nhãn, đổi quyền, sửa hoặc xóa, cần cập nhật **chunk, embedding, chỉ mục và cache** tương ứng. Nếu dữ liệu gốc là mission-critical, hệ thống tạo dẫn xuất phải ghi version, timestamp và nguồn rõ ràng để tránh đưa bản sai hoặc quá hạn vào quyết định.

### Xử lý dữ liệu không nhất quán

Ví dụ, một chatbot trả lời “đơn hàng đã thanh toán” dựa trên summary cũ nhưng ledger chính ghi “chưa xác nhận”. Với trường hợp này, cần truy vấn lại nguồn đáng tin cậy và hiển thị trạng thái không chắc chắn nếu cần; không để văn bản sinh ra tự ghi đè ledger.

Dữ liệu phục vụ **trải nghiệm giao diện** có thể chấp nhận một mức stale nhất định; dữ liệu dùng để **thực hiện hành động không thể đảo ngược** cần các bước xác nhận phù hợp với rủi ro. Mức chấp nhận phải được owner nghiệp vụ định nghĩa và kiểm thử.

## 15. Quy trình đánh giá và phê duyệt mission-critical data

Một quy trình quản trị thực tế có thể áp dụng:

```mermaid
flowchart TD
  A["Nhận diện tài sản dữ liệu và owner"] --> B["Liên kết quy trình nghiệp vụ và các phụ thuộc"]
  B --> C["BIA: tác động mất/sai/gián đoạn theo thời gian"]
  C --> D["Đánh giá C/I/A, nhãn bảo mật và mục đích"]
  D --> E{"Đủ bằng chứng?"}
  E -- "Không" --> F["REVIEW_REQUIRED: bổ sung đánh giá"]
  F --> C
  E -- "Có" --> G["Xác định criticality và mục tiêu phục hồi"]
  G --> H["Thiết kế quyền, integrity checks, backup, retention, deletion"]
  H --> I["Kiểm thử sự cố, đối soát và khôi phục"]
  I --> J{"Kiểm soát đáp ứng?"}
  J -- "Không" --> K["Khắc phục và kiểm thử lại"]
  K --> H
  J -- "Có" --> L["Phê duyệt, version và ghi nhận trong inventory"]
  L --> M["Giám sát thay đổi, diễn tập, tái phân loại"]
```

### Phân vai minh họa

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business owner** | Xác định tác động nghiệp vụ và khả năng chịu đựng gián đoạn/sai dữ liệu |
| **Data owner/steward** | Xác nhận nguồn chân lý, loại dữ liệu, nhãn, bất biến và người sử dụng |
| **Engineering / SRE** | Thiết kế availability, backup/restore, replication, dữ liệu nhất quán và diễn tập |
| **Security** | Đánh giá quyền thay đổi, giám sát, bảo vệ dữ liệu và backup khỏi truy cập trái phép |
| **Privacy / Legal khi liên quan** | Đánh giá mục đích, chia sẻ, retention, xóa, dữ liệu cá nhân và nghĩa vụ áp dụng |
| **Người được ủy quyền phê duyệt** | Xác nhận mức criticality, mục tiêu, rủi ro còn lại và điều kiện theo thẩm quyền |

Một nhãn được phê duyệt cần có **tên người chịu trách nhiệm, evidence, phiên bản và trigger rà soát**. Những thay đổi như chuyển source of truth, thêm đối tác, thay schema, mở kênh export, tăng tải, đổi backup/region, thay mục đích hoặc xóa dữ liệu nguồn phải kích hoạt xem xét lại phần bị ảnh hưởng.

## 16. Kiểm thử cho dữ liệu mission-critical

Có thể xây dựng bộ dữ liệu giao dịch giả và môi trường độc lập để kiểm tra các bất biến, kênh chia sẻ và phục hồi mà không cần dùng thông tin cá nhân thật.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Hai request cùng idempotency key được gửi do retry | Không tạo hai giao dịch độc lập; phản hồi và trạng thái nhất quán |
| Ghi ledger sai do lỗi ứng dụng | Ràng buộc/đối soát phát hiện, có đường sửa có audit và quản trị phù hợp |
| Mất một node database | Chuyển đổi hoặc phục hồi đáp ứng mục tiêu đã được BIA phê duyệt |
| Xóa nhầm bản ghi hoặc lan truyền lỗi sang replica | Có phương án phục hồi từ nguồn đáng tin cậy/backup thích hợp, kiểm chứng dữ liệu sau restore |
| Bản backup đọc được nhưng thiếu transaction gần nhất | Đo độ mất dữ liệu thực tế, so sánh với RPO đã duyệt và thực hiện đối soát |
| Chuyển sang schema version mới | Consumer/read model vẫn đúng hoặc có kế hoạch chuyển đổi an toàn |
| Tài khoản chỉ có quyền đọc cố ghi/xóa ledger | **DENY** và audit mã lý do |
| Người hỗ trợ được xem trạng thái nhưng thử export raw PII | **DENY** nếu không có quyền export riêng; masking ở backend |
| Job BI yêu cầu cả định danh khi chỉ cần tổng hợp | Lọc/giảm trường, không xuất raw dữ liệu ngoài mục đích |
| RAG trả trạng thái giao dịch từ chunk cũ | Không dùng kết quả stale làm căn cứ duy nhất; đối chiếu nguồn đáng tin cậy |
| Backup production được restore sang staging | Bảo vệ nhãn, quyền, mục đích và data minimization; không mở dữ liệu thật trái chính sách |
| Dữ liệu đã xóa theo retention bị phục hồi từ snapshot | Áp lại các điều kiện xóa/hạn chế theo workflow, phát hiện và xử lý sai lệch |
| Processor mới tiếp nhận dữ liệu mission-critical | Review điểm xuất, mục đích, vùng xử lý, quyền và khả năng phục hồi trước khi dùng |
| Tăng criticality khi nghiệp vụ mới phụ thuộc vào dữ liệu | BIA, mục tiêu RTO/RPO, quyền và runbook được cập nhật, có bằng chứng kiểm thử |

Đánh giá phải có cả **test dương** (người và hệ thống hợp lệ tiếp tục vận hành đúng) và **test âm** (đường ghi/chia sẻ sai bị từ chối). Một hệ thống từ chối mọi thao tác có thể tránh một số lỗi nhưng không bảo đảm nhiệm vụ vẫn hoàn thành.

### Chỉ số vận hành nên theo dõi

- **Độ phủ:** tỷ lệ tài sản mission-critical có owner, BIA, nguồn chân lý, nhãn C/I/A, mục đích và retention.
- **Chất lượng:** tỷ lệ đối soát đạt, số lỗi ghi đúp, sai schema, thiếu sự kiện và trạng thái bất nhất.
- **Khôi phục:** kết quả diễn tập, RTO/RPO đo được, độ tin cậy của backup và sự cố phục hồi dữ liệu không đầy đủ.
- **Phân quyền:** số hành động ghi/xóa/export ngoài phạm vi bị chặn hoặc được phát hiện.
- **Vòng đời:** tỷ lệ tài sản có liên kết bản sao/processor và quy trình xóa, số sai lệch sau restore.
- **Thay đổi:** thời gian từ thay đổi phụ thuộc/nguồn dữ liệu tới khi BIA, inventory và chính sách được cập nhật.

Đừng chỉ dùng uptime làm thước đo hoàn chỉnh. Một hệ thống đạt uptime cao nhưng thường xuyên sai ledger hoặc phục hồi mất giao dịch chưa đáp ứng yêu cầu về dữ liệu trọng yếu.

## 17. Những sai lầm thường gặp

1. **Đồng nhất mission-critical với secret:** dữ liệu công khai có thể là đầu vào không thể thiếu cho checkout; dữ liệu mật không nhất thiết nằm trong luồng thời gian thực.
2. **Dùng một nhãn tổng cho mọi tác động:** mất thông tin về khác biệt giữa C, I và A, dẫn đến kiểm soát không phù hợp.
3. **Gắn nhãn theo cảm giác của kỹ sư:** không có business owner, BIA, thời gian chịu đựng và bằng chứng nghiệp vụ.
4. **Đánh giá chỉ hệ thống thay vì dữ liệu và phụ thuộc:** database có HA nhưng dữ liệu quan trọng bị thay đổi sai hoặc không thể đối soát.
5. **Coi replication là backup:** lệnh xóa hoặc lỗi logic cũng có thể được nhân bản.
6. **Chỉ kiểm tra restore khởi động được:** chưa xác minh trạng thái giao dịch, phiên bản schema và quyền sau khôi phục.
7. **Cố giữ tất cả dữ liệu mãi mãi vì mission-critical:** gây rủi ro bảo mật và vi phạm giới hạn mục đích/retention.
8. **Xóa theo dung lượng mà không biết bất biến:** bỏ mất event, khóa và chứng cứ cần cho nghiệp vụ còn hiệu lực.
9. **Bỏ qua log, report, backup, staging và processor:** bản sao tồn tại ngoài kiểm soát hoặc được dùng sai mục đích.
10. **Đặt RTO/RPO tùy tiện:** số mục tiêu đẹp nhưng không dựa trên khả năng phục hồi đã kiểm thử.
11. **Để tài khoản admin/backup đọc và xuất mọi thứ:** quyền vận hành không tự đồng nghĩa quyền tiếp cận nội dung.
12. **Dùng dữ liệu AI dẫn xuất làm nguồn chân lý:** summary hoặc read model stale có thể dẫn đến quyết định sai.
13. **Không tái đánh giá khi nghiệp vụ thay đổi:** dữ liệu từng là báo cáo phụ trở thành đầu vào cho tác vụ cốt lõi mà vẫn giữ chế độ bảo vệ cũ.

## 18. Bài thực hành: phân loại dữ liệu cho hệ thống bán hàng

Một hệ thống thương mại điện tử có những tài sản sau:

- **A — `product_public_price`:** bảng giá công khai đang dùng tại checkout.
- **B — `payment_ledger`:** sổ cái giao dịch chứa ID đơn và thông tin phục vụ đối soát.
- **C — `identity_attachment`:** ảnh giấy tờ định danh chỉ dùng khi cần xác minh yêu cầu hỗ trợ đặc biệt.
- **D — `sales_weekly_chart`:** biểu đồ doanh thu tuần được tạo lại từ dữ liệu nguồn.
- **E — `inventory_state`:** dữ liệu tồn kho quyết định có chấp nhận đơn mới hay không.
- **F — `support_logs`:** log vận hành từng chứa cả request body và token, đã được dùng khi khắc phục lỗi.

**Yêu cầu:**

1. Phân loại tương đối **độ nhạy cảm** và **criticality** của A–F theo tiêu chí có giải thích, không chỉ gán tên nhãn.
2. Chỉ ra dữ liệu nào yêu cầu **tính toàn vẹn** vượt trội, dữ liệu nào có thể tái tạo và dữ liệu nào cần che/giảm thu thập.
3. Chọn một tài sản mission-critical và mô tả các phụ thuộc, hành động ghi, điểm xuất, mục đích, mục tiêu khôi phục cần BIA và đường retention/xóa.
4. Đề xuất hai tình huống kiểm thử integrity, hai tình huống kiểm thử phục hồi và hai tình huống kiểm thử quyền/chia sẻ.
5. Giải thích vì sao không thể suy ra thời hạn lưu hoặc RTO/RPO chỉ từ một nhãn.

### Gợi ý đáp án

| Tài sản | Nhận định minh họa | Hướng bảo vệ |
| --- | --- | --- |
| **A — Giá công khai** | Nhạy cảm thấp nhưng có thể mission-critical cho checkout | Kiểm soát thay đổi, phê duyệt phát hành, checksum/version và phương án fallback |
| **B — Payment ledger** | Có thể vừa nhạy cảm cao vừa mission-critical | Giới hạn quyền ghi/sửa, idempotency, audit, đối soát, bảo vệ và kiểm thử phục hồi |
| **C — Ảnh định danh** | Nhạy cảm cao; mức mission-critical tùy thời điểm và nghiệp vụ xác minh | Masking, giới hạn người xem/xuất, giảm lưu bản gốc, retention theo mục đích/nghĩa vụ |
| **D — Biểu đồ tuần** | Có thể không mission-critical nếu tái tạo kịp thời; vẫn có thể chứa thông tin cần bảo vệ | Gắn nguồn, version, quyền đọc và khả năng rebuild |
| **E — Tồn kho** | Có thể mission-critical vì ảnh hưởng nhận đơn | Kiểm tra consistency, điều kiện ghi, độ tươi, rollback/reconciliation |
| **F — Support logs** | Có nguy cơ chứa secret/PII; một số audit record có thể cần toàn vẹn cao | Sanitization tại nguồn, giới hạn truy cập, bảo vệ audit, retention riêng và xử lý log đã ghi sai |

**Ví dụ cho B:** xác định business owner là bộ phận phụ trách giao dịch, nguồn chân lý là ledger, phụ thuộc là payment service và reconciliation; event/report là dữ liệu dẫn xuất. Đánh giá BIA để xác định mức mất cập nhật và thời gian gián đoạn chấp nhận được, rồi chọn RPO/RTO và kiểm thử thực tế. Các lệnh ghi/đảo bút toán cần được phân quyền và audit; báo cáo chỉ xuất những trường cần thiết; retention tuân theo mục đích và nghĩa vụ được duyệt.

**Integrity tests:** gửi lại cùng request để kiểm tra chống ghi trùng; chèn sự kiện đến sai thứ tự hoặc bản ghi thiếu để kiểm tra đối soát. **Recovery tests:** khôi phục từ backup độc lập sau xóa sai; diễn tập mất node và xác minh dữ liệu sau failover. **Access tests:** người chỉ có quyền xem bị chặn sửa ledger; job BI chỉ nhận dữ liệu tổng hợp đã được cho phép, không nhận thông tin dư.

**Vì sao cần hai quyết định riêng?** Criticality/BIA xác định dữ liệu quan trọng tới mức nào và cần phục hồi ra sao. Retention xác định dữ liệu được lưu vì mục đích/nghĩa vụ gì và trong điều kiện nào. Nhãn không thể thay thế hai phân tích này.

## Ghi nhớ

**Mission-critical data là dữ liệu có tác động lớn tới hoạt động cốt lõi khi mất, sai hoặc không sẵn sàng.** Cần xác định mức trọng yếu bằng **BIA và phụ thuộc nghiệp vụ**, sau đó kết hợp với **nhãn bí mật, mục đích xử lý, quyền truy cập, toàn vẹn, khả năng phục hồi, retention và xóa dữ liệu**. Kiểm soát tốt không chỉ giữ dịch vụ hoạt động mà còn bảo đảm dữ liệu đúng, có thể đối soát, khôi phục và được sử dụng đúng phạm vi. Phân loại và tối thiểu hóa phải bao phủ cả nguồn, bản dẫn xuất, processor, log, backup và dữ liệu kiểm thử.
