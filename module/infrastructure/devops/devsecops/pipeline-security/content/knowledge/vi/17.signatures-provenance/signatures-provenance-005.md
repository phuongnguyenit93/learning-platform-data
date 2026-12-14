# Nội dung bằng chứng nguồn gốc: đầu vào, hệ thống dựng và đầu ra

Trong module `DEVSECOPS_PIPELINE_SECURITY`, bằng chứng nguồn gốc bản dựng (build provenance) mô tả artifact được tạo ra từ đầu vào nào, bởi hệ thống dựng nào, theo định nghĩa và tham số nào, rồi tạo ra đầu ra có định danh nội dung ra sao. Bằng chứng này giúp người nhận artifact trả lời những câu hỏi quan trọng: source revision có đúng không, workflow có được phê duyệt không, builder có đáng tin không, dependency nào đã tham gia và binary/image đang triển khai có đúng là sản phẩm của lần dựng đã kiểm tra không.

Provenance có giá trị khi được thu thập từ hệ thống dựng, liên kết với digest của đầu ra và được ký hoặc bảo vệ bằng một cơ chế xác thực đáng tin cậy. Một file JSON do script trong repository tự tạo không tự chứng minh điều gì: mã build có thể tự khai báo một builder giả, bỏ sót dependency hoặc ghi một commit khác. Bên tiêu thụ phải xác minh cả nội dung attestation lẫn danh tính đã phát hành nó.

Bài học tập trung vào ba phần của bằng chứng: **đầu vào (materials), hệ thống dựng và cách gọi (builder/build definition/invocation), đầu ra (subjects)**. Ba phần phải nối với nhau bằng digest, định danh bất biến và danh tính builder. Provenance hỗ trợ kiểm soát chuỗi cung ứng; nó không thay thế review source, kiểm tra dependency, security gate, SBOM hoặc kiểm thử artifact.

## 1. Provenance chứng minh điều gì?

Provenance là bản ghi có cấu trúc về quá trình tạo ra một artifact. Nó mô tả mối quan hệ giữa đầu vào, hoạt động dựng và đầu ra. Khi được ký bởi builder tin cậy, người nhận có thể xác minh rằng một identity cụ thể đã phát hành lời khai về artifact có digest xác định.

Một provenance hữu ích cần trả lời được:

- Source đến từ repository nào, revision/commit nào và ref nào?
- Những dependency, base image, toolchain và tài liệu nào đã tham gia build?
- Build definition/workflow nào được thực thi, ở revision nào và với tham số nào?
- Builder là dịch vụ, workload hoặc identity nào? Ai kiểm soát hệ thống đó?
- Lần chạy nào đã tạo artifact, trong khoảng thời gian nào và theo quy trình nào?
- Artifact đầu ra có digest gì? Các file/image/package liên quan được định danh thế nào?
- Attestation được ký bởi identity nào, issuer nào và có thể xác minh qua trust root nào?

Provenance không tự khẳng định source an toàn hoặc build không có lỗ hổng. Nó ghi nhận các sự kiện và thuộc tính của quá trình dựng để policy engine đánh giá. Nếu builder bị xâm nhập, nếu materials không được ghi đầy đủ hoặc nếu người xác minh tin nhầm signer, provenance có thể hợp lệ về chữ ký nhưng vẫn không đủ để chấp nhận artifact.

### Phân biệt các loại bằng chứng

| Bằng chứng | Trả lời câu hỏi | Không tự chứng minh |
|---|---|---|
| Provenance | Artifact được tạo từ đâu, bởi builder nào và theo quy trình nào? | Source an toàn, mọi dependency đều lành tính hoặc binary không có lỗi |
| Chữ ký artifact | Nội dung có khớp với digest được ký bởi signer được xác minh không? | Artifact được build từ source nào nếu không có attestation liên kết |
| SBOM | Thành phần/package nào được khai báo trong artifact? | Ai build artifact hoặc source revision nào đã tạo ra nó |
| Kết quả scan | Công cụ/rule nào đã kiểm tra và phát hiện gì? | Artifact đang triển khai chính là artifact đã scan nếu không ràng buộc digest |
| Reproducible build | Một quy trình độc lập có tái tạo được output tương ứng không? | Builder gốc đáng tin hoặc source đã được review |
| Release approval | Ai phê duyệt phát hành và vào thời điểm nào? | Nội dung artifact không bị thay đổi sau approval |

Các bằng chứng bổ sung cho nhau. Một quy trình release vững chắc thường gắn provenance, chữ ký, SBOM, kết quả scan và approval vào cùng artifact digest.

## 2. Mô hình đầu vào – builder – đầu ra

Mô hình đơn giản gồm ba nhóm dữ liệu. Mỗi nhóm phải có định danh rõ ràng và nguồn tạo đáng tin cậy.

```mermaid
flowchart LR
    A[Materials / đầu vào] --> B[Build definition và invocation]
    C[Builder identity và môi trường dựng] --> B
    B --> D[Build execution]
    D --> E[Artifact output + digest]
    A --> F[Provenance statement]
    B --> F
    C --> F
    E --> F
    F --> G[Chữ ký / attestation]
    G --> H[Verifier và policy]
    H --> I{Đủ điều kiện?}
    I -->|Có| J[Promote / deploy đúng digest]
    I -->|Không| K[Từ chối và ghi audit]
```

