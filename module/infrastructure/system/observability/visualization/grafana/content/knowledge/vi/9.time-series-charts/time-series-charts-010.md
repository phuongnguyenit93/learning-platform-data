# Giữ màu ổn định để nhận diện cùng dịch vụ qua nhiều panel

> **Chương:** Biểu đồ thời gian  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Trong một dashboard sức khỏe hệ thống, người vận hành thường xem nhiều biểu đồ cạnh nhau: **requests/giây**, **tỷ lệ lỗi 5xx**, **p95 latency** và **mức tiêu thụ tài nguyên**. Nếu đường `checkout` màu xanh ở biểu đồ lưu lượng, nhưng lại màu cam ở biểu đồ lỗi và màu tím ở biểu đồ độ trễ, người xem phải đọc lại legend mỗi lần chuyển mắt. Trong lúc điều tra sự cố, sự thay đổi ngẫu nhiên này dễ làm người xem đối chiếu nhầm hai dịch vụ.

Mục tiêu của bài là áp dụng quy ước **“cùng một dịch vụ → cùng một màu nhận diện”** trên các Time series panel, ngay cả khi thứ tự series hoặc giá trị dashboard variable thay đổi. Ta sẽ so sánh palette tự động với cách **gán màu cố định qua field overrides**, chuẩn hóa tên series, thử nghiệm các tình huống lọc dữ liệu, và phân biệt **màu nhận diện dịch vụ** với **màu thể hiện ngưỡng cảnh báo**.

Sau bài học, người học có thể thiết kế bảng màu dịch vụ; dùng `Classic palette (by series name)` khi phù hợp; thiết lập `Fixed color` bằng UI hoặc cấu hình dashboard; đọc đúng series name/labels; kiểm chứng màu nhất quán qua nhiều panel, time range và chế độ giao diện.

## 1. Vì sao màu phải có ý nghĩa ổn định?

Giả sử dashboard có ba dịch vụ `checkout`, `payment` và `inventory`. Người trực ca cần nhận ra checkout trong cả ba biểu đồ:

| Panel | Đại lượng | Các đường có thể xuất hiện |
|---|---|---|
| **Traffic** | HTTP requests/second | checkout, payment, inventory |
| **HTTP 5xx ratio** | Tỷ lệ request trả lỗi 5xx | checkout, payment, inventory |
| **Latency p95** | Thời gian phản hồi p95 | checkout, payment, inventory |

Trong một tình huống điều tra, người xem nhìn thấy checkout có p95 tăng, liếc ngay sang Traffic và 5xx ratio để kiểm tra tải và lỗi. Nếu checkout mang **cùng màu** ở cả ba panel, việc theo dõi qua các panel ít tốn công hơn. Nhưng màu chỉ là **một tín hiệu nhận diện bổ trợ**: legend, panel title và đơn vị vẫn phải rõ.

### Hai loại màu phục vụ hai câu hỏi khác nhau

| Vai trò của màu | Câu hỏi người xem cần trả lời | Ví dụ |
|---|---|---|
| **Màu định danh (categorical)** | “Đường này thuộc dịch vụ nào?” | checkout xanh dương, payment cam, inventory tím |
| **Màu trạng thái (semantic)** | “Giá trị này bình thường, cảnh báo hay nguy hiểm?” | Vạch ngưỡng, vùng cảnh báo, trạng thái đỏ khi vượt SLO |

**Không nên tráo hai ý nghĩa trong cùng một bảng chú giải.** Nếu xanh dương luôn đại diện checkout, một đường checkout không nên tự chuyển đỏ mà vẫn được legend trình bày như “màu định danh checkout”, trừ khi cách đổi màu theo trạng thái được ghi rõ. Để giữ nhận diện, có thể dùng **màu đường cố định** và thể hiện ngưỡng bằng **đường tham chiếu, chú thích, vùng ngưỡng hoặc panel trạng thái riêng**.

## 2. Hiểu cách Grafana tự chọn màu

Khi một Time series panel có nhiều trường/series, Grafana có thể dùng **Color scheme** để chọn màu. Những lựa chọn liên quan đến bài này:

| Cách chọn màu | Cơ chế | Ổn định qua thay đổi dữ liệu? | Khi nên dùng |
|---|---|---|---|
| **Classic palette** | Gán màu theo **thứ tự** field/series | **Không bảo đảm** nếu series đổi thứ tự, thêm/bớt | Biểu đồ độc lập, ít yêu cầu liên kết màu giữa nhiều panel |
| **Classic palette (by series name)** | Gán màu dựa theo **tên series** | Thường ổn định nếu tên giống nhau và cùng logic palette | Nhiều series biến động động, không cần ấn định một màu cụ thể |
| **Single color** | Một màu chung cho các field được áp dụng | Ổn định theo lựa chọn nhưng không phân biệt nhiều service nếu áp dụng toàn panel | Một chuỗi duy nhất hoặc làm màu cho một field override |
| **From thresholds (by value)** | Màu phụ thuộc ngưỡng và giá trị | Không cố định theo service | Panel biểu diễn mức cảnh báo/SLO |
| **Fixed color qua override** | Chỉ định một màu chính xác cho field/series khớp quy tắc | **Ổn định nhất đối với quy ước màu có chủ đích** nếu tên/matcher vẫn khớp | Cùng service phải cùng màu trên nhiều panel |

