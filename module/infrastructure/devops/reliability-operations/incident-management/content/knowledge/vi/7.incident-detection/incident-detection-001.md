# Phát hiện sự cố từ chỉ số người dùng thay vì chỉ theo dõi tài nguyên

> **Phạm vi:** Quản lý sự cố dịch vụ (Incident Management) — giai đoạn phát hiện, đánh giá tác động và kích hoạt ứng phó. Bài học tập trung vào câu hỏi: *người dùng có đang thực hiện được điều họ cần, với chất lượng chấp nhận được hay không?*

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **triệu chứng người dùng nhìn thấy** với **tín hiệu sức khỏe của hạ tầng** và giải thích vì sao chỉ giám sát CPU, RAM, đĩa hay số pod không đủ để phát hiện sự cố dịch vụ.
2. Chọn và định nghĩa các chỉ số mức dịch vụ (**SLI**) cho hành trình quan trọng: thành công, độ trễ, tính đúng đắn, độ mới của dữ liệu và khả năng hoàn tất giao dịch.
3. Biến SLI và mục tiêu mức dịch vụ (**SLO**) thành cảnh báo có ngữ cảnh tác động, đồng thời hạn chế báo động giả, bỏ sót và tình huống lưu lượng quá thấp.
4. Sử dụng cảnh báo làm đầu vào để phân cấp mức độ ảnh hưởng, tổ chức Incident Command, truyền thông, xác nhận khôi phục và cải tiến runbook.

## 2. Từ "máy chủ đang khỏe" đến "người dùng đang gặp lỗi"

Giả sử dịch vụ thanh toán có CPU 32%, RAM 55%, không có pod bị restart và mọi máy chủ đều trả lời lệnh kiểm tra sức khỏe. Tuy nhiên, 15% người dùng vừa xác nhận đơn hàng không nhận được trạng thái thanh toán hoàn tất vì một hàng đợi callback bị tắc. Dashboard hạ tầng có thể vẫn xanh; với khách hàng, chức năng quan trọng nhất đang hỏng.

Tình huống ngược lại cũng xảy ra: CPU của một nhóm worker tăng lên 90% trong vài phút vì tác vụ xử lý theo lô, nhưng hệ thống tự mở rộng, độ trễ giao dịch không đổi và không ai bị ảnh hưởng. Nếu chỉ cảnh báo theo CPU, đội trực có thể bị đánh thức dù chưa có sự cố hướng người dùng.

**Nguyên tắc:** phát hiện và ưu tiên sự cố dựa trên **tác động tới người dùng hoặc cam kết dịch vụ**; dùng metric hạ tầng để chẩn đoán nguyên nhân, giải thích nguy cơ và dự báo sự cố sắp xảy ra. Hai nhóm tín hiệu bổ sung cho nhau.

| Nhóm tín hiệu | Trả lời câu hỏi | Ví dụ | Vai trò chủ yếu |
| --- | --- | --- | --- |
| **Triệu chứng người dùng (symptom)** | Người dùng có hoàn tất công việc không? | Tỷ lệ đặt hàng thành công, thời gian tải trang, phản hồi sai, dữ liệu chậm cập nhật | Phát hiện tác động, ưu tiên và xác nhận khôi phục |
| **Tín hiệu dịch vụ (service)** | Dịch vụ đang xử lý yêu cầu như thế nào? | Tỷ lệ lỗi tại API, độ trễ đầu cuối, hàng đợi quá hạn | Khoanh vùng thành phần có vấn đề |
| **Tín hiệu tài nguyên (cause/capacity)** | Vì sao có thể xảy ra lỗi, có nguy cơ cạn năng lực không? | CPU, RAM, dung lượng, connection pool, saturation | Điều tra nguyên nhân, ngăn sự cố dự báo trước |

Không phải mọi tín hiệu người dùng đều cần là KPI doanh thu. Với hệ thống nội bộ, "người dùng" có thể là kỹ sư gọi API, tác vụ CI/CD chờ kết quả hoặc một dịch vụ downstream phụ thuộc vào dữ liệu đúng hạn.

