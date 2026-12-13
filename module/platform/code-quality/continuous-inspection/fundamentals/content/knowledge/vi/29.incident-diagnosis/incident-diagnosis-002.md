# Scanner thành công nhưng máy chủ chưa tính xong cổng

Trong quy trình Continuous Inspection, scanner thường chạy trong CI để phân tích source code và gửi report lên nền tảng chất lượng như SonarQube. Sau khi gửi report, scanner có thể kết thúc thành công trong khi máy chủ vẫn đang xếp hàng hoặc xử lý analysis. Quality Gate chỉ có kết quả cuối sau khi phần xử lý phía máy chủ hoàn tất.

Vì vậy, thông báo scanner thành công không nhất thiết có nghĩa Quality Gate đã đạt. Nếu pipeline kết thúc ngay sau bước upload, PR có thể chưa nhận được trạng thái gate; một job khác có thể đọc nhầm kết quả của lần phân tích trước; hoặc CI có thể báo xanh dù analysis cuối cùng thất bại.

Bài học này giải thích vòng đời bất đồng bộ của một analysis, cách theo dõi task phía máy chủ, cách chờ Quality Gate đúng cách và cách chẩn đoán khi scanner báo thành công nhưng server chưa tính xong cổng.

## 1. Phân biệt scanner upload thành công và Quality Gate hoàn tất

Một lần phân tích thường có ít nhất ba giai đoạn:

1. **Phân tích và gửi report:** scanner đọc source, thu thập dữ liệu cần thiết, đóng gói report và gửi lên server.
2. **Server processing:** server tiếp nhận report, tạo tác vụ xử lý, đưa vào hàng đợi và tính các issues/measures.
3. **Quality Gate evaluation:** sau khi analysis được xử lý, nền tảng đánh giá các điều kiện gate và công bố trạng thái cuối.

Scanner có thể báo thành công sau khi report được server tiếp nhận. Phần xử lý tiếp theo thường diễn ra bất đồng bộ để scanner không phải giữ kết nối trong toàn bộ thời gian server tính toán.

### Ba kết quả khác nhau

| Kết quả | Ý nghĩa | Có thể kết luận Quality Gate chưa? |
|---|---|---|
| Scanner command thành công | Scanner đã hoàn tất bước cục bộ và gửi report theo giao thức | Chưa |
| Server nhận report/task | Server đã tạo hoặc nhận tác vụ phân tích | Chưa |
| Analysis xử lý xong và Quality Gate có trạng thái cuối | Server đã hoàn thành analysis và đánh giá điều kiện gate | Có |

Thông báo như `ANALYSIS SUCCESSFUL` cần được hiểu theo ngữ cảnh log của scanner và phiên bản đang dùng. Hãy kiểm tra thông tin task/report được tạo ra và trạng thái server trước khi kết luận pipeline đạt yêu cầu chất lượng.

## 2. Vòng đời bất đồng bộ của analysis

Trong SonarQube, scanner gửi analysis report lên server. Server tạo Compute Engine task để xử lý report. Compute Engine (CE) có thể đưa task vào queue, sau đó worker xử lý và cập nhật kết quả cho project. Khi task hoàn tất thành công, nền tảng có thể trả về analysis ID và trạng thái Quality Gate tương ứng.

```mermaid
sequenceDiagram
    participant CI as CI Pipeline
    participant Scanner as Scanner
    participant Server as SonarQube Server
    participant CE as Compute Engine
    participant Gate as Quality Gate
    CI->>Scanner: Chạy phân tích trên commit
    Scanner->>Scanner: Đọc source và tạo report
    Scanner->>Server: Upload analysis report
    Server-->>Scanner: Tiếp nhận report/task
    Scanner-->>CI: Scanner command hoàn tất
    Server->>CE: Đưa task vào queue
    CE->>CE: Chờ worker và xử lý analysis
    CE->>Gate: Cập nhật issues/measures
    Gate->>Gate: Đánh giá điều kiện
    Gate-->>CI: Trạng thái cuối qua wait/API/webhook
```

Sơ đồ cho thấy CI có thể nhận được kết quả của scanner trước khi CE hoàn tất. Đây là hành vi bình thường của kiến trúc bất đồng bộ, không tự động là lỗi scanner.

### Các trạng thái task thường gặp

