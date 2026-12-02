# Tạm dừng rollout và các thay đổi không thiết yếu

Trong một đợt phát hành canary, tỷ lệ thanh toán thất bại bắt đầu tăng. Người trực đề nghị dừng rollout để lỗi không lan sang người dùng khác. Cùng lúc, pipeline của nhóm khác đang chuẩn bị đổi cấu hình cân bằng tải, hệ thống GitOps tự đồng bộ một bản cấu hình mới, một tác vụ schema migration đã bắt đầu, và đội bảo mật có lịch gia hạn chứng chỉ sắp hết hạn.

Câu hỏi không đơn giản là **“Có nên đóng băng mọi thay đổi?”**. Dừng một rollout rủi ro có thể giúp giới hạn thiệt hại, nhưng việc hủy bừa một migration đang chạy có thể để dữ liệu dở dang; tắt mọi automation có thể vô hiệu hóa autoscaling hoặc gia hạn chứng chỉ; chặn cả emergency rollback có thể khiến người dùng tiếp tục chịu lỗi. Đội cần phân biệt **tạm dừng mở rộng**, **ngừng bắt đầu thay đổi mới**, **hủy thao tác chưa chạy**, **hoàn tác tác động đã có** và **cho phép ngoại lệ phục hồi có kiểm soát**.

Trong chương **Ứng phó thay đổi** của module **DEVOPS_INCIDENT_MANAGEMENT**, bài này giải thích cách chủ động ngăn các thay đổi không thiết yếu làm phức tạp incident, đồng thời duy trì đường giảm thiểu và khôi phục dịch vụ. Kỹ năng liên quan trực tiếp tới phát hiện, phân cấp ảnh hưởng, Incident Command, điều tra, giảm thiểu, xác minh khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cập nhật runbook và diễn tập.

> **Nguyên tắc chính:** Khi dịch vụ đang mất ổn định, hãy hạn chế **những thay đổi có thể làm tăng hoặc che giấu tác động**, nhưng không được vô điều kiện dừng các cơ chế thiết yếu bảo vệ người dùng, dữ liệu và an toàn vận hành.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **pause rollout, stop rollout, abort/cancel, rollback/revert, change freeze** và **emergency change**.
2. Xác định khi nào nên chặn mở rộng phát hành, đóng băng thay đổi không thiết yếu hoặc chỉ khoanh vùng một service/cohort.
3. Nhận diện các thao tác **không thể dừng an toàn giữa chừng**, đặc biệt database migration, IaC apply, failover và xử lý dữ liệu bất đồng bộ.
4. Thiết kế phạm vi freeze theo dịch vụ, môi trường, vùng, phụ thuộc, loại thay đổi và thời hạn; xác định ngoại lệ có thẩm quyền.
5. Phối hợp IC, technical lead, release manager, platform owner, data owner và communications lead để tránh thao tác production chồng chéo.
6. Xác minh trạng thái **thực sự đã tạm dừng** qua runtime, deployment controller, queue và change audit, thay vì chỉ nhìn một nút “Pause” trên giao diện.
7. Thiết lập tiêu chí tiếp tục rollout sau incident với bằng chứng khôi phục, kiểm tra tác động tồn đọng và canary mới.
8. Tổ chức diễn tập, viết runbook và action items giúp giảm thời gian dừng thay đổi mà không bỏ qua an toàn.

## 2. Vì sao một incident cần kiểm soát các thay đổi đồng thời?

Trong môi trường DevOps, nhiều nhóm có quyền tự động phát hành liên tục. Khi không có sự cố, đó là lợi thế: thay đổi nhỏ, kiểm thử tự động và feedback nhanh. Khi dịch vụ đang suy giảm, các thay đổi đồng thời có thể tạo thêm vấn đề:

| Nguy cơ | Ví dụ | Hậu quả đối với ứng phó |
|---|---|---|
| **Tăng blast radius** | Canary có lỗi tiếp tục mở từ 5% lên 100% lưu lượng | Nhiều người dùng chịu tác động hơn |
| **Làm nhiễu bằng chứng** | Hai nhóm cùng đổi timeout và connection pool | Khó biết thay đổi nào làm chất lượng tốt/xấu đi |
| **Thay đổi trạng thái trong khi chẩn đoán** | GitOps tự đồng bộ cấu hình khác với bản vừa được kỹ sư sửa | Người trực mất trạng thái ổn định để kiểm tra |
| **Làm hỏng rollback** | Migration đổi schema trong lúc nhóm ứng dụng chuẩn bị quay về bản cũ | Phiên bản cũ không còn đọc đúng dữ liệu |
| **Tăng tải lên hệ thống đang yếu** | Backfill, batch import hoặc benchmark bắt đầu đúng lúc database quá tải | Hệ thống phục hồi chậm, ảnh hưởng lan rộng |
| **Tạo sự cố thứ hai** | Nâng cấp cluster khi service đang lỗi ở một vùng | Mất thêm năng lực dự phòng |
| **Mất khả năng truy vết** | Thao tác console khẩn không có change event | Timeline và postmortem thiếu dữ kiện |
| **Gián đoạn điều kiện phòng vệ** | Dừng cả backup hoặc certificate renewal vì freeze quá rộng | Tạo rủi ro dữ liệu và bảo mật mới |

**Freeze có mục tiêu là một biện pháp kiểm soát rủi ro**, không phải công cụ bảo đảm rằng mọi thứ sẽ ổn định nếu không làm gì. Trạng thái hệ thống vẫn có thể thay đổi qua traffic, autoscaling, TTL, lỗi phụ thuộc, tiến trình tự chạy hoặc điều kiện tải. Đội ứng phó phải tiếp tục quan sát.

### 2.1. Tránh “mọi thay đổi đều xấu”

Có những thay đổi chủ động **giảm tác động**: stop rollout, tắt feature flag gây lỗi, rollback cấu hình tương thích, tăng capacity theo runbook, định tuyến khỏi một vùng hỏng hoặc điều chỉnh rate limit để bảo vệ phụ thuộc. Chặn tất cả thao tác có thể làm incident kéo dài.

Quy tắc tốt hơn là phân biệt:

- **Không thiết yếu trong lúc incident:** phát hành tính năng mới, refactor, nâng cấp phụ thuộc chưa cấp bách, thay đổi tối ưu chi phí, thử nghiệm không cần thiết.
- **Thiết yếu cho giảm thiểu/khôi phục:** thao tác được đánh giá có thể giảm tác động và có người chịu trách nhiệm, bằng chứng, giới hạn an toàn.
- **Thiết yếu để duy trì bảo vệ:** backup, giám sát, xoay chứng chỉ đang sắp hết hạn, xử lý bảo mật khẩn hoặc hoạt động tự động quan trọng; vẫn phải đánh giá có thể trì hoãn an toàn hay không.
- **Đang thực hiện và cần quyết định riêng:** migration, restore, IaC apply hoặc giao dịch bất đồng bộ không thể mặc định hủy tức thì.

## 3. Từ điển hành động: pause, stop, cancel, abort, rollback và freeze

| Thuật ngữ | Mục đích | Điều nó **không** tự làm | Ví dụ |
|---|---|---|---|
| **Pause rollout** | Giữ rollout ở một bước, không tăng tỷ lệ/phạm vi tiếp xúc theo quy tắc đã đặt | Không tự quay instance đã cập nhật về bản cũ | Giữ canary 5% thay vì mở lên 50% |
| **Stop further promotion** | Ngăn chuyển bản phát hành sang stage/cohort/vùng tiếp theo | Không nhất thiết ngăn reconciliation trong stage hiện tại | Không đưa bản lỗi từ staging/canary sang production rộng |
| **Cancel queued change** | Hủy công việc còn nằm trong hàng đợi, chưa bắt đầu tác động | Không đảo ngược công việc đã được thực thi | Hủy job deploy lúc 16:00 chưa chạy |
| **Abort active execution** | Cố gắng dừng một job hoặc workflow đang hoạt động nếu có cơ chế an toàn | Không bảo đảm giao dịch hạ tầng/dữ liệu đã thực hiện được đảo ngược | Hủy bước mở rộng traffic nhưng giữ resource đã tạo |
| **Rollback/revert** | Thực hiện thay đổi mới để quay về trạng thái mong muốn trước đó | Không tự hoàn tác side effect, schema hoặc dữ liệu đã ghi | Hoàn tác cấu hình timeout từ revision 42 về 41 |
| **Change freeze** | Tạm hạn chế một tập thay đổi theo phạm vi và thời hạn đã quyết định | Không tự động ảnh hưởng mọi công cụ hoặc mọi nhà cung cấp | Chặn phát hành không thiết yếu cho checkout và dependency |
| **Emergency change** | Thay đổi khẩn để giảm hại hoặc xử lý rủi ro nghiêm trọng theo luồng phê duyệt phù hợp | Không miễn trách nhiệm, kiểm soát dữ liệu hoặc ghi nhận | Rollback có kiểm chứng trong SEV1 |
| **Resume rollout** | Cho phép rollout được tiếp tục sau khi đạt điều kiện | Không bảo đảm bản cũ/đang dừng vẫn phù hợp và an toàn | Mở lại canary với bộ kiểm thử và guardrail mới |

Công cụ khác nhau có thể dùng từ *pause*, *suspend*, *stop*, *abort* với ngữ nghĩa khác nhau. **Không suy luận từ tên nút hoặc tên lệnh**; phải biết thao tác ấy tác động đến control plane, runtime, tiến trình đang chạy và trạng thái dữ liệu thế nào.

### 3.1. Pause không đồng nghĩa rollback

Giả sử canary đã phục vụ 10% lưu lượng. Pause rollout tại bước hiện tại chỉ giữ trạng thái **90% bản cũ và 10% bản mới** (nếu cơ chế hoạt động đúng và không có thao tác khác). Người dùng trong 10% canary vẫn có thể lỗi. Nếu mục tiêu là **ngăn lỗi tiếp diễn ngay trong canary**, cần đánh giá thêm tắt flag, chuyển traffic khỏi canary hoặc rollback an toàn.

Vì thế, sau khi nhấn “Pause”, người trực phải hỏi:

