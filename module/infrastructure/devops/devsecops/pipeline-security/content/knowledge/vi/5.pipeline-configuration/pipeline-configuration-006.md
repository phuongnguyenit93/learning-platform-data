# Quản lý phiên bản template và pipeline dùng chung

## Mục tiêu và phạm vi

Template pipeline, reusable workflow, action nội bộ và thư viện build giúp nhiều repository dùng chung một quy trình CI/CD. Cách làm này giảm cấu hình lặp lại, chuẩn hóa kiểm tra bảo mật và giúp đội nền tảng cập nhật một lần cho nhiều nhóm. Tuy nhiên, một thay đổi trong thành phần dùng chung có thể ảnh hưởng đồng thời tới hàng chục hoặc hàng trăm pipeline. Nếu phiên bản không rõ ràng, nguồn phát hành không được bảo vệ hoặc consumer tự động nhận thay đổi không kiểm soát, một bản cập nhật có thể làm hỏng build, mở rộng quyền job hoặc thay đổi cách artifact được phát hành.

Bài học này thuộc module **DEVSECOPS_PIPELINE_SECURITY**, tập trung vào **quản lý phiên bản template và pipeline dùng chung**. Nội dung bao quát các dạng template, hợp đồng đầu vào và đầu ra, quy tắc versioning, pin phiên bản bất biến, kiểm thử tương thích, phát hành có provenance, triển khai theo giai đoạn, theo dõi consumer, deprecation và rollback.

Mục tiêu là bảo đảm mọi consumer có thể biết chính xác pipeline logic nào đang được thực thi, nguồn của logic đó là gì, quyền nào được sử dụng và cách cập nhật hoặc quay lui khi cần. Việc tái sử dụng chỉ an toàn khi thành phần dùng chung có chủ sở hữu, hợp đồng ổn định, quy trình phát hành đáng tin cậy và cơ chế kiểm chứng ở phía consumer.

Sau khi học, người học có thể:

- Phân biệt template sinh tệp, reusable workflow, action và thư viện build.
- Xác định hợp đồng của pipeline dùng chung, gồm input, output, secret, quyền và điều kiện thực thi.
- Thiết kế chiến lược versioning và quy tắc tương thích cho consumer.
- Pin dependency pipeline vào phiên bản hoặc digest bất biến.
- Xây dựng quy trình kiểm thử, phát hành và xác minh provenance của template.
- Triển khai cập nhật theo giai đoạn và quản lý consumer đang sử dụng phiên bản cũ.
- Thiết kế deprecation, rollback và xử lý sự cố khi bản phát hành dùng chung gây ảnh hưởng.
- Kiểm chứng rằng consumer thực thi đúng phiên bản đã review và không nhận thay đổi ngoài ý muốn.

## 1. Các loại thành phần pipeline dùng chung

### 1.1. Template sinh cấu hình

Template sinh ra một hoặc nhiều tệp cấu hình trong repository consumer. Ví dụ: generator tạo workflow CI, Dockerfile, manifest build hoặc cấu hình scanner dựa trên lựa chọn của dự án.

Đặc điểm:

- Consumer nhận bản sao của cấu hình sau khi generate.
- Thay đổi ở template nguồn không nhất thiết tự cập nhật tệp đã sinh.
- Consumer có thể chỉnh sửa bản sao, dẫn tới khác biệt với template chuẩn.
- Cần biết template và generator version nào đã tạo ra tệp.

Rủi ro chính là drift: repository tiếp tục dùng cấu hình cũ hoặc bị chỉnh sửa thủ công mà không còn phản ánh chính sách mới. Cần lưu metadata nguồn, phiên bản generator và cách đồng bộ để có thể xác định nguồn gốc.

### 1.2. Reusable workflow

Reusable workflow là workflow được một workflow khác gọi trực tiếp theo cơ chế của nền tảng CI. Logic thực thi vẫn nằm ở repository nguồn; consumer tham chiếu đến workflow và truyền input, quyền hoặc secret theo hợp đồng.

Đặc điểm:

- Một thay đổi tại repository nguồn có thể ảnh hưởng tới nhiều consumer khi họ tham chiếu một ref có thể thay đổi.
- Caller có thể truyền tham số, quyền và thông tin xác thực theo khả năng của nền tảng.
- Cần kiểm soát phiên bản workflow được gọi và quyền hiệu lực khi workflow chạy.

### 1.3. Action hoặc plugin dùng chung

Action hoặc plugin đóng gói một bước hay nhóm thao tác để nhiều workflow sử dụng. Thành phần này có thể chạy trong môi trường job và nhìn thấy dữ liệu hoặc credential mà job được cấp.

Cần quản lý:

- Nguồn mã và dependency của action.
- Phiên bản runtime và môi trường thực thi.
- Input, output, biến môi trường và quyền cần thiết.
- Cách xử lý lỗi, log và dữ liệu nhạy cảm.
- Phiên bản bất biến được consumer tham chiếu.

Action có thể là một mắt xích trong chuỗi cung ứng của pipeline. Việc gắn tag dễ đọc không đủ để chứng minh nội dung không thay đổi; consumer cần pin tới một định danh bất biến hoặc dùng cơ chế xác minh tương đương.

### 1.4. Thư viện build và plugin nền tảng

