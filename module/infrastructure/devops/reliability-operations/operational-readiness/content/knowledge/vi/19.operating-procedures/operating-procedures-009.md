# Quản lý phiên bản, người sở hữu và ngày kiểm chứng hướng dẫn

Một runbook có thể được viết rất đầy đủ nhưng vẫn gây rủi ro nếu mô tả phiên bản hệ thống đã cũ, trỏ tới dashboard không còn tồn tại hoặc yêu cầu một quyền mà đội trực không còn được cấp. Khi sự cố xảy ra, người vận hành thường làm theo hướng dẫn dưới áp lực thời gian. Nếu không biết tài liệu nào là bản chính thức, ai chịu trách nhiệm và lần cuối quy trình được kiểm chứng khi nào, đội ngũ có thể thực hiện sai thao tác hoặc mất thời gian tìm người xác nhận.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Quản lý phiên bản, người sở hữu và ngày kiểm chứng giúp bảo đảm hướng dẫn vận hành phản ánh hệ thống đang chạy, có người duy trì và đã được xác minh trong điều kiện phù hợp. Đây là một phần của việc chứng minh dịch vụ có thể được bàn giao và vận hành an toàn.

Bài học này hướng dẫn cách quản lý vòng đời tài liệu vận hành, thiết kế metadata, phân biệt owner/reviewer/approver, áp dụng versioning và change history, xác định ngày kiểm chứng và hạn review, kích hoạt rà soát khi hệ thống thay đổi, kiểm thử nội dung runbook, xử lý tài liệu lỗi thời và lưu bằng chứng cho Operational Readiness Review (ORR).

## 1. Vì sao hướng dẫn vận hành cần được quản lý như một tài sản

Hướng dẫn vận hành không chỉ là tài liệu tham khảo. Runbook có thể hướng dẫn restart service, chuyển traffic, thu hồi quyền, phục hồi database, replay message hoặc thực hiện một thao tác có tác động tới production. Một sai sót nhỏ về tên resource, thứ tự bước hoặc điều kiện dừng có thể gây gián đoạn hoặc làm mất dữ liệu.

Các rủi ro phổ biến khi tài liệu không được quản lý:

- Người trực mở nhầm bản cũ hoặc bản nháp.
- Tài liệu không ghi rõ service, môi trường hoặc phiên bản áp dụng.
- Owner đã chuyển nhóm hoặc không còn chịu trách nhiệm.
- Không biết ai có quyền phê duyệt thao tác rủi ro cao.
- Hướng dẫn trỏ tới dashboard, alert, secret reference hoặc endpoint đã đổi.
- Lệnh trong runbook không còn phù hợp với phiên bản CLI/API hiện tại.
- Một thay đổi kiến trúc làm thứ tự phục hồi không còn đúng.
- Ngày “cập nhật lần cuối” mới nhưng nội dung chưa được thực thi kiểm chứng.
- Nhiều bản sao trong wiki, repository và ticket mâu thuẫn nhau.
- Tài liệu cũ vẫn xuất hiện trong kết quả tìm kiếm và bị dùng trong incident.

Quản lý tài liệu cần bảo đảm bốn điều:

1. Người dùng tìm được đúng tài liệu chính thức và biết nó áp dụng cho hệ thống nào.
2. Mỗi tài liệu có một owner chịu trách nhiệm về độ chính xác và vòng đời.
3. Phiên bản, lịch sử thay đổi và trạng thái phê duyệt có thể truy vết.
4. Ngày kiểm chứng phản ánh lần gần nhất các bước quan trọng đã được kiểm tra thực tế.

Không nên đánh đồng “đã chỉnh sửa gần đây” với “đã được kiểm chứng gần đây”. Một thay đổi chính tả có thể làm updated date mới nhưng không chứng minh lệnh phục hồi vẫn hoạt động.

## 2. Phân loại tài liệu và mức độ quan trọng

Trước khi đặt lịch review, hãy xác định tài liệu đang hướng dẫn loại công việc nào và hậu quả nếu nội dung sai.

### Nhóm tài liệu vận hành

- Service overview: mục đích, phạm vi, owner, dependency và kiến trúc.
- Runbook: các bước xử lý một tình huống hoặc thao tác cụ thể.
- Playbook: hướng dẫn điều phối một nhóm tình huống hoặc incident.
- Standard operating procedure (SOP): quy trình chuẩn có trình tự và điểm kiểm soát.
- Recovery procedure: backup, restore, disaster recovery và failback.
- Release procedure: triển khai, canary, rollback và xác minh.
- Security procedure: cấp quyền, break-glass, secret rotation và xử lý cảnh báo.
- Monitoring guide: dashboard, alert, SLI/SLO và cách điều tra.
- Escalation/contact guide: vai trò, kênh liên lạc và tuyến hỗ trợ.
- Architecture/dependency reference: sơ đồ, luồng dữ liệu và liên kết tới hệ thống phụ thuộc.

