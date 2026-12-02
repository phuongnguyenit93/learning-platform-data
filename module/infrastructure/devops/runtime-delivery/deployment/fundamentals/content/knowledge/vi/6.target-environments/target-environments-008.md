# Chủ sở hữu, thời hạn sử dụng và quy trình thu hồi môi trường

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, triển khai đưa artifact, cấu hình và tài nguyên cần thiết vào một môi trường đích để ứng dụng có thể chạy và phục vụ người dùng. Môi trường đích cũng là một tập hợp tài nguyên có vòng đời riêng: nó được yêu cầu, tạo lập, sử dụng, gia hạn, bàn giao và cuối cùng được thu hồi.

Nếu không xác định người chịu trách nhiệm và thời hạn sử dụng, môi trường thử nghiệm có thể tồn tại lâu sau khi công việc kết thúc. Các namespace, máy ảo, database, load balancer, địa chỉ IP và secret bị bỏ quên làm tăng chi phí, mở rộng bề mặt tấn công và khiến đội ngũ khó biết tài nguyên nào còn được sử dụng. Ngược lại, thu hồi quá sớm có thể làm gián đoạn kiểm thử, xóa bằng chứng điều tra hoặc làm mất dữ liệu cần giữ lại.

Bài học này trình bày cách quản lý môi trường theo chủ sở hữu, mục đích và thời hạn; cách tổ chức quy trình gia hạn và thu hồi; cùng những kiểm soát giúp dọn dẹp tự động mà vẫn bảo vệ dữ liệu và dịch vụ quan trọng.

Sau bài học này, người học có thể:

- Phân biệt môi trường lâu dài, môi trường dùng chung và môi trường tạm thời.
- Xác định owner chịu trách nhiệm cho môi trường và tài nguyên liên quan.
- Thiết kế metadata để truy vết mục đích, chủ sở hữu, thời điểm tạo và thời điểm hết hạn.
- Áp dụng TTL hoặc lease, cảnh báo hết hạn và quy trình gia hạn có kiểm soát.
- Lập thứ tự deprovision để ngừng traffic, thu hồi quyền và xóa tài nguyên an toàn.
- Tự động hóa cleanup theo cách idempotent, có audit và có khả năng phát hiện tài nguyên mồ côi.

## 1. Môi trường cũng cần được quản lý vòng đời

Môi trường triển khai là tập hợp tài nguyên và cấu hình được tổ chức để chạy, kiểm thử hoặc xác minh một ứng dụng. Tùy mục tiêu, một môi trường có thể bao gồm compute, container cluster, namespace, database, storage, network, DNS, certificate, secret, queue, cache, load balancer và các dịch vụ phụ trợ.

Mỗi môi trường nên có một mục đích rõ ràng. Ví dụ:

- Môi trường integration kiểm tra tương tác giữa nhiều thành phần.
- Môi trường staging mô phỏng gần production để kiểm thử chấp nhận và xác minh phát hành.
- Môi trường preview được tạo cho một pull request hoặc nhánh tính năng.
- Môi trường performance phục vụ kiểm tra tải trong một khoảng thời gian xác định.
- Môi trường production phục vụ người dùng và có yêu cầu cao về tính sẵn sàng, bảo mật, dữ liệu và thay đổi.

Môi trường không tự biến mất khi công việc kết thúc. Nếu quy trình không ghi nhận owner và ngày hết hạn, tài nguyên có thể tồn tại vô thời hạn dù không còn người sử dụng.

Quản lý vòng đời môi trường cần trả lời được bốn câu hỏi:

1. **Môi trường này tồn tại để làm gì?** Mục đích phải gắn với service, nhánh công việc, đợt kiểm thử hoặc yêu cầu vận hành.
2. **Ai chịu trách nhiệm?** Phải có owner có thể liên hệ và có quyền quyết định gia hạn hoặc thu hồi.
3. **Khi nào cần xem xét hoặc hết hạn?** Môi trường cần TTL, lease hoặc lịch review phù hợp.
4. **Thu hồi như thế nào?** Phải biết tài nguyên nào sẽ bị xóa, dữ liệu nào cần giữ, quyền nào cần thu hồi và cách xác minh cleanup.

## 2. Phân loại môi trường theo thời gian tồn tại

Không phải môi trường nào cũng có cùng chính sách thời hạn.