Thư viện build, plugin Gradle/Maven, package nội bộ hoặc module dùng chung cung cấp logic biên dịch, kiểm thử, đóng gói và publish. Thay đổi của chúng có thể ảnh hưởng tới kết quả build, dependency resolution và quyền truy cập registry.

Cần quản lý phiên bản thư viện, API, dependency bắc cầu, runtime tương thích và quy trình phát hành. Consumer phải biết phiên bản thư viện nào đã tham gia tạo artifact.

### 1.5. Phân biệt nơi quản lý và nơi thực thi

Một pipeline dùng chung thường có hai lớp:

1. **Nguồn chuẩn:** repository chứa template, workflow, action, policy hoặc thư viện.
2. **Consumer:** repository hoặc dự án tham chiếu, generate hoặc gọi thành phần đó.

Việc review ở nguồn chuẩn chưa chứng minh consumer đang dùng bản đã review. Cần xác minh ref thực tế, commit được resolve, cấu hình sinh ra và runtime evidence ở cả hai phía.

| Loại thành phần | Cách consumer sử dụng | Định danh cần theo dõi |
|---|---|---|
| Template generator | Sinh tệp cấu hình vào repository | Template version và generator version |
| Reusable workflow | Gọi workflow từ repository nguồn | Repository, path và immutable ref |
| Action / plugin | Thực thi một bước trong job | Release version và commit digest |
| Build library | Resolve dependency khi build | Package version, checksum hoặc artifact digest |
| Policy bundle | Nạp policy để quyết định allow/deny | Policy version và bundle digest |

## 2. Xác định hợp đồng của pipeline dùng chung

### 2.1. Hợp đồng là ranh giới giữa nhà cung cấp và consumer

Hợp đồng mô tả những gì thành phần dùng chung nhận, thực hiện và trả về. Nếu hợp đồng không rõ, consumer có thể truyền dữ liệu sai, cấp quyền quá rộng hoặc phụ thuộc vào hành vi nội bộ không được cam kết.

Một hợp đồng nên bao gồm:

- Mục đích và trường hợp sử dụng được hỗ trợ.
- Input bắt buộc, input tùy chọn, kiểu dữ liệu và giá trị mặc định.
- Output, artifact, metadata và mã trạng thái.
- Secret hoặc credential cần thiết.
- Quyền token và quyền truy cập tài nguyên.
- Trigger, runner và môi trường được hỗ trợ.
- Điều kiện lỗi, retry, timeout và cancellation.
- Hành vi tương thích và chính sách thay đổi.
- Security gate, provenance và bằng chứng được tạo.

Hợp đồng nên công khai trong README hoặc tài liệu đi kèm phiên bản phát hành. Không yêu cầu consumer phải đọc toàn bộ mã nguồn để biết action sẽ truy cập secret nào hoặc workflow cần quyền gì.

### 2.2. Input phải được kiểm tra

Không xem input của consumer là đáng tin chỉ vì nó đến từ một workflow nội bộ. Một giá trị có thể bắt nguồn từ pull request, branch name, tag, commit message, file cấu hình hoặc API bên ngoài.

Kiểm tra:

- Kiểu và định dạng.
- Giá trị nằm trong allowlist khi có thể.
- Độ dài và kích thước.
- Đường dẫn không thoát khỏi thư mục dự kiến.
- Tên resource hoặc environment không thể tùy ý mở rộng phạm vi.
- Giá trị không được nội suy trực tiếp vào lệnh shell hoặc biểu thức thực thi.
- Các input có ảnh hưởng tới quyền phải được xác thực từ nguồn đáng tin cậy.

Ví dụ, tham số `publish: true` không nên tự cấp quyền publish. Nó chỉ thể hiện ý định của caller; dịch vụ đích vẫn phải xác minh danh tính, nguồn build, environment và policy trước khi cho phép ghi artifact.

### 2.3. Quyền và secret là một phần của hợp đồng

Mỗi reusable workflow hoặc action cần khai báo quyền tối thiểu. Ghi rõ:

- Permission scope cần thiết.
- Secret nào được yêu cầu và dùng ở bước nào.
- Credential có thời hạn bao lâu.
- Tài nguyên nào có thể được truy cập.
- Quyền có được chuyển tiếp sang workflow hoặc service khác không.
- Consumer có thể giảm quyền hay không.
- Những quyền nào chỉ được cấp trong luồng release.

Ưu tiên truyền secret tường minh theo tên và phạm vi cần dùng. Tránh cơ chế kế thừa toàn bộ secret nếu consumer chỉ cần một credential. Với cloud, ưu tiên workload identity hoặc OIDC và ràng buộc trust policy theo repository, workflow, ref và environment.

Một thay đổi bổ sung permission, secret hoặc network access có thể là breaking change về bảo mật ngay cả khi cú pháp input/output không đổi. Phân loại thay đổi theo quyền hiệu lực, không chỉ theo API.

### 2.4. Output phải có thể kiểm chứng

Output của pipeline dùng chung có thể gồm:

- Trạng thái kiểm tra.
- Artifact và digest.
- SBOM.
- Provenance hoặc attestation.
- Báo cáo scan.
- Metadata liên kết commit và workflow.
- Mã tương quan cho audit.

