# Biến protected, masked và phạm vi môi trường

GitLab CI/CD variables truyền cấu hình và thông tin xác thực vào job mà không phải ghi trực tiếp giá trị vào lệnh trong `.gitlab-ci.yml`. Với pipeline có nhiều branch, merge request và môi trường triển khai, cần kiểm soát rõ job nào được nhận biến, giá trị nào được che trong log và biến nào chỉ áp dụng cho một môi trường.

Ba thuộc tính thường được dùng cho mục tiêu này là **protected**, **masked** và **environment scope**. Chúng giải quyết các vấn đề khác nhau: protected giới hạn ref được phép nhận biến; masked che giá trị khi GitLab ghi log; environment scope giới hạn job theo tên môi trường. Kết hợp đúng các thuộc tính này giúp giảm nguy cơ secrets bị lộ và tránh dùng nhầm cấu hình giữa staging với production.

## 1. Phân biệt ba cơ chế

| Cơ chế | Câu hỏi được giải quyết | Ví dụ |
| --- | --- | --- |
| Protected variable | Pipeline trên ref nào được phép nhận biến? | Chỉ pipeline trên protected branch hoặc protected tag được nhận `PROD_DEPLOY_TOKEN`. |
| Masked variable | Giá trị có được che khi xuất hiện trong job log không? | GitLab che chuỗi token nguyên vẹn khi phát hiện trong log. |
| Environment scope | Job triển khai môi trường nào được nhận biến? | `STAGING_API_TOKEN` chỉ áp dụng cho environment `staging`. |

Ba cơ chế có thể được bật cùng lúc. Ví dụ, token triển khai production nên được đặt là protected, masked và có environment scope `production`. Khi đó GitLab kiểm soát ref được phép nhận biến, che giá trị trong log và chỉ cung cấp biến cho job gắn với môi trường production phù hợp.

Các thuộc tính này không thay thế nhau. Một biến masked vẫn có thể được job không đáng tin cậy đọc nếu job đó được cấp biến. Một biến protected không tự động được che trong log nếu không bật masking. Environment scope cũng không tự bảo vệ môi trường hoặc giới hạn ai được phép bấm triển khai.

## 2. Tạo và cấu hình CI/CD variable

Có thể tạo biến trong giao diện GitLab ở **Settings > CI/CD > Variables** của project hoặc tại cấp group/instance nếu có quyền tương ứng. Khi thêm biến, GitLab cho phép cấu hình các trường như:

| Trường | Ý nghĩa |
| --- | --- |
| Key | Tên biến mà job tham chiếu, ví dụ `PROD_DEPLOY_TOKEN`. |
| Value | Giá trị cấu hình hoặc secret. |
| Type | Kiểu biến, thường là `Variable` hoặc `File`. |
| Environment scope | Môi trường được phép nhận biến, ví dụ `production`, `staging` hoặc `review/*`. |
| Protect variable | Chỉ cung cấp biến cho pipeline đáp ứng điều kiện protected ref và chính sách liên quan. |
| Mask variable | Che giá trị khi GitLab ghi job log nếu giá trị đáp ứng yêu cầu masking. |

Ví dụ cấu hình một token production trong giao diện:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Key | `PROD_DEPLOY_TOKEN` |
| Type | `Variable` |
| Environment scope | `production` |
| Protect variable | Bật |
| Mask variable | Bật |

Giá trị thực của token được nhập trực tiếp vào trường Value trong GitLab. Không đưa token thật vào tài liệu, ví dụ, commit, issue hoặc nội dung trao đổi.

Trong `.gitlab-ci.yml`, job tham chiếu biến bằng tên của nó:

~~~yaml
deploy-production:
  stage: deploy
  environment:
    name: production
  script:
    - ./scripts/deploy.sh
~~~

GitLab cung cấp biến `PROD_DEPLOY_TOKEN` cho job nếu pipeline, protected ref và environment scope đều đáp ứng chính sách đã cấu hình. Script có thể đọc biến trong môi trường thực thi mà không cần ghi giá trị bí mật vào YAML.

## 3. Protected variable giới hạn ref được phép nhận biến

Khi bật **Protect variable**, GitLab chỉ cung cấp biến cho pipeline chạy trên protected branch hoặc protected tag, theo chính sách của dự án và phiên bản GitLab. Protected branch/tag được quản lý riêng trong phần repository settings; tên branch `main` hoặc `release` không tự động trở thành protected chỉ vì được đặt tên như vậy.

Ví dụ, dự án có thể đặt `PROD_DEPLOY_TOKEN` là protected và chỉ cho phép triển khai từ tag phát hành hoặc branch production đã được bảo vệ. Pipeline từ branch thử nghiệm thông thường sẽ không nhận biến này.

