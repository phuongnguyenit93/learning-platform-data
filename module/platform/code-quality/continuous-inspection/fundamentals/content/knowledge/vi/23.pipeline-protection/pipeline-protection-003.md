# Nguy cơ thực thi mã pull request với quyền của nhánh chính

Pipeline CI thường phải build, cài dependency, chạy test và phân tích mã của pull request (PR). Những bước này thực thi nội dung do PR cung cấp: script build, cấu hình package, plugin, test, Dockerfile, mã nguồn và đôi khi cả workflow. Nếu PR đến từ nguồn chưa được tin cậy nhưng job chạy với secret, token có quyền ghi, credential triển khai hoặc runner có quyền truy cập rộng, nội dung PR có thể sử dụng các quyền đó ngoài mục đích kiểm tra.

Rủi ro không chỉ xuất hiện khi một PR cố ý chứa mã độc. Một thay đổi tưởng như bình thường trong script cài đặt, plugin build hoặc test cũng có thể chạy lệnh tùy ý trong môi trường CI. Khi job có quyền tương đương workflow đáng tin cậy của nhánh chính, ranh giới giữa “kiểm tra mã đóng góp” và “thực hiện hành động của repository” bị xóa nhòa.

Đối với quy trình kiểm tra chất lượng mã liên tục, nguyên tắc quan trọng là **mã PR chưa được tin cậy phải chạy trong môi trường không có quyền của nhánh chính**. Build, test và scanner cần đủ dữ liệu để phân tích, nhưng không cần quyền publish, deploy, thay đổi branch policy hoặc đọc bí mật không liên quan. Các hành động đặc quyền cần được tách riêng, kiểm tra đầu vào và chỉ chạy sau khi nguồn thay đổi đã qua ranh giới tin cậy phù hợp.

## Vì sao mã PR được xem là đầu vào không tin cậy?

PR có thể được tạo bởi thành viên trong tổ chức, bot, contributor bên ngoài hoặc một fork. Ngay cả contributor có tài khoản hợp lệ cũng có thể gửi thay đổi chưa được review. Việc PR được mở trên repository nội bộ không có nghĩa mọi dòng lệnh trong đó đã được phê duyệt.

Khi CI xử lý PR, nó có thể thực thi nhiều thành phần do PR kiểm soát:

- Script được gọi từ `package.json`, Makefile, Gradle, Maven hoặc build tool khác.
- Plugin, dependency hook, compiler plugin, annotation processor và custom task.
- Unit test, integration test, test fixture và script tạo dữ liệu.
- Dockerfile, container build step, shell script và file cấu hình.
- Workflow hoặc action được tham chiếu trong repository, tùy loại event và nền tảng.
- File cấu hình scanner, formatter hoặc công cụ phân tích.
- Artifact do job trước tạo ra và job sau tải về.

Một lệnh như `npm install`, `mvn test`, `./gradlew test` hoặc `make verify` không chỉ đọc source. Nó có thể tải dependency, chạy plugin và thực thi script trong repository. Vì vậy, “chỉ chạy test” vẫn là thực thi mã PR.

### Ví dụ về ranh giới tin cậy

Giả sử repository có nhánh `main` chứa workflow phát hành với quyền tạo release và publish package. Một PR thay đổi script test. Nếu pipeline PR chạy script đó trong job có token ghi repository hoặc credential publish, script có thể đọc biến môi trường mà job được cấp và gửi dữ liệu ra ngoài qua network.

Kết quả kiểm tra mã có thể vẫn hiển thị `passed`, nhưng credential đã bị lộ. CI đã thực hiện đúng lệnh được cấu hình; vấn đề nằm ở việc job trao quyền không cần thiết cho mã chưa được tin cậy.

## Những tài sản có thể bị lộ hoặc bị sử dụng sai

Khi đánh giá pipeline, hãy lập danh sách quyền và dữ liệu mà job có thể truy cập:

| Tài sản | Rủi ro nếu PR code truy cập được | Ví dụ biện pháp bảo vệ |
|---|---|---|
| Repository secrets | Lộ token, mật khẩu, signing key hoặc credential dịch vụ. | Không cấp secrets cho job chạy mã không tin cậy; tách job đặc quyền. |
| CI job token | Đọc hoặc ghi repository, tạo tag/release, sửa PR hay workflow. | Cấu hình quyền tối thiểu và chỉ cấp quyền ghi ở job cần thiết. |
| Cloud credentials | Truy cập storage, database, registry hoặc tài nguyên cloud. | Dùng identity ngắn hạn, giới hạn audience/scope và không cấp cho PR job. |
| Package registry token | Publish package giả hoặc ghi đè artifact. | Chỉ publish sau merge/release trong workflow tin cậy. |
| Signing key/certificate | Ký artifact không được phê duyệt hoặc giả mạo nguồn phát hành. | Giữ khóa trong hệ thống ký riêng, không đưa vào runner PR. |
| Deployment credentials | Triển khai thay đổi ngoài quy trình hoặc truy cập môi trường. | Không cấp quyền deploy cho PR validation. |
| Runner filesystem | Đọc workspace, cache, file cấu hình hoặc dữ liệu còn sót từ job trước. | Runner tạm thời, workspace cô lập và dọn sạch sau mỗi run. |
| Network nội bộ | Kết nối dịch vụ chỉ có thể truy cập từ mạng CI. | Hạn chế egress và tách runner không tin cậy khỏi mạng nội bộ. |
| Artifact và cache | Đưa dữ liệu giả hoặc đầu vào bị đầu độc vào job đặc quyền sau đó. | Xác minh nguồn, metadata và nội dung trước khi dùng; không thực thi artifact PR trong job tin cậy. |

Không chỉ secret được lưu trong kho CI mới cần bảo vệ. Token có thể được tạo tự động, credential từ cloud identity, socket Docker, SSH agent, file cấu hình package manager và quyền truy cập metadata service đều có thể là tài sản nhạy cảm.

## Cách mã PR có thể chạy trong pipeline

Mã không tin cậy có thể được thực thi ở nhiều bước tưởng như chỉ phục vụ build:

1. **Checkout:** runner tải source và file cấu hình của PR.
2. **Cài dependency:** package manager chạy lifecycle script hoặc plugin được khai báo trong dependency.
3. **Build:** build script, compiler plugin, task hoặc annotation processor được thực thi.
4. **Test:** test code và fixture chạy trong cùng process hoặc môi trường có thể truy cập biến môi trường.
5. **Phân tích:** scanner có thể nạp plugin, script hoặc cấu hình từ repository.
6. **Đóng gói:** Dockerfile hoặc script đóng gói có thể chạy lệnh tùy ý.
7. **Publish kết quả:** job gửi comment, upload artifact hoặc cập nhật status bằng token được cấp.

Vì thế, bảo vệ không thể chỉ dựa vào việc “không chạy file `.sh`”. Hãy xem mọi bước tiêu thụ nội dung PR như một điểm thực thi tiềm năng, kể cả lệnh build và test tiêu chuẩn.

## Những kiểu trigger cần phân biệt

Các nền tảng CI/SCM cung cấp nhiều loại event. Tên và quyền cụ thể khác nhau, nhưng cần phân biệt hai nhóm:

- **Trigger dành cho kiểm tra mã chưa tin cậy:** chạy build/test/analyze với quyền tối thiểu và môi trường cô lập.
- **Trigger chạy trong ngữ cảnh tin cậy của repository đích:** có thể nhận quyền hoặc secrets của repository cơ sở; chỉ phù hợp cho thao tác metadata hạn chế và đầu vào đã được kiểm soát.

