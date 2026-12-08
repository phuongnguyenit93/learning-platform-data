# Phân biệt sao chép dashboard với dùng chung thành phần

Khi đội vận hành tạo dashboard mới cho một service, cách nhanh nhất thường là mở dashboard có sẵn rồi chọn **Save as**, hoặc nhân bản một panel và thay query. Cách này phù hợp khi cần biến thể riêng nhưng kéo theo chi phí bảo trì: nếu nhiều bản sao cùng dùng công thức tỷ lệ lỗi sai, người quản trị phải sửa từng bản. Grafana còn hỗ trợ cách tái sử dụng khác: **Library panels** — một panel được tham chiếu từ nhiều dashboard, cho phép duy trì cùng định nghĩa ở nhiều nơi. Hai cách nhìn có vẻ tương tự khi mới tạo, nhưng khác rất lớn về **quyền sở hữu, lan truyền thay đổi, tính độc lập, kiểm thử và vòng đời**.

Bài học thuộc chương **Tái sử dụng dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm của bài là **phân biệt sao chép dashboard với dùng chung thành phần**: khi nào tạo bản độc lập, khi nào chia sẻ Library panel, những thứ không được chia sẻ ngầm, cách tránh sai lệch khi dashboard dùng chung variables và cách quản lý thay đổi an toàn.

> **Nguyên tắc:** **Bản sao** là một cấu hình riêng mà các chỉnh sửa thông thường ở nguồn **không tự lan sang**. **Thành phần dùng chung** là một đối tượng được tham chiếu; chỉnh sửa và lưu nó có thể ảnh hưởng đồng thời tới các dashboard sử dụng. Tuy nhiên, một dashboard được sao chép **có thể vẫn tham chiếu Library panels cũ**. Vì vậy hãy kiểm tra **liên kết thực tế**, không kết luận chỉ từ tên thao tác “Duplicate”, “Save as” hay “Import”.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **copy/duplicate/Save as/import** và **reuse by reference**.
2. Mô tả dashboard, regular panel, Library panel, datasource, variable, transformation và link theo đúng phạm vi sở hữu.
3. Dự đoán thay đổi nào lan sang nhiều dashboard và thay đổi nào chỉ tác động bản sao.
4. Dùng Grafana để sao chép dashboard khi cần tùy biến độc lập, đồng thời kiểm tra UID, title, folder và permissions.
5. Tạo hoặc sử dụng **Library panel** để chia sẻ định nghĩa panel có chủ đích.
6. Nêu được các điều kiện để một Library panel hoạt động trong dashboard đích: datasource, variables, labels, time range và quyền truy cập.
7. Phân biệt **dùng chung Library panel trong Grafana** với **dùng chung file JSON/template trong Git hoặc provisioning**.
8. Thiết kế quy trình thay đổi và kiểm thử trước khi sửa một thành phần đang được nhiều dashboard dùng.
9. Nhận biết rủi ro khi copy dashboard chứa Library panels, links hoặc datasource UIDs.
10. Kiểm tra lỗi No data, thiếu biến, trùng panel ID, mất datasource, quyền hạn và liên kết sau khi import.
11. Áp dụng cả hai chiến lược cho dashboard Prometheus metrics, Loki logs và Tempo traces.
12. Chọn chiến lược tái sử dụng dựa trên yêu cầu chuẩn hóa, mức tự chủ của đội và phạm vi ảnh hưởng.

## 2. Hai mô hình: bản sao và tham chiếu

### 2.1. Sao chép — copy by value

Tạo dashboard B từ dashboard A thường dẫn tới **hai dashboard độc lập**. Ví dụ:

~~~text
Dashboard A: API Overview
        |
        | Save as / duplicate
        v
Dashboard B: Checkout Overview

Sau khi tạo:
- Sửa regular panel A1 không tự sửa regular panel B1.
- Sửa query, thresholds, title hoặc layout của B không tự đổi A.
- B cần được bảo trì và review như một dashboard riêng.
~~~

Nếu cả hai có cùng lỗi query, người quản trị phải sửa cả hai, hoặc áp dụng quy trình quản lý tập trung khác.

### 2.2. Dùng chung — reuse by reference

Một **Library panel L** có thể được gắn vào dashboard A và B:

~~~text
               Library panel L
                 /         \
                v           v
        Dashboard A     Dashboard B
~~~

Khi người có quyền sửa và lưu **L**, các nơi đang tham chiếu cùng L nhận định nghĩa panel mới khi tải/refresh theo cơ chế Grafana tương ứng. Không phải hai bản sao độc lập.

### 2.3. Sơ đồ vòng đời

~~~mermaid
flowchart TD
    T["Panel / dashboard mẫu"] --> C{"Cách tái sử dụng?"}
    C -->|Copy / Save as| A["Dashboard hoặc panel mới<br/>bản riêng"]
    C -->|Library panel| L["Library panel có UID<br/>được tham chiếu"]
    A --> A1["Sửa riêng từng bản"]
    L --> B["Dashboard A dùng L"]
    L --> D["Dashboard B dùng L"]
    L --> E["Thay đổi L<br/>đánh giá tác động A + B"]
~~~

### 2.4. Điểm dễ nhầm nhất

**Copy dashboard không đồng nghĩa deep copy mọi thứ bên trong.** Một dashboard có thể chứa regular panels lẫn Library panels. Khi sao chép hoặc import nó, các tham chiếu tới Library panels **có thể được giữ, cần remap, hoặc không hoạt động** tùy thao tác và môi trường. Phải kiểm tra biểu tượng/trạng thái Library panel và đối tượng được liên kết trong dashboard đích, thay vì mặc định tất cả panels đã độc lập.

## 3. Dashboard gồm những thành phần nào?

Để quyết định có thể chia sẻ gì, cần phân biệt những cấp cấu hình khác nhau.

| Thành phần | Vai trò | Cần lưu ý khi tái sử dụng |
|---|---|---|
| **Dashboard** | Tập hợp panels, layout, variables, links, time settings | Copy tạo một dashboard riêng; UID/title/folder cần kiểm tra |
| **Regular panel** | Visualization và query trong một dashboard | Copy thông thường tạo cấu hình panel độc lập |
| **Library panel** | Định nghĩa panel được tham chiếu bởi nhiều dashboards | Chỉnh sửa có thể lan tới mọi dashboard đang dùng |
| **Data source** | Kết nối tới Prometheus, Loki, Tempo... | Panel tham chiếu UID/config của nguồn; không có nghĩa được copy theo |
| **Dashboard variable** | Bộ lọc như service, env, region | Thường thuộc dashboard, không tự là một phần của Library panel |
| **Transformation** | Xử lý data frames trong panel | Thường đi cùng định nghĩa panel nếu được lưu trong Library panel |
| **Field options/overrides** | Unit, thresholds, display name, colors | Có thể là cấu hình panel dùng chung hoặc bản riêng |
| **Panel/data links** | Chuyển sang dashboard/Explore/URL | Cần kiểm tra destination UID, variables và permissions |
| **Folder & permissions** | Tổ chức và phân quyền | Không tự cấp quyền cho dashboard/library component khác |
| **Provisioning / API / Git** | Quản lý định nghĩa dưới dạng code | Có thể tạo bản độc lập được cập nhật tập trung qua deployment |

### 3.1. “Dùng cùng một datasource” không phải “dùng chung một panel”

Hai dashboards có thể dùng cùng Prometheus datasource và cùng metric. Nếu mỗi nơi có query và field settings riêng, sửa một panel không tự sửa panel còn lại.

### 3.2. “Cùng variable tên service” cũng không phải chia sẻ toàn bộ dashboard

Dashboard A và B có thể cùng khai báo `$service`, nhưng danh sách giá trị, cách multi-select, default và ý nghĩa có thể khác. Library panel có query tham chiếu `$service` sẽ phụ thuộc vào dashboard chứa nó.

### 3.3. “Cùng JSON mẫu” không phải link runtime

Hai bản dashboard sinh từ một JSON template có thể **cùng nguồn code** nhưng **là hai đối tượng Grafana độc lập** tại runtime. Việc sửa template trong Git chỉ lan đến các bản khi quy trình build/deploy cập nhật chúng.

