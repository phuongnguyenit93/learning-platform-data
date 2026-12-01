# Điều kiện chặn phát hành và cách quản lý ngoại lệ có thời hạn

Pipeline CI/CD cần có một điểm quyết định rõ ràng trước khi publish hoặc deploy artifact. Điểm này kiểm tra xem artifact có đáp ứng chính sách chuỗi cung ứng phần mềm hay không: có SBOM, có nguồn gốc build đáng tin cậy, có chữ ký hợp lệ, không có lỗ hổng vượt ngưỡng, không chứa secret và không vi phạm điều kiện license hoặc policy của tổ chức. Khi một điều kiện bắt buộc không đạt, pipeline phải chặn phát hành. Nếu tổ chức chấp nhận một rủi ro cụ thể trong thời gian giới hạn, ngoại lệ cần được phê duyệt, giới hạn đúng phạm vi và tự hết hiệu lực.

Trong GitLab CI/CD, các job scan tạo dữ liệu kiểm tra; một policy gate tổng hợp kết quả và quyết định `PASS`, `BLOCK` hoặc `WAIVED`; chỉ khi quyết định cho phép thì job publish/deploy mới được chạy. Cần tách việc phát hiện finding khỏi việc chấp nhận rủi ro: scanner vẫn ghi nhận finding, còn waiver chỉ thay đổi quyết định release trong phạm vi và thời gian đã được duyệt.

## 1. Release gate là gì?

Release gate là tập điều kiện bắt buộc mà một artifact phải đáp ứng trước khi được chuyển sang registry phát hành hoặc môi trường đích. Gate được đánh giá trên **artifact cụ thể** và thông tin build liên quan, không chỉ trên trạng thái chung của branch.

Một release gate thường xem xét:

- **SBOM**: có danh mục thành phần, phiên bản và quan hệ dependency cho đúng artifact.
- **Vulnerability scan**: không có finding vượt ngưỡng severity/risk đã định.
- **Secret detection**: không phát hiện credential còn hiệu lực trong source hoặc artifact.
- **License compliance**: thành phần và license đáp ứng chính sách sử dụng/phân phối.
- **Provenance**: biết artifact được tạo từ source, builder, workflow và tham số nào.
- **Signature/attestation**: chữ ký và attestation xác minh được, gắn với đúng digest.
- **Policy/configuration checks**: image, package, IaC và cấu hình triển khai không vi phạm quy tắc bắt buộc.

Gate nên chạy sau khi artifact được tạo và có đủ kết quả scan, nhưng trước khi artifact được publish vào kênh release hoặc deploy. Nếu có bước promotion qua nhiều môi trường, cần bảo đảm mọi môi trường dùng cùng artifact digest đã được đánh giá.

## 2. Phân loại kết quả quyết định

Nên dùng các trạng thái có ý nghĩa rõ ràng để pipeline và người vận hành hiểu vì sao release được phép hoặc bị chặn.

| Quyết định | Ý nghĩa | Hành vi pipeline |
|---|---|---|
| `PASS` | Tất cả kiểm tra bắt buộc đạt, không còn finding cần chặn. | Cho phép job publish/deploy tiếp tục. |
| `BLOCK` | Có finding vi phạm policy, thiếu bằng chứng bắt buộc hoặc công cụ kiểm tra không chạy được. | Policy job trả exit code khác 0; release dừng. |
| `WAIVED` | Có finding cụ thể được ngoại lệ hợp lệ, còn hạn và đúng phạm vi. | Cho phép tiếp tục trong giới hạn được phê duyệt; ghi lại waiver trong decision report. |
| `WARN` | Có cảnh báo chưa thuộc ngưỡng chặn của môi trường hiện tại. | Ghi nhận để theo dõi; không dùng `WARN` thay cho kiểm tra bắt buộc. |

`WAIVED` không có nghĩa finding đã biến mất hoặc được sửa. Báo cáo phải giữ finding gốc, ID waiver, người duyệt và thời điểm hết hạn. Khi waiver hết hạn, quyết định phải trở về `BLOCK` nếu finding vẫn còn và không có waiver mới hợp lệ.

## 3. Xác định điều kiện nào phải chặn phát hành

Không nên đặt mọi cảnh báo thành blocker, nhưng các điều kiện có thể dẫn đến compromise, vi phạm pháp lý hoặc không thể xác minh nguồn gốc artifact cần được xử lý nghiêm.

