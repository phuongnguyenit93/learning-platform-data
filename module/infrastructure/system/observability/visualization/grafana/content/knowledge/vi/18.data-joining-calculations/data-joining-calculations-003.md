# Trộn nhiều bảng hoặc chuỗi theo cấu trúc dữ liệu thực tế

## Mục tiêu bài học

Một dashboard Grafana đang theo dõi `checkout-api`. Query A từ Prometheus trả **HTTP requests/giây**, query B trả **HTTP 5xx requests/giây**, query C từ PostgreSQL trả **chủ sở hữu dịch vụ**. Người thiết kế muốn có một Table gồm `service`, `request_rate`, `error_rate` và `owner`. Nếu chỉ đặt ba kết quả cạnh nhau rồi mặc định “hàng 1 của A tương ứng hàng 1 của B”, bảng có thể gán **lỗi của payment-api cho checkout-api** khi thứ tự hoặc số hàng khác nhau. Một bảng trông hợp lệ nhưng ghép sai còn nguy hiểm hơn một panel báo lỗi.

Trong Grafana, nhiều transformations hỗ trợ ghép hoặc tổ chức dữ liệu, chẳng hạn **Merge series/tables**, **Join by field**, **Join by labels** và **Concatenate fields**. Chúng không có cùng ngữ nghĩa. Một số thao tác hợp nhất các hàng theo **trường chung**, một số nối các fields thành bảng rộng, một số dùng **labels** để tạo khóa, còn phép ghép theo **Time** đòi hỏi xử lý rõ timestamp và độ phân giải.

Bài thuộc chương **Ghép và tính toán** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Phạm vi là thiết kế dashboard Grafana để truy vấn, trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc các nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning khi điều tra sự cố.

Sau bài học, bạn có thể:

1. Đọc cấu trúc **data frame**, field types, labels, khóa định danh và độ hạt dữ liệu trước khi trộn.
2. Phân biệt **ghép theo khóa**, **hợp nhất bảng**, **nối cột**, **nối theo labels**, **xếp chồng hàng** và **tính toán giữa các series**.
3. Chọn **Merge series/tables**, **Join by field**, **Join by labels** hoặc **Concatenate fields** đúng mục tiêu, không coi chúng là các tên khác nhau của cùng một phép toán.
4. Phân biệt **Inner join**, **Outer join** và tác động đến hàng không khớp, null, thời điểm thiếu mẫu.
5. Tránh nhân bản dữ liệu vì khóa không duy nhất hoặc nhiều-đối-nhiều; không so dữ liệu theo cùng hàng nếu thiếu khóa đáng tin.
6. Chuẩn hóa kiểu, thời gian, labels, đơn vị và mức tổng hợp trước khi ghép; tính các tỷ lệ đúng mẫu số.
7. Biết khi nào nên ghép tại **PromQL/LogQL/SQL**, khi nào phù hợp làm trong Grafana và khi nào nên dùng **data links** thay vì ép joins giữa logs/traces.
8. Chẩn đoán kết quả bằng **Explore, Query inspector, Inspect → Data**, so raw frames với dữ liệu sau mỗi transformation.

> **Nguyên tắc xuyên suốt:** Hãy hỏi **“Hai giá trị này nói về cùng đối tượng và cùng khoảng thời gian hay không?”** trước khi hỏi “dùng transformation nào?”. Nếu chưa chứng minh được điều đó, một phép join có thể tạo ra dữ liệu *có hình thức đúng nhưng ngữ nghĩa sai*.

---

## 1. Dữ liệu của Grafana không phải lúc nào cũng là một bảng SQL

Grafana thường nhận kết quả từ data sources dưới dạng **data frames**: mỗi frame gồm các **fields** có tên, kiểu và dãy giá trị. Một query có thể trả một frame, nhiều frames, một bảng hay nhiều chuỗi thời gian. Một field có thể mang labels và metadata ngoài phần values.

### 1.1. Ba hình dạng cơ bản

**Dạng bảng (tabular)** — mỗi hàng đại diện cho một entity/observation:

| service | environment | request_rate |
| --- | --- | ---: |
| checkout-api | prod | 84.7 |
| payment-api | prod | 32.4 |

**Dạng chuỗi thời gian (time series)** — mỗi điểm có thời điểm và số đo:

| Time (UTC) | checkout-api requests/s |
| --- | ---: |
| 10:00:00 | 80 |
| 10:01:00 | 85 |
| 10:02:00 | 91 |

**Dạng long/narrow** — một bảng có thời gian, chiều định danh và giá trị:

| Time (UTC) | service | request_rate |
| --- | --- | ---: |
| 10:00 | checkout-api | 80 |
| 10:00 | payment-api | 32 |
| 10:01 | checkout-api | 85 |
| 10:01 | payment-api | 31 |

Dạng long có thể phù hợp với Table, nhưng không phải mọi phép join/visualization đều tự hiểu `service` là một series riêng. Có khi cần **Prepare time series**, **Partition by values**, **Rows to fields** hoặc thay query để có frame phù hợp, tùy phiên bản và kiểu dữ liệu. Không thể chuyển kiểu một field hoặc đổi Display name là tự động giải quyết hình dạng bảng.

### 1.2. “Cùng số hàng” không có nghĩa “cùng đối tượng”

Hai queries độc lập:

**Query A — Requests/s**

| service | request_rate |
| --- | ---: |
| checkout-api | 84.7 |
| payment-api | 32.4 |

**Query B — Errors/s**

| service | error_rate |
| --- | ---: |
| payment-api | 2.2 |
| checkout-api | 0.4 |

Nếu ghép hai cột **theo vị trí dòng**:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 2.2 |
| payment-api | 32.4 | 0.4 |

Bảng này **sai**. Đúng phải là:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 0.4 |
| payment-api | 32.4 | 2.2 |

Cần ghép theo **khóa `service`**, không theo row index hay thứ tự trả kết quả.

### 1.3. Bốn câu hỏi nền tảng

Trước khi thêm transformation, ghi lại:

1. **Một hàng hoặc điểm đại diện cho gì?** Một service, một instance, một route, một request, một span hay một bucket thời gian?
2. **Khóa định danh là gì?** `service`, `(service,region)`, `trace_id`, `job_id`, hay `(service,Time)`?
3. **Có duy nhất theo khóa không?** Một service có một hàng hay có nhiều rows theo pods/status/time?
4. **Các số đo có cùng thời điểm/cửa sổ/đơn vị không?** `requests/s` trong 5 phút không tự tương đương `COUNT(*)` của cả ngày.

Nếu chưa trả lời được, nên chuẩn hóa dữ liệu hoặc sửa query trước.

---

## 2. Những thao tác trộn dữ liệu thường bị nhầm lẫn

| Nhu cầu thực | Công cụ thường xem xét | Điều kiện quan trọng |
| --- | --- | --- |
| Nhiều bảng có **trường chung**, muốn hợp nhất các hàng có giá trị khóa chung | **Merge series/tables** | Xác nhận trường chung thực sự là khóa |
| Hai bảng cần ghép theo một **field xác định** như `service` | **Join by field** | Kiểm tra key uniqueness và kiểu Inner/Outer |
| Nhiều time series được định danh bằng **labels**, muốn Table rộng theo label | **Join by labels** | Nhãn join phải tồn tại và định danh đúng |
| Muốn giữ các **fields** của nhiều frames cạnh nhau, không yêu cầu ghép theo khóa | **Concatenate fields** | **Không** mặc định rằng các hàng cùng index liên quan |
| Muốn lấy một giá trị tóm tắt của mỗi series trước khi ghép | **Reduce** rồi ghép | Calculation phải đúng (Last/Mean/Max...) |
| Muốn thay đổi long/wide hoặc tổ chức series theo nhãn | **Prepare time series / Labels to fields / Partition by values** tùy phiên bản | Cấu trúc phải phù hợp visualization |
| Muốn thêm số liệu tính từ hai numeric fields đã khớp | **Add field from calculation** | Hai fields cần cùng khóa/time và đúng đơn vị |
| Muốn nối thêm các **hàng** cùng schema | Query `UNION ALL`, một số bước hợp nhất có kiểm soát hoặc backend | Nối hàng khác ghép cột theo khóa |
| Muốn liên hệ **một log event** với **một trace** | **Data link/correlation** hoặc join theo trace ID nếu có bảng phù hợp | Trace ID có thật; quyền và time range đúng |

Đây là **bảng chọn phương án**, không phải bảo đảm mọi transformation xuất hiện giống nhau ở mọi Grafana version. Kiểu Outer join, cách chọn fields và khả năng kết hợp nhiều nguồn phụ thuộc cấu hình và plugin.

### Một sơ đồ quyết định

```mermaid
flowchart TD
  A["Có nhiều frames/queries cần kết hợp"] --> B{"Mục đích?"}
  B -- "Cộng thêm hàng cùng schema" --> C["UNION ALL / chuẩn hóa tại nguồn"]
  B -- "Thêm cột từ bảng khác" --> D{"Có khóa chung đáng tin?"}
  D -- "Có" --> E["Join by field hoặc Merge<br/>kiểm tra cardinality"]
  D -- "Không" --> F["Không ghép theo row index;<br/>tạo khóa hoặc giữ panels riêng"]
  B -- "Từ nhiều labeled series thành Table" --> G["Join by labels<br/>hoặc Reduce + chuẩn hóa"]
  B -- "Đặt fields cạnh nhau" --> H["Concatenate fields<br/>không suy diễn row matching"]
  B -- "Tính A/B" --> I["Đồng bộ khóa, time, units<br/>rồi Calculate hoặc tính ở backend"]
  E --> J["Inspect Data / xác minh rows"]
  G --> J
  H --> J
  I --> J
```

---

## 3. Merge series/tables: hợp nhất theo các trường chung

Transformation **Merge series/tables** được thiết kế để hợp nhất nhiều kết quả thành một bảng/frame khi các hàng có **giá trị chung ở những fields chung**. Nó không có nghĩa “cộng tất cả số liệu” hoặc “lấy hàng đầu tiên của query này ghép với hàng đầu tiên của query kia”.

### 3.1. Ví dụ phù hợp

Query A:

| service | environment | request_rate |
| --- | --- | ---: |
| checkout-api | prod | 84.7 |
| payment-api | prod | 32.4 |

Query B:

