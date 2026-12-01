# Cung cấp quy trình build, test và phát hành artifact có thể tái sử dụng

## Tạo ra artifact đáng tin cậy từ mã nguồn

Trong một Internal Developer Platform (IDP), lập trình viên cần một con đường nhất quán để biến thay đổi mã nguồn thành phần mềm có thể triển khai. Quy trình này thường bắt đầu từ commit trong repository, chạy build và kiểm thử, tạo artifact, kiểm tra bảo mật, lưu artifact vào registry rồi phát hành một phiên bản có thể được triển khai ở các môi trường khác nhau.

Artifact có thể là container image, package thư viện, binary, bundle frontend, chart triển khai hoặc một gói có thể cài đặt. Điểm quan trọng là artifact phải được tạo theo quy trình có thể kiểm chứng, có định danh rõ ràng và có thể tái sử dụng mà không phải build lại cho từng môi trường.

Một quy trình build, test và phát hành tốt giúp:

- Chuẩn hóa cách các nhóm tạo artifact từ mã nguồn.
- Phát hiện lỗi chức năng, cấu hình và bảo mật trước khi phát hành.
- Xác định chính xác artifact được tạo từ commit, dependency và toolchain nào.
- Lưu artifact ở nơi có kiểm soát quyền và vòng đời.
- Dùng cùng artifact đã kiểm tra để triển khai qua development, staging và production.
- Cung cấp bằng chứng để quyết định promote, tạm dừng hoặc thu hồi phiên bản.
- Giảm thời gian tự thiết lập pipeline và công cụ cho từng nhóm.

Trong IDP, đội nền tảng cung cấp các thành phần dùng chung như pipeline template, build runner, test service, artifact registry, signing service, policy gate và release API. Nhóm phát triển vẫn sở hữu mã nguồn và chất lượng ứng dụng; Platform giúp quy trình giao hàng có thể lặp lại, quan sát được và đáp ứng guardrail của tổ chức.

## Phân biệt build, test, artifact và release

Các bước trong quy trình có mục đích riêng và cần được liên kết bằng metadata.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Source revision | Phiên bản mã nguồn được chọn để build | Git commit `a1b2c3d4` |
| Build | Quá trình biến mã nguồn và dependency thành đầu ra | CI run `build-4812` |
| Test | Hoạt động xác minh chất lượng và hành vi của mã hoặc artifact | Unit, integration, smoke test |
| Artifact | Đầu ra có thể lưu trữ và sử dụng lại | Image digest, JAR, npm package |
| Artifact metadata | Thông tin mô tả nguồn gốc và nội dung artifact | Commit, build ID, SBOM, provenance |
| Release | Quyết định và bản ghi đưa artifact vào một kênh phát hành | `orders-api 2.8.0` |
| Promotion | Chuyển cùng artifact tới môi trường hoặc giai đoạn tiếp theo | Staging sang production |
| Deployment | Đưa artifact cùng cấu hình vào một môi trường | Deploy digest lên Kubernetes |

Build thành công không đồng nghĩa ứng dụng đã được phát hành. Artifact được tạo ra có thể chưa vượt qua kiểm tra bảo mật, chưa được phê duyệt hoặc chưa được đưa vào release. Tương tự, release được tạo không có nghĩa đã triển khai thành công. Mỗi bước cần có trạng thái và bằng chứng riêng.

### Artifact khác với mã nguồn và cấu hình môi trường

Mã nguồn mô tả cách phần mềm được phát triển. Artifact là đầu ra đã được build và đóng gói. Cấu hình môi trường xác định cách artifact hoạt động khi chạy, chẳng hạn endpoint database, giới hạn tài nguyên, số replica hoặc secret reference.

Thông thường, artifact ứng dụng nên giữ nguyên giữa các môi trường. Cấu hình được cung cấp riêng theo môi trường thông qua biến môi trường, config store, secret manager hoặc manifest triển khai. Nếu mỗi môi trường build lại từ source với cấu hình khác nhau, nhóm có thể vô tình phát hành các artifact khác nhau dù nghĩ rằng đang promote cùng một phiên bản.

### Phân biệt version, tag và digest

Version như `2.8.0` giúp con người hiểu một bản phát hành. Tag như `stable` hoặc `2.8.0` là nhãn tham chiếu tới artifact trong registry và có thể được thay đổi tùy chính sách. Digest là định danh nội dung dựa trên hash, giúp xác định chính xác artifact.

Ví dụ:

```text
Repository: registry.example.com/commerce/orders-api
Version:    2.8.0
Tag:        registry.example.com/commerce/orders-api:2.8.0
Digest:     registry.example.com/commerce/orders-api@sha256:8b7f...
Commit:     a1b2c3d4e5f6
Build:      build-4812
```

