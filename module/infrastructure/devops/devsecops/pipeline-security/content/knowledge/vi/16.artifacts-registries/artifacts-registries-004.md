# Tách vùng lưu kết quả thử nghiệm khỏi vùng phát hành tin cậy

Pipeline thường tạo nhiều loại đầu ra: log kiểm thử, báo cáo coverage, package thử nghiệm, container image, binary trung gian, SBOM, provenance và artifact phát hành. Những đầu ra này không có cùng mức độ tin cậy. Artifact từ pull request hoặc job thử nghiệm có thể được tạo bởi mã chưa review, dependency chưa được chấp nhận hoặc runner có quyền hạn thấp. Nếu chúng được lưu cùng vùng với package phát hành và có thể ghi đè tag, thay nội dung hoặc được release job sử dụng trực tiếp, một đầu ra thử nghiệm có thể vượt qua ranh giới tin cậy và trở thành bản phát hành.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần tách vùng lưu trữ theo mục đích và mức độ tin cậy. Vùng thử nghiệm phục vụ trao đổi kết quả trong quá trình kiểm tra; vùng phát hành chỉ nhận artifact đã qua policy, được xác minh theo digest và có provenance phù hợp. Việc promote giữa hai vùng phải là một bước có kiểm soát, ghi lại producer, consumer, người/phê duyệt, digest và kết quả security gate. Không coi việc artifact được tạo bởi pipeline thành công là bằng chứng đủ để phát hành.

## 1. Vì sao cần tách vùng thử nghiệm và vùng phát hành?

Một job kiểm thử có thể chạy mã do contributor đề xuất, cài dependency mới hoặc tạo file tùy ý. Job đó có thể cần upload log, test report hoặc package để reviewer kiểm tra. Đây là nhu cầu hợp lệ, nhưng không đồng nghĩa job cần quyền ghi vào registry chính thức hoặc package namespace mà hệ thống production tin tưởng.

Nếu dùng chung storage và quyền, các rủi ro thường gặp gồm:

- Job pull request có thể ghi đè tag hoặc version mà release job sử dụng.
- Artifact thử nghiệm có tên giống package chính thức và bị consumer tải nhầm.
- Release job tải artifact theo tên hoặc tag mutable mà không kiểm tra producer.
- Job ít tin cậy có thể ghi manifest, checksum hoặc metadata mà job đặc quyền tin tưởng.
- Token upload dùng chung cho test và release khiến quyền ghi bị mở rộng không cần thiết.
- Cache, retention hoặc cleanup policy của vùng thử nghiệm có thể xóa nhầm artifact cần lưu trữ hoặc giữ lại dữ liệu nhạy cảm.
- Người dùng nhầm lẫn trạng thái “build thành công” với trạng thái “được phê duyệt phát hành”.

Tách vùng lưu trữ tạo ra một trust boundary rõ ràng. Job thử nghiệm chỉ ghi được dữ liệu vào khu vực dành cho thử nghiệm. Job phát hành có principal riêng, đọc đầu vào đã xác minh và ghi vào vùng phát hành sau khi các điều kiện bắt buộc đạt.

## 2. Phân loại vùng lưu trữ theo mức độ tin cậy

Không nhất thiết phải dùng một sản phẩm registry riêng cho từng loại artifact. Ranh giới có thể được thực thi bằng project, repository, namespace, bucket, storage account, registry, ACL hoặc policy riêng. Điều quan trọng là quyền và policy phải được hệ thống lưu trữ thực thi, không chỉ dựa vào quy ước đặt tên trong workflow.

