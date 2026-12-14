# Gắn chữ ký và bằng chứng với digest của gói

Một pipeline có thể tạo ra nhiều loại đầu ra: package, file nén, container image, SBOM, provenance, kết quả scan và bản ghi phê duyệt. Để consumer xác định các bằng chứng đó áp dụng cho đúng nội dung nào, cần liên kết chúng với định danh bất biến của artifact. Digest mật mã như SHA-256 cung cấp định danh theo nội dung; chữ ký xác thực mối liên hệ giữa nội dung hoặc statement và danh tính ký; attestation ghi lại các claim về cách artifact được tạo, kiểm tra hoặc phê duyệt.

Điểm quan trọng là chữ ký và bằng chứng phải tham chiếu đúng digest của gói được phát hành. Nếu chỉ ký một tag có thể thay đổi, một tên file chung chung hoặc một release label, consumer có thể xác minh nhầm nội dung. Nếu SBOM hoặc provenance không chỉ rõ subject digest, người dùng không thể chắc chắn báo cáo đó mô tả đúng artifact đang triển khai. Nếu artifact bị đóng gói lại, nén lại, chuyển đổi định dạng hoặc build lại, digest có thể thay đổi và bằng chứng cũ không tự động áp dụng cho bản mới.

Trong `DEVSECOPS_PIPELINE_SECURITY`, hãy coi digest là điểm nối giữa build, ký, scan, provenance, approval, promotion và deployment. Mỗi bằng chứng cần ghi rõ subject, digest algorithm, digest value, loại artifact và nguồn tạo; verifier phải kiểm tra chữ ký, danh tính signer, nội dung statement và policy trước khi cho phép sử dụng artifact.

## 1. Digest là định danh theo nội dung

Digest là kết quả của hàm băm mật mã áp dụng lên một chuỗi byte. Với SHA-256, kết quả thường được biểu diễn bằng 64 ký tự hex; cách viết phổ biến trong hệ thống artifact là `sha256:<hex-value>`. Nếu nội dung thay đổi, digest mới gần như chắc chắn khác digest cũ. Digest giúp nhận diện chính xác một nội dung cụ thể mà không cần dựa vào tên hoặc vị trí lưu trữ.

Ví dụ, hai file cùng tên `service.tar.gz` có thể có nội dung khác nhau. Tên file không đủ để phân biệt chúng; digest sẽ khác nếu byte khác. Ngược lại, nếu file được sao chép nguyên vẹn sang registry hoặc object storage khác, digest nội dung vẫn giữ nguyên dù URL và tên lưu trữ thay đổi.

```sh
sha256sum service.tar.gz
```

Kết quả có thể được ghi theo dạng:

```text
sha256:8f...c2  service.tar.gz
```

Chuỗi rút gọn `8f...c2` ở đây chỉ là minh họa, không phải digest dùng được. Khi vận hành, phải giữ đầy đủ giá trị digest và thuật toán. Không cắt ngắn digest trong manifest, policy hoặc log kiểm toán dùng để xác minh.

Digest không chứa danh tính người tạo, thời gian build, source commit hay đánh giá an toàn. Nó chỉ định danh byte được băm. Để chứng minh nguồn và quy trình, cần chữ ký và metadata có cấu trúc gắn với digest đó.

## 2. Chọn đúng đối tượng để tính digest

Một bản phát hành có thể có nhiều lớp nội dung. Với file package, digest có thể được tính trên chính file phát hành. Với container image, registry thường định danh manifest hoặc image index theo digest; mỗi platform manifest và layer cũng có digest riêng. Với một release bundle, digest của archive khác digest của từng file bên trong. Cần xác định rõ đối tượng được ký và được tham chiếu.

| Loại artifact | Đối tượng digest thường dùng | Điều cần ghi rõ |
|---|---|---|
| File `.tar.gz`, `.zip`, package | Byte của file phát hành | Thuật toán, tên/loại package, kích thước và digest file |
| OCI container image đơn nền tảng | OCI image manifest | Registry/repository và digest manifest |
| OCI multi-platform image | OCI image index/manifest list | Digest index và quan hệ với từng platform manifest |
| SBOM | Byte của tài liệu SBOM hoặc subject mà SBOM mô tả | Phân biệt digest tài liệu SBOM với digest artifact subject |
| Provenance/attestation | Payload/statement được ký; subject digest tham chiếu artifact | Digest artifact và digest/bundle của bằng chứng nếu lưu riêng |
| Release bundle nhiều file | Archive tổng hoặc manifest liệt kê digest từng file | Quy tắc đóng gói, đường dẫn tương đối và digest của từng thành phần |

Không ghi chung `artifact_digest` nếu hệ thống có thể nhầm digest của archive, image index, platform manifest hoặc SBOM. Dùng trường có ngữ nghĩa rõ, chẳng hạn `subject.digest`, `package_file_digest`, `oci_index_digest` hoặc `sbom_document_digest` theo schema của hệ thống.

## 3. Không dùng tag mutable làm định danh bằng chứng

Tag như `latest`, `stable`, `release-2026.12` hoặc `production` là tên tham chiếu có thể được cập nhật để trỏ sang nội dung khác. Tag hữu ích cho người dùng và điều phối, nhưng không phải định danh bất biến của artifact. Nếu pipeline ký tag rồi tag bị ghi đè, consumer có thể tải nội dung mới trong khi bằng chứng vẫn mô tả nội dung cũ.

