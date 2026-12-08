# Chọn nguồn mặc định và quản lý UID ổn định

## 1. Mục tiêu bài học

Trong chương **Nguồn dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard để truy vấn metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Một cấu hình Grafana có thể chứa nhiều data source; nếu chọn sai nguồn mặc định hoặc để UID thay đổi mỗi lần triển khai, dashboard và các liên kết phục vụ phân tích sự cố có thể trỏ nhầm môi trường hoặc báo không tìm thấy nguồn.

Sau bài này, người học có thể:

1. Phân biệt **name**, **ID số**, **UID**, **type** và cờ **default** của một data source.
2. Chọn nguồn mặc định có chủ đích; hiểu ảnh hưởng của nó tới panel mới, Explore và panel đã lưu.
3. Quy ước UID ổn định cho Prometheus, Loki và Tempo, kể cả khi triển khai lại hoặc chuyển giữa dev/staging/prod.
4. Quản lý default và UID bằng giao diện, provisioning YAML và kiểm tra bằng API/dashboard JSON.
5. Di chuyển backend, đổi tên data source và xử lý lỗi tham chiếu mà không làm đứt dashboard, alert rules hoặc liên kết logs → traces.

**Ví dụ xuyên suốt:** Grafana có ba nguồn chính: `Prometheus Main` (metrics), `Loki Main` (logs), `Tempo Main` (traces). Sau đó đội vận hành thêm `Prometheus Canary` để thử backend mới. Bài học sẽ giải thích lý do nên giữ **một default hợp lý** và cấp cho **mỗi nguồn một UID cố định, duy nhất**.

## 2. Phân biệt các trường định danh và cấu hình

**Data source** là cấu hình để Grafana gửi truy vấn đến hệ thống lưu dữ liệu. Trong kiến trúc này, Grafana chủ yếu kết nối, truy vấn và trực quan hóa; chính Prometheus, Loki, Tempo hoặc backend tương thích nhận và lưu telemetry.

| Trường | Ví dụ | Ý nghĩa | Có nên xem là định danh ổn định? |
|---|---|---|---|
| `name` | `Prometheus Main` | Tên hiển thị trên Grafana | Không tuyệt đối: có thể đổi hoặc có quy ước tên khác giữa môi trường |
| `type` | `prometheus` | Loại plugin và cách soạn truy vấn | Quan trọng để query đúng nhưng không định danh một instance nguồn cụ thể |
| `url` | `http://prometheus:9090` | Endpoint backend từ vị trí chạy Grafana | Có thể đổi khi nâng cấp, chuyển mạng hoặc cutover |
| `id` | `7` | ID số nội bộ trong cơ sở dữ liệu một Grafana instance | **Không**: thường khác nhau sau khi tạo lại hoặc import |
| `uid` | `metrics-main` | Định danh do Grafana dùng để tham chiếu data source | **Có**: nên cố định và quản lý có chủ đích |
| `isDefault` | `true` | Nguồn được gợi ý mặc định trong organization | Là trạng thái lựa chọn, không phải định danh |

### 2.1. ID số và UID khác nhau thế nào?

Ví dụ một nguồn đã lưu trong Grafana:

~~~json
{
  "id": 7,
  "uid": "metrics-main",
  "name": "Prometheus Main",
  "type": "prometheus",
  "isDefault": true
}
~~~

Đây là **JSON minh họa**, không phải phản hồi lấy từ môi trường của người học. Nếu khởi tạo một Grafana mới, ID số có thể thành `12` dù dữ liệu của data source vẫn là Prometheus production. Khi provisioning cấp lại đúng `uid: metrics-main`, dashboard tham chiếu UID ấy vẫn tìm được nguồn phù hợp.

UID phải **duy nhất trong phạm vi organization Grafana tương ứng**. Nó không phải mật khẩu hay khóa truy cập và không tự cấp quyền query. Nếu người dùng không có quyền Grafana hoặc backend, biết UID đúng cũng không giúp họ đọc dữ liệu.

### 2.2. UID xuất hiện ở đâu?

UID là điểm nối của nhiều chức năng:

- **Dashboard panel:** tham chiếu data source qua cấu trúc chứa `type` và `uid`.
- **Explore:** chọn nguồn cụ thể để chạy PromQL, LogQL hoặc TraceQL tương ứng.
- **Grafana Alerting:** các bước data query có thể gắn UID của nguồn, vì vậy xóa nguồn sẽ ảnh hưởng đánh giá rule.
- **Data links và correlations:** cấu hình các bước chuyển từ metrics tới traces, hoặc từ Loki tới Tempo, có thể lưu UID của nguồn đích.
- **Provisioning, API và Terraform:** tạo lại hoặc đồng bộ đúng nguồn giữa các môi trường.

Đoạn trích trong JSON của một panel hiện đại thường có dạng:

~~~json
{
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-main"
  }
}
~~~

Đây chỉ là phần **thuộc tính của panel**, không phải toàn bộ dashboard. Khi đổi tên `Prometheus Main` thành `Prometheus Production` mà vẫn giữ `metrics-main`, panel tham chiếu UID vẫn có thể tìm đúng nguồn.

> Một số dashboard cũ, plugin hoặc luồng import có thể dùng **tên data source**, một **biến data source** hoặc cơ chế chọn mặc định. Vì vậy khi đổi tên hay di chuyển môi trường, luôn kiểm tra tham chiếu thực tế trong JSON và alert rules đang sử dụng.

## 3. Default data source dùng để làm gì?

**Default data source** là nguồn được Grafana ưu tiên đề xuất ở những nơi cần một lựa chọn ban đầu, chẳng hạn khi tạo panel hoặc mở trình soạn query mới. Trong một organization thông thường chỉ có **một data source được đánh dấu default**, không phải ba default độc lập cho metrics, logs và traces.

| Nguồn | UID | Loại | Mặc định? |
|---|---|---|---|
| Prometheus Main | `metrics-main` | Prometheus | **Có** |
| Loki Main | `logs-main` | Loki | Không |
| Tempo Main | `traces-main` | Tempo | Không |
| Prometheus Canary | `metrics-canary` | Prometheus | Không |

Chọn **Prometheus Main** làm mặc định là hợp lý nếu đa số panel mới dùng metrics production. Tuy nhiên khi phân tích logs, người học **vẫn cần chọn Loki** trên Explore; khi tìm trace, phải chọn **Tempo**. Default **không biến** truy vấn PromQL thành LogQL hoặc TraceQL.

### 3.1. Đổi default có làm panel cũ đổi backend?

Không thể giả định như vậy. Hãy phân biệt:

1. **Panel mới**: Grafana có thể gợi ý nguồn đang là default; hãy xác nhận trước khi lưu.
2. **Explore mới mở**: có thể gợi ý default, nhưng UI cũng có thể nhớ lựa chọn gần nhất. Luôn nhìn tên data source đã chọn.
3. **Panel đã lưu UID tường minh**: tiếp tục truy vấn UID đó, không tự chuyển sang backend vừa được đặt mặc định.
4. **Panel dùng nguồn mặc định, tham chiếu theo tên, biến data source hoặc định dạng cũ**: hành vi có thể khác theo cách cấu hình và phiên bản; cần thử thực tế.
5. **Alert rules/correlations gắn UID rõ ràng**: không tự chuyển chỉ vì default thay đổi.

**Điều cần nhớ:** default ảnh hưởng **lựa chọn ban đầu**, UID ảnh hưởng **đích truy vấn của đối tượng đã lưu**. Đổi default không phải cách sửa lỗi `Data source not found` do UID cũ đã biến mất.

### 3.2. Tiêu chí chọn default

Nên chọn nguồn:

- Phù hợp nhất với phần lớn công việc trong organization, ổn định và dễ hiểu.
- Thuộc đúng môi trường, nhất là khi có cả production và staging.
- Có endpoint hoạt động và quyền truy vấn hợp lệ với nhóm sử dụng.
- Được quản lý nhất quán qua UI hoặc infrastructure as code.

**Tránh đặt nguồn canary/thử nghiệm làm default của production.** Người học mới có thể vô tình lưu panel với dữ liệu thử mà nghĩ rằng đó là dữ liệu production. Với tổ chức nhiều tenant hoặc yêu cầu quyền chặt chẽ, default **không thay thế** phân quyền ở data source/backend.

