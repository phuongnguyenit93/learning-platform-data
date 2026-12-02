# Theo dõi bằng chứng tuân thủ và lịch sử thay đổi chính sách

Infrastructure as Code (IaC) giúp tổ chức mô tả hạ tầng bằng mã và triển khai thay đổi qua quy trình có thể lặp lại. Khi số lượng repository, môi trường và nhóm vận hành tăng lên, chỉ kiểm tra rằng một lần triển khai thành công là chưa đủ. Tổ chức còn cần chứng minh cấu hình đã được đánh giá theo chính sách nào, kết quả ra sao, ai phê duyệt ngoại lệ và chính sách đã thay đổi như thế nào theo thời gian.

**Bằng chứng tuân thủ (compliance evidence)** là tập hợp dữ liệu có thể kiểm tra, liên kết một yêu cầu kiểm soát với cấu hình, kết quả đánh giá, quyết định phê duyệt và trạng thái triển khai thực tế. **Lịch sử thay đổi chính sách (policy change history)** ghi lại ai thay đổi quy tắc, thay đổi điều gì, vì sao, được review và kiểm thử ra sao, phiên bản nào có hiệu lực trong từng lần đánh giá.

Hai phần này bổ trợ cho nhau. Bằng chứng cho biết một thay đổi cụ thể đã được đánh giá theo quy tắc nào; lịch sử chính sách giải thích quy tắc đó được tạo và thay đổi ra sao. Nếu chỉ lưu kết quả “pass” mà không lưu phiên bản policy, tổ chức khó tái hiện quyết định cũ. Nếu chỉ lưu Git history của policy mà không liên kết với plan và triển khai, khó chứng minh một môi trường cụ thể đã được kiểm soát.

## Bằng chứng tuân thủ trong quy trình IaC

### Bằng chứng cần trả lời những câu hỏi nào?

Một bộ bằng chứng tốt cần giúp người kiểm tra xác định:

- **Đối tượng nào được đánh giá?** Repository, commit, module, resource, account/project, môi trường và state nào?
- **Được đánh giá khi nào?** Thời điểm tạo plan, chạy policy, phê duyệt và apply.
- **Dùng tiêu chuẩn nào?** Policy bundle, phiên bản, checksum, bộ quy tắc và phạm vi áp dụng.
- **Dữ liệu đầu vào nào được dùng?** Source revision, plan artifact, biến, provider, metadata môi trường và dữ liệu liên quan.
- **Kết quả ra sao?** Pass, deny, warning, finding, ngoại lệ hoặc kiểm tra chưa thể thực hiện.
- **Ai chịu trách nhiệm?** Người tạo thay đổi, reviewer, approver và danh tính pipeline.
- **Điều gì đã xảy ra sau đánh giá?** Plan được áp dụng, bị hủy, hết hạn hay phải đánh giá lại?
- **Có thể xác minh tính toàn vẹn không?** Bằng chứng có định danh, thời gian, hash và lịch sử lưu trữ đáng tin cậy không?

Ví dụ, một pull request thay đổi security group có thể có source scan báo không phát hiện rule cấm, plan scan xác nhận chỉ mở cổng HTTPS từ dải mạng được phép, reviewer phê duyệt plan và pipeline apply đúng saved plan. Bằng chứng cần liên kết được các sự kiện này với cùng commit, môi trường và lần triển khai.

### Các loại bằng chứng thường gặp

| Loại bằng chứng | Nội dung | Ví dụ |
| --- | --- | --- |
| Source evidence | Mã nguồn và revision được đánh giá | Repository, commit SHA, pull request, module refs |
| Policy evidence | Quy tắc được thực thi | Policy bundle version, commit, checksum, rule ID |
| Scan evidence | Kết quả phân tích mã IaC | Scanner version, finding, severity, file/line/resource |
| Plan evidence | Hành động Terraform dự kiến | Saved plan ID/hash, plan summary, JSON report được bảo vệ |
| Decision evidence | Quyết định của policy engine | Pass/deny/warn, rule results, lý do và thời điểm |
| Approval evidence | Quyết định của con người | Người phê duyệt, vai trò, thời gian, plan hash và môi trường |
| Deployment evidence | Kết quả thực thi | Pipeline run ID, principal, apply result, resource changes |
| Runtime evidence | Trạng thái thực tế sau triển khai | Cloud audit logs, configuration inventory, drift scan, health check |
| Exception evidence | Ngoại lệ có kiểm soát | Phạm vi, lý do, chủ sở hữu, biện pháp bù trừ, ngày hết hạn |