Ví dụ các điều kiện thường chặn release:

| Điều kiện | Ví dụ tình huống | Hành động mặc định |
|---|---|---|
| Artifact không xác định được nguồn | Không có commit SHA, pipeline ID hoặc build provenance cần thiết. | Block. |
| Digest không khớp | Digest được scan khác digest được publish/deploy. | Block. |
| Chữ ký/provenance không hợp lệ | Signature sai, signer không được tin cậy hoặc attestation không khớp subject digest. | Block. |
| SBOM thiếu hoặc lỗi | Không tạo được SBOM cho artifact cần phát hành, hoặc SBOM không parse được. | Block nếu SBOM là bằng chứng bắt buộc. |
| Lỗ hổng nghiêm trọng | Finding Critical/High vượt ngưỡng policy hoặc nằm trong danh sách exploited/known-bad. | Block theo ngưỡng đã phê duyệt. |
| Secret bị lộ | Phát hiện private key, token hoặc credential có thể sử dụng. | Block; thu hồi/rotate secret và điều tra. |
| License không tương thích | License bị cấm hoặc không có phê duyệt cho phân phối. | Block. |
| Scanner/policy engine không hoạt động | Job scan lỗi, report thiếu, report cũ hoặc policy engine không xác định được kết quả. | Fail closed cho release cần kiểm tra đó. |
| Artifact không đạt policy hạ tầng | Image chạy với cấu hình nguy hiểm hoặc IaC vi phạm guardrail bắt buộc. | Block. |

Ngưỡng vulnerability nên được xác định theo risk model của tổ chức. Có thể xét severity, exploitability, khả năng truy cập từ runtime, mức độ phơi bày, dữ liệu được xử lý và việc vulnerability có đang bị khai thác hay không. Không nên chỉ dựa vào điểm CVSS mà bỏ qua ngữ cảnh, nhưng cũng không dùng ngữ cảnh làm lý do bỏ qua finding mà không có bằng chứng.

### Ví dụ ma trận policy

| Mức độ | Ví dụ policy cho production | Cách xử lý |
|---|---|---|
| Critical, known exploited hoặc malicious package | Không cho phát hành khi còn finding chưa xử lý. | Block; ngoại lệ chỉ theo quy trình break-glass cấp cao nếu policy tổ chức cho phép. |
| Critical chưa có exploit đã biết | Block mặc định; xem xét ngoại lệ rất hẹp khi có biện pháp giảm thiểu đã xác minh. | Block hoặc waiver có thời hạn và phê duyệt cao. |
| High | Block nếu reachable/exposed hoặc vượt SLA; có thể cho phép theo đánh giá rủi ro cụ thể. | Block hoặc waiver có owner và ticket remediation. |
| Medium/Low | Theo dõi, xử lý theo SLA hoặc ngưỡng của sản phẩm. | Warn hoặc backlog; không âm thầm bỏ qua. |
| License bị cấm | Block mọi môi trường phát hành chịu policy đó. | Chỉ ngoại lệ khi pháp lý/compliance phê duyệt rõ ràng. |

Đây là ví dụ để xây dựng policy, không phải ngưỡng mặc định cho mọi tổ chức. Quy định pháp lý, dữ liệu, ngành nghề và mức độ quan trọng của dịch vụ có thể yêu cầu ngưỡng nghiêm ngặt hơn.

## 4. Fail closed khi thiếu bằng chứng

Một release gate phải xử lý trường hợp không thể đưa ra kết luận. Nếu scanner không chạy, report không tồn tại, SBOM thuộc artifact khác hoặc policy engine bị lỗi, pipeline không được hiểu đó là “không có finding”.

Các trường hợp cần `BLOCK`:

- Job scan bị skipped ngoài dự kiến hoặc kết thúc lỗi.
- Report rỗng, sai schema, không parse được hoặc không có subject digest.
- SBOM không gắn với commit/artifact đang được release.
- Signature hoặc attestation không thể xác minh do thiếu key/identity/trust root.
- Waiver file không đọc được, schema không hợp lệ hoặc không xác định được thời hạn.
- Policy engine không chạy, timeout hoặc trả kết quả không xác định.
- Không thể xác minh artifact ở bước promotion giống artifact đã qua gate.