### Phân loại theo tác động

Có thể dùng các mức sau làm khung tham khảo:

| Mức | Đặc điểm | Ví dụ |
|---|---|---|
| Critical | Sai hướng dẫn có thể gây mất dữ liệu, mở rộng sự cố hoặc kéo dài outage nghiêm trọng | Restore database, failover, rollback dữ liệu, break-glass |
| High | Ảnh hưởng lớn tới khả năng khôi phục hoặc chức năng quan trọng | Xử lý queue backlog, thay đổi routing, rotate certificate |
| Standard | Thao tác vận hành thường xuyên với tác động giới hạn | Kiểm tra health, restart worker theo quy trình |
| Reference | Thông tin hỗ trợ tra cứu, ít chứa hành động trực tiếp | Sơ đồ, glossary, mô tả kiến trúc |

Mức phân loại cần dựa trên blast radius, mức độ khó đảo ngược, yêu cầu phê duyệt và tác động nghiệp vụ. Không phải tài liệu dài hoặc phức tạp nào cũng critical; một lệnh ngắn có thể có rủi ro rất cao.

### Gắn tài liệu với dịch vụ và môi trường

Mỗi tài liệu cần chỉ rõ:

- Service hoặc nhóm dịch vụ áp dụng.
- Môi trường: development, staging, production hoặc nhiều môi trường.
- Region/cluster/tenant nếu quy trình chỉ áp dụng cho một phạm vi.
- Phiên bản ứng dụng, schema, nền tảng hoặc công cụ liên quan.
- Điều kiện tiên quyết và giới hạn áp dụng.
- Tài liệu thay thế hoặc tài liệu liên quan.

Một runbook có thể dùng chung cho nhiều phiên bản nếu đã xác nhận tương thích. Nếu các phiên bản có lệnh hoặc hành vi khác nhau, phải ghi rõ phạm vi version hoặc tách nội dung để tránh áp dụng nhầm.

## 3. Thiết kế metadata cho tài liệu

Metadata giúp người đọc đánh giá độ tin cậy trước khi thực hiện một quy trình. Các trường cần có thể khác theo nền tảng quản lý tài liệu, nhưng nên có một schema thống nhất.

### Trường nhận diện

- Document ID ổn định, không đổi khi đổi tiêu đề.
- Tiêu đề mô tả đúng công việc.
- Loại tài liệu: runbook, SOP, playbook, recovery guide hoặc reference.
- Service và môi trường áp dụng.
- Mức độ quan trọng hoặc risk tier.
- Link tới nguồn chuẩn và tài liệu liên quan.

### Trường vòng đời và trách nhiệm

- Version hiện hành.
- Document status: Draft, In Review, Approved, Published, Review Due, Superseded hoặc Retired.
- Accountable owner/team.
- Maintainer hoặc người cập nhật nội dung.
- Technical reviewer và operational reviewer.
- Approver theo mức rủi ro.
- Ngày tạo và ngày cập nhật nội dung.
- Ngày kiểm chứng gần nhất.
- Hạn kiểm chứng tiếp theo.
- Review interval hoặc policy xác định chu kỳ.
- Lịch sử thay đổi và phiên bản thay thế nếu có.

### Phân biệt các mốc thời gian

| Mốc | Ý nghĩa |
|---|---|
| created_at | Ngày tài liệu được tạo lần đầu |
| updated_at | Ngày nội dung được sửa gần nhất |
| approved_at | Ngày phiên bản được phê duyệt |
| published_at | Ngày phiên bản được công bố cho người dùng |
| last_verified_at | Ngày các bước quan trọng được kiểm tra thực tế |
| next_review_due | Hạn cần rà soát hoặc kiểm chứng lại |

Các mốc này không thay thế nhau. Nếu chỉ có một trường last_updated, người đọc không thể biết quy trình đã được chạy thử khi nào.

### Mẫu metadata

~~~yaml
document:
  id: "RUNBOOK-ORDER-RESTORE"
  title: "Khôi phục database dịch vụ đặt hàng"
  type: "runbook"
  service: "order-service"
  environments:
    - "production"
  risk_tier: "critical"
  version: "2.3.0"
  status: "published"
ownership:
  accountable_team: "team-order-platform"
  owner_role: "service-owner"
  maintainer: "on-call-maintainer"
  technical_reviewer: "database-platform"
  operational_reviewer: "sre-on-call"
  approver_role: "service-change-authority"
