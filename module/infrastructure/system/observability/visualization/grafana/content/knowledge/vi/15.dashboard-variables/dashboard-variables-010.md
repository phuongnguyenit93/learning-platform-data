# Truyền biến qua URL và kiểm tra lựa chọn mặc định

Một kỹ sư vận hành phát hiện tỷ lệ lỗi HTTP 5xx của dịch vụ `checkout` tăng trong môi trường `production`. Kỹ sư gửi liên kết dashboard Grafana cho đồng nghiệp, mong người nhận mở đúng **dịch vụ, môi trường và khoảng thời gian sự cố**. Nhưng dashboard của người nhận lại hiện `payment` trong `staging`. Truy vấn vẫn hợp lệ, biểu đồ vẫn có dữ liệu, chỉ là **đang xem sai ngữ cảnh**.

Nguyên nhân có thể rất đơn giản: liên kết **không mang các giá trị dashboard variables cần thiết**, URL dùng **label hiển thị thay vì tên biến**, hoặc một biến có **lựa chọn mặc định (default/current selection)** khác với điều người gửi tưởng. Những lỗi này khó phát hiện hơn query error, vì Grafana vẫn hiển thị các con số hoàn toàn hợp lệ của **đối tượng khác**.

Bài học thuộc chương **Biến dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboards Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

Trọng tâm bài là **truyền đúng lựa chọn dashboard qua URL, hiểu thứ tự ảnh hưởng của lựa chọn đã lưu và lựa chọn từ liên kết, rồi kiểm tra default một cách có bằng chứng**. Tên menu có thể thay đổi theo phiên bản/ấn bản Grafana; nguyên tắc kiểm chứng trên instance thật luôn quan trọng hơn suy đoán theo ảnh giao diện.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Dùng cú pháp **`var-<variable_name>=value`** để truyền biến dashboard qua URL.
2. Phân biệt **variable name** với **label hiển thị**, đồng thời biết cách truyền nhiều giá trị bằng **tham số lặp lại**.
3. Dùng **`${variable:queryparam}`**, `${__all_variables}` hoặc lựa chọn **Include current template variable values** trong liên kết, khi phiên bản hỗ trợ.
4. Hiểu **lựa chọn hiện tại đã lưu**, URL override, khả năng làm mới danh sách giá trị và tùy chọn **`skipUrlSync`**.
5. Nghiệm thu các tình huống **single-select, multi-select, All, hidden, chained variables, giá trị không còn tồn tại**.
6. Kiểm tra URL encoding, time range, timezone, data source/tenant và quyền khi dùng dashboard links để điều tra sự cố.
7. Đối chiếu ngữ cảnh trong URL với **Explore, Query inspector, Inspect → Data**, tránh kết luận sự cố theo sai biến.
8. Thiết kế liên kết và default có thể tái lập sau Save, reload, chia sẻ và provisioning.

## 2. Vì sao biến dashboard cần được truyền cùng liên kết?

**Dashboard variable** là tên đại diện cho một giá trị người xem chọn để dùng trong query, title, link, transformations hoặc các thành phần dashboard khác. Ví dụ:

- `environment`: `production` hoặc `staging`.
- `cluster`: `cluster-a` hoặc `cluster-b`.
- `service`: `checkout` hoặc `payment`.
- `instance`: một pod hoặc host cụ thể.
- `datasource`: nguồn Prometheus/Loki/Tempo tương ứng, nếu variable loại Data source được cấu hình phù hợp.
- `window`: khoảng tổng hợp tùy chọn như `5m` hoặc `15m`, khi được dùng theo cách data source chấp nhận.

Ví dụ PromQL có biến `service` và `environment`:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Khi mở cùng một dashboard với hai lựa chọn khác nhau, query có thể được nội suy thành **hai bộ lọc khác nhau** dù tên dashboard và đường dẫn không đổi.

Một liên kết muốn phục vụ điều tra phải truyền được **ngữ cảnh đã chọn**, không chỉ chuyển đến cùng trang.

### 2.1. Luồng từ URL đến dữ liệu

```mermaid
flowchart LR
    A["Người gửi chọn environment/service/time"] --> B["Dashboard link hoặc data link"]
    B --> C["URL: var-* và from/to/timezone"]
    C --> D["Grafana đọc và áp lựa chọn biến"]
    D --> E["Nội suy variables trong queries"]
    E --> F["Prometheus / Loki / Tempo"]
    F --> G["Data frames / transformations"]
    G --> H["Panel hiển thị"]
    D -. "Giá trị không khớp / thiếu quyền" .-> I["Sai ngữ cảnh hoặc No data"]
    E -. "Sai label / sai regex" .-> I
```

Nếu query trả *No data*, cần xác định lỗi nằm ở URL, variable options, nhãn của data source, time range hay quyền. **Không thể kết luận backend không có dữ liệu chỉ từ một panel trống sau khi nhấn link.**

## 3. Cú pháp chuẩn: `var-<tên biến>=giá trị`

Grafana nhận các tham số query của URL có tiền tố **`var-`** làm giá trị dashboard variables. Ví dụ variable tên `service` được truyền như sau:

```text
https://grafana.example.com/d/checkout-ops/checkout-operations?var-service=checkout
```

Trong đó:

| Thành phần | Ý nghĩa |
|---|---|
| `https://grafana.example.com` | Địa chỉ Grafana minh họa |
| `/d/checkout-ops/checkout-operations` | Đường dẫn dashboard ví dụ, có UID/slug |
| `?` | Bắt đầu phần query parameters |
| `var-service` | Tên tham số dành cho dashboard variable **service** |
| `checkout` | Giá trị được yêu cầu chọn |

**Không dùng nguyên văn domain/UID minh họa cho hệ thống của bạn.** Hãy lấy URL dashboard thật từ Grafana và kiểm tra variables thực tế.

### 3.1. Truyền nhiều biến trong cùng URL

```text
https://grafana.example.com/d/checkout-ops/checkout-operations?var-environment=production&var-service=checkout&var-cluster=cluster-a
```

Ký tự `&` phân tách các tham số. Không lặp thêm `?` cho từng biến.

URL này yêu cầu chọn:

- `environment = production`.
- `service = checkout`.
- `cluster = cluster-a`.

**Giá trị phải hợp lệ trong các lựa chọn của biến đích**, hoặc được loại biến đó cho phép theo cấu hình. Một tham số URL không thể tạo thêm series Prometheus, log stream Loki hoặc traces Tempo vốn không tồn tại.

### 3.2. Phải dùng tên variable, không dùng label hiển thị

Dashboard có thể cấu hình:

| Thuộc tính | Giá trị |
|---|---|
| Variable name | `service` |
| Label hiển thị | `Dịch vụ cần theo dõi` |
| Current value | `checkout` |

URL đúng:

```text
?var-service=checkout
```

Không nên dùng:

```text
?var-Dịch%20vụ%20cần%20theo%20dõi=checkout
```

Label là chữ để người dùng đọc, có thể thay đổi/ngôn ngữ hóa. Tham số phải dùng **variable name** mà dashboard nhận diện. Tên cũng cần giữ đúng chữ hoa/chữ thường theo cấu hình và cú pháp thực tế, không tự đổi `Service` thành `service`.

### 3.3. Truyền nhiều giá trị cho một biến

