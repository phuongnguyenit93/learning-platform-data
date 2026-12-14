# Đánh dấu hoặc cách ly gói không còn đủ căn cứ tin cậy

Một package hoặc container image có thể đã được kiểm tra và phát hành hợp lệ, nhưng bằng chứng tin cậy của nó có thể thay đổi sau đó. Ví dụ, khóa ký bị lộ, builder bị xâm nhập, provenance không còn xác minh được, digest trong registry khác với digest đã phê duyệt, hoặc một dependency được phát hiện có hành vi độc hại. Khi đó, artifact không còn đủ căn cứ để tiếp tục được tải, promote hoặc deploy. Tổ chức cần có khả năng đánh dấu trạng thái tin cậy và cách ly artifact theo digest, đồng thời bảo toàn bằng chứng để điều tra.

Trong phần **Ứng phó sự cố** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **đánh dấu hoặc cách ly gói không còn đủ căn cứ tin cậy**. Nguyên tắc là phản ứng theo định danh nội dung bất biến, dừng các luồng tiêu thụ mới, cô lập artifact và bản sao liên quan, truy vết consumer đã nhận artifact, rồi chỉ khôi phục khi có bằng chứng mới được xác minh độc lập. Quarantine thay đổi trạng thái được phép sử dụng; nó không thay đổi digest của nội dung và không xóa lịch sử phát hành.

## 1. Khi nào package không còn đủ căn cứ tin cậy?

Artifact có thể mất trạng thái tin cậy khi một hoặc nhiều bằng chứng nền tảng không còn hợp lệ:

- Signature không xác minh được, signer certificate/key bị thu hồi hoặc signer identity bị đánh dấu compromise.
- Provenance thiếu, sai schema, không khớp repository/workflow/source commit hoặc builder không còn nằm trong trust policy.
- Digest tải từ registry khác digest đã được kiểm tra hoặc đã được phê duyệt.
- Builder/runner image, action, dependency hoặc signing service được xác định đã bị xâm nhập trong khoảng thời gian tạo artifact.
- SBOM, scan result hoặc security gate bị phát hiện không thuộc đúng digest hoặc được tạo bằng tool bị thao túng.
- Package có dependency độc hại, malware, secret thật hoặc nội dung không được phép.
- Registry audit cho thấy tag/version bị ghi đè, artifact bị thay thế hoặc publisher identity bị lạm dụng.
- Artifact được tạo từ source/ref không được phê duyệt hoặc workflow run không đáp ứng policy.
- Trust root, key policy hoặc verifier policy thay đổi và chữ ký cũ không còn đáp ứng tiêu chí chấp nhận.
- Bằng chứng quan trọng bị thiếu hoặc mâu thuẫn đến mức không thể xác minh nguồn gốc.

Không phải mọi vulnerability mới đều đồng nghĩa artifact phải bị quarantine. Cần đánh giá mức độ ảnh hưởng, khả năng khai thác, phạm vi triển khai và policy. Tuy nhiên, nếu tính xác thực hoặc tính toàn vẹn không còn xác minh được, artifact phải bị chặn cho tới khi có quyết định có căn cứ.

## 2. Phân biệt trạng thái artifact và trạng thái tag/version

Tên package, version hoặc tag là metadata để tìm kiếm. Digest xác định nội dung. Một tag như `stable` hoặc `2.4.1` có thể được chuyển sang digest khác, trong khi digest của artifact đã phát hành vẫn giữ nguyên.

Quyết định quarantine cần gắn với digest cụ thể:

| Đối tượng | Vai trò | Cách xử lý |
|---|---|---|
| Artifact digest | Định danh chính xác nội dung | Gắn trạng thái trust, block hoặc quarantine |
| Package/version | Tên phát hành mà consumer nhìn thấy | Gắn trạng thái revoked/quarantined và liên kết digest |
| Tag/alias | Con trỏ có thể thay đổi | Ngăn pull/promotion qua tag; giữ lịch sử mapping |
| Provenance/attestation | Bằng chứng nguồn gốc và builder | Bảo toàn bản gốc, đánh dấu invalid/suspect theo policy |
| Signature | Bằng chứng signer đã ký nội dung | Giữ lại, xác minh signer và thời điểm; cập nhật trust decision |
| SBOM/scan | Bằng chứng thành phần và kết quả kiểm tra | Liên kết với digest; đánh giá lại nếu tool hoặc dữ liệu bị ảnh hưởng |