Khi theo dõi Compute Engine task qua API hoặc giao diện quản trị, có thể gặp các trạng thái như:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `PENDING` | Task đã được tạo nhưng đang chờ xử lý | Tiếp tục chờ; kiểm tra queue nếu kéo dài bất thường |
| `IN_PROGRESS` | Worker đang xử lý task | Theo dõi thời gian xử lý và log nếu vượt baseline |
| `SUCCESS` | Analysis đã được xử lý thành công | Lấy analysis ID và đọc Quality Gate của chính analysis đó |
| `FAILED` | Server không xử lý được task | Đọc lỗi task và log Compute Engine, sau đó khắc phục nguyên nhân |
| `CANCELED` | Task đã bị hủy | Xác minh ai/cơ chế nào hủy và có cần chạy lại không |

Tên và tập trạng thái cụ thể cần xác minh theo API/phiên bản nền tảng. Không nên tự quy đổi `PENDING` hoặc `IN_PROGRESS` thành `SUCCESS` chỉ vì scanner đã trả mã thoát 0.

## 3. Dữ liệu liên kết giữa scanner và server

Sau khi upload, scanner thường tạo file metadata để CI hoặc bước tiếp theo có thể theo dõi task. Với SonarScanner, file phổ biến là `report-task.txt`, thường nằm trong thư mục làm việc scanner, ví dụ `.scannerwork/report-task.txt`.

File này có thể chứa các trường như:

- `projectKey`: project được phân tích.
- `serverUrl`: địa chỉ SonarQube server đã nhận report.
- `ceTaskId`: định danh Compute Engine task.
- `ceTaskUrl`: URL tra cứu task.
- `dashboardUrl`: liên kết tới project dashboard.

Các trường có thể thay đổi theo scanner và phiên bản. Hãy đọc file thực tế được tạo trong job thay vì tự dựng task ID hoặc URL từ tên project.

Ví dụ minh họa nội dung metadata:

```properties
projectKey=order-service
serverUrl=https://sonarqube.example.org
ceTaskId=AYxExampleTaskId
ceTaskUrl=https://sonarqube.example.org/api/ce/task?id=AYxExampleTaskId
dashboardUrl=https://sonarqube.example.org/dashboard?id=order-service
```

Các giá trị trên chỉ là ví dụ giả định. Không commit file metadata chứa thông tin nội bộ nếu chính sách repository không cho phép. Trong CI, hãy giữ file này làm artifact tạm hoặc đọc trực tiếp trong cùng job để chuyển task ID sang bước chờ gate.

### Vì sao phải dùng đúng task ID?

Một project có thể nhận nhiều analysis gần nhau từ các branch, PR hoặc pipeline khác nhau. Nếu CI chỉ truy vấn trạng thái project mới nhất, job cũ có thể đọc nhầm kết quả của job mới hoặc ngược lại.

Hãy liên kết bằng:

- Pipeline/run ID.
- Commit SHA được phân tích.
- Project key.
- PR/branch metadata nếu có.
- `ceTaskId` của đúng lần upload.
- `analysisId` trả về khi task hoàn tất.

Không dùng trạng thái dashboard chung hoặc “latest analysis” làm bằng chứng duy nhất cho một pipeline cụ thể.

## 4. Theo dõi task qua API

Trong SonarQube, API Compute Engine task có thể được dùng để kiểm tra trạng thái của task theo ID. Một luồng khái quát là:

1. Đọc `ceTaskId` từ `report-task.txt`.
2. Gọi API task với ID đó.
3. Nếu task đang `PENDING` hoặc `IN_PROGRESS`, tiếp tục chờ theo chu kỳ hợp lý.
4. Nếu task `FAILED` hoặc `CANCELED`, dừng và xử lý lỗi.
5. Nếu task `SUCCESS`, lấy `analysisId`.
6. Dùng `analysisId` truy vấn trạng thái Quality Gate của chính analysis đó.

Ví dụ endpoint thường gặp:

```text
GET /api/ce/task?id=<ceTaskId>
GET /api/qualitygates/project_status?analysisId=<analysisId>
```

API có thể thay đổi theo phiên bản và cấu hình bảo mật. Cần tham khảo Web API documentation được cung cấp bởi chính server đang chạy, đặc biệt khi nâng cấp SonarQube.

### Ví dụ phản hồi task

Phản hồi minh họa đã được rút gọn:

```json
{
  "task": {
    "id": "AYxExampleTaskId",
    "type": "REPORT",
    "componentKey": "order-service",
    "status": "SUCCESS",
    "analysisId": "AYxExampleAnalysisId",
    "submittedAt": "2026-12-13T10:15:00+0000",
    "executedAt": "2026-12-13T10:15:42+0000"
  }
}
```

Khi task có `SUCCESS`, điều đó xác nhận server đã xử lý analysis. Nó vẫn chưa tự chứng minh Quality Gate là `OK`; cần truy vấn trạng thái gate bằng `analysisId` tương ứng.

### Ví dụ phản hồi Quality Gate

```json
{
  "projectStatus": {
    "status": "ERROR",
    "conditions": [
      {
        "metricKey": "new_coverage",
        "status": "ERROR",
        "actualValue": "62.0",
        "errorThreshold": "80.0"
      }
    ]
  }
}
```

Ví dụ này cho thấy analysis có thể xử lý thành công nhưng Quality Gate vẫn không đạt do một điều kiện. Đây là kết quả chất lượng hợp lệ, khác với lỗi xử lý task.

## 5. Chờ Quality Gate ngay trong scanner

Với SonarScanner và các phiên bản hỗ trợ, có thể cấu hình scanner chờ Quality Gate sau khi gửi report. Hai thuộc tính thường được dùng là:

- `sonar.qualitygate.wait=true`: yêu cầu scanner chờ kết quả Quality Gate.
- `sonar.qualitygate.timeout`: giới hạn thời gian chờ, tính bằng giây, theo hỗ trợ của phiên bản.

Ví dụ với Maven:

```bash
./mvnw -B verify sonar:sonar \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=600
```

Ví dụ với scanner CLI:

```bash
sonar-scanner \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=600
```

Các lệnh trên cần được điều chỉnh theo scanner, build tool và phiên bản đang dùng. Kiểm tra tài liệu chính thức của phiên bản trước khi đưa vào pipeline. Khi bật chế độ chờ, thời gian CI sẽ bao gồm cả thời gian server xử lý; đây là chủ đích nếu required check phải phản ánh gate cuối.

### Ưu và nhược điểm của wait mode

**Ưu điểm:**

- Cấu hình đơn giản hơn so với tự viết vòng polling.
- Scanner có thể trả trạng thái thất bại nếu Quality Gate không đạt, theo hành vi phiên bản.
- CI job giữ được quan hệ trực tiếp giữa lần upload và kết quả gate.

**Điểm cần lưu ý:**

- Job runner phải chờ trong thời gian server xử lý.
- Timeout của scanner và timeout tổng thể CI phải tương thích.
- Nếu server queue tăng, thời gian pipeline có thể tăng đáng kể.
- Không phải mọi cách tích hợp scanner/build plugin đều có hành vi giống nhau.

Wait mode phù hợp khi pipeline cần một required check đồng bộ. Nếu muốn tách upload và chờ gate thành hai job hoặc nhận kết quả qua webhook, cần chuyển đúng task ID/analysis ID giữa các bước.

## 6. Chờ bằng polling trong CI

Nếu scanner không có wait mode phù hợp hoặc pipeline muốn tách bước upload và bước đánh giá, CI có thể polling API task.

Một vòng polling đúng cần:

- Dùng đúng `ceTaskId` của report vừa gửi.
- Có khoảng nghỉ giữa các lần gọi.
- Có deadline/timeout tổng.
- Xử lý riêng trạng thái pending, in-progress, success, failed và canceled.
- Chỉ truy vấn Quality Gate sau khi task success và có `analysisId`.
- Không coi timeout hoặc API error là gate pass.
- Không in token hoặc dữ liệu xác thực ra log.

### Pseudocode

```text
taskId = read ceTaskId from report-task.txt
deadline = now + configuredTimeout

while now < deadline:
    task = GET ComputeEngineTask(taskId)

    if task.status is PENDING or IN_PROGRESS:
        sleep(pollInterval)
        continue

    if task.status is FAILED or CANCELED:
        fail with task error

    if task.status is SUCCESS:
        analysisId = task.analysisId
        gate = GET QualityGate(analysisId)
        return gate status

fail as TIMEOUT; do not report gate passed
```

### Ví dụ shell minh họa

Ví dụ sau chỉ minh họa luồng; cần cài `curl` và `jq`, xác minh API endpoint/auth theo phiên bản server và thêm xử lý retry phù hợp với CI đang dùng.

