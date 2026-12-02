# Phân biệt mức nghiêm trọng của tác động với mức ưu tiên xử lý

Trong quản lý sự cố dịch vụ (Incident Management), nhóm trực thường phải trả lời hai câu hỏi chỉ trong vài phút: **sự cố đang gây hại lớn đến đâu?** và **chúng ta cần hành động gấp đến mức nào?** Hai câu hỏi liên quan nhưng không đồng nhất. Nhầm lẫn giữa chúng có thể khiến đội ngũ huy động quá ít người cho một nguy cơ sắp bùng phát, hoặc dành toàn bộ nguồn lực cho việc đã được khống chế trong khi một sự cố mới đang diễn tiến.

Bài học thuộc chương **Phân cấp và ưu tiên**, tập trung vào cách phân biệt **severity** (mức nghiêm trọng của tác động) với **priority** (mức ưu tiên xử lý), cách áp dụng hai nhãn trong Incident Command, cách cập nhật quyết định khi tình hình thay đổi và cách ghi nhận nhất quán để phục vụ truyền thông, xác nhận khôi phục, postmortem không đổ lỗi và cải tiến runbook.

> **Nguyên tắc cốt lõi:** Severity diễn tả mức độ ảnh hưởng của sự cố; priority diễn tả thứ tự và tính khẩn cấp của hành động cần làm. Severity giúp cả tổ chức hiểu *điều gì đã hoặc đang xảy ra*; priority giúp đội ứng phó quyết định *làm gì trước, ngay lúc này*.

Các mã `SEV1–SEV4` và `P0–P3` bên dưới là **quy ước minh họa**, không phải chuẩn chung cho mọi doanh nghiệp. Một tổ chức có thể dùng `SEV0`, `S1`, `P1` hay cách đánh số ngược lại. Khi vận hành thực tế, phải dùng định nghĩa, ngưỡng và thẩm quyền phê duyệt được ghi trong chính sách sự cố của tổ chức.

## 1. Hai đại lượng, hai quyết định

| Góc nhìn | Mức nghiêm trọng của tác động — Severity | Mức ưu tiên xử lý — Priority |
|---|---|---|
| Câu hỏi chính | Người dùng, dữ liệu hoặc nghiệp vụ đang bị ảnh hưởng như thế nào và lớn đến đâu? | Hành động nào phải được thực hiện trước, với độ khẩn cấp và nguồn lực nào? |
| Đối tượng đánh giá | **Tình trạng/tác động của sự cố** tại một thời điểm hoặc mức tác động cao nhất đã ghi nhận | **Công việc ứng phó** đang cần được thực hiện trong bối cảnh hiện tại |
| Dữ liệu chủ đạo | Phạm vi người dùng, hành trình quan trọng, tỉ lệ lỗi, thời lượng, tính toàn vẹn dữ liệu, khả năng khắc phục bằng cách khác | Severity, tốc độ lan rộng, thời hạn xử lý, nguy cơ mất dữ liệu, chi phí trì hoãn, hiệu quả của biện pháp khống chế |
| Cách sử dụng | Kích hoạt cấp chỉ huy, điều phối thông báo, báo cáo tác động và hậu kiểm | Quyết định xử lý ngay hay xếp hàng, tạm dừng việc khác, huy động nhân lực và chọn hành động giảm thiểu |
| Khi nào thay đổi? | Khi bằng chứng cho thấy tác động hiện tại hoặc đánh giá mức tác động thay đổi; mức cao nhất từng ghi nhận được lưu lại | Khi mức khẩn cấp, rủi ro, thời hạn, biện pháp giảm thiểu hoặc nguồn lực thay đổi |
| Người chịu trách nhiệm | Incident Commander (IC) hoặc vai trò được chính sách chỉ định, dựa trên đánh giá kỹ thuật và nghiệp vụ | IC/đầu mối điều phối ứng phó, phối hợp người trực, chủ hệ thống và đại diện nghiệp vụ |
| Sai lầm thường gặp | Xếp mức nghiêm trọng theo cảm giác, theo chức danh người báo lỗi hoặc theo độ khó sửa code | Gán “khẩn cấp” chỉ vì số SEV cao, bỏ qua tiến triển thực tế và chi phí trì hoãn |

**Ví dụ ngắn:** Một đợt triển khai canary vừa gây lỗi cho 0,3% yêu cầu trong 2 phút. Tác động hiện tại còn giới hạn, nên severity tạm thời có thể là `SEV3`. Nhưng hệ thống tự động chuẩn bị tăng lưu lượng từ 1% lên 100% trong vài phút; hành động **dừng rollout ngay** có thể được gán `P0`. Nhãn severity mô tả cái đã quan sát; nhãn priority phản ánh việc không thể trì hoãn.

