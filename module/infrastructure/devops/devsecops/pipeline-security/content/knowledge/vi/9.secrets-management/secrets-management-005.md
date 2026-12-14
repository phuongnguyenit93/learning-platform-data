# Rủi ro khi bí mật xuất hiện trong biến môi trường, tệp và đối số lệnh

Secret trong pipeline CI/CD thường được cấp cho job để truy cập repository, registry, cloud, hệ thống ký hoặc môi trường triển khai. Secret có thể là token, mật khẩu, private key, chứng thư, webhook secret, chuỗi kết nối hoặc dữ liệu xác thực khác. Việc đưa secret vào một bước tự động là cần thiết trong một số quy trình, nhưng cách truyền và lưu trữ quyết định secret có thể bị lộ ở đâu.

Ba vị trí xuất hiện thường gặp là biến môi trường, tệp và đối số dòng lệnh. Mỗi vị trí có cách rò rỉ riêng. Biến môi trường có thể được kế thừa bởi tiến trình con và xuất hiện trong dump hoặc thông tin chẩn đoán. Tệp có thể bị đọc từ workspace, cache, artifact, backup hoặc bởi job chạy sau. Đối số lệnh có thể xuất hiện trong danh sách tiến trình, log, lịch sử shell hoặc hệ thống giám sát. Việc nền tảng CI che một chuỗi secret trong log không loại bỏ các đường rò rỉ này.

Mục tiêu của bài học là thiết kế cách cấp secret sao cho chỉ đúng tiến trình cần dùng mới có thể truy cập, trong thời gian ngắn nhất, với phạm vi quyền nhỏ nhất. Cần xem xét cả đường đi của secret trước, trong và sau khi lệnh chạy: secret đến từ đâu, được truyền bằng cách nào, tiến trình nào nhận được, dữ liệu có bị sao chép hay ghi ra đĩa không và bằng chứng nào cho thấy secret đã được xử lý an toàn.

## 1. Xác định vòng đời và bề mặt phơi nhiễm của secret

Một secret thường đi qua nhiều thành phần trước khi được sử dụng:

1. Người quản trị hoặc hệ thống cấp secret trong secret manager.
2. Nền tảng CI/CD lấy secret theo danh tính của job.
3. Workflow chuyển secret vào môi trường thực thi hoặc tệp cấu hình.
4. Shell, action, script hoặc công cụ build nhận secret.
5. Tiến trình con có thể kế thừa hoặc sao chép secret.
6. Công cụ có thể ghi dữ liệu vào log, cache, workspace, dump hoặc artifact.
7. Job kết thúc nhưng runner, tiến trình hoặc tệp tạm có thể còn tồn tại.
8. Secret được xoay vòng hoặc thu hồi khi không còn cần thiết.

Mỗi bước là một điểm có thể lộ thông tin. Cần lập bản đồ đường đi của secret thay vì chỉ kiểm tra nơi lưu ban đầu.

| Vị trí | Cách secret có thể xuất hiện | Rủi ro chính |
|---|---|---|
| Biến môi trường | Environment của job hoặc tiến trình con | Kế thừa ngoài dự kiến, dump, chẩn đoán, quyền đọc tiến trình |
| Đối số lệnh | Tham số sau tên chương trình | Process listing, audit, telemetry, log thực thi |
| Tệp cấu hình | File .env, config, credential file | Workspace, quyền file, backup, cache, artifact |
| Standard input | Dữ liệu gửi vào stdin | Công cụ hoặc wrapper có thể ghi lại dữ liệu; tiến trình trung gian có thể đọc |
| Pipe hoặc file descriptor | Luồng dữ liệu giữa các tiến trình | Quyền kế thừa descriptor, debug output hoặc tiến trình không mong muốn |
| Log và báo cáo | Output của shell, test, build, debug | Lộ trực tiếp hoặc sau khi encode/format |
| Cache và artifact | File hoặc layer được lưu để tái sử dụng | Secret tồn tại lâu hơn job và được chia sẻ sang job khác |
| Crash dump và telemetry | Snapshot bộ nhớ hoặc dữ liệu chẩn đoán | Secret trong memory có thể bị ghi ra hệ thống lưu trữ |

Một secret không cần được in nguyên văn mới bị lộ. Nó có thể được encode Base64, chia thành nhiều phần, nối vào URL, chuyển thành JSON, ghi trong stack trace hoặc gửi ra endpoint bên ngoài. Vì vậy, kiểm soát chính là hạn chế khả năng tiếp cận và ngăn dữ liệu nhạy cảm đi vào các kênh không cần thiết.

## 2. Rủi ro khi truyền secret qua biến môi trường

Biến môi trường thuận tiện cho nhiều công cụ vì ứng dụng có thể đọc cấu hình mà không cần tham số lệnh. Tuy nhiên, environment là một tập dữ liệu gắn với tiến trình và thường được kế thừa bởi tiến trình con. Khi một job có nhiều bước hoặc chạy script không tin cậy, secret có thể đi xa hơn dự kiến.

