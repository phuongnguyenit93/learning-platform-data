# Triển khai artifact đã kiểm tra và truy vết về commit nguồn

Trong một quy trình phát hành phần mềm, nhóm thường xây dựng mã nguồn, chạy kiểm thử, chuyển phiên bản qua môi trường Test, Staging rồi Production. Sai lầm dễ gặp là **build lại mã ở mỗi môi trường** và tin rằng “cùng nhánh `main`” có nghĩa là “cùng phần mềm”. Trong khoảng thời gian giữa hai lần build, nhánh có thể nhận commit mới, dependency được tải về có thể thay đổi, image tag có thể bị ghi đè hoặc cấu hình build khác nhau. Kết quả: phiên bản đã qua kiểm thử có thể **không phải những byte thực sự được triển khai**.

Giải pháp là **build một lần, kiểm tra chính artifact đó và chuyển đúng artifact bất biến qua các môi trường** (*build once, test, promote the same artifact*). Mỗi lần triển khai phải trả lời được bốn câu hỏi: **Mã nguồn nào tạo ra artifact? Artifact nào đã qua kiểm tra? Ai cho phép triển khai? Môi trường hiện đang chạy đúng phiên bản nào?**

Bài học thuộc chương **Triển khai** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung vận dụng Bitbucket workspace, Git repository, phân quyền, branch, pull request (PR), code review, merge checks, Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã, xây dựng release và phát hành theo nhóm.

> **Nguyên tắc trung tâm (tháng 12/2026):** Atlassian khuyến nghị **artifact-based deployments** thay vì build riêng từ từng nhánh/môi trường. Với Bitbucket Cloud, step build có thể xuất **shared artifacts** cho các deployment steps về sau; mỗi step có `deployment: test`, `deployment: staging` hoặc `deployment: production` để hiện trong bảng **Deployments**. Artifact nội bộ Pipelines chỉ giữ **14 ngày**, giới hạn **1 GB**; muốn phát hành dài hạn hoặc rollback muộn cần **kho artifact/container registry riêng**, định danh bằng digest/checksum và có chính sách retention. Một dashboard ghi “Deployment successful” là bằng chứng bước pipeline thành công, **không tự chứng minh dịch vụ đang chạy đúng artifact**, nên còn cần kiểm tra trạng thái runtime.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Git commit**, **artifact**, **container image**, **artifact digest**, **pipeline build**, **release** và **deployment**.
2. Giải thích vì sao **build once, test once, promote the same bytes** an toàn hơn việc rebuild tại mỗi môi trường.
3. Thiết kế chuỗi **PR/code review → merge checks → build/test → đóng gói artifact → Test → Staging → Production**.
4. Dùng `BITBUCKET_COMMIT`, `BITBUCKET_BUILD_NUMBER` và checksum để tạo **release manifest** truy vết artifact tới commit nguồn.
5. Dùng **shared artifacts**, `deployment` và `trigger: manual` trong `bitbucket-pipelines.yml` đúng thứ tự môi trường.
6. Xác minh **artifact hash, source SHA, repository và kết quả kiểm tra** trước khi gọi hệ thống triển khai thật.
7. Phân biệt **Pipelines artifacts ngắn hạn** với kho lưu lâu dài và triển khai image theo **digest**, không chỉ tag.
8. Đặt **deployment variables, permissions, OIDC**, giới hạn quyền runner và xét điều kiện phát hành.
9. Tra cứu Deployment history, linked Jira work items, commit diff và trạng thái triển khai trên PR khi đã cấu hình.
10. Lập kế hoạch kiểm chứng sau deploy, phát hiện drift, rollback/redeploy và xử lý lỗi đồng thời, hết hạn artifact hoặc thông tin release thiếu chính xác.

## 2. Từ commit nguồn đến phiên bản đang chạy

### 2.1. Sáu đối tượng khác nhau

| Đối tượng | Ví dụ | Ý nghĩa | Có thay đổi được không? |
| --- | --- | --- | --- |
| **Git branch** | `main` | Tên tham chiếu đến HEAD hiện hành | **Có**; nhận commit mới |
| **Git commit** | SHA `a19f...` | Snapshot mã nguồn và lịch sử Git | Nội dung commit cố định theo hash; ref có thể trỏ nơi khác |
| **Pipeline run** | `BITBUCKET_BUILD_NUMBER=841` | Một lần chạy job trên source revision | Trạng thái tiến triển; số build không phải commit |
| **Artifact** | `checkout-api-841.tgz`, `app.jar` | Byte do build tạo để deploy | Có thể bị ghi đè nếu lưu không bất biến |
| **Artifact digest** | `SHA256:9ab...` | Fingerprint của **đúng byte artifact** | Đổi khi bytes thay đổi |
| **Deployment** | Test/Stage/Prod cùng artifact digest | Hành động đưa phiên bản vào môi trường | Trạng thái runtime có thể thay đổi sau deploy |

**Git SHA không phải SHA-256 của artifact.** Một commit có thể tạo hai artifact khác nhau nếu toolchain, dependency, timestamp, cờ compiler hoặc environment khác nhau. Vì vậy lưu **cả source commit SHA lẫn artifact digest**, và gắn với một build/release identity.

### 2.2. Ví dụ release record

~~~text
Workspace            : commerce
Repository           : checkout-api
Pull request         : #247
Jira work item       : PAY-247
Source branch        : feature/PAY-247-discount
Merged commit on main: a19f8b... (SHA thật có đủ 40 ký tự)
Pipeline build number: 841
Build/test result    : PASSED
Security gate        : PASSED
Artifact             : checkout-api-841.tgz
Artifact SHA256      : 9ab31c... (64 ký tự hex trong record thật)
Release ID           : checkout-api/a19f8b.../841
Staging              : deployment #111, healthy
Production           : deployment #114, healthy
Change approval      : CHG-2026-041
~~~

Các giá trị là **minh họa**, không phải hệ thống thật. Không lấy tên file `checkout-api-841.tgz` hay release ID làm bằng chứng đủ: phải kiểm chứng bytes bằng digest và kiểm soát nơi lưu.

### 2.3. Sơ đồ truy vết

~~~mermaid
flowchart TD
    PR["PR PAY-247: review, tasks, merge checks"] --> M["Merge vào main: source commit SHA"]
    M --> CI["Pipelines build #841"]
    CI --> UT["Unit/integration tests và security scan"]
    UT --> A["Artifact release.tgz + SHA256 + manifest"]
    A --> T["Deploy Test: kiểm tra đúng digest"]
    T --> S["Manual promote Staging: cùng digest"]
    S --> P["Manual promote Production: cùng digest"]
    P --> H["Health check + runtime version"]
    CI --> L["Deployments dashboard/Jira Development"]
    T --> L
    S --> L
    P --> L
    H --> R["Release audit/rollback record"]
~~~

**Điều kiện để mũi tên “cùng digest” đúng:** tất cả deployment steps phải lấy **chính artifact từ build đã kiểm tra** hoặc kho bất biến theo digest. Không được âm thầm chạy `npm run build` hay `docker build` mới ở step Staging/Production.

## 3. Phân biệt “đã kiểm thử mã” với “đã kiểm thử artifact”

### 3.1. Ba mức độ kiểm tra

1. **Source checks:** lint, unit tests, SAST trên commit nguồn; giúp phát hiện lỗi mã.
2. **Artifact checks:** hash, image scan/SBOM, chữ ký/attestation, test thực thi trên **đúng file/image build ra**; giúp xác định gói được phát hành.
3. **Deployment checks:** quyền triển khai, policy môi trường, kiểm tra sức khỏe runtime, database migration, quyền truy cập, phiên bản đang chạy; giúp xác định phiên bản đã lên môi trường an toàn.

Ví dụ `npm test` thành công **trước** `npm run build` là một tín hiệu tốt, nhưng nếu bundler tạo cấu hình sai ở file `dist/`, test trên source chưa chắc phát hiện. Với artifact quan trọng, cần có **integration/smoke test dùng gói tạo ra** hoặc chạy đúng container image đã push.

### 3.2. Câu hỏi reviewer phải trả lời

| Bằng chứng | Câu hỏi được trả lời | Không chứng minh được |
| --- | --- | --- |
| Git SHA | Commit nguồn nào được chọn? | Byte artifact thực sự là gì? |
| Test result của Pipeline | Job cụ thể nào đạt trên revision nào? | Artifact được deploy còn nguyên vẹn không? |
| `sha256sum -c` | File đã nhận trùng checksum được cung cấp? | Checksum có được lưu từ nguồn tin cậy không? |
| Registry digest | Image manifest/binary nào được dùng? | Runtime đã pull/đang chạy đúng digest đó chưa? |
| Deployment step Successful | Lệnh triển khai pipeline trả success | Dịch vụ ngoài hệ thống có healthy không? |
| Health endpoint + runtime revision | Instance phục vụ đang đáp ứng và báo revision | Tất cả đường nghiệp vụ đều đúng |
| Deployments history | Ai/chạy lúc nào/commit, diff và môi trường nào? | Mọi máy đã đồng nhất và không có drift ngoài Bitbucket? |

**Checksum là bước kiểm tra tính toàn vẹn, không tự là xác thực nguồn.** Nếu kẻ tấn công thay được cả `release.tgz` và `release.tgz.sha256` trong cùng thư mục, lệnh `sha256sum -c` vẫn có thể thành công. Với yêu cầu cao, lưu digest trong **release record được bảo vệ**, sử dụng kho artifact immutable và **ký/attest** artifact bằng danh tính CI được tin cậy.

## 4. Vì sao không build lại theo từng environment?

Giả sử nhóm triển khai:

~~~text
Thứ Hai 09:00: từ main chạy npm install → build v1 cho Test
Thứ Hai 14:00: từ main chạy npm install → build v1 cho Staging
Thứ Ba 10:00: từ main chạy npm install → build v1 cho Production
~~~