verification:
  last_verified_at: "2026-11-15"
  verified_by_role: "database-platform"
  verification_method: "staging-restore-exercise"
  evidence_ref: "EXERCISE-2026-11-15"
  next_review_due: "2027-02-15"
  review_interval_days: 90
history:
  created_at: "2026-04-10"
  updated_at: "2026-11-15"
  approved_at: "2026-11-15"
  published_at: "2026-11-15"
  supersedes: "RUNBOOK-ORDER-RESTORE@2.2.0"
~~~

Đây là ví dụ cấu trúc. Thay các placeholder bằng owner, role, reference và ngày thực tế của tổ chức. Không đưa tên cá nhân cố định vào trường owner nếu vai trò hoặc nhóm là định danh bền vững hơn; thông tin người trực hiện tại nên được tra từ hệ thống on-call.

## 4. Phân biệt owner, maintainer, reviewer và approver

Một tài liệu có thể được nhiều người đóng góp, nhưng cần một trách nhiệm cuối cùng rõ ràng. Nếu mọi người đều được coi là owner, khi tài liệu sai sẽ không ai biết ai phải sửa.

### Accountable owner

Owner chịu trách nhiệm cuối cùng về:

- Tài liệu có tồn tại và bao phủ nhu cầu vận hành hay không.
- Nội dung có đúng với service và môi trường được ghi hay không.
- Review và verification có diễn ra đúng hạn không.
- Gap được giao cho người xử lý và theo dõi đến khi đóng.
- Tài liệu lỗi thời được cập nhật, thay thế hoặc retire.

Owner thường là service owner hoặc team sở hữu quy trình. Owner có thể ủy quyền việc viết và kiểm tra, nhưng trách nhiệm về tình trạng tài liệu vẫn phải rõ.

### Maintainer

Maintainer thực hiện công việc thường ngày:

- Cập nhật lệnh, link, screenshot và tham số.
- Sửa nội dung theo thay đổi code hoặc hạ tầng.
- Quản lý pull request và change history.
- Kiểm tra formatting, link và metadata.
- Chuẩn bị tài liệu để reviewer xác nhận.

Maintainer có thể là một thành viên trong nhóm vận hành hoặc nhóm phát triển. Vai trò này không mặc nhiên có quyền phê duyệt thao tác rủi ro cao.

### Reviewer

Reviewer kiểm tra nội dung theo chuyên môn:

- Technical reviewer xác minh lệnh, kiến trúc, dependency và hành vi kỹ thuật.
- Operational reviewer xác minh trình tự, điều kiện tiên quyết, quyền, cảnh báo và khả năng thực hiện bởi người trực.
- Security reviewer tham gia khi tài liệu liên quan quyền đặc biệt, secret, dữ liệu nhạy cảm hoặc bằng chứng.

Tài liệu critical nên có review độc lập với người viết hoặc người trực tiếp thay đổi hệ thống.

### Approver

Approver chấp nhận việc phát hành phiên bản tài liệu theo policy. Với tài liệu reference rủi ro thấp, approval có thể đơn giản. Với restore, failover, data deletion hoặc break-glass, cần approver có thẩm quyền phù hợp.

### Ma trận trách nhiệm tham khảo

| Hoạt động | Owner | Maintainer | Reviewer | Approver |
|---|---|---|---|---|
| Tạo/cập nhật nội dung | Chịu trách nhiệm | Thực hiện | Tư vấn/kiểm tra | Theo risk tier |
| Kiểm tra kỹ thuật | Phối hợp | Chuẩn bị | Xác minh | Nhận kết quả |
| Diễn tập runbook | Chịu trách nhiệm | Hỗ trợ | Quan sát/đánh giá | Phê duyệt nếu cần |
| Xác nhận ngày kiểm chứng | Chịu trách nhiệm | Cập nhật metadata | Xác minh bằng chứng | Theo policy |
| Xử lý tài liệu quá hạn | Theo dõi đến khi đóng | Cập nhật | Review | Chấp nhận ngoại lệ nếu có |
| Retire tài liệu | Đề xuất | Thực hiện | Xác nhận thay thế | Phê duyệt theo policy |

Nếu owner thay đổi nhóm hoặc rời vai trò, phải chuyển giao ownership có xác nhận. Không để một tài liệu critical có owner là một tài khoản đã vô hiệu hóa hoặc một cá nhân không còn chịu trách nhiệm.

## 5. Quản lý phiên bản tài liệu

Version cho biết nội dung nào đang được áp dụng và thay đổi nào đã xảy ra. Một phiên bản cần gắn với trạng thái phê duyệt và ngày hiệu lực.

### Cách đánh số phiên bản

Có thể áp dụng dạng MAJOR.MINOR.PATCH:

- MAJOR: thay đổi đáng kể về quy trình, phạm vi, quyền hoặc thứ tự thao tác khiến người dùng cần đọc lại và có thể phải đào tạo/diễn tập.
- MINOR: bổ sung bước, điều kiện hoặc nhánh xử lý nhưng vẫn giữ tương thích với cách sử dụng hiện tại.
- PATCH: sửa lỗi chính tả, link hoặc diễn đạt không làm thay đổi hành vi vận hành.

Đây là quy ước quản trị tài liệu, không phải quy tắc bắt buộc của mọi hệ thống. Điều quan trọng là tổ chức định nghĩa rõ ý nghĩa và áp dụng nhất quán.

### Khi nào phải tăng version?

Tăng version khi thay đổi nội dung đã công bố và cần phân biệt với bản trước. Ví dụ:

- Thay đổi lệnh, API, endpoint hoặc tên resource.
- Thay đổi thứ tự bước hoặc điều kiện dừng.
- Thêm/xóa quyền cần thiết.
- Thay đổi ngưỡng alert, SLI/SLO hoặc điều kiện escalation.
- Thay đổi quy trình rollback, restore hoặc failover.
- Thay đổi owner hoặc phạm vi áp dụng có ảnh hưởng tới người dùng.
- Bổ sung một nhánh xử lý mới cho lỗi đã gặp.

Không nhất thiết tăng version cho mỗi lần sửa nháp chưa công bố. Tuy nhiên, lịch sử chỉnh sửa và commit vẫn cần được lưu trong hệ thống quản lý nguồn.

### Version tài liệu và version hệ thống

Không nhầm version tài liệu với version ứng dụng. Một runbook version 2.3.0 có thể áp dụng cho nhiều release ứng dụng, nhưng cần ghi rõ dải version đã kiểm chứng.

Nên lưu:

- Application/service version hoặc schema version liên quan.
- Phiên bản CLI/API/tool được dùng trong bước.
- Platform/cluster version nếu hành vi phụ thuộc nền tảng.
- Ngày và môi trường đã kiểm chứng.

Khi hệ thống nâng cấp, owner cần đánh giá tài liệu có còn tương thích. Không tự động giả định tài liệu vẫn đúng chỉ vì nội dung chưa được sửa.

### Change history

Mỗi phiên bản công bố nên có changelog ngắn:

- Version và ngày phát hành.
- Nội dung thay đổi.
- Lý do hoặc change/incident reference.
- Người viết và reviewer/approver theo policy.
- Tác động tới người dùng hoặc thao tác cần chú ý.
- Version trước bị thay thế.

Changelog cần giúp người trực hiểu điều gì khác so với lần trước, không chỉ ghi “updated document”.

## 6. Quản lý trạng thái và nguồn chuẩn

Một tài liệu cần có trạng thái rõ để người dùng biết có được phép làm theo hay không.

### Trạng thái vòng đời

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Draft | Đang soạn | Không dùng làm hướng dẫn production |
| In Review | Đang chờ review | Chưa phải bản được phê duyệt |
| Approved | Đã được phê duyệt | Chờ công bố hoặc tới ngày hiệu lực |
| Published | Bản chính thức hiện hành | Có thể dùng trong phạm vi đã ghi |
| Review Due | Đã tới hạn rà soát | Cần xác minh trước khi tiếp tục tin cậy |
| Superseded | Đã có phiên bản thay thế | Chỉ dùng để tra lịch sử |
| Retired | Không còn áp dụng | Không dùng để thực hiện thao tác |

Trạng thái Review Due không nhất thiết có nghĩa quy trình sai; nó có nghĩa chưa có bằng chứng rà soát đúng hạn. Với tài liệu critical, cần quy định hành động tạm thời cho đến khi xác minh xong.

### Một nguồn chuẩn

Chỉ định một nơi là source of truth cho mỗi tài liệu:

- Repository có version control.
- Knowledge base có workflow approval.
- Hệ thống tài liệu vận hành tập trung.

Nếu có bản render ở portal hoặc bản PDF để đọc nhanh, phải liên kết về source of truth và hiển thị version/status. Tránh chỉnh sửa bản sao độc lập khiến nội dung phân kỳ.

### Tìm kiếm và hiển thị trạng thái

Trang danh mục nên hiển thị tối thiểu:

- Document ID và title.
- Service/environment.
- Owner/team.
- Version và status.
- Last verified date và next review due.
- Risk tier.
- Link tới bản hiện hành.

Kết quả tìm kiếm nên ưu tiên Published và cảnh báo rõ tài liệu Superseded/Retired. Không xóa lịch sử nếu tổ chức cần giữ bằng chứng; hãy đánh dấu trạng thái và link tới phiên bản thay thế.

## 7. Xác định ngày kiểm chứng và chu kỳ review

