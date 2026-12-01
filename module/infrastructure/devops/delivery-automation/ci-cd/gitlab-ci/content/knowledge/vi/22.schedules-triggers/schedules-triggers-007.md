# Xác thực dữ liệu từ nguồn ngoài trước khi đưa vào script

## Mục tiêu

Sau bài này, bạn có thể tiếp nhận tham số từ pipeline schedule, trigger, người chạy pipeline hoặc API bên ngoài mà vẫn kiểm soát được dữ liệu trước khi script sử dụng. Bạn sẽ biết cách kiểm tra kiểu, định dạng, phạm vi và quyền truy cập; phân tích JSON từ dịch vụ ngoài; truyền giá trị an toàn qua biến môi trường hoặc artifact; và ngăn dữ liệu đầu vào biến thành lệnh shell ngoài ý muốn.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Pipeline có thể nhận dữ liệu từ lịch chạy, trigger token, API, biến do người dùng nhập, artifact của job trước hoặc dịch vụ bên ngoài. Những giá trị đó cần được xem là dữ liệu chưa đáng tin cậy cho đến khi được kiểm tra tại ranh giới sử dụng.

## Những nguồn dữ liệu bên ngoài thường gặp

Một pipeline có thể nhận dữ liệu từ nhiều nguồn:

- **Pipeline schedule:** biến được người quản lý lịch chạy cấu hình, chẳng hạn môi trường, phiên bản cần kiểm tra hoặc phạm vi đồng bộ.
- **Trigger/API:** hệ thống khác khởi chạy pipeline và truyền biến như release version, ticket ID hoặc tên component.
- **Run pipeline từ giao diện:** người dùng nhập tham số khi tạo pipeline.
- **Upstream pipeline và dotenv artifact:** job trước truyền metadata hoặc kết quả xử lý cho job sau.
- **Dịch vụ ngoài:** API trả về JSON/XML, registry cung cấp metadata, hệ thống quản lý phát hành trả về trạng thái hoặc danh sách package.
- **Webhook hoặc tệp tải về:** dữ liệu đến từ event, manifest, report hoặc file được lưu thành artifact.

Nguồn dữ liệu không tự quyết định độ tin cậy. Một trigger được gọi bằng token hợp lệ vẫn có thể mang giá trị sai định dạng hoặc vượt phạm vi cho phép. Một biến được khai báo trong schedule có thể bị thay đổi bởi người có quyền chỉnh sửa lịch. Hãy xác định ai có thể cung cấp hoặc sửa dữ liệu, rồi xác thực giá trị trước khi sử dụng.

## Xác thực ở nhiều lớp

Không nên chỉ kiểm tra một biểu thức rồi coi dữ liệu là an toàn. Một đầu vào cần được đánh giá qua các lớp:

1. **Sự hiện diện và kiểu:** giá trị có tồn tại, không rỗng và có đúng kiểu mong đợi không?
2. **Cú pháp:** chuỗi có đúng định dạng, độ dài và bộ ký tự được phép không?
3. **Ngữ nghĩa:** giá trị có nằm trong danh sách môi trường, phiên bản, khoảng số hoặc resource hợp lệ không?
4. **Phạm vi:** người gọi có được phép yêu cầu thao tác trên project, môi trường hoặc tài nguyên đó không?
5. **Tính toàn vẹn:** nếu dữ liệu mô tả artifact, checksum hoặc digest có khớp với sản phẩm thực tế không?

Ví dụ, `DEPLOY_ENV=production` có thể đúng cú pháp và nằm trong allowlist, nhưng điều đó không có nghĩa người gọi được quyền deploy production. Quyền deploy còn phải được kiểm soát bằng protected branch, protected environment, approval và quyền người dùng.

## Ưu tiên allowlist thay vì cố chặn mọi giá trị nguy hiểm

Với những tham số có tập giá trị hữu hạn, hãy khai báo danh sách được phép. Ví dụ môi trường deploy chỉ có `staging` và `production`:

```sh
case "${DEPLOY_ENV:-}" in
  staging|production)
    ;;
  *)
    printf '%s\n' "Invalid DEPLOY_ENV" >&2
    exit 1
    ;;
esac
```

