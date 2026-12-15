# Kiểm soát triển khai đồng thời vào cùng môi trường

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, người học đã tổ chức công việc bằng workspace, repository Git, phân quyền, branch, pull request, code review, merge checks và Bitbucket Pipelines. Khi nhóm tự động hóa phát hành, một thay đổi có thể vượt qua kiểm tra CI nhưng vẫn gây sự cố nếu **hai pipeline triển khai vào cùng một môi trường cùng lúc**.

Ví dụ, pipeline A đang nâng cấp ứng dụng trên staging thì pipeline B bắt đầu đẩy phiên bản khác lên chính staging đó. Các thao tác có thể ghi đè hình ảnh container, cấu hình, schema hoặc trạng thái hạ tầng. **Deployment concurrency control** của Bitbucket Cloud giúp tránh việc nhiều tracked deployments thực hiện đồng thời trên cùng deployment environment. Tuy nhiên, công cụ này không tự chọn phiên bản đúng và không thay thế quyền triển khai.

Sau bài học, bạn có thể:

1. Giải thích race condition và các rủi ro của deployment đồng thời.
2. Gắn step hoặc stage với môi trường bằng khóa YAML `deployment:`.
3. Hiểu khi nào Bitbucket tạm dừng deployment thứ hai và cách xử lý **Paused/Halted**.
4. Lựa chọn deployment step hay deployment stage để giữ lock đúng phạm vi.
5. Phân biệt deployment lock, `concurrency-group`, runner capacity, manual approval và deployment permissions.
6. Kiểm tra commit/artifact và bản đang chạy trước khi Resume, Rerun hoặc Redeploy.
7. Theo dõi lịch sử deployment, xử lý lock bị kẹt và phạm vi phối hợp nhiều repository.
8. Thực hành bằng **sandbox hoàn toàn giả lập** không chứa script deploy production.

> **Phạm vi:** Bài áp dụng cho **Bitbucket Cloud Pipelines**, không phải Bitbucket Data Center. Tên workspace, repository, environment, branch, commit và artifact trong ví dụ là giả lập. Các script `echo`, `test` và `sleep` chỉ mô phỏng công việc; chúng không triển khai phần mềm thật. Không chạy các ví dụ cạnh tranh trên environment production hoặc repository có release đang hoạt động.

## 1. Vì sao phải ngăn hai deployment chạy cùng lúc?

### 1.1. Race condition khi phát hành

Giả sử repository `team-platform/orders-api` có hai thay đổi:

- Pipeline A ứng với commit `a1b2c3`, dự định deploy phiên bản `2.4.0` lên staging.
- Pipeline B ứng với commit `d4e5f6`, dự định deploy phiên bản `2.4.1` lên **chính staging**.
- Pipeline A cập nhật schema hoặc config; B cũng thay đổi ứng dụng và service routing.
- Nếu cả hai cùng ghi, kết quả cuối có thể phụ thuộc **thứ tự hoàn tất** chứ không phải thứ tự được phê duyệt.

Một số rủi ro:

| Rủi ro | Ví dụ thực tế |
| --- | --- |
| **Ghi đè phiên bản** | Pipeline B hoàn tất trước, A kết thúc sau và ghi lại image cũ |
| **Sai tương thích** | Service của B chạy khi migration A còn chưa hoàn thành |
| **Cấu hình xung đột** | Hai script cùng cập nhật ConfigMap, load balancer hoặc feature flag |
| **Artifact nhầm lẫn** | Step deploy lấy artifact không gắn với commit đã review |
| **Khó audit** | Hai pipeline đều Successful, nhưng không rõ version nào đang chạy |
| **Rollback rủi ro** | Pipeline A rollback khi B đã áp dụng thay đổi mới hơn |
| **Tài nguyên chung bị giành** | Hai jobs đồng thời chạy Terraform apply lên cùng một state |

**Khóa đồng thời** chỉ giúp tránh xung đột do cùng thời điểm thực thi. Nó không tự bảo đảm thứ tự phát hành phù hợp, rollback an toàn hoặc mã đã được review.

### 1.2. Không phải mọi công việc song song đều nguy hiểm

- **Build và unit test** của hai branch có thể chạy song song, miễn không ghi vào tài nguyên chung.
- **Deploy lên staging và test** có thể diễn ra song song nếu hai môi trường thực sự độc lập.
- **Hai lần deploy lên staging** thường cần tuần tự.
- **Hai pipeline deploy vào hai environment có tên khác nhau nhưng trỏ cùng cluster/database** vẫn có thể gây xung đột nếu không có lớp phối hợp bổ sung.

Phân biệt **tên Bitbucket environment** với **tài nguyên vật lý thực tế** là nền tảng để cấu hình đúng.

## 2. Mô hình Deployment concurrency control

### 2.1. Một deployment đang chạy trên mỗi môi trường được theo dõi

Theo Atlassian, Bitbucket Deployments kiểm tra environment trước khi bắt đầu một bước có khai báo deployment:

1. Pipeline A đến step/stage có `deployment: staging`.
2. Nếu environment staging chưa có deployment in progress, A được bắt đầu.
3. Pipeline B cũng đến `deployment: staging` trong lúc A còn deploy.
4. B bị **Paused/Halted**; bước deploy của B không chạy chồng lên A.
5. A hoàn tất và môi trường không còn deployment in progress.
6. Người có quyền có thể **Resume B tại bước bị tạm dừng** hoặc **Rerun toàn bộ pipeline**, sau khi kiểm tra lại phiên bản và chính sách.

Bitbucket không có nghĩa vụ tự chọn “deployment tiếp theo nên là B” theo số commit hoặc thứ tự release. Đừng nhầm khóa với một release queue quyết định nghiệp vụ.