| service | environment | error_rate |
| --- | --- | ---: |
| checkout-api | prod | 0.4 |
| payment-api | prod | 2.2 |

Các trường chung có tên và giá trị giống nhau là `service`, `environment`. Một phép Merge có thể cho:

| service | environment | request_rate | error_rate |
| --- | --- | ---: | ---: |
| checkout-api | prod | 84.7 | 0.4 |
| payment-api | prod | 32.4 | 2.2 |

### 3.2. Khi Merge nguy hiểm

Nếu Query B có thêm `region` nhưng Query A không có:

**Query A**

| service | request_rate |
| --- | ---: |
| checkout-api | 84.7 |

**Query B**

| service | region | error_rate |
| --- | --- | ---: |
| checkout-api | ap-southeast-1 | 0.4 |
| checkout-api | eu-west-1 | 1.0 |

Ghép chỉ theo `service` là **không đầy đủ ngữ nghĩa**: một bên là **toàn service**, bên kia là **từng region**. Dù UI có tạo bảng nào đó, bạn không được coi `84.7` là request rate của từng region. Cần:

- Tổng hợp errors lên **cùng cấp service**, hoặc
- Chia requests xuống **từng region**, hoặc
- Hiển thị ở hai panels/chú giải khác nhau nếu không thể so sánh cùng độ hạt.

### 3.3. Tên field chung cũng có thể gây lỗi

Hai queries cùng trả field tên `Value`, nhưng:

- A: `Value = requests/s`.
- B: `Value = errors/s`.

Tên giống nhau **không phải bằng chứng cùng đại lượng**. Hãy tạo aliases `request_rate` và `error_rate` ngay trong query, hoặc dùng Rename/Organize đúng thời điểm. Mọi trường chung được Merge dùng để nhận diện cần được xem là **khóa** có ý nghĩa chứ không phải trùng tên tình cờ.

### 3.4. Quy trình thử Merge

1. Mở mỗi query riêng trong Explore hoặc Inspector, ghi tên/type các fields.
2. Xác định các trường chung: `service`, `environment`, `region`, `Time`... nếu có.
3. Kiểm tra rằng các giá trị khóa trùng **theo đúng nghĩa** và có type tương thích.
4. Thêm **Merge series/tables** trong Transformations.
5. Kiểm tra trước/sau: bao nhiêu rows, field nào xuất hiện, có null không?
6. Thử một service chỉ có ở một nguồn; xem dữ liệu được giữ hay mất.
7. Thử một khóa có hai rows; xem có bị gộp nhầm/nhân bản không.
8. Nếu kết quả không dễ dự đoán, dùng **Join by field** với khóa tường minh hoặc chuyển phép ghép xuống SQL/backend.

**Lưu ý:** Merge không phải lựa chọn thay thế tổng quát cho SQL Join; semantics và phạm vi trường chung của nó phải được xác minh trên dữ liệu thật.

---

## 4. Join by field: ghép theo khóa rõ ràng

**Join by field** thích hợp khi muốn chọn một field dùng làm khóa ghép. Các biến thể thường gặp gồm **Inner join** và **Outer join** với lựa chọn cho time series/tabular tùy bản Grafana.

### 4.1. Inner join giữ các khóa xuất hiện ở cả hai bên

A — Requests/s:

| service | request_rate |
| --- | ---: |
| checkout-api | 84.7 |
| payment-api | 32.4 |
| catalog-api | 218.2 |

B — Errors/s:

| service | error_rate |
| --- | ---: |
| checkout-api | 0.4 |
| payment-api | 2.2 |

Inner join trên `service` tạo kết quả về **những service có ở cả A và B**:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 0.4 |
| payment-api | 32.4 | 2.2 |

**catalog-api biến mất khỏi bảng**, nhưng không có bằng chứng catalog-api không chạy. Nó chỉ không có khóa khớp ở B. Nếu B thiếu series vì exporter chỉ xuất counter sau lần lỗi đầu, Inner join sẽ **làm mất một service khỏe hoặc một service mất telemetry**.

### 4.2. Outer join giữ các khóa không khớp

Một phép Outer join phù hợp với tabular có thể giữ catalog-api:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 0.4 |
| payment-api | 32.4 | 2.2 |
| catalog-api | 218.2 | null |

**null không đồng nghĩa 0 errors/s**. Bảng có `catalog-api, error_rate=null` cần được diễn giải là **chưa có giá trị khớp từ query B**. Nếu ứng dụng không initialize error counter, điều này có thể bình thường; nếu collector mất dữ liệu, đây có thể là lỗi quan sát. Cần có quy ước riêng.

### 4.3. “Left join” không phải tùy chọn phổ quát

SQL quen với **LEFT/RIGHT/FULL JOIN**, nhưng các chế độ trong **Join by field** của Grafana không nhất thiết có đủ mọi biến thể như SQL. Một số phiên bản nêu **Inner**, **Outer (time series)** và **Outer (tabular)**.

Nếu yêu cầu nghiệp vụ là **“giữ tất cả hàng từ inventory A, kể cả B không có giá trị”**, cách đáng tin nhất thường là dùng **LEFT JOIN trong SQL** hoặc query backend có khả năng giữ tập inventory cố định. Không cố giả định UI Outer join mặc định luôn mang nghĩa left join hay full join trong mọi phiên bản.

### 4.4. Ghép theo một khóa nhưng thực tế cần nhiều khóa

Ví dụ:

| service | region | request_rate |
| --- | --- | ---: |
| checkout-api | ap-southeast-1 | 80 |
| checkout-api | eu-west-1 | 25 |

Query B:

| service | region | error_rate |
| --- | --- | ---: |
| checkout-api | ap-southeast-1 | 0.2 |
| checkout-api | eu-west-1 | 1.0 |

Nếu chỉ join trên `service`, có nguy cơ ghép **cả hai dòng request với cả hai dòng error**, tạo bốn kết hợp. Khóa đúng là **`(service,region)`**, không chỉ `service`.

Giải pháp:

1. Nếu dữ liệu ở SQL, join bằng **hai điều kiện** `A.service=B.service AND A.region=B.region`.
2. Nếu UI chỉ hỗ trợ một join field, cân nhắc tạo **composite key** ổn định ở query (hoặc sử dụng cơ chế nhiều trường nếu phiên bản hỗ trợ và được kiểm thử).
3. Không dùng phép nối chuỗi tùy tiện nếu giá trị có dấu phân cách/chuỗi rỗng. Cần encoding không nhập nhằng hoặc khóa định danh chuẩn.
4. Hoặc tổng hợp cả A và B về cùng cấp service nếu không cần so theo region.

**Một khóa ghép là một hợp đồng định danh**, không phải thứ gì thuận tiện nhất trong dropdown.

---

## 5. Cardinality: vì sao join có thể nhân bản số liệu?

Giả sử A có **hai rows** cùng `service=checkout-api`, B có **ba rows** cùng service.

A:

| service | pod | request_rate |
| --- | --- | ---: |
| checkout-api | pod-a | 40 |
| checkout-api | pod-b | 45 |

B:

| service | status | error_rate |
| --- | --- | ---: |
| checkout-api | 500 | 0.2 |
| checkout-api | 502 | 0.3 |
| checkout-api | 503 | 0.4 |

Nếu join theo `service` mà không tổng hợp, quan hệ **nhiều-đối-nhiều** có thể sinh **2 × 3 = 6 rows**. Nếu lấy `SUM(request_rate)` trên kết quả, mỗi pod có thể bị tính ba lần; request rate tổng trở thành **255** thay vì **85**.

### 5.1. Phân loại cardinality

| Kiểu quan hệ | Ví dụ | Hệ quả |
| --- | --- | --- |
| **1:1** | Một hàng/service bên A và một hàng/service bên B | Thường dễ ghép |
| **1:N** | Một service bên A, nhiều status codes bên B | Có thể lặp số A theo mỗi status |
| **N:1** | Nhiều pods bên A, một inventory row bên B | Dữ liệu inventory lặp, có thể chấp nhận nếu biết rõ |
| **N:M** | Nhiều pods và nhiều status codes cùng service | Dễ nhân bản hàng/tổng |

Không phải mọi transformation đều xử lý duplicates giống SQL join một cách tường minh. **Đừng dựa vào một hành vi cụ thể khi chưa kiểm thử bản Grafana và data frames.** Dù engine gộp, nhân hoặc giữ hàng theo cách nào, **khóa không duy nhất là dấu hiệu cần xem lại mô hình**.

### 5.2. Chọn độ hạt trước khi ghép

Muốn dashboard một hàng/service:

**Bước A:** Query A tính request rate **sum by(service)**.

**Bước B:** Query B tính error rate **sum by(service)**, gộp status codes đúng định nghĩa.

**Bước C:** Ghép hai kết quả theo service, mỗi bên tối đa một giá trị/service cho cùng thời điểm/tập quan sát.

Nếu muốn theo pod và status code, mô hình cần một khóa/chiều thực sự khớp cả hai dữ liệu. Có thể giữ riêng hai panels thay vì ép một bảng nhiều-đối-nhiều thiếu ý nghĩa.

### 5.3. Kiểm thử uniqueness

Hỏi với từng query:

- `service` có unique trong kết quả hiện tại không?
- Nếu không, do `region`, `pod`, `status` hay `Time`?
- Có `null` hoặc empty key không?
- Label values khác chữ hoa/thường hay có dấu cách không?
- Đối tượng bị đổi tên hoặc tái sử dụng ID có làm join nhầm không?

Nếu một khóa không duy nhất, **Group by hoặc query aggregation** trước join chỉ hợp lệ nếu logic tổng hợp phù hợp. Không lấy Mean một enum trạng thái hay cộng latency p95 tùy tiện để “biến thành một dòng”.

---

## 6. Join by labels: khi định danh nằm trong metadata của time series

Prometheus thường trả các series có **labels** như `service`, `region`, `instance`, `route`. Đó không nhất thiết là các cột tabular độc lập ngay từ đầu.

Ví dụ:

```text
request_rate{service="checkout-api",region="ap-southeast-1"} 80
request_rate{service="payment-api",region="ap-southeast-1"} 30

error_rate{service="checkout-api",region="ap-southeast-1"} 0.4
error_rate{service="payment-api",region="ap-southeast-1"} 1.2
```

