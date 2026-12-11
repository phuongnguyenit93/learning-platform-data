# Readiness, health check và điều kiện bắt đầu phát yêu cầu

Một ứng dụng có thể đã khởi động tiến trình nhưng chưa sẵn sàng nhận lưu lượng kiểm thử. Nó có thể còn đang kết nối database, chạy migration, nạp cấu hình, khởi tạo cache hoặc chờ dịch vụ phụ thuộc. Nếu test runner gửi request ngay khi container chuyển sang trạng thái `running`, kết quả có thể là timeout, lỗi kết nối hoặc phản hồi tạm thời không đúng với hành vi sản phẩm.

**Readiness** là trạng thái cho biết một dịch vụ hoặc môi trường đã đáp ứng đủ điều kiện để nhận loại lưu lượng dự kiến. **Health check** là phép kiểm tra có thể thực hiện để quan sát một phần trạng thái của dịch vụ. Trong vận hành kiểm thử, runner cần dùng tín hiệu readiness cùng các điều kiện chuẩn bị dữ liệu, tài khoản và dependency để quyết định khi nào được bắt đầu phát request nghiệp vụ.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, readiness là một phần của việc chuẩn bị và vận hành test run. Một kết quả chỉ có thể được diễn giải đúng khi nhóm biết test bắt đầu trên build, endpoint và dependency đã sẵn sàng hay chưa. Nếu precondition của môi trường chưa đạt, cần ghi nhận lỗi setup hoặc trạng thái blocked thay vì xem mọi request thất bại là defect của ứng dụng.

## 1. Phân biệt running, healthy và ready

Các trạng thái thường bị dùng lẫn lộn nhưng có ý nghĩa khác nhau:

- **Running:** tiến trình hoặc container đang tồn tại. Trạng thái này chỉ cho biết tiến trình đã được khởi chạy; chưa chứng minh ứng dụng đã khởi tạo xong.
- **Healthy:** một phép kiểm tra sức khỏe đã đạt theo tiêu chí được định nghĩa. Phạm vi kiểm tra có thể chỉ là tiến trình, HTTP endpoint hoặc một tập dependency.
- **Ready:** dịch vụ đã đáp ứng điều kiện để xử lý loại request cụ thể. Điều kiện có thể bao gồm cấu hình hợp lệ, dependency sẵn sàng, migration hoàn tất và khả năng phục vụ lưu lượng.

Ví dụ, container API có thể ở trạng thái running trong khi database còn khởi động. Endpoint `/health/live` vẫn trả thành công vì tiến trình API không bị treo, nhưng `/health/ready` cần trả trạng thái chưa sẵn sàng cho đến khi kết nối database và migration hoàn tất. Khi đó, test tạo đơn hàng chưa được phép bắt đầu.

Readiness cũng có thể khác nhau theo loại lưu lượng. Một service có thể sẵn sàng nhận truy vấn đọc nhưng chưa sẵn sàng xử lý ghi vì đang ở chế độ phục hồi hoặc đồng bộ dữ liệu. Nếu test suite cần cả đọc và ghi, điều kiện gate phải phản ánh đúng khả năng mà suite yêu cầu.

## 2. Health check và readiness check phục vụ mục đích gì?

Health check cung cấp tín hiệu tự động để người vận hành và orchestration biết dịch vụ đang ở trạng thái nào. Readiness check dùng tín hiệu đó để quyết định có đưa dịch vụ vào luồng xử lý request hay cho test runner bắt đầu hay chưa.

Một thiết kế thường có các loại kiểm tra sau:

| Loại kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Process/liveness | Tiến trình còn hoạt động và có khả năng tiếp tục không? | Event loop không bị treo; endpoint liveness phản hồi. |
| Readiness | Dịch vụ đã có thể xử lý request cần thiết chưa? | Database kết nối được, migration xong, cấu hình đã nạp. |
| Dependency health | Dịch vụ phụ thuộc có hoạt động không? | Database nhận kết nối, broker phản hồi, cache có thể truy cập. |
| Environment preflight | Điều kiện của test run đã đúng chưa? | Đúng endpoint, build, account role, tenant và dữ liệu seed. |
| Smoke test | Một luồng đại diện có hoạt động từ đầu đến cuối không? | Gửi request đọc một tài nguyên thử nghiệm và xác minh phản hồi. |

