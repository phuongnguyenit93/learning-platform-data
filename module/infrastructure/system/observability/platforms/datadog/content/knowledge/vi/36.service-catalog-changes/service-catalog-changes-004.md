# Khám phá entity từ telemetry và bổ sung metadata chủ động

Một service xuất hiện trong Catalog với latency và error rate, nhưng không có owner hoặc runbook. Một database được nhìn thấy qua lời gọi từ ứng dụng, nhưng tên chưa dễ hiểu. Một cron job quan trọng lại chưa có traces và chưa xuất hiện ở nơi nhóm vận hành tìm kiếm.

Ba tình huống cần những cách xử lý khác nhau. **Khám phá từ telemetry giúp nhận diện hoạt động đang được quan sát; metadata chủ động giúp giải thích đối tượng, trách nhiệm và cách vận hành.** Catalog có ích khi hai phần được nối với đúng danh tính.

Bài học thuộc nội dung Catalog và thay đổi trong Datadog. Trọng tâm là quy trình đi từ entity được phát hiện đến một mục có owner, tài liệu và liên kết telemetry có thể kiểm tra.

Sau bài học, bạn có thể:

- Phân biệt entity tự phát hiện, dependency suy ra và entity khai báo chủ động.
- Xác định nguồn dữ liệu đang làm xuất hiện một entity.
- Đối chiếu tên service, frontend, datastore và queue trước khi thêm metadata.
- Bổ sung owner, contact, runbook và repository mà không tạo bản sao ngoài ý muốn.
- Chọn nguồn quản lý definition và kiểm tra đồng bộ.
- Điều tra tình huống có entity nhưng thiếu dữ liệu, hoặc có telemetry nhưng thiếu entity mong muốn.

Tên dịch vụ, tags, URL và YAML trong bài là ví dụ tự xây dựng. Các definition minh họa dùng v3; khi thực hành cần dùng schema và tính năng mà Datadog site của tổ chức hỗ trợ.

## 1. Phân biệt phát hiện và làm giàu dữ liệu

### 1.1. Hai câu hỏi nền tảng

```text
Khám phá:
  hệ thống đang quan sát thấy những đối tượng nào?

Làm giàu:
  đối tượng đó làm gì, do ai sở hữu
  và cần xem tài liệu nào khi có vấn đề?
```

Một mục có telemetry nhưng thiếu owner vẫn có thể hỗ trợ phân tích kỹ thuật. Nhưng khi cần phản ứng, người trực khó biết ai chịu trách nhiệm.

Một mục có owner và runbook nhưng chưa có telemetry vẫn hữu ích cho inventory. Tuy nhiên, nó chưa đủ để kết luận chất lượng runtime.

### 1.2. Ba kiểu đầu vào cần nhận biết

| Kiểu đầu vào | Điều đã có | Điều còn cần xác minh |
| --- | --- | --- |
| Entity phát hiện từ service đang được quan sát | Danh tính và một số dữ liệu hoạt động | Metadata, phạm vi, tên có nhất quán không |
| Dependency suy ra | Có bằng chứng từ phía gọi về dependency | Danh tính peer, owner và mức quan sát trực tiếp |
| Entity khai báo chủ động | Định nghĩa thành phần theo inventory | Có nguồn telemetry nào sẽ liên kết, giới hạn hiện tại là gì |

Các kiểu có thể bổ sung nhau. Một datastore suy ra từ APM có thể được bổ sung metadata mà không cần biến nó thành một đối tượng độc lập khác tên.

### 1.3. Luồng xử lý tổng quát

```mermaid
flowchart LR
    A[Telemetry hoặc inventory đã biết] --> B[Tìm entity hiện có]
    B --> C[Đối chiếu kind và danh tính]
    C --> D[Xác định nguồn và phạm vi quan sát]
    D --> E[Bổ sung metadata]
    E --> F[Kiểm tra entity sau đồng bộ]
    F --> G[Ghi owner và nơi quản lý definition]
```

Bước đối chiếu danh tính đứng trước bổ sung metadata. Nếu bỏ qua, bạn có thể tạo một mục có đầy đủ tài liệu nhưng nằm cạnh entity đang chứa dữ liệu thật.

## 2. Những nguồn telemetry nào giúp khám phá entity?

### 2.1. APM, USM và RUM

Catalog tự phát hiện entity từ APM, Universal Service Monitoring và RUM. APM/USM có thể nhận diện service, datastore, queue, inferred dependency và endpoint; RUM cung cấp frontend apps. [Discover Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/discover_entities/).

Ví dụ:

```text
APM:
  checkout-api và những dependency được nhận diện từ traces.

USM:
  dịch vụ và quan hệ quan sát qua mạng ứng dụng.

RUM:
  ứng dụng frontend đang gửi dữ liệu trải nghiệm.
```

Không phải cứ cài Datadog Agent là mọi loại telemetry và mọi thành phần đều tự xuất hiện đầy đủ. Cần kiểm tra nguồn đã được cấu hình thực tế.

### 2.2. Instrumentation ảnh hưởng chất lượng kết quả

APM dùng traces và dữ liệu liên quan để phát hiện entity cùng dependency. USM quan sát golden signals và phụ thuộc dựa trên eBPF mà không yêu cầu instrument code ứng dụng. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

