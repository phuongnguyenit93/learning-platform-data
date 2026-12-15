# Đọc trạng thái pipeline và liên hệ với commit hoặc pull request

## Mục tiêu và bối cảnh

Trong chương **Pipelines cơ bản** của mô-đun **COLLABORATION_BITBUCKET**, người học đã biết cách tổ chức mã trên workspace/repository Git, tạo branch, mở pull request (PR), phân quyền và code review. **Bitbucket Pipelines** bổ sung vòng phản hồi tự động: chạy script CI/CD trên những phiên bản mã đã chọn, rồi hiển thị kết quả để tác giả và reviewer quyết định bước tiếp theo.

Bài này **không tập trung viết một pipeline mới** mà tập trung vào cách **đọc đúng kết quả**: pipeline nào đang chạy, kết quả thuộc commit nào, vì sao một PR có nhiều build statuses, khi nào một build Failed cần sửa, và khi nào merge checks thực sự chặn merge.

Sau bài học, bạn có thể:

1. Tìm lịch sử pipeline của repository, lọc theo branch, loại pipeline, trạng thái và kiểu kích hoạt.
2. Giải thích các trạng thái **Pending, In progress, Paused, Successful, Failed, Error, System error và Stopped**.
3. Mở một pipeline run, xác định **step**, log lệnh lỗi, commit hash, branch, trigger và thời điểm chạy.
4. Liên hệ pipeline run với **commit cụ thể** trên trang Commits, không nhầm kết quả cũ với commit mới nhất.
5. Xem **Builds** trong pull request và phân biệt kết quả của nhiều build/integration khác nhau.
6. Đọc **merge checklist/merge checks** để biết vì sao một PR được cảnh báo hoặc bị ngăn merge.
7. Dùng Bitbucket Cloud REST API ở chế độ **chỉ đọc** để lấy pipeline runs, steps/log và commit statuses.
8. Lập báo cáo sự cố CI ngắn gọn, không làm lộ token, dữ liệu nhạy cảm hoặc tự ý thay đổi nhánh bảo vệ.

> **Phạm vi:** Hướng dẫn dành cho **Bitbucket Cloud** tại https://bitbucket.org; Bitbucket Data Center có API và giao diện riêng. Workspace `team-platform`, repository `orders-api`, PR `#42`, branch `feature/retry` và hash trong bài là giả lập. Chỉ thao tác đọc trên tài nguyên được cấp quyền; các bài thực hành gây lỗi dùng **repository sandbox**. Không chạy lại pipeline triển khai production nếu chưa được phép.

## 1. Bốn tầng trạng thái dễ bị nhầm

Một pipeline không chỉ có một màu xanh/đỏ. Cần phân biệt **Git commit**, **pipeline run**, **step** và **build status gắn với commit**:

| Đối tượng | Định danh thường gặp | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Commit Git** | Full hash, ví dụ `a1b2c3...` | Đây có phải chính xác phiên bản mã đang được review? |
| **Pipeline run** | Build number và pipeline UUID | Lần chạy này được kích hoạt khi nào, bởi branch/PR/trigger nào? |
| **Step** | Tên step, step UUID | Lệnh nào thực thi và step thành công hay lỗi? |
| **Commit build status** | Commit hash + status key + state | Trên commit này, Bitbucket/CI bên ngoài đã công bố kết quả nào? |
| **PR merge checklist** | Các điều kiện theo nhánh đích | Còn thiếu approval, build hay task nào để merge? |

Ví dụ một nhóm:

~~~text
Repository: team-platform/orders-api
PR #42: feature/retry -> main

Commit A: a1b2c3...  "feat: add retry"
  Pipeline #125 — Successful

Commit B: d4e5f6...  "fix: correct retry edge case"  <-- HEAD mới của PR
  Pipeline #126 — Failed (unit tests)
  Pipeline #127 — In progress (security scan)

Kết luận:
  #125 xanh thuộc COMMIT A.
  PR hiện đang ở COMMIT B; chưa thể coi CI của commit B là đã pass.
~~~

**Quy tắc vàng:** Trước khi diễn giải trạng thái, luôn đối chiếu **repository + commit hash + pipeline run + trigger**. Chỉ nhìn tên branch hoặc trạng thái của một pipeline gần nhất mà không kiểm tra hash có thể dẫn đến kết luận sai.

### 1.1. Sơ đồ liên kết

~~~mermaid
flowchart TB
    G["Git: push commit B lên feature/retry"] --> P["Bitbucket Pipelines<br/>run #126, target commit B"]
    P --> S1["Step: build"]
    P --> S2["Step: unit test"]
    S1 -->|"Successful"| X["Pipeline result: Failed"]
    S2 -->|"Failed"| X
    X --> C["Build status gắn với commit B"]
    C --> R["PR #42 / Builds"]
    R --> M{"Merge checks<br/>trên nhánh main"}
    M -->|"Chưa đạt"| N["Cảnh báo hoặc ngăn merge<br/>tùy cấu hình/gói"]
    G --> A["Trang Commits<br/>hiển thị hash B"]
    A --> R
~~~

Pipeline **Successful** chỉ có nghĩa các bước được thực thi theo cấu hình đã đạt yêu cầu của chúng. Nó **không tự chứng minh** mã an toàn, đủ review hoặc đã triển khai lên môi trường production.

## 2. Đọc danh sách Pipelines của một repository

### 2.1. Vào đúng khu vực lịch sử

Theo hướng dẫn **View your pipeline** của Atlassian:

1. Đăng nhập Bitbucket Cloud và chọn **đúng workspace**.
2. Mở repository, ví dụ `team-platform/orders-api`.
3. Chọn **Pipelines** trong navigation của repository.
4. Quan sát **Pipeline history**: mỗi dòng đại diện cho một lần chạy, có thông tin nhận diện và trạng thái.
5. Dùng các bộ lọc được hỗ trợ: **Branch**, **Pipeline type**, **Status** và **Trigger type**.
6. Chọn run muốn kiểm tra để mở **Pipeline result view**.

Cách lọc hữu ích khi repository có nhiều nhánh và nhiều pipeline. Nếu developer nói “CI của feature/retry bị đỏ”, đừng mở đại một run mới nhất của `main`. Hãy lọc đúng branch, đối chiếu thời gian và hash.

### 2.2. Những trường nên ghi lại khi điều tra

