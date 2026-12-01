# Thử lại có kiểm soát mà không che giấu lỗi thực sự

## Mục tiêu

Sau bài này, bạn có thể cấu hình GitLab CI/CD tự thử lại job khi có lỗi hạ tầng tạm thời, giới hạn số lần thử và giữ nguyên tín hiệu khi mã nguồn hoặc kiểm thử thực sự thất bại. Bạn sẽ biết cách phân biệt lỗi runner với lỗi script, đánh giá tính an toàn của thao tác trước khi retry và điều tra test chập chờn.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline bằng `.gitlab-ci.yml` từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Retry có thể giúp pipeline phục hồi sau sự cố tạm thời, nhưng nếu áp dụng rộng cho mọi lỗi, pipeline có thể chuyển xanh dù vẫn tồn tại lỗi không ổn định trong ứng dụng hoặc kiểm thử.

## Retry giải quyết vấn đề nào?

Một job có thể thất bại vì nhiều nguyên nhân:

- Runner bị gián đoạn hoặc gặp lỗi hệ thống.
- Kết nối tới dependency hoặc registry tạm thời không khả dụng.
- Lệnh build, script hoặc kiểm thử phát hiện lỗi thực sự.
- Test phụ thuộc thứ tự, thời gian hoặc trạng thái dùng chung nên lúc đạt lúc không đạt.
- Job vượt thời gian cho phép vì workload quá lớn hoặc có vấn đề hiệu năng.

Những nguyên nhân này không nên được xử lý giống nhau. Retry hữu ích nhất khi lỗi có khả năng tự hết sau một khoảng ngắn và lần chạy lại có thể thực hiện an toàn. Nếu một assertion thất bại vì kết quả sai, chạy lại cùng assertion không sửa được nguyên nhân.

## Cấu hình retry có chọn lọc

GitLab hỗ trợ `retry` ở cấp job. Có thể giới hạn số lần thử lại bằng `max` và chọn loại lỗi được phép retry bằng `when`.

Ví dụ sau chỉ retry khi runner gặp lỗi hệ thống hoặc job bị kẹt/hết thời gian theo nhóm lỗi tương ứng:

```yaml
stages:
  - test

integration_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
  script:
    - mvn --batch-mode verify
```

Trong ví dụ:

- `max: 2` cho phép tối đa hai lần retry sau lần chạy đầu tiên, tức tối đa ba lần thực thi.
- `runner_system_failure` áp dụng khi runner gặp lỗi hệ thống.
- `stuck_or_timeout_failure` áp dụng cho trường hợp job bị kẹt hoặc timeout thuộc nhóm lỗi này.
- Các lỗi thông thường do script trả về mã thoát khác 0 không nằm trong danh sách, nên job không được tự retry theo cấu hình trên.

Chỉ định rõ `when` giúp chính sách dễ review hơn so với retry mọi loại lỗi. Tên và phạm vi các failure reason được GitLab hỗ trợ phụ thuộc phiên bản; hãy xác thực cấu hình bằng CI Lint của instance đang sử dụng.

## Phân biệt lỗi hạ tầng và lỗi thực thi

GitLab phân loại nguyên nhân thất bại để quyết định retry. Một số nhóm lỗi thường gặp:

| Failure reason | Ví dụ | Cách xử lý phù hợp |
| --- | --- | --- |
| `runner_system_failure` | Runner hoặc môi trường thực thi gặp lỗi hệ thống. | Có thể retry có giới hạn nếu thao tác an toàn; đồng thời điều tra sức khỏe runner. |
| `stuck_or_timeout_failure` | Job bị kẹt hoặc vượt thời gian theo phân loại của GitLab. | Chỉ retry nếu có khả năng là sự cố tạm thời; nếu lặp lại, kiểm tra tài nguyên và timeout. |
| `script_failure` | Lệnh trả mã thoát khác 0, assertion thất bại hoặc script phát hiện lỗi. | Đọc log và sửa nguyên nhân; không tự retry như một cách che lỗi. |
| `api_failure` hoặc lỗi dịch vụ GitLab | Giao tiếp với API gặp sự cố thuộc nhóm tương ứng. | Cân nhắc retry có giới hạn nếu phiên bản GitLab hỗ trợ và thao tác có thể lặp an toàn. |

Không phải mọi lỗi mạng đều được phân loại giống nhau. Ví dụ, một lệnh `curl` trả mã thoát khác 0 thường được shell ghi nhận là `script_failure`, dù nguyên nhân bên dưới có thể là kết nối tạm thời. Nếu muốn retry riêng lệnh đó, cần thiết kế retry ở cấp lệnh với số lần thử và điều kiện rõ ràng, đồng thời vẫn trả lỗi nếu hết số lần.

## Retry ở cấp job và retry trong script

