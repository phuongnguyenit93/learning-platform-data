# Công bố lộ trình, giới hạn hỗ trợ và cách tiếp nhận yêu cầu

> **Chương:** Sản phẩm nền tảng  
> **Phạm vi:** Internal Developer Platform (IDP) trong Platform Engineering.  
> **Trọng tâm:** Biến định hướng phát triển nền tảng, phạm vi hỗ trợ và quá trình tiếp nhận nhu cầu thành thông tin dễ hiểu, có thể hành động và có thể kiểm chứng đối với các nhóm phát triển.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của roadmap, service offering, tài liệu hỗ trợ và quy trình tiếp nhận yêu cầu trong việc quản lý IDP như một sản phẩm nội bộ.
2. Công bố roadmap theo **vấn đề, kết quả mong đợi và mức cam kết**, phân biệt khám phá, kế hoạch dự kiến, công việc đã cam kết và khả năng đã phát hành.
3. Viết **ma trận phạm vi hỗ trợ** theo người dùng, workload, runtime, môi trường, loại tài nguyên, dữ liệu, hạn mức, version và trạng thái vòng đời.
4. Thiết kế điểm tiếp nhận chung nhưng có cách phân luồng riêng cho **hỏi đáp, lỗi, sự cố, cấp quyền, ngoại lệ, nhu cầu sản phẩm và yêu cầu thay đổi**.
5. Quy định owner, trạng thái xử lý, tiêu chí phân loại, phản hồi, escalation và cách theo dõi từ lúc gửi yêu cầu đến khi đóng vòng phản hồi.
6. Phân biệt thời gian **xác nhận tiếp nhận, đánh giá, phản hồi, khắc phục sự cố và thời gian giao tính năng** để không tạo lời hứa sai.
7. Dùng service catalog, software template, portal, self-service API và các kênh thông báo để công bố cùng một bộ thông tin nhất quán.
8. Đo mức rõ ràng của roadmap, khả năng tự tìm hỗ trợ, chất lượng quy trình tiếp nhận và tác động đến trải nghiệm nhà phát triển.

## 1. Tại sao phải công bố rõ roadmap và giới hạn hỗ trợ?

IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nhưng để người dùng **dám phụ thuộc** vào nền tảng, họ phải biết:

- Hôm nay nền tảng thực sự làm được gì?
- Trường hợp của họ có nằm trong phạm vi được hỗ trợ không?
- Nếu API cấp tài nguyên lỗi, ai chịu trách nhiệm và liên hệ bằng cách nào?
- Một runtime hoặc môi trường chưa hỗ trợ có lộ trình phát triển không?
- Họ có thể nêu nhu cầu hoặc báo vấn đề ở đâu, theo dõi quyết định ra sao?
- Nếu tính năng thay đổi hoặc bị ngừng hỗ trợ, có được báo trước và có đường chuyển đổi không?

Giả sử portal có nút **Create Service**. Một nhóm ứng dụng hiểu rằng có thể tạo workload production, trong khi workflow hiện chỉ hỗ trợ HTTP stateless trên môi trường dev/test. Khi người dùng nhận lỗi sau nhiều bước, họ có thể coi IDP là không đáng tin, dù tính năng vẫn hoạt động đúng với phạm vi mà nhóm nền tảng đã dự định.

Đây là **khoảng cách kỳ vọng**. Giải pháp không chỉ là thêm tài liệu: phạm vi, trạng thái, lộ trình, kênh hỗ trợ và giao diện sản phẩm phải kể cùng một câu chuyện.

### 1.1. Ba thông tin có mục đích khác nhau

| Thông tin | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Service / capability catalog** | IDP hiện cung cấp gì và cho ai? | Cấp PostgreSQL dev/test, hỗ trợ quota tiêu chuẩn |
| **Support policy / service contract** | Có thể kỳ vọng mức phục vụ và trách nhiệm nào? | Có owner, giờ hỗ trợ, trạng thái request, quy trình sự cố |
| **Product roadmap** | Nhóm nền tảng đang cân nhắc hoặc cam kết cải thiện điều gì? | Nghiên cứu hỗ trợ staging cho golden path HTTP |

Roadmap là một định hướng phát triển, không thay thế hợp đồng hỗ trợ đang có. Một hạng mục xuất hiện ở cột **Next** không biến nó thành chức năng người dùng có thể gọi API hôm nay.

### 1.2. Mục tiêu cuối cùng là giảm bất định trong hành trình

Trải nghiệm tốt không bắt buộc IDP hỗ trợ mọi nhu cầu. Một IDP hỗ trợ rõ một loại dịch vụ, cung cấp cách tự hoàn tất đáng tin, và giải thích con đường cho trường hợp chưa hỗ trợ có thể hữu ích hơn portal quảng bá hàng chục khả năng nhưng không phân biệt đang phát triển với đã hoạt động.

Mức minh bạch tốt giúp:

- Người dùng tự chọn đúng golden path và ước lượng việc phải phối hợp.
- Tech lead lập kế hoạch phụ thuộc nền tảng có căn cứ.
- Nhóm bảo mật/SRE hiểu giới hạn và ranh giới trách nhiệm.
- Nhóm platform giảm ticket hỏi lặp lại và phân loại được nhu cầu thật.
- Người quản lý đối chiếu đầu tư với kết quả người dùng thay vì số tính năng đã phát hành.

## 2. Xác định khán giả và nhu cầu thông tin

Không có một trang roadmap duy nhất phục vụ tốt mọi đối tượng. Nội dung cần được phân lớp theo nhu cầu quyết định của người đọc.

| Đối tượng | Cần biết | Cách cung cấp phù hợp |
| --- | --- | --- |
| Lập trình viên chuẩn bị tạo dịch vụ | Khả năng dùng ngay, điều kiện, giới hạn, hướng thao tác | Offering page, template guide và thông báo tại form |
| Tech lead | Roadmap có ảnh hưởng tới kiến trúc hoặc kế hoạch di chuyển không | Roadmap theo vấn đề/kết quả, phạm vi, mức cam kết |
| Nhóm đang vận hành production | Lịch thay đổi, deprecation, ảnh hưởng SLO và hỗ trợ | Release notes, migration guide, thông báo theo nhóm phụ thuộc |
| SRE/on-call | Ai trực, sự cố nào thuộc nền tảng, cách escalation | Runbook, status page, ma trận owner |
| Security/compliance | Chính sách, ngoại lệ, bằng chứng và trách nhiệm | Policy catalog, quy trình phê duyệt và audit |
| Quản lý kỹ thuật/FinOps | Tác động đầu tư, adoption, chi phí, rủi ro | Outcome dashboard, báo cáo quyết định ưu tiên |

**Thiết kế thông tin theo công việc người đọc cần làm.** Lập trình viên muốn biết có tạo PostgreSQL production được không, không nhất thiết đọc toàn bộ tài liệu kiến trúc cấp database. Họ cần câu trả lời ngắn, điều kiện và đường tiếp theo ngay tại nơi thao tác.

## 3. Roadmap sản phẩm IDP nên trình bày điều gì?

Roadmap có giá trị khi giải thích **vấn đề cần giải quyết, nhóm người dùng được phục vụ và kết quả kỳ vọng**. Danh sách công cụ muốn tích hợp chưa đủ để người dùng hiểu tác động.

Ví dụ:

| Công bố theo danh sách tính năng | Công bố theo kết quả |
| --- | --- |
| “Tích hợp thêm Terraform plugin” | “Giảm yêu cầu cấp namespace thủ công cho các nhóm dev/test đủ điều kiện” |
| “Làm dashboard mới” | “Giúp người trực tìm owner, runbook và log ngay từ catalog” |
| “Thêm ba template” | “Rút ngắn hành trình từ tạo repo đến lần deploy thử đầu tiên” |
| “Mở production deployment” | “Xác minh khả năng triển khai production có kiểm soát, owner on-call và rollback rõ ràng” |

Một mục roadmap nên có:

1. **Problem statement:** Công việc nào đang khó, ai bị ảnh hưởng?
2. **Outcome hypothesis:** Điều gì dự kiến cải thiện và đo bằng gì?
3. **Phạm vi dự kiến:** Môi trường, runtime, phân khúc, điều kiện và các loại trừ.
4. **Trạng thái và độ chắc chắn:** Đang khám phá, có kế hoạch, đã cam kết hay đã phát hành.
5. **Đầu mối:** Nhóm chịu trách nhiệm sản phẩm và nơi gửi phản hồi.
6. **Phụ thuộc/rủi ro chính:** Policy, hạ tầng, năng lực on-call, kiểm thử hoặc bên liên quan.
7. **Mốc đánh giá hoặc thời hạn nếu thực sự đã cam kết:** Công bố mức độ tin cậy tương ứng.
8. **Cách nhận biết hoàn tất:** Điều kiện nghiệm thu và hành trình sử dụng được.