~~~yaml
deploy-production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/deploy.sh
~~~

Đoạn YAML chỉ minh họa điều kiện chạy theo tag. Để protected variable được cung cấp, tag đó còn phải thuộc phạm vi được bảo vệ trong GitLab và job phải khớp environment scope. `rules` không tự làm cho tag trở thành protected.

### Protected variable trong merge request pipeline

Mặc định, không nên giả định merge request pipeline có thể đọc protected variables. GitLab có cơ chế cho phép merge request pipeline truy cập protected variables và protected runners trong những điều kiện giới hạn; khả năng này phụ thuộc phiên bản và thiết lập của dự án.

Trước khi bật quyền này, hãy kiểm tra điều kiện trong tài liệu GitLab của phiên bản đang dùng. Các điều kiện thường bao gồm pipeline chạy trong cùng project, source branch và target branch đều được bảo vệ, cùng người khởi chạy có quyền phù hợp. Pipeline từ fork không nên được cấp secrets production.

Nếu một job merge request cần kiểm tra, hãy dùng dữ liệu thử nghiệm hoặc secret có phạm vi và quyền thấp. Không bật quyền truy cập protected variables chỉ để làm cho một pipeline kiểm thử vượt qua.

## 4. Masked variable che giá trị trong job log

Khi bật **Mask variable**, GitLab cố gắng thay thế giá trị biến bằng ký hiệu che khi giá trị xuất hiện nguyên vẹn trong job log. Điều này giảm nguy cơ người xem log vô tình đọc được token hoặc password.

Ví dụ, tránh in giá trị biến:

~~~yaml
deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
    - echo "Deployment command completed"
~~~

Không viết lệnh như `echo "$PROD_DEPLOY_TOKEN"` hoặc `printenv`, vì các lệnh đó chủ động đưa thông tin xác thực vào log. Masking là lớp giảm rủi ro bổ sung, không phải lý do để in secrets.

GitLab chỉ cho phép masking khi giá trị đáp ứng các yêu cầu định dạng và độ dài do phiên bản nền tảng quy định. Giá trị nhiều dòng, có khoảng trắng hoặc chứa ký tự không phù hợp có thể không được chấp nhận ở chế độ masked. Hãy kiểm tra thông báo xác thực trong giao diện khi tạo biến.

### Masking không ngăn mã độc lấy secret

Masked variable không phải một cơ chế sandbox hay kiểm soát quyền truy cập. Một script có quyền đọc biến vẫn có thể gửi giá trị ra ngoài qua mạng, ghi vào artifact, mã hóa hoặc biến đổi chuỗi để tránh cơ chế che log. Masking chủ yếu xử lý trường hợp giá trị xuất hiện trực tiếp trong log; không bảo vệ khỏi job cố ý làm lộ dữ liệu.

Vì vậy:

- Không cấp secrets cho job chạy mã từ nguồn không tin cậy.
- Không in biến bí mật, kể cả khi đã bật masking.
- Không đưa secrets vào artifact, cache, file debug hoặc thông báo lỗi.
- Giới hạn quyền của token theo thao tác và thời hạn cần thiết.
- Xoay vòng hoặc thu hồi secret ngay khi nghi ngờ bị lộ.

### Dùng File variable cho dữ liệu nhiều dòng

Với certificate, private key hoặc cấu hình nhiều dòng, cân nhắc dùng biến kiểu **File** thay vì cố mask một giá trị nhiều dòng. GitLab ghi nội dung biến vào một file tạm trong môi trường job; biến môi trường mang tên đó chứa đường dẫn đến file.

~~~yaml
sign-package:
  stage: package
  script:
    - test -f "$SIGNING_KEY_FILE"
    - ./scripts/sign-package.sh "$SIGNING_KEY_FILE"
~~~

Trong ví dụ, `SIGNING_KEY_FILE` là tên biến File được tạo trong GitLab. Script nhận đường dẫn file để sử dụng key. Không in nội dung file, không đưa file vào artifact/cache và bảo đảm quy trình cleanup không để lại bản sao.

## 5. Environment scope giới hạn biến theo môi trường

Environment scope quyết định biến được áp dụng cho những job gắn với environment có tên phù hợp. Tên environment được khai báo trong job bằng thuộc tính `environment:name`.

Ví dụ, dự án có hai token độc lập:

| Key | Environment scope | Protect | Mask |
| --- | --- | --- | --- |
| `STAGING_API_TOKEN` | `staging` | Tùy chính sách | Bật |
| `PROD_API_TOKEN` | `production` | Bật | Bật |

Job staging:

~~~yaml
deploy-staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./scripts/deploy-staging.sh
~~~

Job production:

~~~yaml
deploy-production:
  stage: deploy
  environment:
    name: production
  script:
    - ./scripts/deploy-production.sh
