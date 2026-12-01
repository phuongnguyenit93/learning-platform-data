# Những điều kiện tổ chức cần có trước khi xây dựng IDP

**Internal Developer Platform (IDP)** có thể giúp nhóm phát triển tự tạo dịch vụ, cấp tài nguyên và triển khai phần mềm qua những **lộ trình chuẩn (golden paths)**. Nhưng một tổ chức không trở nên sẵn sàng xây IDP chỉ vì đã có Kubernetes, Terraform, CI/CD hoặc một developer portal. Thách thức lớn hơn thường là **quyền sở hữu, tiêu chuẩn chung, cách ra quyết định, năng lực vận hành và mức độ hiểu nhu cầu của developer**.

Vì vậy, câu hỏi đúng trước khi đầu tư không chỉ là “Chúng ta cần cài công cụ gì?”, mà là:

> **Tổ chức có một vấn đề lặp lại đủ quan trọng để giải quyết bằng nền tảng dùng chung, có người chịu trách nhiệm sản phẩm đó, và có khả năng duy trì cam kết với những nhóm sẽ sử dụng nó hay chưa?**

Bài học thuộc chương **Tổng quan** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Nó trình bày những điều kiện **cần có để bắt đầu có trách nhiệm**, những năng lực **có thể hình thành dần**, cách kiểm chứng mức sẵn sàng và cách chọn một thử nghiệm IDP nhỏ nhưng hữu ích. Phạm vi bao gồm service catalog, templates, self-service API, guardrails, vận hành nền tảng và đo trải nghiệm nhà phát triển, nhưng nhấn mạnh rằng **không cần hoàn thành mọi cấu phần này trước ngày đầu tiên**.

## 1. Phân biệt “sẵn sàng bắt đầu” với “đã có platform hoàn chỉnh”

Một IDP thường phát triển qua nhiều vòng thử nghiệm với người dùng nội bộ. Nếu đưa ra danh sách hàng chục điều kiện kỹ thuật tuyệt đối, tổ chức sẽ dễ rơi vào hai thái cực:

- **Làm quá sớm và quá lớn:** mua hoặc triển khai portal, dựng catalog và workflow engine trước khi hiểu công việc nào khiến developer mất thời gian.
- **Trì hoãn vô thời hạn:** cho rằng phải có kiến trúc cloud chuẩn hóa toàn công ty, service catalog đầy đủ và đội SRE lớn mới được bắt đầu một workflow tự phục vụ.

Phương pháp thực tế là chia điều kiện thành ba mức:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Điều kiện khởi đầu tối thiểu** | Nếu thiếu, thử nghiệm dễ không có khách hàng, chủ sở hữu hoặc không thể vận hành an toàn. | Vấn đề cụ thể, nhóm dùng thử, người quyết định, owner thực thi, phạm vi quyền và cách đo kết quả. |
| **Năng lực cần xây cùng pilot** | Chưa nhất thiết tồn tại sẵn, nhưng phải có để thử nghiệm tạo kết quả sử dụng được. | API hoặc CLI đơn giản, template có kiểm thử, trạng thái workflow, kiểm quyền/quota, runbook hỗ trợ. |
| **Năng lực trưởng thành về sau** | Có giá trị khi phạm vi và số nhóm sử dụng tăng. | Catalog toàn tổ chức, nhiều golden paths, scorecards, chargeback chi tiết, marketplace, hỗ trợ đa cloud. |

**“Sẵn sàng” không phải chứng chỉ đạt một lần rồi thôi.** Nhiều giả định về nhu cầu, mức độ tin cậy và chi phí chỉ có thể được kiểm chứng khi đã có người dùng thực hiện tác vụ qua phiên bản nền tảng đầu tiên.

## 2. Có vấn đề developer đủ rõ, lặp lại và đáng giải quyết

Điều kiện đầu tiên là **có một hành trình thực tế gặp ma sát**, không phải chỉ có mong muốn “hiện đại hóa DevOps”.

Một số tín hiệu thường gặp:

1. Tạo service mới phải sao chép cấu hình từ nhiều repository, hỏi chuyên gia rồi chỉnh pipeline thủ công.
2. Cấp database hoặc namespace staging cần nhiều ticket dù đầu vào và điều kiện gần như giống nhau.
3. Không biết service thuộc nhóm nào, dashboard ở đâu, ai được phép deploy hoặc cần gọi ai khi lỗi.
4. Các nhóm có cấu hình logging, identity, backup và kiểm thử bảo mật không nhất quán.
5. Đội hạ tầng phải trả lời nhiều yêu cầu giống nhau, không còn thời gian cải tiến công cụ dùng chung.
6. Nhân sự mới mất nhiều ngày mới triển khai được dịch vụ đầu tiên dù nhiệm vụ nghiệp vụ khá đơn giản.

Những biểu hiện trên là **giả thuyết**, không phải bằng chứng rằng nhất định phải xây IDP. Cần quan sát quy trình, xác định nơi chờ và phân biệt nguyên nhân: thiếu quyền, tài liệu lỗi thời, quy trình phê duyệt, giới hạn hạ tầng hay cấu hình kỹ thuật.

### Tìm một hành trình thay vì tìm “một vấn đề DevOps”

| Mô tả mơ hồ | Mô tả có thể kiểm chứng |
| --- | --- |
| “Developer productivity thấp.” | “Tạo HTTP service và triển khai staging cần 7 bước thủ công qua 4 hệ thống.” |
| “Provisioning quá chậm.” | “Yêu cầu PostgreSQL staging gói chuẩn thường phải chờ phân công và phê duyệt dù không vượt quota.” |
| “Thiếu chuẩn.” | “Các service mới không có health check và owner được ghi nhận nhất quán.” |
| “Cần developer portal.” | “Khi có incident, người trực mất nhiều thời gian tìm owner, runbook và phiên bản đang chạy.” |

Phạm vi hẹp cho phép nhóm platform đặt **điểm bắt đầu, điều kiện hoàn tất và chỉ số**. Ví dụ: từ lúc một developer gửi yêu cầu hợp lệ đến khi API staging có endpoint khỏe và có dashboard, owner.

## 3. Biết ai là khách hàng nội bộ và họ cần tự chủ ở đâu

IDP là sản phẩm phục vụ người dùng nội bộ. Không có người dùng cụ thể, đội triển khai dễ tối ưu cho sở thích công nghệ của chính mình.

### Phân nhóm khách hàng

| Nhóm người dùng | Nhu cầu chủ yếu | Cách nghiên cứu |
| --- | --- | --- |
| **Developer mới vào công ty** | Khởi tạo, chạy thử, deploy và tìm tài liệu mà không cần hỏi quá nhiều người. | Quan sát onboarding và thời gian đến deployment đầu tiên. |
| **Developer trong nhóm sản phẩm ổn định** | Phát hành thường xuyên, thay đổi cấu hình, xem trạng thái và xử lý lỗi. | Phân tích workflow thực tế, log CI/CD và phỏng vấn. |
| **Tech lead / service owner** | Biết owner, dependency, tiêu chuẩn, quyền và chi phí resource. | Kiểm tra quy trình quản lý service và review vận hành. |
| **Platform / infrastructure engineer** | Giảm ticket lặp, chuẩn hóa cấp tài nguyên, có dữ liệu về lỗi. | Phân loại yêu cầu hỗ trợ và thời gian xử lý thủ công. |
| **SRE / security** | Đảm bảo độ tin cậy, quyền và chính sách khi tốc độ thay đổi tăng. | Xem sự cố, ngoại lệ policy, cảnh báo và bằng chứng audit. |

