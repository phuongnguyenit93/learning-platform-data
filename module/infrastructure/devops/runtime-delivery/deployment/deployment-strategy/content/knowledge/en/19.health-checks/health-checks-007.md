# Kiểm tra các đường đi quan trọng bằng yêu cầu tổng hợp

## 1. Vì sao cần kiểm tra cả hành trình nghiệp vụ?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Khi phát hành phiên bản mới, một Pod có thể ở trạng thái Ready và endpoint `/health` trả HTTP 200 nhưng người dùng vẫn không thể đăng nhập, tìm sản phẩm, tạo đơn hoặc thanh toán.

Health check ở cấp process thường chỉ xác nhận ứng dụng còn chạy. Readiness có thể xác nhận Pod đủ điều kiện nhận traffic. Nhưng các kiểm tra này chưa chắc phát hiện lỗi cấu hình ở một route quan trọng, lỗi xác thực với identity provider, lỗi truy vấn database, cache sai format hoặc payment provider không phản hồi.

**Synthetic request (yêu cầu tổng hợp)** là request do hệ thống giám sát chủ động tạo ra theo lịch hoặc theo sự kiện để mô phỏng một hành động quan trọng của người dùng hay một hợp đồng giữa các service. Thay vì chờ người dùng báo lỗi, synthetic monitoring chủ động kiểm tra đường đi từ điểm quan sát đến ứng dụng và các dependency cần thiết.

Ví dụ, một synthetic journey có thể đăng nhập bằng tài khoản kiểm thử, mở trang checkout, tạo một đơn hàng sandbox, xác nhận trạng thái và dọn dữ liệu thử. Kết quả cho biết luồng đó có hoạt động từ đầu đến cuối hay không, thời gian phản hồi bao lâu và bước nào thất bại.

Sau bài học, bạn có thể:

- Phân biệt health endpoint, Kubernetes probe và synthetic transaction.
- Chọn các đường đi nghiệp vụ quan trọng để kiểm tra.
- Thiết kế request tổng hợp có dữ liệu cô lập, an toàn và có thể dọn dẹp.
- Đo thời gian, tỷ lệ thành công và lỗi theo từng bước của journey.
- Dùng synthetic checks để xác minh release, Canary và dependency.
- Đặt cảnh báo, xử lý false positive và đưa kết quả vào quyết định promote/rollback.

## 2. Health endpoint, probe và synthetic request khác nhau thế nào?

Ba cơ chế có mục tiêu khác nhau và nên bổ sung cho nhau.

| Cơ chế | Kiểm tra điều gì? | Ai gọi? | Hành động/kết quả |
| --- | --- | --- | --- |
| Liveness probe | Process có cần được khởi động lại không? | Kubelet hoặc platform runtime | Restart container khi probe thất bại liên tiếp theo cấu hình |
| Readiness probe | Instance có sẵn sàng nhận traffic không? | Kubelet hoặc platform runtime | Loại Pod khỏi endpoint phục vụ khi chưa Ready |
| Startup probe | Ứng dụng đã khởi động đủ để bắt đầu liveness/readiness chưa? | Kubelet | Cho phép startup chậm mà không bị liveness restart quá sớm |
| Health endpoint | Một trạng thái kỹ thuật được ứng dụng công bố | Load balancer, orchestrator hoặc monitor | Trả trạng thái health theo thiết kế endpoint |
| Synthetic request | Một hành trình hoặc hợp đồng thực tế có hoạt động không? | Synthetic monitor/CI/CD/release controller | Ghi nhận kết quả, latency, lỗi và cảnh báo; có thể làm release gate |

Ví dụ `/health/live` chỉ trả thành công nếu process còn hoạt động. `/ready` có thể kiểm tra cấu hình đã nạp và connection pool đã khởi tạo. Synthetic check có thể gọi `POST /login`, `GET /catalog`, `POST /checkout` qua một tài khoản thử nghiệm và xác minh kết quả cuối.