~~~

Job `deploy-staging` khớp với scope `staging`; job `deploy-production` khớp với scope `production`. Biến có scope `*` là biến áp dụng cho mọi environment. Có thể dùng wildcard cho một nhóm môi trường, ví dụ `review/*` cho các environment có tên bắt đầu bằng `review/`.

~~~yaml
deploy-review:
  stage: deploy
  environment:
    name: review/$CI_COMMIT_REF_SLUG
  script:
    - ./scripts/deploy-review.sh
~~~

Environment name thực tế của job có dạng `review/<branch-slug>`, vì vậy scope `review/*` có thể khớp. Hãy giữ quy ước đặt tên nhất quán để tránh biến không được cung cấp do sai khác tên hoặc wildcard.

Nếu job không khai báo environment hoặc tên environment không khớp scope, biến có scope cụ thể sẽ không được cung cấp cho job đó. Đừng nhầm environment scope với `environment:url`: URL chỉ là địa chỉ hiển thị/liên kết môi trường, còn `environment:name` mới là tên dùng để khớp scope.

## 6. Environment scope không đồng nghĩa protected environment

Hai thiết lập này có mục tiêu khác nhau:

- **Environment-scoped variable** quyết định biến nào được cung cấp cho job gắn với tên environment tương ứng.
- **Protected environment** quyết định ai được phép triển khai đến environment đó theo chính sách GitLab.

Ví dụ, scope `production` giới hạn `PROD_API_TOKEN` cho job có environment `production`. Để giới hạn người được triển khai, cần cấu hình protected environment và danh sách người/nhóm được phép deploy trong phần quản lý environments. Chỉ đặt scope `production` không ngăn một người có quyền sửa pipeline tạo job production.

Với môi trường production, nên kết hợp:

1. Protected branch/tag để kiểm soát nguồn mã được phép phát hành.
2. Protected variable để giới hạn ref được nhận secret.
3. Environment scope `production` để giới hạn job nhận biến.
4. Protected environment để giới hạn người được phép deploy.
5. Quyền token tối thiểu và quy trình phê duyệt phù hợp.

## 7. Phạm vi project, group và instance

GitLab cho phép quản lý CI/CD variables ở nhiều cấp:

| Cấp | Phạm vi sử dụng thường gặp |
| --- | --- |
| Instance | Dùng chung cho các project trong GitLab instance theo quyền và cấu hình. |
| Group | Dùng cho các project thuộc group và các subgroup liên quan. |
| Project | Dùng riêng cho repository hiện tại. |

Ví dụ, một group có thể định nghĩa biến không nhạy cảm `REGISTRY_HOST` dùng chung cho nhiều dự án. Mỗi project có thể giữ token riêng với quyền truy cập registry của chính project đó. Secret chỉ phục vụ một ứng dụng nên được đặt ở phạm vi hẹp nhất có thể.

Nếu cùng một key được định nghĩa ở nhiều cấp hoặc đồng thời ở nhiều nguồn biến, GitLab áp dụng quy tắc precedence của CI/CD variables. Thứ tự ưu tiên có nhiều trường hợp và có thể thay đổi theo tính năng/phiên bản; không nên dựa vào việc một biến “có vẻ” đến từ group hay project. Tránh khai báo trùng key nếu không có lý do rõ ràng, và kiểm tra tài liệu precedence hiện hành khi cần override.

Environment scope cũng được cấu hình cho biến ở cấp project/group/instance nếu giao diện và quyền của cấp đó hỗ trợ. Khi dùng nhiều cấp, hãy kiểm tra cả nguồn biến lẫn scope để xác định vì sao một job nhận hoặc không nhận giá trị mong muốn.

## 8. Lưu secrets ở đâu và cách tham chiếu an toàn

Giá trị nhạy cảm nên được tạo trong giao diện quản lý CI/CD variables hoặc lấy từ secret manager/external secrets provider được tích hợp. Không commit token, password, private key hay certificate riêng vào repository.

Không đặt giá trị secret trực tiếp trong YAML:

~~~yaml
# Không làm theo mẫu này:
variables:
  PROD_API_TOKEN: "actual-production-token"
~~~

YAML trong repository thường được đọc bởi người có quyền truy cập mã nguồn và xuất hiện trong lịch sử Git. Thay vào đó, tạo biến `PROD_API_TOKEN` trong GitLab, bật protected và masked, đặt environment scope `production`, rồi tham chiếu trong job:

~~~yaml
deploy-production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/deploy-production.sh
~~~

Script triển khai đọc biến trong môi trường job theo tên đã cấu hình. Không truyền secret thành tham số dòng lệnh nếu công cụ có thể ghi lại command line; ưu tiên cơ chế đọc từ environment hoặc file an toàn được công cụ hỗ trợ.