Cách này từ chối giá trị không nằm trong danh sách, bao gồm chuỗi rỗng và những giá trị chứa ký tự điều khiển. Không cần cố xây dựng một danh sách denylist dài các chuỗi có vẻ nguy hiểm.

Với phiên bản theo quy ước SemVer đơn giản, có thể kiểm tra bằng biểu thức chính quy:

```sh
if ! printf '%s' "${RELEASE_VERSION:-}" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'; then
  printf '%s\n' "Invalid RELEASE_VERSION" >&2
  exit 1
fi
```

Biểu thức này chỉ chấp nhận dạng `vMAJOR.MINOR.PATCH`, ví dụ `v2.4.1`. Nếu hệ thống cho phép pre-release hoặc build metadata như `v2.4.1-rc.1`, cần mở rộng quy tắc theo đúng chuẩn phiên bản mà dự án sử dụng.

Với số nguyên, hãy kiểm tra cả định dạng và khoảng cho phép. Ví dụ:

```sh
if ! printf '%s' "${RETRY_LIMIT:-}" | grep -Eq '^[0-9]{1,2}$'; then
  printf '%s\n' "RETRY_LIMIT must be an integer" >&2
  exit 1
fi

if [ "$RETRY_LIMIT" -lt 1 ] || [ "$RETRY_LIMIT" -gt 10 ]; then
  printf '%s\n' "RETRY_LIMIT must be between 1 and 10" >&2
  exit 1
fi
```

Giới hạn độ dài trước khi xử lý giúp tránh đầu vào bất thường làm tăng chi phí hoặc gây lỗi ở công cụ phía sau. Không dùng `eval` để chuyển chuỗi thành số hay để diễn giải giá trị.

## Dùng CI/CD inputs khi phù hợp

Với tham số do người khởi chạy pipeline chọn, có thể dùng CI/CD inputs nếu phiên bản GitLab của instance hỗ trợ. Inputs cho phép khai báo kiểu, giá trị mặc định, danh sách lựa chọn hoặc biểu thức kiểm tra để giới hạn giá trị ngay khi tạo pipeline.

Ví dụ:

```yaml
spec:
  inputs:
    deploy_environment:
      type: string
      options:
        - staging
        - production
      default: staging
    release_version:
      type: string
      regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'
---

deploy:
  stage: deploy
  script:
    - ./ci/deploy.sh "$[[ inputs.deploy_environment ]]" "$[[ inputs.release_version ]]"
```

Trong ví dụ, GitLab kiểm tra các giá trị input theo khai báo trước khi tạo pipeline. `options` giới hạn môi trường; `regex` giới hạn dạng phiên bản. Cú pháp và khả năng dùng inputs ở cấp pipeline phụ thuộc phiên bản GitLab; hãy kiểm tra hỗ trợ của instance.

Inputs hữu ích cho tham số được định nghĩa trước trong cấu hình. Chúng không thay thế việc xác thực dữ liệu tải từ API, file hoặc artifact trong lúc job chạy. Những dữ liệu đó vẫn cần được kiểm tra tại runtime trước khi truyền vào script.

## Truyền biến vào shell an toàn

Trong script, dùng dấu nháy kép quanh biến để giữ giá trị thành một đối số và tránh word splitting hoặc glob expansion:

```yaml
deploy:
  script:
    - ./ci/deploy.sh "$DEPLOY_ENV" "$RELEASE_VERSION"
```

Không viết:

```sh
./ci/deploy.sh $DEPLOY_ENV $RELEASE_VERSION
eval "./ci/deploy.sh $DEPLOY_ENV $RELEASE_VERSION"
sh -c "$DEPLOY_COMMAND"
```

Giá trị không được quote có thể bị shell tách thành nhiều đối số hoặc mở rộng wildcard. `eval` và `sh -c` còn nguy hiểm hơn vì chúng diễn giải dữ liệu thành mã lệnh. Không ghép chuỗi do người dùng hoặc dịch vụ ngoài cung cấp thành một câu lệnh shell.

Quote biến là cần thiết nhưng chưa đủ. Một giá trị như `--force` vẫn có thể được chương trình đích hiểu là một tùy chọn. Nếu công cụ hỗ trợ, dùng dấu phân cách `--` trước các đối số dữ liệu, hoặc chuyển giá trị qua option có tên và kiểm tra allowlist trước:

```sh
case "${TARGET_NAME:-}" in
  api|web|worker)
    ;;
  *)
    printf '%s\n' "Invalid target" >&2
    exit 1
    ;;
esac

./ci/build-target.sh -- "$TARGET_NAME"
```

Không cho dữ liệu bên ngoài chọn tên executable, đường dẫn script hoặc tùy chọn đặc quyền. Script phải quyết định lệnh nào được chạy; đầu vào chỉ cung cấp giá trị đã được xác thực.

## Xác thực JSON từ API bên ngoài

Khi nhận JSON, dùng parser JSON thay vì `grep`, `sed` hoặc tách chuỗi thủ công. Ví dụ job tải metadata release từ một endpoint đã được tổ chức tin cậy cấu hình:

```yaml
fetch_release_metadata:
  stage: prepare
  image: alpine:3.21
  script:
    - apk add --no-cache curl jq
    - |
      set -eu
      case "${METADATA_URL:-}" in
        https://metadata.example.com/*) ;;
        *) echo "Unapproved metadata endpoint" >&2; exit 1 ;;
      esac
      curl --fail --silent --show-error --max-time 15 --max-filesize 1048576 \
        "$METADATA_URL" --output metadata.json
      test -s metadata.json
      jq -e 'type == "object" and (.version | type == "string" and test("^v[0-9]+\\.[0-9]+\\.[0-9]+$")) and (.sha256 | type == "string" and test("^[0-9a-fA-F]{64}$")) and (.channel | type == "string" and (. == "staging" or . == "production"))' metadata.json >/dev/null
      VERSION="$(jq -r '.version' metadata.json)"
      SHA256="$(jq -r '.sha256' metadata.json)"
      CHANNEL="$(jq -r '.channel' metadata.json)"
      printf 'RELEASE_VERSION=%s\nARTIFACT_SHA256=%s\nDEPLOY_CHANNEL=%s\n' \
        "$VERSION" "$SHA256" "$CHANNEL" > release.env
  artifacts:
    reports:
      dotenv: release.env
    expire_in: 1 day
```

Ví dụ kiểm tra các trường bắt buộc:

- JSON phải là object.
- `version` phải là chuỗi theo định dạng phiên bản được cho phép.
- `sha256` phải là chuỗi gồm đúng 64 ký tự hexadecimal.
- `channel` chỉ được là `staging` hoặc `production`.
- Kích thước tải về bị giới hạn và request có timeout.

`METADATA_URL` phải được cấu hình từ nguồn được kiểm soát và kiểm tra host allowlist. Không nhận URL tùy ý từ người gọi pipeline rồi tải trực tiếp: điều đó có thể mở đường cho SSRF hoặc truy cập endpoint nội bộ. Ví dụ không bật theo redirect; nếu cần redirect, phải kiểm tra đích đến theo allowlist ở mỗi bước.

Trong môi trường thật, nên dùng image công cụ đã được tổ chức kiểm tra và ghim phiên bản/digest thay vì cài công cụ động mỗi lần. Nếu API yêu cầu token, lưu token trong CI/CD variable hoặc secret manager; không ghi token vào file artifact, dotenv, log hoặc output debug.

## Cẩn thận khi ghi dữ liệu vào dotenv

Dotenv report là định dạng dòng `KEY=VALUE`. Nếu giá trị bên ngoài có newline, nó có thể tạo thêm dòng biến ngoài dự kiến. Vì vậy, chỉ ghi vào dotenv những giá trị đã được xác thực chặt về kiểu, độ dài và bộ ký tự.

Trong ví dụ trên, `version`, `sha256` và `channel` chỉ chấp nhận các ký tự trong allowlist/regex, nên không thể chứa newline hoặc dấu bằng để chèn thêm biến. Không ghi nguyên văn JSON response hoặc trường mô tả tự do vào dotenv.

Dotenv artifact không phù hợp để truyền secrets. Artifact có thể được tải bởi người có quyền truy cập phù hợp và biến dotenv có thể được cung cấp cho các job sau. Chỉ truyền metadata không nhạy cảm, với thời hạn lưu ngắn và phạm vi job cần thiết.

