# Hiển thị annotation trên biểu đồ mà không che dữ liệu

## 1. Bài toán: ghi sự kiện lên Time series nhưng vẫn đọc được chỉ số

Dashboard `checkout` đang hiển thị **requests/s**, tỷ lệ HTTP 5xx và p95 latency trong 24 giờ. Nhóm vận hành muốn ghi các mốc:

- 09:40 — triển khai phiên bản `checkout 2.8.1`;
- 10:05 — cảnh báo HTTP 5xx chuyển sang Firing;
- 10:12–10:24 — canary rollback;
- 10:27 — cảnh báo chuyển về Normal;
- 11:00–11:30 — khoảng bảo trì đã lên lịch.

Đặt các **annotations** này vào Time series giúp thấy sự kiện vận hành và metrics xuất hiện gần nhau. Nhưng nếu panel có hàng trăm annotations, những đường thẳng và dải tô màu có thể phủ lên đường p95, che điểm spike, làm tooltip khó sử dụng và gây cảm giác mọi thay đổi metrics đều là hậu quả của deploy.

Nhiệm vụ đúng không phải “bật tất cả annotations cho nổi bật”, mà là **giữ hai tầng thông tin phân biệt được**:

1. **Dữ liệu đo:** requests/s, error rate, latency, với unit, trục, timestamps và số liệu đọc được.
2. **Ngữ cảnh sự kiện:** deploy, incident, alert state change, maintenance, thay đổi cấu hình, chỉ xuất hiện ở mức cần thiết.

Bài thuộc chương **Chú thích và cảnh báo** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module hướng tới thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **point annotation**, **region annotation**, annotation query và lịch sử trạng thái cảnh báo.
2. Dùng các lựa chọn hiển thị chính thức để giảm mật độ: **Annotation clustering**, **Multi-row annotations**, **Hide lines and areas**.
3. Giới hạn annotation query bằng **Show in**, tags, biến dashboard, time range và toggle.
4. Chọn màu, nội dung, sự kiện ưu tiên sao cho không che series, legend và tooltip.
5. Phân biệt **ẩn lớp vẽ chú thích** với **xóa dữ liệu chú thích** hoặc **tắt alert rule/notification**.
6. Tạo annotation thủ công, query annotation và time region khi phù hợp.
7. Bố trí bảng **Annotations list** riêng khi sự kiện quá dày, để biểu đồ chính vẫn sáng rõ.
8. Kiểm thử hai trạng thái ít/nhiều sự kiện, nhiều kích thước màn hình, quyền người xem và thời gian lịch sử.
9. Dùng annotations làm điểm khởi đầu đối chiếu Prometheus → Loki → Tempo, **không suy quan hệ nhân quả chỉ từ việc trùng thời điểm**.
10. Lưu, kiểm tra và bảo trì cấu hình qua dashboard JSON/provisioning.

> **Nguyên tắc:** Annotation phải làm người đọc **nhận ra thời điểm đáng chú ý mà không cản trở đọc số liệu**. Nếu không còn nhìn rõ đường metric, spike, threshold hay time scale, cần giảm lớp chú thích thay vì thu nhỏ toàn bộ dữ liệu.

## 2. Annotation là gì và không phải là gì?

Theo Grafana, annotation đánh dấu **điểm hoặc khoảng thời gian** bằng thông tin sự kiện và tags; trên các graph hỗ trợ, chúng thường hiển thị bằng biểu tượng, đường dọc và vùng tô. Khi hover, người dùng có thể đọc mô tả/tags và liên kết tham chiếu.

| Thành phần | Có ý nghĩa gì? | Không nên hiểu là |
| --- | --- | --- |
| **Point annotation** | Một sự kiện tại mốc thời gian, như deploy bắt đầu | Một giá trị metric mới |
| **Region annotation** | Một sự kiện/khoảng có bắt đầu–kết thúc, như maintenance window | Dải độ tin cậy của metric hoặc threshold |
| **Annotation query** | Nguồn cung cấp các sự kiện để hiển thị | Query metric dùng tạo đường số |
| **Grafana built-in annotations** | Các ghi chú lưu trong Grafana, có thể bao gồm lịch sử alert state | Một hệ thống alert evaluation độc lập |
| **Alert state annotation** | Dấu vết chuyển trạng thái alert | Bằng chứng root cause hoặc chứng nhận notification đã đến |
| **Threshold line/region** | Giá trị ngưỡng theo trục Y | Annotation tại một thời điểm theo trục X |
| **Data link** | Đường điều hướng khi người xem click | Sự kiện trong lịch sử |

Ví dụ trên panel 5xx:

- **Đường ngưỡng** 2% nằm ngang theo Y để trả lời “cao đến mức nào”.
- **Annotation triển khai** tại 09:40 nằm dọc theo X để trả lời “chuyện gì xảy ra khi nào”.
- **Alert history** lúc 10:05 đánh dấu trạng thái rule chuyển đổi; nó không thay thế giá trị 5xx được ghi trên series.

Những lớp này có thể xuất hiện cùng lúc nhưng phải đủ phân biệt thị giác.

## 3. Ba cách tạo/lấy annotations

Grafana cung cấp ba đường chính:

1. **Tạo thủ công trên panel** nhờ built-in annotation query.
2. **Tạo qua HTTP API** với đối tượng point/region và tags phù hợp.
3. **Thêm annotation query** lấy sự kiện từ một data source: built-in Grafana hoặc nguồn được plugin hỗ trợ.

### 3.1. Annotations thủ công

Khi đã có dashboard lưu và **built-in annotation query đang bật**, người có quyền thích hợp có thể thêm annotation trực tiếp từ một panel.

Theo luồng tài liệu Grafana hiện hành:

1. Lưu dashboard trước; nếu vừa lưu, refresh trang.
2. Click một điểm dữ liệu và chọn **Add annotation** trong tooltip, hoặc giữ **Ctrl/Cmd** rồi click vào panel.
3. Nhập description và tags.
4. Save rồi hover marker để kiểm tra.

Với **region annotation**, dùng **Ctrl/Cmd + drag** trên graph để chọn khoảng thời gian theo UI được hỗ trợ, điền text và tags rồi Save.

Chỉ thử thao tác trên dashboard lab hoặc nơi có quyền; không ghi một sự kiện production giả vào dashboard thật.

### 3.2. Annotation query

Annotation query tải các sự kiện theo nguồn, phạm vi và thời gian được cấu hình ở cấp dashboard. Nó không nhất thiết tạo sự kiện mới. Một query lấy deployments từ nguồn sự kiện giúp tránh phải nhập thủ công từng lần deploy.

Tại các Grafana releases mới, luồng cấu hình thường là **Edit → Add new element → Annotation query**. Giao diện cũ có thể đặt trong **Dashboard settings → Annotations**. Tên/vị trí khác theo phiên bản nhưng nguyên lý là:

- Đặt tên query và màu markers.
- Chọn data source cùng query.
- Chọn có bật query hay không.
- Chọn control hiển thị ở đâu và annotation hiện trên panels nào.
- Save rồi thử trong time range có dữ liệu.

### 3.3. Annotation bằng API

HTTP API hữu ích khi pipeline deploy hoặc hệ thống quản lý sự cố muốn tạo sự kiện tự động. Với API, phải xác thực, kiểm tra quyền, bảo vệ token và tránh tạo sự kiện trùng.

Hai họ API khác nhau có thể tồn tại:

- **Legacy Annotations HTTP API** có `POST /api/annotations`, `time`/`timeEnd` theo Unix milliseconds, `text`, `tags` và thông tin dashboard/panel.
- **Annotation resource API** mới ở Grafana 12.4+ dùng `annotation.grafana.app/v0alpha1`, vẫn ở giai đoạn **alpha** và có khác biệt về định danh, cập nhật, alert annotations.

Không lấy JSON của họ API này rồi gửi nguyên tới endpoint họ kia; phải đối chiếu phiên bản và tài liệu tương ứng. Bài tập trung **hiển thị**, không yêu cầu người học gọi API production.

## 4. Point hay region: chọn theo bản chất sự kiện

Giả sử có ba sự kiện:

| Sự kiện | Thời điểm | Biểu diễn ưu tiên | Vì sao |
| --- | --- | --- | --- |
| Deploy bắt đầu | 09:40 | **Point annotation** | Một mốc xác định |
| Canary rollback | 10:12–10:24 | **Region annotation** | Có độ dài cần đối chiếu |
| Bảo trì dự kiến | 11:00–11:30 | **Region annotation** nếu khoảng quan trọng | Người xem cần phân biệt dữ liệu trong thời gian bảo trì |

Không nên biến tất cả point events thành các dải rộng để “dễ nhìn”; một vùng tô rộng có thể khiến người đọc tưởng cả khoảng thời gian đó là lỗi hoặc giảm khả năng nhìn được spike.

Ngược lại, nếu bảo trì kéo dài 30 phút, chỉ đặt một vạch tại 11:00 làm mất thông tin khi nào kết thúc.

### 4.1. Time region lặp

Grafana có **Time regions** trong annotation query để đánh dấu các khoảng lặp theo ngày/giờ, múi giờ và tùy chọn nâng cao dùng Cron ở bản hỗ trợ.

