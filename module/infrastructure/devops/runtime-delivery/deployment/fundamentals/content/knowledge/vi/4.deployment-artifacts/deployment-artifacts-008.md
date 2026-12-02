# Giữ bằng chứng về nguồn gốc và kết quả kiểm tra của gói

Một gói triển khai (deployment artifact) là đầu vào trực tiếp để đưa phần mềm vào môi trường chạy. Gói có thể là container image, file thực thi, thư viện, package, archive, chart hoặc một bundle gồm nhiều thành phần. Khi xảy ra lỗi hoặc nghi ngờ gói bị thay đổi, đội ngũ cần trả lời được: gói này được tạo từ mã nguồn nào, bởi quy trình nào, dùng dependency và công cụ gì, đã vượt qua những kiểm tra nào, và có đúng là gói đang chạy trong môi trường đích hay không.

Những câu trả lời đó phải dựa trên bằng chứng có thể kiểm tra lại. Tên file, tag phiên bản hoặc dòng chữ “build thành công” trong log chưa đủ để xác nhận danh tính và độ tin cậy của gói. Một quy trình triển khai có thể truy vết cần liên kết mã nguồn, lần build, artifact, kết quả kiểm tra, phê duyệt và lần triển khai bằng các định danh ổn định.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, người học theo dõi toàn bộ vòng đời triển khai từ artifact, cấu hình và môi trường đích đến kiểm tra sức khỏe, điều phối lưu lượng và xác minh sau phát hành. Bài học này tập trung vào cách lưu giữ bằng chứng về nguồn gốc và kết quả kiểm tra để mỗi quyết định phát hành có thể được giải thích, xác minh và điều tra khi cần.

## 1. Artifact là gì và vì sao cần bằng chứng?

Artifact là sản phẩm được tạo ra từ một quy trình build hoặc đóng gói và được lưu để kiểm thử, phân phối hay triển khai. Ví dụ:

- Container image chứa ứng dụng, runtime và các dependency cần thiết.
- File thực thi hoặc package được tạo từ mã nguồn.
- Thư viện được publish lên package registry.
- Helm chart, manifest hoặc bundle mô tả cách triển khai.
- Gói cài đặt, archive hoặc bộ tài nguyên tĩnh được phát hành.

Artifact cần được quản lý như một đối tượng có danh tính rõ ràng. Hai file có cùng tên và tag vẫn có thể chứa nội dung khác nhau nếu một file đã bị ghi đè. Vì vậy, cần lưu digest hoặc checksum để định danh chính xác bytes của artifact.

### 1.1. Bốn câu hỏi bằng chứng cần trả lời

| Câu hỏi | Bằng chứng cần có | Ý nghĩa |
|---|---|---|
| Gói nào? | Artifact name, version, digest, media type | Xác định chính xác nội dung được kiểm tra hoặc triển khai |
| Gói từ đâu? | Repository, commit, builder, build run, dependency | Giải thích nguồn gốc và cách tạo gói |
| Gói đã được kiểm tra gì? | Test report, scan report, policy result, thời điểm và công cụ | Cho biết phạm vi và kết quả xác minh |
| Gói có bị thay đổi không? | Checksum, chữ ký số, chữ ký của attestation và audit log | Phát hiện thay đổi và kiểm tra tính xác thực của bằng chứng |

Các câu hỏi này liên kết với nhau. Nếu test report chỉ ghi tên file mà không có digest, không thể chắc chắn báo cáo đó áp dụng cho đúng bytes đang được triển khai. Nếu chữ ký chỉ xác nhận ai ký nhưng không liên kết với một digest cụ thể, nó không đủ để chứng minh artifact nào đã được phê duyệt.

### 1.2. Phân biệt nguồn gốc, tính toàn vẹn và độ an toàn

Ba khái niệm thường bị nhầm lẫn:

- **Nguồn gốc (provenance):** mô tả artifact được tạo từ nguồn nào, bởi builder và quy trình nào, với những đầu vào nào.
- **Tính toàn vẹn (integrity):** xác nhận nội dung artifact có còn đúng với nội dung đã được định danh hay không, thường bằng digest hoặc checksum.
- **Độ tin cậy/an toàn:** đánh giá artifact có đáp ứng chính sách và mức rủi ro chấp nhận được hay không, dựa trên nguồn gốc, kết quả kiểm tra, chữ ký, quyền phát hành và ngữ cảnh sử dụng.

