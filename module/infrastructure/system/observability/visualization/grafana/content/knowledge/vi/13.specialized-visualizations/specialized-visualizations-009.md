# Đánh giá panel mở rộng theo tính năng, phiên bản và chi phí bảo trì

## 1. Bài toán: cần một biểu đồ đặc biệt, có nên cài thêm plugin?

Giả sử nhóm vận hành `checkout` đã có một dashboard Grafana hiển thị RPS, tỷ lệ lỗi HTTP 5xx và p95 latency. Khi tỷ lệ lỗi tăng, nhóm muốn xem một **sơ đồ phụ thuộc dịch vụ**: `checkout → payment → payment-gateway`, các kết nối được gắn giá trị lưu lượng hoặc tỷ lệ lỗi, và nhấn vào một kết nối để mở logs/traces đúng thời gian.

Có nhiều cách tiếp cận:

1. Dùng **visualization tích hợp sẵn** của Grafana, chẳng hạn Time series, Table, Node graph hoặc một cách trình bày được bản Grafana đang chạy hỗ trợ.
2. Cài **panel plugin mở rộng** từ hệ sinh thái Grafana để có bố cục hoặc tương tác đặc thù.
3. Phát triển **panel plugin riêng**, kiểm soát toàn bộ cách vẽ và tương tác.
4. Thay đổi thiết kế: giữ dashboard tối giản, dùng **data links và Explore** để điều tra thay vì cố nhồi một sơ đồ phức tạp vào một panel.

Một plugin có thể tạo ra biểu đồ bắt mắt trong bản demo nhưng không chịu được hàng nghìn series, không tương thích khi nâng cấp Grafana, phụ thuộc người bảo trì đã ngừng hoạt động, hoặc cần quyền truy cập vượt khả năng kiểm soát của tổ chức. Vì vậy, tiêu chí lựa chọn không thể chỉ là “vẽ đúng hình”.

Bài học thuộc chương **Trực quan chuyên biệt** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module tập trung thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

**Mục tiêu của bài:** người học xây dựng được một quyết định có căn cứ giữa panel có sẵn và panel mở rộng dựa trên **tính năng thực tế, khả năng tương thích theo phiên bản, an toàn, hiệu năng, khả năng vận hành và tổng chi phí bảo trì**.

Sau khi học, bạn có thể:

- Phân biệt visualization tích hợp, panel plugin, data source plugin và app plugin.
- Xác định yêu cầu chức năng và **hình dạng data frame** trước khi chọn plugin.
- Đánh giá khả năng tương thích với **Grafana version, data source, hệ thống phân phối và mô hình quản lý plugin**.
- Sàng lọc rủi ro về bảo mật, quyền, license, chu kỳ phát hành và độ tin cậy của nhà bảo trì.
- Ước tính **total cost of ownership (TCO)** gồm thời gian tích hợp, kiểm thử, nâng cấp và ứng cứu.
- Làm **proof of concept (PoC)**, lập ma trận quyết định và chuẩn bị kế hoạch triển khai/rollback.
- Giữ khả năng điều tra metrics → logs → traces ngay cả khi sử dụng visualization chuyên biệt.

> **Nguyên tắc:** Hãy chọn **giải pháp đơn giản nhất đáp ứng đúng câu hỏi vận hành và có thể duy trì sau các lần nâng cấp**, không mặc định panel có nhiều hiệu ứng đồ họa là panel tốt nhất.

## 2. Trước hết, phân biệt đúng loại “mở rộng”

Trong Grafana, từ “plugin” có thể chỉ nhiều nhóm chức năng. Không phải plugin nào cũng bổ sung một loại biểu đồ.

| Lựa chọn | Cung cấp gì? | Khi nào phù hợp? | Cần chú ý |
| --- | --- | --- | --- |
| **Visualization tích hợp sẵn** | Time series, Table, Stat, Heatmap, Geomap, Node graph… tùy phiên bản | Câu hỏi được giải quyết bằng các panel chuẩn | Ít phụ thuộc phần mềm ngoài nhưng vẫn phải kiểm tra phiên bản |
| **Panel plugin** | Kiểu hiển thị, bố cục, tương tác hoặc tính năng mới trong một panel | Có yêu cầu chuyên biệt mà panel hiện có không đáp ứng | API, tương thích, signature, bảo trì, quyền |
| **Data source plugin** | Kết nối/truy vấn một hệ thống dữ liệu | Backend chưa có data source phù hợp | Không tự tạo visualization chuyên biệt |
| **App plugin** | Một trải nghiệm hoặc ứng dụng mở rộng trong Grafana | Workflow lớn hơn một panel | Có thể gồm nhiều thành phần, vận hành phức tạp hơn |
| **Panel plugin tự phát triển** | Hình vẽ và xử lý UI theo yêu cầu nội bộ | Nhu cầu đặc thù, giá trị đủ lớn để sở hữu mã | Đội phát triển phải bảo trì, kiểm thử và bảo mật |
| **Dashboard + Explore + data links** | Kết nối các panel và luồng điều tra | Nhu cầu thực ra là drilldown, không phải hình vẽ đặc thù | Cần giữ context query, variables và time range |

Các loại plugin có thể đi cùng nhau; một trải nghiệm chuyên biệt có thể yêu cầu **panel plugin lẫn data source plugin**, hoặc phụ thuộc API/phần mở rộng khác. Khi đánh giá, hãy liệt kê **toàn bộ chuỗi phụ thuộc**, không chỉ tên một panel nhìn thấy trong giao diện.

### 2.1. “Chỉ thiếu một màu hoặc icon” chưa chắc cần plugin

Nếu mục tiêu chỉ là tô màu theo ngưỡng, hiển thị trạng thái từ 0/1/2, thêm data link, đổi tên field hoặc tạo bảng có JSON dài, hãy kiểm tra trước **Value mappings, field overrides, transformations, các cell types của Table và tính năng tích hợp**.

Ví dụ, muốn giám sát trạng thái scrape theo target thì **Status history** có thể đã đáp ứng. Muốn biết lúc nào p95 tăng, **Time series** thường đủ. Muốn xem một request trải qua spans nào, **Tempo trace waterfall** chuyên dụng có thể phù hợp hơn một sơ đồ tự vẽ.

### 2.2. Một panel đẹp không thay thế nền tảng observability

Panel plugin là **lớp trình bày**. Nó không tự bổ sung instrumentation, không tạo trace ID thiếu, không làm dữ liệu Prometheus trở nên đầy đủ hơn, cũng không khắc phục retention hoặc phân quyền của Loki/Tempo.

Trước khi chọn plugin, câu hỏi nền tảng phải là: **“Nguồn dữ liệu có thực sự cung cấp mối quan hệ và đại lượng mà biểu đồ muốn biểu diễn không?”**

## 3. Chuyển mong muốn đồ họa thành yêu cầu có thể kiểm thử

Không nên ghi yêu cầu mơ hồ như “cần panel dependency đẹp, hiện đại”. Hãy mô tả **tác vụ người dùng**, đầu vào, đầu ra và tiêu chí kiểm tra.

Ví dụ yêu cầu cho checkout:

| Mã | Yêu cầu | Cách xác minh |
| --- | --- | --- |
| F1 | Hiển thị các service `checkout`, `payment`, `gateway` và cạnh phụ thuộc | Node/edge khớp dữ liệu đã kiểm chứng |
| F2 | Mỗi cạnh hiển thị RPS hoặc một trạng thái từ phép đo xác định | Đối chiếu giá trị thô trong Explore |
| F3 | Nhấn cạnh mở logs liên quan | Đúng service/target, environment và time range |
| F4 | Có thể chuyển từ log có `trace_id` sang Tempo | Trace ID ở đích trùng bản ghi gốc |
| F5 | Mở được dashboard với quyền viewer | Không cần quyền edit/install plugin |
| F6 | Khi không có dữ liệu, hiển thị “không đủ dữ liệu” thay vì tự tô xanh | Kiểm thử missing/null/403/timeout |
| F7 | 100 nodes/300 edges vẫn thao tác được theo ngân sách hiệu năng lab | Đo thời gian render, memory và tương tác |
| F8 | Sau nâng cấp Grafana và tải lại dashboard, panel vẫn hoạt động | Kiểm thử phiên bản đích trong staging |

