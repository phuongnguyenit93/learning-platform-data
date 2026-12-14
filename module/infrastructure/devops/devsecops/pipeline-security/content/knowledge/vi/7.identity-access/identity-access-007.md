# Tách danh tính kiểm tra với danh tính công bố

Trong `DEVSECOPS_PIPELINE_SECURITY`, job kiểm tra mã nguồn và job công bố artifact phục vụ hai mục đích khác nhau, nên không nên dùng chung một danh tính có quyền rộng. Job kiểm tra thường chạy mã, script và dependency có thể đến từ pull request hoặc nguồn chưa được tin cậy. Job công bố lại có quyền ghi package, đẩy image, ký release hoặc tạo phiên bản chính thức. Nếu job kiểm tra giữ được credential công bố, một thay đổi độc hại trong mã hoặc công cụ kiểm tra có thể sử dụng quyền đó để phát hành nội dung chưa được chấp nhận.

Thiết kế an toàn tách **danh tính kiểm tra** khỏi **danh tính công bố**. Danh tính kiểm tra chỉ đọc mã và ghi kết quả vào vùng tạm được giới hạn. Danh tính công bố chỉ được cấp cho job riêng sau khi nguồn, artifact, security gate và điều kiện phát hành đã được xác minh. Việc tách phải được thực thi tại hệ thống cấp quyền, registry và hệ thống đích; đặt hai tên khác nhau trong YAML không tạo ra hai ranh giới bảo mật nếu chúng vẫn dùng cùng token hoặc service account.

## 1. Danh tính trong pipeline là gì?

Danh tính là thực thể mà hệ thống khác dùng để xác thực một yêu cầu và quyết định quyền được phép thực hiện. Trong CI/CD, danh tính có thể là token do nền tảng cấp, service account, role cloud, workload identity, tài khoản máy hoặc credential của registry. Một job có thể sử dụng nhiều danh tính trong suốt vòng đời, nhưng mỗi danh tính cần gắn với một mục đích và phạm vi cụ thể.

| Danh tính | Mục đích | Quyền thường cần | Quyền cần tránh |
|---|---|---|---|
| Danh tính checkout/verify | Lấy mã nguồn và chạy test, lint, scan | Đọc repository và tải dependency được phép | Ghi nhánh, ghi package chính thức, ký release hoặc truy cập production. |
| Danh tính build | Tạo artifact ứng viên và ghi metadata build | Đọc nguồn, dùng builder và ghi vùng artifact tạm theo run/repository | Ghi đè release chính thức hoặc triển khai production. |
| Danh tính xác minh | Kiểm tra digest, provenance, chữ ký và security gate | Đọc artifact và bằng chứng, đọc policy | Sửa artifact, cấp ngoại lệ cho chính mình hoặc deploy. |
| Danh tính công bố | Đưa artifact đã xác minh vào registry/package chính thức | Ghi đúng namespace/repository, tạo release hoặc ký theo phạm vi được giao | Đọc secret tùy ý, sửa mã nguồn hoặc truy cập tài nguyên production không liên quan. |
| Danh tính triển khai | Cập nhật workload trong một môi trường cụ thể | Deploy đúng ứng dụng/namespace/project và đọc artifact đã phát hành | Ghi package, thay đổi policy CI hoặc quản trị toàn bộ tài khoản cloud. |
| Danh tính quản trị runner | Đăng ký, cấu hình và cập nhật runner | Quản lý đúng runner pool và cấu hình được giao | Dùng như credential của job ứng dụng hoặc chia sẻ với job không tin cậy. |

Không phải pipeline nào cũng cần đủ các danh tính trên thành các tài khoản độc lập. Tuy nhiên, các quyền có tác động khác nhau nên cần được tách về mặt kiểm soát. Tối thiểu, job xử lý đầu vào chưa tin cậy không được giữ credential có thể công bố hoặc triển khai artifact.

## 2. Vì sao phải tách danh tính kiểm tra và công bố