### 3.1. Dùng Now / Next / Later có ngữ nghĩa rõ ràng

Cách trình bày đơn giản:

| Mức | Ý nghĩa | Cách diễn đạt |
| --- | --- | --- |
| **Now** | Đang chủ động thực hiện hoặc kiểm chứng trong chu kỳ hiện tại | “Đang pilot luồng cấp namespace dev/test” |
| **Next** | Ứng viên có ưu tiên và phụ thuộc đã nhận diện, chưa chắc có lịch phát hành | “Dự kiến cải thiện quota feedback sau pilot” |
| **Later** | Hướng đầu tư hoặc vấn đề cần nghiên cứu sâu | “Tìm hiểu nhu cầu hỗ trợ workload stateful production” |
| **Released / Supported** | Khả năng đã vận hành và có hợp đồng hỗ trợ được công bố | “Namespace self-service dev/test v1 đã hỗ trợ” |
| **Not planned / Declined** | Chưa đầu tư hoặc không phù hợp sản phẩm trong điều kiện hiện tại | “Chưa có kế hoạch xây CI/CD engine riêng” |

Now / Next / Later là **horizon của roadmap**, không tự nói mức độ cam kết. Một việc đang ở Now nhưng vẫn chỉ là **thử nghiệm** có thể kết thúc mà không phát hành rộng. Nên hiển thị thêm nhãn trạng thái và mô tả chắc chắn.

### 3.2. Phân biệt trạng thái thực hiện và cam kết

Hai chiều độc lập cần công bố:

| Trạng thái | Ý nghĩa với người đọc |
| --- | --- |
| **Discovery** | Đang xác minh nhu cầu, chưa chốt giải pháp hoặc thời hạn |
| **Candidate / Proposed** | Có đề xuất, chưa được ưu tiên hoặc duyệt nguồn lực |
| **Planned** | Có kế hoạch dự kiến; phạm vi và thời hạn còn có thể thay đổi |
| **Committed** | Có owner, phạm vi và thời hạn/mốc đã được tổ chức đồng ý chịu trách nhiệm |
| **In progress** | Đang xây hoặc thử; trạng thái này tự nó không nói có cam kết giao không |
| **Pilot / Preview** | Có người dùng thử trong phạm vi giới hạn, mức hỗ trợ được công bố riêng |
| **Released / Supported** | Đã sẵn sàng theo hợp đồng hỗ trợ và phạm vi xác định |
| **Paused / Cancelled** | Đã dừng hoặc bỏ hướng đầu tư, có lý do và tác động được ghi lại |

Không nên hiển thị **Planned** như **Committed**. Cũng không nên coi một milestone kỹ thuật đã xong là đã phát hành có thể sử dụng nếu chưa có tài liệu, guardrail, hỗ trợ và telemetry.

### 3.3. Khi nào công bố ngày tháng?

Chỉ công bố ngày cụ thể như một cam kết khi đã có:

- Phạm vi đủ rõ và tiêu chí hoàn tất có thể kiểm chứng.
- Người chịu trách nhiệm và nguồn lực phù hợp.
- Phụ thuộc quan trọng được quản lý.
- Đánh giá rủi ro, kiểm thử và kế hoạch hỗ trợ.
- Cơ chế thông báo nếu phạm vi hoặc ngày thay đổi.

Với mục discovery, nên công bố **kỳ đánh giá tiếp theo** thay vì tự tạo ngày phát hành. Ví dụ: “Đánh giá kết quả pilot vào cuối tháng 3” là thông tin về thời điểm ra quyết định; không đồng nghĩa “sẽ hỗ trợ production từ cuối tháng 3”.

## 4. Một mẫu roadmap công khai cho IDP

Ví dụ bên dưới **hoàn toàn giả định**, nhằm minh họa ngôn ngữ và cấu trúc. Các số liệu không phải mục tiêu áp dụng cho mọi doanh nghiệp.

| Chủ đề/outcome | Đối tượng | Horizon | Trạng thái | Phạm vi/điều kiện | Bằng chứng kỳ vọng |
| --- | --- | --- | --- | --- | --- |
| Giảm thời gian tạo HTTP service trên dev | Application teams | Now | Pilot | HTTP stateless, hai runtime đã kiểm thử | p75 đến deploy thử và tỷ lệ self-service hoàn tất |
| Cải thiện lỗi cấp namespace và hướng xin quota | Nhóm dev/test | Now | In progress | Tài nguyên tiêu chuẩn | Giảm thất bại do cấu hình và ticket lặp lại |
| Bổ sung tra cứu owner/runbook đáng tin | Toàn bộ nhóm | Next | Planned | Dịch vụ đã đăng ký catalog | Tăng tỷ lệ metadata hợp lệ và tìm đúng owner |
| Đánh giá nhu cầu PostgreSQL staging | Các nhóm có dữ liệu thử nghiệm | Next | Discovery | Cần làm rõ backup, quota, IAM | Xác minh JTBD, baseline và chi phí hỗ trợ |
| Triển khai production cho stateful workload | Nhóm có workload đặc thù | Later | Candidate | Chưa xác định | Rủi ro, trách nhiệm vận hành, lượng nhu cầu |
| Xây CI/CD engine riêng | Không xác định | — | Not planned | Công cụ hiện có đang được dùng | Chỉ xem lại nếu có khoảng trống chức năng đủ lớn |

### 4.1. Ví dụ mô tả một roadmap item tốt

> **Vấn đề:** Nhóm tạo HTTP service mới phải gửi yêu cầu cấp môi trường và chờ can thiệp thủ công.  
> **Giả thuyết:** Golden path dev/test kết hợp template, cấp namespace theo quota và pipeline chuẩn sẽ tăng tỷ lệ hoàn tất self-service.  
> **Trạng thái:** Pilot; chưa cam kết mở rộng production.  
> **Phạm vi:** HTTP stateless với runtime được liệt kê, namespace tiêu chuẩn và đội đã onboarding.  
> **Chỉ số:** Tỷ lệ yêu cầu đủ điều kiện hoàn tất, p75 từ bắt đầu đến lần deploy đầu tiên, lỗi policy và tài nguyên vô chủ.  
> **Điểm quyết định kế tiếp:** Xem kết quả pilot, rồi quyết định cải tiến, mở rộng hoặc dừng.

Cách trình bày trên làm rõ rằng một hướng đầu tư vẫn đang được kiểm chứng, cho phép người dùng góp ý mà không phải suy đoán mức sẵn sàng.

### 4.2. Roadmap thay đổi là bình thường, nhưng phải có lịch sử

Tổ chức nên lưu:

- Ngày cập nhật, owner và phiên bản roadmap.
- Những mục đổi horizon, trạng thái hoặc phạm vi.
- Lý do thay đổi gắn với phản hồi, chi phí, rủi ro hoặc phụ thuộc.
- Nhóm đang dựa vào cam kết bị ảnh hưởng.
- Đường liên hệ và phương án thay thế.

Nếu một mục **Committed** bị lùi, cần chủ động thông báo cho các nhóm phụ thuộc và nói rõ phạm vi, nguyên nhân, tác động. Với mục **Candidate** hoặc **Discovery**, vẫn nên cập nhật trạng thái nhưng tránh mô tả như một cam kết đã bị thất hứa.

## 5. Ma trận giới hạn hỗ trợ phải cụ thể đến mức người dùng tự quyết định được

Một trang chỉ ghi “Hỗ trợ tạo database” chưa đủ. Người dùng cần biết loại database, phiên bản, môi trường, dữ liệu, quota, backup, ownership và mức hỗ trợ.

Các chiều bắt buộc xem xét:

| Chiều | Câu hỏi |
| --- | --- |
| **Audience** | Ai đủ điều kiện: team, vai trò, quyền, chương trình pilot? |
| **Capability/Offering** | Chính xác hành động nào có thể tự thực hiện? |
| **Workload** | HTTP, worker, batch, stateful, runtime và version nào? |
| **Environment/Region** | Dev/test/staging/production, cloud account và vùng nào? |
| **Data classification** | Có nhận dữ liệu nhạy cảm hoặc yêu cầu tuân thủ riêng không? |
| **Resource limits** | CPU, RAM, storage, số lượng resource, quota và ngân sách? |
| **Lifecycle** | Có hỗ trợ tạo, sửa, nâng cấp, gia hạn, backup, restore và xóa? |
| **Support tier** | Preview, standard, assisted hay ngoài phạm vi? |
| **Responsible owner** | Ai vận hành nền tảng; ai sở hữu workload và dữ liệu? |
| **Failure handling** | Có retry, cleanup, rollback, incident và escalation không? |
| **Compatibility** | API/template version, thời hạn hỗ trợ và migration? |

### 5.1. Phân loại theo mức hỗ trợ

| Mức | Điều người dùng có thể kỳ vọng | Điều nên công bố |
| --- | --- | --- |
| **Standard / Supported** | Có workflow, tài liệu, guardrail, trạng thái và hỗ trợ theo cam kết | SLI/SLO, kênh hỗ trợ, phạm vi, owner và lifecycle |
| **Assisted** | Có thể thực hiện nhưng cần người phối hợp hoặc phê duyệt | Điều kiện, đầu mối, tiêu chí đánh giá, thời gian phản hồi kỳ vọng |
| **Preview / Beta** | Chỉ thử trong phạm vi giới hạn, chức năng có thể thay đổi | Nhóm pilot, hạn chế, chất lượng dự kiến và kênh phản hồi |
| **Out of scope** | IDP chưa có offering hoặc nghĩa vụ hỗ trợ cho trường hợp này | Lý do, lựa chọn thay thế và cách đề xuất |
| **Deprecated** | Còn sử dụng trong thời gian chuyển đổi, không khuyến khích tạo mới | Thời hạn, migration guide và hỗ trợ còn hiệu lực |
| **Retired** | Đã ngừng nhận tạo mới và hoàn tất quá trình ngừng hỗ trợ | Đường thay thế và đầu mối xử lý dữ liệu hoặc phụ thuộc còn lại |

**Out of scope không đồng nghĩa policy violation.** Một nhu cầu production chưa có offering có thể hợp lệ về mặt tổ chức; nó chỉ cần đường đánh giá khác. Ngược lại, trường hợp cố cấp quyền vượt chính sách là vấn đề kiểm soát, không phải chỉ “chưa hỗ trợ”.

### 5.2. Ví dụ ma trận hỗ trợ

Giả sử IDP có ba offering:

| Offering | Được hỗ trợ chuẩn | Có điều kiện | Ngoài phạm vi |
| --- | --- | --- | --- |
| **Tạo HTTP service** | Runtime Java/Node đã kiểm thử, môi trường dev/test | Tùy biến pipeline được đánh giá | Production stateful workload |
| **Cấp namespace** | Dev/test theo quota, owner và IAM hợp lệ | Tăng quota sau phê duyệt | Tạo cluster mới tự động |
| **PostgreSQL dev/test** | Engine/version đã công bố, dung lượng tiêu chuẩn, dữ liệu thử | Dung lượng lớn hơn cần đánh giá | Production HA, phục hồi liên vùng |

Ma trận chỉ mang tính **minh họa**. Mỗi tổ chức tự chọn runtime, quota, chính sách và hỗ trợ thật. Nếu production chưa được hỗ trợ, portal cần hiển thị giới hạn **trước khi** người dùng nhập form dài và gửi yêu cầu.

### 5.3. “Có chức năng” khác với “cam kết vận hành”

Một template có thể tạo repository thành công trong demo nhưng chưa có người hỗ trợ nâng cấp runtime, sửa pipeline khi provider đổi hoặc giải quyết sự cố provisioning. Nó có thể ở **preview** nhưng chưa đủ để gắn nhãn **supported**.

Một offering được công bố chính thức nên có: owner, người dùng đủ điều kiện, đầu vào, đầu ra, điều kiện READY, policy, trạng thái lỗi, hỗ trợ, cách thu hồi và vòng đời. Thông tin này giúp đội phát triển đánh giá có thể phụ thuộc lâu dài không.

## 6. Công bố giờ hỗ trợ, SLO và ranh giới trách nhiệm

Lời hứa “được hỗ trợ” cần nêu hỗ trợ **phần nào, bởi ai, theo kênh nào và trong điều kiện nào**.

### 6.1. Phân biệt chỉ số kỹ thuật với cam kết hỗ trợ

- **SLI (Service Level Indicator):** phép đo như tỷ lệ yêu cầu provisioning thành công hoặc độ trễ API.
- **SLO (Service Level Objective):** mục tiêu chất lượng có cửa sổ đo, ví dụ tỷ lệ yêu cầu hợp lệ hoàn tất trong một khoảng thời gian.
- **SLA (Service Level Agreement):** thỏa thuận chính thức với các nghĩa vụ đi kèm. Không gọi mọi mục tiêu nội bộ là SLA.
- **Support response target:** kỳ vọng thời gian phản hồi/tiếp nhận yêu cầu; khác thời gian khắc phục hoặc giao tính năng mới.

Ví dụ **mức phục vụ giả định**, không phải tiêu chuẩn cho mọi IDP:

| Loại việc | Kênh | Mục tiêu phản hồi ví dụ | Điều không được hiểu nhầm |
| --- | --- | --- | --- |
| Hỏi đáp giờ làm việc | Help channel / ticket | Trong một ngày làm việc | Không bảo đảm tính năng mới sẽ hoàn tất một ngày |
| Lỗi provisioning không nghiêm trọng | Ticket lỗi có request ID | Phản hồi trong một ngày làm việc | Khắc phục có thể cần điều tra và có ETA riêng |
| Sự cố ảnh hưởng nhiều dịch vụ production | Kênh incident/on-call theo chính sách | Theo quy trình ưu tiên sự cố đã công bố | Không gửi như yêu cầu tính năng thông thường |
| Ý tưởng tính năng | Product intake | Xác nhận nhận được và lịch triage định kỳ | Acknowledgement không phải chấp thuận phát triển |
| Ngoại lệ policy | Form/phê duyệt theo thẩm quyền | Theo kỳ đánh giá và mức rủi ro | Gửi yêu cầu không đồng nghĩa được vượt policy |

Không ghi “hỗ trợ 24/7” nếu nền tảng chỉ thu thập cảnh báo tự động nhưng không có người trực xử lý theo mức công bố.

### 6.2. Ma trận trách nhiệm

| Thành phần | Nền tảng chịu trách nhiệm | Nhóm ứng dụng chịu trách nhiệm |
| --- | --- | --- |
| Template và workflow tạo dịch vụ | Tính đúng đắn trong phạm vi được hỗ trợ, tài liệu, nâng version | Chọn cấu hình và duy trì mã nghiệp vụ |
| CI/CD golden path | Pipeline nền tảng, policy tích hợp, khả năng quan sát | Test nghiệp vụ, kiểm tra thay đổi và quyết định phát hành theo quy trình |
| Namespace / tài nguyên tự cấp | Workflow provisioning, quota/policy nền tảng, trạng thái thực thi | Owner tài nguyên, usage hợp lệ, yêu cầu xóa khi không dùng |
| Service catalog | Cơ chế catalog, đồng bộ và quy tắc metadata | Cập nhật thông tin owner hoặc dữ liệu thuộc trách nhiệm nhóm |
| Observability | Preset, tích hợp thu thập và liên kết khi đã cam kết | Metric nghiệp vụ, mức cảnh báo phù hợp, điều tra dịch vụ |
| Sự cố của API nền tảng | Triage, khôi phục và truyền thông theo vai trò | Cung cấp request ID, bằng chứng và phối hợp khi sự cố ảnh hưởng dịch vụ |

Ranh giới có thể khác theo cấu trúc doanh nghiệp. Phải ghi rõ nếu database do một nhóm chuyên trách khác vận hành hoặc một managed service cung cấp backup/restore. **Không ngầm hứa SLO của ứng dụng chỉ vì IDP tạo được hạ tầng.**

## 7. Cách hiển thị thông tin tại đúng điểm người dùng cần

Tài liệu tổng quát quan trọng, nhưng không nên yêu cầu người dùng tự tìm mọi điều kiện trong hàng chục trang.