| Vùng | Nội dung thường lưu | Producer được phép | Consumer phù hợp |
|---|---|---|---|
| Test/PR artifacts | Log, test report, coverage, package thử nghiệm | Job kiểm thử, kể cả job từ mã chưa review theo policy | Reviewer, job kiểm tra và người phát triển |
| Development artifacts | Build từ branch phát triển đã review | Protected development workflow | Test integration, staging có giới hạn |
| Quarantine | Artifact bị nghi ngờ, thiếu provenance hoặc chưa đạt gate | Scanner, importer hoặc quy trình điều tra được kiểm soát | Security team và người điều tra |
| Release candidate | Artifact đã qua các gate trước phát hành | Protected build/promote workflow | Job xác minh cuối và người phê duyệt |
| Trusted release | Package/image được phê duyệt để phân phối | Release identity chuyên biệt | Deployment, production consumer và khách hàng |
| Evidence store | SBOM, provenance, signature, scan result, approval record | Builder, scanner, signer và hệ thống audit được cấp quyền | Verifier, auditor và deployment policy |

Vùng quarantine không phải nơi thay thế release candidate. Nó dùng để giữ artifact cần kiểm tra hoặc điều tra mà không cho consumer thông thường sử dụng. Vùng evidence nên có quyền sửa/xóa tách biệt với quyền upload package để một job tạo artifact không thể tự sửa bằng chứng xác minh.

## 3. Thiết kế ranh giới bằng quyền thực tế

Một namespace có tên test hoặc release không tạo ra cách ly nếu cùng một token có thể ghi vào cả hai. Hãy dùng identity và ACL riêng cho từng vai trò:

- Job test chỉ có quyền upload vào test namespace của repository/project tương ứng.
- Job từ pull request không có quyền ghi vào release repository hoặc package namespace chính thức.
- Protected builder chỉ ghi vào khu vực build được kiểm soát.
- Promotion service đọc artifact nguồn và ghi artifact đích theo policy, không nhận quyền quản trị toàn registry.
- Release job chỉ publish digest đã được xác minh và có quyền ghi đúng package/repository.
- Deployment identity chỉ đọc artifact đã phát hành; không sửa nội dung package.
- Registry administrator và retention administrator là vai trò riêng, có audit và phê duyệt phù hợp.

Ưu tiên token ngắn hạn hoặc workload identity theo job. Credential upload test không nên được tái sử dụng cho release. Nếu registry chỉ hỗ trợ một credential có quyền rộng, cần đặt proxy/gateway hoặc tách project/registry account để thực thi quyền riêng. Không coi việc ẩn token trong secret store là cách ly nếu job không tin cậy vẫn có thể đọc token đó.

### 3.1. Ma trận quyền tối thiểu

| Principal | Test zone | Quarantine | Release candidate | Trusted release |
|---|---|---|---|---|
| PR/test job | Ghi trong namespace được cấp | Không | Không | Không |
| Protected build job | Đọc nếu cần | Không | Ghi candidate theo policy | Không |
| Scanner/verifier | Đọc | Ghi kết quả/quarantine theo quyền | Đọc | Đọc metadata |
| Promotion service | Đọc | Đọc nếu có yêu cầu điều tra | Đọc/ghi theo policy | Ghi đúng package |
| Release job | Không cần ghi | Không | Đọc digest đã duyệt | Ghi release |
| Deployment job | Không | Không | Không hoặc chỉ đọc | Đọc theo digest |
| Registry administrator | Quản trị theo phạm vi | Quản trị theo phạm vi | Quản trị theo phạm vi | Quản trị theo phạm vi |

Không cần cấp mọi quyền chỉ vì một job thực hiện nhiều bước. Nếu một workflow cần kiểm thử, ký và publish, hãy chia thành job hoặc service principal riêng để mỗi bước có đúng quyền cần thiết.

## 4. Không dùng tên file hoặc tag mutable làm bằng chứng nguồn gốc

Tên artifact như app.zip, latest, main, release hoặc build-123 có thể bị tái sử dụng, ghi đè hoặc trỏ sang nội dung khác. Chúng hữu ích để tìm kiếm nhưng không đủ để xác định chính xác nội dung.

Khi trao đổi artifact giữa các vùng, cần mang theo:

- Digest mật mã của nội dung (ví dụ SHA-256 hoặc digest theo định dạng registry).
- Repository/project và package coordinate.
- Source commit SHA và workflow revision.
- Producer run ID, job ID và builder identity.
- Thời điểm tạo, nền tảng/toolchain và dependency materials.
- SBOM, provenance, chữ ký và kết quả security gate tham chiếu đúng digest.

Consumer phải lấy artifact theo digest hoặc version bất biến, sau đó xác minh digest thực tế. Nếu chỉ tải theo tag mutable, tag có thể đã được chuyển sang artifact khác sau khi gate pass.

Với OCI registry, sử dụng image digest của manifest hoặc index cần triển khai. Với package/archive, tính hash của file cuối cùng. Digest không chứng minh artifact an toàn; nó chỉ định danh nội dung. Cần kết hợp digest với provenance, chữ ký và policy.

## 5. Promotion là một quyết định bảo mật

Promotion chuyển một artifact từ vùng có mức tin cậy thấp hơn sang vùng có mức tin cậy cao hơn. Đây không nên là thao tác copy file đơn thuần. Promotion phải kiểm tra điều kiện và tạo audit record để chứng minh tại sao artifact được chấp nhận.

Một quy trình promotion có thể gồm:

1. Xác định artifact nguồn bằng repository, package coordinate và digest.
2. Xác minh producer workflow, source commit, builder identity và run/job metadata.
3. Xác minh provenance và chữ ký theo trust policy.
4. Kiểm tra SBOM, vulnerability result, malware scan, secret scan và các security gate bắt buộc.
5. Xác minh artifact cuối cùng đúng với digest mà các gate đã kiểm tra.
6. Kiểm tra approval, branch/tag protection, environment và change record theo policy.
7. Copy hoặc promote đúng nội dung sang vùng đích mà không rebuild hoặc thay đổi byte ngoài quy trình đã khai báo.
8. Tính/đọc lại digest ở vùng đích và so sánh với digest nguồn.
9. Ghi promotion record gồm actor/service principal, thời điểm, digest nguồn/đích, gate result và approval reference.

Nếu bước promotion phải chuyển đổi định dạng hoặc repackage, artifact sau chuyển đổi là một đối tượng mới. Cần tính digest mới, tạo provenance cho phép biến đổi, chạy lại các gate phù hợp và xác minh object đích trước khi đánh dấu trusted.

### 5.1. Luồng promotion

~~~mermaid
flowchart TD
    A["PR/test job"] --> B["Test artifact zone"]
    B --> C["Xác minh producer và digest"]
    C --> D["Security gates: scan, SBOM, provenance"]
    D --> E{"Policy và approval đạt?"}
    E -->|Không| F["Giữ ở test/quarantine"]
    E -->|Có| G["Promotion service"]
    G --> H["Trusted release registry"]
    H --> I["Đọc lại và xác minh digest"]
    I --> J["Release/deploy theo digest"]
~~~

Mũi tên từ test zone sang release zone chỉ được thực hiện qua promotion service hoặc workflow được ủy quyền. Không để job test tự chọn package và tự ghi trực tiếp vào release namespace.

## 6. Tách pipeline test khỏi pipeline release

Có thể tách bằng workflow, job, runner group hoặc repository riêng tùy nền tảng. Mục tiêu là mã chưa được chấp nhận không thể tác động đến credential và storage của phát hành.

**Test workflow** thường:

- Chạy trên pull request hoặc branch phát triển.
- Có quyền đọc source và ghi test report trong namespace riêng.
- Không có token publish, signing key hoặc production credential.
- Dùng runner ephemeral và dữ liệu thử nghiệm.
- Upload kết quả với metadata producer rõ ràng.

**Release workflow** thường:

- Chỉ chạy trên source/ref được bảo vệ và workflow đã review.
- Dùng protected runner hoặc builder có cấu hình được kiểm soát.
- Nhận artifact theo digest từ producer được chấp nhận.
- Xác minh provenance, signature, SBOM và security gate.
- Yêu cầu approval/environment protection nếu policy quy định.
- Dùng credential riêng để promote/publish đúng namespace.