Digest khớp chỉ cho biết nội dung khớp với digest được so sánh; nó không chứng minh nội dung đó an toàn. Chữ ký hợp lệ cho biết một danh tính ký đã ký dữ liệu tương ứng và dữ liệu chưa bị thay đổi kể từ khi ký; nó không tự chứng minh người ký hoặc quy trình tạo artifact đáng tin cậy. Muốn đưa ra quyết định phát hành, cần xác minh danh tính ký, chính sách, nguồn gốc và các kết quả kiểm tra liên quan.

## 2. Xác định danh tính artifact bằng digest

Tag và version hữu ích cho con người, nhưng có thể bị di chuyển hoặc ghi đè tùy chính sách registry. Digest được tính từ nội dung artifact nên xác định một nội dung cụ thể.

Ví dụ với container image:

~~~text
registry.example/payments-api:2.8.0
registry.example/payments-api@sha256:7b2f...a91c
~~~

Chuỗi đầu là tag dễ đọc. Chuỗi thứ hai tham chiếu image bằng digest. Khi triển khai một bản phát hành đã kiểm tra, nên lưu digest thực tế và dùng chính digest đó để promote qua các môi trường. Không nên dựa vào việc tag vẫn trỏ đến nội dung cũ.

Với file package hoặc archive, có thể tính SHA-256:

~~~bash
sha256sum payments-api-2.8.0.tar.gz
~~~

Trên Windows PowerShell, có thể dùng:

~~~powershell
Get-FileHash .\payments-api-2.8.0.zip -Algorithm SHA256
~~~

Kết quả là fingerprint của nội dung tại thời điểm tính. Khi tải artifact từ registry hoặc chuyển qua hệ thống khác, tính lại digest và so sánh với giá trị đã được lưu trong release record. Nếu khác nhau, dừng việc sử dụng gói và điều tra nguyên nhân.

Một số lưu ý:

- Dùng thuật toán băm an toàn như SHA-256 hoặc thuật toán được tổ chức phê duyệt.
- Lưu digest cùng tên, loại artifact, version, registry và thời điểm tạo.
- Không coi checksum được tải cùng artifact từ cùng một nguồn không đáng tin cậy là bằng chứng độc lập.
- Nếu artifact là image đa kiến trúc, phân biệt digest của image index/manifest list với digest của image manifest theo nền tảng khi cần điều tra.
- Không tái sử dụng version theo cách làm mất khả năng xác định artifact đã phát hành.

## 3. Lưu bằng chứng nguồn gốc của quá trình build

Build provenance là tập thông tin mô tả cách một artifact được tạo ra. Nó giúp người nhận kiểm tra artifact có được tạo từ repository, commit, builder và quy trình đã được phê duyệt hay không.

### 3.1. Những trường thông tin nên ghi

Một bản ghi provenance có thể bao gồm:

| Nhóm | Ví dụ thông tin |
|---|---|
| Subject | Artifact name, digest, media type |
| Source | Repository URL, commit ID, branch hoặc tag |
| Builder | CI system, builder identity, workflow hoặc pipeline ID |
| Build invocation | Run ID, thời điểm, tham số build, trigger |
| Build environment | Phiên bản compiler, runtime, package manager, build image |
| Dependencies | Lockfile, dependency versions, base image digest |
| Materials | Các nguồn đầu vào trực tiếp như source tree, build scripts, base image |
| Output | Artifact digest, SBOM reference, build logs |
| Identity | Service account hoặc danh tính workload thực hiện build |

Không phải trường nào cũng bắt buộc với mọi loại dự án. Tuy nhiên, thông tin phải đủ để trả lời artifact được tạo từ đâu và bằng quy trình nào. Các trường quan trọng nên được sinh tự động từ CI thay vì nhập thủ công.

### 3.2. Ví dụ release provenance record

Ví dụ YAML dưới đây minh họa một bản ghi đơn giản. Đây là cấu trúc tham khảo do dự án định nghĩa, không phải schema chuẩn của một công cụ cụ thể:

~~~yaml
artifact:
  name: payments-api
  version: "2.8.0"
  type: container-image
  uri: registry.example/payments-api
  digest: "sha256:7b2f...a91c"

source:
  repository: https://git.example/platform/payments-api
  commit: "4d91c82..."
  ref: "refs/tags/v2.8.0"

