# Biến kiểu giá trị và biến kiểu file

Job trong GitLab CI/CD thường cần dữ liệu cấu hình để biết phải build cho môi trường nào, chọn phiên bản công cụ nào hoặc kết nối đến dịch vụ nào. Có dữ liệu chỉ là một chuỗi ngắn như tên môi trường hay mức log; cũng có dữ liệu là nội dung nhiều dòng như kubeconfig, chứng chỉ hoặc khóa riêng mà một công cụ cần đọc từ file.

GitLab cung cấp hai kiểu CI/CD variable thường dùng: biến kiểu giá trị (Variable) và biến kiểu file (File). Với biến kiểu giá trị, nội dung được cung cấp cho job như giá trị của một biến môi trường. Với biến kiểu file, GitLab ghi nội dung đã cấu hình vào một file tạm và đặt giá trị biến môi trường thành đường dẫn đến file đó. Hiểu đúng khác biệt này giúp chọn cách truyền dữ liệu phù hợp, giảm lỗi khi gọi công cụ và bảo vệ thông tin nhạy cảm.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, bao gồm job, stage, runner, build, kiểm thử, đóng gói và triển khai. Nội dung tập trung vào cách chọn giữa biến kiểu giá trị và biến kiểu file, cách khai báo và sử dụng chúng trong job, phạm vi cấp phát, vòng đời file tạm và các nguyên tắc bảo vệ dữ liệu cấu hình.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt giá trị mà job nhận được từ biến kiểu giá trị và biến kiểu file.
- Chọn kiểu biến phù hợp với dữ liệu cấu hình và yêu cầu của công cụ.
- Khai báo biến thường trong .gitlab-ci.yml và cấu hình biến kiểu file trong GitLab CI/CD settings.
- Sử dụng đường dẫn file do GitLab cung cấp mà không in nội dung nhạy cảm.
- Giải thích phạm vi, quyền truy cập và vòng đời của biến trong job.
- Tránh đưa secrets vào repository, log, artifact hoặc cache.

## Biến CI/CD được đưa vào job như thế nào?

CI/CD variable là một cặp tên và giá trị mà GitLab cung cấp cho pipeline hoặc job. Script và các công cụ được gọi từ job có thể đọc chúng như biến môi trường của tiến trình.

Ví dụ, một job có thể nhận:

- `APP_ENV` để biết ứng dụng đang chạy kiểm thử hay staging.
- `LOG_LEVEL` để điều chỉnh mức ghi log.
- `BUILD_VERSION` để gắn phiên bản vào gói build.
- `DEPLOY_TOKEN` để xác thực với dịch vụ triển khai.
- `KUBECONFIG_FILE` để chỉ đến file cấu hình kết nối Kubernetes.

Không phải biến nào cũng nên được định nghĩa ở cùng một nơi. Biến không nhạy cảm, có giá trị mặc định phù hợp với repository, có thể được khai báo trong .gitlab-ci.yml. Thông tin bí mật như token, mật khẩu, private key hoặc nội dung cấu hình môi trường cần được quản lý trong CI/CD settings hoặc secret manager phù hợp với tổ chức.

## Biến kiểu giá trị (Variable)

Biến kiểu giá trị cung cấp nội dung trực tiếp dưới dạng giá trị của biến môi trường. Đây là kiểu mặc định khi khai báo biến bằng từ khóa `variables` trong .gitlab-ci.yml, và cũng là kiểu Variable khi tạo biến trong giao diện cài đặt GitLab.

Ví dụ:

~~~yaml
variables:
  APP_ENV: "test"
  LOG_LEVEL: "info"
  RETRY_COUNT: "2"

unit_test:
  stage: test
  script:
    - ./scripts/test.sh --environment "$APP_ENV" --retries "$RETRY_COUNT"
~~~

Trong ví dụ, job nhận `APP_ENV`, `LOG_LEVEL` và `RETRY_COUNT` như các biến môi trường. Script truyền giá trị của `APP_ENV` và `RETRY_COUNT` cho chương trình kiểm thử.

