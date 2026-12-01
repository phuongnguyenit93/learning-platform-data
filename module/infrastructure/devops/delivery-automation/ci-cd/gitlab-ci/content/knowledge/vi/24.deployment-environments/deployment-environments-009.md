# Kiểm tra sức khỏe sau triển khai trước khi ghi nhận hoàn tất

Một lệnh triển khai trả về thành công chỉ cho biết công cụ triển khai đã hoàn thành thao tác theo cách nó hiểu. Điều đó chưa chứng minh ứng dụng đang phục vụ được người dùng. Pod có thể đã được tạo nhưng chưa sẵn sàng nhận traffic, service có thể trỏ nhầm phiên bản, endpoint có thể trả lỗi, hoặc ứng dụng khởi động được nhưng không kết nối được cơ sở dữ liệu và message broker.

Kiểm tra sức khỏe sau triển khai (post-deployment health check) xác nhận phiên bản vừa phát hành đã khởi động, sẵn sàng phục vụ và đáp ứng những hành vi quan trọng từ góc nhìn của consumer. Trong GitLab CI/CD, bước này cần là một điều kiện của quy trình phát hành: chỉ khi kiểm tra đạt, pipeline mới ghi nhận job triển khai thành công và cho phép các bước phát hành tiếp theo tiếp tục.

Bài học này trình bày cách phân biệt health probe với smoke test, kiểm tra rollout và phiên bản thực tế, đặt giới hạn thời gian/retry, quan sát metrics sau triển khai và xử lý khi health check thất bại.

## 1. Vì sao phải kiểm tra sau khi triển khai?

Quy trình deploy thường đi qua nhiều trạng thái:

1. Pipeline build và đóng gói artifact.
2. Công cụ triển khai gửi cấu hình hoặc image đến môi trường đích.
3. Nền tảng tạo hoặc thay thế instance, pod hay process.
4. Ứng dụng khởi động và nạp cấu hình.
5. Instance trở nên sẵn sàng nhận traffic.
6. Request thực tế đi qua ingress, load balancer, service và ứng dụng.
7. Các hành vi nghiệp vụ cùng dependency quan trọng hoạt động bình thường.

Một lệnh `kubectl apply`, `helm upgrade` hoặc API deploy thành công thường chỉ xác nhận cấu hình đã được chấp nhận. Nó không chứng minh các bước sau đã hoàn tất. Ngay cả `kubectl rollout status` thành công cũng chủ yếu xác nhận rollout đạt trạng thái mà Kubernetes xem là hoàn tất; nó không thay thế kiểm tra end-to-end qua URL mà người dùng truy cập.

Health check sau deploy giúp phát hiện sớm:

- Container khởi động lỗi, crash loop hoặc không đạt readiness.
- Service/Ingress trỏ sai port, hostname, route hoặc certificate.
- Ứng dụng chạy phiên bản cũ do cache, tag mutable hoặc rollout chưa thay thế hết instance.
- Cấu hình hoặc secret ở môi trường đích bị thiếu.
- Database, cache, queue hoặc dịch vụ phụ trợ không đáp ứng.
- Request nghiệp vụ quan trọng trả kết quả sai dù endpoint health cơ bản vẫn xanh.
- Hiệu năng hoặc tỷ lệ lỗi suy giảm sau khi tăng traffic.

## 2. Phân biệt startup, liveness và readiness

Trong Kubernetes, ba loại probe có mục tiêu riêng:

| Probe | Câu hỏi cần trả lời | Khi thất bại |
| --- | --- | --- |
| Startup probe | Ứng dụng đã khởi động xong chưa? | Kubernetes tiếp tục chờ theo cấu hình; khi vượt ngưỡng thất bại, container bị khởi động lại |
| Liveness probe | Process còn sống và có khả năng tiếp tục hoạt động không? | Kubernetes khởi động lại container sau khi vượt ngưỡng thất bại |
| Readiness probe | Instance có thể nhận traffic ngay lúc này không? | Instance bị loại khỏi các endpoint nhận traffic cho đến khi readiness thành công |

