# Chọn bảng màu và quy tắc gán màu theo chuỗi hoặc giá trị

## 1. Màu trong Grafana là một phần của ngữ nghĩa dữ liệu

Trên dashboard quan sát hệ thống, người trực ca thường nhận ra **màu sắc** trước khi kịp đọc từng con số: xanh gợi ý bình thường, cam gợi ý cần chú ý, đỏ gợi ý bất thường. Nhưng một biểu đồ dùng màu không có quy tắc rõ ràng có thể làm người xem hiểu sai:

- Dòng `checkout` đang màu xanh nhưng vì thay thứ tự series, nó lại thành màu tím ở lần mở khác.
- HTTP error ratio đang là `0.025` (tức 2,5%) nhưng threshold nhập `3`, nên panel không bao giờ chuyển sang mức cảnh báo mong muốn.
- Chuỗi `"DEGRADED"` hiện cùng màu với `"HEALTHY"` vì panel áp một màu cố định cho toàn bộ field.
- Một nguồn Prometheus không còn gửi dữ liệu, nhưng UI vẫn hiển thị giá trị xanh cuối cùng nên tưởng hệ thống đang khỏe.
- Hai panel giống nhau dùng màu đỏ cho hai ý nghĩa trái ngược: **tỷ lệ lỗi cao** là xấu, nhưng **traffic cao** chưa chắc là xấu.

Vì vậy, việc chọn bảng màu không phải trang trí. Nó là bước ánh xạ **giá trị hoặc danh tính dữ liệu** thành một tín hiệu thị giác mà người vận hành có thể kiểm chứng.

Bài học thuộc chương **Tùy biến trường** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module hướng tới thiết kế dashboards Grafana để truy vấn, trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau khi học, bạn có thể:

1. Phân biệt **màu theo danh tính series**, **màu theo mức giá trị** và **màu theo trạng thái dạng chuỗi**.
2. Chọn Color scheme/palette có ý nghĩa cho Time series, Stat, Gauge, Table và các visualization thích hợp.
3. Dùng **Thresholds** để tô màu dựa trên giá trị số và **Value mappings** để tô theo mã, chuỗi hoặc trạng thái đặc biệt.
4. Dùng **Field overrides** để giữ màu nhất quán cho những series quan trọng.
5. Kiểm tra **đơn vị, thang phần trăm, null, No data, giá trị ngoài khoảng** trước khi tin vào màu sắc.
6. Thiết kế bảng màu có thể đọc được với người không phân biệt màu, với theme khác nhau và khi dashboard mở rộng.
7. Thực hành đầy đủ từ truy vấn Prometheus/Loki đến panel có quy tắc gán màu và drilldown sang nguồn bằng chứng.

> **Nguyên tắc trung tâm:** Muốn gán màu đúng, trước hết phải biết câu hỏi đang trả lời là **“Đây là series nào?”**, **“Giá trị cao/thấp tới đâu?”** hay **“Đây là trạng thái thuộc nhóm nào?”**. Ba câu hỏi cần ba kiểu quy tắc khác nhau.

## 2. Ba loại quy tắc màu và ví dụ điển hình

| Cách gán màu | Đầu vào cần hiểu | Ví dụ | Phù hợp nhất |
| --- | --- | --- | --- |
| **Theo series/danh tính** | Tên field, labels, series ID | Checkout màu lam, payment màu tím | So sánh các services trên Time series |
| **Theo giá trị số** | Giá trị numeric cùng đơn vị/thang đo | Error rate dưới 1% xanh, từ 1% cam, từ 3% đỏ | Stat, Gauge, Table numeric, cột/time series có hỗ trợ threshold |
| **Theo chuỗi hoặc mã trạng thái** | Chuỗi/enum hoặc mã rời rạc có hợp đồng ngữ nghĩa | `healthy` xanh, `degraded` cam, `down` đỏ | Table status, Stat, State timeline/Status history |

Ba kiểu có thể kết hợp trong một dashboard nhưng không nên đánh đồng. Ví dụ:

- Một **Time series RPS** gồm ba services nên có màu **ổn định theo service** để so đường.
- Một **Stat HTTP 5xx (%)** nên đổi màu theo **giá trị tỷ lệ** so với ngưỡng vận hành.
- Một **Status history** của `app_health_state` nên đổi màu theo **giá trị trạng thái đã được định nghĩa**, không dùng dải màu liên tục như nhiệt độ.
- Một **Table log events** có cột `level` nên dùng mapping chuỗi; còn cột `duration_ms` nên dùng thresholds dựa trên số.

### 2.1. Cùng một màu nhưng mục đích khác nhau

Một đường Time series checkout màu đỏ vì nhóm chọn màu đó để nhận diện dịch vụ **không có nghĩa checkout đang lỗi**. Ngược lại, nền đỏ của Stat có thể có nghĩa **giá trị đã vượt ngưỡng**. Nếu cả hai xuất hiện trong cùng dashboard, cần đặt legend, nhãn và mô tả rõ để người đọc không coi hai màu có cùng ý nghĩa.

Có thể chọn một quy ước thiết kế:

- **Màu danh tính:** dùng để phân biệt các đối tượng, không hàm ý tốt/xấu.
- **Màu trạng thái:** có ý nghĩa vận hành nhất quán, ví dụ “Scrape failed” đỏ.
- **Màu mức độ:** có ngưỡng, đơn vị và chiều tốt/xấu được công bố.
- **Màu không xác định:** trung tính hoặc có nhãn “Unknown”, không gán thành bình thường.

Đây là quy ước thiết kế của đội, không phải bảng màu bắt buộc của Grafana.

## 3. Dữ liệu đi qua những lớp cấu hình nào?

Màu sắc không nằm hoàn toàn trong câu PromQL hoặc LogQL. Nó được quyết định từ dữ liệu trả về, các transformations và cấu hình của field/visualization.

```mermaid
flowchart LR
    A["Data source<br/>Prometheus, Loki, Tempo"] --> B["Query / Data frame<br/>Time, fields, labels, values"]
    B --> C["Transformations<br/>Reduce, Organize, Convert, Join"]
    C --> D["Field configuration<br/>Standard options, overrides"]
    D --> E{"Quy tắc màu"}
    E --> F["Color scheme<br/>Theo series/giá trị"]
    E --> G["Thresholds<br/>Theo numeric value"]
    E --> H["Value mappings<br/>Theo chuỗi/enum/special"]
    F --> I["Visualization<br/>Time series, Stat, Gauge, Table..."]
    G --> I
    H --> I
```

Một số điểm cần phân biệt:

1. **Data source/query** quyết định loại giá trị, đơn vị và labels thật. Color scheme không sửa dữ liệu.
2. **Transformations** có thể thay field names, tính giá trị mới hoặc biến numeric thành string. Từ đó, quy tắc màu có thể khớp hoặc không khớp.
3. **Standard options** thường tác động chung lên các fields, ví dụ Unit và Color scheme.
4. **Field overrides** áp cấu hình riêng theo matcher, chẳng hạn chỉ field `checkout` hoặc các fields có tên khớp regex.
5. **Value mappings** đổi cách trình bày một giá trị thành nhãn/màu, không đổi giá trị nguồn.
6. **Thresholds** thiết lập các bước phân vùng giá trị, không tự tạo Grafana Alerting rule.
7. **Visualization** quyết định có dùng màu vào đường, điểm, thanh, chữ hay nền ô; không phải mọi loại panel hỗ trợ cùng tập Color scheme/cell display.

Thứ tự và cách ưu tiên giữa cấu hình chung, overrides, mappings và color scheme phụ thuộc trường hợp/phiên bản. Khi có nhiều cơ chế cùng tác động một field, hãy **kiểm tra kết quả hiển thị cuối cùng** bằng mẫu dữ liệu đã biết thay vì dự đoán chỉ từ tên menu.

