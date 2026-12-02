# Tỷ lệ yêu cầu được xử lý đúng hạn

## 1. Vì sao cần đo đúng hạn khi thực hiện quyền riêng tư?

Một người yêu cầu doanh nghiệp cung cấp bản sao dữ liệu cá nhân đang lưu về họ. Một người khác muốn sửa thông tin sai, rút lại đồng ý đối với hoạt động dựa trên đồng ý hoặc yêu cầu xóa dữ liệu trong phạm vi áp dụng. Nhóm phụ trách có thể tiếp nhận hàng trăm yêu cầu qua ứng dụng, email, biểu mẫu và bộ phận chăm sóc khách hàng. Nếu không đo lường, tổ chức khó biết liệu người dùng có nhận được phản hồi đúng hạn hay một số yêu cầu bị bỏ quên trong hệ thống.

**Tỷ lệ yêu cầu được xử lý đúng hạn** là một chỉ số vận hành về khả năng hoàn tất các yêu cầu thuộc phạm vi theo dõi **trước hoặc đúng thời hạn áp dụng**. Chỉ số thường được gọi là *on-time request fulfillment rate* hoặc *on-time completion rate*. Trong bài này, đối tượng chủ yếu là các yêu cầu thực hiện **quyền của chủ thể dữ liệu (Data Subject Rights Requests – DSR/DSAR)** và các yêu cầu quyền riêng tư liên quan.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chương **Đo lường và cải tiến** sử dụng chỉ số này để kiểm chứng lời cam kết bảo vệ dữ liệu xuyên suốt vòng đời: thông báo minh bạch, tiếp nhận và thực hiện quyền của người dùng, giảm thu thập, quản lý chia sẻ, lưu giữ/xóa, Privacy by Design và theo dõi các biện pháp từ DPIA/PIA.

Một tỷ lệ cao là tín hiệu tích cực, nhưng **không tự chứng minh yêu cầu đã được xử lý đúng nội dung hoặc đúng luật**. Một yêu cầu xóa được đánh dấu “Đã xong” trong hai ngày có thể vẫn để dữ liệu tồn tại ở cache, nhà cung cấp hoặc bản sao lưu. Vì vậy, chỉ số đúng hạn phải đi cùng bằng chứng hoàn tất, chất lượng xử lý và quản lý tác động tới cá nhân.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Xây dựng định nghĩa KPI có tử số, mẫu số, phạm vi và thời điểm chốt đo rõ ràng.
- Phân biệt chỉ số theo **hạn đến trong kỳ** với chỉ số theo **yêu cầu đóng trong kỳ** và nhận ra cách đo che giấu yêu cầu quá hạn.
- Xác lập mốc tiếp nhận, hạn xử lý, gia hạn hoặc tạm dừng đồng hồ **chỉ khi được phép**, cùng bằng chứng quyết định.
- Thiết kế trạng thái, schema sự kiện, báo cáo và ví dụ truy vấn SQL an toàn cho dữ liệu yêu cầu quyền riêng tư.
- Phân tích backlog, độ trễ, tỷ lệ chất lượng và nguy cơ “làm đẹp” số liệu.
- Đề xuất hành động cải tiến có người chịu trách nhiệm và kiểm tra hiệu quả sau triển khai.

## 2. Chính xác đang đo “yêu cầu” nào?

Trước khi tính tỷ lệ, tổ chức phải xây dựng **danh mục yêu cầu thuộc phạm vi**. Những nhóm thường gặp:

| Nhóm yêu cầu | Ví dụ | Đặc điểm khi đo thời hạn |
| --- | --- | --- |
| Truy cập dữ liệu | Người dùng muốn biết hoặc nhận dữ liệu về mình | Cần xác minh người yêu cầu phù hợp; kết quả phải đủ phạm vi hợp lệ |
| Chỉnh sửa dữ liệu | Người dùng phản ánh thông tin liên hệ hoặc hồ sơ sai | Phải xét dữ liệu nguồn và các bản sao cần đồng bộ |
| Xóa dữ liệu | Người dùng yêu cầu xóa dữ liệu trong phạm vi quyền | Cần kiểm tra căn cứ giữ lại và đối soát các kho liên quan |
| Rút lại đồng ý | Người dùng ngừng một mục đích xử lý dựa trên đồng ý | Có thể cần chặn xử lý tiếp diễn ngay theo nghĩa vụ liên quan; khác với ngày đóng ticket |
| Hạn chế hoặc phản đối xử lý | Người dùng yêu cầu giới hạn một hoạt động | Phải xác định căn cứ và áp điều khiển tại các service liên quan |
| Các yêu cầu khác theo khu vực pháp lý | Di chuyển dữ liệu, phản hồi quyết định tự động, yêu cầu về thông báo | Quy tắc phạm vi, hạn và cách phản hồi có thể khác nhau |

Đối với mỗi nhóm, hãy ghi rõ **quy định áp dụng, căn cứ, đơn vị chịu trách nhiệm, hạn chính sách, điểm bắt đầu và tiêu chí hoàn tất**. Không dùng một thời hạn tưởng tượng chung cho mọi người dùng hoặc mọi quốc gia.

Một yêu cầu có thể chứa nhiều quyền, ví dụ “cung cấp dữ liệu và xóa tài khoản”. Phải chọn cách quản lý **một vụ việc có nhiều nhiệm vụ** hoặc **hai yêu cầu độc lập**, có quy tắc nhất quán để tránh đếm trùng hoặc bỏ sót. Cần có ID liên kết vụ việc và danh sách quyền tương ứng.

### Không được chỉ đo yêu cầu từ một kênh

Nếu KPI chỉ lấy dữ liệu từ biểu mẫu web mà bỏ email, tổng đài, thư giấy, ticket chuyển từ đối tác hoặc yêu cầu được tiếp nhận tại chi nhánh, báo cáo có thể rất đẹp dù tổ chức chưa xử lý nhiều yêu cầu thật. Quy trình intake cần tập hợp mọi **kênh hợp lệ** về hệ thống quản lý thống nhất, hoặc có đối soát và hợp nhất được kiểm chứng.

## 3. Định nghĩa KPI cơ bản và công thức

Với một **tập yêu cầu đủ điều kiện** được xác định trước và một **kỳ báo cáo**, công thức là:

\[
\text{Tỷ lệ đúng hạn (\%)} =
\frac{\text{Số yêu cầu hoàn tất hợp lệ không muộn hơn hạn}}
{\text{Tổng số yêu cầu đủ điều kiện trong tập đo}} \times 100
\]