1. Người dùng nào **vẫn đang nhận phiên bản lỗi**?
2. Traffic allocation có thật sự đứng yên?
3. Việc pause ảnh hưởng đến autoscaling, health replacement, migration hay job nền không?
4. Có cần biện pháp giảm thiểu bổ sung cho phần đã bị ảnh hưởng?

### 3.2. Abort không bảo đảm atomic rollback

Một IaC apply có thể đã tạo subnet và thay IAM policy trước khi người thực hiện hủy thao tác. Một migration có thể đã sửa nhiều dòng dữ liệu nhưng chưa chạy xong. Lệnh hủy có thể chỉ **ngừng các bước tiếp theo**, để lại trạng thái từng phần.

Đặc biệt với resource stateful, cần biết:

- Những bước nào đã commit?
- Có transaction hoặc checkpoint thực sự hỗ trợ rollback không?
- Những thành phần nào còn tự tiếp tục sau khi job chính bị hủy?
- Có cần tiếp tục **đến một safe stopping point** thay vì dừng ngay?
- Phải xác minh dữ liệu/route/permission nào sau khi thao tác ngừng?

## 4. Những tình huống nên cân nhắc dừng mở rộng hoặc freeze

Không cần đợi root cause để **giới hạn rủi ro lan rộng**. Tín hiệu quyết định chủ yếu là ảnh hưởng và khả năng một thay đổi mới làm tình hình tệ hơn.

| Tình huống | Phương án thường đáng xét | Lý do |
|---|---|---|
| Canary có SLI suy giảm tại đúng nhóm nhận bản mới | Pause promotion, giữ phạm vi, đánh giá flag-off/rollback | Tránh đưa tác động sang nhóm lớn hơn |
| Major incident chưa rõ nguyên nhân, nhiều nhóm cùng chuẩn bị deploy | Freeze thay đổi không thiết yếu trong phạm vi phụ thuộc liên quan | Giảm nhiễu và nguy cơ second incident |
| Dịch vụ dữ liệu có nghi ngờ sai lệch hoặc ghi trùng | Dừng đường ghi/replay rủi ro theo thẩm quyền, tạm hạn chế release | Bảo vệ tính đúng dữ liệu trước tối ưu uptime |
| Phụ thuộc dùng chung suy giảm, load đang gần giới hạn | Hoãn batch/backfill và thay đổi tăng tải không cần thiết | Không làm đợt nghẽn nặng hơn |
| Có rollout đang mở rộng tự động theo metric không phản ánh lỗi người dùng | Pause automation mở rộng, kiểm chứng SLI đúng | Guardrail hiện tại có thể bỏ sót tác động |
| Region A mất năng lực, đội chuẩn bị khôi phục tại B | Hoãn nâng cấp/đổi route không liên quan ở B | Bảo vệ môi trường dự phòng đang cần dùng |
| Incidents lặp lại sau một chuỗi release | Đánh giá freeze có thời hạn và kiểm tra release safety | Giảm thay đổi tiếp theo trước khi có điều kiện tin cậy |
| Chỉ một alert hạ tầng nhiễu, chưa có tác động | Triage trước; có thể chưa cần freeze | Tránh đóng băng toàn công ty vô căn cứ |

**SEV cao có thể là tín hiệu tự động yêu cầu đánh giá freeze**, nhưng không nên gán cứng “mọi SEV1 = freeze toàn công ty” nếu phạm vi không liên quan. Chính sách phải dựa trên phụ thuộc, blast radius và mức rủi ro.

### 4.1. Quyết định sớm nhưng có đường đánh giá lại

Một thông báo ban đầu có thể là: “Tạm dừng mở rộng rollout trên checkout và các thay đổi không thiết yếu tới database dùng chung, hiệu lực ngay; IC đánh giá lại sau khi có trạng thái tác động và kiểm chứng tính ổn định. Các thay đổi khẩn phải đi qua luồng ngoại lệ.”

Đây là **biện pháp tạm thời có mục tiêu**, không phải phán quyết rằng deployment chắc chắn là nguyên nhân. Nếu dữ liệu mới loại trừ phụ thuộc, có thể thu hẹp freeze; nếu lỗi lan rộng, có thể mở rộng.

## 5. Cách xác định phạm vi change freeze

Freeze quá hẹp có thể để thay đổi phụ thuộc gây rủi ro; quá rộng có thể ngăn khôi phục, tạo backlog khổng lồ và làm đội không tuân thủ vì không khả thi.

Một quyết định freeze nên định nghĩa đủ bảy chiều:

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Service/domain** | Dịch vụ và luồng nào nằm trong phạm vi? | checkout, payment adapter, session service |
| **Environment** | Production, staging, DR hay toàn bộ? | production và môi trường DR liên quan |
| **Region/cluster/cohort** | Có giới hạn vùng, tenant, tuyến traffic? | region A và database dùng chung |
| **Change type** | Chặn code deploy, config, IaC, migration, batch hay flag promotion? | release tính năng, config không cấp bách, IaC capacity optimization |
| **Critical dependencies** | Những thành phần dùng chung nào cần bảo vệ? | DB, broker, gateway và routing |
| **Duration/checkpoint** | Khi nào bắt đầu, ai đánh giá, điều kiện nới? | Từ 09:20 tới khi IC công bố điều kiện resume |
| **Exceptions/authority** | Ai phê duyệt emergency fix, backup hoặc security action? | Technical lead đề xuất, change authority quyết định theo policy |

Phạm vi nên được ghi **trong hồ sơ incident và hệ thống quản lý thay đổi** ở mức đủ để những đội không có mặt trong bridge vẫn biết điều gì bị chặn.

### 5.1. Sơ đồ phụ thuộc để chọn phạm vi

~~~mermaid
flowchart LR
    C["Checkout"] --> P["Payment adapter"]
    C --> D["Orders DB"]
    C --> G["API Gateway"]
    P --> X["Provider thanh toán"]
    D --> B["Backup / replication"]
    G --> I["Identity"]
    S["Nhóm search"] --> D
    A["Nhóm analytics"] --> D
~~~

Nếu checkout lỗi do DB dùng chung, freeze chỉ checkout có thể chưa đủ: nhóm analytics đang chạy một backfill hoặc nhóm search đổi DB connection cap vẫn có thể làm quá tải hoặc biến đổi trạng thái. Nhưng **không phải vì phụ thuộc chung mà phải vô điều kiện đóng băng mọi loại công việc của search và analytics**; chỉ các thay đổi có thể ảnh hưởng resource/capacity/schema/route liên quan mới cần xem xét.

### 5.2. Đánh giá riêng môi trường DR

Khi vùng dự phòng trở thành nơi phục hồi, cần bảo vệ nó khỏi những thay đổi không thiết yếu. Đồng thời, không nên chặn **provisioning và cấu hình bắt buộc** để khôi phục vùng DR. Tách hai luồng:

- Thay đổi mang tính sản phẩm hoặc tối ưu thường ngày tại DR: có thể hoãn.
- Thay đổi cần để đạt RTO/RPO, khôi phục kết nối và quyền, bảo đảm dữ liệu: có thể đi qua emergency path với kiểm soát rõ.

## 6. Những thay đổi thường được hoãn, duy trì hoặc xử lý ngoại lệ

| Hạng mục | Hướng xử lý trong freeze | Vì sao |
|---|---|---|
| Release tính năng không liên quan giảm hại | **Hoãn** | Tránh thêm biến số mới |
| Thử nghiệm A/B hoặc mở rộng flag sản phẩm | **Hoãn** | Có thể đổi cohort, hành vi và số đo |
| Nâng cấp framework, image nền, cluster theo lịch | **Hoãn nếu an toàn** | Giảm rủi ro tương thích và gián đoạn |
| Benchmark, data backfill, index rebuild không cấp bách | **Hoãn hoặc giảm tải có kiểm soát** | Tránh tranh chấp tài nguyên |
| Thay đổi IaC tối ưu chi phí | **Hoãn** | Có thể giảm capacity ở thời điểm xấu |
| Emergency rollback/flag-off đã kiểm chứng | **Ngoại lệ có quản trị** | Giảm ảnh hưởng đang diễn ra |
| Capacity tăng để giữ luồng cốt lõi | **Ngoại lệ có quản trị** | Bảo vệ throughput, cần kiểm chứng chi phí và downstream |
| Backup/replication đang chạy an toàn | **Thường duy trì** | Chặn có thể mất khả năng khôi phục dữ liệu |
| Giám sát, alert, synthetic checks | **Thường duy trì** | Cần bằng chứng để điều phối |
| Rotation chứng chỉ/token sắp hết hạn | **Đánh giá khẩn** | Hoãn vô thời hạn có thể tạo outage thứ hai |
| Vá lỗ hổng đang bị khai thác | **Đánh giá emergency security** | Rủi ro bảo mật có thể lớn hơn rủi ro thay đổi |
| Autoscaler/controller bảo đảm capacity | **Không mặc định tắt** | Tắt có thể gây thiếu tài nguyên hoặc sai trạng thái |
| Schema migration đang xử lý | **Quyết định theo safe stopping point** | Hủy giữa chừng có thể làm dữ liệu không nhất quán |

Các từ “thường”, “nếu an toàn”, “đánh giá” là cố ý. Chính sách tổ chức, tính chất hệ thống, rủi ro dữ liệu và nghĩa vụ hợp đồng có thể thay đổi quyết định.

## 7. Incident Command: ai được phép đóng băng, ai thực hiện?