Mục tiêu: bảng với mỗi hàng là một `service` và các fields request_rate, error_rate. **Join by labels** có thể giúp ghép nhiều kết quả/chuỗi thành bảng rộng dựa trên label mà bạn chọn, tùy cấu trúc frames và tùy chọn Grafana.

### 6.1. Đúng nhãn là quan trọng hơn cùng tên series

Nếu Query A có labels:

```text
service="checkout-api", region="ap-southeast-1"
```

Query B chỉ còn:

```text
service="checkout-api"
```

thì ghép theo service có thể đang trộn **một region** với **toàn bộ service**, tùy query aggregation. Nếu muốn bảng theo service+region, cả hai kết quả phải cùng cấp và có đủ nhãn.

### 6.2. Một lộ trình thực hành

1. Chạy hai query Prometheus với **cùng environment, time range và ý nghĩa thời điểm**.
2. Xác minh labels trong Explore/Inspect Data.
3. Nếu cần **một giá trị/series** để đưa vào Table, chọn Instant query hoặc Reduce với calculation phù hợp và kiểm tra freshness.
4. Thêm **Join by labels**, chọn label dùng ghép nếu transformation hiện hỗ trợ.
5. Đặt tên trường kết quả rõ ràng: `request_rate`, `error_rate`.
6. Kiểm tra các service chỉ xuất hiện ở một bên.
7. Kiểm tra labels còn lại có gây trùng/tách hàng bất ngờ không.
8. Kiểm tra units, null, zero và số hàng.
9. Nếu muốn tính error ratio, bảo đảm cả numerator/denominator nói về **cùng service và cùng cửa sổ**.

### 6.3. Khi labels chưa thành fields

Các thao tác như **Labels to fields** có thể chuyển label metadata thành cột trước khi làm một phép ghép dạng tabular. Trong một số pipeline, transformation này có các bước merge nội bộ, nên vẫn cần xem kết quả, đặc biệt khi labels không đồng nhất giữa series.

Nếu kết quả quá phức tạp, ưu tiên **đổi truy vấn PromQL** để bảo toàn đúng labels rồi để Grafana hiển thị series riêng hoặc chuẩn hóa về một shape dễ hiểu.

### 6.4. Không ghép theo label `job` nếu thực ra cần `instance`

Hai instances cùng `job="checkout-api"` có thể có trạng thái khác nhau. Ghép CPU theo `job` với error rate theo `instance` là mismatch. Khóa đúng có thể là `(job,instance)`, nhưng cần kiểm tra cardinality và chủ đích đo lường.

---

## 7. Concatenate fields: đặt fields cạnh nhau, không phải phép join theo khóa

**Concatenate fields** được dùng khi muốn kết hợp các fields từ nhiều frames thành một tập fields để hiển thị. Nó hữu ích trong những trường hợp dữ liệu đã được **chuẩn bị căn chỉnh** hoặc cần đưa nhiều columns vào cùng panel.

Nhưng hãy nhớ:

- **Nó không chứng minh hàng thứ N ở hai frames có cùng đối tượng.**
- Nó không phải phép join business key.
- Khi số hàng khác nhau hoặc time stamps khác nhau, cần xem cách transformation tạo các rows/null trong phiên bản dùng.
- Nếu dữ liệu chưa align, hiển thị cạnh nhau dễ tạo một bảng “ngụy tương quan”.

### 7.1. Ví dụ gây hiểu lầm

A:

| service | requests |
| --- | ---: |
| checkout-api | 80 |
| payment-api | 30 |

B:

| service | errors |
| --- | ---: |
| payment-api | 1 |
| checkout-api | 3 |

Nếu concatenate, các fields có thể đứng cạnh nhau nhưng điều đó **không đảm bảo errors của payment-api nằm đúng dòng payment-api trong A**.

Cách đúng khi muốn ý nghĩa một hàng/service: dùng Join by field theo service hoặc chuẩn hóa query. Concatenate chỉ thích hợp khi **không cần liên hệ từng row** hoặc mối liên hệ đã được thiết lập vững chắc bên ngoài.

### 7.2. Khi nào dùng hợp lý?

- Một tập fields đã được căn chỉnh có chủ đích theo vị trí và hợp đồng dữ liệu kiểm chứng được.
- Cần kết hợp nhiều fields tách ra từ frames trong một visualization mà không yêu cầu khóa ghép nghiệp vụ.
- Một bước xử lý trung gian, sau đó vẫn phải kiểm tra output schema/row counts.

Nếu đang tạo dashboard điều tra sự cố, **đừng chọn Concatenate chỉ vì kết quả trông giống bảng rộng mong muốn**.

---

## 8. Time series: ghép theo thời gian khó hơn ghép theo tên service

### 8.1. Hai query có timestamp không trùng

Query A — Requests/s:

| Time | request_rate |
| --- | ---: |
| 10:00:00 | 80 |
| 10:01:00 | 85 |
| 10:02:00 | 91 |

Query B — Error rate:

| Time | error_rate |
| --- | ---: |
| 10:00:30 | 0.4 |
| 10:01:30 | 0.2 |
| 10:02:30 | 0.5 |

Các points gần nhau **không có timestamp bằng nhau**. Một phép join trên Time so khớp chính xác có thể không tạo cặp có đủ hai values.

Không được ngầm hiểu `10:00:00` và `10:00:30` là cùng điểm. Với metric rate, mỗi điểm còn đại diện cho một **cửa sổ thời gian** (ví dụ 5 phút), không chỉ một thời điểm độc lập.

### 8.2. Inner và Outer khi join Time

**Inner join theo Time** thường chỉ giữ timestamps có ở cả hai tập.

**Outer join theo Time** có thể giữ hợp của các timestamps và điền giá trị thiếu là null; điều này cho thấy khoảng không align thay vì che mất một query.

| Time | request_rate | error_rate |
| --- | ---: | ---: |
| 10:00:00 | 80 | null |
| 10:00:30 | null | 0.4 |
| 10:01:00 | 85 | null |
| 10:01:30 | null | 0.2 |

Tùy version/type, lựa chọn **Outer (time series)** hỗ trợ việc trộn frames theo thời điểm. Nhưng **null không có nghĩa zero** và không được tùy tiện tính `error_rate / request_rate` với các values ở hai timestamps khác nhau.

### 8.3. Đồng bộ độ phân giải có chủ đích

Có thể cần:

- Dùng **cùng data source query time range** và step khi hợp lý.
- Thống nhất **interval/rate window** trong PromQL.
- Chuẩn hóa UTC/timezone và đảm bảo Time field thực sự có type Time.
- Đổi epoch seconds/milliseconds chính xác.
- Tính aggregation/rollup tại backend theo bucket được định nghĩa.
- Sắp xếp đúng thời gian và xử lý gaps rõ ràng.

**Không nên dùng một phép “điền null bằng giá trị trước đó”** để kết luận errors/requests cùng thời điểm nếu dữ liệu có độ trễ hoặc sampling khác nhau. Forward-fill, interpolation và resampling là **giả định về thế giới thực**, không chỉ là trình bày; phải chứng minh phù hợp.

### 8.4. Không join nhiều services chỉ theo Time

Nếu Query A có 100 series services và Query B có 100 series khác, cùng Time 10:00, join theo Time có thể tạo frame nhiều fields/trùng names nhưng **chưa xác nhận số liệu nào thuộc cùng service**.

Khóa ngữ nghĩa thường là **`(service,Time)`** hoặc **`(service,region,Time)`**; cần cấu trúc frame hoặc phép toán backend phù hợp. Không gộp một số đo của checkout-api với số đo payment-api vì chúng có timestamp giống nhau.

### 8.5. Instant vs Range

**Instant query** lấy giá trị đánh giá tại một thời điểm (thích hợp với Table snapshot), nhưng nguồn có thể dùng sample gần nhất trong giới hạn lookback; đó không nhất thiết là observation được tạo đúng tại thời điểm đánh giá.

**Range query** tạo chuỗi điểm qua một khoảng. Khi join:

- Không dùng Instant của A với Range của B rồi hiểu chúng có cùng miền thời gian.
- Không tính Mean của hai series chỉ vì mỗi series có một con số sau Reduce nếu các cửa sổ/độ mới khác nhau.
- Nếu biến `$__rate_interval` thay đổi theo step, kiểm tra mỗi query có cùng định nghĩa cửa sổ trước khi tính tỷ lệ.

---

## 9. Chuẩn hóa keys và types trước khi ghép

### 9.1. String khác Number

Bảng SQL A có `service_id` kiểu String `"00123"`; B có số `123`. Việc tự Convert A sang Number có thể làm mất leading zeros. Nếu `00123` là mã định danh, **giữ String** ở cả hai nguồn và xác định mapping hợp lệ.

Khi khóa join là số kỹ thuật thật, có thể Convert field type phù hợp; nhưng phải xác nhận không có tràn độ chính xác, null hay những giá trị String không hợp lệ.

### 9.2. Chuỗi có khoảng trắng hoặc chữ hoa/thường

`"checkout-api"` khác `"Checkout-API"` hoặc `"checkout-api "` nếu đối chiếu chính xác. Cần quy tắc chuẩn hóa upstream/query nếu nghiệp vụ coi chúng là cùng đối tượng.

Không tự hạ chữ hoa/thường trên trace IDs, secrets hoặc các IDs có phân biệt chữ hoa khi chưa biết contract.

### 9.3. Composite key

Khóa `service+region` cần được xử lý không nhập nhằng. Tự nối:

```text
service + "-" + region
```

có thể dẫn đến trùng hợp ngoài ý muốn nếu thành phần chứa dấu `-`. Với SQL, ưu tiên join trên hai cột riêng. Nếu buộc tạo composite key ở nguồn, dùng định dạng có escape/độ dài hoặc mã định danh chuẩn và kiểm thử tính duy nhất.

### 9.4. Time field

Kết quả SQL thường có field `time`; Prometheus có field `Time`; Loki log records có timestamp. Tên gần giống không đủ: phải kiểm tra **type Time**, epoch scale và cùng instant.

Không dùng Display name để “sửa” timestamp sai. Nếu cần, Convert field type có kiểm tra định dạng và timezone; ưu tiên chuẩn hóa tại nguồn.

### 9.5. Unit không nằm trong khóa nhưng ảnh hưởng phép tính

Một phép join có thể căn đúng rows nhưng vẫn tạo tỷ lệ sai:

- Query A trả `duration_seconds = 0.42`.
- Query B trả `duration_ms = 420`.