Trong khoảng thời gian đó:

- `main` có thể nhận thêm commit.
- Dependency transitive có thể thay đổi do không khóa phiên bản.
- Image tag `latest` có thể trỏ tới bản cập nhật mới.
- Node/JDK/OS runtime và build flags có thể khác.
- Artifact mới có thể chứa timestamp/generated code khác.

Ngay cả khi cả ba lần dùng cùng Git SHA, **artifact digest có thể khác**. Kiểm thử môi trường trước đó không còn là bằng chứng đầy đủ cho bytes ở production.

### Cách làm được khuyến nghị

~~~text
Commit A
  -> CI build artifact X
  -> Tests + quality gates đạt với X
  -> Test chạy X
  -> Staging chạy X
  -> Production chạy X
~~~

Atlassian gọi đây là **artifact-based deployment/promotion**: build một lần và dùng **manual steps** để đưa cùng artifact qua các môi trường. Mỗi môi trường vẫn có **cấu hình và secret riêng**; không có nghĩa dùng chung password/endpoint hay database.

| Khía cạnh | Build theo môi trường | Promote cùng artifact |
| --- | --- | --- |
| Biến động nguồn | Có thể lấy commit mới | Chốt commit khi build |
| Biến động dependency | Có thể có | Không rebuild artifact |
| Kiểm chứng byte | Phải đối chiếu nhiều build | Cùng hash/digest nếu được kiểm soát |
| Thời gian promote | Cần build lại | Chỉ tải/kiểm tra/deploy |
| Truy vết | Nhiều build IDs khó liên hệ | Một release ID xuyên Test/Stage/Prod |
| Rollback | Dễ phải rebuild bản cũ | Có thể redeploy bản lưu bất biến |
| Rủi ro | Lệch môi trường khó phát hiện | Phụ thuộc archive, checks và quyền deploy |

## 5. Các loại artifact nên dùng

### 5.1. File build

Ví dụ `dist/`, `app.jar`, `site.zip`, `release.tgz`, gói Helm, binary Go/Rust. Phù hợp khi deployment system nhận file hoặc trích xuất theo script an toàn.

### 5.2. Container image

Ví dụ một image OCI/Docker trong container registry. **Định danh khi deploy nên là `repository@sha256:<digest>`**, không chỉ `:latest` hoặc `:v1.4`. Tags rất thuận tiện để tìm release, nhưng nếu registry cho phép cập nhật tag, tag là một **tham chiếu có thể di chuyển**.

### 5.3. Package registry và release bundle

Artifact có thể là package npm/Maven/PyPI, Helm chart hoặc bundle đa thành phần. Với package registry, cần lưu package version, checksum/digest, provenance và policy immutable/retention phù hợp.

### 5.4. Không nhầm với Pipelines cache

| Thành phần | Để làm gì? | Phù hợp làm release artifact? |
| --- | --- | --- |
| **Pipelines artifacts (shared)** | Truyền file từ step build sang steps sau | **Có trong cùng pipeline**, ngắn hạn |
| **Pipelines artifacts (scoped)** | Logs/reports dành cho một step | **Không** dùng để promote qua steps |
| **Pipelines caches** | Tái sử dụng dependency tải về để tăng tốc | **Không**: không phải bằng chứng release |
| **Artifact repository** | Lưu gói versioned, bất biến, quản lý retention | **Có**, phù hợp nhiều ngày/tháng |
| **Container registry** | Lưu image và digest | **Có**, phù hợp triển khai container |
| **Git repository** | Lưu source code, pipeline definitions | Không nên dùng làm nơi chứa file build lớn hoặc secret |
| **Deployment manifest** | Ghi metadata và digest | Bằng chứng nhận dạng, nhưng không chứa bytes chính của ứng dụng |

## 6. Các giới hạn của Pipelines artifacts

Theo tài liệu **Pipeline artifacts** của Atlassian:

- Artifacts được lấy từ những file **nằm dưới `BITBUCKET_CLONE_DIR`** tại cuối step.
- Đường dẫn `artifacts` tính **tương đối từ thư mục clone**, có hỗ trợ glob.
- **Shared artifacts** được chuyển tới steps chạy sau; mỗi step tải về artifacts trước đó theo mặc định nếu không tắt.
- **Scoped artifacts** chủ yếu dành cho logs/reports, không truyền sang step khác.
- Giới hạn artifact **1 GB** theo tài liệu hiện hành.
- Artifacts được **xóa sau 14 ngày**; khi hết hạn, các manual steps phụ thuộc artifacts cũ có thể không còn chạy được.
- File được tải về từ artifacts có quyền mặc định **644**; nếu cần thực thi script tải về, phải kiểm tra và cấp quyền có chủ đích.

**Hai hậu quả quan trọng:**

1. Nếu cần đợi phê duyệt Production **hơn 14 ngày**, không dùng bản artifact ngắn hạn của Pipelines làm kho release duy nhất. Đẩy gói/digest vào artifact repository hoặc object storage có versioning/immutability và đủ quyền bảo vệ.
2. Nếu upload artifact thất bại hoặc đường dẫn không khớp glob, deployment step sau có thể không có file. **Phải kiểm tra tệp tồn tại và hash trước khi triển khai**, không coi step trước xanh là đủ.

### 6.1. Khai báo shared artifact dạng ngắn

~~~yaml
artifacts:
  - release.tgz
  - release.tgz.sha256
  - release.manifest
~~~

Danh sách này nằm dưới **step build**. Các bước deployment ở sau sẽ tải các tệp ấy theo cơ chế artifact sharing mặc định. Có thể dùng cấu hình `artifacts: upload:` theo schema mới để đặt tên và loại **shared** rõ ràng.

### 6.2. Tắt tải artifact không đúng lúc

~~~yaml
artifacts:
  download: false
~~~

Tùy chọn trên một **step triển khai** sẽ ngăn nó tải artifacts trước đó: đây là nguyên nhân thường gặp của `release.tgz: No such file or directory`. Chỉ dùng `download: false` khi step **không cần artifact** hoặc tự tải đúng phiên bản từ kho release riêng.

### 6.3. Không trộn artifacts từ parallel steps một cách ngẫu nhiên

Atlassian lưu ý artifacts do bước song song tạo ra **có thể chưa sẵn sàng cho những bước khác trong cùng nhóm parallel**. Nếu một step phải **ký hoặc đóng gói kết quả cuối**, nên đặt nó **sau khi** các bước test cần thiết hoàn thành và đọc một nguồn artifact rõ ràng.

## 7. Chuẩn bị môi trường Deployments trên Bitbucket Cloud

### 7.1. Điều kiện trước khi triển khai

- Repository Bitbucket Cloud đã **bật Pipelines**.
- File `bitbucket-pipelines.yml` tồn tại ở root của repository và được code review.
- Nhánh `main`/release branch được bảo vệ theo quy trình Git.
- Có scripts build/test/package tạo được artifact thật.
- Có môi trường **Test, Staging, Production** và endpoint riêng cho từng môi trường.
- Có người quản trị thiết lập **Deployments** và biến môi trường/permission tương ứng.
- Có quyền triển khai và rollback trong hệ thống đích; không đồng nhất với quyền merge PR.

### 7.2. Tạo hoặc quản lý môi trường

1. Mở **workspace → repository → More actions (…) → Settings**.
2. Trong nhóm **Pipelines**, chọn **Deployments**.
3. Kiểm tra/tạo environment kiểu **Test**, **Staging**, **Production**, đặt tên phù hợp với tổ chức.
4. Với mỗi environment, cấu hình **deployment variables**: ví dụ `DEPLOY_API_URL`, `SERVICE_NAME`, `DEPLOY_TOKEN` nếu ứng dụng đích cần.
5. Đánh dấu biến bí mật là **Secured**; đặt chính sách người được quyền deploy/branch restrictions theo gói.
6. Cập nhật `bitbucket-pipelines.yml` với `deployment: <environment name>` đúng **tên trong settings**.
7. Chạy pipeline sandbox trước, kiểm tra **Deployments dashboard** ghi đúng environment, commit và kết quả.

**Deployment variables** được áp cho bước có `deployment` tương ứng. Cùng biến `DEPLOY_API_URL` có thể là URL khác nhau ở Test/Staging/Production; đây là **cấu hình runtime**, không phải thay bytes của artifact.

### 7.3. Quy tắc thứ tự environment

Khi một pipeline có nhiều deployment steps hoặc stages, Bitbucket Cloud yêu cầu các **loại environment** theo thứ tự:

1. **Test** trước.
2. **Staging** tiếp theo.
3. **Production** cuối cùng.

Không bắt buộc phải có cả ba, nhưng nếu có thì **đúng thứ tự loại**; các environment thuộc cùng loại có thể sắp xếp riêng theo nhu cầu.

Ví dụ hợp lệ:

~~~text
Build/test → Deploy test → Deploy staging (manual) → Deploy production (manual)
~~~

Ví dụ có thể bị validation từ chối:

~~~text
Build/test → Deploy production → Deploy test
~~~

### 7.4. Vì sao phải gắn `deployment`?

Nếu step chỉ chạy lệnh `./deploy.sh` mà không khai báo `deployment`, nó có thể vẫn gọi API deploy bên ngoài, **nhưng không được Bitbucket nhận dạng/hiển thị đầy đủ như deployment step** trong bảng Deployments, và không có đúng phạm vi deployment variables/permissions.

Đây là nguyên nhân một số nhóm “đã triển khai thành công bằng CI” nhưng không trả lời được **môi trường nào đang gắn với commit nào** ở Bitbucket.

## 8. Tạo artifact đã qua kiểm thử và manifest

Giả sử dự án Node.js có:

~~~text
package.json             : npm scripts lint/test/build
package-lock.json        : lockfile đã commit
dist/                    : thư mục output sau npm run build
bitbucket-pipelines.yml  : pipeline definition
~~~

### 8.1. Build phải kết thúc khi test thất bại

~~~bash
set -eu
npm ci
npm run lint
npm test
npm run build
~~~

**Không dùng `npm test || true`**, và không chạy lệnh upload/deploy sau khi test fail. `npm ci` dùng lockfile để giảm biến động dependency, nhưng reproducibility vẫn chịu ảnh hưởng image/toolchain, registry và build scripts; cần pin image phiên bản/digest và review dependency.

### 8.2. Đóng gói output

~~~bash
test -d dist
test -n "$(find dist -type f -print -quit)"
tar -czf release.tgz -C dist .
sha256sum release.tgz > release.tgz.sha256
sha256sum -c release.tgz.sha256
~~~

Lệnh `tar` tạo file `release.tgz` chứa các file trong `dist/`; lệnh `sha256sum` tạo fingerprint của **đúng file vừa build**. Không cần ghi tên nhánh hiện tại vào tên file rồi dùng nó thay digest.

**Hạn chế:** ví dụ trên đóng gói **nội dung trong `dist/`**. Một ứng dụng Node.js runtime cần `node_modules` hoặc các file cấu hình khác có thể không chạy chỉ với `dist/`. **Release bundle phải chứa đủ thành phần mà môi trường triển khai cần** hoặc dùng image đã đóng gói runtime dependencies. Đây là quyết định theo kiến trúc ứng dụng, không phải ngầm định của Pipelines.

### 8.3. Ghi release manifest theo nguồn Bitbucket

~~~bash
printf 'workspace=%s\nrepository=%s\nsource_commit=%s\npipeline_build=%s\nartifact=%s\n' \
  "$BITBUCKET_WORKSPACE" \
  "$BITBUCKET_REPO_SLUG" \
  "$BITBUCKET_COMMIT" \
  "$BITBUCKET_BUILD_NUMBER" \
  "release.tgz" > release.manifest

cat release.manifest
~~~

`BITBUCKET_COMMIT` là Git commit hash kích hoạt build; `BITBUCKET_BUILD_NUMBER` là mã build tăng dần do Pipelines cung cấp. **Không sử dụng `date` hoặc branch name làm định danh artifact duy nhất** vì hai release có thể cùng ngày/cùng nhánh.

**Không ghi secrets vào manifest**. Tài liệu release có thể thêm PR IDs, Jira issue keys, commit URL, package versions, scan results và người phê duyệt; chỉ thêm dữ liệu công bố được theo chính sách.

### 8.4. Kiểm tra manifest trước mỗi lần deploy

~~~bash
set -eu
test -s release.tgz
test -s release.tgz.sha256
test -s release.manifest
sha256sum -c release.tgz.sha256
grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest
grep -Fx "workspace=$BITBUCKET_WORKSPACE" release.manifest
grep -Fx "repository=$BITBUCKET_REPO_SLUG" release.manifest
~~~

Nếu một byte trong `release.tgz` thay đổi mà checksum vẫn được giữ từ lần build, `sha256sum -c` sẽ **fail** và step phải dừng. Nếu trường `source_commit` không trùng `BITBUCKET_COMMIT` của **pipeline đang promote**, đó là **lỗi truy vết** — không được tự sửa manifest cho giống trạng thái hiện tại rồi tiếp tục.

### 8.5. Manifest không được “tự chứng nhận”

Lưu hai file `release.tgz` và `release.tgz.sha256` cùng thư mục **phát hiện hỏng dữ liệu vô tình**, nhưng một đối tượng sửa được cả hai vẫn có thể tạo cặp mới hợp lệ. Để tin cậy hơn:

- Tạo manifest từ CI identity đã được xác thực.
- Lưu **digest được phê duyệt** ở release registry/audit database có quyền chỉnh sửa hạn chế.
- Dùng **immutable versions/tags**, chữ ký artifact hoặc supply-chain attestation theo chính sách.
- Trước deploy đối chiếu digest với **nguồn phê duyệt độc lập**; không chỉ tin file được tải về.

## 9. Ví dụ `bitbucket-pipelines.yml`: build một lần, promote ba môi trường

Ví dụ hoàn chỉnh về **cơ chế tạo và xác minh artifact**, dùng **DRY RUN** ở các bước Deployments để người học có thể đọc/kiểm tra mà **không tự ý triển khai production**. Nó giả định dự án thực tế có npm scripts `lint`, `test`, `build` và `dist/` sau build.

~~~yaml
image: node:22-bookworm

pipelines:
  branches:
    main:
      - step:
          name: Build, test and package one release
          script:
            - |
              set -eu
              npm ci
              npm run lint
              npm test
              npm run build
              test -d dist
              test -n "$(find dist -type f -print -quit)"
              tar -czf release.tgz -C dist .
              sha256sum release.tgz > release.tgz.sha256
              printf 'workspace=%s\nrepository=%s\nsource_commit=%s\npipeline_build=%s\nartifact=%s\n' \
                "$BITBUCKET_WORKSPACE" \
                "$BITBUCKET_REPO_SLUG" \
                "$BITBUCKET_COMMIT" \
                "$BITBUCKET_BUILD_NUMBER" \
                "release.tgz" > release.manifest
              sha256sum -c release.tgz.sha256
          artifacts:
            - release.tgz
            - release.tgz.sha256
            - release.manifest

      - step:
          name: Deploy TEST - dry run
          deployment: test
          script:
            - |
              set -eu
              sha256sum -c release.tgz.sha256
              grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest
              grep -Fx "repository=$BITBUCKET_REPO_SLUG" release.manifest
              echo "DRY RUN: deploy identical verified artifact to TEST"

      - step:
          name: Promote to STAGING - dry run
          deployment: staging
          trigger: manual
          script:
            - |
              set -eu
              sha256sum -c release.tgz.sha256
              grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest
              grep -Fx "repository=$BITBUCKET_REPO_SLUG" release.manifest
              echo "DRY RUN: promote identical verified artifact to STAGING"

      - step:
          name: Promote to PRODUCTION - dry run
          deployment: production
          trigger: manual
          script:
            - |
              set -eu
              sha256sum -c release.tgz.sha256
              grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest
              grep -Fx "repository=$BITBUCKET_REPO_SLUG" release.manifest
              echo "DRY RUN: promote identical verified artifact to PRODUCTION"
~~~

### 9.1. Bốn ý cần nắm từ YAML

1. **`branches.main`:** chỉ branch pipeline cho `main` sử dụng chuỗi này. Các PR cần được review/merge checks **trước khi merge**, không phải vì thấy `main` trong YAML thì mọi PR tự được phê duyệt.
2. **Bước build:** tạo **duy nhất một `release.tgz`**, ghi manifest và checksum; khai báo nó là shared artifact.
3. **Bước Test, Staging, Production:** không có `npm ci` hoặc `npm run build`, chỉ dùng lại artifact được tải từ build step và kiểm tra SHA.
4. **`trigger: manual`:** staging/production cần người có quyền kích hoạt từ giao diện; một manual step phải đợi bước trước hoàn thành thành công. Không thể bỏ qua manual step nằm trước trong cùng chuỗi.

### 9.2. Đây là DRY RUN, không phải một quy trình deploy thật

Các dòng `echo "DRY RUN..."` **không đưa file lên server, registry hay Kubernetes**. Vì vậy có thể thấy step Deployments **Successful** dù chưa có phần mềm nào được thay đổi ở môi trường đó.

**Trước khi biến thành production pipeline**, thay đoạn dry-run bằng deployment adapter thực tế và thêm các kiểm tra:

- Đúng environment/endpoint, đúng artifact digest và source commit.
- Deployment credentials theo quyền tối thiểu.
- Release approval và audit.
- Thao tác upload/apply có idempotency, retry có kiểm soát.
- Health check sau deployment, kiểm tra đúng runtime version.
- Rollback khi health/acceptance criteria thất bại.

**Không đổi `echo` thành một lệnh `kubectl apply`/`aws deploy` bừa bãi** khi chưa biết ứng dụng, cluster, artifact format và IAM policy.

### 9.3. Hạn chế ví dụ với build image

Image `node:22-bookworm` được dùng cả ở deploy steps vì top-level `image` áp cho mọi step. Trong thực tế, deploy steps có thể chọn image nhẹ hơn chỉ chứa `curl`, `aws`, `kubectl` hoặc công cụ riêng, **miễn vẫn có công cụ kiểm checksum**, và không build lại release.

Muốn dùng image deployment công cụ đặc thù, đặt `image` trên step tương ứng:

~~~yaml
- step:
    name: Verify and deploy
    image: alpine:3.21
    deployment: staging
    trigger: manual
    script:
      - apk add --no-cache coreutils
      - sha256sum -c release.tgz.sha256
      - echo "Replace with approved deployment adapter"
~~~

Đoạn riêng này **chỉ minh họa syntax**, không ghép vào mọi pipeline và chưa thực hiện deployment thật. Kiểm tra image/package phù hợp phiên bản đang dùng.

## 10. Từ dry-run sang triển khai thật bằng adapter được kiểm soát

### 10.1. Yêu cầu đối với deployment adapter

Một script như `ci/deploy-verified.sh` (do dự án tự xây dựng và code review) nên nhận:

~~~text
--environment   test | staging | production
--artifact      đường dẫn release.tgz đã được kiểm tra
--sha256        checksum hex 64 ký tự
--source-commit Git SHA đã phê duyệt
--release-id    repo + build number + checksum
--dry-run       không thay đổi hệ thống, chỉ mô phỏng
~~~

Adapter **không** nhận một chuỗi “latest” tùy ý rồi tự build lại. Nó cần xác thực environment cho phép, đẩy **đúng byte** lên đích, ghi idempotency/release ID, kiểm tra trạng thái và trả **exit code khác 0 nếu không đạt**.