Quy tắc nên áp dụng:

- Build và publish artifact trước, sau đó lấy digest từ registry hoặc tính digest theo định dạng được quy định.
- Ký và tạo attestation cho digest cụ thể, không chỉ cho tag.
- Lưu tag như metadata thuận tiện, nhưng dùng `repository@sha256:...` hoặc digest tương đương để xác minh và triển khai.
- Khi promotion sang registry khác, xác minh digest không đổi; nếu định dạng hoặc nội dung thay đổi, tạo digest mới và bằng chứng mới.
- Bật chính sách hạn chế ghi đè tag phát hành và audit các thao tác push/delete.
- Không cho phép bước deploy tự resolve lại một tag mutable sau khi gate đã phê duyệt digest.

Ví dụ tham chiếu OCI:

```text
registry.example.internal/team/service-api@sha256:<full-digest>
```

Tag vẫn có thể được lưu trong release metadata để hiển thị. Quyết định an toàn phải dựa trên digest đã được xác minh.

## 4. Phân biệt chữ ký artifact và chữ ký bằng chứng

Chữ ký artifact liên kết trực tiếp nội dung artifact với signer. Chữ ký attestation liên kết một statement có cấu trúc với signer; statement đó thường nêu subject digest của artifact và các predicate như provenance, SBOM, vulnerability scan hoặc approval.

Hai chữ ký có thể phục vụ mục đích khác nhau:

- **Artifact signature:** xác nhận bytes của package hoặc đối tượng OCI được ký.
- **Provenance attestation:** xác nhận claim về source, builder và quy trình build của artifact.
- **SBOM attestation:** xác nhận tài liệu SBOM được phát hành như bằng chứng mô tả artifact cụ thể.
- **Scan attestation:** ghi nhận công cụ, dữ liệu, policy và kết quả scan cho subject digest.
- **Approval attestation:** ghi nhận một quyết định phê duyệt gắn với artifact và môi trường cụ thể.

Nếu chỉ ký SBOM, điều đó chứng minh SBOM được ký bởi danh tính tương ứng; verifier vẫn phải kiểm tra SBOM nói về digest nào. Nếu chỉ ký artifact, điều đó không tự cung cấp danh sách dependency, nguồn build hoặc kết quả scan. Một pipeline có thể cần cả artifact signature và nhiều attestation.

## 5. Cấu trúc statement với subject digest

Một attestation thường có subject xác định đối tượng được mô tả và predicate chứa nội dung bằng chứng. Với mô hình in-toto Statement, subject có thể gồm tên và digest; predicate type xác định loại thông tin được ghi. Ví dụ dưới đây là JSON minh họa về cấu trúc, không phải một provenance hoàn chỉnh:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.internal/team/service-api",
      "digest": {
        "sha256": "<full-artifact-digest>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.internal/build-types/container/v1"
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.internal/builders/protected-release"
      }
    }
  }
}
```

Trong triển khai thật, predicate cần tuân theo schema/version của loại attestation được chọn. Không tự tạo trường tùy ý rồi gọi đó là SLSA provenance hợp lệ. Consumer phải kiểm tra schema, subject digest, predicate type và claim bắt buộc theo policy.

Digest trong `subject` là liên kết quan trọng: nó nói bằng chứng áp dụng cho artifact nào. Nếu một attestation chỉ nêu tên `service-api:release` mà không có digest, tag có thể trỏ sang artifact khác và consumer không có liên kết bất biến.

## 6. DSSE và bảo vệ payload attestation

DSSE (Dead Simple Signing Envelope) là định dạng envelope dùng để ký payload có kiểu dữ liệu. Envelope mang payload type, payload và chữ ký. Cơ chế pre-authentication encoding (PAE) giúp chữ ký ràng buộc cả payload type lẫn bytes của payload, tránh một payload bị diễn giải dưới loại nội dung khác.

Trong mô hình attestation, statement có subject digest được tuần tự hóa thành payload rồi đặt trong envelope và ký. Verifier cần:

1. Xác minh chữ ký envelope bằng key hoặc identity được tin cậy.
2. Kiểm tra payload type đúng với loại statement mong đợi.
3. Giải mã payload theo schema đã định.
4. Kiểm tra subject digest khớp artifact đang sử dụng.
5. Kiểm tra predicate và các claim theo policy.

Không nên chỉ giải mã payload và tin nội dung JSON. Payload đọc được không chứng minh chữ ký hợp lệ. Cũng không nên xác minh chữ ký nhưng bỏ qua payload type, schema hoặc subject digest.

## 7. Gắn provenance với đúng artifact

Provenance cần nêu artifact subject digest cùng thông tin nguồn và build. Một bản provenance hữu ích thường cho biết:

- Source repository hoặc URI được định danh ổn định.
- Commit SHA, ref hoặc revision đầu vào.
- Workflow/build definition và revision của workflow.
- Builder identity hoặc service tạo artifact.
- Build type, invocation ID và thời điểm theo schema.
- Dependency hoặc tham số đầu vào quan trọng theo mức yêu cầu.
- Digest của output artifact.

Verifier không chỉ kiểm tra provenance có chữ ký. Nó phải so sánh subject digest với artifact hiện tại; kiểm tra source repository/ref có được phép; builder identity có nằm trong allowlist; workflow có phải phiên bản được bảo vệ; và build type có đáp ứng mức tin cậy mong muốn.

Nếu provenance được tạo trong cùng job có thể bị mã nguồn kiểm soát, cần đánh giá mức độc lập của builder và signer. Một job không tin cậy không nên tự khai báo rằng nó đã chạy trong builder production. Claim về builder phải được phát hành hoặc xác nhận bởi thành phần có thể chứng minh identity và môi trường thực thi.

## 8. Gắn SBOM với digest của gói

SBOM liệt kê thành phần phần mềm và quan hệ phụ thuộc trong một artifact hoặc sản phẩm. Để sử dụng SBOM cho quản lý lỗ hổng, license và incident response, cần biết chính xác nó mô tả artifact nào.

Một SBOM có thể có digest riêng của tài liệu và đồng thời tham chiếu digest của artifact subject. Hai digest này không giống nhau:

- `sbom_document_digest`: digest của chính file SBOM.
- `subject_digest`: digest của package/image mà SBOM mô tả.

Nếu SBOM được cập nhật, digest tài liệu thay đổi dù artifact không thay đổi. Nếu artifact được rebuild, subject digest thay đổi và cần tạo hoặc xác minh lại SBOM cho bản mới. Không dùng SBOM của tag mutable nếu không biết tag đã trỏ đến digest nào tại thời điểm tạo.

Ví dụ metadata:

```yaml
artifact:
  name: service-api
  digest: sha256:<full-artifact-digest>