## Xác thực lại tại job sử dụng dữ liệu

Job tạo metadata có thể đã kiểm tra dữ liệu, nhưng job tiêu thụ vẫn nên kiểm tra những điều kiện quan trọng trước khi thực hiện thao tác. Điều này đặc biệt cần thiết nếu artifact có thể được thay thế, tạo bởi pipeline khác hoặc lưu qua một ranh giới quyền truy cập.

```yaml
deploy_release:
  stage: deploy
  needs:
    - job: fetch_release_metadata
      artifacts: true
  script:
    - |
      set -eu
      case "${DEPLOY_CHANNEL:-}" in
        staging) ;;
        production) ;;
        *) echo "Invalid deploy channel" >&2; exit 1 ;;
      esac
      printf '%s' "${RELEASE_VERSION:-}" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'
      printf '%s' "${ARTIFACT_SHA256:-}" | grep -Eq '^[0-9a-fA-F]{64}$'
      ./ci/deploy-release.sh --channel "$DEPLOY_CHANNEL" \
        --version "$RELEASE_VERSION" --sha256 "$ARTIFACT_SHA256"
```

Đây là kiểm tra cú pháp và phạm vi dữ liệu ở job deploy. Quyền thực hiện deploy vẫn phải được GitLab kiểm soát qua protected environments, protected refs, approvals và quyền người dùng. Không coi một giá trị `DEPLOY_CHANNEL=production` là bằng chứng người gọi có quyền production.

## Xác thực đường dẫn và URL

Đường dẫn hoặc URL đến từ bên ngoài có thể dẫn đến path traversal, truy cập tài nguyên ngoài ý muốn hoặc SSRF.

Với đường dẫn:

- Ưu tiên nhận một mã định danh như `api`, `web` rồi ánh xạ sang đường dẫn cố định trong script.
- Nếu phải nhận đường dẫn, chuẩn hóa nó và xác nhận kết quả vẫn nằm trong thư mục gốc được phép.
- Từ chối `..`, đường dẫn tuyệt đối hoặc ký tự phân cách không được hỗ trợ khi không cần thiết.
- Kiểm tra symlink nếu môi trường cho phép người khác tạo hoặc thay đổi tệp trong workspace.

Với URL:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- So khớp hostname với allowlist, không chỉ kiểm tra chuỗi có chứa tên miền đáng tin cậy.
- Không cho phép URL trỏ tới loopback, link-local hoặc địa chỉ mạng nội bộ nếu nghiệp vụ không yêu cầu.
- Kiểm soát redirect và DNS resolution nếu endpoint do người ngoài tác động.
- Đặt timeout, giới hạn kích thước response và kiểm tra loại nội dung.

Không dùng một regex đơn giản như `https://.*example.com` để xác thực hostname; chuỗi giả mạo có thể chứa tên miền tin cậy như một phần của hostname khác. Dùng parser URL phù hợp khi phải nhận URL động.

## Dữ liệu hợp lệ không đồng nghĩa với hành động được phép

Validation trả lời câu hỏi “giá trị này có đúng định dạng và nằm trong phạm vi không?”. Authorization trả lời “người hoặc pipeline này có quyền thực hiện hành động đó không?”. Hai bước phải tách biệt.

Ví dụ, `DEPLOY_ENV=production` có thể vượt qua allowlist nhưng vẫn phải bị từ chối nếu:

- Pipeline chạy từ branch không được bảo vệ.
- Người kích hoạt không có quyền deploy production.
- Protected environment yêu cầu approval chưa được đáp ứng.
- Secret production không được cấp cho ref hoặc job đó.
- Release chưa đạt required checks hoặc policy phát hành.

Giữ quyền truy cập ở GitLab và hệ thống đích. Không viết logic kiểu `if DEPLOY_ENV=production then grant admin` dựa trên dữ liệu do người gọi truyền.

## Không tin nội dung chỉ vì nó đến từ upstream job

Artifact, dotenv report và output của pipeline upstream cũng là dữ liệu qua ranh giới. Nếu upstream job có thể bị sửa bởi contributor hoặc project khác, nội dung nó tạo ra có thể không đáng tin.

