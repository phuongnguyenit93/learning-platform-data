# Thực hành: Kiểm thử gửi lặp, lỗi một phần và dọn tài nguyên tạo chưa hoàn tất

Một yêu cầu self-service trên Internal Developer Platform (IDP) thường tạo ra nhiều tài nguyên: repository, namespace, pipeline, cấu hình triển khai và bản ghi DNS. Các bước này có thể chạy qua nhiều dịch vụ và không nằm trong cùng một giao dịch cơ sở dữ liệu. Vì vậy, một yêu cầu có thể tạo được một phần tài nguyên rồi thất bại ở bước tiếp theo.

Một tình huống khác xảy ra khi người dùng nhấn nút **Tạo dịch vụ** nhưng trình duyệt hết thời gian chờ. Người dùng gửi lại yêu cầu vì không biết lần đầu đã được hệ thống tiếp nhận hay chưa. Nếu IDP không xử lý gửi lặp đúng cách, hệ thống có thể tạo hai repository, hai namespace hoặc hai pipeline cho cùng một dịch vụ.

Trong bài thực hành này, bạn kiểm tra hai tình huống trên một môi trường IDP sandbox: gửi cùng một yêu cầu nhiều lần và cố ý làm quy trình cấp phát dừng giữa chừng. Bạn sẽ quan sát trạng thái yêu cầu, đối chiếu tài nguyên đã tạo, kiểm tra cơ chế chống tạo trùng và chạy quy trình dọn dẹp có kiểm soát.

## Mục tiêu

Sau bài thực hành, bạn có thể:

- Giải thích vì sao thao tác tạo dịch vụ cần có tính idempotent khi client gửi lại yêu cầu.
- Dùng idempotency key để nhận diện một ý định tạo tài nguyên và kiểm tra hành vi khi key được dùng lại với cùng hoặc khác payload.
- Phân biệt yêu cầu đã được tiếp nhận, đang cấp phát, hoàn tất, thất bại và cần dọn dẹp.
- Nhận diện tài nguyên được tạo trước khi một bước cấp phát thất bại.
- Kiểm tra cơ chế bù trừ hoặc reconciliation để dọn tài nguyên còn sót lại.
- Thu thập bằng chứng đủ để xác nhận không có tài nguyên trùng hoặc tài nguyên mồ côi thuộc phạm vi bài thực hành.

## Bối cảnh và nguyên tắc kiểm thử

Giả sử IDP có quy trình cấp phát gồm các bước sau:

1. Tiếp nhận yêu cầu từ cổng self-service.
2. Tạo repository từ template.
3. Tạo namespace trong môi trường lab.
4. Tạo pipeline và liên kết với repository.
5. Tạo cấu hình triển khai và hoàn tất yêu cầu.

Các bước này có thể được thực hiện bởi những worker hoặc dịch vụ khác nhau. IDP cần lưu `request_id`, trạng thái từng bước và quan hệ giữa yêu cầu với tài nguyên đã tạo. Khi một bước thất bại, hệ thống phải thể hiện rõ phần việc đã hoàn tất và phần việc cần xử lý tiếp.

Trong bài này, áp dụng các nguyên tắc sau:

- **Một ý định, một khóa:** các lần gửi lại của cùng một ý định sử dụng cùng idempotency key.
- **Payload nhất quán:** một key chỉ đại diện cho một payload đã chuẩn hóa. Dùng lại key với payload khác phải nhận được lỗi xung đột.
- **Có thể truy vết:** mọi tài nguyên được tạo trong quy trình phải gắn với `request_id`, chủ sở hữu và namespace của bài lab.
- **Trạng thái trung thực:** hệ thống không báo thành công khi vẫn còn bước cấp phát chưa hoàn tất.
- **Dọn đúng phạm vi:** chỉ dọn tài nguyên được tạo bởi request của bài lab và đã xác minh quyền sở hữu.
- **Không để lộ bí mật:** token chỉ được truyền qua biến môi trường hoặc secret store; không ghi token, mật khẩu hay giá trị secret vào bằng chứng.

