# Nhận diện lỗi một phần và suy giảm âm thầm

> **Chương:** Phát hiện sự cố  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Trọng tâm:** Phát hiện khi một dịch vụ vẫn “chạy”, nhưng một phần người dùng, luồng nghiệp vụ, dữ liệu hoặc vùng triển khai đang thất bại; sau đó đánh giá tác động, kích hoạt ứng phó và xác minh khôi phục bằng bằng chứng từ phía người dùng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mất dịch vụ hoàn toàn**, **lỗi một phần** (*partial failure*), **suy giảm âm thầm** (*silent degradation*) và **suy giảm chất lượng** (*brownout*) theo tác động thực tế.
2. Nhận diện cách lỗi bị che khuất bởi kiểm tra sức khỏe, mã HTTP 200/202, số liệu trung bình, tỷ lệ lỗi toàn hệ thống hoặc fallback.
3. Xác định nhóm ảnh hưởng theo **hành trình, vùng, tenant, phiên bản, nhà cung cấp, shard và khoảng thời gian** mà không tạo nhãn metric có cardinality không kiểm soát.
4. Thiết kế SLI và cảnh báo cho **thành công nghiệp vụ, độ trễ đuôi, tính đúng đắn, độ mới dữ liệu và độ hoàn tất của xử lý bất đồng bộ**.
5. Tổ chức triage, Incident Command, truyền thông, giảm thiểu và xác nhận khôi phục cho sự cố mà phần lớn dịch vụ vẫn trông bình thường.
6. Đưa những khoảng mù phát hiện vào runbook, postmortem không đổ lỗi và diễn tập ứng phó.

## 2. Dịch vụ “up” vẫn có thể đang hỏng

Một nền tảng bán hàng có 20 pod đều `Ready`, CPU dưới 40%, kiểm tra `GET /health` trả 200 và tỷ lệ lỗi HTTP toàn cục gần bằng 0. Tuy nhiên:

- Người dùng tại một vùng mạng không thể đăng nhập do đường định tuyến tới nhà cung cấp danh tính lỗi.
- 3% khách hàng dùng phiên bản ứng dụng mới thấy nút thanh toán không phản hồi vì lỗi JavaScript.
- API đặt hàng trả 202 nhưng 30% giao dịch qua một đối tác không được xác nhận trước hạn.
- Dữ liệu báo cáo vẫn hiển thị, nhưng đã cũ 4 giờ do consumer không cập nhật.
- Hệ thống fallback từ gợi ý cá nhân hóa sang gợi ý chung; trang vẫn tải nhanh nhưng kết quả quan trọng bị thiếu.

Mỗi trường hợp là một **sự cố có thể ảnh hưởng người dùng** dù dịch vụ không mất hoàn toàn. Phát hiện phải bắt đầu từ câu hỏi *“Người dùng nào không làm được việc gì, ở mức độ nào, từ bao giờ?”* thay vì chỉ hỏi *“Máy chủ nào đã chết?”*.

### 2.1. Các khái niệm cần phân biệt

| Khái niệm | Đặc trưng | Ví dụ | Vì sao dễ bị bỏ sót |
| --- | --- | --- | --- |
| **Outage toàn phần** | Phần lớn hoặc toàn bộ hành trình thiết yếu không sử dụng được | API thanh toán không truy cập được ở mọi vùng | Thường rõ ràng qua availability; dễ phát hiện hơn |
| **Partial failure** | Chỉ một tập con request, người dùng, dependency hoặc chức năng thất bại | Chỉ giao dịch qua provider B bị timeout | Aggregate của toàn dịch vụ có thể che khuất |
| **Silent degradation** | Trải nghiệm hoặc kết quả suy giảm nhưng tín hiệu giám sát hiện tại không phản ánh đủ | HTTP 200 nhưng dữ liệu sai hoặc stale | Health check, mã lỗi, log và cảnh báo vẫn xanh |
| **Brownout** | Dịch vụ còn hoạt động nhưng giảm chất lượng/chức năng, có thể có chủ đích để giữ phần lõi | Tắt gợi ý sản phẩm khi hệ thống quá tải | Fallback có thể che đi việc chức năng quan trọng bị thiếu |
| **Gray failure** | Một bộ phận quan sát thấy lỗi trong khi bộ phận khác thấy bình thường; hệ phân tán có góc nhìn không nhất quán | Client timeout qua một tuyến mạng, server vẫn ghi xử lý thành công | Kiểm tra từ một điểm nhìn duy nhất cho kết luận sai |

Các khái niệm có thể chồng lấp: một partial failure kéo dài mà hệ thống vẫn báo khỏe chính là silent degradation. “Silent” mô tả **khoảng mù quan sát**, không khẳng định người dùng không có triệu chứng.

### 2.2. Nhìn theo ba trục

1. **Phạm vi:** toàn dịch vụ, một vùng, một shard, một tenant, một loại thiết bị, một phiên bản, một đối tác.
2. **Hình thức suy giảm:** hoàn toàn lỗi, xử lý rất chậm, kết quả không đúng, thiếu dữ liệu, kết quả quá hạn, chỉ có fallback.
3. **Thời gian:** bùng phát ngắn, lặp theo chu kỳ, chỉ khi tải cao, lỗi kéo dài nhỏ giọt, lỗi sau deploy hoặc lỗi xuất hiện từng bước.

Triage hiệu quả phải gắn đủ ba trục vào mô tả incident: *“Từ 09:12, người dùng Android bản 5.4 ở region-a không hoàn tất đăng nhập qua SSO trong 30 giây; web và các vùng khác chưa thấy lỗi tương tự.”*

## 3. Những cơ chế tạo lỗi một phần trong hệ phân tán