Điều quan trọng nhất không phải dấu phép chia mà là **định nghĩa tập đo**. Đối với báo cáo vận hành thể hiện cả yêu cầu tồn đọng, bài này ưu tiên phương pháp **đo theo nhóm yêu cầu có hạn xử lý rơi vào kỳ (due-date cohort)**:

- **Mẫu số:** tất cả yêu cầu thuộc phạm vi KPI, có *hạn xử lý có hiệu lực* nằm trong kỳ báo cáo, tính cả yêu cầu còn mở và đã quá hạn.
- **Tử số:** các yêu cầu trong mẫu số có bằng chứng hoàn tất hợp lệ **trước hoặc đúng hạn có hiệu lực**.
- **Kỳ báo cáo:** ví dụ từ 00:00 ngày đầu tháng đến trước 00:00 ngày đầu tháng sau, theo múi giờ và quy tắc chuyển đổi đã quy định.
- **Ngày chốt quan sát (as-of):** thời điểm dữ liệu đủ hoàn chỉnh để đánh giá kỳ đó, thường không sớm hơn lúc kỳ kết thúc và phải ghi rõ nếu có dữ liệu đến muộn.
- **Hạn có hiệu lực:** hạn được tính từ chính sách, căn cứ áp dụng, ngày bắt đầu hợp lệ, và các gia hạn hoặc tạm dừng **được phép, có bằng chứng**.

### Ví dụ tính cho kỳ tháng giả định

Giả sử trong tháng có **12 yêu cầu đủ điều kiện với hạn đến trong kỳ**:

| Trạng thái khi chốt kỳ | Số lượng | Được tính đúng hạn? |
| --- | ---: | --- |
| Hoàn tất hợp lệ trước hoặc đúng hạn | 9 | Có |
| Hoàn tất nhưng sau hạn | 1 | Không |
| Chưa hoàn tất và đã đến hạn | 2 | Không |
| **Tổng** | **12** | |

Khi đó, tỷ lệ đúng hạn là **9 / 12 × 100 = 75%**.

Điều kiện quan trọng: hai yêu cầu đang mở **vẫn ở mẫu số**. Nếu chỉ chia cho mười yêu cầu đã đóng, tỷ lệ sẽ trở thành 9/10 = 90% và che mất yêu cầu chưa xử lý. Cả hai tỷ lệ có thể được báo cáo cho hai mục đích khác nhau, nhưng phải đặt tên chính xác; không gọi chúng là cùng một KPI.

## 4. Ba cách chọn cohort và sự khác biệt

| Cách chọn tập đo | Mẫu số | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Due-date cohort (khuyến nghị cho đúng hạn)** | Yêu cầu đủ điều kiện có hạn đến trong kỳ | Bao gồm yêu cầu còn mở và quá hạn, phản ánh cam kết đến hạn | Cần hạn có hiệu lực và snapshot lịch sử đáng tin |
| **Completion cohort** | Yêu cầu hoàn tất trong kỳ | Hữu ích khi phân tích chất lượng xử lý của công việc đã xong | Bỏ qua backlog còn mở; dễ tạo tỷ lệ cao giả |
| **Received cohort** | Yêu cầu tiếp nhận trong kỳ | Hữu ích theo dõi vòng đời của từng lô yêu cầu đến | Chưa đánh giá đủ nếu nhiều yêu cầu còn trong hạn; phải đợi lô trưởng thành |

Không trộn mẫu số theo “nhận trong tháng” với tử số “hoàn tất trong tháng” nếu chưa đảm bảo chúng thuộc cùng một cohort. Một yêu cầu nhận cuối tháng và xử lý đầu tháng sau có thể hoàn toàn đúng hạn nhưng sẽ bị xem là thất bại nếu công thức nhầm.

Một phương án phân tích sâu là **cohort nhận theo tuần/tháng được theo dõi đến khi mọi yêu cầu trong lô đến hạn**. Đây là chỉ số bổ trợ để tìm vấn đề của quy trình intake. Nó không thay thế tỷ lệ đúng hạn theo hạn đến trong kỳ trong báo cáo vận hành thông thường.

## 5. Bắt đầu đếm và tính thời hạn theo quy tắc nào?

Một KPI đáng tin phải có **quy tắc tính deadline có phiên bản**, không chỉ một trường dueDate được nhân viên gõ tự do.

### 5.1. Những mốc cần phân biệt

- **receivedAt:** thời điểm tổ chức tiếp nhận yêu cầu qua kênh hợp lệ theo định nghĩa áp dụng.
- **registeredAt:** thời điểm yêu cầu được ghi vào hệ thống quản lý.
- **identityVerificationRequestedAt / identityVerifiedAt:** thời điểm yêu cầu/xác minh danh tính phù hợp, khi cần.
- **validityAssessedAt:** thời điểm xác định phạm vi yêu cầu và căn cứ xử lý.
- **baseDueAt:** hạn ban đầu theo chính sách đã được phê duyệt.
- **effectiveDueAt:** hạn có hiệu lực sau khi áp các gia hạn hoặc điều chỉnh hợp lệ.
- **completedAt:** thời điểm hoàn tất nghĩa vụ trong phạm vi theo định nghĩa đã duyệt, có bằng chứng.
- **closedAt:** thời điểm đóng ticket hành chính, có thể khác completedAt.

**Không tự mặc định** đồng hồ pháp lý bắt đầu sau khi “đăng ký vào hệ thống” hoặc sau khi xác minh danh tính. Quy tắc bắt đầu, dừng, gia hạn và thời hạn phản hồi phụ thuộc luật và loại yêu cầu. Phải được xác định bởi nhóm phụ trách chính sách/pháp lý, rồi mã hóa thành quy tắc nhất quán.

### 5.2. Gia hạn và tạm dừng đồng hồ

Một số quy định hoặc loại yêu cầu có thể cho phép kéo dài thời hạn hoặc có cách xử lý riêng khi cần xác minh bổ sung. Điều đó **không có nghĩa** mọi tổ chức đều được “pause SLA” bất kỳ lúc nào hoặc kéo dài do thiếu nhân sự.

Mỗi thay đổi hạn phải có:

1. **Căn cứ cụ thể:** quy tắc/chính sách nào cho phép, với loại yêu cầu và khu vực nào.
2. **Sự kiện kích hoạt:** vì sao cần gia hạn hoặc điều chỉnh mốc.
3. **Mốc trước và sau:** baseDueAt, effectiveDueAt, ngày thay đổi.
4. **Phê duyệt hoặc kiểm tra:** người/vai trò có thẩm quyền, phiên bản policy.
5. **Thông báo:** nếu quy định yêu cầu, người dùng được báo khi nào và bằng cách nào.
6. **Lịch sử bất biến phù hợp:** không ghi đè im lặng để xóa dấu quá hạn.

