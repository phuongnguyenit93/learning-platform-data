# Mã hóa URL và ánh xạ tên biến đúng giữa hai dashboard

Bạn đang điều tra tỷ lệ lỗi HTTP 5xx của dịch vụ `checkout` trong môi trường `production`. Dashboard **A — Tổng quan dịch vụ** có biến `service`, còn dashboard **B — Điều tra chuyên sâu** lại dùng biến `app`. Người trực nhấn **Xem chi tiết**, dashboard B mở thành công nhưng vẫn chọn mặc định `payment`. Một trường hợp khác: khi dịch vụ tên `payment/api`, liên kết dẫn đến trang không đúng tham số; khi chọn hai services, dashboard đích chỉ hiểu một chuỗi `checkout,payment`.

Đây không hẳn là lỗi Prometheus, Loki hay Tempo. Đó có thể là lỗi **URL encoding**, **tên biến nguồn–đích không tương ứng**, hoặc **formatter không phù hợp với multi-select**. Các lỗi này nguy hiểm vì dashboard vẫn có thể hiển thị dữ liệu hợp lệ — chỉ là **dữ liệu của sai dịch vụ, sai môi trường hoặc sai khoảng thời gian**.

Bài nằm trong chương **Liên kết tương tác** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

Trọng tâm là xây dựng liên kết **đúng cú pháp URL, đúng tên biến, đúng giá trị, đúng thời gian và đúng quyền** giữa hai dashboard, rồi chứng minh liên kết hoạt động bằng kết quả thực, không chỉ nhìn chuỗi URL.

> **Nguyên tắc:** Tên tham số `var-*` nói cho Grafana biết **biến nào của dashboard đích** cần được đặt. Giá trị phía sau dấu `=` phải được **mã hóa đúng vị trí** và phải **hợp lệ theo tập lựa chọn/ngữ nghĩa của biến đích**. Đổi tên biến không tự đổi tên dịch vụ, và percent-encoding không thay thế escaping cho PromQL/LogQL.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Phân tích các thành phần của URL: **scheme, host, path, query string, fragment** và nơi đặt tham số dashboard.
2. Sử dụng `var-<variable_name>=value` để chọn giá trị biến ở dashboard **đích**.
3. Phân biệt **variable name**, **display label**, **current value** và **value mapping**.
4. Mã hóa chính xác các ký tự đặc biệt trong URL, đặc biệt `&`, `=`, `?`, `#`, dấu cách, `+`, `/`, `%` và Unicode.
5. Sử dụng Grafana formatter `:queryparam`, `:percentencode`, `:customqueryparam` và hiểu hạn chế của `:raw`.
6. Ánh xạ biến có **tên khác nhau** giữa dashboards, ví dụ `service → app` và `environment → env`.
7. Truyền **multi-value** bằng các tham số lặp, không mặc định chuỗi ngăn bằng dấu phẩy tương đương.
8. Phân biệt **chuyển tên tham số** với **chuyển đổi giá trị**, ví dụ `checkout → checkout-api`.
9. Giữ đúng **time range, timezone, environment/cluster, datasource và ngữ cảnh điều tra** khi drill-down.
10. Thiết kế dashboard links, panel links và data links có thể kiểm chứng sau Save, reload và provisioning.
11. Chẩn đoán link sai bằng **Explore, Query inspector, Inspect → Data**, bao gồm trường hợp variables phụ thuộc hoặc không được đồng bộ URL.
12. Áp dụng các nguyên tắc bảo mật: **không đưa token/secrets vào URL**, không dùng biến dashboard thay cho backend authorization.

## 2. Tình huống xuyên suốt: dashboard A và dashboard B

Giả sử có hai dashboard Grafana cùng tổ chức:

| Đặc điểm | Dashboard A — Tổng quan | Dashboard B — Điều tra |
|---|---|---|
| UID minh họa | `ops-overview` | `service-detail` |
| Tên biến dịch vụ | `service` | `app` |
| Label hiển thị | `Dịch vụ` | `Ứng dụng` |
| Tên biến môi trường | `environment` | `env` |
| Label hiển thị | `Môi trường` | `Environment` |
| Giá trị được chọn | `checkout` | Có thể đang lưu `payment` |
| Data source | Prometheus (metrics) | Prometheus, Loki, Tempo |
| Ý định | Chuyển trạng thái hiện tại | Mở đúng service/môi trường/thời gian |

URL đúng ở mức ý tưởng:

```text
https://grafana.example.com/d/service-detail/incident-detail?var-app=checkout&var-env=production&from=now-1h&to=now
```

Những giá trị và UID ở đây là **dữ liệu minh họa**; không phải địa chỉ Grafana thực. Hãy lấy URL thật của dashboard đích bằng giao diện Grafana.

### 2.1. Vì sao copy một URL nguồn rồi thay UID chưa đủ?

URL dashboard A có thể chứa:

```text
?var-service=checkout&var-environment=production
```

Nếu chỉ đổi path/UID sang B mà giữ nguyên query string, dashboard B đang cần `var-app` và `var-env`. Các tham số `var-service` và `var-environment` **không tự đổi tên** theo biến bên B. Người xem có thể nhận lựa chọn mặc định từ B hoặc thấy bộ lọc khác ý định.

Để đúng, phải có **hợp đồng tên biến** giữa hai dashboard, rồi xây dựng link theo hợp đồng đó.

### 2.2. Hai tầng ánh xạ khác nhau

1. **Ánh xạ tên biến (parameter-name mapping):** `service → app`. Giá trị `checkout` không đổi; chỉ đổi nơi nó được gán.
2. **Ánh xạ giá trị (value mapping):** `checkout → checkout-api`. Tên biến có thể giống hoặc khác, nhưng chính **giá trị** cần chuyển thành định danh mà dashboard đích hiểu.

Một link `var-app=checkout` chỉ giải quyết tầng thứ nhất. Nếu Tempo/Loki của dashboard B dùng `checkout-api`, liên kết vẫn có thể trả **No data** dù URL hoàn toàn hợp lệ.

## 3. Cấu trúc URL và vị trí của biến Grafana

Ví dụ:

```text
https://grafana.example.com/d/service-detail/incident-detail?orgId=1&var-app=checkout&var-env=production&from=now-1h&to=now#view
```

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Scheme | `https` | Giao thức |
| Host | `grafana.example.com` | Grafana instance |
| Path | `/d/service-detail/incident-detail` | Dashboard/UID/slug |
| Query delimiter | `?` | Bắt đầu query string |
| Query parameter | `var-app=checkout` | Giá trị biến dashboard đích |
| Parameter separator | `&` | Ngăn cách tham số |
| Time parameters | `from=...&to=...` | Phạm vi xem |
| Organization hint | `orgId=1` | Chọn ngữ cảnh org khi hợp lệ; không cấp quyền |
| Fragment | `#view` | Fragment do client xử lý, không phải giá trị service |

**Không gán biến Grafana bằng fragment** `#var-app=checkout`. Cú pháp dashboard URL thông dụng dùng **query parameters** sau dấu `?`.

### 3.1. Một dấu hỏi, nhiều dấu và

Đúng:

```text
/d/service-detail/incident-detail?var-app=checkout&var-env=production
```

Sai hoặc không đúng ý định:

```text
/d/service-detail/incident-detail?var-app=checkout?var-env=production
```

Ở mẫu sai, `?var-env=production` có thể trở thành một phần **giá trị** của `var-app` thay vì một tham số riêng.

Nếu URL đã có `?orgId=1`, hãy nối thêm bằng `&`, không dùng `?` lần thứ hai:

```text
/d/service-detail/incident-detail?orgId=1&var-app=checkout
```

### 3.2. `var-` là tiền tố, không phải label hiển thị

Trong dashboard B:

```text
Variable name = app
Display label = Ứng dụng cần điều tra
Current value = checkout
```

Tham số đúng:

```text
var-app=checkout
```

Không thay bằng:

```text
var-%E1%BB%A8ng%20d%E1%BB%A5ng%20c%E1%BA%A7n%20%C4%91i%E1%BB%81u%20tra=checkout
```

Label dành cho người đọc; Grafana nhận diện variable theo **name** trong định nghĩa dashboard. Đừng tự đổi chữ hoa/chữ thường, ví dụ `Service` thành `service`, khi chưa kiểm tra tên thật.

## 4. URL encoding: mã hóa từng thành phần, không mã hóa cả cấu trúc

