# Đánh đổi bảo mật với khả năng sử dụng trong Security by Design

**Bảo mật** và **khả năng sử dụng (usability)** thường tạo ra sức ép khác nhau lên cùng một hành trình người dùng. Một cơ chế xác thực bổ sung giúp hạn chế chiếm quyền tài khoản, nhưng nếu xuất hiện ở mọi thao tác nhỏ, người dùng dễ bị gián đoạn. Một cơ chế phân quyền chi tiết giảm truy cập vượt thẩm quyền, nhưng nếu giao diện cấp quyền khó hiểu, người quản trị có thể cấp quyền quá rộng để hoàn thành công việc.

Trong **Security by Design**, nhóm thiết kế xem xét những ảnh hưởng này **ngay từ lúc xác định yêu cầu, ranh giới tin cậy và luồng sử dụng**, trước khi triển khai. Mục tiêu là duy trì các bảo đảm an toàn cần thiết đồng thời giúp người dùng hoàn thành công việc đúng cách, với ít khả năng mắc lỗi hoặc tìm cách đi vòng qua kiểm soát.

Đây là một tình huống điển hình của module **Secure Design Principles**: áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi viết mã.

## 1. Hiểu đúng về sự đánh đổi

**Khả năng sử dụng** bao gồm khả năng nhận biết việc cần làm, hoàn thành thao tác hiệu quả, tránh nhầm lẫn, phục hồi khi gặp lỗi và tiếp cận được với các nhóm người dùng có nhu cầu khác nhau. Trong hệ thống có yêu cầu bảo mật, người dùng còn cần hiểu **mình được cấp quyền gì, hành động có tác động gì và cách thực hiện an toàn**.

Sự đánh đổi xuất hiện khi thay đổi một biện pháp kiểm soát dẫn đến lợi ích và chi phí ở nhiều phía:

| Quyết định | Lợi ích bảo mật kỳ vọng | Tác động sử dụng có thể xảy ra | Hướng thiết kế để dung hòa |
| --- | --- | --- | --- |
| Yêu cầu xác thực mạnh hơn | Giảm nguy cơ đăng nhập bằng thông tin bị đánh cắp, tùy phương thức xác thực | Thêm bước đăng nhập, khó khăn khi mất thiết bị | Hỗ trợ phương thức chống lừa đảo phù hợp, quy trình đăng ký và khôi phục an toàn, hướng dẫn rõ ràng |
| Tự khóa phiên sau thời gian không hoạt động | Thu hẹp khoảng thời gian người khác lợi dụng phiên đang mở | Mất ngữ cảnh làm việc, gián đoạn tác vụ dài | Chọn thời hạn theo mức nhạy cảm; lưu bản nháp không nhạy cảm; xác thực lại trước hành động quan trọng |
| Phân quyền chi tiết theo vai trò/tài nguyên | Hạn chế người dùng và dịch vụ truy cập vượt phạm vi | Khó hiểu quyền, tăng yêu cầu hỗ trợ | Nhóm quyền theo tác vụ, mô tả phạm vi bằng ngôn ngữ nghiệp vụ, cấp tối thiểu mặc định |
| Hiển thị lỗi ít chi tiết ra bên ngoài | Giảm tiết lộ dữ liệu và cấu trúc hệ thống | Người dùng khó hiểu cách khắc phục | Thông báo dễ hành động ở giao diện; lưu chi tiết kỹ thuật trong log có kiểm soát |
| Giới hạn số lần thử hoặc tốc độ yêu cầu | Giảm thử thông tin xác thực hàng loạt và lạm dụng | Người dùng hợp lệ bị chặn khi nhầm hoặc kết nối không ổn định | Giới hạn thích ứng theo ngữ cảnh; phản hồi rõ và có đường hỗ trợ; tránh phụ thuộc duy nhất vào một tín hiệu |
| Yêu cầu xác nhận hành động nguy hiểm | Hạn chế xóa nhầm, xuất nhầm hoặc thay đổi quyền ngoài ý muốn | Thêm thao tác, dễ hình thành thói quen bấm bỏ qua | Chỉ xác nhận khi tác động đáng kể; mô tả rõ đối tượng, phạm vi và hậu quả |

