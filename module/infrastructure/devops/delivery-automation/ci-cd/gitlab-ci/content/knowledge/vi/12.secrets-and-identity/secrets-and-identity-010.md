# Ngăn bí mật xuất hiện trong log, artifact, cache và ảnh container

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Lưu secrets trong CI/CD variables hoặc secret manager mới chỉ giải quyết nơi lưu trữ ban đầu. Trong lúc job chạy, script có thể vô tình in giá trị ra log, đóng gói tệp bí mật vào artifact, lưu credential trong cache hoặc đưa chúng vào một lớp của container image. Những bản sao này có thể tồn tại lâu hơn job, được tải xuống bởi người có quyền đọc artifact, chia sẻ giữa các pipeline hoặc đẩy lên registry.

Mục tiêu của bài học là giữ secrets trong phạm vi job cần sử dụng và ngăn chúng đi vào các đầu ra được lưu hoặc chia sẻ. Sau bài học, người học có thể nhận diện đường rò rỉ qua log, trace, báo cáo, artifact, cache và image; cấu hình pipeline để chỉ lưu dữ liệu cần thiết; dùng BuildKit secret mount khi build image; và ứng phó khi phát hiện secret đã xuất hiện trong một đầu ra.

## 1. Bản đồ các đường rò rỉ

Một secret có thể được cấp an toàn từ GitLab variable hoặc secret manager nhưng vẫn bị lộ ở giai đoạn sử dụng. Hãy theo dõi toàn bộ vòng đời của nó:

```mermaid
flowchart TD
    A[GitLab variable hoặc secret manager] --> B[Job nhận secret]
    B --> C{Script sử dụng secret}
    C --> D[Log và debug trace]
    C --> E[Artifact và test report]
    C --> F[Cache]
    C --> G[Docker build context và image layers]
    D --> H[Người có quyền xem log]
    E --> I[Người tải artifact/report]
    F --> J[Pipeline/job khác khôi phục cache]
    G --> K[Registry và người kéo image]
```

Mỗi đầu ra có vòng đời và nhóm người có thể truy cập khác nhau. Log có thể được giữ theo chính sách job/project; artifact có thể tải xuống; cache có thể được tái sử dụng; image có thể được lưu trong registry lâu dài. Vì vậy, không nên coi việc bật `masked` là đủ để bảo vệ mọi đầu ra.

| Kênh | Cách secret có thể lọt vào | Rủi ro chính |
| --- | --- | --- |
| Job log | `echo`, shell tracing, lệnh lỗi, debug trace, dump biến môi trường | Người có quyền đọc log nhìn thấy secret hoặc một phần secret |
| Artifact/report | Đóng gói `.env`, key, config, log ứng dụng hoặc report chứa header/token | Secret được tải xuống, chia sẻ hoặc giữ lại sau job |
| Cache | Cache cả home directory, thư mục cấu hình hoặc workspace chứa credential | Job khác khôi phục được dữ liệu nhạy cảm; cache có thể bị ghi đè hoặc đầu độc |
| Container image | `COPY` secret vào build context, dùng `ARG`/`ENV`, ghi secret vào layer | Secret còn trong layer, image history, registry hoặc image đã phân phối |

## 2. Giữ secrets khỏi job log và debug trace

### Không in giá trị bí mật

Không dùng `echo`, `printf`, `cat`, `env`, `printenv` hoặc `set` để hiển thị giá trị secret. Không in toàn bộ request headers, connection strings, environment hoặc cấu hình client nếu chúng có thể chứa credential.

Ví dụ không an toàn:

```yaml
publish-package:
  script:
    - echo "$NPM_PUBLISH_TOKEN"
    - printenv
    - npm config set //registry.example.invalid/:_authToken "$NPM_PUBLISH_TOKEN"
    - npm publish
```