**Percent-encoding** thể hiện những byte UTF-8/ký tự đặc biệt trong URL bằng chuỗi `%HH`. Khi ghép query string, nó ngăn dữ liệu của một tham số bị hiểu thành cú pháp URL.

Ví dụ service tên `team&a`:

```text
SAI:  ?var-app=team&a
ĐÚNG: ?var-app=team%26a
```

Nếu dùng mẫu sai, chuỗi có thể được tách thành `var-app=team` và một tham số `a` ngoài ý muốn. Kết quả dashboard B đang chọn `team`, không phải `team&a`.

### 4.1. Những ký tự cần chú ý

| Giá trị nguyên bản | Dạng encoded của **giá trị** | Vì sao quan trọng |
|---|---|---|
| `checkout blue` | `checkout%20blue` | Dấu cách |
| `payment/api` | `payment%2Fapi` | Dấu slash trong value |
| `team&a` | `team%26a` | `&` phân tách params |
| `a+b` | `a%2Bb` | `+` đôi khi được diễn giải là dấu cách |
| `key=value` | `key%3Dvalue` | `=` là dấu phân tách key/value |
| `service#blue` | `service%23blue` | `#` bắt đầu fragment |
| `test?mode=fast` | `test%3Fmode%3Dfast` | `?` có vai trò cấu trúc URL |
| `ready%100` | `ready%25100` | `%` mở đầu chuỗi encoding |
| `error/timeout & retry` | `error%2Ftimeout%20%26%20retry` | Phối hợp nhiều ký tự |

Bảng minh họa cách **mã hóa dữ liệu một tham số**, không có nghĩa mọi ký tự phải được mã hóa trong mọi thành phần URL. Một số dấu có thể hợp lệ không mã hóa trong query, nhưng **mã hóa riêng value** là cách an toàn khi ghép URL.

### 4.2. Chỉ encode value, không encode dấu `?`/`&` chủ đích

Đúng:

```text
?var-app=team%26a&var-env=production
```

Không mã hóa **toàn bộ** chuỗi này thành một value:

```text
%3Fvar-app%3Dteam%26a%26var-env%3Dproduction
```

Nếu bạn encode toàn bộ query string, dấu phân cách không còn được browser/Grafana hiểu theo cấu trúc dự kiến.

**Quy trình:** xây query string từ những cặp key/value riêng biệt; mã hóa từng value; ghép bằng `?` và `&` hoặc dùng formatter/API xây URL được hỗ trợ.

### 4.3. Unicode và tiếng Việt

Một variable có thể chứa tên ứng dụng, route hoặc nhóm bằng tiếng Việt. URL encoding dùng các byte UTF-8 của giá trị, không chỉ thay dấu cách.

Ví dụ:

```text
Nguyên bản: Đà Nẵng
Encoded:   %C4%90%C3%A0%20N%E1%BA%B5ng
```

Khi người dùng mở link, giá trị được giải mã thành **Đà Nẵng** nếu biến đích có option ấy. Đừng tự bỏ dấu, thay Unicode normalization hay đổi hoa/thường trừ khi hai dashboards đã thống nhất mapping.

### 4.4. Cẩn thận với `+`

Khi giải mã query theo quy tắc kiểu form URL, dấu `+` có thể thành dấu cách. Nếu giá trị thật là `service+a`, dùng:

```text
?var-app=service%2Ba
```

Dấu cách có thể được biểu diễn bằng `%20`; một số công cụ xây URL dùng `+` cho dấu cách theo quy tắc riêng. Quan trọng là **giá trị sau khi giải mã** khớp option của variable đích.

### 4.5. Tránh double encoding

Giá trị gốc:

```text
payment/api
```

Đúng sau encode một lần:

```text
payment%2Fapi
```

Nếu encode lại chuỗi đã encode, có thể nhận:

```text
payment%252Fapi
```

Sau một lần decode, nó còn là `payment%2Fapi` chứ chưa phải `payment/api`. Đây là lỗi phổ biến khi vừa dùng formatter `:percentencode` vừa đưa kết quả qua một URL builder lại encode lần nữa.

**Chỉ encode ở một lớp được xác định**, sau đó thử xem URL cuối và giá trị thực được chọn.

### 4.6. Encoding không phải escaping của ngôn ngữ truy vấn

Ba tầng khác nhau:

| Tầng | Dữ liệu ví dụ | Cơ chế phù hợp |
|---|---|---|
| URL query parameter | `app=team&a` | Percent-encoding |
| PromQL/LogQL regex | `service_name=~"... "` | Regex escaping/formatter tương thích |
| SQL string/query | Giá trị chứa dấu nháy | Parameterized query/escaping theo SQL backend |

**Không dùng `:raw` trong URL chỉ vì giá trị đã “được escape cho Prometheus”**. Regex escaping và URL encoding giải quyết những vấn đề khác nhau.

## 5. Grafana nhận biến như thế nào từ URL?

Grafana nhận những query parameters có tiền tố **`var-`** làm giá trị dashboard variables.

Một biến:

```text
Name = app
Value = checkout
```

được truyền bằng:

```text
?var-app=checkout
```

Hai biến:

```text
?var-app=checkout&var-env=production
```

Cùng hai biến kèm time range:

```text
?var-app=checkout&var-env=production&from=now-1h&to=now
```

### 5.1. Giá trị URL phải hợp lệ ở dashboard B

Một link đúng cú pháp vẫn có thể không chọn được `checkout` nếu:

- Biến `app` không tồn tại.
- Biến đích dùng một tên khác, ví dụ `application`.
- `checkout` không nằm trong options của `app` sau khi query variable refresh.
- Biến thuộc loại chỉ cho phép giá trị khác, hoặc có **skipUrlSync**.
- Biến `app` phụ thuộc `env` và môi trường đã chọn không có checkout.
- Tên ứng dụng thực ở B là `checkout-api`.
- Data source/tenant của người nhận không có service đó.

**Kiểm tra trạng thái sau khi dashboard B tải xong**, không chỉ chuỗi `var-app=checkout` còn trong thanh địa chỉ.

### 5.2. Lựa chọn mặc định khi thiếu tham số

Nếu URL không có `var-app`, B có thể dùng lựa chọn **đã lưu/current value** hoặc fallback tùy định nghĩa/refresh của variable. Vì vậy:

```text
/d/service-detail/incident-detail?var-env=production
```

không tự bảo đảm mở service checkout. Nếu dashboard B lưu mặc định `payment`, người nhận có thể xem payment trong production.

Cách nghiệm thu default:

1. Lưu lựa chọn mong muốn trong dashboard B theo UI/version.
2. Mở **URL sạch** không có `var-app`.
3. Kiểm tra dropdown/query sau refresh.
4. Mở URL **có** `var-app=checkout`.
5. Ghi rõ hai hành vi khác nhau.

### 5.3. Biến không đồng bộ URL

Tài liệu Grafana có cấu hình variable **`skipUrlSync`**. Khi bật, biến không đồng bộ thành tham số URL; tài liệu còn nêu nó giúp hạn chế việc thay giá trị qua URL. **Constant variables** thường có cấu hình này mặc định.

Nếu B có `skipUrlSync=true` cho `app`, link `var-app=checkout` có thể không điều khiển như kỳ vọng. Cần kiểm tra trên instance và sửa thiết kế variable phù hợp thay vì cố tăng số tham số. Đây **không phải** cơ chế phân quyền dữ liệu; authorization phải ở backend.

## 6. Multi-value: một biến, nhiều tham số lặp lại

Khi variable `app` cho phép **Multi-value**, Grafana hỗ trợ truyền nhiều giá trị bằng cách **lặp tên tham số**:

```text
?var-app=checkout&var-app=payment
```

Đừng mặc định:

```text
?var-app=checkout,payment
```

tương đương. `checkout,payment` có thể bị hiểu là **một giá trị literal**, không phải hai selections.

### 6.1. Bảng kỳ vọng

| Lựa chọn nguồn A | URL đích B | Kỳ vọng |
|---|---|---|
| checkout | `var-app=checkout` | Một giá trị |
| checkout + payment | `var-app=checkout&var-app=payment` | Hai giá trị nếu B hỗ trợ Multi-value |
| All | `var-app=All` do formatter có thể tạo | B phải có Include All với semantics phù hợp |
| service chứa `&` | `var-app=team%26a` | Một giá trị `team&a` |
| service chứa `/` | `var-app=payment%2Fapi` | Một giá trị `payment/api` |