Với variable `service` đã bật **Multi-value**, Grafana hỗ trợ **lặp tham số cùng tên**:

```text
?var-service=checkout&var-service=payment
```

Grafana sẽ nhận hai giá trị cho biến `service` theo khả năng và cấu hình của variable.

**Không mặc định** đây là cú pháp tương đương:

```text
?var-service=checkout,payment
```

Chuỗi `checkout,payment` có thể được hiểu là **một giá trị duy nhất** thay vì hai lựa chọn. Khi muốn truyền multi-select, dùng cách lặp query parameter hoặc formatter/link chính thức.

### 3.4. URL encoding là bắt buộc khi giá trị có ký tự đặc biệt

Một tên service hoặc label có thể chứa dấu cách, dấu gạch chéo, ký tự `&`, `+` hoặc unicode. Các ký tự đó có thể mang ý nghĩa đặc biệt trong URL.

Ví dụ:

| Giá trị gốc | Dạng URL-encoded minh họa |
|---|---|
| `payment/api` | `payment%2Fapi` |
| `checkout blue` | `checkout%20blue` |
| `team&a` | `team%26a` |
| `a+b` | `a%2Bb` |

Nếu gửi:

```text
?var-service=team&a
```

phần `&a` có thể bị hiểu thành **tham số URL khác**, khiến giá trị service bị cắt thành `team`.

Trong phần mềm tạo link, nên dùng cơ chế URL/percent-encoding phù hợp; trong Grafana nên ưu tiên **các formatter và chức năng tạo link được hỗ trợ**. Không mã hóa thủ công nhiều lần để tránh tạo ra `%252F` thay cho `%2F`.

## 4. URL còn điều khiển time range và timezone

Dashboard phục vụ điều tra sự cố không chỉ cần đúng service: **thời điểm** cũng là một phần của ngữ cảnh.

Grafana hỗ trợ các tham số thời gian như:

- `from`: cận dưới thời gian.
- `to`: cận trên thời gian.
- `timezone`: timezone của dashboard, khi khả năng được hỗ trợ.
- Một số cách khác như `time` và `time.window` cho cửa sổ quanh một thời điểm.

Ví dụ:

```text
https://grafana.example.com/d/checkout-ops/checkout-operations?var-environment=production&var-service=checkout&from=now-1h&to=now
```

Liên kết này dùng **khoảng tương đối**: mỗi lần mở lại, “một giờ gần nhất” tính theo thời điểm mở, không cố định ở đúng lúc sự cố.

Khi cần tái hiện điều tra một incident đã xảy ra, nên dùng **khoảng tuyệt đối** được tạo từ time picker và link chia sẻ của Grafana, ghi rõ timezone nếu liên quan. Tài liệu Grafana hỗ trợ epoch milliseconds hoặc mốc được công cụ chấp nhận trong `from/to`.

### 4.1. Vì sao time range trượt làm kết quả khác?

Một on-call gửi link lúc 10:30 có `from=now-30m&to=now`. Người nhận mở lúc 13:00 sẽ nhìn khoảng 12:30–13:00, không phải 10:00–10:30. Nếu muốn so sánh chứng cứ, dùng **absolute range** hoặc ghi chính xác mốc sự cố vào báo cáo.

**Khoảng thời gian đúng là điều kiện để dữ liệu đúng ngữ cảnh.** Một variable đúng tên nhưng time range khác có thể trả một bộ series/logs/traces hoàn toàn khác.

### 4.2. Đừng trộn tham số thời gian với tên biến

`from` và `to` là **tham số đặc biệt của dashboard URL**, không phải biến tên `from` và `to` do người dùng tự khai báo:

```text
?var-service=checkout&from=now-15m&to=now
```

Có ý nghĩa khác với:

```text
?var-service=checkout&var-from=now-15m
```

Trường hợp sau chỉ đặt giá trị một dashboard variable tên `from` nếu biến ấy tồn tại, chứ không mặc định điều khiển time picker.

## 5. Default selection: giá trị nào được chọn khi không có `var-`?

Khi không có tham số URL cho một variable, Grafana có thể dùng **lựa chọn hiện tại đã lưu trong dashboard**, các thiết lập của variable, và danh sách options mà data source trả về. Hành vi chi tiết phụ thuộc **loại variable, cách nó được lưu/refresh và phiên bản Grafana**.

Cần phân biệt:

| Khái niệm | Bản chất | Câu hỏi kiểm chứng |
|---|---|---|
| **Variable definition** | Tên, loại, query/options, multi-value, Include All, refresh | Những giá trị nào được phép chọn? |
| **Current/saved selection** | Giá trị được lưu như lựa chọn hiện tại của dashboard | Không có URL override, mở lại sẽ chọn gì? |
| **URL-supplied selection** | Giá trị đến từ `var-name=value` | Mở URL cụ thể thì chọn đúng giá trị chưa? |
| **Available options tại thời điểm mở** | Tập giá trị variable query trả từ data source | Giá trị đã lưu hoặc URL còn nằm trong danh sách không? |
| **Dependent/chained variable** | Tập giá trị phụ thuộc lựa chọn của variable khác | Đổi environment làm service nào hợp lệ? |
| **URL sync policy** | `skipUrlSync` và quy tắc lưu/đọc giá trị URL | Có cho URL điều khiển biến này không? |

**Không nên hứa rằng một biến luôn tự chọn giá trị đầu tiên** hoặc luôn giữ giá trị cũ trong mọi tình huống. Cách đúng là **Save với lựa chọn mong muốn, sau đó mở lại dashboard không kèm tham số và đọc kết quả thực**.

### 5.1. Ví dụ nguồn, mặc định và liên kết

Giả sử dashboard thử nghiệm có:

| Variable | Giá trị đã lưu | URL gửi đi | Kỳ vọng |
|---|---|---|---|
| `environment` | `staging` | `var-environment=production` | Ưu tiên ngữ cảnh `production` nếu variable cho phép URL và giá trị hợp lệ |
| `service` | `payment` | `var-service=checkout` | Chọn `checkout` nếu hợp lệ trong environment đang chọn |
| `cluster` | `cluster-a` | Không có `var-cluster` | Dùng lựa chọn mặc định/được lưu theo chính sách của instance |

Liên kết trên **chưa chắc tái hiện ngữ cảnh hoàn chỉnh** nếu `cluster-a` không tồn tại trong production hoặc filter service phụ thuộc cluster. Khi phụ thuộc tồn tại, cần truyền đủ biến hoặc xác minh rằng giá trị fallback sau refresh là phù hợp.

### 5.2. Lưu default cần Save dashboard

Cách kiểm tra thông dụng:

1. Mở dashboard có quyền chỉnh sửa.
2. Chọn giá trị mặc định mong muốn ở các variable dropdowns.
3. **Save dashboard** theo UI của phiên bản; nếu có tùy chọn lưu current variable values, chọn cách lưu phù hợp.
4. Mở lại dashboard bằng **URL sạch**, không có `var-...` cũ từ bookmark.
5. Kiểm tra dropdowns, queries và data frames.
6. Thử bằng tài khoản khác có quyền xem để biết hành vi của người nhận.

**Thay dropdown rồi copy URL** không đồng nghĩa **đã lưu default cho mọi lần mở dashboard**. URL có thể chỉ mang lựa chọn tạm thời cho người nhận liên kết đó.