Không ghi đè digest cũ hoặc tái sử dụng version để che giấu artifact đáng ngờ. Nếu registry hỗ trợ immutable version, giữ nguyên version và cập nhật trạng thái/metadata theo cơ chế quarantine. Nếu phải chuyển tag alias, ghi lại mapping cũ và mới trong audit record.

## 3. Các trạng thái trust nên được định nghĩa rõ

Một mô hình trạng thái đơn giản giúp mọi pipeline, registry và deploy controller áp dụng cùng một quyết định.

| Trạng thái | Ý nghĩa | Hành động tiêu thụ |
|---|---|---|
| Trusted | Bằng chứng hiện tại đáp ứng policy | Có thể tải/promotion theo quyền |
| Suspect | Có tín hiệu cần xác minh, chưa đủ kết luận | Tạm dừng promotion mới hoặc tăng kiểm tra |
| Quarantined | Artifact bị cô lập trong lúc điều tra | Chặn tải mới, publish, deploy và sử dụng trong build |
| Revoked | Artifact không còn được chấp nhận | Từ chối mọi luồng tiêu thụ theo policy |
| Superseded | Có artifact mới thay thế, artifact cũ vẫn cần lưu lịch sử | Chặn phát hành mới; xử lý runtime theo chính sách vòng đời |

Các trạng thái này cần có định nghĩa chuyển trạng thái, owner và quyền phê duyệt. Ví dụ, từ Suspect sang Quarantined có thể do incident commander hoặc security automation kích hoạt khi có tín hiệu đáng tin; từ Quarantined sang Trusted cần bằng chứng điều tra và approval độc lập. Không để publisher hoặc job tạo artifact tự thay trạng thái của chính artifact đó.

Quarantine và revoke có mục tiêu khác nhau. Quarantine giữ artifact trong vùng cô lập để điều tra; revoke tuyên bố artifact không còn được chấp nhận theo trust policy. Một artifact có thể chuyển từ Suspect sang Quarantined rồi Revoked, hoặc được khôi phục Trusted nếu tín hiệu ban đầu là false positive và có bằng chứng xác minh.

## 4. Kích hoạt phản ứng và xác định phạm vi ảnh hưởng

Nguồn phát hiện có thể đến từ:

- Security scanner, malware detection hoặc secret scanner.
- Signature/provenance verifier hoặc trust policy service.
- KMS/HSM, identity provider hoặc signing transparency log.
- Registry audit, package consumer report hoặc vendor advisory.
- Incident response về builder, runner, action, dependency hoặc credential.
- Runtime admission controller, EDR hoặc cloud control-plane audit.

Khi nhận tín hiệu, tạo incident/request record có ID duy nhất và thu thập tối thiểu:

- Artifact digest, package/version, registry/repository và media type.
- Source repository, commit SHA, workflow run ID và builder identity.
- Signature, provenance, SBOM và scan references.
- Thời điểm tạo, publish, tải và deploy.
- Trust policy/verifier version đã được dùng.
- Lý do nghi ngờ, nguồn phát hiện và mức độ tin cậy của tín hiệu.
- Owner chịu trách nhiệm, approver và phạm vi môi trường.

Xác định toàn bộ artifact liên quan bằng digest, không chỉ tìm version hoặc tag. Nếu builder hoặc signing identity bị ảnh hưởng, cần truy vấn các artifact khác được tạo/ký trong khoảng thời gian liên quan. Nếu dependency bị ảnh hưởng, dùng SBOM và dependency graph để tìm package chứa dependency đó.

## 5. Dừng luồng tiêu thụ trước khi điều tra sâu

Khi có căn cứ đáng tin rằng artifact có thể không an toàn, ưu tiên ngăn việc sử dụng mới. Các hành động có thể gồm:

1. Đánh dấu digest ở trạng thái Suspect hoặc Quarantined trong trust/policy service.
2. Chặn pull hoặc promotion từ registry bằng deny rule theo digest.
3. Ngăn tag/version liên quan được resolve trong release workflow.
4. Chặn admission/deploy cho workload tham chiếu digest đó.
5. Tạm dừng pipeline downstream đang chờ artifact.
6. Vô hiệu hóa automation có thể ký lại, retag hoặc publish lại artifact.
7. Cảnh báo owner, security/platform team và consumer có liên quan.

Không chỉ xóa tag. Consumer có thể truy cập trực tiếp digest hoặc mirror/cache. Deny policy cần áp dụng ở registry, artifact proxy, build cache, deployment admission và các luồng promotion. Nếu có nhiều registry/region, xác minh trạng thái quarantine đã đồng bộ đến từng nơi.

Nếu artifact đã chạy trong production, quarantine không tự gỡ nó khỏi workload hiện có. Cần đánh giá riêng việc rollback, scale down, redeploy artifact an toàn hoặc cô lập workload. Quyết định này phụ thuộc loại sự cố và tác động dịch vụ; phải có owner/incident commander phê duyệt.

## 6. Cách ly artifact nhưng bảo toàn bằng chứng

Quarantine nên ngăn artifact được tiêu thụ thông thường, đồng thời giữ bản sao có thể phục vụ điều tra. Một quy trình an toàn:

- Giữ nguyên artifact gốc và digest; không sửa file hoặc repack rồi gọi đó là bản gốc.
- Chuyển hoặc sao chép vào quarantine namespace/store có ACL riêng, chỉ incident/security responder được đọc.
- Tắt quyền pull công khai và quyền publish/overwrite trong vùng quarantine.
- Lưu provenance, signature, SBOM, scan output, registry audit và metadata phát hành.
- Tính lại digest của bản lưu và so sánh với digest ban đầu.
- Ghi người thực hiện, thời điểm, nguồn, đích, digest và incident ID.
- Bảo toàn log download/replication để xác định consumer đã nhận artifact.
- Không chạy package, binary, install script hoặc container image trong môi trường điều tra thông thường.

Nếu cần phân tích động, dùng sandbox cách ly, không có credential production, hạn chế network egress và ghi nhận mọi thao tác. Quarantine store không được trở thành registry phụ mà pipeline có thể pull nhầm.

Không xóa artifact ngay khi phát hiện sự cố. Xóa sớm có thể làm mất bằng chứng về nội dung, cấu trúc, malware hoặc nguồn gốc. Việc xóa chỉ thực hiện theo retention/legal policy sau khi incident owner phê duyệt và bằng chứng cần thiết đã được bảo toàn.

## 7. Đồng bộ quarantine tới registry, mirror và cache

Một artifact có thể tồn tại ở nhiều nơi:

- Registry gốc và registry mirror.
- Package proxy/cache của build system.
- Artifact store của CI run.
- Container node cache và image pull-through cache.
- Developer workstation hoặc local package cache.
- Backup, snapshot và archive release.
- Deployment bundle hoặc chart repository.

Cần lập danh sách nơi lưu và cơ chế đồng bộ trạng thái. Không giả định xóa tag ở registry gốc sẽ xóa digest ở mirror hoặc cache. Dùng policy deny theo digest tại điểm tiêu thụ; nếu hệ thống không hỗ trợ, thực hiện invalidation/eviction có kiểm soát và xác minh sau thao tác.

Các bước kiểm tra:

1. Truy vấn registry và mirror theo digest.
2. Xác định tag/version đang trỏ tới digest đó.
3. Tìm pipeline/cache key có thể chứa package hoặc layer liên quan.
4. Chặn download mới và thu hồi URL/signed link nếu còn hiệu lực.
5. Gửi yêu cầu eviction tới proxy/cache/node theo chính sách.
6. Xác minh digest không còn được phép resolve/pull qua mọi endpoint cần kiểm soát.
7. Ghi lại bản sao không thể thu hồi ngay và owner chịu trách nhiệm theo dõi.

Với OCI image, một manifest index có thể tham chiếu nhiều platform manifest. Nếu một platform manifest bị ảnh hưởng, đánh giá index và các digest liên quan. Chặn đúng các digest bị ảnh hưởng, nhưng không bỏ sót image index hoặc layer được chia sẻ.