Theo tài liệu Grafana, `Classic palette` dựa theo thứ tự, còn `Classic palette (by series name)` dựa theo tên. Điều này giải thích vì sao một query thêm service mới hoặc biến lọc bỏ service đầu danh sách có thể khiến màu của các series còn lại đổi trong palette theo thứ tự.

### Minh họa khi thứ tự series thay đổi

**Lúc đầu:**

| Thứ tự trả về | Series | Ví dụ màu từ palette theo thứ tự |
|---:|---|---|
| 1 | checkout | Xanh |
| 2 | payment | Cam |
| 3 | inventory | Tím |

**Sau khi lọc chỉ còn payment và inventory:**

| Thứ tự mới | Series | Ví dụ màu từ palette theo thứ tự |
|---:|---|---|
| 1 | payment | Xanh |
| 2 | inventory | Cam |

Những màu trên chỉ minh họa **cơ chế theo vị trí**, không phải cam kết màu thứ nhất của mọi bản Grafana. Vấn đề là **payment có thể đổi màu dù dịch vụ không đổi**. Với palette theo tên, cùng một tên series thường nhận cùng màu trong các panel dùng cùng quy tắc; với **fixed override**, người thiết kế định rõ payment phải mang mã màu nào.

## 3. Xây dựng bảng màu nhận diện dịch vụ

Trước khi sửa dashboard, thống nhất ánh xạ tên dịch vụ → mã màu. Ví dụ cho bài thực hành:

| Service chuẩn | Màu gợi ý | Mã HEX | Ngữ nghĩa |
|---|---|---|---|
| `checkout` | Xanh dương | `#5794F2` | **Chỉ** nhận diện checkout |
| `payment` | Cam | `#FF9830` | **Chỉ** nhận diện payment |
| `inventory` | Tím | `#B877D9` | **Chỉ** nhận diện inventory |

Đây là **bộ màu minh họa**, không phải palette bắt buộc của Grafana. Kiểm tra khả năng phân biệt trên nền sáng/tối, màn hình được dùng trong phòng vận hành và với người có khó khăn về nhận biết màu. Không tuyên bố các mã màu này tự động đáp ứng mọi tiêu chuẩn tương phản hoặc khả năng tiếp cận.

### Một “hợp đồng trực quan” đơn giản

1. **Khóa nhận diện là tên dịch vụ chuẩn**, không phải vị trí trong kết quả query hay thứ tự legend.
2. **Màu của service giữ nguyên** trên Traffic, Error ratio, Latency và các panel theo service khác.
3. **Đơn vị do panel quy định**: requests/s, percent, seconds...; màu không thay thế tiêu đề và unit.
4. **Trạng thái cảnh báo có ký hiệu độc lập**: đường threshold, nhãn Error, chú thích triển khai, panel trạng thái nếu cần.
5. **Thêm service mới phải cập nhật quy ước**; không vô tình tái sử dụng một màu đã dùng cho service khác dễ bị so sánh.
6. **Bảng màu được kiểm thử trên cả hai theme** cùng với legend, tooltip, đường nét và tương phản.

Nếu dashboard có hàng chục hoặc hàng trăm service, không thể đảm bảo mọi màu đều phân biệt rõ. Khi ấy nên thêm **variable lọc**, tách dashboard theo nhóm, hoặc dùng palette theo tên và ưu tiên làm nổi bật một vài service quan trọng. Cố gán hàng trăm mã HEX thủ công thường tốn công bảo trì hơn giá trị mang lại.

## 4. Dữ liệu đầu vào: một tên series phải chỉ ra cùng một dịch vụ

Màu theo tên hoạt động tốt khi **tên series ổn định**. Với metrics, tên hiển thị có thể được sinh từ metric name, labels, legend format và transformation. Hai query đều đo checkout nhưng trả tên khác nhau có thể bị gán hai màu.

Ví dụ Prometheus xuất counter `http_requests_total` với labels `service`, `env`, `status`; histogram classic có metric `http_request_duration_seconds_bucket`. Những tên metric và nhãn này **chỉ là dữ liệu minh họa**, không tự có trong mọi ứng dụng.

### Panel 1: Lưu lượng HTTP

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env=~"$env",
      service=~"$service"
    }[$__rate_interval]
  )
)
~~~

Đặt **Legend format** của truy vấn Prometheus thành:

~~~text
{{service}}
~~~

Kết quả panel có các tên series `checkout`, `payment`, `inventory` thay vì tên biểu thức dài. Công thức tính `rate()` trên từng counter rồi cộng theo service, giữ lại nhãn service cho legend. Đơn vị: **requests/second**.

### Panel 2: Tỷ lệ HTTP 5xx

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env=~"$env",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      env=~"$env",
      service=~"$service"
    }[$__rate_interval]
  )
)
~~~