Biến kiểu giá trị phù hợp với:

- Chuỗi ngắn như tên môi trường, tên vùng triển khai hoặc chế độ hoạt động.
- Giá trị số được biểu diễn dưới dạng chuỗi, ví dụ số lần thử lại hoặc cổng dịch vụ.
- Cờ bật/tắt tính năng, tên phiên bản hoặc tham số cấu hình đơn giản.
- Token hoặc mật khẩu khi công cụ cần đọc giá trị trực tiếp từ môi trường và biến được lưu trong một nguồn quản lý an toàn.

Giá trị biến môi trường thường được xử lý như chuỗi. Nếu chương trình cần số, boolean hoặc danh sách, script hoặc ứng dụng cần chuyển đổi và xác thực kiểu dữ liệu. Không nên giả định GitLab tự chuyển chuỗi "false" thành boolean false hoặc chuỗi "2" thành số nguyên.

### Khai báo ở cấp pipeline và cấp job

Có thể khai báo biến dùng chung ở cấp cao nhất, rồi ghi đè bằng biến riêng của job khi cần:

~~~yaml
variables:
  APP_ENV: "staging"
  LOG_LEVEL: "info"

unit_test:
  stage: test
  variables:
    APP_ENV: "test"
  script:
    - ./scripts/test.sh

deploy_staging:
  stage: deploy
  script:
    - ./scripts/deploy.sh
~~~

`unit_test` dùng `APP_ENV=test` do job khai báo riêng. Các job khác nhận giá trị toàn cục `staging` nếu không có nguồn biến khác ghi đè. Cách này hữu ích khi các job có cùng cấu trúc nhưng cần cấu hình khác nhau.

GitLab có thể nhận biến từ nhiều nguồn như instance, group, project, pipeline, job, schedule và các cơ chế tạo biến khác. Khi cùng một tên xuất hiện ở nhiều nơi, quy tắc ưu tiên của GitLab quyết định giá trị hiệu lực. Vì vậy, nên đặt tên biến rõ ràng, tránh khai báo trùng không cần thiết và kiểm tra phạm vi cấp phát khi job nhận giá trị ngoài dự kiến.

### Khai báo trong .gitlab-ci.yml

Từ khóa `variables` trong .gitlab-ci.yml khai báo các biến môi trường cho pipeline hoặc job. Các biến này được lưu cùng mã nguồn, vì vậy không đưa secrets vào đây:

~~~yaml
variables:
  APP_ENV: "test"
  PACKAGE_FORMAT: "tar.gz"

package:
  stage: package
  script:
    - ./scripts/package.sh "$APP_ENV" "$PACKAGE_FORMAT"
~~~

Trong cấu hình YAML, các biến được khai báo theo cách này là biến môi trường kiểu giá trị. Nếu cần biến kiểu file, hãy tạo biến đó trong GitLab CI/CD settings hoặc qua API với loại File; không tự thêm một trường `type: file` vào `variables` trong .gitlab-ci.yml và giả định GitLab sẽ tạo file.

## Biến kiểu file (File)

Biến kiểu file lưu nội dung cấu hình dưới dạng một file tạm trong môi trường job. GitLab tạo file từ giá trị đã cấu hình và cung cấp đường dẫn file thông qua biến môi trường. Vì vậy, biến môi trường không chứa trực tiếp nội dung file; nó chứa đường dẫn để script hoặc công cụ mở file.

Ví dụ, nếu biến kiểu file có tên `KUBECONFIG_FILE`, giá trị mà job nhận có dạng một đường dẫn đến file tạm. Công cụ `kubectl` có thể đọc cấu hình bằng cách nhận đường dẫn đó:

~~~sh
kubectl --kubeconfig "$KUBECONFIG_FILE" get namespaces
~~~

Biến kiểu file phù hợp với dữ liệu mà công cụ cần đọc từ file, chẳng hạn:

- Kubeconfig dùng để kết nối cluster Kubernetes.
- Chứng chỉ CA hoặc chứng chỉ client.
- Private key dùng để ký gói hoặc xác thực SSH.
- File cấu hình nhiều dòng ở định dạng JSON, YAML hoặc INI.
- File cấu hình công cụ cần được truyền bằng tham số đường dẫn.

Lợi ích chính là script không cần nhúng toàn bộ nội dung file vào dòng lệnh. Công cụ có thể đọc trực tiếp từ đường dẫn do GitLab cung cấp, giúp xử lý nội dung nhiều dòng và tránh lỗi escape ký tự.

## Tạo biến kiểu file trong GitLab

Có thể tạo biến kiểu file trong giao diện dự án:

1. Mở project trong GitLab.
2. Đi đến **Settings → CI/CD** và mở phần **Variables**.
3. Chọn **Add variable**.
4. Nhập tên biến vào trường **Key**, ví dụ `KUBECONFIG_FILE`.
5. Chọn **File** ở trường **Type**.
6. Dán nội dung file vào trường **Value**. Với kubeconfig, nội dung cần giữ nguyên cấu trúc YAML và xuống dòng.
7. Chọn các tùy chọn bảo vệ và phạm vi môi trường phù hợp, rồi lưu biến.

Tên mục hoặc vị trí tùy chọn có thể thay đổi theo phiên bản GitLab và quyền của người dùng. Có thể tạo biến ở cấp group hoặc instance nếu nhiều project cần dùng chung; hãy chọn phạm vi nhỏ nhất đáp ứng nhu cầu.

Biến kiểu file cũng có thể được quản lý qua API theo loại biến được GitLab hỗ trợ. Dù tạo bằng giao diện hay API, cần bảo đảm nội dung được gửi đúng định dạng và quyền truy cập được giới hạn.

## Sử dụng biến kiểu file trong job

Giả sử nhóm đã tạo biến kiểu file `KUBECONFIG_FILE` trong CI/CD settings. Job sau kiểm tra file có tồn tại và có nội dung, sau đó truyền đường dẫn cho `kubectl`:

~~~yaml
inspect_cluster:
  stage: test
  script:
    - |
      set +x
      if [ -z "$KUBECONFIG_FILE" ] || [ ! -s "$KUBECONFIG_FILE" ]; then
        printf 'error=missing_kubeconfig_file\n' >&2
        exit 1
      fi
      kubectl --kubeconfig "$KUBECONFIG_FILE" get namespaces
~~~

Trong ví dụ:

1. `KUBECONFIG_FILE` là biến môi trường chứa đường dẫn file tạm.
2. `[ ! -s "$KUBECONFIG_FILE" ]` kiểm tra file không tồn tại hoặc có kích thước bằng không.
3. `kubectl --kubeconfig` nhận đường dẫn và đọc nội dung cấu hình từ file.
4. Script không in nội dung kubeconfig ra job log.

Lệnh `set +x` tắt shell tracing trong phần script để hạn chế việc lệnh có tham số nhạy cảm bị in ra log. Nếu công cụ được gọi có chế độ verbose riêng, cần kiểm tra và tắt phần ghi thông tin xác thực của chính công cụ đó.

### Ví dụ với private key

Một công cụ ký gói có thể cần đường dẫn đến private key. Tạo biến kiểu file tên `SIGNING_KEY_FILE`, lưu nội dung khóa trong CI/CD settings, rồi dùng đường dẫn đó:

~~~yaml
sign_package:
  stage: package
  script:
    - |
      set +x
      if [ -z "$SIGNING_KEY_FILE" ] || [ ! -s "$SIGNING_KEY_FILE" ]; then
        printf 'error=missing_signing_key_file\n' >&2
        exit 1
      fi
      chmod 600 "$SIGNING_KEY_FILE"
      ./scripts/sign-package.sh \
        --key-file "$SIGNING_KEY_FILE" \
        dist/application.tar
~~~

