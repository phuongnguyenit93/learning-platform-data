# Thiết lập cảnh báo vận hành cho password hashing

Hệ thống lưu và xác minh mật khẩu cần được giám sát liên tục vì một lỗi nhỏ ở luồng xác thực có thể làm người dùng không đăng nhập được, khiến tài nguyên máy chủ cạn kiệt hoặc làm suy yếu khả năng bảo vệ thông tin xác thực. Cảnh báo vận hành giúp đội ngũ phát hiện sớm các thay đổi như thời gian xác minh tăng, lỗi truy cập kho hash, thiếu bộ nhớ khi chạy Argon2id, sự cố với pepper hoặc một đợt thử mật khẩu bất thường.

Một cảnh báo tốt chỉ được gửi khi có tín hiệu đủ tin cậy cho thấy ai đó cần hành động. Cảnh báo phải nêu rõ điều gì đang xảy ra, mức độ ảnh hưởng, dịch vụ liên quan và bước điều tra đầu tiên. Nếu chỉ gửi thông báo cho mỗi lần người dùng nhập sai mật khẩu, hệ thống sẽ tạo quá nhiều nhiễu và làm che khuất sự cố thực sự.

## 1. Xác định điều cần được cảnh báo

Hãy bắt đầu từ các rủi ro của toàn bộ luồng xác thực. Password hashing là một công đoạn có chi phí tính toán cao; Argon2id còn sử dụng bộ nhớ đáng kể. Vì vậy, một thay đổi lưu lượng hoặc cấu hình có thể làm tăng độ trễ và hàng đợi dù endpoint vẫn trả phản hồi thành công.

Các nhóm tín hiệu chính gồm:

| Nhóm | Điều cần theo dõi | Tác động khi có sự cố |
|---|---|---|
| Khả năng phục vụ | Tỷ lệ đăng nhập thành công, lỗi nội bộ, timeout và độ trễ | Người dùng không thể đăng nhập hoặc phải chờ lâu |
| Tài nguyên KDF | CPU, bộ nhớ, số phép verify đồng thời, hàng đợi và OOM | Worker bị bão hòa, tiến trình bị dừng hoặc các request khác bị ảnh hưởng |
| Kho thông tin xác thực | Lỗi đọc/ghi hash, timeout cơ sở dữ liệu và lỗi kết nối | Không thể tải hoặc cập nhật hash để xác minh mật khẩu |
| Khóa và pepper | Lỗi truy cập KMS/HSM, phiên bản khóa không khả dụng, lỗi giải mã pepper | Không thể xác minh hoặc nâng cấp hash phụ thuộc khóa |
| Chính sách hash | Tỷ lệ hash dùng thuật toán/tham số cũ, lỗi rehash khi đăng nhập | Quá trình chuyển đổi sang cấu hình an toàn bị đình trệ |
| Lạm dụng xác thực | Tăng bất thường của request thất bại, rate limit và nguồn gửi | Có thể đang xảy ra thử mật khẩu hoặc credential stuffing |
| Hệ thống cảnh báo | Mất dữ liệu metric, exporter ngừng hoạt động, thông báo không được gửi | Sự cố có thể xảy ra mà không ai nhận được tín hiệu |

Phân biệt rõ **mật khẩu không khớp** với **lỗi nội bộ khi xác minh**. Người dùng nhập sai mật khẩu là kết quả nghiệp vụ bình thường. Timeout cơ sở dữ liệu, lỗi thư viện KDF, thiếu bộ nhớ hoặc không truy cập được pepper mới là lỗi vận hành. Gộp hai loại này vào cùng một bộ đếm sẽ khiến cảnh báo khó diễn giải và dễ gây báo động giả.

## 2. Chuẩn hóa metric và log

Trước khi tạo rule, cần thống nhất tên và ý nghĩa của metric. Ví dụ, dịch vụ có thể xuất các metric sau:

| Metric minh họa | Loại dữ liệu | Mục đích |
|---|---|---|
| `password_verify_operations_total` | Counter, nhãn `result` | Đếm lượt verify thành công, mật khẩu không khớp và lỗi nội bộ |
| `password_verify_duration_seconds` | Histogram | Đo thời gian chạy hàm verify, có thể tính p50/p95/p99 |
| `password_verify_inflight` | Gauge | Số phép verify đang chạy |
| `password_verify_queue_depth` | Gauge | Số yêu cầu đang chờ worker KDF |
| `password_hash_store_operations_total` | Counter, nhãn `result` | Đếm lỗi đọc hoặc ghi bản ghi hash |
| `password_pepper_operations_total` | Counter, nhãn `result` | Theo dõi lỗi truy cập khóa/pepper qua KMS hoặc HSM |
| `password_hash_rehash_operations_total` | Counter, nhãn `result` | Theo dõi kết quả nâng cấp hash sau đăng nhập thành công |
| `password_hash_records` | Gauge, nhãn `algorithm` và `policy_version` | Ước lượng số hash theo thuật toán hoặc phiên bản chính sách |
| `password_rate_limit_decisions_total` | Counter, nhãn `decision` và `scope` | Theo dõi request được cho phép hoặc bị giới hạn |

Các tên trên là ví dụ; khi triển khai, hãy dùng tên metric thực tế của hệ thống và giữ ý nghĩa nhất quán giữa các phiên bản dịch vụ. Không thêm mật khẩu, hash, email, tên đăng nhập, token, IP hoặc ID người dùng vào nhãn metric. Những giá trị này có thể làm lộ dữ liệu và tạo cardinality rất lớn. Chỉ dùng nhãn có tập giá trị nhỏ như `result`, `algorithm`, `policy_version`, `scope` hoặc `dependency`.

Log phục vụ điều tra cần có mã tương quan không chứa thông tin xác thực, thời điểm, phiên bản dịch vụ, loại lỗi và dependency liên quan. Không ghi mật khẩu đầu vào, chuỗi hash đầy đủ, pepper, khóa bí mật hoặc token. Quyền truy cập log và thời hạn lưu phải phù hợp với mức nhạy cảm của dữ liệu.

## 3. Thiết kế ngưỡng và mức độ cảnh báo

Không chọn ngưỡng chỉ vì một con số có vẻ hợp lý. Hãy đo đường cơ sở trong điều kiện lưu lượng bình thường, theo dõi thay đổi theo giờ cao điểm và đặt ngưỡng dựa trên SLO, năng lực phần cứng cùng mức ảnh hưởng tới người dùng. Ngưỡng cần có thời gian duy trì tối thiểu để tránh cảnh báo do một đỉnh tải ngắn.

Có thể phân chia mức độ như sau:

- **Critical:** xác thực gần như không hoạt động, dependency thiết yếu không truy cập được trên diện rộng, worker liên tục OOM hoặc có nguy cơ mất khả năng phục vụ. Cần đánh thức người trực và bắt đầu xử lý ngay.
- **Warning:** độ trễ, hàng đợi hoặc tỷ lệ lỗi đang xấu đi nhưng dịch vụ vẫn phục vụ được. Cần điều tra trong ca trực và theo dõi xu hướng.
- **Info:** sự kiện phục vụ theo dõi như bắt đầu rollout chính sách hash mới hoặc tỷ lệ hash cũ thay đổi. Thường hiển thị trên dashboard hoặc báo cáo định kỳ, không cần gửi thông báo khẩn.

Một rule thường cần có đủ bốn phần: điều kiện, cửa sổ thời gian, mức độ và hành động tiếp theo. Chẳng hạn, tỷ lệ lỗi nội bộ vượt ngưỡng trong 5 phút và có đủ số lượng request sẽ đáng tin hơn việc chỉ có một lỗi đơn lẻ. Cần thêm điều kiện lưu lượng tối thiểu để tránh tỷ lệ phần trăm tăng vọt khi mẫu số quá nhỏ.

## 4. Các cảnh báo nên có

### Lỗi xác minh mật khẩu

Theo dõi riêng kết quả `success`, `mismatch` và `error`. Cảnh báo khi tỷ lệ `error` tăng cao trong một khoảng thời gian và số lượt verify đủ lớn. Nếu `mismatch` tăng nhưng `error` ổn định, đó có thể là thay đổi hành vi đăng nhập hoặc hoạt động thử mật khẩu; cần đối chiếu thêm rate limit và các tín hiệu bảo mật.

Ví dụ PromQL minh họa cho tỷ lệ lỗi nội bộ:

```promql
sum(rate(password_verify_operations_total{result="error"}[5m]))
/
clamp_min(sum(rate(password_verify_operations_total[5m])), 0.001)
> 0.02
```

Trong rule thực tế, kết hợp điều kiện về số lượt verify trong cửa sổ và thời gian `for`, ví dụ chỉ cảnh báo khi tỷ lệ lỗi trên 2% duy trì 5 phút và có đủ lưu lượng. Mức 2% chỉ là giá trị minh họa; cần hiệu chỉnh theo SLO và đường cơ sở. Nếu lỗi chỉ tập trung ở một dependency, tạo nhãn phân loại an toàn để tìm đúng thành phần.

