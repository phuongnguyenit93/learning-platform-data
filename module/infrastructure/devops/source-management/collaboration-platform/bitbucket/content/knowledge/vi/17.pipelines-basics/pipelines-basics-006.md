# Tạo pipeline chạy thủ công hoặc theo lịch trên Bitbucket Cloud

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích điểm khác biệt giữa **pipeline chạy tự động khi push/PR**, **custom pipeline chạy thủ công**, **manual step** và **scheduled pipeline**.
2. Khai báo pipeline trong `bitbucket-pipelines.yml` ở thư mục gốc repository với các cấu hình `pipelines.custom`, `pipelines.branches`, `variables`, `step` và `script`.
3. Kích hoạt một pipeline bằng **Run pipeline** từ trang Pipelines, Branches hoặc Commits, xác định đúng **branch, commit SHA và pipeline name**.
4. Tạo lịch chạy tại **Pipelines → Schedules**, chọn branch/pipeline/tần suất, hiểu cách Bitbucket lưu lịch theo **UTC** và lựa chọn giờ chạy trong một **khoảng thời gian**, không phải bảo đảm chạy đúng từng phút.
5. Sử dụng biến đầu vào có kiểm soát; phân biệt tham số khi chạy custom pipeline với **secured repository/deployment variables**.
6. Theo dõi pipeline run, log, commit, test, artifact và lỗi runner; chẩn đoán các lỗi “không thấy custom pipeline”, “lịch không chạy” và “chạy trên SHA không mong muốn”.
7. Thiết kế việc chạy thủ công/theo lịch phù hợp **pull request, code review, merge checks, quyền truy cập, webhook và bảo mật** trong cộng tác DevOps.

Bài thuộc chương **Pipelines cơ bản** của mô-đun **COLLABORATION_BITBUCKET**. Ngoài workspace, repository Git, branch, pull request và code review, Bitbucket Pipelines giúp tự động chạy kiểm thử/đóng gói/triển khai ngay cạnh mã nguồn. Không phải quy trình nào cũng nên chạy khi có commit: một số việc cần người kích hoạt sau khi xem kết quả, hoặc cần kiểm tra định kỳ bất kể có push hay không. Bài này tập trung vào **cách tạo và vận hành hai kiểu kích hoạt đó**, không tự triển khai production hoặc bỏ qua merge checks.

> **Phạm vi:** Bitbucket **Cloud** và tệp cấu hình `bitbucket-pipelines.yml`. Ví dụ dùng repo, branch, script và kết quả **giả định**, không phải pipeline đã thực thi. Tên nút có thể thay đổi theo giao diện/gói và quyền hiện hành. Schedules tạo trong UI hỗ trợ lựa chọn giờ/chu kỳ theo tài liệu Atlassian; cách chạy chính xác và tính khả dụng phụ thuộc điều kiện dịch vụ. Không đưa bí mật thật hay token production vào ví dụ.

## 1. Khi nào cần pipeline thủ công hoặc theo lịch?

### 1.1. Ba nhu cầu DevOps khác nhau

| Nhu cầu | Ví dụ | Kiểu kích hoạt phù hợp |
| --- | --- | --- |
| Kiểm tra mỗi khi code thay đổi | Unit test khi push vào `main` | `pipelines.branches` hoặc `default`. |
| Chạy tác vụ theo yêu cầu | QA muốn chạy lại test tích hợp trước phát hành | **Custom pipeline** và nút **Run pipeline**. |
| Chạy một công việc định kỳ | Quét dependency mỗi ngày; kiểm tra API sandbox mỗi tuần | **Scheduled pipeline** từ UI hoặc API được phép. |

Ngoài ra, pipeline tự động có thể có một **manual step** ở giữa, ví dụ kiểm thử tự động xong rồi cần người vận hành cho phép bước triển khai lên staging. Đây là **cách dừng/chờ trong một run đã được tạo**, không phải định nghĩa một pipeline chỉ chạy thủ công.

### 1.2. Sơ đồ các luồng kích hoạt

```mermaid
flowchart LR
    G["Push/PR hoặc branch event"] --> A["Pipeline tự động<br/>default/branches/pull-requests"]
    U["Người có quyền Write"] --> M["Run pipeline<br/>chọn branch/commit"]
    T["Lịch repository<br/>hàng giờ/ngày/tuần"] --> S["Scheduled run<br/>HEAD của branch được chọn"]
    M --> C["Pipeline cấu hình phù hợp<br/>đặc biệt custom"]
    S --> C
    A --> L["Steps: build/test/scan"]
    C --> L
    L --> R{"Có manual step<br/>ở phía sau?"}
    R -- "Có" --> P["Chờ người có quyền<br/>bấm Run ở step"]
    R -- "Không" --> E["Kết quả run,<br/>log và test"]
    P --> E
```

Sơ đồ cho thấy **một pipeline có thể được khởi chạy theo nhiều cách**, nhưng **quy tắc tự động** và **manual step** không phải cùng một lớp cấu hình.

### 1.3. So sánh bốn khái niệm

| Khái niệm | Cấu hình | Khi nào chạy? | Ghi chú |
| --- | --- | --- | --- |
| **Pipeline tự động** | `pipelines.default`, `branches`, `pull-requests`, `tags` | Khi có sự kiện khớp điều kiện | Vẫn có thể được chạy thủ công theo cách UI hỗ trợ. |
| **Custom pipeline** | `pipelines.custom.<ten>` | Chỉ khi được gọi thủ công, theo lịch hoặc qua cơ chế kích hoạt tường minh được hỗ trợ | **Không tự chạy khi push** chỉ vì tồn tại trong YAML. |
| **Manual step** | `trigger: manual` bên trong một `step`/`stage` | Đến lượt step sau khi các bước trước thành công, chờ người dùng tiếp tục | **Không được là step đầu tiên** của pipeline. |
| **Scheduled pipeline** | Lịch lưu trong repository qua **Pipelines → Schedules** hoặc API | Theo lịch, **có thể chạy cả khi không có commit mới** | Có thể trỏ đến một custom pipeline; chạy trên **HEAD branch được chọn**. |

**Hai ngộ nhận phổ biến:** Thêm `trigger: manual` vào step đầu sẽ không tạo được pipeline chỉ chạy thủ công. Và thêm `custom` vào YAML **không tự tạo lịch**; lịch là cấu hình riêng của Bitbucket.

## 2. Chuẩn bị repository và quyền trước khi tạo pipeline

### 2.1. Điều kiện ban đầu

Giả sử nhóm Checkout dùng repository giả định `acme-lab/checkout-api` với nhánh `main` và `feature/PAY-142-validate-order`.

Trước khi tiếp tục, xác minh:

1. Đăng nhập vào đúng **workspace** và **repository** trên Bitbucket Cloud.
2. Repository đã được **bật Bitbucket Pipelines** theo quyền và gói dịch vụ của workspace.
3. Tệp `bitbucket-pipelines.yml` nằm **ở thư mục gốc repository**, tên chính xác và YAML hợp lệ.
4. Tệp đã được commit/push lên **branch mà bạn sẽ chọn khi Run hoặc tạo Schedule**.
5. Đã biết nhánh/commit đang muốn chạy, script trong pipeline **thực sự tồn tại** và phù hợp runtime.
6. Người dùng có **Write permission** trên repository nếu muốn tự kích hoạt pipeline thủ công, theo tài liệu Atlassian; thao tác tạo/sửa/xóa lịch có thể cần quyền phù hợp thêm.
7. Có đủ **build minutes/quota** và runner tương thích, không vượt chính sách sử dụng workspace.
8. Những biến môi trường, secret và deployment environment được thiết lập đúng phạm vi, không hardcode trong YAML.

Với người chỉ có quyền Read, bài thực hành có thể dừng ở **quan sát cấu hình và đọc run** (nếu có quyền xem) mà không chạy job hoặc thay đổi lịch.

### 2.2. Kiểm tra tệp bằng Git

```bash
git status -sb
git remote -v
git fetch origin
git branch -a
git ls-tree -r --name-only origin/main -- bitbucket-pipelines.yml
git log -1 --format="%H %s" origin/main
```

`git ls-tree` giúp xem tệp có tồn tại trong **snapshot của remote main** tại thời điểm fetch hay không. Nếu chọn branch khác khi chạy, phải kiểm tra **tệp ở branch đó**, không mặc định bản YAML trên main áp dụng cho mọi branch.

### 2.3. Vòng đời thay đổi YAML

1. Developer đề xuất `bitbucket-pipelines.yml` qua branch/PR.
2. Reviewer kiểm tra command sẽ thực thi, quyền, runner, secret và nguy cơ deploy.
3. CI/merge checks chạy theo chính sách phù hợp.
4. Merge hoặc cập nhật vào branch được phép.
5. Chạy thử **custom pipeline không có side effect nguy hiểm**.
6. Chỉ sau khi xác minh mới tạo schedule hoặc mở rộng sang tác vụ tốn chi phí.

Vì YAML Pipelines là **mã có thể thực thi lệnh shell**, mọi thay đổi trong file cần được review như code, thậm chí nghiêm hơn nếu job có secret hoặc quyền môi trường sản xuất.

## 3. Cấu trúc `bitbucket-pipelines.yml` cơ bản

### 3.1. Các từ khóa chính