Đây là cùng độ dài thời gian nhưng **khác đơn vị**. Muốn trừ hoặc so sánh, chuẩn hóa số về một đơn vị. Đặt Unit formatter tương ứng **không tự sửa biểu thức Add field from calculation**.

---

## 10. Tính toán sau join: dữ liệu phải cùng nghĩa, cùng cấp và cùng thời điểm

Một phép tính phổ biến là **error ratio**:

\[
\text{Error ratio}
=
\frac{\text{HTTP 5xx requests/s}}{\text{All HTTP requests/s}}
\]

Điều kiện:

- Numerator và denominator dùng **cùng service/region/route scope**.
- Cùng khoảng thời gian hoặc logic tốc độ được chấp nhận.
- Cùng loại request events; không trộn logs count với HTTP request count khi có sampling/drop.
- Denominator có giá trị hợp lệ và lớn hơn 0.
- Biết phải xử lý missing 5xx series như thế nào; null không tự bằng 0.

### 10.1. Sau khi ghép hai fields

| service | requests_per_second | errors_per_second |
| --- | ---: | ---: |
| checkout-api | 80 | 0.4 |
| payment-api | 30 | 1.2 |

Với một calculation thích hợp:

| service | requests_per_second | errors_per_second | error_ratio |
| --- | ---: | ---: | ---: |
| checkout-api | 80 | 0.4 | 0.005 |
| payment-api | 30 | 1.2 | 0.04 |

Nhân `100` chỉ khi muốn output numeric 0–100; nếu để `0.005` và `0.04`, chọn **Unit Percent (0.0–1.0)** để hiển thị **0.5%** và **4%**.

### 10.2. Khi denominator bằng 0

Nếu `requests_per_second = 0`:

- Không được chia 0 rồi hiển thị “0% lỗi” như thể có đủ traffic.
- Có thể giữ ratio **null/không xác định** hoặc áp chính sách nghiệp vụ riêng.
- Phải phân biệt **không có requests** với **không có telemetry**.

Cách trình bày “N/A — không có traffic” tốt hơn một giá trị 0% thiếu ngữ cảnh trong nhiều dashboard SLO.

### 10.3. Tính tại PromQL có thể tốt hơn join trong Grafana

Nếu tất cả số liệu đến từ Prometheus và có labels/định nghĩa thống nhất, nên cân nhắc tính trong một biểu thức PromQL để giữ matching logic gần nguồn:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout-api|payment-api",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout-api|payment-api"
    }[$__rate_interval]
  )
)
```

PromQL dùng **vector matching theo labels của output**. Ví dụ cả hai vế đều `sum by(service)`, giúp tránh join các labels `status` sai khác. Tuy nhiên:

- Nếu thiếu series 5xx, kết quả có thể **thiếu service**, không mặc nhiên bằng 0.
- Nếu mẫu số là 0, phép chia không tự tạo một tỷ lệ SLI hợp lệ.
- Nếu hai vế dùng các cửa sổ/filters khác, phép chia vẫn sai.
- Nếu một bên mất telemetry, không được diễn giải mất series là không có lỗi.

Khi có dữ liệu không đủ, thiết kế thêm panel scrape/telemetry health hoặc policy riêng.

### 10.4. Khi Add field from calculation phù hợp

Trong Grafana, **Add field from calculation** có thể tính trên numeric fields đã có trong data frame. Nó phù hợp nếu:

1. Các fields đã được **ghép đúng một hàng/service hoặc một timestamp**.
2. Cả hai đã là Number và đúng đơn vị.
3. Input không có duplicates tạo ra nhiều kết quả cho cùng một khóa.
4. Xử lý null/0 có chủ đích.
5. Output mới có tên và Unit rõ.

Một calculation không thể tự phát hiện **“error_rate của payment-api bị đặt nhầm vào hàng checkout-api”**. Cần kiểm chứng join trước khi tính.

---

## 11. SQL: thực hiện phép ghép tại backend khi có nhiều khóa hoặc dữ liệu lớn

Trong PostgreSQL, SQL Join thường rõ ràng hơn transformations khi phải ghép trên **nhiều keys**, cần kiểm soát **LEFT/INNER JOIN**, hoặc dữ liệu có hàng triệu rows.

### 11.1. Mô hình ví dụ

Bảng `service_requests_5m`:

| bucket_start | service | region | request_count |
| --- | --- | --- | ---: |
| 10:00 | checkout-api | ap-southeast-1 | 1200 |
| 10:00 | payment-api | ap-southeast-1 | 600 |

Bảng `service_errors_5m`:

| bucket_start | service | region | error_count |
| --- | --- | --- | ---: |
| 10:00 | checkout-api | ap-southeast-1 | 18 |
| 10:00 | payment-api | ap-southeast-1 | 30 |

Khóa phải gồm **bucket_start, service, region**. Nếu chỉ join theo service, có thể ghép các buckets khác thời điểm, các regions khác nhau và nhân bản số liệu.

### 11.2. Query ghép có kiểm soát

```sql
SELECT
  r.bucket_start AS "time",
  r.service,
  r.region,
  r.request_count,
  e.error_count,
  CASE
    WHEN r.request_count > 0
      AND e.error_count IS NOT NULL
      THEN e.error_count::double precision
           / r.request_count
    ELSE NULL
  END AS error_ratio
FROM service_requests_5m AS r
LEFT JOIN service_errors_5m AS e
  ON  r.bucket_start = e.bucket_start
  AND r.service = e.service
  AND r.region = e.region
WHERE $__timeFilter(r.bucket_start)
ORDER BY r.bucket_start, r.service, r.region;
```

Ý nghĩa:

- **LEFT JOIN** giữ mỗi hàng trong bảng requests, kể cả khi bên errors không có hàng.
- `e.error_count = NULL` nghĩa là không có giá trị khớp; **không tự đổi thành 0**.
- Tỷ lệ chỉ tính khi mẫu số dương và error count được quan sát.
- `time` cần được datasource trả là trường thời gian phù hợp.

**Cảnh báo:** Đây là ví dụ mô hình có sẵn các bảng 5 phút. Phải xác nhận rằng `service_errors_5m` thực sự chứa row `error_count=0` khi không có lỗi nếu nghiệp vụ muốn phân biệt 0 với thiếu dữ liệu.

### 11.3. Duplicates trong nguồn vẫn có thể gây nhân hàng

Nếu bảng errors có **hai rows** cùng `bucket_start,service,region` vì một retry của ETL, LEFT JOIN sẽ tạo hai hàng tương ứng. Kết quả có thể tăng tổng requests khi downstream SUM.

Nên:

- Có unique constraint khi dữ liệu được thiết kế là một hàng/khóa.
- Hoặc tổng hợp mỗi bảng về một hàng/khóa trước join.
- Xác nhận số rows và totals trước/sau join.
- Không chữa duplicate bằng cách chọn đại một record nếu chưa biết business semantics.

### 11.4. SQL CAST và timezone

Nếu một bảng có `bucket_start` String và bảng kia có `timestamptz`, cần chuẩn hóa type/timezone. Không join chuỗi `"2026-12-08 10:00"` với timestamp UTC rồi giả định tương đương.

Với dữ liệu lớn, ưu tiên parse/cast tại query/view hoặc ingestion thay vì tải mọi hàng về Grafana rồi Convert field type.

---

## 12. Trộn metrics Prometheus với bảng inventory SQL

Một dashboard trực ca cần thêm thông tin **team owner** cho mỗi service.

Prometheus instant results (ví dụ sau Reduce/Labels to fields):

| service | error_ratio |
| --- | ---: |
| checkout-api | 0.038 |
| payment-api | 0.061 |

SQL inventory:

| service | team | tier |
| --- | --- | --- |
| checkout-api | checkout-team | 1 |
| payment-api | payments-team | 1 |
| catalog-api | catalog-team | 2 |

### 12.1. Mục tiêu của phép ghép

Người xem muốn:

| service | team | tier | error_ratio |
| --- | --- | ---: | ---: |
| checkout-api | checkout-team | 1 | 0.038 |
| payment-api | payments-team | 1 | 0.061 |
| catalog-api | catalog-team | 2 | null |

Đây là mô hình **inventory-driven**: danh sách service kỳ vọng đến từ SQL, metric là thuộc tính có thể thiếu.

### 12.2. Tại sao không nên Inner join?

Nếu catalog-api không có metric mới do collector hỏng, Inner join có thể **loại bỏ catalog-api khỏi bảng**. Dashboard sẽ che đúng đối tượng đang cần cảnh báo.

Một Outer join dạng tabular có thể giữ các hàng không khớp nhưng không phải lúc nào cũng cho phép xác định “lấy tất cả inventory A” chính xác theo kiểu LEFT JOIN. Nếu cần bảo đảm:

- Chọn phép ghép backend **LEFT JOIN** nơi dữ liệu được tích hợp và quyền cho phép; hoặc
- Dùng bảng inventory riêng và một panel telemetry completeness, thay vì ép hai nguồn có quyền/truy xuất khác nhau thành một bảng duy nhất;
- Nếu dùng Grafana transformation, test rõ các services chỉ xuất hiện ở một bên và xử lý null.

### 12.3. Quyền truy cập và data source federation

Grafana có thể kết hợp các kết quả từ nhiều data sources ở lớp visualization nếu queries trả data frames tương thích. Điều này **không có nghĩa** mỗi data source tự có quyền đọc của nguồn khác. Mọi query phải được cho phép độc lập, và transformation không được dùng để lách quyền tenant.

Nếu SQL inventory thuộc tenant khác hoặc không có quyền, panel phải báo lỗi/quyền tương ứng. Không điền team giả hay copy dữ liệu nhạy cảm để làm bảng đẹp.

### 12.4. Thử các trường hợp biên

- Metric có, inventory không có row (dịch vụ mới).
- Inventory có, metric không có (mất telemetry).
- Một service có nhiều team owners trong bảng (N:1 bị phá).
- Cùng service tên ở hai environments: phải thêm `environment` vào khóa hoặc scope.
- Prometheus metric có nhiều instances: reduce/aggregate về service trước khi ghép owner.
- Metric timestamp quá cũ: không diễn giải là trạng thái hiện tại.

---

## 13. Loki logs: ghép events khác ghép metrics

Logs thường là **events**, không phải một giá trị hiện tại cho mỗi service. Một service có thể phát hàng nghìn log lines trong một phút.

Ví dụ:

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "request_id": "req-123",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "error": "payment timeout"
}
```