| Trường trong giao diện | Tại sao cần? |
| --- | --- |
| Repository / workspace | Tránh mở nhầm fork hoặc repository cùng tên |
| **Build number** | Nhãn ngắn để trao đổi, ví dụ `#126` |
| **Pipeline UUID** (qua API nếu cần) | Định danh run chính xác, hữu ích khi tự động hóa |
| Branch / tag / PR context | Xác định ref và mục đích run |
| Commit hash | Phân biệt mã mới với mã đã được thay đổi |
| Pipeline type / trigger | Phân biệt default, branch, PR, custom hay scheduled |
| Start / finish time | Biết run thuộc lần push nào và đã hoàn thành chưa |
| Overall status | Tình trạng tổng thể của lần chạy |
| Step statuses | Bước nào báo Failed, Pending hoặc Paused |
| Run URL | Đưa reviewer/DevOps tới đúng log thay vì chỉ gửi ảnh |

**Build number không phải commit hash.** Một commit có thể có nhiều run khi chạy lại hoặc khi đồng thời khớp trigger khác nhau; một build number là nhãn của một lần chạy, không phải “phiên bản mã” duy nhất.

### 2.3. Quy trình kiểm tra nhanh trong 60 giây

~~~text
1. Repo nào? → team-platform/orders-api
2. Branch/PR nào? → feature/retry, PR #42
3. Commit HEAD hiện tại? → d4e5f6...
4. Run nào ứng với hash đó? → #126 và #127
5. Run đã kết thúc chưa? → Failed / In progress
6. Step nào hỏng? → unit test
7. Merge checklist yêu cầu gì? → Không có build Failed,
   và cần 1 build Successful cho commit cuối
8. Hành động? → sửa test rồi push commit mới, review lại
~~~

Đây là cách truyền đạt trạng thái CI có ích cho cộng tác hơn câu “Bitbucket đang đỏ”.

## 3. Hiểu đúng trạng thái pipeline trên giao diện

Atlassian liệt kê các trạng thái hiển thị tại **Pipeline result view**:

| Trạng thái UI | Ý nghĩa | Phản ứng hợp lý |
| --- | --- | --- |
| **Pending** | Bitbucket đang chuẩn bị môi trường/chờ bắt đầu | Kiểm tra hàng đợi, runner hoặc quota nếu kéo dài |
| **In progress** | Pipeline đang thực thi | Theo dõi step, không đánh giá đã pass |
| **Paused** | Pipeline tạm dừng, ví dụ chờ manual step hoặc do deployment concurrency | Kiểm tra điều kiện chờ; không tự bấm resume deployment khi chưa được phép |
| **Successful** | Các phần việc được coi là hoàn thành thành công theo UI | Kiểm tra hash và phạm vi các bước đã thực sự chạy |
| **Failed** | Ít nhất một step thất bại | Mở step/log và tìm lệnh lỗi đầu tiên |
| **Error** | Có vấn đề cấu hình/pipeline, ví dụ YAML sai | Kiểm tra thông báo lỗi cấu hình, image, trigger |
| **System error** | Dịch vụ/hạ tầng Bitbucket báo lỗi | Kiểm tra tình trạng dịch vụ rồi xử lý/rerun có kiểm soát |
| **Stopped** | Run bị dừng thủ công hoặc vì sự kiện hệ thống | Không coi là test passed; xác định ai/vì sao dừng |

### 3.1. Đừng đồng nhất Failed và Error

- **Failed:** step đã chạy nhưng một lệnh `script`, test hoặc điều kiện thực thi thất bại; log thường giúp tìm nguyên nhân.
- **Error:** lỗi cấu hình có thể xảy ra **trước khi step chạy**, như `bitbucket-pipelines.yml` không hợp lệ.
- **System error:** nguyên nhân có thể nằm ở hệ thống Bitbucket hoặc hạ tầng liên quan; không nên sửa source tùy tiện khi mã không phải nguyên nhân.
- **Stopped:** không có bằng chứng test đã hoàn tất; dừng không phải pass.

Ví dụ `test -s README.md` thất bại vì README rỗng: đây là lỗi test/logic. Ví dụ YAML thiếu `script` hoặc sai indentation khiến parser từ chối: đây có thể là Error cấu hình. Hai vấn đề cần cách xử lý khác nhau.

### 3.2. Paused và manual step

Một pipeline có deployment hoặc manual step có thể chờ con người can thiệp. UI **Paused** không đồng nghĩa “CI đã xong và đủ điều kiện triển khai”. Ngay cả khi các automatic steps trước đó xanh, việc cho chạy phần còn lại có thể kích hoạt deployment hoặc tiêu thụ tài nguyên.

Không bấm **Continue/Resume** chỉ để xóa biểu tượng chờ trên repository production. Kiểm tra tên step, môi trường deployment, người được cấp phép và quy trình phê duyệt.

### 3.3. Trạng thái API không phải nhãn UI một-một

Khi đọc **Pipelines REST API**, cần phân biệt tên trạng thái ở **UI** với cấu trúc dữ liệu **`state`/`result`**. Theo tài liệu hỗ trợ Atlassian (cập nhật 26/09/2025):

| UI | Pipeline API: state / result (diễn giải) |
| --- | --- |
| Pending | pending / null |
| In progress | in_progress / null |
| Paused | in_progress / null trong một số tình huống |
| Successful | completed / successful |
| Successful (đang chờ manual step) | có thể in_progress / null |
| Failed | completed / failed |
| Error | completed / failed |
| System error | completed / failed |
| Stopped | completed / stopped |

Các giá trị trong bảng là **ý nghĩa**; response JSON thực tế dùng object và các trường như `state.name`, `state.result.name`, có thể viết hoa hoặc có subtype. Không viết dashboard chỉ so chuỗi `"Successful"` với `state.name`. Kiểm tra cả result và metadata hiện có, đồng thời phân biệt các tình huống UI tổng hợp cùng trạng thái API.

## 4. Mở run, xem step và đọc log

### 4.1. Điều hướng từ lịch sử đến lệnh lỗi

1. Trong **Pipelines history**, chọn run đúng branch/commit.
2. Trên **Pipeline result view**, xem trạng thái tổng thể.
3. Nhìn từng **step** để tìm bước Failed, Error, Paused hoặc đang chờ.
4. Chọn tên step. **Log view** mở ở bên phải với log của step đó.
5. Mở các nhóm lệnh có thể mở rộng để xem stdout/stderr tương ứng.
6. Tìm **lệnh đầu tiên báo lỗi/exit code không bằng 0**, không chỉ nhìn những dòng cuối.
7. Nếu có Tests tab, artifacts hoặc service logs, xem các khu vực đó theo cấu hình.
8. Lưu đường dẫn run/step, commit hash và phần thông báo lỗi **đã loại dữ liệu nhạy cảm** để phản hồi cho tác giả.

