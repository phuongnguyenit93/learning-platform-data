# Kiểm tra dữ liệu đầu vào trước khi dùng trong lệnh hoặc đường dẫn

Bài học thuộc chương **Biến và đầu vào** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

GitLab CI/CD variables giúp truyền cấu hình vào job mà không phải ghi cứng giá trị trong script. Tuy nhiên, giá trị có thể đến từ project/group/instance variables, pipeline được người dùng khởi chạy, trigger, schedule, upstream pipeline hoặc dữ liệu do job trước tạo ra. Một biến có thể chứa chuỗi rỗng, giá trị ngoài dự kiến, ký tự điều khiển, dấu cách, dấu nháy hoặc ký tự có ý nghĩa đặc biệt với shell và công cụ được gọi.

Vì vậy, hãy xem dữ liệu đầu vào là chưa đáng tin cậy cho đến khi đã kiểm tra. Trước khi đưa biến vào lệnh, tham số, tên file hoặc đường dẫn, cần xác nhận kiểu dữ liệu, miền giá trị, độ dài và phạm vi sử dụng. Việc đặt dấu nháy quanh biến giúp shell truyền giá trị như một đối số, nhưng không thay thế việc kiểm tra giá trị có hợp lệ với nghiệp vụ hay không.

## 1. Rủi ro khi dùng trực tiếp biến trong lệnh

Giả sử pipeline nhận biến `DEPLOY_ENV` để chọn môi trường triển khai và `ARTIFACT_NAME` để chọn tên gói. Nếu script dùng trực tiếp những giá trị này mà không kiểm tra, có thể xảy ra các vấn đề sau:

- **Command injection:** chuỗi đầu vào bị ghép vào lệnh qua `eval`, chuỗi lệnh động hoặc shell không an toàn.
- **Argument injection:** giá trị bắt đầu bằng dấu `-` có thể bị chương trình hiểu là một tùy chọn thay vì dữ liệu.
- **Path traversal:** tên file chứa `../` hoặc đường dẫn tuyệt đối khiến thao tác đọc, ghi hoặc xóa vượt khỏi thư mục dự kiến.
- **Sai môi trường:** giá trị như `prod`, `production ` hoặc `Production` có thể làm script chọn sai nhánh xử lý hoặc bỏ qua chính sách.
- **Lỗi do dữ liệu bất thường:** chuỗi rỗng, quá dài, có xuống dòng hoặc ký tự điều khiển có thể làm hỏng lệnh, log hoặc định dạng file.
- **Rò rỉ thông tin:** in toàn bộ biến ra log có thể làm lộ token, mật khẩu hoặc dữ liệu nhạy cảm.

Ví dụ không an toàn:

```sh
# Không làm như vậy: biến được ghép thành một chuỗi lệnh để eval thực thi.
eval "deploy --environment $DEPLOY_ENV --file $ARTIFACT_NAME"

# Không làm như vậy: biến không được quote, shell có thể tách từ và mở rộng glob.
cp $ARTIFACT_NAME /srv/releases/
```

`eval` khiến shell phân tích nội dung đầu vào thêm một lần như mã lệnh. Cách thứ hai có thể làm một giá trị chứa dấu cách thành nhiều đối số và ký tự wildcard thành tên file. Cả hai đều làm hành vi script khó dự đoán và có thể tạo lỗ hổng.

## 2. Quy trình kiểm tra trước khi sử dụng

Một quy trình đơn giản và có thể áp dụng cho hầu hết job gồm các bước:

1. **Xác định nguồn và mục đích:** biến đến từ đâu, ai có thể thay đổi nó và job cần dùng giá trị đó để làm gì?
2. **Kiểm tra sự hiện diện:** từ chối giá trị bị thiếu hoặc rỗng nếu biến là bắt buộc; đặt mặc định rõ ràng nếu nghiệp vụ cho phép.
3. **Kiểm tra miền giá trị:** ưu tiên allowlist các giá trị hợp lệ; dùng enum, regex hoặc kiểu dữ liệu phù hợp.
4. **Giới hạn độ dài và phạm vi:** đặt min/max cho số, độ dài chuỗi, định dạng tên và miền đường dẫn.
5. **Chuẩn hóa có chủ đích:** chỉ chuyển đổi chữ hoa/thường, khoảng trắng hoặc định dạng khi quy tắc nghiệp vụ cho phép. Không âm thầm sửa giá trị sai rồi tiếp tục.
6. **Mới sử dụng sau khi kiểm tra:** truyền biến thành đối số riêng, quote đúng cách và dùng thư mục gốc đáng tin cậy.
7. **Báo lỗi an toàn:** nêu tên biến và lý do bị từ chối, không in giá trị secret hoặc toàn bộ payload không tin cậy.