### 2.2. Sơ đồ luồng

~~~mermaid
flowchart TD
    A["Pipeline A tới deployment staging"] --> B{"Staging đã có deployment chạy?"}
    B -->|"Chưa"| C["A bắt đầu và giữ environment lock"]
    C --> D["Deploy + verify"]
    D --> E["A kết thúc / lock được giải phóng"]
    F["Pipeline B cũng tới staging"] --> G{"A còn đang deploy?"}
    G -->|"Có"| H["B Paused/Halted"]
    H --> I["Người vận hành xem commit,<br/>artifact, permissions và history"]
    E --> I
    I --> J{"B còn là release hợp lệ?"}
    J -->|"Có"| K["Resume B hoặc rerun hợp lệ"]
    J -->|"Không"| L["Không đưa phiên bản cũ lên;<br/>xử lý theo release plan"]
~~~

~~~text
Thời gian ───────────────────────────────────────────────────▶

Pipeline A  Build ✓   Deploy staging [==========]  Successful
Pipeline B  Build ✓   Paused ----------- chờ operator ------> Resume?

Environment staging
             Chỉ một tracked deployment in progress.
~~~

### 2.3. Thuộc tính `deployment` là tín hiệu quan trọng

Để Bitbucket có thể theo dõi deployment theo environment, step hoặc stage cần khai báo:

~~~yaml
- step:
    name: Simulate deployment
    deployment: staging
    script:
      - echo "Only a sandbox demonstration"
~~~

Chỉ chạy `sh deploy.sh` mà **không có metadata `deployment:`** không tự làm cho script đó trở thành một tracked Bitbucket Deployment. Khi thiếu khai báo, không nên kỳ vọng chức năng khóa/histories của Deployments tự nhận diện môi trường mà script đang sửa.

Tài liệu cũng mô tả khóa `environment:` dành cho môi trường/biến môi trường theo các khả năng mới. **Đừng tự coi `environment:` và `deployment:` là hai cú pháp thay thế nhau cho deployment tracking và concurrency control**; trong bài này ta dùng rõ `deployment:`.

### 2.4. Paused không có nghĩa build đã fail

Một pipeline có thể Paused do:

- Environment đang có deployment khác.
- Đang chờ manual step/stage.
- Deployment permissions yêu cầu người được phép chấp thuận.
- Hệ thống đang chờ một điều kiện vận hành.

**Paused không phải Successful** và cũng không chứng minh deploy đã bắt đầu. Cần mở step detail, đọc thông báo cụ thể và kiểm tra environment history.

## 3. Chuẩn bị environment trong repository

### 3.1. Điều kiện đầu vào

Thực hành trên một repository `team-platform/deployment-lab`:

- Pipelines đã bật.
- Có file `README.md` không rỗng.
- Có quyền Write để commit và chạy custom pipeline.
- Người quản trị có quyền thêm một environment thử nghiệm.
- Workspace có build minutes đủ cho hai runs giả lập.
- Các bước thực hành **không** có token, cluster endpoint, deployment credential hoặc dữ liệu thật.
- Không sử dụng environment hoặc runner production.

Nếu không có quyền admin, chỉ cần đọc quy trình và làm bài mô phỏng trên giấy. Không xin mở rộng quyền chỉ để hoàn thành bài.

### 3.2. Tạo environment dành riêng cho sandbox

1. Mở repository trong Bitbucket Cloud.
2. Chọn **More actions (…) → Settings**, sau đó tìm **Pipelines → Deployments**.
3. Xác nhận các environment hiện có. Bitbucket thường tạo ba environment mặc định thuộc loại **Test**, **Staging** và **Production** khi bật Pipelines.
4. Tạo một environment mới tên **`sandbox-lock`** thuộc loại **Test**.
5. Không gắn credential, secret hoặc endpoint môi trường thật vào `sandbox-lock`.
6. Ghi lại chính xác **tên environment**; file YAML phải dùng đúng giá trị này.
7. Xác nhận quyền và thứ tự nhóm môi trường nếu pipeline dùng nhiều loại.

**Environment type** được dùng để tổ chức và hiển thị. Nếu cùng pipeline có deployment thuộc nhiều loại, Atlassian yêu cầu thứ tự nhóm theo **Test → Staging → Production**. Không tự suy ra môi trường loại Production đã an toàn chỉ vì nó được đặt dưới nhóm Production.

### 3.3. Ghi metadata an toàn

| Trường | Ví dụ |
| --- | --- |
| Workspace/repo | `team-platform/deployment-lab` |
| Environment | `sandbox-lock` |
| Environment type | Test |
| YAML branch | `feature/concurrent-deploy-lab` |
| Pipeline type | Custom |
| Pipeline run | Build number và URL trong Pipelines |
| Commit | Full Git SHA |
| Operator | Người kích hoạt Run/Resume |
| Outcome | Successful, Failed, Paused, Stopped |

Không đưa API token, mật khẩu hoặc nội dung deployment secured variables vào bảng ghi nhận.

## 4. Bài YAML đầu tiên: mô phỏng hai pipeline cạnh tranh

### 4.1. Cấu hình an toàn

Tạo `bitbucket-pipelines.yml` tại **root repository sandbox**:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    simulate-lock:
      - step:
          name: Preflight
          script:
            - test -s README.md
            - echo "Sandbox input is valid"

      - step:
          name: Simulated deployment
          deployment: sandbox-lock
          script:
            - echo "Deployment simulation for $BITBUCKET_COMMIT"
            - echo "No real cloud or database action"
            - sleep 75
            - echo "Simulation complete"
~~~

Giải thích:

- `custom.simulate-lock` chỉ tạo run khi được gọi thủ công/theo lịch hoặc trigger nâng cao được cấu hình; không tự chạy do push thông thường.
- `Preflight` kiểm tra tài liệu sandbox trước khi tới deployment.
- `deployment: sandbox-lock` là điểm liên hệ với Bitbucket Deployments.
- `sleep 75` mô phỏng công việc đang diễn ra để người học kịp khởi động run thứ hai.
- Không có command triển khai thật; tuy nhiên Bitbucket vẫn **ghi lịch sử deployment giả lập** do có metadata deployment.
- Thời gian `sleep` sử dụng build minutes, nên chỉ thử số lần cần thiết trên sandbox.

### 4.2. Thực hiện hai run

1. Commit file YAML trên branch thực hành.
2. Mở repository → **Pipelines → Run pipeline**.
3. Chọn branch thực hành và custom pipeline `simulate-lock`.
4. Bấm Run để tạo **Pipeline A**.
5. Mở run A, xác nhận bước `Simulated deployment` đã bắt đầu.
6. Trong lúc A còn `sleep`, chạy **simulate-lock** lần nữa để tạo **Pipeline B**.
7. Mở run B, quan sát step `Preflight` và bước deployment.
8. Xác nhận bước deployment B bị **Paused/Halted** do `sandbox-lock` đang có deployment in progress.
9. Khi A hoàn tất, kiểm tra history và trạng thái environment.
10. Sau khi chắc chắn B còn là bản thử nghiệm hợp lệ, dùng **Resume** ở bước B hoặc phương án **Rerun** phù hợp.
11. Ghi lại URL, commit hash, build number và status của cả hai runs.

**Quan trọng:** Nếu B bị Paused vì permission/manual step chứ không phải concurrency, không được ghi nhận đó là kết quả thử lock. Đọc thông báo trên UI.

### 4.3. Kết quả mong đợi

| Thời điểm | Pipeline A | Pipeline B |
| --- | --- | --- |
| A đã vào deployment | In progress | Chưa tạo |
| B đến deployment | In progress | Paused/Halted |
| A hoàn tất | Successful | Chờ kiểm tra/Resume |
| B được Resume hợp lệ | Successful | In progress |
| B hoàn tất | Successful | Successful |

Trong suốt thực hành, **không có hai tracked deployments cùng chạy trên `sandbox-lock` tại một thời điểm**.

### 4.4. Điều kiện để tái hiện đúng

Cần lưu ý:

- A phải thật sự bước vào deployment khi B tới.
- Nếu workspace hết quota hoặc không còn capacity, B có thể chờ **runner/queue** chứ chưa chạm lock.
- Nếu A đã kết thúc trước khi B tới, không có xung đột để quan sát.
- Nếu YAML đặt sai environment, B có thể không dùng cùng khóa.
- Nếu env permissions của sandbox đang hạn chế, B có thể Paused vì **quyền**.

Không chỉnh sửa repository production để “giữ A chạy lâu”. Có thể tăng `sleep` vừa đủ trên sandbox hoặc dùng bài tập mô phỏng dòng thời gian.

## 5. Giữ khóa trong một step hay toàn deployment stage?

### 5.1. Bước deploy đơn

Khi pipeline có một thao tác cập nhật ngắn, `deployment:` ở step có thể phù hợp:

~~~yaml
pipelines:
  custom:
    one-step-rollout:
      - step:
          name: One short sandbox deploy
          deployment: sandbox-lock
          script:
            - echo "Simulate one deployment action"
            - sleep 20
~~~

Khóa deployment thuộc phạm vi hoạt động được theo dõi. Nếu có công việc xác minh quan trọng **sau** step này nhưng nằm bên ngoài deployment, không nên mặc định lock vẫn bảo vệ toàn bộ thời gian xác minh.

### 5.2. Vấn đề khi tách deploy và smoke test

Ví dụ:

~~~yaml
pipelines:
  custom:
    separated-check:
      - step:
          name: Update sandbox
          deployment: sandbox-lock
          script:
            - echo "Update"

      - step:
          name: Long smoke test outside deployment
          script:
            - sleep 60
            - test -s README.md
~~~

Trong thời gian step smoke test thứ hai chạy, một pipeline khác có thể tới môi trường sau khi deployment step trước đã hoàn tất. Nếu smoke test đòi hỏi phiên bản môi trường không đổi, thiết kế tách rời này chưa phù hợp.

### 5.3. Deployment stage giữ khóa qua nhiều steps

Dùng `stage` với `deployment:` để nhóm các phần phải thực thi độc quyền:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    rollout-and-check:
      - step:
          name: Prepare input
          script:
            - test -s README.md

      - stage:
          name: Protected sandbox rollout
          deployment: sandbox-lock
          steps:
            - step:
                name: Simulate rollout
                script:
                  - echo "Applying sandbox change"

            - step:
                name: Simulate verification
                script:
                  - sleep 30
                  - test -s README.md
                  - echo "Sandbox verification passed"
~~~

Theo **Stage options**, deployment stage **giữ environment lock qua các bước thuộc stage**; đồng thời có thể chia sẻ deployment variables. Đây là cấu trúc tốt khi triển khai và smoke test cần nhìn cùng một trạng thái môi trường.

### 5.4. Giới hạn stage

- Không chứa `parallel` steps bên trong stage.
- Không chứa **manual step** riêng bên trong; nếu cần duyệt cả nhóm, đặt `trigger: manual` ở **stage**.
- Không chứa condition riêng ở từng step; đặt condition tại stage.
- Các thuộc tính đã định nghĩa trên stage không nên bị step con override.
- Rerun một phần deployment stage còn phụ thuộc **artifacts chưa hết hạn** và có thể bị giới hạn nếu đã có deployment mới hơn trên cùng environment.