### 6.2. “All” không phải luôn danh sách cố định

Nếu A chọn **All**:

- Formatter có thể đưa trạng thái `All` qua URL.
- B cần **Include All** và các options phù hợp.
- “All ở A” có thể khác “All ở B” nếu hai biến query các tập service khác nhau.
- Nếu B có **Custom all value** như `.*`, phạm vi regex/query có thể khác danh sách options hiển thị.
- Không coi All là quyền xem mọi tenant; backend authorization độc lập.

Khi điều tra một incident cụ thể, danh sách service tường minh thường dễ tái hiện hơn All, trừ khi mục tiêu là xem **mọi service trong phạm vi đang chọn**.

## 7. Formatter `:queryparam`: tạo tham số có `var-` tự động

Grafana có cú pháp interpolation:

```text
${variable_name:format}
```

Theo tài liệu Variable syntax, formatter `:queryparam` biến một selection thành tham số URL tương ứng. Với **variable nguồn tên `service`**:

```text
${service:queryparam}
```

Khi A chọn `checkout`, kết quả kỳ vọng:

```text
var-service=checkout
```

Khi A chọn `checkout` và `payment`:

```text
var-service=checkout&var-service=payment
```

**Đây là cách truyền giá trị sang B khi B cũng có variable tên `service`.** Formatter `:queryparam` không tự biết rằng B muốn tên `app`.

### 7.1. Liên kết khi A/B cùng tên biến

Nếu cả hai đều dùng `service` và `environment`:

```text
/d/service-detail/incident-detail?${service:queryparam}&${environment:queryparam}
```

Khi chọn checkout và production, kết quả:

```text
/d/service-detail/incident-detail?var-service=checkout&var-environment=production
```

Với multi-select, mỗi formatter có thể chứa nhiều tham số lặp cùng tên.

### 7.2. Phải có dấu `&` **giữa** hai formatter

Không đúng:

```text
?${service:queryparam}${environment:queryparam}
```

Vì khi nội suy thành:

```text
?var-service=checkoutvar-environment=production
```

hai tham số dính vào nhau.

Đúng:

```text
?${service:queryparam}&${environment:queryparam}
```

Grafana tạo `&` **bên trong một biến nhiều giá trị**, nhưng không tự chèn `&` **giữa hai biến khác nhau**.

### 7.3. Đừng lặp thêm `var-service=` khi đã dùng formatter này

Sai:

```text
?var-service=${service:queryparam}
```

Vì formatter đã sinh cả key và value; có thể tạo:

```text
?var-service=var-service=checkout
```

Đúng:

```text
?${service:queryparam}
```

### 7.4. Kiểm tra tên nội suy theo phiên bản

Một số ví dụ trong tài liệu **Configure data links** thể hiện cú pháp có tiền tố `var-` ngay trong biểu thức formatter, trong khi tài liệu **Variable syntax** diễn giải formatter trên **tên biến**. Với dashboard thật, hãy:

1. Xem **Name** trong định nghĩa variable A.
2. Gõ `$` hoặc Ctrl/Cmd+Space ở URL field của data link để xem đề xuất thực.
3. Chọn biến thực được editor nhận diện.
4. Xem **URL sau khi được nội suy** bằng thao tác thử.
5. Chỉ đánh dấu PASS khi B nhận đúng các tham số `var-*` mong muốn.

Không sao chép một ví dụ không khớp tên variable đã định nghĩa rồi suy luận từ nhãn hiển thị.

## 8. Formatter `:customqueryparam`: ánh xạ tên A → B kể cả multi-value

Đây là kỹ thuật quan trọng nhất của bài.

**Dashboard A** có variable `service`.

**Dashboard B** có variable `app`.

Cần truyền những **giá trị của A.service** thành **tham số `var-app`** của B, kể cả khi A chọn nhiều services.

Grafana cung cấp formatter:

```text
${service:customqueryparam:var-app}
```

Trong đó:

- `service` là **tên variable nguồn**.
- `customqueryparam` là tên formatter.
- `var-app` là **tên query parameter đích**, gồm tiền tố Grafana `var-`.

### 8.1. Với một giá trị

A.service = checkout.

```text
Biểu thức:
${service:customqueryparam:var-app}

Kết quả:
var-app=checkout
```

### 8.2. Với nhiều giá trị

A.service = checkout + payment.

```text
Biểu thức:
${service:customqueryparam:var-app}

Kết quả:
var-app=checkout&var-app=payment
```

So với `:percentencode`, formatter này giữ **nhiều tham số cùng tên**, phù hợp với URL variables multi-value của Grafana.

### 8.3. Ánh xạ đồng thời hai biến

A có `service`, `environment`. B có `app`, `env`.

Mẫu data link:

```text
/d/service-detail/incident-detail?${service:customqueryparam:var-app}&${environment:customqueryparam:var-env}
```

Khi chọn:

```text
A.service = checkout
A.environment = production
```

Kết quả:

```text
/d/service-detail/incident-detail?var-app=checkout&var-env=production
```

Nếu service multi-value:

```text
/d/service-detail/incident-detail?var-app=checkout&var-app=payment&var-env=production
```

**Điều kiện:** A có variables như mô tả; B có variables `app` và `env`, cho phép selections tương ứng. Cần thử thực tế với phiên bản Grafana và editor nơi link được cấu hình.

### 8.4. So ba formatter trong nhiệm vụ ánh xạ

| Formatter | Ví dụ A.service | Kết quả điển hình | Có đặt tên đích `var-app`? |
|---|---|---|---|
| `${service:queryparam}` | checkout, payment | `var-service=checkout&var-service=payment` | Không, giữ tên nguồn |
| `${service:percentencode}` | checkout, payment | Một chuỗi giá trị encoded với dấu phẩy encoded | Không, chỉ mã hóa giá trị |
| `${service:customqueryparam:var-app}` | checkout, payment | `var-app=checkout&var-app=payment` | **Có**, kể cả nhiều giá trị |

**Không tự ghép URL nhiều giá trị bằng dấu phẩy** chỉ vì percentencode trả một chuỗi hợp lệ. “Encoded thành công” không đồng nghĩa “Grafana giải mã thành các lựa chọn đúng”.

## 9. Formatter `:percentencode`: thích hợp cho **một giá trị**

Khi A.service và B.app có tên khác nhưng B chỉ cần **single-select**, có thể đặt key đích thủ công và encode value nguồn:

```text
/d/service-detail/incident-detail?var-app=${service:percentencode}
```

Ví dụ service = `payment/api`:

```text
/d/service-detail/incident-detail?var-app=payment%2Fapi
```

Với service = `team&a`:

```text
/d/service-detail/incident-detail?var-app=team%26a
```

### 9.1. Multi-value là bẫy của `:percentencode`

Tài liệu Grafana có ví dụ `:percentencode` cho **nhiều giá trị** kết hợp thành một chuỗi, ví dụ dấu phẩy được mã hóa thành `%2C`.

Nếu A chọn checkout và payment:

```text
?var-app=${service:percentencode}
```

có thể thành một tham số có giá trị:

```text
?var-app=checkout%2Cpayment
```

Sau decode, đó là một chuỗi `checkout,payment`, **không phải hai tham số `var-app` lặp lại**. Với B.app multi-select, ưu tiên:

```text
?${service:customqueryparam:var-app}
```

### 9.2. Khi nào dùng single-select mapping?

- Dashboard đích chỉ phục vụ **một service tại một thời điểm**.
- Variable nguồn cũng đang single-select.
- Hai dashboard thống nhất raw values, không cần đổi tên giá trị.
- Formatter và link đã được thử với ký tự đặc biệt.

Nếu nguồn A cho phép multi-select nhưng B chỉ hỗ trợ một giá trị, cần **thiết kế trải nghiệm**: yêu cầu chọn một service trước khi drill-down, hoặc data link theo **series/row cụ thể** chứ không cố truyền cả tập.

## 10. Formatter `:raw`, `:regex` và các loại escaping

Một số field trong Grafana dùng các formatter khác nhau:

- `:raw`: không áp định dạng đặc thù của data source.
- `:regex`: định dạng danh sách giá trị thành regex để dùng trong truy vấn tương thích.
- `:percentencode`: mã hóa giá trị cho URL parameter.
- `:queryparam`: tạo toàn bộ tham số `var-...=...`.
- `:customqueryparam`: tạo tham số với tên được chỉ định.

