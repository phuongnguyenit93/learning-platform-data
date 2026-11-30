# Audit độc lập và audit nội bộ

> **Chương:** Đánh giá và audit  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **audit nội bộ**, **audit độc lập từ bên ngoài**, tự đánh giá, đánh giá tuân thủ và hoạt động chứng nhận; hiểu thế nào là tính độc lập và tính khách quan.
2. Xác định **mục tiêu, phạm vi, tiêu chí, giai đoạn và mức bảo đảm** của một cuộc audit quyền riêng tư.
3. Xây dựng kế hoạch audit theo rủi ro, bao phủ cả thiết kế kiểm soát và **hiệu quả vận hành thực tế** trong vòng đời dữ liệu cá nhân.
4. Thu thập bằng chứng đủ và phù hợp, lấy mẫu có phương pháp, kiểm tra cấu hình/dữ liệu thật nhưng **không tạo thêm nguy cơ lộ dữ liệu cá nhân**.
5. Viết phát hiện audit có thể kiểm chứng, phân loại mức độ, xác định nguyên nhân gốc và theo dõi hành động khắc phục.
6. Diễn giải giới hạn của kết luận audit: phạm vi kiểm tra, cỡ mẫu, thời điểm và tính bất định; không nhầm kết quả “không thấy sai sót” với bảo đảm tuyệt đối.

## 1. Tại sao cần audit quyền riêng tư?

Một doanh nghiệp có thể ban hành chính sách “chỉ thu dữ liệu cần thiết”, “thực hiện quyền xóa” và “không chia sẻ ngoài mục đích”. Tuy nhiên, chính sách **không chứng minh** ứng dụng, nhân viên, SDK, backup và nhà cung cấp thực sự làm đúng. Audit cung cấp cách **đánh giá có hệ thống, dựa trên tiêu chí và bằng chứng** xem các yêu cầu về quyền riêng tư được thiết kế và thực thi như thế nào.

Ví dụ: chính sách quy định xóa dữ liệu tài khoản khi đủ điều kiện, nhưng một job xử lý hàng đợi bị lỗi làm dữ liệu còn ở kho phân tích. Audit có thể tìm ra chênh lệch giữa quy trình ghi trên tài liệu và trạng thái thực tế bằng cách đối chiếu yêu cầu xóa, log xử lý, truy vấn kiểm tra và xác nhận của bên nhận.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, audit hướng tới chất lượng bảo vệ con người trong toàn bộ vòng đời: **mục đích → thu thập tối thiểu → minh bạch/lựa chọn → sử dụng và chia sẻ → lưu giữ → thực hiện quyền → xóa hoặc kết thúc xử lý**. Tuân thủ văn bản pháp luật là một thành phần quan trọng, nhưng không phải mục tiêu duy nhất. Một quy trình vẫn có thể gây tác động quyền riêng tư đáng kể nếu quyền truy cập quá rộng, giao diện gây hiểu nhầm hoặc người dùng không thể thực thi quyền trên thực tế.

### 1.1. Audit không phải hoạt động “bắt lỗi để phạt”

Một cuộc audit tốt trả lời các câu hỏi:

- **Yêu cầu nào** đang được áp dụng? Tiêu chí có rõ và được phê duyệt không?
- **Ai chịu trách nhiệm** thiết kế, vận hành, theo dõi và xác minh kiểm soát?
- **Bằng chứng** nào cho thấy kiểm soát thực sự hoạt động trong khoảng thời gian được đánh giá?
- Có **khoảng trống thiết kế**, **lỗi thực thi**, **rủi ro còn lại** hay **khâu không thể kiểm chứng** nào?
- Cần **sửa gì, ai sửa, khi nào và bằng chứng nào chứng minh đã sửa**?

Audit hỗ trợ quản trị và cải tiến; không thay thế trách nhiệm của đội vận hành đối với việc xử lý dữ liệu đúng mục đích. Đội được audit vẫn phải tự giám sát hằng ngày, phát hiện sự cố và thực hiện quyền dữ liệu giữa hai kỳ audit.

## 2. Phân biệt audit nội bộ và audit độc lập

Hai khái niệm này **không phải hai lựa chọn loại trừ nhau**. Một bộ phận kiểm toán nội bộ có vị trí độc lập phù hợp cũng có thể thực hiện **audit có tính độc lập trong tổ chức**. Trong thực tế, “audit độc lập” thường được dùng để nhấn mạnh đánh giá bởi một bên có đủ độc lập với hoạt động được đánh giá, nhiều trường hợp là tổ chức kiểm toán bên ngoài.

| Tiêu chí | Audit nội bộ | Audit độc lập từ bên ngoài |
| --- | --- | --- |
| **Đơn vị thực hiện** | Chức năng kiểm toán nội bộ hoặc nhóm có thẩm quyền phù hợp trong tổ chức | Tổ chức/chuyên gia bên ngoài đáp ứng yêu cầu năng lực và độc lập |
| **Khách hàng của kết luận** | Hội đồng quản trị, ủy ban kiểm toán, lãnh đạo và bộ phận quản trị theo cơ cấu tổ chức | Bên thuê audit hoặc các bên được xác định rõ trong điều khoản công việc |
| **Mục tiêu phổ biến** | Đánh giá liên tục hệ thống kiểm soát, quản trị và rủi ro; đề xuất cải tiến | Đánh giá độc lập theo phạm vi/tiêu chí đã thỏa thuận, tăng độ tin cậy cho bên quan tâm |
| **Phạm vi** | Có thể mở rộng theo kế hoạch rủi ro và nhu cầu quản trị | Thường bị giới hạn bởi hợp đồng, tiêu chí, quyền tiếp cận và khoảng thời gian |
| **Lợi thế** | Hiểu hệ thống, lịch sử thay đổi và nguyên nhân tổ chức; theo dõi hành động thường xuyên | Góc nhìn ngoài tổ chức, chuyên môn bổ sung, giảm thiên lệch khi kiểm tra lĩnh vực nhạy cảm |
| **Rủi ro đối với tính khách quan** | Quan hệ công việc, áp lực nội bộ, tự kiểm tra công việc từng thiết kế/vận hành | Xung đột lợi ích, phụ thuộc phí dịch vụ, giới hạn bằng chứng hoặc hiểu chưa đủ bối cảnh |
| **Báo cáo** | Theo cơ chế quản trị nội bộ và quy chế kiểm toán | Theo phạm vi, bên nhận báo cáo, mức bảo đảm và điều khoản đã thỏa thuận |
| **Theo dõi khắc phục** | Thường có cơ chế giám sát định kỳ trong tổ chức | Có thể thực hiện re-test/đánh giá lại nếu nằm trong phạm vi hợp đồng |

**Cả hai đều cần minh bạch về phạm vi, tiêu chí, phương pháp, bằng chứng, ngoại lệ và hạn chế.** Một báo cáo được gọi là “độc lập” nhưng do chính người đã thiết kế kiểm soát tự ký, không có cơ chế xử lý xung đột lợi ích, có thể không đáp ứng mức độc lập mà bên nhận báo cáo kỳ vọng.

### 2.1. Độc lập không chỉ là “ngồi ở phòng ban khác”

Tính độc lập có ít nhất ba góc nhìn:

1. **Vị trí tổ chức:** chức năng audit có đường báo cáo, quyền tiếp cận và thẩm quyền phù hợp, tránh để chủ kiểm soát quyết định kết luận về chính mình.
2. **Độc lập trong từng nhiệm vụ:** người audit không trực tiếp thiết kế/vận hành biện pháp họ đang đánh giá; nếu có xung đột, công khai và áp dụng thay thế hoặc rà soát độc lập.
3. **Tư duy khách quan:** không bỏ qua bằng chứng bất lợi, không coi lời khẳng định của lãnh đạo là kiểm chứng và sẵn sàng sửa kết luận khi có dữ liệu mới.

Chuyên gia bên ngoài không tự động khách quan hơn trong mọi trường hợp; họ vẫn phải làm rõ quan hệ tư vấn trước đó, quyền truy cập, phụ thuộc tài chính và các giới hạn khác.

