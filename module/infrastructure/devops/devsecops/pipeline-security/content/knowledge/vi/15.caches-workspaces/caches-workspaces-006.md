# Ngăn bí mật, cấu hình xác thực và tệp tạm đi vào cache

Trong module `DEVSECOPS_PIPELINE_SECURITY`, cache giúp pipeline tái sử dụng dependency đã tải, dữ liệu compiler và các kết quả trung gian có thể tạo lại. Nhưng cache cũng là một kho lưu trữ lâu hơn vòng đời của một process hoặc job. Nếu cache path bao phủ toàn bộ workspace, thư mục home hoặc thư mục tạm, pipeline có thể vô tình lưu SSH key, token, kubeconfig, file cấu hình registry, credential helper, log chứa secret hoặc tệp tạm được tạo trong lúc build.

Một khi bí mật đã vào cache, việc xóa file ở workspace hiện tại không xóa bản sao đã upload. Job khác có thể khôi phục cache, artifact có thể được tải xuống hoặc backend có thể giữ entry tới khi hết hạn. Nếu cache được chia sẻ giữa branch, repository hoặc trust domain, một lần rò rỉ có thể mở rộng phạm vi ảnh hưởng. Vì vậy, bảo vệ cache phải bắt đầu từ lựa chọn dữ liệu được phép lưu, vị trí tạo credential và quyền đọc/ghi của cache.

Nguyên tắc cốt lõi là **chỉ cache những đường dẫn được xác định rõ là có thể tái tạo và không nhạy cảm; mọi dữ liệu khác mặc định bị loại khỏi phạm vi lưu trữ**. Bộ lọc loại trừ, cleanup và secret scanning là các lớp hỗ trợ. Chúng không thay thế allowlist path, secret scope hẹp và ranh giới quyền cache.

## 1. Xem cache là nơi lưu trữ có thể tồn tại sau job

Cache không phải vùng nhớ tạm của process. Cache entry có thể được upload lên backend, giữ theo TTL/eviction policy, khôi phục bởi job khác và sao chép giữa runner. Tùy nền tảng, entry có thể được nén thành archive và lưu ở object storage hoặc cache service.

Một job có thể tạo ra nhiều loại dữ liệu:

- Dependency/package đã tải và cache của package manager.
- Compiler cache, build intermediate và file sinh ra để tăng tốc.
- Source checkout, generated code, test report và log.
- Cấu hình xác thực được tạo để truy cập registry hoặc dịch vụ.
- Secret file, private key, certificate, token và socket của agent.
- File tạm, crash dump, shell history và diagnostic bundle.
- Trạng thái ứng dụng hoặc công cụ có thể chứa URL nội bộ, thông tin tài khoản hay dữ liệu khách hàng.

Không phải dữ liệu nào có thể tái tạo cũng an toàn để cache. Ví dụ, package cache có thể chứa metadata truy cập registry hoặc URL có token nếu được cấu hình sai; thư mục home có thể chứa credential helper; thư mục build có thể chứa file `.env` được copy từ source. Cần kiểm tra nội dung và hành vi của công cụ trước khi đưa path vào cache.

### Phân biệt ba vùng dữ liệu

| Vùng | Mục đích | Cách xử lý |
|---|---|---|
| Cache | Tái sử dụng dữ liệu trung gian có thể tái tạo | Allowlist path, key đúng nội dung, trust scope và integrity check |
| Artifact | Chuyển giao hoặc lưu đầu ra cần truy vết/phát hành | Upload riêng, digest, provenance, access policy và retention |
| Temporary/workspace | Dữ liệu trong thời gian job chạy | Quyền truy cập hẹp, cleanup và hủy runner khi phù hợp |

Không đưa secret vào cache với lý do “chỉ dùng trong thời gian ngắn”. Nếu một job cần credential để tải package, cấp credential cho step đó và để package manager lưu dữ liệu package vào cache path riêng. File xác thực cần nằm ngoài path được lưu.

## 2. Nhận diện dữ liệu nhạy cảm có thể bị cache

Secret không chỉ là giá trị trong secret manager. Nhiều công cụ ghi credential ra file, socket hoặc metadata trong quá trình xác thực.

| Nhóm | Ví dụ tên/path thường gặp | Rủi ro |
|---|---|---|
| SSH | `id_rsa`, `id_ed25519`, `known_hosts`, `.ssh/` | Private key hoặc cấu hình kết nối có thể bị lộ |
| Cloud credential | `.aws/credentials`, `.config/gcloud/`, Azure profile | Access key, refresh token, service principal hoặc session |
| Kubernetes | `.kube/config`, token cache, exec plugin state | Credential truy cập cluster và context nội bộ |
| Container registry | `.docker/config.json`, credential helper state | Token hoặc auth config để pull/push image |
| Package registry | `.npmrc`, `.pypirc`, `pip.conf`, `.config/NuGet/` | Token publish/download hoặc URL registry có credential |
| Git | `.git-credentials`, credential helper store, askpass file | Token truy cập repository |
| Signing | GPG home, private key, signing config | Khả năng ký artifact hoặc package |
| Application | `.env`, `.env.local`, `secrets.json`, `appsettings.*` | Secret runtime, connection string và key |
| IaC | Terraform state, backend config, plan file nhạy cảm | Secret, resource metadata và thông tin hạ tầng |
| Runtime | Agent socket, process dump, shell history | Khả năng truy cập credential hoặc dữ liệu trong bộ nhớ |
| Temporary | `*.tmp`, `*.pem`, `*.p12`, `*.key`, `*.token` | Bản sao secret do script tạo trong job |

