# Rủi ro từ include, script tải về và image không được ghim nguồn

Pipeline GitLab CI/CD là mã thực thi có thể truy cập repository, CI/CD variables, package registry, cloud account và môi trường triển khai tùy cấu hình. Vì vậy, thay đổi trong file `.gitlab-ci.yml`, file cấu hình được include, script tải từ Internet hoặc container image có thể thay đổi toàn bộ hành vi pipeline. Nếu nguồn phụ thuộc bị thay thế mà nhóm không nhận ra, pipeline có thể chạy mã độc bằng quyền của Runner.

Rủi ro chuỗi cung ứng pipeline thường xuất hiện ở ba vị trí: cấu hình được include từ nguồn khác, script được tải trong lúc job chạy và image được tham chiếu bằng tag có thể thay đổi. Bài học này giúp nhận diện ranh giới tin cậy, cố định nguồn phụ thuộc, xác minh tính toàn vẹn và giới hạn quyền thực thi để một thay đổi ngoài dự kiến không thể dễ dàng lấy secrets hoặc tác động đến môi trường phát hành.

## 1. Vì sao include, script và image là ranh giới tin cậy?

Một pipeline có thể phụ thuộc vào nhiều thành phần bên ngoài repository:

- File YAML được include từ project khác, URL bên ngoài hoặc CI/CD component.
- Shell script, binary hoặc công cụ được tải từ URL trong `script`/`before_script`.
- Container image và service image được tải từ registry.
- Template, action hoặc package do nhóm khác phát hành.
- Runner image, helper image và công cụ cài thêm trong lúc job chạy.

Mỗi thành phần có thể thực thi lệnh hoặc thay đổi môi trường job. Một file YAML được include có thể thêm job, thay đổi `workflow`, khai báo biến, thay `default:image`, thêm `before_script` hoặc tạo trigger sang pipeline khác. Một script tải về có thể đọc biến môi trường và gửi credential ra ngoài. Một image không đáng tin cậy có thể chạy entrypoint trước lệnh `script` và truy cập dữ liệu mà job được phép đọc.

Do đó, câu hỏi bảo mật không chỉ là “URL có truy cập được không?” mà còn là:

1. Ai kiểm soát nội dung ở nguồn đó?
2. Phiên bản nào đang được sử dụng?
3. Nội dung có thể thay đổi mà không cần sửa repository hiện tại không?
4. Làm sao xác minh nội dung nhận được đúng với nội dung đã review?
5. Mã đó chạy với quyền nào và có thể đọc secrets nào?
6. Nếu nguồn bị xâm phạm, phạm vi ảnh hưởng tối đa là gì?

## 2. Hiểu các loại include trong GitLab CI/CD

GitLab hỗ trợ nhiều cách ghép cấu hình pipeline:

| Loại include | Nguồn cấu hình | Rủi ro cần kiểm soát |
| --- | --- | --- |
| `include:local` | File trong cùng repository và commit | Thay đổi file trong branch/MR có thể thay đổi hành vi pipeline |
| `include:project` | File từ repository GitLab khác | Branch hoặc tag được tham chiếu có thể di chuyển; quyền truy cập project ảnh hưởng khả năng lấy file |
| `include:remote` | URL HTTP(S) bên ngoài | Nội dung tại URL có thể bị thay đổi, chuyển hướng hoặc bị chiếm quyền kiểm soát |
| `include:template` | Template do GitLab cung cấp | Cần hiểu template và hành vi của phiên bản GitLab đang dùng |
| `include:component` | CI/CD component được publish | Phiên bản component và quy trình phát hành component phải đáng tin cậy |

Include không phải một sandbox. GitLab hợp nhất cấu hình được include vào cấu hình pipeline tổng thể. Cấu hình được include có thể thêm job và thiết lập toàn cục; cấu hình tại chỗ cũng có thể ghi đè một số giá trị khi trùng key. Vì vậy, một include được tin cậy có thể làm thay đổi những job hoặc hành vi khác trong pipeline.