### 2.2. Mô hình ba tuyến trong quản trị

Có thể hình dung mô hình quản trị theo ba nhóm vai trò:

- **Tuyến vận hành:** đội sản phẩm, engineering, hỗ trợ, vận hành và chủ hệ thống **sở hữu rủi ro và kiểm soát** trong công việc hằng ngày.
- **Vai trò giám sát/chuyên môn:** Privacy, Security Governance, Risk, Compliance hoặc đầu mối bảo vệ dữ liệu giúp đặt chính sách, hướng dẫn, giám sát, tư vấn.
- **Kiểm toán nội bộ:** cung cấp đánh giá khách quan và độc lập phù hợp cho cơ quan quản trị về hiệu quả quản trị, rủi ro và kiểm soát.

Đây là cách tổ chức vai trò tham khảo, không phải sơ đồ nhân sự bắt buộc cho mọi doanh nghiệp. **Privacy team tự kiểm tra checklist của chính mình** có thể là hoạt động giám sát hoặc tự đánh giá, chưa hẳn là kiểm toán nội bộ độc lập. Cần gọi đúng tên và mức bảo đảm để tránh hiểu sai kết luận.

## 3. Phân biệt các hình thức đánh giá có liên quan

| Hoạt động | Câu hỏi trọng tâm | Điểm cần tránh nhầm |
| --- | --- | --- |
| **Tự đánh giá (self-assessment)** | Chủ kiểm soát tự xác nhận mức thực hiện theo checklist | Có giá trị quản trị nhưng không có cùng mức độc lập với audit |
| **Compliance review** | Một yêu cầu pháp luật/hợp đồng/chính sách cụ thể có được đáp ứng không? | Có thể hẹp hơn đánh giá tác động thực tế lên cá nhân |
| **Internal audit** | Quản trị rủi ro và kiểm soát được thiết kế/vận hành thế nào? | Có thể độc lập trong tổ chức; không đồng nghĩa audit tự thực hiện bởi đội nghiệp vụ |
| **External independent audit** | Bên độc lập kiểm tra theo tiêu chí/phạm vi đã thống nhất và đưa kết luận gì? | Không suy diễn kết luận vượt phạm vi hợp đồng |
| **Chứng nhận/công nhận** | Tổ chức hoặc hệ thống có đạt yêu cầu của chương trình tiêu chuẩn cụ thể không? | Chứng chỉ không tự bảo đảm mọi dữ liệu và quy trình đều tuân thủ mọi luật |
| **DPIA/PIA** | Hoạt động xử lý có thể gây tác động gì cho cá nhân, và xử lý rủi ro ra sao? | Là đánh giá theo thiết kế/rủi ro; audit có thể kiểm tra liệu DPIA được thực hiện và thực thi tốt không |
| **Security penetration test** | Kỹ thuật tấn công có khai thác được điểm yếu xác định không? | Không thay thế kiểm tra mục đích thu thập, minh bạch, quyền xóa, chia sẻ hoặc retention |
| **Thanh tra/kiểm tra của cơ quan có thẩm quyền** | Thực thi nhiệm vụ theo pháp luật và thủ tục của cơ quan | Không đồng nhất với cuộc audit tự nguyện do doanh nghiệp thuê |

Một nhà cung cấp có chứng chỉ về hệ thống quản lý không có nghĩa mọi SDK, feature flag, hệ thống phụ và quyền truy cập tại thời điểm hiện tại đều được kiểm tra. Luôn xem **tên tiêu chí, phiên bản, phạm vi, ngày đánh giá, ngoại lệ và hiệu lực** của bằng chứng.

## 4. Xác định mục tiêu, phạm vi và tiêu chí audit

Một cuộc audit đáng tin cậy phải bắt đầu bằng **điều khoản công việc (audit charter/engagement terms)** và câu hỏi kiểm tra cụ thể. “Audit toàn bộ quyền riêng tư của công ty” là mục tiêu quá rộng nếu không có ranh giới, thời gian và nguồn lực.

### 4.1. Sáu thành phần cần ghi rõ

1. **Mục tiêu:** ví dụ kiểm tra việc thực hiện quyền xóa, hiệu quả kiểm soát chia sẻ dữ liệu, tính hợp lệ của thời hạn lưu.
2. **Đối tượng/phạm vi:** sản phẩm, nhóm tenant, hệ thống, loại dữ liệu, môi trường, vendor, tổ chức/nhóm chịu trách nhiệm và khu vực pháp lý liên quan.
3. **Tiêu chí:** chính sách nội bộ, hợp đồng, bản đồ dữ liệu, yêu cầu pháp luật đang áp dụng, quy trình hoặc tiêu chuẩn được tổ chức lựa chọn.
4. **Khoảng thời gian:** ví dụ kiểm tra hoạt động trong một quý, bao gồm thiết kế hiện hành và giao dịch thực tế trong kỳ.
5. **Phương pháp và hạn chế:** phỏng vấn, walkthrough, truy vấn read-only, lấy mẫu, kiểm tra log, thử nghiệm kỹ thuật và các khu vực không thể tiếp cận.
6. **Người nhận kết luận/mức bảo đảm:** ai được nhận báo cáo, câu chữ kết luận được phép dùng, mức độ tin cậy kỳ vọng và cách xử lý phát hiện.

**Tiêu chí phải được xác lập trước khi chấm kết quả.** Không nên thay đổi cách hiểu “đạt” sau khi phát hiện đội vận hành khó đáp ứng. Khi quy định thay đổi hoặc có ngoại lệ hợp lệ, cần ghi căn cứ, mốc thời gian và tác động lên kết luận.

### 4.2. Mục tiêu audit mẫu

> “Xác định liệu trong khoảng thời gian được đánh giá, các yêu cầu xóa dữ liệu người dùng hợp lệ đã được tiếp nhận, xác minh, xử lý tại các kho trong phạm vi, phối hợp với nhà cung cấp, ghi ngoại lệ lưu giữ có căn cứ và có bằng chứng hoàn tất theo chính sách hiện hành hay chưa.”

Mục tiêu này rõ hơn “kiểm tra xóa dữ liệu” vì xác định **giao dịch, điều kiện đạt, bên nhận, thời gian và bằng chứng**. Kết luận chỉ nên giới hạn ở các hệ thống, hồ sơ và giai đoạn thực sự được audit.

## 5. Lập kế hoạch theo rủi ro

Không phải mọi kiểm soát đều cần được kiểm tra với tần suất và độ sâu giống nhau. Kế hoạch nên ưu tiên nơi có khả năng gây **tác động lớn cho cá nhân**, mức thay đổi cao hoặc thiếu bằng chứng vận hành.

### 5.1. Lập audit universe

**Audit universe** là danh mục đối tượng có thể được audit: sản phẩm, luồng xử lý, kho dữ liệu, vai trò, nhà cung cấp và quy trình. Với quyền riêng tư, danh mục nên liên kết được đến:

- Hoạt động xử lý và **mục đích** được ghi nhận.
- Loại dữ liệu: định danh, vị trí chính xác, sức khỏe, sinh trắc học, dữ liệu trẻ em hoặc dữ liệu có mức tác động cao.
- Số lượng và đặc điểm người bị ảnh hưởng; khả năng liên kết và thời gian lưu.
- Đường truyền: web, mobile, API, SDK, webhook, export, log, backup và nhà cung cấp.
- Kiểm soát hiện hành và kết quả audit, DPIA/PIA, sự cố, khiếu nại và yêu cầu quyền dữ liệu trước đây.
- Sự thay đổi: sản phẩm mới, mô hình phân tích, tăng retention, nhà cung cấp mới, chuyển quốc gia hoặc hệ thống mới.

### 5.2. Tiêu chí ưu tiên