Tên file chỉ là dấu hiệu. Một file cấu hình bình thường có thể chứa token; một file không có đuôi `.key` vẫn có thể là private key. Ngược lại, một số file có tên `config` chỉ chứa thiết lập không nhạy cảm. Phải phân loại theo nội dung, nguồn tạo và quyền mà file cấp.

### Dữ liệu nhạy cảm gián tiếp

Log, cache metadata, command history và diagnostic bundle có thể chứa URL có token, request header, username, internal hostname, path, query string hoặc output của lệnh `env`. Không chỉ tìm chuỗi khóa bí mật quen thuộc; kiểm tra cả dữ liệu có thể giúp truy cập hoặc dò tìm hệ thống nội bộ.

## 3. Dùng allowlist path thay vì cache rộng rồi cố loại trừ

Thiết kế an toàn nhất là liệt kê chính xác các thư mục được phép cache. Không cache toàn bộ workspace, `$HOME`, `%USERPROFILE%`, thư mục runner hoặc `/tmp` rồi cố loại bỏ một số file nhạy cảm.

Ví dụ, nếu mục tiêu là tăng tốc npm, cache thư mục package download cụ thể như `~/.npm/_cacache` và không cache `~/.config`, toàn bộ home hoặc `.npmrc`. Nếu mục tiêu là Python package download, cache thư mục pip cache đã xác định, không cache toàn bộ `~/.cache` nếu trong đó có dữ liệu từ công cụ khác. Với compiler, cache đúng thư mục compiler cache, không cache toàn bộ build tree.

Quy trình chọn path:

1. Xác định chính xác công cụ nào tạo dữ liệu cần tái sử dụng.
2. Xác minh path mặc định và path có thể cấu hình của công cụ.
3. Kiểm tra nội dung thực tế sau một lần chạy sạch và một lần chạy có xác thực.
4. Đưa duy nhất path cần thiết vào cấu hình cache.
5. Kiểm tra path có chứa symlink, file config, token hoặc file ngoài dự kiến không.
6. Chạy test cache restore/save và kiểm tra archive/backend metadata.
7. Rà soát lại khi nâng phiên bản công cụ vì cấu trúc thư mục có thể thay đổi.

### Vì sao denylist thường không đủ?

Denylist dựa vào tên file hoặc pattern có thể bỏ sót file mới, file ẩn, file được đặt tên tùy ý hoặc credential nằm trong thư mục con. Một thay đổi toolchain có thể thêm thư mục xác thực mới mà rule loại trừ chưa cập nhật. Allowlist thu hẹp bề mặt dữ liệu được lưu, nên dễ kiểm chứng hơn.

Nếu nền tảng chỉ hỗ trợ pattern include/exclude, ưu tiên include path hẹp. Dùng exclude như lớp bổ sung, không làm ranh giới chính. Xác minh semantics pattern của nền tảng; wildcard `*`, `**`, path tương đối và symlink có thể khác nhau giữa các công cụ.

## 4. Đặt credential ngoài cache path

Thiết kế thư mục sao cho cache và credential có vòng đời độc lập. Ví dụ:

```text
workspace/
  src/                         # source checkout; không cache toàn bộ
  build/                       # output/intermediate; chọn lọc nếu cần
runner-temp/
  auth/                         # credential tạm; không cache, cleanup sau step
  diagnostics/                  # log; không cache mặc định
cache-root/
  npm-download/                 # allowlist cache
  compiler/                     # allowlist cache riêng
```

Không đặt file credential bên trong thư mục package cache hoặc compiler cache chỉ vì tiện thao tác. Nếu công cụ yêu cầu config file trong home, cấu hình biến chỉ đường dẫn tới một file tạm riêng và giữ file đó ngoài cache path.

Ví dụ với npm:

```bash
set -euo pipefail
set +x
umask 077

auth_dir="$(mktemp -d "${RUNNER_TEMP:?}/npm-auth.XXXXXX")"
cleanup() {
  local rc=$?
  trap - EXIT
  rm -rf -- "$auth_dir" || {
    printf '%s\n' 'Could not remove temporary npm auth directory' >&2
    if (( rc == 0 )); then rc=1; fi
  }
  exit "$rc"
}
trap cleanup EXIT

auth_file="$auth_dir/npmrc"
printf '//registry.example.internal/:_authToken=%s\n' "$NPM_READ_TOKEN" > "$auth_file"
chmod 600 "$auth_file"
unset NPM_READ_TOKEN

npm ci --userconfig "$auth_file"
```

Trong workflow cache, chỉ đưa `~/.npm` hoặc một package cache path đã xác minh vào cache. Không đưa `$auth_dir`, `$RUNNER_TEMP` hoặc workspace vào cache. Token nên chỉ đọc package cần thiết và chỉ được inject vào step cài dependency. Đường registry phải được cấu hình cố định; không lấy registry URL từ input không tin cậy.

`trap` hỗ trợ cleanup khi shell kết thúc bình thường hoặc theo các đường thoát mà shell xử lý được. Nó không bảo đảm chạy khi host mất điện hoặc process bị kill cưỡng bức; runner ephemeral và cleanup ở mức host vẫn cần thiết.

## 5. Hạn chế cache của package manager

Package manager thường tách cache package đã tải khỏi file cấu hình xác thực, nhưng cách lưu thay đổi theo công cụ, phiên bản và plugin. Cần xác minh cấu trúc thư mục thực tế.

