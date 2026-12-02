# Đối chiếu phiên bản gói với mã nguồn và bằng chứng kiểm thử

Một lần build có thể xuất phát từ commit đúng nhưng vẫn tạo ra gói triển khai không đúng với candidate đã kiểm thử. Ví dụ, pipeline tạo image từ commit A và chạy kiểm thử thành công, sau đó một người build lại từ cùng commit nhưng dùng dependency đã thay đổi, build argument khác hoặc builder khác. Image mới có thể mang cùng nhãn phiên bản, nhưng nội dung và hành vi không còn được bảo đảm giống image đã kiểm thử.

Trước khi triển khai, cần chứng minh mối liên hệ giữa **mã nguồn**, **quá trình build**, **artifact** và **bằng chứng kiểm thử**. Mục tiêu là xác nhận gói sắp được đưa vào môi trường đích chính là gói được tạo từ nguồn đã duyệt, có nguồn gốc truy xuất được, đã vượt qua các kiểm tra bắt buộc và chưa bị thay thế sau kiểm thử.

## 1. Phân biệt mã nguồn, phiên bản và artifact

Các khái niệm này liên quan nhưng đại diện cho những thứ khác nhau:

- **Mã nguồn (source):** nội dung được quản lý trong hệ thống version control, gồm code, build script, manifest dependency và các tài nguyên cần thiết.
- **Commit:** định danh một snapshot cụ thể của repository tại một thời điểm. Commit giúp xác định trạng thái source, nhưng chưa mô tả đầy đủ môi trường và công cụ đã tạo artifact.
- **Version hoặc tag:** nhãn dễ đọc như `4.8.0`, `v4.8.0` hoặc `release-2026-12`. Nhãn giúp con người nhận diện, nhưng có thể bị gán lại nếu quy trình không bảo vệ tính bất biến.
- **Build:** quá trình biến source cùng dependency, compiler, build script và tham số thành đầu ra.
- **Artifact:** gói thực tế được triển khai, chẳng hạn binary, package, container image, chart hoặc bundle tĩnh.
- **Digest hoặc checksum:** giá trị băm được tính từ nội dung artifact để nhận diện chính xác dữ liệu.
- **Build provenance:** thông tin về source, builder, quy trình và đầu vào đã tạo ra artifact.
- **Test evidence:** kết quả kiểm thử gắn với một candidate cụ thể, gồm phạm vi test, phiên bản, môi trường và kết quả.

Một commit không đồng nghĩa với một artifact duy nhất. Cùng source có thể tạo đầu ra khác nhau nếu dependency, compiler, build flag, base image, thời điểm lấy package hoặc biến đầu vào thay đổi. Vì vậy, commit là một phần của danh tính build; digest giúp nhận diện nội dung artifact thực tế.

## 2. Xây dựng chuỗi truy xuất nguồn gốc

Trước khi deploy, cần nối được các bước sau thành một chuỗi có thể kiểm tra:

~~~text
Repository và commit đã duyệt
          |
          v
Build pipeline và builder xác định
          |
          v
Artifact được tạo
          |
          +----> Version / digest
          |
          +----> Build provenance / attestation
          |
          v
Kiểm thử và quét bảo mật trên candidate
          |
          v
Test evidence gắn với đúng digest
          |
          v
Release record và quyết định promotion
          |
          v
Deploy đúng artifact đã kiểm chứng
~~~

Mỗi mắt xích cần có định danh hoặc bằng chứng tương ứng:

| Mắt xích | Thông tin cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Source | Repository, commit SHA, branch/tag, trạng thái working tree | Source nào đã được duyệt? |
| Build | Pipeline run ID, builder, toolchain, build parameters | Ai hoặc hệ thống nào đã tạo artifact, theo quy trình nào? |
| Dependencies | Lockfile, package version, base image digest | Build đã sử dụng những đầu vào nào? |
| Artifact | Tên, version, registry/path, digest | Gói cụ thể nào được tạo? |
| Integrity | Checksum và/hoặc chữ ký | Nội dung có còn nguyên vẹn và có nguồn đáng tin cậy không? |
| Provenance | Attestation về source và build | Artifact có thực sự bắt nguồn từ source/build đã khai báo không? |
| Tests | Test run, suite, môi trường, kết quả, artifact digest | Candidate cụ thể đã vượt qua những kiểm tra nào? |
| Promotion | Môi trường đích, thời điểm, người/quy trình phê duyệt | Candidate nào được phép đi tiếp? |

Nếu thiếu một mắt xích, cần ghi rõ phần nào chưa xác minh được. Không nên suy ra source chỉ từ tên file package hoặc suy ra test evidence từ một commit có cùng mã.