Hai lệnh đầu có thể đưa token hoặc biến nhạy cảm khác vào job log. `masked` có thể che một số lần xuất hiện nguyên dạng, nhưng không bảo đảm che được giá trị đã encode, chia nhỏ, biến đổi hoặc xuất hiện trong ngữ cảnh mà cơ chế masking không nhận diện.

Phiên bản an toàn hơn chỉ kiểm tra sự hiện diện của biến và chạy công cụ mà không in giá trị:

```yaml
publish-package:
  script:
    - test -n "${NPM_PUBLISH_TOKEN:-}" || { echo "Publish token is unavailable"; exit 1; }
    - npm config set //registry.example.invalid/:_authToken "$NPM_PUBLISH_TOKEN"
    - npm publish
    - rm -f .npmrc
```

Ví dụ này không in token, nhưng vẫn cần xem xét nơi `.npmrc` được tạo, quyền truy cập của nó và việc dọn dẹp. Nếu công cụ hỗ trợ đọc credential từ file hoặc stdin, hãy ưu tiên cách đó và đặt file trong thư mục tạm có quyền hạn chế. Không upload file cấu hình xác thực vào artifact hoặc cache.

### Tránh shell tracing và lệnh debug

Shell tracing như `set -x` in lệnh cùng các giá trị đã mở rộng trước khi thực thi. Nếu lệnh chứa token, password hoặc private path, trace có thể ghi chúng vào log.

```bash
# Không bật tracing trong đoạn xử lý secret
set +x
deploy-tool --token "$DEPLOY_TOKEN" --environment staging
```

Nếu cần debug phần khác của script, chỉ bật tracing cho đoạn không sử dụng secrets rồi tắt trước khi đọc hoặc truyền secret. Cẩn thận với `CI_DEBUG_TRACE`: đây là chế độ debug chi tiết của job, có thể làm lộ biến và lệnh đã mở rộng. Không bật trên pipeline không tin cậy hoặc job có quyền production chỉ để xem lỗi thông thường.

### Hiểu đúng về Masked và Hidden

GitLab CI/CD variable có thể được đánh dấu `masked` để giảm khả năng giá trị nguyên dạng xuất hiện trong job log. Một số phiên bản/hình thức variable còn hỗ trợ `hidden`, nhằm ngăn hiển thị lại giá trị trong giao diện sau khi lưu. Hai thuộc tính này không ngăn tiến trình trong job đọc secret.

Masked không phải bộ lọc DLP tổng quát. Nếu script in một phần token, encode token, ghép token thành chuỗi khác hoặc gửi ra mạng, masking không bảo vệ được. Vì vậy, nguyên tắc chính vẫn là không in secret, hạn chế debug và kiểm soát mã được phép nhận secret.

### Giới hạn quyền đọc log

Chỉ cấp quyền xem job log cho vai trò cần thiết. Hạn chế chia sẻ link log ra ngoài, không sao chép log chứa dữ liệu nhạy cảm vào issue/chat, và áp dụng thời gian lưu phù hợp với chính sách tổ chức. Nếu cần giữ log để điều tra, hãy redaction trước khi chuyển sang hệ thống lưu trữ dài hạn.

## 3. Ngăn secrets lọt vào artifact và báo cáo

Artifact được thiết kế để lưu đầu ra của job như binary, gói phát hành, báo cáo test hoặc file phân tích. GitLab có thể giữ artifact sau khi job kết thúc và cho phép người có quyền tải xuống. Vì vậy, mỗi đường dẫn trong `artifacts:paths` cần được xem là dữ liệu sẽ rời khỏi workspace tạm của job.

Không khai báo toàn bộ repository hoặc toàn bộ workspace làm artifact nếu chỉ cần một thư mục đầu ra. Tránh các mẫu rộng như `paths: - .` hoặc `paths: - '**/*'`, vì chúng có thể gom `.env`, file cấu hình cá nhân, key, log và thư mục tạm.

Ví dụ chỉ lưu gói build:

```yaml
build-app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week
```

Ở đây chỉ thư mục `dist/` được lưu. Trước khi dùng cấu hình này, xác minh `dist/` không chứa `.env`, token, private key hoặc file cấu hình được tạo từ secret. Thời hạn `expire_in` giúp giới hạn vòng đời artifact, nhưng không thay thế kiểm soát nội dung và quyền tải xuống.

### Dùng `exclude` và chọn đường dẫn rõ ràng

`artifacts:exclude` có thể loại một số đường dẫn khỏi artifact, nhưng cách an toàn nhất vẫn là chỉ định chính xác các tệp cần lưu. Ví dụ:

```yaml
package-app:
  script:
    - ./scripts/package.sh
  artifacts:
    paths:
      - build/release/
    exclude:
      - build/release/**/*.env
      - build/release/**/*.pem
      - build/release/**/credentials.json
```

`exclude` hỗ trợ loại các mẫu không cần thiết trong phạm vi artifact. Hãy kiểm tra hành vi glob và cấu trúc thư mục thực tế; đừng dựa vào một mẫu exclude để bù cho việc thu thập toàn bộ workspace. Không tạo secret trong thư mục release ngay từ đầu nếu có thể tránh.

### Báo cáo kiểm thử cũng có thể chứa secrets

JUnit, coverage, dotenv report, log ứng dụng và báo cáo bảo mật đều có thể chứa URL nội bộ, request header, connection string hoặc biến môi trường. Đặc biệt, `artifacts:reports:dotenv` được dùng để chuyển biến sang job sau; nếu đưa token vào dotenv report, secret có thể được lưu dưới dạng artifact và truyền cho các job downstream.

```yaml
test-integration:
  script:
    - ./tests/integration.sh --report reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/summary.json
    expire_in: 3 days
```

Chỉ giữ report cần thiết và cấu hình ứng dụng để loại bỏ header/token trước khi ghi report. Không đưa `DEPLOY_TOKEN`, password hoặc private key vào dotenv report. `when: always` có thể lưu report ngay cả khi job thất bại; hãy kiểm tra nội dung báo cáo ở cả đường chạy thành công và thất bại.

Nếu artifact chứa secret, xóa artifact theo khả năng và chính sách lưu trữ của GitLab, nhưng đồng thời phải rotate/revoke secret. Một bản sao đã được tải xuống hoặc lưu trong backup có thể không bị xóa cùng artifact gốc.

## 4. Ngăn secrets lọt vào cache

Cache giúp tăng tốc pipeline bằng cách tái sử dụng dữ liệu như dependency đã tải. Cache không phải kho lưu secret và cũng không phải kênh chuyển giao đầu ra bắt buộc giữa job. Nếu cache nhầm thư mục chứa credential, job khác có thể khôi phục được dữ liệu nhạy cảm.

Các thư mục cần tránh cache nếu có thể chứa thông tin xác thực:

- Home directory của user (`~`, `/root`, `/home/gitlab-runner`).
- `.npmrc`, `.pypirc`, `.netrc`, `.git-credentials` và các file cấu hình registry.
- `.docker/config.json`, thư mục cloud CLI như `~/.aws`, `~/.azure`, `~/.config/gcloud`.
- `.ssh`, private key, certificate riêng, `.env` và file cấu hình runtime.
- Toàn bộ workspace hoặc `.` khi job có thể tạo file secret tạm.

Cache đúng thư mục dependency có thể tái tạo:

```yaml
variables:
  NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm-cache"

cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm-cache/
  policy: pull-push

install-and-test:
  script:
    - npm ci --cache "$NPM_CONFIG_CACHE"
    - npm test
```

Ví dụ cache thư mục npm cache, không cache `.npmrc` hoặc home directory. Cần kiểm tra công cụ package manager không ghi token vào thư mục cache này. Nếu có, hãy cấu hình credential riêng ở file tạm bên ngoài đường dẫn cache và xóa sau khi sử dụng.

