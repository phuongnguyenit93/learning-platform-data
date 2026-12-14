# Phân biệt nhánh chứa cấu hình pipeline với nhánh mã được checkout

Trong CI/CD, workflow định nghĩa cách một công việc được kích hoạt và thực thi; bước checkout quyết định mã nguồn nào được đưa vào workspace để build hoặc kiểm thử. Hai nội dung này có thể đến từ những revision khác nhau. Nếu nhóm chỉ nhìn vào branch được checkout mà không xác định workflow đến từ đâu, hoặc cho rằng workflow đáng tin thì mọi script trong workspace cũng đáng tin, pipeline có thể thực thi mã chưa được thẩm định trong ngữ cảnh có quyền cao.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần theo dõi riêng ít nhất ba định danh: revision chứa định nghĩa workflow, revision chứa mã nguồn được checkout và revision của action hoặc công cụ bên ngoài. Sự kiện kích hoạt quyết định cách nền tảng chọn workflow; cấu hình checkout quyết định nội dung được đưa vào workspace; quyền của job quyết định nội dung đó có thể làm gì. Việc tách rõ các yếu tố này giúp bảo vệ pull request, reusable workflow, release và các job triển khai.

## 1. Phân biệt ba loại revision

Một pipeline có thể sử dụng nhiều nguồn mã cùng lúc:

| Loại revision | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| Workflow revision | Chứa định nghĩa trigger, job, runner, permission và step | Nền tảng đã nạp workflow từ commit hoặc branch nào? Ai có thể thay đổi revision đó? |
| Checkout revision | Chứa ứng dụng, test, script build và cấu hình được xử lý trong workspace | Job đang checkout branch, merge commit hay commit SHA nào? |
| Action/tool revision | Chứa action, plugin, script hoặc công cụ thực thi bên ngoài workspace | Thành phần này đến từ repository/registry nào và được pin bằng phiên bản nào? |

Ba revision có thể trùng nhau, nhưng không nên giả định như vậy. Ví dụ, một workflow được chọn từ nhánh mặc định có thể checkout commit của pull request. Một workflow phát hành có thể gọi action từ repository bảo mật riêng. Một job kiểm tra artifact có thể dùng validator được pin ở commit độc lập để đọc artifact do job build tạo ra.

Mỗi lần thực thi nên lưu được các định danh này cùng với event, repository, job ID và artifact digest. Khi xảy ra sự cố, thông tin đó cho phép xác định logic điều phối nào đã chạy, mã nào được thực thi và công cụ nào đã tham gia.

## 2. Vì sao branch của workflow và branch checkout có thể khác nhau?

Workflow engine chọn định nghĩa workflow theo quy tắc của từng sự kiện. Sau khi workflow được nạp, một step checkout có thể lấy mã từ một revision khác bằng cách chỉ định ref hoặc SHA. Điều này hữu ích khi cần kiểm tra pull request, build một commit cụ thể hoặc lấy script quản trị từ repository khác.

Ví dụ:

- Workflow được nạp từ revision được nền tảng chọn cho sự kiện pull request.
- Step checkout lấy merge commit để kiểm tra kết quả hợp nhất dự kiến.
- Một step khác checkout head commit của contributor để kiểm tra chính xác thay đổi được đề xuất.
- Một validator được lấy từ repository bảo mật ở commit đã pin để đánh giá artifact.

Điểm cần nhớ là checkout không thay đổi nguồn của workflow đã được nạp. Tương tự, workflow được nạp từ branch được bảo vệ không làm cho mã trong workspace trở nên đáng tin nếu step checkout lấy revision từ pull request hoặc nguồn ngoài.

~~~mermaid
flowchart TD
    A["Event: pull request / push / dispatch"] --> B["CI platform selects workflow revision"]
    B --> C["Workflow defines permissions and jobs"]
    C --> D["Checkout selects source revision"]
    C --> E["Action/tool uses its own revision"]
    D --> F["Workspace: app, tests and scripts"]
    E --> G["External execution logic"]
    F --> H["Job executes with assigned privileges"]
    G --> H
    H --> I["Logs, cache, artifact and network"]
~~~

## 3. Cách các sự kiện ảnh hưởng đến workflow revision

Chi tiết lựa chọn workflow phụ thuộc nền tảng CI/CD và loại sự kiện. Với GitHub Actions, cần phân biệt các trường hợp sau:

| Sự kiện | Ngữ cảnh workflow và ref | Điểm cần chú ý |
|---|---|---|
| push | Workflow được đánh giá theo nội dung của revision được push; ref chỉ đến nhánh hoặc tag kích hoạt | Ghi lại SHA của commit được push; không chỉ lưu tên branch |
| pull_request | Workflow chạy trong ngữ cảnh pull request; ref và SHA mặc định thường đại diện merge ref/merge commit | Mã của pull request có thể ảnh hưởng nội dung được checkout và các file build; xác định rõ đang kiểm tra merge result hay head commit |
| pull_request_target | Workflow chạy trong ngữ cảnh branch mặc định của repository đích | Có thể có quyền và secret của repository đích; tuyệt đối không chạy mã từ head của pull request trong job đặc quyền |
| workflow_dispatch | Workflow phải có mặt trên branch mặc định để nhận sự kiện; người chạy có thể chọn ref để chạy | Phân biệt ref được chọn với nguồn workflow được quản lý; xác minh actor, ref và commit thực tế |
| workflow_run | Workflow theo dõi được kích hoạt sau khi workflow khác hoàn tất | Workflow đích có thể có quyền cao; artifact từ workflow nguồn phải được xem là đầu vào chưa tin cậy cho đến khi xác minh |

Không nên khái quát chi tiết của một nền tảng cho mọi CI provider. Với GitLab CI, Azure Pipelines, Jenkins hoặc hệ thống tự quản, cần xác định riêng cách nền tảng chọn file pipeline, cách include template và cách checkout source. Dù nền tảng nào, câu hỏi vẫn giống nhau: workflow definition đến từ revision nào, checkout lấy revision nào và quyền nào được cấp cho mã thực thi?

## 4. Phân biệt merge commit và head commit của pull request

Khi kiểm tra pull request, có hai mục tiêu thường gặp:

**Kiểm tra head commit:** xác minh thay đổi do contributor tạo ra. Đây là revision cụ thể của branch nguồn. Nó hữu ích khi muốn kiểm tra chính xác nội dung contributor gửi.

**Kiểm tra merge commit:** xác minh kết quả khi branch nguồn được hợp nhất với branch đích hiện tại. Nó giúp phát hiện xung đột hoặc lỗi chỉ xuất hiện khi hai nhánh kết hợp.

Hai mục tiêu này không tương đương. Merge commit có thể thay đổi khi branch đích cập nhật; head commit có thể không phản ánh kết quả cuối cùng sau merge. CI cần ghi rõ loại revision được kiểm tra và đảm bảo required status check gắn với commit phù hợp với quy tắc merge.

Ví dụ GitHub Actions:

~~~yaml
steps:
  - name: Checkout pull request head for source checks
    uses: actions/checkout@<reviewed-full-commit-SHA>
    with:
      ref: ${{ github.event.pull_request.head.sha }}
      persist-credentials: false
~~~

Ví dụ này checkout head commit của pull request. Nếu mục tiêu là kiểm tra merge result, có thể dùng ref mặc định của sự kiện pull request hoặc chỉ định merge ref theo tài liệu nền tảng. Không được nhầm hai kết quả hoặc gắn kết quả kiểm tra của một revision sang revision khác.

Khi pull request đến từ fork, head commit do contributor kiểm soát. Job chạy revision này phải được coi là chạy mã chưa thẩm định, kể cả khi workflow file được chọn từ repository đích theo cơ chế riêng của nền tảng.

## 5. Rủi ro khi checkout mã pull request trong workflow có quyền cao

Một workflow có thể được quản lý ở branch mặc định hoặc branch được bảo vệ nhưng vẫn checkout mã pull request rồi chạy script của contributor. Nếu job có secret, token ghi, OIDC permission hoặc quyền truy cập mạng nội bộ, mã đó có thể sử dụng các quyền này.

Các cách lạm dụng thường gặp:

- Script test đọc biến môi trường hoặc file cấu hình có chứa secret.
- Package lifecycle hook chạy trong lúc cài dependency và đọc credential của job.
- Makefile hoặc Dockerfile thực thi lệnh bổ sung khi build.
- Local action lấy từ workspace chạy mã do pull request cung cấp.
- Script lấy token workload hoặc gọi API bằng danh tính được cấp cho job.
- Mã độc ghi dữ liệu vào artifact, cache hoặc log để job đặc quyền sử dụng về sau.

Đặc biệt, GitHub Actions có sự kiện **pull_request_target** để xử lý tác vụ cần ngữ cảnh repository đích, chẳng hạn gắn nhãn hoặc bình luận. Workflow của sự kiện này chạy từ branch mặc định và có thể được cấp quyền/secret của repository đích. Nếu workflow checkout head của pull request rồi chạy script, test hoặc action từ đó, mã chưa tin cậy có thể thực thi trong ngữ cảnh đặc quyền.

Nguyên tắc:

- Dùng pull_request_target cho thao tác metadata cần thiết, không để nó thực thi mã của contributor.
- Nếu cần kiểm thử mã pull request, dùng workflow pull_request với quyền tối thiểu và runner cô lập.
- Không truyền secret phát hành hoặc credential cloud vào job chạy mã chưa thẩm định.
- Không dùng artifact hoặc cache do job chưa tin cậy tạo trong job đặc quyền mà chưa xác minh.