| Công cụ | Path cache có thể cân nhắc | Path/config không đưa vào cache |
|---|---|---|
| npm | `~/.npm/_cacache` hoặc cache root đã cấu hình | `.npmrc`, home toàn bộ, token env hoặc file auth tạm |
| pnpm | Store path đã xác định | `.npmrc`, `.config`, credential helper và workspace toàn bộ |
| Yarn | Cache package theo phiên bản Yarn | `.yarnrc.yml` nếu có token, `.npmrc`, auth file |
| pip | Cache download/wheel đã xác minh | `pip.conf` chứa credential, `.netrc`, home toàn bộ |
| Poetry | Cache package đã xác định | `auth.toml`, config chứa token hoặc credential keyring |
| Maven | Repository cache đã xác minh | `settings.xml` chứa server password/token, `~/.m2` toàn bộ nếu có config |
| Gradle | Dependency/cache directory đã xác định | `gradle.properties` chứa credential, init script nhạy cảm, home toàn bộ |
| NuGet | Package cache đã xác minh | NuGet config có package source credential và credential provider state |
| Cargo | Registry/git download cache đã xác minh | Credential file/token và config có thông tin xác thực |

Các path ví dụ có thể khác giữa OS, phiên bản và cấu hình. Xác định bằng lệnh config của công cụ trong runner image và kiểm tra archive trước khi bật cache.

### Tách config và credential khỏi package store

Khi package manager hỗ trợ tùy chọn như `--config`, `--userconfig`, `PIP_CONFIG_FILE`, Maven `-s/--settings` hoặc cơ chế cấu hình credential provider của NuGet, dùng giao diện chính thức để trỏ tới file tạm riêng. Không giả định một biến môi trường tồn tại hoặc có semantics giống nhau ở mọi phiên bản; xác minh tài liệu công cụ đang dùng.

Nếu credential provider ghi token vào home directory hoặc keyring, cấu hình home/cache riêng cho job và loại bỏ path đó khỏi cache. Một package cache an toàn không có nghĩa toàn bộ thư mục cha an toàn.

## 6. Bảo vệ cloud, registry và Git authentication files

Nhiều CLI tạo file cấu hình mặc định trong home. Nếu cache toàn bộ home hoặc `$HOME/.config`, những file này có thể được lưu mà không có dấu hiệu rõ ràng.

### Cloud CLI

- Ưu tiên OIDC/workload identity và session ngắn hạn thay cho access key dài hạn.
- Đặt config/cache directory riêng cho job nếu CLI có thể lưu token refresh hoặc account state.
- Không cache `.aws`, `.config/gcloud`, `.azure`, profile hoặc token cache.
- Không đưa credential helper hoặc metadata response vào artifact/cache.
- Thu hồi session nếu runner bị nghi ngờ đã lưu credential ngoài phạm vi.

### Docker/container registry

- Dùng `DOCKER_CONFIG` trỏ tới thư mục tạm riêng nếu cần đăng nhập.
- Chỉ cache layer/build cache được chọn; không cache `config.json` hoặc credential helper state.
- Tách pull-only credential khỏi push credential.
- Không copy `.docker/config.json` vào Docker build context hoặc image layer.
- Cleanup config directory sau khi pull/push xong.

Ví dụ:

```bash
set -euo pipefail
set +x
umask 077

docker_auth_dir="$(mktemp -d "${RUNNER_TEMP:?}/docker-auth.XXXXXX")"
cleanup() {
  local rc=$?
  trap - EXIT
  docker logout registry.example.internal >/dev/null 2>&1 || true
  rm -rf -- "$docker_auth_dir" || {
    printf '%s\n' 'Could not remove temporary Docker config' >&2
    if (( rc == 0 )); then rc=1; fi
  }
  exit "$rc"
}
trap cleanup EXIT
export DOCKER_CONFIG="$docker_auth_dir"

printf '%s' "$REGISTRY_PASSWORD" | docker login registry.example.internal \
  --username "$REGISTRY_USER" --password-stdin
unset REGISTRY_PASSWORD

docker pull registry.example.internal/base/build@sha256:<IMAGE_DIGEST>
```

Ví dụ minh họa; cần dùng token ngắn hạn, registry chính xác và digest đã xác minh. `docker logout` và cleanup là best effort; không thay thế hủy runner nếu host bị xâm nhập. Đừng lưu `DOCKER_CONFIG` trong cache path.

### Git credential

Không dùng credential store dạng plaintext trong workspace hoặc home trên runner dùng chung. Dùng credential helper được nền tảng quản lý, token ngắn hạn hoặc checkout action với quyền read-only. Nếu phải tạo askpass file, đặt trong runner temp, quyền hạn chế và cleanup ngay sau khi checkout. Không cache `.git-credentials`, askpass script hoặc file cấu hình có token.

## 7. Bảo vệ SSH, TLS và signing material

Private key và certificate có thể được tạo hoặc giải mã trong lúc job chạy. Các file này không được nằm trong cache path, artifact path hoặc Docker context.

- SSH private key: tạo file trong thư mục tạm riêng, mode `0600`, không lưu `.ssh` toàn bộ.
- `known_hosts`: không phải private key nhưng có thể chứa thông tin mạng nội bộ; quản lý như cấu hình nhạy cảm và không cache chung nếu không cần.
- TLS private key/P12: đặt ngoài workspace/cache, giới hạn quyền đọc và xóa sau khi sử dụng.
- GPG home/keyring: tạo `GNUPGHOME` riêng; không cache keyring, agent socket hoặc private key.
- KMS/HSM: ưu tiên ký từ xa để private key không xuất hiện trên runner.
- SSH agent socket: socket path và process state không được đóng gói vào archive/cache.

