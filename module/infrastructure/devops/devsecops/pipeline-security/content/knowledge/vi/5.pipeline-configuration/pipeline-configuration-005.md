# Script trong kho mã chịu cùng ranh giới tin cậy với nguồn được checkout

Pipeline CI/CD thường gọi script nằm trong repository để cài dependency, chạy kiểm thử, biên dịch, đóng gói hoặc triển khai. Những script này là mã thực thi. Khi runner checkout một revision, script trong revision đó có thể do contributor kiểm soát và có thể thực hiện mọi hành động mà job được phép thực hiện. Việc workflow được lưu trong repository chính, chạy trên nền tảng CI đáng tin cậy hoặc được khởi chạy bởi một sự kiện hợp lệ không làm cho script trong workspace tự động trở nên đáng tin.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần xem script, Makefile, task runner, hook cài đặt, Dockerfile, cấu hình build và local action được checkout như một phần của mã nguồn đầu vào. Ranh giới tin cậy của script phụ thuộc vào revision đã checkout, cách script được gọi, quyền của job, runner, credential và network mà tiến trình có thể truy cập. Mục tiêu là bảo đảm mã chưa thẩm định chỉ chạy trong môi trường có quyền tối thiểu, còn tác vụ có đặc quyền chỉ sử dụng logic đã được kiểm soát và nguồn đầu vào đã xác minh.

## 1. Vì sao script trong repository là mã thực thi?

Một lệnh trong workflow trông có vẻ đơn giản có thể gọi nhiều lớp mã khác nhau. Ví dụ, lệnh chạy test có thể kích hoạt script shell, Makefile, npm lifecycle hook, plugin build, mã test, Docker build instruction hoặc công cụ do dependency cung cấp. Các thành phần này đều có thể chạy trong cùng job và thừa hưởng quyền của tiến trình cha.

Các dạng script thường gặp:

- Script shell hoặc PowerShell trong thư mục ci, scripts, build hoặc ops.
- Makefile, Gradle task, Maven plugin, npm script, package lifecycle hook và task runner.
- Script được gọi từ test, lint, migration hoặc công cụ đóng gói.
- Dockerfile và build context có thể thực thi lệnh trong quá trình tạo image.
- Local action, composite action hoặc reusable workflow lấy từ repository.
- Script được tải từ repository khác, package registry, URL hoặc artifact.
- Script triển khai, migration hoặc rollback có quyền tác động đến môi trường đích.

Một file có tên test.sh không nhất thiết chỉ kiểm thử. Nó có thể đọc biến môi trường, gọi API, tạo tiến trình con, truy cập filesystem hoặc gửi dữ liệu qua mạng. Vì vậy, quyết định thực thi script phải dựa trên nguồn gốc và quyền của job, không dựa vào tên file hay thư mục chứa nó.

## 2. Workflow tin cậy không làm workspace trở nên tin cậy

Một pipeline có ít nhất hai loại nội dung cần đánh giá riêng:

1. **Định nghĩa điều phối:** workflow hoặc cấu hình do nền tảng CI dùng để quyết định trigger, job, runner, permission và các bước.
2. **Mã được checkout:** ứng dụng, script, test, build configuration, local action và các file khác mà job lấy từ revision của repository.

Hai loại nội dung này có thể đến từ những revision hoặc ngữ cảnh tin cậy khác nhau. Một workflow có thể được nền tảng chọn theo quy tắc sự kiện, nhưng sau đó checkout mã từ pull request và chạy script của pull request. Trong trường hợp đó, workflow có thể được quản lý ở một ngữ cảnh, còn script được thực thi vẫn do contributor kiểm soát.

~~~mermaid
flowchart TD
    A["Sự kiện CI / Pull request"] --> B["Nền tảng chọn workflow"]
    B --> C["Workflow xác định quyền và runner"]
    C --> D["Checkout một revision"]
    D --> E["Script, test, build config và local action"]
    E --> F["Tiến trình chạy với quyền của job"]
    F --> G["Filesystem / Secret / Network / Artifact"]
~~~

Khi đánh giá một bước thực thi, cần xác định:

- Workflow nào đã khởi chạy và workflow revision nào được sử dụng?
- Checkout action lấy branch, merge commit hay commit SHA nào?
- Các script được gọi đến từ checkout đó hay từ một nguồn khác?
- Script có gọi tiếp package hook, plugin, local action hoặc script con nào không?
- Job được cấp token, secret, quyền hệ điều hành và network nào?
- Kết quả của script được ghi vào log, cache, artifact hoặc hệ thống nào?