Không phải mọi cải thiện sử dụng đều làm giảm bảo mật. **Thiết kế tốt có thể cải thiện cả hai**: trình quản lý mật khẩu và phương thức xác thực chống lừa đảo phù hợp giúp người dùng giảm gánh nặng ghi nhớ; quyền được mô tả rõ giúp giảm việc cấp nhầm; quy trình khôi phục được kiểm chứng tốt giúp giảm nhu cầu chia sẻ tài khoản.

Đồng thời, “đánh đổi” không có nghĩa được bỏ qua mọi yêu cầu cốt lõi để tăng tốc độ thao tác. Yêu cầu về phân tách dữ liệu, ủy quyền, bảo vệ thông tin nhạy cảm hoặc nghĩa vụ pháp lý áp dụng cần được thể hiện thành **ràng buộc thiết kế**, rồi mới tìm phương án sử dụng thuận tiện trong phạm vi đó.

## 2. Vì sao kiểm soát gây khó dùng có thể tạo rủi ro mới?

Một cơ chế có thể mạnh trên giấy nhưng kém hiệu quả khi con người liên tục phải vượt qua nó để làm việc:

- **Mệt mỏi vì cảnh báo:** hộp thoại xác nhận xuất hiện quá thường xuyên khiến người dùng tự động chọn “Đồng ý”.
- **Tìm đường vòng:** nếu quyền bị hạn chế nhưng quy trình xin quyền quá chậm, nhân viên có thể chia sẻ tài khoản hoặc đưa dữ liệu sang công cụ ngoài.
- **Lỗi thao tác:** danh sách quyền khó hiểu khiến quản trị viên vô tình cấp quyền cao hơn cần thiết.
- **Khả năng tiếp cận kém:** quy trình xác thực chỉ chấp nhận một hình thức tương tác có thể loại trừ người dùng có hạn chế về vận động, thị giác hoặc điều kiện thiết bị.
- **Khôi phục tài khoản yếu:** nếu đăng nhập khó nhưng khôi phục chỉ cần thông tin dễ đoán, kẻ tấn công có thể đi qua con đường khôi phục.
- **Gián đoạn và mất dữ liệu:** buộc đăng nhập lại giữa một biểu mẫu dài mà không có lưu bản nháp có thể khiến người dùng chuyển sang ghi dữ liệu nhạy cảm ở nơi khác.

Vì vậy, phân tích bảo mật phải xem xét **hành vi dự kiến và hành vi có thể xảy ra** trong điều kiện thực tế. Người dùng hợp lệ, quản trị viên, bộ phận hỗ trợ và kẻ tấn công có các mục tiêu, điều kiện và khả năng khác nhau; một giải pháp chỉ phù hợp với một nhóm có thể để lại lỗ hổng ở nhóm khác.

## 3. Khung đánh giá quyết định trước khi triển khai

### Bước 1 — Xác định tác vụ, tài sản và ranh giới tin cậy

Trước khi bàn về nút bấm hoặc thời gian chờ, hãy mô tả:

1. **Tác vụ cần hoàn thành:** đăng nhập, xem hồ sơ, thanh toán, tải báo cáo, cấp quyền hoặc xóa dữ liệu?
2. **Tài sản và mức độ nhạy cảm:** dữ liệu công khai, dữ liệu cá nhân, tài liệu nội bộ, quyền quản trị hay khóa hệ thống?
3. **Chủ thể và hoàn cảnh:** nhân viên thường, quản trị viên, người hỗ trợ, người dùng mới, người dùng có nhu cầu tiếp cận đặc biệt, thiết bị được quản lý hoặc thiết bị dùng chung?
4. **Ranh giới tin cậy:** trình duyệt ↔ API, người dùng ↔ dịch vụ định danh, dịch vụ ứng dụng ↔ kho dữ liệu, tổ chức này ↔ tổ chức khác.
5. **Mối đe dọa và lỗi khả dĩ:** chiếm phiên, lừa đảo xác thực, vượt quyền, thao tác nhầm, mất thiết bị, dịch vụ xác thực gián đoạn.

