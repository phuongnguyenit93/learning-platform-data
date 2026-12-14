# Cấp và xóa tệp bí mật tạm trong môi trường thực thi

Trong module `DEVSECOPS_PIPELINE_SECURITY`, một số công cụ CI/CD cần nhận bí mật dưới dạng tệp: khóa SSH, chứng thư TLS, kubeconfig, cấu hình registry, file ký, credential của package manager hoặc tệp cấu hình cloud. Tệp bí mật giúp công cụ đọc credential theo định dạng mà nó yêu cầu, nhưng cũng tạo thêm một bản sao của bí mật trên hệ thống file. Nếu tệp được ghi vào workspace, cache, artifact hoặc thư mục dùng chung, bí mật có thể tồn tại lâu hơn job và vượt qua ranh giới tin cậy của pipeline.

Tệp bí mật tạm phải được tạo trong vùng riêng của job, có tên khó đoán, quyền truy cập hạn chế, thời gian tồn tại ngắn và quy trình dọn dẹp rõ ràng. Job chỉ nhận bí mật tại bước thực sự cần sử dụng. Khi hoàn tất hoặc thất bại, pipeline xóa tệp và thư mục chứa nó; runner tạm thời tiếp tục được hủy sau job để giảm nguy cơ dữ liệu còn sót lại.

Nguyên tắc cốt lõi là **giảm số bản sao, giảm thời gian tồn tại và giới hạn nơi bí mật có thể được đọc**. Xóa tệp là một lớp kiểm soát cần thiết, nhưng không thay thế runner cô lập, credential ngắn hạn, quyền tối thiểu và khả năng thu hồi.

## 1. Khi nào cần tệp bí mật tạm?

Không phải mọi bí mật đều cần được ghi ra đĩa. Trước tiên, xác định giao diện của công cụ và chọn cách truyền credential ít tạo bản sao nhất.

| Loại bí mật hoặc công cụ | Cách ưu tiên | Khi nào cần tệp |
|---|---|---|
| Cloud credential | OIDC/workload identity với session ngắn hạn | SDK hoặc công cụ bắt buộc đọc credential/config file |
| Khóa SSH | SSH agent hoặc cơ chế ký từ xa | Công cụ chỉ hỗ trợ `-i path/to/key` |
| Chứng thư TLS và private key | Secret store, certificate manager hoặc workload identity | Client yêu cầu cặp file certificate/key |
| Kubernetes credential | OIDC exec plugin hoặc identity integration | Công cụ yêu cầu kubeconfig tạm |
| Registry/package token | Token ngắn hạn qua stdin hoặc biến môi trường ở đúng step | Package manager bắt buộc đọc file cấu hình như `.npmrc` hoặc `pip.conf` |
| Khóa ký artifact | KMS/HSM hoặc dịch vụ ký từ xa | Công cụ ký cục bộ bắt buộc đọc key/certificate file |
| GPG keyring | Signing service hoặc agent | Công cụ yêu cầu GPG home riêng trong job |

Tránh tạo tệp chỉ để chuyển một giá trị mà công cụ có thể nhận an toàn qua stdin, socket, agent hoặc biến môi trường. Tuy nhiên, biến môi trường cũng có rủi ro: process con có thể kế thừa, runner có thể thu thập diagnostics và mã cùng job có thể đọc môi trường. Chỉ inject secret vào step cần dùng và bỏ biến sau khi tạo tệp nếu không còn cần thiết.

### Không nhầm tệp tạm với credential tạm

Một tệp có tên ngẫu nhiên và bị xóa cuối job vẫn có thể chứa access key dài hạn. Tệp tạm chỉ giới hạn thời gian lưu trên file system; nó không tự rút ngắn thời hạn credential. Ưu tiên token ngắn hạn, giới hạn resource và khả năng thu hồi. Với OIDC, cấp role theo đúng repository/ref/workflow/environment và để provider tạo session có thời hạn ngắn.

## 2. Chọn vị trí lưu tệp

Không ghi bí mật vào repository workspace, thư mục source, thư mục build output hoặc thư mục có thể được đóng gói thành artifact. Workspace thường là đầu vào của bước upload, cache, Docker build hoặc chẩn đoán; một file credential vô tình nằm trong đó có thể bị phát hành.

Ưu tiên thư mục tạm riêng của runner, ví dụ `RUNNER_TEMP` trong GitHub Actions hoặc biến tương đương của nền tảng CI. Nếu nền tảng không cung cấp thư mục riêng, tạo thư mục ngẫu nhiên trong vùng tạm của hệ điều hành sau khi xác minh quyền và chính sách lưu trữ.

Các tiêu chí lựa chọn:

- Thư mục nằm ngoài workspace và ngoài thư mục được upload/cache.
- Quyền truy cập chỉ dành cho tài khoản chạy job và các tiến trình thực sự cần đọc.
- Tên thư mục/file được tạo bằng API an toàn, không dựa trên tên branch, pull request hoặc input tùy ý.
- Không dùng thư mục dùng chung giữa job, repository hoặc mức độ tin cậy khác nhau.
- Đĩa tạm được mã hóa hoặc runner dùng storage tạm có vòng đời rõ ràng khi xử lý bí mật nhạy cảm.
- Đường dẫn không chứa bí mật, token hoặc thông tin cá nhân; tên file nên trung tính.

`/tmp`, `%TEMP%` hoặc `RUNNER_TEMP` không mặc nhiên là vùng nhớ an toàn. Trên runner tự quản lý, các thư mục này có thể nằm trên đĩa bền vững và còn lại sau khi job kết thúc. Cần hiểu cấu hình host, container, volume mount, snapshot, backup và cách nền tảng tái sử dụng runner.

## 3. Tạo thư mục và tệp với quyền tối thiểu trên Linux

Trên Linux, đặt `umask 077` trước khi tạo tài nguyên để file mới chỉ cho chủ sở hữu quyền đọc/ghi và thư mục mới chỉ cho chủ sở hữu quyền truy cập. Dùng `mktemp` để tạo tên ngẫu nhiên theo thao tác nguyên tử, tránh tự ghép tên cố định như `/tmp/deploy-key.pem`.

Ví dụ tạo tệp khóa SSH tạm trong một step GitHub Actions:

```yaml
steps:
  - name: Deploy with a temporary SSH key
    env:
      DEPLOY_KEY: ${{ secrets.DEPLOY_KEY }}
    shell: bash
    run: |
      set -euo pipefail
      set +x
      umask 077

      secret_dir="$(mktemp -d "${RUNNER_TEMP:?}/ci-secret.XXXXXX")"
      cleanup() {
        local exit_code=$?
        trap - EXIT
        if [[ -n "${secret_dir:-}" && -d "$secret_dir" ]]; then
          if ! rm -rf -- "$secret_dir"; then
            printf '%s\n' 'Temporary credential cleanup failed' >&2
            if (( exit_code == 0 )); then exit_code=1; fi
          fi
        fi
        exit "$exit_code"
      }
      trap cleanup EXIT
      trap 'exit 130' INT
      trap 'exit 143' TERM

      key_file="$secret_dir/deploy_key"
      printf '%s' "$DEPLOY_KEY" > "$key_file"
      chmod 600 "$key_file"
      unset DEPLOY_KEY

      ssh -o IdentitiesOnly=yes -i "$key_file" \
        -o StrictHostKeyChecking=yes deploy@example.internal true
```

Ví dụ minh họa vòng đời của tệp; cần thay host, user và cấu hình known-hosts bằng giá trị đã được quản lý an toàn. Không tắt `StrictHostKeyChecking` để làm cho pipeline chạy dễ hơn. Nếu khóa có passphrase, dùng cơ chế agent hoặc bước nhập passphrase phù hợp thay vì ghi passphrase vào lệnh.

Các điểm quan trọng:

- Secret được inject vào đúng step cần dùng, không đặt ở cấp workflow nếu các job khác không cần.
- `umask 077` được đặt trước khi tạo file và directory.
- `mktemp -d` tạo thư mục riêng, tên ngẫu nhiên và quyền mặc định hạn chế.
- `printf '%s'` ghi nguyên nội dung secret, không thêm newline ngoài ý muốn.
- `chmod 600` giới hạn file khóa ở quyền đọc/ghi của chủ sở hữu.
- `unset` loại biến khỏi môi trường shell trước khi gọi chương trình tiếp theo.
- `trap` gọi cleanup khi shell thoát bình thường hoặc do lỗi; signal handler yêu cầu shell thoát để `EXIT` trap chạy.

Nếu job bị kill cưỡng bức, máy mất điện hoặc tiến trình bị dừng bằng `SIGKILL`, trap có thể không chạy. Vì vậy, cleanup trong shell cần đi cùng runner tạm thời và quy trình hủy máy sau job.

### Kiểm tra trước khi ghi

`RUNNER_TEMP` cần tồn tại và thuộc vùng do runner quản lý. Không nhận đường dẫn thư mục tạm từ pull request hoặc input bên ngoài. Nếu phải dùng biến khác, kiểm tra thư mục gốc và quyền trước khi tạo tệp. Không dùng `mkdir -p` với một đường dẫn tùy ý rồi ghi secret vào đó.

Không tạo file bằng tên cố định rồi mới đổi permission, vì trong khoảng thời gian giữa hai thao tác, file có thể được tạo với quyền mặc định rộng hoặc bị lợi dụng qua symlink. Tạo thư mục riêng bằng `mktemp -d`, giữ quyền chặt ngay từ đầu rồi mới ghi secret.

## 4. Tạo tệp từ secret dạng văn bản hoặc binary