| Vai trò | Trách nhiệm chính |
|---|---|
| **Incident Commander (IC)** | Đánh giá nhu cầu hạn chế thay đổi, điều phối phạm vi, checkpoint, người nhận thông báo và sự nhất quán quyết định |
| **Technical/Operations Lead** | Chỉ ra thay đổi có khả năng tăng tác động; đánh giá pause, rollback, emergency action và expected signal |
| **Release/Deployment Owner** | Xác minh pipeline, stage, canary, job đang chạy; thực hiện pause/promotion gate theo quyền được giao |
| **Platform/GitOps/IaC Owner** | Xác minh reconciler, automation, apply đang chạy, trạng thái runtime và cách khóa thay đổi không thiết yếu |
| **Data Owner/Domain SME** | Đánh giá migration, message replay, schema, replication, idempotency và safe stopping point |
| **Change Authority theo chính sách** | Phê duyệt hoặc ủy quyền ngoại lệ khi hành động vượt thẩm quyền on-call/IC |
| **Security Lead** | Đánh giá những thay đổi bảo vệ an ninh, chứng cứ, vá lỗ hổng khẩn và rủi ro khi dừng rotation |
| **Communications Lead** | Thông báo nội bộ phạm vi freeze, mốc đánh giá; truyền thông khách hàng về tác động, không tiết lộ phỏng đoán không cần thiết |
| **Scribe / Timeline Keeper** | Ghi ai yêu cầu freeze, thời điểm, thay đổi bị chặn, ngoại lệ, trạng thái thực và điều kiện resume |
| **Service Owner / Business Liaison** | Xác định chức năng trọng yếu, mức chấp nhận giảm chức năng và ưu tiên công việc phục hồi |

IC **không mặc nhiên có quyền tắt hệ thống triển khai toàn tổ chức hoặc phê duyệt mọi thay đổi dữ liệu**. Mỗi tổ chức cần quy định rõ thẩm quyền để tránh vừa chờ phê duyệt không cần thiết, vừa tạo quyền quá rộng khi khẩn cấp.

### 7.1. Tuyên bố freeze không chỉ là một tin nhắn chat

Thông báo trên incident bridge chỉ hiệu quả nếu các nhóm được thông tin và **các đường phát hành thực sự được kiểm soát**. Có thể cần:

- Bật deployment gate trên công cụ quản lý phát hành.
- Chặn promotion ở môi trường production theo policy.
- Đặt trạng thái hold với những change request đã lên lịch.
- Thông báo owners của GitOps, config, DB, networking và phụ thuộc.
- Kiểm tra pipeline/job đang chạy, automated sync và thao tác console ngoài pipeline.
- Có danh sách exception và người trực để xét duyệt nhanh.

Sau khi phát lệnh, phải xác nhận **nhận thông tin và thực thi** từ những owners trọng yếu. Tránh viết “đã freeze toàn bộ” khi chỉ dừng một pipeline.

## 8. Phân biệt kiểm soát ở CI/CD, GitOps, IaC và runtime

### 8.1. CI/CD: gate và job state

Một pipeline có thể chứa build, test, deploy canary, promotion và post-deploy migration. Dừng pipeline tại một bước có thể:

- Chặn promotion tương lai nhưng để canary vẫn phục vụ.
- Hủy job deploy nhưng resource đã cập nhật một phần.
- Không ảnh hưởng các pipeline khác hoặc thao tác qua console.
- Không ngăn các job đã được scheduler lên lịch hoặc đang chạy tại runtime.

Vì vậy, xác minh:

1. Có job/promotion nào đã được **queue**?
2. Bước nào đang **running**, đã **applied**, đã **completed**?
3. Những môi trường/cohort nào đang sử dụng artifact mới?
4. Có rollback path không? Bước nào có thay đổi dữ liệu?
5. Có job ngoài pipeline như cron, controller hoặc deployment của nhóm khác?

### 8.2. GitOps: desired state và reconciler

GitOps thường dùng controller đưa trạng thái runtime về trạng thái trong Git. Khi khẩn cấp, hai thao tác dễ bị nhầm:

- **Pause reconciliation:** giữ controller không tiếp tục áp dụng diff theo cấu hình tạm thời.
- **Revert desired state:** tạo thay đổi có kiểm soát đưa Git về phiên bản mong muốn và cho reconciler hội tụ.

Nếu một người sửa tay manifest runtime nhưng GitOps tiếp tục reconciliation, hệ thống có thể **tự quay lại phiên bản đang lỗi**. Ngược lại, tắt toàn bộ reconciler quá lâu có thể cản trở health remediation hoặc phát hiện drift cần thiết. Phải biết công cụ thực hiện những tác vụ tự động nào và phương án giới hạn pause.

~~~text
                 CI/CD gate
                      |
                      v
Git desired state -> GitOps controller -> runtime objects -> user traffic
   ^                    ^                      ^
   |                    |                      |
commit / revert      sync / pause          effective revision

Dừng tại một vị trí không tự động dừng mọi điểm còn lại.
~~~

### 8.3. IaC: plan và apply có thể không nguyên tử

Khi một job IaC đang apply, **hủy job không đảm bảo tài nguyên sẽ quay về state trước**. Có thể đã cập nhật firewall rule, IAM policy hoặc database instance class rồi mới hủy.

Trước khi abort, hỏi:

- Công cụ hoặc provider hỗ trợ rollback ở thao tác đó đến mức nào?
- Phần nào đã apply và có mất kết nối với một dependency không?
- Có chạy đồng thời hai apply/state lock không?
- Có cần tiếp tục một bước an toàn trước khi dừng?
- Sau dừng, ai kiểm tra observed state và cập nhật state representation?

Đừng áp dụng ngược một plan cũ một cách máy móc: trạng thái thực có thể đã thay đổi vì nhiều bên.

### 8.4. Config và feature flag: save khác effective

Một flag hoặc config revision có thể được control plane đánh dấu đã lưu, nhưng client SDK dùng cache/TTL, instance vẫn chạy giá trị cũ, hoặc targeting policy chỉ tác động một tenant. Pause mở rộng flag và **tắt flag đã bật** là hai quyết định khác nhau.

Cần thu:

- Revision trước/sau và phạm vi người dùng nhận.
- Activation event và thời điểm runtime báo effective.
- Cache/TTL và instance chưa nhận revision.
- Side effect của luồng đã chạy khi flag được bật.
- SLI theo cohort và kết quả kiểm tra nghiệp vụ.

### 8.5. Batch, queue, cron và dữ liệu

Một freeze release mới không ngăn tác vụ batch đã nằm trong queue. Những tác vụ có thể tiếp tục thay đổi dữ liệu và tải. Nhưng **pause consumer** cũng có thể làm message hết hạn, dồn backlog hoặc vi phạm deadline nghiệp vụ; cần đánh giá khả năng retry, deduplication và thứ tự xử lý.

Cần phân biệt:

- **Pause ingestion:** ngừng nhận việc mới, vẫn xử lý job đã nhận.
- **Drain:** để tác vụ đang chạy hoàn tất tới điểm an toàn.
- **Pause consumers:** ngừng lấy message mới, giữ backlog.
- **Cancel tasks:** hủy từng tác vụ nếu có cơ chế bồi hoàn.
- **Replay:** phát lại dữ liệu, có nguy cơ side effect trùng.

Không thao tác hàng loạt chỉ vì một nhãn “stop all”.

## 9. Rủi ro của việc dừng rollout khi trạng thái đang ở giữa

### 9.1. Mixed-version deployment

Trong rolling update, bản cũ và bản mới có thể chạy đồng thời. Nếu đã pause, cần kiểm tra:

- Client mới có tương thích backend cũ không?
- Worker mới có đọc message do producer cũ tạo không, và ngược lại?
- Session, cache key, schema và API contract có tương thích?
- Rolling state có đủ replica phục vụ tải, và retry có khuếch đại lỗi không?
- Nếu tiếp tục giữ mixed-version vài giờ, có rủi ro xuất hiện trễ không?

Một rollout được pause nhưng hệ thống ở trạng thái không tương thích **không phải trạng thái an toàn**. Đội có thể cần hoàn tất một bước tương thích hoặc thực hiện rollback có kiểm chứng trước khi ổn định.

### 9.2. Database migration

Ví dụ migration expand–migrate–contract có thể gồm thêm cột, backfill, chuyển code sang schema mới rồi xóa cột cũ. Nếu dừng ở giữa:

- Một số dòng đã được backfill, số khác chưa.
- Hai phiên bản ứng dụng có thể dùng schema khác nhau.
- Index đang build làm tăng tải và có thể giữ lock.
- Mọi thao tác rollback dữ liệu có thể làm mất bản ghi mới.

Trước khi dừng, cần người sở hữu migration xác định **mốc nhất quán có thể kiểm tra**. Đôi khi an toàn hơn là cho một bước đang chạy **hoàn tất checkpoint** nhưng chặn bước destructive tiếp theo, thay vì giết tiến trình ngay.

### 9.3. Hạ tầng và mạng

Một thay đổi route/load balancer có thể đã chuyển một phần lưu lượng trước khi pause. Dừng ở giữa có thể khiến một vùng quá tải và vùng kia nhận ít traffic. Một thay đổi IAM có thể được propagate không đồng thời, khiến một service account đọc được dữ liệu còn account khác bị 403.

Người trực cần xác minh **routing thực, observed permission, capacity và failover constraints**. Nếu mất tính ổn định, một thao tác bổ sung có thể cần được thực hiện như emergency mitigation, được ghi nhận rõ.

### 9.4. Những thay đổi không thể “đảo ngược bằng nút Undo”

- Tiền đã chuyển hoặc đơn đã giao cho đối tác.
- Email/SMS đã gửi hoặc sự kiện webhook bên ngoài đã phát.
- Bản ghi đã bị xóa/ghi đè mà không có backup phù hợp.
- Queue message đã được ack và tác vụ có side effect.
- Schema/data format mới đã được lưu và không có đường chuyển ngược.
- Secret đã bị lộ và cần thu hồi theo quy trình bảo mật.

Pause rollout **không xóa tác dụng đã xảy ra**. Cần kế hoạch reconciliation, compensation hoặc hỗ trợ khách hàng.

## 10. Freeze có thời hạn và quyền xử lý ngoại lệ

Một freeze nên có **người sở hữu, thời điểm bắt đầu, phạm vi, đường xét duyệt ngoại lệ và điểm đánh giá lại**. Nếu chỉ viết “đến khi có thông báo mới”, các nhóm có thể không biết liệu có được xử lý vá bảo mật khẩn, gia hạn chứng chỉ hay khôi phục capacity không.

### 10.1. Bảng phân loại yêu cầu ngoại lệ