Không cho phép hệ thống tự đặt lại deadline mỗi khi chuyển người phụ trách, reopen ticket, gửi email xin bổ sung thông tin hoặc đổi workflow nếu chính sách không cho phép.

### 5.3. Múi giờ, ngày làm việc và các trường hợp biên

Cần định nghĩa cách tính theo ngày lịch, ngày làm việc hoặc khoảng thời gian theo quy định áp dụng; xác định múi giờ, cách xử lý cuối tuần, ngày nghỉ và thay đổi giờ địa phương. Nếu lưu thời điểm kỹ thuật, nên lưu **UTC với timestamp có timezone**, đồng thời lưu thông tin quy tắc pháp lý hoặc múi giờ dùng để tính ngày đến hạn.

Ví dụ, yêu cầu tiếp nhận lúc 23:50 giờ địa phương và yêu cầu tiếp nhận lúc 00:10 hôm sau có thể thuộc hai ngày pháp lý khác nhau. Chuyển đổi tất cả về UTC để lưu không tự quyết định cách xác định hạn theo luật. Phải kiểm thử cả trường hợp ở ranh giới ngày.

## 6. “Hoàn tất” phải có tiêu chuẩn nghiệp vụ

Một yêu cầu không nên được tính đúng hạn chỉ vì nhân viên bấm nút **Close** trước hạn.

| Loại yêu cầu | Điều kiện hoàn tất minh họa | Điều chưa đủ |
| --- | --- | --- |
| Truy cập | Đã xác minh phù hợp, xác định phạm vi và cung cấp phản hồi/dữ liệu đúng nghĩa vụ theo kênh an toàn | Chỉ xuất file trên hệ thống nội bộ chưa gửi tới người yêu cầu |
| Chỉnh sửa | Đã xác minh phạm vi, sửa dữ liệu nguồn và xử lý các bản sao cần thiết theo chính sách | UI hiện đúng nhưng hệ thống downstream vẫn dùng dữ liệu sai |
| Xóa | Đã hoàn tất các bước xóa/hạn chế/ngoại lệ theo nghĩa vụ và có đối soát cần thiết | Tài khoản chỉ bị ẩn, cache hoặc vendor vẫn có bản sao không được kiểm soát |
| Rút lại đồng ý | Hoạt động liên quan đã dừng theo phạm vi nghĩa vụ; cập nhật lựa chọn ở các đường phát sự kiện | Chỉ thay icon hoặc ẩn banner |
| Hạn chế/phản đối | Quyết định có căn cứ, các service liên quan nhận và thực thi thay đổi | Ticket đóng nhưng một microservice chưa áp trạng thái |
| Phản hồi từ chối có căn cứ | Quy trình đánh giá hoàn tất, có phản hồi hợp lệ theo yêu cầu áp dụng | Chỉ đánh dấu rejected mà không có lý do/quy trình phản hồi |

Không nhất thiết mọi yêu cầu “không thể đáp ứng toàn bộ” đều là thất bại: một **từ chối hợp lệ, đúng thủ tục và được thông báo đúng hạn** có thể là cách hoàn tất nghĩa vụ đối với trường hợp cụ thể. Phải có mã kết quả riêng, không nhập chung với “không xử lý” hoặc “không còn trong phạm vi”.

Nếu có yêu cầu bị đóng sai hoặc phát hiện việc xóa thực tế chưa hoàn tất, cần cơ chế **sửa lại completedAt / trạng thái hoàn tất với audit trail**, tính lại KPI các kỳ bị ảnh hưởng và ghi rõ phiên bản báo cáo; không xóa lịch sử để giữ tỷ lệ cao.

## 7. Xây dựng mô hình trạng thái yêu cầu

Một hệ thống quản lý quyền riêng tư nên phân biệt trạng thái xử lý nghiệp vụ và trạng thái đo KPI.

~~~mermaid
flowchart TD
    A[Tiếp nhận qua kênh hợp lệ] --> B[Đăng ký và phân loại]
    B --> C{Cần xác minh / làm rõ?}
    C -->|Có| D[Yêu cầu xác minh phù hợp]
    D --> E[Đánh giá và thực hiện quyền]
    C -->|Không| E
    E --> F{Cần xử lý qua nhiều hệ thống?}
    F -->|Có| G[DB / cache / vendor / các service]
    G --> H[Đối soát kết quả]
    F -->|Không| H
    H --> I{Đã đáp ứng điều kiện hoàn tất?}
    I -->|Không| E
    I -->|Có| J[Phản hồi phù hợp và ghi completedAt]
    J --> K[Đóng ticket hành chính]
    B -.-> L[Theo dõi deadline và cảnh báo]
    E -.-> L
    L -.-> M[Cảnh báo gần hạn / quá hạn]
~~~

Sơ đồ minh họa **luồng xử lý**, không tự xác định thời điểm pháp lý bắt đầu hoặc dừng đồng hồ. Dù chờ người yêu cầu bổ sung thông tin, hệ thống vẫn cần quản lý deadline đúng quy tắc và có khả năng nâng cấp xử lý khi sắp quá hạn.

### Trạng thái khuyến nghị

| Trạng thái | Ý nghĩa | Nguyên tắc đo |
| --- | --- | --- |
| RECEIVED | Đã tiếp nhận, đang phân loại | Không được bỏ khỏi dashboard do chưa được phân công |
| VERIFICATION_PENDING | Cần bước xác minh được cho là cần thiết | Vẫn theo dõi hạn; chỉ điều chỉnh nếu có căn cứ |
| IN_PROGRESS | Đang thu thập, sửa, xóa hoặc phản hồi | Có owner và nhắc hạn |
| WAITING_DEPENDENCY | Chờ nhóm nội bộ hoặc bên xử lý | Không mặc định tạm dừng đồng hồ |
| COMPLETED | Đã đạt tiêu chí hoàn tất có bằng chứng | Dùng completedAt hợp lệ để tính đúng hạn |
| REOPENED | Kết quả cũ cần xem lại, ví dụ dữ liệu chưa xóa đủ | Đánh giá lại điều kiện hoàn tất và hiệu chỉnh số liệu |
| WITHDRAWN | Người yêu cầu rút lại yêu cầu nếu có hiệu lực | Xử lý mẫu số theo policy rõ ràng, không mặc định xóa dấu vết |
| NOT_IN_SCOPE | Đã đánh giá có căn cứ rằng không thuộc tập đo | Ghi lý do, người duyệt, không dùng để che quá hạn |