## 4. Chọn Color scheme và bảng màu theo series

Trong những visualization hỗ trợ, khu vực thường gọi **Standard options → Color scheme** cung cấp lựa chọn màu đơn hoặc palette cho nhiều fields/series. Danh sách chính xác có thể khác giữa các phiên bản Grafana, loại visualization và plugin.

Các nhóm lựa chọn thường gặp:

| Nhóm bảng màu | Ý định | Lưu ý |
| --- | --- | --- |
| **Single color** | Giữ một màu cho field/series | Dễ làm nhiều series khó phân biệt nếu cùng màu |
| **Classic palette / palette theo series** | Phân biệt nhiều chuỗi bằng màu từ một dải | Màu có thể bị ảnh hưởng bởi tên/thứ tự/độ nhiều series tùy chế độ |
| **Palette ổn định theo tên** khi hỗ trợ | Cùng series name có xu hướng giữ màu | Tên đổi sau query/transform có thể đổi màu; không thay thế override cố định |
| **Palette theo thứ tự series** khi hỗ trợ | Series thứ nhất, thứ hai… nhận các màu khác nhau | Thêm/xóa/sắp xếp series có thể làm màu dịch chuyển |
| **Palette theo giá trị** | Màu biểu diễn độ lớn/mức dữ liệu | Cần xác định phạm vi và hướng tốt/xấu |
| **From thresholds** | Lấy màu từ các ngưỡng được cấu hình | Thresholds phải đúng unit và giá trị sau transformations |

### 4.1. Màu theo danh tính phục vụ so sánh, không gợi trạng thái

Ví dụ Time series hiển thị RPS của các services:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment|catalog"
    }[5m]
  )
)
```

Khi có ba series, một palette phân biệt chúng bằng ba màu giúp người xem theo dõi các đường. Đường checkout màu lam hay màu tím không phải vấn đề vận hành; **giá trị requests/s, đơn vị và thời điểm biến động** mới là dữ liệu.

Để người trực ca nhớ nhanh, có thể thống nhất:

| Series | Màu nhận diện gợi ý | Mục đích |
| --- | --- | --- |
| `checkout` | Lam | Giữ nhận diện checkout trên các panel liên quan |
| `payment` | Tím | Nhận diện dependency payment |
| `catalog` | Xanh ngọc | Nhận diện catalog |

Màu trong bảng là **quy ước nội bộ minh họa**, không phải màu mặc định của Grafana và không có nghĩa lam tốt hơn tím.

### 4.2. Vì sao màu tự chọn có thể không ổn định?

Giả sử dashboard ban đầu trả `checkout, payment, catalog` theo thứ tự này. Sau một deploy, `payment` mất dữ liệu và query chỉ trả `checkout, catalog`; hoặc transformation sắp lại fields. Nếu palette phân màu **theo thứ tự series**, màu của `catalog` có thể đổi.

Nếu một số đường cần nhận diện cố định qua nhiều bảng điều khiển hoặc ca trực, hãy:

1. Giữ **display name/series name ổn định**, gồm đủ nhãn phân biệt.
2. Chọn palette theo tên nếu bản Grafana hỗ trợ và yêu cầu ổn định phù hợp.
3. Với các series quan trọng, dùng **Field overrides** để gán màu trực tiếp.
4. Thử khi thêm/bỏ một series hoặc khi thứ tự kết quả thay đổi.
5. Ghi chú trong quy ước dashboard, không phó mặc cho việc người xem nhớ màu.

### 4.3. Single color nên dùng ở đâu?

Một panel chỉ có một series RPS hoặc một Stat không biểu thị ngưỡng có thể dùng **Single color** để giữ ngôn ngữ thị giác gọn. Nhưng nếu người trực ca muốn giá trị tự đổi màu theo mức độ bất thường, single color có thể che ý nghĩa thresholds nếu áp không đúng cách.

Một **đường cố định màu** và một **đường đổi màu theo thresholds** có tác dụng khác nhau. Cần chọn theo mục đích: phân biệt **đối tượng** hay biểu diễn **mức độ**.

## 5. Bảng màu theo độ lớn giá trị: sequential và diverging

Khi màu mã hóa **một đại lượng liên tục**, hãy chọn dải màu theo ý nghĩa của thang đo.

### 5.1. Sequential: một chiều từ thấp đến cao

Một sequential palette thay đổi sắc độ hoặc màu theo một chiều tăng. Phù hợp khi số đo có ý nghĩa **độ lớn**: số lần lỗi, số request, độ trễ, dung lượng.

Nhưng không có quy tắc rằng “càng cao càng xấu”:

- **Error rate cao:** thường bất lợi.
- **Latency cao:** thường bất lợi.
- **CPU utilization cao:** có thể là tín hiệu cần xem xét, không tự chứng minh lỗi.
- **Cache hit rate cao:** thường có lợi.
- **Throughput cao:** có thể là thành công hoặc dấu hiệu quá tải tùy bối cảnh.

Vì vậy, palette “xanh khi thấp, đỏ khi cao” chỉ đúng với đại lượng có **hướng cảnh báo được định nghĩa**.

### 5.2. Diverging: có mốc trung tâm có ý nghĩa

Diverging palette có hai nhánh thể hiện sai lệch về hai phía một mốc, thường là **0**, một mục tiêu hoặc baseline. Phù hợp cho:

- Sai lệch phần trăm so với baseline: âm và dương.
- Chênh lệch thời gian giữa hai nhóm.
- Sai khác lưu lượng so với dự kiến.

Ví dụ biểu thức tính **độ lệch RPS so với baseline** có thể trả -20%, 0%, +20%. Ở đây 0 là mốc cân bằng; hai phía có thể có ý nghĩa khác nhau.

**Chú ý:** Nếu dùng palette có hai cực nhưng không ghi mốc trung tâm, người xem có thể tưởng cả hai cực đều nguy hiểm hoặc cả hai đều là lỗi. Với dữ liệu có tính mùa vụ, một sai lệch âm chưa chắc tệ hơn sai lệch dương. Hãy giải thích câu hỏi trước khi chọn hai màu đối lập.

### 5.3. Phạm vi của palette và ngoại lệ

Một thang màu chạy từ 0 đến 100 sẽ phân bố màu khác thang tự co giãn từ 0 đến 4. Nếu heatmap hoặc gauge dựa vào **giá trị tự động lớn nhất/nhỏ nhất trong thời gian hiện tại**, cùng một sắc đỏ trên hai ảnh có thể đại diện cho hai mức số khác nhau.

Khi cần **so sánh các panel hoặc các ngày**, cân nhắc cố định phạm vi hợp lý và ghi unit/legend. Nhưng đừng cố định Max thấp hơn đỉnh thật làm che dữ liệu ngoài khoảng. **Soft bounds** ở những visualization hỗ trợ có thể giúp giữ tham chiếu mà vẫn quan sát được giá trị vượt mức.

### 5.4. Heatmap và bảng màu chuyên biệt

Trong Heatmap, màu thường mã hóa số mẫu/mật độ trong bin thay vì một giá trị latency cụ thể. Nếu đang trực quan hóa histogram latency, cần phân biệt:

- **Trục thời gian**: khi số liệu được đo.
- **Trục bucket/giá trị**: khoảng latency.
- **Màu**: số lượng/tần suất hoặc đại lượng mà panel được cấu hình để mã hóa.

Một ô màu đỏ ở bucket 500 ms không tự có nghĩa “latency bằng 500 ms là lỗi”. Nó có thể là bucket có **mật độ lớn nhất** theo scale. Luôn kiểm tra color legend và cách data source/transformations tạo bins.

## 6. Thresholds: gán màu theo các mốc số có ý nghĩa

**Thresholds** chia một miền giá trị số thành những mức màu. Chúng hữu ích khi có quy tắc vận hành như “tỷ lệ HTTP 5xx vượt 1% thì cần chú ý; từ 3% trở lên thì nghiêm trọng”.

### 6.1. Ví dụ tỷ lệ lỗi HTTP 5xx

Giả sử Prometheus có counter `http_requests_total` và labels `service`, `environment`, `status`. Query trả phần trăm thang **0–100**:

```promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Đặt unit **Percent (0–100)** và thresholds minh họa:

| Khoảng giá trị | Nhãn nghiệp vụ đề xuất | Màu |
| --- | --- | --- |
| Từ 0% đến dưới 1% | Theo dõi bình thường trong lab | Xanh |
| Từ 1% đến dưới 3% | Cần chú ý | Cam |
| Từ 3% trở lên | Nghiêm trọng | Đỏ |

Những ngưỡng này **chỉ dành cho bài tập**, không phải SLO mặc định. Một hệ thống có error budget và quy mô khác có thể dùng quy tắc hoàn toàn khác.

### 6.2. Cấu hình trong Grafana

Ở panel có hỗ trợ thresholds:

1. Mở panel editor, chọn field chứa HTTP 5xx percent.
2. Chọn **Unit = Percent (0–100)** để giá trị 2.5 được đọc là 2,5%.
3. Tìm **Thresholds** trong Standard options hoặc field configuration phù hợp.
4. Chọn **mode Absolute** nếu muốn ngưỡng số cố định theo đơn vị query.
5. Đặt màu nền/base ở khoảng dưới ngưỡng đầu tiên, thêm mốc 1 và 3 với các màu đã chọn.
6. Chọn **Color scheme = From thresholds** hoặc cơ chế sử dụng ngưỡng của visualization, nếu cần màu thực sự theo threshold.
7. Chọn cách hiển thị màu **value, background, gauge fill, line/points** theo khả năng của panel.
8. Kiểm tra bằng các giá trị 0.5, 1.0, 2.5, 3.0, 4.0 trên dữ liệu kiểm thử hoặc giá trị thực có sẵn.

**Điểm biên:** Cần xác minh ô/thang thực tế tại giá trị **đúng bằng ngưỡng**; thiết lập thresholds của Grafana thường biểu diễn các bước bắt đầu từ mốc, nhưng không suy diễn hành vi của một plugin khác hoặc mapping chồng lấp từ tên menu.

### 6.3. Giá trị fraction 0–1 phải dùng mốc khác

Nếu query **không nhân 100**, giá trị `0.025` biểu diễn 2,5%. Khi đó:

| Query trả về | Unit | Threshold 1% | Threshold 3% |
| --- | --- | ---: | ---: |
| `0.025` | Percent (0.0–1.0) | `0.01` | `0.03` |
| `2.5` | Percent (0–100) | `1` | `3` |

Đặt ngưỡng 3 lên field có giá trị trong khoảng 0–1 có thể khiến **mức đỏ không bao giờ xuất hiện**, nhưng Grafana sẽ không tự biết người thiết kế đã nhầm thang. Đây là lỗi cần chặn bằng review và bài kiểm tra có số cụ thể.

### 6.4. Threshold percentage của miền giá trị không phải tỷ lệ phần trăm nguồn

Một số visualization/phiên bản có **Threshold mode = Percentage** (theo phạm vi Min/Max). Đây là phần trăm **vị trí trong miền giá trị hiển thị**, không phải “error ratio là bao nhiêu phần trăm”.

Ví dụ Gauge có Min=0, Max=200. Threshold 80% của miền tương đương giá trị 160. Nếu đổi Max=500, cùng 80% tương đương 400. Với mục tiêu nghiệp vụ cố định như latency trên 750 ms phải cảnh báo, thường chọn **Absolute** thay vì một tỷ lệ của range động, trừ khi thật sự có chủ đích đo “phần trăm công suất”.

### 6.5. Threshold có màu nhưng không thay alert rule

Color scheme từ thresholds chỉ giúp người xem **nhận diện** mức độ. Nó **không tự tạo Grafana Alerting rule**, lịch đánh giá, No Data/Error policy hay kênh gửi cảnh báo. Nếu mục đích là gọi người trực lúc 3% lỗi, cần cấu hình và kiểm thử Alerting riêng.

## 7. Value mappings: tô màu theo chuỗi hoặc mã trạng thái

Khi nguồn trả những trạng thái như `"HEALTHY"`, `"DEGRADED"` và `"DOWN"`, một **thang màu liên tục** không có nghĩa. Ở đây, **Value mappings** là công cụ thích hợp để ánh xạ giá trị gốc thành **display text** và, khi được visualization hỗ trợ, **màu**.

Những kiểu mapping thường có trong Grafana gồm:

| Kiểu | Tác dụng | Ví dụ |
| --- | --- | --- |
| **Value** | Khớp một giá trị cụ thể | `"healthy"` → “Bình thường” |
| **Range** | Khớp một khoảng giá trị số | `500–599` → “HTTP 5xx” nếu dữ liệu là numeric |
| **Regex** | Khớp chuỗi theo biểu thức chính quy | `^timeout:.*` → “Timeout” |
| **Special** | Khớp null, NaN hoặc các trường hợp đặc biệt mà phiên bản hỗ trợ | Null → “Không có dữ liệu” |

Tên mục và kiểu “special value” có thể khác theo phiên bản Grafana/visualization; hãy xem lựa chọn thực tế trong editor. Không giả định mọi nguồn trả giá trị missing theo cùng một dạng.

### 7.1. Mapping chuỗi trạng thái ứng dụng

Giả sử một data source đã trả field `health_state` theo hợp đồng của ứng dụng:

| Giá trị nguồn | Display text | Màu gợi ý | Ý nghĩa |
| --- | --- | --- | --- |
| `healthy` | Bình thường | Xanh | Kiểm tra ứng dụng đạt |
| `degraded` | Suy giảm | Cam | Một hoặc nhiều phép kiểm tra suy giảm |
| `down` | Gián đoạn | Đỏ | Kiểm tra quan trọng thất bại |
| `unknown` | Chưa rõ | Xám | Không đủ bằng chứng |
| Null | Thiếu dữ liệu | Trung tính | Không có giá trị để phân loại |

**Không suy ra những giá trị này từ metric `up` của Prometheus**. `up=1` thông thường nghĩa là scrape thành công, không phải ứng dụng được kiểm tra toàn diện và “healthy”.

Thiết lập:

1. Chọn đúng field `health_state`.
2. Trong Value mappings, thêm các cặp **raw value → display text/color**.
3. Chọn cách trình bày hỗ trợ màu: ví dụ **Colored text/background** trong Table, hoặc cơ chế màu của Stat/Status history.
4. Kiểm tra cả các giá trị không nằm trong danh sách, viết khác chữ hoa/thường và null.
5. Ghi chú hợp đồng trạng thái để người xem biết “degraded” được xác định bằng phép đo nào.

### 7.2. Khi cùng trạng thái có nhiều dạng chuỗi

Log pipeline có thể xuất `ERROR`, `Error`, `error`, hoặc `err`; regex mapping giúp phân loại theo quy tắc rõ.

Ví dụ các regex **minh họa**:

| Pattern | Các giá trị muốn khớp | Hiển thị |
| --- | --- | --- |
| `(?i)^error$` | error, Error, ERROR | Error |
| `(?i)^(warn|warning)$` | warn, WARN, warning | Warning |
| `(?i)^info$` | info, INFO | Info |
| `(?i)^(ok|healthy)$` | ok, healthy | OK |

Lưu ý:

- Dấu `^` và `$` ràng buộc **toàn bộ chuỗi**, giảm việc khớp nhầm `not_error` thành `error`.
- `(?i)` biểu diễn không phân biệt chữ hoa/thường trong một số cú pháp regex; cần thử trong phiên bản và ngữ cảnh regex được hỗ trợ.
- Khi dữ liệu phức tạp, **chuẩn hóa field tại nguồn hoặc bằng transformation** đáng tin cậy hơn việc xây quá nhiều regex không kiểm soát.
- Nếu các mapping chồng lấp, hãy kiểm tra thứ tự/quy tắc ưu tiên được hệ thống áp dụng; tránh để một value có thể được hiểu thành hai trạng thái.

### 7.3. Mapping numeric code vẫn là mapping trạng thái

Một số nguồn trả mã `0/1/2` với ý nghĩa rời rạc:

| Giá trị | Ý nghĩa giả định | Màu |
| ---: | --- | --- |
| 0 | DOWN | Đỏ |
| 1 | HEALTHY | Xanh |
| 2 | DEGRADED | Cam |

**Không dùng palette numeric tuần tự** chỉ vì mã là số. Mã 2 không nhất thiết là mức “tốt gấp đôi 1”; thứ tự mã là hợp đồng của ứng dụng, không phải đại lượng liên tục. Với trạng thái rời rạc, map từng code theo semantic.

Đặc biệt, nếu field là `up` từ Prometheus, mapping đúng thường phải là:

- `0` → **Scrape failed**.
- `1` → **Scrape OK**.
- Không có dữ liệu → **Unknown/No data**, không mặc định là 0 hoặc 1.

## 8. Value mapping cho HTTP status: tránh cách tô màu quá đơn giản

Một request trả 200, 404 hay 503 mang ý nghĩa khác nhau. Có thể thiết kế các nhóm màu, nhưng **một dòng HTTP 5xx không đủ để khẳng định toàn bộ service đã down**.

| HTTP status | Nhóm | Gợi ý hiển thị | Giới hạn kết luận |
| --- | --- | --- | --- |
| 2xx | HTTP thành công | Xanh hoặc trung tính | Không bảo đảm giao dịch nghiệp vụ end-to-end thành công |
| 3xx | Redirect | Lam/trung tính | Chuyển hướng có thể là hành vi hợp lệ |
| 4xx | Lỗi phía client theo phân loại HTTP | Cam hoặc màu riêng | Nhiều 4xx là phản hồi được kỳ vọng |
| 5xx | Lỗi server/proxy | Đỏ | Cần xem tỷ lệ/số lượng, không suy ra mọi request lỗi |
| Null | Chưa có status | Xám/Unknown | Thiếu dữ liệu |

Ví dụ Table có field `status_code` dạng number. Có thể dùng **Range mappings** để gắn nhóm 200–299, 300–399, 400–499, 500–599, hoặc tạo một field `status_class` được xác định tại nguồn. Nếu field gốc là chuỗi `"503"`, kiểm tra **kiểu dữ liệu**; range numeric có thể không áp như mong đợi nếu không chuyển field phù hợp.

**Cảnh báo về thứ tự và biên:** Một số panel cho phép ngưỡng màu theo số (thresholds) thay vì range mappings. Nếu có đồng thời mappings và thresholds, kiểm tra ô 399, 400, 499, 500 và null để chắc rằng quy tắc cuối cùng đúng.

## 9. Gán màu theo field và series bằng Field overrides

**Field overrides** cho phép chọn một hoặc một nhóm fields để thiết lập màu riêng mà không thay toàn bộ panel. Nó đặc biệt quan trọng khi palette tự động bị đổi màu sau khi query/labels thay đổi.

### 9.1. Các matcher thông dụng

Một số lựa chọn matcher theo phiên bản Grafana gồm:

- **Fields with name**: khớp một field có tên xác định.
- **Fields with name matching regex**: khớp một nhóm fields theo regex.
- **Fields returned by query**: khớp fields thuộc truy vấn có Ref ID như A hoặc B, khi hỗ trợ.
- **Fields with type**: phân loại theo kiểu number/string/time khi cần.

Dùng matcher hẹp nhất đáp ứng nhu cầu; regex quá rộng có thể vô tình đổi màu nhiều series ngoài ý muốn.

### 9.2. Ví dụ giữ màu service ổn định

Giả sử query A trả `checkout`, `payment`, `catalog` như các series. Trong panel Time series:

1. Mở **Edit panel → Overrides**.
2. Thêm rule khớp field `checkout` (hoặc display name/labels phù hợp).
3. Đặt **Color → Fixed color** màu nhận diện checkout.
4. Thêm overrides khác cho `payment` và `catalog`.
5. Thử thêm một service mới, hoặc ẩn một series, rồi kiểm tra ba màu quan trọng vẫn đúng.
6. Reload sau khi Save, kiểm tra cả phiên bản trên dashboard khác nếu có cùng quy ước.

Nếu display name gồm labels động như `checkout-prod-eu`, matcher theo tên cố định có thể không khớp. Khi dùng regex, cần bảo đảm tên không chồng lấp giữa production/staging. Có thể dùng một tên hiển thị đã chuẩn hóa hoặc matcher theo query/field phù hợp.

### 9.3. Overrides theo Unit, Thresholds và Color scheme

Ngoài màu, một override có thể đặt **Unit, Thresholds, Decimals, Display name** hoặc tùy chọn visualization riêng. Ví dụ một panel có A=RPS và B=latency:

| Field/query | Unit | Màu theo danh tính? | Màu theo ngưỡng? |
| --- | --- | --- | --- |
| Checkout RPS | requests/s | Có, khi cần so services | Không mặc định “cao là xấu” |
| Checkout p95 | seconds | Có thể dùng màu cố định | Hữu ích nếu muốn đánh dấu ngưỡng SLO |
| Error ratio | Percent 0–1 hoặc 0–100 tùy query | Không cần nếu chỉ một field | Có, theo tỷ lệ đã xác minh |

Với những đại lượng khác đơn vị, thường nên tách thành **các panel riêng** để người xem không bị nhầm hai trục hoặc palette khác nghĩa. Nếu cố dùng một panel, cần field overrides tách unit/trục và giải thích màu nào là danh tính, màu nào là mức độ.

### 9.4. Lưu ý khi overrides chồng lấp

Một field có thể khớp nhiều overrides, ví dụ regex `.*checkout.*` và rule theo query A. Đừng giả định vô điều kiện một rule luôn thắng ở mọi phiên bản và plugin. Hãy đọc trạng thái cuối trong panel editor/preview hoặc kiểm thử bằng giá trị đã biết; loại bớt overrides trùng ý nghĩa.

## 10. Chọn màu theo giá trị cho từng loại panel

Cùng một Value mapping hay threshold có thể được panel dùng khác nhau. Trước khi chuẩn hóa màu trên dashboard, phải xác minh **visualization có tiêu thụ cấu hình màu đó không**.

| Visualization | Mục đích màu phổ biến | Bẫy cần tránh |
| --- | --- | --- |
| **Time series** | Màu đường/điểm theo series, có thể có hiển thị threshold | Tưởng màu đường thay đổi có nghĩa toàn bộ dòng trạng thái |
| **Stat** | Màu chữ/nền của giá trị đã reduce | Không biết reduction là Last, Mean hay Max |
| **Gauge / Bar gauge** | Màu fill và các vùng threshold | Chọn sai Min/Max hoặc percent scale |
| **Table** | Colored text, colored background, badges/cell types phù hợp | Chỉ mapping nhưng cell type không hiển thị màu |
| **Status history** | Màu các mẫu trạng thái tại từng thời điểm | Tưởng hai ô liên tiếp chứng minh trạng thái liên tục |
| **State timeline** | Màu các đoạn mang trạng thái | Suy duration chính xác dù đầu vào rời rạc |
| **Heatmap** | Màu đại diện giá trị/mật độ của ô | Đọc nhầm màu mật độ thành độ trễ/độ nghiêm trọng |
| **Logs/Trace views** | Màu theo severity, duration, span hoặc theme tùy giao diện | Cho rằng có thể tùy biến giống hệt Table/Stat |