Vì thế, không nên tự chia deployment thành nhiều steps độc lập chỉ để dễ xem log nếu chúng cùng cần khóa đến khi kiểm tra hoàn tất.

## 6. `concurrency-group` là cơ chế khác

### 6.1. Giới hạn thực thi đồng thời của các steps cùng nhóm

Bitbucket Pipelines hỗ trợ `concurrency-group` trên **step**. Các steps mang cùng tên nhóm được thực thi tuần tự; tài liệu mô tả bước chờ theo **FIFO** dựa trên thứ tự đến.

Ví dụ bước sử dụng một dữ liệu test chung:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Serialize shared fixture access
        concurrency-group: shared-sandbox-fixture
        script:
          - echo "Use a shared sandbox resource"
          - sleep 20
          - test -s README.md
~~~

Nếu nhiều pipeline cùng đến step này, chúng chờ trong nhóm `shared-sandbox-fixture` thay vì đồng thời sử dụng tài nguyên.

### 6.2. Khác biệt giữa hai cơ chế

| Tiêu chí | Deployment concurrency | `concurrency-group` |
| --- | --- | --- |
| Đơn vị điều phối | Deployment environment | Nhóm steps có cùng tên |
| Khai báo | `deployment: sandbox-lock` | `concurrency-group: shared-sandbox-fixture` |
| Cấp YAML | Step hoặc stage | Step |
| Khi bận | Deployment tiếp theo bị Paused/Halted | Step cùng nhóm chờ FIFO |
| Deployments history | Có tracked deployment | Không tự xuất hiện nếu thiếu `deployment:` |
| Mục đích | Tránh 2 lần triển khai vào cùng environment | Tránh steps cùng truy cập tài nguyên chung |
| Chọn phiên bản release? | Không | Không |
| Thay quyền deploy? | Không | Không |

**Không nhầm:** Deployment concurrency không được tài liệu hóa như một hàng đợi FIFO tự chạy mọi deployment cũ. Với deployment bị Paused, người vận hành cần kiểm tra và quyết định Resume/Rerun theo giao diện.

### 6.3. Có nên dùng cả hai?

Có thể, nếu một bước khác ngoài deployment cũng cần độc quyền tài nguyên. Tuy nhiên:

1. Trước tiên xác định phạm vi lock của deployment stage.
2. Không tạo khóa bổ sung nếu không có tài nguyên dùng chung riêng.
3. Đặt tên group nhất quán, nêu rõ owner.
4. Tránh các bước nắm nhiều khóa theo thứ tự khác nhau làm chờ phức tạp.
5. Không giả định concurrency-group là **distributed lock** bảo vệ mọi hệ thống ngoài Bitbucket.

Trong đa số quy trình một repository deploy một environment, `deployment:` ở stage có thể là cơ chế chính, `concurrency-group` chỉ bổ sung khi có nhu cầu thật.

## 7. Manual stage và deployment permissions

### 7.1. Bước thủ công là quyết định của con người, không phải khóa

Một pipeline có thể yêu cầu người được phép xác nhận trước khi đưa artifact vào staging:

~~~yaml
image: alpine:3.22

pipelines:
  branches:
    main:
      - step:
          name: Validate release input
          script:
            - test -s README.md

      - stage:
          name: Approve sandbox rollout
          trigger: manual
          deployment: staging
          steps:
            - step:
                name: Simulation
                script:
                  - echo "Authorized staging simulation"
            - step:
                name: Verify
                script:
                  - test -s README.md
~~~

Trong ví dụ này, **manual stage** chờ thao tác; khi nó được chạy, deployment stage vẫn chịu concurrency control của `staging`. Người có quyền bấm Run **không thể biến hai deployment chồng lấn thành hợp lệ**.

Manual step/stage không được là phần tử đầu pipeline. Nếu muốn cả pipeline chỉ chạy khi yêu cầu, dùng `pipelines.custom`.

### 7.2. Deployment permissions kiểm soát ai được phép deploy

Với **Bitbucket Cloud Premium**, repository admin có thể giới hạn quyền deploy theo user/group, nhánh và chính sách tương ứng:

1. Mở repository → **Settings → Pipelines → Deployments**.
2. Chọn environment.
3. Xem **Deployment permissions** và branch restrictions liên quan.
4. Chỉ cấp quyền cho nhóm release phù hợp.
5. Kiểm tra người kích hoạt vẫn cần **Write access** để chạy pipeline; người chỉ Read được liệt kê trong deployment permissions không tự có quyền Run.
6. Xác minh cả scheduled và automated pipelines có thể bị Paused/Halted bởi deployment permissions, theo tài liệu Atlassian.

**Deployment permissions trả lời “ai được deploy”, còn concurrency trả lời “khi nào có thể deploy mà không trùng môi trường”.** Không sử dụng một cơ chế để thay cơ chế còn lại.

### 7.3. Khi nào trạng thái Paused xuất hiện?

| Nguyên nhân | Dấu hiệu | Quy trình phù hợp |
| --- | --- | --- |
| Deployment khác đang chạy | Thông báo environment đang được dùng | Xem history, đánh giá release rồi Resume/Rerun |
| Manual stage chờ Run | Có stage `trigger: manual` | Người được cấp quyền xác nhận rồi khởi động |
| Quyền triển khai chưa đạt | Người/nhánh không được phép hoặc cần approver | Kiểm tra deployment permissions |
| Runner/step chưa thể thực thi | Queue/capacity hoặc resource khác | Đọc logs/runner status, không suy ra là lock |
| Lock có thể bị kẹt | UI báo bận dù không thấy run | Thu thập evidence và nhờ Atlassian Support |

Đọc message của **đúng step** trên Pipeline result view. Không gộp mọi trường hợp Paused thành lỗi concurrency.

