# Lưu nhật ký cần thiết và tránh in dữ liệu bí mật

Khi một job trong GitLab CI/CD chạy, log là nguồn thông tin đầu tiên giúp nhóm biết điều gì đã xảy ra. Log tốt cho biết job bắt đầu lúc nào, đang xử lý bước nào, kết quả ra sao và cần điều tra ở đâu khi có lỗi. Nhưng log cũng có thể trở thành nơi rò rỉ mật khẩu, token, khóa truy cập hoặc dữ liệu người dùng nếu script in quá nhiều thông tin.

Trong GitLab, nội dung job ghi ra standard output (stdout) và standard error (stderr) được Runner thu thập thành job log, còn gọi là job trace. Người có quyền truy cập job có thể đọc log trong giao diện GitLab hoặc tải xuống để phân tích. Vì vậy, mọi lệnh `echo`, `printf`, thông báo lỗi và chế độ debug trong script cần được xem như dữ liệu có thể được lưu lại và chia sẻ theo quyền của dự án.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml. Người học sẽ biết cách ghi log đủ để chẩn đoán pipeline, bảo vệ dữ liệu bí mật trong script, hiểu giới hạn của tính năng masking và xử lý an toàn khi cần bật chế độ gỡ lỗi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích job log được tạo từ đầu ra của script và Runner như thế nào.
- Chọn thông tin cần ghi để theo dõi tiến trình và điều tra lỗi.
- Nhận diện các lệnh và chế độ debug có thể vô tình làm lộ secrets.
- Quản lý biến nhạy cảm bằng CI/CD variables với phạm vi và quyền phù hợp.
- Giải thích masking có tác dụng gì và vì sao không thể xem masking là biện pháp bảo mật duy nhất.
- Viết script có thông báo lỗi hữu ích mà không in giá trị bí mật.

## Job log được tạo như thế nào?

Khi GitLab tạo job, GitLab Runner nhận công việc và thực thi các lệnh được khai báo trong `script`, cùng những phần liên quan như `before_script` và `after_script`. Đầu ra mà các lệnh ghi ra stdout hoặc stderr được thu thập và hiển thị trong log của job.

Ví dụ, lệnh sau ghi một thông báo thông thường:

~~~yaml
check:
  stage: test
  script:
    - echo "Starting unit tests"
    - ./scripts/test.sh
    - echo "Unit tests completed"
~~~

Các dòng thông báo và kết quả mà `test.sh` ghi ra sẽ xuất hiện trong job log. Nếu lệnh trả về mã thoát khác 0, job thường được đánh dấu thất bại; log giúp người đọc xác định bước cuối cùng đã chạy và thông tin lỗi do công cụ cung cấp.

Log không chỉ chứa nội dung do lập trình viên chủ động in. Một số lệnh hoặc công cụ có thể tự ghi thông tin ra màn hình, ví dụ trình quản lý gói, trình build, lệnh triển khai, công cụ kiểm thử hoặc chương trình kết nối dịch vụ. Chế độ shell tracing và debug của Runner còn có thể làm lộ thêm lệnh hoặc giá trị biến trong quá trình thực thi.

Do đó, cần kiểm tra cả script lẫn cách công cụ được gọi. Một script không có `echo` bí mật vẫn có thể làm lộ token nếu công cụ được cấu hình in toàn bộ HTTP headers, cấu hình kết nối hoặc dòng lệnh đã mở rộng biến.

## Ghi những gì để log hữu ích?

Mục đích của log là giúp trả lời các câu hỏi vận hành: job đang làm gì, đang xử lý phiên bản nào, bước nào hoàn tất, lỗi thuộc nhóm nào và cần kiểm tra tiếp ở đâu. Một log dễ điều tra thường có các thông tin sau:

- **Mốc tiến trình:** bắt đầu, kết thúc từng giai đoạn quan trọng và tổng kết kết quả.
- **Ngữ cảnh thực thi:** tên job, stage, môi trường, commit hoặc phiên bản đang xử lý.
- **Kết quả kiểm tra:** số lượng kiểm thử thành công/thất bại, tên bước thất bại và mã thoát.
- **Thông tin lỗi đã lọc:** loại lỗi, thành phần liên quan và mã tham chiếu để tìm log ở hệ thống khác.
- **Thời lượng:** thời gian thực hiện một bước nếu cần theo dõi hiệu năng hoặc phát hiện bước chậm bất thường.

Ví dụ, thông báo `event=tests_failed exit_code=1 commit=8ab42f1` có ích hơn câu `Something went wrong`, vì người đọc biết sự kiện, mã thoát và commit liên quan. Tuy nhiên, log không cần in toàn bộ biến môi trường, nội dung file cấu hình hoặc dữ liệu đầu vào để cung cấp ngữ cảnh.

### Dùng thông báo có cấu trúc

Một quy ước log nhất quán giúp tìm kiếm và tổng hợp kết quả dễ hơn. Có thể dùng các cặp `key=value`, JSON hoặc định dạng mà hệ thống quan sát của nhóm đang sử dụng. Ví dụ:

~~~sh
printf 'event=job_started job=%s stage=%s commit=%s\n' \
  "$CI_JOB_NAME" "$CI_JOB_STAGE" "$CI_COMMIT_SHORT_SHA"
~~~

Thông báo này ghi tên job, stage và commit ngắn. Đây là thông tin định danh hoạt động, không phải giá trị bí mật. Nếu ghi tên branch, tag hoặc dữ liệu do người dùng cung cấp, hãy cân nhắc việc chuẩn hóa ký tự xuống dòng và ký tự điều khiển để tránh tạo dòng log giả hoặc làm sai định dạng.

### Phân biệt mức độ log

Nhóm có thể thống nhất các mức như:

| Mức log | Khi nào dùng | Ví dụ |
|---|---|---|
| ERROR | Một bước không thể tiếp tục hoặc job thất bại | Không kết nối được registry; kiểm thử bắt buộc thất bại |
| WARN | Có vấn đề cần chú ý nhưng job vẫn có thể tiếp tục | Dùng phiên bản phụ thuộc sắp hết hỗ trợ |
| INFO | Tiến trình và kết quả quan trọng | Bắt đầu build; đã tạo gói; triển khai hoàn tất |
| DEBUG | Chi tiết phục vụ điều tra một vấn đề cụ thể | Thông tin chẩn đoán của thư viện hoặc công cụ |

Nên dùng INFO làm mức thông thường và chỉ bật DEBUG khi cần điều tra. Debug thường tạo lượng dữ liệu lớn hơn và có thể chứa đường dẫn nội bộ, tham số, nội dung phản hồi hoặc thông tin xác thực. Trước khi chia sẻ log debug, cần rà soát và loại bỏ dữ liệu nhạy cảm.

## Dữ liệu nào không được đưa vào log?

Không ghi các dữ liệu có thể cho phép người khác truy cập hệ thống, nhận diện người dùng hoặc tái tạo một phiên làm việc nhạy cảm. Những dữ liệu thường cần bảo vệ gồm:

- Mật khẩu, personal access token, project/group access token, deploy token và `CI_JOB_TOKEN`.
- Khóa riêng, khóa ký, chứng chỉ có chứa private key và chuỗi kết nối có thông tin đăng nhập.
- Cookie phiên, bearer token, API key, authorization header và thông tin xác thực registry.
- Nội dung file `.env`, file cấu hình bí mật, biến môi trường chứa credentials hoặc kết quả lệnh có thể in các giá trị đó.
- Dữ liệu cá nhân, dữ liệu khách hàng, nội dung request/response hoặc dữ liệu nghiệp vụ không cần thiết cho việc điều tra.

Các ví dụ sau có nguy cơ làm lộ thông tin:

~~~sh
echo "$DEPLOY_TOKEN"
printf 'Database URL: %s\n' "$DATABASE_URL"
env
printenv
set
curl -v "$API_URL"
~~~