sbom:
  format: cyclonedx-json
  document_digest: sha256:<full-sbom-digest>
  subject_digest: sha256:<full-artifact-digest>
  generated_by: ci-sbom-job
```

Đây là cấu trúc nội bộ minh họa, không phải schema CycloneDX. Khi tạo CycloneDX hoặc SPDX, dùng các trường và quan hệ chuẩn của định dạng tương ứng; có thể bọc tài liệu trong attestation có subject digest.

Chữ ký của SBOM chứng minh tài liệu không bị thay đổi sau khi ký theo trust policy. Nó không chứng minh SBOM đầy đủ, chính xác hoặc đã nhận diện mọi thành phần. Cần xem công cụ tạo SBOM, phạm vi quét, nguồn metadata và thời điểm tạo.

## 9. Gắn kết quả scan với digest và ngữ cảnh đánh giá

Kết quả SAST, SCA, secret scan, malware scan hoặc container scan cần gắn với đúng source revision và artifact digest. Nếu report chỉ nêu tên package hoặc tag, người tiêu dùng có thể ghép nhầm kết quả với bản phát hành khác.

Một scan attestation hoặc report metadata nên ghi:

- Subject artifact digest và loại artifact.
- Source commit/build run liên quan.
- Scanner name/version và cấu hình quan trọng.
- Database/advisory feed timestamp hoặc revision.
- Policy version và ngưỡng áp dụng.
- Phạm vi scan, thành phần được kiểm tra và giới hạn đã biết.
- Finding, severity, trạng thái xử lý và exception reference.
- Thời điểm bắt đầu/kết thúc scan.

Nếu artifact bị repackage, nén lại hoặc thay đổi sau scan, cần xác định kết quả cũ có còn áp dụng không. Thông thường, nếu subject digest khác thì scan attestation cũ không khớp subject mới và cần scan lại hoặc có cơ chế chứng minh nội dung không đổi ở mức phù hợp.

Không coi một report có chữ ký là bằng chứng rằng kết quả scan đạt policy. Verifier cần kiểm tra cả nội dung finding, trạng thái scanner, feed freshness, policy version và exception. Chữ ký xác thực người phát hành report; policy engine quyết định report đó có đủ điều kiện.

## 10. Gắn approval với digest và môi trường

Phê duyệt phát hành hoặc triển khai cũng cần gắn với artifact digest. Nếu approver chấp thuận một tag rồi tag bị thay, approval có thể vô tình áp dụng cho nội dung khác. Approval nên chỉ rõ subject digest, repository/project, môi trường đích, mục đích và thời hạn.

Một approval record có thể chứa:

- Artifact digest được duyệt.
- Source revision và release/run ID.
- Environment hoặc deployment target.
- Approver identity và quyền phê duyệt.
- Thời điểm, lý do và ticket/change reference.
- Policy/gate result được xem xét.
- Thời hạn hoặc điều kiện hết hiệu lực.

Nếu artifact digest thay đổi, approval cũ không tự động áp dụng. Nếu môi trường thay đổi từ staging sang production, cần kiểm tra xem approval có bao gồm production hay cần phê duyệt riêng. Không cho phép job tự tạo biến `APPROVED=true` làm bằng chứng duy nhất; approval cần đến từ control plane hoặc hệ thống được tin cậy.

## 11. Ký package và file artifact

Với package dạng file, quy trình thường gồm tính digest, ký blob hoặc ký manifest chứa digest, lưu chữ ký/bundle và xác minh trước khi cài đặt hoặc phát hành. Có thể ký trực tiếp file hoặc ký một statement mô tả subject digest. Cần chọn một quy ước thống nhất để producer và consumer không nhầm đối tượng được ký.

Ví dụ với Sigstore Cosign cho file blob (cú pháp tùy phiên bản):

```sh
# Ký file bằng key được quản lý riêng.
cosign sign-blob --key cosign.key \
  --bundle service.tar.gz.sigstore.json \
  service.tar.gz