## 8. Vì sao phải kiểm tra phiên bản trước khi Resume?

### 8.1. Khóa chỉ ngăn chồng thời gian, không ngăn deploy ngược

~~~text
09:00  Pipeline A, commit A, version 3.0.0 bắt đầu deploy
09:01  Pipeline B, commit B, version 3.0.1 bị Paused
09:05  A hoàn tất
09:08  Pipeline C triển khai version 3.0.2 thành công
09:10  B vẫn Paused; người vận hành nhìn thấy nút Resume
~~~

Nếu bấm Resume B mà không kiểm tra, có thể đưa môi trường **từ 3.0.2 về 3.0.1** ngoài ý muốn. Đã hết xung đột về thời gian **không đồng nghĩa** B còn là phiên bản cần đưa lên.

### 8.2. Checklist trước khi tiếp tục run cũ

- Đang xem đúng workspace, repo và environment?
- Run bị Paused thuộc commit hash nào?
- Artifact được build từ commit nào, digest/tag có bất biến không?
- Environment hiện đang chạy phiên bản nào?
- Có deployment mới hơn kể từ khi run bị Paused không?
- Release này đã được reviewer và operator phê duyệt chưa?
- Có schema migration hoặc data changes khiến deploy ngược không an toàn?
- Artifacts, deployment variables và quyền người vận hành còn hợp lệ không?
- Có system bên ngoài Bitbucket đang deploy cùng tài nguyên không?
- Nếu phiên bản cũ không còn cần thiết, có thể **không Resume** và ghi rõ quyết định?

### 8.3. Phân biệt Resume, Rerun, Redeploy và Rollback

| Thao tác | Ý nghĩa | Rủi ro cần xem |
| --- | --- | --- |
| **Resume** | Tiếp tục bước của pipeline bị Paused/Halted | Bản chờ có thể đã cũ |
| **Rerun whole pipeline** | Chạy lại pipeline từ đầu | Rebuild khác artifact, lặp migration/deploy |
| **Redeploy** | Thực hiện lại deployment đã hoàn tất theo chức năng Bitbucket | Artifacts hết hạn, quyền thay đổi, bản cũ |
| **Rollback** | Khôi phục trạng thái/release được chọn | Dữ liệu, schema, compatibility và kế hoạch phục hồi |

Không xem **Redeploy** là nút rollback hoàn chỉnh cho mọi dịch vụ. Database migration, feature flags và state bên ngoài cần phương án riêng.

### 8.4. Artifacts ảnh hưởng khả năng tiếp tục

Atlassian nêu Redeploy/rerun deployment stage có các điều kiện như:

- Artifacts liên quan **chưa hết hạn**.
- Quyền triển khai cho phép thao tác.
- Việc tiếp tục stage chưa hoàn tất có thể **bị chặn khi đã có deployment mới hơn** vào environment.
- Người vận hành cần xác nhận release đúng và không có deployment đang chạy.

Với pipeline xây dựng ứng dụng, ưu tiên **build một lần và promote cùng artifact đã kiểm tra** qua môi trường khác nhau. Nếu Rerun whole pipeline tái tải dependency từ tag mutable, bản build có thể không giống artifact gốc đã duyệt.

## 9. Môi trường dùng chung giữa nhiều repository hoặc CD tools

### 9.1. Một cluster có thể có nhiều đường deploy

~~~text
Repository A / deployment production ──────┐
Repository B / deployment production ──────┼──▶ Kubernetes / database chung
Jenkins / Argo CD / thao tác thủ công ─────┘
~~~

Các repository có thể có environment cùng tên nhưng **không được tự suy ra** một global lock chung cho toàn cluster. Một công cụ CD bên ngoài Bitbucket cũng có thể không tham gia khóa deployment do Bitbucket quản lý.

Nếu tổ chức có nhiều đường cập nhật một môi trường, cần quy định **nguồn điều phối thống nhất** hoặc dùng lock/queue ở tầng deployment orchestrator.

### 9.2. Biện pháp bổ sung khi phạm vi lock chưa đủ

- GitOps với một controller áp dụng trạng thái mong muốn.
- Release queue chung cho cluster hoặc service.
- Distributed lock có lease, timeout và cơ chế xử lý stale lock.
- IAM chặn những đường deploy không được phê duyệt.
- Version check/fencing token tránh actor cũ ghi đè actor mới.
- Artifact promotion và signed/reproducible releases.
- Quy tắc branch/PR và change approval rõ ràng.

Không xóa `deployment:` khỏi YAML để “né” khóa đang bận rồi cho script khác đẩy production. Làm vậy mất audit trail và có thể tạo race condition nguy hiểm.

### 9.3. Runner capacity không phải environment lock

Self-hosted runners có nhãn `runs-on` và số lượng job thực thi giới hạn, nhưng:

- Hai runner khác nhau vẫn có thể cùng deploy một database.
- Một runner rảnh không có nghĩa environment rảnh.
- Một step không khai báo `deployment:` vẫn có thể gọi script triển khai.
- Label `production` không phải một permission/approval boundary.

Tách biệt capacity, deployment locking và quyền truy cập.

## 10. Theo dõi qua Deployments dashboard

### 10.1. Kiểm tra lịch sử

1. Mở **Repository → Deployments**.
2. Chọn environment, ví dụ `staging`.
3. Quan sát deployment đang chạy, previous deployment và history.
4. Chọn deployment để xem **deployment summary**, pipeline number, logs và commit.
5. Kiểm tra người kích hoạt manual step nếu có.
6. So sánh commit list/diff khi UI cung cấp.
7. Xem lại hệ thống đích: health/version endpoint, error rate và telemetry.

Deployment summary theo tài liệu có thể cung cấp:

| Thông tin | Công dụng |
| --- | --- |
| Environment | Xác định nơi đang được thay đổi |
| Previous deployment | Biết trạng thái phát hành trước đó |
| Status | In progress / Successful / Failed ... |
| Initiator | Ai đã kích hoạt deployment thủ công |
| Timestamp | Đối chiếu sự kiện khác |
| Commits & diff | Kiểm tra thay đổi được chuyển lên môi trường |
| Pipeline number/link | Mở đúng run và logs |
| Jira issue links | Đối chiếu với yêu cầu công việc |

Một pipeline `Successful` **không tự chứng minh** ứng dụng trên cluster đang ở version đúng nếu script bỏ qua lỗi hoặc health checks không đầy đủ.

### 10.2. Mẫu biên bản phát hành

~~~text
Repository: team-platform/orders-api
Environment: staging
Run: #402 (URL nội bộ)
Commit SHA: d4e5f6... (ghi hash thật)
Artifact digest: sha256:... (ghi giá trị được phép)
Status: Paused, another deployment was in progress
Blocking run: #401
Current deployed version: 3.0.0
Decision: Do not resume until version/approval verified
Operator: release team member
Smoke test evidence: dashboard/run link
~~~

Không ghi giá trị API token, cloud credential hoặc biến Secured vào biên bản.

## 11. Xử lý environment lock bị kẹt

### 11.1. Triệu chứng

Atlassian có tài liệu hỗ trợ về lỗi kiểu:

~~~text
Another pipeline is currently deploying to the '<environment>'
environment.
~~~

Đôi khi UI báo môi trường đang deploy nhưng **không thấy deployment đang chạy**. Về kỹ thuật, deployment cần nhận một environment lock trước khi thực hiện; thông thường lock được giải phóng khi step hoàn tất. Trong một số sự cố hệ thống, lock có thể không được giải phóng như mong đợi.

### 11.2. Runbook an toàn

1. Ghi nguyên message, environment, repository, run ID và thời điểm.
2. Mở **Deployments dashboard**, tìm deployment đang In progress.
3. Kiểm tra **Pipelines history** và những run Pending/Paused/Halted/Stopped.
4. Xác minh lý do permission hoặc manual stage, tránh nhầm với lock.
5. Kiểm tra hệ thống đích xem có quá trình deploy thật đang chạy không.
6. Nếu có deployment hợp lệ, phối hợp owner; không ép dừng/xóa khi chưa có kế hoạch.
7. Nếu không tìm thấy run và nghi stale lock, thu thập link/log rồi liên hệ **Atlassian Support** theo tài liệu.
8. Sau khi được xử lý, xác nhận lại artifact, commit, permissions và phiên bản đang chạy trước Resume.
9. Ghi postmortem nếu sự cố ảnh hưởng phát hành.

Tài liệu Atlassian nêu trường hợp stale lock có thể tự được giải phóng bằng automation sau khoảng **4 giờ**, nhưng không nên xem đó là SLA cố định hoặc lý do để bỏ qua điều tra incident. Với deployment quan trọng, dùng quy trình hỗ trợ chính thức.

### 11.3. Những hành động không nên làm

- Không xóa environment production chỉ để tạo lock mới.
- Không đổi tên environment trong YAML nhằm vượt lock.
- Không bỏ `deployment:` để script deploy chạy song song.
- Không tắt deployment permissions/branch restrictions/merge checks.
- Không tạo một deployment từ laptop cá nhân để “cứu” pipeline khi chưa được duyệt.
- Không chạy lại migration hoặc thao tác ghi không idempotent mà không đánh giá side effects.

## 12. Bảo mật và tổ chức quyền phát hành

### 12.1. Mỗi cơ chế trả lời một câu hỏi

| Câu hỏi | Biện pháp |
| --- | --- |
| Ai được sửa source/YAML? | Repository permissions, branch restrictions, PR review |
| Build/scan đã pass chưa? | Pipelines CI, status, merge checks |
| Ai được quyền phát hành? | Deployment permissions, approvals, Write access |
| Có deployment khác đang chạy vào environment? | Deployment concurrency control |
| Nhiều bước kiểm thử chia tài nguyên chung? | `concurrency-group` khi phù hợp |
| Ngoài Bitbucket có người khác deploy không? | IAM/orchestrator/external lock |
| Kết quả deploy có đúng không? | Health checks, version endpoint, telemetry |
| Lỗi có rollback được không? | Runbook, artifacts, compatibility, backup |

Một thiết kế tốt không mong một nút duy nhất bảo vệ mọi tầng.

### 12.2. Credential và biến môi trường

- Dùng **deployment variables** theo environment thay vì để chung token production cho mọi job.
- Đánh dấu Secured, giới hạn quyền admin và kiểm soát những branch có thể deploy.
- Ưu tiên OIDC/short-lived credentials khi hệ thống đích hỗ trợ.
- Không in secret bằng `env`, `printenv` hoặc `set -x`.
- Không cho source PR chưa review quyền truy cập production.
- Đảm bảo runner self-hosted chỉ có network/host permission cần thiết.
- Không dùng webhook mở không xác thực để tạo đường triển khai vượt policy.

### 12.3. Thứ tự phát hành

Concurrency lock không thay release order. Một nhóm nên chọn quy tắc:

1. Build artifact có version/hash bất biến.
2. Review và merge theo branch policy.
3. Promote artifact đã kiểm tra, không rebuild tùy tiện.
4. Check environment hiện đang chạy version nào.
5. Chỉ phát hành bản có approval và thứ tự hợp lệ.
6. Sau deploy, xác minh health và audit history.
7. Run cũ bị Paused phải được triage, không để ai bấm Resume tùy tiện.

