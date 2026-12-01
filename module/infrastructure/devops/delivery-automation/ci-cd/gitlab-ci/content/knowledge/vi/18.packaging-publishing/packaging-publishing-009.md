# Kiểm tra từ xa rằng sản phẩm đã xuất bản có thể tải và xác minh

Một pipeline báo job publish thành công mới chứng minh lệnh upload đã hoàn tất theo phản hồi của công cụ. Điều đó chưa đủ để kết luận người dùng hoặc hệ thống triển khai có thể tải sản phẩm từ địa chỉ phát hành. URL có thể sai, quyền đọc có thể thiếu, package registry có thể chưa hiển thị phiên bản mới, file có thể bị lỗi trong quá trình truyền hoặc nội dung tải về có thể không phải sản phẩm vừa build.

Kiểm tra từ xa (remote verification) là bước dùng một môi trường độc lập truy cập đúng địa chỉ đã công bố, tải sản phẩm qua giao thức mà người dùng sẽ sử dụng và xác minh nội dung nhận được. Với GitLab CI/CD, bước này thường chạy sau job đóng gói và publish, trên Runner có đường mạng và quyền truy cập tương ứng với người dùng hoặc hệ thống tiêu thụ sản phẩm.

Trong module thực hành pipeline GitLab CI/CD, remote verification khép kín chuỗi giao hàng: build tạo sản phẩm, publish đưa sản phẩm lên registry/release endpoint, verify xác nhận bản đã xuất bản thực sự có thể tải và đáp ứng kiểm tra toàn vẹn hoặc chữ ký.

## 1. Phân biệt publish thành công và tải được từ xa

Các bước này kiểm tra những điều kiện khác nhau:

| Bước | Điều được xác nhận | Ví dụ |
| --- | --- | --- |
| Build/package | Sản phẩm được tạo đúng định dạng | JAR, ZIP, TAR.GZ hoặc container image |
| Publish/upload | Máy Runner gửi sản phẩm đến endpoint và nhận phản hồi thành công | Upload package vào GitLab Generic Package Registry |
| Remote download | Một môi trường khác truy cập đúng URL và tải được nội dung | Runner verifier tải package bằng HTTPS |
| Integrity verification | Nội dung tải về khớp với digest đã tạo từ sản phẩm gốc | So sánh SHA-256 |
| Authenticity verification | Sản phẩm được ký bởi danh tính/khóa phát hành được tin cậy | Xác minh chữ ký GPG hoặc Sigstore |
| Format/smoke verification | File tải về đọc được và có cấu trúc mong đợi | Kiểm tra JAR/ZIP hoặc chạy smoke test |

HTTP status 200 OK chỉ xác nhận máy chủ trả về một phản hồi thành công. Nó không chứng minh body là đúng package, đúng phiên bản hoặc không bị thay đổi. Một trang đăng nhập HTML cũng có thể trả 200 nếu URL chuyển hướng đến trang login; vì vậy cần kiểm tra checksum, chữ ký và định dạng sau khi tải.

Tương tự, kiểm tra file trong artifacts của pipeline chỉ chứng minh artifact nội bộ được chuyển giữa các job. Nó không chứng minh package đã được publish có thể truy cập từ registry hoặc URL công khai.

## 2. Chọn điểm kiểm tra từ xa phù hợp

Runner thực hiện kiểm tra cần đại diện cho nơi tiêu thụ sản phẩm. Nếu sản phẩm được tải từ Internet, nên dùng Runner có đường ra Internet và DNS/TLS tương tự người dùng. Nếu package chỉ dành cho mạng nội bộ, dùng Runner trong vùng mạng được phép nhưng tách khỏi máy Runner publish.

Một số mô hình:

- **Runner khác máy:** xác nhận sản phẩm có thể tải qua mạng từ một host độc lập.
- **Runner ở vùng mạng khác:** kiểm tra DNS, firewall, proxy, route và TLS từ góc nhìn của môi trường triển khai.
- **Runner không có credential publish:** chỉ được cấp quyền đọc package để mô phỏng consumer.
- **Consumer smoke test:** tải sản phẩm rồi cài đặt, giải nén hoặc khởi chạy lệnh kiểm tra tối thiểu.