## 3. Xác định source đã được dùng để build

Commit SHA là định danh chính xác hơn tên branch hoặc tag. Branch như `main` và tag như `latest` có thể trỏ đến commit khác ở các thời điểm khác nhau. Release record nên lưu commit SHA đầy đủ và repository cụ thể.

Một số kiểm tra source thường dùng:

~~~bash
git rev-parse HEAD
git status --short
git show --no-patch --format=fuller HEAD
~~~

Các lệnh trên giúp xem commit hiện tại, thay đổi chưa commit và metadata của commit. Nếu build yêu cầu working tree sạch, pipeline cần kiểm tra điều kiện đó trước khi tạo artifact. Nếu quy trình cố ý đưa file được sinh ra hoặc patch vào build, các đầu vào bổ sung phải được ghi nhận trong provenance.

Cần kiểm tra thêm:

- Build được tạo từ repository và commit đã duyệt, không phải một checkout khác.
- Submodule được khóa ở commit xác định.
- Git LFS hoặc tài nguyên ngoài repository đã được tải đúng phiên bản.
- File generated code, schema hoặc asset được tạo từ đầu vào đã ghi nhận.
- Build không âm thầm lấy source từ branch hoặc dependency không cố định.
- Commit không có thay đổi cục bộ ngoài quy trình được phê duyệt.

Tên version trong package metadata có thể được sinh từ tag hoặc pipeline variable. Nó hữu ích để hiển thị, nhưng không thay thế commit SHA và provenance.

## 4. Kiểm tra tính toàn vẹn của artifact

Artifact có thể bị thay đổi khi upload, copy, lưu registry, cache hoặc tải về. Kiểm tra checksum giúp xác nhận nội dung tại hai điểm giống nhau.

Ví dụ với file package:

~~~bash
sha256sum orders-api-4.8.0.tar.gz
~~~

Giá trị SHA-256 cần được so sánh với checksum được tạo và lưu từ nguồn build đáng tin cậy. Nếu checksum được tải cùng artifact từ một vị trí không đáng tin cậy, kẻ thay thế artifact cũng có thể thay checksum; khi đó phép so sánh không chứng minh được nguồn gốc.

Với container image, nên dùng digest bất biến thay cho tag có thể thay đổi. Ví dụ định danh:

~~~text
registry.example.com/orders-api@sha256:abc123... 
~~~

Chuỗi trên chỉ minh họa định dạng. Khi deploy, cần lấy digest thực tế từ registry hoặc build record và dùng đúng digest đó. Tag như `orders-api:4.8.0` thuận tiện cho con người, nhưng registry có thể cho phép tag được trỏ sang image khác. Một tag giống nhau không đảm bảo nội dung giống nhau.

Cần phân biệt:

- **Checksum:** giúp phát hiện nội dung khác với bản tham chiếu.
- **Digital signature:** xác minh artifact hoặc statement được ký bởi danh tính có khóa tương ứng và chưa bị thay đổi sau khi ký.
- **Provenance attestation:** mô tả source và quy trình build đã tạo artifact.
- **SBOM:** liệt kê thành phần phần mềm và dependency có trong artifact.

Các cơ chế này bổ sung cho nhau. Checksum không chứng minh ai tạo artifact. Chữ ký hợp lệ không tự chứng minh source an toàn. Provenance không tự chứng minh ứng dụng không có lỗ hổng. SBOM hỗ trợ nhận diện thành phần nhưng cần kết hợp với kết quả phân tích và chính sách xử lý lỗ hổng.

## 5. Xác minh chữ ký và provenance

Với artifact có ký số, quy trình xác minh cần kiểm tra cả chữ ký lẫn danh tính được phép ký. Tùy hệ thống, danh tính có thể là public key, certificate, workload identity hoặc identity của pipeline.

Một chính sách xác minh cần xác định:

- Ai hoặc pipeline nào được phép tạo chữ ký?
- Khóa hoặc identity nào được tin cậy?
- Chữ ký gắn với digest nào?
- Certificate còn hợp lệ và có đúng identity/issuer mong đợi không?
- Attestation có đến từ builder và workflow được chấp nhận không?
- Provenance có chỉ ra repository, commit và quy trình build đúng không?
- Có policy từ chối artifact không có chữ ký hoặc provenance hợp lệ không?

Không chỉ kiểm tra rằng “có chữ ký”. Phải kiểm tra signer có được phép ký cho service và môi trường đó không. Một chữ ký hợp lệ từ một pipeline thử nghiệm không nhất thiết đáp ứng chính sách phát hành production.