Ví dụ: mỗi thứ Hai–thứ Sáu từ 02:00–02:30 **theo timezone quy định** là khoảng maintenance. Hãy ghi rõ timezone, nhất là hệ thống triển khai ở nhiều regions.

**Không dùng time region recurring** để ghi nhận một deploy đã xảy ra thật tại một ngày cụ thể; lịch định kỳ chỉ mô tả khung giờ, không xác nhận công việc đã thực hiện.

### 4.2. Ý nghĩa vùng tô phải được giải thích

Một dải region `maintenance` không có nghĩa mọi samples trong vùng đều không hợp lệ. Một dải `incident` không chứng minh tất cả request trong đó đều lỗi.

Mô tả annotation nên nói rõ **loại sự kiện và phạm vi quan sát**, không dùng tên quá mạnh như “Root cause confirmed” khi chưa xác minh bằng metrics/logs/traces.

## 5. Thứ tự ưu tiên thị giác: metric trước, chú thích sau

Một Time series thường đã có:

- Trục X thời gian và Y giá trị, đơn vị và nhãn.
- Đường hoặc điểm của metrics.
- Legend các services.
- Thresholds hoặc zones liên quan SLO.
- Tooltip khi hover.
- Có thể có multiple y-axes hoặc fill.

Khi thêm annotations, ưu tiên vẫn là khả năng trả lời **mức độ và diễn biến của metric**. Chú thích cung cấp **bối cảnh**, không chiếm vai trò của dữ liệu.

### 5.1. Dấu hiệu annotation đang che dữ liệu

- Không nhìn rõ điểm spike vì nhiều đường annotation dày đặc.
- Vùng tô che sự khác biệt giữa 1% và 5% error rate.
- Tooltip annotation che tooltip metric hoặc trục bên cạnh.
- Dòng text quá dài phải mở/đóng nhiều lần để tìm điểm đo.
- Legend hoặc labels bị ép nhỏ do thêm quá nhiều lớp hiển thị.
- Trên laptop còn thấy marker, nhưng không thấy đường p95 ở phía dưới.
- Người xem tưởng vùng annotation có cùng ý nghĩa với threshold.

### 5.2. Hai lựa chọn đúng và sai

**Sai:** Phóng to panel, tăng độ đậm tất cả markers, show full annotation text mọi lúc và thêm màu đỏ kín nền khi hàng chục deployments xảy ra.

**Tốt hơn:** Giữ màu metric ổn định, dùng marker/tooltip để khám phá sự kiện, cluster những điểm kề nhau, giới hạn sources theo panel, giảm đường và vùng tô khi cần, kèm bảng Annotations list để đọc chi tiết.

### 5.3. Không tự CSS-hack lớp vẽ

Tránh sửa CSS/DOM của Grafana hoặc phụ thuộc plugin không được hỗ trợ chỉ để giấu marker. Những cách này dễ hỏng khi upgrade và có thể giấu mất sự kiện quan trọng. Ưu tiên **tùy chọn Annotation options** chính thức và query filtering.

## 6. Annotation clustering: nhóm những point annotations sát nhau

Trong **Time series → Annotation options**, tài liệu Grafana mô tả **Annotation clustering** là cơ chế gộp các point annotations liền kề thành một vùng annotation chung.

### 6.1. Vì sao clustering có ích?

Giả sử pipeline triển khai tạo bảy events trong hai phút:

```text
09:40:00 deploy started
09:40:08 image pulled
09:40:23 first replica healthy
09:40:41 canary traffic 10%
09:41:03 canary traffic 50%
09:41:27 rollout completed
09:41:39 deployment verified
```

Ở time range 24 giờ, bảy vạch sát nhau có thể chiếm một cụm đậm và che đường metric. Clustering giúp thể hiện **cụm sự kiện** thay vì nhiều đường dọc riêng biệt trên cùng vài pixels.

**Cần thử trên phiên bản thực tế:** ngưỡng/khoảng thế nào được xem là kề nhau và chi tiết nào hiển thị khi tương tác phụ thuộc implementation. Không tự khẳng định một con số như “gộp mọi sự kiện cách nhau dưới 60 giây” nếu UI không công bố quy tắc đó.

### 6.2. Clustering không phải deduplication

- Nó thay **cách vẽ** nhiều point annotations.
- Nó không chứng minh dữ liệu nguồn chỉ có một event.
- Nó không xóa bản ghi, sửa lịch sử hay gộp nghiệp vụ các deploy IDs.
- Nó không thay tác vụ chống ghi trùng trong pipeline annotation API.

Nếu cần biết chính xác bảy events, dùng tooltip/Annotations list/nguồn sự kiện để xem chi tiết thay vì mặc định cụm là một deploy.

### 6.3. Chọn clustering khi nào?

| Mật độ | Trạng thái ưu tiên | Lý do |
| --- | --- | --- |
| 1–3 mốc sự kiện trên vài giờ | Có thể không cần | Các điểm dễ đọc |
| 10–30 mốc sát nhau | **Thử clustering** | Giảm vạch chồng lấp |
| Hàng trăm events từ mọi pod | Giới hạn query **trước khi** clustering | Cụm có thể vẫn quá nhiễu |
| Cần điều tra từng event ID | Kèm **Annotations list** hoặc link chi tiết | Không mất khả năng truy vấn |
| Sự kiện khác loại chồng nhau | Tách query/tag/color, chọn panels | Tránh gộp làm nhầm semantics |

Không coi clustering là giải pháp cho một annotation query truy vấn quá rộng và gửi hàng nghìn events qua mạng.

## 7. Hide lines and areas: giảm che khuất mà vẫn giữ ngữ cảnh

**Hide lines and areas** trong Annotation options của Time series điều khiển việc hiển thị **đường chỉ thị annotation** và **vùng tô của region annotations**.

### 7.1. Khi nên thử bật

- Các đường dọc che chuỗi dữ liệu mảnh hoặc spike ngắn.
- Region maintenance kéo dài làm nền đồ thị quá nặng.
- Panel có cả thresholds, area fill và annotations, tạo quá nhiều lớp màu.
- Người trực cần nhận biết annotations qua markers và chỉ mở chi tiết khi tương tác.

Khi tắt đường/vùng tô theo tùy chọn, hãy **kiểm tra markers có còn nhận diện được** trên chính bản Grafana đó không. Không mặc định UI luôn giữ cùng icon/tooltip trong mọi visualization và release.

### 7.2. Khi không nên ẩn quá nhiều

Nếu mục đích của annotation region là cho người xem thấy **toàn khoảng rollback 10:12–10:24**, việc giấu area có thể làm khoảng khó nhận ra. Khi đó cân nhắc:

- Hiển thị region trong một panel điều tra riêng.
- Giới hạn annotation vào đúng panel liên quan.
- Thu gọn những loại point events khác.
- Dùng Annotations list hoặc State timeline đặt cạnh biểu đồ.

**Không có cấu hình duy nhất tốt cho mọi panel.** Time series tổng quan và panel điều tra chi tiết nên có chính sách hiển thị khác nhau.

### 7.3. Khác với ẩn toàn bộ annotation query

| Thao tác | Tác động dự kiến | Có xóa event? | Có tắt alert rule? |
| --- | --- | --- | --- |
| Hide lines and areas | Giảm đường/vùng tô trên Time series | Không | Không |
| Annotation clustering | Nhóm những điểm kề nhau khi vẽ | Không | Không |
| Đưa toggle vào Controls menu | Giảm chật vùng controls | Không | Không |
| Tắt hiển thị annotation query | Không vẽ events từ query khi tắt | Không | Không |
| Đổi Show in → Selected panels | Chỉ vẽ ở panels đã chọn | Không | Không |
| Xóa một annotation | Xóa/loại event nếu được phép | **Có** | Không tự tắt rule |
| Silence/mute alert notification | Ảnh hưởng thông báo theo policy | Không tự xóa history | **Không giống tắt rule** |

## 8. Multi-row annotations: phân tách những lớp annotation khác nguồn

**Multi-row annotations** trên Time series tách **mỗi annotation data frame** thành một hàng hiển thị riêng. Nó hữu ích khi nhiều nguồn sự kiện đang dồn vào cùng một dải marker.

### 8.1. Ví dụ chia lớp deploy và alert

Có hai annotation queries:

- `deployments`: events từ hệ thống CI/CD.
- `alert-transitions`: events từ lịch sử trạng thái cảnh báo.

Nếu cả hai được vẽ cùng một hàng, markers có thể chồng nhau vào lúc 10:05. Multi-row giúp phân tách theo **annotation frames** trong những panel có nhiều nguồn hỗ trợ.

**Điểm cần nhớ:** “Một hàng” ở đây không nhất thiết là một dòng cho **mỗi tag hoặc mỗi event**. Tài liệu nói mỗi **annotation data frame** thành một hàng, nên phải kiểm tra nguồn đã trả frames như thế nào.

### 8.2. Đánh đổi về chiều cao