Secret dạng văn bản nhiều dòng như PEM/SSH key cần được ghi chính xác, không bị shell diễn giải hoặc thay đổi newline. Dùng biến môi trường và `printf '%s'`; không đặt secret trực tiếp trong nội dung lệnh hoặc command-line argument.

Với tệp PEM:

```bash
printf '%s' "$TLS_PRIVATE_KEY" > "$secret_dir/tls.key"
chmod 600 "$secret_dir/tls.key"
```

Với secret binary được lưu dưới dạng Base64 trong secret store:

```bash
printf '%s' "$CLIENT_CERT_B64" | base64 --decode > "$secret_dir/client.p12"
chmod 600 "$secret_dir/client.p12"
unset CLIENT_CERT_B64
```

Base64 chỉ là cách biểu diễn dữ liệu, không phải mã hóa hay bảo vệ bí mật. Việc bảo vệ vẫn phụ thuộc secret store, quyền truy cập job và nơi tệp được ghi. Cờ giải mã có thể khác nhau giữa GNU, BSD và công cụ trên Windows; dùng phiên bản đã xác minh trong runner image.

Không dùng `echo` để ghi bí mật vì hành vi với escape sequence và newline khác nhau giữa shell. Không đưa secret vào `cat`, `env`, `printenv`, `set`, `Write-Output` hoặc lệnh debug. Khi cần xác minh tệp, kiểm tra quyền, kích thước, định dạng hoặc fingerprint đã được phê duyệt; không in nội dung tệp.

### Xử lý encoding và newline

- Xác định công cụ đích mong đợi UTF-8, ASCII, PEM hay byte nhị phân.
- Tránh thêm BOM khi ghi file cấu hình mà công cụ không hỗ trợ BOM.
- Không tự trim whitespace hoặc newline nếu chúng là một phần của key/certificate.
- Nếu secret store lưu giá trị ở dạng Base64, giải mã đúng một lần và xác minh định dạng đầu ra.
- Không ghi binary secret qua biến môi trường nếu có thể vượt giới hạn hoặc làm thay đổi byte; dùng file/stream an toàn.

## 5. Giới hạn phạm vi của secret trong workflow

Một job có nhiều step thường chia sẻ workspace, process context và một phần môi trường. Nếu secret được khai báo ở cấp workflow hoặc job, mọi step trong phạm vi đó có thể có cơ hội đọc nó. Hãy thu hẹp scope đến step cần dùng.

```yaml
jobs:
  test:
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/test.sh

  deploy:
    needs: test
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Create temporary deploy credential
        env:
          DEPLOY_KEY: ${{ secrets.DEPLOY_KEY }}
        run: ./ci/deploy-with-temp-key.sh
```

Trong ví dụ, job test không nhận deploy key. Job deploy gắn environment production và chỉ step tạo credential nhận secret. Các action thực tế cần được pin vào commit SHA đầy đủ; environment cần protection rule và quyền cloud/SSH cần giới hạn theo tài nguyên.

Nếu script triển khai gọi nhiều công cụ con, không truyền secret đến mọi tiến trình khi không cần. Ưu tiên tạo file tạm bên trong script, dùng đường dẫn file cho đúng tiến trình và unset biến sau khi ghi. Không để secret trong shell profile, global environment của runner hoặc biến cấp máy.

### Tránh command-line argument chứa bí mật

Không gọi `tool --password "$SECRET"` nếu công cụ hỗ trợ file, stdin hoặc biến môi trường chuyên dụng. Argument có thể xuất hiện trong process list, crash dump, telemetry hoặc log chẩn đoán. Truyền đường dẫn tệp tạm là chấp nhận được nếu path không chứa bí mật; nội dung credential không nên nằm trong argv.

## 6. Quản lý nhiều loại credential file

Một thư mục riêng cho mỗi step giúp gom các file cần dọn dẹp vào một nơi. Không dùng chung một thư mục credential giữa các job hoặc môi trường.

| Tệp | Biến/cấu hình trỏ tới tệp | Lưu ý bảo mật |
|---|---|---|
| SSH private key | `IdentityFile` hoặc `ssh -i` | `chmod 600`, kiểm tra host key, chỉ cấp cho deploy step |
| TLS private key/certificate | Tham số `--key`/`--cert` của client | Tách quyền đọc key và cert nếu công cụ hỗ trợ; không upload vào artifact |
| kubeconfig | `KUBECONFIG` | Context/cluster phải cố định; token ngắn hạn và quyền namespace nhỏ |
| AWS shared credentials/config | `AWS_SHARED_CREDENTIALS_FILE`, `AWS_CONFIG_FILE` | Ưu tiên OIDC; không dùng profile mặc định toàn runner |
| Google application credentials | `GOOGLE_APPLICATION_CREDENTIALS` | Ưu tiên workload identity federation; nếu file bắt buộc, chỉ tồn tại trong step cần dùng |
| Azure service principal certificate | Đường dẫn certificate do công cụ yêu cầu | Ưu tiên federated credentials; giới hạn quyền certificate và xóa sau khi dùng |
| `.npmrc`/`.pypirc`/`pip.conf` | Config path riêng của package manager | Token chỉ đọc/publish đúng package scope; không cache file cấu hình |
| GPG home/keyring | `GNUPGHOME` | Tạo home riêng, quyền thư mục chặt và dọn cả keyring lẫn agent socket |
| Docker/registry config | `DOCKER_CONFIG` | Không dùng `$HOME/.docker/config.json` dùng chung; không đưa vào image layer |