Không dùng `allow_failure: true` cho policy gate bắt buộc của release. Nếu scanner được cấu hình advisory trong pipeline nhánh phát triển, cần một policy gate riêng và nghiêm ngặt hơn cho protected branch/tag hoặc production. Advisory mode không được vô tình trở thành đường phát hành.

## 5. Waiver là gì và khi nào được dùng?

Waiver là chấp nhận rủi ro có kiểm soát cho một finding hoặc policy violation cụ thể trong một phạm vi xác định. Waiver không xóa finding khỏi scanner report, không sửa artifact và không thay thế kế hoạch khắc phục.

Chỉ nên dùng waiver khi:

- Finding đã được xác minh và có mô tả tác động thực tế.
- Chưa thể sửa ngay vì có lý do kỹ thuật hoặc nghiệp vụ được ghi nhận.
- Có biện pháp giảm thiểu rủi ro khả thi trong thời gian ngoại lệ.
- Có người chịu trách nhiệm khắc phục và ngày hết hạn cụ thể.
- Người có thẩm quyền độc lập với người đề xuất đã phê duyệt.

Không cấp waiver chỉ vì pipeline đang gần deadline, release manager muốn làm pipeline xanh hoặc scanner tạo nhiều cảnh báo. Trước tiên cần xác minh finding, cập nhật scanner/rule nếu có false positive thật sự và sửa dependency/configuration khi có thể.

## 6. Các trường bắt buộc của một waiver

Một waiver có thể lưu dưới dạng YAML/JSON trong repository policy được bảo vệ hoặc hệ thống risk register. Mỗi ngoại lệ nên có tối thiểu:

| Trường | Mục đích |
|---|---|
| `id` | Mã waiver duy nhất để audit và tham chiếu trong ticket. |
| `rule_id` | Rule/policy bị ngoại lệ. |
| `finding_id` | CVE, GHSA, license finding hoặc ID finding cụ thể. |
| `subject` | Package/image/artifact bị ảnh hưởng, gồm version và digest khi có. |
| `scope` | Project, môi trường, release hoặc artifact được phép. |
| `reason` | Lý do chưa thể khắc phục và đánh giá tác động. |
| `compensating_controls` | Biện pháp giảm thiểu đang áp dụng và cách xác minh. |
| `owner` | Người chịu trách nhiệm xử lý finding. |
| `approver` | Người có thẩm quyền chấp nhận rủi ro. |
| `approved_at` | Thời điểm phê duyệt. |
| `expires_at` | Thời điểm waiver tự hết hiệu lực. |
| `remediation_ticket` | Ticket theo dõi việc sửa triệt để. |

Có thể bổ sung `status`, `evidence`, `reviewed_at`, `policy_version` và `created_by`. Không lưu secret, token hoặc thông tin xác thực trong waiver.

## 7. Giới hạn waiver theo đúng finding và artifact

Waiver càng rộng thì càng dễ bị lạm dụng. Hãy giới hạn ở mức nhỏ nhất có thể:

- Một finding cụ thể thay vì toàn bộ CVE hoặc toàn bộ scanner rule.
- Một package/version hoặc image digest cụ thể thay vì mọi version của package.
- Một project và môi trường cụ thể thay vì toàn bộ group.
- Một release hoặc khoảng thời gian cụ thể thay vì cho phép vô thời hạn.
- Một hành động cụ thể như publish lên staging; không mặc định cho phép production.

Ví dụ, nếu image digest `sha256:abc...` chứa package `lib-example@2.1.4` có CVE đã được đánh giá, waiver chỉ nên áp dụng cho đúng package, version, finding và digest đó. Khi build image mới có digest khác, policy phải đánh giá lại. Không tự động kế thừa waiver chỉ vì tên package giống nhau.

## 8. Ví dụ waiver có thời hạn

Ví dụ YAML minh họa một ngoại lệ cho một finding cụ thể:

```yaml
waivers:
  - id: WAIVER-2026-0042
    status: approved
    rule_id: vulnerability.high
    finding_id: CVE-2026-12345
    subject:
      package_url: pkg:maven/com.example/lib-example@2.1.4
      version: 2.1.4
      artifact_digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    scope:
      project_id: "24680"
      environment: staging
      release_ref: v2.7.0
    reason: "Bản vá upstream chưa tương thích với runtime hiện tại; đã xác minh đường gọi bị giới hạn."
    compensating_controls:
      - "Endpoint sử dụng thành phần này chỉ mở trong mạng nội bộ."
      - "WAF rule chặn request theo mẫu khai thác đã biết."
      - "Theo dõi alert cho process và endpoint liên quan."
    owner: app-team-lead
    approver: security-risk-approver
    approved_at: "2026-12-01T09:00:00Z"
    expires_at: "2026-12-15T09:00:00Z"
    remediation_ticket: SEC-4821
```