### 5.3. Lựa chọn hiện tại trong dashboard JSON

Ở một số schema/dashboard versions, thông tin variable nằm trong phần `templating.list` hoặc cấu trúc tương ứng. Fragment **minh họa khái niệm**, không phải JSON dashboard hoàn chỉnh để import:

```json
{
  "templating": {
    "list": [
      {
        "name": "service",
        "type": "custom",
        "current": {
          "text": "checkout",
          "value": "checkout"
        },
        "skipUrlSync": false
      }
    ]
  }
}
```

Cần kiểm tra JSON thực được Grafana xuất ra ở phiên bản đang dùng:

- `name` là tên dùng trong `var-service`.
- `current` có thể lưu lựa chọn hiện tại; với multi-value có thể là danh sách.
- `skipUrlSync` quyết định chính sách đồng bộ URL theo cấu hình.
- Các fields khác như `options`, `query`, `refresh`, `multi`, `includeAll` thay đổi theo loại biến và schema.

**Không sửa JSON production dựa trên một fragment minh họa rồi mặc định đã thành công.** Cần Save/provision/readback trên instance thật, xem liệu tên/value còn hợp lệ sau khi query options được refresh.

## 6. Thứ tự ảnh hưởng: URL, giá trị đã lưu, options và phụ thuộc

Đây là chỗ gây nhiều lỗi nhất vì có **nhiều cơ chế cùng tác động**.

Một cách suy nghĩ an toàn:

1. Dashboard có **định nghĩa variable** và có thể có **lựa chọn đã lưu**.
2. URL có thể mang một giá trị tường minh cho variable **được phép đồng bộ qua URL**.
3. Variable dạng Query có thể phải **làm mới options** khi dashboard mở hoặc khi time range đổi, tùy cấu hình Refresh.
4. Với chained variables, thay parent như `environment` có thể làm đổi toàn bộ options của child như `service`.
5. Grafana dùng các giá trị khả dụng theo logic của phiên bản và trình bày kết quả cho người xem.

**Điều cần nghiệm thu là trạng thái cuối sau khi load/refresh**, không chỉ chuỗi ký tự nhìn thấy trong URL.

### 6.1. Ma trận các trường hợp thường gặp

| Trường hợp | Kỳ vọng cần thử | Rủi ro |
|---|---|---|
| URL không chứa `var-service` | Lựa chọn đã lưu hoặc fallback của biến | Saved default không như dự kiến |
| URL có `var-service=checkout` | Chọn `checkout` nếu hợp lệ và được URL sync | Biến không tồn tại, giá trị không hợp lệ |
| URL có hai `var-service` | Multi-select hai giá trị nếu biến hỗ trợ | Biến đang single-select |
| URL yêu cầu một giá trị đã xóa khỏi options | Cách fallback của phiên bản/loại biến | Query trống hoặc lựa chọn khác |
| URL truyền child nhưng parent chưa đúng | Child có thể bị refresh theo parent | Child bị loại khỏi tập hợp lệ |
| Dashboard variable bị Hidden | Người xem không thấy dropdown để tự kiểm tra | Filter sai mà UI không cho thấy |
| Variable có `skipUrlSync=true` | Không đồng bộ/không cho URL điều khiển theo cấu hình | Người gửi tưởng URL override có hiệu lực |
| URL không truyền time range | Time range từ dashboard/current state | Xem sai giai đoạn sự cố |
| URL có `var-datasource` | Chọn nguồn data source nếu variable đó được hỗ trợ | Đổi backend/tenant ngoài ngữ cảnh mong muốn |

Nếu một điều chưa được xác minh trên phiên bản của tổ chức, ghi **“chưa xác minh”** thay vì khẳng định một thứ tự fallback cụ thể.

### 6.2. Query variables có options động

Ví dụ variable `service` lấy giá trị từ Prometheus labels. Trong một môi trường, nó có thể trả `checkout, payment, inventory`; môi trường khác không có `inventory`.

Khi query variable được refresh, một giá trị đã lưu có thể **không còn phù hợp**. Cần kiểm tra:

- Variable query có lọc theo `environment` hoặc `cluster` không?
- Refresh là **On dashboard load** hay **On time range change**, nếu UI hỗ trợ các lựa chọn ấy?
- Data source có quyền và còn retention để trả options không?
- Giá trị trong URL có nằm trong options mới không?
- Nếu không, Grafana phiên bản hiện tại xử lý selection ra sao?
- Panel dùng biến như một literal hay regex, và có trả dữ liệu kỳ vọng không?

**Options là dữ liệu phụ thuộc thời gian/hạ tầng**, không phải danh sách bất biến. Một link từng hoạt động có thể không còn phù hợp sau khi service đổi tên hoặc rời cluster.

## 7. Hidden variables và trường hợp mặc định All

Biến **Hidden** (nếu loại biến/phiên bản hỗ trợ) vẫn có thể ảnh hưởng queries dù người xem không thấy dropdown. Vì thế nó là nguồn lỗi rất khó nhận ra.

Tài liệu Grafana hướng dẫn tình huống **Include All + Hidden**: nếu ẩn variable trước khi chọn/lưu All, có thể không nhận được mặc định All như mong muốn, mà chỉ chọn giá trị đầu tiên.

### 7.1. Cách xác nhận All là mặc định cho biến ẩn

1. Tạm cấu hình variable để **hiển thị phía trên dashboard**.
2. Bật **Include All option** nếu cần.
3. Tại dropdown, chọn **All**.
4. **Save dashboard** để lưu lựa chọn.
5. Quay lại phần cấu hình, đổi Display thành **Hidden**.
6. **Save dashboard lần nữa**.
7. Mở lại URL sạch bằng người dùng mục tiêu và kiểm tra kết quả query.

Đây là quy trình được tài liệu Grafana mô tả; vẫn phải kiểm tra theo phiên bản đang dùng. **Không dùng Hidden làm bằng chứng về tính an toàn**: giá trị biến vẫn có thể tác động truy vấn, và quyền truy cập dữ liệu phải được quản lý riêng ở data source/backend.

### 7.2. All có thể nghĩa “mọi option”, không phải mọi dữ liệu trong backend

Một query variable có thể chỉ liệt kê services thuộc môi trường được chọn. Khi người dùng chọn All:

- Có thể là **tất cả options hiện có** sau filter.
- Không nhất thiết là mọi service trong tổ chức hoặc mọi tenant.
- Nếu danh sách options không đầy đủ do lỗi query/quyền/time range, All cũng không thể khôi phục dữ liệu đã bị bỏ.
- Nếu có **Custom all value** như `.*`, phải hiểu data source sẽ nội suy ra sao và phạm vi lọc có mở rộng quá mức không.

Không đặt tên panel “All production services” nếu thực tế variable query chỉ chọn một namespace mà title không nêu.

## 8. Multi-select, Include All và cách nội suy đúng trong Prometheus

Một URL có thể truyền nhiều giá trị nhưng **query backend vẫn phải dùng đúng cú pháp**.

### 8.1. PromQL exact match và regex match

Với single-select:

```promql
up{job="$service"}
```

Có thể phù hợp nếu `$service` được dùng như **một giá trị nhãn chính xác** và tên nhãn thật là `job`.

Với Multi-value hoặc Include All, nên dùng **regex match**:

```promql
up{job=~"${service:regex}"}
```