**Materials** mô tả những thứ build tiêu thụ: source, dependency, base image, toolchain hoặc file cấu hình bên ngoài. **Build definition và invocation** mô tả cách yêu cầu build, workflow/script nào chạy và tham số không bí mật nào được dùng. **Builder** xác định hệ thống thực thi và identity chịu trách nhiệm. **Subject** mô tả đầu ra bằng digest, không chỉ bằng tên file hoặc tag.

Nếu một phần bị thiếu, người nhận khó xác minh quan hệ giữa source và artifact. Ví dụ, ghi repository và commit nhưng không ghi workflow revision sẽ không cho biết pipeline definition nào đã thực thi. Ghi tên image `payments:release` mà không có digest sẽ không xác định nội dung image nếu tag bị di chuyển.

## 3. Định dạng statement và các trường cốt lõi

Một định dạng phổ biến là in-toto Statement kết hợp predicate provenance, trong đó subject định danh artifact và predicate chứa dữ liệu về quá trình tạo. SLSA provenance v1 là một predicate được chuẩn hóa để mô tả build definition, resolved dependencies, builder và run details.

Các khái niệm chính:

- **`_type`:** loại statement, thường dùng URI của in-toto Statement.
- **`subject`:** danh sách artifact đầu ra, mỗi subject có tên và digest, thường là SHA-256.
- **`predicateType`:** loại predicate, ví dụ SLSA provenance v1.
- **`predicate.buildDefinition`:** mô tả định nghĩa build và các tham số đầu vào.
- **`externalParameters`:** tham số do bên gọi cung cấp, chẳng hạn source ref hoặc build target; cần phân biệt tham số công khai với secret.
- **`internalParameters`:** tham số nội bộ của build service, nếu có và định dạng cho phép ghi nhận.
- **`resolvedDependencies`:** dependency đã được phân giải thành định danh cụ thể, ví dụ repository/commit, package digest hoặc image digest.
- **`runDetails.builder.id`:** định danh builder đã thực hiện build.
- **`runDetails.metadata`:** metadata về lần chạy, có thể gồm invocation ID và thời gian.
- **`runDetails.byproducts`:** dữ liệu phụ trợ do build tạo ra, nếu cần và được hỗ trợ.

Không phải mọi hệ thống đều điền mọi trường hoặc dùng cùng một nguồn dữ liệu. Khi xây dựng policy, căn cứ vào phiên bản predicate, schema và khả năng attestation thực tế. Không tự đặt tên claim rồi giả định verifier hiểu hoặc xác minh được nó.

## 4. Ghi nhận source và materials

Source revision là điểm bắt đầu để liên kết artifact với nội dung đã review. Ghi branch name đơn thuần là chưa đủ vì branch có thể di chuyển. Provenance nên chứa định danh repository ổn định và commit SHA cụ thể.

Với source control, cần ghi nhận:

- Repository URL hoặc URI chuẩn hóa, cùng repository/owner ID nếu nền tảng hỗ trợ.
- Commit SHA đầy đủ đã được checkout và build.
- Ref đã kích hoạt lần chạy, phân biệt branch, tag và pull request.
- Commit của workflow/build definition nếu khác source commit.
- Submodule và Git dependency đã resolve tới commit cụ thể.
- Trạng thái nguồn: push đã bảo vệ, merge commit, tag release hoặc pull request head.
- Mối quan hệ giữa source head và merge result khi build pull request.

Không ghi một branch `main` như thể nó là định danh bất biến. Cần ghi commit SHA đã build và giữ ref như metadata bổ sung để truy vết. Với pull request, phân biệt commit head của contributor và merge commit tạm thời mà nền tảng đã build; policy phải xác định loại revision nào được chấp nhận cho mục đích phát hành.

### Các materials khác

Materials không chỉ là source code. Tùy loại artifact, chúng có thể gồm:

| Material | Định danh nên ghi | Vì sao quan trọng |
|---|---|---|
| Git repository | URI và commit SHA | Xác định source bất biến |
| Git submodule | URI và commit SHA | Tránh phụ thuộc branch mutable |
| Package dependency | Tên, version và checksum/digest | Xác định chính xác package đã resolve |
| Container base image | Registry/repository và image digest | Tag có thể trỏ tới image khác |
| Compiler/toolchain | Tên, version, image digest hoặc tool binary digest | Ảnh hưởng nội dung và tính tương thích của output |
| Build script/workflow | Repository, path và commit SHA | Xác định logic build đã thực thi |
| Build configuration | File path và digest | Ghi nhận flags/feature/config có ảnh hưởng |
| Generated source/schema | Digest và generator/version | Đầu vào trung gian có thể ảnh hưởng output |
| Remote build input | URI và digest | Tránh chỉ ghi URL có nội dung thay đổi |

### Dependency bắc cầu và dữ liệu bị thiếu

