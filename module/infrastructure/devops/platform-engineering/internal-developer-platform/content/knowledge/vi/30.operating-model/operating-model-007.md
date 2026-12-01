# Tổ chức review kiến trúc và thay đổi chính sách có đại diện người dùng

## 1. Vì sao review kiến trúc cần tiếng nói của người dùng?

Internal Developer Platform (IDP) là sản phẩm nội bộ mà developer, service owner, platform operator và các nhóm bảo mật sử dụng để tạo service, cấp tài nguyên, triển khai và vận hành workload. Những quyết định kiến trúc của nền tảng thường trở thành quy tắc mà nhiều nhóm phải tuân theo: template nào được hỗ trợ, cách định danh service, môi trường nào được cấp, network exposure mặc định ra sao, cần approval ở bước nào và thông tin vận hành được hiển thị ở đâu.

Nếu review kiến trúc chỉ có người thiết kế platform và chuyên gia kỹ thuật, quyết định có thể đúng về mặt hệ thống nhưng tạo ra ma sát cho người dùng. Một API có thể nhất quán nhưng quá khó để developer hiểu; một policy có thể giảm rủi ro nhưng buộc mọi thay đổi nhỏ phải chờ approval; một template có thể chuẩn hóa tốt nhưng không phù hợp với workload đặc thù. Các vấn đề này thường chỉ xuất hiện khi nhóm sử dụng thử hoặc phải vận hành theo quyết định mới.

Tổ chức review kiến trúc và thay đổi chính sách có đại diện người dùng nghĩa là đưa tiếng nói của các vai trò chịu tác động vào quy trình trước khi quyết định được chốt, trong lúc triển khai và sau khi áp dụng. Đại diện người dùng không thay thế chuyên môn kiến trúc, bảo mật hay vận hành. Họ giúp hội đồng hiểu công việc thực tế, đánh giá tác động và kiểm chứng liệu giải pháp có thể sử dụng được trong bối cảnh của các nhóm.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, mô hình vận hành cần cân bằng ba mục tiêu: giữ nền tảng an toàn và nhất quán, cho phép các nhóm giao hàng nhanh, và bảo đảm các quyết định có thể giải thích, thử nghiệm, phản hồi và điều chỉnh.

## 2. Phạm vi của architecture review và policy review

Hai loại review có phần giao nhau nhưng không hoàn toàn giống nhau.

| Hoạt động | Nội dung xem xét | Ví dụ trong IDP |
|---|---|---|
| Architecture review | Cấu trúc hệ thống, ranh giới thành phần, luồng dữ liệu, tích hợp, khả năng mở rộng, độ tin cậy và trade-off | Chọn mô hình provisioning controller, service catalog và workflow engine |
| Policy review | Quy tắc cho phép, giới hạn, điều kiện và bằng chứng phải đáp ứng | Thay đổi default network exposure, secret access hoặc approval rule |
| Product/design review | Khả năng tìm hiểu, sử dụng và hoàn thành tác vụ | Thiết kế lại luồng tạo service và trang theo dõi operation |
| Operational readiness review | Khả năng triển khai, hỗ trợ, quan sát và phục hồi | Runbook, alert, ownership, rollback và support path |
| Security/privacy review | Rủi ro truy cập, dữ liệu, threat model và kiểm soát | Workload identity, audit retention, tenant isolation |

Một thay đổi lớn có thể cần nhiều góc nhìn. Ví dụ, chuyển sang mô hình workload identity mới vừa là thay đổi kiến trúc, vừa thay đổi policy cấp quyền, luồng onboarding và trách nhiệm vận hành. Không nên tách các review thành những cuộc họp độc lập mà không có một decision record tổng hợp.

### 2.1. Quyết định nào cần review?

Các quyết định thường cần review liên nhóm gồm:

- Thay đổi public contract của self-service API hoặc service catalog schema.
- Thay đổi golden path, project template hoặc runtime baseline.
- Thay đổi policy về identity, network, secrets, data classification hoặc approval.
- Thay đổi mô hình tenancy, resource ownership hoặc cost allocation.
- Tích hợp provider hoặc hệ thống nội bộ có quyền rộng.
- Thay đổi ảnh hưởng tới nhiều team, production workload hoặc dữ liệu quan trọng.
- Loại bỏ capability, API version, runtime hoặc template đang được sử dụng.

Không phải mọi thay đổi code đều cần hội đồng. Sửa lỗi nhỏ trong implementation có thể đi qua review kỹ thuật thông thường nếu không thay đổi contract, policy hoặc phạm vi tác động. Mô hình tốt cần phân loại theo mức rủi ro để review tương xứng.

## 3. Nguyên tắc tổ chức review có đại diện người dùng

Một quy trình review hữu ích cần có những nguyên tắc sau:

