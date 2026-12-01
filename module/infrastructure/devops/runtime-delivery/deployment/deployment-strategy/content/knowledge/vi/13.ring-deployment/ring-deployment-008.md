# Quản lý quyền ngoại lệ và giới hạn thời gian tồn tại của các phiên bản

**Chương: Triển khai theo vòng**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Ring Deployment chia người dùng, tenant, thiết bị, region hoặc workload thành các vòng phát hành. Phiên bản mới được đưa vào một vòng nhỏ trước, quan sát kết quả rồi mới mở rộng sang các vòng lớn hơn. Cách triển khai này giới hạn phạm vi ảnh hưởng và cho phép phát hiện lỗi trước khi bản phát hành đến toàn bộ hệ thống.

Trong thực tế, đôi khi cần ngoại lệ: một tenant phải nhận bản sửa khẩn cấp sớm hơn lịch chung, một thiết bị chưa thể nâng cấp, một region cần trì hoãn, hoặc một nhóm người dùng cần tiếp tục dùng phiên bản cũ trong thời gian chuyển đổi. Ngoại lệ không có thời hạn hoặc không có người chịu trách nhiệm sẽ làm mất ý nghĩa của các vòng phát hành. Phiên bản cũ tồn tại quá lâu cũng làm tăng chi phí hỗ trợ, bề mặt bảo mật và số tổ hợp cần kiểm thử.

Bài học này hướng dẫn cấp quyền ngoại lệ có kiểm soát, đặt thời hạn tự hết hiệu lực, quản lý vòng đời phiên bản và kết thúc hỗ trợ theo cách có thể kiểm chứng.

## 1. Ring Deployment và lý do cần ngoại lệ

Ring Deployment phát hành cùng một release theo các nhóm có mức độ phơi nhiễm tăng dần. Tên và số vòng tùy tổ chức, nhưng mô hình thường gặp là:

| Vòng | Nhóm nhận bản phát hành | Mục tiêu |
|---|---|---|
| Ring 0 – Internal | Nhân viên, nhóm kiểm thử hoặc môi trường nội bộ | Kiểm tra smoke test, tích hợp và hành vi cơ bản |
| Ring 1 – Pilot | Một số tenant, thiết bị hoặc người dùng được chọn | Xác minh trên điều kiện sử dụng gần thực tế |
| Ring 2 – Early adoption | Nhóm lớn hơn, có đại diện cho nhiều loại traffic | Đánh giá khả năng mở rộng, độ ổn định và khác biệt theo cohort |
| Ring 3 – General availability | Toàn bộ phạm vi đủ điều kiện | Hoàn tất phát hành rộng |

Ring có thể được xác định theo user cohort, tenant, region, device model, cluster hoặc tỷ lệ traffic. Điều quan trọng là mỗi vòng có tiêu chí vào, tiêu chí ra, giới hạn blast radius và owner rõ ràng.

Ngoại lệ thường phát sinh khi chính sách chung không đáp ứng một tình huống cụ thể:

- Một khách hàng cần bản vá bảo mật khẩn cấp trước vòng triển khai kế tiếp.
- Một tenant cần trì hoãn vì đang chạy batch hoặc sự kiện nghiệp vụ quan trọng.
- Một thiết bị hoặc phiên bản client chưa đáp ứng điều kiện nâng cấp.
- Một region có dependency hoặc yêu cầu pháp lý riêng.
- Một nhóm thử nghiệm cần được giữ ở phiên bản cũ để đối chiếu.
- Một lỗi nghiêm trọng yêu cầu tạm dừng hoặc rút một cohort khỏi release.

Ngoại lệ là một quyết định có phạm vi và thời hạn. Nó phải ghi rõ ai được phép tạo, ai phê duyệt, đối tượng nào chịu tác động, điều kiện nào được bỏ qua và khi nào quyền đó hết hiệu lực.

## 2. Phân loại ngoại lệ trước khi cấp quyền

Không nên dùng một quyền override chung cho mọi tình huống. Phân loại ngoại lệ giúp chọn đúng người phê duyệt và điều kiện kiểm soát.