| Loại môi trường | Mục đích | Vòng đời thường gặp | Chính sách thời hạn |
|---|---|---|---|
| Local development | Phát triển trên máy cá nhân | Tạo và xóa theo nhu cầu của developer | Do người dùng quản lý; tài nguyên dùng chung cần có giới hạn |
| Shared integration | Kiểm tra tích hợp của nhiều nhóm | Tồn tại liên tục trong một giai đoạn dự án | Có owner cấp nhóm và lịch review định kỳ |
| Preview/ephemeral | Xem xét thay đổi theo PR hoặc branch | Tạo tự động khi mở PR, xóa khi PR đóng hoặc hết TTL | TTL ngắn và tự động cleanup |
| Test/performance | Kiểm thử chức năng, tải hoặc độ bền | Tạo cho một đợt kiểm thử | Có thời điểm bắt đầu/kết thúc và quy trình gia hạn |
| Staging/pre-production | Kiểm tra gần production và chuẩn bị phát hành | Thường tồn tại lâu hơn preview | Owner cấp service, review định kỳ, hạn chế tự động xóa |
| Production | Phục vụ người dùng thật | Tồn tại lâu dài và thay đổi có kiểm soát | Không dùng TTL ngắn kiểu preview; quản lý theo chính sách vận hành và phê duyệt |

Có thể chia môi trường thành ba nhóm vận hành:

- **Long-lived environment:** tồn tại ổn định, có lịch bảo trì và owner thường trực.
- **Shared environment:** được nhiều nhóm dùng chung, cần lịch sử dụng, quy tắc tránh xung đột và người điều phối.
- **Ephemeral environment:** được tạo cho một mục tiêu ngắn hạn và phải có điều kiện kết thúc rõ ràng.

Một môi trường ephemeral vẫn cần quản lý đầy đủ. Nó có thể có database, secret, DNS và dữ liệu thử nghiệm riêng. Việc tồn tại trong thời gian ngắn không làm giảm yêu cầu kiểm soát quyền truy cập hay bảo vệ dữ liệu.

## 3. Chủ sở hữu môi trường và trách nhiệm

Owner là người hoặc nhóm chịu trách nhiệm bảo đảm môi trường có mục đích hợp lệ, được duy trì đúng thời hạn và được thu hồi khi không còn cần thiết. Owner không nhất thiết là người trực tiếp tạo tài nguyên.

Có thể phân chia trách nhiệm như sau:

| Vai trò | Trách nhiệm chính |
|---|---|
| Environment owner | Chịu trách nhiệm tổng thể về mục đích, thời hạn, gia hạn, bàn giao và yêu cầu cleanup |
| Service owner | Xác nhận ứng dụng và dependency có thể ngừng hoặc chuyển khỏi môi trường |
| Platform team | Cung cấp cơ chế tạo, inventory, TTL controller, cleanup và guardrail |
| Security/IAM owner | Quản lý quyền, danh tính, secret, certificate và xác nhận thu hồi |
| Data owner | Xác định dữ liệu nào được phép lưu, cần archive hay phải xóa |
| Cost owner | Theo dõi chi phí và phân bổ chi phí cho nhóm hoặc dự án |
| Approver | Phê duyệt ngoại lệ, gia hạn dài hạn hoặc thao tác có ảnh hưởng lớn |

Với môi trường nhỏ, một nhóm có thể đảm nhiệm nhiều vai trò. Tuy vậy, trách nhiệm cuối cùng phải rõ ràng. Một địa chỉ email nhóm hoặc mã team có thể được dùng làm owner dự phòng, nhưng nên có một cá nhân hoặc vai trò trực tiếp chịu trách nhiệm xử lý cảnh báo.

Không nên tạo môi trường mà không có owner. Nếu người tạo rời dự án hoặc tài khoản bị vô hiệu hóa, owner cấp nhóm giúp duy trì khả năng quản lý và thu hồi.

### 3.1. Owner chịu trách nhiệm điều gì?

Owner cần:

- Khai báo mục đích và phạm vi môi trường.
- Xác nhận môi trường dùng dữ liệu và dịch vụ phụ thuộc nào.
- Đặt thời hạn ban đầu và gia hạn khi có lý do.
- Theo dõi cảnh báo hết hạn và cleanup failure.
- Bàn giao ownership khi chuyển nhóm hoặc kết thúc dự án.
- Xác nhận dữ liệu cần giữ, xóa hoặc archive.
- Phối hợp với platform và security để thu hồi quyền và credential.
- Xác nhận môi trường đã được thu hồi hoặc ghi nhận ngoại lệ còn tồn tại.

## 4. Metadata và inventory của môi trường

Một nền tảng không thể tự quản lý thời hạn nếu không biết môi trường nào đang tồn tại và ai sở hữu nó. Vì vậy, mỗi môi trường cần có metadata thống nhất và một inventory có thể truy vấn.

