# Phân biệt thời điểm lỗi bắt đầu, được phát hiện và được công bố

Một dịch vụ có thể bắt đầu trả lỗi lúc 09:02, hệ thống giám sát mới phát cảnh báo lúc 09:07 và đội trực chính thức công bố sự cố lúc 09:14. Ba mốc này mô tả **ba sự kiện khác nhau**. Nếu ghi tất cả là “thời điểm xảy ra incident”, báo cáo sẽ che mất khoảng thời gian người dùng chịu ảnh hưởng trước khi đội vận hành biết và trước khi quy trình ứng phó được kích hoạt.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, phân biệt các mốc thời gian là kỹ năng nền tảng để tổ chức Incident Command, phân cấp ảnh hưởng, điều tra, giảm thiểu, xác nhận phục hồi, truyền thông trong tình huống khẩn cấp và viết postmortem không đổ lỗi. Một timeline chính xác cũng giúp phát hiện điểm yếu của monitoring, escalation và runbook khi diễn tập ứng phó.

**Sau bài học, bạn có thể:**

- Phân biệt **thời điểm ảnh hưởng bắt đầu**, **thời điểm phát hiện**, **thời điểm công bố sự cố** và các mốc gần kề dễ nhầm lẫn.
- Ghi các mốc bằng bằng chứng có nguồn, múi giờ, độ chính xác và mức độ tin cậy rõ ràng.
- Tính các khoảng trễ phát hiện, ra quyết định và ứng phó theo quy ước nhất quán.
- Phân tích timeline để cải thiện cảnh báo, lịch trực, quy trình công bố và truyền thông.

## 1. Ba mốc cần phân biệt

| Mốc | Câu hỏi cần trả lời | Định nghĩa vận hành | Ví dụ |
|---|---|---|---|
| **Lỗi/ảnh hưởng bắt đầu** (`impact_started_at`) | *Người dùng hoặc cam kết dịch vụ bắt đầu bị ảnh hưởng từ khi nào?* | Thời điểm sớm nhất xác định được mà sự cố đã gây suy giảm thực tế theo tiêu chí ảnh hưởng của dịch vụ; đôi khi phải ước lượng lại sau điều tra. | Checkout bắt đầu thất bại đáng kể lúc 09:02. |
| **Được phát hiện** (`detected_at`) | *Khi nào một tín hiệu đủ ý nghĩa lần đầu được nhận diện theo quy ước phát hiện?* | Mốc hệ thống hoặc con người lần đầu nhận ra bất thường tương ứng với sự cố, theo định nghĩa thống nhất của tổ chức. | Alert SLI kích hoạt lúc 09:07. |
| **Được công bố** (`declared_at`) | *Khi nào đội ứng phó chính thức tuyên bố có incident và kích hoạt quy trình?* | Mốc người có thẩm quyền hoặc cơ chế tự động ghi nhận incident, chỉ định người chịu trách nhiệm và bắt đầu nhịp điều phối/escalation. | On-call công bố SEV2 và tạo incident lúc 09:14. |

**Quy tắc cốt lõi:** mốc bắt đầu nói về **ảnh hưởng**, mốc phát hiện nói về **khả năng nhận biết**, còn mốc công bố nói về **quyết định vận hành**. Chúng phải được lưu riêng, kể cả khi xảy ra gần như cùng lúc.

Không có lý do kỹ thuật nào buộc ba mốc phải cách nhau một khoảng cố định. Một hệ thống giám sát tốt có thể phát hiện rất nhanh; đội trực có thể công bố ngay khi được cảnh báo. Ngược lại, lỗi âm thầm trên luồng nghiệp vụ có thể tồn tại hàng giờ trước khi khách hàng thông báo.

### “Lỗi bắt đầu” nên được hiểu thế nào?

Trong giao tiếp hàng ngày, “lỗi bắt đầu” có thể chỉ nhiều sự kiện:

1. **Khiếm khuyết được đưa vào hệ thống** (`defect_introduced_at`): một bản deploy mang theo bug, dù chưa tác động người dùng.
2. **Tác nhân kích hoạt** (`triggered_at`): một flag được bật, lưu lượng tăng, chứng chỉ hết hạn hoặc dependency gặp vấn đề.
3. **Ảnh hưởng thực tế bắt đầu** (`impact_started_at`): yêu cầu người dùng thất bại, độ trễ vượt mức chấp nhận hoặc dữ liệu không được xử lý đúng.

Đối với báo cáo **thời gian người dùng chịu ảnh hưởng**, mốc quan trọng là `impact_started_at`, **không mặc định là thời điểm deploy**. Ví dụ: bản deploy chứa bug lúc 08:55, nhưng nhánh lỗi chỉ nhận request đầu tiên lúc 09:02. Nếu không có ảnh hưởng trước 09:02, tính thời gian gián đoạn từ 08:55 sẽ phóng đại thời gian chịu ảnh hưởng.

Ở tình huống khác, một tác vụ chạy ngầm ghi dữ liệu sai từ 01:00, nhưng khách hàng chỉ phát hiện vào 08:30. Mốc ảnh hưởng có thể là 01:00, ngay cả khi API luôn trả HTTP 200. Vì thế tiêu chí “ảnh hưởng” phải bám vào **kết quả nghiệp vụ, chất lượng dữ liệu và SLO**, không chỉ trạng thái máy chủ.