| Loại ngoại lệ | Ví dụ | Kiểm soát cần có |
|---|---|---|
| Accelerate | Đưa một tenant lên bản vá sớm hơn ring hiện tại | Kiểm tra tương thích, owner tenant, thời hạn và rollback |
| Defer | Trì hoãn nâng cấp một region hoặc tenant | Lý do, ngày hết hạn, phiên bản được giữ và kế hoạch tiếp tục |
| Pin version | Giữ một workload ở phiên bản cụ thể | Giới hạn thời gian hỗ trợ, security review và ngày gỡ pin |
| Exclude | Tạm loại một cohort khỏi release | Điều kiện loại trừ, phạm vi, ảnh hưởng đến coverage và ngày đánh giá |
| Emergency override | Bỏ qua một gate trong sự cố khẩn cấp | Người có thẩm quyền, lý do, guardrail thay thế và hậu kiểm |
| Compatibility exception | Cho phép phiên bản cũ giao tiếp với API/schema mới trong thời gian chuyển đổi | Contract test, giới hạn thời gian và kế hoạch deprecation |

Cần phân biệt ngoại lệ **đổi thứ tự nhận release** với ngoại lệ **bỏ qua điều kiện an toàn**. Đưa một tenant vào ring sớm không nhất thiết có nghĩa được bỏ qua health check, migration check hoặc security scan. Nếu cần bỏ qua một gate, phải chỉ rõ gate đó và bằng chứng thay thế được chấp nhận.

Không cấp ngoại lệ để né một lỗi đang ảnh hưởng diện rộng. Khi guardrail thất bại, hành động đúng thường là dừng hoặc rollback release theo runbook, không mở thêm cohort bằng override.

## 3. Nguyên tắc cấp quyền ngoại lệ

Mỗi ngoại lệ cần đáp ứng các nguyên tắc sau:

1. **Least privilege:** chỉ cấp đúng hành động cần thiết, không cấp quyền quản trị rollout toàn module nếu chỉ cần thay ring cho một tenant.
2. **Narrow scope:** giới hạn theo release, tenant, region, device cohort hoặc workload cụ thể.
3. **Time-bound:** có thời điểm bắt đầu và hết hạn; ngoại lệ không có expiry phải được coi là chưa hợp lệ.
4. **Explicit approval:** xác định người yêu cầu, người phê duyệt và vai trò có quyền phê duyệt.
5. **Reason and evidence:** ghi lý do, ticket/incident liên quan và bằng chứng hỗ trợ quyết định.
6. **Guardrails:** nêu điều kiện vẫn bắt buộc như health, security, data compatibility hoặc capacity.
7. **Auditable:** ghi lại ai tạo, ai thay đổi, ai phê duyệt, khi nào được áp dụng và khi nào bị thu hồi.
8. **Reversible:** có cách gỡ ngoại lệ và đưa đối tượng trở về chính sách ring chuẩn.
9. **Owner:** có cá nhân hoặc nhóm chịu trách nhiệm đóng ngoại lệ trước hạn.

Ngoại lệ chỉ nên làm thay đổi đúng phần chính sách đã được phê duyệt. Ví dụ, một exception cho phép tenant A nhận release sớm không được tự động áp dụng cho tenant B hoặc cho mọi release sau đó.

## 4. Quy trình yêu cầu và phê duyệt ngoại lệ

Một quy trình có thể vận hành gồm các bước:

~~~mermaid
flowchart TD
    A["Yêu cầu ngoại lệ"] --> B["Xác định loại, scope và lý do"]
    B --> C["Đánh giá rủi ro và compatibility"]
    C --> D{"Đủ bằng chứng và đúng thẩm quyền?"}
    D -->|Không| E["Từ chối hoặc yêu cầu bổ sung"]
    D -->|Có| F["Phê duyệt với expiry và guardrails"]
    F --> G["Ghi policy và audit event"]
    G --> H["Áp dụng exception"]
    H --> I["Theo dõi và nhắc trước hạn"]
    I --> J{"Đã đến hạn hoặc điều kiện kết thúc?"}
    J -->|Chưa| I
    J -->|Rồi| K["Thu hồi hoặc gia hạn có phê duyệt"]
    K --> L["Xác minh trở về ring policy chuẩn"]
~~~

Thông tin tối thiểu trong một yêu cầu:

| Trường | Ví dụ nội dung |
|---|---|
| Exception ID | Mã duy nhất của ngoại lệ |
| Release ID | Release mà ngoại lệ áp dụng |
| Exception type | Accelerate, defer, pin, exclude hoặc emergency |
| Target scope | Tenant, region, device cohort hoặc workload |
| Requested action | Chuyển ring, giữ version hay bỏ qua gate cụ thể |
| Reason | Lý do nghiệp vụ hoặc kỹ thuật |
| Risk assessment | Tác động, blast radius và dependency |
| Required guards | Health, security, migration, capacity hoặc smoke test |
| Owner | Người chịu trách nhiệm |
| Approver | Người có thẩm quyền phê duyệt |
| Starts at / expires at | Thời điểm bắt đầu và kết thúc theo UTC |
| Exit plan | Điều kiện và cách gỡ ngoại lệ |
| Evidence | Ticket, incident, test result hoặc release record |

Nếu ngoại lệ không có người sở hữu hoặc không có kế hoạch kết thúc, không nên tự động áp dụng. Yêu cầu cần được bổ sung thông tin hoặc từ chối theo chính sách.

## 5. Ví dụ hồ sơ ngoại lệ có thời hạn

Ví dụ dưới đây minh họa một bản ghi policy. Đây không phải schema chuẩn của Kubernetes; hệ thống quản lý release cần định nghĩa và validate schema riêng.

~~~yaml
apiVersion: delivery.example.io/v1
kind: ReleaseException
metadata:
  name: tenant-a-accelerate-2026-042
spec:
  releaseID: release-2026-042
  type: Accelerate
  target:
    tenant: tenant-a
    region: ap-southeast-1
  requestedRing: ring-2
  reason: "Tenant cần bản vá tương thích trước lịch rollout chung"
  owner: team-customer-platform
  approver: release-manager
  startsAt: "2026-11-30T08:00:00Z"
  expiresAt: "2026-12-02T08:00:00Z"
  requiredGuards:
    - security-scan-passed
    - migration-compatible
    - smoke-test-passed
  exit:
    action: return-to-standard-ring-policy
    owner: team-customer-platform
status:
  phase: Approved
  appliedAt: "2026-11-30T08:05:00Z"
~~~

Các trường quan trọng:

- `releaseID` giới hạn ngoại lệ vào một release.
- `target` giới hạn đối tượng chịu tác động.
- `startsAt` và `expiresAt` xác định cửa sổ hiệu lực.
- `requiredGuards` giữ lại những điều kiện an toàn bắt buộc.
- `owner` và `approver` phân định trách nhiệm.
- `exit.action` nêu cách đưa đối tượng về chính sách chuẩn.

Không dùng tên tenant hoặc region trong quyền truy cập nếu chưa có cơ chế xác thực và kiểm tra scope ở backend. Client không được tự gửi một Exception ID rồi mặc nhiên nhận quyền bypass.

## 6. TTL của ngoại lệ và cách hết hạn an toàn

TTL (Time To Live) là khoảng thời gian một ngoại lệ được phép có hiệu lực. Thời điểm hết hạn nên được lưu bằng timestamp UTC để tránh sai lệch múi giờ.

Cần phân biệt:

- **Expiry time:** thời điểm quyền ngoại lệ hết hiệu lực.
- **Maximum duration:** thời lượng tối đa mà loại ngoại lệ đó được phép tồn tại.
- **Review date:** thời điểm phải đánh giá lại trước khi expiry đến.
- **Renewal:** gia hạn có phê duyệt mới, không tự động kéo dài vô hạn.

Ví dụ:

| Loại ngoại lệ | TTL tham khảo | Điều kiện |
|---|---|---|
| Accelerate cho một release | Vài giờ đến vài ngày | Chỉ áp dụng cho release và cohort đã duyệt |
| Defer do sự kiện nghiệp vụ | Đến khi kết thúc sự kiện, có deadline tối đa | Phải có ngày bắt đầu rollout lại |
| Pin version do tương thích | Theo cửa sổ migration đã duyệt | Phải có ngày kết thúc hỗ trợ và kế hoạch nâng cấp |
| Emergency override | Càng ngắn càng tốt, thường theo incident window | Hậu kiểm và thu hồi ngay khi sự cố được kiểm soát |
| Exclude để điều tra | Đến khi có kết quả điều tra hoặc deadline định trước | Không để cohort bị bỏ quên khỏi rollout |

Các khoảng thời gian trong bảng là gợi ý để thiết kế policy; tổ chức cần đặt giới hạn cụ thể theo mức rủi ro và quy trình phê duyệt.

### 6.1. Điều gì xảy ra khi ngoại lệ hết hạn?