Ngày kiểm chứng là ngày người có chuyên môn đã xác nhận nội dung quan trọng vẫn hoạt động trong môi trường và phạm vi được ghi. Đây là bằng chứng mạnh hơn ngày sửa nội dung.

### Các mức kiểm tra

- Editorial review: kiểm tra ngôn ngữ, cấu trúc, link và metadata.
- Technical review: kiểm tra lệnh, API, tham số, resource và hành vi kỹ thuật.
- Operational walkthrough: người vận hành đi qua các bước, điều kiện và escalation.
- Rehearsal/exercise: thực thi quy trình trong môi trường test/staging hoặc phạm vi production được phê duyệt.
- Evidence review: xem kết quả lần thực thi gần nhất và xác nhận điều kiện áp dụng chưa thay đổi.

Không phải mọi tài liệu đều cần chạy toàn bộ quy trình production mỗi lần review. Tuy nhiên, cần ghi rõ phương pháp đã dùng và giới hạn của bằng chứng. Một walkthrough không chứng minh restore database đã thực sự thành công.

### Chu kỳ review theo rủi ro

Chu kỳ cần dựa trên:

- Mức độ critical và blast radius.
- Tần suất thay đổi service/tool/platform.
- Độ khó và hậu quả nếu thao tác sai.
- Khả năng phát hiện nội dung lỗi trước khi gây tác động.
- Kết quả diễn tập và lịch sử incident.
- Yêu cầu nội bộ hoặc quy định áp dụng.

Ví dụ minh họa: runbook restore critical có thể được kiểm chứng hàng quý; hướng dẫn thao tác chuẩn ít rủi ro có thể review mỗi 6 hoặc 12 tháng. Tổ chức cần xác định thời hạn chính thức cho từng risk tier thay vì dùng các ví dụ này như chuẩn chung.

### Tính next_review_due

Next review due nên được xác định từ ngày kiểm chứng gần nhất và policy áp dụng. Nếu quy trình chưa được kiểm chứng thực tế, không nên đặt một ngày mới chỉ bằng cách sửa metadata.

Ghi rõ:

- Last verified at.
- Verified by role/team.
- Verification method.
- Environment và phiên bản hệ thống.
- Evidence reference.
- Next review due.
- Exception/limitation nếu chưa thể kiểm chứng đầy đủ.

### Ngày kiểm chứng không bị làm mới bởi sửa hình thức

Nếu chỉ sửa typo, updated_at có thể thay đổi nhưng last_verified_at vẫn giữ nguyên. Nếu sửa lệnh hoặc thứ tự thao tác, cần kiểm tra lại phần bị ảnh hưởng trước khi cập nhật ngày kiểm chứng tương ứng.

## 8. Rà soát theo sự kiện thay đổi, không chỉ theo lịch

Một tài liệu có thể trở nên lỗi thời ngay sau một thay đổi lớn dù hạn review còn xa. Vì vậy, cần có trigger-based review.

### Trigger cần rà soát

- Release hoặc thay đổi behavior của service.
- Schema/database migration.
- Thay đổi kiến trúc, dependency hoặc data flow.
- Thay đổi cloud provider, region, cluster hoặc platform version.
- Thay đổi CLI/API, automation hoặc deployment pipeline.
- Thay đổi IAM, secret manager, certificate hoặc network policy.
- Thay đổi SLI/SLO, alert threshold hoặc escalation path.
- Incident, postmortem hoặc near miss.
- Backup/restore, failover hoặc rollback exercise.
- Thay đổi owner, team boundary hoặc on-call model.
- Vendor deprecation, endpoint retirement hoặc thay đổi hợp đồng.

### Gắn tài liệu với change workflow

Trong change request hoặc pull request, hỏi:

- Thay đổi này có làm runbook hoặc SOP không còn đúng không?
- Có lệnh, dashboard, alert, owner hoặc dependency nào đổi không?
- Có cần cập nhật version, scope hoặc prerequisite không?
- Có cần kiểm thử lại quy trình trước khi release không?
- Ai chịu trách nhiệm cập nhật và ai review?

Với thay đổi critical, cập nhật tài liệu nên là một phần của Definition of Done. Không đợi tới kỳ review định kỳ mới phát hiện runbook không còn khớp.

### Incident và exercise là đầu vào cập nhật

Sau incident hoặc diễn tập, rà soát:

- Bước nào thiếu hoặc sai?
- Người trực đã phải hỏi ai hoặc tìm thông tin ở đâu?
- Lệnh nào thất bại hoặc khác với môi trường thực tế?
- Điều kiện dừng/escalation có rõ không?
- Thời gian thực tế có phù hợp RTO không?
- Dashboard, link hoặc contact nào không dùng được?