Đặt **Legend format** cũng là `{{service}}`. Kết quả là **tỷ số 0–1**: giá trị `0.02` tương ứng 2%; trong panel chọn **Percent (0.0–1.0)**. Nếu không có chuỗi lỗi 5xx hoặc không có lưu lượng, có thể không có dữ liệu; không tự diễn giải là 0% lỗi.

### Panel 3: Latency p95 từ classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        env=~"$env",
        service=~"$service"
      }[$__rate_interval]
    )
  )
)
~~~

Sau tính percentile, kết quả vẫn có label `service`. Đặt **Legend format** thành `{{service}}`, chọn **seconds** làm đơn vị. Đây là ước lượng p95 từ **classic histogram** có bucket `le`; native histogram hoặc instrumentation dùng metric khác cần query khác.

**Quan trọng:** Biến `$env` và `$service` phải được tạo trong dashboard và có giá trị hợp lệ; regex matcher dùng để hỗ trợ chọn nhiều giá trị/All theo cách cấu hình Prometheus variable. Trong bài lab, nếu chưa có variables, dùng selector cố định như `env="staging"`, `service=~"checkout|payment|inventory"` rồi đưa variable vào sau.

### Vì sao không dùng tên metric đầy đủ làm khóa màu?

Nếu một panel tên series là `checkout requests/s`, panel thứ hai là `checkout 5xx %`, còn panel thứ ba là `checkout p95`, **Classic palette (by series name)** có thể phân chúng thành các danh mục khác nhau, mặc dù cùng service. Trong dashboard mà **mỗi panel đã có tiêu đề và unit riêng**, đặt legend là `checkout` trên cả ba panel thường rõ hơn.

Trong panel chứa **nhiều đại lượng cùng lúc**, một tên duy nhất `checkout` không đủ phân biệt hai đường. Khi ấy cần kết hợp thêm tên metric trong legend và cân nhắc một quy ước **màu = service, kiểu nét = metric**, hoặc chia các đại lượng sang các panel riêng. Đừng dùng một màu giống nhau cho hai đường khác đại lượng mà không có nhãn/kiểu nét giúp đọc chính xác.

## 5. Cách A: dùng “Classic palette (by series name)”

Đây là phương án đơn giản khi các series có tên ổn định và chưa cần đảm bảo `checkout` phải xanh dương theo một bảng màu cụ thể.

1. Mở **Dashboard → panel Time series → Edit**.
2. Trong nhóm **Standard options**, tìm **Color scheme** hoặc vị trí lựa chọn màu tương đương của bản Grafana đang dùng.
3. Chọn **Classic palette (by series name)**.
4. Trong khu vực truy vấn Prometheus, đặt **Legend format** thống nhất là `{{service}}` cho cả ba panel.
5. Lưu panel/dashboard và áp dụng cùng Color scheme ở từng panel khác.
6. Chọn một service, nhiều service rồi bỏ một service qua dashboard variable để xác minh mỗi series giữ được màu theo **tên**.

**Ưu điểm:** không cần viết override cho từng service; hợp với danh sách thay đổi thường xuyên. **Giới hạn:** màu được Grafana tự quyết định dựa trên tên, có thể có các màu khó phân biệt hoặc thay đổi theo cách plugin/phiên bản/theme xử lý palette. Không nên coi cách này là hợp đồng HEX cố định giữa mọi dashboard hay mọi phiên bản.

Vì vậy, nếu yêu cầu của nhóm là **“payment luôn `#FF9830`”** trên các dashboard được duy trì lâu dài, dùng **field override với fixed color** ở phần tiếp theo.

## 6. Cách B: gán Fixed color qua field override

**Field override** là quy tắc áp dụng cho một hoặc nhiều field/series thỏa điều kiện. Grafana hỗ trợ chọn theo **Fields with name**, **Fields with name matching regex**, theo kiểu field, theo query và một số điều kiện khác. Với quy ước màu dịch vụ, **matcher theo tên rõ ràng** thường dễ đọc và dễ kiểm chứng nhất.

### 6.1. Thực hiện trong panel editor

1. Mở panel **Traffic** đã có dữ liệu checkout/payment/inventory; vào **Edit**.
2. Mở **Overrides** rồi chọn **Add field override**.
3. Chọn **Fields with name**; chọn tên series/field tương ứng `checkout` từ danh sách.
4. Chọn **Add override property**; tìm thiết lập màu của field (tùy phiên bản có thể hiển thị ở nhóm **Standard options → Color scheme / Single color**, hoặc tùy chọn **Color → Fixed color**).
5. Chọn màu cố định `#5794F2` cho checkout bằng color picker/custom HEX nếu giao diện cho phép.
6. Tạo quy tắc tương tự cho `payment` → `#FF9830` và `inventory` → `#B877D9`.
7. Lưu, refresh, mở legend để xác nhận ba đường khớp bảng màu; chọn/deselect service để kiểm tra.
8. Lặp lại ba quy tắc trên ở **HTTP 5xx ratio** và **Latency p95**; lưu dashboard.