### 10.1. Không dùng `:regex` thay cho URL encoding

Nếu service = `team&a`, một regex escape có thể không mã hóa `&` thành `%26`. Trong URL, `&` vẫn là ký tự phân tách tham số. Mặt khác, percent-encoding chỉ làm URL hợp lệ, không bảo đảm string đã được escape cho regex.

**Hai bước tách biệt**:

1. Truyền raw value hợp lệ qua URL bằng formatter tương ứng.
2. Tại B, dùng variable theo cú pháp đúng cho **PromQL/LogQL/TraceQL** và data source tương thích.

### 10.2. `:raw` có thể gây hỏng URL hoặc sai phạm vi query

Ví dụ:

```text
?var-app=${service:raw}
```

Nếu service chứa `&`, `?`, `#`, dấu cách hoặc ký tự regex, link có thể bị phân tích sai hoặc làm thay đổi query đích.

Chỉ dùng Raw khi **có lý do rõ và kiểm thử**. Đối với URL, ưu tiên `:queryparam`, `:customqueryparam` hoặc `:percentencode`.

### 10.3. Không nhầm `:join:&` với tham số lặp

Formatter dùng dấu nối `&` chỉ tạo **giá trị nối bằng ampersand**, không tự tạo key `var-app` cho từng value. Ví dụ từ một danh sách:

```text
checkout&payment
```

không tương đương:

```text
var-app=checkout&var-app=payment
```

Dùng `:customqueryparam:var-app` khi cần repeated params.

## 11. `${__all_variables}`: tiện nhưng không tự ánh xạ

Grafana có built-in variable cho link:

```text
${__all_variables}
```

Nó hữu ích khi muốn đưa **tất cả dashboard variables hiện tại** sang dashboard khác có **cùng tên và ngữ nghĩa**.

Ví dụ A và B đều dùng `environment`, `service`, `cluster`. Một link:

```text
/d/service-detail/incident-detail?${__all_variables}
```

có thể giúp mang selections.

Nhưng A dùng `service` còn B dùng `app`: `__all_variables` **không tự làm `var-service` thành `var-app`**. B có thể bỏ qua tham số sai tên.

### 11.1. Trường hợp nên chọn lọc variables

Không truyền tất cả khi:

- B có tên biến khác A.
- Một số biến chỉ có ý nghĩa nội bộ của dashboard nguồn.
- A chọn quá nhiều series/pods gây query nặng tại B.
- Có giá trị không nên xuất hiện trong URL.
- A và B khác tenant/datasource semantics.
- Một biến bị Hidden/Constant/skipUrlSync.
- Trùng tên biến nhưng ngữ nghĩa khác, ví dụ `region` có phạm vi địa lý khác nhau.

Trong những trường hợp này, tạo **link ánh xạ tường minh** để người đọc biết chính xác filter nào sẽ đi qua.

### 11.2. Tham số trùng tên có thể gây chọn nhiều giá trị

Đừng ghép vô tội vạ:

```text
?${__all_variables}&var-app=checkout
```

nếu `__all_variables` đã chứa `var-app=payment`. Hai tham số cùng tên có thể được hiểu là **multi-value**, gây kết quả khác mục tiêu. Nếu muốn override một biến trong link trở lại chính dashboard, cần kiểm tra cách Grafana hiện hành xử lý thứ tự/ghi đè, hoặc xây URL chỉ có mỗi tên biến một lần khi single-select.

## 12. Dashboard links, panel links và data links: chọn đúng loại

| Loại link | Điểm xuất phát | Mục tiêu phù hợp | Context cần giữ |
|---|---|---|---|
| **Dashboard link** | Đầu dashboard/controls | Chuyển giữa tổng quan và dashboard liên quan | Time range, current template variable values |
| **Panel link** | Tiêu đề panel | Tài liệu vận hành/dashboard liên quan tới panel | Variables/time range theo cấu hình |
| **Data link** | Điểm đo, series, hàng Table | Drill-down **theo service/điểm dữ liệu cụ thể** | Field labels/row value, time, filters |
| **External link** | Dashboard/panel/data | Ticket, runbook, công cụ khác | URL encoding, allowlist, dữ liệu được phép chia sẻ |

### 12.1. Dashboard link tự mang current variables

Grafana có các tùy chọn theo UI/version như:

- **Include current template variable values**.
- **Include current time range**.

Chúng hữu ích khi **A và B cùng tên biến tương thích**. Khi tên khác nhau, một dashboard link tự mang current values vẫn không biết mapping `service → app`; cần tạo URL link/data link ánh xạ rõ.

### 12.2. Data link theo giá trị series

Nếu người trực click đúng series checkout trên Time series panel, mục tiêu có thể là đi tới **checkout ngay cả khi dashboard A đang chọn All services**. Một số built-in data-link variables hỗ trợ:

```text
${__field.labels.service}
${__field.labels["service.name"]}
${__value.time}
${__value.raw}
${__data.fields["service"]}
```

- `__field.labels.service`: giá trị label service của field được click, nếu có.
- Cú pháp dấu ngoặc kép dùng cho nhãn chứa dấu chấm.
- `__value.time`: thời điểm của điểm đo ở dạng epoch milliseconds khi có.
- `__data.fields["service"]`: giá trị field cùng hàng trong ngữ cảnh Table/data link được hỗ trợ.

**Không giả định tất cả biến built-in luôn có giá trị trên mọi panel.** Một Stat có thể không có cùng row/labels như Time series hoặc Table. Dùng trình gợi ý URL của Grafana để chọn và kiểm tra link thực.

### 12.3. Ví dụ data link từ điểm Time series

Khi clicked series có nhãn `service="checkout"`, link single-select minh họa:

```text
/d/service-detail/incident-detail?var-app=${__field.labels.service}&time=${__value.time}&time.window=600000
```

Với một điểm có giá trị service **đơn giản, an toàn** như `checkout`, link có thể mở B theo dịch vụ và một cửa sổ 10 phút quanh điểm (600000 ms).

**Với nhãn chứa ký tự đặc biệt:** cần xác minh Grafana có encode nội suy built-in ở ngữ cảnh link hiện hành hay không. Không tự coi `${__field.labels.service}` là URL-encoded; nếu công cụ cần format/value escaping riêng, hãy dùng cơ chế được phiên bản hỗ trợ hoặc chuẩn hóa link ở tầng phát sinh URL. Test `team&a` trước khi dùng production.

### 12.4. Ví dụ data link từ hàng Table

Một bảng có:

| Time | service | error_pct | trace_id |
|---|---|---:|---|
| 10:05 | checkout | 5 | 9b08... |
| 10:06 | payment | 2 | 6f20... |

Nếu editor hỗ trợ row data variables:

```text
/d/service-detail/incident-detail?var-app=${__data.fields["service"]}&from=${__from}&to=${__to}
```

Cần kiểm tra:

1. Tên `service` có thật **sau transformations** hay không.
2. Giá trị lấy từ **hàng được click**, không phải hàng đầu tiên.
3. Built-in data variable có được URL-encode đúng trong hoàn cảnh đặc biệt không.
4. B cho phép một value đó.
5. Time range hiện tại là đúng incident.

Nếu transformation đã đổi tên field thành `Service`, reference `__data.fields["service"]` có thể không còn phù hợp. Luôn thử ít nhất hai hàng khác nhau.

## 13. Giữ time range và timezone giữa A và B

Đúng dịch vụ nhưng sai thời gian vẫn là **sai ngữ cảnh điều tra**.

Grafana hỗ trợ các tham số không có tiền tố `var-`:

- `from` và `to`: giới hạn thời gian, có thể nhận relative hoặc epoch ms theo quy tắc.
- `time` và `time.window`: tạo cửa sổ quanh một thời điểm.
- `timezone`: timezone dashboard khi được hỗ trợ.

### 13.1. Dùng thời gian đang xem

Trong data link, Grafana cung cấp các biến như:

```text
${__from}
${__to}
```

Mẫu URL ánh xạ hai biến và thời gian:

```text
/d/service-detail/incident-detail?from=${__from}&to=${__to}&${service:customqueryparam:var-app}&${environment:customqueryparam:var-env}
```

Khi nội suy đúng, `from/to` giữ mốc thời gian của dashboard A. Kiểm tra giá trị là **epoch milliseconds** như Grafana mong đợi.