Từ đó, mô tả **security requirements** theo hành vi có thể kiểm thử: ví dụ “chỉ người được ủy quyền mới xuất báo cáo của tổ chức mình”; đồng thời mô tả **usability requirements**: ví dụ “người dùng được hướng dẫn rõ lý do phải xác thực lại và có thể tiếp tục thao tác sau khi hoàn tất”.

### Bước 2 — Phân biệt ràng buộc bắt buộc và lựa chọn triển khai

**Ràng buộc cần giữ:** không trả dữ liệu cho người không đủ quyền; không cho phép hành động nhạy cảm khi kiểm tra quyền thất bại; không lấy vai trò người dùng từ trường do trình duyệt tự gửi; không hiển thị bí mật trong thông báo lỗi.

**Lựa chọn có thể tối ưu:** đặt bước xác thực bổ sung ở đầu phiên hay trước thao tác nhạy cảm; dùng mẫu quyền theo chức năng hay màn hình cấu hình nâng cao; khi nào cần xác nhận lại; thông điệp hướng dẫn và đường khôi phục nào dễ hiểu hơn.

Phân biệt này giúp nhóm tránh tối ưu trải nghiệm bằng cách xóa mất bảo đảm an toàn cần thiết.

### Bước 3 — Tạo nhiều phương án và xem xét cả đường lỗi

Không chỉ đánh giá đường đi thành công. Với mỗi phương án, cần thử các tình huống: người dùng chưa có thiết bị xác thực, phiên hết hạn, mạng chập chờn, quá trình kiểm tra quyền không khả dụng, quản trị viên chọn nhầm đối tượng và người dùng muốn hủy thao tác.

Ví dụ, thay vì liên tục yêu cầu xác thực lại cho mọi lần xem tài liệu, có thể duy trì phiên phù hợp mức rủi ro và yêu cầu **xác thực tăng cường (step-up authentication)** trước hành động xuất lượng lớn dữ liệu hoặc đổi quyền. Cách này có ý nghĩa khi backend thật sự kiểm tra mức bảo đảm xác thực và chính sách áp dụng trên từng hành động.

### Bước 4 — Đánh giá theo các tiêu chí có thể quan sát

| Khía cạnh | Câu hỏi đánh giá | Chỉ số/bằng chứng gợi ý |
| --- | --- | --- |
| Giảm rủi ro | Phương án chặn được tình huống tấn công nào? Có con đường vượt kiểm soát không? | Kết quả threat modeling, kiểm thử vượt quyền, thử lỗi phụ thuộc, review cấu hình |
| Hiệu quả công việc | Người dùng hợp lệ có hoàn tất tác vụ không? Tốn bao nhiêu bước và thời gian? | Tỷ lệ hoàn tất, thời gian hoàn tất, tỷ lệ bỏ dở, số thao tác lặp |
| Tính dễ hiểu | Người dùng có dự đoán được điều kiện cấp quyền và hậu quả không? | Quan sát thử nghiệm người dùng, tỷ lệ thao tác nhầm, câu hỏi hỗ trợ |
| Phục hồi và tiếp cận | Người dùng mất thiết bị hoặc có nhu cầu trợ năng có đường sử dụng an toàn không? | Thành công của luồng khôi phục, kiểm thử bàn phím/trình đọc màn hình, phản hồi người dùng |
| Vận hành | Có tăng yêu cầu hỗ trợ hoặc tạo ngoại lệ quyền không? | Ticket hỗ trợ, số quyền cấp vượt nhu cầu, số ca mở khóa, sự kiện kiểm soát thất bại |

Không dùng một chỉ số trải nghiệm như “ít lần hỏi MFA nhất” làm mục tiêu đơn lẻ. Một thay đổi giảm số lần xác thực nhưng làm tăng xác suất chiếm tài khoản có thể không chấp nhận được. Ngược lại, số lần chặn cao không tự chứng minh cơ chế bảo mật tốt nếu nhiều người hợp lệ bị chặn oan.

### Bước 5 — Chọn phương án, ghi lại lý do và kiểm chứng

Ghi rõ phương án được chọn, rủi ro giải quyết, ảnh hưởng đến người dùng, các phương án bị loại và nguyên nhân, điều kiện chấp nhận, người chịu trách nhiệm cùng kế hoạch đánh giá lại. Có thể sử dụng một bản ghi quyết định kiến trúc (*Architecture Decision Record — ADR*).