Allowlist thường an toàn và dễ kiểm soát hơn denylist. Với allowlist, chỉ các giá trị được liệt kê mới được chấp nhận; các giá trị mới hoặc bất ngờ mặc định bị từ chối. Denylist chỉ loại một số chuỗi đã biết và dễ bỏ sót cách biểu diễn khác của cùng một hành vi.

## 3. Kiểm tra giá trị bắt buộc và dùng mặc định

Trong shell, có thể dùng parameter expansion để dừng sớm khi biến bắt buộc chưa được truyền:

```sh
: "${DEPLOY_ENV:?DEPLOY_ENV chưa được cung cấp}"
```

Với `set -u`, tham chiếu biến chưa khai báo cũng làm shell dừng. Cú pháp `${VAR:?message}` kiểm tra cả trường hợp biến chưa được đặt và trường hợp giá trị rỗng. Hãy dùng thông báo chung, không ghép giá trị secret vào thông báo lỗi.

Nếu biến có giá trị mặc định hợp lệ, khai báo mặc định một cách tường minh:

```sh
RETRY_COUNT="${RETRY_COUNT:-3}"
```

Biểu thức `:-` dùng giá trị mặc định khi biến chưa được đặt hoặc đang rỗng. Nếu chỉ muốn dùng mặc định khi biến chưa được đặt nhưng vẫn chấp nhận chuỗi rỗng như một giá trị riêng, có thể dùng `-` thay cho `:-`. Hãy chọn theo hợp đồng đầu vào của job.

Không nên dùng mặc định để che lỗi cấu hình. Ví dụ, nếu triển khai production bắt buộc phải chọn `DEPLOY_ENV`, không tự động chuyển giá trị thiếu thành `staging` hoặc `production`; hãy dừng job và yêu cầu cấu hình rõ ràng.

## 4. Kiểm tra allowlist và kiểu dữ liệu

### Biến chọn môi trường

Nếu chỉ có hai môi trường hợp lệ, dùng `case` để chấp nhận đúng hai giá trị:

```sh
: "${DEPLOY_ENV:?Thiếu DEPLOY_ENV}"

case "$DEPLOY_ENV" in
  staging|production)
    ;;
  *)
    printf '%s\n' 'DEPLOY_ENV chỉ được là staging hoặc production' >&2
    exit 1
    ;;
esac
```

Không dùng các phép so sánh lỏng như `*prod*`, vì những giá trị ngoài ý muốn như `not-prod` cũng có thể khớp. Allowlist chính xác làm rõ hợp đồng của biến.

### Biến số nguyên trong một khoảng

Trước tiên kiểm tra chuỗi chỉ gồm chữ số, sau đó mới so sánh số:

```sh
RETRY_COUNT="${RETRY_COUNT:-3}"

case "$RETRY_COUNT" in
  ''|*[!0-9]*)
    printf '%s\n' 'RETRY_COUNT phải là số nguyên không âm' >&2
    exit 1
    ;;
esac

if [ "${#RETRY_COUNT}" -gt 2 ]; then
  printf '%s\n' 'RETRY_COUNT vượt quá độ dài cho phép' >&2
  exit 1
fi

if [ "$RETRY_COUNT" -lt 1 ] || [ "$RETRY_COUNT" -gt 10 ]; then
  printf '%s\n' 'RETRY_COUNT phải nằm trong khoảng 1 đến 10' >&2
  exit 1
fi
```

Không thực hiện phép so sánh số trước khi xác nhận chuỗi là số. Tùy shell, đầu vào không phải số có thể gây lỗi hoặc hành vi không nhất quán. Với số lớn, hãy đặt giới hạn độ dài trước khi so sánh để tránh giá trị vượt phạm vi số nguyên của shell.