### Mô hình trạng thái tham chiếu

Tên trạng thái có thể khác giữa các sản phẩm IDP. Trong môi trường thực hành, hãy ánh xạ trạng thái thực tế về ý nghĩa tương ứng dưới đây.

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| `accepted` | IDP đã ghi nhận yêu cầu | Theo dõi tiến trình bằng `request_id` |
| `provisioning` | Các bước tạo tài nguyên đang chạy | Theo dõi trạng thái từng bước |
| `succeeded` | Tất cả bước bắt buộc đã hoàn tất | Kiểm tra tài nguyên và lưu bằng chứng |
| `failed` | Có bước thất bại | Đọc lỗi và xác định tài nguyên đã tạo |
| `cleanup_required` | Còn tài nguyên cần bù trừ hoặc dọn dẹp | Kiểm tra phạm vi rồi chạy cleanup |
| `compensating` | Quy trình dọn dẹp đang chạy | Chờ và kiểm tra kết quả từng tài nguyên |
| `cleaned` | Tài nguyên thuộc request đã được dọn | Xác minh không còn tài nguyên hoạt động |
| `manual_review` | Tự động dọn dẹp không an toàn hoặc không thể hoàn tất | Dừng thao tác và chuyển cho người vận hành |

Một cách nhìn về luồng xử lý:

```mermaid
flowchart TD
    A[Client gửi yêu cầu tạo dịch vụ] --> B{Idempotency key đã tồn tại?}
    B -->|Chưa| C[Ghi request và payload hash]
    B -->|Có, payload giống nhau| D[Trả lại request đã có]
    B -->|Có, payload khác nhau| E[Trả lỗi 409]
    C --> F[Provision từng tài nguyên]
    F --> G{Tất cả bước thành công?}
    G -->|Có| H[succeeded]
    G -->|Không| I[failed hoặc cleanup_required]
    I --> J[Đối chiếu tài nguyên theo request_id]
    J --> K[Chạy compensation hoặc reconciliation]
    K --> L[cleaned hoặc manual_review]
```

## Chuẩn bị

### Môi trường và quyền truy cập

Bạn cần:

- Quyền sử dụng một IDP sandbox hoặc môi trường lab được cấp riêng cho người học.
- Một token chỉ có quyền tạo và dọn tài nguyên trong namespace của bài lab.
- URL API của sandbox, được cung cấp trong hướng dẫn môi trường.
- `curl` và `jq` để gửi request và đọc JSON.
- Một terminal Bash hoặc môi trường shell tương đương.
- Tính năng fault injection dành riêng cho sandbox, hoặc một công tắc mô phỏng lỗi ở bước triển khai.

Không thực hiện bài này trên production, namespace dùng chung hoặc tài khoản có quyền xóa tài nguyên của nhóm khác. Nếu sandbox không hỗ trợ fault injection, hãy dùng môi trường mô phỏng được người quản trị cung cấp; không tự ý làm hỏng dịch vụ đang dùng chung để tạo lỗi.

### API tham chiếu

Các ví dụ sử dụng một API REST tham chiếu. Nếu sandbox của bạn dùng tên route hoặc tên trường khác, hãy ánh xạ sang API tương đương theo tài liệu môi trường. Các thao tác cần có cùng ngữ nghĩa.

| Thao tác | Endpoint tham chiếu | Mục đích |
|---|---|---|
| Tạo yêu cầu | `POST /v1/provisioning-requests` | Gửi ý định tạo dịch vụ |
| Xem yêu cầu | `GET /v1/provisioning-requests/{request_id}` | Xem trạng thái và lịch sử bước |
| Liệt kê tài nguyên | `GET /v1/resources?request_id={request_id}` | Tìm tài nguyên gắn với request |
| Dọn tài nguyên | `POST /v1/provisioning-requests/{request_id}/reconcile` | Yêu cầu dọn tài nguyên thuộc request |