| Cơ chế | Biểu hiện từ phía người dùng | Tín hiệu phát hiện cần xem | Bẫy phổ biến |
| --- | --- | --- | --- |
| **Lệch phiên bản / canary / feature flag** | Chỉ người dùng thuộc rollout mới gặp lỗi | SLI theo phiên bản, cohort rollout, error từ client | Traffic nhóm nhỏ bị trung bình che |
| **Lỗi một availability zone hoặc shard** | Một tập tenant bị timeout hay nhận dữ liệu khác nhau | Request success/latency theo zone, shard, ownership | Load balancer vẫn trả lưu lượng qua các vùng khỏe |
| **Dependency lỗi một phần** | Chỉ thanh toán qua một provider hoặc chỉ email OTP lỗi | SLI theo dependency/provider, callback và response codes | Dashboard dịch vụ chính vẫn 2xx |
| **Xử lý bất đồng bộ bị kẹt** | API trả “đã tiếp nhận”, nhưng kết quả cuối không đến | Completion rate, tuổi bản ghi chờ, queue lag, DLQ | Queue không tăng vì consumer đã ack nhầm |
| **Cache stale hoặc đọc bản sao chậm** | Trang mở được nhưng nội dung cũ/sai | Freshness, lag giữa nguồn và bản sao, đối soát | HTTP 200 và độ trễ thấp tạo cảm giác khỏe |
| **Retry/fallback che lỗi** | Người dùng đợi lâu hơn, thấy dữ liệu mặc định hoặc bị tính phí lặp | Số retry, fallback rate, tail latency, kết quả nghiệp vụ | Tỷ lệ thành công cuối vẫn cao nhưng chi phí và rủi ro tăng |
| **Đường mạng/chứng chỉ/DNS cục bộ** | Chỉ một ISP/vùng/thiết bị không kết nối được | RUM, probe ngoài vào từ nhiều vị trí, lỗi TLS/DNS | Synthetic ở cùng data center đều xanh |
| **Lỗi tính đúng đắn / dữ liệu** | Tính tiền sai, trạng thái không khớp, kết quả thiếu bản ghi | Reconciliation, invariants, domain events | Không có exception, không có 5xx |
| **Thiếu capacity ở giờ cao điểm** | p95 chung có vẻ bình thường nhưng số người chờ rất lâu tăng | Tail latency, queue wait, saturation, thời gian hoàn tất | Dùng average latency che phân phối dài đuôi |

**Hệ quả vận hành:** cần dùng cả tín hiệu hướng người dùng và tín hiệu nguyên nhân. Cảnh báo không phải lúc nào cũng phát từ HTTP errors; có thể phát từ giao dịch không hoàn thành, tuổi dữ liệu vượt ngưỡng, tỷ lệ fallback tăng hoặc chênh lệch đối soát.

## 4. Bắt đầu từ hành trình và định nghĩa “thành công thực sự”

### 4.1. Thiết kế SLI theo hành trình

Đối với mỗi hành trình quan trọng, trả lời:

- **Hành trình bắt đầu ở đâu?** Nhấn nút thanh toán, gửi yêu cầu tạo đơn, đăng nhập từ ứng dụng hay lịch chạy báo cáo?
- **Khi nào hoàn tất?** Nhận phản hồi API hay thực sự có trạng thái nghiệp vụ cuối cùng?
- **Thành công nghĩa là gì?** Đúng dữ liệu, đúng quyền, đủ bản ghi và đúng hạn?
- **Tập yêu cầu hợp lệ là gì?** Có tính tài khoản nhập sai mật khẩu, bot, tác vụ thử nghiệm và thao tác người dùng hủy chủ động không?
- **Thao tác bất đồng bộ quá hạn thì sao?** Cần cách kết luận `bad` khi vượt deadline; không để trạng thái `pending` vô thời hạn khiến mẫu số thiếu lỗi.
- **Nhóm nào quan trọng?** Vùng, tenant, app version, loại provider, phương thức giao dịch.

Các SLI hữu ích:

| SLI | Định nghĩa minh họa | Bắt được kiểu lỗi nào? |
| --- | --- | --- |
| **Completion** | Tỷ lệ checkout hợp lệ có đơn được xác nhận đúng trong 2 phút | HTTP 202 nhưng checkout treo |
| **Correctness** | Tỷ lệ bản ghi được đối soát đúng số tiền, chủ sở hữu, trạng thái | Trả 200 nhưng dữ liệu sai |
| **Latency good-event ratio** | Tỷ lệ thao tác tìm kiếm có kết quả hữu ích trong 800 ms | Một nhóm bị rất chậm |
| **Freshness** | Tỷ lệ bản cập nhật dữ liệu sẵn sàng trong 5 phút sau nguồn | Pipeline vẫn chạy nhưng dữ liệu trễ |
| **Availability theo cohort** | Tỷ lệ đăng nhập hợp lệ thành công trên `app_version`/`region` | Rollout gây lỗi cho nhóm nhỏ |
| **Degradation/fallback** | Tỷ lệ phiên được phục vụ bằng fallback so với hành vi đầy đủ | Chức năng mất âm thầm dù HTTP vẫn 2xx |

Các thời hạn và ngưỡng ở đây chỉ **minh họa**. Chúng phải được chọn theo giá trị nghiệp vụ, cam kết, lịch sử vận hành và sai số có thể chấp nhận.

### 4.2. SLI, SLO và mẫu số

Với phép đo tỷ lệ:

\[
\text{SLI tốt}=\frac{\text{số thao tác hợp lệ đáp ứng đầy đủ điều kiện}}{\text{tổng số thao tác hợp lệ}}
\]

Giả sử SLO 99,9% thao tác checkout phải được xác nhận đúng hạn trong 30 ngày. Nếu 1.000 thao tác qua một phương thức thanh toán có 200 thao tác quá hạn, **SLI cohort đó = 80%**. Trong khi đó toàn hệ thống có thể có hàng triệu thao tác thành công thuộc phương thức khác. Không nên chỉ nhìn SLI chung để kết luận mọi nhóm đều khỏe.

**Burn rate** giúp đo tốc độ tiêu hao ngân sách lỗi:

\[
\text{Burn rate}=\frac{\text{tỷ lệ lỗi quan sát được}}{1-\text{mục tiêu SLO}}
\]

Với SLO 99,9%, tỷ lệ không đạt 1% tương đương 10× mức ngân sách lỗi trung bình cho phép. Tuy vậy, tính burn rate trên cohort nhỏ cần đủ mẫu và cách diễn giải riêng; severity còn phụ thuộc quy mô và mức độ trọng yếu, không thể quyết định chỉ từ burn rate.

## 5. Vì sao dashboard tổng thể dễ đánh lừa?

### 5.1. Tỷ lệ lỗi toàn cục có thể che sự cố cục bộ

Giả sử trong 10 phút có:

| Nhóm | Thao tác hợp lệ | Không đạt | Tỷ lệ thành công |
| --- | ---: | ---: | ---: |
| **Nhóm A (phần lớn lưu lượng)** | 99.000 | 0 | 100% |
| **Nhóm B (một phương thức thanh toán)** | 1.000 | 300 | 70% |
| **Tổng** | **100.000** | **300** | **99,7%** |

**99,7% toàn hệ thống** trông có thể không đủ nổi bật khi vận hành chỉ hiển thị một con số lớn, nhưng **30% người dùng thuộc nhóm B thất bại**. Tỷ lệ toàn hệ thống có thể vẫn vượt ngưỡng cảnh báo thiết kế quá lỏng hoặc không phản ánh mức độ quan trọng của nhóm B.

