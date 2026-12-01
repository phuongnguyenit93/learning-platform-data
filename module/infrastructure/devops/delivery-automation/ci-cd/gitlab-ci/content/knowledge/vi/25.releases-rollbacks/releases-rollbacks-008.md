# Kiểm tra lại trạng thái hệ thống sau quay lui

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Khi một bản phát hành gây lỗi, quay lui (rollback) giúp đưa ứng dụng về một phiên bản ổn định trước đó. Tuy nhiên, thao tác deploy lại phiên bản cũ thành công chưa chứng minh hệ thống đã phục hồi. Ứng dụng có thể chưa sẵn sàng nhận traffic, một số replica vẫn chạy phiên bản lỗi, worker nền chưa hoạt động hoặc database đã thay đổi theo cách không tương thích.

Bài học này hướng dẫn cách xác minh hệ thống sau rollback bằng cách đối chiếu phiên bản thực tế, kiểm tra health và readiness, chạy smoke test, theo dõi metrics/logs/traces và xác nhận các thành phần phụ trợ. Bài cũng trình bày cách ghi nhận kết quả trong GitLab CI/CD và xử lý khi rollback hoàn tất nhưng hệ thống vẫn chưa khỏe.

Sau bài học, người học có thể:

- Phân biệt rollback job thành công với hệ thống đã phục hồi.
- Xác nhận artifact, commit hoặc image digest đang thực sự chạy.
- Kiểm tra readiness, health endpoint và trạng thái của tất cả replica.
- Chạy smoke test trên các luồng nghiệp vụ quan trọng sau rollback.
- So sánh error rate, latency, throughput và saturation với baseline.
- Kiểm tra database, migration, queue và background workers.
- Thiết lập khoảng thời gian quan sát và tiêu chí kết thúc rollback.
- Tạo job CI/CD vừa rollback vừa xác minh dưới cùng một khóa môi trường.
- Lưu bằng chứng, thông báo trạng thái và quyết định bước xử lý tiếp theo.

## 1. Rollback thành công chưa đồng nghĩa hệ thống đã phục hồi

Rollback thường đưa ứng dụng về phiên bản đã chạy trước đó. Nhưng hệ thống production gồm nhiều thành phần cùng phối hợp: application instances, database, cache, queue, worker, gateway, DNS và các dịch vụ bên ngoài. Việc đổi lại binary hoặc container image chỉ xử lý một phần của trạng thái.

Ví dụ, job rollback có thể deploy thành công JAR phiên bản `2.4.1`, nhưng:

- Một replica vẫn giữ container của phiên bản lỗi `2.5.0`.
- Readiness probe chưa đạt nên service không có đủ endpoint khỏe.
- Database đã chạy migration phá vỡ khả năng tương thích với `2.4.1`.
- Worker nền vẫn chạy image mới hoặc đang xử lý message được tạo bởi phiên bản mới.
- Cache chứa dữ liệu hoặc cấu trúc không tương thích với phiên bản cũ.
- Error rate giảm nhưng vẫn cao hơn baseline, hoặc queue lag tiếp tục tăng.

Vì vậy, cần tách hai kết quả:

| Kết quả | Câu hỏi cần trả lời |
| --- | --- |
| Deployment rollback | GitLab và hệ thống triển khai đã đưa đúng release cũ vào môi trường chưa? |
| Recovery verification | Ứng dụng và các phụ thuộc đã hoạt động ổn định, đáp ứng tiêu chí vận hành chưa? |

Pipeline xanh chỉ xác nhận các lệnh trong job đã kết thúc theo điều kiện thành công. Nó không tự chứng minh mọi luồng nghiệp vụ hoặc mọi replica đã phục hồi.

## 2. Quy trình xác minh sau rollback

Một quy trình xác minh có thể tổ chức thành các bước sau:

1. **Xác nhận mục tiêu rollback:** ghi nhận release/commit/image digest cần quay về và lý do chọn phiên bản đó.
2. **Kiểm tra deployment record:** xác nhận GitLab ghi nhận một deployment rollback mới cho đúng environment.
3. **Đối chiếu phiên bản runtime:** gọi version endpoint hoặc kiểm tra image digest trên từng replica.
4. **Kiểm tra health và readiness:** xác nhận tiến trình, dependency và endpoint phục vụ traffic đã sẵn sàng.
5. **Chạy smoke test:** kiểm tra các luồng nghiệp vụ tối thiểu từ góc nhìn người dùng.
6. **Kiểm tra phụ thuộc:** xác minh database, cache, queue, worker và dịch vụ ngoài.
7. **Quan sát metrics và logs:** so sánh với baseline trước sự cố trong một khoảng thời gian đã định.
8. **Kết luận và lưu bằng chứng:** ghi rõ pass/fail, phiên bản đang chạy, kết quả test và người xác nhận.

```mermaid
flowchart TD
    A[Rollback release đã chọn] --> B[Deploy lại phiên bản ổn định]
    B --> C{Deployment record đúng?}
    C -->|Không| X[Điều tra deploy hoặc dừng quy trình]
    C -->|Có| D[Đối chiếu version và digest]
    D --> E[Health và readiness]
    E --> F[Smoke test nghiệp vụ]
    F --> G[Database, queue, workers]
    G --> H[Quan sát metrics/logs/traces]
    H --> I{Đạt tiêu chí phục hồi?}
    I -->|Có| J[Ghi nhận phục hồi]
    I -->|Không| K[Giữ incident, điều tra và chọn bước tiếp]
```

Không bỏ qua bước xác minh chỉ vì lệnh deploy trả exit code `0`. Nếu một bước quan trọng không thể kiểm tra, hãy ghi nhận rõ là chưa xác minh thay vì đánh dấu hệ thống đã phục hồi.

## 3. Xác nhận đúng release đang chạy

Trước khi kiểm tra chức năng, cần xác nhận hệ thống thực sự chạy phiên bản dự kiến. Không chỉ dựa vào tag dễ thay đổi như `latest` hoặc tên release hiển thị trong pipeline.

Với ứng dụng Java, có thể cung cấp endpoint hoặc metadata version chứa:

- Version ứng dụng.
- Commit SHA được dùng để build.
- Build ID hoặc pipeline ID.
- Artifact checksum hoặc container image digest.
- Thời điểm build và thông tin release.

Ví dụ phản hồi từ endpoint `/version`:

```json
{
  "version": "2.4.1",
  "commit": "8f13a7d9c4...",
  "buildId": "pipeline-4821",
  "imageDigest": "sha256:4a8d..."
}
```

Giá trị trên chỉ là minh họa. Endpoint thực tế không nên tiết lộ thông tin nhạy cảm như secret, token, đường dẫn nội bộ hoặc cấu hình bảo mật.

Với Kubernetes, ngoài version endpoint qua load balancer, hãy kiểm tra image digest và trạng thái rollout của từng workload/pod. Một service có thể định tuyến tới nhiều replica; một request thành công không bảo đảm mọi replica đã chạy cùng phiên bản.

Với JAR/WAR được triển khai trực tiếp, đối chiếu checksum của file đã phát hành với checksum trong release manifest hoặc artifact metadata. Nếu cần truy vết, lưu commit SHA và digest trong deployment record hoặc log phát hành.

## 4. Kiểm tra deployment record trong GitLab

GitLab ghi nhận lịch sử deployment theo environment. Khi rollback một deployment về một commit cụ thể qua giao diện Environments, GitLab tạo một deployment mới với job ID riêng, trỏ tới commit được quay về. Deployment mới này là một sự kiện trong lịch sử, không xóa lịch sử của deployment gây lỗi.

Quy trình kiểm tra:

1. Mở **Operate/Deployments > Environments** (tên mục có thể khác theo phiên bản giao diện).
2. Chọn environment cần phục hồi, ví dụ `production`.
3. Mở deployment mới nhất và xác nhận trạng thái thành công.
4. Đối chiếu commit SHA hoặc release được ghi nhận với mục tiêu rollback.
5. Kiểm tra job triển khai và thời điểm hoàn tất.
6. Mở pipeline liên quan để xem job verification và artifact bằng chứng.

GitLab rollback chỉ chạy deployment jobs. Nếu quy trình cũ có job riêng tạo artifact, Terraform plan hoặc dữ liệu cần thiết trước deploy, các bước tạo đó có thể cần được chạy lại hoặc artifact phải được lưu đủ lâu và truy xuất rõ ràng. Đừng giả định rollback UI tự chạy toàn bộ pipeline ban đầu.

Deployment record là bằng chứng GitLab ghi nhận một lần triển khai. Nó chưa phải bằng chứng ứng dụng đang healthy; vẫn cần kiểm tra runtime và hành vi thực tế.

## 5. Kiểm tra health và readiness

Hai loại probe thường có mục đích khác nhau:

| Kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Liveness/health | Tiến trình có còn hoạt động hay bị treo không? | Endpoint nội bộ xác nhận event loop hoặc process còn phản hồi. |
| Readiness | Instance có đủ điều kiện nhận traffic không? | Kiểm tra dependency bắt buộc, kết nối database hoặc trạng thái khởi tạo. |
| Startup | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Cho phép ứng dụng khởi động lâu mà chưa bị liveness probe kết luận lỗi. |

Tên endpoint và semantics phụ thuộc nền tảng. Ví dụ ứng dụng Spring Boot có thể dùng `/actuator/health/liveness` và `/actuator/health/readiness` nếu đã cấu hình Actuator phù hợp. Không nên dùng một endpoint chỉ kiểm tra process còn sống để kết luận toàn bộ dependency đã sẵn sàng.

Sau rollback, xác minh:

- Tất cả replica đã đạt trạng thái ready.
- Không có pod/container restart liên tục hoặc crash loop.
- Load balancer/service discovery chỉ gửi traffic tới instance khỏe.
- Số replica sẵn sàng đạt mức tối thiểu đã định.
- Không có instance chạy lẫn phiên bản cũ và mới ngoài chủ đích.
- Dependency bắt buộc có thể kết nối và trả lời trong giới hạn timeout.

Nếu có nhiều region hoặc availability zone, kiểm tra từng vùng. Một endpoint toàn cục có thể trả lời thành công dù một vùng vẫn đang lỗi.

## 6. Chạy smoke test sau rollback

Smoke test xác minh những luồng cốt lõi từ góc nhìn người dùng hoặc client. Bộ test nên nhỏ, ổn định và có thời gian chạy ngắn để hỗ trợ quyết định phục hồi nhanh.

Ví dụ các kiểm tra:

- Trang hoặc API chính trả mã HTTP mong đợi.
- Người dùng thử nghiệm có thể đăng nhập.
- Đọc một bản ghi hoặc tài nguyên quan trọng thành công.
- Tạo một giao dịch thử hoặc thao tác ghi an toàn trong môi trường kiểm thử.
- Một luồng nghiệp vụ quan trọng hoàn tất từ đầu đến cuối.
- Các endpoint phụ thuộc như search, upload hoặc payment sandbox phản hồi bình thường.

Ví dụ script shell:

```bash
#!/usr/bin/env bash
set -euo pipefail

base_url="${PRODUCTION_URL:?PRODUCTION_URL is required}"
expected_version="${EXPECTED_RELEASE:?EXPECTED_RELEASE is required}"

curl --fail --silent --show-error "$base_url/health/ready"
actual_version="$(curl --fail --silent --show-error "$base_url/version" | jq -r '.version')"

if [ "$actual_version" != "$expected_version" ]; then
  echo "Unexpected version: expected=$expected_version actual=$actual_version" >&2
  exit 1
fi

./ci/smoke-test-critical-flows.sh "$base_url"
```