Nên có **ít nhất một nhóm dùng thử sẵn sàng tham gia**: mô tả vấn đề, dùng tính năng thực tế, phản hồi lỗi và chấp nhận một số thay đổi trong cách làm việc. “Lượng user tiềm năng” không thể thay thế cho việc có người cam kết thử nghiệm.

### Đừng chỉ hỏi “Bạn muốn tính năng nào?”

Người dùng có thể đề xuất ngay một portal hoặc một nút bấm. Hãy hỏi thêm:

- Lần gần nhất bạn thực hiện tác vụ này diễn ra thế nào?
- Bước nào phải nhờ người khác? Chờ bao lâu? Vì sao?
- Thông tin nào phải nhập lại hoặc tìm ở nhiều nơi?
- Khi thất bại, ai và hệ thống nào giúp bạn biết nguyên nhân?
- Thay đổi nào nếu được giải quyết sẽ tiết kiệm thời gian rõ nhất?

Quan sát một tác vụ thật thường tạo dữ liệu tốt hơn danh sách tính năng mong muốn.

## 4. Có sự bảo trợ và quyền ra quyết định, không chỉ một nhóm tình nguyện

Nền tảng dùng chung thường phải kết nối nhiều hệ thống và nhiều đội: Git, CI/CD, cloud, IAM, networking, observability, security và tài chính. Nếu không có **người bảo trợ (sponsor)** và cơ chế ra quyết định, mỗi tích hợp có thể bị trì hoãn vì không rõ ai có quyền thay đổi tiêu chuẩn.

Các điều kiện tổ chức tối thiểu:

- **Người bảo trợ rõ ràng:** có thể ưu tiên nguồn lực và tháo gỡ phụ thuộc liên nhóm; không nhất thiết là một lãnh đạo cấp cao trong mọi tổ chức.
- **Người chịu trách nhiệm sản phẩm:** quyết định mục tiêu người dùng, phạm vi pilot và thứ tự tính năng; không chỉ nhận backlog kỹ thuật.
- **Người chịu trách nhiệm kỹ thuật/vận hành:** đủ quyền xây, triển khai, giám sát và sửa capability được phát hành.
- **Cơ chế thống nhất chính sách:** ai định nghĩa quyền, quota, bảo mật dữ liệu, tiêu chuẩn runtime và các ngoại lệ?
- **Thỏa thuận với nhóm tiêu dùng:** ai tham gia pilot, đóng góp feedback và chịu trách nhiệm ứng dụng sau khi tài nguyên được cấp?

### Phân biệt sponsor, product owner và platform engineer

| Vai trò | Quyết định chính | Không nên mặc định |
| --- | --- | --- |
| **Sponsor** | Có nên đầu tư, ưu tiên đến đâu, giải quyết phụ thuộc giữa các bộ phận. | Trực tiếp thiết kế mọi API hoặc ticket. |
| **Platform product owner** | Hành trình nào ưu tiên, tiêu chí thành công, hướng hỗ trợ và adoption. | Một người chỉ quản lý lịch họp mà không hiểu người dùng. |
| **Platform technical owner** | Kiến trúc capability, interface, phiên bản, độ tin cậy kỹ thuật. | Tự quyết định quy tắc business hoặc security policy. |
| **Security / compliance authority** | Ràng buộc bắt buộc, ngoại lệ và bằng chứng kiểm soát. | Phê duyệt thủ công mọi tác vụ ngay cả khi đủ điều kiện chuẩn. |
| **Application service owner** | Nhu cầu và hành vi của service, dữ liệu, release, SLO ứng dụng. | Chuyển mọi trách nhiệm production sang platform team. |

Ở tổ chức nhỏ một người có thể giữ nhiều vai trò. Điều quan trọng là **các quyết định và trách nhiệm đã được phân biệt**, không phải phải thành lập một phòng ban mới.

## 5. Có mô hình trách nhiệm và hợp đồng hỗ trợ tối thiểu

IDP giảm phụ thuộc thao tác thủ công, nhưng không có nghĩa developer bị bỏ mặc khi backend lỗi. Trước khi cho người dùng tự tạo resource, phải rõ **ai sở hữu resource, ai sở hữu capability, ai xử lý lỗi và ai được phép thu hồi**.

Một phân chia tham khảo:

| Công việc | Application team | Platform team | Security / SRE / Infra |
| --- | --- | --- | --- |
| Chọn loại workload, tài nguyên và môi trường | Quyết định theo nhu cầu ứng dụng. | Công bố lựa chọn được hỗ trợ. | Tư vấn giới hạn và rủi ro. |
| Thiết kế API cấp resource | Nêu nhu cầu và thử nghiệm. | **Chịu trách nhiệm contract, workflow, vận hành.** | Định nghĩa policy và khả năng hạ tầng. |
| Schema database và dữ liệu nghiệp vụ | **Sở hữu nội dung và tính đúng.** | Cung cấp provisioning, migration tooling nếu hỗ trợ. | Hỗ trợ backup, security theo thỏa thuận. |
| Kiểm quyền cấp tài nguyên | Khai báo owner và mục đích chính xác. | Cưỡng chế quyền tại API/backend. | Định nghĩa kiểm soát, cấp danh tính theo thẩm quyền. |
| Lỗi workflow provisioning | Gửi request ID và triệu chứng. | **Điều tra, khôi phục hoặc hướng dẫn retry.** | Tham gia nếu do cloud/runtimes được sở hữu. |
| Lỗi logic nghiệp vụ production | **Điều tra và sửa.** | Hỗ trợ nếu có dấu hiệu tầng dùng chung. | Phối hợp theo mô hình on-call. |
| Decommission resource | Xác nhận phụ thuộc và yêu cầu dữ liệu. | Thực hiện xóa an toàn theo policy. | Đối chiếu quyền, backup và retention. |

Mỗi capability cần có **owner kỹ thuật, kênh hỗ trợ, thời gian phục vụ hoặc kỳ vọng phản hồi phù hợp và hướng xử lý sự cố**. Không bắt buộc ngay lập tức phải có ca trực 24/7 nếu pilot chỉ phục vụ staging trong giờ hành chính; nhưng người dùng phải biết giới hạn đó.

## 6. Có một nhóm có khả năng duy trì sản phẩm theo thời gian

Xây một script provisioning có thể là công việc hữu hạn; **vận hành một platform capability** là trách nhiệm dài hạn. Nhu cầu nâng cấp cloud provider, thay policy, kiểm thử template, phục hồi workflow và sửa tích hợp không biến mất sau khi ra mắt.

Tổ chức cần trả lời:

1. Ai có thời gian và quyền ưu tiên để xây, bảo trì, nhận feedback và xử lý incident của pilot?
2. Những công việc vận hành hiện tại nào phải giảm hoặc chuyển giao để tạo dung lượng cho sản phẩm?
3. Ai hiểu Git/CI/CD, IAM, IaC, runtime và telemetry đủ để xử lý hành trình đã chọn?
4. Ai có khả năng thiết kế **giao diện dễ dùng và hợp đồng ổn định**, không chỉ hạ tầng chạy được?
5. Khi người xây ban đầu chuyển đội, tài liệu, test và quyền vận hành có đủ cho người kế tiếp không?