## 2. Các mốc lân cận không được gộp vào ba mốc chính

Incident timeline thường có thêm những thời điểm liên quan. Chúng cung cấp ngữ cảnh, nhưng không thay thế nhau:

| Trường thông dụng | Ý nghĩa | Không nên nhầm với |
|---|---|---|
| `first_alert_fired_at` | Rule giám sát lần đầu sinh alert liên quan. | Lúc con người đọc cảnh báo hoặc công bố sự cố. |
| `first_customer_report_at` | Hỗ trợ nhận phản ánh đầu tiên có thể liên hệ với incident. | Lúc ảnh hưởng bắt đầu. |
| `notified_at` | Thông báo được gửi đến đội trực hoặc hệ thống paging. | `acknowledged_at`: người trực đã nhận trách nhiệm. |
| `acknowledged_at` | On-call xác nhận đã nhận và sẽ xử lý tín hiệu. | `declared_at`: sự cố được công bố với mức độ và cơ chế điều phối. |
| `declared_at` | Tổ chức công bố incident **trong quy trình ứng phó**. | `public_announcement_at`: thông báo ra khách hàng/công chúng. |
| `mitigated_at` | Biện pháp đã làm giảm đáng kể ảnh hưởng. | `recovered_at`: các tiêu chí phục hồi được xác minh. |
| `recovered_at` | Ảnh hưởng kết thúc và dịch vụ được xác nhận phục hồi. | `closed_at`: hoàn tất đóng điều phối, thông báo và bàn giao việc tồn. |

Đặc biệt, từ **“công bố” có hai ngữ cảnh** cần đặt tên rõ:

- **Declare an incident**: xác nhận chính thức trong vận hành, ví dụ tạo `INC-2026-041`, ghi severity, chỉ định Incident Commander (IC), mở kênh điều phối.
- **Announce to stakeholders/customers**: phát thông báo sự cố qua status page, email, hỗ trợ khách hàng hoặc kênh liên lạc liên quan.

Hai mốc này có thể khác nhau. Một tổ chức có thể công bố nội bộ lúc 09:14 và gửi thông báo khách hàng lúc 09:18. **Không dùng `declared_at` để đại diện cho lúc khách hàng nhận thông báo** nếu muốn đánh giá tốc độ truyền thông.

## 3. Ví dụ đầy đủ: cùng một incident, nhiều “thời điểm bắt đầu”

Giả sử dịch vụ checkout phục vụ thanh toán trực tuyến tại vùng A. Một phiên bản mới có lỗi trong đường định tuyến đến cổng thanh toán. Timeline được thống nhất sau khi đối chiếu log, alert và bản ghi điều phối:

| Thời gian (UTC+07:00) | Diễn biến | Mốc cần ghi |
|---|---|---|
| **08:55** | Deploy phiên bản chứa bug; chưa có bằng chứng người dùng bị ảnh hưởng. | `defect_introduced_at` hoặc deploy event. |
| **09:02** | Tỷ lệ checkout thất bại tăng rõ rệt; trace và log cho thấy request lỗi đầu tiên trong phạm vi sự cố. | **`impact_started_at`**. |
| **09:07** | Rule theo dõi tỷ lệ thành công kích hoạt alert liên quan. | **`detected_at`** theo quy ước lấy mốc alert. |
| **09:09** | On-call xác nhận đã nhận cảnh báo và kiểm tra tín hiệu. | `acknowledged_at`. |
| **09:14** | On-call/IC ghi nhận incident SEV2, tạo kênh phối hợp và thông báo các nhóm phụ trách. | **`declared_at`**. |
| **09:18** | Status page cập nhật “đang điều tra sự cố checkout ở vùng A”. | `public_announcement_at`. |
| **09:25** | Tắt đường định tuyến lỗi; tỷ lệ lỗi giảm đáng kể, nhưng còn giao dịch cần xử lý lại. | `mitigated_at`. |
| **09:38** | Xác minh thanh toán end-to-end, xử lý backlog, kiểm tra tính ổn định; IC xác nhận phục hồi. | `recovered_at`. |
| **09:45** | Thông báo phục hồi, bàn giao theo dõi hậu sự cố và đóng kênh ứng phó khẩn cấp. | `closed_at`. |

```mermaid
flowchart LR
    A["08:55<br/>Deploy có lỗi"] --> B["09:02<br/>Bắt đầu ảnh hưởng"]
    B --> C["09:07<br/>Phát hiện"]
    C --> D["09:09<br/>On-call tiếp nhận"]
    D --> E["09:14<br/>Công bố incident"]
    E --> F["09:18<br/>Thông báo khách hàng"]
    F --> G["09:25<br/>Giảm thiểu"]
    G --> H["09:38<br/>Xác nhận phục hồi"]
    H --> I["09:45<br/>Đóng"]
```

Trong tình huống này:

- **09:02** trả lời “Khi nào người dùng bắt đầu chịu ảnh hưởng?”.
- **09:07** trả lời “Khi nào hệ thống/đội ứng phó có tín hiệu phát hiện được incident theo quy ước?”.
- **09:14** trả lời “Khi nào cơ chế Incident Command được kích hoạt?”.
- **09:18** trả lời “Khi nào khách hàng bắt đầu được thông báo công khai?”.

