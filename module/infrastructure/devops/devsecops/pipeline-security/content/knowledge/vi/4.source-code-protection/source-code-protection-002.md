# Bảo vệ nhánh, tag và điểm bắt đầu luồng phát hành

Nhánh và tag là những điểm tham chiếu quan trọng trong kho mã. Nhánh thường đại diện cho dòng phát triển hoặc trạng thái mã đã được chấp nhận; tag thường định danh một phiên bản được phát hành. Sự kiện push, tạo tag, tạo release hoặc thao tác chạy thủ công có thể kích hoạt pipeline với quyền tạo artifact, publish package hoặc triển khai. Nếu người dùng có thể thay đổi nhánh, di chuyển tag hoặc kích hoạt workflow đặc quyền mà không qua kiểm soát, họ có thể đưa mã chưa được thẩm định vào đường phát hành.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, bảo vệ nhánh, tag và trigger cần tạo thành một chuỗi kiểm soát thống nhất: thay đổi được review trước khi vào nhánh phát hành; tag chỉ được tạo từ revision đủ điều kiện; workflow được kích hoạt bởi sự kiện hợp lệ; và job phát hành xác minh nguồn gốc trước khi sử dụng quyền ghi hoặc triển khai. Tên main, tiền tố v hay trạng thái “release” không tự chứng minh nội dung an toàn.

## 1. Vai trò của nhánh, tag và trigger

**Nhánh (branch)** là tham chiếu có thể di chuyển đến commit mới. Nhánh làm việc cho phép phát triển song song; nhánh phát hành hoặc nhánh chính thường là điểm tập hợp các thay đổi đã qua review. Vì nhánh có thể được cập nhật liên tục, pipeline cần ghi lại commit SHA thực tế được kiểm tra và phát hành.

**Tag** là tham chiếu dùng để đánh dấu một revision, thường dùng cho phiên bản như v2.4.1. Tag có thể là lightweight tag hoặc annotated tag; annotated tag lưu metadata như người tạo, thông điệp và thời điểm, đồng thời có thể được ký. Tag không tự bất biến: nếu quyền repository cho phép, tag có thể bị xóa hoặc tạo lại để trỏ đến commit khác.

**Trigger** là sự kiện hoặc thao tác làm workflow bắt đầu. Các trigger phổ biến gồm:

- Push lên nhánh hoặc tạo tag.
- Pull request được mở, cập nhật, phê duyệt hoặc merge.
- Release được tạo, sửa hoặc phát hành.
- Người dùng khởi chạy workflow thủ công.
- Một workflow khác hoàn thành và kích hoạt workflow tiếp theo.
- Hệ thống bên ngoài gửi sự kiện hoặc yêu cầu dispatch.

Ba thành phần này liên kết với nhau. Branch policy quyết định thay đổi nào được chấp nhận; tag policy quyết định revision nào được gắn nhãn phát hành; trigger policy quyết định sự kiện nào được phép bắt đầu công việc và quyền nào job nhận được.

## 2. Bảo vệ nhánh phát hành

Nhánh chính và nhánh phát hành cần có quy tắc bảo vệ được quản lý ở cấp repository hoặc tổ chức. Tên nhánh không phải biện pháp bảo mật; các quy tắc cần được thực thi bởi nền tảng quản lý mã.

### 2.1. Yêu cầu review và phê duyệt

- Yêu cầu pull request thay vì cho phép đẩy trực tiếp vào nhánh phát hành.
- Quy định số lượng reviewer tối thiểu phù hợp với mức độ rủi ro; thay đổi workflow, script build, quyền token và cấu hình triển khai nên có reviewer chịu trách nhiệm về bảo mật hoặc nền tảng.
- Yêu cầu chủ sở hữu mã (CODEOWNERS hoặc cơ chế tương đương) review các đường dẫn nhạy cảm như thư mục workflow, script build, Dockerfile, manifest triển khai và policy.
- Hủy hiệu lực phê duyệt cũ khi commit thay đổi sau review, nếu nền tảng hỗ trợ.
- Yêu cầu giải quyết thảo luận review và ghi lại lý do cho mọi ngoại lệ.
- Hạn chế người có quyền bỏ qua review hoặc branch protection; quyền bypass phải được cấp riêng, giám sát và rà soát định kỳ.

Review cần đánh giá cả mã ứng dụng lẫn những thay đổi có thể làm thay đổi hành vi pipeline. Một pull request chỉ sửa vài dòng YAML có thể mở rộng quyền token, thay runner, thay trigger hoặc đưa secret vào job.