Các ID, package và digest trong ví dụ chỉ minh họa. `expires_at` dùng UTC theo ISO 8601 để tránh hiểu sai múi giờ. Waiver ví dụ chỉ có hiệu lực ở staging, không tự cấp quyền production. Nếu release cần production, phải có phạm vi và phê duyệt phù hợp với policy production.

Policy evaluator cần kiểm tra thời điểm hiện tại, trạng thái approved, approver hợp lệ, finding ID, package/version, artifact digest, project, environment và release ref. Nếu bất kỳ điều kiện nào không khớp, waiver không được áp dụng.

## 9. Quy trình đề xuất, phê duyệt và hết hạn waiver

```mermaid
flowchart TD
    A["Scanner phát hiện finding"] --> B["Xác minh finding và đánh giá rủi ro"]
    B --> C{"Có thể sửa trước release?"}
    C -->|"Có"| D["Sửa dependency/config và chạy scan lại"]
    D --> E["Policy gate đánh giá lại"]
    C -->|"Chưa thể"| F["Tạo đề nghị waiver có scope và expiry"]
    F --> G["Owner + evidence + remediation ticket"]
    G --> H["Approver độc lập xem xét"]
    H --> I{"Được duyệt?"}
    I -->|"Không"| J["BLOCK release"]
    I -->|"Có"| K["Waiver approved và còn hạn"]
    K --> L["Policy gate xác minh đúng finding/artifact/scope"]
    L --> M{"Còn hợp lệ?"}
    M -->|"Có"| N["WAIVED: cho phép trong phạm vi"]
    M -->|"Không"| J
    N --> O["Theo dõi remediation và expiry"]
    O --> P["Hết hạn: BLOCK nếu finding còn tồn tại"]
```

Quy trình cần ghi lại ai đề xuất, ai phê duyệt, bằng chứng nào được xem xét và quyết định áp dụng cho artifact nào. Người đề xuất không nên tự phê duyệt waiver của chính mình, đặc biệt với production, critical finding hoặc license risk.

## 10. Quản lý thời hạn và tự động hết hiệu lực

Thời hạn là phần bắt buộc của waiver, không phải lời nhắc tùy chọn. Policy gate phải so sánh `expires_at` với thời gian hiện tại ở UTC trong mỗi lần chạy.

Quy tắc nên áp dụng:

1. Waiver chưa được phê duyệt: không có hiệu lực.
2. Waiver đã hết hạn: không có hiệu lực; finding trở lại trạng thái block theo policy.
3. Waiver chưa tới ngày bắt đầu (nếu có `starts_at`): chưa có hiệu lực.
4. Waiver sai định dạng ngày hoặc thiếu thời hạn: không hợp lệ và không được áp dụng.
5. Waiver bị thu hồi: không có hiệu lực ngay cả khi `expires_at` còn ở tương lai.
6. Waiver sắp hết hạn: cảnh báo owner và approver để sửa finding hoặc xin phê duyệt mới trước hạn.
7. Muốn gia hạn: tạo lần review/phê duyệt mới với bằng chứng cập nhật; không tự động kéo dài ngày hết hạn cũ.

Không đặt ngày hết hạn vô hạn hoặc giá trị giả như `2099-12-31` để né review. Nếu tổ chức có quy định ngoại lệ khẩn cấp, cần quy trình break-glass riêng, audit đầy đủ và thời hạn ngắn theo chính sách đã công bố.

## 11. Tích hợp release gate vào GitLab CI/CD

Pipeline có thể chia thành các bước:

1. Build artifact và ghi nhận commit SHA/digest.
2. Tạo SBOM, scan dependency/container/secret/license và kiểm tra provenance/signature.
3. Lưu report với artifact cùng thông tin subject.
4. Policy gate tải đủ report và waiver manifest, xác minh schema, scope và expiry.
5. Policy gate ghi decision report rồi trả exit code theo quyết định.
6. Publish/deploy chỉ chạy khi policy gate thành công.

Ví dụ cấu hình rút gọn:

```yaml
stages:
  - build
  - scan
  - policy
  - release

build_image:
  stage: build
  script:
    - ./ci/build-image.sh
    - ./ci/write-image-metadata.sh > image.env
  artifacts:
    paths:
      - image.env
      - image-metadata.json
    expire_in: 30 days

supply_chain_scan:
  stage: scan
  needs:
    - job: build_image
      artifacts: true
  script:
    - ./ci/generate-sbom.sh
    - ./ci/scan-dependencies.sh
    - ./ci/scan-container.sh
    - ./ci/scan-secrets.sh
    - ./ci/check-license-policy.sh
    - ./ci/verify-provenance.sh
  artifacts:
    when: always
    paths:
      - reports/sbom.cdx.json
      - reports/vulnerability-report.json
      - reports/license-report.json
      - reports/secret-report.json
      - reports/provenance-verification.json
    expire_in: 30 days

release_policy_gate:
  stage: policy
  needs:
    - job: build_image
      artifacts: true
    - job: supply_chain_scan
      artifacts: true
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  allow_failure: false
  script:
    - mkdir -p reports
    - >-
      ./ci/evaluate-release-policy.sh
      --image-metadata image-metadata.json
      --sbom reports/sbom.cdx.json
      --vulnerabilities reports/vulnerability-report.json
      --licenses reports/license-report.json
      --secrets reports/secret-report.json
      --provenance reports/provenance-verification.json
      --waivers policy/waivers.yml
      --environment production
      --decision-out reports/release-decision.json
  artifacts:
    when: always
    paths:
      - reports/release-decision.json
    expire_in: 1 year

publish_release:
  stage: release
  needs:
    - job: release_policy_gate
      artifacts: true
    - job: build_image
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - ./ci/publish-image-by-digest.sh image-metadata.json
```

Ví dụ giả định các script `ci/` tạo report theo schema mà policy evaluator hiểu và ghi metadata cho đúng image digest. Đây là job tự viết của project, không phải lệnh GitLab tích hợp sẵn. Cần xác minh từng report có `subject` tương ứng cùng digest; nếu thiếu file, schema sai hoặc scan job không hoàn tất, evaluator phải trả trạng thái block.

`allow_failure: false` làm policy gate trở thành điều kiện bắt buộc. Job publish phụ thuộc vào gate, nên không thể phát hành nếu gate thất bại. Các `rules` cần được điều chỉnh cho loại pipeline thực tế; ví dụ chỉ release protected tag. Không cho pipeline từ fork hoặc ref không tin cậy sử dụng waiver/credential production.

## 12. Ví dụ logic của policy evaluator

Policy evaluator có thể là script nội bộ, OPA/Conftest, engine policy của nền tảng hoặc một service quyết định. Dù dùng công cụ nào, logic phải xác minh cả finding lẫn waiver trước khi cho phép release.

Pseudocode:

```text
load artifact metadata
require artifact digest and source revision

for each required report:
    require report exists
    require report schema is valid
    require report subject digest == artifact digest

findings = normalize all scanner findings
for each finding:
    if finding violates release policy:
        waiver = find exact waiver for finding + artifact + project + environment
        if waiver is absent:
            decision = BLOCK
        else if waiver is not approved or is expired or revoked:
            decision = BLOCK
        else if owner, independent approver, controls, ticket or expiry is missing:
            decision = BLOCK
        else if approver == requester or approved_at is in the future:
            decision = BLOCK
        else:
            record finding as WAIVED with waiver ID

if required evidence is missing or policy evaluation failed:
    decision = BLOCK

write signed/auditable decision report
exit 0 only for PASS or valid WAIVED
```

Việc tìm waiver phải là phép so khớp có cấu trúc, không dùng tìm chuỗi tự do trong ghi chú. Ví dụ, waiver cho CVE A không được áp dụng cho CVE B; waiver cho staging không được tự động áp dụng cho production; waiver cho digest cũ không được dùng cho image mới.

## 13. Nội dung của decision report

Mỗi lần policy gate chạy nên tạo báo cáo máy đọc được để truy vết quyết định.

Ví dụ JSON rút gọn:

```json
{
  "decision": "WAIVED",
  "project_id": "24680",
  "pipeline_id": "98765",
  "commit_sha": "abc123...",
  "subject": {
    "name": "registry.example.com/team/api",
    "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "environment": "staging",
  "policy_version": "2026.12",
  "evaluated_at": "2026-12-01T10:00:00Z",
  "findings": [
    {
      "id": "CVE-2026-12345",
      "severity": "HIGH",
      "decision": "WAIVED",
      "waiver_id": "WAIVER-2026-0042",
      "expires_at": "2026-12-15T09:00:00Z"
    }
  ]
}
```

Decision report nên ghi rõ artifact digest, commit, pipeline, policy version, thời điểm đánh giá, finding, waiver ID và thời điểm hết hạn. Có thể ký report hoặc lưu trong hệ thống audit bất biến nếu yêu cầu compliance cần chứng minh quyết định sau này.

Không chỉ ghi `passed: true` hoặc `waived: true` mà bỏ qua chi tiết finding. Reviewer và auditor cần biết chính xác ngoại lệ nào đã được áp dụng, bởi ai và đến khi nào.

## 14. Phân quyền đề xuất và phê duyệt

Người đề xuất thường là developer hoặc service owner, người chịu trách nhiệm sửa finding là owner của thành phần, còn approver phải có thẩm quyền chấp nhận rủi ro theo policy.

| Vai trò | Trách nhiệm |
|---|---|
| Developer/service owner | Xác minh finding, đề xuất lý do, phạm vi và biện pháp giảm thiểu. |
| Security/AppSec | Đánh giá mức độ rủi ro, tính hợp lệ của bằng chứng và điều kiện waiver. |
| Compliance/Legal | Phê duyệt ngoại lệ liên quan license, dữ liệu hoặc nghĩa vụ pháp lý khi cần. |
| Release manager | Xác nhận waiver còn hiệu lực và đúng release/environment. |
| Remediation owner | Theo dõi ticket và khắc phục trước hạn. |

Không nên cho phép cùng một người vừa đề xuất vừa phê duyệt ngoại lệ rủi ro cao. Với production, critical vulnerability, known exploited vulnerability hoặc license bị cấm, có thể yêu cầu hai cấp phê duyệt hoặc cấm waiver hoàn toàn theo policy.

## 15. Theo dõi waiver sắp hết hạn

Ngoài kiểm tra khi release, nên có job định kỳ rà soát waiver:

- Waiver sắp hết hạn trong 7 ngày: nhắc owner và approver.
- Waiver hết hạn: đánh dấu expired và block các release tiếp theo có finding tương ứng.
- Ticket remediation quá hạn: chuyển trạng thái escalated và thông báo security/release owner.
- Waiver không còn áp dụng vì package đã được nâng cấp: đóng waiver và lưu lịch sử.
- Waiver bị thu hồi do phát hiện mới: vô hiệu hóa ngay, không chờ tới expiry.

Job nhắc hạn không thay thế expiry enforcement trong release gate. Ngay cả khi email/chat notification bị lỗi, policy evaluator vẫn phải block waiver đã hết hạn.

## 16. Quản lý ngoại lệ khẩn cấp (break-glass)

Một số tổ chức cần phát hành khẩn cấp khi hệ thống đang gặp sự cố. Break-glass không nên là biến pipeline như `SKIP_SECURITY=true` có thể bật bởi bất kỳ người chạy pipeline nào.

Nếu policy cho phép break-glass, cần:

1. Xác định rõ loại sự cố và người có quyền kích hoạt.
2. Yêu cầu phê duyệt độc lập hoặc cơ chế on-call escalation.
3. Giới hạn release, artifact digest, môi trường và thời gian hiệu lực.
4. Ghi lý do, bằng chứng, người quyết định và ticket incident.
5. Duy trì compensating controls và theo dõi tăng cường.
6. Tự hết hiệu lực sau thời hạn ngắn; không tự động gia hạn.
7. Rà soát sau sự cố và hoàn tất remediation.

Break-glass cần được audit như một ngoại lệ có rủi ro cao. Không áp dụng cho finding đã biết là malware, credential bị lộ hoặc điều kiện pháp lý không thể miễn trừ nếu policy tổ chức cấm.

## 17. Tránh các mẫu waiver nguy hiểm

