# Alert khi tỷ lệ reject hoặc 5xx tăng

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, các request bị từ chối và lỗi máy chủ là tín hiệu quan trọng để phát hiện kiểm soát dữ liệu đang gặp vấn đề. Tỷ lệ reject tăng có thể báo hiệu client gửi payload sai hợp đồng, bot dò endpoint, một đợt khai thác input hoặc thay đổi validation sau khi triển khai. Tỷ lệ HTTP 5xx tăng có thể phản ánh lỗi code, dependency mất ổn định, cạn tài nguyên hoặc quá tải liên quan tới request độc hại.

Một alert hữu ích cần trả lời ba câu hỏi: tín hiệu nào đang tăng, mức tăng có vượt baseline/SLO đủ nghiêm trọng không, và người nhận cần làm gì ngay. Alert chỉ dựa trên số lượng lỗi tuyệt đối dễ báo động giả khi traffic tăng; chỉ dựa trên phần trăm lại dễ bỏ qua sự cố ở lưu lượng thấp. Cần kết hợp tỷ lệ, số mẫu tối thiểu, thời gian duy trì, mức độ ảnh hưởng và ngữ cảnh triển khai.

Bài học này hướng dẫn định nghĩa metric reject và 5xx, chọn denominator đúng, thiết lập cửa sổ và ngưỡng, giảm nhiễu, bảo vệ dữ liệu telemetry, kết nối alert với dashboard/runbook và kiểm thử rule. Mục tiêu là phát hiện sớm cả lỗi vận hành lẫn dấu hiệu tấn công mà không biến monitoring thành nơi thu thập payload hoặc thông tin nhạy cảm.

## 1. Phân biệt reject, client error và server error

Không gộp mọi response không thành công thành một chỉ số duy nhất.

- **Reject:** request bị policy chủ động từ chối, ví dụ schema validation fail, file type không được phép, request vượt giới hạn hoặc rate limit.
- **Client error 4xx:** request không được xử lý theo contract, gồm malformed request, authentication/authorization failure, not found, conflict và rate limit. Không phải mọi 4xx đều là security reject.
- **Server error 5xx:** server không thể hoàn thành request do lỗi nội bộ hoặc dependency, ví dụ 500, 502, 503, 504.
- **Transport failure:** request có thể bị ngắt trước khi server tạo response; cần metric riêng nếu ingress/proxy có dữ liệu.
- **Business rejection:** nghiệp vụ từ chối một thao tác hợp lệ về giao thức, ví dụ hết quota hoặc trạng thái không cho phép. Đây không nhất thiết là lỗi bảo mật hay 4xx.

Một request validation fail thường trả 400 hoặc 422 theo API contract. Một request bị từ chối vì không có quyền có thể trả 403 hoặc 404 theo policy. Rate limit có thể trả 429. Các trường hợp này cần phân nhóm rõ để alert chỉ phát hiện tín hiệu mà nhóm vận hành thực sự cần xử lý.

Không coi mọi 4xx là cuộc tấn công. Client có thể gửi form thiếu field, người dùng nhập sai, ứng dụng di động cũ gọi API hoặc crawler truy cập route không tồn tại. Hãy phân biệt expected rejection, policy rejection và dấu hiệu abuse.

## 2. Định nghĩa metric trước khi đặt alert

Metric phải có tên, đơn vị, nhãn và semantics nhất quán giữa service, gateway và dashboard. Nếu các tầng đếm cùng một request nhiều lần, alert có thể phóng đại sự cố.

Một bộ metric tham khảo:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| http_server_requests_total | Counter | Số request server đã xử lý, phân loại theo route/method/status |
| input_rejections_total | Counter | Số request bị từ chối bởi validation hoặc input policy |
| security_policy_rejections_total | Counter | Số lần policy bảo mật từ chối request |
| http_server_request_duration_seconds | Histogram | Độ trễ request |
| CPU utilization | Gauge | Áp lực CPU |
| Memory/heap utilization | Gauge | Áp lực bộ nhớ |
| http_server_active_requests | Gauge | Số request đang xử lý |
| dependency_requests_total | Counter | Kết quả gọi dependency |

Chọn metric theo khả năng quan sát sẵn có. Không nhất thiết phải tạo metric mới nếu framework đã cung cấp đủ thông tin và có thể phân biệt route/status hợp lệ.

Counter tăng đơn điệu trong vòng đời process; khi process restart, hệ thống metrics sẽ xử lý reset khi tính rate. Không dùng gauge để đếm tổng số lỗi tích lũy. Với histogram, dùng bucket phù hợp latency/SLO thay vì chỉ quan sát average.