### 13.1. Ghép log event với thông tin request

Giả sử Query A là logs lỗi, Query B là SQL request metadata. Nếu cả hai có `request_id` **duy nhất hoặc quan hệ đã được định nghĩa**, có thể cần ghép theo request_id.

Nhưng:

- Logs có thể ghi nhiều dòng cho **cùng request_id**.
- SQL có thể chứa nhiều retries/attempts cho request.
- Không phải tất cả logs đều có trace/request ID.
- Data source có thể trả logs ở dạng text/stream chứ không phải một bảng có `request_id` field.
- Ghép theo timestamp gần nhau **không đủ để chứng minh cùng request**.

Nếu cần bảng liên kết chính xác, nên **extract fields**, chuẩn hóa keys và cardinality trước. Với khối lượng lớn, làm phép ghép tại backend/ETL chuyên dụng hoặc dùng data links thường hợp lý hơn.

### 13.2. LogQL metrics để có dữ liệu cùng dạng time series

Ví dụ đếm log lỗi theo service trong cửa sổ 5 phút:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "payment timeout" [5m]
  )
)
```

Đầu ra là **số log lines khớp** trong cửa sổ, **không phải HTTP requests/s**. Không ghép nó với HTTP request rate rồi chia để gọi là “tỷ lệ lỗi HTTP” nếu logs có nhiều dòng/request, sampling hoặc drop.

Nếu muốn so tương quan giữa log spikes và error rate metrics, hai Time series có thể đặt cạnh nhau hoặc trong các panels liên kết. Việc so cùng thời gian hữu ích cho điều tra, nhưng **không biến log count thành số requests lỗi**.

### 13.3. Khi “merge” làm mất nghĩa sự kiện

Một phép Merge dựa trên `service` sẽ không đủ khóa nếu mỗi service có 100 log events. Để liên kết một log với một request, dùng `request_id`/`trace_id` và hiểu quan hệ 1:N/N:M. Nếu mục tiêu là tổng hợp, aggregate logs theo **cùng cửa sổ, labels và đơn vị** trước khi so sánh.

---

## 14. Tempo traces: dùng data links khi join trực tiếp không rõ ngữ nghĩa

Trace data có cấu trúc cây gồm **traces → spans** và nhiều thuộc tính. Một trace ID có thể có hàng chục hoặc hàng trăm spans. Không phải mọi Tempo query tự trả frame tabular với **một hàng/trace**.

### 14.1. Ghép theo trace ID cần phân biệt trace và span

Giả sử một log event có `trace_id`; bảng span search có:

| trace_id | span_id | duration_ms |
| --- | --- | ---: |
| trace-a | span-1 | 20 |
| trace-a | span-2 | 180 |
| trace-a | span-3 | 40 |

Ghép log với bảng spans chỉ theo `trace_id` có thể tạo **ba rows** cho một log event, hoặc nhiều hơn nếu log có nhiều dòng/trace. Nếu bạn SUM số logs sau join, kết quả có thể bị nhân.

Cần biết mục tiêu:

- Một trace cụ thể? **Data link** mở trace trong Tempo.
- Một giá trị/trace? Cần định nghĩa cách chọn/tổng hợp spans (root span? duration của trace? error status?) trước khi ghép.
- Phân bố latency toàn service? Dùng **metrics/tracing metrics** được thiết kế đúng, không chỉ lấy trung bình các spans được tìm thấy.

### 14.2. Data link thường an toàn và rõ hơn

Từ Table Loki logs:

1. Giữ `trace_id` là String nguyên vẹn.
2. Tạo Data link sang Tempo/Explore bằng ID của **row được click**.
3. Giữ time range và tenant/datasource context phù hợp.
4. Kiểm tra trace ID tồn tại trong data frame sau transformations.
5. Nếu trace không tìm thấy, cân nhắc sampling, ingestion, retention, quyền hoặc link sai.

Cách này giữ nguyên ngữ nghĩa **một event → mở trace để điều tra**, không ép một phép join N:M vào Table.

### 14.3. Tránh kết luận quan hệ nhân quả từ một phép join

Một bảng ghép giữa metric spike và trace slow span có thể gợi ý tương quan, nhưng **join trên timestamp/ID không tự chứng minh nguyên nhân**. Muốn xác định root cause cần xem thứ tự các spans, retries, dependencies, deployment events và chất lượng instrumentation.

---

## 15. Chuỗi Time series dài, rộng và nhiều frames

### 15.1. Dạng rộng (wide)

| Time | checkout-api | payment-api |
| --- | ---: | ---: |
| 10:00 | 80 | 30 |
| 10:01 | 85 | 34 |

Một field Time, nhiều fields số. Phù hợp với nhiều visualization Time series.

### 15.2. Dạng dài (long)

| Time | service | request_rate |
| --- | --- | ---: |
| 10:00 | checkout-api | 80 |
| 10:00 | payment-api | 30 |
| 10:01 | checkout-api | 85 |
| 10:01 | payment-api | 34 |

Đây là một bảng events/observations có cột định danh. Để tạo mỗi service một series, có thể cần query pivot hoặc transformations định dạng chuỗi theo version.

### 15.3. Multi-frame

Một data source trả nhiều frames riêng:

```text
Frame A: Time, request_rate   labels: service=checkout-api
Frame B: Time, request_rate   labels: service=payment-api
```

Dạng này giữ labels trong metadata. Một số transformations như **Labels to fields**, **Prepare time series** hoặc **Join by labels** có thể tổ chức lại frames phục vụ Table/Time series.

**Quan trọng:** Việc chuyển dạng không đồng nghĩa phép tính. Một bảng rộng chỉ nói các fields nằm cùng frame; nó không chứng minh các series đã được chọn cùng interval hoặc cùng đơn vị.

### 15.4. Chọn đúng visualization trước khi trộn

- **Time series:** Có thể hiển thị nhiều series riêng mà **không cần ghép** thành một Table.
- **Table:** Thường cần ghép fields thành các cột theo khóa hoặc Reduce để một hàng/service.
- **Stat:** Có thể Reduce riêng mỗi series thay vì join phức tạp.
- **Bar chart:** Cần danh mục và numeric values đúng cấu trúc.
- **State timeline:** Cần identity và trạng thái theo Time, không lấy trung bình mã enum.

Nếu mục tiêu chỉ là đặt requests/s và error ratio cùng dashboard, **hai panels có cùng time range** thường dễ hiểu và ít rủi ro hơn một phép join tính toán phức tạp.

---

## 16. Quy trình cấu hình transformations trong Grafana

Các bước thực hành tổng quát:

1. Mở dashboard, chọn **Edit panel**.
2. Đọc kỹ query A/B/C và data sources tương ứng.
3. Mở **Query inspector** để xem requests/responses, errors, field names và timestamps.
4. Mở **Inspect → Data** hoặc preview, ghi lại số frames/rows/fields trước transform.
5. Xác định mục tiêu: một hàng/service hay một chuỗi/time?
6. Nếu cần, thêm **Convert field type** cho khóa hoặc số, **Labels to fields/Prepare time series** để tạo cấu trúc phù hợp.
7. Nếu cần một giá trị/series, chọn **Reduce** hoặc Instant query với freshness phù hợp.
8. Thêm **Merge series/tables**, **Join by field**, **Join by labels** hoặc **Concatenate fields** theo bài toán đã định.
9. Kiểm tra ngay output sau bước ghép: keys, số rows, null, duplicates và unit.
10. Chỉ sau đó thêm **Add field from calculation**, **Group by**, **Sort by** hoặc **Organize fields** nếu cần.
11. Cấu hình Unit, Decimals, Display name, field overrides, thresholds và link theo đúng field.
12. Thử lựa chọn `environment/service/region`, multi-select/All, time range khác, missing data và error từ một nguồn.
13. Lưu dashboard; nếu có provisioning, export JSON và kiểm tra ở staging.

### 16.1. Trật tự gợi ý khi ghép bảng snapshot

```mermaid
flowchart LR
  A["Queries A/B<br/>raw frames"] --> B["Chuẩn hóa types,<br/>aliases, labels"]
  B --> C["Reduce / Group<br/>một hàng trên khóa"]
  C --> D["Join / Merge<br/>theo khóa đã xác minh"]
  D --> E["Kiểm tra null,<br/>duplicates, rows"]
  E --> F["Add field<br/>from calculation"]
  F --> G["Organize / Unit /<br/>Display name"]
  G --> H["Table / Stat"]
```

Không phải mọi pipeline cần đủ bước; mục tiêu là **mỗi bước có một lý do có thể giải thích**.

### 16.2. Trật tự gợi ý khi ghép time series

```mermaid
flowchart LR
  A["Queries Range"] --> B["Chuẩn hóa Time,<br/>step và labels"]
  B --> C["Xác định mức ghép:<br/>Time / service / region"]
  C --> D["Join/Prepare time series<br/>hoặc tính ở PromQL"]
  D --> E["Kiểm tra gaps,<br/>null và time alignment"]
  E --> F["Calculate nếu dữ liệu<br/>khớp thật"]
  F --> G["Time series / Table"]