## 4. Bảng so sánh hai lựa chọn

| Tiêu chí | Sao chép dashboard/panel thường | Dùng chung Library panel |
|---|---|---|
| **Mục đích chính** | Tạo biến thể độc lập | Duy trì một định nghĩa panel chung |
| **Đối tượng sở hữu** | Dashboard/panel mới | Library panel riêng được tham chiếu |
| **Thay đổi lan truyền** | Không tự lan sang bản khác | Có thể lan tới các dashboard liên kết |
| **Tự do tùy biến panel** | Cao | Bị ràng buộc bởi định nghĩa dùng chung |
| **Tự do thay layout dashboard** | Cao | Dashboard vẫn quyết định layout xung quanh panel |
| **Đồng nhất query & formatting** | Cần quy trình đồng bộ riêng | Dễ giữ cùng định nghĩa panel |
| **Rủi ro thay đổi ngoài ý muốn** | Thấp giữa các bản | Cao hơn nếu sửa Library panel không kiểm thử |
| **Chi phí bảo trì khi nhiều bản** | Tăng theo số bản sao | Giảm cho phần cấu hình được chia sẻ |
| **Khả năng điều chỉnh theo service** | Thay query trực tiếp | Nên dùng variable contract và query đủ tổng quát |
| **Phụ thuộc dashboard variables** | Theo từng bản | Phải tương thích ở mọi dashboard sử dụng |
| **Phụ thuộc datasource** | Theo từng panel | Tất cả nơi dùng phải truy cập được nguồn tham chiếu |
| **Quyền chỉnh sửa** | Quyền ở dashboard/panel | Cần quyền phù hợp với Library panel và dashboard |
| **Kiểm soát blast radius** | Chủ yếu trong từng bản | Phải biết các dashboards phụ thuộc |
| **Quản lý phiên bản** | Lịch sử dashboard/JSON riêng | Cần quy trình review/rollback cho thành phần dùng chung |
| **Khả năng di chuyển môi trường** | Import/remap JSON & UIDs | Cần kiểm tra chuyển Library panel và quan hệ tham chiếu |

**Kết luận lựa chọn:** Dùng bản sao khi khác biệt thực sự là yêu cầu lâu dài. Dùng Library panel khi **nhiều dashboard cần duy trì cùng logic và cách hiển thị**. Không chia sẻ chỉ vì hai panels trông giống nhau ở hiện tại.

## 5. Sao chép dashboard: nên hiểu chính xác thao tác

Grafana có các thao tác tạo dashboard mới từ dashboard sẵn có, chẳng hạn **Save as**, duplicate/copy theo UI từng phiên bản, hoặc export/import dashboard JSON. Tên menu và nút có thể khác giữa các phiên bản.

### 5.1. Sao chép tạo bản chỉnh sửa độc lập

Ví dụ dashboard **Web API Overview** có panels:
- Request rate.
- HTTP 5xx ratio.
- p95 latency.
- Top endpoints.
- Logs link.

Đội checkout tạo **Checkout Overview** bằng Save as rồi thay labels, thresholds và links. Dashboard mới là một artifact riêng, phù hợp với SLO và owner của checkout.

### 5.2. Lựa chọn trước khi Save as

Kiểm tra:
1. **Tên** mới đủ phân biệt.
2. **Folder** đúng team và quyền truy cập.
3. **UID** riêng nếu tạo dashboard mới.
4. **Variables** có đúng miền giá trị không.
5. **Datasource UIDs** có trỏ đúng Prometheus/Loki/Tempo không.
6. **Panel links** có còn trỏ về dashboard nguồn không.
7. **Library panel references** có còn chung hay đã trở thành regular panel.
8. **Alerts, annotations và time range** có phù hợp dashboard đích không.

### 5.3. Panel duplicate và dashboard copy không giống nhau

**Duplicate panel** thường tạo một regular panel trong cùng dashboard để bạn đổi query/visualization. **Save as dashboard** tạo dashboard riêng gồm layout và các panels. **Import JSON** có thêm bước ánh xạ datasource, UID và các tham chiếu. Khi duplicate panel vốn là Library panel, cần kiểm tra kết quả cụ thể của thao tác trước khi khẳng định nó đã độc lập.

### 5.4. Tên giống không có nghĩa cùng đối tượng

Hai dashboards đều tên “Overview” có thể mang UID khác nhau và cấu hình khác nhau. Dùng UID/URL, folder và owner để nhận diện; tránh dựa vào title để suy ra chúng là cùng một dashboard.

## 6. Sao chép panel: khi nào hợp lý?

Sao chép một regular panel là lựa chọn tốt khi bạn muốn tái sử dụng **bố cục, unit, color scheme, query skeleton hoặc transformations** mà vẫn được phép thay đổi sau đó.

### 6.1. Ví dụ riêng cho checkout

Panel nguồn:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod", status=~"5.."}[5m])
)
~~~

Bạn sao chép panel, rồi đổi thành:
- Lọc `service="checkout"`.
- Thêm region hoặc route.
- Đổi title thành **Checkout 5xx responses/s**.
- Chỉnh thresholds theo baseline checkout nếu có cơ sở.

Sau khi sửa, panel copy không tự đồng bộ với panel nguồn. Điều này **đúng theo chủ đích** nếu hai nhóm cần độ tự chủ.

### 6.2. Không sao chép một lỗi rồi nhân rộng

Nếu panel gốc có unit sai (fraction 0–1 nhưng format Percent 0–100), mọi bản copy ban đầu đều mang lỗi đó. Có một template chuẩn giúp giảm lỗi ban đầu, nhưng không tự sửa những bản đã sao chép.

### 6.3. Dùng links để chuyển chi tiết thay vì copy cả dashboard

Đôi khi chỉ cần dashboard overview chung và data link tới dashboard chẩn đoán riêng. Tránh tạo 15 bản overview chỉ khác service filter; có thể dùng variables và links nếu người dùng thực sự cần cùng một cấu trúc.

## 7. Library panels: thành phần dùng chung tại runtime

Library panel là cách Grafana cho phép sử dụng cùng một panel ở nhiều dashboards. Panel có một định danh riêng (UID hoặc cơ chế tương đương trong instance), còn các dashboards lưu tham chiếu đến nó.

### 7.1. Thứ thường được chia sẻ

Một Library panel có thể chứa:
- Loại visualization (Time series, Stat, Table...).
- Datasource/query definitions gắn với panel.
- Transformations áp dụng trong panel.
- Standard options, overrides, thresholds, value mappings.
- Panel title/description và links thuộc panel, tùy tính năng/phiên bản.

Nói cách khác, đây chủ yếu là **tái sử dụng cấu hình panel**, không phải một API cho phép chia sẻ tùy ý mọi thành phần Grafana.

### 7.2. Thứ không nên mặc định được chia sẻ

Không giả định Library panel tự động chia sẻ:
- Dashboard time range và timezone.
- Dashboard variables và giá trị mặc định.
- Folder, dashboard UID, quyền riêng của dashboard.
- Toàn bộ dashboard layout.
- Credential data source của một Grafana organization khác.
- Backend tenant/session authorization.
- Các panels khác, annotations hoặc dashboard-level links.

### 7.3. Thay đổi Library panel

Nếu có ba dashboards đều sử dụng Library panel **HTTP 5xx ratio**, một lần sửa query/threshold và lưu định nghĩa chung có thể tác động cả ba. Điều đó giúp giữ chuẩn, nhưng cũng có thể gây lỗi đồng loạt nếu thay tên variable hoặc datasource thiếu ở một dashboard.

### 7.4. Chỉ nhìn hình ảnh không đủ xác nhận đang dùng chung

Hai panels có cùng title, query, màu và layout vẫn có thể là hai bản copy độc lập. Muốn xác nhận chia sẻ, xem trạng thái/biểu tượng Library panel và danh sách dashboards sử dụng theo giao diện phù hợp với phiên bản.

## 8. Cách tạo và gắn Library panel

Giao diện chính xác phụ thuộc Grafana version, plugin, quyền Editor và cấu hình tổ chức. Quy trình chung:

1. Mở dashboard chứa một regular panel đã được kiểm chứng.
2. Vào menu panel hoặc chế độ chỉnh sửa panel.
3. Chọn chức năng tạo/lưu như **Create library panel** nếu được cung cấp.
4. Đặt tên đủ nghĩa, ví dụ **HTTP 5xx ratio — service**.
5. Chọn vị trí/thư mục của thành phần theo giao diện và quyền triển khai.
6. Lưu Library panel.
7. Mở dashboard đích.
8. Chọn **Add visualization / Library panels** hoặc thao tác thêm Library panel tương ứng.
9. Tìm Library panel đã tạo và thêm vào dashboard.
10. Kiểm tra datasource, variables, query result, unit, title và time range.
11. Lưu dashboard đích.
12. Mở lại cả hai dashboards để xác nhận vẫn tham chiếu cùng thành phần.

### 8.1. Đặt tên Library panel như một hợp đồng

Tên “Error” hoặc “Graph 1” không nói được:
- Đại lượng gì?
- Scope nào?
- Phạm vi tính toán?
- Có yêu cầu variable không?

Tên tốt hơn: **HTTP 5xx request ratio — by service — rolling 5m**.

### 8.2. Ghi mô tả phụ thuộc

Description hoặc tài liệu của Library panel nên ghi:
- Data source loại gì và UID nào.
- Variables bắt buộc và kiểu value.
- Metric contract.
- Unit, threshold, aggregation window.
- Team owner.
- Dashboards hoặc nhóm sử dụng.

### 8.3. Thay đổi từ dashboard chứa Library panel

Khi người dùng chọn **Edit** trên Library panel đang được gắn, Grafana có thể chuyển sang chỉnh sửa thành phần dùng chung. Trước khi lưu, xác định rõ đang sửa **Library panel gốc** hay đang thao tác **Unlink/Detach** để chuyển thành bản riêng.

## 9. Thay đổi lan truyền: hiểu blast radius

Ví dụ có một Library panel tên **Service p95 latency** được dùng bởi:
- API Overview.
- Checkout Investigation.
- Payment Operations.
- Release Dashboard.

Owner sửa query để đổi histogram metric từ schema cũ sang schema mới. Nếu chỉ checkout đã chuyển metric schema còn payment chưa chuyển, Library panel sẽ mất dữ liệu ở dashboard payment.

### 9.1. Blast radius gồm nhiều lớp

Một thay đổi có thể ảnh hưởng:
- **Query:** metric name, label filters, rate window.
- **Datasource:** UID, source/plugin, permissions.
- **Variables:** tên, type, multi-value behavior.
- **Transformations:** field names, join keys, sorting.
- **Presentation:** unit, legend, thresholds và colors.
- **Data links:** URL đích, dashboard UID, variable transfer.
- **Performance:** query load lên backend.
- **Security:** ai có thể truy cập kết quả.

### 9.2. Checklist trước khi lưu thay đổi chung

1. Xác định library panel UID và owner.
2. Tìm các dashboards hiện đang tham chiếu.
3. Nêu mục tiêu và phần cấu hình thay đổi.
4. Kiểm tra variable contract ở từng dashboard tiêu biểu.
5. So sánh dữ liệu trước/sau trên khoảng thời gian có traffic.
6. Kiểm tra No data, alert thresholds và datasource permissions.
7. Thống nhất thời điểm cập nhật/rollback.
8. Sau khi lưu, mở lại các dashboards phụ thuộc để xác minh.

### 9.3. Không đổi logic dùng chung chỉ để giải quyết một ngoại lệ

Nếu một team cần query, threshold hoặc unit khác hoàn toàn, cân nhắc **Unlink/Detach thành regular panel** hoặc tạo Library panel mới. Không phá hợp đồng của các dashboard khác chỉ để phục vụ một trường hợp riêng.

## 10. Dashboard variables là ranh giới quan trọng

Một Library panel có thể chứa query tham chiếu biến trong dashboard mà nó được gắn vào. **Biến đó phải tồn tại và có cùng ý nghĩa tại các dashboard đích**.

### 10.1. Ví dụ query dùng variable

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}",
    status=~"5.."
  }[5m])
)
~~~

Ở dashboard A:
- `$env` = prod.
- `$service` = checkout.

Ở dashboard B:
- `$env` = staging.
- `$service` = payment.

Nếu tên biến, cách regex interpolation và nhãn metrics tương thích, một Library panel có thể hiển thị các đối tượng khác nhau **theo context của dashboard**, dù định nghĩa query là chung.

### 10.2. Hợp đồng variables cần ghi rõ

| Yếu tố | Quy định minh họa |
|---|---|
| `env` | Single-value string: prod/staging |
| `service` | Multi-value query variable |
| `region` | Optional nếu mọi dashboard có cùng label |
| Multi-select | Dùng regex matcher và interpolation đúng |
| All | Quy ước là match tất cả trong phạm vi được cấp |
| Default | Mỗi dashboard có thể chọn riêng |
| Missing variable | Không được âm thầm coi là “all services” |

### 10.3. Variable không tự đi theo Library panel

Nếu dashboard B không khai báo `$service`, query có thể lỗi, literal variable có thể bị truyền xuống backend hoặc trả kết quả không mong đợi. Việc panel cùng dùng Library panel **không tạo biến dashboard B thay bạn**.

### 10.4. Trùng tên nhưng khác ý nghĩa

Một dashboard dùng `service` để chỉ caller service, dashboard khác dùng tên đó cho dependency target. Dù tên biến giống nhau, query Library panel có thể tạo kết quả sai. Cần chuẩn hóa semantics hoặc chọn thành phần riêng.

### 10.5. Kiểm tra query đã nội suy

Trong Grafana Query inspector hoặc công cụ inspect tương ứng, xem query thực sự gửi tới Prometheus/Loki/Tempo. Đừng chỉ nhìn dropdown và cho rằng biến đã được truyền đúng.

## 11. Datasource contract: cùng query chưa chắc dùng được mọi nơi

Một Library panel có thể tham chiếu datasource Prometheus qua một UID. Nếu dashboard khác nằm trong organization khác, môi trường khác hoặc dùng datasource UID khác, tham chiếu đó có thể không tồn tại hoặc không có quyền truy vấn.

### 11.1. Data source không được “copy kèm” theo panel

Dashboard JSON chứa tham chiếu datasource nhưng không tự tạo kết nối, credential hoặc server. Trước khi tái sử dụng cần xác định:
- Datasource UID/loại tồn tại.
- Endpoint và tenant phù hợp.
- Metric/log/trace schema có sẵn.
- Quyền của người xem/biên tập.
- Cấu hình backend có đủ retention/time range.

### 11.2. Dùng datasource variable có phải giải pháp?

Trong một số thiết kế, query có thể sử dụng datasource variable theo cấu hình dashboard và khả năng plugin. Cách này hữu ích khi các môi trường dùng nhiều datasource cùng loại, nhưng **không** thay thế kiểm tra schema, quyền và mappings. Không giả định mọi panel/plugin hỗ trợ mọi cách nội suy datasource giống nhau.

### 11.3. Không dùng Library panel để vượt qua ranh giới quyền

Nếu panel dùng chung query Loki production, người dùng dashboard staging không tự được cấp quyền đọc production. Library panel chỉ tái sử dụng cấu hình. Phân quyền ở Grafana và backend vẫn phải được thực thi.

### 11.4. Cross-organization và cross-instance

Library panels thường thuộc phạm vi một Grafana instance/organization theo khả năng triển khai. Sao chép JSON hoặc URL sang instance khác **không tạo một shared object xuyên mọi instance**. Muốn duy trì nhất quán ở nhiều instance, cân nhắc dashboard-as-code và deployment pipeline với mapping datasource/library dependencies.

## 12. Ví dụ 1 — Chia sẻ panel tỷ lệ lỗi HTTP

Đội platform có ba dashboard:
- Checkout.
- Payment.
- Inventory.

Cả ba dùng cùng định nghĩa HTTP 5xx ratio trong Prometheus.

### 12.1. Query ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