builder:
  system: ci-platform
  workflow: payments-api-release
  run_id: "build-5821"
  identity: "release-builder"
  started_at: "2026-12-02T06:10:00Z"
  finished_at: "2026-12-02T06:14:32Z"

materials:
  lockfile_digest: "sha256:12ab...9e10"
  base_image: "registry.example/runtime@sha256:89cd...341a"
  build_definition_revision: "a7c4e20..."

evidence:
  test_report: "evidence/build-5821/tests.json"
  sbom: "evidence/build-5821/sbom.spdx.json"
  provenance: "evidence/build-5821/provenance.json"
~~~

Khi artifact được promote sang staging hoặc production, release record cần tham chiếu đúng digest này. Môi trường có thể sử dụng cấu hình riêng, nhưng artifact không nên bị build lại hoặc thay thế âm thầm.

### 3.3. Build provenance phải được tạo bởi builder đáng tin cậy

Nếu một người có thể tự sửa file provenance và ghi rằng artifact đến từ một commit đã được phê duyệt, bản ghi đó không còn giá trị chứng minh. Vì vậy, provenance nên được tạo tự động trong môi trường build có kiểm soát và được ký hoặc bảo vệ bằng cơ chế xác thực phù hợp.

Các thực hành hữu ích:

1. Chỉ cho phép pipeline phát hành chạy từ branch, tag hoặc sự kiện đã được quy định.
2. Tách quyền build, quyền publish artifact và quyền promote production khi cần.
3. Dùng service account riêng cho builder; cấp quyền tối thiểu.
4. Ghi nhận danh tính builder, workflow revision và tham số đầu vào.
5. Hạn chế việc build script tải tài nguyên không khóa phiên bản.
6. Lưu log và provenance ở nơi có quyền truy cập, retention và audit rõ ràng.
7. Bảo vệ credential ký và credential publish khỏi mã nguồn hoặc job không đáng tin cậy.

Một quy trình build có thể tái lập hoặc gần như tái lập giúp điều tra khác biệt giữa các lần build. Dù vậy, provenance vẫn cần được kiểm tra độc lập; chỉ ghi nhận một build thành công không bảo đảm build đó không bị xâm nhập.

## 4. Lưu kết quả kiểm tra gắn với đúng artifact

Kết quả kiểm tra chỉ hữu ích khi có thể chứng minh chúng áp dụng cho artifact nào, trong điều kiện nào và theo tiêu chí nào. Báo cáo “all tests passed” thiếu digest, phiên bản bộ test hoặc môi trường chạy sẽ khó được dùng làm căn cứ phát hành.

### 4.1. Các nhóm kiểm tra thường gặp

| Nhóm kiểm tra | Mục tiêu | Bằng chứng nên lưu |
|---|---|---|
| Unit test | Kiểm tra đơn vị logic nhỏ | Test suite revision, số test, pass/fail, report |
| Integration test | Kiểm tra tương tác với database, queue hoặc service | Môi trường, dependency version, report |
| Contract/API test | Xác minh hợp đồng giữa các thành phần | Contract revision, provider/consumer version |
| End-to-end test | Kiểm tra luồng nghiệp vụ từ đầu đến cuối | Test scenario, environment, kết quả và log |
| Package/image test | Xác minh gói cài đặt hoặc image khởi động đúng | Artifact digest, runtime, kết quả smoke test |
| Vulnerability scan | Phát hiện thành phần có lỗ hổng đã biết | Scanner/version, database timestamp, finding và severity |
| Dependency/license scan | Kiểm tra dependency và nghĩa vụ giấy phép | SBOM, policy version, finding và quyết định |
| Static analysis | Tìm lỗi hoặc pattern rủi ro trong mã nguồn | Tool/version, rule set, source revision |
| Performance test | Đo latency, throughput và tài nguyên | Load profile, duration, environment, percentile |
| Policy/compliance check | Đối chiếu quy tắc phát hành | Policy revision, input digest, pass/fail và ngoại lệ |

Không phải dự án nào cũng cần mọi loại kiểm tra ở mọi lần build. Bộ kiểm tra cần dựa trên mức độ quan trọng của dịch vụ, bề mặt tấn công, loại artifact và yêu cầu vận hành.

### 4.2. Phân biệt kiểm tra mã nguồn và kiểm tra artifact

Unit test thường chạy trên mã nguồn hoặc binary trong quá trình build. Các kiểm tra này quan trọng, nhưng không thay thế việc kiểm tra gói cuối cùng. Trong quá trình đóng gói, có thể xảy ra lỗi như thiếu file, sai entrypoint, cấu hình mặc định không phù hợp, dependency bị thay đổi hoặc image chứa thành phần ngoài dự kiến.

