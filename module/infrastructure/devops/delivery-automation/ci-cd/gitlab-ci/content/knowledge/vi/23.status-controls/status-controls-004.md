# `retry` theo loại lỗi và giới hạn số lần chạy lại

Bài học thuộc chương **Trạng thái và điều khiển** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong CI/CD, một job đôi khi thất bại vì sự cố tạm thời như Runner mất kết nối, API không phản hồi hoặc dịch vụ phụ trợ chưa sẵn sàng. Chạy lại job có thể giúp vượt qua lỗi nhất thời. Tuy nhiên, nếu job thất bại do lỗi cú pháp, test không đạt hoặc cấu hình sai, chạy lại thường chỉ lặp lại cùng một kết quả và làm pipeline tốn thời gian hơn.

GitLab CI/CD cung cấp keyword `retry` để tự động chạy lại job theo số lần giới hạn và loại lỗi được chọn. Thiết kế retry cần trả lời ba câu hỏi: job được phép thử lại bao nhiêu lần, nguyên nhân nào đủ điều kiện thử lại và thao tác của job có an toàn khi thực hiện nhiều lần hay không.

## 1. `retry` hoạt động như thế nào?

`retry` là thuộc tính cấp job trong `.gitlab-ci.yml`. Khi job thất bại theo điều kiện được cấu hình, GitLab tạo một lần thực thi lại cho chính job đó. Job được chạy lại từ đầu theo cấu hình ban đầu; GitLab không tiếp tục từ lệnh cuối cùng đã thất bại.

Có hai cách khai báo cơ bản:

```yaml
test_job:
  script:
    - ./scripts/test.sh
  retry: 2
```

Hoặc khai báo dạng map để chỉ rõ số lần và điều kiện:

```yaml
test_job:
  script:
    - ./scripts/test.sh
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
```

`retry: 2` cho phép tối đa hai lần chạy lại sau lần chạy đầu tiên. Như vậy, tổng số lần thực thi tối đa là ba: một lần đầu và hai lần retry. `max` có giá trị từ `0` đến `2`; `0` nghĩa là không chạy lại.

| Cấu hình | Số lần chạy ban đầu | Số lần retry tối đa | Tổng số lần thực thi tối đa |
| --- | ---: | ---: | ---: |
| `retry: 0` | 1 | 0 | 1 |
| `retry: 1` | 1 | 1 | 2 |
| `retry: 2` | 1 | 2 | 3 |

Giới hạn này giúp tránh job lặp vô hạn. Retry không bảo đảm lần chạy sau sẽ thành công; nếu tất cả lần thử đều thất bại, job vẫn thất bại và pipeline phản ánh trạng thái đó.

## 2. Chọn số lần chạy lại phù hợp

Không nên đặt `retry: 2` cho mọi job theo thói quen. Số lần thử cần dựa trên khả năng lỗi tạm thời, chi phí thực thi và tác động của việc lặp lại thao tác.

- **Không retry (`0`):** phù hợp với bước xác định lỗi rõ ràng, thao tác không an toàn khi lặp lại hoặc job cần báo lỗi ngay.
- **Retry một lần (`1`):** phù hợp khi sự cố tạm thời hiếm gặp và một lần thử lại có thể khắc phục.
- **Retry tối đa hai lần (`2`):** có thể phù hợp với lỗi hạ tầng chập chờn, nhưng chỉ khi job có thể chạy lại an toàn và chi phí không quá lớn.

Ví dụ, một job chỉ kiểm tra trạng thái dịch vụ qua HTTP có thể thử lại khi kết nối bị gián đoạn. Ngược lại, job publish một release lên repository không nên tự động lặp lại nếu hệ thống đích có thể tạo bản phát hành mới hoặc ghi đè dữ liệu sau mỗi lần gọi.