| Yếu tố | Khi nào cần ưu tiên audit sâu? |
| --- | --- |
| Tác động đến cá nhân | Liên quan trẻ em, sức khỏe, vị trí, an toàn thể chất, quyền tiếp cận dịch vụ thiết yếu hoặc quyết định có hậu quả lớn |
| Khối lượng/độ chi tiết | Theo dõi liên tục, liên kết đa nguồn, hồ sơ ổn định lâu dài, nhiều bên có thể xem |
| Độ phức tạp chia sẻ | Nhiều SDK/vendor, đối tác phụ, xuất dữ liệu hoặc xử lý xuyên biên giới |
| Biến động hệ thống | Thay kiến trúc, chuyển cloud, bật logging/analytics mới, nâng SDK, thay chính sách |
| Tín hiệu kiểm soát yếu | Không có danh mục trường, thiếu evidence xóa, quyền quá rộng, drift, ngoại lệ lặp lại |
| Tác động lịch sử | Sự cố, khiếu nại, kết quả kiểm tra trước đó hoặc hành động khắc phục quá hạn |

Không chọn audit chỉ vì đội nào dễ cung cấp tài liệu. Đội có rủi ro cao nhưng khó tiếp cận thường cần được xem xét kỹ hơn, với cơ chế quyền truy cập và bảo vệ bằng chứng tương xứng.

### 5.3. Ví dụ kế hoạch audit theo chủ đề

| Chủ đề | Đối tượng | Mục tiêu kiểm tra |
| --- | --- | --- |
| Minh bạch và thu thập | Web/mobile, form, SDK | Trường thu thực tế có phù hợp mục đích và thông báo không? |
| Chia sẻ và vendor | Analytics, email, webhook, hỗ trợ | Có danh sách bên nhận, quyền, hợp đồng và giới hạn trường phù hợp không? |
| Quyền của chủ thể | Ticket, workflow xóa, truy cập, sửa | Quy trình có hiệu lực end-to-end, bao gồm dữ liệu ở vendor không? |
| Retention và backup | Database, data lake, log, archive, DR | Dữ liệu hết hạn có được xử lý, không tái xuất hiện trái chính sách không? |
| Kiểm soát truy cập | Admin/support, API, IAM, tenant | Người có quyền có thể xem vượt phạm vi công việc hoặc tenant không? |
| DPIA/PIA và thay đổi | Feature mới, SDK mới, AI/analytics | Rủi ro cá nhân có được đánh giá sớm và biện pháp có được thực thi không? |
| Ứng phó sự cố | Log, playbook, báo cáo, vendor | Sự cố privacy được phân loại, xử lý và thông báo phù hợp không? |

## 6. Ai làm gì trong một cuộc audit?

Để giữ tính khách quan và tránh tình trạng “tự duyệt kết quả của mình”, trách nhiệm cần rõ.

| Vai trò | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| **Audit sponsor/cơ quan quản trị** | Phê duyệt chủ đề, đảm bảo khả năng tiếp cận và nhận kết luận theo thẩm quyền | Yêu cầu loại phát hiện chỉ để báo cáo đẹp |
| **Audit lead** | Xác định tiêu chí, phạm vi, kỹ thuật, bằng chứng, chất lượng kết luận | Tự bỏ qua xung đột lợi ích của mình |
| **Auditor** | Thực hiện kiểm tra khách quan, ghi workpaper và đối chiếu bằng chứng | Thay chủ kiểm soát tự triển khai rồi tự xác nhận |
| **Chủ quy trình/hệ thống** | Cung cấp dữ kiện, giải thích thiết kế, triển khai khắc phục | Quyết định thay auditor rằng phát hiện nào được phép ghi |
| **Privacy/DPO hoặc đầu mối chuyên môn** | Giải thích nghĩa vụ, hoạt động xử lý và tác động đến cá nhân | Coi tư vấn của mình là bằng chứng độc lập của hiệu quả kiểm soát |
| **Security/Engineering/SRE** | Cung cấp cấu hình, test, IAM, log và khắc phục kỹ thuật | Mở toàn bộ DB/log/secret cho auditor khi không cần |
| **Legal/Compliance** | Làm rõ tiêu chí pháp luật/hợp đồng và xử lý vấn đề nhạy cảm | Tự xác nhận mọi nghĩa vụ đã đáp ứng mà không có evidence |
| **Vendor/partner owner** | Phối hợp lấy bằng chứng từ nhà cung cấp và thực hiện action plan | Chỉ gửi chứng chỉ marketing, bỏ qua dữ liệu thực tế chia sẻ |

**Quyền xem của auditor không đồng nghĩa quyền xem mọi dữ liệu bản rõ.** Với audit privacy, danh sách trường, schema, thống kê, log đã che, ảnh chụp chính sách và canary test thường đủ cho nhiều mục tiêu. Nếu cần tiếp cận dữ liệu thật, phải có mục đích, quyền hạn, biện pháp bảo vệ và lưu giữ riêng cho bằng chứng.

## 7. Quy trình audit từ chuẩn bị đến theo dõi

~~~mermaid
flowchart TD
    A["Lập kế hoạch theo rủi ro"] --> B["Xác định mục tiêu,<br/>phạm vi và tiêu chí"]
    B --> C["Walkthrough quy trình<br/>và lập chương trình kiểm tra"]
    C --> D["Thu thập, xác minh<br/>và thử nghiệm bằng chứng"]
    D --> E["Đối chiếu tiêu chí,<br/>phân tích nguyên nhân và tác động"]
    E --> F["Trao đổi dự thảo<br/>với chủ kiểm soát"]
    F --> G["Báo cáo kết luận,<br/>hạn chế và phát hiện"]
    G --> H["Theo dõi CAPA<br/>và tái kiểm tra"]
    H --> I{"Có bằng chứng<br/>đã khắc phục hiệu quả?"}
    I -->|"Chưa"| H
    I -->|"Có"| J["Đóng phát hiện,<br/>cập nhật kế hoạch rủi ro"]
~~~

### Bước 1 — Chuẩn bị

Phê duyệt mục tiêu và phạm vi; xác định những hệ thống, bên nhận, vai trò và thời kỳ cần kiểm tra. Kiểm tra xung đột lợi ích của nhóm audit, quyền tiếp cận bằng chứng và biện pháp bảo mật.

### Bước 2 — Hiểu thiết kế

Walkthrough một yêu cầu hoặc sự kiện từ đầu đến cuối. Đối chiếu văn bản với sơ đồ dữ liệu, API, chính sách lưu giữ, luồng đồng ý/lựa chọn và các nhà cung cấp. Xác định kiểm soát **phòng ngừa**, **phát hiện** và **khắc phục**.

### Bước 3 — Kiểm tra thiết kế kiểm soát

Xem kiểm soát có đủ về nguyên tắc để đáp ứng tiêu chí hay không. Ví dụ, một quy trình quyền xóa chỉ gửi yêu cầu tới database chính mà không nhắc đến data warehouse và analytics có thể **thiếu thiết kế**, dù job xóa ở DB chính luôn chạy đúng.

### Bước 4 — Kiểm tra vận hành

Chọn mẫu giao dịch, xem dấu vết thực tế, thử API/SDK trong môi trường được phép, truy vấn kết quả và đối chiếu dữ liệu sau collector/vendor. **Mẫu form có chữ ký không thay thế bằng chứng giao dịch thật** trong thời kỳ đánh giá.

### Bước 5 — Tổng hợp phát hiện

Ghi tiêu chí, tình trạng thực tế, nguyên nhân dự kiến, hậu quả đối với cá nhân, bằng chứng và mức độ. Cho chủ kiểm soát cơ hội bổ sung bằng chứng hoặc phản hồi factual accuracy; giữ quyền kết luận của auditor.

### Bước 6 — Báo cáo và follow-up

Nêu phạm vi, tiêu chí, thủ tục, hạn chế, phát hiện, hành động, owner và hạn xử lý. Re-test bằng bằng chứng mới để chứng minh vấn đề đã được khắc phục, không đóng chỉ vì có email cam kết.

## 8. Kiểm tra cả thiết kế lẫn hiệu lực vận hành

