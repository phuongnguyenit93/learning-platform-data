# Ngăn thao tác tự phục vụ trở thành đường bỏ qua chính sách bắt buộc

## 1. Vì sao self-service cần guardrails?

Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên, cấu hình pipeline và triển khai mà không phải chờ đội nền tảng thực hiện từng thao tác thủ công. Self-service rút ngắn thời gian chờ, giảm công việc lặp lại và giúp nhóm phát triển chủ động hơn.

Tuy nhiên, khi một thao tác được tự động hóa, rủi ro không biến mất. Một biểu mẫu có thể cho phép chọn sai region, một API có thể nhận yêu cầu vượt quota, một pipeline có thể dùng credential quá rộng, hoặc một template có thể tạo workload không đáp ứng yêu cầu bảo mật. Nếu IDP chỉ kiểm tra các lựa chọn trên giao diện, người dùng hoặc một client khác có thể gọi API trực tiếp và bỏ qua kiểm tra đó.

Guardrails là các quy tắc và cơ chế thực thi nhằm bảo đảm mọi đường thao tác đều tuân thủ các chính sách bắt buộc. Chúng cần hoạt động xuyên suốt portal, API, workflow engine, CI/CD, cloud control plane và runtime. Một golden path có thể giúp người dùng làm đúng dễ dàng, nhưng chính sách bắt buộc phải được thực thi ở nơi có thẩm quyền quyết định.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, IDP cần cân bằng giữa quyền tự chủ và kiểm soát. Người dùng được tự chọn trong phạm vi đã được phê duyệt; nền tảng xác thực danh tính, kiểm tra quyền, áp dụng policy, lưu audit và từ chối hoặc chuyển phê duyệt khi yêu cầu vượt giới hạn.

## 2. Phân biệt hướng dẫn, mặc định và chính sách bắt buộc

Không phải mọi quy ước nền tảng đều có cùng mức độ cưỡng chế. Cần phân loại để người dùng biết điều gì có thể tùy chỉnh và điều gì không thể bỏ qua.

| Loại | Ý nghĩa | Ví dụ | Cách xử lý |
|---|---|---|---|
| Hướng dẫn (guidance) | Khuyến nghị giúp người dùng lựa chọn tốt hơn | Khuyến nghị dùng runtime mới hơn | Hiển thị lý do và lựa chọn; có thể bỏ qua nếu không vi phạm policy |
| Mặc định an toàn (safe default) | Lựa chọn ban đầu đã được nền tảng kiểm chứng | Log có cấu trúc, resource profile nhỏ, private ingress | Tự áp dụng; cho phép thay đổi trong giới hạn |
| Guardrail có điều kiện | Quy tắc giới hạn một số hành động hoặc cấu hình | Chỉ cho phép một số region hoặc loại instance | Kiểm tra theo context và yêu cầu approval khi policy cho phép |
| Chính sách bắt buộc (mandatory policy) | Điều kiện phải đáp ứng để hành động được phép | Mã hóa dữ liệu, không lưu secret trong Git, không deploy image bị thu hồi | Thực thi tại server/control plane; không có đường tắt thông thường |
| Ngoại lệ được phê duyệt | Cho phép sai khác có giới hạn theo quy trình chính thức | Tạm thời dùng profile đặc biệt trong một workload cụ thể | Có owner, lý do, phạm vi, approver, thời hạn và audit |

Nếu mọi thứ đều bị coi là bắt buộc, IDP trở nên cứng nhắc và khuyến khích người dùng tìm đường vòng. Nếu mọi thứ đều là khuyến nghị, các yêu cầu bảo vệ quan trọng có thể bị bỏ qua. Mỗi quy tắc cần có owner, mức độ, phạm vi và cách xử lý rõ ràng.

## 3. Nguyên tắc thiết kế guardrails

Một bộ guardrails đáng tin cậy nên dựa trên các nguyên tắc sau:

- **Thực thi phía có thẩm quyền:** kiểm tra ở API, workflow hoặc control plane có thể từ chối hành động, không chỉ ở frontend.
- **Deny by default cho hành động nhạy cảm:** nếu không xác định được quyền hoặc policy, không tự động cho phép hành động có rủi ro cao.
- **Least privilege:** người dùng, pipeline và workload chỉ có quyền cần thiết cho nhiệm vụ cụ thể.
- **Phạm vi rõ ràng:** policy xác định subject, action, resource, environment và context áp dụng.
- **Nhất quán trên mọi đường đi:** portal, CLI, API, automation và connector dùng cùng quy tắc có thẩm quyền.
- **Giải thích được:** khi từ chối, hệ thống đưa mã lý do và hướng xử lý phù hợp.
- **Có thể kiểm toán:** quyết định, phiên bản policy, requester, approver và kết quả được ghi nhận.
- **Có ngoại lệ được quản lý:** ngoại lệ không làm mất policy; nó tạo một quyền có phạm vi và thời hạn cụ thể.
- **Liên tục đối soát:** kiểm tra cấu hình thực tế để phát hiện drift sau khi provisioning hoặc deployment.

Guardrail tốt giúp người dùng hiểu giới hạn trước khi gửi request, nhưng vẫn phải kiểm tra lại tại thời điểm thực thi vì quyền, quota, trạng thái tài nguyên và policy có thể thay đổi.

## 4. Xây dựng mô hình policy theo subject, action, resource và context

Một quyết định cho phép hay từ chối cần dựa trên nhiều yếu tố. Chỉ kiểm tra role chung như `developer` hoặc `admin` thường không đủ để quyết định một hành động cụ thể.

Các thành phần thường gồm:

- **Subject:** người dùng, nhóm, service identity hoặc pipeline identity đang yêu cầu.
- **Action:** tạo, đọc, cập nhật, xóa, deploy, cấp quyền, rotate secret hoặc thực hiện migration.
- **Resource:** service, database, cluster, environment, repository, network hoặc secret.
- **Context:** môi trường, region, data classification, thời điểm, trạng thái approval, risk level, quota và incident mode.
- **Decision:** allow, deny, require approval hoặc allow with constraints.
- **Obligations:** điều kiện phải được áp dụng khi cho phép, như encryption, audit label, network boundary hoặc resource limit.

Ví dụ: một developer thuộc `team-commerce` có thể tạo database development trong project của nhóm, nhưng không thể tạo database production hoặc cấp quyền quản trị cho chính mình. Một pipeline identity có thể deploy image đã được xác minh vào development, nhưng production cần một approval record hợp lệ.

### 4.1. RBAC và ABAC

RBAC (Role-Based Access Control) cấp quyền theo vai trò như developer, service owner, platform operator hoặc approver. Nó dễ hiểu và phù hợp với các nhóm quyền ổn định.

ABAC (Attribute-Based Access Control) bổ sung thuộc tính của subject, resource và context. Ví dụ, policy có thể cho phép một service owner deploy vào staging nếu service thuộc nhóm của họ, artifact đã qua scan, region nằm trong danh sách cho phép và không có release freeze.

Hai cách có thể kết hợp: RBAC xác định người dùng có vai trò gì; ABAC giới hạn hành động theo resource và context cụ thể. Không nên tạo một role khổng lồ như `super-developer` để giải quyết mọi trường hợp đặc biệt.

### 4.2. Ví dụ policy khái niệm

```yaml
policy:
  id: production-deployment
  version: 3
  appliesTo:
    action: deploy
    environment: production
  requirements:
    - subject.hasRole: service-deployer
    - subject.belongsToResourceOwnerGroup: true
    - artifact.signatureVerified: true
    - artifact.securityScan: passed
    - change.approvalStatus: approved
    - releaseFreeze: false
  decision:
    onAllRequirementsMet: allow
    otherwise: deny
  obligations:
    - recordAudit: true
    - useApprovedDeploymentIdentity: true
```

Đây là ví dụ mô tả logic, không phải cú pháp của một policy engine cụ thể. Trong triển khai thực tế, cần xác định cách đánh giá thuộc tính, nguồn dữ liệu, xử lý lỗi và thứ tự ưu tiên giữa các policy.