Grafana hỗ trợ nội suy nhiều giá trị cho Prometheus thành regex phù hợp và escaping tương ứng. Ví dụ chọn `checkout` và `payment` có thể tạo pattern tương ứng hai lựa chọn. Cần kiểm tra query thực sau nội suy, không tự đoán dấu ngoặc hoặc cách escape của phiên bản.

**Bẫy:**

```promql
up{job="$service"}
```

có thể không khớp nếu `$service` nội suy thành một biểu thức regex nhiều lựa chọn nhưng selector vẫn dùng toán tử exact `=`.

### 8.2. Custom All value phải được thiết kế cẩn trọng

Theo tài liệu Grafana:

- Nếu **Custom all value trống**, Grafana định dạng kết hợp các options theo cơ chế của data source.
- Nếu đặt Custom all value (chẳng hạn `.*`), nó được dùng như giá trị custom và **không được escape tự động** theo cách thông thường; phải tự bảo đảm cú pháp và phạm vi hợp lệ.

Ví dụ:

```promql
up{job=~"${service:regex}", environment="production"}
```

Nếu Custom all value là `.*`, selector `job=~".*"` có thể mở rộng hơn tập options hiện trong dropdown. Cần kiểm tra tenant/environment và labels còn lại, performance/cardinality và quyền.

**Không dùng regex All thay thế phân quyền.** URL do người dùng thay đổi không thể làm dữ liệu trái phép trở thành hợp lệ; data source và backend cần thực thi authorization thật.

### 8.3. Phân biệt chọn All và truyền nhiều giá trị

Hai tình huống không hoàn toàn giống:

```text
?var-service=checkout&var-service=payment
```

và một liên kết tạo bởi Grafana khi variable đang chọn **All** (có thể mang `var-service=All` theo formatter được hỗ trợ).

Trường hợp đầu là **hai lựa chọn tường minh**. Trường hợp sau phụ thuộc **Include All, Custom all value và options hiện hành**. Nếu có service mới, tập All có thể thay đổi, trong khi liên kết chọn hai service tường minh vẫn giữ hai tên ấy.

Khi chia sẻ để tái hiện một incident cụ thể, chọn các services cần điều tra một cách tường minh thường dễ kiểm chứng hơn, trừ khi mục tiêu là **theo dõi mọi service hiện hành**.

## 9. Chained variables: parent thay đổi làm default child khó dự đoán

Một dashboard thường có biến phụ thuộc:

```text
environment -> cluster -> namespace -> service -> instance
```

Ví dụ:

- `environment=production` ⇒ `cluster-a, cluster-b`.
- `environment=staging` ⇒ `cluster-test`.
- `service` được lấy theo `environment` và `cluster` đã chọn.
- `instance` được lấy theo `service` và `namespace`.

```mermaid
flowchart TD
    E["environment"] --> C["cluster"]
    C --> N["namespace"]
    N --> S["service"]
    S --> I["instance"]
    E --> S
    S --> Q["PromQL/LogQL/panels"]
    I --> Q
    U["URL var-* parameters"] --> E
    U --> C
    U --> S
```

### 9.1. Ví dụ nguồn options của Prometheus

Một số Grafana Prometheus query-variable configurations hỗ trợ **classic variable query syntax** dạng:

```text
label_values(up{environment="$environment"}, job)
```

Cú pháp `label_values(...)` ở đây là **truy vấn lấy options của Grafana template variable**, **không phải biểu thức PromQL chuẩn** để dán vào Prometheus expression browser. Nó minh họa rằng options của `service`/`job` có thể phụ thuộc `environment`.

Trong lab phải kiểm tra:

- Metric `up` có nhãn `environment` và `job` thật không?
- Variable type Query có hỗ trợ loại query muốn dùng không?
- Variable parent có được tạo và tham chiếu đúng tên chưa?
- Query options chạy lại lúc nào?
- Namespace/service names có trùng giữa clusters hay không?

### 9.2. URL truyền child thiếu parent

Ví dụ nguy hiểm:

```text
?var-service=checkout
```

Nếu dashboard đã lưu default `environment=staging`, người nhận có thể thấy `checkout` của staging hoặc không có kết quả, trong khi người gửi đang điều tra checkout ở production.

Liên kết an toàn hơn:

```text
?var-environment=production&var-cluster=cluster-a&var-service=checkout
```

Tuy nhiên **vẫn phải thử** vì sự hiện diện của các variables, tên nhãn và refresh order phụ thuộc dashboard thực. Link truyền đầy đủ ngữ cảnh **không thể thay việc xác nhận options cuối**.

### 9.3. Parent thay đổi có thể làm selection child không hợp lệ

Giả sử `service=payment` chỉ tồn tại trên `cluster-a`. Người gửi thay URL sang `cluster-b` nhưng vẫn để `var-service=payment`.

Hành vi cuối có thể là:

- Không còn giá trị `payment` trong danh sách.
- Grafana chọn một fallback hợp lệ khác.
- Dashboard query trả *No data*.
- Variable refresh và query options thể hiện một trạng thái riêng của phiên bản.

Không suy đoán cụ thể. Hãy **mở link từ một phiên đăng nhập/URL sạch**, chờ variable options cập nhật, đọc dropdown và chạy Inspect Query để biết bộ lọc cuối cùng.

### 9.4. Thiết kế defaults có ý nghĩa theo cấp

Một chiến lược vận hành hữu ích:

1. Mỗi biến parent có default **ổn định và hợp lệ**.
2. Mỗi child có options phụ thuộc đúng parent.
3. Nếu dùng All, phạm vi All được giải thích.
4. Khi môi trường không có dữ liệu, panel hiển thị *No data* thay vì tự chọn dữ liệu của môi trường khác.
5. Truy vấn cross-source dùng mapping labels một cách tường minh.
6. Liên kết điều tra mang đủ ngữ cảnh tối thiểu.

Khi có nhiều clusters/tenants, không chọn default `production` chỉ vì “cần xem production”; việc mặc định phải dựa vào quyền người dùng, mục tiêu dashboard và sự an toàn của hành động.

## 10. Tạo liên kết trong Grafana: đừng nối URL bằng trực giác

Grafana cung cấp cơ chế **dashboard links**, **panel links/data links** và các formatter cho variables. Khi hỗ trợ trong phiên bản hiện tại, chúng giúp giữ đúng ngữ cảnh hơn so với việc nối chuỗi URL thủ công.

### 10.1. Dashboard link mang theo variables hiện tại

Khi tạo dashboard link, Grafana có lựa chọn kiểu **Include current template variable values**; chọn nếu muốn người dùng sang dashboard đích với lựa chọn liên quan hiện tại. Đồng thời có thể chọn mang time range nếu dashboard links hỗ trợ.

Kiểm tra:

- Dashboard đích có biến **cùng tên** hoặc đã được mapping đúng.
- Giá trị của nguồn hợp lệ trong options của đích.
- Source/destination có cùng ý nghĩa service/environment, kể cả khi data sources khác.
- Link có truyền thời gian cần thiết.
- Không đưa các variables không liên quan hoặc nhạy cảm vào link.

Một link được mở đúng dashboard **chưa chắc** chọn đúng service.

### 10.2. Formatter `:queryparam`

Grafana hỗ trợ formatter:

```text
${service:queryparam}
```