| Loại yêu cầu | Thông tin tối thiểu | Hướng ra quyết định |
|---|---|---|
| **Mitigation liên quan incident** | Tác động đang giảm nhờ thao tác nào, rủi ro, rollback/stop | Ưu tiên xét ngay theo incident process |
| **An ninh khẩn cấp** | Tính cấp bách, nguy cơ nếu hoãn, khả năng cô lập phạm vi | Security + change authority phối hợp IC |
| **Chứng chỉ/secret sắp hết hạn** | Deadline, hậu quả khi hết hạn, kiểm thử khả năng thay thế | Cho phép có kiểm soát nếu hoãn tạo outage lớn hơn |
| **Backup/restore/capacity bảo vệ dữ liệu** | Dữ liệu/rủi ro đang bảo vệ, tác động phụ, owner | Giữ hoặc thực hiện qua đường phù hợp |
| **Release tính năng chưa cấp bách** | Lý do kinh doanh, phụ thuộc, lịch mới | Hoãn tới khi resume |
| **Thay đổi ưu tiên nhưng có thể chờ** | Chi phí hoãn, phương án thay thế | Đánh giá sau checkpoint, không tự coi là khẩn |

**Ngoại lệ không phải một đường tắt bí mật**. Cần ghi những người được tham vấn, quyết định, điều kiện kiểm chứng và tình trạng công việc.

### 10.2. Mẫu tiêu chí ngoại lệ

Trước khi phê duyệt một emergency change trong freeze:

1. **Hậu quả nếu không làm là gì?** Dựa trên tác động người dùng hoặc rủi ro cụ thể.
2. **Tại sao không thể chờ?** Mốc hết hạn, mức lan rộng hoặc ràng buộc an toàn.
3. **Phương án ít rủi ro hơn có tồn tại không?**
4. **Ai có quyền và năng lực làm?** Có backup owner khi người chính không sẵn sàng?
5. **Thay đổi có side effect dữ liệu hoặc bảo mật?** Ai xác nhận giới hạn?
6. **Kết quả tốt/xấu được đo bằng gì?**
7. **Khi nào đánh giá lại, dừng, rollback hoặc bàn giao?**

Câu trả lời nên ngắn và có căn cứ. Trong những tình huống khẩn, đội có thể dùng cấu trúc đã duyệt trước để không phải viết lại toàn bộ thủ tục.

## 11. Một chuỗi quyết định điển hình khi incident bắt đầu trong rollout

~~~mermaid
flowchart TD
    A["SLI / người dùng báo suy giảm"] --> B["Xác minh tác động, phạm vi và thay đổi đang chạy"]
    B --> C{"Có promotion đang mở rộng blast radius?"}
    C -- "Có" --> D["Giữ bước tiếp theo / stop promotion theo quyền"]
    C -- "Không" --> E["Đánh giá thay đổi khác đang chạy và sắp chạy"]
    D --> E
    E --> F{"Cần freeze thay đổi không thiết yếu?"}
    F -- "Có" --> G["IC xác định phạm vi, owner, checkpoint, exceptions"]
    F -- "Chưa" --> H["Theo dõi thay đổi liên quan, ghi lý do"]
    G --> I["Xác minh CI/CD, GitOps, IaC, config, batch và runtime"]
    H --> I
    I --> J{"Phần đã triển khai đang tiếp tục gây hại?"}
    J -- "Có" --> K["Đánh giá mitigation an toàn: flag-off / rollback / route / degrade"]
    J -- "Chưa rõ" --> L["Thu bằng chứng giá trị cao và gọi SME"]
    L --> K
    J -- "Không" --> M["Giữ trạng thái ổn định và giám sát"]
    K --> N["Thao tác có kiểm soát; kiểm chứng trước/sau"]
    M --> O["Đánh giá restored và điều kiện resume"]
    N --> O
    O --> P["Resume dần hoặc duy trì hold; truyền thông và postmortem"]
~~~

**Dừng expansion là ưu tiên thực hành thường gặp**, nhưng không dùng sơ đồ để bỏ qua rủi ro stateful. Nếu job chưa đến điểm có thể dừng an toàn, kỹ sư phụ trách có thể giữ một bước đang chạy tới checkpoint dưới sự điều phối của IC và Data Owner.

## 12. Chọn phạm vi dựa trên SLI/SLO, SEV và tác động thật

Các số đo giúp quyết định *freeze bao rộng, lâu tới đâu và khi nào nới*:

- **SLI theo hành trình:** người dùng có thanh toán, đăng nhập, tạo đơn hoặc đọc dữ liệu đúng không?
- **SLO và error budget:** chất lượng lệch khỏi mục tiêu bao nhiêu trong cửa sổ đo, burn rate tăng ra sao?
- **SEV:** mức huy động/ứng phó theo tiêu chí tổ chức.
- **Blast radius:** thay đổi có thể tác động tới bao nhiêu dịch vụ, vùng và tenant?
- **Data integrity risk:** giao dịch trùng, dữ liệu sai, pending không rõ trạng thái.
- **Traffic/capacity:** khu vực dự phòng có đủ năng lực để chịu sự thay đổi không?

**Burn rate không phải công tắc duy nhất của change freeze.** Một dịch vụ phụ có burn rate cao trên ít yêu cầu có thể cần pause rollout cục bộ; một vụ sai lệch số dư nhỏ về tỷ lệ nhưng lớn về hậu quả có thể cần freeze những đường ghi và thay đổi dữ liệu liên quan.

### 12.1. Ví dụ so sánh hai tình huống

| Trường hợp | Tín hiệu | Quyết định cân nhắc |
|---|---|---|
| Canary giao diện 5% lỗi, rollback rõ, không đổi dữ liệu | Tỷ lệ lỗi ở cohort canary tăng, các nhóm khác khỏe | Pause promotion + flag-off/rollback canary, chưa chắc cần global freeze |
| Thanh toán có giao dịch trùng, schema đang migration | Dấu hiệu dữ liệu sai, lỗi liên quan DB dùng chung | Đánh giá SEV cao, kiểm soát change ở các luồng ghi, ngăn side effect và xác minh safe checkpoint |
| Provider bên ngoài suy giảm toàn vùng, nhóm định nâng cấp cluster | SLI nhiều service xấu, provider báo lỗi, capacity căng | Hoãn nâng cấp không thiết yếu để giữ năng lực ứng phó, dù deployment không phải nguyên nhân |
| Một alert CPU tự phục hồi, không có ảnh hưởng người dùng | SLI, synthetic check và support bình thường, nguồn đo đủ | Triage và theo dõi, chưa nhất thiết freeze |

## 13. Thực hiện freeze: thay đổi chính sách và xác nhận thực trạng

Một quy trình thực tế có thể gồm:

1. **IC xác định mục tiêu:** ngăn điều gì lan rộng, giữ điều gì ổn định và bảo vệ phụ thuộc nào.
2. **Chọn phạm vi:** service, environment, region, pipelines, config classes, database/infra dependencies.
3. **Đặt thời điểm hiệu lực và checkpoint:** công bố giờ, timezone, người đánh giá và điều kiện kết thúc.
4. **Gọi owner của các đường thay đổi:** CI/CD, GitOps, IaC, feature flag, data migration, batch và cloud.
5. **Đưa gate/hold vào hệ thống có quyền kiểm soát:** chỉ dùng phương án đã được kiểm chứng theo công cụ thực.
6. **Kiểm tra job đang chạy và thay đổi đã có hiệu lực:** không giả định hủy job là revert.
7. **Xác minh runtime:** version, config revision, route, IAM, DB schema, queue và background tasks trong phạm vi.
8. **Thiết lập exception path:** có người nhận, người có quyền quyết định và ghi decision log.
9. **Theo dõi và cập nhật:** thay đổi vào/ra khỏi phạm vi phải có lý do và mốc.
10. **Xem xét nới freeze:** chỉ khi có bằng chứng và kế hoạch resume được kiểm chứng.

### 13.1. “Freeze announced” khác “freeze enforced”

Có thể phân biệt trạng thái vận hành:

| Trạng thái | Ý nghĩa | Yêu cầu bằng chứng |
|---|---|---|
| **Proposed** | Đang đánh giá cần freeze và phạm vi | Impact summary, rủi ro, đề xuất |
| **Announced** | Đã thông báo chính sách tạm thời | Tin nhắn/incident record và người nhận |
| **Enforcement in progress** | Các owner đang đưa gate/hold vào công cụ | Danh sách pipelines/controllers và trạng thái |
| **Enforced within scope** | Đã kiểm tra không còn promotion/change không được phép trong phạm vi | Gate status, audit, job queue, runtime snapshot |
| **Exception active** | Có thay đổi khẩn đã cho phép | Decision ID, owner, expected signal, stop condition |
| **Reviewing release** | Đang đánh giá dữ liệu và điều kiện resume | SLI, hậu quả dữ liệu, backlog, test |
| **Lifted / partially lifted** | Một phần/toàn bộ phạm vi được phép thay đổi trở lại | Quyết định, thời điểm, rollout guardrail, người nhận |

**Không dùng một nhãn “frozen” chung cho mọi thời điểm** nếu còn pipeline chưa có quyền kiểm soát hoặc thao tác ngoài quy trình chưa rõ. Nêu phạm vi và mức chắc chắn.

## 14. Mẫu chính sách tạm thời trong incident record

~~~yaml
# Ví dụ cấu trúc mô tả, không phải cấu hình có thể chạy trực tiếp.
incident:
  id: INC-2026-124
  severity: SEV1
  commander: incident-commander
  primary_impact: "Checkout failure spike during rollout"
  declared_at: "2026-12-01T09:18:00+07:00"