| Mẫu không an toàn | Vấn đề | Cách thay thế |
|---|---|---|
| `allow_failure: true` cho toàn bộ scan jobs | Scanner hỏng vẫn có thể để release tiếp tục. | Dùng policy gate bắt buộc, kiểm tra report tồn tại và hợp lệ. |
| Biến `SKIP_SCAN=true` | Caller có thể bỏ qua toàn bộ kiểm tra. | Dùng waiver theo finding/artifact, có approver và expiry. |
| Waiver cho mọi CVE của một package | Phạm vi quá rộng và tự động áp dụng cho finding mới. | Gắn waiver với finding ID, package version và digest cụ thể. |
| Waiver không có expiry | Rủi ro tồn tại vô thời hạn. | Bắt buộc `expires_at`, tự block sau hạn. |
| Owner tự duyệt waiver của mình | Không có kiểm soát độc lập. | Yêu cầu approver có vai trò phù hợp và tách biệt. |
| Sửa scanner report để xóa finding | Mất dấu vết phát hiện và lịch sử quyết định. | Giữ report gốc, lưu waiver riêng và decision report. |
| Waiver lưu ở branch không được bảo vệ | Người không có quyền có thể thay đổi policy. | Đặt policy/waiver trong repository hoặc hệ thống có quyền review và audit. |
| Chỉ kiểm tra tag, không kiểm tra digest | Tag có thể trỏ tới artifact khác sau gate. | Pin và so khớp digest giữa scan, decision, publish và deploy. |

## 18. Xử lý khi policy gate chặn release

Khi gate trả `BLOCK`, người vận hành nên xử lý theo trình tự:

1. Mở decision report để biết rule và finding gây chặn.
2. Xác minh finding thuộc đúng artifact digest và commit.
3. Nếu finding hợp lệ, nâng cấp/thay dependency, sửa cấu hình hoặc loại bỏ secret.
4. Nếu nghi false positive, cung cấp bằng chứng kỹ thuật và cập nhật rule/scanner qua quy trình review; không xóa finding bằng tay.
5. Nếu chưa thể sửa, tạo waiver có scope, owner, approver, controls, ticket và expiry.
6. Chạy lại pipeline để scanner và policy gate đánh giá trên artifact mới.
7. Xác minh artifact được publish có cùng digest đã qua gate.

Không dùng lại decision report cũ cho digest mới. Mỗi artifact cần được đánh giá theo đúng policy version và dữ liệu scan tương ứng.

## 19. Checklist trước khi bật release gate

- Danh sách kiểm tra bắt buộc được định nghĩa theo môi trường và mức rủi ro.
- SBOM, scan reports, provenance và signature gắn với đúng artifact digest.
- Thiếu report, scanner lỗi hoặc policy engine không xác định được kết quả sẽ block release.
- Policy gate có `allow_failure: false` và là dependency bắt buộc của publish/deploy.
- Ngưỡng vulnerability/license/secret được review và version hóa.
- Waiver có finding ID, subject, digest, scope, reason, controls, owner, approver, ticket và expiry.
- Người đề xuất và approver được phân tách theo mức rủi ro.
- Expiry được kiểm tra tự động theo UTC trong mỗi lần release.
- Waiver hết hạn hoặc bị thu hồi làm finding quay lại trạng thái block.
- Không có biến chung như `SKIP_SCAN` để bỏ qua policy.
- Decision report lưu artifact digest, commit, pipeline, policy version và waiver IDs.
- Artifact được publish/deploy chính là artifact đã qua gate.
- Có quy trình theo dõi waiver sắp hết hạn và remediation ticket.
- Có audit trail và quy trình break-glass riêng nếu tổ chức cho phép.

## 20. Ghi nhớ

Release gate tổng hợp SBOM, vulnerability, secret, license, provenance, signature và policy checks để quyết định artifact có được phát hành hay không. Khi bằng chứng bắt buộc thiếu hoặc không xác minh được, gate phải fail closed. Waiver chỉ chấp nhận một rủi ro cụ thể trong phạm vi nhỏ, có lý do, biện pháp giảm thiểu, owner, approver, remediation ticket và thời hạn UTC. Scanner finding vẫn được giữ nguyên; policy evaluator chỉ đánh dấu `WAIVED` khi waiver còn hiệu lực và khớp chính xác finding, artifact digest, project và môi trường. Khi waiver hết hạn hoặc bị thu hồi, release phải bị chặn cho đến khi finding được xử lý hoặc ngoại lệ mới được phê duyệt. Trong GitLab CI/CD, đặt policy gate bắt buộc trước publish/deploy và lưu decision report để mỗi quyết định phát hành có thể kiểm tra, truy vết và audit.