Tag thuận tiện cho người dùng, còn digest phù hợp làm tham chiếu bất biến trong deployment và promotion. Một tag có thể trỏ sang digest khác nếu registry cho phép ghi đè; vì vậy, không nên dùng tag mutable làm bằng chứng duy nhất về nội dung đang chạy.

## Quy trình giao hàng từ commit tới artifact

### Các giai đoạn chính

Một pipeline tiêu chuẩn có thể gồm:

1. Nhận sự kiện từ pull request, merge hoặc tag phát hành.
2. Xác minh nguồn, commit và quyền chạy pipeline.
3. Chuẩn bị môi trường build và dependency đã khóa phiên bản.
4. Chạy kiểm tra nhanh như format, lint, type check và unit test.
5. Build artifact trong môi trường cô lập.
6. Chạy kiểm thử trên artifact hoặc package đã tạo.
7. Quét dependency, mã nguồn, container và cấu hình.
8. Tạo SBOM, provenance và chữ ký theo yêu cầu.
9. Đẩy artifact cùng metadata vào registry.
10. Đánh giá release gate và công bố phiên bản.

Các bước có thể được tối ưu hoặc chạy song song khi không phụ thuộc lẫn nhau. Ví dụ, secret scan và kiểm tra license có thể chạy song song với một số unit test. Tuy nhiên, artifact chỉ nên được publish vào kênh được tin cậy sau khi các gate bắt buộc đạt.

```mermaid
flowchart TD
    A[Commit hoặc tag trong Git] --> B[Xác minh nguồn và quyền]
    B --> C[Chuẩn bị toolchain và dependency]
    C --> D[Lint, type check và unit test]
    D --> E[Build artifact]
    E --> F[Test trên artifact]
    F --> G[Security và policy scan]
    G --> H[Tạo SBOM và provenance]
    H --> I[Ký artifact / attestation]
    I --> J[Publish vào artifact registry]
    J --> K[Release gate]
    K --> L[Phát hành và promote cùng digest]
    K --> M[Chặn, sửa lỗi hoặc đánh giá lại]
```

### Pipeline template trong Internal Developer Platform

Platform có thể cung cấp pipeline template theo loại workload: service web, worker, thư viện, frontend hoặc job dữ liệu. Mỗi template đóng gói các bước và cấu hình mặc định đã được kiểm chứng, đồng thời cho phép nhóm khai báo những tham số cần thiết như runtime, build command, test command và loại artifact.

Một pipeline template nên có hợp đồng rõ:

- Đầu vào: repository, service ID, runtime, build profile và yêu cầu kiểm tra.
- Đầu ra: artifact reference, digest, build metadata, test report và provenance.
- Điều kiện thành công: những test và policy gate bắt buộc.
- Điều kiện thất bại: mã lỗi, log, bước gây lỗi và hướng xử lý.
- Quyền: danh tính pipeline, quyền đọc source, ghi registry và ký artifact.
- Vòng đời: phiên bản template, hỗ trợ, deprecation và migration.

Nhóm có thể tùy biến các bước nghiệp vụ qua extension point được hỗ trợ. Các bước bảo vệ bắt buộc như secret scanning, xác minh nguồn artifact hoặc kiểm tra chữ ký không nên bị loại bỏ chỉ bằng một biến cấu hình của repository.

## Build có thể tái lập và môi trường thực thi an toàn

### Khóa toolchain và dependency

Kết quả build phụ thuộc vào compiler, runtime, package manager, dependency và cấu hình build. Nếu các thành phần này thay đổi theo thời gian, cùng một commit có thể tạo ra artifact khác nhau.

Để tăng khả năng tái lập:

- Khóa phiên bản runtime và build tool.
- Dùng lockfile hoặc cơ chế khóa dependency tương đương.
- Ghi lại phiên bản image của build runner.
- Kiểm soát registry và nguồn package được phép.
- Hạn chế dependency tải động không có version hoặc checksum.
- Ghi lại tham số build và biến môi trường ảnh hưởng tới kết quả.
- Tránh phụ thuộc vào file, cache hoặc cấu hình chỉ tồn tại trên máy cá nhân.

Ví dụ, một dự án Node.js nên dùng lockfile và `npm ci` trong CI thay vì cài dependency theo trạng thái không xác định. Dự án Java cần khóa phiên bản JDK và plugin build. Dự án Go cần xác định toolchain và module dependency phù hợp.

Khả năng tái lập không có nghĩa mọi lần build bắt buộc tạo ra byte giống hệt trong mọi môi trường. Một số artifact có timestamp, metadata hoặc thành phần phụ thuộc nền tảng. Tuy nhiên, quy trình nên xác định rõ yếu tố nào ảnh hưởng đến kết quả và lưu đủ metadata để giải thích khác biệt.

### Build cô lập