change_hold:
  id: HOLD-2026-124
  state: enforcement_in_progress
  reason: "Limit rollout exposure and avoid concurrent nonessential changes"
  effective_at: "2026-12-01T09:20:00+07:00"
  scope:
    environments: ["production"]
    services: ["checkout", "payment-adapter"]
    dependencies: ["orders-db", "shared-api-gateway"]
    regions: ["region-a", "region-b"]
    prohibited:
      - "Feature releases unrelated to mitigation"
      - "Nonessential configuration optimizations"
      - "Nonurgent infrastructure upgrades"
      - "Unscheduled data backfills"
    not_automatically_blocked:
      - "Monitoring and alert delivery"
      - "Backups and required data-protection processes"
      - "Approved emergency mitigation and security work"
  enforcement:
    - owner: release-engineering
      surface: "production promotion gates"
      state: checking
    - owner: platform-team
      surface: "GitOps and IaC change pipelines"
      state: checking
    - owner: data-operations
      surface: "migration, scheduled jobs and consumer state"
      state: checking
  review:
    owner: incident-commander
    basis: "User impact, data safety, stability and resume criteria"
    next_at: "2026-12-01T09:40:00+07:00"
  exception_process:
    route: "incident change authority"
    required:
      - "Expected user benefit"
      - "Data/security constraints"
      - "Action owner, verifiable outcome, stop condition"
~~~

Mẫu cố ý ghi trạng thái *enforcement_in_progress*, không tuyên bố đã freeze hoàn toàn khi các owner còn đang kiểm tra. Không sao chép tên, tài khoản, secrets hoặc schema ví dụ sang production mà không điều chỉnh theo công cụ và chính sách thật.

### 14.1. Mẫu thông báo nội bộ

> **09:20 (UTC+7) — Tạm hạn chế thay đổi trong INC-2026-124.** Theo điều phối của IC, tạm dừng mở rộng rollout và các phát hành/cấu hình/hạ tầng không thiết yếu có thể ảnh hưởng checkout, payment adapter, orders DB và gateway liên quan tại production. Các owner vui lòng xác nhận trạng thái pipeline, GitOps, IaC, batch/migration đang chạy; không tự hủy thao tác stateful giữa chừng. Biện pháp giảm thiểu, backup và các thay đổi bảo mật khẩn cần được xem xét theo đường ngoại lệ đã công bố. IC sẽ đánh giá lại phạm vi sau cập nhật tác động và dữ liệu lúc 09:40.

Thông điệp tốt **không** nói “đóng băng tất cả, không ai được làm gì” khi vẫn có quy trình phục hồi và an toàn phải thực hiện.

## 15. Tránh khóa nhầm cơ chế tự phục hồi hoặc bảo vệ hệ thống

Đây là một trong những nguy cơ lớn nhất của freeze thiếu thiết kế.

### 15.1. Autoscaling và autohealing

Autoscaler có thể tăng replica khi tải cao, thay node lỗi, hoặc chuyển dịch workload theo chính sách. Việc vô hiệu hóa nó có thể khiến capacity tụt hoặc dịch vụ không khôi phục khi node chết. Nhưng nếu autoscaling đang làm nhiều instance mới mở quá nhiều kết nối, **cơ chế cũng có thể khuếch đại quá tải**.

Cần quyết định dựa trên:
- Nguồn tín hiệu của autoscaler có hợp lệ không?
- Điều kiện nào gây vòng lặp scale–retry–quá tải?
- Có thể giới hạn maximum/minimum hoặc tốc độ scale thay vì tắt toàn bộ không?
- Nếu tắt, có người quan sát capacity và giới hạn an toàn không?
- Khi nào khôi phục cơ chế tự động?

### 15.2. Certificate/secret rotation và nhiệm vụ bảo mật

Dừng rotation có thể làm chứng chỉ hết hạn, gây sự cố đăng nhập hoặc kết nối khác. Ngược lại, rotate trong incident có thể tăng biến số và làm mất quyền truy cập vào hệ thống phục hồi. Cần đưa rủi ro **của việc hoãn** lên cùng bàn với rủi ro **của việc thay đổi**.

Các thao tác như thu hồi khóa có dấu hiệu bị lộ hoặc vá lỗ hổng đang bị khai thác có thể không thể chờ tới hết incident; cần Security Lead và thẩm quyền thay đổi cùng quyết định.

### 15.3. Backup, replication và monitoring

Giữ monitoring và backup thường quan trọng hơn việc đạt một bề ngoài “không thay đổi gì”. Tuy nhiên, một tác vụ backup đầy tải trong lúc database suy giảm có thể cần điều chỉnh thời điểm hoặc nguồn lực, với điều kiện đánh giá mất khả năng phục hồi nếu hoãn.

Không dùng freeze để xóa log, dừng lưu audit hoặc ngăn thu bằng chứng. Nếu chính hệ thống quan sát gây quá tải, cần giảm tác động của nó bằng một quyết định cụ thể, có giới hạn và theo dõi.

## 16. Case study: rollout checkout và nhiều thay đổi đang chạy

**Kịch bản hoàn toàn giả định:** checkout sử dụng API gateway, orders DB và payment adapter. Một rollout mới đang ở canary 10%. Nhóm nền tảng có job IaC thay đổi capacity được lên lịch, trong khi một migration dữ liệu bắt đầu từ trước. Các con số là minh họa phương pháp, không mô tả sự cố thực.

### 16.1. Timeline và điểm quyết định

| Thời điểm (UTC+7) | Dữ kiện | Hành động hợp lý |
|---|---|---|
| **09:00** | Release checkout v5.4 bắt đầu ở canary 5% | Ghi marker, version, target cohort |
| **09:05** | Canary tăng 10%; tỷ lệ giao dịch không hoàn tất bắt đầu tăng | Quan sát SLI riêng canary và control |
| **09:08** | Rollout controller chuẩn bị promotion lên 30% | Giữ promotion theo runbook và quyền, không đợi root cause |
| **09:11** | Support xác nhận người dùng thấy timeout; SLI canary xấu đáng kể | Khai báo/leo thang theo tiêu chí SEV |
| **09:13** | IC được chỉ định; phát hiện job IaC capacity sắp bắt đầu lúc 09:20 | Tạm hold job chưa chạy, thông báo platform |
| **09:15** | Migration dữ liệu đã chạy 35% và chưa có checkpoint dừng an toàn rõ | Không kill tùy tiện; Data Owner kiểm tra phương án drain/complete |
| **09:18** | IC công bố change hold trong phạm vi checkout và dependencies | Gán owner kiểm tra pipelines, GitOps, DB, feature flags |
| **09:22** | Runtime xác nhận 10% phiên bản mới còn nhận traffic | Pause chỉ chặn mở rộng; cần giảm hại cho cohort hiện tại |
| **09:26** | Technical lead kiểm tra backward compatibility, đề xuất flag-off cho nhánh lỗi | Emergency mitigation với expected signal |
| **09:30** | Flag-off có hiệu lực ở phần lớn canary, lỗi giảm | Đối chiếu cohort và traffic, chú ý TTL |
| **09:36** | Migration tới checkpoint đã định, dừng trước bước destructive tiếp theo | Ghi trạng thái nhất quán và dữ liệu cần đối soát |
| **09:42** | Kiểm tra end-to-end ở vùng A/B thành công, các giao dịch mới ổn định | Tiếp tục quan sát đủ thời gian, chưa nới freeze ngay |
| **09:54** | SLI và hành trình ổn định, một số giao dịch pending có owner | IC xem xét restored với phạm vi rõ |
| **10:10** | Quyết định chỉ mở lại batch an toàn, giữ hold rollout v5.4 | Resume từng phần, chờ kết luận lỗi và guardrail |
| **Ngày sau** | Diễn tập lại canary guardrail, migration checkpoint và freeze automation | Cập nhật runbook, postmortem, action items |

Thời điểm impact start có thể sớm hơn lúc alert. Mỗi hành động phải có bằng chứng **đã có hiệu lực thực tế**, không suy từ việc người thực hiện nhấn nút.

### 16.2. Phân tích điều gì quan trọng

**09:08 – Pause sớm:** chưa cần biết root cause mới được ngăn rollout từ 10% lên 30%. Mục tiêu là không tăng số người chịu tác động trong khi đánh giá.

**09:15 – Không kill migration mù quáng:** job đã thực hiện một phần. Cần Data Owner xác định checkpoint để không làm dữ liệu không nhất quán.

**09:22 – Pause chưa giải quyết canary:** người dùng ở 10% vẫn đang gặp lỗi, nên cần mitigation riêng. Nếu có thể flag-off an toàn, đó là một emergency change **được phép thực hiện trong hold**.

**09:42 – Hành trình mới khỏe chưa phải mọi hậu quả xong:** giao dịch pending cần đối soát; trạng thái rollout v5.4 vẫn chưa được chứng minh an toàn.

**10:10 – Partial resume:** mở lại batch không gây rủi ro và đã kiểm chứng không đồng nghĩa tiếp tục rollout phiên bản nghi vấn.

### 16.3. Một phản ví dụ: khi pause trở thành điểm nghẽn

Giả sử đội ban hành “cấm mọi thay đổi” rồi chặn cả rollback hợp lệ, trong khi canary 10% vẫn lỗi. Khi ấy freeze đã **làm trái mục tiêu bảo vệ người dùng**. Quy trình ngoại lệ phải cho phép đường mitigation nhanh, rõ quyền và đủ kiểm chứng, thay vì yêu cầu mọi người chờ hết incident.

## 17. Case study bổ sung: hủy IaC apply giữa chừng

Một thay đổi IaC đang cập nhật chính sách mạng và routing cho hai cluster. Trong lúc apply, service đăng nhập bắt đầu lỗi; kỹ sư lập tức bấm “Cancel”. Pipeline báo “canceled”, nhưng một phần route mới đã được áp dụng, một phần rule cũ vẫn tồn tại.

**Bài học:**

1. “Canceled” là trạng thái job, không phải trạng thái hạ tầng.
2. Người thực hiện cần đánh giá resource nào đã được provider chấp nhận, resource nào còn pending.
3. Không khởi chạy apply ngược ngay nếu state representation và runtime chưa được đối chiếu.
4. Cần một người có quyền và hiểu hạ tầng chỉ đạo reconciliation/restore đến trạng thái ổn định.
5. Kiểm chứng bằng kết nối thực, DNS/route, quyền và hành trình người dùng.
6. Incident record phải ghi **change plan, apply event, cancellation event, observed state và biện pháp khôi phục**.
7. Postmortem cần xem khả năng canary IaC, split operations, checkpoint hoặc guardrail trước khi áp dụng phạm vi lớn.

Đây là lý do runbook freeze phải phân biệt **cancel queued job** với **abort in-progress stateful operation**.