**Contract:**
- Raw result là **fraction** 0–1.
- Grafana Unit = **Percent (0.0–1.0)**.
- Legend là service.
- Thresholds minh họa tương ứng raw fraction, chẳng hạn warning 0.01, critical 0.05 (nếu SLO thực sự quy định).
- Không có traffic cần xử lý riêng, không ép denominator 0 thành healthy.

### 12.2. Vì sao chọn Library panel?

Các nhóm muốn dùng **cùng công thức, unit, thresholds, tên và ý nghĩa**. Nếu platform cập nhật công thức chuẩn, họ muốn các dashboards nhận thay đổi đã được review.

### 12.3. Khi nào chọn bản sao?

Nếu payment có error semantics khác, chẳng hạn không coi một loại 4xx nghiệp vụ là lỗi, nên dùng query và panel riêng hoặc Library panel riêng để tránh sửa ảnh hưởng checkout/inventory. Chỉ dùng chung khi metric contract thật sự thống nhất.

### 12.4. Một panel chung không phải SLO chung

Dùng cùng cách tính và format không đồng nghĩa thresholds/SLO của mọi service giống nhau. Nếu objectives khác nhau, cần quyết định rõ:
- Giữ Library panel chỉ cho query cơ bản, không mã hóa threshold chung thiếu cơ sở.
- Hay tách các Library panels theo SLO class.
- Hoặc tạo regular panels để mỗi đội sở hữu thresholds riêng.

## 13. Ví dụ 2 — Tái sử dụng log panel Loki

Một panel Loki hiển thị tốc độ log ERROR theo service:

~~~logql
sum by (service) (
  rate({env="$env", service=~"${service:regex}"} |= "ERROR" [5m])
)
~~~

### 13.1. Hợp đồng dữ liệu

- Kết quả là **log entries/second**, không phải request failure ratio.
- Cần Loki labels `env` và `service`.
- Query tìm chuỗi ERROR trong log line; có thể không đồng nhất với structured level.
- Nếu log schema khác giữa services, dùng parser/label filters đúng thay vì copy một query có giả định sai.

### 13.2. Library panel cho log rate chung

Có thể dùng Library panel nếu mọi service tuân thủ cùng log schema và label contract. Nếu dashboard khác dùng Loki datasource UID khác, cần bảo đảm backend reference đã được ánh xạ hoặc cân nhắc cấu hình riêng.

### 13.3. Không dùng Library panel chỉ vì màu và title giống nhau

Nếu một team muốn hiển thị **ERROR events/s** còn team khác muốn **số lỗi duy nhất theo request ID**, đây là hai đại lượng khác nhau. Dùng component riêng dù cả hai đều liên quan logs.

### 13.4. Log content và quyền

Không đưa raw PII/log payload vào panel dùng chung rộng rãi chỉ vì tái sử dụng tiện. Khi link sang Explore, người xem vẫn cần quyền truy vấn Loki và đúng tenant.

## 14. Ví dụ 3 — Tempo trace và liên kết điều tra

Một panel hoặc query Tempo có thể dùng TraceQL để tìm spans chậm:

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

### 14.1. Có nên chia sẻ panel này?

Nếu query hardcode service checkout, gắn nó vào dashboard payment sẽ không có ý nghĩa. Cần thiết kế lại phạm vi lọc hoặc tạo panel riêng.

### 14.2. Dùng chung workflow hơn là ép chung query

Nhiều đội cần **cùng trải nghiệm**:
- Từ metrics mở Loki logs.
- Từ log có trace ID mở Tempo trace.
- Từ Tempo quay lại logs.
- Giữ time range và service/environment.

Có thể chuẩn hóa **quy ước variables và links**, rồi áp dụng trong dashboards được quản lý bằng template/provisioning. Không phải mọi hành vi tương quan đều được đóng gói trong một Library panel.

### 14.3. Trace ID và quyền

Một link Tempo có thể được copy và mở ở dashboard khác, nhưng Trace ID không cấp quyền truy cập tenant. Không chia sẻ internal logs/traces qua link như một phương pháp bỏ qua RBAC.

## 15. Những thứ dễ bị nhầm là thành phần dùng chung

### 15.1. Dashboard JSON template

Một file JSON mẫu được dùng để tạo nhiều dashboard là **reuse at authoring/deployment time**. Sau khi tạo, các dashboards thường là đối tượng riêng. Cập nhật file mẫu không khiến bản đã import tự đổi trừ khi pipeline tiếp tục áp dụng bản cập nhật.

### 15.2. Copy/paste panel JSON

Copy/paste định nghĩa panel từ dashboard A sang B là **copy of configuration**. Việc paste không tự thiết lập một Library panel reference trừ khi cơ chế và dữ liệu được paste cụ thể vẫn giữ reference, cần kiểm tra sau thao tác.

### 15.3. Dashboard variables

Variables giúp **một dashboard phục vụ nhiều service/region** nhưng thường không phải một component tham chiếu chung có vòng đời tự động như Library panel.

### 15.4. Common datasource

Cùng trỏ đến một Prometheus không đồng nghĩa query hoặc thresholds được đồng bộ. Datasource chung chỉ là kết nối dữ liệu.

### 15.5. Text/link/navigation

Có thể chuẩn hóa markdown, links, naming trong tài liệu hoặc template. Nhưng không nên khẳng định mọi loại panel, row, variable, annotation hoặc dashboard navigation đều có cơ chế Library panel sharing trong mọi Grafana version.

### 15.6. Query library / saved query

Một số phiên bản hoặc dịch vụ Grafana có tính năng lưu/tái sử dụng truy vấn. Nếu tổ chức sử dụng, cần xác định **định nghĩa truy vấn có liên kết sống không**, ai sở hữu và phạm vi được hỗ trợ. Không nhầm một saved query với một Library panel chia sẻ visualization và field options.

## 16. Khi nào sao chép toàn dashboard tốt hơn?

Chọn copy/Save as khi:

1. Cần dựng dashboard cho đội mới từ một bố cục chuẩn.
2. Team phải chỉnh query, thresholds hoặc layout theo SLO riêng.
3. Dashboard mới dùng datasource khác với schema khác.
4. Yêu cầu bảo mật/phạm vi tenant tách biệt.
5. Thử nghiệm một thiết kế mới mà không muốn ảnh hưởng dashboards đang chạy.
6. Cần snapshot của cấu hình tại thời điểm incident hoặc release.
7. Cần ownership, review và lịch phát hành độc lập.

### 16.1. Ví dụ hai loại vận hành

**Platform overview** cần hiển thị metrics chung của tất cả services. **Checkout detailed investigation** cần thông tin route, inventory và payment. Sao chép một phần bố cục để khởi tạo là hợp lý, sau đó cho phép phát triển độc lập.

### 16.2. Chi phí bảo trì

Nếu 20 dashboards đều copy một panel 5xx ratio, thay đổi metric name có thể phải cập nhật 20 nơi. Giảm chi phí bằng:
- Tạo Library panel cho phần thực sự chung.
- Dùng template dashboard-as-code rồi deploy đồng bộ.
- Dùng quy ước instrumentation/metric schema ổn định.
- Kiểm tra drift định kỳ theo quy trình của tổ chức.

## 17. Khi nào Library panel tốt hơn?

Chọn Library panel khi:

1. Nhiều dashboard phải dùng **cùng một logic query**.
2. Unit, thresholds và legend cần thống nhất.
3. Metrics và datasource đều tương thích.
4. Dashboard variables có hợp đồng rõ.
5. Một owner/team chịu trách nhiệm bảo trì chung.
6. Có khả năng kiểm thử các dashboards phụ thuộc trước khi cập nhật.
7. Những dashboard nằm trong phạm vi tổ chức/instance hỗ trợ tham chiếu.

### 17.1. Chia sẻ có chủ đích

Nên tạo Library panel khi một thay đổi chung mang giá trị thực, ví dụ sửa công thức SLO đã thống nhất. Đừng chuyển mọi panel thành library chỉ vì có từ hai dashboard sử dụng.

### 17.2. Không chia sẻ tùy biến địa phương