- **Ưu điểm:** tách nhóm sự kiện và giảm marker overlap giữa các frames.
- **Nhược điểm:** thêm nhiều hàng chú thích có thể chiếm chiều cao của khu vực vẽ, làm dữ liệu metric thấp/hẹp hơn, đặc biệt trên laptop.
- **Kết luận:** thử khi panel đủ cao và có ít frame annotations quan trọng.

Nếu có 20 nguồn events, mở multi-row không nhất thiết đẹp hơn; nên **lọc sources** trước.

## 9. Chọn màu có nghĩa, không dùng đỏ tràn lan

Grafana cho phép chọn màu markers ở **annotation query**. Màu cần giúp người dùng phân biệt các loại sự kiện, nhưng **không nên giả định bảng màu tự định nghĩa cấp độ nghiêm trọng** nếu không có legend/quy ước.

Một quy ước nội bộ minh họa:

| Loại | Màu gợi ý | Ngữ nghĩa phải ghi |
| --- | --- | --- |
| Deploy | Xanh lam | Mốc thay đổi phiên bản |
| Bảo trì | Tím nhạt | Khoảng theo lịch |
| Alert state | Cam/đỏ có kiểm soát | Trạng thái alert tại thời điểm |
| Sự cố đã xác minh | Màu nhất quán khác deploy | Bắt đầu/kết thúc sự cố đã được ghi nhận |
| Thông tin ít ưu tiên | Xám trung tính | Bối cảnh phụ trợ |

Đây là **quy ước thiết kế**, không phải màu cố định Grafana bắt buộc.

### 9.1. Tránh trùng màu ngữ nghĩa

Nếu series error rate đã đỏ theo threshold, annotation deploy cũng đỏ đậm có thể làm người xem hiểu deploy đã được xác nhận là lỗi. Có thể dùng màu deploy trung tính/khác biệt và chỉ tô đậm alert/incident có ý nghĩa.

### 9.2. Không dựa vào màu một mình

Người dùng có thể bị giới hạn phân biệt màu, hoặc xem qua máy chiếu/ảnh chụp đơn sắc. Hãy bổ sung **tên query, mô tả, tags** và legend/chú giải văn bản trong panel description hoặc runbook.

### 9.3. Kiểm tra tương phản hai theme

Một màu nhạt trên dark mode có thể dễ nhìn nhưng biến mất ở light mode; một dải tô quá đậm có thể che đường metrics. Hãy xem dashboard ở light/dark theme nếu nhóm hỗ trợ và trên kích thước màn hình thật.

## 10. Show in: không phải sự kiện nào cũng cần trên mọi panel

Ở dashboard annotation query có lựa chọn **Show in**:

- **All panels:** vẽ trên mọi panel có hỗ trợ annotations.
- **Selected panels:** chỉ vẽ ở những panel bạn chọn.
- **All panels except:** vẽ trên mọi panel hỗ trợ trừ những panel loại trừ.

Chức năng này giảm nhiễu ngay tại **vùng cần hiển thị**, thay vì buộc mọi panel phải nhận cùng một tập markers.

### 10.1. Mẫu dashboard ba panels

| Panel | Câu hỏi | Annotation cần thiết |
| --- | --- | --- |
| **RPS** | Traffic đổi sau deploy? | Deploy, maintenance |
| **HTTP 5xx (%)** | Lỗi tăng từ lúc nào? | Deploy, alert state, incident |
| **p95 latency** | Độ trễ tăng ở giai đoạn nào? | Deploy, rollback, incident |

Nếu cần mối quan hệ deployment ↔ error rate, giữ deploy trên cả hai panels chính. Nhưng **alert state** không nhất thiết phải hiện trên RPS nếu nó làm panel quá rối và không giúp câu hỏi.

### 10.2. Không áp dụng Show in cho visualization không hỗ trợ

Tài liệu Annotate visualizations hiện hành liệt kê các visualization hỗ trợ gồm **Time series, State timeline, Candlestick**. Những loại panel như Stat, Gauge hoặc Table không mặc định vẽ annotation markers theo đúng cách graph.

Chọn Selected panels không làm các panel không có khả năng nhận annotation bỗng có marker. Trước khi thiết kế, cần kiểm tra hỗ trợ của Grafana version/plugin cụ thể.

### 10.3. Show in khác việc lọc dữ liệu query

Show in giới hạn **panel đích** để vẽ. Nó không nhất thiết làm annotation query được truy vấn ít hơn theo đúng số panel; chi phí query/frames cần được đo.

Muốn giảm số sự kiện được trả, hãy **lọc tags, scope hoặc query nguồn** khi được hỗ trợ; đừng chỉ ẩn marker khỏi một panel rồi kết luận đã giảm tải backend.

## 11. Dashboard annotation controls: cho người dùng quyền giảm nhiễu

Ở một dashboard có nhiều annotations, người trực nên có cách **bật/tắt lớp chú thích** mà không sửa queries metrics.

Trong giao diện hiện hành, annotation query có:

- `Enabled`: bật/tắt query.
- `Show annotation controls in: Above dashboard` — toggle hiện trên dashboard.
- `Controls menu` — toggle nằm trong menu controls.
- `Hidden` — **ẩn toggle** khỏi giao diện dashboard.

### 11.1. Hidden control khác Disabled query

Đây là hai ý nghĩa **khác nhau**:

- **Hidden** chỉ quyết định toggle có hiện không; không được tự diễn giải thành “query không tải” hoặc “annotation không hiển thị”.
- **Enabled/Disabled** điều khiển query được kích hoạt/hiển thị theo hệ thống.

Nếu muốn người trực chủ động giảm nhiễu lúc sự cố, đặt toggle **Above dashboard** hoặc trong **Controls menu** sẽ rõ ràng hơn Hidden.

### 11.2. Quy tắc dùng toggle theo nhiệm vụ

- **Tổng quan trực ca:** bật deploy + incident, cho phép tắt annotation ít ưu tiên.
- **Điều tra sâu:** bật thêm alert transitions, canary events khi cần.
- **Báo cáo hậu kiểm:** dùng time range tuyệt đối, hiển thị bộ annotations được chọn và kèm nguồn chi tiết.
- **Dashboard chia sẻ ra ngoài:** kiểm tra annotations/tag query trước khi bật hiển thị, tránh lộ thông tin sự kiện nội bộ.

### 11.3. Không nhầm toggle hiển thị với alert control

Tắt toggle annotations **không tắt alert evaluation, không mute notification, không silence rule và không xóa lịch sử cảnh báo**. Nếu cần quản lý cảnh báo, dùng Grafana Alerting đúng chức năng/phân quyền.

## 12. Tags: lọc sự kiện trước khi vẽ

Một annotation thường có `text` và `tags`; tags là chìa khóa tổ chức các nguồn sự kiện.

Ví dụ quy ước:

```text
type:deploy
service:checkout
environment:prod
team:commerce
release:2.8.1
```

Đây là **ví dụ định dạng tag do nhóm đặt**, không phải các nhãn tự động của Grafana. Nếu người tạo chỉ ghi tag `deploy` mà dashboard query chờ `type:deploy`, sự kiện sẽ không khớp.

### 12.1. Mặc định AND hay OR?

Đối với **built-in Grafana annotation query** lọc theo tags:

- Khi nhiều tags được cấu hình, Grafana mặc định chỉ hiện annotations có **tất cả tags**.
- Tùy chọn **Match any** mở rộng để hiển thị annotations có **ít nhất một** tag.

Ví dụ:

| Tags trong query | Match any | Ý nghĩa |
| --- | --- | --- |
| `deploy` | Off | Chỉ events có `deploy` |
| `deploy, service:checkout` | Off | Events có **cả hai** tags |
| `deploy, incident` | On | Events có **deploy hoặc incident** |

Một query `deploy + incident` dùng AND có thể trả **0 sự kiện** nếu không annotation nào mang cả hai tags; không được coi đó là “hôm ấy không deploy”.

### 12.2. Biến dashboard trong tag query

Grafana hỗ trợ template variables khi lọc tags ở built-in query. Ví dụ dashboard variable `service=checkout` có thể giúp chọn annotation gắn tag service phù hợp, **nếu quy ước tags và cách nội suy được thiết lập đúng**.

Cần kiểm tra tình huống:

- `service=checkout`.
- `service=payment`.
- `service=All`.
- Multi-value checkout+payment.
- Không có tag tương ứng.

Đừng giả định `All` luôn chuyển thành regex query tương thích với mọi nguồn. Thử thực tế và ghi phạm vi.

### 12.3. Không lạm dụng tags có cardinality cao

Tránh tạo tag `request_id=<unique>` hoặc `trace_id=<unique>` trên **mỗi request** cho một dashboard overview, khiến số annotation tăng khủng khiếp. Những ID đó phù hợp với **Loki logs/Tempo traces**, được mở qua drilldown khi cần.

Tag annotation nên mô tả **sự kiện vận hành có giá trị giải thích**, không phải thay thế hệ thống logging.

## 13. Lọc theo thời gian và phạm vi dịch vụ

Annotation query nên tôn trọng khoảng thời gian dashboard, mức service/environment và chính sách bảo mật.

### 13.1. Cùng time range để so sánh