Một pipeline nên có nhiều lớp:

1. Kiểm tra source trước hoặc trong build: lint, unit test, static analysis và dependency policy.
2. Build artifact: đóng gói từ commit và dependency đã xác định.
3. Kiểm tra artifact đã tạo: digest, cấu trúc package, image scan, SBOM, signature và smoke test.
4. Kiểm tra triển khai thử: đưa đúng artifact lên môi trường kiểm thử phù hợp và chạy integration/contract/e2e.
5. Kiểm tra trước promote: xác minh artifact digest và bằng chứng đáp ứng policy phát hành.

Nếu test trên artifact A nhưng triển khai artifact B, kết quả test của A không chứng minh B đã được kiểm tra. Vì vậy, pipeline cần ràng buộc report với digest và dùng cùng artifact khi promote.

### 4.3. Nội dung tối thiểu của một test report

Một báo cáo kiểm tra có thể lưu các trường:

- Artifact subject: tên, version, digest.
- Test type và test suite revision.
- Công cụ, phiên bản công cụ và cấu hình rule.
- Thời điểm bắt đầu/kết thúc, môi trường và dependency liên quan.
- Số lượng test hoặc finding theo trạng thái.
- Kết quả tổng thể và liên kết đến log chi tiết.
- Người hoặc service account khởi chạy.
- Ngoại lệ được chấp thuận, người phê duyệt, phạm vi và thời hạn.

Ví dụ:

~~~json
{
  "subject": {
    "name": "payments-api",
    "digest": "sha256:7b2f...a91c"
  },
  "predicate": {
    "test_type": "integration",
    "suite_revision": "tests-19c2a1",
    "tool": "test-runner",
    "tool_version": "4.6.0",
    "environment": "ci-integration",
    "started_at": "2026-12-02T06:20:00Z",
    "finished_at": "2026-12-02T06:23:48Z",
    "counts": {
      "passed": 184,
      "failed": 0,
      "skipped": 3
    },
    "result": "passed",
    "report_uri": "evidence/build-5821/integration-report.html"
  }
}
~~~

Ví dụ này dùng cấu trúc rút gọn để minh họa liên kết giữa test result và digest. Với hệ thống lớn, nên dùng định dạng attestation hoặc report schema có phiên bản để máy có thể xác minh tự động.

### 4.4. Kết quả scan thay đổi theo thời gian

Một artifact có thể không thay đổi nhưng đánh giá lỗ hổng có thể thay đổi khi cơ sở dữ liệu CVE được cập nhật hoặc một lỗ hổng mới được công bố. Vì vậy, báo cáo scan cần ghi thời điểm, phiên bản scanner, nguồn dữ liệu và policy version.

Ví dụ: image được scan hôm qua không có finding mức nghiêm trọng theo cơ sở dữ liệu lúc đó. Hôm nay, một CVE mới được công bố cho thư viện bên trong image. Digest vẫn như cũ nhưng quyết định phát hành có thể thay đổi. Điều này không có nghĩa báo cáo cũ sai; nó phản ánh kiến thức tại thời điểm scan.

Đối với dịch vụ có vòng đời dài, tổ chức có thể đặt lịch rescan artifact đang được triển khai và đánh giá lại rủi ro theo policy hiện hành. Kết quả scan mới nên liên kết đến cùng digest để biết chính xác artifact nào bị ảnh hưởng.

## 5. SBOM và bằng chứng về thành phần phụ thuộc

Software Bill of Materials (SBOM) là danh sách có cấu trúc các thành phần phần mềm được chứa hoặc sử dụng bởi một sản phẩm. SBOM hỗ trợ kiểm kê dependency, xác định phạm vi ảnh hưởng khi có lỗ hổng và kiểm tra nghĩa vụ license.

SBOM có thể chứa:

- Tên và phiên bản package.
- Nhà cung cấp hoặc tác giả nếu có.
- Package URL (PURL) hoặc định danh thành phần.
- Mối quan hệ giữa các thành phần.
- Hash của thành phần khi công cụ hỗ trợ.
- Thông tin license và nguồn dependency.

Hai định dạng phổ biến là SPDX và CycloneDX. Lựa chọn định dạng phụ thuộc công cụ và yêu cầu tích hợp; điều quan trọng là SBOM phản ánh đúng artifact cụ thể.