### 13.2. Relative range trượt khi mở lại

```text
?from=now-1h&to=now
```

Ở thời điểm mở khác nhau, cửa sổ này khác nhau. Khi ghi chứng cứ incident cần tái hiện chính xác, dùng **absolute range** do Time picker/Share tạo và xác minh timezone.

### 13.3. Giữ một thời điểm được click

```text
?time=${__value.time}&time.window=600000
```

Ví dụ này tạo cửa sổ tổng 10 phút quanh một điểm có timestamp nếu panel/data link hỗ trợ. Không cần thêm `var-time=...`: `time` là tham số thời gian đặc biệt, **không phải dashboard variable**.

### 13.4. Timezone không thay đổi epoch

Dùng `timezone=utc` hoặc timezone phù hợp để hiển thị mốc dễ đối chiếu. Timestamp epoch ms chỉ một thời điểm tuyệt đối; timezone điều khiển cách người xem **đọc đồng hồ**. Không convert timestamp hai lần khi vừa dùng epoch ms vừa đặt timezone.

## 14. Hai biến cha–con và danh sách options động

Một dashboard thực thường có:

```text
environment → cluster → namespace → service
```

Trong A, `environment=production` có `service=checkout`. Trong B, `env=staging` có thể không có checkout. Nếu link chỉ gửi `var-app=checkout`, B vẫn có thể lấy **default env=staging**, khiến app selection không hợp lệ.

### 14.1. Truyền đủ phụ thuộc

Tối thiểu:

```text
?var-env=production&var-app=checkout
```

Nếu có cluster và namespace, cân nhắc thêm:

```text
?var-env=production&var-cluster=cluster-a&var-namespace=commerce&var-app=checkout
```

Cần **map đúng tên từng biến đích** và đảm bảo giá trị thuộc options tương ứng.

### 14.2. Refresh variable options

Biến dạng Query có thể refresh khi:

- Mở dashboard.
- Thay đổi time range.
- Parent variable thay đổi.
- Data source trả options mới do workloads triển khai/đổi tên.

Một giá trị URL từng hợp lệ có thể biến mất sau deploy hoặc khi quan sát khoảng ngoài retention. Không suy luận hành vi fallback cụ thể nếu chưa thử trên phiên bản Grafana thật.

### 14.3. Quy trình xác minh sau khi chuyển dashboard

1. Mở link từ phiên/URL sạch.
2. Chờ các variables query refresh.
3. Kiểm tra `env`, `cluster`, `namespace` rồi `app`.
4. Nếu selection đổi từ URL, ghi rõ lý do từ options/refresh.
5. Xem Query inspector: giá trị thực được nội suy vào PromQL/LogQL/TraceQL.
6. Xem Inspect → Data: labels của kết quả có thuộc đúng scope không.

**URL đúng không thể bắt backend trả service vốn không có trong options/quyền.**

## 15. Khác tên biến **và** khác giá trị: cần mapping nghiệp vụ

Ví dụ:

| Hệ thống | Biến/label | Giá trị |
|---|---|---|
| A metrics dashboard | `service` | `checkout` |
| B logs dashboard | `app` | `checkout-api` |
| Tempo trace resource | `resource.service.name` | `checkout.v2` |

Chỉ đổi tham số:

```text
${service:customqueryparam:var-app}
```

vẫn truyền `checkout`, **không tự biến thành `checkout-api`**.

### 15.1. Cách xử lý có thể áp dụng

- **Chuẩn hóa telemetry từ nguồn:** nhất quán service naming giữa metrics/logs/traces khi khả thi.
- **Định nghĩa contract mapping:** có một bảng ánh xạ được quản trị như `checkout → checkout-api`, theo environment/cluster nếu cần.
- **Chọn thuộc tính chung thật:** ví dụ cả A/B có service ID chuẩn thay vì display name.
- **Tạo variable riêng cho giá trị đích:** nếu instance hỗ trợ query/custom variable phụ thuộc service và ánh xạ duy nhất, dùng biến đó trong link.
- **Xây link có điều kiện ở tầng ứng dụng** nếu ánh xạ phức tạp và được phép, không cố nhét logic thay thế chuỗi không kiểm soát vào query param.
- **Chuyển hướng theo data row/label:** nếu series thực đã có label app chuẩn, data link có thể dùng trực tiếp khi đã được URL-encode đúng.

**Không có phép mã hóa URL nào thay việc map value.** Encoding chỉ giữ nguyên giá trị khi đi qua đường dẫn.

### 15.2. Không sửa bằng regex quá rộng

Nếu B nhận `checkout` nhưng log stream tên `checkout-api`, thay query selector thành:

```logql
{service_name=~".*checkout.*"}
```

có thể bắt cả `checkout-admin`, `old-checkout` hoặc service không liên quan. Đừng dùng regex mơ hồ để che mapping sai, đặc biệt khi có nhiều tenants.

### 15.3. Một-to-nhiều mapping cần có quyết định

Một A.service có thể tương ứng nhiều app components bên B:

```text
checkout → checkout-api, checkout-worker
```

B phải hỗ trợ multi-value nếu muốn mở cả hai; hoặc thiết kế trang đích cho người xem chọn component. Không truyền `checkout-api,checkout-worker` thành một value rồi giả định B tự tách.

## 16. Gắn link với Prometheus, Loki và Tempo

### 16.1. Prometheus: biến app đích dùng trong PromQL

Giả sử B.app chọn checkout và metric của B có label `service`:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$env",
      service=~"${app:regex}"
    }[$__rate_interval]
  )
)
```

Điều kiện:

- `app` và `env` đã được định nghĩa ở B.
- Labels `service`, `environment` và metric có thật.
- `:regex` phù hợp với Multi-value/All; selector dùng `=~`.
- Cùng data source/tenant mà người nhận được phép xem.
- Time range/aggregation đúng.

**Khác biệt:** URL của B chứa `var-app=checkout`; query của B tham chiếu **`$app`**, không phải **`$service` của A**.

### 16.2. Loki: tên nhãn có thể khác

Ví dụ LogQL ở B:

```logql
{service_name=~"${app:regex}", environment="$env"} |= "timeout"
```

Nếu log labels thật dùng `service_name`, còn metrics dùng `service`, cần giữ đúng selector của từng data source. URL chỉ truyền **value** checkout; nó không sửa label name.

Nếu Loki thật dùng `checkout-api` trong khi B.app nhận checkout, link đúng syntax vẫn có thể trả **No data**. Cần xử lý mapping giá trị như mục 15.

### 16.3. Tempo: trace ID khác service filter

Một TraceQL minh họa tìm traces của checkout:

```traceql
{ resource.service.name = "checkout" }
```

Không mặc định TraceQL hỗ trợ thay `checkout` bằng một biểu thức Multi-value theo cùng cú pháp regex của Prometheus. Kiểm tra Tempo plugin/TraceQL version và escaping thực tế. Khi có trace ID ở log, data link trực tiếp tới trace cụ thể (theo cách UI Tempo hỗ trợ) có thể đáng tin hơn một search rộng.

Traces có thể bị sampling/retention; link đúng service và time range không tự chứng minh có trace.

### 16.4. Giữ correlation labels và thời gian

Một workflow điều tra:

```mermaid
flowchart TD
    A["Dashboard A: metrics checkout production"] --> B["Data link đã map: service→app, environment→env"]
    B --> C["Dashboard B: metrics và logs cùng context"]
    C --> D{"Có trace_id ở log?"}
    D -->|Có| E["Data link mở Tempo trace cụ thể"]
    D -->|Không| F["TraceQL search theo service/time nếu khả dụng"]
    E --> G["Xác minh tenant, retention, sampling, quyền"]
    F --> G