Ngược lại, một sự cố từng làm ngừng thanh toán trên diện rộng có **severity đỉnh `SEV1`**. Khi đã rollback, kiểm chứng giao dịch phục hồi và hết nguy cơ tái phát tức thời, công việc viết postmortem có thể có **priority `P2`** theo hạn hoàn tất nội bộ. `SEV1` trong hồ sơ lịch sử không bị đổi thành `SEV3` chỉ vì nhóm đã xử lý xong.

Cũng cần phân biệt **priority của cảnh báo** trên công cụ paging, **priority của phản ứng sự cố**, và **priority của ticket sửa lỗi dài hạn**. Ba hệ thống có thể dùng cùng ký hiệu `P1` nhưng mang ý nghĩa khác nhau. Runbook phải giải thích rõ nhãn nào là nhãn nào và cách ánh xạ.

## 2. Đánh giá severity dựa trên tác động

Severity nên dựa trên **bằng chứng quan sát được và đặc tính thiệt hại**, không dựa vào số lượng tin nhắn trong phòng chat hay độ căng thẳng của người tham gia.

### 2.1. Những chiều tác động cần thu thập

1. **Phạm vi ảnh hưởng (blast radius):** bao nhiêu người dùng, tenant, vùng, dịch vụ phụ thuộc hoặc giao dịch bị ảnh hưởng? Mẫu số là gì? “500 lỗi” mang ý nghĩa rất khác nhau nếu tổng lưu lượng là 600 hay 5 triệu giao dịch.
2. **Mức quan trọng của hành trình:** lỗi đăng nhập, đặt hàng, thanh toán, truy cập dữ liệu cốt lõi thường nghiêm trọng hơn trục trặc một tính năng phụ, kể cả khi có cùng tỉ lệ yêu cầu lỗi.
3. **Loại hư hại:** mất khả dụng, giảm hiệu năng, dữ liệu sai/mất/không nhất quán, rò rỉ thông tin hoặc tác động tới an toàn. Thiệt hại khó đảo ngược cần được đánh giá theo bản chất, không chỉ theo số người dùng.
4. **Thời gian và diễn biến:** sự cố đã kéo dài bao lâu, bắt đầu khi nào, tiếp tục tăng hay đang giảm? Cần phân biệt *thời lượng đã xảy ra* với *dự báo sẽ kéo dài*.
5. **Khả năng thay thế/giảm thiểu:** người dùng có cách thực hiện nghiệp vụ an toàn khác không, hoặc có thể rollback/chuyển vùng nhanh không? Cách thay thế thủ công có thể khiến mức ảnh hưởng khác với mất hoàn toàn chức năng.
6. **Tác động hợp đồng, pháp lý, tài chính và uy tín:** ví dụ vi phạm nghĩa vụ xử lý dữ liệu, sai đối soát, thất thoát thanh toán; các yếu tố này cần có ý kiến người phụ trách nghiệp vụ hoặc bảo mật khi phù hợp.

Các chỉ số hỗ trợ có thể là `error rate`, `latency p95/p99`, tỉ lệ thanh toán thành công, số phiên không đăng nhập được, số tenant bị ảnh hưởng, lượng backlog, thời gian vượt SLO và tốc độ sử dụng error budget. **Một alert vượt ngưỡng SLO là tín hiệu để điều tra**, chưa tự động chứng minh mức SEV nếu chưa biết tác động thực tế.

Nếu dữ liệu chưa đầy đủ, ghi rõ **ước lượng, nguồn số liệu và độ tin cậy**: “Lỗi thanh toán 18–25% trong khu vực A, ước tính từ dashboard 5 phút gần nhất; chưa xác minh kênh mobile”. Không mặc định `SEV4` chỉ vì chưa có đủ telemetry. Với dấu hiệu có khả năng gây hại lớn, thực hiện phân cấp tạm thời theo hướng thận trọng và kiểm tra lại sớm theo chính sách.

### 2.2. Thang severity tham khảo

