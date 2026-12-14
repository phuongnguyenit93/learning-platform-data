# Theo dõi thời gian xử lý phát hiện và thu hồi quyền dư thừa

Một chương trình bảo mật pipeline chỉ có hiệu quả khi tổ chức biết phát hiện được xử lý nhanh đến đâu và quyền không còn cần thiết được thu hồi nhanh như thế nào. Dashboard có thể hiển thị hàng nghìn finding hoặc hàng trăm service account, nhưng nếu không ghi nhận thời điểm phát hiện, xác nhận, phân công, khắc phục và xác minh, nhóm không thể biết rủi ro đang giảm hay chỉ đang chuyển trạng thái. Tương tự, quyền ghi registry, truy cập secret hoặc deploy production có thể tiếp tục tồn tại sau khi workflow, runner hay người sở hữu đã thay đổi.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần đo hai vòng đời liên quan nhưng khác nhau: **thời gian xử lý phát hiện bảo mật** và **thời gian thu hồi quyền dư thừa**. Vòng đời thứ nhất theo dõi từ lúc scanner hoặc hệ thống giám sát phát hiện vấn đề đến khi khắc phục được xác minh. Vòng đời thứ hai theo dõi từ lúc quyền không còn cần thiết hoặc bị xác định quá rộng đến khi quyền thực tế đã bị thu hồi và kiểm tra lại. Cả hai phải gắn với tài sản, owner, mức rủi ro, bằng chứng và thời điểm có thể kiểm toán.

## 1. Vì sao cần đo cả thời gian xử lý finding và thu hồi quyền?

Finding chưa được xử lý có thể tạo cửa sổ phơi nhiễm kéo dài. Quyền dư thừa cũng tạo cửa sổ lạm dụng: nếu token hoặc role bị chiếm, attacker có thể sử dụng mọi quyền còn tồn tại dù pipeline không còn cần chúng.

Hai loại thời gian phản ánh hai câu hỏi khác nhau:

- **Finding:** Tổ chức mất bao lâu để nhận biết, đánh giá, giao trách nhiệm, khắc phục và xác minh một rủi ro?
- **Permission:** Tổ chức mất bao lâu để phát hiện quyền không còn phù hợp, quyết định thu hẹp/thu hồi và xác nhận quyền đó không còn sử dụng được?

Ví dụ, một scanner có thể phát hiện token ghi registry được khai báo trong workflow. Việc xóa biến secret khỏi YAML chưa chứng minh token đã bị thu hồi ở registry. Cần đo từ lúc phát hiện đến khi token cũ bị revoke, runner/session cũ bị vô hiệu hóa và kiểm tra truy cập xác nhận thất bại. Nếu chỉ đo thời gian merge pull request, tổ chức sẽ đánh giá thấp thời gian rủi ro thực sự tồn tại.

## 2. Xác định mốc thời gian trong vòng đời finding

Để so sánh giữa repository, scanner và nhóm xử lý, cần định nghĩa thống nhất các mốc. Mỗi mốc có thể đến từ hệ thống khác nhau, vì vậy phải lưu timestamp nguồn và correlation ID.

| Mốc | Ý nghĩa | Ví dụ nguồn dữ liệu |
|---|---|---|
| `detected_at` | Scanner/hệ thống ghi nhận phát hiện lần đầu | SAST/SCA/secret scanner, cloud audit |
| `ingested_at` | Finding được đưa vào hệ thống tập trung | SARIF importer, webhook, issue integration |
| `triaged_at` | Finding được đánh giá và phân loại ban đầu | AppSec triage, ticket workflow |
| `assigned_at` | Owner chịu trách nhiệm được xác định | Repository/service catalog, issue tracker |
| `acknowledged_at` | Owner xác nhận tiếp nhận | Ticket/incident system |
| `remediation_started_at` | Bắt đầu hành động khắc phục | Pull request, change request |
| `fixed_at` | Thay đổi khắc phục được tích hợp | Commit/merge event, package update |
| `verified_at` | Scan/test xác nhận vấn đề đã được xử lý | Rescan, regression test, deployment evidence |
| `closed_at` | Hồ sơ được đóng theo quy trình | Finding management system |