### Biến tên image hoặc version

Nếu một biến được dùng làm Docker image tag, hãy áp dụng quy tắc phù hợp với Docker tag thay vì chấp nhận mọi chuỗi:

```sh
: "${IMAGE_TAG:?Thiếu IMAGE_TAG}"

case "$IMAGE_TAG" in
  ''|[!a-zA-Z0-9_]*|*[!a-zA-Z0-9_.-]*)
    printf '%s\n' 'IMAGE_TAG có ký tự hoặc ký tự đầu không hợp lệ' >&2
    exit 1
    ;;
esac

if [ "${#IMAGE_TAG}" -gt 128 ]; then
  printf '%s\n' 'IMAGE_TAG vượt quá 128 ký tự' >&2
  exit 1
fi
```

Đoạn kiểm tra trên giới hạn ký tự đầu và tập ký tự của tag, đồng thời giới hạn độ dài. Nếu quy trình cần một định dạng cụ thể hơn, ví dụ semantic version, hãy kiểm tra đúng định dạng đó và xác định rõ có chấp nhận hậu tố như `-rc.1` hay metadata build hay không.

## 5. Quote biến và truyền đối số an toàn cho shell

Sau khi kiểm tra giá trị, hãy đặt biến trong dấu nháy kép khi dùng trong shell:

```sh
./scripts/deploy.sh --environment "$DEPLOY_ENV" --image-tag "$IMAGE_TAG"
```

Với dấu nháy kép, shell truyền mỗi biến thành một đối số duy nhất, không tách theo khoảng trắng và không mở rộng wildcard `*`, `?` hoặc `[...]` trong nội dung biến. Đây là thói quen cần có với hầu hết biến shell.

Tuy nhiên, quote không biến mọi giá trị thành hợp lệ. Một chuỗi như `../../outside` vẫn là một đường dẫn traversal khi chương trình nhận nó như đối số. Một chuỗi `--delete-all` vẫn có thể bị chương trình đích hiểu là tùy chọn nếu được đặt ở vị trí tên file. Vì vậy cần kết hợp:

- Kiểm tra allowlist hoặc định dạng trước khi sử dụng.
- Dùng `--` để kết thúc danh sách tùy chọn khi công cụ hỗ trợ và khi truyền đối số dạng tên file.
- Không tạo chuỗi lệnh bằng nối chuỗi hoặc `eval`.
- Truyền từng đối số riêng biệt thay vì ghép thành một dòng lệnh để shell phân tích lại.

Ví dụ:

```sh
cp -- "$SOURCE_FILE" "$DESTINATION_DIR/"
```

`--` giúp các công cụ hỗ trợ quy ước này không diễn giải tên file bắt đầu bằng dấu gạch ngang thành option. Hãy kiểm tra cách công cụ cụ thể xử lý đối số; không phải mọi chương trình đều hỗ trợ `--`.

## 6. Kiểm tra tên file và đường dẫn để tránh path traversal

Không nên nhận một đường dẫn tùy ý từ biến rồi đưa thẳng vào `cp`, `rm`, `tar`, `unzip` hoặc lệnh triển khai. Giá trị `../../etc/something` có thể thoát khỏi thư mục dự kiến; đường dẫn tuyệt đối có thể trỏ tới vị trí hoàn toàn khác.

Một cách đơn giản là chỉ nhận tên file cơ sở (basename) với tập ký tự cho phép:

```sh
: "${ARTIFACT_NAME:?Thiếu ARTIFACT_NAME}"

case "$ARTIFACT_NAME" in
  ''|.|..|[!a-zA-Z0-9_]*|*[!a-zA-Z0-9._-]*)
    printf '%s\n' 'ARTIFACT_NAME không hợp lệ' >&2
    exit 1
    ;;
esac

ARTIFACT_PATH="$CI_PROJECT_DIR/dist/$ARTIFACT_NAME"
test -f "$ARTIFACT_PATH" || {
  printf '%s\n' 'Artifact không tồn tại trong thư mục dist' >&2
  exit 1
}

mkdir -p "$CI_PROJECT_DIR/release"
cp -- "$ARTIFACT_PATH" "$CI_PROJECT_DIR/release/"
```