Không nên biến liveness probe thành một bài kiểm tra toàn bộ database, payment provider và dịch vụ ngoài. Nếu dependency tạm thời chậm, mọi Pod có thể bị restart đồng loạt dù process vẫn khỏe; điều đó có thể làm sự cố nghiêm trọng hơn. Hãy chọn nội dung probe theo mục đích và phạm vi tác động.

## 3. Chọn các đường đi quan trọng cần kiểm tra

Không cần tạo synthetic request cho mọi endpoint. Bắt đầu từ các hành trình có tác động lớn đến người dùng, doanh thu, dữ liệu hoặc khả năng vận hành.

Ví dụ với một nền tảng thương mại điện tử:

| Journey | Các bước chính | Điều cần xác minh |
| --- | --- | --- |
| Đăng nhập | Lấy trang đăng nhập → xác thực → nhận session/token → truy cập tài nguyên được bảo vệ | Authentication, session, quyền và thời gian phản hồi |
| Tìm kiếm | Gửi từ khóa → truy vấn search → nhận kết quả | Search index, API, latency và schema response |
| Xem sản phẩm | Mở chi tiết → lấy giá/tồn kho → hiển thị dữ liệu | Database/cache, giá trị và tính nhất quán |
| Tạo giỏ hàng | Tạo hoặc cập nhật cart → đọc lại cart | Session, cache, database và idempotency |
| Checkout | Tính phí → tạo order sandbox → xác nhận trạng thái | Tính toán nghiệp vụ, database, queue và payment sandbox |
| Đối tác webhook | Gửi callback test → nhận acknowledgment → xác minh event | Signature, routing, queue và xử lý bất đồng bộ |
| Tác vụ nền | Tạo job thử → worker xử lý → kiểm tra kết quả | Queue, worker, retry, DLQ và trạng thái job |

Ưu tiên các luồng theo:

- Mức độ ảnh hưởng nếu bị lỗi.
- Số lượng người dùng hoặc tenant phụ thuộc.
- Khả năng phát hiện lỗi bằng metric thụ động.
- Độ phức tạp của dependency và tích hợp.
- Khả năng chạy kiểm tra an toàn, không tạo side effect thật.
- Thời gian tối đa có thể chấp nhận trước khi phát hiện sự cố.

Một journey tốt có phạm vi vừa đủ để phát hiện lỗi có ý nghĩa và chỉ rõ bước hỏng. Nếu một synthetic test thực hiện 30 thao tác không liên quan, khi thất bại sẽ khó xác định nguyên nhân và có thể tạo tải lớn không cần thiết.

## 4. Phân loại synthetic checks

### 4.1. Availability check

Kiểm tra một endpoint hoặc dịch vụ có thể truy cập và trả response hợp lệ không. Ví dụ gọi `/ready` hoặc một API read-only nhẹ. Đây là kiểm tra nhanh, tần suất cao, nhưng phạm vi xác minh hẹp.

### 4.2. API contract check

Gửi request với payload xác định và kiểm tra status, header, schema cùng các field quan trọng. Ví dụ kiểm tra `GET /api/catalog/health-item` trả đúng ID, currency và cấu trúc response. Nó giúp phát hiện lỗi contract sau deploy.

### 4.3. End-to-end synthetic transaction

Thực hiện chuỗi thao tác gần với người dùng thật, bao gồm xác thực, đọc và ghi dữ liệu thử, sau đó kiểm tra kết quả cuối. Loại này có độ bao phủ cao hơn nhưng tốn tài nguyên và cần kiểm soát side effect.

### 4.4. Dependency check

Kiểm tra một dependency quan trọng qua đúng đường tích hợp mà ứng dụng sử dụng. Ví dụ gọi identity provider sandbox, truy vấn database qua service API hoặc gửi message tới queue kiểm thử rồi xác nhận consumer xử lý.

Không nên chỉ kiểm tra TCP port mở rồi kết luận dependency hoạt động. Một port có thể mở trong khi authentication, schema hoặc nghiệp vụ đã hỏng.

### 4.5. Regional / external vantage check