Khi giám sát nhiều nhóm với tỷ trọng thay đổi theo thời gian, so sánh aggregate có thể bị **thiên lệch do thay đổi cơ cấu lưu lượng**: tỷ lệ chung trông cải thiện chỉ vì nhóm khỏe chiếm tỷ trọng lớn hơn, dù từng nhóm đang xấu đi. Vì thế cần so sánh theo cùng cohort trước và sau thay đổi, đồng thời theo dõi sự thay đổi của mẫu số.

### 5.2. Average và percentile cũng có điểm mù

Giả sử 98% request hoàn tất trong 100 ms, 2% request phải chờ 30 giây. **p95 vẫn nằm trong phần 100 ms**, dù cứ 50 người có một người chờ rất lâu. p99 có thể bộc lộ vấn đề, nhưng chỉ nhìn p99 toàn dịch vụ cũng có thể che nhóm nhỏ có lưu lượng ít.

Nên dùng một hoặc nhiều thước đo bổ sung:

- **Tỷ lệ request vượt ngưỡng trải nghiệm**, ví dụ tỷ lệ tìm kiếm mất trên 1 giây.
- **Tỷ lệ timeout từ phía client**, không chỉ server duration của request đã hoàn tất.
- **p95/p99 theo cohort quan trọng** với số mẫu đủ tin cậy.
- **Số thao tác không hoàn thành**, không loại bỏ request “đang pending” khỏi phép tính.
- **Hàng đợi, tuổi bản ghi cũ nhất**, chênh lệch thời gian cập nhật và mức backlog.

Một percentile trên tập request khác nhau không được lấy trung bình để suy ra percentile toàn cục. Với histogram Prometheus, cần **gộp bucket đúng cách trước khi tính percentile**, và hiểu đây là ước lượng phụ thuộc bucket.

### 5.3. Health check, readiness và retry không bảo đảm đúng nghiệp vụ

- `/health` trả 200 có thể chỉ chứng minh tiến trình còn sống.
- `readiness` có thể đúng ở từng pod nhưng một dependency dùng cho một chức năng phụ đang lỗi.
- Request thành công sau bốn lần retry có thể **vượt deadline** và tăng tải lên dependency.
- Fallback có thể giữ API trả dữ liệu nhưng bỏ mất tính năng cốt lõi.
- Cache trả dữ liệu rất nhanh có thể **cũ hoặc không nhất quán**.
- Worker có thể ack message dù chưa cập nhật trạng thái nghiệp vụ, khiến queue depth bằng 0.

Do đó, `health` là tín hiệu kỹ thuật cần thiết để vận hành, nhưng **không phải** phép kiểm tra đầy đủ của trải nghiệm người dùng.

## 6. Phát hiện bằng nhiều lớp quan sát

```mermaid
flowchart LR
    A[Hành trình người dùng] --> B[SLI theo nhóm ảnh hưởng]
    A --> C[RUM và lỗi client]
    A --> D[Synthetic nhiều điểm đo]
    B --> E{Có triệu chứng giảm chất lượng?}
    C --> E
    D --> E
    E -- Có --> F[Đánh giá tác động và mức độ khẩn cấp]
    E -- Chưa rõ --> G[Kiểm tra độ tin cậy telemetry]
    G --> H[Business events, đối soát, partner reports]
    H --> F
    F --> I[Metrics, logs, traces, thay đổi triển khai]
    I --> J[Giảm thiểu theo Incident Command]
    J --> K[Đo lại SLI, synthetic, dữ liệu tồn]
```

| Nguồn | Điều có thể phát hiện | Cách sử dụng hiệu quả |
| --- | --- | --- |
| **SLI/metrics dịch vụ** | Lỗi, độ trễ, lỗi theo cohort, saturation | Đo tỷ lệ và quy mô trên từng hành trình, kiểm soát mẫu số |
| **RUM/client telemetry** | Lỗi JavaScript, tải trang chậm, request timeout từ thiết bị | Theo vùng, platform, phiên bản; chú ý mất telemetry khi trang không tải được |
| **Synthetic/black-box** | Hành trình không sử dụng được khi ít người dùng thật | Chạy từ nhiều vùng/loại mạng, xác nhận kết quả cuối thay vì chỉ status code |
| **Logs có cấu trúc** | Quyết định retry, timeout, schema mismatch, trạng thái nghiệp vụ | Liên kết với trace ID, version, route, region; loại bỏ dữ liệu nhạy cảm |
| **Distributed traces** | Một dependency/shard chậm, thời gian xử lý bị cộng dồn | Truy một thao tác lỗi/chậm; lưu ý sampling và luồng async |
| **Business events/reconciliation** | Giao dịch chưa hoàn thành, thiếu bản ghi, số tiền/trạng thái sai | Kiểm tra invariants, mismatch rate, hậu quả tồn đọng |
| **Support/đối tác** | Lỗi chỉ ở một cohort hoặc bên ngoài ranh giới quan sát | Thu nhận triệu chứng, mốc thời gian, bằng chứng; đối chiếu độc lập |
| **Telemetry health** | Exporter/probe/collector không gửi dữ liệu | Phát hiện khoảng mù; không kết luận “xanh” từ dữ liệu rỗng |

### 6.1. Chọn cohort có ý nghĩa

Các chiều phân nhóm thường hữu ích: `service`, `environment`, `region`, `availability_zone`, `http.route` chuẩn hóa, `app_version`, `platform`, `provider` và nhóm tenant quan trọng đã được phân loại an toàn.

Không đưa `user_id`, `request_id`, `trace_id`, email, token, URL chứa ID hay nội dung giao dịch vào **label metric**. Các giá trị này làm tăng cardinality, chi phí và nguy cơ lộ dữ liệu. Với sự cố chỉ ở một tenant, có thể dùng công cụ tra cứu log/trace phân quyền hoặc nhóm tenant đã định nghĩa trước thay vì lưu mọi tenant ID dưới dạng nhãn thời gian.

**Chọn cohort không có nghĩa tạo alert cho mọi tổ hợp nhãn.** Chỉ theo dõi một tập nhóm có trách nhiệm vận hành rõ, giới hạn số chiều và giữ dashboard drill-down khi cần điều tra. Mọi cảnh báo phải có owner và runbook.

### 6.2. Một nguồn báo xanh chưa đủ bác bỏ các nguồn khác

Khi tổng hợp các nguồn:

1. Xác minh **telemetry còn cập nhật** hay đã ngừng gửi.
2. Kiểm tra khoảng thời gian giữa những nguồn đo có tương thích không.
3. Đánh giá **mẫu số**, sampling, các nhóm lưu lượng bị thiếu và chất lượng đồng hồ.
4. Chú ý thực tế các nguồn đo những thứ khác nhau: API 200, xác nhận nghiệp vụ, trải nghiệm client hoặc kiểm thử synthetic.
5. Dựa trên **bằng chứng độc lập** để kết luận tác động, không yêu cầu mọi dashboard đều phải đỏ.

Ví dụ: RUM báo login loop trên một thiết bị, API báo 200, synthetic chạy trên browser desktop vẫn xanh. Cần thử luồng đăng nhập trên chính phiên bản/thiết bị đó trước khi gạt bỏ phản ánh.

## 7. Kỹ thuật phát hiện và cảnh báo cụ thể

### 7.1. Theo tỷ lệ lỗi của từng nhóm

Giả sử instrumentation ghi bộ đếm `checkout_attempts_total` đúng **một lần mỗi thao tác checkout hợp lệ**, kèm `result="good"` hoặc `result="bad"` và `provider`. Các thao tác pending quá deadline phải được phân loại phù hợp thay vì biến mất khỏi mẫu số.

```promql
# Tỷ lệ checkout không đạt theo provider trong 10 phút.
sum by (provider) (
  increase(checkout_attempts_total{result="bad"}[10m])
)
/
sum by (provider) (
  increase(checkout_attempts_total[10m])
)
```

```promql
# Đếm số checkout không đạt theo provider trong cùng cửa sổ.
sum by (provider) (
  increase(checkout_attempts_total{result="bad"}[10m])
)
```

Đặt tỷ lệ lỗi cạnh **số thao tác lỗi và tổng mẫu**. Ví dụ, tỷ lệ lỗi 50% từ 2 request cần cách xử lý khác với 30% từ 5.000 request. Với hành trình rất quan trọng và ít lưu lượng, một lỗi có chứng cứ đáng tin vẫn có thể cần điều phối khẩn; đừng dùng ngưỡng mẫu số để bác bỏ mọi sự cố hiếm.

Ví dụ điều kiện logic cảnh báo (minh họa, chưa phải rule sản xuất):

```text
Trong 10 phút:
  checkout_error_rate{provider} > 5%
  VÀ checkout_attempt_count{provider} >= 100
  VÀ lỗi duy trì qua >= 2 lần đánh giá liên tiếp
=> Gửi cảnh báo tới on-call để xác minh tác động.

Ngoại lệ:
  nếu có sự cố correctness / thanh toán trùng / mất dữ liệu
  => áp dụng tuyến khẩn theo chính sách dù mẫu số nhỏ.
```

Các ngưỡng 5%, 100 mẫu và số lần đánh giá chỉ để minh họa; SLO, tần suất, số mẫu, trọng số cohort và độ nhiễu thực tế quyết định cấu hình cuối cùng.

### 7.2. Phát hiện latency vượt ngưỡng từ histogram

Giả sử có histogram `http_request_duration_seconds_bucket` và `http_request_duration_seconds_count`, cùng label `route` và `region`. Tỷ lệ request có thời gian xử lý **vượt 1 giây**:

```promql
1 -
(
  sum by (route, region) (
    rate(http_request_duration_seconds_bucket{le="1"}[5m])
  )
  /
  sum by (route, region) (
    rate(http_request_duration_seconds_count[5m])
  )
)
```

Lưu ý:

- Bucket `le="1"` chỉ tồn tại nếu histogram được cấu hình với ranh giới 1 giây.
- Kết quả trên đo thời gian **server instrument**, không tự bao gồm thời gian frontend, mạng, retry hay client timeout.
- Phải xác minh cách đo và sampling, kiểm tra số mẫu; cửa sổ có mẫu số 0 không có tỷ lệ đáng tin.
- Nếu người dùng cần “hoàn tất dưới 3 giây”, nên đo **toàn hành trình** tại client hoặc sự kiện nghiệp vụ phù hợp.

### 7.3. Phát hiện dữ liệu quá hạn

Với luồng dữ liệu chạy định kỳ, gauge `pipeline_last_success_timestamp_seconds` chứa **Unix timestamp** của bản cập nhật dữ liệu thành công và được xuất đều đặn, độ tuổi kể từ lần thành công là:

```promql
time() -
max by (pipeline, region) (
  pipeline_last_success_timestamp_seconds
)
```

Nếu kết quả vượt ngưỡng nghiệp vụ (ví dụ 15 phút) trong khi pipeline dự kiến cập nhật 5 phút một lần, có thể mở cảnh báo freshness. Cần theo dõi **mất chuỗi metric** bằng cơ chế kiểm tra scrape/expected targets riêng: khi exporter ngừng gửi, truy vấn `time() - gauge` có thể không còn dữ liệu và **không tự tạo cảnh báo stale**.

Đối với dữ liệu dạng batch, cần thêm `batch_expected_count`, `batch_received_count`, watermark, số bản ghi chưa đối soát hoặc thời điểm dữ liệu nguồn mới nhất. “Job chạy thành công” có thể chỉ nói rằng tiến trình kết thúc mà không chứng minh output đầy đủ.

### 7.4. Phát hiện tỷ lệ fallback và retry che lỗi

Giả sử một API có fallback về kết quả mặc định, hãy ghi cả:

- `feature_requests_total{mode="normal|fallback"}`.
- `retry_attempts_total{dependency="..."}` và độ trễ tăng do retry.
- `fallback_reason` dưới dạng nhóm lý do hữu hạn (chẳng hạn `timeout`, `dependency_unavailable`).
- Chỉ số kết quả thực tế: người dùng có hoàn tất nhiệm vụ, kết quả có đúng/đủ không?

Khi `fallback_rate` tăng nhưng tỷ lệ HTTP 5xx vẫn thấp, cần xác định fallback có **được chấp nhận theo hợp đồng chất lượng** hay đang che một suy giảm đáng kể. Tránh dùng thông điệp “healthy” nếu chỉ còn chức năng tối thiểu.

### 7.5. Kiểm tra thay đổi và số liệu bất thường

Ngoài ngưỡng tĩnh, có thể dùng baseline theo giờ trong ngày, ngày trong tuần và tỷ lệ sử dụng tính năng:

- So sánh SLI hiện tại với cùng khung giờ hoặc **cohort tương đương**.
- Gắn marker cho deploy, config/feature flag change, routing, certificate và phiên bản đối tác.
- Theo dõi sụt giảm throughput hay conversion **kèm số request đầu vào** để phân biệt giảm nhu cầu tự nhiên với chức năng bị hỏng.
- Không dùng phát hiện anomaly tự động làm cơ sở duy nhất để page; cần định nghĩa tác động và tuyến xử lý rõ ràng.

