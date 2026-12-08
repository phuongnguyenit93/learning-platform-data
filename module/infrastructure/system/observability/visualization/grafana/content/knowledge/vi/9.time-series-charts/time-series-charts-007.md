# Điều chỉnh nối khoảng trống mà không che dữ liệu thiếu

Trong dashboard vận hành, một đường biểu đồ **liền mạch** có thể tạo cảm giác dịch vụ hoạt động ổn định suốt cả khoảng thời gian. Nhưng nếu hệ thống giám sát ngừng nhận mẫu trong ba phút, việc Grafana nối hai điểm có giá trị hợp lệ ở hai đầu khoảng trống có thể khiến người xem tưởng rằng **đã có số liệu chứng minh trạng thái ở giữa**. Đây là một rủi ro quan trọng khi theo dõi availability, request rate, độ trễ hoặc tài nguyên trong lúc xử lý sự cố.

Bài thuộc chương **Biểu đồ thời gian** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Ở bài này, ta tập trung vào lựa chọn hiển thị **Connect null values** trong panel **Time series**, cách phát hiện khoảng dữ liệu thiếu và phương án biểu diễn trung thực.

> **Nguyên tắc:** Nối đường qua khoảng trống là **lựa chọn trực quan hóa**, không phải phép đo mới. Một đường nối giữa hai điểm hợp lệ **không chứng minh** hệ thống có dữ liệu hay hoạt động bình thường giữa chúng. Trước khi chọn nối hay ngắt, phải phân biệt **giá trị 0, giá trị null, mốc thời gian không có điểm và toàn bộ series không có dữ liệu**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện sự khác biệt giữa **0**, **null**, **No data**, **mốc không có sample** và **series biến mất** trong biểu đồ Grafana.
2. Giải thích tác dụng của **Connect null values: Never, Always, Threshold** trong Time series và giới hạn của mỗi chế độ.
3. Hiểu khi nào cần dùng tùy chọn **Disconnect values** (nếu phiên bản Grafana hỗ trợ) để ngắt đường khi **khoảng cách thời gian giữa các điểm quá lớn**, kể cả khi không có hàng null rõ ràng.
4. Chọn ngưỡng ngắt đường dựa trên **scrape interval, query step, ingest delay** và mục tiêu phát hiện gián đoạn.
5. Kiểm tra dữ liệu nguồn, query và các transformations trước khi quyết định dùng cách vẽ nào.
6. Thiết kế dashboard thể hiện **dữ liệu thiếu như một trạng thái cần chú ý**, không che mất outage hoặc nhầm lẫn nó với giá trị 0.
7. Thực hành kiểm chứng bằng dữ liệu ví dụ, đối chiếu Prometheus/Loki và sử dụng Explore để phân tích sự cố.

## 2. Tại sao các khoảng trống quan trọng?

### 2.1. Một đường liền mạch có thể kể sai câu chuyện

Giả sử một dịch vụ được đo **độ dài queue** mỗi phút:

| Thời điểm | Giá trị queue đo được | Trạng thái dữ liệu |
|---|---:|---|
| 10:00 | 14 | Có mẫu |
| 10:01 | 15 | Có mẫu |
| 10:02 | — | Thiếu dữ liệu |
| 10:03 | — | Thiếu dữ liệu |
| 10:04 | 16 | Có mẫu |
| 10:05 | 17 | Có mẫu |

Nếu Grafana nối đường từ **10:01 (15)** sang **10:04 (16)**, đoạn nối cho cảm giác queue chỉ tăng nhẹ. Nhưng thực tế, queue có thể đã lên **500** rồi xuống, hoặc dịch vụ đã ngừng báo cáo. Không có số liệu ở giữa thì **không thể khẳng định một trong hai khả năng**.

Nếu giữ khoảng trống, người vận hành nhận ra cần tìm nguyên nhân thu thập dữ liệu bị gián đoạn. Mục đích của biểu đồ không chỉ là đẹp: nó còn phải giúp **phát hiện những vùng không thể kết luận**.

### 2.2. Thiếu dữ liệu không đồng nghĩa ứng dụng bị lỗi

Một khoảng trống có thể do:

- Prometheus không scrape được target hoặc target tạm thời biến mất khỏi service discovery.
- Prometheus hoặc hệ thống lưu trữ metrics bị gián đoạn, kết nối mạng không ổn định.
- Metric không được xuất trong một giai đoạn, tiến trình restart hoặc nhãn metric thay đổi.
- Time range không chứa dữ liệu hoặc retention đã hết.
- Truy vấn lọc sai nhãn **service**, **env**, **job**, **instance**.
- Query sử dụng cửa sổ quá ngắn khiến một hàm như **rate** không đủ mẫu để trả kết quả.
- Query trả dữ liệu có timestamp thưa; không có các hàng ở khoảng giữa.
- Transformation lọc mất field, tạo null khi join, hoặc cấu hình hiển thị xử lý missing values.
- Với Loki, stream không có log phù hợp trong thời gian đó, hoặc ingestion/query chưa hoàn tất.

**Vì vậy, trước khi điều chỉnh cách nối đường, phải xác định khoảng trống thuộc loại nào.** Một khoảng trống do query sai không nên được “khắc phục” bằng cách bật nối.

## 3. Bốn trạng thái dữ liệu dễ bị nhầm

| Trạng thái | Ví dụ | Ý nghĩa cần kiểm tra | Có nên vẽ như 0? |
|---|---|---|---|
| **Giá trị 0** | Queue depth thực sự bằng 0; **up=0** | Giá trị được đo và ghi nhận | **Có**, nếu đơn vị và metric đúng |
| **Null / missing value** | Hàng tại 10:02 có Time nhưng Value là null | Có mốc nhưng thiếu giá trị hợp lệ | **Không mặc định** |
| **Không có mốc/điểm** | Có 10:01 và 10:04, không có hàng ở giữa | Không biết có những mẫu nào trong khoảng | **Không mặc định** |
| **No data / series vắng mặt** | Query không trả series nào trong khoảng | Có thể không có nguồn, nhãn sai, hết retention hoặc không có event | **Không mặc định** |

Cần lưu ý thêm: **NaN** hoặc giá trị không hữu hạn từ backend có thể được adapter/visualization xử lý như giá trị đặc biệt hoặc khoảng trống tùy nguồn. Không tự suy mọi điểm không vẽ được đều là null được trả rõ ràng.

### 3.1. Null khác 0

Với **HTTP requests/giây**, giá trị **0** có thể nghĩa là không có request. Nhưng nếu cả hệ thống phải luôn phục vụ traffic mà metric mất dữ liệu, thay null bằng 0 sẽ khiến người xem nghĩ request giảm về 0 theo cách đo đáng tin cậy.

Với **up** của Prometheus, **0** thường biểu thị một scrape thất bại đối với target vẫn được Prometheus theo dõi; **1** biểu thị scrape thành công. Một target bị loại khỏi discovery có thể khiến series **up** biến mất, không nhất thiết tiếp tục có giá trị 0.