Job truyền đường dẫn file cho chương trình ký. `chmod 600` giới hạn quyền đọc/ghi file theo tài khoản thực thi trên hệ điều hành hỗ trợ quyền kiểu Unix; hãy xác nhận quyền file phù hợp với executor và công cụ thực tế. Không dùng `cat` để đưa private key vào log.

## So sánh biến kiểu giá trị và biến kiểu file

| Tiêu chí | Biến kiểu giá trị (Variable) | Biến kiểu file (File) |
|---|---|---|
| Giá trị job nhận | Nội dung của biến | Đường dẫn đến file tạm chứa nội dung đã cấu hình |
| Cách chương trình sử dụng | Đọc biến môi trường hoặc nhận làm tham số | Mở file qua đường dẫn |
| Dữ liệu phù hợp | Chuỗi, cờ, tên môi trường, số lần thử, token mà công cụ đọc từ môi trường | Kubeconfig, chứng chỉ, private key, cấu hình nhiều dòng |
| Khai báo trong YAML | Có thể khai báo bằng `variables` | Tạo trong CI/CD settings hoặc API với type File |
| Xử lý xuống dòng | Có thể phức tạp khi truyền nội dung nhiều dòng qua môi trường hoặc shell | Nội dung được lưu trong file nên giữ cấu trúc file thuận tiện hơn |
| Vòng đời | Biến có trong môi trường job theo phạm vi được cấp | File tạm được tạo để job sử dụng; đường dẫn chỉ có ý nghĩa trong môi trường job đó |
| Rủi ro thường gặp | In giá trị, ghi vào lệnh hoặc log, đặt secret trong YAML | In nội dung file, sao chép file vào artifact/cache hoặc giả định đường dẫn tồn tại ở job khác |

Không có kiểu biến nào tự động bảo đảm bí mật. Cần xem xét nguồn lưu trữ, quyền cấp phát, protected refs, environment scope, quyền Runner và cách script sử dụng giá trị.

## Phạm vi và vòng đời của biến kiểu file

Biến kiểu file được GitLab cung cấp cho job khi biến đủ điều kiện áp dụng theo phạm vi và chính sách. GitLab tạo file tạm trong môi trường thực thi job và biến môi trường giữ đường dẫn đến file đó.

Một số hệ quả cần nhớ:

- Đường dẫn file là thông tin của môi trường job hiện tại; không nên lưu đường dẫn rồi mong job khác sử dụng được.
- Nếu nhiều job cần cùng một cấu hình bí mật, mỗi job cần được cấp biến phù hợp theo phạm vi của nó. Không truyền bí mật qua artifact chỉ để chia sẻ file giữa các job.
- Khi job kết thúc, môi trường làm việc và file tạm được Runner dọn theo cơ chế của executor. Không coi thao tác dọn dẹp là bảo đảm xóa an toàn vật lý trên mọi loại storage.
- Nếu Runner dùng lâu dài hoặc cấu hình executor giữ lại volume, cần kiểm tra quy trình cleanup để tránh dữ liệu tạm tồn tại ngoài dự kiến.
- Không đưa đường dẫn file nhạy cảm vào artifact, cache hoặc log nếu không cần thiết.

## Bảo vệ biến và dữ liệu nhạy cảm

Với biến chứa token, mật khẩu, chứng chỉ hoặc private key, hãy quản lý trong CI/CD settings hoặc secret manager theo chính sách của tổ chức. Các tùy chọn phổ biến trong GitLab có mục tiêu khác nhau:

- **Masked:** cố gắng che giá trị khi nó xuất hiện nguyên dạng trong job log và đáp ứng điều kiện masking.
- **Hidden:** ở phiên bản hỗ trợ, hạn chế việc xem lại giá trị trong giao diện sau khi tạo.
- **Protected:** giới hạn biến cho pipeline trên protected branches hoặc protected tags theo cấu hình.
- **Environment scope:** chỉ cấp biến cho các môi trường phù hợp, ví dụ credentials staging chỉ dành cho job staging.
- **File type:** đưa nội dung vào file tạm để công cụ đọc bằng đường dẫn.