Một Time series vẽ 09:30–10:40 nhưng annotation query lấy toàn bộ một tháng có thể tạo markers ngoài phạm vi hoặc gây tải không cần thiết. Hãy xác minh annotation query thực trả về sự kiện cho **khoảng quan sát** và đúng điều kiện nguồn.

Khi kiểm tra một sự cố cũ, dùng khoảng thời gian **tuyệt đối** để không bị chuyển sang “Last 15m” ở lần mở sau.

### 13.2. Không áp mọi deploy lên tất cả services

Nếu panel đang xem payment nhưng annotation query trả mọi deploy của toàn cluster, người xem có thể nhầm một sự kiện checkout liên quan payment.

Hãy lọc:

- `service` hoặc tag đại diện.
- `environment`, `cluster` hay `namespace` nếu có.
- `type` của event.
- Khoảng thời gian.

**Quan trọng:** annotation tags và metric labels là hai hệ thống metadata khác nhau. Việc đều có chuỗi `service=checkout` không chứng minh semantics nguồn đã đồng nhất; cần đối chiếu quy ước và mapping.

### 13.3. Ưu tiên nguồn có sự kiện đã chuẩn hóa

Một hệ thống CI/CD có event deploy bắt đầu và hoàn tất thường đáng tin hơn suy ra deploy từ một log `"image pulled"` trên từng pod. Khi nguồn chỉ có logs, cân nhắc tổng hợp thành **một event per deploy ID** ở backend trước khi dùng làm annotation, thay vì dùng tất cả log lines.

## 14. Khi annotations quá nhiều: giảm mật độ theo một thứ tự ưu tiên

Không nên bắt đầu bằng việc giấu tất cả markers. Một chiến lược giảm nhiễu theo thứ tự:

1. **Xác định câu hỏi:** cần so RPS với deploy, hay p95 với alert?
2. **Loại sự kiện ít giá trị:** bỏ events không liên quan (ví dụ mọi pod restart nhỏ).
3. **Thu hẹp scope:** đúng service, environment, cluster, thời gian.
4. **Chọn panel:** dùng Show in → Selected panels hoặc All panels except.
5. **Nhóm các điểm gần nhau:** bật Annotation clustering trên Time series.
6. **Tách nguồn:** cân nhắc Multi-row annotations khi có ít frames cần phân biệt.
7. **Giảm nét vẽ:** thử Hide lines and areas khi đường/vùng che metrics.
8. **Bổ sung lối đọc chi tiết:** panel Annotations list hoặc link/runbook.
9. **Thử kích thước màn hình:** desktop, laptop, ảnh chụp phục vụ hậu kiểm.
10. **Đối chiếu dữ liệu:** không hy sinh khả năng thấy spike, axis và thresholds.

### 14.1. Quy tắc cảnh báo nội bộ, không phải giới hạn Grafana

Nhóm có thể tự đặt tiêu chí kiểm tra thiết kế, ví dụ:

- Nếu một đoạn rộng 15 phút có hơn 10 markers, **xem xét** clustering hoặc lọc query.
- Nếu marker/region che đỉnh p95 trong ảnh chụp, cần sửa trước khi phát hành.
- Nếu không đọc được giá trị từ tooltip trong hai thao tác, cần đơn giản hóa.

Những con số là **quy ước UX minh họa**, không phải giới hạn kỹ thuật Grafana công bố.

### 14.2. Mật độ phụ thuộc zoom

Cùng 20 annotations:

- Trên time range **24 giờ**, có thể dồn vào một cụm vài pixels.
- Trên time range **30 phút**, chúng có thể tách ra rõ hơn.
- Trên màn hình điện thoại, ngay cả 5 markers có thể đè lên nhau.

Vì vậy kiểm thử cần gồm **overview và zoom-in**, không chỉ một ảnh ở kích thước toàn màn hình.

## 15. Thiết kế tooltip và legend để metrics vẫn là tín hiệu chính

Time series có cấu hình **Tooltip mode = Single, All hoặc Hidden**, và giới hạn **Max width / Max height**. Đây là tooltip của dữ liệu series, khác bối cảnh annotation marker; khi cả hai tương tác gần nhau, phải thử trên UI thực.

### 15.1. Tooltip mode Single vs All

- **Single:** tiện đọc giá trị series đang hover, ít che đồ thị hơn khi có nhiều series.
- **All:** giúp so các services cùng timestamp nhưng tooltip có thể lớn.
- **Hidden:** chỉ dùng khi có lối đọc khác; không tự áp vì tooltip che annotation, bởi người xem có thể mất số liệu để kiểm chứng.

Với Time series dày annotations, thử **Single** và giới hạn kích thước tooltip trước khi tắt hoàn toàn.

### 15.2. Legend không phải nơi chứa annotation text

Legend thường trình bày **series name, Min/Max/Last**. Không cố nhồi hàng chục tên sự kiện vào display name series. Annotation text nên nằm trong tooltip của annotation hoặc Annotations list, cùng tags và link chi tiết.

### 15.3. Khi snapshot không thể hiện hover

Ảnh chụp báo cáo không có tooltip hover. Nếu sự kiện quan trọng chỉ đọc được khi hover, hãy bổ sung:

- Một caption/bảng các mốc chính bên cạnh.
- **Annotations list** giới hạn theo time range/tags.
- Link tới incident timeline.

Không tăng quá nhiều đường/vùng chỉ để làm mọi text luôn hiện trên graph.

## 16. Vùng tô, threshold và biểu đồ nhiều lớp

Một Time series có thể dùng:

- **Fill opacity** của series.
- **Gradient mode**.
- **Threshold lines/regions**.
- **Region annotations**.
- **Multiple y-axes**.
- **Stacking** hoặc bar styles.

Nếu tất cả đều được tô nền, graph sẽ khó đọc.

### 16.1. Dùng fill opacity vừa đủ

Giảm fill opacity của series khi một vùng annotation cần hiển thị; nhưng phải thử bằng dữ liệu thật để không biến một thay đổi nhỏ thành khó thấy. Đây là **Graph styles** của metric, không phải opacity riêng của annotation.

### 16.2. Đừng trộn threshold và region như cùng một ý

Một ngưỡng 2% error rate là điều kiện theo **giá trị Y**. Một vùng maintenance từ 11:00–11:30 là điều kiện theo **thời gian X**. Nếu cả hai dùng màu đỏ đậm, người xem có thể nhầm dashboard đang cảnh báo mức vượt ngưỡng suốt thời gian maintenance.

Dùng ký hiệu/màu riêng và mô tả rõ trong panel.

### 16.3. Một biểu đồ có quá nhiều lớp nên được chia

Khi người xem phải phân biệt deploy, alert, maintenance, p95, RPS, 5xx và histogram trên cùng một panel, thiết kế đã ôm quá nhiều câu hỏi.

Một bố cục tốt hơn:

| Panel | Chỉ số chủ đạo | Annotation chủ đạo |
| --- | --- | --- |
| Traffic | RPS | Deploy |
| Reliability | HTTP 5xx (%) | Deploy + incident |
| Latency | p95 seconds | Deploy + rollback |
| Timeline details | Annotations list | Tất cả events có tags hợp lệ |

Bằng cách này mọi panel có **một câu hỏi chính**, cùng time range; annotation không phải cạnh tranh với nhiều đơn vị trục Y.

## 17. Bảng Annotations list: đưa chi tiết ra khỏi đồ thị

Grafana có visualization **Annotations list** để liệt kê events, lọc theo tags và dashboard hiện tại. Đây là lựa chọn hữu ích khi cần **chi tiết sự kiện nhưng không muốn vẽ hàng chục markers**.

### 17.1. Các lựa chọn cần biết

Theo tài liệu Annotations list:

- **Query filter:** All dashboards hoặc This dashboard.
- **Tags:** lọc theo một hay nhiều tags.
- **Limit:** giới hạn số kết quả hiển thị; mặc định trong tài liệu là 10.
- **Time range:** không giới hạn hoặc theo time range dashboard.
- **Show user / Show time / Show tags:** metadata hiển thị.
- **Link target:** Panel hoặc Dashboard.
- **Time before / Time after:** khoảng mở quanh annotation khi click; giá trị mặc định được tài liệu mô tả là 10m.

### 17.2. Bố cục kết hợp

```mermaid
flowchart LR
  A["Time series: p95 latency<br/>chỉ deploy + alert quan trọng"] --> B["Annotations list<br/>mốc đầy đủ, tags, link"]
  B -->|"Click một event"| C["Panel hoặc dashboard<br/>zoom quanh thời gian event"]
  C --> D["Explore metrics/logs/traces<br/>đối chiếu bằng chứng"]
```

Người trực nhìn graph để nhận ra xu hướng; đọc list để biết event ID, mô tả, tags và phạm vi. Cách này tránh ép mọi thông tin vào các đường dọc trong cùng không gian.

### 17.3. Limit không phải filter nguồn an toàn

Đặt Limit 10 ở list không đồng nghĩa annotation data source chỉ có 10 sự kiện hoặc graph chỉ hiển thị 10 markers. Query graph và query list có thể khác nhau. Cần kiểm soát **nguồn và phạm vi queries** chứ không chỉ thiết lập hạn mức của panel list.