# Xác minh file và bundle bằng public key đã được tin cậy.
cosign verify-blob --key cosign.pub \
  --bundle service.tar.gz.sigstore.json \
  service.tar.gz
```

Trong môi trường production, private key nên nằm trong KMS/HSM hoặc signing service thay vì file trong workspace. Ví dụ dùng file key chỉ để minh họa luồng. Nếu dùng keyless signing, verifier phải ràng buộc issuer và certificate identity đúng workflow/repository; không chỉ xác minh rằng certificate do một CA tin cậy cấp.

Bundle chữ ký cần được lưu cùng artifact hoặc trong kho bằng chứng có thể truy xuất, nhưng không nên coi việc đặt hai file cạnh nhau là xác thực. Consumer vẫn phải kiểm tra chữ ký và trust policy. Nếu file bundle bị thay, xác minh phải thất bại hoặc không tìm được bằng chứng hợp lệ.

## 12. Ký container image theo digest

Với OCI image, nên push image trước, lấy digest từ registry rồi ký tham chiếu `repository@digest`. Ký một tag mutable có thể gây nhầm lẫn nếu tag đổi sau khi ký.

Ví dụ minh họa với Cosign:

```sh
IMAGE_REF="registry.example.internal/team/service-api"
IMAGE_DIGEST="sha256:<full-digest-from-registry>"

cosign sign --key cosign.key "${IMAGE_REF}@${IMAGE_DIGEST}"

cosign verify --key cosign.pub \
  "${IMAGE_REF}@${IMAGE_DIGEST}"
```

Đây là mẫu lệnh khái quát; tùy phiên bản Cosign và registry, cách cung cấp key, bundle, transparency log và lưu chữ ký có thể khác. Trong triển khai thật, lấy digest từ kết quả push hoặc registry API đã xác thực; không nhận digest từ biến do job untrusted tự khai báo.

Sau khi ký, consumer cần xác minh chữ ký cho đúng repository và digest. Một chữ ký hợp lệ từ signer khác hoặc repository khác không nhất thiết được chấp nhận. Policy nên ràng buộc danh tính signer với source repository, workflow, ref và môi trường phát hành.

## 13. Image index đa nền tảng và digest của platform manifest

Một image đa nền tảng có thể được đại diện bởi OCI image index (hoặc Docker manifest list), trỏ đến các manifest riêng cho từng kiến trúc/nền tảng. Digest của index khác digest của từng platform manifest. Consumer kéo image theo tag có thể nhận index rồi runtime chọn manifest phù hợp với host.

Khi ký và tạo bằng chứng, cần quyết định policy áp dụng ở cấp nào:

- Ký digest của image index để xác thực tập hợp platform manifest được công bố.
- Kiểm tra digest của platform manifest thực tế được triển khai.
- Đảm bảo index tham chiếu đúng các manifest đã được build/scan.
- Nếu platform manifest được thay, index digest thay đổi; nếu index giữ nguyên thì các nội dung được tham chiếu không thể âm thầm đổi mà không làm thay digest theo cấu trúc nội dung.

Một số công cụ có thể ký index và một số workflow có thể ký từng platform image. Cần kiểm tra hành vi thực tế của registry, signer và verifier. Không giả định chữ ký trên một platform manifest tự động xác thực index, hoặc ngược lại, nếu policy và công cụ không thiết lập mối liên kết đó.

## 14. Gắn nhiều attestation vào cùng một digest

Một artifact có thể có nhiều attestation: provenance, SBOM, scan, license decision, test result và approval. Mỗi attestation cần có subject digest giống với artifact tương ứng, trừ khi nó mô tả một đối tượng khác được chỉ rõ.

Ví dụ quan hệ:

```mermaid
flowchart TD
    A[Artifact digest D] --> B[Artifact signature]
    A --> C[Provenance attestation]
    A --> E[SBOM attestation]
    A --> F[Scan attestation]
    A --> G[Approval record]
    B --> H[Verifier policy]
    C --> H
    E --> H
    F --> H
    G --> H
    H --> I[Release decision cho digest D]