Đội kỹ thuật có thể khôi phục dịch vụ bằng cách tắt tính năng lỗi mà chưa biết toàn bộ nguyên nhân gốc. Khi viết postmortem, cần tách **thời điểm xác định nguyên nhân** khỏi những mốc trên, vì việc tìm được nguyên nhân có thể diễn ra sau khi incident đã đóng.

## 4. Xác định thời điểm ảnh hưởng bắt đầu: bằng chứng nào đủ tin cậy?

`impact_started_at` thường là mốc khó xác định nhất. Hệ thống có thể không đo được toàn bộ luồng nghiệp vụ, cảnh báo có độ trễ hoặc lỗi chỉ tác động đến một nhóm nhỏ. Vì vậy, cần kết hợp bằng chứng và mô tả rõ giới hạn suy luận.

### 4.1. Xác định phạm vi và tiêu chí “có ảnh hưởng”

Trước khi lấy timestamp, xác định **đang đo ảnh hưởng nào**: toàn bộ checkout, riêng ví điện tử, một vùng địa lý, khách hàng sử dụng phiên bản cũ, hay tác vụ xử lý nền. Một lỗi 5xx lẻ tẻ ở mức nền không đương nhiên là lúc bắt đầu incident.

Ví dụ một dịch vụ luôn có 0,1–0,3% lỗi do request hợp lệ bị người dùng hủy. Nếu lúc 09:02 tỷ lệ lỗi nhảy lên 12% và giữ ở mức bất thường, mốc 09:02 có thể phù hợp hơn timestamp của một 5xx đơn lẻ lúc 08:48. Điều này phải dựa trên **ngưỡng, SLI hoặc tiêu chí ảnh hưởng được chấp nhận** của dịch vụ, thay vì chọn tùy tiện timestamp làm báo cáo đẹp hơn.

### 4.2. Đối chiếu nhiều loại dữ liệu

| Nguồn | Giúp xác định | Giới hạn thường gặp |
|---|---|---|
| Log ứng dụng có timestamp của request | Lỗi đầu tiên, mã lỗi, loại giao dịch, phạm vi người dùng. | Thiếu log, sai đồng hồ, sampling hoặc chưa log lỗi nghiệp vụ. |
| Traces phân tán | Đường gọi và dependency bắt đầu chậm/lỗi. | Sampling, phân biệt thời điểm span bắt đầu và lúc trace được ghi nhận. |
| Metrics SLI | Thay đổi về tỷ lệ thành công, latency, tính liên tục của ảnh hưởng. | Độ phân giải theo bucket 1–5 phút, trễ thu thập, thiếu traffic. |
| Dữ liệu nghiệp vụ | Đơn hàng/chi trả không hoàn tất, giao dịch trùng, sai lệch dữ liệu. | Có thể chỉ được đối soát sau nhiều giờ. |
| Synthetic checks | Khả năng thực hiện một luồng chuẩn tại thời điểm kiểm tra. | Không đại diện cho tất cả khu vực, thiết bị và kịch bản người dùng. |
| Ticket khách hàng | Dấu hiệu ảnh hưởng thực tế và ngữ cảnh khó thấy trong giám sát. | Thời gian khách gửi ticket thường **muộn hơn** thời điểm lỗi bắt đầu. |
| Audit thay đổi, deploy, feature flag | Tác nhân/giả thuyết làm lỗi bắt đầu xuất hiện. | Tương quan thời gian không chứng minh chính là lúc ảnh hưởng bắt đầu. |

Không nên suy ra rằng thời điểm xuất hiện log trong công cụ tìm kiếm là lúc sự kiện xảy ra. Cần phân biệt:

- **Event time**: thời điểm request/giao dịch/lỗi thực sự xảy ra trong nguồn dữ liệu.
- **Ingestion time**: thời điểm pipeline nhận hoặc lưu event; có thể trễ do buffer, retry, kết nối đứt.
- **Query/observation time**: thời điểm kỹ sư nhìn thấy event trên dashboard hoặc truy vấn.

Ví dụ log ghi `event_time=09:02:13` nhưng đến `09:05:40` mới được đẩy vào hệ thống tập trung. Dùng 09:05:40 cho `impact_started_at` sẽ làm ngắn giả tạo khoảng trễ phát hiện. Tuy nhiên, nếu đồng hồ máy chủ sai, phải hiệu chỉnh/ghi rõ độ tin cậy thay vì mặc nhiên tin timestamp trong log.

### 4.3. Diễn đạt mức chắc chắn

Hồ sơ incident nên ghi `impact_started_at` cùng **nguồn và mức tin cậy**. Có thể dùng:

- **Confirmed**: log giao dịch, audit hoặc hệ thống đo lường đầy đủ cho thấy mốc rõ ràng trong phạm vi đã xác định.
- **Estimated**: suy ra từ bucket metrics, dữ liệu rời rạc hoặc đối chiếu báo cáo khách hàng.
- **Unknown**: chưa có bằng chứng đủ để xác định; cần ghi nhận thiếu sót này như một điểm cải tiến quan sát.

Nếu metrics cho thấy bucket 09:00–09:05 đã suy giảm nhưng log chi tiết bị thiếu, không nên tự điền một giờ chính xác đến từng giây. Có thể ghi:

> “Ảnh hưởng bắt đầu **ước lượng trong khoảng 09:00–09:05 UTC+07:00**; dữ liệu metrics có độ phân giải 5 phút, chưa đủ để xác định chính xác đến từng giây.”

Khi điều tra sâu hơn, mốc ước lượng có thể được **hiệu chỉnh có lưu lịch sử**. Không âm thầm sửa timeline để phù hợp báo cáo đã gửi; nên nêu lý do và nguồn mới.

## 5. Xác định thời điểm phát hiện: tín hiệu xuất hiện khác với con người phản hồi

Một cảnh báo có thể đã phát trước khi người trực mở điện thoại; ticket khách hàng có thể xuất hiện trước dashboard alert. Vì vậy, tổ chức cần quy ước rõ cách gán `detected_at`.

### 5.1. Chọn quy ước phát hiện trước khi tính chỉ số

Hai quy ước phổ biến:

1. **Phát hiện bởi hệ thống**: `detected_at` là mốc alert/actionable signal đầu tiên được sinh ra và liên kết chính xác với incident.
2. **Phát hiện bởi người vận hành**: `detected_at` là mốc con người lần đầu nhận diện bất thường có ý nghĩa từ alert, ticket hoặc quan sát trực tiếp.

Không có một tên biến duy nhất được mọi tổ chức dùng giống nhau. Để tránh tranh cãi khi tổng hợp số liệu, có thể lưu **cả hai**:

```yaml
first_signal_at: '2026-12-01T09:07:00+07:00'
first_signal_source: 'checkout_success_rate alert'
human_recognized_at: '2026-12-01T09:09:00+07:00'
acknowledged_at: '2026-12-01T09:09:00+07:00'
detected_at: '2026-12-01T09:07:00+07:00'
detection_convention: 'first actionable monitoring signal'
```

Với quy ước này, việc alert phát lúc 09:07 và người trực xác nhận lúc 09:09 tạo ra **2 phút trễ tiếp nhận**, một vấn đề khác với **5 phút trễ phát hiện** tính từ 09:02. Nếu tổ chức chọn quy ước “người vận hành nhận diện”, phải tính lại theo 09:09 và gắn nhãn cho rõ.

### 5.2. Cảnh báo nhiễu và phát hiện sai

Không phải mọi log lỗi, metric spike hoặc alert đều là phát hiện incident. Ví dụ một alert CPU cao lúc 08:50 không liên quan đến lỗi checkout lúc 09:02; không thể dùng 08:50 làm mốc phát hiện chỉ vì nó xuất hiện sớm hơn. Chỉ chọn tín hiệu đầu tiên **có liên quan và đủ hành động** theo tiêu chí đã thống nhất.

Nếu cảnh báo checkout phát lúc 09:07 nhưng bị đánh dấu false positive, đến 09:20 khách hàng mới phản ánh, postmortem vẫn cần ghi lại alert 09:07. Điều tra xem alert đã có đủ thông tin để nhận diện incident hay chưa, ai nhận được và vì sao bị bỏ qua. Tùy quy ước, `detected_at` có thể là 09:07 hoặc 09:20, nhưng không được âm thầm xóa bằng chứng cảnh báo sớm.

### 5.3. Phát hiện sớm hơn khi có ảnh hưởng

Monitoring dự báo đôi khi phát hiện nguy cơ **trước khi người dùng chịu ảnh hưởng**: ổ đĩa sắp đầy, chứng chỉ chuẩn bị hết hạn, tỷ lệ lỗi canary bất thường trước khi rollout toàn bộ. Nếu đội vận hành tuyên bố incident chủ động, mốc `detected_at` hoặc `declared_at` có thể **sớm hơn** `impact_started_at`, thậm chí ảnh hưởng thực tế không bao giờ xảy ra.

Những sự kiện phòng ngừa nên được phân loại nhất quán theo quy trình của tổ chức (ví dụ incident phòng ngừa, near miss hoặc operational event). Không ép timeline theo thứ tự cố định và không tạo một `impact_started_at` giả chỉ để công thức cho ra số dương.

## 6. Xác định thời điểm công bố: quyết định kích hoạt Incident Command

`declared_at` là khi một người hoặc quy tắc tự động **chính thức kích hoạt ứng phó sự cố**, thường được thể hiện qua bản ghi incident có thể kiểm tra lại. Với sự cố đáng kể, bản ghi nên có:

- **Incident ID** và thời điểm công bố (ghi cả múi giờ).
- **Mức độ nghiêm trọng tạm thời** dựa trên tác động thực tế/tiềm ẩn, ví dụ SEV1, SEV2.
- **Phạm vi tác động đã xác minh** và những điều chưa biết.
- **Incident Commander hoặc người nhận trách nhiệm** cùng nhóm kỹ thuật liên quan.
- **Kênh điều phối**, trạng thái hiện tại và lịch cập nhật tiếp theo.

Ví dụ một thông báo công bố nội bộ:

> **09:14 UTC+07:00 — DECLARED — INC-2026-041 (SEV2, tạm thời).** Checkout tại vùng A có tỷ lệ lỗi tăng từ khoảng 09:02; phát hiện qua alert lúc 09:07. Đang điều tra, chưa kết luận nguyên nhân. IC: người trực vận hành. Cập nhật tình trạng lúc 09:25.