Các rủi ro chính:

- **Kế thừa sang tiến trình con:** script gọi công cụ khác có thể truyền toàn bộ environment hoặc một phần environment cho tiến trình mới.
- **Đọc bởi tiến trình cùng quyền:** trên một số hệ điều hành và cấu hình, tiến trình có quyền phù hợp có thể đọc thông tin môi trường của tiến trình khác.
- **Xuất hiện trong dump:** crash dump, core dump, memory snapshot hoặc công cụ chẩn đoán có thể ghi nội dung environment và bộ nhớ.
- **Debug và telemetry:** framework, action hoặc script có thể in environment để chẩn đoán lỗi.
- **Runner dùng chung:** nếu job không được cô lập đúng, tiến trình khác có thể tiếp cận dữ liệu hoặc tài nguyên còn tồn tại.
- **Environment quá rộng:** secret được khai báo ở cấp workflow có thể sẵn có cho nhiều job hoặc bước không cần sử dụng.

Không phải mọi nền tảng đều cho phép người dùng thông thường đọc environment của mọi tiến trình. Quyền đọc phụ thuộc hệ điều hành, namespace, container, user, runner và cơ chế cô lập. Tuy nhiên, khi mã không tin cậy chạy trong cùng job hoặc cùng tài khoản thực thi, cần giả định nó có thể đọc environment mà job được cấp.

### 2.1 Giới hạn phạm vi environment

- Chỉ ánh xạ secret vào job cần sử dụng, không khai báo ở cấp workflow nếu nhiều job không cần.
- Đưa secret vào đúng bước sử dụng khi nền tảng hỗ trợ, thay vì giữ trong toàn bộ job.
- Tách job chạy mã pull request không tin cậy khỏi job có secret.
- Dùng runner tạm thời và cô lập theo mức độ tin cậy.
- Xóa biến khỏi environment của tiến trình sau khi hoàn tất nếu ứng dụng và nền tảng cho phép; không coi thao tác này là bảo đảm xóa mọi bản sao trong bộ nhớ.
- Tắt hoặc giới hạn dump, shell tracing và debug output trên runner xử lý secret.
- Không truyền toàn bộ environment vào tiến trình con nếu chỉ một số biến cần thiết.

Ví dụ cấu hình GitHub Actions minh họa việc giới hạn secret vào một bước:

~~~yaml
jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Publish package
        env:
          REGISTRY_TOKEN: SECRET_VALUE_FROM_CI
        run: ./scripts/publish.sh
~~~

Ví dụ chỉ minh họa phạm vi khai báo. Trong workflow thực tế, giá trị cần được tham chiếu từ secret store của nền tảng. Cần xác minh hành vi của shell, script và công cụ được gọi. Nếu script chạy lệnh con hoặc bật debug, secret vẫn có thể bị kế thừa hoặc ghi ra ngoài. Job publish cũng phải được giới hạn trigger và quyền để mã không tin cậy không thể chạy bước này.

## 3. Biến môi trường không phải một kho bí mật

Tên biến môi trường không làm cho giá trị trở nên an toàn. Một biến có thể được bảo vệ khi hiển thị trong giao diện nhưng vẫn tồn tại trong môi trường của tiến trình.

Cần phân biệt:

- **Lưu trữ secret:** nơi giữ giá trị được mã hóa và kiểm soát truy cập.
- **Phân phối secret:** cơ chế đưa secret đến workload.
- **Sử dụng secret:** tiến trình đọc và sử dụng giá trị.
- **Quan sát tiến trình:** hệ điều hành, runner, agent giám sát hoặc tiến trình khác có thể xem thông tin gì.
- **Lưu giữ sau sử dụng:** secret có còn trong memory, dump, file hoặc log sau khi job kết thúc không.

Secret manager giải quyết phần lưu trữ và cấp phát, nhưng không tự bảo vệ mọi nơi secret xuất hiện sau khi được phân phối. Nếu secret manager đưa giá trị vào environment của job, các rủi ro về kế thừa, dump và debug vẫn cần được xử lý.

Không dùng environment làm cách truyền secret mặc định cho mọi công cụ. Hãy chọn cơ chế theo khả năng của công cụ: credential helper, socket, file descriptor, stdin hoặc secret mount có thể giới hạn phạm vi tốt hơn trong một số trường hợp. Dù dùng cơ chế nào, cần kiểm tra liệu wrapper hoặc công cụ có sao chép dữ liệu sang log, tệp hoặc tiến trình con hay không.

## 4. Rủi ro khi truyền secret qua đối số dòng lệnh

Đối số dòng lệnh thường dễ viết và dễ kiểm tra, nhưng secret đặt trực tiếp sau tên chương trình có thể bị lộ qua nhiều kênh.

Ví dụ không an toàn:

~~~bash
deploy-tool login --token "$DEPLOY_TOKEN"
~~~