| Từ khóa | Công dụng |
| --- | --- |
| `image` | Docker image mặc định cho các step chạy theo Docker runtime được hỗ trợ. |
| `pipelines` | Nhóm định nghĩa pipeline theo trigger. |
| `default` | Định nghĩa pipeline tự động mặc định cho các trường hợp không có rule đặc thù phù hợp. |
| `branches` | Chọn cấu hình theo tên branch được push. |
| `pull-requests` | Pipeline khi PR/event phù hợp được kích hoạt. |
| `tags` | Pipeline theo Git tag. |
| `custom` | Pipeline gọi thủ công, theo lịch hoặc trigger tường minh. |
| `step` | Đơn vị thực thi có tên, môi trường, script, cache, artifact... |
| `script` | Danh sách lệnh thực thi trong step. |
| `variables` | Khai báo tham số mà người chạy có thể chọn cho custom pipeline. |
| `trigger: manual` | Step hoặc stage chờ người dùng tiếp tục, không phải trigger của toàn pipeline. |
| `runs-on` | Chọn loại/nhãn runner khi dùng self-hosted runner được hỗ trợ. |

Các nhánh cấu hình trong cùng file có thể cùng tồn tại. **Tuy nhiên**, bạn phải hiểu trigger nào có thể khiến job chạy tự động, để không vô tình cấp quyền phát hành cho một thao tác push thông thường.

### 3.2. Ví dụ nhỏ nhất: pipeline chỉ chạy khi gọi

```yaml
image: alpine:3.20

pipelines:
  custom:
    say-hello-on-demand:
      - step:
          name: Hello from manual pipeline
          script:
            - echo "Running a custom pipeline"
            - echo "Commit is $BITBUCKET_COMMIT"
```

Giải thích:

- `custom` khai báo một pipeline tên `say-hello-on-demand`.
- Có **một step** chạy trong image Alpine.
- `BITBUCKET_COMMIT` là biến mặc định của Pipelines biểu thị commit liên quan run.
- Chỉ khai báo cấu hình này **không tạo schedule và không tự chạy khi push**.
- Ví dụ chỉ `echo`, không upload, xóa, sửa dữ liệu hoặc triển khai.

Tên image/version chỉ dùng minh họa. Khi làm thực tế, chọn image được đội kiểm thử và theo dõi cập nhật bảo mật.

### 3.3. Cấu hình cùng lúc tự động và custom

```yaml
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Test after push to main
          script:
            - npm ci
            - npm test

  custom:
    qa-on-demand:
      - step:
          name: QA run when requested
          script:
            - npm ci
            - npm test
```

Với cấu hình này:

- Push code lên `main` có thể tự chạy `Test after push to main`.
- `qa-on-demand` **không chạy khi push**, chỉ khi được gọi rõ ràng.
- Cả hai có thể dùng cùng các lệnh kiểm thử nhưng **được kích hoạt độc lập**, tạo các run và build number khác nhau.
- Cần repository Node.js có `package.json` và script `test` hoạt động; nếu không, pipeline sẽ fail dù cú pháp YAML đúng.

### 3.4. Cấu hình không phải kết quả thực thi

Một file YAML commit thành công chỉ chứng minh có **định nghĩa pipeline trong Git**. Để kết luận pipeline đã chạy tốt, cần xem **Pipelines run ID, SHA, status, logs, tests và artifact**; không suy từ việc YAML có lệnh `npm test` rằng test đã pass.

## 4. Tạo và kích hoạt một custom pipeline thủ công

### 4.1. Chuẩn bị định nghĩa custom

Giả sử QA muốn chủ động chạy lại các bài kiểm tra cơ bản trước buổi demo:

```yaml
image: node:22

pipelines:
  custom:
    qa-smoke:
      - step:
          name: Run QA smoke tests
          script:
            - npm ci
            - npm run test:smoke
```

Điều kiện để ví dụ chạy thành công: repository phải có `package.json`, lockfile tương thích và script `test:smoke`; build image cần truy cập những dependency đã được cho phép. Nếu không có script `test:smoke`, thay bằng `npm test` đã tồn tại trước khi commit YAML.

Sau khi review, commit và push tệp `bitbucket-pipelines.yml` vào branch đích được phép, pipeline tên **`qa-smoke`** mới có thể xuất hiện khi người dùng chọn branch chứa cấu hình đó.

### 4.2. Chạy từ trang Pipelines

Trên Bitbucket Cloud:

1. Mở đúng **workspace/repository**.
2. Vào **Pipelines**.
3. Chọn **Run pipeline**.
4. Trong hộp thoại, chọn **branch** cần chạy, chẳng hạn `main` hoặc branch sandbox được giao.
5. Chọn pipeline `qa-smoke` trong danh sách **Custom** (cách trình bày tùy giao diện).
6. Nếu YAML có định nghĩa runtime variables, điền những giá trị **không nhạy cảm** được phép.
7. Kiểm tra lại branch, pipeline và điều kiện công bố; chọn **Run**.
8. Mở run vừa tạo, ghi **build number/run ID, commit SHA, trạng thái và logs**.

**Quan trọng:** Cùng một tên `qa-smoke` có thể xuất hiện trong YAML của hai branch nhưng nội dung lệnh khác nhau. Branch được chọn quyết định revision và tệp cấu hình được sử dụng; không suy rằng mọi lần chạy đều dùng bản YAML mới nhất trên `main`.

### 4.3. Chạy từ trang Branches

Atlassian tài liệu hóa luồng:

1. Vào repository → **Branches**.
2. Tìm branch mà bạn muốn chạy.
3. Mở menu `…` → **Run pipeline for a branch**.
4. Chọn pipeline phù hợp (ví dụ **Custom → qa-smoke**) và giá trị input nếu có.
5. Bấm **Run**, rồi theo dõi trong Pipelines.

Lợi ích là người thao tác nhìn rõ branch từ đầu. Tuy vậy branch HEAD có thể thay đổi gần lúc bấm Run nếu nhiều developer liên tục push. **Luôn kiểm tra commit SHA trên run thực tế**.

### 4.4. Chạy từ trang Commits

Khi cần kiểm tra **một revision cố định**, ví dụ muốn tái hiện test ở commit `a13f4c9`:

1. Vào **Commits** của repository.
2. Chọn commit có SHA mong muốn.
3. Chọn **Run pipeline**.
4. Chọn pipeline khả dụng cho revision và xác nhận.
5. Khi run bắt đầu, đối chiếu **commit SHA hiển thị** với SHA đã chọn.

Tính sẵn có của custom pipeline phải tương thích với cấu hình trong revision/branch được chọn. Không tuyên bố rằng “đã chạy commit A” chỉ vì bạn từng nhìn thấy commit A trên UI; lấy dữ liệu từ **run details**.

### 4.5. So sánh chạy theo branch và theo commit

| Cách chọn | Điểm mạnh | Lưu ý |
| --- | --- | --- |
| **Run từ Pipelines/Branches** | Dễ chọn branch hiện tại để kiểm tra nhanh | HEAD có thể đổi giữa các lần run. |
| **Run từ Commits** | Dễ nhắm tới revision cụ thể để tái hiện lỗi | Phải kiểm tra pipeline config khả dụng trên revision đó. |
| **Run theo lịch** | Không cần người bấm, lặp lại định kỳ | **Dùng HEAD branch tại lúc schedule run**, không đóng băng commit khi lập lịch. |

Trong báo cáo kiểm thử, nên ghi **branch + commit SHA + build number**, không chỉ “đã chạy QA pipeline”.

## 5. Thêm tham số cho custom pipeline

### 5.1. Khi nào cần runtime variables?

Một custom pipeline có thể chạy hai bộ test khác nhau, ví dụ `smoke` và `regression`. Thay vì tạo hai YAML gần giống, dùng **input variable** được khai báo trong phần `variables` của custom pipeline.

```yaml
image: node:22

pipelines:
  custom:
    qa-on-demand:
      - variables:
          - name: TEST_SUITE
            default: smoke
            allowed-values:
              - smoke
              - regression
            description: Choose the approved test suite
      - step:
          name: Execute selected test suite
          script:
            - npm ci
            - |
              if [ "$TEST_SUITE" = "regression" ]; then
                npm run test:regression
              else
                npm run test:smoke
              fi
```

Giải thích:

- `variables` nằm **trước các step** trong custom pipeline.
- `name` là tên biến mà script đọc qua `$TEST_SUITE`.
- `default` là giá trị khi không chọn giá trị khác.
- `allowed-values` giới hạn các lựa chọn hiển thị/được khai báo cho input.
- `description` giúp người dùng hiểu tham số.
- Lệnh shell dùng **so sánh giá trị** và chọn script cụ thể, không dùng `eval` để thực thi trực tiếp nội dung input.

Mẫu giả định `package.json` đã có cả `test:smoke` và `test:regression`. Thay theo repo thật; nếu cả hai không tồn tại, YAML có thể parse đúng nhưng step vẫn fail khi chạy.

### 5.2. Không dùng tham số thường để chứa secret

Không đưa token, mật khẩu hay private key vào ô biến lúc **Run pipeline** như thể đây là secret store. Runtime variables thuộc ngữ cảnh chạy pipeline và không nên được coi là phương án lưu bí mật; giá trị có thể bị lộ qua UI, command line/log hoặc quyền xem run tùy flow.

