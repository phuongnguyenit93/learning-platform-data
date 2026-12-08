# Chuẩn bị trường định danh, liên kết và chỉ số cho sơ đồ nút

> **Chương:** Trực quan chuyên biệt  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

**Node graph** trong Grafana giúp biểu diễn **thực thể (nodes)** và **mối quan hệ giữa chúng (edges)**. Thay vì chỉ đọc các đường thời gian, người vận hành có thể thấy dịch vụ nào gọi dịch vụ nào, liên kết nào có lưu lượng hoặc độ trễ cao, và từ một nút chuyển tới dashboard, logs hoặc traces liên quan.

Tuy nhiên, Node graph không thể tự biến một danh sách CPU, một biểu thức PromQL bất kỳ hoặc các dòng log rời rạc thành sơ đồ phụ thuộc chính xác. Người xây dựng phải chuẩn bị **khóa định danh ổn định**, **các cặp nguồn–đích có ý nghĩa**, **chỉ số/đơn vị của từng nút và cạnh**, cùng hình dạng data frame mà visualization hiểu được.

Bài này hướng dẫn thiết kế tập dữ liệu `nodes` và `edges`, giải thích các field bắt buộc và tùy chọn, tạo ví dụ topology `gateway → checkout → payment/inventory`, chuẩn hóa các chỉ số RED (Rate, Errors, Duration), kiểm tra tính nhất quán trước khi hiển thị, và nối sơ đồ với Explore/Prometheus/Loki/Tempo để hỗ trợ điều tra sự cố.

**Sau bài học, người học có thể:** xác định khi nào dùng Node graph; thiết kế khóa `id` của node và edge; đảm bảo `source`/`target` tham chiếu đúng; đặt `mainstat`, `secondarystat`, `arc__*` và `detail__*` theo đúng kiểu/đơn vị; cấu hình panel và data links; nhận diện lỗi thiếu nút, nhân đôi cạnh hoặc sai ngữ nghĩa chỉ số.

## 1. Khi nào nên dùng Node graph?

Node graph phù hợp khi câu hỏi có dạng **“ai liên hệ với ai?”**:

| Câu hỏi vận hành | Node graph giúp gì? | Công cụ bổ trợ |
|---|---|---|
| Dịch vụ checkout gọi dependency nào? | Thể hiện các cạnh có hướng checkout → payment, inventory | Trace/Service map để kiểm chứng quan hệ |
| Liên kết nào có tỷ lệ lỗi hoặc độ trễ cao? | Gắn stat, màu hoặc nét vào cạnh | Time series để biết lỗi bắt đầu lúc nào |
| Dịch vụ nào có nhiều dependency? | Nhìn topology và nhóm quan hệ | Bảng chi tiết hoặc inventory có lọc |
| Điểm nghẽn có liên quan tới một request cụ thể? | Khoanh vùng dependency nghi vấn | **Tempo** để mở trace và span đúng request |
| Trong 30 phút lỗi tăng ở đâu? | Có thể thể hiện snapshot theo time range | Prometheus Time series, Loki logs |
| CPU từng instance biến đổi theo thời gian ra sao? | Không phải lựa chọn đầu tiên | Time series / Table / Profiles |

Các nút có thể biểu thị services, instances, databases, queues hoặc network devices; cạnh có thể là request, kết nối hoặc một quan hệ phụ thuộc được thu thập. **Phải định nghĩa rõ ý nghĩa của node và edge** trong mô tả panel. Một cạnh trong sơ đồ inventory (`A phụ thuộc B`) không nhất thiết chứng minh đang có lưu lượng gọi B ở thời điểm hiện tại.

### Phân biệt ba đồ thị dễ nhầm

- **Node graph:** biểu diễn **mối quan hệ** giữa thực thể và các số liệu mô tả quan hệ.
- **Time series:** biểu diễn **giá trị thay đổi theo thời gian**; một điểm có timestamp và số đo.
- **Trace waterfall:** biểu diễn **các spans của một request cụ thể** và quan hệ cha–con trong thực thi; Node graph thường là topology **tổng hợp** của nhiều request.

Một sơ đồ nút có thể tóm tắt quan hệ quan sát được từ traces, nhưng không thay thế trace ID, span timing hay sampling context. Khi cần tìm nguyên nhân, hãy sử dụng Node graph để tìm **vùng nghi vấn**, sau đó mở dữ liệu nguồn để kiểm chứng.

~~~mermaid
flowchart LR
    G["gateway"] -->|"HTTP calls"| C["checkout"]
    C -->|"payment RPC"| P["payment"]
    C -->|"inventory query"| I["inventory"]
~~~

Sơ đồ trên chỉ là **topology minh họa**. Để hiển thị trong Grafana, hình cần được mã hóa thành bản ghi `nodes` và `edges`, chứ không phải gửi trực tiếp đoạn Mermaid tới Node graph panel.

## 2. Hợp đồng dữ liệu: tối thiểu phải có edge với ba field

Theo **Data API** của Node graph, bộ dữ liệu tối thiểu là một **data frame của các edges**; Grafana có thể suy ra nodes từ `source` và `target`. Nếu muốn tên, các chỉ số hoặc metadata riêng của từng node, nên cung cấp thêm **data frame `nodes`**.

| Frame logic | Field bắt buộc | Kiểu | Điều kiện |
|---|---|---|---|
| **`nodes`** (nếu cung cấp) | `id` | **string** | Duy nhất cho mỗi thực thể trong phạm vi graph |
| **`edges`** | `id` | **string** | Duy nhất cho mỗi quan hệ/cạnh |
| **`edges`** | `source` | **string** | Bằng đúng một `nodes.id` của node đầu |
| **`edges`** | `target` | **string** | Bằng đúng một `nodes.id` của node cuối |

Một bảng dữ liệu chỉ có `service` và `rps` **chưa đủ** để tạo Node graph đúng nghĩa; phải có thông tin **quan hệ**. Ví dụ `source="checkout"` và `target="payment"` là một cặp có ý nghĩa, còn `source="checkout"` và `target=125` là nhầm lẫn giữa ID với metric.

### Cách Grafana nhận diện frame