Các phép kiểm tra này bổ sung cho nhau. Một endpoint health trả `200` không chứng minh toàn bộ nghiệp vụ hoạt động. Ngược lại, một smoke test thất bại chưa chắc là vấn đề readiness; có thể đó là lỗi chức năng thực sự sau khi môi trường đã sẵn sàng.

## 3. Thiết kế endpoint health và readiness

Nên tách rõ endpoint hoặc loại probe theo mục đích. Tên cụ thể tùy ứng dụng, nhưng một mẫu phổ biến là:

- `/health/live`: trả lời liệu tiến trình còn hoạt động; không nên phụ thuộc vào mọi dịch vụ bên ngoài.
- `/health/ready`: trả lời liệu instance hiện tại đã sẵn sàng nhận request thuộc phạm vi phục vụ hay chưa.
- `/health`: có thể là endpoint tổng hợp phục vụ monitoring, nhưng cần định nghĩa rõ nó đại diện cho trạng thái nào.

Ví dụ response readiness:

```json
{
  "status": "not_ready",
  "checks": {
    "database": "ready",
    "migrations": "complete",
    "message_broker": "starting",
    "application_config": "ready"
  }
}
```

Khi tất cả điều kiện cần thiết đạt, endpoint có thể trả:

```json
{
  "status": "ready",
  "checks": {
    "database": "ready",
    "migrations": "complete",
    "message_broker": "ready",
    "application_config": "ready"
  }
}
```

Trong triển khai thực tế, có thể trả HTTP `200` khi ready và `503 Service Unavailable` khi chưa ready. Body giúp công cụ nội bộ chẩn đoán thành phần đang chờ. Không đưa password, token, connection string, hostname nội bộ nhạy cảm, stack trace hoặc dữ liệu người dùng vào response health có thể truy cập công khai. Nếu cần chi tiết, chỉ cung cấp cho hệ thống monitoring đã được xác thực và phân quyền.

Endpoint readiness nên:

1. **Nhanh và có giới hạn:** không thực hiện truy vấn nặng hoặc chờ vô hạn.
2. **Có tiêu chí ổn định:** xác định rõ dependency nào bắt buộc và dependency nào không ảnh hưởng khả năng phục vụ.
3. **Phản ánh trạng thái thực:** không trả ready chỉ vì tiến trình đã mở cổng HTTP.
4. **Không tạo tác động nghiệp vụ:** health check nên là thao tác đọc hoặc kiểm tra an toàn, không tạo đơn hàng, gửi email hay thay đổi dữ liệu.
5. **Có thể quan sát:** trả trạng thái tổng quát và mã lỗi phù hợp; log nội bộ lưu nguyên nhân đã được làm sạch.

Không nên phụ thuộc vào mọi hệ thống bên ngoài trong liveness check. Nếu một dịch vụ thanh toán bên ngoài tạm thời không truy cập được, restart liên tục toàn bộ API có thể làm sự cố nghiêm trọng hơn. Hãy quyết định dependency nào làm instance không thể phục vụ request và đặt logic đó trong readiness hoặc một health check chuyên biệt.

## 4. Readiness của toàn bộ môi trường kiểm thử

Một service ready không đồng nghĩa cả test environment đã sẵn sàng. Ví dụ API và database có thể hoạt động nhưng dữ liệu seed chưa được tạo, tài khoản chưa có đúng role hoặc mock server chưa nạp scenario.

Trước khi phát request nghiệp vụ, runner nên kiểm tra các nhóm điều kiện:

| Nhóm điều kiện | Cần xác minh |
|---|---|
| Đích kết nối | Base URL đúng profile; hostname, scheme và port thuộc môi trường đã chọn. |
| Phiên bản ứng dụng | Build ID hoặc commit của endpoint khớp với build dự kiến. |
| Service readiness | API và dependency cần thiết đã báo ready. |
| Database/schema | Kết nối được; migration đúng phiên bản đã hoàn tất; schema tương thích. |
| Dữ liệu kiểm thử | Fixture hoặc seed hoàn tất; tenant và tài nguyên cần dùng tồn tại. |
| Danh tính và quyền | Tài khoản còn hiệu lực, đăng nhập được và có role cần cho scenario. |
| Dịch vụ giả lập | Mock, sandbox hoặc broker đã sẵn sàng và nạp đúng scenario. |
| Tài nguyên run | Namespace, queue, bucket, volume hoặc lock đã được cấp cho đúng run/worker. |