## 18. Phân biệt annotation và lịch sử cảnh báo

**Grafana-managed alert rules** có lifecycle evaluation và các trạng thái như Normal, Pending, Alerting/Firing, Recovering hoặc No Data/Error tùy phiên bản/cấu hình. **Alert state history** là các bản ghi chuyển trạng thái được quản lý theo cơ chế alerting.

Annotation hiển thị một alert event tại một mốc không tự nói:

- Rule đã được gửi notification tới ai.
- Contact point đã nhận và xử lý thông báo.
- Lỗi đã được giải quyết.
- Sự kiện đó là nguyên nhân của p95 tăng.

### 18.1. Ba dòng thời gian khác nhau

| Dòng thời gian | Ví dụ | Nguồn sự thật |
| --- | --- | --- |
| **Metric timeline** | 5xx từ 1% lên 6% lúc 10:01 | Prometheus/nguồn metrics |
| **Alert state timeline** | Rule Firing lúc 10:05, Normal lúc 10:27 | Grafana Alerting state history |
| **Incident timeline** | On-call bắt đầu rollback 10:12 | Incident/change management |

Nếu alert hiển thị muộn vài phút so với spike metric, đó có thể do **evaluation interval, pending period, query window** hoặc ingest/clock differences. Không đổi timestamp alert để khớp spike theo cảm tính.

### 18.2. Bật/tắt annotation query không đổi alert state

Tắt **Annotations & Alerts (Built-in)** hoặc một annotation toggle chỉ thay nguồn/khả năng hiển thị theo cấu hình. Nó **không sửa alert rule, không tự silence notification và không xóa history**.

Để điều tra alert, mở **Alerting → History** hoặc rule detail/State history theo phiên bản, kiểm tra label, current/previous state và khoảng thời gian. Grafana OSS/Enterprise có thể cần cấu hình lưu state history trong Loki để thấy history ở các view liên quan.

### 18.3. Không trộn các alert events không liên quan

Nếu một dashboard chỉ quan sát checkout mà built-in/query trả mọi alert của tổ chức, màu đỏ sẽ xuất hiện liên tục và gây nhiễu. Chỉ hiển thị những alert states thực sự giúp giải thích metric hoặc cho phép bật lớp alert khi điều tra sâu.

## 19. Prometheus, Loki và Tempo: liên kết sự kiện với bằng chứng

### 19.1. Prometheus: đường số cho phép kiểm chứng trực quan

Metric giả định `http_requests_total` có labels `service`, `environment`, `status`.

**RPS theo service:**

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

**HTTP 5xx ratio dạng phần trăm 0–100:**

```promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Đây là **PromQL ví dụ**, chỉ chạy khi metric/labels có thật. Nếu service không có 5xx series hoặc mẫu số bằng 0, No data/null không đồng nghĩa lỗi bằng 0. Đặt Unit **Percent (0–100)** khi query đã nhân 100.

Annotation deploy đặt ở 09:40 giúp so **đường lỗi trước/sau thời điểm đó**, nhưng bản thân sự trùng nhau chưa chứng minh deploy gây ra lỗi.

### 19.2. Loki: logs để kiểm tra bản chất sự kiện

Query log tham khảo:

```logql
{service="checkout", environment="prod"}
  |= "timeout"
```

Nếu logs là JSON:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Mục tiêu điều tra là xem lỗi cụ thể, timestamps, deployment version, trace ID khi có. **Không đưa tất cả log lines thành annotations** trong dashboard tổng quan.

Muốn tạo annotation tự động từ log event, cần annotation query/plugin hỗ trợ mapping đúng **time**, **text** và **tags**, đồng thời lọc/nhóm events về mức có ý nghĩa (ví dụ một event cho mỗi deploy ID). Một LogQL `count_over_time` trả time series thống kê, **không tự là danh sách sự kiện deploy**.

### 19.3. Tempo: trace phục vụ kiểm chứng nhân quả

Một log chứa `trace_id` có thể mở một trace trong Tempo để kiểm tra waterfall/spans, service/route/status. Annotation không phải trace, và Tempo không tự có một annotation chỉ vì có trace.

Đường điều tra hợp lý:

```mermaid
flowchart TD
  M["Prometheus<br/>p95/5xx tại thời điểm spike"] --> A["Annotation<br/>deploy/alert gần mốc"]
  A --> L["Loki<br/>log events cùng service/time"]
  L -->|"trace_id có thật"| T["Tempo<br/>trace và spans"]
  T --> R["Giả thuyết nguyên nhân<br/>đối chiếu rollback và metric"]
```

Nếu Tempo thiếu trace vì sampling/retention/ingest/quyền, ghi **không tìm thấy** chứ không khẳng định không có request.

## 20. Xây mô tả annotation ngắn mà vẫn có chứng cứ

Khi hover marker, người trực cần biết **sự kiện gì và vì sao nó đáng chú ý** chỉ trong vài giây.

### 20.1. Một định dạng nhất quán

Một annotation text tốt có thể gồm:

- **Động từ/sự kiện:** Deploy started, Rollback completed, Incident declared.
- **Đối tượng:** service, environment hoặc deployment ID.
- **Khi nào:** timestamp nếu hover không đủ rõ.
- **Tham chiếu:** mã change/incident hoặc link tới runbook/ticket.
- **Mức chắc chắn:** “observed”, “suspected”, “confirmed” nếu nghiệp vụ dùng.

Ví dụ:

```text
Deploy checkout 2.8.1 to prod started.
Change: CHG-1842. Rollout initiated by pipeline.
See deployment record for exact affected instances.
Tags: deploy, service:checkout, env:prod
```

Không đưa password, token, dữ liệu khách hàng hoặc một log chứa PII vào annotation text, đặc biệt khi query theo tags có thể làm annotation xuất hiện trên dashboard được chia sẻ.

### 20.2. Tránh mô tả khẳng định nguyên nhân khi chưa có bằng chứng

**Không tốt:** “Deploy 2.8.1 gây lỗi thanh toán”.

**Tốt hơn lúc đầu:** “Deploy 2.8.1 bắt đầu; 5xx tăng sau mốc này, cần kiểm tra logs/traces”.

**Sau xác minh:** “Incident review INC-123 xác nhận lỗi cấu hình timeout ở phiên bản 2.8.1” với link tới báo cáo và phạm vi rõ.

### 20.3. Đủ ngắn cho tooltip, đủ dài ở nguồn

Annotation text không cần chép cả incident report. Dùng link/runbook trong mô tả khi chính sách cho phép, giữ Graph gọn. Một event marker nên **chỉ tới nguồn thông tin**, không thay thế toàn bộ tài liệu sự cố.

## 21. API annotations: giữ đúng phạm vi và giảm tạo trùng

Ví dụ dưới đây mô tả **legacy Annotations API** thường có trong các hệ thống Grafana, **không phải lệnh cần chạy**. Trong môi trường mới, cần kiểm tra sự khác biệt với Annotation resource API v0alpha1 (12.4+).

### 21.1. Payload point annotation mẫu

```json
{
  "dashboardUID": "checkout-lab-uid",
  "panelId": 7,
  "time": 1700000000000,
  "text": "Lab deploy marker: checkout 2.8.1 started",
  "tags": ["deploy", "service:checkout", "env:staging"]
}
```

`1700000000000` là Unix **milliseconds** giả định dùng minh họa schema, không tương ứng với mốc 09:40 trong tình huống mở bài. Muốn tạo event đúng thời gian, cần chuyển timestamp thực có timezone sang epoch milliseconds một cách kiểm chứng.

### 21.2. Payload region annotation mẫu

```json
{
  "dashboardUID": "checkout-lab-uid",
  "panelId": 7,
  "time": 1700000000000,
  "timeEnd": 1700000300000,
  "text": "Lab rollback window; verify actual start and finish",
  "tags": ["rollback", "service:checkout", "env:staging"]
}
```

Region dài năm phút theo các số minh họa. Không dùng các thời điểm này như bằng chứng một rollback thực.

### 21.3. An toàn khi ghi annotation tự động

Một pipeline annotations cần:

- Dùng service account với quyền tạo annotations phù hợp, không token admin rộng.
- Giới hạn dashboard UID/panel scope và tenant.
- Chỉ tạo một event cho một **event ID** khi nghiệp vụ đòi uniqueness.
- Kiểm tra timestamp, timezone và `timeEnd >= time`.
- Bảo vệ secrets trong CI/CD và audit requests.
- Chọn tags đúng quy ước, tránh thông tin nhạy cảm.
- Không tạo 100 annotation cho 100 pods nếu muốn “deploy thành công” một lần.

**Lưu ý:** Khi bỏ `dashboardUID` theo API tương ứng, bạn có thể tạo **organization annotation** có khả năng được query trên nhiều dashboards. Điều này rất hữu ích cho sự kiện chung nhưng cần xem xét scope/quyền và cách chia sẻ dữ liệu.

### 21.4. Không dùng annotation API để sửa alert rule

Annotation API lưu/đọc events; không thay thế APIs tạo alert rule, notification policies hay silence. Với API mới, tài liệu nêu alert annotations chưa được hỗ trợ ở v0alpha1; cần dùng API/phần mềm đúng mục đích.

## 22. Quyền và rủi ro lộ thông tin qua tags

Annotation text, tags và liên kết có thể chứa dữ liệu vận hành nội bộ: incident IDs, tên service, deploy versions hoặc mốc sự cố.

Theo tài liệu Grafana, **tag-based annotation query** có thể truy xuất matching annotations **từ nhiều dashboards trong cùng tổ chức**. Đặc biệt nếu bật hiển thị annotations trên một externally shared dashboard, một annotation ở dashboard không chia sẻ nhưng khớp tags vẫn có thể bị lộ trên dashboard chia sẻ.

### 22.1. Các kiểm tra bắt buộc

- Ai được tạo/sửa/xóa annotation?
- Viewer có thể xem annotations từ phạm vi dashboard khác không?
- Tag query có dùng generic `incident` hoặc `deploy` dẫn tới quá rộng?
- Annotation text có URL nội bộ nhạy cảm hoặc dữ liệu khách hàng không?
- Externally shared dashboard có bật annotations không?
- Dashboard nằm trong organization/tenant nào?
- Data source chứa annotations có ACL tương ứng không?

### 22.2. Hide control không phải bảo mật

Đưa toggle vào `Hidden` hoặc giấu đường annotation trên Time series **không đảm bảo dữ liệu annotation không còn được truy vấn/truyền hoặc người xem không thể mở qua API khác**. Với nội dung nhạy cảm, phải lọc/từ chối truy cập **ở nguồn và quyền**, không chỉ ẩn giao diện.

### 22.3. Phân biệt quyền ghi và quyền xem

Có thể người trực được xem annotations nhưng không có quyền tạo một annotation thủ công. Không nhúng tài khoản/tokens mạnh vào dashboard để “ai cũng add được”. Dùng quyền Grafana đúng scope và quy trình vận hành.

## 23. Annotations và provisioning: kiểm soát hai loại cấu hình

Một dashboard được quản lý bằng provisioning có thể chứa:

1. **Định nghĩa annotation queries** (nguồn, tags, màu, Enabled, Show in, control placement).
2. **Cấu hình Time series panel** (Annotation clustering, Multi-row annotations, Hide lines and areas, line width/tooltip/legend).
3. **Bản thân events** trong Grafana storage hoặc hệ thống events bên ngoài.

**Không nhầm** event thủ công đã lưu trong Grafana với câu lệnh khai báo event trong dashboard JSON. Export dashboard JSON không nhất thiết mang toàn bộ annotations từng được tạo từ UI.

### 23.1. Checklist khi triển khai dashboard qua Git

1. Lưu dashboard JSON/source được version-control.
2. Ghi data source UID/name trong annotation query.
3. Ghi danh sách tags/variables dùng để lọc.
4. Ghi panel IDs/scopes quan trọng.
5. Review tùy chọn Show in, Controls menu và Enabled.
6. Review Time series annotation options.
7. Kiểm tra permissions ở nguồn events.
8. Import/provision lên môi trường staging.
9. Thử với time range có events, rồi no-data.
10. So kết quả với baseline và chỉnh config nguồn thay vì chỉ sửa UI.
11. Sau deploy, kiểm tra toggle/annotation queries không bị revert.
12. Có phương án rollback nếu một query mới phủ markers lên mọi panel.

### 23.2. Save As có thể mất built-in annotations cũ

Tài liệu Grafana ghi chú: dùng **Save As** có thể tạo dashboard ID mới, nên annotations thủ công gắn với dashboard nguồn **không tự xuất hiện trên bản sao**. Có thể hiển thị lại qua annotation query lọc tags nếu các events có tags phù hợp và quyền cho phép.

Đây là lý do quan trọng để dùng tags nhất quán và kiểm tra dashboard copy trong lab.

## 24. Bài thực hành A — Tạo point và region annotations có kiểm soát

**Mục tiêu:** ghi một deploy marker và một rollback window trong lab, rồi xác minh metrics vẫn đọc được.

**Điều kiện:** dashboard lab đã được lưu, có một Time series hoạt động và built-in `Annotations & Alerts` đang enabled. Có quyền tạo annotation tương ứng.

### Bước 1 — Chuẩn bị panel

Giả sử có metric p95 latency từ histogram cổ điển:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        environment="staging",
        service="checkout"
      }[5m]
    )
  )
)
```

