# Quản lý người sở hữu, tài liệu và quy trình thay đổi pipeline

Pipeline GitLab CI/CD là một phần của hệ thống giao phần mềm. Một thay đổi nhỏ trong `.gitlab-ci.yml`, runner, biến CI/CD hoặc template dùng chung có thể ảnh hưởng đến nhiều nhóm, làm lộ thông tin nhạy cảm hoặc triển khai nhầm môi trường. Vì vậy, mỗi pipeline cần có người chịu trách nhiệm rõ ràng, tài liệu đủ để người khác vận hành và quy trình thay đổi có kiểm soát.

Trong module thực hành thiết kế pipeline GitLab CI/CD, nội dung này kết nối việc xây dựng job, stage, rule, runner, artifact, cache, secret và môi trường phát hành với trách nhiệm vận hành lâu dài. Mục tiêu là giúp nhóm biết ai quyết định, ai review, thông tin nào phải được ghi lại và cách đưa một thay đổi pipeline vào sử dụng an toàn.

## 1. Thiết lập quyền sở hữu cho pipeline

Quyền sở hữu cần chỉ rõ một đầu mối chịu trách nhiệm về kết quả vận hành, cùng những nhóm có quyền thay đổi từng phần. Nếu mọi người đều có thể sửa pipeline nhưng không ai chịu trách nhiệm cuối cùng, cấu hình dễ phát triển theo những quy ước khác nhau, lỗi khó truy tìm và kiến thức chỉ nằm trong đầu một vài cá nhân.

Một mô hình thực tế có thể chia trách nhiệm như sau:

| Vai trò | Trách nhiệm chính | Ví dụ quyết định hoặc công việc |
| --- | --- | --- |
| Pipeline owner | Chịu trách nhiệm tổng thể về độ tin cậy, chi phí và khả năng bảo trì của pipeline | Phê duyệt thiết kế stage, quy tắc chạy pipeline, mức độ ưu tiên khi có sự cố |
| CI/CD maintainer | Duy trì `.gitlab-ci.yml`, template, job dùng chung và quy ước cấu hình | Sửa `rules`, `needs`, artifact, cache; nâng phiên bản template |
| Service/team owner | Xác nhận pipeline đáp ứng cách build, test và phát hành của dịch vụ | Bổ sung test, xác nhận lệnh build, kiểm tra migration và rollback ứng dụng |
| Platform/runner administrator | Quản lý runner, executor, năng lực và phạm vi sử dụng | Cấu hình runner tag, autoscaling, giới hạn đồng thời và cập nhật runner |
| Security owner | Rà soát secret, quyền truy cập, dependency và đường triển khai nhạy cảm | Kiểm tra biến protected, quyền deploy, image và quy tắc kiểm tra bảo mật |
| Release owner | Điều phối thay đổi có ảnh hưởng đến phát hành | Xác nhận cửa sổ phát hành, điều kiện go/no-go và kế hoạch khôi phục |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ. Điều cần giữ là trách nhiệm phải được gọi tên và có người thay thế khi người chính vắng mặt. Với mỗi project, hãy ghi ít nhất một pipeline owner hoặc nhóm owner, kênh liên hệ và đường dẫn đến tài liệu vận hành.

### Phân biệt người viết, người review và người chịu trách nhiệm

Người tạo merge request (MR) chịu trách nhiệm mô tả mục đích, phạm vi ảnh hưởng và bằng chứng kiểm thử. Người review đánh giá tính đúng đắn và rủi ro trong phần mình phụ trách. Pipeline owner chịu trách nhiệm đảm bảo quyết định phù hợp với quy ước chung và có người tiếp nhận sau khi merge. Người có quyền merge cần tuân thủ chính sách bảo vệ nhánh của project.

Không nên dùng một danh sách reviewer cố định cho mọi thay đổi. Sửa câu lệnh test có thể cần service owner; thay đổi runner hoặc quyền deploy cần platform/security owner; thay đổi template dùng chung cần CI/CD maintainer và đại diện các project bị ảnh hưởng.