## 13. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Hai shell scripts deploy chạy cùng lúc | Không khai báo `deployment:` | Gắn vào step/stage đúng environment |
| Pipeline B Paused | Pipeline A đang deploy environment đó | Xem history; đợi A xong rồi kiểm tra B |
| B vẫn Paused sau A | Cần Resume theo UI/chính sách | Kiểm tra version/permission trước thao tác |
| Paused nhưng không thấy deployment | Manual stage hoặc deployment permissions | Đọc message cụ thể trên run |
| Deploy và smoke test bị xen với release khác | Smoke test ngoài phạm vi deployment step | Dùng deployment stage giữ lock qua nhiều bước |
| Cùng cluster có hai repo ghi song song | Lock Bitbucket không bảo đảm phối hợp mọi repo/công cụ | Dùng orchestrator/global coordination |
| Step chờ do `concurrency-group` | Step khác cùng group đang chạy | Xem group name và FIFO order |
| Job chờ dù env rảnh | Runner/queue/quota thiếu capacity | Kiểm tra runners và usage |
| PR xanh nhưng deploy bị chặn | Build success không thay approval/lock | Xem deployment permissions và environment |
| Không có deployment history | YAML không dùng tracked `deployment:` | Sửa metadata và xác minh revision |
| Không thể tiếp tục stage cũ | Artifact expired hoặc đã có deploy mới hơn | Triage run, cân nhắc deploy release đúng |
| Redeploy bản cũ sau phiên bản mới | Bỏ qua version check | Dừng, đánh giá compatibility và approval |
| Lock báo bận dù không có run | Có thể stale lock | Thu thập evidence, liên hệ Support |
| YAML sai tên environment | Tên không khớp cấu hình | So Deployment settings và YAML |
| YAML sai thứ tự các loại deployment | Staging/Production trước Test | Sắp theo Test → Staging → Production |
| Secret xuất hiện trong log | Logging hoặc shell tracing không an toàn | Thu hồi/rotate và incident review |
| Deployment Successful nhưng app lỗi | Script không kiểm tra exit/health | Bổ sung smoke test, telemetry và rollback |

## 14. Bài thực hành A — Xác minh hai deployment không chồng lấn

### Chuẩn bị

Sử dụng **chỉ sandbox**: repository có README, environment Test tên `sandbox-lock`, Pipelines enabled, quyền Write và build minutes đủ cho hai runs.

### Các bước

1. Tạo branch `feature/deploy-lock-lab`.
2. Commit YAML `simulate-lock` ở mục 4.
3. Tạo run A, ghi build number và commit hash.
4. Đợi deployment step của A bắt đầu.
5. Tạo run B từ cùng YAML và branch.
6. Xác minh B bị Paused/Halted do environment đã có deployment.
7. Sau A hoàn tất, xem environment history.
8. Kiểm tra B vẫn hợp lệ rồi Resume trên sandbox nếu có quyền.
9. Ghi trạng thái và thời gian hoàn tất của B.
10. Không chạy thêm lệnh deploy cloud hoặc thay đổi môi trường thật.

### Bảng kết quả

| Trường | Run A | Run B |
| --- | --- | --- |
| Build number | Điền thực tế | Điền thực tế |
| Commit hash | Điền thực tế | Điền thực tế |
| Environment | `sandbox-lock` | `sandbox-lock` |
| Khi A deploy | In progress | Paused |
| Khi A kết thúc | Successful | Chưa tự coi là được phép deploy |
| Sau Resume B hợp lệ | Không chạy | In progress → Successful |

**Tiêu chí đạt:** Hiểu cơ chế một deployment in progress, xác định được đúng nguyên nhân Paused và chứng minh đã kiểm tra artifact/commit trước Resume.

## 15. Bài thực hành B — Step so với stage

1. Chạy YAML `one-step-rollout`, quan sát việc bước kết thúc trước những bước ngoài deployment.
2. Chạy YAML `rollout-and-check`, ghi nhận cả rollout và smoke test nằm trong stage.
3. Tạo run khác cùng environment khi stage đầu đang chạy.
4. Giải thích vì sao stage giữ lock suốt nhiều steps quan trọng.
5. So sánh với một step có `concurrency-group`: bước sau chờ FIFO nhưng không tự tạo deployment history nếu thiếu `deployment:`.
6. Kết thúc mọi run sandbox theo quy trình.

**Câu hỏi:** Một health check cần nhìn trạng thái môi trường không đổi nên đặt bên trong hay bên ngoài deployment stage? Nếu kiểm tra chỉ đọc và kéo dài hàng giờ, lợi ích/rủi ro của việc giữ lock quá lâu là gì?

## 16. Bài thực hành C — Release cũ bị Paused (diễn tập trên giấy)

~~~text
Repo: team-platform/orders-api
Environment: staging

10:00  Pipeline #401 / commit A / version 3.0.0 đang triển khai
10:02  Pipeline #402 / commit B / version 3.0.1 bị Paused
10:05  Pipeline #401 hoàn tất
10:08  Pipeline #403 / commit C / version 3.0.2 đã deploy thành công
10:15  Pipeline #402 vẫn còn Paused
~~~

Trả lời theo thứ tự:

1. Môi trường thực tế đang chạy version nào?
2. Version 3.0.1 có còn nằm trong release plan không?
3. Nếu bấm Resume #402, điều gì có thể xảy ra?
4. Commit B có đã qua review, merge checks và được phê duyệt rollback không?
5. Có migration/compatibility khiến rollback về B không an toàn không?
6. Nếu quyết định không deploy B, cần ghi nhận và xử lý run cũ ra sao?
7. Nếu thật sự cần rollback, ai phê duyệt, artifacts nào và monitoring nào bắt buộc?

**Kết luận:** Một run bị Paused không tự có quyền được triển khai chỉ vì lock đã hết bận.