Mỗi metric cần được định nghĩa rõ:

- Đếm ở đâu: ingress, application handler hay domain policy.
- Đếm một lần hay một lần cho mỗi lần thử.
- Có bao gồm health check, synthetic request hoặc internal call không.
- Request bị hủy giữa chừng được phân loại thế nào.
- Retry ở gateway/client có thể tạo thêm sample ra sao.
- Status được lấy từ response cuối cùng hay từng attempt.

Ghi semantics trong dashboard/runbook để các nhóm không so sánh những số liệu có mẫu số khác nhau.

## 3. Tỷ lệ reject và denominator

Tỷ lệ reject thường được tính:

\[
\text{reject rate} =
\frac{\text{số request bị reject trong cửa sổ}}
{\text{tổng request đủ điều kiện trong cùng cửa sổ}}
\times 100\%
\]

Denominator phải khớp với mục tiêu đo. Nếu muốn biết tỷ lệ request bị input validation từ chối, dùng tổng request tới các endpoint có validation đó. Không lấy tổng mọi traffic toàn hệ thống nếu endpoint không liên quan chiếm phần lớn lưu lượng.

Ví dụ, trong 5 phút có 10.000 request tới nhóm endpoint upload và 400 request bị từ chối bởi file policy, reject rate là 4%. Nếu chỉ có 100 request, 20 request bị từ chối tương đương 20%; phần trăm cao nhưng số lượng thấp có thể không cần paging.

Cần theo dõi cả:

- Tỷ lệ reject.
- Số reject tuyệt đối trong cửa sổ.
- Tổng request đủ điều kiện.
- Số actor/IP/tenant bị ảnh hưởng ở mức tổng hợp nếu policy cho phép.
- Phân bố theo route template và reason code.
- Tỷ lệ reject theo version/deployment khi có thể phân biệt.

Không dùng raw URL hoặc user identifier làm label để phân tích nguồn. Dùng route template, service, method, status class và reason code có tập giá trị giới hạn. Phân tích actor/IP chi tiết nên thực hiện trong hệ thống log/security analytics có kiểm soát truy cập, không nhét vào metric label.

## 4. Tỷ lệ 5xx và phạm vi đo

Tỷ lệ 5xx thường được tính:

\[
\text{5xx rate} =
\frac{\text{số response 5xx trong cửa sổ}}
{\text{tổng response được tính trong cửa sổ}}
\times 100\%
\]

Có thể đo ở application hoặc gateway, nhưng phải thống nhất nguồn sự thật. Application metrics giúp phân loại exception và route; gateway metrics giúp thấy cả lỗi kết nối tới application. Hai góc nhìn bổ sung nhau.

Cần phân biệt:

- 500: lỗi ứng dụng hoặc lỗi không được xử lý.
- 502: gateway nhận response không hợp lệ từ upstream.
- 503: service không sẵn sàng, overload hoặc maintenance.
- 504: upstream vượt timeout.
- Các response 5xx do proxy phát sinh khi application không kịp ghi metric.

Nếu chỉ đo trong application, request không tới được application có thể bị bỏ sót. Nếu chỉ đo ở gateway, khó biết lỗi đến từ controller, database hay dependency. Dashboard nên hiển thị cả hai lớp và ghi rõ metric owner.

Không tính response 4xx vào 5xx numerator. Health check có thể được tách khỏi traffic người dùng, nhưng đừng loại bỏ synthetic check đang được dùng để phát hiện sự cố. Quy định rõ loại probe nào được tính vào SLO và alert.

## 5. Phân loại reject theo reason code

Một counter reject hữu ích cần reason code có tập giá trị giới hạn và ý nghĩa ổn định.

| Reason code | Ý nghĩa | Tín hiệu có thể cần theo dõi |
|---|---|---|
| SCHEMA_INVALID | Request sai schema/type/range | Client drift, validation bug hoặc payload bất thường |
| UNKNOWN_FIELD | Có field ngoài contract | Client version mismatch hoặc over-posting attempt |
| FILE_POLICY_REJECTED | File type/size/status không đạt | Upload misuse hoặc thay đổi client |
| PATH_POLICY_REJECTED | Resource/path không đáp ứng policy | Traversal probing hoặc metadata lỗi |
| RATE_LIMITED | Vượt quota/rate policy | Traffic burst hoặc automation |
| AUTH_REQUIRED | Thiếu/không hợp lệ credential | Session expiry hoặc credential abuse |
| ACCESS_DENIED | Không được phép thực hiện | Permission drift hoặc enumeration/probing |

