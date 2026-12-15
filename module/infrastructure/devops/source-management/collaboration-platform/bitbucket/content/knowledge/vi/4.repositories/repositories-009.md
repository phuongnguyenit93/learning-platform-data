# Kiểm kê dữ liệu và phụ thuộc trước khi xóa repository trong Bitbucket Cloud

> **Chương:** Kho mã  
> **Module:** `COLLABORATION_BITBUCKET` — cộng tác phát triển trên Bitbucket với workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Kiểm kê, xác minh và ra quyết định **trước khi xóa một repository Bitbucket Cloud**. Bài học không yêu cầu thực hiện thao tác xóa trên repository thật.

Xóa repository là một thay đổi ảnh hưởng nhiều hơn cây mã nguồn. Ngoài commit, branch và tag, repository có thể liên quan đến pull request (PR), lịch sử review, file Git LFS, Pipeline, webhook, secrets, tài liệu, hệ thống triển khai và nhiều repository khác. Một repository không còn nhận commit mới **chưa chắc đã hết được sử dụng**: pipeline của dịch vụ khác có thể vẫn clone nó, hoặc nhóm kiểm toán vẫn cần chứng cứ ai đã approve một PR.

Vì vậy, câu hỏi trước khi xóa không chỉ là “mã đã được chuyển đi chưa?” mà còn là “**có dữ liệu nào không thể khôi phục, ai còn phụ thuộc, cần giữ đến khi nào, và bằng chứng nào xác nhận việc xóa là an toàn?**”.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân loại tài sản nằm trong Git, dữ liệu do Bitbucket Cloud lưu và các phụ thuộc bên ngoài repository.
2. Kiểm kê branch, tag, commit, Git LFS, submodule và tài liệu trước khi xóa.
3. Tìm các PR, bình luận review, nhiệm vụ chưa hoàn thành, pipeline, webhook, runner, deployment và cấu hình bảo mật cần lưu hoặc chuyển riêng.
4. Lập **dependency register** ghi ai hoặc hệ thống nào còn sử dụng repository và cách xác minh đã ngừng phụ thuộc.
5. Tạo bản sao Git, đối chiếu dữ liệu và diễn tập khả năng phục hồi mà không động đến repository sản xuất.
6. Đưa ra quyết định **GO / NO-GO** dựa trên bằng chứng, người sở hữu và chính sách lưu trữ của tổ chức.

**Điều kiện thực hành:** Có quyền đọc một repository Bitbucket Cloud thử nghiệm; có Git trên máy nếu chạy ví dụ lệnh. Những trang Settings/metadata có thể yêu cầu quyền Admin hoặc quyền tương ứng. Không cần quyền xóa để học bài này.

## 2. Hiểu phạm vi và rủi ro của thao tác xóa

Trong Bitbucket Cloud, repository là một kho Git thuộc một **project** trong **workspace**. Trước khi xóa cần xác nhận đúng định danh:

```text
Workspace:   commerce-team
Project:     PAYMENTS
Repository:  payment-api
Git URL:     git@bitbucket.org:commerce-team/payment-api.git
Web URL:     https://bitbucket.org/commerce-team/payment-api
Default:     main
```

Đây là **ví dụ giả định**. Project key không nằm bắt buộc trong URL clone; cần lấy URL trực tiếp từ repository đích.

Hãy coi xóa repository là hành động **có nguy cơ mất dữ liệu không thể tự phục hồi**. Đừng dựa vào giả định có “thùng rác”, nút Undo hoặc được hỗ trợ khôi phục vô điều kiện. Khả năng khôi phục, thời hạn và hỗ trợ từ nhà cung cấp phải được xác minh theo chính sách và điều kiện hiện tại. Khi chưa có bản lưu được kiểm tra hoặc còn phụ thuộc, **chưa đủ điều kiện xóa**.

### 2.1. Ba nhóm tài sản cần xét riêng

| Nhóm | Ví dụ | Vì sao dễ bị bỏ sót |
| --- | --- | --- |
| **Dữ liệu Git** | File, commit, branch, tag, ref | Có thể sao lưu bằng Git, nhưng backup không bao gồm dữ liệu hosting |
| **Dữ liệu Bitbucket** | PR, reviewer, approvals, comments, Pipelines logs, deployment, repository variables, webhooks, permissions | Phần lớn không nằm trong đối tượng Git; `git clone` không lưu chúng |
| **Phụ thuộc bên ngoài** | CI bên ngoài, ứng dụng deploy, module Git, tài liệu, dashboard, secrets manager, webhook receiver, người dùng | Chúng nằm ở hệ thống khác nên không thể thấy chỉ bằng cách mở Source |

Một lệnh `git clone --mirror` có thể giữ các refs Git được máy chủ cho phép lấy, nhưng **không** tự lưu PR comments, issue tracker, token, build artifacts, webhook, dữ liệu Git LFS hay các chính sách repository. Kiểm kê phải mở rộng ra ngoài Git.