1. **Đại diện đúng nhóm chịu tác động:** người tham gia có kinh nghiệm trực tiếp với workload, quy trình hoặc capability bị thay đổi.
2. **Tham gia từ sớm:** mời người dùng khi còn có thể thay đổi phương án, không chỉ thông báo sau khi quyết định đã hoàn tất.
3. **Có bằng chứng:** dùng use case, dữ liệu vận hành, prototype, policy test và phản hồi thực tế thay cho ý kiến chung chung.
4. **Quyền quyết định rõ:** phân biệt người tư vấn, người phê duyệt, người chịu trách nhiệm và người có quyền chấp nhận rủi ro.
5. **Tương xứng với rủi ro:** thay đổi nhỏ có thể review bất đồng bộ; thay đổi lớn cần đánh giá tác động và thử nghiệm rộng hơn.
6. **Minh bạch:** công bố proposal, quyết định, lý do, ngoại lệ và thời điểm có hiệu lực.
7. **Có khả năng phản hồi:** người dùng có đường gửi vấn đề, yêu cầu xem xét lại và đề xuất điều chỉnh.
8. **Không biến đại diện thành người phát ngôn duy nhất:** ý kiến của một người không mặc nhiên đại diện cho toàn bộ nhóm.

Đại diện người dùng cần có khả năng ảnh hưởng thực chất đến lựa chọn. Nếu họ chỉ được mời nghe thông báo mà không có thời gian đặt câu hỏi hoặc không thấy phản hồi được ghi nhận, cơ chế đại diện sẽ mất giá trị.

## 4. Xác định nhóm stakeholder cần có tiếng nói

Thành phần tham gia phụ thuộc vào loại quyết định. Không cần mời tất cả mọi vai trò vào mọi review, nhưng cần xác định ai chịu tác động trực tiếp và ai có chuyên môn cần thiết.

Các nhóm thường gặp trong IDP:

| Nhóm | Góc nhìn cần mang vào review |
|---|---|
| Application developer | Tác vụ tạo service, cấu hình, deploy, tìm tài liệu và xử lý lỗi |
| Service owner/tech lead | Ownership, dependency, SLO, migration và trách nhiệm vận hành |
| Developer mới onboard | Khả năng hiểu thuật ngữ, tìm đường đi và hoàn thành tác vụ đầu tiên |
| Developer của workload đặc thù | Nhu cầu khác với golden path thông thường, giới hạn và ngoại lệ |
| Platform engineering | Kiến trúc, API, workflow, khả năng mở rộng và vận hành control plane |
| SRE/operations | Reliability, alert, incident, capacity, recovery và support |
| Security/privacy | Threat model, access policy, data handling và audit |
| FinOps/finance | Quota, cost visibility, chargeback và tác động ngân sách |
| Product/design/research | Discovery, usability, accessibility và feedback loop |
| Architecture/technical governance | Tiêu chuẩn, dependency liên hệ thống và tính nhất quán dài hạn |

Một nhóm review có thể có core members ổn định và invited representatives theo chủ đề. Ví dụ, thay đổi database provisioning cần service owner đang vận hành database, platform provisioner, security/data representative và người chịu trách nhiệm chi phí.

## 5. Chọn và duy trì đại diện người dùng

Đại diện nên được chọn dựa trên trải nghiệm thực tế và khả năng phản ánh nhu cầu của nhóm, không chỉ dựa vào chức danh hoặc mức độ thân thiết với đội platform.

### 5.1. Tiêu chí lựa chọn

- Đang thực hiện các tác vụ liên quan tới quyết định được review.
- Đại diện được nhiều loại workload hoặc mức độ trưởng thành khác nhau khi phù hợp.
- Có thể mô tả vấn đề và trade-off từ trải nghiệm thực tế.
- Có thời gian đọc proposal và tham gia đúng hạn.
- Có kênh thu thập ý kiến từ đồng nghiệp trong nhóm.
- Có thể nêu rõ khi ý kiến của mình chỉ phản ánh một trường hợp.

Nên có sự cân bằng giữa người dùng thường xuyên và người mới. Người dùng lâu năm hiểu workaround và giới hạn hệ thống; người mới phát hiện thuật ngữ hoặc luồng không hiển nhiên. Nhóm chỉ gồm power users có thể vô tình thiết kế nền tảng theo cách chỉ người đã biết hệ thống mới sử dụng được.

### 5.2. Cơ chế nhiệm kỳ và luân phiên

Có thể dùng nhiệm kỳ có thời hạn, luân phiên đại diện giữa các team hoặc mời đại diện theo từng proposal. Nhiệm kỳ giúp tích lũy kiến thức và giữ liên tục; luân phiên giúp giảm phụ thuộc vào một vài cá nhân và mở rộng cơ hội tham gia.

Khi đại diện thay đổi, cần bàn giao proposal đang mở, decision record, các ngoại lệ và vấn đề chưa giải quyết. Không nên để quyết định quan trọng phụ thuộc vào ký ức của người đã rời vai trò.

### 5.3. Thu thập ý kiến rộng hơn hội đồng

Một đại diện không thể dự mọi tình huống của team. Có thể kết hợp:

- Khảo sát ngắn theo chủ đề.
- Open office hour hoặc design review.
- Pilot với nhóm người dùng khác nhau.
- Usability test theo tác vụ.
- RFC comment công khai trong nội bộ.
- Phân tích support ticket và usage data.
- Phỏng vấn service owner bị ảnh hưởng trực tiếp.

Phải ghi rõ nguồn bằng chứng và số lượng người tham gia. Không nên diễn giải một cuộc phỏng vấn nhỏ như sự đồng thuận của toàn tổ chức.

