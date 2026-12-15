# Theo dõi lịch sử, trạng thái và liên kết triển khai trên Bitbucket Cloud

Một pull request (PR) đã merge và một pipeline có trạng thái **Successful** chưa đủ để trả lời: **"Phiên bản nào đang chạy ở Staging hoặc Production, được triển khai khi nào, do ai kích hoạt và thay đổi gì so với bản trước?"** Trong **Bitbucket Deployments**, nhóm có thể xem lịch sử theo từng môi trường, bản tóm tắt deployment, những commit, file diff, pipeline run và các Jira issue liên quan.

Bài thuộc chương **Triển khai** của mô-đun **COLLABORATION_BITBUCKET**. Chủ đề nối quy trình cộng tác qua workspace, repository Git, branch, pull request, code review và merge checks với Bitbucket Pipelines, runner, webhook, bảo mật và hoạt động phát hành. Trọng tâm là **đọc bằng chứng triển khai và truy vết thay đổi**, không phải hướng dẫn triển khai trên một nền tảng cloud cụ thể.

> **Phạm vi:** Bitbucket **Cloud**; giao diện, khả năng và quyền phụ thuộc gói dịch vụ. Tên `acme-dev/orders-api`, các SHA, thời điểm và ID đều giả định. Mẫu YAML chỉ để học: không dùng thực tế nếu chưa có script deploy, xác minh, secret, quyền và runbook được tổ chức phê duyệt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **pipeline run**, **deployment step/stage**, **deployment environment**, **release** và **trạng thái vận hành**.
2. Tìm **Deployments dashboard** và trang cấu hình môi trường trong Bitbucket Cloud.
3. Mở **deployment history** của đúng môi trường, phân biệt lần mới nhất với lần thành công gần nhất.
4. Đọc **deployment summary**: status, thời gian, người kích hoạt, commit list, diff và Jira issue.
5. Theo liên kết từ deployment đến **pipeline run/step logs**, commit, PR và Jira.
6. Hiểu trạng thái **Pending/In progress/Paused/Successful/Failed** mà không suy diễn máy chủ đã khỏe.
7. Đọc **deployment status trên danh sách PR**, biết giới hạn khi redeploy bản cũ.
8. Phân biệt **redeploy**, **rollback** và **rerun**, kiểm tra điều kiện và rủi ro.
9. Ghi mẫu bằng chứng để điều tra sự cố, giao tiếp với reviewer/QA/người trực.
10. Truy vấn metadata bằng **REST API chỉ đọc** khi có token hợp lệ.

## 2. Hiểu đúng các khái niệm trước khi theo dõi

| Khái niệm | Ý nghĩa | Điều không tự chứng minh |
| --- | --- | --- |
| **Pipeline run** | Một lần chạy CI/CD gắn với commit/ref, có build number, steps, trạng thái và logs. | Pipeline xanh chưa chắc có deployment step. |
| **Deployment step/stage** | Step/stage khai báo `deployment: <environment-name>` để Bitbucket ghi nhận triển khai. | Chỉ đặt `name: Deploy` chưa đủ. |
| **Deployment environment** | Đích như Test, Staging, Production; có tên, loại, biến và quyền riêng. | Tên môi trường không chứng minh đúng URL/cluster đích. |
| **Deployment history** | Lịch sử các lần triển khai được ghi nhận của **một môi trường**. | Không phải toàn bộ Git history hoặc tất cả Pipelines. |
| **Deployment summary** | Thông tin chi tiết một lần triển khai và thay đổi liên quan. | Không phải dashboard monitoring thời gian thực. |
| **Release/artifact** | Bản build/package/image được đưa lên đích, nên có version/digest. | Cùng commit chưa chắc cùng binary nếu build không tái lập. |
| **Feature flag** | Cho phép bật/tắt tính năng sau khi code đã deploy. | Code đã đưa lên môi trường chưa chắc mở cho người dùng. |
| **Operational health** | Health/readiness, error rate, latency, dữ liệu kinh doanh. | Pipeline Successful chưa bảo đảm ứng dụng đáp ứng SLA. |

**Quy tắc:** Khi nói "Production đang chạy bản X", hãy đối chiếu **deployment record** với **phiên bản thực chạy** ở cluster/host/registry và các chỉ số vận hành, không chỉ nhìn tên branch hoặc status của PR.

### Sơ đồ truy vết

```mermaid
flowchart TD
    A["Jira issue / yêu cầu thay đổi"] --> B["Commit + Pull request"]
    B --> C["Code review và merge checks"]
    C --> D["Pipelines: build / test"]
    D --> E["Deployment step: production"]
    E --> F["Deployments dashboard"]
    F --> G["Environment history / summary"]
    G --> H["Commits / diff / Jira"]
    G --> I["Pipeline run và step logs"]
    I --> J["Health / version / monitoring bên ngoài"]
```