## 6. Thiết kế checkout tường minh

Mỗi step checkout cần có mục đích rõ ràng. Khi checkout mặc định không đủ rõ, chỉ định ref cụ thể và ghi lại commit SHA thực tế.

### 6.1. Checkout source cho kiểm thử

Với pull request, chọn rõ head commit hoặc merge ref tùy mục tiêu kiểm tra. Nếu dùng head commit, lấy SHA từ payload sự kiện thay vì dùng tên branch do người gửi kiểm soát. Nếu dùng merge ref, ghi nhận SHA của merge commit mà nền tảng đã tạo.

Không checkout một branch tùy ý do input cung cấp rồi chạy với secret. Input cần được xác thực, và quyền của job phải phù hợp với độ tin cậy của revision được chọn.

### 6.2. Checkout script hoặc policy từ nguồn được quản lý

Nếu job cần script kiểm soát độc lập với source, đặt script trong repository bảo mật hoặc action được quản lý riêng. Pin revision bằng commit SHA đầy đủ, review thay đổi và cấp quyền đọc tối thiểu.

~~~yaml
steps:
  - name: Checkout application source
    uses: actions/checkout@<reviewed-full-commit-SHA>
    with:
      ref: ${{ github.sha }}
      path: app
      persist-credentials: false

  - name: Checkout trusted policy tools
    uses: actions/checkout@<reviewed-full-commit-SHA>
    with:
      repository: organization/pipeline-policy
      ref: <trusted-policy-commit-SHA>
      path: policy
      persist-credentials: false

  - name: Validate source using trusted policy
    run: ./policy/bin/validate-source.sh ./app
~~~

Đây là cấu trúc minh họa. Repository policy, SHA và script cần được thay bằng nguồn đã được phê duyệt. Validator phải xử lý source như dữ liệu và không source hoặc evaluate script từ thư mục app. Nếu validator cần phân tích định dạng phức tạp, chạy nó trong sandbox với quyền đọc tối thiểu.

### 6.3. Không dựa vào tên branch để xác minh

Tên branch có thể thay đổi hoặc bị tái sử dụng. Khi có hành động nhạy cảm, xác minh:

- Repository chính xác.
- Event và actor khởi chạy.
- Ref được chọn.
- Commit SHA thực tế sau checkout.
- Quan hệ của commit với branch được bảo vệ.
- Workflow revision và action/tool revision.

Nếu branch thay đổi trong lúc workflow chạy, commit SHA đã checkout vẫn xác định nội dung thực tế. Vì vậy, cần lưu SHA chứ không chỉ tên branch.

## 7. Reusable workflow và action có nguồn revision riêng

Reusable workflow và action có thể đến từ repository khác. Chúng là một phần của chuỗi thực thi và cần được quản lý như dependency có khả năng ảnh hưởng đến quyền pipeline.

- Pin reusable workflow và action bên thứ ba bằng commit SHA đầy đủ khi nền tảng hỗ trợ.
- Review workflow được gọi và các input/secret mà nó nhận.
- Giới hạn quyền được truyền cho reusable workflow; không cấp quyền rộng hơn caller cần.
- Không chuyển secret vào reusable workflow chỉ vì workflow đó có khai báo input secret.
- Ghi nhận revision của reusable workflow/action trong build metadata hoặc audit record.
- Cập nhật SHA theo quy trình review, kiểm tra và phát hành có chủ đích.

Một reusable workflow có thể được pin ở revision đáng tin, nhưng nếu nó checkout mã từ branch do caller chọn và thực thi script trong đó, script vẫn mang mức độ tin cậy của source được checkout. Việc pin workflow không thay thế việc kiểm soát source revision.

## 8. Truyền artifact giữa workflow có mức tin cậy khác nhau

Một mô hình thường dùng là workflow pull request chạy test và tạo artifact tạm; workflow sau chạy sau khi merge hoặc được phê duyệt để phát hành. Khi chuyển artifact giữa workflow, không mặc định artifact là an toàn chỉ vì nó được tải lên bởi một run thành công.

Workflow tiêu thụ artifact cần xác minh:

1. Repository và workflow nguồn có đúng nguồn được phép không?
2. Workflow nguồn được kích hoạt bởi event nào?
3. Artifact gắn với commit SHA nào và revision đó có được phép không?
4. Artifact digest có khớp với digest đã được kiểm tra không?
5. Provenance hoặc attestation có xác nhận builder và workflow hợp lệ không?
6. Artifact có được dùng như dữ liệu hay bị thực thi trước khi xác minh?