Không cần đợi có nguyên nhân gốc mới công bố. Việc công bố dựa trên **mức độ ảnh hưởng và nhu cầu phối hợp**, sau đó có thể nâng/hạ severity khi có bằng chứng. Điều này đặc biệt quan trọng nếu cần phân vai Communications Lead, Technical Lead và người ghi timeline trước khi nhiều nhóm cùng sửa hệ thống.

### 6.1. Mốc công bố nên là thời điểm nào?

Nếu một cuộc gọi bắt đầu lúc 09:10 nhưng chưa ai nhận trách nhiệm điều phối, rồi ticket incident được tạo lúc 09:14, tổ chức phải xác định quy ước của mình: công bố lúc **quyết định declare được ghi rõ** hay lúc **hệ thống incident ghi nhận**. Nên ưu tiên nguồn được tự động hóa và có thể kiểm toán, nhưng cũng ghi lại độ trễ nếu con người đã quyết định trước khi công cụ lưu.

Ví dụ:

```text
09:11 IC nói trong kênh trực: “Declare SEV2, tôi nhận IC”.
09:14 Bot tạo ticket INC-2026-041 sau lỗi kết nối API.
```

Theo quy ước “mốc ra quyết định declare”, `declared_at=09:11`, `incident_record_created_at=09:14`. Theo quy ước “mốc tạo record”, `declared_at=09:14` và phải ghi 09:11 như một sự kiện điều phối trước đó. Chọn một quy ước cho toàn đội, ghi rõ vào runbook và áp dụng nhất quán.

### 6.2. Đừng nhầm công bố incident với thông báo ra bên ngoài

Thông báo ra khách hàng phụ thuộc chính sách truyền thông, phạm vi ảnh hưởng và đầu mối phê duyệt. Thời điểm gửi bản cập nhật trên status page thường **muộn hơn** lúc declare, nhưng có thể có trường hợp khách hàng được hỗ trợ trả lời ngay trước khi sự cố được công bố nội bộ.

Ví dụ hai sự kiện riêng:

```text
declared_at             = 2026-12-01T09:14:00+07:00
public_announcement_at  = 2026-12-01T09:18:00+07:00
```

Phân biệt giúp đánh giá hai năng lực: **điều phối nội bộ** và **truyền thông có trách nhiệm**. Không dựa vào thời điểm cập nhật status page để thay thế mốc declare, và không coi tạo ticket là đã thông báo đến khách hàng.

## 7. Tính các khoảng trễ: cùng một incident, nhiều chỉ số

Đặt:

- `T0` = `impact_started_at`
- `T1` = `detected_at`
- `T2` = `declared_at`
- `T3` = `recovered_at`

Khi timeline của một sự cố đã diễn ra theo thứ tự `T0 ≤ T1 ≤ T2 ≤ T3`, các khoảng thời gian có ý nghĩa:

| Phép tính | Tên gợi ý | Câu hỏi vận hành |
|---|---|---|
| `T1 - T0` | **Detection delay** / thời gian đến phát hiện | Tổ chức nhận ra ảnh hưởng chậm bao lâu? |
| `T2 - T1` | **Declaration delay** / thời gian từ phát hiện đến công bố | Sau khi biết sự cố, mất bao lâu để kích hoạt ứng phó? |
| `T2 - T0` | **Time to declaration from impact** | Bao lâu người dùng chịu ảnh hưởng trước khi incident được công bố? |
| `T3 - T0` | **Impact duration to confirmed recovery** | Tổng thời gian ảnh hưởng đến khi dịch vụ được xác nhận phục hồi là bao lâu? |

Áp dụng ví dụ ở mục 3:

```text
T0 = 09:02  |  T1 = 09:07  |  T2 = 09:14  |  T3 = 09:38

Detection delay           = 09:07 - 09:02 =  5 phút
Declaration delay         = 09:14 - 09:07 =  7 phút
Impact-to-declaration     = 09:14 - 09:02 = 12 phút
Impact-to-recovery        = 09:38 - 09:02 = 36 phút
```

Đây là **thời lượng của một incident**, chưa phải giá trị **mean**. Nếu muốn báo cáo **MTTD** (mean time to detect), cần lấy trung bình `detection delay` trên một tập sự cố có cùng quy ước, rồi nêu rõ mẫu và thời kỳ. Nhiều nhóm cũng theo dõi median/p90/p95 vì một số incident kéo dài có thể làm méo giá trị trung bình.

Tên **MTTR** dễ gây nhầm vì có nơi hiểu là *mean time to repair*, có nơi là *mean time to restore/recover*; điểm bắt đầu có thể là `detected_at` thay vì `impact_started_at`. Vì vậy, báo cáo cần công bố **công thức cụ thể và sự kiện nào được lấy làm mốc**. Đừng so sánh hai đội nếu họ dùng định nghĩa khác nhau.

### 7.1. Khi mốc bắt đầu chỉ là ước lượng

Nếu biết `impact_started_at` nằm trong **09:00–09:05**, còn `detected_at=09:08`, thì khoảng trễ phát hiện chỉ có thể suy ra **từ 3 đến 8 phút**. Không nên đưa ra con số “6 phút chính xác” nếu nguồn dữ liệu không hỗ trợ mức chính xác đó.