| Mức minh họa | Tác động điển hình | Bằng chứng nên kiểm tra |
|---|---|---|
| **SEV1 — Nghiêm trọng/khủng hoảng** | Nghiệp vụ trọng yếu không khả dụng trên diện rộng; thiệt hại dữ liệu hoặc an toàn ở mức đặc biệt nghiêm trọng | Lượng giao dịch cốt lõi bị gián đoạn, diện ảnh hưởng, mức độ sai/mất dữ liệu, xác nhận từ chủ dịch vụ |
| **SEV2 — Lớn** | Một hành trình quan trọng bị gián đoạn đáng kể, hoặc một nhóm/vùng khách hàng bị ảnh hưởng nặng | Phạm vi vùng/tenant, tỉ lệ thất bại, thời gian gián đoạn và khả năng khắc phục tạm |
| **SEV3 — Trung bình** | Tác động có giới hạn, dịch vụ còn hoạt động phần lớn; có cách thay thế hoặc phạm vi lỗi hẹp | Mẫu khách hàng bị ảnh hưởng, mức suy giảm và hiệu quả của workaround |
| **SEV4 — Nhỏ** | Trục trặc nhỏ, chưa tạo ảnh hưởng đáng kể tới người dùng sản xuất; lỗi tại môi trường thử nghiệm thông thường | Xác nhận phạm vi, chứng cứ không lan tới production và tính ổn định của dịch vụ |

Bảng này **chỉ mô tả hướng phân loại**, cố ý không gán các ngưỡng như “trên 20% người dùng = SEV1”. Mỗi dịch vụ có SLO, lưu lượng, đối tượng và nghĩa vụ khác nhau; ngưỡng chính thức phải được định nghĩa, thử nghiệm bằng sự cố giả định và phê duyệt tại tổ chức.

Đặc biệt, **sự cố bảo mật hoặc toàn vẹn dữ liệu** có thể rất nghiêm trọng dù mới liên quan ít người dùng. Khi có khả năng lộ dữ liệu cá nhân, thao tác phá hủy dữ liệu hoặc gian lận, kích hoạt quy trình bảo mật/pháp lý theo runbook riêng; không dựa độc nhất vào tỉ lệ người dùng bị ảnh hưởng để hạ mức.

### 2.3. Severity hiện tại và severity cao nhất

Trong một incident dài, nên tách hai trường:

- **`severity_current`:** mức tác động được đánh giá tại thời điểm cập nhật. Khi rollback có hiệu quả, mức hiện tại có thể giảm; thay đổi cần có bằng chứng và người chịu trách nhiệm.
- **`severity_peak`:** mức nghiêm trọng cao nhất từng xảy ra trong incident. Trường này phục vụ thống kê, truyền thông hậu kiểm và học từ sự cố, nên không bị xóa khi dịch vụ phục hồi.

Một số tổ chức giữ nguyên nhãn severity của incident từ lúc khai báo đến khi đóng, và ghi trạng thái khôi phục ở trường khác. Cách nào cũng chấp nhận được nếu runbook định nghĩa rõ. Điều quan trọng là **không làm biến mất lịch sử tác động** vì một nhãn đã được hạ trong quá trình xử lý.

## 3. Đánh giá priority dựa trên tính khẩn cấp của hành động

Priority trả lời: **nếu trì hoãn hành động tiếp theo 5, 15 hoặc 60 phút thì điều gì có thể xảy ra?** Người điều phối cần đánh giá cả tác động hiện tại lẫn tổn thất có thể phát sinh do chậm trễ.

Một cách lập luận hữu ích:

- **Mức độ tổn hại đang xảy ra:** severity cao thường kéo priority lên, đặc biệt khi dịch vụ vẫn lỗi trên diện rộng.
- **Tốc độ xấu đi:** rollout đang mở rộng, hàng đợi tăng theo cấp số nhân, dữ liệu đang bị ghi sai hoặc lỗi lan sang các dịch vụ phụ thuộc.
- **Hạn chót thật:** thời điểm đóng sổ, kết thúc phiên giao dịch, hết thời gian khôi phục cam kết, thời gian trước khi bản phát hành kế tiếp khiến rollback khó khăn hơn.
- **Mức mất mát không thể đảo ngược:** hành động ngăn mất dữ liệu thường khẩn cấp hơn tối ưu hóa hiệu năng dù hiện tại ít người thấy lỗi.
- **Khả năng giảm thiểu nhanh:** dừng rollout hoặc chuyển lưu lượng có thể ưu tiên ngay vì ngăn thiệt hại lớn với chi phí thấp; điều tra nguyên nhân gốc có thể để sau khi đã ổn định.
- **Phụ thuộc và năng lực ứng phó:** một hành động mở khóa cho nhiều đội hoặc cần chuyên gia duy nhất có thể phải được thực hiện sớm. IC phải cân bằng với các sự cố cạnh tranh nguồn lực.