Job kiểm tra thường chạy nội dung có thể thay đổi bởi người đóng góp: mã ứng dụng, test, script build, dependency hook, plugin hoặc cấu hình pipeline. Khi mã chạy trên runner, nó có thể truy cập mọi credential và tài nguyên mà job nhìn thấy. Nếu cùng job đó có quyền ghi registry chính thức, lỗ hổng trong test hoặc script build có thể biến thành khả năng phát hành trái phép.

Tách danh tính giúp giới hạn phạm vi ảnh hưởng:

- Mã từ pull request có thể được kiểm tra mà không nhận quyền ghi package hoặc quyền production.
- Credential công bố chỉ xuất hiện trong job có định nghĩa và chủ sở hữu riêng, sau khi các điều kiện được đáp ứng.
- Việc thu hồi hoặc xoay vòng credential công bố không làm gián đoạn quyền đọc của mọi job kiểm tra.
- Log registry và audit có thể phân biệt rõ artifact được tạo, được xác minh và được công bố bởi danh tính nào.
- Một token bị lộ ở job verify không tự động cho phép kẻ tấn công thay thế bản phát hành chính thức.

Tách danh tính cũng hỗ trợ separation of duties. Người hoặc job tạo artifact không nên tự quyết định rằng artifact đó đủ điều kiện phát hành nếu quy trình yêu cầu xác minh độc lập. Có thể dùng job xác minh riêng, policy ngoài repository hoặc phê duyệt môi trường để quyết định cấp quyền công bố.

## 3. Nguyên tắc thiết kế quyền

### Quyền tối thiểu theo hành động

Mỗi danh tính chỉ nhận quyền cần cho hành động cụ thể. Ví dụ, danh tính verify có thể đọc repository và ghi báo cáo scan; danh tính publish chỉ ghi vào một package/repository; danh tính deploy chỉ thay đổi workload trong một namespace. Tránh dùng một token quản trị để đơn giản hóa cấu hình.

Phạm vi quyền nên giới hạn theo nhiều chiều:

- **Tài nguyên:** repository, package, registry namespace, project cloud, cluster hoặc namespace cụ thể.
- **Hành động:** read, write, publish, sign, deploy hoặc approve; không gộp thành quyền admin nếu không cần.
- **Nguồn:** tổ chức/repository, workflow identity, branch/tag hoặc commit được phép.
- **Môi trường:** dev, staging và production có danh tính hoặc role riêng.
- **Thời gian:** credential chỉ tồn tại trong khoảng thời gian cần thiết và hết hạn sau job.
- **Ngữ cảnh:** event type, runner pool, policy result và approval có thể là điều kiện để cấp quyền.

### Danh tính theo job và môi trường

Không cấp credential ở cấp workflow nếu chỉ một job cần. Job kiểm tra không nên kế thừa quyền ghi của job publish. Tương tự, quyền deploy production không nên có mặt trong job build hoặc job deploy staging. Nếu nền tảng dùng cơ chế permission mặc định hoặc kế thừa, cần kiểm tra quyền hiệu lực thực tế sau khi áp dụng mọi lớp cấu hình.

### Credential ngắn hạn

Ưu tiên workload identity federation hoặc cơ chế cấp token ngắn hạn thay cho khóa truy cập dài hạn được lưu trong secret store. Credential ngắn hạn giảm khoảng thời gian có thể lạm dụng khi bị lộ và có thể ràng buộc với danh tính workflow, repository, ref, audience và môi trường. Thời hạn ngắn không thay thế least privilege: một token có quyền admin trong vài phút vẫn có thể gây tác động lớn.

### Không chia sẻ bí mật giữa miền tin cậy

Không lưu credential công bố trong image runner, workspace, cache, artifact hoặc biến môi trường toàn cục. Không truyền token qua output giữa job hoặc ghi vào file để job sau đọc. Hãy để identity provider hoặc nền tảng cấp danh tính riêng cho job có quyền khi cần.