Với GitHub Actions, workflow_run có thể chạy trong ngữ cảnh có quyền và secret của repository mặc dù workflow trước đó xử lý pull request. Do đó, workflow đích cần xác minh run nguồn và artifact, đồng thời không thực thi script hoặc binary lấy từ artifact chưa được thẩm định. Khi có thể, build artifact từ commit đã merge bằng builder được tin cậy và promote cùng digest qua các môi trường.

## 9. Ví dụ mô hình workflow với các ranh giới riêng

Ví dụ sau minh họa hai luồng: kiểm thử pull request không có secret và kiểm tra source trên branch được bảo vệ. Cấu hình thực tế cần bổ sung branch protection, required checks, runner isolation và release policy.

~~~yaml
name: source-validation

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  pr-test:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout proposed head
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          persist-credentials: false
      - name: Run untrusted source tests
        run: ./ci/test.sh

  protected-branch-check:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout pushed commit
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false
      - name: Run branch validation
        run: ./ci/branch-validation.sh
~~~

Các điểm cần kiểm tra:

- Job pr-test chạy mã do contributor đề xuất. Nó không được nhận secret hoặc quyền ghi và cần runner cô lập.
- Job protected-branch-check chạy commit được push lên main; điều kiện này chỉ an toàn khi branch protection và quyền push được cấu hình đúng.
- Cả hai job checkout revision rõ ràng và tắt lưu credential Git nếu không cần xác thực sau checkout.
- Nếu workflow definition có thể thay đổi trong pull request, cần bảo vệ workflow bằng review và policy ở repository. Không suy luận rằng branch main được bảo vệ thì workflow trong mọi event đều đến từ main.
- Tác vụ publish hoặc deploy nên nằm trong job riêng, xác minh artifact và provenance, dùng danh tính riêng và environment protection.

## 10. Kiểm toán sự khác biệt giữa workflow revision và checkout revision

Khi điều tra một lần build hoặc release, chỉ ghi commit source là chưa đủ. Audit record nên lưu:

- Repository và event kích hoạt.
- Actor hoặc danh tính hệ thống tạo event.
- Workflow path, workflow revision hoặc thông tin run cho phép xác định workflow đã nạp.
- Ref và SHA của source checkout trong từng job.
- Ref/SHA của action, reusable workflow, plugin và công cụ quan trọng.
- Runner image/version, job ID và permission được cấp.
- Artifact digest, provenance, kết quả security gate và lần deploy liên quan.

Giám sát các dấu hiệu bất thường:

- Workflow chạy từ revision không nằm trong nguồn được phê duyệt.
- Job release checkout branch hoặc SHA khác với commit đã được review.
- Workflow đặc quyền checkout head của pull request.
- Action hoặc reusable workflow bị đổi SHA ngoài quy trình.
- Artifact từ workflow không tin cậy được tải hoặc thực thi bởi job có quyền cao.
- Thay đổi workflow trigger hoặc checkout ref ngay trước release.

Log nên được gửi đến hệ thống tập trung với quyền ghi riêng và thời gian đồng bộ. Không ghi secret thô vào log; ghi metadata định danh và kết quả truy cập.

## 11. Checklist trước khi cho phép job chạy

- [ ] Đã xác định workflow revision mà nền tảng sử dụng cho event.
- [ ] Đã xác định source repository, ref và commit SHA thực tế được checkout.
- [ ] Đã xác định action, reusable workflow và tool revision có liên quan.
- [ ] Đã phân biệt rõ kiểm tra head commit với kiểm tra merge commit.
- [ ] Mã pull request hoặc nguồn ngoài được coi là chưa thẩm định.
- [ ] Job chạy mã chưa thẩm định không có secret phát hành hoặc quyền ghi/deploy.
- [ ] Không checkout và thực thi mã pull request trong workflow đặc quyền như pull_request_target.
- [ ] Script/policy dùng cho quyết định đặc quyền đến từ nguồn được quản lý và pin revision.
- [ ] Artifact giữa workflow được xác minh nguồn, commit, digest và provenance trước khi sử dụng.
- [ ] Runner và network được cô lập theo mức tin cậy của source.
- [ ] Audit log lưu workflow revision, checkout SHA, action revision, actor và job ID.

## Kết luận

Nhánh chứa workflow và nhánh được checkout trả lời hai câu hỏi khác nhau: pipeline được điều phối bằng logic nào và job thực sự xử lý mã nào. Trigger có thể khiến nền tảng nạp workflow theo một revision, trong khi checkout lấy source từ revision khác; action và reusable workflow còn có nguồn revision riêng. Bảo mật pipeline cần ghi nhận và xác minh từng nguồn, phân biệt head commit với merge commit, không thực thi mã chưa thẩm định trong job có quyền cao và chỉ dùng artifact sau khi xác minh nguồn gốc. Khi các revision và quyền được liên kết trong audit record, nhóm có thể truy vết chính xác từ sự kiện đến mã được chạy và artifact được phát hành.