`env`, `printenv` và `set` có thể hiển thị nhiều biến môi trường. Lệnh `curl -v` có thể in headers hoặc chi tiết kết nối. Nếu một biến chứa thông tin đăng nhập hoặc token, việc in toàn bộ giá trị sẽ đưa bí mật vào job log.

Không nên dùng thông báo lỗi chứa nguyên văn nội dung bí mật, ví dụ `Authentication failed for token abc...`. Thay vào đó, ghi loại lỗi và mã tham chiếu:

~~~sh
printf 'error=authentication_failed service=artifact_registry\n' >&2
~~~

Khi cần đối chiếu một credentials, dùng tên biến hoặc tên secret, không ghi giá trị của nó. Nếu cần xác nhận biến bắt buộc đã được cấu hình, có thể kiểm tra biến có rỗng hay không mà không in nội dung:

~~~sh
if [ -z "$DEPLOY_TOKEN" ]; then
  printf 'error=missing_required_variable name=DEPLOY_TOKEN\n' >&2
  exit 1
fi
~~~

Thông báo này cho biết biến chưa được cung cấp mà không tiết lộ giá trị của biến.

## Quản lý secrets trong GitLab CI/CD

Secrets cần được lưu và cấp cho job thông qua cơ chế quản lý biến hoặc secret phù hợp, thay vì viết trực tiếp trong `.gitlab-ci.yml`, script, file mẫu hay commit vào repository.

### CI/CD variables

GitLab hỗ trợ khai báo CI/CD variables ở các phạm vi như project, group hoặc instance. Khi cấu hình, cần chọn phạm vi nhỏ nhất đáp ứng nhu cầu. Một biến ở cấp group có thể được nhiều project sử dụng, vì vậy không nên đặt secrets dùng riêng cho một ứng dụng ở phạm vi rộng nếu không cần thiết.

Với biến nhạy cảm, xem xét các tùy chọn sau tùy phiên bản GitLab và loại biến:

- **Masked:** GitLab cố gắng che giá trị biến khi giá trị xuất hiện trong job log theo các điều kiện masking được hỗ trợ.
- **Hidden:** ở những phiên bản hỗ trợ, giá trị được ẩn trong giao diện sau khi tạo để hạn chế việc xem lại từ trang cài đặt.
- **Protected:** biến chỉ được cung cấp cho pipeline chạy trên protected branches hoặc protected tags theo cấu hình dự án.
- **Environment scope:** giới hạn biến cho các environment phù hợp, ví dụ chỉ cấp credentials triển khai staging cho job staging.
- **File type:** cung cấp nội dung biến dưới dạng file tạm và giá trị biến là đường dẫn đến file đó; hữu ích với công cụ cần đọc chứng chỉ hoặc cấu hình từ file.

Các tùy chọn này giải quyết những mục tiêu khác nhau. Masking giảm nguy cơ vô tình hiển thị giá trị; hidden hạn chế khả năng xem lại trong giao diện; protected và environment scope giới hạn nơi biến được cấp. Cần chọn theo quyền và ngữ cảnh thực tế của job.

### Ví dụ khai báo và sử dụng biến bí mật

Giả sử job triển khai cần token có tên `DEPLOY_TOKEN`. Quản trị viên dự án tạo biến trong phần CI/CD settings, bật các tùy chọn bảo vệ phù hợp và giới hạn environment nếu cần. Script chỉ sử dụng biến trong tiến trình triển khai:

~~~yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  script:
    - |
      set +x
      if [ -z "$DEPLOY_TOKEN" ]; then
        printf 'error=missing_required_variable name=DEPLOY_TOKEN\n' >&2
        exit 1
      fi

      printf 'event=deployment_started environment=%s commit=%s\n' \
        "$CI_ENVIRONMENT_NAME" "$CI_COMMIT_SHORT_SHA"

      if ./scripts/deploy.sh; then
        printf 'event=deployment_succeeded environment=%s\n' \
          "$CI_ENVIRONMENT_NAME"
      else
        result=$?
        printf 'event=deployment_failed exit_code=%s environment=%s\n' \
          "$result" "$CI_ENVIRONMENT_NAME" >&2
        exit "$result"
      fi