## 4. Luồng công việc với danh tính tách biệt

Luồng điển hình gồm build/verify, xác minh và công bố. Artifact được chuyển giữa các bước bằng định danh nội dung và bằng chứng, không bằng cách chuyển credential từ job này sang job khác.

```mermaid
flowchart TD
    Source[Repository và commit] --> Verify[Job verify<br/>Danh tính chỉ đọc]
    Verify --> Candidate[(Artifact ứng viên<br/>vùng tạm theo run)]
    Verify --> Evidence[Kiểm tra và metadata build]
    Candidate --> Validate[Job xác minh<br/>Danh tính chỉ đọc]
    Evidence --> Validate
    Validate --> Decision{Digest, provenance,<br/>gate và nguồn hợp lệ?}
    Decision -->|Không| Block[Chặn và ghi bằng chứng]
    Decision -->|Có| Approval[Phê duyệt phát hành<br/>nếu policy yêu cầu]
    Approval --> Publish[Job publish<br/>Danh tính ghi registry]
    Publish --> Release[(Registry chính thức)]
    Release --> Deploy[Job deploy<br/>Danh tính theo môi trường]
    Deploy --> Target[Hệ thống đích]
    Verify -.-> Audit[Audit log]
    Validate -.-> Audit
    Publish -.-> Audit
    Deploy -.-> Audit
```

Job verify tạo artifact ứng viên và ghi nhận commit, workflow, run ID, builder identity cùng digest. Job xác minh đọc artifact và bằng chứng để kiểm tra tính hợp lệ. Chỉ khi quyết định gate đạt, job publish mới nhận credential ghi registry. Job deploy sau đó dùng danh tính riêng để triển khai digest đã công bố.

Trong một số nền tảng, build và verify có thể nằm trong cùng workflow hoặc cùng job graph. Điều quan trọng là job xử lý mã không tin cậy không được nhìn thấy credential công bố, và quyết định cấp quyền phải được thực hiện ở ranh giới mà job đó không thể tự sửa hoặc giả mạo.

## 5. Ràng buộc workload identity với nguồn đáng tin

Workload identity federation cho phép job nhận token từ nền tảng CI và đổi lấy credential của nhà cung cấp cloud hoặc registry mà không phải lưu khóa dài hạn. Hệ thống đích xác minh token và áp dụng trust policy. Cấu hình trust cần ràng buộc chặt chẽ, nếu không bất kỳ workflow nào trong tổ chức có thể yêu cầu quyền publish.

Các thuộc tính thường cần kiểm tra:

| Thuộc tính | Câu hỏi chính sách |
|---|---|
| Issuer | Token được phát hành bởi nền tảng CI hoặc identity provider được tin cậy nào? |
| Audience | Token được cấp cho đúng registry/cloud service dự kiến hay có thể dùng ở nơi khác? |
| Subject | Danh tính có gắn với đúng repository, workflow, ref hoặc environment không? |
| Repository/organization | Có giới hạn đúng tổ chức và repository được phép phát hành không? |
| Ref/branch/tag | Chỉ nhánh protected hoặc tag phát hành được chấp nhận? |
| Workflow identity | Có ràng buộc với workflow/reusable workflow cụ thể đã được review không? |
| Environment | Production role chỉ được yêu cầu sau khi môi trường đã được phê duyệt? |
| Token lifetime | Thời hạn token và credential đổi được có phù hợp với thời gian job? |
| Permissions | Role đích chỉ có quyền ghi package cần thiết hoặc deploy đúng tài nguyên? |

Không nên chỉ ràng buộc theo tên repository nếu mọi workflow trong repository đều có thể sửa hoặc yêu cầu token. Với job publish, cần xem xét cả workflow path/identity, ref, environment protection và quyền thay đổi workflow. Nếu người tạo pull request có thể sửa workflow rồi chạy nó trong cùng trust context với job publish, điều kiện trust chưa đủ chặt.