Provenance thường ghi nhận các thông tin như source repository, commit, build definition, builder identity, dependency và kết quả build. Một attestation theo chuẩn có thể được xác minh bằng công cụ phù hợp với hệ sinh thái. Cần lưu attestation cùng artifact hoặc trong kho lưu trữ có thể truy xuất và bảo vệ tính toàn vẹn.

Nếu provenance khai báo commit A nhưng release record yêu cầu commit B, candidate phải bị chặn cho đến khi xác minh và giải quyết sai lệch. Không sửa metadata release để làm cho hai giá trị trông giống nhau.

## 6. Đảm bảo bằng chứng kiểm thử gắn với đúng artifact

Một kết quả kiểm thử chỉ có ý nghĩa đối với candidate mà nó thực sự kiểm tra. Báo cáo “build 842 passed” chưa đủ nếu không thể xác định build 842 tạo artifact digest nào và test đã chạy trên source, binary hay image nào.

Test evidence nên liên kết tối thiểu với:

- Artifact name và digest.
- Source commit và build run ID.
- Test run ID, thời điểm và pipeline.
- Bộ test, phiên bản test suite và phạm vi kiểm thử.
- Môi trường, cấu hình và dữ liệu thử.
- Kết quả pass/fail, test bị bỏ qua, flaky hoặc chưa chạy.
- Báo cáo lỗi, mức độ nghiêm trọng và ngoại lệ được chấp thuận.
- Phiên bản scanner, rule set hoặc policy đối với kiểm tra bảo mật.
- Người hoặc hệ thống tạo và xác nhận bằng chứng.

Cần phân biệt các loại kiểm tra:

| Kiểm tra | Đối tượng thường được kiểm tra | Bằng chứng cần liên kết |
|---|---|---|
| Unit test | Source hoặc compiled component | Commit, build run và test run |
| Integration test | Thành phần đã build cùng dependency | Artifact digest, environment và test result |
| End-to-end / smoke test | Ứng dụng được triển khai trong môi trường thử | Artifact digest thực tế trong môi trường và kết quả hành trình |
| Performance test | Candidate chạy với workload cụ thể | Digest, cấu hình tài nguyên, dữ liệu tải và kết quả đo |
| Security scan | Artifact, image, dependency hoặc source | Digest/commit, scanner version, database/rule revision và report |
| Compatibility test | Artifact với runtime, schema hoặc client version | Digest và ma trận phiên bản được kiểm tra |

Unit test trên commit là bằng chứng quan trọng về logic source, nhưng chưa đủ để chứng minh image production hoạt động đúng. Integration và smoke test cần kiểm tra candidate được đóng gói hoặc triển khai thực tế. Nếu artifact được build lại sau khi test, dù cùng commit, phải đánh giá lại bằng chứng và chạy lại các kiểm tra cần thiết trên artifact mới.

## 7. Đọc kết quả kiểm thử đúng cách

Không nên chỉ nhìn trạng thái tổng thể màu xanh. Cần xem bộ test nào chạy, test nào không chạy và ngoại lệ nào được chấp nhận.

Các điểm cần kiểm tra:

- Test bắt buộc có chạy trên đúng candidate không?
- Có test bị skip do cấu hình, timeout hoặc thiếu dependency không?
- Test flaky có được retry và kết quả cuối có che giấu lỗi ban đầu không?
- Test thất bại có được đánh dấu là known issue không, và issue đó có còn nằm trong phạm vi chấp nhận không?
- Coverage hoặc test suite có thay đổi so với baseline không?
- Kết quả security scan có dùng database/rule set đủ mới không?
- Có exception, suppression hoặc waiver nào đã hết hạn không?
- Test có dùng dữ liệu đại diện và kiểm tra các trường hợp biên quan trọng không?

Một lần chạy lại thành công không tự động xóa ý nghĩa của lần thất bại trước. Cần biết nguyên nhân thất bại là hạ tầng kiểm thử, lỗi không ổn định hay lỗi thực của ứng dụng. Ghi nhận retry và cách phân loại để người phê duyệt hiểu mức độ tin cậy.

Với performance test, cần xem cấu hình môi trường, lượng request, concurrency, thời gian warm-up và độ dài phép đo. Kết quả từ một máy thử nhỏ không thể đại diện cho production nếu topology và tải khác biệt đáng kể.

## 8. SBOM và kiểm tra bảo mật của artifact