```

Không có trace ID không đồng nghĩa không có request hoặc hệ thống không có lỗi. Đừng tự điền ID hay đổi dịch vụ để làm link “có kết quả”.

## 17. Bảo mật và độ tin cậy của URL

### 17.1. URL có thể bị lưu/ghi lại

Một URL chứa:

```text
?var-app=checkout&var-env=production
```

có thể xuất hiện trong:

- Browser history, bookmarks và ảnh chụp.
- Log proxy/ingress/web server.
- Ticket, chat, tài liệu nội bộ.
- Các hệ thống nhận link nếu bị chia sẻ/điều hướng.

**Không đặt access token, API key, password, session secret, cookie hoặc PII nhạy cảm vào query parameters.** Tên service/cluster cũng có thể là thông tin nội bộ cần tuân thủ chính sách chia sẻ.

### 17.2. Không dùng variable làm rào chắn phân quyền

Thay URL từ:

```text
var-env=staging
```

sang:

```text
var-env=production
```

không được phép tạo quyền truy cập production cho người dùng chưa được cấp quyền. Data source/backend/tenant RBAC phải thực thi điều đó. `skipUrlSync` hay Hidden variable **không thay thế** kiểm soát truy cập.

### 17.3. Kiểm tra đích link đáng tin

Khi tạo external link, cần xác nhận:

- Domain đích đúng, dùng HTTPS khi phù hợp.
- Không gửi secrets/PII/tenant identifiers ngoài phạm vi được phép.
- URL không chuyển người dùng tới host do dữ liệu không tin cậy quyết định.
- Link là điều hướng, không phải một action có tác dụng thay đổi production thiếu cơ chế phê duyệt.
- Giá trị field lấy từ logs/traces là **untrusted input** cho URL; phải mã hóa/kiểm tra thay vì dán thẳng vào URL gây thay đổi cấu trúc.

### 17.4. `orgId` không tự cấp quyền

`orgId` có thể gợi ý ngữ cảnh tổ chức trong URL Grafana, nhưng người dùng phải thực sự được phép truy cập tổ chức/dashboard/data source. Copy `orgId=1` của người gửi không làm người nhận có quyền tương ứng.

### 17.5. Đường dẫn Grafana sau reverse proxy

Một instance có thể nằm ở:

```text
https://observability.example.com/grafana/
```

Nếu tự viết link root-relative:

```text
/d/service-detail/incident-detail
```

trình duyệt có thể đi tới root server thay vì subpath `/grafana/`. Cần dùng **URL đích thật được Grafana tạo**, bảo toàn base path/org context. Không copy nguyên domain/UID minh họa của bài lên production.

## 18. Nguyên tắc xây URL ngoài Grafana

Đôi khi một runbook, ticket bot hoặc portal cần xây link từ dữ liệu. Khi đó dùng **URL builder** của ngôn ngữ thay vì nối chuỗi bằng tay.

Ví dụ JavaScript thông thường trong ứng dụng được phép chạy ở browser hoặc Node (đây là mã **minh họa**, không phải nội dung của Grafana Query Editor):

```javascript
// URL đích đã xác nhận, không lấy host từ input không tin cậy.
const url = new URL(
  "https://grafana.example.com/d/service-detail/incident-detail"
);

url.searchParams.set("var-env", "production");

// Multi-value: dùng append nhiều lần cùng key.
url.searchParams.append("var-app", "checkout");
url.searchParams.append("var-app", "team&a");

url.searchParams.set("from", "now-1h");
url.searchParams.set("to", "now");

console.log(url.toString());
```

Điểm chính:

- `URLSearchParams` mã hóa value như `team&a` khi serialize.
- `append` giữ repeated keys cho multi-value.
- `set` thay giá trị của một key, phù hợp single-value.
- Không encode thủ công `team%26a` trước khi đưa vào `append`, vì có thể **double encode**.
- Không dùng một giá trị ngăn dấu phẩy cho Multi-value nếu Grafana đích yêu cầu repeated params.

### 18.1. Gợi ý quy trình kiểm tra bot tạo link

1. Kiểm tra host/base path nằm trong allowlist.
2. Định nghĩa contract: source field → target variable name.
3. Lấy **raw value**, không lấy chuỗi encoded sẵn.
4. Xây parameters bằng API đảm bảo encoding từng value.
5. Với multi-values, append mỗi value một lần.
6. Đặt from/to theo mốc hợp lệ.
7. Xem URL đã serialize một lần.
8. Mở link thử trong Grafana và kiểm tra dropdown/query/data.
9. Không log/ghi secrets trong URL.

## 19. Debug: link mở được nhưng dashboard đích sai

Chẩn đoán theo các lớp:

### Lớp A — URL syntax

- Có đúng một dấu `?` bắt đầu query?
- Các params được phân tách bằng `&`?
- Tên keys có phải `var-app`/`var-env`?
- Có encode `&`/`#`/`+`/`%` trong value?
- Có double encoding?
- Với multi-value, có repeated params thay vì dấu phẩy không?
- Có params duplicate ngoài ý muốn không?

### Lớp B — Variable definition

- B có variable name `app`/`env` không?
- Labels hiển thị có đang bị dùng nhầm làm URL key không?
- B.app có Multi-value/Include All đúng nhu cầu không?
- B.app có `skipUrlSync` không?
- Options có chứa value sau decode không?
- Parent/child variables đã refresh hợp lệ không?
- Giá trị ở nguồn có cần mapping sang tên app khác không?

### Lớp C — Query/data source

- Query B có dùng đúng `$app`/`$env`, không dùng tên biến của A?
- PromQL label `service` và LogQL label `service_name` có thực tồn tại không?
- Dữ liệu có trong time range/tenant không?
- Có query error hoặc permission error không?
- Có missing series, null, late logs/traces hoặc retention/sampling không?

### Lớp D — Visualization & links

- Field overrides/transformations có đổi hoặc ẩn field cần link không?
- Data link click đúng series/row hay dùng selection dashboard A?
- Link của checkout và payment có khác nhau không?
- Time range chuyển qua B có đúng không?
- Data link sang Tempo có trace ID đúng và còn trong retention không?

### 19.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| B mở mặc định payment dù A chọn checkout | Truyền `var-service` trong khi B dùng `app` | Map sang `var-app` |
| B chỉ nhận một chuỗi `checkout,payment` | Dùng `:percentencode`/dấu phẩy cho Multi-value | Dùng `:customqueryparam:var-app` |
| Dịch vụ `team&a` bị thành `team` | Chưa encode `&` | Mã hóa value/formatter phù hợp |
| Dịch vụ `payment/api` bị hiện `payment%2Fapi` | Double encoding | Encode một lần, kiểm tra URL builder |
| B chọn checkout nhưng query No data | Value mapping, labels, options hoặc backend | Explore và Query inspector |
| B chọn service ở staging | Thiếu `var-env` hoặc chained variable | Map cả parent variables |
| A chọn All, B chỉ có một service | Include All/refresh/custom all khác | Thử tập options và selections |
| Có `var-app` nhưng B không đổi | Sai name/skipUrlSync/loại biến | Xem definition và URL sync |
| Link sai time range | Không mang from/to hoặc dùng relative | Dùng current/absolute time range |
| Data link click service khác series | Tham chiếu template variable thay vì field label | Dùng built-in field/row variable phù hợp |
| Data link Table không có service | Rename/Filter/Join làm field biến mất | Inspect Data và sửa reference |
| Trace link mở nhưng không thấy dữ liệu | Sai trace ID/tenant/retention/sampling | Kiểm tra log trace ID và Tempo |
| URL đúng nhưng Viewer bị chặn | Quyền dashboard/data source/backend | Kiểm tra RBAC, không nhúng token |
| Sau Save links quay về trạng thái cũ | Provisioning ghi đè | Sửa source-of-truth, deploy/readback |

## 20. Kiểm chứng bằng Explore, Query inspector và Inspect → Data

### Bước 1 — Ghi hợp đồng link

Lập bảng:

| Nguồn A | Variable/field | Đích B | URL parameter | Quy tắc giá trị |
|---|---|---|---|---|
| Dropdown | `service` | `app` | `var-app` | Giữ raw service name |
| Dropdown | `environment` | `env` | `var-env` | Giữ raw environment |
| Dropdown | `cluster` | `cluster` | `var-cluster` | Giữ raw cluster |
| Time picker | Current time range | Time picker | `from/to` | Chuyển đúng epoch/relative |
| Data point | `service` label | `app` | `var-app` | Dùng clicked value khi thích hợp |

Nếu một hàng cần value mapping khác, ghi **mapping table** riêng; không biến quy tắc đó thành regex thiếu kiểm soát.

### Bước 2 — Xem link sau nội suy

Trong Grafana:

1. Mở A và chọn service, env, time.
2. Kích hoạt link cần test hoặc xem preview theo UI.
3. Ghi **URL thực sau nội suy**, không chỉ template `${...}`.
4. Kiểm tra `var-app` và `var-env` có xuất hiện đúng số lần không.
5. Kiểm tra các value đặc biệt đã encoded đúng.
6. Không ghi secrets/PII trong biên bản.

