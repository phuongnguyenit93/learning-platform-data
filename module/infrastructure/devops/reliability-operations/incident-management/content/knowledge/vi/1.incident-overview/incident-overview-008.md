# Tư duy hệ thống và giới hạn của việc quy lỗi cho một cá nhân

“Sự cố xảy ra vì kỹ sư A triển khai nhầm cấu hình.” Đây là một kết luận nghe có vẻ rõ ràng: đã tìm được người, tìm được thao tác, từ đó có thể yêu cầu người ấy cẩn thận hơn. Nhưng câu kết luận đó thường bỏ qua những câu hỏi quyết định khả năng **ngăn sự cố tái diễn**:

- Tại sao một cấu hình nguy hiểm có thể vượt qua kiểm thử, review và các chốt kiểm soát trước khi vào production?
- Tại sao dashboard báo hệ thống “khỏe” khi khách hàng đang không thanh toán được?
- Tại sao người trực phải ra quyết định trong điều kiện thiếu thông tin, thiếu đường rollback an toàn hoặc có áp lực thời gian?
- Tại sao chỉ một thao tác có thể ảnh hưởng nhiều người dùng, thay vì bị giới hạn trong canary nhỏ?
- Nếu không phải kỹ sư A mà là một kỹ sư khác ở cùng vị trí, với cùng công cụ, quy trình và áp lực, kết quả có chắc khác đi không?

Đó là điểm khởi đầu của **tư duy hệ thống (systems thinking)**: nhìn sự cố như kết quả của các tương tác giữa phần mềm, hạ tầng, công cụ, quy trình, điều kiện tổ chức và quyết định của con người. Điều này không phủ nhận trách nhiệm cá nhân; nó giúp phân biệt **ai đã thực hiện một hành động** với **vì sao hệ thống cho phép hành động ấy gây hậu quả lớn**.

Trong chương **Tổng quan** của module **DEVOPS_INCIDENT_MANAGEMENT**, tư duy hệ thống là nền tảng cho phát hiện, phân cấp mức ảnh hưởng, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Kết quả cần đạt không phải một báo cáo tìm được “người gây ra lỗi”, mà là **dịch vụ phục hồi an toàn và hệ thống ít dễ tổn thương hơn trước những tình huống tương tự**.

> **Nguyên tắc cốt lõi:** Một hành động của con người có thể là sự kiện ngay trước khi sự cố bộc lộ, nhưng hiếm khi là lời giải thích đầy đủ cho cách hệ thống hình thành rủi ro, không phát hiện được rủi ro, khuếch đại ảnh hưởng và phục hồi chậm.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao dịch vụ production là **hệ thống kỹ thuật–xã hội (sociotechnical system)**, không chỉ là mã nguồn và máy chủ.
2. Phân biệt **triệu chứng, hành động gần thời điểm lỗi, cơ chế hỏng, điều kiện góp phần, rào chắn phòng vệ và hậu quả**.
3. Nhận diện những thiên lệch nhận thức thường dẫn tới kết luận quá đơn giản hoặc quy trách nhiệm cá nhân thiếu căn cứ.
4. Tổ chức điều tra sự cố theo bằng chứng, tái dựng bối cảnh mà người tham gia thực sự biết **tại thời điểm ra quyết định**.
5. Viết **blameless postmortem** vẫn có trách nhiệm, trung thực và đủ cụ thể để tạo cải tiến.
6. Đề xuất hành động phòng ngừa theo **nhiều lớp kiểm soát**, gắn người sở hữu và phép thử hiệu quả.
7. Dùng tư duy hệ thống để cải thiện runbook, giám sát, quy trình phát hành, liên lạc liên nhóm và bài diễn tập.

## 2. Vì sao quản lý sự cố cần tư duy hệ thống?

Một dịch vụ hiện đại thường phụ thuộc vào nhiều lớp:

| Lớp | Thành phần ví dụ | Cách có thể góp phần vào sự cố |
|---|---|---|
| **Sản phẩm và nghiệp vụ** | Hành trình thanh toán, hợp đồng, yêu cầu thời hạn | Một hành vi kỹ thuật “thành công” nhưng kết quả nghiệp vụ lại sai |
| **Phần mềm** | Mã nguồn, thư viện, timeout, retry, cache, feature flag | Tương tác bất ngờ, cấu hình không phù hợp điều kiện tải |
| **Hạ tầng và phụ thuộc** | Database, queue, DNS, cloud region, nhà cung cấp thanh toán | Một sự cố cục bộ lan sang nhiều thành phần |
| **Khả năng quan sát** | SLI, alert, dashboard, log, trace, synthetic test | Không thấy lỗi người dùng hoặc báo động quá nhiễu |
| **Quy trình thay đổi** | CI/CD, code review, canary, quyền phê duyệt, rollback | Lỗi lọt qua rào chắn; tác động lan quá nhanh |
| **Vận hành** | On-call, phân ca, runbook, Incident Command, escalation | Thiếu người biết hệ thống; nhiều hành động chồng chéo |
| **Tổ chức** | Mục tiêu, thời hạn, ưu tiên kinh doanh, nhân lực, ngân sách | Lựa chọn tối ưu cục bộ có thể tăng rủi ro toàn hệ thống |
| **Con người và giao tiếp** | Giả định, bàn giao, ngôn ngữ thông báo, kiến thức | Người xử lý hành động dựa trên thông tin không đầy đủ |

Các lớp này liên kết với nhau. Một timeout ngắn không nhất thiết tạo incident nếu có canary đúng, fallback an toàn và alert gắn hành trình. Cũng timeout đó có thể gây lỗi diện rộng khi rollout cho 100% lưu lượng, backend chậm do tải cao, retry khuếch đại request và dashboard chỉ nhìn HTTP 5xx.

**Tư duy hệ thống không yêu cầu xem mọi thứ là phức tạp đến mức không thể hiểu.** Nó yêu cầu điều tra đủ rộng để tìm ra các điều kiện **có thể thay đổi được**, thay vì dừng ở một cá nhân hoặc một dòng mã.

### 2.1. Hành động gần sự cố khác với giải thích đầy đủ

Giả sử người trực nhấn nút “restart all workers”, làm hàng đợi xử lý chậm. Hành động này là dữ kiện quan trọng. Nhưng để ngăn tái diễn, cần hỏi thêm:

- Nút đó có mô tả phạm vi “all workers” rõ ràng và có yêu cầu xác nhận không?
- Runbook lúc đó có chỉ dẫn restart toàn bộ hay một nhóm nhỏ không?
- Hệ thống có giới hạn quyền và tốc độ khởi động lại không?
- Dashboard có hiển thị số job đang chạy, tác động khi restart và tiến độ xử lý lại không?
- Người trực có thể liên hệ chuyên gia trong thời gian cần thiết không?
- Có cách khôi phục ít rủi ro hơn và đã được diễn tập chưa?

Việc xác định “ai bấm nút” là bước **truy vết**, chưa phải kết quả **phân tích nguyên nhân và thiết kế phòng vệ**.

### 2.2. Tập trung vào kết quả người dùng

Điểm khởi đầu của incident management là **ảnh hưởng**: người dùng không hoàn tất được công việc, dữ liệu sai, dịch vụ chậm hoặc có nguy cơ đáng kể. Câu hỏi “ai gây ra?” không giúp giảm tác hại ngay lúc đó; “điều gì đang hỏng và biện pháp nào an toàn để giảm ảnh hưởng?” hữu ích hơn trong những phút khẩn cấp.

Điều này đặc biệt quan trọng khi sự cố có nguy cơ:

- Ghi trùng thanh toán hoặc đơn hàng do retry.
- Mất, hỏng hoặc không nhất quán dữ liệu khi rollback/failover.
- Làm người dùng lặp lại một thao tác chưa rõ trạng thái.
- Lan sang các dịch vụ dùng chung dependency.

Tư duy hệ thống gắn việc **khôi phục dịch vụ** với **bảo vệ người dùng**, thay vì chỉ sửa một thành phần đang báo đỏ.

## 3. Năm cấp độ giải thích một sự cố

Để tránh dừng ở một nguyên nhân đơn, có thể phân tích bằng các lớp sau:

| Lớp | Câu hỏi | Ví dụ checkout lỗi |
|---|---|---|
| **Triệu chứng và tác động** | Người dùng trải nghiệm điều gì? | 22% giao dịch thanh toán ở vùng A thất bại trong 15 phút |
| **Hành động/sự kiện gần thời điểm lỗi** | Điều gì thay đổi ngay trước hoặc trong incident? | Cấu hình timeout được triển khai lúc 10:02 |
| **Cơ chế hỏng kỹ thuật** | Tại sao các thành phần tạo ra kết quả xấu? | Timeout mới ngắn hơn độ trễ thanh toán thực tế khi tải cao; retry làm tăng tải |
| **Điều kiện góp phần** | Điều gì khiến cơ chế lỗi có thể xuất hiện và lan rộng? | Thiếu kiểm thử độ trễ đại diện, canary không đo lỗi nghiệp vụ, rollback chưa tự động |
| **Rào chắn thiếu hoặc không hiệu quả** | Điều gì đáng lẽ giúp phát hiện, chặn hoặc giới hạn hậu quả? | Không có chính sách giới hạn rollout dựa trên SLI checkout theo vùng |

**Không có bảo đảm rằng mọi sự cố có đúng một nguyên nhân gốc.** Một kết quả có thể xuất hiện khi nhiều điều kiện kết hợp; thay đổi một điều kiện có thể giảm hoặc loại bỏ hậu quả mà không cần tìm một câu trả lời duy nhất.

### 3.1. Phân biệt trigger và điều kiện nền

Một **trigger** (tác nhân kích hoạt) thường là sự kiện được nhìn thấy ngay trước khi hệ thống bắt đầu sai: rollout, thay đổi DNS, lưu lượng tăng, phụ thuộc ngừng đáp ứng. **Điều kiện nền** có thể tồn tại từ lâu: không giới hạn retry, thiếu kiểm thử thực tế, điểm lỗi đơn, phân quyền thay đổi quá rộng.

Ví dụ:

> “Rollout cấu hình mới kích hoạt chuỗi timeout” là nhận định về một tác nhân được bằng chứng hỗ trợ.  
> “Thiếu canary, timeout test và guardrail cho retry khiến lỗi lan rộng” là nhận định về điều kiện hệ thống có thể cải tiến.

Thường cần **cả hai** để xây dựng action items. Nếu chỉ sửa cấu hình lần này nhưng không thay đổi guardrail, một cấu hình nguy hiểm khác có thể gây incident tương tự.

### 3.2. Sự kiện xảy ra trước chưa chứng minh quan hệ nhân quả

Nếu lỗi bắt đầu vài phút sau deployment, deployment là giả thuyết đáng kiểm tra. Nhưng có thể backend bên thứ ba đang suy giảm, traffic tăng đột biến hoặc hai yếu tố kết hợp.

Để kiểm tra giả thuyết, có thể so sánh:

- Chất lượng theo phiên bản mới và phiên bản cũ trong cùng điều kiện.
- Dấu hiệu thay đổi trước/sau rollback **kèm kiểm soát các biến quan trọng**.
- Trace cho thấy timeout xuất hiện ở chặng nào.
- SLI theo vùng, tenant và phương thức thanh toán.
- Hành vi được tái hiện trên dữ liệu tải đại diện.

Một rollback thành công **làm tăng độ tin cậy của giả thuyết**, nhưng cũng cần xem các thay đổi đồng thời và đường kỹ thuật để tránh kết luận quá mức.

## 4. Những thiên lệch khiến chúng ta quy lỗi quá nhanh

Trong căng thẳng, bộ não muốn có lời giải thích đơn giản. Một số thiên lệch có thể làm méo điều tra:

| Thiên lệch / hiện tượng | Biểu hiện thường gặp | Cách kiểm soát |
|---|---|---|
| **Hindsight bias – thiên lệch biết kết quả rồi** | “Rõ ràng timeout này sai, sao lúc đó không ai thấy?” | Tái dựng những gì người ra quyết định **biết lúc đó**, không gán kiến thức có được sau incident |
| **Outcome bias – đánh giá dựa vào kết quả** | Cùng một thao tác được ca ngợi nếu thành công, bị coi là thiếu trách nhiệm nếu thất bại | Đánh giá chất lượng quyết định theo thông tin, lựa chọn và ràng buộc tại thời điểm thực hiện |
| **Fundamental attribution error – quá nhấn mạnh đặc điểm cá nhân** | “Người trực bất cẩn” thay vì xem UI, runbook, khối lượng công việc và cảnh báo | Thu thập điều kiện hệ thống và tổ chức ảnh hưởng hành động |
| **Confirmation bias – thiên lệch xác nhận** | Chỉ chọn log ủng hộ giả thuyết deployment | Tìm dữ kiện **bác bỏ** giả thuyết, lập nhiều phương án |
| **Survivorship bias – thiên lệch dữ liệu sống sót** | Chỉ phân tích request đến backend, bỏ qua kết nối lỗi trước ingress | Đối chiếu client, gateway, synthetic checks và người dùng |
| **Normalization of deviance – quen với sai lệch** | Rollback thủ công nhiều lần nên coi đó là “bình thường” | Ghi nhận near miss, công việc lặp lại và nguy cơ tích lũy |
| **Authority gradient – khoảng cách quyền lực** | Kỹ sư trẻ ngại phản biện quyết định failover của người có chức vụ | Cho phép phát biểu rủi ro, chỉ định người phản biện phương án, bảo vệ quyền yêu cầu dừng |

Đây là những công cụ để đặt câu hỏi, **không phải nhãn dùng để chẩn đoán hoặc phán xét đồng nghiệp**. Cần xem bằng chứng về hoàn cảnh thay vì suy đoán động cơ hoặc đặc điểm tâm lý của một người.

### 4.1. “Tại sao không làm điều hiển nhiên?”

Sau sự cố, nhiều bước xử lý trở nên hiển nhiên vì ta đã biết toàn bộ timeline. Trong lúc diễn ra sự cố:

- Dashboard có thể cập nhật trễ và chứa số đo trái ngược.
- Có nhiều alert tương tự nhưng phần lớn từng là cảnh báo sai.
- Runbook có thể chưa phản ánh phiên bản mới.
- Người trực phải đánh đổi giữa rollback nhanh và nguy cơ mất dữ liệu.
- SME cần thiết có thể không trực, hoặc đường escalation chưa hoạt động.

Câu hỏi phù hợp hơn là: **“Với tín hiệu và thời gian có sẵn, tại sao phương án đó có vẻ hợp lý?”**. Câu trả lời giúp sửa giao diện, hướng dẫn, quyền và năng lực, thay vì yêu cầu một người trở nên “không bao giờ sai”.

## 5. Hệ thống có khả năng thích nghi, nhưng cũng có thể khuếch đại lỗi

Hệ thống production không đứng yên: autoscaling phản ứng với tải, client retry khi timeout, circuit breaker mở khi lỗi, cache thay đổi khi dữ liệu cũ, người trực thao tác khi alert tăng. Một thay đổi ở một điểm có thể làm thay đổi hành vi các điểm khác.

### 5.1. Vòng phản hồi khuếch đại

Ví dụ một vòng lặp không mong muốn:

~~~mermaid
flowchart LR
    A["Backend chậm"] --> B["Client timeout tăng"]
    B --> C["Nhiều lần retry"]
    C --> D["Lưu lượng hiệu dụng tăng"]
    D --> E["Hàng đợi dài và backend bão hòa"]
    E --> A
    B --> F["Người dùng thấy lỗi"]
    F --> G["Người dùng bấm thử lại"]
    G --> D
~~~

Nếu chỉ tăng timeout mà không giới hạn retry, hệ thống có thể kéo dài thời gian chờ và làm tăng số tác vụ đang tồn đọng. Nếu chỉ khởi động lại backend, vòng lặp có thể bắt đầu lại ngay khi lưu lượng quay về. Một giải pháp tốt cần phân tích **cơ chế phản hồi**, chẳng hạn retry có giới hạn, backoff có jitter, circuit breaker, load shedding và bảo vệ thao tác có side effect.

Không phải mọi cơ chế retry là xấu; nó hữu ích khi thất bại tạm thời và yêu cầu có thể thực hiện lại an toàn. Rủi ro xuất hiện khi **thiếu giới hạn, thiếu quan sát hoặc thiếu tính idempotent cho nghiệp vụ**.

### 5.2. Tương tác giữa những thay đổi tưởng như độc lập

Hãy xét ba quyết định đều có lý khi nhìn riêng:

1. Nhóm ứng dụng giảm timeout để phản hồi nhanh hơn.
2. Nhóm nền tảng tăng retry để “cải thiện thành công” khi phụ thuộc chập chờn.
3. Nhóm phát hành tăng tốc rollout do số lần triển khai thất bại trước đó thấp.