Tùy hệ điều hành và cấu hình, đối số có thể xuất hiện trong:

- Danh sách tiến trình, chẳng hạn công cụ hiển thị command line đang chạy.
- Bảng quản lý tiến trình của hệ điều hành hoặc container runtime.
- Log của runner, agent giám sát, EDR hoặc công cụ kiểm toán lệnh.
- Shell tracing hoặc debug output.
- Lịch sử shell nếu lệnh được nhập trực tiếp hoặc được ghi lại.
- Báo cáo lỗi, crash report hoặc telemetry của ứng dụng.
- Hệ thống quản lý tác vụ hoặc orchestration lưu nguyên command line.

Ngay cả khi shell thay biến thành giá trị trước khi chạy chương trình, tiến trình đích thường nhận giá trị đã mở rộng trong argv. Do đó, viết token trong dấu ngoặc kép không làm cho nó biến mất khỏi danh sách đối số. Dùng biến shell giúp tránh hard-code trong source nhưng không giải quyết việc secret được truyền qua argv.

### 4.1 Cách truyền an toàn hơn

Ưu tiên cơ chế được công cụ hỗ trợ theo thứ tự phù hợp:

- Dùng credential helper hoặc cơ chế đăng nhập workload identity để công cụ tự lấy credential.
- Dùng stdin nếu công cụ đọc secret từ luồng chuẩn và không ghi lại nội dung.
- Dùng file descriptor hoặc socket có quyền truy cập giới hạn nếu công cụ hỗ trợ.
- Dùng secret file được mount với quyền đọc hạn chế nếu công cụ bắt buộc cần đường dẫn file.
- Dùng environment chỉ cho tiến trình cần thiết, sau khi đánh giá kế thừa và quan sát tiến trình.
- Chỉ dùng argv cho dữ liệu không nhạy cảm hoặc khi công cụ có cơ chế bảo vệ được xác minh rõ ràng.

Ví dụ truyền qua stdin, nếu công cụ hỗ trợ:

~~~bash
printf '%s' "$DEPLOY_TOKEN" | deploy-tool login --token-stdin
~~~

Đây chỉ là mẫu minh họa; tên tùy chọn phụ thuộc công cụ. Cần xác minh rằng công cụ đọc từ stdin mà không ghi dữ liệu vào log, tệp tạm hoặc telemetry. Không thay tùy chọn nhận token bằng tùy chọn stdin một cách máy móc nếu công cụ không hỗ trợ.

Nếu công cụ không hỗ trợ cách truyền an toàn hơn, hãy đánh giá wrapper hoặc credential helper được nhà cung cấp hỗ trợ. Không tự tạo wrapper phức tạp mà không kiểm thử hành vi log, process và file.

## 5. Rủi ro khi lưu secret trong tệp

Một số công cụ chỉ nhận credential từ file cấu hình hoặc file key. File có thể cần thiết, nhưng nếu đặt trong workspace chung hoặc đường dẫn mặc định, nó có thể bị thu thập cùng mã nguồn, cache hoặc artifact.

Các rủi ro gồm:

- File được tạo trong repository hoặc thư mục build và vô tình được commit.
- File bị đóng gói vào artifact, container image hoặc archive.
- File được đưa vào cache để tái sử dụng giữa job.
- File có quyền đọc rộng, cho phép tiến trình khác truy cập.
- File tồn tại sau khi job kết thúc hoặc runner được tái sử dụng.
- File được sao chép vào backup, snapshot hoặc hệ thống đồng bộ.
- Tệp tạm bị theo dõi bởi antivirus, indexing hoặc công cụ chẩn đoán.
- Symlink hoặc path traversal khiến file được ghi vào vị trí ngoài dự kiến.
- Crash dump hoặc log chứa nội dung file khi công cụ báo lỗi.

Không đặt secret trong file nằm dưới thư mục source nếu có thể tránh. Nếu bắt buộc, dùng thư mục tạm riêng của job, không nằm trong vùng được upload hoặc cache, và bảo đảm quyền truy cập chỉ dành cho user thực thi.

## 6. Quyền file, thư mục tạm và vòng đời tệp bí mật

Khi công cụ yêu cầu file, cần quản lý cả quyền file lẫn thư mục cha. Quyền file chặt không đủ nếu thư mục có thể bị người dùng khác thay thế, tạo symlink hoặc đọc danh sách file.

Các biện pháp:

1. Tạo file trong thư mục tạm riêng của job hoặc secret mount do nền tảng quản lý.
2. Tạo thư mục với quyền chỉ user của job truy cập được.
3. Đặt quyền file tối thiểu, ví dụ chỉ chủ sở hữu đọc.
4. Tạo file theo cách tránh race condition; ưu tiên API tạo file an toàn thay vì đoán tên rồi ghi.
5. Không dùng tên file cố định trong thư mục dùng chung nếu nhiều job có thể chạy đồng thời.
6. Tránh theo symlink không tin cậy khi ghi file secret.
7. Không upload thư mục tạm, cache hoặc workspace chứa secret.
8. Dọn file khi hoàn tất và xử lý cả đường thoát lỗi, timeout, cancel.
9. Hủy runner hoặc volume tạm thời sau job nếu môi trường có thể chứa dữ liệu nhạy cảm.
10. Kiểm tra log, artifact và cache để xác nhận file không bị sao chép ra nơi khác.