~~~

Script không in `DEPLOY_TOKEN`. Chương trình `deploy.sh` đọc token từ môi trường của tiến trình theo cách mà công cụ triển khai được thiết kế. `set +x` tắt shell tracing trong phần script để giảm nguy cơ lệnh bị in kèm giá trị đã mở rộng. Nếu một công cụ con có chế độ verbose riêng, cần cấu hình chế độ đó độc lập.

Job vẫn ghi được thời điểm bắt đầu, environment, commit, kết quả và mã thoát. Khi triển khai thất bại, nhóm có thể tìm nguyên nhân trong log của công cụ hoặc hệ thống triển khai bằng mã tham chiếu an toàn mà không phải in token.

### Biến dạng file

Một số công cụ cần chứng chỉ, khóa hoặc file cấu hình. Với CI/CD variable kiểu File, GitLab ghi nội dung biến vào file tạm và cung cấp đường dẫn file cho job. Script có thể truyền đường dẫn đó cho công cụ mà không in nội dung:

~~~yaml
sign_package:
  stage: package
  script:
    - |
      set +x
      test -n "$SIGNING_KEY_FILE" || {
        printf 'error=missing_signing_key_file\n' >&2
        exit 1
      }
      ./scripts/sign.sh --key-file "$SIGNING_KEY_FILE" dist/package.tar
~~~

`SIGNING_KEY_FILE` trong ví dụ là đường dẫn file do GitLab cung cấp cho biến kiểu File. Không chạy `cat "$SIGNING_KEY_FILE"` hoặc đưa nội dung file vào thông báo debug. Cần tuân thủ hướng dẫn của công cụ về quyền truy cập file và dọn dẹp dữ liệu tạm.

## Masking giúp gì và giới hạn ở đâu?

Masked variables hữu ích khi một giá trị bí mật vô tình xuất hiện nguyên dạng trong log. GitLab có thể thay giá trị đã đăng ký bằng ký hiệu che giấu trong job trace nếu giá trị đáp ứng yêu cầu masking và được phát hiện đúng dạng.

Tuy nhiên, masking không phải cơ chế ngăn job truy cập hoặc gửi secret ra ngoài. Script vẫn nhận được biến để thực hiện công việc; mã độc hoặc lệnh không an toàn có thể gửi giá trị đến một máy chủ khác, ghi giá trị theo cách biến đổi hoặc chia nhỏ, hay đưa secret vào artifact. Một số dạng đã mã hóa, escape, cắt nhỏ hoặc biến đổi không còn khớp chính xác với giá trị được masking.

Vì vậy:

- Không cố tình in secret với suy nghĩ GitLab sẽ luôn tự che.
- Không dùng masking thay cho quyền tối thiểu, protected variables hoặc giới hạn environment.
- Không đưa secret vào tham số dòng lệnh nếu công cụ có thể đọc từ biến môi trường, file hoặc standard input; đối số có thể xuất hiện trong process listing hoặc log debug.
- Không ghi secret vào artifact, cache, báo cáo kiểm thử, file build hoặc thông báo lỗi.
- Không cho pipeline chạy mã không tin cậy có khả năng truy cập biến bí mật. Đặc biệt thận trọng với merge request từ fork hoặc branch không được bảo vệ.

Nếu nghi ngờ secret đã xuất hiện trong log, hãy coi giá trị đó là đã bị lộ: thu hồi hoặc xoay vòng credentials, kiểm tra nơi lưu trữ và quyền truy cập log, artifact hoặc cache liên quan, rồi sửa script để ngăn tái diễn. Việc xóa hoặc che một dòng log không thay thế việc vô hiệu hóa credentials đã lộ.