Mỗi finding cần owner, action và due date. Cập nhật tài liệu mà không xử lý nguyên nhân hệ thống có thể khiến lỗi lặp lại.

## 9. Quy trình cập nhật và phát hành tài liệu

Tài liệu vận hành nên có workflow tương tự thay đổi code: đề xuất, chỉnh sửa, review, kiểm chứng, approval và publish.

### Quy trình tham khảo

1. Tạo change request hoặc issue nêu lý do và phạm vi tài liệu cần sửa.
2. Xác định owner, maintainer, reviewer và approver theo risk tier.
3. Kiểm tra phiên bản hệ thống và nguồn thông tin hiện hành.
4. Cập nhật nội dung cùng metadata/changelog.
5. Review kỹ thuật và vận hành; review bảo mật nếu liên quan.
6. Thực thi walkthrough hoặc rehearsal cho các bước bị ảnh hưởng.
7. Ghi bằng chứng, kết quả và giới hạn kiểm chứng.
8. Approve và publish phiên bản mới.
9. Đánh dấu phiên bản trước là Superseded, liên kết tới bản mới.
10. Thông báo thay đổi cho nhóm sử dụng và cập nhật danh mục.

### Docs as Code

Khi tài liệu nằm trong repository, có thể dùng pull request và pipeline để:

- Kiểm tra Markdown, YAML và metadata.
- Kiểm tra link nội bộ và link tới tài nguyên.
- Phát hiện thiếu owner, version hoặc ngày review.
- Xác minh ID duy nhất và status hợp lệ.
- Chạy kiểm tra command/example trong môi trường test phù hợp.
- Yêu cầu CODEOWNERS hoặc reviewer theo đường dẫn.
- Lưu lịch sử commit và approval.

Tự động hóa có thể phát hiện link hỏng hoặc metadata thiếu, nhưng không thể tự chứng minh một quy trình restore hoặc failover an toàn. Các thao tác có tác động cần kiểm chứng bởi người có chuyên môn và bằng chứng thực thi.

### Thay đổi khẩn cấp

Trong incident, có thể cần cập nhật tạm thời trước khi hoàn tất workflow chuẩn. Khi đó:

- Ghi incident ID và lý do khẩn cấp.
- Chỉ rõ phạm vi và thời hạn áp dụng.
- Đánh dấu nội dung tạm thời hoặc trạng thái cần review.
- Có người phê duyệt theo quy trình incident.
- Hoàn tất technical/operational review hậu kiểm.
- Tích hợp thay đổi vào source of truth và changelog.

Không để bản hướng dẫn tạm thời trong kênh chat trở thành quy trình lâu dài mà không được review và công bố chính thức.

## 10. Kiểm chứng nội dung runbook trong thực tế

Verification phải tập trung vào những bước có thể làm thay đổi trạng thái hệ thống hoặc ảnh hưởng thời gian phục hồi.

### Kiểm tra trước khi thực thi

- Tài liệu đúng service, environment và version.
- Prerequisite và quyền truy cập còn hiệu lực.
- Tool/CLI/API version phù hợp.
- Resource ID, endpoint và dashboard còn tồn tại.
- Điều kiện bắt đầu và điều kiện dừng rõ ràng.
- Có người thực hiện, người xác nhận và escalation.
- Có phương án phục hồi nếu bước giữa chừng thất bại.

### Kiểm tra khi thực thi

- Thực hiện đúng thứ tự.
- Ghi lại command/workflow và kết quả cần thiết.
- Đo thời gian từng bước và tổng thời gian.
- Kiểm tra output, health check và side effect.
- Xác nhận bước phê duyệt được thực hiện đúng.
- Ghi mọi khác biệt giữa tài liệu và môi trường.

### Kiểm tra sau thực thi

- Kết quả mong đợi đạt hay không.
- SLI/SLO và chức năng nghiệp vụ có phục hồi không.
- Có dữ liệu mất, trùng hoặc sai không.
- Có resource, permission hoặc flag tạm thời cần thu hồi không.
- Bằng chứng được lưu ở nơi có kiểm soát không.
- Runbook có cần cập nhật và kiểm thử lại không.

### Không kiểm thử lệnh nguy hiểm trực tiếp trên production chỉ để xác nhận tài liệu

Chọn staging, sandbox hoặc test environment tương đương nếu có thể. Nếu cần kiểm chứng production, phải có change/incident approval, blast radius giới hạn, điều kiện dừng và phương án khôi phục. Không chạy lệnh xóa dữ liệu, reset offset hoặc revoke quyền chỉ để “thử xem tài liệu đúng không”.

## 11. Theo dõi tài liệu quá hạn và xử lý tài liệu lỗi thời

