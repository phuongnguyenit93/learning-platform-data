# Bật Pipelines và tạo bitbucket-pipelines.yml đầu tiên

## Mục tiêu bài học

Trong chương **Pipelines cơ bản** của mô-đun **COLLABORATION_BITBUCKET**, nhóm đã có workspace, repository Git, branch và pull request để cộng tác trên mã nguồn. Bước tiếp theo là xây dựng **CI (Continuous Integration)**: tự kiểm tra những thay đổi vừa được push thay vì chỉ tin vào việc chạy thử trên máy của lập trình viên. **Bitbucket Pipelines** là dịch vụ CI/CD tích hợp trong Bitbucket Cloud; nó có thể chạy build, test, đóng gói và các bước phát hành dựa trên một tệp cấu hình YAML nằm trong repository.

Bài này tập trung vào **bật Pipelines và tạo pipeline đầu tiên có thể chạy thành công**. Bạn chưa cần cấu hình deployment, runner riêng, webhook hoặc cloud credentials. Sau khi hoàn thành, bạn có thể:

1. Giải thích Pipeline, step, build image, trigger, build log và mối liên hệ giữa commit–branch–PR.
2. Kiểm tra quyền, quota và bật Pipelines cho đúng repository trong workspace.
3. Tạo tệp `bitbucket-pipelines.yml` ở **thư mục gốc**, bằng trình soạn thảo web hoặc Git local.
4. Hiểu cấu trúc YAML tối thiểu với `image`, `pipelines.default`, `step` và `script`.
5. Chạy hoặc kích hoạt pipeline đầu tiên, đọc trạng thái và log để xác nhận thành công.
6. Phân biệt `default`, `branches`, `pull-requests`, `tags` và `custom` ở mức cơ bản.
7. Kiểm tra lỗi thường gặp và tuân thủ nguyên tắc bảo mật khi đưa cấu hình CI vào nhóm.

> **Phạm vi:** Hướng dẫn cho **Bitbucket Cloud** tại https://bitbucket.org, không phải Bitbucket Data Center. Tên workspace `team-platform`, repository `ci-sandbox` và branch `feature/first-pipeline` chỉ là ví dụ. Hãy thực hành trên repository sandbox được phép dùng Pipelines; không chỉnh sửa cấu hình build hoặc phát hành của repository sản phẩm nếu chưa được owner chấp thuận.

## 1. Pipelines làm gì trong quy trình cộng tác?

### 1.1. Từ commit đến build tự động

Một pipeline là chuỗi công việc chạy theo cấu hình. Chẳng hạn, khi developer push commit:

1. Bitbucket nhận commit trên branch.
2. Nếu Pipelines được bật và YAML của commit có định nghĩa khớp với sự kiện, một **pipeline run** được tạo.
3. Pipelines chuẩn bị môi trường thực thi, thông thường là **Docker container** trên hạ tầng cloud do Atlassian cung cấp.
4. Các lệnh trong `script` chạy theo thứ tự và tạo **log**.
5. Khi tất cả các bước cần thiết thành công, pipeline được đánh dấu **Successful**; nếu lệnh hoặc bước lỗi, có thể thấy **Failed** hoặc **Error**.
6. Tác giả và reviewer có thể xem build status khi đánh giá pull request. Nếu repository cấu hình merge checks phù hợp, trạng thái build là một yếu tố quyết định khả năng merge.

~~~mermaid
flowchart LR
    A["Developer sửa mã<br/>trên feature branch"] --> B["git commit / git push"]
    B --> C["Bitbucket Cloud"]
    C --> D["Đọc bitbucket-pipelines.yml<br/>của revision được chạy"]
    D --> E["Tạo step / container"]
    E --> F["Chạy script: build / test"]
    F --> G{"Lệnh thành công?"}
    G -->|Có| H["Successful<br/>hiển thị build status"]
    G -->|Không| I["Failed / Error<br/>mở log tìm nguyên nhân"]
    H --> J["Pull request / review<br/>merge checks nếu cấu hình"]
    I --> K["Sửa mã hoặc YAML<br/>push commit mới"]
    K --> C
~~~

Pipeline **không phải pull request** và **không tự phê duyệt mã**. Chạy test thành công chỉ chứng minh các kiểm tra được cấu hình trong YAML đã vượt qua. Việc review thiết kế, bảo mật, quyền ghi nhánh, merge checks và quy trình phát hành vẫn là trách nhiệm của nhóm.

### 1.2. Những khái niệm đầu tiên

| Thuật ngữ | Ý nghĩa | Ví dụ trong bài |
| --- | --- | --- |
| **CI** | Tích hợp liên tục, chạy kiểm tra khi mã thay đổi | Đảm bảo README hoặc test cơ bản hợp lệ |
| **CD** | Cung cấp/triển khai liên tục, nếu được thiết kế | Chưa dùng trong bài đầu |
| **Pipeline** | Quy trình gồm một hay nhiều bước | `pipelines.default` |
| **Step** | Một đơn vị thực thi, có tên và các lệnh script | `step.name: Verify README` |
| **Image** | Docker image làm môi trường chạy lệnh | `alpine:3.22` |
| **Script** | Danh sách lệnh shell theo thứ tự | `echo` và `test` |
| **Trigger** | Điều kiện khởi động pipeline | Push vào branch không có rule cụ thể |
| **Run / build** | Một lần thực thi pipeline cụ thể | Lần chạy gắn commit hash |
| **Build log** | Đầu ra và lỗi của lệnh trong step | Kết quả kiểm tra README |
| **Runner** | Tác nhân thực thi step; có thể dùng cloud hoặc tự quản lý | Bài này dùng môi trường cloud mặc định |