Trong điều kiện backend chậm, ba thay đổi kết hợp có thể dẫn tới retry storm trên toàn hệ thống. Không nhất thiết tồn tại một cá nhân nhìn thấy đầy đủ tương tác giữa ba quyết định. Đây là lý do cần **thử nghiệm tích hợp, guardrail theo SLI, đánh dấu thay đổi và diễn tập tình huống đa yếu tố**.

### 5.3. Rào chắn nhiều lớp

Một hệ thống tin cậy nên có nhiều lớp:

| Giai đoạn | Rào chắn ví dụ | Khi rào chắn không hoạt động |
|---|---|---|
| **Phòng ngừa** | Schema validation, policy-as-code, unit/integration/load tests | Cấu hình rủi ro được chấp nhận |
| **Giới hạn ảnh hưởng** | Canary, feature flag, progressive delivery, rate limit | Thay đổi ảnh hưởng toàn bộ lưu lượng ngay |
| **Phát hiện** | SLI theo hành trình, alert, synthetic checks, telemetry client | Người dùng báo lỗi trước hệ thống |
| **Giảm thiểu** | Rollback được diễn tập, fallback, circuit breaker | Người trực phải ứng cứu bằng thao tác chưa kiểm chứng |
| **Bảo vệ dữ liệu** | Idempotency, transaction log, backup, đối soát | Retry gây trùng; khôi phục thiếu dữ liệu |
| **Phục hồi và học hỏi** | Incident Command, timeline, postmortem, action owners | Cùng lỗi tái diễn vì không ai xử lý điều kiện nền |

Mô hình **phòng vệ nhiều lớp** không giả định một lớp luôn hoàn hảo. Mỗi lớp có giới hạn, và nhiều rào chắn có thể dùng cùng một nguồn phụ thuộc. Ví dụ canary và hệ thống giám sát đều dựa vào cùng một SLI hỏng; chúng không thật sự độc lập.

## 6. Case study: lỗi checkout sau thay đổi timeout

**Bối cảnh giả định:** Nền tảng thương mại điện tử phục vụ hàng triệu yêu cầu mỗi ngày. Kỹ sư trực phụ trách phát hành một cấu hình timeout mới theo kế hoạch tối ưu hiệu năng. Cấu hình đã qua review và kiểm thử trong môi trường staging; không có dấu hiệu bất thường trước triển khai. Tình huống, thời điểm, tỷ lệ và mã dưới đây chỉ để minh họa phương pháp.

### 6.1. Dữ kiện ban đầu

- Một thay đổi timeout ở client checkout được rollout.
- Dưới tải production, backend thanh toán có đuôi độ trễ dài hơn staging.
- Client timeout sớm hơn, một số request tiếp tục được nhà cung cấp xử lý dù client báo lỗi.
- Retry ở client và backend có thể tạo yêu cầu lặp khi trạng thái chưa rõ.
- Alert chủ yếu đo HTTP 5xx ở backend nên ban đầu không phản ánh hết lỗi nghiệp vụ phía client.
- Nhóm support nhận nhiều ticket trước khi hệ thống tự động báo động ở mức phù hợp.

### 6.2. Timeline có thể kiểm chứng

| Thời điểm (UTC+7) | Sự kiện / quyết định | Loại bằng chứng nên giữ |
|---|---|---|
| **09:20** | Review thay đổi timeout được phê duyệt theo quy trình hiện có | RFC/PR, tiêu chí review, kết quả kiểm thử |
| **10:02** | Cấu hình mới được rollout tới toàn bộ vùng A | Deployment event, phiên bản, feature flag |
| **10:04** | Lỗi checkout bắt đầu tăng theo phản ánh khách hàng | SLI phân đoạn, log, trace, ticket |
| **10:07** | Support phát hiện nhiều người dùng có triệu chứng giống nhau | Các ticket không chứa dữ liệu nhạy cảm, thời điểm, phạm vi |
| **10:11** | Alert backend ngưỡng tổng hợp mới kích hoạt | Quy tắc alert, cửa sổ đo, trạng thái dữ liệu |
| **10:13** | On-call khai báo incident, đề xuất SEV và chỉ định IC | Incident record, tiêu chí SEV, vai trò |
| **10:18** | Technical lead đề xuất rollback nhưng cần xác minh tương thích | Đánh giá rủi ro, phụ thuộc, kế hoạch rollback |
| **10:24** | Rollback thực hiện và lưu dấu đầy đủ | Change/deployment ID, người làm, trước/sau |
| **10:32** | Tỷ lệ giao dịch mới thành công trở lại, tiếp tục giám sát | SLI, synthetic checks, giao dịch thử an toàn |
| **10:40** | IC xác nhận luồng mới restored; giao dịch “unknown” cần đối soát | Biên bản xác minh, backlog, người sở hữu |
| **Ngày sau** | Postmortem điều tra cơ chế lỗi và điều kiện góp phần | Timeline, giả thuyết, kết luận và action items |

Trong khi ứng phó, nhóm kỹ thuật **chưa cần biết toàn bộ cơ chế lỗi** mới được rollback hoặc khai báo incident. Nhưng họ cần kiểm tra rủi ro của thao tác và giữ bằng chứng để xác minh hiệu quả.

### 6.3. Câu chuyện quy lỗi và câu chuyện hệ thống

| Kết luận rút gọn | Điều câu kết luận đó bỏ qua | Cách diễn đạt có ích hơn |
|---|---|---|
| “Kỹ sư cấu hình sai timeout.” | Staging không mô phỏng đuôi độ trễ thực tế; review không có dữ liệu tải; canary chưa đo giao dịch | “Timeout mới không phù hợp với phân phối độ trễ khi tải cao; rào chắn kiểm thử và rollout chưa phát hiện/giới hạn tác động.” |
| “On-call phát hiện chậm.” | Alert backend không bao phủ timeout ở client; dashboard bị tổng hợp quá mức | “Tín hiệu đo hiện tại thiếu tỷ lệ hoàn tất giao dịch ở client và theo khu vực.” |
| “Support không báo đủ sớm.” | Không có tiêu chí escalation từ nhiều ticket tới on-call, đường liên hệ không rõ | “Quy trình support cần ngưỡng nhận diện triệu chứng chung và người nhận escalation được chỉ định.” |
| “Người dùng cứ bấm thử lại nên lỗi nặng hơn.” | UI không cho biết giao dịch đã ghi nhận hay chưa; hệ thống chưa dùng idempotency đầy đủ | “Trạng thái giao dịch không rõ và hướng dẫn retry thiếu an toàn khiến khả năng tạo tác dụng phụ lặp tăng.” |
| “Rollback giải quyết xong.” | Giao dịch cũ còn pending, lỗi cấu hình có thể tái diễn | “Luồng mới restored; cần đối soát giao dịch và xử lý rủi ro tại pipeline/guardrail.” |

Không phải mọi câu “có ích hơn” đã là kết luận chắc chắn. Khi chưa có bằng chứng, cần ghi dưới dạng **giả thuyết cần kiểm chứng**.

## 7. Biểu diễn mạng nguyên nhân thay vì một đường thẳng

~~~mermaid
flowchart TD
    T["Đuôi độ trễ backend cao khi tải production"]
    C["Timeout mới ngắn"]
    X["Kiểm thử staging chưa đại diện"]
    R["Retry không có guardrail đủ mạnh"]
    P["Rollout diện rộng, canary hạn chế"]
    M["SLI backend không thấy đầy đủ lỗi phía client"]
    E["Timeout checkout và tăng tải"]
    U["Người dùng không hoàn tất thanh toán"]
    D["Phát hiện/khai báo chậm"]
    H["Ảnh hưởng kéo dài và lan rộng"]
    X --> C
    T --> E
    C --> E
    R --> E
    P --> H
    E --> U
    E --> H
    M --> D
    D --> H
    U --> H
~~~

Sơ đồ chỉ là **mô hình giả thuyết** cho tình huống học tập. Mỗi mũi tên cần được kiểm tra bằng dữ kiện kỹ thuật, thay vì trở thành “sự thật” chỉ vì đã được vẽ. Chẳng hạn, giả thuyết retry góp phần tăng tải có thể được kiểm tra qua số lần thử trên mỗi giao dịch và trace theo correlation ID.

### 7.1. Phân biệt ba kiểu quan hệ

1. **Quan hệ cơ chế:** timeout phát ra trước khi backend trả lời, khiến client nhận lỗi; có thể kiểm tra bằng trace và cấu hình.
2. **Quan hệ điều kiện:** canary thiếu kiểm tra lỗi nghiệp vụ khiến tỷ lệ ảnh hưởng không bị giới hạn; có thể đối chiếu chính sách rollout.
3. **Quan hệ tác động:** nhiều giao dịch không hoàn tất gây hậu quả cho khách hàng; đo bằng SLI, ticket và đối soát.