Không dùng `rm` hoặc `shred` như cam kết xóa vật lý hoàn toàn trên SSD, snapshot hoặc filesystem copy-on-write. Giảm bản sao, dùng credential ngắn hạn, storage tạm được mã hóa và runner ephemeral. Nếu nghi ngờ private key đã vào cache, rotate/revoke key; xóa cache thôi không đủ.

## 8. Terraform và dữ liệu trạng thái hạ tầng

Terraform và công cụ IaC có nhiều thư mục/file dễ bị nhầm là cache:

- `.terraform/` có provider/plugin đã tải, nhưng cũng có metadata backend/module và dữ liệu theo môi trường.
- `.terraform.lock.hcl` là lockfile dependency, thường cần commit để khóa provider selection/checksum.
- `terraform.tfstate`, backup state và plan file có thể chứa secret hoặc giá trị nhạy cảm.
- Backend config và CLI config có thể chứa endpoint, credential hoặc thông tin truy cập.
- Plugin cache có thể tách riêng nếu được cấu hình rõ và chỉ chứa binary provider đã xác minh.

Không cache toàn bộ `.terraform/` hoặc workspace IaC theo mặc định. Không đưa state, state backup, plan file, credential hoặc backend config vào cache/artifact công khai. Nếu muốn cache provider plugin, dùng thư mục plugin cache riêng và khóa theo OS/arch/provider version; xác minh checksum theo lockfile và nguồn registry. State phải được lưu ở backend có access control, encryption, locking và audit phù hợp, không phải CI cache.

## 9. Tệp tạm, log và diagnostic data

Tệp tạm có thể chứa nội dung nhạy cảm dù chỉ tồn tại vài giây. Ví dụ script giải mã secret thành PEM, CLI ghi refresh token, test tạo database dump hoặc công cụ tạo crash dump.

Các nguyên tắc:

- Dùng runner temp riêng cho từng job/step và quyền truy cập tối thiểu.
- Không cache `/tmp`, `%TEMP%`, `RUNNER_TEMP` hoặc thư mục diagnostics tổng quát.
- Đặt file credential ở thư mục con chuyên dụng, tên ngẫu nhiên và cleanup có kiểm tra.
- Không ghi secret vào command line, shell trace, debug log hoặc test snapshot.
- Tắt `set -x`/verbose mode khi xử lý secret; không in `env`, `set`, `printenv` hoặc file auth.
- Kiểm soát crash dump, core dump, swap và diagnostic bundle theo policy.
- Không upload log/debug bundle toàn bộ nếu chưa kiểm tra nội dung.
- Tránh để process nền tiếp tục giữ file hoặc socket sau khi step kết thúc.

### Cleanup không phải là kiểm soát duy nhất

Cleanup giúp giảm thời gian tồn tại, nhưng cache action có thể upload ở post-job phase, script có thể copy file sang thư mục khác và process khác có thể đọc trước khi xóa. Vì vậy, thiết kế path allowlist để file secret không thể nằm trong cache ngay từ đầu. Cleanup xử lý bản sao tạm và giảm nguy cơ tồn dư; nó không thay thế path isolation.

## 10. Cấu hình cache an toàn trong GitHub Actions

Khai báo path cụ thể. Tránh cache `.` hoặc `~` hoặc toàn bộ workspace/home. Pin action cache vào commit SHA đầy đủ đã xác minh.

Ví dụ cache npm download store:

```yaml
steps:
  - uses: actions/checkout@<FULL_COMMIT_SHA>

  - name: Restore npm package cache
    uses: actions/cache/restore@<FULL_COMMIT_SHA>
    with:
      path: ~/.npm/_cacache
      key: npm-v2-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('package-lock.json') }}

  - name: Install dependencies
    env:
      NPM_READ_TOKEN: ${{ secrets.NPM_READ_TOKEN }}
    run: ./ci/install-with-temporary-npm-auth.sh

  - name: Save npm package cache
    if: success()
    uses: actions/cache/save@<FULL_COMMIT_SHA>
    with:
      path: ~/.npm/_cacache
      key: npm-v2-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('package-lock.json') }}
```

Ví dụ dùng path cache cụ thể và tách restore/save. Script cài đặt phải tạo `.npmrc` tạm ngoài `~/.npm/_cacache`, xóa file auth trước khi job kết thúc và không bật shell tracing. Thay mọi placeholder SHA bằng commit đã review. Xác minh path package cache thực tế của phiên bản npm trong runner image; nếu package manager lưu metadata nhạy cảm tại đó, đổi cấu hình hoặc không cache path này.

### Những cấu hình cần tránh

```yaml
# Không dùng: phạm vi quá rộng, dễ chứa credential và file tạm.
- uses: actions/cache@<FULL_COMMIT_SHA>
  with:
    path: .
    key: workspace-${{ github.sha }}

# Không dùng: toàn bộ home có thể chứa cloud, Git, Docker và package credentials.
- uses: actions/cache@<FULL_COMMIT_SHA>
  with:
    path: ~
    key: home-${{ runner.os }}
```

Các ví dụ trên chỉ minh họa cấu hình nguy hiểm. Không dựa vào `.gitignore` hoặc secret masking để làm an toàn cho path rộng; cache action lưu file theo path được khai báo, kể cả file ẩn nếu pattern bao gồm chúng.