### Cache key và ranh giới tin cậy

Cache có thể được chia sẻ hoặc khôi phục bởi nhiều job theo key và backend cấu hình. Không dùng cùng cache key cho pipeline đáng tin cậy và pipeline từ fork/branch không tin cậy nếu nội dung cache có thể bị ghi hoặc chứa dữ liệu nhạy cảm. Một pipeline không tin cậy có thể đưa nội dung độc hại vào cache để ảnh hưởng job khác nếu ranh giới cache không được thiết kế phù hợp.

Hãy tách cache theo loại dependency, lockfile và mức tin cậy; dùng `policy: pull` cho job chỉ cần đọc cache; hạn chế job không tin cậy được ghi vào cache dùng chung. Cơ chế phân tách cache protected/non-protected và hậu tố key phụ thuộc cài đặt GitLab; hãy xác minh cấu hình instance/project thay vì giả định mọi cache tự động được cô lập.

Không dùng cache để chuyển artifact cần độ chính xác giữa hai job. Artifact có quan hệ với job tạo ra và được GitLab quản lý theo pipeline; cache là tối ưu hiệu năng, có thể hết hạn, bị thay thế hoặc không có sẵn.

## 5. Ngăn secrets lọt vào container image

Container image có thể chứa nhiều layer. Một secret được copy vào image hoặc ghi trong một layer có thể tồn tại trong image history hoặc các layer cũ, ngay cả khi một layer sau xóa file đó. Vì vậy, xóa secret ở bước cuối Dockerfile không bảo đảm secret đã biến mất khỏi image.

### Không đưa secrets vào Dockerfile `ARG` hoặc `ENV`

Không dùng build argument hoặc environment variable để truyền password/token vào lệnh build nếu chúng có thể được ghi vào metadata, history, build log hoặc layer:

```dockerfile
# Không an toàn: secret có thể bị lưu trong metadata hoặc build output
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm config set //registry.example.invalid/:_authToken "$NPM_TOKEN" \
    && npm ci
```

`ARG` và `ENV` phù hợp với cấu hình không nhạy cảm như phiên bản runtime hoặc chế độ build. Không coi `ARG` là secret store. `ENV` còn tồn tại trong cấu hình runtime của image nếu không được thay đổi ở layer sau.

### Dùng BuildKit secret mount

Docker BuildKit hỗ trợ truyền secret vào một bước build qua mount tạm thời. Secret không được thêm vào layer image chỉ vì được mount; tuy nhiên, lệnh trong bước build vẫn có thể cố ý copy hoặc in nội dung đó. Hãy bảo đảm lệnh chỉ dùng secret để xác thực và không lưu nó vào output.

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22-alpine AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci --omit=dev

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=dependencies /app/node_modules ./node_modules
COPY src/ ./src/
USER node
CMD ["node", "src/index.js"]
```

Trong pipeline, nếu `NPMRC_FILE` là GitLab File variable:

```yaml
build-image:
  image: docker:27-cli
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2375
    DOCKER_TLS_CERTDIR: ""
  script:
    - test -f "$NPMRC_FILE"
    - docker buildx build --secret id=npmrc,src="$NPMRC_FILE" -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

Ví dụ này cần Docker daemon/BuildKit và quyền executor được cấu hình phù hợp; không phải mọi Docker executor đều cần hoặc nên dùng Docker-in-Docker privileged. Trong môi trường thật, ưu tiên builder được tổ chức phê duyệt và xác thực registry an toàn. Không bật `CI_DEBUG_TRACE` hoặc log lệnh có thể tiết lộ đường dẫn/giá trị nhạy cảm trong lúc build.

### Giữ secret khỏi build context