## 3. Định nghĩa điều "tốt" từ góc nhìn người dùng

### 3.1. Bắt đầu từ hành trình quan trọng

Hãy liệt kê 3–5 hành trình mà nếu hỏng sẽ tạo ra tổn thất đáng kể, ví dụ:

- **Đăng nhập:** người dùng hợp lệ xác thực được và vào trang chính.
- **Tìm kiếm:** truy vấn trả về kết quả có thể sử dụng trong khoảng thời gian chấp nhận được.
- **Đặt hàng/thanh toán:** một thao tác mua hàng được ghi nhận chính xác, không thu tiền hai lần và hiển thị trạng thái cuối cùng đúng hạn.
- **Nhận dữ liệu:** báo cáo hoặc pipeline công bố dữ liệu đầy đủ, đúng mốc thời gian yêu cầu.

Với từng hành trình, ghi rõ điểm bắt đầu, điều kiện hoàn tất, nhóm người dùng được tính, các lỗi thuộc trách nhiệm dịch vụ và thời gian chờ tối đa. Định nghĩa này quyết định metric có phản ánh đúng trải nghiệm hay không.

### 3.2. SLI, SLO và error budget

| Khái niệm | Ý nghĩa | Minh họa với hành trình thanh toán |
| --- | --- | --- |
| **SLI — Service Level Indicator** | Phép đo chất lượng thực tế từ các sự kiện hợp lệ | Tỷ lệ thao tác thanh toán hoàn tất đúng và trong 2 phút |
| **SLO — Service Level Objective** | Mục tiêu chất lượng trong một khoảng thời gian | Ít nhất 99,9% thao tác hợp lệ đạt SLI trong 30 ngày |
| **Error budget** | Phần sai lệch có thể chấp nhận theo SLO | Với SLO 99,9%, tối đa 0,1% thao tác hợp lệ có thể không đạt |
| **Burn rate** | Tốc độ tiêu hao ngân sách lỗi so với mức trung bình cho phép | Tỷ lệ thao tác lỗi 2% tương đương burn rate 20× đối với SLO 99,9% |

Với SLI dạng tỷ lệ:

\[
\text{SLI thành công}=\frac{\text{số thao tác hợp lệ đạt yêu cầu}}{\text{tổng số thao tác hợp lệ}}
\]

\[
\text{Tỷ lệ lỗi}=1-\text{SLI thành công},\qquad
\text{Burn rate}=\frac{\text{tỷ lệ lỗi quan sát được}}{1-\text{SLO}}
\]

Ví dụ, trong 10.000 thao tác thanh toán hợp lệ có 200 thao tác không hoàn tất đúng hạn: SLI là 98%, tỷ lệ lỗi 2%, tức tiêu hao ngân sách lỗi nhanh gấp 20 lần mức được phép với SLO 99,9%. Đây là tín hiệu mạnh dù đồ thị CPU vẫn bình thường.

> **Lưu ý:** SLO 99,9% và ngưỡng 2 phút ở đây chỉ là ví dụ. SLO thực tế phải dựa trên nhu cầu người dùng, cam kết dịch vụ, dữ liệu quá khứ và rủi ro kinh doanh; không sao chép một ngưỡng cho mọi hệ thống.

### 3.3. Chọn các loại SLI phù hợp