**Mọi truy vấn PromQL trên chỉ minh họa ý nghĩa phép đo.** Trước production, phải xác minh tên metric/label thực tế, các thao tác logic được đếm đúng một lần, thiếu mẫu, reset counter, số mẫu tối thiểu, khoảng thời gian cảnh báo và luồng xử lý khi telemetry không đến.

## 8. Lỗi bất đồng bộ: sự suy giảm “âm thầm” thường gặp

Trong luồng bất đồng bộ, API có thể trả `202 Accepted` ngay khi đẩy yêu cầu vào queue, còn kết quả thật chỉ có sau khi consumer hoàn thành. Nếu chỉ đo trạng thái API, hệ thống có thể “xanh” nhiều giờ dù người dùng chưa được phục vụ.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant D as Database
    U->>A: Tạo yêu cầu xuất báo cáo
    A->>Q: Publish job
    A-->>U: 202 Accepted
    Q->>W: Deliver job
    W->>D: Đọc dữ liệu / tạo báo cáo
    alt Worker thành công
        D-->>W: Dữ liệu đầy đủ
        W->>D: Ghi kết quả và trạng thái complete
    else Worker lỗi hoặc ack sai
        W-->>Q: Retry, DLQ hoặc ack dù chưa hoàn tất
    end
    Note over U,D: HTTP 202 không chứng minh báo cáo hoàn tất đúng hạn
```

### 8.1. Nhóm chỉ số cần có

| Chỉ số | Mô tả | Điểm cần chú ý |
| --- | --- | --- |
| **Accepted vs completed** | Yêu cầu nhận vào so với thao tác có kết quả cuối | Hai số liệu cần cùng định nghĩa cohort và khoảng thời gian hợp lý |
| **Completion within deadline** | Tỷ lệ job hoàn tất đúng trong hạn | Đếm pending quá hạn vào nhóm không đạt; tránh chỉ đếm job đã kết thúc |
| **Age of oldest pending** | Tuổi công việc chưa hoàn thành lâu nhất | Queue depth thấp vẫn có job kẹt nếu bị ack nhầm |
| **Queue lag / retry / DLQ** | Backlog, số lần retry, số message bị chuyển DLQ | Hỗ trợ chẩn đoán; không luôn đại diện kết quả người dùng |
| **Result freshness** | Thời gian từ cập nhật nguồn đến lúc dữ liệu có thể sử dụng | Đặc biệt quan trọng với báo cáo, ETL và tìm kiếm |
| **Reconciliation / invariant** | Kết quả đã xử lý đúng, không thiếu/trùng | Phát hiện lỗi silent correctness mà metrics HTTP không thấy |

**Sai lầm phổ biến:** hai counter `accepted` và `completed` đo trong cùng 5 phút không nhất thiết cân bằng vì job có thể hoàn tất muộn hoặc đã được nhận từ cửa sổ trước. Muốn tính tỷ lệ hoàn tất đúng hạn, tốt nhất gắn theo **cohort thời điểm tiếp nhận và deadline của từng job** rồi phát kết quả cuối, hoặc sử dụng phép đo phù hợp với vòng đời nghiệp vụ.

### 8.2. Các trường hợp cần điều tra riêng

- Consumer vẫn heartbeat nhưng xử lý cùng một job lặp lại.
- Một shard không có consumer; tổng throughput vẫn cao nhờ shard khác.
- Dead-letter queue tăng chậm nhưng chưa có cảnh báo.
- Retry vô hạn làm tăng latency và lặp side effect.
- Cơ chế “at least once” phát trùng; xử lý thiếu idempotency dẫn đến kết quả sai.
- Cache của kết quả báo cáo còn trả bản cũ, khiến người dùng không thấy báo lỗi.

Không replay hàng loạt job thanh toán hoặc giao dịch tài chính nếu chưa hiểu **idempotency, thứ tự sự kiện và trạng thái đối soát**. Một biện pháp giảm backlog có thể gây hậu quả lớn hơn lỗi ban đầu.

## 9. Khi nào cần kích hoạt incident?

**Severity là mức độ tác động/rủi ro, không phải trạng thái đỏ hay xanh của dashboard.** Một partial failure ảnh hưởng 2% người dùng vẫn có thể nghiêm trọng nếu đó là nhóm phải thanh toán, đăng nhập hoặc nhận dữ liệu an toàn quan trọng.

Đánh giá có hệ thống:

1. **Hành trình trọng yếu nào bị ảnh hưởng?** Có còn workaround an toàn không?
2. **Quy mô:** số người hoặc thao tác, tỷ trọng giao dịch, vùng/tenant/provider cụ thể, mức độ tin cậy của ước tính.
3. **Mức độ hỏng:** toàn phần, chậm, sai dữ liệu, fallback kém chất lượng hay nguy cơ mất/tạo trùng giao dịch.
4. **Diễn biến:** bắt đầu từ khi nào, tăng hay giảm, có lan sang các cohort khác không?
5. **Rủi ro:** tính đúng đắn, tổn thất khó đảo ngược, bảo mật, dữ liệu cá nhân, nghĩa vụ dịch vụ và khả năng lan rộng.
6. **Điều phối:** ai là service owner, đầu mối trực, đối tác liên quan và người phụ trách truyền thông?

| Tình huống | Đánh giá sơ bộ | Lưu ý |
| --- | --- | --- |
| 2% request bị chậm 100 ms, không vượt giới hạn trải nghiệm, có capacity dự phòng | Có thể theo dõi và điều chỉnh nếu chưa có tác động đáng kể | Kiểm tra xu hướng, tránh page không cần thiết |
| 2% checkout có khả năng thu tiền hai lần | Escalate khẩn theo quy trình thích hợp | Số lượng nhỏ không làm rủi ro thấp |
| Một region trả dữ liệu cũ nhiều giờ | Đánh giá tác động theo loại dữ liệu, người dùng và tính bắt buộc về freshness | HTTP 200 không có nghĩa dữ liệu đúng |
| Chỉ một đối tác xác thực không hoạt động, ảnh hưởng khách hàng doanh nghiệp trọng yếu | Có thể cần Incident Command tùy SLA và phạm vi | Không chỉ đánh giá theo tỷ lệ traffic chung |
| Toàn hệ thống chuyển sang fallback thiếu tính năng phụ nhưng SLO chính vẫn đạt | Có thể là brownout có chủ đích; theo dõi và truyền thông tương ứng | Phải biết fallback có phù hợp cam kết hay không |

Ngưỡng `SEV1`/`SEV2` cụ thể phụ thuộc chính sách tổ chức. Không tự suy severity từ một tỷ lệ hoặc một tên cảnh báo. Các sự cố nghi ngờ bảo mật, mất dữ liệu hoặc tổn thất lớn cần kích hoạt tuyến chuyên biệt nếu tổ chức quy định.

## 10. Quy trình triage từ triệu chứng đến giảm thiểu

```mermaid
flowchart TD
    A[SLI cục bộ giảm / synthetic lỗi / phản ánh người dùng] --> B[Kiểm tra dữ liệu giám sát có đáng tin?]
    B -- Thiếu hoặc trễ --> C[Xác minh probe / collector và dùng nguồn độc lập]
    B -- Có --> D[Xác định thời điểm, hành trình và cohort bị ảnh hưởng]
    C --> D
    D --> E[So sánh cohort lỗi với cohort khỏe]
    E --> F[Đối chiếu deploy, flag, region, provider, shard]
    F --> G[Logs / traces / sự kiện nghiệp vụ]
    G --> H[Giả thuyết và biện pháp giảm thiểu]
    H --> I[Đo lại SLI và synthetic theo cohort]
    I --> J{Kết quả nghiệp vụ và backlog đã đúng?}
    J -- Chưa --> E
    J -- Đúng --> K[Truyền thông, xác nhận hồi phục, hậu kiểm]