Không thay `fixed_at` bằng `verified_at`. Một pull request đã merge có thể chưa được deploy, hoặc scanner vẫn phát hiện vấn đề trong artifact thực tế. Với finding liên quan runtime, cần xác minh artifact digest hoặc môi trường triển khai trước khi coi là đã khắc phục.

## 3. Định nghĩa các chỉ số thời gian xử lý

Các chỉ số nên có định nghĩa rõ ràng về điểm bắt đầu, điểm kết thúc và cách tính. Có thể tính bằng giờ hoặc ngày, nhưng phải dùng cùng timezone và quy tắc loại trừ.

| Chỉ số | Công thức | Câu hỏi được trả lời |
|---|---|---|
| Time to detect (TTD) | `detected_at - first_exposure_at` nếu biết thời điểm phơi nhiễm | Rủi ro tồn tại bao lâu trước khi được phát hiện? |
| Time to triage (TTT) | `triaged_at - detected_at` | Bao lâu để đánh giá và phân loại? |
| Time to assign | `assigned_at - triaged_at` | Bao lâu để xác định owner? |
| Time to acknowledge | `acknowledged_at - assigned_at` | Bao lâu để owner tiếp nhận? |
| Time to remediate (TTR) | `verified_at - detected_at` | Bao lâu đến khi khắc phục được xác minh? |
| Fix implementation time | `fixed_at - remediation_started_at` | Thời gian thực hiện thay đổi sửa lỗi? |
| Verification lag | `verified_at - fixed_at` | Bao lâu để xác minh sau khi thay đổi được tích hợp? |
| SLA age | `now - detected_at` hoặc thời điểm snapshot - `detected_at` | Finding còn mở đã tồn tại bao lâu? |

TTR nên được đo đến `verified_at` vì mục tiêu là xử lý rủi ro thực tế. Có thể báo cáo thêm thời gian đến merge để nhận diện tắc nghẽn phát triển, nhưng không dùng nó thay cho thời gian khắc phục được xác minh.

## 4. Xác định mốc thời gian trong vòng đời quyền truy cập

Quyền dư thừa có thể là quyền của user, service account, workload identity, CI token, deploy key, cloud role, registry credential hoặc permission của workflow. Cần ghi lại trạng thái trước và sau thay đổi.

| Mốc | Ý nghĩa | Ví dụ nguồn dữ liệu |
|---|---|---|
| `grant_created_at` | Quyền/credential được cấp | IAM, secret manager, registry audit |
| `last_used_at` | Lần cuối quyền được sử dụng thành công | Cloud audit, token audit, API logs |
| `review_due_at` | Ngày đến hạn rà soát | Access review system |
| `excess_detected_at` | Quyền bị đánh dấu không cần thiết/quá rộng | IAM analysis, policy scan, owner review |
| `revocation_requested_at` | Yêu cầu thu hồi được tạo | Ticket/automation event |
| `revoked_at` | Hệ thống đích xác nhận thu hồi | IAM/secret manager/registry response |
| `validated_at` | Kiểm tra lại chứng minh quyền cũ không còn hoạt động | Negative access test, audit log |
| `exception_expires_at` | Ngoại lệ tạm thời hết hiệu lực | Risk register/access exception |

Không dùng thời điểm xóa cấu hình trong repository làm `revoked_at`. Credential có thể vẫn hợp lệ trong secret manager, token cache, runner session hoặc dịch vụ đích. Chỉ ghi nhận thu hồi sau khi hệ thống cấp quyền xác nhận và bước kiểm tra độc lập đạt.