### 1.3. Pipelines khác với webhook và runner ra sao?

Bitbucket có nhiều khái niệm dễ nhầm:

- **Bitbucket Pipelines:** dịch vụ điều phối job CI/CD và sử dụng `bitbucket-pipelines.yml`.
- **Webhook:** Bitbucket gửi HTTP event cho một hệ thống bên ngoài; webhook **không tự chạy** script trong repository.
- **Runner:** hạ tầng/tác nhân thực thi step, có thể là cloud do Bitbucket quản lý hoặc self-hosted runner được cấu hình bằng `runs-on`.
- **Pull request / merge checks:** yêu cầu review và điều kiện hợp nhất mã, có thể dựa trên kết quả build nhưng không phải chính pipeline.

Ở bài đầu, **không cần tạo webhook, tự cài runner hay kết nối môi trường production**. Chỉ cần repository sandbox có quyền ghi và sử dụng môi trường thực thi mặc định.

## 2. Chuẩn bị trước khi bật Pipelines

### 2.1. Điều kiện đầu vào

Dùng repository Git đã tồn tại, có ít nhất một commit và tệp `README.md` không rỗng. Ví dụ:

~~~text
Workspace: team-platform
Repository: ci-sandbox
Visibility: Private
Default branch: main
Working branch: feature/first-pipeline
Files:
  README.md
  src/                 # không bắt buộc
~~~

Điều kiện cần kiểm tra:

1. Bạn đăng nhập đúng Atlassian account và workspace.
2. Repository thực hành là **Bitbucket Cloud** và bạn có quyền **Write** để commit tệp YAML.
3. Nếu cần bật/tắt Pipelines trong Repository settings, người thao tác có **quyền quản trị repository phù hợp**; không tự yêu cầu Admin cho các tác vụ chỉ cần Write.
4. Branch thực hành được phép tạo commit; nếu `main` được bảo vệ, dùng branch riêng và PR.
5. Workspace còn quyền sử dụng Pipelines và không bị hạn mức/quota hoặc chính sách tổ chức chặn.
6. Nội dung script đầu tiên không có bí mật, lệnh triển khai hoặc ghi vào hệ thống bên ngoài.

**Chi phí/hạn mức:** Mỗi step chạy có thể dùng build minutes; gói Bitbucket có hạn mức phút build, dung lượng và mức song song khác nhau. Các giới hạn và giá có thể thay đổi, vì vậy xem `Workspace settings → Pipelines` hoặc trang quản lý gói hiện hành trước khi chạy thử liên tục. Không tạo vòng lặp commit chỉ để thử pipeline trên workspace chung.

### 2.2. Tại sao nên dùng branch riêng?

Tệp `bitbucket-pipelines.yml` là **mã có thể được thực thi** bằng quyền của CI. Một thay đổi nhỏ trong YAML có thể thêm lệnh tải dependency, truy cập secret, gọi API hoặc deploy. Vì vậy, nếu repository có branch restrictions và review:

~~~text
main (nhánh tích hợp; có thể được bảo vệ)
 |
 +-- feature/first-pipeline
       |
       +-- commit: ci: add first Bitbucket pipeline
       |
       +-- pull request → review → merge vào main
~~~

Khi YAML chỉ tồn tại trên branch thử nghiệm, định nghĩa pipeline của branch đó phục vụ chính branch thử nghiệm. Chưa cần merge vào `main` để xem pipeline của branch; nhưng phải chắc chắn Pipelines đã được bật và không bị policy chặn.

## 3. Bật Pipelines trên Bitbucket Cloud

### 3.1. Cách 1 — Dùng trình cấu hình trong giao diện

Atlassian hiện hướng dẫn khởi tạo bằng wizard:

1. Mở **repository sandbox** trên Bitbucket.
2. Chọn **Pipelines** trên thanh điều hướng repository.
3. Nếu repository chưa cấu hình, chọn **Create your first pipeline**.
4. Chọn một **template** phù hợp hoặc **Start from scratch** để viết YAML từ đầu.
5. Chờ trình soạn thảo YAML xuất hiện; kiểm tra tên file `bitbucket-pipelines.yml`.
6. Thay nội dung template bằng ví dụ tối thiểu ở mục 4 nếu đây là sandbox chỉ cần kiểm tra README.
7. Xem lại branch và nội dung, rồi dùng thao tác lưu/commit được wizard cung cấp.
8. Mở lại **Pipelines** để kiểm tra run đầu tiên hoặc chạy thủ công nếu chưa có run.

**Cảnh báo khi đổi template:** Chọn template mới có thể **ghi đè nội dung** đang soạn trong editor. Nếu repository đã có YAML do nhóm duy trì, không chọn template mới tùy tiện.

Ở một số giao diện, wizard hiển thị nút tạo/yêu cầu chạy pipeline đầu tiên, ví dụ **Run initial pipelines**. Nếu thấy, chọn đúng branch và `default` rồi chạy; không mặc định mọi phiên bản UI đều tự chạy ngay khi bấm Commit.

### 3.2. Cách 2 — Bật tại Repository settings

Khi muốn tạo file thủ công bằng Git hoặc màn hình Pipelines chưa bắt đầu được:

1. Trong repository, chọn **More actions (…) → Settings** hoặc **Repository settings**.
2. Mở phần **Pipelines → Settings**.
3. Tìm tùy chọn **Enable Pipelines**; bật cho repository nếu đang tắt và bạn có quyền thích hợp.
4. Xác nhận cấu hình đã lưu; quay lại **Source** hoặc **Pipelines**.
5. Tạo `bitbucket-pipelines.yml` ở root repository bằng trình soạn thảo web hoặc Git local.
6. Commit lên branch thử nghiệm; xem run ở trang Pipelines, hoặc chọn **Run pipeline** nếu cần khởi động thủ công.

**Hai thao tác khác nhau:** Bật tính năng ở Repository settings và commit file YAML là hai điều kiện riêng. Chỉ có file `bitbucket-pipelines.yml` nhưng tính năng bị tắt thì không nên kỳ vọng push sẽ sinh run tự động. Ngược lại, bật Pipelines mà không có định nghĩa YAML hợp lệ trên revision cần chạy cũng chưa đủ để CI thực thi.

### 3.3. Kiểm tra đã bật đúng repository

Sau thao tác bật, xác nhận:

- Đang xem đúng workspace/repository, không phải fork hoặc repo sản phẩm có tên tương tự.
- Mục Pipelines không còn yêu cầu khởi tạo chưa hoàn tất.
- `Source` trên branch thử nghiệm có file `bitbucket-pipelines.yml` ở root.
- Có thể mở danh sách runs hoặc nút **Run pipeline** khi đã có YAML hợp lệ.
- Quyền và billing/quota cho phép chạy một step thử nghiệm.

## 4. Viết bitbucket-pipelines.yml đầu tiên

### 4.1. File phải nằm ở đâu?

Vị trí đúng:

~~~text
ci-sandbox/
├── README.md
├── bitbucket-pipelines.yml   <-- root repository
└── src/
~~~

**Sai vị trí:**

~~~text
ci-sandbox/
├── .bitbucket/
│   └── bitbucket-pipelines.yml   <-- không phải root
└── scripts/
    └── bitbucket-pipelines.yml   <-- không phải root
~~~

Tên chính xác là `bitbucket-pipelines.yml` (dấu gạch nối, đuôi `.yml`). Đặt nhầm thành `bitbucket-pipeline.yml`, `bitbucket-pipelines.yaml` hoặc file ở thư mục con sẽ không tạo đúng cấu hình mặc định theo hướng dẫn Bitbucket.

### 4.2. YAML tối thiểu, có kiểm tra thực tế

Dùng cấu hình sau trên repo sandbox có `README.md` không rỗng:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Verify README
        script:
          - echo "Hello from Bitbucket Pipelines"
          - echo "Build for $BITBUCKET_BRANCH"
          - test -s README.md
          - echo "README exists and is not empty"
~~~

Giải thích từng phần:

| Cấu hình | Công dụng |
| --- | --- |
| `image: alpine:3.22` | Chọn image Linux nhỏ gọn cho các lệnh shell đơn giản |
| `pipelines:` | Khai báo khu vực chứa các định nghĩa pipeline |
| `default:` | Chạy trên các branch push không có định nghĩa branch cụ thể khác |
| `- step:` | Một bước thực thi, nằm trong một container |
| `name: Verify README` | Tên step hiển thị trên trang Pipelines |
| `script:` | Danh sách các lệnh shell chạy theo thứ tự |
| `echo ...` | In thông điệp và thông tin branch, không thao tác production |
| `test -s README.md` | Trả exit code 0 khi file tồn tại và không rỗng; ngược lại khác 0 |
| `BITBUCKET_BRANCH` | Biến môi trường do Pipelines cung cấp cho các run trên branch |

**Vì sao chọn `test -s README.md`?** Bài đầu nên có một phép kiểm tra thật và có thể cố ý làm fail trên sandbox để học cách xem log. Với file README không rỗng, step thành công. Nếu file không tồn tại hoặc rỗng, lệnh `test` trả exit code khác 0; step dừng và pipeline báo lỗi.

**Không nhầm image với source code.** Docker image là môi trường thực thi chứa shell/công cụ; repository được clone vào môi trường khi step chạy theo cấu hình clone mặc định. Nếu code cần Node, Java hoặc Python, nên chọn image phù hợp với runtime.

### 4.3. Quy tắc cú pháp YAML tối quan trọng

- **Chỉ dùng spaces để thụt dòng**; không dùng Tab.
- Thụt dòng nhất quán, ví dụ hai spaces cho mỗi cấp và thụt `name`/`script` dưới `step`.
- `script` là một **sequence** nên mỗi lệnh đứng sau dấu `-`.
- `pipelines` ở cấp root; `default` nằm trong `pipelines`, không nằm ngang hàng.
- Giữ nguyên chữ thường/chữ hoa của các tên khóa YAML.
- Các lệnh shell có dấu `:` kèm khoảng trắng hoặc ký tự YAML đặc biệt nên được **quote toàn bộ** để YAML không hiểu thành cấu trúc khác.
- Tránh nhét secret vào chuỗi `script`; dùng variable bảo mật hoặc giải pháp identity phù hợp.

Ví dụ **sai** vì cấu trúc và thụt dòng:

~~~yaml
pipelines:
default:
- step:
  name: Wrong indentation
  script:
  - echo "This file is not structured correctly"
~~~

Ví dụ **đúng**:

~~~yaml
pipelines:
  default:
    - step:
        name: Hello world
        script:
          - echo "This structure is valid"
~~~

Nếu muốn dùng YAML validator, chọn công cụ kiểm tra **đúng schema Bitbucket Pipelines**, không chỉ validator cú pháp YAML tổng quát. Validator YAML có thể khẳng định cú pháp hợp lệ nhưng không biết một khóa như `scripts` thay vì `script` có sai theo schema Pipelines hay không.