Script trên giả định đã có `jq`, endpoint version trả JSON và bộ smoke test được triển khai riêng. Thay URL, phiên bản mong đợi và các luồng test theo ứng dụng. Tránh tạo giao dịch thật hoặc gửi thông báo tới người dùng thật trong smoke test; dùng dữ liệu và tài khoản kiểm thử an toàn.

Smoke test thành công là tín hiệu tốt nhưng không thay thế kiểm tra metrics trong một khoảng thời gian. Một lỗi có thể chỉ xuất hiện khi có tải thật, dữ liệu lớn hoặc tác vụ nền chạy đến chu kỳ tiếp theo.

## 7. Kiểm tra metrics sau rollback

Metrics giúp xác định hệ thống có phục hồi về mức vận hành chấp nhận được hay không. Hãy so sánh với baseline trước sự cố và ngưỡng SLO/alert của dịch vụ.

| Nhóm chỉ số | Cần quan sát | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Availability | Tỷ lệ request thành công, uptime, health check. | 5xx hoặc timeout còn cao. |
| Latency | p50, p95, p99 và thời gian dependency. | Độ trễ vẫn cao dù error rate giảm. |
| Traffic | Request rate, số phiên, throughput. | Traffic giảm bất thường hoặc một phần vùng không nhận request. |
| Saturation | CPU, memory, thread pool, connection pool. | Tài nguyên chạm ngưỡng, throttling hoặc OOM. |
| Database | Connection, query latency, lock, replication lag. | Pool cạn, query chậm hoặc replica lag tăng. |
| Queue/worker | Queue depth, consumer lag, retry và dead-letter. | Message tồn đọng hoặc worker không tiêu thụ. |

Không chỉ xem một điểm đo ngay sau deploy. Chọn khoảng quan sát phù hợp với chu kỳ hoạt động của dịch vụ, ví dụ 5–15 phút cho smoke metrics ban đầu và lâu hơn nếu có batch, scheduled jobs hoặc lưu lượng biến động theo giờ. Thời lượng cụ thể phải dựa trên SLO, traffic pattern và mức độ rủi ro.

Một rollback có thể làm error rate giảm ngay nhưng latency hoặc queue lag cần thêm thời gian để trở về bình thường. Hãy ghi rõ chỉ số nào đã đạt ngưỡng và chỉ số nào vẫn đang được theo dõi.

## 8. Đọc logs, traces và cảnh báo

Metrics cho biết điều gì đang xảy ra; logs và traces giúp tìm nguyên nhân. Sau rollback, hãy tìm dấu hiệu cho thấy phiên bản cũ thực sự nhận traffic và các lỗi liên quan tới phiên bản mới đã giảm.

Kiểm tra:

- Application logs có lỗi khởi động, dependency hoặc cấu hình không?
- Có exception mới xuất hiện sau rollback không?
- Trace có cho thấy thời gian chờ ở database, cache hoặc dịch vụ ngoài tăng không?
- Alert liên quan sự cố ban đầu đã được resolve hay vẫn firing?
- Có alert mới do rollback gây ra, ví dụ schema mismatch hoặc consumer incompatibility không?
- Log của các replica có cùng version/build identifier không?

Nên dùng correlation ID hoặc trace ID để theo dõi một luồng từ gateway qua service tới database/queue. Tránh chỉ tìm theo một chuỗi lỗi chung vì có thể bỏ sót một phần request.

Không tắt cảnh báo chỉ để dashboard chuyển xanh. Chỉ resolve alert khi điều kiện kích hoạt đã hết hoặc người chịu trách nhiệm đã ghi nhận trạng thái phù hợp.

## 9. Xác minh database và migration

Rollback ứng dụng không tự động đảo ngược database schema hoặc dữ liệu đã được ghi. Đây là một trong những rủi ro lớn nhất khi quay về phiên bản cũ.