Atlassian cho biết mặc định log view có thể hiển thị log của step chạy cuối; **cần chọn đúng step** để xem lỗi của bước trước đó.

### 4.2. Mẫu hai step đơn giản

Giả sử repository sandbox có YAML:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Check files
        script:
          - echo "Build commit $BITBUCKET_COMMIT"
          - test -s README.md

    - step:
        name: Verify example
        script:
          - echo "Verifying demo file"
          - test -f docs/demo.md
~~~

Đầu ra minh họa:

~~~text
Pipeline #126 — Failed — commit d4e5f6...
  Step 1: Check files — Successful
    + test -s README.md
  Step 2: Verify example — Failed
    + test -f docs/demo.md
    Command exited with status 1
~~~

Kết luận hợp lý: step 1 đạt, step 2 lỗi vì tệp `docs/demo.md` không có trong checkout của commit đang chạy (hoặc sai đường dẫn). Không kết luận “pipeline lỗi vì Docker” khi log chỉ ra `test -f` trả exit code 1.

### 4.3. Những chi tiết dễ bỏ qua trong log

- **Đường dẫn làm việc:** file đã được commit đúng branch/commit chưa? File tồn tại trên laptop không có nghĩa đã push.
- **Docker image/runtime:** `node`, `python` hoặc công cụ hệ thống có sẵn trong image không?
- **Dependency:** lỗi tải package, cache, registry, proxy hay khóa phiên bản khác lỗi unit test.
- **Thời gian:** timeout/queue khác lỗi lệnh chạy.
- **Artifacts/services:** step sau cần artifact từ step trước có được khai báo đúng không?
- **Runner:** nếu dùng self-hosted runner, kiểm tra label, trạng thái kết nối và hạ tầng trước khi đổ lỗi source.
- **Secrets:** lỗi xác thực có thể do quyền/scope của biến an toàn; **không in giá trị biến ra log để thử**.

Một pipeline có nhiều step có thể đã hoàn tất một số bước trước khi lỗi. **Đánh giá tổng thể phải dựa trên kết quả của cả run**, không chỉ một step xanh.

## 5. Liên hệ pipeline với commit cụ thể

### 5.1. Đọc commit hash ở đúng nguồn

Commit hash là định danh nội dung/lịch sử Git, không phải số thứ tự build. Trong local clone:

~~~bash
git status
git branch --show-current
git rev-parse HEAD
git log --oneline -5
~~~

`git rev-parse HEAD` cho biết **HEAD local**; nó không chứng minh branch đã push lên Bitbucket. Hãy xác minh commit đã push và đối chiếu với Bitbucket:

1. Mở **Repository → Commits**.
2. Chọn commit cần kiểm tra.
3. Đọc hash đầy đủ và link commit.
4. Từ commit/build status hoặc trang Pipelines, mở run tương ứng.
5. So hash của run với hash của commit thực tế; nếu khác, không lấy run đó làm bằng chứng cho commit này.

Có thể dùng `git fetch origin` để cập nhật thông tin remote-tracking branches trước khi so sánh, nhưng đây là thao tác trên local clone; **không cần thực hiện để chỉ xem UI**.

### 5.2. Vì sao một commit có nhiều pipeline?

Cùng commit có thể được chạy bởi:

- `pipelines.default` do push lên branch.
- `pipelines.branches` khi branch khớp rule riêng.
- `pipelines.pull-requests` khi PR được tạo/cập nhật.
- `custom` chạy thủ công hoặc lịch.
- Các trigger điều kiện mới nếu repository có cấu hình.
- **Rerun entire pipeline**, có thể tạo run mới cho cùng commit.
- Hệ thống CI ngoài như Jenkins/Bamboo/GitHub Actions được tích hợp commit statuses.

Vì vậy, biểu tượng xanh của một run không đại diện cho mọi run/status của commit. Cần xét **toàn bộ kết quả liên quan** và chính sách yêu cầu build nào.

### 5.3. Một branch có nhiều commit và run lịch sử

Ví dụ:

~~~text
feature/retry:

A -- B -- C -- D  (HEAD)
     |    |    |
   #120  #121  #122
   pass  pass   fail

Trạng thái hiện tại của branch được đánh giá tại commit D.
Pipeline #121 xanh thuộc C không thay thế được kết quả D.
~~~

Nếu developer fix lỗi và push commit E, cần đợi run của E rồi đánh giá lại. **Không coi việc pipeline của D được rerun thành công là chứng cứ cho E** nếu nguồn mã đã thay đổi giữa hai commit.

### 5.4. PR pipeline có thêm ngữ cảnh nhánh đích

Theo Atlassian, `pipelines.pull-requests` thử **merge destination branch vào working branch** trước khi chạy kiểm tra; nếu không merge được, pipeline có thể dừng. Do đó:

- PR build có thể kiểm tra cách thay đổi của source tương tác với code của destination.
- Kết quả có thể khác branch/default pipeline dù source commit giống nhau.
- Phải đọc **pipeline type/trigger** và PR source/destination; không nhìn một hash mà bỏ qua ngữ cảnh chạy.
- PR từ **fork repository** không kích hoạt PR pipeline theo cơ chế PR trigger truyền thống được mô tả trong tài liệu Atlassian; không mặc định fork PR luôn có build.

Khi thiết kế báo cáo, nên lưu source commit hash, branch/ref, destination branch (nếu là PR), pipeline UUID và thời gian chạy.

## 6. Đọc build status ngay trong pull request

### 6.1. Mở PR và xem Builds

Theo tài liệu **Check build status in a pull request**:

1. Mở repository → **Pull requests** → chọn PR (ví dụ `#42`).
2. Xác định **source branch** và **destination branch**.
3. Mở khu vực **Commits**; cột **Builds** cho biết build statuses của **từng commit** trong PR.
4. Xem **Builds panel** ở sidebar phải để thấy các kết quả và link tới build thực tế.
5. Chọn build/link đang quan tâm để mở Pipelines hoặc CI bên ngoài.
6. So lại **hash của commit mới nhất** và trạng thái các build liên quan trước khi đánh giá merge.

Nếu dùng giao diện PR cũ, build status của commit gần nhất có thể hiển thị trên **Overview**; UI mới có Builds panel và cột Builds trong Commits. Dù vị trí hiển thị khác nhau, phương pháp đối chiếu hash vẫn giữ nguyên.

### 6.2. Bitbucket tổng hợp nhiều build statuses thế nào?

Atlassian mô tả các trường hợp hiển thị trong PR:

| Dữ liệu build trên một commit | Cách hiểu |
| --- | --- |
| Tất cả build liên quan thành công | Trạng thái tổng hợp có thể cho thấy pass |
| Không có build nào fail, có ít nhất một build đang chạy | Chưa hoàn tất, không coi đã pass toàn bộ |
| Có ít nhất một build fail | Hiển thị thất bại/cảnh báo theo tổng hợp |
| Không có build status | **Không có bằng chứng CI**; khác với Successful |

Lưu ý một commit có thể nhận kết quả từ **Bitbucket Pipelines** và **công cụ CI tích hợp ngoài**. Mỗi build status có thể có tên/link riêng và phản ánh phạm vi kiểm tra khác nhau.

### 6.3. Ví dụ PR có nhiều commit và ba status

~~~text
PR #42 — feature/retry -> main

Commit gần nhất: d4e5f6...

Builds for d4e5f6:
  unit-tests           SUCCESSFUL
  integration-tests    FAILED
  security-scan        INPROGRESS

Merge checklist:
  At least 2 successful builds: chưa đạt
  No failed builds on last commit: chưa đạt
  No in-progress builds on last commit: chưa đạt nếu chính sách yêu cầu
~~~

Ngay cả khi `unit-tests` xanh, **integration-tests đỏ** và `security-scan` chưa hoàn thành khiến không thể gọi commit này là “toàn bộ CI đã pass”.

### 6.4. Sau khi tác giả push commit mới

Ví dụ tác giả sửa test và push `e7f8a9...`:

1. PR vẫn là PR `#42`, nhưng **HEAD của source branch thay đổi**.
2. Các build status cũ vẫn có thể được xem trong lịch sử commit cũ.
3. Run mới cần chạy cho `e7f8a9...` nếu trigger phù hợp.
4. Reviewer xem diff/commits mới và kết quả build của **HEAD hiện tại**.
5. Nếu merge check yêu cầu status trên **last commit**, thành công ở `d4e5f6...` không bù được việc `e7f8a9...` chưa có build.

**Tình huống nguy hiểm:** Tác giả báo “PR đã có pipeline xanh hôm qua”. Reviewer cần hỏi **xanh cho commit nào, pipeline nào, có build đỏ khác trên commit mới nhất không?**

## 7. Build status không đồng nghĩa pipeline run

### 7.1. Hai thực thể có quan hệ nhưng không giống nhau

- **Pipeline run:** một phiên chạy được Bitbucket Pipelines điều phối, có UUID/build number, step, log và trạng thái tổng thể.
- **Commit status:** metadata gắn với một commit, có `key`, `name`, `state`, `url` và đôi khi `refname`; nó có thể do Pipelines hoặc **CI bên ngoài** công bố.

Dùng commit status để trình bày CI ngay trên Commit/PR; dùng pipeline run để điều tra **chi tiết thực thi**. Nếu một CI bên ngoài chỉ gửi trạng thái, click vào link status có thể mở **hệ thống CI đó**, không phải Bitbucket Pipelines.

### 7.2. Một số state của commit status

Trong REST API **Commit statuses**, state có các giá trị như:

- `SUCCESSFUL`: build đó thành công.
- `FAILED`: build đó thất bại.
- `INPROGRESS`: build chưa hoàn tất.
- `STOPPED`: build bị dừng.

Đừng nhầm field `state` này với `state.name` và `state.result.name` của **Pipeline run**; hai resource có schema khác nhau.

### 7.3. Status key và merge check

Một CI bên ngoài có thể cập nhật trạng thái qua **status key** ổn định. Nếu CI tạo **nhiều keys khác nhau** trên cùng commit, có thể tồn tại cả status FAILED cũ và status SUCCESSFUL mới. Merge checks đánh giá các statuses liên quan trên **last commit**, không đơn giản “chỉ nhìn build có thời gian mới nhất”.

Theo Atlassian, khi cần một job bên ngoài cập nhật kết quả mới cho chính cùng job/commit, dùng **cùng status key** để cập nhật/ghi đè status hiện có theo API được phép. Đây là quy trình dành cho người quản trị tích hợp CI, **không phải** thao tác mà người học nên thực hiện để “làm xanh” PR. Không giả tạo status SUCCESSFUL nhằm vượt merge checks.

## 8. Pipeline trigger và sự khác nhau về phạm vi kiểm tra

### 8.1. Các trigger cơ bản

| Kiểu định nghĩa | Sự kiện thường dùng | Khi xem status cần hỏi |
| --- | --- | --- |
| `default` | Push vào branch không khớp rule `branches` riêng | Build của branch/commit nào? |
| `branches` | Push vào branch khớp tên/glob | Có phải `main`, `develop` hay feature branch? |
| `pull-requests` | PR được tạo/cập nhật theo source branch match | Source/destination là gì; PR build có khác branch build? |
| `tags` | Push tag phù hợp | Tag đó trỏ commit nào? |
| `custom` | Chạy thủ công hoặc theo lịch | Ai chạy, với tham số nào và có tác động deployment không? |
| `triggers` điều kiện | Trigger theo event/condition, có thể chạy nhiều pipeline song song | Có nhiều run khác nhau từ cùng sự kiện không? |

### 8.2. Ví dụ YAML giải thích hai lần chạy

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Branch checks
        script:
          - echo "Branch build for $BITBUCKET_COMMIT"
          - test -s README.md

  pull-requests:
    '**':
      - step:
          name: PR checks
          script:
            - echo "PR check for $BITBUCKET_COMMIT"
            - test -s README.md
~~~

Một push lên `feature/retry` của PR đang mở có thể tạo **branch/default run** và **PR run**. Hai run có thể cùng thành công, một thành công một thất bại, hoặc một run chưa hoàn thành. Không xem đây mặc nhiên là lỗi trùng lặp; chúng có thể kiểm tra **ngữ cảnh khác nhau**.

**Lưu ý:** PR trigger truyền thống khớp **source branch**; nó không mặc định khớp tên destination. Bitbucket hiện cũng hỗ trợ `triggers` điều kiện ở mức nâng cao, vì vậy khi thấy nhiều run bất thường phải đọc cấu hình thực tế, không chỉ hai khối `default`/`pull-requests`.

### 8.3. Không có build nghĩa là gì?

Khi không có run hoặc status, cần điều tra:

- Repository có bật Pipelines chưa?
- `bitbucket-pipelines.yml` có ở root **của revision liên quan** không?
- Trigger có khớp branch/tag/PR không?
- Commit message có `[skip ci]` hoặc `[ci skip]` không?
- Quy định fork PR, workspace quota, runner labels hoặc hạn mức có ảnh hưởng không?
- Tài khoản hiện tại có quyền xem các run private không?
- Build thuộc một **hệ thống CI khác** chứ không phải Bitbucket Pipelines không?