## 3. Định danh, chủ sở hữu và phạm vi ra quyết định

Trước khi thu thập dữ liệu kỹ thuật, cần xác định **ai chịu trách nhiệm** và repository nằm trong phạm vi nào.

| Trường kiểm kê | Ví dụ | Cách xác minh |
| --- | --- | --- |
| Workspace ID | `commerce-team` | URL và workspace đang chọn |
| Project name/key | `Payment Services` / `PAYMENTS` | Project trong Bitbucket |
| Repo name/slug | `payment-api` | Trang repository và Clone URL |
| Trạng thái visibility | `Private` | Repository settings |
| Default branch | `main` | Repository settings hoặc `git ls-remote --symref` |
| Chủ sở hữu ứng dụng | Nhóm Payment | Danh bạ đội dự án / hệ thống quản lý dịch vụ |
| Người quản trị repo | Nhóm maintainers | Repository/project permissions |
| Dịch vụ hiện sử dụng | Payment API production, QA | Service catalog, CI, môi trường chạy |
| Lý do dự kiến xóa | Dịch vụ đã được thay thế | Quyết định thay thế/migration có bằng chứng |
| Chính sách giữ dữ liệu | Theo thời hạn nội bộ | Chủ sở hữu dữ liệu, pháp chế/bảo mật khi liên quan |
| Thời điểm dự kiến | Sau kỳ chuyển đổi | Kế hoạch thay đổi được duyệt |

**Điểm phân biệt:** quyền Admin của repository cho phép thực hiện nhiều thao tác quản trị, nhưng **không tự thay thế** quyết định của chủ sở hữu hệ thống về lưu trữ, tuân thủ hoặc các dịch vụ phụ thuộc. Bài kiểm kê cần cả chủ sở hữu nghiệp vụ/kỹ thuật lẫn người có quyền thao tác.

Nếu không xác định được chủ sở hữu hoặc mục đích tồn tại của repository, đưa vào trạng thái **NO-GO** và tìm người chịu trách nhiệm trước.

## 4. Kiểm kê dữ liệu Git: mã, commit, branch và tag

### 4.1. Kiểm tra trên giao diện Bitbucket

Từ repository cần kiểm kê, mở lần lượt:

1. **Source:** xác nhận nhánh đang xem, cây mã và các file như `README.md`, `.gitmodules`, `.gitattributes`, `bitbucket-pipelines.yml`.
2. **Branches:** tìm `main`, `develop`, các nhánh `release/*`, `hotfix/*` và nhánh tính năng chưa được gộp.
3. **Commits:** kiểm tra commit mới nhất trên các nhánh quan trọng, thông điệp và SHA.
4. **Tags:** tìm các tag phát hành hoặc tag mà hệ thống triển khai còn dùng.
5. **Pull requests:** đối chiếu các branch đang liên quan đến PR mở; branch tồn tại không có nghĩa PR đã xong.

**Không chỉ đếm branch.** Một tag `v1.2.3` có thể là mốc rollback của production; một nhánh `release/1.2` có thể cần cho bảo trì; một commit chỉ tồn tại trong một ref đặc biệt có thể cần giữ theo chính sách kiểm toán.

### 4.2. Đọc các Git refs từ xa

Giả sử URL của repository:

```bash
# Ví dụ URL: thay bằng Clone URL của repository cần kiểm kê.
git ls-remote --symref git@bitbucket.org:commerce-team/payment-api.git HEAD

# Liệt kê branch và commit mà chúng trỏ tới.
git ls-remote --heads git@bitbucket.org:commerce-team/payment-api.git

# Liệt kê các tag.
git ls-remote --tags git@bitbucket.org:commerce-team/payment-api.git
```

Các lệnh trên **chỉ đọc**. Chúng giúp lấy danh sách tên ref và mã hash khi bạn còn quyền truy cập. Với annotated tag, kết quả `--tags` có thể có thêm dòng `^{}` chứa commit được tag chỉ tới; không nên đếm mỗi dòng là một tag khác nhau.

Để kiểm kê có thể đối chiếu, ghi tối thiểu:

| Ref | SHA ghi nhận | Ý nghĩa | Có được phép bỏ? |
| --- | --- | --- | --- |
| `refs/heads/main` | `<SHA_MAIN>` | Nhánh mặc định | Chưa, cần bản backup |
| `refs/heads/release/1.8` | `<SHA_RELEASE>` | Nhánh bảo trì | Chờ owner xác nhận |
| `refs/tags/v1.8.0` | `<SHA_TAG>` | Mốc phát hành | Cần giữ để truy vết |
| `refs/heads/feature/new-tax` | `<SHA_FEATURE>` | Nhánh PR đang mở | Chưa được xóa |

`<SHA_...>` là chỗ điền từ kết quả kiểm kê thực tế; không được thay bằng giá trị suy đoán.

### 4.3. Sao lưu Git bằng mirror và Git bundle