Một cách nhanh khác, khi series đang xuất hiện trong **legend**, là **nhấp vào ô màu cạnh tên series** và chọn màu. Theo tài liệu Grafana, thao tác đổi màu bằng legend tự tạo **override tương ứng**; sau đó nên mở tab Overrides để xem nó đã match đúng series cần thiết.

### 6.2. Dùng “Fields with name matching regex” khi cần

Nếu nhiều panel thực sự có tên field mang cùng cấu trúc và không thể đơn giản hóa legend thành tên dịch vụ, regex có thể chọn tất cả field thuộc một service, chẳng hạn:

~~~text
^checkout(?:$| · )
~~~

Regex minh họa này khớp `checkout` hoặc tên bắt đầu bằng `checkout · `. Nó **không** khớp mọi cách đặt tên khác như `service=checkout`, `checkout-01` hay `HTTP | checkout`. Vì thế cần nhìn danh sách tên field thật và thử regex trong editor trước khi dùng.

**Lưu ý:** Match theo regex áp dụng cho **tên field/series** mà override nhận diện, không tự hiểu một nhãn Prometheus `service` trong mọi định dạng data frame. Nếu tên sau transformation không giống legend hoặc matcher không trúng, cần xem **Inspect → Data**, kiểm tra field name và display name rồi sửa matcher theo kết quả thực. Đừng đặt một regex quá rộng như `.*check.*` vì có thể tô màu sai `healthcheck` và những metric không cùng dịch vụ.

### 6.3. Quy tắc override nên “gọn” và dễ đọc

| Matcher | Giá trị | Thuộc tính | Kết quả mong đợi |
|---|---|---|---|
| Fields with name | `checkout` | Fixed color `#5794F2` | Chỉ series checkout xanh dương |
| Fields with name | `payment` | Fixed color `#FF9830` | Chỉ series payment cam |
| Fields with name | `inventory` | Fixed color `#B877D9` | Chỉ series inventory tím |

Nên tránh tạo hai override cùng chỉnh màu của cùng một series với giá trị khác nhau. Nếu có quy tắc theo regex và theo tên cùng match, cần kiểm tra **thứ tự áp dụng và giá trị cuối cùng** trong phiên bản Grafana thực tế. Giữ một quy tắc màu chủ đạo cho mỗi danh mục để giảm khó khăn khi bảo trì.

## 7. Áp dụng cùng quy tắc trên nhiều panel

Grafana quản lý **field overrides theo từng panel**; việc tạo màu cho checkout trong Traffic không tự động tạo cùng override trong Latency. Cần có một quy trình để các panel không lệch nhau khi được thêm mới hoặc sửa query.

~~~mermaid
flowchart LR
    S["Bảng màu dịch vụ<br/>checkout = blue<br/>payment = orange<br/>inventory = purple"] --> Q["Tên series chuẩn hóa:<br/>{{service}}"]
    Q --> P1["Traffic panel"]
    Q --> P2["HTTP 5xx ratio panel"]
    Q --> P3["Latency p95 panel"]
    S --> O["Fixed color overrides<br/>áp dụng ở từng panel"]
    O --> P1
    O --> P2
    O --> P3
~~~

### Cách triển khai thực dụng

- **Dashboard ít panel:** cấu hình override ở mỗi panel, dùng bảng màu làm tiêu chuẩn review.
- **Nhiều panel tương tự:** tạo một panel đã có bộ overrides làm **mẫu**, duplicate rồi thay query, tiêu đề và unit; kiểm tra các quy tắc vẫn khớp series mới.
- **Cần quản lý bằng mã:** đưa overrides vào JSON dashboard/provisioning hoặc IaC phù hợp, tái sử dụng cùng mapping khi sinh các panel.
- **Dùng library panel:** hữu ích để tái sử dụng một panel giống nhau, nhưng không tự cung cấp bộ màu toàn cục cho các panel khác loại. Vẫn cần kiểm tra cấu hình riêng của từng panel.

**Chú ý:** Tính năng **Copy styles/Paste styles** của Grafana (nếu có trong phiên bản đang dùng) không mặc định sao chép **field overrides**. Đừng chỉ paste style rồi cho rằng bảng màu dịch vụ đã được chuyển sang panel mới. Mở Overrides và kiểm tra trực tiếp sau khi sao chép.

### Quy tắc tên cho panel và legend

| Vị trí | Cách đặt tên gợi ý | Lý do |
|---|---|---|
| Panel title | `HTTP requests/s by service` | Cho biết đại lượng và đơn vị |
| Panel title | `HTTP 5xx ratio by service` | Cho biết đây là tỷ lệ |
| Panel title | `Latency p95 by service` | Nêu percentile đang đo |
| Legend trong mỗi panel | `checkout`, `payment`, `inventory` | Khóa màu ngắn và nhất quán |
| Description | Nguồn Prometheus, cửa sổ `rate()`, ý nghĩa ngưỡng | Người xem không phải suy đoán |

Không đổi tên series trong một panel thành `Checkout API` nhưng panel khác thành `checkout-prod` nếu chúng cùng đại diện một service. Nếu cần phân biệt environment, hãy đặt rõ trong **title**, biến lọc và mô tả; hoặc thống nhất một khóa danh mục mới, ví dụ `checkout/staging`, khi chủ đích tách hai thực thể.