## 2. Khai báo người sở hữu bằng CODEOWNERS

GitLab hỗ trợ file `CODEOWNERS` để gắn đường dẫn trong repository với người dùng hoặc nhóm chịu trách nhiệm review. Nhóm có thể đặt file tại một vị trí được GitLab hỗ trợ, chẳng hạn `.gitlab/CODEOWNERS`, và thống nhất một vị trí chuẩn trong repository để mọi người dễ tìm.

Ví dụ nội dung `.gitlab/CODEOWNERS`:

```text
# Pipeline gốc và các template nội bộ
/.gitlab-ci.yml          @platform-team
/ci/                    @ci-maintainers
/.gitlab/                @platform-team

# Tài liệu vận hành pipeline
/docs/ci/               @developer-experience

# Cấu hình bảo mật và triển khai
/deploy/                 @release-engineering
/security/               @security-team
```

Đường dẫn và tên nhóm trong ví dụ cần thay bằng cấu trúc repository và nhóm thực tế. Thành viên được chỉ định phải có quyền truy cập phù hợp vào project. Kiểm tra cú pháp và kết quả match của CODEOWNERS trong phiên bản GitLab đang dùng; quy tắc pattern có thể ảnh hưởng đến những file được gán owner.

CODEOWNERS giúp xác định ai cần xem thay đổi, nhưng chỉ khai báo file này chưa tự động đảm bảo mọi MR đều phải được owner phê duyệt. Với nhánh quan trọng, cần cấu hình bảo vệ nhánh và yêu cầu Code Owner approval theo khả năng của phiên bản/edition GitLab. Kiểm tra bằng một MR thử nghiệm để chắc rằng thay đổi `.gitlab-ci.yml` thực sự yêu cầu đúng nhóm review.

Những nguyên tắc khi duy trì CODEOWNERS:

- Gán owner cho `.gitlab-ci.yml`, thư mục chứa template, script build/test/deploy và tài liệu vận hành.
- Dùng nhóm có người trực và có người dự phòng; tránh gán một cá nhân duy nhất cho thành phần quan trọng.
- Rà soát thành viên nhóm khi có thay đổi nhân sự hoặc quyền truy cập.
- Giữ danh sách ngắn gọn, dễ hiểu và phản ánh đúng phạm vi chịu trách nhiệm.
- Thử các đường dẫn quan trọng để phát hiện pattern bị chồng lấn hoặc file không có owner.

## 3. Quản lý tài liệu pipeline như mã nguồn

Tài liệu pipeline nên nằm cùng repository để thay đổi tài liệu đi qua cùng quy trình version control, review và lịch sử commit với cấu hình. Khi cấu hình thay đổi, MR có thể cập nhật tài liệu đồng thời; người vận hành cũng có thể xem phiên bản tài liệu tương ứng với commit đang chạy.

Một cấu trúc tham khảo:

```text
repository/
├── .gitlab-ci.yml
├── .gitlab/
│   ├── CODEOWNERS
│   └── merge_request_templates/
│       └── Pipeline-Change.md
├── ci/
│   ├── templates/
│   └── scripts/
└── docs/
    └── ci/
        ├── pipeline-overview.md
        ├── runner-and-environments.md
        ├── variables-and-secrets.md
        ├── release-and-rollback.md
        └── troubleshooting.md
```

Không cần tạo đủ mọi file cho một project nhỏ. Bắt đầu bằng tài liệu tổng quan và bổ sung phần chuyên biệt khi độ phức tạp tăng.

### Nội dung tối thiểu cần ghi