### 3.2. Một hàng null khác một timestamp bị bỏ qua

Xem hai bộ dữ liệu:

**Dữ liệu A — Có các mốc chứa null:**

| Time | Value |
|---|---:|
| 10:00 | 14 |
| 10:01 | 15 |
| 10:02 | null |
| 10:03 | null |
| 10:04 | 16 |

**Dữ liệu B — Không có hàng tại các mốc bị thiếu:**

| Time | Value |
|---|---:|
| 10:00 | 14 |
| 10:01 | 15 |
| 10:04 | 16 |

Cả hai cùng thiếu quan sát ở 10:02 và 10:03 về mặt thực tế, nhưng biểu diễn dữ liệu khác nhau. Với **A**, lựa chọn **Connect null values** có thể quyết định đường được nối qua các null hay không. Với **B**, vì không có hàng null, renderer có thể nối hai điểm liên tiếp **10:01 → 10:04** ngay cả khi đặt **Connect null values = Never**. Muốn biểu diễn khoảng thời gian bất thường của B, cần xem thêm **Disconnect values** (nếu có) hoặc cung cấp dữ liệu/khoảng trống rõ ràng phù hợp.

> **Sai lầm thường gặp:** “Tôi đã chọn Never nên không thể có đường nối qua dữ liệu thiếu.” Điều đó chỉ đúng với cách biểu diễn dữ liệu khiến Grafana nhận ra có khoảng null cần ngắt. Kiểm tra **khoảng cách timestamp thực tế** mới biết có thiếu điểm không.

### 3.3. No data toàn panel là trường hợp khác

Nếu query không trả bất kỳ frame/series hợp lệ nào, Grafana có thể hiển thị **No data** thay vì một đường có chỗ đứt. Lúc đó **Connect null values** không thể tự tạo dữ liệu để hiển thị.

Nếu một panel có nhiều series và chỉ một series vắng mặt, những series còn lại vẫn có thể vẽ bình thường. Cần bổ sung chỉ số kiểm tra sự có mặt của dữ liệu hoặc bảng trạng thái khi sự vắng mặt của một thành phần là quan trọng.

## 4. Cách Grafana chuyển dữ liệu thành đường Time series

~~~mermaid
flowchart TD
    A["Data source<br/>Prometheus / Loki / SQL"] --> B["Query result<br/>frames + field Time/Value"]
    B --> C["Transformations nếu có"]
    C --> D["Time series renderer"]
    D --> E{"Mốc bị thiếu được biểu diễn thế nào?"}
    E -- "Có null" --> F["Connect null values<br/>Never / Always / Threshold"]
    E -- "Không có hàng timestamp" --> G["Xét khoảng cách giữa hai điểm<br/>và Disconnect values nếu có"]
    F --> H["Đường hiển thị"]
    G --> H
    H --> I["Người xem diễn giải<br/>cùng metric về tính đầy đủ dữ liệu"]
~~~

Sơ đồ là mô hình tư duy: thứ tự xử lý cụ thể và cách adapter mã hóa điểm thiếu còn tùy plugin/phiên bản Grafana. Ý nghĩa quan trọng là **cách vẽ diễn ra trên dữ liệu sau truy vấn và transformation**, không can thiệp để Prometheus scrape lại phần đã mất.

Một frame có thể chứa các field kiểu time và number, hoặc nhiều frame chứa nhiều series. Khi dùng transformations như **Join by field**, các timestamp không trùng có thể tạo thêm null; cách hiển thị vì thế có thể đổi dù PromQL ban đầu không thay đổi.

## 5. Connect null values: Never, Always và Threshold

Trong cấu hình panel **Time series**, tìm nhóm tùy chọn đường vẽ, thường nằm ở **Graph styles → Connect null values** hoặc phần tương đương theo phiên bản Grafana.

### 5.1. Never — Giữ khoảng đứt ở null

**Never** yêu cầu không nối qua những điểm null mà renderer nhận biết.

**Phù hợp khi:**

- Biểu đồ dùng để quyết định tình trạng vận hành và missing values quan trọng.
- Có nguy cơ sự cố giám sát bị che mất nếu nối đường.
- Cần thấy điểm bắt đầu/kết thúc một giai đoạn thiếu mẫu.
- Dữ liệu có những mốc null rõ ràng, tạo bởi query hoặc transformation có chủ đích.

**Giới hạn:** Không nhất thiết ngắt được đoạn rất dài nếu **không có hàng null ở giữa**, vì hai điểm có thể được coi là hai điểm liên tiếp của series. Cần Inspect timestamp và cân nhắc Disconnect values.

### 5.2. Always — Luôn nối qua các null có thể nối

**Always** tạo đường nối giữa các giá trị hợp lệ ở hai phía của khoảng null, giúp biểu đồ dễ nhìn khi khoảng thiếu nhỏ và bài toán ưu tiên xu hướng tổng quan.

Ví dụ queue có **15 tại 10:01**, null ở 10:02–10:03, **16 tại 10:04**. Chọn Always sẽ tạo một đoạn trực quan giữa 15 và 16. Nhưng đoạn nối **không có phép đo thực tế** tại 10:02 và 10:03; tooltip hoặc đường nối có thể khiến người xem suy đoán có những giá trị trung gian, điều không được dữ liệu xác nhận.

**Chỉ nên dùng khi:**

- Việc nối phục vụ trình bày, người xem biết rõ khoảng dữ liệu thiếu.
- Các khoảng thiếu nhỏ, chấp nhận được theo đặc tính nguồn.
- Dashboard có chỉ báo riêng về chất lượng dữ liệu hoặc chú thích.
- Dữ liệu không được dùng như bằng chứng rằng dịch vụ liên tục khỏe mạnh.

**Không nên dùng mặc định cho** đồ thị availability, incident timeline, việc xác định thời gian mất dữ liệu hay điều tra nguyên nhân khi tính đầy đủ mẫu là yêu cầu cốt lõi.

### 5.3. Threshold — Chỉ nối khoảng thiếu ngắn

**Threshold** là lựa chọn trung gian: Grafana có thể nối qua khoảng null **khi độ dài khoảng thiếu nằm trong ngưỡng cho phép**, và ngắt nếu khoảng quá dài. Giá trị ngưỡng thể hiện **thời lượng**, cần cấu hình theo dữ liệu thực tế. Các tên và đơn vị nhập ngưỡng có thể khác theo phiên bản.

Ví dụ, một metric dự kiến có điểm mỗi **30 giây**; chọn ngưỡng **2 phút** để có thể nối những khoảng thiếu ngắn nhưng tránh kéo đường liên tục qua một outage thu thập dữ liệu dài hơn.