Không phải mọi hệ thống đều cần thu thập mọi loại bằng chứng ở cùng mức chi tiết. Cần chọn theo yêu cầu kiểm soát, mức rủi ro và khả năng của công cụ. Tuy nhiên, bằng chứng nên đủ để liên kết yêu cầu → policy → đối tượng → kết quả → quyết định → trạng thái thực tế.

## Phân biệt đánh giá policy với chứng minh tuân thủ

Policy engine trả lời câu hỏi: “Dữ liệu đầu vào được đánh giá có vi phạm quy tắc này không?”. Bằng chứng tuân thủ trả lời câu hỏi rộng hơn: “Đối tượng nào đã được đánh giá, theo quy tắc nào, trong ngữ cảnh nào, ai đã quyết định và trạng thái triển khai có khớp với kết quả đó không?”.

Một kết quả `PASS` không tự chứng minh toàn bộ hệ thống tuân thủ. Có thể policy chỉ quét một thư mục, bỏ qua module con, không đọc được giá trị động hoặc chưa kiểm tra tài nguyên thực tế. Cũng có thể plan đã pass nhưng một người vận hành thay đổi cấu hình trực tiếp sau apply.

Vì vậy, cần ghi rõ phạm vi đánh giá và các giới hạn. Ví dụ, “source scan pass” chỉ có nghĩa bộ quy tắc đã chạy trên các file được chỉ định và không phát hiện finding vượt ngưỡng; nó không đồng nghĩa toàn bộ cloud account đã an toàn.

## Lịch sử chính sách cần được quản lý như mã nguồn

### Lưu policy trong repository có kiểm soát phiên bản

Policy as Code nên được lưu trong Git hoặc hệ thống quản lý phiên bản tương đương. Mỗi thay đổi cần có:

- Commit và pull request có thể truy vết.
- Mô tả mục tiêu, yêu cầu kiểm soát và lý do thay đổi.
- Reviewer có trách nhiệm với chính sách.
- Test thể hiện hành vi trước và sau thay đổi.
- Phiên bản phát hành hoặc tag bất biến.
- Thông tin tương thích với schema plan, scanner và pipeline.
- Hướng dẫn rollout, rollback policy và xử lý ngoại lệ.

Không sửa policy trực tiếp trong môi trường production mà không tạo lịch sử thay đổi. Cấu hình policy nằm trong giao diện quản trị cũng cần được export hoặc ghi nhận bằng audit log có thể truy xuất.

### Phiên bản và định danh policy

Một policy bundle có thể có version như `platform-baseline-2.3.0`. Ngoài tên dễ đọc, nên ghi commit SHA hoặc digest để xác định nội dung chính xác. Nếu một version label có thể bị di chuyển sang nội dung khác, chỉ lưu label sẽ không đủ để chứng minh policy thực tế đã chạy.

Mỗi lần đánh giá cần lưu tối thiểu:

- Policy bundle name và version.
- Commit SHA hoặc digest của bundle.
- Danh sách rule ID và phiên bản engine nếu có.
- Schema hoặc loại dữ liệu đầu vào được đánh giá.
- Cấu hình severity, threshold và ngoại lệ đang có hiệu lực.
- Thời điểm đánh giá và kết quả.

Khi policy engine thay đổi cách diễn giải rule hoặc schema plan, phiên bản engine cũng là một phần của ngữ cảnh. Cùng một policy source nhưng hai engine version khác nhau có thể cho kết quả khác nhau nếu có thay đổi hành vi.

### Semantic versioning cho policy bundle

Có thể áp dụng quy ước phiên bản để giúp người dùng hiểu mức độ ảnh hưởng:

| Loại thay đổi | Quy ước phiên bản gợi ý | Ví dụ |
| --- | --- | --- |
| Sửa lỗi trong rule mà không đổi giao diện hoặc ý nghĩa dự kiến | PATCH | Sửa biểu thức so sánh khiến một cấu hình hợp lệ bị báo sai |
| Thêm rule hoặc kiểm tra mới theo cách tương thích | MINOR | Bổ sung kiểm tra tag owner, ban đầu ở chế độ cảnh báo |
| Thay đổi phá vỡ giao diện hoặc chính sách bắt buộc | MAJOR | Nâng mức một cấu hình trước đây được phép thành deny hoặc đổi schema input bắt buộc |

Đây là quy ước quản lý nội bộ, không phải bảo đảm rằng mọi thay đổi policy có thể phân loại máy móc. Một thay đổi từ warn sang deny có thể tạo tác động lớn dù mã chỉ sửa một dòng. Release notes phải giải thích tác động vận hành và nhóm nào bị ảnh hưởng.

## Thiết kế một hồ sơ bằng chứng cho mỗi lần đánh giá

Một hồ sơ đánh giá nên gắn được nguồn, policy, đối tượng, kết quả và quyết định. Có thể dùng JSON hoặc định dạng có cấu trúc tương đương.

```json
{
  "evaluation_id": "eval-2026-12-02-00421",
  "timestamp": "2026-12-02T09:15:00Z",
  "repository": "acme/platform-infrastructure",
  "commit_sha": "7a91d0e4c2b6f83a7c1d5e9f0a2b4c6d8e0f1234",
  "environment": "production",
  "target": {
    "account_id": "333333333333",
    "region": "ap-southeast-1",
    "state_key": "production/network/terraform.tfstate",
    "workspace": "default"
  },
  "policy": {
    "bundle": "platform-baseline",
    "version": "2.3.0",
    "commit_sha": "2b6e4d8f0a1c3e5b7d9f1029384756abcdef01234",
    "digest": "sha256:<policy-bundle-digest>",
    "engine": "opa",
    "engine_version": "<pinned-engine-version>"
  },
  "input": {
    "type": "terraform-plan-json",
    "artifact_id": "plan-prod-network-00421",
    "sha256": "<plan-artifact-digest>"
  },
  "result": {
    "decision": "allow",
    "passed": 42,
    "failed": 0,
    "warnings": 1
  },
  "approval": {
    "required": true,
    "approver_id": "user-approval-reference-184",
    "approved_at": "2026-12-02T09:42:00Z"
  },
  "deployment": {
    "pipeline_run_id": "run-88421",
    "status": "applied"
  }
}
```

Các giá trị trên chỉ minh họa cấu trúc, không phải định danh thật. Trong triển khai thực tế, dùng ID từ hệ thống nguồn và thời gian chuẩn hóa. Không đưa secret, token, private key hoặc nội dung state đầy đủ vào hồ sơ. Nếu cần liên kết artifact nhạy cảm, lưu ID và digest cùng vị trí lưu được kiểm soát quyền.

### Liên kết bằng chứng bằng ID và hash

Không nên dựa vào tên file hoặc tên job vì chúng có thể lặp lại. Mỗi lần đánh giá cần ID duy nhất; artifact quan trọng cần digest hoặc chữ ký để phát hiện thay đổi. Hồ sơ có thể tham chiếu:

- Commit SHA của repository IaC.
- Digest của module hoặc policy bundle.
- Hash của saved plan và file đầu vào không bí mật.
- Pipeline run ID và artifact ID.
- Approval record ID.
- Cloud audit event hoặc change request ID.

Hash giúp kiểm tra tính toàn vẹn của nội dung đã lưu, nhưng không chứng minh nội dung đó đúng hoặc được tạo bởi người đáng tin cậy. Khi cần xác thực nguồn gốc, kết hợp chữ ký, attestation, danh tính pipeline và kho lưu trữ có kiểm soát.

## Thu thập bằng chứng xuyên suốt CI/CD

Một quy trình có thể thu thập bằng chứng ở từng giai đoạn thay vì chỉ tạo báo cáo ở cuối.