Một team có thể cần:
- Threshold khác.
- Field label khác.
- Query riêng.
- Data links riêng.
- Legend theo route thay vì service.

Nếu những khác biệt này là thiết yếu, dùng Library panel khác hoặc regular panel. Cố nhồi quá nhiều điều kiện vào một panel chung làm tăng độ phức tạp và rủi ro.

### 17.3. Shared component cần owner

Một Library panel không có owner rõ ràng dễ bị chỉnh bởi người không biết tác động hoặc không ai dám sửa. Ghi rõ:
- Team owner.
- Người phê duyệt thay đổi.
- Dashboards phụ thuộc.
- Metric/data source contract.
- Quy trình rollback.

## 18. Sao chép dashboard chứa Library panels

Đây là tình huống quan trọng trong thực tế.

### 18.1. Kịch bản

Dashboard A:
- Panel 1: regular panel `Request rate`.
- Panel 2: Library panel `HTTP 5xx ratio`.
- Panel 3: regular panel `Recent logs`.

Bạn tạo dashboard B bằng Save as.

**Không nên suy đoán rằng cả ba panel nay là bản riêng**. Panel 2 có thể vẫn tham chiếu đúng Library panel gốc. Khi platform sửa Library panel 2, dashboard B cũng có thể thay đổi.

### 18.2. Cách kiểm tra

1. Mở dashboard B.
2. Kiểm tra panel 2 có dấu hiệu Library panel hoặc thông tin tham chiếu không.
3. Tìm UID/tên Library panel trong giao diện nếu hỗ trợ.
4. Xem phần settings hoặc phần quản lý Library panels.
5. Nếu có thể, xác nhận dashboard A và B cùng tham chiếu một UID.
6. Không thay đổi Library panel chỉ để thử trên production; dùng panel lab hoặc môi trường thử nghiệm.
7. Ghi rõ quyết định giữ tham chiếu hay tách.

### 18.3. Nếu muốn độc lập hoàn toàn

Nếu Grafana cung cấp thao tác **Unlink/Detach from library**, sử dụng có chủ đích để chuyển panel thành regular panel theo cơ chế phiên bản. Sau đó lưu dashboard B và xác minh chỉnh sửa B không ảnh hưởng A.

### 18.4. Nếu muốn giữ chung

Giữ tham chiếu và đảm bảo dashboard B có đúng datasource, variables và quyền. Cấu hình link sang dashboard B không tự chuyển quyền sửa Library panel cho team B.

## 19. Khi nào nên Unlink hoặc tách Library panel?

Không nên coi việc tách là lỗi; đôi khi đó là một quyết định kiến trúc đúng.

### 19.1. Lý do hợp lệ

- Dashboard cần SLO threshold riêng.
- Đội muốn thử query mới.
- Data source hoặc metric schema khác.
- Không muốn nhận các thay đổi của team khác.
- Dashboard chuyển sang tenant/instance riêng.
- Team cần khóa cấu hình cho một giai đoạn kiểm toán.

### 19.2. Trước khi tách

1. Ghi lại Library panel UID và phiên bản/owner theo khả năng.
2. Xác minh có quyền thay đổi dashboard.
3. Chuyển thành regular panel theo UI hỗ trợ.
4. Đổi title nếu ngữ nghĩa đã thay đổi.
5. Kiểm tra query, field overrides, links và variables.
6. Lưu dashboard và reload.
7. Thông báo team owner rằng dashboard không còn nhận updates.

### 19.3. Đừng xoá Library panel dùng chung khi chỉ muốn tách một nơi

Xóa Library panel gốc có thể ảnh hưởng mọi dashboard phụ thuộc. Hãy **Unlink trong dashboard cụ thể** nếu mục tiêu chỉ là ngừng chia sẻ ở một nơi.

## 20. Dashboard as code và provisioning: một kiểu dùng chung khác

Dashboard-as-code thường lưu định nghĩa JSON, Jsonnet hoặc công cụ sinh dashboard trong source control. Grafana file provisioning, API hoặc CI/CD pipeline có thể triển khai định nghĩa tới một hoặc nhiều môi trường.

### 20.1. Tái sử dụng ở thời điểm build/deploy

Ví dụ một function/template tạo dashboard cho ba service:

~~~text
Source template: service-dashboard
  ├── checkout-dashboard.json
  ├── payment-dashboard.json
  └── inventory-dashboard.json

Pipeline:
  template + config -> JSON -> Grafana provision/import
~~~

Các dashboards trong Grafana có thể là các đối tượng **độc lập** dù được sinh từ cùng template. Chúng nhận thay đổi chung khi pipeline chạy lại với phiên bản template mới.

### 20.2. Khác với Library panel

| Cơ chế | Đồng bộ bằng cách nào? | Có bắt buộc link runtime? |
|---|---|---|
| Library panel | Định nghĩa panel dùng chung trong Grafana | Có, nếu đang thực sự liên kết |
| JSON/template ở Git | Regenerate và triển khai lại | Không nhất thiết |
| Sao chép một lần | Người sửa từng bản sau đó | Không |
| API/CI cập nhật dashboards | Pipeline cập nhật đối tượng theo UID | Không nhất thiết |
| Saved query, nếu có | Tùy loại tính năng & semantics | Không suy đoán |

### 20.3. Ví dụ cấu hình provisioning dạng file

Ví dụ khái niệm về provider dashboard trong Grafana:

~~~yaml
apiVersion: 1
providers:
  - name: service-dashboards
    orgId: 1
    folder: Services
    type: file
    disableDeletion: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/services
~~~

Cấu hình triển khai thực tế cần bảo đảm folder/path tồn tại, quyền đọc đúng và định nghĩa dashboards hợp lệ. Không cần chạy provisioning để học cơ chế. Việc chỉnh dashboard được provisioned trực tiếp trong UI có thể không bền sau lần sync từ file; quy trình vận hành phải quy định **nguồn chân lý** là code hay UI.

### 20.4. Phụ thuộc Library panel khi provisioning

Nếu dashboard JSON tham chiếu Library panel, pipeline phải đảm bảo library component đã tồn tại và UID mapping hợp lệ trong instance đích. Không giả định file provisioning dashboards cũng tạo hoặc cập nhật Library panel theo cùng cơ chế. Kiểm tra API/provisioning khả dụng của phiên bản đang dùng và thứ tự triển khai.

### 20.5. Tính nhất quán liên instance

Nếu ba Grafana instances cần cùng một dashboard, một repository và pipeline thường dễ quản lý hơn việc cố “link” Library panel giữa các instances. Tuy nhiên vẫn phải mapping datasource UIDs, folders, permissions và tenant identities ở từng nơi.

## 21. UID, title, ID và phiên bản

Tái sử dụng bền vững cần biết đối tượng nào đang được tham chiếu.

### 21.1. Dashboard UID

Dashboard URL thường dùng UID. Khi tạo dashboard mới, phải có identity phù hợp; nếu import JSON giữ UID đã tồn tại, Grafana có thể đề xuất overwrite hoặc báo conflict tùy workflow. Không xác nhận overwrite nếu bạn định tạo bản riêng.

### 21.2. Library panel UID

Library panel có identity riêng với dashboard. Hai dashboard tham chiếu cùng library panel UID nghĩa là có phụ thuộc chung; hai panel cùng title nhưng UID khác không nhất thiết được liên kết.

### 21.3. Panel numeric ID

Panel ID là định danh trong phạm vi dashboard hoặc định nghĩa liên quan; nó không thay thế dashboard UID hay Library panel UID. Đừng dùng panel ID đơn lẻ để kết luận hai dashboards dùng cùng Library panel.

### 21.4. Version history và rollback

Grafana có lịch sử phiên bản/dashboard management tùy version/config; việc phục hồi một dashboard không nhất thiết phục hồi nội dung một Library panel đã thay đổi độc lập. Khi rollback sự cố do Library panel, phải xử lý **đúng đối tượng chung** và kiểm thử dashboards phụ thuộc.

### 21.5. Chia sẻ URL không tạo dependency

Một dashboard link tới dashboard khác chỉ giúp điều hướng. Sửa panel đích không làm panel nguồn tự đồng bộ. UID trong link là đích điều hướng, khác UID Library panel tham chiếu cấu hình.