| Điểm chạm | Nội dung cần thấy |
| --- | --- |
| **Portal trang chủ** | Hành trình phổ biến, trạng thái nền tảng, liên kết roadmap và hỗ trợ |
| **Trang capability/offering** | Mục đích, phạm vi, đủ điều kiện, giới hạn, mức hỗ trợ, owner |
| **Software template** | Runtime, environment, default, guardrail, version và exclusions |
| **Form self-service** | Quyền, quota, dữ liệu bắt buộc, lỗi sớm, xem trước kết quả |
| **API/CLI** | Hợp đồng versioned, status codes, request ID, phương án retry/cleanup |
| **Trang service catalog** | Owner, môi trường, runbook, dashboard, offering và version liên quan |
| **Roadmap** | Vấn đề, outcome, horizon, mức cam kết, phản hồi và thời điểm review |
| **Release notes** | Tính năng mới, thay đổi, tác động, hướng nâng cấp và liên hệ |
| **Help/status page** | Sự cố, kênh hỗ trợ, giờ hỗ trợ, triage và thông tin khôi phục |

Ví dụ: một kỹ sư chọn **Create PostgreSQL** phải thấy ngay “dev/test only; production không nằm trong phạm vi” cùng đường đề xuất production. Chỉ hiển thị thông báo đó sau khi workflow thất bại là quá muộn.

### 7.1. Sử dụng cùng một nguồn thông tin đã quản lý

Để tránh mâu thuẫn, có thể lưu metadata của offering, trạng thái vòng đời và URL hỗ trợ ở nguồn được version hóa, rồi hiển thị trên portal, catalog và API documentation. Roadmap có owner riêng nhưng phải liên kết tới offering đã phát hành.

Khi thông tin thay đổi, cần kiểm tra các điểm hiển thị đang dùng cùng giá trị: trạng thái **preview/supported**, runtime được hỗ trợ, quota, người chịu trách nhiệm và đường escalation.

Không nên đưa ngày “dự kiến hỗ trợ production” vào template dưới dạng khẳng định nếu roadmap chỉ đang ở discovery.

## 8. Thiết kế quy trình tiếp nhận yêu cầu (intake) như một sản phẩm

Một quy trình tiếp nhận tốt phải giúp người dùng gửi đúng loại vấn đề và biết điều gì sẽ xảy ra tiếp theo. Nếu chỉ có một kênh chat lớn không có phân loại, nhóm nền tảng dễ mất yêu cầu, khó phân tích xu hướng và người gửi không biết kết quả.

Mục tiêu của intake:

- Thu đủ ngữ cảnh để xác định đúng việc.
- Giảm nhập lại dữ liệu đã có, nhất là owner, offering và request ID.
- Chuyển đến owner phù hợp.
- Cho người gửi theo dõi trạng thái, biết lý do và bước kế tiếp.
- Đưa nhu cầu lặp lại về product discovery và roadmap.
- Không làm chậm đường xử lý sự cố cần khẩn cấp.

### 8.1. Những loại yêu cầu không nên xử lý giống nhau

| Loại yêu cầu | Đặc trưng | Đường xử lý thích hợp |
| --- | --- | --- |
| **How-to / hỏi đáp** | Người dùng chưa biết cách thực hiện | Tài liệu, help channel, onboarding |
| **Bug / workflow failure** | Một khả năng được hỗ trợ hoạt động sai | Bug triage, severity, logs/correlation ID |
| **Incident** | Có gián đoạn đang diễn ra hoặc ảnh hưởng đáng kể | Quy trình incident, on-call và trạng thái sự cố |
| **Access / entitlement** | Cần quyền hợp lệ để dùng khả năng | Quy trình IAM/approval |
| **Resource quota / exception** | Cấu hình ngoài hạn mức hoặc chính sách | Đánh giá rủi ro, quota và thẩm quyền |
| **Feature / capability request** | Nhu cầu chưa được đáp ứng trong phạm vi sản phẩm | Product discovery, đánh giá tác động |
| **Documentation issue** | Hướng dẫn sai, thiếu hoặc lỗi thời | Docs owner, sửa nội dung và xác nhận |
| **Change / deprecation concern** | Dịch vụ bị ảnh hưởng bởi phiên bản hoặc ngừng hỗ trợ | Migration owner và kế hoạch chuyển đổi |

Một sự cố production không được xếp hàng cùng các ý tưởng template mới; một feature request không được gắn mức khẩn cấp của sự cố chỉ vì người gửi cần trước ngày dự kiến.

### 8.2. Một điểm bắt đầu, nhiều tuyến xử lý

~~~mermaid
flowchart TD
    A["Người dùng cần hỗ trợ / đề xuất"] --> B["Điểm vào IDP: Help / Request"]
    B --> C{"Loại vấn đề?"}
    C -->|Incident| D["On-call + incident process"]
    C -->|Bug| E["Platform bug triage"]
    C -->|How-to| F["Docs + support"]
    C -->|Access / quota| G["Entitlement hoặc exception owner"]
    C -->|Capability request| H["Product discovery + backlog"]
    C -->|Deprecation| I["Migration / lifecycle owner"]
    D --> J["Trạng thái, phản hồi và kết quả"]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Cập nhật tài liệu, product signals và roadmap"]
~~~

Có thể dùng portal, ticketing tool và chat đang có. Không bắt buộc xây một ticket system riêng; yêu cầu quan trọng là **quy trình và trạng thái được kết nối**, có owner và dữ liệu phản hồi.

## 9. Thiết kế biểu mẫu yêu cầu đủ thông tin nhưng không gây quá tải

Người dùng muốn làm nhanh; nhóm xử lý muốn có đủ dữ liệu. Cần thiết kế trường bắt buộc theo loại yêu cầu, không đưa cùng một biểu mẫu dài cho mọi trường hợp.

### 9.1. Trường chung

| Trường | Lý do |
| --- | --- |
| Request ID | Tra cứu, chống thất lạc và liên kết tiến trình |
| Loại yêu cầu | Phân luồng đến owner phù hợp |
| Người gửi và nhóm | Trách nhiệm và kênh phản hồi |
| Capability/offering hoặc dịch vụ liên quan | Hiểu phạm vi và owner |
| Mục tiêu công việc | Biết người dùng đang cố hoàn tất gì |
| Ảnh hưởng hiện tại | Đánh giá mức độ và rủi ro |
| Thời điểm bắt đầu / xảy ra | Phân tích sự cố và tần suất |
| Environment, version, request ID kỹ thuật | Tái hiện khi cần |
| Bằng chứng không nhạy cảm | Lỗi, dấu thời gian, link log hoặc correlation ID |
| Quyền chia sẻ và mức nhạy cảm | Tránh đưa token, secret hoặc dữ liệu nhạy cảm vào ticket |

### 9.2. Trường riêng theo loại

**Feature request** nên ưu tiên thông tin vấn đề: ai bị ảnh hưởng, tần suất, cách làm hiện tại, tác động, kết quả mong muốn và điều kiện cần đáp ứng. Không bắt người gửi thiết kế giải pháp hoàn chỉnh.

**Bug** cần bước tái hiện, kết quả mong đợi/thực tế, version, environment, correlation ID và thời điểm.

**Incident** cần dấu hiệu gián đoạn, mức ảnh hưởng, dịch vụ/môi trường, bắt đầu lúc nào, giải pháp khắc phục tạm và kênh liên lạc khẩn cấp.

**Exception/quota** cần tài nguyên, điều kiện vượt giới hạn, lý do, thời hạn, owner, dữ liệu hoặc rủi ro và cách kiểm soát bù.

### 9.3. Ví dụ một yêu cầu tính năng

~~~yaml
kind: PlatformProductRequest
apiVersion: platform.example.org/v1
metadata:
  id: PR-2027-014
  submittedBy: team-payments
  category: capability-request
spec:
  job: "Tao moi truong staging cho dich vu HTTP"
  currentWorkaround: "Mo ticket va cho cap namespace"
  affectedTeams: 4
  frequencyPerMonth: 12
  desiredOutcome: "Tu hoan tat provision trong quota"
  currentImpact: "Cho phe duyet va ban giao thu cong"
  requestedScope:
    environment: staging
    workload: http-stateless
  constraints:
    - iam
    - quota
    - cost-owner
  evidence:
    - "link-to-aggregated-ticket-summary"
  status: submitted
~~~