Đoạn kiểm tra từ chối chuỗi rỗng, `.`/`..`, dấu `/`, dấu `\` và các ký tự ngoài allowlist. Đường dẫn cuối được ghép từ thư mục gốc `CI_PROJECT_DIR` do GitLab Runner cung cấp và một tên file đã kiểm tra. Dù vậy, nếu thư mục có thể bị mã không tin cậy tạo symlink, chỉ kiểm tra chuỗi vẫn chưa đủ; với thao tác nhạy cảm cần kiểm tra đường dẫn canonical và quyền sở hữu thư mục ở cấp hệ điều hành.

Nếu chỉ cần chọn thư mục đầu ra, dùng enum thay vì nhận đường dẫn tự do:

```sh
case "$OUTPUT_AREA" in
  reports|release)
    OUTPUT_DIR="$CI_PROJECT_DIR/$OUTPUT_AREA"
    ;;
  *)
    printf '%s\n' 'OUTPUT_AREA không hợp lệ' >&2
    exit 1
    ;;
esac

mkdir -p "$OUTPUT_DIR"
```

Allowlist `reports|release` ngăn đầu vào chứa `../`, đường dẫn tuyệt đối hoặc thư mục tùy ý. Khi nghiệp vụ cho phép, đây là lựa chọn dễ kiểm tra hơn việc cố lọc tất cả dạng đường dẫn nguy hiểm.

## 7. Ví dụ hoàn chỉnh trong `.gitlab-ci.yml`

Ví dụ sau kiểm tra môi trường và image tag trước khi gọi script triển khai. Giá trị `DEPLOY_ENV` được truyền từ cấu hình CI/CD của project hoặc thao tác chạy pipeline; trong môi trường thực tế cần giới hạn ai được phép đặt hoặc ghi đè biến này.

```yaml
stages:
  - validate
  - deploy

validate_and_deploy:
  stage: deploy
  image: alpine:3.20
  variables:
    RETRY_COUNT: "3"
  script:
    - |
      set -eu

      : "${DEPLOY_ENV:?Thiếu DEPLOY_ENV}"
      IMAGE_TAG="${IMAGE_TAG:-$CI_COMMIT_SHORT_SHA}"
      RETRY_COUNT="${RETRY_COUNT:-3}"

      case "$DEPLOY_ENV" in
        staging|production)
          ;;
        *)
          printf '%s\n' 'DEPLOY_ENV chỉ được là staging hoặc production' >&2
          exit 1
          ;;
      esac

      case "$IMAGE_TAG" in
        ''|[!a-zA-Z0-9_]*|*[!a-zA-Z0-9_.-]*)
          printf '%s\n' 'IMAGE_TAG không hợp lệ' >&2
          exit 1
          ;;
      esac

      if [ "${#IMAGE_TAG}" -gt 128 ]; then
        printf '%s\n' 'IMAGE_TAG vượt quá 128 ký tự' >&2
        exit 1
      fi

      case "$RETRY_COUNT" in
        ''|*[!0-9]*)
          printf '%s\n' 'RETRY_COUNT phải là số nguyên' >&2
          exit 1
          ;;
      esac

      if [ "${#RETRY_COUNT}" -gt 2 ]; then
        printf '%s\n' 'RETRY_COUNT vượt quá độ dài cho phép' >&2
        exit 1
      fi

      if [ "$RETRY_COUNT" -lt 1 ] || [ "$RETRY_COUNT" -gt 10 ]; then
        printf '%s\n' 'RETRY_COUNT phải nằm trong khoảng 1 đến 10' >&2
        exit 1
      fi

      case "$DEPLOY_ENV" in
        staging) DEPLOY_HOST='staging.example.invalid' ;;
        production) DEPLOY_HOST='production.example.invalid' ;;
      esac

      printf 'Đầu vào hợp lệ cho môi trường %s\n' "$DEPLOY_ENV"
      ./scripts/deploy.sh \
        --host "$DEPLOY_HOST" \
        --image-tag "$IMAGE_TAG" \
        --retries "$RETRY_COUNT"