Tag như **remote-verifier** trong file .gitlab-ci.yml là quy ước định tuyến đến nhóm Runner dành cho kiểm tra từ xa. Tag tự nó không bảo đảm Runner nằm ngoài mạng publish; quản trị viên cần xác nhận vị trí mạng, executor và quyền của Runner.

~~~mermaid
flowchart LR
    A[Build và đóng gói] --> B[Publish package]
    B --> C[(Package Registry)]
    C --> D[Remote verifier Runner]
    D --> E[Tải qua HTTPS]
    E --> F[Kiểm tra HTTP và kích thước]
    F --> G[So sánh SHA-256]
    G --> H[Kiểm tra chữ ký/định dạng]
    H --> I[Remote verification PASS]
~~~

## 3. Xác định URL và danh tính dùng để tải

Trước khi tạo job verify, hãy xác định chính xác:

1. Package hoặc image được publish vào registry nào?
2. URL tải dành cho consumer là URL nào?
3. Phiên bản được nhận diện bằng tag, package version hay digest?
4. Người dùng có thể tải ẩn danh hay cần credential?
5. Credential chỉ có quyền đọc và có thời hạn/rotation phù hợp không?
6. URL có redirect đến CDN hoặc object storage không, và TLS có được xác minh đầy đủ không?

Với GitLab Generic Package Registry, URL có dạng:

~~~text
https://gitlab.example.com/api/v4/projects/<project-id>/packages/generic/<package-name>/<package-version>/<file-name>
~~~

Trong pipeline, có thể tạo URL bằng predefined variables:

~~~bash
PACKAGE_URL="$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-service/$CI_COMMIT_TAG/app.jar"
~~~

Ví dụ dùng release tag v1.4.0 làm package version. Nên chọn quy ước phiên bản ổn định, chẳng hạn semantic version, và tránh dùng tag có dấu / nếu không có nhu cầu xử lý URL encoding riêng.

### Quyền tải package

Nếu package registry cho phép truy cập công khai, job verify có thể tải mà không cần token. Với package riêng tư, hãy dùng credential chỉ có quyền đọc package registry, ví dụ GitLab Deploy Token có scope read_package_registry.

Đặt token trong CI/CD variable như PACKAGE_READ_TOKEN, bật masked và protected phù hợp với pipeline phát hành. Khi dùng Deploy Token, GitLab nhận token qua header DEPLOY-TOKEN. Không dùng token có quyền ghi hoặc quyền quản trị chỉ để kiểm tra tải.

Ví dụ lệnh tải:

~~~bash
curl --fail --show-error --location \
  --header "DEPLOY-TOKEN: $PACKAGE_READ_TOKEN" \
  --output downloaded-app.jar \
  "$PACKAGE_URL"
~~~

Nếu package công khai, bỏ header xác thực. Không ghi token, header xác thực hoặc URL có credential vào log. Không dùng curl -k/--insecure để bỏ qua xác minh TLS; hãy cài CA certificate phù hợp trên Runner nếu dùng CA nội bộ.

## 4. Kiểm tra HTTP response và nội dung tải về

Lệnh tải nên:

- Dừng khi nhận HTTP 4xx/5xx bằng --fail.
- Hiển thị lỗi kỹ thuật bằng --show-error.
- Theo redirect hợp lệ bằng --location.
- Ghi body vào file riêng bằng --output.
- Có giới hạn retry và thời gian chờ cho lỗi mạng tạm thời.

Ví dụ:

~~~bash
curl --fail --show-error --location \
  --connect-timeout 10 \
  --max-time 120 \
  --retry 4 \
  --retry-delay 2 \
  --retry-connrefused \
  --output downloaded-app.jar \
  "$PACKAGE_URL"
~~~