Trước khi kết luận phục hồi, kiểm tra:

- Phiên bản cũ có tương thích schema hiện tại không?
- Migration vừa chạy có thay đổi hoặc xóa cột, index hay constraint mà bản cũ cần không?
- Dữ liệu đã được chuyển đổi có còn đọc được bởi bản cũ không?
- Có transaction hoặc thao tác ghi dở dang cần đối soát không?
- Replication lag, lock và connection pool có trở lại mức bình thường không?
- Các tác vụ data backfill có tiếp tục chạy và gây tải bất thường không?

Ưu tiên chiến lược migration tương thích ngược: thêm cấu trúc mới trước, deploy code có thể làm việc với cả schema cũ và mới, chuyển đổi dữ liệu, rồi chỉ xóa cấu trúc cũ trong một release sau khi không còn phiên bản nào sử dụng.

Nếu migration phá hủy đã được áp dụng, redeploy binary cũ có thể không đủ. Có thể cần forward-fix, migration phục hồi hoặc restore database từ backup/PITR theo quy trình riêng. Những thao tác này có rủi ro mất dữ liệu và phải được điều phối bởi người có trách nhiệm dữ liệu; không tự động chạy destructive restore chỉ vì rollback ứng dụng thất bại.

## 10. Kiểm tra cache, queue và background workers

Ứng dụng có thể phục vụ request chính nhưng vẫn lỗi ở các thành phần bất đồng bộ. Sau rollback, xác minh:

- Worker chạy cùng phiên bản tương thích với application server.
- Consumer đã kết nối lại broker và xử lý message mới.
- Queue depth và consumer lag không tiếp tục tăng.
- Dead-letter queue không tăng bất thường.
- Retry không tạo ra thao tác lặp hoặc giao dịch trùng.
- Cache được invalidation hoặc giữ nguyên theo đúng schema của phiên bản cũ.
- Scheduled jobs không chạy đồng thời hai lần hoặc thực hiện tác vụ theo logic phiên bản mới.
- Session/token được phát hành bởi phiên bản mới vẫn được phiên bản cũ xử lý an toàn, nếu hệ thống có yêu cầu đó.

Nếu message schema thay đổi, kiểm tra khả năng đọc message do phiên bản mới tạo trước khi rollback consumer. Có thể cần giữ consumer tương thích cả hai định dạng hoặc xử lý message tồn đọng trước khi hoàn tất rollback.

## 11. Xác minh qua nhiều replica và vùng triển khai

Kiểm tra qua load balancer chỉ quan sát một phần hệ thống. Nếu ứng dụng có nhiều replica, cần xác minh tất cả replica đã nhận release cũ.

Ví dụ Kubernetes:

```bash
kubectl rollout status deployment/app -n production --timeout=180s
kubectl get pods -n production -l app=app -o wide
kubectl get deployment app -n production -o jsonpath='{.spec.template.spec.containers[*].image}'
```

Các lệnh trên giúp kiểm tra rollout và image được khai báo. Để xác minh digest thực tế đang chạy, cần xem `imageID` của container trong pod status và so sánh với digest mong đợi. Tên tag giống nhau không bảo đảm nội dung image giống nhau nếu registry cho phép ghi đè tag.

Với triển khai nhiều region, kiểm tra từng region/cluster và trạng thái traffic routing. Không đưa toàn bộ traffic trở lại một vùng cho tới khi vùng đó đạt readiness và các dependency cần thiết.

## 12. Xác định tiêu chí phục hồi và thời gian quan sát

Trước khi rollback, nhóm nên xác định tiêu chí nào cho phép kết thúc incident. Nếu chỉ quyết định sau khi deploy, nhóm có thể kết luận quá sớm hoặc tiếp tục chờ mà không có mục tiêu rõ ràng.

Một bộ tiêu chí tham khảo:

| Tiêu chí | Ví dụ điều kiện đạt |
| --- | --- |
| Version | Tất cả replica phục vụ traffic chạy đúng release đã chọn. |
| Readiness | Tỷ lệ instance ready đạt ngưỡng vận hành. |
| Smoke tests | Tất cả luồng nghiệp vụ quan trọng thành công. |
| Error rate | 5xx và timeout trở về dưới ngưỡng cảnh báo. |
| Latency | p95/p99 trở về trong SLO hoặc baseline đã định. |
| Dependencies | Database, cache, queue và workers hoạt động bình thường. |
| Alerts | Alert nghiêm trọng liên quan sự cố đã resolve hoặc có kế hoạch xử lý rõ ràng. |
| Observation | Các tiêu chí duy trì ổn định trong khoảng thời gian được quy định. |

Ngưỡng số cụ thể cần lấy từ SLO và đặc điểm dịch vụ, không dùng một giá trị chung cho mọi hệ thống. Nếu traffic hiện tại thấp, một smoke test có thể không đại diện cho tải bình thường; cần xem thêm synthetic checks hoặc dữ liệu từ thời điểm có tải.

## 13. Tổ chức rollback và verification trong GitLab CI/CD

Nếu muốn tự động hóa xác minh, có thể đặt rollback và các kiểm tra quan trọng trong cùng một job. Cách này giữ `resource_group` trong toàn bộ thời gian rollback và verification, tránh một deployment khác chen vào giữa hai bước.

Ví dụ:

```yaml
stages:
  - recovery

rollback_and_verify_production:
  stage: recovery
  image: registry.example/ci/recovery-tools:1.0
  resource_group: production
  environment:
    name: production
  when: manual
  allow_failure: false
  interruptible: false
  timeout: 20m
  script:
    - ./ci/rollback.sh "$ROLLBACK_RELEASE_ID"
    - ./ci/wait-for-ready.sh "$PRODUCTION_URL/health/ready"
    - ./ci/assert-version.sh "$PRODUCTION_URL/version" "$EXPECTED_RELEASE"
    - ./ci/smoke-test-critical-flows.sh "$PRODUCTION_URL"
    - ./ci/check-recovery-metrics.sh --window 10m
```

Ví dụ dùng image công cụ nội bộ minh họa; image thực tế phải có deployment CLI mà `rollback.sh` sử dụng, cùng `bash`, `curl` và `jq` nếu các script cần chúng. Các script recovery phải được triển khai và `ROLLBACK_RELEASE_ID`, `EXPECTED_RELEASE`, `PRODUCTION_URL` phải được cấp từ nguồn đáng tin cậy. Job production là manual gate bắt buộc; cần protected environment để giới hạn người có quyền chạy. `resource_group: production` giữ khóa trong toàn bộ script, còn `interruptible: false` tránh GitLab tự hủy job giữa chừng theo cơ chế interruptible.

Các script phải trả mã thoát khác 0 khi tiêu chí quan trọng không đạt. Không để `check-recovery-metrics.sh` luôn trả `0` chỉ để pipeline xanh; hãy phân biệt điều kiện bắt buộc với cảnh báo cần theo dõi.

Nếu tách rollback và verification thành hai job, mỗi job có thể khai báo cùng `resource_group`, nhưng khóa được giải phóng giữa hai job. Một deployment khác có thể chạy vào khoảng giữa đó. Với quy trình cần bảo đảm liên tục, hãy dùng một job orchestration giữ khóa xuyên suốt hoặc một cơ chế khóa ở tầng triển khai.

## 14. Lưu ý khi dùng nút Rollback trong GitLab Environments

GitLab cung cấp thao tác **Rollback environment** từ deployment history. Khi rollback một deployment cụ thể, GitLab tạo deployment mới trỏ về commit được chọn và chạy deployment job tương ứng. Cần lưu ý:

- Rollback dựa trên deployment process được định nghĩa trong `script` của deployment job.
- GitLab chạy deployment jobs; các job trước đó tạo artifact hoặc plan có thể không tự chạy lại.
- Nếu deployment cần artifact đã hết hạn hoặc dữ liệu build không còn, cần tạo lại hoặc lấy sản phẩm từ registry trước khi rollback.
- Nếu bật **Prevent outdated deployment jobs**, nút rollback tới deployment cũ có thể bị ẩn hoặc vô hiệu hóa. GitLab bật mặc định **Allow job retries for rollback deployments** để cho phép retry deployment job cũ cho mục đích rollback. Nếu project tắt tùy chọn này, khi cần quay về phiên bản trước phải tạo pipeline mới trên commit cũ. Project nhạy cảm có thể tắt retry rollback để siết quyền, vì vậy hãy kiểm tra chính sách project trước khi thao tác.
- Deployment history ghi nhận sự kiện rollback như một deployment mới, vì vậy có thể truy vết ai đã chạy và commit nào được triển khai.

Thao tác rollback trên giao diện không tự chạy mọi smoke test hoặc xác minh database của ứng dụng. Hãy gắn verification vào deployment job, pipeline recovery riêng hoặc runbook sau rollback.

## 15. Khi rollback xong nhưng verification thất bại

Nếu rollback job thành công nhưng một hoặc nhiều tiêu chí phục hồi không đạt, hãy giữ trạng thái incident đang mở và xử lý theo thứ tự:

1. Xác định lỗi thuộc deployment, runtime, database, queue hay traffic routing.
2. Kiểm tra version/digest trên từng replica và loại trừ trạng thái triển khai một phần.
3. Giữ hoặc giảm traffic nếu hệ thống chưa an toàn để phục vụ người dùng.
4. Kiểm tra schema/data compatibility và các side effects không thể đảo ngược.
5. Thu thập logs, traces, metrics và deployment IDs để tìm nguyên nhân.
6. Chọn hành động tiếp theo: hoàn tất rollback, forward-fix, failover hoặc khôi phục dữ liệu theo quy trình được phê duyệt.
7. Chạy lại toàn bộ verification sau khi thay đổi, không chỉ lặp lại bước đã pass.

Không rollback liên tục qua nhiều phiên bản mà không xác định nguyên nhân. Mỗi lần thay đổi production có thể tạo thêm side effects và làm khó việc đối soát dữ liệu.

## 16. Ghi nhận bằng chứng và thông báo phục hồi

Kết quả verification nên được lưu ở nơi nhóm có thể truy vết cùng incident và deployment. Có thể lưu summary artifact hoặc ghi vào incident record.

Thông tin nên có:

- Environment và deployment ID mới sau rollback.
- Release/version, commit SHA và image digest thực tế.
- Thời điểm rollback bắt đầu và kết thúc.
- Kết quả health/readiness và số replica healthy.
- Smoke test đã chạy và kết quả từng luồng.
- Metrics được so sánh, baseline và khoảng thời gian quan sát.
- Trạng thái database migration, queue và background workers.
- Alert còn mở, rủi ro còn lại và người chịu trách nhiệm theo dõi.
- Người thực hiện và người xác nhận phục hồi.

Ví dụ summary dạng Markdown:

```markdown
## Rollback verification
- Environment: production
- Restored release: 2.4.1
- Commit: 8f13a7d9c4...
- Image digest: sha256:4a8d...
- Deployment ID: 91342
- Readiness: PASS (12/12 replicas)
- Smoke tests: PASS (5/5 critical flows)
- Error rate: within SLO during 10-minute observation
- Database/queue: checked; no growing lag
- Remaining risks: none identified / list outstanding items
- Verified by: on-call engineer
```

Chỉ ghi `recovered` hoặc `resolved` khi các tiêu chí bắt buộc đã đạt và người chịu trách nhiệm đã xác nhận. Nếu còn một chỉ số chưa đủ dữ liệu, hãy ghi `monitoring` hoặc trạng thái tương ứng của quy trình incident.