Nếu tổ chức dùng external secrets provider, hãy ưu tiên cơ chế cấp phát theo danh tính job và quyền ngắn hạn thay vì lưu credential dài hạn trong nhiều project. Dù dùng cơ chế nào, cần giới hạn job được phép lấy secret và kiểm tra log/artifact/cache để tránh ghi lại dữ liệu.

## 9. Những lý do phổ biến khiến biến không xuất hiện

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Job nhận biến rỗng hoặc không có biến | Job chạy trên branch/tag không được bảo vệ trong khi biến bật protected | Kiểm tra trạng thái protected của ref và thiết lập biến. |
| Job production không nhận token | Environment name không khớp environment scope | So sánh `environment:name` với scope, kể cả dấu `/` và wildcard. |
| Merge request pipeline không nhận protected variable | Chính sách MR protected variables không cho phép pipeline hiện tại | Kiểm tra phiên bản GitLab, thiết lập dự án và điều kiện bảo vệ source/target. |
| Masked variable không lưu được | Giá trị không đáp ứng yêu cầu định dạng masking | Xem thông báo xác thực; cân nhắc File variable cho dữ liệu nhiều dòng. |
| Job nhận nhầm giá trị | Cùng key được khai báo ở nhiều cấp hoặc nguồn | Kiểm tra variable precedence và loại bỏ khai báo trùng không cần thiết. |
| Job không thấy environment-scoped variable trong `rules` | `rules` được đánh giá trước khi job tạo environment | Không dùng environment-scoped variable làm điều kiện `rules:if`; dùng biến phù hợp với giai đoạn tạo pipeline. |
| Biến xuất hiện trong log | Script chủ động in biến hoặc biến đổi giá trị trước khi in | Xóa lệnh debug, rà soát log và xoay vòng secret nếu cần. |

Đặc biệt, environment-scoped variables không nên được dùng trong `rules:if` hoặc điều kiện `include` để quyết định cấu hình pipeline. Những điều kiện này được xử lý khi GitLab tạo pipeline, trước khi job được gắn với environment cụ thể. Dùng predefined variables hoặc pipeline variables phù hợp cho quyết định tạo job.

## 10. Checklist trước khi dùng biến cho production

- Secret được lưu trong GitLab CI/CD variables hoặc secret manager, không nằm trong repository.
- Key có tên rõ nghĩa và không bị khai báo trùng ở nhiều cấp nếu không cần thiết.
- Biến được bật protected và chỉ cấp cho protected ref cần thiết.
- Masking được bật nếu giá trị đáp ứng điều kiện; script không in biến.
- Environment scope khớp chính xác `environment:name`.
- Protected environment giới hạn người được phép deploy.
- Token có quyền tối thiểu, thời hạn phù hợp và có quy trình xoay vòng/thu hồi.
- Job chạy mã không tin cậy không nhận secret production.
- Secrets không được ghi vào artifact, cache, file debug hoặc log.
- Pipeline được thử trên cả branch thường, protected branch/tag và merge request phù hợp.

## 11. Thực hành

Tạo hai biến trong GitLab CI/CD settings: `STAGING_API_TOKEN` với scope `staging`, và `PROD_API_TOKEN` với scope `production`. Bật masking cho cả hai; bật protected cho biến production. Dùng giá trị thử nghiệm không có quyền truy cập hệ thống thật.

Tạo hai job `deploy-staging` và `deploy-production`, mỗi job khai báo `environment:name` tương ứng. Trong script, chỉ kiểm tra biến có được cung cấp bằng một điều kiện an toàn, không in giá trị. Chạy pipeline trên branch thường và protected branch/tag để quan sát khác biệt của protected variable.

Tiếp theo, thay đổi environment name của một job thành tên không khớp scope và quan sát biến không còn được cung cấp. Thử một scope wildcard `review/*` với environment name `review/<branch-slug>`. Cuối cùng, tạo một biến nhiều dòng trong môi trường lab và so sánh cách GitLab xử lý kiểu Variable với kiểu File; kiểm tra rằng file tạm và nội dung secret không được đưa vào artifact hoặc log.

## Tài liệu tham khảo

- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Define CI/CD variables](https://docs.gitlab.com/ci/variables/#define-a-cicd-variable-in-the-ui)
- [GitLab Docs: Protected variables](https://docs.gitlab.com/ci/variables/#protect-a-cicd-variable)
- [GitLab Docs: Mask a CI/CD variable](https://docs.gitlab.com/ci/variables/#mask-a-cicd-variable)
- [GitLab Docs: Environment scope](https://docs.gitlab.com/ci/variables/#define-a-cicd-variable-in-the-ui)