**Không nhất thiết cần đội platform lớn.** Một nhóm nhỏ có quyền sở hữu rõ và một scope hợp lý thường tốt hơn một đội lớn nhưng chỉ nhận ticket. Tuy nhiên, một người duy nhất duy trì toàn bộ provisioning quan trọng mà không có dự phòng kiến thức hay quy trình hỗ trợ là rủi ro cần ghi nhận.

### Platform Engineering là năng lực sản phẩm, không chỉ năng lực hạ tầng

Những kỹ năng hữu ích có thể bao gồm:

- **Product discovery:** phỏng vấn, quan sát hành trình, ưu tiên theo tác động, làm tài liệu.
- **Software engineering:** API contract, versioning, error handling, testing, workflow design.
- **Cloud/IaC/CI-CD:** cấp tài nguyên, deployment, permission và tích hợp hệ thống nguồn.
- **Security/reliability:** threat modeling phù hợp, audit, incident, observability, retries.
- **Developer experience:** CLI/UI, thông báo lỗi, hướng dẫn thực hành và feedback loop.

Không cần một người giỏi mọi thứ, nhưng **nhóm triển khai phải tiếp cận được những năng lực này** qua phối hợp và cam kết hỗ trợ.

## 7. Có tiêu chuẩn kỹ thuật chung đủ ổn định cho hành trình đầu tiên

Self-service hoạt động tốt khi yêu cầu có thể được phân thành **mẫu phổ biến, tham số hợp lệ và ngoại lệ**. Nếu mọi service cần cách tạo, quyền, pipeline và runtime hoàn toàn khác nhau, một golden path duy nhất sẽ trở nên phức tạp và khó sử dụng.

Các nội dung nên có cho **một loại workload đầu tiên**:

| Tiêu chuẩn | Câu hỏi tối thiểu |
| --- | --- |
| **Service identity** | Đặt tên và định danh service thế nào? Team owner lưu ở đâu? |
| **Source control** | Repository được tạo ở đâu, ai có quyền quản lý, branch protection áp dụng ra sao? |
| **Build & artifact** | Build/test theo kiểu nào, output được lưu và truy vết bằng version/digest ra sao? |
| **Runtime** | Loại workload nào được hỗ trợ, cách triển khai, health check và quota? |
| **Identity & secrets** | Workload nhận danh tính thế nào, quyền tối thiểu và secret reference ở đâu? |
| **Resource plans** | Database/queue/bucket nào được phép, size và giới hạn ra sao? |
| **Observability** | Mặc định logging, metrics, traces, dashboard và alert gì? |
| **Support & lifecycle** | Khi tạo lỗi hoặc ngừng dịch vụ, đường xử lý và thu hồi là gì? |

Không cần mọi team thống nhất một ngôn ngữ lập trình hoặc một framework. Có thể bắt đầu với **một golden path hẹp**, chẳng hạn HTTP API theo một runtime được dùng rộng rãi, và cung cấp cơ chế ngoại lệ hợp lý.

### Tiêu chuẩn hóa khác cưỡng ép đồng nhất

Một platform có thể cung cấp template HTTP, worker và batch riêng; dùng chung IAM, CI blocks, telemetry và deployment contract. Tổ chức nên chuẩn hóa **những quyết định lặp lại mà người dùng không muốn tự giải quyết**, đồng thời giữ tự chủ đối với business logic, domain data và nhu cầu workload đặc biệt.

Nếu team phải lách policy bằng cấu hình riêng để hoàn tất công việc hợp lệ, đó là tín hiệu golden path thiếu khả năng hoặc phạm vi thiết kế chưa phù hợp.

## 8. Có điểm tựa kỹ thuật đủ để cấp tài nguyên và triển khai an toàn

Không có một bộ công cụ bắt buộc cho mọi IDP. Tuy nhiên, hành trình tự phục vụ phải có **đường thực thi đáng tin**, gắn với hệ thống nguồn đang tồn tại.

| Năng lực nền | Có thể được hiện thực bằng | Điều phải kiểm chứng |
| --- | --- | --- |
| **Lưu mã và cấu hình** | Git hosting, repository templates, GitOps nếu phù hợp. | Quyền tạo/sửa, audit, version và tránh trùng tên. |
| **Build/test/release** | CI/CD hoặc dịch vụ build tương đương. | Artifact truy vết được, lỗi rõ, kết quả test và đường rollback thích hợp. |
| **Provisioning** | Terraform/OpenTofu, Pulumi, cloud API, operator hoặc dịch vụ quản lý. | Tạo/cập nhật/xóa lặp lại được, trạng thái và kiểm soát drift. |
| **Danh tính và quyền** | Identity provider, IAM, workload identity, policy engine. | Least privilege, phân quyền theo team/môi trường, audit. |
| **Secrets** | Secrets manager, external secrets hoặc hệ thống được quản lý tương đương. | Không phát lộ secret; rotation và quyền truy cập phù hợp. |
| **Runtime** | PaaS, Kubernetes, VMs, serverless hoặc hệ thống khác. | Khả năng triển khai, health/status, giới hạn tài nguyên và logs. |
| **Observability** | Logs/metrics/traces, alerting và runbook. | Truy vết lỗi cả platform workflow lẫn service tiêu dùng. |
| **API/workflow** | Một API đơn giản, job queue, CI pipeline, workflow engine hoặc reconciliation controller. | Request ID, status, idempotency, xử lý lỗi và khả năng phục hồi. |

**Không bắt buộc có Kubernetes, service mesh, microservices hoặc portal riêng.** Nếu một công ty dùng PaaS và GitHub Actions, một self-service API với template và policy cũng có thể đáp ứng pilot.

### Những giới hạn kỹ thuật có thể chặn pilot

- Không có cách cấp quyền máy thực thi hẹp hơn quyền administrator toàn cloud.
- Tài nguyên không thể truy xuất trạng thái, không có cơ chế kiểm tra xem đã tạo thành công hay chưa.
- Không có nơi quản lý secrets an toàn nhưng yêu cầu provisioning phải tạo credential.
- Không biết nguồn nào giữ thông tin owner và môi trường được phép.
- Không thể phân biệt request đã nhận với resource sẵn sàng.

Khi gặp giới hạn, nên **giảm phạm vi pilot hoặc xây cơ sở an toàn cần thiết trước**, không “giải quyết” bằng cách hard-code mật khẩu hoặc cấp quyền cloud quá rộng.

## 9. Có danh tính, ownership và metadata tối thiểu

Service catalog hoàn chỉnh chưa phải điều kiện đầu vào, nhưng một workflow không nên tạo resource mà không biết **ai yêu cầu**, **ai sở hữu** và **tài nguyên thuộc môi trường nào**.

Tối thiểu cần định nghĩa:

- **Actor:** người hoặc service account khởi tạo yêu cầu.
- **Owner team:** nhóm chịu trách nhiệm dài hạn với service hoặc resource.
- **Service identity:** định danh logic ổn định để liên kết repository, deployment và dependency.
- **Environment:** staging, production hoặc bối cảnh logic khác có policy cụ thể.
- **Resource identity:** ID từ provider/IaC và liên kết với owner, môi trường, plan.
- **Workflow run ID:** nối input, quyết định policy, trạng thái, người phê duyệt và kết quả.