Thực hiện trên máy/tài khoản có quyền **đọc** repository. Chọn nơi lưu backup được tổ chức cho phép; ví dụ sau chỉ minh họa cách tạo bản sao.

```bash
# Tạo bản mirror cục bộ, bao gồm các Git refs được nguồn cho phép fetch.
git clone --mirror git@bitbucket.org:commerce-team/payment-api.git payment-api.git

# Kiểm tra tính toàn vẹn các đối tượng Git đã tải.
git -C payment-api.git fsck --full

# Đóng gói Git history/refs vào một file bundle để lưu theo chính sách.
git -C payment-api.git bundle create ../payment-api.bundle --all

# Xác minh bundle có thể đọc được từ repository mirror.
git -C payment-api.git bundle verify ../payment-api.bundle
```

**Giới hạn và lưu ý:**

- Mirror clone là repository **bare**, khác bản clone làm việc có cây tệp.
- `--mirror` thu thập các refs được máy chủ cho phép quảng bá/fetch; không hứa giữ những ref bị ẩn hoặc dữ liệu của hosting.
- `git fsck` giúp kiểm tra đối tượng đã có nhưng **không xác nhận** rằng mọi branch/tag mong muốn đã được tải; phải so sánh với danh sách refs ở bước trước.
- Git bundle chứa Git objects và refs, **không** chứa Git LFS objects, PR comments, Pipeline logs hoặc secrets.
- Bundle có thể chứa mã bí mật hoặc lịch sử từng có secret. Phải bảo vệ quyền đọc, mã hóa/lưu trữ và thời gian giữ theo chính sách; không đẩy bundle lên kho công khai.
- Không dùng `git push --mirror` vào một repository khác như bước “xác minh”, vì lệnh push kiểu mirror có thể ghi đè hoặc xóa refs ở đích.

**Xác minh phục hồi:** dùng bản backup để clone ra một thư mục thử nghiệm riêng, kiểm tra commit/tag và mở file quan trọng. Một file bundle tồn tại trên đĩa chưa đủ chứng minh có thể phục hồi.

## 5. Kiểm kê dữ liệu nằm ngoài Git thông thường

Đây là nhóm có nguy cơ mất lớn nhất nếu chỉ lưu bản mirror Git.

### 5.1. Git LFS: pointer không phải nội dung file

**Git Large File Storage (LFS)** giữ pointer trong Git và nội dung file lớn ở nơi lưu trữ LFS. Sau khi xóa repository, nếu không còn truy cập được LFS server thì pointer trong backup không giúp tái tạo file gốc.

Kiểm tra `.gitattributes` và danh sách file LFS. Với clone làm việc riêng:

```bash
git clone git@bitbucket.org:commerce-team/payment-api.git payment-api-lfs-check
cd payment-api-lfs-check

git lfs version
git lfs ls-files --all

# Lấy các LFS objects còn có thể truy cập qua các refs của nguồn.
git lfs fetch --all origin
```

Nếu có LFS, cần **lưu cả nội dung đối tượng LFS**, không chỉ lưu cây Git. Xác nhận khả năng khôi phục bằng cách truy xuất file thực trên một bản clone/đích thử nghiệm. Không chuyển file Git thường sang LFS hoặc rewrite history trong bước kiểm kê.

Một bản lưu Git kết hợp với bản lưu LFS phải có cơ chế xác định chúng thuộc **cùng thời điểm kiểm kê**.

### 5.2. Submodule và các repository phụ thuộc

Mở file `.gitmodules` nếu có:

```ini
[submodule "shared-config"]
    path = shared-config
    url = git@bitbucket.org:commerce-team/shared-config.git
```

Submodule chứa **tham chiếu commit tới một repository khác**. Nếu `payment-api` là repository con của project khác, xóa nó có thể làm lệnh `git submodule update --init --recursive` thất bại trên repo cha.

Cần kiểm kê ở hai hướng:

- **Repository này phụ thuộc vào đâu?** Đọc `.gitmodules`, package manifests, base image và script gọi dịch vụ khác.
- **Ai phụ thuộc vào repository này?** Tìm URL của nó trong `.gitmodules`, pipeline, script deployment, service catalog hoặc tài liệu của các dự án khác.

Đừng kết luận “không có submodule” chỉ vì trong repository này không thấy `.gitmodules`: nhiều repository **khác** có thể đang tham chiếu tới nó.

### 5.3. Wiki, issue tracker, downloads và file đính kèm

Tùy tính năng đã được bật/sử dụng và quyền hiện tại, repository có thể có:

- **Wiki:** trang tài liệu, lịch sử chỉnh sửa hoặc nội dung nằm ở vị trí riêng. Đừng mặc định backup chính của repository Git bao gồm toàn bộ wiki.
- **Issue tracker:** issue, comment, trạng thái, liên kết và đính kèm, nếu repository đang dùng tính năng đó.
- **Downloads / release artifacts:** tệp upload trực tiếp, bản build, archive và tài liệu phát hành.
- **Repository description và metadata:** link tài liệu, ngôn ngữ, cấu hình hiển thị, liên kết tích hợp.