Metric và labels là giả định; thay bằng nguồn thực đã kiểm tra trong Explore. Đặt unit **seconds** nếu query trả seconds.

### Bước 2 — Chọn time range tuyệt đối

Chọn khoảng staging/lab có dữ liệu, ví dụ 30 phút. Ghi ngày, giờ và timezone thực tế. Nếu không có dữ liệu, không tự bịa spike; có thể thử annotation marker trên một panel mẫu được cấp phép.

### Bước 3 — Tạo point annotation

Ctrl/Cmd+click hoặc click point → Add annotation. Text: `Deploy checkout 2.8.1 started (lab)`; tags `deploy, service:checkout, env:staging`. Save và hover marker.

### Bước 4 — Tạo region annotation

Ctrl/Cmd+drag chọn một khoảng 5–10 phút dùng để mô phỏng rollback; text `Rollback window (lab)`; tags `rollback, service:checkout, env:staging`.

### Bước 5 — Kiểm thử không che dữ liệu

1. Hover vào p95 trước và sau marker, đọc giá trị số.
2. Kiểm tra có nhìn thấy spike hoặc gap không.
3. Kiểm tra region có phủ threshold/series quá nhiều không.
4. Thử Hide lines and areas và so hai trạng thái.
5. Ghi nhận trường hợp vùng tô là thông tin quan trọng, vì sao không nên ẩn hoàn toàn.

**Tiêu chí đạt:** hai loại annotation xuất hiện đúng thời gian, và người xem vẫn có thể đọc các giá trị p95 ở những điểm gần chúng.

## 25. Bài thực hành B — Clustering và Multi-row annotations

**Mục tiêu:** giảm dấu vạch chồng lấp từ nhiều events.

### Bước 1 — Chuẩn bị bộ dữ liệu lab

Giả sử nguồn events có:

| Thời gian | Loại | Nội dung |
| --- | --- | --- |
| 09:40:00 | deploy | Started |
| 09:40:08 | deploy | Image pulled |
| 09:40:23 | deploy | First replica healthy |
| 09:40:41 | deploy | Traffic 10% |
| 09:41:03 | deploy | Traffic 50% |
| 09:41:27 | deploy | Completed |
| 10:05:00 | alert | HTTP 5xx firing |

Nếu không có pipeline events, dùng annotations thủ công **trên dashboard lab** hoặc dữ liệu giả lập phù hợp; không thêm events giả vào production.

### Bước 2 — So hai chế độ

- Chụp/ghi lại giao diện khi **clustering off**.
- Bật **Annotation clustering** trên Time series.
- Quan sát những điểm kề nhau được tổ chức thế nào.
- Hover marker/cụm, kiểm tra người dùng còn truy tìm chi tiết sự kiện không.

### Bước 3 — Thử Multi-row

Nếu có từ hai annotation data frames/queries, bật **Multi-row annotations**:

- Deploy và alert có tách hàng không?
- Khu vực vẽ metric còn đủ chiều cao không?
- Có làm legend hoặc tooltip khó đọc hơn không?

### Bước 4 — Chọn cấu hình

| Cấu hình | Kết quả cần ghi |
| --- | --- |
| Không cluster, một hàng | Số dấu vạch và mức che |
| Cluster, một hàng | Mức chồng lấp thay đổi |
| Cluster, multi-row | Tách nguồn tốt hơn hay mất chiều cao? |
| Hide lines and areas | Đọc được metric/region tốt hơn hay mất ngữ nghĩa? |

**Tiêu chí đạt:** người học không chỉ nói “đẹp hơn”, mà giải thích **người trực còn đọc được metric và sự kiện nào**.

## 26. Bài thực hành C — Giới hạn annotation query theo Selected panels

**Mục tiêu:** tránh một annotation source phủ lên mọi panel.

### Bước 1 — Tạo dashboard ba panels

- RPS Time series.
- HTTP 5xx (%) Time series.
- p95 latency Time series.

Cùng chọn environment/service và khoảng thời gian lab.

### Bước 2 — Tạo annotation query

Trong Edit → Add new element → Annotation query ở bản hỗ trợ:

1. Đặt tên `checkout_deploys`.
2. Chọn một màu có ý nghĩa khác series chủ đạo.
3. Chọn data source/tags thích hợp.
4. Chọn **Show in → Selected panels**.
5. Chỉ chọn **HTTP 5xx** và **p95 latency**.
6. Đặt toggle **Above dashboard** hoặc **Controls menu**.
7. Test annotation query nếu có nút tương ứng, Save.

### Bước 3 — Kiểm chứng

- Trên HTTP 5xx/p95, markers hiển thị đúng các sự kiện.
- Trên RPS, không có markers từ query đó.
- Bật/tắt toggle để kiểm tra trạng thái.
- Đảm bảo các **metrics vẫn vẽ** khi annotation query tắt.
- Xác minh không có sẵn một built-in annotation query khác khiến RPS vẫn có markers rồi nhầm là filter không hoạt động.