--retry giúp xử lý một số lỗi kết nối và phản hồi tạm thời như HTTP 408, 429 hoặc 5xx. Không nên retry vô hạn. HTTP 401/403 thường là lỗi xác thực/phân quyền; HTTP 404 có thể là sai URL hoặc package chưa hiển thị. Chỉ retry 404 nếu hệ thống registry có đặc tính nhất quán trễ đã được xác nhận, và phải đặt số lần cùng thời gian chờ tối đa.

Có thể ghi status code và kích thước file mà không in nội dung:

~~~bash
HTTP_CODE="$(curl --silent --show-error --location \
  --output downloaded-app.jar \
  --write-out '%{http_code}' \
  "$PACKAGE_URL")"

test "$HTTP_CODE" = "200"
test -s downloaded-app.jar
wc -c downloaded-app.jar
~~~

Trong ví dụ pipeline thực tế, nếu cần xác thực, thêm header phù hợp vào cùng lệnh curl. test -s xác nhận file không rỗng; wc -c giúp ghi nhận kích thước để đối chiếu với release metadata hoặc giới hạn mong đợi.

Không chỉ dựa vào Content-Type: một số registry trả application/octet-stream cho mọi package. Hãy kiểm tra nội dung theo định dạng thực của sản phẩm.

## 5. Xác minh checksum SHA-256

Checksum phát hiện nội dung bị thay đổi hoặc hỏng trong quá trình upload/download. Digest kỳ vọng nên được tạo từ file gốc ở bước build/package và chuyển đến job verify qua artifact nội bộ của pipeline.

Tạo checksum:

~~~bash
sha256sum app.jar > app.jar.sha256
~~~

Sau khi tải file từ registry, tính lại checksum và so sánh:

~~~bash
EXPECTED_SHA="$(cut -d ' ' -f 1 app.jar.sha256)"
ACTUAL_SHA="$(sha256sum downloaded-app.jar | cut -d ' ' -f 1)"
test "$EXPECTED_SHA" = "$ACTUAL_SHA"
~~~

Hoặc nếu checksum file được đặt cạnh file tải về trong cùng thư mục:

~~~bash
sha256sum --check app.jar.sha256
~~~

Điều cần phân biệt:

- Nếu tải cả package và file checksum từ cùng một endpoint, checksum chủ yếu phát hiện lỗi truyền hoặc lưu trữ ngẫu nhiên. Nếu endpoint bị thay thế cả hai file, người tấn công có thể thay checksum theo.
- Nếu lấy digest kỳ vọng từ build job/artifact đáng tin cậy hoặc một hệ thống phát hành độc lập, phép so sánh kiểm tra package registry có trả đúng bytes đã build hay không.
- Nếu cần chứng minh nguồn gốc phát hành trước một đối tượng tấn công, hãy xác minh chữ ký bằng public key hoặc identity được tin cậy độc lập.

SHA-256 không mã hóa nội dung và không tự chứng minh ai đã tạo file. Nó là hàm băm để kiểm tra tính toàn vẹn; authenticity cần chữ ký hoặc một kênh tin cậy để phân phối digest.

## 6. Xác minh chữ ký số

Với package quan trọng, quy trình phát hành có thể tạo chữ ký số cho file hoặc checksum. Job verify tải cả sản phẩm và chữ ký, sau đó xác minh bằng public key hoặc trust identity được quản lý độc lập.

Ví dụ với GPG:

~~~bash
gpg --batch --verify app.jar.asc downloaded-app.jar
~~~

Ví dụ với Sigstore Cosign:

~~~bash
cosign verify-blob \
  --key cosign.pub \
  --signature app.jar.sig \
  downloaded-app.jar
~~~

Các lệnh trên giả định chữ ký đã được tạo trong quy trình phát hành và public key/certificate policy được tin cậy trong môi trường verify. Không tải public key từ cùng endpoint package rồi mặc nhiên tin cậy nó; nếu endpoint bị thay thế, key và signature có thể bị thay cùng file. Lưu public key trong trust store đã kiểm soát, hoặc xác minh identity/issuer theo chính sách Sigstore của tổ chức.

Nếu dùng KMS hoặc HSM, private key nên ở trong dịch vụ ký được quản trị; pipeline chỉ yêu cầu ký theo danh tính được phép. Không lưu private signing key trong repository, artifact hoặc biến môi trường dài hạn.