Tên biến cụ thể tùy công cụ và phiên bản. Kiểm tra tài liệu chính thức để xác định công cụ có đọc biến đó hay không, có sao chép credential sang vị trí khác không và có cơ chế cleanup riêng không.

### Ví dụ với kubeconfig tạm

```bash
set -euo pipefail
set +x
umask 077

secret_dir="$(mktemp -d "${RUNNER_TEMP:?}/kubeconfig.XXXXXX")"
cleanup() {
  if [[ -n "${secret_dir:-}" && -d "$secret_dir" ]]; then
    rm -rf -- "$secret_dir"
  fi
}
trap cleanup EXIT

export KUBECONFIG="$secret_dir/config"
printf '%s' "$KUBECONFIG_CONTENT" > "$KUBECONFIG"
chmod 600 "$KUBECONFIG"
unset KUBECONFIG_CONTENT

kubectl --context production-payments get deployment payments-api
```

Kubeconfig có thể chứa bearer token, certificate hoặc thông tin exec plugin. Không dùng file này cho nhiều cluster hoặc job nếu không cần. Context trong ví dụ phải được xác minh; tên context tự nó không chứng minh cluster là production. RBAC phía Kubernetes vẫn cần giới hạn namespace và hành động.

### Ví dụ với package manager

Tạo config riêng trong thư mục tạm và đặt biến trỏ tới nó, thay vì ghi token vào `.npmrc` trong repository:

```bash
set -euo pipefail
set +x
umask 077

secret_dir="$(mktemp -d "${RUNNER_TEMP:?}/package-auth.XXXXXX")"
cleanup() {
  if [[ -n "${secret_dir:-}" && -d "$secret_dir" ]]; then
    rm -rf -- "$secret_dir"
  fi
}
trap cleanup EXIT

config_file="$secret_dir/npmrc"
printf '//registry.example.internal/:_authToken=%s\n' "$NPM_READ_TOKEN" > "$config_file"
chmod 600 "$config_file"
unset NPM_READ_TOKEN

npm ci --userconfig "$config_file"
```

Đường registry phải cố định và được quản lý trong cấu hình dự án. Token chỉ nên đọc package cần thiết; nếu job chỉ cài dependency thì không dùng token publish. Đảm bảo npm không sao chép file config vào log, artifact hoặc cache.

## 7. Dọn dẹp tự động khi thành công, thất bại hoặc bị hủy

Cleanup phải được thiết kế cùng lúc với bước tạo file. Nếu chỉ dựa vào một lệnh `rm` ở cuối script, bất kỳ lỗi hoặc bước thoát sớm nào cũng có thể bỏ qua lệnh đó.

### Dùng trap trên shell

Với Bash, đăng ký `trap` ngay sau khi tạo thư mục. Hàm cleanup nên:

- Chỉ xóa đường dẫn đã được tạo bởi `mktemp` trong lần chạy hiện tại.
- Dùng `rm -rf --` để không diễn giải tên path bắt đầu bằng dấu gạch ngang thành option.
- Không in nội dung hoặc tên biến chứa secret.
- Không che giấu lỗi của bước chính; cleanup là thao tác dọn dẹp và cần được ghi nhận nếu thất bại.
- Không dùng wildcard rộng như `rm -rf "$RUNNER_TEMP"/*` vì có thể xóa dữ liệu của tiến trình khác.

Ví dụ cleanup có kiểm tra đường dẫn:

```bash
set -euo pipefail
umask 077

temp_root="${RUNNER_TEMP:?RUNNER_TEMP must be set}"
secret_dir="$(mktemp -d "$temp_root/secret-work.XXXXXX")"

cleanup() {
  local exit_code=$?
  trap - EXIT
  if [[ -n "${secret_dir:-}" && "$secret_dir" == "$temp_root"/secret-work.* ]]; then
    if ! rm -rf -- "$secret_dir"; then
      printf '%s\n' 'Temporary credential cleanup failed' >&2
      if (( exit_code == 0 )); then exit_code=1; fi
    fi
  fi
  exit "$exit_code"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
```

Mẫu này giữ mã thoát của lệnh chính. Trong triển khai thực tế, `temp_root` phải là đường dẫn runner đã xác minh và không do input ngoài kiểm soát. Không cho job không tin cậy sửa thư mục cha hoặc thay symlink của thư mục tạm. Nếu cleanup thất bại, ghi nhận lỗi và dựa vào hủy runner để xử lý phần còn lại.