Không chỉ trả về đường dẫn hoặc tag có thể thay đổi. Với artifact phát hành, output cần có digest bất biến để consumer và bước deploy xác minh cùng một nội dung.

## 3. Chiến lược quản lý phiên bản

### 3.1. Dùng phiên bản có ý nghĩa

Semantic Versioning (SemVer) là một quy ước phổ biến cho thành phần có API ổn định:

`MAJOR.MINOR.PATCH`

- **MAJOR:** thay đổi không tương thích, thay đổi hợp đồng hoặc hành vi cần consumer sửa đổi.
- **MINOR:** bổ sung chức năng tương thích ngược.
- **PATCH:** sửa lỗi hoặc cập nhật tương thích, không thay đổi hợp đồng công khai.

Ví dụ:

- `v2.4.1`: sửa lỗi trong dòng 2.x.
- `v2.5.0`: bổ sung input tùy chọn có giá trị mặc định an toàn.
- `v3.0.0`: thay đổi tên input bắt buộc hoặc yêu cầu consumer đổi cách gọi.

SemVer chỉ hữu ích nếu nhà phát hành tuân thủ nhất quán. Không gọi một thay đổi mở rộng quyền production là PATCH chỉ vì cú pháp không đổi. Thay đổi về bảo mật, default permission, secret, trust policy hoặc artifact semantics cần được đánh giá theo tác động thực tế và có thể cần phiên bản major hoặc thông báo migration riêng.

### 3.2. Tách phiên bản phát triển và phiên bản phát hành

Một quy trình phổ biến:

- Nhánh phát triển chứa thay đổi chưa phát hành.
- Nhánh ổn định duy trì dòng phiên bản được hỗ trợ.
- Tag release chỉ được tạo sau khi kiểm tra và phê duyệt.
- Artifact phát hành được lưu theo digest và có metadata nguồn gốc.
- Bản thử nghiệm hoặc prerelease được đánh dấu rõ, không dùng làm mặc định cho production.

Không để consumer production tham chiếu nhánh phát triển. Nhánh là tên di động; nội dung có thể thay đổi khi có commit mới.

### 3.3. Tag dễ đọc và định danh bất biến

Tag như `v2.4.1` giúp người đọc nhận biết phiên bản, nhưng tag có thể bị di chuyển nếu nền tảng hoặc quyền repository cho phép. Định danh commit SHA hoặc digest artifact xác định chính xác nội dung.

Quy tắc khuyến nghị:

- Dùng SemVer để truyền đạt ý nghĩa thay đổi.
- Bảo vệ tag release khỏi cập nhật hoặc xóa trái phép.
- Consumer có yêu cầu bảo mật cao pin vào commit SHA hoặc digest đã xác minh.
- Lưu ánh xạ giữa release tag, commit và artifact digest.
- Không dùng branch như `main`, `stable` hoặc tag nổi như `v2` làm định danh duy nhất cho luồng production nếu nội dung có thể thay đổi.
- Nếu tổ chức dùng tag major để nhận cập nhật có kiểm soát, cần có policy tự động kiểm tra và cập nhật tag, cùng quy trình phê duyệt và audit.

Tag là nhãn phiên bản; SHA hoặc digest là định danh nội dung. Hai thông tin cần được lưu cùng nhau.

### 3.4. Pin phiên bản trong consumer

Ví dụ reusable workflow trên GitHub Actions:

```yaml
name: application-ci

on:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    uses: acme/ci-templates/.github/workflows/verify.yml@<VERIFIED_FULL_COMMIT_SHA>
    permissions:
      contents: read
    with:
      runtime: "node"
      run_security_scan: true
```

Placeholder `<VERIFIED_FULL_COMMIT_SHA>` cần được thay bằng commit SHA đầy đủ đã được xác minh. Ví dụ này minh họa việc pin workflow ở consumer; cần đối chiếu cú pháp và quyền với phiên bản nền tảng đang dùng.

Với action, cũng pin vào commit SHA đã review khi nền tảng hỗ trợ. Với package hoặc build plugin, dùng phiên bản cụ thể và checksum hoặc cơ chế xác minh package tương ứng.

Nếu consumer tham chiếu tag, pipeline kiểm tra nên resolve tag thành commit SHA và lưu giá trị đã resolve trong metadata của lần chạy. Khi tag thay đổi, cảnh báo hoặc policy phải phát hiện sai lệch.

### 3.5. Khóa phiên bản trực tiếp và phiên bản bắc cầu

Pipeline có thể phụ thuộc nhiều lớp:

- Workflow gọi action.
- Action cài package.
- Build plugin tải dependency.
- Template gọi script từ repository khác.
- Policy bundle nạp rule module.

Khóa phiên bản ở lớp đầu không đủ nếu các dependency bên trong vẫn dùng branch hoặc tag di động. Tạo dependency inventory hoặc manifest cho các thành phần thực thi quan trọng; theo dõi cả dependency trực tiếp và bắc cầu.

Với dependency có thể thay đổi theo thời gian, cần khóa phiên bản, kiểm tra digest, nguồn tải và quyền cập nhật. Xác định thành phần nào có thể thực thi mã hoặc tiếp cận credential để ưu tiên kiểm soát.

## 4. Quản lý tương thích và thay đổi hợp đồng