Một chính sách trên giấy và một kết quả thực tế là hai dạng bằng chứng khác nhau.

| Kiểm soát | Test thiết kế | Test vận hành |
| --- | --- | --- |
| **Thu thập tối thiểu** | Có schema allowlist và mục đích của từng trường? | Network/payload thực tế có gửi trường ngoài danh sách hoặc metadata tự thu không? |
| **Minh bạch và lựa chọn** | Luồng giải thích, lựa chọn và rút lại có rõ? | Khi từ chối/rút lại, client, server, SDK và queue có dừng gửi đúng phạm vi không? |
| **Phân quyền** | Có role, tenant và kiểm tra cấp tài nguyên? | Thử tài khoản role/tenant khác, đối chiếu truy cập và export thực tế |
| **Chia sẻ nhà cung cấp** | Có hợp đồng, danh sách bên nhận, loại dữ liệu cho phép? | SDK/webhook/batch thực tế gửi tới domain và các trường nào? |
| **Retention** | Có mục đích, thời hạn, ngoại lệ và job dọn? | Dữ liệu hết hạn còn ở DB, log, archive, backup và vendor không? |
| **Quyền xóa** | Quy trình bao phủ những hệ thống và bên phụ nào? | Giao dịch mẫu có kết quả từng bước, ngoại lệ đúng căn cứ, bằng chứng xử lý không? |
| **Ứng phó sự cố** | Có playbook, phân loại và đầu mối thông báo? | Sự cố/diễn tập có ghi thời gian, quyết định và hành động thực tế không? |
| **DPIA/PIA** | Có tiêu chí kích hoạt và quy trình phê duyệt? | Tính năng rủi ro cao có được đánh giá trước khi triển khai, kiểm soát đã thực hiện không? |

Đôi khi kiểm soát được thiết kế hợp lý nhưng không hoạt động do lỗi hệ thống hoặc con người. Khi khác, kiểm soát vận hành “đúng quy trình” nhưng **chính quy trình thiếu phạm vi**, khiến rủi ro vẫn lớn. Kết luận nên phân biệt hai loại vấn đề để hành động khắc phục giải quyết đúng nguyên nhân.

## 9. Bằng chứng audit: đủ, phù hợp và có thể kiểm tra lại

Bằng chứng đáng tin cần **liên quan trực tiếp tiêu chí**, đủ cho kết luận và có thể truy vết đến nguồn. Sự đầy đủ phụ thuộc rủi ro, quy mô, loại kiểm soát, quãng thời gian và phương pháp chọn mẫu; không có một số tệp tối thiểu dùng cho mọi cuộc audit.

### 9.1. Bậc giá trị của bằng chứng

| Loại | Ví dụ | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Chính sách, quy trình** | Data retention standard, privacy notice, quy trình DSAR | Thể hiện yêu cầu và trách nhiệm được thiết kế | Không tự chứng minh thực thi |
| **Cấu hình/manifest** | IAM, bucket policy, SDK setting, TTL | Chỉ rõ biện pháp kỹ thuật dự kiến | Có thể lệch runtime hoặc thay đổi trong kỳ |
| **Bằng chứng giao dịch** | Ticket xử lý quyền, audit trail, event delivery | Gắn với hành động trong thời kỳ được audit | Phải kiểm tra tính toàn vẹn và mẫu đại diện |
| **Thử nghiệm độc lập** | API test, canary event, kiểm tra log sau collector | Kiểm chứng hiệu lực trực tiếp | Chỉ áp dụng cho trạng thái và phạm vi đã test |
| **Phỏng vấn/xác nhận** | Giải thích của chủ quy trình và vendor | Làm rõ bối cảnh, ngoại lệ, nguyên nhân | Không nên là bằng chứng duy nhất cho kiểm soát quan trọng |
| **Báo cáo bên thứ ba** | Audit report/certification có phạm vi rõ | Cung cấp góc nhìn bổ sung | Có thể không bao phủ tính năng, thời kỳ hoặc mục tiêu đang xét |

### 9.2. Quy trình yêu cầu và lưu evidence

1. Gửi yêu cầu theo **mã kiểm soát, mục tiêu và loại bằng chứng cần thiết**, không yêu cầu “xuất toàn bộ dữ liệu khách hàng”.
2. Ưu tiên metadata, thống kê, cấu hình đã che và **canary synthetic**. Chỉ chọn bản ghi thực khi có căn cứ và quyền.
3. Tiếp nhận qua kho có phân quyền, mã hóa khi truyền/lưu và hạn chế tải/forward. Không đính kèm nguyên PII trong email nhóm hoặc ticket công khai.
4. Ghi **nguồn, thời gian trích xuất, môi trường, người cung cấp, cách lọc và khoảng thời gian** để có thể tái kiểm tra.
5. Với chứng cứ điện tử quan trọng, dùng biện pháp kiểm tra toàn vẹn và log truy cập thích hợp; hash bằng chứng chỉ bảo vệ tính toàn vẹn, **không làm nội dung vô danh**.
6. Có thời hạn giữ, quyền tiếp cận, cơ chế xóa evidence khi hết mục đích hoặc yêu cầu bảo toàn hợp lệ kết thúc.

**Audit privacy không nên tạo ra “data lake thứ hai” chỉ để lưu bằng chứng.** Giữ liên kết đến vùng chứng cứ an toàn, báo cáo số liệu hoặc mẫu đã giảm dữ liệu khi đủ.

## 10. Lấy mẫu và cách đọc kết quả đúng

Audit hiếm khi có thể kiểm tra mọi giao dịch. Lấy mẫu giúp tập trung nguồn lực nhưng cũng có giới hạn: nếu chỉ chọn các ca dễ tìm hoặc chủ quy trình đưa sẵn, kết luận có thể bị thiên lệch.

### 10.1. Xác định tổng thể (population)

Ví dụ kiểm tra quyền xóa trong quý:

- **Population:** toàn bộ yêu cầu xóa được tiếp nhận trong khoảng thời gian audit, bao gồm hoàn thành, lỗi, quá hạn, bị từ chối hợp lệ, đang chờ và chuyển cho nhà cung cấp.
- **Đơn vị lấy mẫu:** từng yêu cầu quyền dữ liệu, không phải từng email xác nhận.
- **Độ bao phủ:** chia nhóm theo kênh tiếp nhận, sản phẩm, tenant, loại dữ liệu, nhà cung cấp và trạng thái nếu thích hợp.
- **Rủi ro cao:** chọn thêm các ca quá hạn, exception, vendor failure, yêu cầu có dữ liệu nhạy cảm hoặc bị mở lại.

### 10.2. Các cách lấy mẫu

| Cách | Khi phù hợp | Điều cần ghi |
| --- | --- | --- |
| **Ngẫu nhiên** | Muốn hạn chế thiên lệch trong population đã xác định | Nguồn dữ liệu, cách chọn, cỡ mẫu, khoảng thời gian, seed nếu dùng |
| **Phân tầng** | Nhiều loại giao dịch/nhà cung cấp với rủi ro khác nhau | Tiêu chí phân tầng, số mẫu và lý do phân bổ |
| **Theo rủi ro/judgmental** | Muốn xem các ca nhạy cảm, ngoại lệ và thiết kế biên | Không diễn giải tỷ lệ lỗi của nhóm này thành tỷ lệ chung |
| **Toàn bộ (100%)** | Population nhỏ hoặc có khả năng kiểm tra tự động chất lượng cao | Độ tin cậy của dữ liệu nguồn và logic test, không chỉ số bản ghi |

Một mẫu 20 ca không lỗi **không tự chứng minh** tỷ lệ lỗi của hàng nghìn giao dịch bằng 0. Nếu dùng phương pháp thống kê, cần thiết kế cỡ mẫu, mục tiêu tin cậy và cách diễn giải tương ứng; tránh đưa ra khoảng tin cậy hoặc tỷ lệ sai sót ước lượng từ mẫu thuận tiện. Với kịch bản tác động rất cao, **một phát hiện đáng tin cũng có thể cần hành động khẩn cấp** bất kể tỷ lệ mẫu.