```

Các điểm quan trọng trong ví dụ:

1. `set -eu` làm shell dừng khi lệnh thất bại hoặc biến chưa khai báo được tham chiếu.
2. `DEPLOY_ENV` là bắt buộc; chỉ `staging` và `production` được chấp nhận.
3. `IMAGE_TAG` có mặc định là commit SHA ngắn nếu không được truyền; sau đó vẫn phải qua kiểm tra ký tự và độ dài.
4. `RETRY_COUNT` được kiểm tra kiểu số nguyên và giới hạn từ 1 đến 10 trước khi dùng.
5. Host triển khai được ánh xạ từ allowlist môi trường, không lấy trực tiếp một host tùy ý từ đầu vào.
6. Các biến được truyền dưới dạng đối số đã quote. Script không dùng `eval` hoặc ghép đầu vào thành chuỗi lệnh.

Trong hệ thống thật, `production` còn cần được bảo vệ bằng protected branch/tag, protected variables và protected environment. Việc validate đầu vào giúp script xử lý an toàn hơn, nhưng không thay thế phân quyền người có thể khởi chạy pipeline hoặc ghi đè biến.

## 8. Kết hợp kiểm tra đầu vào với `spec:inputs`

Trong các CI/CD component hoặc pipeline template hỗ trợ `spec:inputs`, có thể khai báo đầu vào với kiểu, danh sách lựa chọn hoặc biểu thức kiểm tra ngay ở thời điểm tạo pipeline. Ví dụ:

```yaml
spec:
  inputs:
    deploy_env:
      description: "Môi trường triển khai"
      options: [staging, production]
    retry_count:
      type: number
      default: 3
---
deploy:
  script:
    - ./scripts/deploy.sh --environment "$[[ inputs.deploy_env ]]"
