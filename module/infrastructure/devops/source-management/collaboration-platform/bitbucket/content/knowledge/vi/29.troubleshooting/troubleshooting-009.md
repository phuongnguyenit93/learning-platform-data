# Chẩn đoán pipeline không kích hoạt hoặc sai cấu hình YAML

Một nhóm phát triển push commit lên Bitbucket nhưng không thấy pipeline xuất hiện; hoặc pipeline có xuất hiện nhưng báo lỗi cấu hình ngay khi khởi chạy. Hai hiện tượng này có thể trông giống nhau, nhưng cách điều tra khác nhau. Nếu pipeline không được tạo, cần kiểm tra sự kiện push, file cấu hình trên chính branch vừa cập nhật, trigger và các giới hạn của dịch vụ. Nếu pipeline đã được tạo nhưng không chạy được step, cần đọc lỗi YAML, image, runner, biến môi trường và log của step.

Bitbucket Pipelines đọc cấu hình từ file **`bitbucket-pipelines.yml` ở thư mục gốc repository**. File phải tồn tại trên branch liên quan tới sự kiện và có định nghĩa pipeline phù hợp với branch, pull request, tag hoặc trigger đã xảy ra. Một file đúng trên `main` không tự động có mặt hoặc có hiệu lực trên mọi branch khác.

Bài thuộc chương **Xử lý sự cố** của mô-đun **COLLABORATION_BITBUCKET**. Mô-đun học cách cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật. Nội dung tập trung vào **Bitbucket Cloud Pipelines**. Bitbucket Data Center/Server có mô hình Integrated CI/CD kết nối Bamboo, Jenkins hoặc CI server khác; không dùng `bitbucket-pipelines.yml` để cấu hình một Pipelines service tích hợp sẵn như Cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt pipeline không được trigger với pipeline đã trigger nhưng step không chạy.
2. Xác nhận Bitbucket Pipelines đã được bật ở repository.
3. Kiểm tra đúng file YAML trên đúng branch và đúng thư mục gốc.
4. Đọc cấu trúc `pipelines`, `default`, `branches`, `pull-requests`, `tags` và `custom`.
5. Phân biệt pipeline tự động, manual step, custom pipeline và scheduled pipeline.
6. Phát hiện lỗi tên branch sai chữ hoa/thường hoặc pattern không match.
7. Kiểm tra YAML indentation, tabs, list, mapping, anchor và các khóa cấu hình.
8. Hiểu các điều kiện khiến một push không tạo build: `skip ci`, nhiều refs, nhiều commits và webhook payload quá lớn.
9. Chẩn đoán pipeline cho pull request và tag.
10. Kiểm tra điều kiện nâng cao bằng `triggers` và `condition`.
11. Phân biệt lỗi trigger với runner không sẵn sàng hoặc thiếu label.
12. Sử dụng log, UI validator, manual run và sandbox để khoanh vùng lỗi.
13. Xử lý sự cố theo trình tự có bằng chứng, không sửa nhiều phần YAML cùng lúc.
14. Phân biệt Bitbucket Cloud Pipelines với CI/CD integration của Data Center.

## 2. Phân biệt ba trạng thái sự cố

| Trạng thái | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| **Không có pipeline run** | Commit đã push nhưng trang Pipelines không có build tương ứng. | Repository setting, file YAML trên branch, trigger match, commit message, push event và giới hạn dịch vụ. |
| **Có run nhưng cấu hình không hợp lệ** | Build xuất hiện rồi dừng ở bước parse/validate, thường có lỗi YAML hoặc cấu trúc pipeline. | Dòng lỗi, indentation, tên property, schema và branch config. |
| **Có run, step chờ hoặc thất bại** | Pipeline đã được tạo nhưng step pending, queued hoặc failed. | Runner labels/online state, image, script, permissions, secrets, service containers và runtime logs. |

**Đừng bắt đầu bằng việc sửa script build khi chưa biết pipeline đã được tạo hay chưa.** Nếu không có run, lỗi có thể nằm ở trigger/file location. Nếu có run nhưng step đỏ, trigger đã hoạt động và cần điều tra giai đoạn thực thi.

## 3. Xác nhận đúng sản phẩm và bật Pipelines

### 3.1. Bitbucket Cloud

Bitbucket Pipelines là dịch vụ CI/CD tích hợp trong Bitbucket Cloud. Trước khi đọc YAML, xác nhận:

1. Repository đang nằm trên `bitbucket.org` và là Bitbucket Cloud.
2. Repository có quyền truy cập Pipelines phù hợp.
3. Pipelines đã được bật trong **Repository settings → Pipelines → Settings**.
4. Repository có file cấu hình `bitbucket-pipelines.yml`.
5. Workspace/repository còn đáp ứng giới hạn build minutes, concurrency và plan.

Nếu Pipelines bị tắt, một file YAML hợp lệ cũng không tạo build tự động.

### 3.2. Bitbucket Data Center/Server

Bitbucket Data Center là Git server có thể tích hợp CI/CD với Bamboo hoặc Jenkins qua Integrated CI/CD và Application Links. CI server bên ngoài có thể gửi build status về Bitbucket qua API. Nếu đang dùng Data Center, kiểm tra:

- Application Link giữa Bitbucket và Bamboo/Jenkins.
- Plugin tích hợp và phiên bản CI server.
- Webhook hoặc plugin trigger của CI server.
- Cấu hình job/pipeline ở Bamboo/Jenkins.
- Quyền đọc repository của CI service account.

`bitbucket-pipelines.yml` là cấu hình của Bitbucket Cloud Pipelines. Đừng tìm menu Enable Pipelines hoặc áp dụng trigger syntax của Cloud cho một instance Data Center.

## 4. Xác định đúng repository, branch và commit

### 4.1. Xác nhận commit đã tới remote

Chạy các lệnh chỉ đọc tại local:

```bash
git remote -v
git branch --show-current
git status -sb
git log -1 --oneline --decorate
git ls-remote --heads origin
```

Xác minh:

- Push có thành công không?
- Remote URL có đúng workspace/repository không?
- Commit SHA có xuất hiện trên Bitbucket không?
- Commit được push lên branch nào?
- Có push nhiều branch/tag cùng lúc không?

Nếu commit chưa tới remote, đây là lỗi Git/network/authentication; Pipelines chưa có sự kiện push hợp lệ để xử lý.

### 4.2. Xác nhận file YAML trên branch vừa push

Trong Bitbucket Cloud:

1. Mở repository → **Source**.
2. Dùng branch selector chọn đúng branch nhận commit.
3. Tìm file `bitbucket-pipelines.yml` ở thư mục gốc.
4. Mở file và xác nhận nội dung ở commit mới nhất.
5. Kiểm tra tên file chính xác, gồm cả dấu gạch nối và phần mở rộng.

File có trên `main` nhưng không có trên `feature/login` không đảm bảo pipeline của `feature/login` chạy. Atlassian yêu cầu kiểm tra file ở chính branch nhận push vì cấu hình được đọc theo branch đó.

### 4.3. Tên branch phân biệt chữ hoa và chữ thường

Git branch names có phân biệt hoa/thường. Tên branch trong YAML cũng phải match chính xác:

| Branch thực tế | Pattern YAML | Kết quả |
| --- | --- | --- |
| `feature/login` | `feature/*` | Match. |
| `Feature/login` | `feature/*` | Không match theo case. |
| `release/2.1` | `release/*` | Match. |
| `Release/2.1` | `release/*` | Không match theo case. |

Nếu YAML có key `main` nhưng branch thật là `Main`, pipeline branch-specific có thể không được trigger. Sửa tên trong YAML hoặc đổi branch theo quy ước của nhóm; sau đó kiểm tra lại file trên branch đó.

## 5. Hiểu cấu trúc pipeline triggers

Bitbucket Cloud dùng các selector trong khóa gốc `pipelines`. Mỗi selector phục vụ một loại sự kiện:

| Selector | Khi nào chạy? | Lưu ý |
| --- | --- | --- |
| `default` | Push commit lên branch không có branch-specific definition. | Không áp dụng cho tag push. |
| `branches` | Push/merge tạo commit vào branch khớp tên hoặc pattern. | Branch-specific pipeline thay thế default cho branch match. |
| `pull-requests` | Pull request được tạo/cập nhật và khớp pattern. | Không đồng nghĩa với pipeline chạy khi push branch thường. |
| `tags` | Push tag khớp pattern. | Tag trigger có selector riêng. |
| `custom` | Chạy thủ công hoặc theo lịch. | Custom pipeline không tự chạy theo push branch. |

### 5.1. Ví dụ cấu hình cơ bản

Ví dụ sau có default build, pipeline riêng cho `main`, pipeline cho feature branches, PR pipeline, tag pipeline và một custom pipeline:

```yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Build and test
        script:
          - echo "Build and test on unmatched branches"

  branches:
    main:
      - step:
          name: Build main
          script:
            - echo "Build main branch"
    "feature/*":
      - step:
          name: Test feature
          script:
            - echo "Test feature branch"

  pull-requests:
    "**":
      - step:
          name: Validate pull request
          script:
            - echo "Validate PR"

  tags:
    "v*":
      - step:
          name: Release tag
          script:
            - echo "Build release tag"

  custom:
    manual-smoke-test:
      - step:
          name: Manual smoke test
          script:
            - echo "Run smoke test"
```

Đây là cấu hình minh họa để giải thích selector. Khi dùng trong repository thật, thay image, script và branch patterns theo project; không đưa secret vào file YAML.

### 5.2. `default` không phải lúc nào cũng chạy

`default` chạy trên branch không có definition riêng trong `branches`. Ví dụ nếu có:

```yaml
pipelines:
  default:
    - step:
        script:
          - echo "Default"
  branches:
    main:
      - step:
          script:
            - echo "Main only"
```

Push vào `main` chạy cấu hình riêng của `main`, không chạy cả hai cấu hình theo cách cộng dồn. Push vào branch `feature/demo` không match branch-specific key thì dùng `default`.

### 5.3. Pipeline branch-specific thay thế default

Một nhầm lẫn thường gặp là nghĩ `default` luôn chạy trước rồi đến `branches`. Trong thực tế, khi branch có definition riêng, branch pipeline được chọn cho branch đó. Nếu cần cả build chung và bước riêng, khai báo đầy đủ các step cần thiết trong pipeline branch-specific hoặc dùng YAML anchors/definitions để tái sử dụng.

### 5.4. Pull request pipeline

`branches` phản ứng với commit push vào branch; `pull-requests` phản ứng với sự kiện PR. Nếu nhóm muốn test khi PR được tạo hoặc cập nhật, cần selector `pull-requests` tương ứng. Không nên chỉ khai báo `branches: main` rồi mong pipeline PR chạy theo selector này trước khi merge.

### 5.5. Tags pipeline

Tag là Git ref riêng. Nếu release workflow chỉ được khai báo trong `branches`, push tag `v1.2.0` không tự động chạy workflow đó. Dùng `tags` với pattern tương ứng và xác nhận tag được push lên remote.

## 6. Custom, manual và scheduled pipelines

### 6.1. Custom pipeline chỉ chạy khi được gọi

Pipeline đặt dưới `custom` không tự chạy khi có commit push vào branch. Đây là thiết kế dành cho các tác vụ chỉ cần chạy theo yêu cầu, ví dụ smoke test, deploy có phê duyệt hoặc tạo release:

```yaml
pipelines:
  custom:
    deploy-staging:
      - step:
          name: Deploy staging
          script:
            - ./deploy-staging.sh
```