Reason code phải do server tạo từ nhánh xử lý đã biết. Không dùng tên field, giá trị request, exception message hoặc nội dung do client gửi làm reason label. Những giá trị này không có cardinality giới hạn và có thể chứa dữ liệu nhạy cảm.

Không gộp mọi reject thành VALIDATION_FAILED nếu đội vận hành cần phân biệt upload, path, schema và authorization. Ngược lại, cũng không tạo hàng trăm reason code gần giống nhau; taxonomy phải đủ nhỏ để vận hành và có owner.

## 6. Metric instrumentation ở application

Instrument ở đúng điểm quyết định để một request chỉ được đếm theo semantics đã định nghĩa. Ví dụ, validation layer có thể tăng counter khi từ chối schema; file service tăng counter khi policy file từ chối; authorization layer ghi security event theo policy.

Pseudo-code:

```java
public final class InputPolicyMetrics {
    private final Counter schemaRejected;
    private final Counter fileRejected;

    public InputPolicyMetrics(MeterRegistry registry) {
        this.schemaRejected = Counter.builder("input_rejections_total")
            .tag("reason", "SCHEMA_INVALID")
            .register(registry);

        this.fileRejected = Counter.builder("input_rejections_total")
            .tag("reason", "FILE_POLICY_REJECTED")
            .register(registry);
    }

    public void recordSchemaRejected() {
        schemaRejected.increment();
    }

    public void recordFileRejected() {
        fileRejected.increment();
    }
}
```

Đây là ví dụ minh họa với Micrometer; cấu hình tag và registry cần theo chuẩn observability của hệ thống. Có thể thêm tag route template hoặc service nếu tập giá trị nhỏ và được kiểm soát. Không thêm tag email, userId, fileName, rawPath, query, payload hoặc exception message.

Không tăng cùng một counter ở controller, exception handler và gateway cho cùng một event rồi cộng chúng như ba request độc lập. Hãy quyết định điểm đếm chuẩn. Nếu muốn đo số lần policy từ chối ở nhiều lớp, dùng metric riêng có tên phản ánh từng lớp.

## 7. Phân biệt reject tăng do tấn công hay do thay đổi bình thường

Reject tăng có nhiều nguyên nhân:

- Một client release gửi field mới hoặc kiểu dữ liệu sai.
- API contract vừa siết enum, max length hoặc required field.
- Upload workflow thay đổi MIME type hoặc file size.
- Bot dò endpoint, thử path traversal hoặc gửi payload malformed.
- Một partner integration retry request cũ.
- Một lỗi parser/decoder khiến request hợp lệ bị từ chối.
- Một gateway thay đổi cách chuẩn hóa header/path.
- Traffic tăng theo chiến dịch hoặc mùa vụ.

Đừng kết luận có tấn công chỉ từ một spike. Đối chiếu:

- Thời điểm deploy và config/policy change.
- Route, method và reason code tăng mạnh.
- Client/app version nếu có label hữu hạn.
- Tỷ lệ reject trên tổng traffic và số lượng tuyệt đối.
- Độ tập trung theo nguồn trong security analytics có quyền truy cập.
- User-visible impact và tỷ lệ request thành công sau đó.
- WAF/gateway signals và các event bảo mật liên quan.

Một đợt UNKNOWN_FIELD tăng ngay sau release client có thể là lỗi compatibility. Một đợt PATH_POLICY_REJECTED tăng ở nhiều route, đi kèm request malformed và rate-limit events, đáng được điều tra như hoạt động dò quét. Alert nên báo tín hiệu; runbook giúp xác định nguyên nhân.

## 8. Baseline và ngưỡng động

Một ngưỡng cố định có thể phù hợp với service ổn định nhưng không phải mọi endpoint. Ví dụ 2% reject có thể bình thường ở endpoint search có input validation chặt, nhưng bất thường ở endpoint thanh toán.

Có thể kết hợp ba loại ngưỡng:

1. **Absolute threshold:** số lỗi tối thiểu trong một cửa sổ.
2. **Relative threshold:** tỷ lệ tăng so với baseline cùng khung thời gian.
3. **SLO/error budget threshold:** tốc độ tiêu thụ ngân sách lỗi.

Ví dụ policy minh họa:

- Warning khi reject rate vượt 3% trong 10 phút và có ít nhất 100 request.
- Critical khi reject rate vượt 10% trong 5 phút và có ít nhất 200 request.
- Warning khi 5xx rate vượt 1% trong 5 phút và có ít nhất 100 request.
- Critical khi 5xx rate vượt 5% trong 5 phút hoặc burn rate vượt ngưỡng SLO đã chọn.

Các con số chỉ là ví dụ để minh họa cách kết hợp rate, sample floor và duration. Ngưỡng production phải dựa trên baseline, traffic, mức độ quan trọng của endpoint và SLO thực tế. Không copy nguyên các con số này sang hệ thống khác.

Baseline nên so sánh cùng giờ/ngày khi traffic có chu kỳ. Dùng rolling window hoặc seasonal baseline có giới hạn; đừng để spike bất thường kéo baseline lên quá nhanh rồi che mất sự cố kéo dài. Khi thay đổi policy, ghi lại thời điểm và phiên bản để alert có thể phân biệt deploy effect.

## 9. Minimum sample và low-traffic endpoint

Tỷ lệ trên ít request có thể dao động mạnh. Một lỗi trên hai request tạo tỷ lệ 50%, nhưng chưa đủ bằng chứng để paging.

Dùng minimum sample:

- Không đánh giá percentage alert khi denominator quá nhỏ.
- Dùng absolute count hoặc longer window cho endpoint ít traffic.
- Nhóm route có cùng policy và SLO khi hợp lý.
- Theo dõi endpoint quan trọng riêng nếu một lỗi đơn lẻ có impact lớn.
- Có synthetic transaction cho luồng quan trọng nhưng không thay traffic thật.
- Tránh cộng route có semantics khác nhau chỉ để đạt sample floor.

Với endpoint hiếm nhưng nhạy cảm, có thể alert theo số event cụ thể hoặc phát hiện hành vi lặp từ một principal qua security analytics. Một request đơn lẻ bị từ chối có thể là hành vi bình thường; cần threat model để quyết định có cần event alert ngay hay không.

## 10. Cửa sổ thời gian, persistence và hysteresis

Alert cần tránh kích hoạt vì một spike rất ngắn hoặc dao động quanh ngưỡng. Dùng cửa sổ đánh giá và thời gian duy trì phù hợp.

- Window ngắn phát hiện nhanh nhưng dễ nhiễu.
- Window dài ổn định hơn nhưng tăng thời gian phát hiện.
- Thời gian for yêu cầu điều kiện duy trì trước khi firing.
- Recovery threshold/hysteresis giúp alert không liên tục mở/đóng quanh một ngưỡng.
- Cooldown và grouping giảm notification trùng.

Ví dụ, warning có thể yêu cầu reject rate vượt ngưỡng trong 10 phút liên tiếp; critical 5xx có thể dùng window ngắn hơn vì impact người dùng cao. Hysteresis có thể yêu cầu rate giảm thấp hơn một ngưỡng recovery trước khi resolve.

Không đặt thời gian duy trì quá dài khiến sự cố nghiêm trọng bị phát hiện muộn. Với security event có nguy cơ tức thời, dùng event rule riêng thay vì chờ một rate alert dài.

## 11. Alert theo SLO và error budget

Với service có SLO availability, 5xx hoặc request không thành công theo định nghĩa SLO có thể tiêu thụ error budget. Burn rate là tốc độ tiêu thụ ngân sách lỗi so với tốc độ cho phép.

Ví dụ minh họa SLO 99,9% trong 30 ngày: error budget là 0,1% request được tính. Nếu trong một cửa sổ ngắn, tỷ lệ lỗi cao hơn nhiều so với mục tiêu, burn rate tăng và có thể cần paging.

Multi-window, multi-burn-rate alert giúp phát hiện sự cố vừa nhanh vừa bền vững. Một cấu hình phổ biến trong một số hệ thống dùng cửa sổ ngắn và dài đồng thời; các ngưỡng như 14,4x hoặc 6x chỉ là điểm khởi đầu tham khảo, cần hiệu chỉnh theo SLO, traffic và quy trình on-call.

Reject do validation không nhất thiết tiêu thụ availability SLO nếu contract định nghĩa request hợp lệ mới thuộc denominator. Tuy nhiên, nếu một deploy làm client hợp lệ bị reject, tác động đó có thể là availability/quality issue. Hãy định nghĩa rõ SLI: request hợp lệ, request đủ điều kiện hay tất cả request tới service.