Một include có thể tiếp tục include file khác. Khi review, cần kiểm tra cả chuỗi phụ thuộc lồng nhau, không chỉ dòng `include` đầu tiên trong `.gitlab-ci.yml`.

## 3. Rủi ro khi include từ branch hoặc tag có thể thay đổi

Ví dụ:

~~~yaml
include:
  - project: platform/ci-templates
    ref: main
    file: /templates/java-build.yml
~~~

Nếu `main` thay đổi, pipeline tiếp theo có thể nhận nội dung khác dù repository ứng dụng không có commit mới. Tag cũng có thể bị xóa và tạo lại nếu chính sách repository không bảo vệ tag. Đây là phụ thuộc có thể thay đổi theo thời gian.

Với cấu hình dùng chung từ project khác, hãy ưu tiên tham chiếu bất biến bằng full commit SHA:

~~~yaml
include:
  - project: platform/ci-templates
    ref: 8f3c2a1b4d5e6f708192a3b4c5d6e7f8091a2b3c
    file: /templates/java-build.yml
~~~

Full SHA giúp pipeline luôn lấy cùng một revision của file include. Nó không chứng minh revision đó an toàn; nhóm vẫn cần review mã nguồn, quyền maintain project template và quy trình phát hành.

Nếu buộc phải dùng tag phiên bản, bảo vệ tag phát hành bằng quyền tạo/xóa tag, quy trình review và chính sách không cho phép ghi đè phiên bản đã phát hành. Với template quan trọng, ghi lại commit SHA tương ứng trong tài liệu hoặc metadata release để có thể truy vết.

## 4. Rủi ro từ `include:remote`

`include:remote` lấy YAML qua URL. Nếu URL trỏ đến nhánh mặc định, tên file không có version hoặc endpoint có thể bị thay thế, pipeline có thể nhận cấu hình mới mà không có thay đổi trong repository ứng dụng.

Ví dụ có rủi ro:

~~~yaml
include:
  - remote: https://example.com/ci/shared-pipeline.yml
~~~

URL HTTPS bảo vệ kết nối đến máy chủ được xác thực theo TLS; nó không bảo đảm nội dung tại URL là phiên bản đã được review. Chủ sở hữu máy chủ, tài khoản lưu trữ, DNS, CDN hoặc quy trình deploy nội dung có thể bị xâm phạm.

Biện pháp kiểm soát:

- Ưu tiên `include:project` với commit SHA cố định khi nguồn có thể được lưu trong GitLab.
- Nếu dùng URL bên ngoài, dùng URL có version bất biến và quản lý quyền thay đổi nội dung tại máy chủ.
- Trên phiên bản GitLab hỗ trợ `include:remote:integrity`, khai báo SHA-256 của nội dung remote theo định dạng Subresource Integrity.
- Review nội dung YAML đã tải và mọi include lồng bên trong.
- Dùng CI Lint hoặc merged configuration view để kiểm tra cấu hình cuối cùng.
- Theo dõi thay đổi upstream và cập nhật dependency theo quy trình review có chủ đích.

Ví dụ cú pháp integrity:

~~~yaml
include:
  - remote: https://example.com/ci/releases/pipeline-v3.yml
    integrity: 'sha256-<base64-encoded-sha256>'
~~~

Giá trị `integrity` là SHA-256 của nội dung remote được mã hóa Base64 và có tiền tố `sha256-`. Phải tạo giá trị từ đúng bytes của file được include. Nếu nội dung thay đổi, hash không còn khớp và GitLab từ chối include. Tính năng này phụ thuộc phiên bản GitLab; hãy xác nhận phiên bản self-managed đang chạy hỗ trợ trường `integrity`.

Integrity phát hiện nội dung khác với digest đã pin, nhưng không tự đánh giá nội dung có an toàn hay không. Nếu người review chấp nhận một file độc hại rồi pin hash của nó, phép kiểm tra vẫn thành công.