Sơ đồ là một quy trình tham khảo; tổ chức có thể không dùng Jira hoặc chia Test/Staging/Production theo cách khác.

## 3. Điều kiện để Deployments ghi nhận lịch sử

Bitbucket Deployments theo dõi các **deployment steps/stages** được khai báo trong `bitbucket-pipelines.yml` và thực sự được chạy. Tên hiển thị của step không thay thế thuộc tính `deployment`.

### 3.1. Xem và cấu hình môi trường

1. Mở đúng **workspace → repository**.
2. Vào **Repository settings → Pipelines → Deployments**.
3. Xem tên môi trường, **loại** (Test/Staging/Production), thứ tự, biến môi trường và quyền (nếu có).
4. Quản trị viên có quyền thích hợp có thể đổi tên, thêm môi trường hoặc thiết lập deployment permissions.

Khi bật Pipelines, Bitbucket thường tạo sẵn ba môi trường cơ bản **Test**, **Staging** và **Production**. Nhóm có thể đổi tên, ví dụ `test`, `preprod-eu`, `production`. Trong YAML cần dùng **tên môi trường thực tế**, không tự suy theo loại.

Theo Atlassian, deployment environments trong cùng pipeline phải được xếp theo nhóm loại **Test → Staging → Production**. Không bắt buộc dùng đủ ba loại; có thể có nhiều môi trường cùng loại.

### 3.2. Thuộc tính `deployment`

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Unit tests
          script:
            - echo "Configure real checks before release"
      - step:
          name: Example deployment marker
          deployment: test
          script:
            - echo "SIMULATION ONLY: no actual deployment"
```

Chính `deployment: test` cho phép Bitbucket gắn step với **môi trường Test** và hiển thị trong dashboard. **Cảnh báo:** Lệnh `echo` có thể kết thúc thành công và tạo một deployment record **dù không có code nào được triển khai**. Mẫu này chỉ để đọc cú pháp, không chạy để giả lập phát hành trên môi trường thật.

### 3.3. YAML minh họa cho một quy trình có kiểm chứng

Giả định repository Node.js có `package-lock.json`, scripts `test`/`build`, cùng các script **đã được nhóm review** là `ci/deploy.sh` và `ci/verify.sh`. Môi trường/secret/permissions đã được cấu hình đúng.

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
          name: Deploy to Test
          deployment: test
          script:
            - test -x ./ci/deploy.sh
            - test -x ./ci/verify.sh
            - ./ci/deploy.sh test
            - ./ci/verify.sh test

      - step:
          name: Deploy to Staging
          deployment: staging
          trigger: manual
          script:
            - test -x ./ci/deploy.sh
            - test -x ./ci/verify.sh
            - ./ci/deploy.sh staging
            - ./ci/verify.sh staging

      - step:
          name: Deploy to Production
          deployment: production
          trigger: manual
          script:
            - test -x ./ci/deploy.sh
            - test -x ./ci/verify.sh
            - ./ci/deploy.sh production
            - ./ci/verify.sh production
```

**Giải thích:**

- Step build/test tạo artifact; những deployment step tiếp theo phải xác nhận **đúng artifact** được đưa lên đích.
- Test tự động; Staging và Production là **manual steps**, chịu quyền và trình tự kích hoạt.
- `verify.sh` phải trả **exit code khác 0 nếu smoke test/health quan trọng thất bại**. Một script chỉ in "OK" sẽ tạo bằng chứng sai.
- Các lệnh `test -x` dừng sớm khi script chưa tồn tại hoặc chưa có quyền thực thi.
- `deployment` phải khớp environment được cấu hình trong Bitbucket; `main` chỉ là ví dụ tên branch.
- Không dán credential vào YAML; dùng secured variables/secret manager và quyền tối thiểu.
- **Không chạy nguyên mẫu** nếu scripts chưa có, chưa kiểm tra dữ liệu, migration, artifact signing, rollback và quyền Production.

## 4. Mở Deployments dashboard

**Deployments dashboard** là trang theo dõi các môi trường và lần triển khai trong repository, khác với **Repository settings → Pipelines → Deployments** là nơi định nghĩa/cấu hình chúng.

### Các bước trong giao diện

1. Mở repository đúng workspace.
2. Chọn **Deployments** trong menu repository nếu tính năng khả dụng.
3. Đọc thẻ từng môi trường, trạng thái và thời điểm triển khai.
4. Chọn **tên môi trường** để mở **deployment history** riêng.
5. Chọn một deployment trong danh sách hoặc thẻ để mở **deployment summary**.
6. Chọn **pipeline number** để xem pipeline result, step và logs.

Bố cục UI có thể thay đổi; **environment name**, **deployment summary** và **pipeline number** là những điểm điều hướng được Atlassian mô tả chính thức.

### Những câu hỏi cần trả lời