Giả sử variable `service` đang chọn `checkout` và `payment`, formatter tạo dạng:

```text
var-service=checkout&var-service=payment
```

Ví dụ một data link dùng hai variables:

```text
/d/target-uid/target-dashboard?${service:queryparam}&${environment:queryparam}
```

**Chú ý:** `:queryparam` có thể tạo dấu `&` **giữa các giá trị của một biến**, nhưng không tự thêm `&` **giữa hai biến khác nhau**. Vì vậy trong mẫu trên phải có `&` tường minh giữa hai formatter.

Các biểu thức trên là **cú pháp Grafana variable formatting trong nơi hỗ trợ interpolation**, không phải JavaScript template strings. Không nên copy sang một hệ thống tạo URL khác mà chưa xử lý đúng cú pháp và escaping.

### 10.3. Formatter `${__all_variables}`

Grafana cung cấp biến built-in:

```text
${__all_variables}
```

trong những ngữ cảnh hỗ trợ, dùng để mang các variables hiện tại qua URL. Nó tiện khi hai dashboards có tập variables tương thích, nhưng có thể **truyền quá nhiều thông tin** hoặc gây tham số không phù hợp ở dashboard đích.

Khi mục tiêu chỉ cần ba biến `environment/cluster/service`, cân nhắc truyền **chọn lọc**, đặc biệt nếu có variables chứa định danh môi trường hoặc các giá trị nội bộ không nên xuất hiện trong URL chia sẻ.

### 10.4. Khác tên biến giữa dashboard nguồn và đích

Nguồn dùng variable tên `service`, đích dùng tên `app`. Một link kiểu:

```text
?${service:queryparam}
```

sẽ tạo `var-service=...`, không tự động biến thành `var-app=...`.

Nếu cả hai được thiết kế cho **single value** và đã xác minh cách nội suy/encoding, có thể mapping một giá trị sang tên variable đích:

```text
?var-app=${service:percentencode}
```

Với **multi-select**, một chuỗi percent-encoded của danh sách giá trị **không nhất thiết** tương đương những tham số `var-app` lặp lại. Cần có quy trình mapping đúng từng giá trị hoặc chuẩn hóa tên variable giữa hai dashboards. Trong những hệ thống có nhiều dashboard, thống nhất **variable names và semantics** thường tiết kiệm công sức hơn việc tạo từng URL phức tạp.

### 10.5. Khi nào dùng `:raw`?

Formatter `:raw` bỏ escaping/định dạng đặc thù của data source. Nó có ích trong một số mẫu query/link được kiểm soát, nhưng **không phải lựa chọn an toàn mặc định** khi tạo URL hoặc regex.

Nếu giá trị chứa `&`, dấu cách, ký tự regex hay ký tự của ngôn ngữ truy vấn, dùng raw sai chỗ có thể làm hỏng URL hoặc thay đổi phạm vi lọc. Ưu tiên `:queryparam` cho query parameters, hoặc formatter/URL-encoding phù hợp của nơi nhận.

## 11. Chính sách `skipUrlSync` và các biến không nên điều khiển qua URL

Tài liệu Grafana mô tả `skipUrlSync` trong định nghĩa variable. Khi được đặt `true`, giá trị của variable **không đồng bộ thành tham số `var-` trong URL**; tài liệu còn nêu cách này hữu ích để tránh việc người dùng override một variable qua URL.

Ví dụ minh họa một variable:

```json
{
  "name": "environment",
  "type": "custom",
  "skipUrlSync": true
}
```

Đây **không phải định nghĩa variable đầy đủ**; chỉ minh họa chính sách. Tùy phiên bản và UI, lựa chọn điều khiển URL sync có thể được cấu hình qua dashboard JSON hoặc phần cài đặt tương ứng.

**Điều phải kiểm tra:**

1. Variable đó có thật và được phép nhận giá trị qua URL không?
2. Khi người xem đổi dropdown, URL có còn xuất hiện `var-environment` không?
3. Khi mở URL cố tình thêm `var-environment=production`, dropdown/query có thực sự đổi không?
4. Có bị provisioning ghi lại cấu hình khác với bản vừa sửa không?

**Constant variables** thường có `skipUrlSync=true` theo mặc định vì giá trị được thiết kế cố định. Nhưng một biến “không đồng bộ URL” **không phải cơ chế phân quyền dữ liệu**. Đừng dựa vào nó để bảo vệ secrets hoặc tenant isolation; authorization phải nằm ở Grafana/backend.

### 11.1. Không đưa dữ liệu nhạy cảm vào URL

URL có thể xuất hiện trong:

- Lịch sử trình duyệt/bookmarks.
- Log proxy, truy cập ứng dụng và công cụ giám sát.
- Ảnh chụp màn hình, tài liệu/chats khi chia sẻ.
- Một số ngữ cảnh điều hướng/truyền liên kết tới hệ thống khác.

Vì vậy **không đặt access token, API key, mật khẩu, session secret hoặc dữ liệu khách hàng nhạy cảm trong variable URL**. Chọn service/cluster thông thường có thể chấp nhận theo chính sách nội bộ, nhưng vẫn phải biết giá trị nào không được công bố.

Ngoài ra, **thay `var-environment=production` không thể vượt qua phân quyền**: nếu người dùng không được phép query production, data source/backend phải từ chối hoặc không trả dữ liệu. Không dùng biến/URL làm rào chắn bảo mật.

## 12. Dashboard có nhiều data sources: biến “service” có thể có tên khác nhau

Khi một dashboard kết hợp Prometheus, Loki và Tempo, cùng một khái niệm “dịch vụ checkout” có thể được biểu diễn bằng labels khác nhau:

| Data source | Cách biểu diễn thường gặp | Ví dụ minh họa |
|---|---|---|
| **Prometheus** | `service`, `job` hoặc nhãn instrumentation riêng | `service="checkout"` |
| **Loki** | `service_name` hoặc label log pipeline tùy cấu hình | `service_name="checkout"` |
| **Tempo/OTel** | Resource attribute như `service.name` | `resource.service.name = "checkout"` |

Không mặc định có mapping tự động giữa ba nguồn. Variable URL chỉ mang **giá trị lựa chọn**; query của mỗi data source phải sử dụng đúng **label name, type và cú pháp**.

### 12.1. Ví dụ Prometheus và Loki cùng dùng một giá trị

**PromQL:**

```promql
sum(
  rate(
    http_server_requests_total{
      service=~"${service:regex}",
      environment="$environment"
    }[$__rate_interval]
  )
)
```

**LogQL:**

```logql
{service_name=~"${service:regex}", environment="$environment"} |= "timeout"
```

Cả hai chỉ đúng nếu:

- Service names và environment values **tương đương** giữa hai nguồn.
- Labels `service`, `service_name`, `environment` thực sự có trong từng source.
- Variable multiselect/All được nội suy đúng regex.
- User có quyền query cả hai data sources.
- Time range của metrics và logs cùng khoảng sự cố.

Nếu Prometheus `checkout` tương ứng Loki `checkout-api`, truyền `var-service=checkout` thôi chưa đủ. Cần **mapping tên rõ ràng** bằng variable multi-property, nguồn chuẩn hóa hoặc quy tắc liên kết phù hợp nếu phiên bản hỗ trợ.

### 12.2. Tempo và TraceQL có yêu cầu ngữ nghĩa riêng