## 5. Đo thời gian thu hồi quyền dư thừa

Các chỉ số cốt lõi cho permission lifecycle:

| Chỉ số | Công thức | Ý nghĩa |
|---|---|---|
| Time to identify excess access | `excess_detected_at - first_excess_evidence_at` | Bao lâu để nhận ra quyền không còn phù hợp? |
| Time to approve revocation | `revocation_approved_at - excess_detected_at` | Bao lâu để có quyết định thu hồi/thu hẹp? |
| Time to revoke (TTRv) | `revoked_at - excess_detected_at` | Bao lâu để quyền bị thu hồi thực tế? |
| Validation lag | `validated_at - revoked_at` | Bao lâu để xác minh quyền cũ không còn dùng được? |
| Excess privilege exposure window | `validated_at - excess_detected_at` | Thời gian quyền dư thừa còn có thể bị sử dụng? |
| Stale credential age | `now - last_used_at` | Credential không được dùng đã tồn tại bao lâu? |
| Review overdue age | `now - review_due_at` khi review quá hạn | Quyền tồn tại quá hạn rà soát bao lâu? |

Với quyền nguy hiểm, exposure window nên kết thúc ở `validated_at`, không phải lúc gửi API revoke. Có thể báo cáo cả `revoked_at` và `validated_at` để tách thời gian thao tác của hệ thống với thời gian xác nhận an toàn.

## 6. Phân loại finding theo mức rủi ro và SLA

Một finding Critical đang bị khai thác không thể có cùng thời hạn xử lý với một cảnh báo cấu hình ít phơi nhiễm. SLA phải dựa trên mức rủi ro, khả năng khai thác, tài sản và quyền liên quan.

Các yếu tố triage:

- Mức nghiêm trọng kỹ thuật và độ tin cậy của bằng chứng.
- Khả năng khai thác thực tế, exploit công khai hoặc dấu hiệu khai thác.
- Exposure: internet-facing, repository công khai, runner đặc quyền hoặc production.
- Quyền của thành phần bị ảnh hưởng và tài sản có thể truy cập.
- Artifact/environment đang sử dụng phiên bản dễ bị tổn thương.
- Biện pháp giảm thiểu hiện có và khả năng khắc phục nhanh.

Ví dụ khung SLA nội bộ (cần điều chỉnh theo policy tổ chức):

| Mức | Triage ban đầu | Kế hoạch xử lý/containment | Xác minh hoàn tất |
|---|---:|---:|---:|
| Critical | Trong 4 giờ | Containment ngay; mục tiêu khắc phục trong 24 giờ | Trước khi mở lại phát hành bị ảnh hưởng |
| High | Trong 1 ngày làm việc | Trong 3 ngày làm việc | Trong 5 ngày làm việc |
| Medium | Trong 3 ngày làm việc | Trong 10 ngày làm việc | Trong 15 ngày làm việc |
| Low | Trong 5 ngày làm việc | Theo sprint/kế hoạch đã duyệt | Theo lịch phát hành đã thống nhất |

Đây là ví dụ tham khảo, không phải tiêu chuẩn bắt buộc. Nếu không thể khắc phục trong SLA, phải ghi biện pháp giảm thiểu, owner, approver và ngày hết hạn ngoại lệ. Không dừng đồng hồ chỉ vì ticket được chuyển nhóm hoặc đổi trạng thái sang “in progress”.

## 7. SLA riêng cho thu hồi quyền

Permission có thể bị khai thác trực tiếp, vì vậy cần SLA riêng theo loại quyền và mức tác động. Không dùng SLA finding chung để quản lý tất cả quyền truy cập.