Hãy xem xét thời gian chạy của job. Một job build mất 20 phút mà retry hai lần có thể tiêu tốn tới 60 phút Runner time cho cùng một thay đổi. Nếu lỗi là lỗi biên dịch xác định, thời gian đó không tạo thêm giá trị.

## 3. Chọn loại lỗi bằng `retry:when`

Khi dùng dạng map, `retry:when` chỉ định các nguyên nhân thất bại được phép retry. Một số loại thường gặp:

| Loại lỗi | Ý nghĩa khái quát | Khi nào có thể cân nhắc retry |
| --- | --- | --- |
| `runner_system_failure` | Runner gặp lỗi hệ thống khi thực thi job | Runner hoặc môi trường thực thi gặp sự cố tạm thời |
| `stuck_or_timeout_failure` | Job bị stuck hoặc timeout theo điều kiện của GitLab | Có khả năng timeout do hạ tầng hoặc dịch vụ tạm thời |
| `api_failure` | Lỗi khi job giao tiếp với GitLab API | API tạm thời không sẵn sàng |
| `script_failure` | Script của job kết thúc với trạng thái lỗi | Chỉ cân nhắc nếu script có thể thất bại do nguyên nhân tạm thời đã được xác định |
| `unknown_failure` | GitLab không xác định được nguyên nhân cụ thể | Dùng thận trọng vì nguyên nhân chưa rõ |
| `always` | Cho phép retry với mọi loại lỗi | Chỉ dùng khi có lý do rõ ràng và job an toàn khi chạy lại |

Danh sách nguyên nhân được hỗ trợ có thể thay đổi theo phiên bản GitLab. Khi cần dùng loại lỗi cụ thể, kiểm tra tài liệu của phiên bản GitLab đang chạy và xác nhận giá trị được chấp nhận bởi CI Lint.

Ví dụ chỉ retry khi lỗi thuộc Runner hoặc giao tiếp với GitLab:

```yaml
build_app:
  stage: build
  script:
    - ./scripts/build.sh
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
      - api_failure
```

Với cấu hình này, lỗi do script build trả mã thoát khác `0` không tự động được retry chỉ vì nó là `script_failure`; job chỉ được retry với các nguyên nhân đã liệt kê. Cách chọn lọc này hữu ích khi muốn xử lý lỗi hạ tầng mà không lặp lại lỗi build có tính xác định.

### Vì sao không nên mặc định dùng `always`?

`always` khiến mọi nguyên nhân thất bại đều có thể kích hoạt retry, bao gồm lỗi test, lỗi cú pháp hoặc cấu hình sai. Nếu job test luôn thất bại vì assertion sai, GitLab sẽ chạy lại cùng test và có thể tạo cảm giác lỗi chỉ là tạm thời.

Chỉ dùng `always` khi mọi lần thực thi đều an toàn, chi phí chấp nhận được và mục tiêu thật sự là thử lại bất kể nguyên nhân. Với phần lớn pipeline, chọn nhóm lỗi cụ thể dễ dự đoán hơn.

## 4. Retry theo mã thoát với `retry:exit_codes`

Một số script có thể trả mã thoát riêng cho lỗi tạm thời. `retry:exit_codes` cho phép cấu hình GitLab chạy lại job khi script kết thúc bằng mã thoát được chỉ định.

Ví dụ, quy ước script trả `75` khi gặp lỗi tạm thời có thể thử lại:

```yaml
publish_metadata:
  stage: publish
  script:
    - ./scripts/publish-metadata.sh
  retry:
    max: 2
    exit_codes: 75
```

Trong ví dụ, mã `75` là quy ước của script để biểu thị lỗi tạm thời. Đây không phải mã thoát đặc biệt mà GitLab tự hiểu là lỗi mạng; chính script phải phân loại nguyên nhân và trả mã phù hợp. Các mã thoát khác sẽ không kích hoạt retry theo cấu hình này.