Node graph có cơ chế nhận diện qua metadata, tên frame hoặc `refId` và các field đặc trưng; trong tích hợp bằng Data API, có thể dùng `frame.meta.preferredVisualisationType = 'nodeGraph'`, tên/`refId` là `nodes` hoặc `edges`. Các plugin chuyên dụng có thể tự phát đúng định dạng này. Khi dùng nguồn bảng như SQL/CSV, chỉ đổi lựa chọn visualization sang Node graph **không đảm bảo** query sẽ được nhận diện; cần đảm bảo cấu trúc field, tên/định dạng kết quả theo plugin.

**Đọc thật trong Inspect → Data:** phải nhìn thấy frame cạnh với `id`, `source`, `target` có kiểu string; frame nodes bổ sung phải có `id` kiểu string và những field tùy chọn đã được map. Đừng dựa vào tiêu đề cột hiển thị nếu field name nội bộ đã bị transformation đổi khác.

### Khác nhau giữa hai chế độ

1. **Chỉ có edges:** phù hợp proof-of-concept đơn giản; Grafana suy ra các node xuất hiện trong `source/target`. Ít metadata riêng cho node.
2. **Có nodes + edges:** phù hợp sơ đồ vận hành vì có `title`, `subtitle`, `mainstat`, `secondarystat`, `arc__*`, `detail__*`, màu/icon/size.

Trong bài lab, chọn **nodes + edges** để học rõ cả định danh, quan hệ và chỉ số.

## 3. Thiết kế ID ổn định cho nodes

`id` là khóa kỹ thuật dùng để nối cạnh, **không phải nhãn đẹp cho người xem**. Nó phải không rỗng, là chuỗi, duy nhất trong phạm vi và ổn định khi time range/metric thay đổi.

### Quy ước khuyến nghị

Nếu hệ thống có hai environment và các service cùng tên, không dùng mỗi `checkout` làm ID. Có thể dùng:

~~~text
svc:staging:gateway
svc:staging:checkout
svc:staging:payment
svc:staging:inventory
svc:prod:checkout
~~~

Trong đó:

- `svc` xác định loại node (service).
- `staging` hoặc `prod` phân biệt environment.
- Thành phần cuối là tên service chuẩn từ telemetry hoặc service catalog.

Nếu hệ thống có nhiều cluster/region/tenant, định nghĩa **phạm vi danh tính** rộng hơn, ví dụ `svc:prod:eu-1:checkout`, nhưng chỉ dùng những thành phần thực sự cần phân biệt. Không tạo `id` từ **timestamp, một giá trị p95, vị trí hàng** hoặc chỉ số thứ tự ngẫu nhiên: chúng thay đổi khi refresh và làm đứt tham chiếu edge.

| Field | Giá trị ví dụ | Vai trò |
|---|---|---|
| `id` | `svc:staging:checkout` | Khóa duy nhất để edge tham chiếu |
| `title` | `checkout` | Tên dễ đọc dưới nút |
| `subtitle` | `Service · staging` | Loại và ngữ cảnh |
| `detail__owner` | `team-commerce` | Metadata trong context menu |

Nếu đổi tên service do thay đổi instrumentation, cần xác định đây là **cùng thực thể đổi nhãn** hay **một thực thể mới**. Giữ ID ổn định khi business identity không đổi; cập nhật đồng bộ edges khi identity thật sự đổi.

### Kiểm tra trước khi vẽ

- **Uniqueness:** không có hai hàng nodes cùng `id`.
- **Referential integrity:** mọi `edges.source` và `edges.target` trỏ tới một node hợp lệ nếu đang cung cấp frame nodes đầy đủ.
- **Consistency:** so sánh string chính xác, tránh `checkout` khác `Checkout` hoặc `svc:prod:checkout` khác `svc:staging:checkout`.
- **No null:** không có `id` rỗng/null; giữ kiểu string thay vì number nếu ID có dấu gạch, dấu hai chấm hoặc số 0 đầu.
- **No accidental merging:** hai đối tượng khác nhau không dùng chung ID chỉ vì chung display title.

Node graph có thể hiển thị một node **không kết nối cạnh** khi được cung cấp trong frame nodes; điều này có thể có ý nghĩa với service không có dependency, nhưng phải phân biệt “thực sự không kết nối” với “thiếu dữ liệu thu thập”.

## 4. Thiết kế edge có hướng và khóa quan hệ

Mỗi edge mô tả **một quan hệ theo định nghĩa của graph**. Nếu mục tiêu là “service A gọi service B”, quy ước:

~~~text
source = service gọi đi
target = service nhận lời gọi
~~~

Ví dụ `checkout → payment` khác `payment → checkout`. Hai quan hệ có thể cùng tồn tại nếu thực tế có gọi hai chiều, nhưng không nên tự sinh cạnh ngược chỉ để hình đẹp.

| `id` của edge | `source` | `target` | Ý nghĩa |
|---|---|---|---|
| `call:staging:gateway:checkout` | `svc:staging:gateway` | `svc:staging:checkout` | Gateway gọi checkout |
| `call:staging:checkout:payment` | `svc:staging:checkout` | `svc:staging:payment` | Checkout gọi payment |
| `call:staging:checkout:inventory` | `svc:staging:checkout` | `svc:staging:inventory` | Checkout gọi inventory |

### Khi một cặp node có nhiều quan hệ

Một service có thể gọi cùng dependency bằng HTTP và gRPC, hoặc nhiều endpoint. Phải lựa chọn:

1. **Gộp thành một edge** khi mục tiêu là topology cấp service; tổng hợp metrics về cùng source–target trong khoảng thời gian thống nhất.
2. **Tách các edges** khi muốn phân biệt protocol/operation; mỗi edge có `id` riêng như `call:staging:checkout:payment:http` và `call:staging:checkout:payment:grpc`.

**Không để hai hàng edges trùng `id`**, kể cả khi `source`/`target` giống nhau. Cũng không nên gộp đơn giản độ trễ p95 bằng cách cộng hai p95 của các operation; percentile của nhóm kết hợp phải tính từ dữ liệu phân phối/histogram đủ thông tin hoặc định nghĩa phù hợp.

### Những edge cần cảnh giác

