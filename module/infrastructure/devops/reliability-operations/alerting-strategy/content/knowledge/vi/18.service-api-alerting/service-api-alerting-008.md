# Cảnh báo sai kết quả dù mã phản hồi vẫn thành công

Một API có thể trả về HTTP `200 OK` hoặc `201 Created` nhưng vẫn không hoàn thành đúng nghiệp vụ. Endpoint tìm kiếm trả về danh sách rỗng dù dữ liệu tồn tại; API tính giá trả về số tiền sai; thao tác cập nhật trả `200` nhưng bản ghi không đổi; hoặc dịch vụ đọc dữ liệu cũ từ cache sau khi người dùng vừa cập nhật. Ở góc nhìn HTTP, request có vẻ thành công. Ở góc nhìn người dùng, kết quả vẫn sai.

Nếu chỉ dùng tỷ lệ HTTP 5xx để đo sức khỏe API, những lỗi này có thể không bao giờ tạo cảnh báo. Trong `DEVOPS_ALERTING_STRATEGY`, cần đo cả tính đúng đắn của kết quả nghiệp vụ và tính sẵn sàng của endpoint. Bài học này trình bày cách định nghĩa tín hiệu semantic correctness, kiểm tra invariant, dùng synthetic transaction và đối soát dữ liệu, xây metric có cardinality kiểm soát, rồi tạo cảnh báo giúp đội trực phát hiện lỗi “thành công giả”.

## 1. Phân biệt thành công ở tầng giao thức và thành công nghiệp vụ

HTTP status code mô tả kết quả xử lý ở tầng giao thức và ý nghĩa của phương thức/endpoint. Nó không tự chứng minh nội dung trả về đúng với yêu cầu nghiệp vụ.

Ví dụ:

| Phản hồi | Có thể đúng về HTTP | Vẫn có thể sai về nghiệp vụ |
|---|---|---|
| `200 OK` với JSON hợp lệ | Server đã xử lý request và trả representation | Giá, số dư hoặc trạng thái đơn hàng trong JSON sai |
| `201 Created` | Một resource được tạo theo hợp đồng endpoint | Resource được tạo với owner hoặc thuộc tính sai |
| `202 Accepted` | Yêu cầu đã được chấp nhận để xử lý bất đồng bộ | Job phía sau thất bại, bị kẹt hoặc tạo kết quả sai |
| `204 No Content` | Thao tác thành công và không có response body theo thiết kế | Dữ liệu không được cập nhật như cam kết |
| `206 Partial Content` | Trả một phần representation theo range request | Phạm vi hoặc nội dung chunk không đúng với yêu cầu |

Không nên kết luận mọi response 2xx đều phải có body hoặc mọi endpoint phải hoàn tất công việc đồng bộ. Hãy đối chiếu với contract của từng API. Ví dụ `202` thường chỉ xác nhận tiếp nhận công việc; cần theo dõi trạng thái job hoặc kết quả cuối cùng qua một tín hiệu khác.

Nên phân biệt ít nhất ba kết quả:

- **Transport/protocol success:** request được xử lý và trả status code theo hợp đồng HTTP.
- **Contract success:** response đúng schema, kiểu dữ liệu, trường bắt buộc và quy tắc tương thích API.
- **Business success:** kết quả thỏa điều kiện nghiệp vụ mà người dùng mong đợi.

Một request chỉ thực sự thành công đối với người dùng khi đáp ứng điều kiện phù hợp ở cả các tầng liên quan.

## 2. Xác định loại “sai kết quả” cần phát hiện

Trước khi instrument hoặc viết alert, hãy phân loại lỗi theo cách người dùng và hệ thống nhận biết được:

| Nhóm lỗi | Ví dụ | Tín hiệu có thể quan sát |
|---|---|---|
| Sai giá trị | Tổng tiền, thuế, tỷ giá hoặc số dư sai | So sánh với invariant hoặc nguồn dữ liệu chuẩn |
| Thiếu dữ liệu | Response thiếu item, field hoặc bản ghi cần có | Contract validation, expected count hoặc completeness check |
| Dữ liệu cũ | Cache hoặc replica trả phiên bản cũ | Version, freshness timestamp, read-after-write check |
| Sai trạng thái | Đơn hàng báo `paid` khi thanh toán chưa hoàn tất | State transition invariant và đối soát dependency |
| Sai quan hệ | Resource gắn nhầm tenant, user hoặc account | Authorization/ownership invariant |
| Sai thứ tự hoặc trùng lặp | Event xử lý hai lần hoặc bỏ qua bước trung gian | Idempotency key, sequence và reconciliation |
| Sai kết quả tính toán | Tính phí, điểm, tồn kho hoặc hạn mức sai | Đối chiếu với phép tính độc lập hoặc rule nghiệp vụ |
| Hoàn tất giả | API trả thành công nhưng side effect chưa xảy ra | Read-after-write, job completion hoặc downstream confirmation |

Phân loại giúp chọn tín hiệu đúng. Không phải lỗi nào cũng nên phát hiện bằng cách so sánh response body trong từng request. Một số lỗi cần kiểm tra bất biến trong database, một số cần synthetic transaction, và một số chỉ xuất hiện khi đối soát nhiều hệ thống.

## 3. Định nghĩa semantic correctness SLI

Một semantic correctness SLI đo tỷ lệ thao tác nghiệp vụ trả kết quả đúng theo contract và invariant đã xác định.

Ví dụ:

\[
\text{Correctness ratio} = \frac{\text{Số thao tác được xác minh đúng}}{\text{Tổng thao tác được xác minh}}
\]

Với API catalog, một thao tác `get_product` có thể được xem là đúng khi:

- Response schema hợp lệ.
- Product ID khớp yêu cầu.
- Product tồn tại và thuộc đúng catalog/tenant.
- Giá và currency khớp nguồn dữ liệu chuẩn tại thời điểm được phép quan sát.
- Các trường bắt buộc không bị thiếu.

Không phải mọi request đều có thể được xác minh đầy đủ ngay lập tức. Với thao tác bất đồng bộ hoặc dữ liệu eventual consistency, hãy định nghĩa cửa sổ chờ và trạng thái trung gian. Ví dụ, `202 Accepted` chỉ là acceptance SLI; business completion SLI được đo sau khi job hoàn tất hoặc hết thời hạn xử lý mục tiêu.

Một SLI tốt cần ghi rõ:

1. Đối tượng được đo: request, transaction, job, record hay user journey.
2. Điều kiện được xem là đúng.
3. Nguồn dữ liệu để xác minh.
4. Thời điểm và cửa sổ xác minh.
5. Cách xử lý trường hợp không thể xác minh hoặc thiếu telemetry.
6. Phạm vi loại trừ đã được phê duyệt, ví dụ request test hoặc thao tác bị hủy hợp lệ.

Đừng định nghĩa correctness đơn giản là “response có JSON” hoặc “status nằm trong 2xx”. Những điều kiện đó chỉ kiểm tra một phần contract.

## 4. Chọn invariant nghiệp vụ có thể kiểm tra

Invariant là điều kiện phải luôn đúng nếu hệ thống hoạt động chính xác. Chúng có thể được kiểm tra tại request path, background validator hoặc job đối soát.

Ví dụ invariant:

- Tổng tiền đơn hàng bằng tổng dòng hàng, thuế, phí và chiết khấu theo quy tắc làm tròn đã công bố.
- Số dư không âm nếu sản phẩm không cho phép overdraft.
- Một payment capture không vượt quá số tiền được authorize.
- Resource trả về phải thuộc tenant được xác thực.
- Một order chỉ chuyển sang `shipped` sau khi thỏa điều kiện fulfillment.
- Tổng số item trong response phải khớp pagination metadata và filter semantics.
- Bản ghi đọc lại sau write phải có version ít nhất bằng version vừa ghi trong thời hạn consistency đã cam kết.