Ví dụ, một span outbound có đủ thuộc tính database giúp nhận diện datastore tốt hơn một span chung không cho biết đích.

Một application service có tên ổn định giúp nhóm tìm dữ liệu và nối metadata. Tên đổi theo pod hoặc phiên bản có thể làm inventory khó đọc nếu không phù hợp mô hình dịch vụ đã chọn.

### 2.3. Dependency suy ra chưa phải dependency đã được instrument trực tiếp

Datadog phân tích outbound requests của service đã instrument để suy ra database, queue hoặc API bên ngoài, kể cả khi dependency chưa được instrument. [Inferred services](https://docs.datadoghq.com/tracing/services/inferred_services/).

Ví dụ:

```text
checkout-api đã instrument.
Nó gọi PostgreSQL.

Có thể quan sát từ phía checkout-api:
  lời gọi, thời lượng và lỗi ở phía client.

Chưa tự chứng minh đã có:
  giám sát mọi truy vấn bên trong database,
  dữ liệu locks hoặc mọi tiến trình của database.
```

Khi thấy datastore trong Catalog, hãy xác định nguồn insight trước khi kỳ vọng có dữ liệu chuyên sâu.

### 2.4. Performance view phụ thuộc nguồn phát hiện

Nếu entity chỉ được phát hiện bằng USM, performance view dùng USM metrics. Nếu có APM, view dùng APM trace metrics theo cơ chế của Catalog. [Discover Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/discover_entities/).

Vì vậy, hai entity trong cùng danh sách có thể không có cùng mức chi tiết điều tra.

Trong hồ sơ thực hành, ghi:

```text
Nguồn entity:
  APM / USM / RUM / import / definition.

Dữ liệu đang có:
  metric, traces, logs hoặc metadata.

Dữ liệu chưa có:
  phần chưa được thu thập hoặc chưa liên kết.
```

### 2.5. Không thấy entity chưa chứng minh thành phần không tồn tại

Những giả thuyết cần kiểm tra:

- Chưa có hoạt động trong khoảng đang xem.
- Dữ liệu đi vào tổ chức hoặc site khác.
- Tên hoặc tag khác với tên nhóm đang tìm.
- Nguồn thu thập chưa được bật.
- Span thiếu thuộc tính cần suy luận dependency.
- Thành phần chỉ có metadata ở inventory khác.
- Entity đã có dưới loại khác hoặc định danh suy ra khác.

Bắt đầu bằng một giả thuyết cụ thể, không tạo thêm một definition mới ngay chỉ vì tìm theo tên mong muốn chưa thấy.

## 3. Đối chiếu danh tính trước khi bổ sung metadata

### 3.1. Tên definition phải khớp nguồn cần liên kết

Để tự tương quan entity với telemetry, tên trong definition phải khớp định danh chính của nguồn. Với phần lớn service, đó là giá trị tag `service`. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

Ví dụ:

```text
Telemetry:
  service:checkout-api

Definition:
  kind: service
  metadata.name: checkout-api
```

Nếu đặt `metadata.name: checkout-backend`, cần có quyết định danh tính hoặc remapping rõ ràng. Chỉ thêm `displayName: Checkout API` không sửa mối liên kết kỹ thuật đó.

### 3.2. Unified Service Tagging giữ ngữ cảnh nhất quán

Unified Service Tagging dùng ba tag `env`, `service`, `version` để nối telemetry và xem dữ liệu theo môi trường hoặc phiên bản. `version` được kỳ vọng thay đổi theo deployment. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Ví dụ giá trị cấu hình cho ứng dụng dùng Datadog SDK:

```text
DD_SERVICE=checkout-api
DD_ENV=prod
DD_VERSION=2027.02.03
```

Đây chỉ là giá trị minh họa. Thiết lập biến không tự cài SDK, bật log collection hoặc cấu hình đầy đủ mọi nguồn.

Nếu logs dùng `checkout` còn traces dùng `checkout-api`, Catalog metadata không tự bảo đảm mọi liên kết đã khớp. Cần xem naming tại nơi thu thập hoặc xử lý dữ liệu.

### 3.3. Tách tên kỹ thuật khỏi tên dễ đọc

Schema metadata có `name`, `displayName`, owner, links và contacts; một số thuộc tính như ID được Datadog quản lý. [Metadata Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json).

```yaml
metadata:
  name: checkout-api
  displayName: Checkout API
```

Tên hiển thị giúp con người đọc. Danh tính kỹ thuật giúp nối đúng đối tượng. Hai vai trò cần được giữ riêng.

### 3.4. Lập bảng đối chiếu nguồn

| Đối tượng dự kiến | Kind | Định danh quan sát | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| Checkout API | service | checkout-api | Tag service và một trace đại diện |
| Worker đặt hàng | service | order-worker | Dữ liệu lần chạy gần nhất |
| Database đơn hàng | datastore | Lấy đúng từ entity suy ra | Peer identity đang được dùng |
| Queue sự kiện | queue | Lấy đúng từ entity suy ra | Peer identity và span liên quan |
| Checkout Web | frontend | Tên hoặc ID RUM app | Ứng dụng trong Manage Applications |

Bảng này không yêu cầu lưu dữ liệu nhạy cảm. Mục tiêu là ghi điểm nối và nơi xác minh, đủ để người khác kiểm tra lại.

## 4. Hiểu tên của datastore và queue suy ra

### 4.1. Span attributes được ánh xạ thành peer tags

Datadog dùng thuộc tính span để tạo `peer.*` tags cho inferred entities. Ví dụ, thuộc tính database góp vào `peer.db.name`, còn thuộc tính messaging góp vào `peer.messaging.destination`. [Inferred services](https://docs.datadoghq.com/tracing/services/inferred_services/).

Một bảng minh họa:

| Ý nghĩa | Peer tag thường gặp |
| --- | --- |
| Tên database | peer.db.name |
| Hệ quản trị database | peer.db.system |
| Đích messaging | peer.messaging.destination |
| Hệ messaging | peer.messaging.system |
| Host đích | peer.hostname |

Các thuộc tính có thật phụ thuộc instrumentation và đường thu thập. Đừng tự thêm một peer tag vào Catalog metadata rồi kỳ vọng nó thay cho dữ liệu span còn thiếu.

### 4.2. Tên entity suy ra có thể là tổ hợp peer tags

Định nghĩa datastore hoặc queue suy ra cần khớp đúng peer identity mà APM đang dùng. Tài liệu native entities minh họa tên dạng tổ hợp peer tags, khác tên của entity khai báo thủ công. [Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/).

Ví dụ giả định đã được đối chiếu trên entity:

```text
Datastore identity:
  peer.db.name:orders,peer.db.system:postgresql

Queue identity:
  peer.messaging.destination:order-events
```

Đây là ví dụ về hình thức định danh, không phải công thức bắt buộc cho mọi PostgreSQL hoặc queue.

Cách an toàn để làm bài thực hành là lấy đúng định danh của entity hiện có, không đoán từ tên dashboard hoặc tên máy chủ.

### 4.3. Ví dụ bổ sung metadata cho datastore đã suy ra

```yaml
apiVersion: v3
kind: datastore
metadata:
  name: "peer.db.name:orders,peer.db.system:postgresql"
  displayName: Orders PostgreSQL
  description: Luu trang thai don hang cua luong Checkout.
  owner: database-platform
  links:
    - name: Orders database runbook
      type: runbook
      url: https://docs.example.com/runbooks/orders-db
spec:
  lifecycle: production
  tier: "1"
```

Giá trị `name` chỉ phù hợp nếu khớp đúng entity suy ra trong môi trường thực hành. URL và owner là placeholder.

Nếu khai báo một datastore thủ công tên `orders-postgres`, bạn đang đặt danh tính khác. Không mặc định hai định danh tự hợp nhất chỉ vì cùng mô tả một database ngoài đời.

### 4.4. Ví dụ cho queue

```yaml
apiVersion: v3
kind: queue
metadata:
  name: "peer.messaging.destination:order-events"
  displayName: Order Events Queue
  description: Truyen su kien don hang cho cac worker xu ly.
  owner: messaging-platform
  links:
    - name: Order event operations
      type: runbook
      url: https://docs.example.com/runbooks/order-events
```

Vẫn cần xác nhận đúng identity. Một tên queue giống nhau ở nhiều hệ thống hoặc môi trường đòi hỏi xem đầy đủ ngữ cảnh trước khi gán owner hay runbook.

### 4.5. Metadata không tự mở thêm sản phẩm quan sát chuyên sâu

Datastore có thể hiển thị thêm dữ liệu Database Monitoring khi nguồn đó được bật; queue có thể có thêm dữ liệu Data Streams Monitoring khi được cấu hình. Nếu chưa có, trang vẫn có thể dựa trên dữ liệu trace suy ra. [Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/).

Một bước bổ sung metadata không tương đương với triển khai DBM hoặc DSM. Ghi rõ hai loại công việc để lập kế hoạch đúng.

## 5. Kiểm tra đường suy luận khi dependency chưa xuất hiện

### 5.1. Bắt đầu từ một lời gọi thật

Ví dụ database không xuất hiện như dự kiến:

```text
1. Tìm một request Checkout có truy cập database.
2. Mở trace và span outbound liên quan.
3. Xem tên service nguồn.
4. Xem thuộc tính database hoặc peer có mặt.
5. Đối chiếu entity đã được tạo từ nguồn đó.
```

Nếu trace chỉ có span cấp cao mà không ghi nhận lời gọi database, chưa đủ bằng chứng để mong Catalog suy ra đúng datastore.

### 5.2. Kiểm tra Agent, SDK hoặc Collector theo đường đang dùng

Agent v7.60.0 trở lên bật mặc định các cấu hình cần cho inferred services được tài liệu nêu. Với Agent cũ hoặc đường OpenTelemetry Collector, cần dùng hướng dẫn tương ứng; cấu hình suy luận giữa các đường có thể khác nhau. [Inferred services](https://docs.datadoghq.com/tracing/services/inferred_services/).

Không dán cấu hình `apm_config` của Agent vào một Collector rồi xem đó là bước hoàn tất.

Trong hồ sơ điều tra, ghi:

```text
Đường gửi:
  SDK → Agent → Datadog
  hoặc
  OpenTelemetry → Collector → Datadog.

Phiên bản liên quan:
  ghi phiên bản đang chạy.

Bằng chứng:
  span có thuộc tính cần thiết hay chưa.

Bước tiếp:
  đối chiếu đúng tài liệu của đường gửi đó.
```

### 5.3. Không dùng service override tùy tiện để tạo dependency đẹp hơn

Một tên service phụ sinh từ integration hoặc override có thể làm inventory khó hiểu. Trước khi đổi, xác định đó là service thật của tổ chức hay cách instrumentation từng đặt tên cho outbound operation.

Mục tiêu là giữ mô hình nhất quán, không đổi tên chỉ để số lượng entity giảm. Những asset đang dùng tên cũ như monitor hoặc dashboard cần được tính đến khi thay đổi.

### 5.4. Chưa đủ dữ liệu thì ghi giới hạn

Một kết luận hợp lý:

```text
Chưa xác nhận được dependency trong telemetry của khoảng đang xem.
Kiến trúc có khai báo phụ thuộc database.
Cần kiểm tra instrumentation của lời gọi outbound và hoạt động thực tế.
```

Cách ghi này giữ riêng quan hệ đã biết theo kiến trúc và quan hệ đã có bằng chứng quan sát.

## 6. Đối chiếu frontend được phát hiện từ RUM

### 6.1. Dùng danh tính của RUM application

Frontend entity có thể liên kết bằng tên hoặc ID của RUM application. Có thể lấy thông tin trong Manage Applications hoặc bắt đầu từ frontend hiện có trong Catalog. [Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/).

Ví dụ dùng tên đã đối chiếu:

```yaml
apiVersion: v3
kind: frontend
metadata:
  name: checkout-web
  displayName: Checkout Web
  description: Giao dien dat hang cho nguoi dung.
  owner: frontend-commerce
  links:
    - name: Frontend runbook
      type: runbook
      url: https://docs.example.com/runbooks/checkout-web
spec:
  type: browser
  lifecycle: production
```

Nếu dùng ID, tài liệu có dạng tên `rum_application:<APPLICATION_ID>`. Chọn cách nhận diện phù hợp với entity thực tế, không tạo cả hai bản rồi mặc định chúng là một.

### 6.2. Không chỉ nhìn display name

Một RUM app và một service backend có thể cùng chứa từ “Checkout”. Chúng vẫn là hai đối tượng khác nhau, với nguồn dữ liệu và owner có thể khác.

Bảng đối chiếu:

```text
Frontend:
  tên/ID RUM app, dữ liệu trải nghiệm người dùng.

Backend:
  service tag, dữ liệu xử lý request.

Liên hệ:
  xác nhận bằng cấu hình và dữ liệu phù hợp,
  không chỉ vì tên hiển thị gần giống.
```

Khi điều tra chậm, frontend giúp nhìn phần người dùng trải qua; backend giúp nhìn phần ứng dụng xử lý. Catalog metadata cần hướng đúng người đến đúng nguồn.

## 7. Nhập entity từ logs và telemetry hạ tầng

### 7.1. Không phải mọi nguồn đều tự đi theo cùng một luồng

Ngoài APM/USM/RUM, Catalog có luồng import từ các nguồn như logs hoặc metrics hạ tầng có định danh service phù hợp. Trong **Import Entries**, Datadog tìm các giá trị `DD_SERVICE` hợp lệ và nhập dạng `kind:service`. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

Đừng mặc định một dòng log có bất kỳ trường tên ứng dụng nào cũng tự thành entity theo cách mong muốn. Cần xem source mà luồng import thực tế sử dụng và các tag được nhận diện.

### 7.2. Kiểm tra chất lượng tag trước khi nhập

Ví dụ dữ liệu có các giá trị:

```text
checkout-api
order-worker
test-temp-123
unknown
container-7f6d9
```

Không nên coi mọi giá trị là một service có ý nghĩa nghiệp vụ. Cần hỏi:

- Tên có ổn định qua deployment không?
- Đây là service thật hay một container instance?
- Có giá trị do cấu hình mặc định không mong muốn không?
- Service có đang nằm trong phạm vi inventory không?
- Có cùng một thành phần dưới nhiều cách viết không?

Luồng import phản ánh dữ liệu đầu vào. Nó không thay cho việc thống nhất naming.

### 7.3. Quy trình thực hành import có phạm vi

Trong môi trường được phép:

1. Chọn một nguồn và một tập service nhỏ đã hiểu.
2. Ghi các tên dự kiến.
3. Mở Catalog Setup/Import Entries.
4. Chọn nguồn dữ liệu phù hợp.
5. Xem những entry tìm được trước khi nhập.
6. Đối chiếu với entity hiện có.
7. Sau import, thêm metadata cho các đối tượng cần quản lý.

Các entry import có thể hết hiệu lực nếu chưa được bổ sung metadata như owner hoặc contacts. [Discover Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/discover_entities/).

Do đó, import không phải bước cuối của quy trình inventory.

### 7.4. Tránh mở rộng ngoài mục tiêu

Giả sử chỉ cần đăng ký hai worker chưa có APM. Không cần nhập toàn bộ hàng nghìn giá trị service từ mọi logs chỉ để chắc chắn đã tìm thấy chúng.

Một phạm vi nhỏ giúp:

```text
Đối chiếu được từng tên.
Xác nhận đúng owner.
Tìm được nguồn telemetry.
Nhìn được mục trùng hoặc tên sai.
Giữ công việc bổ sung metadata có thể hoàn tất.
```

Sau khi quy trình có kết quả rõ, có thể mở rộng theo nhóm dịch vụ hoặc nguồn đã được chuẩn hóa.

## 8. Bổ sung metadata theo mức ưu tiên vận hành

### 8.1. Những trường đầu tiên nên giúp người trực hành động

| Metadata | Giá trị thực tế cần cung cấp |
| --- | --- |
| Description | Chức năng và ranh giới của thành phần |
| Owner | Team chịu trách nhiệm |
| Contact | Cách tìm hỗ trợ |
| Runbook | Bước xử lý những tình huống thường gặp |
| Repository | Nơi tìm mã nguồn hoặc cấu hình |
| Dashboard | Dữ liệu quan sát đúng phạm vi |
| Lifecycle | Thành phần đang thử nghiệm, production hay ngừng dần |
| Tier | Mức quan trọng theo quy ước chung |

Metadata nên được bổ sung cùng người hiểu dịch vụ. Một link đúng định dạng nhưng dẫn đến tài liệu không còn dùng không giúp người trực xử lý.

### 8.2. Mẫu service enrichment

Giả sử entity `service:checkout-api` đã có APM:

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Xu ly yeu cau dat hang va tra ket qua xac nhan.
  owner: checkout-platform
  tags:
    - domain:commerce
    - product:checkout
  contacts:
    - name: Checkout support
      type: email
      contact: checkout@example.com
  links:
    - name: Checkout incident runbook
      type: runbook
      url: https://docs.example.com/runbooks/checkout-api
    - name: Checkout source
      type: repo
      url: https://git.example.com/commerce/checkout
    - name: Checkout service dashboard
      type: dashboard
      url: https://observability.example.com/checkout
spec:
  lifecycle: production
  tier: "1"
```

Các trường metadata có cấu trúc trong [Metadata Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json). URL và contact ở ví dụ phải được thay bằng nguồn thật.

Mục đích là làm giàu entity đã được đối chiếu, không tạo service thứ hai với một tên khác.

### 8.3. Owner phải khớp Team thật

Khi quản lý qua file, handle trong metadata cần khớp Datadog Team. Datadog khuyến nghị dùng team, có owner chính và thêm owner khác khi cần. [Define ownership for Catalog entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/ownership/).

Ví dụ:

```text
Tên Team:
  Checkout Platform.

Handle:
  checkout-platform.

Metadata:
  owner: checkout-platform.
```

Kiểm tra liên kết đến Team sau khi nhập. Không chỉ xem chuỗi owner đã xuất hiện trên màn hình.

### 8.4. Tài liệu cần đúng ngữ cảnh

Một runbook Checkout có thể cần chỉ rõ:

- Cách chọn môi trường.
- Dashboard hoặc query khởi đầu.
- Các dependency chính.
- Tình huống rollback hoặc phối hợp.
- Người chịu trách nhiệm cập nhật.

Không cần chép toàn bộ runbook vào description. Description giúp nhận diện thành phần; link dẫn người đọc đến hướng dẫn phù hợp.

### 8.5. Tags metadata không tự sửa tags telemetry

Thêm `product:checkout` hoặc `env:prod` vào definition không tự chứng minh mọi span, log và metric đã mang tag đó.

Tách việc:

```text
Metadata:
  tổ chức và mô tả entity.

Telemetry tagging:
  xác định ngữ cảnh của dữ liệu đang được thu.

Correlation:
  kiểm tra hai phần gặp nhau ở đúng danh tính.
```

Nếu cần lọc logs theo một tag, xác nhận tag có thật trong logs thay vì chỉ nhìn definition.

## 9. Chọn nguồn quản lý definition và kiểm tra đồng bộ

### 9.1. UI cho thao tác có hướng dẫn

Catalog cho tạo hoặc sửa metadata qua giao diện, chọn Kind và xem YAML/JSON; editor có thể chỉ ra dữ liệu không hợp lệ. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Một lần thực hành bổ sung owner:

```text
Mở entity đã xác minh.
Xem nguồn definition hiện tại.
Chọn cách chỉnh phù hợp nguồn quản lý.
Điền owner và links.
Xem definition.
Lưu trong phạm vi được phép.
Mở lại để kiểm tra.
```

Nếu definition đang được đồng bộ từ repository, sửa tại nguồn theo quy trình của nhóm sẽ giúp giữ thay đổi lâu dài.

### 9.2. Quản lý bằng code để có lịch sử rõ

Datadog nhận các file `service.datadog.yaml` hoặc `entity.datadog.yaml`, có thể chứa nhiều YAML documents ngăn bằng `---`. Source code integration quét repository được cấp quyền đọc. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Ví dụ tổ chức nguồn trong một repository:

```text
Một nơi quản lý definition của checkout-api.
Một owner chịu trách nhiệm review.
Một đường đồng bộ được chọn.
Một bước xác nhận kết quả sau thay đổi.
```

Không cần mỗi repository đều chỉ chứa đúng một entity. Cần biết file nào là nguồn quản lý cho từng đối tượng.

### 9.3. Tránh nhiều bên cùng ghi một definition

Datadog lưu ý dùng đồng thời source code integration và Definition API cho cùng service có thể gây ghi đè không mong muốn. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Ví dụ lỗi quy trình:

```text
09:00:
  owner được sửa trong UI.

09:10:
  job API chạy lại dữ liệu cũ.

09:15:
  người dùng thấy owner quay về trước.
```

Trước khi đổ lỗi cho cache, tìm nguồn ghi và lần đồng bộ gần nhất. Nếu nhiều nguồn thật sự cần tham gia, phải có quy tắc quản lý trường và trách nhiệm rõ ràng.

### 9.4. Kiểm tra lỗi nhập đúng nơi

Đối với definition nhập qua GitHub integration, tài liệu hướng dẫn tìm validation errors trong Event Management bằng `source:software_catalog` và `status:error`. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Ví dụ bộ lọc:

```text
source:software_catalog status:error
```

Chọn khoảng thời gian bao phủ lần đồng bộ. Không thấy một event trong vài phút đang xem chưa đủ kết luận toàn bộ pipeline đã hoạt động.

### 9.5. Tách kết quả nhận file khỏi kết quả liên kết telemetry

Một definition có thể qua schema validation nhưng tên vẫn không khớp dữ liệu. Vì vậy, cần hai kết quả riêng:

```text
Definition:
  được nhận và lưu đúng nội dung.

Correlation:
  entity đó hiển thị hoặc dẫn đến đúng telemetry.
```

Nếu chỉ có kết quả đầu, việc làm giàu metadata chưa hoàn tất mục tiêu nối dữ liệu quan sát.

## 10. Khi nào cần service remapping?

### 10.1. Đổi displayName và remapping là hai hành động khác

```text
Display name:
  giúp người đọc nhận ra đối tượng.

Service remapping:
  thay cách đặt danh tính trên telemetry theo rule.
```

Service remapping của Datadog hỗ trợ đổi tên, gộp, tách hoặc tương quan telemetry theo tags; có cả rule cho inferred entity, datastore và queue. [Service remapping rules](https://docs.datadoghq.com/tracing/services/renaming_rules/).

Nếu chỉ muốn tên trên trang dễ đọc hơn, trước hết xem displayName có đáp ứng không. Nếu nguồn đang phân tán cùng một dịch vụ thành nhiều danh tính, cần một kế hoạch naming/correlation rõ hơn.

### 10.2. Remapping tác động dữ liệu mới tại intake

Rule remapping hoạt động tại intake, không đổi hồi tố dữ liệu lịch sử. Query monitor và dashboard tham chiếu tên cũ không tự được cập nhật. [Service remapping rules](https://docs.datadoghq.com/tracing/services/renaming_rules/).

Ví dụ:

```text
Trước rule:
  telemetry mang service:checkout-old.

Sau rule có hiệu lực:
  dữ liệu mới được xử lý theo tên mới.

Điều chưa tự xảy ra:
  dữ liệu cũ không được đổi lại toàn bộ;
  các query cũ không tự thay tên.
```

Đây là thay đổi dữ liệu quan sát, cần xem cả asset phụ thuộc. Không dùng remapping như một thao tác trang trí Catalog.

### 10.3. Lập kế hoạch trước khi gộp tên

Một hồ sơ đổi tên có thể có:

```text
Danh tính cũ.
Danh tính mới.
Loại entity.
Điều kiện chọn chính xác.
Nguồn telemetry chịu tác động.
Monitor, dashboard, SLO và query cần kiểm tra.
Definition và ownership sau đổi.
Thời điểm áp dụng.
Cách đối chiếu dữ liệu trước/sau.
```

Chỉ vì hai entry có tên gần giống chưa đủ để gộp. Chúng có thể là hai dịch vụ độc lập hoặc cùng tên nhưng khác miền trách nhiệm.

### 10.4. Kiểm tra phạm vi preview

Khi tạo rule, dùng loại entity và tag định danh phù hợp; display name không phải khóa chọn service trong rule. Tài liệu cũng lưu ý preview không nhất thiết là danh sách đầy đủ khi dùng giá trị tag đa dạng. [Service remapping rules](https://docs.datadoghq.com/tracing/services/renaming_rules/).

Do đó, một preview nhìn đúng vài dòng đầu chưa chứng minh không có đối tượng ngoài ý muốn. Với wildcard hoặc điều kiện rộng, cần đối chiếu tập giá trị và mục tiêu đã chuẩn bị.

Bài học không tạo remapping rule thật. Phần này giúp nhận biết khi nào vấn đề đã vượt khỏi bổ sung metadata thông thường.

## 11. Xác nhận entity đã có giá trị vận hành

### 11.1. Dùng một tình huống kiểm tra cụ thể

Giả sử một kỹ sư mới nhận cảnh báo:

```text
service:checkout-api
env:prod
latency tăng trong khoảng 14:00–14:15
```

Từ Catalog, người đó cần:

1. Tìm đúng entity.
2. Xác nhận dữ liệu production và thời gian đang xem.
3. Mở được Team owner.
4. Tìm runbook phù hợp.
5. Đi đến logs hoặc traces liên quan.
6. Hiểu dependency đang quan sát được.

Nếu phải đoán giữa hai entity cùng tên hiển thị, danh tính hoặc mô tả cần được làm rõ.

### 11.2. Bảng bằng chứng sau enrichment

| Kiểm tra | Bằng chứng nên có |
| --- | --- |
| Đúng entity | Kind và tên khớp nguồn đã đối chiếu |
| Metadata đã lưu | Nội dung definition hoặc trang entity đúng thay đổi |
| Owner có ý nghĩa | Mở đúng Datadog Team |
| Links có ích | Dẫn tới tài liệu đúng thành phần và phạm vi |
| Telemetry đã nối | Có dữ liệu đại diện đúng service/environment |
| Dependency được hiểu | Phân biệt inferred với khai báo kiến trúc |
| Nguồn sửa rõ ràng | Biết repository, UI hoặc automation quản lý |
| Giới hạn được ghi | Biết phần chưa có dữ liệu hoặc chưa instrument |

Không cần mọi entity đều có đủ mọi sản phẩm. Cần người đọc biết mình đang có gì và còn thiếu gì.

### 11.3. Setup Guidance hỗ trợ kiểm tra độ đầy đủ

Catalog có Setup Guidance để phản ánh những cấu hình hoặc dữ liệu được phát hiện cho entity. Bảng này không phải bằng chứng thanh toán sản phẩm; trạng thái Not Detected có thể liên quan việc entity không có hoạt động tương ứng trong một thời gian. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

Khi một mục thiếu dữ liệu, đối chiếu nguồn thực tế thay vì suy từ trạng thái đó rằng tổ chức chưa đăng ký hoặc chưa cài sản phẩm ở bất kỳ đâu.

## 12. Điều tra những tình huống thường gặp

### 12.1. Có traces nhưng không tìm được entity mong muốn

Xem theo thứ tự:

```text
Đúng tổ chức và site?
Đúng khoảng có hoạt động?
Service tag thực tế là gì?
Có remapping hoặc override không?
Đang tìm đúng loại entity?
Tên definition có khớp không?
```

Một tên trong repository không nhất thiết là service tag đang được gửi.

### 12.2. Có entity và owner nhưng không có traces

Những khả năng:

- Entity được khai báo chủ động.
- Nguồn chỉ có USM hoặc nguồn import khác.
- Instrumentation chưa hoạt động.
- Service không chạy trong khoảng đang xem.
- Dữ liệu nằm ở danh tính khác.
- Môi trường hoặc bộ lọc không đúng.

Đừng xóa metadata chỉ vì chưa thấy traces. Trước hết xác định mục đích tồn tại của entity và nguồn hiện có.

### 12.3. Datastore xuất hiện hai lần

Ví dụ:

```text
Entity A:
  identity suy ra từ peer tags, có dữ liệu.

Entity B:
  orders-postgres, metadata do nhóm tạo, không có dữ liệu.
```

Đối chiếu hai danh tính và nguồn. Giải pháp có thể là bổ sung metadata đúng entity suy ra hoặc một kế hoạch naming/remapping được hỗ trợ.

Không xóa tùy tiện một trong hai chỉ dựa vào hình thức tên. Cần xem references, nguồn definition và dữ liệu liên quan.

### 12.4. Owner vừa sửa bị quay về

Tìm:

```text
Nguồn repository.
Job API.
Terraform hoặc nguồn inventory nhập.
Lần đồng bộ gần nhất.
Người và nơi vừa chỉnh.
```

Sửa tại nguồn quản lý thay vì lặp lại cùng thao tác UI mà không giải quyết nguyên nhân ghi đè.

### 12.5. Imported entry biến mất hoặc thiếu ngữ cảnh

Xem entry có metadata được quản lý chưa, nguồn telemetry có còn hoạt động không và có đang nhìn đúng view không.

Giữ một bản ghi các đối tượng cần quản lý chủ động. Không xem danh sách phát hiện tại một thời điểm là inventory lâu dài đầy đủ của tổ chức.

## 13. Bài thực hành: làm giàu một tập Checkout nhỏ

### 13.1. Dữ liệu giả định

```text
checkout-api:
  APM đã có, thiếu owner và runbook.

order-worker:
  chỉ có logs với định danh service ổn định.

orders datastore:
  suy ra từ APM, tên là tổ hợp peer tags.

order-events queue:
  suy ra từ outbound/consumer spans.

checkout-web:
  RUM application đã có, thiếu repository link.

nightly-reconcile:
  công việc đã biết trong inventory, chưa có telemetry.
```

### 13.2. Lập kế hoạch cho từng đối tượng

| Đối tượng | Hành động đề xuất trong bài |
| --- | --- |
| checkout-api | Xác minh service tag, bổ sung metadata |
| order-worker | Kiểm tra nguồn logs và luồng import phù hợp |
| orders datastore | Lấy đúng peer identity, thêm owner/runbook |
| order-events queue | Đối chiếu identity và team messaging |
| checkout-web | Khớp tên/ID RUM app, thêm links |
| nightly-reconcile | Khai báo chủ động, ghi rõ chưa có telemetry |

Không cần giả định mọi đối tượng đều được đưa vào bằng cùng một cơ chế.

### 13.3. Chuẩn bị bằng chứng trước thay đổi

Với mỗi dòng, ghi:

```text
Kind.
Tên thực tế.
Nguồn phát hiện.
Một bằng chứng telemetry hoặc inventory.
Owner dự kiến.
Nguồn quản lý definition.
Metadata cần thêm.
Giới hạn hiện có.
```

Nếu tên chưa được xác minh, để trạng thái “cần đối chiếu”. Đừng hoàn thiện YAML bằng một tên phỏng đoán rồi xem đó là thông tin đã chắc chắn.

### 13.4. Thực hành cập nhật có phạm vi

Trong môi trường thử nghiệm được phép:

1. Chọn một entity đã có.
2. Bổ sung owner và một runbook.
3. Kiểm tra definition được nhận.
4. Mở lại entity và đối chiếu telemetry.
5. Chọn thêm một entity chưa có dữ liệu để khai báo chủ động.
6. Ghi khác biệt giữa hai kết quả.

Không cần bật hàng loạt sản phẩm hoặc tạo traffic lớn để hoàn thành bài. Mục tiêu là chứng minh đúng danh tính và ngữ cảnh.

### 13.5. Mẫu bàn giao

```text
Entity:
  loại và tên kỹ thuật.

Nguồn:
  APM, USM, RUM, import hoặc definition.

Đã thêm:
  owner, contacts và links.

Correlation:
  dữ liệu nào đã đối chiếu thành công.

Definition source:
  nơi sửa và quy trình đồng bộ.

Giới hạn:
  chưa instrument hoặc thiếu nguồn nào.

Owner tiếp tục:
  team chịu trách nhiệm duy trì.
```

## 14. Duy trì dữ liệu sau lần khám phá đầu tiên

### 14.1. Phát hiện là liên tục, ownership cần được duy trì

Một service mới có thể xuất hiện khi telemetry mới bắt đầu. Một database đổi tên hoặc một worker chuyển team có thể làm metadata cũ không còn phù hợp.

Nhóm nên có cách xem lại:

- Entity mới chưa có owner.
- Entity có telemetry nhưng thiếu runbook.
- Definition không còn khớp tên đang dùng.
- Thành phần đã ngừng hoạt động nhưng vẫn được quản lý.
- Tên phát sinh do override hoặc cấu hình không nhất quán.
- Những nguồn ghi có khả năng xung đột.

Đây là các tiêu chí vận hành do bài đề xuất, không phải khẳng định một báo cáo mặc định luôn bao phủ đủ mọi trường hợp.

### 14.2. Đo mức hoàn thiện trên một tập đã xác định

Ví dụ snapshot nội bộ:

```text
Tập kiểm tra:
  18 entity production thuộc Checkout.

Có owner đã xác nhận:
  12.

Chưa xác nhận owner:
  6.
```

Có thể báo tỷ lệ 12/18 cùng danh sách sáu đối tượng cần xử lý. Cần giữ định nghĩa tập production và thời điểm chụp để so sánh sau này.

Một tỷ lệ hoàn thiện metadata không tự là tỷ lệ chất lượng dịch vụ. Nó phản ánh mức sẵn sàng của ngữ cảnh quản lý theo tiêu chí đã chọn.

### 14.3. Giữ chi phí thu thập gắn với mục đích quan sát

Thiếu metadata thường không đòi hỏi tăng lượng logs hoặc traces. Trước hết có thể sửa owner, links và danh tính trên nguồn đang có.

Nếu thật sự thiếu bằng chứng để suy ra dependency hoặc điều tra, xác định dữ liệu cần bổ sung và giá trị vận hành của nó. Không tăng mọi nguồn thu thập chỉ để làm danh sách Catalog trông đầy đủ hơn.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp |
| --- | --- |
| Entity được phát hiện nghĩa là mọi metadata đã đúng | Cần owner, tài liệu và trách nhiệm được xác nhận |
| Datastore suy ra nghĩa là đã có DBM đầy đủ | Xem nguồn insight đang có |
| Tạo definition tự tạo traces | Instrumentation là công việc riêng |
| displayName giống nhau nghĩa là cùng entity | Kiểm tra kind và identity |
| Tên database trong YAML chỉ cần dễ đọc | Inferred entity cần đúng peer identity |
| Metadata tags tự sửa tags của logs/traces | Phải kiểm tra tại đường telemetry |
| Mọi dòng logs có tên ứng dụng đều tự thành entity | Xem luồng import và định danh được hỗ trợ |
| Import một lần là inventory lâu dài đã hoàn chỉnh | Cần metadata và vòng đời quản lý |
| Chỉnh UI là đủ dù có pipeline ghi lại | Sửa tại nguồn quản lý và tránh xung đột |
| Remapping chỉ đổi tên hiển thị | Nó tác động dữ liệu mới tại intake |
| Remapping tự sửa toàn bộ lịch sử và query | Lịch sử không được đổi hồi tố, asset cũ cần xem lại |
| Không thấy dữ liệu nghĩa là thành phần không tồn tại | Có thể do thời gian, nguồn hoặc danh tính |
| Càng thu thập nhiều dữ liệu càng giải quyết tốt metadata | Cần đúng loại công việc và mục đích quan sát |

Quy trình hoàn chỉnh nối được **entity đã xác minh → metadata có người chịu trách nhiệm → telemetry đúng phạm vi → nơi sửa rõ ràng**. Khi chuỗi này hoạt động, Catalog hỗ trợ người mới tìm hiểu hệ thống và giúp người trực bắt đầu điều tra bằng ngữ cảnh đáng tin cậy.