### 2.2. Bắt buộc kiểm tra tự động

Required status checks nên bao gồm những kiểm tra phù hợp với rủi ro của repository, ví dụ:

- Unit test, integration test và build.
- SAST, secret scanning và kiểm tra cấu hình.
- Dependency review, quét lỗ hổng package và container.
- Kiểm tra IaC, policy triển khai và workflow.
- Kiểm tra chữ ký hoặc tính toàn vẹn của những đầu vào quan trọng.

Chỉ chấp nhận kết quả kiểm tra gắn với đúng commit sẽ được merge. Cấu hình tên check ổn định, xác định ứng dụng hoặc hệ thống phát hành kết quả được tin cậy khi nền tảng hỗ trợ. Tránh tình trạng một workflow không đáng tin có thể tạo check trùng tên để làm thỏa mãn điều kiện bảo vệ. Với nhánh cập nhật thường xuyên, cân nhắc yêu cầu branch phải cập nhật với base branch hoặc sử dụng merge queue để kiểm tra trạng thái hợp nhất cuối cùng.

Không nên bật quá nhiều check mà không có chủ sở hữu. Mỗi check bắt buộc cần có người chịu trách nhiệm, mục đích rõ ràng và quy trình xử lý khi thất bại. Nếu check bị tắt, đổi tên hoặc được miễn trừ, thay đổi đó cũng cần được kiểm soát.

### 2.3. Giới hạn quyền push và xóa nhánh

Giới hạn người hoặc bot được phép push trực tiếp vào nhánh phát hành. Nếu có ngoại lệ cho tài khoản dịch vụ, chỉ cấp quyền cần thiết và dùng danh tính riêng. Ngăn xóa nhánh chính, force push hoặc viết lại lịch sử ở nhánh cần giữ tính toàn vẹn. Quyền quản trị có thể vượt qua một số quy tắc tùy nền tảng, vì vậy cần kiểm soát cả quyền admin và audit log của thao tác bypass.

Với nhánh bảo trì hoặc release branch, xác định rõ thời gian tồn tại, chủ sở hữu và điều kiện nhận bản vá. Không để nhiều nhánh phát hành cũ tiếp tục nhận thay đổi mà không có chính sách review tương đương.

## 3. Bảo vệ tag và định danh phiên bản

Tag phát hành thường là điểm khởi đầu của quá trình đóng gói hoặc publish. Nếu tag có thể bị di chuyển sau khi artifact được phát hành, cùng một phiên bản có thể trỏ đến nội dung khác nhau ở các thời điểm khác nhau. Điều này làm suy yếu khả năng truy vết và có thể khiến người dùng tải nhầm artifact.

### 3.1. Quy định ai được tạo, sửa hoặc xóa tag

- Dùng ruleset hoặc tag protection để giới hạn ai có thể tạo tag thuộc pattern phát hành, ví dụ v*.
- Hạn chế xóa tag và cấm hoặc kiểm soát việc di chuyển tag đã phát hành.
- Tách quyền tạo tag phát hành khỏi quyền ghi code thông thường nếu quy trình yêu cầu.
- Dùng tài khoản hoặc bot phát hành riêng, với quyền hẹp và audit log.
- Định nghĩa quy ước phiên bản, chẳng hạn Semantic Versioning, tiền tố và cách xử lý bản prerelease.
- Nếu nền tảng hỗ trợ immutable releases hoặc immutable tags, bật chính sách phù hợp sau khi đã kiểm tra tác động vận hành.

Không dùng tag phát hành như một nhãn có thể tùy ý cập nhật để “sửa” release. Nếu cần phát hành bản vá, tạo tag phiên bản mới và lưu quan hệ với bản trước.

### 3.2. Xác minh tag trỏ đến commit đủ điều kiện

Trước khi phát hành, xác minh:

1. Tag có đúng pattern và phiên bản hợp lệ không?
2. Tag có trỏ đến commit SHA đã xác định và được lưu trong log không?
3. Commit có nằm trong lịch sử của nhánh phát hành được bảo vệ hoặc có bằng chứng phê duyệt tương đương không?
4. Các required checks và review có đạt trên đúng commit đó không?
5. Tag có chữ ký hợp lệ nếu chính sách yêu cầu ký không?
6. Tag đã từng được dùng cho một artifact khác chưa? Nếu có, quy trình xử lý trùng lặp có ngăn thay thế âm thầm không?