Ví dụ TraceQL chỉ rõ service:

```traceql
{ resource.service.name = "checkout" }
```

Đây là biểu thức minh họa. Việc nội suy một variable đa giá trị vào TraceQL **không mặc định giống toán tử regex của PromQL**; phải kiểm tra khả năng của Tempo data source/phiên bản và cú pháp TraceQL tương ứng.

Trong luồng điều tra sự cố:

1. Từ dashboard metrics có `var-service=checkout`, mở Explore/logs cùng service.
2. Dùng log có trace ID (nếu đã instrument) để mở đúng trace trong Tempo.
3. Kiểm tra trace vẫn nằm trong retention và người dùng có quyền.
4. Giữ time range hợp lý quanh sự kiện, không chỉ đổi filter service.

Một URL biến thành công không tự bảo đảm traces tồn tại hoặc được ingest.

## 13. Deep link phục vụ incident: cần giữ đủ ngữ cảnh

### 13.1. Tình huống

Lúc 10:12 UTC, lỗi 5xx tăng trên `checkout` của `production/cluster-a`. Người trực muốn gửi một link để đồng nghiệp:

- Mở đúng dashboard.
- Xem đúng service/environment/cluster.
- Giữ thời gian 10:00–10:30 UTC.
- Có thể click sang logs và traces liên quan.

### 13.2. Quy trình tạo link có thể tái hiện

1. Mở đúng dashboard trong Grafana.
2. Chọn `environment=production`, `cluster=cluster-a` và `service=checkout` bằng dropdown thực.
3. Dùng time picker đặt **absolute range** quanh incident.
4. Xác nhận URL và các biến hiển thị đúng.
5. Dùng **Share / Copy link** hoặc Dashboard Link của phiên bản hiện hành; nếu cần, chọn cách mang theo **current variable values** và time range.
6. Dán link vào **một phiên mở mới** có quyền tương tự người nhận.
7. Đọc lại ba dropdowns và time range; đừng tin mỗi chuỗi URL.
8. Chạy Query inspector ở một panel kiểm tra để xác nhận query cuối lọc đúng service.
9. Nhấp sang Loki/Tempo và kiểm tra quyền/nhãn/trace ID.
10. Gửi kèm một câu mô tả ngữ cảnh trong incident ticket, phòng khi link bị sửa hoặc state không còn hợp lệ.

Ví dụ URL khái niệm:

```text
https://grafana.example.com/d/checkout-ops/checkout-operations?var-environment=production&var-cluster=cluster-a&var-service=checkout&from=now-30m&to=now&timezone=utc
```

Ví dụ trên **chưa cố định sự cố trong quá khứ** vì còn `now-30m`. Để tái hiện chính xác, dùng link với **absolute timestamps** do Grafana tạo tương ứng cửa sổ 10:00–10:30 UTC.

### 13.3. Liên kết có thể đúng cú pháp nhưng vẫn sai nghiệp vụ

| Đường dẫn | Điều thiếu | Hậu quả |
|---|---|---|
| Chỉ có dashboard UID | Không có variables/time range | Mở default khác ý định |
| Có `var-service`, thiếu environment | Phạm vi service không duy nhất | Xem service ở môi trường sai |
| Có `var-environment`, child service không hợp lệ | Phụ thuộc biến chưa đồng bộ | No data hoặc fallback khác |
| Có service, dùng `from=now-1h` | Khoảng tương đối trượt | Không tái hiện sự cố cũ |
| Có multi-values nối bằng dấu phẩy | Không lặp `var-service` | Có thể chọn sai một giá trị |
| Có tham số chứa `&` chưa encode | URL bị tách tham số | Giá trị service bị cắt |
| URL đúng, thiếu quyền Tempo | Trace link không mở | Cần phân quyền đích, không sửa URL bằng secret |

## 14. Kiểm tra sự lựa chọn thực tế bằng Explore và Inspect

Khi người nhận báo “dashboard không đúng”, hãy tách **lỗi lựa chọn** khỏi **lỗi query** và **lỗi dữ liệu**.

### Bước 1 — Ghi lại URL và định nghĩa variable

Ghi:

- Dashboard UID, organization/instance.
- Danh sách tham số `var-*` và giá trị.
- Có `from/to/timezone` hay không.
- Tên variable trong dashboard, labels hiển thị.
- Single/multi/All, hidden, refresh, chained relationships.
- `skipUrlSync` và các cấu hình được phép xem.

Không ghi secrets hoặc thông tin nhạy cảm vào ticket.

### Bước 2 — Xác minh dropdown sau khi tải xong

Mở dashboard từ URL, kiểm tra những giá trị **thực được chọn sau refresh**, không chỉ giá trị mong muốn trong link. Nếu variable bị ẩn, dùng quyền chỉnh sửa để xem cấu hình/selection hoặc thử ở môi trường lab.

Với chained variables, thay parent có thể khởi động lại query options của child. Cần kiểm tra parent/child theo thứ tự phụ thuộc.

### Bước 3 — Kiểm tra query thực được gửi

Trong một panel Prometheus:

- Mở **Query inspector** để xem request/query sau khi Grafana áp variables, tùy thông tin UI cung cấp.
- So selector service/environment với lựa chọn dropdown.
- Xem regex dành cho multi-select có hợp lệ không.
- So Instant/Range, time range và step.
- Xác nhận backend không trả lỗi/quyền từ chối.

Nếu query sau nội suy là `service="payment"` trong khi link yêu cầu `checkout`, vấn đề cần điều tra nằm ở variable/mapping/URL chứ không phải dữ liệu checkout.

### Bước 4 — Inspect → Data

Xem data frames trả về:

- Labels series có phải service/cluster/environment mong đợi?
- Field values có đơn vị/semantics đúng?
- Transformations có lọc lại service hoặc đổi nhóm không?
- Có series trống, null, No data hay query error?
- Một panel repeating có đang lặp theo biến khác không?

Một panel có tên “Checkout” nhưng series labels thực là `payment` là **sai ngữ cảnh nghiêm trọng**, kể cả biểu đồ có dữ liệu.

### Bước 5 — So với query độc lập trong Explore

Chạy query với **label cố định** để kiểm chứng:

```promql
up{job="checkout", environment="production"}
```

Đây chỉ là ví dụ; tên label/metric phải có thật. So với query dùng variable:

```promql
up{job=~"${service:regex}", environment="$environment"}
```

Cần chọn cùng time range và data source. Nếu query cố định có dữ liệu còn query qua variable không có, kiểm tra interpolation/option values; không kết luận target down trước khi giải quyết việc lọc sai.

### Bước 6 — Phân loại nguyên nhân