Không suy ra mức độ tin cậy của script chỉ từ nơi lưu workflow. Cần truy vết đến chính file được thực thi và toàn bộ thành phần mà nó gọi.

## 3. Các đường đưa script chưa tin cậy vào job

| Đường đầu vào | Ví dụ | Vì sao cần coi là chưa thẩm định |
|---|---|---|
| Pull request | Contributor sửa ci/test.sh hoặc package.json | Người gửi có thể thay đổi nội dung script và lệnh được workflow gọi |
| Thay đổi dependency | Thêm package có lifecycle hook | Cài package có thể chạy mã của package trong job |
| Build configuration | Sửa Makefile, Gradle plugin, Dockerfile | Build có thể thực thi lệnh mới hoặc tải thêm công cụ |
| Local action | Workflow gọi đường dẫn action trong workspace | Nội dung action đến từ revision đã checkout |
| Script tải từ ngoài | Lấy script qua URL hoặc branch khác | Nội dung có thể thay đổi hoặc nguồn có thể bị chiếm |
| Artifact hoặc cache | Khôi phục file thực thi từ job khác | Producer có thể không đáng tin hoặc dữ liệu đã bị thay đổi |
| Input của người dùng | Tên môi trường, đường dẫn hoặc tham số truyền vào script | Dữ liệu có thể làm thay đổi cách script chọn lệnh hoặc tài nguyên |

Rủi ro thường không nằm ở lệnh gọi script đơn lẻ mà ở chuỗi phụ thuộc. Ví dụ, một lệnh cài package có thể chạy hook; hook có thể gọi script build; script build có thể tải một binary khác. Threat model phải theo dõi chuỗi thực thi đến nơi có quyền hoặc dữ liệu nhạy cảm.

## 4. Mã độc có thể lạm dụng quyền của job như thế nào?

Khi script độc hại chạy, nó thường thừa hưởng quyền của runner process. Tùy cấu hình, nó có thể:

- Đọc biến môi trường, file cấu hình hoặc credential được gắn vào job.
- Sử dụng token được lưu trong cấu hình Git hoặc được cung cấp bởi action checkout.
- Đọc source riêng tư và file trong workspace.
- Gọi API bằng danh tính workload hoặc token OIDC nếu job được phép yêu cầu token.
- Ghi dữ liệu vào log, artifact, cache hoặc registry mà job có quyền ghi.
- Truy cập dịch vụ nội bộ qua network của runner.
- Thay đổi file được dùng ở bước sau hoặc cài công cụ tồn tại trong runner dùng chung.

Chuỗi tấn công điển hình:

1. Contributor thêm thay đổi vào script hoặc dependency.
2. Workflow chạy mã đó trong job kiểm thử hoặc build.
3. Job có quyền cao hơn mức cần thiết, ví dụ secret publish hoặc token ghi repository.
4. Script đọc credential hoặc sử dụng quyền của job trực tiếp.
5. Credential hoặc dữ liệu được đưa ra ngoài qua network, log, artifact, cache hoặc API được phép.
6. Kẻ tấn công dùng quyền bị chiếm để đọc dữ liệu, sửa mã, publish package hoặc tác động đến môi trường triển khai.

~~~mermaid
flowchart TD
    A["Pull request thay đổi script hoặc dependency"] --> B["Workflow checkout revision"]
    B --> C["Job chạy script"]
    C --> D{"Job có quyền nhạy cảm?"}
    D -->|Không| E["Tác động giới hạn bởi runner và quyền job"]
    D -->|Có| F["Đọc secret hoặc sử dụng token"]
    F --> G["Truy cập network / API / artifact"]
    G --> H["Lộ dữ liệu hoặc thay đổi tài nguyên"]
~~~

Điều này giải thích vì sao việc che secret trong log không đủ. Mã chạy trong job có thể đọc secret trước khi nền tảng lọc log, hoặc gửi dữ liệu qua một kênh không phải log.

## 5. Kiểm soát trước khi gọi script

Trước mỗi bước chạy script, xác định nguồn và revision của script. Nếu script đến từ pull request hoặc nguồn ngoài chưa được phê duyệt, chỉ chạy trong job được thiết kế cho mã không tin cậy.

### 5.1. Phân loại bước theo mức quyền