Annotated tag có chữ ký giúp xác minh danh tính người hoặc hệ thống tạo tag và phát hiện thay đổi nội dung tag. Tuy nhiên, chữ ký hợp lệ không chứng minh commit được ký đã qua review hoặc đáp ứng security gate. Cần xác minh cả người ký, commit đích, nguồn gốc và chính sách phát hành.

### 3.3. Tránh nhầm tag với artifact

Tag định danh source revision; artifact digest định danh nội dung gói đã build. Cùng một tag có thể tạo ra artifact khác nhau nếu dependency, builder hoặc tham số build thay đổi. Vì vậy, release record nên liên kết tag, commit SHA, workflow revision, builder identity, dependency đầu vào, artifact digest và provenance. Sau khi phát hành, promote cùng digest qua các môi trường thay vì build lại chỉ dựa trên tên tag.

## 4. Kiểm soát các điểm bắt đầu luồng phát hành

Mỗi trigger có đặc tính tin cậy và quyền khác nhau. Cần lập danh sách trigger được phép, người có thể tạo sự kiện, workflow được chạy và quyền mà workflow có thể nhận.

| Trigger | Rủi ro chính | Kiểm soát nên có |
|---|---|---|
| Push lên nhánh chính | Thay đổi vào nhánh hoặc workflow có thể kích hoạt build/deploy | Branch protection, required checks, giới hạn quyền push và điều kiện job |
| Push tag | Tag có thể trỏ đến commit chưa được duyệt hoặc bị di chuyển | Tag ruleset, xác minh commit, chữ ký nếu cần và immutable release |
| Pull request | Mã chưa thẩm định có thể được thực thi | Quyền đọc tối thiểu, runner cô lập, không có secret phát hành |
| Release event | Release có thể được tạo hoặc sửa thủ công, không nhất thiết tương ứng với artifact đã xác minh | Xác minh tag, digest, provenance và quyền người tạo release |
| Workflow dispatch | Người khởi chạy có thể chọn branch, input hoặc môi trường không phù hợp | Giới hạn actor, validate input, bảo vệ environment và xác minh revision |
| Workflow run | Workflow sau có thể tin nhầm artifact hoặc dữ liệu từ workflow không tin cậy | Xác minh workflow nguồn, commit, artifact digest và quyền tải |
| Repository/external dispatch | Hệ thống ngoài có thể gửi dữ liệu hoặc yêu cầu kích hoạt | Xác thực sender, kiểm tra schema, chống replay và giới hạn quyền |

### 4.1. Push trigger

Push lên nhánh phát hành thường phù hợp để chạy CI sau khi thay đổi được merge. Tuy nhiên, một workflow chỉ lọc branches: [main] không thay thế branch protection. Nếu người dùng có thể push trực tiếp hoặc sửa workflow, trigger vẫn có thể chạy với mã chưa qua review.

Job có quyền publish hoặc deploy nên kiểm tra điều kiện branch và event ở cấp job, đồng thời dùng environment protection và danh tính riêng. Không cấp quyền ghi ở cấp workflow nếu chỉ một job cần quyền đó.

### 4.2. Tag trigger

Tag trigger thường dùng để bắt đầu quy trình release. Pattern v* chỉ lọc tên tag; nó không xác minh tag có được tạo bởi người được phép hoặc trỏ đến commit hợp lệ. Job phát hành phải xác minh tag và commit theo policy trước khi publish. Nếu logic xác minh được lưu trong chính revision chưa tin cậy mà tag đang trỏ đến, cần bảo đảm bước xác minh được tải từ nguồn workflow/policy đã được bảo vệ và cố định revision.

### 4.3. Release event

Một release trên nền tảng quản lý mã có thể được tạo thủ công hoặc bởi bot. Cần xác minh release gắn với tag được phép, tag trỏ đến commit đã qua review, artifact đính kèm có digest rõ ràng và actor có quyền tạo release. Sửa mô tả release có thể vô hại, nhưng thay tag hoặc thay asset là hành động ảnh hưởng đến tính toàn vẹn và cần audit.

### 4.4. Trigger thủ công

Workflow dispatch hữu ích cho triển khai có phê duyệt, rollback hoặc tác vụ vận hành. Input thủ công phải được xem là dữ liệu chưa tin cậy: kiểm tra kiểu, miền giá trị, tên môi trường và artifact digest. Không nhận đường dẫn script hoặc lệnh shell tùy ý làm input. Giới hạn actor được phép chạy workflow và dùng environment approval cho thao tác production.