## 5. Đặt policy enforcement ở đúng điểm

Một thao tác self-service thường đi qua nhiều lớp. Mỗi lớp cần thực hiện kiểm tra phù hợp với vai trò của nó.

| Điểm thực thi | Kiểm tra phù hợp | Vì sao cần |
|---|---|---|
| Portal/form | Validate đầu vào, chỉ hiển thị lựa chọn hợp lệ với người dùng | Giúp người dùng tránh lỗi sớm |
| API gateway/API backend | Authentication, authorization, schema, rate limit và ownership | Ngăn client gọi trực tiếp để bỏ qua frontend |
| Workflow engine | Kiểm tra policy theo trạng thái, approval, quota và deadline | Bảo đảm chuỗi bước không đi tiếp khi điều kiện không còn đúng |
| Provisioning adapter | Kiểm tra resource constraints và scope trước khi gọi cloud/platform API | Ngăn cấp phát vượt giới hạn |
| CI/CD pipeline | Kiểm tra source, artifact, scan, signature và release rules | Chặn artifact hoặc cấu hình không đạt trước deploy |
| Admission/control plane | Enforce policy trên resource thực tế khi tạo hoặc cập nhật | Chặn đường tạo tài nguyên ngoài IDP |
| Runtime/reconciliation | Kiểm tra drift, identity, network và cấu hình đang chạy | Phát hiện sai lệch sau khi triển khai |
| Audit/monitoring | Ghi quyết định, phát hiện hành vi bất thường và cảnh báo | Hỗ trợ điều tra và cải thiện policy |

Frontend validation chỉ là trải nghiệm hỗ trợ. Một client CLI, script hoặc integration có thể gọi API trực tiếp; vì vậy backend phải lặp lại mọi kiểm tra bắt buộc. Với tài nguyên được tạo ngoài IDP, cloud IAM, admission controller hoặc policy ở control plane cần đóng vai trò lớp bảo vệ độc lập.

## 6. Tránh tạo đường vòng qua API và workflow

Self-service có thể bị vô hiệu hóa nếu một số đường gọi được kiểm tra nghiêm ngặt còn đường khác thì không. Cần xác định tất cả entry point và dùng chung cơ chế policy.

Các đường đi cần được xem xét:

- Portal web và mobile nếu có.
- CLI hoặc SDK của IDP.
- API công khai cho automation.
- Webhook và event consumer.
- Pipeline CI/CD và deployment bot.
- Connector tới cloud provider hoặc hệ thống bên ngoài.
- Công cụ vận hành nội bộ có quyền sửa resource trực tiếp.
- Tài khoản service hoặc automation được cấp credential dài hạn.

Không nên tin vào một trường do client tự gửi như `isAdmin`, `approved=true`, `owner=team-platform` hoặc `policyPassed=true`. Backend phải tự xác định subject từ identity đã xác thực, resolve owner từ nguồn có thẩm quyền và lấy trạng thái approval từ hệ thống workflow đáng tin cậy.

Mọi API có tác động phải kiểm tra quyền ở từng resource. Kiểm tra rằng người dùng có role `developer` không đủ để cho phép họ xóa bất kỳ database nào. Cần xác minh database thuộc project mà họ được phép quản lý và hành động đó không vi phạm policy.

## 7. Policy as Code và quản lý phiên bản

Policy as Code đưa quy tắc vào dạng có thể review, version, test và triển khai như phần mềm. Cách này giúp giảm quyết định thủ công và làm rõ ai thay đổi quy tắc, thay đổi vì lý do gì.

Một vòng đời policy thường gồm:

1. **Định nghĩa:** policy owner mô tả mục tiêu, phạm vi, mức độ và nguồn dữ liệu cần thiết.
2. **Review:** security, platform, service owner hoặc compliance review theo loại policy.
3. **Test:** chạy unit test, test context, negative test và regression test.
4. **Simulate:** đánh giá policy trên request hoặc resource hiện có để thấy tác động trước khi enforce.
5. **Publish:** phát hành phiên bản policy đã được phê duyệt.
6. **Enforce:** các điểm thực thi tải cùng phiên bản hoặc phiên bản tương thích đã công bố.
7. **Observe:** theo dõi allow/deny, lỗi evaluation, false positive và ngoại lệ.
8. **Review/retire:** rà soát định kỳ, cập nhật hoặc ngừng policy không còn phù hợp.

Policy cần có ID, version, owner, effective date, phạm vi, lý do và changelog. Không nên sửa policy production trực tiếp mà không có review và audit. Với thay đổi khẩn cấp, cần quy trình emergency change có người phê duyệt và thời hạn rà soát lại.

### 7.1. Test policy cả trường hợp được phép và bị từ chối

Một policy chỉ có test “request hợp lệ được allow” là chưa đủ. Cần kiểm tra request thiếu approval, sai owner, sai environment, artifact chưa scan, region không được phép, quota vượt giới hạn và context không xác định.

Test cũng cần bảo đảm một thay đổi policy không vô tình mở rộng quyền. Ví dụ, thay đổi role mapping cho staging không được làm cho cùng subject có quyền deploy production.

### 7.2. Xử lý khi policy engine không sẵn sàng

Với hành động nhạy cảm, nếu policy engine không trả được quyết định thì không nên mặc định allow. Có thể trả trạng thái retryable hoặc chờ đánh giá lại. Với một số thao tác đọc ít rủi ro, tổ chức có thể định nghĩa fallback khác, nhưng phải ghi rõ trong policy.

Không nên để timeout policy engine khiến workflow âm thầm bỏ qua guardrail. Lỗi kỹ thuật của policy service phải được phân biệt với policy deny nghiệp vụ để người dùng biết nên chờ hay thay đổi request.

## 8. Tạo safe defaults và giới hạn lựa chọn

Một cách giảm vi phạm là đưa lựa chọn hợp lệ vào template và catalog ngay từ đầu. Người dùng không cần hiểu mọi tham số hạ tầng, nhưng cần được chọn trong tập hợp đã được nền tảng hỗ trợ.

Ví dụ:

- Chỉ hiển thị region được phép cho data classification của service.
- Cung cấp resource profile có quota thay vì cho nhập CPU/RAM không giới hạn.
- Tạo private service mặc định; public ingress cần lý do và kiểm tra riêng.
- Gắn workload identity với quyền tối thiểu thay vì yêu cầu người dùng tự tạo access key.
- Dùng image đã ký và được hỗ trợ trong template.
- Tạo encryption, backup và logging baseline theo loại dữ liệu.
- Không đưa secret thật vào repository hoặc build artifact.
- Yêu cầu owner và contact trước khi đăng ký service catalog.

Safe default cần có khả năng cập nhật theo phiên bản. Khi nền tảng thay đổi default, phải xác định ảnh hưởng tới repository và workload đã tạo; không tự động sửa cấu hình hiện hữu nếu có thể gây gián đoạn.

## 9. Tách quyền người dùng, pipeline và workload

Một rủi ro phổ biến là dùng cùng credential quản trị cho portal, pipeline và ứng dụng. Khi credential bị lộ hoặc một thành phần bị xâm nhập, kẻ tấn công có thể thực hiện nhiều hành động ngoài phạm vi ban đầu.

Nên tách ít nhất ba loại identity:

- **Human identity:** người dùng đăng nhập, gửi request và phê duyệt trong phạm vi vai trò.
- **Pipeline/service identity:** CI/CD thực hiện build, publish hoặc deploy với quyền giới hạn theo repository, service và environment.
- **Workload identity:** ứng dụng đang chạy truy cập database, queue, secret hoặc API mà nó cần.

Không cấp cho developer quyền trực tiếp dùng credential production chỉ vì họ có thể yêu cầu deploy. Pipeline có thể thực hiện deployment sau khi policy và approval hợp lệ; workload chỉ nhận quyền runtime cần thiết. Mỗi identity cần owner, scope, thời hạn hoặc rotation, và audit.