```

Không nhất thiết mọi attestation được ký bởi cùng một danh tính. Builder có thể phát hành provenance; công cụ SBOM có thể phát hành SBOM attestation; scanner hoặc policy service có thể phát hành scan result; approver/control plane có thể phát hành approval. Tách signer theo trách nhiệm giúp giảm việc một job tự khẳng định mọi kết quả.

Verifier cần kiểm tra từng attestation theo trust policy riêng. Ví dụ, provenance signer phải là builder identity được phép; scan signer phải là scanner service được quản trị; approval signer phải là người hoặc control plane có quyền phê duyệt môi trường đích.

## 15. Lưu chữ ký và attestation cùng OCI artifact

Với registry OCI, chữ ký và attestation có thể được lưu dưới dạng artifact liên quan (referrer) hoặc theo cơ chế tương thích của công cụ/registry. Điều này giúp consumer truy vấn bằng chứng liên quan đến digest của image. Một số hệ thống cũ dùng tag đặc biệt hoặc cách lưu trữ riêng; cần hiểu hành vi registry và công cụ đang triển khai.

Các yêu cầu:

- Registry phải bảo vệ quyền ghi/xóa đối với artifact và bằng chứng.
- Bằng chứng phải liên kết chính xác với subject digest.
- Consumer cần tìm bằng chứng theo digest, không dựa vào tag dễ thay đổi.
- Replication/mirroring phải giữ hoặc chuyển tiếp chữ ký và attestation theo cách có thể xác minh.
- Retention policy không được xóa bằng chứng trước khi hết thời hạn cần kiểm toán.
- Nếu registry không hỗ trợ referrer đúng cách, dùng kho bằng chứng ngoài nhưng giữ khóa liên kết digest và chữ ký.

Không giả định mọi registry hỗ trợ OCI referrers giống nhau. Hãy kiểm thử push, discover, pull, replication và delete với phiên bản registry cụ thể. Nếu bằng chứng được lưu ở một hệ thống khác, cần bảo vệ quyền truy cập và tính sẵn có của hệ thống đó.

## 16. Key-based signing và keyless signing

Có hai mô hình phổ biến để ký:

- **Key-based:** signer dùng khóa riêng được quản lý trong KMS/HSM hoặc thiết bị bảo vệ khóa. Verifier tin public key hoặc certificate tương ứng.
- **Keyless/workload identity:** signer dùng danh tính workload được issuer xác thực; certificate ngắn hạn hoặc cơ chế tương đương ràng buộc public key với identity. Bằng chứng transparency log/bundle có thể giúp kiểm tra lịch sử ký.

Key-based cần bảo vệ vòng đời khóa, backup, rotation, quyền sử dụng và thu hồi. Không lưu private key trong Git, image runner hoặc artifact. Ưu tiên KMS/HSM để thao tác ký diễn ra mà private key không rời vùng bảo vệ.

Keyless giảm nhu cầu phân phối private key dài hạn nhưng không tự bảo đảm mọi workflow đều được phép ký. Verifier cần kiểm tra issuer và identity cụ thể, ví dụ repository, workflow, ref hoặc environment theo claim mà issuer thực sự cung cấp. Nếu chỉ kiểm tra CA chung mà không ràng buộc subject/issuer, một workload khác có thể tạo chữ ký được chấp nhận ngoài ý muốn.

## 17. Transparency log và bundle bằng chứng

Transparency log ghi nhận sự kiện ký/attestation theo mô hình append-only để hỗ trợ kiểm toán và phát hiện việc ký không minh bạch. Trong hệ sinh thái Sigstore, Rekor là ví dụ về transparency log; bundle có thể chứa chữ ký, certificate và bằng chứng inclusion/checkpoint cần thiết để xác minh theo chế độ hỗ trợ.

Transparency log giúp tăng khả năng kiểm tra công khai và truy nguyên, nhưng không thay thế việc xác minh signer identity, digest hoặc policy. Một entry được ghi vào log vẫn có thể mô tả artifact độc hại; log chứng minh sự kiện đã được ghi nhận theo cơ chế, không chứng minh nội dung an toàn.

Khi lưu bundle:

- Giữ bundle gắn với artifact digest và release ID.
- Bảo vệ bundle khỏi bị thay hoặc mất; kiểm tra chữ ký và inclusion proof khi xác minh.
- Xác định verifier có cần truy cập log trực tuyến hay có thể xác minh offline từ bundle.
- Lưu thông tin issuer, certificate identity và thời điểm theo dữ liệu bằng chứng.
- Xử lý tình huống log hoặc dịch vụ transparency tạm thời không khả dụng theo policy.

Nếu dùng keyless signing, cần xác định bằng chứng nào phải được lưu cùng artifact để xác minh sau này, kể cả khi certificate đã hết hạn hoặc hệ thống issuer thay đổi. Không chỉ giữ URL đến một trang web có thể biến mất.

## 18. Thời điểm ký, timestamp và vòng đời trust

Chứng thư ngắn hạn có thể hết hạn sau khi artifact được ký. Một số hệ thống dựa vào transparency log hoặc trusted timestamp để chứng minh sự kiện ký xảy ra tại một thời điểm. Tuy nhiên, cách đánh giá chữ ký sau khi certificate hết hạn phụ thuộc mô hình trust, bundle, timestamp, trạng thái thu hồi và policy của verifier.

Không tự suy luận rằng:

- Certificate hết hạn thì mọi chữ ký cũ đều không hợp lệ.
- Có timestamp thì chữ ký chắc chắn được tạo trước khi khóa bị lộ.
- Có entry transparency log thì signer chắc chắn có quyền ký production.
- Chữ ký kiểm tra được về toán học thì identity vẫn được tổ chức tin cậy.

Verifier cần dùng quy tắc của hệ thống ký đang triển khai để đánh giá thời điểm ký, certificate chain, revocation và trust policy. Với sự cố lộ khóa, tổ chức cần xác định khoảng thời gian nghi ngờ, cập nhật trust policy và đánh giá artifact đã ký trong khoảng đó.

## 19. Xác minh theo policy trước khi sử dụng artifact

Consumer nên thực hiện một chuỗi kiểm tra thống nhất trước khi cài đặt, promotion hoặc deploy:

1. Lấy artifact theo digest từ registry/kho đã xác thực.
2. Tính hoặc xác minh digest của nội dung tải về.
3. Lấy chữ ký và attestation gắn với digest.
4. Xác minh chữ ký theo key/issuer/identity được cho phép.
5. Kiểm tra subject digest trong mỗi statement khớp artifact.
6. Kiểm tra source, builder, workflow, ref và các claim provenance.
7. Kiểm tra SBOM, scan result, policy version và approval theo yêu cầu.
8. Đánh giá trạng thái ngoại lệ, thu hồi signer và freshness của bằng chứng.
9. Chỉ sử dụng đúng digest đã được xác minh và phê duyệt.

Pseudocode:

```text
artifact = fetch(repository, requested_digest)
actual_digest = calculate_digest(artifact)
assert actual_digest == requested_digest