| Loại bước | Ví dụ | Quyền nên cấp |
|---|---|---|
| Kiểm thử mã pull request | Unit test, lint, static analysis | Đọc source; không có secret phát hành; runner cô lập |
| Build candidate | Compile, đóng gói thử | Quyền đọc dependency và ghi artifact tạm trong namespace giới hạn |
| Publish | Đẩy package hoặc image đã kiểm tra | Token ghi registry chỉ trong job publish và chỉ cho package cần thiết |
| Ký artifact | Ký package, image hoặc attestation | Danh tính ký riêng, chỉ cấp sau khi xác minh đầu vào và builder |
| Deploy | Cập nhật staging hoặc production | Workload identity riêng, environment approval và quyền trên đúng đích |
| Migration hoặc rollback | Thay đổi schema hoặc trạng thái môi trường | Danh tính chuyên biệt, phạm vi tài nguyên hẹp và audit đầy đủ |

Không cấp secret hoặc token ghi ở cấp toàn workflow nếu chỉ một job cần chúng. Job kiểm thử mã chưa thẩm định không được dùng chung quyền với job publish hoặc deploy.

### 5.2. Cố định revision và xác minh checkout

Checkout theo branch có thể lấy nội dung khác nhau ở những lần chạy khác nhau. Với release hoặc thao tác đặc quyền, ghi nhận và xác minh commit SHA được sử dụng. Nếu cần chạy script từ một revision tin cậy, hãy checkout chính revision đã được bảo vệ vào đường dẫn riêng và xác minh SHA trước khi thực thi.

Không dùng tên branch hoặc tag làm bằng chứng duy nhất. Một tham chiếu có thể di chuyển; commit SHA và artifact digest giúp định danh nội dung cụ thể. Với script từ repository bên ngoài, pin commit SHA hoặc phiên bản bất biến, kiểm tra nguồn và review thay đổi trước khi nâng cấp.

### 5.3. Không thực thi mã chưa tin cậy trong job có secret

Với pull request từ fork hoặc nguồn chưa được thẩm định:

- Không tham chiếu secret phát hành, khóa ký, credential cloud hoặc mật khẩu môi trường thật.
- Chỉ cấp quyền đọc cần thiết cho source.
- Tắt lưu credential của checkout nếu job không cần thao tác Git có xác thực sau checkout.
- Dùng runner ephemeral hoặc môi trường sạch cho mỗi job.
- Giới hạn network và không cấp quyền truy cập hệ thống nội bộ.
- Không chuyển cache, artifact hoặc output do job tạo sang job đặc quyền mà chưa xác minh nguồn và nội dung.

Đặc biệt thận trọng với pull_request_target hoặc sự kiện tương đương chạy workflow trong ngữ cảnh repository đích. Không checkout và chạy script từ head của pull request trong job giữ quyền hoặc secret của repository đích.

## 6. Ví dụ tách kiểm thử mã chưa thẩm định khỏi tác vụ đặc quyền

Ví dụ dưới đây minh họa job kiểm thử pull request chỉ có quyền đọc và không lưu credential checkout. Script test vẫn là mã chưa tin cậy, do đó runner cần được cô lập.

~~~yaml
name: pull-request-validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout proposed source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run repository test script
        run: ./ci/test.sh
~~~

Ở đây, workflow không truyền secret vào job. Tuy vậy, nếu ci/test.sh hoặc dependency bị thay đổi độc hại, chúng vẫn có thể đọc dữ liệu trong workspace và sử dụng quyền đọc source của job. Vì vậy, không nên đặt dữ liệu bí mật trong workspace hoặc cache dùng chung.

Một tác vụ đặc quyền có thể chạy sau khi thay đổi đã được merge vào branch được bảo vệ. Job đó phải xác minh commit và dùng script từ revision đã được chấp nhận. Nếu cần script điều khiển từ repository bảo mật riêng, tham chiếu action hoặc script bằng revision đã pin, review và quản lý độc lập. Tránh tải script từ branch mặc định có thể thay đổi ngay trong lúc phát hành.

## 7. Script tin cậy điều khiển cách xử lý mã chưa tin cậy

Một số pipeline cần dùng logic kiểm soát được quản lý độc lập với mã của pull request. Ví dụ, policy gate có thể cần đánh giá artifact hoặc xác minh digest mà không thực thi script từ workspace của contributor.

Thiết kế nên giữ ranh giới rõ:

1. Lấy policy hoặc công cụ kiểm tra từ nguồn được quản lý, pin revision và xác minh tính toàn vẹn.
2. Lấy mã hoặc artifact cần kiểm tra như dữ liệu đầu vào.
3. Truyền đường dẫn, commit SHA hoặc digest qua tham số đã kiểm tra.
4. Không source, import hoặc evaluate file từ workspace chưa tin cậy.
5. Chạy validator với quyền đọc tối thiểu; chỉ bước tiếp theo mới nhận quyền publish/deploy nếu policy đạt.