Tài liệu quá hạn cần được nhìn thấy trong danh mục và có quyết định xử lý. Không nên âm thầm đổi ngày review để loại bỏ trạng thái overdue.

### Trạng thái quá hạn

- Due soon: sắp tới hạn.
- Review due: tới hạn và cần review.
- Overdue: quá hạn so với policy.
- Verification blocked: chưa thể kiểm chứng do thiếu môi trường, quyền hoặc dependency.
- Superseded: đã có bản mới.
- Retired: không còn áp dụng.

Với tài liệu critical đang overdue, owner cần đánh giá liệu có tiếp tục dùng được không, cần xác minh khẩn cấp hay cần cảnh báo người trực về giới hạn. Không phải tài liệu overdue nào cũng sai, nhưng không có bằng chứng đúng hạn thì mức tin cậy giảm.

### Xử lý khi owner không còn hợp lệ

1. Xác định team sở hữu service hoặc quy trình hiện tại.
2. Chỉ định owner mới theo vai trò.
3. Chuyển quyền chỉnh sửa và review.
4. Kiểm tra lịch sử và gap còn mở.
5. Ghi ngày chuyển giao và người/nhóm xác nhận.
6. Cập nhật metadata và danh mục.

Không chỉ thay tên owner trong metadata mà bỏ qua việc chuyển giao kiến thức và trách nhiệm.

### Supersede hoặc retire

Khi tài liệu không còn áp dụng:

- Đánh dấu Superseded nếu có bản thay thế.
- Đánh dấu Retired nếu quy trình hoặc service không còn tồn tại.
- Ghi lý do, ngày hiệu lực và approver.
- Đặt banner rõ trên bản cũ và link tới bản hiện hành nếu có.
- Giữ lịch sử theo retention policy.
- Gỡ bản cũ khỏi kết quả tìm kiếm mặc định hoặc đánh dấu rõ trạng thái.

Không xóa tài liệu cũ nếu cần lưu bằng chứng lịch sử, nhưng phải ngăn người dùng nhầm nó là hướng dẫn hiện hành.

## 12. Liên kết tài liệu với service catalog và Operational Readiness Review

Service catalog là nơi người vận hành tìm owner, dependency và tài liệu chính thức. Mỗi service nên có liên kết tới các hướng dẫn cần thiết.

### Bộ tài liệu tối thiểu theo service

- Service overview và architecture/dependency map.
- On-call contact và escalation path.
- Dashboard, alert catalog và SLI/SLO.
- Routine operation SOP.
- Incident response playbook.
- Release/rollback procedure.
- Backup/restore và disaster recovery.
- Security/privileged access procedure.
- Runbook cho các dependency critical.

Không phải service nào cũng cần cùng một số lượng tài liệu. Owner phải xác định tài liệu cần thiết theo risk, complexity và yêu cầu nghiệp vụ.

### ORR cần xem gì?

| Bằng chứng | Câu hỏi cần trả lời |
|---|---|
| Document inventory | Có đủ hướng dẫn cho các thao tác critical không? |
| Ownership matrix | Mỗi tài liệu có owner/team chịu trách nhiệm không? |
| Version/status | Người trực có tìm được bản Published hiện hành không? |
| Verification record | Các bước quan trọng được kiểm chứng khi nào, bởi ai và bằng cách nào? |
| Review schedule | Next review due có được đặt theo risk và trigger không? |
| Change history | Thay đổi tài liệu có liên kết change/incident không? |
| Exercise evidence | Runbook đã được thực thi hoặc diễn tập phù hợp chưa? |
| Retirement record | Bản cũ có được đánh dấu và dẫn tới bản thay thế không? |

### Câu hỏi ORR

- Tài liệu có chỉ rõ service, môi trường và phiên bản áp dụng không?
- Owner hiện tại có phải team đang sở hữu quy trình không?
- Reviewer có chuyên môn phù hợp và đủ độc lập không?
- Last verified date có bằng chứng hỗ trợ không?
- Hạn review có phù hợp risk tier và tốc độ thay đổi không?
- Thay đổi service/release/incident có trigger review tài liệu không?
- Người trực có tìm được source of truth khi production gặp sự cố không?
- Tài liệu overdue hoặc superseded có được nhận diện rõ không?
- Các lệnh critical đã được kiểm thử trong môi trường an toàn chưa?

Nếu một runbook critical không có owner, không rõ version hoặc chưa từng được kiểm chứng sau thay đổi lớn, ORR cần ghi nhận gap và yêu cầu xử lý trước khi bàn giao.

## 13. Ví dụ: quản lý runbook phục hồi database

Giả sử runbook phục hồi database của Order Service được phát hành ở version 2.2.0. Sau khi nền tảng database nâng cấp, tên tham số restore và cách cấp quyền tạm thời đã thay đổi. Người trực phát hiện điều này trong một buổi diễn tập staging.