Với secret:

- Dùng **Repository settings → Pipelines → Repository variables**, đặt biến **Secured** khi phù hợp.
- Dùng **Workspace variables** cho biến dùng chung chỉ khi quyền/phạm vi an toàn.
- Dùng **Deployment variables** để tách môi trường, ví dụ token staging và production.
- Giới hạn quyền ai có thể **thay đổi pipeline YAML và chạy code** có khả năng đọc secret.
- Tránh `echo "$TOKEN"`, `set -x` và upload log có chứa thông tin xác thực.

Theo tài liệu Atlassian, thứ tự ưu tiên của biến cùng tên có thể là **Pipeline > Deployment > Repository > Workspace**. Vì vậy cần thận trọng khi một runtime variable cố tình trùng tên với secret đã cấu hình; không để user input thay thế biến quan trọng một cách không kiểm soát.

### 5.3. Lịch chạy và biến custom

Một schedule **không có người tương tác tại thời điểm job bắt đầu** để chọn giá trị input. Vì thế nếu custom pipeline sẽ được lập lịch, nên:

1. Có `default` cho các biến cần thiết nếu điều kiện cho phép.
2. Không phụ thuộc vào câu hỏi nhập liệu từ một người tại thời điểm schedule.
3. Ưu tiên một custom pipeline riêng cho job định kỳ nếu lịch cần hành vi cố định.
4. Với kiểm thử có rủi ro, ghi rõ biến nào được hỗ trợ và biến nào phải đến từ secured variables.

Ví dụ `qa-on-demand` đặt `TEST_SUITE` mặc định `smoke`; điều đó giúp định nghĩa hành vi khi input không được nhập. Nhưng **không mặc định lịch sẽ chạy theo một giá trị tùy ý mà người dùng từng nhập ở lần chạy thủ công trước**.

## 6. Phân biệt manual pipeline với manual step

### 6.1. Vì sao không dùng `trigger: manual` ở step đầu?

Atlassian quy định **manual step hoặc stage không được là phần tử đầu tiên** trong pipeline. Lý do: pipeline phải được tạo và khởi động trước khi có một step đang chờ người dùng tiếp tục. Nếu muốn cả pipeline **không chạy tự động**, định nghĩa nó ở `pipelines.custom`.

### 6.2. Ví dụ pipeline tự động với bước thủ công phía sau

```yaml
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - npm ci
            - npm test
            - npm run build
          artifacts:
            - dist/**
      - step:
          name: Manually approve sandbox publish
          trigger: manual
          script:
            - echo "This is a sandbox placeholder, not a deployment"
            - ls -la dist
```

Ý nghĩa:

1. Push lên `main` khởi tạo pipeline tự động.
2. `Build and test` chạy trước; nếu fail, bước sau không sẵn sàng chạy như một đường tắt.
3. Khi các step trước đạt, pipeline **chờ** tại `Manually approve sandbox publish`.
4. Người có quyền có thể bấm chạy step này từ giao diện Pipelines.
5. Step minh họa chỉ in thông báo và xem file trong `dist`; **không thật sự deploy**.

**Đừng gọi đây là “pipeline chỉ chạy thủ công”**: pipeline đã được tạo tự động trên push, chỉ có step cuối chờ người.

### 6.3. Giới hạn manual step cần nhớ

Theo tài liệu Atlassian:

- Không được là **step/stage đầu tiên**.
- Chạy theo **thứ tự khai báo**, không bỏ qua step manual ở trước.
- Chỉ có thể tiếp tục sau khi step/stage trước thành công.
- Người tiếp tục cần **Write access** đến repository.
- Pipeline artifacts có vòng đời lưu giữ: tài liệu Step options nêu artifact tạo từ step trước chỉ được giữ **14 ngày**, và sau khi hết hạn, manual step phụ thuộc artifact ấy không còn chạy như mong muốn.

Điểm cuối cùng quan trọng với quy trình “test hôm nay, deploy vài tuần sau”: nếu cần artifact ổn định lâu dài, sử dụng artifact registry hoặc release storage theo chính sách; **đừng trông chờ artifact tạm của pipeline luôn sẵn có**.

### 6.4. Chọn cơ chế nào?

| Yêu cầu | Cơ chế đúng |
| --- | --- |
| QA muốn chủ động chạy test bất kỳ lúc nào | **Custom pipeline**. |
| Team muốn chạy quét dependency hằng tuần | **Custom pipeline + Schedule**. |
| Build luôn chạy khi push, nhưng bước sau cần phê duyệt | **Auto pipeline + manual step**. |
| Muốn replay một pipeline ở commit cũ | **Run pipeline từ Commits**, kiểm tra revision/config. |
| Muốn tách xác thực và quyền triển khai production | Manual step + deployment permissions + chính sách release, không chỉ `trigger: manual`. |

## 7. Tạo scheduled pipeline trên Bitbucket Cloud

### 7.1. Schedule giúp giải quyết bài toán nào?

Ví dụ nhóm Checkout muốn kiểm thử đường API sandbox vào mỗi buổi sáng, ngay cả hôm trước không có commit mới. Thay vì một người nhớ bấm Run, họ lập lịch cho custom pipeline `daily-sandbox-check` trên branch `main`.

Những tác vụ phù hợp:

- Kiểm tra dependency định kỳ trong môi trường được phép.
- Chạy regression suite dài vào giờ ít ảnh hưởng đến developer.
- Kiểm tra build reproducibility hoặc image/toolchain.
- Tạo báo cáo chất lượng, tỷ lệ test hoặc artifacts dạng không nhạy cảm.
- Kiểm tra tích hợp với sandbox/test environment có kiểm soát.

Không nên dùng schedule không có cổng kiểm soát để **deploy production, xóa dữ liệu, rotate secret, thay đổi IAM hoặc dọn tài nguyên nhạy cảm**, trừ khi có thiết kế quyền, phê duyệt và runbook riêng.

### 7.2. Custom pipeline có thể được lập lịch

Một ví dụ đơn giản cho repository Node.js:

```yaml
image: node:22

pipelines:
  custom:
    daily-sandbox-check:
      - step:
          name: Run daily test suite
          script:
            - npm ci
            - npm test
            - echo "Daily tests executed for commit $BITBUCKET_COMMIT"
```

Sau khi commit cấu hình vào `main`, tên `daily-sandbox-check` có thể được chọn trong **New schedule**. Bản thân YAML này **không chứa giờ chạy**. Lịch là tài nguyên được lưu/cấu hình riêng trên Bitbucket.

### 7.3. Các bước tạo lịch trong giao diện

Theo tài liệu **Scheduled and manually triggered pipelines** của Atlassian:

1. Mở đúng repository trên Bitbucket Cloud.
2. Vào **Pipelines**, tìm **Schedules** ở phía trên bên phải hoặc mục tương ứng trong giao diện.
3. Chọn **New schedule**.
4. Chọn **Branch** cần chạy, ví dụ `main`.
5. Chọn **Pipeline** tương ứng, ví dụ `daily-sandbox-check`.
6. Chọn **Schedule**: một trong các chu kỳ được giao diện hỗ trợ như **hourly, daily hoặc weekly**.
7. Chọn thời điểm/khung giờ trong giao diện; đọc cách hiển thị theo **giờ địa phương**.
8. Lưu schedule nếu có quyền và đã được phê duyệt.
9. Trở lại danh sách schedules để xác minh branch, pipeline, tần suất và trạng thái.
10. Khi schedule tạo run thực tế, mở **Pipelines history** để đối chiếu **trigger, commit SHA, steps và kết quả**.

**Không có chuyện thêm `schedule: "09:00"` vào YAML là lịch tự xuất hiện** theo cơ chế này. Muốn thay đổi lịch, cần quản lý schedule trong giao diện hoặc REST API nếu tổ chức cho phép.

### 7.4. Schedule sử dụng commit nào?

Tài liệu Atlassian nói rõ **schedule chạy trên HEAD commit của branch đã chọn**.

Giả sử:

```text
Thứ Hai: main -> commit A
Thứ Ba: main -> commit B
Thứ Tư: main -> commit C
Lịch: daily-sandbox-check ở main, chạy mỗi ngày
```

Kết quả dự kiến:

- Lần chạy thứ Hai dùng **HEAD A**, nếu đó là HEAD khi run bắt đầu.
- Thứ Ba dùng **HEAD B**.
- Thứ Tư dùng **HEAD C**.

Không có push mới? Schedule vẫn có thể tạo run mới **trên cùng SHA** vì đây là kiểm thử theo thời gian, không phải trigger theo commit.

**Không suy rằng “schedule được tạo khi main ở A” thì mọi lần sau đều chạy A.** Với mục đích tái hiện một bản release, người vận hành cần kiểm tra SHA thực tế hoặc chọn run thủ công cho một commit cụ thể.

### 7.5. YAML phải tồn tại trên branch mà schedule chọn

Một lỗi thường gặp: developer mới thêm `daily-sandbox-check` vào branch `feature/pipeline-tuning`, nhưng tạo schedule trên `main` chưa chứa cấu hình đó. Bitbucket không có đúng pipeline để chọn/chạy trên `main`.

Giải pháp:

1. Xem tệp `bitbucket-pipelines.yml` trên **branch đã chọn**.
2. Xác nhận cấu hình custom pipeline đã merge/push lên branch đó.
3. Xác minh tên pipeline không khác chữ hoa/thường.
4. Kiểm tra quyền repo, Pipelines enabled và YAML validation.
5. Lưu lại schedule chỉ sau khi chọn đúng branch/pipeline.

### 7.6. Lịch chạy thêm vào những trigger khác

Atlassian ghi rõ **scheduled pipelines chạy bổ sung** cho những build được kích hoạt bởi commit hoặc chạy thủ công. Nếu cùng một pipeline tự động cũng được tạo schedule, hôm đó có thể có:

```text
08:15  Developer push main -> auto build
09:00  Schedule window -> scheduled build (HEAD main)
09:30  QA bấm Run pipeline -> manual build
```

Đây là **ba run độc lập**; chúng có thể kiểm tra cùng một SHA hoặc các SHA khác nhau tùy thời điểm. Đội cần tính **chi phí build minutes và runner capacity**, cũng như tránh side effect khi hai run overlap.

### 7.7. Giờ địa phương, UTC và việc chạy không đúng từng phút

Điểm dễ nhầm nhất là **ngữ nghĩa lịch trong UI**:

- Người dùng chọn **thời gian theo giờ địa phương** trên giao diện.
- Bitbucket lưu lịch theo **UTC**, theo tài liệu sẽ **không tự điều chỉnh daylight saving time (DST)**.
- Một lịch có thể được kích hoạt **bất cứ lúc nào trong khoảng giờ/khoảng thời gian đã chọn** để phân tán tải hệ thống.
- Vì thế **không hứa chạy chính xác 09:00:00** khi yêu cầu chỉ chọn khung 09:00.

Ví dụ cho đội có múi giờ **Việt Nam UTC+07:00**:

| Người dùng chọn trong UI | UTC tương đương | Điều cần lưu ý |
| --- | --- | --- |
| Hằng ngày vào khung **09:00 giờ Việt Nam** | Khoảng giờ bắt đầu **02:00 UTC** | Bitbucket có thể bắt đầu ở thời điểm khác trong khung đã chọn. |
| Thứ Hai, khung **08:00 giờ Việt Nam** | Khoảng **01:00 UTC thứ Hai** | Xem đúng ngày theo timezone. |
| Mỗi giờ | Không gắn một phút cố định từ UI | Kiểm tra run thực và tổng tải runner. |

Việt Nam không có DST; nếu nhóm có thành viên ở múi giờ có DST hoặc lịch của tài khoản được tạo ở timezone khác, phải kiểm tra cách UI chuyển giờ và so với UTC hiện hành. Với yêu cầu **SLA đúng giờ/phút**, không coi lịch UI này là một bộ hẹn giờ bảo đảm chính xác; cần cơ chế orchestration/monitoring phù hợp.

### 7.8. Xóa hoặc thay đổi lịch

Trong **Pipelines → Schedules**, danh sách hiển thị các schedule của repo. Theo hướng dẫn Atlassian, có thể xóa một lịch bằng biểu tượng **thùng rác** nếu người dùng được phép. REST API hỗ trợ đọc, tạo, sửa và xóa schedule theo UUID.

Trước khi xóa:

- Xác định lịch đúng **repo, branch, pipeline, tần suất và owner**.
- Kiểm tra còn đội QA/DevOps nào phụ thuộc báo cáo định kỳ không.
- Kiểm tra lần run đang chạy: **xóa schedule không nhất thiết dừng run đã bắt đầu**.
- Lưu audit record và thông báo người bị ảnh hưởng.
- Nếu cần tạm dừng, ưu tiên cơ chế **disable** được nền tảng/chính sách hỗ trợ thay vì phá lịch và dựng lại không có hồ sơ.

**Không xóa lịch của môi trường production** chỉ để thử một bài lab.

## 8. Bảng so sánh các tình huống kích hoạt

| Tình huống | Tự chạy khi push? | Có người bấm tại thời điểm chạy? | Revision sử dụng | Rủi ro cần xét |
| --- | --- | --- | --- | --- |
| `branches.main` | Có, khi push phù hợp | Không | Commit của sự kiện push | Có thể chạy liên tục khi đội push nhiều. |
| `custom.qa-on-demand` | Không | **Có**, nếu chạy UI | Branch/commit được chọn | Chạy nhầm branch, nhập sai biến. |
| `custom.daily-sandbox-check` + schedule | Không vì push; có vì schedule | Không mỗi lần | **HEAD branch khi lịch thực thi** | SHA đổi, chạy định kỳ ngay cả khi không push. |
| `branches.main` + `trigger: manual` ở step hai | Pipeline có; step hai chờ | **Có**, tại step hai | Revision của run ban đầu | Artifact/approval có thể hết hạn nếu chờ lâu. |
| `branches.main` vừa push vừa có schedule | Có và có lịch | Không với các lần tự động | Có thể là SHA khác nhau | Trùng run, tăng chi phí, overlap. |

### 8.1. Khi cần tính đúng một lần cho mỗi thay đổi

Không thể chỉ dựa vào tên pipeline để có **exactly once**. Nếu pipeline có side effect như gửi báo cáo, tạo issue hoặc gọi API bên ngoài, cần chọn khóa nghiệp vụ:

```text
repository UUID + pipeline name + commit SHA + mục tiêu + kỳ chạy
```

Đối với tác vụ theo lịch, **cùng SHA ở hai ngày khác nhau có thể là hai lần chạy hợp lệ**. Do đó khóa có thể phải bao gồm **ngày/kỳ kiểm tra**. Với tác vụ phát hành, khóa nên bao gồm **artifact digest/version và environment**, tránh deploy cùng artifact hai lần do manual run và scheduled run trùng nhau.

### 8.2. Tránh overlap và lặp tài nguyên

Nếu lịch chạy mỗi giờ nhưng một run mất 90 phút, nhiều run có thể cùng tranh chấp database sandbox, runner hoặc quota. Đội cần:

- Kiểm tra thời lượng trung bình và P95 của job.
- Giảm tần suất hoặc tách workload khi cần.
- Thiết kế tác vụ an toàn khi chạy lại (idempotent).
- Có khóa ứng dụng/job queue nếu tài nguyên không cho phép chạy song song.
- Giới hạn thời gian, retries và cleanup trong job.
- Theo dõi các run bị pending/stuck do thiếu runner.

## 9. Quan sát pipeline run và kiểm chứng kết quả

### 9.1. Đọc Pipelines history

Sau khi bấm Run hoặc đến kỳ schedule:

1. Mở đúng repository → **Pipelines**.
2. Trong **Pipelines history**, dùng bộ lọc branch, trạng thái, pipeline type hoặc trigger type nếu giao diện hỗ trợ.
3. Chọn run cần kiểm tra; xem **build number**, commit SHA, tên pipeline và cách kích hoạt.
4. Mở từng **step** để đọc log và thời lượng.
5. Xem test report/artifacts nếu đã cấu hình và sản phẩm hiển thị.
6. Ghi thời điểm chạy, kết quả và người/team chịu trách nhiệm.
7. Nếu phải rerun, xác định rõ rerun trên **commit cũ** hay bấm Run một pipeline mới trên branch HEAD đã đổi.

**Không gộp các lần chạy** chỉ vì chúng có cùng tên pipeline. Build `#210` chạy thủ công ở SHA A và build `#211` do lịch chạy ở SHA B là hai bằng chứng khác nhau.

### 9.2. Những trạng thái cần phân biệt

| Trạng thái trên UI (cách hiển thị có thể khác) | Ý nghĩa | Hành động hợp lý |
| --- | --- | --- |
| **Pending** | Đang chờ chuẩn bị/tài nguyên hoặc chưa bắt đầu | Kiểm tra runner/quota, thời điểm và điều kiện thực thi. |
| **In progress** | Pipeline hoặc step đang chạy | Xem tiến độ, không ghi PASS quá sớm. |
| **Successful** | Các phần được thực hiện trong run báo thành công | Kiểm tra **run SHA**, steps và test scope trước khi dùng cho merge gate. |
| **Failed** | Có step hoặc thao tác thất bại | Mở log, tìm lệnh lỗi và khắc phục nguyên nhân. |
| **Stopped** | Run dừng bởi người dùng hoặc sự kiện hệ thống | Không coi là kiểm thử đã đạt; xác minh nguyên nhân. |
| **Paused / waiting at manual step** | Đang chờ hành động của người có quyền | Kiểm tra bước trước, quyền và trạng thái artifact. |

**Kết quả xanh chỉ gắn với những lệnh đã chạy.** Nếu YAML chỉ có `echo "ok"` thì “Successful” không chứng minh test ứng dụng đã pass. Muốn có bằng chứng, cần lệnh test phù hợp, kết quả và quan hệ commit/revision.

### 9.3. Những trường nên ghi trong báo cáo

```text
Repository: acme-lab/checkout-api
Branch:     main
Commit:     <FULL_SHA>
Pipeline:   daily-sandbox-check
Trigger:    SCHEDULED / MANUAL (theo run thực)
Run:        <BUILD_NUMBER_AND_LINK>
Started:    <TIMESTAMP_UTC>
Status:     <ACTUAL_STATE>
Steps:      <DANH_SACH_THUC_TE>
Runner:     <HOSTED_OR_SELF_HOSTED_IF_KNOWN>
Tests:      <RESULTS_OR_NOT_CONFIGURED>
Artifacts:  <LINK_OR_NONE>
Owner:      <RESPONSIBLE_TEAM>
```