Build script và dependency có thể thực thi mã. Vì vậy, runner cần được cô lập theo repository và job, với quyền tối thiểu. Một runner dùng chung có quyền ghi production registry hoặc truy cập secret rộng có thể trở thành điểm tấn công nếu build script bị sửa.

Các biện pháp nên áp dụng:

- Workspace riêng cho mỗi job và dọn dẹp sau khi hoàn tất.
- Runner/container image được duy trì và cập nhật bảo mật.
- Không chạy pull request từ fork với secret có quyền cao.
- Giới hạn network egress khi build không cần truy cập rộng.
- Tách quyền build, publish, sign và deploy.
- Cấp credential ngắn hạn hoặc workload identity.
- Giới hạn CPU, memory, thời gian và dung lượng workspace.
- Không dùng cache có thể bị ghi bởi job không tin cậy rồi đọc bởi job phát hành đặc quyền.

Một mô hình an toàn có thể chạy build và test từ PR bằng quyền đọc source, sau đó chỉ cho phép job publish/sign chạy trên commit đã merge vào nhánh được bảo vệ. Cách phân tách này giảm nguy cơ mã không tin cậy lấy được credential phát hành.

### Quản lý cache

Cache dependency và build output có thể giảm đáng kể thời gian pipeline. Tuy nhiên, cache là dữ liệu có thể ảnh hưởng kết quả build. Nếu cache bị làm bẩn hoặc được chia sẻ sai phạm vi, pipeline có thể sử dụng package hoặc file không mong muốn.

Nên:

- Phân vùng cache theo project, runtime và mức độ tin cậy.
- Dùng cache key có liên quan tới lockfile hoặc toolchain.
- Không chia sẻ cache ghi được từ PR không tin cậy sang job phát hành đặc quyền.
- Có chính sách hết hạn và xóa cache lỗi thời.
- Cho phép build sạch để kiểm tra khi cần.
- Đo thời gian tiết kiệm và tỷ lệ cache hit để tránh tối ưu không có giá trị.

Cache là tối ưu hiệu năng, không phải nguồn sự thật cho dependency hoặc artifact. Registry và lockfile mới là nơi cần kiểm soát phiên bản và nguồn gốc.

## Kiểm thử ở các lớp phù hợp

### Kiểm tra nhanh trước build

Những kiểm tra rẻ nên chạy sớm để phản hồi nhanh cho lập trình viên:

- Format và lint.
- Type check hoặc static analysis.
- Kiểm tra schema cấu hình.
- Unit test.
- Secret scan và kiểm tra license cơ bản.

Nếu một bước nhanh đã phát hiện lỗi rõ ràng, pipeline có thể dừng trước khi tốn tài nguyên build image hoặc chạy integration environment. Tuy nhiên, kiểm tra nhanh không thay thế những gate cần chạy trên artifact cuối.

### Unit test và integration test

Unit test xác minh logic nhỏ trong ứng dụng. Integration test xác minh tương tác giữa các thành phần như database, cache, queue hoặc API phụ trợ.

Với IDP, Platform có thể cung cấp service container hoặc dependency ephemeral để các nhóm chạy integration test theo cách thống nhất. Mỗi job nên có database/schema riêng hoặc tên tài nguyên duy nhất để test song song không ghi đè dữ liệu.

Integration test cần có timeout, cleanup và dữ liệu thử nghiệm có thể tái tạo. Không dùng tài khoản production hoặc dữ liệu thật trong pipeline thông thường.

### Contract test và kiểm thử tương thích

Khi một service gọi API của service khác, contract test giúp xác minh consumer và provider hiểu cùng một hợp đồng. Đây là cách phát hiện thay đổi API có thể làm hỏng tích hợp trước khi triển khai.

Với thư viện, cần kiểm tra package được tạo có thể được consumer cài đặt và sử dụng. Với container image, cần kiểm tra entrypoint, port, health endpoint và quyền chạy. Với chart hoặc manifest, cần kiểm tra schema và policy của cấu hình được sinh ra.

### Kiểm thử artifact sau khi build

Một số lỗi chỉ xuất hiện trong artifact đóng gói, chẳng hạn thiếu file, sai entrypoint, dependency không được đưa vào image hoặc quyền file không phù hợp. Vì vậy, nên chạy test hoặc smoke test trên chính artifact đã tạo.

Ví dụ với container image:

1. Pull image theo digest.
2. Khởi động container trong môi trường thử nghiệm.
3. Kiểm tra process, port và health endpoint.
4. Gửi một request cơ bản.
5. Xác minh log không chứa secret.
6. Dừng và xóa container cùng network test.

Không nên chỉ chạy test trên source tree rồi giả định image được đóng gói đúng. Artifact cuối là thứ sẽ được triển khai, nên cần kiểm tra nó.

### Test theo mức rủi ro