## 8. Cách màu xuất hiện trong dashboard JSON/provisioning

Với dashboard do Git và provisioning quản lý, màu của một field thường được lưu trong `fieldConfig.overrides` ở **cấu hình panel**. Đoạn JSON dưới đây chỉ minh họa **phần fieldConfig của một panel Time series**, không phải một dashboard JSON hoàn chỉnh:

~~~json
{
  "fieldConfig": {
    "defaults": {
      "color": {
        "mode": "palette-classic-by-name"
      }
    },
    "overrides": [
      {
        "matcher": {
          "id": "byName",
          "options": "checkout"
        },
        "properties": [
          {
            "id": "color",
            "value": {
              "mode": "fixed",
              "fixedColor": "#5794F2"
            }
          }
        ]
      },
      {
        "matcher": {
          "id": "byName",
          "options": "payment"
        },
        "properties": [
          {
            "id": "color",
            "value": {
              "mode": "fixed",
              "fixedColor": "#FF9830"
            }
          }
        ]
      },
      {
        "matcher": {
          "id": "byName",
          "options": "inventory"
        },
        "properties": [
          {
            "id": "color",
            "value": {
              "mode": "fixed",
              "fixedColor": "#B877D9"
            }
          }
        ]
      }
    ]
  }
}
~~~

Ở dạng dashboard JSON phổ biến, matcher `byName` dùng tên field/series và `color.mode = fixed` gắn một mã màu nhất định. Tùy đời Grafana và định dạng dashboard API, cấu trúc JSON có thể được chuyển đổi khi import/export. Hãy **tạo một override trong UI, export dashboard từ phiên bản đang chạy rồi kiểm tra JSON thực tế** trước khi sinh cấu hình tự động. Không giả định mọi phiên bản dùng chung một schema bất biến.

### Quy trình review khi quản lý trong Git

1. Định nghĩa một bảng màu chuẩn dùng chung cho các dịch vụ quan trọng.
2. Khi thêm panel/query mới, đảm bảo query còn giữ label `service` và legend hiển thị tên chuẩn.
3. Đối chiếu `fieldConfig.overrides` của panel mới với mapping hiện tại.
4. Import/provision thử vào môi trường lab; kiểm tra hiển thị trên Time series và legend.
5. Khi đổi tên service từ `checkout` thành `checkout-api`, sửa **matcher** hoặc cơ chế chuẩn hóa alias, vì override cũ có thể không còn khớp.
6. Sau khi đổi phiên bản Grafana, xem lại palette theo tên và fixed colors trong dashboard được migrate, nhất là khi vừa thay đổi cấu trúc field hay transformation.

Màu được thiết lập qua UI hoặc JSON là **cấu hình hiển thị**, không có tác dụng sửa giá trị metric hay phân quyền data source.

## 9. Giữ màu khi dùng variables và nhiều môi trường

Giả sử dashboard có variable `service` cho phép **Multi-value** và `All`. Với Prometheus, query:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env=~"$env",
      service=~"$service"
    }[$__rate_interval]
  )
)
~~~

Các tình huống cần thử:

| Lựa chọn trong variable | Series có thể xuất hiện | Màu mong đợi |
|---|---|---|
| checkout, payment, inventory | Cả ba | Theo bảng màu đã chốt |
| Chỉ payment | payment | **Payment vẫn cam**, không thành màu đầu của palette |
| payment + inventory | Hai series | Payment cam, inventory tím |
| Bỏ checkout rồi chọn lại | Thứ tự và danh sách có thể đổi | Checkout vẫn xanh dương |
| Thêm service mới `search` | Thêm series chưa có override | Dùng màu mặc định tạm thời, sau đó duyệt bảng màu |

Nếu query dùng `sum(...)` mà **không** giữ `service`, tất cả service được chọn bị cộng thành một series tổng. Khi đó tên legend `checkout` không còn đúng; cũng không có cơ sở để gán màu riêng cho từng service. **Hãy giữ nhãn phân nhóm trong query** khi muốn biểu đồ so sánh các service.

### Khi nhãn khác nhau giữa các nguồn

Trong một dashboard quan sát đầy đủ, các nguồn có thể dùng:

| Nguồn | Ví dụ nhãn/thuộc tính | Cách chuẩn hóa hợp lý |
|---|---|---|
| Prometheus | `service` | Giữ label service qua `sum by (service)` |
| Loki | `service_name` hoặc `app` | Đổi tên trong query/transform khi hiển thị **số liệu tổng hợp**, nếu phù hợp |
| Tempo | `resource.service.name` | Đảm bảo mapping service name khi phân tích traces |
| Dữ liệu bảng/SQL | `application_name` | Chọn alias/cột chuẩn làm series name khi xây Time series |

**Không tự giả định các nguồn dùng cùng tên label.** Nếu tạo một Time series từ LogQL về số lỗi theo service, tên series trong legend cần được chuẩn hóa về cùng tên dịch vụ. Nhưng đừng thay đổi log message hoặc trace attributes chỉ để đạt màu sắc; đó là dữ liệu điều tra cần bảo toàn tính nguyên bản.