| Tình huống | Khoảng giữa hai điểm hợp lệ | Với threshold minh họa 2 phút |
|---|---:|---|
| Một điểm thiếu, sau đó có điểm hợp lệ | 1 phút | Có thể nối nếu giữa có null được nhận diện và logic threshold cho phép |
| Thiếu vài điểm, sau 90 giây có dữ liệu | 1 phút 30 giây | Có thể nối |
| Thiếu liên tục, sau 5 phút mới có mẫu | 5 phút | Nên ngắt đường |
| Không có hàng null, chỉ có hai timestamp cách 5 phút | 5 phút | Cần kiểm tra thêm **Disconnect values** hoặc cách biểu diễn đầu vào |

**Đừng lấy 2 phút như một chuẩn chung.** Ngưỡng phải phụ thuộc nhịp thu thập, độ phân giải query, độ trễ backend và mục tiêu vận hành. Nếu thông số thay đổi theo zoom, một threshold cố định cũng phải được diễn giải theo khoảng thời gian thực tế, không chỉ theo số điểm.

### 5.4. Bảng lựa chọn nhanh

| Chế độ | Cách nhìn | Rủi ro chính | Tình huống phù hợp |
|---|---|---|---|
| **Never** | Ngắt tại null | Có thể vẫn nối điểm cách xa nhau khi thiếu hàng timestamp | Sự cố, chất lượng dữ liệu, metric cần kiểm chứng |
| **Always** | Giữ đường liền qua null | Che giai đoạn thiếu quan sát | Xu hướng tổng quan ít nhạy với khoảng thiếu nhỏ, có cảnh báo dữ liệu |
| **Threshold** | Nối ngắn, ngắt dài | Ngưỡng sai làm che outage hoặc làm biểu đồ đứt quá nhiều | Metric có nhịp đo kỳ vọng và dung sai rõ ràng |

Chọn chế độ là **quyết định về khả năng đọc và mức chấp nhận thiếu dữ liệu**, không phải lời khẳng định backend đã cung cấp các phép đo ở khoảng trống.

## 6. Disconnect values: ngắt khi hai điểm hợp lệ cách nhau quá xa

Trong các phiên bản Grafana Time series có **Disconnect values**, tùy chọn này xử lý trường hợp **hai điểm liên tiếp có timestamp cách nhau quá xa**, kể cả khi không có giá trị null nằm ở giữa.

Thông thường có lựa chọn tương tự:

- **Never**: không chủ động ngắt đường chỉ vì khoảng thời gian giữa hai điểm.
- **Threshold**: ngắt đường khi khoảng cách giữa các điểm vượt/đạt ngưỡng thời gian đã cấu hình theo cách phiên bản hiện tại áp dụng.

### 6.1. Tại sao cần cả hai tùy chọn?

**Connect null values** chủ yếu giải quyết **cách biểu diễn một chuỗi có null**. **Disconnect values** giải quyết **khoảng cách thời gian giữa các điểm thực tế**.

Ví dụ backend trả:

~~~text
10:00 -> 120
10:01 -> 122
10:02 -> không có hàng
10:03 -> không có hàng
10:04 -> không có hàng
10:05 -> 125
~~~

Dữ liệu kết quả chỉ gồm 10:00, 10:01 và 10:05. Nếu bật Connect null values = Never nhưng renderer vẫn nối 10:01 → 10:05 vì không có null được mã hóa, **Disconnect values với threshold nhỏ hơn khoảng 4 phút** có thể giúp hiện khoảng đứt.

Hai tùy chọn không thay thế nhau: chúng giải quyết **hai hình thức khoảng thiếu khác nhau**. Nếu phiên bản Grafana không có Disconnect values, cần dùng cách truy vấn/chuẩn bị dữ liệu để biểu diễn mốc thiếu phù hợp, hoặc dùng panel riêng thể hiện chất lượng quan sát.

### 6.2. Chọn threshold dựa trên step và nguồn

Giả sử:

- Prometheus scrape mỗi **15 giây**.
- Panel query range có **step 1 phút**.
- Các điểm trả về đúng bình thường cách nhau **1 phút**.
- Muốn đường bị ngắt khi không có điểm nào trong khoảng **hơn 2 phút**.

Ngưỡng khoảng **2 phút** có thể là điểm khởi đầu để thử. Đừng chọn **10 giây** trong trường hợp này: ngay cả hai điểm hợp lệ liên tiếp cách nhau một phút cũng có nguy cơ bị ngắt. Nếu step của panel tăng từ 1 phút lên 5 phút khi zoom out, ngưỡng 2 phút có thể ngắt **mọi đoạn liên tiếp** dù backend trả kết quả bình thường.

Vì vậy:

1. Xác định **query step thực tế**, không chỉ scrape interval.
2. Kiểm tra timestamp các điểm trong **Inspect → Data**.
3. Chọn ngưỡng lớn hơn khoảng thời gian thông thường giữa các điểm, đồng thời nhỏ hơn outage mà bạn muốn phát hiện.
4. Thử ở nhiều **time ranges/độ rộng panel**; điều chỉnh Min interval/Max data points hoặc ngưỡng khi cần.
5. Nếu cần phát hiện thiếu dữ liệu theo SLA bất kể zoom, tạo **tín hiệu kiểm tra dữ liệu riêng** thay vì chỉ phụ thuộc đường vẽ.

## 7. Những gì một đường nối không được phép khiến người xem kết luận

### 7.1. Không suy giá trị trung gian từ đoạn nối

Đường thẳng từ **100 tại 10:01** tới **110 tại 10:05** không chứng minh 10:03 là 105. Đó là phép nối hình học giữa hai điểm có dữ liệu; không phải quan sát và cũng không phải phép nội suy có kiểm chứng trên nguồn.

Nếu bài toán cần ước lượng giá trị thiếu theo mô hình, phải mô tả rõ phương pháp ước lượng, độ tin cậy và lý do; **Connect null values** không đáp ứng yêu cầu này.

### 7.2. Không suy hệ thống luôn healthy

Một đường CPU ổn định tại hai đầu outage metric không chứng minh CPU ổn định trong outage. Một đường request rate liên tục không chứng minh request vẫn phục vụ thành công trong khoảng các mẫu bị thiếu.

### 7.3. Không suy điểm thiếu bằng 0

Với **request rate**, số 0 có thể đúng nếu metric được thu thập và thực sự không có request. Với **log count**, không có log phù hợp có thể mang ý nghĩa 0 nhưng query không trả series cũng có thể do stream không xuất hiện hoặc bộ lọc sai. Cần kiểm chứng pipeline và ngữ nghĩa dữ liệu trước khi thay null bằng 0.

### 7.4. Không dùng nối đường để tính lại KPI

Tạo đường vẽ liên tục không nên được dùng làm cách tính **availability, error budget, downtime hoặc average**. Các KPI này phải có định nghĩa rõ về dữ liệu thiếu và được tính ở query/backend hoặc tầng tổng hợp phù hợp; tùy chọn nét vẽ không thay đổi các mẫu nguồn.

## 8. Hướng dẫn cấu hình trong panel Time series