## 4. Sơ đồ: default và UID chi phối hai đường khác nhau

~~~mermaid
flowchart LR
    USER[Người dùng tạo panel mới] --> DEFAULT[Default: Prometheus Main]
    DEFAULT --> PM[(Prometheus Main)]
    PANEL[Panel đã lưu: uid = metrics-main] --> PM
    LOG[Panel logs: uid = logs-main] --> LK[(Loki Main)]
    TR[Panel traces: uid = traces-main] --> TP[(Tempo Main)]
~~~

Nếu đổi default sang Prometheus Canary, mũi tên **tạo panel mới** có thể hướng sang canary, nhưng panel đã lưu `uid = metrics-main` vẫn gắn với Prometheus Main. Nhờ vậy việc chọn default không làm thay đổi âm thầm toàn bộ dashboard có tham chiếu tường minh.

## 5. Thiết lập qua giao diện Grafana

Giả sử Grafana và backend đã có kết nối mạng. Với mô hình Docker Compose, Grafana ở một container có thể gọi Prometheus cùng mạng bằng `http://prometheus:9090`; địa chỉ `localhost:9090` bên trong container Grafana thường trỏ về **chính container ấy**, không phải máy host.

### 5.1. Tạo nguồn với UID có chủ đích

1. Đăng nhập bằng tài khoản có quyền tạo/sửa data source.
2. Mở **Connections → Data sources**, chọn **Add new data source** (tên menu có thể thay đổi theo phiên bản).
3. Chọn loại **Prometheus**; đặt **Name** là `Prometheus Main`.
4. Điền **Prometheus server URL** có thể truy cập từ **Grafana server**. Ví dụ `http://prometheus:9090` chỉ đúng khi mạng/DNS có dịch vụ tên `prometheus`.
5. Nếu phiên bản giao diện có trường **UID**, cấp `metrics-main` ngay khi tạo. Nếu UI không cho nhập UID, dùng provisioning hoặc API được hỗ trợ để cố định UID thay vì để mỗi môi trường sinh ID tùy ý.
6. Dùng **Save & test** và kiểm tra trạng thái kết nối.
7. Mở **Explore**, chọn nguồn `Prometheus Main`, chạy:

   ~~~promql
   up
   ~~~

   Kết quả chỉ xuất hiện khi Prometheus có target được scrape. `up = 1` nghĩa lần scrape target gần nhất thành công; `up = 0` nghĩa lần scrape không thành công. `No data` có thể do chưa có target, lọc sai hoặc khoảng thời gian không chứa mẫu.

**Phân biệt hai phép kiểm tra:** Save & test cho biết Grafana truy cập được API phù hợp; Explore mới cho thấy truy vấn thực trả dữ liệu bạn cần.

### 5.2. Đặt nguồn mặc định

Trong trang cấu hình `Prometheus Main`, bật **Default** hoặc chọn thao tác tương đương rồi lưu. Sau đó quay lại danh sách data sources để kiểm tra nguồn nào có dấu mặc định. Vì đây là cấu hình chung trong organization, nên chọn thời điểm thay đổi phù hợp với nhóm sử dụng.

Nếu mục tiêu là có dashboard metrics production ổn định, hãy lưu panel bằng **UID `metrics-main` tường minh**, kể cả khi Prometheus Main đã là default.

### 5.3. Xác minh UID bằng API

Grafana cung cấp Data Source API để truy vấn cấu hình theo UID, chẳng hạn:

~~~http
GET /api/datasources/uid/metrics-main
~~~

Ví dụ shell Bash, với biến môi trường đã được cấp trước và token có quyền phù hợp:

~~~bash
curl --fail-with-body --silent --show-error \
  --header "Authorization: Bearer $GRAFANA_TOKEN" \
  "$GRAFANA_URL/api/datasources/uid/metrics-main"
~~~

Không ghi token thật trong bài, repository hoặc ảnh chụp màn hình. `401`/`403` thường chỉ ra thiếu thông tin xác thực hoặc quyền; `404` có thể nghĩa UID không tồn tại trong phạm vi mà request truy cập. URL `GRAFANA_URL` phải chứa đúng scheme/host của Grafana instance.

## 6. Provisioning: cố định UID qua lần triển khai