### 9.1. Separation of duties

Với hành động có rủi ro cao, người tạo request không nên tự phê duyệt request của mình nếu policy yêu cầu kiểm soát độc lập. Có thể phân tách requester, reviewer, approver và executor. Một service owner có thể xác nhận tác động kỹ thuật; security hoặc change approver xác nhận điều kiện kiểm soát; pipeline identity thực thi thao tác.

Separation of duties cần tương xứng rủi ro. Không cần approval nhiều cấp cho một workspace development nhỏ, nhưng production data deletion hoặc cấp quyền quản trị cần kiểm soát chặt hơn.

## 10. Ngoại lệ và break-glass có kiểm soát

Thực tế có tình huống cần ngoại lệ: workload cũ chưa thể nâng runtime, incident cần mở rộng capacity tạm thời hoặc một region mới đang trong quá trình phê duyệt. Nếu không có quy trình chính thức, nhóm có thể tìm cách dùng credential khác hoặc sửa trực tiếp resource.

Một exception record cần có:

- Policy ID và điều kiện được xin ngoại lệ.
- Subject, service, resource và environment áp dụng.
- Lý do nghiệp vụ và tác động nếu không cấp ngoại lệ.
- Rủi ro, biện pháp giảm thiểu và điều kiện bổ sung.
- Người yêu cầu và người phê duyệt có thẩm quyền.
- Thời điểm bắt đầu, thời hạn hết hiệu lực và điều kiện thu hồi.
- Liên kết tới ticket, incident hoặc change request.
- Kế hoạch khắc phục để trở lại trạng thái chuẩn.

Ngoại lệ phải hẹp về phạm vi và thời gian. Không nên tạo một nhóm quyền `temporary-admin` không có ngày hết hạn hoặc cho phép mọi service của nhóm vượt policy chỉ vì một service cần ngoại lệ.

### 10.1. Break-glass

Break-glass dành cho tình huống khẩn cấp khi quy trình thông thường không đáp ứng được nhu cầu giảm thiểu rủi ro. Nó cần cơ chế xác thực mạnh, lý do bắt buộc, scope cụ thể, thời hạn rất ngắn, cảnh báo tức thời và audit độc lập.

Sau khi sử dụng, cần review hành động, thu hồi quyền tạm thời, xác minh cấu hình và tạo kế hoạch loại bỏ nguyên nhân khiến phải break-glass. Break-glass không nên được dùng để bỏ qua các kiểm soát bảo vệ dữ liệu hoặc hợp thức hóa thao tác trái phép.

## 11. Chống TOCTOU và thay đổi policy trong lúc workflow chạy

Một request có thể hợp lệ khi được gửi nhưng không còn hợp lệ khi worker thực hiện vài phút sau. Quota có thể đã hết, user bị thu hồi quyền, resource owner thay đổi hoặc release freeze vừa được bật. Đây là rủi ro time-of-check to time-of-use (TOCTOU).

Để giảm rủi ro:

- Kiểm tra quyền khi nhận request và kiểm tra lại trước hành động nhạy cảm.
- Lưu policy version và decision context của từng bước.
- Dùng resource version hoặc conditional update để tránh ghi đè trạng thái mới.
- Đặt lease/lock khi cần bảo đảm chỉ một workflow thay đổi resource.
- Kiểm tra lại approval còn hiệu lực và đúng resource/action.
- Dùng idempotency key để retry không tạo tác dụng phụ trùng.
- Hủy hoặc tạm dừng workflow nếu policy mới làm hành động không còn được phép.
- Ghi nhận quyết định nào được áp dụng tại thời điểm nào.

Không phải mọi policy thay đổi đều phải dừng mọi workflow đang chạy. Cần xác định quy tắc hiệu lực: policy áp dụng tại thời điểm request, tại thời điểm thực thi hay cả hai. Với quyền, security deny và hành động phá hủy, kiểm tra lại gần thời điểm thực thi thường rất quan trọng.

## 12. Enforce và reconcile trạng thái thực tế