## 22. Quyền truy cập và an toàn khi dùng chung

Một người có quyền xem dashboard không mặc nhiên có quyền chỉnh Library panel. Mức quyền thao tác phụ thuộc Grafana edition/version và cấu hình RBAC/folders.

### 22.1. Hai loại quyền cần kiểm tra

- **View/query:** người xem có quyền mở dashboard và dữ liệu thực.
- **Edit/manage:** người sửa có quyền thay đổi dashboard hoặc Library panel.

Quyền xem một dashboard không tự cấp quyền xem dữ liệu của datasource mà backend/tổ chức đang bảo vệ.

### 22.2. Chia sẻ không làm mất ranh giới tenant

Một Library panel truy vấn `service=~".*"` không thể tự vượt qua tenant boundary đã được thực thi đúng. Tuy nhiên, nếu backend permission quá rộng, việc dùng chung panel có thể mở rộng phạm vi hiển thị ngoài ý định. Thiết kế backend auth và variables theo least privilege.

### 22.3. Không nhúng secrets vào panel

Tránh đưa bearer token, datasource password, API key, PII hoặc thông tin nhạy cảm vào query literal, panel description hoặc data link URL. Library panel dùng ở nhiều dashboards sẽ làm rủi ro lộ dữ liệu nhân rộng.

### 22.4. Kiểm tra quyền trước khi publicize

Trước khi gắn Library panel vào dashboard mới:
1. Test với tài khoản thuộc đội đích.
2. Test quyền query datasource.
3. Test tenant/backend scope.
4. Test links từ panel tới Loki/Tempo/Explore.
5. Xác minh không hiển thị metadata ngoài quyền.
6. Không dùng tài khoản admin làm bằng chứng rằng mọi người đều truy cập được.

## 23. Quản trị thay đổi Library panel

Vì Library panel là shared dependency, nó nên có một quy trình gần với thay đổi thư viện phần mềm.

### 23.1. Đề xuất thay đổi

Ghi:
- Tên/UID Library panel.
- Metric, query, unit hoặc threshold thay đổi.
- Lý do kỹ thuật hoặc SLO.
- Những dashboards được dự kiến bị ảnh hưởng.
- Cách kiểm thử và rollback.

### 23.2. Phân loại thay đổi

| Loại | Ví dụ | Rủi ro |
|---|---|---|
| Cosmetic | Title, legend dễ hiểu hơn | Thường thấp nhưng có thể ảnh hưởng data links |
| Display | Unit, thresholds, value mappings | Có thể gây đọc sai severity |
| Query | Metric name, aggregations, filters | Có thể thay đổi kết quả ở mọi dashboard |
| Contract | Đổi `$service` thành `$workload` | Có thể làm nhiều dashboard No data |
| Datasource | Đổi Prometheus UID | Có thể gây permission/availability issue |
| Navigation | Đổi dashboard UID trong data link | Có thể gây link hỏng hoặc sai ngữ cảnh |

### 23.3. Kiểm thử trước khi rollout

1. Tạo panel thử hoặc Library panel phiên bản mới nếu cần cô lập.
2. Test query trong Explore với data source thực.
3. So sánh trước/sau ở nhiều services, env và time ranges.
4. Kiểm tra multi-value variables và No data.
5. Xác minh units, thresholds, legend và transformations.
6. Kiểm tra dashboards phụ thuộc, links và quyền.
7. Thông báo người sử dụng.
8. Lưu thay đổi theo quy trình review.
9. Giám sát lỗi sau rollout.

### 23.4. Rollback

Nếu thay đổi làm hỏng nhiều dashboards, ưu tiên khôi phục định nghĩa Library panel cũ hoặc dùng artifact/backup được quản lý. Tránh chỉnh từng dashboard tiêu thụ trong khi lỗi nằm ở shared component, trừ khi cần biện pháp cô lập khẩn cấp.

## 24. Quan sát và xử lý drift giữa bản sao

Khi chọn copy, không có live linkage là một ưu điểm nhưng cũng sinh **configuration drift**.

### 24.1. Các loại drift

- Query khác công thức.
- Metric rename chỉ cập nhật một bản.
- Units khác nhau.
- Thresholds và value mappings khác.
- Data links hỏng.
- Datasource UID không còn tồn tại.
- Variables thay đổi semantics.
- Panel descriptions và runbook link cũ.

### 24.2. Không phải drift nào cũng xấu

Một bản sao có threshold khác vì SLO của service khác là **intentional divergence**. Phân biệt:
- **Khác biệt có chủ đích** — phải được ghi rõ.
- **Khác biệt vô ý** — cần đồng bộ hoặc loại bỏ.
- **Khác biệt bị bỏ quên** — dashboard có nguy cơ lỗi do metric/schema thay đổi.

### 24.3. Kiểm soát drift

Tùy đội:
- Kiểm tra định kỳ các dashboards copy.
- Dùng dashboard JSON trong Git và code review.
- Dùng provisioning pipeline để triển khai sửa lỗi chung.
- Di chuyển phần thật sự đồng nhất sang Library panel.
- Lưu owner, last review và metric contract.

## 25. Ma trận quyết định: copy hay dùng chung?

| Tình huống | Lựa chọn ưu tiên | Lý do |
|---|---|---|
| Service mới cần dashboard giống mẫu nhưng SLO riêng | Copy/template | Cần tùy biến độc lập |
| Nhiều dashboards dùng cùng 5xx ratio, cùng query/schema | Library panel | Một nguồn định nghĩa |
| Demo/thử nghiệm chưa ổn định | Copy regular panel | Tránh làm ảnh hưởng sản phẩm |
| Hai instances Grafana ở hai môi trường | Dashboard-as-code/template | Không có live sharing xuyên instance theo mặc định |
| Cần cùng unit/legend nhưng query khác | Template/style guide hoặc panel riêng | Không đủ điều kiện chung logic |
| Một panel chung đang làm nhiều dashboard No data | Fix library contract hoặc tách | Xử lý đúng dependency |
| Dashboard chứa library panel được Save as để test | Kiểm tra/Unlink theo mục tiêu | Save as không đảm bảo deep copy |
| Mỗi đội dùng datasource khác UID/tenant | Template theo môi trường hoặc panel riêng | Tránh shared reference không hợp lệ |
| Nhiều services cần cùng layout, chỉ khác `$service` | Variables hoặc template | Giảm bản sao không cần thiết |
| Một panel cần sửa cho mọi dashboard | Library panel hoặc code-driven rollout | Có quy trình lan truyền thay đổi |

### 25.1. Câu hỏi ra quyết định

Trước khi tạo:
1. Logic truy vấn có phải **giống nhau về ý nghĩa** không?
2. Thresholds và units có cần khác không?
3. Datasource và quyền có tương thích không?
4. Các dashboard có cùng variable contract không?
5. Ai là owner của shared component?
6. Nếu sửa hôm nay, có muốn **mọi nơi** nhận thay đổi không?
7. Có cách kiểm thử và rollback không?

Nếu câu 6 là **không**, thường không nên liên kết sống cùng Library panel.

## 26. Thực hành A — Sao chép dashboard và chứng minh tính độc lập

**Mục tiêu:** Tạo bản sao để sửa regular panels mà không ảnh hưởng dashboard gốc.

### 26.1. Chuẩn bị

Cần một dashboard lab đã có ít nhất hai regular panels, chẳng hạn:
- HTTP request rate.
- HTTP 5xx ratio.

Tài khoản lab có quyền chỉnh sửa dashboard của mình. Không dùng dashboard production để thử tác động.

### 26.2. Các bước

1. Mở dashboard lab **Service Overview**.
2. Dùng **Save as** hoặc thao tác copy tương ứng.
3. Đặt tên **Checkout Overview — Lab Copy**, chọn folder lab.
4. Xác minh UID/URL dashboard mới khác nguồn.
5. Mở một regular panel trong dashboard mới.
6. Sửa title và một ngưỡng hiển thị.
7. Lưu dashboard mới.
8. Mở lại dashboard gốc.
9. Xác nhận regular panel gốc **không thay đổi**.
10. Mở lại dashboard copy và xác nhận chỉnh sửa vẫn tồn tại.