### Nguồn dữ liệu phải rõ

| Thuộc tính | Nguồn có thể dùng | Câu hỏi chất lượng |
| --- | --- | --- |
| Thành viên team và danh tính | Identity provider hoặc hệ thống quản lý nhóm. | Dữ liệu còn hiệu lực và có người cập nhật không? |
| Service owner | File metadata trong repository, catalog hoặc registry nội bộ. | Khi đổi team, ai sửa và ai phê duyệt? |
| Repository / artifact | Git và registry build. | Có định danh revision và traceability không? |
| Resource hiện có | Cloud API, IaC state hoặc resource inventory. | Có phát hiện được resource tạo ngoài IDP không? |
| Deployment và health | CI/CD, runtime, monitoring. | Dữ liệu observed có timestamp và có thể lỗi thời không? |

**Catalog** có thể tổng hợp các liên kết này và hỗ trợ khám phá, nhưng **không nhất thiết là nguồn sự thật của mọi thuộc tính**. Điều kiện chuẩn bị là xác định nguồn nào đáng tin cho mỗi trường quan trọng và cách phát hiện metadata sai, không phải nhập thủ công toàn bộ dịch vụ đang tồn tại trước khi bắt đầu.

## 10. Chính sách bảo vệ phải rõ trước khi có quyền tự phục vụ

Tự phục vụ có thể giúp loại bỏ phê duyệt thủ công lặp lại **nếu những kiểm soát có thể chuyển thành quy tắc rõ ràng và được cưỡng chế tự động**. Nhưng self-service không đồng nghĩa ai cũng được tạo bất kỳ tài nguyên nào.

Các câu hỏi nền tảng:

1. **Ai được tạo gì?** Role/team, môi trường, loại tài nguyên và phạm vi project.
2. **Quy mô tối đa?** Quota, size, ngân sách, region, thời hạn resource.
3. **Dữ liệu nào được xử lý?** Phân loại dữ liệu, encryption, backup, retention và điều kiện chuyển dữ liệu giữa môi trường.
4. **Ai được thay đổi/xóa?** Hạn chế với production, quyền thu hồi, tác động resource dùng chung.
5. **Ngoại lệ đi đâu?** Người phê duyệt, thời hạn, thông tin phải cung cấp và audit.
6. **Điểm cưỡng chế nào có thẩm quyền?** API, IAM, policy as code, CI/CD, cloud hoặc runtime admission.

### Phân tầng theo rủi ro

| Yêu cầu | Có thể tự phục vụ khi đủ điều kiện | Cần lưu ý ngoại lệ |
| --- | --- | --- |
| Database staging gói nhỏ | Team hợp lệ, quota còn, mạng/backup đúng plan. | Vượt quota hoặc dữ liệu nhạy cảm. |
| Tạo HTTP service thử nghiệm | Template, owner, quyền repository và image policy hợp lệ. | Workload cần quyền đặc biệt. |
| Tạo môi trường preview | TTL, giới hạn chi phí, isolation và không dùng dữ liệu nhạy cảm ngoài chính sách. | Network đặc biệt hoặc dữ liệu thực. |
| Database production quan trọng | Có thể tự phục vụ các bước đạt policy. | Phê duyệt theo rủi ro, kiểm soát retention/backup và thay đổi phá hủy. |
| Xóa resource | Kiểm tra ownership, consumer, backup và retention. | Xóa dữ liệu không thể khôi phục hoặc resource dùng chung. |

Một bảng policy có thể được thiết kế thành **đường chuẩn được tự chấp nhận** và **đường ngoại lệ có người quyết định**. Không bắt buộc mọi production request đều phải được phê duyệt thủ công, cũng không nên miễn kiểm soát vì hành động có vẻ đơn giản.

### Chỉ ẩn nút trên portal là chưa đủ

Nếu UI không cho chọn production nhưng service account phía sau vẫn có quyền tạo database production không hạn chế, guardrail không hiệu lực. Các ràng buộc quan trọng phải được thực thi tại lớp **API và hệ thống có quyền thực tế**, có log bằng chứng, và các đường truy cập khác cũng phải tuân theo tiêu chuẩn tương ứng.

## 11. Chuẩn bị mô hình tài chính và năng lực vận hành bền vững

Chi phí của IDP không chỉ là tiền máy chủ, license hay thời gian viết tính năng. Cần tính cả:

- **Development:** khảo sát, thiết kế API, template, workflow, tích hợp, test.
- **Operations:** monitoring, incident response, backup, cập nhật phụ thuộc, bảo trì CI/IaC.
- **Security & compliance:** review, xử lý ngoại lệ, quản lý quyền, bằng chứng kiểm toán.
- **Support & onboarding:** tài liệu, office hours, hỗ trợ người dùng mới, hướng dẫn migration.
- **Evolution:** nâng cấp runtime, template, backend APIs, deprecation và mở rộng capability.
- **Infrastructure consumption:** tài nguyên tạo theo yêu cầu, môi trường tạm, logs và data retention.

### Phải có người trả lời “ai chi trả?”

| Vấn đề | Quyết định tối thiểu |
| --- | --- |
| Đội platform được tài trợ thế nào? | Có dung lượng ổn định sau pilot hay chỉ có dự án ngắn hạn? |
| Resource tiêu dùng tính cho ai? | Team/service owner, cost center hoặc ngân sách chia sẻ được xác định? |
| Chi phí vượt ngưỡng xử lý ra sao? | Quota, cảnh báo, quy trình ngoại lệ và đường giải quyết. |
| Môi trường không còn dùng có được dọn? | TTL, owner, điều kiện giữ dữ liệu và quy trình thu hồi. |
| Có nên tự xây một phần lớn hệ thống? | So sánh chi phí xây, tích hợp, bảo trì và lock-in với công cụ hiện có. |

**Đừng xây một IDP chỉ bằng ngân sách ra mắt mà không có nguồn lực vận hành.** Một workflow từng hoạt động tốt nhưng không ai cập nhật sau khi API cloud thay đổi sẽ trở thành nút thắt mới.

### Tư duy giá trị, không chỉ ROI trên giấy

Một ước lượng sơ bộ có thể xem:

\[
\text{Thời gian xử lý tiết kiệm được}
\approx \text{số yêu cầu phù hợp}
\times \text{giờ công thủ công giảm trên mỗi yêu cầu}
\]

Nhưng **giờ chờ không đồng nghĩa giờ công nhân sự được giải phóng**. Nếu developer chờ sáu giờ mà trong lúc đó làm công việc khác, không thể nhân cả sáu giờ với đơn giá nhân công rồi tuyên bố tiết kiệm chi phí. Tác động có thể nằm ở lead time, khả năng lên kế hoạch, số lần ngắt quãng, độ tin cậy và thời gian đưa tính năng ra thị trường. Cần đo các loại lợi ích này tách biệt.

## 12. Có baseline và một cách đo trải nghiệm phát triển

Nền tảng là sản phẩm phục vụ developer, nên cần biết trước **điều gì được xem là cải thiện**. Không nhất thiết phải thiết lập hệ thống analytics phức tạp trước pilot; bảng ghi nhận yêu cầu, phỏng vấn và log CI có thể đủ cho giai đoạn đầu.