Nên có một bước **environment preflight** tổng hợp các điều kiện này trước khi bắt đầu suite. Preflight không cần kiểm tra toàn bộ nghiệp vụ; nó xác nhận những điều kiện tiên quyết để test có thể chạy trong đúng ngữ cảnh.

## 5. Thứ tự khởi tạo và điều kiện gate

Một quy trình khởi tạo thường gồm các bước theo thứ tự phụ thuộc:

1. Chọn môi trường, build và cấu hình của run.
2. Khởi chạy network, database, broker, cache và các dependency cần thiết.
3. Chờ dependency đạt health/readiness.
4. Khởi chạy ứng dụng và chờ endpoint readiness của ứng dụng.
5. Chạy migration hoặc xác minh schema ở đúng phiên bản.
6. Seed dữ liệu, tạo tenant/tài khoản và cấu hình mock scenario.
7. Xác minh endpoint, build ID, account role và tài nguyên của run.
8. Chạy smoke test phù hợp nếu quy trình yêu cầu.
9. Mở gate để test runner phát request nghiệp vụ.

```mermaid
flowchart TD
    A[Chọn build, môi trường và run ID] --> B[Khởi chạy dependency]
    B --> C{Dependency healthy?}
    C -->|Không| X[Thu log và báo lỗi setup]
    C -->|Có| D[Khởi chạy ứng dụng]
    D --> E{Ứng dụng ready?}
    E -->|Không| X
    E -->|Có| F[Migration, seed và chuẩn bị account]
    F --> G{Preflight môi trường đạt?}
    G -->|Không| X
    G -->|Có| H[Smoke check nếu cần]
    H --> I{Smoke đạt?}
    I -->|Không| Y[Phân loại lỗi và giữ bằng chứng]
    I -->|Có| J[Mở gate phát request kiểm thử]
```

Gate phải đóng nếu bất kỳ điều kiện bắt buộc nào chưa đạt hoặc đã hết timeout. Không để test runner tự suy đoán readiness từ việc cổng TCP mở, container đang chạy hay một request bất kỳ trả phản hồi.

## 6. Chờ readiness bằng polling có timeout

Khởi động dependency có thời gian biến động. Thay vì dùng một khoảng `sleep` cố định, runner nên polling một tín hiệu readiness với timeout tổng thể, khoảng chờ hợp lý và log chẩn đoán.

Ví dụ Python dùng `requests`:

```python
import time

import requests


def wait_until_ready(url: str, timeout_seconds: int = 90) -> None:
    deadline = time.monotonic() + timeout_seconds
    delay_seconds = 1.0
    last_observation = "no response yet"

    while time.monotonic() < deadline:
        try:
            response = requests.get(url, timeout=(2, 3))
            if response.status_code == 200:
                payload = response.json()
                if payload.get("status") == "ready":
                    return
                last_observation = "endpoint reports not ready"
            elif response.status_code == 503:
                last_observation = "service unavailable while starting"
            else:
                # 404/401/403 thường chỉ ra URL hoặc cấu hình sai,
                # không nên retry vô hạn như trạng thái khởi động.
                raise RuntimeError(
                    f"Unexpected readiness response: HTTP {response.status_code}"
                )
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_observation = type(exc).__name__

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(delay_seconds, remaining))
        delay_seconds = min(delay_seconds * 1.5, 5.0)

    raise TimeoutError(
        f"Service did not become ready within {timeout_seconds}s; "
        f"last observation: {last_observation}"
    )
```

`time.monotonic()` phù hợp để đo thời hạn vì không bị ảnh hưởng bởi việc đồng hồ hệ thống được chỉnh. Ví dụ chỉ retry lỗi kết nối, timeout và phản hồi `503` đã được quy ước là đang khởi động. Phản hồi bất ngờ như `404` hoặc `401` được báo ngay vì thường là sai endpoint hoặc cấu hình xác thực. Điều chỉnh mã trạng thái và body theo hợp đồng health endpoint của ứng dụng.