signature = fetch_artifact_signature(requested_digest)
verify_signature(signature, approved_signer_policy)

provenance = fetch_attestation(type="provenance", subject=requested_digest)
verify_attestation_signature(provenance, approved_builder_identity)
assert provenance.subject_digest == requested_digest
evaluate_provenance_claims(provenance, release_policy)

sbom = fetch_attestation(type="sbom", subject=requested_digest)
verify_attestation_signature(sbom, approved_sbom_issuer)
assert sbom.subject_digest == requested_digest

scan = fetch_attestation(type="scan", subject=requested_digest)
verify_attestation_signature(scan, approved_scanner_identity)
evaluate_scan_findings(scan, current_policy)

approval = fetch_approval(subject=requested_digest, environment=target)
verify_approval(approval, authorized_approver_policy)

deploy_exact_digest(requested_digest)
```

Đây là pseudocode mô tả logic, không phải API của một sản phẩm. Cần xử lý trường hợp thiếu attestation, scanner lỗi, dữ liệu advisory cũ, signer bị thu hồi và ngoại lệ hết hạn theo policy. Không cho phép consumer tự thay digest bằng tag sau khi xác minh.

## 20. Ví dụ tạo provenance attestation với Cosign

Cosign hỗ trợ ký artifact và tạo attestation cho image hoặc blob. Cú pháp thay đổi theo phiên bản, loại predicate và cách lưu bundle; cần pin phiên bản công cụ và kiểm thử với registry thực tế.

Ví dụ khái quát cho image:

```sh
IMAGE="registry.example.internal/team/service-api@sha256:<full-digest>"

cosign attest --key cosign.key \
  --type slsaprovenance \
  --predicate provenance.json \
  "$IMAGE"

cosign verify-attestation --key cosign.pub \
  --type slsaprovenance \
  "$IMAGE"