```bash
set -euo pipefail

TASK_FILE=".scannerwork/report-task.txt"
TASK_ID="$(sed -n 's/^ceTaskId=//p' "$TASK_FILE")"
SERVER_URL="${SONAR_HOST_URL%/}"

if [ -z "$TASK_ID" ]; then
  echo "Missing ceTaskId in $TASK_FILE" >&2
  exit 1
fi

deadline=$((SECONDS + 600))
while [ "$SECONDS" -lt "$deadline" ]; do
  response="$(curl --fail --silent --show-error \
    --header "Authorization: Bearer ${SONAR_TOKEN}" \
    "${SERVER_URL}/api/ce/task?id=${TASK_ID}")"

  status="$(printf '%s' "$response" | jq -r '.task.status')"
  case "$status" in
    PENDING|IN_PROGRESS)
      sleep 5
      ;;
    FAILED|CANCELED)
      printf '%s\n' "$response" | jq '.task.errorMessage // .task'
      exit 1
      ;;
    SUCCESS)
      analysis_id="$(printf '%s' "$response" | jq -r '.task.analysisId')"
      gate="$(curl --fail --silent --show-error \
        --header "Authorization: Bearer ${SONAR_TOKEN}" \
        "${SERVER_URL}/api/qualitygates/project_status?analysisId=${analysis_id}")"
      gate_status="$(printf '%s' "$gate" | jq -r '.projectStatus.status')"
      printf 'Quality Gate: %s\n' "$gate_status"
      [ "$gate_status" = "OK" ]
      exit $?
      ;;
    *)
      echo "Unexpected task status: $status" >&2
      exit 1
      ;;
  esac
done

echo "Timed out waiting for Compute Engine task $TASK_ID" >&2
exit 1
```

Đây là mã mẫu cần được kiểm tra với môi trường thực tế. Một số phiên bản hoặc cấu hình server có thể yêu cầu cách xác thực khác; token cần được cấp qua secret store và có quyền tối thiểu để đọc task/gate. Trong script production, nên kiểm tra response schema, trường rỗng, HTTP 429/5xx, retry có backoff, URL encoding và trạng thái gate khác `OK` theo chính sách dự án.

## 7. Nhận kết quả bằng webhook

Thay vì polling, CI hoặc một dịch vụ trung gian có thể nhận webhook khi analysis hoàn tất. SonarQube hỗ trợ cấu hình webhook ở cấp phù hợp theo phiên bản; payload có thể chứa thông tin project, task, revision và Quality Gate.

Luồng khái quát:

1. CI tạo pipeline/run record và lưu commit SHA, PR ID.
2. Scanner upload report và ghi `ceTaskId`.
3. Dịch vụ callback liên kết task ID với pipeline đang chờ.
4. Server gửi webhook khi analysis hoàn tất.
5. Callback xác minh nguồn gửi, tra cứu hoặc xác nhận task/analysis tương ứng.
6. Callback cập nhật trạng thái check của đúng commit/PR.

### Ưu điểm

- Không cần gọi API liên tục khi task còn đang chờ.
- Phản hồi có thể đến gần thời điểm server hoàn tất.
- Giảm polling traffic khi có nhiều pipeline.

### Rủi ro cần xử lý

- Webhook có thể đến trễ, bị retry hoặc gửi nhiều lần.
- Callback service có thể tạm thời không sẵn sàng.
- Payload có thể bị giả mạo nếu không xác minh nguồn.
- Một project có nhiều analysis đồng thời nên callback phải ánh xạ đúng task/commit.
- Sự kiện có thể đến không theo thứ tự nếu pipeline có nhiều report.

Hãy dùng HTTPS, xác minh webhook secret/signature nếu phiên bản hỗ trợ, giới hạn quyền endpoint và ghi nhận event ID/task ID để xử lý idempotent. Nếu callback không nhận được sự kiện, cần có cách tra cứu lại task qua API hoặc xử lý timeout rõ ràng.

## 8. Phân biệt queue delay và processing delay

Không phải mọi task chậm đều do server thiếu tài nguyên xử lý. Cần phân biệt task đang chờ trong queue hay đã được worker thực thi.