Sau khi hết timeout, runner nên thu log của service, trạng thái dependency và thông tin build/config đã làm sạch. Không tự động tăng timeout vô hạn hoặc retry toàn bộ test suite để che lỗi khởi động.

## 7. Sử dụng health check trong Docker Compose

Compose có thể chờ một service đạt trạng thái healthy trước khi khởi chạy service phụ thuộc nếu khai báo `depends_on` với `condition: service_healthy`.

Ví dụ:

```yaml
services:
  db:
    image: postgres:16.4
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: app_test
      POSTGRES_PASSWORD: local-only-test-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_test -d app_test"]
      interval: 3s
      timeout: 2s
      retries: 20
      start_period: 5s

  api:
    image: example.test/app-api:test-build
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready')"]
      interval: 5s
      timeout: 3s
      retries: 20
      start_period: 10s
```

Password ở đây là giá trị giả chỉ dùng cho database cục bộ trong ví dụ. Môi trường CI cần cơ chế cấp credential phù hợp. Health check của database xác nhận PostgreSQL nhận kết nối; health check API xác nhận endpoint readiness. Trong thực tế, image API cần có Python hoặc một công cụ health check phù hợp; chọn lệnh có sẵn trong image.

`depends_on` giúp điều phối thứ tự và trạng thái service trong Compose, nhưng runner vẫn cần chờ ứng dụng và điều kiện preflight ở mức môi trường. Nó không tự xác minh dữ liệu seed, role tài khoản hay build ID đúng như test mong đợi.

## 8. Readiness, liveness và startup probe trong Kubernetes

Kubernetes có ba loại probe thường dùng, mỗi loại điều khiển hành vi khác nhau:

| Probe | Mục đích | Khi thất bại |
|---|---|---|
| `startupProbe` | Cho ứng dụng đủ thời gian khởi động trước khi áp dụng liveness/readiness. | Container bị khởi động lại nếu vượt ngưỡng thất bại cấu hình. |
| `livenessProbe` | Phát hiện container không còn hoạt động bình thường và cần restart. | Kubelet khởi động lại container sau khi vượt ngưỡng thất bại. |
| `readinessProbe` | Xác định container có được nhận traffic từ Service hay chưa. | Pod bị đánh dấu not ready và không được đưa vào endpoints phục vụ của Service. |

Ví dụ khai báo probe:

```yaml
containers:
  - name: orders-api
    image: example.test/orders-api:test-build
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/live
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
      failureThreshold: 2
```

Đây là phần cấu hình container trong một Pod spec, cần đặt trong Deployment hoặc workload tương ứng. Các giá trị chu kỳ và ngưỡng là ví dụ; hãy chọn dựa trên thời gian khởi động và khả năng phục hồi thực tế. Startup probe giúp ứng dụng khởi động chậm không bị liveness probe restart quá sớm. Readiness probe chỉ điều khiển việc nhận traffic; nó không tự chạy test suite hoặc xác minh mọi precondition nghiệp vụ.

Trong pipeline kiểm thử trên Kubernetes, runner nên đợi Pod/Deployment rollout hoàn tất và kiểm tra endpoint qua đúng Service hoặc route dự kiến. Sau đó vẫn cần kiểm tra build ID, migration, seed và tài khoản test. Pod ready không chứng minh mọi dependency mà scenario cần đều hoạt động nếu readiness endpoint được thiết kế quá hẹp.

## 9. Kiểm tra dependency mà không tạo chuỗi lỗi giả

Ứng dụng thường có nhiều dependency: database, cache, message broker, identity provider, payment sandbox hoặc dịch vụ file. Cần phân loại dependency theo mức độ bắt buộc cho request đang kiểm thử.

- **Bắt buộc để phục vụ request:** nếu dependency này không sẵn sàng thì request sẽ không thể hoàn thành đúng; readiness cần phản ánh trạng thái đó.
- **Chỉ dùng cho một tính năng:** có thể cho phép service phục vụ các request khác, nhưng test của tính năng đó cần gate riêng.
- **Không quan trọng với luồng hiện tại:** không nên làm toàn bộ ứng dụng not ready chỉ vì dependency này gián đoạn.
- **Dịch vụ bên ngoài không kiểm soát:** nên dùng sandbox hoặc mock có health/readiness riêng để tránh phụ thuộc mạng Internet không ổn định.