**Không có build khác build Successful.** Nếu merge check yêu cầu tối thiểu một successful build trên last commit, không có build có thể khiến checklist chưa đạt.

## 9. Chạy lại pipeline mà không làm sai bằng chứng

### 9.1. Rerun failed steps và rerun entire pipeline

Trong **Pipeline result view**, nút **Rerun** có thể cho phép:

| Hành động | Hành vi theo tài liệu Atlassian | Lưu ý khi báo cáo |
| --- | --- | --- |
| **Rerun failed steps** | Chạy lại các step thất bại và bổ sung log **trong pipeline hiện tại** | Dùng **Runs dropdown** để xem chi tiết từng lượt chạy lại của step |
| **Rerun entire pipeline** | Khởi động **pipeline run mới**, có log riêng | Phân biệt UUID/build number của run mới với run cũ |
| **Push commit sửa lỗi rồi chạy CI** | Tạo commit hash mới và có thể sinh run mới theo trigger | Bằng chứng phù hợp khi source code thực sự đã sửa |

Artifacts cho step có thể chỉ được lưu trong khoảng **14 ngày** theo Atlassian; một số lần rerun step cần artifact từ run cũ có thể bị giới hạn bởi thời hạn lưu trữ.

### 9.2. Khi nào rerun là hợp lý?

**Có thể cân nhắc rerun** khi:

- Lỗi mạng/registry tạm thời, không phải source code.
- Runner bị gián đoạn nhưng repo không có thay đổi.
- Hệ thống báo System error và dịch vụ đã phục hồi.
- Job flaky đã được điều tra theo quy trình test của nhóm.

**Không nên coi rerun là cách sửa lỗi** khi:

- Unit test luôn fail vì code sai.
- Lệnh `test` tham chiếu file chưa tồn tại.
- YAML cấu hình sai.
- Token đã hết quyền hoặc secret đã bị thu hồi.
- Cần đổi source code để đáp ứng yêu cầu review.

Nếu thay đổi code, cần commit mới rồi đánh giá **run của commit mới**, không chỉ chạy lại commit cũ.

### 9.3. Không rerun deployment production tùy tiện

Pipeline có thể gồm các step triển khai, database migration, tạo release hoặc gửi webhook. Rerun toàn bộ có thể **thực thi lại tác động bên ngoài**. Trước khi bấm Rerun, kiểm tra cấu hình, deployment environment, manual approval, idempotency và quyền của bạn. Bài học này chỉ thực hành rerun CI **không triển khai** trên sandbox.

## 10. Pipeline status và merge checks trên pull request

### 10.1. Merge checks là chính sách riêng

Bitbucket Cloud có thể hiển thị **Merge checklist** cho destination branch. Một số điều kiện liên quan CI:

- **Minimum number of successful builds for the last commit**.
- **No failed builds on the last commit**.
- **No in-progress builds on the last commit**, nếu tổ hợp check đang sử dụng yêu cầu.
- Số lượng reviewer approvals.
- Không còn unresolved tasks.
- Các hạn chế người được phép merge, branch permissions hoặc custom merge checks.

Kết quả của Pipelines có thể cung cấp dữ liệu cho checklist, nhưng **cấu hình merge check là điều khiển riêng**. Một pipeline xanh không tự thay thế approval, task hoặc quyền merge.

### 10.2. Cảnh báo và chặn merge khác nhau

Theo Atlassian:

- Các merge checks đề xuất có thể hiển thị cảnh báo khi chưa đáp ứng điều kiện.
- **Bitbucket Cloud Premium** cung cấp khả năng **enforce** merge checks, bao gồm tùy chọn **Prevent a merge with unresolved merge checks**.
- Nếu không bật enforcement phù hợp, UI có thể cảnh báo nhưng người có quyền vẫn có thể merge.

Vì vậy, hãy hỏi **repository có bật điều kiện bắt buộc hay chỉ nhắc nhở?** Không khẳng định “PR không thể merge” chỉ dựa vào biểu tượng build đỏ mà không biết chính sách và gói hiện hành.

### 10.3. Cách kiểm tra trước khi merge

1. Mở PR, xác minh source/destination.
2. Xác định **last commit** của source branch.
3. Mở **Builds** để xem tất cả statuses của last commit.
4. Kiểm tra pipeline/CI có còn Pending/In progress/Paused không.
5. Đọc **Merge checklist** của destination branch.
6. Xác nhận đủ approval, không còn task cần giải quyết và branch permissions phù hợp.
7. Nếu cần, chuyển cho reviewer/maintainer có thẩm quyền quyết định; người học không tự thay đổi merge settings để “qua cổng”.

### 10.4. Bảng quyết định ví dụ

| Dữ liệu PR | Đánh giá |
| --- | --- |
| Commit C có run Successful; PR HEAD đã thành D chưa có build | **Chưa đủ bằng chứng** cho D |
| Commit D có unit-tests Successful, security-scan Failed | **Chưa đạt** yêu cầu không có build thất bại |
| Commit D có build In progress | **Cần đợi kết quả** nếu check yêu cầu không còn build đang chạy |
| Commit D có các build Success nhưng chưa đủ approvals | **Chưa đạt review** |
| Commit D pass CI, approvals/tasks đủ và merge checks enforce đã đạt | Người có quyền **có thể xem xét merge** theo chính sách |
| Không thấy build nào nhưng cấu hình yêu cầu 1 Successful | **Không coi là pass**; điều tra trigger/quyền/visibility |

## 11. Đọc trạng thái bằng Bitbucket Cloud REST API

Phần này dành cho người cần dashboard kiểm kê CI; bài thực hành đầu có thể chỉ dùng giao diện. Các ví dụ **chỉ gửi GET**, không kích hoạt, dừng hoặc sửa bất kỳ pipeline hay commit status nào.

### 11.1. Endpoint đọc thường dùng

Tất cả URL có tiền tố `https://api.bitbucket.org/2.0`.

| Dữ liệu cần đọc | Endpoint |
| --- | --- |
| Danh sách runs trong repository | `GET /repositories/{workspace}/{repo_slug}/pipelines` |
| Chi tiết một run | `GET /repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}` |
| Danh sách steps của run | `GET /repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps` |
| Chi tiết một step | `GET /repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps/{step_uuid}` |
| Log của một step | `GET /repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps/{step_uuid}/log` |
| Build statuses của một commit | `GET /repositories/{workspace}/{repo_slug}/commit/{commit}/statuses` |
| Một build status theo key | `GET /repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}` |