Lockfile là nguồn tốt để xác định dependency dự kiến, nhưng provenance cần phản ánh dependency thực sự được phân giải và tiêu thụ khi có thể. Package manager có thể tải thêm package qua script, plugin hoặc URL động. Base image có thể dùng tag mutable. Build script có thể tải tool ngoài lockfile. Các dependency không được ghi nhận là điểm mù cần xử lý bằng mirror, pin, network control và telemetry.

Không bịa materials để làm provenance trông đầy đủ. Nếu builder không thể thu thập một loại dependency, ghi rõ giới hạn trong policy/metadata nếu định dạng hỗ trợ và không chấp nhận artifact cho mục đích đòi hỏi bằng chứng đó.

## 5. Mô tả build definition và invocation

Build definition là quy trình xác định cách tạo artifact. Nó có thể bao gồm workflow CI, reusable workflow, script build, container build definition, buildpack, tham số và các policy được áp dụng.

Thông tin nên được liên kết:

- URI/định danh của workflow hoặc build definition.
- Commit SHA của workflow và reusable workflow được gọi.
- Build type hoặc loại quy trình, ví dụ container build, package build hay compile.
- Tham số bên ngoài có ảnh hưởng đến output: target, platform, feature, release mode, source ref.
- Tham số nội bộ của builder nếu chúng làm thay đổi kết quả hoặc mức tin cậy.
- Danh tính caller/workflow/job và invocation ID.
- Security gate hoặc policy version có liên quan nếu builder có thể ghi nhận.

Không đưa secret, token, private key, password hoặc nội dung credential vào provenance. Nếu build phụ thuộc vào một secret, cần đánh giá lại thiết kế: bí mật thường nên chỉ dùng để xác thực truy cập, không quyết định byte đầu ra. Nếu một giá trị nhạy cảm ảnh hưởng đến output, ghi nhận một định danh không tiết lộ giá trị hoặc mô tả rõ điều kiện theo policy; không hash secret bằng cách đơn giản rồi công bố nếu giá trị có entropy thấp.

### Workflow revision là material quan trọng

Một source commit an toàn có thể được build bằng workflow đã bị thay đổi để bỏ scan, thay compiler hoặc tải binary khác. Vì vậy, cần ghi workflow revision và reusable workflow revision, không chỉ source revision. Với workflow dùng chung, ghi caller và workflow trung tâm đã thực thi để có thể xác định đúng logic build.

Nếu workflow được tải từ branch hoặc tag mutable, pin và xác minh revision thực tế. Một tên workflow như `.github/workflows/release.yml` không đủ để nhận diện nội dung file tại thời điểm chạy.

## 6. Xác định builder và ranh giới tin cậy

Builder là hệ thống hoặc workload thực hiện build và phát hành provenance. Builder identity phải đại diện cho hệ thống có thể kiểm soát quá trình thực thi, thu thập metadata và bảo vệ khóa/identity ký.

Một builder đáng tin cần có:

- Danh tính ổn định, được verifier nhận diện bằng issuer và subject/URI đã allowlist.
- Cơ chế xác thực với control plane, không phụ thuộc vào claim do source code tự khai.
- Runner/worker isolation phù hợp; job không tin cậy không thể sửa hệ thống tạo attestation.
- Cách thu thập source, dependency, build definition và output digest từ nguồn có thể xác minh.
- Quyền tối thiểu đối với artifact registry, signing service và cloud resource.
- Quản lý khóa hoặc keyless identity, rotation, revocation và audit.
- Log invocation, worker identity, thời gian, kết quả và policy version.

### Tách mã build khỏi authority phát hành provenance

Không để script do pull request kiểm soát tự ký một statement rồi được xem như provenance của builder tin cậy. Build process có thể tạo metadata gợi ý, nhưng hệ thống điều khiển đáng tin phải xác nhận source revision, workflow identity, builder identity và output digest trước khi phát hành attestation.

Mô hình tốt hơn là control plane của CI hoặc dịch vụ build thu thập dữ liệu từ sự kiện checkout, job execution và artifact upload; sau đó ký attestation bằng identity chỉ builder được phép sử dụng. Job không tin cậy không được truy cập signing key hoặc quyền phát hành identity production.

### Builder ID và issuer

Builder ID nên định danh cụ thể hệ thống/loại build được phê duyệt, không phải một chuỗi chung như `ci`. Với keyless signing, verifier thường cần kiểm tra cả issuer OIDC và certificate identity/subject. Với key do tổ chức quản lý, cần xác minh public key/certificate chain và trạng thái thu hồi. Danh tính signer phải gắn với builder được tin cậy và phạm vi công việc được phép.

## 7. Định danh đầu ra bằng digest

Subject trong provenance phải chỉ rõ artifact đầu ra. Tên file, package version hoặc image tag không đủ vì có thể được ghi đè hoặc tái sử dụng. Dùng digest mật mã của đúng byte artifact.

Ví dụ định danh:

```text
registry.example.internal/payments/api@sha256:<IMAGE_DIGEST>
```

Với package file:

```text
payments-api-2.4.1.tgz
sha256:<PACKAGE_DIGEST>
```

Các nguyên tắc:

- Tính digest sau khi artifact hoàn tất và trước khi phát hành attestation.
- Dùng thuật toán được policy chấp nhận, thường là SHA-256 hoặc mạnh hơn theo chuẩn tổ chức.
- Mỗi output độc lập cần subject/digest riêng; không dùng digest của thư mục hoặc tên tag thay thế.
- Nếu artifact được nén, ký hoặc đóng gói lại, digest của bản mới khác digest trước đó.
- Liên kết manifest chứa nhiều file với digest từng file hoặc digest của archive theo định dạng được thống nhất.
- Khi upload/download, xác minh digest sau khi truyền để phát hiện thay đổi.

### Artifact nhiều tầng

Một pipeline có thể tạo binary, container image, Helm chart, package và SBOM. Provenance của từng output cần xác định rõ subject tương ứng. Nếu một image được tạo từ package đã build trước đó, provenance của image nên ghi package hoặc image base làm material và có thể tham chiếu attestation trước đó.

Không gắn một provenance chung vào tên release rồi giả định nó áp dụng cho mọi file. Mỗi subject phải có digest rõ ràng để verifier biết bằng chứng đang xác nhận nội dung nào.

## 8. Quan hệ giữa provenance, chữ ký và attestation

Provenance là nội dung lời khai. Attestation là cách đóng gói statement cùng thông tin xác thực, thường có chữ ký hoặc chữ ký số theo envelope/format được chọn. Chữ ký bảo vệ tính toàn vẹn của statement và liên kết nó với signer; verifier vẫn phải đánh giá signer có được tin cậy cho loại build đó không.

Quy trình xác minh thường gồm:

1. Đọc artifact và tính digest.
2. Lấy attestation tương ứng với digest đó từ registry hoặc kho attestation.
3. Xác minh chữ ký/envelope theo trust root đã cấu hình.
4. Xác minh issuer và signer identity/subject khớp builder được phép.
5. Giải mã statement và xác nhận predicate type/schema đúng.
6. Kiểm tra source, workflow, builder, materials, parameters và invocation theo policy.
7. Chỉ chấp nhận nếu tất cả điều kiện bắt buộc đạt; ghi lại kết quả và policy version.

### Keyless signing và khóa do tổ chức quản lý

Keyless signing có thể dùng identity OIDC ngắn hạn và certificate có thời hạn để ký attestation. Verifier cần kiểm tra issuer, certificate identity, transparency log hoặc bằng chứng tương ứng theo hệ thống ký. Khóa do tổ chức quản lý có thể dùng KMS/HSM và quy trình rotation/revocation. Cả hai mô hình đều cần bảo vệ authority ký khỏi job không tin cậy.

Không chỉ kiểm tra rằng chữ ký tồn tại. Nếu mọi repository hoặc mọi workflow đều có thể dùng cùng signer, chữ ký không đủ để phân biệt build release với build thử nghiệm. Trust policy phải giới hạn identity theo builder, repository, ref, workflow và mục đích phát hành.

## 9. Ví dụ cấu trúc provenance statement