| Góc đo | Chỉ số gợi ý | Điều phải thống nhất |
| --- | --- | --- |
| **Tốc độ hành trình** | Time to first successful deployment; provisioning lead time. | Mốc bắt đầu, điều kiện hoàn tất và giờ lịch/giờ làm việc. |
| **Phối hợp** | Queue time, số handoff, số vòng yêu cầu bổ sung dữ liệu. | Chỉ đếm bàn giao giữa người/nhóm có ý nghĩa. |
| **Tự phục vụ** | Tỷ lệ yêu cầu chuẩn hoàn thành không cần thao tác thủ công ngoài quy trình đã định nghĩa. | Mẫu số gồm thành công, thất bại và bỏ dở theo định nghĩa. |
| **Độ tin cậy** | Success/failure/stuck rate của workflow; API availability. | Phân biệt bị policy từ chối đúng quy tắc với lỗi hệ thống. |
| **Chất lượng đầu ra** | Owner coverage, policy compliance, trạng thái deployment và tài nguyên mồ côi. | Không đánh đổi an toàn để tăng tốc. |
| **Trải nghiệm chủ quan** | Khảo sát ease-of-use, số lần cần nhờ hỗ trợ, quan sát người dùng mới. | Phân nhóm theo loại người dùng và workload. |
| **Adoption** | Số team và tỷ lệ tác vụ mục tiêu đi qua đường được hỗ trợ. | Adoption cao không tự chứng minh hiệu quả hoặc hài lòng. |

### Định nghĩa “xong” trước khi đo

Đối với “tạo HTTP service mới”, phải rõ:

- **Bắt đầu:** lúc developer mở tài liệu hay khi gửi yêu cầu hợp lệ?
- **Kết thúc:** repository đã tạo, pipeline xanh, hay API staging thực sự chạy khỏe và có logging?
- **Phân nhóm:** service mới so với service đã tồn tại; staging so với production; workload thông thường so với ngoại lệ.

Nếu mỗi lần đo dùng một định nghĩa khác, số liệu trước/sau sẽ không đáng tin.

**Không dùng số lượt đăng nhập portal làm chỉ số duy nhất.** Một người dùng có thể không bao giờ mở portal nhưng vẫn sử dụng self-service API rất hiệu quả. Ngược lại, portal được truy cập nhiều có thể vì tài liệu khó tìm hoặc workflow thường gặp lỗi.

## 13. Có cơ chế tiếp nhận phản hồi và điều chỉnh sản phẩm

Điều kiện quan trọng không kém mã nguồn là **khả năng học từ người dùng**. IDP thường thất bại khi nhóm platform xây hàng loạt capability theo kế hoạch cố định, chỉ hỏi ý kiến developer sau khi hoàn tất.

Một vòng phản hồi đơn giản:

~~~mermaid
flowchart LR
    OBS["Quan sát hành trình developer"]
    HYP["Đặt giả thuyết ma sát cần giảm"]
    PILOT["Thiết kế capability nhỏ"]
    USE["Nhóm pilot sử dụng thực"]
    MEASURE["Đo task completion, lead time, lỗi, DX"]
    FIX["Cải tiến hoặc thay đổi phạm vi"]
    OBS --> HYP --> PILOT --> USE --> MEASURE --> FIX --> OBS
~~~

Để vòng này vận hành cần:

1. Kênh tiếp nhận yêu cầu và lỗi có người phản hồi, không chỉ một backlog bỏ trống.
2. Người trong platform team có quyền ưu tiên sửa friction thay vì chỉ hoàn thành roadmap định trước.
3. Một nhóm người dùng chịu tham gia thử nghiệm và mô tả kết quả thật.
4. Cơ chế phân loại feedback: bug, thiếu tài liệu, workflow chưa phù hợp, ngoại lệ hợp lệ, tính năng mới.
5. Thói quen thông báo thay đổi, phiên bản và hướng nâng cấp cho các service đã sử dụng template cũ.

Không nên tối ưu sản phẩm bằng cách thêm mọi yêu cầu ngoại lệ vào một API chung. Khi có nhu cầu ngoài golden path, phải xem nó là **một nhóm nhu cầu đủ phổ biến để chuẩn hóa** hay chỉ cần extension point hoặc đường hỗ trợ riêng.

## 14. Từ điều kiện tổ chức đến kiến trúc tự phục vụ tối thiểu

Khi đã có mục tiêu, người dùng, owner, chính sách và năng lực vận hành, nhóm mới chọn cách hiện thực. Một kiến trúc tối thiểu cho pilot có thể như sau:

~~~mermaid
flowchart TB
    DEV["Pilot developer team"]
    ACCESS["CLI / Portal form / Git declarative"]
    API["Self-service capability contract"]
    ID["Identity + authorization + quota"]
    WF["Workflow / job execution + status"]
    GIT["Git + template + CI-CD"]
    IAC["IaC / Cloud / managed service"]
    OBS["Logs, metrics, audit, status"]
    CAT["Catalog / resource owner metadata"]
    SUPPORT["Platform owner + support runbook"]

    DEV --> ACCESS --> API
    API <--> ID
    API --> WF
    WF --> GIT
    WF --> IAC
    WF --> OBS
    WF --> CAT
    SUPPORT -. "vận hành, điều tra và cập nhật" .-> WF
    SUPPORT -. "hướng dẫn" .-> DEV
~~~

Đây là **lược đồ trách nhiệm**; một vài thành phần có thể là cùng một dịch vụ hoặc pipeline. Đặc biệt, **portal không phải điều kiện bắt buộc**. Một API hoặc CI workflow có contract tốt có thể cung cấp pilot tự phục vụ nếu đủ kiểm soát và trạng thái.

### Ví dụ contract cho hành trình đầu tiên

Giả sử chọn capability tạo HTTP service và cấp PostgreSQL staging. Khai báo dưới đây **chỉ minh họa**, không phải định dạng chuẩn của một sản phẩm IDP:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: orders-api
spec:
  owner: team-checkout
  environment: staging
  template:
    name: http-service
    version: "1"
  resources:
    database:
      engine: postgresql
      plan: small
  observability: standard
~~~

Backend phải biết:

- **Ai gửi yêu cầu** và actor đó có quyền tạo service, database trong staging không?
- **Team owner** có tồn tại và được liên kết với service/resource không?
- **Template/plan** có còn được hỗ trợ và hợp lệ với environment không?
- **Quota, network, IAM, secrets, backup** có đạt chính sách đã thống nhất không?
- **Thứ tự và trạng thái**: đã tạo repo, đang cấp database, đã deploy, deployment healthy?
- **Khi lỗi**: đã tạo một phần tài nguyên nào, có retry an toàn không, ai hỗ trợ?
- **Kết quả**: repository, resource ID, dashboard, endpoint và vị trí catalog được cung cấp thế nào?

### Trạng thái phải phản ánh thực tế

Một API bất đồng bộ có thể trả:

~~~json
{
  "requestId": "req-pilot-021",
  "status": "accepted",
  "statusUrl": "https://platform.example.org/requests/req-pilot-021"
}
~~~

**Accepted chưa phải ready.** Platform cần theo dõi đến khi service hoặc tài nguyên đạt điều kiện hoàn tất. Các URL ví dụ sử dụng example.org, không đại diện hệ thống có thật.

## 15. Readiness scorecard: tự đánh giá trước pilot