Nếu chỉ có `custom` và nhóm chờ build tự chạy sau push, sẽ không có pipeline run. Vào trang Pipelines và chọn Run pipeline, hoặc dùng schedule nếu đó là mục tiêu.

### 6.2. Manual step khác custom pipeline

`trigger: manual` đánh dấu một step trong pipeline đã được trigger. Pipeline vẫn cần một step đầu tiên tự động; step đầu tiên không thể là manual. Ví dụ:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build
          script:
            - ./build.sh
      - step:
          name: Deploy production
          trigger: manual
          script:
            - ./deploy-production.sh
```

Ở ví dụ này, push vào `main` tạo pipeline và chạy Build; Deploy production chờ người dùng bấm Run. Nếu muốn toàn bộ pipeline chỉ chạy thủ công, khai báo trong `custom`.

### 6.3. Scheduled pipeline

Schedule có thể chạy pipeline theo giờ/ngày/tuần. Pipeline được schedule phải tồn tại trong file YAML của branch được chọn; lịch chạy dùng HEAD commit của branch đó. Nếu branch được schedule không có custom pipeline cùng tên, schedule không có cấu hình hợp lệ để gọi.

Khi điều tra scheduled pipeline không chạy, kiểm tra:

- Schedule còn tồn tại và đang bật không?
- Đúng branch và custom pipeline đã chọn chưa?
- YAML ở branch đó có tên pipeline tương ứng không?
- Múi giờ hiển thị và UTC scheduling có được hiểu đúng không?

## 7. Điều kiện nâng cao bằng `triggers` và `condition`

Bitbucket Cloud còn hỗ trợ khóa gốc `triggers` để dùng điều kiện logic gọi một hoặc nhiều custom pipelines từ một sự kiện. Đây là cú pháp nâng cao, khác với selector `branches` hoặc `pull-requests` truyền thống.

Ví dụ:

```yaml
pipelines:
  custom:
    pr-main-validation:
      - step:
          name: Validate PR to main
          script:
            - echo "Validate PR source branch"

triggers:
  pullrequest-push:
    - condition: BITBUCKET_PR_DESTINATION_BRANCH == "main"
      pipelines:
        - pr-main-validation
```

Các điểm cần nhớ:

- `triggers` là property ở root YAML.
- Chỉ pipeline được định nghĩa dưới `custom` mới được tham chiếu trong `triggers`.
- Tên trong `pipelines` phải khớp chính xác với custom pipeline key.
- Condition dùng biến như `BITBUCKET_BRANCH`, `BITBUCKET_TAG`, `BITBUCKET_PR_DESTINATION_BRANCH` và các workspace/repository variables không secure.
- Biến và string literal phân biệt hoa/thường; biến phải viết đúng tên, string phải đặt trong dấu nháy.
- Condition sai cú pháp hoặc dùng nhầm biến có thể làm logic không match.

Khi dùng trigger syntax mới, trước hết kiểm tra selector event, biến được phép dùng cho event đó và condition result theo tài liệu hiện hành. Không nhầm `triggers` với `pipelines: custom`: một bên mô tả sự kiện/điều kiện, bên kia định nghĩa pipeline được gọi.

## 8. Kiểm tra YAML sai cú pháp hoặc sai cấu trúc

### 8.1. YAML dùng spaces, không dùng tabs

YAML yêu cầu indentation nhất quán bằng spaces. Tab indentation có thể làm parser báo lỗi như `found character that cannot start any token` hoặc lỗi parse tại dòng có script. Dùng 2 spaces cho mỗi cấp là quy ước dễ đọc:

```yaml
pipelines:
  default:
    - step:
        name: Test
        script:
          - echo "hello"
```

Không trộn tab và spaces. Nếu editor tự chèn tab, chuyển cấu hình indent sang spaces và thay các tab đầu dòng bằng spaces.

### 8.2. Kiểm tra đúng cấp lồng nhau

Những cấu trúc sau phải nằm đúng cấp:

- `pipelines` là key gốc.
- `default`, `branches`, `pull-requests`, `tags` và `custom` nằm dưới `pipelines`.
- Tên branch/tag/pipeline nằm dưới selector tương ứng.
- `step` nằm trong danh sách pipeline.
- `script` là danh sách lệnh bên trong step.

Ví dụ sai do đặt `default` ngang cấp với `pipelines`:

```yaml
pipelines:
default:
  - step:
      script:
        - echo "wrong indentation"
```

Ví dụ đúng:

```yaml
pipelines:
  default:
    - step:
        script:
          - echo "correct indentation"
```

### 8.3. Script phải là danh sách lệnh

Khai báo `script` dưới dạng sequence:

```yaml
script:
  - npm ci
  - npm test
  - npm run build
```

Không viết một chuỗi nhiều dòng trực tiếp thay cho danh sách command. Nếu script phức tạp, lưu vào file shell trong repository và gọi file đó từ pipeline. Điều này dễ test local, dễ review và giảm lỗi quote/indent.

### 8.4. Quote các giá trị có ký tự đặc biệt

YAML có cú pháp riêng cho các ký tự như dấu hai chấm, dấu thăng, ampersand, dấu sao, ngoặc nhọn và ngoặc vuông. Khi command hoặc tên branch có ký tự dễ bị parser hiểu nhầm, đặt chuỗi trong quotes phù hợp:

```yaml
pipelines:
  branches:
    "feature/*":
      - step:
          script:
            - 'echo "Build feature branch"'
            - 'echo "Result: success"'
```

Nếu command chứa nhiều loại quote, dấu hai chấm hoặc biểu thức shell dài, chuyển command vào script file thay vì cố nhồi vào YAML.

### 8.5. Kiểm tra YAML anchors và aliases

YAML anchors (ký hiệu & đặt tên) và aliases (ký hiệu * tham chiếu) giúp tái sử dụng cấu hình:

```yaml
definitions:
  steps:
    - step: &build-test
        name: Build and test
        script:
          - npm ci
          - npm test