Khi `now >= expiresAt`, hệ thống nên:

1. Đánh dấu ngoại lệ Expired hoặc RevocationPending trong kho trạng thái.
2. Ngừng áp dụng quyền bypass cho quyết định mới.
3. Đánh giá đối tượng đang ở ring nào và phiên bản nào.
4. Chuyển đối tượng về ring policy chuẩn hoặc tạo kế hoạch tiếp tục rollout.
5. Gửi thông báo cho owner và ghi audit event.
6. Xác minh policy mới đã được áp dụng và không còn cache quyết định cũ.
7. Giữ lại lịch sử ngoại lệ để audit.

Không nên xóa record ngay khi hết hạn. Giữ lịch sử giúp điều tra vì sao một tenant nhận release sớm hoặc vì sao một thiết bị còn ở phiên bản cũ.

Nếu hệ thống không thể xác minh trạng thái sau khi expiry, nên ngừng quyền bypass mới và tạo cảnh báo cần xử lý. Không tự động xóa workload hoặc ép nâng cấp nếu điều đó có thể gây gián đoạn; hành động thực tế phải theo exit policy đã được duyệt.

### 6.2. Gia hạn ngoại lệ

Gia hạn cần có:

- Lý do mới hoặc bằng chứng cho thấy lý do cũ vẫn còn.
- Owner xác nhận trách nhiệm.
- Phê duyệt theo mức rủi ro.
- TTL mới nằm trong giới hạn policy.
- Ngày kết thúc và kế hoạch thoát rõ ràng.

Không cho phép một ngoại lệ tự gia hạn chỉ vì chưa có ai xử lý. Có thể gửi nhắc trước hạn, ví dụ 24 giờ hoặc 3 ngày tùy TTL, nhưng việc nhắc không đồng nghĩa tự động gia hạn.

## 7. Thu hồi khẩn cấp và quyền override

Ngoại lệ có thể cần thu hồi trước hạn khi:

- Release phát sinh lỗi nghiêm trọng.
- Có lỗ hổng bảo mật mới được phát hiện.
- Điều kiện tương thích hoặc capacity không còn đúng.
- Người phê duyệt hoặc owner yêu cầu dừng.
- Incident commander quyết định đóng đường bypass.

Cần phân biệt hai thao tác:

- **Revoke exception:** bỏ quyền đặc biệt; đối tượng trở về chính sách ring bình thường.
- **Rollback release:** chuyển workload hoặc traffic về phiên bản ổn định.

Thu hồi exception không tự động rollback release. Nếu một tenant đã nhận bản mới và bản mới gây lỗi, cần thực hiện rollback riêng theo runbook. Ngược lại, rollback release cũng không nhất thiết xóa lịch sử hoặc quyền ngoại lệ; record phải được đóng với trạng thái chính xác.

Emergency override cần được giới hạn chặt:

- Chỉ vai trò được chỉ định mới có thể thực hiện.
- Lý do và incident ID là bắt buộc.
- Thời hạn ngắn và có hậu kiểm.
- Không bỏ qua kiểm tra an toàn tối thiểu như xác thực artifact, quyền truy cập hoặc bảo vệ dữ liệu.
- Mọi thao tác được audit và có thể truy vết.

Không thiết kế một nút “force all” không có scope, TTL và audit. Nếu cần hành động khẩn cấp trên nhiều cohort, phải ghi rõ phạm vi và điều kiện kết thúc.

## 8. Quản lý thời gian tồn tại của phiên bản

Ring Deployment không chỉ quyết định ai nhận phiên bản mới trước; nó còn cần xác định phiên bản cũ được hỗ trợ trong bao lâu.

Một version có thể trải qua các trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Candidate | Được chuẩn bị cho ring đầu | Kiểm tra artifact, signature, compatibility và smoke test |
| Ring 0 | Đang dùng nội bộ | Theo dõi lỗi và xác nhận hành vi |
| Pilot | Đang dùng ở cohort nhỏ | Đánh giá tương thích và trải nghiệm |
| Broad rollout | Mở rộng nhiều cohort | Theo dõi guardrail theo ring |
| Current | Phiên bản chính thức hiện tại | Nhận hỗ trợ đầy đủ |
| Deprecated | Đã thông báo ngừng hỗ trợ | Hạn chế tạo mới, thúc đẩy nâng cấp |
| Retired | Không còn được hỗ trợ hoặc triển khai | Ngừng phục vụ theo kế hoạch và thu hồi quyền |
| Archived | Artifact và metadata được lưu phục vụ audit/rollback trong thời hạn | Chỉ truy cập theo quy trình |