### 3.1. Thang priority tham khảo

| Mức minh họa | Ý nghĩa vận hành | Ví dụ về hành động |
|---|---|---|
| **P0 — Ngay lập tức** | Không thể chờ chu kỳ xử lý kế tiếp; cần ưu tiên nguồn lực đang có và cân nhắc tạm dừng việc khác | Cắt traffic tới phiên bản lỗi, vô hiệu hóa thao tác ghi gây mất dữ liệu, kích hoạt quy trình ứng cứu |
| **P1 — Rất khẩn cấp** | Cần xử lý trong phiên ứng phó đang diễn ra; có thời hạn gần hoặc rủi ro đáng kể | Khôi phục kênh tích hợp trước hạn đối soát, tạo workaround cho nhóm khách hàng quan trọng |
| **P2 — Ưu tiên có kế hoạch** | Quan trọng nhưng có thể lập lịch sau khi tình hình được kiểm soát; xác định owner và thời hạn rõ ràng | Sửa nguyên nhân gốc sau rollback an toàn, củng cố giám sát còn thiếu |
| **P3 — Thông thường** | Có thể xếp vào backlog bảo trì, miễn vẫn đáp ứng các cam kết liên quan | Dọn cảnh báo ít giá trị, cải thiện thông điệp lỗi nhỏ |

**Không suy ngược thời gian SLA từ tên `P0` hay `P1`.** Ví dụ “P1 phải xong trong 30 phút” chỉ đúng nếu tổ chức có quy định như vậy. Priority thiết lập **thứ tự và mức khẩn cấp**, còn hạn acknowledge, cập nhật trạng thái và mục tiêu khôi phục phải được định nghĩa trong quy trình riêng.

Một incident có thể có nhiều hành động cùng lúc, với mức ưu tiên khác nhau: `P0` cho việc chặn ghi sai dữ liệu, `P1` cho khôi phục đọc, `P2` cho phân tích nguyên nhân và `P3` cho dọn công cụ. Khi ghi “incident priority”, cần nêu rõ đó là **ưu tiên ứng phó tổng thể** hay **ưu tiên của một đầu việc**.

### 3.2. Quan hệ giữa hai thang

| Severity hiện tại | Priority phản ứng thường gặp khi sự cố vẫn hoạt động | Ngoại lệ cần cân nhắc |
|---|---|---|
| SEV1 | P0 | Sau khi khôi phục đã được xác nhận, priority của **công việc hậu sự cố** có thể là P1/P2; mức ảnh hưởng đỉnh vẫn là SEV1 |
| SEV2 | P0 hoặc P1 | P0 nếu lỗi đang tăng nhanh, ảnh hưởng dữ liệu hoặc không thể chờ điểm chặn tiếp theo |
| SEV3 | P1 hoặc P2 | P0/P1 nếu một thao tác tức thời có thể ngăn sự cố lan rộng, hoặc sắp tới hạn không thể đảo ngược |
| SEV4 | P2 hoặc P3 | P1 nếu sự cố nhỏ chặn một biện pháp khôi phục quan trọng đang cần cho production |

Bảng là **điểm khởi đầu để thảo luận**, không phải công thức `priority = f(severity)` cố định. Hai sự cố cùng `SEV2` có thể cạnh tranh tài nguyên nhưng có priority khác nhau vì độ lan rộng, thời hạn, dữ liệu và khả năng giảm thiểu khác nhau. Priority cao không phải lý do tự động “nâng” severity khi tác động hiện tại chưa thay đổi.

## 4. Phân tích các tình huống dễ nhầm lẫn

### Tình huống A — Tác động lớn, cần ứng phó ngay

Trong 12 phút, 42% giao dịch thanh toán trên production thất bại sau triển khai mới; không có kênh thanh toán dự phòng. Dashboard lỗi và số đơn chưa hoàn tất cùng tăng.

- **Severity đề xuất:** `SEV1` vì hành trình thanh toán trọng yếu đang bị ảnh hưởng trên diện rộng.
- **Priority ứng phó:** `P0` vì mỗi phút trì hoãn tiếp tục làm mất giao dịch.
- **Hành động:** IC tuyên bố incident, yêu cầu dừng rollout/rollback theo runbook, giao người xác nhận tỷ lệ giao dịch thành công trở lại và giao đầu mối thông báo cho các bên liên quan.
- **Điều kiện cập nhật:** so sánh tỷ lệ lỗi, đơn hàng và luồng thanh toán trước–sau rollback; không đóng sự cố chỉ vì một pod đã xanh.