### 10.1. Stat: màu của phép giảm nào?

Giả sử p95 latency có các điểm trong một giờ: `0.3`, `1.2`, `0.4` giây. Với threshold đỏ bắt đầu ở `1.0 s`:

- **Calculate = Last not null:** Stat hiện `0.4 s` → có thể không đỏ.
- **Calculate = Max:** Stat hiện `1.2 s` → đỏ.

Hai kết quả không mâu thuẫn. Chúng trả lời hai câu hỏi khác nhau: *hiện tại gần nhất* và *đỉnh quan sát trong khung*. Tiêu đề nên ghi **“p95 hiện tại”** hoặc **“Đỉnh p95 — 1 giờ”** tương ứng; không để màu đỏ/xanh tự kể câu chuyện sai.

### 10.2. Table: mapping chưa đủ nếu cell không dùng màu

Nếu cột `health_state` đã map `"down"` sang “Gián đoạn” màu đỏ, nhưng Table đang dùng kiểu hiển thị plain text, người xem có thể chỉ thấy chữ mà **không thấy nền/màu**.

Quy trình:

1. Chọn đúng field trong **Overrides**.
2. Cấu hình Value mappings.
3. Chọn **Cell type = Colored text** hoặc **Colored background** nếu phiên bản hỗ trợ.
4. Kiểm tra ở ít nhất ba giá trị `healthy`, `degraded`, `down` và một giá trị không xác định.
5. Xác minh giá trị gốc vẫn có thể xem qua Explore/Inspect.

### 10.3. Status history: màu phải khớp trạng thái nguồn

Với metric `up`:

```promql
up{job="checkout", environment="prod"}
```

Các ô 0/1 nên map thành **Scrape failed/Scrape OK**. Nếu ánh xạ ngược, panel trông đẹp nhưng thông điệp vận hành sai. Đồng thời, `No data` hoặc target biến mất khỏi query không tự tương đương giá trị 0. Nếu không có series để hiển thị, mapping “null → Unknown” không luôn đủ để tạo một ô “Unknown” — có thể cần truy vấn/nguồn trạng thái dự kiến của target theo thiết kế riêng.

### 10.4. Gauge: ngưỡng tuyệt đối và trục phải thống nhất

Giả sử Gauge theo dõi CPU fraction `0.75`. Chọn Percent (0.0–1.0) và Min=0, Max=1 nếu query dùng thang 0–1. Nếu lại đặt threshold ở `80`, nó sẽ không khớp mức 80% mong muốn. Mốc đúng là `0.8`, hoặc phải chuyển dữ liệu sang 0–100 nhất quán.

## 11. Dữ liệu thiếu, giá trị cũ và trạng thái không xác định

Một hệ thống quan sát phải phân biệt được ít nhất bốn tình huống:

| Tình huống | Ý nghĩa | Cách gán màu nên cân nhắc |
| --- | --- | --- |
| **Giá trị 0 hợp lệ** | Có phép đo và kết quả bằng 0 | Theo định nghĩa metric; có thể tốt hoặc xấu |
| **Null trong field** | Có cấu trúc dữ liệu nhưng thiếu giá trị ở vị trí đó | Unknown/không có dữ liệu |
| **No data / không có series** | Query không trả series/field phù hợp | Thông điệp No data; không tự tô xanh |
| **Giá trị cuối đã cũ** | Có số nhưng telemetry không còn cập nhật | Đánh dấu stale theo phép đo độ tươi hoặc panel riêng |

### 11.1. Không map missing thành Healthy

Giả sử ứng dụng có trạng thái:

```text
healthy  -> xanh
degraded -> cam
down     -> đỏ
unknown  -> xám
```

Đây là mapping hợp lý **chỉ khi `unknown` thực sự đại diện việc không xác định**. Nếu data source query lỗi 403 hoặc timeout, không chắc visualization còn nhận field để áp mapping. Cần xử lý và theo dõi **lỗi truy vấn** riêng, không ẩn bằng màu.

### 11.2. Last not null có thể giữ màu cũ

Nếu Stat dùng `Last not null` lấy giá trị `healthy` cách đây 30 phút dù hiện tại nguồn không gửi dữ liệu, panel có thể vẫn hiện xanh. Điều này khác với “healthy ở hiện tại”.

Có thể bổ sung một **metric độ tươi** hoặc panel trạng thái nguồn thu thập. Với Prometheus, `up` đo trạng thái scrape của target tại các lần đánh giá, nhưng không phải lúc nào cũng phản ánh mọi trường hợp target biến mất khỏi service discovery. Cần xét dữ liệu dự kiến, labels và cách hệ thống quản lý targets.

### 11.3. Không dùng màu để suy luận giá trị ngoài phạm vi

Một query error ratio có thể trả NaN/Inf do mẫu số 0, hoặc trả giá trị vượt 100% nếu định nghĩa tử/mẫu không khớp. Không nên chỉ ép Gauge Max=100 làm người dùng tưởng dữ liệu đã được kiểm chứng. Sửa truy vấn, mẫu số và chính sách xử lý giá trị không hợp lệ trước.

## 12. Màu sắc cho metrics Prometheus: ba tình huống minh họa

### 12.1. RPS theo service — màu theo series

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Mục tiêu: phân biệt các services. Dùng palette theo series hoặc overrides cho những services quan trọng. **Không mặc định** đường có RPS cao là nguy hiểm và phải đỏ.

Macro `$__rate_interval` giúp Grafana chọn khoảng tính rate trong những hoàn cảnh Prometheus hỗ trợ; nó không thay thế hiểu biết về time range và step. Khi query trả nhiều series và thay đổi labels, kiểm tra color matcher có còn khớp.

### 12.2. HTTP 5xx (%) — màu theo thresholds

```promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Mục tiêu: đánh giá mức độ lỗi. Chọn Unit Percent (0–100) và thresholds thử nghiệm `1` và `3`. Màu đỏ có nghĩa giá trị **tỷ lệ lỗi đã vượt/đạt vùng ngưỡng được cấu hình**, không phải kết luận nguyên nhân sự cố.

Nếu không có traffic hoặc không có series 5xx, query có thể thiếu kết quả. Không dùng màu “xanh” mặc định cho `No data` mà chưa xác minh.

### 12.3. p95 latency — màu theo thời lượng thực

Với classic histogram từ một metric giả định:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="prod"
      }[5m]
    )
  )
)
```

Nguồn trả **giây**. Threshold minh họa là `0.5 s` (cần chú ý) và `1.0 s` (nghiêm trọng), nên đặt đúng đơn vị.

Nếu đổi query sang `1000 * histogram_quantile(...)` để dùng milliseconds, phải đổi thresholds tương ứng thành **500 và 1.000 ms**. Đổi Unit hiển thị không tự sửa mọi quyết định ở các lớp query/thresholds.

## 13. Màu cho chuỗi từ Loki: severity, message và định dạng trường

Loki có thể lưu logs JSON với field `level`:

```json
{
  "timestamp": "2026-12-08T07:05:42.100Z",
  "service": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Đây là **log giả định** để học thiết kế, không phải sự kiện thật.

### 13.1. Lọc và parse trong Explore

Ví dụ LogQL:

```logql
{service="checkout", environment="prod"}
  | json
  | level=~"(?i)error|warn|warning|info"