```text
Pull Request
    |
    v
Source revision + code review
    |
    v
Static scan + policy evaluation
    |
    v
Terraform plan + plan policy
    |
    v
Evidence package + approval
    |
    v
Apply đúng artifact đã duyệt
    |
    v
Cloud audit + post-deploy verification
    |
    v
Evidence store / compliance reporting
```

### Giai đoạn pull request

Thu thập commit SHA, pull request ID, reviewer, scanner version, policy bundle version và kết quả source scan. Nếu finding được miễn trừ, lưu exception ID cùng phạm vi và thời hạn.

### Giai đoạn plan

Ghi nhận Terraform version, provider lockfile digest, module refs, backend/state key, workspace, account/project, region, biến đầu vào không bí mật và plan artifact hash. Ghi rõ policy engine đã đánh giá source hay plan, schema đầu vào và kết quả từng rule.

### Giai đoạn approval

Approval cần tham chiếu đến chính plan hash, môi trường và target. Lưu người phê duyệt, vai trò, thời điểm, nhận xét và exception được chấp nhận. Nếu plan hoặc target thay đổi, approval cũ không còn áp dụng.

### Giai đoạn apply

Ghi lại pipeline run ID, danh tính thực thi, plan hash được tải, kết quả xác minh hash và kết quả apply. Nếu pipeline tạo plan mới hoặc apply artifact khác, phải tạo hồ sơ đánh giá và phê duyệt tương ứng.

### Giai đoạn sau triển khai

Liên kết kết quả apply với cloud audit logs, inventory hoặc configuration snapshot. Ghi nhận kiểm tra drift, health check và remediation nếu có. Bằng chứng sau triển khai giúp xác định trạng thái thực tế có còn phù hợp với cấu hình và policy đã đánh giá hay không.

## Lưu trữ bằng chứng an toàn và có thể kiểm toán

Bằng chứng tuân thủ có thể chứa thông tin nhạy cảm về kiến trúc, tài khoản, quyền, tài nguyên và thay đổi. Cần bảo vệ kho bằng chứng tương tự dữ liệu vận hành quan trọng.

### Tính toàn vẹn và chống sửa đổi

Nên dùng kho lưu trữ có kiểm soát quyền ghi, versioning hoặc cơ chế append-only/immutable phù hợp. Hệ thống cần ghi nhận ai tạo, đọc, sửa hoặc xóa hồ sơ. Với bằng chứng có yêu cầu cao, có thể dùng object lock/WORM, chữ ký số hoặc chuỗi hash để phát hiện sửa đổi.

Không nên để pipeline vừa triển khai vừa có quyền xóa lịch sử audit của chính nó. Quyền quản trị evidence store nên được tách khỏi quyền apply hạ tầng. Tài khoản lưu trữ bằng chứng có thể thuộc miền quản trị riêng và chỉ nhận dữ liệu qua một giao diện ghi được kiểm soát.

### Phân quyền truy cập

Không phải mọi kỹ sư cần đọc mọi bằng chứng. Có thể phân quyền theo repository, môi trường, nhóm kiểm soát, loại artifact hoặc mục đích kiểm toán. Người đọc plan nhạy cảm có thể cần quyền cao hơn người chỉ xem summary compliance.

Tách quyền ghi, đọc, quản trị retention và xóa. Thao tác xóa bằng chứng cần được kiểm soát riêng, ghi audit và chỉ thực hiện theo chính sách lưu trữ.

### Retention và thời hạn lưu

Thời hạn lưu phụ thuộc yêu cầu hợp đồng, pháp lý, kiểm toán và chính sách nội bộ. Nên xác định riêng thời hạn cho:

- Source scan và policy evaluation report.
- Plan artifact có thể chứa dữ liệu nhạy cảm.
- Approval và deployment record.
- Cloud audit log và runtime evidence.
- Exception record và lịch sử remediation.

Không lưu mọi artifact vô thời hạn nếu chúng chứa dữ liệu nhạy cảm hoặc không còn mục đích. Ngược lại, không xóa bằng chứng cần thiết trước khi kết thúc thời hạn kiểm toán. Có thể giữ metadata, hash và quyết định lâu hơn artifact nhạy cảm nếu chính sách cho phép.