Masking không ngăn script đọc hoặc gửi secret ra ngoài. Nếu script in giá trị đã biến đổi, chia nhỏ, mã hóa hoặc đưa nội dung vào artifact, masking có thể không phát hiện. Do đó, không chủ động in secret và không bật debug rộng trên job có quyền truy cập dữ liệu nhạy cảm.

Một số nguyên tắc thực hành:

- Chỉ cấp biến cho project, branch, tag, environment và job thực sự cần.
- Dùng protected variables cho credentials triển khai và bảo vệ ref tương ứng.
- Không lưu secrets trong .gitlab-ci.yml, script, file mẫu hoặc commit.
- Không chạy `env`, `printenv`, `set`, `cat "$SECRET_FILE"` hoặc lệnh tương tự trong job có dữ liệu bí mật.
- Tắt shell tracing (`set -x`) trong đoạn sử dụng secrets và rà soát chế độ verbose của công cụ.
- Không đưa file bí mật vào `artifacts.paths` hoặc cache.
- Xoay vòng credentials nếu nghi ngờ giá trị đã xuất hiện trong log hoặc file đầu ra.

## Chọn kiểu biến trong các tình huống thực tế

| Nhu cầu | Kiểu biến nên cân nhắc | Cách sử dụng |
|---|---|---|
| Chọn môi trường build là staging | Giá trị | `APP_ENV=staging`, đọc như biến môi trường |
| Điều chỉnh mức log | Giá trị | `LOG_LEVEL=info` |
| Cấu hình số lần thử lại | Giá trị | `RETRY_COUNT=3`, ứng dụng chuyển đổi sang số |
| Xác thực API bằng token | Giá trị hoặc secret manager | Công cụ đọc token từ môi trường hoặc cơ chế secret được hỗ trợ |
| Kết nối cluster Kubernetes bằng kubeconfig | File | `kubectl --kubeconfig "$KUBECONFIG_FILE"` |
| Ký gói bằng private key | File | Truyền đường dẫn file cho công cụ ký |
| Cấu hình TLS nhiều dòng | File | Công cụ đọc chứng chỉ hoặc khóa từ đường dẫn |
| Cấu hình JSON/YAML nhiều dòng | File nếu công cụ nhận đường dẫn | Truyền đường dẫn thay vì in hoặc ghép nội dung vào lệnh |

Hãy bắt đầu từ yêu cầu của chương trình: nó cần một giá trị chuỗi hay cần đọc một file? Nếu cần nội dung file, biến kiểu file thường đơn giản và ít lỗi escape hơn. Nếu cần một chuỗi ngắn, biến kiểu giá trị thường phù hợp.

## Lỗi thường gặp và cách khắc phục

### Coi biến kiểu file chứa trực tiếp nội dung

Với biến kiểu file, giá trị của biến môi trường là đường dẫn. Nếu chạy `echo "$KUBECONFIG_FILE"`, log sẽ hiển thị đường dẫn, không phải nội dung kubeconfig. Nếu công cụ cần nội dung, hãy truyền file theo giao diện mà công cụ hỗ trợ; không giả định biến môi trường đã chứa nội dung file.

### Truyền đường dẫn file cho công cụ cần nội dung

Một số chương trình yêu cầu nội dung trong biến môi trường, trong khi biến kiểu file cung cấp đường dẫn. Hãy đọc tài liệu công cụ và dùng tùy chọn `--config-file`, `--key-file` hoặc cơ chế đọc stdin nếu có. Nếu buộc phải nạp nội dung vào biến, cần xử lý cẩn thận ký tự đặc biệt và tránh in biến ra log.

### Khai báo type File trong .gitlab-ci.yml

Từ khóa `variables` trong .gitlab-ci.yml tạo biến kiểu giá trị. Để dùng biến kiểu file, hãy cấu hình type File trong GitLab CI/CD settings hoặc API. Không thêm cấu trúc YAML tự đặt như `type: file` dưới một biến rồi kỳ vọng GitLab hiểu đó là file variable.