Chạy synthetic monitor từ nhiều vùng mạng hoặc vị trí bên ngoài cluster để kiểm tra DNS, TLS, CDN, Gateway, WAF và routing công khai. Kiểm tra nội bộ trong cluster không phát hiện được mọi lỗi ở đường vào từ Internet.

### 4.6. Release-specific check

Gắn request tổng hợp với phiên bản hoặc cohort cụ thể để xác nhận Canary/Blue-Green. Cần biết monitor đang tới v1 hay v2; nếu request luôn được route về v1, một kết quả xanh không chứng minh v2 khỏe.

## 5. Thiết kế một synthetic journey có thể tin cậy

Một journey cần định nghĩa rõ mục tiêu, đầu vào, bước thực hiện, điều kiện thành công và cách dọn dữ liệu.

### 5.1. Đặc tả trước khi viết script

Ghi lại:

- Tên journey và nghiệp vụ được kiểm tra.
- Môi trường, region, tenant và release/version cần kiểm tra.
- Tài khoản/credential synthetic được phép sử dụng.
- Request sequence, timeout và retry policy.
- Điều kiện thành công cho từng bước và kết quả cuối.
- Dữ liệu tạo ra, nơi lưu và cách cleanup.
- Dependency ngoài được dùng thật, sandbox hay mock.
- Tần suất chạy, người sở hữu và cảnh báo.
- Những giới hạn của journey: không kiểm tra gì và có thể bỏ sót trường hợp nào.

### 5.2. Dùng dữ liệu kiểm thử có định danh riêng

Mỗi lần chạy nên tạo dữ liệu có thể nhận diện bằng `synthetic_run_id` hoặc operation ID. Ví dụ tên đơn hàng có prefix `SYNTH-`, tenant riêng hoặc metadata `source=synthetic`. Dữ liệu phải được phân biệt với giao dịch thật trong dashboard, báo cáo và quy trình đối soát.

Không dùng tài khoản khách hàng thật hoặc tạo giao dịch tài chính thật để kiểm tra định kỳ. Với payment, email, SMS, webhook và shipping, dùng sandbox provider hoặc chế độ test được nhà cung cấp hỗ trợ.

### 5.3. Thiết kế cleanup

Nếu journey tạo user, cart, order, job hoặc message, phải có bước dọn dẹp hoặc retention policy. Cleanup nên:

- Có thể chạy lại an toàn.
- Chỉ xóa dữ liệu thuộc đúng `synthetic_run_id`.
- Không phụ thuộc vào việc mọi bước trước đó đều thành công.
- Có timeout và log nếu cleanup thất bại.
- Không xóa dữ liệu trước khi bước xác minh cuối hoàn tất.

Nếu không thể xóa giao dịch thử, dùng namespace/tenant sandbox riêng và retention có kiểm soát. Tránh tạo dữ liệu rác trong production rồi để mặc định tồn tại mãi.

## 6. Ví dụ: kiểm tra journey checkout tổng hợp

Một checkout synthetic có thể gồm:

1. Xác thực bằng tài khoản synthetic.
2. Lấy sản phẩm kiểm thử đã được cấu hình sẵn.
3. Thêm sản phẩm vào cart.
4. Yêu cầu tính phí vận chuyển và thuế.
5. Tạo order trong tenant sandbox hoặc chế độ synthetic.
6. Xác minh order có trạng thái dự kiến.
7. Kiểm tra event/job liên quan đã được xử lý.
8. Dọn cart/order hoặc đánh dấu record để cleanup theo retention.

Điều kiện thành công không chỉ là HTTP 200. Cần kiểm tra order ID tồn tại, currency đúng, tổng tiền đúng theo fixture, trạng thái hợp lệ và không phát sinh payment thật.

Ví dụ pseudocode minh họa:

```typescript
async function runCheckoutSynthetic() {
  const runId = crypto.randomUUID();
  let orderId: string | undefined;

  try {
    const token = await loginSyntheticUser();
    const product = await getSyntheticProduct(token);
    const quote = await calculateShipping(token, product.id);

    const order = await createSyntheticOrder(token, {
      productId: product.id,
      shippingQuoteId: quote.id,
      metadata: { syntheticRunId: runId },
    });
    orderId = order.id;

    const persisted = await getOrder(token, order.id);
    assert(persisted.id === order.id);
    assert(persisted.total === quote.expectedOrderTotal);
    assert(persisted.paymentMode === "sandbox");

    return { runId, orderId, result: "passed" };
  } finally {
    await cleanupSyntheticData({ runId, orderId });
  }
}
```

Đây là pseudocode, không phải SDK thực tế. Trong code thật, `finally` cần có timeout và không được che mất lỗi chính nếu cleanup cũng thất bại. Lưu cả lỗi journey và lỗi cleanup dưới cùng run ID để điều tra.

## 7. Synthetic request trong production và trong staging

Không phải mọi bài kiểm tra đều cần chạy trong production. Chọn môi trường dựa trên điều cần xác minh.

| Môi trường | Phù hợp để kiểm tra | Giới hạn |
| --- | --- | --- |
| Local/CI | Contract, logic, fixture và lỗi xác định | Không đại diện routing, DNS, TLS và dependency production |
| Staging/pre-production | Tích hợp, migration rehearsal, journey đầy đủ | Cấu hình và tải có thể khác production |
| Production read-only | DNS, TLS, auth, API read path và dữ liệu công khai | Không kiểm tra được đầy đủ write path |
| Production với synthetic tenant | Journey ghi dữ liệu thử có kiểm soát | Cần cô lập tenant, cleanup, quyền và phân biệt báo cáo |
| Provider sandbox | Payment/email/webhook tích hợp thử | Không chứng minh hoàn toàn trạng thái provider production |

Production synthetic có giá trị vì nó kiểm tra đúng đường đi, cấu hình và dependency đang phục vụ người dùng. Tuy nhiên, chỉ chạy thao tác được phê duyệt, dùng dữ liệu riêng và bảo vệ khỏi side effect thật. Nếu không thể bảo đảm, chạy trong staging hoặc sandbox.

## 8. Readiness và synthetic check cho rollout

Trong deployment, readiness và synthetic check nên được đặt ở những tầng khác nhau.

- Readiness probe phải nhanh, ổn định và phản ánh Pod có thể nhận request hay chưa.
- Synthetic journey có thể chạy từ monitor bên ngoài hoặc pipeline, kiểm tra đường đi hoàn chỉnh theo lịch hoặc sau mỗi release.
- Release gate sử dụng kết quả synthetic theo đúng version/cohort, không chỉ lấy trạng thái tổng.
- Lỗi dependency dùng chung cần được phân biệt với lỗi riêng của v2 để tránh rollback nhầm hoặc tiếp tục rollout sai.

Không nên chạy một journey checkout tốn nhiều giây ở mỗi lần readiness probe của mọi Pod. Khi scale lên 100 Pod, số transaction tổng hợp có thể tăng đột biến và gây tải cho chính hệ thống cần kiểm tra.

### 8.1. Kiểm tra sau deploy

Sau khi deploy v2:

1. Xác nhận Pod startup/readiness đạt.
2. Gọi endpoint/version metadata để xác nhận request tới đúng v2.
3. Chạy synthetic read-only hoặc journey an toàn trong cohort thử.
4. Đối chiếu latency, status, response body và dependency.
5. So sánh v2 với baseline v1 trong cùng cửa sổ.
6. Chỉ promote Canary khi release guardrail và synthetic journey bắt buộc đều đạt.

Nếu monitor được route ngẫu nhiên, cần gắn version vào response/log hoặc dùng endpoint nội bộ có định tuyến xác định. Đừng giả định request tổng hợp đã tới v2 chỉ vì nó được gửi sau thời điểm deploy.

## 9. Thiết kế health endpoint và Kubernetes probes