Ví dụ trên hệ thống Unix:

~~~bash
umask 077
secret_file="$(mktemp)"
trap 'rm -f "$secret_file"' EXIT
printf '%s' "$DEPLOY_KEY" > "$secret_file"
chmod 600 "$secret_file"
deploy-tool --key-file "$secret_file"
~~~

Ví dụ này giảm khả năng người dùng khác đọc file trong lúc job chạy và xóa tên file khi shell thoát. Nó không bảo đảm dữ liệu đã bị xóa vật lý khỏi SSD, snapshot hoặc backup; cũng không bảo vệ nếu tiến trình khác chạy cùng user hoặc file đã bị sao chép. Với dữ liệu nhạy cảm, ưu tiên secret mount hoặc volume tạm thời do nền tảng quản lý, kết hợp runner cô lập và không lưu cache.

Trên Windows, cần dùng ACL để giới hạn quyền đọc file cho identity của job, tạo file trong thư mục tạm riêng và dọn dẹp trong khối xử lý finally hoặc cơ chế cleanup tương đương. Xóa file bằng lệnh thông thường không bảo đảm xóa vật lý khỏi mọi bản sao hoặc snapshot.

## 7. Không đưa secret vào Docker build context hoặc image layer

Container build tạo thêm bề mặt phơi nhiễm. Nếu secret được đặt trong build context, COPY, ARG, ENV hoặc command trong Dockerfile, nó có thể bị lưu trong layer, image metadata, build log hoặc cache.

Tránh các cách sau:

~~~dockerfile
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN
COPY .env /app/.env
RUN deploy-tool login --token "$REGISTRY_TOKEN"
~~~

Các rủi ro:

- ARG hoặc ENV có thể xuất hiện trong metadata hoặc cấu hình image tùy cách build.
- COPY đưa file secret vào layer; xóa file ở layer sau không loại bỏ dữ liệu ở layer trước.
- Build log có thể in giá trị hoặc lệnh đã mở rộng.
- Build cache có thể giữ dữ liệu từ bước có secret.
- Image được đẩy lên registry có thể phân phối secret cho người tải image.
- Context chứa file không cần thiết có thể làm secret bị gửi tới builder.

Ưu tiên secret mount dành riêng cho build, chẳng hạn cơ chế BuildKit secret mount khi nền tảng hỗ trợ. Secret chỉ được mount vào đúng bước và không trở thành một phần của layer kết quả. Cần xác minh command trong bước build không sao chép secret vào output hoặc log.

Ví dụ minh họa:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=registry_token \
    deploy-tool login --token-file /run/secrets/registry_token
~~~

Cấu hình build cần truyền secret qua cơ chế secret mount của builder và bảo đảm công cụ đọc file mà không đóng gói nó vào output. Cú pháp và khả năng hỗ trợ tùy phiên bản builder. Hãy kiểm tra image cuối, layer, build cache và log sau khi build.

Dùng .dockerignore hoặc cơ chế tương đương để loại file secret khỏi build context, nhưng không xem đó là biện pháp duy nhất. Nếu file đã được đưa vào context hoặc layer, cần đánh giá khả năng lộ lọt và xử lý như credential bị phơi nhiễm.

## 8. Rủi ro từ shell, quoting và mở rộng biến

Shell có thể mở rộng biến, diễn giải ký tự đặc biệt và truyền dữ liệu sang tiến trình con. Sai sót trong quoting hoặc xử lý chuỗi có thể làm secret xuất hiện trong lệnh, log hoặc file.

Các tình huống cần tránh:

- Bật chế độ trace như set -x khiến shell in lệnh sau khi mở rộng biến.
- Dùng echo hoặc Write-Output để kiểm tra secret.
- Dùng eval với chuỗi có chứa secret hoặc input không tin cậy.
- Nối secret vào URL, query string hoặc đối số lệnh.
- Đưa secret vào command substitution rồi ghi kết quả vào log.
- Ghi toàn bộ environment hoặc config khi xử lý lỗi.
- Dùng shell script chung có thể được gọi từ job không tin cậy.
- Truyền secret qua biến global hoặc file cấu hình không giới hạn phạm vi.

Ví dụ shell không an toàn:

~~~bash
set -x
curl -H "Authorization: Bearer $API_TOKEN" https://service.example/api
~~~

Dù header được quote, trace có thể in command sau khi biến được mở rộng. Cần tắt trace tại vùng sử dụng secret và tránh bật debug toàn cục trong job có credential.