Không loại trừ mọi 4xx khỏi SLO một cách máy móc. Nếu 4xx phản ánh lỗi server tạo ra response sai cho request hợp lệ, nó có thể là lỗi dịch vụ theo định nghĩa sản phẩm. Ngược lại, user nhập sai hoặc thiếu credential có thể không phải lỗi availability. Phải thống nhất semantics trước khi viết query.

## 12. Prometheus alert rule mẫu

Ví dụ dưới đây minh họa alert 5xx rate có sample floor và thời gian duy trì. Tên metric/label cần được điều chỉnh theo instrumentation thực tế.

```yaml
groups:
  - name: api-error-rates
    rules:
      - alert: Api5xxRateHigh
        expr: |
          (
            sum by (service, route) (
              rate(http_server_requests_total{status=~"5.."}[5m])
            )
            /
            clamp_min(
              sum by (service, route) (
                rate(http_server_requests_total[5m])
              ),
              0.001
            )
          ) > 0.05
          and on (service, route)
          sum by (service, route) (
            increase(http_server_requests_total[5m])
          ) > 100
        for: 5m
        labels:
          severity: critical
          team: api-platform
        annotations:
          summary: "5xx rate increased for {{ $labels.service }}"
          description: "Check service dashboard and runbook for route {{ $labels.route }}."
```

Rule mẫu có các điểm cần xem lại trước production:

- status phải là label có trong metric thực tế; có hệ thống dùng status code hoặc status class khác.
- Route nên là route template như /api/files/{id}, không phải raw URL chứa ID.
- clamp_min tránh chia cho zero nhưng không thay thế minimum traffic.
- Ngưỡng 5%, sample floor 100 và for 5m là ví dụ, không phải chuẩn chung.
- Cần kiểm tra query hoạt động đúng khi metric chưa xuất hiện hoặc series reset.
- Nếu metric đã có label service ở registry, không thêm label trùng hoặc có semantics khác.
- Health check/synthetic traffic cần được include/exclude theo SLO definition.
- Alert cần annotation chỉ ra dashboard/runbook và owner cụ thể.

Trong PromQL thực tế, nên thử query với dữ liệu lịch sử và xác minh numerator/denominator cùng grouping. Một query sai có thể báo động cho route ít traffic hoặc che lỗi vì grouping khác nhau.

## 13. Alert cho reject rate

Ví dụ rule reject rate:

```yaml
- alert: InputRejectRateHigh
  expr: |
    (
      sum by (service, route, reason) (
        rate(input_rejections_total[10m])
      )
      /
      clamp_min(
        sum by (service, route) (
          rate(http_server_requests_total[10m])
        ),
        0.001
      )
    ) > 0.03
    and on (service, route)
    sum by (service, route) (
      increase(http_server_requests_total[10m])
    ) > 100
  for: 10m
  labels:
    severity: warning
    team: application-security
  annotations:
    summary: "Input rejection rate increased"
    description: "Review reason {{ $labels.reason }} for route {{ $labels.route }}."
```

Query này chỉ hợp lệ nếu input_rejections_total đếm đúng một lần cho mỗi request bị reject và numerator/denominator cùng scope route/service. Nếu counter chỉ tăng ở một số loại request, denominator nên giới hạn vào request đủ điều kiện tương ứng. Nếu metric không có route label, không được giả định có thể group theo route.

Một alert tổng hợp theo route/service thường phù hợp để paging; phân tích chi tiết theo reason có thể tạo alert riêng hoặc dashboard. Không gửi một notification cho mỗi reason/route/client khi một đợt spike xảy ra trên nhiều series.

## 14. Alert routing, severity và ownership

Alert phải tới đúng người có thể hành động.

| Severity | Ý nghĩa | Hành động |
|---|---|---|
| Page/Critical | User impact lớn, SLO burn nhanh hoặc nguy cơ bảo mật đang diễn ra | On-call phản hồi ngay theo incident process |
| Warning | Tín hiệu bất thường nhưng impact còn hạn chế | Nhóm owner điều tra theo SLA đã định |
| Info | Thay đổi đáng chú ý, chưa cần hành động ngay | Dashboard/event feed |

Một alert rule cần có:

- Owner team và escalation path.
- Severity, service, environment và route template.
- Summary ngắn nêu tín hiệu.
- Description nêu threshold/window và query/dashboard.
- Runbook link hoặc bước điều tra đầu tiên.
- Điều kiện resolve và cách xác nhận recovery.
- Chính sách grouping, deduplication và inhibition.