## 6. Cấu trúc governance: core group và review theo chủ đề

Một mô hình thực tế có thể gồm ba lớp:

**Core architecture and policy group** duy trì nguyên tắc, tiêu chuẩn, lịch review và quyết định các thay đổi có phạm vi rộng. Nhóm này gồm đại diện platform, architecture, security/operations và đại diện developer/service owner.

**Domain reviewers** được mời khi proposal liên quan tới domain cụ thể như identity, networking, data, CI/CD, runtime hoặc cost. Họ kiểm tra chuyên sâu trong phạm vi chuyên môn.

**User representatives/community** cung cấp trải nghiệm thực tế, review use case, thử nghiệm proposal và phản ánh tác động tới các nhóm. Họ có thể tham gia core group theo nhiệm kỳ hoặc được mời theo proposal.

Mô hình này giữ được tính liên tục mà không bắt mọi người tham gia mọi cuộc họp. Điều quan trọng là quyết định cuối cùng và lý do phải được ghi ở một nơi chung, có thể tìm lại.

### 6.1. Decision rights

Quyền quyết định cần được định nghĩa theo loại vấn đề:

- Technical owner chịu trách nhiệm đề xuất và giải thích thiết kế.
- Domain reviewer xác nhận các yêu cầu thuộc chuyên môn của mình.
- User representative phản ánh tác động, kiểm tra use case và có quyền yêu cầu làm rõ hoặc thử nghiệm thêm.
- Policy owner phê duyệt quy tắc trong phạm vi được giao.
- Security/risk authority chấp nhận rủi ro hoặc ngoại lệ theo thẩm quyền.
- Architecture group quyết định các nguyên tắc và contract liên nhóm.
- Product/platform lead chịu trách nhiệm về ưu tiên, nguồn lực và kế hoạch rollout.

Không nên để đại diện người dùng một mình chịu trách nhiệm phê duyệt rủi ro bảo mật hoặc quyết định kỹ thuật vượt thẩm quyền. Cũng không nên để người viết proposal tự phê duyệt ngoại lệ rủi ro cao mà không có review độc lập.

## 7. Phân loại review theo mức độ tác động

Review cần tương xứng với blast radius, độ khó đảo ngược và mức độ ảnh hưởng tới người dùng.

| Mức | Đặc điểm | Cách review gợi ý |
|---|---|---|
| Low | Nội bộ một component, không đổi contract/policy, dễ rollback | Peer review và ghi chú ngắn |
| Medium | Ảnh hưởng một capability hoặc một số team; có migration nhưng tương thích | RFC ngắn, domain review và đại diện người dùng liên quan |
| High | Ảnh hưởng nhiều team, security boundary, API/schema hoặc production workflow | Architecture/policy review chính thức, impact assessment, pilot và approval rõ |
| Critical | Thay đổi trust boundary, dữ liệu nhạy cảm, quyền đặc biệt hoặc khả năng phục hồi toàn nền tảng | Threat/risk review chuyên sâu, user impact review, rollout có kiểm soát và contingency plan |

Độ khẩn cấp không làm mất nhu cầu ghi nhận quyết định. Với incident, có thể dùng emergency path để khôi phục dịch vụ; sau đó cần retrospective review, ghi lại lý do, phạm vi tạm thời và thời hạn loại bỏ biện pháp khẩn cấp.

## 8. RFC: mời review trước khi chốt phương án

Request for Comments (RFC) là tài liệu đề xuất một thay đổi để các bên liên quan có thể đọc, đặt câu hỏi và góp ý trước khi quyết định. RFC nên đủ ngắn để đọc được nhưng đủ thông tin để đánh giá tác động.

Một RFC cho IDP nên gồm:

1. **Problem statement:** vấn đề và người dùng đang gặp phải.
2. **Goals/non-goals:** mục tiêu và phạm vi không giải quyết.
3. **Current behavior:** cách hoạt động hiện tại, dữ liệu hoặc bằng chứng liên quan.
4. **Proposal:** kiến trúc hoặc policy được đề xuất.
5. **Alternatives:** các phương án đã cân nhắc và lý do loại bỏ.
6. **User impact:** vai trò, team, workload và tác vụ bị ảnh hưởng.
7. **Security/reliability/cost impact:** thay đổi về quyền, dữ liệu, vận hành và chi phí.
8. **Migration/compatibility:** cách chuyển đổi consumer và xử lý legacy.
9. **Rollout/rollback:** pilot, rollout ring, success criteria và điều kiện dừng.
10. **Open questions:** điểm còn chưa rõ và người cần trả lời.
11. **Decision owner/deadline:** ai quyết định và thời hạn nhận phản hồi.

RFC cần có bản tóm tắt cho người không chuyên sâu. Đại diện người dùng không nên phải tự suy luận từ sơ đồ hạ tầng để hiểu điều gì thay đổi trong công việc của họ.

### 8.1. Thời gian review và cách phản hồi

Proposal cần có thời hạn phản hồi hợp lý, phụ thuộc độ phức tạp và mức tác động. Một thay đổi nhỏ có thể cần vài ngày làm việc; thay đổi lớn ảnh hưởng nhiều team cần thời gian để đại diện thu thập ý kiến và thử nghiệm.