| Câu hỏi | Nơi tra cứu | Điều cần lưu ý |
| --- | --- | --- |
| Môi trường nào vừa deploy? | Thẻ environment, thời gian và status. | Đừng nhầm Staging với Production chỉ vì cùng version. |
| Lần mới nhất có thành công không? | Environment history. | Latest record có thể **Failed/Paused**. |
| Lần thành công gần nhất là gì? | Các record Successful trong history. | Không chắc là bản đang chạy nếu có deploy một phần ngoài Bitbucket. |
| Ai kích hoạt deploy? | Summary/step, nhất là manual trigger. | Kiểm tra quyền người dùng và thay đổi hạ tầng. |
| Những commit nào thay đổi? | Summary commit list và file diff. | Phải xác định baseline là **lần deploy trước trong cùng môi trường**. |
| Vì sao deployment thất bại? | Link pipeline number → step logs. | Một status không đủ kết luận ứng dụng đã thay đổi tới đâu. |

Một ghi nhận tốt chứa cùng lúc **environment, build/deployment ID, timestamp, SHA, actor và status**.

## 5. Đọc deployment history và summary

Theo tài liệu Atlassian, bản tóm tắt deployment có thể thể hiện:

- Môi trường đã triển khai.
- Deployment trước đó của môi trường đó.
- Status.
- Người kích hoạt nếu đây là manual step.
- Thời điểm.
- Danh sách các commit có trong lần triển khai.
- **File diff** so với deployment trước ở cùng môi trường.
- Jira issues có liên kết hợp lệ từ commit messages.

### Ví dụ lịch sử giả định

| Thời điểm | Environment | Build | Commit | Status | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 10/12, 09:10 | Staging | #410 | `a12b34c` | Successful | Bản QA đã kiểm tra. |
| 11/12, 14:20 | Staging | #421 | `d45e67f` | Successful | Có thay đổi chiết khấu. |
| 11/12, 16:00 | Staging | #426 | `a78c90d` | Failed | Verify step lỗi. |
| 11/12, 16:35 | Staging | #429 | `b11c22d` | Successful | Sửa lỗi và deploy lại. |

Tại đây **latest** là #429. Nhưng nếu cần câu trả lời "Production hiện khác lần trước thế nào?", phải mở **Production history**, không lấy cặp Staging #421–#429 làm căn cứ.

### Vì sao file diff có thể trống?

- **Lần deploy đầu tiên** không có deployment trước để so sánh; Atlassian mô tả summary có thể chỉ hiện commit gắn với build.
- **Rerun cùng build/commit** có thể không có khác biệt code để hiển thị.
- Cùng Git commit nhưng **artifact khác** nếu script build không tái lập.
- File diff không phản ánh mọi thay đổi ngoài repository, như **feature flags, cấu hình secrets, database state**.

Vì thế hãy đọc diff **cùng version/digest của artifact và trạng thái thật ở môi trường đích**.

## 6. Phân biệt trạng thái pipeline và kết quả vận hành

Trong Pipelines history, những trạng thái thường gặp gồm **Pending, In progress, Paused, Successful, Failed, Stopped, Error, System error**. Đây là trạng thái CI/CD, không phải toàn bộ kiểm tra sức khỏe sản phẩm.

| Status quan sát | Cách diễn giải | Việc cần làm |
| --- | --- | --- |
| **Pending** | Pipeline/step đang chờ thiết lập hoặc nguồn lực. | Kiểm tra runner, queue, cấu hình. |
| **In progress** | Công việc đang chạy. | Chưa tuyên bố deploy hoàn thành; theo dõi logs. |
| **Paused** | Có manual step đang đợi hoặc deployment khác giữ môi trường. | Xem lý do và quyền resume. |
| **Successful** | Step/pipeline hoàn tất theo điều kiện trong script. | Xác minh version, health, smoke tests, error rate. |
| **Failed** | Step thất bại. | Mở logs, điều tra deploy một phần và khả năng phục hồi. |
| **Stopped** | Người dùng/hệ thống dừng pipeline. | Không tự coi là rollback. |
| **Error / System error** | Lỗi cấu hình hoặc hạ tầng. | Xem bằng chứng, xác định script có chạm hệ thống đích chưa. |

**Không suy ra Successful = ứng dụng khỏe.** Script có thể trả exit code 0 dù đẩy nhầm cluster, phiên bản chưa nhận traffic, migration chưa xong hoặc ứng dụng lỗi vài phút sau. Ngược lại một Failed deployment có thể **đã thay đổi một phần môi trường** trước khi bước xác minh lỗi.

### Hai nhóm chứng cứ phải cùng tồn tại

```text
Từ Bitbucket:
  Environment = production
  Deployment = Successful
  Build = #429
  Commit = b11c22d

Từ hệ thống đích:
  Release/image digest = [giá trị thực]
  /health = HTTP 200; /ready = OK
  Smoke tests = PASS
  Error rate/latency = trong ngưỡng

Kết luận:
  Có thể xác minh đây là bản được triển khai và đang hoạt động
  theo tiêu chí đã thống nhất.
```

