# Bảo vệ biến bí mật và đánh giá nguy cơ lộ dữ liệu trong log

## 1. Mục tiêu bài học

Trong **Bitbucket Cloud Pipelines**, một nhóm có thể dùng CI để kiểm thử pull request (PR), lấy dependency private, quét bảo mật, xây artifact và triển khai lên môi trường staging/production. Những công việc này thường cần **token, mật khẩu dịch vụ, khóa SSH, thông tin xác thực cloud, chứng chỉ hoặc dữ liệu khách hàng**. Một biến được đánh dấu **Secured** trong Bitbucket giúp hạn chế hiển thị giá trị trên giao diện và che bớt giá trị trong build logs, nhưng **không làm cho mọi hành vi của script chứa biến đó trở nên an toàn**.

Ví dụ: pipeline được cấp token deployment, sau đó một pull request sửa script thành thao tác gọi một chương trình không tin cậy. Chương trình đó có thể đọc biến môi trường trong process. Dù Bitbucket che giá trị khi log in ra một số định dạng, chương trình vẫn có khả năng dùng token để truy cập dịch vụ hoặc chuyển dữ liệu tới nơi khác. **Masking không phải cơ chế phân quyền của ứng dụng chạy bên trong step**.

Bài thuộc chương **Pipeline nâng cao** của module `COLLABORATION_BITBUCKET` — học cộng tác trong workspace/repository Git, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật phát hành.

Sau bài này, bạn có thể:

1. Nhận biết secret, dữ liệu nhạy cảm và thông tin không cần che trong quá trình CI/CD.
2. Cấu hình **workspace, repository, deployment, pipeline variables** và lựa chọn phạm vi thích hợp.
3. Giải thích giới hạn của **Secured variables** và cơ chế **log masking**.
4. Đánh giá rủi ro rò rỉ qua **stdout/stderr, shell trace, công cụ debug, artifacts, cache, test reports, Docker images, webhook và runner**.
5. Thiết kế sự phân tách quyền giữa **PR verification** và **deployment**, đặc biệt với source branch không tin cậy.
6. Dùng **OIDC** để giảm secret dài hạn khi tích hợp cloud/Vault, với trust policy được giới hạn đúng repository/environment.
7. Quản lý riêng SSH key, bot/API token và credential theo nguyên tắc **least privilege**, rotation và audit.
8. Xử lý một nghi vấn lộ secret theo thứ tự ưu tiên: cô lập, thu hồi, xoay vòng, đánh giá ảnh hưởng và khắc phục.
9. Thực hành **chỉ với marker giả, không phải credential thật** để rà soát rủi ro log và chứng minh CI vẫn hoạt động mà không in secret.

> **Phạm vi:** Bitbucket **Cloud** tại https://bitbucket.org, không mặc định áp dụng cho Bitbucket Data Center. Các repository, biến và endpoint trong bài đều là ví dụ; không chạy thử “rò rỉ secret” bằng token thật. Tên mục giao diện, khả năng giới hạn deployment và chế độ OIDC phụ thuộc cấu hình/gói hiện hành của workspace.

## 2. Mô hình đe dọa: bí mật đi qua những đâu?

### 2.1. Secret không chỉ là mật khẩu

| Loại dữ liệu | Ví dụ giả định | Mức độ xử lý |
| --- | --- | --- |
| **Credential có khả năng cấp quyền** | API token, PAT/app token, password, OAuth refresh token. | Bí mật; giới hạn quyền, thời hạn, người sử dụng và phạm vi. |
| **Khóa mật mã** | Private SSH key, private signing key, TLS private key. | Bí mật; cần bảo vệ mạnh và chiến lược rotation. |
| **Credential cloud dài hạn** | Access key của service account. | Bí mật; nên thay bằng định danh ngắn hạn/OIDC khi được hỗ trợ. |
| **OIDC ID token / temporary credential** | Token/STS credential cấp cho một job. | Vẫn là credential nhạy cảm trong thời gian hiệu lực. |
| **Cấu hình không chứa secret** | API base URL công khai, project key, tên môi trường. | Không mặc định là bí mật, nhưng vẫn xem xét metadata/độ nhạy. |
| **Dữ liệu nghiệp vụ nhạy cảm** | Đơn hàng thật, email khách hàng, response chứa PII. | Cần bảo vệ dù không phải credential. |
| **Thông tin vận hành hạn chế** | Hostname nội bộ, sơ đồ hệ thống, log exception chi tiết. | Có thể cần kiểm soát người đọc; không nên phát tán rộng. |
| **Marker giả trong lab** | `LAB_ONLY_NOT_A_REAL_SECRET`. | Không có khả năng cấp quyền; dùng để thử luồng an toàn. |

**Phân loại theo tác động**: Nếu người lạ có dữ liệu đó, họ có thể làm gì? Có thể đọc repo private, sửa artifact, deploy production, truy cập cloud, giả mạo bot, hoặc nhận diện người dùng? Đừng coi một chuỗi là vô hại chỉ vì tên biến không chứa `TOKEN` hay `PASSWORD`.

### 2.2. Sơ đồ đường đi của bí mật

~~~mermaid
flowchart TD
    Store["Bitbucket secured variable / secret manager / OIDC"] --> Step["Pipeline step chạy code"]
    Step --> Process["Ứng dụng, tool, subprocess"]
    Step --> Stdout["stdout/stderr và build logs"]
    Step --> Files["File tạm, test report, Docker layers"]
    Files --> Artifact["Artifacts / cache / image registry"]
    Process --> Network["API, webhook, dịch vụ bên ngoài"]
    Step --> Runner["Host và runtime của runner"]
    Stdout --> Viewer["Người có quyền đọc Pipelines logs"]
    Artifact --> Viewer
    Network --> External["Đích mạng và hệ thống nhận"]
~~~

Biện pháp **masking** tập trung vào **một số giá trị hiển thị trong log**, không ngăn trực tiếp bước `Process → Network` hoặc `Files → Artifact`. Vì vậy bảo vệ secret cần **đồng thời**: quản lý nguồn cấp quyền, giới hạn môi trường thực thi, kiểm soát đường xuất dữ liệu và giám sát.

### 2.3. Bốn câu hỏi khi review một pipeline

1. **Ai có thể sửa mã chạy trong step?** Người có quyền write branch? Reviewer PR? Contributor từ fork? Package maintainer?
2. **Step có khả năng nhận secret nào?** Workspace, repository, deployment variables, SSH key, OIDC token hoặc credential của runner?
3. **Secret có thể đi ra đâu?** Console, file, artifact, cache, container image, DNS/HTTP, test report hoặc webhook?
4. **Nếu lộ, phạm vi ảnh hưởng là gì?** Chỉ môi trường lab? Toàn workspace? Production? Nhiều repository dùng chung credential?

Không cần trả lời bằng phỏng đoán. Hãy kiểm chứng bằng **cấu hình Bitbucket, repository permission, YAML, quyền dịch vụ đích, CI logs và quy trình vận hành**.

## 3. Chọn phạm vi biến trong Bitbucket Cloud Pipelines

### 3.1. Các cấp biến và thứ tự ưu tiên

Theo tài liệu Atlassian, biến do người dùng định nghĩa có **thứ tự ghi đè**:

~~~text
Pipeline variable > Deployment variable > Repository variable > Workspace variable
~~~

| Cấp biến | Chỗ cấu hình thường dùng | Khi nào nên sử dụng? | Nguy cơ nếu cấu hình quá rộng |
| --- | --- | --- | --- |
| **Workspace** | `Workspace settings → Pipelines → Workspace variables`. | Giá trị chung cần thiết cho nhiều repo cùng độ tin cậy. | Một credential có thể bị lạm dụng từ nhiều repo/step. |
| **Repository** | `Repository settings → Pipelines → Repository variables`. | Credential riêng của ứng dụng hoặc repo, ví dụ read-only package registry. | Các step trong repo có thể dùng; contributor có quyền sửa pipeline cần được đánh giá. |
| **Deployment** | `Repository settings → Pipelines → Deployments`, chọn môi trường. | Token/endpoint chỉ dùng ở step thuộc `staging` hay `production`. | Nếu không hạn chế deployment, người có quyền chạy step có thể tiếp cận credential. |
| **Pipeline/custom** | Biến truyền lúc bắt đầu custom/manual run. | Tham số không bí mật như release candidate, region đã được duyệt. | Có thể **ghi đè** biến khác trùng tên; không coi là kho secret production. |