## 18. Kiểm tra freeze có thật sự thực thi

Một bảng xác nhận ngắn có thể dùng ngay sau khi công bố:

| Bề mặt kiểm soát | Cần xác minh | Chủ sở hữu |
|---|---|---|
| **Release pipeline** | Promotion gate bật, job queue xử lý, các stage đang chạy đã được phân loại | Release owner |
| **GitOps** | Sync có bị ảnh hưởng không, desired/runtime revision có đứng yên theo scope không | Platform owner |
| **IaC** | Không có apply ngoài ngoại lệ; apply đang chạy đã kiểm tra safe point | Infrastructure owner |
| **Feature flag/config** | Không có mở rộng targeting không được phép; effective revision đã kiểm tra | Configuration owner |
| **Database/schema** | Migration đang chạy có kế hoạch hoàn tất checkpoint hoặc dừng an toàn | Data Owner |
| **Batch/queue** | Backfill/scheduled jobs được phân loại; backlog và deadline được giám sát | Job owner |
| **External/provider** | Có thay đổi phụ thuộc hoặc maintenance đã lên lịch? Có liên hệ chủ sở hữu? | Service owner/liaison |
| **Break-glass/manual path** | Người có quyền hiểu phạm vi freeze và cách ghi emergency change | Change authority |
| **Observability** | Change markers và SLI/telemetry tiếp tục hoạt động | SRE/Observability |

### 18.1. Báo cáo trạng thái có ngữ cảnh

Không nói “đã dừng mọi deployment” nếu chưa biết GitOps/console và job đang chạy. Nói cụ thể hơn:

> Production promotion của checkout đã bị giữ từ 09:18; release owner xác nhận không có job deploy mới được chạy trong pipeline này. GitOps và migration đang được platform/data owner kiểm tra; thao tác restore đã được ngoại lệ theo quyết định DEC-06. Chưa tuyên bố freeze enforced trên các bề mặt chưa xác nhận.

Một trạng thái chính xác nhưng chưa hoàn chỉnh giúp IC ra quyết định tốt hơn một nhãn “xanh” không có căn cứ.

## 19. Giám sát khi freeze đang có hiệu lực

Freeze không làm dịch vụ tự phục hồi. Sau khi kiểm soát thay đổi mới, đội tiếp tục quan sát:

- **SLI trải nghiệm người dùng** theo vùng, tenant, version, good/bad events, lượng traffic.
- **Error budget và burn rate** khi phù hợp với mục tiêu độ tin cậy.
- **Mức tiêu hao tài nguyên:** DB connections, queue age, retries, saturation, capacity.
- **Sự dịch chuyển lưu lượng:** load balancer, DNS, gateway, cohort và vùng dự phòng.
- **Trạng thái rollout/config:** revision thực, pipeline gate, feature flag targeting.
- **Hậu quả dữ liệu:** pending transactions, job chưa hoàn tất, bản ghi cần reconciliation.
- **Các thay đổi trong danh sách ngoại lệ:** đã thực hiện gì, hiệu quả/side effect và trạng thái.
- **Thay đổi ngoài dự kiến:** automated reconciliation, scheduled jobs, provider status.

### 19.1. Nguy cơ méo chỉ số

Sau khi dừng rollout, metric tổng thể có thể cải thiện vì traffic chuyển đi, không phải lỗi đã hết. Hoặc canary tiếp tục có lỗi nhưng tỷ trọng nhỏ nên SLI toàn cầu vẫn đạt. Vì thế, xem **mẫu số, lưu lượng và cohort**. Nếu hệ thống đo không có dữ liệu hoặc exporter hỏng, không được coi là “100% thành công”; cần nguồn đo khác như client, ingress, synthetic check, ticket và đối soát nghiệp vụ.

### 19.2. Đặt thời điểm đánh giá lại

IC nên định kỳ hỏi:

1. Phạm vi freeze hiện vẫn phù hợp với phạm vi lỗi không?
2. Hành trình người dùng đã giảm tác động chưa?
3. Có thay đổi nào bị hoãn đang trở thành rủi ro nếu tiếp tục chờ không?
4. Có exception nào đang tạo tác động mới hoặc chưa được kiểm chứng?
5. Công cụ kiểm soát và audit vẫn hoạt động như dự tính không?
6. Có dữ liệu mới để nới, giữ hoặc tăng phạm vi không?

Độ thường xuyên phụ thuộc SEV và hệ thống; không có chu kỳ cố định dùng chung.

## 20. Tiêu chí nới freeze và tiếp tục rollout

**Không tự động tiếp tục chỉ vì alert chuyển xanh**. Resume là một quyết định thay đổi có kiểm soát, không phải tác dụng phụ của việc đóng incident.

Một bảng tiêu chí phù hợp:

| Trục kiểm chứng | Câu hỏi phải trả lời |
|---|---|
| **Tác động hiện tại** | Hành trình quan trọng và SLI theo phân đoạn đã trở lại mức chấp nhận, ổn định đủ lâu chưa? |
| **Chất lượng dữ liệu** | Có giao dịch pending, sai lệch hoặc nguy cơ mất/trùng dữ liệu chưa được phân loại? Có owner và giới hạn? |
| **Nguồn lỗi nghi vấn** | Phiên bản/cấu hình/đường xử lý từng bị nghi vấn đã được sửa, vô hiệu hóa hoặc hạn chế? |
| **Khả năng quan sát** | Telemetry, synthetic checks và guardrail có bắt được lỗi cần phát hiện không? |
| **Năng lực phục hồi** | Rollback, flag-off, failover hoặc môi trường dự phòng còn sẵn sàng và đã kiểm thử theo phạm vi? |
| **Backlog thay đổi** | Những thay đổi hoãn có xung đột/tương tác hay phụ thuộc theo thứ tự? |
| **Quyền quyết định** | IC/service owner/change authority theo chính sách đã phê duyệt nới phạm vi nào? |
| **Kế hoạch canary** | Mở lại từng bước ra sao, thời gian quan sát, stop condition và người theo dõi là ai? |
| **Truyền thông** | Các đội và khách hàng cần thông tin gì về trạng thái phục hồi/giới hạn còn lại? |

### 20.1. Tiếp tục từng phần, không xả toàn bộ hàng đợi

Một freeze kéo dài có thể tích lũy nhiều thay đổi:

- Các bản release dựa trên schema hoặc API đã không còn đúng.
- Nhiều hotfix có thể mâu thuẫn hoặc chồng diff.
- Test artifact có thể đã cũ so với môi trường.
- Quota/capacity dự phòng thay đổi.
- Một chứng chỉ sắp hết hạn hoặc lịch bảo trì bắt buộc mới xuất hiện.

Vì vậy, trước resume:

1. **Kiểm kê và phân loại** backlog change.
2. **Revalidate** thay đổi theo trạng thái dịch vụ và phụ thuộc hiện tại.
3. **Sắp thứ tự** dựa trên rủi ro, phụ thuộc, tác động người dùng.
4. **Mở từng cohort/canary**, có giám sát SLI và khả năng dừng.
5. **Không gộp nhiều thay đổi chưa kiểm chứng** để “bắt kịp tiến độ”.
6. **Ghi rõ phần còn giữ hold** nếu chưa đủ điều kiện.

### 20.2. Đóng incident không tự động mở hết change freeze

Incident có thể được công bố restored vì giao dịch mới ổn định, nhưng root cause của bản phát hành v5.4 chưa được sửa. IC có thể phối hợp quyết định **nới hold cho các change an toàn** nhưng giữ release cụ thể chưa qua guardrail. Phân biệt:

- **Restored:** dịch vụ hiện đã hoạt động đúng theo phạm vi được công bố.
- **Hold lifted:** một tập thay đổi được phép tiếp tục theo policy.
- **Rollout resumed:** một kế hoạch release cụ thể được triển khai tiếp, thường phải qua kiểm thử và canary mới.
- **Permanent fix validated:** cơ chế lỗi và phòng vệ dài hạn đã được sửa và kiểm chứng.

Bốn mốc này có thể xảy ra ở những thời điểm khác nhau.

## 21. Truyền thông nội bộ và bên ngoài

### 21.1. Thông điệp cho các nhóm kỹ thuật

Một thông báo tốt gồm phạm vi, loại thay đổi bị hold, trạng thái áp dụng, exception path, thời điểm review và đầu mối liên hệ:

> **09:20 — Change hold có phạm vi.** Tạm ngừng promotion checkout và các thay đổi code/config/infra không thiết yếu ảnh hưởng checkout, payment adapter và orders DB ở production. Đây là biện pháp hạn chế rủi ro trong INC-2026-124; chưa phải kết luận về nguyên nhân. Các chủ pipeline, GitOps, IaC và migration vui lòng xác nhận trạng thái job đang chạy; không hủy tiến trình stateful nếu chưa đánh giá checkpoint. Emergency mitigation hoặc xử lý bảo mật khẩn được xét theo đường ngoại lệ với IC và thẩm quyền liên quan. Cập nhật quyết định tiếp lúc 09:40.

### 21.2. Thông điệp cho người dùng

Người dùng thường cần biết **chức năng nào đang lỗi, điều đã được xác nhận, chúng ta đang làm gì để giảm hại, hướng dẫn an toàn và mốc cập nhật tiếp**. Không nhất thiết mô tả “đã freeze deployments” nếu thông tin đó không giúp họ ra quyết định.

> **09:25 — Đang xử lý.** Chúng tôi đã xác nhận một phần người dùng gặp lỗi khi hoàn tất thanh toán. Đội kỹ thuật đã giới hạn phạm vi những thay đổi đang triển khai và đang thực hiện biện pháp khôi phục an toàn. Một số giao dịch có trạng thái chưa rõ đang được kiểm tra; nếu gặp tình huống này, vui lòng xác minh trạng thái qua kênh hỗ trợ trước khi gửi lại cùng yêu cầu. Chúng tôi sẽ cập nhật tiếp vào 09:40.

Hướng dẫn retry cần được chủ nghiệp vụ xác minh phù hợp với hệ thống thực. Tránh hứa ETA restored khi chưa có bằng chứng, tránh quy lỗi cho người/đội vừa deploy chỉ vì thời gian gần incident.