Việc thử nghiệm cần bao gồm cả **kiểm thử bảo mật** (không thể vượt quyền, không mở quyền khi lỗi) và **kiểm thử sử dụng** (người dùng hiểu, hoàn thành và phục hồi được), thay vì giả định đáp ứng một phía đồng nghĩa với đáp ứng phía còn lại.

## 4. Ví dụ xuyên suốt: Xuất báo cáo tài chính của tổ chức

### Bối cảnh

Một ứng dụng SaaS cho phép nhân viên xem các báo cáo đã được phân quyền. Chức năng **xuất toàn bộ báo cáo tài chính ra tệp** nhạy cảm hơn thao tác xem từng mục vì dữ liệu có thể rời hệ thống và được sao chép hàng loạt. Người dùng hợp lệ cần xuất dữ liệu để làm việc; kẻ tấn công có thể lợi dụng phiên bị chiếm hoặc tài khoản cấp quyền quá rộng để tải nhiều dữ liệu.

Đội sản phẩm cân nhắc ba phương án:

| Phương án | Điểm mạnh | Giới hạn/rủi ro cần xem xét |
| --- | --- | --- |
| A. Yêu cầu xác thực bổ sung khi **mọi** màn hình được mở | Có nhiều điểm kiểm tra lại danh tính | Gián đoạn mạnh; cảnh báo lặp; không thay thế kiểm tra quyền trên đối tượng |
| B. Duy trì phiên thông thường; yêu cầu xác thực bổ sung **khi xuất dữ liệu nhạy cảm** | Ma sát tập trung vào thao tác nguy cơ cao; dễ giải thích nguyên nhân | Phải xác định đúng thao tác nhạy cảm và bảo vệ mọi đường gọi API tương ứng |
| C. Không có xác thực bổ sung khi xuất dữ liệu | Hành trình nhanh | Khi phiên bị chiếm, chức năng xuất có thể làm tăng thiệt hại nếu chỉ dựa vào phiên thông thường |

Trong bối cảnh minh họa, nhóm chọn **B**, với điều kiện quyền truy cập và thời hạn xác thực vẫn được kiểm tra ở máy chủ; mức độ nhạy cảm và đe dọa thực tế có thể khiến các hệ thống khác chọn chính sách mạnh hơn.

### Yêu cầu và tiêu chí chấp nhận

| Mã | Security requirement | Usability requirement | Kiểm tra chấp nhận |
| --- | --- | --- | --- |
| S-01 | Chỉ người được cấp quyền xuất báo cáo của đúng tổ chức mới được xuất. | Người dùng hiểu vì sao chức năng bị khóa và cách xin quyền hợp lệ. | Thử vai trò thiếu quyền, truy cập chéo tổ chức và đường API trực tiếp đều bị chặn. |
| S-02 | Hành động xuất nhạy cảm cần bằng chứng xác thực gần đây theo chính sách rủi ro. | Bước xác thực bổ sung xuất hiện ngay trước hành động; sau thành công người dùng tiếp tục được tác vụ. | Yêu cầu không đủ mức xác thực được chuyển sang bước xác thực; không tự xuất trước khi đạt điều kiện. |
| S-03 | Khi không kiểm chứng được danh tính, quyền hoặc trạng thái xác thực bổ sung, dữ liệu không được xuất. | Lỗi được thông báo rõ, có nút thử lại an toàn và đường hỗ trợ phù hợp. | Giả lập dịch vụ định danh hoặc chính sách gián đoạn; không có dữ liệu xuất ra. |
| S-04 | Người dùng mất phương thức xác thực chính phải có con đường phục hồi được kiểm soát. | Luồng phục hồi dễ tìm, hỗ trợ nhu cầu trợ năng và không yêu cầu tiết lộ mật khẩu cho nhân viên hỗ trợ. | Thử người dùng mất thiết bị, kiểm thử trợ năng; khôi phục không bỏ qua kiểm chứng danh tính tương xứng. |
| S-05 | Hành động xuất tạo dấu vết điều tra mà không ghi nội dung nhạy cảm vào log. | Hiển thị trạng thái xuất, thời điểm hoàn thành và hướng dẫn nhận tệp phù hợp. | Đối chiếu nhật ký sự kiện với kết quả xuất, xác minh không lộ token hoặc nội dung báo cáo. |