Với job publish, chỉ dùng mã retry cho trường hợp script xác định thao tác chưa được áp dụng và có thể thử lại an toàn. Nếu request có thể đã được xử lý ở repository nhưng phản hồi bị mất, hãy truy vấn trạng thái package trước khi gửi lại để tránh tạo hoặc ghi đè phiên bản ngoài ý muốn.

Có thể dùng danh sách mã thoát nếu nhiều loại lỗi đã được xác định là tạm thời. `exit_codes` cần là số nguyên hoặc danh sách số nguyên được hỗ trợ. Ví dụ:

```yaml
retry:
  max: 2
  exit_codes: [75, 76]
```

Chỉ đưa một mã vào danh sách nếu script đã định nghĩa rõ ý nghĩa và mã đó thực sự đại diện cho lỗi có thể thử lại. Không đưa các mã chung như `1` vào danh sách nếu chúng cũng được dùng cho lỗi cú pháp, test fail hoặc cấu hình sai.

`retry:exit_codes` phụ thuộc phiên bản GitLab. Hãy kiểm tra phiên bản tối thiểu hỗ trợ thuộc tính này trước khi đưa vào template dùng chung cho nhiều instance.

## 5. Phân biệt loại lỗi hạ tầng và lỗi script

Không phải mọi job thất bại đều có cùng nguyên nhân. Trước khi chọn retry policy, hãy phân loại:

| Dấu hiệu | Nhóm nguyên nhân | Cách xử lý phù hợp |
| --- | --- | --- |
| Runner bị mất kết nối hoặc executor gặp lỗi | Hạ tầng Runner | Có thể retry giới hạn với `runner_system_failure` |
| Job bị timeout do service tạm thời phản hồi chậm | Hạ tầng hoặc dependency | Điều tra timeout; retry nếu nguyên nhân có thể phục hồi và job an toàn |
| API GitLab tạm thời lỗi | Giao tiếp với GitLab | Có thể retry với `api_failure` hoặc retry request trong script |
| Compiler báo lỗi cú pháp | Lỗi mã nguồn | Sửa mã; không retry tự động |
| Unit test thất bại với assertion ổn định | Lỗi logic hoặc kỳ vọng test | Sửa mã/test; không retry tự động |
| Dependency không tồn tại hoặc version sai | Lỗi cấu hình | Sửa tọa độ hoặc cấu hình; retry không giúp |
| Script trả mã lỗi do HTTP 429 hoặc dịch vụ tạm từ chối | Lỗi ứng dụng phụ thuộc | Phân loại rõ mã HTTP và dùng retry có giới hạn/backoff |

`script_failure` là nhóm rộng: GitLab biết script thất bại nhưng không thể tự suy luận lỗi có tạm thời hay không. Nếu chọn retry mọi `script_failure`, một lỗi logic xác định có thể bị chạy lại nhiều lần. Dùng `exit_codes` hoặc logic xử lý trong script khi cần phân biệt chi tiết hơn.

## 6. Retry của GitLab và retry bên trong script

Có hai tầng thử lại thường gặp:

- **Job retry của GitLab:** chạy lại toàn bộ job từ đầu theo `retry` trong `.gitlab-ci.yml`.
- **Command retry trong script:** chỉ thử lại một thao tác cụ thể, ví dụ một HTTP request hoặc lệnh truy cập service.

Ví dụ command retry với số lần và khoảng chờ giới hạn:

```yaml
wait_for_api:
  stage: test
  script:
    - |
      attempt=1
      max_attempts=4
      while [ "$attempt" -le "$max_attempts" ]; do
        if ./scripts/check-api-readiness.sh; then
          echo "API đã sẵn sàng"
          exit 0
        fi

        if [ "$attempt" -eq "$max_attempts" ]; then
          echo "API chưa sẵn sàng sau $max_attempts lần thử"
          exit 1
        fi

        delay=1
        step=1
        while [ "$step" -lt "$attempt" ]; do
          delay=$((delay * 2))
          step=$((step + 1))
        done
        echo "Lần thử $attempt thất bại; chờ ${delay}s rồi thử lại"
        sleep "$delay"
        attempt=$((attempt + 1))
      done
```