Số node/edge và ngân sách hiệu năng trong F7 là **giá trị giả định phục vụ PoC**, không phải benchmark mặc định của Grafana.

### 3.1. Phân nhóm yêu cầu

- **Bắt buộc (must-have):** không có thì không phục vụ mục tiêu; ví dụ đúng dữ liệu, quyền viewer, không lộ secret.
- **Quan trọng (should-have):** có ích, có thể chấp nhận workaround; ví dụ lọc nhóm cạnh.
- **Tùy chọn (nice-to-have):** hiệu ứng chuyển động, icon riêng, bố cục tự động phức tạp.
- **Phi chức năng:** tương thích, thời gian phản hồi, khả năng bảo trì, accessibility, khả năng export, phục hồi.

Tách rõ nhóm này giúp tránh chọn plugin vì một chức năng gây ấn tượng nhưng **không giải được điều tra sự cố**.

### 3.2. Đầu vào và ý nghĩa đồ họa phải ăn khớp

| Hình thức | Dữ liệu cần có | Sai lầm thường gặp |
| --- | --- | --- |
| **Time series** | Timestamp + numeric series | Nhầm các giá trị rời rạc với trạng thái liên tục |
| **Heatmap** | Phân bố theo nhóm/bucket qua thời gian | Đọc màu như số request nếu nó biểu diễn mật độ khác |
| **Sankey / flow** | Nodes, source, target, trọng số dòng chảy | Xem chuỗi gọi không trùng nhau như lưu lượng có thể cộng |
| **Topology / Node graph** | Danh sách node/edge với ID ổn định | Tự suy quan hệ từ tên service mà thiếu dữ liệu |
| **Flame graph** | Dữ liệu phân cấp/tổng hợp stack theo dạng tương thích | Nhầm trace waterfall của một request với profile của toàn hệ thống |
| **Map chuyên biệt** | Dữ liệu tọa độ và metadata địa lý | Gắn điểm địa lý giả hoặc tự suy vị trí từ IP |
| **Logs/Table** | Event timestamp + message/fields | Ép chuỗi log dài thành con số không rõ nghĩa |

**Kết luận:** yêu cầu dữ liệu quan trọng hơn tên plugin. Nếu không có edges, một plugin vẽ mạng không biết kết nối nào là thật.

## 4. Đánh giá năng lực hiển thị và tương tác

Mục **tính năng** cần đánh giá trên tình huống thật, không chỉ ảnh chụp trong catalog.

### 4.1. Hiển thị đúng loại dữ liệu và đơn vị

Với một plugin chuyên biệt, kiểm tra:

1. Có nhận **Time series**, **Table frame** hay **custom fields** không?
2. Có hỗ trợ một query nhiều series và nhiều queries với Ref ID A/B/C không?
3. Có giữ labels như `service`, `environment`, `instance` và các metadata cần thiết?
4. Đơn vị **seconds/milliseconds**, **0–1/0–100%**, requests/s, bytes có được định dạng đúng không?
5. **Null, No data, NaN, Inf** được hiển thị ra sao?
6. Có phân biệt **giá trị cuối**, **trung bình**, **đỉnh**, **tổng theo thời gian** không?
7. Khi metric nguồn đổi tên hoặc thêm field, biểu đồ sẽ xử lý thế nào?

Một biểu đồ không phân biệt 0 với missing data có thể khiến hệ thống đã mất telemetry trông “bình thường”. Đây là lỗi ngữ nghĩa, không chỉ lỗi hình ảnh.

### 4.2. Tương tác phục vụ điều tra

Tương tác hữu ích bao gồm:

- Hover/tooltip cho biết **raw value**, timestamp và nhãn.
- Chọn service/edge để mở dashboard chi tiết hoặc Explore.
- Lọc theo environment/service mà không vô tình thay đổi toàn bộ phép đo.
- Highlight đối tượng lỗi nhưng vẫn nhìn được quan hệ với những đối tượng khác.
- Truyền đúng time range khi link từ panel đang có Relative time hoặc Time shift.
- Giữ trace ID đầy đủ nếu từ log cần mở một trace tại Tempo.
- Hỗ trợ dùng bàn phím/đọc nhãn và có cách nhận diện trạng thái không chỉ dựa vào màu.

**Đừng đánh đồng “có thể click” với “drilldown đúng”.** Một link mở được Grafana nhưng chuyển từ `checkout-prod` sang `checkout-staging`, hoặc mở Loki ở “Last 15m” hiện tại thay vì thời điểm sự cố tuần trước, vẫn là lỗi nghiêm trọng.

### 4.3. Chọn đúng độ chi tiết

Một topology có hàng trăm pods thường gây nhiễu hơn giúp ích trong dashboard tổng quan. Nên xác định mức:

- **Service-to-service** để hiểu phụ thuộc tổng thể.
- **Instance/pod** khi điều tra một target hoặc rollout.
- **Endpoint/route** khi lỗi tập trung vào một API.
- **Trace** cho yêu cầu cụ thể, không suy mọi traffic từ một trace.

Plugin có thể cung cấp zoom và group nodes, nhưng **quy tắc nhóm** vẫn phải được thiết kế theo câu hỏi vận hành.

## 5. Kiểm tra “đúng dữ liệu trước khi đúng hình”: data frames và transformations

Panel trong Grafana thường nhận một hoặc nhiều **data frames** với fields, values, labels và field configurations. Các plugin khác nhau có thể chấp nhận cấu trúc khác nhau; một số tự tổng hợp dữ liệu, số khác yêu cầu fields tên chính xác.

Ví dụ muốn vẽ quan hệ service:

```text
id     source     target          request_rate
e1     checkout   payment         120
e2     payment    payment-gateway 110
e3     checkout   inventory        75
```

Đây là **cấu trúc dữ liệu khái niệm**. Một plugin cụ thể có thể cần tên field `id`, `source`, `target`, hoặc mô hình nodes/edges khác. Không nên khẳng định bảng minh họa này là đầu vào có thể nạp trực tiếp cho mọi plugin.

### 5.1. Ví dụ lấy dữ liệu cạnh từ Prometheus

Giả sử instrumentation đo client calls theo nhãn `source_service` và `target_service`:

```promql
sum by (source_service, target_service) (
  rate(
    http_client_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Kết quả là **calls/s theo cặp service**, nếu metric và labels thực sự tồn tại. Để đưa vào plugin topology/flow có thể cần:

1. Giữ hai labels nguồn/đích.
2. Chuyển labels thành fields với transformation phù hợp.
3. Tạo ID cạnh ổn định, không chỉ dựa vào thứ tự hàng.
4. Đặt đơn vị requests/s cho trọng số, kiểm tra trường nào có thể là âm/0/missing.
5. Đọc đặc tả đầu vào của plugin đang chọn và đối chiếu với kết quả thực trong **Panel inspect**.

Không tự kết luận “số request riêng biệt” từ call rate khi một request có thể gọi nhiều downstream; flow diagram phản ánh **call traffic** chứ chưa chắc phản ánh số request người dùng.

### 5.2. Metrics và traces không mặc nhiên cùng độ chi tiết

Prometheus thường cung cấp số đo tổng hợp theo labels/time. Loki cung cấp log events/streams. Tempo cung cấp traces và spans; một trace tìm được không phải series ổn định đại diện toàn bộ traffic.

Nếu muốn sơ đồ dependencies từ traces, phải xác định **nguồn tạo service graph** hoặc dữ liệu quan hệ được cung cấp thật. Một số môi trường có pipeline sinh metrics/edges từ spans, nhưng **chỉ cài panel plugin không tự kích hoạt pipeline ấy**.

### 5.3. Nhìn kỹ transformations và phép ghép

- **Labels to fields:** giúp chuyển labels thành cột, nếu query còn giữ labels.
- **Organize fields:** đổi tên, sắp cột, ẩn field không cần thiết.
- **Join by field:** chỉ hợp lý khi có khóa chung và cùng ý nghĩa.
- **Reduce:** có thể mất chiều thời gian; cần chọn Last/Mean/Max đúng.
- **Add field from calculation:** tạo field dẫn xuất trong phạm vi dữ liệu tương thích.

Nếu một transformation loại mất `source` hoặc `target`, plugin có thể chỉ hiển thị đồ thị trống. Nếu Join dùng duy nhất `service` trong khi cần `service + environment`, sơ đồ có thể nối sai production với staging.

## 6. Tương thích theo phiên bản: kiểm tra trước khi đánh giá đẹp/xấu

Một panel plugin được viết cho một thế hệ Grafana không chắc chạy ổn ở bản Grafana hiện có. Khả năng tương thích phải được kiểm chứng trên **cấu hình thực tế**, không chỉ từ việc “cài được”.

### 6.1. Các phiên bản phải ghi vào phiếu đánh giá

| Thành phần | Ví dụ ghi nhận | Vì sao cần? |
| --- | --- | --- |
| **Grafana server** | Version và bản vá cụ thể của môi trường | Runtime và API mà plugin dựa vào |
| **Panel plugin** | ID, phiên bản, nguồn phát hành | Xác định đúng artifact cần đánh giá |
| **Data source plugin** | Prometheus/Loki/Tempo hoặc plugin khác, version nếu có | Đầu vào và query capabilities |
| **Deployment** | Self-hosted, managed/Cloud, container/Kubernetes | Quyền cài plugin và giới hạn môi trường |
| **Browser** | Các trình duyệt được hỗ trợ trong tổ chức | Kiểm tra rendering, font, WebGL/SVG nếu dùng |
| **Dashboard JSON schema** | File dashboard và các field plugin-specific | Rủi ro khi import/migrate |
| **Plugin runtime/API** | Khả năng tương thích theo tài liệu tác giả | Legacy API có thể bị loại bỏ |
| **License và kế hoạch phát hành** | License áp dụng, hỗ trợ thương mại nếu có | Điều kiện sử dụng và mức độ hỗ trợ |

Không tự đoán version compatibility từ tên plugin. Cần kiểm tra **metadata, compatibility range, release notes và bản demo trên Grafana version đích**. Điều kiện min version chỉ cho biết ngưỡng dự kiến; nó không bảo đảm mọi tương tác đã được kiểm thử với bộ data sources và dashboard của tổ chức.

### 6.2. Legacy plugins là dấu hiệu cần sàng lọc mạnh

Những plugin phụ thuộc API frontend đã cũ, framework legacy hoặc cơ chế cài đặt không còn được hỗ trợ có nguy cơ hỏng khi Grafana nâng cấp. Ví dụ một plugin được xây trên công nghệ AngularJS trong giai đoạn cũ là **dấu hiệu tương thích đáng kiểm tra kỹ**, đặc biệt nếu tổ chức chạy phiên bản Grafana mới.

Đánh giá theo thông tin cụ thể:

- Plugin có release mới tương thích version hiện tại/phiên bản đích không?
- Có migration guide và issue tương thích đang mở không?
- Tác giả có mô tả trạng thái deprecated hoặc end-of-life không?
- Có binary/package, frontend bundle và chữ ký phù hợp môi trường không?
- Các tùy chọn plugin đã lưu trong dashboard có được giữ sau upgrade không?

Một plugin “vẫn hiện hình ở máy người phát triển” chưa đạt chuẩn production nếu không chạy trong **staging giống môi trường triển khai**.

### 6.3. Signatures và chính sách cho phép cài plugin

Grafana có cơ chế **ký và xác minh plugin** để kiểm tra nguồn gốc/gói phát hành theo chính sách của nền tảng. Khi chọn plugin bên thứ ba:

1. Xác định plugin có được ký hợp lệ và được môi trường quản trị cho phép không.
2. Kiểm tra cách plugin được phân phối: catalog, package nội bộ, image build hoặc cơ chế có kiểm soát khác.
3. Không đề xuất **tắt kiểm tra chữ ký chỉ để làm PoC chạy nhanh** trên môi trường production.
4. Với plugin nội bộ, áp dụng quy trình ký/phân phối được tổ chức cho phép.
5. Nếu tổ chức dùng dịch vụ Grafana được quản lý, kiểm tra **danh sách plugin được phép** và khả năng cài từ đầu; không mặc định có quyền tự cài.

**Chữ ký không đồng nghĩa bảo đảm mã nguồn không có lỗ hổng.** Nó là một kiểm soát về provenance/tính toàn vẹn trong chuỗi cung ứng, cần kết hợp đánh giá bảo mật và chính sách cập nhật.

### 6.4. Version matrix cần thử

Tối thiểu lập một ma trận:

| Grafana | Plugin | Data source | Kết quả mong muốn |
| --- | --- | --- | --- |
| Version đang chạy | Version plugin dự kiến | Sources hiện tại | Mọi use case bắt buộc PASS |
| Version staging sắp nâng cấp | Cùng plugin | Sources dự kiến | Không lỗi panel/API |
| Version staging sắp nâng cấp | Plugin version mới (nếu có) | Sources dự kiến | Dashboard cũ migrate đúng |
| Version rollback được hỗ trợ | Version plugin rollback | Sources tương thích | Import dashboard chạy lại |

Không cần thử mọi tổ hợp giả định trên thế giới; cần thử các tổ hợp **mà tổ chức thực sự dùng và có kế hoạch triển khai**.

## 7. Bảo mật và quản trị: plugin là mã chạy trong môi trường dashboard

Một panel plugin không chỉ là hình ảnh tĩnh. Nó thường chạy frontend code, có thể tương tác với data frames, context dashboard, liên kết và các API được môi trường cung cấp.

### 7.1. Checklist bảo mật

- **Nguồn gốc:** người phát hành, repository/package chính thức, xác minh chữ ký và checksum theo quy trình.
- **Bảo trì bảo mật:** chính sách công bố lỗ hổng, cập nhật dependencies, thời gian phản hồi issue.
- **License và điều khoản:** quyền sử dụng thương mại, phân phối và hỗ trợ.
- **Quyền và dữ liệu:** plugin có đọc các fields nhạy cảm, gửi dữ liệu ra endpoint bên ngoài hoặc nhúng tài nguyên bên thứ ba không?
- **HTML/Markdown:** plugin có thể render nội dung không tin cậy như log message theo cách an toàn không?
- **Data links:** có kiểm soát đích, không đặt token/password trong URL không?
- **CSP, CORS và network:** có cần nới lỏng các kiểm soát browser/server đang được áp dụng không?
- **RBAC/tenant isolation:** người xem có thể đi từ dashboard đến dữ liệu họ không được phép xem không?
- **Auditability:** khi phát sinh vấn đề, có xác định được plugin version, cấu hình và cách khôi phục không?

Nếu plugin đòi hỏi hạ thấp chính sách bảo mật, thêm một proxy không được quản lý hoặc đưa dữ liệu production ra dịch vụ không được phê duyệt, đó có thể là **lý do loại trực tiếp** dù điểm chức năng rất cao.

### 7.2. Không nhầm filter với authorization

Dashboard variable `$environment` chỉ hỗ trợ chọn phạm vi truy vấn. Nó không bảo đảm viewer không thể truy vấn một môi trường khác nếu quyền ở backend không chặn. Tương tự, field override “ẩn” cột token không phải cơ chế bảo vệ dữ liệu: giá trị có thể vẫn đến trình duyệt.

Plugin mở rộng **phải tuân thủ quyền của Grafana và nguồn dữ liệu**, không dùng cách truy vấn ngoài hệ thống xác thực để “tránh lỗi 403”.

### 7.3. Tránh plugin tạo ra dữ liệu thứ cấp không kiểm soát

Ví dụ một panel cho phép xuất ảnh, tải JSON hay đẩy dữ liệu sang endpoint ngoài. Hãy xác định:

- Có dữ liệu cá nhân hoặc log nhạy cảm trong export không?
- Dữ liệu được lưu ở đâu, trong bao lâu?
- Ai có quyền tải, có audit trail hay không?
- Có truyền nguyên liệu truy vấn/trace IDs sang domain chưa được duyệt không?

Một tính năng “share dễ dàng” chỉ là lợi ích nếu nó phù hợp chính sách dữ liệu và quy trình ứng cứu.

## 8. Hiệu năng: đo trên kịch bản vận hành thực tế

Một plugin có thể hoạt động tốt với 10 nodes nhưng làm dashboard đứng khi có 1.000 nodes và nhiều lần refresh. Cần tách **chi phí lấy dữ liệu** khỏi **chi phí frontend render**.

```mermaid
flowchart LR
  A["Query ở Prometheus / Loki / Tempo"] --> B["Mạng và Grafana data source layer"]
  B --> C["Data frames + transformations"]
  C --> D["Panel plugin render"]
  D --> E["Browser: tương tác, hover, click, resize"]