| Loại SLI | Cách hiểu từ phía người dùng | Ví dụ đo được | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Availability / success** | Thao tác hợp lệ có thành công không? | Số lượt đăng nhập hợp lệ thành công / tổng lượt đăng nhập hợp lệ | Chỉ tính HTTP 5xx; bỏ sót timeout, lỗi trình duyệt hoặc HTTP 200 nhưng giao dịch thất bại |
| **Latency** | Người dùng phải chờ bao lâu? | Tỷ lệ tìm kiếm có kết quả hữu ích trong 800 ms; p95 thời gian phản hồi | Chỉ đo thời gian xử lý nội bộ mà bỏ qua mạng, CDN, frontend và phụ thuộc ngoài |
| **Correctness** | Kết quả có đúng không? | Tỷ lệ đơn hàng có tổng tiền và trạng thái đúng | Đồng nhất HTTP 200 với kết quả đúng |
| **Freshness** | Thông tin có đủ mới không? | Tuổi bản cập nhật mới nhất không quá 5 phút | Pipeline vẫn chạy nhưng dữ liệu bị trễ nhiều giờ |
| **Completeness / durability** | Dữ liệu có đầy đủ và được lưu bền vững không? | Tỷ lệ sự kiện nhận được và xử lý đủ theo batch ID | Chỉ xem tốc độ xử lý hoặc trạng thái job xanh |
| **Critical journey** | Chuỗi bước quan trọng có hoàn tất không? | Tỷ lệ mua hàng thành công từ bước xác nhận đến khi nhận biên nhận | Mỗi API riêng lẻ xanh nhưng cả quy trình hỏng vì lỗi tích hợp |

Không cần áp dụng tất cả SLI cho mọi dịch vụ. Chọn một số ít chỉ số dễ diễn giải, có chủ sở hữu, đáng tin cậy và gắn trực tiếp với mục tiêu của hành trình.

## 4. Thiết kế phép đo phản ánh đúng người dùng

### 4.1. Xác định mẫu số, tử số và ranh giới trách nhiệm

Một câu "tỷ lệ thành công 99%" không đủ nếu không biết 99% của cái gì:

- **Mẫu số:** thao tác nào đủ điều kiện? Có tính yêu cầu từ bot, traffic kiểm thử, truy vấn không hợp lệ, người dùng bị từ chối quyền hợp lệ hay không?
- **Tử số:** thành công nghĩa là trả HTTP 2xx, có dữ liệu đúng, hay thực sự hoàn tất giao dịch trong thời gian cam kết?
- **Đơn vị đếm:** một yêu cầu HTTP, một lần thử, hay một thao tác nghiệp vụ logic? Retry tự động có thể khiến một thao tác người dùng sinh nhiều HTTP request.
- **Ranh giới:** đo từ trình duyệt, API gateway, dịch vụ xử lý hay khi giao dịch được xác nhận bởi đối tác?
- **Phân nhóm:** dịch vụ có nhiều vùng, tenant, thiết bị hoặc phiên bản ứng dụng không? Một nhóm nhỏ bị hỏng có thể bị che lấp trong trung bình toàn hệ thống.

Ví dụ: thao tác bị người dùng hủy trước khi gửi có thể không nằm trong mẫu số SLI thanh toán; thao tác đã gửi nhưng timeout và không rõ kết quả cần được theo dõi là *không đạt* cho đến khi có trạng thái cuối rõ ràng. Cách phân loại phải được thống nhất với nhóm sản phẩm và vận hành.

### 4.2. Lấy dữ liệu từ nhiều điểm quan sát

| Nguồn đo | Quan sát tốt | Điểm mù cần bù |
| --- | --- | --- |
| **RUM / client telemetry** (đo từ ứng dụng người dùng thật) | Lỗi JS, trải nghiệm tải trang, thiết bị/mạng, tỷ lệ bỏ cuộc | Trình duyệt bị chặn telemetry, lấy mẫu, ad blocker; người không tải được trang có thể không phát sự kiện |
| **API gateway / ingress** | Tỷ lệ lỗi, timeout, độ trễ ở ranh giới dịch vụ | Không biết chắc kết quả có đúng nghiệp vụ hay không |
| **Business / domain events** | Thanh toán được xác nhận, đơn được tạo, dữ liệu được xử lý | Sự kiện trễ, thiếu, xử lý trùng; KPI thay đổi còn do hành vi người dùng |
| **Synthetic monitoring** (giao dịch mô phỏng định kỳ) | Phát hiện khi ít người dùng thật, đo chuỗi bước cốt lõi | Không đại diện đủ mọi vùng, tài khoản, thiết bị và dữ liệu thật |
| **Tracing, logs, resource metrics** | Đường đi của giao dịch, nguyên nhân, dependency và saturation | Không thể tự chứng minh người dùng đã hoàn tất hành trình |