PowerShell cũng có các kênh tương tự: transcript, verbose/debug output, exception message, command history và log của module. Không ghi secret vào output pipeline hoặc transcript. Cần kiểm soát các tùy chọn logging và xử lý lỗi theo môi trường thực thi thực tế.

## 9. Log masking không phải ranh giới bảo mật

Nền tảng CI/CD thường hỗ trợ che giá trị secret đã đăng ký khỏi log. Tính năng này hữu ích để giảm lộ lọt vô ý, nhưng không thể thay thế kiểm soát truy cập.

Các giới hạn phổ biến:

- Masking chỉ nhận diện giá trị đã đăng ký hoặc các dạng biểu diễn mà nền tảng biết.
- Giá trị đã encode, nối, chia nhỏ hoặc biến đổi có thể không được che.
- Secret có thể xuất hiện trong file artifact, cache, telemetry hoặc process listing mà không đi qua bộ lọc log.
- Một tiến trình độc hại có thể gửi secret ra mạng hoặc mã hóa nó trước khi output.
- Secret có thể bị ghi trong exception, crash dump hoặc log của công cụ bên ngoài.
- Masking không thu hồi credential đã bị lộ.

Không dùng masking như lý do để cấp secret cho job chạy mã không tin cậy. Các nguyên tắc an toàn:

- Không chủ động in secret, kể cả để debug.
- Không đưa secret vào tên job, annotation, output, summary hoặc tên artifact.
- Không lưu secret trong log có cấu trúc hoặc report test.
- Tắt shell tracing và chế độ debug khi xử lý credential.
- Dùng dữ liệu giả trong kiểm thử và xác minh masking riêng.
- Nếu secret đã xuất hiện trong log, coi như đã phơi nhiễm và thực hiện revoke/rotate.

## 10. Các kênh rò rỉ ngoài log chính

Một cuộc rà soát secret cần xem xét nhiều nơi mà pipeline hoặc runner lưu thông tin:

| Kênh | Vì sao có thể chứa secret | Kiểm soát |
|---|---|---|
| Process table | argv và một số thông tin tiến trình có thể quan sát được | Không truyền secret qua argv; cô lập user/process |
| Shell history | Lệnh được nhập hoặc ghi lại | Không nhập secret trực tiếp; tắt history trong tác vụ phù hợp |
| Runner diagnostics | Environment, command và output được ghi khi debug | Giới hạn debug, bảo vệ log và xóa dữ liệu nhạy cảm |
| Crash/core dump | Bộ nhớ tiến trình có thể chứa secret | Hạn chế dump, bảo vệ dump và thời hạn lưu |
| Workspace | File config hoặc credential tạm | Thư mục riêng, quyền hạn chế, cleanup |
| Cache | File hoặc thư mục được lưu để tái sử dụng | Loại secret khỏi cache; phân vùng cache theo trust boundary |
| Artifact | File secret bị đóng gói cùng output | Allowlist file cần publish, quét artifact |
| Container layer | Secret được ghi trong layer hoặc metadata | Secret mount, loại khỏi context, kiểm tra layer/cache |
| Test report | Test framework ghi request, config hoặc exception | Redact dữ liệu nhạy cảm và dùng fixture giả |
| Telemetry/EDR | Command line hoặc môi trường được thu thập | Cấu hình thu thập tối thiểu và kiểm soát truy cập |
| Backup/snapshot | Workspace hoặc volume được sao lưu | Không lưu secret ở volume bền vững; quản lý retention |
| Clipboard hoặc terminal transcript | Người vận hành sao chép và ghi lại lệnh | Tránh thao tác thủ công với secret; dùng secret manager |

Không phải mọi kênh đều tồn tại trên mọi runner. Cần xác định chính sách thực tế của hệ điều hành, agent, nhà cung cấp CI và công cụ bảo mật endpoint.

## 11. Tách job và tiến trình theo mức độ tin cậy

Nếu một job chạy cả mã không tin cậy và bước dùng secret, mã không tin cậy có thể tìm cách đọc secret từ environment, file, tiến trình hoặc workspace. Cách giảm rủi ro hiệu quả là tách các giai đoạn có mức tin cậy khác nhau.

Một mô hình tham khảo:

- Job kiểm tra pull request: không có secret phát hành, token read-only, runner tạm thời.
- Job build từ nhánh được bảo vệ: quyền đọc source và dependency; output được gắn commit SHA.
- Job publish: chỉ nhận credential registry cần thiết, sau khi security gate đạt.
- Job deploy: nhận workload identity riêng sau khi artifact được xác minh và approval hoàn tất.
- Job ký: dùng signing service hoặc KMS/HSM với quyền ký giới hạn theo artifact và workflow.

Không chia sẻ environment, workspace, cache hoặc volume ghi được giữa job không tin cậy và job có quyền cao. Nếu cần truyền output, chỉ truyền artifact đã được định danh và kiểm tra; không truyền toàn bộ thư mục làm việc có thể chứa secret.