## 7. Kiểm tra cấu trúc và khả năng sử dụng sản phẩm

Sau khi tải và xác minh digest, kiểm tra file có đúng định dạng và có thể được consumer sử dụng:

| Sản phẩm | Kiểm tra cơ bản |
| --- | --- |
| JAR | unzip -t app.jar hoặc chạy một smoke command phù hợp |
| ZIP | unzip -t app.zip |
| TAR.GZ | tar -tzf app.tar.gz |
| Debian package | dpkg-deb --info app.deb và kiểm tra metadata |
| RPM package | rpm -qpi app.rpm |
| Container image | Pull image theo digest và kiểm tra manifest/config |
| Helm chart | helm pull và helm lint/kiểm tra package |

Kiểm tra cấu trúc chỉ xác nhận file có thể được đọc ở mức định dạng. Một JAR có thể hợp lệ về ZIP nhưng ứng dụng vẫn thiếu cấu hình hoặc không khởi động. Với release quan trọng, hãy thêm smoke test trong môi trường gần với nơi triển khai, chẳng hạn chạy ứng dụng với cấu hình thử nghiệm và gọi health endpoint.

## 8. Kiểm tra container image bằng digest

Container image thường được gắn tag như v1.4.0, nhưng tag có thể được cập nhật để trỏ sang image khác. Digest là định danh nội dung của manifest và phù hợp hơn để xác minh đúng image đã phát hành.

Quy trình nên:

1. Build và push image.
2. Ghi nhận digest từ lệnh build/push hoặc metadata của registry.
3. Tải image từ registry ở một Runner độc lập bằng digest.
4. So sánh digest nhận được với digest được lưu từ bước publish.
5. Chạy smoke test trên image được pull theo digest.

Ví dụ lệnh consumer:

~~~bash
docker pull registry.example.com/team/my-service@sha256:<expected-digest>
docker image inspect registry.example.com/team/my-service@sha256:<expected-digest>
~~~

Không dùng tag mutable làm bằng chứng duy nhất. Ghi lại cả tag phát hành để người dùng dễ tìm, nhưng triển khai và xác minh nên tham chiếu digest đã được kiểm tra.

## 9. Ví dụ pipeline GitLab: publish rồi tải lại Generic Package

Ví dụ dưới đây build một JAR, tạo SHA-256, upload vào GitLab Generic Package Registry và tải lại package từ một Runner có tag remote-verifier. Job verify nhận checksum kỳ vọng từ artifact của job đóng gói, nhưng tải chính JAR qua URL registry.

~~~yaml
stages:
  - build
  - package
  - publish
  - verify

build-app:
  stage: build
  image: eclipse-temurin:17-jdk
  script:
    - ./gradlew --no-daemon clean build
  artifacts:
    paths:
      - build/libs/my-service.jar
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG'

package-release:
  stage: package
  image: alpine:3.20
  needs:
    - job: build-app
      artifacts: true
  before_script:
    - apk add --no-cache coreutils
  script:
    - mkdir -p out
    - cp build/libs/my-service.jar out/app.jar
    - sha256sum out/app.jar > out/app.jar.sha256
  artifacts:
    paths:
      - out/app.jar
      - out/app.jar.sha256
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG'

publish-package:
  stage: publish
  image: alpine:3.20
  needs:
    - job: package-release
      artifacts: true
  before_script:
    - apk add --no-cache curl
  script:
    - PACKAGE_URL="$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-service/$CI_COMMIT_TAG/app.jar"
    - curl --fail --show-error --location --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file out/app.jar "$PACKAGE_URL"
  rules:
    - if: '$CI_COMMIT_TAG'