- **Self-edge `A → A`:** có thể là self-call hợp lệ, nhưng cũng có thể do gán sai source/target. Đặt quy tắc kiểm tra theo loại quan hệ.
- **Edge vô chủ:** source/target không tồn tại trong danh mục nodes hoặc dùng sai environment.
- **Edge “ma”:** metric hay trace quá cũ tạo cảm giác service đang gọi dependency dù trong time range hiện tại không có lưu lượng. Ghi rõ loại quan hệ là *inventory* hay *observed calls*.
- **Quan hệ suy đoán:** hai service đều có log lỗi trong một phút không chứng minh một service đã gọi service kia.

## 5. Các field số liệu của node: đúng nghĩa và đúng kiểu

Node graph có thể dùng các field tùy chọn để hiển thị tên, số liệu và metadata. Theo tài liệu Grafana Node graph, những tên field hữu ích gồm:

| Field trong `nodes` | Kiểu | Vai trò |
|---|---|---|
| `title` | string | Tên nút dưới hình tròn |
| `subtitle` | string | Ngữ cảnh bổ sung dưới tên |
| `mainstat` | string hoặc number | Chỉ số chính bên trong node |
| `secondarystat` | string hoặc number | Chỉ số thứ hai bên trong node |
| `arc__*` | number | Một phần tỷ trọng để vẽ vòng cung, các phần cộng thành 1 |
| `detail__*` | string hoặc number | Trường thông tin bổ sung trong context menu |
| `color` | string hoặc number | Màu node theo cấu hình hỗ trợ |
| `icon` | string | Tên icon Grafana hỗ trợ; có thể thay phần số liệu/nhãn mặc định trong nút |
| `nodeRadius` | number | Bán kính node, đơn vị pixel |
| `fixedX` / `fixedY` | number | Tọa độ cố định theo hỗ trợ layout; cần cung cấp đồng bộ khi sử dụng |

**Chú ý tên/case:** Tài liệu Node graph hiện hành trình bày nhiều field bằng chữ thường như `mainstat`, `secondarystat`, `subtitle`. Một số hướng dẫn của **plugin** hoặc API cũ dùng dạng `mainStat`, `secondaryStat`, `subTitle`. **Hãy map đúng tên field theo plugin và phiên bản của môi trường thực hành**, kiểm tra trong Inspect và đối chiếu tài liệu plugin; không giả định hai kiểu viết được mọi nguồn tự đổi cho nhau.

### Chọn hai chỉ số có ngữ nghĩa rõ

Ví dụ, trên node checkout:

- `mainstat = 125`, kiểu **number**, đơn vị thiết lập ở **Nodes → Main stat unit** là requests/second.
- `secondarystat = 0.82`, kiểu **number**, đơn vị ở **Nodes → Secondary stat unit** là seconds.
- `title = checkout`, `subtitle = Service · staging`.

Khi data frame giữ giá trị số, Grafana có thể áp dụng unit và số chữ số thập phân. Nếu thay `mainstat` bằng chuỗi `"125 req/s"`, panel có thể chỉ hiển thị nguyên văn chuỗi, giảm khả năng cấu hình unit nhất quán hoặc tính toán tiếp.

**Không trộn đơn vị** trong một field: nếu graph có node service và node database nhưng `mainstat` của service là requests/s còn database là bytes, chọn unit toàn panel sẽ gây hiểu nhầm. Có thể tách loại graph, chuẩn hóa ý nghĩa stat hoặc đặt cách hiển thị rõ cho từng loại node khi plugin hỗ trợ.

### Quy tắc thời gian cho số liệu

Node graph hiển thị **snapshot/tổng hợp trong khoảng thời gian người xem chọn**, không phải đồ thị thời gian bên trong từng node. Trước khi đưa stat vào:

1. Nêu rõ metric đang thể hiện `rate 5 phút`, `p95 trong 15 phút` hay `giá trị mới nhất`.
2. Đồng bộ time range và nhãn giữa node/edge; tránh lấy node từ 1 giờ nhưng edge từ 5 phút mà không ghi chú.
3. Kiểm tra `null`, thiếu series và stale data; không tự đặt 0 cho một service không có telemetry.
4. Ghi title/description hoặc liên kết tới Time series để xem **khi nào** giá trị biến động.

## 6. Các field số liệu của edge: lưu lượng, độ trễ và trạng thái

Đối với `edges`, ngoài ba field bắt buộc, Node graph có thể đọc:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| `mainstat` | string hoặc number | Số chính khi hover edge, ví dụ calls/s |
| `secondarystat` | string hoặc number | Số phụ, ví dụ p95 call duration |
| `detail__*` | string hoặc number | Metadata khi click edge |
| `thickness` | number | Độ dày đường nối; mặc định thường là 1 |
| `color` | string | Màu CSS/HTML hợp lệ để thể hiện trạng thái hoặc loại quan hệ |
| `strokeDasharray` | string | Nét đứt/nét liền theo mẫu dash nếu bản Grafana hỗ trợ |
| `highlighted` | boolean | Field **đã deprecated** từ Grafana 10.5 theo tài liệu; nên dùng màu thay thế |

**Ví dụ:** edge `checkout → payment` có `mainstat=78` requests/s, `secondarystat=0.95` seconds, `detail__protocol="gRPC"`. Nó mô tả **lưu lượng và độ trễ của lời gọi checkout đến payment** nếu hệ telemetry thật sự đo đúng quan hệ đó, chứ không phải tổng số HTTP requests vào checkout.

### Thiết kế thickness và color có trách nhiệm

- Nếu muốn edge có lưu lượng cao dày hơn, **chuẩn hóa** metric từ rps sang độ dày có giới hạn, ví dụ 1–6 pixel; không đặt `thickness=10000` vì một cạnh có 10.000 requests/s.
- Dùng màu để biểu diễn ý nghĩa đã nêu trong legend/description: ví dụ màu theo nhóm dependency hoặc mức lỗi, **không dùng màu “đỏ” chỉ do giá trị p95 cao nếu chưa có SLO**.
- Nếu dùng `strokeDasharray` để đánh dấu quan hệ **gián tiếp hoặc chưa xác nhận**, ghi rõ đó là quy ước thiết kế và chỉ sử dụng khi dữ liệu thực sự cung cấp loại quan hệ.
- Đừng dùng `highlighted` mới trong cấu hình được duy trì lâu dài vì tính năng đã deprecated theo tài liệu hiện hành.