### 10.2. Ví dụ bước gọi adapter (không tự chạy)

~~~bash
set -eu
sha256sum -c release.tgz.sha256
grep -Fx "source_commit=$BITBUCKET_COMMIT" release.manifest

ARTIFACT_SHA256=$(cut -d ' ' -f 1 release.tgz.sha256)
test -n "$ARTIFACT_SHA256"

# Script này là thành phần do tổ chức tự triển khai, không phải CLI của Atlassian.
./ci/deploy-verified.sh \
  --environment "$BITBUCKET_DEPLOYMENT_ENVIRONMENT" \
  --artifact release.tgz \
  --sha256 "$ARTIFACT_SHA256" \
  --source-commit "$BITBUCKET_COMMIT" \
  --release-id "$BITBUCKET_REPO_SLUG-$BITBUCKET_BUILD_NUMBER"
~~~

**Lưu ý:** `ci/deploy-verified.sh` **không tồn tại trong bài học**; đây là **hợp đồng giao diện để nhóm tự triển khai**, không phải script chạy được ngay trong mọi repository. Nếu chưa có adapter, bước triển khai phải dừng thay vì giả báo “deployed”.

### 10.3. Tại sao đích cũng cần xác minh?

Một lệnh upload thành công nhưng mục tiêu giải nén sai file, đổi symlink nhầm version hoặc container orchestrator còn chạy image cũ sẽ làm dashboard và thực tế không khớp.

Vì vậy deployment adapter cần:

1. Ghi artifact vào đường dẫn/version bất biến hoặc registry đúng digest.
2. Kiểm digest **sau khi tải/đồng bộ** ở nơi thực thi.
3. Chỉ thay **active release pointer** sau khi gói đã hoàn chỉnh và policy cho phép.
4. Kiểm tra rollout/readiness, tối thiểu status và một smoke test nghiệp vụ.
5. Đọc lại runtime revision/digest đang phục vụ, ghi release record.
6. Trả lỗi nếu bất kỳ bước bắt buộc nào không đạt.

## 11. Promote container image bằng digest

Với ứng dụng container hóa, artifact được chuyển từ build tới deploy thường là **OCI image** trong registry. Thay vì đẩy tarball vào mỗi environment, CI build/push image một lần rồi các môi trường **pull cùng image digest**.

### 11.1. Build và đặt tag độc nhất

Ví dụ quy trình định danh:

~~~text
Source commit : a19f8b... (đầy đủ SHA trong biến)
Build number  : 841
Image tag     : registry.example.org/checkout-api:a19f8b-841
Registry digest:
  registry.example.org/checkout-api@sha256:5a4e... (64 hex)
~~~

Tag `a19f8b-841` giảm nguy cơ trùng so với `latest` nhưng **vẫn có thể bị ghi đè nếu registry cho phép**. Vì vậy:

- Bật **immutable tags** hoặc chính sách cấm overwrite nếu registry hỗ trợ.
- Lưu **digest từ registry** sau khi push thành công.
- Kiểm tra/scan **đúng image được push**, không chỉ Dockerfile/source.
- Ký/attest digest theo policy rồi promote cùng digest Test → Stage → Prod.
- Ở Kubernetes, cân nhắc chỉ định image bằng `@sha256:...` thay vì pull theo tag mutable.

### 11.2. Docker CLI minh họa (không điền credential production)

~~~bash
# Giả sử runner hỗ trợ Docker, registry và credential đã cấu hình an toàn.
set -eu
IMAGE_REPO="registry.example.org/checkout-api"
IMAGE_TAG="$BITBUCKET_COMMIT-$BITBUCKET_BUILD_NUMBER"
IMAGE_REF="$IMAGE_REPO:$IMAGE_TAG"

docker build --pull -t "$IMAGE_REF" .

# Test security/runtime trên đúng image theo policy trước khi phát hành.
# Không được bỏ qua check chỉ vì docker build đã thành công.

docker push "$IMAGE_REF"

# Sau push: truy vấn registry manifest digest bằng công cụ tin cậy
# hoặc output được xác thực của registry, rồi lưu dạng:
# registry.example.org/checkout-api@sha256:<full-digest>
~~~

**Đây là skeleton kỹ thuật**, không tự ghi digest do Docker push nếu chưa xác minh định dạng/tool/registry. Việc thu thập digest cần một bước cụ thể theo registry đang dùng (ECR/GCR/ACR/Bitbucket Container Registry...) và phải được code review.

### 11.3. Không xây lại image tại Production

~~~text
KHÔNG NÊN:
  Test:       docker build -t app:test .
  Staging:    docker build -t app:staging .
  Production: docker build -t app:production .

NÊN:
  CI build + scan + push -> image@sha256:XYZ
  Test       -> deploy image@sha256:XYZ
  Staging    -> deploy image@sha256:XYZ
  Production -> deploy image@sha256:XYZ
~~~

Ngay cả khi Production sử dụng config và secret riêng, **code/image digest không đổi**. Nếu cần thay API endpoint theo môi trường, ưu tiên runtime configuration hoặc secret injection thay vì rebuild code chỉ để đổi biến môi trường.

### 11.4. Supply-chain evidence

Một release có thể kèm **SBOM**, kết quả SAST/dependency scan, chứng thực build identity, digest và chữ ký. Policy nên xác nhận:

- Identity của nguồn build đáng tin cậy, không phải untrusted PR runner tùy ý.
- Build đã chạy trên commit của nhánh đích được phê duyệt.
- Image/artifact digest trùng record phê duyệt.
- Scanner/quality gate đã kiểm **chính digest** đó.
- Có quy tắc xử lý exception lỗ hổng được phê duyệt và hết hạn.

**Code Insights report PASSED không tự là deployment permission**, cũng không tự đảm bảo runner/registry không bị xâm nhập. Các lớp kiểm soát độc lập cần được liên kết với release identity.

## 12. Truy vết artifact tới commit, PR và Jira

### 12.1. `BITBUCKET_COMMIT` dùng khi nào?

Trong Pipelines, biến `BITBUCKET_COMMIT` biểu thị commit triggering build. Với **pipeline trên `main` sau merge**, đây là nguồn thích hợp để định danh revision release. Với **pull request pipeline**, commit/build context có thể phản ánh revision dùng cho kiểm thử PR, và Atlassian có thể merge destination vào working branch để kiểm tra; **không coi mọi PR build SHA là commit cuối được đưa lên main**.

Quy trình phát hành khuyến nghị:

1. Developer tạo feature branch có Jira issue key.
2. Tạo PR, chạy kiểm thử trên PR và nhận code review.
3. Merge checks đạt, người có quyền merge vào `main`.
4. Pipeline `branches.main` chạy trên commit được lựa chọn từ main.
5. Artifact được tạo và manifest ghi **`BITBUCKET_COMMIT` của release build**.
6. Các deployment steps promote artifact của pipeline ấy.
7. Dashboard Deployments và Jira Development hiển thị dấu vết tương ứng khi tích hợp.

**Không dùng một build đã pass của feature branch như thể nó chính là artifact production trên main** nếu chưa đối chiếu commit/build sau merge và không có policy promotion riêng đảm bảo tương đương.

### 12.2. Dấu vết nên lưu

| Trường | Nguồn | Vì sao quan trọng |
| --- | --- | --- |
| `workspace`/`repository UUID` | Bitbucket | Không nhầm repositories cùng tên ở workspace khác |
| `source commit SHA` | `BITBUCKET_COMMIT` | Chỉ ra mã nguồn build |
| `pipeline UUID` / `BUILD_NUMBER` | Pipelines | Chỉ ra lần build và logs |
| `artifact name/version` | Release pipeline | Tên đối tượng được phát hành |
| `artifact sha256/digest` | Hash hoặc registry | Chứng minh byte được chọn |
| `PR ID` và reviewers | Bitbucket | Truy ngược lý do code được chấp thuận |
| `Jira keys` | Commit/PR + Jira integration | Truy nguyên yêu cầu/bug |
| `environment` | Deployments | Test, Staging, Production |
| `deployment ID/status/time` | Deployments | Lần triển khai cụ thể |
| `deployer/approval ID` | Permissions/change management | Trách nhiệm người thực hiện |
| `runtime observed digest` | Ứng dụng/orchestrator | Chứng minh môi trường thực đang chạy đúng |

### 12.3. Dùng Jira issue key trong Git

~~~text
Branch   : feature/PAY-247-discount
Commit   : PAY-247 fix: validate coupon expiry
PR title : PAY-247: reject expired coupons
~~~

Nếu workspace Bitbucket đã kết nối Jira đúng, những issue keys xuất hiện trong commit/PR có thể được liên kết với **Development/Deployment information** trên Jira. **Đặt key trong message không tự chuyển Jira status thành Done hay tạo ticket mới** nếu không có cấu hình Smart Commits/automation riêng.

### 12.4. Vì sao deployment diff có ích?

Bitbucket Deployments có thể hiển thị danh sách commits và **file diff giữa deployment mới với deployment trước** ở một environment. Đây là công cụ giúp reviewer/QA/incident response trả lời:

- Có những commit nào mới được đưa lên Production?
- Những Jira work items nào có khả năng liên quan?
- Khác biệt giữa bản Production hiện tại và bản ngay trước là gì?
- Khi rollback, phạm vi thay đổi nào bị đảo?

Tuy nhiên, diff của source commits **không tự chứng minh** file runtime đang chạy trùng artifact digest; cần thêm kiểm tra integrity và trạng thái thực tế.

## 13. Theo dõi từ Deployments dashboard

### 13.1. Đường đi trong giao diện