Đây là **mẫu điền thông tin**, không phải dữ liệu run đã xảy ra. Khi thông tin không có, ghi **UNKNOWN/chưa xác minh**, không tự điền SUCCESSFUL.

### 9.4. Đối chiếu các lần chạy theo lịch

Một lịch hằng ngày có thể có:

| Ngày minh họa | Commit của `main` lúc run | Kết quả minh họa | Nhận xét |
| --- | --- | --- | --- |
| Ngày A | `a111...` | Successful | Test suite ổn ở revision A. |
| Ngày B | `a111...` | Failed | Không có code mới nhưng dependency/network/time-sensitive test đã đổi. |
| Ngày C | `b222...` | Successful | Cần phân biệt sửa test và sửa code. |

Sự khác biệt giữa Ngày A và B cho thấy **kiểm thử định kỳ có giá trị dù SHA không đổi**. Nó cũng nhắc rằng môi trường, dependency, dữ liệu và dịch vụ ngoài có thể biến động; muốn tái lập build cần kiểm soát các yếu tố đó.

### 9.5. Artifacts và caches

- **Cache** giúp giảm thời gian cài dependency, không phải bản phát hành đáng tin hoặc nguồn dữ liệu kiểm thử duy nhất.
- **Pipelines artifacts** dùng để chuyển/lấy output theo vòng đời của pipeline; không tự được lưu trong Git hoặc Downloads.
- Với manual step chờ lâu, artifact có thể hết hạn trước khi step được tiếp tục.
- Không đưa kết quả chứa token, PII, private key hoặc dữ liệu khách hàng vào artifact/log.
- Nếu cần artifact làm đầu vào triển khai lâu dài, dùng registry/kho thích hợp, ghi **digest + commit SHA + build run**.

## 10. REST API cho người cần quản lý lịch và run tự động

Người mới nên bắt đầu từ **giao diện Bitbucket Cloud**. Với hệ thống lớn, Bitbucket REST API 2.0 cung cấp các endpoint để đọc lịch và run, hoặc tạo/sửa lịch khi có quyền. Không cần API để hoàn thành bài lab cơ bản.

### 10.1. Các endpoint liên quan

| Mục đích | Method | Endpoint tương đối từ `/2.0` |
| --- | --- | --- |
| List pipeline runs | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines` |
| Run một pipeline | `POST` | `/repositories/{workspace}/{repo_slug}/pipelines` |
| Get run theo UUID | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}` |
| List schedules | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines_config/schedules` |
| Create schedule | `POST` | `/repositories/{workspace}/{repo_slug}/pipelines_config/schedules` |
| Get/update/delete schedule | `GET/PUT/DELETE` | `/repositories/{workspace}/{repo_slug}/pipelines_config/schedules/{schedule_uuid}` |
| List runs của một schedule | `GET` | `/repositories/{workspace}/{repo_slug}/pipelines_config/schedules/{schedule_uuid}/executions` |

REST API dùng **`pipelines`** cho run, nhưng đường dẫn danh sách lịch là **`pipelines_config/schedules`** (dấu gạch dưới), không phải `pipelines/schedules`. Đây là lỗi URL rất dễ gặp.

### 10.2. Quyền cho API

Theo tài liệu REST API Pipelines:

- Đọc run/schedules: OAuth `pipeline` hoặc API token scope `read:pipeline:bitbucket` tùy cách xác thực.
- Run pipeline/tạo/sửa schedule: OAuth `pipeline:write` và những scopes đọc/ghi cần thiết theo loại token/endpoint cụ thể; API token ghi dùng `write:pipeline:bitbucket`, và một số endpoint tạo lịch yêu cầu cả read + write.
- Token vẫn phải thuộc danh tính được phép truy cập repository; scope không tự cho quyền mọi repository.
- **Không lưu token ở YAML, request URL hoặc log**.

### 10.3. Ví dụ API chỉ đọc danh sách lịch

Ví dụ Bash sau giả định `BB_ACCESS_TOKEN` là **Bearer access token phù hợp**; Atlassian scoped API token có thể dùng cơ chế xác thực khác, cần làm theo tài liệu loại token:

```bash
export BB_WORKSPACE="acme-lab"
export BB_REPO="checkout-api"
export BB_API="https://api.bitbucket.org/2.0"

curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_API}/repositories/${BB_WORKSPACE}/${BB_REPO}/pipelines_config/schedules"
```

Response có thể chứa `values[]`, `next` và các trường như `uuid`, `enabled`, `target`, `cron_pattern`. **Đọc hết pagination** nếu cần audit mọi lịch trong repo.

### 10.4. Cron pattern của lịch tạo bằng API

Tài liệu Atlassian nêu các lịch tạo bằng API có thể được hiển thị dưới dạng **Cron expression** trong giao diện, ví dụ `0 10 15 * *`. REST API schedule có trường `cron_pattern` cùng `target`, `enabled`.

Ví dụ **minh họa cách đọc cron năm trường**, không phải request tạo lịch đã kiểm thử:

```text
0 2 * * *        # Phút 0, giờ 02:00 UTC, mỗi ngày
0 1 * * 1        # Phút 0, giờ 01:00 UTC, thứ Hai
```

**Không suy rằng schedule tạo qua UI có thể bảo đảm chạy đúng phút 0**, cũng không sao chép cron từ một hệ thống khác mà không xem quy tắc và timezone của Bitbucket. Khi cần lập lịch qua API:

1. Đọc **schema `target`** và `cron_pattern` hiện hành trong REST docs.
2. Xác định branch và selector của custom pipeline.
3. Kiểm tra quyền và chốt UTC, tránh lỗi DST.
4. Chỉ POST trong sandbox sau khi có phê duyệt, rồi GET lại schedule UUID.
5. Theo dõi executions thật và xử lý lỗi; không lấy HTTP `201` làm bằng chứng job đã chạy thành công.

### 10.5. Đừng nhầm “API tạo lịch” với “API tạo pipeline run”

- `POST /pipelines` yêu cầu tạo một **run** theo target (branch/commit/custom selector) ngay hoặc theo hành vi endpoint.
- `POST /pipelines_config/schedules` yêu cầu lưu **một quy tắc định kỳ**; không có nghĩa đã thực thi ngay.
- `GET /pipelines_config/schedules/{uuid}/executions` giúp tra những lần chạy được liên hệ với lịch.

Hành động qua API có thể tiêu thụ build minutes hoặc tạo side effect, vì vậy script quản trị phải có **idempotency**, chống tạo schedules trùng và audit.

## 11. Bảo mật khi pipeline chạy theo yêu cầu hoặc theo lịch

### 11.1. Kiểm soát người được chạy

Tài liệu Atlassian yêu cầu **Write access** để chạy pipeline thủ công. Đội cần:

- Không cấp Write chỉ vì một người muốn xem log; cân nhắc người có quyền chạy job.
- Giới hạn những branch được phép chạy lệnh có secret mạnh.
- Review các thay đổi trong `bitbucket-pipelines.yml` và scripts được pipeline gọi.
- Dùng môi trường test/sandbox cho custom pipeline được kích hoạt dễ dàng.
- Kiểm tra runtime inputs/allowed-values nhưng **không coi allowed-values là hàng rào phân quyền**.
- Với deployment cần deployment permissions, branch restrictions, manual approvals và release owner phù hợp.

### 11.2. Scheduled job không phải deployment gate

Một lịch `daily-sandbox-check` chạy hằng ngày và kết quả **Successful** không tự chứng minh:

- PR đang mở đã được mọi reviewer cần thiết approve.
- Merge checks của branch `main` đang áp dụng và cưỡng chế đúng.
- Code đã được build theo đúng commit đề nghị merge.
- Artifact mới đã được triển khai lên staging/production.
- Người dùng production đã nhận phiên bản mới.

Muốn dùng kết quả của job định kỳ như input cho quyết định release, cần định nghĩa rõ **khoảng thời gian hiệu lực, revision, môi trường và phép kiểm tra nào đủ điều kiện**. CI trên SHA cũ không nên làm điều kiện thông qua mã mới.

### 11.3. Quản lý secrets

| Dữ liệu | Nơi lưu phù hợp | Không nên làm |
| --- | --- | --- |
| URL public sandbox | YAML hoặc biến không nhạy cảm nếu phù hợp | Dùng URL production bất ngờ cho bài test demo. |
| Token test environment | Secured repository/deployment variable | Nhập qua custom variable không được bảo vệ. |
| API key production | Secret manager/deployment variable và quyền tối thiểu | Đặt trong `script`, `echo` hoặc artifact. |
| Khóa SSH deploy | Cơ chế bảo mật/kho secrets được quản trị | Commit private key vào Git. |
| Chọn test suite | Custom variable có `allowed-values` | Cho người dùng nhập lệnh shell rồi thực thi bằng `eval`. |

**Secured variables vẫn có rủi ro nếu người có quyền sửa pipeline YAML có thể khiến job dùng secret ngoài mục đích.** Cần kết hợp review mã và phân quyền chạy/triển khai chứ không chỉ dựa vào việc Bitbucket ẩn giá trị biến.

### 11.4. Self-hosted runner

Một số pipeline sử dụng **self-hosted runner** thay cho runner được Bitbucket quản lý. Các step có thể cần `runs-on` với nhãn runner tương ứng. Ví dụ minh họa **chỉ trong môi trường đã có runner được cấu hình**:

```yaml
pipelines:
  custom:
    qa-runner-check:
      - step:
          name: Check sandbox runner
          runs-on:
            - self.hosted
            - linux
          script:
            - echo "Checking runner availability"
            - uname -a