Edge không phải một chuỗi thời gian; để biết lưu lượng tăng từ mốc nào, thêm data link tới panel Time series tương ứng.

## 7. Vòng cung `arc__*`: tỷ lệ thành phần, không phải số tuyệt đối

Node graph có thể vẽ vòng cung màu quanh node bằng các field bắt đầu với `arc__`. Các phần phải **cộng thành 1** cho mỗi node (với tỷ lệ hữu hạn không âm). Ví dụ:

| Node | `arc__success` | `arc__error` | Tổng |
|---|---:|---:|---:|
| gateway | 0.994 | 0.006 | **1.000** |
| checkout | 0.976 | 0.024 | **1.000** |
| payment | 0.982 | 0.018 | **1.000** |
| inventory | 0.997 | 0.003 | **1.000** |

Nếu `arc__error = 0.024` thì tỷ lệ lỗi là **2,4%**; phần còn lại `arc__success=0.976` là 97,6%. Nếu query trả phần trăm theo thang **0–100** như 2,4, phải chia 100 trước khi đưa vào `arc__error`.

~~~text
error_rate = errors_per_second / total_requests_per_second
arc__error = error_rate                  # 0..1
arc__success = 1 - error_rate            # 0..1
~~~

**Cảnh báo:** Khi không có traffic, mẫu số bằng 0 hoặc không có dữ liệu, **không có tỷ lệ hợp lệ**. Đừng âm thầm điền `arc__success = 1` và tô node “xanh hoàn toàn” khi service thực ra không gửi telemetry. Cần xử lý trạng thái unknown/no data riêng và kiểm tra tương thích với cách trình bày Node graph.

### Chọn màu cho vòng cung

Trong trình chỉnh sửa Node graph, phần **Nodes → Arc sections** có thể chọn những field dùng để tô vòng và màu tương ứng. Trong tích hợp bằng data frame, `arc__*` có thể đi kèm `config.color.fixedColor`. Khi tự cấu hình arc sections trên panel, tùy chọn này có thể **ghi đè** cơ chế tự nhận `arc__*`/`color`.

Không nên mô tả một arc `CPU` và một arc `Memory` nếu hai giá trị này là hai tỷ lệ sử dụng độc lập, ví dụ 80% CPU và 70% RAM, vì 0,8 + 0,7 = 1,5 **không phải các phần của cùng một tổng**. Nếu muốn xem CPU/Memory, dùng `mainstat`/`secondarystat` hoặc panels riêng thay vì ép thành một vòng thành phần.

## 8. Metadata `detail__*` và liên kết điều tra

Các field tiền tố `detail__` bổ sung ngữ cảnh khi người dùng **click node/edge**; tên hiện trong menu có thể được đặt thân thiện bằng `config.displayName` khi plugin cung cấp. Ví dụ:

| Field | Giá trị minh họa | Tại sao hữu ích |
|---|---|---|
| `detail__owner` trên node | `team-commerce` | Biết nhóm phụ trách |
| `detail__env` trên node | `staging` | Xác nhận phạm vi |
| `detail__version` trên node | `v1.24.3` | Đối chiếu triển khai |
| `detail__protocol` trên edge | `gRPC` | Biết kiểu kết nối |
| `detail__operation` trên edge | `AuthorizePayment` | Biết đường gọi nào đang được đo |

**Không đưa bí mật** như auth token, API key, session cookie, nội dung request chứa thông tin cá nhân vào `detail__*` chỉ vì nó không hiện trên vòng tròn. Metadata vẫn có thể tới trình duyệt và được người có quyền xem dữ liệu truy cập.

### Data link cho node và edge

Node graph hỗ trợ **Data links** để mở dashboard, panel hoặc tài nguyên có liên quan trong phạm vi quyền truy cập. Khi data source đã cấu hình sẵn data links, có thể cần **field override** nếu muốn thay link. Theo tài liệu Node graph, **Actions không được hỗ trợ** cho visualization này.

Những đích liên kết hữu ích:

1. **Node checkout → Dashboard chi tiết checkout** với time range và environment đang xem.
2. **Node payment → Explore/Prometheus** để xem requests/s, tỷ lệ 5xx, p95.
3. **Edge checkout → payment → Loki** để lọc logs theo service/time range và tìm `trace_id`.
4. **Edge checkout → payment → Tempo** chỉ khi đã có **trace ID hợp lệ** hoặc một truy vấn tìm trace được hỗ trợ; không tự tạo trace ID từ edge ID.
5. **Runbook/team ownership** nếu được phép công khai cho đối tượng xem dashboard.

Hãy thử nhấp từng link với tài khoản có quyền phù hợp, xác minh URL được nội suy chính xác và **không chuyển nhầm dữ liệu giữa staging/prod**. Link tới Explore hoặc dashboard đích **không tự cấp quyền**; Grafana/data source/backend vẫn cần kiểm soát truy cập.

## 9. Bộ dữ liệu mẫu hoàn chỉnh: nodes và edges

Để người học có thể dựng lại sơ đồ theo cùng hợp đồng, dưới đây là **hai bảng CSV giả lập**. Chúng mô tả bốn dịch vụ `staging` và ba lời gọi; các chỉ số chỉ để thực hành, không lấy từ hệ production.

### 9.1. Nodes: mỗi dòng là một service

~~~csv
id,title,subtitle,mainstat,secondarystat,arc__success,arc__error,detail__owner
svc:staging:gateway,gateway,API gateway,250,0.12,0.994,0.006,team-platform
svc:staging:checkout,checkout,Service staging,125,0.82,0.976,0.024,team-commerce
svc:staging:payment,payment,Service staging,78,0.95,0.982,0.018,team-payments
svc:staging:inventory,inventory,Service staging,60,0.14,0.997,0.003,team-supply
~~~

**Ý nghĩa:** `mainstat` là incoming requests/s của service; `secondarystat` là p95 latency tính bằng seconds; hai field `arc__*` là tỷ lệ request success/error trong **cùng tập traffic**. Nếu hệ lab tính lỗi theo HTTP 5xx, phải nêu rõ định nghĩa “error” trong mô tả panel và không mặc định status 4xx cũng là lỗi máy chủ.

### 9.2. Edges: mỗi dòng là một quan hệ gọi đi