Các trường metadata hữu ích:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| environment_id | Định danh duy nhất | preview-checkout-pr-482 |
| environment_type | Phân loại môi trường | preview, staging, production |
| service | Dịch vụ hoặc ứng dụng | checkout-api |
| owner | Người hoặc nhóm chịu trách nhiệm | team-checkout |
| purpose | Mục đích tồn tại | review pull request 482 |
| created_at | Thời điểm tạo | 2026-12-02T09:00:00Z |
| expires_at | Thời điểm hết hạn | 2026-12-05T09:00:00Z |
| ttl | Thời lượng được cấp | 72h |
| source_ref | Nhánh, commit hoặc PR liên quan | pull/482 |
| cost_center | Nhóm chịu chi phí | product-checkout |
| data_classification | Phân loại dữ liệu | synthetic-only |
| cleanup_policy | Chính sách thu hồi | preview-standard |
| status | Trạng thái vòng đời | active |
| dependencies | Tài nguyên liên quan | database, DNS, secret, queue |

Ví dụ metadata rút gọn:

~~~yaml
environment:
  id: preview-checkout-pr-482
  type: preview
  service: checkout-api
  owner:
    team: team-checkout
    contact: checkout-oncall
  purpose: review pull request 482
  source:
    ref: pull/482
    commit: 4b7e2a1
  lifecycle:
    created_at: 2026-12-02T09:00:00Z
    expires_at: 2026-12-05T09:00:00Z
    ttl: 72h
    cleanup_policy: preview-standard
  data:
    classification: synthetic-only
  cost_center: product-checkout
~~~

Metadata cần được gắn vào tài nguyên hoặc liên kết với inventory tập trung. Nếu chỉ lưu ở một ticket hoặc tin nhắn, hệ thống cleanup khó xác định tài nguyên thuộc môi trường nào. Với cloud resource, nên dùng tag hoặc label chuẩn hóa như environment_id, owner, service, expires_at và managed_by.

Inventory cần hỗ trợ truy vấn ngược: từ environment ID tìm được toàn bộ tài nguyên; từ một tài nguyên có thể xác định môi trường và owner của nó. Đây là điều kiện quan trọng để tránh xóa sót hoặc xóa nhầm.

## 5. TTL, lease và thời hạn review

**TTL (Time To Live)** là khoảng thời gian một tài nguyên hoặc môi trường được phép tồn tại trước khi hết hạn. **Lease** là quyền sử dụng có thời hạn; muốn tiếp tục sử dụng, owner cần gia hạn lease theo chính sách. **Review date** là thời điểm phải xem xét lại nhu cầu tồn tại, ngay cả khi môi trường chưa bị tự động xóa.

Ba khái niệm này có thể phối hợp:

- TTL xác định thời điểm hết hạn tự động.
- Lease yêu cầu owner xác nhận tiếp tục sử dụng.
- Review date tạo điểm kiểm tra định kỳ cho môi trường tồn tại lâu dài.

Ví dụ thời hạn minh họa:

| Loại môi trường | TTL hoặc review đề xuất | Ghi chú |
|---|---|---|
| Preview theo PR | 48–72 giờ sau khi tạo hoặc theo trạng thái PR | Có thể cleanup ngay khi PR đóng nếu không còn nhu cầu |
| Test ngắn hạn | 3–7 ngày | Gia hạn theo từng đợt kiểm thử |
| Performance test | Theo cửa sổ kiểm thử, ví dụ 1–3 ngày | Cần kế hoạch dữ liệu và tải riêng |
| Shared integration | Review mỗi 14–30 ngày | Gia hạn theo owner cấp nhóm |
| Staging | Review mỗi 30–90 ngày | Có thể gắn với lịch phát hành |
| Production | Review theo lịch vận hành và governance | Không tự động xóa chỉ vì một TTL ngắn hết hạn |

Các khoảng thời gian trên chỉ là ví dụ để thiết kế policy; tổ chức cần điều chỉnh theo chu kỳ phát triển, yêu cầu tuân thủ, chi phí và mức độ quan trọng của dịch vụ.

Không nên chỉ dựa vào trạng thái “không có request gần đây” để kết luận môi trường không còn cần thiết. Một môi trường có thể đang chờ kiểm thử thủ công, chờ phê duyệt hoặc được giữ để điều tra sự cố. TTL và review cần dựa trên mục đích, trạng thái công việc và owner.

## 6. Vòng đời trạng thái của môi trường

Quản lý môi trường hiệu quả cần có trạng thái rõ ràng để con người và automation cùng hiểu bước tiếp theo.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> Active
    Provisioning --> Failed
    Active --> RenewalPending: gần hết hạn
    RenewalPending --> Active: được gia hạn
    RenewalPending --> Expiring: không gia hạn
    Active --> Expiring: PR đóng hoặc hết TTL
    Expiring --> CleanupPending: qua thời gian cảnh báo
    CleanupPending --> Cleaning
    Cleaning --> Retired: cleanup xác minh đạt
    Cleaning --> CleanupFailed: có bước lỗi
    CleanupFailed --> Cleaning: retry hoặc xử lý thủ công
    Failed --> Retired: xóa tài nguyên tạo dở
    Retired --> [*]