```

Ví dụ này minh họa việc attestation được tạo cho image tham chiếu bằng digest. Trong hệ thống thật, `provenance.json` phải tuân theo predicate schema được công cụ hỗ trợ và chứa subject phù hợp. Verifier vẫn cần đọc payload đã xác minh, kiểm tra subject digest, builder/source claims và policy; lệnh verify chữ ký không thay thế đánh giá claim.

Không để file `provenance.json` do job untrusted tự tạo làm bằng chứng duy nhất. Builder hoặc dịch vụ attestation cần phát hành dữ liệu dựa trên sự kiện build đã được xác thực và lưu trữ độc lập với workspace mà mã source có thể sửa.

## 21. Bằng chứng phải theo artifact qua promotion

Artifact thường được chuyển từ registry build sang registry release hoặc từ một môi trường sang môi trường khác. Nếu nội dung không đổi, digest nội dung có thể được giữ nguyên; bằng chứng cần tiếp tục truy xuất được và vẫn áp dụng cho cùng digest. Nếu công cụ promotion repackage, convert hoặc thay metadata nằm trong đối tượng được băm, digest có thể thay đổi.

Khi promotion:

- Ghi digest nguồn và digest đích.
- So sánh digest theo cùng thuật toán và cùng đối tượng được định danh.
- Giữ reference đến signature và attestation gắn với digest gốc.
- Nếu digest mới, tạo bằng chứng mới hoặc attestation mô tả quan hệ chuyển đổi theo policy.
- Không sao chép nhãn `verified` sang artifact khác mà không chạy lại verifier.
- Ghi actor/service, thời điểm, registry nguồn/đích và approval.

Một bản ghi promotion có thể chứng minh service đã chuyển artifact nào từ đâu đến đâu, nhưng không thay thế chữ ký và provenance của artifact. Nếu chuyển đổi định dạng, cần lưu mối quan hệ giữa artifact đầu vào và đầu ra, cùng công cụ và quy trình chuyển đổi.

## 22. Trường hợp multi-file release bundle

Một release có thể gồm binary, manifest, config mẫu, notice, SBOM và tài liệu. Chỉ ký một file binary sẽ không xác thực các file còn lại. Có thể đóng gói tất cả thành archive rồi ký digest của archive; hoặc tạo release manifest liệt kê digest từng file và ký manifest.

Ví dụ manifest nội bộ:

```json
{
  "release": "service-api-4.2.0",
  "files": [
    {
      "path": "bin/service-api",
      "digest": {"sha256": "<binary-digest>"}
    },
    {
      "path": "licenses/THIRD_PARTY_NOTICES.txt",
      "digest": {"sha256": "<notice-digest>"}
    },
    {
      "path": "sbom.spdx.json",
      "digest": {"sha256": "<sbom-digest>"}
    }
  ]
}
```

Manifest cần được canonicalize hoặc tuần tự hóa theo quy tắc nhất quán trước khi ký; nếu các consumer parse rồi serialize lại theo cách khác, byte representation có thể thay đổi. Một cách đơn giản là ký chính xác file manifest đã lưu và xác minh đúng bytes trước khi parse. Nếu dùng định dạng chuẩn có canonicalization, tuân theo chuẩn đó.

Consumer cần xác minh chữ ký manifest, kiểm tra từng file theo digest và từ chối file thừa hoặc thiếu theo policy. Không chỉ xác minh ba file được liệt kê rồi bỏ qua một script bổ sung nằm trong archive.

## 23. Bảo vệ metadata và manifest khỏi bị sửa

Metadata phát hành có thể chứa digest, version, source commit, workflow, signer và approval. Nếu metadata nằm trong cùng vị trí ghi được với artifact mà không có chữ ký, kẻ tấn công có thể thay cả hai để tạo một cặp khớp nhau.

Hãy:

- Ký release manifest hoặc lưu trong hệ thống có tính toàn vẹn và quyền ghi được kiểm soát.
- Phân tách quyền tạo artifact, quyền ký và quyền promotion khi phù hợp.
- Lưu audit log bất biến hoặc có kiểm soát sửa đổi cho thao tác phát hành.
- Không cho job untrusted sửa metadata hoặc bằng chứng của release job.
- Dùng digest đầy đủ và định dạng có schema rõ.
- Kiểm tra metadata từ nguồn độc lập với archive nếu archive do bên không tin cậy cung cấp.
- Bảo vệ các khóa ký manifest bằng KMS/HSM hoặc dịch vụ ký.

Nếu release manifest tự được ký, verifier cần xác minh danh tính signer và policy cho loại manifest đó. Chữ ký manifest không tự chứng minh artifact an toàn; nó giúp bảo vệ danh sách nội dung và digest được công bố.

## 24. Lưu trữ và vòng đời của chữ ký/bằng chứng

Bằng chứng cần còn truy cập được trong suốt thời gian artifact được hỗ trợ, triển khai hoặc cần kiểm toán. Nếu artifact được giữ 5 năm nhưng signature bundle, provenance hoặc SBOM bị xóa sau 30 ngày, tổ chức có thể không xác minh được nguồn gốc khi xảy ra sự cố sau này.

Chính sách retention nên xác định:

- Thời hạn lưu artifact, digest, signature, attestation, SBOM và scan report.
- Nơi lưu và quyền đọc/ghi/xóa.
- Cách backup và replication giữ nguyên tính toàn vẹn.
- Cách truy xuất bằng chứng khi registry chính không khả dụng.
- Cách xử lý khóa/certificate đã rotation hoặc bị thu hồi.
- Thời gian lưu approval và deployment audit record.
- Quy trình xóa theo retention mà vẫn đáp ứng yêu cầu kiểm toán.

Không lưu private key cùng artifact. Bằng chứng có thể chứa metadata nội bộ nhạy cảm như repository, đường dẫn builder hoặc thông tin dependency; giới hạn quyền truy cập phù hợp. Tuy nhiên, không loại bỏ claim cần thiết khiến verifier không thể đánh giá nguồn và policy.

## 25. Xử lý khi digest, chữ ký hoặc attestation không khớp

Nếu digest tải về khác digest được phê duyệt, dừng sử dụng artifact và kiểm tra nguồn tải, registry, promotion và manifest. Không cập nhật manifest để “khớp” với nội dung mới trước khi xác định nguyên nhân.

Nếu chữ ký không hợp lệ hoặc không tìm thấy signer được phép:

- Kiểm tra đúng artifact digest và đúng loại chữ ký.
- Kiểm tra trust root, issuer, identity, certificate và trạng thái thu hồi theo cơ chế.
- Xác minh bundle hoặc transparency proof nếu được yêu cầu.
- Kiểm tra signer có quyền ký loại artifact và môi trường đó không.
- Không bỏ qua lỗi bằng cách tắt verification trong release job.

Nếu attestation không khớp subject digest:

- Xác định attestation mô tả artifact nào.
- Kiểm tra có rebuild/repackage hoặc copy làm thay đổi digest không.
- Tạo lại attestation cho digest mới từ producer tin cậy nếu nội dung hợp lệ.
- Không gắn lại attestation cũ cho digest mới chỉ bằng cách sửa trường subject.

Nếu provenance hợp lệ về chữ ký nhưng claim source/builder sai policy, từ chối artifact. Nếu scan attestation quá cũ hoặc policy version không còn được chấp nhận, chạy đánh giá lại theo yêu cầu release. Mỗi loại lỗi cần được ghi nhận riêng để tránh nhầm lỗi toàn vẹn với lỗi nội dung hoặc lỗi policy.

## 26. Xử lý khi khóa ký hoặc danh tính signer bị xâm nhập

Khi private key bị lộ hoặc workload identity ký bị chiếm, chữ ký được tạo trong khoảng thời gian ảnh hưởng có thể không còn đáng tin dù kiểm tra toán học vẫn thành công. Cần thu hồi/rotation khóa hoặc identity, cập nhật trust policy và đánh giá các artifact đã ký.

Các bước chính:

1. Xác định key ID, signer identity, issuer và khoảng thời gian nghi ngờ.
2. Vô hiệu hóa hoặc thu hồi credential/identity bị ảnh hưởng.
3. Ngăn signer bị ảnh hưởng tiếp tục ký artifact mới.
4. Tìm các signature, attestation và manifest đã phát hành trong khoảng thời gian liên quan.
5. Đối chiếu artifact digest, provenance, run ID và audit log.
6. Phân loại artifact cần giữ, quarantine, rebuild hoặc ký lại.
7. Cập nhật verifier và trust store để áp dụng policy mới.
8. Kiểm tra deployment controller đã nhận thay đổi trust policy.
9. Phát hành bằng signer mới sau khi xác minh source, build và nội dung.

Không xóa lịch sử chữ ký để che sự cố. Giữ bằng chứng cần thiết cho điều tra và đánh dấu rõ trạng thái trust đã thay đổi. Với keyless identity, kiểm tra issuer, subject và workflow đã bị chiếm; chỉ rotate certificate ngắn hạn mà không sửa quyền cấp identity có thể không xử lý được nguyên nhân.

## 27. Kiểm thử verifier và policy

Verifier là điểm thực thi ranh giới tin cậy. Nếu verifier chỉ kiểm tra chữ ký tồn tại hoặc không kiểm tra subject digest, pipeline vẫn có thể chấp nhận bằng chứng sai.

Tạo test case trong môi trường an toàn để xác nhận:

- Artifact có digest đúng và signer hợp lệ được chấp nhận.
- Artifact bị thay một byte bị từ chối.
- Chữ ký hợp lệ nhưng từ signer không được phép bị từ chối.
- Attestation có subject digest khác artifact bị từ chối.
- Provenance có source repository, commit hoặc builder không được phép bị từ chối.
- Scan attestation có finding vượt ngưỡng không được chuyển thành pass.
- SBOM của digest cũ không được gắn cho artifact mới.
- Approval cho digest khác hoặc môi trường khác không được chấp nhận.
- Signer đã bị thu hồi hoặc identity không còn được tin cậy bị từ chối theo policy.
- Thiếu bằng chứng hoặc verifier không truy cập được nguồn bắt buộc được xử lý theo trạng thái unknown/fail đã định.

Test cần dùng artifact giả và identity canary, không dùng khóa hoặc credential production. Lưu verifier version, policy version và kết quả test để chứng minh enforcement hoạt động.

## 28. Checklist gắn chữ ký và bằng chứng với digest

Trước khi cho artifact đi qua release gate, hãy xác nhận:

- [ ] Đối tượng được băm được xác định rõ: file, OCI manifest/index, package hay release bundle.
- [ ] Digest dùng thuật toán được phê duyệt và lưu đầy đủ, không rút gọn.
- [ ] Digest lấy từ nguồn tin cậy hoặc được đối chiếu với manifest đã xác minh.
- [ ] Tag mutable không được dùng làm định danh duy nhất để ký, scan, phê duyệt hoặc deploy.
- [ ] Artifact signature gắn với đúng digest và signer identity được cho phép.
- [ ] Provenance attestation có subject digest khớp và claim source/builder/workflow đáp ứng policy.
- [ ] SBOM document digest được phân biệt với subject artifact digest.
- [ ] Scan report gắn với digest, scanner version, feed timestamp và policy version.
- [ ] Approval record gắn với digest, môi trường, approver và thời hạn.
- [ ] Mọi attestation được xác minh chữ ký, payload type, schema và subject trước khi đánh giá claim.
- [ ] Bằng chứng được lưu/replicate cùng artifact theo retention và quyền truy cập phù hợp.
- [ ] Promotion giữ digest hoặc tạo bằng chứng mới nếu nội dung thay đổi.
- [ ] Multi-platform image có policy rõ cho index digest và platform manifest digest.
- [ ] Release manifest nhiều file được ký và từng file được đối chiếu digest.
- [ ] Verifier từ chối digest sai, signer sai, subject sai và evidence không đủ.
- [ ] Có runbook xử lý key compromise, mismatch và bằng chứng hết hạn/không còn được tin cậy.

## 29. Nguyên tắc áp dụng

Hãy gắn mọi chữ ký và bằng chứng phát hành với digest đầy đủ của đúng đối tượng được mô tả. Artifact signature xác thực nội dung; provenance attestation mô tả nguồn và builder; SBOM/scan attestation mô tả thành phần và kết quả đánh giá; approval record xác nhận quyết định cho đúng digest và môi trường. Mỗi bằng chứng phải có subject rõ, signer phù hợp và claim được kiểm tra theo policy.

Không dùng tag mutable làm định danh, không nhầm digest tài liệu SBOM với digest artifact, và không coi chữ ký hợp lệ là bằng chứng phần mềm an toàn. Khi artifact thay đổi, tạo digest mới và đánh giá lại bằng chứng cần thiết. Consumer phải xác minh digest, chữ ký, danh tính signer, provenance, SBOM, scan, approval và trạng thái trust trước khi promotion hoặc deploy. Cách làm này giữ liên kết có thể kiểm toán từ source và build đến artifact thực tế được sử dụng.