Không được tự động loại các yêu cầu khó hoặc quá hạn bằng cách chuyển sang NOT_IN_SCOPE. Mọi thay đổi phân loại sau khi đến hạn phải có khả năng kiểm toán và cần đánh giá ảnh hưởng tới các báo cáo đã công bố.

## 8. Ví dụ schema dữ liệu phục vụ đo lường

Một bảng dữ liệu tối thiểu phục vụ KPI có thể chứa:

~~~json
{
  "requestRef": "dsr-2026-042",
  "rightType": "erasure",
  "intakeChannel": "web_form",
  "policyVersion": "dsr-policy-v4",
  "jurisdictionCode": "policy-region-A",
  "receivedAt": "2026-11-01T09:00:00Z",
  "baseDueAt": "2026-11-20T17:00:00Z",
  "effectiveDueAt": "2026-11-24T17:00:00Z",
  "deadlineAdjustmentRef": "extension-017",
  "metricEligible": true,
  "completedAt": "2026-11-24T13:00:00Z",
  "completionOutcome": "fulfilled",
  "evidenceRef": "restricted-evidence-42",
  "ownerTeam": "privacy-operations",
  "metricAsOf": "2026-12-01T00:00:00Z"
}
~~~

Mọi giá trị và ngày trong JSON chỉ là **minh họa**. Việc thay đổi từ baseDueAt sang effectiveDueAt phải được giải thích bằng căn cứ và quyết định hợp lệ; không được suy luận rằng bất kỳ yêu cầu nào cũng có quyền gia hạn như ví dụ.

### Trường nào thực sự cần cho KPI?

| Trường | Dùng để làm gì? | Lưu ý quyền riêng tư |
| --- | --- | --- |
| requestRef | Đối soát kết quả và truy vết vụ việc | Là mã có thể liên kết với cá nhân; không công khai nếu không cần |
| rightType / policyVersion | Phân nhóm và giải thích cách tính hạn | Dùng giá trị allowlist, tránh ghi mô tả tự do |
| receivedAt / effectiveDueAt / completedAt | Tính SLA/KPI và điều tra chậm trễ | Timestamp cũng có thể tiết lộ hành vi; giới hạn quyền |
| metricEligible / exclusionReasonCode | Kiểm soát mẫu số, chống loại trừ tùy tiện | Có lịch sử phê duyệt và rà soát |
| completionOutcome / evidenceRef | Kiểm tra hoàn tất hợp lệ | Không sao chép dữ liệu thực của yêu cầu vào báo cáo |
| ownerTeam / dependencyCode | Phân tích quy trình và nâng cấp xử lý | Chỉ báo cáo theo nhóm đủ lớn, tránh xếp hạng cá nhân thiếu ngữ cảnh |
| requesterIdentity / requestBody | Có thể cần cho workflow thực hiện quyền | **Không cần nằm trong bảng tổng hợp KPI**; tách khỏi kho chỉ số |

Tổ chức nên tách **kho xử lý DSAR** chứa thông tin cá nhân cần bảo vệ khỏi **kho dữ liệu đo lường** chỉ có trường tối thiểu. Đừng sao chép email, hồ sơ, giấy tờ, nội dung yêu cầu hoặc tập dữ liệu người dùng vào dashboard chỉ để tính tỷ lệ.

## 9. SQL: tính tỷ lệ đúng hạn theo hạn đến trong kỳ