~~~

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Requested | Có yêu cầu tạo môi trường | Xác minh owner, purpose và policy |
| Provisioning | Đang tạo tài nguyên | Ghi inventory và theo dõi tiến trình |
| Active | Có thể sử dụng | Theo dõi TTL, chi phí và sức khỏe |
| RenewalPending | Sắp hết hạn, chờ quyết định | Gửi cảnh báo và yêu cầu owner phản hồi |
| Expiring | Đã đến hạn hoặc có điều kiện kết thúc | Dừng nhận công việc mới và chuẩn bị cleanup |
| CleanupPending | Đã qua bước xác nhận cuối | Chạy pre-cleanup checks |
| Cleaning | Đang thu hồi tài nguyên | Thực hiện từng bước theo dependency |
| CleanupFailed | Một hoặc nhiều bước cleanup thất bại | Retry có giới hạn hoặc chuyển xử lý thủ công |
| Retired | Môi trường đã được thu hồi và xác minh | Lưu audit record theo retention policy |
| Failed | Provisioning không hoàn tất | Thu hồi tài nguyên tạo dở |

Không nên chuyển thẳng từ Active sang Retired mà không có sự kiện trung gian. Các trạng thái giúp xác định tài nguyên đã ngừng nhận traffic chưa, secret đã bị thu hồi chưa và cleanup còn bước nào chưa hoàn thành.

## 7. Tạo môi trường với ownership và thời hạn ngay từ đầu

Quy trình tạo môi trường nên yêu cầu metadata trước khi provision. Điều này giúp tài nguyên được quản lý ngay từ lúc xuất hiện.

Một luồng provisioning điển hình:

1. Nhận yêu cầu tạo môi trường hoặc sự kiện mở PR.
2. Xác minh người yêu cầu có quyền và owner hợp lệ.
3. Kiểm tra purpose, environment type, TTL và cleanup policy.
4. Tạo environment ID duy nhất.
5. Provision compute, network, storage, database và dependency theo template.
6. Gắn tag/label và ghi từng tài nguyên vào inventory.
7. Cấp identity và secret reference với quyền tối thiểu.
8. Tạo DNS, certificate và route nếu cần.
9. Chạy health check và smoke test.
10. Đánh dấu Active, ghi expires_at và gửi thông tin cho owner.

Mọi tài nguyên cần được liên kết với environment ID. Nếu một resource không thể gắn tag trực tiếp, inventory phải lưu quan hệ giữa resource ID và environment ID.

Không nên cho phép pipeline tạo tài nguyên trước rồi mới bổ sung owner và TTL sau. Nếu pipeline bị dừng giữa chừng, tài nguyên mồ côi có thể tồn tại mà không có metadata để cleanup.

## 8. Gia hạn và chuyển giao ownership

Gia hạn là quyết định tiếp tục giữ môi trường sau thời hạn dự kiến. Nó cần lý do và dấu vết, đặc biệt khi môi trường có chi phí hoặc chứa dữ liệu quan trọng.

Một yêu cầu gia hạn nên có:

- Environment ID và owner hiện tại.
- Lý do cần tiếp tục sử dụng.
- Công việc hoặc đợt kiểm thử còn phụ thuộc.
- Thời hạn mới được đề xuất.
- Tác động chi phí và dữ liệu.
- Người phê duyệt nếu policy yêu cầu.

Không nên gia hạn vô thời hạn bằng cách tự động cộng thêm TTL mỗi khi có hoạt động bất kỳ. Việc gia hạn cần có giới hạn hoặc chu kỳ review để tránh môi trường tạm thời biến thành tài nguyên vĩnh viễn không có governance.

Khi owner rời nhóm hoặc dự án chuyển giao, cần cập nhật owner trước khi tài khoản cũ bị vô hiệu hóa. Việc bàn giao cần chuyển cả trách nhiệm vận hành, quyền truy cập phù hợp, thông tin dependency, lịch review và các ngoại lệ đang mở.

Nếu không xác định được owner, môi trường cần được đánh dấu orphaned-owner và chuyển cho owner cấp nhóm hoặc platform team xử lý theo quy trình. Không nên xóa ngay một môi trường chỉ vì trường owner không còn hợp lệ; cần đánh giá mục đích và dependency trước.

## 9. Cảnh báo hết hạn và thời gian ân hạn

TTL controller hoặc lifecycle automation cần thông báo trước khi môi trường hết hạn. Cảnh báo giúp owner có cơ hội gia hạn, bàn giao hoặc chuẩn bị dữ liệu cần giữ.

Một chính sách mẫu cho môi trường preview có thể là:

- Trước 24 giờ: gửi cảnh báo đầu tiên cho owner.
- Trước 1 giờ: gửi nhắc nhở và đánh dấu RenewalPending.
- Đến thời điểm hết hạn: chuyển sang Expiring, ngừng nhận thay đổi mới.
- Sau thời gian ân hạn ngắn: bắt đầu CleanupPending nếu không có gia hạn hợp lệ.
- Sau cleanup: xác minh và ghi nhận Retired.

Thời gian cụ thể phải phù hợp với loại môi trường. Môi trường test có thể cần thời gian ân hạn dài hơn preview; production phải tuân theo quy trình thay đổi và decommission riêng.

Cảnh báo nên chứa environment ID, purpose, owner, expires_at, chi phí ước tính nếu có, các dependency quan trọng và đường dẫn đến hành động gia hạn hoặc xác nhận thu hồi. Không đưa secret hoặc thông tin nhạy cảm vào thông báo.

Nếu owner không phản hồi, automation chỉ được tiếp tục khi policy đã định nghĩa rõ điều kiện. Với tài nguyên có nguy cơ ảnh hưởng production, dữ liệu cần giữ hoặc legal hold, phải có bước kiểm tra và phê duyệt phù hợp.

## 10. Quy trình thu hồi môi trường an toàn

Thu hồi môi trường (deprovision hoặc teardown) là quá trình dừng sử dụng và xóa các tài nguyên không còn cần thiết. Đây là một thay đổi có thể gây mất dữ liệu hoặc gián đoạn nếu thực hiện sai thứ tự.

Một quy trình an toàn thường gồm các giai đoạn:

1. **Xác nhận phạm vi.** Đối chiếu environment ID, owner, loại môi trường, tài nguyên và cleanup policy. Kiểm tra không có legal hold, incident hold hoặc dependency đang hoạt động.
2. **Ngừng nhận công việc mới.** Dừng pipeline tạo deployment mới, đóng preview route hoặc khóa thao tác cập nhật.
3. **Drain traffic.** Gỡ route hoặc đưa traffic về nơi khác; chờ request và connection đang chạy hoàn tất theo thời gian drain.
4. **Dừng workload.** Scale workload về 0 hoặc dừng instance, worker, scheduled job và consumer.
5. **Bảo toàn dữ liệu được phép giữ.** Archive log, test report hoặc snapshot theo retention policy; không tự động sao chép dữ liệu nhạy cảm sang nơi lưu trữ không được phê duyệt.
6. **Thu hồi quyền và credential.** Revoke workload identity, token, certificate, access grant và secret liên quan.
7. **Xóa tài nguyên tạm thời.** Xóa compute, container namespace, ephemeral volume, load balancer, IP, DNS record, queue, cache và resource khác theo dependency.
8. **Xử lý storage và dữ liệu.** Xóa dữ liệu thử nghiệm hoặc giữ snapshot theo chính sách đã được phê duyệt; xác minh cả bản sao và volume phụ.
9. **Kiểm tra tài nguyên còn sót.** Đối chiếu inventory với cloud account, cluster và hệ thống bên ngoài.
10. **Ghi audit và xác nhận Retired.** Lưu người hoặc automation thực hiện, thời điểm, tài nguyên đã xóa, ngoại lệ và kết quả xác minh.

Thứ tự chính xác phụ thuộc kiến trúc. Điểm cốt lõi là phải ngừng traffic và workload trước khi xóa backend, xử lý quyền truy cập trước khi tài nguyên bị bỏ quên, đồng thời bảo toàn dữ liệu theo chính sách trước khi xóa storage.

## 11. Thu hồi quyền, secret và các tích hợp bên ngoài

Xóa VM hoặc namespace chưa chắc đã thu hồi toàn bộ quyền truy cập. Môi trường có thể đã tạo ra các credential hoặc tích hợp độc lập với compute.

Cần kiểm tra các nhóm sau:

| Tài nguyên bảo mật | Hành động khi thu hồi |
|---|---|
| Workload identity/service account | Vô hiệu hóa hoặc xóa identity gắn với môi trường |
| IAM role và policy binding | Gỡ quyền được cấp riêng cho môi trường |
| API token và database credential | Revoke hoặc rotate; xác minh token cũ không còn dùng được |
| Secret manager entry | Thu hồi quyền đọc, xóa hoặc đánh dấu retired theo retention |
| TLS certificate | Revoke hoặc xóa khi không còn cần; kiểm tra certificate renewal |
| SSH key và access grant | Gỡ key, account và quyền truy cập tạm thời |
| DNS và public endpoint | Gỡ route hoặc record để tránh trỏ đến tài nguyên đã xóa |
| Webhook và callback | Xóa endpoint đăng ký và secret xác thực tương ứng |
| Registry credential | Thu hồi quyền pull/push được cấp riêng cho môi trường |