Ví dụ dưới đây minh họa cấu trúc ở mức khái niệm theo in-toto Statement và SLSA provenance v1. URI, digest, builder ID, invocation và material là dữ liệu minh họa; thay bằng giá trị do builder đáng tin thu thập. Không tự tạo statement bằng dữ liệu tĩnh trong workflow rồi coi đó là bằng chứng đã xác minh.

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.internal/payments/api",
      "digest": {
        "sha256": "<OUTPUT_IMAGE_DIGEST>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.internal/buildtypes/container/v1",
      "externalParameters": {
        "source": {
          "uri": "https://github.com/acme/payments-api",
          "ref": "refs/heads/main",
          "digest": {
            "gitCommit": "<SOURCE_COMMIT_SHA>"
          }
        },
        "target": "linux/amd64",
        "releaseMode": true
      },
      "internalParameters": {
        "workflow": ".github/workflows/release.yml",
        "workflowRevision": "<WORKFLOW_COMMIT_SHA>"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/acme/payments-api",
          "digest": {
            "gitCommit": "<SOURCE_COMMIT_SHA>"
          }
        },
        {
          "uri": "pkg:docker/node@22",
          "digest": {
            "sha256": "<BASE_IMAGE_DIGEST>"
          }
        },
        {
          "uri": "pkg:generic/compiler@18.1",
          "digest": {
            "sha256": "<TOOLCHAIN_DIGEST>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.internal/builders/release-linux"
      },
      "metadata": {
        "invocationId": "https://ci.example.internal/runs/84721",
        "startedOn": "2026-12-14T10:00:00Z",
        "finishedOn": "2026-12-14T10:06:30Z"
      }
    }
  }
}
```

Schema thực tế có yêu cầu kiểu dữ liệu và cấu trúc cụ thể; ví dụ trên minh họa trường và quan hệ, không phải statement có thể ký ngay. Các hệ thống có thể biểu diễn source URI, ref, digest, workflow revision và invocation theo quy ước riêng. Verifier cần validate theo schema của predicate version đã chọn, không chỉ parse được JSON.

### Dữ liệu nào không được đưa vào statement?

- Secret value, access token, private key, password hoặc cookie.
- Nội dung environment có thể chứa credential.
- URL có query string hoặc userinfo chứa token.
- Dữ liệu cá nhân không cần thiết để xác định build.
- Log đầy đủ có thể chứa source riêng tư, secret hoặc dữ liệu khách hàng.

Chỉ ghi metadata cần thiết để xác minh nguồn gốc. Nếu invocation URL có thể truy cập công khai hoặc lộ thông tin nội bộ, dùng URI ổn định đã được policy chấp nhận và phân quyền truy cập bản ghi chi tiết riêng.

## 10. Thu thập provenance tại thời điểm build

Provenance đáng tin cần được tạo từ các sự kiện và dữ liệu mà builder kiểm soát, không dựa hoàn toàn vào file do source repository cung cấp.

Quy trình tổng quát:

1. Xác thực event và repository; xác định source commit/ref chính xác.
2. Checkout source theo commit bất biến và ghi nhận workflow/build definition revision.
3. Resolve dependency và base image; thu thập version/digest từ package manager, registry hoặc build system.
4. Ghi nhận build parameters không bí mật, target, toolchain và builder identity.
5. Thực thi build trong runner/worker được cô lập theo trust class.
6. Tính digest cho mọi artifact đầu ra sau khi build hoàn tất.
7. Thu thập metadata và tạo statement từ control plane hoặc dịch vụ provenance tin cậy.
8. Ký/attest statement bằng identity chỉ builder được phép sử dụng.
9. Lưu attestation cùng artifact hoặc trong kho được định danh bằng subject digest.
10. Ghi audit về run, signer, policy và kết quả phát hành.

### Thu thập materials từ nguồn có thẩm quyền

Ưu tiên lấy commit SHA từ source control event/checkout result, workflow revision từ control plane, image digest từ registry, package integrity từ package manager và output digest từ bước upload. Không chỉ nhận các giá trị này qua biến môi trường do pull request có thể sửa. Nếu script build được phép báo cáo dependency, đối chiếu với network/proxy log hoặc package manager metadata khi yêu cầu bảo đảm cao.

### Builder phải giữ liên kết với output

Builder cần tính digest từ đúng artifact được upload hoặc phát hành. Tránh tính digest một file trong workspace rồi upload một file khác, hoặc build lại sau khi đã tạo provenance. Nếu có bước ký, nén, chỉnh sửa metadata hoặc chuyển đổi image sau đó, tạo provenance/attestation cho output mới và giữ liên kết với digest đầu vào.

## 11. Xác minh provenance bằng policy

Verifier không nên chỉ kiểm tra `predicateType` hoặc sự hiện diện của một trường source. Policy phải xác định artifact nào được chấp nhận, ai được build, source nào được phép, workflow nào được chạy và materials nào hợp lệ.

Các điều kiện thường gặp:

- Subject digest trùng chính xác với artifact đang kiểm tra.
- Chữ ký/envelope hợp lệ và trust root được phê duyệt.
- Issuer và signer identity đúng builder hoặc build service được phép.
- Builder ID nằm trong allowlist cho loại artifact đó.
- Repository và source revision đúng dự án/commit đã được duyệt.
- Ref/event đáp ứng release policy; không chấp nhận pull request/fork cho production.
- Workflow/build definition revision là phiên bản được review và pin.
- Build type và tham số phù hợp target, platform và release mode.
- Resolved dependencies/base image/toolchain nằm trong policy.
- Thời gian/invocation phù hợp với release record và không bị replay ngoài mục đích.
- Attestation không bị thu hồi hoặc signer không nằm trong danh sách bị chặn.

### Ví dụ policy mô tả

```yaml
provenance_policy:
  subject:
    name: registry.example.internal/payments/api
    digest_required: sha256
  signature:
    issuer: https://token.actions.githubusercontent.com
    certificate_identity: https://github.com/acme/payments-api/.github/workflows/release.yml@refs/heads/main
  builder:
    id: https://ci.example.internal/builders/release-linux
  source:
    repository: https://github.com/acme/payments-api
    allowed_refs:
      - refs/heads/main
      - refs/tags/v*
    require_commit_digest: true
  build_definition:
    workflow: .github/workflows/release.yml
    require_reviewed_revision: true
  materials:
    require_pinned_base_image: true
    require_locked_dependencies: true
  deployment:
    require_security_gates: true
    require_approval: true
```

Đây là policy minh họa, không phải schema chuẩn của SLSA, in-toto hay một cloud provider. Hệ thống triển khai cần ánh xạ từng điều kiện sang claim/predicate thực tế và kiểm tra bằng test allow/deny. Wildcard tag chỉ được dùng nếu tag protection, commit ancestry và release process được xác minh ở lớp khác.

### Fail closed

Nếu attestation thiếu, chữ ký không xác minh được, subject digest khác, builder không được tin cậy hoặc source/workflow không khớp, từ chối promote/deploy. Không hạ policy để bỏ qua lỗi chỉ vì build đã chạy thành công. Ngoại lệ phải có người phê duyệt, lý do, phạm vi, thời hạn và audit record; không biến ngoại lệ thành đường mặc định.

## 12. Ví dụ xác minh attestation trước khi triển khai

Với container image, verifier cần lấy đúng digest và xác minh attestation cho digest đó trước khi deploy. Lệnh cụ thể phụ thuộc phiên bản công cụ, định dạng attestation và cách nhà cung cấp phát hành identity.

Ví dụ minh họa với Cosign:

```bash
IMAGE='registry.example.internal/payments/api@sha256:<IMAGE_DIGEST>'

cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity 'https://github.com/acme/payments-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  "$IMAGE"
```

`<IMAGE_DIGEST>` là placeholder; phải thay bằng digest đã lấy từ registry và kiểm tra. Tùy phiên bản Cosign, predicate type, issuer, identity và cách truy xuất attestation có thể khác. Lệnh xác minh chữ ký/identity là bước đầu; pipeline vẫn phải parse predicate và áp dụng policy cho source SHA, builder ID, workflow revision, materials và build parameters. Không deploy chỉ vì lệnh verify trả về thành công nếu policy provenance chưa được đánh giá đầy đủ.

### Không xác minh bằng tag mutable

Nếu deploy tham chiếu `payments/api:latest`, tag có thể được di chuyển sau khi attestation được phát hành. Resolve tag thành digest, xác minh attestation cho digest và deploy đúng digest đó. Ghi digest vào deployment record để audit và rollback.

## 13. Liên kết provenance với security gate

Provenance cho biết quá trình build; security gate quyết định quá trình và artifact có đáp ứng yêu cầu bảo mật hay không. Kết quả gate cần gắn với cùng source revision và output digest.

| Gate | Dữ liệu cần liên kết | Điều kiện chấp nhận ví dụ |
|---|---|---|
| Source review | Repository, commit SHA, approval record | Commit đã qua branch protection/review |
| Dependency policy | Lockfile, resolved dependency digest, advisory snapshot | Không có dependency bị cấm hoặc lỗ hổng vượt ngưỡng |
| SAST/secret scan | Source SHA, scanner version, rule set | Kết quả thuộc đúng source và policy hiện hành |
| Container/image scan | Image digest, scanner/rules version | Kết quả scan gắn đúng digest sẽ deploy |
| SBOM validation | Artifact digest, SBOM digest, generator identity | SBOM đầy đủ theo schema và liên kết đúng artifact |
| Provenance verification | Subject digest, signer, builder, materials | Tất cả claim bắt buộc khớp policy |
| Approval | Artifact digest, release ID, approver | Người có thẩm quyền duyệt đúng nội dung |
| Deployment | Artifact digest, target environment, run ID | Deploy đúng digest đã qua gate |

Không dùng kết quả scan của image tag nếu tag có thể trỏ tới digest khác. Không dùng approval chỉ gắn với version string nếu artifact có thể bị thay thế. Không để cache hoặc artifact trung gian làm mất liên kết giữa gate và digest cuối.

## 14. Promote cùng một artifact qua các môi trường

Một lỗi phổ biến là build lại source ở mỗi môi trường. Build staging và build production có thể khác nhau do dependency, toolchain, tham số hoặc thời điểm resolve. Khi đó, provenance đã xác minh ở staging không còn đại diện cho artifact production.

Quy trình nên:

1. Build một lần từ source/workflow/materials đã được phê duyệt.
2. Tạo digest và provenance cho artifact.
3. Scan và kiểm tra policy trên đúng digest.
4. Promote cùng artifact/digest từ registry ứng viên sang namespace hoặc môi trường kế tiếp, giữ metadata liên kết.
5. Xác minh lại digest và attestation tại mỗi ranh giới tin cậy.
6. Deploy đúng digest, không resolve lại tag mutable.
7. Ghi deployment record chứa digest, provenance reference, environment và approval.

Nếu cần rebuild vì lý do kỹ thuật, xem đó là artifact mới. Tạo provenance mới, chạy lại gate cần thiết và không tái sử dụng approval cũ nếu digest thay đổi.

### Reproducible build bổ sung cho provenance

Reproducible build cho phép một bên độc lập tái tạo output từ source và materials đã xác định rồi so sánh digest. Điều này có thể tăng niềm tin rằng builder không thay đổi nội dung ngoài quy trình đã khai báo. Tuy nhiên, tính tái lập phụ thuộc toolchain, timestamp, filesystem, network và các yếu tố môi trường. Không phải mọi hệ thống đều đạt reproducibility hoàn toàn; nếu có, ghi nhận quy trình và kết quả độc lập như bằng chứng bổ sung.

## 15. Provenance cho multi-stage và pipeline nhiều job

Pipeline có thể gồm nhiều builder hoặc bước chuyển đổi: compile, package, containerize, sign, copy registry, generate SBOM và deploy. Cần giữ chuỗi liên kết qua từng bước.

Ví dụ:

| Giai đoạn | Đầu vào | Đầu ra | Bằng chứng cần giữ |
|---|---|---|---|
| Compile | Source SHA, compiler/toolchain | Binary digest | Provenance compile và materials |
| Package | Binary digest, package metadata | Package digest | Provenance package, binary là material |
| Containerize | Package digest, base image digest, Dockerfile | Image digest | Provenance image, package/base image là materials |
| Scan | Image digest, scanner/rules version | Scan result | Kết quả scan gắn image digest |
| Sign | Image digest | Signature/attestation | Signer identity và signature reference |
| Promote | Image digest | Cùng nội dung ở registry đích | Copy record và digest equality |
| Deploy | Image digest, environment policy | Deployment revision | Deployment record và approval |

Mỗi bước chuyển đổi nội dung tạo ra subject mới. Nếu bước chỉ sao chép cùng byte giữa registry, digest phải giữ nguyên; nếu digest thay đổi, cần giải thích phép biến đổi và tạo bằng chứng mới. Không để một attestation của binary compile được dùng như provenance đầy đủ cho container image đã đóng gói lại.

## 16. Rủi ro và giới hạn của provenance

Provenance là lời khai có cấu trúc từ builder. Một số rủi ro cần hiểu rõ:

- **Builder compromise:** kẻ tấn công kiểm soát builder có thể tạo output độc hại và phát hành attestation hợp lệ bằng identity của builder.
- **Incomplete materials:** dependency tải động hoặc script cài đặt có thể không được ghi nhận.
- **Untrusted build definition:** workflow bị sửa để bỏ gate hoặc tải source/tool ngoài policy.
- **Identity confusion:** verifier tin nhầm signer hoặc issuer; nhiều workflow dùng chung identity quá rộng.
- **Subject mismatch:** attestation xác nhận digest khác với artifact được deploy.
- **Mutable references:** tag, branch hoặc URL thay đổi sau thời điểm build.
- **Replay/stale attestation:** bằng chứng cũ được dùng lại cho release mới hoặc artifact khác.
- **Secret leakage:** statement chứa URL/token hoặc tham số nhạy cảm.
- **Policy gap:** verifier chỉ kiểm tra chữ ký mà bỏ qua source, builder, materials và invocation.
- **Post-build mutation:** artifact bị sửa sau khi digest/provenance được tạo.

Giảm thiểu bằng builder isolation, identity hẹp, materials từ nguồn có thẩm quyền, output digest, signature verification, policy-as-code, immutable promotion và audit. Provenance làm tăng khả năng truy vết và cưỡng chế policy; nó không làm cho một builder bị xâm nhập trở nên đáng tin.

## 17. Kiểm thử provenance và verifier

Không chỉ kiểm tra đường đi thành công. Cần chứng minh verifier từ chối statement sai, signer không tin cậy và subject mismatch.

| Tình huống | Kết quả mong đợi |
|---|---|
| Artifact đúng digest, builder/repository/workflow được phép | Có thể được chấp nhận nếu mọi gate khác đạt |
| Digest artifact khác subject | Từ chối |
| Chữ ký không hợp lệ hoặc envelope bị sửa | Từ chối |
| Issuer hoặc signer identity không nằm trong allowlist | Từ chối |
| Builder ID khác builder được phê duyệt | Từ chối |
| Source repository hoặc commit không đúng release | Từ chối |
| Ref là pull request/fork trong policy production | Từ chối |
| Workflow revision chưa được review/pin | Từ chối hoặc yêu cầu xử lý ngoại lệ |
| Base image/package digest không nằm trong policy | Từ chối hoặc yêu cầu review |
| Predicate type/schema không được hỗ trợ | Từ chối |
| Thiếu material bắt buộc | Từ chối theo policy |
| Attestation bị thu hồi hoặc signer bị chặn | Từ chối |
| Artifact được rebuild và digest đổi sau approval | Yêu cầu provenance/gate/approval mới |
| Attestation hợp lệ nhưng scan fail | Từ chối phát hành |
| Cache cung cấp binary khác digest dự kiến | Bỏ cache hoặc fail build; không phát hành |

### Kiểm thử builder

- Xác nhận job PR không thể dùng identity ký production.
- Xác nhận workflow khác trong cùng repository không thể phát hành provenance với builder ID của release nếu không được phép.
- Thay đổi workflow revision và kiểm tra statement phản ánh đúng revision thực tế.
- Thay base image hoặc dependency và xác nhận materials digest thay đổi.
- Thay output sau khi tạo attestation và xác nhận verifier phát hiện digest mismatch.
- Kiểm tra statement không chứa secret, token hoặc dữ liệu không cần thiết.

### Kiểm thử policy

Tạo fixture hợp lệ và fixture không hợp lệ cho từng điều kiện. Test policy trên CI trước khi áp dụng production; log lý do accept/reject và policy version. Không dùng một attestation giả được ký bằng khóa production để thử nghiệm; dùng test identity và trust root riêng.

## 18. Audit và truy vết sự cố

Để điều tra artifact đã phát hành, cần nối provenance với source control, CI run, registry, security gate và deployment. Lưu các định danh sau:

- Repository ID/URI, source commit SHA, ref và pull request/merge record nếu có.
- Workflow/build definition URI và revision, reusable workflow identity.
- Builder ID, issuer, signer identity, invocation ID và runner/worker reference.
- Materials/dependency digest, base image digest và toolchain version.
- Artifact subject name/digest và vị trí lưu attestation.
- Predicate type/schema version, signature verification result và trust root.
- Scan/SBOM/policy result gắn với digest, phiên bản scanner/rules.
- Release approval, deployment environment, deployment revision và thời điểm.

Không lưu private key hoặc bearer token trong audit. Có thể lưu certificate identity, key ID, signature reference và attestation digest. Bảo vệ log khỏi sửa/xóa trái phép và giới hạn quyền truy cập vì metadata có thể tiết lộ cấu trúc repository, dependency nội bộ và quy trình phát hành.

### Khi provenance không khớp

1. Chặn promote/deploy artifact đang được kiểm tra.
2. Giữ lại artifact, digest, attestation và log liên quan để điều tra.
3. Xác định builder, workflow, source revision, materials và signer tại thời điểm phát hành.
4. Kiểm tra có post-build mutation, registry overwrite, credential compromise hoặc policy drift không.
5. Thu hồi signer/session hoặc credential nếu có dấu hiệu bị lạm dụng.
6. Rebuild từ source/materials đã xác minh trên builder sạch và tạo attestation mới.
7. Quét lại, phê duyệt lại và triển khai digest mới theo quy trình.
8. Cập nhật trust policy, test và cảnh báo để ngăn tái diễn.

Không sửa statement cũ để làm cho nó khớp artifact mới. Provenance là bằng chứng lịch sử; thay đổi output cần một build và attestation mới.

## 19. Chỉ số chất lượng provenance

Các chỉ số giúp đánh giá khả năng truy vết và xác minh:

- Tỷ lệ artifact phát hành có provenance được ký và xác minh.
- Tỷ lệ provenance có source commit và workflow revision bất biến.
- Tỷ lệ build ghi nhận materials digest cho dependency/base image quan trọng.
- Tỷ lệ artifact được deploy bằng digest thay vì tag mutable.
- Tỷ lệ verifier kiểm tra builder ID, issuer, source, workflow và subject digest.
- Tỷ lệ security gate/SBOM gắn với đúng artifact digest.
- Số lần verifier từ chối do signer, builder, source, material hoặc subject mismatch.
- Thời gian từ khi build hoàn tất tới khi provenance được phát hành và lưu.
- Số artifact không thể truy ngược tới source/workflow hoặc thiếu bằng chứng.
- Thời gian điều tra từ artifact digest tới source revision và deployment record.

Không chỉ đo số lượng attestation. Một hệ thống có thể tạo provenance cho mọi build nhưng không xác minh khi deploy. Chỉ số cần phản ánh cả coverage, chất lượng claim, trust policy và việc enforcement ở điểm tiêu thụ.

## 20. Checklist thiết kế và xác minh provenance

- [ ] Source repository và commit SHA được lấy từ nguồn có thẩm quyền.
- [ ] Branch/tag/event được ghi nhận và phân biệt rõ với commit bất biến.
- [ ] Workflow/build definition và reusable workflow revision được ghi nhận.
- [ ] Materials gồm dependency, base image, toolchain và input quan trọng với digest phù hợp.
- [ ] Build parameters được ghi nhận nhưng không lộ secret.
- [ ] Builder ID ổn định, được allowlist và bảo vệ khỏi job không tin cậy.
- [ ] Output subject có digest của đúng artifact đã upload/phát hành.
- [ ] Statement dùng predicate/schema version được hỗ trợ và validate được.
- [ ] Attestation được ký bằng identity/key có trust root và quy trình rotation/revocation.
- [ ] Verifier kiểm tra chữ ký, issuer, signer, builder, source, workflow, materials và subject.
- [ ] Artifact được scan, SBOM và approval gắn với cùng digest.
- [ ] Promotion/deployment dùng cùng digest đã xác minh, không rebuild hoặc resolve tag mutable.
- [ ] Có test cho signer sai, builder sai, material thiếu, subject mismatch và gate fail.
- [ ] Audit log nối được build invocation, artifact digest, release và deployment.
- [ ] Có quy trình xử lý provenance không khớp và builder compromise.

## 21. Câu hỏi tự đánh giá

1. Có thể xác định chính xác source commit và workflow revision đã tạo artifact không?
2. Provenance có ghi nhận dependency, base image, toolchain và build parameter quan trọng bằng định danh bất biến không?
3. Builder identity được cấp bởi hệ thống nào và job pull request có thể sử dụng identity đó không?
4. Ai tính digest của output và digest đó có trùng artifact được upload/deploy không?
5. Attestation được ký bởi issuer/signer nào; verifier kiểm tra trust root và certificate identity ra sao?
6. Policy có từ chối branch/tag/event hoặc workflow không được phép không?
7. Khi package hoặc base image thay đổi, materials digest trong provenance có thay đổi tương ứng không?
8. SBOM, scan result, approval và deployment record có cùng tham chiếu artifact digest không?
9. Nếu artifact được copy hoặc chuyển đổi giữa các registry/stage, chuỗi provenance có được giữ và xác minh không?
10. Nếu builder bị xâm nhập hoặc provenance không khớp, tổ chức có thể chặn release, revoke identity và rebuild trên builder sạch không?

Bằng chứng nguồn gốc có giá trị khi người nhận có thể nối đầu vào đã xác định với builder đáng tin và đầu ra được định danh bằng digest. Khi provenance được thu thập độc lập với mã nguồn không tin cậy, ký bằng identity có kiểm soát và xác minh bằng policy tại điểm promote/deploy, pipeline có cơ sở để chứng minh artifact phát hành thực sự đến từ quy trình đã được phê duyệt.