| Dấu hiệu | Khả năng nguyên nhân | Hướng kiểm tra |
|---|---|---|
| Task ở `PENDING` lâu | Queue đông, ít worker, nhiều analysis cùng lúc | Xem queue depth, lịch pipeline và năng lực CE |
| Task ở `IN_PROGRESS` lâu | Analysis lớn, plugin/rule tốn thời gian, tài nguyên hạn chế | Xem CE task log, CPU, memory, database và kích thước project |
| Task `FAILED` nhanh | Report lỗi, dữ liệu không hợp lệ, lỗi plugin hoặc server | Xem error message và CE log |
| Task `SUCCESS` nhưng gate query chậm | API, database hoặc network chậm; truy vấn sai analysis ID | Kiểm tra response, server health và analysis ID |
| CI vẫn pending sau khi task hoàn tất | Polling interval, webhook hoặc callback lỗi | Kiểm tra CI log, webhook delivery và deadline |

### Queue time

Queue time là thời gian từ khi task được gửi tới khi worker bắt đầu xử lý. Nếu nhiều pipeline gửi report cùng lúc, queue có thể tăng dù từng analysis nhỏ.

Các biện pháp điều tra:

- Kiểm tra thời điểm nhiều job chạy đồng thời.
- Xem số task đang pending.
- Tìm pipeline retry hoặc upload trùng.
- Xem giới hạn concurrency/worker theo kiến trúc triển khai.
- Kiểm tra tài nguyên server và database trước khi tăng worker.

### Processing time

Processing time là thời gian worker xử lý task. Nó có thể tăng do project lớn, nhiều file, plugin, rule, phân tích nhiều ngôn ngữ hoặc server thiếu tài nguyên.

Hãy so sánh task tương tự theo project, revision size, analyzer version và plugin. Không nên tăng worker theo cảm tính vì có thể làm CPU, memory hoặc database contention nặng hơn.

## 9. Chẩn đoán khi scanner thành công nhưng không có gate result

Đi theo thứ tự từ dữ liệu của lần upload tới server task và kết quả gate.

### Bước 1: Xác nhận scanner đã tạo metadata

- Tìm `report-task.txt` trong workspace scanner.
- Xác nhận file không rỗng.
- Đọc `serverUrl`, `projectKey`, `ceTaskId` và `ceTaskUrl`.
- Xác minh file thuộc đúng job/revision.

Nếu file không tồn tại, kiểm tra scanner version, working directory, cấu hình report path và việc job có xóa workspace trước bước đọc metadata không.

### Bước 2: Xác nhận đúng server

- `serverUrl` trong metadata có khớp server CI đang truy vấn không?
- Pipeline có dùng môi trường staging và production lẫn nhau không?
- Reverse proxy hoặc context path có làm sai URL không?
- Scanner có gửi report tới instance khác với instance mà webhook/API đang gọi không?

Một task ID chỉ có ý nghĩa trong server đã tạo nó. Không truy vấn task ID trên instance khác rồi kết luận task không tồn tại.

### Bước 3: Kiểm tra Compute Engine task

- Dùng `ceTaskId` đúng để truy vấn task.
- Nếu `PENDING`, xem queue và tiếp tục chờ.
- Nếu `IN_PROGRESS`, xem thời gian xử lý và log nếu kéo dài.
- Nếu `FAILED`, đọc thông báo lỗi task và server log.
- Nếu `SUCCESS`, lấy `analysisId` từ response.

### Bước 4: Truy vấn Quality Gate bằng analysis ID

Không truy vấn project status chung khi cần kết quả của một run cụ thể. Dùng analysis ID từ task vừa hoàn tất để tránh đọc nhầm analysis khác.

### Bước 5: Xác minh CI đang chờ đúng cách

- Job có bật wait mode không?
- Nếu dùng polling, vòng lặp có xử lý đúng trạng thái không?
- Nếu dùng webhook, callback có nhận được event không?
- Timeout của job có ngắn hơn timeout xử lý server không?
- Có script nào kết thúc job ngay sau upload không?
- Có bước nào nuốt lỗi hoặc ép trạng thái thành pass không?