### 10.3. Ví dụ kiểm tra tổng thể và ca quá hạn

Giả định hệ thống có bảng tổng hợp trạng thái yêu cầu quyền dữ liệu không chứa bản rõ nội dung hồ sơ. Có thể lấy số liệu vận hành bằng truy vấn tối thiểu:

~~~sql
-- Minh họa cú pháp SQL: điều chỉnh theo schema/chính sách nội bộ.
SELECT
    request_type,
    status,
    COUNT(*) AS request_count
FROM privacy_requests
WHERE received_at >= :period_start
  AND received_at < :period_end
GROUP BY request_type, status;

-- Nhận diện nhóm quá hạn để chọn mẫu kiểm tra sâu.
SELECT COUNT(*) AS overdue_count
FROM privacy_requests
WHERE due_at < :audit_cutoff
  AND status IN ('pending', 'processing');
~~~

**Không suy ra vi phạm pháp luật chỉ từ cột `due_at`.** Deadline phải được xác định dựa trên quy định và ngoại lệ áp dụng cho từng yêu cầu. Truy vấn cũng cần được thực hiện qua quyền read-only đã phê duyệt; không đưa kết quả có định danh cá nhân vào báo cáo tổng hợp nếu không cần.

## 11. Kiểm tra các chủ đề quan trọng trong vòng đời dữ liệu

### 11.1. Mục đích, minimization và minh bạch

Đối chiếu danh mục hoạt động xử lý với API schema, biểu mẫu, SDK và dữ liệu gửi thực tế. Nếu một tính năng chỉ cần xác nhận độ tuổi, có thu luôn ngày sinh đầy đủ hay số giấy tờ không? Nếu chính sách nói “đo chất lượng chức năng” nhưng thực tế phân tích hành vi cho quảng cáo, đây là chênh lệch mục đích cần ghi nhận và đánh giá.

Không chỉ đọc privacy notice: test giao diện, quyền lựa chọn, mạng và khả năng từ chối thực tế. Trường hợp có nghĩa vụ xin đồng ý trước cho một mục đích cụ thể, phải kiểm tra **không phát sinh thu thập/chia sẻ thuộc phạm vi ấy trước khi có lựa chọn hợp lệ**.

### 11.2. Chia sẻ và xử lý bởi bên thứ ba

Kiểm tra danh sách nhà cung cấp, vai trò pháp lý, các nhóm dữ liệu nhận, mục đích được phép, điều kiện chuyển tiếp cho bên phụ, xử lý xuyên biên giới và thời hạn giữ. Cần so sánh **hợp đồng và cấu hình** với **request thực tế** từ SDK, tag manager, API, batch và webhook.

Một nhà cung cấp có thể được phê duyệt cho mục đích vận hành nhưng không được mặc nhiên dùng dữ liệu đó cho quảng cáo, profilng hoặc huấn luyện mô hình. Vai trò và căn cứ xử lý phải được xác định theo hoạt động cụ thể, không chỉ theo nhãn “vendor”.

### 11.3. Quyền truy cập và sử dụng nội bộ

Kiểm tra quyền theo vai trò, tenant và tài nguyên, quyền export, truy vấn diện rộng, log truy cập và việc cấp/thu hồi quyền khi nhân sự thay đổi. Một người có quyền kỹ thuật xem dữ liệu không có nghĩa được xem cho **mọi mục đích**.

Đối với chức năng support, test liệu nhân viên có thể truy cập hồ sơ ngoài nhiệm vụ, liệu có cơ chế giới hạn hoặc phê duyệt truy cập đặc biệt, và mọi truy cập nhạy cảm có được ghi nhận thích hợp không.

### 11.4. Lưu giữ, xóa và thực hiện quyền

Kiểm tra thời hạn theo mục đích và nghĩa vụ, TTL thực tế tại database/cache/log/backup, quy trình xử lý yêu cầu của chủ thể và đối tác. Thử cả tình huống retry queue, restore và tài khoản có dữ liệu ở nhiều hệ thống. Không đồng nhất “xóa khỏi DB chính” với đã xóa tất cả bản sao.

Khi một số dữ liệu cần giữ theo nghĩa vụ, phải kiểm tra **lý do, phạm vi, giới hạn truy cập và lịch hết hạn ngoại lệ**; không đánh dấu lỗi chỉ vì có một bản ghi còn tồn tại khi ngoại lệ là hợp lệ và có bằng chứng.

### 11.5. DPIA/PIA và thay đổi sản phẩm

Xem quy trình nhận diện thay đổi rủi ro cao, thời điểm đánh giá trước triển khai, ý kiến của nhóm chịu tác động, quyết định phê duyệt và việc hiện thực biện pháp. Một DPIA có đầy đủ chữ ký nhưng action plan chưa triển khai **không chứng minh rủi ro đã giảm**.

### 11.6. Ứng phó sự cố và trẻ em/dữ liệu nhạy cảm

Kiểm tra playbook, phân loại mức ảnh hưởng cá nhân, phối hợp Privacy/Legal, bảo vệ chứng cứ, quyết định thông báo, kênh hỗ trợ và sự cố của bên thứ ba. Với dữ liệu trẻ em, thông tin sức khỏe hoặc vị trí, cách xử lý cần xét mức độ gây hại và người có quyền nhận thông báo; không căn cứ chỉ vào số lượng bản ghi.

## 12. Khi nào cần audit độc lập từ bên ngoài?

Audit độc lập có thể đặc biệt có ích khi:

- Hội đồng quản trị hoặc bên có lợi ích liên quan cần **đánh giá khách quan** cho hệ thống quan trọng hoặc rủi ro cao.
- Tổ chức thiếu chuyên môn nội bộ về một công nghệ, SDK, luồng đa quốc gia hoặc mô hình ra quyết định.
- Có tiền sử phát hiện lặp lại, sự cố nghiêm trọng, bất đồng về mức rủi ro hoặc lo ngại xung đột lợi ích.
- Hợp đồng, quy định hoặc chương trình bảo đảm yêu cầu đánh giá bởi tổ chức đủ năng lực/độc lập.
- Cần kiểm tra sâu một phần mà đội nội bộ từng trực tiếp thiết kế hoặc quản lý.

**Không nên mua một báo cáo chung chung** rồi coi đó là bằng chứng mọi hệ thống đã đạt. Khi thuê bên ngoài, phải quy định rõ:

1. Tiêu chí đánh giá và hệ thống/đường dữ liệu nằm trong phạm vi.
2. Khả năng truy cập, giới hạn, mẫu và phương pháp test.
3. Năng lực, độc lập, bảo mật, xung đột lợi ích và trách nhiệm xử lý bằng chứng.
4. Có hay không quyền kiểm tra nhà cung cấp phụ, cấu hình thực tế hoặc giao dịch ẩn danh/canary.
5. Định dạng báo cáo, người được phép nhận, cách ghi ngoại lệ và hạn chế kết luận.
6. Cơ chế theo dõi remediation, tái kiểm tra và lưu/xóa bằng chứng audit.

### 12.1. Kiểm tra nhà cung cấp: ba tầng bằng chứng

**Tầng 1: tài liệu và hợp đồng.** Mô tả vai trò xử lý, mục đích, loại dữ liệu, khu vực, bên phụ, retention, deletion, bảo mật và sự cố.

**Tầng 2: báo cáo/attestation và cấu hình.** Xem phạm vi báo cáo bên thứ ba, giai đoạn, ngoại lệ, thủ tục của nhà cung cấp và quyền cấu hình của khách hàng.

**Tầng 3: hành vi luồng dữ liệu.** Kiểm chứng nhà cung cấp thực sự nhận trường nào, event nào, giữ trong bao lâu và xử lý yêu cầu xóa ra sao. Nếu không thể trực tiếp quan sát, ghi rõ đó là **giới hạn bằng chứng** và đánh giá mức rủi ro còn lại.