`retry` của GitLab áp dụng cho job dựa trên failure reason. Trong một số tình huống, bạn chỉ muốn thử lại một thao tác cụ thể như tải package từ registry. Có thể dùng vòng lặp trong script:

```yaml
download_dependencies:
  stage: test
  script:
    - |
      attempt=1
      max_attempts=3
      until curl --fail --silent --show-error https://packages.example.com/index.json -o package-index.json; do
        if [ "$attempt" -ge "$max_attempts" ]; then
          echo "Package download failed after ${attempt} attempts" >&2
          exit 1
        fi
        echo "Temporary download error; retry ${attempt}/${max_attempts}"
        attempt=$((attempt + 1))
        sleep 3
      done
    - test -s package-index.json
```

Đoạn script chỉ lặp lại lệnh tải file, có giới hạn ba lần thử tổng cộng. Nếu hết số lần, nó trả mã thoát khác 0 để job vẫn thất bại. Hãy dùng `curl --fail` để HTTP 4xx/5xx không bị coi nhầm là tải thành công chỉ vì máy chủ có trả response.

Retry trong script cần giới hạn thời gian chờ, có khoảng nghỉ và ghi log đủ để điều tra. Với thao tác ghi dữ liệu hoặc gọi API có side effect, cần biết yêu cầu đã được máy chủ xử lý hay chưa trước khi gửi lại.

Không lồng nhiều tầng retry mà không tính tổng số lần. Ví dụ, job retry hai lần và script bên trong cũng thử năm lần có thể tạo tối đa mười lăm lần gọi tới dịch vụ, làm tăng tải hoặc tạo side effect lặp.

## Kiểm tra tính idempotent trước khi retry

Idempotent nghĩa là thực hiện cùng một thao tác nhiều lần vẫn đưa hệ thống tới cùng trạng thái mong muốn, không tạo thêm tác động ngoài dự kiến. Đây là điều kiện quan trọng trước khi tự động thử lại thao tác có thể đã chạy một phần.

Ví dụ:

| Thao tác | Rủi ro khi retry | Cách thiết kế an toàn hơn |
| --- | --- | --- |
| Tải dependency hoặc đọc metadata | Thường ít side effect, nhưng có thể tốn tài nguyên hoặc bị rate limit. | Dùng timeout, retry có giới hạn và backoff. |
| Build artifact trong workspace job | Có thể ghi đè file cũ hoặc dùng đầu ra dở dang. | Dọn hoặc tạo workspace/output riêng cho mỗi lần chạy; không tái sử dụng file lỗi. |
| Tạo database fixture | Có thể tạo bản ghi trùng hoặc schema ở trạng thái nửa chừng. | Dùng transaction, dữ liệu định danh theo pipeline và cleanup có kiểm soát. |
| Publish package | Có thể publish nhiều lần hoặc ghi đè version. | Dùng version bất biến, kiểm tra package đã tồn tại và thiết kế thao tác publish có thể xác định kết quả. |
| Deploy ứng dụng | Có thể triển khai lặp, chạy migration hai lần hoặc chuyển traffic nhiều lần. | Dùng deployment idempotent, lock/concurrency control và bước kiểm tra trạng thái trước khi tiếp tục. |

Nếu runner mất kết nối sau khi server đã nhận lệnh deploy nhưng trước khi job nhận phản hồi, lần retry có thể gửi lệnh lần nữa. Trước khi bật retry cho deploy, hãy bảo đảm thao tác deploy có thể lặp an toàn hoặc có cách kiểm tra trạng thái để biết lần trước đã hoàn tất tới đâu.

## Không dùng retry để che test chập chờn

Test chập chờn (flaky test) là test có cùng mã nguồn và điều kiện nhưng cho kết quả khác nhau giữa các lần chạy. Nguyên nhân thường gặp gồm:

- Phụ thuộc thời gian, timezone hoặc đồng hồ hệ thống.
- Dùng chung database, file hoặc tài nguyên giữa các test chạy song song.
- Race condition, thread chưa đồng bộ hoặc chờ tùy tiện bằng `sleep`.
- Phụ thuộc dịch vụ ngoài, mạng hoặc dữ liệu không ổn định.
- Không dọn dữ liệu sau test hoặc phụ thuộc thứ tự thực thi.

Nếu retry mọi `script_failure`, test có thể thất bại lần đầu rồi thành công lần sau và pipeline chuyển xanh. Kết quả đó làm mất tín hiệu về độ tin cậy của bộ test. Thay vì coi retry là cách sửa, hãy ghi nhận test nào flaky, tần suất, môi trường và nguyên nhân; sau đó sửa đồng bộ, isolation, dữ liệu hoặc dependency.

Nếu tổ chức cần tạm thời cho phép một test chưa ổn định tiếp tục được theo dõi, hãy dùng cơ chế quarantine hoặc phân loại test có owner, thời hạn khắc phục và báo cáo rõ ràng. Không âm thầm bỏ qua failure hoặc biến retry thành tiêu chí duy nhất để chấp nhận chất lượng.