### Trường hợp nhiều instance của cùng service

Query `sum by (service, instance)(...)` có thể tạo các series `checkout / instance-1`, `checkout / instance-2`. Cách thiết kế phụ thuộc mục tiêu:

- **Panel tổng quan:** aggregate theo service để có **một series mỗi service**; màu service cố định.
- **Panel điều tra instance:** vẫn giữ instance, dùng tên rõ và có thể thể hiện các instance cùng **họ màu** hoặc khác kiểu nét, đồng thời bảo đảm chúng phân biệt được; không giả vờ chúng là một series.
- **Màn hình quá đông:** dùng variable instance hoặc mở dashboard chi tiết. Màu không thể thay thế việc giảm số đường và giới hạn cardinality hợp lý.

## 10. Phối hợp màu với line style, legend, tooltip và thresholds

Giữ màu là bước đầu; một dashboard tốt còn phải **đọc được khi không nhìn rõ màu**.

### Line style và chiều rộng

Khi một service có nhiều loại đường trên **cùng panel**, có thể áp dụng override khác:

| Đại lượng | Màu nhận diện | Kiểu đường | Ví dụ tên legend |
|---|---|---|---|
| checkout requests/s | Xanh dương | **Solid** | `checkout · traffic` |
| checkout 5xx/s | Xanh dương | **Dashed** | `checkout · 5xx` |
| payment requests/s | Cam | **Solid** | `payment · traffic` |
| payment 5xx/s | Cam | **Dashed** | `payment · 5xx` |

Nếu tỷ lệ lỗi và lưu lượng khác đơn vị, **không gộp chúng vào cùng trục Y** chỉ để dùng cách phân biệt này. Panel riêng thường dễ đọc hơn; bảng minh họa chỉ cho thấy cách kết hợp **màu = service** và **kiểu nét = đại lượng** khi phép so sánh trên cùng panel thực sự có ý nghĩa.

Các tùy chọn **Line style** (Solid, Dash, Dots), **Line width** và **Show points** tùy phiên bản/visualization có thể được cấu hình chung hoặc theo field override. Kiểm tra sau khi cập nhật panel, đặc biệt với biểu đồ có line stacking hoặc nhiều series quá gần nhau.

### Legend và tooltip

- **Hiển thị legend** cho những panel có hơn một service; không chỉ trông vào màu.
- Đặt vị trí legend hợp lý (ví dụ dưới panel), đảm bảo không cắt tên service.
- Nếu thêm các giá trị `Last`, `Max`, `Min` trong legend, biết rõ chúng tổng hợp trên khoảng thời gian nào.
- Dùng tooltip để kiểm tra **timestamp, service và giá trị**, tránh so sánh hai điểm ở hai thời gian khác nhau.
- Nếu nhấn legend để cô lập series, sau đó khôi phục danh sách trước khi kết luận “không có service khác”.

### Thresholds không nên làm sai hợp đồng màu

Ví dụ panel `HTTP 5xx ratio` có vạch cảnh báo 1% hoặc 2% theo SLO thực tế của dịch vụ. Hãy giữ đường `checkout` màu xanh dương, vẽ **vạch ngưỡng** hoặc chú thích kèm giá trị. Nếu dùng **From thresholds (by value)** để đường đổi màu theo giá trị, hãy trình bày lại legend/quy ước vì lúc đó màu **mô tả trạng thái** chứ không còn ổn định theo service.

**Không tự lấy 1% hoặc 2% làm chuẩn chung**: ngưỡng trên là ví dụ, chỉ cấu hình threshold theo SLO và quy tắc vận hành đã được thống nhất. Điều kiện vượt ngưỡng có thể khác nhau giữa service và môi trường.

## 11. Kiểm tra màu trong light/dark theme và khả năng tiếp cận

Grafana có chế độ giao diện sáng và tối; một màu dễ nhìn trên nền tối có thể khó phân biệt trên nền sáng, đặc biệt với đường mảnh hoặc màu gần nhau. Đánh giá **theo giao diện thực**:

1. Bật theme tối, xem cả ba panel với đủ ba service và đường nét mặc định.
2. Bật theme sáng và lặp lại; chú ý các màu nhạt dễ mất tương phản.
3. Thu nhỏ panel như bố cục mà người trực ca dùng; xem legend, tooltip, ngưỡng và đường có còn phân biệt được không.
4. Thử in/chụp hình hoặc chuyển sang chế độ hiển thị ít màu nếu môi trường làm việc cần; dùng thêm kiểu đường/nhãn để không phụ thuộc duy nhất vào hue.
5. Khi nhiều series cùng lên/xuống, xác nhận tooltip vẫn cho biết đúng service và thời điểm.

**Không coi bảng màu ba mã HEX ở phần 3 là đã được chứng nhận về khả năng tiếp cận.** Hãy kiểm tra tương phản bằng công cụ phù hợp với kích thước đường, background và điều kiện sử dụng; thay màu nếu người xem không phân biệt ổn định.