1. Mở **Bitbucket Cloud → workspace → repository**.
2. Chọn **Deployments** trong thanh bên repository.
3. Quan sát các environment cards **Test, Staging, Production** hoặc tên tùy chỉnh.
4. Chọn một **environment** để xem lịch sử triển khai.
5. Mở deployment cụ thể để xem **status, thời gian, pipeline, commits/diff, người trigger** nếu là bước thủ công.
6. Mở **pipeline number** để đọc log step, artifact/checksum output và nguồn build.
7. Nếu có Jira integration, theo link Jira issues được liên kết.
8. Đối chiếu release manifest và môi trường đích bằng health/version endpoint thực.

### 13.2. Hiểu các trạng thái

| Trạng thái/hiện tượng | Kết luận được | Cần xác minh thêm |
| --- | --- | --- |
| Pipeline `Successful` | Các bước pipeline được đánh giá thành công | Adapter có thực sự deploy không, health thế nào? |
| Deployment `Successful` | Deployment step kết thúc thành công | Runtime revision/digest và tác động nghiệp vụ |
| Deployment `Failed` | Bước deploy báo lỗi | Có thay đổi nửa chừng tại đích không? |
| Deployment `Paused` | Một bước đang chờ do đồng thời/permission hoặc điều kiện khác | Không được tự coi là không có tác động |
| Staging xanh, Production chưa chạy | Artifact đã qua một bước staging trong pipeline | Production chưa chắc có cùng artifact |
| Một release được Redeploy | Bitbucket thực hiện lại deployment step | Runtime đã quay về đúng digest mong muốn? |

Nếu nhóm sử dụng **lệnh deploy tự viết nhưng không khai báo `deployment`**, bảng Deployments có thể không phản ánh đúng sự kiện phát hành. Gắn `deployment` và sử dụng adapter có kiểm tra để tránh dashboard chỉ là trang trí.

### 13.3. Trạng thái deployment ngay tại PR

Tài liệu Cloud **Track deployment status on pull requests** mô tả cột **Deployments** trong danh sách PR:

1. Mở repository → **Pull requests**.
2. Tại cột **Deployments**, xem biểu tượng/trạng thái gắn từng PR.
3. Chọn biểu tượng để thấy những environments và trạng thái.
4. Chọn tên environment để mở deployment summary.

Tính năng này yêu cầu repository bật Pipelines, đã có environment và sử dụng `deployment` trong YAML. Bitbucket theo dõi **theo commit và environment**; trạng thái của commit mới nhất của PR được đối chiếu với các triển khai tương ứng.

**Giới hạn quan trọng:** nếu redeploy bản cũ qua **nút Redeploy của Bitbucket**, trạng thái của PR mới hơn không còn hiện “đang deploy” vào environment đã rollback. Nhưng **thủ công chạy một pipeline cũ mà không dùng Redeploy** có thể không cập nhật việc loại trạng thái PR mới một cách tương đương. Vì vậy sau rollback cần đối chiếu **runtime revision thực tế**, không chỉ cột PR.

## 14. Quyền triển khai và phê duyệt production

### 14.1. Merge permission không phải deploy permission

Một lập trình viên có quyền merge PR vào `main` không mặc nhiên được phép:

- Triển khai production lúc bất kỳ.
- Đọc token production.
- Thay deployment environment config.
- Bỏ qua kiểm tra security/compliance.
- Chạy runner có network/credential đặc quyền.

**Tách quyền source integration khỏi quyền release execution** giúp giảm rủi ro một PR vô tình gây deployment ngoài kiểm soát.

### 14.2. Manual steps

Trong Pipelines:

~~~yaml
- step:
    name: Promote to Production
    deployment: production
    trigger: manual
    script:
      - echo "DRY RUN; confirm promotion only after approvals"
~~~

Lệnh `trigger: manual` yêu cầu người có quyền kích hoạt; **không phải** bản thân một cuộc review độc lập về bảo mật artifact. Một user có thể bấm manual step nhưng vẫn cần deployment permissions/environment policy. Manual steps cũng phải chờ các bước trước hoàn thành và **không được skip tùy ý**.

### 14.3. Custom deployment permissions (Cloud Premium)

Atlassian nêu **custom deployment permissions** chỉ có cho **Cloud Premium**:

1. Repository admin mở **Settings → Pipelines → Deployments**.
2. Chọn môi trường, ví dụ **production**.
3. Tại **Deployment permissions**, chọn giới hạn những users/groups được phép deploy.
4. Thêm đúng những người/nhóm có quyền theo release policy.
5. Kiểm tra người thực hiện phải có **quyền write** cần thiết cho Pipelines, ngoài việc được liệt kê.
6. Thử deployment sandbox để xác minh người không được phép **không thể triển khai**.

Theo tài liệu, custom permissions có thể **dừng cả pipeline tự động/scheduled** và yêu cầu người được phép tiếp tục. **Không giả định “pipeline chạy tự động trên main” được miễn deployment permission**. Nếu gói không phải Premium, thiết kế gate qua các quyền/sự phê duyệt khác; không tuyên bố đã có tính năng không thuộc gói.

### 14.4. Deployment checks bằng Forge (beta 12/2026)

Atlassian đã có **Deployment checks** dạng **beta**, dùng Forge apps để đánh giá điều kiện **pre-deployment** hoặc **on-deployment**. Có thể bật ở workspace và thêm checks theo environment tại workspace/project/repository settings.

Ví dụ policy:

~~~text
Chỉ cho phép Production khi:
  artifact digest thuộc release approved
  security scan trên digest = PASSED
  Jira change ticket ở trạng thái Approved
  staging health check = SUCCESS
  change window hợp lệ
~~~

Với Cloud **Premium**, check có thể được đánh dấu **Required** để **chặn triển khai** khi fail; nếu không required, phải xác minh hành vi advisory thực tế. Vì tính năng còn beta, không xem nó là điều kiện sẵn có trên mọi workspace hay bảo đảm thay thế toàn bộ phê duyệt của tổ chức.

**Đừng nhầm deployment checks với PR merge checks:** merge checks xem PR đủ điều kiện tích hợp mã chưa; deployment checks xem release/artefact đủ điều kiện đi vào môi trường đích chưa.

## 15. Secret, deployment variables và OIDC

### 15.1. Biến môi trường theo environment

Giả sử cùng artifact chạy:

~~~text
TEST:
  DEPLOY_API_URL = https://deploy-test.example.org
  DEPLOY_TOKEN   = <test credential>

STAGING:
  DEPLOY_API_URL = https://deploy-staging.example.org
  DEPLOY_TOKEN   = <staging credential>

PRODUCTION:
  DEPLOY_API_URL = https://deploy-prod.example.org
  DEPLOY_TOKEN   = <prod credential>
~~~

Các giá trị `<...>` chỉ là placeholder, **không điền token thật vào YAML hoặc tài liệu**. Biến `DEPLOY_TOKEN` nên được đặt **Secured** trong đúng environment; không cho test step nhận prod secret khi không cần.

Atlassian mô tả thứ tự ưu tiên runtime variables:

~~~text
Pipeline > Deployment > Repository > Workspace
~~~

Do đó một **pipeline variable cấp cao** có thể ghi đè cấu hình khác nếu được khai báo; cần thiết kế không cho người không được phép override những biến quyết định production endpoint/role.

### 15.2. OIDC thay vì long-lived cloud credentials

Với AWS/GCP/Vault hoặc dịch vụ hỗ trợ **OpenID Connect**, có thể cấu hình Pipelines để lấy **short-lived credentials** theo identity của step, thay vì lưu access key dài hạn.

~~~yaml
- step:
    name: Deploy using short-lived identity
    deployment: production
    oidc: true
    trigger: manual
    script:
      - echo "Configure cloud IAM trust; exchange OIDC for temporary credentials"
      - echo "Do not print BITBUCKET_STEP_OIDC_TOKEN"
~~~

**Đây chỉ là ví dụ cách bật OIDC**, chưa thực hiện exchange/deployment. Admin hệ thống đích phải giới hạn **issuer, audience, repository UUID, environment UUID, branch/trust claims** theo khả năng IAM; không tin một token chỉ vì được cấp từ cùng workspace. Trên AWS, trust policy nên ràng buộc **repo + deployment environment**, không mở role deploy production cho mọi repository trong workspace.

### 15.3. Self-hosted runner và secret

- Runner của nhóm có thể kết nối mạng nội bộ; cần tách **CI test runner** khỏi **production deploy runner** nếu có rủi ro.
- Đừng cấp token production cho PR pipeline từ fork/người đóng góp không tin cậy.
- Không log secret, OIDC token hoặc output lệnh `env` trong deployment step.
- Không mount Docker socket hay kubeconfig đặc quyền cho mọi build container.
- Định kỳ rotate/revoke credentials, dùng audit và môi trường deployment permissions.
- Bảo vệ file `bitbucket-pipelines.yml`, deployment scripts và image references bằng code review/branch restrictions.

## 16. Kiểm tra trước khi triển khai: release readiness

### 16.1. Các preconditions

Trước khi Production deploy, xác minh:

1. **Đúng release:** repository, source SHA, build ID, artifact digest trùng release approved.
2. **Code review:** PR liên quan đã merge vào nhánh được bảo vệ theo chính sách; merge checks, CI và test không bị bỏ qua.
3. **Security gate:** SAST/DAST/dependency scan và image scan/SBOM theo mức rủi ro; findings/waiver hợp lệ.
4. **Môi trường:** Test và Staging đã thực sự triển khai **cùng digest**, có health/integration acceptance đạt.
5. **DB migration:** tương thích ngược hoặc có kế hoạch đổi schema an toàn.
6. **Phê duyệt:** change/release approval có người chịu trách nhiệm, window triển khai và phương án rollback.
7. **Quyền:** người/agent triển khai được cho phép trong môi trường đúng, token ngắn hạn/ít quyền.
8. **Tài nguyên:** target runtime còn capacity, registry/file store truy cập được và môi trường đích không có deployment xung đột.