```

### 8.1. Các phép đo tối thiểu trong PoC

| Chỉ số | Cách quan sát | Tại sao quan trọng? |
| --- | --- | --- |
| **Query latency** | Query inspector / thông tin source | Phân biệt truy vấn chậm với plugin chậm |
| **Thời gian tới khi panel hiển thị** | Quan sát tải dashboard/đo ở môi trường kiểm thử | Ảnh hưởng người trực ca mở dashboard |
| **Tốc độ tương tác** | Click/hover/zoom/lọc ở số node mục tiêu | Panel có hữu dụng khi điều tra không |
| **CPU/memory browser** | Công cụ chẩn đoán được phê duyệt | Tránh browser lag/crash |
| **Mức tăng tải khi refresh** | So sánh tần suất refresh và query volume | Tránh làm quá tải nguồn |
| **Kích thước dữ liệu** | Số frames, series, nodes/edges, rows | Nhìn rõ yếu tố gây nghẽn |
| **Khả năng ứng phó No data/error** | Thử query lỗi/timeout | Panel không để màn hình trắng không giải thích |
| **Khả năng resize và nhiều panels** | Mở dashboard giống production | Không chỉ đánh giá một panel toàn màn hình |

### 8.2. Phép thử theo các cấp dữ liệu

Một bộ tải thử **minh họa** có thể là:

| Cấp | Nodes | Edges | Refresh | Mục tiêu |
| --- | ---: | ---: | --- | --- |
| Nhỏ | 10 | 20 | 60 giây | Cấu hình và tooltip |
| Trung bình | 100 | 300 | 30 giây | Trực ca thường ngày |
| Lớn | 500 | 1.500 | 30 giây | Hành vi khi hệ thống mở rộng |

Đây chỉ là kịch bản test gợi ý; giới hạn thật phải do tổ chức xác định từ traffic, thiết bị, SLA nội bộ và chính sách truy vấn. Plugin đạt ở cấp nhỏ nhưng rớt cấp trung bình thì không nên được chấp nhận cho dashboard mà dự kiến phải vẽ 100 services.

### 8.3. Không đánh đổi ý nghĩa dữ liệu lấy tốc độ vô điều kiện

Giảm dữ liệu bằng cách chỉ lấy các edges có RPS cao nhất có thể giúp panel mượt, nhưng những edges có **lưu lượng nhỏ và lỗi nghiêm trọng** có thể bị ẩn. Cần chọn phép lọc theo câu hỏi vận hành và nêu rõ biểu đồ chỉ hiển thị `top-N` theo tiêu chí nào.

Nếu phải áp dụng downsampling/aggregation, kiểm tra tác động tới spike, trạng thái mất dữ liệu và khả năng mở đúng trace. **Tối ưu hóa không được âm thầm thay đổi định nghĩa của số đo.**

## 9. Mức độ trưởng thành và khả năng bảo trì của plugin

Đừng chỉ kiểm tra plugin có “tải xuống được” hay không. Hãy đánh giá **có ai chịu trách nhiệm khi nó ngừng chạy?**

### 9.1. Dấu hiệu duy trì tốt

- Có maintainer hoặc tổ chức phát hành xác định rõ ràng.
- Có tài liệu cài đặt, cấu hình, đầu vào data frame và ví dụ dùng.
- Có release notes, semantic changes/migration guide khi cần.
- Phản hồi issue có mức độ phù hợp với yêu cầu của đội.
- Có test/CI hoặc bằng chứng kiểm thử tương thích với các Grafana versions được hỗ trợ.
- Có chính sách báo cáo lỗ hổng và cập nhật dependency.
- Có license rõ ràng, phù hợp mục đích sử dụng.
- Có lộ trình phù hợp nếu Grafana thay đổi API hoặc mô hình plugin.

Những tiêu chí này không thể được thay bằng số sao GitHub hoặc lượng tải xuống. Mức sử dụng phổ biến là một dấu hiệu tham khảo; **chất lượng hỗ trợ trong môi trường của bạn** mới quyết định khả năng duy trì.

### 9.2. Những tín hiệu rủi ro

| Tín hiệu | Hệ quả có thể | Cách xử lý |
| --- | --- | --- |
| Lâu không phát hành, nhiều issue tương thích bỏ ngỏ | Rủi ro khi nâng cấp Grafana | PoC trên version đích, yêu cầu cam kết hỗ trợ hoặc loại |
| Phụ thuộc frontend API cũ | Panel hỏng khi platform đổi | Kiểm tra deprecation/migration |
| Thiếu tài liệu data format | Chi phí tích hợp và troubleshooting cao | Buộc tác giả cung cấp ví dụ, hoặc tự lập đặc tả có kiểm chứng |
| Không rõ license/provenance | Rủi ro pháp lý và supply chain | Chưa đưa production trước khi làm rõ |
| Chỉ một maintainer không có kế hoạch bàn giao | Bus factor thấp | Cân nhắc fork nội bộ với ownership hoặc chọn giải pháp khác |
| Cần cấu hình ngoài Grafana khó tự động hóa | Môi trường lệch nhau và khó rollback | Viết IaC/provisioning và diễn tập khôi phục |
| Plugin không render được khi source trả null | Rủi ro che mất gián đoạn telemetry | Test missing/error state, tạo fallback hoặc loại |
| Phụ thuộc external web service | Độ tin cậy và rủi ro dữ liệu tăng | Thẩm định endpoint, hợp đồng, retention, phương án offline |

### 9.3. Ai sẽ nhận ownership?

Một plugin production phải có:

- **Người sở hữu chức năng:** giải thích panel đáp ứng câu hỏi gì.
- **Người sở hữu kỹ thuật:** cài, upgrade, rollback, kiểm tra bảo mật.
- **Người sở hữu dữ liệu:** định nghĩa metrics/logs/traces và tính đúng của các fields.
- **Quy trình xử lý lỗi:** dashboard nào phụ thuộc plugin, ai nhận báo lỗi, cách chuyển sang visualization dự phòng.

Nếu câu trả lời cho “ai sẽ sửa khi dashboard không hiện?” là “chưa biết”, plugin chưa sẵn sàng cho production.

## 10. Total cost of ownership: plugin miễn phí vẫn có chi phí

**Giá tải/cài đặt bằng 0 không có nghĩa chi phí sở hữu bằng 0.** Đánh giá nên tính vòng đời mà tổ chức thực sự chịu trách nhiệm.

Một mô hình đơn giản:

\[
TCO = C_{\text{license}} + C_{\text{integration}} + C_{\text{testing}} + C_{\text{operations}} + C_{\text{upgrades}} + C_{\text{incidents}} + C_{\text{exit}}
\]

Trong đó:

- `C_license`: phí license/subscription/support, nếu có.
- `C_integration`: chuẩn hóa dữ liệu, transformations, thiết lập panel, data links.
- `C_testing`: test tính đúng, hiệu năng, bảo mật, accessibility và compatibility.
- `C_operations`: kiểm soát config, giám sát, hỗ trợ, triage.
- `C_upgrades`: kiểm tra sau cập nhật Grafana/plugin/data source, sửa breaking changes.
- `C_incidents`: thời gian khôi phục khi plugin gây lỗi/không hiển thị.
- `C_exit`: di chuyển dashboard và dữ liệu hiển thị sang giải pháp khác khi ngừng dùng.

### 10.1. Ví dụ minh họa chi phí một năm

Giả sử đơn giá nội bộ để quy đổi công sức là **50 USD/giờ** (giả định đào tạo, không phải mức phí thị trường). Chưa tính license, hạ tầng hoặc chi phí dữ liệu.

| Khoản | Dùng panel tích hợp | Dùng panel bên thứ ba |
| --- | ---: | ---: |
| Tích hợp ban đầu | 4 giờ | 12 giờ |
| Kiểm thử ban đầu | 0 giờ bổ sung | 8 giờ |
| Duy trì định kỳ | 1 giờ/tháng × 12 = 12 giờ | 4 giờ/tháng × 12 = 48 giờ |
| Dự phòng xử lý lỗi/nâng cấp | 1 giờ | 6 giờ |
| **Tổng công sức/năm** | **17 giờ** | **74 giờ** |
| **Chi phí công sức/năm** | **850 USD** | **3.700 USD** |

Tất cả số liệu trên **chỉ để minh họa cách tính**, không phải benchmark thực tế hay giá sản phẩm. Kịch bản production có thể khác rất lớn: giải pháp built-in cũng có chi phí, plugin thương mại có thể giảm giờ bảo trì nếu được hỗ trợ tốt, và plugin tùy biến có thể đem lại giá trị vượt xa chi phí.

Khi ra quyết định, hãy ước tính thêm **chi phí cơ hội**: nếu panel rút ngắn thời gian điều tra một sự cố từ 30 phút xuống 5 phút, lợi ích đó phải được đo ở những ca sự cố đủ đại diện, không chỉ từ một demo thành công.

### 10.2. Lợi ích cũng cần lượng hóa

| Lợi ích kỳ vọng | Cách đo phù hợp |
| --- | --- |
| Giảm thời gian drilldown | Thời gian từ panel bất thường tới log/trace liên quan |
| Giảm lỗi chọn môi trường | Số lần link mở sai service/environment/time range |
| Phát hiện nhanh dependency lỗi | Tỷ lệ ca trực xác định đúng service/edge bị ảnh hưởng |
| Rút ngắn onboarding | Thời gian người mới đọc được dashboard và giải thích số liệu |
| Giảm số panel/tab phải mở | Số bước thao tác trong một kịch bản điều tra |
| Tăng ổn định vận hành | Số lỗi plugin và thời gian phục hồi sau upgrade |

Không đánh giá lợi ích chỉ bằng số lượng nodes hiển thị hay màu sắc phong phú. **Giảm thời gian và sai sót trong quyết định vận hành** mới là tiêu chí có giá trị.

## 11. Chọn bằng hai tầng: điều kiện bắt buộc và ma trận chấm điểm

Một ma trận chấm điểm tốt phải có **cửa loại trực tiếp** trước. Không nên cho plugin có rủi ro dữ liệu không thể chấp nhận “thắng” chỉ vì giao diện đẹp.

### 11.1. Tầng 1 — điều kiện bắt buộc

Một phương án phải đạt:

1. Có thể cài đặt/sử dụng hợp pháp trong mô hình triển khai và chính sách tổ chức.
2. Tương thích hoặc có kế hoạch tương thích đáng tin với **Grafana version hiện tại và version sắp nâng cấp**.
3. Không yêu cầu vô hiệu hóa kiểm soát chữ ký/bảo mật trái chính sách.
4. Không làm lộ dữ liệu nhạy cảm; tuân thủ quyền viewer và dữ liệu theo tenant.
5. Có dữ liệu thật và hình dạng frame cần thiết để tạo biểu đồ đúng.
6. Không gây hành vi âm thầm biến **No data** thành “Healthy”.
7. Có ownership, khả năng rollback hoặc phương án thay thế.

Nếu **không đạt một điều kiện bắt buộc**, phương án không đủ điều kiện triển khai production dù điểm ở tầng 2 cao.

### 11.2. Tầng 2 — chấm điểm có trọng số

Sau khi qua tầng 1, chấm mỗi tiêu chí từ **1 (rất yếu) đến 5 (rất tốt)**:

| Tiêu chí | Trọng số | Điều đánh giá |
| --- | ---: | --- |
| Phù hợp tính năng và dữ liệu | 25% | Có giải quyết chính xác workflow và kiểu frame? |
| Tương thích version | 20% | Có chạy ổn bản hiện tại, sắp upgrade và data sources? |
| Bảo mật và quản trị | 15% | Provenance, quyền, license, dữ liệu nhạy cảm? |
| Hiệu năng và trải nghiệm | 10% | Render, tương tác, khối dữ liệu, accessibility? |
| Bảo trì và ownership | 15% | Release cadence, tests, tài liệu, người phụ trách? |
| Khả năng thay thế/portability | 10% | Export, fallback, ít lock-in, phục hồi khi gỡ plugin? |
| Chi phí sở hữu | 5% | TCO thực tế theo vòng đời? |
| **Tổng** | **100%** | |

Công thức:

\[
\text{Điểm tổng}/5 = \sum_i \frac{w_i \times s_i}{100}
\]

Với `w_i` là trọng số phần trăm và `s_i` là điểm 1–5. Kết quả càng lớn càng phù hợp **sau khi phương án đã qua điều kiện bắt buộc**.

### 11.3. Ví dụ chấm ba phương án

Giả sử chỉ là PoC chưa có dữ liệu xác nhận ngoài môi trường lab, nhóm chấm như sau:

| Tiêu chí (trọng số) | Native visualization | Panel bên thứ ba | Panel tự phát triển |
| --- | ---: | ---: | ---: |
| Chức năng (25%) | 4 | 5 | 5 |
| Version (20%) | 5 | 3 | 2 |
| Bảo mật (15%) | 5 | 3 | 2 |
| Hiệu năng (10%) | 5 | 4 | 3 |
| Bảo trì (15%) | 5 | 2 | 1 |
| Portability (10%) | 5 | 2 | 1 |
| Chi phí (5%) | 5 | 3 | 1 |
| **Điểm có trọng số / 5** | **4,75** | **3,35** | **2,55** |

Đây là **điểm giả định để học phương pháp**, không phải đánh giá bất kỳ plugin cụ thể nào. Trong tình huống này, native visualization là phương án ưu tiên **nếu nó thật sự đáp ứng các yêu cầu bắt buộc**.

Nếu native visualization **không có tính năng bắt buộc** như thao tác đồ thị đặc biệt mà workaround không chấp nhận được, nó **bị loại ở tầng 1**, không được dùng điểm 4,75 để tuyên bố là lựa chọn tốt nhất.

### 11.4. Nhạy cảm với trọng số

Nhóm SRE có thể ưu tiên an toàn và maintenance; nhóm phân tích địa lý có thể ưu tiên tương tác map; tổ chức bị giới hạn Cloud plugin list có rào cản khác self-hosted. Vì vậy:

- **Công bố trọng số trước khi xem kết quả** để tránh thao túng quyết định.
- Ghi bằng chứng cho từng điểm, không chấm theo cảm giác.
- Nếu hai phương án điểm sát nhau, làm PoC theo những tiêu chí còn bất định thay vì tranh luận bằng ý kiến.
- Làm rõ **bắt buộc** và **tùy chọn** để các tính năng đẹp không che một thiếu sót nghiêm trọng.

## 12. Quy trình PoC: thử đúng dữ liệu và đúng phiên bản

**PoC không phải “cài xong thấy có hình”.** Nó là thử nghiệm nhỏ, có tiêu chí thành công/thất bại rõ.

### 12.1. Chuẩn bị trước PoC

Ghi lại:

- **Use case:** ai dùng panel, trong ca trực nào, cần ra quyết định gì?
- **Grafana runtime:** version, deployment mode, auth và plugin policy.
- **Plugin:** ID, source, version, license, docs, signer, release notes.
- **Data source:** Prometheus/Loki/Tempo, UID, quyền, khoảng dữ liệu thử.
- **Dataset:** một trường hợp bình thường, một trường hợp lỗi, một trường hợp thiếu dữ liệu.
- **Baseline:** nếu không dùng plugin, phải làm bao nhiêu bước với các panel tích hợp?
- **Ngưỡng chấp nhận:** giá trị cụ thể cho chức năng, hiệu năng và độ tin cậy.

Không thử plugin chưa thẩm định trực tiếp bằng quyền quản trị production. Dùng **staging hoặc môi trường kiểm thử được phê duyệt**, dữ liệu giả lập hoặc dữ liệu đã xử lý phù hợp chính sách.

### 12.2. Bộ ca kiểm thử đề xuất

| Nhóm | Ca kiểm thử | PASS khi |
| --- | --- | --- |
| **Functional** | Có 3 services và 2–3 edges | Hiển thị đúng mọi node/edge, tên và đơn vị |
| **Labels** | Hai environments cùng tên service | Không nối sai prod và staging |
| **Missing data** | Một cạnh không có mẫu | Không tự hiển thị như kết nối khỏe |
| **Magnitude** | Edge có RPS = 0, 5, 500 | Trọng số và tooltip đúng đơn vị |
| **Drilldown** | Click hai edges khác nhau | Đích có source/target/time range phù hợp từng edge |
| **Traces** | Log có `trace_id` | Mở đúng Tempo trace nếu dữ liệu có |
| **Access** | Viewer chỉ được phép xem một tenant | Không bị vượt quyền khi nhấn link |
| **Performance** | Tải tới kích thước mục tiêu | Đáp ứng ngân sách thời gian/memory của nhóm |
| **Compatibility** | Import dashboard ở version đích | Không mất config hoặc hiển thị trắng |
| **Rollback** | Bỏ plugin khỏi staging và dùng fallback | Dashboard quan trọng vẫn phục vụ trực ca |

### 12.3. So sánh với baseline

Chạy cùng một kịch bản:

> “Tìm dịch vụ downstream làm checkout tăng 5xx trong khoảng 14:00–14:20, rồi mở log và trace liên quan.”

Đo hai đường đi:

- **A:** Time series + Table + Explore với data links hiện có.
- **B:** Panel topology/flow mở rộng + drilldown.

Đánh giá **thời gian giải quyết, số lần nhấp, số lỗi ngữ cảnh và khả năng người mới hiểu**. Nếu B không nhanh hơn A hoặc không bổ sung bằng chứng đáng tin, lý do dùng thêm plugin yếu đi đáng kể.

### 12.4. Chốt quyết định PoC

PoC cần báo cáo **PASS / FAIL / N/A** cho từng yêu cầu, các giới hạn đã biết, plugin version, ngày thử, môi trường và người chịu trách nhiệm. Một lỗi quyền hoặc mismatch time range không được che bằng screenshot biểu đồ đẹp.

## 13. Triển khai, cấu hình và vòng đời nâng cấp

Khi đã chọn plugin, hãy quản lý nó như một **dependency của dashboard production**.

### 13.1. Những thành phần phải được quản lý phiên bản

| Thành phần | Nơi quản lý gợi ý | Mục đích |
| --- | --- | --- |
| Grafana server/image | IaC hoặc deployment config | Giữ runtime có thể tái tạo |
| Plugin artifact/version | Image build, catalog hoặc quy trình cài có kiểm soát | Tránh mỗi node chạy bản khác |
| Plugin configuration | Cơ chế cấu hình/provisioning mà plugin và Grafana hỗ trợ | Phục hồi môi trường |
| Dashboard JSON | Git/version control và dashboard provisioning | Giữ panel type, options, targets |
| Data sources/UIDs | Provisioning hoặc quản trị cấu hình nguồn | Tránh link vào nhầm nguồn |
| Variables, data links | Dashboard JSON/cấu hình liên quan | Giữ ngữ cảnh khi drilldown |
| Hướng dẫn rollback | Runbook vận hành | Khôi phục khi upgrade hỏng |

Không phải mọi plugin đều hỗ trợ cùng **cách provisioning** hoặc có thể xuất nhập toàn bộ cấu hình chỉ bằng dashboard JSON. Cần kiểm tra **tài liệu plugin và môi trường**. Nếu một plugin phải tạo một tài nguyên riêng ngoài dashboard, tài nguyên đó cũng phải có ownership và backup phù hợp.

### 13.2. Dashboard JSON tham chiếu plugin type

Một dashboard thường lưu thông tin loại visualization và các options riêng của plugin. Khi mở dashboard trên môi trường **không cài plugin**, người xem có thể thấy visualization unavailable/unknown hoặc panel không render được theo cơ chế của phiên bản.

Vì vậy, **export dashboard JSON không kèm plugin artifact** thì chưa phải gói khôi phục hoàn chỉnh. Cần có bảng phụ thuộc: dashboard nào dùng plugin nào, version nào, data source nào.

### 13.3. Quy trình nâng cấp an toàn

1. **Inventory:** liệt kê dashboards đang dùng plugin và các phiên bản liên quan.
2. **Release review:** đọc release notes của Grafana/plugin/data sources và xem API changes.
3. **Staging:** dựng tổ hợp version đích.
4. **Regression tests:** query đúng, null/No data, mappings, links, browsers, hiệu năng.
5. **Security review:** kiểm tra gói cập nhật, phụ thuộc và quyền.
6. **Deployment:** theo quy trình thay đổi được phê duyệt, có người giám sát.
7. **Post-deploy validation:** mở các dashboard quan trọng bằng quyền viewer, kiểm tra những trường hợp mẫu.
8. **Rollback nếu thất bại:** khôi phục tổ hợp Grafana/plugin/dashboard tương thích đã chuẩn bị.

**Không chỉ rollback file dashboard** nếu nguyên nhân là runtime hoặc plugin package; các phiên bản phải được khôi phục như một **tổ hợp tương thích**.

### 13.4. Kế hoạch khi plugin bị bỏ bảo trì

Một plugin không được cập nhật là dependency cần đánh giá định kỳ:

- Có thể chuyển về **native panel** mà không mất tác vụ quan trọng không?
- Có thể thay bằng plugin được duy trì tốt hơn?
- Có cần fork nội bộ, và đội nào đủ năng lực nhận ownership?
- Có thể lưu cấu trúc dữ liệu trung gian để tránh phụ thuộc schema độc quyền không?
- Người trực ca có tài liệu đường đi thay thế trong Explore không?

Lập **exit plan trước khi phụ thuộc sâu** thường rẻ hơn xử lý sau khi một Grafana upgrade làm panel ngừng hoạt động.

## 14. Ba tình huống lựa chọn thực tế

### 14.1. Tình huống A — Heatmap phân bố độ trễ

**Mục tiêu:** thấy phân bố thời lượng request theo bucket và thời gian, tìm sự thay đổi đuôi phân bố.

**Ứng viên:** Heatmap tích hợp của phiên bản Grafana đang chạy, hoặc plugin biểu đồ phân bố chuyên biệt.

**Dữ liệu:** một nguồn histogram có cấu trúc phù hợp, ví dụ buckets của Prometheus; với classic histogram, cần hiểu `le` là giới hạn bucket tích lũy.

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Chỉ vì plugin hiển thị nhiều màu không có nghĩa bucket input đã đúng. Cần xác định **format mà panel Heatmap yêu cầu**, cách biến cumulative buckets thành dữ liệu phù hợp, đơn vị seconds và giá trị mỗi bucket theo query/transformations. Nếu built-in đáp ứng, cài thêm panel chỉ để thay bảng màu thường không đáng tăng dependency.

**Quyết định gợi ý:** thử panel tích hợp trước; chỉ cân nhắc plugin nếu có **yêu cầu tương tác/encoding quan trọng** mà built-in không đáp ứng và PoC xác nhận.

### 14.2. Tình huống B — Sơ đồ luồng checkout → payment

**Mục tiêu:** thấy dependencies và click một đường nối để điều tra HTTP 5xx/latency.

**Ứng viên:** Node graph tích hợp, plugin Sankey/topology bên thứ ba, hoặc sơ đồ được tạo trong workflow riêng.

**Dữ liệu tối thiểu:** nodes/edges có ID ổn định, service nguồn/đích, số đo và nhãn môi trường. Nếu nguồn metrics không lưu các quan hệ này, cần **instrumentation/service graph pipeline** trước khi chọn renderer.

**Tiêu chí quyết định:**

- Native Node graph có đủ cách bố trí/tooltip/click không?
- Plugin mới có hỗ trợ filter, edge labels, grouping hoặc layout thiết yếu không?
- Data frame chuyển đổi có ổn định qua Grafana upgrades không?
- Link tới Loki/Tempo có truyền đúng service/time/trace không?
- Sơ đồ có legible khi số edges tăng gấp 10 không?

Nếu chỉ muốn kiểm tra trạng thái dependency, có thể dùng **Table + data links + Time series** với chi phí thấp hơn. Plugin có ý nghĩa nếu thực sự giảm thời gian nhận diện đường ảnh hưởng trong các ca sự cố.

### 14.3. Tình huống C — Xem traces và profiles

**Mục tiêu:** xác định span chậm nhất trong một trace hoặc điểm nóng CPU từ profiler.

Cần phân biệt:

- **Trace waterfall** cho **một trace cụ thể** từ Tempo, có mốc bắt đầu và độ dài spans.
- **Flame graph** cho dữ liệu **cấu trúc stack/profile** khi nguồn và Grafana hỗ trợ.
- **Time series** cho latency metrics tổng hợp qua nhiều requests.

Một plugin vẽ Flame graph không tự biến một danh sách log lines hoặc một số p95 thành dữ liệu stack. Nếu nguồn chưa cung cấp profile đúng dạng, phải giải bài toán **thu thập và chuyển đổi dữ liệu** trước.

**Quyết định gợi ý:** dùng trải nghiệm trace/profiling có sẵn và được hỗ trợ trong deployment trước; chỉ thêm plugin khi đã kiểm tra đầu vào và có yêu cầu phân tích đặc thù.

## 15. Điều tra khi panel mở rộng lỗi: tìm đúng tầng

Một panel trống có thể do **dữ liệu**, **cấu hình** hoặc **plugin runtime**. Kiểm tra theo thứ tự, tránh kết luận “plugin hỏng” quá sớm.

### 15.1. Quy trình kiểm tra

1. **Xác minh nguồn:** chạy query trong Explore. Có dữ liệu với đúng data source, time range và labels không?
2. **Xác minh data frame:** dùng Panel inspect/Table view nếu có; field names/types/labels có giống schema plugin đòi hỏi không?
3. **Xác minh transformations:** có bước nào đổi tên/mất ID source/target, hoặc join tạo các hàng không đúng?
4. **Xác minh options:** data links, field mappings, units và plugin-specific options có được lưu và đọc đúng?
5. **Xác minh version:** plugin ID/version có cài và được cho phép? Grafana version/API có tương thích?
6. **Xác minh browser/runtime:** có lỗi render, assets hoặc CSP/chính sách tải tài nguyên không?
7. **Xác minh quyền:** viewer/editor có khác nhau về data source, folder hay tenant không?
8. **Đối chiếu baseline:** cùng data frame dùng Table/Time series có xuất hiện không?
9. **Đối chiếu staging:** lỗi có mới xuất hiện sau một bản nâng cấp không?
10. **Dùng fallback:** với dashboard trực ca, chuyển sang các panel chuẩn nếu plugin chưa được khắc phục.

### 15.2. Bảng xử lý nhanh

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Không thấy panel type | Plugin chưa cài/không được cho phép hoặc sai runtime | Kiểm tra inventory, signature, môi trường cài |
| Panel mở nhưng trống | Query không có dữ liệu hoặc frame không đúng schema | Explore, inspect fields, sửa transformations |
| Có node nhưng không có edge | Thiếu source/target, ID không ổn định, fields đổi tên | Kiểm tra frame chuẩn đầu vào |
| Link edge mở sai service | Lấy nhãn từ field khác hàng hoặc hardcode target | Test hai edges khác nhau và URL thực tế |
| Metric hiển thị sai đơn vị | Plugin không dùng field config hoặc query trả scale khác | So raw value với tooltip/unit |
| No data bị tô thành OK | Plugin/value mappings xử lý null sai | Bỏ default an toàn giả, giữ Unknown |
| UI rất chậm khi nhiều nodes | Layout/render O(n²) hoặc số edges quá cao | Đo frame/query/render, group/limit có giải thích |
| Sau upgrade không render | Breaking change API hoặc plugin version cũ | Staging regression, upgrade tương thích hoặc rollback |
| Dashboard import sang môi trường mới báo plugin missing | Chưa cài plugin đúng type/version | Bổ sung dependency hoặc dùng fallback |
| Viewer thấy 403 trong khi editor OK | Quyền data source/tenant hoặc link khác | Sửa quyền ở nguồn theo chính sách, không nhúng token |
| Text/log gây lỗi render | Payload không tin cậy hoặc field sai kiểu | Kiểm tra sanitization và loại cell phù hợp |
| PoC chạy nhưng deploy lại mất config | Plugin options không được quản lý bền vững | Đưa cấu hình vào hệ thống quản lý được hỗ trợ |
| License thay đổi gây hạn chế chức năng | Điều khoản hoặc phiên bản plugin khác | Đánh giá license trước khi nâng cấp |
| Mở plugin không rõ nguồn sau restore | Artifact không được pin, dashboard chỉ lưu type | Quản lý package/version/signature theo inventory |

## 16. Bài thực hành: đánh giá một panel topology cho checkout

**Bối cảnh giả định:** Tổ chức dùng Grafana với Prometheus, Loki và Tempo. Đội vận hành muốn thay một phần dashboard metrics bằng **sơ đồ phụ thuộc** để điều tra lỗi checkout nhanh hơn.

**Yêu cầu bài thực hành:** đánh giá một **phương án native** và một **phương án panel mở rộng** (chỉ khi môi trường cho phép), lập ma trận quyết định và kế hoạch rollback. Không bắt buộc cài một plugin chưa được phê duyệt. Nếu môi trường không cho phép plugin bên thứ ba, dùng tài liệu/bản demo được cung cấp và ghi **N/A cho phép thử không thể thực hiện**, không giả vờ đã test runtime.

### Bước 1 — Xác định câu hỏi và baseline

Ghi câu hỏi: “Khi 5xx của checkout tăng, dependency nào có vấn đề và có thể mở log/trace liên quan trong bao nhiêu bước?”

Đo đường đi baseline: Time series error rate → chọn service/time → Loki Explore → log có trace ID → Tempo. Ghi số bước và lỗi ngữ cảnh có thể gặp. Không cần đo trên sự cố thật; dùng dataset lab được phép.

### Bước 2 — Chụp ảnh môi trường bằng **thông tin cấu hình**, không chụp dữ liệu nhạy cảm

Ghi:

| Trường | Giá trị của lab |
| --- | --- |
| Grafana version/deployment | … |
| Candidate native visualization | … |
| Candidate plugin ID/version/source | … |
| Plugin signature/trust policy | … |
| License và owner | … |
| Data source UID/types | … |
| Browser và hạn mức hiệu năng | … |
| Dashboard UID và time range | … |

Không ghi token, password hoặc credentials trong phiếu đánh giá.

### Bước 3 — Kiểm tra hình dạng dữ liệu

Thử PromQL `http_client_requests_total` ở mục 5.1 nếu metric có thật; nếu không, dùng một metric edges phù hợp của môi trường. Đối chiếu:

- Có label nguồn và đích?
- Có đủ nodes/edges?
- Có thời gian, requests/s, labels môi trường phù hợp?
- Có series trùng nhau gây double-count?
- Có missing edge hoặc target không xuất hiện?

Nếu không có dữ liệu quan hệ, **chưa thể chấm khả năng vẽ đúng thực tế**; ghi thiếu instrumentation là blocker của use case, không cài plugin để chữa.

### Bước 4 — Kiểm thử phương án native

Dùng visualization có sẵn thích hợp trong bản Grafana. Thử transform dữ liệu theo schema đầu vào mà chính visualization yêu cầu, cấu hình labels và data links, kiểm tra một path checkout → payment.

Ghi điểm chức năng và hạn chế thật: có thể bố cục chưa đạt mong muốn, nhưng nếu đã hỗ trợ drilldown đúng thì đó là phương án có ít dependency mới.

### Bước 5 — Kiểm thử panel mở rộng được phê duyệt

Chỉ thực hiện khi plugin được tổ chức cho phép và môi trường kiểm thử đủ an toàn.

1. Xác minh source/version/signature/license.
2. Cài theo quy trình staging được phê duyệt.
3. Dùng đúng dataset như phương án native.
4. Kiểm tra null/No data, hover, edge selection, links.
5. Đo thời gian render và tương tác ở 10/100/500 nodes nếu dataset/bộ test cho phép.
6. Kiểm tra hành vi sau save/reload, import/export và trên version Grafana đích.
7. Ghi lại các phụ thuộc ngoài và tài liệu vận hành cần viết thêm.

### Bước 6 — Chấm điều kiện bắt buộc và điểm có trọng số

Áp dụng bảng mục 11. **Không chấm điểm để hợp thức hóa phương án không qua security/version gate**. Với mỗi điểm khác 5, ghi lý do và bằng chứng (screenshot không nhạy cảm, kết quả kiểm thử, release notes được kiểm chứng trong quy trình đánh giá).

### Bước 7 — Lập kế hoạch triển khai và fallback

Nếu plugin vượt qua PoC:

- Pin version Grafana/plugin/dashboard/config.
- Có dashboard fallback bằng Table/Time series/Explore.
- Test viewer permissions, null/error và link trên staging.
- Chỉ rõ owner, cách phát hiện plugin lỗi và quy trình rollback.
- Ghi kế hoạch review compatibility trước mỗi Grafana upgrade.

Nếu plugin không đạt, ghi **quyết định không triển khai**, phương án native còn lại và yêu cầu có thể xem lại sau.

### Bước 8 — Mẫu báo cáo quyết định

```text
Use case: Điều tra phụ thuộc checkout -> payment
Environment: [Grafana version / deployment]
Data sources: [Prometheus/Loki/Tempo đúng môi trường]
Native candidate: [tên + capabilities đã kiểm chứng]
Plugin candidate: [ID/version/source/license hoặc N/A]