Phân biệt này giúp tránh viết mơ hồ “do nhiều vấn đề phối hợp” mà không chỉ ra **cơ chế nào cần sửa**, **rào chắn nào cần bổ sung**, và **kết quả nào phải được kiểm chứng**.

### 7.2. Không cần giải thích toàn bộ hệ thống trước khi hành động

Trong incident, cần ưu tiên **giảm tác hại**. Chẳng hạn, khi SLI checkout đang sụt và rollback được đánh giá an toàn, IC có thể phân công rollback trong khi kỹ sư khác tiếp tục điều tra. Sau phục hồi, nhóm có thời gian kiểm tra chuỗi nhân quả và cải tiến dài hạn.

Do đó, tư duy hệ thống không phải lý do trì hoãn ứng cứu vì “mọi thứ đều liên quan”. Nó giúp chọn **biện pháp an toàn, có khả năng giảm ảnh hưởng và được quan sát rõ**.

## 8. Phương pháp điều tra: đi từ dữ kiện đến giả thuyết và kiểm chứng

Một cuộc điều tra chất lượng không bắt đầu bằng câu hỏi “ai chịu lỗi?” mà bằng **phạm vi ảnh hưởng và timeline kiểm chứng được**.

### 8.1. Thu thập bằng chứng đúng loại

| Nhóm chứng cứ | Ví dụ | Dùng để trả lời | Giới hạn cần lưu ý |
|---|---|---|---|
| SLI/SLO và synthetic checks | Thành công checkout theo vùng, tỷ lệ lỗi/độ trễ | Người dùng bị ảnh hưởng khi nào, mức nào? | Số liệu tổng hợp có thể che khuất một nhóm, probe có thể không đại diện |
| Log, trace, transaction ID | Chặng timeout, trạng thái provider, số lần retry | Cơ chế kỹ thuật diễn ra thế nào? | Mất sample, lệch đồng hồ, không phải mọi request đều có trace |
| Deployment/change history | Version, config diff, feature flag | Có thay đổi nào gần thời điểm bắt đầu tác động? | Tương quan thời gian chưa phải chứng minh nguyên nhân |
| Runbook và on-call record | Bước hướng dẫn, thời điểm page, escalation | Người trực có thông tin và lựa chọn gì? | Tài liệu có thể đã khác với nội dung người trực thấy lúc đó |
| Ticket và thông điệp khách hàng | Triệu chứng, nhóm tài khoản, thời điểm phát sinh | Điều gì thật sự xảy ra ở người dùng? | Không thể suy quy mô ảnh hưởng từ số ticket đơn thuần |
| Phỏng vấn người tham gia | Lý do chọn phương án, giả định, rào cản | Vì sao quyết định có vẻ hợp lý lúc ấy? | Trí nhớ có thể bị ảnh hưởng bởi kết quả đã biết sau incident |
| Số liệu phụ thuộc | Trạng thái database, queue, provider, DNS | Hỏng ở điểm nào và lan truyền ra sao? | Nhà cung cấp có thể không cung cấp toàn bộ telemetry |

Khi nguồn số liệu mâu thuẫn, đừng chọn nguồn phù hợp giả thuyết sẵn có; đánh dấu **mức độ chắc chắn**, kiểm tra đồng hồ, phạm vi mẫu đo và độ trễ thu thập.

### 8.2. Nhật ký dữ kiện và giả thuyết

Một bảng phân tích nhỏ:

| Nội dung | Loại | Độ tin cậy | Kiểm chứng tiếp |
|---|---|---|---|
| “Tỷ lệ checkout thành công ở vùng A giảm từ 99,8% xuống 78% lúc 10:04” | Quan sát từ SLI | Cao nếu nguồn đo hợp lệ | Đối chiếu với sự kiện nghiệp vụ và ticket |
| “Cấu hình timeout mới là một yếu tố gây lỗi” | Giả thuyết | Trung bình | So sánh phiên bản, trace, thử nghiệm tải |
| “Retry làm backend bão hòa” | Giả thuyết | Chưa đủ | Đếm attempts per transaction, queue depth và retry policy |
| “Sau rollback, giao dịch mới phục hồi” | Quan sát trước/sau | Cao nếu đã xác minh | Kiểm tra dữ liệu pending và khoảng ổn định |

Tránh diễn đạt giả thuyết như kết luận, nhất là trong truyền thông bên ngoài. Nếu chưa có root cause, có thể nói “đang điều tra cơ chế và các điều kiện góp phần”.

### 8.3. Phỏng vấn theo bối cảnh quyết định

Các câu hỏi có thể dùng:

1. Trước khi hành động, bạn nhìn thấy tín hiệu nào? Tín hiệu nào không có?
2. Khi đó, bạn đang cố đạt kết quả gì và điều gì khiến phương án đó trông hợp lý?
3. Những lựa chọn nào đã được xem xét hoặc loại bỏ? Vì sao?
4. Bạn nghĩ rủi ro lớn nhất là gì tại thời điểm quyết định?
5. Có hướng dẫn, quyền, phụ thuộc hoặc giới hạn thời gian nào ảnh hưởng đến quyết định?
6. Có thời điểm nào bạn muốn dừng hoặc hỏi chuyên gia nhưng không thể?
7. Công cụ hoặc thông tin nào, nếu có sẵn khi ấy, có thể giúp bạn ra quyết định an toàn hơn?

Không nên dùng câu hỏi dẫn dắt như “Tại sao bạn không làm điều hiển nhiên là rollback ngay?” vì nó ngầm giả định người trả lời đã biết kết quả và có đủ điều kiện để làm điều đó.

## 9. “Five Whys” hữu ích nhưng không đủ cho hệ thống phức tạp

Kỹ thuật hỏi “vì sao” nhiều lần có thể giúp đi sâu từ triệu chứng đến một điều kiện có thể sửa. Tuy nhiên, **một chuỗi tuyến tính** thường tạo ra một điểm dừng tùy ý:

~~~text
Người dùng không thanh toán được
  -> vì checkout timeout
  -> vì timeout đặt quá ngắn
  -> vì kỹ sư chọn giá trị sai
  -> vì kỹ sư thiếu cẩn thận
  -> "Giải pháp": nhắc kỹ sư kiểm tra kỹ hơn
~~~

Chuỗi này bỏ qua **tại sao giá trị đó đi qua review, vì sao canary không dừng, vì sao alert đến muộn và vì sao retry khuếch đại tải**.

Một cách tiếp cận giàu thông tin hơn là hỏi theo **nhiều nhánh**:

| Nhánh phân tích | Câu hỏi “vì sao” phù hợp | Hành động có thể phát sinh |
|---|---|---|
| Cấu hình | Vì sao timeout không phù hợp với phân phối độ trễ thực tế? | Kiểm thử tải/đuôi độ trễ; validate cấu hình |
| Phát hành | Vì sao thay đổi không bị giới hạn ở canary có dữ liệu tốt? | Progressive delivery, guardrail dừng tự động |
| Phát hiện | Vì sao hệ thống giám sát bỏ sót tác động ở client? | SLI theo hành trình/vùng, synthetic checks |
| Ứng phó | Vì sao mất thời gian xác minh và rollback? | Runbook, dashboard, quyền, diễn tập |
| Trải nghiệm người dùng | Vì sao người dùng có nguy cơ bấm lại thanh toán chưa rõ trạng thái? | Idempotency và thông báo trạng thái/hướng dẫn an toàn |

Không cần gán nhãn mọi nhánh là “nguyên nhân gốc”. Hãy ưu tiên những **điều kiện có bằng chứng và biện pháp can thiệp**. Điều tra chỉ thật sự có ích khi cải tiến giảm xác suất xảy ra, giảm phạm vi tác động hoặc rút ngắn thời gian phục hồi.

### 9.1. Các câu hỏi phản thực tế phải được dùng thận trọng

Ví dụ “Nếu có canary thì incident đã không xảy ra” là một **giả thuyết phản thực tế**; canary cũng có thể không thấy lỗi nếu lưu lượng mẫu quá ít hoặc sai vùng. Kết luận mạnh hơn là:

> “Nếu có canary đo đúng SLI thanh toán ở vùng chịu ảnh hưởng và quy tắc dừng đã được kiểm thử, chúng ta có cơ sở kỳ vọng mức lan rộng giảm; cần diễn tập để xác minh.”