pipelines:
  branches:
    develop:
      - step: *build-test
    main:
      - step: *build-test
```

Lỗi thường gặp:

- Anchor chưa được định nghĩa trước khi alias sử dụng.
- Alias gõ sai tên.
- Indentation trong block được anchor không đúng.
- Dùng ký tự không hợp lệ trong tên anchor/alias.
- Override bằng merge key YAML sai cấu trúc.

Nếu YAML lỗi sau khi thêm anchor, tạm thay alias bằng một step đầy đủ để xác định lỗi nằm ở anchor hay phần cấu hình khác. Sau khi chạy được, đưa anchor trở lại và kiểm tra từng phần.

### 8.6. Tránh cấu hình trùng và khóa đặt sai chỗ

Kiểm tra:

- Chỉ có một mapping `pipelines` ở root.
- Không đặt `branches` bên trong `default` hoặc bên trong `step`.
- `triggers` nếu dùng phải ở root, cùng cấp với `pipelines`.
- `definitions` phải nằm ở root, không lồng vào một branch.
- `image`, `options`, `clone`, `definitions` và `pipelines` đặt đúng vị trí theo configuration reference.
- Pipeline name được gọi trong `triggers` phải tồn tại dưới `custom`.

YAML parser có thể đọc được file nhưng cấu trúc vẫn không hợp lệ theo Bitbucket Pipelines schema. Vì vậy, YAML syntax check không thay thế validator của Bitbucket.

### 8.7. Cách kiểm tra lỗi YAML

1. Mở trang Pipelines/Run của repository và xem thông báo validation.
2. Đọc dòng và cột được nêu trong lỗi.
3. Mở đúng phiên bản YAML trên branch gây lỗi.
4. Kiểm tra indentation trước/sau dòng báo lỗi.
5. Xác minh property nằm đúng parent và đúng kiểu dữ liệu.
6. Tạm rút gọn file thành pipeline tối thiểu có một step.
7. Thêm lại từng phần để tìm cấu hình gây lỗi.

Một YAML linter tổng quát có thể phát hiện syntax error nhưng không hiểu đầy đủ Bitbucket-specific schema. Chạy cấu hình qua Bitbucket validator/editor sau khi lint để xác minh các key và cấu trúc được sản phẩm hỗ trợ.

## 9. Những nguyên nhân khiến push không tạo pipeline

Atlassian liệt kê một số nguyên nhân cụ thể cho trường hợp commit đã push nhưng không có build:

### 9.1. Branch không có definition phù hợp

Kiểm tra file YAML trên branch và selector có match tên branch không. Một lỗi chính tả nhỏ hoặc khác chữ hoa/thường có thể khiến branch không match.

Nếu muốn mọi branch đều có build, có thể dùng `default`. Nếu chỉ muốn một nhóm branch, thêm pattern rõ ràng trong `branches`.

### 9.2. Push nhiều hơn năm refs

Bitbucket Cloud không trigger pipeline cho một push chứa **nhiều hơn 5 refs** (branches, tags hoặc bookmarks). Nếu lệnh push gửi nhiều ref cùng lúc, chia thành các lần push nhỏ hơn, tối đa 5 refs mỗi lần.

Xem output của lệnh push và danh sách refs thực sự được gửi; đừng chỉ đếm số commit. Một push nhiều branch/tag có thể vượt giới hạn dù mỗi branch chỉ có một commit.

### 9.3. Push nhiều commits trong cùng một lần

Khi một lần push chứa nhiều commit trên cùng branch, Pipelines mặc định chỉ trigger build cho **HEAD commit của lần push đó**. Không có build riêng cho từng commit ở giữa.

Nếu cần kiểm tra một commit cũ, chọn commit trên trang Commits và dùng Run pipeline cho commit đó. Nếu workflow bắt buộc một build cho từng commit, đẩy commits thành từng lần push riêng theo quy trình của nhóm.

### 9.4. Commit message chứa [skip ci] hoặc [ci skip]

Hai nhãn này được Bitbucket Cloud nhận diện để bỏ qua automatic pipeline:

```text
Update generated API client [skip ci]
```

Theo KB của Atlassian, nhãn phải xuất hiện trong **200 ký tự đầu tiên** của commit message. Các biến thể như [skip-ci] không phải nhãn tương đương. Skip CI chỉ bỏ qua automatic trigger; người dùng vẫn có thể chạy pipeline thủ công.

Trước khi bỏ nhãn hoặc tạo commit mới, kiểm tra vì sao người tạo commit muốn skip build. Đừng tự động xóa skip label khỏi mọi commit; có thể nhóm cố ý không chạy CI cho thay đổi được sinh tự động.

### 9.5. Webhook payload lớn hơn 256 KB

Automatic pipeline builds được trigger bởi push webhook. Payload webhook có giới hạn **256 KB**. Nếu payload vượt giới hạn, webhook và pipeline có thể không được trigger.

Atlassian ghi nhận nguyên nhân có thể là commit messages quá lớn hoặc PR description lớn đối với pull-request builds. Hiện khách hàng không có cách trực tiếp xem chính xác kích thước payload; Atlassian Support có thể hỗ trợ xác minh.

Nếu nghi ngờ payload:

- Kiểm tra commit message và PR description có nội dung quá lớn bất thường không.
- Giảm nội dung không cần thiết theo quy trình quản lý commit/PR của nhóm.
- Thử push nhỏ hơn trong sandbox.
- Nếu vẫn nghi ngờ, mở ticket Atlassian Support kèm repository, commit và thời điểm sự kiện.

## 10. Kiểm tra trigger theo từng loại sự kiện

| Sự kiện | Cấu hình cần có | Nguyên nhân không chạy thường gặp |
| --- | --- | --- |
| Push branch | `default` hoặc `branches` match branch. | YAML không có trên branch, pattern/case không match, skip CI. |
| Pull request create/update | `pull-requests` match source branch hoặc `triggers` event phù hợp. | Chỉ khai báo branch pipeline; PR selector/condition sai. |
| Push tag | `tags` match tag name. | Chỉ khai báo `branches`; tag pattern sai. |
| Manual run | Pipeline nằm trong `custom` hoặc cấu hình có thể chạy thủ công. | Pipeline không được khai báo; user thiếu Write permission. |
| Scheduled run | Schedule gọi đúng custom pipeline trên branch có YAML. | Schedule trỏ sai branch hoặc pipeline name không tồn tại. |
| Event condition-based | Root `triggers`, event type, condition và custom pipeline hợp lệ. | Sai event, sai biến hoặc condition không true. |

### 10.1. Pull request không kích hoạt pipeline

Kiểm tra:

1. PR đã được tạo hoặc cập nhật trên đúng repository chưa?
2. File YAML có trên branch mà Bitbucket dùng để đánh giá cấu hình PR không?
3. Có selector `pull-requests` không?
4. Pattern có match source branch không?
5. Nếu dùng `triggers`, event type và condition có đúng không?
6. PR description có quá lớn, khiến webhook payload vượt giới hạn không?

Không dùng `branches` như bằng chứng duy nhất rằng PR event đã được cấu hình.

### 10.2. Tag push không kích hoạt pipeline

Kiểm tra tag đã được push:

```bash
git tag --list
git ls-remote --tags origin
git push origin v1.2.0
```

Sau đó xác minh selector `tags` và pattern. Branch selector không tự thay thế tag selector.

### 10.3. Custom pipeline không tự chạy

Nếu cấu hình chỉ có:

```yaml
pipelines:
  custom:
    security-scan:
      - step:
          script:
            - ./scan.sh