Credential dùng chung với môi trường khác không được xóa hoặc rotate một cách tùy tiện. Trước khi thu hồi, cần xác định phạm vi sử dụng và owner của credential. Nếu credential đã bị chia sẻ ngoài dự kiến, cần thực hiện quy trình incident và rotate có kiểm soát.

Không nên xem việc xóa secret object là đủ nếu token đã được cấp ra bên ngoài hoặc đã được cache ở một hệ thống khác. Cần revoke credential tại hệ thống phát hành và kiểm tra quyền truy cập thực tế.

## 12. Dữ liệu, snapshot và chính sách lưu giữ

Môi trường tạm thời có thể chứa dữ liệu kiểm thử, log, report, snapshot và file người dùng tải lên. Cleanup phải phân loại dữ liệu trước khi xóa.

Có thể phân thành:

- **Synthetic test data:** dữ liệu giả lập được tạo riêng cho kiểm thử; thường có thể xóa cùng môi trường.
- **Derived test artifacts:** kết quả test, benchmark, log và report; có thể cần giữ trong một khoảng thời gian để audit hoặc so sánh.
- **Copied production data:** dữ liệu được lấy từ production; phải tuân thủ phân loại dữ liệu, masking, encryption, access control và retention policy.
- **Business records:** dữ liệu nghiệp vụ thật; không được xóa chỉ vì môi trường ứng dụng đã hết hạn.
- **Backup và snapshot:** cần xác định owner, mục đích, retention và cách xóa sau khi hết hạn.

Nếu cần snapshot trước khi thu hồi, snapshot phải có metadata về môi trường nguồn, thời điểm, phân loại dữ liệu, quyền truy cập và ngày hết hạn. Snapshot không nên trở thành bản sao tồn tại vô thời hạn sau khi môi trường gốc đã bị xóa.

Với dữ liệu nhạy cảm, chỉ nên sử dụng dữ liệu synthetic hoặc bản sao đã được masking theo chính sách. Không nên dùng bản dump production nguyên trạng cho preview environment. Khi cleanup, cần xác minh dữ liệu trong database, object storage, volume, cache, queue và backup theo phạm vi policy.

## 13. Tự động hóa cleanup có kiểm soát

Cleanup automation giúp thu hồi hàng trăm môi trường tạm thời mà không cần thao tác thủ công. Tuy nhiên, automation phải được thiết kế để không xóa nhầm tài nguyên dùng chung hoặc production.

Các thành phần thường có:

- **Environment registry:** lưu metadata, owner, expires_at, status và inventory.
- **TTL controller:** tìm môi trường sắp hết hạn hoặc đã quá hạn.
- **Notification service:** gửi cảnh báo và xử lý yêu cầu gia hạn.
- **Cleanup orchestrator:** thực hiện teardown theo dependency graph.
- **Policy engine:** kiểm tra loại môi trường, account, tag, approval và legal hold.
- **Audit store:** lưu các sự kiện provisioning, renewal, cleanup và kết quả.

Cleanup cần có tính idempotent. Nếu job chạy lại sau khi một bước đã hoàn tất, nó phải nhận biết tài nguyên đã được xóa và tiếp tục an toàn. Các lỗi tạm thời như API timeout có thể retry với backoff; lỗi quyền hoặc dependency chưa được giải quyết cần được đưa vào trạng thái CleanupFailed để xử lý.

Một quy trình tự động không nên dùng lệnh xóa theo wildcard rộng hoặc chỉ dựa vào tên tài nguyên. Nó phải đối chiếu environment ID, account/project, owner và resource inventory trước khi xóa.

~~~mermaid
flowchart TD
    A["TTL controller quét inventory"] --> B{"Môi trường hết hạn?"}
    B -->|Không| A
    B -->|Có| C["Gửi cảnh báo và kiểm tra gia hạn"]
    C --> D{"Gia hạn hợp lệ?"}
    D -->|Có| E["Cập nhật expires_at và audit"]
    E --> A
    D -->|Không| F["Policy và pre-cleanup checks"]
    F --> G{"Được phép thu hồi?"}
    G -->|Không| H["Giữ lại, mở exception và báo owner"]
    G -->|Có| I["Drain traffic và dừng workload"]
    I --> J["Thu hồi identity, secret và quyền"]
    J --> K["Xóa tài nguyên theo dependency"]
    K --> L["Đối chiếu inventory và cloud resources"]
    L --> M{"Cleanup đầy đủ?"}
    M -->|Không| N["CleanupFailed và retry có kiểm soát"]
    N --> K
    M -->|Có| O["Ghi audit, đánh dấu Retired"]
~~~