Giả định dữ liệu đã được chuẩn hóa trong bảng PostgreSQL \`privacy_requests\`:

- \`request_id\`: khóa bản ghi;
- \`effective_due_at\`: \`timestamptz\`, được tính theo policy được phê duyệt;
- \`completed_at\`: thời điểm hoàn tất nghiệp vụ hợp lệ, hoặc \`NULL\` nếu chưa xong;
- \`metric_eligible\`: kết quả phân loại đủ điều kiện theo quy tắc có kiểm toán.

Truy vấn minh họa:

~~~sql
-- :period_start, :period_end, :as_of được truyền qua prepared parameters.
-- Chốt kỳ theo [period_start, period_end) để không đếm trùng ranh giới.
-- Điều kiện tiền đề của báo cáo chốt kỳ: :as_of >= :period_end.
WITH due_cohort AS (
    SELECT
        request_id,
        effective_due_at,
        completed_at,
        CASE
            WHEN completed_at IS NOT NULL
             AND completed_at <= effective_due_at
             AND completed_at <= :as_of
            THEN 1 ELSE 0
        END AS on_time
    FROM privacy_requests
    WHERE metric_eligible = TRUE
      AND effective_due_at >= :period_start
      AND effective_due_at < :period_end
)
SELECT
    COUNT(*) AS eligible_due,
    COALESCE(SUM(on_time), 0) AS completed_on_time,
    COUNT(*) - COALESCE(SUM(on_time), 0) AS not_completed_on_time,
    ROUND(
        100.0 * COALESCE(SUM(on_time), 0)
        / NULLIF(COUNT(*), 0),
        2
    ) AS on_time_rate_pct
FROM due_cohort;
~~~

**Diễn giải kỹ thuật:**

1. Query tính theo **hạn có hiệu lực**, không theo ngày đóng ticket.
2. Yêu cầu chưa hoàn tất có \`completed_at IS NULL\`, vì vậy vẫn ở mẫu số nhưng không ở tử số.
3. Yêu cầu hoàn tất sau hạn vẫn ở mẫu số và bị tính là **không đúng hạn**.
4. \`NULLIF(COUNT(*), 0)\` tránh chia cho 0; khi kỳ không có yêu cầu đủ điều kiện, kết quả nên hiển thị **N/A**, không tự mặc định 100%.
5. Mốc \`:as_of\` và kỳ báo cáo phải được ghi lại để kết quả có thể tái hiện.

**Giới hạn quan trọng:** truy vấn trên đọc trạng thái hiện tại, không tự tái hiện lịch sử nếu hồ sơ bị sửa hoặc thay hạn sau khi chốt. Muốn báo cáo theo thời điểm chính xác, phải dùng **snapshot có phiên bản hoặc bảng sự kiện lịch sử**, bảo đảm việc cập nhật completedAt, điều kiện đủ mẫu và gia hạn đều được kiểm toán. Truy vấn cũng giả định \`completed_at\` chỉ được ghi sau khi điều kiện hoàn tất thực sự đạt; nó không tự chứng minh việc xóa dữ liệu ở bên thứ ba.

### Kỳ không có yêu cầu đủ điều kiện

Với mẫu số bằng 0, không nên báo cáo “100% đúng hạn”, vì hệ thống chưa xử lý yêu cầu nào trong cohort đó. Nên ghi **N/A (0 yêu cầu đến hạn)**, đồng thời hiển thị số yêu cầu đã tiếp nhận và backlog để người đọc hiểu quy mô.

## 10. Những chỉ số bổ trợ không thể bỏ qua

**Một KPI đúng hạn cao nhưng backlog tăng mạnh hoặc chất lượng phản hồi giảm** không phản ánh hoạt động quyền riêng tư tốt. Bộ chỉ số nên có:

| Chỉ số | Định nghĩa ngắn | Cảnh báo khi nào? |
| --- | --- | --- |
| Số yêu cầu tiếp nhận | Số yêu cầu hợp lệ qua mọi kênh trong kỳ | Tăng đột biến vượt năng lực xử lý |
| Số yêu cầu đến hạn | Mẫu số của due-date cohort | Tăng mạnh hoặc thay đổi theo quyền/khu vực |
| **Tỷ lệ đúng hạn** | Hoàn tất hợp lệ trong hạn / toàn bộ yêu cầu đến hạn | Giảm hoặc chênh lớn giữa các nhóm |
| **Backlog còn mở** | Yêu cầu chưa hoàn tất tại thời điểm quan sát | Tăng liên tục qua nhiều kỳ |
| **Backlog quá hạn** | Yêu cầu còn mở mà hạn đã qua | Dù tỷ lệ đã đóng tốt vẫn còn nhiều hồ sơ bị bỏ quên |
| Số ngày quá hạn lớn nhất | Mức trễ của hồ sơ còn mở lâu nhất | Có trường hợp cá nhân bị ảnh hưởng kéo dài |
| P50/P90 thời gian xử lý | Trung vị và phân vị cao của thời gian xử lý | Đuôi phân phối lớn, một nhóm yêu cầu bị chậm |
| Tỷ lệ phải xử lý lại | Hoàn tất bị mở lại vì sai hoặc thiếu | Có nguy cơ đóng ticket sớm để đạt KPI |
| Tỷ lệ điều chỉnh hạn | Số yêu cầu có gia hạn/điều chỉnh hợp lệ | Tăng bất thường có thể che thiếu năng lực |
| Tỷ lệ loại khỏi mẫu | Yêu cầu bị phân loại ngoài phạm vi | Tăng sau gần hạn có thể là dấu hiệu làm sai mẫu |
| Tỷ lệ hoàn tất có bằng chứng | Yêu cầu hoàn tất và đạt tiêu chí chứng cứ theo kiểm tra | Kết quả kịp thời nhưng không kiểm chứng được |
| Tỷ lệ xử lý ở bên nhận | Yêu cầu cần bên thứ ba và có xác nhận hoàn tất trong phạm vi | Phụ thuộc vendor thường làm chậm thực hiện quyền |

**P50/P90** nói về phân phối độ trễ, không tương đương tỷ lệ đúng hạn. P90 là mức thời gian mà khoảng 90% quan sát có thời gian xử lý không vượt quá (theo cách tính phân vị cụ thể). Với nhóm yêu cầu rất nhỏ, nên hiển thị số lượng và tránh diễn giải quá mức các phân vị.

### Phân nhóm có kiểm soát

Để tìm nguyên nhân, có thể phân theo \`rightType\`, kênh nhận, nhóm xử lý, khu vực chính sách và sự phụ thuộc vendor. Nhưng **không nên công khai dashboard chi tiết về dữ liệu sức khỏe, trạng thái trẻ em, nội dung yêu cầu hay cá nhân yêu cầu**. Nhóm nhỏ có thể cho phép suy luận danh tính hoặc hoàn cảnh riêng tư; cần gộp nhóm hoặc hạn chế truy cập.

## 11. Những cách “làm đẹp” KPI cần phòng tránh

| Hành vi có vấn đề | Vì sao sai lệch? | Biện pháp kiểm soát |
| --- | --- | --- |
| Chỉ tính yêu cầu đã đóng | Bỏ qua backlog quá hạn | Dùng due-date cohort cho KPI chính |
| Đổi \`receivedAt\` thành ngày nhập ticket | Rút ngắn giả tạo thời gian xử lý | Ghi mốc từ kênh nhận gốc và đối soát |
| Đổi deadline vì thiếu nhân lực | Giảm số hồ sơ “trễ” trên giấy | Chỉ điều chỉnh có căn cứ, phê duyệt và audit |
| Đóng ticket khi đã gửi email xác nhận tiếp nhận | Chưa thực hiện quyền mà ghi “hoàn tất” | Có điều kiện completion theo loại yêu cầu |
| Chuyển yêu cầu khó sang “không hợp lệ” | Loại khỏi mẫu mà không có căn cứ | Review độc lập, reason code và chỉ số exclusion |
| Chia nhỏ hoặc gộp vụ việc tùy ý | Thay đổi mẫu số để tăng tỷ lệ | Quy tắc dedup/split versioned và audit |
| Xóa/ghi đè hồ sơ quá hạn | Mất dấu nghĩa vụ chưa thực hiện | Sự kiện trạng thái có lịch sử, hạn chế quyền sửa |
| Báo cáo chỉ thời điểm trước khi các hồ sơ đến hạn | Mẫu số chưa trưởng thành | Chốt sau kỳ đủ điều kiện, ghi rõ as-of |
| Chỉ kiểm tra hệ thống chính | Bỏ dữ liệu ở cache, backup, vendor | Bằng chứng đầu cuối và tiêu chí đóng theo quyền |
| Chỉ xem mức trung bình toàn công ty | Che nhóm yêu cầu rất chậm | Phân nhóm thích hợp và theo dõi trường hợp quá hạn lâu |

Nguyên tắc đo lường tốt là **khuyến khích thực hiện quyền của cá nhân nhanh và đúng**, không khuyến khích nhân viên đổi trạng thái hoặc bỏ qua kiểm chứng để tăng phần trăm.

## 12. Độ tin cậy của dữ liệu nguồn

Không thể có KPI đáng tin khi hệ thống tiếp nhận yêu cầu và dữ liệu trạng thái thiếu nhất quán.

### Kiểm tra chất lượng dữ liệu

1. **Đầy đủ intake:** có đối soát email, form, tổng đài và luồng đối tác hay không?
2. **ID duy nhất:** có đếm hai lần cùng một yêu cầu chuyển kênh, hay gộp nhầm hai quyền khác nhau?
3. **Mốc thời gian:** timestamp có timezone, nguồn đáng tin và đúng thứ tự nghiệp vụ không?
4. **Policy:** có \`policyVersion\` và vùng áp dụng hay mọi hạn được đặt thủ công?
5. **Gia hạn:** có căn cứ, thẩm quyền và bản ghi trước/sau không?
6. **CompletedAt:** có bằng chứng phản hồi và thực thi, hay chỉ là thời điểm ticket được đóng?
7. **Trạng thái reopen:** có làm thay đổi kết luận hoàn tất và báo cáo quá khứ không?
8. **Đường chia sẻ:** các service và vendor có gửi tín hiệu hoàn thành chính xác không?
9. **Dữ liệu mất/trễ:** sự kiện phát sinh muộn, retry hoặc đồng bộ không đều được giải quyết thế nào?
10. **Phân quyền sửa dữ liệu đo lường:** ai được phép đổi trường thời hạn và trạng thái; có audit không?

### Quy tắc kiểm tra bất biến

Ví dụ một số quy tắc dữ liệu cần bật cảnh báo khi vi phạm:

~~~text
requestRef != null
receivedAt != null
effectiveDueAt != null for metric-eligible requests
completedAt == null OR completedAt >= receivedAt (trừ ngoại lệ được xác minh)
effectiveDueAt change -> MUST have approved adjustment event
metricEligible change -> MUST have reason + actor + timestamp
COMPLETED -> MUST have completion evidence and outcome
REOPENED -> MUST trigger completeness review / KPI correction assessment
~~~

Những quy tắc trên là khung kiểm tra kỹ thuật. Mốc thời gian nhận yêu cầu và tính hạn phải lấy theo chính sách đúng luật; không được sửa dữ liệu thực để ép khớp bất biến khi chính quy tắc chưa phản ánh tình huống hợp lệ.

## 13. Kiến trúc đo lường bảo vệ quyền riêng tư

Không nên đưa toàn bộ nội dung yêu cầu và dữ liệu cá nhân vào kho BI chỉ để dựng biểu đồ tỷ lệ đúng hạn.

~~~mermaid
flowchart LR
    A[Web/email/support intake] --> B[DSAR Case Management]
    B --> C[Policy Engine: deadline có phiên bản]
    B --> D[Hệ thống thực hiện quyền]
    D --> E[DB/cache/vendor và các nơi có dữ liệu]
    E --> F[Evidence reconciliation]
    F --> B
    B --> G[Metric event/outbox tối thiểu]
    C --> G
    G --> H[Kho KPI giới hạn trường]
    H --> I[Dashboard tổng hợp theo quyền]
    H --> J[Alert gần hạn / quá hạn]
~~~

### Phân tách trách nhiệm

- **DSAR Case Management:** bảo vệ thông tin yêu cầu và danh tính người dùng, ghi trạng thái nghiệp vụ.
- **Policy Engine:** tính và phiên bản hóa deadline theo loại quyền/khu vực/quy định.
- **Hệ thống thực hiện quyền:** thực hiện truy cập, sửa, xóa, hạn chế hoặc dừng thu thập trong các hệ thống liên quan.
- **Evidence reconciliation:** xác nhận điều kiện hoàn tất bằng trạng thái các kho và bên nhận.
- **KPI store:** chỉ chứa ID tham chiếu, loại quyền, deadline, kết quả, trạng thái, nhóm phụ trách; hạn chế dữ liệu nhạy cảm.
- **Dashboard:** xem thống kê phù hợp vai trò; kiểm soát nhóm nhỏ và yêu cầu tra cứu vụ việc cá nhân.

Nếu cần điều tra một yêu cầu quá hạn, người có thẩm quyền truy cập lại **hồ sơ nguồn** thông qua quy trình kiểm soát, không đưa hàng loạt request body lên dashboard toàn bộ tổ chức.

## 14. Java: tính đúng hạn dựa trên chính sách đã được phê duyệt

Ví dụ Java sau **không tính deadline từ luật**; nó chỉ phân loại đúng hạn khi nhận được \`effectiveDueAt\` đã được tính hợp lệ và \`completedAt\` được xác nhận. Điều này giữ trách nhiệm giải thích quy tắc tính hạn ở tầng policy chuyên trách.

~~~java
import java.time.Instant;
import java.util.Objects;

public record RequestMetric(
    String requestRef,
    Instant effectiveDueAt,
    Instant completedAt,
    boolean eligible
) {}

public final class OnTimeClassifier {
    private OnTimeClassifier() {}

    public static boolean isOnTime(RequestMetric metric, Instant asOf) {
        Objects.requireNonNull(metric, "metric");
        Objects.requireNonNull(asOf, "asOf");
        if (!metric.eligible()) {
            return false; // Không đưa vào tử/mẫu ở tầng tổng hợp.
        }
        Instant due = Objects.requireNonNull(
            metric.effectiveDueAt(), "effectiveDueAt");
        Instant completed = metric.completedAt();
        return completed != null
            && !completed.isAfter(due)
            && !completed.isAfter(asOf);
    }
}
~~~

### Kiểm thử Java với các trường hợp biên

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Instant;

class OnTimeClassifierTest {
    private static final Instant DUE =
        Instant.parse("2026-11-30T00:00:00Z");
    private static final Instant AS_OF =
        Instant.parse("2026-12-01T00:00:00Z");

    @Test
    void completedExactlyAtDeadlineIsOnTime() {
        RequestMetric req = new RequestMetric(
            "test-001", DUE, DUE, true);
        assertTrue(OnTimeClassifier.isOnTime(req, AS_OF));
    }

    @Test
    void completedOneSecondAfterDeadlineIsLate() {
        RequestMetric req = new RequestMetric(
            "test-002", DUE, DUE.plusSeconds(1), true);
        assertFalse(OnTimeClassifier.isOnTime(req, AS_OF));
    }

    @Test
    void unresolvedRequestIsNotOnTime() {
        RequestMetric req = new RequestMetric(
            "test-003", DUE, null, true);
        assertFalse(OnTimeClassifier.isOnTime(req, AS_OF));
    }

    @Test
    void notYetObservedCompletionDoesNotCount() {
        RequestMetric req = new RequestMetric(
            "test-004", DUE, DUE.minusSeconds(1), true);
        assertFalse(OnTimeClassifier.isOnTime(req, DUE.minusSeconds(2)));
    }
}
~~~

**Giới hạn:** những đoạn mã trên chỉ minh họa cách phân loại, không tự kiểm tra căn cứ gia hạn, điều kiện hoàn tất, snapshot lịch sử, rút lại yêu cầu hoặc nghĩa vụ pháp lý. Tầng tổng hợp cần lọc \`eligible\`, xác định cohort và xử lý trường hợp mẫu số bằng 0. Test không được diễn giải như chứng nhận hệ thống tuân thủ luật.

## 15. Thiết kế dashboard và cảnh báo có thể hành động

Một dashboard hữu ích không chỉ hiển thị số phần trăm lớn. Với mỗi kỳ, nên trình bày:

| Thành phần | Hiển thị khuyến nghị |
| --- | --- |
| Tỷ lệ đúng hạn | % + tử số/mẫu số + kỳ theo due cohort + ngày chốt |
| Quy mô | Số đến hạn, số tiếp nhận, số hoàn tất, số còn mở |
| Quá hạn | Số đang quá hạn, số ngày quá hạn lớn nhất, nhóm chịu trách nhiệm |
| Phân phối | P50/P90 thời gian xử lý và mức chênh theo nhóm quyền |
| Chất lượng | Số yêu cầu reopen, không có bằng chứng hoàn tất, phản hồi khiếu nại |
| Quy trình | Tỷ lệ cần xác minh bổ sung, chờ vendor, các lần gia hạn có căn cứ |
| Xu hướng | Các kỳ liên tiếp, thay đổi định nghĩa và phiên bản chính sách |
| Độ tin cậy | Số case chưa đủ dữ liệu, trạng thái đồng bộ và ngoại lệ |

**Hướng dẫn cảnh báo sớm:** với mỗi yêu cầu đang mở, hệ thống có thể tính thời gian còn lại đến \`effectiveDueAt\`, phát cảnh báo theo mức ưu tiên hoặc theo tỷ lệ thời gian còn lại. Mốc cảnh báo cụ thể phải được lựa chọn theo năng lực vận hành và thời hạn của từng nhóm; không lấy một ngưỡng “3 ngày trước hạn” cho mọi quyền nếu có yêu cầu cần xử lý nhanh hơn.

Kênh cảnh báo không nên đưa nội dung yêu cầu, email, thông tin sức khỏe hoặc tên người vào chat nhóm rộng. Cảnh báo chỉ cần **caseRef, loại quyền mức phù hợp, hạn, chủ sở hữu và liên kết tới màn hình phân quyền**.

### Cảnh báo quá hạn phải có lối xử lý

Một cảnh báo hữu ích gắn với:

1. Người hoặc nhóm trực tiếp chịu trách nhiệm.
2. Hạn xử lý nội bộ và mức chuyển cấp.
3. Tài nguyên hỗ trợ nếu vướng phụ thuộc liên phòng ban hoặc nhà cung cấp.
4. Cơ chế đánh giá tác hại đối với người dùng và nghĩa vụ thông tin bổ sung khi cần.
5. Ghi kết quả sau khi giải quyết, để phân tích nguyên nhân chậm và cải tiến.

## 16. Vì sao tỷ lệ đúng hạn có thể thấp? Phân tích nguyên nhân

Đừng mặc định nguyên nhân là “nhân viên làm chậm”. Các nguyên nhân thường mang tính hệ thống:

| Nhóm nguyên nhân | Tình huống | Biện pháp cải tiến |
| --- | --- | --- |
| Intake phân tán | Email không được tự chuyển thành case; yêu cầu có từ lâu mới nhập hệ thống | Tập trung intake, đối soát kênh, xác nhận đã nhận |
| Thiếu quy tắc tính hạn | Mỗi nhóm tự đặt deadline, timezone sai | Policy Engine có phiên bản và kiểm thử biên |
| Xác minh không tương xứng | Yêu cầu giấy tờ quá mức, người dùng khó cung cấp | Kiểm tra lại mức xác minh theo rủi ro, phương án thay thế |
| Chưa kiểm kê dữ liệu | Không biết thông tin nằm ở service nào | Data inventory, owner từng kho, luồng dữ liệu |
| Thiếu quyền truy vấn an toàn | Nhân viên không có công cụ tìm dữ liệu đúng phạm vi | Thiết kế workflow chuyên dụng, phân quyền theo trường |
| Vendor trả lời muộn | Không có cam kết/đầu mối xử lý yêu cầu | Thỏa thuận trách nhiệm, tự động hóa và theo dõi phụ thuộc |
| Job xóa lỗi | Retry vô hạn, mất sự kiện ở queue, cache chưa được purge | Idempotency, dead-letter handling, đối soát và alert |
| Quá tải theo mùa | Lượng yêu cầu vượt năng lực dự kiến | Dự báo tải và bổ sung nhân lực/automation phù hợp |
| Chất lượng thấp | Đóng sớm rồi reopen nhiều lần | Tiêu chí hoàn tất, review mẫu và test end-to-end |
| Báo cáo sai | Dữ liệu trễ, exclusions, thay hạn không có audit | Data quality checks và snapshot versioned |

### Vòng cải tiến liên tục

~~~mermaid
flowchart LR
    A[Đo KPI với phạm vi rõ] --> B[Phân nhóm và tìm ca chậm]
    B --> C[RCA: nguyên nhân và tác hại]
    C --> D[Chọn biện pháp giảm rủi ro]
    D --> E[Triển khai: code / quy trình / vendor]
    E --> F[Kiểm thử, quan sát, so sánh]
    F --> A
~~~

Biện pháp tốt là biện pháp giảm **thời gian xử lý thực và tác hại tới người dùng**. Ví dụ tự động tạo ticket có thể cải thiện tốc độ tiếp nhận, nhưng nếu vẫn không xử lý được dữ liệu ở nhà cung cấp, vấn đề quyền riêng tư cốt lõi chưa được giải quyết.

## 17. Tình huống thực hành: yêu cầu xóa trên nền tảng học tập

**Bối cảnh:** một nền tảng học tập dùng Java/Spring Boot, PostgreSQL, Redis, search index, email service và một nền tảng analytics. Người dùng có thể gửi yêu cầu xóa dữ liệu từ trang tài khoản, email hoặc nhóm hỗ trợ. Tổ chức đã có chính sách thời hạn phù hợp từng loại yêu cầu và khu vực áp dụng.

**Báo cáo cũ:** “Tháng vừa qua có 20 ticket DSAR được đóng, 19 ticket đóng trước hạn → 95% đúng hạn”. Nhóm vận hành hài lòng vì số liệu rất cao.

**Điểm cần kiểm tra:**

- Có 7 yêu cầu đến hạn trong kỳ nhưng chưa đóng, không nằm trong 20 ticket nói trên.
- Email yêu cầu từ phụ huynh bị chuyển tiếp thủ công và vào hệ thống trễ.
- Một số ticket xóa đã đóng nhưng cache và analytics chưa xử lý hết.
- Một yêu cầu được gia hạn do chờ nhóm kỹ thuật nhưng không có căn cứ điều chỉnh hợp lệ.

### Làm lại phép đo

Giả sử sau đối soát **theo hạn đến trong tháng**, số liệu đã được chốt là:

| Nhóm | Số lượng |
| --- | ---: |
| Yêu cầu đủ điều kiện với hạn đến trong kỳ | 27 |
| Hoàn tất hợp lệ trước hoặc đúng hạn | 18 |
| Hoàn tất hợp lệ nhưng trễ | 2 |
| Chưa hoàn tất khi đã đến hạn | 7 |

Tỷ lệ đúng hạn theo due-date cohort là **18/27 × 100 ≈ 66,67%**, không phải 95%. Hai con số mô tả những tập đo khác nhau, và số 95% trên báo cáo cũ còn có nguy cơ cao hơn thực tế nếu ticket đóng chưa đáp ứng tiêu chí hoàn tất.

**Kế hoạch cải tiến:**

1. Thống nhất định nghĩa yêu cầu đủ điều kiện, hạn có hiệu lực và tiêu chí hoàn tất theo từng quyền.
2. Tập trung các kênh intake, lưu timestamp gốc và đối soát bản ghi thiếu.
3. Thiết kế quy trình xóa với receipt từ PostgreSQL, Redis, search, analytics và vendor theo phạm vi thực tế; không coi “ẩn tài khoản” là hoàn tất.
4. Kiểm tra toàn bộ lịch sử thay đổi deadline; gia hạn không có căn cứ phải được sửa lại và báo cáo lại khi cần.
5. Đưa các yêu cầu gần hạn và quá hạn lên hàng đợi có owner, ưu tiên theo tác hại đối với người dùng.
6. Theo dõi KPI đúng hạn **cùng** tỷ lệ reopen, số bản sao chưa xử lý và số yêu cầu bị loại mẫu.
7. Sau các thay đổi, so sánh nhiều kỳ tương ứng về khối lượng và cấu trúc yêu cầu; không kết luận thành công chỉ từ một tháng thuận lợi.

### Câu hỏi tự kiểm tra

1. Nếu 6 yêu cầu đã hoàn tất đúng hạn nhưng có 4 yêu cầu quá hạn vẫn mở, vì sao mẫu số không thể chỉ là 6?
2. Một yêu cầu nhận từ email ngày 01 nhưng nhập hệ thống ngày 05: nên dựa vào thời điểm nào để tính hạn?
3. Nếu nhân viên đổi \`dueAt\` vì thiếu người xử lý, KPI có còn phản ánh đúng nghĩa vụ không?
4. “Đã gửi email xác nhận tiếp nhận” có phải completedAt của quyền xóa dữ liệu không?
5. Nếu một yêu cầu được xử lý ở DB nhưng còn trong search index, có nên tính đúng hạn đã hoàn tất không?
6. Khi nhóm tháng này có 0 yêu cầu đến hạn, giá trị KPI là 100%, 0% hay N/A? Vì sao?
7. Vì sao một tỷ lệ đúng hạn chung có thể che dấu tình trạng quyền truy cập của trẻ em hoặc các yêu cầu nhạy cảm bị xử lý trễ?

## 18. Checklist vận hành KPI

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Mục đích | KPI đo việc thực hiện quyền của cá nhân, không chỉ năng suất đóng ticket |
| Phạm vi | Danh mục quyền, kênh intake, khu vực áp dụng và tiêu chí đủ mẫu được phê duyệt |
| Deadline | Có chính sách mốc bắt đầu, đơn vị tính, múi giờ, ngày nghỉ và phiên bản |
| Gia hạn/tạm dừng | Chỉ áp khi được phép, có căn cứ, phê duyệt, lịch sử và thông báo khi cần |
| Completion | Điều kiện hoàn tất theo quyền được kiểm tra bằng bằng chứng; không dùng nút Close đơn thuần |
| Cohort | KPI chính dùng nhóm yêu cầu đến hạn trong kỳ, có as-of rõ ràng |
| Tử số/mẫu số | Yêu cầu đang mở quá hạn vẫn trong mẫu; không chia chỉ cho ticket đã đóng |
| Dữ liệu nguồn | Các kênh được đối soát, timestamp đáng tin, dedup/split có quy tắc |
| Chất lượng dữ liệu | Có cảnh báo thiếu deadline, thay eligibility, hoàn tất không bằng chứng và sự kiện đến muộn |
| Snapshot | Báo cáo lưu thời điểm, phiên bản và giải thích khi phải tính lại |
| Dashboard | Hiển thị tử số/mẫu số, backlog, reopen, extensions và phân nhóm có kiểm soát |
| Phân quyền | Chỉ dùng metadata tối thiểu trong kho KPI; không đưa nội dung yêu cầu vào dashboard rộng quyền |
| Cảnh báo | Có owner, nhắc hạn, chuyển cấp và xử lý yêu cầu quá hạn |
| Bên thứ ba | Luồng và bằng chứng xử lý của nhà cung cấp được đối soát trong tiêu chí hoàn tất |
| Cải tiến | KPI liên kết RCA, kế hoạch sửa lỗi, kiểm thử và rà soát hiệu lực |
| Pháp lý | Mọi ngưỡng/hạn và ngoại lệ được xác định theo quy định áp dụng, không suy từ ví dụ bài học |

## 19. Ghi nhớ

- **Tỷ lệ đúng hạn phải có định nghĩa chính xác.** Theo dõi yêu cầu **đến hạn trong kỳ** giúp không che khuất backlog quá hạn đang mở.
- **Deadline không phải một số ngày chung cho mọi người.** Mốc nhận, xác minh, gia hạn, tạm dừng và hoàn tất phải dựa trên chính sách và quy định áp dụng, có lịch sử giải trình.
- **Đúng hạn phải là hoàn tất hợp lệ.** Đóng ticket, ẩn dữ liệu trong UI hoặc gửi email xác nhận chưa chứng minh đã thực hiện quyền ở mọi nơi liên quan.
- **Không dùng một phần trăm đơn lẻ.** Kết hợp backlog, số quá hạn, phân vị thời gian xử lý, tỷ lệ reopen, gia hạn và chất lượng bằng chứng.
- **Đo lường cũng phải tuân thủ quyền riêng tư.** Chỉ chuyển metadata tối thiểu vào kho KPI, phân quyền dashboard, giới hạn thời hạn và tránh tiết lộ các yêu cầu nhạy cảm.
- **Chỉ số phục vụ cải tiến liên tục.** Tìm nguyên nhân, sửa quy trình và hệ thống, kiểm thử kết quả rồi đo lại; không điều chỉnh trạng thái hoặc hạn để làm đẹp số.