Nên kiểm tra tính khả thi và giới hạn của biện pháp trước khi ghi nó là action item hoàn thành.

## 10. Blameless không đồng nghĩa “không ai chịu trách nhiệm”

**Blameless postmortem** đặt mục tiêu tạo môi trường đủ tin cậy để những người tham gia kể lại điều họ đã thấy, nghĩ và làm, kể cả quyết định không hiệu quả, mà không sợ bị làm nhục hoặc bị quy kết vội vàng. Nhờ đó nhóm thu được dữ kiện khó xuất hiện trong một cuộc truy lỗi mang tính đối đầu.

Nhưng blameless **không phải**:

- Bỏ qua quy trình phê duyệt hoặc nghĩa vụ bảo vệ dữ liệu.
- Xóa timeline, không ghi tên người sở hữu thao tác, hoặc che giấu hậu quả.
- Cho phép cố ý gây hại, gian lận, vi phạm nghiêm trọng có chủ ý mà không có cơ chế xử lý.
- Tuyên bố mọi quyết định đều tốt chỉ vì người thực hiện có thiện chí.
- Thay thế trách nhiệm hoàn thành hành động khắc phục.

Phải phân biệt **học hỏi từ lỗi trong hệ thống** với **việc xử lý hành vi cố ý hoặc những vi phạm cần xem xét độc lập**.

### 10.1. Phân biệt các tình huống về trách nhiệm

| Trường hợp | Cách tiếp cận phù hợp |
|---|---|
| Một người làm theo runbook đã phê duyệt nhưng bước hướng dẫn gây hậu quả bất ngờ | Sửa runbook, kiểm tra thiết kế, bổ sung giới hạn và huấn luyện theo nhu cầu |
| Một người hiểu sai giao diện triển khai có nhãn mơ hồ | Cải tiến UX, xác nhận phạm vi, phân quyền, kiểm thử thao tác |
| Một người chọn phương án khác vì thiếu thông tin và áp lực thời gian | Tái dựng hoàn cảnh, cải tiến tín hiệu/đường escalation và quyền hỗ trợ |
| Một người liên tục gặp khó ở năng lực cần thiết | Cung cấp đào tạo, mentoring, bố trí vai trò hoặc hỗ trợ thích hợp; có đánh giá hiệu quả |
| Có dấu hiệu cố ý phá hoại, che giấu bằng chứng hoặc vi phạm nghiêm trọng | Bảo vệ người dùng và bằng chứng; chuyển quy trình xem xét phù hợp, công bằng, dựa trên sự thật và thẩm quyền |

Một tổ chức có thể theo đuổi **just culture**: hành vi được xem xét trong bối cảnh, công bằng, có trách nhiệm và tôn trọng quy trình. Không nên dùng nhãn “blameless” để miễn trừ toàn bộ trách nhiệm hoặc để quyết định kỷ luật ngay trong cuộc họp postmortem.

**Lưu ý:** Việc phân loại hành vi hoặc xử lý nhân sự phải theo chính sách tổ chức và pháp luật áp dụng, với quy trình riêng; bài học này không đề xuất kết luận pháp lý hoặc kỷ luật cá nhân.

### 10.2. Trách nhiệm có thể thể hiện bằng cách nào?

Sau incident, các vai trò vẫn cần chịu trách nhiệm rõ:

- IC chịu trách nhiệm điều phối sự cố theo phạm vi được giao.
- Technical lead chịu trách nhiệm tổ chức kiểm chứng biện pháp khôi phục.
- Người thực hiện ghi lại thao tác, thời điểm và kết quả.
- Communications lead cập nhật thông tin đúng mức chắc chắn.
- Chủ dịch vụ sở hữu các vấn đề về thiết kế và mức độ tin cậy.
- Chủ action item hoàn thành và chứng minh biện pháp cải tiến có hiệu quả.

Đây là **accountability đối với vai trò, chất lượng quyết định và kết quả cải tiến**, khác với suy luận “đã có một thao tác gây lỗi nên toàn bộ sự cố là lỗi cá nhân”.

## 11. An toàn tâm lý giúp tăng chất lượng bằng chứng

Một kỹ sư có thể biết rằng họ đã chọn một workaround trái với hướng dẫn cũ vì hướng dẫn không còn tương thích với hệ thống mới. Nếu postmortem được tổ chức như phiên truy lỗi, họ có thể không kể chi tiết này; nhóm mất cơ hội phát hiện runbook đang sai.

An toàn tâm lý trong điều tra có thể được hỗ trợ bằng:

1. Nói rõ **mục đích là học hỏi và giảm tái diễn**, không phải tìm người để công khai phê bình.
2. Tách dữ kiện quan sát khỏi kết luận nguyên nhân và đánh giá hành vi.
3. Cho người tham gia xem và sửa timeline khi có bằng chứng mới.
4. Mời người trực, developer, support và người sở hữu phụ thuộc chia sẻ góc nhìn tương ứng.
5. Tránh hỏi câu ám chỉ tội lỗi hoặc bình phẩm cá nhân trước tập thể.
6. Ghi nhận giới hạn thông tin, công cụ và sức ép khi ra quyết định.
7. Giữ thông tin nhạy cảm, dữ liệu khách hàng và nội dung nhân sự trong đúng phạm vi truy cập.

Không nên ép người tham gia đồng ý với một kết luận “không đổ lỗi” nếu bằng chứng kỹ thuật vẫn đang tranh luận. **Tính chính xác quan trọng hơn sự đồng thuận hình thức**.

### 11.1. Người điều phối cần làm gì khi cuộc họp chuyển sang quy lỗi?

Nếu có câu “Ai đã cho phép deploy cái này?”, facilitator có thể chuyển thành:

> “Chúng ta đã ghi nhận người thực hiện và phê duyệt trong timeline. Bây giờ cần hiểu những dữ kiện họ nhìn thấy, quy tắc review khi đó và vì sao hệ thống không giới hạn được ảnh hưởng. Có bằng chứng nào về bước kiểm soát đã bị bỏ sót hoặc không hoạt động không?”

Khi cần rà soát quyền/phê duyệt, việc đó vẫn được ghi nhận và làm rõ, nhưng không nên để **cảm xúc trách móc** thay thế phân tích cơ chế và phòng vệ.

## 12. Quản lý sự cố trong lúc khẩn cấp: đừng biến incident bridge thành phiên tòa

Trong các phút đầu của SEV1/SEV2, điều quan trọng nhất là **giảm tác động và bảo vệ người dùng**. Việc tranh luận người nào gây lỗi có thể:

- Làm chậm quyết định rollback, failover hoặc chế độ suy giảm an toàn.
- Khiến người có bằng chứng e ngại phát biểu vì sợ bị phán xét.
- Khuyến khích nhiều người thay đổi production cùng lúc để chứng minh mình đúng.
- Làm communications lead thiếu dữ liệu thống nhất.
- Khiến các hành động tạo rủi ro dữ liệu không được xem xét đủ cẩn thận.

Một mô hình Incident Command có thể phân vai:

| Vai trò | Câu hỏi nên giữ trong trọng tâm |
|---|---|
| **Incident Commander** | Tác động hiện tại là gì, ai xử lý, quyết định tiếp theo và mốc cập nhật nào? |
| **Technical/Operations Lead** | Những giả thuyết nào có bằng chứng, biện pháp giảm thiểu nào an toàn nhất? |
| **Scribe** | Ai đã làm gì, vào lúc nào, theo quyết định nào, trước/sau có kết quả gì? |
| **Communications Lead** | Người dùng cần biết gì, điều gì đã xác nhận, hướng dẫn an toàn và mốc cập nhật tiếp? |
| **Support/Business Liaison** | Những nhóm khách hàng nào vẫn gặp tác động, có giao dịch hoặc dữ liệu nào cần đối soát? |

**Được phép ghi sự kiện cá nhân trong timeline** nếu cần cho truy vết, quyền thao tác hoặc kiểm chứng. Điều cần tránh là biến bản ghi đó thành bản án nhân quả trước khi hiểu điều kiện hệ thống.

### 12.1. Truyền thông khi nguyên nhân chưa rõ

Một thông điệp nội bộ mẫu:

> **10:18 — Incident checkout, đang giảm thiểu.** Chúng ta đã xác nhận tỷ lệ giao dịch không hoàn tất tăng tại vùng A sau một thay đổi gần đây. Chưa có kết luận nguyên nhân cuối cùng. Technical lead đang đánh giá rollback và rủi ro giao dịch chưa rõ trạng thái. IC sẽ cập nhật tình trạng tiếp theo lúc 10:30. Vui lòng ghi dữ kiện, giả thuyết và thao tác vào timeline chung.