Một thiết kế mạnh thường kết hợp **SLI server-side** cho độ bao phủ, **RUM/synthetic** cho góc nhìn ngoài vào và **business events** cho kết quả cuối. Khi các nguồn mâu thuẫn, phải kiểm tra quy trình đo và chất lượng telemetry trước khi kết luận người dùng đã ổn.

### 4.3. Đo theo nhóm nhưng kiểm soát cardinality

Phân tích theo vùng triển khai, route chuẩn hóa, loại thiết bị, phiên bản ứng dụng hay tenant quan trọng có thể lộ ra sự cố mà tổng thể che mất. Ví dụ, tỷ lệ thành công chung 99,5% vẫn có thể che giấu việc 50% khách hàng ở một vùng không đăng nhập được.

Chỉ dùng nhãn metric có số giá trị **hữu hạn, quản lý được** như `service`, `route` chuẩn hóa, `region`, `result`. Không đưa `user_id`, `request_id`, URL chứa ID, email hoặc session ID vào label metric vì làm bùng nổ cardinality và tăng rủi ro lộ dữ liệu. Sử dụng trace/log có chính sách bảo mật và retention phù hợp khi cần truy vết từng yêu cầu.

## 5. Từ tín hiệu đến cảnh báo có thể hành động

```mermaid
flowchart LR
    A[Hành trình người dùng] --> B[Định nghĩa thao tác tốt / xấu]
    B --> C[SLI theo dịch vụ và nhóm ảnh hưởng]
    C --> D[So sánh SLO, burn rate, ngưỡng bảo vệ]
    D --> E{Có tác động đáng kể?}
    E -- Có --> F[Cảnh báo kèm dữ liệu tác động]
    F --> G[Trực vận hành / Incident Commander]
    G --> H[Điều tra, giảm thiểu, truyền thông]
    H --> I[Xác nhận SLI và hành trình phục hồi]
    E -- Chưa rõ --> J[Quan sát bổ sung / kiểm tra chất lượng đo]
    J --> C
```

### 5.1. Cảnh báo theo triệu chứng và mức tiêu hao SLO

Với dịch vụ có đủ lưu lượng, cảnh báo theo **burn rate của error budget** giúp trả lời: tốc độ suy giảm hiện tại có thể phá vỡ cam kết dịch vụ đến mức cần hành động hay không?

Ví dụ tham khảo cho SLO theo 30 ngày:

- **Mức khẩn cấp:** burn rate vượt 14,4× ở *cả* cửa sổ 1 giờ và 5 phút; ưu tiên đánh thức người trực vì ngân sách đang bị tiêu hao rất nhanh.
- **Mức cảnh báo sớm:** burn rate vượt 6× ở *cả* cửa sổ 6 giờ và 30 phút; cần điều tra diễn biến kéo dài.

Đây là mẫu cảnh báo nhiều cửa sổ thường dùng, **không phải ngưỡng mặc định bắt buộc**. Cần hiệu chuẩn theo thời lượng SLO, mức độ quan trọng, mẫu lưu lượng, giới hạn nhiễu và khả năng phản ứng của đội trực. Kết hợp cửa sổ dài với ngắn giúp phát hiện cả sự cố đáng kể lẫn việc chỉ tăng lỗi thoáng qua.

Với dịch vụ ít lưu lượng, một lỗi đơn lẻ có thể làm tỷ lệ lỗi 100%. Hãy kết hợp **số mẫu tối thiểu**, số người bị ảnh hưởng, yêu cầu synthetic hoặc chính sách cảnh báo riêng cho thao tác hiếm nhưng có rủi ro cao; tránh chỉ dựa vào một tỷ lệ phần trăm.