Cần phân biệt **version retirement** với **artifact deletion**. Một phiên bản đã retired có thể không còn được phép chạy mới, nhưng image digest và manifest vẫn cần được giữ trong thời gian retention để phục vụ điều tra, audit hoặc rollback có kiểm soát.

TTL của một ngoại lệ không giống TTL của một phiên bản. Ngoại lệ hết hạn thì quyền bypass kết thúc; phiên bản có thể tiếp tục tồn tại trong thời gian hỗ trợ đã công bố. Hai mốc thời gian này phải được quản lý riêng.

## 9. Đặt support window và retirement deadline

Một version policy nên quy định:

- Ngày phát hành.
- Ngày bắt đầu hỗ trợ.
- Cửa sổ hỗ trợ tiêu chuẩn.
- Ngày thông báo deprecation.
- Ngày ngừng nhận triển khai mới.
- Ngày kết thúc hỗ trợ bảo mật.
- Ngày retirement.
- Thời gian giữ artifact và release metadata.
- Phiên bản tối thiểu được phép giao tiếp với API hoặc schema hiện tại.

Ví dụ một chính sách minh họa:

~~~yaml
versionPolicy:
  service: catalog-api
  version: "3.1"
  releasedAt: "2026-08-01T00:00:00Z"
  deprecatedAt: "2026-11-01T00:00:00Z"
  noNewDeploymentsAfter: "2026-12-01T00:00:00Z"
  supportEndsAt: "2027-02-01T00:00:00Z"
  artifactRetentionUntil: "2027-05-01T00:00:00Z"
  minimumCompatibleApi: "v2"
~~~

Các mốc trong ví dụ chỉ minh họa cấu trúc. Thời hạn thật phải dựa trên SLA, cam kết khách hàng, chu kỳ thiết bị, yêu cầu bảo mật và năng lực vận hành.

Không dùng ngày phát hành làm tiêu chí duy nhất để xóa một version. Cần kiểm tra còn workload, client, tenant hoặc consumer nào đang dùng phiên bản đó không.

## 10. Tương thích phiên bản trong thời gian chuyển đổi

Trong Ring Deployment, nhiều phiên bản có thể cùng tồn tại. Một tenant ở Ring 0 có thể chạy version mới trong khi tenant khác vẫn ở version cũ. Điều này tạo ra yêu cầu tương thích giữa:

- API client và server.
- Database schema.
- Event/message schema.
- Cache key và serialized state.
- Authentication token và session.
- Mobile/desktop client có chu kỳ cập nhật chậm.
- Worker và scheduler chạy ở các vòng khác nhau.

### 10.1. API compatibility

Ưu tiên thay đổi theo hướng additive:

1. Thêm field hoặc endpoint mới mà client cũ có thể bỏ qua.
2. Deploy server có thể hiểu cả request format cũ và mới.
3. Mở dần client hoặc tenant vào ring mới.
4. Theo dõi request từ version cũ.
5. Chỉ loại bỏ field/endpoint cũ sau khi không còn consumer hợp lệ và đã hết support window.

Không đổi nghĩa một field hiện có trong khi client cũ vẫn sử dụng. Nếu buộc phải thay đổi breaking, cần version API và lịch migration rõ ràng.

### 10.2. Database và event compatibility

Dùng Expand–Migrate–Contract:

- Expand schema để phiên bản cũ và mới cùng hoạt động.
- Migrate dữ liệu theo tiến trình có thể theo dõi và chạy lại an toàn.
- Chuyển logic đọc/ghi theo từng ring.
- Contract chỉ sau khi không còn phiên bản cũ phụ thuộc.

Với event, consumer mới nên đọc được message cũ trong giai đoạn chuyển đổi. Nếu producer mới phát format mà consumer cũ không hiểu, không được mở ring có producer mới trước khi consumer compatibility được xác nhận.

### 10.3. Client có vòng đời dài

Mobile app, thiết bị IoT hoặc agent cài trên máy khách có thể không cập nhật ngay. Cần:

- Ghi nhận client version trong request.
- Theo dõi tỷ lệ hoạt động của từng version.
- Định nghĩa minimum supported version.
- Duy trì API compatibility trong support window.
- Có cơ chế thông báo và nâng cấp.
- Có kế hoạch xử lý client không thể nâng cấp do giới hạn thiết bị.