Kubernetes cung cấp startup, liveness và readiness probe. Chúng là tín hiệu cho kubelet, không thay thế synthetic monitoring.

Ví dụ cấu hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v42
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v42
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
```

Đây là ví dụ cấu hình; điều chỉnh threshold và endpoint theo ứng dụng. `/health/live` không nên thất bại chỉ vì database tạm thời chậm nếu restart không thể sửa nguyên nhân. `/health/ready` có thể kiểm tra ứng dụng đã nạp cấu hình và có khả năng phục vụ request. Nếu readiness phụ thuộc tất cả dịch vụ ngoài, outage của một dependency có thể loại toàn bộ Pod khỏi Service; cần chọn policy theo khả năng degrade của ứng dụng.

### 9.1. Health endpoint nên trả gì?

Có thể trả trạng thái và thông tin tối thiểu:

```json
{
  "status": "ready",
  "service": "checkout",
  "version": "v42"
}
```

Không trả secret, connection string, stack trace, nội dung exception hoặc thông tin nội bộ nhạy cảm. Endpoint public nên tối giản; diagnostic chi tiết cần authentication và phân quyền.

## 10. Tần suất, timeout và retry của synthetic monitor

Tần suất chạy phải cân bằng giữa thời gian phát hiện và tải do chính monitor tạo ra.

| Loại check | Tần suất tham khảo | Timeout tham khảo | Ghi chú |
| --- | --- | --- | --- |
| Availability nhẹ | 15–60 giây | 1–3 giây | Có thể chạy từ nhiều vùng |
| API contract read-only | 1–5 phút | 3–10 giây | Dùng fixture ổn định |
| Critical journey | 5–15 phút | Theo SLA từng bước | Tạo dữ liệu synthetic và cleanup |
| Release smoke | Sau mỗi deploy/canary stage | Theo journey | Chạy có chủ đích, gắn release ID |
| Background job journey | Theo chu kỳ job | Theo SLA xử lý | Xác minh job thực sự hoàn tất |

Đây là mốc tham khảo, không phải chuẩn bắt buộc. Với dịch vụ critical, có thể cần tần suất cao hơn; với thao tác ghi tốn kém, cần giảm tần suất và dùng check nhẹ hơn.

### 10.1. Chọn timeout theo từng bước

Đặt timeout riêng cho DNS, connect, TLS, request và toàn journey nếu công cụ hỗ trợ. Tổng thời gian phải đủ cho SLA nhưng không để một monitor treo quá lâu. Nếu retry, phải giới hạn số lần và dùng backoff; retry quá nhiều có thể biến một lỗi đơn lẻ thành tải tăng đột biến.

### 10.2. Phân biệt một lỗi và outage thực sự

Không nhất thiết rollback production chỉ vì một synthetic request đơn lẻ thất bại do mạng của monitor. Có thể dùng nhiều vantage point, consecutive failures, tỷ lệ lỗi và đối chiếu metric thụ động. Tuy nhiên, lỗi critical như tạo sai số tiền, quyền truy cập sai hoặc duplicate transaction phải kích hoạt quy trình dừng ngay khi được xác minh, không chờ đủ chu kỳ để đạt ngưỡng thống kê.

## 11. Theo dõi kết quả và phân tích theo từng bước

Một synthetic journey nên tạo kết quả có cấu trúc:

| Trường | Ý nghĩa |
| --- | --- |
| `synthetic_check_id` | Tên bài kiểm tra ổn định |
| `synthetic_run_id` | Định danh một lần chạy |
| `environment` | Production/staging/sandbox |
| `region` / `vantage` | Điểm xuất phát của monitor |
| `release_version` | Phiên bản thực sự nhận request |
| `step` | Bước trong journey |
| `started_at` / `duration_ms` | Thời điểm và thời lượng |
| `result` | Pass/fail/skipped/inconclusive |
| `error_class` | Nhóm lỗi đã chuẩn hóa |
| `dependency` | Service/dependency liên quan |
| `cleanup_result` | Kết quả dọn dữ liệu thử |

Metric hữu ích:

- Synthetic success rate theo journey, step, region và release.
- Latency p50/p95/p99 của từng bước và toàn journey.
- Tỷ lệ cleanup failure và dữ liệu thử còn tồn.
- Số lần monitor retry, timeout và kết quả không xác định.
- Tỷ lệ lỗi theo v1/v2 và theo dependency.

Không dùng `synthetic_run_id` làm metric label vì mỗi lần chạy tạo một giá trị mới, gây cardinality cao. ID này phù hợp cho log/trace. Metric nên dùng label có tập giá trị giới hạn như `check_name`, `region`, `version`, `step` và `result`.

## 12. Cảnh báo và xử lý false positive

Synthetic monitor có thể thất bại do lỗi hệ thống hoặc do chính monitor. Cần phân loại trước khi tạo incident hoặc dừng release.

| Dấu hiệu | Khả năng | Cách xác minh |
| --- | --- | --- |
| Nhiều region cùng fail | Sự cố service/dependency hoặc release | Đối chiếu server metrics, logs và release version |
| Chỉ một region fail | DNS, network, routing hoặc vantage agent | Chạy từ vantage khác và kiểm tra đường mạng |
| Chỉ v2 fail | Lỗi release/config/compatibility | Route trực tiếp tới v2, kiểm tra log/trace và dependency |
| Chỉ cleanup fail | Quyền hoặc endpoint cleanup lỗi | Kiểm tra cleanup credential, policy và dữ liệu tồn |
| Monitor timeout nhưng user traffic bình thường | Timeout monitor quá ngắn hoặc đường monitor khác | So sánh latency, route, TLS và cấu hình monitor |
| Response 200 nhưng assertion fail | Contract hoặc dữ liệu nghiệp vụ sai | Kiểm tra response body và fixture |
| Mọi check cùng fail sau khi credential hết hạn | Secret/credential monitor hết hạn | Kiểm tra rotation và quyền, không sửa ngưỡng để che lỗi |

Thiết kế alert có thể yêu cầu nhiều lần fail liên tiếp hoặc nhiều vantage cùng xác nhận với các lỗi availability thông thường. Nhưng với dữ liệu sai hoặc side effect nghiêm trọng đã được xác minh, phải hành động ngay theo runbook.

## 13. Synthetic check làm release gate cho Canary

Synthetic checks có thể trở thành một trong các điều kiện promote giữa các giai đoạn Canary.

Ví dụ gate cho v2:

| Điều kiện | Tiêu chí minh họa | Quyết định nếu không đạt |
| --- | --- | --- |
| Pod readiness | Tất cả replica cần thiết Ready | Giữ stage, điều tra startup/config |
| API smoke | Route bắt buộc trả response đúng contract | Không tăng traffic |
| Critical journey | Checkout sandbox hoàn tất và dữ liệu đúng | Hold hoặc rollback theo mức độ |
| Latency | p95/p99 trong SLO đã định | Giữ hoặc giảm exposure |
| Error rate | 5xx/timeout dưới guardrail | Dừng promote, rollback nếu vi phạm |
| Dependency | DB/queue/payment sandbox không có lỗi nghiêm trọng | Hold và điều tra dependency |
| Data quality | Không có mismatch/duplicate synthetic transaction | Dừng ngay và kiểm tra side effect |

Các ngưỡng phải được định trước theo SLO và đặc điểm hệ thống. Không lấy một tỷ lệ thành công tổng hợp để bù cho lỗi critical của một journey bắt buộc.

### 13.1. Đảm bảo monitor thực sự kiểm tra Canary

Nếu Gateway phân phối request tổng hợp theo weighted routing, monitor có thể liên tục tới v1 dù Canary v2 đang lỗi. Có một số cách:

- Dùng route hoặc hostname riêng tới v2 trong mạng kiểm thử có kiểm soát.
- Gắn cohort/tenant synthetic vào Canary ring.
- Dùng header đã được xác thực để định tuyến test tới v2.
- Kiểm tra response/log chứa release version và xác nhận đúng version.

Không để client công khai tự gửi header tùy ý để truy cập Canary nội bộ. Route test phải có authentication, network policy và audit.

## 14. An toàn dữ liệu và bảo mật của synthetic monitor

Synthetic monitor có thể nắm credential và tạo dữ liệu trong hệ thống. Cần bảo vệ nó như một workload production.

- Dùng tài khoản riêng có quyền tối thiểu; không dùng tài khoản admin.
- Lưu secret trong secret manager, không hardcode vào script hoặc log.
- Luân chuyển credential và cảnh báo trước khi hết hạn.
- Chỉ cho phép monitor truy cập endpoint cần thiết; giới hạn egress/network.
- Dùng sandbox provider cho payment/email/SMS/webhook.
- Không ghi password, token, cookie, PII hoặc payment data vào trace/log.
- Mask hoặc pseudonymize dữ liệu trong report.
- Gắn nhãn mọi record synthetic để loại khỏi analytics, billing, báo cáo doanh thu và đối soát thật.
- Giới hạn tần suất để tránh tạo tải hoặc chi phí ngoài dự kiến.
- Audit việc thay đổi script, secret, target và lịch chạy.

Synthetic monitor bị chiếm quyền có thể trở thành đường truy cập vào hệ thống. Giữ quyền của nó hẹp và có thể thu hồi nhanh.

## 15. Các lỗi thiết kế thường gặp

**Chỉ kiểm tra `/health` và kết luận nghiệp vụ khỏe.** Endpoint có thể xanh dù checkout hoặc login đã hỏng. Bổ sung journey đại diện.

**Dùng liveness để kiểm tra mọi dependency.** Dependency chậm có thể khiến kubelet restart hàng loạt Pod. Tách liveness, readiness và synthetic monitor.

**Synthetic test tạo payment/email thật.** Dùng sandbox, test mode hoặc tenant cô lập; xác minh side effect bị chặn.

**Monitor luôn đi tới phiên bản stable.** Gắn release version và xác nhận request thực sự tới Canary.

**Không cleanup dữ liệu thử.** Dùng run ID, cleanup idempotent và cảnh báo record synthetic tồn quá hạn.

**Retry quá nhiều khi monitor lỗi.** Giới hạn attempts và backoff; không tạo synthetic storm.

**Dùng ID mỗi lần chạy làm metric label.** Đưa ID vào log/trace, giữ metric labels có cardinality thấp.

**Một monitor ở một vị trí duy nhất.** Bổ sung nhiều vantage khi cần phân biệt lỗi ứng dụng với DNS/network khu vực.

**Không xác minh assertion nghiệp vụ.** HTTP 200 không chứng minh order, amount, permission hoặc trạng thái cuối đúng.

## 16. Bài thực hành: xây synthetic journey cho checkout v2

Một nền tảng thương mại điện tử triển khai `checkout-api` v2 bằng Canary 5%. Pod v2 đều Ready và `/health/ready` trả 200. Tuy nhiên, người dùng báo không thể hoàn tất đơn ở một số region. Hệ thống có database dùng chung, queue xử lý order, payment provider có sandbox và email provider có môi trường test.

Hãy thiết kế synthetic monitoring:

1. Chọn các journey cần kiểm tra trước khi promote Canary.
2. Phân biệt probe nào chạy tại Pod và synthetic nào chạy từ bên ngoài.
3. Thiết kế tài khoản/tenant, product và dữ liệu synthetic có thể nhận diện.
4. Viết các bước checkout và assertion nghiệp vụ cuối.
5. Xác định cách bảo đảm request tới đúng v2.
6. Thiết kế cleanup khi journey thành công hoặc thất bại giữa chừng.
7. Chọn tần suất, timeout, retry và vantage point.
8. Xác định metric/alert và điều kiện hold/rollback.
9. Bảo đảm payment/email không tạo side effect thật.

### Hướng giải quyết tham khảo

Giữ startup/liveness/readiness probe nhẹ tại Pod. Chạy synthetic monitor bên ngoài cluster từ các region quan trọng, dùng tenant riêng và tài khoản quyền tối thiểu. Gắn `synthetic_run_id` vào cart/order/job. Route monitor qua Canary cohort đã xác thực hoặc endpoint test riêng và xác minh response có release version v2.

Journey gồm login, đọc product fixture, thêm cart, tính phí, tạo order ở chế độ synthetic, đọc lại order, đợi event/worker xử lý và xác minh trạng thái cuối. Payment dùng sandbox; email dùng sink/test mailbox; mọi record được gắn nhãn synthetic và cleanup idempotent. Nếu bước giữa thất bại, cleanup vẫn tìm dữ liệu theo run ID.

Chạy availability nhẹ thường xuyên hơn journey ghi dữ liệu. Ví dụ journey đầy đủ mỗi 5 phút và smoke ngay sau mỗi stage; timeout từng bước theo SLA, retry tối đa có giới hạn. Theo dõi success rate, p95/p99, lỗi theo region/version, queue lag và cleanup failures. Nếu v2 chỉ fail ở một region, điều tra DNS/routing/dependency vùng; nếu journey xác minh sai trạng thái order hoặc tạo duplicate, dừng promote ngay và thực hiện runbook.

## 17. Checklist trước khi đưa synthetic checks vào release

### Phạm vi và hành trình

- [ ] Đã chọn journey quan trọng theo mức ảnh hưởng nghiệp vụ.
- [ ] Mỗi journey có mục tiêu, các bước và assertion cuối rõ ràng.
- [ ] Có phân biệt availability, API contract, end-to-end và dependency checks.
- [ ] Đã xác định điều monitor không kiểm tra được.

### Dữ liệu và bảo mật

- [ ] Có tài khoản/tenant synthetic với quyền tối thiểu.
- [ ] Có `synthetic_run_id` hoặc định danh dữ liệu thử.
- [ ] Payment/email/SMS/webhook dùng sandbox hoặc test mode.
- [ ] Cleanup idempotent, có timeout và được quan sát.
- [ ] Secret được quản lý/rotation; log không chứa dữ liệu nhạy cảm.
- [ ] Dữ liệu synthetic không đi vào báo cáo nghiệp vụ thật.

### Vận hành và release gate

- [ ] Probe startup/liveness/readiness có mục đích và phạm vi phù hợp.
- [ ] Synthetic request xác minh đúng release/version cần kiểm tra.
- [ ] Có timeout, retry, backoff và tần suất không tạo tải quá mức.
- [ ] Có nhiều vantage khi cần phân biệt lỗi khu vực.
- [ ] Dashboard tách journey, step, region, version và cleanup result.
- [ ] Alert xử lý false positive nhưng không trì hoãn hành động với lỗi critical đã xác minh.
- [ ] Điều kiện promote/hold/rollback được định nghĩa trước.

## 18. Nguyên tắc vận hành cần nhớ

Health endpoint và Kubernetes probe cho biết process hoặc Pod có đủ điều kiện hoạt động theo tiêu chí kỹ thuật hay không. Synthetic request kiểm tra một đường đi quan trọng từ góc nhìn của client hoặc hệ thống tích hợp. Cả hai cần phối hợp: probe nhẹ và ổn định ở tầng Pod; synthetic journey có kiểm soát ở tầng nghiệp vụ và release.

Một synthetic check đáng tin phải tới đúng phiên bản, dùng dữ liệu riêng, xác minh kết quả cuối thay vì chỉ HTTP status, bảo vệ dependency khỏi side effect thật và dọn dữ liệu sau khi chạy. Khi đưa vào Canary gate, kết hợp kết quả synthetic với metric vận hành, dữ liệu nghiệp vụ và quan sát theo region/version. Chỉ promote khi bằng chứng hợp lệ; nếu monitor không đáng tin hoặc journey chưa đủ mẫu, giữ stage và điều tra thay vì coi thiếu dữ liệu là trạng thái khỏe.