Ví dụ, dịch vụ quản lý đơn hàng có thể cần database cho mọi request, nhưng chỉ cần broker để phát sự kiện bất đồng bộ. Nếu broker chưa ready, nhóm có thể chọn chặn toàn bộ readiness hoặc chỉ chặn luồng tạo đơn có yêu cầu phát event đồng bộ, tùy hợp đồng hệ thống. Quyết định này phải rõ ràng và được kiểm tra trong test.

Tránh để một health endpoint gọi sâu vào mọi dependency theo cách gây tải lớn hoặc tạo vòng phụ thuộc. Health check phải đủ nhẹ để được gọi thường xuyên và không làm hệ thống mất ổn định khi đang có sự cố.

## 10. Điều kiện trước khi phát request kiểm thử

Trước khi client gửi request nghiệp vụ, runner cần xác nhận tối thiểu:

1. **Endpoint chính xác:** URL đã được chọn từ profile được phép; scheme, hostname và port đúng môi trường.
2. **Build đúng:** response metadata hoặc endpoint phiên bản xác nhận commit/build mong đợi đang được triển khai.
3. **Service ready:** readiness endpoint trả trạng thái đạt trong giới hạn timeout.
4. **Dependency cần thiết ready:** database, broker, cache, mock hoặc sandbox liên quan tới scenario đã sẵn sàng.
5. **Schema và migration đúng:** không còn migration bắt buộc đang chạy hoặc trạng thái schema không tương thích.
6. **Dữ liệu sẵn sàng:** fixture đã seed, tenant và tài nguyên thử nghiệm tồn tại, namespace thuộc đúng run.
7. **Tài khoản đúng:** danh tính còn hiệu lực và role/permission phù hợp với scenario.
8. **Giới hạn thực thi hợp lệ:** timeout, concurrency, rate limit và quota không vượt giới hạn môi trường.

Với các test tạo hoặc sửa dữ liệu, nên kiểm tra namespace và quyền sở hữu dữ liệu trước khi gửi request. Nếu endpoint hoặc account không đúng, dừng preflight; không thử gửi một request ghi để “xem có hoạt động không”.

## 11. Smoke test sau readiness

Smoke test là phép kiểm tra nhanh một số luồng cốt lõi để xác minh môi trường không chỉ sẵn sàng về mặt kỹ thuật mà còn có thể thực hiện một hành vi đại diện. Smoke test thường chạy sau khi readiness và preflight đạt, trước regression suite lớn.

Ví dụ smoke test an toàn có thể:

- Gọi endpoint đọc phiên bản hoặc trạng thái ứng dụng.
- Đăng nhập bằng tài khoản test có quyền giới hạn.
- Đọc một tài nguyên seed dành riêng cho run.
- Gọi một thao tác ghi vào namespace test rồi xóa hoặc hoàn nguyên tài nguyên đó.

Smoke test phải có dữ liệu và cleanup xác định. Không dùng thao tác có thể gửi email, tạo giao dịch thật hoặc tác động tới dữ liệu dùng chung nếu chưa được phê duyệt. Nếu smoke test thất bại sau khi readiness đã đạt, cần phân tích xem đó là lỗi chức năng, cấu hình dữ liệu, quyền tài khoản hay phụ thuộc cụ thể.

Không thay thế toàn bộ readiness bằng smoke test. Nếu API chưa thể khởi động hoặc database chưa nhận kết nối, smoke test chỉ tạo thêm lỗi thứ cấp và làm báo cáo khó đọc.

## 12. Phân loại lỗi readiness và kết quả kiểm thử

Khi request thất bại, cần xác định test đã được phép bắt đầu hay chưa. Phân loại đúng giúp không tạo defect sai và không bỏ qua lỗi sản phẩm thực sự.