Script thử tối đa bốn lần, với thời gian chờ tăng dần 1, 2 và 4 giây. Cách này phù hợp khi chỉ một thao tác readiness có thể cần thêm thời gian. Hàm `check-api-readiness.sh` cần trả mã lỗi chỉ cho trạng thái chưa sẵn sàng tạm thời; lỗi cấu hình hoặc xác thực cần được báo riêng và dừng ngay.

Không nên lồng nhiều tầng retry mà không tính tổng số lần thực thi. Nếu script thử một request 4 lần và GitLab retry toàn bộ job 2 lần, một job có thể tạo tới 12 lần gọi request. Hãy đặt giới hạn ở từng tầng và tính tổng tác động tới hệ thống phụ thuộc.

## 7. Backoff và giới hạn thời gian

Khi nhiều job cùng retry một dịch vụ đang quá tải, thử lại ngay lập tức có thể làm tăng tải và khiến sự cố kéo dài. Backoff làm khoảng chờ giữa các lần thử tăng dần.

Một chiến lược phổ biến:

1. Thử lần đầu.
2. Nếu lỗi được xác định là tạm thời, chờ một khoảng ngắn.
3. Tăng thời gian chờ sau mỗi lần thất bại, ví dụ 1, 2, 4, 8 giây.
4. Dừng khi thành công hoặc chạm giới hạn số lần/tổng thời gian.
5. Ghi log số lần thử và nguyên nhân để dễ chẩn đoán.

Trong môi trường có nhiều job đồng thời, có thể thêm jitter (một độ trễ ngẫu nhiên nhỏ) để các job không đồng loạt gửi lại request cùng thời điểm. Backoff cần có giới hạn trên để không làm job kéo dài quá mức.

GitLab keyword `retry` điều khiển số lần chạy lại job và loại lỗi; không nên coi nó là cấu hình backoff cho từng request. Nếu cần kiểm soát khoảng chờ giữa các request, triển khai ở script hoặc công cụ client với timeout và giới hạn rõ ràng.

## 8. Retry và tính idempotent của job

Idempotent là khả năng thực hiện cùng một thao tác nhiều lần mà trạng thái cuối không bị tạo thêm tác dụng phụ ngoài dự kiến. Đây là điều kiện quan trọng trước khi bật retry cho job có side effect.

Ví dụ:

- **Thường an toàn hơn:** chạy unit test, kiểm tra format, build từ cùng commit, truy vấn trạng thái service.
- **Cần kiểm tra kỹ:** upload artifact, tạo package version, gửi thông báo, tạo issue hoặc tạo môi trường tạm.
- **Rủi ro cao nếu lặp lại:** charge thanh toán, tạo release version không bất biến, chạy migration không có cơ chế bảo vệ, xóa dữ liệu hoặc deploy không có kiểm soát.

Trước khi retry job có side effect, hãy xác định:

- Lần chạy trước có thể đã hoàn thành thao tác ở hệ thống đích dù Runner báo lỗi hay không.
- Hệ thống đích có hỗ trợ idempotency key hoặc thao tác upsert hay không.
- Có thể xác minh trạng thái trước khi thực hiện lại hay không.
- Có thể dùng version, commit SHA hoặc request ID duy nhất để tránh tạo bản trùng hay không.
- Có cần tuần tự hóa job bằng `resource_group` để tránh hai lần deploy cùng lúc hay không.

Ví dụ deploy dùng `resource_group` để tránh nhiều job deploy cùng môi trường chạy đồng thời:

```yaml
deploy_staging:
  stage: deploy
  resource_group: staging
  script:
    - ./scripts/deploy.sh staging "$CI_COMMIT_SHA"
  retry:
    max: 1
    when:
      - runner_system_failure
```