Không dán token vào URL hoặc log khi trích xuất thông tin môi trường.

## 7. Liên kết từ deployment đến commit, pipeline, PR và Jira

Khi cần báo cáo phát hành hoặc điều tra sự cố, đi **từ deployment đến bằng chứng** theo các liên kết thực tế.

| Nguồn | Chọn liên kết | Cần nhận được |
| --- | --- | --- |
| Deployments dashboard | **Tên environment** | History của môi trường đó. |
| Environment history | Một deployment | Summary của lần triển khai cụ thể. |
| Deployment card/summary | **Pipeline number** | Pipeline result, step và logs. |
| Pipeline result | Deployment step | Script, stdout/stderr, trạng thái, artifact. |
| Deployment summary | Commit list / diff | Git changes có trong bản triển khai. |
| Commit/PR | PR liên quan và issue key | Code review, approvals, tasks, merge checks. |
| Jira issue | Development/Deployments nếu đã tích hợp | Thông tin thay đổi và những môi trường liên quan. |
| Monitoring / runtime | URL/version endpoint được cấp quyền | Phiên bản thực chạy và các tín hiệu sức khỏe. |

### Mẫu liên kết cho ticket sự cố

```text
Service: Orders API
Environment: production
Deployment time: 2026-12-11 16:35 +07:00 (ví dụ)
Repository: acme-dev/orders-api (giả định)
Deployment summary URL: [copy URL của bản ghi thực]
Pipeline URL / build: [URL thực] / #429
Commit SHA: b11c22d (giả định)
Artifact version/digest: [giá trị thực từ registry]
Jira issue: [issue key thực]
Post-deploy checks: [health, latency, error rate]
Owner và next action: [người phụ trách]
```

Không đoán permalink bằng cách tự ghép chuỗi URL. Hãy mở đối tượng và **copy địa chỉ hiện hành từ UI**, hoặc dùng liên kết/URI do REST API trả về khi được hỗ trợ. Link repository private **không cấp quyền** cho người nhận.

## 8. Theo dõi deployment ngay trên Pull requests

Bitbucket Cloud hỗ trợ **deployment visibility trong trang Pull requests**, giúp trả lời: "PR này đã đến những môi trường nào?"

### Điều kiện cần

- Bitbucket Pipelines được bật cho repository.
- Có ít nhất một deployment environment.
- `bitbucket-pipelines.yml` có deployment steps dùng thuộc tính **`deployment`**.

### Các bước đọc

1. Mở **Pull requests**.
2. Xem cột **Deployments** trên danh sách.
3. Chọn biểu tượng trạng thái để xem các environment và trạng thái.
4. Chọn tên environment để mở **deployment summary**.
5. Đối chiếu **commit mới nhất của PR** với commit được ghi nhận trong deployment.

Theo Atlassian, deployment visibility được theo dõi **theo commit và environment**. Nếu cùng một commit của PR được deploy nhiều lần vào một environment, giao diện hiển thị **kết quả mới nhất** của cặp đó. Biểu tượng tổng hợp không thay thế việc xem từng môi trường.

### Khi có redeploy bản cũ

Khi người vận hành dùng **nút Redeploy trong Bitbucket** để đưa môi trường trở lại một bản cũ, trạng thái của các PR mới hơn **không còn chạy ở môi trường ấy** có thể được bỏ khỏi cột Deployments.

**Giới hạn chính thức:** Nếu dùng cách **chạy lại deployment của commit cũ** mà không thông qua nút Redeploy, cơ chế này **có thể không xóa** trạng thái của các PR mới hơn. Vì vậy cột PR là nguồn hỗ trợ, không phải bằng chứng duy nhất về runtime thực tế sau rollback.

## 9. Liên kết Jira issue với deployment

Khi Bitbucket và Jira đã được tích hợp, commit chứa **Jira issue key** có thể làm issue xuất hiện trong deployment summary/preview, và thông tin deployment có thể xuất hiện ở Jira.

Ví dụ commit message:

```bash
git commit -m "ORD-214 Validate order quantity before checkout"
```

`ORD-214` chỉ là key giả định; phải dùng issue thật và được cấp quyền. Key trong commit **không tự tạo issue**, cũng không có nghĩa issue đã hoàn tất nghiệp vụ.

### Cách kiểm tra

1. Mở commit list trên deployment summary.
2. Đọc các issue key trong commit messages.
3. Xác minh Jira–Bitbucket integration kết nối đúng workspace/project/repo.
4. Mở Jira issue và phần Development/Deployments nếu khả dụng.
5. Đối chiếu SHA, PR và môi trường, không suy ra Jira status = deployment status.
6. Kiểm tra quyền hiển thị; 403 không nhất thiết là liên kết hỏng.