Không phải mọi service đều cần cùng một tập test. Một thư viện dùng chung có thể cần kiểm tra API compatibility và package install. Một API xử lý giao dịch cần integration test với database và contract test. Một worker bất đồng bộ cần test retry, idempotency và message schema.

Hãy xác định test bắt buộc theo loại artifact và criticality của service. Pipeline template có thể cung cấp baseline chung, còn nhóm bổ sung test nghiệp vụ phù hợp. Không nên biến một checklist chung thành lý do chạy những test không liên quan hoặc không có tiêu chí đạt rõ ràng.

## Kiểm tra bảo mật và chất lượng chuỗi cung ứng

### Dependency và lỗ hổng đã biết

Dependency scan so sánh package được sử dụng với dữ liệu lỗ hổng và chính sách tổ chức. Kết quả cần chỉ ra package, phiên bản, mức độ nghiêm trọng, đường phụ thuộc và phương án cập nhật.

Không phải mọi phát hiện đều có cùng mức xử lý. Policy có thể chặn lỗ hổng nghiêm trọng có exploit hoặc ảnh hưởng trực tiếp, trong khi cảnh báo mức thấp cần được theo dõi và có thời hạn xử lý. Quy tắc cần được công bố để nhóm hiểu vì sao pipeline bị chặn.

### Secret scanning

Secret scan tìm credential hoặc token vô tình được commit hoặc đóng gói vào artifact. Nếu phát hiện secret thật, cần coi credential đó có thể đã bị lộ: thu hồi hoặc xoay vòng theo quy trình, xác định phạm vi sử dụng và kiểm tra log/registry có chứa giá trị hay không.

Không nên chỉ xóa chuỗi secret khỏi commit mới rồi tiếp tục. Credential có thể còn trong lịch sử Git, build log hoặc artifact cũ. Quy trình xử lý cần phối hợp với hệ thống cấp secret và chính sách lưu trữ.

### Container và cấu hình hạ tầng

Nếu artifact là container image, cần kiểm tra base image, package hệ điều hành, user chạy container, capability, quyền filesystem và metadata image. Nếu pipeline tạo Terraform, Helm hoặc Kubernetes manifest, cần chạy schema validation và policy-as-code trên output cuối.

Một cấu hình hợp lệ về cú pháp vẫn có thể không an toàn. Ví dụ, container có thể chạy privileged, ingress có thể mở public mà không có TLS hoặc workload có thể thiếu resource limit. Policy cần đánh giá nội dung sau khi template và biến môi trường đã được áp dụng.

### SBOM

Software Bill of Materials (SBOM) mô tả thành phần phần mềm có trong artifact, chẳng hạn package, phiên bản và quan hệ phụ thuộc. SBOM giúp:

- Xác định artifact có chứa package bị ảnh hưởng khi xuất hiện lỗ hổng mới.
- Hỗ trợ đánh giá license và nguồn gốc dependency.
- Liên kết thành phần với artifact cụ thể.
- Cung cấp dữ liệu cho inventory và quy trình phản ứng bảo mật.

SBOM cần gắn với digest hoặc định danh artifact để tránh nhầm lẫn khi image tag thay đổi. Có thể dùng định dạng chuẩn như SPDX hoặc CycloneDX tùy hệ sinh thái. SBOM chỉ phản ánh chất lượng của dữ liệu thu thập và công cụ tạo; nó không tự chứng minh artifact an toàn.

### Provenance và attestations

Provenance mô tả artifact được tạo từ source nào, builder nào, quy trình nào và tham số nào. Attestation là bản ghi có cấu trúc được tạo hoặc ký bởi một thành phần đáng tin cậy để chứng minh một thuộc tính, chẳng hạn build đã chạy từ commit cụ thể hoặc artifact đã qua một policy gate.

Để provenance hữu ích, cần:

- Xác định builder identity và pipeline run.
- Liên kết source repository và commit SHA.
- Ghi build parameters và toolchain quan trọng.
- Gắn provenance với artifact digest.
- Bảo vệ việc tạo và ký metadata.
- Xác minh provenance trước khi promote hoặc deploy nếu policy yêu cầu.

Không nên tin provenance chỉ vì file JSON có trường `verified: true`. Consumer cần xác minh chữ ký, issuer, builder identity, subject digest và policy được chấp nhận.

### Ký artifact

Ký artifact giúp consumer kiểm tra artifact có được phát hành bởi một danh tính được tin cậy và nội dung có bị thay đổi sau khi ký hay không. Quy trình ký cần bảo vệ khóa hoặc dùng signing service có kiểm soát quyền. Không nên đặt private signing key trong repository hoặc build variable có thể đọc bởi mọi job.

Có thể tách quyền:

- Build job tạo artifact nhưng không có quyền ký release.
- Verification job kiểm tra test, scan và provenance.
- Signing service chỉ ký digest đáp ứng điều kiện và được gọi từ workflow được bảo vệ.
- Deployment system xác minh chữ ký và policy trước khi triển khai.

Chữ ký không thay thế scan, test hay review. Nó chứng minh nguồn gốc và tính toàn vẹn theo cơ chế ký; nó không tự chứng minh phần mềm không có lỗi.

## Artifact registry và quản lý vòng đời

### Registry là nơi lưu artifact đã được kiểm soát

Artifact registry có thể lưu container image, package, chart, binary hoặc bundle. Một registry tốt cần hỗ trợ:

- Định danh package và version rõ ràng.
- Digest hoặc checksum để xác minh nội dung.
- Phân quyền push, pull, delete và quản trị.
- Metadata, label và liên kết tới build/release.
- Quét bảo mật và lưu kết quả.
- Replication hoặc cache theo region nếu cần.
- Retention, cleanup và chính sách immutable.
- Audit hoạt động publish, pull, delete và thay đổi quyền.

Không nên để mọi developer có quyền ghi vào namespace artifact production. Có thể cho phép build từ branch tạo artifact ở repository hoặc channel thử nghiệm, còn release chính thức chỉ được publish bởi pipeline được bảo vệ.

### Chính sách bất biến

Sau khi artifact được phát hành và dùng làm đầu vào cho deployment, nội dung cần được giữ bất biến. Nếu cùng version hoặc digest reference bị ghi đè, các môi trường có thể chạy nội dung khác nhau dù metadata hiển thị giống nhau.

Một chính sách phổ biến là:

- Artifact version đã phát hành không được ghi đè.
- Deployment tham chiếu digest.
- Mọi thay đổi tạo artifact mới và build record mới.
- Việc xóa artifact đang được sử dụng cần quyền đặc biệt và kiểm tra tham chiếu.
- Retention không xóa artifact còn nằm trong release hoặc deployment được hỗ trợ.

Với nhánh phát triển, registry có thể lưu artifact tạm có TTL ngắn. Với release, artifact được giữ theo chính sách hỗ trợ, kiểm toán và rollback.

### Retention và dọn dẹp

Artifact lưu trữ lâu dài tạo chi phí. Tuy nhiên, xóa quá sớm có thể khiến nhóm không thể rollback hoặc tái tạo môi trường cũ. Chính sách retention nên phân biệt:

- Artifact từ pull request hoặc build không phát hành.
- Snapshot từ nhánh development.
- Release chính thức đang được hỗ trợ.
- Artifact của phiên bản đã ngừng hỗ trợ.
- Artifact cần giữ theo yêu cầu kiểm toán hoặc điều tra sự cố.

Trước khi xóa, registry hoặc Platform nên kiểm tra artifact có còn được deployment hoặc release manifest tham chiếu hay không. Có thể dùng retention period, keep-last-N và pin release. Xóa cần có audit và có thể yêu cầu phê duyệt với artifact quan trọng.

## Phát hành phiên bản và quản lý release

### Versioning theo loại sản phẩm

Với thư viện hoặc API package, Semantic Versioning thường hữu ích: `MAJOR.MINOR.PATCH`, trong đó thay đổi phá vỡ tương thích, bổ sung tương thích và sửa lỗi được phân biệt. Tuy nhiên, không phải mọi artifact đều cần SemVer. Container image cho service nội bộ có thể dùng release number, commit-based version hoặc build metadata, miễn là quy tắc được công bố và không gây nhầm lẫn.

Không nên dùng version number làm định danh nội dung duy nhất. Version cho con người và quy trình release; digest xác định nội dung chính xác.

### Release manifest

Một release có thể gồm nhiều artifact. Release manifest ghi lại tập hợp artifact và metadata cần triển khai cùng nhau. Ví dụ:

```yaml
apiVersion: delivery.example.io/v1
kind: Release
metadata:
  id: commerce-release-2026.12.01
  service: orders-api
spec:
  sourceCommit: a1b2c3d4e5f6
  artifacts:
    - name: orders-api
      type: container
      version: 2.8.0
      digest: sha256:8b7f...
    - name: orders-api-migrations
      type: bundle
      version: 2.8.0
      digest: sha256:42ac...
  evidence:
    sbom: sbom://orders-api/sha256-8b7f
    provenance: attestation://build-4812
    testReport: report://build-4812/tests
  status: READY_FOR_PROMOTION
```

Đây là cấu trúc minh họa. Release manifest giúp ghi nhận artifact nào thuộc cùng một bản phát hành, đặc biệt khi một service cần image, migration bundle, chart hoặc frontend asset. Các tham chiếu cần trỏ tới dữ liệu có thể truy xuất và được bảo vệ quyền truy cập.

### Release channel