Không route mọi reject alert tới security on-call nếu đó là lỗi form bình thường. Alert PATH_POLICY_REJECTED tăng mạnh có thể cần security review; alert SCHEMA_INVALID tăng sau client deploy có thể thuộc API owner. Severity dựa trên impact, exploitability và urgency, không chỉ dựa trên tên metric.

## 15. Grouping và deduplication

Một incident có thể tạo hàng trăm alert series: nhiều route, reason, pod hoặc instance cùng lỗi. Nếu gửi từng series, người trực bị quá tải notification.

Group theo những nhãn có ý nghĩa hành động như:

- Environment.
- Service.
- Team/owner.
- Severity.
- Alert name.
- Có thể route group hoặc reason family nếu thực sự cần.

Không group theo pod/instance nếu lỗi là sự cố toàn service và các instance cần một incident chung. Có thể giữ instance label trong dashboard để chẩn đoán nhưng loại khỏi notification group.

Dùng deduplication key ổn định. Inhibit warning khi critical cùng nguyên nhân đã firing nếu quy trình alert manager hỗ trợ. Không tắt alert độc lập có thể báo nguy cơ khác chỉ vì chúng cùng service.

## 16. Dashboard điều tra reject và 5xx

Dashboard nên giúp trả lời nhanh: bắt đầu khi nào, endpoint nào, reason nào, có deploy nào gần đó, user impact ra sao và hệ thống đang bão hòa không.

Các panel hữu ích:

1. Request rate theo service/route.
2. Reject count và reject rate theo reason.
3. 4xx/5xx rate tách biệt.
4. 5xx status breakdown: 500/502/503/504.
5. Latency p50/p95/p99.
6. Active requests và queue depth.
7. CPU, memory, GC, file descriptors, connection pool.
8. Dependency latency/error rate.
9. Deploy/config change markers.
10. Rate-limit and security-policy events ở mức tổng hợp.

Cho phép drill-down theo route template, service version, region và reason code nếu cardinality được kiểm soát. Không đưa payload, email, user ID hoặc file name vào dashboard metrics. Dùng log explorer có access control để điều tra chi tiết khi thực sự cần.

Dashboard nên có time range mặc định bao phủ trước và sau lúc alert firing. Hiển thị traffic denominator cùng percentage để tránh đọc sai tỷ lệ khi sample nhỏ.

## 17. Bảo vệ telemetry khỏi rò rỉ dữ liệu

Monitoring là một output channel. Metric labels, log fields, trace attributes, alert annotations và dashboard đều có thể làm lộ dữ liệu.

Không ghi vào metric labels:

- Raw request path/query chứa resource ID hoặc secret.
- Email, username, IP đầy đủ hoặc tenant ID nếu không có policy.
- File name, storage key, user-supplied field name.
- Raw exception message, rejected value hoặc payload.
- Token, cookie, authorization header hoặc signed URL.

Ưu tiên nhãn bounded-cardinality như service, environment, route template, HTTP method, status class, reason code và client version đã allowlist. Cardinality cao có thể làm tốn memory/CPU của metrics backend, khiến monitoring mất khả năng hoạt động đúng lúc incident.

Log chi tiết cần redaction, access control, retention và audit truy cập. Nếu cần điều tra nguồn request, dùng security analytics với dữ liệu tối thiểu, quyền truy cập phù hợp và thời hạn lưu được phê duyệt. Không copy raw payload vào alert annotation; notification thường được gửi tới nhiều kênh và lưu lâu hơn log gốc.

## 18. Phân biệt lỗi do deploy, dependency và abuse

Khi alert firing, so sánh tín hiệu theo thời gian:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| 5xx tăng ngay sau deploy trên một version | Regression, config hoặc schema mismatch |
| 5xx tăng ở nhiều service cùng phụ thuộc một database | Dependency outage hoặc connection exhaustion |
| 503 tăng cùng CPU/memory/queue depth | Saturation hoặc overload |
| 504 tăng cùng dependency latency | Upstream chậm hoặc timeout không phù hợp |
| Reject tăng trên một route sau client release | Client/server contract drift |
| Unknown-field reject tăng ở nhiều route từ một nhóm client version | Client incompatibility hoặc over-posting |
| Path/file policy reject tăng đột ngột, đi cùng rate-limit signals | Probing hoặc upload abuse có thể xảy ra |

Đây là giả thuyết điều tra, không phải kết luận tự động. Dùng logs/traces đã redact, deploy timeline, gateway/WAF events và application metrics để xác minh.