### 5.2. Cảnh báo triệu chứng không chỉ có HTTP 5xx

- Cảnh báo **timeout** hoặc giao dịch không nhận được kết quả cuối trong thời gian chấp nhận được, kể cả gateway trả 200.
- Cảnh báo **độ trễ tăng** từ thước đo đầu cuối; với một số dịch vụ, tỷ lệ yêu cầu vượt ngưỡng người dùng chịu được dễ hành động hơn chỉ nhìn p95/p99.
- Cảnh báo **dữ liệu quá hạn** dù pipeline và queue vẫn báo khỏe.
- Cảnh báo **giảm đột ngột tỷ lệ hoàn tất hành trình** sau khi đã loại trừ biến động tự nhiên của lưu lượng và sự kiện kinh doanh.
- Cảnh báo **mất telemetry**: số mẫu đột ngột bằng 0, exporter ngừng gửi hoặc probe synthetic không chạy. "Không có lỗi được ghi nhận" có thể là "không còn đo được lỗi".

Các tín hiệu bảo vệ năng lực như gần cạn đĩa, kết nối database hoặc hàng đợi vẫn cần cảnh báo chủ động trước khi người dùng bị ảnh hưởng. Chúng nên có nhãn và tuyến xử lý khác cảnh báo sự cố đã xảy ra, tùy mức nguy cấp.

### 5.3. Ví dụ đo SLI bằng Prometheus/PromQL

Giả sử hệ thống phát một counter `journey_attempts_total{journey="checkout",result="good|bad",region="..."}`. Mỗi **thao tác checkout logic hợp lệ** được ghi đúng một lần khi biết kết quả cuối; `good` nghĩa là hoàn tất đúng nghiệp vụ trong thời gian mục tiêu. Các thao tác đang chờ quá hạn phải được kết luận `bad` thay vì biến mất khỏi mẫu số.

```promql
# Tỷ lệ thao tác checkout không đạt trong 5 phút, trên toàn dịch vụ.
sum(rate(journey_attempts_total{journey="checkout",result="bad"}[5m]))
/
sum(rate(journey_attempts_total{journey="checkout"}[5m]))
```

```promql
# Tỷ lệ không đạt theo vùng; giúp phát hiện nhóm bị ảnh hưởng cục bộ.
sum by (region) (rate(journey_attempts_total{journey="checkout",result="bad"}[5m]))
/
sum by (region) (rate(journey_attempts_total{journey="checkout"}[5m]))
```

```promql
# Burn rate quan sát với SLO 99,9% (ngân sách lỗi 0,001).
(
  sum(rate(journey_attempts_total{journey="checkout",result="bad"}[1h]))
  /
  sum(rate(journey_attempts_total{journey="checkout"}[1h]))
) / 0.001
```

Những truy vấn này minh họa **ý nghĩa phép đo**, chưa phải rule cảnh báo hoàn chỉnh. Trước khi đưa vào production, cần xử lý mẫu số bằng 0, số mẫu quá nhỏ, dữ liệu đến trễ, lỗi instrument, ngắt chuỗi metric và hai cửa sổ cùng vượt ngưỡng. Counter phải được phát đồng nhất giữa các instance và phân loại `good`/`bad` không trùng hoặc thiếu. Nếu dùng `histogram_quantile()` cho p95 độ trễ, histogram phải bao phủ đúng phạm vi đo và đủ bucket; p95 không thay thế phép đo tỷ lệ hoàn tất đúng hạn.

## 6. Ví dụ xuyên suốt: thanh toán có HTTP 200 nhưng người dùng thất bại

**Bối cảnh:** gateway trả HTTP 200 sau khi nhận yêu cầu thanh toán, nhưng một phần callback từ nhà cung cấp thanh toán không được xử lý. Người dùng thấy màn hình "đang xử lý" kéo dài hoặc không biết đã bị trừ tiền hay chưa.