~~~csv
id,source,target,mainstat,secondarystat,thickness,color,detail__protocol
call:staging:gateway:checkout,svc:staging:gateway,svc:staging:checkout,125,0.82,4,#5794F2,HTTP
call:staging:checkout:payment,svc:staging:checkout,svc:staging:payment,78,0.95,3,#FF9830,gRPC
call:staging:checkout:inventory,svc:staging:checkout,svc:staging:inventory,60,0.14,2,#B877D9,HTTP
~~~

**Ý nghĩa:** `mainstat` của edge là calls/s trên liên kết; `secondarystat` là p95 duration của **lời gọi đó**, không nhất thiết bằng p95 của server node đích. Các thickness 4/3/2 là **giá trị hiển thị minh họa**, không phải kết quả ngầm định từ requests/s.

### 9.3. Kiểm tra tính toàn vẹn của ví dụ

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Nodes có bao nhiêu ID? | 4, không trùng |
| Edges có bao nhiêu ID? | 3, không trùng |
| `source/target` có trong danh sách nodes? | Cả 6 tham chiếu đều hợp lệ |
| Vòng arc của checkout? | 0.976 + 0.024 = 1 |
| Edge checkout → payment có đúng chiều? | source checkout, target payment |
| Các stat là numbers? | 250, 0.12, 125, 0.82, 78, 0.95... không bị đọc thành chuỗi |
| Quan hệ node/edge có nghĩa thời gian? | Chỉ có ý nghĩa snapshot **nếu query nguồn thực sự lấy cùng time range** |

Nếu đọc CSV qua plugin, đảm bảo cấu hình column types là **string** cho `id/source/target/title/subtitle` và **number** cho stats, arcs, thickness. Một file CSV có chữ số ở các cột metric vẫn có thể bị plugin đọc thành string nếu không map kiểu.

## 10. Đưa dữ liệu vào Node graph panel

Grafana Node graph **không tự tạo topology** từ mọi data source. Cần một data source hoặc pipeline trả ra đúng data frames. Hai đường thực hiện thường gặp:

### Cách A — Nguồn dữ liệu/API hoặc plugin hỗ trợ Node graph

1. Chuẩn bị hai tập `nodes` và `edges` có schema như mục 9.
2. Dùng data source đã cài đặt/hỗ trợ phù hợp. Ví dụ **Infinity data source**, khi được phép dùng và đã cài đặt, có định dạng truy vấn `Nodes - Node Graph` và `Edges - Node Graph` cho CSV/JSON; cấu hình từng query về đúng format.
3. Map các cột ID, source, target và chỉ số đúng tên/kiểu field mà plugin kỳ vọng. **Không tự giả định plugin dùng đúng case** như mọi tài liệu khác; kiểm tra bảng preview và hướng dẫn phiên bản plugin.
4. Trong panel editor chọn visualization **Node graph**.
5. Mở **Inspect → Data** để kiểm tra kết quả; xác nhận số nodes/edges và field types.
6. Ở **Nodes options / Edges options**, đặt unit cho main/secondary stats; cấu hình arc sections nếu có.
7. Thử hover/click từng node và edge, xem stats, metadata và data links.

**Ghi chú về Infinity:** đây là ví dụ **plugin ngoài nguồn Prometheus/Loki/Tempo** dùng để dựng một graph từ dữ liệu chuẩn hóa; bài không yêu cầu cài thêm plugin trong hệ production. Nếu tổ chức có backend trả trực tiếp node graph frames, dùng backend đó theo chính sách của tổ chức.

### Cách B — Tạo các bảng bằng SQL hoặc pipeline telemetry

Một API/service inventory hoặc một lớp tổng hợp có thể xuất:

~~~sql
-- Ví dụ hình dạng logic; không phải schema sẵn có của Grafana.
SELECT
  service_key AS id,
  service_name AS title,
  service_type AS subtitle,
  request_rate AS mainstat,
  p95_seconds AS secondarystat
FROM prepared_service_nodes;

SELECT
  relation_key AS id,
  caller_key AS source,
  callee_key AS target,
  call_rate AS mainstat,
  call_p95_seconds AS secondarystat
FROM prepared_service_edges;
~~~

**Hai bảng `prepared_service_nodes` và `prepared_service_edges` là giả định**, phải có pipeline tạo ra chúng và data source/plugin chuyển kết quả thành frames đúng định dạng Node graph. Chỉ chạy hai câu SQL trong panel mà không bảo đảm tên frame/query format **có thể chưa đủ** cho visualization nhận đúng nodes/edges.

Nếu nguồn SQL dùng nhiều query, có thể cần cấu hình `refId`/frame name hoặc chuyển đổi phù hợp. Xem **Inspect/Data** và tài liệu tích hợp Node graph để xác nhận thay vì cố sửa layout khi schema sai.

## 11. Chuẩn bị topology và chỉ số từ Prometheus, Loki, Tempo

### 11.1. Prometheus cho chỉ số; quan hệ phải được mô hình hóa riêng

Prometheus lưu metrics theo nhãn. Nó thường rất phù hợp để tính **rates, error ratios, latency percentiles**, nhưng **không tự suy ra cặp caller–callee** nếu instrumentation không cung cấp nhãn hoặc metric quan hệ.

Ví dụ metric giả định có nhãn `service`, `env`:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging"}[$__rate_interval])
)
~~~

Kết quả có thể dùng để điền `mainstat` của nodes sau bước join với service inventory. Nếu hệ thống có metric **client-side** mang nhãn caller/callee, ví dụ `http_client_requests_total{caller_service="checkout",callee_service="payment"}`, có thể truy vấn:

~~~promql
sum by (caller_service, callee_service) (
  rate(http_client_requests_total{env="staging"}[$__rate_interval])
)
~~~

Sau đó cần **chuẩn hóa labels thành `source`/`target`, thêm edge `id` và join metadata**. Đây là tên metric/labels **ví dụ**, không mặc định tồn tại trong Prometheus. Nếu hệ thống không có thông tin caller/callee, không được tạo cạnh chỉ vì hai service có metric cùng lúc.

### 11.2. Loki cho bằng chứng sự kiện, không tự sinh topology

Logs có thể chứa trường `upstream_service` hoặc `downstream_service`, nhưng quan hệ gọi đi chỉ đáng tin khi được ứng dụng ghi rõ và đủ phạm vi. LogQL phù hợp để **lọc logs** và kiểm chứng edge đã biết:

~~~logql
{service="checkout",env="staging"} |= "payment"
~~~

Query này chỉ tìm **dòng log chứa chuỗi `payment`**, không chứng minh mọi dòng tạo một lần gọi thực tế hay quan hệ checkout → payment. Nếu log có `trace_id`, nên dùng để mở trace chính xác, thay vì đếm dòng như calls/s nếu không có hợp đồng log “mỗi lần gọi ghi đúng một dòng”.

### 11.3. Tempo và traces cho quan hệ đã quan sát

Trace có span cha–con, resource service name, thời lượng và status. Với **instrumentation đúng**, có thể suy ra quan hệ giữa service tạo span caller và service tạo span callee qua span relationships; hoặc dùng **service graph metrics** được pipeline tracing/metrics generator hỗ trợ. Sau đó mới tổng hợp thành `source`/`target` và stats trên edges.

Các ràng buộc cần ghi:

- **Sampling:** không phải mọi request đều có trace; counts từ sampled traces không tự bằng tổng requests.
- **Retention:** trace đã hết hạn không còn dùng để xác minh edge lịch sử.
- **Chất lượng instrumentation:** span thiếu `service.name`, sai parent/child hoặc trace context đứt có thể tạo cạnh sai hoặc mất cạnh.
- **Kiểu span:** đừng gán mọi span cùng service thành self-call; cần phân biệt client/server/internal spans và định nghĩa service dependency.
- **Thời gian:** source/target và stats phải được tính từ cùng khoảng điều tra nếu hiển thị cạnh là “observed now”.

Node graph **không phải** công cụ có sẵn để biến một TraceQL search result tùy ý thành topology chính xác. Nếu cần điều tra **một request**, dùng **Tempo trace viewer**; nếu cần sơ đồ dịch vụ tổng hợp, dùng pipeline xây service graph hoặc dữ liệu quan hệ đã chuẩn hóa.

## 12. Kiểm chứng dữ liệu trước khi đưa vào production

Một graph có thể vẽ được nhưng vẫn sai vì ID đổi sau refresh, duplicate edges hoặc metrics bị tính trên những khoảng thời gian khác nhau. Tối thiểu nên có những kiểm tra sau:

| Loại kiểm tra | Điều kiện PASS | Nếu FAIL |
|---|---|---|
| **Schema** | Có frame edges và fields `id, source, target` kiểu string; frame nodes đúng khi cung cấp | Map field/format query, xem Inspect |
| **Node ID** | Không null/không trùng/ổn định | Sửa quy tắc ghép ID |
| **Edge ID** | Không null/không trùng; đa edge có ID riêng | Xác định khóa quan hệ đầy đủ |
| **Tham chiếu** | Source/target trỏ đúng nodes trong phạm vi | Xác minh namespace/env và tên |
| **Hướng quan hệ** | Caller → callee theo định nghĩa đã nêu | Sửa pipeline quan hệ |
| **Stat type** | Numeric thực cho chỉ số số học | Cast number đúng, không truyền chuỗi đơn vị |
| **Stat semantics** | RPS, p95, ratio, count có ngữ nghĩa đúng | Sửa query và chọn unit |
| **Arc total** | Các `arc__*` hữu hạn, không âm, tổng xấp xỉ 1 | Chuẩn hóa, xử lý mẫu số 0 |
| **Data completeness** | Có source/timestamp, kiểm tra missing/stale | Không tự suy no-data = healthy |
| **Performance** | Số node/edge phù hợp khả năng hiển thị | Lọc nhóm, điều hướng chi tiết |
| **Security** | Metadata/links không lộ secrets; quyền nguồn phù hợp | Giảm trường tại backend, sửa quyền/link |

### Một cách kiểm tra ràng buộc bằng SQL

Nếu dữ liệu đã được chuẩn bị thành hai bảng logic `prepared_service_nodes` và `prepared_service_edges`, có thể kiểm tra cạnh tham chiếu tới node không tồn tại bằng phép nối:

~~~sql
-- Ví dụ SQL cho một pipeline có các bảng giả định.
SELECT e.id, e.source, e.target
FROM prepared_service_edges AS e
LEFT JOIN prepared_service_nodes AS src ON src.service_key = e.caller_key
LEFT JOIN prepared_service_nodes AS dst ON dst.service_key = e.callee_key
WHERE src.service_key IS NULL OR dst.service_key IS NULL;
~~~

**Kết quả mong đợi: 0 hàng.** Nếu bảng của tổ chức khác tên/khóa, sửa câu SQL tương ứng. Nếu các bảng đã dùng tên cột chuẩn `id/source/target` thay vì `service_key/caller_key/callee_key`, thay điều kiện join cho đúng.

Kiểm tra ID trùng:

~~~sql
SELECT service_key, COUNT(*) AS duplicate_count
FROM prepared_service_nodes
GROUP BY service_key
HAVING COUNT(*) > 1;

SELECT relation_key, COUNT(*) AS duplicate_count
FROM prepared_service_edges
GROUP BY relation_key
HAVING COUNT(*) > 1;
~~~

Hai query trên cũng phải trả **0 hàng**. Đối với arc và stats, có thể thêm validation trong pipeline: field không âm, finite, vòng cung có tổng `|sum(arc)-1|` dưới một tolerance phù hợp với việc làm tròn; không dùng thành công của lệnh SQL như bằng chứng rằng đơn vị đã đúng.

## 13. Tối ưu sơ đồ lớn và giữ khả năng điều tra

Theo tài liệu Node graph, **mặc định có giới hạn khoảng 200 nodes hiển thị**, phần còn lại có thể được gom dưới các điểm **Hidden nodes** để giữ hiệu năng; không phải mọi node trong dữ liệu đều hiện trên màn hình. Với số lượng rất lớn, thuật toán **Layered** có thể chậm; các layout **Force** và **Grid** là lựa chọn cần cân nhắc theo phiên bản.

### Phân cấp hợp lý

1. **Tổng quan service:** chỉ những node service quan trọng và edges cấp service, ví dụ dưới vài chục node.
2. **Drill-down theo service:** mở một sơ đồ con cho checkout với dependencies, instances hoặc route.
3. **Đi sâu sự cố:** dùng Time series cho biến động, Loki logs và Tempo trace để biết thời điểm/chi tiết.