Theo Atlassian, **rerun một deployment đã Successful** có thể vẫn khiến Jira hiển thị dữ liệu của **lần successful đầu tiên**, không phải mọi lần rerun. Với nhu cầu audit, mở lại Bitbucket history và pipeline run cụ thể.

## 10. Bằng chứng trước, trong và sau triển khai

| Giai đoạn | Bằng chứng tối thiểu | Rủi ro khi thiếu |
| --- | --- | --- |
| **Trước deploy** | Commit SHA, PR approvals, merge checks, test/build status, artifact digest, phê duyệt thay đổi. | Không biết nguồn đã được kiểm định đủ chưa. |
| **Trong deploy** | Environment, deployment/run ID, actor, step logs, thứ tự và quyền deploy. | Không biết thao tác nào đã thực hiện và đi đến đâu. |
| **Sau deploy** | Version thực chạy, readiness/health, smoke tests, lỗi/độ trễ, nghiệp vụ và cảnh báo. | Dễ nói "đã deploy" khi người dùng vẫn gặp lỗi. |

**Tám câu hỏi kiểm tra:** (1) Đúng môi trường? (2) Đúng SHA/artifact? (3) Thay đổi gì từ lần trước? (4) Ai và quyền gì? (5) Commit đã qua code review/build chưa? (6) Có post-deploy checks thật không? (7) Có thay đổi feature flag/migration ngoài diff không? (8) Có runbook quay lui và điều kiện kích hoạt không?

Không dùng `|| true` hoặc script luôn trả 0 để che lỗi health check. Nếu triển khai có kiểm tra sau bước, script phải phản ánh kết quả thực nhưng vẫn cần **theo dõi liên tục** sau khi pipeline kết thúc.

## 11. Phân biệt Redeploy, rerun và rollback

**Redeploy** là thao tác chạy lại một deployment step đã có để đưa một bản chọn trước lên môi trường. **Rollback** là mục tiêu đưa hệ thống về trạng thái vận hành mong muốn, có thể dùng Redeploy nhưng không chỉ giới hạn ở đó.

### Điều kiện của nút Redeploy

Theo Atlassian, để nút **Redeploy** được bật:

- Deployment step ban đầu đã **hoàn thành thành công**.
- **Deployment permissions** cho phép người dùng chạy lại (các khả năng phân quyền nâng cao có thể thuộc Premium).
- **Artifacts chưa hết hạn** (artifacts Pipelines thường được giữ **14 ngày**).

Nếu nút không khả dụng, phải kiểm tra các điều kiện thay vì bỏ qua quyền hoặc tạo bản build không rõ nguồn.

### Quy trình cân nhắc rollback

1. Vào **Deployments → đúng environment → history**.
2. Xác định **last known good** đã được xác minh, không chỉ chọn record Successful gần nhất.
3. Đối chiếu **commit SHA, artifact digest, cấu hình, migration, feature flags**.
4. Mở diff giữa bản hiện tại và bản định khôi phục.
5. Kiểm tra quyền, phê duyệt, artifact, và deployment khác có đang chạy không.
6. Nếu được phê duyệt, chọn Redeploy theo đúng runbook hoặc phương án rollback riêng.
7. Theo dõi step logs và **version/health trên hệ thống đích**.
8. Ghi deployment mới, liên kết ticket, chủ sở hữu và kết quả.

**Cảnh báo:** Redeploy ứng dụng cũ không tự đảo ngược database migration, dữ liệu đã chuyển đổi, message queue đã tiêu thụ hoặc giao dịch khách hàng. Có thể cần kế hoạch khôi phục riêng.

| Thao tác | Mục đích | Không được kết luận |
| --- | --- | --- |
| **Rerun failed step** | Thử lại bước lỗi trong workflow. | Không tự rollback môi trường. |
| **Rerun entire pipeline** | Chạy lại toàn bộ pipeline. | Không chắc dùng cùng artifact nếu build có phụ thuộc động. |
| **Redeploy** | Triển khai lại bản được chọn theo tính năng Bitbucket. | Không tự phục hồi dữ liệu/feature flags. |
| **Rollback theo runbook** | Đưa hệ thống về trạng thái đã kiểm chứng. | Không nhất thiết chỉ cần bấm Redeploy. |

## 12. Trạng thái Paused và kiểm soát deployment đồng thời

Bitbucket Deployments cho phép **một deployment In progress tại một environment ở một thời điểm**. Nếu pipeline khác muốn deploy cùng environment, bước mới có thể được **Paused** để chờ; người có quyền có thể resume khi bước trước hoàn thành.

```text
10:00  Pipeline #510: Deploy Staging → In progress
10:02  Pipeline #511: Deploy Staging → Paused
10:12  Pipeline #510: Completed   → Successful
10:15  Release manager kiểm tra SHA/điều kiện rồi resume #511
10:20  Pipeline #511: Completed   → Successful/Failed
```