Không chọn trigger chỉ vì nó giúp workflow có thể đọc secret hoặc ghi comment. Hãy hiểu workflow được lấy từ nhánh nào, token được cấp quyền gì, secret nào có sẵn, runner nào được dùng và mã nào thực sự được thực thi.

### PR từ fork và trigger thông thường

Với PR từ fork, nhiều nền tảng mặc định giới hạn quyền token và không cung cấp repository secrets cho workflow chạy mã PR. Đây là lớp bảo vệ hữu ích, nhưng cần xác minh cấu hình thực tế của tổ chức và nền tảng. Không nên giả định mọi CI provider đều có cùng mặc định.

Nếu job PR chỉ cần build, test, coverage và static analysis, hãy dùng quyền đọc tối thiểu hoặc token không có quyền ghi. Tránh đưa secret vào environment, file cấu hình, command-line argument hoặc artifact mà tiến trình test có thể đọc.

PR nội bộ cũng cần được xử lý thận trọng. Contributor nội bộ có thể vô tình hoặc cố ý thêm script nguy hiểm; việc họ có quyền mở PR không đồng nghĩa họ được quyền sử dụng credential phát hành. Hãy áp dụng nguyên tắc least privilege cho tất cả PR validation, sau đó chỉ mở rộng quyền trong workflow đặc quyền có kiểm soát.

### Trigger có ngữ cảnh quyền của repository đích

Một số nền tảng có trigger chạy workflow theo cấu hình của nhánh cơ sở, đồng thời cấp quyền hoặc secrets của repository đích. Trên GitHub Actions, `pull_request_target` là ví dụ cần đặc biệt chú ý: workflow lấy định nghĩa từ nhánh cơ sở và chạy trong ngữ cảnh của repository cơ sở, nên có thể có quyền ghi và secrets theo cấu hình.

Trigger này hữu ích cho thao tác metadata như gắn label hoặc phản hồi PR, nhưng nguy hiểm nếu workflow checkout head của PR rồi chạy script, test, build, package install hoặc action do PR kiểm soát. Khi đó, mã không tin cậy được thực thi trong job có quyền của repository cơ sở.

Quy tắc an toàn:

- Không checkout và thực thi mã PR trong job đặc quyền chỉ để lấy quyền comment hoặc đọc secret.
- Không chạy workflow, action hoặc script từ nhánh PR trong ngữ cảnh có token ghi.
- Nếu cần thao tác metadata, chỉ đọc các trường PR cần thiết từ event payload và kiểm tra dữ liệu đầu vào.
- Cấp đúng quyền cần cho thao tác, ví dụ quyền comment phù hợp; không cấp toàn quyền repository.
- Tách validation của mã PR sang trigger/job không tin cậy với token read-only.

Tên event và hành vi có thể thay đổi theo nền tảng hoặc phiên bản. Với bất kỳ trigger nào có quyền của repository đích, hãy đọc rõ mô hình bảo mật của provider trước khi sử dụng.

## Mẫu nguy hiểm: chạy PR code bằng trigger đặc quyền

Một mẫu cấu hình rủi ro thường có dạng:

```yaml
# MẪU KHÔNG AN TOÀN - chỉ minh họa anti-pattern, không dùng trong pipeline.
on: pull_request_target

permissions:
  contents: write
  pull-requests: write

jobs:
  validate:
    steps:
      - checkout: pull-request-head
      - run: install-dependencies
      - run: run-tests
```

Vấn đề không nằm ở tên job `validate`; vấn đề là job chạy mã từ PR trong một ngữ cảnh có quyền ghi. Các bước cài dependency và test có thể thực thi script do PR cung cấp. Nếu job còn có secret hoặc credential, mức ảnh hưởng có thể vượt khỏi repository.

Một lỗi tương tự có thể xuất hiện trong workflow khác nếu job đặc quyền tải artifact từ workflow không tin cậy rồi chạy file bên trong. Không chỉ checkout trực tiếp mới tạo rủi ro; artifact, cache và output cũng có thể mang dữ liệu do PR kiểm soát.