```

Tên labels/runtime phải tương thích loại runner tổ chức tạo. Khi job pending lâu, kiểm tra:

- Runner có **online**, không bị disable hay offline?
- Label có khớp `runs-on`?
- Runner có đủ capacity/network để tải dependency?
- Script có cần credential/quyền filesystem quá rộng?
- Máy runner có được cập nhật bảo mật và phân tách workload không?

**Không dùng runner production** cho PR thử từ fork hoặc branch không tin cậy chỉ vì job trên hosted runner chậm.

### 11.5. Chi phí, tài nguyên và độ tin cậy

Schedule có thể chạy dù không có commit mới. Nếu tạo lịch hourly cho test suite dài, bạn có thể dùng nhiều build minutes/quota và làm tắc runner.

Thiết kế vận hành nên có:

- Owner chịu trách nhiệm schedule và chi phí.
- Tần suất dựa trên nhu cầu, không chỉ “càng thường xuyên càng tốt”.
- Giới hạn resource và timeout theo policy.
- Alert khi run fail/lỡ kỳ hoặc pending quá lâu.
- Cơ chế xử lý việc chạy lặp, rollback kết quả và cleanup.
- Thời điểm kiểm tra lại schedule khi repository/branch bị đổi tên hoặc ngừng sử dụng.

## 12. Tình huống thực tế: kiểm tra Checkout theo yêu cầu và hằng ngày

### 12.1. Bối cảnh

Đội Commerce quản lý repository private `acme-lab/checkout-api`. Trên `main`, mỗi lần push đã có unit test cơ bản. Tuy nhiên:

- QA đôi khi muốn chạy **regression test** trước demo hoặc khi vừa sửa bug.
- Đội vận hành muốn chạy **smoke test sandbox hằng ngày**, ngay cả khi repo không có commit mới.
- Cả hai công việc không được tự động deploy production hoặc sử dụng token production.
- Release owner cần có bằng chứng **commit SHA + build number + test results** khi đánh giá PR/phát hành.

**Phương án:** Dùng hai **custom pipelines** riêng, một cho QA có tham số, một cho lịch. Không cần tạo thêm branch chỉ để lên lịch.

### 12.2. YAML đề xuất

```yaml
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Fast feedback on main
          script:
            - npm ci
            - npm test

  custom:
    qa-on-demand:
      - variables:
          - name: TEST_SUITE
            default: smoke
            allowed-values:
              - smoke
              - regression
      - step:
          name: Test suite chosen by QA
          script:
            - npm ci
            - |
              if [ "$TEST_SUITE" = "regression" ]; then
                npm run test:regression
              else
                npm run test:smoke
              fi

    daily-sandbox-check:
      - step:
          name: Daily sandbox test suite
          script:
            - npm ci
            - npm run test:smoke
            - echo "Verified commit $BITBUCKET_COMMIT"