Trong cùng một job, giới hạn secret vào bước cần sử dụng. Tách script có quyền cao khỏi các bước cài dependency hoặc chạy test do mã nguồn kiểm soát. Nếu công cụ build tự thực thi hook hoặc plugin, cần xem nó như mã có thể đọc mọi credential mà tiến trình có quyền truy cập.

## 12. Xử lý secret trong công cụ và hệ thống con

Nhiều công cụ có cách nhận credential riêng. Cần đọc tài liệu và kiểm tra hành vi thay vì giả định rằng mọi tùy chọn đều an toàn.

| Công cụ hoặc loại tác vụ | Cách nhận secret nên ưu tiên | Điều cần xác minh |
|---|---|---|
| Git | Credential helper hoặc token ngắn hạn theo job | Không ghi token vào remote URL hoặc file config trong workspace |
| Cloud CLI | OIDC/workload identity hoặc credential process | Token không bị lưu trong profile hoặc cache lâu dài |
| Container registry | Credential helper hoặc stdin nếu hỗ trợ | Không ghi auth config vào artifact hoặc cache |
| Package manager | Secret config tạm hoặc credential provider | Không commit file config, không in debug |
| SSH | Agent/socket hoặc key file tạm với ACL chặt | Agent socket không bị chia sẻ; private key không nằm trong workspace |
| Database migration | Secret mount hoặc environment theo tiến trình | Connection string không xuất hiện trong argv hoặc exception |
| Signing tool | KMS/HSM hoặc signing service | Private key không được export vào runner |
| Deployment CLI | OIDC và session credential ngắn hạn | Không truyền token trực tiếp qua command line |

Nếu công cụ chỉ nhận secret qua đối số, hãy tìm chế độ stdin, file hoặc credential helper được hỗ trợ. Nếu không có, cần đánh giá rủi ro của argv trên runner thực tế, giới hạn quyền truy cập process, thời gian tồn tại và log. Ghi nhận ngoại lệ cùng biện pháp bù trừ thay vì mặc định chấp nhận.

## 13. Phát hiện secret trong source, workspace, log và artifact

Phát hiện cần bao phủ cả source lẫn dữ liệu sinh ra trong pipeline. Một secret có thể không nằm trong Git nhưng xuất hiện trong file build hoặc report.

Các lớp kiểm tra:

- Secret scanning trước khi merge và định kỳ trên lịch sử repository.
- Kiểm tra workspace sau build theo pattern hoặc scanner phù hợp.
- Quét artifact và container image trước publish.
- Kiểm tra log, test report và output của công cụ bằng quy trình không làm lộ thêm secret.
- Quét cấu hình container và build context để phát hiện file secret.
- Theo dõi secret manager và credential inventory để nhận diện token không rõ chủ sở hữu hoặc hết hạn.
- Dùng canary credential có quyền vô hại để phát hiện truy cập hoặc exfiltration khi phù hợp.
- Kiểm tra cache và thư mục tạm trong các bài kiểm thử bảo mật runner.

Scanner có thể tạo false positive và không nhận diện mọi dạng secret đã biến đổi. Vì vậy, cần có quy trình xác minh phát hiện, thu hồi credential thật khi cần và ghi lại nơi bản sao đã xuất hiện. Không đưa giá trị bí mật vào ticket; dùng fingerprint hoặc secret ID.

## 14. Thiết kế chính sách theo từng vị trí truyền secret

Có thể sử dụng ma trận sau khi review workflow:

| Vị trí truyền | Khi nào có thể chấp nhận | Kiểm soát bắt buộc |
|---|---|---|
| Environment của một bước | Công cụ yêu cầu biến môi trường và job được tin cậy | Phạm vi bước hẹp, không có mã không tin cậy, tắt trace, hạn chế tiến trình con |
| Environment của toàn job | Nhiều bước thực sự cần cùng secret | Chứng minh tất cả bước đều tin cậy; không chia sẻ job với test hoặc script không tin cậy |
| Command-line argument | Không có cơ chế khác và runner/process được kiểm soát | Đánh giá process visibility, tránh log/history, TTL rất ngắn, ngoại lệ được ghi nhận |
| Tệp tạm | Công cụ chỉ nhận file hoặc cần cấu hình file | Thư mục riêng, ACL/permission tối thiểu, không cache/artifact, cleanup và runner tạm thời |
| Secret mount | Nền tảng/builder hỗ trợ mount có kiểm soát | Chỉ mount vào bước cần thiết, không copy vào output, kiểm tra layer/cache |
| Standard input | Công cụ hỗ trợ đọc secret từ stdin | Xác minh công cụ không log hoặc lưu input, không để pipe bị tiến trình ngoài đọc |
| Workload identity | Dịch vụ đích hỗ trợ federation | Trust policy hẹp, audience chính xác, TTL và role tối thiểu |