### 5.1. Gắn SBOM với artifact

SBOM cần chỉ rõ subject hoặc digest của artifact mà nó mô tả. Nếu SBOM được tạo từ lockfile trước khi đóng gói, nó có thể chưa phản ánh đầy đủ các thành phần thực tế trong image cuối cùng, ví dụ package hệ điều hành hoặc file được thêm trong bước build sau. Khi có thể, nên tạo hoặc xác minh SBOM trên artifact đã đóng gói.

~~~mermaid
flowchart LR
    A["Source + lockfile"] --> B["Build"]
    B --> C["Artifact"]
    C --> D["Digest"]
    C --> E["SBOM"]
    C --> F["Test và scan"]
    D --> G["Release evidence"]
    E --> G
    F --> G
    G --> H["Policy phát hành"]
~~~

SBOM không phải chứng nhận rằng phần mềm không có lỗ hổng. Nó là danh mục thành phần để các công cụ khác đối chiếu với vulnerability database, license policy và danh sách thành phần bị cấm.

### 5.2. Sử dụng SBOM khi có sự cố bảo mật

Khi một thư viện được xác định có lỗ hổng, đội ngũ có thể tra cứu SBOM để:

1. Tìm artifact nào chứa package bị ảnh hưởng.
2. Xác định phiên bản và đường phụ thuộc.
3. Xác định service hoặc môi trường đang triển khai artifact đó.
4. Đánh giá liệu thành phần có được sử dụng trong luồng dễ bị khai thác hay không.
5. Lập kế hoạch nâng cấp, rebuild, retest và phát hành bản thay thế.

Nếu SBOM không được liên kết với digest hoặc không được cập nhật theo từng artifact, việc tìm kiếm có thể trả về kết quả sai hoặc bỏ sót gói đang chạy.

## 6. Chữ ký số và attestation

Digest giúp kiểm tra nội dung, còn chữ ký số giúp xác minh dữ liệu được ký bởi một danh tính có thể kiểm tra. Attestation là một tuyên bố có cấu trúc về một đối tượng, chẳng hạn nguồn gốc build, kết quả test hoặc SBOM. Attestation thường chỉ rõ subject và thông tin được khẳng định về subject đó.

### 6.1. Chữ ký artifact

Quy trình ký thường gồm:

1. Builder hoàn tất artifact và tính digest.
2. Danh tính ký được cấp quyền theo chính sách.
3. Công cụ ký tạo chữ ký liên kết với digest hoặc tham chiếu artifact.
4. Chữ ký và metadata được lưu trong registry hoặc hệ thống lưu trữ bằng chứng.
5. Pipeline triển khai xác minh chữ ký và danh tính ký trước khi cho phép sử dụng artifact.

Chữ ký cần được xác minh bằng trust root hoặc danh sách danh tính được tổ chức chấp nhận. Chỉ kiểm tra “có chữ ký” là chưa đủ; phải xác minh chữ ký hợp lệ, danh tính ký đúng, phạm vi ký phù hợp và artifact subject khớp digest sẽ triển khai.

### 6.2. Attestation về build và kiểm tra

Có thể tạo nhiều attestation cho cùng một artifact:

- Build provenance: mô tả nguồn và cách tạo artifact.
- Test attestation: ghi kết quả test gắn với artifact.
- SBOM attestation: gắn danh sách thành phần với artifact.
- Policy attestation: ghi kết quả đánh giá theo một bộ policy cụ thể.

Các hệ sinh thái như in-toto và SLSA cung cấp mô hình, định dạng hoặc khung thực hành để mô tả và kiểm tra chuỗi cung ứng phần mềm. Khi áp dụng, cần chọn mức phù hợp với hệ thống build, khả năng bảo vệ builder và yêu cầu tổ chức. Không nên tự nhận một mức SLSA hoặc tuyên bố tuân thủ chỉ vì đã xuất một file provenance; cần đáp ứng đầy đủ các yêu cầu của mức tương ứng.

### 6.3. Quản lý khóa và danh tính ký

Khóa ký là tài sản nhạy cảm. Nếu khóa bị lộ, kẻ tấn công có thể tạo chữ ký giả được chấp nhận bởi hệ thống tin cậy.

Các biện pháp thường dùng:

- Lưu khóa trong KMS, HSM hoặc dịch vụ ký được quản lý, không lưu trong repository.
- Giới hạn service account nào được yêu cầu ký.
- Tách quyền publish artifact, ký và promote khi mô hình rủi ro yêu cầu.
- Ghi audit cho thao tác ký và thay đổi trust policy.
- Có kế hoạch xoay vòng, thu hồi và xử lý khóa bị xâm phạm.
- Cân nhắc keyless signing dựa trên danh tính workload/OIDC khi hệ sinh thái hỗ trợ, đồng thời xác minh issuer, subject và điều kiện workflow.

Chữ ký không thay thế kiểm tra nguồn gốc. Nó chứng minh một danh tính đã ký dữ liệu; policy của hệ thống nhận phải quyết định danh tính và điều kiện đó có được tin cậy hay không.

## 7. Tổ chức kho lưu bằng chứng

Artifact và bằng chứng thường được lưu ở nhiều hệ thống: container registry, package registry, CI, test platform, vulnerability scanner, artifact repository và hệ thống quản lý phát hành. Nếu các hệ thống không chia sẻ định danh, đội ngũ phải ghép dữ liệu thủ công.

Nên có một release evidence record làm điểm liên kết đến:

- Artifact URI và digest.
- Source commit và build run.
- Provenance/attestation.
- SBOM.
- Test reports và scan reports.
- Chữ ký cùng danh tính ký.
- Approval record và policy decision.
- Deployment ID, môi trường và trạng thái rollout.

### 7.1. Quy tắc lưu trữ và bảo vệ

- Lưu artifact và evidence theo retention policy phù hợp với vòng đời sản phẩm, yêu cầu audit và khả năng điều tra.
- Dùng quyền truy cập theo vai trò; người dùng đọc report không nhất thiết cần quyền xóa artifact.
- Bật versioning, immutable retention hoặc cơ chế chống sửa/xóa trái phép nếu hệ thống hỗ trợ.
- Ghi audit cho upload, download, delete, overwrite, ký và thay đổi policy.
- Sao lưu metadata và kiểm tra khả năng khôi phục.
- Không lưu secret, token hoặc dữ liệu nhạy cảm không cần thiết trong report.
- Đặt giới hạn kích thước và chính sách lưu log chi tiết; giữ lại summary cùng liên kết đến dữ liệu đầy đủ.

Không nhất thiết phải lưu mọi log thô vô thời hạn. Tuy nhiên, release record cần giữ các định danh và kết quả cốt lõi đủ lâu để hỗ trợ điều tra, kiểm toán và tái lập quyết định phát hành.

### 7.2. Không ghi đè artifact đã phát hành

Nếu cùng tag hoặc version có thể bị publish lại với nội dung khác, người vận hành không thể biết môi trường đang dùng bản nào chỉ dựa vào tag. Nên áp dụng quy tắc version bất biến cho artifact đã phát hành, hoặc luôn triển khai theo digest và lưu rõ lịch sử ánh xạ version → digest.

Khi cần phát hành bản sửa, tạo version hoặc digest mới. Không âm thầm thay bytes dưới một định danh mà hệ thống downstream đã dùng làm căn cứ kiểm tra.

## 8. Đưa bằng chứng vào cổng kiểm soát CI/CD

CI/CD nên tự động thu thập và xác minh bằng chứng thay vì yêu cầu người phát hành tổng hợp thủ công. Một luồng tham khảo:

~~~mermaid
flowchart TD
    A["Commit được chấp nhận"] --> B["CI kiểm tra source"]
    B --> C["Build artifact"]
    C --> D["Tính digest và publish"]
    D --> E["Tạo provenance và SBOM"]
    E --> F["Test / scan đúng artifact"]
    F --> G["Ký artifact và attestations"]
    G --> H["Đối chiếu policy phát hành"]
    H --> I{"Bằng chứng hợp lệ?"}
    I -->|Có| J["Promote cùng digest"]
    I -->|Không| K["Chặn phát hành và tạo báo cáo"]
    J --> L["Triển khai lên môi trường đích"]
    L --> M["Xác minh runtime và lưu deployment evidence"]
~~~

### 8.1. Các điều kiện policy nên kiểm tra

Trước khi promote, policy engine hoặc pipeline có thể xác minh:

1. Digest artifact tồn tại và khớp với release record.
2. Provenance có chữ ký hợp lệ và builder thuộc danh sách được phép.
3. Repository, commit và workflow đáp ứng quy tắc phát hành.
4. Test report tham chiếu đúng digest và đạt tiêu chí bắt buộc.
5. SBOM tồn tại, có định dạng hợp lệ và không thiếu metadata quan trọng.
6. Vulnerability findings không vượt ngưỡng; ngoại lệ có người duyệt, lý do và thời hạn.
7. Chữ ký artifact hợp lệ và danh tính ký được chấp nhận.
8. Artifact chưa bị thu hồi hoặc đánh dấu không còn được phép triển khai.
9. Release được phê duyệt cho đúng môi trường và phạm vi.

Policy cần xác định rõ điều gì là bắt buộc, điều gì là cảnh báo và điều gì cần phê duyệt ngoại lệ. Không nên chỉ dựa vào một điểm số tổng hợp mà bỏ qua loại finding, mức độ khai thác, phạm vi ảnh hưởng và khả năng giảm thiểu.

### 8.2. Xử lý ngoại lệ có kiểm soát

Đôi khi một finding chưa thể khắc phục ngay hoặc một test không thể chạy trong môi trường CI. Nếu tổ chức cho phép ngoại lệ, cần ghi:

- Finding hoặc yêu cầu nào được miễn.
- Artifact digest và môi trường áp dụng.
- Lý do và đánh giá rủi ro.
- Biện pháp giảm thiểu.
- Người hoặc vai trò phê duyệt.
- Thời điểm bắt đầu và hết hạn.
- Điều kiện buộc phải đánh giá lại.

Ngoại lệ phải có phạm vi hẹp. Một phê duyệt cho artifact A không nên tự động áp dụng cho artifact B hoặc cho một version mới có thành phần khác.

## 9. Ví dụ điều tra: image trong production khác image đã kiểm thử

Giả sử pipeline báo rằng payments-api phiên bản 2.8.0 đã vượt qua unit test, integration test và vulnerability scan. Sau khi triển khai production, đội vận hành phát hiện image đang chạy có hành vi khác với image trong staging.

Nếu chỉ lưu tag 2.8.0, đội ngũ không thể xác định ngay hai môi trường có dùng cùng bytes hay không. Nếu release record lưu digest:

| Bằng chứng | Staging | Production |
|---|---|---|
| Artifact tag | 2.8.0 | 2.8.0 |
| Artifact digest | sha256:7b2f...a91c | sha256:91e0...c702 |
| Build run | build-5821 | Không xác định |
| Test evidence | Tham chiếu digest 7b2f...a91c | Không có report khớp digest |

Hai digest khác nhau cho thấy hai môi trường không chạy cùng một artifact dù tag giống nhau. Đội ngũ nên dừng promote tiếp, xác minh nguồn image production, kiểm tra registry audit và pipeline log, sau đó triển khai lại digest đã được xác minh theo quy trình phục hồi.

Nếu có provenance và chữ ký, đội ngũ có thể kiểm tra image production có được tạo bởi builder được phép hay không. Nếu có test attestation, có thể xác nhận báo cáo test chỉ áp dụng cho digest staging. Các bằng chứng này giúp khoanh vùng nguyên nhân, nhưng vẫn cần kiểm tra quyền truy cập registry, lịch sử publish và trạng thái runtime để xác định cách image không mong muốn được đưa vào production.

## 10. Các lỗi thường gặp khi quản lý bằng chứng artifact

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ lưu tag, không lưu digest | Không xác định chính xác nội dung đã kiểm thử hoặc triển khai | Lưu và triển khai theo digest |
| Test report không có artifact subject | Không biết report áp dụng cho gói nào | Gắn report với digest và suite revision |
| Build lại khi promote môi trường | Mỗi môi trường có thể nhận bytes khác nhau | Build một lần, promote cùng artifact |
| Provenance được nhập thủ công | Metadata có thể sai hoặc bị làm giả | Sinh tự động từ builder có kiểm soát |
| SBOM tạo từ nguồn nhưng không đối chiếu image cuối | Thiếu package được thêm trong quá trình đóng gói | Tạo/xác minh SBOM trên artifact cuối |
| Chỉ kiểm tra chữ ký tồn tại | Chữ ký từ danh tính không đáng tin vẫn có thể được chấp nhận | Xác minh trust root, signer identity, policy và subject digest |
| Scan report không ghi thời điểm/database | Không giải thích được vì sao finding thay đổi | Lưu scanner, database timestamp và policy revision |
| Registry cho ghi đè version | Artifact đã phát hành có thể đổi nội dung | Áp dụng immutable version và audit |
| Evidence bị xóa cùng job CI | Không còn dữ liệu điều tra sau phát hành | Lưu report và attestation vào kho có retention |
| Ngoại lệ không có thời hạn | Rủi ro tạm thời trở thành vĩnh viễn | Ghi owner, expiry và điều kiện đánh giá lại |