| Quan sát | Phân loại ban đầu | Hành động |
|---|---|---|
| DNS không phân giải hoặc connection refused trước readiness | Setup/environment failure | Kiểm tra endpoint, network, container và service startup. |
| Readiness trả `503` trong thời gian khởi động | Chưa ready | Tiếp tục polling trong timeout đã định; thu log nếu quá hạn. |
| Readiness trả `404` hoặc `401` ngoài dự kiến | Sai endpoint hoặc auth/config | Dừng sớm và kiểm tra route, ingress, auth policy. |
| Readiness không đạt vì database chưa kết nối | Dependency unavailable | Kiểm tra database, credential, network và migration. |
| Readiness đạt nhưng smoke test sai expected result | Có thể là lỗi chức năng hoặc dữ liệu | Lưu request/response, build, seed và phân tích nguyên nhân. |
| Test assertion thất bại sau khi mọi precondition đạt | Test failure cần phân tích | Xác minh actual/expected và phân loại defect, dữ liệu hoặc automation. |
| Readiness timeout do ứng dụng khởi động quá lâu | Startup/performance hoặc môi trường | So sánh startup time, resource và log; không tăng timeout vô hạn. |

Nếu một test run không vượt qua preflight, báo cáo nên đánh dấu setup failure hoặc blocked theo quy ước. Không tính các case chưa được thực thi là passed hoặc failed. Nếu chỉ một dependency chuyên biệt không sẵn sàng, chỉ đánh dấu blocked cho phạm vi phụ thuộc vào nó khi có thể chứng minh các test khác vẫn độc lập.

## 13. Ghi nhận bằng chứng readiness

Readiness là điều kiện đầu vào của kết quả kiểm thử nên cần được lưu như metadata của run. Một bản ghi hữu ích có thể gồm:

```yaml
run_id: "ci-8421-job-3"
environment: "staging"
application_build: "build-2026.12.11.109"
commit: "a13b7c2"
readiness:
  endpoint: "/health/ready"
  first_checked_at: "2026-12-11T09:00:00+07:00"
  ready_at: "2026-12-11T09:00:18+07:00"
  attempts: 5
  status: "ready"
preflight:
  database_migration: "complete"
  seed_data: "complete"
  account_profile: "order_operator"
  smoke_test: "passed"
```

Đây là ví dụ minh họa. Không ghi credential, token, cookie hoặc connection string vào metadata. Nếu endpoint health trả chi tiết dependency nội bộ, lưu phiên bản đã làm sạch và giới hạn quyền truy cập artifact. Với lỗi setup, giữ lại số lần polling, mã HTTP, thời gian phản hồi, log khởi động và trạng thái dependency để chẩn đoán.

Nên ghi nhận thời điểm bắt đầu polling, thời điểm ready và tổng thời gian chờ. Các số liệu này giúp phát hiện startup chậm dần, dependency không ổn định hoặc môi trường CI thiếu tài nguyên.

## 14. Ví dụ xuyên suốt: chạy test tạo đơn hàng

Giả sử pipeline kiểm tra API tạo đơn hàng. Ứng dụng phụ thuộc PostgreSQL, Redis và một payment sandbox. Test cần tài khoản `order_operator` cùng một tenant riêng.

1. **Tạo run:** pipeline xác định commit, image digest, environment và run ID.
2. **Khởi chạy dependency:** PostgreSQL và Redis được tạo trong namespace của run; payment sandbox mock được khởi chạy với scenario đã định.
3. **Chờ dependency:** runner polling health của database, Redis và mock cho tới khi chúng sẵn sàng hoặc hết timeout.
4. **Khởi chạy ứng dụng:** API bắt đầu; startup hoàn tất và `/health/ready` báo ready khi database kết nối, migration xong và cấu hình được nạp.
5. **Preflight:** runner xác minh build ID, hostname, tenant, account role và dữ liệu sản phẩm seed.
6. **Smoke test:** gọi endpoint đọc trạng thái và xác minh tài khoản operator có thể truy cập tài nguyên test cần thiết.
7. **Mở gate:** runner bắt đầu phát request tạo đơn hàng; response và assertion được ghi vào test result.
8. **Thu bằng chứng:** lưu readiness timing, preflight status, request/response đã che dữ liệu nhạy cảm, log và run metadata.
9. **Cleanup:** xóa đơn hàng và tài nguyên do run tạo; thu log trước khi hủy môi trường.

