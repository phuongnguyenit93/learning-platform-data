# Chính sách xác minh chữ ký cùng bằng chứng nguồn gốc

## 1. Bài toán: image chạy được không có nghĩa là image đáng tin

Một Pod có thể dùng image chứa phiên bản ứng dụng đúng tên, nằm trong private registry, không có lỗ hổng nghiêm trọng trong báo cáo scan và vẫn gây rủi ro nếu image đó không xuất phát từ quy trình build đã được phê duyệt. Tên image hoặc tag **v1.2.3** là một nhãn có thể thay đổi. Nếu tài khoản CI, quyền push registry hoặc luồng release bị chiếm, kẻ tấn công có thể thay artifact mà người vận hành vẫn nhìn thấy một tên tag quen thuộc.

**Chính sách xác minh chữ ký cùng bằng chứng nguồn gốc** nhằm trả lời ít nhất bốn câu hỏi trước khi cho phép một container chạy:

1. **Byte nào được triển khai?** Artifact được định danh bằng digest của OCI image manifest/index phù hợp hay chỉ bằng tag có thể đổi?
2. **Ai xác nhận artifact?** Chữ ký số có hợp lệ với khóa công khai hoặc danh tính người ký được tin cậy không?
3. **Artifact được tạo như thế nào?** Bằng chứng nguồn gốc (**provenance**) có ràng buộc đúng digest, repository, commit, workflow và builder đã được phê duyệt không?
4. **Ai đã kiểm tra và thực thi?** Gate CI/CD và admission controller có chặn trường hợp không đủ bằng chứng hay chỉ ghi cảnh báo?

Bài thuộc chương **Kiểm soát triển khai** của module **DEVSECOPS_CONTAINER_SECURITY**. Đây là một mắt xích của bảo mật container xuyên suốt build, phân phối và chạy workload: cùng với image hardening, quét CVE, SBOM, bảo vệ registry, secret management, Linux capability, Pod Security, Kubernetes RBAC, runtime monitoring và ứng phó sự cố.

**Mục tiêu học tập:**

- Phân biệt image digest, chữ ký, attestation, SBOM và provenance.
- Thiết kế trust policy kiểm tra **đúng artifact + đúng người ký + đúng builder + đúng nguồn/commit + đúng môi trường**.
- Hiểu ký bằng khóa quản lý truyền thống và ký **keyless** dựa trên danh tính OIDC/Sigstore.
- Biết các cấu phần **OCI registry**, **Sigstore Cosign**, **Fulcio**, **Rekor**, **in-toto Statement**, **SLSA provenance** và chính sách admission liên quan.
- Thiết lập gate xác minh ở CI, trước deploy và ở admission, tránh **fail-open** và ngoại lệ không kiểm soát.
- Thực hành một lab mật mã **ngoại tuyến** có phép thử chữ ký hợp lệ, giả mạo, sửa nội dung và kiểm tra trường provenance.
- Thực hành một lab Kubernetes **dry-run** để kiểm tra digest pinning và diễn giải chính xác giới hạn của kiểm tra manifest.
- Biết quan sát sự cố, xoay vòng khóa, xử lý attestation sai và lập checklist triển khai production.

**Nguyên tắc an toàn:** Các lệnh thực hành chỉ dùng tệp/mã giả, namespace test và hệ thống được phép quản trị. Không gắn private signing key vào Pod ứng dụng, không ghi đè chính sách cluster production, không dùng cờ bỏ qua xác minh chữ ký hoặc TLS để làm một bài lab “PASS”.

## 2. Mô hình đe dọa và chuỗi cung ứng trước khi triển khai

~~~mermaid
flowchart LR
    S["Source repository / commit"] --> B["Builder / CI được kiểm soát"]
    B --> I["OCI image được định danh bằng digest"]
    B --> P["Provenance attestation có subject digest"]
    I --> R["Registry + referrers/attestations"]
    P --> R
    K["Signing identity / key / trust root"] --> SIG["Chữ ký và xác thực người ký"]
    SIG --> R
    R --> V["Verifier: digest, signature, provenance, policy"]
    V --> A["Admission / deployment gate"]
    A --> W["Kubernetes workload"]
    MON["Audit và runtime monitoring"] --> V
    MON --> W
~~~

| Đường tấn công | Nếu chỉ dựa vào tag/scanner | Yêu cầu phòng vệ |
| --- | --- | --- |
| **Tag bị thay đổi** | Image mới vẫn mang tag quen thuộc | Deploy bằng digest, verify đúng digest |
| **Registry credential bị chiếm** | Attacker push image khác vào registry | Chỉ nhận chữ ký từ identity/khóa đáng tin; namespace/repository ACL |
| **CI runner hoặc workflow bị sửa** | Image vẫn có thể được ký bởi job bị chiếm | Pin workflow/ref, branch protection, tách builder, audit provenance |
| **Private key ký bị lộ** | Artifact độc hại có thể được ký bằng khóa hợp lệ | HSM/KMS, tách nhiệm vụ, rotation/revocation, giám sát signer |
| **OIDC workflow bị giả danh** | Keyless signing cấp chứng thư cho identity không mong muốn | Kiểm issuer, subject/workflow identity và policy trust root |
| **Attestation bị thay** | Metadata nguồn gốc có thể giả commit/builder | Xác minh chữ ký attestation, subject digest và từng claim |
| **Builder đáng tin nhưng source độc hại** | Chữ ký và provenance vẫn hợp lệ | Review/branch protection, SAST, scan, security testing, policy source |
| **Admission bị bypass** | Pod tạo được ngoài đường triển khai tiêu chuẩn | Enforce đúng resource/subresource; RBAC/admission/audit/runtime drift |
| **Registry/tlog/KMS mất khả dụng** | Gate không lấy được bằng chứng | Fail-closed cho luồng bảo vệ; cache/bundle có kiểm soát và runbook |
| **Replay bằng artifact cũ hợp lệ** | Chữ ký cũ vẫn hợp lệ | Chính sách version/commit/release, hạn chấp nhận và thu hồi có kiểm soát |

**Chữ ký hợp lệ không tự chứng minh image không có malware.** Nó chứng minh một chủ thể có private key tương ứng (hoặc danh tính được nền tảng ký xác nhận) đã ký một payload xác định. Nếu người ký bị chiếm, quy trình build sai hoặc source chứa mã độc được phê duyệt nhầm, chữ ký vẫn có thể hợp lệ.

**Provenance có chữ ký cũng không tự là bằng chứng rằng lời khai của builder đúng.** Mức tin cậy tùy việc builder có được cách ly, kiểm soát workflow, giữ bí mật credential, tạo attestation từ hệ thống đáng tin hay chỉ nhận JSON tự khai do bên không tin cậy cung cấp.

## 3. Phân biệt digest, chữ ký, attestation, provenance và SBOM

### 3.1. OCI image digest

Một OCI image có thể được tham chiếu bởi:

~~~text
registry.example.test/team/payments-api:v2.4.1
registry.example.test/team/payments-api@sha256:<64-hex-characters>
~~~

- **Tag** như **v2.4.1** có thể di chuyển sang một manifest khác nếu registry không khóa tag.
- **Digest** là hash của nội dung artifact được tham chiếu, thường là **SHA-256 của image manifest hoặc image index**. Nó ràng buộc tham chiếu tới byte đã hash.
- Image index nhiều kiến trúc và manifest cho từng kiến trúc là các đối tượng **khác digest**. Phải biết chính xác subject nào được ký và subject nào admission sẽ xác minh.
- Digest không chứng minh image được build bởi ai, có an toàn hay tuân thủ quy định không. **Digest chỉ định danh nội dung**.

Một pipeline có thể resolve tag sang digest ngay sau build/push, ký digest, rồi viết digest vào GitOps/manifest. Không ký một digest nhưng triển khai một tag có thể trỏ tới digest khác.

### 3.2. Chữ ký số

Chữ ký số gắn **payload xác định** với private key. Verifier kiểm bằng public key và chính sách trust root/identity. Đối với image OCI, công cụ như **Cosign** lưu chữ ký và thông tin liên quan dưới dạng artifact gắn với subject theo cách registry và phiên bản hỗ trợ.

Một kết quả **signature valid** cần hỏi thêm:

1. Chữ ký gắn với **digest** nào? Có trùng image thực được triển khai không?
2. Public key được cấp bởi ai? Có nằm trong trust store được phê duyệt không?
3. Nếu ký keyless, **certificate identity** và **OIDC issuer** nào đã được xác minh?
4. Nếu có chứng cứ transparency log, đã xác minh inclusion/bundle và trust root chưa?
5. Artifact thuộc repository/môi trường mà identity đó có quyền release không?
6. Có rule yêu cầu số lượng/chủ thể signer độc lập hoặc điều kiện thời gian không?

Không coi việc thấy một chữ ký ở registry là đủ: registry có thể chứa **nhiều chữ ký** từ chủ thể bất kỳ.

### 3.3. Attestation

**Attestation** là một tuyên bố có cấu trúc về artifact hoặc quá trình tạo artifact, được gắn danh tính và được xác thực mật mã. Nó có thể nói về kết quả scan, SBOM, license, kiểm thử, policy review hay provenance.

Đối với hệ sinh thái in-toto, một attestation thường chứa:

- **Statement**: loại tuyên bố (**_type**), **subject** và **predicateType**.
- **subject**: tên artifact và digest được tuyên bố.
- **predicateType**: loại nội dung, ví dụ SLSA provenance.
- **predicate**: dữ liệu cụ thể như builder, build invocation, đầu vào và nguồn.
- **DSSE envelope/chữ ký**: lớp ký và xác minh payload theo mô hình công cụ hỗ trợ.

**Không đồng nhất JSON tự khai với attestation đã được xác thực.** JSON muốn đáng tin cần được ký đúng cơ chế, liên kết tới subject và được verifier kiểm tra theo trust policy.

### 3.4. Provenance

**Build provenance** mô tả **artifact được tạo như thế nào**, thay vì chỉ mô tả bên trong artifact. Trong SLSA Provenance v1, các trường quan trọng thường gồm:

| Trường | Ý nghĩa | Điều cần kiểm tra |
| --- | --- | --- |
| **_type** | Định dạng in-toto Statement | Đúng loại Statement được hỗ trợ |
| **subject[].name** | Tên artifact được mô tả | Đúng repository/đối tượng dự kiến |
| **subject[].digest.sha256** | Digest của subject | Trùng chính xác manifest/index digest đích |
| **predicateType** | Loại predicate | Đúng SLSA provenance phiên bản cho phép |
| **predicate.buildDefinition.buildType** | Loại/cách chạy build | Thuộc build process được duyệt |
| **predicate.buildDefinition.externalParameters** | Tham số build bên ngoài | Source repo, ref, commit và input được policy quan tâm |
| **predicate.buildDefinition.resolvedDependencies** | Dependency/source đã resolve theo builder | Rà nguồn và digest/commit, không tin field thiếu |
| **predicate.runDetails.builder.id** | Danh tính builder được tuyên bố | Phù hợp danh sách trusted builder |
| **predicate.runDetails.metadata** | Metadata lần build | Dùng để điều tra/audit, kiểm tra trường cần thiết |

Cấu trúc SLSA thay đổi theo **predicate version**; không dùng parser của v0.2 để khẳng định đã kiểm tra v1 mà chưa ánh xạ schema. **Commit SHA** là điểm liên kết nguồn rõ hơn tên branch **main** vì branch có thể thay đổi theo thời gian; cần kiểm tra workflow chính xác và bằng chứng release từ commit đó.

### 3.5. SBOM và scan không thay provenance

| Bằng chứng | Trả lời câu hỏi | Không tự chứng minh |
| --- | --- | --- |
| **SBOM** | Artifact chứa những package/dependency nào (theo công cụ và phạm vi)? | Ai build, source commit, nguồn gốc artifact |
| **Vulnerability scan** | Có vấn đề đã biết nào trong phạm vi scanner/database? | Không còn lỗ hổng, chữ ký hợp lệ hoặc builder tin cậy |
| **Signature** | Payload được ký bởi danh tính/khóa hợp lệ? | Nội dung an toàn hoặc provenance đúng sự thật |
| **Provenance** | Builder/source/process/inputs đã khai báo gì? | Bản build không thể bị xâm nhập hoặc source không có mã độc |
| **Policy decision** | Tập bằng chứng có đạt yêu cầu đã định nghĩa? | Hoàn toàn không có rủi ro runtime |

Một chính sách mature nên **xác minh cả chữ ký artifact và chữ ký attestation**, rồi đánh giá những claim cụ thể; có thể tích hợp SBOM/scan/quality gate như các điều kiện riêng.

## 4. Viết chính sách tin cậy trước khi chọn công cụ

### 4.1. Một trust policy đầy đủ phải trả lời những câu hỏi nào?