| Loại quyền | Ví dụ | Phản ứng đề xuất khi xác định dư thừa |
|---|---|---|
| Critical privilege | Owner/admin, signing key, production deploy, organization token | Thu hồi/contain ngay hoặc trong cửa sổ khẩn cấp được định nghĩa; xác minh ngay sau đó |
| High privilege | Registry write/delete, cloud write, secret read rộng | Thu hẹp hoặc revoke ưu tiên cao; kiểm tra session/token đã cấp |
| Moderate privilege | Repository write, environment-specific read/write | Gỡ quyền khi owner xác nhận không cần; kiểm tra automation phụ thuộc |
| Low privilege | Read-only resource cụ thể | Đưa vào đợt access review có thời hạn; loại bỏ nếu không còn mục đích |

Nếu quyền đang được dùng bởi production workflow, không xóa mù gây gián đoạn. Trước khi revoke theo kế hoạch, xác định owner, usage evidence và phương án thay thế. Với credential bị lộ hoặc bị lạm dụng, ưu tiên containment và xử lý sự cố theo playbook; không trì hoãn chỉ để chờ lịch bảo trì.

## 8. Xây dựng inventory quyền và liên kết với workflow

Không thể đo quyền dư thừa nếu không biết quyền nào tồn tại, ai sở hữu và workflow nào sử dụng. Inventory nên bao gồm cả quyền khai báo trong code và quyền cấp thực tế tại hệ thống đích.

Các trường nên có:

- Principal ID, loại identity và owner chịu trách nhiệm.
- Repository/project, workflow/job/step và môi trường sử dụng.
- Resource/target, action, scope và permission level.
- Credential reference, issuer/audience/subject hoặc role ARN/ID (không lưu secret value).
- Nguồn cấp quyền: IaC, manual grant, secret manager, CI platform hoặc federation.
- Thời điểm cấp, hạn dùng, lần sử dụng gần nhất và hệ thống audit nguồn.
- Mức rủi ro, trạng thái review, exception và expiry.
- Quy trình revoke và bằng chứng xác minh sau revoke.

Liên kết quyền với đúng workflow revision và run/job giúp phát hiện credential vẫn còn được cấp dù workflow đã bị xóa hoặc chuyển sang identity khác.

## 9. Phát hiện quyền dư thừa bằng usage evidence

Quyền dư thừa thường xuất hiện dưới các dạng:

- Không được sử dụng trong một khoảng thời gian dài.
- Được sử dụng bởi workflow/job không còn tồn tại hoặc đã đổi owner.
- Scope rộng hơn hành động thực tế, ví dụ token admin chỉ dùng để đọc package.
- Quyền ghi được cấp cho job chỉ cần đọc hoặc scan.
- Token dùng chung cho nhiều repository dù chỉ một repository cần.
- Secret/role production được cấp cho pull request hoặc môi trường staging.
- Credential không có owner, expiry hoặc lịch review.
- Quyền vẫn tồn tại sau khi runner, integration hoặc vendor bị ngừng sử dụng.

Không tự động revoke chỉ dựa trên `last_used_at` cũ. Một credential break-glass hoặc signing key có thể ít dùng nhưng vẫn cần tồn tại. Kết hợp usage logs với declared intent, owner review, dependency mapping và criticality. Khi không đủ dữ liệu, đánh dấu `needs_review` thay vì giả định quyền không cần thiết.

## 10. Đo mức đặc quyền so với nhu cầu thực tế

Có thể định nghĩa một baseline quyền cần thiết cho mỗi loại job. Sau đó so sánh quyền được cấp với hành động thực tế và policy.

Ví dụ:

| Job | Nhu cầu thường gặp | Quyền cần xem xét loại bỏ |
|---|---|---|
| Lint/test pull request | Đọc source, chạy test | Repository write, secret production, deploy role |
| SAST | Đọc source, tải rule pack | Token ghi source, signing key, cloud admin |
| SCA | Đọc dependency/registry | Registry push/delete, token deploy |
| Upload scan report | Ghi finding vào project cụ thể | Tenant admin, repository write, production deploy |
| Build image | Đọc source/base image, ghi artifact vào namespace build | Registry admin, quyền xóa artifact release |
| Sign artifact | Ký digest đã xác minh | Quyền sửa source, đọc mọi secret, deploy cluster |
| Deploy staging | Deploy vào staging service cụ thể | Production admin, organization-wide cloud write |
| Deploy production | Deploy target production được duyệt | Quyền quản trị không liên quan hoặc target ngoài phạm vi |