## 8. Truy vết consumer và tác động downstream

Quarantine chỉ ngăn việc sử dụng tiếp theo; cần xác định artifact đã được tải, cài hoặc triển khai ở đâu.

Nguồn cần đối chiếu:

- Registry pull/download audit và identity consumer.
- CI workflow run, dependency resolution và build cache metadata.
- SBOM của package downstream.
- Deployment history, Kubernetes admission/audit và runtime image ID.
- Cloud control-plane event, release record và approval.
- Artifact promotion record giữa staging/production.
- Mirror/proxy logs và retention history.

Tạo danh sách consumer theo digest, package/version, repository, environment, owner và trạng thái hiện tại. Phân loại:

- Chưa từng tải.
- Đã tải nhưng chưa thực thi.
- Đã dùng trong build artifact khác.
- Đã publish như dependency/transitive dependency.
- Đã deploy trong staging hoặc production.
- Không xác định được do thiếu log.

Không giả định package chưa có log pull là chưa từng được sử dụng nếu hệ thống logging có gap. Ghi rõ mức độ chắc chắn của kết luận và nguồn đã kiểm tra. Với artifact downstream được build từ dependency đáng ngờ, đánh giá lại bằng SBOM/provenance và quyết định có quarantine digest downstream hay không.

## 9. Khôi phục trust sau điều tra

Chỉ đưa artifact trở lại Trusted khi có bằng chứng độc lập chứng minh điều kiện chấp nhận đã được đáp ứng. Tùy nguyên nhân:

- Nếu false positive: lưu bằng chứng giải thích, fingerprint và approval của security owner.
- Nếu signer key bị thu hồi: xác định thời điểm compromise, xác minh builder/source độc lập và ký lại artifact sạch bằng identity mới.
- Nếu provenance sai hoặc thiếu: tạo lại build trong builder tin cậy từ source/ref đã review và đầu vào được pin.
- Nếu digest mismatch: xác định nguyên nhân, tạo artifact mới và so sánh nội dung; không sửa metadata để làm khớp.
- Nếu registry bị ghi đè: phục hồi từ bản lưu có digest đã xác minh, sau đó kiểm tra lại chữ ký/provenance.
- Nếu dependency độc hại: cập nhật dependency, rebuild downstream và chạy lại security gate.

Artifact mới phải có digest mới nếu nội dung thay đổi. Tạo provenance, SBOM, signature và scan result mới cho đúng digest. Không ký lại artifact cũ chỉ để làm cho verifier chấp nhận nếu nguồn tạo hoặc nội dung chưa được xác minh.

Quyết định khôi phục cần owner khác với người thực hiện build/publish, có lý do, evidence references, policy version và thời điểm. Sau khi Trusted, cập nhật registry/policy cache và xác minh consumer có thể lấy đúng digest mới.

## 10. Ví dụ quarantine record và policy chặn theo digest

Một record quarantine có thể biểu diễn trạng thái và bằng chứng như sau:

```yaml
incident_id: IR-2026-0142
artifact:
  registry: registry.example.com
  repository: team/service
  package_version: "4.8.2"
  digest: "sha256:<64_HEX_DIGEST>"
trust_state: quarantined
reason:
  code: provenance_builder_compromised
  summary: "Builder identity bị nghi ngờ trong khoảng thời gian tạo artifact"
source:
  repository_id: "98765"
  commit: "<FULL_SOURCE_COMMIT>"
  workflow_run_id: "48152"
evidence:
  provenance_ref: "evidence://IR-2026-0142/provenance"
  signature_ref: "evidence://IR-2026-0142/signature"
  registry_audit_ref: "evidence://IR-2026-0142/registry-events"
controls:
  deny_pull: true
  deny_promotion: true
  deny_deployment: true
owner: "release-security"
created_at: "2026-12-14T09:30:00Z"
review_required: true
```

Ví dụ chỉ là schema minh họa. Record thực tế cần được lưu ở trust/policy store có quyền ghi hạn chế, versioning và audit. Không đặt secret hoặc token trong record.

Policy kiểm tra trước khi consumer tải/deploy có thể hoạt động theo nguyên tắc:

```text
if artifact.digest is in quarantine_or_revoked_registry:
    deny("artifact trust state blocks consumption")

if artifact.digest != approved_release.digest:
    deny("digest does not match approved release")

if provenance_or_signature_verification is missing_or_invalid:
    deny("required trust evidence is not valid")

allow only when:
    digest matches
    trust_state == "trusted"
    provenance and signature satisfy current policy
    target environment is authorized
```

Policy phải được áp dụng tại mọi điểm tiêu thụ có quyền: registry/proxy, pipeline promotion, deployment controller và runtime admission. Chỉ ghi trạng thái quarantine vào ticket hoặc wiki không ngăn được package tiếp tục được tải.

## 11. Audit và thông báo cho consumer

Một incident record cần cho phép tái dựng ai đã quyết định quarantine, artifact nào bị ảnh hưởng và biện pháp đã được thực hiện.

Ghi lại:

- Incident ID, nguồn phát hiện, mức độ và người điều phối.
- Digest, package/version, registry, tag và mọi mirror/cache liên quan.
- Trust evidence bị mất hiệu lực và policy version.
- Thời điểm chuyển trạng thái Suspect/Quarantined/Revoked.
- Người phê duyệt, thao tác deny, eviction, revoke và rollback.
- Danh sách consumer/downstream artifact và trạng thái xử lý.
- Bằng chứng được bảo toàn, vị trí lưu và hash của evidence.
- Điều kiện khôi phục, người phê duyệt và digest thay thế.
- Thông báo gửi tới owner/consumer và xác nhận tiếp nhận.

Thông báo nên có digest và package/version cụ thể, lý do, hành động cần thực hiện, thời hạn và nơi nhận cập nhật. Không gửi chỉ tên tag vì tag có thể trỏ sang nội dung khác. Không đính kèm artifact đáng ngờ hoặc raw evidence nhạy cảm vào kênh chia sẻ rộng.

## 12. Checklist đánh dấu và cách ly package

- **Trigger:** Có tín hiệu đủ căn cứ về signature, provenance, builder, digest, dependency hoặc registry compromise?
- **Identity:** Artifact được định danh bằng digest và liên kết với source/workflow/builder?
- **State:** Trạng thái Suspect, Quarantined, Revoked và Trusted có định nghĩa cùng owner?
- **Containment:** Pull, promotion, publish và deploy bị chặn theo digest?
- **Evidence:** Artifact gốc, provenance, signature, SBOM, scan và audit được bảo toàn?
- **Isolation:** Quarantine store có ACL riêng, không cho pipeline thông thường pull hoặc execute?
- **Propagation:** Registry, mirror, proxy, cache và runtime admission đã nhận deny policy?
- **Consumers:** Đã xác định package/downstream artifact và workload đã tải hoặc triển khai?
- **Recovery:** Rebuild/verify/sign mới có digest và provenance mới khi cần?
- **Approval:** Khôi phục Trusted do owner độc lập phê duyệt?
- **Audit:** Có incident ID, actor, timestamp, evidence reference, decision và notification?
- **Residual risk:** Những bản sao hoặc consumer không thể xác định đã được ghi rõ owner/theo dõi?

Security gate phải từ chối tải, promotion hoặc deploy nếu digest nằm trong quarantine/revoked state, evidence không còn hợp lệ, trạng thái trust chưa xác định hoặc target chưa có approval. Nếu policy service không truy cập được, hành động đặc quyền nên fail closed; không mặc định cho phép artifact chỉ vì registry vẫn trả về file.

## Kết luận

Khi bằng chứng nguồn gốc hoặc tính toàn vẹn không còn đủ tin cậy, artifact phải được đánh dấu theo digest và chặn khỏi các luồng tiêu thụ mới. Hãy bảo toàn bản gốc, cách ly trong store có ACL riêng, đồng bộ deny policy tới registry/mirror/cache và deployment admission, truy vết consumer, rồi chỉ khôi phục sau khi có build, provenance, signature và approval mới được xác minh. Quarantine không xóa lịch sử hay thay đổi nội dung; nó làm rõ trạng thái mà mọi pipeline và hệ thống triển khai phải tôn trọng.