Không dựa duy nhất vào điều kiện if trong YAML để bảo vệ release. Cần branch protection, quyền sửa workflow, environment protection, runner group policy và ACL registry. Nếu contributor có thể sửa workflow release hoặc thay action được tin cậy, điều kiện trong file có thể bị thay đổi.

## 7. Ví dụ phân tách namespace trong pipeline

Ví dụ dưới đây là pseudocode YAML để minh họa ranh giới. Tên action, permission và input cần được ánh xạ sang CI provider/registry thật; ACL phải được thực thi ở registry hoặc storage layer.

~~~yaml
jobs:
  test:
    permissions:
      contents: read
    steps:
      - name: Run tests
        run: ./ci/test.sh
      - name: Upload test result
        uses: organization/ci/upload-test-artifact@<reviewed-full-commit-SHA>
        with:
          destination: test-zone/repository-123

  verify-release-candidate:
    needs: test
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Fetch protected build by digest
        uses: organization/ci/fetch-artifact@<reviewed-full-commit-SHA>
        with:
          source-digest: <approved-source-digest>
      - name: Verify provenance and security gates
        run: ./ci/verify-release-candidate.sh

  promote:
    needs: verify-release-candidate
    environment: production-release
    permissions:
      id-token: write
    steps:
      - name: Promote verified digest
        run: ./ci/promote-by-digest.sh
~~~

Ví dụ này không tự chứng minh source-digest hợp lệ hoặc tự giới hạn quyền registry. Trong triển khai thực tế, promotion service cần nhận digest từ metadata đã xác minh, xác thực workload identity, kiểm tra policy độc lập và ghi audit. Không lấy digest từ input do pull request tùy ý cung cấp rồi coi đó là đầu vào đáng tin.

## 8. Kiểm soát nội dung được upload vào test zone

Test zone vẫn có thể chứa mã độc, secret vô tình bị upload hoặc archive có cấu trúc gây hại. Vì vậy, cần kiểm soát cả quá trình upload và download:

- Giới hạn kích thước, loại file, số lượng file và thời gian lưu.
- Không cho upload credential, private key, token hoặc file cấu hình chứa secret.
- Quét file/archive trong sandbox trước khi consumer mở hoặc giải nén.
- Chặn path traversal, symlink nguy hiểm, archive bomb và file trùng tên có thể gây nhầm lẫn.
- Đặt namespace theo repository/project và run ID.
- Ghi producer identity, commit, workflow revision, digest và timestamp.
- Không cho consumer tự động thực thi artifact chỉ vì tải về thành công.
- Có retention ngắn cho log/test output và quy trình xóa dữ liệu theo policy.

Nếu test artifact cần được reviewer tải xuống, hiển thị rõ trạng thái chưa được phát hành và nguồn producer. Tránh đặt tên hoặc tag khiến người dùng nhầm nó với package chính thức.

## 9. Registry và package namespace cần chống ghi đè

Registry chính thức nên thực thi các thuộc tính:

- Package/release version bất biến sau khi publish, hoặc chỉ cho phép overwrite qua quy trình có kiểm soát.
- Quyền push được giới hạn theo repository, package namespace và environment.
- Quyền delete/retag tách khỏi quyền publish thông thường.
- Tag mutable không được dùng làm định danh duy nhất trong deployment.
- Package namespace nội bộ được bảo vệ khỏi dependency confusion và package name collision.
- Audit log ghi principal, package coordinate, digest, tag, thời điểm và hành động.
- Replication/mirroring giữ được digest và provenance, đồng thời ghi nhận nguồn.

Nếu registry hỗ trợ immutable tags hoặc immutable versions, bật cho vùng phát hành. Nếu không, dùng policy hoặc release service để chặn overwrite, đồng thời consumer luôn xác minh digest. Việc xóa package cũng cần được kiểm soát vì có thể phá vỡ khả năng tái lập hoặc điều tra.