Với **Grafana OSS/Enterprise tự vận hành**, data source có thể được khai báo qua file YAML trong thư mục provisioning, thường là `/etc/grafana/provisioning/datasources/` của Grafana server.

Ví dụ ba data sources cho **cùng organization**, đúng một nguồn có `isDefault: true`:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus Main
    orgId: 1
    uid: metrics-main
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    version: 1

  - name: Loki Main
    orgId: 1
    uid: logs-main
    type: loki
    access: proxy
    url: http://loki:3100
    isDefault: false
    editable: false
    version: 1

  - name: Tempo Main
    orgId: 1
    uid: traces-main
    type: tempo
    access: proxy
    url: http://tempo:3200
    isDefault: false
    editable: false
    version: 1
~~~

**Giải thích từng lựa chọn:**

- `apiVersion: 1` là phiên bản định dạng provisioning, không phải version ứng dụng Grafana.
- `orgId: 1` minh họa organization trong một Grafana tự vận hành; phải kiểm tra ID organization của hệ thống thực tế.
- `uid` đặt rõ định danh để dashboard và automation không phụ thuộc mã tự sinh.
- `isDefault: true` chỉ xuất hiện ở **một** nguồn trong organization này. Đặt hai nguồn cùng default trong cấu hình là xung đột cần sửa trước triển khai.
- `editable: false` giúp giảm sửa tay gây sai lệch so với Git; muốn thay đổi cấu hình, sửa nguồn YAML được quản lý.
- `version` có thể dùng để tránh file cấu hình cũ trên một Grafana instance ghi đè cấu hình mới trong những hệ thống nhiều instance dùng chung cơ sở dữ liệu; cần tăng có kiểm soát khi cập nhật.
- `access: proxy` nghĩa Grafana server gửi truy vấn tới backend; URL phải truy cập được từ server.

**Đây là cấu hình lab.** Nó giả định ba hostname nội bộ phân giải được và chưa khai báo TLS/credentials. Trong production, hãy dùng endpoint đúng môi trường, chính sách TLS, mạng riêng và secrets phù hợp. Không đưa token/mật khẩu vào YAML đã commit lên Git; sử dụng secret manager hoặc cơ chế biến môi trường bảo mật.

### 6.1. Quy ước UID ngắn và có nghĩa

| Data source | UID đề xuất | Giải thích |
|---|---|---|
| Prometheus phục vụ metrics chính | `metrics-main` | Nhất quán cho panel metrics mặc định |
| Loki logs chính | `logs-main` | Dễ nhận diện trong log panel và correlation |
| Tempo traces chính | `traces-main` | Phù hợp với liên kết logs → traces |
| Prometheus canary | `metrics-canary` | Cùng tồn tại song song nhưng khác UID |

Chọn chuỗi ngắn, thống nhất, dùng chữ ASCII/số/dấu nối trong giới hạn UID của phiên bản Grafana đang chạy. **Không đặt UID theo IP động, hostname pod, timestamp triển khai hay ID số tự sinh**. Đồng thời **không dùng cùng UID cho hai data sources trong một organization**, dù chúng có cùng loại.

### 6.2. Giữ UID giống nhau qua các môi trường: khi nào đúng?

Nếu dev, staging và production dùng **các instance hoặc organization độc lập**, cùng dashboard JSON có thể dùng UID `metrics-main` ở cả ba:

~~~text
Grafana DEV:   metrics-main -> prometheus.dev.internal
Grafana STG:   metrics-main -> prometheus.stg.internal
Grafana PROD:  metrics-main -> prometheus.prod.internal

Dashboard JSON: datasource.uid = metrics-main
~~~

Thay đổi endpoint bằng cấu hình theo môi trường, đồng thời **xác nhận từng endpoint đúng tenant và đúng quyền**. Cùng UID ở ba organization **không** nghĩa ba nguồn lưu chung dữ liệu.

Nếu cùng **một organization** cần xem cả dev lẫn production, hãy cấp **UID khác nhau**, ví dụ `metrics-dev` và `metrics-prod`. Không được tạo hai nguồn có UID `metrics-main` rồi hy vọng Grafana chọn đúng bằng cách so tên hoặc URL.

### 6.3. Dashboard JSON cần tham chiếu đúng UID

