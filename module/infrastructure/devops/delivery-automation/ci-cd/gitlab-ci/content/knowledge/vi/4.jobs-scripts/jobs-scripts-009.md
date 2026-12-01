# Xử lý dọn dẹp khi script thất bại hoặc job bị hủy

Bài học thuộc chương **Job và script** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một job CI có thể tạo tài nguyên tạm như container, namespace Kubernetes, database kiểm thử, thư mục build hoặc môi trường review. Nếu lệnh kiểm thử thất bại hoặc người dùng hủy job, các tài nguyên này vẫn có thể tồn tại và gây tốn chi phí, chiếm tên tài nguyên hoặc ảnh hưởng lần chạy tiếp theo. Bài học này trình bày cách thiết kế bước dọn dẹp có thể chạy sau lỗi, cách xử lý khi job bị hủy và những giới hạn cần tính đến khi Runner dừng đột ngột.

## 1. Vì sao cần thiết kế dọn dẹp?

Hãy hình dung một job integration test tạo namespace `ci-4821`, triển khai ứng dụng thử nghiệm vào đó rồi chạy test. Nếu test thất bại, Runner đánh dấu job là failed. Các lệnh phía sau trong `script` có thể không được thực hiện, vì vậy namespace và các tài nguyên bên trong vẫn còn trên cluster.

Việc dọn dẹp không đầy đủ có thể dẫn đến:

- Tài nguyên tạm tiếp tục tiêu thụ CPU, bộ nhớ, dung lượng lưu trữ hoặc ngân sách cloud.
- Database, container hoặc namespace cũ làm lần chạy mới dùng nhầm trạng thái.
- Secret, tệp tạm hoặc dữ liệu kiểm thử tồn tại lâu hơn thời gian cần thiết.
- Nhóm khó phân biệt tài nguyên còn hoạt động với tài nguyên bị bỏ quên.

Một chiến lược tốt cần xác định tài nguyên nào được tạo, ai sở hữu nó, lệnh nào xóa nó và cách xử lý nếu quá trình xóa thất bại. Nên gắn tài nguyên với định danh duy nhất của pipeline hoặc job, chẳng hạn `CI_PIPELINE_ID` và `CI_JOB_ID`, để tránh xóa nhầm tài nguyên của lần chạy khác.

## 2. Dùng `after_script` để dọn dẹp sau khi phần chính kết thúc

`after_script` là danh sách lệnh chạy sau `script`. Nó phù hợp với những việc hậu xử lý như thu thập log, xóa thư mục tạm, dừng container kiểm thử hoặc xóa namespace được job tạo ra. GitLab chạy `after_script` sau khi phần `script` hoàn tất, kể cả khi phần chính thất bại trong quá trình thực thi thông thường.

Ví dụ đơn giản:

```yaml
integration_test:
  stage: test
  script:
    - ./scripts/start-test-environment.sh
    - ./scripts/run-integration-tests.sh
  after_script:
    - ./scripts/stop-test-environment.sh
```

Nếu `run-integration-tests.sh` trả mã thoát khác `0`, job được đánh dấu failed. Runner vẫn chạy phần `after_script` để gọi lệnh dừng môi trường kiểm thử, miễn là job còn đi được đến bước hậu xử lý và Runner vẫn hoạt động.

`after_script` có một số đặc điểm quan trọng:

- Nó chạy trong shell context riêng. Biến shell được tạo hoặc `export` trong `script`, hàm shell, alias và thay đổi thư mục hiện hành không được giữ lại.
- Nó vẫn làm việc trên workspace của job. Vì vậy, có thể ghi thông tin cần dùng vào một tệp trong `script`, rồi đọc tệp đó trong `after_script`.
- Nó chạy trước bước upload artifact và cache. Báo cáo được tạo trong `after_script` có thể được lưu nếu đường dẫn đã được khai báo trong `artifacts:paths`.
- Lỗi của `after_script` không thay đổi mã thoát của `script` và không tự chuyển một job thành failed. Đây là bước hậu xử lý best-effort, không phải nơi đặt kiểm tra quyết định kết quả phát hành.