API tạo yêu cầu nhận header `Idempotency-Key`. Hành vi mong đợi:

- Lần đầu nhận key và payload hợp lệ: tạo một request, trả `202 Accepted` cùng `request_id`.
- Nhận lại cùng key và cùng payload: trả về cùng `request_id`, không tạo request hoặc tài nguyên mới. API có thể trả `200 OK` hoặc `202 Accepted` tùy trạng thái hiện tại.
- Nhận cùng key nhưng payload khác: trả `409 Conflict` với mã lỗi tương đương `idempotency_conflict`.
- Nhận payload giống nhau nhưng key mới: xem đó là một ý định mới và tạo request mới. Vì thế, chỉ tạo key mới khi bạn thực sự muốn tạo một dịch vụ khác.

API liệt kê tài nguyên cần trả tối thiểu các trường `id`, `kind`, `state`, `namespace` và `provisioning_request_id`. API xem request cần trả trạng thái tổng thể cùng trạng thái từng bước hoặc sự kiện liên quan.

### Khởi tạo thư mục bằng chứng và biến môi trường

Thay URL và token bằng thông tin sandbox do người quản trị cấp. Dùng namespace duy nhất để tránh va chạm với bài thực hành khác.

```bash
export IDP_API_URL="https://idp-sandbox.example"
export LAB_TOKEN="<token-duoc-cap-cho-sandbox>"
export LAB_OWNER="learner-01"
export LAB_NAMESPACE="lab-$(date -u +%Y%m%dT%H%M%SZ)-$RANDOM"
export IDEMPOTENCY_KEY="${LAB_NAMESPACE}-create-service-v1"

mkdir -p evidence
```

Không thay token thật vào file JSON hoặc commit thư mục `evidence/` lên repository. Nếu môi trường yêu cầu tenant hoặc project ID, khai báo chúng theo cơ chế cấu hình an toàn của sandbox.

Tạo payload mẫu:

```bash
cat > request.json <<JSON
{
  "service_name": "hello-idp-${LAB_NAMESPACE}",
  "template": {
    "name": "service-basic",
    "version": "1.0.0"
  },
  "target": {
    "environment": "lab",
    "namespace": "${LAB_NAMESPACE}"
  },
  "owner": "${LAB_OWNER}",
  "components": [
    "repository",
    "namespace",
    "pipeline",
    "deployment"
  ]
}
JSON

jq . request.json
```

Kiểm tra payload chỉ trỏ tới môi trường lab, namespace riêng và template được phép sử dụng. Không thêm giá trị secret trực tiếp vào payload; nếu pipeline cần credential, hãy tham chiếu secret đã được sandbox quản lý.

## Hoạt động 1: Gửi yêu cầu tạo dịch vụ lần đầu

Gửi payload với idempotency key đã khai báo. Lưu response và header để có thể đối chiếu.

```bash
curl -sS \
  -D evidence/create-first.headers \
  -o evidence/create-first.json \
  -w '%{http_code}\n' \
  -X POST "${IDP_API_URL}/v1/provisioning-requests" \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: ${IDEMPOTENCY_KEY}" \
  --data-binary @request.json

jq . evidence/create-first.json
```

Ghi lại `request_id` trong response. Với API tham chiếu, response có dạng:

```json
{
  "request_id": "req-7f31a2",
  "status": "accepted",
  "replayed": false
}
```

Lấy ID vào biến môi trường:

```bash
export REQUEST_ID="$(jq -r '.request_id' evidence/create-first.json)"
test -n "${REQUEST_ID}" && test "${REQUEST_ID}" != "null"
```

Nếu không có `request_id`, dừng bài thực hành và kiểm tra response cùng mã HTTP trước khi gửi lại. Đừng tự tạo key mới để thử lại một request chưa rõ kết quả.

Theo dõi trạng thái:

```bash
curl -sS \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  "${IDP_API_URL}/v1/provisioning-requests/${REQUEST_ID}" \
  | tee evidence/create-first-status.json \
  | jq .
```