### Ranh giới tin cậy và nơi đặt kiểm soát

```mermaid
flowchart LR
    U["Người dùng và trình duyệt"] -->|"Yêu cầu xuất"| A["API ứng dụng"]
    A -->|"Kiểm chứng phiên, mức xác thực"| I["Dịch vụ định danh"]
    A -->|"Kiểm tra quyền theo báo cáo / tổ chức"| P["Bộ quyết định quyền"]
    A -->|"Chỉ sau khi được phép"| E["Dịch vụ xuất báo cáo"]
    E -->|"Dữ liệu trong phạm vi cho phép"| D[("Kho báo cáo")]
    A --> L["Nhật ký sự kiện an toàn"]
    E --> L
```

**Điểm đặt niềm tin:** trình duyệt có thể hiển thị lời nhắc và trạng thái, nhưng không được tự quyết định “đã xác thực bổ sung” hoặc “được xuất”. API phải kiểm chứng bằng chứng xác thực và quyền từ nguồn tin cậy, không dựa vào một cờ `stepUpDone=true` gửi từ client. Nếu xuất chạy qua hàng đợi, dịch vụ nền vẫn cần giữ phạm vi quyền, thời hạn và đối tượng được cho phép; không để hàng đợi trở thành đường vòng qua kiểm soát.

Một luồng hợp lý:

1. Người dùng chọn báo cáo và bấm **Xuất**. Giao diện giải thích đây là hành động tải dữ liệu nhạy cảm và sẽ cần xác thực thêm nếu phiên hiện tại chưa đủ mức bảo đảm.
2. API kiểm tra danh tính đã xác thực, quyền đối với báo cáo và tổ chức tương ứng.
3. Nếu chính sách yêu cầu xác thực bổ sung mà phiên chưa đáp ứng, API trả trạng thái yêu cầu xác thực; giao diện khởi chạy luồng xác thực của hệ thống định danh.
4. Sau khi hoàn thành, người dùng xác nhận thao tác xuất. API **kiểm tra lại** quyền, đối tượng, thời hạn/mức xác thực và chính sách hiện hành trước khi tạo tệp hoặc tác vụ xuất.
5. Kết quả xuất chỉ được giao tới người có quyền qua kênh bảo vệ phù hợp; ghi sự kiện kiểm toán tối thiểu cần thiết. Nếu phụ thuộc kiểm tra bị lỗi, hệ thống không tạo dữ liệu xuất và hướng dẫn người dùng thử lại.

Mã giả sau tập trung vào điểm bắt buộc nằm ở phía máy chủ:

```ts
// Minh họa nghiệp vụ: các hàm phụ thuộc cần được triển khai/kiểm thử riêng.
async function requestReportExport(request: Request, reportId: string) {
  const actor = await requireVerifiedSession(request);
  const report = await reports.findByIdWithinTenant(reportId, actor.tenantId);

  if (!report || !(await policy.canExport(actor, report))) {
    throw accessDenied();
  }

  // Máy chủ quyết định mức xác thực dựa trên chính sách, không đọc cờ từ UI.
  const needed = await policy.requiredAssurance(actor, report, "export");
  if (!(await identity.meetsAssurance(actor.sessionId, needed))) {
    return stepUpRequired(needed);
  }

  // Worker xuất dữ liệu cũng phải thực thi phạm vi được ủy quyền.
  const job = await exportService.createScopedJob(actor, report);
  await audit.recordExportRequest(actor, report.id, job.id);
  return { jobId: job.id };
}
```

Đây là mã giả để minh họa **thứ tự bảo vệ**, không phải cách triển khai đầy đủ của phiên hay hệ thống hàng đợi. Ở hệ thống thực, cần xác định chính xác chính sách quyền, cách kiểm chứng mức xác thực và thời hạn của nó, bảo vệ kết quả xuất, tính nhất quán giữa kiểm tra và thực thi, và hành vi của dịch vụ khi một phụ thuộc không sẵn sàng.