**Tiêu chí đạt:** Học viên giải thích vì sao chỉnh sửa bản copy không làm bản nguồn đổi và nêu được rủi ro drift sau này.

### 26.3. Kiểm tra ngoại lệ

Nếu panel lab là Library panel, không làm phép thử trên cùng panel vì có nguy cơ thay đổi nhiều dashboard. Chọn một regular panel độc lập.

## 27. Thực hành B — Tạo Library panel và xác minh thay đổi lan truyền

**Mục tiêu:** Dùng một panel chung trong hai dashboards lab.

### 27.1. Tạo panel chuẩn

Tạo panel Time series:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

- Title: **Request rate — by service**.
- Unit: requests/s.
- Legend: service.
- Dashboard có variables `env` và `service`.

### 27.2. Chuyển thành Library panel

1. Lưu panel đã kiểm tra query.
2. Chọn chức năng tạo Library panel từ panel.
3. Đặt tên **Shared Request Rate — Lab**.
4. Ghi UID và owner trong phiếu thực hành.
5. Thêm Library panel đó vào dashboard lab A.
6. Tạo dashboard lab B với cùng variable contract và datasource.
7. Thêm cùng Library panel vào dashboard B.
8. Mở lại hai dashboards và xác minh cùng kết quả trong cùng scope.

### 27.3. Thử lan truyền an toàn

1. Chỉ trong **môi trường lab**, sửa Library panel title/legend không làm thay đổi semantics.
2. Lưu thay đổi Library panel.
3. Reload dashboard A và B.
4. Xác nhận định nghĩa đã đổi ở cả hai.
5. Ghi nhận rằng đây là thay đổi chung, không phải hai bản copy độc lập.
6. Phục hồi tên ban đầu nếu bài lab yêu cầu.

**Tiêu chí đạt:** Học viên phân biệt được một Library panel shared với hai regular panels giống nhau và xác định blast radius của một lần save.

## 28. Thực hành C — Kiểm tra variable contract và datasource

**Mục tiêu:** Phát hiện nguyên nhân một Library panel chạy được ở dashboard A nhưng No data ở dashboard B.

### 28.1. Kịch bản

Dashboard A:
- `$service` có các giá trị checkout/payment.
- `$env` có giá trị prod.
- Prometheus datasource UID là nguồn hợp lệ.

Dashboard B:
- Chưa tạo variable `$service`.
- Hoặc variable `$service` chứa namespace khác.
- Hoặc datasource UID không thể truy cập.

### 28.2. Quy trình

1. Mở Library panel ở dashboard A; ghi lại query đã nội suy.
2. Thêm nó vào dashboard B.
3. Quan sát lỗi hoặc No data (nếu có) trong panel B.
4. Kiểm tra phần Dashboard settings → Variables.
5. Kiểm tra datasource UID và quyền truy vấn.
6. Tạo variable tương thích hoặc điều chỉnh môi trường lab theo contract.
7. Dùng Query inspector kiểm tra query được gửi.
8. Reload dashboard B.
9. Ghi lại nguyên nhân được xác minh, không mặc định No data là zero.

**Tiêu chí đạt:** Học viên nêu được shared panel configuration **không đồng nghĩa shared dashboard variables, datasource credential hay tenant authorization**.

## 29. Thực hành D — Sao chép dashboard có Library panel

**Mục tiêu:** Chứng minh phải kiểm tra liên kết sau Save as.

### 29.1. Chuẩn bị

Dashboard A trong lab gồm:
- Regular panel **Request rate**.
- Library panel **Shared Request Rate — Lab**.
- Regular panel **Queue depth**.

### 29.2. Các bước

1. Save as dashboard A thành dashboard B trong folder lab.
2. Mở dashboard B.
3. Xác định từng panel là regular hay Library panel bằng trạng thái/UI.
4. Kiểm tra Library panel UID nếu chức năng hỗ trợ.
5. Ghi lại panel nào vẫn có shared reference.
6. Nếu mục tiêu là bản riêng, dùng Unlink/Detach trên bản B.
7. Sửa title của panel đã detach và lưu B.
8. Mở A và B để xác minh thay đổi không còn lan truyền.
9. Xóa bản lab nếu được phép theo quy trình (không xóa Library panel còn dashboards khác dùng).

**Tiêu chí đạt:** Học viên không khẳng định Save as đã deep copy mọi thành phần khi chưa kiểm tra.

## 30. Quy trình review khi áp dụng dashboard-as-code

**Mục tiêu:** Nhìn thấy sự khác biệt giữa “chung nguồn code” và “chung tham chiếu runtime”.

1. Xác định dashboard template nguồn trong repository giả định của lab.
2. Mô tả ba tham số service: checkout/payment/inventory.
3. Sinh ba định nghĩa dashboard riêng trong ví dụ khái niệm.
4. Ghi lại dashboard UID/datasource UID cần ánh xạ ở mỗi môi trường.
5. Giả định query gốc được sửa từ metric schema cũ sang schema mới.
6. Xác định **khi nào** ba bản nhận thay đổi: chỉ sau bước generate/deploy.
7. So sánh với Library panel: một chỉnh sửa shared component được lưu trong Grafana sẽ có phạm vi khác.
8. Thiết kế review, diff và rollback phù hợp từng mô hình.
9. Không tự chạy pipeline/ghi file production trong bài tập nhận thức này.

**Tiêu chí đạt:** Học viên phân biệt được time-of-authoring reuse, time-of-deployment update và runtime reference.

## 31. Lỗi thường gặp và hướng xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Sửa panel trên dashboard A, dashboard B không đổi | Đó là hai regular panels copy | Chỉnh bản B hoặc dùng Library panel/code rollout |
| Sửa một panel, nhiều dashboard cùng đổi | Cùng tham chiếu Library panel | Kiểm tra UID và blast radius |
| Save as rồi vẫn bị ảnh hưởng bởi sửa panel gốc | Một số panel vẫn là Library panel | Kiểm tra shared reference; Unlink nếu cần |
| Library panel No data ở dashboard đích | Thiếu variable, label hoặc datasource | Kiểm tra query interpolation/UID |
| Query dùng `$service` nhưng dashboard B chỉ có `$app` | Variable contract sai | Chuẩn hóa tên/semantics hoặc tách panel |
| Query match quá rộng sau khi thêm shared panel | Biến All/multi-value khác nhau | Kiểm tra regex interpolation và scopes |
| Import JSON hỏi overwrite | Trùng dashboard UID | Xác minh tạo mới hay cập nhật có chủ đích |
| Import dashboard thiếu panels | Thiếu library dependency/plugin hoặc JSON mapping | Kiểm tra tham chiếu, logs và hỗ trợ phiên bản |
| Dashboard copy link về nguồn | Data link hardcode dashboard UID cũ | Sửa link/UID trong dashboard B |
| Threshold hiện sai ở team B | SLO khác nhau nhưng dùng chung panel | Tách component hoặc sửa contract |
| Nhiều teams cùng sửa library panel | Thiếu owner/change control | Thiết lập quyền và quy trình review |
| Không thể edit shared panel | Quyền/library permission hạn chế | Nhờ owner, không lách quyền |
| Library panel dùng được ở dev nhưng không ở prod | Datasource UID/schema/tenant khác | Triển khai mapping phù hợp |
| Panel sau detach vẫn hiển thị dữ liệu cũ | Dashboard chưa lưu/reload hoặc query cache | Save, reload, Inspect Data |
| Rollback dashboard không sửa shared panel | Rollback nhầm đối tượng | Phục hồi Library panel definition |
| Dashboard copy bị drift | Các sửa đổi độc lập theo thời gian | Review JSON, dùng template/provisioning |
| Provisioned dashboard bị ghi đè thay đổi UI | File/code là nguồn chân lý | Sửa trong repository rồi deploy |
| Library panel bị xóa, dashboards lỗi | Xóa shared object còn phụ thuộc | Kiểm kê references trước khi xóa |
| Panel giống nhưng không phải shared | Hai regular panels trùng cấu hình | Kiểm tra library UID/tham chiếu |
| Shared panel dùng datasource quá rộng | Backend permission không đủ chặt | Tăng cường RBAC/tenant isolation |
| Nhãn metric khác theo service | Không thống nhất instrumentation | Chuẩn hóa schema hoặc dùng panel riêng |
| Link Tempo lỗi dù panel metrics chạy | Tempo datasource/tenant/Trace ID link sai | Kiểm tra riêng đường truy vấn/link |
| Panel chậm sau shared update | Query mới nặng hơn trên nhiều dashboards | Review performance và traffic query |
| Library edit vượt scope của team | Thay đổi chung không có phê duyệt | Cô lập bản mới, review rồi rollout |