## Mẫu an toàn hơn: tách validation khỏi thao tác đặc quyền

Thiết kế nên chia thành hai vùng tin cậy:

1. **PR validation:** chạy trên source PR, không có secret nhạy cảm, token chỉ đọc hoặc không có quyền, runner tạm thời và mạng được giới hạn. Job tạo kết quả test/coverage/analyze và status check gắn với SHA.
2. **Privileged metadata/release:** chạy trong ngữ cảnh tin cậy sau khi điều kiện đã được đáp ứng. Job này không thực thi script hoặc binary từ PR; nó chỉ dùng metadata đã xác minh hoặc thực hiện publish/deploy trên commit đã được hợp nhất theo chính sách.

Sơ đồ khái quát:

```text
PR từ nguồn chưa tin cậy
        |
        v
Runner cô lập / quyền tối thiểu
        |
        +--> Build + test + coverage + scanner
        |             |
        |             v
        |      Status check theo SHA
        |
        X Không có secret ghi/deploy

Sau khi được review và hợp nhất
        |
        v
Workflow tin cậy trên nhánh chính
        |
        +--> Build lại hoặc xác minh artifact đáng tin
        +--> Publish / sign / deploy theo policy
```

Không phải mọi tổ chức đều cần hai workflow riêng; có thể dùng nhiều job với quyền tách biệt. Điều quan trọng là job nào thực thi mã PR phải được xem là không tin cậy và không được thừa hưởng quyền của job đặc quyền.

### Ví dụ cấu hình PR validation với quyền tối thiểu

Ví dụ sau minh họa ý tưởng theo GitHub Actions. Cần điều chỉnh theo repository, runner và quyền thực tế:

```yaml
name: PR validation

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout PR source
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Run tests and analysis
        run: ./mvnw -B verify
```

Ví dụ này không cấp repository secrets hoặc quyền ghi cho job validation. Tuy nhiên, `contents: read` vẫn là quyền đọc; nếu tổ chức yêu cầu mức cô lập cao hơn, có thể dùng runner và token phù hợp với chính sách. Hãy pin action theo commit SHA trong môi trường cần kiểm soát chặt chẽ, kiểm tra action được sử dụng và không thêm bước đọc secret vào job này.

Lưu ý: quyền mặc định của `GITHUB_TOKEN`, cách xử lý PR từ fork và các thiết lập tổ chức có thể ảnh hưởng kết quả thực tế. Hãy khai báo quyền tường minh và xác minh bằng PR thử nghiệm. Không coi một đoạn YAML minh họa là thay thế cho review bảo mật của workflow.

### Ví dụ workflow metadata đặc quyền

Nếu cần tự động gắn label hoặc comment khi có PR, hãy dùng job riêng chỉ thao tác metadata và không checkout/chạy mã PR. Mẫu ý tưởng:

```yaml
# Pseudocode: chỉ xử lý metadata; không checkout hoặc chạy source PR.
on: trusted_pr_metadata_event

permissions:
  pull-requests: write

jobs:
  label:
    steps:
      - name: Validate event metadata
        run: validate-pr-number-and-label-policy
      - name: Apply approved label
        run: call-provider-api-for-label-only
```

Đây là pseudocode trung lập, không phải workflow có thể chạy trực tiếp. Job đặc quyền cần giới hạn quyền đúng thao tác, kiểm tra PR ID/repository và chỉ sử dụng dữ liệu metadata cần thiết. Không lấy script hoặc executable từ artifact PR để thực hiện tác vụ.

## Những bề mặt tấn công ngoài secret

Ngay cả khi PR job không có secret, runner vẫn có thể bị lạm dụng để tấn công tài nguyên khác. Cần kiểm tra các bề mặt sau.

### Runner tự quản và workspace còn sót