Một scorecard giúp tổ chức có cuộc thảo luận thực tế, tránh bỏ sót những ràng buộc phi kỹ thuật. Đây là **công cụ tự đánh giá gợi ý**, không phải chuẩn chứng nhận hay ngưỡng áp dụng phổ quát.

Cho mỗi tiêu chí:

- **0 — Chưa rõ:** chưa có owner, quyết định hoặc bằng chứng.
- **1 — Đang hình thành:** có hướng tiếp cận, nhưng cần làm rõ hoặc kiểm chứng trong pilot.
- **2 — Đủ để thử nghiệm:** có quyết định, bằng chứng và người chịu trách nhiệm trong phạm vi pilot.

| Nhóm tiêu chí | Dấu hiệu đạt mức 2 trong pilot |
| --- | --- |
| **Vấn đề người dùng** | Một hành trình có ma sát cụ thể, được quan sát; có baseline sơ bộ. |
| **Người dùng thử** | Có team cam kết dùng workflow và phản hồi. |
| **Sponsorship/product ownership** | Có người phê duyệt phạm vi và ưu tiên, owner sản phẩm/capability. |
| **Năng lực thực thi** | Có người xây, duy trì và hỗ trợ quy trình trong phạm vi cam kết. |
| **Tiêu chuẩn chung** | Có một workload/resource plan được chuẩn hóa và điều kiện hoàn tất. |
| **Danh tính/guardrails** | Có cách xác thực, kiểm quyền, quota/policy, audit và ngoại lệ. |
| **Nguồn dữ liệu/ownership** | Xác định service, team, environment, resource IDs và source of truth tối thiểu. |
| **Đường kỹ thuật** | Có CI/IaC/cloud/runtime và cách truy vết trạng thái đủ cho pilot. |
| **Độ tin cậy/hỗ trợ** | Có xử lý lỗi, retry/idempotency phù hợp, runbook và owner hỗ trợ. |
| **Đo lường/feedback** | Có tiêu chí thành công, công cụ ghi nhận và kênh phản hồi. |
| **Ngân sách/vòng đời** | Có thời gian/chi phí duy trì, giới hạn resource và kế hoạch thu hồi. |

Tổng tối đa của bảng là **22 điểm**. Có thể dùng điểm để xác định vùng thiếu và ưu tiên hành động, nhưng **không nên quyết định chỉ dựa trên tổng**. Một tổ chức đạt 19 điểm nhưng **không có kiểm soát quyền cho API cấp production** chưa thể coi là an toàn; một tổ chức được 14 điểm nhưng đã có owner, guardrails và scope staging hẹp có thể thử nghiệm thành công.

### Những điều kiện không nên đánh đổi

Để **bắt đầu một pilot có khả năng thay đổi tài nguyên thật**, tối thiểu phải có:

1. **Một nhu cầu người dùng xác định và một team dùng thử.**
2. **Người chịu trách nhiệm quyết định sản phẩm và kỹ thuật.**
3. **Phạm vi tài nguyên/môi trường và điều kiện thành công được công bố.**
4. **Danh tính, quyền và guardrails đủ cho phạm vi đó.**
5. **Cách theo dõi trạng thái, xử lý lỗi và liên hệ hỗ trợ.**
6. **Giới hạn tài nguyên, chi phí, bảo mật và phương án thu hồi phù hợp.**

Thiếu các điều kiện này, có thể làm **prototype trên môi trường mô phỏng hoặc không có quyền thực thi**, nhưng không nên mở self-service tạo tài nguyên nhạy cảm cho nhiều team rồi mới bổ sung kiểm soát.

## 16. Chọn MVP: một hành trình hoàn chỉnh hơn nhiều tính năng nửa vời

**MVP (minimum viable product)** của IDP không phải một portal có nhiều nút nhưng chưa có backend. MVP tốt là **một hành trình nhỏ mà developer có thể hoàn tất thật**, có guardrails, trạng thái và đường hỗ trợ.

### Ba ứng viên thường gặp

| Hành trình MVP | Phù hợp khi | Đầu ra tối thiểu | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| **Create HTTP service** | Tổ chức tạo service nhiều, pipeline và metadata phân tán. | Repo, template, pipeline, owner, triển khai staging và liên kết quan sát. | Template quá rộng, CI thiếu quyền và không có nâng cấp. |
| **Provision PostgreSQL staging** | Ticket cấp database lặp lại, plan tương đối đồng nhất. | Database ready, owner, secret reference, quota, backup, audit và cách thu hồi. | Quyền cấp tài nguyên rộng, dữ liệu nhạy cảm, resource mồ côi. |
| **Find service owner / runtime info** | Sự cố thường chờ tìm chủ dịch vụ, repo và dashboard. | Catalog tối thiểu có owner, môi trường, repo, dashboard, nguồn cập nhật. | Metadata lỗi thời hoặc thiếu nguồn đồng bộ. |

Nếu nguồn lực ít, hãy chọn **một** hành trình có tần suất và giá trị rõ, không triển khai tất cả đồng thời. Tiêu chí chọn gồm: tác động tới người dùng, khả năng chuẩn hóa, mức rủi ro, phụ thuộc và chi phí bảo trì.

### Định nghĩa kết quả trước khi viết UI

Ví dụ “Create HTTP service” chỉ được coi là hoàn tất khi:

1. Repository và service metadata được tạo, có owner.
2. CI chạy được và cho biết lỗi/đầu ra rõ.
3. Service được triển khai staging và đạt điều kiện health đã định nghĩa.
4. Logging và dashboard cơ bản có thể truy cập theo quyền.
5. Yêu cầu và kết quả được liên kết bằng request ID, không có resource mồ côi rõ ràng.

Nếu scope quá rộng, có thể hạ mục tiêu xuống “create repository from template” nhưng **phải gọi đúng tên kết quả**, không truyền thông là đã tự tạo dịch vụ production-ready.

## 17. Lộ trình thí điểm theo cổng kiểm chứng

Thay vì hứa hẹn hoàn thành toàn bộ IDP trong một số ngày cố định, nên dùng các **cổng kết quả (exit criteria)**. Các hoạt động có thể thực hiện song song tùy tổ chức.

~~~mermaid
flowchart LR
    A["Khám phá: vấn đề và baseline"]
    B["Thiết kế: owner, contract, guardrails"]
    C["Xây thử: capability + backend workflow"]
    D["Pilot: team thật sử dụng và ghi lỗi"]
    E["Đánh giá: outcome, compliance, support cost"]
    F{"Có đủ bằng chứng để mở rộng?"}
    G["Chuẩn hóa + mở rộng có kiểm soát"]
    H["Điều chỉnh scope hoặc dừng đầu tư"]
    A --> B --> C --> D --> E --> F
    F -->|"Có"| G
    F -->|"Chưa"| H
    H -. "học lại nhu cầu" .-> A
~~~

### Cổng A — Đã hiểu vấn đề?

Có một hành trình cụ thể, người dùng thực, các điểm bàn giao, cách đo baseline và một giả thuyết cải thiện. Ví dụ “giảm thời gian chờ cấp PostgreSQL staging cho yêu cầu đạt plan/policy chuẩn mà vẫn giữ audit”.

### Cổng B — Có thể làm an toàn?

Xác định owner, danh tính, quyền cấp tài nguyên, quota, network, backup, policy, giới hạn scope và ai phê duyệt ngoại lệ. Nếu chưa đủ, không mở cho production hoặc resource nhạy cảm.