Tên menu có thể khác theo phiên bản Grafana, nhưng trình tự thao tác vẫn là **mở panel → điều chỉnh Graph styles → xác minh dữ liệu**.

### Bước 1 — Chọn panel

1. Đăng nhập Grafana, mở dashboard có quyền chỉnh sửa.
2. Tại panel chứa metric cần kiểm tra, chọn **Edit**.
3. Xác nhận visualization là **Time series**.
4. Đặt time range đủ rộng để bao trùm thời điểm trước, trong và sau khoảng thiếu nghi ngờ.

Nếu đang ở production dashboard do nhóm vận hành dùng, nên dùng bản thực hành hoặc một bản sao có quyền sửa phù hợp trước khi chỉnh cách hiển thị chung.

### Bước 2 — Kiểm tra dữ liệu trước khi chỉnh nét vẽ

1. Mở panel menu hoặc **Inspect → Data** (tên có thể khác theo phiên bản).
2. Quan sát có field **Time** và các field số nào.
3. Tìm các giá trị **null**, khoảng timestamp bất thường, hoặc series hoàn toàn thiếu.
4. Nếu panel có transformations, so sánh dữ liệu **trước và sau transformations** khi UI cho phép.
5. Kiểm tra cả query gốc trong **Explore**, đặc biệt khi panel dùng phép **Reduce, Join by field, Filter data by values**.

Nếu query không trả điểm nào, thay đổi Connect null values sẽ không giải quyết được lỗi.

### Bước 3 — Chọn Connect null values

1. Trong các tùy chọn visualization, tìm **Graph styles / Connect null values**.
2. Chọn **Never** để thể hiện các null là khoảng đứt.
3. Chuyển thử sang **Always** để quan sát những đoạn được nối.
4. Chuyển sang **Threshold** và nhập một khoảng thời gian có ý nghĩa nếu muốn nối các khoảng nhỏ.
5. So sánh cách biểu đồ thay đổi nhưng **không thay đổi query**; ghi lại chế độ nào làm giai đoạn thiếu dữ liệu khó nhìn thấy hơn.

### Bước 4 — Thiết lập Disconnect values nếu cần

Nếu dữ liệu có những timestamp cách xa nhưng không có hàng null ở giữa, tìm **Disconnect values**. Chọn **Threshold**, đặt ngưỡng phù hợp với query step, rồi kiểm tra xem đoạn dài có được ngắt không.

Nếu tùy chọn này không có trong phiên bản lab, không giả định nó luôn tồn tại. Thay vào đó, báo rõ giới hạn UI và sử dụng truy vấn hoặc một panel dữ liệu thiếu để phản ánh tình trạng thực tế.

### Bước 5 — Làm khoảng trống dễ quan sát

- Dùng **Show points** ở chế độ phù hợp để nhìn các điểm thực sự có dữ liệu; không hiểu đoạn nối là điểm đo.
- Chọn **Line width** và **Fill opacity** sao cho khoảng đứt vẫn dễ nhìn; tô màu đặc kín có thể làm người xem khó phát hiện phần trống.
- Đặt **đơn vị và legend rõ ràng** để phân biệt các series.
- Nếu có nhiều series, kiểm tra khoảng thiếu của từng series thay vì chỉ nhìn tổng.
- Thêm **annotation** cho đợt gián đoạn thu thập đã xác định nếu dashboard được dùng trong postmortem.
- Với độ đầy đủ dữ liệu quan trọng, bố trí thêm panel **scrape health / sample presence**; khoảng trống phải có cách phát hiện độc lập.

### Bước 6 — Apply, Save và mở lại

1. Chọn **Apply** để hoàn tất thay đổi panel.
2. Chọn **Save dashboard**, xác nhận lưu vào folder phù hợp.
3. Rời dashboard và mở lại từ danh sách hoặc URL đã lưu.
4. Kiểm tra lựa chọn **Connect null values**, **Disconnect values** và các thresholds vẫn đúng.
5. Kiểm tra cùng time range từng dùng khi so sánh; một time range khác có thể đổi query step và cách đường được vẽ.

**Áp dụng (Apply)** thay đổi panel trong phiên chỉnh sửa; **Save dashboard** lưu cấu hình bền vững. Không xem biểu đồ thay đổi ngay trên màn hình là bằng chứng đã lưu.

## 9. Ví dụ Prometheus: up, sự thiếu series và cửa sổ truy vấn

### 9.1. up=0 không phải No data

Trong môi trường Prometheus có job **checkout**, bắt đầu với:

~~~promql
up{job="checkout"}
~~~

- **up=1**: lần scrape của target thành công.
- **up=0**: lần scrape thất bại đối với target đang được theo dõi.
- **Không có series/điểm**: có thể target biến mất, bộ lọc sai, hết retention hoặc backend không có dữ liệu; không tương đương 0.

Khi vẽ **up**, không nên nối một khoảng không có điểm dài giữa hai giá trị **1** rồi kết luận target không từng bị gián đoạn. Cũng không nên biến mọi missing value thành **0** vì lúc đó panel khẳng định đã quan sát scrape thất bại, trong khi có thể chỉ mất pipeline dữ liệu.

### 9.2. Kiểm tra số mẫu trong cửa sổ

Nếu muốn kiểm tra xem từng target có bao nhiêu mẫu **up** trong 5 phút gần nhất:

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

Đây là **số sample của chuỗi đã tồn tại trong cửa sổ**, không phải tổng lần scrape dự kiến của mọi target. Ví dụ nếu scrape mỗi 15 giây, cửa sổ 5 phút thường có xấp xỉ vài chục mẫu tùy biên và jitter; nếu một target chỉ có 2 mẫu, cần kiểm tra vì sao ít.

**Giới hạn:** Khi một target hoàn toàn không có series trả về, một panel hiển thị **count_over_time** cũng có thể không có đường cho target đó. Muốn biết target nào **đáng lẽ phải tồn tại**, cần nguồn kiểm kê target hoặc danh sách instance kỳ vọng. Việc đếm chỉ trên những series còn tồn tại không tự phát hiện đầy đủ mọi target đã biến mất.

### 9.3. Kiểm tra vắng toàn bộ dữ liệu của một selector

Với một selector cụ thể, có thể tham khảo:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

Biểu thức này trả về tín hiệu khi **không có series nào có mẫu phù hợp trong cả cửa sổ 5 phút**; nếu có ít nhất một series chứa mẫu, thông thường kết quả không phát một giá trị cảnh báo cho việc vắng toàn bộ. Nó **không** tự liệt kê mọi instance bị mất nếu job vẫn còn những instance khác.

Để theo dõi một target cụ thể, cần chọn đúng labels hoặc kết hợp với danh sách target kỳ vọng. Khi ứng dụng không có metric, không nên lấy sự vắng mặt của kết quả **absent_over_time** làm bằng chứng tất cả instance đều khỏe.

### 9.4. rate có thể làm khoảng trống trông khác

Ví dụ một counter:

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