**Tiêu chí đạt:** thiết kế chính sách rõ “query này phục vụ hai panels”, không dùng một toggle toàn cục để cắt mọi nguồn sự kiện.

## 27. Bài thực hành D — Tags, Match any và biến service

**Mục tiêu:** giảm nhiễu bằng cách chọn đúng service và loại sự kiện.

Giả sử Grafana built-in annotation store có events lab:

| Event | Tags |
| --- | --- |
| Checkout deployed | `deploy, service:checkout, env:staging` |
| Payment deployed | `deploy, service:payment, env:staging` |
| Checkout incident | `incident, service:checkout, env:staging` |
| Checkout maintenance | `maintenance, service:checkout, env:staging` |

### Bước 1 — Lọc hẹp

Tạo query tags `deploy` và `service:checkout`, mặc định **Match any Off**. Dự kiến chỉ có event Checkout deployed (nếu đây đúng là toàn bộ dataset test).

### Bước 2 — Thử Match any

Chuyển sang Match any On. Dự kiến query rộng ra và có thể lấy cả Payment deployed hoặc các events checkout khác, tùy tags. Ghi những events thực trả, không dựa riêng vào suy đoán.

### Bước 3 — Variable service

Nếu dashboard có variable `service`, thử dùng nó trong tag query theo cú pháp plugin/phiên bản hỗ trợ. Chuyển checkout → payment, kiểm tra event list thay đổi tương ứng.

### Bước 4 — Thử All

Với `service=All`, kiểm tra nó nội suy thế nào. Nếu query tự mở ra mọi tags, cần quyết định All có phù hợp dashboard overview không.

### Bước 5 — Kiểm tra dữ liệu chia sẻ

Không bật externally shared dashboard chứa generic tag query `incident` có thể lấy events nội bộ toàn organization khi chưa review. Ghi rõ nguồn và phạm vi query.

**Tiêu chí đạt:** thấy khác biệt **AND vs Match any**, không dùng tags chỉ để tô màu.

## 28. Bài thực hành E — Annotations list và khả năng đọc lại lịch sử

**Mục tiêu:** đưa chi tiết events sang panel riêng để graph giảm nhiễu.

### Bước 1 — Thêm Annotations list

Chọn visualization **Annotations list** ở dashboard lab.

### Bước 2 — Giới hạn tập sự kiện

- Query filter: **This dashboard** nếu chỉ cần sự kiện tại dashboard này.
- Tags: `deploy` hoặc `incident`.
- Time range: **This dashboard** khi điều tra cùng khoảng.
- Limit: số bản ghi hợp lý (ví dụ 10 hoặc 20 theo bài lab).
- Show time/tags: bật để người xem hiểu event.
- Link target: chọn Panel hoặc Dashboard.
- Time before/after: ví dụ 10 phút hai phía.

### Bước 3 — Dùng danh sách để mở chi tiết

1. Chọn một event trong list.
2. Mở panel hoặc dashboard theo cấu hình Link target.
3. Xác nhận time range bao quanh đúng event.
4. Đối chiếu p95/5xx trước và sau mốc.
5. Nếu event có incident ID, dùng link tới tài liệu nguồn nếu được phép.

### Bước 4 — Đánh giá bố cục

Thử Time series với ít markers (chỉ deploy) và Annotations list đầy đủ. So với Time series bật mọi markers.

**Tiêu chí đạt:** người trực đọc được cả **xu hướng metrics** và **chi tiết sự kiện** mà không phải hy sinh một trong hai.

## 29. Bài thực hành F — Alert state không đồng nghĩa nguyên nhân

**Mục tiêu:** tách metric timeline, alert transitions và incident events.

### Bước 1 — Chuẩn bị dữ liệu giả định

| Thời điểm | Đối tượng | Giá trị/trạng thái |
| --- | --- | --- |
| 10:01 | HTTP 5xx | Tăng từ 1% lên 6% |
| 10:05 | Alert rule | Firing |
| 10:12 | Incident | Rollback started |
| 10:20 | HTTP 5xx | Giảm về 1.5% |
| 10:27 | Alert rule | Normal |

### Bước 2 — Đặt hai loại annotation khác nhau

Một query/nguồn cho alert transitions, một cho incident/rollback. Chọn màu/tags khác, giới hạn panel đích là HTTP 5xx.

### Bước 3 — Kiểm chứng

- Alert Firing **không** được kéo về 10:01 chỉ để trùng spike.
- Alert Normal lúc 10:27 **không** chứng minh metric trước đó đã không còn lỗi ở mọi service.
- Phân biệt alert evaluation/history với notification delivery.
- Xem Alerting History/State history theo quyền và version nếu có dữ liệu thật.

### Bước 4 — Kết luận đúng mức chắc chắn

Từ bảng giả định có thể nói: “Rollback bắt đầu sau khi 5xx tăng; sau rollback quan sát thấy 5xx giảm; cần đối chiếu logs/traces và deployment record để xác nhận nguyên nhân”. Không được kết luận nhân quả chỉ từ timeline.

**Tiêu chí đạt:** người học trình bày được ba đồng hồ thời gian và mức chắc chắn của suy luận.

## 30. Thực hành nâng cao — So sánh hiệu năng khi query annotation quá rộng

Khi nguồn sự kiện tạo hàng nghìn events trong một ngày, dù clustering làm graph gọn hơn, việc tải và xử lý dữ liệu vẫn có thể tốn tài nguyên.

### 30.1. Phép đo trong lab

Dùng cùng time range tuyệt đối, data source, variable values và trình duyệt. So:

| Kịch bản | Số annotation events thực | Thời gian render | Tooltip/spike còn đọc được? |
| --- | ---: | --- | --- |
| Tất cả events | … | … | … |
| Lọc deploy+checkout | … | … | … |
| Lọc + clustering | … | … | … |
| Lọc + Selected panels | … | … | … |
| Lọc + Hide lines and areas | … | … | … |

Ghi thời gian thực đo; không tự bịa con số. Cache, backend latency và mạng có thể ảnh hưởng kết quả.

### 30.2. Đừng đánh đồng clustering với giảm backend query

Clustering là tùy chọn **rendering**. Nếu truy vấn vẫn lấy 5.000 events, backend/network có thể vẫn phải xử lý dữ liệu. Lọc tại nguồn và query scope phù hợp mới là cách chắc chắn hơn để giảm số events được truy vấn.

### 30.3. Rủi ro khi sử dụng mọi log line

Một service có thể ghi 10.000 logs/giờ. Nếu mỗi log trở thành annotation, dashboard sẽ tràn markers và có thể làm browser chậm. Logs nên ở Loki/Explore; annotation chỉ lấy **sự kiện vận hành có ý nghĩa** như deploy, rollback hoặc incident transitions đã tổng hợp.

## 31. Troubleshooting: annotation che mất dữ liệu hoặc biến mất

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Nhiều đường đứng che p95 | Query trả quá nhiều point events | Lọc tags/service, bật clustering |
| Region tô đậm che ngưỡng | Vùng tô cạnh tranh threshold/fill | Thử Hide lines and areas hoặc tách panels |
| Clustering bật vẫn dày | Events không đủ kề nhau hoặc nguồn quá rộng | Giới hạn query trước, thử time range khác |
| Multi-row làm đường metrics nhỏ | Thêm nhiều annotation frames/hàng | Tắt multi-row hoặc giảm nguồn |
| Không thấy annotation trên Table | Visualization không vẽ marker như graph | Dùng Time series/State timeline hoặc Annotations list |
| Không tìm thấy Add annotation | Dashboard chưa lưu/built-in query tắt/quyền thiếu | Save/refresh, kiểm tra built-in và role |
| Point annotation không xuất hiện | Timestamp ngoài time range hoặc query ẩn | Kiểm tra time/timezone, toggle và Show in |
| Region lệch vài giờ | Epoch seconds/ms hoặc timezone nhầm | Kiểm chứng timestamp và timezone |
| Chuyển service vẫn thấy deploy của service khác | Tag query không lọc đúng | Test variable interpolation và AND/Match any |
| Match any trả quá nhiều | OR mở rộng tập annotations | Dùng đủ tags với AND và phạm vi thích hợp |
| Selected panels không có hiệu lực rõ rệt | Built-in hoặc query khác vẫn hiển thị | Tắt từng query để xác định nguồn |
| Hidden toggle nhưng annotation vẫn hiện | Hidden chỉ ẩn control | Kiểm tra Enabled và query |
| Tắt toggle mà vẫn có đường khác | Có nhiều annotation queries | Kiểm tra tên/màu từng query |
| Built-in annotations biến mất sau Save As | Dashboard ID thay đổi | Dùng tag query phù hợp hoặc xem dashboard gốc |
| Alert markers không khớp spike | Evaluation/pending/window khác | Kiểm tra alert history và metric time |
| Tắt annotation mà alert vẫn Firing | Toggle không ảnh hưởng alert evaluation | Dùng Alerting để kiểm tra trạng thái |
| Annotations list hiển thị ít events | Limit/time filter/tags | So query scope và list Limit |
| Một mốc hiển thị hai lần | Hai queries cùng lấy event hoặc ingest trùng | Kiểm tra event IDs, nguồn và filtering |
| Tooltip khó đọc | Nhiều series hoặc tooltip mode All | Thử Single/Max width/height |
| Annotation text quá dài | Chép nguyên incident report | Rút gọn, thêm link tới tài liệu |
| Metrics không có dữ liệu khi bật annotation | Query metrics lỗi/No data không liên quan | Kiểm tra Prometheus Explore và panel inspector |
| Externally shared dashboard lộ sự kiện khác | Tag query match events toàn organization | Review sharing/permissions/tags |
| Sau deploy mất cấu hình annotation query | Provisioning ghi đè thay đổi UI | Cập nhật dashboard JSON nguồn |
| Dashboard import đổi data source UID | Query source khác hoặc không tồn tại | Kiểm tra UID/data source và quyền |
| Trên laptop vẫn che dù desktop đẹp | Cùng mật độ trong diện tích nhỏ | Giảm lớp, đổi layout hoặc dùng list |