Tổ chức có thể có các channel như `snapshot`, `candidate`, `stable` hoặc `long-term-support`. Channel là cách phân loại và phân phối phiên bản, không nên được dùng để thay đổi nội dung artifact. Một artifact có thể được gắn thêm metadata hoặc được promote qua channel mà vẫn giữ nguyên digest.

Khi chuyển từ candidate sang stable, hệ thống cần kiểm tra gate, approval và bằng chứng. Không nên chỉ đổi tag để tạo cảm giác artifact đã được xác minh.

## Promote cùng artifact qua nhiều môi trường

### Build once, promote many

Một quy trình delivery đáng tin cậy thường thực hiện:

1. Build artifact từ commit đã xác định.
2. Chạy test, scan và tạo metadata.
3. Publish artifact bất biến vào registry.
4. Triển khai đúng digest lên development hoặc môi trường kiểm thử.
5. Đánh giá kết quả và promote cùng digest lên staging.
6. Chạy release gate, approval và promote cùng digest lên production.

Mỗi môi trường có thể dùng cấu hình khác nhau, nhưng artifact không bị build lại. Nếu cần build khác do kiến trúc hoặc nền tảng đích khác nhau, phải tạo artifact riêng với metadata và quan hệ rõ ràng, không giả vờ rằng chúng là cùng một artifact.

### Gate giữa các môi trường

Mỗi bước promote có thể yêu cầu các điều kiện khác nhau:

| Chuyển tiếp | Kiểm tra thường gặp |
|---|---|
| Build → Development | Build/test đạt, artifact được lưu và metadata đầy đủ |
| Development → Staging | Integration test, contract test và policy gate đạt |
| Staging → Production | Smoke/acceptance test, SLO hoặc release criteria, approval và provenance hợp lệ |
| Production → Stable channel | Theo dõi sau rollout, không có điều kiện rollback đang mở và release được xác nhận |

Không phải tổ chức nào cũng cần các gate này giống nhau. Nền tảng nên cho phép cấu hình theo loại service và mức criticality, đồng thời giữ những guardrail bắt buộc.

### Cấu hình môi trường tách biệt

Khi promote cùng artifact, cấu hình được inject theo môi trường. Ví dụ:

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| Database | Local hoặc ephemeral | Sandbox | Managed production |
| External API | Mock/sandbox | Sandbox | Endpoint thật |
| Secret | Dev secret | Staging secret | Production secret |
| Replica | 1 | 2 | Theo capacity và SLO |
| Logging | Debug có giới hạn | Info | Theo policy production |
| Access | Nhóm phát triển | Reviewer/QA | Vai trò vận hành và ứng dụng |

Cấu hình không được đóng gói credential hoặc endpoint production vào image. Secret nên được tham chiếu qua secret manager hoặc workload identity và được cấp ở runtime.

## Rollback và thu hồi release

### Rollback ứng dụng

Rollback thường triển khai lại artifact hoặc release trước đó đã được lưu và xác minh. Vì artifact bất biến, Platform có thể tham chiếu digest cũ và tạo deployment mới dùng digest đó. Cần lưu lịch sử deployment, config revision và lý do rollback.

Rollback không xóa lịch sử lần phát hành lỗi. Nó tạo một thay đổi mới đưa môi trường về phiên bản trước. Audit cần ghi ai hoặc policy nào kích hoạt, artifact đích và kết quả.

### Kiểm tra tương thích dữ liệu

Không phải thay đổi nào cũng rollback an toàn. Database migration có thể đã xóa hoặc chuyển đổi dữ liệu; message schema có thể đã thay đổi; external side effect có thể đã xảy ra.

Nên thiết kế migration theo chiến lược expand-and-contract khi có thể:

1. Mở rộng schema để phiên bản cũ và mới cùng hoạt động.
2. Triển khai code mới tương thích với schema hiện tại.
3. Chuyển traffic và xác minh.
4. Chỉ xóa cột hoặc cấu trúc cũ sau khi không còn consumer sử dụng.

Nếu rollback ứng dụng không an toàn, cần phương án forward fix hoặc phục hồi dữ liệu. Quyết định rollback cần dựa trên runbook và tác động thực tế, không chỉ một nút thao tác.

### Thu hồi artifact bị lỗi hoặc có lỗ hổng

Nếu phát hiện artifact có lỗ hổng nghiêm trọng, Platform có thể đánh dấu artifact bị thu hồi hoặc không còn được phép promote. Cần tìm deployment đang sử dụng digest đó, thông báo owner và đưa ra phiên bản thay thế.

Việc xóa artifact khỏi registry có thể khiến rollback hoặc điều tra không thể thực hiện. Có thể thay vào đó chặn pull/deploy, đánh dấu revoked và giữ artifact trong kho cách ly theo policy. Cách xử lý phụ thuộc mức độ rủi ro, yêu cầu điều tra và khả năng lưu giữ.