Nếu một vị trí có thể bị truy cập bởi mã chưa tin cậy, không nên cấp secret vào đó. Hãy thay đổi kiến trúc hoặc tách job trước khi mở quyền.

## 15. Ứng phó khi secret xuất hiện trong argv, environment hoặc file

Khi phát hiện secret xuất hiện ở nơi không được phép, hãy coi credential đó có khả năng bị lộ. Việc chỉ xóa dòng log hoặc file không bảo đảm không có bản sao khác.

Quy trình tham khảo:

1. **Nhận diện secret:** xác định secret ID, loại credential, issuer, owner, scope và thời điểm có thể bị phơi nhiễm.
2. **Xác định kênh:** environment, argv, workspace, file tạm, cache, artifact, log, dump hay telemetry.
3. **Bảo toàn bằng chứng:** ghi lại run ID, process, file path, artifact digest, log location và thời điểm; không sao chép giá trị secret.
4. **Containment:** revoke token/key, disable principal hoặc giới hạn quyền tại issuer/resource server.
5. **Dừng nguồn tiếp tục lộ:** tắt debug, dừng job, cô lập runner hoặc ngăn upload artifact/cache.
6. **Tìm bản sao:** rà soát workspace, cache, artifact, image layer, log, report, dump, backup và hệ thống telemetry.
7. **Thay credential:** cấp mới với quyền hẹp hơn và cập nhật consumer đã xác minh.
8. **Kiểm tra sử dụng bất thường:** xem audit của repository, registry, cloud và dịch vụ đích.
9. **Xác minh khắc phục:** thử credential cũ phải bị từ chối; xác nhận các bản sao đã được xử lý theo chính sách.
10. **Phòng ngừa tái diễn:** sửa workflow, script, runner hoặc cách truyền secret; thêm kiểm thử và scanner.

Nếu secret đã xuất hiện trong Git history hoặc artifact đã phân phối, xóa bản hiện tại không đủ. Credential phải được thu hồi hoặc xoay vòng, và các bản sao phải được xử lý theo chính sách retention, backup và incident response.

## 16. Kiểm thử và bằng chứng xác minh

Một thiết kế an toàn cần được kiểm thử trong môi trường đại diện. Nên dùng credential thử nghiệm có quyền thấp, không dùng secret production để thử các kênh rò rỉ.

Ma trận kiểm thử gợi ý:

| Trường hợp | Kết quả mong muốn |
|---|---|
| Job không cần secret | Environment và file không chứa secret đó |
| Job pull request từ fork | Không nhận secret phát hành hoặc cloud credential |
| Bước sử dụng secret | Chỉ bước cần thiết nhận giá trị |
| Shell tracing/debug bật nhầm | Policy hoặc kiểm tra cấu hình phát hiện và chặn |
| Secret được truyền qua argv | Scanner/policy phát hiện; thiết kế thay bằng cơ chế an toàn hơn |
| File secret được tạo | Quyền đọc giới hạn, không nằm trong workspace được upload |
| Job bị cancel hoặc timeout | Cleanup được gọi; runner tạm thời bị hủy |
| Cache được tạo | Không chứa file hoặc biến secret |
| Artifact được publish | Không chứa credential hoặc file cấu hình bí mật |
| Container image được build | Không có secret trong layer, config hoặc metadata |
| Credential xuất hiện trong log thử nghiệm | Cảnh báo và quy trình revoke được kích hoạt |
| Secret cũ bị thu hồi | Resource server từ chối credential cũ |
| Runner được tái sử dụng | Không còn tiến trình, file hoặc dữ liệu của job trước |

Bằng chứng có thể gồm workflow permission, cấu hình secret mapping, runner image, ACL/permission file, kết quả quét artifact, log audit, kết quả thử credential cũ và xác nhận cache không chứa secret. Bằng chứng cần gắn với run ID và commit SHA để có thể kiểm toán.

Không chứng minh an toàn bằng cách in secret ra log để xem masking có hoạt động. Dùng secret giả hoặc canary không có quyền nhạy cảm để kiểm tra cơ chế che và phát hiện.

## 17. Các chỉ số quản lý rủi ro secret

Một số chỉ số có thể theo dõi:

- Tỷ lệ job không tin cậy không nhận secret.
- Tỷ lệ secret chỉ được ánh xạ ở job hoặc bước cần thiết.
- Số workflow dùng shell trace, PowerShell transcript hoặc debug mode trong vùng có credential.
- Số secret xuất hiện trong argv theo kết quả kiểm tra cấu hình.
- Số file secret được tạo trong workspace hoặc thư mục có thể upload.
- Tỷ lệ runner tạm thời và có cleanup sau job.
- Số artifact/cache bị phát hiện chứa file nhạy cảm.
- Thời gian từ phát hiện secret exposure đến revoke.
- Tỷ lệ credential cũ bị từ chối sau khi thu hồi.
- Số ngoại lệ về truyền secret qua argv hoặc file chưa có thời hạn.
- Tỷ lệ workflow được kiểm thử về cleanup khi cancel/timeout.