| Tài liệu | Thông tin cần có |
| --- | --- |
| Tổng quan pipeline | Sơ đồ stage/job, điều kiện tạo pipeline, nhánh hoặc tag được hỗ trợ, luồng từ commit đến phát hành |
| Build và test | Phiên bản runtime/toolchain, lệnh build/test, yêu cầu dependency, cách đọc kết quả và báo cáo |
| Runner và môi trường | Runner tag, executor, phạm vi project/group, môi trường deploy và người quản trị |
| Artifact và cache | Đường dẫn artifact, thời hạn lưu, job tiêu thụ artifact, cache key và cách xử lý cache lỗi thời |
| Biến và secret | Tên biến, mục đích, môi trường áp dụng, owner cấp quyền và quy trình xoay vòng; không ghi giá trị secret |
| Phát hành và rollback | Điều kiện phát hành, người phê duyệt, thứ tự triển khai, dấu hiệu cần rollback và cách khôi phục |
| Xử lý sự cố | Triệu chứng phổ biến, nơi xem log, người tiếp nhận và bước khắc phục an toàn |

Tài liệu cần mô tả cách vận hành, không sao chép toàn bộ `.gitlab-ci.yml` vào một trang khác. Dùng liên kết đến file hoặc job cụ thể để tránh hai bản nội dung lệch nhau.

### Ghi lại quyết định thiết kế

Với thay đổi ảnh hưởng rộng, ghi một quyết định ngắn gồm bối cảnh, lựa chọn, lý do, hệ quả và ngày xem xét lại. Ví dụ: vì sao nhóm dùng một runner Docker dùng chung, vì sao deploy production chỉ chạy trên protected tag, hoặc vì sao template pipeline được ghim theo phiên bản. Ghi lại lựa chọn đã được thống nhất giúp người bảo trì sau này hiểu mục đích của cấu hình.

## 4. Xây dựng quy trình thay đổi pipeline qua merge request

Mọi thay đổi pipeline nên đi qua một quy trình có thể xem lại. Một luồng cơ bản:

```mermaid
flowchart TD
    A[Yêu cầu thay đổi] --> B[Đánh giá phạm vi và rủi ro]
    B --> C[Tạo branch và cập nhật cấu hình, tài liệu]
    C --> D[CI Lint và kiểm tra trên MR]
    D --> E{Kiểm tra đạt?}
    E -- Không --> C
    E -- Có --> F[CODEOWNERS và reviewer phê duyệt]
    F --> G{Đủ phê duyệt?}
    G -- Không --> C
    G -- Có --> H[Merge vào protected branch]
    H --> I[Theo dõi pipeline và phát hành]
    I --> J{Kết quả ổn định?}
    J -- Không --> K[Rollback hoặc revert theo kế hoạch]
    J -- Có --> L[Cập nhật trạng thái và tài liệu]
```

### Bước 1: mô tả thay đổi và phạm vi ảnh hưởng

Trước khi sửa, xác định lý do thay đổi và thành phần bị tác động: job, stage, `rules`, `needs`, runner tag, image, artifact, cache, biến CI/CD, quyền deploy hay template dùng chung. Xác định project, branch, môi trường và nhóm nào có thể bị ảnh hưởng.

Đánh giá các rủi ro cụ thể:

- Pipeline có thể bỏ qua test hoặc chạy deploy ngoài ý muốn không?
- Thay đổi `rules` hoặc `workflow: rules` có làm mất pipeline cho merge request, branch mặc định hay tag phát hành không?
- Thay đổi runner tag hoặc executor có làm job không còn runner phù hợp không?
- Thay đổi artifact/cache có làm job sau thiếu đầu vào hoặc dùng dữ liệu cũ không?
- Thay đổi biến hoặc quyền có làm lộ secret hay mở rộng quyền deploy không?
- Template dùng chung có ảnh hưởng đến project khác không?

### Bước 2: tạo thay đổi nhỏ, có thể kiểm tra

Tạo branch riêng và giữ mỗi MR tập trung vào một mục đích. Nếu phải đổi cả template, project tiêu thụ và quy trình phát hành, mô tả rõ thứ tự rollout. Cập nhật `.gitlab-ci.yml` cùng tài liệu liên quan trong cùng MR khi hai phần cần đồng bộ.