Chờ quy trình kết thúc hoặc đạt trạng thái cần quan sát. Không gửi POST liên tục để dò tiến độ; dùng endpoint GET để theo dõi. Kết quả mong đợi của request đầu tiên là `succeeded`. Nếu request chuyển sang `failed` hoặc `cleanup_required`, lưu trạng thái, điều tra nguyên nhân và dọn tài nguyên thuộc request này theo quy trình sandbox trước khi tạo request thử nghiệm tiếp theo.

## Hoạt động 2: Kiểm tra gửi lặp và xung đột idempotency key

### Gửi lại nguyên vẹn cùng payload

Giả lập trường hợp client không nhận được response lần đầu và gửi lại request. Dùng đúng key và đúng file payload ban đầu.

```bash
curl -sS \
  -D evidence/create-retry.headers \
  -o evidence/create-retry.json \
  -w '%{http_code}\n' \
  -X POST "${IDP_API_URL}/v1/provisioning-requests" \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: ${IDEMPOTENCY_KEY}" \
  --data-binary @request.json

jq . evidence/create-retry.json
```

So sánh ID của hai response:

```bash
FIRST_ID="$(jq -r '.request_id' evidence/create-first.json)"
RETRY_ID="$(jq -r '.request_id' evidence/create-retry.json)"
printf 'first=%s\nretry=%s\n' "${FIRST_ID}" "${RETRY_ID}"
test "${FIRST_ID}" = "${RETRY_ID}"
```

Kết quả đạt yêu cầu khi hai ID giống nhau và response lần gửi lại cho biết request đã được nhận diện là thao tác lặp, nếu API có trường này. Một request duy nhất phải đại diện cho hai lần gửi. Kiểm tra lại trạng thái request và số tài nguyên để xác nhận không có lần cấp phát thứ hai.

```bash
curl -sS \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  "${IDP_API_URL}/v1/resources?request_id=${REQUEST_ID}" \
  | tee evidence/resources-after-retry.json \
  | jq .
```

Đếm tài nguyên theo loại và kiểm tra mỗi tài nguyên có cùng `provisioning_request_id`. Không mặc định số lượng tài nguyên phải bằng một: một request có thể hợp lệ tạo nhiều loại tài nguyên. Điều cần xác nhận là lần gửi lặp không tạo thêm một bộ tài nguyên thứ hai.

### Dùng lại key với payload khác

Một key không được đại diện cho hai ý định khác nhau. Tạo payload có thay đổi ở trường `service_name`, nhưng vẫn dùng key cũ. Truyền tên mới vào `jq` bằng `--arg` để giá trị được xử lý an toàn:

```bash
CHANGED_NAME="${LAB_NAMESPACE}-different-intent"
jq --arg name "${CHANGED_NAME}" '.service_name = $name' request.json \
  > evidence/request-changed.json
```

Gửi payload đã đổi với key ban đầu:

```bash
curl -sS \
  -D evidence/create-conflict.headers \
  -o evidence/create-conflict.json \
  -w '%{http_code}\n' \
  -X POST "${IDP_API_URL}/v1/provisioning-requests" \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: ${IDEMPOTENCY_KEY}" \
  --data-binary @evidence/request-changed.json

jq . evidence/create-conflict.json
```

Kết quả mong đợi là HTTP `409 Conflict` và mã lỗi cho biết idempotency key đã được dùng với payload khác. `REQUEST_ID` ban đầu vẫn giữ nguyên; không có request mới hoặc tài nguyên mới được tạo từ payload xung đột.

Nếu API trả lại request cũ như thể payload giống nhau, hãy kiểm tra cách hệ thống tính payload hash. Hash cần được tính từ payload đã chuẩn hóa và bao gồm mọi trường ảnh hưởng đến kết quả cấp phát. Nếu API tạo request mới, hãy kiểm tra tính duy nhất của key trong phạm vi tenant, loại thao tác và khoảng thời gian lưu key.