`resource_group` tuần tự hóa các job dùng cùng resource group; nó không tự làm thao tác deploy trở thành idempotent. Script deploy vẫn cần xử lý trường hợp lần chạy trước đã cập nhật môi trường nhưng Runner mất kết nối trước khi ghi nhận thành công.

## 9. Không dùng retry để che flaky test hoặc lỗi xác định

Flaky test là test có kết quả không ổn định giữa các lần chạy với cùng mã nguồn và điều kiện gần tương đương. Retry có thể khiến pipeline xanh sau lần thử lại, nhưng không giải quyết nguyên nhân khiến test chập chờn.

Nếu test fail lần đầu và pass lần hai, hãy ghi nhận đó là dấu hiệu cần điều tra. Xem log, thời gian, dữ liệu dùng chung, race condition, thứ tự test và tài nguyên Runner. Nếu dự án cho phép retry để giảm ảnh hưởng tạm thời, cần có metric theo dõi tỷ lệ retry và backlog xử lý flaky test.

Không nên bật `retry: 2` cho tất cả job test rồi coi pipeline xanh là bằng chứng chất lượng. Một gate đáng tin cậy cần phân biệt test ổn định với test được retry thành công sau lỗi.

## 10. Ví dụ tổng hợp retry policy cho pipeline

Ví dụ dưới đây áp dụng retry khác nhau cho job kiểm thử, job gọi API và job deploy:

```yaml
stages:
  - test
  - verify
  - deploy

unit_tests:
  stage: test
  script:
    - ./scripts/unit-tests.sh
  retry: 0

check_registry:
  stage: verify
  script:
    - ./scripts/check-registry.sh
  retry:
    max: 2
    when:
      - api_failure
      - runner_system_failure

publish_metadata:
  stage: verify
  script:
    - ./scripts/publish-metadata.sh
  retry:
    max: 2
    exit_codes: 75

deploy_staging:
  stage: deploy
  resource_group: staging
  script:
    - ./scripts/deploy.sh staging "$CI_COMMIT_SHA"
  retry:
    max: 1
    when:
      - runner_system_failure
```

Ý nghĩa:

1. `unit_tests` không retry vì test fail thường cần điều tra mã nguồn hoặc test.
2. `check_registry` retry tối đa hai lần khi GitLab API hoặc Runner gặp lỗi phù hợp.
3. `publish_metadata` retry khi script trả mã `75`, theo quy ước mã thoát tạm thời của script.
4. `deploy_staging` chỉ retry lỗi Runner và được tuần tự hóa theo resource group. Script deploy vẫn phải xử lý trạng thái đã triển khai một phần.

Các loại lỗi và mã thoát trong ví dụ phải được xác nhận với phiên bản GitLab và cách triển khai thực tế. Hãy chạy CI Lint trước khi đưa policy vào pipeline chính.

## 11. Theo dõi hiệu quả của retry

Retry hữu ích khi xử lý lỗi tạm thời, nhưng tỷ lệ retry cao có thể chỉ ra vấn đề hạ tầng hoặc thiết kế job. Nên theo dõi:

- Số job retry theo từng loại lỗi.
- Tỷ lệ job thành công ngay lần đầu so với thành công sau retry.
- Tỷ lệ job thất bại sau khi dùng hết số lần retry.
- Thời gian pipeline tăng thêm do retry.
- Job hoặc Runner thường xuyên phát sinh `runner_system_failure` hay timeout.
- Tỷ lệ flaky test và số lần test được retry.

Nếu một job thường xuyên cần retry mới thành công, hãy điều tra nguyên nhân gốc. Có thể Runner thiếu tài nguyên, service test không ổn định, timeout đặt quá thấp, dependency registry bị giới hạn tốc độ hoặc script xử lý lỗi mạng chưa tốt.