### Cổng C — Capability có thể phục hồi lỗi?

Thử các kịch bản: input sai, policy reject, cloud timeout, request gửi lại, resource đã tạo nhưng workflow thất bại sau đó, hủy hoặc thu hồi. Người dùng phải thấy trạng thái và bước xử lý tiếp theo.

### Cổng D — Người dùng thực hoàn tất tác vụ?

Nhóm pilot thao tác **không cần đội platform dẫn từng bước**. Quan sát trải nghiệm onboarding, số lần hỏi hỗ trợ và khả năng tự giải quyết lỗi bình thường.

### Cổng E — Có đáng mở rộng?

So sánh baseline với dữ liệu pilot: lead time, self-service completion, failure rate, guardrail compliance, feedback và chi phí hỗ trợ. Chỉ mở rộng khi có bằng chứng phù hợp; nếu không, tinh chỉnh hợp đồng hoặc chọn lại vấn đề.

## 18. Ví dụ tình huống: tổ chức sáu nhóm backend

Một doanh nghiệp giả định có **sáu team backend**, Git hosting và CI/CD khá ổn định, ứng dụng chạy Kubernetes, provisioning database hiện do hai kỹ sư hạ tầng thực hiện bằng IaC theo ticket. Trong mỗi yêu cầu staging, người dùng thường phải khai báo tên database, team owner, plan và môi trường; các thông tin này đôi khi bị hỏi lại.

### Đánh giá hiện trạng

| Điều kiện | Hiện trạng giả định | Hành động |
| --- | --- | --- |
| Vấn đề cụ thể | Ticket PostgreSQL staging lặp lại; thời gian chờ đáng kể. | Đo lead time và lý do chờ của mẫu yêu cầu tương đương. |
| Người dùng thử | Team-checkout sẵn sàng dùng API mới. | Chọn một use case và một owner trong team. |
| Product/capability owner | Có platform engineers nhưng chưa có người quyết định ưu tiên. | Chỉ định owner sản phẩm và người vận hành capability. |
| Tiêu chuẩn | Có hai plan database phổ biến. | Chọn một plan có quota, backup, policy rõ làm scope đầu. |
| IAM/guardrails | Script IaC có quyền rộng, chưa tách theo môi trường. | Thu hẹp quyền thực thi; đặt authorization và quota trước khi mở API. |
| Metadata | Ticket có tên team nhưng không có resource owner liên kết tự động. | Định nghĩa teamId/resourceId và quy tắc lưu metadata. |
| Trạng thái | IaC có log, developer không xem được khi chạy. | Thêm request ID, status và thông điệp lỗi. |
| Vận hành | Hai chuyên gia đều xử lý trực tiếp qua chat. | Viết runbook, support contract và kiến thức retry. |

**Kết luận hợp lý:** tổ chức có thể bắt đầu pilot **PostgreSQL staging gói chuẩn**, nhưng cần giải quyết vấn đề **quyền rộng, ownership và trạng thái** trước khi cung cấp khả năng tự phục vụ có tác động hạ tầng thật. Chưa cần dựng marketplace, portal hoàn chỉnh hoặc đa cloud.

### Hành trình đề xuất

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant IAM as Identity / Policy
    participant WF as Workflow
    participant Cloud as IaC / Database provider
    participant Meta as Resource inventory / Catalog

    Dev->>API: Yêu cầu PostgreSQL staging small
    API->>IAM: Xác thực user, team, quota và policy
    alt Bị từ chối
      IAM-->>API: Lý do và cách khắc phục
      API-->>Dev: Error / ngoại lệ
    else Hợp lệ
      IAM-->>API: Cho phép
      API->>WF: Khởi tạo request ID
      API-->>Dev: Accepted + status link
      WF->>Cloud: Cấp resource và quyền
      Cloud-->>WF: Provider ID + trạng thái
      WF->>Meta: Ghi owner, plan, environment
      WF-->>API: Ready hoặc failed
      Dev->>API: Xem kết quả
      API-->>Dev: Trạng thái, resource ID, secret reference
    end
~~~

Trong ví dụ này, developer không được nhận mật khẩu database dạng rõ trong lịch sử API. Workflow cần xử lý retry và idempotency để khi timeout không tạo hai database. Dữ liệu demo không phải kết quả của một hệ thống có thật.

## 19. Khi nào chưa nên đầu tư xây IDP quy mô lớn?

Không phải tổ chức nào cũng cần một nền tảng tùy biến lớn. Những trường hợp nên cân nhắc giải pháp nhẹ hơn:

1. **Ít dịch vụ, ít team, nhu cầu gần như đồng nhất:** một repository template, CI/CD chuẩn và tài liệu đủ dùng có thể mang lại lợi ích cao với chi phí thấp.
2. **Vấn đề chủ yếu là thiếu owner hoặc quy trình:** xây portal mới không giải quyết được việc không ai có trách nhiệm cập nhật metadata hoặc duyệt quyền.
3. **Hạ tầng đã có self-service tốt từ nhà cung cấp:** có thể bổ sung hướng dẫn, policy và catalog mỏng thay vì viết lại toàn bộ chức năng.
4. **Chưa có ai nhận vận hành sản phẩm:** một hệ thống không có owner sẽ biến từ công cụ hỗ trợ thành điểm lỗi chung.
5. **Yêu cầu chưa được hiểu và không có người thử:** quá dễ tối ưu theo công nghệ mà không tạo kết quả.
6. **Không thể giới hạn quyền/cấp tài nguyên an toàn:** ưu tiên IAM, policy và inventory tối thiểu trước khi mở rộng quyền tự phục vụ.

Để tránh “xây bằng mọi giá”, tổ chức nên so sánh ít nhất ba phương án: **cải thiện quy trình hiện có**, **tận dụng dịch vụ/công cụ tự phục vụ sẵn có** và **xây capability IDP riêng**. Chi phí dài hạn, quyền kiểm soát, độ phức tạp và giá trị đối với người dùng quan trọng hơn việc chọn phương án có kiến trúc ấn tượng nhất.

## 20. Các sai lầm điển hình trước khi bắt đầu

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chọn portal trước khi chọn bài toán. | Có giao diện nhưng công việc vẫn phải qua ticket. | Bắt đầu bằng một hành trình có đầu ra đo được. |
| Xây toàn bộ platform trong một đợt. | Quá nhiều tích hợp, khó kiểm chứng giá trị. | Pilot một capability và mở rộng dựa trên bằng chứng. |
| Tuyên bố “có API là self-service”. | API thiếu quyền, status và support; developer vẫn phải hỏi chuyên gia. | Thiết kế contract, guardrails, idempotency và lifecycle. |
| Không có người quản lý sản phẩm. | Backlog chỉ gồm sở thích kỹ thuật hoặc yêu cầu lớn nhất từ một nhóm. | Có owner ưu tiên theo feedback và outcome. |
| Platform team chỉ nhận ticket. | Nút thắt chuyển từ đội hạ tầng sang đội platform. | Tự động hóa yêu cầu chuẩn và hỗ trợ ngoại lệ rõ ràng. |
| Không có ownership resource. | Không biết ai chịu chi phí hoặc có quyền xóa. | Bắt buộc owner, team, environment và audit từ khi tạo. |
| Copy template nhưng không quản lý version. | Cấu hình cũ và lỗi bảo mật lan rộng, khó nâng cấp. | Kiểm thử, version, deprecation và migration plan. |
| Cưỡng chế quy tắc nghiệp vụ trong core platform. | Đội ứng dụng phụ thuộc platform để thay đổi domain. | Giữ business logic ở application/domain; platform cung cấp primitives. |
| Chỉ kiểm policy trong portal. | API/cloud có thể bị gọi vượt giới hạn. | Cưỡng chế quyền ở backend/IAM/CI/IaC tương ứng. |
| Chưa có runbook và trạng thái workflow. | Khi lỗi, developer lại nhắn tin hỏi và retry mù quáng. | Expose trạng thái từng bước, lỗi cụ thể và owner hỗ trợ. |
| Chỉ đo lượt dùng hoặc số ticket. | Không thấy lỗi, chờ và tác động trải nghiệm. | Đo task completion, lead time, reliability, compliance và feedback. |
| Không dự phòng bảo trì sau pilot. | Capability ngừng hoạt động khi công cụ hạ tầng thay đổi. | Dành dung lượng cho operations, nâng cấp và hỗ trợ. |