**Điểm học:** hai nhãn cùng ở mức cao, nhưng lý do khác nhau: `SEV1` vì *ảnh hưởng đang xảy ra*; `P0` vì *không thể chờ để ngăn tổn thất tiếp tục*.

### Tình huống B — Tác động hiện tại nhỏ, nguy cơ tăng rất nhanh

Bản canary mới chỉ nhận 0,3% lưu lượng và gây lỗi ở nhóm nhỏ. Hệ thống phân phối sẽ tự động nâng tỷ lệ lên 100% sau 4 phút nếu không bị chặn.

- **Severity tạm thời:** `SEV3` theo phạm vi lỗi đã đo và chưa thấy lan rộng.
- **Priority của hành động “dừng tăng rollout”:** `P0` do hạn 4 phút và khả năng sự cố nở rộng rất lớn.
- **Hành động:** đóng băng rollout trước, xác nhận traffic thật đã ngừng tăng, sau đó thu thập log và đánh giá toàn bộ nhóm người dùng.
- **Điều kiện cập nhật:** nếu lỗi đã xuất hiện ngoài canary, đánh giá lại severity; không giữ nhãn ban đầu chỉ để tránh báo cáo leo thang.

**Điểm học:** priority có thể vượt xa mức severity hiện tại khi một quyết định sớm ngăn được sự cố lớn.

### Tình huống C — Phạm vi hẹp nhưng sát hạn chót nghiệp vụ

Khoảng 4% báo cáo đối soát của một nhóm đối tác chưa được xuất. Dịch vụ chính vẫn hoạt động và có thể chạy lại batch, nhưng chỉ còn 20 phút trước hạn tiếp nhận báo cáo của bên đối tác.

- **Severity tạm thời:** `SEV3` nếu tác động được xác nhận là hẹp, chưa có sai lệch hay mất dữ liệu.
- **Priority ứng phó:** `P1` vì chậm thêm có thể bỏ lỡ hạn đã cam kết; cần xác minh mức phạt/ảnh hưởng với chủ nghiệp vụ.
- **Hành động:** ưu tiên retry an toàn, kiểm tra idempotency để tránh phát hành trùng, xác nhận đối tác đã nhận đủ và chuẩn bị phương án truyền thông.
- **Điều kiện cập nhật:** nếu quá hạn dẫn đến thiệt hại đáng kể, hoặc đối soát sai trên diện rộng, phân loại severity lại theo tác động thực tế.

**Điểm học:** mức khẩn cấp không nhất thiết tỷ lệ thuận với phần trăm lỗi tại một thời điểm.

### Tình huống D — Sự cố đã khôi phục, công việc tiếp theo ít khẩn hơn

Sự cố đăng nhập từng làm 65% người dùng không truy cập được trong 38 phút. Sau rollback, tỷ lệ đăng nhập thành công trở về đường cơ sở, hàng đợi đã thoát và nhóm trực xác nhận ổn định qua khoảng theo dõi được runbook quy định.

- **Severity đỉnh lưu hồ sơ:** `SEV1`.
- **Trạng thái:** `resolved` nếu các tiêu chí khôi phục, xác nhận nghiệp vụ và truyền thông đã hoàn tất.
- **Priority của hành động tiếp theo:** `P2` cho postmortem và sửa căn nguyên, **nếu** không còn rủi ro tái phát khẩn cấp và hạn nội bộ cho phép.
- **Hành động:** lưu số liệu tác động, tổ chức postmortem không đổ lỗi, ưu tiên công việc ngăn lặp lại theo độ rủi ro và theo dõi người phụ trách.

**Điểm học:** kết thúc giai đoạn ứng cứu làm thay đổi *priority của công việc còn lại*; không thay đổi lịch sử tác động.

### Tình huống E — Không có nhiều người dùng bị ảnh hưởng, nhưng có nguy cơ mất dữ liệu

Một tenant phát hiện bản ghi bị ghi đè sai mỗi lần chạy một job theo lịch. Dù diện ảnh hưởng nhỏ, dữ liệu có thể không tái tạo được và job tiếp theo sắp chạy.

- **Severity:** cần đánh giá theo **tính toàn vẹn và khả năng phục hồi dữ liệu**, không áp bảng “ít người dùng = SEV3” một cách máy móc; có thể là SEV1/SEV2 theo chính sách.
- **Priority của việc khóa job/ghi an toàn:** `P0` nếu có nguy cơ tiếp tục phá hủy dữ liệu.
- **Hành động:** dừng nguồn ghi sai, bảo toàn chứng cứ, xác định bản backup/snapshot và phối hợp người phụ trách dữ liệu hoặc bảo mật.
- **Điều kiện cập nhật:** xác minh phạm vi bản ghi, khả năng khôi phục, tính toàn vẹn sau phục hồi và nghĩa vụ thông báo.