## 17. Câu hỏi tự kiểm tra

1. Race condition khi hai pipeline cùng deploy vào một environment là gì?
2. Khóa YAML nào khai báo tracked deployment trên step/stage?
3. Bitbucket làm gì khi B đến staging mà A vẫn đang triển khai?
4. B có chắc tự chạy ngay sau A không? Vì sao?
5. Trạng thái Paused còn có thể đến từ những nguyên nhân nào?
6. Deployment stage khác step ở thời gian giữ lock như thế nào?
7. Vì sao không nên đặt smoke test phụ thuộc trạng thái ổn định ở ngoài deployment stage?
8. `concurrency-group` được khai báo ở cấp nào, chờ theo quy tắc nào?
9. Vì sao concurrency-group không tự tạo deployment history?
10. Deployment permissions kiểm soát vấn đề gì?
11. Runner capacity có bảo đảm độc quyền environment không?
12. Hai repo có environment cùng tên có chắc chung khóa cluster không?
13. Khi B Paused và C đã deploy mới hơn, vì sao cần dừng trước khi Resume B?
14. Resume khác rerun whole pipeline thế nào?
15. Redeploy có tự là rollback database hoàn chỉnh không?
16. Vì sao ghi artifact digest quan trọng hơn chỉ ghi tên branch?
17. Có thể có trạng thái Successful trong Bitbucket nhưng ứng dụng vẫn chạy sai không?
18. Khi environment báo khóa đang bận nhưng không thấy run, cần làm gì?
19. Vì sao không xóa environment hoặc bỏ `deployment:` để vượt lock?
20. Khi nào cần distributed lock hoặc orchestrator bên ngoài Bitbucket?

### Gợi ý đáp án cốt lõi

- **Câu 2:** `deployment: TEN_ENVIRONMENT`.
- **Câu 3:** B bị Paused/Halted khi environment có deployment in progress.
- **Câu 4:** Không mặc định; cần kiểm tra và Resume/Rerun theo quy trình.
- **Câu 6:** Deployment stage giữ lock qua nhiều steps trong stage.
- **Câu 8:** Cấp step, các steps cùng nhóm chờ FIFO.
- **Câu 10:** Quyền người/nhánh được deploy, khác kiểm soát đồng thời.
- **Câu 12:** Không; tránh giả định một khóa toàn cục giữa mọi repository/công cụ.
- **Câu 13:** B có thể triển khai phiên bản cũ lên trên C.
- **Câu 15:** Không; dữ liệu, migration và quy trình khôi phục phải được đánh giá.
- **Câu 18:** Kiểm tra history và permissions; nếu nghi stale lock, liên hệ Atlassian Support.

## 18. Checklist trước khi triển khai thực tế

- [ ] Xác nhận đúng workspace/repository và environment.
- [ ] YAML khai báo `deployment:` cho những phần cần Bitbucket tracking.
- [ ] Các bước cần độc quyền cùng nằm trong deployment stage nếu thích hợp.
- [ ] Không nhầm `concurrency-group`, runner capacity hoặc manual step với deployment lock.
- [ ] Đã kiểm tra không có deployment đang chạy trong environment đích.
- [ ] Đã xem những pipeline Paused còn tồn tại và phiên bản của chúng.
- [ ] Đã kiểm tra PR review, approvals, merge checks và branch restrictions.
- [ ] Chỉ người/nhánh được phép mới có quyền deploy theo deployment permissions.
- [ ] Artifact có commit SHA/digest rõ và còn hiệu lực.
- [ ] Không có công cụ CD khác đang ghi vào cùng tài nguyên mà lock Bitbucket không biết.
- [ ] Có smoke test, health/version checks và telemetry sau deploy.
- [ ] Có runbook khi pipeline bị Paused, stage lỗi hoặc environment lock kẹt.
- [ ] Không dùng bypass bằng cách xóa environment hay bỏ `deployment:`.
- [ ] Rerun/Redeploy/Rollback có đánh giá tác động và tính idempotent.
- [ ] Không đưa secret vào YAML, logs, PR hoặc ticket.
- [ ] Đã thực hành trên sandbox; không chạy các ví dụ mô phỏng trên production.

## Tài liệu tham khảo chính thức

- [Atlassian — Deployment concurrency control](https://support.atlassian.com/bitbucket-cloud/docs/deployment-concurrency-control/): một deployment in progress trên environment; pipeline đến sau bị Paused và có thể Resume/Rerun.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): tạo môi trường, YAML `deployment:`, dashboard, history và redeploy.
- [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): deployment stage giữ environment lock qua nhiều steps và các giới hạn.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `deployment`, `concurrency-group` và các cấu hình step.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): quyền người dùng/nhóm/branch và tác động tới pipeline tự động.
- [Atlassian — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): đọc trạng thái Paused, logs và thao tác rerun.
- [Atlassian — Bitbucket deployment guidelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/): artifact promotion và thực hành triển khai có kiểm soát.
- [Atlassian — Pipeline reports environment is busy with no running deployment](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pipeline-error-pipeline-is-currently-deploying-to-the-environment-name-environment-but-there-is-no-running-pipeline/): chẩn đoán lock không được giải phóng và hướng hỗ trợ.
- [Atlassian — Limitations of Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/): hạn mức build minutes/concurrency capacity.
- [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/): chạy đồng thời các steps độc lập với deployment locking.

> **Ghi nhớ:** **Một tracked deployment đang chạy trên mỗi environment** giúp giảm xung đột phát hành; nhưng **Paused không phải Approval**, **Resume không phải chọn release**, và **Bitbucket lock không thay thế coordination bên ngoài**. Trước mỗi lần triển khai, phải xác nhận đúng commit, artifact, trạng thái môi trường, quyền và release plan.