## 17. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Rollback job xanh nhưng ứng dụng vẫn lỗi | Chỉ kiểm tra lệnh deploy, không kiểm tra runtime. | Xác minh version, readiness, smoke tests và metrics. |
| Version endpoint trả phiên bản cũ nhưng một số request vẫn lỗi | Replica chưa đồng bộ hoặc lỗi nằm ở dependency. | Kiểm tra từng replica, routing, database và worker. |
| Health endpoint xanh nhưng người dùng vẫn lỗi | Endpoint chỉ kiểm tra process, không kiểm tra luồng nghiệp vụ. | Thêm readiness và smoke tests từ góc nhìn client. |
| Smoke test pass nhưng lỗi xuất hiện sau vài phút | Lỗi phụ thuộc tải, queue hoặc tác vụ nền. | Quan sát metrics trong thời gian đủ dài và kiểm tra workers. |
| Ứng dụng cũ không tương thích database | Migration đã thay đổi schema hoặc dữ liệu theo hướng phá vỡ tương thích. | Forward-fix, migration phục hồi hoặc restore theo quy trình dữ liệu. |
| Một số pod vẫn chạy image mới | Rollout chưa hoàn tất hoặc replica cũ chưa bị thay thế. | Kiểm tra image digest và rollout status của tất cả pod. |
| GitLab không có artifact để rollback | Artifact hết hạn hoặc job tạo artifact không được chạy lại. | Dùng registry lưu release bất biến hoặc chạy lại bước tạo artifact cần thiết. |
| Verification job không chạy khi rollback từ UI | GitLab chỉ chạy deployment jobs trong thao tác rollback. | Gắn verification vào deployment script hoặc chạy pipeline recovery riêng. |
| Deployment khác chen vào giữa rollback và verify | Hai bước là hai job riêng, khóa được giải phóng giữa chúng. | Giữ rollback và verify trong một job hoặc khóa ngoài xuyên suốt. |
| Alert vẫn firing sau rollback | Điều kiện phục hồi chưa đạt hoặc alert có độ trễ. | Kiểm tra dữ liệu nguồn, threshold và thời gian đánh giá trước khi resolve. |

## 18. Nguyên tắc kiểm tra trạng thái sau rollback

- Xem rollback là một deployment mới cần được xác minh.
- Đối chiếu release, commit SHA và digest thực tế đang chạy.
- Kiểm tra mọi replica, vùng và workload liên quan.
- Phân biệt liveness, readiness và kiểm thử nghiệp vụ.
- Chạy smoke test an toàn trên các luồng quan trọng.
- Theo dõi error rate, latency, traffic, saturation, database và queue.
- Kiểm tra migration, dữ liệu, cache và background workers vì chúng không tự quay lui cùng binary.
- So sánh với SLO/baseline trong một khoảng quan sát xác định.
- Giữ incident mở nếu bất kỳ tiêu chí bắt buộc nào chưa đạt.
- Lưu deployment ID, release identity, kết quả test và metrics làm bằng chứng.
- Giữ khóa môi trường trong toàn bộ thao tác rollback và verification khi cần tránh deployment cạnh tranh.
- Không coi pipeline xanh hoặc một health endpoint đơn lẻ là bằng chứng phục hồi đầy đủ.

Rollback chỉ hoàn tất về mặt vận hành khi hệ thống chạy đúng phiên bản dự kiến, các luồng nghiệp vụ quan trọng hoạt động, phụ thuộc ổn định và metrics trở lại mức chấp nhận được trong khoảng quan sát đã định. Quy trình xác minh rõ ràng giúp nhóm biết khi nào có thể kết thúc incident và khi nào cần tiếp tục điều tra hoặc thực hiện biện pháp phục hồi khác.

## Tài liệu tham khảo

- [GitLab Docs: Deployments and rollback](https://docs.gitlab.com/ci/environments/deployments/)
- [GitLab Docs: Deployment safety and outdated deployment jobs](https://docs.gitlab.com/ci/environments/deployment_safety/)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