## 12. Các lỗi thường gặp khi cấu hình retry

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Job vẫn chạy lại dù chỉ muốn retry lỗi Runner | Dùng `retry: 2` hoặc `when: always` | Dùng map `retry` và liệt kê đúng loại lỗi trong `when` |
| Job không retry khi script trả mã lỗi | `when` không chứa `script_failure`, hoặc exit code không nằm trong danh sách | Xác minh failure reason và cân nhắc `retry:exit_codes` cho mã tạm thời cụ thể |
| Job chạy ba lần dù `retry: 2` | Nhầm số retry với tổng số lần chạy | Nhớ rằng có một lần chạy đầu cộng tối đa hai lần retry |
| Pipeline xanh sau khi test fail lần đầu | Retry che flaky test | Theo dõi retry rate, lưu log và xử lý nguyên nhân test không ổn định |
| Publish tạo package hoặc release lặp lại | Job có side effect nhưng không idempotent | Dùng version bất biến, idempotency key, kiểm tra trạng thái trước khi publish |
| Nhiều job cùng deploy một môi trường | Retry không tuần tự hóa deployment | Dùng `resource_group` và cơ chế deploy idempotent |
| Job kéo dài quá lâu | Retry nhiều tầng, không có timeout/backoff phù hợp | Tính tổng số lần gọi, giới hạn thời gian và thêm backoff có trần |
| CI Lint báo `retry` không hợp lệ | Dùng failure reason hoặc `exit_codes` không được phiên bản hỗ trợ | Kiểm tra tài liệu đúng phiên bản và cú pháp YAML |

## 13. Tình huống tự kiểm tra

**Tình huống 1:** Job khai báo `retry: 2` và lần đầu thất bại. Tối đa job được thực thi bao nhiêu lần?

**Trả lời:** Tối đa ba lần: một lần đầu và hai lần retry.

**Tình huống 2:** Một job build thất bại do `runner_system_failure`, nhưng không retry lỗi `script_failure`. Cấu hình nào phù hợp?

**Trả lời:** Dùng dạng map với `max: 2` và `when: [runner_system_failure]`. Không đưa `script_failure` vào danh sách nếu lỗi script cần được xử lý ngay.

**Tình huống 3:** Script trả mã `75` chỉ khi registry tạm thời không phản hồi; mã `1` dùng cho mọi lỗi cấu hình. Nên cấu hình retry thế nào?

**Trả lời:** Dùng `retry: { max: 2, exit_codes: 75 }` để chỉ retry mã tạm thời đã quy ước. Mã `1` không bị retry.

**Tình huống 4:** Một job deploy có thể đã triển khai thành công nhưng Runner mất kết nối trước khi nhận kết quả. Vì sao retry có thể nguy hiểm?

**Trả lời:** Lần chạy đầu có thể đã tạo side effect ở môi trường đích. Chạy lại có thể deploy trùng, chạy migration lặp hoặc ghi đè trạng thái. Cần xác minh trạng thái, thiết kế thao tác idempotent và tuần tự hóa nếu cần.

**Tình huống 5:** Một unit test thất bại do assertion sai ở mọi lần chạy. Có nên retry hai lần không?

**Trả lời:** Không. Đây là lỗi xác định của mã hoặc test, retry chỉ lặp lại cùng thất bại và tiêu tốn Runner. Hãy sửa nguyên nhân thay vì tự động chạy lại.

## Kết luận

GitLab `retry` chạy lại toàn bộ job với số lần giới hạn và điều kiện thất bại được chọn. Dùng `retry:when` để chọn nhóm lỗi hạ tầng, `retry:exit_codes` khi script phân biệt được mã lỗi tạm thời, và retry trong script khi chỉ cần thử lại một thao tác cụ thể với backoff. Luôn tính tổng số lần thử, timeout và chi phí; đặc biệt xác minh tính idempotent trước khi retry job publish hoặc deploy. Retry nên giảm ảnh hưởng của lỗi nhất thời và vẫn giữ lỗi xác định hiển thị rõ trong pipeline.