**Nguyên tắc thiết kế:** Secret deployment production nên nằm ở **môi trường production** hoặc nguồn secret manager, không ở workspace/repository scope nếu chỉ một bước deploy cần. Giảm phạm vi **step có quyền dùng secret**, không chỉ giảm số người biết giá trị.

### 3.2. Thứ tự ưu tiên cũng có thể tạo lỗi

Giả sử cùng tên `DEPLOY_ENDPOINT` được khai báo ở workspace và deployment. Step gắn `deployment: staging` có thể lấy bản của staging thay vì workspace. Nếu một custom pipeline variable trùng tên, nó có **mức ưu tiên cao hơn**. Vì vậy nên:

- Đặt tên có ngữ nghĩa rõ; tránh tên mơ hồ như `TOKEN`.
- Rà soát **các cấp biến** trước khi điều tra một giá trị bị “đổi bất ngờ”.
- Không cho phép người chạy manual pipeline tự truyền tên tham số có thể ghi đè secret hoặc policy quan trọng.
- Không dùng biến `PATH` để lưu thông tin cấu hình: Atlassian cảnh báo ghi đè `PATH` có thể phá môi trường lệnh.

Quy tắc tên biến: chữ/số/gạch dưới, phân biệt chữ hoa/chữ thường, không bắt đầu bằng số. Không commit giá trị bí mật vào `bitbucket-pipelines.yml` để “giải quyết nhanh” lỗi precedence.

### 3.3. Bật `Secured` trên đúng biến

Với ví dụ **repository variable** do quản trị viên được giao quyền cấu hình:

1. Mở repository đúng workspace.
2. Vào **Repository settings → Pipelines → Repository variables**.
3. Chọn **Add variable**.
4. Nhập tên biến (ví dụ `PACKAGE_READ_TOKEN`) và giá trị do nguồn cấp quyền hợp lệ cung cấp.
5. Đánh dấu **Secured** trước khi lưu.
6. Lưu, xác nhận giao diện hiển thị biểu tượng khóa/đánh dấu secured.
7. Kiểm tra pipeline cần biến đã ở **phạm vi quyền chính xác**; không in giá trị để “xác nhận đúng”.

**Cảnh báo quyền:** Theo Atlassian, secured variables được che trên giao diện/log, nhưng **người có quyền write repository có thể viết hoặc chạy mã trong pipeline để sử dụng các giá trị được cấp cho step**. Vì vậy không nên cấp write access chỉ dựa trên ý tưởng “người đó không thấy secret trên Settings”.

Secured variable đã lưu thường **không thể chỉnh giá trị trực tiếp**, cần **thay thế hoặc xóa rồi cấu hình lại** theo chức năng UI. Khi token đã bị nghi lộ, đổi giá trị trong Bitbucket **không đủ**: phải thu hồi/rotate token ở **dịch vụ phát hành credential**.

### 3.4. YAML templating không phải nơi đặt secured secret

Bitbucket có khả năng template một số **non-secured variables** vào cấu hình YAML trước khi chạy. Tuy nhiên tài liệu Atlassian ghi rõ **secured variables không được hỗ trợ cho YAML templating**. Dùng secret trong runtime step được phép, không cố ép nội dung của secured variable thành image name, path hoặc URL ở lúc phân tích YAML.

Tránh đưa secret vào:

- Tên step, tên pipeline, tên artifact hoặc tên branch/tag.
- Key cấu hình YAML đã commit vào Git.
- Param không bí mật của custom pipeline hoặc tài liệu PR.
- Output variables được dùng chia sẻ dữ liệu giữa steps.