### 4.1. Phân loại thay đổi

| Loại thay đổi | Ví dụ | Cách xử lý |
|---|---|---|
| Tương thích ngược | Thêm output tùy chọn | Minor release và kiểm thử consumer |
| Sửa lỗi không đổi hợp đồng | Sửa xử lý timeout | Patch release và regression test |
| Breaking change | Đổi tên input bắt buộc | Major release và migration guide |
| Thay đổi quyền | Thêm quyền ghi registry | Đánh giá bảo mật, thông báo và phê duyệt riêng |
| Thay đổi default | Bật scan mới hoặc thay ngưỡng gate | Đánh giá ảnh hưởng và công bố hành vi |
| Thay đổi runtime | Nâng phiên bản runner hoặc compiler | Ma trận tương thích và thử nghiệm đại diện |
| Thay đổi nguồn dependency | Chuyển registry hoặc base image | Xác minh nguồn, digest và provenance |

Một thay đổi có thể thuộc nhiều loại. Ví dụ, thêm input tùy chọn nhưng input đó cho phép chọn environment production có thể làm thay đổi rủi ro và cần review bảo mật.

### 4.2. Duy trì API ổn định

Để tránh phá vỡ consumer:

- Dùng tên input có ý nghĩa và kiểu dữ liệu rõ ràng.
- Chọn default an toàn và không mở rộng quyền.
- Không thay đổi ý nghĩa của input hiện có trong cùng major version.
- Không tái sử dụng tên input cũ với nghĩa mới.
- Giữ output ổn định hoặc phát hành output mới song song.
- Cung cấp thông báo lỗi chỉ rõ input hoặc điều kiện không hợp lệ.
- Ghi lại thay đổi hành vi và cách chuyển đổi.
- Kiểm tra tương thích với các consumer đại diện.

Không dùng default để âm thầm cấp thêm quyền. Nếu consumer cần hành vi mới có rủi ro cao, yêu cầu opt-in rõ ràng và xác minh policy ở phía đích.

### 4.3. Ma trận tương thích

Xác định các trục ảnh hưởng:

- Phiên bản nền tảng CI.
- Hệ điều hành và runner image.
- Runtime hoặc compiler.
- Kiểu repository và cấu trúc dự án.
- Loại artifact.
- Môi trường staging và production.
- Phiên bản policy hoặc scanner.
- Consumer đang dùng major version nào.

Không phải mọi tổ hợp đều cần kiểm thử toàn diện. Chọn các tổ hợp đại diện theo mức sử dụng và rủi ro. Thay đổi liên quan đến quyền, secret, ký hoặc deploy cần thêm test theo trust boundary, kể cả khi ma trận build thông thường vẫn xanh.

### 4.4. Contract test và regression test

Contract test xác minh consumer có thể gọi thành phần theo hợp đồng đã công bố. Regression test xác minh thay đổi không phá vỡ hành vi đã hỗ trợ.

Các kiểm tra nên gồm:

- Input hợp lệ và input không hợp lệ.
- Input thiếu, giá trị mặc định và giá trị biên.
- Output và artifact digest.
- Permission tối thiểu và secret scope.
- Timeout, retry và cancellation.
- Dependency resolution và tính tái lập.
- Security gate và điều kiện từ chối.
- Provenance và metadata của build.
- Các luồng consumer đại diện.
- Hành vi khi dịch vụ phụ thuộc gặp lỗi.

Với reusable workflow, chạy thử từ repository consumer giả lập để xác minh quyền và secret thực tế. Unit test ở repository nguồn không thể chứng minh mọi caller sử dụng workflow đúng cách.

## 5. Bảo vệ nguồn phát hành và chuỗi cung ứng template

### 5.1. Repository nguồn là tài sản có mức ảnh hưởng rộng

Repository chứa workflow, action hoặc template dùng chung có thể điều khiển nhiều pipeline. Cần bảo vệ:

- Nhánh phát hành và tag.
- Workflow kiểm thử và publish.
- Script release.
- Dependency và action được dùng trong chính pipeline phát hành.
- Quyền ghi package hoặc registry.
- Secret và khóa ký.
- Policy phê duyệt và người có quyền bypass.

Thay đổi workflow phát hành cần owner review và required checks. Tách quyền sửa mã khỏi quyền phát hành nếu phù hợp; job publish chỉ nhận credential trong giai đoạn cần thiết.

### 5.2. Build và phát hành từ nguồn đã xác minh

Quy trình phát hành nên liên kết:

1. Repository và commit đã được review.
2. Workflow và phiên bản runner đã dùng.
3. Dependency và công cụ build.
4. Kết quả test và security gate.
5. Artifact được tạo và digest.
6. Builder identity và thời điểm build.
7. Provenance hoặc attestation.
8. Người hoặc workload phê duyệt phát hành.

Artifact phát hành cần có digest bất biến. Nếu ký artifact hoặc provenance, bảo vệ khóa ký và xác minh danh tính signer. Chữ ký chứng minh nội dung được ký bởi một khóa nhất định; nó không tự chứng minh mã nguồn hoặc workflow an toàn. Policy xác minh cần kiểm tra repository, commit, workflow, builder và kết quả gate.

### 5.3. Tách build khỏi publish