**Lưu ý:** API `pipelines` và `commit statuses` trả về **hai loại đối tượng khác nhau**. Endpoint `/pipelines` liệt kê những run được Bitbucket Pipelines điều phối; endpoint `/commit/{commit}/statuses` có thể chứa kết quả từ CI bên ngoài.

### 11.2. Scope chỉ đọc

| Cách truy cập | Pipeline runs/steps/logs | Commit statuses |
| --- | --- | --- |
| **Atlassian API token có scopes** | `read:pipeline:bitbucket` | `read:repository:bitbucket` |
| **OAuth 2.0 / Connect app** | `pipeline` | `repository` |

Ngoài scope, danh tính gọi API phải có quyền xem tài nguyên private phù hợp. Không cấp `write:pipeline:bitbucket` hoặc quyền Admin cho công việc chỉ quan sát CI. Không đặt token trong file YAML, source code, commit message hoặc URL truy cập.

### 11.3. Ví dụ cURL đọc danh sách runs

Với Bash hoặc Git Bash, có thể nhập token vào biến phiên làm việc bằng prompt ẩn:

~~~bash
read -r -s -p "Scoped API token: " BB_TOKEN
printf '\n'
export BB_TOKEN

curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/pipelines"
~~~

Response dưới đây **chỉ minh họa cấu trúc**; định dạng `state` chi tiết phụ thuộc phiên bản và trạng thái cụ thể:

~~~json
{
  "values": [
    {
      "uuid": "{12345678-1234-1234-1234-123456789abc}",
      "build_number": 126,
      "target": {
        "type": "pipeline_ref_target",
        "ref_type": "branch",
        "ref_name": "feature/retry",
        "commit": {"hash": "d4e5f6aabbcc"}
      },
      "state": {
        "name": "COMPLETED",
        "result": {"name": "FAILED"}
      },
      "created_on": "2026-12-10T07:00:00+00:00"
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/pipelines?page=2"
}
~~~

Các trường cần hiểu:

- `uuid`: định danh pipeline run, dùng khi truy vấn steps/log.
- `build_number`: số build trong repository.
- `target.ref_name`: branch/tag nếu kiểu target có trường này.
- `target.commit.hash`: commit được liên hệ với run.
- `state.name` và `state.result.name`: trạng thái thực thi và kết quả.
- `created_on`, `completed_on`: mốc thời gian nếu có.
- `next`: trang kế tiếp của danh sách.

Các trường `target` có thể khác nhau tùy kiểu pipeline (branch, tag, PR hoặc custom), nên code phải xử lý optional fields. `next` có thể không có khi đã hết dữ liệu.

### 11.4. Lọc run theo commit hash

API Pipelines hỗ trợ tham số lọc chuyên biệt `target.commit.hash`, khác với cú pháp `q` của nhiều API khác. Ví dụ:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "target.commit.hash=d4e5f6aabbcc" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/pipelines"
~~~

Tham số lọc có thể kết hợp với `target.ref_name`, `status` hoặc `trigger_type` theo tài liệu endpoint. Khi lọc, kiểm tra **danh sách trả về và phân trang**, không suy ra run duy nhất cho commit.

### 11.5. Đọc steps và log của run

Giả sử UUID run được trả về là `{12345678-1234-1234-1234-123456789abc}`; dùng chính giá trị do API trả về:

~~~http
GET /2.0/repositories/team-platform/orders-api/pipelines/{12345678-1234-1234-1234-123456789abc}/steps
Authorization: Bearer <SCOPED_API_TOKEN>
Accept: application/json
~~~

Mỗi step có `uuid` riêng. Sau khi chọn `step_uuid`, đọc:

~~~http
GET /2.0/repositories/team-platform/orders-api/pipelines/{pipeline_uuid}/steps/{step_uuid}/log
Authorization: Bearer <SCOPED_API_TOKEN>
~~~

Endpoint log trả nội dung văn bản/log file, **không nhất thiết JSON**. Tài liệu còn có endpoint log theo container/service với `logs/{log_uuid}` và hỗ trợ HTTP Range cho file log lớn. Không đưa log nguyên bản chứa dữ liệu nhạy cảm vào issue public.

### 11.6. Đọc build statuses của một commit

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commit/d4e5f6aabbcc/statuses"
~~~

JSON minh họa:

~~~json
{
  "values": [
    {
      "key": "unit-tests",
      "name": "Unit tests",
      "state": "SUCCESSFUL",
      "refname": "feature/retry",
      "url": "https://ci.example.invalid/build/301"
    },
    {
      "key": "security-scan",
      "name": "Security scan",
      "state": "FAILED",
      "refname": "feature/retry",
      "url": "https://ci.example.invalid/build/302"
    }
  ]
}
~~~

Khi cần phân tích chính xác, đọc cả **`key`, `state`, `refname`, `url`** và lưu danh tính commit. Endpoint trả về phân trang. `url` có thể dẫn sang CI ngoài; không tự động đưa token Bitbucket vào URL khác.

### 11.7. Đọc trang tiếp theo một cách an toàn

Các collection endpoint có `values` và có thể có `next`. Với báo cáo tự động:

1. Gọi trang đầu tiên.
2. Xử lý `values`.
3. Nếu có `next`, yêu cầu trang tiếp theo bằng đúng URL do server trả về.
4. Tiếp tục đến khi không còn `next`.
5. Kiểm tra host URL để không gửi header Authorization sang domain lạ.
6. Đặt timeout, giới hạn số trang và xử lý HTTP 429/5xx theo quy định retry.

Với pipeline nhiều runs, **chỉ đọc trang đầu** dễ làm mất run cũ khi điều tra lịch sử.

## 12. Xử lý tình huống phổ biến

| Hiện tượng | Điều nên kiểm tra | Hành động |
| --- | --- | --- |
| PR có dấu xanh nhưng reviewer nói chưa đủ CI | Dấu xanh thuộc commit nào, còn statuses khác không | Mở Commits/Builds, xem last commit và merge checklist |
| Branch đã push nhưng Pipelines không có run | Pipelines bật chưa, YAML có trên commit, trigger khớp không | Đối chiếu `bitbucket-pipelines.yml`, branch và `[skip ci]` |
| Một commit có hai pipeline runs | Default/branch + PR, custom, rerun hoặc triggers điều kiện | Xem loại/trigger của từng run, không gộp tùy tiện |
| Pipeline Failed nhưng log cuối không có lỗi | Lỗi ở step trước hoặc service/test report | Chọn đúng failed step và mở command logs |
| Pipeline Error ngay khi bắt đầu | YAML/schema/image/config sai | Kiểm tra lỗi cấu hình thay vì sửa mã ứng dụng |
| Pipeline System error | Dịch vụ hoặc runner gặp sự cố | Kiểm tra trạng thái dịch vụ, retry có kiểm soát |
| Pipeline Paused | Manual step/deployment hoặc concurrency | Hỏi owner, không tự resume production |
| Một run cũ xanh nhưng HEAD mới chưa có build | Source branch vừa có commit mới | Chờ hoặc điều tra run của HEAD mới |
| Rerun failed steps nhưng UUID run không đổi | Rerun step cập nhật log trong run hiện tại | Chọn Runs dropdown để xem từng lần |
| Rerun entire pipeline xuất hiện build number mới | Tạo pipeline run mới | Đối chiếu UUID và commit hash |
| CI ngoài xanh nhưng Bitbucket không hiển thị | CI chưa đăng commit status hoặc dùng sai commit/refname | Kiểm tra cấu hình notifier và status API |
| Hai status FAILED và SUCCESSFUL cùng commit | Nhiều keys khác nhau; không đơn giản lấy cái mới nhất | Đọc toàn bộ statuses và policy merge check |
| Merge không bị chặn khi CI đỏ | Merge checks chỉ cảnh báo, chưa enforce hoặc gói không hỗ trợ | Hỏi admin và xác minh Premium/check settings |
| 401/403 API | Token thiếu/không hợp lệ, quyền tài nguyên không đủ | Kiểm tra scope read + quyền repository |
| 404 API | Sai workspace/repo/UUID hoặc tài nguyên private | Xác nhận đường dẫn và quyền xem |
| 429 API | Rate limit | Backoff theo Retry-After và giảm tần suất query |

### 12.1. Cây quyết định debug

~~~text
Có pipeline run cho commit cần kiểm tra?
├── Không
│   ├── Pipelines đã bật + YAML đúng revision?
│   ├── Trigger khớp + không skip CI?
│   └── Có thể là CI ngoài / thiếu quyền xem?
└── Có
    ├── Chưa hoàn tất (Pending / In progress / Paused)
    │   └── Kiểm tra queue, runner, manual step, deployment
    └── Đã kết thúc
        ├── Successful
        │   └── So commit hash, các build khác và PR checklist
        ├── Failed
        │   └── Mở failed step + command log
        ├── Error / System error
        │   └── Xác định config hay hệ thống
        └── Stopped
            └── Tìm lý do dừng; không coi pass
~~~

## 13. Bài thực hành A — Đối chiếu hai commit và hai run

**Chỉ sử dụng repository sandbox**, không thay đổi production hoặc branch được bảo vệ.

### 13.1. Chuẩn bị

- Repository `ci-sandbox` đã bật Pipelines.
- Branch thử nghiệm `feature/status-lab`, có quyền Write.
- Tệp `README.md` có nội dung.
- Một người học có thể mở Pipelines, Commits và pull requests; tài khoản reviewer sandbox nếu thực hành phần B.

Cấu hình mẫu đơn giản (được phép dùng nếu sandbox chưa có pipeline hiện hành):

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Validate README
        script:
          - echo "Commit: $BITBUCKET_COMMIT"
          - test -s README.md
~~~

### 13.2. Lần 1 — Successful

1. Tạo/chuyển sang branch thử nghiệm.
2. Commit YAML ở root và README không rỗng.
3. Push branch để kích hoạt `default`.
4. Mở **Pipelines**, lọc branch `feature/status-lab`.
5. Ghi lại build number, commit hash, status và run URL.
6. Mở log, xác minh `test -s README.md` thành công.

### 13.3. Lần 2 — Failed trên commit mới

1. Trên **branch sandbox**, đổi lệnh thành `test -s MISSING_FILE.md`.
2. Commit với message `ci: demonstrate failed step` và push.
3. Mở run mới; ghi commit hash **khác** lần 1.
4. Kiểm tra trạng thái **Failed** và log chỉ đúng lệnh thất bại.
5. Mở **Commits**, đối chiếu hash hai lần chạy.
6. Giải thích vì sao run Successful của commit lần 1 **không chứng minh** commit lần 2 pass.

### 13.4. Lần 3 — Khôi phục và xác nhận

1. Sửa YAML trở lại `test -s README.md`.
2. Commit `ci: restore validation` và push.
3. Chờ run cho commit mới.
4. Xác nhận run mới **Successful**.
5. Ghi ba cặp `commit hash → run/build number → status` vào bảng.

| Mốc | Commit (minh họa) | Build | Status |
| --- | --- | --- | --- |
| Trước khi lỗi | `a1b2c3...` | `#210` | Successful |
| Tạo lỗi có chủ đích | `d4e5f6...` | `#211` | Failed |
| Khôi phục | `e7f8a9...` | `#212` | Successful |

**Tiêu chí đạt:** Bạn giải thích được vì sao ba run này **khác commit**, thấy lệnh lỗi trong log, và không gộp trạng thái đỏ/xanh của các hash khác nhau.

## 14. Bài thực hành B — Xem Builds trong pull request

Thực hành trên sandbox có quyền tạo PR:

1. Tạo PR từ `feature/status-lab` về nhánh sandbox được chọn.
2. Mở **Commits** và ghi commit HEAD hiện tại.
3. Mở **Builds panel** ở sidebar phải; xác định status của HEAD.
4. Click link của một build để quay về đúng pipeline run.
5. Nếu repository có định nghĩa `pull-requests`, quan sát có thêm run PR hay không.
6. Giải thích sự khác biệt giữa branch build và PR build nếu chúng cùng xuất hiện.
7. Mở **Merge checklist**, đọc các yêu cầu nhưng **không thay đổi settings**.
8. Nếu có quyền review, để reviewer nhận xét diff; không merge chỉ vì chạy được pipeline.
9. Ghi nhận PR link, hash, build statuses, approvals/tasks còn thiếu theo chính sách.
10. Kết thúc, đóng/decline PR sandbox theo quy định nhóm nếu không cần merge.

### Mẫu báo cáo review ngắn

~~~text
Repository: team-platform/ci-sandbox
PR: #18 feature/status-lab -> main
Current source HEAD: e7f8a9...
Pipelines:
  #212 | branch/default | e7f8a9... | Successful
  #213 | pull-request  | e7f8a9... | Successful (nếu có)
Other commit statuses: none observed
Merge checklist: approvals / tasks cần xem theo settings
Result: CI của HEAD đã pass các bước được khai báo,
        chưa tự kết luận có quyền hoặc nên merge.
~~~

## 15. Bài thực hành C — Đọc API không thay đổi dữ liệu (tùy chọn)

Chỉ sử dụng khi được cấp API token có **read scope** và quyền đọc sandbox. Không sinh token thật nếu người học không có quyền quản lý credential.

1. Gọi `GET /pipelines` của repository sandbox.
2. Tìm run theo `build_number` hoặc `target.commit.hash`.
3. Ghi `uuid` và đọc `GET /pipelines/{uuid}/steps`.
4. Chọn step, đọc `GET /steps/{step_uuid}/log`.
5. Gọi `GET /commit/{hash}/statuses` với đúng commit đã ghi.
6. So sánh trạng thái pipeline run với commit status và dữ liệu UI.
7. Đi theo `next` nếu response còn trang.
8. Thu hồi hoặc xóa token khỏi môi trường theo quy định khi kết thúc.

**Không chạy POST/PUT** để tạo một commit status xanh giả hoặc khởi động pipeline trên production. Khi cần xác minh API, chỉ đọc metadata và log cần thiết.

## 16. Câu hỏi tự kiểm tra

1. Vì sao một build number không thể dùng thay cho commit hash?
2. Trong pipeline có ba step, hai step Successful và một step Failed, trạng thái tổng thể là gì?
3. Khác nhau giữa **Failed**, **Error** và **System error** là gì?
4. Pipeline Paused có luôn đồng nghĩa mọi bước đã hoàn tất không?
5. Trên PR, bạn tìm build status của **từng commit** ở đâu?
6. Khi PR có commit mới, pipeline Successful của commit cũ còn đủ làm bằng chứng cho last commit không?
7. Vì sao branch/default pipeline và PR pipeline có thể chạy cho cùng một push?
8. PR pipeline có ngữ cảnh khác branch build như thế nào?
9. Rerun failed steps khác rerun entire pipeline về run/log ra sao?
10. Commit build status và pipeline run là cùng resource API không?
11. Nếu một commit có status FAILED và SUCCESSFUL từ hai keys khác nhau, vì sao không được bỏ qua FAILED?
12. Trường hợp nào merge checks chỉ cảnh báo mà chưa chặn merge?
13. Nếu CI không chạy, có thể coi là “pass” vì không có Failed không?
14. Trong REST API, endpoint nào liệt kê pipeline runs và endpoint nào liệt kê statuses của một commit?
15. Vì sao phải giữ lại repository, commit hash, run UUID và timestamp khi viết báo cáo sự cố?

### Gợi ý đáp án trọng tâm

- Câu 1: Build number nhận diện run; hash nhận diện commit. Một commit có nhiều runs.
- Câu 2: Failed nếu một step bắt buộc thất bại.
- Câu 3: Failed thường do step/script; Error do cấu hình/pipeline; System error do hạ tầng/dịch vụ.
- Câu 5: PR → Commits → Builds, hoặc Builds panel.
- Câu 6: Không; phải xem builds của last commit.
- Câu 9: Rerun failed steps cập nhật run/log hiện có; rerun entire pipeline tạo run/log mới.
- Câu 10: Không; chúng có endpoint và schema riêng.
- Câu 12: Khi enforcement chưa được bật/không khả dụng; kiểm tra Premium và cài đặt.
- Câu 13: Không; không có dữ liệu build khác với successful build.

## 17. Checklist trước khi báo “CI đã pass”

- [ ] Đã chọn đúng workspace, repository và PR.
- [ ] Đã ghi **full commit hash** của branch/PR HEAD đang xét.
- [ ] Đã xác nhận run(s) thực sự gắn với hash đó.
- [ ] Đã phân biệt branch, PR, tag, custom và trigger có điều kiện.
- [ ] Đã xác nhận trạng thái **kết thúc**, không nhầm Pending/In progress/Paused với pass.
- [ ] Đã xem từng step cần thiết; biết cách mở log của step lỗi.
- [ ] Đã kiểm tra các build statuses khác trên cùng commit nếu PR tích hợp nhiều CI.
- [ ] Đã đọc **Builds panel/Commits → Builds** trên PR.
- [ ] Đã kiểm tra merge checklist của nhánh đích, approval và unresolved tasks.
- [ ] Đã hiểu cảnh báo và **enforced merge check** là hai chuyện khác nhau.
- [ ] Nếu rerun, đã ghi rõ rerun step hay toàn pipeline, run UUID và commit tương ứng.
- [ ] Nếu source đổi commit, đã yêu cầu bằng chứng CI mới trên last commit.
- [ ] Khi báo cáo lỗi, không đưa token, secret, customer data hoặc log nhạy cảm vào kênh công khai.
- [ ] Không tự bấm Resume/Rerun deployment hoặc thay đổi branch restrictions chỉ để làm xanh trạng thái.

## Tài liệu tham khảo chính thức

- [Atlassian Support — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): Pipeline history filters, các trạng thái UI, xem step/log và cách rerun.
- [Atlassian Support — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): Builds trong PR, trạng thái từng commit và điều kiện dành cho Premium.
- [Atlassian Support — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): default, branches, pull-requests, custom, tags, triggers điều kiện và PR build.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): minimum successful builds trên last commit, approvals, tasks và enforcement.
- [Atlassian Support — Differences between Bitbucket pipelines status from UI and API results](https://support.atlassian.com/bitbucket-cloud/kb/differences-between-bitbucket-pipelines-status-from-ui-and-api-results/): bảng quy chiếu trạng thái UI với state/result API.
- [Atlassian Support — Merge check fails when commit build statuses are created via API](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/): commit status keys và vì sao Failed status khác vẫn có thể chặn merge.
- [Atlassian Developer — Bitbucket Cloud REST API: Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/): GET pipeline runs, steps và logs; scope `read:pipeline:bitbucket`.
- [Atlassian Developer — Bitbucket Cloud REST API: Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/): đọc các build status gắn với commit, status key, state và refname.
- [Atlassian Support — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): chạy thủ công theo branch/commit, custom pipelines.

> **Ghi nhớ:** Đọc CI đúng là trả lời **“pipeline run nào, chạy cho commit nào, trong ngữ cảnh branch/PR nào, tất cả build statuses của last commit ra sao, và merge checklist yêu cầu gì?”**. Chỉ khi những câu hỏi đó đã rõ mới nên nói “CI đã pass”; kết quả xanh không tự thay thế code review, phân quyền hay chính sách phát hành.