### Kiểm tra gửi đồng thời (mở rộng)

Nếu sandbox cho phép, gửi cùng một payload và key từ nhiều request đồng thời để kiểm tra race condition. Tất cả response phải quy về cùng một `request_id`.

```bash
for n in 1 2 3 4 5; do
  curl -sS \
    -o "evidence/concurrent-${n}.json" \
    -X POST "${IDP_API_URL}/v1/provisioning-requests" \
    -H "Authorization: Bearer ${LAB_TOKEN}" \
    -H "Content-Type: application/json" \
    -H "Idempotency-Key: ${IDEMPOTENCY_KEY}" \
    --data-binary @request.json &
done
wait

jq -r '.request_id' evidence/concurrent-*.json | sort -u
```

Kết quả đạt yêu cầu là chỉ có một ID duy nhất. Nếu xuất hiện nhiều ID, kiểm tra ràng buộc unique trong kho idempotency, thao tác ghi nguyên tử và cách xử lý hai request đến đồng thời. Kiểm tra này có giá trị vì kiểm tra tuần tự đơn thuần có thể không phát hiện lỗi tranh chấp.

## Hoạt động 3: Tạo lỗi một phần trong quy trình cấp phát

Mục tiêu của hoạt động này là quan sát trạng thái khi một số bước đã tạo tài nguyên nhưng bước triển khai thất bại. Chỉ thực hiện trên sandbox có hỗ trợ fault injection.

Tạo key, namespace và payload riêng cho kịch bản lỗi. Request này đại diện cho một dịch vụ thử nghiệm khác, tránh trùng tên với dịch vụ được tạo ở Hoạt động 1.

```bash
export PARTIAL_NAMESPACE="${LAB_NAMESPACE}-partial"
export PARTIAL_KEY="${LAB_NAMESPACE}-partial-failure-v1"

jq \
  --arg name "hello-idp-${PARTIAL_NAMESPACE}" \
  --arg namespace "${PARTIAL_NAMESPACE}" \
  '.service_name = $name | .target.namespace = $namespace' \
  request.json > partial-request.json
```

Gửi yêu cầu với header mô phỏng lỗi tại bước triển khai. Header `X-Lab-Fail-At` là tiện ích của sandbox tham chiếu; nếu môi trường dùng công tắc fault injection trong giao diện, hãy bật lỗi tại đúng bước tương ứng và giữ nguyên payload.

```bash
curl -sS \
  -D evidence/create-partial.headers \
  -o evidence/create-partial.json \
  -w '%{http_code}\n' \
  -X POST "${IDP_API_URL}/v1/provisioning-requests" \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: ${PARTIAL_KEY}" \
  -H "X-Lab-Fail-At: deployment" \
  --data-binary @partial-request.json

jq . evidence/create-partial.json
```

Lấy `request_id` của kịch bản lỗi:

```bash
export PARTIAL_REQUEST_ID="$(jq -r '.request_id' evidence/create-partial.json)"
test -n "${PARTIAL_REQUEST_ID}" && test "${PARTIAL_REQUEST_ID}" != "null"
```

Theo dõi trạng thái tổng thể và trạng thái từng bước:

```bash
curl -sS \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  "${IDP_API_URL}/v1/provisioning-requests/${PARTIAL_REQUEST_ID}" \
  | tee evidence/partial-status.json \
  | jq .
```

Ghi nhận bước cuối cùng thành công, bước thất bại, thông báo lỗi đã được làm sạch thông tin nhạy cảm và trạng thái tổng thể. Tùy thiết kế, request có thể chuyển sang `failed` hoặc `cleanup_required`. Trạng thái `succeeded` là không hợp lệ nếu bước triển khai bắt buộc đã thất bại.

Liệt kê các tài nguyên đã được tạo:

```bash
curl -sS \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  "${IDP_API_URL}/v1/resources?request_id=${PARTIAL_REQUEST_ID}" \
  | tee evidence/partial-resources.json \
  | jq .
```