## Đọc kết quả của các lần thử

Khi job được retry, cần xem cả lần thất bại ban đầu và lần chạy lại. Lần cuối thành công không có nghĩa lần đầu không xảy ra lỗi.

Khi điều tra, ghi lại:

- Failure reason của từng attempt.
- Runner, executor, image và thời điểm chạy.
- Log của attempt đầu và attempt sau.
- Job có thực hiện side effect trước khi thất bại hay không.
- Tổng thời gian do retry tạo thêm.
- Tần suất cùng lỗi xuất hiện ở pipeline khác.

Trong GitLab, mở job đã retry từ pipeline details và xem trace của từng lần thực thi theo giao diện phiên bản đang dùng. So sánh thời điểm, runner và thông báo lỗi để xác định lỗi có lặp lại trên cùng môi trường hay chỉ xảy ra ngẫu nhiên.

Retry làm tăng thời gian chờ và tải lên runner. Nếu nhiều job cùng retry một dịch vụ đang quá tải, chúng có thể làm sự cố kéo dài hơn. Dùng số lần nhỏ, khoảng nghỉ hợp lý cho retry trong script và theo dõi tỷ lệ retry theo thời gian.

## Ví dụ pipeline kiểm thử với retry có kiểm soát

```yaml
stages:
  - test
  - package

unit_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
  script:
    - mvn --batch-mode test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml

package_app:
  stage: package
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode package -DskipTests
  artifacts:
    paths:
      - target/*.jar
```

Trong ví dụ, `unit_tests` chỉ retry khi runner gặp nhóm lỗi hạ tầng đã chọn. Nếu Maven test trả `script_failure` vì assertion không đạt, job thất bại để nhóm xử lý. JUnit report được khai báo để GitLab thu thập kết quả kiểm thử, kể cả khi test fail và job đi đến bước upload artifacts.

Job `package_app` nằm ở stage sau nên chỉ chạy khi điều kiện pipeline cho phép và stage test hoàn tất thành công. Nếu unit test thất bại sau số lần retry cho phép, package job thông thường không chạy. Không thêm `allow_failure: true` chỉ để pipeline tiếp tục nếu kiểm thử là cổng chất lượng bắt buộc.

## Chẩn đoán và quyết định có retry hay không

| Tình huống | Quyết định | Lý do |
| --- | --- | --- |
| Runner gặp lỗi hệ thống một lần, lần sau job chạy bình thường | Có thể giữ retry có giới hạn và theo dõi runner. | Lỗi có khả năng thuộc hạ tầng tạm thời. |
| Test assertion thất bại ổn định | Không retry tự động. | Đây là lỗi chức năng hoặc test cần điều tra. |
| Test lúc đạt lúc không đạt | Không dùng retry để làm xanh pipeline; mở điều tra flaky test. | Kết quả không ổn định là vấn đề chất lượng. |
| API đọc dữ liệu tạm thời không khả dụng | Có thể retry lệnh đọc với timeout/backoff. | Thao tác đọc thường an toàn hơn thao tác ghi. |
| Publish/deploy không rõ lần trước đã hoàn tất chưa | Không retry trước khi kiểm tra trạng thái và idempotency. | Có nguy cơ tạo side effect trùng lặp. |
| Job timeout lặp lại nhiều lần | Điều tra hiệu năng, concurrency, tài nguyên và timeout. | Tăng retry không giải quyết nguyên nhân kéo dài. |

## Bài thực hành

1. Tạo một job test Maven với `retry: max: 2` và chỉ định `runner_system_failure`, `stuck_or_timeout_failure`.
2. Chạy một test có assertion thất bại; xác nhận job không tự retry theo policy trên và vẫn báo failed.
3. Trong môi trường thử nghiệm, mô phỏng lỗi hạ tầng được phép và quan sát số lần retry cùng log của từng attempt.
4. Tạo một lệnh tải metadata có retry trong script, giới hạn ba lần và trả mã lỗi nếu vẫn thất bại.
5. Kiểm tra một thao tác ghi hoặc deploy trước khi cho phép retry; xác định cách bảo đảm idempotency hoặc truy vấn trạng thái trước lần thử tiếp theo.
6. Chạy cùng bộ test nhiều lần để tìm flaky test; ghi nhận test, điều kiện tái hiện và hướng khắc phục thay vì bỏ qua failure.
7. Theo dõi tổng duration và số lần retry của pipeline trước và sau khi áp dụng policy.

Khi hoàn thành, bạn có thể dùng retry để phục hồi lỗi hạ tầng tạm thời mà vẫn giữ lỗi ứng dụng và kiểm thử ở trạng thái nhìn thấy được. Một chính sách tốt có số lần thử hữu hạn, phân loại lỗi rõ ràng, thao tác an toàn khi lặp và log đủ để điều tra nguyên nhân gốc.
