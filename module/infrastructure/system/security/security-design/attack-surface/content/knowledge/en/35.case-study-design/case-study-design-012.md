# Đánh giá residual risk

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Thiết kế case study**. Bài học hướng dẫn cách đánh giá rủi ro còn lại sau khi các kiểm soát bảo mật đã được thiết kế hoặc triển khai. Đánh giá residual risk giúp xác định liệu rủi ro của một attack path còn nằm trong giới hạn tổ chức cho phép hay cần bổ sung kiểm soát, thay đổi kiến trúc, giảm exposure hoặc chuyển cấp quyết định.

## 1. Residual risk là gì?

**Residual risk** là phần rủi ro còn tồn tại sau khi đã tính đến các kiểm soát thực sự có hiệu lực. Kiểm soát có thể làm giảm khả năng xảy ra, giảm tác động, giới hạn phạm vi ảnh hưởng hoặc cải thiện khả năng phát hiện và khôi phục. Tuy nhiên, kiểm soát hiếm khi loại bỏ hoàn toàn mọi điều kiện của một threat scenario.

Cần phân biệt:

- **Inherent risk:** rủi ro trước khi tính đến các kiểm soát.
- **Control design:** mức độ phù hợp của thiết kế kiểm soát với threat scenario.
- **Control effectiveness:** mức độ kiểm soát được triển khai, vận hành và duy trì đúng thiết kế.
- **Residual risk:** rủi ro còn lại sau khi xem xét hiệu quả thực tế của các kiểm soát.
- **Target risk:** mức rủi ro mong muốn sau các hành động dự kiến hoặc đang triển khai.

Một policy được viết trong tài liệu chưa chứng minh kiểm soát hoạt động. Một firewall rule có thể đúng về thiết kế nhưng chưa được áp dụng lên mọi instance; một alert có thể tồn tại nhưng không có người nhận; một MFA policy có thể không bao phủ service account. Residual risk phải dựa trên bằng chứng về trạng thái hiệu lực và khả năng vận hành.

## 2. Vì sao cần đánh giá residual risk?

Sau khi sửa một finding hoặc triển khai kiểm soát, hệ thống vẫn có thể còn đường tấn công thay thế, điều kiện khai thác khác hoặc tác động vượt dự kiến. Đánh giá residual risk giúp:

- Xác định kiểm soát đã giảm rủi ro đến mức nào.
- Phát hiện các bước trong attack path vẫn có thể xảy ra.
- Quyết định có cần remediation bổ sung hoặc containment không.
- So sánh rủi ro còn lại với risk appetite và ngưỡng chấp nhận.
- Xác định người có thẩm quyền quyết định và thời hạn review.
- Ưu tiên nguồn lực cho các rủi ro có tác động lớn.

Không nên kết luận “đã an toàn” chỉ vì finding ban đầu đã được đóng. Một lỗ hổng có thể được vá nhưng credential đã bị lộ vẫn cần rotate; một endpoint có thể bị chặn ở gateway nhưng origin vẫn truy cập trực tiếp; một quyền IAM có thể được thu hẹp nhưng session cũ vẫn còn hiệu lực.

## 3. Bắt đầu từ threat scenario và tài sản

Residual risk cần được đánh giá theo một kịch bản cụ thể, không chỉ theo tên control. Ghi rõ:

1. Tài sản và owner: service, API, dữ liệu, identity, network hoặc cloud resource nào bị ảnh hưởng?
2. Threat actor: anonymous user, authenticated user, partner, insider hay compromised workload?
3. Entry point: tác nhân bắt đầu từ đâu và có thể tiếp cận bằng cách nào?
4. Attack path: các bước, quyền và trust boundary dẫn đến mục tiêu là gì?
5. Impact: confidentiality, integrity, availability, quyền và phạm vi ảnh hưởng ra sao?
6. Existing controls: kiểm soát nào được cho là làm giảm khả năng hoặc tác động?
7. Evidence: dữ liệu nào chứng minh path và control đang hoạt động?

Nếu phạm vi thay đổi giữa các môi trường hoặc tenant, đánh giá riêng từng phạm vi. Không gộp một API public với một API nội bộ nếu authentication, dữ liệu và quyền phía sau khác nhau.

## 4. Đánh giá inherent risk

Inherent risk mô tả mức rủi ro khi chưa tính các kiểm soát. Có thể đánh giá theo likelihood và impact, nhưng cần giải thích điều kiện thực tế.

**Likelihood** có thể xem xét:

- Mức độ tiếp cận entry point và số lượng tác nhân có thể tương tác.
- Độ phức tạp và điều kiện khai thác.
- Khả năng có exploit, threat intelligence hoặc dấu hiệu khai thác thực tế.
- Mức độ phổ biến của cấu hình yếu hoặc dependency bị ảnh hưởng.
- Khả năng tác nhân có credential, tương tác người dùng hoặc quyền ban đầu cần thiết.

**Impact** có thể xem xét:

- Dữ liệu có thể bị đọc, sửa, xóa hoặc xuất.
- Quyền đặc biệt có thể đạt được và hành động có thể thực hiện.
- Dịch vụ, tenant, region hoặc quy trình nghiệp vụ bị ảnh hưởng.
- Tác động tài chính, pháp lý, quyền riêng tư, hợp đồng và uy tín.
- Khả năng lan sang hệ thống phụ thuộc hoặc tạo persistence.
- Thời gian phát hiện, containment và khôi phục.

Không sử dụng điểm số kỹ thuật như một kết luận duy nhất. CVSS, EPSS, KEV hoặc threat intelligence có thể là đầu vào, nhưng cần đặt trong bối cảnh tài sản, exposure, reachability và kiểm soát của tổ chức.

## 5. Đánh giá thiết kế và hiệu quả kiểm soát

Với mỗi control, đánh giá ít nhất ba khía cạnh:

| Khía cạnh | Câu hỏi | Bằng chứng gợi ý |
|---|---|---|
| Thiết kế | Control có ngăn hoặc giảm đúng threat scenario không? | Architecture, policy, threat model, control specification |
| Triển khai | Control có bao phủ đúng tài sản, phiên bản và môi trường không? | Runtime config, inventory, deployment record, policy evaluation |
| Vận hành | Control có hoạt động liên tục, được giám sát và có owner không? | Test result, alert, audit log, maintenance record, incident drill |

Một kiểm soát có thể thất bại theo nhiều cách:

- **Coverage gap:** chỉ áp dụng trên một số endpoint, region, tenant hoặc instance.
- **Configuration drift:** cấu hình runtime lệch khỏi baseline hoặc IaC.
- **Bypass path:** origin, IPv6, proxy, route cũ hoặc credential khác bỏ qua control.
- **Detection gap:** sự kiện không tạo alert, alert không có owner hoặc log bị mất.
- **Operational failure:** certificate hết hạn, agent dừng, policy không đồng bộ hoặc rule không được review.
- **Dependency risk:** control phụ thuộc vào identity provider, DNS, cloud service hoặc bên thứ ba có rủi ro riêng.

Không cộng điểm hiệu quả cho một control chỉ dựa trên việc nó tồn tại. Nếu không có bằng chứng kiểm thử hoặc quan sát runtime, ghi rõ mức độ chưa xác minh và giữ bất định trong đánh giá residual risk.

## 6. Xem xét tác động của từng loại control

Kiểm soát có thể tác động đến likelihood hoặc impact theo cách khác nhau:

- **Preventive:** authentication, authorization, network segmentation, input validation và least privilege có thể chặn một hoặc nhiều bước của path.
- **Detective:** audit log, alert, EDR và anomaly detection giúp phát hiện sớm nhưng không nhất thiết ngăn bước đầu tiên.
- **Containment:** isolate workload, disable endpoint, revoke credential hoặc restrict egress giúp giới hạn phạm vi khi có sự cố.
- **Recovery:** backup, restore, key rotation và disaster recovery giúp giảm thời gian hoặc hậu quả sau sự cố.

Một control phát hiện không nên được coi như control ngăn chặn. Ví dụ, alert khi bucket bị mở public có thể giảm thời gian exposure nếu có người xử lý nhanh, nhưng không tự ngăn truy cập anonymous. Tương tự, backup giúp phục hồi dữ liệu nhưng không khôi phục bí mật đã bị lộ.

## 7. Đánh giá likelihood và impact sau kiểm soát

Sau khi kiểm tra controls, đánh giá lại likelihood và impact theo cùng một threat scenario. Ghi rõ thay đổi nào làm giảm khả năng và thay đổi nào làm giảm hậu quả.

Ví dụ bảng đánh giá định tính:

| Mức | Likelihood | Impact |
|---|---|---|
| 1 — Rất thấp | Cần nhiều điều kiện hiếm, có nhiều rào cản đã kiểm chứng | Ảnh hưởng nhỏ, phạm vi giới hạn và dễ khôi phục |
| 2 — Thấp | Có thể xảy ra nhưng cần điều kiện hoặc quyền khó đạt | Ảnh hưởng hạn chế đến một chức năng hoặc nhóm nhỏ |
| 3 — Trung bình | Có đường tiếp cận thực tế, một số kiểm soát có thể bị vượt | Ảnh hưởng đáng kể đến một service hoặc nhóm dữ liệu |
| 4 — Cao | Entry point dễ tiếp cận hoặc có exploit đáng tin cậy | Ảnh hưởng lớn đến dữ liệu, quyền hoặc dịch vụ quan trọng |
| 5 — Rất cao | Đang bị khai thác hoặc điều kiện khai thác phổ biến và trực tiếp | Có thể gây mất dữ liệu lớn, kiểm soát hệ thống hoặc gián đoạn diện rộng |

Đây là thang minh họa; tổ chức cần định nghĩa tiêu chí và cách tính riêng. Không nhân likelihood với impact một cách máy móc nếu thang đo không có ý nghĩa định lượng. Ghi cả mức đánh giá, lý do, bằng chứng và độ tin cậy.

## 8. Đánh giá rủi ro tổng hợp và phụ thuộc

Residual risk của một tài sản có thể đến từ nhiều attack path. Khi đánh giá tổng thể, cần xem xét:

- Nhiều path có cùng dẫn đến một tài sản hoặc dữ liệu không?
- Một control dùng chung có thể bị lỗi và làm nhiều path mở đồng thời không?
- Credential hoặc identity provider có tạo một điểm tập trung quyền không?
- Shared service, DNS, CI/CD hoặc cloud control plane có blast radius lớn không?
- Các rủi ro riêng lẻ có thể kết hợp thành một chuỗi nghiêm trọng hơn không?
- Có sự phụ thuộc giữa likelihood của các bước khiến việc cộng điểm bị sai lệch không?

Không cộng cơ học các điểm risk của từng finding để tạo điểm tổng. Xác định scenario tổng hợp, dependency và control dùng chung. Nếu một control là điểm lỗi tập trung, cần đánh giá riêng khả năng nó bị vô hiệu hóa và hậu quả trên nhiều tài sản.

## 9. Bất định, giả định và confidence

Đánh giá residual risk luôn có giới hạn dữ liệu. Ghi nhận:

- **Evidence:** cấu hình hiệu lực, log, trace, test result, policy và audit record.
- **Assumption:** điều kiện được giả định nhưng chưa xác minh.
- **Unknown:** phần chưa có dữ liệu hoặc không quan sát được.
- **Confidence:** độ tin cậy của kết luận dựa trên chất lượng, độ mới và phạm vi bằng chứng.
- **Time boundary:** thời điểm bằng chứng được thu thập và thời điểm cần review lại.

Ví dụ, không có log truy cập không chứng minh không có truy cập nếu log pipeline bị gián đoạn. Một scan pass không chứng minh tất cả instance đã được quét nếu inventory thiếu. Một policy được export từ control plane có thể không phản ánh rule ở host hoặc proxy.

Khi confidence thấp, không tự động hạ residual risk. Cần thu thập thêm bằng chứng, tăng giám sát hoặc áp dụng biện pháp phòng ngừa cho đến khi bất định được giải quyết.

## 10. So sánh với risk appetite và ngưỡng chấp nhận

**Risk appetite** là mức và loại rủi ro tổ chức sẵn sàng theo đuổi hoặc duy trì để đạt mục tiêu. **Risk tolerance** mô tả giới hạn cụ thể quanh mức đó cho một loại tài sản, quy trình hoặc thời gian.

Để kết luận residual risk, xác định:

1. Ngưỡng chấp nhận áp dụng cho tài sản và dữ liệu.
2. Mức residual risk hiện tại và độ tin cậy của đánh giá.
3. Yêu cầu pháp lý, hợp đồng, privacy và chính sách bắt buộc.
4. Các ngoại lệ hoặc rủi ro tích lũy đã tồn tại trên cùng tài sản.
5. Người có thẩm quyền quyết định và thời hạn review.

Một rủi ro có thể nằm dưới ngưỡng kỹ thuật nhưng vẫn không được chấp nhận nếu vi phạm nghĩa vụ pháp lý hoặc hợp đồng. Người đề xuất control không tự có quyền chấp nhận residual risk; quyết định cần thuộc risk owner và cấp phê duyệt theo ma trận thẩm quyền.

## 11. Lập kế hoạch xử lý residual risk

Nếu residual risk vượt ngưỡng hoặc confidence không đủ, xem xét các lựa chọn:

- **Remediate:** sửa code, nâng cấp dependency, thu hẹp quyền hoặc thay cấu hình.
- **Mitigate:** thêm WAF, segmentation, rate limit, monitoring hoặc xác thực tăng cường.
- **Contain:** disable endpoint, isolate workload, revoke credential hoặc giới hạn egress.
- **Avoid:** ngừng chức năng, loại bỏ tài sản hoặc chuyển sang thiết kế khác.
- **Accept:** chấp nhận có thời hạn bởi người có thẩm quyền, kèm lý do và kiểm soát bù.

Mỗi hành động cần owner, priority, due date, tiêu chí hoàn thành và phương pháp retest. Nếu chọn acceptance, ghi residual risk, compensating controls, approver, ngày hết hạn và trigger review. Không chuyển finding sang trạng thái đã khắc phục chỉ vì có kế hoạch hoặc đã được chấp nhận.

## 12. Ví dụ case study: residual risk của API nhiều tenant

Một nền tảng SaaS có API công khai cho phép người dùng đọc hồ sơ. Review phát hiện service dùng database chung cho nhiều tenant. Finding ban đầu là nguy cơ user tenant A có thể đọc hồ sơ tenant B nếu object authorization bị thiếu.

**Inherent risk:** entry point public, người dùng đã xác thực có thể thay đổi object ID; nếu service truy vấn database không ràng buộc tenant, dữ liệu khách hàng khác có thể bị lộ. Impact cao do dữ liệu nhạy cảm và nhiều tenant cùng sử dụng database.

**Controls được triển khai:** service lấy tenant context từ principal đã xác minh; query luôn ràng buộc tenant ID; authorization kiểm tra object ownership; response DTO loại trường nội bộ; audit log ghi principal, object và quyết định truy cập.

**Đánh giá hiệu quả:** code review xác nhận query predicate; test hai tenant thử nghiệm xác nhận user A không đọc được object của tenant B; runtime log cho thấy authorization denial được ghi nhận. Tuy nhiên, một endpoint export cũ chưa được kiểm thử và một batch service dùng chung query layer.

**Residual risk:** path chính bị ngắt ở object authorization, nhưng export endpoint và batch service còn khoảng trống xác minh. Không kết luận rủi ro đã thấp trên toàn bộ nền tảng. Cần bổ sung test export, rà soát query layer dùng chung và kiểm tra principal của batch service. Trong thời gian đó, giới hạn quyền export và tăng audit cho endpoint liên quan.

Sơ đồ minh họa:

```mermaid
flowchart TD
    U[User in tenant A] --> API[Public profile API]
    API --> AUTH[Verified principal and tenant context]
    AUTH --> OBJ[Object authorization]
    OBJ -->|Control enforced| DB[(Shared tenant database)]
    OBJ -. legacy export path not verified .-> EXP[Export endpoint]
    EXP --> DB
```

Sơ đồ thể hiện control đã xác minh trên path chính và khoảng trống ở path export. Kết luận cần gắn với phiên bản API, môi trường và bằng chứng tại thời điểm review.

## 13. Mẫu residual risk assessment record

Một bản ghi đánh giá có thể gồm:

| Trường | Nội dung |
|---|---|
| Risk ID | Mã rủi ro ổn định |
| Asset / owner | Tài sản, môi trường và người chịu trách nhiệm |
| Threat scenario | Tác nhân, entry point, attack path và mục tiêu |
| Inherent likelihood/impact | Đánh giá trước kiểm soát và lý do |
| Controls | Thiết kế, phạm vi và owner của từng kiểm soát |
| Control evidence | Cấu hình hiệu lực, test, log và thời điểm |
| Control effectiveness | Đánh giá thiết kế, triển khai và vận hành |
| Residual likelihood/impact | Mức sau kiểm soát và cơ sở đánh giá |
| Confidence / uncertainty | Bằng chứng thiếu, giả định và unknown |
| Risk appetite comparison | Ngưỡng áp dụng và kết luận |
| Decision | Remediate, mitigate, contain, avoid hoặc accept |
| Action owner / due date | Người xử lý và thời hạn |
| Approver / review date | Người có thẩm quyền và ngày đánh giá lại |

Ví dụ bản ghi:

```yaml
risk_id: RR-API-021
asset: multi-tenant-profile-api
scenario: cross-tenant-object-read
inherent_risk:
  likelihood: high
  impact: high
controls:
  - tenant-context-from-verified-principal
  - object-level-authorization
  - tenant-scoped-database-query
  - response-field-minimization
control_evidence:
  - code-review-PR-842
  - cross-tenant-test-report-119
  - authorization-audit-sample
residual_risk:
  likelihood: low-for-profile-read
  impact: high-if-bypass-occurs
  confidence: medium
unknowns:
  - legacy-export-endpoint-not-verified
decision: additional-verification-required
owner: profile-platform-team
review_trigger: export-test-and-query-layer-review
```

Đây là ví dụ cấu trúc, không phải kết luận cho một hệ thống thật. Cần ghi rõ phạm vi, thời điểm và evidence; không dùng mức định tính như một phép tính chính xác nếu chưa có phương pháp hiệu chuẩn.

## 14. Theo dõi và đánh giá lại residual risk

Residual risk có thể thay đổi khi threat, tài sản hoặc hiệu quả control thay đổi. Cần review lại khi:

- Có exploit mới, threat intelligence mới hoặc dấu hiệu khai thác thực tế.
- Endpoint mới được mở, dữ liệu mới được xử lý hoặc service chuyển môi trường.
- Control bị tắt, drift, mất agent hoặc không còn owner.
- Thay đổi IAM, network, DNS, API contract hoặc dependency.
- Xuất hiện incident, near miss hoặc retest thất bại.
- Ngoại lệ đến hạn, biện pháp bù không hoạt động hoặc risk appetite thay đổi.
- Bằng chứng mới làm thay đổi confidence hoặc mức likelihood/impact.

Đặt lịch review theo mức rủi ro và trigger sự kiện. Một residual risk cao cần review thường xuyên hơn một rủi ro thấp đã có kiểm soát ổn định. Cập nhật risk register, attack path, control evidence và quyết định khi có thay đổi.

## 15. Kiểm thử chất lượng đánh giá residual risk

Kiểm tra quy trình đánh giá bằng các tình huống:

1. Cung cấp một control chỉ tồn tại trong tài liệu nhưng chưa có runtime evidence; reviewer không được đánh giá nó là hiệu quả đã xác nhận.
2. Chỉ kiểm thử một endpoint trong khi API có nhiều route/version; assessment phải ghi rõ coverage gap.
3. Tắt log source hoặc agent; confidence và residual risk phải phản ánh telemetry gap.
4. Cung cấp exploit mới cho cùng threat scenario; reviewer phải đánh giá lại likelihood.
5. Thay đổi data classification hoặc thêm tenant; reviewer phải đánh giá lại impact và blast radius.
6. Tạo một control dùng chung cho nhiều path; đánh giá phải xét failure mode và dependency tập trung.
7. Cho một risk owner không đúng thẩm quyền phê duyệt; quy trình phải từ chối hoặc chuyển cấp.
8. Đến ngày review của acceptance; hồ sơ phải được xem xét lại và cập nhật trạng thái.
9. Retest phát hiện một path thay thế vẫn hoạt động; residual risk phải được nâng hoặc mở lại finding.
10. Kiểm tra traceability từ threat scenario đến control, evidence, decision và action owner.

## 16. Checklist đánh giá residual risk

- [ ] Threat scenario, asset, owner, entry point và attack path được xác định.
- [ ] Inherent risk được đánh giá trước khi tính control.
- [ ] Control design, deployment và operating effectiveness được xem xét riêng.
- [ ] Bằng chứng phản ánh cấu hình hiệu lực và phạm vi thực tế.
- [ ] Bypass path, shared dependency và coverage gap được đánh giá.
- [ ] Residual likelihood và impact có lý do và confidence.
- [ ] Unknown, assumption và thời điểm evidence được ghi rõ.
- [ ] Risk appetite, tolerance và nghĩa vụ bắt buộc được đối chiếu.
- [ ] Quyết định và thẩm quyền phê duyệt được xác định.
- [ ] Finding còn lại có action owner, priority, due date và retest.
- [ ] Acceptance có thời hạn, kiểm soát bù và trigger review.
- [ ] Đánh giá được cập nhật khi threat, tài sản hoặc control thay đổi.

## Kết luận

Đánh giá residual risk cần bắt đầu từ threat scenario và tài sản, sau đó xác minh thiết kế, triển khai và hiệu quả vận hành của từng kiểm soát. Mức rủi ro còn lại phải phản ánh likelihood, impact, bằng chứng, bất định và các đường tấn công thay thế. So sánh với risk appetite giúp quyết định cần khắc phục, giảm thiểu, cô lập hay chấp nhận có thời hạn; review định kỳ và theo sự kiện giữ cho quyết định phù hợp khi hệ thống thay đổi.