Docker build context là tập hợp tệp được gửi cho builder. Nếu `.env`, private key hoặc file cấu hình xác thực nằm trong context, chúng có thể bị gửi đến builder ngay cả khi Dockerfile không `COPY` chúng vào image. Dùng `.dockerignore` để loại tệp nhạy cảm:

```text
.env
.env.*
!.env.example
*.pem
*.key
id_rsa
id_ed25519
.ssh/
.aws/
.docker/config.json
.npmrc
.pypirc
.git/
```

Danh sách này là ví dụ; điều chỉnh theo cấu trúc project. `.dockerignore` giảm nguy cơ gửi tệp vào build context nhưng không thay thế kiểm tra nội dung. Không đặt secret trong thư mục build context nếu không cần, và kiểm tra Dockerfile cùng các lệnh build có copy hoặc sinh dữ liệu nhạy cảm hay không.

### Đừng nhầm multi-stage build với xóa secret khỏi lịch sử layer

Multi-stage build giúp chỉ copy những đầu ra cần thiết từ stage build sang stage runtime. Nó không tự xóa secret đã được ghi vào layer của stage trước. Nếu secret bị `COPY` hoặc ghi vào filesystem trong stage build, layer đó vẫn có thể nằm trong image được builder lưu hoặc cache. Dùng secret mount để tránh ghi secret vào layer ngay từ đầu; sau đó chỉ copy binary/dependency cần thiết sang runtime stage.

## 6. Kiểm tra image và đầu ra trước khi phát hành

Trước khi push image hoặc upload artifact, kiểm tra danh sách file và cấu hình để phát hiện dữ liệu không mong muốn. Có thể dùng scanner hoặc công cụ kiểm tra secret đã được tổ chức phê duyệt. Kết quả quét nên được xử lý cẩn thận vì báo cáo phát hiện cũng có thể chứa đoạn secret hoặc đường dẫn nhạy cảm.

Checklist kiểm tra image:

1. Xem Dockerfile và build script để tìm `ARG`, `ENV`, `COPY` hoặc `RUN` có tham chiếu secret.
2. Kiểm tra `.dockerignore` và thư mục build context.
3. Dùng BuildKit secret mount cho credential cần thiết trong lúc build.
4. Kiểm tra image config, history và filesystem ở các stage được phát hành.
5. Xác minh image được push đúng registry/repository và quyền tải image phù hợp.
6. Nếu phát hiện secret, rotate/revoke ngay; build và phát hành image mới sau khi loại bỏ nguyên nhân.

Checklist kiểm tra artifact/cache:

1. Đọc `artifacts:paths`, `artifacts:reports`, `artifacts:exclude` và `cache:paths`.
2. Xác nhận chỉ file cần thiết được lưu; không upload workspace hoặc home directory toàn bộ.
3. Kiểm tra report thất bại và log khi `when: always` được dùng.
4. Kiểm tra dotenv report không chứa token/password.
5. Tách cache theo dependency và mức tin cậy; không cache thư mục credential.
6. Đặt thời hạn artifact/cache và quyền truy cập phù hợp.

## 7. Phản ứng khi phát hiện secret bị lộ

Nếu secret đã xuất hiện trong log, artifact, cache hoặc image, hãy coi nó là đã bị lộ. Không chỉ xóa dòng log hoặc build lại image rồi cho rằng sự cố đã kết thúc.

Thực hiện theo trình tự:

1. **Thu hồi hoặc rotate credential:** vô hiệu hóa token/key cũ hoặc tạo credential mới với quyền tối thiểu. Ưu tiên chặn khả năng bị lạm dụng ngay.
2. **Xác định phạm vi:** tìm các pipeline, job, artifact, cache key, image tag/digest, registry và hệ thống log có thể chứa bản sao.
3. **Hạn chế truy cập:** khóa quyền tải artifact/image/log nếu cần; tạm dừng job hoặc runner có thể tiếp tục phát tán secret.
4. **Xóa bản sao theo chính sách:** xóa artifact, cache và image bị ảnh hưởng khi hệ thống cho phép; xử lý backup hoặc bản sao bên ngoài theo quy trình tổ chức.
5. **Sửa nguyên nhân:** loại bỏ lệnh in secret, thay đường dẫn artifact/cache, dùng file variable hoặc secret mount và cập nhật `.dockerignore`.
6. **Xác minh:** chạy pipeline kiểm tra mới, quét đầu ra và xác nhận secret cũ không còn được chấp nhận.
7. **Ghi nhận sự cố:** lưu thời gian, phạm vi, credential bị ảnh hưởng, hành động thu hồi và biện pháp phòng ngừa.