Nguồn: [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 4. Secured variable và masking: tác dụng thực sự

### 4.1. Bitbucket che những gì?

Atlassian mô tả tính năng `Secured` có khả năng:

- Che giá trị nhạy cảm khỏi giao diện quản trị và **thay thế những chuỗi khớp giá trị** khi hiển thị log.
- Có cơ chế nhận diện **một số biến thể URL-encoded** của giá trị.
- Không cho người xem đơn giản đọc lại giá trị đã lưu từ màn hình cấu hình.

Đây là **một lớp giảm nguy cơ lộ vô ý** qua output, không phải chính sách đảm bảo chống rò dữ liệu toàn diện. Đừng kiểm chứng masking bằng cách chủ ý in token thật: như vậy bản thân thao tác đã đưa dữ liệu vào các luồng stdout/stderr và có thể gây lộ ở những nơi khác.

### 4.2. Những điều masking không bảo đảm

| Kịch bản | Masking có đủ không? | Vì sao |
| --- | --- | --- |
| Dùng token làm giá trị environment variable trong step | **Không**. | Process đang chạy vẫn có thể dùng token để gọi dịch vụ. |
| Script ghi token vào file rồi đưa file vào artifact | **Không**. | Artifact/file là đường đi khác log. |
| Công cụ debug in giá trị đã biến đổi/cắt ngắn | **Không bảo đảm**. | Bộ che dựa trên chuỗi khớp, không thể nhận biết mọi phép biến đổi. |
| Gửi credential trong request tới host không đáng tin | **Không**. | Đây là traffic mạng, không phải log UI. |
| Dùng token trong Docker build args/layers | **Không**. | Secret có thể còn trong layer/image history hay cache. |
| Tạo test report chứa response có dữ liệu khách hàng | **Không**. | PII không nhất thiết trùng secured variable. |
| Chia sẻ secret trong `output-variables` | **Không**. | Dữ liệu được xuất qua cơ chế truyền biến giữa steps. |
| Xem log của một lệnh bình thường có hiển thị secret nguyên văn | **Có thể che giá trị khớp**. | Vẫn cần tránh in token và xem lại nơi khác nhận output. |

**Không đồng nhất “không nhìn thấy trên Pipelines UI” với “không từng tồn tại ở log/file/host”.** Một tác vụ có thể truyền output qua nhiều lớp: process, shell, agent, artifact, external collector và cuối cùng mới tới giao diện Bitbucket.

### 4.3. Các ví dụ rủi ro nên phát hiện khi review

Những cấu trúc sau là **dấu hiệu cần loại bỏ**, **không phải hướng dẫn chạy với secret thật**:

~~~text
Không nên:
- Lệnh in toàn bộ environment variables vào log.
- Bật shell trace/debug cho step dùng credential.
- Lưu toàn bộ stderr/stdout của công cụ cloud vào một artifact public.
- Dùng câu lệnh upload nguyên file cấu hình .env chứa credential.
- Đóng gói thư mục home hoặc thư mục secret vào artifact/cache.
- Đưa token vào URL query, tên file, command line hoặc issue/PR comment.
- Dùng cùng một admin token cho mọi repo trong workspace.
~~~

Rủi ro cũng có thể đến từ **thư viện/test tool** tự ghi header, URL, request body, env snapshot hoặc exception object. Không chỉ rà soát các dòng có chữ `echo` trong YAML.

## 5. Đánh giá nguy cơ lộ dữ liệu trong logs

### 5.1. Phân loại nguồn log

| Nguồn | Ví dụ thông thường | Có thể tiết lộ gì? | Kiểm soát |
| --- | --- | --- | --- |
| **Pipelines step logs** | Output từ `npm test`, `pytest`, `gradle`. | Env, HTTP headers, fixture chứa PII. | Giảm verbosity, lọc dữ liệu, không in secret. |
| **Shell debugging** | Tracing, print command và expansion. | Đối số và secret dùng bởi lệnh. | Không bật tracing trong step có credential; tách debug không secret. |
| **HTTP client logs** | Request/response verbose, retry dump. | Authorization header, cookies, URL, response nhạy cảm. | Tắt verbose, redaction ở ứng dụng và logs. |
| **Test failure reports** | Assertion diff, stack trace, fixture. | User data, token trong payload mẫu. | Dùng dữ liệu giả và output được cắt/lọc. |
| **Docker/build logs** | Build output, dependency installation. | Registry credential, env, secrets qua build args. | Dùng image tin cậy, secret handling phù hợp, kiểm tra layer/history. |
| **Runner/host logs** | Agent diagnostics, container events. | Metadata, env/commands hoặc đường dẫn bí mật. | Phân quyền host, logging scope và retention. |
| **Webhook/Slack/Jira logs** | Tin build hoặc cảnh báo lỗi tự động. | Repository, branch, artifact URLs và payload. | Thông báo metadata tối thiểu, không forward toàn bộ logs. |
| **External observability** | Log aggregator, error monitoring. | Bản sao log tồn tại ngoài Bitbucket. | Kiểm soát quyền, TTL, egress và chính sách dữ liệu. |

### 5.2. Xem thử có **trạng thái** biến, không in giá trị

Trong shell Linux thông dụng, có thể kiểm tra biến **đã được cấp hay chưa** mà không hiển thị giá trị:

~~~bash
# Chạy chỉ trong step có quyền cần thiết, không bật shell tracing.
if [ -n "$PACKAGE_READ_TOKEN" ]; then
  echo "Package credential is configured"
else
  echo "Package credential is missing"
  exit 1
fi
~~~

Đây chỉ là **kiểm tra sự hiện diện**, không chứng minh credential đúng scope, chưa bị thu hồi, hoặc giao tiếp tới registry thành công. **Không cần chạy thử bằng cách in token**. Để kiểm thử quyền thật, gọi một endpoint an toàn và chỉ đọc, kiểm soát output/HTTP status, không dump response chứa thông tin nhạy cảm.

### 5.3. Tách debug không cần secret khỏi step có secret

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate PR without deployment credentials
          script:
            - test -s README.md
            - echo "PR checks: no deployment needed"

  branches:
    main:
      - step:
          name: Check staging configuration only
          deployment: staging
          script:
            - test -n "$STAGING_ENDPOINT"
            - echo "Staging configuration is present"
~~~

**Ý nghĩa:** PR step không yêu cầu biến deployment `staging`; step gắn `deployment: staging` mới truy cập deployment variables được cấu hình cho môi trường này. Đây là ví dụ kiểm tra sự hiện diện, **không thực hiện deploy và không kiểm tra auth thật**.

**Lưu ý đặc biệt:** Nếu repository hoặc workspace vẫn có credential quyền rộng, PR step **có thể vẫn truy cập những biến đó**. Muốn cô lập quyền phải **chuyển secret nhạy cảm khỏi repository/workspace scope**, hạn chế branch/actor, kiểm soát scripts và dùng cơ chế cấp credential theo step thích hợp. Chỉ thêm `deployment: staging` mà không chuyển secret cũ đi thì chưa giải quyết được trust boundary.

### 5.4. Không mặc định mọi log đều đi qua bộ lọc masking của Bitbucket

Atlassian cảnh báo khi điều tra hỗ trợ: **giá trị secured variable có thể được che trong UI logs, nhưng nếu redirect vào file thì file có thể chứa giá trị gốc**. Nếu file đó được đưa vào artifact, tải về hay gửi sang log aggregator, người có quyền tương ứng vẫn có thể đọc.

Vì vậy kiểm soát rò dữ liệu cần kiểm tra **đường đi đầy đủ**: process → file → artifact/cache/registry → người nhận, không chỉ thanh log trong Pipelines.

Nguồn: [Atlassian — Generate support logs in Pipelines](https://support.atlassian.com/bitbucket-cloud/kb/generate-support-logs/).

## 6. Artifacts, cache, shared variables và Docker images

### 6.1. Artifacts lưu những gì?

Bitbucket Pipelines cho phép step khai báo **artifacts**, các file trong thư mục clone được lưu để steps sau sử dụng hoặc người được phép tải về. Theo tài liệu Atlassian, artifacts mặc định có thể được tải ở các steps sau; thời gian lưu thường **14 ngày** theo chính sách nền tảng. Thời hạn tự động hết hạn **không** làm một secret bị lộ an toàn trong 14 ngày đó.

~~~yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Safe lab report
        script:
          - mkdir -p safe-results
          - echo "tests=passed; no credentials" > safe-results/summary.txt
        artifacts:
          - "safe-results/*.txt"
    - step:
        name: Read non-sensitive result
        script:
          - cat safe-results/summary.txt
~~~

Chỉ lưu kết quả **không có secret**, ví dụ test summary, coverage sanitized hoặc SBOM đã được phân loại. Nếu một file log có thể chứa token/PII, **không thêm nó vào `artifacts`** chỉ để debug nhanh. Với một step không cần artifacts, cấu hình download artifact phù hợp để giảm nơi bản sao dữ liệu xuất hiện.

### 6.2. Cache phục vụ tốc độ, không phải kho bí mật

Cache giữ những file/phụ thuộc giúp tăng tốc builds, có thể được tái sử dụng giữa runs. **Không** đưa `.env`, private keys, cloud credential files, auth config có password, hoặc cached credential helper vào cache. Các dependency caches cũng cần tin cậy: package cũ bị thay đổi có thể gây rủi ro supply chain dù không chứa secret.

Nếu một token đã lọt vào cache, việc rotate token ở dịch vụ đích là ưu tiên; đồng thời phải đánh giá **nơi cache còn tồn tại** và cách xóa/thu hồi artifact theo quyền.

### 6.3. Shared pipeline variables không dùng cho secrets

Bitbucket có cơ chế chia sẻ output variables giữa steps qua `BITBUCKET_PIPELINES_VARIABLES_PATH`. Atlassian yêu cầu **chỉ dùng giá trị không nhạy cảm** ở đây: output variables có thể xuất hiện/được truyền qua dữ liệu pipeline. Đừng xuất JWT, private key hoặc token deployment sang step kế tiếp qua cơ chế này.

Ví dụ hợp lý:

~~~text
Shared output: VERSION=1.8.2, BUILD_VARIANT=staging
Không nên shared output: API_TOKEN, PRIVATE_KEY, OIDC_ID_TOKEN
~~~

### 6.4. Docker layers và build arguments

Không truyền secret thông qua **Docker build argument (`ARG`)** rồi dùng nó ở các lệnh tạo layer; nội dung có thể xuất hiện trong logs, cache hoặc image metadata/history tùy cách build. Với công cụ được tổ chức phê duyệt, hãy ưu tiên **cơ chế secret mount của BuildKit hoặc secret provider phù hợp** và kiểm chứng secret không tồn tại trong image cuối.

Đặc biệt tránh:

- Thêm file `.env` có token vào build context.
- Dùng `COPY . .` khi `.dockerignore` chưa loại các file bí mật.
- Ghi credential vào package manager config nằm trong final image.
- Upload `docker save` hoặc toàn bộ build context làm artifact để điều tra mà không rà soát.
- Tin rằng xóa file ở một layer sau sẽ chắc chắn xóa nó khỏi mọi layer trước.

Nguồn: [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/).

## 7. Ranh giới tin cậy của PR, nhánh và người có quyền write

### 7.1. “Private repository” không có nghĩa “mọi step đều đáng tin”

Trong cùng một repo private, người có quyền sửa branch hoặc tệp `bitbucket-pipelines.yml` có thể đưa code mới vào pipeline. Nếu một step nhận credential có quyền rộng, người sửa code có cơ hội tác động đến cách credential được dùng. **Điều kiện quan trọng không chỉ là repo có private hay không, mà là ai được phép thay đổi code chạy cùng secret.**

| Ngữ cảnh | Rủi ro | Kiểm soát cần có |
| --- | --- | --- |
| **PR từ branch nội bộ** | Người có quyền write có thể đổi scripts hoặc dependencies. | Review trước khi cấp quyền lớn; không cấp production secret cho PR tests. |
| **PR từ fork** | Code từ nguồn khác độ tin cậy. | Không chạy trên runner/step có production secret; xem giới hạn trigger fork. |
| **Branch `main` sau merge** | Có thay đổi được review nhưng vẫn có thể bị supply-chain compromise. | Branch restrictions, approvals, CI, deploy gate, quyền riêng của cloud. |
| **Deployment staging** | Có thể ghi môi trường test, ảnh hưởng dữ liệu giả/lab. | Credential staging riêng, environment scope và owner. |
| **Deployment production** | Có thể triển khai hoặc truy cập dữ liệu người dùng. | Least privilege, deployment permissions, manual approval nếu cần, OIDC trust. |
| **Scheduled/custom pipeline** | Người chạy có thể chọn branch/biến và tái chạy code cũ. | Giới hạn actor, input, revision, expiration và audit. |

### 7.2. Branch restrictions và merge checks là hai lớp khác nhau

**Branch restrictions** kiểm soát ai được push/merge nhánh bảo vệ; **merge checks** xét build, approvals, tasks và quy tắc trước merge. Dù đã cấu hình, **secret có thể bị lộ trước khi PR merge** nếu pipeline của branch/PR đã được chạy với credential quyền cao.

Do vậy:

1. Không dùng production credentials trong generic `default` hoặc `pull-requests: '**'`.
2. Tách test/lint/scan **không cần secret** khỏi deployment step.
3. Hạn chế **branch và actor** được deploy tới môi trường nhạy cảm.
4. Rà soát dependencies/third-party pipes, Docker image, scripts khi có quyền truy cập secret.
5. Chỉ merge khi code review, builds và policy đạt; tránh direct push bypass.

### 7.3. Quyền deployment phụ thuộc gói và cấu hình

Atlassian hỗ trợ **deployment permissions** để giới hạn ai/nhánh nào có thể deploy. Các quyền **custom deployment permissions** (cấp theo user/group chi tiết) thuộc **Premium** theo tài liệu hiện hành. Nếu workspace không có chế độ này, **không được giả định** có một gate enforcement tương đương; phải thiết kế ranh giới quyền ở dịch vụ đích và quy trình người duyệt.

Ngay cả khi một step khai báo `deployment: production`, **đừng coi đó là bằng chứng script không thể dùng secret khác được cấp ở cấp repository/workspace**. Hãy rà soát toàn bộ phạm vi biến và cloud role.

Nguồn: [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/) và [Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/).

## 8. OIDC: giảm credential dài hạn, nhưng vẫn cần trust policy

### 8.1. OIDC hoạt động thế nào?

Bitbucket Pipelines có **OpenID Connect (OIDC)** để một pipeline step nhận **ID token** xác nhận danh tính workload. Dịch vụ đích (ví dụ AWS, GCP hoặc Vault) xác minh token và có thể cấp **quyền tạm thời** theo chính sách của nó. Mục tiêu là tránh lưu một access key dài hạn trong Bitbucket.

~~~mermaid
flowchart LR
    Step["Bitbucket Pipeline step: oidc true"] --> Id["Bitbucket OIDC ID token"]
    Id --> Trust["Dịch vụ đích xác minh issuer/audience/claims"]
    Trust --> Policy{"Repo, môi trường, role được phép?"}
    Policy -- "Có" --> Temp["Credential ngắn hạn / phiên làm việc"]
    Policy -- "Không" --> Denied["Access denied"]
    Temp --> Api["Gọi tác vụ được cấp quyền"]
~~~

**Lưu ý:** OIDC **không bảo đảm** mọi mã chạy trong step an toàn. Nếu step được trao role quá rộng, code độc hại vẫn có thể dùng **temporary credential** trong thời gian hiệu lực. OIDC giảm rủi ro secret dài hạn bị lưu/lộ, nhưng không thay thế phân tách quyền và review.

### 8.2. Cấu hình OIDC minh họa, không in token

~~~yaml
image: atlassian/default-image:5

pipelines:
  branches:
    main:
      - step:
          name: Verify OIDC availability for staging
          deployment: staging
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - echo "OIDC identity token is available; value is not printed"
~~~

Ví dụ chỉ xác minh **biến token có tồn tại trong step được bật OIDC**; không gọi cloud API và không deploy. Để sử dụng thật, phía dịch vụ đích phải cấu hình **OIDC issuer, audience, trust/role policy** và giới hạn quyền. Trên Bitbucket, thông tin Identity Provider URL/Audience có thể được lấy tại **Repository settings → Pipelines → OpenID Connect**.

### 8.3. Trust policy phải giới hạn hơn “token từ Bitbucket”

Khi cấu hình dịch vụ đích, nên đánh giá tối thiểu:

- **Issuer và audience** hợp lệ.
- **Repository/workspace identity** đúng nhóm được cấp quyền.
- **Deployment environment UUID** hoặc claim phù hợp khi cần phân biệt staging/production.
- **Thời hạn token/session** và mức permission của role.
- **Đối tượng có thể chạy step** hoặc sửa YAML trên nhánh được phép.
- **Giới hạn network/resource** và audit ở dịch vụ đích.

Một trust policy cho phép **mọi repo trong workspace** hoặc **mọi step không có ràng buộc môi trường** nhận production role là quá rộng trong nhiều tổ chức. Luôn thẩm định chính sách cụ thể trên AWS/GCP/Vault và kiểm tra trạng thái từ chối của một workload **không được phép**, bằng môi trường lab.

### 8.4. Tránh nhầm “token ngắn hạn” với “có thể công khai”

`BITBUCKET_STEP_OIDC_TOKEN` vẫn là credential tạm thời có thể bị lợi dụng trong thời hạn hiệu lực. Không:

- In JWT vào build logs để debug.
- Dán token vào Jira, PR comment hoặc Slack.
- Đưa token vào artifact/cache để bước sau tái sử dụng.
- Cho PR từ source không tin cậy đảm nhận production role.

Nguồn: [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) và [Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/).

## 9. SSH key, API token và credential của dịch vụ ngoài

### 9.1. Dùng khóa theo máy/ứng dụng, không dùng khóa cá nhân

Bitbucket Pipelines có thể dùng **SSH key** để đọc private dependency hoặc kết nối tới một host theo quy trình được phép. Atlassian hỗ trợ cấu hình tại **Repository settings → Pipelines → SSH keys**; public key được cấp phép ở remote service tương ứng.

**Điểm quan trọng:** Tài liệu Atlassian cảnh báo khi repository có Pipelines SSH key, những người có **write permission** tới repo có thể có khả năng dùng khóa đó từ code chạy trong Pipeline để truy cập remote host. Vì vậy:

- Không dùng **SSH private key cá nhân** của developer làm key cho CI.
- Tạo danh tính riêng cho pipeline, giới hạn quyền của public key ở phía đích.
- Ưu tiên **read-only repository access key** nếu job chỉ cần tải dependency.
- Tách key của staging và production, không dùng một key xuyên nhiều môi trường.
- Xác minh fingerprint/`known_hosts` của server đích bằng nguồn tin cậy; đừng tự tắt host key checking để việc clone/SSH luôn thành công.
- Thu hồi public key ở server/Bitbucket repo đích khi pipeline key bị nghi lộ.

Với nhiều key, Atlassian có hướng dẫn dùng **secured variables** để chứa private key đã mã hóa base64. Tuy nhiên **base64 chỉ là cách biểu diễn, không phải mã hóa bảo mật**; một process có biến đó có thể giải mã. Nếu không có nhu cầu thực sự, không đưa key material vào env/filenames/artifacts.

Nguồn: [Atlassian — Set up Pipelines SSH keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-pipelines-ssh-keys-on-linux/) và [Use multiple SSH keys in your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/use-multiple-ssh-keys-in-your-pipeline/).

### 9.2. API token/service account cần được quản trị riêng

Ví dụ CI dùng token để bình luận PR hoặc cập nhật build status. Credential này cần:

| Thuộc tính | Câu hỏi phải trả lời |
| --- | --- |
| **Chủ sở hữu** | Ai phát hành, có người phụ trách khi bot bị vô hiệu hóa? |
| **Nguồn cấp** | Atlassian API token, OAuth access token hay token dịch vụ ngoài? |
| **Quyền** | Chỉ đọc repo, ghi build status hay có quyền admin/merge/deploy? |
| **Phạm vi** | Một repo, workspace, project hay toàn tổ chức? |
| **Thời hạn** | Có expiry/rotation phù hợp không? |
| **Nơi lưu** | Secured deployment/repo variable hoặc secret manager? |
| **Cách sử dụng** | Chỉ step nào được chạy và trên source code có mức tin cậy nào? |
| **Thu hồi** | Ai có thể revoke token ở **dịch vụ đích**, kiểm chứng quyền đã mất? |
| **Audit** | Hệ thống nào lưu hành động, request ID hoặc build/run tương ứng? |

Không coi việc **đánh dấu Secured** như một lý do cho bot có quyền admin trong mọi repo. Nếu job chỉ cần cập nhật build status, chọn identity/scope đủ cho mục đích đó; tránh cấp quyền merge, repository administration hoặc production deployment.

### 9.3. Secret trong package manager và tools bên thứ ba

Các bước cài dependency có thể cần private registry. Kiểm tra:

- File cấu hình `.npmrc`, `.pypirc`, `pip.conf`, `settings.xml`, Docker auth config có credential không?
- Những file đó có bị `git add`, cache hoặc artifact thu gom không?
- Package manager có bật verbose logging hoặc in URL truy cập chứa credential không?
- Script lifecycle của dependency có chạy trong môi trường có token không?
- Image/pipe từ bên ngoài đã được review và pin version/digest được duyệt chưa?

Một cách giảm quyền là **tách step chuẩn bị dependency** khỏi **step dùng deployment credential**; không ép toàn bộ test process mang production token. Nếu private dependency thực sự cần token, chỉ cấp **read-only registry credential**, không phải một token có quyền phát hành hoặc xóa package.

## 10. Nguyên tắc thiết kế pipeline có secret an toàn hơn

### 10.1. Ma trận trách nhiệm theo loại step

| Step | Có cần production secret? | Credential thích hợp | Trigger gợi ý |
| --- | --- | --- | --- |
| **Lint/format/typecheck** | Không. | Không cần hoặc dependency read-only. | PR. |
| **Unit/integration tests với dữ liệu giả** | Không. | Credential mock/test tách biệt nếu cần. | PR. |
| **Security static analysis** | Thường không cần production secret. | Token scanner phạm vi hẹp khi cần. | PR/nhánh bảo vệ. |
| **Build artifact** | Thường không. | Registry read/push giới hạn repository hoặc OIDC. | `main`/release branch. |
| **Deploy staging** | Không dùng production secret. | Staging role ngắn hạn. | Nhánh được phép, step staging. |
| **Deploy production** | Chỉ quyền production tối thiểu. | OIDC production role hoặc secret manager với policy chặt. | Merge/release đã duyệt. |
| **Incident/debug** | Không mặc định. | Quyền tạm thời đã được phê duyệt. | Manual/restricted run. |

Không gán `deployment: production` cho một pipeline PR chỉ để lấy biến môi trường. Đổi lại thiết kế: **PR tests không cần production**, còn deployment chạy ở nhánh và actor được cho phép với policy của môi trường đích.

### 10.2. Một YAML lab chỉ kiểm tra khả dụng biến, không xuất bản chúng

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify code without deployment secrets
          script:
            - test -s README.md
            - echo "PR smoke check completed"

  branches:
    main:
      - step:
          name: Inspect staging configuration safely
          deployment: staging
          script:
            - test -n "$STAGING_ENDPOINT"
            - echo "Staging configuration detected"
      - step:
          name: Prepare release summary
          script:
            - echo "No deployment credential needed in this step"
~~~

**Điều kiện chạy:** `README.md` phải có và không rỗng; biến `STAGING_ENDPOINT` chỉ chứa **endpoint/marker không nhạy cảm** trong lab; environment `staging` đã được thiết lập. YAML trên chỉ làm smoke check — **không có deploy thực tế**, không chứng minh có token, không upload artifacts. Step sau không tự nhận **deployment variable** của step trước; tuy nhiên nếu repo/workspace có biến quyền rộng, chúng vẫn là một rủi ro cần xử lý riêng.

### 10.3. Review một thay đổi Pipelines YAML giống code bảo mật

Trên PR chỉnh `bitbucket-pipelines.yml`, reviewer nên trả lời:

1. Nhánh/PR mới nào sẽ kích hoạt script?
2. Có **step mới đọc credential** hoặc dùng production deployment không?
3. Image, pipes, commands, scripts và dependencies được đưa từ nguồn nào?
4. Có mở `runs-on` tới runner nhạy cảm hoặc thay container isolation không?
5. Có thêm `artifacts`, cache, shared output, verbose/debug logs hoặc webhook nào?
6. Có thay role OIDC/SSH key/secret names hoặc chuyển phạm vi variables không?
7. Có làm build status/merge checks xanh dù chưa kiểm tra thực tế không?
8. Ai phải approve khi thay đổi đường deploy?
9. Có cơ chế roll back YAML và thu hồi quyền của integration không?

Một thay đổi “chỉ vài dòng” trong YAML có thể **cấp một secret đã lưu cho mã chưa tin cậy**. Vì thế cần reviewer hiểu CI/security, nhất là đối với thay đổi `deployment`, `oidc`, `runs-on` và permissions.

### 10.4. Không nhầm Bitbucket merge checks với secret exposure prevention

Merge checks là điều kiện trước **merge**; Bitbucket Pipelines có thể đã chạy trên **source branch hoặc PR** trước khi code được merge. Nếu script độc hại ở source được chạy cùng secret, hậu quả có thể xảy ra trước khi reviewer từ chối PR. Do đó cần **ngăn việc cấp secret cho untrusted code ở tầng runner/cloud role**, không chỉ dựa vào “cần hai approvals mới merge”.

## 11. Quy trình đánh giá nguy cơ log rò rỉ mà không làm lộ secret

### 11.1. Bước 1 — Liệt kê nguồn dữ liệu nhạy cảm

Không ghi **giá trị thực** vào biên bản. Chỉ ghi:

~~~text
Variable name: PACKAGE_READ_TOKEN
Scope: Repository / Deployment / Workspace / Custom
Secured: Yes / No / Unknown
Privilege: Read-only package registry
Trusted steps: ...
Secret owner / rotation policy: ...
Last rotation: (nếu được phép chia sẻ)
~~~

Đối với production, ghi **“deployment credential present”** thay vì copy credential. Nếu cần đối chiếu giá trị, dùng công cụ quản lý secret của tổ chức, không chuyển qua PR comment.

### 11.2. Bước 2 — Xác định nơi biến có thể đi đến

Đọc **chỉ những tệp được người rà soát cho phép** của repo thực tế khi làm nghiệp vụ (trong bài này là mô hình học), bao gồm:

- `bitbucket-pipelines.yml` và scripts mà các steps gọi.
- Image, pipe và dependencies; nguồn/tính toàn vẹn của chúng.
- Thư mục build outputs, report/artifact patterns và cache paths.
- Các jobs external CI, webhook, log shipping, Slack bot và integration vào issue tracker.
- Runner configuration/host permissions và cloud trust policies.

Không cần dump toàn bộ environment để phân tích. Một danh sách **tên biến + scope + bước dùng** do quản trị viên cung cấp là đủ cho nhiều lần rà soát.

### 11.3. Bước 3 — Phân loại dấu hiệu nguy cơ

| Dấu hiệu trong pipeline | Mức ưu tiên gợi ý | Cách khắc phục |
| --- | --- | --- |
| Production secret có ở generic PR step | **Nghiêm trọng**. | Chuyển scope/role, ngăn source không tin cậy truy cập. |
| Debug/verbose logging trong step dùng credential | **Cao**. | Tắt verbose, dùng output tối thiểu và dữ liệu giả. |
| Artifact pattern quá rộng, bao gồm secret files | **Cao**. | Giới hạn chính xác file cần lưu, sanitize, kiểm tra quyền. |
| Dùng admin API token cho read-only check | **Cao**. | Cấp service identity ít quyền hơn. |
| Cache chứa config có auth | **Cao**. | Loại khỏi cache, rotate credential nếu đã phát tán. |
| Third-party pipe/image chưa được review | **Cao**. | Pin nguồn/version, kiểm tra quyền và trust boundary. |
| Shell tracing trong build không có credential và dữ liệu giả | **Thấp hơn**, vẫn cần xem. | Chỉ dùng debug tạm thời và có owner. |
| Chỉ in build ID/SHA/step result | **Thường thấp**. | Tránh kèm PII/repository metadata ngoài phạm vi. |

**Đây là thang ưu tiên tham khảo**, không thay quy trình đánh giá rủi ro của công ty. Xác suất/tác động phụ thuộc khả năng truy cập logs, token scope và dữ liệu môi trường.

### 11.4. Bước 4 — Kiểm thử âm tính trong lab

Một bài kiểm tra an toàn **không cần** in secret để chứng minh chúng được bảo vệ:

1. Tạo repository lab với **chỉ dữ liệu giả**.
2. Định nghĩa một biến test với marker vô hại `LAB_ONLY_NOT_A_REAL_SECRET`; **không dùng credential thật**.
3. Dùng `test -n` hoặc điều kiện tương đương để xác minh sự hiện diện.
4. Mở build logs; chỉ chấp nhận các dòng thông báo **“configured/missing”**, không thấy credential do script in ra.
5. Xem phần artifacts/cache được chọn; không có file chứa token thực.
6. Thử PR code có source branch bình thường và step staging riêng; xác nhận **PR step không yêu cầu deployment variable**.
7. Nếu kiểm tra OIDC, dùng bước kiểm tra **sự hiện diện** của token mà không xuất token hoặc bất cứ claim nhạy cảm nào.

Không chủ động tạo incident thật bằng cách cho token production vào logs rồi đo masking. Một thử nghiệm như vậy không cần thiết để đạt mục tiêu học tập.

## 12. Quy trình xử lý sự cố nếu nghi ngờ credential đã lộ

Một tình huống có thể là người review phát hiện build log, artifact hoặc PR comment chứa một chuỗi giống secret; hoặc một token được dùng ngoài thời gian/vị trí dự kiến. **Không chờ kết luận hoàn toàn mới bắt đầu giảm rủi ro khi credential có khả năng cấp quyền lớn.**

### 12.1. Ưu tiên hành động

1. **Kích hoạt quy trình sự cố và bảo toàn bằng chứng an toàn.** Báo owner/security on-call qua kênh nội bộ được phê duyệt. Không dán token vào ticket/Slack để hỏi có phải secret không; ghi build ID, nơi phát hiện, thời gian, scope dự kiến.

2. **Cô lập luồng lộ:** dừng job đang gây lộ hoặc vô hiệu hóa integration/runner có vấn đề theo quyền; tạm hạn chế các deploy nhạy cảm nếu cần.

3. **Thu hồi và xoay vòng tại nguồn:** revoke/rotate API token, cloud key, SSH key hoặc quyền đích. Nếu OIDC trust policy quá rộng, sửa policy và chặn role không phù hợp; token đã cấp trước đó cần đánh giá theo thời hạn hiệu lực.

4. **Cập nhật biến trong Bitbucket/secret manager:** thay token mới đúng scope, không chỉ sửa tên biến. Đảm bảo các jobs bị dừng/rerun không còn dùng credential cũ.

5. **Đánh giá phạm vi lan truyền:** Pipelines logs, artifacts, caches, image registry, runner host, third-party log collectors, notification bot, Jira/PR comments và lịch sử Git.

6. **Xác minh tác động:** audit API/cloud/server logs xem token đã được sử dụng ngoài mức bình thường chưa, có hành động ghi/deploy không, dữ liệu khách hàng có bị truy cập không. Có thể cần thêm quy trình thông báo theo chính sách và pháp luật áp dụng.

7. **Khắc phục nguyên nhân:** sửa YAML, secrets scope, logging/debug flags, image/pipe, ACL runner, OIDC trust, artifact patterns và branch/PR policy; thêm check phát hiện tái diễn.

8. **Hậu kiểm có thể truy vết:** thời gian phát hiện, thời gian revoke, các bước xác minh, owner và bài học cải tiến. Chỉ kết luận “đã xử lý” khi nguồn credential đích xác nhận token cũ không còn quyền.

### 12.2. Xóa log không đủ

Ngay cả khi một build log được xóa/ẩn, dữ liệu có thể đã được tải về, sao lưu, gửi sang Slack, lưu trong cache hoặc hệ thống log ngoài. **Thu hồi credential ở dịch vụ đích là hành động quyết định** đối với token có khả năng cấp quyền. Với dữ liệu khách hàng không thể “rotate”, phải đánh giá phạm vi lộ và áp dụng quy trình xử lý riêng.

### 12.3. Không vô tình làm sự cố lan rộng

| Phản ứng sai | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| Copy token thật vào issue để hỏi người khác | Thêm một nơi lưu bí mật. | Gửi metadata không nhạy cảm, dùng kênh bảo mật. |
| In lại token để kiểm chứng masking | Tạo thêm bản sao. | Kiểm tra bằng marker giả ở lab. |
| Chỉ xóa build log, giữ token còn hiệu lực | Token có thể đã bị sao chép. | Revoke/rotate ở nguồn cấp. |
| Push secret mới vào Git để tạm sửa pipeline | Secret đi vào lịch sử repo và PR. | Cấu hình secret store/secured variable đúng phạm vi. |
| Tắt tất cả merge checks để deploy “sửa nhanh” | Mở thêm rủi ro thay đổi không kiểm soát. | Incident change process được duyệt và quyền tạm thời. |
| Cấp token admin mới cho bot cũ | Có thể tái tạo sự cố với mức tác động lớn hơn. | Least privilege, sửa root cause và trust boundary. |

## 13. Checklist review bảo vệ biến bí mật

| Nhóm | Câu hỏi trước khi chấp nhận | PASS khi |
| --- | --- | --- |
| **Inventory** | Những biến nào là credential hoặc dữ liệu nhạy cảm? | Có danh mục **tên và owner**, không ghi giá trị thật. |
| **Scope** | Workspace/repository/deployment/custom có tối thiểu? | Secret chỉ được cấp cho nơi cần. |
| **Secured** | Credential lưu trong Bitbucket có bật `Secured`? | Đã xác minh UI và nguyên tắc thay token. |
| **Actor** | Ai có quyền sửa branch/YAML hoặc chạy custom pipeline? | Danh tính phù hợp với độ nhạy của secret. |
| **PR** | PR verification có cần production secret không? | Không; có giải pháp test không có production credential. |
| **Deployment** | Step môi trường production có bị giới hạn? | Branch/actor/service role đúng policy khả dụng. |
| **OIDC** | Có thể thay secret dài hạn bằng OIDC không? | Trust policy theo repo/environment, TTL, role đủ hẹp. |
| **SSH** | Key là danh tính CI riêng và đúng quyền? | Không dùng private key cá nhân; xác minh host. |
| **Logs** | Có shell tracing, verbose HTTP, env dump, crash dump? | Đã bỏ hoặc redacted theo quy trình; không thử bằng secret thật. |
| **Artifacts** | File patterns có thu secret/PII không? | Chỉ output được duyệt, không chứa secret. |
| **Cache** | Cache có thư mục config/credential không? | Không đưa secret và dữ liệu nhạy cảm vào cache. |
| **Container** | Image/layer có thể chứa credentials không? | Không dùng build args/layers để cất secret. |
| **External** | Webhook, Slack, CI vendor có nhận log/payload nhạy cảm? | Chỉ dữ liệu tối thiểu, có ACL và retention. |
| **Runner** | Host/runner có trust boundary phù hợp? | Không chạy code không tin cậy với network/secrets production. |
| **Incident** | Có owner thu hồi/rotate và quy trình audit không? | Đã kiểm tra đầu mối và quyền revoke. |

**Cách ghi kết quả:** `PASS` khi có bằng chứng; `FAIL` nếu có rủi ro thật; `NOT RUN` khi không thể thử; `BLOCKED` khi thiếu quyền hoặc cần security approval. Không ghi `PASS` chỉ vì build status xanh.

## 14. Bài thực hành: rà soát luồng secret và logs bằng dữ liệu giả

### 14.1. Bối cảnh

Nhóm sử dụng repository **private lab** `training-team/pipeline-secrets-lab`, branch `feature/LAB-401-security`, PR vào `main` và có `README.md` không rỗng. Tổ chức dùng Bitbucket Pipelines; người học được phép **đọc** cấu hình và chỉ sửa các biến **giả** trong repository lab.

**Không cần và không được dùng** credential của repository production, cloud production account, khách hàng thật, private key cá nhân hoặc service account thật trong bài lab.

### 14.2. Phần A — Xác định ranh giới quyền

1. Mở **Repository settings → Pipelines → Repository variables** của repo lab bằng tài khoản được cấp quyền.
2. Ghi danh sách **tên biến, scope, trạng thái secured và mục đích**; không chép giá trị thật.
3. Xem **Workspace variables** và **Deployments** nếu được cấp quyền; ghi trường hợp thiếu quyền là `NOT RUN`.
4. Xác định ai có quyền sửa `bitbucket-pipelines.yml`, ai được merge `main` và ai quản trị staging deployment.
5. Vẽ luồng dữ liệu: biến cấp vào step nào; output nào là log/artifact/cache/webhook.

### 14.3. Phần B — Tạo marker giả

Trong repo lab (nếu được phép), tạo một secured variable `LAB_MARKER` có giá trị **vô hại**:

~~~text
LAB_ONLY_NOT_A_REAL_SECRET
~~~

Marker này **không cấp quyền** vào bất kỳ hệ thống nào. Mục tiêu là thực hành **quy trình cấu hình** chứ không kiểm tra cơ chế redaction bằng việc cố tình phát tán credential.

Ghi lại:

~~~text
Variable: LAB_MARKER
Scope: Repository (lab)
Secured: Yes
Owner: ...
Environment: lab only
Has real privilege: No
~~~

### 14.4. Phần C — Chạy pipeline **không in marker**

Ví dụ YAML riêng trong repo lab:

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Check lab variable without exposing its value
          script:
            - test -s README.md
            - test -n "$LAB_MARKER"
            - echo "Lab marker is configured; value is intentionally hidden"
~~~

1. Tạo PR lab chứa YAML trên.
2. Chạy pipeline và kiểm tra **không có lệnh in marker**.
3. Xem log; chỉ cần chứng minh bước `test -n` đạt và thông báo đã xuất hiện.
4. Kiểm tra `artifacts`/`caches` **không** được khai báo trong ví dụ; không có file chứa marker được xuất bản từ step.
5. Nếu `test -n` thất bại, xác minh tên/scope và quyền, **không** bật trace hoặc in env để tìm.

### 14.5. Phần D — Thiết kế lại một pipeline rủi ro theo lý thuyết

Người hướng dẫn đưa kịch bản **giả lập**, không chạy mã gây lộ:

~~~text
Nguồn: PR từ branch feature.
Step test chạy với production API token ở repository scope.
Test runner tự ghi toàn bộ HTTP request vào debug log.
Toàn bộ thư mục reports/ được upload làm artifact.
Build status hiển thị SUCCESSFUL.
~~~

Hãy trả lời:

1. Token đang ở scope quá rộng hay không?
2. Vì sao `Secured` không đủ nếu request được ghi ra file/report?
3. Những người nào có thể đọc artifact hoặc logs?
4. Có thể thay token dài hạn bằng deployment-scoped credential/OIDC không?
5. Làm sao tách PR test không credential khỏi deploy step?
6. Nếu token đã lộ, các bước revoke/rotation và audit nào là ưu tiên?
7. Vì sao build `SUCCESSFUL` không đồng nghĩa secret đã được bảo vệ?

### 14.6. Phần E — Optional: kiểm tra OIDC **không xuất token**

Nếu repo lab có quyền cấu hình OIDC và environment staging phù hợp, dùng ví dụ ở phần 8 để kiểm tra `BITBUCKET_STEP_OIDC_TOKEN` **có sẵn**. Không cấu hình trust policy quá rộng chỉ để làm bài lab, không gọi production cloud APIs. Nếu không có quyền, ghi `NOT RUN` và giải thích trust policy cần giới hạn repo/environment.

### 14.7. Mẫu biên bản thực hành

~~~text
Workspace / repository (lab): ...
PR ID / source -> destination: ...
Người phụ trách Pipelines / security review: ...
Variable scope inventory (chỉ tên): ...
LAB_MARKER secured setting: PASS / FAIL / NOT RUN
Pipelines step có in giá trị? Không / Có (chỉ marker giả)
Log kiểm tra: PASS / FAIL / NOT RUN
Artifacts/cache kiểm tra: PASS / FAIL / NOT RUN
PR step có production credential? Không / Có / Chưa xác minh
Deployment permission: PASS / FAIL / NOT RUN
OIDC trust review: PASS / FAIL / NOT RUN
Rủi ro về SSH key/token: ...
Rủi ro ở runner và external logs: ...
Thao tác giảm quyền được đề xuất: ...
Giả định incident: bước đầu cần làm: ...
Blockers, chủ sở hữu và hành động tiếp theo: ...
~~~

### 14.8. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Phân biệt secret** | Xác định credential, PII và metadata nhạy cảm phù hợp. |
| **Variable scopes** | Giải thích workspace/repo/deployment/custom và precedence. |
| **Secured vs masking** | Nêu được vì sao log masking không bảo vệ network/artifacts/cache. |
| **Không làm lộ dữ liệu** | Lab dùng marker vô hại và không in token thật. |
| **CI architecture** | PR test không cần production secret; deploy step bị giới hạn. |
| **OIDC/SSH** | Biết điều kiện trust policy, key chuyên dụng và least privilege. |
| **Phản ứng sự cố** | Ưu tiên revoke/rotate, xác định phạm vi và khắc phục nguyên nhân. |
| **Bằng chứng** | Có kết quả quan sát thực; ghi `NOT RUN` khi không thử. |

## 15. Tình huống lỗi và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý an toàn |
| --- | --- | --- |
| Biến có cấu hình nhưng step không nhận | Sai tên, scope, deployment step hoặc override. | Kiểm tra tên/cấp biến; dùng `test -n`, không in giá trị. |
| Secured variable bị “mất” sau khi lưu | UI che giá trị và không cho sửa trực tiếp. | Thay thế/rotate theo quy trình, không tìm cách đọc lại bằng debug. |
| Giá trị đúng ở staging nhưng sai ở production | Deployment variable trùng tên/precedence. | Rà soát scope và môi trường được gắn cho step. |
| Một script PR thấy credential quá rộng | Token nằm ở repo/workspace scope hoặc runner có quyền môi trường. | Chuyển secret vào môi trường/manager phù hợp, kiểm soát source và actor. |
| Build log không thấy secret nên tưởng an toàn | Masking che log nhưng process/file/network vẫn có thể chứa. | Kiểm tra đầy đủ artifacts/cache/egress, không thử in token. |
| Artifact bất ngờ chứa auth header | Tool debug/HTTP dump ghi request vào file rồi upload. | Stop export, revoke token, rà soát artifacts và logging. |
| Log collector chứa dữ liệu không có ở Bitbucket UI | External collector nhận raw log hoặc transform khác. | Xác định nguồn, hạn chế ACL/retention, incident process. |
| Docker image chứa config có credential | Build context, `ARG`, layer hoặc cache. | Thu hồi token, xây image mới và kiểm tra registry/history. |
| Credential xuất hiện qua shared pipeline variable | Dùng output variables sai mục đích. | Ngừng chia sẻ, rotate nếu đã lộ, tách secret handling. |
| OIDC step thiếu token | Chưa bật OIDC cho step hoặc cấu hình không phù hợp. | Kiểm tra `oidc: true` và environment; không in JWT. |
| OIDC có token nhưng cloud từ chối | Issuer/audience/claims/trust policy không khớp. | Kiểm tra policy/identity metadata không nhạy cảm, không mở rộng role bừa bãi. |
| OIDC cho mọi branch nhận production role | Trust policy hoặc deployment controls quá rộng. | Giới hạn repo/environment/actor, audit những lần cấp quyền. |
| SSH auth lỗi | Public key chưa được cấp ở remote hoặc fingerprint sai. | Kiểm tra key/fingerprint theo nguồn đáng tin, không tắt host verification. |
| Runner xử lý PR không tin cậy có network production | Runner isolation/labels/network chưa phù hợp. | Tách runner/permission, chặn secret và egress. |
| Script cần debug nên bật verbose trên production | Nguy cơ in header/env/log nhạy cảm. | Tái hiện với dữ liệu giả trong lab và output tối thiểu. |
| PR build xanh nhưng security review chưa xong | Build status không kiểm tra secret exposure. | Yêu cầu review và kiểm tra các luồng dữ liệu riêng. |
| Token đã đổi ở Bitbucket nhưng vẫn dùng được bản cũ | Token cũ chưa revoke ở dịch vụ phát hành. | Thu hồi ở nguồn; audit và xác minh credential cũ mất quyền. |
| Webhook/Slack có nhiều thông tin hơn mong đợi | Bot forward toàn bộ log hoặc payload. | Chỉ gửi metadata/link có phân quyền, rà soát subscription. |
| Không biết ai quản lý token cũ | Thiếu inventory, token cá nhân dùng cho CI. | Chuyển sang service identity, ghi owner, kế hoạch rotate. |

## 16. Quy tắc vận hành cho đội phát triển

### 16.1. Định nghĩa tối thiểu “Pipeline được phép dùng secret”

Một pipeline/step chỉ được nhận credential nhạy cảm nếu:

1. Có **mục đích kỹ thuật rõ**, không có phương án không secret hoặc role ngắn hạn an toàn hơn.
2. Có owner của secret và quyền ở dịch vụ đích được mô tả.
3. Có **scope nhỏ nhất**, TTL/rotation và phương thức revoke đã xác minh.
4. Code chạy trong step được quản lý ở trust level phù hợp; có review YAML/scripts/images.
5. Deployment/runner/network giới hạn đúng môi trường.
6. Logs, artifacts, cache, shared variables và webhook đã được rà soát.
7. Có bằng chứng về trạng thái PR/merge checks, build current SHA và môi trường deploy.
8. Có kế hoạch xử lý nếu bị lộ hoặc kết quả kiểm tra không đầy đủ.

### 16.2. Chu kỳ rà soát đề xuất

- **Khi thêm token/SSH key:** ghi owner, scope, thời hạn, người có thể sử dụng trong CI.
- **Mỗi PR chỉnh pipeline:** reviewer có hiểu bảo mật kiểm tra biến, steps, runner và artifacts.
- **Mỗi lần đổi cloud role/OIDC trust:** rà soát đúng claims và thử từ chối workload không được phép.
- **Mỗi đợt release:** kiểm tra production role, deployment permission, build artifacts và rollback.
- **Khi nhân sự rời nhóm:** thu hồi quyền Bitbucket/runner/cloud/secret manager và rotate các credential dùng chung có rủi ro.
- **Khi có nghi ngờ lộ:** áp dụng runbook sự cố, không chờ chu kỳ rà soát định kỳ.

Thời gian kiểm tra phụ thuộc mức độ nhạy cảm và quy trình tổ chức; bảng trên là **đề xuất**, không phải lịch bắt buộc do Bitbucket tự thiết lập.

### 16.3. Các chỉ số có ý nghĩa

| Chỉ số | Cần theo dõi |
| --- | --- |
| Tỷ lệ deployment credentials còn là key dài hạn | Mức tiến triển chuyển sang OIDC/short-lived credentials. |
| Secret ở workspace/repository scope không cần thiết | Phạm vi cấp quyền quá rộng cần thu hẹp. |
| Pipeline steps dùng secret | Số step thực sự cần và những step đang nhận quá mức. |
| Lần phát hiện secret trong logs/artifacts | Cảnh báo, incident triage và nguyên nhân gốc. |
| Thời gian revoke khi nghi ngờ lộ | Mức độ sẵn sàng xử lý sự cố. |
| Secret không có owner/rotation date | Nợ vận hành và rủi ro offboarding. |
| PR từ nguồn không tin cậy có quyền nhạy cảm | Vi phạm trust boundary phải ưu tiên khắc phục. |
| Số lần bật debug quá mức trong production step | Dấu hiệu cần đào tạo và cải tiến tooling. |

Đừng đặt KPI chỉ là “không thấy chuỗi token trong logs”. Một log đã được masking thành công vẫn có thể che giấu thiết kế sai về secret scope hoặc egress.

## 17. Ghi nhớ

- **Secured variable** trong Bitbucket che giá trị trong UI và một số trường hợp logs, **không ngăn code bên trong step dùng hoặc truyền secret ra ngoài**.
- **Variable precedence:** Pipeline > Deployment > Repository > Workspace. Secret production nên hạn chế ở bước/môi trường cần thiết, thay vì chia cho mọi repo và mọi PR.
- Rủi ro rò dữ liệu không chỉ nằm ở `echo`: còn **shell trace, HTTP debug, test reports, artifacts, cache, Docker layers, shared output, webhook, log aggregator và runner host**.
- Không in credential thật để kiểm tra masking. Dùng **`test -n`**, marker giả và kiểm chứng logs/artifacts theo cách an toàn.
- **PR tests** nên chạy không có production secrets; **deployment steps** phải có quyền và trust level riêng. Merge checks không bảo vệ bí mật trước khi pipeline chạy.
- **OIDC** giúp tránh credential dài hạn khi dịch vụ đích hỗ trợ, nhưng temporary tokens vẫn nhạy cảm và **trust policy phải giới hạn repository/environment/role**.
- **SSH key/API token** nên thuộc danh tính CI riêng, least privilege, có owner, rotation và phương án revoke; không dùng khóa cá nhân hoặc admin token cho kiểm thử thông thường.
- Khi nghi lộ, **cô lập và revoke/rotate ở nguồn cấp** trước, rồi đánh giá logs/artifacts/caches/third-party copies và nguyên nhân gốc. Xóa log đơn thuần không đủ.
- Chất lượng bảo vệ secret được đánh giá qua **quyền, đường đi dữ liệu, bằng chứng kỹ thuật, khả năng phát hiện và phản ứng**, không qua màu xanh của pipeline.

## Tài liệu tham khảo chính thức

- [Atlassian — Variables and secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Generate support logs in Pipelines (secure variables vs files)](https://support.atlassian.com/bitbucket-cloud/kb/generate-support-logs/)
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/)
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Atlassian — Custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Atlassian — Set up Pipelines SSH keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-pipelines-ssh-keys-on-linux/)
- [Atlassian — Use multiple SSH keys in your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/use-multiple-ssh-keys-in-your-pipeline/)
- [Atlassian — Pipeline start conditions and PR pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