Một permission không cần thiết cần được đánh giá ngay cả khi chưa có dấu hiệu lạm dụng. Least privilege là kiểm soát phòng ngừa, không chỉ là phản ứng sau incident.

## 11. Tạo quy trình finding-to-owner-to-verification

Mỗi finding cần một luồng có trách nhiệm và mốc thời gian. Một quy trình điển hình:

1. Scanner phát hiện và tạo finding ID ổn định.
2. Hệ thống chuẩn hóa tài sản, commit/digest, rule và nguồn phát hiện.
3. AppSec hoặc policy engine triage severity, exploitability và exposure.
4. Service/repository owner được xác định và nhận SLA.
5. Owner xác nhận, tạo remediation plan hoặc yêu cầu exception.
6. Thay đổi được thực hiện qua PR/change review.
7. Build/scan mới kiểm tra đúng commit/artifact.
8. Nếu finding đã hết, lưu bằng chứng và `verified_at`; nếu còn, mở lại/escalate.
9. Dashboard cập nhật TTR, SLA compliance và backlog theo risk.

Không đóng finding chỉ vì scanner không còn thấy nó trong một lần chạy thiếu phạm vi. Cần xác nhận scanner đã quét đúng source/artifact, rule pack và phạm vi bắt buộc.

## 12. Tạo quy trình excess-access-to-revocation-to-validation

Vòng đời quyền cần có owner và bước xác minh sau khi revoke:

1. Inventory hoặc analytics phát hiện quyền có dấu hiệu dư thừa/quá rộng.
2. Gắn principal, workflow, resource, scope và usage evidence.
3. Owner xác nhận nhu cầu và dependency; Security/Platform đánh giá mức rủi ro.
4. Quyết định revoke, narrow, rotate hoặc exception có thời hạn.
5. Tạo change/ticket và thực hiện qua IAM/secret manager/registry/cloud API.
6. Thu hồi session/token cache hoặc credential đã phát hành nếu cần.
7. Thử truy cập bằng credential cũ hoặc kiểm tra audit để xác nhận bị từ chối.
8. Xác minh workflow hợp lệ vẫn hoạt động bằng identity thay thế nếu cần.
9. Ghi `revoked_at`, `validated_at`, người thực hiện và bằng chứng.
10. Theo dõi tái cấp quyền hoặc policy drift sau thay đổi.

Nếu credential không thể revoke ngay vì phụ thuộc production, tạo kế hoạch thay thế, giới hạn tạm thời và deadline. Ngoại lệ không được tồn tại vô thời hạn.

## 13. Tự động hóa phát hiện và thu hồi có kiểm soát

Automation có thể rút ngắn thời gian xử lý nhưng cần phân biệt phát hiện, đề xuất và hành động có tác động. Không tự động revoke mọi quyền không dùng trong một khoảng thời gian mà không hiểu dependency.

Các mức tự động hóa:

- **Observe:** thu thập usage, phát hiện drift và báo cáo quyền không dùng.
- **Recommend:** đề xuất scope hẹp hơn, owner review và thời hạn.
- **Approve:** yêu cầu owner/security xác nhận thay đổi.
- **Execute:** gọi API revoke/narrow/rotate theo policy và approval.
- **Verify:** kiểm tra credential cũ không còn dùng được và service hoạt động đúng.
- **Rollback/Recover:** khôi phục quyền tối thiểu hoặc credential thay thế nếu thay đổi gây lỗi hợp lệ.