## 12. Tình huống lỗi thực tế và cách chẩn đoán

| Biểu hiện | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Payment đổi từ cam sang xanh sau khi lọc checkout | Panel dùng **Classic palette** theo thứ tự | Chọn palette theo tên hoặc Fixed color override cho payment |
| Cùng checkout nhưng ba panel có ba màu | Tên series khác nhau, palette theo thứ tự hoặc thiếu overrides | Chuẩn hóa legend `{{service}}`, áp dụng override ở từng panel |
| Override checkout đã tạo nhưng không áp dụng | Field name không khớp, alias đổi hoặc transformation đã sửa tên | Xem field/series thật trong Inspect, kiểm tra matcher |
| Thêm service mới khiến tất cả màu thay đổi | Palette theo thứ tự dựa vào vị trí | Thử `Classic palette (by series name)` hoặc fixed overrides |
| Mọi series trở thành một màu | Chọn **Single color** cho cả panel | Chỉ dùng một màu trong override theo field hoặc chọn categorical palette |
| Màu dịch vụ chuyển đỏ khi vượt threshold | Panel dùng `From thresholds (by value)` | Quyết định lại ngữ nghĩa màu, chuyển threshold sang biểu diễn độc lập khi cần nhận diện cố định |
| Cùng màu nhưng hai đường khác metric khó phân biệt | Legend chỉ hiện service, không có metric hoặc line style | Tách panel hoặc bổ sung tên/kiểu nét rõ ràng |
| Panel Traffic chỉ còn một đường tên `Value` | Query mất `service` khi aggregate hoặc output/legend không có label | Dùng `sum by (service)` và kiểm tra label sau query |
| Panel mới duplicate xong mất mapping | Thay query làm tên series khác; override cũ không khớp | Kiểm tra lại matcher và legend sau khi nhân bản |
| Paste style nhưng màu không được sao chép | Chức năng style không sao chép field overrides | Sao chép cấu hình panel phù hợp hoặc thêm overrides riêng |
| Màu nhìn được trên dark nhưng mờ trên light | Tương phản và kích thước nét không phù hợp | Thay màu, chỉnh width, hiện legend, thử trên cả theme |
| Sau import JSON màu lệch | Dashboard schema/field config/series names đổi | Kiểm tra JSON được export từ bản đích và overrides đã áp dụng |
| Đường lỗi 5xx không có màu cố định | Không có series 5xx trong kết quả do không phát sinh lỗi | Kiểm tra query trong Explore; không tự tạo 0 hoặc kết luận mất override |

### Trình tự gỡ lỗi nhanh

**(1)** Mở Explore xem query còn trả đúng label service → **(2)** vào panel và Inspect/Data xem field name thực → **(3)** xác nhận Legend format → **(4)** xem Color scheme và từng override → **(5)** kiểm tra transformation/threshold có sửa cách tô màu → **(6)** thử đổi variable và theme.

Nếu màu lệch do dashboard variable thay đổi số series, sửa palette/override. Nếu query không trả đúng service, **sửa dữ liệu và aggregation trước khi chỉnh màu**.

## 13. Bài thực hành: ba service, ba biểu đồ, một bảng màu

**Bối cảnh:** Hệ lab Grafana có Prometheus chứa metrics cho `checkout`, `payment`, `inventory`. Nhóm muốn nhìn vào dashboard và nhận ra cùng một service ở ba biểu đồ mà không cần ghi nhớ vị trí của nó trong legend.

### Chuẩn bị

- Grafana có quyền chỉnh sửa dashboard và Prometheus data source truy cập được.
- Metric counter HTTP và histogram classic có dữ liệu hoặc có metric tương đương; sửa query minh họa cho đúng tên và nhãn thực tế.
- Biến `env` và `service` được tạo trước, hoặc sử dụng selector cố định.
- Mỗi panel có query trả về **nhiều series theo service**, không gộp mất label.

### Thực hiện theo hai phương án

**Phương án A — palette theo tên**

1. Tạo ba Time series: requests/s, 5xx ratio, p95 latency bằng PromQL mục 4.
2. Đặt Legend format của cả ba là `{{service}}`. Kiểm tra tên hiện ra chính xác.
3. Chọn **Classic palette (by series name)** trong cả ba panel.
4. So sánh màu checkout/payment/inventory giữa các panel, thử filter và refresh.
5. Ghi lại giới hạn: service chưa có mã HEX cố định, màu do Grafana phân phối.

**Phương án B — fixed overrides**

6. Ở từng panel, thêm ba quy tắc **Fields with name** cho checkout/payment/inventory.
7. Chọn đúng `#5794F2`, `#FF9830`, `#B877D9`. Không dùng From thresholds làm màu của đường nếu đang kiểm tra hợp đồng định danh.
8. Lưu dashboard. Chọn lần lượt **All**, **payment**, **checkout + inventory**, rồi **All** một lần nữa; xác nhận mỗi service giữ nguyên mã màu.
9. Mở panel `HTTP 5xx ratio`, thêm threshold hợp lệ với bài lab và kiểm tra vạch ngưỡng không làm thay đổi màu nhận diện.
10. Kiểm tra theme sáng/tối, kích thước panel và một trường hợp cô lập series bằng legend.
11. Xuất hoặc xem JSON dashboard (nếu có quyền), xác nhận có matcher theo name và fixed color trong `fieldConfig.overrides`; không đưa secrets hoặc dữ liệu nhạy cảm vào bài nộp.
12. Thêm một service giả định `search` và mô tả quy trình bổ sung bảng màu mà không làm đổi các service đã có.