Khi thấy Paused:

- Phân biệt **manual step chưa kích hoạt** với **chờ deployment khác đang chạy**.
- Xác nhận commit của step chờ có còn là phiên bản mong muốn không.
- Kiểm tra người có quyền, branch restrictions và yêu cầu thay đổi.
- Không resume mù một bản cũ sau khi bản mới đã lên môi trường.
- Chỉ ghi vào báo cáo là **đã deploy** sau khi step hoàn tất và được kiểm chứng.

## 13. Quyền truy cập và bảo mật thông tin triển khai

Deployment history có thể lộ tên dịch vụ/môi trường, commit, người kích hoạt, Jira, log và URL nội bộ. Cần bảo vệ:

- **Deployment permissions** và branch restrictions theo chính sách; quyền cưỡng chế nâng cao có thể yêu cầu gói **Premium**.
- **Secured deployment variables** hoặc secret manager; không ghi token, private key, connection string vào YAML, PR, logs.
- Deployment variables có thể ghi đè repository/workspace variables cùng tên; cần kiểm tra đúng cấu hình môi trường mà **không in giá trị bí mật**.
- Runner tự quản lý có thể truy cập mạng nội bộ, nên không tùy tiện cho code/PR chưa được tin cậy chạy với quyền Production.
- Liên kết dashboard, Jira, registry và monitoring đều có **ACL riêng**; đường link không thay thế xác thực.
- Khi chia sẻ log sự cố, che secret và dữ liệu người dùng, thu hồi/đổi credential nếu phát hiện đã lộ.
- Với dashboard/API tích hợp, lưu metadata theo retention/ACL phù hợp, không mở lịch sử phát hành nội bộ công khai.

Chỉ gọi môi trường là `production` **không** tạo ra một cơ chế phê duyệt tự động; phải xác minh quyền và cấu hình thật.

## 14. Đọc lịch sử bằng Bitbucket Cloud REST API

API 2.0 cung cấp những endpoint **GET chỉ đọc**:

```http
GET /2.0/repositories/{workspace}/{repo_slug}/deployments
GET /2.0/repositories/{workspace}/{repo_slug}/deployments/{deployment_uuid}
GET /2.0/repositories/{workspace}/{repo_slug}/environments
GET /2.0/repositories/{workspace}/{repo_slug}/environments/{environment_uuid}
```

Deployment object có thể chứa `uuid`, `state`, `environment`, `release` và metadata khác theo schema/fields. Các endpoint danh sách thường **phân trang** qua `values`, `next`. Không chỉ đọc trang đầu rồi kết luận đã có toàn bộ lịch sử.

### Ví dụ curl + jq

```bash
# Chỉ dùng khi đã được cấp OAuth 2.0 access token và quyền phù hợp.
# Không dán token thật vào mã nguồn, PR hoặc log.
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api/deployments" \
  | jq '.values[] | {uuid, state, environment, release}'
```

`acme-dev/orders-api` chỉ là repository ví dụ. Lệnh này đọc **một trang**; tích hợp thực cần theo `next` (với xác thực hợp lệ), xử lý rate limit và quyền. Theo API reference, OAuth 2.0 có thể cần scope `pipeline`; API token/Forge có thể cần `read:pipeline:bitbucket`. **Không giả định API token nào cũng dùng Bearer như OAuth token**.

Một mã HTTP `401`/`403` có thể là lỗi auth/scope, còn `404` có thể do đường dẫn/ID/quyền. UUID là định danh, **không phải credential**. API là nguồn đối chiếu, nhưng record `state` không tự xác minh image đang chạy hay sức khỏe ứng dụng.

## 15. Tình huống: phiên bản nào thực đang ở Production?

**Giả định:** Nhóm `acme-dev/orders-api` vừa thấy tỷ lệ lỗi HTTP 5xx tăng ở Production; có một PR mới đã merge, Staging đã triển khai bản mới.

| Đối tượng | Thông tin minh họa |
| --- | --- |
| Latest Staging deployment | Build **#521**, commit `9f0e1d2`, Successful lúc 10:30. |
| Latest Production deployment | Build **#518**, commit `7a8b9c0`, Successful lúc 09:50. |
| Previous Production deployment | Build **#502**, commit `4d5e6f7`, Successful hôm trước. |
| PR mới nhất | PR **#86**, HEAD `9f0e1d2`, Jira `ORD-214`. |
| Monitoring Production | Error rate 5xx tăng từ 0,1% lên 6% sau 09:55. |

**1. PR #86 đã đến Production chưa?** Chưa có đủ bằng chứng. Commit `9f0e1d2` có ở Staging, còn latest Production là `7a8b9c0`. Kiểm tra Production history/commit list và runtime; merge commit khác SHA có thể chứa thay đổi của PR.