Policy check lúc tạo resource chỉ xác nhận cấu hình tại thời điểm đó. Sau này, một người có thể sửa trực tiếp cloud console, Kubernetes manifest hoặc IAM binding. IDP cần kết hợp preventive controls với detective và corrective controls.

- **Preventive:** chặn cấu hình không hợp lệ tại API, admission controller, CI hoặc cloud policy.
- **Detective:** quét định kỳ để phát hiện drift, quyền dư thừa, resource public hoặc image không còn được phép.
- **Corrective:** tự sửa thay đổi an toàn, yêu cầu approval hoặc tạo operation để owner xử lý.
- **Evidence:** ghi nguồn, thời điểm, trạng thái mong muốn, trạng thái quan sát và kết quả reconcile.

Không nên tự động sửa mọi drift. Một thay đổi có thể là ngoại lệ đã phê duyệt hoặc thao tác phục hồi có chủ đích. Controller cần kiểm tra ownership, exception record và mức độ tác động trước khi sửa. Với thay đổi nguy hiểm, có thể cô lập hoặc chặn rollout trước rồi yêu cầu operator xác nhận.

## 13. Trải nghiệm từ chối phải giúp người dùng tiếp tục

Một guardrail chỉ trả `403 Forbidden` mà không giải thích sẽ làm người dùng khó tự xử lý. Phản hồi nên chỉ ra điều kiện bị vi phạm ở mức họ được phép biết, request nào bị ảnh hưởng và bước tiếp theo.

Một policy decision response có thể chứa:

| Trường | Mục đích |
|---|---|
| `decision` | `allow`, `deny`, `approval_required` hoặc `retry_later` |
| `policyId` / `policyVersion` | Xác định quy tắc đã được đánh giá |
| `reasonCode` | Mã ổn định để tra cứu và hỗ trợ |
| `userMessage` | Giải thích ngắn gọn cho người gửi |
| `remediation` | Hướng dẫn sửa request hoặc xin approval |
| `correlationId` | Liên kết tới log và audit |
| `expiresAt` | Thời hạn của approval hoặc exception nếu có |

Ví dụ: “Không thể tạo database production ở region này vì data classification của service yêu cầu region được phê duyệt. Chọn một region trong danh sách hoặc gửi yêu cầu đánh giá vị trí dữ liệu.” Thông báo này giúp người dùng biết vấn đề và cách tiếp tục mà không tiết lộ nội dung policy nhạy cảm.

Nếu decision là `retry_later` do policy service không sẵn sàng, thông báo cần nói rõ yêu cầu đang chờ đánh giá. Không gắn nhãn đây là lỗi người dùng.

## 14. Ví dụ xuyên suốt: tạo database và triển khai dịch vụ

Một developer thuộc `team-commerce` muốn tạo `orders-db` và deploy `order-status-api` lên production.

**Bước 1 — Request:** developer gửi yêu cầu qua portal. Portal chỉ hiển thị các profile và region phổ biến, nhưng backend vẫn xác thực user, resolve project owner và validate payload.

**Bước 2 — Authorization:** policy engine kiểm tra developer có quyền yêu cầu database trong project hay không, data classification có cho phép loại database này không và quota nhóm còn đủ không.

**Bước 3 — Provisioning:** workflow gọi provisioning adapter bằng identity có scope tạo database trong project được phép. Cloud IAM và policy ở control plane tiếp tục chặn region, encryption hoặc network configuration không hợp lệ nếu có đường gọi khác.

**Bước 4 — Deployment:** pipeline build artifact, kiểm tra signature và scan, sau đó yêu cầu deploy. Policy xác minh requester/approver, owner, artifact digest, release freeze và environment. Production cần approval độc lập theo quy định.

**Bước 5 — Runtime:** workload nhận identity riêng chỉ có quyền truy cập `orders-db`. Network policy giới hạn kết nối. Reconciliation theo dõi IAM, encryption, network và resource configuration để phát hiện drift.