| Quan sát | Trước sự cố | Khi xảy ra sự cố |
| --- | --- | --- |
| CPU ứng dụng | 30–40% | 30–40% |
| HTTP 5xx từ gateway | Khoảng 0,1% | Khoảng 0,1% |
| Thanh toán xác nhận đúng trong 2 phút | 99,95% | 88% |
| Tuổi callback chưa xử lý lâu nhất | Dưới 20 giây | Trên 8 phút |
| Phản ánh từ người dùng | Bình thường | Tăng ticket "đã trừ tiền nhưng chưa có đơn" |

Các số liệu trong bảng là dữ liệu **giả định phục vụ học tập**.

1. **Phát hiện:** SLI "thanh toán xác nhận đúng trong 2 phút" xuống 88%, vượt xa mức lỗi cho phép; dashboard HTTP 5xx không phát hiện được triệu chứng.
2. **Đánh giá:** người trực xác định đây là hành trình trọng yếu, ghi nhận thời điểm bắt đầu, số thao tác/khách hàng liên quan, vùng và phiên bản bị ảnh hưởng. Từ dữ liệu này, đội trực kích hoạt quy trình incident với mức độ phù hợp.
3. **Incident Command:** Incident Commander điều phối người điều tra callback, người triển khai giảm thiểu và đầu mối truyền thông. Mọi giả thuyết kỹ thuật cần gắn với bằng chứng tác động.
4. **Giảm thiểu:** tạm giảm tốc xử lý hoặc chuyển hướng luồng có lỗi, khôi phục consumer, xử lý an toàn các sự kiện tồn đọng và kiểm tra idempotency trước khi retry; không tái thanh toán một cách mù quáng.
5. **Xác nhận khôi phục:** đo tỷ lệ thanh toán hoàn tất đúng hạn trở lại trong thời gian đủ dài, đối chiếu giao dịch với đối tác, xử lý các đơn tồn và xác minh qua hành trình synthetic hoặc giao dịch kiểm soát. CPU giảm hoặc hàng đợi trống **chưa đủ** để đóng sự cố.
6. **Sau sự cố:** postmortem không đổ lỗi mô tả khoảng trống phát hiện, lý do HTTP 200 đánh lừa, thay đổi SLI/cảnh báo, bổ sung runbook và diễn tập mất callback.

### Mẫu thông tin tối thiểu trong một cảnh báo

```text
Tên: Checkout completion SLI burn rate cao
Dịch vụ/hành trình: checkout — xác nhận thanh toán trong 2 phút
Bắt đầu: <thời điểm phát hiện>; vùng/nhóm: <nhãn đã xác minh>
SLI hiện tại / SLO: <số đo, cửa sổ> / <mục tiêu>
Tác động: <số thao tác không đạt, tỷ lệ và nhóm người dùng liên quan>
Nguồn kiểm chứng: <dashboard SLI, synthetic, đối soát giao dịch>
Người trực / liên hệ: <owner và tuyến escalation>
Runbook: <liên kết tới cách xác minh, giảm thiểu, rollback>
```

Không ghi tên khách hàng, thông tin thẻ hoặc dữ liệu nhận dạng cá nhân vào thông báo cảnh báo dùng chung. Dùng mã tham chiếu và quyền truy cập phù hợp nếu cần điều tra giao dịch cụ thể.

## 7. Kết nối phát hiện với quản lý sự cố

Một cảnh báo tốt phải giúp đội trực quyết định **có cần mở incident**, **ai bị ảnh hưởng**, **mức độ khẩn cấp** và **hành động đầu tiên**. Severity không nên dựa duy nhất trên burn rate: cần xét chức năng thiết yếu, số lượng/nhóm người dùng, thời gian kéo dài, phạm vi vùng, tính đúng đắn dữ liệu, nguy cơ tổn thất không thể đảo ngược và nghĩa vụ truyền thông.