### Trải nghiệm lỗi là một phần của thiết kế an toàn

| Tình huống | Hành vi an toàn của backend | Giao diện hỗ trợ người dùng |
| --- | --- | --- |
| Chưa có quyền xuất | Từ chối trước khi tạo tệp | Nêu quyền cần có và kênh yêu cầu cấp quyền, không hiển thị dữ liệu của tổ chức khác |
| Mức xác thực chưa đủ | Không tạo tệp; yêu cầu xác thực bổ sung | Giải thích vì sao cần xác thực và hỗ trợ quay lại đúng tác vụ |
| Mất thiết bị xác thực | Không bỏ qua xác thực chỉ vì người dùng gặp khó | Cung cấp phương thức thay thế/khôi phục đã được kiểm chứng; thông báo rõ cách liên hệ hỗ trợ |
| Dịch vụ định danh hay chính sách gặp lỗi | Từ chối hoặc tạm hoãn hành động nhạy cảm; ghi nhận lỗi | Thông báo sự cố tạm thời, cho phép thử lại hợp lý; không hiển thị mã lỗi nội bộ hoặc bí mật |
| Người dùng bấm Xuất nhiều lần | Không nhân bản tác vụ ngoài dự định | Hiển thị trạng thái đang xử lý; hỗ trợ thao tác lặp an toàn và thông báo hoàn tất |

## 5. Các kỹ thuật giúp giữ bảo mật mà vẫn dễ sử dụng

### Xác thực theo rủi ro và xác thực tăng cường

Không phải thao tác nào cũng cần cùng mức đảm bảo. Xem thông tin công khai, đọc dữ liệu nhạy cảm, thay đổi tài khoản nhận tiền và cấp quyền quản trị tạo ra tác động khác nhau. Có thể yêu cầu xác thực tăng cường cho nhóm hành động rủi ro cao, theo thời gian kể từ lần xác thực mạnh nhất hoặc dấu hiệu phiên đáng ngờ.

Cần thận trọng với cách “tin thiết bị quen thuộc”: một tín hiệu duy nhất có thể bị giả mạo hoặc thay đổi. Chính sách phải do server thực thi, được kiểm thử trước các trường hợp chiếm phiên, và có đường khôi phục an toàn. Các phương thức chống lừa đảo như **passkeys** có thể giảm nguy cơ đánh cắp thông tin xác thực và bớt phụ thuộc ghi nhớ, nhưng vẫn cần xét hỗ trợ thiết bị, đăng ký và phục hồi.

### Quyền theo tác vụ, mặc định an toàn

Thay vì đưa người dùng hàng chục quyền kỹ thuật rời rạc, có thể cung cấp các mẫu quyền theo nhiệm vụ thường gặp như “Xem báo cáo” hoặc “Duyệt yêu cầu”. Mỗi mẫu phải có phạm vi rõ ràng: chỉ dự án nào, tổ chức nào, hành động nào, hiệu lực đến khi nào. Các quyền nguy hiểm cần thể hiện tác động trước khi xác nhận. API vẫn thực thi **đặc quyền tối thiểu** và **mặc định từ chối**, bất kể giao diện trông đơn giản ra sao.

### Thiết kế thông báo và xác nhận có ý nghĩa

Một cảnh báo có ích nên nói rõ **hành động**, **đối tượng**, **ảnh hưởng** và **cách quay lại**. Thông điệp “Bạn sắp cấp quyền xuất toàn bộ báo cáo cho nhóm X” có giá trị hơn “Bạn có chắc không?”.

Giảm tần suất các xác nhận tầm thường giúp người dùng chú ý hơn đến cảnh báo quan trọng. Với hành động có tác động lớn hoặc khó đảo ngược, có thể yêu cầu xác nhận cụ thể, kiểm tra lại đích hoặc triển khai phê duyệt phù hợp. Không đặt hộp thoại xác nhận thay cho kiểm tra quyền ở server.

### Lỗi an toàn và khả năng phục hồi