Comment nên được phân loại: câu hỏi cần làm rõ, rủi ro, yêu cầu thay đổi, use case chưa hỗ trợ hoặc ý kiến đồng thuận. Người đề xuất phải phản hồi từng vấn đề trọng yếu và ghi rõ cách xử lý.

Im lặng không nên mặc nhiên được xem là đồng thuận đối với thay đổi có rủi ro cao. Nếu một nhóm không phản hồi, decision owner cần xác định có thể tiếp tục hay cần mời đại diện khác.

## 9. ADR: ghi lại quyết định và lý do

Architecture Decision Record (ADR) lưu quyết định đã được đưa ra, bối cảnh, phương án và hệ quả. RFC là tài liệu để thảo luận trước quyết định; ADR là bản ghi kết quả sau quyết định.

ADR nên có:

- ID và tiêu đề.
- Trạng thái: proposed, accepted, rejected, superseded hoặc deprecated.
- Bối cảnh và vấn đề.
- Quyết định đã chọn.
- Phương án thay thế.
- Hệ quả tích cực và trade-off.
- Nhóm/role đã tham gia review.
- Link tới RFC, evidence, policy test và rollout plan.
- Ngày quyết định và điều kiện xem xét lại.

ADR không cần ghi lại toàn bộ cuộc họp. Nó phải giúp người đọc tương lai hiểu vì sao lựa chọn được đưa ra và điều kiện nào khiến cần xem xét lại.

### 9.1. Decision log cho policy

Policy change cũng cần decision record. Ghi rõ policy owner, version, rule thay đổi, đối tượng bị ảnh hưởng, lý do, exception, ngày hiệu lực và cách đánh giá sau rollout. Nếu policy được quản lý bằng code, decision record cần trỏ tới commit/release tương ứng.

## 10. Quy trình review từ đề xuất tới quyết định

Một lifecycle tiêu chuẩn có thể gồm các bước sau:

1. **Intake:** ghi nhận vấn đề, owner, nhóm chịu tác động và mức khẩn cấp.
2. **Triage:** phân loại low/medium/high/critical và xác định reviewer cần thiết.
3. **Discovery:** thu thập use case, dữ liệu, support trend và giới hạn hiện tại.
4. **Draft RFC:** mô tả phương án, lựa chọn thay thế và impact assessment.
5. **User consultation:** mời đại diện đọc, phỏng vấn hoặc thử prototype.
6. **Domain review:** đánh giá kiến trúc, security, operations, privacy và cost.
7. **Resolve comments:** xử lý câu hỏi, ghi nhận bất đồng và cập nhật proposal.
8. **Decision:** người có thẩm quyền chấp nhận, từ chối hoặc yêu cầu thêm bằng chứng.
9. **Record:** tạo ADR/policy decision record.
10. **Pilot and rollout:** triển khai trong phạm vi nhỏ, theo dõi tiêu chí thành công.
11. **Post-change review:** thu thập phản hồi và kiểm tra tác động thực tế.

```mermaid
flowchart TD
    A[Problem or policy change proposed] --> B[Classify impact and risk]
    B --> C[Identify affected users and reviewers]
    C --> D[Draft RFC and impact assessment]
    D --> E[User consultation and domain review]
    E --> F[Resolve comments and record dissent]
    F --> G{Decision authority}
    G -->|Needs more evidence| D
    G -->|Reject| H[Record decision and rationale]
    G -->|Approve| I[Create ADR and version policy]
    I --> J[Pilot with representative teams]
    J --> K{Success and safety criteria met?}
    K -->|No| L[Pause, revise or rollback]
    L --> D
    K -->|Yes| M[Progressive rollout]
    M --> N[Post-change review and feedback]
```

## 11. Tổ chức policy change như một vòng đời riêng

Policy không chỉ là file cấu hình. Nó quyết định ai được làm gì, trong điều kiện nào, dữ liệu nào được sử dụng và ngoại lệ được xử lý ra sao. Thay đổi policy có thể ảnh hưởng tới hàng trăm service cùng lúc dù chỉ sửa một dòng rule.

Một policy lifecycle nên có:

- Owner và mục đích nghiệp vụ rõ ràng.
- Phạm vi resource, identity, environment và action.
- Rationale và risk model.
- Version, effective date và changelog.
- Test case allow/deny và regression test.
- User impact assessment và migration path.
- Exception/appeal process.
- Monitoring và cách thu hồi policy nếu gây tác động ngoài dự kiến.

### 11.1. Thay đổi policy có thể ảnh hưởng ngược

Policy mới có thể khiến service đang hợp lệ bị deny ở lần deploy tiếp theo, hoặc buộc owner phải thêm metadata trước một deadline. Cần kiểm tra cả request mới và workload hiện tại. Không nên bật enforcement ngay mà chưa biết số consumer bị ảnh hưởng.

### 11.2. Policy là contract giữa platform và người dùng