Nếu có thể, tách job kiểm thử, build và publish:

- Job kiểm thử chạy trên mã được đề xuất với quyền đọc và không có secret phát hành.
- Job build tạo artifact và metadata trong môi trường đã xác định.
- Job publish chỉ nhận artifact đã được kiểm tra và có quyền ghi giới hạn.
- Job ký chỉ ký digest đáp ứng policy.
- Consumer xác minh digest và provenance trước khi sử dụng.

Tách quyền giúp giảm tác động nếu action hoặc script trong job kiểm thử bị xâm phạm. Không để một job tổng quát vừa chạy mã không tin cậy vừa có quyền ký và publish.

### 5.4. Bảo vệ tag và release

Với tag release:

- Chỉ principal được ủy quyền mới được tạo tag.
- Không cho phép di chuyển hoặc xóa tag phát hành nếu policy yêu cầu bất biến.
- Ghi nhận commit mà tag trỏ tới tại thời điểm release.
- Kiểm tra chữ ký hoặc provenance nếu quy trình có sử dụng.
- Lưu artifact theo digest, không phụ thuộc tag làm định danh duy nhất.
- Audit mọi lần tạo, xóa hoặc thay đổi release.

Nếu nền tảng không thể bảo vệ tag hoàn toàn, consumer production nên pin SHA/digest và policy phải phát hiện khi tag không còn trỏ tới commit đã duyệt.

### 5.5. Kiểm soát dependency của chính template

Pipeline template có thể sử dụng action, plugin, package hoặc container image của bên thứ ba. Chúng có thể tiếp cận quyền runtime của job.

- Pin dependency vào phiên bản bất biến.
- Kiểm tra nguồn, chữ ký hoặc digest khi hệ sinh thái hỗ trợ.
- Quét lỗ hổng và secret.
- Duy trì lockfile hoặc manifest.
- Theo dõi thay đổi upstream và thông báo bảo mật.
- Giới hạn network egress và quyền runtime.
- Không cập nhật dependency tự động vào nhánh phát hành mà không qua kiểm thử và review.

Một template dùng chung không nên làm giảm mức bảo vệ của consumer bằng cách đưa dependency không được kiểm soát vào mọi pipeline.

## 6. Phát hành phiên bản có kiểm soát

### 6.1. Quy trình release

Một quy trình phát hành có thể gồm:

1. Tạo thay đổi trong nhánh phát triển.
2. Review bởi code owner và nhóm bảo mật khi có thay đổi quyền hoặc trust boundary.
3. Chạy unit test, contract test và integration test.
4. Kiểm tra dependency, secret, workflow và cấu hình.
5. Xác minh rằng job kiểm thử không có quyền publish.
6. Tạo release candidate hoặc prerelease.
7. Thử với consumer đại diện trong môi trường staging.
8. Tạo tag phiên bản bất biến theo chính sách.
9. Build và publish artifact, digest, SBOM và provenance.
10. Xác minh artifact và metadata phát hành.
11. Công bố release notes, migration guide và danh sách thay đổi.
12. Cho phép consumer cập nhật theo quy trình rollout.

Tách người review thay đổi khỏi quyền phát hành nếu mức rủi ro yêu cầu. Credential publish và signing chỉ nên có trong job chuyên trách.

### 6.2. Release notes cần mô tả tác động

Release notes nên nêu:

- Phiên bản cũ và mới.
- Loại thay đổi: patch, minor, major hoặc security update.
- Input/output được thêm, bỏ hoặc đổi.
- Permission, secret, runner hoặc network access thay đổi.
- Dependency và runtime được cập nhật.
- Kết quả kiểm thử và consumer đã xác minh.
- Hành động consumer cần thực hiện.
- Thời hạn hỗ trợ phiên bản cũ.
- Cách rollback hoặc pin lại phiên bản trước.

Thông báo “đã cập nhật template” không đủ để consumer đánh giá rủi ro hoặc lên kế hoạch migration.

### 6.3. Ví dụ manifest phiên bản cho consumer

Một repository có thể lưu manifest nội bộ để ghi nhận thành phần pipeline đang dùng:

```yaml
pipeline_components:
  verify_workflow:
    repository: acme/ci-templates
    path: .github/workflows/verify.yml
    release: v3.2.1
    resolved_commit: <VERIFIED_FULL_COMMIT_SHA>

  security_action:
    repository: acme/security-actions
    name: scan
    release: v2.6.0
    resolved_commit: <VERIFIED_FULL_COMMIT_SHA>

  build_plugin:
    package: com.acme.build:secure-build
    version: 4.1.3
    checksum: sha256:<VERIFIED_CHECKSUM>
```

Các giá trị trong dấu ngoặc nhọn là placeholder, cần được thay bằng giá trị thực đã xác minh. Manifest giúp inventory và audit; nó không tự thay thế pinning trong cấu hình thực thi. Cần bảo đảm ref trong workflow, dependency declaration và manifest không mâu thuẫn.

## 7. Triển khai cập nhật tới consumer

### 7.1. Không cập nhật hàng loạt mà thiếu quan sát

Một phiên bản mới có thể chạy tốt ở repository nguồn nhưng thất bại với consumer có runtime, dependency hoặc cấu trúc khác. Cập nhật theo giai đoạn giúp phát hiện vấn đề trước khi phạm vi ảnh hưởng lớn.