```

Điều kiện: repo thật phải có các scripts `test`, `test:smoke`, `test:regression`, network/dependencies và image Node tương thích. Đây là **mẫu hướng dẫn**, không phải bảo đảm mọi repo Node sẽ chạy.

### 12.3. Triển khai trong sandbox

1. Developer mở PR thêm YAML và scripts test, code reviewer kiểm tra tác động.
2. Sau khi nhánh `main` có cấu hình, QA vào **Pipelines → Run pipeline → main → qa-on-demand**.
3. QA chọn `TEST_SUITE=regression` và bấm Run; ghi commit và trạng thái run thực.
4. Maintainer có quyền vào **Pipelines → Schedules → New schedule**.
5. Chọn `main`, `daily-sandbox-check`, tần suất **daily**, khung giờ phù hợp đội; lưu sau khi phê duyệt.
6. Xem lại danh sách lịch và run ở kỳ thực tế để đối chiếu branch/commit/test.
7. Nếu test fail, mở log, phân biệt lỗi mã, dữ liệu sandbox và lỗi kết nối.
8. Ghi link run/commit vào báo cáo QA, không dán token hoặc dữ liệu đầu vào nhạy cảm.

### 12.4. Ba kịch bản vận hành

| Kịch bản | Quan sát | Quyết định phù hợp |
| --- | --- | --- |
| QA chạy `regression` khi `main` ở commit A, PASS | Run thủ công có SHA A, step regression đã chạy | Báo kết quả cho A; PR ở B cần bằng chứng riêng. |
| Hôm sau lịch chạy cùng SHA A nhưng FAIL | Không có code mới, run mới fail | Điều tra dữ liệu, dependency/network và test không ổn định; không đổ lỗi ngay cho commit mới. |
| `main` đã tiến lên SHA B trước kỳ chạy | Scheduled run ở HEAD B | Ghi đúng SHA B; không gọi đây là “retest A”. |

### 12.5. Nhầm lẫn có thể gây sự cố

Một developer thấy `daily-sandbox-check` xanh và cho rằng mọi PR hôm đó an toàn để merge. Nhưng scheduled run đã kiểm tra `main` tại SHA A, còn PR đang đề nghị thêm commit B chưa được merge. **Không có bằng chứng B đã pass**. Merge checks phải dựa vào CI/review phù hợp revision của PR, không lấy một scheduled run không cùng source/merge-result để thay thế.

### 12.6. Khi phải thay lịch

Đội thay smoke test từ daily sang weekly vì tốn tài nguyên. Maintainer cần:

- Xác minh owner và mục đích lịch.
- Xem lịch/runs hiện tại, tần suất, build minutes và tác động QA.
- Thay đổi/xóa lịch qua giao diện hoặc API có quyền.
- Đọc lại schedules list, ghi thay đổi vào release/operating record.
- Kiểm tra lần run mới và thông báo nhóm nếu khoảng bao phủ kiểm thử thay đổi.

Không thay `daily-sandbox-check` thành pipeline chạy lệnh production chỉ vì cùng tên custom.

## 13. Khắc phục lỗi: pipeline không chạy đúng dự kiến

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Không có menu Pipelines | Chưa bật tính năng, sai repository, thiếu quyền hoặc hạn chế gói | Xem Repository settings/Plan và tài khoản có quyền. |
| `bitbucket-pipelines.yml` không có hiệu lực | Sai tên, sai thư mục, YAML lỗi hoặc chưa push | Kiểm tra tệp ở **root** trên branch được chọn. |
| Custom pipeline không xuất hiện trong Run dialog | `custom` không nằm đúng dưới `pipelines` hoặc chọn branch chưa có config | Kiểm tra indentation, tên và commit chứa YAML. |
| `qa-on-demand` chạy khi push dù tưởng chỉ manual | Cấu hình tương tự nằm trong `default`/`branches` hoặc job khác cùng tên | Phân biệt các definition/trigger và lịch được tạo. |
| Run pipeline bị chặn/không có nút Run | Thiếu **Write permission** hoặc policy/gói | Kiểm tra quyền; không dùng credential người khác. |
| Không chọn được biến trong custom | Thiếu `variables` hoặc dùng YAML/branch cũ | Kiểm tra định nghĩa input trong đúng custom pipeline. |
| Nhập `TEST_SUITE=regression` nhưng fail `command not found` | Repo không có `npm run test:regression` hoặc image thiếu tool | Kiểm tra `package.json`, image và log. |
| Pipeline chạy trên commit không mong muốn | Chạy từ branch HEAD thay vì commit cụ thể | Đối chiếu `BITBUCKET_COMMIT` và run details, dùng Commits khi cần tái hiện. |
| Không thấy lịch vừa tạo | Chưa lưu, sai repo hoặc thiếu quyền xem schedules | Vào đúng **Pipelines → Schedules**, xác minh quyền. |
| Schedule không có pipeline để chọn | Config pipeline không có trong YAML của branch lịch | Commit/merge cấu hình vào branch được chọn. |
| Lịch không chạy đúng 09:00:00 | Dịch vụ phân tán trigger trong khung giờ, lịch lưu UTC | Kiểm tra timezone và cửa sổ chạy; không dùng UI làm SLA đúng từng phút. |
| Lịch chạy lệch một giờ sau DST | Schedule lưu UTC không điều chỉnh DST | Xem lại cài đặt khi múi giờ địa phương thay đổi. |
| Schedule chạy dù không có push | Đây là hành vi hợp lệ của scheduled pipeline | Ghi lại kỳ chạy và SHA; đừng coi là push mới. |
| Run xuất hiện hai lần cùng SHA | Có auto trigger + schedule/manual, hoặc retry/job khác | Xem trigger type, run ID và cấu hình, thiết kế idempotency. |
| Run `Pending` kéo dài | Runner thiếu capacity, offline/disabled hoặc labels không khớp | Xem runner status, `runs-on`, quota và network. |
| Run `Failed` ngay khi `npm ci` | Dependency/lockfile/runtime sai hoặc registry lỗi | Xem log, lockfile, network và image. |
| Manual step không thể bấm | Step trước fail, người dùng thiếu Write, artifact hết hạn hoặc run đã dừng | Xem thứ tự steps, trạng thái/artifact và quyền. |
| `trigger: manual` là step đầu báo lỗi | Cấu hình không hợp lệ | Dùng **`pipelines.custom`** khi cần pipeline chỉ chạy manual. |
| Schedule có run xanh nhưng test không đủ | YAML chỉ chạy một phần test hoặc ở SHA khác | Đọc script/test summary và commit thực, không suy từ màu xanh. |
| Pipeline thấy secret rỗng | Biến chưa cấu hình, sai scope/tên hoặc không khả dụng trong flow | Kiểm tra secured vars/deployment context; không in token ra log. |
| PR từ fork làm lộ biến hoặc bị chặn | Policy ngăn secrets cho mã không tin cậy | Không hạ quyền bảo vệ; thiết kế flow review an toàn. |
| Pipeline chạy nhưng release không xuất hiện | Job chỉ build/test, chưa có step publish/deploy | Tách build artifact, Downloads và deployment; xem flow thực. |
| Không thấy log đã chạy trước đó | Run/retention/permission/nhầm repo | Tìm theo build number, SHA, trigger và liên hệ owner. |

### 13.1. Quy trình kiểm tra theo thứ tự

1. Repo/workspace và gói đúng chưa? Pipelines đã bật chưa?
2. `bitbucket-pipelines.yml` có nằm ở root và có trong **branch được chọn** không?
3. Pipeline định nghĩa trong `custom` hay `branches`? Có vô tình khai báo trigger khác không?
4. Người chạy có Write quyền hợp lệ và input variables đúng không?
5. Run thật được tạo chưa? Build number/trigger/commit SHA là gì?
6. Nếu schedule, branch/selected pipeline, tần suất, UTC và cửa sổ chạy là gì?
7. Run pending do runner/capacity hay đang chờ manual step?
8. Run fail tại lệnh nào, log có chứa dữ liệu nhạy cảm cần lọc không?
9. Artifacts/test report có thật không? Đã hết hạn chưa?
10. Sau khi sửa, chạy lại trong sandbox, ghi link bằng chứng và báo người phụ trách.

Không sửa tình trạng “lịch không chạy” bằng cách tự thêm token production hoặc chuyển runner nhạy cảm sang public.

## 14. Bài thực hành: một pipeline manual và một lịch sandbox

**Điều kiện lab:** Workspace Bitbucket Cloud `devops-lab` có repository `checkout-pipelines-practice` với branch `main`. Giảng viên cấp quyền phù hợp; nếu chỉ có Read, học viên làm phần thiết kế/mô phỏng và **không chạy/xóa lịch thật**.

### Phần A — Soạn một custom pipeline

1. Tạo branch làm bài từ `main` theo quy trình Git.
2. Viết `bitbucket-pipelines.yml` ở root với custom pipeline `check-on-demand`.
3. Step chỉ in `$BITBUCKET_COMMIT` và chạy một command **không nguy hiểm**, ví dụ `echo`.
4. Commit file và mở PR cho giảng viên/code reviewer xem trước.
5. Sau khi được phép push/merge sang branch lab, mở **Pipelines → Run pipeline**.
6. Chọn đúng branch và `check-on-demand`; xác nhận **Run**.
7. Ghi link run, SHA, build number, trạng thái và log.

### Phần B — Thêm input có kiểm soát

1. Thêm `variables` với `TEST_SUITE` mặc định `smoke` và allowed values `smoke`, `regression`.
2. Trong step, **chỉ echo giá trị** hoặc chọn script test được phép; không dùng `eval`.
3. Tạo/run trong sandbox với `smoke`.
4. Chạy lần thứ hai với `regression` nếu có quyền.
5. Đối chiếu hai run có cùng commit SHA hay đã thay đổi, và khác input nào.
6. Trả lời tại sao **không nên đặt mật khẩu** vào runtime input.

### Phần C — Tạo lịch theo ngày

1. Thêm custom pipeline `daily-sandbox-check` với step `echo` hoặc test nhỏ.
2. Commit/merge cấu hình vào branch `main` của sandbox theo quy trình.
3. Mở **Pipelines → Schedules → New schedule**.
4. Chọn branch `main`, pipeline `daily-sandbox-check` và tần suất **daily**.
5. Chọn khung giờ theo quy định lab, ghi giờ địa phương và UTC quy đổi.
6. Lưu khi được cho phép; xem lại danh sách schedule.
7. Khi có run thật, đối chiếu HEAD SHA, trigger type và log; nếu chưa có run, chỉ ghi **schedule đã tạo, chưa có bằng chứng thực thi**.
8. Không để lại lịch tốn build minutes ngoài thời gian bài thực hành: yêu cầu giảng viên/owner phê duyệt xóa hoặc tắt theo quy trình.

### Phần D — Phân tích tình huống

**Tình huống 1:** QA chạy custom pipeline trên `feature` nhưng schedule lại trỏ `main`. Vì sao hai run có thể test code khác nhau?

**Tình huống 2:** Schedule chọn 09:00 theo giờ Việt Nam nhưng run xuất hiện lúc 09:37. Đây có nhất thiết là lỗi không?

**Tình huống 3:** Pipeline trên `main` có `npm test` tự động, custom `qa-on-demand` và một lịch daily. Vì sao ba run cùng SHA có thể xuất hiện trong một ngày?

**Tình huống 4:** Manual step chờ phê duyệt nhiều tuần và artifact cũ không còn. Nên lưu artifact phát hành ở đâu và giải quyết việc hết hạn thế nào?

**Tình huống 5:** Run `Successful` nhưng PR vừa được push thêm SHA mới. Có được coi merge checks đã đạt cho PR hiện tại không?

### Phần E — Báo cáo kết quả thực hành

Học viên lập bảng:

| Trường | Run thủ công | Run theo lịch |
| --- | --- | --- |
| Repository | [repo thực] | [repo thực] |
| Pipeline name | [custom name] | [scheduled pipeline name] |
| Branch | [branch đã chọn] | [branch schedule chọn] |
| Commit SHA | [SHA run thực] | [HEAD SHA tại run thực] |
| Trigger type | Manual | Scheduled |
| Run/build number | [link/ID] | [link/ID hoặc chưa có] |
| Trạng thái | [trạng thái thật] | [trạng thái thật hoặc chưa chạy] |
| Steps/tests | [lệnh thực thi] | [lệnh thực thi] |
| Quyền/secret | [đánh giá] | [đánh giá] |
| Kết luận | [đạt/chưa đạt] | [đạt/chưa đạt] |

Nếu chưa có schedule execution trong thời gian lab, **không bịa status Successful**: lưu bằng chứng schedule config và ghi “chưa đến kỳ/không có run quan sát được”.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Hiểu trigger | Phân biệt auto, custom, manual step và schedule. |
| YAML | File ở root, syntax hợp lệ, tên custom rõ ràng. |
| Thực thi manual | Chọn đúng branch/commit/pipeline, ghi run ID thật. |
| Runtime variables | Có `default`/`allowed-values`, không chứa secret. |
| Schedule | Chọn branch, pipeline, tần suất, hiểu UTC/khung giờ. |
| Revision | Giải thích và ghi đúng SHA cho manual/scheduled run. |
| Logs | Xem step/test result; không suy PASS từ YAML. |
| Quyền | Không bypass Write/branch restrictions/deployment permissions. |
| Vòng đời | Có owner và kế hoạch kiểm tra/tắt/xóa lịch lab. |

## 15. Checklist cho người quản lý pipeline chạy thủ công hoặc theo lịch

### 15.1. Trước khi cấu hình

- [ ] Đã xác định **mục đích** của manual run hoặc schedule, không trùng nhiệm vụ vô ích?
- [ ] Repository, project và workspace đúng, branch có YAML hợp lệ?
- [ ] Pipeline cần tạo có nằm trong `pipelines.custom` nếu không muốn tự chạy khi push?
- [ ] Các scripts, dependency, image và runtime có thể chạy trong môi trường đã chọn?
- [ ] Reviewer đã xem thay đổi YAML và những lệnh thực thi?
- [ ] Run có side effect không, có thể làm ảnh hưởng dữ liệu/production không?
- [ ] Người/bot chạy có quyền phù hợp nhưng không vượt quyền cần thiết?
- [ ] Secrets nằm trong secured variables và không được in ra log?
- [ ] Với runner tự quản lý, labels/network/capacity và quyền đã được kiểm tra?

### 15.2. Khi chạy thủ công

- [ ] Đúng pipeline name?
- [ ] Đúng branch hoặc commit SHA cần kiểm tra?
- [ ] Các input variables là giá trị hợp lệ, không phải credential?
- [ ] Người thực hiện có **Write access** theo chính sách?
- [ ] Run mới được tạo có ID/commit/trigger như dự kiến?
- [ ] Kết quả phải được kiểm tra ở **steps/logs**, không chỉ trạng thái xanh?
- [ ] Nếu có manual step, đã kiểm tra step trước và artifact còn hiệu lực?

### 15.3. Khi tạo lịch

- [ ] Chọn đúng branch và pipeline có trong YAML của branch đó?
- [ ] Tần suất hourly/daily/weekly có hợp lý với workload/quota?
- [ ] Đã đối chiếu giờ địa phương với UTC và hiểu DST không tự điều chỉnh?
- [ ] Không hứa chính xác từng phút trong một cửa sổ trigger?
- [ ] Có owner giám sát **lần run thật**, không chỉ người tạo schedule?
- [ ] Có cảnh báo run fail/pending/bị lỡ kỳ?
- [ ] Có cách dừng/xóa schedule khi ngừng dùng và kiểm tra run đã bắt đầu?
- [ ] Đã xử lý nguy cơ overlap, duplicate side effects và đồng bộ với CI khác?

### 15.4. Sau khi chạy

- [ ] Ghi repo, pipeline name, trigger, branch, **SHA**, build number và timestamp?
- [ ] Test/scan thực sự chạy đủ phạm vi cần thiết?
- [ ] Log, artifact hoặc test report không chứa dữ liệu nhạy cảm?
- [ ] Sự khác biệt giữa run trên PR, main và scheduled HEAD đã được hiểu?
- [ ] Nếu dùng kết quả cho release, đã đối chiếu revision và merge checks đúng không?
- [ ] Không suy “run successful” = “đã deploy production” hoặc “mọi người dùng đã cập nhật”?
- [ ] Khi thất bại, có ticket/owner, nguyên nhân và bằng chứng thay vì retry vô hạn?

## 16. Câu hỏi tự kiểm tra

**1. `pipelines.custom` dùng để làm gì?**  
Định nghĩa pipeline không tự chạy khi push; nó có thể được khởi chạy thủ công, lập lịch hoặc qua cơ chế trigger tường minh được hỗ trợ.

**2. `trigger: manual` có làm toàn pipeline trở thành chỉ chạy thủ công không?**  
Không. Nó làm một step/stage chờ người tiếp tục trong pipeline đã bắt đầu; không được là step/stage đầu tiên.

**3. Làm sao tạo pipeline chỉ chạy khi QA bấm nút?**  
Định nghĩa nó dưới `pipelines.custom` và dùng Run pipeline theo branch/commit phù hợp; không tạo schedule cho job nếu không muốn chạy định kỳ.

**4. Chạy pipeline thủ công từ đâu?**  
Từ **Pipelines**, **Branches** hoặc **Commits** trong Bitbucket Cloud, theo luồng và quyền được hỗ trợ.

**5. Người dùng cần quyền gì để chạy thủ công?**  
Theo Atlassian, cần **Write permission** đến repository; môi trường triển khai còn có chính sách riêng.

**6. Thêm `custom` vào YAML có tự tạo schedule không?**  
Không. Cần cấu hình lịch qua **Pipelines → Schedules → New schedule** hoặc REST API thích hợp.

**7. Schedule trong UI hỗ trợ các chu kỳ phổ biến nào?**  
Theo hướng dẫn Atlassian: **hourly, daily, weekly**. Một số lịch tạo qua API có dạng Cron.

**8. Schedule chạy commit nào?**  
**HEAD commit của branch đã chọn** tại thời điểm schedule run, không cố định SHA khi tạo lịch.

**9. Vì sao chạy theo lịch được dù không có commit mới?**  
Vì lịch là trigger dựa trên thời gian, độc lập với trigger push; có thể test lại cùng SHA dưới điều kiện môi trường mới.

**10. Vì sao lịch chọn 09:00 không nhất thiết chạy đúng 09:00:00?**  
Vì Bitbucket có thể khởi động ở bất cứ thời điểm nào trong khoảng thời gian đã chọn để phân tán tải.

**11. Bitbucket lưu lịch UI theo múi giờ nào?**  
Theo Atlassian, người dùng chọn giờ địa phương nhưng lịch được lưu theo **UTC**, không tự điều chỉnh theo DST.

**12. Nếu `main` chưa có pipeline name được chọn, cần làm gì?**  
Kiểm tra YAML trên `main`, sửa/merge cấu hình qua PR và chọn lại đúng branch/pipeline; không dựa vào YAML mới có trên feature branch.

**13. Custom pipeline nhận input bằng cách nào?**  
Khai báo `variables` với `name` và tùy chọn `default`, `allowed-values`, `description` dưới custom pipeline.

**14. Vì sao không nên nhập token vào custom runtime variable?**  
Vì runtime input không phải secret store, có thể bị lộ qua UI/script/log; dùng secured variables và giới hạn quyền.

**15. Sự khác biệt giữa `BITBUCKET_COMMIT` và `BITBUCKET_BRANCH` là gì?**  
`BITBUCKET_COMMIT` xác định revision cụ thể, `BITBUCKET_BRANCH` biểu diễn tên branch khi có trong ngữ cảnh run. Để truy vết test, cần SHA thay vì chỉ branch name.

**16. Một run Successful có chứng minh PR hiện tại đủ điều kiện merge không?**  
Không. Phải xem test scope, SHA của run, approval, merge checks và branch restrictions theo chính sách.

**17. Vì sao một pipeline đã có bước `trigger: manual` vẫn có thể chạy tự động khi push?**  
Vì pipeline nằm trong rule tự động `branches/default`; chỉ bước manual phía sau chờ người tiếp tục.

**18. Sau nhiều ngày chờ manual step, artifact có thể gặp vấn đề gì?**  
Artifact có thể hết hạn theo retention (tài liệu Atlassian nêu 14 ngày cho manual step phụ thuộc artifacts); cần kho phát hành lâu dài nếu muốn giữ artifact.

**19. Pipeline scheduled và manual có thể chạy cùng một SHA không?**  
Có. Đây là hai run độc lập có thể cùng revision nhưng khác thời gian/trigger; phải thiết kế idempotency nếu có side effect.

**20. Nếu scheduled run pending vì runner offline, nên xử lý thế nào?**  
Kiểm tra runner status, labels `runs-on`, capacity/network và quyền; không tự chuyển sang runner production hoặc mở quyền bí mật.

**21. Khi muốn xem lịch bằng REST API dùng endpoint nào?**  
`GET /2.0/repositories/{workspace}/{repo_slug}/pipelines_config/schedules`; phân biệt với `GET /pipelines` là danh sách run.

**22. Vì sao không nên cho custom pipeline trên branch bất kỳ tự triển khai production?**  
Vì người có quyền chạy/sửa YAML hoặc mã từ branch/fork có thể kích hoạt job mang credential mạnh; cần deployment permissions, branch controls, reviewer và release approval.

**23. Khi lịch chạy thất bại, có thể khẳng định Bitbucket sẽ tự retry cho tới khi pass không?**  
Không. Không nên dựa vào một cơ chế rerun vô hạn mặc định; xem lịch sử run, chính sách retry, cảnh báo và xử lý có kiểm soát.

**24. Tại sao phải ghi build number và SHA vào báo cáo QA?**  
Để phân biệt những run cùng tên/branch và xác minh chính xác revision, môi trường và tập test đã được kiểm tra.

## Tài liệu tham khảo

1. [Scheduled and manually triggered pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/) — Custom pipelines, chạy từ Pipelines/Branches/Commits, manual step và cấu hình schedule.
2. [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/) — `default`, `branches`, `custom`, manual runtime variables, `allowed-values`.
3. [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `trigger: manual`, thứ tự steps/stages, điều kiện chạy, lưu giữ artifacts.
4. [Configure your first pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/) — Tạo YAML, bật Pipelines và các cấu hình cơ bản.
5. [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — Secured variables, scopes theo workspace/repository/deployment, variable precedence.
6. [View your pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/) — Lịch sử run, bộ lọc, trạng thái, logs và test information.
7. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — API tạo run, list schedules, tạo/sửa/xóa schedule, executions và quyền.
8. [Bitbucket Cloud runners troubleshooting — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/) — Trạng thái runner, label và log.
9. [Troubleshooting Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-pipelines/) — Các lỗi build, dependency, cache, artifact, trigger và tài nguyên.

## Tóm tắt

Để tạo pipeline chạy **thủ công**, hãy định nghĩa một **custom pipeline** dưới `pipelines.custom` trong `bitbucket-pipelines.yml`, commit lên branch cần chạy và dùng **Run pipeline** với branch/commit, tên pipeline và input hợp lệ. **Manual step** với `trigger: manual` chỉ dừng một bước trong pipeline đã được khởi tạo, **không thể là bước đầu tiên**. Để chạy **theo lịch**, tạo cấu hình trong **Pipelines → Schedules**, chọn branch/pipeline/tần suất và nhớ rằng Bitbucket chạy trên **HEAD branch**, dùng lịch **UTC**, có thể khởi động trong **khoảng thời gian** được chọn và tạo run bổ sung cho các trigger khác. Mọi run cần được kiểm tra bằng **commit SHA, build number, logs và kết quả test**, kết hợp quản trị quyền Write, secured variables, runner, branch restrictions, code review và merge checks. Tự động hóa đúng giúp đội nhóm kiểm tra định kỳ, tái hiện lỗi và phối hợp phát hành trên Bitbucket **có kiểm soát, tiết kiệm tài nguyên và truy vết được**.