## 6. Ví dụ cấu hình khái niệm

Đoạn YAML sau minh họa việc cấp quyền riêng theo job. Đây là cấu hình khái niệm; cú pháp và trường thực tế phải theo nền tảng CI/CD và nhà cung cấp danh tính.

```yaml
jobs:
  verify:
    runs_on: isolated_untrusted_runner
    permissions:
      repository: read
      candidate_artifact: write
      package_registry: none
      production: none
    secrets: none
    steps:
      - checkout_source
      - build_test_and_scan
      - upload_candidate_with_digest

  validate_release:
    needs: [verify]
    runs_on: controlled_verification_runner
    permissions:
      repository: read
      candidate_artifact: read
      provenance: read
      package_registry: none
    checks:
      - source_ref_is_protected
      - all_required_gates_passed
      - artifact_digest_matches_attestation
      - builder_identity_is_accepted

  publish:
    needs: [validate_release]
    condition: validate_release == "PASS"
    environment: release
    runs_on: isolated_publisher
    permissions:
      package_registry: write_specific_package
    identity: federated_publish_identity
    token_lifetime: short
    input: verified_artifact_digest

  deploy_production:
    needs: [publish]
    condition: production_approval_and_policy_passed
    environment: production
    runs_on: isolated_deployer
    permissions:
      production_target: deploy_specific_service
    identity: federated_production_identity
    token_lifetime: short
    input: published_artifact_digest
```

Ví dụ cho thấy verify không có quyền registry hoặc production; validate chỉ đọc artifact và provenance; publish có quyền ghi đúng package; deploy có quyền trên đúng dịch vụ production. Cần xác minh hệ thống thực sự áp dụng các quyền này ở phía provider. Trường `identity` tự đặt trong YAML không có ý nghĩa bảo mật nếu không được liên kết với issuer, subject, audience và role policy thực tế.

## 7. Quyền ghi artifact ứng viên và quyền công bố

Artifact ứng viên cần một vùng lưu trữ riêng với registry chính thức. Vùng tạm có thể cho job build ghi theo repository/run ID, nhưng job đó không được thay thế tag phát hành hoặc ghi đè artifact đã công bố. Job xác minh có quyền đọc artifact ứng viên và bằng chứng liên quan; job publish lấy đúng digest đã xác minh và ghi vào namespace chính thức.

| Hoạt động | Danh tính nên sử dụng | Kiểm soát |
|---|---|---|
| Upload artifact ứng viên | Build identity | Namespace tạm; quyền ghi theo run/repository; không cho ghi release. |
| Đọc artifact để xác minh | Verification identity | Chỉ đọc; kiểm tra digest, nguồn tạo, provenance và policy. |
| Ký hoặc phát hành | Signing/publish identity | Credential riêng; chỉ cấp sau gate; ký đúng digest và lưu audit. |
| Đẩy package/image chính thức | Publish identity | Ghi vào package cụ thể; tag bất biến khi phù hợp; không có quyền deploy. |
| Triển khai | Environment deploy identity | Quyền đúng môi trường và dịch vụ; chỉ nhận digest đã phát hành. |

Nếu nền tảng không có vùng artifact tạm riêng, cần dùng repository/package staging hoặc storage có ACL theo run. Không dùng chung credential ghi staging và production nếu có thể tách. Tag không phải định danh bất biến; job publish/deploy nên dùng digest để xác định nội dung, còn tag chỉ là nhãn tham chiếu.

## 8. Những mẫu thiết kế không an toàn

### Một token dùng cho build, publish và deploy

Một secret duy nhất được cấp cho toàn workflow giúp cấu hình đơn giản nhưng khiến mọi bước có thể sử dụng quyền cao nhất. Nếu test hoặc script build bị kiểm soát, token có thể bị lấy và dùng để ghi package hoặc triển khai. Tách token/role theo job và chỉ cấp khi cần.

### Credential dài hạn nằm trong runner