### 4.4. Hai cách tạo file: web và Git local

**Cách A — Trên website:**

1. Mở repository → **Source**, chọn branch `feature/first-pipeline`.
2. Chọn **Add file** hoặc mục tạo tệp từ Source.
3. Đặt tên `bitbucket-pipelines.yml` ở root.
4. Dán YAML ví dụ đúng ở mục 4.2.
5. Dùng chế độ tô màu YAML nếu có, xem diff trước khi commit.
6. Đặt commit message `ci: add first Bitbucket pipeline`.
7. Commit; quay về Source để xác minh file trên đúng branch.

**Cách B — Bằng Git local:**

~~~bash
# Đang ở bản clone của repository sandbox.
git status
git switch -c feature/first-pipeline

# Dùng trình soạn thảo của bạn để tạo file
# bitbucket-pipelines.yml tại root theo ví dụ mục 4.2.

git diff -- bitbucket-pipelines.yml
git add bitbucket-pipelines.yml
git commit -m "ci: add first Bitbucket pipeline"
git push -u origin feature/first-pipeline
~~~

Nếu branch đã tồn tại, dùng `git switch feature/first-pipeline` thay vì `git switch -c`. Nếu repo có file YAML hoặc branch đang được người khác làm, không ghi đè để thực hành.

Trong cả hai cách, **commit trên branch khác `main` không tự sửa `main`**. Thay đổi cấu hình CI nên đi qua PR/code review trước khi tích hợp vào nhánh bảo vệ.

## 5. Chạy pipeline đầu tiên

### 5.1. Trigger tự động khi push

Khi Pipelines đã bật và commit chứa file YAML hợp lệ được push lên branch, định nghĩa `default` có thể tạo run tự động cho push đó (nếu không có rule `branches` chuyên biệt thay thế và không bị policy/skip chặn).

Với ví dụ trên:

~~~text
Source branch: feature/first-pipeline
Commit: ci: add first Bitbucket pipeline

Kết quả dự kiến:
  Pipeline: default
  Step: Verify README
  echo Hello from Bitbucket Pipelines
  test -s README.md
  Step: Successful (nếu README không rỗng)
~~~

Có thể thấy trạng thái **Pending** hoặc **In progress** trước khi hoàn tất. Nếu CI chưa chạy, không đoán lỗi: mở trang Pipelines và kiểm tra lý do không được trigger ở mục 10.

### 5.2. Chạy thủ công bằng giao diện

Atlassian hỗ trợ chạy pipeline bằng UI. Khi chưa thấy run:

1. Mở repository → **Pipelines**.
2. Chọn **Run pipeline**.
3. Chọn branch `feature/first-pipeline`.
4. Chọn pipeline `default` hoặc định nghĩa tương ứng.
5. Nhấn **Run**.
6. Mở lần chạy vừa tạo để xem kết quả.

Để chạy thủ công từ trang Branches: chọn branch, mở menu `…` và tìm **Run pipeline for a branch**. Có thể chạy từ một commit trên trang Commits. Tài khoản cần có quyền phù hợp; tài liệu Atlassian yêu cầu **Write permission** để kích hoạt thủ công.

**Lưu ý:** Chạy thủ công vẫn thực thi nội dung YAML và có thể dùng build minutes, secret hoặc tài nguyên nếu YAML cấu hình như vậy. Chỉ chạy bản sandbox an toàn, không bấm Run trên repository production khi chưa kiểm tra.

### 5.3. Theo dõi trạng thái trên trang Pipelines

| Trạng thái có thể thấy | Cách hiểu |
| --- | --- |
| **Pending** | Bitbucket chuẩn bị môi trường/chờ thực thi |
| **In progress** | Pipeline/step đang chạy |
| **Successful** | Các step yêu cầu đã hoàn tất theo cấu hình |
| **Failed** | Một step có lệnh thất bại |
| **Error / System error** | Cấu hình hoặc dịch vụ có vấn đề cần điều tra |
| **Stopped** | Run bị dừng |
| **Paused** | Luồng tạm dừng/chờ điều kiện, ví dụ deployment |

Tên trạng thái có thể khác nhau giữa UI và REST API. Trong bài này tiêu chí đạt là **run hoàn tất Successful** và log có các lệnh của `Verify README`.

### 5.4. Đọc log để tìm nguyên nhân

1. Vào **Pipelines** và chọn run theo branch/commit.
2. Chọn step `Verify README`.
3. Trong **log view**, mở các nhóm lệnh để xem stdout/stderr.
4. Tìm lệnh đầu tiên bị báo lỗi hoặc có exit code khác 0.
5. Kiểm tra image, branch, file được clone và tên file theo log.
6. Sau khi sửa trên branch, push commit mới rồi quan sát run mới.

Ví dụ kết quả mong đợi (minh họa, không phải log thật):

~~~text
+ echo "Hello from Bitbucket Pipelines"
Hello from Bitbucket Pipelines

+ echo "Build for $BITBUCKET_BRANCH"
Build for feature/first-pipeline

+ test -s README.md

+ echo "README exists and is not empty"
README exists and is not empty

Step finished successfully
~~~

**Phân biệt lỗi YAML và lỗi script:** Nếu YAML không parse được, pipeline có thể báo lỗi cấu hình trước khi tạo step. Nếu step đã khởi động nhưng `test -s README.md` thất bại, đó là **lỗi logic của lệnh** hoặc file trong workspace build, không nhất thiết YAML sai.

## 6. Hiểu trigger để không chạy sai pipeline