Với từng loại, xác định **có tồn tại không**, **ai cần dữ liệu**, **cách xuất/lưu được hỗ trợ** và **cách xác minh đã giữ đủ**. Các tính năng này có thể thay đổi theo phiên bản Bitbucket Cloud; nếu không thấy mục trên giao diện, đừng tự suy luận rằng repository trước đây chưa từng dùng.

## 6. Kiểm kê pull request, review và dấu vết quyết định

PR trong Bitbucket gồm dữ liệu của nền tảng, không chỉ là các commit Git:

| Dữ liệu PR | Câu hỏi kiểm kê | Phương án xử lý |
| --- | --- | --- |
| PR **Open** | Còn code review hoặc tính năng đang phát triển không? | Merge/decline/chuyển công việc theo quyết định của owner |
| PR **Merged** | Có cần giữ lịch sử xét duyệt, bình luận và approvals không? | Xuất hoặc lưu bằng chứng theo chính sách |
| PR **Declined** | Vì sao bị từ chối, có quyết định kỹ thuật quan trọng không? | Lưu nếu phục vụ audit hoặc tài liệu |
| Review comments và tasks | Có task chưa giải quyết hoặc thảo luận cần giữ? | Ghi nhận trạng thái, người phụ trách |
| Build/merge check liên quan PR | Cần bằng chứng CI và quy tắc merge đã áp dụng? | Lưu log/ảnh chụp/bản xuất phù hợp |
| Commit/branch liên quan | Có nằm trong backup Git và ref có thể truy cập? | Đối chiếu hash, tên branch và tag |

**Quy trình đề nghị:**

1. Vào **Pull requests** của đúng repository; lọc **Open**, sau đó kiểm tra **Merged** và **Declined** theo khoảng thời gian phải lưu.
2. Ghi số PR, số PR mở, những PR có reviewer, task hoặc quyết định chưa hoàn tất.
3. Với PR quan trọng, lưu URL, số PR, title, author, source/destination, trạng thái, thời gian, approvals và nội dung review cần giữ.
4. Nếu dùng Bitbucket Cloud REST API để xuất dữ liệu, xử lý **phân trang**, quyền và dữ liệu đính kèm; chỉ ghi “đã xuất đủ” sau khi đối chiếu số lượng.
5. Chọn nơi lưu chứng cứ phù hợp, tuân thủ chính sách dữ liệu cá nhân và bí mật thương mại.

Đừng giả định tạo lại branch/commit ở repository mới sẽ tự khôi phục bình luận hoặc approvals của PR cũ. Khi cần giữ vết audit, phải có phương án lưu trữ metadata riêng.

## 7. Kiểm kê Pipelines, runners, deployments và cấu hình bảo mật

Một repository có thể đã ngừng thay đổi mã nhưng vẫn là **nguồn build** của job tự động đang chạy. Trước khi xóa, cần kiểm tra cả cấu hình lưu trong Git lẫn cấu hình nằm trong Bitbucket Cloud.

### 7.1. Bitbucket Pipelines

| Đối tượng | Vị trí kiểm tra thường gặp | Nội dung cần ghi lại |
| --- | --- | --- |
| `bitbucket-pipelines.yml` | **Source** ở nhánh liên quan | Step, trigger, image, script, cache, artifact |
| Lịch sử Pipeline runs | **Pipelines** | Build quan trọng, trạng thái, log cần lưu |
| Lịch chạy hoặc pipeline thủ công | Pipelines và thiết lập của repo | Ai kích hoạt, tần suất, công việc còn chạy |
| Repository variables | Repository settings → Pipelines | **Tên biến**, phạm vi, nguồn quản lý giá trị |
| Deployment variables | Repository settings → Pipelines / Deployments | Môi trường và biến riêng của môi trường |
| Workspace variables | Workspace settings → Pipelines | Biến dùng chung, ảnh hưởng nhiều repository |
| Runners | Cấu hình Pipelines ở cấp repository/workspace phù hợp | Runner nào còn xử lý job, ai quản lý và workflow phụ thuộc |
| Deployments / environments | **Deployments** | Môi trường, lịch sử phát hành, quyền triển khai |

Ví dụ trong Git:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Test
        script:
          - npm ci
          - npm test