Startup probe hữu ích cho ứng dụng khởi động lâu. Khi đã khai báo startup probe, Kubernetes chưa chạy liveness và readiness probe cho container cho đến khi startup probe thành công. Điều này tránh việc liveness probe khởi động lại ứng dụng trong lúc nó vẫn đang nạp dữ liệu hoặc warm up hợp lệ.

Liveness nên kiểm tra tình trạng nội bộ của process, ví dụ event loop còn phản hồi hoặc ứng dụng không bị deadlock. Tránh để liveness phụ thuộc trực tiếp vào mọi dịch vụ bên ngoài. Nếu database tạm thời mất kết nối và liveness cũng thất bại, Kubernetes có thể khởi động lại hàng loạt instance, làm sự cố nặng hơn.

Readiness nên phản ánh khả năng phục vụ request. Có thể bao gồm dependency thiết yếu như database hoặc message broker, nhưng cần xác định rõ dependency nào thực sự bắt buộc cho request đó. Nếu mọi dependency phụ đều khiến tất cả replica chuyển sang not-ready, hệ thống có thể tự loại hết năng lực phục vụ trong một sự cố phụ trợ.

Ví dụ cấu hình probe:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: app
          image: registry.example.com/team/order-api:release
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Các endpoint trong ví dụ là hợp đồng do ứng dụng cung cấp, không phải đường dẫn Kubernetes tự tạo. Hãy chọn đường dẫn, port, timeout và ngưỡng theo framework cùng thời gian khởi động thực tế của ứng dụng.

## 3. Health endpoint phải có hợp đồng rõ ràng

Một endpoint health hữu ích nên có hành vi và schema ổn định. Ví dụ:

~~~http
GET /health/ready
~~~

Phản hồi khi sẵn sàng:

~~~json
{
  "status": "UP"
}
~~~

Khi ứng dụng chưa sẵn sàng, endpoint có thể trả HTTP status khác 2xx hoặc JSON có trạng thái không phải `UP`, tùy hợp đồng được thống nhất. Job CI cần kiểm tra cả HTTP response lẫn nội dung phản hồi.

Endpoint health không nên trả password, token, connection string, biến môi trường hoặc thông tin hạ tầng nhạy cảm. Nếu cần chẩn đoán sâu, ghi chi tiết trong log/metrics có kiểm soát quyền truy cập. Endpoint công khai nên trả lượng thông tin tối thiểu cần thiết.

Nên tách các endpoint theo mục đích:

- `/health/live`: process còn hoạt động.
- `/health/ready`: instance có thể phục vụ request.
- `/health/startup`: quá trình khởi động đã hoàn tất.
- `/version` hoặc `/build-info`: phiên bản, commit SHA hoặc build identifier đang chạy.

Không nên dùng một endpoint duy nhất vừa kiểm tra liveness, readiness, toàn bộ dependency và mọi nghiệp vụ. Các mục tiêu khác nhau có thể cần chính sách timeout, failure threshold và phản ứng khác nhau.

## 4. Kiểm tra rollout và kiểm tra từ góc nhìn người dùng

Với Kubernetes, có thể chờ Deployment rollout:

~~~bash
kubectl rollout status deployment/order-api \
  --namespace production \
  --timeout=180s
~~~

Lệnh này chờ trạng thái rollout của Deployment. Nếu vượt timeout hoặc rollout thất bại, job trả mã lỗi khác 0. Hãy xác định đúng cluster context, namespace và deployment name trước khi chạy.

Sau rollout, kiểm tra endpoint qua đường truy cập mà consumer thực sự sử dụng:

~~~bash
curl --fail --show-error --location \
  --connect-timeout 3 \
  --max-time 10 \
  https://app.example.com/health/ready
~~~

Gọi trực tiếp ClusterIP hoặc Pod IP chỉ kiểm tra một phần đường đi. Nếu người dùng truy cập qua DNS, TLS, ingress, API gateway hoặc load balancer, hãy thực hiện kiểm tra từ một Runner có network route tương ứng và gọi hostname bên ngoài đó.

Khi cần xác minh từng replica, có thể kiểm tra trạng thái pod và readiness riêng. Tuy nhiên, kiểm tra end-to-end qua service/ingress vẫn quan trọng vì đó là đường request thực tế đi qua.