Một báo cáo assurance của vendor có thể bổ sung bằng chứng nhưng **không thay thế trách nhiệm của tổ chức đối với cấu hình và dữ liệu mà mình gửi**.

## 13. Ghi phát hiện audit sao cho có thể hành động

Phát hiện không nên chỉ là “chưa tuân thủ” hoặc “nên nâng cao nhận thức”. Cần gắn được một thực trạng với tiêu chí, bằng chứng, nguyên nhân và tác động.

### 13.1. Cấu trúc một phát hiện

| Thành phần | Nội dung |
| --- | --- |
| **Mã/tên phát hiện** | Ví dụ `AUD-PRIV-07: Deletion queue không xử lý dữ liệu phân tích` |
| **Tiêu chí (criteria)** | Chính sách/quy định/hợp đồng/kiểm soát nào đòi hỏi hành vi tương ứng |
| **Thực trạng (condition)** | Điều quan sát trong phạm vi và thời kỳ, có số lượng/mẫu khi phù hợp |
| **Bằng chứng** | Nguồn, ngày, test, mẫu và tài liệu tham chiếu có quyền truy cập hạn chế |
| **Nguyên nhân (cause)** | Điểm yếu thiết kế hoặc vận hành dẫn đến chênh lệch; nêu rõ giả định khi chưa xác minh |
| **Tác động/rủi ro (effect)** | Cá nhân nào có thể bị ảnh hưởng, hậu quả gì, mức nghiêm trọng và khả năng |
| **Mức ưu tiên** | Theo phương pháp đã được quy định, không chỉ dựa vào số trường hợp |
| **Kiến nghị** | Biện pháp có thể kiểm chứng, ưu tiên sửa nguyên nhân thay vì chỉ xử lý một mẫu |
| **Phản hồi của chủ kiểm soát** | Đồng ý/không đồng ý, bổ sung bằng chứng và lý do; giữ nguyên tính khách quan |
| **Owner, hạn và điều kiện đóng** | Ai làm, khi nào, bằng chứng re-test và người xác nhận |

### 13.2. Ví dụ phát hiện có đủ căn cứ

> **AUD-PRIV-07 — Yêu cầu xóa chưa đến hệ thống analytics.**  
> **Tiêu chí:** Chính sách xóa áp dụng cho dữ liệu trong các kho đã được kiểm kê, bao gồm nhà cung cấp phân tích thuộc phạm vi.  
> **Thực trạng:** Trong mẫu gồm các yêu cầu đã xác minh, có những hồ sơ được đánh dấu hoàn thành ở hệ thống chính nhưng không có bằng chứng job đồng bộ xóa tới analytics; kiểm thử bằng tài khoản synthetic xác nhận dữ liệu thử còn tồn tại ở bên nhận tại thời điểm kiểm tra.  
> **Nguyên nhân dự kiến:** Workflow chỉ cập nhật DB chính; chưa có trạng thái xử lý bên nhận và cơ chế theo dõi lỗi.  
> **Tác động:** Dữ liệu người dùng có thể tiếp tục được giữ/phân tích trái với quy trình đã công bố và người dùng không thể xác nhận quyền của mình được thực hiện đầy đủ.  
> **Khuyến nghị:** Bổ sung bước xử lý bên nhận, retry có kiểm soát, ghi kết quả, xử lý ngoại lệ theo chính sách và test end-to-end trước khi đóng.  
> **Hạn chế:** Kết luận áp dụng cho hệ thống/kho và mẫu đã kiểm tra; cần mở rộng phạm vi để xác định tổng số hồ sơ liên quan.

Để tránh tiết lộ dữ liệu cá nhân, báo cáo chính có thể mô tả **mẫu tổng hợp và mã tham chiếu**; chi tiết hồ sơ, nếu thật sự cần, nằm trong kho evidence hạn chế. Không sao chép email, mã giấy tờ hoặc tình trạng sức khỏe vào mọi bản report.

### 13.3. Phân mức phát hiện

Một thang nội bộ có thể chia thành **khẩn cấp, cao, trung bình, thấp hoặc cơ hội cải tiến**, nhưng phải định nghĩa theo *tác động đối với cá nhân* cùng khả năng/tần suất, tính lan truyền và kiểm soát hiện có. Sai lệch ảnh hưởng một trẻ em qua dữ liệu vị trí thời gian thực có thể cần ưu tiên rất cao dù số lượng bản ghi ít.

Mức phát hiện không được suy ra thuần túy từ số lỗi trong mẫu. Nếu có dấu hiệu dữ liệu đang bị công khai hoặc chia sẻ sai, **kích hoạt xử lý sự cố phù hợp ngay**, không đợi báo cáo audit chính thức hoàn thành.

## 14. Từ phát hiện đến CAPA và xác nhận đóng

**CAPA (Corrective and Preventive Actions)** ở đây là cách tổ chức hành động sửa lỗi đã có và ngăn tái diễn. Một hành động sửa riêng bản ghi mẫu khác với biện pháp xử lý nguyên nhân gốc.

| Giai đoạn | Công việc | Bằng chứng hoàn thành |
| --- | --- | --- |
| **Containment** | Ngăn tiếp diễn: dừng export sai, thu hồi link hoặc chặn truy cập không hợp lệ | Kiểm thử luồng đã dừng, log kiểm soát thay đổi |
| **Root cause analysis** | Xác định vì sao kiểm soát không được thiết kế/hoạt động đúng | Sơ đồ lỗi, cấu hình/code diff, bằng chứng tái hiện |
| **Corrective action** | Sửa luồng hiện tại và xử lý bản sao/hồ sơ bị ảnh hưởng theo quy định | Ticket triển khai, kết quả xử lý dữ liệu lịch sử và vendor |
| **Preventive action** | Bổ sung kiểm tra tự động, owner, giám sát, chuẩn thiết kế | Release gate, canary test, alert, chính sách được cập nhật |
| **Effectiveness verification** | Auditor/người kiểm tra phù hợp tái thực hiện phép thử sau sửa | Test độc lập, mẫu mới, xác nhận kết quả và rủi ro còn lại |
| **Closure** | Đóng phát hiện khi tiêu chí được đáp ứng hoặc có quyết định xử lý rủi ro phù hợp | Dấu vết người phê duyệt, ngoại lệ hợp lệ, thời điểm và điều kiện giám sát |

**“Đã tạo ticket”, “đã đào tạo nhân viên” hoặc “đã sửa một hồ sơ” không tự chứng minh khắc phục có hiệu lực.** Cần test lại toàn bộ đường xử lý liên quan. Nếu vấn đề ở backend và nhà cung cấp, kiểm thử chỉ riêng backend chưa đủ.

### 14.1. Rủi ro còn lại và ngoại lệ

Không phải phát hiện nào cũng được giải quyết hoàn toàn chỉ bằng một thay đổi. Một số cần thay đổi kiến trúc, hợp đồng hoặc sản phẩm. Nếu tổ chức quyết định chấp nhận một phần rủi ro, cần ghi **người có thẩm quyền, lý do, thời hạn, biện pháp bù đắp và điều kiện xem xét lại**. Không được dùng quyết định chấp nhận rủi ro nội bộ để miễn nghĩa vụ pháp luật hoặc bỏ qua quyền của chủ thể dữ liệu.

## 15. Tình huống thực hành: audit nền tảng học tập

Một nền tảng học tập xử lý hồ sơ học sinh, liên hệ phụ huynh, dữ liệu tiến độ và sự kiện sử dụng. Công ty đã xây chính sách quyền riêng tư, có quy trình tiếp nhận yêu cầu xóa và ký hợp đồng với nhà cung cấp analytics. Sau một năm, lãnh đạo yêu cầu đánh giá việc chia sẻ và xóa dữ liệu; đồng thời cân nhắc thuê bên độc lập để xác minh mức độ tin cậy của kiểm soát.

### 15.1. Xác định phạm vi và các bên