Với quyền Critical hoặc production, thường cần approval/dual control trừ khi incident playbook cho phép containment tự động. Automation phải có idempotency, audit, dry-run và giới hạn phạm vi.

## 14. Đo thời gian thực tế, không chỉ thời gian ticket

Ticket timestamp không nhất thiết phản ánh thời điểm hệ thống thực sự an toàn. Có thể có độ trễ giữa scanner, importer, issue tracker, IAM API và log xác minh.

Các nguyên tắc đo:

- Lưu timestamp từ hệ thống nguồn và timestamp ingest riêng.
- Dùng UTC và đồng bộ clock.
- Giữ lịch sử trạng thái, không ghi đè timestamp khi ticket được mở lại.
- Tách thời gian chờ owner, thời gian triển khai và thời gian chờ xác minh.
- Báo cáo cả elapsed time và business-hours time nếu SLA có lịch làm việc.
- Không dừng đồng hồ khi chuyển ticket giữa nhóm.
- Nếu finding bị reopen, lưu episode mới và tổng tuổi finding gốc.
- Nếu permission revoke API trả thành công nhưng session vẫn hiệu lực, chỉ kết thúc exposure khi validation đạt.
- Ghi lý do tạm dừng đồng hồ nếu policy cho phép; không loại trừ thời gian không giải thích.

Đối với quyền, nên báo cáo `revocation API latency` và `effective access removal latency` riêng. Hai chỉ số có thể khác nhau do token cache, session hoặc replication delay.

## 15. Dashboard và phân tích phân vị

Trung bình có thể che giấu một số finding tồn tại rất lâu. Hãy báo cáo median, P75, P90 hoặc P95 cùng số lượng mẫu và phân bố theo mức rủi ro.

Dashboard finding có thể hiển thị:

- Median/P90 time to triage và time to verified remediation.
- Tỷ lệ finding hoàn tất trong SLA theo severity.
- Backlog theo tuổi: 0–7 ngày, 8–30 ngày, 31–90 ngày, trên 90 ngày.
- Finding Critical/High quá hạn và owner chưa xác nhận.
- Verification lag và tỷ lệ finding bị reopen.
- Tỷ lệ false positive/suppression và ngoại lệ sắp hết hạn.

Dashboard permission có thể hiển thị:

- Số principal/credential không có owner hoặc expiry.
- Số quyền admin/write/read rộng theo loại workflow.
- Median/P90 time to revoke và effective access removal latency.
- Quyền không dùng quá ngưỡng review và quyền đã quá hạn.
- Tỷ lệ access review hoàn tất đúng hạn.
- Số exception, thời gian còn lại và quyền chưa được xác minh sau revoke.
- Quyền được cấp lại sau khi thu hồi và nguyên nhân.

Mọi dashboard cần định nghĩa mẫu số. Ví dụ, SLA compliance phải tính trên finding đến hạn trong kỳ; không chỉ tính những finding đã đóng. Với permission, tỷ lệ revoke đúng hạn phải tính cả quyền đang chờ xử lý và ngoại lệ còn hiệu lực theo quy tắc công bố.

## 16. Ví dụ công thức và truy vấn dữ liệu

Ví dụ SQL khái niệm để tính TTR finding và thời gian thu hồi quyền:

```sql
SELECT
  severity,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (verified_at - detected_at)) / 3600
  ) AS median_hours_to_verified_fix,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (verified_at - detected_at)) / 3600
  ) AS p90_hours_to_verified_fix
FROM security_findings
WHERE detected_at >= :period_start
  AND detected_at < :period_end
  AND verified_at IS NOT NULL
GROUP BY severity;
```

```sql
SELECT
  privilege_class,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (validated_at - excess_detected_at)) / 3600
  ) AS median_hours_to_remove_effective_access,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (validated_at - excess_detected_at)) / 3600
  ) AS p90_hours_to_remove_effective_access
FROM access_revocations
WHERE excess_detected_at >= :period_start
  AND excess_detected_at < :period_end
  AND validated_at IS NOT NULL
GROUP BY privilege_class;
```