## 5. Xác minh đúng phiên bản vừa triển khai

Một health endpoint trả `UP` có thể đang phản hồi từ phiên bản cũ. Vì vậy, health check nên xác minh build identifier hoặc commit SHA.

Ví dụ endpoint:

~~~http
GET /version
~~~

~~~json
{
  "version": "8f3c2a1b...",
  "buildTime": "2026-12-01T10:30:00Z"
}
~~~

Pipeline có thể so sánh trường `version` với `CI_COMMIT_SHA`:

~~~bash
curl --fail --silent --show-error --location \
  https://app.example.com/version \
  --output version.json

jq -e --arg expected "$CI_COMMIT_SHA" \
  '.version == $expected' version.json
~~~

Không dùng tag mutable như `latest` làm bằng chứng duy nhất của phiên bản. Với container image, nên ghi nhận và triển khai theo digest. Với artifact dạng JAR/ZIP, có thể nhúng commit SHA vào build metadata và cung cấp qua endpoint phiên bản.

Trong hệ thống nhiều replica hoặc rolling deployment, trong một khoảng thời gian ngắn có thể còn request đến phiên bản cũ. Hãy xác định rõ điều kiện hoàn tất: toàn bộ replica mới đã Ready, service đã chuyển traffic theo chiến lược triển khai, và endpoint phiên bản phản hồi đúng build identifier mong đợi.

## 6. Retry có giới hạn và deadline rõ ràng

Ngay sau khi deploy, ứng dụng có thể cần vài giây để đăng ký service, cập nhật DNS, warm cache hoặc hoàn tất startup. Một lần kiểm tra ngay lập tức có thể thất bại dù deployment vẫn đang tiến triển.

Thay vì retry vô hạn, hãy đặt:

- Số lần thử tối đa.
- Timeout kết nối cho mỗi request.
- Timeout tổng cho mỗi request.
- Khoảng nghỉ hoặc backoff giữa các lần thử.
- Deadline tổng cho cả bước health check.
- Log rõ lần thử, endpoint và loại lỗi nhưng không in secret.

Ví dụ script chờ readiness và xác minh version:

~~~bash
#!/usr/bin/env sh
set -eu

BASE_URL="$1"
EXPECTED_VERSION="$2"
ATTEMPT=1
MAX_ATTEMPTS=12

while [ "$ATTEMPT" -le "$MAX_ATTEMPTS" ]; do
  if curl --fail --silent --show-error --location \
      --connect-timeout 3 --max-time 5 \
      "$BASE_URL/health/ready" --output ready.json \
    && jq -e '.status == "UP"' ready.json >/dev/null \
    && curl --fail --silent --show-error --location \
      --connect-timeout 3 --max-time 5 \
      "$BASE_URL/version" --output version.json \
    && jq -e --arg expected "$EXPECTED_VERSION" \
      '.version == $expected' version.json >/dev/null; then
    echo "Readiness and deployed version verified."
    exit 0
  fi

  echo "Health check attempt $ATTEMPT/$MAX_ATTEMPTS failed." >&2
  if [ "$ATTEMPT" -lt "$MAX_ATTEMPTS" ]; then
    sleep 5
  fi
  ATTEMPT=$((ATTEMPT + 1))
done

echo "Post-deployment health check did not pass before the deadline." >&2
exit 1
~~~

Trong ví dụ, mỗi request có giới hạn thời gian và job thử tối đa 12 lần. Vì mỗi lần thử gọi hai endpoint tuần tự, tổng thời gian tối đa có thể gần ba phút, chưa tính thời gian khởi tạo job. Điều chỉnh số lần, khoảng nghỉ và timeout theo startup time/SLA của hệ thống; không kéo dài vô hạn để che lỗi.

Retry phù hợp với lỗi tạm thời như connection refused trong lúc service khởi động hoặc một số lỗi gateway ngắn hạn. HTTP 401/403 thường cần kiểm tra quyền; HTTP 404 có thể là sai route hoặc ứng dụng chưa sẵn sàng; phản hồi sai version hoặc JSON không hợp lệ cần được ghi nhận rõ ràng. Không biến một lỗi logic hoặc version mismatch thành pass chỉ bằng cách retry liên tục.