### Đồng bộ thời gian

Để dựng lại trình tự sự kiện, pipeline, policy engine, hệ thống phê duyệt và cloud audit cần đồng bộ thời gian. Nên lưu timestamp theo định dạng chuẩn có múi giờ, ưu tiên UTC, và ghi nhận nguồn thời gian. Sai lệch đồng hồ có thể làm khó xác định liệu policy đã chạy trước hay sau khi thay đổi được apply.

## Quản lý lịch sử thay đổi policy

### Quy trình thay đổi

Một policy change nên đi qua quy trình tương tự thay đổi IaC:

1. Mở đề xuất với mục tiêu, yêu cầu kiểm soát và phạm vi ảnh hưởng.
2. Sửa policy trong branch riêng và mô tả rule được thêm, sửa hoặc loại bỏ.
3. Viết test cho trường hợp pass, fail, boundary và exception.
4. Chạy policy trên bộ mẫu đại diện và các plan đã được làm sạch dữ liệu nhạy cảm.
5. So sánh kết quả với phiên bản hiện hành để xác định thay đổi quyết định.
6. Review bởi chủ sở hữu policy và đại diện nhóm chịu tác động.
7. Phát hành version/tag bất biến, lưu commit và digest.
8. Rollout theo môi trường hoặc chế độ warn trước khi enforce nếu phù hợp.
9. Theo dõi finding, exception và tỷ lệ block sau khi phát hành.
10. Lưu bằng chứng release và cập nhật hướng dẫn cho người dùng.

### Diff policy không chỉ là diff văn bản

Một thay đổi nhỏ trong biểu thức có thể thay đổi rất nhiều quyết định. Ví dụ, sửa toán tử so sánh hoặc thay đổi default severity có thể biến hàng trăm cấu hình từ allow thành deny. Do đó, cần chạy policy cũ và mới trên cùng một bộ dữ liệu đại diện để tạo **decision diff**.

Decision diff nên chỉ ra:

- Đối tượng trước đây pass nhưng nay fail.
- Đối tượng trước đây fail nhưng nay pass.
- Finding mới hoặc finding được loại bỏ.
- Ngoại lệ nào không còn hợp lệ.
- Nhóm, account, repository hoặc môi trường bị ảnh hưởng.
- Lý do nghiệp vụ và thời điểm enforce.

Không nên chỉ dựa vào số dòng thay đổi để ước lượng rủi ro policy. Một rule ngắn có thể tác động toàn tổ chức.

### Rollout policy theo giai đoạn

Với rule mới hoặc thay đổi có ảnh hưởng rộng, có thể triển khai theo các giai đoạn:

| Giai đoạn | Hành vi | Mục tiêu |
| --- | --- | --- |
| Test | Chạy trên fixture và dữ liệu lịch sử | Xác nhận logic rule đúng |
| Observe | Đánh giá nhưng chưa chặn | Đo phạm vi finding thực tế |
| Warn | Hiển thị cảnh báo và yêu cầu owner | Cho nhóm thời gian khắc phục |
| Enforce | Deny hoặc yêu cầu approval khi vi phạm | Thực thi chính sách bắt buộc |
| Review | Theo dõi kết quả, ngoại lệ và false positive | Điều chỉnh rule có căn cứ |

Không phải policy nào cũng cần chế độ observe. Với secret lộ rõ hoặc cấu hình nguy hiểm có thể khai thác ngay, có thể cần chặn tức thời theo quy trình sự cố. Rollout theo giai đoạn phù hợp khi tổ chức cần hiểu tác động trước khi áp dụng một thay đổi tiêu chuẩn trên diện rộng.

## Theo dõi ngoại lệ và remediation

Ngoại lệ (exception) là quyết định có kiểm soát cho phép một đối tượng không đáp ứng rule trong phạm vi hoặc thời gian xác định. Ngoại lệ không nên là cách tắt policy vĩnh viễn.

Một exception record nên có:

- ID và rule được miễn trừ.
- Resource, repository, account/project hoặc môi trường áp dụng.
- Lý do nghiệp vụ và rủi ro chấp nhận.
- Biện pháp bù trừ (compensating controls).
- Chủ sở hữu chịu trách nhiệm khắc phục.
- Người phê duyệt và thời điểm phê duyệt.
- Ngày hết hạn hoặc ngày review bắt buộc.
- Liên kết ticket/remediation và bằng chứng hoàn tất.

Policy engine nên kiểm tra exception theo phạm vi cụ thể. Không dùng wildcard exception như “bỏ qua rule cho toàn bộ production”. Khi exception hết hạn, rule cần được áp dụng lại hoặc yêu cầu phê duyệt mới.

### Theo dõi remediation

Finding cần có trạng thái như new, acknowledged, in progress, mitigated, verified hoặc accepted exception. Việc đóng finding cần bằng chứng: commit đã sửa, plan không còn vi phạm, tài nguyên thực tế đã được cập nhật hoặc kiểm tra độc lập xác nhận biện pháp bù trừ.

Không đánh dấu finding là resolved chỉ vì một commit đã merge. Nếu pipeline chưa apply hoặc tài nguyên ngoài IaC chưa được sửa, rủi ro vẫn còn ở môi trường thực tế.

## Đánh giá liên tục và phát hiện drift

Policy evaluation trong pull request chỉ là đánh giá tại một thời điểm. Hạ tầng có thể thay đổi sau đó do thao tác thủ công, dịch vụ tự điều chỉnh, thay đổi tổ chức hoặc một pipeline khác.

Để theo dõi liên tục, có thể kết hợp:

- Quét IaC repository theo lịch để phát hiện policy mới áp dụng lên mã cũ.
- Chạy Terraform plan định kỳ để phát hiện drift trong state.
- Quét cloud inventory/configuration để đánh giá tài nguyên thực tế.
- Thu thập cloud audit event để truy vết thay đổi ngoài pipeline.
- Đánh giá lại khi policy bundle thay đổi.
- Theo dõi exception sắp hết hạn và finding quá hạn remediation.

Terraform plan có thể phát hiện một số khác biệt giữa state và hạ tầng, nhưng không thay thế công cụ inventory/compliance của cloud. Cloud configuration scanner có thể nhìn thấy tài nguyên thực tế nhưng không nhất thiết biết ý định trong repository. Kết hợp hai nguồn giúp đối chiếu desired state và actual state.

### Phân biệt tuân thủ tại thời điểm và tuân thủ liên tục

Một báo cáo pass ngày hôm qua không chứng minh tài nguyên vẫn tuân thủ hôm nay. Bằng chứng cần có timestamp, phạm vi và thời hạn hiệu lực. Với yêu cầu liên tục, cần đánh giá định kỳ hoặc theo sự kiện thay đổi.

Có thể thiết lập SLA xử lý theo mức độ rủi ro, ví dụ finding critical cần phản hồi ngay, finding high cần xử lý trong thời hạn ngắn hơn finding low. Thời hạn cụ thể do tổ chức xác định theo yêu cầu nghiệp vụ và quy định áp dụng.

## Ví dụ policy và bằng chứng đánh giá

Ví dụ sau dùng Rego/OPA ở mức đơn giản để từ chối một thay đổi tạo ingress SSH từ Internet trong dữ liệu plan đã được chuyển đổi sang cấu trúc phù hợp:

```rego
package iac.network

deny contains msg if {
  rule := input.resource_changes[_]
  rule.type == "aws_security_group_rule"
  change := rule.change.after
  change.type == "ingress"
  change.from_port <= 22
  change.to_port >= 22
  change.cidr_blocks[_] == "0.0.0.0/0"
  msg := sprintf("SSH ingress is public: %s", [rule.address])
}
```

Đoạn policy chỉ minh họa ý tưởng. Schema Terraform plan JSON có thể biểu diễn security group rule theo nhiều resource type hoặc inline block; policy thực tế phải kiểm tra schema và cấu trúc dữ liệu của phiên bản provider đang dùng, bao gồm IPv6 và các cách khai báo ingress khác. Cần viết test để xác nhận rule không bỏ sót trường hợp tương đương.