**Mục tiêu:** xác nhận dữ liệu gửi đến analytics là dữ liệu tối thiểu phù hợp mục đích, việc rút lựa chọn/xóa có tác dụng và hệ thống không giữ quá thời hạn.

**Đối tượng:** web/mobile SDK, backend event pipeline, dashboard analytics, quyền export, deletion queue và các bản ghi hỗ trợ quyền dữ liệu trong kỳ.

**Nhóm cá nhân:** học sinh, cha mẹ/người giám hộ, giáo viên; đặc biệt xem xét nguy cơ liên kết lịch học, nhu cầu hỗ trợ và hành vi của trẻ.

**Đội đánh giá:** audit nội bộ có tuyến báo cáo độc lập phù hợp, được hỗ trợ bởi Privacy/Engineering; nếu cần thêm góc nhìn khách quan hoặc năng lực SDK, mời bên ngoài với phạm vi và trách nhiệm bảo mật xác định.

### 15.2. Chương trình kiểm tra

1. Lấy danh mục sự kiện, schema, mục đích và nội dung thông báo; so sánh với payload thực tế ở cả mobile/web và server-side.
2. Kiểm tra trạng thái trước lựa chọn, đồng ý theo mục đích, từ chối, rút lại và đăng xuất trên tài khoản synthetic.
3. Kiểm tra liệu SDK tự tạo ID ổn định hoặc thu dữ liệu về lớp, trường, hồ sơ hỗ trợ ngoài danh mục đã được phê duyệt không.
4. Lấy mẫu có phương pháp các yêu cầu xóa và trường hợp ngoại lệ; xác minh ở DB chính, queue, dữ liệu đã xuất và phía analytics.
5. Kiểm tra quyền truy cập dashboard và export của nhà cung cấp; xác minh tài khoản không có nhiệm vụ liên quan không xem được dữ liệu nhận diện.
6. Đối chiếu retention của hợp đồng với cấu hình có hiệu lực ở database, log, archive và vendor; kiểm thử tác động restore khi có thể.
7. Ghi kịch bản hậu quả đối với học sinh và người giám hộ, từ theo dõi hành vi không mong muốn đến tiết lộ tình trạng hỗ trợ riêng tư.

### 15.3. Phát hiện minh họa

| Phát hiện | Hậu quả có thể xảy ra | Hành động |
| --- | --- | --- |
| SDK gửi `student_ref` ổn định kèm nhóm hỗ trợ học tập không nằm trong allowlist | Có thể xây dựng lịch sử liên kết hoặc suy luận tình trạng riêng tư của học sinh | Bỏ thuộc tính, giảm độ chi tiết event, hạn chế vendor, kiểm thử request trước/sau |
| Một số yêu cầu xóa không có trạng thái xử lý phía vendor | Dữ liệu có thể còn được giữ sau khi người dùng thực hiện quyền | Bổ sung đồng bộ, giám sát lỗi và xác minh dữ liệu lịch sử |
| Dashboard analytics cấp quyền xem rộng cho nhóm ngoài phạm vi | Nhiều người có thể truy vấn thông tin không cần cho công việc | Thu hẹp vai trò, giới hạn export, kiểm toán truy cập |
| Tài liệu khai báo phù hợp nhưng không có test khi nâng SDK | Nguy cơ SDK mới tự thu metadata hoặc định danh | Thêm release gate, network canary và quy trình đánh giá thay đổi |

### 15.4. Khi nào audit bên ngoài bổ sung giá trị?

Nếu nội bộ thiếu khả năng kiểm tra hành vi SDK hoặc nếu nhóm vận hành và người tự đánh giá đã cùng thiết kế kiểm soát, một đơn vị có đủ độc lập/chuyên môn có thể kiểm chứng thêm. Tuy nhiên, báo cáo bên ngoài vẫn phải nêu **phiên bản app, môi trường, endpoint, thời kỳ, dữ liệu test, giới hạn truy cập vendor và phương pháp**; không được kết luận “mọi dữ liệu học sinh đều an toàn” ngoài phạm vi đã kiểm tra.

### 15.5. Tiêu chí hoàn tất audit

Đã ban hành báo cáo khách quan với phát hiện, tác động đến cá nhân, owner và hạn xử lý; các hành động khẩn cấp được cô lập; quyền và thời hạn lưu có bằng chứng kiểm chứng; điểm chưa tiếp cận được vendor được ghi rõ; có kế hoạch re-test và cơ chế báo cáo cho người có thẩm quyền.

## 16. Báo cáo, giới hạn kết luận và truyền đạt kết quả

Báo cáo audit tốt không cần chứa dữ liệu cá nhân bản rõ để chứng minh tính nghiêm trọng. Cấu trúc thông dụng:

1. **Tóm tắt điều hành:** câu hỏi chính, mức độ bảo đảm theo phạm vi, rủi ro trọng yếu, quyết định cần làm.
2. **Phạm vi và tiêu chí:** sản phẩm, thời kỳ, quy định/chính sách/hợp đồng, hệ thống và ngoại lệ.
3. **Phương pháp:** phỏng vấn, walkthrough, kiểm tra cấu hình, giao dịch, lấy mẫu, test kỹ thuật, đối chiếu bên nhận.
4. **Kết quả và phát hiện:** tiêu chí, bằng chứng tổng hợp, tác động, nguyên nhân, mức độ, phản hồi của quản lý.
5. **Giới hạn:** vùng không truy cập được, dữ liệu chưa xác nhận, cỡ mẫu, vấn đề ngoài phạm vi và rủi ro chưa lượng hóa.
6. **Kế hoạch hành động:** ưu tiên, owner, hạn, biện pháp tạm thời, điều kiện đóng và lịch tái kiểm tra.
7. **Bảo mật báo cáo:** người được nhận, phụ lục evidence có quyền riêng, thời hạn lưu và cách chia sẻ an toàn.

**Cách diễn đạt thận trọng:** “Trong phạm vi kiểm tra và các mẫu đã chọn, nhóm audit không phát hiện bằng chứng vi phạm tiêu chí X” khác với “hệ thống không có rủi ro quyền riêng tư”. Tương tự, “đã xác nhận kiểm soát tại thời điểm T” không bảo đảm một feature flag hoặc SDK không bị thay đổi sau T.

Nếu cần truyền đạt phát hiện nghiêm trọng cho nhiều đội, chỉ gửi mô tả và mã phát hiện; hồ sơ chi tiết, log có PII và bằng chứng nhạy cảm vẫn phải được bảo vệ và giới hạn người xem.

## 17. Duy trì chương trình audit và các chỉ số hữu ích

Audit theo kỳ giúp nhìn lại quá khứ, nhưng rủi ro privacy thay đổi liên tục. Nên kết hợp kế hoạch định kỳ theo rủi ro với **trigger audit ngoài kế hoạch**:

- Sự cố hoặc khiếu nại liên quan dữ liệu cá nhân, đặc biệt dữ liệu trẻ em hoặc nhạy cảm.
- Bắt đầu thu thêm nhóm dữ liệu, mục đích mới, profiling hoặc quyết định có ảnh hưởng lớn.
- Thêm SDK, vendor, chuyển dữ liệu ra nước ngoài, thay khu vực lưu hoặc hợp đồng bên phụ.
- Thay retention, thiết kế xóa, đồng bộ backup/DR hoặc chuyển hạ tầng.
- Phát hiện configuration drift, quyền truy cập vượt mức hoặc hành động khắc phục quá hạn.
- Thay đổi yêu cầu pháp luật/hợp đồng hoặc kết quả DPIA/PIA cho thấy rủi ro cần kiểm chứng sâu hơn.

### 17.1. Chỉ số theo dõi