Lược đồ trên **chỉ minh họa cách ghi thông tin sản phẩm**, không phải schema mặc định của công cụ IDP hay dữ liệu của một tổ chức thật. Không nên bắt người dùng tự tính số liệu chính xác nếu họ chưa có; cho phép gửi dữ liệu ước lượng và đánh dấu mức tin cậy.

## 10. Trạng thái xử lý rõ ràng tạo niềm tin

Một yêu cầu gửi đi rồi biến mất là một trải nghiệm sản phẩm thất bại, dù nền tảng giải quyết tốt các chức năng kỹ thuật khác.

### 10.1. Vòng đời cho nhu cầu sản phẩm

| Trạng thái | Nghĩa | Điều người dùng được biết |
| --- | --- | --- |
| **Submitted** | Hệ thống đã nhận | ID, thời điểm và kênh tra cứu |
| **Acknowledged** | Owner hoặc cơ chế tiếp nhận đã xác nhận | Ai phụ trách và kỳ triage dự kiến |
| **Needs information** | Thiếu dữ liệu để hiểu vấn đề | Câu hỏi cụ thể và cách bổ sung |
| **Under discovery** | Đang xác minh vấn đề, quy mô, phương án | Việc đang học và kỳ cập nhật |
| **Accepted to backlog** | Nhu cầu được ghi nhận, chưa đồng nghĩa cam kết giao | Vấn đề được theo dõi và điều kiện ưu tiên |
| **Planned / Committed** | Có kế hoạch hoặc cam kết ở mức công bố | Phạm vi, owner và mức chắc chắn |
| **Delivered** | Khả năng đã phát hành trong phạm vi xác định | Link offering, hướng dẫn, version và giới hạn |
| **Declined / Not now** | Chưa chọn đầu tư hoặc ngoài chiến lược | Lý do chính và lựa chọn thay thế nếu có |
| **Closed / Superseded** | Đã đóng hoặc nhập vào nhu cầu khác | Kết quả và liên kết liên quan |

Không phải mọi request cần đi qua đủ các trạng thái. Một câu hỏi how-to có thể được giải quyết trong một lần hỗ trợ; một incident đi theo quy trình khẩn cấp riêng.

### 10.2. Sơ đồ vòng phản hồi

~~~mermaid
flowchart LR
    A["Submitted"] --> B["Acknowledged"]
    B --> C{"Đủ thông tin?"}
    C -->|Không| D["Needs information"]
    D --> C
    C -->|Có| E["Discovery / triage"]
    E --> F{"Quyết định"}
    F -->|Ưu tiên| G["Planned / committed"]
    F -->|Chưa làm| H["Declined / deferred + lý do"]
    G --> I["Pilot / released + support"]
    I --> J["Phản hồi kết quả cho người gửi"]
    H --> J
    J --> K["Bài học đưa vào roadmap / docs"]
~~~

**Acknowledged không phải Accepted**, và **Accepted to backlog không phải Committed delivery**. Đây là ranh giới ngôn ngữ đặc biệt quan trọng để không hứa quá khả năng.

## 11. Triage và ưu tiên yêu cầu dựa trên tác động

Sau khi tiếp nhận, nhóm nền tảng cần phân loại theo bản chất và rủi ro trước khi chấm điểm sản phẩm.

### 11.1. Luồng quyết định cơ bản

1. Có phải sự cố đang diễn ra, rủi ro bảo mật hoặc nghĩa vụ tuân thủ có thời hạn không? Nếu có, chuyển đúng quy trình.
2. Yêu cầu có nằm trong khả năng **đã cam kết hỗ trợ** nhưng đang hỏng không? Nếu có, xử lý bug/incident tùy mức ảnh hưởng.
3. Người gửi có thiếu quyền hoặc cấu hình sai mà tài liệu có thể giúp tự sửa không?
4. Có nhu cầu ngoài scope nhưng hợp lệ theo chính sách không? Gửi product discovery hoặc quy trình assisted.
5. Có trùng với một nhu cầu đã ghi nhận không? Liên kết bằng chứng và giữ người gửi có thể theo dõi.
6. Nếu là cơ hội đầu tư mới, đánh giá giá trị, độ phủ, tần suất, rủi ro, chi phí duy trì, khả năng tái sử dụng và độ tin cậy.

### 11.2. Bảng tiêu chí cho feature/capability request

| Tiêu chí | Câu hỏi | Bằng chứng gợi ý |
| --- | --- | --- |
| **JTBD và mức đau** | Công việc nào bị chặn hoặc khó khăn? | Phỏng vấn, quan sát, hành trình |
| **Reach** | Bao nhiêu nhóm và yêu cầu đủ điều kiện được hưởng lợi? | Nhóm người dùng và số ticket |
| **Frequency** | Công việc xuất hiện bao nhiêu lần theo kỳ? | Telemetry, lịch sử yêu cầu |
| **Impact** | Có giảm thời gian, lỗi, hỗ trợ hoặc rủi ro không? | Baseline và giả thuyết outcome |
| **Constraints** | Yêu cầu IAM, dữ liệu, policy và vận hành là gì? | Security/SRE/FinOps review |
| **Dependency** | Có mở khóa nhiều golden path không? | Capability graph |
| **TCO** | Xây, hỗ trợ, duy trì, nâng version và ngừng hỗ trợ tốn bao nhiêu? | Ước lượng 12–24 tháng |
| **Confidence** | Có đủ bằng chứng chưa hay cần pilot? | Nguồn, số mẫu, độ tin cậy |

Độ lớn tiếng nói của người gửi, số lượt thả biểu tượng trong chat hoặc thứ tự đến trước không phải các tiêu chí duy nhất để quyết định roadmap.

### 11.3. Khi từ chối hoặc hoãn vẫn cần phản hồi hữu ích

Một thông báo có thể nói:

> “Nhu cầu tạo PostgreSQL production đã được ghi nhận. Offering hiện chỉ hỗ trợ dev/test; production cần đánh giá backup, phục hồi và owner trực sự cố. Trong chu kỳ hiện tại nhóm chưa cam kết mở offering. Chúng tôi sẽ đánh giá nhu cầu và chi phí ở kỳ review kế tiếp; trường hợp cần ngay hãy dùng quy trình tài nguyên production hiện có.”

Thông báo này giúp người gửi biết **lý do, giới hạn hiện tại, đường thay thế và bước tiếp theo**. Tránh câu “không nằm trong roadmap” khi roadmap chưa giải thích vì sao.

## 12. Thiết kế đường hỗ trợ cho sự cố và yêu cầu khẩn cấp

Một incident cần tốc độ và sự phối hợp khác với feature intake.

### 12.1. Nhận biết trường hợp phải vào incident

Ví dụ:

- API provisioning hoặc triển khai nền tảng đồng loạt thất bại.
- IDP đang cấp quyền sai hoặc cho phép bypass policy quan trọng.
- Một golden path production đã được cam kết bị gián đoạn rộng.
- Một chức năng hỗ trợ nhiều nhóm làm ảnh hưởng trực tiếp khả năng khôi phục dịch vụ.

Tổ chức cần có quy định severity và mức ưu tiên của riêng mình. Không nên tự suy ra từ “production” rằng mọi ticket đều có cùng mức độ khẩn cấp; cần xét phạm vi, ảnh hưởng và đường khắc phục tạm.

### 12.2. Thông tin status nên được cập nhật theo sự kiện

Một trang trạng thái có thể hiển thị: thành phần bị ảnh hưởng, thời điểm phát hiện, triệu chứng, phạm vi, workaround nếu có, thời điểm cập nhật tiếp theo và trạng thái khôi phục. Khi đã kết thúc, cung cấp đường đến post-incident review phù hợp.

Không hứa thời điểm khôi phục chính xác khi chưa có cơ sở. Có thể công bố **thời điểm cập nhật thông tin tiếp theo** mà không biến nó thành ETA khôi phục.

### 12.3. Phản hồi cho sự cố nên có mẫu thống nhất

Ví dụ thông báo minh họa:

> “Từ 09:20, một số yêu cầu cấp namespace dev/test gặp lỗi timeout. Nhóm Platform đang điều tra; các workload đang chạy chưa có dấu hiệu bị ảnh hưởng theo thông tin đã xác nhận. Yêu cầu mới có thể bị chậm. Cập nhật tiếp theo sẽ được đăng ở trang trạng thái khi có thông tin mới.”

Không đoán nguyên nhân hoặc phạm vi trước khi có bằng chứng. Khi status page và help channel cùng tồn tại, liên kết về một thông tin nguồn để tránh truyền thông mâu thuẫn.