Thông điệp cho khách hàng cần nhấn mạnh **ảnh hưởng, hành động và hướng dẫn phù hợp** hơn là đổ lỗi cho nhân viên hoặc nêu tên cá nhân. Không nên quy trách nhiệm cho một đội, cá nhân hoặc nhà cung cấp khi chưa có bằng chứng được đánh giá.

## 13. Mẫu postmortem không đổ lỗi có cấu trúc

Postmortem nên được viết sau khi đã khôi phục đủ để có thời gian điều tra, nhưng không nên đợi đến khi mọi ký ức hoặc bằng chứng biến mất. Có thể dùng cấu trúc:

### 13.1. Tóm tắt

- Dịch vụ và chức năng bị ảnh hưởng.
- Thời điểm tác động bắt đầu, phát hiện, khai báo, giảm thiểu, khôi phục.
- Mức SEV theo chính sách, nhóm người dùng bị ảnh hưởng và hậu quả dữ liệu.
- Điều đã biết, điều chưa chắc chắn, phạm vi của báo cáo.

### 13.2. Timeline và quyết định

| Thời điểm | Bằng chứng | Người/nhóm thực hiện theo vai trò | Kết quả / điều chưa rõ |
|---|---|---|---|
| 10:02 | Release event cho config v42 | Nhóm phát hành | Cấu hình mới hoạt động ở vùng A |
| 10:04 | SLI checkout suy giảm | Observability/on-call | Có tác động người dùng |
| 10:13 | Incident được khai báo | IC | Phân vai và bắt đầu kênh điều phối |
| 10:24 | Rollback v42 | Technical lead/người thực hiện | Tỷ lệ lỗi giảm, cần xác minh giao dịch |
| 10:40 | Luồng mới restored | IC + kỹ thuật | Giao dịch pending được bàn giao xử lý |

Timeline phải ưu tiên **độ chính xác, tính kiểm chứng và trách nhiệm truy vết**. Không cần ẩn vai trò hoặc thao tác, nhưng không nên viết bình luận cá nhân như “bất cẩn”, “thiếu chuyên nghiệp”, “sai lầm ngớ ngẩn”.

### 13.3. Phân tích điều kiện góp phần

Có thể nhóm theo:

1. **Thiết kế và cấu hình:** timeout, retry, dependency, giới hạn tải.
2. **Kiểm thử và phát hành:** dữ liệu tải, canary, rollout, điều kiện tự dừng.
3. **Quan sát và phát hiện:** SLI, alert, dashboard, phạm vi đo, false negatives.
4. **Quyết định và phối hợp:** runbook, quyền, escalation, trạng thái thông tin.
5. **Bảo vệ người dùng:** idempotency, thông điệp retry, đối soát, chất lượng dữ liệu.
6. **Rủi ro tổ chức:** năng lực trực, phụ thuộc vào một người, nợ kỹ thuật, ưu tiên chưa được cân bằng.

### 13.4. Tài liệu mẫu ngắn

~~~markdown
# Postmortem: Checkout failures after timeout rollout

## Impact
- Giao dịch hợp lệ tại vùng A có tỷ lệ thất bại cao từ 10:04 đến 10:32.
- Một số giao dịch trong khoảng lỗi cần đối soát kết quả thanh toán.

## What happened
- Cấu hình timeout mới được triển khai theo quy trình hiện tại.
- Ở tải production, đuôi độ trễ backend vượt timeout mới.
- Retry và độ bao phủ giám sát chưa đủ làm tăng/che giấu tác động.
- Nhóm giảm thiểu bằng rollback sau khi đánh giá tương thích.

## Contributing conditions
- Môi trường kiểm thử chưa có phân phối độ trễ đại diện.
- Canary chưa đo thành công thanh toán đầu cuối theo vùng.
- Quy tắc alert chỉ đo một phần lỗi backend.
- Quy trình support escalation chưa quy định rõ mẫu nhiều ticket.

## What worked
- Nhóm lưu được deployment marker, trace và kết quả trước/sau rollback.
- IC chỉ định một nguồn cập nhật và có kế hoạch đối soát giao dịch.

## What we will improve
- Kiểm thử timeout với tải đại diện; owner, hạn và test chứng minh.
- Canary có SLI checkout theo vùng và rule tự dừng rollout.
- Runbook xử lý trạng thái giao dịch unknown và phương án đối soát.
- Diễn tập support phát hiện sự cố trước alert.

## Uncertainties
- Cần đối chiếu thêm dữ liệu provider để xác nhận số giao dịch bị ảnh hưởng.
~~~

Đây là **mẫu giả định**, không phải kết luận của một incident thật. Không nên sao chép số đo hay tên người vào tài liệu vận hành khi chưa có bằng chứng và quyền truy cập phù hợp.

## 14. Chuyển kết luận hệ thống thành hành động cải tiến

Một postmortem tốt không dừng ở câu “cần cẩn thận hơn”. Hành động nên làm thay đổi **môi trường, khả năng phát hiện, phạm vi ảnh hưởng hoặc khả năng khôi phục**.

### 14.1. Thứ tự ưu tiên các loại kiểm soát

Một khung tham khảo:

1. **Loại bỏ hoặc giới hạn đường gây lỗi:** validation/policy, cấu hình không thể vượt giới hạn an toàn, quyền tối thiểu.
2. **Giới hạn phạm vi ảnh hưởng:** canary, progressive rollout, circuit breaker, feature flag, phân đoạn traffic.
3. **Phát hiện sớm:** SLI theo hành trình/vùng, synthetic checks, telemetry client và logic cảnh báo có hành động.
4. **Giảm thiểu nhanh:** rollback an toàn, runbook được diễn tập, tool thu thập bằng chứng và phân quyền rõ.
5. **Khôi phục hậu quả:** idempotency, reconciliation, restore có kiểm chứng, theo dõi khách hàng bị ảnh hưởng.
6. **Con người và quy trình:** đào tạo theo tình huống, review, handoff, nhịp cập nhật, tabletop drill.

Đào tạo là cần thiết ở nhiều trường hợp nhưng thường **không đủ nếu công cụ vẫn cho phép cùng lỗi lan rộng**. Ưu tiên nên xét hiệu quả kỳ vọng, chi phí, rủi ro mới và khả năng kiểm chứng, không đặt một thứ tự cứng cho mọi hệ thống.

### 14.2. Ví dụ action items có thể kiểm chứng

| Điều kiện đã phát hiện | Hành động đề xuất | Chủ sở hữu theo vai trò | Bằng chứng hoàn thành |
|---|---|---|---|
| Timeout thiếu kiểm tra theo tải thực tế | Thêm test phân phối độ trễ/backend load vào pipeline | Nhóm checkout | Cấu hình lỗi cũ làm test fail; cấu hình phù hợp làm test pass |
| Release phủ 100% traffic trước khi có đo đủ | Canary theo vùng và tự dừng trên SLI thanh toán | Nhóm phát hành + SRE | Diễn tập rollout lỗi bị dừng trước khi mở rộng |
| Alert không thấy lỗi client | Bổ sung SLI kết quả nghiệp vụ và synthetic check | Observability | Tái hiện tình huống giả định phát page đúng ngưỡng |
| Retry khuếch đại tải | Thiết kế backoff, giới hạn retry, idempotency | Nhóm thanh toán | Kiểm thử tải/chập chờn không tạo giao dịch trùng hoặc vòng lặp vô hạn |
| Support phát hiện trước nhưng escalation chậm | Quy định tiêu chí nhiều ticket và đường gọi on-call | Support + on-call owner | Tabletop cho thấy gửi escalation và nhận phản hồi đúng nhịp |
| Rollback phải thao tác thủ công chưa diễn tập | Viết/kiểm chứng runbook rollback và checklist dữ liệu | Platform/Technical owner | Diễn tập rollback đạt tiêu chí trong môi trường đại diện |
| Tồn giao dịch chưa rõ trạng thái | Lập dashboard/reconciliation queue có người sở hữu | Payment operations | Mọi giao dịch unknown được theo dõi và kết thúc theo điều kiện được kiểm chứng |

### 14.3. Đừng tạo một action item mơ hồ

**Yếu:** “Kỹ sư cần cẩn thận hơn khi deploy.”

**Mạnh hơn:** “Trước ngày được thống nhất, nhóm phát hành triển khai canary tối thiểu ở vùng phù hợp; một bản rollout giả lập làm tăng lỗi checkout phải tự dừng và không mở rộng, kết quả được lưu vào biên bản diễn tập.”