| Chỉ số | Điều muốn hiểu | Cách tránh hiểu sai |
| --- | --- | --- |
| Tỷ lệ hoàn thành kế hoạch audit theo rủi ro | Mức độ bao phủ chủ đề ưu tiên | Không coi số cuộc audit nhiều là chất lượng tốt |
| Số phát hiện theo nhóm tác động | Vùng kiểm soát còn yếu hoặc thay đổi | Nhiều phát hiện có thể phản ánh audit sâu hơn, không chỉ hệ thống kém đi |
| Tuổi của phát hiện quá hạn | Năng lực khắc phục và phân bổ trách nhiệm | Phân nhóm theo mức rủi ro, không chỉ lấy trung bình |
| Tỷ lệ CAPA được re-test đạt | Hiệu quả khắc phục thay vì chỉ đóng ticket | Chỉ tính PASS khi có evidence hoạt động |
| Tỷ lệ kiểm soát có bằng chứng runtime | Độ tin cậy giữa policy và vận hành | Evidence cũ có thể không phản ánh cấu hình mới |
| Tỷ lệ yêu cầu quyền dữ liệu đạt kiểm tra mẫu | Kết quả thực thi quyền của chủ thể | Ghi nguồn population/cách chọn mẫu, không suy diễn ngoài phạm vi |
| Tỷ lệ phát hiện lặp lại | Nguyên nhân hệ thống chưa được sửa | Xem gốc rễ thay vì đổi tên phát hiện |

Điều quan trọng là tạo **vòng phản hồi** từ audit về product roadmap, thiết kế hệ thống, quản lý bên thứ ba, DPIA, kiểm thử và đào tạo, chứ không để báo cáo nằm riêng sau khi ký.

## 18. Các sai lầm thường gặp

| Nhận định sai | Vì sao chưa đúng | Cách thực hiện phù hợp |
| --- | --- | --- |
| “Audit nội bộ nghĩa là không độc lập” | Kiểm toán nội bộ có thể có vị trí và cơ chế độc lập phù hợp | Xác định vai trò, đường báo cáo và xử lý xung đột lợi ích |
| “Thuê bên ngoài thì chắc chắn khách quan” | Bên ngoài vẫn có thể có xung đột lợi ích hoặc thiếu quyền truy cập | Kiểm tra năng lực, quan hệ, phạm vi và giới hạn bằng chứng |
| “Có chứng chỉ là mọi luồng dữ liệu đều đạt” | Chứng chỉ có tiêu chí, thời gian và phạm vi cụ thể | Đọc phạm vi, ngoại lệ và kiểm tra hành vi hệ thống thực tế |
| “Policy có chữ ký là bằng chứng vận hành” | Văn bản chỉ chứng minh dự kiến kiểm soát | Lấy mẫu giao dịch, test network, log, quyền và xóa |
| “Chỉ audit security là đủ cho privacy” | Thu quá mức, thiếu minh bạch hay quyết định sai có thể xảy ra không cần tấn công | Kiểm tra mục đích, dữ liệu, quyền, công bằng, chia sẻ và retention |
| “Phải có toàn bộ DB mới audit được” | Tạo kho dữ liệu nhạy cảm mới, tăng quyền và nguy cơ | Dùng tổng hợp, mẫu hạn chế, canary, quyền read-only và evidence có kiểm soát |
| “Không lỗi trong mẫu nghĩa là chắc chắn không có lỗi” | Mẫu có giới hạn và có thể thiên lệch | Ghi phương pháp, population, bất định, không suy diễn quá mức |
| “Đội vận hành đã cam kết nên đóng phát hiện” | Cam kết không chứng minh khắc phục | Re-test độc lập hoặc kiểm chứng phù hợp |
| “Mức nghiêm trọng phụ thuộc số bản ghi” | Một hồ sơ trẻ em/vị trí có thể gây hại rất cao | Đánh giá hậu quả đối với cá nhân và bối cảnh |
| “Audit độc lập thay thế trách nhiệm Privacy/Engineering” | Chủ kiểm soát vẫn phải vận hành hằng ngày | Giữ owner, giám sát và quy trình xử lý sự cố |
| “Báo cáo audit có thể chia sẻ toàn công ty” | Bằng chứng và phát hiện có thể tiết lộ PII, lỗ hổng hoặc secret | Phân quyền báo cáo/phụ lục, chỉ chia sẻ tối thiểu |

## 19. Checklist tổ chức một cuộc audit quyền riêng tư

### Chuẩn bị và tính độc lập

- [ ] Mục tiêu, phạm vi, thời kỳ, tiêu chí và người nhận kết luận được phê duyệt.
- [ ] Đã xác định nhóm audit, năng lực, quyền tiếp cận, xung đột lợi ích và cơ chế báo cáo độc lập phù hợp.
- [ ] Kế hoạch dựa trên rủi ro cho cá nhân, không chỉ mức phạt hoặc uy tín công ty.
- [ ] Đã lập danh sách sản phẩm, luồng dữ liệu, nhà cung cấp và ngoại lệ ngoài phạm vi.
- [ ] Có kênh cung cấp bằng chứng bảo mật, quyền tối thiểu và thời hạn giữ bằng chứng.

### Thực hiện và thu bằng chứng

- [ ] Kiểm tra cả thiết kế và vận hành kiểm soát, không chỉ quy trình trên giấy.
- [ ] Có đối chiếu thu thập tối thiểu, mục đích, thông báo, lựa chọn và quyền của chủ thể dữ liệu.
- [ ] Có kiểm tra chia sẻ, nhà cung cấp, lưu giữ, xóa, log, backup, API và SDK theo phạm vi.
- [ ] Population và phương pháp chọn mẫu được ghi rõ; không suy diễn tỷ lệ lỗi từ mẫu thuận tiện.
- [ ] Ưu tiên canary, dữ liệu tổng hợp và chứng cứ đã che; không thu quá mức dữ liệu cá nhân.
- [ ] Bằng chứng có nguồn, thời gian, hệ thống, quy trình trích xuất và mức tin cậy.
- [ ] Tình huống nguy cơ cao được chuyển qua quy trình xử lý sự cố khi cần, không chờ hết audit.

### Báo cáo và theo dõi

- [ ] Mỗi phát hiện có tiêu chí, điều kiện thực tế, bằng chứng, tác động cá nhân, nguyên nhân, mức rủi ro và kiến nghị.
- [ ] Phản hồi của chủ kiểm soát được xem xét về dữ kiện nhưng không quyết định thay auditor.
- [ ] Kết luận nêu rõ thời kỳ, phạm vi, hạn chế, mức bất định và không khẳng định an toàn tuyệt đối.
- [ ] CAPA có owner, hạn hoàn thành, biện pháp tạm thời và điều kiện tái kiểm tra.
- [ ] Chỉ đóng phát hiện sau khi có bằng chứng kiểm chứng hiệu lực hoặc quyết định xử lý rủi ro hợp lệ.
- [ ] Báo cáo và bằng chứng nhạy cảm chỉ được chia sẻ đúng người, đúng mục đích và thời hạn.
- [ ] Những phát hiện và thay đổi lớn được đưa vào kế hoạch audit tiếp theo và quy trình Privacy by Design.

## 20. Ghi nhớ

**Audit nội bộ và audit độc lập đều là công cụ xác minh dựa trên tiêu chí, bằng chứng và tính khách quan; khác nhau chủ yếu ở cơ cấu thực hiện, mức độ độc lập, phạm vi và bên sử dụng kết luận.** Không hình thức nào thay thế trách nhiệm vận hành quyền riêng tư hằng ngày hoặc bảo đảm hệ thống “an toàn tuyệt đối”.

Một chương trình audit đáng tin phải **hướng tới tác động với cá nhân**, kiểm tra cả thiết kế lẫn hành vi thực tế, bảo vệ dữ liệu khi thu evidence, đưa ra phát hiện có thể khắc phục và theo dõi đến khi hiệu quả được xác minh. Qua đó, hoạt động đánh giá và audit hỗ trợ các mục tiêu của SECURITY_DATA_PROTECTION_PRIVACY: Privacy by Design, tối thiểu hóa thu thập, minh bạch, chia sẻ có kiểm soát, thực hiện quyền, lưu giữ/xóa đúng mục đích và đánh giá tác động xuyên suốt vòng đời dữ liệu cá nhân.