Đây là SQL minh họa, cần điều chỉnh theo hệ quản trị dữ liệu. Báo cáo riêng số bản ghi chưa có `verified_at`/`validated_at`; nếu chỉ tính các trường hợp đã hoàn tất, chỉ số phân vị có thể trông tốt giả tạo trong khi backlog đang tăng.

## 17. Theo dõi SLA, backlog và ngoại lệ

SLA cần được quản lý chủ động, không chỉ tổng kết cuối tháng.

- Cảnh báo trước khi finding hoặc quyền đến hạn.
- Escalate khi owner chưa nhận việc hoặc thời gian triage vượt SLA.
- Tách finding đang được sửa khỏi finding đang chờ quyết định rủi ro.
- Hiển thị quyền có scope Critical/High chưa có owner hoặc review quá hạn.
- Cảnh báo token/role có expiry nhưng vẫn được tham chiếu bởi workflow.
- Theo dõi exception expiry và yêu cầu đánh giá lại trước ngày hết hạn.
- Tự mở lại finding nếu scan mới xác nhận vấn đề vẫn còn.
- Tạo ticket mới hoặc episode mới khi quyền được cấp lại sau revoke.

Ngoại lệ cần có lý do, approver, owner, scope, biện pháp giảm thiểu, ngày hết hạn và điều kiện thu hồi. Không cộng thời gian ngoại lệ như thể rủi ro đã được xử lý; báo cáo rõ `accepted risk` và `verified remediation` là hai trạng thái khác nhau.

## 18. Tránh tối ưu sai chỉ số

Khi gắn mục tiêu hiệu suất, có thể xuất hiện hành vi làm đẹp số liệu thay vì giảm rủi ro.

Các anti-pattern:

- Đóng finding bằng false positive hoặc suppression để dừng TTR mà không có bằng chứng.
- Chỉ đo đến lúc merge PR, không xác minh artifact/runtime.
- Chuyển ticket sang nhóm khác để reset đồng hồ.
- Xóa token khỏi workflow nhưng không revoke credential ở hệ thống đích.
- Đánh dấu quyền “unused” mà không kiểm tra credential break-glass hoặc tác vụ định kỳ.
- Chia một finding thành nhiều ticket nhỏ để tăng tỷ lệ hoàn tất.
- Loại finding quá hạn khỏi mẫu số dashboard.
- Đếm API revoke thành công dù token/session cũ vẫn hoạt động.
- Tự động thu hồi quyền production gây outage rồi cấp lại quyền admin rộng hơn.

Để hạn chế, định nghĩa metric ở cấp dữ liệu nguồn, lưu lịch sử, audit trạng thái, phân tách risk acceptance khỏi remediation và review các trường hợp ngoại lệ. Kết hợp tốc độ với chất lượng xác minh và số sự cố tái diễn.

## 19. Ví dụ luồng đo lường và cải tiến

```mermaid
flowchart TD
    A[Scanner and IAM telemetry] --> B[Normalize asset, identity and timestamps]
    B --> C[Create finding/access review record]
    C --> D[Risk triage and owner assignment]
    D --> E{Issue type}
    E -->|Security finding| F[Remediate code/config/artifact]
    E -->|Excess permission| G[Approve narrow or revoke]
    F --> H[Rescan and verify artifact/runtime]
    G --> I[Revoke at identity provider/target]
    I --> J[Validate old access is denied]
    H --> K[Record verified_at and close]
    J --> L[Record validated_at and close]
    K --> M[Calculate SLA, median and P90]
    L --> M
    M --> N[Review bottlenecks and improve controls]
```