## 11. Cấu hình cache an toàn trong GitLab CI

GitLab CI thường khai báo cache path tương đối với project directory. Chọn thư mục con cụ thể, không dùng `cache:untracked` hoặc pattern toàn workspace nếu repository có thể tạo credential file.

Ví dụ:

```yaml
variables:
  npm_config_cache: "$CI_PROJECT_DIR/.cache/npm"

install_and_test:
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-v2-$CI_RUNNER_EXECUTABLE_ARCH"
    paths:
      - .cache/npm/
    policy: pull-push
  script:
    - ./ci/install-with-temporary-auth.sh
    - npm test
```

Script `install-with-temporary-auth.sh` phải đặt file `.npmrc` ngoài `.cache/npm`, giới hạn quyền và cleanup. Nếu `.cache/npm` có thể chứa URL hoặc credential do registry/client ghi vào, không dùng cache trước khi kiểm tra. Với job không tin cậy, tách key/scope và policy; không cho job đó ghi cache mà job phát hành tin cậy sẽ khôi phục. Cấu hình `policy: pull` cho reader-only job và `policy: push` cho writer được phép khi phù hợp với thiết kế.

Không bật `cache:untracked: true` trên repository có file tạm hoặc credential được tạo trong workspace. Kiểm tra semantics của GitLab version, runner executor và cache backend; path/pattern có thể được đóng gói theo hành vi khác nhau giữa phiên bản.

## 12. Jenkins và runner tự quản lý

Jenkins thường dùng workspace, stash/archive và plugin cache. Workspace hoặc home trên agent dài hạn có thể tồn tại giữa các build. Không xem `cleanWs()` hay xóa workspace là đủ nếu cache plugin hoặc thư mục home vẫn giữ credential.

Khuyến nghị:

- Dùng agent ephemeral hoặc agent riêng theo trust domain.
- Chỉ cache thư mục package/compiler cụ thể; không cache `$JENKINS_HOME`, `$HOME` hoặc toàn workspace.
- Dùng Credentials Binding hoặc secret store tích hợp; hạn chế thời gian credential được inject.
- Không stash/archive `.env`, credential file, keyring, state hoặc diagnostics chưa kiểm tra.
- Cleanup workspace và temporary directory trong `post { always { ... } }` hoặc cơ chế tương đương, nhưng vẫn giữ allowlist path.
- Không dùng shared volume cache giữa job PR và job release nếu quyền writer/reader không được cô lập.
- Theo dõi plugin cache, shared library và agent image như một phần của supply chain.

Ví dụ Jenkins declarative pipeline chỉ lưu thư mục cache package được xác định:

```groovy
pipeline {
  agent { label 'ephemeral-linux' }
  stages {
    stage('Install and test') {
      steps {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          set +x
          export npm_config_cache="$WORKSPACE/.cache/npm"
          ./ci/install-with-temporary-auth.sh
          npm test
        '''
      }
    }
  }
  post {
    always {
      cleanWs(deleteDirs: true, notFailBuild: true)
    }
  }
}
```

Đây là ví dụ minh họa; `cleanWs` cần plugin/cấu hình phù hợp và workspace cleanup không tự quản lý remote cache. Nếu cache plugin được dùng, khai báo path cụ thể và xác định writer/reader. Script cài đặt phải tự cleanup file auth trong thư mục tạm riêng; không tạo hoặc xóa một `.npmrc` ở workspace vì file đó có thể là cấu hình được quản lý bởi source control.

## 13. Container build và cache mount

Docker build context và layer cache có thể lưu file credential nếu Dockerfile copy chúng vào image. Xóa file ở layer sau không xóa nội dung trong layer trước.

Không làm như sau:

```dockerfile
COPY .npmrc /root/.npmrc
RUN npm ci
RUN rm -f /root/.npmrc
```

Sử dụng secret mount của BuildKit để đưa file xác thực vào đúng build step:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
```

Build command:

```bash
docker build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  -t payments-api:build .
```

Secret mount không được đưa vào image layer theo cơ chế BuildKit, nhưng script cài dependency vẫn có thể đọc hoặc sao chép secret vào output/log. Chỉ dùng credential với source/dependency đáng tin và token scope hẹp. Không đặt file auth trong build context; `.dockerignore` là lớp bổ sung, không thay thế secret mount.

### Cache mount và dữ liệu nhạy cảm

BuildKit cache mount như `/root/.npm` hoặc `/root/.cache` có thể tồn tại giữa các lần build theo builder cache. Chỉ mount thư mục package download đã xác minh. Không mount toàn bộ home hoặc thư mục chứa config/auth. Tách cache namespace theo trust domain và builder; job không tin cậy không được ghi cache mà build release dùng.

## 14. Secret scanning trước khi upload cache

Secret scanning có thể phát hiện một số token/private key bị đưa vào path cache, nhưng không thể chứng minh cache sạch. Scanner có thể không nhận diện secret tùy biến, file binary, archive lồng nhau hoặc token bị encode.

Một quy trình kiểm tra trước upload nên:

1. Liệt kê chính xác file và thư mục sẽ được cache.
2. Kiểm tra file ẩn, symlink, file lớn và path ngoài root.
3. Quét secret bằng rule phù hợp với tổ chức.
4. Kiểm tra file cấu hình xác thực và credential path theo danh mục.
5. Kiểm tra archive/cache manifest sau khi đóng gói nếu nền tảng cho phép.
6. Chặn upload khi phát hiện secret hoặc file ngoài allowlist.
7. Ghi metadata scan không chứa giá trị bí mật.

### Không dựa vào masking log

CI có thể mask một số giá trị secret trong log, nhưng masking không ngăn file được upload vào cache. Nó cũng có thể bỏ sót giá trị đã encode, cắt nhỏ, biến đổi hoặc ghi dưới tên khác. Cache là dữ liệu nhị phân/đóng gói, nên cần scan nội dung và path độc lập.

### Kiểm tra file trước khi cache

Ví dụ shell để kiểm tra path allowlist và phát hiện một số loại file nhạy cảm:

```bash
set -euo pipefail