verify-published-package:
  stage: verify
  image: alpine:3.20
  tags:
    - remote-verifier
  needs:
    - job: package-release
      artifacts: true
    - job: publish-package
      artifacts: false
  before_script:
    - apk add --no-cache curl coreutils unzip
  script:
    - mkdir -p downloaded
    - PACKAGE_URL="$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-service/$CI_COMMIT_TAG/app.jar"
    - |
      if [ -n "$PACKAGE_READ_TOKEN" ]; then
        curl --fail --show-error --location --connect-timeout 10 --max-time 120 --retry 4 --retry-delay 2 --retry-connrefused --header "DEPLOY-TOKEN: $PACKAGE_READ_TOKEN" --output downloaded/app.jar "$PACKAGE_URL"
      else
        curl --fail --show-error --location --connect-timeout 10 --max-time 120 --retry 4 --retry-delay 2 --retry-connrefused --output downloaded/app.jar "$PACKAGE_URL"
      fi
    - EXPECTED_SHA="$(cut -d ' ' -f 1 out/app.jar.sha256)"
    - ACTUAL_SHA="$(sha256sum downloaded/app.jar | cut -d ' ' -f 1)"
    - test "$EXPECTED_SHA" = "$ACTUAL_SHA"
    - unzip -t downloaded/app.jar
    - echo "Remote package download, checksum and archive checks passed."
  rules:
    - if: '$CI_COMMIT_TAG'
~~~

Các điểm cần điều chỉnh trước khi dùng:

- build/libs/my-service.jar phải khớp tên file thực tế do Gradle tạo.
- my-service là package name minh họa; CI_COMMIT_TAG là package version.
- Tag remote-verifier phải trỏ đến Runner khác máy hoặc vùng mạng phù hợp với góc nhìn consumer.
- Nếu package private, tạo PACKAGE_READ_TOKEN là Deploy Token chỉ có scope read_package_registry, bật masked/protected và giới hạn cho release pipeline.
- Nếu package public và registry cho phép tải ẩn danh, có thể bỏ token.
- Nếu cần kiểm tra chữ ký, thêm bước tải signature và xác minh bằng public key/trust policy đã được quản lý độc lập.

Job verify có hai nguồn dữ liệu: checksum kỳ vọng được chuyển từ job package-release bằng GitLab artifact; file JAR được tải lại từ Generic Package Registry. Cách này xác nhận registry trả đúng bytes đã đóng gói. Nếu job verify chỉ dùng file JAR trong out/, nó chưa thực hiện remote verification.

## 10. Retry, tính nhất quán và kiểm tra nhiều lần

Một số hệ thống publish có thể cần thời gian ngắn để package xuất hiện trên endpoint đọc hoặc CDN. Nếu đã xác nhận hệ thống có độ trễ nhất quán, có thể retry với số lần và thời gian chờ hữu hạn.

Không retry mọi lỗi như nhau:

| Lỗi | Cách xử lý |
| --- | --- |
| DNS/network timeout hoặc connection refused | Retry có giới hạn, sau đó báo lỗi hạ tầng |
| HTTP 429 hoặc 5xx | Retry theo Retry-After nếu có, hoặc backoff giới hạn |
| HTTP 401 | Kiểm tra credential, token hết hạn hoặc header |
| HTTP 403 | Kiểm tra quyền đọc, visibility và policy |
| HTTP 404 | Kiểm tra URL/version; chỉ retry nếu registry có độ trễ xuất hiện package đã biết |
| HTTP 200 nhưng checksum sai | Fail ngay, giữ bằng chứng và điều tra nội dung/registry |
| Chữ ký không hợp lệ | Fail ngay; không tự bỏ qua hoặc retry để biến thành pass |

Với release, một lần tải thành công có thể chưa đại diện cho mọi vùng phân phối. Có thể kiểm tra từ nhiều Runner hoặc vùng mạng khác nhau khi yêu cầu availability cao. Ghi nhận endpoint, thời gian phản hồi, status code, kích thước, digest và vùng kiểm tra để hỗ trợ điều tra.

## 11. Bảo vệ thông tin xác thực và bằng chứng kiểm tra