```

thì việc push commit không tạo automatic run cho `security-scan`. Người có quyền Write có thể chọn Run pipeline từ UI; schedule cũng có thể gọi custom pipeline.

## 11. Pipeline được tạo nhưng step không chạy

Khi đã có pipeline run, chuyển sang kiểm tra runner và runtime:

### 11.1. Self-hosted runner không có mặt

Nếu step khai báo `runs-on`, Bitbucket tìm runner online có đủ tất cả labels được yêu cầu. Kiểm tra:

- Runner đã được cài và đăng ký ở đúng workspace/repository chưa?
- Runner đang Online hay Offline?
- Tất cả labels trong YAML có trùng labels trên runner không?
- Runner có tương thích loại step không, ví dụ `linux.shell`, `linux`, `windows` hoặc `macos`?
- Runner có đang bận và step đang queued không?

Nếu không có runner online khớp mọi label, step có thể fail. Nếu tất cả runner khớp đang bận, step có thể chờ đến khi có runner.

### 11.2. Sai loại runner hoặc label

Ví dụ:

```yaml
pipelines:
  default:
    - step:
        name: Run on Linux shell runner
        runs-on:
          - self.hosted
          - linux.shell
        script:
          - ./ci/test.sh
```

Nếu thiếu label `linux.shell`, scheduler có thể hiểu step là Linux Docker step. Khai báo `runs-on` phải phản ánh đúng loại runner và label thực tế.

### 11.3. Phân biệt queued với not triggered

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Không có run | Trigger chưa tạo pipeline. | Quay lại kiểm tra file, selector, push event và limits. |
| Run đang chờ runner | Pipeline đã tạo, runner phù hợp đang bận hoặc chưa có. | Kiểm tra runner online/labels/capacity. |
| Step failed trước script | Lỗi image, runtime, service hoặc cấu hình step. | Xem log khởi tạo step và image. |
| Step failed trong script | Lệnh trả exit code khác 0 hoặc dependency/script lỗi. | Xem command và log của step. |

## 12. Quy trình chẩn đoán theo thứ tự

1. **Xác nhận sản phẩm:** Cloud Pipelines hay Data Center CI integration?
2. **Xác nhận sự kiện:** commit đã push thành công, PR được cập nhật hay tag được push?
3. **Xác nhận trạng thái:** có pipeline run hay hoàn toàn không có run?
4. **Xác nhận setting:** Pipelines đã được bật ở repository chưa?
5. **Xác nhận file:** `bitbucket-pipelines.yml` có ở root của branch/commit liên quan không?
6. **Xác nhận selector:** default/branch/PR/tag/custom có match đúng event không?
7. **Xác nhận commit:** có `[skip ci]` hoặc `[ci skip]` trong 200 ký tự đầu không?
8. **Xác nhận push limits:** có hơn 5 refs hoặc nhiều commits trong một push không?
9. **Xác nhận webhook:** có dấu hiệu payload quá 256 KB không?
10. **Xác nhận YAML:** tabs, indentation, list, mapping, anchors và property có đúng không?
11. **Nếu đã có run:** kiểm tra runner, labels, image, secrets và script.
12. **Thử thủ công:** chạy pipeline cho branch/commit cụ thể để tách lỗi trigger khỏi lỗi thực thi.

### 12.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Push / PR / tag event"] --> B{"Có pipeline run?"}
    B -- "Không" --> C["Kiểm tra Pipelines enabled"]
    C --> D["Kiểm tra YAML ở root của branch"]
    D --> E["Kiểm tra selector, case và pattern"]
    E --> F["Kiểm tra skip-ci, refs, webhook"]
    F --> G["Thử Run pipeline thủ công"]
    B -- "Có" --> H{"Cấu hình hợp lệ?"}
    H -- "Không" --> I["Sửa YAML theo dòng lỗi"]
    H -- "Có" --> J{"Step được cấp runner?"}
    J -- "Không" --> K["Kiểm tra runner online và labels"]
    J -- "Có" --> L["Đọc image, script và runtime logs"]
```

