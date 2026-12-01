# Biến theo phạm vi môi trường và thông tin xác thực triển khai

Một ứng dụng thường được triển khai qua nhiều môi trường như development, testing, staging và production. Các môi trường có thể dùng cùng một quy trình nhưng khác địa chỉ máy chủ, tên namespace, tài khoản triển khai, chứng thư hoặc thông tin truy cập cloud. Nếu đặt tất cả giá trị trong .gitlab-ci.yml, cấu hình dễ làm lộ thông tin nhạy cảm và khiến một job vô tình dùng nhầm credentials của môi trường khác.

GitLab CI/CD cho phép khai báo CI/CD variables với environment scope. Mỗi biến chỉ được cung cấp cho job gắn với environment có tên khớp phạm vi đã cấu hình. Kết hợp environment-scoped variables với protected variables, file variables, protected environments và cơ chế cấp credentials ngắn hạn, nhóm có thể giữ cùng một pipeline nhưng tách cấu hình và quyền truy cập theo môi trường.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Môi trường triển khai, người học sẽ khai báo environment, gắn biến theo phạm vi môi trường, quản lý thông tin xác thực triển khai và kiểm soát job có quyền phát hành lên từng môi trường.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của environment và environment scope trong GitLab CI/CD.
- Khai báo environment cho job triển khai bằng environment:name.
- Cấu hình biến có cùng tên nhưng giá trị khác nhau theo development, staging và production.
- Phân biệt environment-scoped variables, protected variables và protected environments.
- Sử dụng file-type variables cho SSH key, certificate hoặc file cấu hình.
- Chọn CI/CD variables, secret manager hoặc OIDC tùy loại credentials.
- Giới hạn quyền deploy theo branch, tag, người dùng và môi trường.
- Tránh lộ secrets qua log, artifact, cache, Docker image và mã nguồn không tin cậy.

## Environment trong GitLab CI/CD

Environment đại diện cho một đích triển khai mà GitLab theo dõi. Một job khai báo environment:name để GitLab biết job đang triển khai hoặc thao tác với môi trường nào. GitLab có thể hiển thị lịch sử deployment, trạng thái và liên kết của môi trường trong giao diện Deployments/Environments.

Ví dụ:

~~~yaml
deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy.sh staging
  environment:
    name: staging
    deployment_tier: staging
~~~

Job này gắn deployment với environment có tên staging. deployment_tier phân loại mục đích môi trường, ví dụ development, testing, staging, production hoặc other. Tier giúp GitLab và các tích hợp nhận biết loại môi trường; nó không tự cấp quyền hoặc chọn credentials.

Tên environment là khóa quan trọng để ghép với environment scope của variables. Nếu job khai báo environment:name là staging nhưng biến được cấu hình với scope production, biến production sẽ không được cấp cho job staging chỉ vì hai biến có cùng tên.

### Môi trường tĩnh và môi trường động

Môi trường tĩnh thường có tên ổn định như development, staging và production. Môi trường động thường được tạo theo branch hoặc merge request, ví dụ review/feature-login hoặc review/merge-request-42.

Ví dụ tạo review environment theo branch:

~~~yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_COMMIT_REF_SLUG"
  environment:
    name: "review/$CI_COMMIT_REF_SLUG"
    deployment_tier: development
    on_stop: stop_review
    auto_stop_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stop_review:
  stage: deploy
  script:
    - ./ci/remove-review.sh "$CI_COMMIT_REF_SLUG"
  environment:
    name: "review/$CI_COMMIT_REF_SLUG"
    action: stop
  when: manual
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

on_stop liên kết deployment job với job dừng môi trường. auto_stop_in đặt khoảng thời gian tự động hết hạn cho review environment theo khả năng và cấu hình GitLab instance. Job dừng dùng cùng environment name và action: stop để GitLab ghi nhận hành động dừng. Trong pipeline thực tế, cần bảo đảm job stop có thể truy cập đúng tài nguyên review và có quy tắc chạy phù hợp.

## Environment scope của CI/CD variables