Không tự động tắt validation hoặc nới allowlist chỉ để làm reject rate giảm. Điều đó có thể biến tín hiệu cảnh báo thành lỗ hổng. Nếu deploy mới gây false rejection, rollback hoặc sửa contract theo quy trình change management.

## 19. Runbook khi reject rate tăng

Khi alert reject rate firing:

1. Xác nhận metric có sample đủ lớn và numerator/denominator đúng scope.
2. Xác định service, route template và reason code tăng mạnh.
3. So sánh với baseline cùng khung thời gian và traffic volume.
4. Kiểm tra deploy, config, schema, WAF/rate-limit policy gần thời điểm bắt đầu.
5. Xem client/app version và integration partner ở mức aggregate.
6. Dùng security log/analytics có quyền truy cập để xác định pattern abuse nếu cần.
7. Xác minh request hợp lệ có bị từ chối nhầm hay không bằng test fixture/safe reproduction.
8. Nếu là client drift, phối hợp API owner theo versioning/compatibility.
9. Nếu có dấu hiệu abuse, áp dụng rate limit/blocking theo quy trình và bằng chứng; giữ evidence đã redact.
10. Ghi lại nguyên nhân, phạm vi ảnh hưởng và điều kiện resolve.

Không dùng raw payload của một request bất thường để paste vào chat/ticket công khai. Nếu cần forensic sample, lưu theo quy trình bảo mật, access control và retention.

## 20. Runbook khi 5xx tăng

Khi alert 5xx firing:

1. Kiểm tra user impact, request rate, error rate và SLO burn.
2. Xem status breakdown và route/service version bị ảnh hưởng.
3. So sánh application metrics với ingress/gateway metrics.
4. Kiểm tra deploy/config change và dependency health.
5. Xem latency, queue, CPU, memory, GC, connection pool và file descriptor.
6. Đọc log nội bộ theo correlation ID; xác minh không mở rộng quyền truy cập log.
7. Kiểm tra timeout/retry/circuit breaker để tránh retry storm.
8. Thực hiện mitigation đã được phê duyệt như rollback, scale hoặc failover.
9. Xác minh error rate và latency trở lại baseline trong đủ thời gian.
10. Lưu incident timeline, root cause và action item.

Không tắt error handler hoặc trả 200 để giảm 5xx metric. Không retry vô hạn hoặc tăng concurrency nếu dependency đã bão hòa. Mitigation phải xử lý nguyên nhân và giữ nguyên semantics response.

## 21. Alert fatigue và quản trị ngưỡng

Alert quá nhạy khiến on-call bỏ qua; alert quá chậm khiến impact kéo dài. Quản trị alert là một phần vận hành thường xuyên.

- Đo precision: bao nhiêu alert thực sự cần hành động.
- Đo detection latency: thời gian từ khi sự cố bắt đầu tới khi alert firing.
- Theo dõi false positive và missed incident.
- Review alert sau mỗi incident/postmortem.
- Xóa rule trùng lặp hoặc không có owner.
- Điều chỉnh for, window, threshold và grouping theo evidence.
- Tách warning và page theo impact.
- Kiểm tra alert khi traffic thấp và khi traffic burst.
- Có lịch review khi SLO, route hoặc architecture thay đổi.

Không tăng threshold chỉ vì alert gây phiền mà không xác định nguồn nhiễu. Có thể sửa denominator, sample floor, route grouping hoặc reason taxonomy thay vì che một tín hiệu thật.

## 22. Kiểm thử alert rule

Alert rule cũng cần được kiểm thử như code.

### Unit/rule tests

- Rate tính đúng khi có request, reject và 5xx.
- Denominator bằng zero hoặc không có series không tạo NaN/false firing bất ngờ.
- Sample floor hoạt động ở traffic thấp.
- Counter reset sau process restart không tạo spike giả.
- Route/reason labels có grouping đúng.
- for và recovery threshold đúng.
- Health check/synthetic traffic được xử lý theo SLO policy.
- 4xx expected không làm 5xx alert firing.

### Scenario tests

- Deploy gây schema mismatch và reject tăng.
- Bot gửi request malformed làm reject tăng nhưng 5xx không tăng.
- Dependency timeout làm 5xx tăng và latency tăng.
- Traffic burst bình thường làm count tăng nhưng rate ổn định.
- Traffic thấp có một vài lỗi nhưng không page.
- Metric thiếu hoặc exporter down được phát hiện riêng.
- Một lỗi trên nhiều pod tạo một notification đã group.

### Privacy/cardinality tests