Nếu người dùng có thể chọn branch khi khởi chạy, xác minh branch và commit thực tế được chạy. Không giả định người khởi chạy đã chọn đúng branch hoặc tag chỉ vì giao diện cung cấp danh sách.

### 4.5. Trigger từ workflow khác hoặc hệ thống ngoài

Với workflow_run hoặc cơ chế tương đương, workflow đích cần xác minh workflow nguồn, repository, event, branch, commit và artifact. Đặc biệt thận trọng khi workflow nguồn có thể chạy pull request chưa tin cậy. Artifact hoặc cache từ workflow nguồn là dữ liệu đầu vào, không phải bằng chứng tin cậy.

Với repository_dispatch hoặc webhook, xác thực sender, kiểm tra chữ ký hoặc credential của webhook, giới hạn loại sự kiện và validate payload. Có thể thêm nonce hoặc thời hạn để giảm nguy cơ replay. Payload không được biến trực tiếp thành shell command, tên file đặc quyền hoặc tham số deploy chưa kiểm tra.

## 5. Thiết kế workflow trigger với quyền tối thiểu

Ví dụ dưới đây minh họa việc tách trigger kiểm thử pull request, CI trên nhánh chính và release tag trong GitHub Actions. Đây là cấu hình lọc sự kiện, không phải toàn bộ cơ chế xác thực phát hành.

~~~yaml
name: source-and-release-events

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
    tags:
      - 'v*'

# Quyền mặc định chỉ đọc repository.
permissions:
  contents: read

jobs:
  pull-request-checks:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout proposed code
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests without release credentials
        run: ./ci/test.sh

  branch-ci:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout protected branch
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run trusted branch checks
        run: ./ci/branch-checks.sh

  release-validation:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Validate release tag and target commit
        uses: organization/security-actions/verify-release-ref@<reviewed-full-commit-SHA>
        with:
          protected-branch: main
~~~

Trong hệ thống thực tế, cần lưu ý:

- Pull request vẫn có thể chạy mã do contributor kiểm soát; runner phải cô lập và job không có secret phát hành.
- branches và tags là bộ lọc sự kiện. Chúng không thay thế branch ruleset, tag protection hoặc kiểm tra quyền actor.
- Bước validate release dùng action do nhóm bảo mật quản lý và được pin bằng commit SHA đầy đủ. Logic xác minh phải đến từ nguồn đã được bảo vệ; không thực thi script lấy từ revision của tag trước khi xác minh tag và commit.
- Job publish cần quyền ghi package/release riêng; job deploy cần danh tính OIDC riêng và environment protection.
- Không để workflow có quyền ghi hoặc deploy chỉ vì workflow cũng xử lý pull request.

## 6. Kiểm tra commit và nguồn gốc trước khi phát hành

Trước khi publish, release gate cần liên kết các định danh sau:

| Bằng chứng | Ý nghĩa | Kiểm tra |
|---|---|---|
| Tag và tag object | Tên phiên bản và metadata tạo tag | Pattern, người tạo, chữ ký và trạng thái tag |
| Commit SHA | Revision source được phát hành | Commit có nằm trong nhánh đủ điều kiện và đã qua checks không? |
| Workflow revision | Định nghĩa quy trình đã tạo artifact | Workflow có đến từ nguồn được bảo vệ và được phép không? |
| Builder identity | Hệ thống hoặc workload tạo artifact | Danh tính có được policy tin cậy không? |
| Artifact digest | Nội dung chính xác của artifact | Digest có khớp với artifact được kiểm tra và phê duyệt không? |
| Provenance/attestation | Bằng chứng source, builder và quá trình build | Chữ ký, subject, source và các thuộc tính bắt buộc có hợp lệ không? |

Không dùng tên file, tên release hoặc tag làm bằng chứng duy nhất. Tên có thể bị trùng hoặc thay đổi; digest và provenance giúp xác minh nội dung cụ thể. Nếu tag được ký, xác minh khóa công khai hoặc danh tính người ký theo trust store đã quản lý, đồng thời kiểm tra trạng thái thu hồi và thời hạn theo chính sách.

## 7. Quy trình ngoại lệ và thay đổi khẩn cấp

Đôi khi cần hotfix hoặc triển khai khẩn cấp. Quy trình ngoại lệ phải được định nghĩa trước, thay vì tắt toàn bộ branch protection khi có áp lực thời gian.