Khi đã có pipeline đầu tiên, bạn sẽ gặp các kiểu trigger khác nhau. Đây là giới thiệu để đọc YAML và tránh tạo job thừa, chưa phải bài triển khai nâng cao.

### 6.1. Năm lựa chọn chính

| Khóa cấu hình | Khi nào chạy | Ghi chú |
| --- | --- | --- |
| `default` | Push lên branch không có cấu hình `branches` khớp | Không tự chạy cho push tạo tag |
| `branches` | Push lên branch có tên/pattern khớp | Có thể định nghĩa build riêng cho `main` |
| `pull-requests` | Tạo hoặc cập nhật PR theo pattern | Có thể chạy cùng `default`/`branches`, gây hai pipeline |
| `tags` | Push tạo Git tag khớp | Thường dùng quy trình release, không cần ở bài đầu |
| `custom` | Chạy thủ công hoặc theo lịch | Không tự chạy do push thông thường |

### 6.2. Ví dụ chỉ khác trigger, cùng step cơ bản

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Verify on other branches
        script:
          - test -s README.md

  branches:
    main:
      - step:
          name: Verify main
          script:
            - test -s README.md

  pull-requests:
    '**':
      - step:
          name: Verify pull request
          script:
            - test -s README.md

  custom:
    check-readme:
      - step:
          name: Manual README check
          script:
            - test -s README.md
~~~

Đọc ví dụ:

- Push `main` → khớp `branches.main`, không chạy `default` cho cùng branch.
- Push `feature/first-pipeline` (không có rule branch riêng) → chạy `default`.
- Tạo/cập nhật PR từ feature branch → có thể chạy thêm `pull-requests.'**'`; đây là nguồn tạo **hai run** nếu commit đồng thời kích hoạt default và PR trigger.
- `custom.check-readme` → chỉ chạy khi được khởi động bằng thao tác thủ công hoặc lịch đặt trước.

**Đặc điểm quan trọng của PR pipeline:** Bitbucket thử merge destination branch vào working branch cho build kiểm tra; nếu việc merge không thực hiện được, pipeline có thể dừng. Tài liệu Atlassian lưu ý PR từ **forked repository** không kích hoạt PR pipeline theo cơ chế được mô tả cho repository nội bộ.

Đối với bài đầu, **chỉ dùng `default`**. Không thêm tất cả trigger nếu chưa có nhu cầu, vì tăng số run và sử dụng phút build.

### 6.3. Commit message và các sự kiện đặc biệt

- `[skip ci]` hoặc `[ci skip]` trong commit message có thể ngăn trigger CI tự động theo tài liệu; **không dùng** để né merge checks của nhóm.
- Nếu một `git push` đưa lên nhiều commit cùng lúc, Bitbucket có thể chỉ tạo build cho commit HEAD của lần push, không phải từng commit trung gian.
- Push chứa quá nhiều refs trong một lượt có thể không trigger như mong muốn vì giới hạn sản phẩm.
- Không có YAML ở revision được chọn hoặc trigger không khớp → có thể không có run tự động.

## 7. Mở rộng ví dụ theo ngôn ngữ dự án

### 7.1. Ví dụ Node.js có package-lock

Khi repository chứa `package.json`, `package-lock.json` và script `npm test` hoạt động, có thể dùng:

~~~yaml
image: node:22-alpine

pipelines:
  default:
    - step:
        name: Install and test
        caches:
          - node
        script:
          - npm ci
          - npm test
~~~

Ở đây:

- `image` có Node.js/npm.
- `npm ci` cài dependency từ lockfile, thường phù hợp cho CI tái lập.
- `npm test` chạy script test đã khai báo trong package.json.
- `caches: - node` giúp tái sử dụng cache dependency khi phù hợp; cache không thay `package-lock.json`.

**Không áp dụng nguyên xi nếu project không có lockfile hoặc script test.** Nếu `npm ci` hoặc `npm test` thất bại, kiểm tra source và package metadata trước khi sửa YAML.

### 7.2. Ví dụ Python với pytest

Nếu repo có `requirements.txt` chứa `pytest` và các dependency cần thiết:

~~~yaml
image: python:3.12-slim

pipelines:
  default:
    - step:
        name: Python tests
        script:
          - python -m pip install --no-cache-dir -r requirements.txt
          - python -m pytest -q
~~~

Cài dependency ở mỗi run có thể làm build chậm; những bài sau có thể học caches, artifacts và tối ưu image. Không gọi `pytest` nếu repository chưa có test; một pipeline xanh khi chưa có kiểm tra có thể không cung cấp nhiều giá trị.

### 7.3. Vì sao không viết lệnh deploy trong bài đầu?

Đưa ngay `docker push`, `kubectl apply` hoặc lệnh cập nhật cloud vào `default` sẽ khiến **mỗi push** lên một số branch có thể tác động hệ thống ngoài mong muốn. CI đầu tiên nên chỉ **đọc mã, kiểm tra và test**.

Khi nhóm cần CD, phải thiết kế thêm:

- Branch/tag và điều kiện trigger phù hợp.
- Deployment environments, permissions và approvals.
- Secure variables, OIDC hoặc phương pháp cấp quyền ngắn hạn.
- Image, artifact, registry, runner, network và rollback.
- Code review và merge checks cho cấu hình CI/CD.

## 8. Bảo mật từ pipeline đầu tiên

### 8.1. YAML trong repository là mã thực thi

Người có quyền sửa `bitbucket-pipelines.yml` có thể thay đổi các lệnh CI. Nếu pipeline có quyền đọc secret, người đó có thể cố viết lệnh để lộ dữ liệu. Vì vậy:

1. Bảo vệ nhánh tích hợp bằng branch restrictions khi phù hợp.
2. Đưa thay đổi YAML qua pull request, review bởi maintainer/DevOps.
3. Giới hạn ai được sửa YAML và ai được merge.
4. Dùng merge checks để kiểm soát build, approvals và task khi gói/chính sách cho phép.
5. Không cho workflow thử nghiệm tự có credential production.

### 8.2. Variables và secured variables

Bitbucket Pipelines hỗ trợ biến môi trường ở nhiều cấp:

| Cấp biến | Cách quản lý phổ biến | Dùng cho |
| --- | --- | --- |
| **Workspace variables** | Workspace settings → Pipelines → Workspace variables | Giá trị dùng chung nhiều repository |
| **Repository variables** | Repository settings → Pipelines → Repository variables | Cấu hình riêng một repository |
| **Deployment variables** | Repository settings → Pipelines → Deployments | Bí mật/cấu hình theo test, staging, production |
| **Default variables** | Bitbucket cung cấp cho run | Branch, commit, workspace, build number |

Các biến nhạy cảm cần đánh dấu **Secured** khi được tạo. Bitbucket hỗ trợ che giá trị trong log, nhưng **masking không phải biện pháp ngăn mọi kiểu rò rỉ**. Không dùng lệnh như `env`, `printenv` hoặc `set -x` để dump môi trường chứa bí mật. Không đưa secret vào YAML, Git history, artifact hoặc comment trên PR.

Trong ví dụ đầu tiên chỉ dùng biến dựng sẵn `BITBUCKET_BRANCH`, **không tạo API token hoặc SSH key**. Nếu một người mới hỏi token để chạy `echo`/`test`, họ có thể đang nhầm quyền Git với credential trong build.

### 8.3. Pipelines, PR và môi trường đáng tin cậy

- Source code và YAML của PR có thể chưa được review, nên không cho chạy deployment production chỉ từ build PR.
- Tách quyền chạy test và quyền deploy.
- Chọn image từ nguồn tin cậy; với pipeline quan trọng cân nhắc pin image bằng digest để hạn chế thay đổi ngoài ý muốn.
- Không cho container hoặc self-hosted runner có đặc quyền không cần thiết.
- Review thay đổi liên quan `bitbucket-pipelines.yml` như thay đổi mã có ảnh hưởng bảo mật.

### 8.4. Hạn mức và hành vi tài nguyên

Pipelines dùng build minutes và có giới hạn run song song, thời gian step, artifact, storage tùy gói. Không suy ra một build xanh đồng nghĩa không tốn tài nguyên. Khi debug, tránh chạy lại liên tục; kiểm tra log trước khi quyết định rerun.

## 9. Kết nối với pull request và merge checks

Một pipeline CI đầu tiên chỉ là **bằng chứng kiểm tra tự động**. Trong quy trình nhóm:

1. Developer tạo branch, commit mã và YAML.
2. Bitbucket chạy kiểm tra nếu trigger khớp.
3. Người được giao review mở PR, xem diff và trạng thái build.
4. Nếu build Failed, tác giả sửa lỗi rồi push commit mới.
5. Nếu build Successful, reviewer vẫn kiểm tra logic/bảo mật.
6. Người có quyền merge chỉ hợp nhất khi merge checks và branch restrictions phù hợp đã thỏa.

Ví dụ ma trận nghiệm thu:

| Trạng thái | Có thể merge ngay? | Lý do |
| --- | --- | --- |
| YAML parse lỗi | **Không nên** | Chưa chứng minh job CI chạy được |
| Pipeline Failed | **Không nên** | Test/kiểm tra tự động đang thất bại |
| Pipeline Successful nhưng chưa review | **Không nên** | Chưa có phê duyệt con người |
| Pipeline Successful và review xong | **Còn tùy chính sách** | Cần đủ approvals, tasks, quyền merge và checks thực sự được enforce |
| Không có build vì chưa bật Pipelines | **Không nên coi là pass** | Vắng trạng thái build khác với build thành công |

Atlassian phân biệt merge checks được đề xuất với checks **bắt buộc/enforced** tùy gói và cài đặt, trong đó nhiều khả năng enforce thuộc **Bitbucket Cloud Premium**. Chỉ thêm reviewer hoặc pipeline không tự động chặn merge; quản trị viên phải cấu hình bảo vệ nhánh phù hợp.