Một mô hình rollout:

| Giai đoạn | Consumer | Mục tiêu |
|---|---|---|
| Thử nghiệm nội bộ | Repository của nhóm phát triển template | Phát hiện lỗi cơ bản |
| Canary | Một vài consumer đại diện | Kiểm tra tương thích thực tế |
| Nhóm sớm | Consumer sẵn sàng cập nhật | Xác nhận trên nhiều cấu trúc dự án |
| Mở rộng | Các consumer còn lại theo nhóm | Theo dõi lỗi và thời gian build |
| Chuẩn hóa | Phiên bản được khuyến nghị | Đưa vào baseline hoặc template mới |

Chọn canary có mức độ đại diện: ngôn ngữ, runtime, quy mô build và loại artifact. Không chỉ chọn repository dễ nhất.

### 7.2. Theo dõi consumer inventory

Duy trì danh sách:

- Repository và nhóm sở hữu.
- Thành phần dùng chung được tham chiếu.
- Phiên bản khai báo và commit đã resolve.
- Thời điểm cập nhật gần nhất.
- Phiên bản nền tảng và runtime.
- Trạng thái hỗ trợ.
- Ngoại lệ hoặc pin tạm thời.
- Kết quả kiểm tra và ngày dự kiến migration.

Có thể thu thập inventory bằng cách quét repository, manifest hoặc telemetry build. Dữ liệu cần có nguồn và thời điểm cập nhật để tránh xem inventory cũ là trạng thái hiện tại.

### 7.3. Cập nhật có kiểm soát

Bot cập nhật dependency có thể mở pull request cho consumer. Mỗi PR nên chứa:

- Phiên bản cũ và mới.
- Commit hoặc digest được resolve.
- Release notes liên quan.
- Kết quả kiểm tra tương thích.
- Thay đổi quyền hoặc secret nếu có.
- Các test và security gate đã chạy.

Không auto-merge mọi bản cập nhật chỉ vì version number tăng. Patch bảo mật khẩn cấp có thể có luồng ưu tiên, nhưng vẫn cần xác minh nguồn phát hành và kiểm tra phù hợp.

### 7.4. Xử lý consumer không thể nâng cấp

Một số consumer cần thời gian để thay đổi runtime hoặc sửa hợp đồng. Ghi nhận:

- Lý do chưa nâng cấp.
- Phiên bản đang sử dụng.
- Rủi ro của phiên bản đó.
- Biện pháp bù trừ.
- Owner chấp nhận rủi ro.
- Ngày hết hạn hoặc mốc migration.
- Điều kiện bắt buộc nâng cấp.

Không để pin cũ vô thời hạn mà không có chủ sở hữu. Nếu phiên bản cũ chứa lỗ hổng nghiêm trọng hoặc không còn được hỗ trợ, cần quy trình exception và deadline rõ ràng.

## 8. Deprecation và quản lý vòng đời

### 8.1. Khi nào cần deprecate?

Có thể deprecate một phiên bản khi:

- Có major version thay thế.
- Runtime hoặc nền tảng cũ không còn được hỗ trợ.
- Dependency chứa rủi ro không thể khắc phục trong dòng hiện tại.
- Hợp đồng cũ cản trở kiểm soát bảo mật.
- Template không còn phù hợp kiến trúc hoặc policy.
- Thành phần đã được hợp nhất vào một workflow mới.

Deprecation cần có lý do, phiên bản thay thế, consumer bị ảnh hưởng và mốc thời gian.

### 8.2. Thông báo và thời hạn hỗ trợ

Một thông báo deprecation nên bao gồm:

- Phiên bản bị ảnh hưởng.
- Ngày bắt đầu deprecation.
- Ngày kết thúc hỗ trợ hoặc ngày ngừng phát hành.
- Phiên bản thay thế.
- Hướng dẫn migration.
- Thay đổi breaking.
- Rủi ro khi tiếp tục sử dụng.
- Kênh hỗ trợ và owner.

Với thay đổi bảo mật khẩn cấp, thời gian chuyển đổi có thể ngắn hơn. Cần thông báo rõ lý do và biện pháp tạm thời. Không âm thầm xóa tag hoặc thay nội dung ref đang được consumer sử dụng.

### 8.3. Theo dõi trạng thái migration

Dùng trạng thái thống nhất, ví dụ:

- **Current:** phiên bản đang được hỗ trợ và khuyến nghị.
- **Supported:** còn được hỗ trợ nhưng không phải phiên bản ưu tiên.
- **Deprecated:** có phiên bản thay thế và đang trong thời gian chuyển đổi.
- **End of support:** không còn nhận sửa lỗi thông thường.
- **Blocked:** không được phép sử dụng theo policy do rủi ro bảo mật hoặc vận hành.

Mỗi trạng thái cần có định nghĩa và ngày hiệu lực. Policy có thể chặn consumer mới dùng phiên bản deprecated hoặc không được hỗ trợ, trong khi consumer cũ có exception có thời hạn.

## 9. Rollback và ứng phó khi bản dùng chung gây sự cố

### 9.1. Chuẩn bị rollback trước khi rollout