### Độ trễ xác minh tăng

Dùng histogram để theo dõi p95 và p99 của `password_verify_duration_seconds`. Độ trễ tăng có thể đến từ việc tăng tham số chi phí của Argon2id/bcrypt/scrypt/PBKDF2, CPU bị tranh chấp, bộ nhớ thiếu, garbage collection hoặc máy chủ yếu hơn sau khi thay đổi hạ tầng.

Ví dụ truy vấn p99:

```promql
histogram_quantile(
  0.99,
  sum by (le) (rate(password_verify_duration_seconds_bucket[5m]))
)
```

So sánh với SLO hoặc đường cơ sở theo từng nhóm máy. Không dùng một ngưỡng thời gian duy nhất cho mọi môi trường nếu phần cứng và cấu hình KDF khác nhau. Khi độ trễ tăng, xem đồng thời CPU, bộ nhớ, số phép verify đang chạy và hàng đợi để tìm nguyên nhân.

### Worker KDF gần bão hòa

Đặt cảnh báo khi số phép verify đang chạy tiến sát giới hạn worker hoặc hàng đợi tăng liên tục. Ví dụ, nếu dịch vụ có giới hạn 40 phép verify đồng thời, mức sử dụng trên 80% trong nhiều phút có thể phát cảnh báo Warning. Nếu hàng đợi tiếp tục tăng và endpoint bắt đầu timeout, nâng mức độ theo tiêu chí sự cố của dịch vụ.

Với Argon2id, cần theo dõi bộ nhớ cùng CPU vì mỗi phép verify có thể tiêu thụ lượng bộ nhớ cấu hình đáng kể. Tăng concurrency mà không tính tổng memory cost có thể gây OOM. Đặt cảnh báo cho memory pressure, swap bất thường, OOM kill và số lần khởi động lại tiến trình.

### Lỗi kho hash và dependency khóa

Cảnh báo khi tỷ lệ lỗi đọc/ghi kho thông tin xác thực tăng, timeout vượt SLO hoặc kết nối bị cạn. Nếu hệ thống dùng pepper, cần cảnh báo lỗi truy cập KMS/HSM, lỗi lấy phiên bản khóa hiện hành và thời gian phản hồi bất thường. Phân biệt lỗi tạm thời có retry thành công với lỗi kéo dài làm đăng nhập thất bại.

Không ghi giá trị pepper hoặc khóa vào alert. Nội dung cảnh báo chỉ nên nêu tên dependency, vùng hoặc key version theo định danh nội bộ không nhạy cảm và mã lỗi đã chuẩn hóa.

### Quá trình nâng cấp hash bị đình trệ

Khi người dùng đăng nhập thành công, hệ thống có thể kiểm tra `needs_rehash` và nâng cấp hash theo chính sách hiện hành. Theo dõi số lần rehash thành công/thất bại, số bản ghi còn dùng thuật toán hoặc tham số cũ và xu hướng giảm theo thời gian.

Không nhất thiết phát cảnh báo khẩn chỉ vì còn hash cũ: tài khoản không hoạt động có thể chưa có lần đăng nhập để nâng cấp. Cần đặt mục tiêu chuyển đổi, theo dõi tiến độ và cảnh báo khi tỷ lệ rehash thất bại tăng hoặc tiến độ không đạt mốc đã cam kết. Nếu cần xử lý tài khoản lâu không hoạt động, dùng quy trình riêng như yêu cầu đặt lại mật khẩu theo chính sách.

### Dấu hiệu thử mật khẩu bất thường

Theo dõi tỷ lệ đăng nhập thất bại, số quyết định rate limit, phân bố nguồn gửi và số tài khoản bị nhắm tới trong cùng khoảng thời gian. Một nguồn gửi có nhiều lần thất bại có thể là dò đoán; nhiều tài khoản cùng bị thử từ nhiều nguồn có thể gợi ý credential stuffing. Kết hợp nhiều tín hiệu và ngưỡng theo hành vi để giảm cảnh báo nhầm do người dùng quên mật khẩu hoặc sự cố ứng dụng khách.