**Điểm học:** quy mô người dùng là một chỉ báo, không phải thước đo duy nhất của severity.

## 5. Quy trình triage: gán hai nhãn mà không làm chậm ứng cứu

Khi nhận cảnh báo hoặc phản ánh, người trực có thể theo chu trình sau:

```mermaid
flowchart TD
    A["Nhận tín hiệu và xác minh incident"] --> B["Đo tác động hiện tại, ghi phần chưa biết"]
    B --> C["Gán severity sơ bộ và độ tin cậy"]
    C --> D["Xét tốc độ lan rộng, hạn chót, tổn hại nếu chậm"]
    D --> E["Gán priority cho hành động ứng phó"]
    E --> F["IC phân công, giảm thiểu và truyền thông"]
    F --> G{"Tác động hoặc nguy cơ thay đổi?"}
    G -->|"Có"| B
    G -->|"Chưa"| H["Theo dõi, kiểm tra phục hồi, cập nhật định kỳ"]
    H --> G
```

**Bước 1 — Xác nhận tác động:** hỏi “Ai bị ảnh hưởng? Tác vụ nào thất bại? Kể từ khi nào? Chứng cứ ở đâu?”. Dùng telemetry và phản ánh thực tế; tránh kết luận chỉ từ một dòng log. Nếu chưa biết phạm vi, ghi `unknown` kèm hành động điều tra cụ thể.

**Bước 2 — Gán severity sơ bộ:** dùng thang của tổ chức, ghi lý do và mức tin cậy. Ví dụ: “`SEV2` tạm thời — đăng nhập lỗi tại một vùng, ước tính 22% yêu cầu; đang kiểm tra vùng khác”. Ghi người đưa ra quyết định, không đợi đầy đủ dữ liệu khi cần ứng cứu.

**Bước 3 — Gán priority cho hành động quan trọng nhất:** hỏi “Việc nào mất cơ hội nếu chậm thêm? Biện pháp nào giảm tác động nhanh và an toàn nhất?”. Đặt priority cho rollback, chuyển vùng, vô hiệu tính năng, giới hạn ghi hoặc điều phối hỗ trợ theo thực tế; lưu lý do nếu priority cao/thấp khác với gợi ý từ severity.

**Bước 4 — Thiết lập Incident Command:** khi đạt ngưỡng khai báo, IC xác nhận nhãn và vai trò; điều phối người xử lý kỹ thuật, người ghi timeline và người truyền thông theo quy trình tổ chức. Người phụ trách nghiệp vụ bổ sung thông tin ảnh hưởng khách hàng, hợp đồng và thời hạn; người kỹ thuật chịu trách nhiệm bằng chứng và biện pháp giảm thiểu.

**Bước 5 — Giảm thiểu và cập nhật:** ưu tiên hành động **an toàn, có khả năng đảo ngược và làm giảm tổn thất** nếu khả thi. Xác nhận kết quả qua chỉ số nghiệp vụ và kỹ thuật, rồi đánh giá lại cả severity lẫn priority ở các mốc đáng chú ý: rollout mới, lỗi lan vùng, mitigation thành công, tái phát, hoặc gần thời hạn quan trọng.

**Bước 6 — Xác nhận khôi phục:** xác định tiêu chí `resolved` ngay trong quá trình ứng cứu, chẳng hạn tỉ lệ thanh toán thành công trở về đường cơ sở, backlog được xử lý an toàn và không còn ghi sai dữ liệu. Sau đó chuyển ưu tiên sang điều tra nguyên nhân, hậu kiểm, nâng cấp runbook và bài tập diễn tập.

Đừng để cuộc tranh luận “đây là SEV2 hay SEV3?” cản trở một thao tác ngăn thiệt hại đang khẩn cấp. Có thể ghi **SEV tạm thời, P0 cho rollback**, cùng mốc đánh giá lại; IC ra quyết định và ghi rõ căn cứ.

## 6. Cách ghi nhận và truyền thông để tránh hiểu lầm

Một bản cập nhật tốt ghi **tác động** và **điều đang làm** thành hai phần riêng. Ví dụ giả định:

> **14:08 ICT — Incident đang điều tra**
>
> - **SEV hiện tại:** SEV3 (ước tính 0,3% lưu lượng canary bị lỗi; chưa thấy ảnh hưởng ngoài canary).
> - **Ưu tiên phản ứng:** P0 — dừng tự động nâng traffic trước 14:12 ICT.
> - **Hành động/owner:** On-call triển khai tạm dừng rollout; IC xác nhận qua dashboard lưu lượng.
> - **Chưa chắc chắn:** tình trạng lỗi trên mobile và nhóm tenant nhỏ.
> - **Cập nhật tiếp theo:** sau khi có xác nhận rollout đã dừng, theo nhịp truyền thông trong runbook.

Với báo cáo khách hàng, diễn đạt mức ảnh hưởng đã xác minh và biện pháp giảm thiểu bằng ngôn ngữ dễ hiểu; không bắt khách hàng phải tự giải mã `P0`. Trong phòng ứng cứu, priority giúp người thực hiện hiểu **hành động nào làm trước**. Với quản lý và người phụ trách nghiệp vụ, severity cùng mức độ tin cậy giúp đánh giá tác động và quyết định có kích hoạt thông báo/báo cáo bổ sung hay không.

Một bản ghi sự cố có thể lưu riêng từng trường như sau; các giá trị chỉ là **ví dụ minh họa**, không phải schema bắt buộc:

```yaml
incident_id: INC-EXAMPLE
state: investigating
severity_current: SEV3
severity_peak: SEV3
severity_evidence: "0,3% lưu lượng canary lỗi, số liệu 5 phút gần nhất"
severity_confidence: medium
response_priority: P0
priority_reason: "Tự động tăng traffic sau 4 phút; phải dừng rollout trước"
next_action: "Tạm dừng rollout và kiểm tra tỷ lệ traffic thực tế"
incident_commander: "on-call IC"
next_update: "Sau khi xác nhận rollout đã dừng"
```

Trong timeline cần ghi **ai quyết định, lúc nào, từ bằng chứng nào**, đặc biệt với lần nâng/hạ SEV và thay đổi priority. Không xóa quyết định cũ: những thay đổi này cho biết nhận thức của đội ứng cứu đã cải thiện như thế nào. Khi họp postmortem không đổ lỗi, phân tích tại sao dữ liệu lúc đó dẫn đến quyết định, chứ không quy kết cá nhân dựa trên thông tin chỉ xuất hiện về sau.

## 7. Điều phối nhiều sự cố và vòng đời xử lý

### 7.1. Khi nhiều incident cạnh tranh nguồn lực

Giả sử A đang làm chậm tìm kiếm cho 20% người dùng nhưng có cache dự phòng; B mới ảnh hưởng một nhóm lưu trữ hẹp nhưng một tiến trình đang chuẩn bị ghi đè dữ liệu không thể phục hồi. IC không nên chỉ đọc số lượng người dùng rồi điều toàn bộ đội sang A. Cần xác minh mức nghiêm trọng của **tổn hại dữ liệu** tại B, đặt ưu tiên tức thời để chặn ghi, và phân công người theo dõi A để bảo đảm A không chuyển biến xấu.

Khi priority bằng nhau, dùng tiêu chí bổ sung đã công bố: tổn thất do trì hoãn, khả năng rollback an toàn, phụ thuộc liên hệ thống, thời gian trước hạn chót và nguồn lực còn trống. Nếu phải tạm hoãn một sự cố, vẫn duy trì owner, kênh cập nhật, cảnh báo diễn biến và thời điểm xét lại. Không cho rằng priority thấp nghĩa là **không cần giám sát**.

### 7.2. Khi incident chuyển giai đoạn

| Giai đoạn | Severity cần thể hiện | Priority cần thể hiện |
|---|---|---|
| Phát hiện và điều tra | Mức tác động hiện tại **sơ bộ**, kèm điều chưa biết | Hành động xác minh hoặc ngăn lan rộng cần làm trước |
| Đang giảm thiểu | Cập nhật theo tác động thực tế, lưu đỉnh lịch sử | Rollback, chuyển vùng, hạn chế ghi, khôi phục nghiệp vụ |
| Đã giảm tác động, đang theo dõi | Đánh giá tác động còn lại; ghi điều kiện khôi phục chưa đạt | Theo dõi xác nhận và xử lý phần backlog/rủi ro còn tồn tại |
| Đã giải quyết | Lưu severity đỉnh và báo cáo tác động cuối | Priority của postmortem, sửa căn nguyên, phòng ngừa tái diễn |
| Hậu kiểm và diễn tập | Dùng severity lịch sử để phân tích xu hướng và khoảng trống kiểm soát | Xếp hạng cải tiến theo rủi ro tái phát, chi phí và hiệu quả giảm thiểu |