**rate** dùng các mẫu trong cửa sổ 5 phút tại mỗi thời điểm đánh giá. Nếu raw counter ngừng có mẫu trong một phút, query **rate(...[5m])** đôi khi vẫn có đủ mẫu cũ để tiếp tục trả một giá trị cho đến khi chúng rời cửa sổ hoặc không đủ mẫu.

Đây là **tác dụng của phép tính window**, không phải tính năng Connect null values. Muốn kiểm tra việc mất scrape ở đúng thời điểm, cần xem thêm metric raw, **up**, số mẫu trong window và tình trạng data source; không chỉ xem đường rate đã tổng hợp.

### 9.5. Đừng tự động gộp mọi instance trước khi kiểm tra

~~~promql
sum by (instance) (
  up{job="checkout"}
)
~~~

Một panel theo instance có thể chỉ ra target nào đang báo **0**. Nếu chỉ vẽ **sum(up{job="checkout"})**, đường tổng có thể gần như giữ nguyên khi một instance mất nhưng một instance khác mới xuất hiện; hoặc giảm do mất cả series, điều không đồng nghĩa scrape fail của target vẫn được theo dõi.

Đối với dashboard sức khỏe, có thể dùng cả **tổng số target scrape thành công**, **số target được kỳ vọng** (nếu có) và **bảng trạng thái instance** để tránh để phép tổng hợp che mất dữ liệu thiếu.

## 10. Ví dụ Loki: không có log khác thiếu log

Loki là backend lưu log; một log stream có thể **không phát log nào** trong một khoảng thời gian, kể cả khi ứng dụng vẫn khỏe. Ví dụ:

~~~logql
{service="checkout"} |= "ERROR"
~~~

Nếu không có dòng log ERROR tại 10:02, có ít nhất ba khả năng: không xảy ra lỗi, lỗi không được log dưới chữ ERROR, hoặc ingestion/nhãn lọc có vấn đề. Chỉ từ kết quả trống, không thể phân biệt các khả năng này.

Để vẽ số dòng lỗi theo thời gian, dùng metric query:

~~~logql
sum(
  rate({service="checkout"} |= "ERROR" [5m])
)
~~~

- Giá trị trả là **log lines/giây** trong cửa sổ 5 phút, nếu truy vấn trả numeric time series.
- Khi không có stream phù hợp, query có thể không trả series; cách hiển thị là No data hoặc missing, không nên mặc định coi là 0.
- Khi dữ liệu tới chậm, khoảng trống gần thời điểm hiện tại có thể là **ingestion lag**, không nhất thiết là sự cố ứng dụng.
- Khi LogQL dùng cửa sổ **[5m]**, hai điểm có thể được đánh giá cách nhau 1 phút nhưng mỗi điểm đều tính trên **5 phút dữ liệu log**.

**Phần nối đường của Grafana không thay đổi việc Loki có lưu log trong khoảng đó hay không.** Nếu cần biết log pipeline còn hoạt động, theo dõi metric về ingestion hoặc heartbeat được instrument riêng, thay vì suy pipeline khỏe từ một đường error log rate liên tục.

## 11. Liên kết logs và traces mà không ngụy tạo trạng thái liên tục

Trong module Grafana, panel metrics thường được dùng làm điểm bắt đầu đi đến **Explore → Loki** và **Tempo trace view** để điều tra.

~~~mermaid
flowchart TD
    A["Time series: xuất hiện khoảng thiếu mẫu"] --> B["Kiểm tra query + Inspect Data"]
    B --> C{"Có dấu hiệu mất thu thập?"}
    C -- "Có" --> D["Kiểm tra up/scrape/ingestion<br/>và log collector"]
    C -- "Chưa rõ" --> E["Explore Loki theo time range<br/>và nhãn service"]
    D --> E
    E --> F{"Có trace_id hoặc exemplar?"}
    F -- "Có" --> G["Mở Tempo trace view<br/>đối chiếu span"]
    F -- "Không" --> H["Ghi rõ giới hạn dữ liệu<br/>sampling / retention / missing context"]
    G --> I["So sánh với dấu mốc deploy<br/>và tình trạng service"]
    H --> I
~~~

Trace không được tìm thấy có thể do **sampling, retention, ingest delay hoặc bộ lọc**. Không nên nối khoảng thiếu ở panel metric chỉ vì vẫn tìm thấy một số traces trước/sau giai đoạn đó. Dữ liệu logs/traces hỗ trợ kiểm chứng từng sự kiện, nhưng không thay thế việc hiểu **độ đầy đủ của chuỗi metric**.

Khi thiết kế data links, giữ **service**, **environment** và **time range** bao trùm khoảng nghi vấn; một điểm rate đánh giá ở 10:05 có thể sử dụng dữ liệu từ vài phút trước đó. Đừng chỉ mở cửa sổ vài giây tại 10:05 rồi kết luận không có log liên quan.

## 12. Ví dụ tái hiện có null rõ ràng trong bảng dữ liệu

Đây là **thí nghiệm tùy chọn** nếu phòng lab đã có một PostgreSQL data source được phép truy vấn. Không cần thêm data source để hoàn thành bài nếu môi trường chỉ có Prometheus/Loki; khi đó người học có thể dùng bảng ở mục 3 và đọc kết quả theo cách tương tự.

### 12.1. Tạo series chứa hai hàng null

Truy vấn PostgreSQL sau trả về một bảng **Time, Value** gần thời điểm hiện tại; không ghi hoặc thay đổi bất kỳ bảng nào:

~~~sql
WITH anchor AS (
  SELECT date_trunc('minute', now()) AS ts
)
SELECT
  anchor.ts + samples.minute_offset * INTERVAL '1 minute' AS "time",
  samples.value::double precision AS "value"
FROM anchor
CROSS JOIN (
  VALUES
    (-6, 100.0),
    (-5, 110.0),
    (-4, NULL),
    (-3, NULL),
    (-2, 115.0),
    (-1, 120.0)
) AS samples(minute_offset, value)
ORDER BY "time";
~~~

Trong Grafana, chọn **Format as Time series** nếu data source yêu cầu và đặt time range **Last 15 minutes** để nhìn thấy tất cả mốc.

**Dự kiến:** Một series có 6 mốc, trong đó hai mốc ở phút -4 và -3 có **value=null**. Với **Connect null values = Never**, có thể thấy khoảng đứt giữa phút -5 và -2. Với **Always**, đường có thể được nối. Với **Threshold** có thể thấy nối hoặc ngắt tùy threshold đặt.

### 12.2. Tạo series thiếu hẳn hai timestamp

Chỉ đổi truy vấn thành:

~~~sql
WITH anchor AS (
  SELECT date_trunc('minute', now()) AS ts
)
SELECT
  anchor.ts + samples.minute_offset * INTERVAL '1 minute' AS "time",
  samples.value::double precision AS "value"