```

`spec:inputs` giúp mô tả hợp đồng đầu vào và từ chối một số giá trị không phù hợp trước khi pipeline chạy. Cần phân biệt CI/CD variables với CI/CD inputs: inputs được khai báo trong cấu trúc template/component và được nội suy khi pipeline được tạo; variables là các biến môi trường được cung cấp cho job ở runtime. Nếu một giá trị sau đó được chuyển sang biến môi trường hoặc dùng trong script, vẫn cần quote và kiểm tra theo ngữ cảnh sử dụng. Khả năng và cú pháp chi tiết phụ thuộc phiên bản GitLab; hãy đối chiếu tài liệu phiên bản đang dùng.

## 9. Những sai lầm thường gặp

**Chỉ quote mà không validate.** Dấu nháy kép ngăn shell word splitting và glob expansion, nhưng không ngăn path traversal hoặc giá trị nghiệp vụ sai. Hãy kiểm tra allowlist, độ dài và phạm vi trước.

**Dùng denylist quá ngắn.** Chặn một vài ký tự như `;` hoặc `../` không chứng minh chuỗi còn lại an toàn. Hãy định nghĩa tập giá trị hợp lệ cho đúng mục đích.

**Dùng `eval` để tạo lệnh động.** Điều này khiến dữ liệu trở thành mã shell. Dùng `case` để chọn hành động và truyền từng đối số riêng biệt.

**Nhận đường dẫn tùy ý từ biến.** Dùng tên file cơ sở hoặc enum thư mục, ghép với root đã tin cậy. Với đường dẫn nhạy cảm, cần kiểm tra symlink và canonical path.

**Không kiểm tra chuỗi rỗng hoặc độ dài.** Một biến rỗng có thể khiến lệnh hoạt động trên thư mục hiện hành; một chuỗi quá dài có thể làm hỏng log, tham số hoặc dịch vụ downstream.

**In biến để debug.** Không dùng `echo "$SECRET"` hoặc in toàn bộ environment. Chỉ ghi tên biến, trạng thái hợp lệ/không hợp lệ và thông tin đã được làm sạch.

**Cho rằng masked variable là đã an toàn.** Masking giúp che một số giá trị trong log, nhưng không ngăn script độc hại gửi secret ra mạng hoặc mã hóa rồi in ra. Bảo vệ nguồn pipeline, quyền truy cập biến và môi trường triển khai.

**Kiểm tra sau khi đã dùng biến.** Validate phải diễn ra trước lệnh có tác động. Không tạo file, xóa thư mục, gọi API hoặc triển khai rồi mới xác nhận đầu vào hợp lệ.

## 10. Checklist trước khi dùng biến trong lệnh hoặc đường dẫn

- Biến có bắt buộc không? Nếu có, đã từ chối giá trị thiếu/rỗng chưa?
- Ai có thể đặt hoặc ghi đè biến trong pipeline này?
- Có thể dùng allowlist hoặc enum thay cho chuỗi tùy ý không?
- Đã kiểm tra kiểu, định dạng, độ dài và giới hạn số chưa?
- Nếu là tên file, đã từ chối separator, `.`/`..`, đường dẫn tuyệt đối và ký tự ngoài allowlist chưa?
- Nếu là đường dẫn, đã ghép với root đáng tin cậy và xem xét symlink chưa?
- Mọi biến đã được quote khi truyền vào shell chưa?
- Công cụ có hỗ trợ `--` để kết thúc options không?
- Có `eval`, nối chuỗi lệnh hoặc shell lồng nhau không? Nếu có, hãy thay bằng truyền đối số riêng.
- Log lỗi có đủ thông tin chẩn đoán mà không làm lộ secret không?
- Validation xảy ra trước mọi thao tác có tác động không?

## 11. Tình huống tự kiểm tra

**Tình huống 1:** Biến `DEPLOY_ENV` nhận giá trị `production; rm -rf build`. Script gọi `./deploy.sh --environment "$DEPLOY_ENV"`. Dấu nháy kép có khiến chuỗi thứ hai được thực thi thành lệnh riêng không?

**Trả lời:** Không. Trong trường hợp truyền trực tiếp như một đối số đã quote, shell không tách dấu chấm phẩy trong giá trị thành lệnh mới. Tuy nhiên, giá trị vẫn không hợp lệ về nghiệp vụ và cần bị từ chối bằng allowlist `staging|production`. Nếu đưa biến qua `eval`, rủi ro command injection sẽ xuất hiện.

**Tình huống 2:** `ARTIFACT_NAME` có giá trị `../../secrets/token`. Vì sao không nên ghép trực tiếp vào `CI_PROJECT_DIR/dist/$ARTIFACT_NAME`?

**Trả lời:** Các thành phần `..` cho phép đường dẫn thoát khỏi thư mục `dist`. Hãy chỉ nhận basename theo allowlist ký tự, từ chối `.`/`..` và separator, rồi ghép với thư mục gốc đáng tin cậy.

**Tình huống 3:** `RETRY_COUNT` nhận `five`. Có nên chạy `[ "$RETRY_COUNT" -le 10 ]` ngay không?

**Trả lời:** Không. Hãy xác nhận biến chỉ chứa chữ số trước khi thực hiện phép so sánh số, sau đó kiểm tra khoảng cho phép.

**Tình huống 4:** Một job nhận `OUTPUT_AREA=reports`. Nhóm chỉ muốn ghi file vào `reports` hoặc `release`. Cách kiểm tra nào phù hợp?

**Trả lời:** Dùng allowlist `case "$OUTPUT_AREA" in reports|release)` rồi ghép giá trị hợp lệ với `CI_PROJECT_DIR`. Không nhận đường dẫn tùy ý khi chỉ cần chọn giữa hai thư mục.

**Tình huống 5:** Một CI/CD variable đã được đánh dấu Masked. Có thể bỏ bước validation và in biến ra log để debug không?

**Trả lời:** Không. Masking không ngăn script sử dụng hoặc gửi secret ra ngoài, và không phải mọi dạng biến đổi đều được che. Hãy không in secret, kiểm soát ai có thể chạy pipeline và validate mọi đầu vào theo mục đích sử dụng.

## Kết luận

Mọi dữ liệu đi vào job đều cần được kiểm tra trước khi dùng trong lệnh hoặc đường dẫn. Hãy xác định hợp đồng đầu vào, từ chối giá trị thiếu hoặc ngoài allowlist, kiểm tra kiểu và giới hạn, sau đó quote biến và truyền từng đối số riêng biệt. Với đường dẫn, ưu tiên basename hoặc enum thư mục ghép với root đáng tin cậy; không dùng `eval` hoặc chuỗi lệnh động. Kết hợp validation với quyền pipeline, protected variables và protected environments để giảm lỗi cấu hình, ngăn command/argument injection và giữ thao tác file trong đúng phạm vi.