## 32. Câu hỏi tự kiểm tra

**Câu 1.** Sao chép regular panel khác dùng Library panel ở điểm nào?

**Câu 2.** Vì sao Save as dashboard không bảo đảm mọi panel đều độc lập?

**Câu 3.** Hai dashboards cùng dùng Prometheus datasource có mặc định cùng query không?

**Câu 4.** Library panel có tự tạo dashboard variables trên dashboard B không?

**Câu 5.** Một Library panel dùng `$service`. Cần kiểm tra những gì trước khi gắn vào dashboard khác?

**Câu 6.** Vì sao một shared panel không nên hardcode service checkout khi được dùng cho payment?

**Câu 7.** Dashboard JSON template trong Git có tự đồng bộ runtime với mọi dashboard đã import không?

**Câu 8.** Khác biệt giữa runtime library reference và regenerate/deploy từ template là gì?

**Câu 9.** Một team muốn threshold khác nhưng giữ phần lớn layout của panel, nên làm gì?

**Câu 10.** Vì sao Library panel dùng trong nhiều dashboards cần owner và rollback plan?

**Câu 11.** Khi import dashboard JSON, vì sao phải kiểm tra UID?

**Câu 12.** Library panel UID khác dashboard UID thế nào?

**Câu 13.** Nếu Library panel No data chỉ ở dashboard B, lỗi chắc chắn nằm ở query gốc không?

**Câu 14.** Xóa Library panel gốc khi chỉ muốn tách một dashboard có an toàn không?

**Câu 15.** Một user xem được dashboard có tự được cấp quyền truy vấn Loki/Tempo không?

**Câu 16.** Vì sao copy panel chứa metric lỗi có thể làm sự cố bảo trì lan rộng dù không dùng chung?

**Câu 17.** Khi nào dùng dashboard variables tốt hơn việc copy 20 dashboard?

**Câu 18.** Hai panels cùng title, cùng màu, cùng query có chứng minh chúng là cùng Library panel không?

### Gợi ý đáp án

1. Copy tạo cấu hình riêng; Library panel là một shared object được tham chiếu.
2. Vì dashboard được copy có thể giữ tham chiếu tới Library panels hiện có.
3. Không. Dùng chung datasource không đồng nghĩa dùng chung query hoặc presentation.
4. Không nên giả định; variables thuộc dashboard và phải khai báo tương thích.
5. Tên/kiểu variable, multi-select, label semantics, datasource UID, quyền và time range.
6. Vì dashboard payment sẽ truy vấn dữ liệu checkout, dù title/variable trên dashboard có thể là payment.
7. Không. Cần pipeline/regenerate/deploy để cập nhật đối tượng.
8. Runtime reference cập nhật định nghĩa chung; template reuse đồng bộ qua triển khai.
9. Tạo component riêng hoặc detach regular panel nếu khác biệt có chủ đích.
10. Một thay đổi có thể làm nhiều dashboard sai hoặc No data.
11. UID trùng có thể dẫn tới xung đột hoặc overwrite thay vì tạo bản mới.
12. Dashboard UID định danh dashboard; library UID định danh shared component.
13. Không. Có thể do variables, datasources, labels, permissions hoặc tenant khác.
14. Không. Xóa gốc có thể ảnh hưởng mọi dashboards dùng nó; nên Unlink một nơi.
15. Không. Quyền truy vấn/tenant được kiểm tra riêng theo cấu hình.
16. Mỗi bản sao giữ lỗi ban đầu và không nhận sửa tự động; cần fix nhiều nơi.
17. Khi tất cả services cùng schema, bố cục và phép đo, chỉ khác giá trị lọc.
18. Không. Phải xác minh cùng library UID/reference.

## 33. Checklist trước khi chọn chiến lược tái sử dụng

- [ ] Tôi xác định bài toán là **biến thể độc lập** hay **định nghĩa chung**.
- [ ] Tôi hiểu copy và Library panel khác nhau về lan truyền thay đổi.
- [ ] Tôi kiểm tra Library panel references sau Save as/Import.
- [ ] Tôi không suy luận hai panels shared chỉ từ title/visual giống nhau.
- [ ] Dashboard mới có UID, title, folder và owner phù hợp.
- [ ] Dashboard links không vô tình trỏ về dashboard nguồn.
- [ ] Tôi xác nhận các datasources Prometheus/Loki/Tempo tồn tại đúng UID.
- [ ] Tôi kiểm tra quyền query backend, tenant và organization.
- [ ] Tôi có contract rõ cho variables `env`, `service`, `region`.
- [ ] Multi-value/All không vô tình mở rộng scope query.
- [ ] Tôi so sánh raw query, units và thresholds trên dữ liệu thực.
- [ ] Library panel có owner, consumers, change review và rollback plan.
- [ ] Tôi phân biệt threshold chung với SLO riêng của từng service.
- [ ] Tôi không hardcode một service vào panel dự kiến dùng đa service.
- [ ] Tôi không dùng variables như cơ chế bảo mật.
- [ ] Tôi không đưa secrets/PII vào query hoặc data links.
- [ ] Tôi chọn detach khi muốn thay đổi độc lập tại một dashboard.
- [ ] Tôi không xóa shared component còn dashboards phụ thuộc.
- [ ] Nếu dùng provisioning, đã xác định nguồn chân lý là code hay UI.
- [ ] Nếu triển khai nhiều instances, đã xử lý UID/schema mapping.
- [ ] Tôi không giả định dashboard import tự tạo toàn bộ library dependencies.
- [ ] Tôi có cách phân biệt intentional divergence và configuration drift.
- [ ] Tôi thử No data, permissions và dashboard reload sau chỉnh sửa.
- [ ] Tôi đã lưu và mở lại dashboard nguồn/đích để xác minh mối quan hệ.

## 34. Ghi nhớ

**Sao chép dashboard** giúp khởi tạo nhanh một phiên bản riêng có thể chỉnh query, layout, thresholds, datasource và links mà không tự đồng bộ với bản nguồn. Đổi lại, các bản sao dễ bị **drift** và cần được bảo trì riêng. **Dùng chung Library panel** giúp nhiều dashboards sử dụng một định nghĩa panel nhất quán; đổi lại, mỗi lần thay đổi shared component phải xem xét **blast radius, variables, datasource, quyền, performance và rollback**.

Không kết luận từ thao tác Save as rằng mọi panel đã được nhân bản sâu: **dashboard mới có thể vẫn chứa Library panels đang liên kết**. Không kết luận từ title/query giống nhau rằng panels đang chia sẻ: phải kiểm tra UID/reference thực tế. Dashboard variables, datasource credentials và backend tenant không được tự chia sẻ chỉ vì một panel là Library panel.

Với dashboard-as-code/provisioning, tính thống nhất thường đến từ **template và pipeline triển khai**, không phải một tham chiếu sống giữa các dashboards. Chọn cách phù hợp với vòng đời mong muốn: **muốn thay đổi độc lập thì sao chép; muốn một thay đổi được quản lý chung thì dùng Library panel; muốn chuẩn hóa nhiều môi trường thì cân nhắc dashboard-as-code có kiểm thử, mapping và quản trị phiên bản**. Trong cả ba trường hợp, điều quan trọng nhất là người vận hành biết **đang dùng bản riêng hay dùng thành phần chung, ai sở hữu và thay đổi sẽ ảnh hưởng tới những đâu**.