### Truyền thông tin dọn dẹp qua tệp

Do `after_script` dùng shell context riêng, đoạn sau không hoạt động như nhiều người mới học kỳ vọng:

```yaml
script:
  - TEST_NAMESPACE="ci-${CI_JOB_ID}"
  - kubectl create namespace "$TEST_NAMESPACE"
after_script:
  - kubectl delete namespace "$TEST_NAMESPACE"
```

Biến `TEST_NAMESPACE` được gán trong shell của `script`, nên không có sẵn trong shell của `after_script`. Có thể truyền thông tin bằng tệp trên workspace:

```yaml
integration_test:
  script:
    - mkdir -p .ci
    - printf 'ci-%s\n' "$CI_JOB_ID" > .ci/test-namespace
    - kubectl create namespace "ci-${CI_JOB_ID}"
    - kubectl apply -n "ci-${CI_JOB_ID}" -f deploy/test/
    - ./scripts/run-integration-tests.sh
  after_script:
    - |
      if [ -f .ci/test-namespace ]; then
        test_namespace="$(cat .ci/test-namespace)"
        echo "Dọn dẹp namespace ${test_namespace}"
        kubectl delete namespace "$test_namespace" --ignore-not-found=true --wait=true --timeout=60s
      fi
```

Job ghi tên namespace vào `.ci/test-namespace` trước khi tạo tài nguyên. Nếu bước tạo namespace hoặc bước kiểm thử thất bại, `after_script` vẫn có thể đọc tệp và thử xóa đúng namespace của job. `--ignore-not-found=true` giúp lệnh xóa có thể chạy lại khi tài nguyên đã không còn tồn tại. Image của job cần có `kubectl`, thông tin xác thực cluster và quyền chỉ giới hạn trong phạm vi tài nguyên mà job quản lý.

Trong hệ thống thực tế, hãy xác minh lệnh xóa có an toàn và có thể chạy lặp lại. Không lấy tên tài nguyên từ nội dung không tin cậy rồi dùng trực tiếp trong lệnh xóa; kiểm tra định dạng và ràng buộc tên tài nguyên theo project/job trước khi thực hiện.

## 3. Xử lý khi người dùng hủy job

Hủy job khác với một lệnh trong `script` tự trả về lỗi. Khi người dùng bấm Cancel hoặc gọi API hủy job, GitLab yêu cầu Runner dừng công việc. Hành vi hậu xử lý còn phụ thuộc phiên bản GitLab và thời điểm job bị hủy.

Từ GitLab 17.0, `after_script` được chạy khi job bị hủy trong lúc phần `script` đang thực thi. Điều này tạo cơ hội để thu hồi tài nguyên tạm sau khi người dùng chủ động hủy job. Có thể kiểm tra trạng thái trong `after_script` bằng biến predefined `CI_JOB_STATUS`:

```yaml
integration_test:
  script:
    - ./scripts/create-test-environment.sh
    - ./scripts/run-long-tests.sh
  after_script:
    - |
      echo "Job kết thúc với trạng thái: ${CI_JOB_STATUS}"
      ./scripts/cleanup-test-environment.sh
```

Khi job bị hủy trong lúc `script` chạy, `CI_JOB_STATUS` có thể cho biết trạng thái `canceled` trong phần hậu xử lý. Nếu job kết thúc do lỗi, trạng thái tương ứng là `failed`; nếu hoàn tất bình thường, trạng thái là `success`. Hãy dùng biến này khi cần chọn cách ghi log hoặc thu thập thông tin theo kết quả, nhưng vẫn giữ lệnh thu hồi tài nguyên an toàn cho mọi trạng thái.