Xóa một artifact hoặc image tag không bảo đảm mọi bản sao đã biến mất. Registry có thể giữ layer hoặc manifest theo chính sách retention; cache có thể nằm trên backend dùng chung; log có thể được chuyển sang hệ thống khác. Thu hồi credential là bước quan trọng nhất để vô hiệu hóa bản sao đã bị sao chép.

## 8. Mẫu cấu hình tổng hợp

Ví dụ sau kết hợp cách lưu artifact có chọn lọc, cache dependency riêng và kiểm tra secret mà không in giá trị:

```yaml
stages:
  - test
  - package

variables:
  NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm-cache"

test-app:
  stage: test
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm-cache/
    policy: pull-push
  script:
    - test -n "${NPM_READ_TOKEN:-}" || { echo "NPM token is unavailable"; exit 1; }
    - npm ci --cache "$NPM_CONFIG_CACHE"
    - npm test
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/summary.json
    expire_in: 3 days

package-app:
  stage: package
  needs:
    - job: test-app
      artifacts: false
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Ví dụ giả định ứng dụng có report JUnit và summary đã được làm sạch. Nếu `NPM_READ_TOKEN` được dùng để xác thực registry, hãy cấu hình nó trong CI/CD settings hoặc secret manager; không ghi token vào `package.json`, `.npmrc` được commit hoặc thư mục cache. Cần bảo đảm công cụ npm không lưu credential vào `.npm-cache` và report không chứa token.

Trong pipeline thực tế, nên tách bước xác thực dependency khỏi bước build nếu cần giới hạn job nào nhận secret. Job test không nhất thiết cần token triển khai; job package cũng không nên nhận token nếu chỉ cần tạo binary. Mỗi secret nên được cấp cho đúng job và đúng ref/environment.

## 9. Ghi nhớ khi thiết kế pipeline

- `masked` chỉ giảm việc secret nguyên dạng xuất hiện trong log; không ngăn script đọc, biến đổi hoặc gửi secret ra ngoài.
- Không bật `CI_DEBUG_TRACE` hoặc shell tracing quanh lệnh dùng secret; không dump toàn bộ environment.
- Chỉ khai báo artifact/report cần thiết; kiểm tra cả report khi job thất bại và tránh đưa secrets vào dotenv report.
- Cache dependency có thể tái tạo, không cache home directory, credential file hoặc toàn bộ workspace.
- Tách cache theo key và mức tin cậy; không cho pipeline không tin cậy ghi cache dùng chung với job phát hành.
- Không truyền secret qua Docker `ARG`/`ENV`, không copy secret vào build context hoặc layer; dùng BuildKit secret mount.
- Dùng `.dockerignore` để loại file nhạy cảm khỏi build context và kiểm tra image trước khi push.
- Khi phát hiện secret bị lộ, rotate/revoke trước rồi mới xử lý log, artifact, cache, image và các bản sao.

Bảo vệ secrets là kiểm soát mọi nơi dữ liệu có thể đi qua sau khi job nhận chúng. Khi log được làm sạch, artifact và cache chỉ chứa đầu ra cần thiết, còn image được build bằng secret mount và build context có kiểm soát, pipeline có thể tự động hóa việc kiểm thử và phát hành mà không biến các sản phẩm trung gian thành kho credential.