**Fail secure** nghĩa là khi không thể xác nhận điều kiện bảo mật, hệ thống không được thực hiện hành động cần điều kiện đó. Nó không đòi hỏi giao diện phải vô dụng: có thể giữ bản nháp trong phạm vi được phép, giải thích lỗi, cho phép thử lại sau hoặc chuyển tới luồng hỗ trợ đã kiểm chứng. Tránh hiển thị token, chi tiết chính sách nội bộ hoặc dữ liệu của đối tượng không được phép cho người gọi.

### Khả năng tiếp cận là một yêu cầu thiết kế thực tế

Kiểm tra tương tác bằng bàn phím, trình đọc màn hình, trạng thái lỗi dễ hiểu, thời gian thao tác đủ phù hợp và phương thức xác thực thay thế theo mức độ bảo đảm cần thiết. Không nên giả định mọi người đều có cùng loại điện thoại, cùng khả năng thao tác hoặc mạng ổn định. Một luồng xác thực có tính tiếp cận tốt giúp người dùng hoàn tất bước bảo mật đúng cách và giảm nhu cầu đi đường vòng.

## 6. Cách đo lường và vận hành sau phát hành

Đánh giá đánh đổi không dừng ở buổi review kiến trúc. Sau khi triển khai, cần quan sát cả hiệu quả kiểm soát và ảnh hưởng đến tác vụ hợp lệ.

| Tín hiệu cần theo dõi | Diễn giải hữu ích | Cần đối chiếu với |
| --- | --- | --- |
| Tỷ lệ xuất dữ liệu bị từ chối | Có thể là kiểm soát chặn đúng hoặc chính sách gây lỗi cho người dùng hợp lệ | Phân loại nguyên nhân, vai trò, tổ chức, số ca bị từ chối oan |
| Tỷ lệ hoàn tất bước xác thực tăng cường | Phản ánh ma sát trong đường xác thực | Số trường hợp tài khoản bị chiếm, vấn đề thiết bị và khả năng tiếp cận |
| Thời gian từ yêu cầu xuất đến hoàn tất | Phản ánh hiệu quả công việc | Mức độ nhạy cảm của hành động, hiệu suất hệ thống, lỗi hàng đợi |
| Số yêu cầu khôi phục tài khoản | Có thể chỉ ra vấn đề đăng ký hoặc mất phương thức xác thực | Kiểm soát danh tính khi khôi phục, các sự kiện lạm dụng |
| Các ngoại lệ cấp quyền rộng | Có thể cho thấy thiết kế vai trò chưa khớp công việc | Kiểm tra quyền thực tế, yêu cầu nghiệp vụ mới, phê duyệt ngoại lệ |

Phân tích theo các nhóm tác vụ và người dùng liên quan, tránh dùng giá trị trung bình che lấp tình trạng một nhóm thường xuyên bị loại trừ. Mỗi thay đổi cần có tiêu chí chấp nhận được thỏa thuận trước khi phát hành, kết quả kiểm thử và cách phản ứng khi chỉ số xấu đi.

Nếu thử nghiệm thay đổi giao diện, các **ràng buộc bảo mật bắt buộc phải tiếp tục được thực thi** trong mọi phương án. Có thể thử câu chữ, thứ tự hướng dẫn, cách chọn phương thức được phép hoặc thời điểm nhắc nhở; không dùng thử nghiệm sản phẩm để cho một nhóm người dùng bỏ qua kiểm soát cần thiết.

## 7. Ghi lại quyết định đánh đổi bằng ADR

Ví dụ cấu trúc ngắn:

> **Quyết định:** Yêu cầu xác thực tăng cường khi xuất báo cáo nhạy cảm thay vì yêu cầu ở mọi màn hình.  
> **Bối cảnh:** Cần ngăn lạm dụng phiên bị chiếm trong chức năng xuất hàng loạt; người dùng hợp lệ phải đọc báo cáo thường xuyên.  
> **Yêu cầu bắt buộc:** Kiểm tra quyền theo đối tượng/tổ chức ở server; từ chối khi không xác minh được mức xác thực hoặc quyền.  
> **Lý do:** Tập trung bước xác thực bổ sung tại hành động gây tác động cao và giảm cảnh báo lặp.  
> **Phương án đã xét:** Xác thực lại mọi màn hình; chỉ dựa vào phiên đăng nhập ban đầu.  
> **Rủi ro còn lại:** Phiên có thể bị lợi dụng ở các chức năng khác; cần tiếp tục bảo vệ chúng theo mức độ rủi ro tương ứng.  
> **Bằng chứng cần thu thập:** Test vượt quyền và lỗi phụ thuộc, tỷ lệ hoàn tất bước xác thực, phản hồi người dùng mất thiết bị.  
> **Người phê duyệt / điều kiện đánh giá lại:** Xác định theo quy trình dự án; đánh giá lại khi thay đổi loại dữ liệu, chính sách xác thực hoặc mô hình truy cập.