## 13. Công bố thay đổi, release notes và ngừng hỗ trợ

Công bố roadmap chỉ là một phần công việc. Khi sản phẩm đã được dùng, thay đổi version hoặc phạm vi có thể ảnh hưởng trực tiếp đến nhóm ứng dụng.

### 13.1. Thông báo phát hành cần có gì?

Một release note nên gồm:

- **Thay đổi:** Có hành động, cấu hình, quota, template, API hoặc policy nào khác trước?
- **Ai bị ảnh hưởng:** Team, môi trường, loại dịch vụ, version.
- **Trạng thái:** Preview, supported, deprecated hoặc retired.
- **Hành động cần làm:** Cần nâng cấp, đổi cấu hình, kiểm tra quyền hay không?
- **Tính tương thích:** Có thay đổi phá vỡ hợp đồng hay migration?
- **Ngày và mốc:** Thời điểm áp dụng, thời hạn khi đã được quyết định.
- **Đầu mối:** Ai hỗ trợ và kênh báo lỗi.
- **Bằng chứng phát hành:** Tài liệu và điều kiện nghiệm thu đã xác minh.

### 13.2. Với thay đổi breaking hoặc deprecation

Một quá trình có trách nhiệm:

1. Xác định offering và version bị ảnh hưởng.
2. Tra cứu người đang phụ thuộc từ catalog, telemetry, configuration hoặc các nguồn tin cậy khác.
3. Phân tích mức ảnh hưởng, dữ liệu/tài nguyên phải di chuyển và khả năng rollback.
4. Công bố lý do, ngày ngừng hỗ trợ nếu đã xác nhận và hành trình thay thế.
5. Cung cấp migration guide, công cụ chuyển nếu cần và hỗ trợ theo mức phù hợp.
6. Đo số người chưa chuyển và xử lý trường hợp còn phụ thuộc.
7. Ngừng tạo mới, thu hồi hoặc retire theo kế hoạch được phê duyệt.

Một thông báo **Deprecated** không có nghĩa capability đã ngừng hoạt động ngay. Một version **Retired** không thể tiếp tục được quảng bá như một tùy chọn mới trên portal.

### 13.3. Tránh thay đổi âm thầm trong golden path

Ví dụ nhóm nền tảng đổi default resource preset hoặc pipeline version. Các dịch vụ tạo mới có thể bị ảnh hưởng trong khi dịch vụ cũ vẫn dùng cấu hình trước đó. Cần nói rõ thay đổi áp dụng **cho tạo mới hay cho cả dịch vụ đang chạy**. Nếu thay đổi do mandatory policy, phải xác định nghĩa vụ chuyển đổi theo scope và thời điểm.

## 14. Mẫu metadata liên kết roadmap, offering và kênh hỗ trợ

Có thể dùng một nguồn metadata có version để portal và tài liệu đọc nhất quán. Ví dụ dưới đây là **schema minh họa**, không phải chuẩn của Backstage, một hệ thống ticket hay một API được triển khai thực tế.

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformOffering
metadata:
  id: namespace-devtest
  title: Namespace self-service cho dev/test
  owner: platform-engineering
spec:
  status: supported
  value: "Cap namespace co quota ma khong can ticket thu cong"
  audience:
    - onboarded-application-teams
  scope:
    environments: [dev, test]
    workloadKinds: [http, worker]
    excluded:
      - production
      - custom-cluster
  prerequisites:
    - valid-owner
    - namespace-create-entitlement
    - available-quota
  inputs:
    - serviceId
    - owner
    - environment
    - resourcePreset
  outputs:
    - requestId
    - namespaceName
    - statusUrl
  readyCondition: "READY and accessCheck=PASS"
  guardrails:
    - role-based-access
    - resource-quota
    - audit
  lifecycle:
    version: "1"
    deprovisionSupported: true
  support:
    ownerTeam: platform-engineering
    channel: platform-help
    hours: business-hours
    incidentRoute: platform-oncall
    documentation: https://docs.example.org/platform/namespace-devtest
  roadmap:
    linkedTopic: improved-quota-remediation
    plannedFeaturesAreSupported: false
~~~

Chỉ công bố status **supported** khi workflow, policy, kết quả, tài liệu, owner và hỗ trợ đã thực sự đáp ứng hợp đồng. Thuộc tính roadmap chỉ là liên kết tới định hướng liên quan; không làm mở rộng scope của offering.

### 14.1. Metadata intake có thể phân luồng tự động

Ví dụ một request:

~~~json
{
  "requestId": "PR-152",
  "category": "capability-request",
  "offeringId": "namespace-devtest",
  "submittedByTeam": "team-orders",
  "summary": "Can namespace staging theo quota",
  "job": "Trien khai thu nghiem truoc production",
  "frequencyEstimatePerMonth": 6,
  "status": "ACKNOWLEDGED",
  "ownerTeam": "platform-product",
  "nextReviewWindow": "next-monthly-triage"
}
~~~

Người gửi có thể biết request đã đến đúng nhóm nào, thông tin tiếp theo cần có gì và lúc nào sẽ được đánh giá. Các field không nên bắt buộc có giá trị nếu người gửi chưa thể biết, đặc biệt là tần suất và chi phí.

## 15. Mô hình vận hành trách nhiệm công bố và tiếp nhận

Roadmap, catalog, hỗ trợ và triage phải có owner để không trở thành những trang thông tin lỗi thời.

| Công việc | Chủ trì thường gặp | Phối hợp |
| --- | --- | --- |
| Roadmap, phân khúc người dùng, outcome và ưu tiên | Platform product owner / platform lead | Application teams, engineering managers |
| Trạng thái offering, scope, API/template version | Capability owner của platform team | Security, SRE, technical writers |
| Tài liệu, khả năng khám phá và thông báo | DevEx/documentation owner | Platform engineering, representatives |
| Bug triage và reliability | Nhóm vận hành capability | SRE, provider owners |
| Incident, status communication | Incident commander hoặc on-call theo quy trình | Capability owner và nhóm bị ảnh hưởng |
| Policy exception và quyền | Owner của chính sách/IAM | Platform, Security, Compliance |
| Product intake, deduplication và phản hồi | Product owner / DevEx | Những nhóm gửi yêu cầu |
| Release notes và deprecation | Release/lifecycle owner | Những nhóm đang phụ thuộc |
| Đánh giá hiệu quả, chỉ số và chi phí | Product owner cùng platform engineering | FinOps, SRE, quản lý kỹ thuật |

Tên vai trò thay đổi theo quy mô tổ chức, nhưng mỗi trách nhiệm phải có một người hoặc nhóm đầu mối rõ ràng.

### 15.1. Nhịp vận hành có thể duy trì được

Một chu kỳ phù hợp có thể gồm:

- **Liên tục:** Nhận sự cố, lỗi và vấn đề cấp quyền qua đường hỗ trợ.
- **Hàng tuần hoặc theo nhịp đội:** Triage backlog mới, deduplicate và phản hồi người gửi.
- **Hàng tháng:** Review xu hướng JTBD, nguyên nhân ticket lặp, outcome của capability, chi phí và roadmap.
- **Trước mỗi phát hành lớn:** Cập nhật offering contract, docs, release notes, migration và thông báo cho nhóm liên quan.
- **Định kỳ theo vòng đời:** Kiểm tra metadata hỗ trợ, owner, URL tài liệu, SLO và offering sắp deprecated.

Đây là nhịp **tham khảo**, có thể điều chỉnh theo quy mô. Quan trọng là người gửi biết khi nào quy trình được xem xét và có kỳ vọng phản hồi rõ ràng.

## 16. Đo chất lượng công bố và tiếp nhận

Một roadmap có hàng trăm lượt xem chưa chắc dễ hiểu. Một help channel nhiều tin nhắn chưa chắc hỗ trợ tốt. Nên đo **khả năng người dùng tự quyết định và hoàn tất công việc**.