## Quan sát và đo lường quy trình delivery

Một pipeline tốt cần cung cấp trạng thái cho người dùng và dữ liệu để đội nền tảng cải tiến.

### Trạng thái pipeline và artifact

Portal hoặc API có thể hiển thị:

- Commit và branch đang được build.
- Build ID và pipeline version.
- Giai đoạn hiện tại và thời gian từng bước.
- Test report, scan result và policy decision.
- Artifact version, registry location và digest.
- SBOM, provenance và chữ ký.
- Release status và môi trường đã được promote.
- Lỗi, log và hành động tiếp theo.

Thông tin nhạy cảm như token, secret, nội dung dữ liệu kiểm thử hoặc log có dữ liệu người dùng cần được lọc và phân quyền. Một developer có thể xem kết quả pipeline của service mình, còn quyền publish hoặc revoke artifact cần được kiểm soát riêng.

### Chỉ số delivery

Các chỉ số thường dùng:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Build duration | Thời gian từ bắt đầu tới hoàn tất build | Tìm bước build chậm và cơ hội cache |
| Pipeline success rate | Tỷ lệ pipeline hoàn tất thành công | Theo dõi độ ổn định của quy trình |
| Test pass rate | Tỷ lệ test đạt | Nhận diện chất lượng thay đổi và độ ổn định test |
| Artifact publication rate | Tỷ lệ build hợp lệ tạo được artifact | Phát hiện lỗi registry hoặc publish |
| Time to artifact | Thời gian từ commit tới artifact có thể dùng | Đo tốc độ phản hồi cho developer |
| Promotion lead time | Thời gian từ artifact sẵn sàng tới môi trường đích | Tìm bottleneck ở approval hoặc release gate |
| Change failure rate | Tỷ lệ thay đổi dẫn tới incident hoặc rollback | Đánh giá chất lượng phát hành |
| Deployment frequency | Tần suất triển khai thành công | Hiểu nhịp delivery của service |
| Rebuild rate | Tỷ lệ phải build lại vì artifact hoặc pipeline lỗi | Phát hiện vấn đề tái lập và môi trường build |
| Artifact traceability | Tỷ lệ deployment truy được về source, build và evidence | Đánh giá khả năng kiểm toán |

Không nên tối ưu một chỉ số riêng lẻ. Build nhanh nhưng test bị bỏ qua có thể làm change failure rate tăng. Pipeline success cao nhưng thời gian chờ approval quá lâu vẫn tạo trải nghiệm delivery chậm. Cần kết hợp thời gian, chất lượng, độ tin cậy và khả năng truy vết.

### DORA metrics trong bối cảnh Platform

Deployment Frequency, Lead Time for Changes, Change Failure Rate và Time to Restore Service có thể giúp đánh giá hiệu quả delivery ở cấp dịch vụ hoặc nhóm. Platform có thể giảm thời gian build và promote bằng cách chuẩn hóa pipeline, nhưng không nên coi việc tăng số lần deploy là mục tiêu duy nhất.

Các metric cần được định nghĩa nhất quán, có phạm vi và cửa sổ thời gian rõ. Không so sánh trực tiếp các service có mô hình phát hành khác nhau nếu chưa xét ngữ cảnh. Hãy dùng dữ liệu để tìm điểm nghẽn và cải thiện hệ thống, không dùng một con số đơn lẻ để xếp hạng nhóm.

## Ví dụ xuyên suốt: build và phát hành `orders-api`

Nhóm `team-commerce` thay đổi logic tính phí giao hàng trong `orders-api`.

**1. Commit và CI:** Lập trình viên mở pull request. Pipeline template xác minh source, chạy lint, type check và unit test. Khi PR được merge vào nhánh được bảo vệ, release pipeline bắt đầu build từ commit `a1b2c3d4e5f6`.

**2. Build:** Runner dùng image toolchain đã khóa phiên bản, cài dependency từ lockfile và build container image. Job ghi nhận build ID `build-4812`, commit, runtime và tham số build.

**3. Test:** Pipeline chạy integration test với database ephemeral, contract test với Catalog API và smoke test trên container image vừa tạo. Test report được liên kết với build record.

**4. Security:** Dependency scan, secret scan và container scan được chạy. SBOM được tạo. Policy kiểm tra base image, user chạy container, nguồn package và cấu hình runtime. Nếu gate đạt, provenance được tạo và signing service ký digest.

**5. Publish:** Image được publish vào registry với version `2.8.0` và digest `sha256:8b7f...`. Registry không cho ghi đè artifact release. Metadata liên kết image với commit, build, test report, SBOM và provenance.

**6. Deploy development và staging:** Platform triển khai cùng digest lên development để nhóm xác minh, sau đó promote digest đó lên staging. Cấu hình database và endpoint thay đổi theo môi trường; image không bị build lại.