## 5. Rủi ro khi include cấu hình có thể thay đổi hành vi job

Một file include có thể thêm hoặc thay đổi:

- `workflow:rules`, khiến pipeline được tạo trong những tình huống khác.
- `default:image`, `before_script` hoặc `after_script` áp dụng cho nhiều job.
- Job có quyền truy cập protected variables hoặc môi trường triển khai.
- `rules`, `needs`, `trigger` hoặc `environment` của job hiện có.
- Cache/artifact path, runner tags hoặc lệnh shell được thực thi.

Khi hai cấu hình khai báo cùng một job key, GitLab hợp nhất các cấu hình theo quy tắc merge của CI/CD. Không nên giả định file include là một thư viện chỉ thêm job độc lập. Hãy kiểm tra merged YAML để xem job cuối cùng thực thi lệnh gì, dùng image nào và nhận biến nào.

Ví dụ một template dùng chung có thể thêm `before_script`:

~~~yaml
default:
  before_script:
    - ./ci/prepare-environment.sh
~~~

Nếu script này được thay đổi trong project template, tất cả project đang include revision thay đổi có thể chạy lệnh mới. Với template có quyền truy cập secrets, thay đổi nhỏ trong `before_script` cũng có thể ảnh hưởng đến nhiều project.

Hãy coi thay đổi tại các file `.gitlab-ci.yml`, thư mục `.gitlab/ci/`, script được gọi từ pipeline và project template là thay đổi mã có ảnh hưởng bảo mật. Dùng CODEOWNERS, protected branch và required approval để yêu cầu người có trách nhiệm review các đường dẫn này.

## 6. Rủi ro từ script tải về trong lúc job chạy

Một mẫu nguy hiểm là tải script rồi thực thi trực tiếp:

~~~bash
curl -fsSL https://example.com/install.sh | bash
~~~

Mẫu này kết hợp tải và thực thi trong một lệnh. Người review khó kiểm tra chính xác bytes sẽ chạy; URL có thể trả nội dung khác giữa hai lần chạy; lỗi redirect hoặc nguồn bị xâm phạm có thể đưa mã không mong muốn vào job. Script được chạy với quyền của user đang thực thi Runner và có thể đọc environment variables mà job nhận được.

Các dạng tương tự cũng có rủi ro:

- `wget -qO- URL | sh`
- Tải binary từ URL không có version hoặc checksum.
- Tải script từ branch `main`/`master` rồi thực thi.
- Cài package không pin phiên bản trong lúc build.
- Chạy installer từ một registry hoặc package repository chưa được xác minh.

Không nên thực thi mã tải về trước khi biết nội dung và nguồn gốc. Nếu cần dùng script ngoài repository, hãy tải về thành file, xác minh nguồn và digest/chữ ký, sau đó mới thực thi file đã xác minh.

## 7. Mẫu tải script an toàn hơn

Một quy trình cơ bản:

1. Chọn URL có phiên bản cụ thể và giao thức HTTPS.
2. Tải file vào đường dẫn tạm, không pipe trực tiếp sang shell.
3. Dùng checksum kỳ vọng lấy từ kênh phát hành đáng tin cậy.
4. So sánh checksum trước khi chạy.
5. Thực thi đúng file đã xác minh.
6. Giới hạn quyền user và secrets có mặt trong job.

Ví dụ:

~~~bash
set -eu

SCRIPT_URL="https://downloads.example.com/tools/release-2.4.1/deploy.sh"
EXPECTED_SHA256="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

curl --fail --show-error --location \
  --proto '=https' --tlsv1.2 \
  --connect-timeout 10 --max-time 60 \
  --output deploy.sh \
  "$SCRIPT_URL"

printf '%s  %s\n' "$EXPECTED_SHA256" deploy.sh | sha256sum --check -
chmod 500 deploy.sh
./deploy.sh
~~~