| Giai đoạn | Câu hỏi thực hành | Đầu ra mong đợi |
| --- | --- | --- |
| **Triage** | Metric có đáng tin? Tác động đã xảy ra hay chỉ có nguy cơ? Có ảnh hưởng tập trung ở một cohort? | Tóm tắt triệu chứng, số mẫu và phạm vi tác động; quyết định mở incident/escalate |
| **Incident Command** | Ai chỉ huy, ai điều tra, ai truyền thông? Mốc cập nhật tiếp theo là gì? | Vai trò rõ ràng, timeline và kênh phối hợp |
| **Điều tra** | SLI thay đổi từ khi nào? Có deploy, dependency, cấu hình hay traffic nào trùng thời điểm? | Các giả thuyết được kiểm chứng bằng log, trace và metric hạ tầng |
| **Giảm thiểu** | Có rollback, failover, rate limit, tắt feature, xử lý backlog an toàn được không? | Biện pháp hạn chế tác động kèm người chịu trách nhiệm |
| **Truyền thông** | Người dùng nào không thực hiện được thao tác gì? Có giải pháp tạm thời không? | Thông báo đúng phạm vi, mức độ chắc chắn và lịch cập nhật |
| **Khôi phục** | SLI, synthetic và kết quả nghiệp vụ đều đã bình thường? Backlog và giao dịch dang dở đã được xử lý? | Bằng chứng xác nhận trải nghiệm khôi phục, thời điểm kết thúc tác động |
| **Postmortem / cải tiến** | Vì sao phát hiện sớm/muộn? Metric nào chưa phản ánh tác động? | Action item có owner, hạn, cách kiểm chứng và cập nhật runbook |

Runbook nên nêu rõ định nghĩa SLI, dashboard, cách kiểm tra mất dữ liệu đo, truy vấn phân nhóm, dependency cần xem, phương án giảm thiểu an toàn, tuyến escalation và điều kiện đóng sự cố. Nếu chưa xác định được nguyên nhân, vẫn có thể truyền thông minh bạch về **triệu chứng đã xác minh** và tiến độ điều tra.

## 8. Những bẫy triển khai phổ biến

| Bẫy | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ đặt alert CPU/RAM/pod restart | Bỏ sót lỗi nghiệp vụ hoặc báo động khi người dùng vẫn ổn | Ưu tiên vài SLI gắn với hành trình quan trọng; giữ alert tài nguyên cho capacity và điều tra |
| Lấy HTTP 200 làm thành công tuyệt đối | Bỏ sót kết quả sai, thanh toán treo, dữ liệu cũ | Định nghĩa điều kiện nghiệp vụ `good`/`bad` và kiểm chứng từ đầu đến cuối |
| Chỉ xem số trung bình toàn hệ thống | Che sự cố theo vùng, thiết bị, tenant, phiên bản | Dashboard phân nhóm phù hợp; hạn chế cardinality |
| Chỉ có tỷ lệ, không xét mẫu số | Tỷ lệ lỗi dao động mạnh ở ít traffic hoặc không xác định khi 0 request | Dùng ngưỡng số mẫu, synthetic, cảnh báo thiếu telemetry và chính sách cho giao dịch hiếm |
| Đếm mỗi retry như một người dùng mới | Phóng đại hoặc bóp méo tỷ lệ thao tác thất bại | Phân biệt request với thao tác logic; dùng operation ID để khử trùng lặp an toàn |
| Phụ thuộc hoàn toàn vào một nguồn đo | Lỗi của chính hệ đo khiến dashboard xanh giả | Kết hợp gateway, RUM, synthetic, business events và giám sát pipeline telemetry |
| Chỉ báo lỗi hiện tại, không theo dõi chất lượng dài hạn | Lỗi nhỏ kéo dài tiêu hao hết SLO | Dùng cửa sổ ngắn/dài, burn rate và báo cáo xu hướng |
| Kết thúc incident khi hạ tầng ổn | Người dùng vẫn chờ xử lý backlog hoặc dữ liệu sai chưa sửa | Có tiêu chí recovery dựa trên SLI và xác minh kết quả nghiệp vụ |