- Dùng token đọc riêng, có scope tối thiểu và thời hạn phù hợp.
- Không cấp token publish cho job verify nếu job chỉ cần tải.
- Không in token, HTTP authorization header hoặc nội dung secret ra log.
- Không tắt TLS certificate verification.
- Chỉ lưu log, checksum, signature status và metadata cần thiết; không lưu credential.
- Không đưa package tải về hoặc dữ liệu nhạy cảm vào artifact nếu không có nhu cầu rõ ràng.
- Giới hạn quyền truy cập job log và artifact theo chính sách phát hành.
- Giữ digest và kết quả xác minh trong release metadata hoặc audit record.

Nếu checksum không khớp hoặc chữ ký không hợp lệ, dừng phát hành và giữ lại metadata cần thiết. Không tự động thay checksum kỳ vọng bằng checksum vừa tải từ endpoint bị nghi ngờ.

## 12. Chẩn đoán lỗi remote verification

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Upload thành công nhưng download trả 404 | Sai package name/version/file path hoặc package chưa hiển thị | So sánh URL upload/download và metadata package trong registry |
| HTTP 401 | Thiếu token hoặc token sai/hết hạn | Kiểm tra loại token và header được hỗ trợ |
| HTTP 403 | Token không có read_package_registry hoặc package bị giới hạn | Kiểm tra scope Deploy Token và quyền truy cập project |
| HTTP 200 nhưng file nhỏ bất thường | Body có thể là trang HTML hoặc file lỗi | Kiểm tra kích thước, checksum và định dạng archive |
| Checksum không khớp | File upload khác file build, registry trả sai nội dung hoặc artifact kỳ vọng không đúng | So sánh digest tại bước package, upload và download |
| TLS certificate error | Runner thiếu CA hoặc proxy TLS chưa được cấu hình | Cài CA đúng và kiểm tra certificate chain; không dùng --insecure |
| Chỉ Runner nội bộ tải được | Firewall, DNS, proxy hoặc visibility khác nhau | Kiểm tra từ vùng mạng consumer và xác minh route |
| Container tag trỏ đến digest khác | Tag mutable đã được cập nhật hoặc push nhầm | Pull và deploy theo digest; so sánh với digest phát hành |
| Signature invalid | Sai public key, file signature không tương ứng hoặc sản phẩm bị thay đổi | Kiểm tra trust store, key ID, signature và artifact digest |

Khi điều tra, lưu status code, URL đã loại bỏ thông tin xác thực, thời gian phản hồi, kích thước file và digest. Không lưu header có token hoặc nội dung package nhạy cảm vào log.

## 13. Thực hành

Tạo một release thử nghiệm với package JAR hoặc ZIP. Trong job package, tạo file checksum SHA-256 và lưu package cùng checksum thành artifact. Trong job publish, upload package lên Generic Package Registry bằng CI_JOB_TOKEN.

Tạo một job verify-published-package được định tuyến đến Runner khác máy. Job này lấy checksum kỳ vọng từ artifact nội bộ, nhưng tải package từ URL registry bằng quyền đọc riêng hoặc truy cập ẩn danh nếu phù hợp. Kiểm tra HTTP response, file không rỗng, SHA-256 và cấu trúc archive.

Tiếp theo, thử các tình huống lỗi trong branch lab: đổi sai package version để nhận 404, bỏ token để kiểm tra 401/403, tải nhầm file để làm checksum không khớp và dùng sai public key để làm signature verification thất bại. Xác nhận mỗi lỗi làm job verify thất bại với thông báo rõ ràng.

Cuối cùng, chạy kiểm tra từ Runner ở vùng mạng khác với nơi publish. Ghi lại endpoint, Runner/tag, status code, kích thước, digest, thời gian tải và kết quả format/signature. Chỉ đánh dấu release sẵn sàng khi kiểm tra từ xa đạt đủ điều kiện đã định nghĩa.

## Tài liệu tham khảo

- [GitLab Docs: Generic packages](https://docs.gitlab.com/user/packages/generic_packages/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: Deploy tokens](https://docs.gitlab.com/user/project/deploy_tokens/)
- [curl: Retry behavior](https://curl.se/docs/manpage.html#--retry)
- [Cosign: Verify a blob](https://docs.sigstore.dev/cosign/verifying/verify/)