Ví dụ kiểm tra tổng tiền:

```text
expected_total = round(
  sum(line.quantity * line.unit_price)
  + tax
  + shipping_fee
  - discount,
  currency_precision
)

assert response.total == expected_total
```

Đây là pseudocode; công thức thực tế cần tuân thủ quy tắc thuế, tiền tệ, thứ tự làm tròn và nghiệp vụ của sản phẩm. Không dùng một phép tính “độc lập” nếu nó tái sử dụng chính logic lỗi ở code path chính, vì hai phía có thể cùng sai theo một cách.

Với mỗi invariant, xác định nơi kiểm tra phù hợp. Kiểm tra đồng bộ có thể phát hiện lỗi sớm nhưng tăng latency; kiểm tra bất đồng bộ giảm ảnh hưởng request nhưng có thể phát hiện muộn. Lỗi có rủi ro an toàn dữ liệu hoặc giao dịch tài chính thường cần kiểm tra ngay hoặc chặn side effect; dashboard đối soát sau đó không đủ để bảo vệ người dùng.

## 5. Instrument kết quả nghiệp vụ bằng metric có cardinality giới hạn

Ứng dụng có thể phát counter riêng cho các thao tác đã được xác minh:

```text
api_business_operations_total{
  service="catalog",
  operation="get_product",
  result="incorrect",
  reason="wrong_price"
} 1
```

Các label `service`, `operation`, `result` và `reason` cần có tập giá trị hữu hạn, được chuẩn hóa. Ví dụ `reason` có thể gồm `schema_invalid`, `wrong_entity`, `stale_data`, `invariant_violation`, `missing_field` và `other`.

Không đưa `product_id`, `user_id`, `order_id`, request ID, giá trị sai thực tế hoặc nội dung exception tự do vào metric labels. Các giá trị đó có cardinality cao hoặc có thể chứa dữ liệu nhạy cảm; hãy lưu trong log/trace có kiểm soát truy cập.

Một bộ metric có thể gồm:

```text
api_requests_total{service,operation,http_status_class}
api_business_operations_total{service,operation,result,reason}
api_semantic_validation_duration_seconds_bucket{service,operation,le}
api_synthetic_transaction_success{service,journey,region}
api_data_freshness_timestamp_seconds{service,dataset,region}
```

Tên metric là ví dụ. Cần định nghĩa rõ counter nào tăng cho mọi thao tác, counter nào chỉ tăng sau khi có kết quả xác minh. Nếu chỉ tăng `api_business_operations_total` khi validator hoàn thành, hãy theo dõi riêng số thao tác chưa được xác minh hoặc validator không chạy; nếu không, mẫu số có thể thiếu và correctness ratio trông tốt giả tạo.

## 6. Tính tỷ lệ sai kết quả theo thao tác

Giả sử `api_business_operations_total` tăng đúng một lần cho mỗi thao tác đã xác minh và `result` là `correct` hoặc `incorrect`. Tỷ lệ sai trong 5 phút theo service và operation có thể tính:

```promql
sum by (service, operation) (
  rate(api_business_operations_total{result="incorrect"}[5m])
)
/
clamp_min(
  sum by (service, operation) (
    rate(api_business_operations_total[5m])
  ),
  0.000001
)
```

Mẫu số phải gồm mọi kết quả được xác minh, không chỉ kết quả đúng. Nếu metric chỉ ghi nhận lỗi, cần một counter tổng riêng để tính tỷ lệ.

Với traffic thấp, một lỗi đơn lẻ có thể tạo tỷ lệ rất cao. Có thể kết hợp điều kiện số lượng thao tác tối thiểu:

```promql
(
  sum by (service, operation) (
    rate(api_business_operations_total{result="incorrect"}[5m])
  )
  /
  clamp_min(
    sum by (service, operation) (
      rate(api_business_operations_total[5m])
    ),
    0.000001
  )
) > 0.005
and on (service, operation)
sum by (service, operation) (
  rate(api_business_operations_total[5m])
) > 1
```

Trong ví dụ, alert chỉ xét nhóm có trên 1 thao tác được xác minh mỗi giây và tỷ lệ sai vượt 0,5%. Đây là ngưỡng minh họa, không phải chuẩn chung. Luồng ít traffic nhưng quan trọng nên có synthetic transaction hoặc ngưỡng số lỗi tuyệt đối riêng; volume guard không được làm mất tín hiệu của giao dịch thiết yếu.

## 7. Cảnh báo khi HTTP 2xx nhưng semantic correctness suy giảm

Một cảnh báo nên chỉ rõ loại sai kết quả và phạm vi ảnh hưởng. Ví dụ Prometheus rule:

```yaml
groups:
  - name: api-semantic-correctness
    rules:
      - alert: ApiSemanticIncorrectResultRateHigh
        expr: |
          (
            sum by (service, operation) (
              rate(api_business_operations_total{result="incorrect"}[5m])
            )
            /
            clamp_min(
              sum by (service, operation) (
                rate(api_business_operations_total[5m])
              ),
              0.000001
            )
          ) > 0.005
          and on (service, operation)
          sum by (service, operation) (
            rate(api_business_operations_total[5m])
          ) > 1
        for: 5m
        labels:
          severity: page
          urgency: immediate
          team: catalog
          signal_type: semantic_correctness
        annotations:
          summary: "API trả kết quả nghiệp vụ sai dù request có thể là HTTP 2xx"
          description: "Tỷ lệ kết quả sai của {{ $labels.service }}/{{ $labels.operation }} vượt 0,5% trong ít nhất 5 phút. Kiểm tra invariant, dữ liệu nguồn và phiên bản triển khai."
          runbook: "/runbooks/catalog/semantic-correctness"
```

Các ngưỡng 0,5%, 1 thao tác/giây và `for: 5m` chỉ để minh họa. Cần hiệu chỉnh theo SLO, mức độ nghiêm trọng và baseline. Nếu sai kết quả có thể gây mất tiền, lộ dữ liệu hoặc làm sai trạng thái giao dịch, một số invariant violation có thể cần page ngay cả khi tỷ lệ thấp. Có thể tạo alert riêng cho các reason có hậu quả nghiêm trọng thay vì dùng một threshold chung.

Không gắn `http_status_class="2xx"` vào mọi semantic error nếu validator có thể kiểm tra các phản hồi khác. Nếu cần so sánh protocol success với business correctness, hãy xuất metric riêng cho HTTP result và metric semantic, sau đó đối chiếu theo service/operation. Tránh ghép hai metric bằng ID request trong Prometheus.

## 8. Synthetic transaction để kiểm tra kết quả từ góc nhìn người dùng

Metric do ứng dụng tự báo có thể cùng chịu ảnh hưởng từ lỗi logic. Synthetic transaction cung cấp một góc nhìn độc lập bằng cách thực hiện một hành trình đại diện với dữ liệu test được kiểm soát.

Ví dụ hành trình catalog:

1. Gửi request lấy một product fixture đã biết.
2. Xác minh response status và schema.
3. So sánh product ID, currency, giá và trạng thái với expected fixture.
4. Kiểm tra dữ liệu không cũ hơn giới hạn freshness.
5. Ghi kết quả thành gauge `api_synthetic_transaction_success` với label giới hạn như `service`, `journey`, `region`.

Ví dụ metric:

```text
api_synthetic_transaction_success{
  service="catalog",
  journey="product_lookup",
  region="ap-southeast-1"
} 0
```

Rule cảnh báo:

```yaml
groups:
  - name: api-synthetic-checks
    rules:
      - alert: ApiSyntheticResultIncorrect
        expr: api_synthetic_transaction_success == 0
        for: 2m
        labels:
          severity: page
          team: catalog
          signal_type: synthetic_correctness
        annotations:
          summary: "Synthetic transaction nhận kết quả sai từ API"
          description: "Hành trình {{ $labels.journey }} tại {{ $labels.region }} không khớp expected result. Xác minh dữ liệu fixture, API và dependency."
          runbook: "/runbooks/catalog/synthetic-result-check"
```

Metric gauge phải được cập nhật định kỳ và có cảnh báo riêng nếu probe mất dữ liệu hoặc không scrape được. `for: 2m` chỉ là ví dụ; nếu một lần sai có hậu quả nghiêm trọng, cần xác minh lại bằng probe độc lập hoặc nhiều lần chạy liên tiếp theo chính sách.

Synthetic test không nên dùng dữ liệu production nhạy cảm hoặc tạo side effect thật. Dùng tenant, account và resource thử nghiệm riêng; dọn dữ liệu theo chính sách và giới hạn quyền của probe.

## 9. Kiểm tra dữ liệu cũ và read-after-write

Một API có thể trả `200 OK` nhưng đọc từ cache hoặc replica chưa đồng bộ. Nếu contract hứa read-your-writes trong một khoảng thời gian, hãy đo khoảng trễ từ lúc ghi thành công đến khi đọc thấy version mới.

Metric timestamp có thể ghi thời điểm cập nhật gần nhất:

```text
api_data_freshness_timestamp_seconds{
  service="orders",
  dataset="order_status",
  region="ap-southeast-1"
} 1796120671
```

Thời gian kể từ lần cập nhật:

```promql
time() - api_data_freshness_timestamp_seconds
```

Có thể cảnh báo nếu freshness vượt ngưỡng đã cam kết:

```yaml
- alert: ApiDataFreshnessTooOld
  expr: time() - api_data_freshness_timestamp_seconds > 300
  for: 2m
  labels:
    severity: warning
    team: orders
  annotations:
    summary: "Dữ liệu API không được cập nhật trong thời gian cho phép"
```

Metric timestamp phải phản ánh thời điểm dữ liệu nguồn được xác nhận cập nhật, không phải thời điểm scrape. Cần có alert cho series biến mất hoặc exporter ngừng hoạt động; biểu thức freshness không thể phát hiện một series hoàn toàn không tồn tại. Với read-after-write, có thể ghi nhận thời gian từ write commit tới lần đọc thấy version tương ứng bằng histogram, không dùng record ID làm label.

Nếu hệ thống cho phép eventual consistency, ngưỡng phải dựa trên cam kết sản phẩm và phân phối độ trễ bình thường. Không page chỉ vì replica chậm vài giây nếu contract cho phép khoảng trễ dài hơn.

## 10. Đối soát bất đồng bộ và kiểm tra kết quả cuối cùng

Một endpoint `202 Accepted` thường xác nhận đã nhận job, không xác nhận job hoàn tất. Cần tách hai SLI:

- **Acceptance:** request được chấp nhận hợp lệ và có operation/job ID.
- **Completion correctness:** job hoàn thành trong thời hạn và tạo kết quả đúng.

Ví dụ với xử lý thanh toán:

1. API nhận yêu cầu và trả `202` cùng operation reference.
2. Worker xử lý job.
3. Kết quả cuối cùng được ghi vào hệ thống giao dịch.
4. Reconciliation kiểm tra số tiền, trạng thái và liên kết với authorization/capture.
5. Metric chỉ ghi nhận complete/correct khi kết quả được xác minh.

Nếu job bị kẹt, thất bại hoặc tạo kết quả sai, cần metric riêng cho `job_completion_total`, `job_age_seconds` hoặc `business_reconciliation_mismatch_total`. Không tính acceptance thành business success.