```

Truy vấn này minh họa parse JSON rồi lọc theo giá trị `level`. Trong môi trường thật, cần xác minh LogQL version, cấu trúc log và tên field. Nếu có `debug`, `fatal` hoặc giá trị level rỗng, chúng sẽ bị loại bởi bộ lọc trên; không được kết luận không có logs loại đó mà không xem selector gốc.

### 13.2. Hiển thị Table theo severity

Trong Table panel:

1. Trích các fields `time`, `service`, `level`, `message`, `trace_id` nếu pipeline và plugin hỗ trợ.
2. Giữ `level` như string, cấu hình Value mappings (Value hoặc Regex).
3. Màu gợi ý: `error` đỏ, `warn` cam, `info` xanh lam/trung tính, `debug` xám.
4. Chọn Colored text/Colored background cho đúng field.
5. Với log messages dài, dùng wrap/text view/Explore; không làm cả hàng thành một màu đỏ khiến mất khả năng đọc.
6. Nếu `trace_id` có thật, thêm data link tới Tempo; link phải dùng **raw ID đầy đủ** và kiểm tra quyền.

**Không đồng nhất số log `level=error` với số HTTP requests 5xx.** Một request có thể tạo nhiều log, và log “error” có thể là lỗi phụ đã được xử lý. Màu đỏ cho một dòng log không tự định lượng tác động tới người dùng.

### 13.3. Logs visualization và Table không nhất thiết dùng cùng quy tắc

Grafana Logs/Explore có các hành vi hiển thị severity riêng tùy version/source; chúng không nhất thiết dùng đầy đủ Value mappings của Table. Khi cần bảng trạng thái tùy chỉnh, hãy kiểm tra **cell type và field options thực tế**, thay vì cho rằng một mapping sẽ áp đồng nhất lên mọi loại log visualization.

## 14. Màu trong luồng metrics → logs → traces

Màu là **gợi ý điều tra**, nhưng bằng chứng phải được truy vấn ở nguồn đúng. Ví dụ:

```mermaid
flowchart LR
  A["Stat: HTTP 5xx = 3.5%<br/>Đỏ do threshold"] --> B["Explore Prometheus<br/>Đúng time range và labels"]
  B --> C["Loki: log level=error<br/>Đỏ do value mapping"]
  C --> D["Tempo: trace_id<br/>Xem spans và duration"]
  D --> E["Ghi chú sự cố<br/>Quan sát và giả thuyết"]