**Không sử dụng “staging successful” của một artifact khác hoặc một commit trước đó** để phê duyệt release hiện tại. Approval record nên gắn **digest + source SHA**, không chỉ tên branch.

### 16.2. Release readiness manifest

~~~json
{
  "release_id": "checkout-api/841",
  "workspace": "commerce",
  "repository": "checkout-api",
  "source_commit": "1111111111111111111111111111111111111111",
  "pipeline_build_number": 841,
  "artifact_name": "release.tgz",
  "artifact_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "test_result": "PASSED",
  "staging_deployment": "DEPLOY-111",
  "staging_digest_verified": true,
  "change_request": "CHG-2026-041",
  "approved_for_production": false
}
~~~

Đây là **schema minh họa của hệ thống release nội bộ**, không phải REST API payload chuẩn của Bitbucket. Các trạng thái `PASSED`, `approved_for_production` phải được lấy từ **nguồn đáng tin cậy** có quyền và audit, không phải một JSON do tác giả PR tự sửa.

### 16.3. Chính sách khi một điều kiện thiếu

| Tình huống | Quyết định an toàn |
| --- | --- |
| Manifest thiếu source commit | **BLOCK** và xác định nguồn build |
| Artifact digest khác bản đã kiểm | **BLOCK**, không tự cập nhật checksum để cho qua |
| Staging chạy artifact khác | **BLOCK**, chạy lại staging với đúng digest |
| Scanner timeout/không có report | **PENDING/FAIL-CLOSED**, không coi là PASSED |
| Approval record chỉ ghi `main` | Yêu cầu gắn source SHA/digest chính xác |
| Production deployment đang chạy | Chờ/kiểm tra concurrency, không ghi đè vô điều kiện |
| Người bấm manual step thiếu quyền | Không nâng quyền; xử lý theo deployment permissions |
| Kho artifact trả 404 | Không rebuild từ main để “thay thế” một cách im lặng |

## 17. Post-deployment verification: xác minh phiên bản thực sự chạy

### 17.1. Tại sao HTTP 200 chưa đủ?

Một deployment adapter có thể trả `200` sau khi API orchestration tiếp nhận lệnh, nhưng:

- Pods/instances đang tải image.
- Một instance cũ vẫn phục vụ traffic.
- Health endpoint của load balancer trả OK dù một phần cluster sai version.
- Migration chạy chậm hoặc chưa hoàn tất.
- Feature flags/database state không tương thích.

**Deployment completed** là một trạng thái vận hành; cần post-deployment validation để chắc runtime đã thực sự đạt mục tiêu.

### 17.2. Runtime version endpoint

Nếu dự án chủ động cung cấp endpoint nội bộ:

~~~json
{
  "service": "checkout-api",
  "source_commit": "1111111111111111111111111111111111111111",
  "build_number": 841,
  "artifact_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "ready": true
}
~~~

Đây là **response giả lập**, không phải endpoint Bitbucket mặc định. Ứng dụng có thể công bố commit/build ID và digest ở health/version metadata, nhưng không nên trả thông tin nhạy cảm cho client công cộng khi không cần.

### 17.3. Các bước kiểm chứng

1. Đợi deployment controller báo rollout complete, có deadline.
2. Đối chiếu **runtime image digest/file hash** với release record.
3. Kiểm tra `/healthz` hoặc cơ chế readiness qua network **đúng environment**, không phải localhost của runner nếu môi trường khác.
4. Chạy một smoke test phi phá hoại: đọc dữ liệu kiểm thử, kiểm tra API contract và quyền truy cập.
5. Theo dõi error rate, latency, resource utilization và database connections trong giai đoạn quan sát.
6. Ghi kết quả môi trường/commit/digest, thời gian và người chịu trách nhiệm.
7. Nếu fail, xử lý rollout/rollback theo runbook, **không ghi “Successful” chỉ vì upload artifact hoàn tất**.

### 17.4. Kiểm tra nhiều instance

Nếu Production có 10 pods, một lần gọi `GET /version` qua load balancer **có thể chỉ trúng một pod**. Cần kiểm tra trạng thái rollout/orchestrator hoặc thống kê **tất cả instance** được điều phối, xác nhận image digest/ready replicas đạt số mong muốn.

Đây cũng là lý do **drift detection** nên dựa trên trạng thái đích chứ không chỉ deployment history.

## 18. Database migration, feature flags và phát hành an toàn

Một artifact bất biến không có nghĩa mọi thay đổi schema/database đều rollback được. Ví dụ artifact mới yêu cầu cột mới, nhưng cột đã bị drop khi migration; quay image cũ có thể làm ứng dụng không chạy được.

### 18.1. Ưu tiên expand/contract

~~~text
Release N:
  Add nullable/new column, index, code hỗ trợ cả schema cũ và mới

Release N+1:
  Backfill dữ liệu và chuyển traffic/feature flag từ từ

Release N+2:
  Sau khi mọi instance đã nâng cấp, mới remove đường tương thích cũ
~~~

Quy trình này giảm khả năng rollback artifact trở thành **không thể rollback data**. Migrations cần có bằng chứng staging, backup và kế hoạch xử lý dữ liệu theo nghiệp vụ.

### 18.2. Feature flag không thay đổi artifact

Một bản code có thể được deploy tới Production nhưng tính năng mới còn tắt. Khi bật flag, đó là **một hành động phát hành tính năng riêng**, cần quyền/giám sát. Truy vết nên phân biệt:

- **Code deployed**: artifact digest X đang chạy.
- **Feature released**: flag đã được bật cho nhóm người dùng cụ thể.

Không coi deployment thành công là bằng chứng tính năng đã được bật cho mọi khách hàng.

## 19. Concurrency: hai pipeline không được ghi đè một environment tùy ý

Bitbucket Deployments có **deployment concurrency control**: khi một environment đang có deployment, những pipeline muốn deploy vào cùng environment có thể được **paused**. Sau khi deployment trước hoàn thành, operator có thể **resume** bước tạm dừng hoặc rerun pipeline theo hướng dẫn.

### 19.1. Ví dụ tranh chấp

~~~text
09:00 Pipeline #841: deploy Production digest A (đang chạy)
09:01 Pipeline #842: deploy Production digest B (đến sau)
09:02 Bitbucket Deployments: #842 bị paused, không ghi đè ngay
09:10 #841 hoàn tất; người vận hành xem #842 và quyết định Resume
~~~

**Không mặc định việc resume #842 luôn đúng**: trong lúc chờ, có thể xuất hiện incident, change freeze hoặc rollback. Khi tiếp tục, cần **đánh giá lại release readiness, artifact digest và trạng thái môi trường**.

### 19.2. Concurrency control không thay thế idempotency

Khi lệnh deploy đã chạy nhưng client nhận timeout, một lần retry có thể kích hoạt thao tác trùng. Adapter nên có **release ID hoặc idempotency key** theo environment + digest + change request, và kiểm tra runtime trước khi làm lại.

Ví dụ:

~~~text
dedup key:
  repository UUID + environment UUID + artifact SHA256 + release approval ID
~~~

Nếu cùng digest đã được deploy thành công và health đạt, request lặp có thể là **NO-OP**. Nếu deployment trước dở dang, cần **RECONCILE**; không coi `409` hoặc timeout là lý do force deploy lại.

## 20. Rollback và Redeploy artifact đã lưu

### 20.1. Rollback là deploy một release cụ thể, không phải git reset

Nếu Production gặp lỗi sau release B, rollback thường là **chuyển runtime về artifact A đã lưu và đã biết khỏe**. Không nên tự chạy:

~~~bash
# Không làm điều này như một "rollback deployment" tự động:
git reset --hard HEAD~1
git push --force origin main
~~~

Force push vào nhánh bảo vệ phá lịch sử/PR review và không chắc môi trường production đổi phiên bản. **Release rollback** phải làm trên hệ thống deployment/artifact, ghi lại phiên bản/digest đã khôi phục; việc revert commit Git nếu cần là một luồng thay đổi mã **riêng qua PR và checks**.

### 20.2. Bitbucket Redeploy

Theo tài liệu **Set up and monitor deployments**:

1. Vào repository → **Deployments**.
2. Mở environment và deployment thành công cũ muốn chạy lại.
3. Chọn **Redeploy** nếu nút khả dụng.
4. Xem thông tin sẽ redeploy, quyền, thay đổi và tác động tới môi trường.
5. Xác nhận theo quy trình được phê duyệt.
6. Theo dõi pipeline/deployment status và health thực.

Để nút **Redeploy** dùng được, Atlassian nêu các điều kiện bao gồm **initial deployment step đã thành công**, **deployment permissions cho phép** và **artifacts chưa hết hạn**.

Nếu deployment cũ quá **14 ngày**, đừng trông chờ artifact nội bộ Pipelines còn tồn tại. Cần lấy artifact **đúng digest** từ kho lưu dài hạn hoặc chạy quy trình khôi phục đã thiết kế riêng.

### 20.3. Các giới hạn cần ghi rõ

- Redeploy một build cũ **không tự rollback database migrations**.
- Deployments dashboard chưa chắc biết các thao tác chỉnh ngoài Pipelines/Bitbucket.
- Mở lại manual step của pipeline cũ **không nhất thiết cập nhật PR deployment visibility** giống như nút Redeploy.
- Khi rollback, cần kiểm tra **version thực, checksum/digest, health và tác động dữ liệu**.
- Không xóa artifact B vừa gây lỗi trước khi có forensic/audit nếu chính sách yêu cầu giữ.

### 20.4. Lưu trữ ngoài cho rollback dài hạn

Đối với release sống nhiều tháng, sử dụng S3/Artifactory/Nexus/OCI registry hoặc giải pháp được tổ chức duyệt:

~~~text
releases/
  checkout-api/
    a19f8b.../
      841/
        release.tgz
        release.tgz.sha256
        release.manifest
        sbom.json
        attestations/
~~~

Kho lưu cần **immutable/versioned path**, không ghi đè bản cũ; truy cập read/deploy và upload/publish được tách quyền. Có thể dùng retention/object lock khi yêu cầu, nhưng phải tính chi phí và chính sách dữ liệu.

## 21. Tình huống thực hành: từ PR PAY-247 đến Production

**Bối cảnh:** nhóm Checkout vận hành repository private `commerce/checkout-api` và Jira space `PAY`. PR `PAY-247` sửa logic coupon hết hạn; ứng dụng Node.js có bộ build tạo `dist/` và môi trường Test/Staging/Production đã định nghĩa trong Bitbucket.

### Giai đoạn A — Kiểm tra mã nguồn

1. Developer tạo branch `feature/PAY-247-coupon-expiry`.
2. Commit có key `PAY-247`, push và tạo PR vào `main`.
3. Reviewer kiểm diff, security/quality reports, task chưa giải quyết.
4. Bitbucket Pipelines PR kiểm lint, unit/integration tests.
5. Merge checks áp đúng branch: approvals, no changes requested/unresolved tasks, successful builds.
6. Người có quyền merge PR; nếu Cloud Free/Standard chỉ cảnh báo thay vì enforce theo gói, nhóm phải có kiểm soát bổ sung.

### Giai đoạn B — Build release trên main

1. Pipeline `branches.main` chạy trên commit sau merge.
2. `npm ci`, lint, test và build thành công.
3. Tạo `release.tgz`, checksum SHA-256 và `release.manifest`.
4. Pipeline lưu cả ba làm shared artifacts.
5. Ghi release record: commit SHA, build number, artifact SHA256, PR/Jira và scan evidence.

### Giai đoạn C — Deploy Test

1. Deployment step `deployment: test` tải đúng shared artifacts.
2. Kiểm tra checksum và manifest trùng build.
3. Adapter triển khai vào Test bằng quyền test-only.
4. Chạy smoke test/health, ghi observed digest.
5. Bitbucket Deployments ghi deployment và linked commits.

### Giai đoạn D — Promote Staging

1. Người có quyền chọn **Run** tại manual Staging step.
2. Không chạy lại build; dùng cùng checksum.
3. Kiểm tra migrations/feature flags và test acceptance.
4. Lưu staging deployment ID, thời gian, artifact digest, health.
5. Nếu staging fail, không mở Production step.

### Giai đoạn E — Promote Production

1. Release owner xem approval, change window, security gate và staging evidence.
2. Người có quyền chạy manual Production step theo permissions.
3. Adapter xác minh digest đã duyệt và triển khai vào Production.
4. Kiểm tra runtime version trên mọi replica, business smoke test và metrics.
5. Ghi lại deployment ID/PR/Jira, source SHA/digest và tình trạng cuối.

### Biên bản nghiệm thu

~~~text
Repository        : commerce/checkout-api
PR / Jira         : #247 / PAY-247
Build commit      : <40-char SHA>
Pipeline ID/build : <UUID> / <number>
Artifact          : release.tgz
Artifact SHA256   : <64-char digest>
Tests/security    : PASSED (links to evidence)
Test             : deployment ID / observed digest / healthy?
Staging          : deployment ID / observed digest / healthy?
Production       : deployment ID / observed digest / healthy?
Deployer         : <approved identity>
Change approval  : <change ticket>
Rollback target  : <previous healthy digest>
Result           : COMPLETED / FAILED / RECONCILE
~~~

**Tiêu chí đạt:** người học chứng minh được **một artifact digest xuyên các environments**, truy được **commit nguồn + pipeline**, và đối chiếu **runtime thật**. Nếu chỉ có ảnh screenshot step Deployments xanh mà không có artifact hash/manifest hoặc runtime check, chưa đủ đáp ứng tiêu chí.

## 22. Ma trận kiểm thử release traceability

| Kịch bản | Trạng thái đầu vào | Kết quả mong muốn |
| --- | --- | --- |
| Build/test thành công | Source SHA A, artifact X | Manifest A/X, upload shared artifacts |
| Unit test thất bại | Source SHA A | **Dừng trước package/deploy**, không có release pass |
| Artifact bị sửa một byte | Checksum vẫn của X | `sha256sum -c` thất bại, **BLOCK** |
| Manifest thuộc commit B | Pipeline hiện tại SHA A | **BLOCK**, không sửa manifest cho khớp giả |
| Cùng SHA nhưng rebuild khác bytes | Digest X ≠ Y | Coi là **artifact khác**, không tự promote như X |
| Thử Staging sau 15 ngày | Pipelines artifact đã hết hạn | Dùng kho release bất biến hoặc tạo quy trình mới có approval |
| Test và Staging cùng hash | X/X | Có bằng chứng cùng bytes nếu nguồn hash tin cậy |
| Test X, Production Y | Digest lệch | **BLOCK/INVESTIGATE**, tìm nguyên nhân |
| Production manual step bị từ chối | User không có permission | Không nâng quyền hoặc bypass |
| Hai deployments cùng environment | Một đang chạy | Bước sau **paused**, cần operator đánh giá |
| CI báo 2xx nhưng runtime chạy bản cũ | Observed digest ≠ approved | **FAIL/RECONCILE**, không ghi release khỏe |
| Health fail sau deploy | Artifact đúng X nhưng service lỗi | Rollback/mitigation theo runbook |
| Redeploy bản cũ qua nút Bitbucket | Old artifact còn trong retention | Kiểm tra quyền, status, runtime và PR tracking |
| Kéo image bằng tag `latest` | Tag bị cập nhật | Từ chối nếu không xác định digest approved |
| Scanner report thiếu | Không có evidence trên artifact X | **PENDING/FAIL-CLOSED**, điều tra |
| Database migration irreversible | Bản cũ không đọc schema mới | Không rollback máy móc; dùng kế hoạch DB riêng |
| Jira link còn nhưng artifact không có | Release record thiếu bytes | Không xem link Jira là bằng chứng có thể redeploy |

## 23. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Deployment step không tìm thấy `release.tgz` | Step build chưa khai artifact, path sai hoặc `download: false` | Kiểm tra artifact upload/download và tệp trong clone dir |
| Build xanh nhưng `dist/` rỗng | Build script không tạo output như mong đợi | Kiểm tra `test -d` và file count trước package |
| `sha256sum -c` báo FAILED | Tệp bị thay đổi/hỏng hoặc checksum sai | Dừng, truy nguồn artifact; không tính lại checksum để cho qua |
| Manifest source SHA khác pipeline | Lấy artifact từ run khác hoặc ghi manifest sai | Đối chiếu `BITBUCKET_COMMIT` và pipeline build ID |
| Staging có bản khác Test | Rebuild lại hoặc lấy tag mutable | Promote cùng digest, kiểm tra nơi tải |
| Production chạy bản mới dù có manual approval cũ | Manual step không gắn release identity | Approval phải gắn digest và kiểm tra lại trước chạy |
| Không thấy environment trên Deployments | Thiếu `deployment` hoặc tên môi trường sai | Kiểm tra settings, YAML, order loại môi trường |
| Pipeline báo deployment order invalid | Production được đặt trước Test/Staging | Sắp theo nhóm Test → Staging → Production |
| Manual step không chạy được | Bước trước fail/chưa xong hoặc artifacts expired | Sửa CI, xem retention 14 ngày |
| Manual step sau 14 ngày bị khóa | Internal artifacts đã hết hạn | Dùng kho artifact dài hạn/release workflow đã phê duyệt |
| Production permission từ chối | Custom Premium deployment permission/role chưa cho phép | Nhờ owner xử lý, không tự nâng quyền |
| Pipeline auto bị paused tại Prod | Deployment permissions yêu cầu người cho phép | Kiểm tra quyền và yêu cầu resume đúng người |
| Step deploy báo xanh nhưng server chưa cập nhật | Adapter chỉ submit request, không chờ rollout | Kiểm tra controller + runtime digest/health |
| Health pass một node nhưng node khác cũ | Rollout chưa hoàn tất trên mọi replica | Kiểm tra tất cả pods/instances và load balancer |
| Redeploy nút bị disable | Initial deploy fail, permissions hoặc artifacts expired | Kiểm tra điều kiện Redeploy và archive |
| Rollback ảnh hưởng database | Migration không tương thích ngược | Dùng expand/contract và kế hoạch data recovery |
| PR Deployments hiện sai sau rollback manual | Không dùng Bitbucket Redeploy hoặc deployment ngoài Pipelines | Đối chiếu runtime thực và sử dụng workflow tracking chính thức |
| Jira không hiện deployment | Jira–Bitbucket chưa link hoặc commit thiếu issue key | Kiểm tra integration, issue key, permission/sync |
| Registry image `:latest` trỏ bản mới | Tag bị ghi đè | Deploy theo `@sha256`, bật immutable tags |
| Cùng commit tạo nhiều digest | Build reproducibility không đảm bảo | Pin dependencies/toolchain, lưu identity riêng từng build |
| Credential production xuất hiện trong log | Script echo biến/URL chứa token | Thu hồi/rotate, kiểm tra audit và làm sạch log theo policy |
| OIDC assume role 403 | Trust policy issuer/audience/repo/environment sai | Kiểm tra claims và IAM, không mở trust cho cả workspace |
| Deployment bị pause do cạnh tranh | Cùng environment có deployment in progress | Chờ, review release readiness trước Resume |
| Runner CI không online | Self-hosted runner offline/labels không khớp | Khôi phục runner/pool, không đánh dấu build cũ pass |
| Artifact lớn hơn 1 GB | Vượt giới hạn internal artifacts | Đẩy sang artifact store/registry, giữ digest/metadata |
| Artifact đổi dù checksum report vẫn pass | Cả artifact và checksum đều bị thay cùng lúc | Kiểm tra digest từ source ký/approval độc lập |