Policy cần được công bố bằng ngôn ngữ người dùng có thể hiểu: yêu cầu gì, vì sao, áp dụng cho ai, từ khi nào và cần làm gì để tuân thủ. Reason code máy đọc được cần đi kèm thông điệp có hướng xử lý. Điều này giúp giảm support ticket và tránh developer tìm cách lách policy vì không hiểu mục đích.

## 12. Đánh giá tác động trước khi đổi policy

Impact assessment nên trả lời ai bị ảnh hưởng, mức độ ảnh hưởng và cần hỗ trợ gì.

Các câu hỏi:

- Bao nhiêu team, service, project và environment bị ảnh hưởng?
- Có workload production hoặc dữ liệu nhạy cảm không?
- Policy hiện tại đang được sử dụng theo cách nào?
- Có consumer legacy hoặc integration không hỗ trợ rule mới không?
- Thay đổi có yêu cầu sửa template, metadata, permission hoặc pipeline không?
- Có thể tự động phát hiện và tạo remediation PR không?
- Có ảnh hưởng tới thời gian provisioning, deployment hoặc approval không?
- Có nhóm nào cần ngoại lệ hợp lệ vì workload đặc thù không?
- Có thể rollout theo team, environment hoặc resource class không?
- Điều kiện nào khiến phải pause hoặc rollback?

Nên dùng catalog, policy evaluation logs, SBOM/resource inventory và telemetry để xác định phạm vi. Dữ liệu cần được tổng hợp theo team/service và quyền truy cập; không nên chia sẻ chi tiết nhạy cảm rộng hơn mục đích review.

## 13. Tham vấn người dùng một cách có cấu trúc

Tham vấn không chỉ là gửi RFC và chờ comment. Người dùng cần được cung cấp đủ bối cảnh và cách phản hồi phù hợp.

Các cách tham vấn:

- **Scenario walkthrough:** đại diện đi qua một tác vụ thực tế với policy mới.
- **Prototype/policy simulation:** cho thấy request nào sẽ được allow/deny trước khi enforcement.
- **Office hour:** hỏi đáp trực tiếp với policy owner và platform engineer.
- **Representative review:** một nhóm đại diện tổng hợp phản hồi từ nhiều team.
- **Pilot:** áp dụng ở nhóm tự nguyện hoặc workload có điều kiện phù hợp.
- **Survey/interview:** đo mức hiểu, mức tác động và khó khăn.

Khi thu thập phản hồi, hỏi người dùng về công việc và hậu quả cụ thể: “Bước nào bị chặn?”, “Bạn cần thay đổi gì để tiếp tục?”, “Có workload nào không thể áp dụng rule này?” Tránh chỉ hỏi “Bạn có đồng ý với policy không?” vì câu trả lời không cung cấp đủ thông tin thiết kế.

### 13.1. Ghi nhận ý kiến bất đồng

Không phải mọi nhóm đều đồng ý. Decision record nên ghi bất đồng trọng yếu, bằng chứng được đưa ra và lý do decision owner vẫn chọn phương án cuối cùng. Bất đồng có thể chỉ ra một nhóm use case chưa được hỗ trợ hoặc một trade-off cần theo dõi.

Đại diện người dùng không có nghĩa mọi đề xuất phải được chấp nhận. Nhưng mọi phản hồi quan trọng cần được trả lời và có lý do rõ nếu không được đưa vào quyết định.

## 14. Policy simulation và shadow mode

Trước khi enforcement, có thể chạy policy mới ở chế độ mô phỏng hoặc shadow mode để biết rule sẽ tác động tới request thực tế như thế nào.

Shadow mode có thể:

- Đánh giá policy mới nhưng không chặn request.
- Ghi decision dự kiến và reason code.
- So sánh kết quả với policy hiện hành.
- Xác định false positive, consumer legacy và nhóm cần migration.
- Tạo báo cáo theo team, resource type và environment.

Shadow mode cần kiểm soát dữ liệu và không được vô tình thực hiện side effect. Nếu policy engine chỉ mô phỏng một phần context, báo cáo phải nêu giới hạn. Không coi kết quả shadow là bảo đảm tuyệt đối khi enforcement thật.

### 14.1. Test case cho policy

Mỗi policy nên có test case:

- Request hợp lệ được allow.
- Request thiếu metadata bị deny với reason phù hợp.
- Request vượt resource scope bị deny.
- Role hoặc workload identity không đủ quyền bị deny.
- Exception còn hiệu lực được áp dụng đúng phạm vi.
- Exception hết hạn bị từ chối.
- Environment khác nhau nhận policy đúng.
- Legacy resource được xử lý theo migration rule.
- Không có dữ liệu/context cần thiết thì policy fail theo hành vi đã định nghĩa.

Policy test cần chạy trong CI và trước khi promote policy bundle. Regression test giúp tránh một thay đổi nhỏ vô tình mở quyền hoặc chặn nhầm workload.

## 15. Rollout policy theo giai đoạn

Sau khi review và test, không nhất thiết bật policy mới cho toàn tổ chức cùng một thời điểm.

Một rollout có thể gồm:

1. **Internal test:** kiểm tra với platform team và test workload.
2. **Pilot:** áp dụng cho một số team đại diện và workload không quá rủi ro.
3. **Warn mode:** hiển thị cảnh báo và remediation trước khi chặn, nếu policy cho phép giai đoạn chuyển tiếp.
4. **Enforce by ring:** bật theo team, resource class hoặc environment.
5. **Broad enforcement:** áp dụng rộng sau khi tiêu chí pilot đạt.
6. **Legacy retirement:** kết thúc grace period và xử lý ngoại lệ còn lại.

Với policy bảo vệ một rủi ro đang bị khai thác, có thể cần enforcement khẩn cấp thay vì rollout chậm. Trong trường hợp đó, cần ghi lý do, phạm vi tối thiểu, cách hỗ trợ người dùng và post-incident review. Không nên tạo ngoại lệ rộng không có thời hạn chỉ để giảm support burden.

### 15.1. Success và stop criteria

Trước pilot, xác định tiêu chí:

- Tỷ lệ request bị deny ngoài dự kiến.
- Số service cần remediation và tỷ lệ remediation thành công.
- Tác động tới provisioning/deployment lead time.
- Số exception được yêu cầu và lý do.
- Sự cố security/reliability phát sinh.
- Mức hiểu policy qua phản hồi người dùng.
- Khả năng rollback policy bundle.

Nếu false positive vượt ngưỡng hoặc workload quan trọng bị gián đoạn, pause rollout và điều tra. Nếu có rủi ro bảo mật thực tế, không tự động rollback policy về trạng thái kém an toàn; cần chọn mitigation được phê duyệt.

## 16. Exception, appeal và xử lý trường hợp đặc thù

Một policy chuẩn không thể dự đoán mọi workload. Exception là cơ chế quản lý trường hợp đặc biệt có kiểm soát, không phải đường vòng mặc định.

Exception request nên có:

- Policy/rule bị ảnh hưởng và resource cụ thể.
- Mục đích nghiệp vụ và lý do không thể tuân thủ ngay.
- Risk assessment và biện pháp giảm thiểu.
- Owner chịu trách nhiệm và approver có thẩm quyền.
- Scope, environment và thời hạn.
- Kế hoạch remediation hoặc ngày review.
- Bằng chứng kiểm thử và audit reference.

Appeal là yêu cầu xem xét lại quyết định policy khi người dùng cho rằng rule được áp dụng sai hoặc context chưa được xem xét. Quy trình appeal cần có người xử lý, thời hạn phản hồi, reason code và đường escalation. Appeal không tự động cấp quyền trong lúc chờ xử lý.

### 16.1. Phân biệt exception và bug

Nếu request bị deny do policy engine đọc sai team owner hoặc dữ liệu catalog stale, đó có thể là lỗi dữ liệu/implementation chứ không phải trường hợp cần exception. Cần có cách phân loại để người dùng không phải xin ngoại lệ cho một lỗi hệ thống.

## 17. Quản lý thay đổi kiến trúc ảnh hưởng tới developer workflow

Thay đổi kiến trúc IDP thường đi kèm migration cho consumer. Ví dụ chuyển từ synchronous provisioning API sang asynchronous operation API có thể thay đổi cách client theo dõi trạng thái.

Review cần xem:

- API compatibility và versioning.
- Client/CLI/automation consumer inventory.
- Workflow state đang chạy và khả năng resume.
- Data migration và backfill.
- Template/golden path cần cập nhật.
- Documentation, example và SDK.
- Support team và runbook.
- Deprecation window và sunset date.
- Rollback/forward recovery.

Đại diện developer cần thử luồng mới trong bối cảnh thật. Một API mới có thể tốt hơn về kiến trúc nhưng làm script cũ không còn hoạt động. Nếu migration có thời hạn, cần công bố rõ ai bị ảnh hưởng và cách kiểm tra mức độ sẵn sàng.

## 18. Ví dụ xuyên suốt: thay đổi policy network exposure mặc định

Đội Platform đề xuất thay đổi template service mới từ mặc định tạo ingress public sang ingress private. Mục tiêu là giảm exposure ngoài ý muốn. Thay đổi có thể ảnh hưởng developer cần endpoint public cho webhook, mobile client hoặc tích hợp đối tác.

**Bước 1 — Intake:** policy owner mô tả rủi ro của public ingress mặc định, xác định service mới và template liên quan. Mức review được xếp High vì ảnh hưởng nhiều team và luồng triển khai.

**Bước 2 — Đại diện người dùng:** mời developer từ Commerce và Logistics, service owner đang vận hành webhook public, security reviewer, network/platform engineer và product designer. Đại diện mô tả các use case cần public endpoint và cách họ đang xin quyền.

**Bước 3 — RFC:** đề xuất private ingress làm default, thêm lựa chọn public có justification và approval theo data classification. RFC mô tả migration cho template, policy reason code, tác động tới service hiện tại và kế hoạch rollout.

**Bước 4 — Simulation:** chạy policy ở shadow mode trên request/template mới, xác định nhóm service sẽ bị ảnh hưởng và số trường hợp cần public access. Kết quả cho thấy một số workload webhook hợp lệ cần public endpoint có kiểm soát.

**Bước 5 — Điều chỉnh:** thêm capability khai báo ingress purpose, domain ownership và protection requirement. Public ingress yêu cầu owner, TLS và approval phù hợp; private ingress vẫn là default cho template mới.