## 21. Checklist khởi động cho một quyết định đầu tư

Trước khi phê duyệt pilot, nhóm phụ trách có thể dùng checklist sau:

### Nhu cầu và sản phẩm

- [ ] Có một hành trình developer cụ thể, được quan sát với dữ liệu và người dùng thực.
- [ ] Có một nhóm pilot và đầu ra **usable** được định nghĩa.
- [ ] Có người chịu trách nhiệm product direction và người chịu trách nhiệm kỹ thuật.
- [ ] Có giả thuyết cải thiện và cách đo trước/sau.

### Quyền, kỹ thuật và vận hành

- [ ] Đã xác định danh tính actor, owner team, môi trường và resource ID.
- [ ] Có quyền thực thi tối thiểu, quota, guardrails, audit và đường ngoại lệ.
- [ ] Có backend đủ tin cậy để tạo, kiểm tra trạng thái và thu hồi tài nguyên.
- [ ] Có chiến lược retry, idempotency, xử lý thất bại một phần.
- [ ] Có tài liệu, runbook, kênh hỗ trợ và owner vận hành capability.

### Nguồn lực và kết quả

- [ ] Có ngân sách và dung lượng duy trì, không chỉ chi phí xây lần đầu.
- [ ] Có giới hạn chi phí, plan hoặc TTL khi tài nguyên cần được dọn.
- [ ] Có quy trình thu nhận feedback, sửa lỗi và quản lý phiên bản.
- [ ] Có tiêu chí mở rộng hoặc dừng pilot dựa trên outcome, reliability và compliance.

**Nếu một mục chưa có, không nhất thiết phải hủy toàn bộ ý tưởng.** Xem nó là công việc chuẩn bị, giảm scope hoặc giữ pilot trong môi trường không có tác động thật cho đến khi điều kiện an toàn được đáp ứng.

## 22. Bài tập tình huống

Một công ty có bốn team backend, hai kỹ sư hạ tầng và một nhân sự bảo mật kiêm nhiệm. Developer thường chờ cấp namespace và database staging; mỗi nhóm sử dụng pipeline hơi khác nhau. Công ty muốn dựng developer portal ngay vì cho rằng như vậy sẽ “hoàn thành IDP trong một quý”. Hiện chưa có owner sản phẩm platform, quyền provisioning dùng chung tài khoản cloud quá rộng và không có chỉ số lead time.

Hãy xây một quyết định đầu tư có trách nhiệm:

1. **Chẩn đoán:** hành trình nào nên được quan sát trước, cách phân biệt chờ do ticket với chờ do thời gian cloud provisioning?
2. **Readiness:** điền scorecard ở mục 15, chỉ ra những tiêu chí **chưa thể bỏ qua** trước khi mở self-service thực.
3. **Tổ chức:** ai làm sponsor, platform product owner, technical owner, người chịu trách nhiệm guardrails và pilot user? Nếu một người giữ nhiều vai trò, làm sao tránh xung đột?
4. **MVP:** chọn giữa “create HTTP service” và “provision PostgreSQL staging”; giải thích bằng frequency, rủi ro, tính chuẩn hóa và khả năng đo.
5. **Contract:** định nghĩa input, output, identity, quota, trạng thái, lỗi, retry và lifecycle cho capability đã chọn.
6. **Portal hay API trước:** quyết định điểm truy cập phù hợp cho pilot và giải thích vì sao lựa chọn đó không quyết định toàn bộ kiến trúc IDP.
7. **Vận hành:** mô tả tình huống khi database đã được cloud tạo nhưng API timeout; ai điều tra và làm sao tránh tạo trùng?
8. **Đo lường:** chọn ba chỉ số về flow/DX, hai chỉ số reliability và hai chỉ số security/ownership; định nghĩa “done”.
9. **Cổng mở rộng:** nêu bằng chứng nào khiến tổ chức tiếp tục đầu tư, và khi nào nên chỉ cải thiện template/quy trình thay vì xây platform lớn.

**Một đề xuất tốt** không nhất thiết chứa nhiều công nghệ. Nó phải làm rõ **người dùng và vấn đề**, **owner và quyền quyết định**, **hợp đồng capability**, **đường thực thi an toàn**, **trách nhiệm hỗ trợ**, **chi phí dài hạn** và **cách kiểm chứng giá trị**.

## 23. Ghi nhớ

- **Điều kiện đầu tiên để xây IDP là vấn đề developer có thể quan sát và đáng giải quyết**, không phải đã chọn Kubernetes, portal hay workflow engine.
- **IDP là sản phẩm nội bộ**: cần khách hàng pilot, sponsor, product owner, technical owner, funding và vòng phản hồi để phát triển liên tục.
- **Có thể bắt đầu nhỏ** với một golden path hoặc capability, không cần catalog toàn tổ chức và mọi tích hợp trước ngày đầu.
- **Không được bỏ qua điều kiện an toàn**: quyền, policy, quota, ownership, secrets, audit, trạng thái thực thi và cách thu hồi phải phù hợp với phạm vi pilot.
- **Hợp đồng self-service** phải mô tả input, output usable, lỗi, retry, idempotency, lifecycle và người hỗ trợ, chứ không chỉ có nút bấm.
- **Phân ranh giới rõ**: platform cung cấp cơ chế kỹ thuật dùng chung, application giữ business logic và trách nhiệm dịch vụ theo thỏa thuận.
- **Vận hành và đo lường là điều kiện đầu tư**, gồm lead time, task completion, DX, độ tin cậy, policy compliance, chi phí và maintenance.
- **Scorecard là công cụ thảo luận**, không phải ngưỡng cứng; nếu thiếu một guardrail quan trọng, phải sửa hoặc giới hạn phạm vi trước khi cấp quyền tự phục vụ thật.

**Câu hỏi tự ôn tập:** Nếu tổ chức đã có CI/CD và Kubernetes nhưng chưa có owner của IDP, chưa thống nhất quyền cấp database và chưa từng đo thời gian developer chờ, bạn sẽ **ưu tiên ba việc chuẩn bị nào**, chọn MVP ra sao và đặt điều kiện gì để có thể mở self-service an toàn cho nhóm đầu tiên?