Không nên coi `after_script` là bảo đảm tuyệt đối rằng cleanup luôn chạy. Nếu job bị hủy trước khi Runner bắt đầu thực thi, không có tiến trình job để chạy hook. Nếu máy Runner bị mất, tiến trình bị kill mạnh hoặc môi trường thực thi bị phá hủy, lệnh hậu xử lý cũng có thể không được chạy đến cùng. Với các phiên bản GitLab trước 17.0, không nên dựa vào `after_script` để xử lý trường hợp job bị hủy trong lúc script đang chạy.

## 4. Phân biệt lỗi script, hủy job và timeout

| Tình huống | Điều gì xảy ra? | Cách xử lý phù hợp |
| --- | --- | --- |
| Một lệnh trong `script` thất bại | Phần chính kết thúc với lỗi; job thường chuyển sang failed | Đặt cleanup trong `after_script`; dùng `trap` nếu cần dọn ngay khi shell thoát |
| Người dùng hủy job đang chạy | Runner dừng phần thực thi; GitLab 17.0+ chạy `after_script` trong trường hợp job bị hủy khi script đang chạy | Dùng `after_script` để thử thu hồi tài nguyên; kiểm tra `CI_JOB_STATUS`; có cơ chế hết hạn độc lập |
| Job bị hủy trước khi Runner bắt đầu | Không có tiến trình job chạy script | Không dựa vào hook trong job; dùng TTL hoặc bộ dọn dẹp bên ngoài |
| Job chạm timeout | Runner có thể hết thời gian trước khi hoàn tất hậu xử lý | Chừa thời gian riêng cho `after_script` bằng timeout phù hợp; dùng TTL cho tài nguyên từ xa |
| Runner hoặc máy thực thi bị mất đột ngột | Không có bảo đảm lệnh cleanup được chạy | Dùng lease/TTL, lịch thu hồi độc lập hoặc controller quản lý vòng đời tài nguyên |

### Chừa thời gian cho bước hậu xử lý

Nếu toàn bộ thời gian cho phép của job đã hết, Runner có thể không còn thời gian chạy `after_script`. GitLab Runner hỗ trợ đặt giới hạn riêng cho phần script và phần after script bằng `RUNNER_SCRIPT_TIMEOUT` và `RUNNER_AFTER_SCRIPT_TIMEOUT` (các biến timeout này được hỗ trợ từ GitLab Runner 16.4). Thời gian job tổng thể cần đủ lớn để chứa cả phần chạy chính và khoảng thời gian hậu xử lý.

Ví dụ:

```yaml
integration_test:
  timeout: 50m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 40m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 5m
  script:
    - ./scripts/create-test-environment.sh
    - ./scripts/run-integration-tests.sh
  after_script:
    - ./scripts/cleanup-test-environment.sh
```

Trong ví dụ này, job có thời hạn tổng 50 phút; phần script được giới hạn 40 phút và dành tối đa 5 phút cho after script. Các con số phải phù hợp với timeout tối đa của Runner, timeout cấp project và thời gian cleanup thực tế. Cấu hình timeout không thay thế cơ chế thu hồi độc lập khi Runner bị mất.

## 5. Dùng `trap` cho cleanup ngay khi shell thoát

Trong một số trường hợp, cần dọn dẹp ngay trong cùng shell context, đặc biệt khi logic cleanup phụ thuộc biến hoặc hàm được tạo trong `script`. Có thể đăng ký shell trap để gọi hàm khi shell thoát:

```yaml
integration_test:
  script:
    - |
      test_container="ci-${CI_JOB_ID}"

      cleanup() {
        echo "Dừng container ${test_container}"
        docker rm -f "$test_container" >/dev/null 2>&1 || true
      }

      trap cleanup EXIT

      docker run -d --name "$test_container" my-test-image:stable
      ./scripts/run-integration-tests.sh "$test_container"
```