Khóa cloud hoặc registry được lưu trong profile, file cấu hình hoặc image runner có thể tồn tại sau job và bị job khác đọc. Dùng federation/token ngắn hạn, tránh lưu trên disk và hủy/thu hồi sau công việc. Nếu credential có thể đã xuất hiện trên runner bị xâm nhập, coi nó là có nguy cơ và xoay vòng.

### Chỉ kiểm tra tên nhánh trong trust policy

Điều kiện dựa trên tên nhánh có thể không đủ để xác định nguồn, repository, workflow hoặc danh tính người yêu cầu. Cần xác minh issuer, subject, repository, workflow, ref và environment theo khả năng của identity provider. Nhánh protected cũng cần được bảo vệ khỏi thay đổi workflow trái phép.

### Job verify có quyền ghi registry chính thức

Nếu verify vừa chạy mã pull request vừa ghi package chính thức, mã chưa tin cậy có thể tác động trực tiếp tới release. Chuyển quyền ghi sang job publish riêng, chỉ nhận artifact theo digest sau khi gate và provenance đạt.

### Job publish tự build lại mã nguồn

Nếu publish checkout lại branch hiện tại rồi build lại, artifact có thể khác bản đã kiểm thử do commit, dependency, toolchain hoặc môi trường thay đổi. Publish nên lấy artifact ứng viên đã xác minh theo digest. Nếu bắt buộc build lại, phải chạy lại kiểm tra và tạo provenance mới trước khi cấp quyền ghi.

### Dùng chung danh tính giữa staging và production

Một role có thể deploy mọi môi trường sẽ làm tăng phạm vi ảnh hưởng khi token bị lộ. Dùng role riêng, trust policy riêng và phê duyệt riêng cho production. Không để credential production xuất hiện trong job staging hoặc kiểm tra pull request.

## 9. Kiểm soát vận hành và vòng đời credential

Danh tính tách biệt cần được quản lý trong suốt vòng đời:

1. **Tạo:** chỉ chủ sở hữu có thẩm quyền mới tạo service account, role hoặc trust relationship; tên và mục đích phải rõ ràng.
2. **Cấu hình:** giới hạn tài nguyên, hành động, nguồn, audience, môi trường và thời hạn; không cấp quyền mặc định rộng.
3. **Cấp:** chỉ job đáp ứng điều kiện mới nhận token; ưu tiên token ngắn hạn và danh tính liên kết.
4. **Sử dụng:** ghi nhận danh tính, job/run ID, tài nguyên và hành động; không đưa token vào log hoặc artifact.
5. **Thu hồi:** token hết hạn sau job; thu hồi trust hoặc role khi workflow/repository không còn được phép phát hành.
6. **Rà soát:** định kỳ kiểm tra role không dùng, quyền dư thừa, subject quá rộng và tài khoản không còn chủ sở hữu.
7. **Ứng phó:** khi nghi lộ token, thu hồi danh tính liên quan, kiểm tra hoạt động registry/cloud và xác minh artifact bị tác động.

Không nên dựa hoàn toàn vào việc xóa secret khỏi kho CI để kết thúc credential. Token đã được phát hành có thể vẫn còn hiệu lực tới khi hết hạn hoặc bị thu hồi ở provider. Quy trình ứng phó phải kiểm tra cả phía cấp token và phía tài nguyên nhận token.

## 10. Kiểm toán danh tính và hành động

Để chứng minh quyền đã được tách đúng, cần nối log của nền tảng CI với identity provider, registry và hệ thống đích. Các trường hữu ích gồm:

| Bằng chứng | Trường cần lưu |
|---|---|
| Workflow/job | Repository, workflow identity, event, ref, commit SHA, run ID và job ID. |
| Token/identity issuance | Issuer, subject, audience, role được đổi, thời gian cấp, thời hạn và kết quả xác thực. |
| Permission decision | Policy/trust rule version, điều kiện đã khớp và phạm vi quyền được cấp. |
| Registry action | Danh tính, package/repository, digest, tag, thao tác push/sign/delete và thời điểm. |
| Deployment action | Danh tính, môi trường, dịch vụ/tài nguyên, digest, người phê duyệt và kết quả. |
| Revocation/exception | Credential hoặc trust bị thu hồi, lý do, người thực hiện, ngoại lệ và thời hạn. |

Log nên được lưu tập trung với quyền ghi hạn chế và khả năng chống sửa/xóa bởi job. Cần cảnh báo khi danh tính verify cố ghi registry chính thức, publish identity được yêu cầu từ ref không được phép, production role được dùng ngoài workflow/environment dự kiến hoặc token được sử dụng sau thời gian job.

## 11. Ứng phó khi danh tính bị lộ hoặc dùng sai

Nếu phát hiện credential kiểm tra có quyền công bố, hoặc publish identity được sử dụng ngoài điều kiện, cần xử lý cả quyền và artifact:

1. Dừng job hoặc workflow có liên quan và tạm khóa trust policy/role bị lạm dụng khi cần.
2. Thu hồi token đang hiệu lực, xóa hoặc xoay vòng credential dài hạn và kiểm tra session/token exchange ở provider.
3. Xác định repository, workflow, runner, job và khoảng thời gian có thể bị ảnh hưởng.
4. Kiểm tra audit registry/cloud để tìm package bị ghi đè, artifact mới, chữ ký hoặc hành động deploy bất thường.
5. Đối chiếu digest và provenance của artifact đã phát hành; thu hồi hoặc thay thế bản phát hành không đáng tin cậy.
6. Khôi phục trust policy và quyền tối thiểu; tách lại danh tính verify, publish và deploy.
7. Kiểm thử lại luồng phát hành với token mới và lưu bằng chứng về phạm vi, nguyên nhân cùng hành động khắc phục.

Việc xoay vòng token không tự làm artifact đã bị thay thế trở nên an toàn. Cần xác minh nội dung được công bố và trạng thái hệ thống đích trong cùng khoảng thời gian.

## 12. Checklist triển khai

- [ ] Job kiểm tra không có quyền ghi package/release chính thức hoặc deploy production.
- [ ] Danh tính verify, validate, publish và deploy có phạm vi quyền riêng theo nhiệm vụ.
- [ ] Artifact ứng viên được lưu ở vùng tạm; publish chỉ ghi namespace chính thức được giao.
- [ ] Publish nhận artifact theo digest đã xác minh, không tự build lại từ branch thay đổi.
- [ ] Trust policy ràng buộc issuer, audience, repository, workflow, ref và environment phù hợp.
- [ ] Token ngắn hạn; không lưu credential trong image, workspace, cache, output hoặc artifact.
- [ ] Role ghi registry chỉ có quyền với package/repository cụ thể; role deploy chỉ có quyền trên môi trường/dịch vụ cụ thể.
- [ ] Production có phê duyệt và danh tính riêng; job kiểm tra/staging không nhìn thấy credential production.
- [ ] Job xác minh đọc được provenance và kết quả gate nhưng không thể sửa artifact hoặc tự cấp ngoại lệ.
- [ ] Log nối được run ID, identity issuance, registry action, artifact digest và deployment.
- [ ] Có cảnh báo cho hành vi dùng sai danh tính và quy trình thu hồi credential/trust.
- [ ] Đã thử tình huống token verify cố publish, publish từ ref sai và deploy không có approval; tất cả đều bị từ chối.

Tách danh tính kiểm tra khỏi danh tính công bố giúp giới hạn quyền của mã được thực thi trong pipeline và tạo bằng chứng rõ ràng về người hoặc workload đã thực hiện từng hành động. Khi job publish chỉ nhận credential ngắn hạn sau khi artifact, nguồn gốc và security gate được xác minh, một lỗi trong bước kiểm tra sẽ khó biến thành quyền phát hành trái phép.