Nếu Redis chưa ready sau timeout, runner không phát request tạo đơn và báo lỗi setup dependency. Nếu readiness đạt nhưng API trả lỗi khi tạo đơn với dữ liệu hợp lệ, đó là một kết quả cần phân tích như lỗi chức năng hoặc lỗi dữ liệu. Sự phân biệt này giúp nhóm tránh gán sai nguyên nhân và giữ báo cáo phản ánh đúng phần kiểm thử đã thực sự diễn ra.

## 15. Những sai lầm thường gặp

- **Coi container `running` là ready:** tiến trình có thể chưa nạp xong cấu hình hoặc dependency.
- **Dùng một endpoint cho cả liveness và readiness mà không định nghĩa rõ:** orchestration có thể restart ứng dụng vì một dependency tạm thời, hoặc nhận traffic khi ứng dụng chưa thể phục vụ.
- **Đưa mọi dependency vào liveness:** một dịch vụ ngoài bị gián đoạn có thể gây restart dây chuyền.
- **Chỉ kiểm tra cổng TCP:** cổng mở không chứng minh ứng dụng đã hoàn tất migration hay có thể xử lý request.
- **Dùng `sleep` cố định:** thời gian khởi động biến động làm test chập chờn hoặc pipeline chậm không cần thiết.
- **Polling vô hạn:** runner có thể treo và giữ tài nguyên khi dependency không bao giờ sẵn sàng.
- **Retry mọi mã lỗi như nhau:** lỗi cấu hình `404` hoặc `401` thường cần dừng sớm, không nên chờ như trạng thái `503` khi khởi động.
- **Không kiểm tra build và endpoint:** test có thể chạy nhầm phiên bản hoặc môi trường dù health check trả thành công.
- **Bỏ qua migration và seed:** service ready về kỹ thuật nhưng dữ liệu cần cho test chưa tồn tại.
- **Dùng smoke test thay readiness:** tạo lỗi thứ cấp khi hệ thống chưa sẵn sàng.
- **Gộp setup failure thành test failure:** làm sai tỷ lệ pass/fail và dẫn đến defect không đúng.
- **Không lưu thời gian readiness:** nhóm không thể theo dõi startup chậm hoặc biến động giữa các run.

## 16. Checklist trước khi phát request

**Endpoint và phiên bản**

- [ ] Môi trường và base URL đúng profile được duyệt.
- [ ] Hostname, scheme, port và TLS hợp lệ.
- [ ] Build ID hoặc commit khớp phiên bản cần kiểm thử.

**Dịch vụ và dependency**

- [ ] Container/process đã chạy và health check đạt.
- [ ] Readiness endpoint báo ready trong timeout hữu hạn.
- [ ] Database, broker, cache, mock hoặc sandbox cần thiết đã sẵn sàng.
- [ ] Migration/schema đã ở phiên bản đúng.

**Dữ liệu và danh tính**

- [ ] Seed/fixture hoàn tất và dữ liệu thuộc namespace của run.
- [ ] Tài khoản test còn hiệu lực và có role đúng.
- [ ] Tenant, queue, bucket và tài nguyên phụ thuộc đã được cấp.
- [ ] Cleanup được xác định cho dữ liệu do test tạo.

**Gate và bằng chứng**

- [ ] Smoke test đạt nếu quy trình yêu cầu.
- [ ] Runner chỉ mở gate sau khi mọi precondition bắt buộc đạt.
- [ ] Readiness attempts, thời gian chờ, build và config revision được ghi lại.
- [ ] Log và report không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Khi timeout, run được phân loại setup failure/blocked và giữ bằng chứng chẩn đoán.

Readiness và health check tạo ra một cổng kiểm soát rõ ràng giữa khởi tạo môi trường và thực thi kiểm thử. Khi runner xác minh endpoint, build, dependency, migration, dữ liệu và tài khoản trước khi phát request, kết quả thất bại sẽ có ngữ cảnh đáng tin cậy hơn. Kết hợp polling có timeout, phân biệt liveness với readiness, smoke test đúng vị trí và lưu bằng chứng của preflight giúp các đợt kiểm thử ổn định, tái lập và truy vết được trong CI/CD.