`trap cleanup EXIT` gọi hàm khi shell thoát bình thường, kể cả khi một lệnh làm shell kết thúc với lỗi theo chế độ thực thi của Runner. Vì hàm chạy trong cùng shell, nó truy cập được biến `test_container`. Có thể kết hợp trap với `after_script`: trap xử lý trường hợp shell thoát thông thường, còn `after_script` là lớp hậu xử lý bổ sung chạy trong shell riêng.

Trap không bảo vệ được mọi trường hợp. Nếu tiến trình bị kill mạnh, máy Runner mất điện hoặc container executor bị phá hủy, shell không có cơ hội chạy trap. Lệnh xóa cũng cần có thời hạn chờ và phải chịu được việc tài nguyên đã bị xóa trước đó. Không để cleanup treo vô hạn vì nó có thể chiếm hết thời gian job.

## 6. Dùng cleanup job và cơ chế hết hạn làm lớp bảo vệ bổ sung

Với tài nguyên cần theo dõi riêng, có thể tạo một cleanup job ở stage cuối và dùng `when: always` để job đó vẫn được lên lịch sau khi job trước thất bại:

```yaml
stages:
  - test
  - cleanup

integration_test:
  stage: test
  script:
    - ./scripts/create-test-environment.sh
    - ./scripts/run-integration-tests.sh

cleanup_test_environment:
  stage: cleanup
  when: always
  script:
    - ./scripts/cleanup-test-environment.sh
```

Cleanup job giúp hiển thị riêng kết quả thu hồi tài nguyên và dễ phân quyền cho thao tác dọn dẹp. `when: always` cho phép job chạy dù stage trước có job thất bại, nhưng không bảo đảm job vẫn chạy khi toàn bộ pipeline bị hủy, Runner không sẵn sàng hoặc chính cleanup job không thể được lập lịch. Nếu cần cleanup job truy cập tên tài nguyên do job trước tạo, hãy truyền thông tin bằng dotenv report artifact hoặc tệp artifact và khai báo quan hệ phụ thuộc phù hợp.

Đối với tài nguyên cloud hoặc môi trường kiểm thử tạm, nên đặt thời hạn hết hạn ngay khi tạo. Ví dụ, namespace có nhãn `expires-at`, database thử nghiệm có TTL, hoặc resource group được quản lý bởi một controller định kỳ. Cơ chế hết hạn là lớp bảo vệ quan trọng khi job bị kill, Runner mất kết nối hoặc cleanup thất bại.

## 7. Lưu bằng chứng chẩn đoán khi job thất bại

Dọn dẹp tài nguyên và lưu bằng chứng lỗi là hai mục tiêu khác nhau. Nên thu thập log hoặc báo cáo trước khi xóa môi trường kiểm thử. Có thể tạo báo cáo trong `after_script` rồi khai báo artifact với `when: always`:

```yaml
integration_test:
  script:
    - ./scripts/run-integration-tests.sh
  after_script:
    - mkdir -p reports
    - ./scripts/collect-test-diagnostics.sh > reports/diagnostics.txt || true
    - ./scripts/cleanup-test-environment.sh
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 7 days
```

`when: always` giúp lưu artifact cả khi phần script thất bại, nếu Runner còn đi đến bước upload và đáp ứng các điều kiện upload. Artifact có thể chứa log, báo cáo test hoặc thông tin chẩn đoán đã được làm sạch. Không lưu token, private key, mật khẩu, dữ liệu cá nhân hoặc nội dung secret vào artifact. Với job bị hủy hoặc timeout, việc upload vẫn có thể không hoàn tất; không dùng artifact làm bản sao lưu duy nhất cho dữ liệu cần bảo toàn.

## 8. Nguyên tắc thiết kế cleanup an toàn