`EXPECTED_SHA256` trong ví dụ chỉ là chuỗi minh họa; thay bằng digest thực lấy từ release metadata hoặc kênh phân phối độc lập đã được xác minh. Không tải script và checksum từ cùng một endpoint không đáng tin cậy rồi coi đó là xác minh nguồn gốc, vì kẻ tấn công có thể thay cả hai.

Checksum xác nhận nội dung đúng với digest kỳ vọng. Nếu cần chứng minh ai đã phát hành file, xác minh chữ ký số bằng public key hoặc identity được tin cậy độc lập. Giữ nguyên file đã xác minh để thực thi; không tải lại URL lần thứ hai sau bước kiểm tra vì bytes có thể thay đổi.

## 8. Xác minh checksum và chữ ký khác nhau thế nào?

| Cơ chế | Xác nhận | Không tự xác nhận |
| --- | --- | --- |
| HTTPS/TLS | Kết nối đến máy chủ có certificate hợp lệ theo trust store | File được chủ sở hữu mong đợi phát hành hoặc không độc hại |
| SHA-256 checksum | File có cùng nội dung với digest kỳ vọng | Ai tạo digest hoặc ai phát hành file |
| Chữ ký số | Nội dung được ký bởi private key/identity tương ứng với trust policy | Nội dung không có lỗi hoặc không chứa hành vi nguy hiểm |
| Pin commit SHA | Include lấy đúng revision của repository | Revision đó đã được review hoặc an toàn |
| Pin image digest | Registry trả đúng image manifest/content được tham chiếu | Image không có lỗ hổng hoặc mã độc |

Digest kỳ vọng và public key cần đến từ kênh có độ tin cậy phù hợp. Nếu cùng một tài khoản hoặc endpoint bị xâm phạm có thể thay cả file và thông tin xác minh, cơ chế xác minh không còn độc lập.

## 9. Rủi ro từ container image không được ghim nguồn

Một khai báo như:

~~~yaml
image: node:latest
~~~

không cố định image theo thời gian. Tag `latest` có thể trỏ sang image khác khi nhà phát hành cập nhật. Các tag phiên bản như `node:22` cũng có thể được cập nhật để nhận bản vá hoặc thay đổi build. Vì vậy, hai pipeline chạy cùng commit ở hai thời điểm có thể nhận bytes khác nhau.

Image có thể chứa:

- Entrypoint hoặc shell script chạy trước lệnh `script`.
- Binary, package manager và thư viện có lỗ hổng.
- Công cụ đã bị thay thế hoặc thêm mã độc.
- User mặc định có quyền cao.
- CA certificate, SSH client hoặc công cụ có thể đọc dữ liệu trong job.

Pin image bằng digest để cố định nội dung:

~~~yaml
build:
  image: node:22.12.0-alpine3.20@sha256:<image-manifest-digest>
  script:
    - npm ci
    - npm test
~~~

Thay `<image-manifest-digest>` bằng digest thực được lấy từ registry và xác minh theo quy trình phát hành. Với multi-platform image, digest có thể tham chiếu manifest list/index; kiểm tra kiến trúc Runner và platform image thực tế để tránh khác biệt ngoài dự kiến.

Áp dụng cùng nguyên tắc cho:

- `default:image`.
- `image` ở từng job.
- `services` như PostgreSQL, Redis hoặc Docker-in-Docker.
- Image dùng trong job scan, deploy hoặc release.
- Image của các job trong child/downstream pipeline.

## 10. Digest pinning không thay thế quản lý bản vá

Pin digest giúp tái lập và ngăn tag tự đổi nội dung, nhưng nó cũng giữ nguyên cả lỗ hổng đã biết nếu nhóm không cập nhật. Cần có quy trình theo dõi image mới, đánh giá CVE, nâng digest, chạy test và phát hành thay đổi có review.

Một chu trình quản lý image nên gồm:

1. Chọn registry và nhà phát hành được tin cậy.
2. Lấy digest từ manifest chính thức hoặc registry nội bộ đã đồng bộ.
3. Kiểm tra provenance/signature nếu nhà phát hành cung cấp.
4. Quét image theo chính sách tổ chức.
5. Ghim digest trong cấu hình pipeline.
6. Định kỳ tạo thay đổi cập nhật digest có kiểm thử và review.
7. Ghi nhận image digest trong build/release metadata.