Ví dụ minh họa: validator được pin từ repository quản trị bảo mật và nhận digest của artifact cần kiểm tra. Tên action và SHA dưới đây là placeholder cần thay bằng nguồn đã được phê duyệt.

~~~yaml
steps:
  - name: Validate candidate artifact
    uses: organization/security-actions/verify-artifact@<reviewed-full-commit-SHA>
    with:
      artifact-digest: ${{ needs.build.outputs.digest }}
      source-commit: ${{ github.sha }}
~~~

Validator không nên thực thi script được đóng gói bên trong artifact để xác minh artifact đó. Nó cần đọc metadata, kiểm tra chữ ký, provenance, digest và policy bằng công cụ độc lập. Nếu kiểm tra cần phân tích định dạng phức tạp, thực hiện trong sandbox có quyền tối thiểu.

## 8. Kiểm soát dependency và lệnh build có tác dụng phụ

Nhiều công cụ build thực thi mã trong quá trình cài đặt hoặc biên dịch. Ví dụ package manager có thể chạy lifecycle script; plugin build có thể thực thi mã tùy chỉnh; Dockerfile có thể chạy lệnh trong build stage; test framework có thể nạp plugin. Do đó, chỉ review file script được gọi trực tiếp là chưa đủ.

Các kiểm soát nên có:

- Dùng lockfile và registry được phê duyệt để cố định dependency.
- Rà soát dependency mới, plugin, build extension và lifecycle hook.
- Tắt script cài đặt tự động nếu hệ sinh thái hỗ trợ và dự án không cần; nếu cần, cho phép theo danh sách đã đánh giá.
- Pin action và công cụ build theo revision hoặc phiên bản bất biến.
- Quét lỗ hổng và kiểm tra nguồn package trước khi đưa vào build release.
- Không cấp secret cho bước cài dependency hoặc build mã chưa thẩm định.
- Dùng network policy để hạn chế tải binary hoặc script từ nguồn không được phép.

Không thể chỉ dựa vào checksum để kết luận package an toàn. Checksum xác nhận nội dung tải về khớp với giá trị tham chiếu; cần tin cậy cả nguồn cung cấp giá trị tham chiếu và quy trình review phiên bản.

## 9. Cô lập runner và quản lý trạng thái giữa các bước

Script chạy trong runner có thể tạo file, process nền, sửa PATH, thay công cụ hoặc ghi vào cache. Nếu runner được tái sử dụng, trạng thái đó có thể ảnh hưởng đến job sau.

- Ưu tiên runner ephemeral, được tạo từ image chuẩn và hủy sau job.
- Tách runner cho pull request công khai, build nội bộ, publish và deploy.
- Không chia sẻ workspace hoặc thư mục chứa credential giữa job có mức tin cậy khác nhau.
- Kiểm soát cache key, quyền ghi và nguồn tạo cache; không khôi phục cache do job chưa tin cậy tạo vào job đặc quyền.
- Xóa file tạm, process và credential theo quy trình có kiểm chứng khi không thể dùng runner dùng một lần.
- Giới hạn quyền hệ điều hành, container privilege, Docker socket và network của runner.

Nếu cần truyền output giữa các job, chỉ truyền dữ liệu cần thiết. Với artifact thực thi, xác minh digest, nguồn tạo và nội dung trước khi sử dụng. Không coi artifact upload thành công là bằng chứng artifact an toàn.

## 10. Rà soát script và thay đổi trong pull request

Các file có khả năng thay đổi cách pipeline thực thi nên được coi là đường dẫn nhạy cảm. Có thể dùng CODEOWNERS hoặc cơ chế review tương đương cho:

- Thư mục ci, scripts, build, ops và deploy.
- Workflow và local action.
- Makefile, package manifest, lockfile và cấu hình task runner.
- Dockerfile, build context, image definition và entrypoint.
- Script migration, release, signing, publish và rollback.
- File cấu hình runner, secret reference và permission policy.

Reviewer nên xem xét:

1. Script mới có đọc biến môi trường, token hoặc file nhạy cảm không?
2. Có gọi lệnh shell qua input chưa kiểm tra hoặc dùng eval không?
3. Có tải và thực thi mã từ URL hoặc branch không cố định không?
4. Có thay đổi dependency, lifecycle hook, plugin hoặc Docker build step không?
5. Có ghi dữ liệu ra log, artifact, cache hoặc endpoint ngoài không?
6. Có thay đổi quyền workflow, runner, network hoặc environment không?
7. Script có thể chạy trong job nào và job đó có được cấp secret không?