Ví dụ: SCA phát hiện dependency High trong image production. Finding được gắn với service owner và image digest. Nhóm sửa dependency, build lại và scan xác nhận digest mới trước khi đóng finding. Cùng thời điểm, access review phát hiện job scan có token registry write nhưng chỉ cần pull. Platform owner tạo token read-only, chuyển workflow sang token mới, revoke token cũ và thử push bằng token cũ để xác nhận bị từ chối. Hai luồng có owner, SLA và bằng chứng riêng dù cùng xuất phát từ một đợt review pipeline.

## 20. Checklist theo dõi thời gian xử lý và thu hồi quyền

- [ ] Định nghĩa timestamp chuẩn cho phát hiện, triage, assign, acknowledge, fix, verify và close.
- [ ] Định nghĩa timestamp cho excess detection, revoke request, revoked và validated.
- [ ] TTR finding kết thúc tại xác minh; không chỉ tại merge hoặc đóng ticket.
- [ ] Exposure window quyền kết thúc khi credential/session cũ không còn sử dụng được.
- [ ] Severity/privilege class có SLA và quy tắc escalation riêng.
- [ ] Finding và permission record có asset, owner, source, scope và evidence.
- [ ] Inventory liên kết principal/credential với repository, workflow, job, runner và target.
- [ ] Usage evidence được đối chiếu với nhu cầu khai báo và criticality.
- [ ] Quyền không dùng, scope rộng, không owner hoặc quá hạn review được đưa vào backlog.
- [ ] Revoke workflow bao gồm token, session, cache và quyền ở hệ thống đích.
- [ ] Có negative access test hoặc audit evidence sau revoke.
- [ ] Có phân vị median/P90, backlog age, SLA compliance và reopen rate.
- [ ] Dashboard tính cả backlog chưa hoàn tất, không chỉ các trường hợp đã đóng.
- [ ] Exception có owner, approver, mitigation, expiry và review.
- [ ] Automation có dry-run, idempotency, approval, audit và rollback/recovery.
- [ ] Định kỳ phân tích bottleneck, quyền được cấp lại và finding tái diễn.

## 21. Hồ sơ cần lưu để kiểm toán

Với mỗi finding và mỗi lần thu hồi quyền, lưu:

1. **Định danh:** finding/access review ID, asset, repository/service, principal và credential reference.
2. **Nguồn:** scanner/IAM/secret manager/registry/cloud audit, rule/policy version và event ID.
3. **Rủi ro:** severity, exploitability, privilege class, exposure, target và lý do phân loại.
4. **Trách nhiệm:** owner, nhóm, người triage, approver, ticket/change/incident ID và SLA.
5. **Thời gian finding:** detected, ingested, triaged, assigned, acknowledged, remediation started, fixed, verified và closed.
6. **Thời gian permission:** grant, last used, excess detected, revoke requested, revoked, validated và exception expiry.
7. **Hành động:** commit/PR, artifact digest, scan result, permission diff, token/role thay thế và API revoke result.
8. **Xác minh:** rescan/test, negative access result, audit log của hệ thống đích và trạng thái runtime.
9. **Ngoại lệ:** lý do, risk acceptance, mitigation, owner, approver, expiry và lần review gần nhất.
10. **Hiệu quả:** median/P90 TTR/TTRv, SLA compliance, backlog age, exposure window, reopen/regrant rate và sự cố liên quan.

Rà soát lại khi thay scanner, IAM provider, secret manager, runner architecture hoặc quy trình deploy. Theo dõi thời gian chỉ có ý nghĩa khi mốc kết thúc phản ánh rủi ro đã được xử lý thực tế: finding được xác minh trên đúng source/artifact, và quyền dư thừa đã bị thu hồi ở hệ thống đích cùng các token/session liên quan. Kết hợp dữ liệu vòng đời, SLA và phân tích phân vị giúp nhóm biết điểm nghẽn nằm ở phát hiện, phân công, sửa chữa, approval hay xác minh, từ đó cải tiến đúng phần của pipeline.