Đối soát có thể phát hiện lỗi sau khi request đã trả thành công. Hãy phân loại mức độ theo hậu quả và thời gian phát hiện cho phép. Lỗi ảnh hưởng số dư hoặc giao dịch tài chính có thể cần quy trình khẩn cấp và dừng xử lý tiếp; sai lệch báo cáo ít quan trọng hơn có thể tạo ticket có hạn.

## 11. Chọn ngưỡng theo rủi ro nghiệp vụ

Không nên dùng cùng một ngưỡng semantic error cho mọi operation. Hãy xem:

- Hậu quả nếu một kết quả sai được người dùng sử dụng.
- Số lượng thao tác và số người dùng bị ảnh hưởng.
- Khả năng phát hiện lỗi bằng kiểm tra độc lập.
- Thời gian để sửa dữ liệu hoặc đảo ngược side effect.
- SLO và cam kết sản phẩm.
- Tỷ lệ lỗi bình thường của validator, probe và nguồn dữ liệu.

Ví dụ:

| Operation | Sai kết quả | Phản ứng tham khảo |
|---|---|---|
| Hiển thị nội dung đề xuất | Thứ tự gợi ý không tối ưu | Theo dõi hoặc ticket nếu vượt ngưỡng |
| Tìm kiếm sản phẩm | Thiếu một phần kết quả hoặc dữ liệu cũ | Ticket ưu tiên cao hoặc page nếu diện rộng |
| Tính giá/thuế | Tổng tiền sai | Page theo chính sách tài chính; có thể chặn giao dịch |
| Ghi nhận thanh toán | Trạng thái/capture sai | Page ngay và kích hoạt quy trình kiểm soát giao dịch |
| Đọc số dư | Trả số dư không nhất quán | Page theo mức rủi ro và phạm vi ảnh hưởng |

Đây là ví dụ định hướng, không thay thế phân tích rủi ro và chính sách sản phẩm. Một lỗi hiếm nhưng có hậu quả nghiêm trọng có thể cần page ngay cả khi tỷ lệ thấp; một lỗi hiển thị nhỏ có thể phù hợp với ticket.

## 12. Tránh tạo cảnh báo nhiễu từ validator

Validator cũng có thể lỗi, timeout hoặc dùng expected data sai. Hãy giám sát chất lượng chính validator:

- Probe có chạy đúng lịch và có scrape được không?
- Fixture có được cập nhật cùng contract/API version không?
- Nguồn expected value có độc lập với code path đang kiểm tra không?
- Có phân biệt lỗi API với lỗi môi trường test/dependency không?
- Có nhiều probe độc lập xác nhận trước khi page cho lỗi không nghiêm trọng không?
- Có metric về số lần validator bỏ qua hoặc không thể xác minh không?

Không coi “không có mismatch” là “đúng” nếu validator không chạy. Cần trạng thái riêng cho `pass`, `fail` và `unknown/unverified`. Alert cho mất probe hoặc validator failure phải tới owner của hệ thống kiểm tra.

Nếu dùng sampling trên request production, xác định tỷ lệ lấy mẫu và sai số thống kê. Sampling phù hợp để phát hiện xu hướng nhưng không bảo đảm bắt được mọi lỗi hiếm. Với giao dịch quan trọng, hãy kiểm tra đầy đủ hoặc đối soát riêng theo yêu cầu nghiệp vụ.

## 13. Log và trace để điều tra mà không tăng cardinality

Metric nên trả lời “lỗi sai kết quả tăng ở service/operation nào?”. Log và trace giúp trả lời “request cụ thể nào sai và vì sao?”.

Structured log có thể chứa:

```json
{
  "timestamp": "2026-12-01T10:24:31.842Z",
  "service": "catalog",
  "operation": "get_product",
  "result": "incorrect",
  "reason": "wrong_price",
  "request_id": "req-12345",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "expected_version": 42,
  "observed_version": 39
}
```