```

File `bitbucket-pipelines.yml` được lưu trong Git backup nếu nó đã được commit; **lịch sử chạy, log, biến bảo mật và cấu hình runner không tự nằm trong bản Git mirror**.

### 7.2. Secrets, keys, token và thông tin cần thu hồi

Đặc biệt kiểm tra:

- **Repository variables** được đánh dấu secured và các credential triển khai.
- **Repository access tokens**, SSH access keys/deploy keys và quyền service account.
- **Webhook secrets** và token mà hệ thống bên ngoài dùng để gọi Bitbucket API.
- Credential trong CI ngoài, secrets manager hoặc runner dùng URL repository cũ.

Với secret được bảo vệ, hệ thống có thể **không hiển thị lại giá trị sau khi lưu**. Vì vậy manifest chỉ cần tên, mục đích, hệ thống quản lý, chủ sở hữu và kế hoạch **cấp lại/thu hồi**, không tìm cách “xuất mật khẩu” hoặc đưa giá trị vào file Markdown/CSV.

Xóa repository **không bảo đảm** mọi token/khóa được sao chép ở hệ thống khác sẽ bị thu hồi. Sau cutover, owner của từng hệ thống phải vô hiệu hóa credential không còn cần thiết.

### 7.3. Webhooks và tích hợp

Trong **Repository settings → Webhooks** (nếu quyền cho phép), ghi:

- Tên/URL nhận sự kiện, loại event (push, PR…), trạng thái bật/tắt.
- Hệ thống đích, chủ sở hữu endpoint, môi trường và phụ thuộc vào payload.
- Cách kiểm tra dịch vụ nhận webhook còn hoạt động sau khi chuyển repository.
- Secret dùng ký webhook: **chỉ ghi nơi quản lý và kế hoạch thay**, không ghi secret.

Nếu webhook kích hoạt quy trình phát hành, việc mất sự kiện có thể khiến hệ thống vẫn chạy nhưng không còn tự động cập nhật. Cần có phép thử thực tế trên repository mới, không chỉ xác nhận URL endpoint còn tồn tại.

## 8. Kiểm kê các phụ thuộc ngoài Bitbucket

Không thể phát hiện hết phụ thuộc bằng cách tìm trong chính repository. Cần liên hệ owner của từng hệ thống và khảo sát ở hai chiều **gọi đến** và **được gọi bởi**.

```text
       Các hệ thống còn sử dụng repository
  ┌──────────────────┬────────────────────────┐
  │ Jenkins / CI     │ Kubernetes/GitOps      │
  │ Submodule        │ IaC / Terraform        │
  │ Package build    │ Tài liệu / dashboard   │
  │ Deployment jobs  │ Công cụ quét bảo mật   │
  └──────────────────┴────────────────────────┘
                  │ URL / SSH / API
                  ▼
       Bitbucket: commerce-team/payment-api
                  │
                  ▼
        Pipelines, webhooks, artifacts
                  │
                  ▼
       Registry, environments, consumers
```

### 8.1. Các nơi cần tìm dấu vết

- **CI/CD ngoài:** Jenkins, Bamboo, GitHub Actions, GitLab CI, Argo CD, Flux, hệ thống build nội bộ và các lịch chạy định kỳ.
- **Tệp khai báo phụ thuộc:** `.gitmodules`, `go.mod`, `package.json`, file lock, Gradle/Maven config, Terraform module `source`, Helm charts, Docker build contexts.
- **GitOps và hạ tầng:** Kubernetes manifests, Terraform plans, container build, image automation hoặc job clone từ Git URL cũ.
- **Bảo mật và chất lượng:** scanner, code quality, dependency bot, SBOM, vulnerability workflow và tài khoản tích hợp.
- **Dịch vụ và tài liệu:** README ở repo khác, wiki, Jira, ticket, dashboard, runbook, tài liệu onboarding và badge trỏ về Bitbucket.
- **Người dùng:** clone cục bộ của các nhà phát triển, nhóm support, người sở hữu release, automation chạy bằng service account.

**Tìm phụ thuộc có chủ đích:** dùng workspace slug, repo slug, URL HTTPS/SSH, tên package và tên service. URL có thể xuất hiện dưới dạng có/không có `.git`, dạng SSH hoặc có namespace khác; tìm một chuỗi `https://...` duy nhất sẽ bỏ sót nhiều tham chiếu.

### 8.2. Ma trận phụ thuộc và cách xử lý

| Bên sử dụng | Cách đang phụ thuộc | Mức ảnh hưởng | Owner | Phương án | Bằng chứng đạt |
| --- | --- | --- | --- | --- | --- |
| Jenkins `payment-release` | Git checkout repository | Cao | CI team | Đổi Git remote hoặc gỡ job | Job mới chạy thành công |
| `checkout-web` | Git submodule `payment-api` | Cao | Frontend team | Chuyển submodule sang nguồn mới | Clone recursive thành công |
| Argo CD application | Theo dõi branch `main` | Rất cao | SRE | Cập nhật source Git | Đồng bộ và health checks đạt |
| Jira project | Liên kết PR/commit trong ticket | Trung bình | Product team | Lưu dấu vết audit nếu cần | Link thay thế hoặc bản lưu tồn tại |
| Dashboard release | Đọc build status API | Trung bình | Platform team | Đổi integration | Dashboard cập nhật |
| Wiki onboarding | Link hướng dẫn clone | Thấp | Engineering enablement | Sửa liên kết | Không còn link hỏng |