## 10. Các lỗi cấu hình và tích hợp thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Scanner exit 0 nhưng không có Quality Gate | Chưa bật wait mode hoặc chưa có bước chờ task | Theo dõi `ceTaskId`, bật wait mode hoặc polling/webhook |
| Không tìm thấy `report-task.txt` | Scanner chạy ở workspace khác, file bị dọn hoặc scanner chưa upload | Kiểm tra scanner working directory và artifact handoff |
| `ceTaskId` rỗng | Report metadata không được tạo hoặc parser sai | Đọc file nguyên bản, xác minh phiên bản và định dạng |
| API trả 401/403 | Token sai, hết hạn hoặc thiếu quyền | Cấp token phù hợp và kiểm tra auth theo phiên bản |
| API trả 404 task | Sai server, task ID hoặc task không còn được lưu | So sánh `serverUrl`, ID và retention/task history |
| Task pending lâu | Compute Engine queue bị dồn | Kiểm tra queue, concurrency và tải server |
| Task failed | Server không xử lý được report | Đọc error message và CE log, khắc phục rồi phân tích lại |
| Task success nhưng gate ERROR | Điều kiện Quality Gate không đạt | Đọc condition và actual value; đây không phải lỗi upload |
| Pipeline timeout | Timeout CI thấp hơn thời gian queue/compute | Đặt deadline dựa trên dữ liệu và cảnh báo timeout riêng |
| Pipeline đọc nhầm gate | Truy vấn project status mới nhất thay vì analysis ID của run | Liên kết task ID → analysis ID → gate result |
| Webhook không cập nhật PR | Endpoint, secret, TLS hoặc mapping task/commit sai | Kiểm tra delivery log, callback log và idempotency |

## 11. Xử lý task FAILED

Nếu Compute Engine task ở trạng thái `FAILED`, scanner upload thành công không còn là bằng chứng đủ để chấp nhận analysis. Cần đọc error message và log phía server.

Các nhóm nguyên nhân có thể gồm:

- Report không tương thích với phiên bản server/analyzer.
- Plugin hoặc analyzer gặp exception.
- Server thiếu memory hoặc gặp lỗi xử lý.
- Database hoặc Elasticsearch không sẵn sàng theo kiến trúc triển khai.
- Project/component metadata không hợp lệ.
- Dữ liệu report bị hỏng hoặc không đầy đủ.
- Lỗi quyền, license hoặc cấu hình tính năng tùy phiên bản.

Quy trình:

1. Lưu task ID, project key, commit SHA và thời điểm.
2. Đọc error message của task.
3. Đối chiếu log Compute Engine và log server cùng khoảng thời gian.
4. Xác định lỗi thuộc report, plugin, tài nguyên hay dịch vụ phụ trợ.
5. Sửa nguyên nhân trước khi chạy lại.
6. Chạy lại analysis trên đúng revision và xác minh task mới.
7. Ghi rõ task cũ failed và task mới là bằng chứng cuối.

Không nên retry vô hạn khi nguyên nhân là lỗi cấu hình hoặc dữ liệu đầu vào. Retry chỉ hữu ích khi lỗi có tính tạm thời và đã có giới hạn/backoff.

## 12. Thiết kế timeout và retry hợp lý

Timeout cần dựa trên thời gian xử lý thực tế và mức độ quan trọng của pipeline.

Các timeout cần phân biệt:

- **Scanner upload timeout:** giới hạn thời gian gửi report.
- **CE wait timeout:** giới hạn thời gian chờ server task/gate.
- **HTTP request timeout:** giới hạn một lần gọi API.
- **Pipeline/job timeout:** giới hạn tổng thời gian job hoặc pipeline.
- **Webhook delivery/retry window:** khoảng thời gian hệ thống thử gửi lại sự kiện.

Nếu pipeline timeout ngắn hơn thời gian xử lý bình thường ở p95, các PR lớn có thể thất bại ngẫu nhiên. Nếu timeout quá dài, một task bị treo có thể giữ runner và trì hoãn feedback.

### Nguyên tắc retry

- Retry lỗi mạng tạm thời và HTTP 429/5xx theo backoff.
- Không retry vô hạn với 401/403 hoặc task `FAILED` do dữ liệu.
- Dùng cùng task ID để theo dõi một lần upload; không tạo analysis mới chỉ để hỏi lại trạng thái.
- Giới hạn tổng deadline và ghi log mỗi lần retry.
- Nếu hết thời gian chờ, báo `TIMEOUT/UNKNOWN`, không coi là pass.
- Có thể giải phóng runner và xử lý callback bất đồng bộ nếu kiến trúc CI cho phép, nhưng required check vẫn phải chờ kết quả cuối trước merge.

## 13. Bảo đảm CI không báo pass quá sớm