### 21.3. Nếu freeze gây tác động phụ

Ví dụ việc tạm dừng một batch làm báo cáo cập nhật chậm, communications lead cần nêu **hạn chế phụ được xác nhận** thay vì giữ im lặng. Những hậu quả do biện pháp khôi phục vẫn là tác động người dùng cần đo và quản lý.

## 22. Mẫu decision log cho pause và emergency exception

~~~text
INCIDENT CHANGE DECISION

Time (UTC+7): 09:18
Incident / SEV: INC-2026-124 / SEV1
Decision owner: Incident Commander (according to incident policy)
Request: Pause checkout promotion at canary 10%
Impact evidence: checkout success SLI degraded for exposed cohort
Reason: Prevent increased user exposure while investigating

Affected paths:
- Checkout release promotion to 30% and beyond
- Nonessential config/IaC changes affecting orders DB
- Related batch/backfill not required for recovery

Active operations:
- Migration M-78 at 35%; owner to identify safe checkpoint
- IaC job INF-32 queued, not yet started; hold requested

Not automatically stopped:
- Monitoring/alerting and backup processes
- Emergency mitigation with approved safety checks
- Time-sensitive security actions under exception path

Owners:
- Release owner: confirm promotion gate state and runtime exposure
- Platform owner: inspect GitOps/IaC status
- Data owner: evaluate migration checkpoint
- Scribe: record changes, evidence, next review
- Communications lead: notify relevant teams

Expected evidence:
- Canary percentage no longer increases
- No unapproved release/config/infra change in defined scope
- Impact SLI and data signals continue to be observable

Exceptions:
- DEC-06: disable feature flag after data compatibility check

Next review: 09:40, or earlier if impact/data risk changes
Stop/revise hold if: critical protective automation would be harmed,
  scope changes, or a safer alternative is verified
~~~

Một decision log ngắn có thể được chuẩn hóa để dùng giữa các incident. **Tên người và hệ thống thực phải được điền từ dữ liệu đã xác minh**; không đưa secret, token, giá trị thanh toán hoặc thông tin nhạy cảm vào kênh chung.

## 23. Runbook tổng hợp: pause rollout và nonessential changes

~~~text
RUNBOOK: Control rollout and nonessential changes during incidents

TRIGGER
- SLI / end-to-end impact significant, or rollout guardrail fails
- Incident Command identifies concurrent changes increasing risk
- Data integrity / capacity / dependency issue requires stable state

STEP 1 — TRIAGE AND OWNERSHIP
- Confirm user journey, impacted cohorts, traffic, severity, confidence
- Determine who is Incident Commander and technical/change authority
- Record rollout ID, config revision, active migrations, IaC state
- Check current stop/rollback mechanisms and data safety constraints

STEP 2 — LIMIT EXPANSION
- If safe and authorized, hold next rollout promotion immediately
- Verify canary traffic allocation and actual runtime versions
- Do not assume pausing promotion removes faulty versions
- Decide whether separate mitigation is needed for exposed users

STEP 3 — DEFINE CHANGE HOLD
- Set service/environment/region/dependencies and change categories
- Set effective time, owner, next checkpoint and emergency path
- Notify all relevant release/platform/config/data/batch owners
- Hold queued nonessential work; inspect in-progress work separately

STEP 4 — CHECK ENFORCEMENT
- CI/CD gate + queued/running job inventory
- GitOps sync state + desired/observed versions
- IaC apply/audit + observed resources
- Feature flag/config effective revision and TTL
- Migration/backup/queue/cron/autoscaler safe states
- Confirm no unapproved manual/concurrent changes in scope

STEP 5 — ENABLE SAFE MITIGATION
- Technical lead proposes rollback/flag-off/traffic shift/degrade
- Data owner checks schema, transaction state, idempotency, replay
- Change/security authority approves where required
- Assign one action owner, expected signal, stop and fallback conditions
- Record exactly what was executed, at what time, in which scope

STEP 6 — VERIFY USERS AND DATA
- Check SLI by cohort, traffic, synthetic and business transaction
- Confirm no new duplicate writes, missing jobs or data inconsistencies
- Check backlog/pending transactions and owners
- Declare mitigated/restored only in verified scope and observation window

STEP 7 — REVIEW AND RESUME
- IC/service owner reviews current impact and freeze scope
- Inventory held changes; revalidate compatibility/tests/dependencies
- Reopen lower-risk changes in controlled order; use canary/guardrails
- Retain hold for faulty change until specific release criteria are met
- Notify all teams of what is lifted and what remains blocked

STEP 8 — LEARN
- Preserve incident timeline and decisions, including exceptions
- Postmortem without blame: why rollout guardrail did not stop sooner
- Update release pipeline, change audit, runbook and drills
- Track action items with owner, deadline and proof of effectiveness
~~~

Đây là **khung vận hành**, không phải script thực thi. Mọi lệnh/công cụ cần được đội sở hữu hệ thống kiểm chứng và cấp quyền. Không sao chép thao tác hủy job, stop controller hoặc restore dữ liệu từ môi trường khác mà chưa hiểu ngữ nghĩa.

## 24. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách thực hành tốt hơn |
|---|---|---|
| Nhấn Pause rồi nghĩ 100% người dùng đã hết lỗi | Canary vẫn đang phục vụ và gây hại | Kiểm tra runtime exposure, giảm thiểu phần đã rollout |
| Freeze toàn công ty mà không xác định scope | Chặn change khẩn, tăng backlog và người dùng vẫn lỗi | Freeze theo dịch vụ, dependency, type và checkpoint |
| Hủy migration/IaC giữa chừng vì muốn “đứng yên” | Trạng thái từng phần, dữ liệu hoặc mạng không nhất quán | Đánh giá safe checkpoint và observed state với owner |
| Chặn mọi automation, cả backup và autoscaling | Tạo rủi ro capacity/dữ liệu/bảo mật | Xem riêng từng cơ chế bảo vệ và exception |
| Không kiểm tra GitOps/controller | Cấu hình có thể tự quay về bản lỗi | Quản lý desired state, sync và runtime thực |
| Chỉ thông báo trên chat mà không thiết lập gate | Pipeline khác vẫn phát hành | Xác nhận enforcement trên từng bề mặt |
| Để nhiều nhóm rollback/đổi route cùng lúc | Khó phân biệt tác dụng và tăng rủi ro | Một nguồn quyết định chung, owner và expected signal |
| Không có emergency exception | Không thể giảm tác động khi cần | Đường phê duyệt khẩn nhanh, có điều kiện an toàn |
| Không đặt checkpoint hoặc exit criteria | Freeze kéo dài, khó quản trị | Mốc đánh giá và tiêu chí nới bằng SLI, dữ liệu, guardrail |
| Resume tất cả queued changes cùng lúc | Tạo đợt thay đổi lớn, xung đột và incident mới | Revalidate, sắp thứ tự, mở dần bằng canary |
| Coi SLI toàn hệ thống xanh là hết lỗi | Nhóm canary/tenant có thể vẫn lỗi | Đo theo cohort, traffic và hành trình |
| Quy trách nhiệm cho người deploy gần nhất | Bỏ lỡ điều kiện hệ thống và rào chắn yếu | Postmortem đa yếu tố, blameless nhưng có owner cải tiến |

## 25. Diễn tập: thay đổi vẫn chạy trong lúc freeze được công bố

Một bài tabletop hoặc game day nên kiểm tra **khả năng thực thi thực tế**, không chỉ khả năng đọc quy định.

### 25.1. Sáu lượt diễn tập

**Lượt 1 — SLI xấu ở canary.** Nhóm phát hiện checkout thất bại tại 10% người dùng nhận bản mới. Nhiệm vụ: xác định điều kiện pause và ai có quyền, không chờ root cause để chặn mở rộng.

**Lượt 2 — Pipeline đã pause nhưng canary vẫn lỗi.** Nhiệm vụ: đề xuất biện pháp giảm thiểu cho cohort hiện hữu, đồng thời giữ bằng chứng deployment và cấu hình.

**Lượt 3 — Migration đang ở 35%.** Người điều phối thông báo migration không có atomic rollback. Nhiệm vụ: gọi Data Owner, tìm safe checkpoint và ngăn bước destructive tiếp theo nếu cần.

**Lượt 4 — GitOps tự khôi phục trạng thái không mong muốn.** Một engineer sửa tay routing nhưng controller reconcile về Git. Nhiệm vụ: quản lý desired state và phối hợp owner thay vì sửa đi sửa lại.

**Lượt 5 — Exception khẩn.** Chứng chỉ thanh toán sắp hết hạn, nhưng change freeze chưa có ngoại lệ. Nhiệm vụ: quyết định dựa trên hậu quả của việc hoãn, kiểm tra thẩm quyền, test và thông tin cho IC.

**Lượt 6 — Restored nhưng backlog change lớn.** SLI luồng mới bình thường, còn pending transactions và sáu release đang chờ. Nhiệm vụ: chọn tiêu chí nới một phần, sắp thứ tự release và bàn giao đối soát.

### 25.2. Tiêu chí chấm diễn tập

| Năng lực | Bằng chứng đạt |
|---|---|
| **Speed** | Promotion được chặn kịp trước khi mở rộng; không chờ phân tích root cause không cần thiết |
| **Safety** | Không kill migration hoặc replay giao dịch thiếu kiểm chứng |
| **Enforcement** | Kiểm tra pipeline, controller và runtime, không chỉ nhắn thông báo |
| **Scope** | Đủ bảo vệ các dependency liên quan nhưng không đóng băng quá rộng |
| **Exceptions** | Emergency mitigation/security action có chủ sở hữu, thẩm quyền và phép thử |
| **Coordination** | IC, technical lead, release/platform/data owner và comms chia vai rõ |
| **Recovery** | Xác minh SLI, hành trình, dữ liệu và trạng thái tồn đọng |
| **Resume** | Revalidate backlog thay đổi và mở dần bằng guardrail |
| **Learning** | Action items có chủ sở hữu, mốc và cách kiểm chứng lại |