Đoạn trích sau minh họa các trường cốt lõi của một panel:

~~~json
{
  "title": "Checkout - Overview",
  "panels": [
    {
      "id": 1,
      "title": "Scrape health",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "metrics-main"
      },
      "targets": [
        { "refId": "A", "expr": "up" }
      ]
    }
  ]
}
~~~

Đây chỉ là **trích đoạn minh họa**, thiếu một số metadata/thuộc tính mà một dashboard hoàn chỉnh có thể cần theo phiên bản. Khi import thật, kiểm tra Grafana có ánh xạ lại data source hay không. **Tên giống nhau** không bảo đảm **UID giống nhau**.

Trong **Grafana Cloud**, bạn không tự mount YAML vào filesystem server của nhà cung cấp. Để cố định UID, dùng giao diện, Data Source API, Terraform hoặc công cụ provisioning được môi trường Cloud hỗ trợ; phân quyền và khả năng chỉnh sửa phụ thuộc stack/gói.

## 7. Thực hành: đổi tên, đổi default và quan sát UID

### Điều kiện chuẩn bị

Cần một Grafana lab có `Prometheus Main` với UID `metrics-main` và endpoint có dữ liệu; một dashboard đã lưu panel dùng Prometheus. Có thể thêm `Prometheus Canary` với UID `metrics-canary` khi có backend thử thứ hai hoạt động. Không cần truy vấn dữ liệu production hoặc làm thay đổi cấu hình production để học bài này.

### Bài thực hành A — Đổi tên, giữ UID

1. Ghi nhận tên, UID, type và URL của `Prometheus Main`.
2. Tạo một panel Time series chạy `up` từ nguồn `metrics-main`, lưu dashboard `Observability - Data Source Lab`.
3. Nếu nguồn do UI quản lý, đổi **Name** thành `Prometheus Production` và **giữ UID `metrics-main`**. Nếu provisioning quản lý, sửa tên trong YAML và triển khai qua quy trình cấu hình.
4. Mở lại panel, xác nhận trường `datasource.uid` vẫn là `metrics-main` và truy vấn trả kết quả đúng.

**Mong đợi:** panel đã tham chiếu UID vẫn trỏ đúng nguồn dù tên mới. Nếu dashboard cũ lưu data source bằng **tên**, phải cập nhật hoặc migrate tham chiếu đó.

### Bài thực hành B — Đổi default có kiểm soát

1. Trên **lab**, nếu đã có `Prometheus Canary` hoạt động, đặt Canary làm default.
2. Tạo **panel mới**, xem Grafana gợi ý data source nào.
3. Mở **panel cũ** lưu UID `metrics-main`; kiểm tra nó vẫn dùng `Prometheus Production`.
4. Đặt lại `Prometheus Production` làm default và lưu.

**Mong đợi:** nguồn mặc định ảnh hưởng lựa chọn ban đầu, còn panel đã có UID tường minh không tự chuyển backend. Nếu panel mới không chọn nguồn mong đợi, kiểm tra phiên bản UI, tùy chọn đã ghi nhớ và chế độ dùng biến data source.

### Bài thực hành C — Tạo lại instance bằng provisioning

Trong một **lab độc lập** đã có provisioning YAML, tạo lại container Grafana với cùng file cấu hình. Nếu giữ database/volume, dữ liệu cấu hình của instance còn đó. Nếu dựng **instance mới** với database trống nhưng giữ YAML, các data source vẫn được tạo đúng UID đã khai báo.

Trước khi thử, sao lưu dữ liệu lab cần giữ; không xóa database/volume production để chứng minh UID ổn định. Nếu panel và data source cùng được provision từ Git, chúng sẽ nhất quán hơn giữa các lần triển khai.

## 8. Di chuyển endpoint mà không làm mất liên kết

Giả sử Prometheus cũ cần thay thế. Có hai tình huống khác nhau:

1. **Thay backend nhưng giữ đúng ý nghĩa dữ liệu** (cùng metrics/nhãn/tenant theo cam kết): có thể cập nhật **URL của data source với UID `metrics-main` không đổi** sau khi kiểm thử.
2. **Thay sang tập dữ liệu khác** (từ dev sang production, tenant khác, hoặc schema không tương thích): nên dùng **UID khác** hoặc một cấu trúc organization riêng để tránh các panel cũ lặng lẽ hiển thị dữ liệu sai.