```

### 10.1. Checklist 15 phút đầu

> 15 phút là **khung diễn tập minh họa**, không phải hạn phản ứng chung cho mọi tổ chức; các dấu hiệu nguy cơ cao cần được xử lý ngay theo chính sách.

1. **Ghi triệu chứng:** thao tác gì sai, ai bị ảnh hưởng, người báo đầu tiên, thời điểm quan sát và mức độ chắc chắn.
2. **Kiểm tra độ tin cậy đo lường:** metric có mẫu mới, probe còn chạy, client events có bị chặn, dữ liệu đến trễ không?
3. **Cắt theo chiều ảnh hưởng:** route, region, provider, app version, tenant group, worker shard, feature flag.
4. **Đối chiếu vùng khỏe:** chỉ so sánh cùng hành trình và thời gian; khác biệt là manh mối, chưa phải nguyên nhân.
5. **Xem timeline thay đổi:** deploy, config, flag, release client, DNS, chứng chỉ, phiên bản dependency, job theo lịch.
6. **Mở trace/log có liên quan:** chọn mẫu thuộc cohort lỗi; kiểm tra timeout, retry, fallback, stale read, dead letter và nguyên nhân trạng thái sai.
7. **Ước lượng tác động và quyết định điều phối:** service owner/on-call ghi nhận, mở incident hoặc theo dõi có người chịu trách nhiệm; không chờ chắc chắn nguyên nhân mới mở nếu rủi ro đáng kể.
8. **Đề xuất giảm thiểu an toàn:** rollback, giới hạn rollout, điều hướng lưu lượng, failover, tạm tắt chức năng lỗi, xử lý backlog có kiểm soát.
9. **Định nghĩa điều kiện phục hồi trước khi đóng:** SLI cohort, hành trình synthetic, dữ liệu đúng/fresh và lượng công việc tồn được xử lý.

Một điểm rất hữu ích khi triage là **so sánh đối chứng**: yêu cầu thất bại và thành công cùng thời gian nhưng khác phiên bản/vùng/provider; không cần vội khẳng định deploy mới là nguyên nhân nếu chưa đủ bằng chứng.

### 10.2. Điều cần tránh khi ứng phó

- **Không gửi thêm retry vô hạn** khi dependency quá tải: retry có thể nhân lưu lượng, làm lỗi lan rộng.
- **Không chuyển toàn bộ traffic sang vùng còn lại** nếu chưa kiểm tra capacity, dữ liệu đồng bộ và khả năng tải đột biến.
- **Không rollback schema dữ liệu một cách tùy tiện** nếu phiên bản cũ không tương thích dữ liệu mới.
- **Không dọn queue hoặc DLQ chỉ để dashboard trở lại xanh**; cần giữ và xử lý giao dịch quan trọng theo runbook.
- **Không khẳng định hồi phục sau một synthetic pass** hoặc chỉ vì CPU giảm; phải kiểm tra cohort và kết quả nghiệp vụ.
- **Không chia sẻ trace/log có PII, token, dữ liệu thanh toán** trên kênh incident dùng chung.

## 11. Case study: một phương thức thanh toán âm thầm thất bại

### 11.1. Bối cảnh giả định

Dịch vụ checkout hỗ trợ provider A và B. Provider B chiếm 2% lưu lượng; sau thay đổi cấu hình callback, một phần giao dịch qua B chỉ nằm ở trạng thái pending dù gateway đã trả HTTP 202. Các pod đều khỏe. Bộ cảnh báo hiện tại theo HTTP 5xx, CPU và latency của endpoint nhận yêu cầu.

Toàn bộ mốc, số đo và tên nhóm ở đây là **dữ liệu học tập giả định**.

| Mốc | Dữ liệu quan sát | Diễn giải và hành động |
| --- | --- | --- |
| **09:00** | SLI checkout toàn cục 99,95%; cả hai provider bình thường | Baseline trước thay đổi |
| **09:05** | Cấu hình callback của provider B được triển khai | Ghi change marker; chưa kết luận có lỗi |
| **09:10** | HTTP 5xx vẫn gần 0,1%; CPU 35%; provider B completion giảm còn 65% | Nếu có SLI theo provider sẽ phát hiện trực tiếp |
| **09:13** | Hỗ trợ nhận báo cáo “đã trừ tiền nhưng đơn pending” | Bổ sung tín hiệu kết quả người dùng |
| **09:15** | Synthetic thử provider B không nhận xác nhận đúng hạn; queue depth chung không tăng | Xác minh lỗi hành trình cục bộ, nghi ngờ consumer/callback |
| **09:18** | Logs có `callback_signature_rejected`; trace cho thấy API tiếp nhận nhưng không có event hoàn tất sau callback | Nêu giả thuyết và kích hoạt điều phối theo mức tác động |
| **09:25** | Khôi phục cấu hình tương thích, kiểm soát retry và idempotency | Giảm thiểu, theo dõi có phát sinh giao dịch trùng không |
| **09:40** | SLI provider B tăng về ngưỡng chấp nhận, probe qua lại; vẫn còn giao dịch pending | Chưa đóng incident, tiếp tục đối soát backlog |
| **10:05** | Các giao dịch tồn được xác nhận và xử lý theo bảng đối soát | Xác nhận phục hồi nghiệp vụ, cập nhật người dùng/đối tác |

### 11.2. Cách một chỉ số chung che vấn đề

Nếu trong 10 phút có 98.000 checkout qua A thành công 100% và 2.000 checkout qua B chỉ thành công 65%, tỷ lệ toàn cục là:

\[
\frac{98\,000 + 0.65 \times 2\,000}{100\,000} = 99.3\%
\]

Con số toàn cục 99,3% vẫn là suy giảm đáng kể nếu SLO 99,9%, nhưng nó **không cho biết nguyên nhân và nhóm tác động**. Với dashboard đặt ngưỡng thô hoặc hệ có nhiễu cao, một lỗi chỉ chiếm phần nhỏ lưu lượng có thể chưa kích hoạt đúng tuyến cảnh báo; dù vậy 700 giao dịch qua B đã không đạt. Tỷ lệ theo provider là 65%, phản ánh rõ hơn mức độ nghiêm trọng cho nhóm này.

### 11.3. Gắn kết với Incident Command

- **Detection:** cảnh báo về completion rate của provider B hoặc support/synthetic xác nhận.
- **Severity:** đánh giá theo số giao dịch, tổn thất tiềm ẩn, nguy cơ thanh toán trùng, thời gian pending và khả năng lan sang provider A.
- **Incident Commander:** phân công kỹ sư checkout, người xử lý đối soát, đầu mối hỗ trợ/đối tác; chốt chu kỳ cập nhật.
- **Investigation:** metric phân nhóm, thay đổi config, logs chữ ký, trace callback và trạng thái cuối.
- **Mitigation:** phục hồi config, chặn retry không an toàn, đối soát giao dịch, kiểm chứng không tính phí hai lần.
- **Communication:** nói rõ chức năng và nhóm bị ảnh hưởng, hướng dẫn người dùng không thanh toán lại nếu chưa biết trạng thái; không khẳng định nguyên nhân trước khi có bằng chứng.
- **Recovery:** SLI và synthetic phục hồi bền vững **và** các giao dịch pending được xử lý, đối soát hoàn tất.
- **Postmortem:** xác định vì sao metric HTTP không phản ánh kết quả nghiệp vụ, ai có quyền cập nhật cấu hình callback, cách diễn tập ca provider B bị lỗi và owner sửa dashboard/runbook.

## 12. Đọc sai tín hiệu: các bẫy thường gặp

| Bẫy | Kết luận sai có thể xuất hiện | Cách kiểm tra đúng hơn |
| --- | --- | --- |
| **Chỉ xem tổng traffic** | “99% thành công nên không sao” | Phân tích cohort quan trọng, số thao tác thất bại và tính chất nghiệp vụ |
| **Trung bình latency thấp** | “Tất cả người dùng đều nhanh” | Tỷ lệ vượt ngưỡng, tail latency, client timeout |
| **HTTP 200/202** | “Giao dịch đã hoàn tất” | Đo trạng thái cuối, correctness, freshness, deadline |
| **Pod Ready / CPU bình thường** | “Dịch vụ khỏe” | Kiểm tra SLI người dùng và dependency theo luồng |
| **Queue depth bằng 0** | “Không có backlog” | Kiểm tra tuổi job pending, DLQ, ack nhầm và đối soát |
| **Không có lỗi trong log** | “Không xảy ra lỗi” | Kiểm tra log ingestion, coverage, nghiệp vụ không phát exception |
| **Một synthetic pass** | “Mọi vùng và nền tảng đã ổn” | Probe đa vùng, khác thiết bị/phiên bản và RUM |
| **Canary mới 1% lưu lượng** | “Mẫu quá nhỏ để cần quan tâm” | Nếu lỗi ảnh hưởng correctness hoặc giao dịch không đảo ngược, xử lý theo rủi ro |
| **Rollback xong CPU giảm** | “Incident đã kết thúc” | Theo dõi SLI cohort, backlog, dữ liệu sai và tác động tồn |
| **Tỷ lệ lỗi tăng lúc traffic rất ít** | “Chắc chắn outage lớn” | Xem số mẫu, số thao tác lỗi, bằng chứng độc lập và criticality |
| **Tỷ lệ lỗi bằng 0 khi không có request** | “SLO đang đạt” | Phân biệt không có lưu lượng, mất instrumentation và thành công thực tế |
| **Tỷ lệ thấp vì người dùng ngừng thử lại** | “Sự cố tự giảm” | Xem conversion, số lượt bắt đầu hành trình, phản ánh người dùng và synthetic |

## 13. Runbook phát hiện lỗi một phần

Mẫu dưới đây có thể điều chỉnh cho từng dịch vụ, nhưng phải gắn dashboard, owner và phương án giảm thiểu thực tế.

```text
RUNBOOK: suspected partial failure / silent degradation