## 11. Checklist giữ bằng chứng trước khi phát hành

### Danh tính và nguồn gốc

- [ ] Artifact có tên, version, loại và digest rõ ràng.
- [ ] Digest được tính hoặc xác minh sau khi đóng gói.
- [ ] Source repository và commit được ghi nhận.
- [ ] Builder identity, workflow và build run ID được lưu.
- [ ] Dependency, lockfile và base image quan trọng có định danh phiên bản.
- [ ] Provenance được tạo tự động và có thể xác minh.

### Kết quả kiểm tra

- [ ] Test report tham chiếu đúng artifact digest.
- [ ] Test suite, công cụ và phiên bản được ghi nhận.
- [ ] Các kiểm tra bắt buộc đã chạy và đạt policy.
- [ ] Scan report lưu scanner version, database timestamp và findings.
- [ ] SBOM phản ánh artifact được phát hành.
- [ ] Ngoại lệ có phạm vi, lý do, approver và thời hạn.

### Toàn vẹn và tin cậy

- [ ] Chữ ký artifact/attestation hợp lệ.
- [ ] Danh tính ký và builder thuộc chính sách tin cậy.
- [ ] Artifact chưa bị thu hồi hoặc thay thế.
- [ ] Registry có quyền truy cập, retention và audit phù hợp.
- [ ] Artifact được promote bằng cùng digest qua các môi trường.

### Triển khai và lưu trữ

- [ ] Release record liên kết artifact, provenance, test, SBOM và approval.
- [ ] Deployment record lưu digest thực tế đang chạy.
- [ ] Evidence được lưu đủ lâu theo yêu cầu vận hành và audit.
- [ ] Có thể truy xuất report khi pipeline hoặc job build đã kết thúc.

## 12. Đo lường chất lượng quản lý bằng chứng

Có thể đánh giá quy trình qua các chỉ số và câu hỏi:

| Chỉ số/câu hỏi | Ý nghĩa |
|---|---|
| Tỷ lệ release có provenance hợp lệ | Mức độ bao phủ bằng chứng nguồn gốc |
| Tỷ lệ artifact có SBOM gắn digest | Khả năng kiểm kê thành phần thực tế |
| Tỷ lệ test report gắn đúng digest | Mức độ tin cậy của bằng chứng kiểm tra |
| Tỷ lệ deploy dùng digest đã được phê duyệt | Khả năng bảo đảm artifact được kiểm thử cũng là artifact được chạy |
| Thời gian truy ra artifact bị ảnh hưởng bởi CVE | Hiệu quả sử dụng SBOM và inventory |
| Tỷ lệ bằng chứng còn truy cập được sau thời hạn lưu | Độ bền của quy trình lưu trữ |
| Số lần phát hiện tag bị ghi đè hoặc digest lệch | Mức độ kiểm soát tính bất biến |

Không nên tối ưu tỷ lệ pass bằng cách giảm phạm vi kiểm tra hoặc bỏ qua finding. Một quy trình trưởng thành cần vừa có bằng chứng đầy đủ, vừa có tiêu chí rõ ràng để xử lý rủi ro và ngoại lệ.

## 13. Kết luận

Để một gói triển khai đáng tin cậy và có thể truy vết, cần giữ được mối liên hệ giữa artifact digest, mã nguồn, builder, dependency, provenance, SBOM, test report, chữ ký và quyết định phát hành. Mỗi bằng chứng phải chỉ rõ nó áp dụng cho artifact nào, được tạo khi nào, bởi công cụ hoặc danh tính nào và theo chính sách nào.

Khi CI/CD tự động tạo, ký, lưu và xác minh bằng chứng, đội ngũ có thể promote cùng một artifact qua các môi trường, phát hiện thay đổi ngoài dự kiến và điều tra nhanh hơn khi có sự cố. Bằng chứng không tự bảo đảm phần mềm không có lỗi; nó cung cấp cơ sở đáng tin cậy để đánh giá, quyết định và phục hồi trong toàn bộ vòng đời triển khai.