### Dọn dẹp ở mức workflow

Một step cleanup riêng có thể hữu ích để quan sát trạng thái, nhưng không nên là lớp duy nhất vì workflow có thể bị hủy trước khi step đó chạy. Với GitHub Actions, điều kiện `if: always()` có thể chạy cleanup sau khi các step trước hoàn tất hoặc thất bại, nhưng cancellation cưỡng bức, mất runner hoặc lỗi hệ điều hành vẫn có thể ngăn nó thực thi.

Nếu dùng step cleanup riêng:

- Lưu đường dẫn thư mục tạm dưới dạng output đã xác thực, không lưu nội dung secret.
- Cleanup chỉ xóa thư mục được tạo bởi chính run đó.
- Không cấp thêm secret hoặc quyền cloud cho cleanup step.
- Không cho cleanup step chạy lệnh được xây dựng từ path tùy ý của pull request.
- Kiểm tra cả đường chạy cancellation và timeout.

Trap trong cùng process thường đáng tin cậy hơn step riêng cho file được tạo và sử dụng trong một script. Với file sống qua nhiều step, cần có owner rõ ràng và cleanup cuối job, đồng thời runner phải được hủy sau job nếu xử lý credential nhạy cảm.

## 8. Giới hạn rủi ro trên Windows và PowerShell

Trên Windows runner, thư mục tạm thường nằm trong vùng người dùng chạy agent. Cần tạo tên ngẫu nhiên, giới hạn ACL và xóa trong `finally`. Không giả định quyền Unix `chmod` áp dụng được cho NTFS.

Ví dụ PowerShell:

```powershell
$ErrorActionPreference = 'Stop'
$secretDir = Join-Path $env:RUNNER_TEMP ([Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $secretDir | Out-Null

try {
    & icacls.exe $secretDir /inheritance:r /grant:r "$($env:USERNAME):(OI)(CI)F" | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not restrict temporary directory permissions'
    }

    $keyFile = Join-Path $secretDir 'deploy-key.pem'
    $encoding = [System.Text.UTF8Encoding]::new($false)
    $bytes = $encoding.GetBytes($env:DEPLOY_KEY)
    [System.IO.File]::WriteAllBytes($keyFile, $bytes)
    Remove-Item Env:DEPLOY_KEY -ErrorAction SilentlyContinue

    & ssh.exe -o IdentitiesOnly=yes -i $keyFile deploy@example.internal true
    if ($LASTEXITCODE -ne 0) {
        throw 'Deployment command failed'
    }
}
finally {
    Remove-Item Env:DEPLOY_KEY -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $secretDir -Recurse -Force -ErrorAction SilentlyContinue
}
```

Ví dụ cần chạy dưới tài khoản runner riêng và kiểm tra ACL thực tế của thư mục cha. `icacls` giới hạn quyền kế thừa cho thư mục mới; tổ chức có thể cần giữ lại quyền quản trị hoặc hệ thống theo baseline của máy. Không sao chép ví dụ một cách máy móc nếu runner dùng service account hoặc policy ACL khác. Lệnh SSH vẫn cần known-hosts được quản lý và xác minh.

PowerShell `finally` chạy khi script kết thúc theo luồng thông thường hoặc exception, nhưng không bảo đảm khi process bị kill cưỡng bức hoặc host bị tắt. Vì vậy, runner Windows xử lý secret nên là máy ảo/agent tạm thời có thể hủy sau mỗi job.

## 9. Bảo vệ tệp khi dùng container và build image

Một lỗi phổ biến là copy secret vào Docker build context hoặc đưa nó vào `ARG`/`ENV` trong Dockerfile. Khi đó credential có thể tồn tại trong image layer, cache build, metadata hoặc registry ngay cả khi file bị xóa ở layer sau.

Không làm như sau:

```dockerfile
COPY .npmrc /root/.npmrc
RUN npm ci
RUN rm -f /root/.npmrc
```

Xóa file trong layer sau không xóa nội dung khỏi layer trước. Tương tự, `ARG TOKEN` và `ENV TOKEN=...` có thể làm lộ giá trị qua history, metadata hoặc môi trường runtime.