Runner self-hosted có thể nằm trong mạng nội bộ, dùng filesystem lâu dài hoặc được tái sử dụng giữa các job. Nếu một PR chạy mã tùy ý, tiến trình đó có thể tìm file còn sót, credential máy, socket Docker hoặc truy cập dịch vụ nội bộ.

Biện pháp bảo vệ:

- Dùng runner ephemeral cho PR không tin cậy, tạo mới và hủy sau job.
- Không chạy PR bên ngoài trên runner có quyền truy cập mạng production hoặc hệ thống quản trị.
- Không chia sẻ workspace, process, Docker daemon hoặc credential giữa job không cùng mức tin cậy.
- Chạy bằng user không đặc quyền, filesystem tối thiểu và giới hạn tài nguyên.
- Xóa workspace, temporary file và credential tạm sau mỗi run.
- Tách pool runner cho PR không tin cậy và workflow phát hành.

Một container đơn lẻ không tự động tạo ranh giới bảo mật đầy đủ nếu container vẫn chia sẻ kernel, socket hoặc mount host nhạy cảm. Hãy đánh giá cách cô lập của runner theo mô hình đe dọa và nền tảng thực tế.

### Network egress và dịch vụ nội bộ

Mã PR có thể tạo kết nối ra ngoài hoặc thử truy cập dịch vụ mà runner nhìn thấy. Hạn chế network egress giúp giảm khả năng gửi dữ liệu ra ngoài và hạn chế truy cập không cần thiết. Nếu build phải tải dependency, dùng proxy hoặc registry được kiểm soát và chỉ mở endpoint cần thiết.

Không đặt runner PR trong subnet có quyền truy cập database, control plane, metadata endpoint hoặc service nội bộ chỉ dành cho production. Nếu cần test integration, dùng môi trường test riêng với dữ liệu giả và credential giới hạn.

### Cache poisoning

Cache build có thể chứa dependency, compiler output hoặc dữ liệu trung gian được tái sử dụng giữa các run. Nếu job không tin cậy có thể ghi cache mà job đặc quyền sau đó đọc, dữ liệu bị thay đổi có thể ảnh hưởng workflow tin cậy.

Nguyên tắc:

- Không dùng chung cache ghi được giữa PR không tin cậy và release/deploy job đặc quyền.
- Phân vùng cache theo repository, branch/trust level, toolchain và lockfile khi phù hợp.
- Xem cache là dữ liệu có thể bị đầu độc nếu được tạo bởi mã không tin cậy.
- Không thực thi binary/script từ cache không xác minh trong job có quyền cao.
- Có thể bỏ qua cache cho job nhạy cảm nếu không thể chứng minh tính an toàn.

### Artifact poisoning và workflow nối tiếp

Một job đặc quyền có thể tải artifact từ run trước để tạo comment, đóng gói hoặc phát hành. Nếu artifact được tạo từ PR chưa tin cậy, không được xem nó là đầu vào đáng tin chỉ vì hệ thống lưu nó trong artifact store.

Trước khi dùng artifact:

- Xác minh repository, workflow, run ID, commit SHA và nguồn tạo.
- Xác minh tên, đường dẫn và định dạng dự kiến; không giải nén tùy tiện vào thư mục thực thi.
- Không chạy script, binary, plugin hoặc executable bên trong artifact PR trong job đặc quyền.
- Nếu cần publish nội dung, build lại từ commit đã hợp nhất trong workflow tin cậy hoặc xác minh artifact bằng quy trình provenance/signature phù hợp.
- Không cho artifact PR ghi đè tên hoặc vị trí artifact dùng cho release.

Các workflow được kích hoạt sau khi một workflow khác hoàn tất cũng cần kiểm tra nguồn. Một trigger kiểu `workflow_run` có thể chạy với quyền khác workflow ban đầu; tải và thực thi artifact không tin cậy trong workflow đó sẽ tái tạo rủi ro thực thi mã có quyền cao.