Environment scope giới hạn nơi một CI/CD variable được cung cấp. Scope được cấu hình trong GitLab UI tại Settings > CI/CD > Variables hoặc qua API quản lý variables. Nó không phải một trường được viết trực tiếp bên trong job YAML.

Các phạm vi thường gặp:

| Environment scope | Job có environment name khớp | Ví dụ sử dụng |
|---|---|---|
| * | Mọi environment | Cấu hình chung không nhạy cảm |
| development | Environment development | Host hoặc namespace development |
| staging | Environment staging | Host hoặc tài khoản staging |
| production | Environment production | Credentials production |
| review/* | Các environment bắt đầu bằng review/ | Endpoint hoặc cấu hình review app |

Scope * là phạm vi mặc định thường dùng khi không cần giới hạn theo environment. Scope cụ thể hoặc wildcard giúp một biến chỉ xuất hiện ở những job triển khai phù hợp. Với môi trường động, pattern như review/* có thể bao phủ nhiều tên review khác nhau.

### Dùng cùng một tên biến cho nhiều môi trường

Giả sử script triển khai luôn đọc DEPLOY_HOST. Có thể tạo ba CI/CD variables cùng tên nhưng khác environment scope:

| Key | Value ví dụ | Environment scope |
|---|---|---|
| DEPLOY_HOST | dev.example.internal | development |
| DEPLOY_HOST | staging.example.internal | staging |
| DEPLOY_HOST | prod.example.internal | production |

Job không cần đổi tên biến theo môi trường:

~~~yaml
deploy:
  stage: deploy
  script:
    - ./ci/deploy.sh "$DEPLOY_HOST"
  environment:
    name: staging
    deployment_tier: staging
~~~

Khi job gắn với environment staging, GitLab cung cấp giá trị DEPLOY_HOST có scope tương ứng. Khi triển khai production, job khai báo environment production và nhận giá trị trong scope production.

Điều này giúp script có một giao diện ổn định. Cần giữ các key nhất quán giữa các môi trường và kiểm tra giá trị đã được thiết lập cho mọi scope cần dùng. Nếu thiếu biến ở scope tương ứng, job có thể nhận giá trị rỗng hoặc một biến khác có phạm vi rộng hơn tùy cấu hình; không nên để pipeline âm thầm triển khai với giá trị mặc định không an toàn.

### Environment scope cần khớp tên environment

Scope được so khớp với tên environment mà job khai báo, không phải tên stage hoặc tên job. Ví dụ:

- stage deploy không tự làm biến scope production xuất hiện.
- Job tên deploy_production nhưng không có environment:name là production không tự nhận biến scope production.
- Environment review/feature-a có thể khớp scope review/*.
- Environment staging/eu không khớp scope staging nếu scope không được thiết kế để bao phủ tên đó.

Đặt quy ước tên environment thống nhất trước khi tạo variables. Khi đổi tên environment, rà soát lại tất cả environment-scoped variables và job liên quan.

### Giới hạn khi dùng environment-scoped variables

Environment-scoped variables được cung cấp cho job gắn với environment tương ứng. Chúng không phù hợp để điều khiển việc tạo pipeline hoặc quyết định rules ở giai đoạn tạo pipeline, vì các biến này không có sẵn trong quá trình GitLab đánh giá cấu hình pipeline. Không dùng biến scope để viết điều kiện như:

~~~yaml
deploy:
  rules:
    - if: '$PRODUCTION_DEPLOY_ALLOWED == "true"'
  environment:
    name: production
  script:
    - ./ci/deploy.sh
~~~

Nếu PRODUCTION_DEPLOY_ALLOWED chỉ được khai báo với scope production, không dựa vào nó để quyết định rule có tạo job hay không. Dùng rules dựa trên predefined variables như branch, tag và pipeline source; sau đó dùng environment-scoped variable bên trong job để cấu hình kết nối. Quyền production nên được kiểm soát thêm bằng protected environment và quyền người dùng.

## Protected variables và protected environments

Hai tính năng này bảo vệ hai lớp khác nhau:

| Cơ chế | Bảo vệ điều gì? | Cách hoạt động |
|---|---|---|
| Environment scope | Job nào nhận được biến | Chỉ cấp biến cho environment name khớp scope |
| Protected variable | Ref nào có thể nhận biến | Chỉ cấp biến cho pipeline chạy trên protected branch/tag theo cấu hình GitLab |
| Protected environment | Ai có thể triển khai vào môi trường | Giới hạn quyền deploy và có thể yêu cầu approvals theo cấu hình |
| Masked/hidden variable | Hiển thị giá trị trong log/giao diện | Giảm nguy cơ vô tình lộ giá trị, nhưng không ngăn mã job đọc secret |

Ví dụ, PROD_DEPLOY_TOKEN có thể được đặt environment scope production và bật Protect variable. Khi đó, job phải gắn với environment production và pipeline phải chạy trên ref đủ điều kiện được bảo vệ để nhận biến theo chính sách của GitLab.

Protected environment được cấu hình riêng cho environment, chẳng hạn production. Người dùng hoặc nhóm được phép deploy có thể bị giới hạn; deployment approvals có thể yêu cầu một hoặc nhiều người phê duyệt trước khi job thực thi. Protected variables không thay thế protected environments: một biến được bảo vệ không tự giới hạn ai có quyền bấm nút deploy, còn protected environment không tự che mọi biến mà job có thể đọc.

Không giả định merge request pipeline luôn được cấp protected variables. Việc có cấp biến trong một số loại MR pipeline hay không còn phụ thuộc điều kiện protected source/target branch, quyền người dùng và cài đặt bảo mật của project. Đối với mã nguồn từ fork hoặc contributor chưa tin cậy, không cấp credentials có thể ghi vào production.

## Lưu thông tin xác thực trong CI/CD variables

CI/CD variables phù hợp với giá trị cấu hình và một số credentials có vòng đời quản lý rõ ràng. Ví dụ:

- Hostname, username hoặc tên project/namespace.
- Access token có scope giới hạn và thời hạn ngắn.
- Password dùng cho một dịch vụ triển khai khi chưa có cơ chế cấp token động.
- Fingerprint hoặc đường dẫn đến chứng thư được quản lý riêng.

Không đặt giá trị secret trực tiếp trong .gitlab-ci.yml, file .env được commit hoặc script. Tạo variable trong Settings > CI/CD > Variables, giới hạn environment scope và bật các thuộc tính bảo vệ phù hợp:

- Masked: GitLab cố gắng che giá trị trong job log khi đáp ứng điều kiện masking. Masking không ngăn script đọc hoặc gửi giá trị ra ngoài.
- Hidden: Ẩn giá trị sau khi tạo nếu GitLab instance hỗ trợ và variable đáp ứng yêu cầu. Hidden không thay thế giới hạn quyền truy cập.
- Protected: Chỉ cung cấp biến cho pipeline chạy trên protected branch/tag theo chính sách.
- Environment scope: Giới hạn job theo tên environment.
- Type: Chọn Variable hoặc File theo cách chương trình cần sử dụng dữ liệu.

Các thuộc tính này có thể kết hợp. Ví dụ token production có thể là variable type, masked, protected và scope production.

### File-type variables

Một số credentials là nội dung file thay vì chuỗi đơn, chẳng hạn SSH private key, certificate, kubeconfig hoặc file cấu hình cloud. Với variable type File, GitLab ghi nội dung vào một file tạm trong môi trường job và đặt giá trị biến thành đường dẫn đến file đó.

Ví dụ cấu hình trong GitLab:

| Key | Type | Environment scope | Mục đích |
|---|---|---|---|
| SSH_PRIVATE_KEY | File | staging | Private key để kết nối máy staging |
| SSH_KNOWN_HOSTS | File | staging | Danh sách host key đã xác minh |
| SSH_PRIVATE_KEY | File | production | Private key riêng cho production |
| SSH_KNOWN_HOSTS | File | production | Host key đã xác minh cho production |

Job có thể sử dụng đường dẫn do biến cung cấp:

~~~yaml
deploy_staging:
  stage: deploy
  image: alpine:3.20
  environment:
    name: staging
    deployment_tier: staging
  before_script:
    - apk add --no-cache openssh-client
    - chmod 400 "$SSH_PRIVATE_KEY"
    - mkdir -p "$HOME/.ssh"
    - cp "$SSH_KNOWN_HOSTS" "$HOME/.ssh/known_hosts"
    - chmod 600 "$HOME/.ssh/known_hosts"
  script:
    - >
      ssh -i "$SSH_PRIVATE_KEY"
      "$DEPLOY_USER@$DEPLOY_HOST"
      "deploy-release $RELEASE_VERSION"
~~~

Trong ví dụ, SSH_PRIVATE_KEY và SSH_KNOWN_HOSTS là đường dẫn file tạm. Không dùng echo "$SSH_PRIVATE_KEY" vì giá trị biến không phải nội dung private key mà là tên file. Không in nội dung file hoặc bật shell tracing (set -x) trong bước xử lý credentials.

known_hosts nên chứa host key đã được xác minh qua kênh tin cậy. Không tải host key không kiểm chứng ngay trong job rồi tin tưởng kết nối, vì điều đó làm mất khả năng xác thực máy chủ và có thể mở đường cho tấn công trung gian.

## Dùng secret manager và OIDC

Với credentials có quyền cao hoặc cần luân chuyển thường xuyên, lưu token dài hạn trong CI/CD variables có thể tạo gánh nặng vận hành. Nếu dịch vụ đích hỗ trợ workload identity, có thể dùng GitLab ID token để xác thực OIDC và đổi token ngắn hạn theo job.

Ví dụ khung cấu hình cấp ID token:

~~~yaml
deploy_production:
  stage: deploy
  image: alpine:3.20
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://identity.example.com
  environment:
    name: production
    deployment_tier: production
  script:
    - ./ci/exchange-oidc-token.sh "$CLOUD_ID_TOKEN"
    - ./ci/deploy-production.sh
~~~

Job nhận JWT trong biến CLOUD_ID_TOKEN. Dịch vụ identity kiểm tra chữ ký, issuer, audience, subject và các claims phù hợp với trust policy; nếu hợp lệ, dịch vụ cấp credentials tạm thời cho job. Endpoint, audience và trust policy phải được cấu hình đồng bộ ở phía nhà cung cấp cloud hoặc secret manager.

Không ghi ID token hoặc token tạm thời ra log, artifact hay cache. Giới hạn audience và subject theo project, ref, environment hoặc điều kiện mà nhà cung cấp hỗ trợ. Không chấp nhận mọi token có cùng issuer nếu workload khác có thể lấy token với quyền rộng hơn.

Nếu dùng external secrets integration, job khai báo yêu cầu lấy secret theo provider và danh tính được cấp. Chỉ truy xuất đúng secret cần cho deployment, giữ thời hạn credentials ngắn và không lưu bản sao lâu dài vào workspace.

## Tách credentials theo môi trường

Không tái sử dụng cùng một tài khoản quản trị cho development, staging và production. Mỗi môi trường nên có danh tính và quyền tối thiểu riêng:

| Môi trường | Danh tính triển khai | Quyền gợi ý |
|---|---|---|
| Development | ci-deploy-dev | Chỉ cập nhật tài nguyên development |
| Staging | ci-deploy-staging | Chỉ triển khai vào staging và đọc log cần thiết |
| Production | ci-deploy-prod hoặc OIDC role riêng | Chỉ cập nhật tài nguyên production đã định, có audit và approval |

Tách credentials giúp giới hạn tác động khi token bị lộ. Token staging không nên có quyền truy cập production. Credentials production không nên được cung cấp cho job kiểm thử, lint hoặc pipeline từ fork.

Nếu một project có nhiều nhóm triển khai, có thể quản lý variables ở group hoặc project theo mô hình sở hữu. Kiểm tra kế thừa và phạm vi variable để bảo đảm project con không nhận credentials vượt quá nhu cầu.

## Ví dụ pipeline triển khai nhiều môi trường

Một pipeline có thể dùng cùng script và biến key cho staging và production. Giá trị thực tế được chọn theo environment scope đã cấu hình trong GitLab:

~~~yaml
stages:
  - test
  - deploy

unit_test:
  stage: test
  script:
    - ./ci/test.sh

deploy_staging:
  stage: deploy
  environment:
    name: staging
    deployment_tier: staging
  script:
    - ./ci/deploy.sh "$DEPLOY_HOST" "$DEPLOY_USER"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  environment:
    name: production
    deployment_tier: production
  script:
    - ./ci/deploy.sh "$DEPLOY_HOST" "$DEPLOY_USER"
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - when: never
  resource_group: production
~~~

Trong GitLab Settings, cấu hình DEPLOY_HOST, DEPLOY_USER và credentials tương ứng với các environment scope staging và production. Job staging chỉ nhận bộ giá trị staging; job production nhận bộ giá trị production. resource_group: production tuần tự hóa các deployment production trong cùng project để tránh hai job cùng thay đổi môi trường đồng thời.

Ví dụ này chỉ minh họa điều kiện branch/tag. Để triển khai production an toàn, cần bảo vệ tag phát hành, giới hạn quyền deploy trên protected environment và bật approval nếu quy trình yêu cầu. when: manual tạo thao tác thủ công nhưng tự nó không bảo đảm người bấm nút có thẩm quyền production.

## Kiểm soát điều kiện và quyền deploy

Một deployment job nên được kiểm soát ở nhiều lớp:

1. **Pipeline rules:** chỉ tạo job trên branch, tag hoặc pipeline source được phép.
2. **Protected refs:** giới hạn ai có thể push hoặc tạo tag dùng để phát hành.
3. **Environment scope:** chỉ cấp biến phù hợp cho environment của job.
4. **Protected variables:** giới hạn credentials cho protected refs.
5. **Protected environments:** giới hạn người được phép deploy và yêu cầu approval nếu cần.
6. **Runner:** dùng runner chuyên dụng hoặc runner có mức tin cậy phù hợp với credentials mà job nhận.
7. **Secret manager/OIDC:** cấp quyền ngắn hạn và giới hạn theo claims của workload.
8. **Audit:** ghi lại commit, pipeline, người triển khai, environment và phiên bản artifact.

Không coi rules là ranh giới bảo mật duy nhất. Mã trong job có thể thay đổi cùng repository và có thể đọc mọi biến được cấp cho job. Quyền phải được kiểm soát ở project, protected refs, environment, Runner và hệ thống đích.

## Rủi ro thường gặp và cách phòng tránh

### Environment name không khớp scope

Job khai báo environment:name là prod nhưng variable có scope production, nên biến không được cấp như mong đợi. Chuẩn hóa tên environment và kiểm tra wildcard scope trước khi triển khai.

### Biến production có scope *

Credential production đặt scope * có thể được cấp cho nhiều job không cần quyền production. Đổi sang scope production, bật protected và kiểm tra nơi biến được kế thừa.

### Dùng environment-scoped variable trong rules

Environment-scoped variables không có sẵn ở giai đoạn GitLab đánh giá rules. Dùng predefined variables để chọn job; dùng environment scope để cấp cấu hình khi job chạy.

### Chỉ bật masked và nghĩ rằng secret đã an toàn

Masking chỉ giảm khả năng lộ vô tình trong log. Script độc hại vẫn có thể đọc và gửi secret ra ngoài. Không cấp credentials nhạy cảm cho pipeline từ mã nguồn không tin cậy; giới hạn Runner và quyền của token.

### Dùng cùng một key cho mọi môi trường

Nếu giá trị không được tách bằng environment scope, job có thể nhận nhầm host hoặc credentials. Dùng scope cụ thể cho từng môi trường và kiểm tra bằng một job thử nghiệm không in secret.

### Private key bị lộ qua log hoặc artifact

Không in biến file hoặc nội dung file, không lưu thư mục .ssh vào artifact, không cache thư mục chứa credentials và tắt shell tracing khi xử lý secret. Nếu đã lộ, thu hồi hoặc xoay vòng key và rà soát nơi lưu bản sao.

### Runner không đáng tin nhận credentials production

Runner dùng chung có thể phục vụ nhiều project và workload. Dùng runner chuyên dụng, giới hạn project/tag và quyền truy cập mạng; không gắn host socket hoặc mount nhạy cảm cho job có thể chạy mã không tin cậy.

### Job production có thể chạy đồng thời

Hai deployment song song có thể ghi đè trạng thái hoặc triển khai sai thứ tự. Dùng resource_group theo environment và kiểm tra chính sách auto-cancel/concurrency của project.

### Token dài hạn không được luân chuyển

Ưu tiên OIDC hoặc secret manager để cấp token ngắn hạn. Nếu buộc dùng token lưu trong CI/CD variables, giới hạn scope, đặt thời hạn, lập lịch rotation và thu hồi ngay khi người sở hữu hoặc mục đích sử dụng thay đổi.

## Quy trình thiết lập biến và credentials

Khi thêm một môi trường triển khai mới, hãy thực hiện theo thứ tự:

1. Đặt tên environment và deployment tier rõ ràng trong .gitlab-ci.yml.
2. Xác định biến cấu hình không nhạy cảm và credentials cần thiết cho môi trường.
3. Tạo CI/CD variables với environment scope khớp chính xác tên environment.
4. Dùng File type cho private key, certificate hoặc cấu hình dạng file.
5. Bật protected cho credentials chỉ được dùng trên protected refs; bật masked/hidden nếu phù hợp với loại giá trị và phiên bản GitLab.
6. Cấu hình protected environment, người được phép deploy và approval.
7. Chọn OIDC/secret manager nếu có thể cấp credentials ngắn hạn.
8. Kiểm tra Runner, network policy và quyền ở hệ thống đích.
9. Chạy thử với credential có quyền giới hạn; xác nhận job nhận đúng scope mà không in secret.
10. Thử trường hợp sai environment, ref không được bảo vệ và người dùng không có quyền deploy.
11. Ghi lại chủ sở hữu, thời hạn và quy trình rotation/thu hồi credentials.

## Ghi nhớ

- environment:name gắn job với environment và là cơ sở để GitLab áp dụng environment-scoped variables.
- Environment scope giới hạn job nhận biến; scope có thể là *, tên cụ thể hoặc wildcard như review/*.
- Environment-scoped variables không có sẵn khi GitLab đánh giá rules ở giai đoạn tạo pipeline.
- Protected variables giới hạn ref được nhận credentials; protected environments giới hạn ai có thể deploy.
- Masked/hidden giảm nguy cơ hiển thị secret nhưng không ngăn script đọc hoặc gửi secret ra ngoài.
- File-type variable cung cấp đường dẫn tới file tạm; không coi giá trị biến là nội dung file.
- Ưu tiên danh tính riêng theo môi trường và credentials ngắn hạn qua OIDC/secret manager.
- Dùng resource_group để tuần tự hóa deployment vào cùng environment.
- Không cấp credentials production cho pipeline từ fork hoặc mã nguồn chưa được tin cậy.

## Câu hỏi tự kiểm tra

1. Environment scope được so khớp với thuộc tính nào của job và khác tên stage ra sao?
2. Vì sao không nên đặt credentials production với scope *?
3. Protected variables và protected environments bảo vệ hai lớp nào khác nhau?
4. Khi dùng File-type variable cho SSH private key, giá trị biến trong job chứa nội dung key hay đường dẫn file?
5. Vì sao environment-scoped variable không phù hợp để điều khiển rules?
6. Một job production dùng token dài hạn trong CI/CD variables. Những biện pháp nào giúp giảm thời gian và phạm vi rủi ro nếu token bị lộ?