Trong dashboard nội bộ có thể dùng mốc ước lượng kèm cờ `estimated`; khi phân tích quyết định, nên thể hiện khoảng giá trị và bổ sung hành động cải tiến telemetry.

### 7.2. Khi timeline không theo thứ tự thông thường

- **Phát hiện trước ảnh hưởng:** cảnh báo dự báo nguy cơ hoặc canary phát hiện trước khách hàng production. Đánh dấu `preventive`/`near_miss`; không ép `detection delay` về 0 rồi coi là gián đoạn đã xảy ra.
- **Công bố trước khi có bằng chứng lỗi:** IC declare vì rủi ro nghiêm trọng chưa xác minh; sau đó mới phát hiện impact thực tế. Giữ nguyên mốc declare và bổ sung thông tin điều tra.
- **Không biết impact start:** để trường thời gian là `unknown`/`null` theo schema, không lấy `detected_at` thay thế mà không chú thích.
- **Phát hiện sau khi ảnh hưởng đã kết thúc:** lỗi âm thầm chỉ lộ ra trong đối soát ngày hôm sau; `recovered_at` có thể sớm hơn `detected_at`. Vẫn cần điều tra dữ liệu, đánh giá hậu quả và công bố theo chính sách.

Với các trường hợp ngoại lệ, **công thức đo thời gian phải có điều kiện áp dụng**, và phần tổng hợp số liệu nên phân nhóm phù hợp thay vì cố sửa timestamp cho “đẹp”.

## 8. Lưu một timeline có thể kiểm toán và bàn giao

Khi chuyển ca, điều tra postmortem hoặc trao đổi với đội hỗ trợ khách hàng, timeline cần cho phép người đọc **tái dựng sự kiện từ bằng chứng**. Ít nhất mỗi sự kiện nên chứa: timestamp, loại mốc, nguồn, người/hệ thống ghi nhận, mức tin cậy và mô tả.

### 8.1. Mẫu bản ghi YAML minh họa

```yaml
incident_id: INC-2026-041
service: checkout
severity_at_declaration: SEV2
timezone_policy: 'Timestamps use explicit ISO 8601 offsets'

impact:
  started_at: '2026-12-01T09:02:00+07:00'
  confidence: estimated
  scope: 'Checkout tại vùng A, tỷ lệ lỗi tăng bất thường'
  evidence:
    - 'Truy vấn tỷ lệ thành công trên dashboard'
    - 'Các trace checkout thất bại từ khoảng 09:02'

detection:
  detected_at: '2026-12-01T09:07:00+07:00'
  convention: 'First actionable monitoring signal'
  source: 'Alert checkout success-rate'
  acknowledged_at: '2026-12-01T09:09:00+07:00'

declaration:
  declared_at: '2026-12-01T09:14:00+07:00'
  actor: 'Incident Commander ca trực'
  incident_channel: 'Kênh điều phối INC-2026-041'
  public_announcement_at: '2026-12-01T09:18:00+07:00'

response:
  mitigated_at: '2026-12-01T09:25:00+07:00'
  recovered_at: '2026-12-01T09:38:00+07:00'
  closed_at: '2026-12-01T09:45:00+07:00'
  recovery_evidence:
    - 'SLI checkout ổn định trong cửa sổ quan sát'
    - 'Synthetic checkout thành công'
    - 'Đối soát và xử lý backlog giao dịch'
```

Các nguồn bằng chứng trong ví dụ là mô tả rút gọn. Trong hệ thống thật, nên liên kết dashboard tại thời điểm sự cố, truy vấn log/trace, record paging, ticket và nội dung quyết định. Đối với dữ liệu nhạy cảm, dùng đường dẫn có kiểm soát truy cập và tránh đưa thông tin khách hàng vào timeline công khai.

### 8.2. Quy tắc timestamp và nguồn thời gian

1. **Dùng timestamp có ngày, giờ và múi giờ** (ISO 8601 với `Z` hoặc offset như `+07:00`). Không lưu riêng chuỗi `09:14` trong hồ sơ nhiều ngày hoặc nhiều khu vực.
2. **Đồng bộ đồng hồ hệ thống** và biết độ lệch có thể xảy ra. Nếu hai hệ thống lệch giờ, lấy timestamp từ nguồn đáng tin cậy hơn hoặc ghi rõ sai số; không suy ra thứ tự nhân quả từ vài mili giây chênh lệch.
3. **Phân biệt event time, ingestion time, observation time**; metric bucket cần lưu độ phân giải.
4. **Lưu nguyên bản và lịch sử hiệu chỉnh**: nếu `impact_started_at` đổi từ 09:05 sang 09:02 sau đối soát, ghi ai thay đổi, lúc nào và bằng chứng gì.
5. **Ghi rõ trạng thái chứng cứ**: đã xác minh, ước lượng, giả thuyết, chưa biết. Postmortem có thể cập nhật điều tra mà không viết lại lời khai/bối cảnh thời điểm ứng phó.
6. **Không dùng giờ gửi tin nhắn làm đại diện cho mọi sự kiện**: kỹ sư có thể gửi thông báo lúc 09:20 về một thao tác thực hiện lúc 09:17.