Với Docker BuildKit, dùng secret mount:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
```

Truyền file secret cho build:

```bash
docker build --secret id=npmrc,src="$NPMRC_FILE" -t app:test .
```

BuildKit mount secret vào bước cần dùng và không đưa mount vào image layer theo cơ chế mặc định. Tuy nhiên, lệnh build hoặc script cài package vẫn có thể đọc và sao chép secret vào output nếu mã được thực thi không đáng tin. Chỉ dùng secret với build từ source đã được kiểm soát; giới hạn quyền token và không cho dependency/script độc hại gửi credential ra ngoài.

Các nguyên tắc bổ sung:

- Đưa file secret ra ngoài build context; thêm quy tắc `.dockerignore` như lớp phòng vệ bổ sung.
- Không dùng `COPY`, `ADD`, `ARG` hoặc `ENV` để đưa bí mật vào image.
- Không giả định xóa file trong cùng build là đủ để xóa layer trước.
- Không cache thư mục chứa secret hoặc package-manager config.
- Không mount host credential directory vào container không tin cậy.
- Hạn chế network egress của build step khi không cần truy cập bên ngoài.

## 10. Ngăn tệp bí mật đi vào artifact, cache và log

Cleanup cuối job không đủ nếu file đã bị sao chép trước đó. Hãy kiểm tra các đường đi của dữ liệu:

| Đường đi | Cách rò rỉ | Kiểm soát |
|---|---|---|
| Artifact upload | Tệp credential nằm trong workspace hoặc thư mục output | Lưu ngoài workspace; allowlist file upload; scan artifact trước phát hành |
| Cache | Cache toàn thư mục home/workspace chứa config/token | Không cache credential path; phân vùng cache theo trust domain |
| Docker build context | Secret được copy vào layer hoặc cache | BuildKit secret mount; `.dockerignore`; không dùng ARG/ENV |
| Log | `cat`, `env`, `set -x`, debug output hoặc stack trace | Tắt tracing; không in nội dung; giới hạn diagnostics |
| Process argument | Secret nằm trong tham số dòng lệnh | Dùng file path, stdin, socket hoặc env chuyên dụng |
| Workspace | File tạm được tạo cạnh source | Dùng `RUNNER_TEMP` riêng và cleanup |
| Home directory | Tool ghi credential vào config mặc định | Chỉ định config/home riêng trong thư mục tạm |
| Crash dump | Process ghi bộ nhớ chứa secret vào dump | Tắt dump không cần thiết, hạn chế quyền và dọn vùng lưu dump |
| Runner snapshot/backup | Storage tạm được giữ lại sau job | Ephemeral disk, encryption và chính sách hủy máy |

Trước khi upload artifact, dùng allowlist path thay vì upload toàn bộ workspace. Kiểm tra tên file, symlink và file ẩn. Secret scanner giúp phát hiện một số credential nhưng không thể chứng minh artifact không chứa bí mật; cần thiết kế đường đi dữ liệu ngay từ đầu.

## 11. Quyền truy cập và cô lập runner

File permission chỉ kiểm soát người dùng hệ điều hành có thể đọc file. Nếu nhiều job chạy dưới cùng tài khoản, cùng host hoặc cùng container namespace, quyền file có thể không cô lập được job này khỏi job khác.

Đối với runner tự quản lý:

- Ưu tiên runner ephemeral hoặc máy ảo dùng một lần cho mỗi job có secret.
- Không chạy job từ fork trên runner có secret production, cloud metadata access hoặc mạng nội bộ.
- Dùng tài khoản OS riêng, container/VM isolation và quyền file hạn chế.
- Tách volume tạm giữa job; không mount thư mục chứa credential vào container khác.
- Hạn chế quyền root/Administrator và quyền truy cập Docker socket.
- Hủy máy hoặc tái tạo image sau job nhạy cảm; không chỉ xóa workspace.
- Giám sát process, network egress và truy cập file trong thời gian credential tồn tại.

Nếu phải dùng runner dài hạn, cần có quy trình dọn dẹp và tái tạo host có thể kiểm chứng. Kiểm tra cả thư mục tạm, home, profile, cache, credential helper, agent socket, process còn chạy và file log. Không giao runner chứa credential cho job có mức tin cậy thấp hơn.

## 12. Xóa tệp và giới hạn của secure deletion

Sau khi công cụ hoàn tất, xóa file và thư mục tạm ngay khi không còn cần thiết. Dùng cleanup trong cùng process, đồng thời để runner cleanup xử lý trường hợp bất thường.

Tuy nhiên, không nên tuyên bố rằng `rm`, `Remove-Item` hoặc `shred` bảo đảm dữ liệu không thể khôi phục:

- SSD có wear leveling và over-provisioning; ghi đè một file không đảm bảo ghi đè đúng cell vật lý.
- Filesystem journal, copy-on-write, snapshot và backup có thể giữ bản sao cũ.
- Container overlay layer hoặc image cache có thể lưu nội dung đã được copy.
- Swap, hibernation, crash dump và memory dump có thể chứa dữ liệu từ process.
- Storage của runner có thể được snapshot hoặc tái sử dụng bởi hạ tầng bên dưới.

Vì vậy, ưu tiên giảm khả năng tồn tại của bản sao: dùng credential ngắn hạn, tệp trên vùng lưu trữ tạm được mã hóa, runner ephemeral và hủy storage/máy sau job. Xóa tệp là cleanup logic; hủy khóa mã hóa hoặc hủy máy/volume theo cơ chế của nhà cung cấp mới là lớp xử lý dữ liệu còn lại phù hợp hơn trong nhiều môi trường.

Nếu cleanup thất bại:

1. Đánh dấu job/runner cần được cô lập; không tái sử dụng runner cho job khác.
2. Thu hồi hoặc rotate credential nếu có khả năng file còn đọc được ngoài phạm vi job.
3. Ghi nhận đường dẫn/tên resource và trạng thái cleanup, nhưng không ghi nội dung secret.
4. Hủy runner hoặc volume theo quy trình của nền tảng.
5. Điều tra xem file có bị đưa vào artifact, cache, image hoặc backup hay không.

## 13. Xoay vòng, thu hồi và thời hạn credential

Một tệp tạm có thể bị sao chép khi process đang chạy. Do đó, credential cần có phạm vi và thời hạn phù hợp với công việc:

- Dùng OIDC/workload identity thay cho access key dài hạn khi provider hỗ trợ.
- Cấp token chỉ đọc hoặc chỉ publish đúng package; không dùng credential quản trị toàn tổ chức.
- Đặt expiration ngắn và thu hồi khi job thất bại, runner bị nghi ngờ hoặc có dấu hiệu rò rỉ.
- Tách credential staging và production; không tái sử dụng cùng private key giữa nhiều service.
- Xoay vòng certificate/key theo lịch và sau sự cố; cập nhật secret store và trust relationship có kiểm soát.
- Không lưu credential trong repository variable nếu có thể dùng secret store hoặc federation có policy.
- Ghi nhận owner, mục đích, ngày tạo, ngày hết hạn và cách thu hồi.

Nếu một khóa riêng đã được ghi ra file, hãy giả định có thể đã bị đọc bởi mọi tiến trình có quyền tương đương trong thời gian đó. Việc xóa file không thu hồi bản sao mà process khác đã lấy. Khi nghi ngờ lộ, revoke/rotate credential tại hệ thống cấp phát.

## 14. Kiểm thử quy trình tạo và xóa

Không chỉ kiểm tra script chạy thành công. Cần xác nhận file được tạo đúng quyền, chỉ xuất hiện trong thời gian cần thiết và không lọt vào artifact/cache.

| Tình huống | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Job thành công | Kiểm tra thư mục tạm sau step | File và thư mục không còn |
| Lệnh deploy thất bại | Ép lệnh trả mã lỗi rồi kiểm tra cleanup | Cleanup vẫn chạy và mã lỗi chính được giữ |
| Job bị cancel | Hủy run trong lúc dùng credential | Runner bị hủy hoặc cleanup ngoài process xử lý phần còn lại |
| Quyền file | Kiểm tra mode/ACL ngay sau khi tạo | Chỉ tài khoản job được đọc |
| Hai job đồng thời | Tạo file cùng lúc | Mỗi job có thư mục riêng, không ghi đè |
| Path tampering | Cố thay đổi thư mục hoặc symlink | Không ghi secret ra ngoài root tạm đã xác minh |
| Artifact upload | Scan artifact và kiểm tra allowlist | Không có credential file hoặc config nhạy cảm |
| Cache | Kiểm tra key và path được cache | Không chứa secret file, home config hoặc agent state |
| Docker build | Kiểm tra image layer và build cache | Secret không xuất hiện trong layer hoặc metadata |
| Cleanup thất bại | Mô phỏng quyền xóa bị từ chối | Runner được cô lập/hủy; sự cố được audit |
| Token bị thu hồi | Thử dùng credential sau khi job kết thúc | Hệ thống đích từ chối hoặc session đã hết hạn |

Kiểm thử nên chạy trên runner sandbox với credential giả lập trước. Khi kiểm tra quyền, dùng file marker không nhạy cảm; không in nội dung private key hoặc token để chứng minh file đã được tạo.

## 15. Review và kiểm toán thay đổi

Thay đổi liên quan đến secret file có thể nằm trong workflow YAML, script shell/PowerShell, Dockerfile, action nội bộ, runner image hoặc cấu hình artifact/cache. Người review cần xác định:

1. Secret nào được đọc, từ secret store nào và bởi danh tính nào?
2. File được tạo ở đâu, bằng API nào và với quyền file/ACL nào?
3. Step nào thực sự cần file và có thể thu hẹp secret scope hơn không?
4. Có thể dùng OIDC, agent, stdin hoặc signing service để tránh file không?
5. File có nằm trong workspace, build context, home, cache hoặc artifact path không?
6. Cleanup được đăng ký trước khi dùng secret và có xử lý lỗi/cancel không?
7. Runner có thể bị tái sử dụng sau job không; ai có thể đọc file còn sót?
8. Credential có thời hạn ngắn, resource scope nhỏ và quy trình revoke không?
9. Có kiểm thử quyền, cleanup và đường rò rỉ sang artifact/cache/image không?
10. Audit log có thể nối credential usage với workflow run, job, actor, resource và thời điểm không?

Log kiểm toán nên ghi loại credential, secret reference hoặc identifier không nhạy cảm, job/run ID, đường dẫn logic, thời điểm tạo/xóa, kết quả cleanup và resource được truy cập. Không ghi secret value, private key, token hoặc nội dung tệp.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Ghi file bí mật vào workspace | File có thể bị upload hoặc cache | Dùng thư mục tạm riêng ngoài workspace |
| Dùng tên file cố định trong `/tmp` | Va chạm, symlink attack hoặc đọc chéo | Dùng `mktemp`/API tạo file nguyên tử |
| Chỉ chmod sau khi ghi | Có khoảng thời gian file tồn tại với quyền mặc định | `umask 077` trước khi tạo và kiểm tra mode/ACL |
| Inject secret ở cấp workflow | Nhiều job/step có thể đọc | Scope secret ở đúng step cần dùng |
| Đưa secret vào argv | Có thể lộ qua process list hoặc diagnostics | Dùng file path, stdin, socket hoặc env chuyên dụng |
| Chỉ xóa ở cuối script | Lỗi hoặc cancel bỏ qua cleanup | Đăng ký trap/finally ngay sau khi tạo thư mục |
| Tin rằng `rm`/`shred` xóa sạch vật lý | Bản sao có thể còn trong SSD, snapshot hoặc layer | Dùng credential ngắn hạn, mã hóa và runner ephemeral |
| Copy secret vào Docker image rồi xóa | Layer trước vẫn chứa bí mật | Dùng BuildKit secret mount |
| Dùng `$HOME` mặc định cho credential tool | Secret có thể tồn tại giữa job | Chỉ định config/home riêng trong thư mục tạm |
| Dùng runner lâu dài cho job không tin cậy | File/process/credential có thể tồn dư | Tách pool và hủy runner sau job nhạy cảm |
| Không rotate khi cleanup thất bại | Bản sao có thể tiếp tục sử dụng được | Cô lập runner và thu hồi/rotate credential |

## 17. Checklist cho mỗi tệp bí mật tạm

- [ ] Có lý do kỹ thuật rõ ràng khiến công cụ cần file thay vì OIDC, agent, stdin hoặc API.
- [ ] Secret có thời hạn ngắn và quyền đúng resource.
- [ ] Secret chỉ được inject vào step thực sự cần sử dụng.
- [ ] File được tạo trong thư mục riêng ngoài workspace bằng API/tên ngẫu nhiên an toàn.
- [ ] `umask 077` hoặc ACL tương đương được áp dụng trước khi ghi dữ liệu.
- [ ] Không dùng tên file cố định hoặc đường dẫn do input bên ngoài điều khiển.
- [ ] Secret được ghi bằng cách bảo toàn byte/encoding, không in ra log.
- [ ] Biến chứa secret được unset hoặc bỏ scope sau khi tạo file nếu không còn cần.
- [ ] Không đưa file vào artifact, cache, Docker context, image layer hoặc home dùng chung.
- [ ] Cleanup được đăng ký ngay sau khi tạo thư mục và chạy khi thoát bình thường/lỗi.
- [ ] Cancellation hoặc host failure được xử lý bằng runner ephemeral và hủy storage.
- [ ] Có kiểm tra file permission/ACL, cleanup, artifact/cache và khả năng revoke.
- [ ] Audit log không chứa giá trị secret hoặc nội dung file.

## 18. Câu hỏi tự đánh giá

1. Công cụ có thật sự cần file bí mật hay hỗ trợ OIDC, agent, stdin hoặc secret mount?
2. Tệp được tạo ngoài workspace và ngoài đường dẫn artifact/cache chưa?
3. Quyền truy cập có bị giới hạn ngay tại thời điểm tạo file không?
4. Nếu job thất bại giữa chừng hoặc bị cancel, ai xóa file và ai hủy runner?
5. Runner có được tái sử dụng dưới cùng tài khoản OS hoặc volume không?
6. Secret có thể bị ghi vào process argument, debug log, crash dump hoặc shell trace không?
7. Docker build có thể lưu file trong layer hoặc cache không?
8. Cleanup thất bại có kích hoạt cô lập runner và thu hồi credential không?
9. Có thể xác minh rằng artifact và cache không chứa tệp bí mật không?
10. Nếu private key đã bị sao chép trước khi xóa, quy trình rotate/revoke là gì?

Tệp bí mật tạm chỉ an toàn khi toàn bộ vòng đời được kiểm soát: cấp đúng job, tạo trong vùng riêng với quyền hạn chế, sử dụng trong thời gian ngắn, dọn dẹp khi mọi đường thoát và hủy runner/storage khi cần. Kết hợp các bước này với identity ngắn hạn, resource scope nhỏ và audit đầy đủ sẽ giảm khả năng credential của một job trở thành đường truy cập sang repository, dự án hoặc môi trường khác.