Kết quả đánh giá nên ghi lại policy version, input artifact hash, rule ID, decision và finding. Ví dụ summary:

```json
{
  "evaluation_id": "eval-421",
  "policy": "network-baseline@2.3.0",
  "policy_digest": "sha256:<digest>",
  "input_plan_sha256": "<plan-digest>",
  "rule_id": "NET-SSH-001",
  "decision": "deny",
  "finding": {
    "resource": "aws_security_group_rule.admin_ssh",
    "severity": "high",
    "message": "SSH ingress is public"
  },
  "evaluated_at": "2026-12-02T09:15:00Z"
}
```

Summary không cần chứa toàn bộ plan hoặc secret. Nó tham chiếu đến artifact được bảo vệ và lưu đủ metadata để tìm lại policy, input và kết quả.

## Chỉ số vận hành cho chương trình policy

Theo dõi một số chỉ số giúp biết chính sách có đang giảm rủi ro hay chỉ tạo thêm cảnh báo:

| Chỉ số | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| Coverage | Tỷ lệ repository, môi trường hoặc resource nằm trong phạm vi đánh giá | Phát hiện vùng chưa được kiểm soát |
| Evaluation success rate | Tỷ lệ job policy chạy hoàn tất | Phân biệt pass thật với pipeline không chạy được |
| Violation rate | Tỷ lệ plan/source có finding theo rule | Xác định nhóm rủi ro phổ biến |
| New violation count | Số vi phạm mới so với baseline | Đo hiệu quả ngăn vấn đề mới |
| Mean time to remediate | Thời gian trung bình xử lý finding | Đánh giá khả năng khắc phục |
| Exception count and age | Số lượng và tuổi của ngoại lệ đang hiệu lực | Phát hiện ngoại lệ tồn đọng |
| Expired exception count | Ngoại lệ đã hết hạn nhưng chưa đóng | Phát hiện lỗ hổng quản trị |
| Policy change impact | Số đối tượng đổi quyết định khi đổi policy | Ước lượng rủi ro rollout |
| Evidence completeness | Tỷ lệ lần đánh giá có đủ commit, policy version, input hash, decision và approval | Đánh giá khả năng kiểm toán |
| Drift findings | Số tài nguyên lệch khỏi cấu hình hoặc policy | Theo dõi tuân thủ sau triển khai |

Không tối ưu bằng cách giảm số finding bằng mọi giá. Nếu tắt rule hoặc mở rộng exception, số finding có thể giảm trong khi rủi ro tăng. Cần đọc chỉ số cùng lịch sử policy, ngoại lệ và các sự kiện triển khai.

## Những sai lầm thường gặp khi lưu bằng chứng

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ lưu trạng thái pass/fail | Không biết policy và input nào đã được đánh giá | Lưu version/digest policy, input hash, phạm vi và engine version |
| Dùng tên branch thay commit SHA | Không xác định được chính xác mã đã chạy | Lưu commit bất biến |
| Lưu report nhưng không liên kết plan | Không chứng minh report áp dụng cho plan đã deploy | Gắn plan artifact ID/hash vào report và approval |
| Policy được sửa trực tiếp trên UI | Lịch sử thay đổi không đầy đủ hoặc khó review | Quản lý policy qua Git và audit mọi thay đổi cấu hình |
| Dùng tag có thể di chuyển mà không lưu digest | Không tái hiện được policy thực tế | Lưu commit SHA/digest và bảo vệ release tag |
| Log có secret hoặc toàn bộ state | Tăng nguy cơ rò rỉ dữ liệu | Lưu summary, redaction và artifact nhạy cảm trong kho riêng |
| Exception không có ngày hết hạn | Vi phạm được miễn trừ vô thời hạn | Bắt buộc owner, approver, scope và expiry |
| Chỉ đánh giá trong pull request | Không phát hiện drift hoặc thay đổi ngoài IaC | Đánh giá định kỳ và thu thập runtime evidence |
| Không lưu kết quả apply | Không biết plan pass có thực sự được triển khai không | Liên kết evaluation, approval, pipeline run và cloud audit |
| Cập nhật policy mà không chạy decision diff | Có thể chặn diện rộng hoặc vô tình nới lỏng kiểm soát | Test trên dữ liệu đại diện và rollout theo giai đoạn |