FROM anchor
CROSS JOIN (
  VALUES
    (-6, 100.0),
    (-5, 110.0),
    (-2, 115.0),
    (-1, 120.0)
) AS samples(minute_offset, value)
ORDER BY "time";
~~~

Lần này **không có hàng** ở phút -4 và -3. So sánh kết quả khi đặt **Connect null values = Never**. Nếu đường vẫn nối từ -5 tới -2, mở **Disconnect values** (nếu có), đặt threshold nhỏ hơn 3 phút nhưng lớn hơn 1 phút, rồi xem đường có ngắt không.

Đây là phép thử quan trọng: nó minh họa rằng **null được mã hóa** và **timestamp vắng mặt** không phải một trường hợp duy nhất.

### 12.3. Tránh hiểu nhầm khi thử bằng SQL

- Query tạo dữ liệu giả, không phản ánh một sự cố thực tế.
- Timestamps được tính từ **now()** của database; đồng hồ hoặc múi giờ của SQL server và Grafana phải hợp lệ.
- Nếu Time series không vẽ, kiểm tra **Format as Time series**, tên cột **time**, kiểu cột và time range.
- Nếu data source làm thay đổi null, cần Inspect Data/JSON để kiểm tra giá trị mà panel thực sự nhận.
- Ngưỡng minh họa 2 phút chỉ phù hợp khi series dự kiến có điểm mỗi phút, không phải một mặc định cho mọi nguồn.

## 13. Độ phân giải truy vấn có thể tạo cảm giác mất dữ liệu

Một panel hiển thị **Last 1 hour** với query step **1 phút** có thể có khoảng 60 điểm. Nếu zoom ra **Last 7 days**, Grafana thường tăng step để hạn chế Max data points; các điểm trở nên thưa hơn.

Các khái niệm cần tách biệt:

| Khái niệm | Tác động |
|---|---|
| **Scrape interval** | Nguồn metrics thu thập mẫu bao lâu một lần |
| **Dashboard time range** | Người xem đang xem bao nhiêu thời gian |
| **Query step / Max data points** | Các mốc kết quả Grafana/backend cần trả để vẽ |
| **Cửa sổ rate [5m]** | Mỗi giá trị rate dùng mẫu trong 5 phút trước mốc đánh giá |
| **Connect null values** | Cách hiển thị giữa các null trong kết quả nhận |
| **Disconnect values** | Có ngắt đường qua khoảng timestamp lớn hay không |
| **Refresh interval** | Bao lâu dashboard yêu cầu cập nhật truy vấn |

Nếu dùng **$__rate_interval**, cửa sổ tính rate có thể thay đổi theo query resolution; một đoạn biểu đồ mượt hơn có thể do **window tính toán dài hơn**, không chỉ do Connect null values. Nếu query step tăng lên 5 phút, ngưỡng Disconnect values 2 phút có thể làm tất cả các đoạn đều bị ngắt.

Để biết nguồn có thiếu thực sự hay không, xem **raw series / Inspect Data / Query inspector**, so sánh truy vấn ở cùng time range với độ phân giải khác và kiểm tra metric sức khỏe thu thập.

## 14. Khi transformations tạo hoặc che khoảng trống

Transformations của Grafana có thể đổi hình dạng data frames sau query, nên thay đổi cả cách khoảng trống xuất hiện.

### 14.1. Join by field có thể sinh null

Giả sử hai nguồn trả:

**Frame A — metrics**

| Time | request_rate |
|---|---:|
| 10:00 | 100 |
| 10:01 | 105 |
| 10:02 | 110 |

**Frame B — logs**

| Time | error_logs_rate |
|---|---:|
| 10:00 | 2 |
| 10:02 | 4 |

Một phép join theo Time phù hợp có thể cho một bảng chứa **null ở error_logs_rate tại 10:01**. Đây là **null do cấu trúc kết quả/quan hệ giữa hai nguồn**, không chứng minh Loki đã lỗi tại 10:01; có thể đơn giản vì hai nguồn có các mốc đánh giá khác nhau.

Nếu sau đó chọn **Connect null values = Always**, đường log rate có thể được nối qua 10:01; người xem cần được biết phép ghép nào đã tạo ô trống.

### 14.2. Điền null bằng zero thay đổi ý nghĩa dữ liệu

Một transformation hoặc query kiểu **fill missing values with 0** có thể làm đường chạm 0 và lại tăng trở lại. Đây là **thay đổi giá trị kết quả**, khác với việc nối hình học qua null. Dùng nó chỉ khi định nghĩa dữ liệu cho phép: ví dụ bài toán đã xác thực rằng mỗi bucket không có event phải biểu diễn bằng 0 và pipeline dữ liệu vẫn hoạt động.

Không tự điền 0 vào missing CPU, latency, SLI hay **up**; điều đó dễ tạo cảnh báo sai hoặc che dấu gián đoạn thu thập.

### 14.3. Reduce/aggregation có thể che mất thời gian thiếu

Nếu lấy **Last**, **Mean** hoặc tổng hợp một khung dài, dữ liệu đầu ra có thể trở thành một giá trị duy nhất. Bảng Stat thể hiện giá trị cuối **không cho biết có khoảng trống kéo dài ba phút trước đó**.

Tương tự, **avg_over_time** hoặc **rate** tại backend có thể trả kết quả trên cửa sổ vẫn có vài mẫu dù có một giai đoạn thiếu. Muốn theo dõi completeness, cần chỉ số riêng hoặc xem dữ liệu gốc.

### 14.4. Ưu tiên làm rõ dữ liệu ở nguồn

Khi muốn xác định số scrape bị thiếu hoặc dịch vụ nào biến mất, trước hết thiết kế truy vấn từ backend và nguồn kiểm kê mục tiêu. Tránh tải một lượng lớn dữ liệu rồi dùng các transformations để che/điền khoảng thiếu chỉ nhằm tạo một biểu đồ liền mạch.

## 15. Kịch bản sự cố: dịch vụ checkout có khoảng trống lúc 14:05

Giả sử biểu đồ p95 latency của checkout trong khoảng **13:45–14:30** cho thấy:

| Thời gian | p95 latency | Ghi chú |
|---|---:|---|
| 14:00 | 220 ms | Có dữ liệu |
| 14:04 | 240 ms | Có dữ liệu |
| 14:05–14:08 | Không có giá trị trong panel | Chưa rõ nguyên nhân |
| 14:09 | 1.400 ms | Có dữ liệu |
| 14:12 | 1.300 ms | Có dữ liệu |
| 14:20 | 260 ms | Có dữ liệu |

Có một deployment bắt đầu lúc 14:05.

### 15.1. Trình tự xử lý có thể kiểm chứng