```

Không phải hai ô đỏ có cùng nguyên nhân:

- Stat đỏ theo **tỷ lệ lỗi trên tập requests**.
- Một log đỏ theo **severity do ứng dụng/log pipeline gán**.
- Một span Tempo có đánh dấu lỗi theo **span status hoặc thông tin tracing**.
- Một đường Time series đỏ có thể chỉ là **màu nhận diện series**.

Khi click từ một panel sang Explore hoặc Tempo, cần giữ đúng **service, environment, timestamp/time range, trace ID**. Time shift ở panel hoặc timezone có thể làm liên kết mở sai giai đoạn nếu chỉ truyền time picker chung.

Nếu người đọc kết luận “cả ba đỏ nên payment là nguyên nhân gốc”, họ đang nhầm sự tương quan thị giác với bằng chứng nhân quả. Hãy kiểm tra các dấu vết, tần suất và điều kiện nguồn.

## 15. Khả năng tiếp cận và chuẩn hóa bảng màu xuyên dashboard

Một bảng màu tốt không chỉ dành cho người xem ở laptop của tác giả dashboard.

### 15.1. Không chỉ dùng màu để truyền trạng thái

Ví dụ nếu hai mức cảnh báo chỉ khác đỏ và xanh, người xem khó phân biệt màu hoặc xem ảnh đen trắng có thể không nhận ra. Nên có:

- **Display text:** “Scrape OK”, “Scrape failed”, “Unknown”.
- **Giá trị số:** error rate 3,5%, latency 1,2 s.
- **Legend hoặc tooltip:** ghi rõ ngữ nghĩa màu.
- **Ngưỡng/đường tham chiếu:** trong biểu đồ số khi cần.
- **Kiểu marker hoặc icon** nếu panel hỗ trợ và có ích.
- **Độ tương phản:** text trên nền đậm/nhạt phải dễ đọc với theme sáng và tối.

Một panel có nền đỏ đậm và chữ đỏ khác sắc độ nhưng gần độ sáng không giúp người trực ca đọc nhanh. Kiểm tra màu trong chế độ theme và môi trường hiển thị mà nhóm thật sự dùng.

### 15.2. Giữ màu có quy ước nhất quán

Tạo bảng quy ước ở mức nhóm:

| Ý nghĩa | Cách dùng màu đề xuất | Không nên hiểu thành |
| --- | --- | --- |
| HEALTHY/OK đã xác minh | Xanh + nhãn | Bất kỳ giá trị xanh nào đều là “OK” |
| DEGRADED/WARNING | Cam + nhãn | Mọi giá trị trung bình đều là warning |
| DOWN/CRITICAL đã xác minh | Đỏ + nhãn | Mọi đường series màu đỏ đều lỗi |
| UNKNOWN/NO DATA | Xám/trung tính + nhãn | Unknown là lỗi giống DOWN |
| Danh tính service | Palette riêng, không mang nghĩa tốt/xấu | Checkout màu lam là an toàn |

Chọn vài màu nhận diện ổn định cho services quan trọng bằng overrides; tránh cố tạo bảng màu cố định cho hàng nghìn instances mà chỉ đổi một ký tự trong tên.

### 15.3. Chuẩn hóa quy tắc theo **ngữ nghĩa**, không chỉ màu hex

Dùng cùng màu đỏ nhưng một panel threshold là **1% lỗi**, panel khác threshold là **10% lỗi** có thể khiến người xem tin hai trường hợp đều ở mức nghiêm trọng tương đương. Khi chuẩn hóa, cần công bố:

- Tên đại lượng và unit.
- Định nghĩa cửa sổ tính: 5 phút, 1 giờ, số hiện tại, đỉnh…
- Các thresholds có nguồn từ SLO/chính sách nào.
- Cách xử lý null/No data/stale.
- Phạm vi lọc: service, environment, route.
- Việc sử dụng màu để nhận diện series hay mức độ.

Đây là cách tránh “dashboard đẹp nhưng người trực ca không ra cùng kết luận”.

## 16. Thực hành A: tạo Stat tỷ lệ lỗi có thresholds đúng đơn vị

**Mục tiêu:** từ một metric thực, tạo Stat có màu theo ngưỡng 1% và 3%, kiểm chứng bằng các con số đã biết.

**Giả định môi trường:** Grafana có Prometheus data source và counter `http_requests_total` với labels `service`, `environment`, `status`. Nếu lab không có metric hoặc nhãn này, thay bằng metric thực sau khi kiểm tra trong Explore; không bịa kết quả.

### Bước 1 — Xác minh query và đơn vị

Mở Explore → Prometheus production → chọn một khoảng có dữ liệu. Chạy query 5xx percent ở mục 12.2. Kiểm tra:

- Query có trả một series hợp lệ không?
- Tử số và mẫu số có cùng phạm vi service/environment không?
- Mẫu số có traffic không?
- Trả về 0–100 hay 0–1?
- Có thiếu data hoặc NaN không?

### Bước 2 — Tạo Stat panel

Tạo panel Stat, dùng cùng query. Đặt title **Checkout — HTTP 5xx (%)**, unit **Percent (0–100)**. Với range query, chọn calculation có ý nghĩa, ví dụ **Last not null** cho mức gần cuối hoặc **Max** cho mức đỉnh; **ghi rõ lựa chọn** trong title/description.

Nếu cần giá trị tại một thời điểm, có thể dùng Instant query phù hợp. Đừng dùng Mean của các tỷ lệ theo các nhóm có traffic khác nhau để gọi là tỷ lệ toàn hệ thống.

### Bước 3 — Cấu hình màu

Chọn thresholds Absolute:

| Mốc | Màu | Nhãn mục tiêu |
| --- | --- | --- |
| Base/dưới 1 | Xanh | Bình thường theo quy ước lab |
| Từ 1 | Cam | Warning |
| Từ 3 | Đỏ | Critical |

Trong Standard options/Color scheme, chọn **From thresholds** hoặc cách dùng thresholds được Stat hỗ trợ; chọn màu cho value/background khi cần.

### Bước 4 — Kiểm thử bằng các giá trị biên

Sử dụng nguồn dữ liệu thử hoặc kết quả được kiểm chứng trong lab để đối chiếu các tình huống:

| Raw percent | Màu kỳ vọng | Lưu ý |
| ---: | --- | --- |
| 0.0 | Xanh | Khi có đo thật và mẫu số hợp lệ |
| 0.9 | Xanh | Dưới 1 |
| 1.0 | Cam | Đúng mốc 1, kiểm tra hành vi panel |
| 2.9 | Cam | Dưới 3 |
| 3.0 | Đỏ | Đúng mốc 3 |
| 4.0 | Đỏ | Trên 3 |
| null/NaN/No data | Không kết luận | Không để hiện “OK” do fallback |

Nếu nguồn không có giá trị đủ bao trùm các mốc, có thể kiểm thử bằng **dữ liệu lab giả lập được phép** và ghi rõ đó là simulation; không báo đã đo giá trị thật.

### Bước 5 — Kiểm chứng lại sau Save

Save, reload và xem unit/thresholds/Color scheme còn đúng không. Nếu dashboard được quản lý bằng provisioning, cập nhật file nguồn theo quy trình nhóm. Kiểm thử thêm quyền viewer và time range trong Explore.

**Tiêu chí đạt:** người học giải thích vì sao 0.025 với Unit Percent 0–1 và 2.5 với Percent 0–100 đều có nghĩa 2,5%, nhưng thresholds phải khác nhau.

## 17. Thực hành B: gán màu theo chuỗi cho Table và giữ màu series

**Mục tiêu:** thiết kế hai panel có hai kiểu màu khác nhau nhưng không mâu thuẫn.

### Bước 1 — Tạo Table trạng thái

Từ nguồn lab có `service` và `health_state` hoặc từ Loki JSON có `level`, đưa các fields thành cột. Với dữ liệu minh họa:

| service | health_state | description |
| --- | --- | --- |
| checkout | degraded | Một số giao dịch bị timeout |
| payment | down | Kiểm tra dependency không đạt |
| catalog | healthy | Kiểm tra đạt |
| inventory | unknown | Chưa có đủ dữ liệu |

Đây là bảng dữ liệu **minh họa**, không phải một truy vấn tự động có sẵn.

### Bước 2 — Tạo Value mappings

Cho field `health_state`:

- Value `healthy` → Bình thường, xanh.
- Value `degraded` → Suy giảm, cam.
- Value `down` → Gián đoạn, đỏ.
- Value `unknown` → Chưa rõ, xám.
- Special null nếu hỗ trợ → Thiếu dữ liệu, trung tính.

Chọn Table cell type **Colored text** hoặc **Colored background**. Kiểm tra không tô màu cột `description` nếu chỉ muốn làm nổi trạng thái.

### Bước 3 — Thử biến thể chữ hoa/thường

Thử các giá trị `HEALTHY`, `Healthy`, `healthy` nếu bộ dữ liệu lab cho phép. Nếu exact mapping không khớp biến thể, dùng một trong hai chiến lược:

1. Chuẩn hóa chuỗi tại source/query/transformation, hoặc
2. Dùng regex mapping được kiểm thử, ví dụ `(?i)^healthy$`.

Không viết regex quá rộng khiến `unhealthy` bị nhận nhầm là `healthy`.

### Bước 4 — Tạo Time series traffic theo service

Dùng PromQL ở mục 4.1 hoặc metric RPS thực, chọn palette theo series. Với checkout và payment, tạo overrides chọn màu nhận diện ổn định. Đổi thứ tự/giới hạn series, kiểm tra tên và màu có bị đổi bất ngờ không.

### Bước 5 — Diễn giải sự khác nhau

Trong báo cáo, giải thích:

- Trong **Table**, màu đỏ của `payment=down` nghĩa là **trạng thái do nguồn định nghĩa**.
- Trong **Time series**, màu tím của `payment RPS` chỉ nghĩa đó là **series payment**.
- Không được suy payment khỏe hay lỗi từ màu đường RPS.
- Nếu có query lỗi/No data, không ép một trong hai kiểu thành “xanh”.

### Bước 6 — Kiểm tra điều tra qua Logs/Tempo

Nếu Table dựa trên log có `trace_id`, cấu hình data link tới Tempo và xác minh **ID đầy đủ**, quyền, service/time range ở đích. Nếu không có trace hoặc Tempo, ghi N/A; không dùng màu severity làm bằng chứng giả rằng trace đã có.

### Bước 7 — Lưu và bàn giao

Ghi quy ước màu, mapping, thresholds, data source, dashboard UID và ownership. Nếu có nhiều dashboards cùng module, kiểm tra màu của những services quan trọng thống nhất; nếu không thể bảo đảm với palette tự động, dùng overrides rõ.

**Tiêu chí đạt:** panel Table phân loại trạng thái theo chuỗi đúng ngữ nghĩa, Time series phân biệt services ổn định, và người học giải thích được **hai loại màu không có cùng ý nghĩa**.

## 18. Thực hành C: kiểm thử trường hợp thiếu dữ liệu và cấu hình mâu thuẫn

Đây là phép thử cần thiết trước khi đưa bảng màu vào dashboard trực ca.

### 18.1. Các ca thử

| Ca | Dữ liệu | Kết quả đúng về mặt diễn giải |
| --- | --- | --- |
| **C1** | `up=1` | Scrape OK, không khẳng định ứng dụng khỏe toàn diện |
| **C2** | `up=0` | Scrape failed |
| **C3** | Query không trả series | No data/Unknown, không tự tô xanh |
| **C4** | `health_state="DOWN"` | Khớp mapping/regex đã chuẩn hóa, nếu hợp đồng nguồn có trạng thái đó |
| **C5** | `health_state="unexpected"` | Hiển thị trạng thái chưa được phân loại, không ép thành healthy |
| **C6** | Error ratio `0.025` nhưng unit Percent 0–100 | Phát hiện lỗi thang 100 lần |
| **C7** | Nhiều series cùng matcher regex | Kiểm tra override có áp nhầm đối tượng |
| **C8** | Plugin/panel không hỗ trợ Colored background | Có cách hiển thị khác hoặc dùng visualization phù hợp |
| **C9** | Last not null đã cũ | Không kết luận giá trị hiện tại |
| **C10** | Ngưỡng red bị cấu hình ở đơn vị ms nhưng query trả giây | Sửa cả threshold hoặc query để cùng thang |

### 18.2. Cách kiểm chứng

1. Dùng Explore hoặc Panel inspect để lấy **raw value** và timestamp.
2. Ghi rõ data source/labels và unit trước khi xem màu.
3. Đối chiếu nhãn/threshold với giá trị gốc.
4. Đổi theme hoặc dùng thiết bị hiển thị khác nếu môi trường cho phép để đánh giá độ tương phản.
5. Kiểm tra tình trạng data source lỗi, null và trường hợp một series biến mất.
6. Tải lại dashboard để chắc cấu hình đã được lưu và không bị provisioning ghi đè.

Không cần tạo lỗi production chỉ để thử màu. Dùng dữ liệu giả lập/nguồn test được phê duyệt hoặc chọn lịch sử có dữ liệu phù hợp.

## 19. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Checkout tự đổi màu sau khi thêm service mới | Palette phân màu theo vị trí/thứ tự | Dùng override theo tên/regex đủ ổn định |
| Stat 5xx = 2,5% vẫn xanh dù muốn warning từ 1% | Threshold không được dùng bởi Color scheme, hoặc sai đơn vị | Kiểm tra From thresholds, Unit và mốc |
| Error ratio 0.025 bị đọc thành 0.025% | Unit Percent 0–100 cho field 0–1 | Chọn Percent 0–1 hoặc nhân 100 nhất quán |
| Mọi HTTP status 4xx/5xx đều đỏ | Rule quá rộng hoặc một threshold chung | Tách nhóm 4xx/5xx có ngữ nghĩa |
| String `DOWN` không khớp mapping `down` | Exact mapping phân biệt chuỗi | Chuẩn hóa hoặc regex có ranh giới |
| Mapping regex cho `error` lại khớp `not_error` | Không có anchors | Dùng `^error$` hoặc quy tắc phù hợp |
| Value mapping có màu nhưng Table chỉ hiện chữ thường | Cell type chưa dùng mapping color | Chọn Colored text/background nếu hỗ trợ |
| Null hiển thị xanh như healthy | Mapping special hoặc No value xử lý sai | Tách Unknown; kiểm tra data frame |
| Không có series, panel trống hoàn toàn | Không có field để Value mapping xử lý | Kiểm tra selector, quyền, retention/nguồn |
| Stat xanh nhưng error rate từng tăng rất cao | Calculate = Last trong khi cần Max | Đặt title và phép reduce đúng mục đích |
| Heatmap đỏ bị xem là “lỗi” | Màu biểu diễn mật độ, không phải ngưỡng SLA | Đọc color legend và cách bucket được tính |
| Series có màu nhưng tooltip không có service | Labels bị aggregate hoặc display name làm mất | Giữ nhãn/field names đúng |
| Override không tác dụng sau đổi metric | Matcher theo field name cũ | Kiểm tra data frame sau transformations |
| Hai overrides cùng đổi màu một field | Matcher chồng lấp | Thu hẹp hoặc loại rule trùng, test render |
| Panel hiện khác nhau trên theme sáng/tối | Độ tương phản hoặc palette không phù hợp | Test theme và tăng nhãn/text |
| Nhấn ô đỏ dẫn sang Loki sai thời gian | Data link không giữ time range hiệu lực | Kiểm tra From/To ở trang đích |
| Dashboard đổi màu sau redeploy | Provisioning chưa quản lý cấu hình vừa sửa | Cập nhật nguồn dashboard và reload |
| Viewer thấy No data còn editor thấy số | Quyền datasource/tenant hoặc variables khác | Kiểm tra quyền, source, labels, time range |

## 20. Checklist trước khi công bố quy tắc màu

1. **Mục đích:** màu phân biệt series, mã trạng thái hay mức giá trị số?
2. **Nguồn:** field kiểu string/number đúng không, labels có còn đầy đủ?
3. **Ý nghĩa:** quy tắc “healthy/degraded/down” hoặc ngưỡng SLO có nguồn định nghĩa?
4. **Unit:** thang 0–1/0–100, seconds/milliseconds, bytes/bits đã khớp?
5. **Thresholds:** là Absolute hay Percentage của range? Có đúng mốc biên?
6. **Value mappings:** có xử lý đủ values, ranges, regex và special values cần thiết?
7. **Fallback:** một trạng thái mới/chưa biết sẽ hiển thị gì? Có bị tô xanh vô cớ?
8. **Missing data:** null, No data, query error, stale samples có phân biệt?
9. **Visualization:** kiểu panel/cell có thực sự dùng màu đã chọn không?
10. **Overrides:** matcher khớp đúng fields, không phụ thuộc thứ tự series không ổn định?
11. **Accessibility:** có text/legend/giá trị và contrast đủ tốt ngoài màu?
12. **Độ phân giải:** step/time range và phép reduce có thay đổi số quyết định màu?
13. **So sánh:** màu của cùng đại lượng giữa các dashboards có quy tắc nhất quán?
14. **Drilldown:** links giữ đúng service/environment/time/trace ID?
15. **An toàn:** không lộ secret trong data links, viewer không vượt quyền?
16. **Duy trì:** cấu hình được Save/provisioning và có người sở hữu quy ước?
17. **Kiểm thử:** đã dùng dữ liệu biên, giá trị không khớp và null trước khi chấp nhận?

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Một đường Time series màu đỏ do palette cố định. Có thể kết luận service đang lỗi không?

*Trả lời:* Không. Màu có thể chỉ định danh series. Phải xem metric, unit, ngưỡng và bằng chứng lỗi.

**Câu 2.** Query trả error ratio `0.025`. Muốn warning từ 1% và critical từ 3%, nhập thresholds bao nhiêu nếu giữ thang 0–1?

*Trả lời:* 0.01 và 0.03, đồng thời chọn unit phù hợp với tỷ lệ 0–1.

**Câu 3.** Source trả `"degraded"`, `"healthy"` và `"down"`. Nên dùng palette linear hay Value mappings?

*Trả lời:* Value mappings theo chuỗi/enum để giữ semantic của từng trạng thái. Palette linear không mang ngữ nghĩa thứ tự/mức độ phù hợp cho ba nhãn này.

**Câu 4.** Vì sao khi đổi thứ tự các series, biểu đồ có thể đổi màu từng đường?

*Trả lời:* Một palette có thể cấp màu theo thứ tự. Nếu cần ổn định, dùng palette theo tên khi hỗ trợ hoặc overrides gán màu theo field/series.

**Câu 5.** Giá trị `No data` có nên map thành HEALTHY màu xanh để không làm người trực lo lắng?

*Trả lời:* Không. Thiếu dữ liệu không phải bằng chứng trạng thái bình thường. Cần hiển thị Unknown/No data và tìm nguyên nhân.

**Câu 6.** Trên Gauge, threshold 80% của miền Min=0, Max=200 tương đương ngưỡng số bao nhiêu?

*Trả lời:* 160. Đây là 80% của khoảng trục, không có nghĩa metric đang đo “tỷ lệ lỗi 80%”.

**Câu 7.** Trong một panel Stat latency, vì sao chọn Last hay Max lại cho màu khác nhau dù thresholds không đổi?

*Trả lời:* Phép reduce tạo ra giá trị khác nhau; màu áp theo giá trị được hiển thị. Last trả mức gần cuối, Max trả đỉnh trong tập điểm.

**Câu 8.** Nếu một ô Loki log đỏ và một Stat error rate đỏ, có đủ để kết luận cùng nguyên nhân?

*Trả lời:* Không. Log level và error ratio có nguồn, phạm vi và ngữ nghĩa khác nhau. Cần dùng timestamp, labels, trace IDs và các phép kiểm chứng khác.

## 22. Tổng kết

Trong Grafana, **chọn bảng màu và quy tắc gán màu** phải đi từ ý nghĩa dữ liệu. Palette theo series giúp nhận diện các đối tượng. **Thresholds** chuyển mức giá trị số thành tín hiệu trực quan khi đơn vị và ngưỡng được định nghĩa rõ. **Value mappings** chuyển chuỗi, enum, mã trạng thái hoặc trường hợp đặc biệt thành nhãn/màu. **Field overrides** giúp áp các quy tắc ấy đúng field và giữ màu nhất quán khi có nhiều series.

Một dashboard observability đáng tin cậy phải phân biệt **màu nhận diện** với **màu bất thường**, không coi `0` là `No data`, không che sample cũ bằng màu xanh và không dùng quy tắc màu của log làm bằng chứng kết luận root cause. Khi kết hợp Prometheus, Loki và Tempo, màu sắc chỉ giúp định hướng; **truy vấn, timestamp, labels và liên kết tín hiệu** mới cung cấp đường kiểm chứng. Ghi rõ định nghĩa ngưỡng, kiểm thử giá trị biên, accessibility và provisioning sẽ giúp dashboard giữ nguyên ý nghĩa sau những lần nâng cấp hay đổi ca trực.