Các chỉ số cần được xem xét cùng chất lượng bằng chứng. Không nên tối ưu số phát hiện thấp bằng cách tắt scanner hoặc bỏ qua vùng dữ liệu. Một quy trình tốt có thể phát hiện nhiều vấn đề ban đầu, sau đó giảm dần khi kiến trúc truyền secret được cải thiện.

## 18. Những sai lầm thường gặp

- **Cho rằng environment an toàn vì không hiển thị trên giao diện:** tiến trình con hoặc dump vẫn có thể chứa secret.
- **Đưa token trực tiếp vào argv:** để lộ qua process listing, telemetry hoặc log thực thi.
- **Dùng file secret trong workspace:** file bị đưa vào cache, artifact hoặc backup.
- **Xóa secret ở layer sau của Dockerfile:** dữ liệu vẫn có thể tồn tại trong layer trước.
- **Tin log masking:** bỏ qua đường rò rỉ ngoài log hoặc dạng secret đã biến đổi.
- **Bật shell trace trong job phát hành:** lệnh sau khi mở rộng biến có thể chứa giá trị secret.
- **Cấp secret ở cấp workflow:** job không liên quan hoặc mã không tin cậy có thể tiếp cận.
- **Dùng chung runner và workspace:** dữ liệu còn lại từ job trước có thể bị job sau đọc.
- **Chỉ xóa file khi thành công:** đường lỗi, cancel hoặc timeout bỏ qua cleanup.
- **Không kiểm tra công cụ bên thứ ba:** CLI, action hoặc test framework có thể log cấu hình và credential.
- **Chỉ xóa bản sao mà không revoke:** token vẫn hợp lệ ở hệ thống đích.
- **Không kiểm tra artifact và cache:** secret đã rời runner nhưng chưa được phát hiện.

## 19. Tiêu chí hoàn thành một vòng bảo vệ secret

Một workflow có thể được xem là xử lý secret có kiểm soát khi:

1. Mỗi secret có owner, mục đích, scope và nguồn cấp rõ ràng.
2. Secret chỉ được cấp cho job và bước cần thiết.
3. Job xử lý mã không tin cậy không nhận credential nhạy cảm.
4. Cách truyền qua environment, argv, file, stdin hoặc mount được lựa chọn theo khả năng công cụ và rủi ro thực tế.
5. Không có secret trong command line, shell history, debug log hoặc telemetry không được bảo vệ.
6. File secret có quyền tối thiểu, nằm ngoài vùng upload/cache và được cleanup khi kết thúc.
7. Container build không đưa secret vào context, layer, image metadata hoặc cache.
8. Runner được cô lập và có quy trình xử lý cancel, timeout, crash.
9. Log masking chỉ là lớp bổ sung; quyền truy cập và khả năng exfiltration được kiểm soát riêng.
10. Artifact, cache, report và dump được kiểm tra theo chính sách.
11. Có runbook revoke/rotate và bằng chứng credential cũ bị từ chối.
12. Các kiểm thử dương/âm chứng minh secret không xuất hiện ở nơi không được phép.

Nếu chưa thể loại bỏ một cách truyền có rủi ro, hãy ghi rõ công cụ, lý do, phạm vi, biện pháp bù trừ, chủ sở hữu và ngày xem xét. Không đánh dấu rủi ro đã xử lý chỉ vì giá trị được che trong log.

## 20. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế và rà soát cách truyền secret:

- **OWASP Secrets Management Cheat Sheet:** nguyên tắc lưu trữ, cấp phát, sử dụng, xoay vòng và thu hồi secret.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro và biện pháp bảo vệ pipeline, runner và credential.
- **GitHub Actions – Secure use reference:** hướng dẫn bảo vệ secret, token, workflow và dữ liệu đầu vào.
- **GitHub Actions – Using secrets in GitHub Actions:** cách tham chiếu secret và các giới hạn liên quan đến log masking.
- **Docker Build documentation – Build secrets:** cơ chế truyền secret an toàn vào bước build mà không đưa secret vào image layer.
- **NIST SP 800-53 Rev. 5:** các kiểm soát về bảo vệ thông tin xác thực, phân quyền, audit và giám sát.
- **CIS Controls:** thực hành quản lý tài khoản, kiểm soát truy cập và bảo vệ dữ liệu.

Hành vi cụ thể của environment, process listing, file permission, dump và secret mount phụ thuộc hệ điều hành, runner, container runtime và nhà cung cấp CI/CD. Hãy kiểm tra tài liệu hiện hành và thử nghiệm trên runner đại diện. Mục tiêu là bảo đảm secret chỉ xuất hiện trong phạm vi tiến trình và thời gian cần thiết, không đi vào log, artifact, cache hoặc các kênh lưu giữ ngoài dự kiến.