1. **Không kết luận ngay** latency tăng đều từ 240 ms lên 1.400 ms trong 5 phút. Khoảng 14:05–14:08 chưa có bằng chứng đo được.
2. Mở **Inspect → Data** xem series có null hay các mốc timestamp bị bỏ qua.
3. Xem query p95: metric histogram có còn được scrape không, query có dùng **$__rate_interval** hoặc range window nào?
4. Mở biểu đồ **up**, **sample count / scrape health** cho service và data source liên quan; xem có series bị mất.
5. Dùng Explore Loki lọc thời gian 14:00–14:15 và service checkout; kiểm tra log deployment, collector hoặc lỗi app.
6. Nếu có trace ID hoặc exemplar, mở Tempo để xem trace trước/sau sự cố; lưu ý sampling/retention.
7. Thử **Connect null values = Never**, sau đó nếu thiếu hẳn timestamp hãy thử **Disconnect values = Threshold** trong bản thực hành.
8. Chỉ sau khi xác định tình trạng thu thập và lỗi ứng dụng mới kết luận nguyên nhân, phạm vi tác động và thời gian phục hồi.

### 15.2. Biểu diễn nên dùng trong báo cáo sự cố

Một cách trình bày trung thực có thể gồm:

- **Panel 1 — p95 latency**: hiển thị khoảng trống rõ ràng, có chú giải đơn vị ms và mốc deploy.
- **Panel 2 — scrape/metrics availability**: cho biết có đủ dữ liệu ở thời điểm tương ứng hay không.
- **Panel 3 — HTTP errors / request volume**: đối chiếu xem người dùng có gặp lỗi không.
- **Link Explore logs/traces**: mở bằng time range đủ rộng để xem các sự kiện xảy ra trong khoảng trống.

Chú thích ví dụ: “**14:05–14:08 thiếu quan sát latency; chưa xác định trải nghiệm người dùng trong khoảng này chỉ từ biểu đồ p95.**” Cách viết này chính xác hơn một đường nối liên tục với nhận xét “latency tăng dần”.

## 16. Chọn cấu hình theo mục đích panel

| Mục tiêu panel | Cách hiển thị khuyến nghị ban đầu | Tín hiệu bổ sung |
|---|---|---|
| **Incident timeline** cần thấy mọi thời gian chưa quan sát | Connect null values = **Never**; xét Disconnect values theo timestamp | Scrape/ingestion health, annotations |
| **Availability / SLI** | Giữ khác biệt **0 / null / No data** rõ ràng; không nối vô điều kiện | Quy tắc SLI xử lý missing, số target kỳ vọng |
| **Xu hướng CPU/memory dài hạn** | Threshold có thể phù hợp khi thiếu rất ngắn và được phép | Số mẫu/health riêng, không coi đường nối là quan sát |
| **Dashboard tổng quan trên TV** | Chế độ dễ nhìn nhưng không che khoảng mất dữ liệu đáng kể | Status panel riêng về completeness |
| **Phân tích performance sau deploy** | Hiện gap; không nội suy nhân quả qua khoảng thiếu | Time range cố định, log/trace/annotation |
| **Metric thu thập thưa theo thiết kế** | Cân nhắc điểm rời (Show points) hoặc Disconnect values phù hợp | Mô tả cadence kỳ vọng |
| **Log ERROR rate** | Phân biệt không có log với pipeline mất dữ liệu | Metric ingestion, log heartbeat nếu có |
| **Traces lấy mẫu** | Sử dụng Trace view và chỉ số trace sampling riêng | Không dùng đường nối để giả định mọi request có trace |

**Không có cấu hình tốt cho mọi nguồn.** Một metric chỉ thay đổi mỗi giờ nhưng được lấy mẫu đầy đủ theo cadence đó rất khác một metric phải có mẫu mỗi 15 giây mà đột nhiên mất 5 phút. Ý nghĩa thời gian kỳ vọng quyết định điều gì là “khoảng thiếu bất thường”.

## 17. Các lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chọn Never mà đường vẫn nối qua 5 phút | Không có null rõ ràng, chỉ thiếu hàng timestamp | Inspect Time/Value; dùng Disconnect values nếu có |
| Chọn Always làm dashboard trông bình thường trong outage | Đường vẽ nối hai đầu khoảng thiếu | Quay về Never/Threshold, thêm panel completeness |
| Threshold quá nhỏ khiến mọi đoạn đều đứt | Query step lớn hơn ngưỡng | Xem step thực trong Query inspector, tăng ngưỡng hợp lý |
| Threshold quá lớn che outage ngắn | Dung sai lớn hơn khoảng thiếu cần phát hiện | Chọn ngưỡng theo cadence và SLO dữ liệu |
| Không thấy tùy chọn Disconnect values | Khác phiên bản/plugin/visualization | Xác nhận dùng Time series; dùng dữ liệu có null hoặc tín hiệu thiếu riêng |
| Panel hiện No data, đổi Connect cũng không thay đổi | Không có series/điểm để nối | Kiểm tra query, time range, quyền data source, ingestion |
| up mất khỏi panel nhưng không hiện 0 | Target/series biến mất thay vì scrape thất bại | Kiểm tra service discovery, danh sách target kỳ vọng |
| Vẽ rate vẫn liên tục khi raw metric mất scrape | Window rate còn mẫu quá khứ | So sánh raw metric, up, count_over_time, window |
| Grafana hiển thị 0 ở khoảng trống | Transformation/value mapping hoặc query điền 0 | Kiểm tra trước/sau transformation, phân biệt missing/zero |
| Join tạo nhiều null khi so Prometheus và Loki | Timestamps không trùng chính xác | Kiểm tra join key, interval và dữ liệu đầu vào |
| Zoom out làm đường thay đổi bất thường | Query step và rate window đổi | So sánh Query inspector, thử fixed window khi cần |
| Không thấy điểm lỗi ngắn | Scrape không ghi được sự kiện hoặc điểm đánh giá quá thưa | Kiểm tra raw samples, zoom, dùng min/max_over_time thích hợp |
| Các đường trùng tên khiến khó biết series nào thiếu | Labels hoặc display name bị ẩn | Đặt legend theo service/instance/region |
| Khoảng trống trùng với deploy nên bị coi là app outage | Cũng có thể là collector hoặc truy vấn gián đoạn | Đối chiếu metrics health, logs, traces và thông tin deploy |
| Bấm Apply xong tải lại mất cấu hình | Chưa Save dashboard | Lưu dashboard và mở lại để kiểm chứng |

## 18. Bài tập thực hành

### Bài tập A — Phân biệt null và thiếu timestamp

Dựa vào hai bảng dữ liệu A/B ở mục 3:

1. Xác định có bao nhiêu **điểm được đo**, bao nhiêu **hàng null** và bao nhiêu **mốc không có hàng**.
2. Với **Connect null values = Never**, dự đoán kết quả của A và B.
3. Giải thích vì sao cần **Disconnect values** hoặc cách mã hóa missing timestamps để biểu diễn B trung thực.
4. Nếu toàn series không có dữ liệu, Connect null values sẽ tạo đường mới không? Giải thích.

### Bài tập B — Chọn ngưỡng phù hợp