Automation cần có dry-run hoặc kế hoạch trước khi xóa đối với loại tài nguyên có ảnh hưởng lớn. Nên có deny rule bảo vệ production, shared infrastructure và resource không có environment ID hợp lệ.

## 14. Xử lý ngoại lệ và môi trường không thể thu hồi tự động

Không phải môi trường nào cũng nên bị xóa ngay khi hết hạn. Một số trường hợp cần giữ lại:

- Đang phục vụ kiểm thử chấp nhận hoặc performance test đã được phê duyệt.
- Đang được dùng để điều tra incident hoặc tái hiện lỗi.
- Có snapshot hoặc dữ liệu đang chờ xác nhận retention.
- Có legal hold hoặc yêu cầu audit.
- Đang phục vụ một đợt phát hành cần hoàn tất.
- Có dependency được chia sẻ với một môi trường khác.

Ngoại lệ cần có owner, lý do, phạm vi, người phê duyệt và ngày review mới. Không nên dùng một nhãn “do not delete” vô thời hạn mà không có hạn xem xét.

Nếu cleanup thất bại, môi trường phải chuyển sang trạng thái rõ ràng như CleanupFailed. Hệ thống cần lưu bước cuối thành công, bước lỗi, resource ID và nguyên nhân. Người xử lý có thể sửa quyền hoặc dependency rồi chạy lại cleanup từ checkpoint phù hợp.

Khi chuyển ownership, không nên thay owner metadata một cách im lặng. Cần ghi lại owner cũ, owner mới, thời điểm chuyển giao và xác nhận tiếp nhận. Điều này giúp tránh tình trạng một nhóm nghĩ nhóm khác đang chịu trách nhiệm.

## 15. Ví dụ: preview environment cho một pull request

Một developer mở pull request 482 để thay đổi checkout API. Pipeline tạo preview environment riêng để reviewer kiểm tra giao diện và API trước khi merge.

**Khi tạo:**

- Pipeline xác thực PR và owner là team-checkout.
- Tạo environment ID preview-checkout-pr-482.
- Ghi source commit, purpose, owner và expires_at sau 72 giờ.
- Tạo namespace, database test, service, route và secret reference riêng.
- Chỉ nạp synthetic data; không sao chép dữ liệu production chưa masking.
- Gắn environment ID vào mọi resource và ghi vào inventory.
- Chạy smoke test rồi thông báo URL preview cho reviewer.

**Trong thời gian sử dụng:**

- TTL controller gửi cảnh báo trước khi hết hạn.
- Nếu PR vẫn mở và reviewer cần thêm thời gian, owner gửi yêu cầu gia hạn kèm lý do.
- Hệ thống cập nhật expires_at sau khi policy chấp thuận và lưu audit event.
- Nếu PR được merge hoặc đóng, pipeline phát sự kiện cleanup sớm.

**Khi thu hồi:**

- Ngừng route preview và drain request đang chạy.
- Dừng workload, worker và job liên quan.
- Revoke identity và credential riêng của preview.
- Xóa database test, namespace, volume tạm, load balancer hoặc route riêng.
- Xóa DNS và certificate nếu được tạo riêng cho preview.
- Kiểm tra registry/inventory để tìm resource còn sót.
- Lưu test report theo retention policy rồi đánh dấu environment Retired.

Nếu bước xóa database thất bại vì thiếu quyền, cleanup không được báo thành công. Environment chuyển sang CleanupFailed, ghi lại resource ID và gửi cảnh báo cho owner/platform team. Sau khi sửa quyền, job có thể chạy lại mà không tạo lại hoặc xóa nhầm các tài nguyên đã được xử lý.

## 16. Đo lường hiệu quả quản lý vòng đời môi trường

Một quy trình có thể được đánh giá bằng các chỉ số:

| Chỉ số | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Environments without owner | Số môi trường thiếu owner hợp lệ | Môi trường không có người nhận cảnh báo |
| Expired but active | Môi trường đã quá hạn nhưng vẫn tồn tại | TTL controller hoặc owner workflow không hoạt động |
| Cleanup success rate | Tỷ lệ cleanup hoàn tất đúng quy trình | Nhiều job chuyển CleanupFailed |
| Cleanup duration | Thời gian từ khi bắt đầu đến khi xác minh thu hồi | Cleanup chậm làm tăng chi phí |
| Orphaned resources | Tài nguyên không còn liên kết với environment inventory | Có thể phát sinh chi phí hoặc rủi ro bảo mật |
| Extension rate | Tỷ lệ môi trường cần gia hạn | TTL mặc định có thể quá ngắn hoặc môi trường không được quản lý đúng |
| Cost per environment | Chi phí theo môi trường hoặc nhóm | Tài nguyên lớn bị giữ lại sau khi hết nhu cầu |
| Credential revocation lag | Thời gian từ khi thu hồi đến khi credential bị vô hiệu hóa | Secret hoặc token có thể tiếp tục được sử dụng |