Một lỗi thiết kế thường gặp là job scanner kết thúc với mã 0 ngay sau khi upload report, còn Quality Gate được xử lý sau đó. Nếu job này là required check, SCM có thể cho phép merge trước khi gate có kết quả.

Để tránh điều này:

- Tách trạng thái scanner upload khỏi trạng thái Quality Gate.
- Đặt required check ở bước chỉ hoàn tất sau khi gate cuối được xác nhận.
- Nếu dùng webhook, giữ trạng thái check ở pending cho tới callback hợp lệ.
- Nếu dùng polling/wait mode, chỉ trả thành công khi gate status đạt theo chính sách.
- Phân biệt gate `ERROR` với analysis `FAILED` và timeout.
- Liên kết check với đúng commit SHA/PR head.
- Không cho phép job khác ghi đè trạng thái của cùng check bằng kết quả cũ.

### Mô hình trạng thái check đề xuất

| Trạng thái CI check | Điều kiện |
|---|---|
| Pending | Scanner chưa upload xong hoặc server đang xử lý |
| Success | Analysis task thành công và Quality Gate đạt theo chính sách |
| Failure | Quality Gate không đạt hoặc analysis task thất bại |
| Error/Timed out | Không thể xác định kết quả do lỗi tích hợp hoặc quá hạn |

Tên trạng thái hiển thị tùy SCM platform. Điều quan trọng là trạng thái chưa xác định không được chuyển thành success.

## 14. Bảo mật khi truy vấn API và nhận webhook

API task và Quality Gate có thể chứa thông tin project, finding và trạng thái nội bộ. Webhook callback cũng là một bề mặt nhận request từ bên ngoài.

- Lưu token trong secret store của CI, không ghi vào file hoặc log.
- Dùng token có quyền đọc cần thiết; không dùng admin token cho job thông thường.
- Truyền token qua header theo cơ chế được server hỗ trợ.
- Dùng HTTPS và xác minh TLS.
- Với webhook, xác minh secret/signature nếu phiên bản hỗ trợ.
- Kiểm tra project key, task ID, commit SHA và trạng thái trước khi cập nhật PR.
- Chống replay/duplicate event bằng idempotency key hoặc task ID.
- Không đưa report/task URL nội bộ vào log công khai nếu có thông tin nhạy cảm.
- Ghi audit log cho việc thay đổi trạng thái check và ngoại lệ.

## 15. Ví dụ tích hợp theo hai cách

### Cách A: Scanner chờ Quality Gate

```bash
./mvnw -B verify sonar:sonar \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=600
```

CI job chỉ hoàn tất sau khi scanner nhận kết quả gate hoặc hết timeout. Cách này đơn giản nếu scanner/build plugin hỗ trợ và thời gian chờ có thể nằm trong job timeout.

### Cách B: Upload và polling riêng

```text
Job 1: Build + test + scanner upload
       └── xuất report-task.txt hoặc ceTaskId

Job 2: Đọc ceTaskId
       ├── Poll CE task
       ├── Nếu PENDING/IN_PROGRESS: tiếp tục chờ
       ├── Nếu FAILED/CANCELED: fail check
       └── Nếu SUCCESS: lấy analysisId và truy vấn Quality Gate

Job 3: Cập nhật required PR check theo kết quả gate
```

Nếu dùng job tách biệt, artifact chứa task ID phải được chuyển an toàn và gắn với run/commit. Job 2 không được lấy task ID từ lần chạy khác hoặc đọc trạng thái project chung.

### Cách C: Upload và webhook

```text
CI upload report ──> Server/Compute Engine
       │                    │
       └── lưu task mapping  └── webhook khi hoàn tất
                                  │
                                  v
                         Callback service xác minh
                                  │
                                  v
                         Cập nhật PR check đúng SHA
```

Cách này giảm việc giữ runner trong lúc server xử lý nhưng cần vận hành callback service, bảo vệ endpoint và có cơ chế phục hồi nếu webhook thất lạc.

## 16. Các log và thông tin cần thu thập

Khi điều tra, gom các thông tin cùng một lần chạy:

- Pipeline ID, job ID và thời gian bắt đầu/kết thúc.
- Commit SHA, branch, PR ID và project key.
- Scanner version và lệnh thực thi (ẩn secret).
- Scanner log từ lúc bắt đầu tới lúc upload.
- Nội dung `report-task.txt` đã loại bỏ thông tin không cần chia sẻ.
- `ceTaskId`, `ceTaskUrl` và server URL.
- API response của CE task và Quality Gate.
- Thời gian task được submit, bắt đầu và hoàn tất nếu có.
- Webhook delivery log hoặc polling log.
- Server/Compute Engine log tương ứng timestamp.