## 10. Quarantine artifact khi thiếu bằng chứng hoặc có dấu hiệu bất thường

Không phải artifact nào cũng cần bị xóa ngay khi chưa đạt policy. Quarantine cho phép giữ nội dung để phân tích mà không cho pipeline release hoặc deployment tiêu thụ.

Các lý do quarantine:

- Không có provenance hoặc builder identity không nằm trong allowlist.
- Digest không khớp giữa producer, storage và consumer.
- Chữ ký không hợp lệ, signer không được tin cậy hoặc subject digest sai.
- Scan phát hiện malware, secret hoặc vulnerability vượt ngưỡng policy.
- Artifact được tạo từ workflow/ref/event không được phép.
- Package chứa file ngoài manifest hoặc có cấu trúc archive bất thường.
- Artifact có dấu hiệu được ghi bởi principal không đúng.

Quarantine cần có owner, lý do, thời điểm, digest, producer, kết quả kiểm tra và thời hạn xem xét. Chỉ người/role được ủy quyền mới có thể release khỏi quarantine. Không cho job thông thường tự xóa trạng thái quarantine hoặc copy trực tiếp object sang release zone.

## 11. Retention và cleanup khác nhau giữa các vùng

Test artifacts thường có vòng đời ngắn; release artifacts và evidence cần giữ lâu hơn theo nhu cầu vận hành, kiểm toán và khả năng rollback.

| Vùng | Retention gợi ý theo policy | Kiểm soát cần có |
|---|---|---|
| Test/PR artifacts | Ngắn, gắn với run hoặc pull request | Tự động hết hạn, giới hạn dung lượng và quyền truy cập |
| Development artifacts | Theo nhu cầu test/staging | Xóa theo branch/release lifecycle; không ảnh hưởng release |
| Quarantine | Đủ lâu để điều tra và quyết định | Legal/security hold, audit truy cập và xóa có phê duyệt |
| Release artifacts | Theo chính sách hỗ trợ, rollback và compliance | Immutable version/digest, backup và quyền xóa hạn chế |
| Evidence | Theo thời gian cần chứng minh release/deploy | Lưu tập trung, integrity protection và liên kết digest |

Không dùng một retention rule chung cho mọi namespace. Xóa test artifacts không nên xóa nhầm package release; dọn cache không được xóa bằng chứng phát hành; quarantine hold cần ngăn lifecycle job xóa object trước khi điều tra hoàn tất.

## 12. Kiểm tra tính toàn vẹn sau khi copy hoặc replicate

Copy giữa registry, project hoặc region có thể làm thay đổi metadata, manifest hoặc digest tùy định dạng và cơ chế. Sau promotion/replication:

1. Lấy digest từ nguồn đã xác minh.
2. Thực hiện copy/promote theo cơ chế giữ nguyên nội dung.
3. Lấy digest từ vùng đích.
4. So sánh digest nguồn và đích theo đúng loại object.
5. Xác minh chữ ký và provenance ở vùng đích.
6. Ghi promotion/replication event và principal thực hiện.

Với OCI image, digest của manifest/index là định danh nội dung; tag chỉ là tham chiếu. Với package format khác, tính hash của file cuối. Nếu registry chuyển đổi representation, ghi nhận quan hệ nguồn/đích và tạo bằng chứng cho object mới; không giả định digest phải giống nhau nếu định dạng đã thay đổi.

Deployment nên kéo image/package theo digest đã được phê duyệt. Nếu buộc phải dùng tag, policy cần xác minh tag đang trỏ đến digest đã phê duyệt ngay trước khi deploy và ghi digest thực tế vào deployment record.

## 13. Audit trail cho upload, promotion và phát hành

Mỗi hành động thay đổi vùng lưu trữ cần được truy vết. Audit record nên có:

- Actor hoặc service principal.
- Repository/project và namespace nguồn/đích.
- Run ID, attempt, job ID và workflow revision.
- Source commit SHA và builder identity.
- Package coordinate, version, tag và digest.
- SBOM/provenance/signature reference.
- Security gate result và policy version.
- Approval/environment reference khi có.
- Hành động upload, copy, promote, retag, delete hoặc quarantine.
- Timestamp, request ID và kết quả.

Log cần được gửi đến hệ thống độc lập mà runner không thể sửa/xóa. Không lưu token hoặc secret thô trong audit record. Tách quyền upload package khỏi quyền chỉnh sửa audit evidence và retention policy.

## 14. Phát hiện vi phạm ranh giới giữa test và release

Theo dõi các tín hiệu:

- Principal của pull request/test job cố ghi vào release namespace.
- Release package được tạo bởi workflow hoặc runner không nằm trong allowlist.
- Một version/tag chính thức bị overwrite hoặc retag ngoài release workflow.
- Artifact được promote mà thiếu digest, provenance, signature hoặc scan result.
- Digest tại vùng đích khác digest nguồn mà không có biến đổi được khai báo.
- Release job tải artifact theo tên/tag thay vì digest.
- Artifact test chứa secret, file ngoài manifest hoặc executable bất thường.
- Quarantine artifact bị truy cập, xóa hoặc promote trái quy trình.
- Audit log thiếu run ID, producer identity hoặc actor cho hành động publish.

Khi có tín hiệu, chặn promotion, giữ artifact và evidence để điều tra, thu hồi credential của principal có nguy cơ và kiểm tra mọi consumer đã tải artifact. Nếu package đã đến production, xác định digest thực tế đã triển khai và áp dụng quy trình incident response/release rollback phù hợp.

## 15. Checklist tách vùng thử nghiệm khỏi vùng phát hành

- [ ] Test, development, quarantine, release candidate, trusted release và evidence có namespace hoặc storage boundary rõ.
- [ ] ACL được thực thi ở registry/storage; tên namespace không phải kiểm soát duy nhất.
- [ ] Job untrusted chỉ có quyền ghi vào test zone riêng.
- [ ] Credential test và release tách biệt; release dùng identity riêng, scope hẹp và TTL phù hợp.
- [ ] Artifact được định danh bằng digest, không chỉ bằng tên hoặc tag mutable.
- [ ] Promotion kiểm tra producer, source, builder, provenance, signature và security gate.
- [ ] Copy/repackage được xem là biến đổi cần kiểm tra lại; digest vùng đích được xác minh.
- [ ] Release job không rebuild hoặc tự chọn artifact tùy ý sau gate.
- [ ] Registry release có immutable version/tag hoặc cơ chế chặn overwrite.
- [ ] Test artifact được quét và không tự động thực thi khi tải về.
- [ ] Quarantine có owner, lý do, audit và quy trình phê duyệt release.
- [ ] Retention riêng cho test, quarantine, release và evidence.
- [ ] Audit log liên kết actor, run/job, source SHA, digest và hành động registry.
- [ ] Deployment tham chiếu đúng digest đã được xác minh và phê duyệt.

## Kết luận

Tách vùng lưu kết quả thử nghiệm khỏi vùng phát hành tin cậy giúp ngăn mã chưa review hoặc job ít quyền thay đổi package mà production tiêu thụ. Ranh giới phải được thực thi bằng namespace, identity và ACL thực tế; test job không có quyền ghi release, còn release job chỉ promote artifact theo digest sau khi xác minh producer, provenance, signature, SBOM và security gate. Mọi copy, repack hoặc thay đổi nội dung cần được xem là một bước tạo artifact mới và xác minh lại. Khi test zone, quarantine, release store và evidence store có retention, audit và quyền riêng, pipeline vừa hỗ trợ phản hồi nhanh vừa giữ được nguồn gốc và tính toàn vẹn của bản phát hành.