Rollback chỉ khả thi nếu phiên bản trước còn truy xuất được và các dependency cần thiết vẫn tồn tại.

Trước release:

- Giữ artifact và metadata của phiên bản trước.
- Lưu commit SHA hoặc digest.
- Ghi rõ cấu hình consumer trước khi cập nhật.
- Xác định migration có thể đảo ngược hay không.
- Kiểm tra phiên bản trước còn tương thích với nền tảng hiện tại.
- Chuẩn bị cách pin lại ref cũ.
- Xác định owner quyết định rollback.

Không xóa artifact cũ ngay sau khi release mới thành công. Retention cần phù hợp với cửa sổ rollback và yêu cầu audit.

### 9.2. Phân biệt rollback mã và rollback dữ liệu

Rollback template hoặc workflow có thể đơn giản là pin consumer về commit trước. Tuy nhiên, một bản phát hành có thể đã:

- Thay đổi schema artifact.
- Ghi dữ liệu hoặc metadata mới vào registry.
- Thay đổi secret hoặc trust policy.
- Triển khai cấu hình hạ tầng.
- Thực hiện migration không đảo ngược.

Trong các trường hợp này, quay lại mã cũ chưa đủ. Cần kế hoạch tương thích dữ liệu và hành động phục hồi riêng. Ghi rõ những thay đổi nào có thể rollback tự động và những thay đổi nào cần thao tác có phê duyệt.

### 9.3. Quy trình xử lý sự cố

Khi phát hiện phiên bản dùng chung gây lỗi hoặc rủi ro:

1. Xác định release, commit và digest bị ảnh hưởng.
2. Tạm dừng rollout và chặn consumer mới nhận phiên bản lỗi.
3. Xác định repository, workflow và môi trường đang sử dụng phiên bản đó.
4. Phân loại ảnh hưởng: build failure, quyền mở rộng, secret exposure, artifact sai hoặc deploy sai.
5. Thu hồi credential nếu có nguy cơ lộ hoặc sử dụng sai.
6. Pin consumer về phiên bản đã xác minh hoặc áp dụng bản sửa khẩn cấp.
7. Xác minh build và deployment sau rollback.
8. Lưu log, provenance, audit và danh sách consumer.
9. Phát hành advisory và hướng dẫn khắc phục.
10. Phân tích nguyên nhân gốc và bổ sung kiểm tra trước release.

Nếu phiên bản có thể bị giả mạo hoặc tag bị di chuyển, ngừng tin vào tag và xác minh lại commit/digest từ nguồn đáng tin cậy trước khi tiếp tục.

### 9.4. Quyết định rollback dựa trên bằng chứng

Các tín hiệu cần xem xét:

- Tỷ lệ build failure tăng sau khi consumer cập nhật.
- Thời gian build hoặc queue tăng bất thường.
- Security gate thay đổi kết quả không có chủ đích.
- Permission hoặc secret scope mở rộng.
- Provenance không khớp.
- Artifact digest thay đổi ngoài dự kiến.
- Consumer bị ảnh hưởng vượt phạm vi canary.
- Lỗi deployment hoặc rollback tăng.

Không rollback chỉ dựa vào một cảnh báo chưa xác minh nếu có nguy cơ làm mất bản vá bảo mật quan trọng. Người sở hữu release cần cân nhắc mức độ nghiêm trọng, phạm vi và phương án thay thế an toàn.

## 10. Kiểm chứng quản lý phiên bản

### 10.1. Ma trận rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Cách kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| Consumer nhận thay đổi từ ref di động | Pin SHA hoặc digest | Thay tag trong môi trường thử | Consumer vẫn resolve đúng commit đã pin |
| Release tag bị di chuyển | Bảo vệ tag và audit | Thử thay đổi tag trong sandbox | Thay đổi bị chặn hoặc tạo cảnh báo |
| Bản mới phá vỡ consumer | Contract và integration test | Chạy consumer đại diện | Tương thích đạt hoặc release bị chặn |
| Quyền workflow tăng ngoài dự kiến | Review permission và policy test | So sánh quyền trước/sau | Không có quyền mới nếu chưa phê duyệt |
| Artifact không có nguồn gốc | Provenance và chữ ký | Xác minh release artifact | Digest, builder và source khớp |
| Consumer dùng phiên bản cũ dễ tổn thương | Inventory và deprecation policy | Quét các repository | Có owner, trạng thái và deadline |
| Rollout lan quá rộng | Canary và staged rollout | Dừng ở giai đoạn thử | Không mở rộng khi metric vượt ngưỡng |
| Rollback không tái lập được | Lưu artifact và digest cũ | Thực hiện rollback thử | Consumer resolve được phiên bản trước |
| Dependency bắc cầu thay đổi | Lockfile và inventory | So sánh dependency graph | Thay đổi được ghi nhận và review |

### 10.2. Kiểm tra định danh thực thi

Ở mỗi lần chạy, thu thập:

- Repository nguồn và path thành phần dùng chung.
- Release version và commit SHA đã resolve.
- Action, plugin và dependency version.
- Digest image hoặc artifact.
- Workflow run ID và commit của consumer.
- Builder identity và provenance.
- Kết quả security gate.
- Danh tính caller và quyền được cấp.