Từng dòng cần có **người chịu trách nhiệm** và **bằng chứng** chứ không chỉ trạng thái “đã thông báo”. Ví dụ đổi URL trong Jenkins nhưng chưa chạy thử checkout/build thì phụ thuộc chưa được xem là giải quyết xong.

### 8.3. Các phụ thuộc ít hiển thị

Một số hệ thống có thể chỉ chạy theo lịch hàng tuần hoặc hàng tháng. Nếu kiểm tra log trong một ngày rồi kết luận repo không được dùng, dễ bỏ sót backup job, release job cuối tháng hoặc báo cáo tuân thủ.

Hãy đối chiếu khoảng quan sát với **chu kỳ sử dụng dài nhất** đã biết và hỏi owner của các hệ thống quan trọng. Khi chưa có bằng chứng, ghi **UNKNOWN** thay vì đánh dấu “không có phụ thuộc”.

## 9. Chứng cứ sao lưu và kế hoạch phục hồi

Một bản backup đáng tin cậy cần chứng minh đồng thời ba điều:

1. **Phạm vi đúng:** bao gồm những loại dữ liệu đã được xác định cần giữ.
2. **Tính toàn vẹn:** refs, commit, LFS objects và metadata quan trọng không thiếu.
3. **Khả năng sử dụng:** người được giao có thể đọc/khôi phục dữ liệu trong một môi trường thử nghiệm theo chính sách.

### 9.1. Phân loại backup theo nội dung

| Tài sản | Cách lưu gợi ý | Phép kiểm tra |
| --- | --- | --- |
| Branch, tag, commit Git | Mirror clone và bundle trong kho backup được quản lý | So khớp SHA, `git fsck`, clone thử |
| File Git LFS | Lưu LFS objects riêng theo cơ chế phù hợp | Tải và mở được file LFS thực |
| PR và review | Trích xuất API/báo cáo hoặc lưu trữ có kiểm soát | Số lượng/trạng thái/đối tượng quan trọng khớp |
| Wiki/issues/downloads | Export theo tính năng được sử dụng | Đọc được file, comment, đính kèm |
| CI config và logs | Git config, lưu logs/artifacts cần thiết riêng | Tài liệu/log tương ứng truy xuất được |
| Variables/secrets | Danh sách tên/phạm vi và kế hoạch re-provision | Đích mới chạy được với secret do vault quản lý |
| Quyền, branch policies, hooks | Manifest, bản xuất hợp lệ hoặc tài liệu cấu hình | Owner ký xác nhận và test quyền |
| Liên kết bên ngoài | Dependency register và kết quả test | Không còn hệ thống quan trọng dùng Git URL cũ |

**Không dùng ảnh chụp màn hình làm bản sao duy nhất của dữ liệu có cấu trúc**, trừ khi chính sách lưu trữ chỉ cần bằng chứng trực quan. Ví dụ PR có hàng trăm bình luận nên dùng cách xuất dữ liệu kiểm tra được hơn là một ảnh trang Overview.

### 9.2. Định nghĩa “đã khôi phục được”

Một bài thử phục hồi tối thiểu với Git:

1. Lưu bundle/mirror vào vùng backup có kiểm soát.
2. Tạo thư mục thử nghiệm tách biệt, clone bằng bản lưu; không push vào repository sản xuất.
3. Kiểm tra `git log`, các tag, branch và SHA quan trọng so với manifest.
4. Nếu có LFS, tải hoặc phục hồi file thực và mở thử.
5. Xác minh người kế nhiệm có thể truy cập chứng cứ PR, tài liệu và tài nguyên mà họ phải giữ.
6. Ghi thời điểm thử, người thử, kết quả, giới hạn và đường dẫn chứng cứ.

Việc tạo bản sao chưa được thử phục hồi chỉ mới đáp ứng **một phần** yêu cầu lưu trữ.

## 10. Quy trình ra quyết định trước khi xóa

Có thể áp dụng tiến trình theo các cổng kiểm soát sau:

```mermaid
flowchart TD
    A[Đề xuất xóa repository] --> B[Chủ sở hữu và phạm vi được xác nhận]
    B --> C[Kiểm kê Git và dữ liệu Bitbucket]
    C --> D[Kiểm kê phụ thuộc bên ngoài]
    D --> E{Còn phụ thuộc hoặc dữ liệu cần giữ chưa xử lý?}
    E -->|Có hoặc chưa rõ| F[NO-GO: phân công xử lý và kiểm tra lại]
    F --> C
    E -->|Không| G[Sao lưu và thử phục hồi]
    G --> H{Bằng chứng đầy đủ và đạt?}
    H -->|Không| F
    H -->|Có| I[Owner xem xét và phê duyệt]
    I --> J{Đủ điều kiện theo chính sách?}
    J -->|Không| F
    J -->|Có| K[GO: lập lịch thay đổi có kiểm soát]
```

### Giai đoạn 1 — Khởi tạo và đóng băng phạm vi