### Bảng kiểm kết quả

| Điều kiện | Bằng chứng cần trình bày |
|---|---|
| Ba panel đúng đại lượng | Query và unit requests/s, percent 0–1, seconds |
| Tên series ổn định | Legend đều có `checkout`, `payment`, `inventory` |
| Bảng màu được áp dụng | Ba service có cùng mã HEX ở cả ba panel |
| Không phụ thuộc thứ tự | Lọc/đổi thứ tự series vẫn giữ màu |
| Threshold không lẫn định danh | Phân biệt đường service và vạch ngưỡng |
| Có khả năng bảo trì | Overrides hiện rõ, thay alias sẽ có bước cập nhật matcher |
| Đọc được trên theme | Có legend, tooltip, tương phản chấp nhận được khi thử thực tế |
| Có giới hạn đúng | Không tuyên bố color override là phân quyền hoặc lọc dữ liệu nguồn |

### Câu hỏi tự đánh giá

1. Vì sao `Classic palette` có thể đổi màu payment khi checkout biến mất?
2. `Classic palette (by series name)` giải quyết được vấn đề nào, và vì sao vẫn nên dùng fixed override nếu tổ chức muốn một mã HEX cố định?
3. Điều gì xảy ra nếu panel p95 có legend `checkout-latency` nhưng panel traffic có legend `checkout`?
4. Cách nào khiến màu checkout giống nhau ở cả ba panel? Những cấu hình nào cần có riêng cho từng panel?
5. Nếu PromQL dùng `sum(...)` thay vì `sum by (service)(...)`, tại sao không thể giữ màu riêng cho mỗi service?
6. Nút màu trong legend thay đổi màu dựa vào cơ chế gì, và sau đó nên kiểm tra ở đâu?
7. Một panel vừa cần màu nhận diện checkout vừa cần thông báo p95 vượt SLO. Nên biểu diễn ngưỡng như thế nào để người xem không nhầm ý nghĩa của màu?
8. Khi paste style sang panel mới, vì sao phải xem lại field overrides?
9. Khi có 100 service, có thể đảm bảo mọi service dễ phân biệt chỉ bằng 100 màu không? Cần điều chỉnh thiết kế gì?
10. Khi một override không hoạt động, hãy nêu ba bước kiểm tra trước khi thay mã HEX.

## 14. Quy tắc triển khai cho dashboard vận hành

1. **Định danh bằng nhãn chuẩn.** Cùng một service phải có tên nhất quán trong kết quả query, legend và các panel quan sát.
2. **Dùng palette theo tên cho nhu cầu động.** Nếu danh sách service thay đổi thường xuyên mà không đòi một mã HEX cụ thể, `Classic palette (by series name)` là lựa chọn đơn giản.
3. **Dùng fixed override khi cần cam kết màu.** Gán theo `Fields with name`/regex được kiểm chứng, áp dụng ở từng panel và ghi bảng màu vào quy ước quản lý dashboard.
4. **Phân biệt màu danh mục và màu trạng thái.** Màu service trả lời “ai?”, threshold trả lời “nghiêm trọng đến đâu?”; tránh dùng cùng một màu để trả lời hai câu hỏi mâu thuẫn.
5. **Không chỉ dựa vào màu.** Legend, title, unit, tooltip, kiểu nét và thứ tự bố cục đều góp phần nhận diện.
6. **Kiểm tra thay đổi.** Mỗi lần thêm service, sửa query, thay field name, đổi variable, import/provision hoặc nâng cấp Grafana, thử lại màu và cách hiển thị trên các panel liên quan.
7. **Giữ mục tiêu observability.** Màu giúp nhận diện nhanh cùng service từ Traffic sang Errors và Latency; khi thấy bất thường, người vận hành vẫn phải đọc giá trị, time range, query, rồi đi sâu qua Explore, Logs/Tempo hoặc đường liên kết phù hợp.

**Ghi nhớ:** Chọn màu tự động theo thứ tự thuận tiện cho một biểu đồ đơn lẻ, nhưng dễ phá vỡ nhận diện qua nhiều panel. Khi cần theo dõi cùng một dịch vụ, hãy **chuẩn hóa tên series** và **chọn cơ chế màu có tính ổn định**; nếu phải bảo đảm màu chính xác, dùng **Fixed color field overrides** kèm quy trình kiểm tra khi dashboard thay đổi.

### Tài liệu tham khảo chính thức

- [Grafana — Configure standard options: Color scheme](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Configure a legend: Change a series color](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-legend/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Panel editor and Copy/Paste styles](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-editor-overview/).