ADR giúp nhóm về sau hiểu **tại sao** đã chọn thiết kế, tránh việc các điều chỉnh tối ưu trải nghiệm vô tình loại bỏ một kiểm soát từng được coi là cần thiết.

## 8. Bài tập tình huống

**Tình huống:** Ứng dụng quản trị nhân sự cho phép cán bộ có quyền duyệt thay đổi tài khoản nhận lương. Nhân viên phản ánh việc bị yêu cầu xác thực bổ sung khi mở mọi hồ sơ làm chậm công việc. Đề xuất mới là bỏ tất cả bước xác thực bổ sung.

Hãy hoàn thành:

1. Nêu ít nhất hai tài sản hoặc hậu quả cần bảo vệ và hai ranh giới tin cậy trong luồng này.
2. Viết một **security requirement** về thay đổi tài khoản nhận lương và một **usability requirement** về luồng làm việc của cán bộ.
3. Đề xuất hai phương án thiết kế; so sánh ảnh hưởng đến rủi ro gian lận, thao tác hợp lệ và phục hồi khi mất thiết bị.
4. Thiết kế ít nhất bốn trường hợp kiểm thử: thao tác hợp lệ, vượt quyền, thiếu mức xác thực cần thiết và dịch vụ kiểm tra bị lỗi.
5. Chọn hai chỉ số bảo mật và hai chỉ số trải nghiệm để đánh giá sau phát hành.

**Gợi ý tự đánh giá:** Phương án hợp lý có thể cho phép mở hồ sơ theo quyền thông thường, nhưng yêu cầu xác thực tăng cường và xác nhận rõ đích **trước khi lưu thay đổi tài khoản nhận lương**. Backend phải kiểm tra quyền của cán bộ trên đúng hồ sơ, kiểm chứng trạng thái xác thực, và từ chối khi điều kiện chưa đủ hoặc phụ thuộc lỗi. Đường khôi phục tài khoản phải được kiểm chứng; giao diện giải thích vì sao bước bổ sung được yêu cầu. Hãy xem các cơ chế phát hiện thay đổi bất thường, thông báo cho bên liên quan và chính sách phê duyệt phù hợp mức rủi ro của tổ chức.

## 9. Những câu hỏi cần trả lời trước khi chốt thiết kế

- Hành động nào thực sự nhạy cảm, ai có quyền thực hiện và tác động nếu bị lạm dụng là gì?
- Kiểm soát có nằm tại điểm thực thi đáng tin cậy, hay chỉ xuất hiện trên giao diện?
- Người dùng hợp lệ hiểu vì sao bị chặn và có cách khắc phục được kiểm chứng không?
- Khi dịch vụ xác thực, phân quyền hoặc thành phần phụ thuộc gặp lỗi, hệ thống có giữ được trạng thái an toàn không?
- Có người dùng hoặc hoàn cảnh nào không thể hoàn thành luồng vì hạn chế thiết bị, mạng hoặc khả năng tiếp cận không?
- Quyết định có bằng chứng bảo mật, bằng chứng sử dụng và người chịu trách nhiệm đánh giá lại không?

**Điểm cốt lõi:** Đánh đổi bảo mật với khả năng sử dụng là một **quyết định kiến trúc dựa trên rủi ro và hành vi thực tế**. Bảo vệ tài sản tại ranh giới tin cậy, thực thi đặc quyền tối thiểu và mặc định an toàn ở phía máy chủ, xử lý lỗi theo hướng bảo vệ hệ thống; sau đó thiết kế hành trình đủ rõ và thuận tiện để người dùng hoàn thành công việc một cách an toàn.