**Bước 6 — Pilot:** áp dụng cho hai team đại diện. Đo request denial, thời gian tạo service, số lần xin hỗ trợ và lỗi endpoint connectivity. Người dùng kiểm thử cả webhook inbound lẫn service-to-service private traffic.

**Bước 7 — Decision:** policy group chấp nhận thay đổi với grace period cho template cũ và hướng dẫn migration. ADR ghi lý do, use case được hỗ trợ và điều kiện xem xét lại.

**Bước 8 — Rollout:** công bố ngày hiệu lực, cập nhật template/catalog/docs, bật policy theo team ring và theo dõi metrics. Exception cho workload legacy có owner và expiry.

| Thành phần | Quyết định |
|---|---|
| Default cho service mới | Private ingress |
| Public ingress | Cho phép theo purpose, domain và approval policy |
| Service hiện hữu | Không tự động đổi network; đánh giá theo migration plan |
| Template | Version mới dùng private default; bản cũ có deprecation date |
| Đại diện người dùng | Developer, service owner và team có webhook/public use case |
| Kiểm chứng | Shadow policy, pilot, usability test và connectivity test |
| Ngoại lệ | Theo resource cụ thể, owner, mitigation và expiry |
| Rollout | Theo team ring với stop criteria |

Ví dụ cho thấy đại diện người dùng giúp tìm ra use case hợp lệ trước khi policy được áp dụng rộng. Security objective vẫn được giữ, trong khi thiết kế có thêm cách hỗ trợ public endpoint có kiểm soát.

## 19. Ghi nhận quyết định, bất đồng và cam kết hành động

Sau review, cần có một bản ghi thống nhất để các team không phải dựa vào lời kể hoặc comment rời rạc.

Decision record nên trả lời:

- Vấn đề nào được xem xét?
- Ai tham gia và nhóm người dùng nào được đại diện?
- Bằng chứng và use case nào đã được cân nhắc?
- Phương án nào được chọn và vì sao?
- Ý kiến bất đồng trọng yếu nào còn tồn tại?
- Điều kiện, giới hạn hoặc exception nào được chấp nhận?
- Ai chịu trách nhiệm thực hiện và ai theo dõi outcome?
- Ngày hiệu lực, review date và điều kiện xem xét lại là gì?

Action item cần owner và deadline. Nếu quyết định yêu cầu cập nhật template, API, documentation và support runbook, từng hạng mục phải được giao rõ; nếu không, policy có thể được phê duyệt nhưng trải nghiệm thực tế vẫn không sẵn sàng.

## 20. Truyền thông và hỗ trợ người dùng trước khi thay đổi có hiệu lực

Thông báo policy hoặc kiến trúc cần đến đúng đối tượng, đúng thời điểm và nêu rõ hành động cần thực hiện.

Một thông báo thay đổi nên có:

- Điều gì thay đổi và vì sao.
- Ai bị ảnh hưởng và ai không bị ảnh hưởng.
- Ngày có hiệu lực và các mốc chuyển tiếp.
- Tác động tới service hiện tại và request mới.
- Hướng dẫn kiểm tra mức độ ảnh hưởng.
- Migration guide, template/CLI version cần dùng.
- Cách xin exception hoặc appeal.
- Kênh hỗ trợ và owner.
- Link tới RFC, ADR và policy version.

Không chỉ gửi email hoặc đăng announcement rồi coi như đã truyền thông xong. Có thể dùng catalog banner, portal notification, CLI warning, release note và office hour. Thông báo cần được gắn với capability mà developer đang sử dụng.

## 21. Theo dõi sau quyết định và vòng phản hồi liên tục

Review không kết thúc khi proposal được chấp nhận. Sau rollout cần xem quyết định có tạo ra outcome dự kiến không và có tác động ngoài dự kiến nào xuất hiện.

Các hoạt động sau thay đổi:

- Theo dõi metric và alert liên quan.
- Thu thập feedback từ pilot và các team đã rollout.
- Kiểm tra support ticket, policy denial và exception request.
- Xem lại usability và accessibility của luồng mới.
- Đánh giá drift, reliability và security outcome.
- Kiểm tra migration/deprecation có hoàn thành đúng hạn.
- Cập nhật ADR nếu quyết định bị thay thế hoặc điều kiện thay đổi.

Đặt review checkpoint sau pilot, sau rollout rộng và sau khi hết grace period. Thời điểm cụ thể phụ thuộc mức rủi ro và nhịp công việc; policy có tác động production cần theo dõi sát hơn thay đổi nhãn trong catalog.

## 22. Metrics đánh giá chất lượng governance

Không nên đo governance chỉ bằng số cuộc họp hoặc số RFC đã duyệt. Các chỉ số cần phản ánh chất lượng quyết định, mức tham gia và hiệu quả triển khai.