- **Idempotent:** chạy cleanup nhiều lần vẫn cho kết quả an toàn. Xóa tài nguyên đã không tồn tại không nên làm hỏng trạng thái hệ thống.
- **Phạm vi hẹp:** chỉ xóa tài nguyên có định danh thuộc project, pipeline hoặc job hiện tại. Tránh wildcard hoặc lệnh xóa diện rộng.
- **Có timeout:** giới hạn thời gian chờ của lệnh xóa và ghi log nếu thao tác chưa hoàn tất.
- **Không phụ thuộc shell state:** dùng tệp, dotenv artifact hoặc biến CI có phạm vi phù hợp để chuyển thông tin giữa job và hook.
- **Không lộ secret:** không in credential, không lưu secret trong artifact và thu hồi credential tạm sau khi dùng.
- **Có cơ chế dự phòng:** gắn TTL hoặc dùng bộ dọn dẹp bên ngoài cho tài nguyên tồn tại ngoài vòng đời của Runner.
- **Quan sát được:** ghi lại tài nguyên nào được tạo, cleanup có được thử hay không và kết quả cuối cùng để nhóm có thể điều tra.

## 9. Tình huống tự kiểm tra

**Tình huống 1:** Một job chạy test thất bại ở lệnh thứ hai trong `script`. `after_script` có cơ hội chạy không?

**Trả lời:** Có. Khi Runner thực thi job bình thường và phần script kết thúc với lỗi, GitLab vẫn chạy `after_script` trước bước upload artifact/cache. Đây là nơi phù hợp để thử dọn dẹp và thu thập log.

**Tình huống 2:** `script` gán `TEMP_DB=ci-123` rồi `after_script` gọi lệnh xóa `$TEMP_DB`. Vì sao lệnh có thể không xóa đúng database?

**Trả lời:** `after_script` chạy trong shell context riêng nên biến shell được gán trong `script` không được giữ lại. Hãy lưu tên database vào tệp trên workspace, dùng biến CI có sẵn hoặc truyền dữ liệu qua artifact phù hợp.

**Tình huống 3:** Người dùng hủy một job đang chạy trên GitLab 17.0 trở lên. Có thể dựa vào `after_script` để thử xóa tài nguyên không?

**Trả lời:** Có. GitLab 17.0+ chạy `after_script` khi job bị hủy trong lúc script đang chạy. Tuy nhiên, đây vẫn là best-effort; Runner mất đột ngột hoặc job bị hủy trước khi bắt đầu có thể khiến hook không chạy.

**Tình huống 4:** Lệnh cleanup trong `after_script` thất bại nhưng `script` trước đó thành công. Job có tự chuyển sang failed không?

**Trả lời:** Không. Lỗi `after_script` không thay đổi mã thoát của phần script. Nếu kết quả cleanup bắt buộc quyết định pipeline thành công hay thất bại, hãy đưa thao tác đó vào một job riêng có trạng thái được theo dõi, đồng thời có cơ chế thu hồi độc lập.

**Tình huống 5:** Một job bị timeout trước khi `after_script` có đủ thời gian xóa môi trường tạm. Cần bổ sung lớp bảo vệ nào?

**Trả lời:** Chừa thời gian hậu xử lý bằng `RUNNER_SCRIPT_TIMEOUT` và `RUNNER_AFTER_SCRIPT_TIMEOUT`, đồng thời đặt TTL hoặc lịch dọn dẹp độc lập cho tài nguyên từ xa để việc thu hồi không phụ thuộc hoàn toàn vào Runner.

## Kết luận

`after_script` là điểm bắt đầu phù hợp để dọn dẹp sau khi script thất bại và, từ GitLab 17.0, sau khi job bị hủy trong lúc script đang chạy. Shell context riêng khiến dữ liệu cần thiết phải được truyền qua tệp hoặc biến có phạm vi phù hợp. Kết hợp `trap`, cleanup job, artifact chẩn đoán và TTL giúp quy trình chịu lỗi tốt hơn. Vì không có hook nào bảo đảm chạy khi Runner bị mất hoặc tiến trình bị kill mạnh, tài nguyên tạm cần có định danh rõ ràng, lệnh xóa an toàn và cơ chế hết hạn độc lập.