Không ép retired version tiếp tục truy cập nếu nó có rủi ro bảo mật nghiêm trọng. Khi phải chặn, cần đánh giá tác động khách hàng và cung cấp thông báo hoặc đường nâng cấp phù hợp.

## 11. Quan sát các ngoại lệ và phiên bản còn tồn tại

Dashboard Ring Deployment cần cho biết không chỉ release đang ở ring nào mà còn ai đang được miễn chính sách và phiên bản nào sắp hết hạn.

Các chỉ số nên có:

| Nhóm | Dữ liệu | Mục tiêu |
|---|---|---|
| Ring progress | Số tenant/user/workload theo ring và version | Xác định tiến độ rollout |
| Exception inventory | Số exception theo loại, owner, scope và expiry | Phát hiện ngoại lệ tồn tại quá lâu |
| Expiry health | Exception sắp hết hạn, đã quá hạn hoặc chưa được xử lý | Nhắc owner và tạo escalation |
| Version inventory | Số workload/client theo version | Tìm phiên bản cũ còn hoạt động |
| Support deadline | Version sắp deprecated hoặc hết hỗ trợ | Lập kế hoạch nâng cấp |
| Security posture | Version có CVE hoặc không còn security support | Ưu tiên nâng cấp/thu hồi |
| Compatibility | Request/API/event theo version | Đánh giá khả năng bỏ hỗ trợ version cũ |
| Rollback readiness | Artifact, manifest và stable revision còn khả dụng | Xác nhận có thể phục hồi |

Mỗi log và trace liên quan đến quyết định ring nên có release ID, version, ring, exception ID (nếu có), target scope và policy revision. Không ghi dữ liệu cá nhân không cần thiết vào metrics label; dùng ID đã được kiểm soát và lưu chi tiết nhạy cảm trong hệ thống audit có phân quyền.

Cảnh báo nên bao gồm:

- Exception sắp hết hạn nhưng chưa có exit plan.
- Exception đã hết hạn nhưng đối tượng vẫn đang dùng quyền bypass.
- Version đã quá support deadline còn workload đang chạy.
- Client version cũ vẫn tạo tỷ lệ request đáng kể.
- Ring không tiến triển trong thời gian quy định.
- Release có ngoại lệ nhưng thiếu approver hoặc owner.
- Artifact cần cho rollback sắp hết retention.

## 12. Quy trình kết thúc ngoại lệ và retirement phiên bản

### 12.1. Kết thúc một ngoại lệ

1. Tìm tất cả đối tượng thuộc scope exception.
2. Kiểm tra trạng thái ring và version hiện tại.
3. Xác định hành động kết thúc: tiếp tục rollout, quay về policy chuẩn, giữ pin theo approval mới hoặc rollback.
4. Thu hồi quyền bypass và cập nhật exception state.
5. Xác minh policy engine/gateway/controller đã nhận trạng thái mới.
6. Ghi audit event, kết quả và người chịu trách nhiệm.
7. Đóng ticket hoặc tạo follow-up nếu còn client/workload chưa hoàn tất.

### 12.2. Retire một phiên bản

1. Công bố deprecation và deadline cho các owner/khách hàng liên quan.
2. Liệt kê workload, client, tenant, worker và consumer còn dùng version.
3. Kiểm tra API, schema, event và cache compatibility.
4. Lập lịch nâng cấp theo ring và theo mức độ quan trọng.
5. Theo dõi tỷ lệ sử dụng version cũ và các lỗi sau nâng cấp.
6. Ngừng tạo deployment mới từ version đã deprecated.
7. Khi không còn consumer hợp lệ, chặn hoặc dừng version theo kế hoạch.
8. Giữ artifact và metadata trong thời gian retention.
9. Kết thúc hỗ trợ và đóng exception pin còn tồn tại bằng quy trình có phê duyệt.

Không xóa image hoặc release metadata trước khi hoàn tất cửa sổ rollback và retention. Nếu có yêu cầu bảo mật khẩn cấp, quy trình thu hồi có thể rút ngắn nhưng phải ghi rõ quyết định và tác động.

## 13. Bài thực hành: cấp ngoại lệ có TTL và retire phiên bản cũ

Thực hiện trong lab hoặc staging với hai version của một dịch vụ và một cohort thử nghiệm.