Với template dùng chung, ưu tiên phát hành phiên bản có thể nhận diện và ghim consumer vào một tag hoặc commit đã kiểm tra. Ví dụ:

```yaml
include:
  - project: platform/ci-templates
    ref: v2.4.1
    file: /templates/base.yml
```

Thay `platform/ci-templates`, đường dẫn và phiên bản bằng giá trị thực tế. Tránh phụ thuộc vào nhánh thay đổi liên tục như `main` cho cấu hình cần tái lập; một commit pipeline cần có thể xác định chính xác template mà nó đã sử dụng. Khi nâng phiên bản template, nêu thay đổi tương thích và project cần kiểm tra.

### Bước 3: kiểm tra cấu hình và hành vi pipeline

Thực hiện kiểm tra phù hợp với loại thay đổi:

1. Dùng GitLab CI Lint hoặc Pipeline Editor để kiểm tra cú pháp và cấu hình đã được GitLab phân tích. Với `include`, `extends`, `rules` và biến, kiểm tra cấu hình hợp nhất thay vì chỉ đọc riêng một file.
2. Chạy pipeline trong merge request để kiểm tra job có được tạo đúng điều kiện hay không.
3. Kiểm tra đường đi của các job phụ thuộc: `needs`, artifact, cache, stage và điều kiện chạy.
4. Thử các tình huống quan trọng như merge request, branch mặc định, tag phát hành và thay đổi chỉ tác động tài liệu nếu chúng nằm trong phạm vi hỗ trợ.
5. Với deploy, kiểm tra trên môi trường thử nghiệm hoặc dùng cơ chế manual approval phù hợp trước khi tác động production.
6. Kiểm tra log, artifact và báo cáo test; bảo đảm không in token hoặc giá trị secret.

Kiểm tra YAML bằng một linter tổng quát có thể phát hiện lỗi thụt lề nhưng không thay thế CI Lint, vì GitLab còn có ngữ nghĩa riêng cho `rules`, `needs`, `include` và các thuộc tính job.

### Bước 4: review và phê duyệt

Reviewer xác nhận thay đổi đúng mục tiêu, đủ kiểm thử và có kế hoạch xử lý khi thất bại. CODEOWNERS định tuyến MR đến nhóm chịu trách nhiệm; chính sách protected branch và Code Owner approval được cấu hình để áp dụng yêu cầu phê duyệt ở nơi cần thiết.

Với thay đổi nhạy cảm, yêu cầu review từ nhiều góc độ. Ví dụ, đổi runner production có thể cần platform owner và release/security owner; đổi logic test của dịch vụ cần service owner; đổi template dùng chung cần maintainer cùng đại diện consumer.

### Bước 5: merge, phát hành và theo dõi

Chỉ merge khi pipeline bắt buộc đã xanh, reviewer đã phê duyệt và điều kiện bảo vệ nhánh được đáp ứng. Sau merge, theo dõi pipeline trên nhánh mặc định hoặc tag phát hành, kiểm tra thời gian chạy, tỷ lệ thất bại, mức tiêu thụ runner và kết quả deploy.

Nếu thay đổi ảnh hưởng nhiều project, triển khai theo nhóm nhỏ hoặc theo giai đoạn. Xác nhận một project đại diện trước, sau đó mở rộng. Theo dõi các chỉ số và thông báo lỗi sau mỗi đợt.

## 5. Quản lý secret, runner và quyền thay đổi

Ownership của pipeline bao gồm cả quyền đối với tài nguyên mà pipeline sử dụng. Tài liệu cần chỉ rõ ai quản lý và ai được phép thay đổi các tài nguyên sau:

- **CI/CD variables:** chỉ ghi tên, mục đích, phạm vi môi trường và owner trong tài liệu. Giá trị nhạy cảm được lưu trong cơ chế quản lý biến/secret phù hợp của GitLab hoặc hệ thống secret được tích hợp.
- **Protected và masked variables:** chỉ cấp biến cho branch/tag được bảo vệ khi cần; masked giúp hạn chế giá trị xuất hiện trong log nhưng không thay thế việc kiểm soát script và quyền truy cập.
- **Runner:** ghi owner, tag, executor, phạm vi project/group và quy trình yêu cầu runner. Chỉ người quản trị được ủy quyền thay đổi cấu hình dùng chung.
- **Environment và deployment permission:** xác định ai được phép chạy job deploy, ai phê duyệt production và cách thu hồi quyền.
- **Template dùng chung:** ghi maintainer, phiên bản hiện tại, quy tắc tương thích và lịch nâng cấp.

Không đưa token, mật khẩu, private key hoặc nội dung biến nhạy cảm vào `.gitlab-ci.yml`, CODEOWNERS, MR, issue, tài liệu hay ví dụ log. Nếu secret bị lộ, thu hồi hoặc xoay vòng theo quy trình sự cố; xóa dòng khỏi commit mới không làm secret đã lộ trở nên an toàn.

## 6. Dùng mẫu MR để bảo đảm thông tin nhất quán

Project có thể tạo `.gitlab/merge_request_templates/Pipeline-Change.md` để nhắc người đề xuất cung cấp thông tin cần thiết. Ví dụ:

```markdown
## Mục đích
Mô tả vấn đề và kết quả mong muốn.

## Phạm vi ảnh hưởng
- [ ] Job / stage / rules / workflow
- [ ] Runner / executor / tags
- [ ] Artifact / cache / dependencies
- [ ] Variables / secrets / permissions
- [ ] Environment / deployment
- [ ] Shared template / downstream projects

## Kiểm tra
- [ ] GitLab CI Lint hoặc Pipeline Editor
- [ ] Merge request pipeline
- [ ] Các branch, tag hoặc điều kiện rules liên quan
- [ ] Artifact, cache và job dependencies
- [ ] Không để lộ secret trong log

## Phát hành và khôi phục
Mô tả cách rollout, cách nhận biết lỗi và cách revert/rollback.

## Tài liệu
Liên kết tài liệu đã cập nhật hoặc giải thích vì sao không cần cập nhật.
```

Mẫu này giúp reviewer không phải hỏi lại những thông tin cơ bản. Nhóm nên điều chỉnh checklist theo project; mục không liên quan có thể để trống và giải thích ngắn.

## 7. Quản lý thay đổi khẩn cấp và khôi phục

Không phải sự cố nào cũng chờ được chu trình review thông thường. Nhóm cần có quy trình khẩn cấp được thống nhất trước: ai có quyền quyết định, điều kiện nào cho phép sửa nhanh, cách ghi lại lý do và thời hạn hoàn tất review sau sự cố.

Với thay đổi khẩn cấp:

1. Ghi lại sự cố, tác động, người điều phối và mục tiêu khôi phục.
2. Giới hạn phạm vi sửa đổi ở mức cần thiết để phục hồi dịch vụ.
3. Dùng quyền truy cập khẩn cấp đã được phê duyệt; giữ log và bằng chứng thay đổi.
4. Xác nhận pipeline và môi trường đã trở lại trạng thái an toàn.
5. Tạo MR hoặc commit truy vết đầy đủ để đưa thay đổi trực tiếp trên giao diện trở lại repository.
6. Bổ sung review sau sự cố, cập nhật tài liệu và ghi nhận hành động phòng ngừa.

### Chọn cách rollback phù hợp

- Nếu thay đổi chỉ nằm trong repository, có thể revert commit hoặc MR bằng quy trình Git đã được project phê duyệt.
- Nếu template dùng chung đã phát hành, khôi phục consumer về phiên bản template ổn định trước đó hoặc phát hành bản sửa tương thích.
- Nếu thay đổi nằm trong runner, biến CI/CD hoặc thiết lập GitLab ngoài repository, dùng quy trình khôi phục riêng của tài nguyên đó và sau đó đồng bộ lại tài liệu/cấu hình được quản lý bằng mã.
- Nếu job đã triển khai ứng dụng, rollback pipeline không tự động khôi phục ứng dụng; cần thực hiện chiến lược rollback của ứng dụng và xác minh dữ liệu.