**Bước 6 — Ngoại lệ:** nếu database cần profile lớn hơn quota, workflow không tự nâng quyền. Nó tạo exception request với lý do, resource scope, thời hạn và approver. Sau thời hạn, exception hết hiệu lực và cấu hình phải trở lại giới hạn chuẩn hoặc được gia hạn qua review mới.

```mermaid
flowchart TD
    U[Developer request] --> P[Portal: validate and guide]
    P --> A[API: authenticate and authorize]
    A --> D[Policy decision]
    D -->|Deny| X[Explain and stop]
    D -->|Approval required| R[Approval workflow]
    R -->|Rejected| X
    R -->|Approved| W[Workflow engine]
    D -->|Allowed| W
    W --> I[Provisioning adapter with scoped identity]
    I --> C[Cloud/control-plane policy enforcement]
    C --> S[Resource created]
    S --> O[Audit and reconciliation]
    O --> M[Detect drift and remediate]
```

Ví dụ cho thấy portal giúp chọn đúng, policy engine quyết định, adapter thực hiện với quyền giới hạn và control plane cung cấp lớp enforcement độc lập. Không một lớp đơn lẻ nào thay thế được toàn bộ guardrails.

## 15. Audit, observability và bằng chứng tuân thủ

Mọi quyết định quan trọng cần có bằng chứng đủ để trả lời: ai yêu cầu, hành động gì, trên resource nào, policy phiên bản nào đã được áp dụng, ai phê duyệt và kết quả ra sao.

Audit record nên bao gồm:

- Request ID và operation ID.
- Subject identity và acting identity của workflow.
- Action, resource, environment và scope.
- Policy ID, version và decision.
- Các thuộc tính context cần thiết để giải thích quyết định.
- Approval/exception reference và người phê duyệt.
- Thời điểm, kết quả thực thi và resource reference.
- Correlation ID tới log, trace và control-plane event.

Không ghi secret, token hoặc payload nhạy cảm không cần thiết vào audit. Audit store cần có quyền ghi/đọc tách biệt, retention phù hợp và cơ chế chống sửa đổi theo yêu cầu của tổ chức.

Đội nền tảng cần theo dõi policy evaluation latency, lỗi engine, allow/deny rate, approval wait time, exception count, expired exception, drift và số lần break-glass. Service owner cần thấy lý do request của mình bị chặn và trạng thái remediation.

## 16. Quản trị policy và trách nhiệm sở hữu

Mỗi policy cần có owner chịu trách nhiệm về mục tiêu và nội dung. Không nên để policy không rõ người duy trì hoặc có nhiều bản sao khác nhau ở portal, pipeline và cloud.

| Vai trò | Trách nhiệm |
|---|---|
| Platform product owner | Xác định trải nghiệm self-service, safe defaults và mức hỗ trợ |
| Policy owner | Định nghĩa quy tắc, phạm vi, ngoại lệ và lịch review |
| Security/compliance | Xác nhận control bảo vệ và yêu cầu tuân thủ |
| Service owner | Cung cấp context workload, owner và nhu cầu ngoại lệ |
| Platform operator | Vận hành enforcement point, policy service và reconciliation |
| Approver | Quyết định ngoại lệ hoặc hành động rủi ro trong phạm vi được giao |
| Auditor/risk reviewer | Kiểm tra bằng chứng, lịch sử quyết định và hiệu quả control |

Policy owner cần review khi kiến trúc, threat model, luật lệ, dịch vụ cloud hoặc quy trình nghiệp vụ thay đổi. Policy cũ có thể trở thành quá chặt hoặc không còn bảo vệ được rủi ro mới.

## 17. Đo lường hiệu quả guardrails

Đánh giá guardrails bằng cả mức bảo vệ và tác động tới trải nghiệm developer. Một policy có tỷ lệ deny cao chưa chắc tốt; nó có thể đang chặn nhầm hoặc phản ánh lựa chọn mặc định không phù hợp.