- Xác nhận repo URL, workspace, project, owner, lý do xóa và thời hạn giữ dữ liệu.
- Ghi danh sách những người có thể tạo commit/merge hoặc thay đổi cấu hình.
- Xác định các thời điểm cần **ngừng ghi vào repository cũ** trước khi chốt backup, để tránh phát sinh commit, PR hoặc artifacts ngoài bản kiểm kê.

### Giai đoạn 2 — Kiểm kê và phân công

- Đối chiếu Git refs, Git LFS, submodule, PR và metadata nền tảng.
- Xác định các Pipeline, runner, webhook, môi trường deploy và credentials liên quan.
- Lập dependency register với owner, tác động, hạn xử lý và phép kiểm tra.
- Đưa những mục không xác định được owner hoặc chưa được xác minh vào danh sách chặn xóa.

### Giai đoạn 3 — Lưu trữ và di chuyển phụ thuộc

- Sao lưu Git và dữ liệu ngoài Git theo thời hạn giữ.
- Thực hiện chuyển Git URL, CI/deploy, webhook, tài liệu và quyền sang nơi thay thế.
- Kiểm tra luồng thực tế từ **checkout → build → review → release** nếu đó là quy trình trước đây của nhóm.
- Xử lý PR đang mở; hoàn tất hoặc lưu quyết định theo kế hoạch được duyệt.

### Giai đoạn 4 — Xác minh và chốt quyết định

- Đóng băng thay đổi, lấy **bản sao cuối** và đối chiếu manifest cuối.
- Chạy thử phục hồi, kiểm tra owner ký xác nhận và ghi các bằng chứng đã đạt.
- Đảm bảo không còn phụ thuộc mức cao chưa xử lý, không còn nghĩa vụ giữ dữ liệu bị bỏ quên.
- Chỉ khi đó mới lên lịch thao tác xóa bởi người có quyền, theo quy trình thay đổi của nhóm.

### Giai đoạn 5 — Theo dõi sau khi xóa (khi đã được phê duyệt)

- Quan sát dashboard, CI, triển khai, webhook receiver và log lỗi URL Git cũ.
- Thu hồi token/credential không còn dùng ở **các hệ thống liên quan**, không giả định việc xóa tự thu hồi mọi bản sao credential.
- Cập nhật service catalog và tài liệu; lưu biên bản cùng vị trí backup theo thời hạn quy định.

**Quy tắc an toàn:** Không thử xóa một repo thật chỉ để “xem có khôi phục được không”. Hãy diễn tập sao lưu và phục hồi trên repository thử nghiệm riêng.

## 11. Mẫu biểu kiểm kê có thể áp dụng

### 11.1. Manifest cho một repository

Dưới đây là bản ghi **giả định** để minh họa cấu trúc. Một mục thiếu chứng cứ phải để `UNKNOWN` hoặc `PENDING`, không điền `DONE` theo cảm tính.

```yaml
repository:
  workspace: commerce-team
  project: PAYMENTS
  slug: payment-api
  git_url: git@bitbucket.org:commerce-team/payment-api.git
  visibility: private
  default_branch: main
  technical_owner: payment-team
  deletion_reason: migrated-to-new-service

git_inventory:
  branches_verified: PENDING
  tags_verified: PENDING
  mirror_backup_verified: PENDING
  lfs_checked: UNKNOWN
  submodules_checked: PENDING

hosting_inventory:
  open_pull_requests: UNKNOWN
  review_history_retention: PENDING
  pipeline_logs_retention: PENDING
  webhooks_checked: PENDING
  tokens_and_secrets_plan: PENDING

external_dependencies:
  ci_and_deploy: PENDING
  git_submodule_consumers: PENDING
  documentation_and_integrations: PENDING

decision:
  owner_signoff: PENDING
  restore_test: PENDING
  go_no_go: NO_GO
```

YAML trên là **mẫu nội dung học tập**, không phải metadata của bài học này và không được dùng để tự động xóa repository.

### 11.2. Checklist trước khi chấp thuận

- [ ] Xác nhận đúng workspace, project, repository slug, visibility và owner.
- [ ] Có lý do xóa và quyết định về thời hạn giữ dữ liệu.
- [ ] Đã đối chiếu branch, tag, commit và nhánh mặc định.
- [ ] Đã đánh giá Git LFS, submodule, wiki, issue, downloads và file đính kèm (nếu có).
- [ ] Đã kiểm kê PR mở/đã đóng, approvals, comments và tasks phải giữ.
- [ ] Đã ghi nhận Pipelines, deployment logs, runner, webhook, secrets, access keys/tokens.
- [ ] Đã tìm các hệ thống ngoài Bitbucket còn dùng repository hoặc URL cũ.
- [ ] Mọi phụ thuộc quan trọng có owner và bằng chứng đã chuyển/ngừng sử dụng.
- [ ] Bản sao Git, LFS và metadata cần thiết đã được lưu đúng chính sách.
- [ ] Đã thử phục hồi và xác minh refs/file cần thiết.
- [ ] Các giới hạn còn lại đã được owner chấp thuận rõ ràng.
- [ ] Quyết định **GO** được ghi nhận trước khi thao tác xóa.