Trong triển khai SonarQube self-hosted, log server thường có các file như `ce.log`, `web.log`, `es.log` và log tổng hợp; vị trí cụ thể phụ thuộc cách cài đặt/container/orchestrator. `ce.log` đặc biệt hữu ích khi task processing gặp lỗi. Với dịch vụ được quản lý, dùng log/diagnostic được nhà cung cấp cho phép.

Không gửi token, authorization header, private URL có credential hoặc report chứa dữ liệu nhạy cảm vào ticket công khai.

## 17. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Coi scanner exit 0 là gate passed | PR có thể merge trước khi server xử lý xong | Chờ CE task và Quality Gate result |
| Poll trạng thái project mới nhất | Đọc nhầm analysis của branch/PR khác | Dùng `ceTaskId` rồi `analysisId` của đúng run |
| Chỉ kiểm tra task `SUCCESS` | Bỏ qua trường hợp Quality Gate `ERROR` | Truy vấn gate sau khi CE success |
| Coi timeout là pass | Không có bằng chứng gate nhưng CI vẫn xanh | Trả timeout/error hoặc pending theo chính sách |
| Poll quá dày | Tăng tải API và log noise | Dùng interval/backoff hợp lý hoặc webhook |
| Nuốt mọi lỗi scanner | Che giấu upload/auth/server failure | Tách gate status khỏi technical failure |
| Tăng worker khi chưa đo queue | Tăng contention CPU/database | Đo queue depth và processing time trước |
| Webhook không kiểm tra nguồn | Có thể cập nhật PR bằng request giả mạo | HTTPS, secret/signature, task mapping và idempotency |
| Không gắn kết quả với commit SHA | Trạng thái check có thể áp dụng sai revision | Kiểm tra SHA/PR trước khi cập nhật |
| Retry analysis mới để kiểm tra task cũ | Tạo thêm tải và nhiều task khó truy vết | Theo dõi task ID hiện tại, chỉ upload lại khi cần |

## 18. Checklist xử lý sự cố

- [ ] Xác nhận scanner command đã upload report và ghi nhận task metadata.
- [ ] Đọc `ceTaskId` từ đúng `report-task.txt` của job.
- [ ] Xác minh `serverUrl` là đúng SonarQube instance.
- [ ] Xác nhận project key và commit SHA khớp pipeline.
- [ ] Truy vấn đúng Compute Engine task.
- [ ] Phân biệt `PENDING`, `IN_PROGRESS`, `SUCCESS`, `FAILED` và `CANCELED`.
- [ ] Nếu task failed, đọc error message và CE/server logs.
- [ ] Nếu task success, lấy `analysisId` từ chính task đó.
- [ ] Truy vấn Quality Gate theo analysis ID.
- [ ] Phân biệt gate `ERROR` với lỗi server processing.
- [ ] Xác minh wait mode, polling hoặc webhook đang hoạt động.
- [ ] Timeout của scanner/job/pipeline tương thích với thời gian xử lý thực tế.
- [ ] Không coi timeout, API error hoặc task pending là pass.
- [ ] Required check được cập nhật cho đúng commit SHA/PR.
- [ ] Token/webhook được bảo vệ và không xuất hiện trong log.
- [ ] Sau khi sửa lỗi, chạy lại analysis trên đúng revision và lưu task ID mới.

## Kết luận

Scanner thành công thường chỉ xác nhận report đã được tạo và gửi tới server; Compute Engine có thể còn phải xếp hàng, xử lý analysis và tính Quality Gate. Muốn CI đưa ra quyết định đáng tin cậy, cần theo dõi đúng `ceTaskId`, đợi task hoàn tất, lấy `analysisId` và truy vấn gate của chính analysis đó. Có thể dùng wait mode, polling hoặc webhook tùy kiến trúc, nhưng timeout và lỗi tích hợp phải được thể hiện rõ, không chuyển thành pass. Khi pipeline liên kết task, commit SHA, project và PR chính xác, nhóm có thể phân biệt lỗi scanner, lỗi server processing và gate không đạt, từ đó chẩn đoán đúng nguyên nhân mà không làm sai lệch quyết định merge.