Không nên đưa mọi pod, container, endpoint, queue và tất cả quan hệ vào một graph duy nhất. Một graph quá dày sẽ thành “búi dây”, làm che các nút có ý nghĩa. Hãy giới hạn theo `env`, `cluster`, `namespace`, `team` hoặc service, nhưng luôn cho người xem biết **đang lọc những gì**.

### Quy tắc khi dùng color/layout

- **Layered:** có thể hợp với luồng request từ gateway qua các service; không coi khoảng cách hình vẽ là độ trễ.
- **Force:** thường có ích cho topology có nhiều vòng/quan hệ, nhưng vị trí tương đối có thể thay đổi khi thêm node.
- **Grid:** tiện để rà soát node theo stat; không thể hiện đường cạnh giống graph đầy đủ.
- **Màu node:** dùng theo loại service hoặc trạng thái được giải thích rõ, tránh nhầm màu service với ngưỡng lỗi.
- **Độ dày cạnh:** có thể phản ánh lưu lượng sau phép scale đã kiểm chứng, không đại diện băng thông hay latency nếu không được định nghĩa.

**Một đường trên graph không chứng minh lưu lượng hiện tại bằng 0 hay >0** nếu đó là quan hệ inventory thay vì observed calls. Mô tả panel nên ghi rõ dữ liệu nào là topology tĩnh, dữ liệu nào là metrics tổng hợp theo time range.

## 14. Khắc phục lỗi hay gặp

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Node graph báo không có dữ liệu | Chưa có edges frame hợp lệ hoặc query rỗng | Kiểm tra `id/source/target`, frame recognition và time range |
| Có edges nhưng không thấy tên nodes mong muốn | Không cung cấp nodes frame hoặc title bị map sai | Thêm nodes frame; kiểm tra `id` và `title` |
| Cạnh không nối đúng node | `source`/`target` khác `nodes.id` do case/env/prefix | Chuẩn hóa string ID và validate join |
| Hai nút cùng tên bị nhập làm một | Dùng title thay ID, thiếu namespace | Tạo `id` riêng theo môi trường/cluster |
| Một cặp service xuất hiện nhiều cạnh giống nhau | Edge ID trùng hoặc chưa aggregate theo quan hệ | Chuẩn hóa khóa, grouping và scope |
| Thấy chiều checkout → payment ngược | Đã đảo caller/callee trong pipeline | Kiểm tra trace span semantics và tên field |
| `mainstat` hiện chữ nhưng không format unit | Plugin đọc numeric thành string | Ép field type number và đặt stat unit |
| p95 ở edge vô lý | Trộn milliseconds/seconds hoặc cộng percentiles | Kiểm tra đơn vị và phương pháp tính histogram/quantile |
| Node arc đỏ hoàn toàn dù không có request | Tỷ lệ chia 0 hoặc fallback nhầm No data | Xử lý `null/unknown` và kiểm tra mẫu số |
| Arc không hiển thị | Field không có `arc__` prefix, tổng sai, hoặc arc sections cấu hình khác | Kiểm tra tên field, number, tổng=1, Nodes options |
| Node có icon nhưng không thấy stat như trước | `icon` có thể thay phần title/subtitle hoặc nội dung mặc định | Bỏ icon hoặc điều chỉnh kỳ vọng hiển thị |
| Graph không hiện đủ nodes | Giới hạn hiển thị hoặc dữ liệu bị filter | Kiểm tra Hidden nodes, layout, query limits |
| Cạnh quá dày che hết graph | Gán trực tiếp raw request count vào thickness | Scale/cap về số pixel hợp lý |
| Click node không thấy metadata | Chưa trả `detail__*` hoặc frame không được nhận | Đọc dữ liệu thật, sửa field names |
| Link tới logs/traces không mở đúng | Thiếu time range, service, trace ID hoặc permission | Kiểm tra data links, nguồn, TTL và quyền |
| Dữ liệu từ Prometheus không tạo được edges | Metric chỉ có node label `service` mà không có caller/callee | Bổ sung dependency inventory, client metrics hoặc trace service graph |
| Hai môi trường bị ghép nhầm | ID chưa chứa environment | Dùng scoped IDs và filter nhất quán |

**Trình tự gỡ lỗi:** query nguồn → Inspect/Data → frame names/types → IDs → source/target → stats/units/arcs → màu/layout → links/quyền. Đừng cố đổi thuật toán layout để sửa một graph có khóa tham chiếu sai.

## 15. Bài thực hành: dựng topology dịch vụ checkout

**Bối cảnh:** Lab cần hiển thị quan hệ gateway → checkout → payment/inventory trong Node graph, với lưu lượng và p95 latency trên nodes/edges. Dữ liệu số minh họa đến từ bảng CSV phần 9; phần nâng cao dùng telemetry thật nếu môi trường đã có nguồn phù hợp.

### Phần A — Hiểu dữ liệu trước khi vẽ

1. Viết định nghĩa của node: **một service trong staging**. Viết định nghĩa của edge: **lời gọi một chiều từ caller tới callee**.
2. Liệt kê 4 node IDs từ CSV và giải thích vì sao không dùng mỗi `title` làm khóa.
3. Kiểm tra 3 edge IDs, 6 tham chiếu `source/target`, tìm edge checkout → payment và nêu chiều.
4. Kiểm tra `mainstat`/`secondarystat` là các trường numeric và tính tổng arc của từng node.
5. Dùng một công cụ bảng/Inspect để thử một dòng `source="svc:staging:unknown"` và dự đoán tác động; sửa lại trước khi bàn giao.

### Phần B — Dựng Node graph

6. Trong Grafana lab có data source hỗ trợ Node graph (ví dụ plugin Infinity đã được tổ chức cài), nhập/hướng dữ liệu nodes và edges vào đúng **format `Nodes - Node Graph` / `Edges - Node Graph`**; hoặc dùng pipeline hiện có trả hai frames.
7. Tạo panel **Node graph**, kiểm tra Inspect → Data có các field bắt buộc và đúng kiểu.
8. Cấu hình **Main stat unit = requests/second** và **Secondary stat unit = seconds** cho nodes; cấu hình tương ứng cho edges.
9. Đặt `arc__success`/`arc__error` làm Arc sections nếu được hỗ trợ, dùng hai màu có ý nghĩa rõ trong legend/description.
10. Hover/click node checkout và edge checkout → payment; xác nhận title, stat, owner/protocol đúng.
11. Chọn layout phù hợp, thử zoom/pan và quan sát hành vi khi có thêm node không kết nối.
12. Lưu dashboard và kiểm tra khi refresh/time range thay đổi; các IDs phải còn ổn định.