## Quy trình xây dựng chương trình bằng chứng và lịch sử policy

Một tổ chức có thể triển khai theo trình tự sau:

1. **Xác định yêu cầu kiểm soát:** chuyển yêu cầu bảo mật, vận hành và tuân thủ thành rule có thể kiểm tra.
2. **Xác định chủ sở hữu policy:** mỗi nhóm rule có owner, reviewer và quy trình phê duyệt.
3. **Quản lý policy trong Git:** dùng pull request, commit, test và release tag bất biến.
4. **Định nghĩa evidence schema:** thống nhất evaluation ID, source revision, policy digest, input hash, decision, approval và deployment ID.
5. **Tích hợp pipeline:** thu thập bằng chứng từ source scan, plan, approval, apply và post-deploy verification.
6. **Bảo vệ evidence store:** kiểm soát quyền, mã hóa, retention, versioning và chống sửa đổi.
7. **Quản lý exception/remediation:** gắn owner, scope, expiry, ticket và bằng chứng hoàn tất.
8. **Thiết lập đánh giá liên tục:** quét định kỳ, drift detection, cloud inventory và audit event.
9. **Theo dõi chỉ số:** coverage, evaluation success, violation, remediation time, exception age và evidence completeness.
10. **Rà soát và cải tiến:** phân tích decision diff khi đổi policy, cập nhật test và điều chỉnh rollout dựa trên tác động thực tế.

## Checklist cho mỗi lần đánh giá tuân thủ

- Đã xác định repository, commit SHA và phạm vi file/resource được đánh giá chưa?
- Policy bundle, version, commit/digest và engine version có được lưu chưa?
- Input là source, plan hay inventory; schema và phạm vi có rõ không?
- Plan hash, state key, workspace, account/project và region có được liên kết chưa?
- Kết quả từng rule có decision, severity, resource và lý do không?
- Finding và exception có owner, approver, scope và thời hạn không?
- Approval có tham chiếu đúng plan hash và môi trường không?
- Apply result có liên kết với pipeline run và danh tính thực thi không?
- Runtime evidence hoặc cloud audit có xác nhận trạng thái thực tế không?
- Hồ sơ có hash/chữ ký và được lưu trong kho có kiểm soát không?
- Secret, token và nội dung state nhạy cảm đã được loại khỏi report chưa?
- Thời hạn lưu và quyền truy cập bằng chứng có phù hợp không?

## Checklist cho mỗi lần thay đổi chính sách

- Mục tiêu, yêu cầu kiểm soát và phạm vi ảnh hưởng đã được mô tả chưa?
- Policy change có pull request, commit và reviewer chịu trách nhiệm không?
- Test có bao phủ allow, deny, boundary, missing value và exception không?
- Đã chạy policy cũ và mới trên cùng dữ liệu để tạo decision diff chưa?
- Các nhóm, repository và môi trường bị ảnh hưởng đã được xác định chưa?
- Version, commit SHA/digest và release notes đã được tạo chưa?
- Có kế hoạch observe/warn/enforce phù hợp với mức rủi ro không?
- Exception cũ có cần thay đổi hoặc thu hồi không?
- Có cách rollback policy về phiên bản đã biết mà không làm thay đổi hạ tầng ngoài ý muốn không?
- Bằng chứng phát hành và thời điểm policy có hiệu lực đã được lưu chưa?

Theo dõi bằng chứng tuân thủ và lịch sử thay đổi chính sách giúp biến policy thành một phần có thể kiểm toán của vòng đời IaC. Khi mỗi lần đánh giá được gắn với đúng commit, policy digest, input, môi trường, quyết định và kết quả triển khai; đồng thời mỗi thay đổi policy có review, test, decision diff và lịch sử phát hành, tổ chức có thể giải thích vì sao một thay đổi được cho phép, chứng minh kiểm soát đã được thực thi và phát hiện khi trạng thái thực tế không còn phù hợp.