| Triệu chứng | Giả thuyết cần kiểm chứng | Khắc phục theo bằng chứng |
|---|---|---|
| Link mở service mặc định khác | URL không mang `var-service`, sai name, URL sync disabled | Tạo link bằng formatter/current values; kiểm tra config |
| Chọn một service đúng nhưng multi-select sai | Dùng dấu phẩy thay vì lặp tham số | Dùng repeated `var-service` hoặc `:queryparam` |
| All chỉ thấy một service | Hidden/All chưa lưu đúng, options thiếu, custom all sai | Hiện biến, chọn All, Save; kiểm tra options |
| URL có service đã xóa | Variable query không trả option đó | Chỉnh link, mapping hoặc định nghĩa options |
| Child biến chọn sai | Parent biến không truyền hoặc refresh khác | Mang đủ context và kiểm thử chained variables |
| URL có `var-` nhưng variable không đổi | `skipUrlSync`, sai tên, loại biến hoặc giới hạn phiên bản | Kiểm tra definition và hành vi thực |
| Panel có query data nhưng không đúng service | Variable filters, transformations hoặc labels khác | Query inspector và Inspect Data |
| Query Prometheus trống khi multi-value | Selector dùng `=` thay vì `=~` | Sửa matcher PromQL và escaping |
| Link logs/trace không tương ứng | Nhãn Prometheus/Loki/Tempo không được mapping | Ánh xạ labels và kiểm tra trace ID |
| Link bị sai khi chứa ký tự đặc biệt | Chưa percent-encode hoặc encode hai lần | Dùng formatter/URL builder đúng |
| Mở lại ngày sau khác kết quả | Time range tương đối | Dùng absolute time range cho incident |
| Viewer không xem được | Quyền folder/data source/backend khác người gửi | Cấp quyền theo chính sách, không nhúng token |

## 15. Biến mặc định và lựa chọn URL phải được kiểm thử như một giao diện

Một dashboard dùng trong vận hành nên có **test cases** cho variables giống như một ứng dụng có đầu vào.

### 15.1. Bộ kiểm thử đề xuất

| Mã | Đầu vào | Kết quả cần quan sát |
|---|---|---|
| **T01** | Mở URL sạch không có `var-*` | Đúng default được lưu theo chính sách |
| **T02** | `var-service=checkout` | Dropdown và query chọn checkout |
| **T03** | `var-service=payment` | Dropdown và query chọn payment |
| **T04** | `var-service=checkout&var-service=payment` | Chọn đúng hai giá trị ở biến Multi-value |
| **T05** | Chọn All và Copy link bằng Grafana | Kết quả là tập options mong đợi, không sai scope |
| **T06** | Một giá trị chứa `/` hoặc dấu cách | URL encoded và nội suy đúng |
| **T07** | URL có giá trị không còn tồn tại | Fallback/No data được ghi đúng theo phiên bản |
| **T08** | Parent `environment` đổi | Child `cluster/service` có options và lựa chọn hợp lệ |
| **T09** | Hidden variable có default All | Sau Save/reload vẫn lọc đúng All |
| **T10** | Variable `skipUrlSync=true` | URL không làm thay đổi lựa chọn trái policy |
| **T11** | Link kèm `from/to` tuyệt đối | Mở lại giữ đúng cửa sổ sự cố |
| **T12** | Link kèm `from=now-1h` | Nhận biết đây là cửa sổ trượt |
| **T13** | Link từ dashboard A sang B | Giá trị, tên biến và time range không bị mất |
| **T14** | Viewer khác mở link | Có quyền; đúng variables/series/tenant |
| **T15** | Biến multi-select sang Loki/Prometheus | Regex/labels đúng từng data source |
| **T16** | Save, reload hoặc provisioning dashboard | Defaults, options và URL sync còn đúng |

Những trường hợp chưa thực thi phải ghi **NOT TESTED**; không ghi PASS chỉ vì URL nhìn đúng cú pháp.

### 15.2. Tiêu chí “default tốt” không chỉ là chọn đúng lần đầu

Một lựa chọn mặc định có chất lượng khi:

- Hợp lệ với options hiện có và quyền của đối tượng xem.
- Không làm dashboard vô tình nhìn sai môi trường.
- Có ý nghĩa khi time range thay đổi.
- Không làm query quá rộng/tốn tài nguyên ngoài dự tính.
- Khi option bị xóa hoặc source bị lỗi, có trạng thái rõ ràng.
- Có thể tái hiện qua URL sạch và dashboard được deploy lại.
- Nếu biến bị Hidden, vẫn có cách kiểm tra/debug với quyền phù hợp.

Đừng chọn default “All” chỉ để dashboard không trống. All có thể tạo query high-cardinality, làm tăng độ trễ hoặc gộp sai môi trường khi custom all không được ràng buộc.

## 16. Bài thực hành: truyền biến từ dashboard tổng quan đến điều tra

### Điều kiện lab

Có Grafana và quyền chỉnh sửa một dashboard thử, một Prometheus data source đã hoạt động. Loki và Tempo là mở rộng nếu có dữ liệu. Không dùng secret, token hoặc thông tin sản xuất nhạy cảm trong URL. Nếu tên metric/labels trong ví dụ không có thật, thay bằng dữ liệu đã xác minh trong Explore.

### Phần A — Thiết kế variables

1. Tạo variable `environment` kiểu Custom với hai options `production` và `staging` (hoặc hai môi trường lab được phép).
2. Tạo variable `service` kiểu Query hoặc Custom với ít nhất `checkout` và `payment` nếu lab có dữ liệu tương ứng.
3. Với variable `service`, bật **Multi-value** và **Include All** để kiểm thử.
4. Tạo panel Prometheus với query dùng `service=~"${service:regex}"` và label environment phù hợp.
5. Chạy query riêng trong Explore, xác nhận các labels đang dùng thực sự tồn tại.
6. Lưu dashboard với một cặp default cụ thể, chẳng hạn `environment=staging, service=payment` trong lab.

### Phần B — Kiểm tra URL override

1. Mở dashboard bằng **URL sạch**; ghi default thực tế.
2. Thêm `?var-environment=production&var-service=checkout` vào URL phù hợp, hoặc dùng `&` nếu URL đã có query params.
3. Mở lại, kiểm tra dropdowns và Query inspector.
4. Thử URL multi-select `var-service=checkout&var-service=payment`.
5. Thử một tên service có ký tự đặc biệt trong môi trường giả lập an toàn; kiểm tra encoding.
6. Thử URL có variable name sai; xác nhận vì sao nó không điều khiển đúng dropdown.
7. Thử xóa tham số URL và mở lại để so với lựa chọn đã Save.

### Phần C — Kiểm tra Include All và Hidden

1. Chọn All khi variable đang hiển thị.
2. Save dashboard, reload và xác nhận All có hiệu lực.
3. Đổi Display thành Hidden, Save lần nữa.
4. Mở URL sạch; trong cấu hình/Inspect, xác nhận query áp tập options mong muốn.
5. Thử Custom all value trong dashboard lab khi có lý do, phân tích vì sao nó có thể làm rộng bộ lọc Prometheus.
6. Hoàn tác nếu cấu hình All khiến query vượt phạm vi/cost mong muốn.

### Phần D — Chained variables và links

1. Tạo một biến parent như `environment` và child `service` có options phụ thuộc parent nếu data source hỗ trợ.
2. Kiểm tra URL có đủ parent+child và URL chỉ có child.
3. Tạo Dashboard Link từ dashboard A sang dashboard B; chọn mang theo current variables/time range nếu UI hỗ trợ.
4. Thử formatter `${service:queryparam}` trong data link (nếu phiên bản hỗ trợ); xác minh multi-values tạo tham số lặp lại.
5. Thử dashboard đích có variable tên khác; xác nhận phải mapping `service → app` hoặc thống nhất tên.
6. Nếu có Loki/Tempo, kiểm tra link sang logs và trace ID đúng thời điểm.