### Phần C — Đi từ topology tới sự cố

13. Nếu Prometheus có metrics theo service, thay số liệu minh họa bằng requests/s, 5xx ratio và p95 đã được tính đúng theo time range.
14. Nếu Tempo có traces/service graph, kiểm tra một quan hệ checkout → payment thực sự có span hoặc metrics chứng minh.
15. Thêm data link từ checkout tới dashboard chi tiết hoặc Explore, truyền ngữ cảnh phù hợp. Thử mở một link, xác nhận đúng môi trường và thời gian.
16. Với edge có độ trễ bất thường, mở Loki logs/Tempo trace có liên quan; chỉ ghi kết luận khi có bằng chứng.
17. Nếu hệ thống thiếu dữ liệu caller/callee, ghi rõ **không thể suy ra topology đáng tin** từ một metric `service` đơn lẻ, đề xuất instrumentation hoặc dữ liệu inventory cần bổ sung.

### Rubric nộp bài

| Bằng chứng | Tiêu chí đạt |
|---|---|
| Sơ đồ schema | Phân biệt `nodes` và `edges`, biết field bắt buộc |
| Quy tắc ID | Node/edge IDs duy nhất, có scope staging |
| Kiểm tra liên kết | Mọi source/target hợp lệ; chiều gọi đúng |
| Chỉ số | main/secondary stats đúng kiểu và đơn vị |
| Vòng cung | Hai tỷ lệ cộng thành 1; không ngụy tạo healthy khi thiếu dữ liệu |
| Grafana Node graph | 4 nodes, 3 edges, title và stats đọc được |
| Metadata và link | detail fields/links hoạt động khi có nguồn và quyền |
| Kiểm tra dữ liệu thật | Nêu nguồn, thời gian, nhãn, sampling/retention nếu có |
| Bảo trì/hiệu năng | Có cách xử lý graph lớn, đổi version/env và cập nhật provisioning |

### Câu hỏi tự đánh giá

1. Nếu chỉ có bảng `service, rps`, vì sao chưa đủ tạo graph phụ thuộc?
2. Edge bắt buộc có những field nào? Node frame có phải lúc nào cũng bắt buộc không?
3. Vì sao `source/target` phải tham chiếu `id`, không chỉ dùng tên hiển thị?
4. Có hai service `checkout` ở staging và prod. Cần thiết kế khóa thế nào?
5. Nếu một edge có `mainstat=120`, làm thế nào biết đó là calls/s hay 120 ms?
6. Có thể đưa CPU 80% và Memory 70% vào hai `arc__*` của cùng vòng không? Vì sao?
7. Hai edge cùng source/target nhưng là HTTP và gRPC nên dùng chung hay khác `id` trong những tình huống nào?
8. Query Prometheus chỉ trả `sum by (service)(rate(...))`. Vì sao chưa đủ tạo các cặp caller/callee?
9. Vì sao một trace bị sampling không chứng minh tổng số lời gọi trong toàn hệ thống?
10. Một node bị thiếu trên màn hình có luôn nghĩa là nó không tồn tại trong dữ liệu không?
11. Khi nào nên dùng Time series hoặc trace waterfall thay vì Node graph?
12. Một data link mở dashboard khác có tự cấp quyền truy vấn Prometheus/Tempo không?

## 16. Checklist trước khi triển khai sơ đồ nút

1. **Định nghĩa thực thể/quan hệ:** một node và một edge đại diện cho đối tượng nào?
2. **Xác minh nguồn quan hệ:** inventory, caller/callee metrics, traces hoặc pipeline service graph có căn cứ.
3. **Đặt ID ổn định:** scoped theo environment/cluster khi cần; không gắn với vị trí hàng hoặc một lần refresh.
4. **Bảo đảm referential integrity:** `edges.source/target` khớp node IDs, không có duplicates và chiều đúng.
5. **Chuẩn hóa stats:** number/string có chủ đích; requests/s, seconds, percent có định nghĩa rõ.
6. **Kiểm tra arcs:** tỷ lệ không âm/hữu hạn, tổng bằng 1, xử lý no-data có chủ ý.
7. **Định dạng frames đúng plugin:** edges frame tối thiểu, nodes frame khi cần; đúng names/refIds/metadata.
8. **Đọc Inspect:** xem field names, types, số node/edge và dữ liệu trước khi chỉnh bố cục.
9. **Thiết lập tương tác:** color, thickness, details và data links giúp điều tra nhưng không lộ dữ liệu nhạy cảm.
10. **Giữ đồ thị đủ nhỏ:** lọc scope, cho phép drill-down, nhận biết Hidden nodes và giới hạn layout.
11. **Kiểm chứng nhiều tín hiệu:** từ graph mở Time series, logs, traces để điều tra một bất thường thực tế.
12. **Đưa vào quy trình bảo trì:** nếu dashboard dùng JSON/provisioning/Git, lưu cấu hình về nguồn quản lý và kiểm tra sau nâng cấp.

**Ghi nhớ:** Chất lượng Node graph phụ thuộc trước hết vào **dữ liệu quan hệ có định danh đúng**. Khi nodes và edges được chuẩn hóa, các chỉ số có đơn vị/ngữ nghĩa rõ, và các field bổ sung được cấu hình hợp lý, Grafana mới có thể biến sơ đồ nút thành điểm khởi đầu đáng tin cậy để đi từ topology sang metrics, logs và traces trong quá trình phân tích sự cố.

### Tài liệu tham khảo chính thức

- [Grafana documentation — Node graph visualization và Data API](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/node-graph/).
- [Grafana documentation — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana documentation — Field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana Infinity plugin — Node graph, định dạng Nodes/Edges](https://grafana.com/docs/plugins/yesoreyeram-infinity-datasource/latest/advanced-features/node-graph/).
- [Grafana documentation — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana documentation — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).