Nếu một vấn đề tái phát trong giai đoạn theo dõi, có thể mở lại incident hoặc khai báo incident mới theo chính sách, rồi tính lại **severity hiện tại và priority ứng phó**. Không dùng priority đã hạ của ticket hậu kiểm để quyết định tốc độ ứng cứu lần tái phát.

## 8. Những lỗi phân loại hay gặp và cách sửa

| Sai lầm | Vì sao gây hại | Cách sửa trong runbook |
|---|---|---|
| “Sếp báo nên phải SEV1” | Trộn quyền ưu tiên nghiệp vụ với tác động khách quan | Ghi mức ảnh hưởng theo dữ liệu, nêu rõ hạn chót/ưu tiên riêng nếu cần |
| “SEV3 thì không thể P0” | Bỏ lỡ thời điểm chặn lan rộng hoặc mất dữ liệu | Cho phép ngoại lệ có giải trình: nguy cơ, thời hạn, hành động ngăn thiệt hại |
| “Đã rollback nên xóa SEV1” | Mất lịch sử và làm sai báo cáo hậu kiểm | Giữ `severity_peak`, dùng trạng thái phục hồi và priority công việc tiếp theo |
| “Chưa có số liệu thì chọn SEV4” | Đánh giá thấp rủi ro khi telemetry còn thiếu | Gắn nhãn tạm thời, ghi độ tin cậy, chỉ định người xác minh và mốc xét lại |
| “Mọi việc đều P0” | Mất khả năng xếp thứ tự, đội trực kiệt sức | Định nghĩa tiêu chí P0 có bằng chứng, review các quyết định sau incident |
| “Dịch vụ đã trả HTTP 200 nên resolved” | Có thể còn sai dữ liệu, backlog, giao dịch thất bại | Xác nhận tiêu chí khôi phục nghiệp vụ lẫn kỹ thuật trước khi đóng |
| “Severity = SLA khôi phục” | Gộp mô tả tác động với cam kết thời gian | Ghi riêng severity, priority, thời hạn phản hồi và mục tiêu khôi phục |
| “Hạ priority mà không thông báo” | Người tham gia mất đồng bộ, việc khẩn có thể bị bỏ quên | IC ghi lý do, thời điểm, owner và cập nhật trong kênh incident |

## 9. Kiểm tra nhanh trước khi chốt quyết định

Ở mỗi lần phân loại hoặc cập nhật lớn, người trực/IC nên tự kiểm tra:

- **Tác động:** ai đang bị ảnh hưởng, bằng chứng nào xác nhận, phạm vi và thời lượng ra sao? Có vấn đề dữ liệu, bảo mật hoặc nghĩa vụ hợp đồng cần đánh giá đặc biệt không?
- **Severity:** mức hiện tại và mức cao nhất từng xảy ra là gì? Nhãn tạm thời hay đã xác nhận? Khi nào đánh giá lại?
- **Priority:** hành động cụ thể nào cần làm trước? Điều gì mất đi nếu trì hoãn? Có thể dừng lan rộng hoặc giảm thiểu an toàn ngay không?
- **Điều phối:** ai là IC, ai thực hiện thao tác, ai kiểm tra hiệu quả, ai truyền thông và cập nhật tiếp theo khi nào?
- **Khôi phục:** tiêu chí nào chứng minh người dùng và dữ liệu thật sự đã ổn định? Công việc sửa căn nguyên được ưu tiên thế nào sau khi incident kết thúc?

Trong diễn tập ứng phó, có thể cố ý đưa ra một tình huống **tác động nhỏ nhưng sắp lan rộng** và một tình huống **tác động lớn nhưng đã được cô lập**. Yêu cầu người tham gia giải thích riêng lý do chọn severity và priority, thông báo thay đổi cho IC, rồi kiểm tra xem runbook đã chỉ dẫn đủ rõ hay chưa. Kết quả diễn tập giúp cải tiến ngưỡng khai báo, nhịp giao tiếp và quy trình escalation.

**Ghi nhớ để áp dụng:** đánh giá severity bằng *tác động có bằng chứng*; đánh giá priority bằng *hậu quả của việc trì hoãn hành động*. Hai nhãn có thể cùng cao, cùng thấp hoặc khác nhau. Luôn ghi lý do, theo dõi diễn biến và cập nhật quyết định qua vòng đời sự cố.