## 13. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không có build sau push. | Pipelines chưa bật, file YAML thiếu ở branch, selector không match. | Bật Pipelines, kiểm tra file trên branch nhận push và selector. |
| Có file YAML trên main nhưng branch feature không chạy. | File không tồn tại ở branch feature hoặc nội dung branch chưa có trigger phù hợp. | Thêm file/cấu hình vào branch cần chạy và push commit. |
| Branch pipeline không chạy dù tên có vẻ đúng. | Sai chữ hoa/thường hoặc wildcard không match. | So sánh chính xác branch name và YAML key. |
| Chỉ thấy build trên main, không thấy build ở branch khác. | Chỉ khai báo branch main; default không có hoặc file thiếu ở branch khác. | Thêm default hoặc branch pattern theo ý định. |
| PR không có build nhưng push branch có build. | Thiếu pull-requests selector hoặc trigger condition cho PR. | Khai báo PR pipeline hoặc event trigger phù hợp. |
| Tag release không chạy. | Workflow chỉ có branches selector. | Thêm tags selector và kiểm tra tag remote. |
| Custom pipeline không chạy sau push. | Custom chỉ manual/schedule. | Run pipeline từ UI hoặc thêm automatic selector nếu cần. |
| Pipeline không chạy cho một commit cụ thể. | Commit message chứa skip-ci label. | Xác minh nhãn trong 200 ký tự đầu; chỉ bỏ nhãn nếu build thực sự cần. |
| Push nhiều branch/tag nhưng không có build. | Push có hơn 5 refs. | Chia push thành các đợt nhỏ hơn. |
| Push nhiều commits chỉ thấy một build. | Chỉ HEAD của lần push được trigger. | Chạy manual cho commit cũ hoặc push từng commit nếu yêu cầu. |
| PR/push event không có webhook run. | Webhook payload có thể vượt 256 KB. | Kiểm tra commit/PR payload size với Atlassian Support; giảm nội dung quá lớn. |
| Build xuất hiện nhưng YAML invalid. | Tabs, indentation, cấu trúc hoặc property sai. | Sửa dòng được validator chỉ ra, kiểm tra lại schema. |
| Step ở trạng thái queued. | Runner phù hợp đang bận. | Kiểm tra runner pool, concurrency và labels. |
| Step fail do không tìm thấy runner. | Runner offline hoặc không có đủ labels. | Đưa runner online hoặc sửa runs-on cho đúng label. |
| Pipeline chạy nhưng script không tìm thấy command. | Image thiếu runtime/tool hoặc dependency không được cài. | Chọn image đúng và cài dependency trước lệnh sử dụng. |
| Scheduled pipeline không chạy. | Schedule trỏ sai branch hoặc custom pipeline không có trong YAML của branch. | Sửa schedule và xác nhận pipeline key tồn tại trên branch. |
| Pipeline không xuất hiện ở Data Center. | Đang tìm Cloud Pipelines trong sản phẩm self-managed. | Kiểm tra Bamboo/Jenkins integration, webhook và CI job. |
| Lỗi “running a lot of pipelines at the same time”. | Push nhiều refs hoặc quá nhiều step chạy đồng thời trong workspace. | Chia push refs, giảm parallelism và kiểm tra các repository khác trong workspace. |

## 14. Thử manual để cô lập lỗi

Manual run hữu ích để xác định pipeline definition có hợp lệ và step có thể chạy hay không. Nó không chứng minh automatic trigger đang được cấu hình đúng.

### 14.1. Chạy pipeline cho branch

1. Mở repository → **Pipelines**.
2. Chọn **Run pipeline**.
3. Chọn branch cần kiểm tra.
4. Chọn pipeline definition phù hợp.
5. Nếu cần, cung cấp custom variables được phép.
6. Chạy và đọc log.

Có thể chạy từ trang Branches bằng menu Actions hoặc từ Commits page cho một commit cụ thể.

### 14.2. Diễn giải kết quả manual run

| Kết quả | Kết luận có thể rút ra |
| --- | --- |
| Manual run thành công, automatic không chạy. | Definition có thể thực thi; tập trung điều tra trigger, branch file, event và giới hạn push. |
| Manual run cũng báo YAML invalid. | Lỗi nằm trong cấu hình hoặc schema. |
| Manual run tạo run nhưng step queued. | Kiểm tra runner/capacity. |
| Manual run chạy nhưng script fail. | Trigger không phải nguyên nhân của lỗi script; đọc runtime logs. |
| Không thấy pipeline definition trong danh sách manual. | Kiểm tra file trên branch, custom pipeline key và quyền người chạy. |

### 14.3. Không dùng manual run để che lỗi automatic trigger

Nếu nhóm phải chạy manual mỗi lần push, pipeline có thể chưa đáp ứng mục tiêu CI. Sau khi manual run thành công, quay lại kiểm tra selector và tạo một commit thử nghiệm nhỏ để xác nhận automatic trigger hoạt động.

## 15. Bài thực hành tổng hợp

### 15.1. Bối cảnh sandbox

Tạo repository thử nghiệm có các branch:

- `main`
- `develop`
- `feature/login`
- `Feature/payment`
- `release/1.0`

Mục tiêu là:

- Build tự động cho branch chưa có rule riêng.
- Build riêng cho main và feature branches.
- Chạy validation khi PR được tạo/cập nhật.
- Chạy release pipeline khi push tag dạng `v*`.
- Có một custom smoke test chỉ chạy thủ công.

### 15.2. Cấu hình mẫu

```yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Default checks
        script:
          - echo "Default branch checks"

  branches:
    main:
      - step:
          name: Main build
          script:
            - echo "Build main"
    develop:
      - step:
          name: Integration build
          script:
            - echo "Build develop"
    "feature/*":
      - step:
          name: Feature tests
          script:
            - echo "Test feature"

  pull-requests:
    "**":
      - step:
          name: PR validation
          script:
            - echo "Validate pull request"

  tags:
    "v*":
      - step:
          name: Release check
          script:
            - echo "Validate release tag"

  custom:
    smoke:
      - step:
          name: Manual smoke test
          script:
            - echo "Smoke test"
```