Không tự động thay digest production chỉ vì có tag mới. Cũng không giữ digest cũ vô thời hạn; cần lịch cập nhật và xử lý lỗ hổng nghiêm trọng có ưu tiên.

## 11. Rủi ro từ image và Runner kết hợp với secrets

Image và script chạy trong job có thể đọc biến môi trường mà GitLab cung cấp cho job. Nếu job nhận deploy token, cloud credential hoặc signing key, mọi mã thực thi trong job có khả năng truy cập các giá trị đó tùy cách credential được cấp.

Các biện pháp giảm thiểu:

- Không cấp production secrets cho job chạy trên mã nguồn hoặc include chưa được tin cậy.
- Dùng protected variables chỉ trên protected refs và kiểm soát quyền chạy pipeline.
- Chỉ lấy secret trong job thực sự cần dùng; không đặt secret ở global variables.
- Dùng external secrets/OIDC hoặc credential ngắn hạn thay cho access key dài hạn.
- Giới hạn scope của token, ví dụ chỉ đọc một package hoặc chỉ deploy vào một môi trường.
- Không truyền secrets sang child/multi-project pipeline nếu không có yêu cầu và kiểm soát rõ.
- Không bật debug trace trong job có secrets nếu chưa đánh giá nguy cơ lộ biến.
- Không in toàn bộ environment, command header hoặc nội dung file credential vào log.

Masked variables giúp che một số giá trị trong log, nhưng không ngăn mã độc đọc và gửi giá trị đó qua mạng. Masking là biện pháp giảm lộ vô ý, không phải sandbox.

## 12. Bảo vệ Runner khỏi mã pipeline không đáng tin cậy

Runner là nơi mã job thực sự chạy. Nếu nhiều project hoặc pipeline không cùng mức tin cậy dùng chung Runner, một job có thể tìm cách truy cập file, process, Docker socket hoặc credential còn lại trên host tùy executor và cấu hình.

Nguyên tắc vận hành:

- Dùng Runner riêng cho workload nhạy cảm hoặc project có mức tin cậy khác nhau.
- Ưu tiên Runner ephemeral/isolated cho job chạy mã từ merge request hoặc fork.
- Tránh Shell executor dùng chung cho mã không đáng tin cậy vì job có thể chạy trực tiếp trên host.
- Không mount Docker socket hoặc bật privileged mode nếu job không thực sự cần.
- Nếu cần Docker-in-Docker, giới hạn Runner và quyền sử dụng; pin image service và đánh giá cấu hình privileged.
- Giới hạn network egress để job chỉ truy cập các registry, package host và API cần thiết.
- Xóa workspace và credential tạm sau job; không tái sử dụng dữ liệu nhạy cảm giữa các job không cùng trust boundary.
- Dùng runner tags để định tuyến, nhưng không xem tag là cơ chế phân quyền độc lập.

Với Kubernetes executor, cần kiểm soát service account, namespace, RBAC, network policy, pod security context và quyền mount. Một pod job có thể bị cô lập tốt hơn host dùng chung, nhưng cấu hình quyền quá rộng vẫn có thể cho phép job truy cập cluster.

## 13. Bảo vệ file pipeline và quy trình review

File pipeline là mã có thể thực thi. Các đường dẫn sau nên được đưa vào phạm vi review bảo mật:

- `.gitlab-ci.yml` và các file YAML được include cục bộ.
- Thư mục `.gitlab/ci/` hoặc thư mục chứa script được gọi bởi job.
- Script cài đặt, deploy, release và cleanup.
- File quản lý image digest, dependency version và checksum.
- Project lưu CI template hoặc CI/CD component được nhiều project sử dụng.