### Bước 3 — Mở link trong phiên sạch

- Dùng cửa sổ/tab mới hoặc phiên kiểm tra độc lập.
- Xác nhận B đúng UID và Grafana org.
- Chờ variables refresh.
- Kiểm tra dropdown `app`/`env`/`cluster` và time range.
- Test Viewer có quyền thực, không chỉ editor/admin.

### Bước 4 — Query inspector ở B

Kiểm tra query sau nội suy:

```promql
sum by (service) (
  rate(http_server_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
```

Đây là query đối chiếu minh họa khi B chọn checkout; tên metric/labels phải có thật. Nếu Query inspector cho thấy `service="payment"`, nguyên nhân nằm ở mapping/variable state. Nếu đúng checkout nhưng backend trả No data, kiểm tra metric/labels/time range/tenant.

### Bước 5 — Inspect → Data

Đọc data frames cuối:

- Labels có thuộc checkout/production không?
- Có series/rows khác service vì regex quá rộng không?
- Transformations có gộp nhiều services, làm mất service labels không?
- Table data links có trace_id ở đúng hàng không?
- Có null/No data hay query error?
- Time timestamps có đúng khoảng incident không?

**Một panel có số liệu không đủ để kết luận link đúng.** Số liệu cần thuộc đúng ngữ cảnh.

### Bước 6 — So với Explore độc lập

Chạy query với filter tường minh trong Explore cùng data source/time range, so với panel B dùng `$app`/`$env`. Nếu query cố định có dữ liệu còn query variable không có, kiểm tra URL value/variable interpolation.

### Bước 7 — Save và readback

1. Save dashboard A (nơi có link) và B (nơi có variables).
2. Reload A, nhấn link.
3. Xem URL và dropdown B sau refresh.
4. Với provisioning, cập nhật cấu hình nguồn/GitOps, deploy, xác minh trạng thái cuối.
5. Thử ít nhất một service khác và một multi-value selection.
6. Ghi rõ kết quả PASS/FAIL, không suy ra từ link mở được.

## 21. Bộ kiểm thử URL encoding và mapping

| Test | Trạng thái A | Kỳ vọng ở B |
|---|---|---|
| **T01** | `service=checkout` | `app=checkout` |
| **T02** | `service=payment` | `app=payment` |
| **T03** | `service=checkout,payment` dạng Multi-value | Hai tham số `var-app`; B chọn hai values |
| **T04** | `service=team&a` | URL có `team%26a`; B chọn đúng `team&a` |
| **T05** | `service=payment/api` | URL có `payment%2Fapi`; không double encode |
| **T06** | `service=checkout blue` | B nhận dấu cách đúng sau decode |
| **T07** | `service=service+a` | B giữ dấu `+`, không nhầm space |
| **T08** | `service=service#blue` | Không bị cắt thành fragment |
| **T09** | `environment=production` | B.env=production |
| **T10** | `environment=staging` | B.env=staging, app options đúng staging |
| **T11** | `service=All` | B hiểu All chỉ khi có Include All tương thích |
| **T12** | A.service value khác B.app option | Báo mismatch/mapping, không tự coi PASS |
| **T13** | B.app có skipUrlSync | URL behavior theo định nghĩa, có bằng chứng |
| **T14** | Mốc incident tuyệt đối | B giữ from/to đúng khi mở lại |
| **T15** | `from=now-1h` | Nhận biết đây là khoảng trượt |
| **T16** | Data link click checkout row | B chọn checkout, không dùng default/source selection khác |
| **T17** | Data link click payment row | B chọn payment, URL khác T16 |
| **T18** | B đổi field names sau transformation | Data link row reference vẫn đúng hoặc được sửa |
| **T19** | B Viewer thiếu quyền Loki/Tempo | Không bypass, thông báo/ghi lỗi quyền |
| **T20** | Sau provisioning deploy | Link mapping, variables và URL behavior vẫn đúng |

**Một test chỉ PASS khi có URL thực, lựa chọn thực của B và dữ liệu/query tương ứng.** Nếu không có Loki/Tempo hoặc quyền, ghi **NOT TESTED**, không bịa kết quả.

## 22. Bài thực hành: A.service → B.app với cả multi-select

### Điều kiện lab

- Có Grafana và quyền chỉnh sửa **hai dashboards thử nghiệm**.
- A có variable `service` và `environment`.
- B có variable `app` và `env`.
- Có Prometheus data source hoặc một nguồn test tương thích trả dữ liệu theo service; Loki/Tempo là mở rộng.
- Có ít nhất hai lựa chọn `checkout`/`payment` hoặc tên dịch vụ test tương ứng.
- Không dùng token, mật khẩu hay dữ liệu khách hàng trong URL.

### Phần A — Tạo hợp đồng variables

1. Ở A, xác nhận variable **Name** là `service`, label có thể là “Dịch vụ”.
2. Ở B, xác nhận Name là `app`, label có thể là “Ứng dụng”.
3. Tương tự `environment → env`.
4. Xác định A.service và B.app có **cùng raw values** hay cần mapping khác.
5. Bật Multi-value cho B.app nếu bài lab cần chuyển hai services.
6. Xem Skip URL sync/Include All và refresh options của cả hai.
7. Ghi bảng hợp đồng trước khi chỉnh link.

### Phần B — Single-select và URL encoding

1. Tại A chọn `service=checkout`, `environment=production`.
2. Tạo data link/panel link tới B theo mẫu:

   ```text
   /d/service-detail/incident-detail?var-app=${service:percentencode}&var-env=${environment:percentencode}
   ```

3. Click thử, xem URL sau nội suy.
4. Xác nhận B.app=checkout và B.env=production.
5. Thử service có dấu slash/ampersand trong lab nếu variable options cho phép.
6. Kiểm tra link không double encode.
7. Ghi kết quả trong bảng T01/T04/T05.

### Phần C — Multi-select và ánh xạ tên biến

1. Tại A bật/chọn Multi-value `checkout` và `payment`.
2. Đổi mẫu link thành:

   ```text
   /d/service-detail/incident-detail?${service:customqueryparam:var-app}&${environment:customqueryparam:var-env}
   ```

3. Kiểm tra URL có **hai** tham số `var-app`.
4. Xác nhận B.app chọn đúng hai services.
5. Thử lại `${service:queryparam}`, quan sát vì sao tạo `var-service` không phù hợp khi B dùng `app`.
6. Thử `?var-app=${service:percentencode}`, ghi sự khác biệt khi multi-value.
7. Khôi phục formatter `customqueryparam` sau kiểm thử.

### Phần D — Giữ thời gian và chained variables

1. Ở A đặt một khoảng thời gian tuyệt đối.
2. Thêm `from=${__from}&to=${__to}` vào URL link khi ngữ cảnh hỗ trợ.
3. Click link, so time picker B với A.
4. Nếu B có `cluster`/`namespace` phụ thuộc `env`, truyền đủ variables cần thiết.
5. Test parent thay đổi làm app options thay đổi.
6. Test service không còn tồn tại ở B, ghi fallback/No data theo phiên bản.
7. Không sửa URL thành service khác chỉ để làm query có dữ liệu.

### Phần E — Data link theo series/row

1. Tạo panel A có nhiều services hoặc một Table có cột `service`.
2. Trong Data links, dùng variable từ **clicked field/row** nếu đúng mục tiêu.
3. Click checkout và payment, so URLs; chúng phải mang hai values tương ứng.
4. Thử một value có ký tự `&`; xác minh encoding.
5. Nếu transformation Rename/Organize làm đổi tên field, cập nhật reference và thử lại.
6. Nếu có log trace_id, thử link sang Tempo theo trace_id, kiểm tra quyền/retention.

### Phần F — Kiểm tra Prometheus/Loki/Tempo

1. Ở B, query Prometheus qua `$app`/`$env`; kiểm tra Query inspector.
2. Nếu Loki có labels phù hợp, query logs của cùng service/time range.
3. Nếu Tempo có trace data, kiểm tra TraceQL/link và chính sách sampling.
4. Nếu tên app thực khác service name, lập mapping có kiểm soát.
5. Không coi Logs No data hoặc Tempo No traces là bằng chứng dịch vụ khỏe.
6. Không dùng biến dashboard làm cơ chế cấp quyền.