**2. Production #518 Successful có loại trừ khả năng nó gây lỗi không?** Không. Màu xanh chỉ phản ánh tiêu chí script/CI. Cần xem diff #502→#518, logs, version/digest và monitoring. Thời điểm tăng 5xx là dấu hiệu, không tự chứng minh nguyên nhân.

**3. Có nên bấm Redeploy #502 ngay?** Không khi chưa xác minh last known good, artifact còn hiệu lực, quyền, data migrations, feature flags và hệ thống thực. Nếu runbook phê duyệt, mới chọn phương án khôi phục và kiểm tra lại.

**4. Mẫu thông báo có căn cứ:**

> Production ghi nhận tỷ lệ 5xx tăng sau 09:55. Deployment Production gần nhất trên Bitbucket là build #518, commit `7a8b9c0`, trạng thái Successful lúc 09:50; Staging #521 dùng commit `9f0e1d2`. Chưa có bằng chứng commit PR #86 đã lên Production. Nhóm đang đối chiếu diff, log step, version/digest và monitoring; chưa quyết định redeploy khi chưa xác minh tương thích dữ liệu và quyền. Các liên kết deployment/pipeline/ticket sẽ được đính kèm theo quyền nội bộ.

Báo cáo phân biệt **đã quan sát**, **giả thuyết** và **hành động tiếp theo**.

## 16. Lỗi thường gặp khi đọc deployment

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Step tên “Deploy” nhưng dashboard không có record. | YAML thiếu `deployment`, sai environment hoặc step chưa chạy. | Xem YAML đúng commit, tên environment và logs. |
| Không thấy Deployments menu. | Pipelines chưa bật, chưa cấu hình môi trường hoặc quyền/UI. | Kiểm tra repository settings và quyền truy cập. |
| Staging mới hơn Production. | Các environment có lịch sử độc lập. | Mở riêng history từng environment. |
| Record Successful nhưng runtime vẫn cũ. | Script không xác minh, sai cluster, rollout chưa hoàn tất. | Version endpoint, digest, target và step logs. |
| Summary không có file diff. | Lần deploy đầu tiên hoặc rerun cùng commit/build. | Xem commit list và đối chiếu artifact. |
| PR không có biểu tượng Deployments. | Thiếu môi trường, thuộc tính `deployment` hoặc commit chưa được deploy. | Kiểm tra điều kiện visibility. |
| PR hiển thị deploy sau rollback. | Redeploy không qua nút Bitbucket có thể không cập nhật tracking. | Đối chiếu history và runtime. |
| Manual Production step Paused. | Chờ thao tác hoặc deployment khác đang chạy. | Kiểm tra trigger, quyền và concurrency. |
| Không bấm được Redeploy. | Bản gốc không success, thiếu quyền hoặc artifact hết hạn. | Kiểm tra ba điều kiện chính thức. |
| Jira issue không liên kết. | Thiếu issue key, tích hợp hoặc quyền. | Đọc commit và kết nối Jira. |
| API trả thiếu lịch sử. | Chỉ đọc trang đầu hoặc token không đủ scope. | Theo `next`, kiểm tra quyền. |
| Có link nhưng người khác không mở được. | ACL repository, Jira, registry hoặc monitoring khác nhau. | Xin quyền phù hợp; không gửi token. |

### Thứ tự điều tra 10 bước

```text
1. Đúng workspace/repository và environment?
2. Latest record là gì, status gì?
3. Last successful deployment là bản nào?
4. Build/commit/actor/time có chính xác không?
5. Runtime đang chạy digest/version nào?
6. Diff với bản trước và linked Jira/PR có gì?
7. Pipeline logs và post-deploy checks nói gì?
8. Có deployment In progress hoặc Paused không?
9. Nếu khôi phục: artifact, migration, quyền và last-known-good?
10. Sau thay đổi, lưu kết quả và monitoring mới.
```

## 17. Bài thực hành

**Bối cảnh sandbox:** Bạn được cấp quyền Read đối với một repository giả định `acme-dev/orders-api-sandbox`. Nếu không có môi trường Bitbucket, làm trên dữ liệu mô phỏng dưới đây, **không cần gọi API hoặc kích hoạt deploy thật**.

### Phần A — Đọc lịch sử

```text
Test:
  #120  commit a111111  Successful
  #124  commit b222222  Successful

Staging:
  #121  commit a111111  Successful
  #125  commit b222222  Failed

Production:
  #118  commit z999999  Successful
  #123  commit a111111  Paused (manual step chưa chạy)
```

Trả lời: (1) Latest Successful của Test là commit nào? (2) Staging đã xác nhận bản `b222222` chạy thành công chưa? (3) Production đã lên `a111111` chưa? (4) Muốn điều tra Staging #125 cần xem liên kết nào? (5) Jira issue xuất hiện ở Test #124 có chứng minh đã phát hành cho khách hàng không?

### Phần B — Mẫu bảng chứng cứ