Không gửi alert riêng cho từng lần đăng nhập sai. Tổng hợp theo cửa sổ thời gian và dùng log sự kiện có kiểm soát để điều tra khi cần. Các giới hạn theo tài khoản, IP và toàn dịch vụ cần được đo cùng nhau vì chỉ dựa vào IP có thể bỏ sót hoạt động phân tán, còn chỉ dựa vào tài khoản có thể ảnh hưởng người dùng hợp lệ.

## 5. Ví dụ bộ rule cảnh báo

Bảng dưới đây là điểm khởi đầu để thiết kế rule. Các ngưỡng phải được thay bằng số liệu thực tế của dịch vụ.

| Tên cảnh báo | Điều kiện minh họa | Mức độ | Hành động đầu tiên |
|---|---|---|---|
| VerifyInternalErrorRateHigh | Tỷ lệ lỗi nội bộ trên 2% trong 5 phút, có đủ request | Critical hoặc Warning tùy SLO | Kiểm tra phiên bản deploy, log lỗi và dependency |
| VerifyLatencyP99High | p99 vượt SLO trong 10 phút | Warning | Đối chiếu CPU, memory, concurrency và tham số KDF |
| KdfQueueGrowing | Hàng đợi tăng liên tục hoặc worker sử dụng trên 80% công suất trong 5 phút | Warning | Kiểm tra lưu lượng, giới hạn concurrency và năng lực worker |
| KdfWorkerOutOfMemory | Có OOM kill hoặc tiến trình KDF khởi động lại lặp lại | Critical | Bảo vệ năng lực phục vụ, kiểm tra memory cost và concurrency |
| CredentialStoreUnavailable | Lỗi kết nối/timeout kho hash kéo dài vượt ngưỡng SLO | Critical | Kiểm tra cơ sở dữ liệu, mạng và connection pool |
| PepperServiceUnavailable | KMS/HSM không thể cung cấp thao tác khóa cần thiết | Critical | Kiểm tra trạng thái dependency và quyền truy cập khóa |
| RehashFailureRateHigh | Tỷ lệ rehash lỗi tăng kéo dài | Warning | Kiểm tra chính sách, thư viện KDF và kho lưu trữ |
| LegacyHashMigrationStalled | Số hash cũ không giảm theo mục tiêu chuyển đổi | Warning | Kiểm tra số tài khoản hoạt động và kế hoạch nâng cấp |
| AuthenticationAbuseSpike | Tín hiệu thất bại/rate limit tăng bất thường ở nhiều phạm vi | Warning | Đối chiếu nguồn gửi, tài khoản bị nhắm tới và biện pháp giảm thiểu |
| MonitoringDataMissing | Metric xác thực hoặc heartbeat exporter bị mất | Warning/Critical | Kiểm tra pipeline metric và chính exporter |

Ví dụ cấu hình Prometheus minh họa cho cảnh báo tỷ lệ lỗi:

```yaml
groups:
  - name: password-hashing
    rules:
      - alert: VerifyInternalErrorRateHigh
        expr: |
          (
            sum(rate(password_verify_operations_total{result="error"}[5m]))
            /
            clamp_min(sum(rate(password_verify_operations_total[5m])), 0.001)
          ) > 0.02
          and
          sum(increase(password_verify_operations_total[5m])) > 100
        for: 5m
        labels:
          severity: warning
          service: authentication
        annotations:
          summary: "Tỷ lệ lỗi nội bộ khi xác minh mật khẩu tăng"
          description: "Kiểm tra dịch vụ xác thực, worker KDF và dependency liên quan."
```

Đây là ví dụ cú pháp và metric giả định. Cần xác nhận metric đã được xuất, rule được Prometheus nạp thành công và hệ thống Alertmanager định tuyến đúng nhóm trực trước khi đưa vào sử dụng.

## 6. Viết nội dung alert có thể hành động

Một thông báo nên trả lời được bốn câu hỏi: sự cố gì, ảnh hưởng ở đâu, bắt đầu từ khi nào và người trực cần kiểm tra gì trước. Ví dụ:

```text
Alert: VerifyInternalErrorRateHigh
Severity: warning
Service: authentication
Environment: production
Observed: internal verify error rate 3.4% for 5 minutes
Impact: password verification requests are failing
First checks:
  1. Compare error rate by service version and instance.
  2. Check credential-store and KMS/HSM dependency health.
  3. Inspect sanitized error codes and recent deployments.
Runbook: /runbooks/authentication/password-verification
```

Nội dung thực tế cần dùng đường dẫn runbook và tên dịch vụ đúng với môi trường. Không đưa thông tin người dùng hoặc dữ liệu bí mật vào phần mô tả. Nếu alert được gộp theo dịch vụ, cần giữ đủ thông tin để người trực xác định phạm vi bị ảnh hưởng.