### Phần G — Nghiệm thu và bàn giao

1. Thực hiện T01–T20 theo khả năng lab.
2. Lưu ít nhất một URL sau nội suy đã **loại bỏ thông tin nhạy cảm**.
3. Ghi trạng thái dropdown B và query cuối.
4. So một kết quả với Explore độc lập.
5. Save A/B, reload bằng phiên mới.
6. Nếu dashboard được provision, kiểm tra source-of-truth và trạng thái sau deploy.
7. Test bằng Viewer đúng quyền, không chỉ admin.
8. Đánh dấu những tình huống chưa có dữ liệu là NOT TESTED.

### Phiếu nghiệm thu

| Mã | Tiêu chí hoàn thành |
|---|---|
| **AC-01** | Xác định đúng variable names của A/B, không nhầm labels |
| **AC-02** | Ánh xạ `service → app` và `environment → env` đúng |
| **AC-03** | Giải thích được vì sao `:queryparam` không tự đổi tên biến đích |
| **AC-04** | Dùng `:customqueryparam:var-app` để truyền Multi-value |
| **AC-05** | Biết khi nào `:percentencode` phù hợp cho single-select |
| **AC-06** | URL giữ nguyên dấu cách, slash, ampersand, plus, hash sau decode |
| **AC-07** | Phát hiện và sửa double encoding |
| **AC-08** | Không nhầm comma-joined string với repeated URL parameters |
| **AC-09** | Phân biệt mapping tên biến và mapping giá trị |
| **AC-10** | Truyền đúng parent/child variables và time range |
| **AC-11** | B Query inspector/Inspect Data đúng service/environment |
| **AC-12** | Data link dùng đúng clicked series/row khi cần |
| **AC-13** | Không gửi secrets/PII qua URL, backend quyền vẫn đúng |
| **AC-14** | Save/reload/provisioning readback bảo toàn behavior |
| **AC-15** | Loki/Tempo links kiểm tra đúng labels/trace ID khi có dữ liệu |
| **AC-16** | Có bằng chứng ít nhất một link single-value và một link multi-value hoạt động |

## 23. Checklist trước khi phát hành liên kết tương tác

- [ ] Đã xác định đúng dashboard đích và UID/base path thực tế.
- [ ] Biết **variable name** ở nguồn và đích, không dùng display label.
- [ ] Đã lập mapping `source variable → target var-*`.
- [ ] Đã xác minh raw values có tương đương; nếu không, có mapping nghiệp vụ.
- [ ] URL có đúng cấu trúc `?` và `&`.
- [ ] Ký tự đặc biệt trong **value** được encode đúng.
- [ ] Không double encode, không dùng value đã encoded như raw input lần thứ hai.
- [ ] Với single-select, `:percentencode` được dùng khi phù hợp.
- [ ] Với multi-select khác tên, `:customqueryparam` tạo repeated target params.
- [ ] `:queryparam` không bị thêm `var-key=` lần nữa.
- [ ] Đã đặt dấu `&` giữa hai formatter khác nhau.
- [ ] Không dùng `:raw`/`:regex` như cách thay URL encoding.
- [ ] Include All/Custom all semantics ở B đã được kiểm tra.
- [ ] Tập giá trị parent/child ở B hợp lệ sau refresh.
- [ ] `skipUrlSync`/Constant/Hidden variable không làm link vô hiệu ngoài dự kiến.
- [ ] Time range và timezone phù hợp với điều tra.
- [ ] Incident cũ dùng khoảng tuyệt đối để tái hiện.
- [ ] Data link từ point/row dùng đúng giá trị click, không lẫn dashboard selection.
- [ ] Query Prometheus/Loki/Tempo ở B dùng đúng tên biến B và nhãn nguồn.
- [ ] Không kết luận No data là zero/healthy khi link thiếu context.
- [ ] Không có access token, mật khẩu, secret hoặc dữ liệu nhạy cảm trong URL.
- [ ] External URL host được xác minh/cho phép.
- [ ] Viewer có quyền dashboard/data sources hợp lệ.
- [ ] Đã kiểm tra Query inspector, Inspect Data và một query độc lập ở Explore.
- [ ] Dashboard Save/reload và provisioning đã được đọc lại.
- [ ] Có test single, multi, All, ký tự đặc biệt và link với hai rows/series khác nhau.

## 24. Câu hỏi tự kiểm tra

1. Vì sao đổi UID của dashboard nhưng giữ `var-service` không tự chọn đúng `app` ở B?
2. Khác biệt giữa variable name và display label là gì?
3. URL dùng dấu `?` và `&` cho mục đích nào?
4. Vì sao giá trị `team&a` phải thành `team%26a`?
5. Dấu `+` trong query string có thể gây nhầm gì?
6. Double encoding làm `payment%2Fapi` trở thành gì?
7. Vì sao encode toàn bộ query string là sai?
8. Percent-encoding và regex escaping khác nhau thế nào?
9. `var-app=checkout&var-app=payment` khác `var-app=checkout,payment` thế nào?
10. Formatter `${service:queryparam}` tạo key nào?
11. Formatter `${service:customqueryparam:var-app}` tạo key nào?
12. Tại sao `:customqueryparam` hữu ích cho multi-value khi tên biến A/B khác nhau?
13. Vì sao `${service:percentencode}` không tự tạo hai tham số `var-app`?
14. Hai formatter `:queryparam` trong một URL cần dấu gì ở giữa?
15. `${__all_variables}` có tự map `service → app` không?
16. Khi A.service=checkout nhưng B.app chỉ có checkout-api, cần làm gì?
17. Nếu B.app không có checkout trong options, URL hợp lệ có bảo đảm query trả data không?
18. Vì sao phải truyền `env` cùng `app` khi app options phụ thuộc environment?
19. `skipUrlSync` có phải cơ chế bảo mật không?
20. Tại sao `from=now-1h` không tái hiện chính xác một incident trong quá khứ?
21. `__value.time` và `time.window` phù hợp trường hợp data link nào?
22. Khi nào dùng `__field.labels.service` thay vì `$service`?
23. Nếu cột service bị Rename ở Table, data link tham chiếu field cần làm gì?
24. Tại sao `orgId` không tự cấp quyền?
25. PromQL query ở B cần dùng `$app` hay `$service` của A?
26. Loki label `service_name` và Tempo `service.name` có tự được map theo URL không?
27. Một link đúng biến nhưng No data có thể do những nguyên nhân gì?
28. Vì sao không nên để value log không tin cậy quyết định external URL host?
29. Query inspector kiểm tra gì mà chỉ nhìn dropdown không đủ?
30. Cần bằng chứng gì để kết luận link A→B hoàn thành?

## Ghi nhớ

**URL encoding giữ nguyên giá trị khi đi qua cú pháp URL; variable mapping xác định giá trị đó được gán vào biến nào của dashboard đích.** Hai việc này khác nhau và đều bắt buộc. Khi A dùng `service` còn B dùng `app`, `:queryparam` đơn thuần vẫn tạo `var-service`. Với single-select, có thể dùng `var-app=${service:percentencode}`; với multi-select, `${service:customqueryparam:var-app}` tạo repeated params `var-app=...` đúng mục đích.

Sau khi mở link, **chưa đủ** để báo thành công. Hãy xác minh **URL thực → dropdown ở B → variable options → query interpolation → data frames → panel**, cùng **time range, environment, labels và quyền**. Với Prometheus, Loki và Tempo, việc mã hóa/mapping URL không thể sửa dữ liệu nguồn thiếu, làm các service ID khác nhau trở thành tương đương hoặc vượt qua tenant authorization. Liên kết tương tác đáng tin phải **mở đúng đối tượng, đúng thời điểm và có thể kiểm chứng kết quả**.

## Tài liệu tham khảo

- [Grafana Docs — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): cú pháp `var-*`, repeated params và time range.
- [Grafana Docs — Variable syntax](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/): `:queryparam`, `:customqueryparam`, `:percentencode`, `:regex` và `:raw`.
- [Grafana Docs — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): template, field, value, data variables và cách ghép link.
- [Grafana Docs — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): dashboard/panel/data links, Include current time range/variables.
- [Grafana Docs — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): variable names, URL sync và `skipUrlSync`.
- [Grafana Docs — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Multi-value, Include All và options động.
- [Grafana Docs — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): query variables và nội suy regex phù hợp với Prometheus.