### Phần E — Nghiệm thu và bàn giao

1. Chạy bộ test T01–T16 ở mục 15 cho những loại variable có thể thực hiện.
2. Ghi screenshot/biên bản với URL đã loại bỏ thông tin nhạy cảm.
3. Dùng **Explore, Query inspector, Inspect → Data** để chứng minh lựa chọn cuối thật sự lọc đúng dữ liệu.
4. Save dashboard, reload bằng một phiên mới và kiểm tra default.
5. Nếu dashboard được quản lý bằng provisioning/GitOps, xem cấu hình variable/`skipUrlSync` sau deploy.
6. Thử bằng tài khoản Viewer có quyền tương ứng; không dùng quyền admin để suy ra Viewer cũng xem được.

### Phiếu nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Phân biệt đúng variable name và label hiển thị trong URL |
| **AC-02** | Truyền được một giá trị bằng `var-name=value` |
| **AC-03** | Truyền multi-value bằng tham số lặp và kiểm chứng kết quả |
| **AC-04** | Có link mang environment, service và time range đúng ngữ cảnh |
| **AC-05** | Kiểm chứng được default sau Save/reload bằng URL sạch |
| **AC-06** | Giải thích và thử được All, Custom all và Hidden variable khi có |
| **AC-07** | Kiểm tra được chained variables khi parent thay đổi |
| **AC-08** | Phân biệt URL sync với quyền truy cập data source |
| **AC-09** | Mở link với Viewer, không lộ secrets, đúng labels/tenant |
| **AC-10** | Sử dụng Query inspector/Inspect Data chứng minh query cuối chính xác |
| **AC-11** | Xử lý giá trị không tồn tại và No data không suy diễn dữ liệu bằng 0 |
| **AC-12** | Sau Save/provisioning, biến và liên kết vẫn hoạt động như thiết kế |

## 17. Checklist trước khi chia sẻ một dashboard URL

- [ ] Đã xác định **tên biến**, không dùng display label thay cho name.
- [ ] URL dùng đúng cú pháp **`var-<name>=value`**.
- [ ] Với multi-select, đã **lặp lại tham số** hoặc dùng formatter hỗ trợ.
- [ ] Giá trị có ký tự đặc biệt đã được **URL-encode** đúng.
- [ ] Các biến parent/child được truyền và lựa chọn hợp lệ.
- [ ] **All/Custom all** có ý nghĩa đúng và không mở rộng phạm vi bất ngờ.
- [ ] Default được **Save** và kiểm chứng bằng URL không có `var-*`.
- [ ] Hidden variables đã kiểm tra selection, không chỉ nhìn dropdown vắng mặt.
- [ ] `skipUrlSync` không làm các tham số mong muốn bị bỏ qua.
- [ ] Có time range và timezone phù hợp với mục tiêu; incident cũ dùng **absolute range**.
- [ ] Dashboard đích có variable names tương thích hoặc mapping minh bạch.
- [ ] Source/destination dùng nhãn Prometheus, Loki, Tempo đúng ngữ nghĩa.
- [ ] Đã chạy **Query inspector** để kiểm tra query được nội suy.
- [ ] Đã xem **Inspect → Data** xác nhận labels/series đúng service.
- [ ] Data links sang logs/traces mở đúng ID và có quyền thực tế.
- [ ] Không có token, secrets hay dữ liệu nhạy cảm trong URL.
- [ ] Dashboard được Save/readback sau provisioning, với default/URL sync đúng.
- [ ] Người nhận biết **dashboard đang xem môi trường nào**, không phải đoán từ màu biểu đồ.

## 18. Câu hỏi tự kiểm tra

1. Trong Grafana, khác nhau giữa variable **name** và **label** là gì?
2. URL `?var-service=checkout` tác động đến phần nào của dashboard?
3. Muốn chọn hai services `checkout` và `payment` qua URL, cần dùng cú pháp nào?
4. Vì sao `?var-service=checkout,payment` không nên được giả định tương đương multi-select?
5. Điều gì xảy ra nếu giá trị URL chứa `&` nhưng không được percent-encode?
6. Vì sao một URL có service đúng nhưng thiếu environment có thể dẫn đến kết luận sai?
7. Tại sao `from=now-1h&to=now` không phù hợp để tái hiện một incident trong quá khứ?
8. Default selection được lưu thế nào và cần kiểm tra bằng URL nào?
9. Vì sao biến Query có thể thay đổi options sau khi dashboard được mở?
10. Khi đổi `environment`, tại sao `service` đã chọn có thể không còn hợp lệ?
11. Khi Include All kết hợp Hidden, cần kiểm tra/lưu lựa chọn như thế nào?
12. Custom all value `.*` có những rủi ro gì với Prometheus?
13. Cú pháp `${service:queryparam}` khác gì `${service:regex}`?
14. Khi dùng hai formatter `:queryparam` trong cùng một URL, vì sao phải đặt `&` giữa chúng?
15. Khi dashboard nguồn và đích dùng tên biến khác nhau, có thể mặc định truyền đúng không?
16. `${__all_variables}` có thể gây rủi ro gì khi dashboard đích có tập biến khác?
17. `skipUrlSync` có được coi là cơ chế phân quyền dữ liệu không?
18. Vì sao variable name `service` chưa chắc dùng được cùng một label selector trong Prometheus và Loki?
19. Một URL có đúng biến nhưng truy vấn rỗng chứng minh dịch vụ down chưa? Cần kiểm tra gì?
20. Nên xem **dropdown, Query inspector, Inspect Data** theo thứ tự nào để chẩn đoán link sai?
21. Dashboard link có đúng URL và mở trang đích được đã đủ để báo “test PASS” chưa?
22. Khi dashboard provision lại, cần đọc lại những trường cấu hình variables nào?

## Ghi nhớ

**Một dashboard URL tốt mang đúng ngữ cảnh; một default tốt được kiểm chứng khi URL không mang ngữ cảnh.** Với Grafana, cú pháp `var-<name>=value` truyền một lựa chọn, các tham số lặp lại hỗ trợ multi-select, và `:queryparam` giúp tạo links hợp lệ. Các biến parent/child, Include All, Hidden, Custom all và `skipUrlSync` có thể thay đổi kết quả cuối.

Hãy luôn kiểm tra **URL → variable options/current selection → query interpolation → data frames → panel**, đồng thời giữ đúng **environment, service, cluster, thời gian và quyền**. Khi chia sẻ liên kết điều tra sự cố, đừng tin một biểu đồ có dữ liệu nếu chưa xác nhận nó thuộc đúng đối tượng và khoảng thời gian. **Tái lập được lựa chọn và chứng minh được bộ lọc** mới là tiêu chí hoàn thành.

## Tài liệu tham khảo

- [Grafana Docs — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): tham số `var-*`, multi-value, filters và time range.
- [Grafana Docs — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): biến trong URL, `skipUrlSync` và các loại variable.
- [Grafana Docs — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Multi-value, Include All, Custom all, Hidden và cách lưu lựa chọn.
- [Grafana Docs — Variable syntax](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/): formatter `:queryparam`, `:regex`, `:raw` và `:percentencode`.
- [Grafana Docs — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): mang biến sang dashboard đích, `${__all_variables}` và quy tắc ghép nhiều formatter.
- [Grafana Docs — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): Refresh, Multi-value/All và regex selectors.