TRIGGER
- Cohort SLI dưới ngưỡng hoặc burn rate tăng bất thường
- Synthetic E2E thất bại tại một điểm/vùng
- Business outcome/freshness/fallback có sai lệch
- Support/partner báo triệu chứng có bằng chứng

VERIFY
1. Telemetry còn gửi dữ liệu? Khoảng thời gian và mẫu số?
2. Hành trình bị lỗi, cohort, thời điểm, số thao tác ảnh hưởng?
3. Đối chiếu client/RUM, synthetic, domain outcome.
4. So sánh cohort lỗi với cohort khỏe.
5. Mở trace/log và timeline thay đổi gần thời điểm phát sinh.

ESCALATE
- Đánh giá tác động, rủi ro dữ liệu/giao dịch/an toàn và phạm vi.
- Báo on-call/Incident Commander theo quy trình severity.
- Phân công owner kỹ thuật và đầu mối truyền thông.

MITIGATE
- Phương án rollback / thu hẹp rollout / chuyển tuyến đã kiểm chứng.
- Kiểm soát retry, idempotency, queue, đối soát.
- Ghi lại hành động, thời điểm, người thực hiện và bằng chứng.

RECOVER
- Cohort SLI trở lại mức chấp nhận trong cửa sổ đại diện.
- Synthetic chạy qua hành trình lỗi trên các vùng/nhóm liên quan.
- Dữ liệu đúng và đủ mới; backlog, job pending, giao dịch tồn
  được xử lý hoặc có phương án theo dõi rõ ràng.
- Support/đối tác xác nhận không còn triệu chứng mới đáng kể.
- Cập nhật trạng thái và đóng incident theo quyết định điều phối.