## 32. Checklist trước khi phát hành dashboard có annotations

1. **Câu hỏi:** annotation giúp giải thích chỉ số nào?
2. **Grain:** event point hay region interval?
3. **Thời gian:** UTC/offset/timezone và epoch milliseconds được kiểm tra?
4. **Đối tượng:** service, environment, cluster có đúng scope?
5. **Nguồn:** built-in, API hay annotation query đã rõ?
6. **Ý nghĩa:** tags và text không khẳng định nhân quả quá sớm?
7. **Màu:** khác với series/threshold chủ đạo, đủ tương phản?
8. **Mật độ:** có thử nhiều sự kiện gần nhau?
9. **Clustering:** đã thử khi point events chồng lấp?
10. **Multi-row:** có đủ chiều cao và số frames vừa phải?
11. **Hide lines and areas:** có cải thiện khả năng đọc mà không mất ngữ nghĩa vùng?
12. **Show in:** annotation chỉ xuất hiện ở panels thực sự cần?
13. **Control:** Above dashboard/Controls menu/Hidden được chọn đúng mục tiêu?
14. **Enabled:** có hiểu bật/tắt query khác ẩn control?
15. **Tags:** AND/Match any đúng điều kiện?
16. **Variables:** service=checkout, payment, All được thử?
17. **Time range:** có thử khoảng tuyệt đối lịch sử và zoom-in?
18. **Metric:** spikes, gaps, threshold, y-axis, legend vẫn đọc được?
19. **Tooltip:** có thể đọc chính xác giá trị metrics gần markers?
20. **Annotations list:** có nơi xem chi tiết events khi chart phải gọn?
21. **Alerting:** không nhầm marker với rule evaluation/notifications?
22. **Logs/traces:** có link/nguồn thật để điều tra thêm?
23. **Performance:** số events query trả và render có được đo?
24. **Quyền:** người xem không nhận nội dung nhạy cảm từ tag query?
25. **Externally shared:** đã review annotation exposure?
26. **Save As:** biết events gắn dashboard gốc có thể không đi theo?
27. **Provisioning:** dashboard source và query configurations được version-control?
28. **Responsive:** thử laptop và ảnh chụp báo cáo?
29. **No data:** không coi metric vắng nghĩa là không xảy ra sự kiện?
30. **Runbook:** có quy tắc ai được tạo/sửa annotations và cách xóa event nhầm?

## 33. Câu hỏi tự kiểm tra

**Câu 1.** Một deploy xảy ra lúc 09:40:05. Dùng point hay region annotation?

*Đáp án:* Point, nếu đó là một mốc xảy ra tức thời.

**Câu 2.** Bảo trì từ 11:00 đến 11:30 nên biểu diễn thế nào?

*Đáp án:* Region nếu cần làm rõ toàn khoảng, nhưng giảm mức che nền; có thể kèm list.

**Câu 3.** Bật Annotation clustering có xóa các events gốc không?

*Đáp án:* Không. Nó tổ chức cách hiển thị các point annotations kề nhau, không phải dedup lưu trữ.

**Câu 4.** Hide lines and areas có làm alert rule ngừng đánh giá không?

*Đáp án:* Không. Đây là tùy chọn vẽ đường/vùng của annotation, không phải Alerting control.

**Câu 5.** Annotation query đặt Show in = Selected panels có làm query chỉ lấy sự kiện từ những panel đó không?

*Đáp án:* Không nên suy như vậy. Show in điều khiển panel **hiển thị**; filter dữ liệu nguồn cần cấu hình riêng.

**Câu 6.** Dùng hai tags `deploy` và `service:checkout`, Match any Off nghĩa là gì?

*Đáp án:* Chỉ hiện annotations có **cả hai** tags theo built-in tag query.

**Câu 7.** Vì sao không dùng một annotation cho từng log line `timeout`?

*Đáp án:* Log events có thể rất nhiều, làm đồ thị quá nhiễu và tăng chi phí; nên dùng Loki/Explore cho logs và annotations cho sự kiện vận hành đã chọn lọc.

**Câu 8.** Annotation alert Firing lúc 10:05, 5xx tăng từ 10:01. Có thể sửa annotation về 10:01 để khớp không?

*Đáp án:* Không. Hai timestamp có ngữ nghĩa riêng; cần kiểm tra evaluation window/pending và dữ liệu nguồn.

**Câu 9.** Đưa toggle vào Hidden có bảo đảm annotation sẽ không được truy vấn/tiết lộ không?

*Đáp án:* Không. Hidden chỉ điều khiển việc hiện control, không thay quyền dữ liệu.

**Câu 10.** Một dashboard copy bằng Save As mất các annotations thủ công. Có phải lỗi Time series?

*Đáp án:* Không nhất thiết. Annotations có thể gắn dashboard ID gốc; cần query bằng tags nếu muốn dùng chung và được phép.

**Câu 11.** Multi-row annotations có tạo một hàng cho từng annotation text không?

*Đáp án:* Không mặc định. Tài liệu mô tả tách theo **annotation data frame**.

**Câu 12.** Nên làm gì khi graph cần giữ mọi sự kiện nhưng annotations che mất p95?

*Đáp án:* Chỉ hiển thị những events quan trọng trên Time series, dùng clustering/hide lines/selected panels thích hợp và đưa chi tiết sang **Annotations list**.

## 34. Tài liệu tham khảo chính thức và lưu ý phiên bản

Tính năng/time-series annotation UI có thể thay đổi theo Grafana release/edition. Khi áp dụng trong hệ thống thật, cần đối chiếu với đúng phiên bản được triển khai:

- [Grafana — Annotate visualizations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/annotate-visualizations/): tạo point/region; annotation queries; Show in; controls; built-in, tags/Match any; time regions; cảnh báo về external sharing.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): Annotation clustering, Multi-row annotations, Hide lines and areas; tooltip, legend, graph styles, thresholds.
- [Grafana — Dashboard controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-controls/): cách thêm annotation queries và bố trí controls.
- [Grafana — Annotations list](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/annotations/): lọc time range/tags, Limit, metadata và link target.
- [Grafana — Legacy Annotations HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/annotations/): point/region payload với time/timeEnd, dashboardUID, panelId, text, tags.
- [Grafana — Annotation resource API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/annotations/): họ API mới (Grafana 12.4+), v0alpha1 và các khác biệt với legacy.
- [Grafana Alerting — View alert state history](https://grafana.com/docs/grafana/latest/alerting/monitor-status/view-alert-state-history/): đối chiếu lịch sử transitions và phân biệt với notification.

Tài liệu đang trỏ `latest`, có thể khác UI của bản Grafana trong lab. Các số đo, timestamps, service names, tags và API JSON trong bài chỉ là **ví dụ huấn luyện**, không phải dữ liệu một hệ thống đang vận hành.

## 35. Tổng kết

Muốn **hiển thị annotation trên biểu đồ mà không che dữ liệu**, cần coi chúng là một **lớp ngữ cảnh ít ưu tiên hơn metrics**. Point annotation đánh dấu sự kiện tức thời; region annotation đánh dấu khoảng; alert state annotation phản ánh một chuyển trạng thái chứ không tự là nguyên nhân của thay đổi metric.

Trong Grafana Time series, ba cơ chế quan trọng là **Annotation clustering** để nhóm điểm sát nhau, **Multi-row annotations** để tách annotation frames khi cần và **Hide lines and areas** để giảm đường/vùng tô. Ở cấp dashboard, **Show in → Selected panels**, tags, biến service/environment và annotation controls giúp hiển thị đúng những events phục vụ câu hỏi. Khi chi tiết quá nhiều, dùng **Annotations list** và liên kết điều tra thay vì ép tất cả vào plot.

Một dashboard observability tốt cho phép người trực **thấy rõ p95/5xx/RPS, nhận ra mốc deploy/incident và kiểm chứng qua Explore, Loki, Tempo** mà không nhầm màu/vùng tô là dữ liệu đo, không đánh tráo timestamp và không làm lộ annotations từ phạm vi khác.