Một action item tốt thường có:

- **Vấn đề/rủi ro cụ thể** nó giải quyết.
- **Người sở hữu** có thẩm quyền và nguồn lực.
- **Hạn xử lý** và mức ưu tiên phù hợp.
- **Cách chứng minh** thay đổi làm hệ thống tốt hơn.
- **Rủi ro/đánh đổi** do chính biện pháp mới tạo ra.
- **Liên kết** tới incident, problem, bug, change request hoặc runbook.

Đừng đánh đồng “đã viết tài liệu” với “đội đã làm được trong ứng phó”. Runbook cần được thử với người trực; alert cần được kiểm thử bằng dữ liệu; canary cần chứng minh có thể phát hiện và dừng lỗi thật.

## 15. Đo kết quả mà không tạo động cơ che giấu sự cố

Cách chọn metric tác động đến hành vi của con người. Một tổ chức chỉ thưởng cho nhóm có “ít incident nhất” có thể vô tình khuyến khích hạ SEV, trì hoãn khai báo hoặc gộp sự cố khác nhau.

| Chỉ số | Điều có thể học | Nguy cơ nếu dùng sai |
|---|---|---|
| **Time to detect** | Khoảng trống trong phát hiện tác động | Đặt mốc impact start muộn hơn thực tế để trông đẹp |
| **Time to acknowledge** | Đường cảnh báo và phản ứng on-call | Ack cho đủ KPI mà không điều tra |
| **Time to mitigate / restore** | Năng lực giảm hại và khôi phục | Đóng incident sớm khi backlog/dữ liệu chưa ổn |
| **Tác động tới SLI/SLO và người dùng** | Quy mô, thời lượng, nhóm bị ảnh hưởng | Chỉ xem trung bình toàn hệ thống, bỏ phân đoạn nhỏ |
| **Change failure rate** | Chất lượng thay đổi và guardrail | Quy lỗi cho người deploy hoặc che giấu thay đổi thất bại |
| **Tái diễn và near miss** | Điểm yếu chung cần sửa | Không báo near miss vì sợ tăng số sự kiện |
| **Action items được kiểm chứng** | Khả năng học hỏi và cải tiến thực sự | Đếm số ticket đóng thay vì hiệu quả của thay đổi |

Metric nên dùng để **cải tiến năng lực hệ thống**, không làm bảng điểm trừng phạt cá nhân. Cần ghi định nghĩa mốc, quy tắc loại trừ và chất lượng dữ liệu. Với chữ viết tắt **MTTR**, phải nói rõ đang đo *restore*, *repair* hay *recover* để tránh so sánh những khái niệm khác nhau.

### 15.1. Near miss có giá trị học hỏi

Một **near miss** là tình huống có nguy cơ gây tác hại nhưng được chặn hoặc không tạo hậu quả đáng kể trong hoàn cảnh cụ thể. Ví dụ một canary phát hiện lỗi cấu hình và tự dừng rollout trước khi ảnh hưởng diện rộng.

Đừng bỏ qua near miss chỉ vì “không có incident”. Nó có thể cho thấy một lớp phòng vệ hoạt động, đồng thời hé lộ lỗ hổng ở lớp trước đó. Thu thập những tình huống này một cách không trừng phạt giúp tổ chức sửa hệ thống **trước** khi xảy ra sự cố lớn.

## 16. Truyền thông về lỗi mà không biến nó thành công cụ đổ lỗi

Người dùng và đối tác cần sự thật về tác động, xử lý và hậu quả; họ không cần suy đoán về phẩm chất cá nhân của người triển khai. Trong một bản cập nhật tốt:

- Nêu **điều đã xác nhận**: chức năng và nhóm người dùng bị ảnh hưởng, khoảng thời gian, trạng thái hiện tại.
- Nêu **hành động đã thực hiện** và kết quả kiểm chứng.
- Nêu **điều đang điều tra** nếu cơ chế lỗi hoặc quy mô hậu quả còn chưa chắc chắn.
- Đưa hướng dẫn an toàn cho người dùng, ví dụ cách kiểm tra giao dịch pending.
- Cam kết **thời điểm cập nhật tiếp theo**, không hứa ETA khôi phục không có cơ sở.
- Sau sự cố, mô tả các lớp phòng vệ sẽ cải tiến khi kết quả điều tra đủ vững.

### 16.1. Ví dụ hai cách nói

**Thiếu phù hợp:** “Một nhân viên đã chỉnh nhầm timeout khiến thanh toán hỏng. Chúng tôi đã nhắc nhở nhân viên.”

**Phù hợp hơn khi bằng chứng đã đủ:**

> Trong khoảng 10:04–10:32 (UTC+7), một số giao dịch thanh toán tại vùng A không thể hoàn tất. Một thay đổi cấu hình timeout đã tương tác với độ trễ thực tế của dịch vụ thanh toán và khiến yêu cầu lỗi tăng. Chúng tôi đã hoàn tác thay đổi và xác nhận các giao dịch mới hoạt động bình thường. Các giao dịch có trạng thái chưa rõ đang được đối soát riêng. Chúng tôi đang bổ sung kiểm thử theo tải đại diện và điều kiện dừng rollout dựa trên kết quả giao dịch.

Ngôn ngữ không đổ lỗi **không được che giấu** mức ảnh hưởng hoặc lỗi thuộc trách nhiệm tổ chức. Phải nói rõ nếu người dùng cần hành động, có rủi ro dữ liệu hoặc cần liên hệ hỗ trợ.

## 17. Đưa tư duy hệ thống vào runbook và diễn tập

Runbook không chỉ nói “nếu alert X thì restart Y”. Một runbook an toàn nên làm rõ **mục tiêu, bối cảnh, điều kiện dùng, rủi ro, giới hạn và bằng chứng khôi phục**.

~~~text
RUNBOOK: Checkout failures after deployment

Kích hoạt:
- SLI giao dịch hợp lệ giảm; synthetic check thất bại; hoặc support
  báo nhiều người dùng không thanh toán được.

1. Xác minh ảnh hưởng
   - Kiểm tra hành trình người dùng, vùng, tenant và loại giao dịch.
   - Xem traffic, good/bad events, độ mới của metric; đối chiếu ticket.
   - Ghi impact start và mức chưa chắc chắn.

2. Chỉ huy và bảo vệ người dùng
   - Kiểm tra incident hiện hữu; khai báo và phân SEV theo tiêu chí.
   - Chỉ định IC, technical lead, communications lead và scribe.
   - Với giao dịch chưa rõ trạng thái, đánh giá idempotency trước retry.

3. Điều tra và giảm thiểu
   - Xem deployment/config gần nhất như một giả thuyết, không kết luận ngay.
   - Kiểm tra các phụ thuộc, timeout, retry, backend latency, queue.
   - Chọn rollback/feature flag/giới hạn tải theo rủi ro và quyền.
   - Ghi người thực hiện, mục tiêu, thời điểm, trước/sau, điều kiện dừng.

4. Xác minh restored
   - Kiểm tra SLI theo vùng và end-to-end; không chỉ HTTP status.
   - Quan sát khoảng ổn định phù hợp; đánh giá pending transactions.
   - IC công bố trạng thái thực; giao owner xử lý dữ liệu tồn đọng.

5. Học hỏi
   - Reconstruct timeline và hoàn cảnh quyết định.
   - Kiểm tra nhiều điều kiện góp phần, không dừng ở tên người deploy.
   - Mở action items kiểm chứng được; cập nhật runbook và diễn tập.
~~~

Trong diễn tập, người điều phối có thể **thay đổi dữ kiện theo từng lượt** để kiểm tra cách đội cập nhật giả thuyết, thay vì chỉ yêu cầu người trực thuộc lòng một lệnh rollback.

### 17.1. Kịch bản tabletop

**Bối cảnh:** vừa triển khai cấu hình timeout, alert backend chưa tăng đáng kể, nhưng support có nhiều ticket. Hệ thống thanh toán bên thứ ba chậm, một số giao dịch có trạng thái không rõ. Một trưởng nhóm cho rằng “chắc do người deploy”.

**Lượt 1 — Phát hiện:** nhóm phải nhận ra tín hiệu từ support, kiểm tra giao dịch đầu cuối và đánh giá SEV; không gạt bỏ vì CPU bình thường.

**Lượt 2 — Bằng chứng trái chiều:** trace cho thấy một số lỗi trước backend, một số lỗi ở nhà cung cấp. Nhóm phải tách sự kiện quan sát khỏi giả thuyết và tránh kết luận chỉ dựa trên deployment marker.