AFTERWARD
- Tạo postmortem không đổ lỗi, bổ sung SLI, cảnh báo, runbook.
- Giao action item có owner, thời hạn và điều kiện nghiệm thu.
- Diễn tập lại ca lỗi cục bộ và mất telemetry.
```

**Truyền thông:** Khi chỉ một cohort bị ảnh hưởng, thông báo nên mô tả **đúng nhóm và chức năng** đã xác nhận thay vì gọi toàn hệ thống “sập”. Tuy nhiên, không khẳng định “chỉ nhóm X bị ảnh hưởng” nếu vẫn đang điều tra phạm vi. Báo thời điểm cập nhật tiếp, workaround đã kiểm tra và những hậu quả chưa xử lý xong.

## 14. Bài thực hành: phát hiện lỗi chỉ ở một vùng báo cáo

### 14.1. Đề bài

Hệ thống báo cáo dữ liệu có 3 region. Mỗi 5 phút, pipeline nhận bản ghi mới và cập nhật báo cáo. Sau thay đổi định tuyến consumer, dữ liệu ở `region-c` bị chậm 50 phút, trong khi `region-a` và `region-b` vẫn mới. API trả 200, latency p95 toàn cục 120 ms, CPU trung bình 25%, queue depth chung thấp. Một khách hàng doanh nghiệp ở region-c báo “báo cáo hôm nay thiếu giao dịch”.

Giả định:

| Vùng | Số người dùng hoạt động | Tuổi dữ liệu mới nhất | API 5xx | Synthetic kiểm tra chỉ HTTP 200 |
| --- | ---: | ---: | ---: | --- |
| region-a | 15.000 | 2 phút | 0,1% | Pass |
| region-b | 20.000 | 3 phút | 0,1% | Pass |
| region-c | 500 | **50 phút** | 0,1% | Pass |

**Nhiệm vụ:**

1. Giải thích vì sao metric và synthetic hiện tại không báo lỗi.
2. Định nghĩa một SLI freshness, một SLI completeness và phép kiểm tra kết quả nghiệp vụ cho báo cáo.
3. Chọn cách phân nhóm để phát hiện region-c mà vẫn giữ cardinality hợp lý.
4. Thiết kế cảnh báo có thể hành động; nêu cách kiểm tra sự cố chỉ ở vùng này và cách phát hiện telemetry bị mất.
5. Liệt kê năm thao tác triage, chỉ ra bằng chứng cần thu trước khi chọn rollback, failover hoặc replay dữ liệu.
6. Đề xuất điều kiện đóng incident, thông điệp cập nhật và ít nhất hai action item postmortem.

### 14.2. Gợi ý lời giải

- **Nguyên nhân bị bỏ sót:** API vẫn trả 200 với dữ liệu cũ, metric CPU/HTTP không đo freshness, synthetic chỉ kiểm tra giao thức. Tổng latency thấp vì cache trả nhanh.
- **Freshness SLI:** tỷ lệ bản cập nhật của mỗi region có dữ liệu tới hạn không chậm hơn 5 phút so với nguồn (hoặc tuổi dữ liệu mới nhất không vượt ngưỡng nếu bản cập nhật liên tục). Cần phân biệt thời điểm nguồn có dữ liệu và thời điểm báo cáo hiển thị.
- **Completeness SLI:** tỷ lệ bản ghi/batch dự kiến đã xuất hiện chính xác trong báo cáo theo watermark/cohort nguồn; đối soát số bản ghi, tổng giá trị và khóa nghiệp vụ, không chỉ count job completed.
- **Phân nhóm:** `pipeline`, `region`, `result`, không thêm ID giao dịch làm metric label. Có dashboard drill-down riêng cho batch/tài khoản khi cần.
- **Cảnh báo:** region-c freshness > ngưỡng nhiều chu kỳ hoặc SLI không đạt; kèm missing metric/exporter health. Synthetic cần kiểm tra timestamp hoặc fixture đã biết thay vì chỉ status code.
- **Triage:** xem mốc thay đổi định tuyến, assignment consumer của region-c, queue lag/DLQ, watermark và output đối soát, log/trace xử lý batch; đối chiếu region-a/b làm nhóm kiểm chứng.
- **Mitigation:** cân nhắc rollback hoặc tái cân bằng consumer, sau khi xác minh trạng thái và khả năng xử lý lại không trùng; không replay mù quáng.
- **Recovery:** dữ liệu region-c bắt kịp nguồn, kiểm tra completeness, synthetic freshness qua và báo cáo của khách hàng phản ánh đúng; theo dõi ít nhất đủ các chu kỳ cập nhật theo runbook.
- **Postmortem:** bổ sung SLI freshness theo region, synthetic xác minh nội dung, giám sát assignment/shard, runbook replay có idempotency và diễn tập kịch bản bị stale.

### 14.3. Checklist triển khai thực tế

- [ ] Đã liệt kê các hành trình và nhóm người dùng có thể hỏng độc lập.
- [ ] Mỗi hành trình có SLI đo **kết quả cuối**, không chỉ HTTP/pod health.
- [ ] Có dashboard và cảnh báo theo region, version, provider hoặc nhóm có giá trị nghiệp vụ.
- [ ] Có số mẫu, điều kiện absent/no traffic và cách xác minh telemetry health.
- [ ] Có tín hiệu tail latency, fallback/retry, freshness, correctness và completion với các dịch vụ cần thiết.
- [ ] Có synthetic nhiều điểm đo hoặc RUM đủ phân biệt sự cố ở một nhóm client/vùng.
- [ ] Có đường liên kết metric → log/trace → thay đổi triển khai → kết quả nghiệp vụ.
- [ ] Runbook nêu ai quyết định mức incident, điều kiện giảm thiểu an toàn, điều kiện xác nhận hồi phục và truyền thông.
- [ ] Đã diễn tập lỗi chỉ ở một shard/provider, lỗi stale data và ca dashboard tổng thể xanh giả.

## 15. Ghi nhớ

**Lỗi một phần và suy giảm âm thầm thường xảy ra ở nơi phép đo tổng hợp không nhìn tới.** Dịch vụ vẫn có thể trả 200, pod vẫn Ready, CPU ổn và synthetic đơn giản vẫn pass, nhưng một nhóm người dùng không hoàn tất được tác vụ, nhận dữ liệu cũ hoặc kết quả sai. Để phát hiện đáng tin cậy, hãy đo **kết quả từ phía người dùng**, phân nhóm theo những ranh giới có thể lỗi độc lập, kiểm tra độ mới và độ tin cậy telemetry, dùng logs/traces để tìm nguyên nhân, rồi chỉ xác nhận khôi phục khi **từng nhóm bị ảnh hưởng** đã trở về mức chất lượng chấp nhận và các hậu quả tồn đã được xử lý.