### File không tồn tại hoặc rỗng

Kiểm tra biến có được cấp cho pipeline theo protected status và environment scope không. Xác nhận tên key chính xác, job đang chạy ở ref được phép và file có nội dung. Chỉ ghi thông báo thiếu biến hoặc thiếu file, không in giá trị bí mật.

### Dùng đường dẫn ở job khác

Đường dẫn file tạm thuộc môi trường thực thi của job đã nhận biến. Nếu job sau cần cùng nội dung bí mật, cấp biến kiểu file cho job sau theo phạm vi phù hợp. Không chuyển file bí mật bằng artifact hoặc cache nếu không có thiết kế bảo vệ rõ ràng.

### Ghi file bí mật vào artifact hoặc cache

Kiểm tra `artifacts.paths`, `cache.paths`, lệnh copy và thư mục build. Chỉ lưu các đầu ra cần thiết, loại bỏ file nhạy cảm và đặt thời hạn lưu phù hợp. Nếu phát hiện secret đã bị lưu, thu hồi hoặc xoay vòng credentials rồi rà soát quyền truy cập các bản sao.

## Quy trình triển khai biến trong pipeline

Khi thêm một biến mới, thực hiện theo trình tự:

1. Xác định công cụ cần giá trị trực tiếp hay đường dẫn đến file.
2. Phân loại dữ liệu: cấu hình thông thường hay thông tin nhạy cảm.
3. Chọn nơi khai báo: .gitlab-ci.yml cho giá trị mặc định không nhạy cảm; CI/CD settings hoặc secret manager cho secrets và file variables.
4. Đặt tên biến rõ ràng, thống nhất và tránh trùng tên giữa các nguồn.
5. Giới hạn phạm vi theo project/group, protected ref và environment.
6. Trong script, kiểm tra biến hoặc file có được cung cấp mà không in nội dung.
7. Truyền biến cho công cụ theo đúng giao diện: tham số giá trị, biến môi trường, đường dẫn file hoặc stdin.
8. Kiểm tra log, artifact và cache để bảo đảm không có dữ liệu nhạy cảm.
9. Chạy pipeline trên ref và environment đại diện, sau đó review quyền truy cập và vòng đời dữ liệu.

## Ghi nhớ

- Biến kiểu giá trị cung cấp nội dung trực tiếp như một biến môi trường.
- Biến kiểu file cung cấp đường dẫn đến file tạm chứa nội dung đã cấu hình.
- `variables` trong .gitlab-ci.yml khai báo biến kiểu giá trị; type File được cấu hình trong GitLab CI/CD settings hoặc API.
- Dùng biến kiểu giá trị cho chuỗi, cờ và tham số ngắn; dùng biến kiểu file khi công cụ cần đọc nội dung từ file.
- Đường dẫn file tạm thuộc môi trường job; job khác cần được cấp biến phù hợp của chính nó.
- Masking, hidden, protected và environment scope có mục tiêu khác nhau; không cơ chế nào thay thế việc giới hạn quyền và tránh in secrets.
- Không lưu file bí mật trong artifact hoặc cache; rà soát log và xoay vòng credentials nếu nghi ngờ bị lộ.

## Câu hỏi tự kiểm tra

1. Với biến kiểu file tên `KUBECONFIG_FILE`, giá trị của biến môi trường là nội dung kubeconfig hay đường dẫn đến file? Giải thích.
2. Vì sao biến `APP_ENV=staging` phù hợp với kiểu giá trị trong khi kubeconfig thường phù hợp với kiểu file?
3. Có thể khai báo trực tiếp một biến type File bằng từ khóa `variables` trong .gitlab-ci.yml không?
4. Vì sao job tiếp theo không nên mặc định sử dụng lại đường dẫn file tạm của job trước?
5. Nếu job có thể đọc private key nhưng cần tránh làm lộ khóa, bạn sẽ cấu hình biến và gọi công cụ ký như thế nào?