Dùng dữ liệu này để trả lời câu hỏi: một artifact cụ thể được tạo bởi pipeline logic nào? Nếu chỉ biết consumer khai báo `v2`, nhưng không biết `v2` đã resolve thành commit nào tại thời điểm build, bằng chứng chưa đủ để tái lập chính xác.

### 10.3. Kiểm tra cập nhật và rollback trong sandbox

Một bài kiểm tra vòng đời có thể gồm:

1. Consumer thử nghiệm pin vào phiên bản A.
2. Ghi nhận commit SHA và kết quả build.
3. Cập nhật sang phiên bản B.
4. Xác minh contract, quyền và artifact.
5. Mô phỏng lỗi tương thích có kiểm soát.
6. Dừng rollout và pin lại phiên bản A.
7. Xác minh build và metadata sau rollback.
8. Kiểm tra inventory phản ánh đúng trạng thái cuối.

Chạy trên repository thử nghiệm, dữ liệu giả và credential giới hạn. Không cố tình làm hỏng pipeline production để kiểm tra cơ chế rollback.

## 11. Những sai lầm thường gặp

**Dùng nhánh hoặc tag nổi làm phiên bản production.** Nội dung có thể thay đổi mà consumer không sửa cấu hình. Pin SHA hoặc digest và xác minh nguồn phát hành.

**Cho rằng SemVer tự bảo đảm an toàn.** Version number chỉ hữu ích khi quy tắc được tuân thủ. Thay đổi permission, secret hoặc trust policy cần review theo tác động bảo mật.

**Chỉ test ở repository nguồn.** Consumer có runtime, cấu trúc và quyền khác nhau. Dùng contract test và consumer đại diện.

**Không theo dõi dependency bắc cầu.** Workflow có thể pin reusable workflow nhưng action bên trong vẫn tham chiếu tag di động. Inventory cả chuỗi thành phần thực thi.

**Tự động cập nhật tất cả consumer.** Một lỗi trong phiên bản mới có thể ảnh hưởng toàn bộ tổ chức. Dùng canary, staged rollout và theo dõi metric.

**Không có release notes hoặc migration guide.** Consumer không biết thay đổi nào cần xử lý. Công bố input, quyền, runtime, dependency và deadline.

**Không lưu phiên bản trước.** Khi release mới gây lỗi, consumer không thể quay lại đúng nội dung đã chạy. Lưu commit, digest và artifact theo retention phù hợp.

**Rollback mã nhưng bỏ qua thay đổi dữ liệu hoặc quyền.** Trạng thái có thể vẫn sai sau khi pin phiên bản cũ. Đánh giá migration, secret, trust policy và deployment state.

**Không có inventory consumer.** Không thể xác định ai đang dùng phiên bản lỗi hoặc phiên bản hết hỗ trợ. Duy trì danh sách có nguồn và thời điểm cập nhật.

**Để phiên bản deprecated tồn tại vô thời hạn.** Rủi ro và chi phí bảo trì tiếp tục tăng. Đặt deadline, owner và quy trình exception.

## 12. Danh sách tự kiểm tra

Trước khi phát hành hoặc cập nhật template và pipeline dùng chung, hãy xác nhận:

- [ ] Đã xác định loại thành phần: template, reusable workflow, action, plugin hoặc build library.
- [ ] Đã công bố hợp đồng input, output, secret, permission và điều kiện thực thi.
- [ ] Input không tin cậy được kiểm tra và không tự cấp quyền.
- [ ] Có quy tắc versioning và phân loại breaking change.
- [ ] Consumer production pin vào định danh bất biến hoặc có cơ chế kiểm soát tương đương.
- [ ] Tag release được bảo vệ và ánh xạ tới commit cụ thể.
- [ ] Dependency trực tiếp và bắc cầu được khóa, kiểm tra nguồn và digest.
- [ ] Repository nguồn có owner, required review và release permission riêng.
- [ ] Release pipeline chạy test, scan và contract test.
- [ ] Artifact có digest và provenance có thể xác minh.
- [ ] Release notes nêu rõ quyền, secret, runtime và hành vi thay đổi.
- [ ] Có consumer inventory và ma trận tương thích đại diện.
- [ ] Rollout qua canary và theo dõi lỗi, thời gian build, security gate.
- [ ] Consumer cũ có owner, lý do và deadline migration.
- [ ] Artifact và metadata phiên bản trước còn sẵn sàng cho rollback.
- [ ] Đã thử cập nhật và rollback trong sandbox.
- [ ] Audit liên kết consumer, template version, commit, builder và artifact digest.

## Kết luận

Quản lý phiên bản template và pipeline dùng chung là một phần của bảo vệ chuỗi cung ứng CI/CD. Phiên bản có ý nghĩa giúp diễn đạt thay đổi; SHA và digest xác định chính xác nội dung được thực thi; hợp đồng và kiểm thử tương thích bảo vệ consumer; provenance và quyền phát hành được kiểm soát giúp xác minh nguồn gốc; rollout theo giai đoạn, inventory và deprecation giúp quản lý tác động trên toàn tổ chức. Một pipeline dùng chung chỉ đáng tin khi consumer có thể xác định đúng phiên bản đã chạy, biết quyền mà phiên bản đó sử dụng và có khả năng cập nhật hoặc quay lui bằng bằng chứng rõ ràng.