**Lượt 3 — Biện pháp giảm thiểu:** rollback được đề xuất nhưng có giao dịch chưa rõ trạng thái. Nhóm phải nêu điều kiện an toàn, phân vai, kiểm soát retry và giao người đối soát.

**Lượt 4 — Tình huống giao tiếp:** một người yêu cầu nêu tên người triển khai trong cập nhật khách hàng. Communications lead cần tập trung vào tác động, hành động và thông tin đã xác nhận.

**Lượt 5 — Postmortem:** facilitator yêu cầu ít nhất ba điều kiện góp phần độc lập và ba action items có test hiệu quả, không chấp nhận câu “nhắc nhân viên cẩn thận” làm giải pháp duy nhất.

**Đánh giá:** hành động bảo vệ người dùng có kịp không, nguồn thông tin có nhất quán không, quyết định có bằng chứng không, runbook có rào chắn dữ liệu không, và các cải tiến có thể kiểm chứng không.

## 18. Bài tập tự đánh giá

### Bài tập A — Đổi câu quy lỗi thành câu hỏi hệ thống

Trong một incident, người điều phối nói: “Kỹ sư trực thiếu kinh nghiệm nên rollback chậm.”

**Yêu cầu:** Viết lại thành ba câu hỏi có thể điều tra.

**Gợi ý đáp án:**

1. Người trực đã nhìn thấy tín hiệu nào, và tín hiệu nào không có khi cân nhắc rollback?
2. Runbook, quyền thao tác và phép thử tương thích dữ liệu có sẵn không?
3. Có đường liên lạc tới SME hoặc cơ chế ủy quyền đủ nhanh để ra quyết định không?

### Bài tập B — Tìm nhiều điều kiện góp phần

Một lỗi retry gây bão request sau khi hệ thống phụ thuộc chậm. Hàng đợi tăng, autoscaling mở rộng worker và dịch vụ tốn tài nguyên gấp nhiều lần.

**Yêu cầu:** Nêu ít nhất bốn điều kiện hoặc cơ chế cần kiểm tra, không chỉ “ai viết retry”.

**Gợi ý đáp án:** retry không giới hạn, thiếu backoff/jitter, thao tác không idempotent, autoscaling khuếch đại lưu lượng, không có circuit breaker/load shedding, metric không đo retry per transaction, kiểm thử không có kịch bản phụ thuộc chậm.

### Bài tập C — Tách bằng chứng khỏi suy đoán

Có hai dữ kiện: (1) rollout cấu hình lúc 10:02; (2) checkout giảm tỷ lệ thành công từ 10:04. Một người kết luận “100% do rollout”.

**Yêu cầu:** Nêu điều đã biết và kiểm chứng cần làm.

**Gợi ý đáp án:** Đã biết **thứ tự thời gian**, chưa đủ chứng minh quan hệ nhân quả. Cần kiểm tra diff, trace, thay đổi lưu lượng, tình trạng provider, sự khác biệt phiên bản hoặc phân đoạn canary, kết quả sau rollback và phép tái hiện thích hợp.

### Bài tập D — Blameless có nghĩa miễn trách nhiệm không?

Một thành viên cố ý bỏ bước kiểm soát an toàn và sau đó che giấu log. Trong cuộc họp có người nói “blameless nên không được bàn tới việc này”.

**Yêu cầu:** Nêu cách xử lý cân bằng.

**Gợi ý đáp án:** Vẫn bảo vệ người dùng và bằng chứng, ghi nhận dữ kiện, thực hiện quy trình rà soát phù hợp và công bằng theo thẩm quyền. Cuộc postmortem kỹ thuật vẫn phân tích phòng vệ, nhưng vấn đề hành vi cố ý/che giấu cần được xem xét trong quy trình riêng. Không dùng blameless để xóa accountability.

### Bài tập E — Chọn action item

Sau một incident do cấu hình timeout, nhóm đề xuất:

- A. Gửi email nhắc mọi người “cẩn thận hơn”.
- B. Thêm kiểm thử tải đại diện và canary có SLI checkout, diễn tập tự dừng rollout.

**Yêu cầu:** Phương án nào phòng ngừa tốt hơn và vì sao?

**Gợi ý đáp án:** B can thiệp vào **cơ chế cho phép lỗi lọt qua và lan rộng**, có tiêu chí kiểm chứng rõ. A có thể là hoạt động thông tin bổ sung, nhưng không đủ nếu rào chắn kỹ thuật và quy trình vẫn y nguyên.

### Bài tập F — Hệ thống phục hồi nhưng báo cáo còn quy lỗi

Sau rollback, SLI checkout trở lại bình thường. Postmortem chỉ ghi “đã xác định người triển khai lỗi”; không ghi hậu quả, alert hay điều kiện tái diễn.

**Yêu cầu:** Còn thiếu những gì?

**Gợi ý đáp án:** Phạm vi tác động và dữ liệu cần đối soát, timeline quyết định, cơ chế lỗi, tín hiệu phát hiện, điều kiện góp phần, rào chắn thất bại, bằng chứng restored và action items có chủ sở hữu/kiểm chứng. Kết luận cá nhân không thay thế được các phần này.

## 19. Checklist điều tra và học hỏi theo tư duy hệ thống

Trước khi kết thúc postmortem hoặc chấp nhận một “nguyên nhân gốc”, hãy kiểm tra:

- [ ] **Ảnh hưởng người dùng:** Đã mô tả chức năng, phạm vi, thời điểm và hậu quả dữ liệu bằng bằng chứng chưa?
- [ ] **Timeline:** Đã phân biệt thời điểm tác động, phát hiện, khai báo, giảm thiểu và xác minh khôi phục?
- [ ] **Dữ kiện và giả thuyết:** Điều nào đã kiểm chứng, điều nào đang giả định? Có nguồn trái chiều nào bị bỏ qua?
- [ ] **Bối cảnh người ra quyết định:** Đã xem thông tin, công cụ, quyền và áp lực thực tế **vào thời điểm đó**, không chỉ sau khi biết kết quả?
- [ ] **Cơ chế kỹ thuật:** Đã giải thích cách các thành phần tương tác dẫn đến hậu quả?
- [ ] **Điều kiện góp phần:** Đã xem kiểm thử, rollout, giám sát, retry, runbook, con người và phối hợp liên nhóm?
- [ ] **Rào chắn:** Đã xác định lớp phòng ngừa, giới hạn, phát hiện hoặc phục hồi nào không hoạt động?
- [ ] **Ngôn ngữ:** Có dùng nhãn phán xét cá nhân thay cho mô tả có thể kiểm chứng không?
- [ ] **Accountability:** Vai trò, người thao tác, người ra quyết định và người sở hữu cải tiến có rõ mà không suy tội vội vàng?
- [ ] **Bảo vệ người dùng:** Hậu quả còn tồn, giao dịch không rõ trạng thái và hướng dẫn hỗ trợ đã có người theo dõi?
- [ ] **Action items:** Mỗi cải tiến có owner, hạn, tiêu chí test và mức ưu tiên dựa trên rủi ro?
- [ ] **Độ độc lập:** Các rào chắn mới có dùng chung một điểm lỗi mà chưa kiểm tra không?
- [ ] **Phản hồi:** Có kế hoạch diễn tập, đo hiệu quả và cập nhật runbook/giám sát sau thay đổi?

Ba câu hỏi cuối cùng rất hữu ích khi mọi người có xu hướng chốt báo cáo quá sớm:

> **Nếu một người khác ở cùng vị trí, với cùng dữ liệu và công cụ, họ có thể ra quyết định tương tự không?**  
> **Chúng ta có thể thay đổi điều kiện nào để một lỗi đơn lẻ không gây tác động lớn cho người dùng?**  
> **Làm sao kiểm chứng rằng cải tiến mới thực sự giúp phát hiện, giới hạn hoặc phục hồi tốt hơn trong lần tới?**

Tư duy hệ thống giúp tổ chức chuyển trọng tâm từ **“tìm ai để trách”** sang **“hiểu điều gì đã xảy ra, tại sao lựa chọn ấy có vẻ hợp lý, những rào chắn nào thiếu và cách thiết kế khả năng phục hồi tốt hơn”**. Kết hợp với Incident Command, bằng chứng SLI/SLO, truyền thông trung thực, postmortem không đổ lỗi và cải tiến có thể kiểm chứng, cách tiếp cận này vừa tôn trọng trách nhiệm của con người vừa bảo vệ người dùng khỏi việc lặp lại cùng một sự cố.