Mỗi alert nên có chủ sở hữu, mức độ, runbook, điều kiện tự hết và thời hạn đánh giá lại. Alert không còn tạo ra hành động hữu ích nên được điều chỉnh hoặc loại bỏ sau khi xác minh nguyên nhân, thay vì để tồn tại và làm người trực quen với cảnh báo.

## 7. Kiểm thử và vận hành hệ thống cảnh báo

Không chờ sự cố thật mới biết rule có hoạt động. Trước khi triển khai, hãy kiểm thử cả điều kiện kích hoạt lẫn đường đi của thông báo:

1. **Xác nhận metric:** tạo request thử nghiệm hợp lệ, sai mật khẩu và lỗi mô phỏng trong môi trường kiểm thử; xác nhận từng kết quả tăng đúng counter.
2. **Kiểm tra ngưỡng:** tạo chuỗi dữ liệu có tỷ lệ lỗi, độ trễ và hàng đợi ở dưới rồi vượt ngưỡng; xác nhận `for` và cửa sổ thời gian hoạt động như thiết kế.
3. **Kiểm tra phục hồi:** đưa số liệu về bình thường và xác nhận alert chuyển sang resolved; kiểm tra thời gian chờ và thông báo khi trạng thái thay đổi.
4. **Kiểm tra định tuyến:** gửi alert thử tới đúng kênh trực, xác nhận người nhận, mức độ ưu tiên và nội dung runbook.
5. **Kiểm tra mất dữ liệu:** dừng exporter hoặc làm gián đoạn pipeline metric trong staging; xác nhận cảnh báo `MonitoringDataMissing` phát hiện được việc không còn số liệu.
6. **Diễn tập runbook:** để người trực thực hiện các bước điều tra theo thông báo, ghi lại bước thiếu hoặc không còn đúng với hệ thống hiện tại.
7. **Rà soát sau triển khai:** theo dõi số alert, tỷ lệ cảnh báo sai, thời gian phát hiện và thời gian xử lý; điều chỉnh rule khi có bằng chứng từ vận hành.

Khi một cảnh báo kích hoạt, quy trình xử lý nên bắt đầu bằng xác định phạm vi và thời điểm bắt đầu, sau đó đối chiếu deploy gần nhất, lưu lượng đăng nhập, độ trễ KDF, CPU/bộ nhớ, hàng đợi và trạng thái dependency. Nếu cần giảm tải, chỉ thay đổi concurrency hoặc tham số KDF theo quy trình đã được kiểm thử; giảm chi phí băm tùy tiện có thể làm suy yếu khả năng chống đoán mật khẩu ngoại tuyến. Sau sự cố, ghi lại nguyên nhân gốc, tác động, thời gian phát hiện và thay đổi cần thực hiện để alert lần sau hữu ích hơn.

## 8. Tiêu chí hoàn tất

Hệ thống cảnh báo password hashing có thể xem là sẵn sàng khi:

- Có metric riêng cho kết quả verify thành công, mật khẩu không khớp và lỗi nội bộ.
- Có theo dõi độ trễ, concurrency, hàng đợi, CPU/bộ nhớ và lỗi OOM của worker KDF.
- Có cảnh báo cho lỗi kho hash và dependency quản lý pepper/khóa nếu hệ thống sử dụng chúng.
- Có theo dõi tiến độ nâng cấp hash và cảnh báo khi quá trình rehash gặp lỗi kéo dài.
- Có tín hiệu tổng hợp cho hoạt động thử mật khẩu bất thường, phối hợp với rate limit.
- Metric, log và nội dung alert không chứa mật khẩu, hash đầy đủ, pepper, khóa bí mật hoặc định danh cá nhân không cần thiết.
- Mỗi cảnh báo có ngưỡng, mức độ, chủ sở hữu và hướng dẫn xử lý; rule và đường gửi thông báo đã được kiểm thử.
- Có cảnh báo cho chính pipeline giám sát khi metric hoặc exporter bị mất.

Rà soát các rule sau khi thay đổi thuật toán, tham số KDF, phần cứng, lưu lượng, dependency hoặc chính sách đăng nhập. Một bộ cảnh báo tốt giúp đội ngũ nhận ra sớm suy giảm dịch vụ, xử lý sự cố có trọng tâm và duy trì khả năng xác minh mật khẩu an toàn theo thời gian.