## Quản lý token và secrets theo nguyên tắc least privilege

Token nên chỉ có quyền tối thiểu, trong thời gian tối thiểu và ở phạm vi nhỏ nhất có thể.

### Không cấp secret cho bước không cần

- Không đặt secret ở cấp workflow nếu chỉ một job tin cậy cần sử dụng.
- Không truyền secret qua environment chung cho test runner.
- Không đưa token vào command-line argument có thể xuất hiện trong log hoặc process list.
- Không ghi secret vào artifact, cache, test report hoặc debug output.
- Không dùng credential production cho test PR.
- Dùng credential riêng cho môi trường test, có giới hạn và có thể thu hồi.

### Giới hạn quyền token

Với token tự động của CI, hãy khai báo quyền theo từng job nếu nền tảng hỗ trợ. Job phân tích thường chỉ cần checkout/read; job comment có thể cần quyền PR comment; job publish cần quyền package hoặc release riêng. Không cấp `write-all` hoặc quyền quản trị repository cho toàn workflow chỉ để một bước cập nhật trạng thái.

Nếu cần cloud access, ưu tiên cơ chế identity ngắn hạn và liên kết có điều kiện với workflow/ref tin cậy. Không lưu access key dài hạn trong runner hoặc repository secrets dùng chung cho mọi PR.

### Xử lý log và đầu ra

Một số CI mask giá trị secret trong log, nhưng không nên dựa vào masking như biện pháp bảo vệ duy nhất. Mã có thể mã hóa, chia nhỏ hoặc gửi dữ liệu qua network. Tránh bật debug environment rộng trên job có secret. Giới hạn quyền đọc log và artifact, vì chúng có thể chứa đường dẫn, token vô tình in ra hoặc dữ liệu nhạy cảm.

## Bảo vệ workflow và cấu hình Quality Gate

PR có thể thay đổi chính sách dùng để đánh giá nó: sửa workflow, thay rule, nới ngưỡng coverage, thay exclusion hoặc đổi script tổng hợp status. Vì vậy, các file cấu hình CI và scanner cần được xem là thành phần bảo mật quan trọng.

Biện pháp phù hợp:

- Yêu cầu Code Owner hoặc reviewer platform/security cho thay đổi workflow và scanner config.
- Dùng branch protection để ngăn merge nếu required check không chạy hoặc không đạt.
- Giữ workflow phát hành và policy quan trọng ở nhánh được bảo vệ hoặc repository quản trị riêng khi phù hợp.
- Không để PR tự thay đổi quyền của token hoặc bỏ qua check bắt buộc mà không qua review.
- Kiểm tra thay đổi trong path filter, `if` condition, reusable workflow và action reference.
- Pin action/plugin quan trọng theo phiên bản hoặc commit đã kiểm chứng.
- Lưu audit log cho thay đổi branch protection, secret, runner group và environment permission.

Quality Gate cần đánh giá trên dữ liệu được tạo từ đúng commit và workflow đáng tin. Không để một script trong PR tự ghi file kết quả `passed` mà check tổng hợp tin tưởng không xác minh. Status check nên được phát ra bởi bước tổng hợp được bảo vệ, đọc kết quả job từ nền tảng CI và xác nhận run thuộc head SHA hiện tại.

## Chia pipeline theo mức độ tin cậy

Một cách thiết kế rõ ràng là phân lớp workflow:

| Lớp | Nguồn kích hoạt | Có thể thực thi mã PR? | Quyền phù hợp |
|---|---|---|---|
| **PR validation** | PR mở/cập nhật, kể cả fork nếu chính sách cho phép. | Có. Đây là mục đích của lớp này. | Không có secret nhạy cảm; token đọc tối thiểu; runner cô lập. |
| **PR metadata** | Event PR trong ngữ cảnh được tin cậy. | Không chạy source/script PR. | Quyền hẹp để label/comment hoặc đọc metadata. |
| **Post-merge validation** | Push lên nhánh chính được bảo vệ. | Có thể build/test commit đã hợp nhất. | Chỉ cấp quyền cần cho kiểm tra; tránh secret deploy nếu không cần. |
| **Release/publish/deploy** | Tag/release hoặc workflow được phê duyệt trên ref tin cậy. | Chỉ thực thi source/artifact đã qua quy trình tin cậy. | Credential chuyên biệt, approval/environment protection và audit. |
| **Scheduled audit** | Lịch định kỳ trên nhánh tin cậy. | Có thể chạy full scan trên snapshot đã xác định. | Quyền tối thiểu; không cấp quyền publish nếu chỉ quét. |

Ranh giới tin cậy phải được thể hiện trong runner, token, secrets, artifact và trigger, không chỉ trong tên job. Một job tên `secure-check` vẫn không an toàn nếu nó checkout và thực thi mã PR trong môi trường có quyền ghi.

## Checklist đánh giá một workflow PR

Trước khi bật workflow trên repository, review các câu hỏi sau:

- [ ] Workflow có chạy mã, script, dependency hoặc test do PR kiểm soát không?
- [ ] Trigger có chạy trong ngữ cảnh quyền của nhánh cơ sở hoặc repository đích không?
- [ ] Job có nhận secrets, token ghi, cloud credential hoặc signing key không?
- [ ] `permissions` hoặc quyền tương đương đã được khai báo tối thiểu và tách theo job chưa?
- [ ] Có dùng trigger đặc quyền như `pull_request_target` hoặc workflow follow-up không? Nếu có, nó có checkout/chạy mã hoặc thực thi artifact PR không?
- [ ] Runner có ephemeral, cô lập và không có quyền truy cập production/internal network không?
- [ ] Cache và artifact có bị chia sẻ giữa job không tin cậy và job đặc quyền không?
- [ ] Action/plugin/dependency có được pin và kiểm tra nguồn không?
- [ ] Workflow config, path filter và Quality Gate có được Code Owner review không?
- [ ] PR từ fork và PR nội bộ được xử lý theo cùng nguyên tắc least privilege chưa?
- [ ] Status check gắn đúng commit SHA và không pass khi thiếu report hoặc job bị skip sai không?
- [ ] Log, test report và artifact có thể chứa secret hoặc dữ liệu nhạy cảm không?
- [ ] Release/deploy chỉ chạy sau khi ref và artifact được xác minh là đáng tin không?
- [ ] Có cách thu hồi token, dọn runner và điều tra nếu phát hiện workflow bị lạm dụng không?

## Quy trình phản ứng khi nghi ngờ pipeline bị lạm dụng

Nếu phát hiện PR job đã truy cập secret hoặc có dấu hiệu thực thi ngoài dự kiến, cần xử lý như một sự cố bảo mật của môi trường CI:

1. **Dừng nguồn thực thi:** hủy run liên quan, tạm khóa workflow hoặc runner group nếu cần để ngăn hoạt động tiếp diễn.
2. **Cô lập runner:** ngừng tái sử dụng runner có thể đã bị ảnh hưởng; giữ log và metadata cần thiết để điều tra.
3. **Thu hồi credential:** rotate/revoke token, secret, key hoặc cloud identity có thể đã bị truy cập.
4. **Xác định phạm vi:** kiểm tra PR, commit SHA, run ID, job, biến môi trường, artifact, cache và network log.
5. **Đánh giá tác động:** xác định repository, package, cloud resource hoặc môi trường nào có thể bị truy cập/thay đổi.
6. **Khôi phục tin cậy:** tạo runner sạch, sửa workflow và quyền, xóa cache/artifact bị ảnh hưởng theo quy trình.
7. **Chạy lại kiểm tra:** phân tích commit trong môi trường an toàn, xác nhận required checks và Quality Gate.
8. **Ghi nhận và cải thiện:** cập nhật incident, ownership, policy và kiểm thử bảo vệ để ngăn tái diễn.