**7. Release gate:** Staging smoke test và acceptance test đạt. Release manifest ghi artifact, evidence và trạng thái sẵn sàng. Approver có thẩm quyền cho phép promote production.

**8. Production:** Deployment system xác minh chữ ký và digest, sau đó rollout theo canary. Metric và SLO được theo dõi trong cửa sổ quan sát. Nếu health suy giảm vượt ngưỡng, rollout dừng và nhóm cân nhắc rollback theo runbook.

**9. Truy vết:** Khi cần điều tra, nhóm mở deployment record và lần ngược tới release manifest, digest, build ID, test report, SBOM, provenance và commit. Họ có thể xác định chính xác nội dung đang chạy mà không cần suy luận từ tag.

## Những sai lầm thường gặp

- **Build lại cho từng môi trường**: artifact có thể khác nhau giữa staging và production. Hãy build một lần và promote cùng digest khi phù hợp.
- **Dùng tag mutable làm định danh duy nhất**: tag có thể bị ghi đè. Hãy lưu và triển khai theo digest.
- **Chỉ test source, không test artifact**: lỗi đóng gói hoặc entrypoint có thể bị bỏ sót. Hãy chạy smoke/integration test trên artifact cuối.
- **Dùng runner có quyền quá rộng**: mã từ pull request có thể lấy credential phát hành. Hãy cô lập build và tách quyền publish/sign/deploy.
- **Không khóa dependency và toolchain**: cùng commit có thể tạo kết quả khác nhau. Hãy pin phiên bản và lưu metadata.
- **Chia sẻ cache giữa job không tin cậy và job đặc quyền**: cache có thể bị đầu độc. Hãy phân vùng theo trust boundary.
- **Coi SBOM là bằng chứng an toàn**: SBOM chỉ liệt kê thành phần. Hãy kết hợp scan, policy, provenance và chữ ký.
- **Ký artifact bằng khóa nằm trong repository**: khóa có thể bị lộ. Hãy dùng signing service hoặc cơ chế quản lý khóa phù hợp.
- **Cho phép ghi đè artifact release**: môi trường có thể chạy nội dung khác nhau dưới cùng version. Hãy áp dụng immutability.
- **Xóa artifact không kiểm tra tham chiếu**: rollback và điều tra có thể mất đầu vào. Hãy áp dụng retention và kiểm tra release/deployment.
- **Promote mà không lưu evidence**: khó chứng minh gate nào đã đạt. Hãy liên kết test, scan, approval và provenance.
- **Rollback mà không xét migration**: code cũ có thể không tương thích với dữ liệu mới. Hãy thiết kế migration và phục hồi theo giai đoạn.
- **Tối ưu tốc độ pipeline bằng cách bỏ gate**: tăng rủi ro release. Hãy cải thiện cache, song song hóa và runner thay vì bỏ kiểm soát bắt buộc.

## Checklist xây dựng quy trình build, test và phát hành

- [ ] Pipeline template có hợp đồng đầu vào, đầu ra, quyền và phiên bản rõ ràng.
- [ ] Source revision và builder identity được xác định.
- [ ] Runtime, toolchain và dependency được khóa hoặc ghi nhận.
- [ ] Build chạy trong runner cô lập, quyền tối thiểu và workspace riêng.
- [ ] Cache được phân vùng theo trust boundary và có chính sách hết hạn.
- [ ] Lint, unit, integration, contract và test trên artifact phù hợp với loại service.
- [ ] Dependency, secret, container và cấu hình được scan theo policy.
- [ ] SBOM và provenance được tạo, liên kết với artifact digest.
- [ ] Artifact được ký nếu policy yêu cầu và chữ ký được xác minh ở bước tiêu thụ.
- [ ] Registry có quyền push/pull/delete, audit, immutability và retention.
- [ ] Release manifest ghi đầy đủ artifact và evidence.
- [ ] Promotion dùng cùng digest qua các môi trường khi quy trình cho phép.
- [ ] Cấu hình và secret được cung cấp riêng theo môi trường.
- [ ] Release gate, approval, rollback và thu hồi artifact có quy tắc rõ.
- [ ] Portal hiển thị pipeline state, artifact, evidence, release và môi trường đã promote.
- [ ] Có metric về thời gian, chất lượng, thất bại, traceability và chi phí.

Quy trình build, test và phát hành artifact có thể tái sử dụng giúp mỗi nhóm giao hàng theo một cách nhất quán mà vẫn giữ quyền sở hữu sản phẩm. Khi build có thể tái lập, artifact bất biến, bằng chứng bảo mật được liên kết và promotion dùng cùng digest, Platform giúp giảm sai khác giữa môi trường, tăng khả năng truy vết và tạo nền tảng đáng tin cậy cho việc triển khai phần mềm.