| Environment | Latest record | Last Successful | Commit | Pipeline URL | Health | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Test | ... | ... | ... | ... | ... | ... |
| Staging | ... | ... | ... | ... | ... | ... |
| Production | ... | ... | ... | ... | ... | ... |

Điền các dữ kiện có thật. Nếu thiếu link, health hoặc actor, ghi **"chưa xác minh"**, không tự sáng tạo.

### Phần C — Viết báo cáo

Một PR đã merge và test pass nhưng Production vẫn chạy bản cũ. Viết 5–8 câu mô tả cách bạn sẽ xem **Deployments dashboard, history/summary, pipeline logs, PR Deployments, Jira và version endpoint**, đồng thời chỉ ra giới hạn của từng nguồn.

### Phần D — Câu hỏi tự kiểm tra

1. Có cần thuộc tính `deployment` để ghi nhận deployment không, hay chỉ cần tên step?
2. Settings → Deployments khác Deployments dashboard ra sao?
3. Chọn environment name giúp tìm gì?
4. Link pipeline number dùng để xem gì?
5. File diff luôn có ở deployment đầu tiên không?
6. Successful có bảo đảm runtime không còn lỗi không?
7. PR deployment status theo **commit và môi trường** hay theo mỗi nhánh?
8. Khi redeploy bản cũ qua nút Bitbucket, trạng thái PR mới hơn có thể đổi thế nào?
9. Trường hợp nào **không nên** bấm Redeploy dù nút có sẵn?
10. Paused có đồng nghĩa đã triển khai xong không?
11. Điều kiện để Jira issue liên kết deployment là gì?
12. Vì sao cần artifact digest bên cạnh commit SHA?

**Gợi ý:** (1) cần `deployment`; (2) cấu hình so với theo dõi; (3) lịch sử riêng môi trường; (4) run/steps/logs; (5) không; (6) không; (7) commit và environment; (8) gỡ trạng thái của PR không còn được deploy; (9) chưa xác minh last-known-good, dữ liệu, quyền và artifact; (10) không; (11) integration + issue key hợp lệ; (12) một SHA không nhất thiết sinh binary giống nhau trong mọi lần build.

## 18. Checklist trước khi tuyên bố “đã phát hành”

- [ ] Đúng repository, environment và deployment step/stage.
- [ ] Biết **latest deployment** và **last successful deployment** có khác nhau không.
- [ ] Có summary URL, build number, commit SHA, thời gian và người kích hoạt.
- [ ] Đọc commit list/diff, hiểu trường hợp không có diff.
- [ ] Mở step logs, xác minh script thực sự triển khai chứ không chỉ `echo`.
- [ ] Đối chiếu version/digest đang chạy với artifact đã kiểm thử.
- [ ] Post-deploy health, readiness, smoke tests và monitoring đáp ứng ngưỡng.
- [ ] Có liên kết PR, code review, approvals, merge checks và Jira khi sử dụng.
- [ ] Không coi Paused/In progress là bản đã triển khai xong.
- [ ] Đánh giá Redeploy/rollback theo quyền, retention và khả năng tương thích dữ liệu.
- [ ] Ticket/log/link không làm lộ secret hoặc thông tin nhạy cảm.
- [ ] Báo cáo tách **quan sát**, **kết luận**, **rủi ro** và **việc tiếp theo**.

## 19. Tài liệu Atlassian chính thức

- [Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): environment, dashboard, history, summary, diff, Jira, Redeploy và concurrency.
- [Track deployment status on pull requests](https://support.atlassian.com/bitbucket-cloud/docs/track-deployment-status-on-pull-requests/): điều kiện, cột Deployments, theo commit/environment và giới hạn redeploy.
- [View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): trạng thái, pipeline result và step logs.
- [Bitbucket deployment guidelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/): Test/Staging/Production, quy trình xác minh và feature flags.
- [Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): cú pháp `deployment`, `trigger: manual`, cấu hình stage/step.
- [Bitbucket Cloud Deployments REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-deployments/): lấy danh sách deployments, deployment detail và environments.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured deployment variables và xử lý bí mật.

## Tổng kết

Muốn theo dõi triển khai đáng tin trong Bitbucket Cloud, hãy bắt đầu từ **đúng môi trường**, mở **Deployments dashboard → history → deployment summary** để xác nhận **trạng thái, thời điểm, người kích hoạt, commit và thay đổi so với bản trước**. Từ đó theo liên kết tới **Pipeline logs, PR, Jira** và đối chiếu với **artifact/version thực tế cùng health monitoring**. Phải phân biệt **latest với last successful**, **Paused với triển khai xong**, và **Redeploy với rollback đã được xác minh**. Một báo cáo tốt không chỉ nói pipeline xanh, mà chứng minh **thay đổi nào đến môi trường nào, khi nào, qua quy trình nào và hệ thống đích đang hoạt động ra sao**.