| Trục kiểm soát | Ví dụ điều kiện minh họa | Nếu bỏ trống |
| --- | --- | --- |
| **Scope** | Chỉ namespace **payments-prod**, container image **registry.example.test/payments/** | Policy có thể không áp tới Pod cần bảo vệ |
| **Artifact** | Chỉ image tham chiếu theo **@sha256:** và digest khớp khi verify | Tag mutable hoặc TOCTOU |
| **Signer** | Public key cấp bởi release team hoặc OIDC workflow được duyệt | Bất kỳ ai có thể ký artifact riêng |
| **Identity issuer** | Chỉ OIDC issuer cụ thể có trust chain hợp lệ | Chấp nhận danh tính không đúng nguồn |
| **Repository/workflow** | Workflow release được bảo vệ của đúng repo | Workflow thử nghiệm có thể được tin nhầm |
| **Provenance subject** | Subject name/digest trùng image được triển khai | Attestation của image A bị dùng cho image B |
| **Builder** | Builder ID thuộc trust list, có bằng chứng identity đáng tin | JSON tự khai builder ID vẫn được chấp nhận |
| **Source** | Repo, commit SHA, release tag/protected branch đúng | Build từ fork hoặc commit không duyệt |
| **Freshness/approval** | Commit thuộc release được approve, chưa bị thu hồi | Replay image cũ vẫn được phép |
| **Verification error** | Thiếu signature/attestation, sai identity, timeout → DENY theo policy | Fail-open, tạo cửa hậu khi registry lỗi |
| **Exception** | Ticket, owner, namespace/image/digest, thời hạn, audit | Allow-all tồn tại vĩnh viễn |

**Điều kiện tên repository trong provenance không thay được điều kiện danh tính người ký.** Một attacker có private key hoặc quyền ký có thể tự khai repository khác; cần builder tin cậy, identity rõ và ràng buộc với quy trình được quản lý.

### 4.2. Thang kiểm soát thực tế

1. **Cấp 0 – chưa kiểm:** Chỉ image tag, registry cho phép; gần như không có bằng chứng chuỗi cung ứng.
2. **Cấp 1 – định danh nội dung:** Pin **@sha256:**; biết chính xác artifact, nhưng chưa biết người tạo.
3. **Cấp 2 – signature verification:** Bắt buộc chữ ký hợp lệ từ trusted key/identity gắn đúng digest.
4. **Cấp 3 – provenance verification:** Yêu cầu attestation được xác minh chữ ký, subject digest và source/builder/workflow đạt policy.
5. **Cấp 4 – kiểm soát đa chiều:** Thêm release approval, SBOM/scan, kiểm thử, policy-as-code, admission enforce, audit và runtime drift detection.

Đây là **mô hình học tập**, không phải bộ cấp độ SLSA chính thức. Một pipeline tự xưng đạt mức cao vẫn cần được đánh giá theo các yêu cầu và trust boundaries thực tế của đặc tả liên quan.

### 4.3. Ví dụ hợp đồng triển khai

~~~text
Application: payments-api
Environment: payments-prod
Image repository: registry.example.test/payments/api
Image reference: digest-only (@sha256:...)
Signature trust: release signing key v3 hoặc keyless identity chuẩn
OIDC issuer allowed: https://token.actions.githubusercontent.com
Workflow identity: release.yml tại repository chính thức (được kiểm commit/ref)
Provenance type: SLSA Provenance v1
Subject: image manifest/index digest đúng với Deployment
Builder: builder ID thuộc danh sách approved
Source: commit SHA đã được bảo vệ và phê duyệt
Attestation: chữ ký đã verify trước khi kiểm các claim
Missing/invalid evidence: DENY + alert
Break-glass: có owner/ticket/digest/expiresAt, audit và review
Recheck: mỗi lần đổi image / tạo Pod / thay policy / incident
~~~

Các tên ở đây chỉ minh họa. Production phải quy định **giá trị cụ thể** cho trusted identity, builder ID, workflow, branch/ref, commit và trust root; không dùng wildcard **mọi GitHub Actions** hoặc **mọi keyless signer**.

## 5. Ký bằng khóa và ký keyless: hai mô hình tin cậy

### 5.1. Ký bằng khóa (key-managed signing)

- Private key dùng để ký; public key/CA tương ứng dùng để verify.
- Tổ chức cấp và phân phối public key qua kênh **đáng tin** (GitOps có review, trust store, KMS, admission config).
- Private key nên được bảo vệ bằng KMS/HSM, quyền chặt, tách người tạo artifact khỏi người phê duyệt release khi cần.
- Không lưu private key trong Dockerfile, container image, ConfigMap, repository công khai, CI logs hay secret được mọi workload đọc.
- Quản lý rotation, thu hồi, danh sách key ID, hạn chấp nhận artifact đã ký bằng khóa cũ và kế hoạch khôi phục KMS.

Nếu attacker có quyền **thay cả private signing key lẫn public verification key trong policy**, signature check mất ý nghĩa. Trust store của verifier phải tách khỏi miền quyền của pipeline build không tin cậy.

### 5.2. Keyless signing với Sigstore

Một số luồng Sigstore sử dụng danh tính OIDC của workflow/người ký, certificate ngắn hạn từ **Fulcio** và transparency log **Rekor** để giúp ràng buộc chữ ký với identity tại thời điểm ký. Trust root của hệ thống gồm các thành phần/khóa hoặc bundle được verifier hỗ trợ; phải cập nhật theo hướng dẫn và phiên bản Sigstore.

**Các phần cần xác minh tách biệt:**

1. Chữ ký đúng payload/digest.
2. Certificate chain tới Fulcio hoặc CA/trust root được duyệt.
3. **OIDC issuer** đúng, không chỉ nhìn email hoặc tên hiển thị.
4. **Certificate identity** đúng repo/workflow/ref hoặc danh tính ký đã được phê duyệt.
5. Chứng cứ transparency log, time of signing và trust root phù hợp quy trình/phiên bản.
6. Subject digest/attestation claims đúng policy riêng của ứng dụng.

**Rekor inclusion không chứng minh image lành tính.** Nó giúp minh bạch/kiểm toán sự kiện ký và một số bằng chứng thời gian, không tự xác nhận commit được review hay builder không bị chiếm. Tương tự, certificate ngắn hạn hết hạn sau lúc ký không tự làm mọi artifact được ký trong thời gian hiệu lực trở nên không hợp lệ; cần áp quy tắc xác minh/bundle/thời điểm ký của verifier đang dùng.

### 5.3. So sánh theo điều hành

| Khía cạnh | Key-managed | Keyless |
| --- | --- | --- |
| Danh tính signer | Public key/khoá được tổ chức phát hành | OIDC issuer + certificate identity + trust root |
| Rủi ro nổi bật | Private key bị lộ hoặc dùng sai | Workflow/OIDC claim và môi trường ký bị chiếm |
| Vòng đời | Rotation/revocation khóa do tổ chức quản trị | Certificate ngắn hạn và trust root/log verification |
| Policy cần | Allowed keys, key IDs, môi trường được ký | Allowed issuer, identity, workflow/ref, trust root |
| Khả năng offline | Tùy artifact/bundle và trust setup | Cần bundle/chứng cứ phù hợp để verify theo phiên bản |
| Điểm chung | Bắt buộc match digest và đúng provenance claims | Bắt buộc match digest và đúng provenance claims |

**Không kết luận “keyless = không cần quản trị khóa”.** Verifier vẫn phải tin vào CA/trust root/attestation/log cùng cấu hình OIDC policies. Keyless giảm gánh quản lý private key dài hạn của người ký trong những workflow phù hợp, không loại bỏ trust governance.

## 6. OCI signatures, subject digest và registry

### 6.1. Artifact nào đang được ký?

OCI có thể chứa image manifest/index và những artifact liên quan như signatures, SBOM, attestations. Registry có thể hỗ trợ **OCI referrers** hoặc cơ chế lưu tương thích của công cụ ký.

Các đối tượng khác nhau có digest khác nhau:

~~~text
registry.example.test/team/app@sha256:IMAGE_MANIFEST_DIGEST
registry.example.test/team/app@sha256:IMAGE_INDEX_DIGEST
signature/attestation attached to specific SUBJECT
SBOM describing identified artifact
~~~

**IMAGE_MANIFEST_DIGEST** và **IMAGE_INDEX_DIGEST** là placeholder, không phải digest thật. Nếu multi-platform image được release dưới image index, policy cần biết nó verify ở cấp index, manifest theo platform, hay cả hai tùy công cụ và cách kubelet pull. Đừng kiểm tra digest A ở CI rồi mặc nhiên cho Pod dùng digest B.

### 6.2. Khác biệt giữa tag/digest và thực thi Pod

Một Deployment khai báo image bằng tag có thể resolve tag sang digest tại một thời điểm. Nếu tag bị thay, lần pull sau có thể lấy nội dung khác theo imagePullPolicy/cache. Vì vậy:

- Build/push image và nhận **digest thật** từ registry.
- Ký digest chính xác và phát hành provenance cho subject đó.
- Ghi **@sha256:** trong GitOps/Deployment hoặc bật tính năng mutate/pin digest của admission có xác minh.
- Xác minh PodSpec đã được chấp nhận **và** imageID/digest chạy trên node sau rollout.
- Chú ý Pod mới tạo qua controller, init/ephemeral containers và mutation từ webhook khác.

**Digest pinning giảm nguy cơ thay tag**, nhưng chưa kiểm danh tính; vẫn cần crypto verify và trust policy.

### 6.3. Khi mirror/copy image sang registry khác

Copy hoặc re-tag image có thể thay cách tham chiếu, registry và/hoặc manifest digest tùy công cụ và định dạng, nhất là nếu có chuyển đổi media type hoặc image index. Phải xác minh:

- Digest ở đích có giữ nguyên hay không;
- Signature/attestation/referrers có được copy và còn liên kết đúng subject hay không;
- Verifier có đang tìm chứng cứ ở registry gốc hay mirror;
- Identity/scope policy có cho phép repository đích không;
- Quyền và TLS registry mirror có đúng không.

Không tự cho rằng “cùng layer” nghĩa là cùng manifest digest hoặc chữ ký cũ vẫn xác minh được sau biến đổi artifact.

## 7. SLSA/in-toto provenance: kiểm gì ngoài chữ ký?

### 7.1. Statement và predicate

Một **in-toto Statement v1** điển hình minh họa dữ liệu:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.test/payments/api",
      "digest": {
        "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://builder.example.test/build/v1",
      "externalParameters": {
        "source": {
          "uri": "https://github.com/example/payments",
          "revision": "1111111111111111111111111111111111111111"
        }
      },
      "internalParameters": {},
      "resolvedDependencies": []
    },
    "runDetails": {
      "builder": {
        "id": "https://builder.example.test/trusted"
      },
      "metadata": {
        "invocationId": "release-123"
      }
    }
  }
}
~~~

**Cảnh báo:** Đây là **JSON minh họa**, không phải attestation đã ký; digest **aaaaaaaa...**, builder/repo và commit **111111...** là dữ liệu giả. Các trường bên trong **externalParameters** và **resolvedDependencies** phụ thuộc **buildType** của hệ thống tạo provenance. Một verifier không được giả định rằng mọi builder đều dùng cùng đường JSON **externalParameters.source.revision** như ví dụ.

### 7.2. Trình tự xác minh chuẩn

~~~mermaid
flowchart TD
    START["Pod/Deployment request"] --> D["Resolve & pin image digest"]
    D --> S["Fetch chữ ký và signed provenance"]
    S --> X{"Crypto + trust root + identity PASS?"}
    X -- "No" --> DENY["DENY, audit & alert"]
    X -- "Yes" --> M{"subject digest = image digest?"}
    M -- "No" --> DENY
    M -- "Yes" --> B{"builder/buildType thuộc approved list?"}
    B -- "No" --> DENY
    B -- "Yes" --> C{"repo + commit/ref + workflow đạt policy?"}
    C -- "No" --> DENY
    C -- "Yes" --> EXTRA["Security tests, SBOM/scan, release approval"]
    EXTRA --> PASS{"Mọi gate PASS?"}
    PASS -- "No" --> DENY
    PASS -- "Yes" --> ALLOW["ALLOW + ghi decision evidence"]
~~~

**Luôn kiểm tra mật mã trước khi tin các trường JSON.** Một chính sách chỉ parse metadata rồi so **builder.id** có thể bị qua mặt bởi bất kỳ ai tự tạo JSON khai builder ID đó.

### 7.3. Không đánh đồng build invocation và source code

Một provenance có thể cho thấy workflow đã dùng source repository/commit X, nhưng:

- Build script có thể tải dependency mới từ Internet mà không pin digest;
- Runner có thể bị chiếm, dùng cache độc hại hoặc có quyền truy cập secret rộng;
- External parameters có thể do người gọi tùy ý điều khiển;
- Builder có thể khai sai hoặc ghi thiếu một số input;
- Source commit X có thể chứa mã độc được merge nhầm.

Để nâng độ tin cậy, cần trusted builder có cách tạo provenance chống sửa bởi untrusted build steps, pin dependencies/build environment, bảo vệ workflow/branch và kiểm soát kết quả scan/test. Một chứng thư keyless của **workflow repo** không đủ thay cho những kiểm soát đó.

### 7.4. Tránh so nhầm kiểu dữ liệu

- Digest của tệp **tarball** không phải digest của OCI image manifest.
- Git **commit SHA** không phải digest của image và thường không nằm cùng namespace thuật toán.
- **predicateType** không phải **buildType**: một cái chỉ kiểu claim, cái kia mô tả quy trình build.
- **subject.name** là thông tin tên có thể quan trọng, nhưng kiểm mật mã phải ràng buộc cả digest và trust root.
- Một attestation có nhiều subject không được dùng để suy rằng mọi subject đều được cho phép, nếu policy chỉ cần một subject cụ thể.
- Công cụ có thể render attestation thành **envelope**, **decoded payload** hay JSON khác nhau; luôn biết trường nào đã được verifier xác minh.

## 8. Ký và xác minh OCI image bằng Cosign trong pipeline

### 8.1. Điều kiện

Ví dụ lệnh dưới đây là **quy trình tham khảo** cho môi trường CI/registry thử nghiệm đã có quyền thích hợp:

- Cosign phiên bản được pin và chính sách trust root tương thích.
- Image đã được build/push lên registry được phép, có digest thật.
- Pipeline và tài khoản ký có quyền push signature/referrer vào repository tương ứng.
- Verifier có quyền đọc registry, chữ ký, attestation và public key/trust root đáng tin.
- Private key hoặc identity ký được cấp bởi quy trình riêng, không cấp cho mọi job build.
- Thao tác đăng ký/mã hóa registry dùng TLS tin cậy, không tắt kiểm tra TLS.

**Không dùng địa chỉ registry, digest giả hoặc public key tải qua nguồn không tin cậy làm chứng cứ production.**

### 8.2. Ví dụ ký bằng public/private key tách biệt

~~~bash
# Ví dụ cho môi trường test: thay bằng digest thật được registry trả về.
IMAGE='registry.example.test/payments/api@sha256:REPLACE_WITH_REAL_DIGEST'

# Ký khi CI đã có PRIVATE KEY hợp lệ được quản lý bởi KMS/HSM/secret manager.
# Đường ./secrets/release.key là ví dụ logic, không phải key được cung cấp trong bài.
cosign sign --key ./secrets/release.key "$IMAGE"

# Verifier độc lập chỉ cần TRUSTED PUBLIC KEY.
cosign verify --key ./trust/release.pub "$IMAGE"
~~~

**Đây là snippet cần cấu hình thật, không chạy với placeholder.** Khi dùng Cosign, lệnh và định dạng storage có thể khác giữa phiên bản major; pin phiên bản, tra trợ giúp chính thức và kiểm tra registry hỗ trợ trước khi triển khai.

Kết quả **cosign verify** hợp lệ chỉ chứng minh chữ ký thỏa key/identity options đã truyền. Nếu policy không kiểm **repository scope, provenance builder/source, release approval**, một artifact khác do cùng key ký vẫn có thể được phép.

### 8.3. Ví dụ verify keyless với identity ràng buộc chặt

~~~bash
IMAGE='registry.example.test/payments/api@sha256:REPLACE_WITH_REAL_DIGEST'

cosign verify \
  --certificate-identity='https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com' \
  "$IMAGE"
~~~

**ORG/REPO** là placeholder; identity thực tế do chứng thư của cơ chế ký sinh ra phải khớp chính xác hoặc theo một biểu thức có giới hạn được duyệt. **Không** thay bằng một regex quá rộng như “bất kỳ repo nào trên GitHub”. Nếu thực tế release bằng tag, định dạng identity có thể khác branch. Phải đối chiếu signature/certificate identity với workflow release thực tế và chính sách protected branch/tag.

Một policy keyless tốt cũng cần xác minh trust root/Sigstore bundle/transparency log theo phiên bản công cụ. **Không dùng cờ bỏ qua tlog hoặc TLS chỉ để có kết quả PASS.**

### 8.4. Xác minh provenance attestation

Với một provenance attestation được pipeline trusted builder tạo và ký, lệnh kiểm tra tham khảo:

~~~bash
IMAGE='registry.example.test/payments/api@sha256:REPLACE_WITH_REAL_DIGEST'

cosign verify-attestation \
  --key ./trust/provenance-signer.pub \
  --type slsaprovenance \
  "$IMAGE"
~~~

Tùy phiên bản Cosign/attestation, giá trị **--type**, cách hiển thị payload và cơ chế xác minh keyless có thể khác. Pin phiên bản và xem cú pháp thực tế. **Lệnh chỉ xác minh cryptographic envelope/loại attestation theo khả năng công cụ; policy còn phải parse và kiểm builder, buildType, source repo/commit, subject digest và release approval**. Nếu signer của attestation khác signer của image, có thể cần hai trusted identities và hai bước verify.

Trước khi cho phép deploy:

1. Chạy verify chữ ký image, kiểm digest.
2. Chạy verify chữ ký/bundle attestation.
3. Kiểm **subject** của decoded Statement khớp image digest.
4. Kiểm **predicateType** và schema version.
5. Kiểm **builder.id** được duyệt và builder claim là do nguồn trusted phát hành.
6. Kiểm source repository, commit, workflow/ref theo buildType/producer tương ứng.
7. Kiểm test/scan/SBOM và release approval theo policy.
8. Ghi **image digest + decision + trust policy version + attestation digest/bundle ID** vào log audit.

**Không parse output JSON rồi bỏ qua exit status của lệnh xác minh.** Một attacker có thể cung cấp nội dung JSON hoàn hảo nhưng chưa được signer tin cậy ký.

## 9. Lab A — Mật mã và provenance ngoại tuyến, không cần registry

Lab này dùng **OpenSSL + jq + sha256sum** trên Linux/WSL hoặc môi trường Unix test. Mục tiêu là hiểu mối liên hệ giữa content hash, signature, trust key và các claim provenance, không yêu cầu push/pull container image.

**Ranh giới mô phỏng:** Tệp **artifact.txt** đại diện cho một nội dung giả. SHA-256 của nó **không** phải digest OCI image manifest. Bước ký JSON bằng OpenSSL trực tiếp **không phải định dạng Cosign/DSSE đầy đủ** và không tạo một SLSA attestation đáng tin theo chuẩn production. Lab chỉ minh họa các kiểm tra mật mã và semantics của policy một cách an toàn.

### 9.1. Chuẩn bị thư mục tách biệt và artifact giả

Chạy các lệnh trong **cùng một shell**. Dùng một thư mục tạm riêng mà bạn được quyền ghi, không dùng repository hay file secret production:

~~~bash
set -eu

LAB="$(mktemp -d)"
chmod 700 "$LAB"
cd "$LAB"

printf '%s\n' 'FAKE_CONTAINER_ARTIFACT_LAB_005' > artifact.txt

DIGEST="$(sha256sum artifact.txt | awk '{print $1}')"
printf 'Demo SHA256: %s\n' "$DIGEST"

# Chỉ xác minh digest có đúng 64 ký tự hex.
printf '%s\n' "$DIGEST" | grep -Eq '^[0-9a-f]{64}$'
~~~

**Kỳ vọng:** Có SHA-256 64 ký tự hex và chỉ dữ liệu giả trong thư mục lab. Không đưa credentials hoặc file thật của ứng dụng vào bài thử.

### 9.2. Tạo khóa signing tạm chỉ cho lab

~~~bash
umask 077

openssl genpkey \
  -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out lab-private.pem

openssl pkey \
  -in lab-private.pem \
  -pubout \
  -out lab-public.pem

# Chỉ kiểm tra metadata và public key.
ls -l lab-private.pem lab-public.pem
openssl pkey -pubin -in lab-public.pem -noout
~~~

**Kỳ vọng:** File private key có quyền hạn chế bởi **umask 077**; public key được lấy từ private key và không chứa bí mật. Khóa này **không có giá trị như một trust root production**. Không đưa private key vào Git, registry, CI log hoặc Pod. Không dùng khóa lab ký image đang chạy trong tổ chức.

### 9.3. Tạo Statement minh họa một mốc build

Sử dụng jq để tránh lỗi escape JSON và đưa subject digest chính xác vào statement:

~~~bash
EXPECTED_SOURCE='https://github.com/example/payments'
EXPECTED_COMMIT='1111111111111111111111111111111111111111'
EXPECTED_BUILDER='https://builder.example.test/trusted'

jq -n \
  --arg sha "$DIGEST" \
  --arg repo "$EXPECTED_SOURCE" \
  --arg commit "$EXPECTED_COMMIT" \
  --arg builder "$EXPECTED_BUILDER" \
  '{
    "_type": "https://in-toto.io/Statement/v1",
    subject: [{
      name: "registry.example.test/payments/api",
      digest: { sha256: $sha }
    }],
    predicateType: "https://slsa.dev/provenance/v1",
    predicate: {
      buildDefinition: {
        buildType: "https://builder.example.test/build/v1",
        externalParameters: {
          source: { uri: $repo, revision: $commit }
        },
        internalParameters: {},
        resolvedDependencies: []
      },
      runDetails: {
        builder: { id: $builder },
        metadata: { invocationId: "lab-invocation-005" }
      }
    }
  }' > statement.json

jq -e '._type == "https://in-toto.io/Statement/v1"' statement.json
~~~

**Kỳ vọng:** Statement có subject digest đúng, builder và source/commit giả theo yêu cầu lab. Các trường đó do chính người chạy lab tự cung cấp, **không chứng minh builder trusted thật**. Trong production, provenance cần được phát hành từ builder được tin cậy với những quy tắc bảo vệ chống sửa bởi build step không tin cậy.

### 9.4. Ký Statement và xác minh chữ ký

~~~bash
openssl dgst -sha256 \
  -sign lab-private.pem \
  -out statement.sig \
  statement.json

openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature statement.sig \
  statement.json
~~~

**Kỳ vọng:** **Verified OK**. Điều này chứng minh bản Statement hiện tại khớp chữ ký được tạo bằng private key tương ứng với **lab-public.pem**.

**Điểm quan trọng:** Nếu verifier tải public key từ cùng vị trí không tin cậy với Statement và không biết ai có quyền thay nó, attacker có thể thay cả khóa và chữ ký. Production phải phân phối trusted public key/trust root từ kênh độc lập, có review và audit.

### 9.5. Kiểm tra claims của Statement sau khi verify crypto

Giả sử ký đã PASS, áp yêu cầu **subject digest + builder + source repo/commit**:

~~~bash
jq -e \
  --arg expectedDigest "$DIGEST" \
  --arg expectedRepo "$EXPECTED_SOURCE" \
  --arg expectedCommit "$EXPECTED_COMMIT" \
  --arg expectedBuilder "$EXPECTED_BUILDER" \
  '
    ._type == "https://in-toto.io/Statement/v1"
    and .predicateType == "https://slsa.dev/provenance/v1"
    and (
      [.subject[]?
        | select(
            .name == "registry.example.test/payments/api"
            and .digest.sha256 == $expectedDigest
          )
      ] | length == 1
    )
    and .predicate.runDetails.builder.id == $expectedBuilder
    and .predicate.buildDefinition.externalParameters.source.uri == $expectedRepo
    and .predicate.buildDefinition.externalParameters.source.revision == $expectedCommit
  ' statement.json
~~~

**Kỳ vọng:** **true**, exit code 0. Đây là cách diễn đạt chính sách dành riêng cho **schema/buildType của lab**. Với SLSA provenance thật, cần parse theo buildType cụ thể và xác minh trust của builder đã phát hành dữ liệu, không ghép trường một cách tùy tiện.

### 9.6. Negative test 1 — Sửa nội dung nhưng giữ chữ ký cũ

~~~bash
jq '.predicate.runDetails.builder.id = "https://attacker.example.test/builder"' \
  statement.json > tampered-statement.json

if openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature statement.sig \
  tampered-statement.json; then
  echo "FAIL: tampered statement unexpectedly verified"
  exit 1
else
  echo "PASS: cryptographic integrity violation detected"
fi
~~~

**Kỳ vọng:** Verify chữ ký bị lỗi, script in **PASS: cryptographic integrity violation detected**. Không cần khai thác cluster hay gọi endpoint ngoài.

### 9.7. Negative test 2 — Chữ ký hợp lệ nhưng release không được phép

Provenance gốc vẫn có chữ ký hợp lệ; đổi **yêu cầu policy** sang một commit khác để chứng minh **signature valid ≠ release approved**:

~~~bash
REQUIRED_RELEASE_COMMIT='2222222222222222222222222222222222222222'

# Chữ ký trên statement gốc vẫn hợp lệ.
openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature statement.sig \
  statement.json

# Policy cho release này yêu cầu commit khác -> phải DENY.
if jq -e \
  --arg commit "$REQUIRED_RELEASE_COMMIT" \
  '.predicate.buildDefinition.externalParameters.source.revision == $commit' \
  statement.json > /dev/null; then
  echo "FAIL: unapproved commit passed release policy"
  exit 1
else
  echo "PASS: valid signature rejected by source/commit policy"
fi
~~~

**Kỳ vọng:** OpenSSL **Verified OK** nhưng policy commit từ chối. Đây là sự khác biệt quan trọng giữa **xác minh mật mã** và **quyết định cho phép triển khai**.

### 9.8. Negative test 3 — Đúng trường JSON nhưng dùng khóa không tin cậy

Tạo một cặp khóa **attacker** ngay trong thư mục lab và dùng nó ký Statement. Không cần network:

~~~bash
openssl genpkey \
  -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out untrusted-private.pem

openssl pkey \
  -in untrusted-private.pem \
  -pubout \
  -out untrusted-public.pem

openssl dgst -sha256 \
  -sign untrusted-private.pem \
  -out untrusted.sig \
  statement.json

# Signature mới không được pass với public key được trust.
if openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature untrusted.sig \
  statement.json; then
  echo "FAIL: untrusted signer unexpectedly accepted"
  exit 1
else
  echo "PASS: untrusted signing key rejected"
fi
~~~

**Kỳ vọng:** Verify bằng **lab-public.pem** thất bại. Nếu verifier dùng **untrusted-public.pem** thì chữ ký mới sẽ hợp lệ về toán học, nhưng đó **không** có nghĩa khóa attacker nằm trong danh sách trusted signers. **Kết quả toán học và quyết định trust policy là hai bước khác nhau**.

### 9.9. Positive test khôi phục và cleanup

~~~bash
# Kiểm tra lại dữ liệu gốc chưa bị sửa.
sha256sum -c <(printf '%s  %s\n' "$DIGEST" artifact.txt)

# Chữ ký gốc vẫn hợp lệ với key hợp lệ.
openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature statement.sig \
  statement.json

# Khi đã ghi kết quả, chỉ xóa thư mục lab do bạn tạo,
# sau khi kiểm tra giá trị và contents để tránh xóa nhầm.
printf 'Lab directory: %s\n' "$LAB"
~~~

**Không thực hiện lệnh xóa recursively một path lấy từ biến chưa xác nhận.** Sau khi kiểm tra và không cần giữ bằng chứng, người học có thể dọn thư mục lab bằng công cụ file manager/shell theo policy máy mình.

### 9.10. Bảng nghiệm thu Lab A

| Kiểm thử | Kết quả kỳ vọng | Ý nghĩa |
| --- | --- | --- |
| SHA-256 artifact giả | 64 ký tự hex | Có định danh nội dung mẫu |
| Chữ ký gốc + key tin cậy trong lab | PASS | Integrity của Statement và key match |
| Builder/source/digest/commit đúng | PASS | Claim policy thỏa theo cấu trúc giả |
| Statement bị sửa nhưng signature cũ | FAIL | Nội dung bị tamper |
| Commit policy khác dù signature đúng | FAIL | Release không thỏa policy |
| Signature từ key khác | FAIL | Signer không được tin |
| Một JSON tự khai không có signature | FAIL theo thiết kế production | Không thể suy ra builder tin cậy |

**Lab A không chứng minh Cosign, DSSE, Rekor hoặc SLSA trusted builder đã được triển khai**. Nó cố ý tách bước mật mã, bước tin cậy người ký và bước kiểm nội dung claim để người học không nhầm lẫn.

## 10. Lab B — Kubernetes: manifest pin digest và admission dry-run

### 10.1. Mục tiêu và giới hạn

Lab này minh họa **kỷ luật khai báo image theo digest**, kiểm tra toàn bộ container trong một Pod và cách đánh giá admission nếu cluster đã được platform team cấu hình policy chữ ký/provenance. Lab **không** tự cài admission controller, không sửa resource cluster-scope, không chạy một image digest giả.

**Điều kiện:**

- Máy lab có **kubectl** và **jq**, quyền đọc API discovery của cluster test khi dùng dry-run.
- Nếu muốn kiểm tra server-side admission thật, Kubernetes cluster test đã được platform team cài và cấu hình Kyverno/Sigstore Policy Controller hoặc cơ chế tương đương.
- Có namespace **signature-lab-005** thuộc riêng người học khi muốn dùng server-side dry-run; tạo namespace này trên test cluster là tùy chọn.
- Các image refs trong manifest dưới đây là **giả**. Không tạo Pod thật bằng chúng; chỉ dùng **client dry-run** hoặc **server dry-run** khi đánh giá policy.
- Nếu chưa có admission verifier, **không** được kết luận cryptographic policy PASS khi client-side syntax check PASS.

### 10.2. Ví dụ Pod có image digest được pin

Lưu dưới tên **pod-pinned-005.yaml** ở thư mục lab của bạn:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: test-pinned-image
  namespace: signature-lab-005
  labels:
    app: supplychain-test
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.test/training/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

Chuỗi **aaaaaaaa...** dài 64 ký tự hex, chỉ **đúng cú pháp** của digest trong ví dụ, **không trỏ tới một image thật**. Một signature/provenance verifier chuẩn phải từ chối nếu không có artifact/bằng chứng tin cậy tương ứng. Không tạo Pod chạy thật từ manifest này.

### 10.3. Ví dụ Pod dùng tag mutable để làm negative test

Lưu thành **pod-tagged-005.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: test-tag-only
  namespace: signature-lab-005
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.test/training/app:v1
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Tag **v1** có thể bị thay đổi sang manifest khác. Một chính sách bắt buộc deploy bằng digest sẽ từ chối manifest này (trừ khi admission controller có cơ chế resolve/pin và verify cụ thể trước khi cho qua).

### 10.4. Kiểm tra cú pháp pin digest cho tất cả container

Lệnh dưới dùng **kubectl client dry-run** để chuyển manifest sang JSON và dùng **jq** để kiểm toàn bộ **containers/initContainers/ephemeralContainers** có khai báo image:

~~~bash
kubectl create --dry-run=client -f pod-pinned-005.yaml -o json \
  | jq -e '
      ([.spec.containers[]?.image]
       + [.spec.initContainers[]?.image]
       + [.spec.ephemeralContainers[]?.image]) as $images
      | ($images | length > 0)
        and ($images | all(.[]; test("@sha256:[0-9a-f]{64}$")))
    '
~~~

**Kỳ vọng:** **true**, exit status 0, vì chuỗi image có digest theo đúng cú pháp. **Đây chỉ là linter chuỗi**, không truy cập registry, không verify signature, provenance, source hoặc builder.

Lệnh negative test tương tự:

~~~bash
if kubectl create --dry-run=client -f pod-tagged-005.yaml -o json \
  | jq -e '
      ([.spec.containers[]?.image]
       + [.spec.initContainers[]?.image]
       + [.spec.ephemeralContainers[]?.image]) as $images
      | ($images | length > 0)
        and ($images | all(.[]; test("@sha256:[0-9a-f]{64}$")))
    ' > /dev/null; then
  echo "FAIL: mutable tag was accepted by digest-only linter"
  exit 1
else
  echo "PASS: mutable tag rejected by digest-only linter"
fi
~~~

**Kỳ vọng:** **PASS: mutable tag rejected by digest-only linter**. Khi dùng trong CI thực, bật **pipefail** hoặc dùng tool/parser có fail semantics rõ ràng để tránh lỗi của **kubectl** bị che bởi status của **jq**. Trên Bash nên đặt **set -o pipefail** trước cả hai phép thử, và tách lỗi YAML không parse được khỏi lỗi policy không hợp lệ.

### 10.5. Kiểm tra server-side admission chỉ khi policy đã tồn tại

Nếu platform team đã cài admission signer/provenance verification, có thể tạo **namespace test riêng** theo quyền được duyệt:

~~~bash
# CHỈ trong cluster test, sau khi xác nhận namespace chưa thuộc người khác.
kubectl create namespace signature-lab-005
~~~

Sau đó chạy **dry-run=server**, không tạo Pod:

~~~bash
kubectl apply --dry-run=server -f pod-pinned-005.yaml

kubectl apply --dry-run=server -f pod-tagged-005.yaml
~~~

**Cách diễn giải kết quả:**

| Manifest | Kiểm tra cần | Điều cần ghi rõ |
| --- | --- | --- |
| **pod-pinned-005.yaml** digest giả | Verifier phải DENY nếu policy yêu cầu chữ ký + provenance tin cậy và artifact không tồn tại | Nếu PASS, có thể chưa có policy, scope không khớp hoặc dry-run không kích hoạt enforcement mong muốn |
| **pod-tagged-005.yaml** tag | Digest-only policy nên DENY, trừ khi admission được cấu hình pin tag thành digest rồi verify | Không suy rằng lỗi image pull là bằng chứng admission |
| Manifest image digest thật + bằng chứng được tin | Có thể ALLOW nếu mọi điều kiện cryptographic và provenance đạt | Cần kiểm exit status, audit và policy version |
| Manifest signed nhưng source/builder sai | Phải DENY khi provenance rules yêu cầu builder/source cụ thể | Không đủ chỉ kiểm chữ ký |

**Không phải mọi admission webhook hỗ trợ dry-run như production request**, do khai báo sideEffects/logic/mutation. Nếu server dry-run bị từ chối vì webhook không hỗ trợ hoặc hoạt động khác đường triển khai thật, đó là **điều kiện kỹ thuật cần điều tra**, không được diễn giải ngay là chữ ký không hợp lệ hay policy PASS.

Sau khi thử:

~~~bash
# Chỉ khi namespace do lab tạo và không chứa tài nguyên của người khác:
kubectl delete namespace signature-lab-005
~~~

### 10.6. Muốn kiểm chứng chữ ký thật trong lab Kubernetes?

Cần chuẩn bị artifact **thật** trong registry thử nghiệm:

1. Build image tối thiểu từ nguồn được phép và push tới registry test có TLS.
2. Lấy đúng digest của OCI manifest/index từ registry, không tự điền 64 ký tự.
3. Ký image bằng trust key/identity test, phát hành attestation có subject digest tương ứng từ builder test.
4. Cấu hình admission policy chỉ áp cho namespace và registry test, **không** sửa cả cluster production.
5. Tạo các biến thể thử nghiệm: **unsigned**, **signed by untrusted key**, **signed but wrong provenance builder/commit**, **fully authorized**.
6. Thử admission ở cluster test; ghi decision logs, trust policy version và nguyên nhân DENY.
7. Chỉ sau khi policy có positive/negative tests đúng, cân nhắc mở rộng sang staging/production.

Đây là **bài mở rộng có điều kiện**, không mặc định có registry/KMS/Sigstore infrastructure. Không nên tạo self-signed key rồi tự thêm key vào trust store production chỉ để bài tập đạt kết quả.

## 11. Thiết kế admission policy xác minh signature và provenance

### 11.1. Các cơ chế triển khai thường gặp

- **Kyverno verifyImages:** Có khả năng kiểm tra chữ ký/image attestations theo cách và schema của phiên bản Kyverno được cài; dùng rule match/exclude, attestors và điều kiện attestation để enforce.
- **Sigstore Policy Controller:** Có thể cấu hình policy dựa trên signature/attestation theo trust roots và image scope; cần kiểm tra API và bundle behavior của phiên bản.
- **Gatekeeper/OPA kết hợp external verification:** Gatekeeper/Rego/CEL tự nó không mặc nhiên đọc referrers và verify crypto; cần adapter/external data/verification step đáng tin rồi mới kiểm tra claims.
- **Kubernetes ValidatingAdmissionPolicy (CEL):** Có thể kiểm manifest fields như image digest pinning; **không tự có khả năng mạng hoặc thư viện để cryptographically verify OCI signature/provenance**.
- **Cloud binary authorization:** Tùy provider hỗ trợ allowlist signer/attestation và admission enforcement; xem xét service account, region, key policy và workload scopes.

**Chọn công cụ theo năng lực đã được kiểm chứng**, không chọn chỉ vì công cụ “hỗ trợ admission”. Khả năng verify provenance, multi-platform OCI index, fail-closed, transparency bundle, private registry credentials và mutation timing khác nhau theo công cụ/phiên bản.

### 11.2. Policy-as-code dưới dạng đặc tả kiểm soát

Ví dụ sau là **pseudocode**, cố ý không phải manifest Kyverno/Gatekeeper có thể áp trực tiếp:

~~~yaml
# PSEUDOCODE CHÍNH SÁCH; KHÔNG kubectl apply.
policy:
  id: payments-release-provenance
  scope:
    namespaces: [payments-prod]
    repositories: [registry.example.test/payments/*]
  artifact:
    requireDigestPin: true
    requireManifestDigestMatch: true
  signature:
    required: true
    allowedKeyIds: [release-key-v3]
    allowedOIDCIssuers:
      - https://token.actions.githubusercontent.com
    allowedWorkflowIdentities:
      - https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main
  attestation:
    required: true
    predicateType: https://slsa.dev/provenance/v1
    requireSignedPayload: true
    requireSubjectDigestMatch: true
    allowedBuilderIds:
      - https://builder.example.test/trusted
    requireApprovedRepoAndCommit: true
  release:
    requireApproval: true
    rejectRevokedDigest: true
  enforcement:
    mode: DENY
    missingEvidence: DENY
    invalidEvidence: DENY
    verifierUnavailable: DENY
  exception:
    requireTicket: true
    scopeByDigest: true
    requireExpiry: true
    audit: true
~~~

**Bắt buộc chuyển đặc tả sang API/schema đúng của admission engine đã triển khai.** Đặc biệt, **allowWorkflowIdentities**, **requireApprovedRepoAndCommit** và **verifierUnavailable** là logic mong muốn, **không** phải các field có sẵn của một công cụ cụ thể.

### 11.3. Kiểm đúng đối tượng

Một policy mạnh cần bao phủ:

- Pod trực tiếp và Pod tạo bởi **Deployment/StatefulSet/DaemonSet/Job/CronJob** theo cách controller và admission thực thi.
- **containers**, **initContainers** và đường cập nhật **ephemeralContainers** nếu được hỗ trợ.
- Các namespace/workload labels theo trust boundary; không để attacker tự đổi label để thoát scope.
- Image trong manifest sau các mutation hợp lệ (ví dụ image rewrite/mirror) và subject thật được runtime pull.
- Các ngoại lệ Kubernetes system controllers và registry mirror được xem xét, không cho phép bypass vô điều kiện.
- Quyền sửa/xóa admission policy, webhook configuration và ClusterRoleBinding được bảo vệ.

**Một policy chỉ kiểm tra Deployment object nhưng không kiểm Pod admission đường khác có thể bỏ sót Pod được tạo trực tiếp.** Ngược lại, policy chỉ kiểm lúc Pod CREATE không tự ngăn thay đổi runtime qua node/container socket hoặc image mutation ngoài API.

### 11.4. Thứ tự webhook/mutation và TOCTOU

Nếu admission resolve tag thành digest và ghi lại digest vào PodSpec, phải bảo đảm:

1. Digest vừa resolve chính là subject được xác minh.
2. Không có webhook khác đổi image sau khi verify theo cách làm mất ràng buộc.
3. Image thực được kubelet pull khớp digest đã được cho phép.
4. Verify images trên mọi container path có thể thay.
5. Khi bị lỗi registry/tlog/KMS, decision không chuyển sang allow mặc định.

**TOCTOU** (time-of-check/time-of-use) phát sinh khi object được kiểm tra tại một trạng thái nhưng chạy ở trạng thái khác. Pin digest, kiểm effective PodSpec và quan sát imageID tại runtime giúp thu hẹp khoảng trống, nhưng không loại bỏ mọi vấn đề khi node bị compromise.

## 12. Gate CI/CD: phát hành artifact trước khi deploy

### 12.1. Luồng release đề xuất

~~~mermaid
flowchart TD
    C["Protected source commit"] --> T["Tests, SAST, dependency policy"]
    T --> B["Isolated/reproducible-enough trusted builder"]
    B --> O["Push OCI image; collect immutable digest"]
    O --> V["Vulnerability scan, SBOM, license checks"]
    V --> S["Trusted signing identity ký digest"]
    S --> A["Trusted builder tạo signed provenance"]
    A --> G["Independent verification gate"]
    G --> Q{"Signer + subject + source + builder + approval PASS?"}
    Q -- "No" --> BLOCK["Reject release, alert & retain evidence"]
    Q -- "Yes" --> M["Update GitOps manifest by digest"]
    M --> AD["Kubernetes admission verify"]
    AD --> POD["Pod scheduled with pinned digest"]
~~~

**Nơi kiểm:** CI có thể kiểm bằng chứng trước khi ghi GitOps; admission kiểm lại khi có Pod mới. Cả hai là tuyến kiểm khác nhau. Admission không nên tin một label như **verified=true** do chính workload hoặc CI không tin cậy tự gắn nếu label chưa được ràng buộc bằng cryptographic evidence và admission policy.

### 12.2. Tách quyền build, sign, verify và deploy

| Identity | Được làm | Không nên được làm |
| --- | --- | --- |
| **Untrusted PR CI** | Build/test code từ pull request trong sandbox | Dùng release signing key, push production registry, đổi admission trust root |
| **Trusted release builder** | Build từ protected commit, phát provenance theo policy | Tự sửa protected source/approval ngoài review |
| **Release signer** | Ký đúng digest sau gate | Ký artifact bất kỳ của người lạ, đọc mọi secret |
| **Registry publisher** | Push image và attestation vào repository được giao | Xóa lịch sử artifact hay sửa retention không giới hạn |
| **Verifier/admission** | Đọc registry/trust store, verify và ra quyết định | Dùng private signing key, tự cấp trust root mới |
| **Deployment controller** | Update đúng Deployment namespace/digest | Cluster-admin, sửa security policy/TrustPolicy |
| **Security auditor** | Đọc decision logs, bằng chứng và policy version | Thay signing key và override policy một mình |

Quyền **được ký** cần tách khỏi quyền **được đánh giá chữ ký**. Bên có thể vừa tự ký bất kỳ artifact vừa chỉnh trust policy/admission sẽ có khả năng tự hợp thức hóa nội dung.

### 12.3. Không để PR code ký release

Đối với CI từ fork/pull request không tin cậy:

- Không đưa production secret/KMS credentials vào runner.
- Không cấp keyless OIDC identity tương đương protected release workflow.
- Không chạy script chưa review trong cùng job có quyền ký hoặc deploy production.
- Không cho untrusted build job phát provenance tự khai mà hệ thống sau đó tin là chứng cứ từ trusted builder.
- Bảo vệ workflow definition, branch protection, reviewer approval và provenance generator.
- Cân nhắc ephemeral runner, network egress limits, pin dependencies/actions, và isolated builders.

Chữ ký ký bởi một workflow sai trust boundary vẫn có thể hợp lệ về mật mã nhưng vô giá trị đối với chính sách release.

## 13. Vì sao scan hoặc “image đã ký” không đủ để cấp quyền

### 13.1. Quyền release phải gắn source và approval

Giả sử CI có release signing identity được tin, nhưng developer vô tình ký image build từ branch **feature/debug-shell**. Một policy chỉ kiểm **key** sẽ ALLOW artifact nếu chữ ký đúng; policy kiểm **source commit, protected ref và release approval** sẽ DENY cho production.

Tương tự, một image build từ protected main có thể dùng base image không pin digest, tải dependency không xác minh hoặc nhúng token. Provenance có thể chỉ ra các dependency được resolve nhưng việc đánh giá đúng/sai cần security policy riêng.

### 13.2. Signed SBOM không tương đương signed provenance

SBOM có chữ ký giúp xác minh ai phát hành danh sách package, nhưng không thay bằng chứng builder/source. Một package SBOM bị thiếu dependency vẫn có thể được ký. Quy trình production cần:

1. Kiểm danh tính signer của image.
2. Kiểm signer/producer của SBOM và provenance.
3. Đảm bảo subject digest của cả hai cùng ràng buộc image cần deploy.
4. Áp scan policies, license policies và nguồn dependency.
5. Lưu policy decision để phục vụ kiểm toán.

### 13.3. Nhiều chữ ký và nhiều attestations

Một registry có thể chứa signatures từ release signer, development signer, scanner, customer và bên không tin cậy. Một policy cần **ít nhất một signer hợp lệ** hay **hai approvals độc lập** phải ghi rõ trust sets, count/threshold và nghĩa của từng vai trò.

Không chỉ đếm số chữ ký mà không kiểm key/identity: attacker có thể thêm nhiều chữ ký của cùng một key do mình kiểm soát. Tương tự, chỉ cần một attestation provenance trùng builder theo JSON không đủ nếu chưa verify signer và builder đáng tin.

## 14. Trạng thái lỗi, fail-closed và ngoại lệ có kiểm soát

### 14.1. Ma trận quyết định

| Tình huống | Quyết định production mong muốn | Ghi chú |
| --- | --- | --- |
| Image không có digest | DENY hoặc resolve/pin có verify | Không cho tag mutable đi thẳng vào runtime |
| Thiếu signature | DENY | Không tự cho qua vì registry trả 404 |
| Signature sai | DENY | Lưu reason code, không in token/private key |
| Signer identity không thuộc allowlist | DENY | Crypto đúng vẫn không đủ |
| Có image signature nhưng không có provenance bắt buộc | DENY | Hai loại bằng chứng được kiểm riêng |
| Provenance signed nhưng subject digest khác image | DENY | Ngăn tái dùng attestation không đúng artifact |
| Builder/source/commit không được duyệt | DENY | Không cho release từ nguồn sai |
| Registry verifier timeout | DENY trong đường có yêu cầu bảo đảm, hoặc xử lý bằng bundle/cache đã được trust policy phê duyệt | Không tự đổi thành allow-all |
| Tlog không khả dụng | Theo chính sách verifier/bundle đáng tin; không bỏ qua xác minh trái phép | Cần diễn tập offline/DR |
| Chữ ký hợp lệ, attestation đúng, policy đầy đủ | ALLOW | Còn phụ thuộc runtime controls và app auth |
| Emergency exception | Chỉ nếu có cơ chế break-glass với owner/scope/expiry/audit | Tránh ngoại lệ rộng, không giới hạn thời gian |

### 14.2. Tách validation từ chối với sự cố hạ tầng

**Không cùng bản chất:**

- **DENY_INVALID_SIGNATURE:** Chứng cứ có nhưng chữ ký không hợp lệ.
- **DENY_UNTRUSTED_SIGNER:** Chữ ký hợp lệ nhưng signer không được tin.
- **DENY_MISSING_PROVENANCE:** Không có attestation bắt buộc.
- **DENY_SUBJECT_MISMATCH:** Attestation được ký nhưng mô tả digest khác.
- **DENY_SOURCE_POLICY:** Builder/source/commit không đạt.
- **VERIFIER_UNAVAILABLE:** Không thể kết luận vì registry/tlog/KMS/network lỗi.
- **POLICY_SCOPE_GAP:** Workload không đi qua hoặc bị exclude khỏi gate.

Các lỗi này cần telemetry và runbook khác nhau. **Verifier unavailable** không phải bằng chứng artifact độc hại, nhưng trong môi trường yêu cầu bảo đảm, **không thể xác minh** cũng không nên được cấp phép chạy như thường.

### 14.3. Break-glass đúng nghĩa

Một ngoại lệ tốt phải đáp ứng:

- Có ticket/incident, owner và phê duyệt với mức quyền phù hợp.
- Giới hạn **namespace/workload + image digest**, không cấp wildcard cho cả registry.
- Có **expiresAt** ngắn và tự thu hồi/cảnh báo hết hạn.
- Ghi người tạo, lý do, policy version, artifact, logs và kiểm soát bù (cô lập mạng, giám sát, RBAC hạn).
- Có hậu kiểm sau incident và kế hoạch ký/provenance lại theo quy trình chuẩn.

Không dùng label như **skip-verify=true** mà workload có quyền tự gắn. Nếu policy dùng bypass label/annotation, cần admission/RBAC độc lập bảo vệ ai có thể đặt nó.

## 15. Khả năng quan sát và kiểm toán chuỗi bằng chứng

### 15.1. Những trường cần ghi nhận

| Trường audit | Giá trị nghiệp vụ |
| --- | --- |
| **namespace / workload / container** | Xác định đối tượng bị kiểm |
| **original image reference** | Phân biệt tag/digest đầu vào |
| **resolved manifest/index digest** | Biết bytes được đánh giá |
| **signature verification result** | Chữ ký PASS/FAIL và lý do |
| **signer identity / key ID / OIDC issuer** | Kiểm toán danh tính người ký |
| **attestation predicateType / subject digest** | Biết loại và đối tượng provenance |
| **builder.id / buildType / source repo / commit** | So đối chiếu build policy |
| **policy ID / version / rule / decision** | Phân biệt hiệu lực theo thời gian |
| **registry/trust root/bundle reference** | Truy vết bằng chứng được dùng |
| **admission request UID / timestamp** | Liên kết request và event |
| **exception ticket / expiry** | Kiểm soát break-glass |

Không ghi raw private key, bearer token hoặc toàn bộ Secret. Nếu provenance chứa thông tin nhạy cảm về tên repo/branch, phân quyền xem và retention theo chính sách.

### 15.2. Alert ưu tiên

- Image digest mới trong production không có chữ ký hoặc provenance bắt buộc.
- Bất kỳ **DENY_UNTRUSTED_SIGNER** hay **DENY_SUBJECT_MISMATCH** trên workload nhạy cảm.
- Bỗng có signer key mới, OIDC identity mới hoặc workflow thay đổi mà không có change record.
- Admission policy chuyển từ **Enforce** sang audit/disabled ngoài lịch.
- Registry/KMS/tlog outage khiến tỷ lệ **VERIFIER_UNAVAILABLE** tăng.
- Một namespace bị thêm label/annotation để thoát khỏi policy.
- Có thao tác sửa **ClusterRoleBinding** cho admission controller hoặc thay webhook configuration.
- Runtime imageID không khớp digest trong bản release đã được approve.
- Attestation tự khai builder/source bất thường hoặc signing event từ PR workflow.
- Break-glass exception chưa hết hạn dù incident đã đóng.

Cần căn cứ baseline và topology thực tế để giảm false positive: image mirror, multi-arch OCI index, key rotation và rollout canary có thể làm số lượng signature/bundle changes tăng hợp lệ.

## 16. Troubleshooting thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra an toàn |
| --- | --- | --- |
| **cosign verify** báo thiếu chữ ký | Registry referrers/tag mechanism, signature chưa push, sai digest | Kiểm registry subject và access, không tắt verification |
| Verify có chữ ký nhưng signer không được tin | Sai public key hoặc OIDC identity/issuer | So trust store và certificate claims, không nhận bất kỳ signer |
| Keyless verify lỗi | OIDC issuer/identity hoặc bundle/tlog/trust root sai | Kiểm phiên bản Cosign, identity string, trust setup |
| Provenance không tìm thấy | Builder chưa phát hành hoặc mirror copy thiếu attestation | Kiểm pipeline, registry media type/referrers, mirror |
| Subject mismatch | Attestation của digest khác, image index vs manifest hoặc tái build | So digest từng cấp, không sửa JSON để “khớp” |
| Builder ID đúng nhưng release vẫn DENY | Source commit/ref hoặc approval không đạt | Đọc policy và buildType-specific claims |
| Tag đổi sau verify | Ký tag nhưng deploy tag mutable, TOCTOU | Pin manifest digest, kiểm Pod imageID |
| Pod bị reject dù image hợp lệ | Policy scope, missing attestation, trust root, registry auth hoặc lỗi khác | Đọc admission reason, từng bước verify và log |
| Pod được tạo dù unsigned image | Policy không match, fail-open, thiếu admission engine hoặc webhook down | Đọc scope, failurePolicy, CNI không liên quan |
| Lỗi tải trust store | RBAC, KMS access, bootstrap/rotation | Rà trust distribution theo change process |
| Chữ ký artifact hợp lệ, attestations sai schema | Predicate version/buildType không khớp parser | Nâng cấp/test parser và schema migration |
| Scanner PASS nhưng policy DENY | Scan và provenance là hai điều kiện riêng | Không tự bỏ provenance gate |
| Server-side dry-run khác thao tác thật | Webhook sideEffects, mutation, policy behavior | Kiểm admission docs và negative test trong cluster test |
| Multi-platform image verify lẫn digest | Image index vs per-platform manifest | Xác định subject và runtime pull digest |
| Mirror mất signature khi copy | OCI referrers chưa copy, artifact conversion | Kiểm registry copy tool và đối tượng gắn subject |

### 16.1. Chẩn đoán theo trình tự

1. Ghi image reference trong manifest, registry, namespace và thời gian.
2. Resolve digest thực từ registry; phân biệt index/manifest.
3. Kiểm signature bằng **trusted key/identity** qua verifier pin version.
4. Kiểm attestation crypto và định dạng predicate.
5. Kiểm subject digest trùng artifact thật.
6. Kiểm builder/source/ref/commit theo đúng buildType và release approval.
7. Kiểm scope/exclude của admission, effective PodSpec và mutation order.
8. Kiểm registry auth/network/tlog/KMS và failure semantics khi unavailable.
9. Kiểm Pod imageID và rollout sau admission nếu được phép.
10. Chỉ sửa lỗi **cụ thể**; không tắt verifyImages, đặt fail-open hoặc chấp nhận wildcard signer để che lỗi.

## 17. Runbook xử lý chữ ký/provenance đáng ngờ

**Tình huống:** Một image được tạo bởi workflow bị sửa sau khi tài khoản CI bị xâm nhập. Chữ ký vẫn hợp lệ với signing identity có quyền release, nhưng provenance chỉ tới commit ngoài protected branch hoặc builder không nằm trong danh sách được duyệt.

### 17.1. Khi có artifact nghi ngờ

1. **Cô lập rollout:** Dừng deploy digest nghi ngờ; xác định Deployment/Pod đang chạy digest đó.
2. **Bảo toàn bằng chứng:** Lưu digest, signature/bundle ID, attestation, audit events, CI workflow source, builder identity, signer và policy version. Không ghi secret/plaintext token.
3. **So sánh claim:** Kiểm chữ ký, trust root, certificate identity, subject digest, builder, repo/commit và release approval.
4. **Xác định ranh giới bị xâm nhập:** Registry push credential, signing key, OIDC workflow, CI runner, builder, trust store hoặc admission RBAC.
5. **Cắt đường ký/phát hành:** Thu hồi quyền signing/release bị lộ, rotate credential, hạn publish registry và sửa protected branch/workflow.
6. **Đánh giá workload đã chạy:** Runtime detection, imageID, ServiceAccount/RBAC, Secrets, node access và lưu lượng mạng; không tự kết luận signed image an toàn.
7. **Khôi phục từ nguồn tin cậy:** Rebuild bằng trusted builder từ protected commit, phát sinh digest mới, ký và tạo provenance đúng, verify độc lập trước rollout.
8. **Kiểm lại admission:** Negative tests unsigned/untrusted/wrong-builder đều DENY, trusted release ALLOW; khôi phục policy enforce và xóa exception không cần.
9. **Hậu kiểm:** Thu hẹp quyền CI/registry/KMS, nâng cấp logs/alert, bổ sung kiểm provenance ở CI và admission.

### 17.2. Khi private signing key bị lộ

Key bị lộ có thể khiến attacker tạo chữ ký mới hợp lệ. Phải:

- Disable/revoke/rotate key theo KMS/HSM và trust governance.
- Xác định khoảng thời gian bị lộ và mọi digest được ký trong khoảng đó.
- Đánh giá **chữ ký cũ** đã được chấp nhận: không mặc nhiên xem mọi chữ ký từ key cũ đều xấu hoặc đều tốt; cần provenance/release evidence và chính sách thu hồi.
- Cập nhật trust store/verifier/admission theo change process và cache invalidation, xác nhận không có service vẫn tin key cũ ngoài kỳ cho phép.
- Re-sign hoặc rebuild artifact cần duy trì support với quy trình tin cậy mới.
- Giữ audit evidence để phân biệt incident với key rotation bình thường.

### 17.3. Khi OIDC workflow bị chiếm quyền

Không chỉ đổi một secret: cần kiểm source repo, branch protection, workflow YAML, OIDC trust configuration, permissions của runner, identity provider và pull request triggers. Kiểm signing identity strings trong các chữ ký đã được phát hành, điều tra build inputs/dependencies và các claim không còn tin cậy. Tăng độ chặt policy về protected ref/approved workflow, không accept mọi identity từ cùng OIDC issuer.

### 17.4. Khi hệ thống xác minh không sẵn sàng

Đừng chuyển admission từ **Enforce** sang **Audit** trên toàn cluster theo phản xạ. Kích hoạt DR của registry/trust root/bundle/cache nếu được policy cho phép, kiểm service health, rollback thay đổi verifier gần nhất và chạy kiểm thử restore. Nếu phải break-glass, chỉ cho image digest đã duyệt, thời hạn ngắn và môi trường cô lập theo chính sách của tổ chức.

## 18. Checklist triển khai chính sách chữ ký + provenance

### Trust model và định danh

- [ ] Mỗi workload môi trường nhạy cảm có allowed repositories và image digest pinning.
- [ ] Phân biệt tag, OCI manifest digest, image index digest và runtime imageID.
- [ ] Chính sách signer có trusted key IDs hoặc keyless **issuer + identity** cụ thể.
- [ ] Trust root/public key được phân phối qua đường tách khỏi pipeline không tin cậy.
- [ ] Quyền signing, provenance generation, registry publish, verify và admission được tách đúng.
- [ ] Key rotation/revocation, KMS/CA trust root và audit có owner, runbook.

### Provenance và chất lượng

- [ ] Chữ ký attestation được verify trước khi tin claims.
- [ ] **subject digest** trùng image được triển khai, kiểm multi-platform khi cần.
- [ ] **predicateType** và schema version được kiểm đúng; không lẫn SLSA v0.2/v1.
- [ ] **builder.id/buildType** nằm trong trust list; có bằng chứng builder trusted thật.
- [ ] **source repo + commit + workflow/ref** đúng release được bảo vệ.
- [ ] External input/dependency được pin và policy đánh giá theo risk profile.
- [ ] SBOM/scan/quality gate riêng vẫn được áp; signature không thay thế scan.
- [ ] Release approval và rollback/revocation policy được gắn với digest/commit.

### Admission và triển khai

- [ ] CI verify image signature và provenance trước khi ghi manifest vào GitOps.
- [ ] Admission verify lại mọi Pod creation/update path thuộc phạm vi.
- [ ] Đã kiểm **containers/initContainers/ephemeralContainers** theo controller/version.
- [ ] Policy match/exclude, failurePolicy/deny semantics và mutating order được kiểm.
- [ ] Registry mirror/referrers/copy behavior được thử; không chấp nhận mất attestation.
- [ ] Negative tests unsigned, untrusted signer, wrong digest, wrong builder/source đều DENY.
- [ ] Positive test digest release hợp lệ ALLOW và chạy đúng imageID.
- [ ] Không coi local digest regex linter là cryptographic verification.
- [ ] Exception có ticket, owner, expiry, giới hạn namespace/image digest.

### Giám sát và vận hành

- [ ] Audit log lưu digest, signer identity, provenance, policy version và decision reason.
- [ ] Có alert trust policy bị sửa, signer mới, admission bị tắt, verifier unavailable.
- [ ] Có dashboard deny/allow theo namespace, builder, repo và thời gian.
- [ ] Có runbook signer key compromise, CI compromise, registry/tlog/KMS outage.
- [ ] Có định kỳ review build workflows, protected branches, Keyless OIDC issuer và trust roots.
- [ ] Test phục hồi verifier/registry và kiểm tra signed artifact sau thay thế node/cluster.
- [ ] Không để quyền edit admission/webhook/RBAC chung cho CI không tin cậy.

## 19. Bài tập tình huống và rubric đánh giá

**Bối cảnh:** Đội thanh toán triển khai **payments-api** tới Kubernetes. Image được push vào **registry.example.test/payments/api:v5**, pipeline quét CVE và xuất SBOM. CI đã được cấp keyless signing với OIDC, nhưng bất kỳ workflow trong tổ chức đều có thể dùng identity này; admission hiện chỉ kiểm image thuộc private registry. Có một bản provenance JSON khai **builder.id=trusted**, nhưng nó chưa được ký, không có subject digest. Một nhánh feature có quyền sửa Deployment production và chạy job với registry token có thể push cùng tag.

**Bài tập:**

1. Nêu ít nhất **năm** ranh giới tin cậy đang yếu và nguy cơ cụ thể của chúng.
2. Thiết kế quy trình từ protected commit → trusted builder → image manifest digest → signature → signed provenance → release approval → GitOps/admission.
3. Viết policy identity keyless chỉ cho **đúng repository/workflow/ref**; giải thích vì sao wildcard issuer không đủ.
4. Nêu cách verify **subject.digest.sha256**, **predicateType**, builder ID, source repo/commit và provenance signature.
5. Giải thích vì sao JSON provenance chưa được ký có thể bị làm giả, dù field **builder.id** khớp giá trị mong muốn.
6. Viết ma trận CI roles cho PR build, release signer, registry publisher, verifier, GitOps deployer và admission policy admin.
7. Thiết kế tests: image tag-only, image unsigned, signer lạ, provenance sai digest, provenance thiếu, builder sai, release hợp lệ.
8. So sánh gate CI và admission; nêu cách kiểm imageID sau Pod rollout, controller và init containers.
9. Thiết kế cơ chế break-glass khi verifier offline mà không mở policy cho cả namespace.
10. Lập runbook khi signing identity/registry credential bị chiếm và phải quay về digest đã được duyệt.

### Rubric nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Artifact identity | Deploy pin image **@sha256**, không phụ thuộc tag mutable |
| Cryptographic trust | Signer key/issuer/identity cụ thể, signature verification PASS |
| Provenance | Signed attestation có subject digest khớp và builder/source được kiểm |
| Quy trình build | Protected commit và trusted workflow/builder được chứng minh |
| Policy enforcement | CI + admission + runtime imageID có khả năng đối chiếu |
| Least privilege | Build/sign/publish/verify/deploy/trust admin tách nhiệm vụ |
| Negative tests | Unsigned, wrong signer/digest/builder/commit phải bị DENY |
| Vận hành | Audit, alert, key rotation, exception expiry và IR runbook |

### Câu hỏi tự kiểm tra

1. Vì sao tag **v1.0.0** chưa đủ làm định danh image đáng tin?
2. Digest của image index và manifest theo kiến trúc có nhất thiết giống nhau không?
3. Chữ ký hợp lệ có chứng minh image không chứa lỗ hổng hoặc mã độc không?
4. Vì sao verifier cần trust public key/CA riêng, thay vì tải tùy ý từ nguồn artifact?
5. Khi ký keyless, tại sao **OIDC issuer** và **certificate identity** phải được ràng buộc cụ thể?
6. Rekor inclusion đóng vai trò gì, và điều gì nó **không** chứng minh?
7. Sự khác nhau giữa **SBOM**, **scan report**, **provenance** và **signature**?
8. Vì sao cần xác minh chữ ký attestation trước khi kiểm **builder.id**?
9. **subject digest** trong in-toto Statement phải so với artifact nào?
10. **buildType** và **predicateType** khác nhau như thế nào?
11. Vì sao một provenance JSON tự khai builder trusted vẫn không đáng tin?
12. Nếu chữ ký image hợp lệ nhưng source commit sai branch/approval, policy nên làm gì?
13. Tại sao kiểm **@sha256:** bằng regex trong Kubernetes manifest chưa phải verify signature?
14. Vì sao một allow label **skip-verify** do workload tự đặt là bypass nguy hiểm?
15. Một registry mirror có thể làm mất chữ ký/attestation dù layers còn đầy đủ không?
16. Khi signer key bị lộ, có thể đơn giản tin mọi artifact trước ngày revoke không?
17. Admission failurePolicy cho phép bypass khi verifier không hoạt động có hậu quả gì?
18. Vì sao cần kiểm init/ephemeral containers và imageID runtime ngoài Deployment image?
19. Tại sao CI test từ PR không đáng tin không nên dùng production signing identity?
20. Khi release đã được ký nhưng builder bị chiếm, cần biện pháp kiểm soát nào ngoài chữ ký?

## 20. Nguồn đối chiếu và ghi nhớ

**Tài liệu kỹ thuật nên đối chiếu với phiên bản tool/nền tảng đang triển khai:**

- Sigstore/Cosign — Signing and verification: https://docs.sigstore.dev/cosign/signing/overview/
- Sigstore/Cosign — Verify signatures: https://docs.sigstore.dev/cosign/verifying/verify/
- Sigstore — Trust, Fulcio and Rekor: https://docs.sigstore.dev/
- SLSA — Provenance schema v1.0: https://slsa.dev/spec/v1.0/provenance
- in-toto — Attestation framework and Statement: https://in-toto.io/
- OCI Image Specification: https://github.com/opencontainers/image-spec
- OCI Distribution Specification and referrers: https://github.com/opencontainers/distribution-spec
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Dynamic Admission Control: https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/
- Kyverno — Verify Images: https://kyverno.io/docs/policy-types/cluster-policy/verify-images/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/

**Điểm cần nhớ:**

- **Digest chỉ định danh byte, signature xác minh người ký, provenance mô tả đường tạo artifact; trust policy kết hợp cả ba để quyết định release.**
- **Chữ ký phải thuộc identity/khóa được tin và gắn đúng digest**, không phải mọi chữ ký ở registry đều được chấp nhận.
- **Provenance phải có chữ ký/attestation hợp lệ và subject digest khớp**, sau đó mới được kiểm builder, repository, commit và workflow theo schema thực.
- **Keyless không có nghĩa không cần trust root**, và Rekor không thay source review, build isolation hay scan.
- **CI gate + admission enforce + runtime imageID audit** là các lớp bổ sung; regex kiểm digest chỉ là linter, không phải cryptographic verification.
- **Khi thiếu bằng chứng hoặc verifier không thể kết luận, không tự fail-open**; ngoại lệ khẩn cấp phải có owner, digest, ticket, thời hạn và audit.
- **Artifact đã được ký vẫn cần bảo vệ runtime**, RBAC, Secrets, volume, NetworkPolicy, Pod Security, runtime monitoring và IR.