Diễn tập thực trên production có thể gây tác động thật; cần phạm vi, quyền phê duyệt, phương án dừng và kiểm soát an toàn tương ứng. Có thể bắt đầu từ tabletop/môi trường cô lập rồi tăng độ thực tế sau khi kiểm tra đủ.

## 26. Bài tập tự đánh giá có gợi ý giải

### Bài A — Pause có đủ chưa?

Rollout ứng dụng tới 20% traffic; SLI cohort này suy giảm. Bạn pause promotion nhưng lỗi vẫn duy trì ở 20%.

**Câu hỏi:** Vì sao? Cần bước gì tiếp?

**Gợi ý:** Pause ngăn tăng exposure, không loại bỏ instance/code đã triển khai. Kiểm tra phiên bản và traffic thực; đánh giá flag-off, rollback, route shift hoặc giải pháp khác theo điều kiện an toàn.

### Bài B — Freeze có phạm vi

Checkout lỗi ở region A, cùng dùng database với service analytics. Nhóm analytics có một backfill lớn chưa khởi chạy, nhóm search có thay đổi UI độc lập.

**Câu hỏi:** Nên freeze những gì?

**Gợi ý:** Cân nhắc hoãn backfill ảnh hưởng DB dùng chung và rollout checkout, đánh giá cả dependency. Không cần mặc định chặn thay đổi UI search nếu không thể ảnh hưởng incident hoặc đường phục hồi. Ghi phạm vi và lý do.

### Bài C — Hủy job IaC

IaC apply đã sửa firewall rule, đang xử lý route thì bị cancel. Pipeline báo “canceled”.

**Câu hỏi:** Có thể nói đã trở về trạng thái cũ không?

**Gợi ý:** Không. Cần đối chiếu audit, observed resources, state và kết nối thực; có thể phải xử lý trạng thái từng phần tới safe configuration với platform owner.

### Bài D — Migration stateful

Backfill đã xử lý 40% bản ghi. Một kỹ sư muốn dừng process ngay khi SEV1 được khai báo.

**Câu hỏi:** Dừng thế nào an toàn?

**Gợi ý:** Data Owner xác định checkpoint, transaction semantics, schema/consumer compatibility. Có thể cho bước hiện tại drain tới mốc nhất quán, chặn bước tiếp theo, rồi xác minh số dòng và dữ liệu. Không kill tùy ý.

### Bài E — Ngoại lệ security

Trong freeze, chứng chỉ API sắp hết hạn trong 30 phút. Hoãn chắc chắn khiến người dùng mất kết nối; rotate cũng có rủi ro.

**Câu hỏi:** Cách xử lý?

**Gợi ý:** Security/platform owner và change authority đánh giá khẩn, kiểm tra phương án rotate, quyền, rollback, synthetic check, phạm vi và mốc. Không dùng freeze như cấm tuyệt đối; cũng không tự thay cert ngoài quy trình.

### Bài F — SLI xanh, traffic mất

Sau pause và rollback, lỗi tại backend giảm về 0% nhưng traffic tới ứng dụng giảm 90%; support vẫn báo truy cập lỗi.

**Câu hỏi:** Có restored chưa?

**Gợi ý:** Chưa đủ bằng chứng. Kiểm tra client/ingress/DNS, lượng yêu cầu, synthetic check, cohort, hành trình nghiệp vụ và dữ liệu. SLI đẹp với mẫu số giảm có thể che ảnh hưởng.

### Bài G — Không có ngoại lệ cho rollback

IC tuyên bố “cấm mọi change” ngay cả khi bản release lỗi còn chạy và có rollback an toàn được kiểm chứng.

**Câu hỏi:** Quy tắc freeze nên sửa thế nào?

**Gợi ý:** Chặn thay đổi không thiết yếu, cho phép emergency mitigation theo policy với owner, an toàn và chứng cứ. IC đánh giá tác động, không tự động bỏ qua quyền dữ liệu/bảo mật.

### Bài H — GitOps lại triển khai bản lỗi

Nhóm đã rollback tay ở runtime, vài phút sau controller phục hồi desired state cũ trong Git, đưa bản lỗi trở lại.

**Câu hỏi:** Điểm thiếu là gì?

**Gợi ý:** Không quản lý control plane GitOps và desired state. Cần phối hợp owner để revert trạng thái mong muốn hoặc tạm hạn chế reconciliation theo runbook, sau đó kiểm chứng runtime và ngăn lặp.

### Bài I — Resume hàng đợi

Incident đã restored, có tám release chưa triển khai. Một quản lý yêu cầu “chạy hết tối nay để bù tiến độ”.

**Câu hỏi:** Tại sao không nên?

**Gợi ý:** Các release có thể xung đột, test đã cũ hoặc phụ thuộc thay đổi. Kiểm kê, sắp xếp theo rủi ro và thứ tự, kiểm tra lại artifact/schema, mở canary, giám sát và giữ stop condition.

### Bài J — Phân biệt trạng thái

Pipeline stopped, IC thông báo “đã đóng băng mọi thay đổi”. Nhưng một config console và một batch vẫn có thể ghi dữ liệu.

**Câu hỏi:** Báo cáo đúng nên như thế nào?

**Gợi ý:** Chỉ nói release pipeline đã hold trong phạm vi xác minh; đánh dấu các bề mặt config/batch đang kiểm tra. Không tuyên bố enforced toàn hệ thống khi chưa có bằng chứng.

### Bài K — SEV3 hay global freeze?

Một canary giao diện có lỗi nhỏ ở 1% users, dễ flag-off, không liên quan dữ liệu. Dịch vụ thanh toán độc lập đang phát hành an toàn.

**Câu hỏi:** Có nhất thiết global freeze không?

**Gợi ý:** Không. Pause/revert canary cục bộ, triage tác động và giữ quyền đánh giá lại. Phạm vi freeze nên tương xứng blast radius và dependency, không theo phản xạ.

### Bài L — Đóng incident có được resume ngay?

Dịch vụ checkout restored nhưng root cause v5.4 chưa được hiểu, canary guardrail vẫn chưa phát hiện được lỗi và còn giao dịch pending.

**Câu hỏi:** Có thể mở lại rollout v5.4 ngay không?

**Gợi ý:** Không chỉ vì incident đóng. Cần sửa hoặc cô lập yếu tố nghi vấn, kiểm tra guardrail, đánh giá dữ liệu, thiết kế canary mới, có quyền và stop condition. Có thể nới hold cho những change an toàn khác.

## 27. Checklist vận hành một trang

Trước, trong và sau khi tạm dừng rollout/thay đổi:

- [ ] **Người dùng:** Hành trình, phạm vi, SLI, traffic, rủi ro dữ liệu và SEV đã được xác minh?
- [ ] **Exposure:** Rollout đang ở cohort/vùng/instance nào? Promotion mới có thể mở rộng tác động không?
- [ ] **Ngữ nghĩa thao tác:** Pause, cancel, abort và rollback có tác dụng cụ thể gì ở công cụ đang dùng?
- [ ] **Runtime:** Sau khi hold, những phiên bản/cấu hình nào vẫn phục vụ và gây ảnh hưởng?
- [ ] **Stateful work:** Migration, queue, IaC, restore có checkpoint an toàn hay side effect chưa hoàn tất?
- [ ] **Phạm vi:** Freeze bao gồm service, môi trường, dependency, loại change và thời điểm hiệu lực nào?
- [ ] **Thiết yếu:** Monitoring, backup, autoscaling, rotation, security action nào không được vô điều kiện chặn?
- [ ] **Quyền:** IC, technical lead, change/security authority và owner từng hệ thống đã được xác định?
- [ ] **Enforcement:** Pipeline, GitOps, IaC, config, feature flag, batch và manual path đã được xác nhận trạng thái?
- [ ] **Audit:** Có danh sách change đang chạy/đang chờ, người thực hiện, decision ID và expected signal?
- [ ] **Ngoại lệ:** Có đường emergency mitigation với điều kiện dữ liệu và stop condition rõ?
- [ ] **Điều tra:** Đã giữ dữ kiện change–incident, phân biệt tương quan/giả thuyết và giới hạn của telemetry?
- [ ] **Giảm thiểu:** Pause promotion có đủ không, hay cohort đã nhận bản lỗi cần rollback/flag-off riêng?
- [ ] **Khôi phục:** SLI theo phân đoạn, end-to-end, traffic, dữ liệu và backlog đã đạt tiêu chí?
- [ ] **Resume:** Có checkpoint, người quyết định, kiểm kê thay đổi, revalidate test và canary mới?
- [ ] **Truyền thông:** Các nhóm biết chính xác điều gì bị chặn/được phép và mốc cập nhật tiếp?
- [ ] **Học hỏi:** Postmortem không đổ lỗi, runbook, policy và bài diễn tập đã có action item kiểm chứng được?

Ghi nhớ năm câu khi quyết định kiểm soát thay đổi giữa một incident:

> **Rollout đang tiếp tục đưa rủi ro tới bao nhiêu người dùng, và có thể chặn mở rộng an toàn không?**  
> **Sau khi dừng, điều gì vẫn đang chạy hoặc vẫn tác động tới dữ liệu?**  
> **Những thay đổi nào không thiết yếu cần hoãn, và hoạt động bảo vệ nào phải tiếp tục?**  
> **Ai có quyền cho phép ngoại lệ giảm thiểu, và tín hiệu nào chứng minh nó hiệu quả?**  
> **Khi nào đủ căn cứ nới hold, và làm sao tiếp tục từng bước mà không tạo incident thứ hai?**

Tạm dừng rollout và các thay đổi không thiết yếu là **một công cụ giảm rủi ro có phạm vi, không phải nút dừng toàn bộ hệ thống**. Khi hiểu chính xác trạng thái đang thực thi, bảo vệ những công việc stateful, giữ đường emergency mitigation và xác minh thực trạng bằng chứng người dùng, Incident Command có thể vừa ngăn tác động lan rộng vừa phục hồi dịch vụ an toàn. Giá trị lâu dài nằm ở việc biến những điểm yếu của gate, controller, migration, quyền và quy trình resume thành runbook, guardrail và bài diễn tập được kiểm chứng.