cache_root="$WORKSPACE/.cache/npm"
test -d "$cache_root"

if find "$cache_root" -type l -print -quit | grep -q .; then
  printf '%s\n' 'Symlink found in cache path; refusing upload' >&2
  exit 1
fi

if find "$cache_root" -type f \( \
  -name '*.pem' -o -name '*.key' -o -name '*.p12' -o \
  -name '.npmrc' -o -name '.env' -o -name 'credentials' \
\) -print -quit | grep -q .; then
  printf '%s\n' 'Sensitive filename found in cache path; refusing upload' >&2
  exit 1
fi
```

Đây chỉ là kiểm tra mẫu theo tên/path, không phải secret scanner đầy đủ. Cần thay `cache_root` bằng path thực tế, xác minh symlink policy, bổ sung scan nội dung và kiểm tra allowlist. Nếu scanner trả kết quả nghi ngờ, fail closed và điều tra; không in nội dung file ra log.

## 15. Symlink, path traversal và archive safety

Cache archive có thể chứa symlink, hardlink hoặc đường dẫn bất thường. Một file trong cache có thể trỏ tới path ngoài thư mục dự kiến; một job restore có thể ghi đè file nếu công cụ giải nén không kiểm soát path. Điều này đặc biệt nguy hiểm khi cache được chia sẻ giữa các trust domain.

Kiểm soát:

- Không cache symlink trong thư mục có thể chứa credential hoặc trỏ ra ngoài root.
- Kiểm tra canonical path và xác nhận mọi file nằm trong cache root đã allowlist.
- Không cho job không tin cậy tạo archive tùy ý để job đặc quyền giải nén.
- Dùng cache/archive tool đã cập nhật và có bảo vệ path traversal.
- Không restore cache vào thư mục chứa executable/config được job đặc quyền tự động chạy nếu writer không cùng trust domain.
- Kiểm tra owner, mode và ACL sau restore.
- Không dùng wildcard path có thể mở rộng sang thư mục home hoặc parent directory ngoài dự kiến.

Cache cần được coi là input không tin cậy trừ khi writer, backend, scope và nội dung đã được xác minh. Một cache entry có key đúng vẫn có thể chứa file độc hại nếu writer có thể kiểm soát nội dung.

## 16. Quản lý cache key và metadata không chứa bí mật

Không đưa secret hoặc token vào cache key, cache name, restore prefix, label hay metadata. Hash trực tiếp secret có entropy thấp vẫn có thể cho phép suy đoán offline; key cũng thường xuất hiện trong log và giao diện CI.

Cache key nên dựa trên dữ liệu không nhạy cảm và ảnh hưởng đến nội dung cache, ví dụ:

- Lockfile digest.
- OS/architecture/toolchain version.
- Cache schema version.
- Project identifier và trust namespace không chứa thông tin nhạy cảm.
- Build configuration digest đã được phép công khai trong metadata.

Không thêm registry password, URL có query token, credential ID bí mật hoặc nội dung `.env` vào key. Nếu cần phân tách theo tenant, dùng identifier không nhạy cảm hoặc namespace do backend quản lý.

## 17. Cô lập cache backend và quyền truy cập

Ngay cả khi path sạch, cache backend vẫn cần access control. Một job không tin cậy có thể ghi dữ liệu giả vào namespace được job khác đọc; một người dùng có quyền đọc cache có thể tải file credential nếu cache từng bị nhiễm.

Các kiểm soát:

- Tách cache namespace theo repository/project và trust domain.
- Chỉ job/identity được phê duyệt mới có quyền ghi cache trusted.
- Job PR/fork không được ghi cache mà release/publish/deploy restore.
- Giới hạn quyền tải cache và quản trị cache backend.
- Bật encryption at rest/in transit theo khả năng nền tảng, nhưng không coi mã hóa là thay thế access control.
- Dùng TTL/retention phù hợp và purge khi phát hiện secret hoặc poisoning.
- Ghi audit writer, reader, key, scope, thời điểm và policy decision.
- Không chia sẻ cache qua tenant hoặc tổ chức nếu chưa có ranh giới xác thực rõ ràng.

Mã hóa cache có thể bảo vệ dữ liệu khi lưu trữ hoặc truyền tải, nhưng job được phép restore thường vẫn nhận được dữ liệu rõ. Nếu một secret đã được đưa vào cache, mọi principal có quyền đọc entry có thể trở thành người có khả năng đọc secret đó.

## 18. Kiểm soát runner và workspace sau mỗi job

Runner tái sử dụng có thể giữ lại file auth, token cache, shell history, process, socket hoặc dữ liệu từ job trước. Cleanup workspace không nhất thiết xóa home, temp directory, Docker layer cache hay remote cache.

- Ưu tiên runner ephemeral cho job xử lý secret hoặc source không tin cậy.
- Dùng OS account và home riêng theo trust domain.
- Xóa credential/config/temp path trong `finally`/`trap` và cleanup hook của runner.
- Dừng process nền và agent socket; không để process dùng credential sau khi step kết thúc.
- Không mount credential directory vào container không tin cậy.
- Xóa hoặc tái tạo local cache nếu job trước không cùng trust domain.
- Hủy VM/volume theo policy khi job có thể đã làm lộ credential.
- Kiểm tra snapshot, backup, swap và disk persistence nếu runner tự quản lý.

Trên Windows runner, dùng thư mục temp riêng và ACL hạn chế; `Remove-Item` chỉ là cleanup logic, không chứng minh dữ liệu không thể khôi phục. Trên Linux, `umask 077` và permission file chặt giúp hạn chế truy cập lúc sử dụng nhưng không ngăn một process cùng user đọc file.

## 19. Xử lý khi phát hiện secret trong cache

Nếu phát hiện credential trong cache, cần coi đó là sự cố rò rỉ tiềm tàng. Xóa entry không thu hồi các bản sao đã restore hoặc download.

1. **Chặn nguồn ghi:** tạm dừng job/workflow có thể tiếp tục lưu file nhạy cảm.
2. **Xác định phạm vi:** cache key, scope, branch/project, backend, thời gian lưu và các job đã restore.
3. **Cô lập entry:** thu hồi quyền truy cập và purge cache liên quan theo API/quy trình nền tảng.
4. **Thu hồi credential:** rotate/revoke token, private key, certificate hoặc session bị lộ; ưu tiên credential có quyền ghi/publish/deploy.
5. **Điều tra bản sao:** kiểm tra artifact, log, runner local cache, snapshot và workspace liên quan.
6. **Đánh giá hành vi:** rà soát access log, registry/cloud API và hoạt động sau thời điểm credential có thể bị lộ.
7. **Tạo lại runner sạch:** hủy runner/volume có thể còn dữ liệu và tái tạo từ image đã xác minh.
8. **Sửa policy:** chuyển sang allowlist path, thu hẹp secret scope, cập nhật scanner và test.
9. **Ghi audit:** lưu thời điểm, phạm vi, owner, credential đã rotate và quyết định mở lại pipeline.

Không chỉ đổi cache key để tránh đọc entry cũ. Key mới không xóa bản sao cũ hoặc thu hồi credential đã lộ. Cần purge entry, xử lý credential và xác định reader có thể đã tải dữ liệu.

## 20. Kiểm thử trước khi bật cache hoặc thay đổi path

Kiểm thử cần bao gồm cả trường hợp có secret và đường thoát bất thường. Dùng credential giả lập, không dùng production key để kiểm tra.

| Tình huống | Kết quả mong đợi |
|---|---|
| Cache path chỉ gồm package store được duyệt | Upload thành công |
| Secret file được tạo ngoài cache root | Không xuất hiện trong cache archive |
| `.npmrc`/`.pypirc` được tạo trong home | Path không nằm trong cache; scanner vẫn phát hiện nếu vô tình thêm |
| File `.env` hoặc private key nằm trong cache root | Upload bị chặn và không in nội dung secret |
| Hidden file hoặc file con mới được thêm | Allowlist không tự mở rộng; kiểm tra phát hiện thay đổi |
| Symlink trỏ ra ngoài cache root | Upload bị chặn hoặc symlink được xử lý theo policy an toàn |
| Cleanup step thất bại | Job/runner được đánh dấu cần xử lý; không tái sử dụng tùy tiện |
| Cache action save ở post-job | Chỉ path allowlist được upload; credential đã nằm ngoài path |
| Job PR ghi cache | Chỉ được ghi namespace không tin cậy theo policy |
| Job release restore cache | Không đọc entry do job PR/fork ghi |
| Cache archive bị sửa | Integrity/policy check phát hiện hoặc dữ liệu bị từ chối |
| Cache backend không truy cập được | Build tiếp tục không cache nếu policy cho phép; không nới path |
| Runner tái sử dụng | Không có credential/workspace của job trước |
| Secret xuất hiện trong log/metadata | Log bị chặn hoặc redact; incident được mở để rotate |

### Test archive thực tế

Nếu nền tảng cho phép tải cache archive trong môi trường test, kiểm tra danh sách file và nội dung bằng secret scanner trong sandbox. Không đưa archive nghi ngờ lên máy cá nhân hoặc log công khai. Nếu backend không cho xem archive, dùng test marker giả lập và xác minh thông qua job reader được kiểm soát, đồng thời dựa trên path allowlist và audit log.

## 21. Audit và chỉ số

Để chứng minh cache không chứa dữ liệu nhạy cảm, lưu metadata của chính sách và kết quả kiểm tra:

- Repository/project, workflow run ID, job ID và trust domain.
- Cache key/schema version, path allowlist version và cache backend scope.
- Writer/reader identity, thời điểm save/restore và kết quả.
- Danh sách path hoặc manifest đã quét ở dạng phù hợp với chính sách dữ liệu.
- Kết quả secret scan, file policy và symlink/path validation.
- Cleanup result, runner identity và trạng thái tái sử dụng/hủy.
- Sự kiện purge, credential rotation và incident reference.

Không ghi secret value, nội dung file auth hoặc URL chứa token. Có thể ghi loại file bị chặn và rule ID mà không đưa giá trị nhạy cảm vào audit.

Chỉ số hữu ích:

- Tỷ lệ cache path nằm trong allowlist được phê duyệt.
- Tỷ lệ job cache có secret scan/path validation.
- Số lần phát hiện file auth, secret hoặc symlink trong cache candidate.
- Số cache namespace có writer và reader thuộc cùng trust domain.
- Số runner dùng chung giữa job không tin cậy và job có secret.
- Thời gian từ phát hiện secret tới purge cache và rotate credential.
- Tỷ lệ cache entry có owner, retention và schema version.
- Số lần cache bị vô hiệu hóa do path/config thay đổi.

Không đặt mục tiêu bằng không cho cảnh báo bằng cách tắt scanner hoặc nới pattern. Một cache hit rate cao không có ý nghĩa nếu nó đạt được bằng cách cache toàn bộ home hoặc workspace.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cache toàn bộ workspace (`.`) | Có thể lưu `.env`, key, config và log | Cache thư mục trung gian cụ thể |
| Cache toàn bộ home (`~`) | Có thể lưu cloud/Git/Docker/package credentials | Dùng path cache riêng và tách config |
| Chỉ dựa vào `.gitignore` | File bị ignore vẫn có thể nằm trong cache path | Allowlist path và scan độc lập |
| Chỉ dựa vào secret masking | File/archive không được bảo vệ | Scan path và nội dung trước upload |
| Để `.npmrc` cạnh package cache | Token có thể đi vào archive | Config tạm ngoài cache root |
| Cache toàn bộ `.terraform/` | Có thể chứa backend metadata hoặc dữ liệu nhạy cảm | Cache provider plugin riêng; không cache state/plan |
| Cleanup sau khi upload | Cache đã chứa bản sao credential | Path isolation trước upload; purge và rotate khi lộ |
| Cache Docker config | Token registry có thể được khôi phục | `DOCKER_CONFIG` tạm ngoài cache path |
| Cache `/tmp` hoặc `RUNNER_TEMP` | File tạm và diagnostics bị lưu | Không cache temp root; cleanup theo job |
| Dùng chung cache PR và release | Reader tin cậy có thể nhận file do PR ghi | Trust namespace và quyền writer/reader tách biệt |
| Chỉ xóa file nhưng giữ cache entry | Bản sao trên backend vẫn còn | Purge entry và rotate credential |
| Tin rằng encryption at rest đủ | Reader được phép vẫn giải mã được cache | Access control, scope và secret exclusion |

## 23. Checklist ngăn dữ liệu nhạy cảm đi vào cache

- [ ] Cache path là allowlist hẹp, có owner và mục đích rõ ràng.
- [ ] Không cache toàn workspace, home, temp root, runner root hoặc diagnostics tổng quát.
- [ ] Package cache đã được kiểm tra để xác nhận không lưu auth/config/token.
- [ ] `.npmrc`, `.pypirc`, `pip.conf`, Maven settings, Docker config và cloud profile nằm ngoài cache.
- [ ] SSH/TLS/GPG private key, kubeconfig, `.env`, state và plan nhạy cảm không nằm trong path.
- [ ] Secret được inject ở đúng step và dùng file tạm có permission/ACL hạn chế.
- [ ] Temporary/auth directory được cleanup; runner ephemeral khi xử lý dữ liệu nhạy cảm.
- [ ] Hidden files, symlink, path traversal và wildcard được kiểm tra.
- [ ] Secret scanning và file policy chạy trước upload; phát hiện thì fail closed.
- [ ] Cache key/metadata không chứa secret hoặc token, kể cả dạng hash dễ suy đoán.
- [ ] Cache backend tách repository/trust domain và giới hạn writer/reader.
- [ ] Job không tin cậy không ghi cache mà job phát hành tin cậy sẽ restore.
- [ ] Cache không được dùng thay artifact, provenance, scan result hoặc approval.
- [ ] Có test cho upload, restore, post-job save, cleanup failure và runner reuse.
- [ ] Có quy trình purge cache, rotate credential, điều tra reader và hủy runner khi xảy ra sự cố.

## 24. Câu hỏi tự đánh giá

1. Cache path hiện tại có bao gồm workspace, home hoặc thư mục tạm không?
2. Package manager đang lưu credential ở đâu và path đó có nằm trong cache root không?
3. Công cụ cloud, Docker, Git hoặc Kubernetes có ghi token/config vào home không?
4. Secret file được tạo ở vị trí nào và có thể bị wildcard cache path thu thập không?
5. Nếu cleanup thất bại hoặc cache save chạy ở post-job, secret có còn nằm trong path được upload không?
6. Có thể chứng minh cache archive chỉ chứa các path đã phê duyệt không?
7. Job nào có quyền ghi cache và job nào có quyền đọc entry đó?
8. Secret scanner có kiểm tra hidden file, binary, archive và file cấu hình tùy biến không?
9. Nếu phát hiện token trong cache, có thể xác định reader và rotate/revoke credential không?
10. Runner có được tái sử dụng sau job có secret, và dữ liệu local/cache được xử lý thế nào?

Ngăn bí mật, cấu hình xác thực và tệp tạm đi vào cache cần bắt đầu bằng việc thu hẹp chính xác dữ liệu được phép lưu. Khi credential được đặt ngoài cache path, cache backend phân tách writer/reader theo trust domain, scanner kiểm tra trước upload và runner có vòng đời phù hợp, cache sẽ tiếp tục tăng tốc build mà không trở thành nơi lưu trữ credential ngoài kiểm soát.