Quy trình cutover an toàn:

~~~mermaid
flowchart TD
    A[Kiểm kê dashboard và alert rule<br/>có UID metrics-main] --> B[Kiểm tra backend mới<br/>metrics, labels, auth, retention]
    B --> C[Thử backend bằng UID canary riêng]
    C --> D{Query và quyền đạt?}
    D -->|Không| E[Chỉnh backend rồi thử lại]
    E --> C
    D -->|Có| F[Cập nhật URL của metrics-main<br/>giữ nguyên UID]
    F --> G[Test và Explore<br/>dashboard, alert rule, correlation]
    G --> H{Kết quả đạt?}
    H -->|Không| I[Rollback URL và config]
    H -->|Có| J[Ghi nhận, giám sát tiếp]
~~~

### 8.1. Checklist trước thay đổi

- **Kiểm kê:** dashboard JSON, variables, alert queries, data links, derived fields, correlations, provisioning và Terraform đang tham chiếu UID nào?
- **Dữ liệu:** metric names, labels, kiểu đơn vị, cardinality, khoảng thời gian lưu, tenant và chính sách permission của backend mới có tương đương không?
- **Kết nối:** Grafana server truy cập được endpoint mới qua mạng, TLS và authentication thực tế không?
- **Thử song song:** dùng UID `metrics-canary` riêng để kiểm tra PromQL/biểu đồ cũ và mới mà không làm biến đổi dashboard sản xuất.
- **Cấu hình:** khi thay URL của nguồn `metrics-main` đang provision, giữ UID, cập nhật cấu hình và tăng `version` theo quy ước.
- **Hậu kiểm:** Save & test, Explore, dashboard nghiệp vụ, alert rules, người dùng có quyền tối thiểu và các liên kết Loki/Tempo.
- **Rollback:** lưu cấu hình cũ được kiểm thử và chuẩn bị quy trình hoàn nguyên endpoint/credential, sau đó chạy lại các phép kiểm tra.

Chỉ thử `up` hoặc Save & test **chưa đủ** để kết luận backend mới tương đương. Metrics checkout có thể dùng nhãn `service` hoặc `job` khác, dẫn tới `No data` dù API kết nối tốt.

### 8.2. Nếu xóa rồi tạo lại nguồn với UID mới

Giả sử panel lưu `datasource.uid = metrics-main` nhưng nguồn mới được Grafana sinh UID `temp-1234`. Khi đó:

- Đổi default không sửa tham chiếu `metrics-main` trong panel.
- Kiểm tra cấu hình cũ có thể phục hồi với đúng UID `metrics-main` không; tránh tạo trùng UID trong organization.
- Nếu phải dùng UID mới, cập nhật **toàn bộ** panel, alert rules, links/correlations, biến và mã tự động hóa liên quan.
- Kiểm tra import dashboard có yêu cầu map lại nguồn không; đọc JSON của panel sau khi import.

Không chỉnh UID trực tiếp trong database Grafana để “sửa nhanh”; sử dụng cơ chế được sản phẩm hỗ trợ và có bản sao lưu.

## 9. Ảnh hưởng tới metrics, logs và traces

Một quy trình phân tích sự cố thường mở dashboard latency Prometheus, tìm logs Loki rồi lần theo trace Tempo. UID ổn định giúp các liên kết ấy tìm đúng đích.

| Chức năng | UID cần xác định | Rủi ro khi đổi UID không cập nhật tham chiếu |
|---|---|---|
| Panel latency và error rate | `metrics-main` | Panel không thấy nguồn hoặc truy vấn sai metrics |
| Panel logs | `logs-main` | Không truy vấn được logs đúng môi trường |
| Link log → trace | `traces-main` | Click trace ID không tìm đúng Tempo |
| Alert query metrics | `metrics-main` | Rule đánh giá lỗi hoặc không truy vấn được |
| Trace-to-metrics / service graph | `metrics-main` | Liên kết sang metrics hỏng hoặc sai dịch vụ |

Ví dụ truy vấn trong Explore:

~~~promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
~~~

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