## 10. Khắc phục sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy mục **Pipelines** | Thiếu quyền, đang xem sai repository hoặc giao diện khác | Xác nhận Bitbucket Cloud, repository và vai trò; kiểm tra Repository settings |
| Pipelines hiển thị chưa được bật | Feature toggle đang tắt | Người có quyền bật tại Repository settings → Pipelines → Settings |
| Bật rồi nhưng chưa có run | Chưa commit YAML, file sai chỗ, chưa có sự kiện kích hoạt | Kiểm tra Source root và branch; thử Run pipeline trên sandbox |
| `bitbucket-pipelines.yml` không được nhận | Sai tên, sai đuôi, không ở root hoặc không nằm trong revision đang chạy | Kiểm tra tên chính xác, commit hash và branch |
| `YAML parse error` | Dùng Tab, thụt dòng sai, dấu `:` gây hiểu thành mapping | Dùng spaces, validator/schema, xem dòng báo lỗi |
| `script must be a list` | `script` không có danh sách lệnh đúng cấu trúc | Viết `script:` rồi các dòng `- command` thụt vào |
| `test -s README.md` báo lỗi | README không tồn tại/rỗng trong branch đang chạy | Mở Source của branch/commit và kiểm tra tệp |
| `command not found` | Image không có tool hoặc sai path | Chọn image có runtime cần thiết hoặc cài dependency phù hợp |
| `npm ci` thất bại | Thiếu lockfile, dependency hoặc sai Node image | Kiểm tra package-lock, package.json và log cài đặt |
| Build không chạy khi push | Trigger không khớp, `[skip ci]`, nhiều commits/refs trong push hoặc Pipelines tắt | Kiểm tra YAML của HEAD và trang Pipelines |
| Có hai build cho một PR | `default`/`branches` và `pull-requests` cùng khớp | Đọc thiết kế trigger, chỉ giữ run cần thiết |
| Không thể chạy thủ công | Thiếu Write hoặc quota/policy | Nhờ owner kiểm tra quyền và hạn mức |
| Pipeline Pending quá lâu | Đợi môi trường hoặc runner tương thích | Xem queue và runner labels nếu dùng self-hosted |
| Build Failed với credential | Bí mật thiếu, scope sai hoặc môi trường không cấp | Kiểm tra secure variable và quyền, không in giá trị secret |
| Step bị dừng do hết hạn mức | Hết build minutes hoặc giới hạn gói | Kiểm tra usage/billing với workspace admin |
| PR không hiển thị status mong đợi | Run chưa chạy, khác commit hoặc config checks | Đối chiếu branch, commit hash và trạng thái hiện tại |

**Quy trình debug ngắn:**

~~~text
1. Đúng repo / branch / commit?
2. Pipelines đã ENABLED?
3. YAML có ở ROOT và tên chính xác?
4. Trigger của YAML trên commit đó có khớp?
5. YAML hợp lệ và step/image đúng?
6. Mở Pipelines → run → step → log.
7. Lệnh nào exit khác 0?
8. Sửa tối thiểu, commit lên branch, xem run mới.
~~~

Không thử khắc phục bằng cách tắt merge checks, bật quyền Admin rộng hoặc thêm secret production. Đó là cách che giấu triệu chứng thay vì sửa lỗi CI.

## 11. Bài thực hành A — Chạy pipeline đầu tiên thành công

### 11.1. Chuẩn bị

Cần một repository **sandbox** có `README.md` chứa vài dòng văn bản, quyền Write, Pipelines đã được cho phép và branch `feature/first-pipeline`. Nếu chưa có repo/permission, dùng phần này như bài đọc quy trình thay vì tác động môi trường production.

### 11.2. Các bước

1. Mở repository và xác nhận đúng workspace/repository.
2. Bật Pipelines qua wizard hoặc Repository settings theo mục 3.
3. Tạo/chuyển sang `feature/first-pipeline`.
4. Tạo `bitbucket-pipelines.yml` ở root và dán YAML tối thiểu ở mục 4.2.
5. Xem diff, ghi commit message `ci: add first Bitbucket pipeline`, rồi commit/push.
6. Vào **Pipelines**; kiểm tra có run cho branch tương ứng.
7. Nếu cần, chọn **Run pipeline → Branch → default → Run**.
8. Mở step `Verify README` và đọc log.
9. Xác nhận lệnh `test -s README.md` hoàn thành và run **Successful**.
10. Ghi lại link run/commit vào sổ học tập nội bộ, không công khai URL private repo.

### 11.3. Bằng chứng nghiệm thu

| Bằng chứng | Điều mong đợi |
| --- | --- |
| Feature toggle | Pipelines đang bật trên đúng repository |
| Tệp YAML | Nằm ở root, tên đúng, được commit |
| Branch | Run từ `feature/first-pipeline`, không sửa trực tiếp nhánh sản phẩm |
| Image | Container Alpine khởi động được |
| Step | `Verify README` xuất hiện trên trang run |
| Log | Có hai thông điệp `Hello`/`README exists` |
| Exit code | Các lệnh hoàn thành không báo lỗi |
| Trạng thái | **Successful** |
| Bảo mật | Không xuất hiện token, mật khẩu hay lệnh deploy |

## 12. Bài thực hành B — Cố tình tạo lỗi để học đọc log

**Chỉ làm trên sandbox.** Sau khi có run xanh:

1. Trên branch thực hành, đổi lệnh `test -s README.md` thành `test -s DOES_NOT_EXIST.md`.
2. Commit message `ci: practice reading failed build`.
3. Push lên branch và mở run mới.
4. Tìm dòng `test -s DOES_NOT_EXIST.md` trong log.
5. Xác nhận run **Failed** vì file không tồn tại.
6. Sửa YAML trở lại `test -s README.md`, commit `ci: restore working README check`.
7. Push và xác nhận run tiếp theo **Successful**.

Qua bài này, người học thấy rõ:

- YAML có thể **hợp lệ** nhưng script vẫn thất bại.
- Pipeline báo Failed không nhất thiết là lỗi hạ tầng.
- Tác giả cần sửa source hoặc cấu hình rồi chạy lại kiểm tra.
- Một **run xanh mới** là bằng chứng chính xác hơn việc cho rằng run cũ tự được sửa.

Không cố tình tạo lỗi trên repository có deployment pipeline chạy tự động sau test hoặc trên nhánh phát hành.

## 13. Tình huống thảo luận

### Tình huống 1 — YAML có trong PR nhưng không có build

Lan thêm `bitbucket-pipelines.yml` vào branch mới và mở PR. Reviewer không thấy pipeline.

Các câu hỏi cần kiểm tra:

1. Pipelines đã bật trên repository chưa?
2. File nằm ở root của source branch và đã được commit chưa?
3. Có cấu hình trigger `default` hoặc `branches` phù hợp không?
4. Commit có `[skip ci]` không?
5. Run có đang Pending, bị quota hạn chế hoặc không được trigger do quy định push không?

**Kết luận:** Không đánh giá PR là “CI passed” khi không có build; phải xác minh nguyên nhân vắng trạng thái.

### Tình huống 2 — Test xanh nhưng có lỗi bảo mật

Một PR sửa `bitbucket-pipelines.yml` để tải mã từ URL bên ngoài rồi chạy shell script. Các test hiện tại vẫn xanh.

**Phân tích:** Run xanh không chứng minh script mới an toàn. Cần reviewer DevOps/Security đánh giá nguồn, quyền của container, secrets, runner, network và có tuân thủ chính sách công ty không.

### Tình huống 3 — Hai pipeline chạy khi tạo PR

Repository có `default` và `pull-requests`. Sau khi developer push commit vào PR, hai runs xuất hiện.

**Phân tích:** Hai loại trigger có thể cùng được kích hoạt. Cần xác định mục đích của từng run và tối ưu YAML; không tự kết luận Bitbucket bị lỗi hay tắt hết CI để tiết kiệm minutes.

### Tình huống 4 — Đổi image làm build hỏng

Một nhóm thay `image: alpine:3.22` bằng image không có `sh` hoặc không có công cụ của script.

**Phân tích:** Container build bắt buộc có runtime/công cụ phù hợp. Image lựa chọn phải tương thích với script; ưu tiên image tin cậy, pin version và review khi cập nhật.

## 14. Câu hỏi tự kiểm tra

1. Bitbucket Pipelines khác webhook và self-hosted runner ở điểm nào?
2. Vì sao `bitbucket-pipelines.yml` phải nằm ở root repository?
3. Nếu chỉ bật Pipelines trong settings nhưng chưa có YAML, điều gì còn thiếu?
4. Trong YAML tối thiểu, `image`, `default`, `step` và `script` làm nhiệm vụ gì?
5. Tại sao Tab indent có thể khiến YAML không được chấp nhận?
6. `default` chạy trên các branch nào, và vì sao không tự chạy cho tag push?
7. Cấu hình `pull-requests` có thể tạo run trùng với `default` như thế nào?
8. Tại sao lệnh `test -s README.md` là bài kiểm tra thật chứ không chỉ là lệnh hiển thị?
9. Làm sao xác định một pipeline Failed do YAML parse hay do script exit code?
10. Trong trường hợp nào cần dùng `custom` thay vì `default`?
11. Vì sao không nên đặt API token trong `bitbucket-pipelines.yml`?
12. Run Successful có đảm bảo pull request được quyền merge không? Vì sao?

## 15. Checklist hoàn thành

- [ ] Tôi đã chọn đúng repository sandbox trong workspace.
- [ ] Tôi hiểu quyền Write/Admin cần thiết cho các thao tác khác nhau.
- [ ] Tôi đã bật Pipelines hoặc hiểu cách bật theo UI hiện tại.
- [ ] Tôi có branch thực hành riêng và file README không rỗng.
- [ ] Tôi đã tạo `bitbucket-pipelines.yml` **ở root** với cấu trúc YAML hợp lệ.
- [ ] Tôi biết ý nghĩa `image`, `default`, `step` và `script`.
- [ ] Tôi biết cách commit/push và mở **Pipelines → run → step → log**.
- [ ] Tôi xác nhận được một run **Successful** trên sandbox.
- [ ] Tôi biết phân biệt default, branches, pull-requests, tags và custom triggers.
- [ ] Tôi đã thực hành hoặc giải thích cách tìm nguyên nhân một run Failed.
- [ ] Tôi biết giới hạn build minutes và không chạy thử không kiểm soát.
- [ ] Tôi không lưu secret trong YAML/log; thay đổi CI quan trọng cần code review.
- [ ] Tôi hiểu Pipelines hỗ trợ review/merge checks nhưng không thay thế đánh giá mã của con người.

## Tài liệu tham khảo chính thức

- [Atlassian Support — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/): giải thích CI/CD tích hợp, Docker container và vị trí file cấu hình.
- [Atlassian Support — Configure your first pipeline](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/): hướng dẫn vào Pipelines, chọn template hoặc Start from scratch và chỉnh YAML.
- [Atlassian Support — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): bảng tham chiếu keys và cấu trúc YAML.
- [Atlassian Support — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `step`, `script`, image, caches, services, artifacts và các tùy chọn build.
- [Atlassian Support — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): default/branches/pull-requests/tags/custom và hành vi trigger.
- [Atlassian Support — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): cách chạy pipeline thủ công và custom trigger.
- [Atlassian Support — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): đọc trạng thái run và logs theo step.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): biến tích hợp, repository/workspace/deployment variables và secured variables.
- [Atlassian Support — Limitations of Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/): build minutes, tài nguyên, concurrency và giới hạn push.
- [Atlassian Support — Troubleshooting Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-pipelines/): danh mục lỗi CI/CD thường gặp.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): kết nối trạng thái build với điều kiện review và merge.

> **Ghi nhớ:** **Bật Pipelines → tạo `bitbucket-pipelines.yml` tại root → commit trên branch được phép → xem run và log → xác minh Successful → mở PR/review khi cần.** Hãy bắt đầu bằng một kiểm tra an toàn, nhỏ và có thể lặp lại trước khi thêm dependency, secrets, runners hoặc triển khai thật.