Lưu ý: branch `Feature/payment` khác chữ hoa/thường với pattern `feature/*`, vì vậy không match pattern này. Nếu cần pipeline cho branch đó, sửa pattern hoặc quy ước tên branch.

### 15.3. Thử các trường hợp trigger

1. Push commit lên `develop`.
2. Push commit lên `feature/login`.
3. Push commit lên `Feature/payment`.
4. Tạo PR từ feature branch tới main.
5. Push tag `v1.0.0`.
6. Push branch không match rule riêng để kiểm tra default.
7. Chạy custom smoke bằng Run pipeline.
8. Thử một commit có `[skip ci]` trong 200 ký tự đầu.

### 15.4. Thử lỗi YAML

Trong branch thử nghiệm, tạo lần lượt các lỗi:

- Thay một indentation bằng tab.
- Đặt `default` ngang cấp với `pipelines`.
- Đổi `script` từ list thành scalar.
- Gõ sai `pull-requests`.
- Đổi branch key thành tên không khớp.
- Thêm alias tham chiếu anchor chưa tồn tại.

Mỗi lần chỉ tạo một lỗi. Dùng validator/log xác định dòng gây lỗi, sửa, commit và chạy lại. Không đưa cấu hình cố ý lỗi vào nhánh chính.

### 15.5. Ma trận kiểm thử

| ID | Thử nghiệm | Kết quả mong đợi |
| --- | --- | --- |
| P01 | Push lên branch không có rule riêng. | Default pipeline chạy. |
| P02 | Push lên main. | Main pipeline chạy, default không chạy thay thế. |
| P03 | Push lên feature/login. | Feature pipeline chạy. |
| P04 | Push lên Feature/payment. | Không match `feature/*` do khác case; xử lý theo default nếu branch không có rule khác. |
| P05 | Tạo/cập nhật PR. | PR validation chạy. |
| P06 | Push tag v1.0.0. | Tag pipeline chạy. |
| P07 | Push commit có skip-ci label. | Automatic pipeline bị bỏ qua. |
| P08 | Chạy custom smoke từ UI. | Pipeline chạy theo yêu cầu. |
| P09 | Custom smoke chỉ có trong YAML. | Không tự chạy theo push. |
| P10 | YAML có tab indentation. | Validator báo lỗi parse/indent. |
| P11 | Step yêu cầu runner label không có. | Step không tìm được runner phù hợp hoặc fail. |
| P12 | Push hơn 5 refs cùng lúc. | Không có automatic pipeline cho push đó. |

### 15.6. Tiêu chí đạt

Người học đạt yêu cầu khi:

- Xác định được đúng branch/file YAML dùng cho sự kiện.
- Giải thích vì sao mỗi selector có hoặc không match.
- Sửa được ít nhất một lỗi YAML syntax và một lỗi branch pattern.
- Phân biệt manual run thành công với automatic trigger thành công.
- Phân loại được lỗi trigger, validation và runner/runtime.
- Ghi lại bằng chứng trước/sau sửa và không thay đổi nhánh production để thử lỗi.

## 16. Checklist xử lý sự cố

**Sản phẩm và setting**

- [ ] Đã xác nhận Cloud Pipelines hay Data Center CI integration.
- [ ] Repository Cloud đã bật Pipelines.
- [ ] Đã kiểm tra workspace/repository build minutes và concurrency.

**Branch và file cấu hình**

- [ ] Đã xác nhận push/PR/tag event đã xảy ra trên remote.
- [ ] Đã mở đúng branch trong Source.
- [ ] `bitbucket-pipelines.yml` nằm ở root branch đó.
- [ ] Tên file và phần mở rộng chính xác.
- [ ] Branch key/pattern match chính xác, kể cả hoa/thường.
- [ ] Đã kiểm tra `default`, `branches`, `pull-requests`, `tags`, `custom` và `triggers`.

**Trigger và giới hạn**

- [ ] Không có `[skip ci]` hoặc `[ci skip]` trong 200 ký tự đầu nếu muốn automatic build.
- [ ] Push không chứa hơn 5 refs.
- [ ] Đã hiểu một push nhiều commits chỉ trigger build cho HEAD.
- [ ] Đã xem xét webhook payload 256 KB khi push/PR không tạo run.
- [ ] Custom pipeline được gọi thủ công hoặc schedule đúng cách.

**YAML và runtime**

- [ ] Không có tab indentation.
- [ ] `pipelines` và các selector ở đúng cấp.
- [ ] `script` là danh sách command.
- [ ] Anchors/aliases và branch patterns hợp lệ.
- [ ] Bitbucket validator không báo lỗi schema.
- [ ] Nếu có run, runner online và labels khớp.
- [ ] Image, script, secrets và dependency đã được kiểm tra.

**Kết quả**

- [ ] Manual run được dùng để cô lập lỗi, không thay thế kiểm tra automatic trigger.
- [ ] Đã push commit thử nghiệm để xác nhận trigger thực tế.
- [ ] Có log/commit SHA/branch và bằng chứng trước-sau.
- [ ] Thay đổi YAML được review và kiểm tra trên sandbox trước khi merge.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** File cấu hình Bitbucket Cloud Pipelines có tên gì và nằm ở đâu?  
**Đáp án:** `bitbucket-pipelines.yml` ở thư mục gốc repository và phải có trên branch liên quan tới sự kiện.

**Câu 2.** Có file YAML trên main thì mọi branch đều dùng được file đó không?  
**Đáp án:** Không. Cần kiểm tra file trong chính branch nhận push/được dùng cho pipeline event.

**Câu 3.** `default` chạy khi nào?  
**Đáp án:** Khi có push lên branch không có branch-specific pipeline definition; không áp dụng cho tag push.