- Xác định nhóm người được phép phê duyệt ngoại lệ và điều kiện sử dụng.
- Ghi lý do, phạm vi, commit, tag, môi trường và thời hạn của ngoại lệ.
- Yêu cầu review bổ sung sau triển khai nếu không thể hoàn tất review trước đó.
- Giữ audit log của thao tác bypass, tạo tag, sửa release và triển khai.
- Thu hồi quyền ngoại lệ khi hết thời hạn và kiểm tra lại policy.
- Không cho phép ngoại lệ bỏ qua các kiểm soát tối thiểu như xác định commit, xác minh artifact và danh tính deploy.

Nếu phải tạo tag khẩn cấp, tag vẫn cần trỏ đến commit đã được xác định và lưu dấu vết. Nếu chưa có đủ bằng chứng để xác minh nguồn gốc, nên giới hạn môi trường và phạm vi phát hành theo quyết định quản trị rủi ro được ghi nhận.

## 8. Kiểm toán và giám sát thay đổi nhánh, tag, trigger

Audit log cần cho phép trả lời ai đã thay đổi quy tắc bảo vệ, ai đã push hoặc merge, ai tạo/xóa tag, workflow nào được kích hoạt và artifact nào được publish hoặc deploy.

Các sự kiện nên theo dõi:

- Thêm, sửa hoặc xóa branch ruleset, tag ruleset và required status checks.
- Thay đổi CODEOWNERS, quyền bypass, quyền admin hoặc danh sách người được push.
- Force push, xóa nhánh, tạo/xóa/di chuyển tag phát hành.
- Tạo, sửa hoặc xóa release và asset đính kèm.
- Thay đổi trigger, workflow permissions, environment protection, secret reference hoặc OIDC trust policy.
- Khởi chạy workflow thủ công, người khởi chạy, input, branch và commit thực tế.
- Kết quả xác minh tag, chữ ký, provenance, artifact digest và lần triển khai.

Nên gửi log đến hệ thống tập trung có quyền ghi riêng, bảo vệ khỏi sửa đổi bởi pipeline đang được giám sát và đồng bộ thời gian. Cảnh báo khi có thay đổi bảo vệ nhánh/tag ngoài quy trình, tag phát hành bị xóa hoặc di chuyển, workflow đặc quyền chạy từ nguồn bất thường hay release được tạo mà không có bằng chứng kiểm tra.

## 9. Checklist bảo vệ nhánh, tag và trigger

- [ ] Nhánh chính và nhánh phát hành có ruleset hoặc branch protection được bật.
- [ ] Merge yêu cầu pull request, review phù hợp và required checks gắn với đúng commit.
- [ ] Thay đổi workflow, script build, quyền token và manifest triển khai có chủ sở hữu review.
- [ ] Push trực tiếp, force push, xóa nhánh và quyền bypass được giới hạn.
- [ ] Tag phát hành có pattern rõ ràng và quyền tạo/xóa được kiểm soát.
- [ ] Tag đã phát hành không thể bị di chuyển âm thầm; có immutable policy nếu nền tảng hỗ trợ.
- [ ] Tag được xác minh trỏ đến commit đủ điều kiện; chữ ký được kiểm tra khi policy yêu cầu.
- [ ] Trigger pull request không cấp secret hoặc quyền publish/deploy.
- [ ] Trigger tag và release xác minh actor, tag, commit, workflow và artifact.
- [ ] Workflow dispatch kiểm tra actor, input, branch, commit và environment.
- [ ] Workflow run và webhook xác minh nguồn, payload và artifact trước khi sử dụng.
- [ ] Job publish và deploy có quyền riêng, danh tính riêng và phê duyệt theo môi trường.
- [ ] Audit log lưu được thay đổi policy, thao tác tag, trigger, release và deploy.

## Kết luận

Bảo vệ nhánh, tag và trigger là cách kiểm soát ai có thể đưa mã vào đường phát hành và điều kiện nào cho phép pipeline sử dụng quyền nhạy cảm. Nhánh cần review và kiểm tra bắt buộc; tag cần được quản lý như định danh phiên bản có thể bị thay đổi; trigger cần phân biệt rõ mã chưa thẩm định với luồng phát hành. Khi các chính sách này được nối với commit SHA, artifact digest, provenance, danh tính job và audit log, nhóm có thể truy vết và xác minh mỗi lần phát hành từ thay đổi ban đầu đến môi trường đích.