| Mục tiêu | Chỉ số | Cách đọc |
| --- | --- | --- |
| Biết đúng phạm vi hỗ trợ | Tỷ lệ người dùng chọn đúng offering sau khi xem scope | Phỏng vấn hoặc kiểm tra tác vụ; không chỉ page view |
| Giảm yêu cầu bị gửi sai kênh | Tỷ lệ ticket chuyển tuyến / tổng ticket | Theo loại và nguyên nhân |
| Xác nhận tiếp nhận minh bạch | Thời gian từ submitted đến acknowledged | Phân biệt acknowledgment tự động với owner nhận xử lý |
| Phản hồi có ích | Tỷ lệ yêu cầu có owner và quyết định/next step rõ | Cần xem cả chất lượng lý do |
| Người dùng theo dõi được tiến trình | Tỷ lệ request có trạng thái cập nhật trong kỳ công bố | Phân biệt request product với incident |
| Giảm hỗ trợ thủ công | Số câu hỏi lặp lại / 100 hành trình đủ điều kiện | Theo nhóm và chủ đề |
| Roadmap đáng tin | Tỷ lệ mục committed đạt phạm vi/mốc; lý do thay đổi | Không gộp discovery với committed |
| Khả năng tự phục vụ | Tỷ lệ hành trình đủ điều kiện hoàn tất mà không cần can thiệp | Đo tại kết quả cuối, không chỉ API accepted |
| Chất lượng hỗ trợ | Thời gian khôi phục theo severity; phản hồi sau xử lý | Không biến SLA phản hồi thành SLA khôi phục |
| Quản lý vòng đời | Số consumer còn phụ thuộc version sắp nghỉ hưu | Hành động trước thời hạn |
| Giá trị product intake | Tỷ lệ vấn đề lặp lại được xác minh, thử nghiệm và giải quyết | Không lấy số feature được chấp thuận làm thước đo duy nhất |

### 16.1. Ví dụ đọc số liệu intake

Trong một tháng giả định có 120 lượt liên hệ IDP:

- 40 yêu cầu how-to;
- 32 lỗi hoặc khó khăn với một capability đã hỗ trợ;
- 20 đề xuất capability mới;
- 18 vấn đề quyền/quota;
- 10 yêu cầu liên quan thay đổi hoặc deprecation.

Sau phân loại, 28 lượt how-to lặp lại cùng hai vấn đề về hướng dẫn và 15 lỗi workflow xảy ra tại cùng một bước provisioning.

Thông tin này không chứng minh phải xây 20 feature mới. Nó có thể cho thấy **việc sửa một trang tài liệu và một bước provisioning** mang lại nhiều giá trị hơn việc thêm offering mới. Để xác nhận, đo tỷ lệ hoàn tất và số lần cần hỗ trợ sau khi sửa.

### 16.2. Phân biệt mẫu số cho hai thước đo

Giả sử 80 yêu cầu tạo môi trường trong tháng:

- 50 yêu cầu thuộc phạm vi tự phục vụ đã công bố;
- 42 trong 50 yêu cầu đủ điều kiện hoàn tất không cần can thiệp;
- 30 yêu cầu thuộc môi trường hoặc cấu hình chưa hỗ trợ.

Khi đó:

\[
\text{Coverage}=\frac{50}{80}=62{,}5\%
\]

\[
\text{Self\text{-}service completion in scope}=\frac{42}{50}=84\%
\]

\[
\text{Fully self\text{-}served demand}=\frac{42}{80}=52{,}5\%
\]

Ba chỉ số trả lời các câu hỏi khác nhau. Coverage thấp có thể là cơ hội mở rộng phạm vi; completion thấp trong scope thường chỉ ra vấn đề workflow, tài liệu hoặc support. Cả hai cần đi kèm guardrail về lỗi chính sách, sự cố và tài nguyên vô chủ.

### 16.3. Đánh giá chất lượng thông tin qua thử nghiệm người dùng

Cho một người mới thực hiện các nhiệm vụ:

1. Tìm xem PostgreSQL production có được IDP hỗ trợ không.
2. Biết ai giúp khi namespace tự cấp bị kẹt.
3. Phân biệt tính năng preview với tính năng đã supported.
4. Gửi đề xuất runtime mới mà không cần tự thiết kế giải pháp.
5. Tìm lý do một request đã đóng và kỳ xem xét tiếp theo.

Quan sát thời gian, số lần chuyển trang, chọn nhầm kênh và câu trả lời sai. **Đây là các phép thử trải nghiệm**, có thể phát hiện vấn đề mà dashboard lượt xem không cho thấy.

## 17. Tình huống thực hành xuyên suốt

**Bối cảnh giả định:** Công ty Minh Phát có 16 nhóm phát triển. IDP cung cấp service catalog, hai software template HTTP, API cấp namespace dev/test, pipeline chuẩn và liên kết tới hệ thống observability. Một số nhóm chuẩn bị xây dịch vụ staging và production.

Các vấn đề xuất hiện:

- Roadmap hiện là một bảng gồm tên plugin và ngày dự kiến, không có mức cam kết.
- Portal không cho biết rõ production nằm ngoài scope của API cấp namespace.
- Người dùng gửi yêu cầu vào chat; nhiều tin nhắn không có owner hoặc trạng thái.
- Một nhóm nhầm mục “Support PostgreSQL” trên roadmap với một offering đã phát hành.
- Lỗi provisioning phải hỏi trực tiếp từng kỹ sư platform vì không thấy request ID hoặc đường xem trạng thái.

### 17.1. Thiết kế lại lời hứa sản phẩm

Nhóm nền tảng công bố:

> “IDP hỗ trợ tự khởi tạo HTTP service và cấp namespace tiêu chuẩn trên dev/test cho các nhóm đủ điều kiện. Workflow trả request ID, trạng thái và kết quả READY khi môi trường thực sự có thể sử dụng. Production và database stateful chưa nằm trong offering này; nhu cầu tương ứng được tiếp nhận qua quy trình đánh giá riêng.”

Đây là thông tin hành động được: ai được dùng, làm được gì, điều kiện hoàn tất, giới hạn và bước tiếp theo.

### 17.2. Chuyển roadmap theo outcome

Thay vì “Plugin PostgreSQL tháng 6”, roadmap ghi:

| Vấn đề | Trạng thái | Kết quả mong đợi | Giới hạn / phụ thuộc |
| --- | --- | --- | --- |
| Người dùng thiếu thông tin quota khi cấp namespace | In progress | Giảm lỗi và yêu cầu hỗ trợ lặp lại | Chỉ cho dev/test |
| Một số team muốn môi trường staging | Discovery | Xác minh số lượng, policy, chi phí và trách nhiệm | Chưa có cam kết phát hành |
| Service catalog thiếu owner đáng tin | Planned | Tăng tỷ lệ tìm đúng owner/runbook | Phụ thuộc nguồn team registry |
| PostgreSQL production | Candidate | Đánh giá nhu cầu và yêu cầu vận hành | Chưa có offering hoặc ngày hỗ trợ |

Tại mỗi mục có owner và nơi gửi phản hồi. Người dùng có thể biết việc nào đã hỗ trợ, việc nào còn đang nghiên cứu.

### 17.3. Thiết kế lại intake

Nhóm đặt điểm vào **Help & Requests** với các lựa chọn “Báo lỗi”, “Sự cố”, “Quyền/quota”, “Đề xuất khả năng”, “Hướng dẫn”, “Vấn đề deprecation”. Người dùng có thể xem request ID và trạng thái.

Feature requests được product owner triage định kỳ theo tác động, tần suất, phạm vi và TCO. Sự cố thực được chuyển thẳng tới tuyến incident; không chờ cuộc họp roadmap.

### 17.4. Chạy pilot và xem phản hồi

Sau khi công bố rõ scope và intake, nhóm theo dõi một tháng:

| Chỉ số minh họa | Trước | Sau | Cách đọc |
| --- | ---: | ---: | --- |
| Yêu cầu cấp môi trường gửi sai loại ticket | 18/60 | 6/58 | Tín hiệu thông tin rõ hơn |
| Request product có owner và next step hiển thị | 8/25 | 23/26 | Tiến bộ về minh bạch |
| Hỏi lặp “Production đã hỗ trợ chưa?” | 14 lượt | 4 lượt | Cần kiểm tra thêm theo nhóm người dùng |
| Tỷ lệ cấp namespace self-service thành công trong scope | 35/45 | 43/49 | Workflow có thể đã cải thiện; không quy hết cho tài liệu |
| Yêu cầu production ngoài scope | 15 | 16 | Nhu cầu chưa được phục vụ vẫn tồn tại |

**Số liệu đều là ví dụ.** Việc giảm câu hỏi không tự chứng minh người dùng hoàn thành công việc nhanh hơn. Nhóm cần kết hợp khảo sát, p75 thời gian theo hành trình và guardrail trước khi quyết định mở rộng offering.