## Những chế độ debug dễ làm lộ bí mật

### Shell tracing

Shell tracing thường được bật bằng `set -x`. Khi bật, shell ghi các lệnh sau khi mở rộng biến trước khi thực thi. Nếu lệnh sử dụng token hoặc mật khẩu trực tiếp, giá trị đã mở rộng có thể xuất hiện trong log.

Ví dụ không an toàn:

~~~sh
set -x
curl -H "Authorization: Bearer $DEPLOY_TOKEN" "$API_URL"
~~~

Nếu cần chạy lệnh có sử dụng credentials, không bật tracing trong phạm vi đó. `set +x` tắt tracing của shell hiện tại:

~~~sh
set +x
curl --silent --show-error "$API_URL"
~~~

Đoạn ví dụ vẫn cần cấu hình xác thực an toàn cho công cụ thực tế. Điểm chính là không để shell trace in lệnh đã mở rộng chứa secret. Nếu tracing được bật từ môi trường hoặc cấu hình Runner, cần xác định và tắt nguồn đó theo chính sách vận hành.

### CI_DEBUG_TRACE và debug của Runner

GitLab hỗ trợ `CI_DEBUG_TRACE` để bật trace chi tiết hơn cho job trong những trường hợp điều tra. Trace có thể hiển thị các lệnh và thông tin môi trường ở mức chi tiết, vì vậy có nguy cơ làm lộ dữ liệu nhạy cảm. Không bật chế độ này thường trực, đặc biệt với job có quyền triển khai hoặc truy cập secrets.

Nếu bắt buộc phải bật debug:

1. Xác định chính xác job và vấn đề cần điều tra.
2. Kiểm tra job có được cấp secrets hay dữ liệu nhạy cảm không; loại bỏ quyền không cần thiết nếu có thể.
3. Giới hạn người có quyền chạy pipeline và đọc log.
4. Bật debug trong thời gian ngắn, thu thập thông tin cần thiết rồi tắt ngay.
5. Rà soát log và artifact trước khi chia sẻ hoặc lưu trữ dài hạn.
6. Nếu có dấu hiệu credentials bị lộ, thu hồi hoặc xoay vòng chúng.

Các chế độ verbose/debug riêng của công cụ như `curl -v`, log HTTP headers, debug của package manager hoặc log dịch vụ cũng cần được kiểm tra. Tắt `CI_DEBUG_TRACE` không tự động làm cho mọi công cụ con ngừng in thông tin nhạy cảm.

## Artifact, cache và các kênh lưu trữ khác

Job log không phải nơi duy nhất có thể giữ lại dữ liệu. Artifact có thể chứa báo cáo, gói build, file cấu hình hoặc log được tạo ra trong quá trình chạy. Cache có thể giữ các file giữa nhiều lần chạy và có thể được chia sẻ theo cấu hình cache của dự án.

Trước khi lưu file, hãy tự hỏi:

- File có chứa token, khóa, cookie, file `.env`, cấu hình có thông tin đăng nhập hoặc dữ liệu người dùng không?
- Ai có quyền tải artifact hoặc sử dụng cache trong phạm vi cấu hình hiện tại?
- File có thực sự cần được chuyển cho job sau hoặc giữ để điều tra không?
- Có thể lưu một báo cáo đã loại bỏ dữ liệu nhạy cảm thay cho file thô không?

Chỉ khai báo đường dẫn cần thiết trong `artifacts.paths`, đặt thời hạn lưu giữ phù hợp và tránh đưa thư mục chứa secrets vào cache. Không dùng artifact hoặc cache làm kho bí mật. Nếu job cần file cấu hình nhạy cảm, hãy dùng biến kiểu File hoặc secret manager phù hợp và không sao chép file đó vào thư mục đầu ra.

Ví dụ cấu hình artifact chỉ lưu báo cáo kiểm thử đã được tạo riêng:

~~~yaml
test:
  stage: test
  script:
    - ./scripts/test.sh --report reports/junit.xml
  artifacts:
    when: always
    paths:
      - reports/junit.xml
    expire_in: 1 week
~~~

Trước khi dùng cấu hình này, cần xác nhận báo cáo không chứa dữ liệu nhạy cảm. `when: always` giúp lưu báo cáo ngay cả khi job thất bại, vì vậy càng cần bảo đảm nội dung báo cáo an toàn để lưu và chia sẻ.

## Quy trình xử lý lỗi mà không làm lộ dữ liệu

Khi job thất bại, có thể điều tra theo trình tự sau:

1. **Xác định phạm vi:** ghi nhận tên job, stage, commit, environment và bước thất bại.
2. **Đọc thông báo an toàn:** tìm mã thoát, loại lỗi, tên dịch vụ hoặc mã tham chiếu; tránh sao chép nguyên văn dòng có thể chứa credentials.
3. **Kiểm tra nguồn cấu hình:** xác nhận biến bắt buộc có tồn tại và được cấp cho branch, tag hoặc environment đang chạy. Chỉ ghi nhận trạng thái có/không, không in giá trị.
4. **Kiểm tra công cụ:** xem cấu hình log của ứng dụng hoặc CLI, tắt chế độ in headers và secrets, chỉ bật debug ở phạm vi hẹp khi cần.
5. **So sánh với lần chạy thành công:** dùng commit, phiên bản công cụ và mã tham chiếu để tìm thay đổi liên quan.
6. **Xử lý dữ liệu bị lộ:** nếu log, artifact hoặc cache chứa secret, thu hồi credentials trước, sau đó rà soát quyền truy cập và cách lưu trữ.
7. **Cải thiện script:** thay thông báo chung chung bằng log có cấu trúc, thêm mã lỗi an toàn và loại bỏ lệnh in biến hoặc file nhạy cảm.

Không yêu cầu người khác gửi token hoặc mật khẩu trong merge request hay cuộc trò chuyện để điều tra. Nếu cần xác minh cấu hình, người có quyền có thể kiểm tra tên biến và phạm vi trong cài đặt CI/CD mà không chia sẻ giá trị.

## Ghi nhớ

- Runner thu thập đầu ra stdout và stderr của job thành job log; lệnh và công cụ con đều có thể tạo nội dung log.
- Log nên ghi tiến trình, ngữ cảnh, kết quả và thông tin lỗi cần thiết, nhưng không chứa token, mật khẩu, khóa riêng, cookie hoặc dữ liệu nhạy cảm.
- Dùng CI/CD variables với phạm vi tối thiểu; cân nhắc masked, hidden, protected, environment scope và kiểu File theo nhu cầu.
- Masking chỉ giảm việc hiển thị một số giá trị khớp; nó không ngăn script đọc hoặc gửi secret ra ngoài.
- Tránh `env`, `printenv`, `set`, `echo` secret, shell tracing và các chế độ verbose có thể in headers hoặc credentials.
- Không lưu secrets trong artifacts hoặc cache. Rà soát cả báo cáo và file đầu ra trước khi lưu.
- Khi nghi ngờ secret bị lộ, thu hồi hoặc xoay vòng credentials và điều tra mọi bản sao có thể đã được lưu.

## Câu hỏi tự kiểm tra

1. Vì sao stdout và stderr của một job cần được xem là dữ liệu có thể được lưu lại và chia sẻ?
2. Hãy nêu ba loại thông tin hữu ích cho việc điều tra job nhưng không cần tiết lộ bí mật.
3. Masked variables có thể giảm rủi ro nào và không thể ngăn được hành vi nào của script?
4. Vì sao `set -x`, `CI_DEBUG_TRACE` hoặc `curl -v` có thể làm lộ dữ liệu nhạy cảm?
5. Nếu phát hiện token đã xuất hiện trong job log hoặc artifact, cần thực hiện hành động nào trước khi tiếp tục pipeline?