Nhóm xử lý:

1. Maintainer mở change record liên kết tới kết quả diễn tập.
2. Owner xác định phạm vi ảnh hưởng: lệnh restore, quyền break-glass và bước xác minh sau restore.
3. Maintainer cập nhật runbook thành version 2.3.0, ghi rõ database engine version và tool version đã kiểm chứng.
4. Database platform reviewer xác minh command, parameter và quyền.
5. Operations reviewer đi qua toàn bộ trình tự, điều kiện dừng và escalation.
6. Nhóm thực hiện lại restore exercise trên staging, đo thời gian và kiểm tra dữ liệu.
7. Approver xác nhận bằng chứng và publish version 2.3.0.
8. Version 2.2.0 được đánh dấu Superseded và link tới bản mới.
9. Owner cập nhật last_verified_at, evidence reference và next_review_due theo policy.
10. Service catalog và nhóm on-call được cập nhật đường dẫn chính thức.

Nếu chỉ sửa lệnh nhưng không diễn tập lại, updated_at có thể mới nhưng last_verified_at phải giữ nguyên hoặc ghi rõ phạm vi chưa được kiểm chứng. Điều này giúp người trực không hiểu nhầm rằng toàn bộ quy trình đã được xác nhận.

## 14. Mẫu hồ sơ kiểm chứng tài liệu

Mỗi lần review hoặc exercise nên tạo một record có thể truy vết:

~~~yaml
document_verification:
  document_id: "<stable-document-id>"
  document_version: "<version>"
  service: "<service-name>"
  environment: "<environment>"
  applicable_release: "<service-or-platform-version>"
  verified_at: "<timestamp>"
  verification_type: "<technical-review|walkthrough|exercise>"
  verified_by:
    team: "<team>"
    role: "<role>"
  reviewer:
    team: "<review-team>"
    role: "<reviewer-role>"
  result: "<pass|pass-with-gaps|fail>"
  evidence:
    - "<exercise-or-change-reference>"
  findings:
    - description: "<observed-gap>"
      owner: "<team-or-role>"
      due_date: "<date>"
  next_review_due: "<date>"
~~~

Không ghi secret, token hoặc payload production vào record. Dùng reference tới evidence repository có quyền truy cập phù hợp. Nếu kết quả là pass-with-gaps, mô tả rõ giới hạn và người chấp nhận rủi ro theo policy.

## 15. Checklist quản lý phiên bản, owner và ngày kiểm chứng

Trước khi đưa tài liệu vào danh mục vận hành chính thức:

- [ ] Tài liệu có ID ổn định, tiêu đề, loại và phạm vi áp dụng.
- [ ] Service, environment, version và dependency liên quan được ghi rõ.
- [ ] Risk tier phản ánh hậu quả nếu hướng dẫn sai.
- [ ] Có accountable owner/team và maintainer hiện hành.
- [ ] Technical/operational reviewer và approver được xác định theo risk tier.
- [ ] Version, status và changelog được quản lý.
- [ ] Source of truth được chỉ định; bản sao có link về nguồn chuẩn.
- [ ] Updated date và last verified date được phân biệt.
- [ ] Last verified date có người thực hiện, phương pháp, môi trường và evidence reference.
- [ ] Next review due dựa trên policy và ngày kiểm chứng hợp lệ.
- [ ] Change/release/incident/exercise có trigger rà soát tài liệu.
- [ ] Nội dung critical được walkthrough hoặc diễn tập phù hợp.
- [ ] Link, command, permission, dashboard và contact đã được kiểm tra.
- [ ] Tài liệu overdue, superseded và retired được hiển thị rõ.
- [ ] Ownership transfer có xác nhận khi team hoặc vai trò thay đổi.
- [ ] ORR có inventory, ownership, verification và review evidence.

## Kết luận

Hướng dẫn vận hành chỉ đáng tin cậy khi người dùng biết đó là phiên bản nào, áp dụng cho hệ thống nào, ai chịu trách nhiệm và lần cuối các bước quan trọng được kiểm chứng khi nào. Version và changelog cho biết nội dung đã thay đổi ra sao; owner bảo đảm có người duy trì; reviewer/approver xác nhận chất lượng; last_verified_at và next_review_due cho biết mức độ mới của bằng chứng.

Quản lý tài liệu cần kết hợp review theo lịch với trigger từ release, migration, incident và exercise. Khi tài liệu được liên kết với source of truth, service catalog, change history và bằng chứng thực thi, đội vận hành có thể tìm đúng hướng dẫn, nhận diện nội dung lỗi thời và bàn giao trách nhiệm rõ ràng trong Operational Readiness Review.