Hệ thống scrape mỗi **20 giây**, nhưng Grafana trả kết quả query với step **1 phút**. Mục tiêu: không nối đường qua khoảng không có điểm kết quả **trên 3 phút**.

1. Nên dựa vào **20 giây** hay **1 phút** khi chọn ngưỡng ngắt cho khoảng cách giữa các điểm kết quả?
2. Nếu đặt threshold **30 giây**, điều gì có thể xảy ra với đường bình thường?
3. Khi mở panel từ 1 giờ thành 7 ngày và step trở thành **10 phút**, threshold 3 phút có còn thích hợp không?
4. Có thể chỉ dựa vào việc đường ngắt để kết luận target down không?

### Bài tập C — Kiểm tra dữ liệu Prometheus

Trong Grafana Explore, dùng một Prometheus data source có job phù hợp:

~~~promql
up{job="checkout"}
~~~

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

Sau đó:

1. Quan sát một khoảng nghi thiếu mẫu và time range.
2. So sánh giá trị **up=0**, series không trả dữ liệu và số mẫu trong cửa sổ.
3. Kiểm tra Query inspector, cadence và tình trạng target.
4. Đề xuất panel hoặc tín hiệu độc lập để phát hiện target mất khỏi danh sách kỳ vọng.

### Bài tập D — Thí nghiệm tùy chọn với PostgreSQL

Nếu phòng lab có PostgreSQL data source, chạy các truy vấn ở mục 12:

1. Với bảng có null, thử **Never → Always → Threshold**.
2. Với bảng bỏ hẳn hai mốc, thử **Never → Disconnect values: Threshold** nếu tùy chọn có sẵn.
3. Dùng **Inspect → Data** ghi lại Time/Value mà panel nhận.
4. Giải thích sự khác nhau giữa **đường được vẽ** và **giá trị thực sự có trong data frame**.
5. Save dashboard nháp, mở lại, kiểm tra lựa chọn vẫn được lưu.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Series chỉ có hai mẫu: 10:00 = 100 và 10:10 = 110; không có hàng null. Chọn **Connect null values = Never** có chắc làm đường bị đứt không?

**Câu 2.** Giá trị **up=0** có phải dữ liệu thiếu không? Nếu hoàn toàn không có series **up** thì có thể thay bằng 0 cho tiện vẽ không?

**Câu 3.** Tại sao **Connect null values = Always** không thể chứng minh dịch vụ có hoạt động bình thường ở giữa hai mẫu?

**Câu 4.** Panel query step 5 phút, nhưng **Disconnect values threshold = 2 phút**. Kết quả nào có thể xảy ra?

**Câu 5.** Khi query **rate(counter[5m])** vẫn trả số dù raw counter bị thiếu một đoạn ngắn, điều đó chứng minh không có mất dữ liệu không?

**Câu 6.** Sau transformation join hai backend, một field có null tại 10:01. Có thể chắc chắn dữ liệu của backend đó đã lỗi tại 10:01 không?

**Câu 7.** Một query Loki không trả dòng ERROR nào. Có thể tự động xem đó là bằng chứng không có lỗi ứng dụng hoặc hệ thống log vẫn hoạt động không?

### Gợi ý lời giải

1. **Không chắc.** Không có hàng null để Never ngắt; cần xem khoảng cách timestamp, Disconnect values hoặc một cách biểu diễn missing khác.
2. **up=0** là giá trị metric cho lần scrape thất bại. **Không có series** có nhiều nguyên nhân; không thay bằng 0 nếu chưa có định nghĩa và bằng chứng phù hợp.
3. Nó chỉ nối hình học hai điểm đã đo, không tạo ra mẫu giữa khoảng trống.
4. Có thể **mọi đoạn bị ngắt** vì hai điểm hợp lệ thông thường đã cách nhau hơn 2 phút.
5. **Không.** Cửa sổ rate có thể vẫn chứa các mẫu trước đó; phải kiểm tra raw metric, up và sample count.
6. **Không chắc.** Null có thể do timestamp không trùng hoặc lựa chọn join; cần kiểm tra kết quả trước transformation.
7. **Không.** Có thể không phát lỗi, bộ lọc không khớp, stream vắng mặt hoặc pipeline ingestion gặp vấn đề.

## 20. Checklist trước khi lưu dashboard

- [ ] Tôi biết nguồn đo dự kiến có dữ liệu **mỗi bao lâu** và panel đang truy vấn với **step** nào.
- [ ] Tôi phân biệt được **0**, **null**, **thiếu timestamp**, **No data** và **series biến mất**.
- [ ] Tôi đã kiểm tra **Inspect → Data** và query gốc trước khi đổi cách nối đường.
- [ ] Tôi dùng **Connect null values** có chủ đích, không chỉ để đường trông đẹp hơn.
- [ ] Tôi hiểu **Never** có thể không phát hiện khoảng thời gian dài nếu không có null rõ ràng.
- [ ] Tôi xem xét **Disconnect values** khi các timestamp thực tế cách nhau bất thường.
- [ ] Tôi kiểm tra ngưỡng Threshold ở nhiều time ranges/độ phân giải.
- [ ] Tôi không biến dữ liệu thiếu thành 0 khi chưa xác thực ngữ nghĩa.
- [ ] Tôi không suy giá trị trung gian, trạng thái healthy hay availability từ đoạn nối.
- [ ] Tôi kiểm tra raw metrics, scrape/ingest health và query range window.
- [ ] Tôi đặt đơn vị, legend, points và annotation để người xem nhận ra giai đoạn thiếu quan sát.
- [ ] Tôi có đường dẫn sang Explore/Loki/Tempo khi cần điều tra sự cố liên tín hiệu.
- [ ] Tôi đã **Apply**, **Save dashboard**, mở lại và xác nhận cách nối/ngắt được lưu.
- [ ] Dashboard có cách độc lập để phát hiện dữ liệu thiếu nếu mức độ đầy đủ dữ liệu là yêu cầu quan trọng.

## 21. Ghi nhớ

**Connect null values** quyết định **cách vẽ qua các giá trị null** trong Time series. Chọn **Never** để thể hiện khoảng đứt khi có null; **Always** để nối qua null; **Threshold** để chỉ nối những khoảng ngắn hơn ngưỡng được chấp nhận. Khi kết quả **không có hàng tại mốc thiếu**, cần kiểm tra **Disconnect values** hoặc biểu diễn rõ missing timestamps — vì chỉ chọn Never có thể chưa đủ.

Một đường nối liền mạch **không chứng minh tồn tại dữ liệu ở giữa**. Muốn dashboard đáng tin cậy, phải kết hợp lựa chọn đồ họa với **schema dữ liệu, query step, scrape interval, phép tính cửa sổ, dữ liệu thô và chỉ số sức khỏe thu thập**. Đối với xử lý sự cố, hiển thị khoảng không quan sát được một cách trung thực giúp phát hiện vấn đề sớm và tránh kết luận sai từ metrics, logs hoặc traces.