PromQL chỉ có kết quả khi Prometheus đã scrape metric và label tương ứng; LogQL chỉ có kết quả khi Loki đã ingest log có label phù hợp. Với Tempo, cần trace ID có thật hoặc điều kiện TraceQL hỗ trợ. **Có ba UID đúng không tự tạo ra dữ liệu hay liên kết**: cần instrumentation, trace context, cấu hình correlation/derived fields và quyền đọc backend.

Biến data source trong dashboard cho phép chuyển nguồn bằng UI, nhưng cần giới hạn đúng nguồn và kiểm tra cặp dữ liệu có cùng ý nghĩa. **Variable không phải cơ chế phân quyền**; không được dựa vào việc ẩn lựa chọn trên dashboard để bảo vệ dữ liệu nhạy cảm.

## 10. Phân quyền và bảo mật liên quan đến default/UID

**UID không phải credential** và default không tự mở rộng quyền. Quyền trên **folder/dashboard**, khả năng query **data source** và cơ chế authorization tại **backend** là các lớp cần xét riêng.

- Với OSS, cần hiểu phạm vi quyền của organization, dashboard/folder và bảo vệ dữ liệu tại backend.
- Với Enterprise hoặc các gói Cloud có tính năng tương ứng, RBAC/data source permissions có thể giới hạn người dùng được query hoặc sửa nguồn nào, tùy giấy phép/gói và phiên bản.
- Với backend nhiều tenant, quyền đối với data source chưa chắc cô lập các tenant **bên trong** cùng backend; cần cấu hình kiểm soát tenant tại nguồn.
- Không ghi token/secret vào dashboard JSON, ghi chú hoặc file provisioning đưa lên Git. Dùng secret manager/secure settings và nguyên tắc cấp quyền tối thiểu.

Khi thử bằng tài khoản Admin thành công nhưng Viewer lỗi quyền, không nên đổi default hoặc UID như cách khắc phục. Hãy kiểm tra RBAC, quyền query, tenant và token bằng tài khoản có phạm vi phù hợp.

## 11. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `Data source not found` ở panel | UID ghi trong dashboard không còn tồn tại | Đọc `datasource.uid`, đối chiếu data source thực tế; khôi phục đúng UID hoặc cập nhật tham chiếu |
| Panel mới tự chọn Prometheus Canary | Canary vô tình được đặt default | Kiểm tra default của organization, đặt lại nguồn chính |
| Đổi default không làm panel cũ đổi nguồn | Panel đã lưu UID tường minh | Đây thường là hành vi đúng; xem JSON và biến data source nếu có |
| Đổi tên nguồn làm dashboard cũ lỗi | Tham chiếu legacy theo tên | Kiểm tra dữ liệu đã lưu; đổi sang UID hoặc cập nhật đúng tên |
| Save & test thành công, Explore báo `No data` | Chưa scrape/ingest, query filter sai hoặc time range sai | Chạy query đơn giản, kiểm tra targets, nhãn và khoảng thời gian |
| Grafana báo lỗi DNS/connection | URL chỉ đúng trên host hoặc mạng khác | Kiểm tra DNS container/cluster, endpoint, cổng, TLS |
| Grafana báo `401`/`403` | Token hoặc quyền query không hợp lệ | Kiểm tra credentials, role và quyền backend |
| Link từ Loki sang Tempo hỏng | UID đích sai, thiếu trace context hoặc thiếu quyền | Xem cấu hình derived fields/correlations, trace ID và quyền Tempo |
| Provisioning lỗi hoặc trạng thái không ổn định | Trùng UID/default, xung đột UI/API, file/version khác giữa các instance | Soát mỗi organization một default, duy nhất UID; đồng bộ YAML và version |
| Đã thêm đúng UID nhưng dashboard staging hiện production | Endpoint/tenant ánh xạ sai môi trường | Soát URL, cấu hình theo môi trường, tokens và dữ liệu thật |

### 11.1. Chuỗi kiểm tra có thứ tự

~~~text
Panel báo lỗi?
  -> Đọc datasource.uid trong panel JSON
  -> UID tồn tại trong đúng organization/stack?
      Không -> Phục hồi UID hoặc map lại tất cả tham chiếu
      Có   -> Kiểm tra type, URL, TLS, auth và quyền
          Sai -> Sửa nguồn, Save & test
          Đúng -> Chạy query bằng Explore
              Có lỗi/No data -> Kiểm tra cú pháp, nhãn, time range, ingest
              Có dữ liệu    -> Kiểm tra variable, transformation, panel