Đây là dữ liệu ví dụ. Không log toàn bộ response hoặc thông tin cá nhân nếu không cần thiết; che dữ liệu nhạy cảm và giới hạn quyền truy cập. `request_id`, `trace_id`, entity ID và giá trị expected/observed phù hợp hơn trong log/trace có kiểm soát, không phải metric labels.

Alert annotation nên liên kết tới dashboard và truy vấn log đã lọc theo service, operation, region và thời gian. Nếu cần ID cụ thể để điều tra, người trực lấy từ log sau khi truy cập hệ thống được phân quyền.

## 14. Phân biệt lỗi correctness với lỗi availability

Hai loại SLI cần được theo dõi song song:

| Availability | Semantic correctness |
|---|---|
| API có phản hồi theo contract về status và latency không? | Kết quả có đúng với yêu cầu nghiệp vụ không? |
| Theo dõi timeout, connection error, 5xx và latency | Theo dõi invariant violation, mismatch, stale data và completion correctness |
| Có thể khỏe trong khi dữ liệu sai | Có thể sai dù mọi request đều trả 2xx |
| Alert thường dựa trên error ratio, latency và burn rate | Alert dựa trên correctness ratio, synthetic checks và reconciliation |

Không thay thế availability alert bằng correctness alert hoặc ngược lại. Một dependency có thể trả 500 khiến API unavailable; một dependency khác có thể trả dữ liệu hợp lệ về schema nhưng sai giá trị. Cả hai tình huống cần tín hiệu riêng.

Nếu muốn đo một SLO tổng hợp về trải nghiệm người dùng, định nghĩa rõ request nào được xem là good event. Ví dụ, request chỉ được tính là good khi status hợp lệ, latency trong giới hạn và kết quả nghiệp vụ được xác minh đúng. Nhưng chỉ kết hợp các chiều khi nguồn đo có thể xác minh đầy đủ và không tạo double counting.

## 15. Kiểm thử alert với lỗi “2xx nhưng sai”

Trước khi phát hành, hãy tạo các tình huống test có chủ đích:

1. **200 với response đúng:** validator ghi `correct`, không firing semantic alert.
2. **200 với giá trị sai:** validator ghi `incorrect` và đúng `reason`; alert tăng theo ngưỡng.
3. **200 với thiếu field bắt buộc:** contract validator phát hiện schema violation.
4. **201 tạo resource sai owner:** ownership invariant phát hiện sai quan hệ.
5. **202 job được nhận nhưng không hoàn tất:** acceptance thành công nhưng completion alert phát hiện job quá hạn.
6. **Dữ liệu cũ:** read-after-write hoặc freshness check phát hiện version không đạt cam kết.
7. **Một lỗi trên traffic thấp:** volume guard ngăn tỷ lệ nhiễu, nhưng synthetic check vẫn phát hiện lỗi luồng thiết yếu.
8. **Nhiều lỗi liên tục:** correctness ratio và alert `for` hoạt động đúng.
9. **Validator mất dữ liệu:** alert riêng phát hiện trạng thái unknown/unverified.
10. **Expected fixture sai:** test harness báo lỗi fixture hoặc kiểm tra độc lập phát hiện nguồn expected không đáng tin.
11. **Log/trace correlation:** alert dẫn tới truy vấn có thể tìm request cụ thể mà không đưa ID vào metric labels.
12. **Resolved:** sau khi sửa dữ liệu/logic, metric trở lại bình thường và resolved notification tới đúng owner.

Dùng staging hoặc fixture có kiểm soát; không tạo giao dịch tài chính thật hoặc sửa dữ liệu khách hàng để thử cảnh báo. Với các test cần side effect, dùng tenant test riêng và quy trình cleanup đã được phê duyệt.

## 16. Đo chất lượng semantic alert

Một số chỉ số giúp đánh giá:

| Chỉ số | Ý nghĩa |
|---|---|
| Incorrect-result ratio | Tỷ lệ thao tác được xác minh nhưng cho kết quả sai |
| Semantic validation coverage | Tỷ lệ thao tác quan trọng có cơ chế xác minh correctness |
| Unverified-operation rate | Tỷ lệ thao tác không được validator xác minh |
| Synthetic journey success | Tỷ lệ hành trình tổng hợp đạt expected result |
| Data freshness lag | Độ trễ từ cập nhật nguồn tới dữ liệu API quan sát được |
| Reconciliation mismatch count | Số sai lệch phát hiện khi đối soát |
| Time to detect semantic error | Thời gian từ khi lỗi bắt đầu tới khi alert phát hiện |
| Time to correct/reconcile | Thời gian tới khi dữ liệu hoặc kết quả được sửa |

Không chỉ tối ưu tỷ lệ correctness trong nhóm đã được xác minh. Nếu coverage giảm hoặc validator không chạy, ratio có thể cải thiện giả tạo. Hãy xem correctness cùng coverage và unverified rate.

## 17. Những lỗi thường gặp

- **Coi mọi 2xx là thành công nghiệp vụ:** status code không chứng minh response đúng.
- **Kiểm tra chỉ schema:** JSON đúng cấu trúc vẫn có thể chứa giá trị, owner hoặc trạng thái sai.
- **Dùng cùng code path để tính expected result:** validator có thể lặp lại chính lỗi logic của API.
- **Đo acceptance như completion:** `202 Accepted` không đảm bảo job đã hoàn tất.
- **Bỏ qua eventual consistency:** page khi replica chưa đồng bộ trong khoảng được phép.
- **Không theo dõi validator:** probe ngừng chạy khiến không có mismatch và tạo cảm giác khỏe giả.
- **Dùng ID động làm metric label:** cardinality tăng và có nguy cơ lộ dữ liệu.
- **Chỉ dùng volume guard:** có thể bỏ sót luồng ít traffic nhưng quan trọng; cần synthetic check riêng.
- **Dùng một threshold cho mọi operation:** hậu quả sai giá khác với nội dung đề xuất sai.
- **Không có runbook đối soát:** người trực biết kết quả sai nhưng không biết xác minh và khôi phục dữ liệu thế nào.

## 18. Danh sách kiểm tra trước khi phát hành

Với mỗi API operation quan trọng, hãy xác nhận:

- HTTP success, contract success và business success được phân biệt rõ chưa?
- Invariant nghiệp vụ có thể kiểm tra và có nguồn expected độc lập không?
- SLI correctness xác định đúng đối tượng, mẫu số, cửa sổ và trạng thái unverified chưa?
- Metric labels có cardinality giới hạn và không chứa ID hoặc payload nhạy cảm không?
- Có alert riêng cho semantic mismatch, synthetic failure, freshness và validator outage không?
- Threshold, volume guard và `for` có phù hợp với traffic và rủi ro nghiệp vụ không?
- Luồng ít traffic nhưng quan trọng có synthetic check độc lập không?
- API bất đồng bộ có tách acceptance khỏi completion không?
- Log/trace có đủ correlation để điều tra mà không làm tăng metric cardinality không?
- Runbook có bước xác minh, dừng side effect, sửa/đối soát và xác nhận phục hồi không?
- Các tình huống 2xx sai, stale, missing data và resolved đã được kiểm thử end-to-end chưa?
- Coverage và unverified-operation rate có được theo dõi để tránh correctness ratio tốt giả tạo không?

Cảnh báo sai kết quả dù mã phản hồi vẫn thành công giúp đội vận hành nhìn thấy những lỗi mà HTTP availability không phản ánh. Khi semantic correctness được định nghĩa bằng invariant rõ ràng, xác minh bằng metric và synthetic transaction độc lập, đồng thời phân biệt acceptance với completion và dữ liệu đúng với dữ liệu chỉ có schema hợp lệ, hệ thống có thể phát hiện “thành công giả” trước khi lỗi âm thầm ảnh hưởng người dùng hoặc dữ liệu nghiệp vụ.