## 9. Bài thực hành: thiết kế khả năng phát hiện cho một dịch vụ

**Tình huống:** dịch vụ đăng nhập có metric CPU, bộ nhớ và số lỗi 5xx, nhưng người dùng trên một phiên bản ứng dụng di động không đăng nhập được sau thay đổi luồng xác thực. API trả 401/403 nên dashboard 5xx vẫn xanh.

Hãy thực hiện các bước sau:

1. Viết định nghĩa một **lượt đăng nhập hợp lệ** và điều kiện thành công mà người dùng nhìn thấy; phân biệt thông tin xác thực sai thực sự với việc tài khoản hợp lệ bị hệ thống từ chối do lỗi.
2. Đề xuất SLI tối thiểu cho tỷ lệ đăng nhập thành công và thời gian hoàn tất đăng nhập. Xác định tử số, mẫu số, điểm ghi nhận và quy tắc với retry/timeout.
3. Chọn những nhóm cần xem riêng, chẳng hạn `app_version`, `platform`, `region`, nhưng tránh label theo từng người dùng.
4. Viết logic cảnh báo theo SLO hoặc tỷ lệ lỗi, kèm điều kiện số mẫu; bổ sung synthetic cho luồng đăng nhập bằng tài khoản kiểm thử.
5. Lập checklist triage gồm dashboard SLI, log auth, thay đổi cấu hình/deploy, so sánh nhóm bị ảnh hưởng, người chịu trách nhiệm và tiêu chí xác nhận khôi phục.

**Gợi ý đáp án:** Không nên tính tất cả HTTP 401/403 là lỗi dịch vụ, vì mật khẩu sai là một kết quả từ chối đúng. Tuy nhiên, 401/403 xuất hiện với tài khoản hợp lệ do lỗi token, cấu hình hoặc phiên bản ứng dụng có thể là lỗi trong SLI đăng nhập. Để phân biệt, cần telemetry tại điểm hoàn tất hành trình và dữ liệu chẩn đoán đủ tin cậy. Nếu phiên bản mới gặp lỗi, phân tích theo `app_version` giúp phát hiện sớm dù tổng hệ thống chưa vượt ngưỡng. Có thể giảm thiểu bằng rollback phiên bản/cấu hình liên quan, sau đó dùng đăng nhập synthetic và SLI thật để xác nhận.

### Checklist sẵn sàng đưa vào vận hành

- [ ] Mỗi hành trình trọng yếu có chủ sở hữu và định nghĩa rõ "thao tác tốt".
- [ ] SLI có tử số, mẫu số, nguồn đo, cửa sổ, quy tắc xử lý timeout/retry và cách kiểm tra chất lượng dữ liệu.
- [ ] SLO và ngưỡng cảnh báo được thống nhất theo tác động, có đánh giá mức lưu lượng thấp và nhóm người dùng.
- [ ] Alert cho biết tác động, dashboard, runbook, người trực và tuyến escalation.
- [ ] Có cách đối chiếu bên ngoài (synthetic/RUM hoặc domain events) và cảnh báo thiếu telemetry.
- [ ] Diễn tập ít nhất một tình huống **hạ tầng xanh nhưng hành trình người dùng hỏng**.
- [ ] Runbook ghi rõ bằng chứng khôi phục từ phía người dùng và cách xử lý giao dịch/dữ liệu tồn đọng.

## 10. Ghi nhớ

**Phát hiện sự cố tốt bắt đầu từ hành trình người dùng:** đo việc họ có hoàn tất tác vụ đúng, đủ nhanh và với kết quả chính xác hay không. SLI/SLO giúp biến trải nghiệm này thành tín hiệu rõ ràng; burn rate và phân nhóm giúp ưu tiên phản ứng; còn metric hạ tầng, logs và traces giúp tìm nguyên nhân. Một incident chỉ nên được coi là khôi phục khi **chất lượng dịch vụ mà người dùng nhận được** đã thực sự hồi phục và các hậu quả tồn đọng đã được xử lý.