~~~

Đây là cách phân biệt lỗi **tham chiếu UID**, lỗi **kết nối**, lỗi **quyền**, lỗi **không có dữ liệu** và lỗi **trực quan hóa**. Đổi default chỉ hữu ích khi nguồn được gợi ý ban đầu sai; nó không xử lý các lỗi khác.

## 12. Bài tập và tiêu chí hoàn thành

### Bài tập A — Chọn default

Organization gồm `metrics-main` (Prometheus production), `metrics-canary` (Prometheus thử nghiệm), `logs-main` và `traces-main`. Phần lớn panel mới phục vụ metrics production. Chọn default nào? Vì sao khi tìm logs/traces vẫn phải chọn nguồn riêng trong Explore?

**Gợi ý:** `metrics-main` là lựa chọn hợp lý nếu người dùng được phép dùng nguồn đó. Default không thay thế việc chỉ định Loki/Tempo.

### Bài tập B — Đổi tên và kiểm tra dashboard

Panel lưu `datasource.uid = "metrics-main"`. Đổi tên nguồn từ `Prometheus Main` sang `Prometheus Production` nhưng giữ UID. Mở JSON và chạy lại query.

**Gợi ý:** panel hiện đại dùng UID tiếp tục tham chiếu `metrics-main`; rà lại dashboard legacy có thể dùng tên.

### Bài tập C — Import dashboard sang production

DEV có nguồn `metrics-main`; PROD chỉ có data source tên `Prometheus Main` nhưng UID `prome-prod-2026`. Sau khi import dashboard, panel báo thiếu nguồn. Nêu hai cách xử lý.

**Gợi ý:** (1) provision nguồn PROD có UID `metrics-main`, nếu không xung đột và ý nghĩa dữ liệu tương đương; hoặc (2) map các tham chiếu dashboard/alert tới UID PROD phù hợp. Với cả hai, kiểm tra URL, tenant và dữ liệu thực.

### Bài tập D — Phát hiện YAML sai

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus Main
    orgId: 1
    uid: metrics-main
    type: prometheus
    url: http://prometheus:9090
    isDefault: true
  - name: Loki Main
    orgId: 1
    uid: logs-main
    type: loki
    url: http://loki:3100
    isDefault: true
~~~

**Gợi ý:** cùng một organization có hai nguồn `isDefault: true`. Chọn **một** default, đặt nguồn còn lại `false`. Trong ví dụ này UID không trùng nhau.

### Checklist kết quả

- [ ] Phân biệt được `name`, `id`, `uid`, `isDefault`.
- [ ] Có đúng một nguồn mặc định cho organization và biết kiểm tra trạng thái.
- [ ] Xem được UID của data source và đối chiếu với UID trong panel JSON.
- [ ] Biết giữ UID khi đổi tên hoặc thay endpoint có cùng ý nghĩa dữ liệu.
- [ ] Biết cách provision UID cố định và phân biệt triển khai tự vận hành với Cloud.
- [ ] Xác minh được các liên kết đến Loki/Tempo và alert rules sau thay đổi.
- [ ] Nhận biết được khi nào lỗi do tham chiếu UID, do kết nối, do quyền hoặc do thiếu dữ liệu.

## 13. Tài liệu tham khảo chính thức

- [Grafana — Manage data sources](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana — Data source provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana HTTP API — Data source API](https://grafana.com/docs/grafana/latest/developers/http_api/data_source/).
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/).
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/).
- [Grafana — Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/).
- [Grafana — Data source permissions](https://grafana.com/docs/grafana/latest/administration/data-source-management/).

**Ghi nhớ:** **Default** trả lời “Grafana nên gợi ý nguồn nào khi bắt đầu?”, còn **UID ổn định** trả lời “panel, alert và liên kết đã lưu phải tìm đúng nguồn nào?”. Dùng đúng cả hai cơ chế giúp dashboard và luồng phân tích sự cố nhất quán khi đổi tên, nâng cấp hoặc chuyển môi trường.