- Không có label chứa raw user input, resource ID, token hoặc email.
- Route dùng template thay raw path.
- Reason code thuộc enum.
- Alert annotation không chứa request payload hoặc secret.
- Cardinality trong giới hạn được dự kiến.

Dùng rule test tool của Prometheus/Alertmanager hoặc harness tương đương. Lưu test fixture cùng rule để thay đổi ngưỡng hoặc label có thể được review trong CI.

## 23. Thay đổi policy và deploy an toàn

Validation rule, file policy và request schema có thể làm reject rate thay đổi đáng kể. Mỗi thay đổi nên có:

- Change record và owner.
- Metric baseline trước triển khai.
- Dashboard panel theo service version.
- Alert threshold hoặc annotation cập nhật nếu semantics đổi.
- Canary/gradual rollout khi phù hợp.
- Test request hợp lệ và không hợp lệ.
- Rollback plan.
- Theo dõi reject rate, 5xx, latency và success rate sau deploy.

Nếu policy mới chủ động từ chối input trước đây được chấp nhận, thông báo client và migration window có thể cần thiết. Đừng coi reject tăng luôn là regression; đôi khi đó là kiểm soát mới đang hoạt động đúng. Tuy vậy, cần xác minh input bị từ chối thực sự nằm ngoài contract.

Không điều chỉnh allowlist, validation hoặc sanitization chỉ để làm dashboard xanh. Thay đổi kiểm soát đầu vào cần security review và test tương ứng.

## 24. Lỗi thiết kế thường gặp

- Alert theo số lỗi tuyệt đối mà không xét traffic.
- Alert theo percentage mà không có minimum sample.
- Dùng denominator toàn hệ thống cho numerator của một nhóm endpoint.
- Gộp 4xx, reject, business rejection và 5xx thành một metric.
- Coi mọi validation reject là tấn công.
- Bỏ qua 5xx phát sinh ở gateway/proxy.
- Dùng raw URL, user ID, filename hoặc exception message làm metric label.
- Gửi payload hoặc secret trong alert annotation.
- Không có owner, runbook hoặc hành động cụ thể.
- Alert cho từng pod/reason gây notification storm.
- Chỉ dùng một window ngắn khiến alert chập chờn.
- Loại tất cả 4xx khỏi SLO mà không định nghĩa request đủ điều kiện.
- Tắt validation hoặc trả 200 để giảm alert.
- Không test counter reset, low traffic, no series và traffic burst.
- Không review threshold sau deploy, incident hoặc thay đổi SLO.

## 25. Checklist triển khai

- [ ] Reject, 4xx, 5xx, transport failure và business rejection có semantics riêng.
- [ ] Metric counter được đặt tại điểm đếm chuẩn, không double count giữa các tầng.
- [ ] Reject numerator và denominator cùng scope route/service/request eligibility.
- [ ] Có cả rate, absolute count và minimum sample.
- [ ] 5xx được quan sát ở application và ingress/gateway phù hợp.
- [ ] Reason code là enum bounded; không lấy raw input làm label.
- [ ] Threshold dựa trên baseline/SLO và được ghi rõ là warning hay critical.
- [ ] Có window, for, hysteresis, grouping và dedup phù hợp.
- [ ] Alert có owner, severity, dashboard, runbook và escalation.
- [ ] Dashboard hiển thị denominator, route, reason, latency, saturation và deploy markers.
- [ ] Logs/traces/metrics/annotations không chứa payload, token, cookie hoặc PII không cần thiết.
- [ ] Cardinality và retention được kiểm soát.
- [ ] Runbook phân biệt deploy regression, dependency failure, overload và abuse.
- [ ] Mitigation không tắt validation hoặc thay đổi semantics để làm đẹp metric.
- [ ] Rule tests bao phủ traffic thấp, counter reset, burst, no data và privacy labels.
- [ ] Ngưỡng được review sau incident, SLO change và policy/deploy change.

Alert khi tỷ lệ reject hoặc 5xx tăng phải dựa trên metric có semantics rõ, denominator đúng, sample đủ lớn và cửa sổ phù hợp. Phân loại reject theo reason code để phân biệt client drift, policy enforcement và abuse; theo dõi 5xx ở cả application lẫn gateway để thấy đủ phạm vi lỗi. Kết hợp baseline với SLO, grouping và runbook để alert có người chịu trách nhiệm và hành động cụ thể. Giữ telemetry ở dạng aggregate, bounded-cardinality và đã redact để monitoring giúp phát hiện sự cố mà không trở thành kênh rò rỉ dữ liệu.