Kết quả quan trọng nhất là người dùng **biết hiện tại có thể kỳ vọng điều gì, yêu cầu chưa hỗ trợ đi đâu và sẽ nhận được phản hồi ra sao**.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Roadmap chỉ gồm danh sách công cụ | Người dùng không biết tác động hay phạm vi | Viết problem statement và outcome |
| Dùng mọi hạng mục roadmap như lời hứa có ngày giao | Mất niềm tin khi discovery thay đổi | Tách candidate, planned, committed và released |
| Đưa tính năng đang pilot lên catalog dưới nhãn supported | Người dùng phụ thuộc khi chưa có hỗ trợ | Công bố preview, giới hạn và trách nhiệm |
| Không nói rõ production ngoài scope | Người dùng phát hiện quá muộn | Hiển thị exclusions ngay tại offering/form/API |
| Ghi “hỗ trợ 24/7” thiếu on-call thực tế | Tạo kỳ vọng không đáp ứng | Nêu kênh, giờ, severity và người chịu trách nhiệm |
| Một kênh chat nhận tất cả yêu cầu | Incident, bug và idea lẫn nhau | Có điểm vào chung nhưng tuyến xử lý riêng |
| Xác nhận nhận ticket rồi im lặng | Người dùng không biết kết quả | Status, owner, kỳ review và phản hồi đóng vòng |
| Từ chối yêu cầu chỉ bằng “không có roadmap” | Người dùng không biết lý do hay lựa chọn khác | Giải thích quyết định và đường tiếp theo |
| Không liên kết request trùng | Bị thổi phồng tần suất nhu cầu | Deduplicate, liên kết người quan tâm và bằng chứng |
| Không đo tỷ lệ ngoài scope | Báo self-service thành công cao nhưng độ phủ thấp | Đo coverage và completion song song |
| Thay template/API mà không thông báo | Break workflow của nhóm phụ thuộc | Version, release notes và migration |
| Chủ sở hữu tài liệu và support không rõ | Thông tin lỗi thời, không ai cập nhật | Gắn owner và chu kỳ kiểm tra |
| Đánh đồng response time với fix/delivery time | Người gửi hiểu sai cam kết | Tách từng loại thời gian và mức chắc chắn |

## 19. Bài tập áp dụng

Bạn là platform product owner của một IDP hỗ trợ hai offering: **Create HTTP Service Dev/Test** và **Provision Namespace Dev/Test**. Công ty có 20 nhóm ứng dụng. Trong quý, 5 nhóm đề xuất database production, 8 nhóm muốn template Node.js, 3 nhóm gặp lỗi quyền thường xuyên, một service catalog có owner lỗi thời và một incident làm API cấp namespace ngừng hoạt động.

### Yêu cầu

1. Viết trang **Support Scope** có danh sách trường hợp chuẩn, assisted, preview và out of scope, gồm quyền, workload, environment, quota và trách nhiệm.
2. Tạo ba mục roadmap theo **vấn đề và outcome**; gán horizon, trạng thái và mức chắc chắn phù hợp.
3. Thiết kế một lối vào “Help & Requests” nhưng phân luồng riêng cho incident, bug, access và capability request.
4. Mô tả state machine của một feature request từ lúc gửi đến quyết định; giải thích khi nào việc vào backlog chưa được coi là cam kết giao.
5. Viết một phản hồi mẫu cho yêu cầu database production chưa hỗ trợ, có lý do và đường xử lý.
6. Thiết kế nội dung release note nếu template HTTP thay đổi default runtime và một version API sắp deprecated.
7. Đặt bốn chỉ số đo độ rõ scope/intake và ba chỉ số đo outcome/guardrail của golden path.
8. Đề xuất nhịp review và người chịu trách nhiệm cập nhật roadmap, tài liệu hỗ trợ và trạng thái sản phẩm.

### Gợi ý đáp án

**Support scope:** Được hỗ trợ là HTTP service stateless và namespace tiêu chuẩn trên dev/test với IAM, quota, owner và pipeline được công bố. Production database là ngoài phạm vi offering này; cần quy trình tài nguyên production riêng hoặc đánh giá năng lực mới. Không mô tả production là vi phạm chính sách chỉ vì chưa có self-service.

**Roadmap:** Đặt lỗi quyền thường xuyên vào luồng bug/reliability; nếu nghiêm trọng phải ưu tiên xử lý theo rủi ro. Template Node.js cần xác minh nhu cầu, runtime và chi phí hỗ trợ trước khi cam kết. Database production ở discovery để xác nhận backup, khôi phục, dữ liệu, SLO và ownership.

**Intake:** Incident vào on-call ngay; bug vào triage kỹ thuật với request ID; access theo IAM; feature request vào product discovery. Mỗi yêu cầu có owner, trạng thái và thông báo bước tiếp theo.

**Chỉ số:** Ticket chuyển sai tuyến; thời gian acknowledgement; tỷ lệ request có next step rõ; tỷ lệ người dùng xác định đúng scope; tỷ lệ self-service hoàn tất; p75 từ bắt đầu đến READY; lỗi quyền/quota hoặc tài nguyên vô chủ. Không dùng tổng lượt xem roadmap làm thước đo duy nhất.

## 20. Checklist để công bố đáng tin

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Roadmap được trình bày theo nhu cầu và outcome? | Mỗi hạng mục có problem statement và nhóm hưởng lợi |
| Horizon và mức cam kết tách bạch? | Discovery/planned/committed/released rõ |
| Mỗi offering có phạm vi cụ thể? | Runtime, môi trường, dữ liệu, quota và version |
| Giới hạn được hiện trước khi hành động? | Form, catalog và API docs có exclusions |
| Có owner và mức hỗ trợ? | Kênh, giờ, severity, SLI/SLO nếu có |
| Có phân loại yêu cầu phù hợp? | Incident, bug, access, exception, idea và docs riêng |
| Người dùng tra cứu yêu cầu được? | Request ID, owner, status, next step |
| Triage sử dụng bằng chứng? | JTBD, impact, reach, frequency, TCO, rủi ro |
| Có phản hồi cả khi từ chối? | Lý do, phương án thay thế và thời điểm review |
| Có quy trình thay đổi/retirement? | Release notes, version, migration và thông báo |
| Có đo chất lượng giao tiếp? | Scope clarity, wrong routing, support load, feedback |
| Có cơ chế cập nhật định kỳ? | Owner, mốc review và lịch sử thay đổi |

## 21. Ghi nhớ

- **Roadmap** công bố định hướng và mức cam kết; **catalog/offering** mô tả thứ đã có thể sử dụng; **support contract** xác định phạm vi và trách nhiệm vận hành.
- Trình bày roadmap theo **người dùng, vấn đề, kết quả, phạm vi và mức chắc chắn**. Discovery, kế hoạch và tính năng đã hỗ trợ không được mô tả như nhau.
- Giới hạn hỗ trợ cần rõ theo workload, environment, data, quota, version, vòng đời và tuyến hỗ trợ. **Out of scope** khác với **policy violation**.
- Một điểm tiếp nhận dễ tìm có thể phân luồng thành các quy trình khác nhau cho sự cố, lỗi, quyền, ngoại lệ và đề xuất sản phẩm.
- **Acknowledged khác Accepted, Accepted khác Committed, Committed khác Released.** Mỗi giai đoạn cần có owner, trạng thái và kỳ phản hồi tương ứng.
- Việc từ chối hoặc hoãn nhu cầu vẫn cần phản hồi lý do và đường tiếp theo. Những yêu cầu lặp lại là nguồn dữ liệu product discovery.
- Cập nhật roadmap, trạng thái offering, release note và tài liệu ngay khi thay đổi phạm vi hoặc vòng đời; chủ động thông báo cho nhóm đang phụ thuộc.
- Đo đồng thời **độ rõ thông tin, chất lượng intake, mức hoàn tất self-service và guardrail vận hành** để chứng minh sự minh bạch thực sự giúp nhà phát triển làm việc tốt hơn.

**Câu hỏi tự kiểm tra:** Một nhóm phát triển nhìn thấy “PostgreSQL production — Next” trên roadmap và quyết định lên kế hoạch go-live trong hai tháng, nhưng sản phẩm hiện chỉ hỗ trợ dev/test. Bạn sẽ sửa thông tin công bố và quy trình tiếp nhận như thế nào để tránh hiểu lầm, đồng thời giữ được phản hồi hữu ích từ nhóm này?