### Trình tự điều tra

1. **Nguồn:** đúng repo, branch, commit và pipeline run nào?
2. **Build:** test/scan có chạy thật trên đúng nguồn hoặc artifact?
3. **Artifact:** tệp tồn tại, checksum/digest là gì, lưu ở đâu và có bất biến không?
4. **Promotion:** Test/Staging/Prod có lấy cùng file/digest?
5. **Policy:** người deploy, change approval, deployment checks và permissions?
6. **Execution:** lệnh deploy/adapter đã làm gì; có lỗi hoặc timeout?
7. **Runtime:** observed digest và health của tất cả instances có trùng không?
8. **History:** Deployments/Jira/PR hiển thị trạng thái nào; có drift ngoài Bitbucket?
9. **Rollback:** có bản last-known-good cùng digest, phụ thuộc DB tương thích?
10. **Audit:** ghi nguyên nhân, quyết định và bằng chứng không chứa secret.

## 24. Các câu hỏi tự kiểm tra

1. **Vì sao nên promote artifact thay vì build lại mỗi môi trường?** Để Test/Staging/Production cùng chạy **đúng bytes** đã kiểm chứng, tránh drift do source/dependency/toolchain.
2. **Git SHA có giống artifact SHA-256 không?** Không; một định danh commit nguồn, một fingerprint của file/image tạo ra.
3. **Biến Pipelines nào ghi commit nguồn?** `BITBUCKET_COMMIT`.
4. **Biến nào ghi mã lần chạy pipeline?** `BITBUCKET_BUILD_NUMBER`.
5. **Shared artifact khác scoped artifact?** Shared được dùng bởi steps sau; scoped phục vụ trong phạm vi step.
6. **Internal artifacts được giữ bao lâu?** Theo tài liệu Atlassian, **14 ngày**.
7. **Giới hạn dung lượng artifact trong tài liệu là bao nhiêu?** **1 GB**.
8. **Vì sao `sha256sum -c` cần chạy trước deploy?** Để phát hiện artifact file bị thay/hỏng so với checksum đã lưu.
9. **Checksum và artifact cùng bị thay thì sao?** Checksum có thể vẫn đúng; cần digest trusted/immutable storage và chữ ký/attestation.
10. **`deployment: production` làm gì?** Đánh dấu bước thuộc environment Production để theo dõi và dùng deployment variables/permissions.
11. **Thứ tự môi trường trong YAML?** Test → Staging → Production khi cùng pipeline có nhiều loại môi trường.
12. **`trigger: manual` có đủ thay thế release approval?** Không; cần permissions/policy và đối chiếu artifact/approval.
13. **Cloud custom deployment permissions có trên gói nào?** **Premium**, theo tài liệu Atlassian.
14. **Deployment checks Forge có đang beta không?** Có, theo tài liệu tham chiếu tháng 12/2026.
15. **Build pipeline successful có chứng minh runtime khỏe không?** Không; cần health/observed digest.
16. **`docker image:latest` có bảo đảm bất biến?** Không; tag có thể bị ghi đè, nên dùng registry digest.
17. **OIDC giúp gì cho deployment?** Dùng identity của step để lấy credentials ngắn hạn thay vì lưu cloud keys lâu dài.
18. **Redeploy một pipeline cũ có tự rollback database không?** Không; schema/data cần kế hoạch riêng.
19. **Vì sao Redeploy có thể không khả dụng sau 14 ngày?** Artifacts của pipeline cũ đã hết hạn.
20. **PR Deployments có thể hiển thị thế nào?** Theo commit/environment được Pipelines deployment steps theo dõi, khi repo bật feature và có environments.
21. **Nếu môi trường đang deploy mà có pipeline mới?** Bước sau có thể bị paused do concurrency control; phải đánh giá trước Resume.
22. **Nếu cùng Git SHA build hai artifact khác digest, có xem là cùng release không?** Không tự động; phải xem như hai artifact identities khác nhau.
23. **Một issue Jira Done có chứng minh Production đã deploy?** Không; cần deployment record và observed runtime.
24. **Muốn rollback lâu dài phải chuẩn bị gì?** Immutable artifact store, digest, security evidence, deployment adapter và kế hoạch DB compatibility.

## 25. Checklist triển khai artifact đã kiểm tra

**Trước build**

- [ ] Repository, branch và PR chính xác; merge checks/permissions được áp theo chính sách.
- [ ] Build chạy trên commit nguồn đã phê duyệt.
- [ ] Lockfile/toolchain/build image được pin và review.
- [ ] Không dùng secret production trong PR/test jobs không tin cậy.

**Tạo artifact**

- [ ] Lint/unit/integration/security tests chạy và trả exit code trung thực.
- [ ] Artifact chứa đủ runtime files cần triển khai.
- [ ] Tạo checksum/digest, release manifest ghi source SHA + pipeline ID/build number.
- [ ] Artifact được lưu bất biến; approval đối chiếu digest trusted.
- [ ] Nếu cần lưu hơn 14 ngày hoặc quá 1 GB, sử dụng archive/registry riêng.
- [ ] Không dùng Pipelines cache làm artifact release.

**Cấu hình Bitbucket Deployments**

- [ ] Test/Staging/Production environments được cấu hình đúng tên/loại.
- [ ] Deployment steps có `deployment` và đúng thứ tự môi trường.
- [ ] Các step sau **không rebuild**, tải cùng artifact.
- [ ] Manual steps/permissions áp dụng cho môi trường cần phê duyệt.
- [ ] Deployment variables/secrets tách theo environment.
- [ ] OIDC/trust policy giới hạn repo + environment khi sử dụng.

**Trước Production**

- [ ] Manifest/source commit/artifact digest trùng record approved.
- [ ] Đã đối chiếu Test/Staging **cùng digest** và kết quả health tốt.
- [ ] Security scan, release policy và change window đạt.
- [ ] Database migration, feature flag và backward compatibility được kiểm tra.
- [ ] Không có deployment xung đột; idempotency/rollback đã chuẩn bị.

**Sau Production**

- [ ] Deployment adapter báo đúng kết quả; không nhầm HTTP 2xx với runtime hoàn tất.
- [ ] Observed runtime digest và số replicas ready đạt yêu cầu.
- [ ] Smoke tests, error rate và latency trong giới hạn.
- [ ] Deployments dashboard, Jira/PR, release record và audit phản ánh phiên bản thật.
- [ ] Có thể xác định last-known-good artifact và người chịu trách nhiệm rollback.
- [ ] Secrets không xuất hiện trong logs/artifacts/manifest.

## 26. Tổng kết và tài liệu tham khảo

**Một release được truy vết tốt phải giữ được đường liên kết từ commit nguồn đến đúng bytes đang chạy:** `Git SHA → pipeline/build ID → artifact digest → quality evidence → deployment environment/status → observed runtime digest`.

Hãy **build và kiểm thử một lần**, **promote đúng artifact**, **xác thực manifest/digest trước mỗi môi trường**, **dùng Deployments để ghi lịch sử**, rồi **kiểm tra runtime sau triển khai**. Nhớ rằng **manual step/merge checks/deployment checks là những lớp điều kiện khác nhau**. Chính sách bảo mật còn cần quyền tối thiểu, secrets theo environment, OIDC và khả năng rollback từ artifact lưu lâu dài.

**Tài liệu Atlassian chính thức đã đối chiếu:**

1. [Atlassian — Bitbucket deployment guidelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/) — khuyến nghị promote cùng artifact thay vì rebuild theo branch/môi trường.
2. [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/) — shared/scoped, artifact paths, download, **14 ngày**, giới hạn **1 GB**.
3. [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `artifacts`, `deployment`, `trigger` và step configuration.
4. [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/) — manual stages/steps, thứ tự và artifacts.
5. [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — environment types, `deployment`, Deployment history, Jira, Redeploy.
6. [Atlassian — Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/) — Cloud Premium deployment permissions.
7. [Atlassian — Enable and add deployment checks (beta)](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-add-deployment-checks/) — Forge pre/on-deployment checks và Required trên Premium.
8. [Atlassian — Track deployment status on pull requests](https://support.atlassian.com/bitbucket-cloud/docs/track-deployment-status-on-pull-requests/) — trạng thái per commit/environment và lưu ý Redeploy.
9. [Atlassian — Deployment concurrency control](https://support.atlassian.com/bitbucket-cloud/docs/deployment-concurrency-control/) — pause/resume khi cùng environment có deployment đang chạy.
10. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — `BITBUCKET_COMMIT`, `BITBUCKET_BUILD_NUMBER`, environment-specific variables và secured secrets.
11. [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) — short-lived identity và IAM trust restrictions.
12. [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/) — issuer, audience, repository/environment claims.
13. [Atlassian — Set up and use immutable tags in the container registry](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/) — hạn chế overwrite image tags.
14. [Atlassian — Integrate Jira and Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/integrate-jira-and-pipelines/) — liên kết build/deploy với Jira work items.
15. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — PR approvals/build checks và Cloud Premium enforcement.
16. [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — các thuộc tính YAML và triggers.

*Lưu ý nền tảng và thời điểm:* Ví dụ YAML thuộc **Bitbucket Pipelines Cloud**, tham chiếu tài liệu Atlassian đối chiếu **tháng 12/2026**. Với **Bitbucket Data Center**, tổ chức có thể dùng Jenkins/Bamboo/hệ thống CI khác, có cách lưu artifact và deployment tracking riêng; không chép nguyên YAML Cloud vào Data Center. Các tính năng, hạn mức, retention và UI có thể thay đổi theo phiên bản/gói. Không chạy deployment/rollback production trên repository thật chỉ để hoàn thành bài học; dùng môi trường sandbox và quy trình phê duyệt của tổ chức.