Không chỉ xóa log hoặc xóa PR rồi coi sự cố đã kết thúc. Cần bảo toàn bằng chứng phù hợp, đánh giá credential có thể đã bị lộ và xác minh các hệ thống mà token có quyền truy cập.

## Ví dụ tổng hợp: PR thay đổi script test

Một contributor tạo PR từ fork để sửa logic tính phí. PR cũng thay đổi script test được gọi trong bước `verify`. Workflow hiện tại dùng trigger PR, nhưng job có token ghi repository và một secret dùng để upload package thử nghiệm. Runner là máy self-hosted dùng chung với workflow phát hành.

Review bảo mật nhận thấy script test là nội dung do PR kiểm soát. Dù mục tiêu của job chỉ là chạy test và scanner, tiến trình đó có thể đọc token/secret và tương tác với runner. Nhóm sửa thiết kế:

1. PR validation chạy trên runner ephemeral riêng, không có secret publish và chỉ có quyền đọc cần thiết.
2. Build, test, coverage và scanner chạy trong job này; status check được tổng hợp theo source SHA.
3. Job metadata riêng chỉ dùng quyền hẹp để cập nhật label/comment và không checkout mã PR.
4. Publish package chuyển sang workflow sau merge hoặc release trên ref được bảo vệ, dùng credential chuyên biệt.
5. Cache của PR validation không được dùng làm đầu vào thực thi trong job publish.
6. Code Owner review bắt buộc đối với thay đổi workflow, runner và Quality Gate.

Sau thay đổi, PR vẫn nhận được phản hồi build/test và Quality Gate cần thiết. Khi mã được hợp nhất, workflow tin cậy xây dựng và publish artifact theo chính sách phát hành. Nhóm giữ được tự động hóa mà không trao quyền phát hành cho mã chưa được review.

## Những hiểu lầm thường gặp

- **“PR đến từ nhân viên nên đáng tin.”** Tài khoản nội bộ không làm mọi thay đổi trở thành mã đã được phê duyệt; vẫn cần least privilege.
- **“Chỉ chạy test, không deploy nên an toàn.”** Test, build và cài dependency đều có thể thực thi mã tùy ý.
- **“Token đã được mask trong log.”** Masking không ngăn tiến trình sử dụng token hoặc gửi dữ liệu qua network.
- **“Runner là container nên không thể ảnh hưởng host.”** Container có thể được cấp socket, mount hoặc network quá rộng; cần đánh giá cấu hình thực tế.
- **“Artifact do CI tạo nên đáng tin.”** Artifact có thể được tạo bởi mã PR; nguồn gốc và nội dung phải được xác minh.
- **“Chỉ workflow đặc quyền mới cần bảo vệ.”** Workflow PR là nơi thường xuyên thực thi mã chưa tin cậy và cần ranh giới chặt nhất.
- **“Required check xanh chứng minh pipeline an toàn.”** Check chỉ phản ánh logic được cấu hình; cần bảo vệ chính workflow và nguồn tạo trạng thái.

## Kết luận

Mã pull request cần được xem là đầu vào không tin cậy cho tới khi qua quy trình review và hợp nhất phù hợp. Mọi bước build, cài dependency, test và phân tích đều có thể thực thi nội dung do PR kiểm soát. Hãy chạy chúng với quyền tối thiểu, runner cô lập, không có secret nhạy cảm và không truy cập mạng nội bộ không cần thiết. Các thao tác comment, publish, sign và deploy cần nằm trong workflow đặc quyền riêng, không thực thi script hoặc artifact chưa xác minh từ PR. Khi token, trigger, runner, cache, artifact và status check đều tuân theo cùng ranh giới tin cậy, pipeline có thể cung cấp kiểm tra chất lượng liên tục mà không trao quyền của nhánh chính cho mã chưa được tin cậy.