| Nhóm | Chỉ số gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Coverage | Tỷ lệ hành động nhạy cảm đi qua enforcement point; số đường gọi chưa được kiểm soát | Có đường bypass nào còn tồn tại không? |
| Policy quality | False positive, false negative được phát hiện, lỗi evaluation | Policy có đúng và nhất quán không? |
| Access | Quyền dư thừa, credential dài hạn, quyền hết hạn chưa thu hồi | Least privilege có được duy trì không? |
| Exceptions | Số exception đang hiệu lực, thời gian tồn tại, exception quá hạn | Ngoại lệ có bị biến thành trạng thái thường trực không? |
| Approval | Thời gian chờ, tỷ lệ bị từ chối, số lần requester phải bổ sung | Quy trình phê duyệt có rõ và tương xứng rủi ro không? |
| Drift | Số vi phạm phát hiện, thời gian tới remediation, tái diễn | Control có được duy trì sau provisioning không? |
| Developer experience | Thời gian hoàn thành request hợp lệ, số ticket hỗ trợ, tỷ lệ bỏ dở | Guardrails có giúp người dùng đi đúng đường dễ dàng không? |
| Audit | Tỷ lệ operation có đủ decision, approver và result evidence | Có thể tái dựng quyết định khi cần không? |

Nên phân tích deny theo reason code và nhóm người dùng. Nếu nhiều request bị chặn vì một default không thực tế, hãy sửa template hoặc profile thay vì yêu cầu người dùng xin ngoại lệ lặp đi lặp lại.

## 18. Những sai lầm thường gặp

- **Chỉ kiểm tra ở frontend:** CLI hoặc API client có thể bỏ qua. Hãy thực thi policy ở backend và control plane.
- **Tin dữ liệu quyền do client gửi:** người dùng có thể tự khai mình là admin hoặc tự đặt owner. Hãy lấy identity và ownership từ nguồn đáng tin cậy.
- **Dùng một credential quản trị cho mọi workflow:** tăng phạm vi ảnh hưởng khi bị lộ. Hãy tách human, pipeline và workload identity.
- **Không kiểm tra lại trước khi thực thi:** quyền, quota hoặc policy có thể thay đổi khi workflow đang chờ. Hãy xử lý TOCTOU.
- **Policy engine lỗi thì cho phép mặc định:** có thể mở đường cho hành động nhạy cảm. Hãy định nghĩa fail behavior theo mức rủi ro và không âm thầm bypass.
- **Không có quy trình exception:** người dùng tìm đường vòng. Hãy cung cấp ngoại lệ có scope, approver và expiry.
- **Ngoại lệ không hết hạn:** quyền tạm thời trở thành quyền vĩnh viễn. Hãy tự động thu hồi và cảnh báo trước hạn.
- **Không kiểm soát thay đổi trực tiếp:** resource có thể drift sau khi tạo. Hãy kết hợp preventive, detective và corrective controls.
- **Từ chối mà không giải thích:** người dùng không biết sửa gì. Hãy trả reason code và remediation phù hợp.
- **Không kiểm thử negative case:** policy có thể vô tình allow request sai. Hãy test cả trường hợp phải bị từ chối.
- **Không có audit:** khó biết ai đã phê duyệt hoặc thực hiện. Hãy lưu decision và execution evidence.

## 19. Kết luận

Self-service chỉ an toàn khi mọi thao tác nhạy cảm đều đi qua các guardrails có thẩm quyền. IDP cần phân biệt hướng dẫn, safe defaults, guardrail có điều kiện và chính sách bắt buộc; áp dụng authorization theo subject, action, resource và context; thực thi ở API, workflow, CI/CD, control plane và runtime; đồng thời tách identity, quyền và trách nhiệm phê duyệt.

Policy as Code, test, versioning, audit, reconciliation và quy trình exception có thời hạn giúp các quy tắc được áp dụng nhất quán mà vẫn có khả năng thay đổi theo nhu cầu. Khi người dùng được hướng dẫn bằng lựa chọn hợp lệ, nhận giải thích rõ khi bị chặn và có quy trình ngoại lệ chính thức, IDP có thể tăng tốc tự phục vụ mà không biến nó thành con đường bỏ qua các chính sách bắt buộc.