| Nhóm | Metric gợi ý | Ý nghĩa |
|---|---|---|
| Participation | Tỷ lệ proposal có đại diện đúng nhóm chịu tác động | Tiếng nói người dùng có xuất hiện đúng lúc không? |
| Representation | Độ đa dạng role, team, workload và tenure | Có bỏ sót nhóm người dùng quan trọng không? |
| Review efficiency | Thời gian từ RFC tới decision, thời gian xử lý comment | Review có tạo độ trễ không cần thiết không? |
| Decision quality | Số quyết định phải đảo ngược, số vấn đề nghiêm trọng phát hiện sau rollout | Bằng chứng trước quyết định có đủ không? |
| Policy quality | False positive, appeal upheld, exception rate và exception age | Policy có chính xác và công bằng theo phạm vi không? |
| Adoption | Tỷ lệ team áp dụng policy/architecture mới đúng hạn | Migration có khả thi không? |
| Developer impact | Task completion, provisioning lead time, support ticket | Thay đổi có cải thiện công việc không? |
| Operational outcome | Incident, drift, rollback và reliability impact | Quyết định có duy trì vận hành an toàn không? |
| Transparency | Tỷ lệ decision record đầy đủ, action item quá hạn | Người dùng có thể hiểu và theo dõi quyết định không? |

Metric participation không nên trở thành mục tiêu mời đủ số người cho có. Chất lượng đại diện và mức ảnh hưởng thực tế quan trọng hơn số lượng người tham dự.

### 22.1. Theo dõi review burden

Nếu mọi thay đổi đều cần hội đồng, thời gian chờ sẽ tăng và nhóm có thể tìm đường né governance. Theo dõi tỷ lệ thay đổi được xử lý qua fast path, thời gian review theo risk tier và số lần RFC bị gửi lại vì thiếu thông tin. Mục tiêu là giảm lãng phí mà vẫn giữ đủ kiểm soát cho quyết định có tác động lớn.

## 23. Công cụ và nơi lưu trữ quy trình

Không nhất thiết cần một sản phẩm governance riêng. Có thể tổ chức workflow bằng các công cụ hiện có nếu chúng giữ được traceability và quyền truy cập.

Một bộ công cụ thường gồm:

- Repository chứa RFC, ADR và policy-as-code.
- Issue tracker cho action item, exception và migration.
- CI kiểm tra schema, policy test và documentation link.
- Portal/catalog hiển thị policy, owner, version và trạng thái áp dụng.
- Analytics/dashboard theo dõi impact và adoption.
- Discussion channel hoặc office hour để trao đổi.
- Audit log cho approval và thay đổi policy.

Mỗi quyết định cần có ID ổn định. Link từ policy tới RFC/ADR, từ ADR tới pull request và từ rollout record tới metric giúp người vận hành truy ngược được lý do của trạng thái hiện tại.

## 24. Anti-patterns trong architecture và policy review

- **Review chỉ có platform experts:** bỏ sót workflow và ràng buộc của developer. Hãy mời người dùng chịu tác động.
- **Mời đại diện sau khi đã chốt:** feedback không còn ảnh hưởng tới phương án. Hãy tham gia từ discovery/RFC.
- **Một người đại diện cho mọi team:** không phản ánh workload đa dạng. Hãy dùng core members và invited representatives theo chủ đề.
- **Đồng nhất im lặng với đồng thuận:** nhóm bận có thể chưa đọc proposal. Hãy xác nhận phản hồi với thay đổi rủi ro cao.
- **RFC quá kỹ thuật:** người dùng không hiểu tác động. Hãy có summary theo tác vụ và user impact.
- **Không ghi bất đồng:** lý do quyết định bị mất và tranh luận lặp lại. Hãy lưu dissent cùng rationale.
- **Dùng hội đồng cho mọi thay đổi:** tạo bottleneck. Hãy phân loại risk tier và fast path.
- **Policy được ban hành mà không simulation:** không biết consumer nào bị chặn. Hãy chạy shadow mode và impact analysis.
- **Không có appeal/exception:** người dùng tìm cách bypass. Hãy cung cấp đường xử lý minh bạch, có thời hạn.
- **Không kiểm tra sau rollout:** policy có thể gây tác động xấu kéo dài. Hãy đặt checkpoint và metrics.
- **Đo governance bằng số cuộc họp:** không phản ánh quyết định tốt. Hãy đo outcome và developer impact.
- **Không có owner cho action item:** quyết định không được triển khai đồng bộ. Hãy gắn owner/deadline cho từng việc.

## 25. Kết luận

Review kiến trúc và thay đổi chính sách trong IDP cần kết hợp chuyên môn kỹ thuật với trải nghiệm của những người thực sự sử dụng nền tảng. Mô hình hiệu quả xác định đúng stakeholder, có đại diện developer/service owner tham gia từ sớm, phân loại review theo rủi ro, dùng RFC để thảo luận và ADR để lưu quyết định. Policy cần có owner, version, test, impact assessment, simulation, rollout và cơ chế appeal/exception rõ ràng.

Sau khi quyết định được đưa ra, cần truyền thông theo nhóm chịu tác động, hỗ trợ migration, theo dõi metric và thu thập feedback để điều chỉnh. Khi tiếng nói người dùng được phản ánh bằng use case và bằng chứng, còn quyền quyết định và trách nhiệm được ghi rõ, governance có thể giữ kiến trúc nhất quán và policy an toàn mà vẫn giúp developer hoàn thành công việc qua IDP với ít ma sát hơn.