**Câu 4.** Nếu branch có definition riêng trong `branches`, `default` có chạy thêm không?  
**Đáp án:** Không. Branch-specific definition được chọn cho branch match.

**Câu 5.** Muốn pipeline chạy khi PR được tạo/cập nhật cần selector nào?  
**Đáp án:** `pull-requests` hoặc cấu hình event phù hợp trong `triggers`.

**Câu 6.** Pipeline đặt trong `custom` có tự chạy khi push không?  
**Đáp án:** Không. Nó được gọi thủ công hoặc theo schedule.

**Câu 7.** Manual step có thể là step đầu tiên của pipeline không?  
**Đáp án:** Không. Pipeline cần step đầu tiên tự động; step manual được dùng ở các bước sau.

**Câu 8.** Branch names có phân biệt hoa/thường không?  
**Đáp án:** Có. Branch name và pattern trong YAML phải match chính xác.

**Câu 9.** YAML indentation được dùng tabs hay spaces?  
**Đáp án:** Dùng spaces, không dùng tab indentation.

**Câu 10.** `script` nên khai báo theo kiểu dữ liệu nào?  
**Đáp án:** Danh sách lệnh (sequence), mỗi command là một item.

**Câu 11.** `triggers` nằm ở đâu trong YAML?  
**Đáp án:** Ở root, cùng cấp với `pipelines`; các pipeline được gọi phải được định nghĩa dưới `custom`.

**Câu 12.** Push nhiều hơn 5 refs có thể trigger pipeline không?  
**Đáp án:** Bitbucket Cloud không chạy pipeline cho push chứa nhiều hơn 5 refs như branches/tags/bookmarks.

**Câu 13.** Push 4 commits cùng một lần sẽ tạo mấy automatic build cho branch?  
**Đáp án:** Mặc định chỉ trigger build cho HEAD commit của lần push đó.

**Câu 14.** Hai nhãn nào dùng để skip automatic pipeline?  
**Đáp án:** `[skip ci]` và `[ci skip]`, trong 200 ký tự đầu của commit message.

**Câu 15.** Giới hạn webhook payload liên quan tới pipeline trigger là bao nhiêu?  
**Đáp án:** 256 KB; payload lớn hơn có thể khiến webhook và pipeline không được trigger.

**Câu 16.** Nếu manual run thành công nhưng automatic build không chạy, nên điều tra gì?  
**Đáp án:** File YAML trên branch, selector, branch case/pattern, skip-ci, push refs và webhook event.

**Câu 17.** Nếu pipeline đã tạo nhưng step queued, cần kiểm tra gì?  
**Đáp án:** Self-hosted runner có online không, labels có khớp đủ không và runner có đang bận không.

**Câu 18.** Thiếu linux.shell label có thể gây vấn đề gì?  
**Đáp án:** Scheduler có thể hiểu step theo loại Linux Docker thay vì Linux Shell runner.

**Câu 19.** Bitbucket Data Center có dùng Bitbucket Cloud Pipelines YAML không?  
**Đáp án:** Không. Data Center tích hợp CI/CD với Bamboo, Jenkins hoặc CI server khác.

**Câu 20.** Bằng chứng tối thiểu để xác nhận lỗi đã sửa là gì?  
**Đáp án:** Commit SHA và branch đúng, pipeline run được tạo tự động cho sự kiện mong đợi, cấu hình được validate và step chạy/đạt theo mục tiêu.

## 18. Ghi nhớ

Khi pipeline không kích hoạt, trước hết xác nhận đúng sản phẩm, sự kiện và trạng thái run. Bitbucket Cloud đọc `bitbucket-pipelines.yml` từ root của branch liên quan; selector `default`, `branches`, `pull-requests`, `tags`, `custom` và `triggers` quyết định pipeline nào được gọi. Branch name phân biệt hoa/thường. Custom pipeline không tự chạy theo push. YAML phải dùng spaces, đúng cấp lồng nhau và đúng schema. Những nguyên nhân đặc biệt khiến build không xuất hiện gồm `[skip ci]`/`[ci skip]` trong 200 ký tự đầu, push hơn 5 refs, nhiều commits trong một lần push (chỉ HEAD được trigger) và webhook payload vượt 256 KB. Nếu pipeline đã tạo nhưng step chờ/fail, chuyển sang kiểm tra runner, labels, image và runtime logs. Bitbucket Data Center dùng Integrated CI/CD với Bamboo/Jenkins hoặc CI server khác; không áp dụng cấu hình Cloud Pipelines cho Data Center.

### Tài liệu tham khảo chính thức

- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/): dịch vụ Pipelines Cloud và vị trí file cấu hình.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): default, branches, pull requests, tags, triggers và conditions.
- [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): custom, manual step và schedules.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): cấu trúc và property của YAML.
- [Atlassian — Bitbucket Pipelines build was not triggered for a particular commit](https://support.atlassian.com/bitbucket-cloud/kb/the-build-was-not-triggered-for-a-particular-commit/): branch file, push refs, multiple commits, skip CI và webhook payload.
- [Atlassian — Bitbucket Pipelines not triggering builds for specific branches](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipelines-not-triggering-builds-for-specific-branches/): case-sensitive branch names.
- [Atlassian — Bitbucket Cloud Pipeline error about found character that cannot start any token](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pipeline-error-about-found-character-that-cannot-start-any-token/): lỗi tab indentation trong YAML.
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): runner labels, online state và loại runner.
- [Atlassian — Limitations of Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/): giới hạn push refs, build minutes và concurrency.
- [Atlassian — Integrate your CI/CD pipeline, Bitbucket Data Center 10.3](https://confluence.atlassian.com/bitbucketserver103/integrate-your-ci-cd-pipeline-1822722435.html): Integrated CI/CD với Bamboo và Jenkins trên Data Center.