## 7. Smoke test sau health check cơ bản

Health endpoint chỉ kiểm tra một phần trạng thái ứng dụng. Smoke test nên thực hiện một số hành vi tối thiểu qua API hoặc giao diện mà consumer sử dụng.

Ví dụ với một dịch vụ quản lý đơn hàng:

1. Gọi endpoint đọc cấu hình công khai hoặc danh mục thử nghiệm.
2. Tạo một đơn hàng thử nghiệm bằng dữ liệu có thể nhận diện.
3. Đọc lại đơn hàng và xác nhận trạng thái ban đầu.
4. Nếu có xử lý bất đồng bộ, chờ trạng thái hoàn tất với timeout giới hạn.
5. Xóa dữ liệu thử nghiệm hoặc đánh dấu để cleanup độc lập thu hồi.

Smoke test cần nhỏ, nhanh, có dữ liệu riêng và không gây tác động ngoài ý muốn. Không dùng tài khoản khách hàng thật hoặc thao tác thanh toán thật trong kiểm tra phát hành. Nếu test tạo tài nguyên bên ngoài, áp dụng ownership/TTL để xử lý khi job bị hủy.

Nên phân biệt:

| Kiểm tra | Phạm vi |
| --- | --- |
| Readiness | Instance có nhận traffic được không? |
| Version check | Đúng build/commit vừa triển khai chưa? |
| Smoke test | Một số hành vi cốt lõi có hoạt động không? |
| Synthetic monitoring | Hành vi người dùng được mô phỏng định kỳ từ một vị trí quan sát |
| Metrics/observability gate | Error rate, latency, saturation và dependency có nằm trong ngưỡng chấp nhận không? |

## 8. Quan sát metrics trong cửa sổ sau triển khai

Một số lỗi chỉ xuất hiện khi có traffic thật. Ví dụ, request chậm dần do connection pool cạn, tỷ lệ lỗi tăng khi một dependency nhận tải, hoặc memory tăng liên tục sau khi instance mới nhận traffic.

Với hệ thống có Prometheus hoặc nền tảng observability tương đương, có thể đánh giá:

- Tỷ lệ HTTP 5xx hoặc lỗi nghiệp vụ.
- Latency p95/p99 so với ngưỡng và baseline trước deploy.
- CPU, memory, thread/worker pool và connection pool.
- Queue lag, số message retry/dead-letter.
- Tỷ lệ request thành công của dependency thiết yếu.
- Số lần restart, pod chưa Ready hoặc replica thiếu.

Đặt một cửa sổ quan sát sau khi traffic chuyển sang phiên bản mới. Ví dụ, chờ vài phút và kiểm tra các chỉ số trong một khoảng đủ để có lượng request đại diện. Thời gian và ngưỡng phải dựa trên traffic, SLO và đặc tính ứng dụng; không có một con số chung cho mọi hệ thống.

Tránh chỉ kiểm tra trung bình vì p95/p99 có thể xấu đi dù trung bình vẫn ổn. Tránh kết luận từ một mẫu quá nhỏ; nếu traffic thấp, dùng synthetic request có kiểm soát để tạo tín hiệu.

## 9. Đặt health check thành điều kiện của GitLab deployment job

GitLab tạo deployment record gắn với job có khai báo `environment`. Nếu job deploy kết thúc thành công trước khi health check chạy ở một job khác, deployment record của job deploy có thể đã thể hiện trạng thái thành công dù bước verify sau đó thất bại.

Nếu yêu cầu là chỉ ghi nhận deployment hoàn tất sau khi sức khỏe ứng dụng được xác nhận, hãy chạy các lệnh health check trong cùng deployment job trước khi script kết thúc thành công. Khi health check trả mã lỗi, deployment job thất bại và pipeline không tiếp tục các bước phát hành phụ thuộc vào nó.

Ví dụ:

~~~yaml
stages:
  - deploy