## 12. Tình huống thực hành: repository đã ngừng commit nhưng chưa thể xóa

Nhóm Payment dự định xóa `commerce-team/payment-api` vì mã đã chuyển sang `payment-service-v2`. Quan sát ban đầu:

```text
Repo: payment-api
Commit cuối trên main: 9 tháng trước
Open PR: 0
Tags phát hành: v1.6, v1.7, v1.8
Git LFS: có file cấu hình model thử nghiệm
Pipelines: không có run mới trong 2 tháng
Jenkins: payment-release vẫn clone URL cũ
Terraform module: một repo hạ tầng còn dùng Git URL cũ
```

**Phân tích:**

1. Repo không có PR mở và ít commit mới **không chứng minh** đã hết được sử dụng.
2. Jenkins là phụ thuộc trực tiếp; cần chuyển Git URL/job và chạy thử.
3. Terraform module có thể vẫn được tham chiếu khi triển khai hạ tầng; owner phải xác nhận nguồn thay thế và thử kế hoạch/triển khai theo quy trình.
4. Các tag `v1.6`–`v1.8` có thể cần để truy vết hoặc rollback; cần sao lưu và đối chiếu SHA.
5. Git mirror không lưu nội dung đối tượng LFS; cần backup LFS riêng và thử phục hồi.
6. Cần xem lịch sử PR/review và nghĩa vụ lưu chứng cứ trước khi xóa.

**Quyết định hiện tại: `NO-GO`.** Chỉ đổi sang `GO` khi các phụ thuộc đã được xử lý và kiểm tra, dữ liệu cần giữ được sao lưu phục hồi thành công và owner phê duyệt.

### Bài tập

**Bài A — Quan sát không thay đổi dữ liệu**

Trên một repository thử nghiệm được phép đọc, hãy tạo bảng ghi nhận: repo URL, nhánh mặc định, ba branch/tag quan trọng (nếu có), có/không có `.gitattributes` và `.gitmodules`, PR mở, Pipeline gần nhất và các menu Settings bạn có quyền xem. Mục nào không truy cập được ghi `UNKNOWN`.

**Bài B — Đề xuất kế hoạch giải quyết phụ thuộc**

Dựa trên tình huống Payment ở trên, hãy lập dependency register cho Jenkins, Terraform, LFS và tag phát hành. Mỗi dòng cần nêu owner, nguy cơ nếu xóa, cách di chuyển/lưu trữ và **cách chứng minh** đã xử lý. Không được đề nghị xóa chỉ dựa vào số tháng không có commit.

**Bài C — Diễn tập sao lưu Git**

Dùng repository **thử nghiệm nhỏ** có quyền clone. Thực hiện `git ls-remote`, `git clone --mirror`, `git fsck --full`, `git bundle create` và `git bundle verify`; sau đó clone từ bản bundle trong thư mục thử nghiệm. Ghi lại SHA của một branch/tag trước và sau để chứng minh bản lưu đúng. Không yêu cầu xóa repository sau bài tập.

### Câu hỏi tự đánh giá

1. Vì sao `git clone --mirror` không đủ để giữ mọi dữ liệu Bitbucket?
2. Một repo không có commit mới trong một năm có được xóa ngay không? Cần thêm bằng chứng gì?
3. Có thể giữ file LFS thực chỉ bằng cách sao lưu pointer trong Git không?
4. Loại phụ thuộc nào có thể phát hiện trong `.gitmodules`? Loại nào phải tìm ở repo khác?
5. Vì sao phải kiểm tra scheduled job theo chu kỳ dài thay vì chỉ xem hoạt động trong ngày?
6. Trước khi chuyển từ `NO-GO` sang `GO`, bạn cần những loại xác nhận nào?
7. Vì sao không nên ghi secured variable hoặc token vào manifest kiểm kê?

**Tiêu chí đạt:** Bạn phân biệt được tài sản Git và dữ liệu Bitbucket, lập được danh sách phụ thuộc có chủ sở hữu, biết xác minh backup Git/LFS, và chỉ đưa quyết định xóa khi có đầy đủ chứng cứ lưu trữ, phục hồi và phê duyệt.

## 13. Tài liệu tham khảo

- [Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/)
- [Clone a Git repository — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Use Git LFS with Bitbucket — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Variables and secrets — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Manage webhooks — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Bitbucket Cloud REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/)
- [Git clone — Git documentation](https://git-scm.com/docs/git-clone)
- [Git bundle — Git documentation](https://git-scm.com/docs/git-bundle)
- [Git ls-remote — Git documentation](https://git-scm.com/docs/git-ls-remote)

*Các thao tác xóa, khả năng phục hồi và thời gian lưu của sản phẩm có thể thay đổi. Với repository sản xuất, đối chiếu tài liệu Bitbucket Cloud hiện hành và chính sách lưu trữ nội bộ trước khi thực hiện.*