Trước khi thay đổi, cần biết commit hoặc phiên bản ổn định gần nhất, ai có quyền khôi phục và cách kiểm tra sau rollback. Không coi việc bấm retry job là rollback: retry chỉ chạy lại job và có thể lặp lại tác động gây lỗi.

## 8. Rà soát ownership và tài liệu định kỳ

Ownership và tài liệu sẽ lỗi thời nếu không có lịch xem xét. Có thể đưa việc rà soát vào lịch vận hành của nhóm hoặc gắn với các sự kiện như đổi owner, chuyển runner, nâng phiên bản GitLab hay thay đổi template.

Checklist rà soát:

- Có pipeline owner và người dự phòng đang hoạt động không?
- CODEOWNERS có bao phủ `.gitlab-ci.yml`, template, script triển khai và tài liệu quan trọng không?
- Nhóm được chỉ định còn thành viên có quyền truy cập và có khả năng review không?
- Các protected branch, Code Owner approval và quyền deploy có phản ánh chính sách hiện tại không?
- Tài liệu có khớp với stage, job, runner tag, artifact, cache và môi trường đang chạy không?
- Các template được pin có còn được hỗ trợ và có lịch nâng cấp không?
- Tên biến/secret có owner và quy trình xoay vòng rõ ràng không?
- Có đường dẫn xử lý sự cố, rollback và liên hệ trực ca không?

Các dấu hiệu cho thấy cần rà soát sớm gồm MR pipeline thường xuyên bị chặn vì không có reviewer, job pending sau khi thay runner, template không còn tương thích, tài liệu hướng dẫn sai hoặc chỉ một cá nhân có thể phát hành.

## 9. Ví dụ: thay đổi quy tắc chạy job kiểm thử

Giả sử nhóm muốn chỉ chạy bộ integration test khi mã nguồn hoặc cấu hình liên quan thay đổi. Thay đổi này tác động đến `rules` và có thể khiến kiểm thử bị bỏ qua nếu pattern không đầy đủ.

Người đề xuất cần:

1. Mô tả mục tiêu giảm thời gian pipeline và liệt kê đường dẫn được dùng để quyết định chạy test.
2. Cập nhật `rules: changes` trong MR, đồng thời kiểm tra trường hợp merge request, branch mặc định và tag phát hành theo chính sách project.
3. Dùng CI Lint để xác nhận cấu hình, sau đó mở MR và thử các thay đổi có/không có file liên quan.
4. Yêu cầu service owner review logic kiểm thử và CI/CD maintainer review cấu hình pipeline.
5. Cập nhật tài liệu tổng quan nếu quy tắc mới làm thay đổi hành vi mà người phát triển cần biết.
6. Merge sau khi pipeline và phê duyệt đạt yêu cầu; theo dõi tỷ lệ chạy test và lỗi bị bỏ sót sau phát hành.

Ví dụ này cho thấy ownership và tài liệu gắn trực tiếp với chất lượng pipeline: người viết thay đổi cần chứng minh hành vi, owner xác nhận phạm vi và tài liệu giúp nhóm hiểu vì sao job chạy hoặc được bỏ qua.

## Ghi nhớ

Một pipeline dễ bảo trì cần có người chịu trách nhiệm, CODEOWNERS và chính sách phê duyệt phù hợp, tài liệu được quản lý cùng mã nguồn, cùng quy trình MR có kiểm tra, review, rollout và rollback. Khi những phần này được duy trì đồng bộ, nhóm có thể thay đổi `.gitlab-ci.yml`, runner, secret và template với khả năng truy vết rõ ràng, giảm phụ thuộc vào kiến thức cá nhân và giữ quy trình giao phần mềm an toàn.