Nên cấu hình CODEOWNERS cho các đường dẫn này và yêu cầu approval từ maintainer có hiểu biết về pipeline/security. Bảo vệ branch phát hành và tag template; hạn chế quyền push trực tiếp; bật review cho thay đổi include, runner tags, protected environments và secrets.

Khi review merge request, không chỉ đọc diff của `.gitlab-ci.yml`. Mở merged configuration để kiểm tra toàn bộ cấu hình sau include, tìm nested include và xem job cuối cùng có thay đổi `image`, `script`, `before_script`, `rules`, `trigger`, `environment` hoặc runner tags không.

## 14. Ví dụ cấu hình pipeline với dependency được ghim nguồn

Ví dụ sau minh họa include từ project nội bộ bằng commit SHA, image được pin bằng digest và script cài đặt được xác minh checksum trước khi chạy:

~~~yaml
include:
  - project: platform/ci-templates
    ref: 8f3c2a1b4d5e6f708192a3b4c5d6e7f8091a2b3c
    file: /templates/base-java.yml

stages:
  - verify

verify-release-tool:
  stage: verify
  image: eclipse-temurin:17-jdk@sha256:<verified-image-digest>
  variables:
    GIT_STRATEGY: fetch
  script:
    - |
      set -eu
      TOOL_URL="https://downloads.example.com/release-tool/2.4.1/release-tool.sh"
      TOOL_SHA256="<verified-sha256>"
      curl --fail --show-error --location \
        --proto '=https' --tlsv1.2 \
        --output release-tool.sh "$TOOL_URL"
      printf '%s  %s\n' "$TOOL_SHA256" release-tool.sh | sha256sum --check -
      chmod 500 release-tool.sh
      ./release-tool.sh --version
    - ./gradlew --no-daemon test
  rules:
    - if: '$CI_COMMIT_BRANCH'
~~~

Các giá trị `<verified-image-digest>` và `<verified-sha256>` là placeholder, phải thay bằng digest thực đã xác minh trước khi sử dụng. Template nội bộ cũng cần được review và commit SHA phải thuộc revision đã phê duyệt. Job này chỉ minh họa kiểm tra công cụ; không cấp production credential cho job chỉ nhằm xác minh dependency.

Nếu GitLab instance hỗ trợ `include:remote:integrity`, có thể dùng URL remote với integrity pin thay cho include từ project. Khi đó cần tính hash đúng bytes và review nội dung remote trước khi commit.

## 15. Kiểm tra cấu hình đã hợp nhất và nguồn phụ thuộc

Trước khi merge thay đổi pipeline:

1. Chạy CI Lint để phát hiện lỗi cú pháp và lỗi cấu hình.
2. Xem merged YAML/configuration để thấy kết quả sau khi include được hợp nhất.
3. Liệt kê mọi include trực tiếp và lồng nhau; xác định owner, ref và khả năng thay đổi.
4. Kiểm tra URL script tải về, version, checksum/signature và redirect.
5. Kiểm tra image cùng service image đã pin digest chưa.
6. Xác nhận Runner/executor, privileged mode, Docker socket và network egress.
7. Xác nhận job nào nhận secrets và vì sao job đó đáng tin cậy.
8. Chạy pipeline thử nghiệm với quyền thấp trước khi cấp quyền release.

CI Lint xác nhận cấu hình hợp lệ theo parser và quy tắc GitLab; nó không chứng minh nội dung include, script hoặc image an toàn. Review bảo mật vẫn cần kiểm tra nguồn, quyền và nội dung thực thi.

## 16. Ứng phó khi nguồn include, script hoặc image bị xâm phạm

Nếu phát hiện một dependency pipeline có dấu hiệu bị thay thế:

1. Dừng pipeline/release liên quan và ngăn các pipeline mới tiếp tục dùng nguồn bị ảnh hưởng.
2. Ghim include về revision đã xác minh hoặc gỡ dependency khỏi cấu hình.
3. Thay script tải về bằng bản đã xác minh; không chạy lại URL đáng ngờ.
4. Thay image digest bằng một image đã được xác minh từ nguồn tin cậy.
5. Xác định các pipeline, job, project và environment đã sử dụng dependency trong khoảng thời gian bị ảnh hưởng.
6. Kiểm tra job logs, network egress, artifact, release metadata và audit events để xác định hành vi.
7. Thu hồi/rotate token, deploy credential, cloud key hoặc signing credential mà job có thể đã đọc.
8. Rebuild và phát hành lại từ nguồn sạch; lưu bằng chứng và ghi nhận incident.

Không chỉ sửa tag hoặc URL rồi coi sự cố đã kết thúc. Nếu mã độc đã chạy trong job có secrets, cần đánh giá credential như đã bị lộ và rotate theo quy trình tổ chức.

## 17. Bảng kiểm nhanh

| Hạng mục | Câu hỏi kiểm tra |
| --- | --- |
| Include từ project | Đã pin full commit SHA và review project nguồn chưa? |
| Include remote | URL có version bất biến và integrity SHA-256 nếu được hỗ trợ chưa? |
| Include component | Phiên bản component có được bảo vệ và quy trình phát hành được review chưa? |
| Nested include | Đã kiểm tra toàn bộ include lồng nhau chưa? |
| Merged configuration | Đã xem cấu hình cuối cùng và các job bị merge/override chưa? |
| Downloaded scripts | Có tải thành file, xác minh digest/chữ ký rồi mới thực thi không? |
| Container image | `image` và `services` có pin digest chưa? |
| Runner | Job có chạy trên Runner đúng trust boundary, không có quyền thừa không? |
| Secrets | Chỉ job đáng tin cậy mới nhận credential cần thiết chưa? |
| Review | Thay đổi pipeline/template có CODEOWNERS và approval phù hợp chưa? |
| Recovery | Có thể xác định pipeline bị ảnh hưởng và rotate credential không? |

## 18. Thực hành

Tạo một project lab chứa `.gitlab-ci.yml` và một project riêng chứa CI template. Đầu tiên, include template theo branch `main`, chạy pipeline hai lần sau khi thay đổi template và quan sát cấu hình có thể đổi dù project ứng dụng không đổi. Sau đó pin include bằng full commit SHA, sửa branch template và xác nhận pipeline vẫn dùng revision đã pin.

Tạo một file script lab trên máy chủ tải thử nghiệm. Tải file về bằng `curl`, tính SHA-256 và lưu digest kỳ vọng từ kênh độc lập. Cố ý thay nội dung script nhưng giữ nguyên digest; xác nhận bước `sha256sum --check` thất bại và script không được thực thi. Không sử dụng script có quyền truy cập credential thật trong bài thực hành.

Tiếp theo, dùng một image lab có tag thay đổi và quan sát digest của image qua hai lần pull. Pin image theo digest rồi xác nhận cùng một nội dung được sử dụng. Lặp lại với một service image để kiểm tra cả `services`.

Cuối cùng, mở merged configuration, liệt kê nested include, kiểm tra Runner tags và xác nhận job thử nghiệm không nhận protected variables hoặc quyền triển khai. Ghi lại nguồn, ref/digest, kết quả integrity check, quyền Runner và những thay đổi cần approval trước khi đưa cấu hình vào pipeline phát hành.

## Tài liệu tham khảo

- [GitLab Docs: CI/CD YAML syntax — include](https://docs.gitlab.com/ci/yaml/#include)
- [GitLab Docs: CI/CD components](https://docs.gitlab.com/ci/components/)
- [GitLab Docs: CI/CD configuration and merged YAML](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab Docs: Secure your CI/CD](https://docs.gitlab.com/ci/pipeline_security/)
- [GitLab Docs: Docker image configuration](https://docs.gitlab.com/ci/docker/using_docker_images/)
- [GitLab Docs: Runner security](https://docs.gitlab.com/runner/security/)
- [Docker Docs: Image digests](https://docs.docker.com/dhi/core-concepts/digests/)