Software Bill of Materials (SBOM) là danh sách thành phần phần mềm trong một artifact, gồm dependency trực tiếp và gián tiếp tùy công cụ. SBOM giúp đội ngũ biết package nào có mặt để đối chiếu với thông tin lỗ hổng, license và yêu cầu chuỗi cung ứng.

Trước khi promotion, cần kiểm tra:

- SBOM được tạo cho đúng artifact digest.
- Thành phần và phiên bản dependency được nhận diện đủ.
- Scanner sử dụng cơ sở dữ liệu lỗ hổng và rule set có thời điểm cập nhật rõ ràng.
- Kết quả được phân loại theo mức độ nghiêm trọng, khả năng khai thác và mức phơi nhiễm thực tế.
- Ngoại lệ có lý do, người phê duyệt, phạm vi và thời hạn.
- Artifact được quét sau khi đóng gói, để phát hiện thành phần phát sinh từ base image hoặc bước build.

Không nên xem số lượng lỗ hổng đơn lẻ là tiêu chí duy nhất. Một CVE nghiêm trọng có thể không ảnh hưởng nếu thành phần dễ tổn thương không được sử dụng trong đường chạy; một lỗ hổng mức thấp có thể đáng chú ý nếu mở ra đường truy cập nhạy cảm. Chính sách phải kết hợp severity, exploitability, exposure và yêu cầu tổ chức.

SBOM là ảnh chụp thành phần tại thời điểm tạo. Khi dependency hoặc base image thay đổi, cần tạo SBOM mới và gắn với digest mới. Không tái sử dụng SBOM của image cũ cho image mới chỉ vì tag hoặc version hiển thị giống nhau.

## 9. Build một lần và promotion cùng artifact

Một quy trình đáng tin cậy nên build candidate một lần, sau đó đưa cùng artifact qua các môi trường. Mỗi môi trường nhận cấu hình, secret và quyền riêng, còn nội dung artifact giữ nguyên.

~~~mermaid
flowchart TD
    A["Commit đã duyệt"] --> B["Build pipeline"]
    B --> C["Artifact + digest + provenance"]
    C --> D["Unit / integration / security tests"]
    D --> E{"Bằng chứng gắn đúng digest và đạt?"}
    E -- "Không" --> F["Chặn candidate, điều tra hoặc build lại"]
    E -- "Có" --> G["Promotion cùng digest"]
    G --> H["Staging / pre-production"]
    H --> I["Smoke test và rehearsal"]
    I --> J{"Release gate đạt?"}
    J -- "Không" --> K["Dừng promotion"]
    J -- "Có" --> L["Production deploy đúng digest"]
    L --> M["Xác minh sau triển khai"]
~~~

Nếu cần sửa source hoặc build parameter, tạo artifact mới với digest mới và chạy lại các kiểm tra bắt buộc. Không ghi đè artifact đã được kiểm chứng bằng một file khác nhưng giữ nguyên tên version.

Cấu hình theo môi trường nên được truyền riêng. Nếu build nhúng endpoint staging vào binary rồi build lại để thay bằng endpoint production, đó là hai artifact khác nhau và cần bằng chứng riêng. Thiết kế externalized configuration giúp giữ cùng một artifact qua các bước promotion.

## 10. Release gate trước khi cho phép deploy

Release gate là tập điều kiện bắt buộc phải đạt trước khi candidate được đưa sang môi trường tiếp theo. Gate nên được định nghĩa trước, có thể tự động hóa và có người chịu trách nhiệm với các ngoại lệ.

Một gate cho artifact có thể gồm:

1. Source repository và commit khớp change record đã duyệt.
2. Build pipeline thuộc builder/workflow được tin cậy và hoàn tất thành công.
3. Artifact digest khớp với digest trong build record.
4. Signature và provenance hợp lệ theo policy.
5. SBOM có sẵn và security scan đạt ngưỡng.
6. Các test bắt buộc đã chạy trên candidate hoặc có liên kết bằng chứng đúng.
7. Không có lỗi chặn phát hành chưa được xử lý.
8. Ngoại lệ đã có người phê duyệt, phạm vi và thời hạn.
9. Candidate trong release record trùng với digest được cấu hình để deploy.

Nếu bất kỳ điều kiện quan trọng nào không xác minh được, trạng thái nên là blocked hoặc pending evidence. Không tự chuyển thành pass vì pipeline tổng thể hiển thị xanh hoặc nhãn version đúng.

### Ví dụ release manifest

Một release manifest có thể lưu metadata không nhạy cảm như sau:

~~~yaml
service: orders-api
release_version: "4.8.0"
source:
  repository: "example/orders-api"
  commit: "0123456789abcdef"