Không nên tối ưu chỉ số cleanup speed bằng cách xóa nhanh nhất. Một cleanup nhanh nhưng làm mất dữ liệu cần giữ hoặc ngắt dịch vụ đang dùng là thất bại. Cần đánh giá cùng lúc độ đầy đủ, độ an toàn, thời gian xử lý và khả năng truy vết.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Tạo môi trường không có owner | Không ai nhận cảnh báo hoặc quyết định gia hạn | Bắt buộc owner và owner cấp nhóm |
| Không ghi expires_at | Tài nguyên tạm thời tồn tại vô thời hạn | Dùng TTL hoặc review date ngay khi tạo |
| Gia hạn tự động không giới hạn | Môi trường tạm biến thành tài nguyên lâu dài | Yêu cầu lý do và giới hạn chu kỳ gia hạn |
| Dựa vào inactivity để xóa | Xóa môi trường đang chờ kiểm thử hoặc điều tra | Kết hợp TTL, trạng thái công việc và xác nhận owner |
| Xóa compute nhưng quên secret và DNS | Credential hoặc endpoint vẫn tồn tại | Cleanup theo inventory và dependency graph |
| Xóa storage trước khi xác nhận retention | Mất dữ liệu hoặc bằng chứng cần giữ | Phân loại và phê duyệt dữ liệu trước khi xóa |
| Dùng wildcard để cleanup | Có thể xóa nhầm tài nguyên dùng chung hoặc production | Đối chiếu environment ID và resource inventory |
| Không hỗ trợ retry | Cleanup lỗi giữa chừng để lại tài nguyên mồ côi | Idempotent cleanup và checkpoint |
| Không ghi audit | Khó xác định ai xóa gì và khi nào | Lưu lifecycle event và kết quả |
| Không thu hồi credential | Quyền truy cập cũ vẫn còn sau khi môi trường biến mất | Revoke/rotate và xác minh quyền |
| Bỏ qua ngoại lệ | Môi trường đang điều tra incident có thể bị xóa | Legal/incident hold và approval có thời hạn |

## 18. Checklist quản lý và thu hồi môi trường

### Khi tạo môi trường

- [ ] Có environment ID duy nhất.
- [ ] Có loại môi trường và mục đích rõ ràng.
- [ ] Có owner cá nhân hoặc nhóm chịu trách nhiệm.
- [ ] Có created_at, expires_at hoặc review date.
- [ ] Có cost center và cleanup policy.
- [ ] Tài nguyên được gắn tag/label và ghi vào inventory.
- [ ] Data classification và nguồn dữ liệu được xác định.
- [ ] Identity, secret và network access tuân theo least privilege.

### Khi sử dụng và gia hạn

- [ ] Owner nhận cảnh báo trước khi hết hạn.
- [ ] Gia hạn có lý do, thời hạn mới và audit event.
- [ ] Ownership được bàn giao khi thay đổi nhóm.
- [ ] Ngoại lệ có approver và ngày review.
- [ ] Chi phí và tài nguyên được theo dõi.

### Khi thu hồi

- [ ] Xác minh environment ID, owner và phạm vi resource.
- [ ] Kiểm tra dependency, incident hold và retention.
- [ ] Dừng nhận công việc mới và drain traffic.
- [ ] Dừng workload, worker và scheduled job.
- [ ] Archive dữ liệu được phép giữ.
- [ ] Revoke identity, token, secret, certificate và IAM grants.
- [ ] Xóa compute, network, DNS, storage và dependency riêng.
- [ ] Đối chiếu inventory để phát hiện tài nguyên mồ côi.
- [ ] Retry hoặc xử lý thủ công mọi bước cleanup thất bại.
- [ ] Lưu audit và chỉ đánh dấu Retired khi xác minh đầy đủ.

## 19. Kết luận

Mỗi môi trường triển khai cần có mục đích, owner, thời hạn và quy trình kết thúc rõ ràng. TTL và lease giúp xác định thời điểm cần review hoặc thu hồi; inventory và metadata liên kết tài nguyên với owner; automation thực hiện cảnh báo, gia hạn và cleanup theo thứ tự có kiểm soát.

Thu hồi môi trường không chỉ là xóa máy chủ hoặc namespace. Quy trình cần ngừng traffic, dừng workload, bảo toàn dữ liệu theo retention policy, thu hồi identity và credential, xóa các dependency liên quan, rồi đối chiếu để chắc chắn không còn tài nguyên mồ côi. Khi mỗi bước có owner, policy và audit record, tổ chức có thể giảm chi phí và bề mặt tấn công mà vẫn bảo vệ dữ liệu cũng như dịch vụ đang hoạt động.