### 8.3. Ghi nhận quyết định trong quá trình Incident Command

Mẫu một dòng timeline hữu dụng:

> `09:14+07:00 | DECLARED | IC ca trực công bố SEV2 vì checkout vùng A lỗi 12% | bằng chứng: dashboard/alert liên kết | next update: 09:25`

Khi chuyển ca, người nhận cần biết **ảnh hưởng thực tế bắt đầu khi nào**, **đã được nhận biết bằng tín hiệu gì**, **khi nào chính thức công bố** và **ai đang chịu trách nhiệm**. Ba mốc đúng giúp người mới không phải đoán từ một đoạn chat dài.

## 9. Điều tra chênh lệch giữa các mốc để cải tiến năng lực ứng phó

Các khoảng chênh không chỉ phục vụ báo cáo KPI. Chúng chỉ ra **đoạn nào trong quy trình cần sửa**.

| Quan sát | Có thể phản ánh | Hành động điều tra/cải tiến |
|---|---|---|
| `impact_started_at → detected_at` dài | Thiếu SLI hướng người dùng, threshold chưa đúng, alert bị suppress, thiếu synthetic check hoặc lỗi âm thầm. | Bổ sung theo dõi kết quả nghiệp vụ, kiểm tra độ phủ theo vùng/tenant, giảm trễ pipeline và cảnh báo nhiễu. |
| `detected_at → acknowledged_at` dài | On-call không nhận page, lịch trực sai, notification thất bại, alert bị bỏ qua. | Diễn tập paging, cấu hình escalation tự động, xác minh đường thông báo ngoài giờ. |
| `acknowledged_at → declared_at` dài | Mơ hồ ai có quyền declare, tiêu chí SEV không rõ, mất thời gian tranh luận nguyên nhân. | Làm rõ ngưỡng declare, quyền hạn IC, mẫu thông báo và quy trình escalation trong runbook. |
| `declared_at → public_announcement_at` dài | Chưa phân vai communications, thiếu mẫu thông báo, phê duyệt chậm. | Chuẩn hóa thông điệp ảnh hưởng/chưa biết/mốc cập nhật; diễn tập phối hợp hỗ trợ khách hàng. |
| `mitigated_at → recovered_at` dài | Backlog, dữ liệu cần đối soát, hệ thống chưa ổn định hoặc tiêu chí phục hồi mơ hồ. | Bổ sung check end-to-end, dashboard xử lý nền và checklist phục hồi. |

Ví dụ khi thấy detection delay 27 phút, **không nên kết luận “on-call phản ứng chậm”** nếu alert chỉ phát ở phút 25. Vấn đề chính có thể nằm ở khả năng quan sát dịch vụ. Tương tự, declaration delay dài không nhất thiết là cá nhân thiếu quyết đoán: runbook có thể thiếu tiêu chí công bố, hoặc cơ chế tạo incident đang lỗi.

Trong postmortem không đổ lỗi, nên hỏi: “Tại thời điểm đó, người trực **nhìn thấy bằng chứng gì, có quyền làm gì và được hỗ trợ bởi công cụ nào?**” thay vì “Ai đáng lẽ phải biết sớm hơn?”. Kết quả nên là action item có chủ sở hữu, thời hạn và cách đo hiệu quả.

## 10. Tình huống dễ nhầm và cách xử lý

### Tình huống A: Khách hàng báo trước hệ thống giám sát

- 10:01: Một khách hàng thực hiện thanh toán nhưng không nhận kết quả.
- 10:04: Khách hàng gửi ticket có đủ thông tin để nhận ra lỗi.
- 10:08: Monitoring mới phát alert.
- 10:12: On-call declare SEV2.

Nếu điều tra xác định ảnh hưởng bắt đầu lúc 10:01, ghi `impact_started_at=10:01`. Theo quy ước “tín hiệu đủ hành động đầu tiên”, `detected_at=10:04` từ ticket, **không phải** 10:08 chỉ vì monitoring là nguồn tự động. Ghi `declared_at=10:12`; rút kinh nghiệm vì khách hàng đã phát hiện trước hệ thống cảnh báo.

### Tình huống B: Phát hiện lỗi dữ liệu muộn

- 02:00: Batch tính sai số dư một nhóm giao dịch.
- 09:30: Đối soát phát hiện số dư không khớp.
- 09:40: IC declare incident dữ liệu; đội kỹ thuật cô lập đường ghi và điều tra.

Nếu xác minh thấy dữ liệu sai bắt đầu từ batch 02:00, `impact_started_at=02:00`, dù khách hàng chưa gửi phản ánh. `detected_at=09:30`; `declared_at=09:40`. Cần làm rõ **phạm vi dữ liệu cần sửa** thay vì chỉ dựa vào HTTP success rate. Timeline có thể được cập nhật nếu truy ra batch trước đó cũng sai.

### Tình huống C: Deploy chứa bug nhưng chưa có request lỗi

- 13:00: Deploy phiên bản có lỗi vào vùng canary không có traffic thực tế.
- 13:05: Synthetic test thất bại và on-call nhận cảnh báo.
- 13:09: Đội trực tạm dừng rollout, không có người dùng production bị ảnh hưởng.