Review nên kiểm tra đường gọi gián tiếp. Một script không thay đổi có thể trở nên nguy hiểm nếu pull request thêm dependency mới hoặc thay cấu hình để script nạp plugin khác.

## 11. Phát hiện và ứng phó khi script vượt ranh giới

### 11.1. Tín hiệu phát hiện

- Job kiểm thử hoặc pull request yêu cầu secret, quyền ghi hay OIDC token không cần thiết.
- Script mới thêm lệnh gửi dữ liệu đến domain hoặc địa chỉ IP lạ.
- Thay đổi bất thường trong package lifecycle, Makefile, Dockerfile, local action hoặc task runner.
- Runner tạo process nền, thay PATH, sửa cấu hình Git hoặc tạo file ngoài workspace dự kiến.
- Token của job được sử dụng sau khi job kết thúc hoặc từ một nguồn khác thường.
- Artifact, cache hoặc log chứa file cấu hình, token hoặc dữ liệu không thuộc đầu ra dự kiến.
- Job chạy script từ branch hoặc revision khác với commit đã được review.

Telemetry cần liên kết event, repository, commit SHA, workflow revision, job ID, runner identity, script hoặc action được thực thi, quyền token và các đích network quan trọng. Không ghi secret thô vào log.

### 11.2. Ứng phó

1. Dừng job và cô lập runner liên quan; nếu runner dùng chung, tạm ngừng các job tiếp theo trên runner đó.
2. Thu hồi hoặc xoay vòng secret/token mà tiến trình có thể đã đọc; rà soát quyền OIDC và session cloud.
3. Bảo toàn log, runner metadata, workflow revision, commit, cache và artifact để điều tra.
4. Xác định script, dependency, local action hoặc build step đã thực thi và những hệ thống nó có thể truy cập.
5. Kiểm tra repository, registry, cloud resource và môi trường đích để tìm thay đổi trái phép.
6. Làm sạch hoặc thay runner, loại bỏ dependency/script bị ảnh hưởng và sửa quyền job.
7. Build lại từ commit và builder đã xác minh; xác minh digest/provenance trước khi phát hành lại.

Nếu secret có thể đã bị đọc, xóa file chứa secret khỏi workspace không thu hồi được bản sao đã bị lấy. Cần revoke hoặc rotate credential và đánh giá mọi tài nguyên mà credential đó có thể truy cập.

## 12. Checklist đánh giá một lệnh chạy script

- [ ] Đã xác định chính xác file script và revision chứa file đó.
- [ ] Đã xác định workflow và sự kiện kích hoạt job.
- [ ] Đã rà soát các script, hook, plugin và action được gọi gián tiếp.
- [ ] Đã phân loại mã đầu vào là đã thẩm định hay chưa thẩm định.
- [ ] Job có quyền tối thiểu và không đưa secret vào mã chưa thẩm định.
- [ ] Checkout không lưu credential nếu job không cần xác thực Git sau đó.
- [ ] Runner sạch, cô lập và không chia sẻ trạng thái với job đặc quyền.
- [ ] Dependency, action và script tải ngoài được pin và xác minh nguồn.
- [ ] Input được kiểm tra và không được biến thành lệnh hoặc mã thực thi.
- [ ] Network, log, cache và artifact được giới hạn theo nhu cầu.
- [ ] Job đặc quyền dùng logic kiểm soát từ nguồn được quản lý độc lập.
- [ ] Có log để truy vết commit, workflow, job, runner và hành động của credential.

## Kết luận

Script trong repository là một phần của mã nguồn được checkout và phải chịu cùng đánh giá tin cậy với revision chứa nó. Một workflow được bảo vệ vẫn có thể thực thi script chưa thẩm định nếu job checkout pull request, cài dependency có hook hoặc gọi local action từ workspace đó. Bảo vệ pipeline đòi hỏi xác định chính xác nguồn và revision của từng script, rà soát cả chuỗi thực thi gián tiếp, tách job theo quyền, cô lập runner và không cung cấp secret cho mã chưa được thẩm định. Với tác vụ đặc quyền, dùng logic kiểm soát từ nguồn đã được quản lý, xác minh artifact bằng digest và provenance, đồng thời lưu audit trail để điều tra khi có dấu hiệu vượt ranh giới.