Hard gates:
- Data frame correctness: PASS / FAIL
- Version compatibility: PASS / FAIL / NOT TESTED
- Signature/security: PASS / FAIL
- Permissions and tenant isolation: PASS / FAIL
- Missing-data behavior: PASS / FAIL
- Owner and rollback: PASS / FAIL

Weighted scoring: [bảng điểm + bằng chứng]
PoC observations: [query, time, links, performance]
TCO estimate: [assumptions + review period]

Decision: NATIVE / THIRD-PARTY / CUSTOM / DEFER
Reasons: [khả năng đạt yêu cầu + trade-offs]
Owner: [nhóm]
Fallback: [cách mở metrics/logs/traces khi panel lỗi]
Revisit when: [version upgrade / thay đổi use case / data source]
```

**Tiêu chí hoàn thành:** quyết định có lý do, bằng chứng và khả năng lặp lại; không cần chọn plugin mới để được coi là thành công.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Một plugin miễn phí, có bản demo đẹp, nhưng không có maintainer và không chứng minh được tương thích với Grafana version đích. Có nên chấm 5/5 rồi đưa production không?

*Trả lời:* Không. Cần qua điều kiện bắt buộc về version, security và ownership. Giá license 0 không loại bỏ maintenance/incident risk.

**Câu 2.** Dashboard JSON import được nhưng hiển thị “plugin not found”. File JSON đã đủ để khôi phục dashboard chưa?

*Trả lời:* Chưa. Dashboard tham chiếu loại plugin; cần plugin package/version tương thích hoặc fallback, cùng data sources và các cấu hình liên quan.

**Câu 3.** Plugin vẽ các edges checkout → payment từ một metric chỉ có tổng RPS của checkout, không có nhãn target. Có thể khẳng định cấu trúc đúng không?

*Trả lời:* Không. Thiếu dữ liệu quan hệ. Cần nguồn thật của các edges, như client calls hoặc service-graph metrics được instrument phù hợp.

**Câu 4.** Một panel có chức năng copy link trực tiếp sang Loki nhưng liên kết bỏ mất time shift của panel. Đạt yêu cầu drilldown chưa?

*Trả lời:* Chưa. Đích có thể mở sai thời kỳ. Cần kiểm tra thời gian hiệu lực của dữ liệu và các tham số được truyền.

**Câu 5.** Một plugin có điểm tính năng 5/5 nhưng yêu cầu nới lỏng kiểm soát chữ ký trái chính sách. Ma trận điểm có thể giúp chấp nhận rủi ro đó không?

*Trả lời:* Không. Đây là điều kiện loại trực tiếp; phải có cách tuân thủ chính sách hoặc chọn phương án khác.

**Câu 6.** Tại sao cần so sánh một panel mở rộng với trải nghiệm native + Explore?

*Trả lời:* Để chứng minh plugin tạo giá trị thực cho workflow điều tra, thay vì chỉ đổi hình thức hiển thị và bổ sung dependency.

**Câu 7.** Nếu plugin đang hiển thị 500 nodes rất chậm, chỉ cần giảm dữ liệu còn 20 edges lớn nhất là đủ?

*Trả lời:* Chưa chắc. Cần đo nút thắt ở query/transform/render, nêu rõ tiêu chí lọc và xem các edges ít traffic nhưng có lỗi nghiêm trọng có bị ẩn hay không.

**Câu 8.** Ai phải chịu trách nhiệm về sự đúng đắn của tỷ lệ lỗi được plugin vẽ?

*Trả lời:* Đội sở hữu dữ liệu/metric/query phải xác minh phép đo; đội sở hữu plugin phải bảo đảm không hiển thị sai giá trị/đơn vị. Sự đúng đắn là trách nhiệm phối hợp, không tự động được bảo đảm bởi plugin.

## 18. Checklist trước khi phê duyệt panel mở rộng

Dùng danh sách sau ở buổi review kỹ thuật:

1. **Nhu cầu:** plugin giải quyết một tác vụ không đạt được hợp lý bằng panel tích hợp?
2. **Data model:** input fields/labels/timestamps có tồn tại thật và đúng schema?
3. **Ngữ nghĩa:** unit, aggregation, null/No data, 0 và errors không bị đổi nghĩa?
4. **Tương thích:** Grafana/plugin/data source versions hiện tại và sắp nâng cấp đã thử?
5. **Provenance:** package có nguồn, version, signature theo chính sách?
6. **License:** dùng và phân phối có phù hợp điều khoản?
7. **Bảo mật:** không gửi thông tin nhạy cảm ra ngoài, không cần bypass authentication?
8. **Permissions:** viewer access và tenant isolation đã thử?
9. **Drilldown:** nhấn hai objects khác nhau mở đúng service/time/trace?
10. **Usability:** panel đọc được trong ca trực, không chỉ trong demo với vài nodes?
11. **Accessibility:** có nhãn, tooltip, ký hiệu rõ, không chỉ phân biệt bằng màu?
12. **Hiệu năng:** đã đo query, transform và browser render ở kích thước thực?
13. **Refresh:** có chịu được cadence dashboard dự kiến mà không quá tải nguồn?
14. **Bảo trì:** có owner và lịch kiểm tra release/issue/security?
15. **TCO:** tính cả integration, regression tests, upgrades, incidents và exit?
16. **Phân phối:** package/version được quản lý nhất quán giữa các instance?
17. **Provisioning:** dashboard, data source và plugin config có phục hồi được?
18. **Rollback:** đã diễn tập phương án khôi phục hoặc fallback dashboard?
19. **Bằng chứng:** có phiếu PoC PASS/FAIL/N/A, không chỉ ảnh chụp?
20. **Quyết định:** lý do chọn hoặc không chọn đã được ghi rõ, có thời điểm xem lại?

## 19. Tổng kết

**Panel mở rộng** mang lại giá trị khi nó bổ sung một cách **nhìn và tương tác với dữ liệu** mà visualization tích hợp không giải quyết đủ tốt. Nhưng sự lựa chọn phải bắt đầu từ **câu hỏi vận hành và dữ liệu hiện có**, sau đó qua các tiêu chí bắt buộc về **tương thích phiên bản, bảo mật, quyền và ownership**, rồi mới so sánh lợi ích, hiệu năng và tổng chi phí bảo trì.

Cách làm phù hợp là **native-first, evidence-first, maintainability-aware**: thử các panel chuẩn, transformations và Explore trước; chỉ chọn plugin bên thứ ba hoặc panel tự phát triển khi có yêu cầu được kiểm chứng; luôn thử bằng data frames thật, null/error states, nhiều đối tượng và phiên bản Grafana sẽ chạy trong production. Cuối cùng, chuẩn bị inventory, provisioning, kế hoạch nâng cấp và phương án rollback để dashboard vẫn giúp người trực ca đi từ **metrics tới logs và traces**, ngay cả khi một dependency giao diện không còn hoạt động.