Mốc 13:00 là thời điểm đưa bug vào môi trường, 13:05 là thời điểm phát hiện nguy cơ. **Không bịa mốc bắt đầu ảnh hưởng khách hàng**. Tùy quy định, ghi một near miss hoặc incident phòng ngừa; đánh giá công cụ canary phát hiện sớm như một thành công vận hành.

### Tình huống D: Công bố sự cố trước khi gửi status page

- 17:10: IC declare SEV1 và huy động nhóm kỹ thuật.
- 17:12: Communications Lead chuẩn bị thông báo có xác minh phạm vi.
- 17:15: Status page công bố tới khách hàng.

`declared_at=17:10`; `public_announcement_at=17:15`. Khi phân tích truyền thông, ghi **5 phút** từ công bố nội bộ đến thông báo bên ngoài theo hai mốc này. Không thay `declared_at` bằng 17:15.

## 11. Checklist khi ghi và kiểm tra timeline

Trước khi công bố bản ghi incident cuối cùng hoặc gửi dữ liệu cho postmortem, người phụ trách nên tự kiểm tra:

- [ ] Đã ghi riêng `impact_started_at`, `detected_at` và `declared_at`, không dùng một trường “incident started” mơ hồ.
- [ ] Đã tách `defect_introduced_at`/`triggered_at` khỏi thời điểm **người dùng thực sự bị ảnh hưởng**.
- [ ] Mốc phát hiện tuân thủ định nghĩa đã thống nhất; còn lưu alert, ticket, notification và acknowledgment khi cần.
- [ ] Mốc declare có ID incident, người ra quyết định, severity tạm thời, phạm vi và nguồn ghi nhận.
- [ ] Mốc thông báo khách hàng được ghi riêng nếu có truyền thông bên ngoài.
- [ ] Mỗi timestamp có ngày/múi giờ, bằng chứng, độ phân giải và mức tin cậy phù hợp.
- [ ] Các mốc ước lượng/không xác định được đánh dấu, không tạo độ chính xác giả.
- [ ] Công thức đo khoảng trễ và định nghĩa KPI đã được nêu rõ, xử lý các timeline ngoại lệ.
- [ ] Nếu điều tra cập nhật mốc, lịch sử và lý do hiệu chỉnh vẫn có thể truy vết.
- [ ] Đã xem khoảng trễ gợi ý cải tiến gì cho monitoring, escalation, Incident Command, runbook và diễn tập.

## 12. Tự luyện tập với đáp án

**Bài 1.** Một dashboard cho thấy giao dịch bắt đầu thất bại lúc 11:03. Alert tự động phát lúc 11:08, kỹ sư nhận page lúc 11:10, xác nhận xử lý lúc 11:11 và declare incident lúc 11:17. Đội sử dụng quy ước `detected_at = first actionable monitoring signal`. Hãy xác định ba mốc chính và thời gian từ ảnh hưởng đến phát hiện, từ phát hiện đến công bố.

**Đáp án bài 1:**
`impact_started_at=11:03`, `detected_at=11:08`, `declared_at=11:17`. Trễ phát hiện là **5 phút**; trễ từ phát hiện đến công bố là **9 phút**. `acknowledged_at=11:11` và `notified_at=11:10` là các mốc riêng.

**Bài 2.** Một bản deploy diễn ra lúc 14:00; hệ thống không có request lỗi trong 20 phút. Lỗi người dùng đầu tiên được xác minh lúc 14:20, ticket đến lúc 14:26, incident được công bố lúc 14:30. Có thể viết `impact_started_at=14:00` vì deploy chứa bug không? Nếu tổ chức chọn “tín hiệu đủ hành động đầu tiên” làm thời điểm phát hiện thì `detected_at` là khi nào?

**Đáp án bài 2:**
**Không.** `14:00` là mốc deploy hoặc đưa bug vào hệ thống; `impact_started_at=14:20` theo bằng chứng. Nếu ticket lúc 14:26 là tín hiệu đầu tiên đủ để nhận ra sự cố, `detected_at=14:26`; `declared_at=14:30`. Khoảng trễ phát hiện là **6 phút**.

**Bài 3.** Metrics chỉ có bucket 5 phút cho thấy ảnh hưởng bắt đầu đâu đó trong **16:00–16:05**, hệ thống phát hiện lúc 16:09 và công bố sự cố lúc 16:12. Có nên công bố “trễ phát hiện đúng 9 phút”?

**Đáp án bài 3:**
**Không.** Khoảng trễ phát hiện nằm trong khoảng **4–9 phút** tùy thời điểm bắt đầu thực tế. Hồ sơ phải giữ `impact_started_at` là mốc ước lượng hoặc khoảng thời gian và ghi rõ nguồn metrics có độ phân giải 5 phút. Trễ phát hiện đến công bố là **3 phút**, nếu hai mốc này được ghi chính xác.

**Điểm cần nhớ:** “bắt đầu” trả lời **khi nào ảnh hưởng xảy ra**, “phát hiện” trả lời **khi nào có tín hiệu được nhận diện**, “công bố” trả lời **khi nào tổ chức chính thức kích hoạt ứng phó**. Ghi đúng từng mốc giúp đánh giá công bằng năng lực giám sát, quyết định điều phối và trách nhiệm truyền thông, đồng thời làm cho postmortem và các bài diễn tập sau này thực sự có ích.