Khi nhận artifact từ job khác hoặc pipeline khác:

- Xác định project, pipeline, commit và job tạo artifact.
- Giới hạn quyền tạo artifact và quyền tải artifact.
- Kiểm tra định dạng, kích thước, tên file và schema trước khi sử dụng.
- Xác minh checksum hoặc chữ ký nếu artifact có ý nghĩa phát hành.
- Không thực thi file script hoặc binary tải về chỉ vì artifact được tạo bởi một job upstream.
- Với dữ liệu quan trọng, xác minh lại tại consumer thay vì chỉ tin trạng thái validation ở producer.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Job dừng vì giá trị không hợp lệ | Biến rỗng, sai regex hoặc ngoài allowlist. | Kiểm tra tên biến và nguồn cấu hình; không in secret hoặc dữ liệu nhạy cảm. |
| Script chạy sai lệnh khi input chứa khoảng trắng | Biến chưa được quote hoặc bị ghép thành command string. | Quote từng đối số; bỏ `eval` và `sh -c` với dữ liệu bên ngoài. |
| JSON parse thành công nhưng thiếu trường | Chỉ kiểm tra JSON syntax, chưa kiểm tra schema. | Dùng `jq -e` kiểm tra object, kiểu và từng trường bắt buộc. |
| Dotenv có biến ngoài dự kiến | Giá trị có newline hoặc dữ liệu tự do được ghi trực tiếp. | Chỉ xuất các trường đã validate theo regex chặt; không đưa JSON thô vào dotenv. |
| Request tải metadata truy cập host ngoài dự kiến | URL do caller kiểm soát hoặc redirect không được kiểm tra. | Dùng endpoint cố định/allowlist, kiểm soát redirect và timeout. |
| Giá trị hợp lệ nhưng deploy bị từ chối | Thiếu protected ref, environment permission hoặc approval. | Kiểm tra authorization riêng với validation. |
| Job sau nhận giá trị khác dự kiến | Variable precedence, dotenv artifact hoặc pipeline variable ghi đè. | Xác định nguồn biến và kiểm tra ở consumer; tránh dùng tên biến chung dễ bị ghi đè. |
| Artifact từ upstream không đáng tin | Producer hoặc pipeline nguồn không được kiểm soát. | Xác minh provenance, commit, checksum, quyền truy cập và schema trước khi dùng. |

Khi điều tra, ghi lại tên nguồn, tên biến/trường, quy tắc validation và kết quả đạt/trượt. Chỉ ghi giá trị thực nếu nó không nhạy cảm và cần thiết cho chẩn đoán.

## Bài thực hành

1. Tạo một pipeline nhận `DEPLOY_ENV` từ schedule hoặc trigger; chỉ chấp nhận `staging` và `production`.
2. Thử giá trị rỗng, `prod`, `production; echo hacked` và một chuỗi có newline; xác nhận job từ chối giá trị ngoài allowlist.
3. Nhận `RELEASE_VERSION` và kiểm tra định dạng bằng regex; thử phiên bản sai và chuỗi quá dài.
4. Tải một JSON mẫu từ endpoint thử nghiệm; dùng `jq -e` kiểm tra kiểu, trường bắt buộc, version và digest.
5. Chỉ xuất các giá trị đã xác thực vào dotenv report; xác nhận dữ liệu không thể chèn thêm biến.
6. Tạo job sau nhận dotenv và xác thực lại trước khi gọi script deploy thử nghiệm.
7. Thử URL ngoài allowlist và redirect; xác nhận request bị từ chối hoặc không đi theo đích chưa được phê duyệt.
8. Tách validation khỏi authorization: thử một giá trị `production` hợp lệ từ ref không được bảo vệ và xác nhận GitLab vẫn chặn deploy.

Khi hoàn thành, bạn có thể tiếp nhận dữ liệu từ schedule, trigger, API và artifact mà không biến dữ liệu đó thành mã lệnh. Hãy xác thực ở ranh giới nhận dữ liệu và trước hành động quan trọng, đồng thời để GitLab và hệ thống đích thực thi quyền truy cập độc lập với giá trị đầu vào.