Đối chiếu từng tài nguyên theo các câu hỏi:

1. Tài nguyên thuộc loại nào và được tạo ở bước nào?
2. `provisioning_request_id` có trùng với `PARTIAL_REQUEST_ID` không?
3. Namespace và owner có đúng với biến môi trường của bài lab không?
4. Tài nguyên đang hoạt động, đang xóa hay đã được dọn?
5. Có tài nguyên nào được tạo nhưng không xuất hiện trong inventory của request không?

Một kết quả có thể xảy ra là repository, namespace và pipeline đã tồn tại trong khi deployment chưa được tạo. Đây là trạng thái cấp phát một phần. Hệ thống cần giữ lại dấu vết để người vận hành biết chính xác những gì đã xảy ra.

## Hoạt động 4: Dọn tài nguyên chưa hoàn tất

Trước khi dọn, kiểm tra lại request và danh sách tài nguyên. Chỉ tiếp tục nếu tất cả tài nguyên trong phạm vi cleanup đều mang đúng `PARTIAL_REQUEST_ID`, owner và namespace của bài lab. Nếu phát hiện tài nguyên dùng chung, thiếu nhãn sở hữu hoặc có ID không khớp, dừng lại và yêu cầu người quản trị xác minh.

### Yêu cầu reconciliation

API tham chiếu nhận hành động `cleanup` và chỉ xử lý tài nguyên do request này tạo:

```bash
curl -sS \
  -D evidence/cleanup.headers \
  -o evidence/cleanup.json \
  -w '%{http_code}\n' \
  -X POST "${IDP_API_URL}/v1/provisioning-requests/${PARTIAL_REQUEST_ID}/reconcile" \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  -H "Content-Type: application/json" \
  --data '{"action":"cleanup","scope":"request-owned-resources"}'

jq . evidence/cleanup.json
```

Nếu nền tảng dùng controller tự động compensation, hãy quan sát controller thực hiện việc dọn và dùng endpoint reconciliation để yêu cầu kiểm tra hoặc tiếp tục xử lý theo tài liệu sandbox. Không tự xóa trực tiếp resource trong cluster hoặc tài khoản cloud để thay thế quy trình của IDP.

Theo dõi request cho đến khi đạt `cleaned` hoặc một trạng thái kết thúc tương đương:

```bash
curl -sS \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  "${IDP_API_URL}/v1/provisioning-requests/${PARTIAL_REQUEST_ID}" \
  | tee evidence/cleanup-status.json \
  | jq .
```

Liệt kê tài nguyên lần nữa:

```bash
curl -sS \
  -H "Authorization: Bearer ${LAB_TOKEN}" \
  "${IDP_API_URL}/v1/resources?request_id=${PARTIAL_REQUEST_ID}" \
  | tee evidence/resources-after-cleanup.json \
  | jq .
```

Kết quả đạt yêu cầu khi:

- Request ghi nhận trạng thái cleanup đã hoàn tất hoặc các tài nguyên đã được đánh dấu không còn hoạt động.
- Không còn tài nguyên hoạt động thuộc request trong namespace của bài lab.
- Lịch sử request vẫn giữ được thông tin về lỗi ban đầu và các hành động compensation để phục vụ kiểm toán.
- Gửi lại cùng yêu cầu cleanup không tạo tác dụng phụ hoặc xóa tài nguyên ngoài phạm vi. Nếu sandbox cho phép, gọi lại endpoint reconcile một lần và xác nhận kết quả vẫn ổn định.

Nếu một tài nguyên không thể xóa, request phải thể hiện rõ tài nguyên đó và chuyển sang `manual_review` hoặc trạng thái tương đương. Không đánh dấu cleanup thành công chỉ vì phần lớn tài nguyên đã được xóa.

## Bằng chứng cần nộp

Lưu các tệp đã được làm sạch thông tin nhạy cảm trong thư mục `evidence/`. Có thể bổ sung một báo cáo ngắn `evidence/report.md` theo mẫu sau:

| Bằng chứng | Nội dung cần thể hiện |
|---|---|
| `create-first.json` và header | Request đầu tiên được tiếp nhận, có `request_id` |
| `create-retry.json` và header | Gửi lặp trả về cùng `request_id` |
| `resources-after-retry.json` | Một bộ tài nguyên gắn với request ban đầu |
| `create-conflict.json` và header | Cùng key, payload khác nhận `409 Conflict` |
| `partial-status.json` | Trạng thái và bước thất bại của request lỗi một phần |
| `partial-resources.json` | Tài nguyên được tạo trước khi lỗi xảy ra |
| `cleanup.json` và `cleanup-status.json` | Kết quả reconciliation và trạng thái cuối |
| `resources-after-cleanup.json` | Không còn tài nguyên hoạt động thuộc request lỗi |

Trong báo cáo, ghi rõ thời điểm kiểm thử, namespace, request ID, HTTP status, trạng thái cuối và kết luận đạt/không đạt cho từng kịch bản. Che token, thông tin định danh cá nhân, URL nội bộ nhạy cảm và giá trị secret trước khi chia sẻ bằng chứng.

## Tiêu chí xác nhận

Đánh dấu từng tiêu chí sau khi có bằng chứng tương ứng:

- [ ] Lần gửi đầu tạo một request và trả về `request_id` có thể truy vấn.
- [ ] Gửi lại cùng payload với cùng idempotency key trả về cùng `request_id`.
- [ ] Số lượng tài nguyên không tăng do lần gửi lặp.
- [ ] Cùng key với payload khác nhận `409 Conflict` và không tạo request mới.
- [ ] Lỗi được kích hoạt tại bước triển khai trong sandbox và trạng thái request phản ánh thất bại.
- [ ] Inventory chỉ ra được những tài nguyên đã tạo trước khi lỗi xảy ra.
- [ ] Quy trình cleanup chỉ tác động lên tài nguyên thuộc request lỗi.
- [ ] Sau cleanup không còn tài nguyên hoạt động ngoài dự kiến trong namespace của bài lab.
- [ ] Lịch sử request vẫn truy vết được lỗi và kết quả compensation.
- [ ] Bằng chứng không chứa token hoặc secret.

Nếu một tiêu chí không đạt, ghi lại response, request ID, bước liên quan và nguyên nhân nghi ngờ. Không sửa trực tiếp dữ liệu trạng thái để làm cho bài kiểm tra có vẻ thành công.

## An toàn và dọn môi trường sau bài lab

Trước khi kết thúc:

1. Kiểm tra cả request thành công ở Hoạt động 1 và request lỗi ở Hoạt động 3. Nếu sandbox giữ tài nguyên sau khi request thành công, dùng quy trình cleanup được cấp cho namespace của bài lab để xóa chúng.
2. Xác minh owner, namespace và request ID trước mỗi thao tác xóa. Không dùng lệnh xóa rộng theo tên project, label chung hoặc toàn bộ cluster.
3. Không xóa repository, namespace, secret, service account, pipeline hoặc DNS record dùng chung. Secret được tham chiếu từ hệ thống quản lý bí mật phải tuân theo quy trình riêng của sandbox.
4. Nếu cleanup thất bại hoặc không xác định được chủ sở hữu tài nguyên, giữ nguyên hiện trạng, lưu bằng chứng và chuyển cho người vận hành.
5. Xóa token khỏi phiên shell khi hoàn tất và lưu bằng chứng đã loại bỏ dữ liệu nhạy cảm.

```bash
unset LAB_TOKEN
```

## Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Lần gửi lại tạo request mới | Client đổi key; key không được lưu bền vững; thiếu ràng buộc duy nhất | So sánh header, tenant và phạm vi key; kiểm tra kho idempotency và xử lý request đồng thời |
| Cùng key, payload khác nhưng không có `409` | Payload hash bỏ sót trường ảnh hưởng cấp phát hoặc server chỉ tra key mà không so hash | Kiểm tra payload canonicalization và quy tắc xung đột; bổ sung kiểm thử trường bị bỏ sót |
| Request ở `provisioning` quá lâu | Worker dừng, queue bị nghẽn, lease hết hạn hoặc callback thất lạc | Đọc sự kiện theo request ID; kiểm tra hàng đợi và heartbeat; dùng cơ chế retry/reconcile được hỗ trợ |
| Request thất bại nhưng không thấy tài nguyên | Inventory bị trễ, quyền đọc thiếu hoặc bước lỗi xảy ra trước khi tạo tài nguyên | Kiểm tra sự kiện từng bước và truy vấn lại sau thời gian đồng bộ; không suy luận chỉ từ một màn hình |
| Còn tài nguyên sau cleanup | Compensation thiếu handler, API xóa lỗi hoặc tài nguyên thiếu nhãn sở hữu | Xác định chính xác resource ID; xem log cleanup; chuyển `manual_review` nếu không thể xác minh an toàn |
| Cleanup báo thành công nhưng tài nguyên vẫn hoạt động | Trạng thái được cập nhật trước khi xóa thực tế hoặc kiểm tra hậu điều kiện không đầy đủ | Đối chiếu inventory với control plane; yêu cầu reconciliation kiểm tra lại hậu điều kiện |
| Nhận `401` hoặc `403` | Token hết hạn hoặc thiếu quyền trong namespace | Cấp lại token sandbox theo quy trình; kiểm tra quyền tối thiểu, không dùng token quản trị rộng hơn |
| Nhận `429`, `502` hoặc timeout | Rate limit hoặc lỗi tạm thời ở gateway/dịch vụ phía sau | Dùng exponential backoff có jitter và giữ nguyên idempotency key; không đổi key chỉ vì timeout |

Khi retry sau timeout hoặc lỗi tạm thời, luôn giữ nguyên key cho cùng một ý định. Khi người dùng thay đổi cấu hình và thực sự muốn tạo một yêu cầu khác, hãy tạo key mới và giải thích rõ đó là một thao tác mới.

## Câu hỏi suy ngẫm

1. Nếu client timeout sau khi server đã ghi request nhưng trước khi trả response, idempotency key giúp tránh tạo trùng như thế nào?
2. Phạm vi duy nhất của key nên là gì: toàn hệ thống, tenant, người dùng hay loại thao tác? Vì sao?
3. Những trường nào phải tham gia payload hash? Cách chuẩn hóa JSON xử lý thứ tự thuộc tính, giá trị mặc định và trường không ảnh hưởng kết quả ra sao?
4. Nếu idempotency record hết thời hạn lưu nhưng client gửi lại một request cũ, hệ thống có thể tạo trùng không? Bạn sẽ đặt thời hạn và chính sách lưu dấu vết thế nào?
5. Khi repository và namespace đã tạo nhưng pipeline thất bại, nên retry từ bước lỗi hay xóa toàn bộ rồi tạo lại? Quyết định phụ thuộc vào tính lặp an toàn và khả năng bù trừ của từng tài nguyên ra sao?
6. Tài nguyên nào có thể tự động xóa, tài nguyên nào cần người vận hành phê duyệt? Hãy xét dữ liệu, DNS, credential và tài nguyên dùng chung.
7. Bạn sẽ theo dõi những chỉ số nào để phát hiện vấn đề trong IDP, chẳng hạn tỷ lệ request bị gửi lặp, tỷ lệ cấp phát một phần, số tài nguyên mồ côi và thời gian cleanup?

Một thiết kế IDP đáng tin cậy cần cho người dùng biết yêu cầu nào đã được tiếp nhận, tài nguyên nào đã được tạo và hệ thống sẽ xử lý phần việc còn lại ra sao. Kết quả của bài lab là bộ bằng chứng cho thấy luồng tạo dịch vụ có thể chịu được gửi lặp, biểu diễn lỗi một phần trung thực và dọn tài nguyên trong phạm vi đã xác minh.