deploy-staging:
  stage: deploy
  image: registry.example.com/ci/deploy-tools:1.0
  environment:
    name: staging
    url: https://staging.example.com
  resource_group: staging
  timeout: 25m
  interruptible: false
  script:
    - ./ci/deploy.sh "$CI_COMMIT_SHA"
    - kubectl rollout status deployment/order-api --namespace staging --timeout=180s
    - ./ci/wait-for-health.sh "$CI_ENVIRONMENT_URL" "$CI_COMMIT_SHA"
    - ./ci/smoke-test.sh "$CI_ENVIRONMENT_URL"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Image trong ví dụ là image công cụ nội bộ, đã có shell, `kubectl`, `curl`, `jq` và client cần thiết. Hãy pin image theo version/digest đã kiểm soát. `deploy.sh` phải triển khai artifact/image đúng commit; `wait-for-health.sh` thực hiện kiểm tra readiness và version; `smoke-test.sh` chạy hành vi tối thiểu.

`resource_group: staging` tuần tự hóa các job triển khai cùng môi trường để tránh hai pipeline thay đổi môi trường đồng thời. `interruptible: false` tránh auto-cancel redundant pipeline theo chính sách interruptible khi job deploy đã bắt đầu; nó không ngăn người dùng hủy thủ công, force cancel hoặc sự cố Runner.

`rules` trong ví dụ chỉ chạy deploy khi commit thuộc default branch. Với production, thường cần thêm protected environment, quyền triển khai phù hợp và điều kiện phát hành theo chính sách tổ chức. Không đưa credential trực tiếp vào YAML; dùng protected/masked variables hoặc external secrets với quyền tối thiểu.

## 10. Nếu tách health check thành job riêng

Có thể tách health check thành job riêng khi cần Runner hoặc network zone khác. Trong trường hợp đó:

- Job verify phải phụ thuộc vào deploy job bằng `needs` hoặc thứ tự stage.
- Pipeline/release gate chỉ được xem là hoàn tất sau khi verify job thành công.
- Job verify phải kiểm tra đúng environment URL, commit SHA và release identifier.
- Nếu deployment record cần phản ánh health gate, hãy thiết kế quy trình ghi nhận trạng thái cuối riêng hoặc giữ phần kiểm tra bắt buộc trong deployment job.

Ví dụ job riêng:

~~~yaml
stages:
  - deploy
  - verify

post-deploy-check:
  stage: verify
  image: registry.example.com/ci/health-check-tools:1.0
  needs:
    - job: deploy-staging
  script:
    - ./ci/wait-for-health.sh https://staging.example.com "$CI_COMMIT_SHA"
    - ./ci/smoke-test.sh https://staging.example.com
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Job riêng hữu ích khi kiểm tra từ mạng consumer hoặc chạy bộ test lớn hơn. Tuy nhiên, deployment job trước đó đã kết thúc và có thể đã được ghi nhận thành công. Do đó, hãy phân biệt rõ trạng thái “đã triển khai” với trạng thái “đã triển khai và xác minh khỏe mạnh”; release gate tổng thể phải chờ job verify.

## 11. Xử lý khi health check thất bại

Khi kiểm tra thất bại, job nên trả mã lỗi khác 0 và giữ lại bằng chứng không nhạy cảm:

- Endpoint và status code đã nhận.
- Thời gian phản hồi và số lần thử.
- Commit SHA kỳ vọng và version thực tế.
- Rollout status, số replica Ready và số lần restart.
- Log ứng dụng, event Kubernetes và trace liên quan.
- Metrics trước/sau deploy nếu có.

Không nên mặc định mọi health check failure đều cần rollback tự động. Một lỗi DNS hoặc Runner không truy cập được ingress có thể là lỗi đường kiểm tra; rollback ứng dụng trong tình huống đó có thể làm sự cố phức tạp hơn.

Quy trình quyết định có thể gồm:

1. Xác định endpoint có truy cập được từ đúng network zone không.
2. Kiểm tra rollout, pod readiness, restart và event.
3. Xác minh version thực tế và cấu hình.
4. Kiểm tra dependency cùng metrics để phân biệt lỗi ứng dụng với lỗi môi trường.
5. Nếu có bằng chứng phiên bản mới gây lỗi và rollback an toàn, chạy rollback theo quy trình đã định.
6. Sau rollback, kiểm tra lại readiness, version cũ và smoke test; rollback thành công về lệnh chưa có nghĩa dịch vụ đã khỏe.

Rollback cần dùng artifact/image đã phát hành trước đó với định danh bất biến. Database migration nên tương thích ngược hoặc có kế hoạch phục hồi riêng; không giả định rollback binary sẽ tự đảo ngược schema hoặc dữ liệu.

## 12. Chẩn đoán lỗi health check

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Rollout status timeout | Pod không Ready, image pull lỗi, scheduling hoặc startup chậm | Kiểm tra pod events, image, resource requests và startup probe |
| `/health/ready` trả 503 | Ứng dụng chưa sẵn sàng hoặc dependency thiết yếu chưa hoạt động | Kiểm tra readiness detail, log và dependency |
| Liveness liên tục restart container | Liveness probe quá nhạy hoặc process bị treo | Kiểm tra restart count, probe timeout, thread dump và tài nguyên |
| Health endpoint trả 200 nhưng smoke test fail | Health check chỉ xác nhận process/readiness cơ bản | Kiểm tra route, auth, dữ liệu và hành vi nghiệp vụ |
| Health endpoint xanh nhưng version sai | Traffic còn đến instance cũ, tag mutable hoặc rollout chưa hoàn tất | Kiểm tra replica, image digest và version từng instance |
| Runner không truy cập được URL | DNS, firewall, proxy, route hoặc TLS certificate | Kiểm tra từ Runner/network zone phù hợp với consumer |
| Chỉ một số request lỗi | Một replica lỗi, routing không đồng nhất hoặc dependency chập chờn | Kiểm tra từng replica, load balancer và metrics theo instance |
| Health check pass nhưng latency tăng | Kiểm tra quá nông hoặc chưa quan sát đủ lâu | Theo dõi p95/p99, saturation và dependency trong cửa sổ sau deploy |
| Rollback command thành công nhưng dịch vụ vẫn lỗi | Phiên bản cũ cũng phụ thuộc migration/config mới hoặc traffic chưa ổn định | Xác minh version sau rollback và chạy lại smoke/metrics gate |

Khi debug, không in secret, token hoặc toàn bộ environment. Giữ log đã lọc và metadata đủ để nối kết pipeline, job, deployment, commit và resource.

## 13. Thực hành

Tạo một ứng dụng lab có ba endpoint `/health/live`, `/health/ready` và `/version`. Endpoint readiness trả `UP` khi ứng dụng sẵn sàng; version trả commit SHA được nhúng lúc build. Cấu hình Kubernetes startup, liveness và readiness probe theo thời gian khởi động của ứng dụng.

Trong GitLab, tạo deployment job có `environment`, `resource_group` và `interruptible: false`. Sau lệnh deploy, chờ rollout hoàn tất, gọi health endpoint qua ingress, xác nhận version trùng `CI_COMMIT_SHA` và chạy một smoke test đọc dữ liệu thử nghiệm.

Thử các trường hợp lỗi trong môi trường lab: làm readiness trả 503, cố ý triển khai image cũ, làm endpoint version trả SHA khác, ngắt kết nối dependency và cấu hình ingress sai. Xác nhận job chỉ thành công khi rollout, readiness, version và smoke test đều đạt. Ghi lại status code, thời gian, số lần thử và nguyên nhân của mỗi lần thất bại.

Cuối cùng, thêm bước quan sát metrics trong một cửa sổ ngắn phù hợp với lab. Nếu kiểm tra thất bại do phiên bản mới, thực hiện rollback theo quy trình đã định và xác minh lại sức khỏe của phiên bản cũ. Ghi nhận rõ trạng thái deploy, trạng thái health verification và trạng thái release gate.

## Tài liệu tham khảo

- [GitLab Docs: Environments and deployments](https://docs.gitlab.com/ci/environments/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [Kubernetes Docs: Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes Docs: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Prometheus Docs: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