```

Cần lưu ý rằng trục thời gian có thể được xây dựng bởi datasource/plugin; không tự ép các series dùng cùng row index khi bước/thời điểm khác nhau.

---

## 17. Data frame schema là hợp đồng, không phải phần trang trí

Một phép join có thể “mất tác dụng” khi query được chỉnh nhẹ:

- `service` đổi alias thành `app`.
- `instance` label bị `sum by(service)` loại bỏ.
- `request_rate` bị gọi lại là `Value`.
- `Time` từ timestamp đổi thành String.
- Query A đổi từ Instant sang Range.
- Biến `region=All` làm số series tăng đột ngột.
- SQL trả thêm hai hàng/service vì có `environment` mới.

### 17.1. Vì sao alias quan trọng?

Một matcher hoặc Join by field chọn `service`; nếu một transformation đổi tên thành `Service` trước bước join, cấu hình có thể không khớp.

Để giảm rủi ro:

1. Ở queries, đặt **tên kỹ thuật ổn định**: `service`, `region`, `request_rate`, `error_rate`.
2. Giữ các khóa cho tới khi join hoàn tất.
3. Chỉ đặt **Display name** thân thiện sau khi ghép.
4. Kiểm tra schema mỗi khi đổi query/alias.
5. Trong provisioning, review diff trên `transformations` và `fieldConfig`.

### 17.2. Tên giống không đảm bảo unit giống

`Value` trong Query A có thể là **requests/s**, trong Query B là **bytes**. Nếu Merge/Join tạo field `Value` chung hoặc suffix không rõ, cần sửa tại query/transform để mỗi đại lượng có tên khác nhau.

Mỗi numeric field nên có:

- Tên và đơn vị.
- Định nghĩa metric.
- Cửa sổ tính.
- Labels/khóa.
- Cách xử lý missing.
- Độ mới của dữ liệu.

Đó là đầu vào cần thiết cho phép join đáng tin.

---

## 18. Null, No data và dữ liệu thiếu sau ghép

### 18.1. Null không phải 0

Sau Outer join:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 84.7 | 0.4 |
| payment-api | 32.4 | null |

Không nên tự dùng `error_rate=null → 0` chỉ để tính `0%`. Bên error_rate thiếu vì:

- Metric 5xx không được initialize.
- Selector/label sai.
- Scrape chưa có mẫu.
- Query B lỗi hoặc thời gian không align.
- Service không phát loại lỗi đó.
- Join key không khớp.

Phải biết lý do trước khi đưa ra chính sách 0/missing.

### 18.2. Hàng bị mất sau Inner join không có nghĩa entity mất

Nếu service không có kết quả từ query B, Inner join loại nó khỏi bảng ngay cả khi A có đầy đủ data. Dashboard nên mô tả **“Services with both metrics present”** nếu chủ ý dùng Inner join.

Nếu dashboard dùng để phát hiện services biến mất khỏi giám sát, cần **inventory-driven coverage check**. Một Inner join thường không thích hợp để làm bằng chứng completeness.

### 18.3. No data khi một nguồn lỗi

Một datasource có thể trả 403, timeout hoặc lỗi query. Không nên cho phép một Outer join với dữ liệu từ nguồn kia tạo ấn tượng cả hai nguồn đều healthy.

- Kiểm tra lỗi từng query trong inspector.
- Hiển thị trạng thái dữ liệu nguồn.
- Không gán null do error thành 0.
- Alerting cần rule/No Data behavior riêng, không phụ thuộc một Table đã transform.

### 18.4. Staleness

Join một metric **mới lúc 10:05** với bảng inventory cập nhật hôm qua có thể chấp nhận, nhưng join một error_rate **mới lúc 09:00** với request_rate lúc 10:05 để tính error_ratio hiện tại là sai. Kiểm tra timestamps và độ mới trước khi tính.

---

## 19. Phát hiện lỗi join bằng chỉ số kiểm thử

Một phép ghép đáng tin nên có những phép kiểm tra tối thiểu.

### 19.1. Row counts

Giả sử:

- A: 3 services, mỗi service một row.
- B: 2 services, mỗi service một row.
- Inner join theo service: kỳ vọng **2 rows**.
- Full/Outer tabular giữ keys từ cả hai bên: kỳ vọng **3 rows** trong ví dụ này.

Nếu kết quả có 6 hoặc 9 rows, hãy nghi ngờ **duplicate key/cardinality**. Nếu không còn row nào, kiểm tra field type, alias, labels và time alignment.

**Đây là kỳ vọng khái niệm theo các phép join tương ứng**; đối với transformation cụ thể, phải đối chiếu output thực để biết cơ chế lựa chọn đang hoạt động.

### 19.2. Totals

Nếu bảng A có request_rate = 80 + 30 = **110 req/s**, sau ghép và xem trong một Table một hàng/service, tổng request_rate **không nên tự tăng** chỉ vì thêm cột error_rate. Nếu thành 220 hoặc 330, có thể đã nhân hàng theo khóa không duy nhất.

### 19.3. Known pairs

Có thể tạo một bộ dữ liệu test:

| service | A | B |
| --- | ---: | ---: |
| alpha | 10 | 100 |
| beta | 20 | 200 |

Đảo thứ tự Query B thành beta trước alpha. Sau join đúng, alpha vẫn phải đi với 100, beta với 200. Nếu không, bạn đã ghép theo vị trí.

### 19.4. Missing pairs

Thêm service gamma chỉ ở A. Quan sát:

- Inner join: gamma vắng mặt theo thiết kế.
- Outer phù hợp: gamma có A và B null.
- Concatenate: phải kiểm tra vì **không bảo đảm ngữ nghĩa row alignment**.

### 19.5. Duplicates

Thêm hai rows alpha ở B. Kết quả cần được kiểm tra và giải thích; nếu không, chưa thể dùng bảng để tính tổng/tỷ lệ.

---

## 20. Query inspector và Inspect Data: tìm đúng lớp gây sai

Đây là chuỗi chẩn đoán nên dùng mỗi khi kết quả ghép không khớp kỳ vọng.

### Bước 1 — Chụp ngữ cảnh

Ghi dashboard/panel, data source UID, query refId A/B, `environment/service/region`, time range, timezone, step/interval và transformations hiện dùng.

### Bước 2 — Xác minh từng query

Trong Query inspector/Explore:

- Query A trả field nào, bao nhiêu rows/series?
- Query B trả field nào, bao nhiêu rows/series?
- Trường join key có type nào?
- Labels/time stamps có khớp không?
- Query lỗi hay thành công nhưng empty?
- Values và units của mỗi field là gì?

### Bước 3 — Xem data frames trước ghép

Tùy UI, Inspect Data có thể đã áp transformations; nếu có tùy chọn raw/after transformations, so sánh cả hai. Hoặc tạm vô hiệu hóa các transformations liên quan để xem các frames nguồn.

**Không gọi một Table sau merge là raw Prometheus response**. Cần biết đang xem ở lớp nào.

### Bước 4 — Thử chỉ phép ghép

Tạm bỏ Add field from calculation/Sort/Organize để chỉ còn bước Join/Merge. So:

- Số hàng.
- Các khóa unique.
- Các hàng missing.
- Fields có bị duplicate/rename.
- Timestamps có align.

### Bước 5 — Khôi phục từng bước

Thêm calculation, filter, sort rồi field overrides từng bước. Nếu một field biến mất, xác định chính transformation nào làm mất.

### Bước 6 — Đối chiếu độc lập

Chạy query tương đương ở nguồn hoặc dùng SQL/PromQL để tính một giá trị kiểm chứng. Không dựa chỉ vào screenshot khi đánh giá đúng/sai của phép tính.

### Bước 7 — Lưu bằng chứng

Trong ticket incident hoặc review dashboard, ghi **source queries, keys, join type, cardinality, row counts, time range và null policy**. Đừng chỉ viết “đã sửa transformation”.

---

## 21. Case study: dashboard báo lỗi 5xx sai dịch vụ

### Bối cảnh

Một dashboard production có Table:

| service | request_rate | error_rate | error_ratio |
| --- | ---: | ---: | ---: |
| checkout-api | 84.7 | 2.2 | 2.6% |
| payment-api | 32.4 | 0.4 | 1.2% |

Nhưng Explore cho thấy:

- checkout-api error_rate = **0.4 req/s**.
- payment-api error_rate = **2.2 req/s**.

Table đã **ghép sai hàng do thứ tự của Query B khác Query A**. Các con số vẫn thuộc miền hợp lý nên khó phát hiện nếu chỉ nhìn màu và ngưỡng.

### 21.1. Điều tra

1. Mở Query inspector của A và B; đối chiếu raw pairs.
2. Xác minh Query A có 2 rows và B cũng có 2 rows nhưng **thứ tự service đảo**.
3. Kiểm tra transformations: đang dùng Concatenate fields thay cho join theo service hoặc đã làm mất field key trước khi ghép.
4. Xóa cấu hình ghép theo vị trí và chọn **Join by field = service** hoặc backend join đúng.
5. Kiểm tra uniqueness mỗi query: một hàng/service.
6. Chỉ sau khi join đúng mới tính `errors/requests`.
7. Đối chiếu tỷ lệ với PromQL cùng labels và time range.

### 21.2. Bảng kỳ vọng sau sửa

| service | request_rate | error_rate | error_ratio |
| --- | ---: | ---: | ---: |
| checkout-api | 84.7 | 0.4 | ≈0.47% |
| payment-api | 32.4 | 2.2 | ≈6.79% |

Rõ ràng, dịch vụ cần ưu tiên điều tra đã đổi từ checkout sang payments. Lỗi join có thể dẫn đến **định tuyến sự cố sai nhóm**.

### 21.3. Kiểm tra thêm

- Bên B chỉ có error metric khi service phát lỗi; xử lý null/missing riêng.
- Nếu có nhiều regions, thêm region vào khóa hoặc aggregate cùng cấp.
- Đối chiếu exact time window.
- Dùng data link sang Loki logs theo **service của hàng** và time range.
- Từ log có trace ID, mở Tempo để xác định đường đi của request có lỗi.
- Không gán “nguyên nhân gốc” chỉ từ bảng đã được sửa; bảng chỉ chỉ ra nơi cần điều tra.

---

## 22. Case study: một service biến mất vì Inner join

### Bối cảnh

Bảng inventory SQL có ba services: checkout-api, payment-api, catalog-api. Query Prometheus hiện chỉ có metrics từ hai services đầu. Người thiết kế chọn **Inner join** để thêm cột error ratio vào inventory.

### Quan sát

Table sau join chỉ còn checkout-api và payment-api. On-call hiểu nhầm catalog-api **không còn được triển khai**.

### Thực tế có thể là

- Catalog-api vẫn có trong inventory nhưng mất scrape.
- Prometheus query lọc nhầm environment.
- Service mới không phát metric lỗi.
- Query đang ở time range không có samples.
- Một backend có độ trễ cập nhật.

### Hướng sửa

1. Xác nhận inventory là nguồn đáng tin để xác định dịch vụ kỳ vọng.
2. Đừng dùng Inner join nếu bảng có trách nhiệm báo missing telemetry.
3. Cân nhắc Outer join phù hợp và xác minh hàng không khớp.
4. Nếu cần chính xác quan hệ “giữ mọi inventory”, dùng backend LEFT JOIN hoặc thiết kế monitor completeness riêng.
5. Hiển thị `metric_status: present/missing` hoặc giá trị null có ý nghĩa, **không ép thành 0% lỗi**.
6. Tạo đường điều tra `up`, scraper health và labels nếu có.
7. Test với một service mới và một service cố ý không trả series.

### Bài học

**Kiểu join là lựa chọn vận hành.** Inner join có thể hợp lý để so các services có đủ hai số liệu, nhưng thường không nên dùng để **đếm services kỳ vọng hoặc phát hiện mất quan sát**.

---

## 23. Case study: join theo Time làm tỷ lệ lỗi trống

### Bối cảnh

Query A trả request rate mỗi phút vào `10:00,10:01,10:02`. Query B trả error rate vào `10:00:30,10:01:30,10:02:30`.

Người dùng dùng Join by field theo `Time`, loại Inner, rồi tính `error_rate/request_rate`. Kết quả không có rows hoặc chỉ có vài điểm khớp ngẫu nhiên.

### Chẩn đoán

1. Xem raw timestamps cả hai nguồn trong Inspect Data.
2. Xác nhận loại Time (UTC instant), không phải String.
3. Kiểm tra Query options: step, min interval, instant/range.
4. Kiểm tra window của `rate` và cách timestamp được đánh giá.
5. Không dùng `nearest row` tùy ý để coi hai điểm cách 30 giây là cùng thời điểm.
6. Nếu cả A/B từ Prometheus và là cùng đại lượng HTTP requests, cân nhắc **tính tỷ lệ trong PromQL** để quản lý vector labels/step nhất quán.
7. Nếu từ hai nguồn khác nhau, định nghĩa chính sách bucket/resample có căn cứ trước khi join.

### Cải tiến

- Chọn cách tính tại backend có cùng time window, hoặc hiển thị hai chuỗi riêng.
- Với dữ liệu đã được bucket đúng, thực hiện join trên timestamps/bucket keys có cùng quy ước.
- Giữ null khi thiếu sample; không tự thay bằng 0 chỉ để biểu đồ kín.
- Ghi rõ điều kiện alignment trong panel description/runbook.

---

## 24. Bài tập thực hành có hướng dẫn

### Thực hành A — Merge bảng theo service

**Chuẩn bị** hai queries trả bảng A: `service,request_rate` và B: `service,error_rate`, mỗi query có một row/service.

**Nhiệm vụ:**

1. Ghi thứ tự rows của mỗi bên.
2. Cố tình đảo thứ tự B.
3. Dùng **Merge series/tables** và xem kết quả.
4. Dùng **Join by field = service** và so sánh.
5. Tạo thêm một service chỉ có ở A; so Inner/Outer tùy khả năng.
6. Ghi số rows và null values sau mỗi bước.

**Tiêu chí đạt:** Không ghép theo vị trí, giải thích được vì sao service thiếu ở một bên không tự bằng error_rate 0.

### Thực hành B — Labels và nhiều series Prometheus

**Chuẩn bị** queries request/error rates theo `service` hoặc `region`.

**Nhiệm vụ:**

1. Quan sát labels trên mỗi frame trong Inspect.
2. Dùng query Instant/Reduce để tạo snapshot nếu mục tiêu là một hàng/service.
3. Thử **Join by labels** khi cấu trúc/phiên bản hỗ trợ.
4. Đổi một query từ `sum by(service)` thành `sum by(service,region)`.
5. Giải thích vì sao dữ liệu hai bên không còn cùng cấp.
6. Sửa bằng cách aggregate hai bên về cùng labels trước khi ghép.

**Tiêu chí đạt:** Khóa ghép phản ánh ngữ nghĩa, không chỉ field name.

### Thực hành C — Join Time có lỗ hổng

**Chuẩn bị** hai time series với timestamps lệch nhau 30 giây.

**Nhiệm vụ:**

1. Thử Inner join theo Time.
2. Quan sát số rows còn lại.
3. Thử Outer mode phù hợp, ghi số null.
4. Không dùng fill zero.
5. Đề xuất một chính sách align thời gian hoặc tách panels.

**Tiêu chí đạt:** Không biến các timestamps gần nhau thành cùng quan sát nếu chưa có quy ước.

### Thực hành D — SQL composite keys

**Chuẩn bị** hai bảng số liệu có `(bucket_start,service,region)`.

**Nhiệm vụ:**

1. Dùng JOIN theo `service` và quan sát nhân bản.
2. Dùng JOIN theo đầy đủ ba keys.
3. Đếm rows và tổng request trước/sau.
4. Thử một row errors bị thiếu.
5. Giải thích khác nhau giữa null và 0 trong kết quả.

**Tiêu chí đạt:** Không tăng tổng do duplicate/khóa thiếu.

### Thực hành E — Logs sang traces bằng Data link

**Chuẩn bị** Table Loki logs có fields `service`, `trace_id` và `message`.

**Nhiệm vụ:**

1. Kiểm tra raw log có trace ID.
2. Giữ `trace_id` là String.
3. Tạo Data link sang Tempo từ row.
4. Kiểm tra một log request có nhiều spans.
5. Giải thích vì sao join log với mọi span theo trace ID có thể nhân bản rows.
6. Kiểm tra time range, tenant/permission và missing trace.

**Tiêu chí đạt:** Chọn cơ chế liên kết phù hợp thay vì ép dữ liệu tracing vào một bảng join sai độ hạt.

---

## 25. Bảng chẩn đoán lỗi ghép dữ liệu

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Error rate gắn sai service | Concatenate/ghép theo vị trí thay vì key | Join theo `service` và kiểm tra pairs |
| Tổng requests tăng sau join | Duplicate key hoặc N:M | Aggregate về một row/key, kiểm tra cardinality |
| Service biến mất khỏi Table | Inner join loại unmatched key | Dùng Outer/LEFT nếu mục tiêu cần giữ inventory |
| Nhiều null sau Join by Time | Timestamps khác step/offset | Chuẩn hóa time/step, không tùy tiện fill zero |
| Merge tạo rows ngoài dự đoán | Trường chung không phải khóa thật | Đặt alias/keys tường minh, xem shared fields |
| Join by labels không khớp | Query labels khác cấp hoặc bị aggregation xóa | Chuẩn hóa labels và grain |
| Query A có 1 row/service, B có nhiều | Nhãn `status`/`region` chưa gộp | Tổng hợp B theo cùng cấp trước join |
| Cột `Value` bị mơ hồ | Hai queries dùng tên field trùng | Alias `request_rate`, `error_rate` |
| Join key là String ở A, Number ở B | Type không tương thích | Chuẩn hóa có kiểm chứng, không làm mất ID |
| Table sau transformation thiếu `trace_id` | Filter/Organize fields đã xóa | Kiểm tra transform output, giữ identity cần thiết |
| Ratio 0% dù B không có data | Null đã bị ép 0 hoặc fallback | Kiểm tra missing policy/telemetry completeness |
| Time series không có điểm | Inner join không có timestamp trùng | So raw times, đổi chiến lược alignment |
| Data source 403, Table chỉ còn cột từ nguồn khác | Permission/query error một bên | Sửa quyền theo policy, không coi null là zero |
| SQL join có duplicate | Nhiều rows/key ở database | Unique constraint/aggregate, kiểm tra totals |
| Logs count bị hiểu là requests | Sai đơn vị/đối tượng đếm | Giữ log lines và HTTP requests tách biệt |
| Trace join làm nhân log events | Một trace có nhiều spans | Data link hoặc aggregate trace ở đúng grain |
| Đổi variable làm bảng ghép sai | A/B dùng filter scope khác | Đồng bộ environment/service/region/time |
| Một panel mới thêm query nhưng kết quả sai | RefId, schema, transformations cũ | Audit pipeline trước khi clone/đưa vào prod |
| Một field null bị hiển thị “Healthy” | No value/Value mapping sai | Đổi text hiển thị; phân biệt null/missing |
| Tải dashboard quá chậm | Fetch nhiều series/rows và join ở Grafana | Lọc/aggregate tại source, hạn chế cardinality |

---

## 26. Bài tập tự kiểm tra

### Câu 1 — Khóa đúng

Query A trả `service,request_rate` theo thứ tự checkout rồi payment. Query B trả `service,error_rate` theo thứ tự payment rồi checkout.

**Hỏi:** Có thể Concatenate rồi tin các hàng tự trùng không? Công cụ nào phù hợp hơn?

### Câu 2 — Inner và Outer

A có services `alpha,beta,gamma`. B chỉ có `alpha,beta`.

**Hỏi:** Inner join theo service sẽ có mấy keys? Nếu cần phát hiện gamma thiếu metric, nên làm gì?

### Câu 3 — N:M

A có hai rows checkout-api theo `pod`; B có ba rows checkout-api theo `status`.

**Hỏi:** Join theo service có nguy cơ tạo bao nhiêu cặp? Hệ quả với SUM(request_rate)?

### Câu 4 — Nhiều khóa

Hai bảng có `service` và `region`, cùng service xuất hiện ở hai regions.

**Hỏi:** Khóa `service` có đủ không? Cách xử lý nào đáng tin?

### Câu 5 — Merge

Query A và B có chung `service`, nhưng cả hai cũng có field `Value` biểu diễn hai đại lượng khác.

**Hỏi:** Vì sao shared field name gây nguy cơ? Nên sửa thế nào?

### Câu 6 — Join by labels

A có label `service,region` còn B chỉ có `service` vì đã `sum by(service)`.

**Hỏi:** Có được ghép B với từng region của A rồi hiểu là error rate vùng đó không?

### Câu 7 — Time mismatch

A có timestamp `10:00:00`, B có `10:00:30`.

**Hỏi:** Inner join trên Time có chắc ghép được? Có nên tự fill 0 để tạo ratio không?

### Câu 8 — Error ratio

Sau join, checkout-api có `request_rate=80` và `error_rate=0.4`.

**Hỏi:** Error ratio fraction và percent tương ứng bao nhiêu?

### Câu 9 — Mẫu số 0

Payment-api có `request_rate=0`, `error_rate=null`.

**Hỏi:** Có thể báo 0% HTTP errors không? Cần phân biệt những trường hợp gì?

### Câu 10 — PromQL

Hai vế chia metric trong PromQL, vế A còn label `status`, vế B chỉ còn `service`.

**Hỏi:** Cần làm gì để vector matching đúng grain?

### Câu 11 — Inventory

SQL inventory có catalog-api nhưng Prometheus không có series của catalog-api trong 5 phút.

**Hỏi:** Inner join có phù hợp khi dashboard phải phát hiện mất telemetry không?

### Câu 12 — Log counting

Loki trả `count_over_time(... |= "timeout" [5m])=20` và Prometheus trả 100 HTTP requests trong cửa sổ.

**Hỏi:** Có thể tự tính “20% request timeout” bằng cách chia 20/100 không?

### Câu 13 — Tracing

Một log row có trace_id trỏ tới trace có năm spans.

**Hỏi:** Join log theo trace_id với mọi spans có nguy cơ gì? Khi nào Data link tốt hơn?

### Câu 14 — Long vs wide

Một bảng có `Time,service,request_rate` với nhiều hàng trên cùng Time.

**Hỏi:** Khi vẽ Time series theo service có nhất thiết phải dùng Join by field không?

### Câu 15 — Tên field

Một SQL query đổi alias `service` thành `app`, nhưng transformation Join by field vẫn chọn `service`.

**Hỏi:** Bạn chẩn đoán như thế nào?

### Câu 16 — Đổi timezone

SQL trả timestamp local UTC+07 không có timezone, Prometheus trả UTC.

**Hỏi:** Vì sao join theo Time dễ sai? Cách sửa đúng?

### Câu 17 — No Data

Query B trả 403, Query A trả dữ liệu.

**Hỏi:** Nếu bảng cuối vẫn hiện cột A, có thể kết luận B không có events/metrics không?

### Câu 18 — Test đảo thứ tự

Bạn kiểm thử join bằng cách đảo thứ tự rows của một query mà bảng cuối vẫn đúng.

**Hỏi:** Vì sao đây là test có giá trị nhưng chưa đủ?

### Câu 19 — Provisioning

Dashboard import từ môi trường khác, Query C thêm field `environment` nhưng Query A/B không có field này.

**Hỏi:** Phải kiểm tra những gì trước khi chạy Merge ở production?

### Câu 20 — Tính toán

Một dashboard tính `p95_latency_seconds + error_rate` rồi dùng Unit milliseconds.

**Hỏi:** Lỗi ngữ nghĩa là gì?

---

## 27. Đáp án tham khảo

1. **Không.** Thứ tự rows không phải khóa. Dùng **Join by field = service** hoặc Merge với các trường chung được kiểm chứng, và xác minh output.
2. Inner join có **hai keys alpha,beta**. Nếu cần thấy gamma mất metric, dùng inventory-driven Outer/LEFT strategy hoặc panel completeness; phân biệt null với 0.
3. Có thể tạo **2 × 3 = 6 cặp** trong mô hình N:M. SUM requests sau join có thể bị nhân ba; cần aggregate về cùng grain trước.
4. **Không đủ.** Khóa thường là **`(service,region)`**, hoặc aggregate hai bên về một hàng/service. Trong SQL join trên cả hai fields.
5. `Value` là tên trùng tình cờ nhưng giá trị khác nghĩa. Đặt alias tường minh `request_rate` và `error_rate`; xác nhận fields chung dùng để ghép thực sự là keys.
6. **Không.** B có thể là rate toàn service. Muốn rate theo region phải query B cùng grain/labels hoặc tổng hợp A lên service.
7. Inner Time join không có cặp nếu timestamps khác nhau. **Không** điền zero không có căn cứ; cần align time/step theo policy hoặc giữ hai series riêng.
8. `0.4 / 80 = 0.005`, tương đương **0.5%**.
9. **Không.** Mẫu số 0 làm tỷ lệ không xác định; null errors còn có thể là metric missing. Cần kiểm tra traffic, source coverage và chính sách hiển thị.
10. Tổng hợp/giữ labels theo cùng grain, ví dụ hai vế cùng **`sum by(service)`**, rồi kiểm tra missing/zero; không ép ghép sai labels.
11. **Không nên.** Inner join loại catalog-api. Dùng Outer/LEFT hoặc completeness panel theo inventory và kiểm tra scrape/labels.
12. **Không thể tự suy ra.** 20 log lines không nhất thiết là 20 requests; logs có thể nhiều dòng/request, sampling, drop hoặc filter khác.
13. Một log có thể thành năm rows và làm sai count/tổng. Data link mở trace cụ thể thường rõ ràng hơn nếu mục tiêu là điều tra một trace.
14. **Không nhất thiết.** Có thể dùng chuẩn bị Time series/labels hoặc query/visualization phù hợp; Join by field không tự tạo đúng series identity.
15. Xem Inspector Data và transform editor, xác nhận field name cuối, sửa alias/matcher theo contract và test một service có dữ liệu.
16. Hai timestamps có thể chỉ cùng instant khi timezone rõ. Chuẩn hóa UTC/timezone tại nguồn/query trước, không join chuỗi giờ địa phương với UTC theo cảm giác.
17. **Không.** 403 là lỗi truy cập. Cần xử lý permission/tenant/query status; không được giải thích là 0 hay No data hợp lệ.
18. Giúp phát hiện ghép theo row index. Nhưng vẫn phải test duplicate keys, missing values, timezone, type, multi-select và N:M.
19. Kiểm tra schema chung, khóa thực, `environment` có thuộc grain không, row counts, null và hành vi Merge trước khi deploy; không để field mới làm ghép nhầm.
20. **Không hợp lý.** p95 là duration seconds, error_rate là requests/s; cộng chúng không có đơn vị vật lý có nghĩa. Unit milliseconds không chữa lỗi phép tính; nên hiển thị riêng hoặc chọn công thức có định nghĩa.

---

## 28. Checklist trước khi lưu panel trộn nhiều bảng hoặc chuỗi

- [ ] Đã xác định mỗi row/series **đại diện cho đối tượng và khoảng thời gian nào**.
- [ ] Đã xác định **khóa ghép thực**, không chỉ chọn field tên giống nhau.
- [ ] Đã kiểm tra khóa **unique** hay quan hệ 1:1, 1:N, N:1, N:M.
- [ ] Không ghép theo row index/thứ tự trả về nếu không có hợp đồng dữ liệu chứng minh điều đó.
- [ ] Có quyết định rõ khi nào dùng Merge, Join by field, Join by labels, Concatenate fields.
- [ ] Nếu cần **nối hàng** thay vì ghép cột, đã chọn phương án thích hợp như backend UNION.
- [ ] Nếu join cần nhiều keys, đã dùng SQL/composite key đáng tin hoặc điều chỉnh mức tổng hợp.
- [ ] Query A/B/C có **cùng phạm vi environment, service, region và time range** khi cần so sánh.
- [ ] Đã phân biệt Instant/Range, time step, window và timestamp freshness.
- [ ] Time fields có đúng type, timezone và epoch unit.
- [ ] Các fields số có đúng kiểu, đơn vị và không bị nhầm bytes/bits/seconds/ms.
- [ ] Labels của Prometheus có cùng **grain** trước Join by labels.
- [ ] SQL field names/aliases và schema sau transformations vẫn khớp.
- [ ] Đã kiểm tra số rows/series trước và sau ghép.
- [ ] Đã thử **đảo thứ tự rows** một query để phát hiện position-based misjoin.
- [ ] Đã thử **missing key, duplicate key và null values**.
- [ ] Không đổi null từ nguồn thiếu thành 0 nếu chưa có cơ sở.
- [ ] Không dùng Inner join để tạo dashboard completeness mà không ghi rõ giới hạn.
- [ ] Mọi tính toán sau join có đúng phép đo, mẫu số và đơn vị.
- [ ] Không cộng các metric khác đơn vị hoặc lấy Mean mã trạng thái enum.
- [ ] Khi logs và metrics được đặt cùng Table, đã phân biệt log events với HTTP requests.
- [ ] Trace IDs giữ nguyên String, không bị join N:M hoặc Convert Number làm hỏng.
- [ ] Có data links sang Loki/Tempo khi drill-down rõ hơn join trực tiếp.
- [ ] Đã kiểm tra Query inspector, Explore và Inspect Data trước/sau transformations.
- [ ] Đã thử performance với nhiều series, multi-select và All variables.
- [ ] Phân quyền data sources/tenants được kiểm tra độc lập; transformations không thay thế security.
- [ ] JSON provisioning/transformations được version-control và test staging khi schema đổi.
- [ ] Tiêu đề, mô tả và Unit của panel phản ánh **chính xác** dữ liệu sau ghép.

---

## 29. Tổng kết và tài liệu tham khảo

Việc trộn nhiều bảng hoặc chuỗi trong Grafana là bài toán **mô hình dữ liệu trước, lựa chọn transformation sau**. Sự khác nhau giữa các công cụ có ý nghĩa vận hành:

- **Merge series/tables:** Hợp nhất dữ liệu trên những trường chung; phải kiểm tra các trường đó thật sự xác định cùng bản ghi.
- **Join by field:** Ghép theo trường khóa tường minh; Inner/Outer quyết định giữ hoặc bỏ những hàng không khớp.
- **Join by labels:** Hữu ích khi định danh series nằm trong labels; điều kiện là cùng grain và labels tương ứng.
- **Concatenate fields:** Đưa các fields từ frames cạnh nhau; không tự xác nhận row index có ý nghĩa liên hệ.
- **Reduce/Prepare time series/Labels to fields:** Chuẩn bị shape và độ hạt dữ liệu; không phải phép join có thể thay thế tùy ý.
- **Add field from calculation:** Chỉ có ý nghĩa sau khi fields đã được căn đúng theo khóa, thời gian và đơn vị.

Đối với metrics, nên cân nhắc tính toán tại PromQL hoặc SQL nếu query có đủ thông tin. Đối với logs và traces, không ép nhiều events/spans thành một bảng join nếu chỉ cần **drill-down qua data link**. Khi bảng cuối trông đúng nhưng con số đáng ngờ, trở lại **Query inspector → data frames → khóa ghép → cardinality → null/time alignment → calculation** để tìm lớp gây sai.

Tài liệu chính thức để tra cứu theo phiên bản Grafana và công cụ liên quan:

- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Join by field](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-field)
- [Grafana — Merge series/tables](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#merge-series-tables)
- [Grafana — Join by labels](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-labels)
- [Grafana — Concatenate fields](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#concatenate-fields)
- [Grafana — Data frames](https://grafana.com/developers/plugin-tools/key-concepts/data-frames)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [PostgreSQL — Table expressions and joins](https://www.postgresql.org/docs/current/queries-table-expressions.html)