build:
  pipeline_run: "build-842"
  builder: "trusted-ci"
artifact:
  type: "oci-image"
  reference: "registry.example.com/orders-api@sha256:..."
  digest: "sha256:..."
  signature_status: "verified"
  provenance_status: "verified"
tests:
  unit: "passed"
  integration: "passed"
  smoke: "passed"
  security_scan: "passed"
  evidence_artifact_digest: "sha256:..."
promotion:
  target_environment: "staging"
  decision: "approved"
~~~

Các giá trị trong manifest là ví dụ minh họa. Trong hệ thống thật, digest, repository, build run và trạng thái phải được lấy từ kết quả pipeline và registry. Trường `evidence_artifact_digest` cần khớp với artifact digest; nếu không, bằng chứng test không chứng minh candidate đang được promotion.

Không đưa secret hoặc token vào manifest. Các thông tin xác thực phải được cấp qua secret manager hoặc workload identity tại thời điểm triển khai.

## 11. Xử lý sai lệch trước triển khai

Một số tình huống thường gặp:

| Sai lệch | Rủi ro | Hành động phù hợp |
|---|---|---|
| Commit trong release record khác provenance | Không chứng minh được source đã tạo artifact | Chặn promotion và truy xuất lại build record |
| Tag đúng nhưng digest khác candidate đã test | Tag có thể đã bị thay đổi hoặc trỏ sang image khác | Dùng digest đã kiểm chứng; điều tra việc ghi đè |
| Checksum không khớp | Artifact có thể hỏng hoặc bị thay thế | Không deploy; tải lại từ nguồn đáng tin cậy và xác minh |
| Chữ ký không hợp lệ hoặc signer không được phép | Không xác minh được nguồn phát hành | Chặn và kiểm tra identity, key, policy |
| Provenance thiếu hoặc không khớp builder | Chuỗi nguồn gốc không đầy đủ | Tạo lại build theo pipeline được tin cậy |
| Test report thuộc digest khác | Candidate chưa có bằng chứng kiểm thử tương ứng | Chạy lại test trên artifact dự kiến deploy |
| Security scan cũ hoặc thiếu SBOM | Không biết đầy đủ thành phần và trạng thái lỗ hổng | Tạo SBOM và scan lại candidate |
| Artifact bị build lại sau khi kiểm thử | Bằng chứng cũ không còn gắn chắc với nội dung mới | Gán digest mới và chạy lại gate cần thiết |
| Ngoại lệ bảo mật hết hạn | Candidate không còn đáp ứng chính sách | Gia hạn theo quy trình hoặc xử lý lỗ hổng trước promotion |

Khi phát hiện sai lệch, giữ lại log và metadata để điều tra. Không sửa trực tiếp release manifest nhằm làm cho candidate có vẻ khớp. Nếu phải build lại, cần tạo record mới để bảo toàn lịch sử của candidate cũ.

## 12. Checklist đối chiếu trước triển khai

Trước khi cho phép deploy, hãy xác nhận:

- [ ] Repository và commit đúng với thay đổi đã duyệt.
- [ ] Working tree và các đầu vào bổ sung của build đã được ghi nhận.
- [ ] Dependency, toolchain, base image và build parameter có thể truy xuất.
- [ ] Build được tạo bởi pipeline và builder được tin cậy.
- [ ] Artifact có version và digest xác định.
- [ ] Checksum hoặc digest khớp giữa build record, registry và release manifest.
- [ ] Signature và provenance được xác minh theo policy.
- [ ] SBOM gắn với đúng artifact và security scan còn hiệu lực.
- [ ] Test evidence chỉ rõ artifact digest đã được kiểm tra.
- [ ] Test bắt buộc đã chạy; test skip, flaky và ngoại lệ được giải thích.
- [ ] Smoke test hoặc integration test đã kiểm tra candidate đã đóng gói.
- [ ] Digest trong release record trùng với digest sẽ deploy.
- [ ] Cùng artifact sẽ được promotion qua môi trường; cấu hình được cấp riêng.
- [ ] Quyết định pass/block và người phê duyệt được lưu lại.

Đối chiếu phiên bản gói với mã nguồn và bằng chứng kiểm thử giúp bảo đảm candidate triển khai có thể truy xuất, xác minh tính toàn vẹn và gắn với kết quả kiểm tra thực tế. Khi source, build, artifact, digest, provenance và test evidence tạo thành một chuỗi nhất quán, đội ngũ có thể đưa đúng gói đã kiểm chứng vào môi trường đích và điều tra sai lệch trước khi chúng trở thành sự cố production.