**Bước 1 – Tạo ring policy**

- Tạo các ring Internal, Pilot, Early Adoption và General.
- Xác định điều kiện vào/ra cho mỗi ring.
- Gắn release ID, image digest và version.
- Thiết lập dashboard theo ring.

**Bước 2 – Tạo ngoại lệ**

- Tạo yêu cầu Accelerate cho một tenant thử nghiệm.
- Ghi scope, reason, owner, approver và required guards.
- Đặt startsAt và expiresAt ngắn để thử nghiệm.
- Xác nhận người không có quyền không thể tự tạo hoặc phê duyệt exception.

**Bước 3 – Áp dụng và quan sát**

- Áp dụng exception cho đúng tenant và release.
- Xác minh tenant được đưa vào ring đã duyệt.
- Kiểm tra tenant khác không bị ảnh hưởng.
- Ghi audit event và release/version thực tế.

**Bước 4 – Thử hết hạn**

- Dùng đồng hồ giả lập hoặc thời gian expiry trong lab.
- Xác nhận exception chuyển sang Expired/RevocationPending.
- Kiểm tra quyền bypass không còn được áp dụng.
- Xác minh tenant trở về ring policy chuẩn hoặc có kế hoạch tiếp tục rõ ràng.
- Kiểm tra audit history vẫn được giữ.

**Bước 5 – Quản lý version cũ**

- Đánh dấu version cũ Deprecated.
- Liệt kê workload/client còn sử dụng.
- Kiểm tra API/schema compatibility.
- Nâng cấp theo ring.
- Xác minh không còn consumer hợp lệ trước retirement.

**Bước 6 – Kiểm tra rollback**

- Giữ artifact của stable version trong retention window.
- Tạo lỗi có kiểm soát trên version mới.
- Thử rollback một cohort.
- Xác minh exception không vô tình cho phép cohort khác chạy version đã bị thu hồi.
- Ghi lại thời gian phục hồi và trạng thái cuối.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Ring policy | Tên ring, điều kiện vào/ra và owner |
| Exception | ID, loại, release và target scope |
| Authorization | Requester, approver và quyền được cấp |
| TTL | StartsAt, expiresAt, review date |
| Guardrails | Health, security, migration và smoke test |
| Audit | Tạo, phê duyệt, áp dụng, gia hạn và thu hồi |
| Version lifecycle | Current, Deprecated, Retired hoặc Archived |
| Support window | Ngày kết thúc hỗ trợ và retention |
| Compatibility | API, schema, event, cache và client |
| Rollback | Artifact, revision, thời gian và kết quả |
| Kết luận | Pass / Fail / Inconclusive và công việc còn lại |

## 14. Tiêu chí hoàn thành

Quản lý ngoại lệ và thời gian tồn tại phiên bản được xem là có kiểm soát khi nhóm vận hành chứng minh được:

- Mỗi ring có scope, tiêu chí vào/ra, owner và guardrails rõ ràng.
- Mỗi exception có loại, release, target, lý do, owner và approver.
- Quyền ngoại lệ tuân thủ least privilege và chỉ áp dụng đúng scope.
- Mọi exception đều có expiry, review date và exit plan.
- Hết hạn dẫn đến thu hồi quyền bypass và có xác minh trạng thái thực tế.
- Gia hạn cần bằng chứng và phê duyệt mới.
- Emergency override có thời hạn ngắn, audit và hậu kiểm.
- Version có support window, deprecation deadline, retirement và artifact retention riêng.
- API, database, event, cache và client tương thích trong giai đoạn nhiều version cùng tồn tại.
- Không retire version khi còn consumer hợp lệ hoặc chưa xử lý rủi ro dữ liệu.
- Dashboard và cảnh báo nhận diện exception quá hạn, version hết hỗ trợ và rollback artifact sắp hết retention.

Ring Deployment giới hạn phạm vi phát hành theo từng nhóm; exception cho phép xử lý tình huống đặc biệt nhưng phải có quyền, scope và thời hạn cụ thể. Version cũ cần được hỗ trợ trong một cửa sổ có kế hoạch rồi mới deprecate và retire. Khi hai vòng đời này được quản lý riêng và có bằng chứng audit, hệ thống có thể linh hoạt xử lý ngoại lệ mà vẫn duy trì khả năng kiểm soát, tương thích và phục hồi.
