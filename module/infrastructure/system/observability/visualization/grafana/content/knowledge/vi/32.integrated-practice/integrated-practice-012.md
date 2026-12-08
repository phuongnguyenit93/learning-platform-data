# Kiểm thử quyền xem, liên kết, hiệu năng và khả năng đọc

Một dashboard Grafana chỉ sẵn sàng cho ca trực khi bốn câu hỏi đều có câu trả lời rõ ràng: **đúng người có xem được không, liên kết có giữ đúng ngữ cảnh không, dashboard có phản hồi đủ nhanh không, và người trực có đọc đúng điều đang xảy ra không?** Một dashboard tải nhanh nhưng Viewer bị 403 vẫn không dùng được. Một dashboard đủ quyền nhưng data link mở sai service có thể dẫn tới quyết định sai. Một biểu đồ nhiều màu nhưng không có đơn vị, chú giải hoặc cách biểu diễn No data rõ ràng cũng không giúp người trực xử lý sự cố.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Bài này ghép các năng lực đó thành một quy trình kiểm thử trước khi bàn giao dashboard cho nhóm vận hành.

> **Mục tiêu thực tế:** một người dùng đúng vai trò có thể mở dashboard, chọn đúng service và time range, đi từ metric sang log/trace, đọc đúng trạng thái, và hoàn thành tác vụ trong thời gian chấp nhận được.

## 1. Mục tiêu học tập

Sau bài thực hành, người học có thể:

1. Thiết kế ma trận người dùng/nhóm/role và xác minh quyền xem dashboard.
2. Phân biệt quyền trên organization, folder, dashboard và datasource.
3. Kiểm tra Viewer, Editor và các quyền bổ sung theo edition/configuration.
4. Xác minh dashboard link, panel link, data link và Explore link.
5. Giữ đúng service, environment, variable values, organization và time range khi drill-down.
6. Kiểm tra link khi biến có một giá trị, nhiều giá trị, All hoặc giá trị đặc biệt.
7. Đo thời gian mở dashboard, query duration, response size và thời gian render.
8. Đánh giá ảnh hưởng của panel count, refresh interval, cardinality và concurrent viewers.
9. Kiểm tra readability của title, units, legends, thresholds, colors, tables và empty states.
10. Đánh giá dashboard trên các viewport và vai trò người dùng khác nhau.
11. Phân biệt lỗi permission, lỗi query, thiếu dữ liệu và lỗi trình bày.
12. Lập test matrix end-to-end với expected results và evidence.
13. Đề xuất sửa lỗi có thể kiểm chứng, chạy regression và quyết định release.

## 2. Bài toán tích hợp: dashboard Checkout trong ca trực

Giả sử đội SRE vận hành dịch vụ Checkout. Khi có sự cố, người trực cần trả lời nhanh:

- Request rate có giảm bất thường không?
- Tỷ lệ HTTP 5xx có tăng không?
- p95 latency có vượt SLO không?
- Service nào, environment/region/cluster nào bị ảnh hưởng?
- Log lỗi liên quan nằm ở Loki nào?
- Trace nào thể hiện request chậm hoặc lỗi trong Tempo?
- Ai được xem dashboard và dữ liệu? Ai được sửa dashboard?
- Link chia sẻ có mở đúng service và khoảng thời gian của sự cố?
- Dashboard có đọc được trên màn hình laptop của người trực?
- Dashboard có còn phản hồi khi nhiều người cùng mở?

Dashboard mẫu có các variables:

| Variable | Giá trị minh họa | Mục đích |
|---|---|---|
| `environment` | staging, production | Tách môi trường |
| `region` | ap-southeast-1, ap-northeast-1 | Chọn vùng |
| `cluster` | prod-a, prod-b | Chọn cluster |
| `service` | checkout-api, checkout-worker | Chọn service |
| `namespace` | checkout, payments | Chọn namespace |
| `pod` | checkout-api-7c8d, checkout-api-9f3 | Drill-down instance |

Các panels:
- **Traffic:** RPS theo service.
- **Errors:** HTTP 5xx ratio.
- **Latency:** p95/p99 với đơn vị seconds hoặc milliseconds được ghi rõ.
- **Availability/SLO:** trạng thái mục tiêu và error budget nếu có metric contract.
- **Logs:** các dòng ERROR gần đây từ Loki.
- **Traces:** link hoặc danh sách trace liên quan từ Tempo.
- **Deployments/annotations:** thời điểm phát hành và sự kiện vận hành.

Các tên service, labels, SLO và số liệu trong bài là fixture minh họa. Khi thực hành, thay bằng metric contract và quyền đã được phê duyệt trong sandbox.

### 2.1. Persona cần kiểm thử

| Persona | Vai trò công việc | Nhu cầu |
|---|---|---|
| **On-call Viewer** | Người trực sản phẩm | Xem dashboard, chọn variables, mở links, Explore nếu được cấp quyền |
| **Service Editor** | Nhóm sở hữu Checkout | Chỉnh panel/query trong folder được giao |
| **Platform Admin** | Nhóm nền tảng | Quản lý folders, datasources, permissions và provisioning |
| **Auditor/Read-only** | Người kiểm tra | Xem nội dung được cấp, không chỉnh sửa |
| **Viewer thiếu quyền** | Negative-test account | Xác minh truy cập bị từ chối đúng nơi |

Không dùng tài khoản Admin để đại diện trải nghiệm Viewer. Kiểm thử bằng đúng identity và tổ chức mà người dùng cuối sẽ sử dụng.

## 3. Mô hình quyền: kiểm tra đúng lớp

Grafana có nhiều lớp kiểm soát. Một test “Viewer mở được dashboard” chưa chứng minh mọi nguồn dữ liệu đều được bảo vệ đúng.

### 3.1. Organization role

Các basic roles thường gặp:
- **Viewer:** đọc dashboard và dữ liệu theo các quyền được cấp.
- **Editor:** tạo/chỉnh sửa dashboards và tài nguyên được phép.
- **Admin/Organization Admin:** quản trị phạm vi organization.
- **Grafana server admin:** quyền quản trị cấp instance, phạm vi rộng hơn organization.

Quyền hiệu lực còn phụ thuộc folder/dashboard permissions và các tính năng RBAC/edition. Không suy ra mọi Viewer có cùng quyền chỉ từ tên role; kiểm tra role thực tế và các quyền bổ sung.

### 3.2. Folder và dashboard permissions

Folder là cách tổ chức và cấp quyền cho nhóm dashboards. Quyền folder có thể áp dụng xuống dashboards và subfolders theo cơ chế kế thừa. Những mức quyền phổ biến:
- **View:** xem folder và tài nguyên được cấp.
- **Edit:** sửa dashboard/tài nguyên trong phạm vi.
- **Admin:** quản lý permissions của folder/dashboard.

Folder permissions có trong Grafana OSS, Enterprise và Cloud. RBAC granular và datasource permission controls có điều kiện edition riêng; không gộp hai loại tính năng này thành một.

Kiểm tra:
1. Viewer có thấy folder và dashboard cần thiết không?
2. Viewer có mở được dashboard qua URL trực tiếp không?
3. Viewer có sửa/save dashboard được không? Kỳ vọng thường là không.
4. Service Editor có chỉnh folder của nhóm mình không?
5. Service Editor có sửa folder của nhóm khác không? Kỳ vọng thường là không.
6. Thay đổi quyền ở folder cha có ảnh hưởng subfolder/dashboard như dự kiến không?
7. Dashboard được provisioning/as-code có permissions khai báo đúng không?

**Lưu ý về provisioning:** folder tạo bằng UI có thể nhận các quyền mặc định theo organization roles. Folder tạo bằng as-code (Terraform/API/provisioning) cần khai báo các quyền mong muốn; không giả định quyền UI mặc định tự xuất hiện. Đọc configuration thực tế và test bằng user thật.

### 3.3. Datasource permissions là lớp riêng

Quyền xem dashboard không đồng nghĩa mọi người được truy vấn mọi datasource trong mọi deployment.

- Folder/dashboard permissions kiểm soát ai xem/sửa tài nguyên dashboard.
- Quyền truy vấn datasource, tenant identity và quyền ở Prometheus/Loki/Tempo/backend quyết định dữ liệu người dùng có thể đọc.
- Grafana Enterprise/Cloud có các tính năng datasource permissions và RBAC chi tiết; tính khả dụng và thao tác phụ thuộc edition/version.
- Với Grafana OSS hoặc môi trường không có datasource permission granular, cần đánh giá role mặc định, datasource proxy/access mode và quyền ở backend/tenant. Không giả định ẩn panel là đủ để bảo vệ dữ liệu.

Một Viewer được cấp quyền dashboard production nhưng không được phép xem logs nhạy cảm phải bị giới hạn ở datasource/backend/tenant tương ứng. Test query trực tiếp trong Explore nếu role được phép dùng Explore; kiểm tra cả URL/data links.

### 3.4. Ma trận quyền mẫu

| Tài nguyên | On-call Viewer | Service Editor | Platform Admin |
|---|---|---|---|
| Folder `Production/Checkout` | View | Edit | Admin |
| Dashboard Checkout | View | Edit trong folder | Admin |
| Datasource Prometheus production | Query nếu được cấp | Query nếu được cấp | Quản lý |
| Datasource Loki production | Chỉ query logs được phép | Theo team/tenant | Quản lý |
| Datasource Tempo production | Chỉ query traces được phép | Theo team/tenant | Quản lý |
| Dashboard folder khác | Không | Không | Theo nhiệm vụ |
| Datasource configuration | Không | Không | Có |
| Folder permissions | Không | Không | Có |

Đây là ma trận mong muốn của lab, không phải quyền mặc định Grafana. Hãy điều chỉnh theo edition, tenant và chính sách tổ chức.

### 3.5. Quy tắc kiểm thử quyền

- Dùng user/role thực tế, không impersonate bằng cách chỉ đổi nhãn trong tài liệu.
- Test cả navigation và URL trực tiếp.
- Test cả dashboard link, panel link và data link.
- Test query datasource qua dashboard và Explore (nếu được phép).
- Test 403/permission denied phải được hiển thị rõ, không giả thành No data.
- Test user thuộc organization/tenant khác.
- Xác nhận người bị từ chối không thể truy cập dữ liệu qua đường drill-down thay thế.
- Không nâng quyền tạm thời chỉ để biến test thành PASS.

## 4. Kiểm thử links và giữ ngữ cảnh điều tra

Links biến một dashboard tổng quan thành một luồng điều tra. Một link đúng phải mở đúng đích và mang theo context cần thiết.

### 4.1. Phân biệt các loại link

| Link | Nguồn kích hoạt | Kết quả mong muốn |
|---|---|---|
| Dashboard link | Thanh link của dashboard | Sang dashboard liên quan với variables/time range được chọn |
| Panel link | Menu/icon cạnh tiêu đề panel | Mở dashboard, panel hoặc trang ngoài |
| Data link | Điểm dữ liệu, series, cell hoặc field | Drill-down theo giá trị cụ thể |
| Explore link | Panel/field/dashboard link | Mở Explore với datasource/query/context phù hợp |
| Trace link | Trace ID hoặc correlation | Mở đúng trace trong Tempo |
| Log-to-trace link | Field trace ID trong log | Mở trace tương ứng nếu correlation được cấu hình |

Không test một loại link rồi suy ra các loại còn lại đều đúng.

### 4.2. Context cần được giữ

Với mỗi link, xác định các thành phần cần truyền:
- Dashboard UID/path đích.
- `orgId` hoặc organization/tenant context khi phù hợp.
- `from` và `to` của time range.
- `var-<name>` cho các template variables.
- Field value/series labels nếu data link cần.
- Datasource UID hoặc datasource selection nếu Explore cần.
- Trace ID/log filters nếu drill-down theo tín hiệu.

Dashboard link có tùy chọn include current time range và current template variable values. Với incident lịch sử, cân nhắc absolute `from`/`to` để người nhận mở lại đúng khoảng thời gian. Nếu dùng relative range, dữ liệu sẽ thay đổi theo thời điểm mở.

### 4.3. Multi-value variables trong links

Grafana dùng query parameter dạng `var-<name>=value`. Khi truyền nhiều giá trị cho một variable, lặp lại cùng parameter:

```text
?var-service=checkout-api&var-service=checkout-worker
```

Với data link, formatter `queryparam` có thể tạo các parameter lặp cho một variable:

```text
/d/checkout-detail/checkout?${var-service:queryparam}
```

Khi ghép nhiều variables, thêm dấu `&` giữa các formatter:

```text
/d/checkout-detail/checkout?${var-environment:queryparam}&${var-service:queryparam}&${var-region:queryparam}
```

Target dashboard cần variable names tương ứng. Nếu nguồn dùng `service` nhưng đích dùng `app`, map tường minh hoặc chuẩn hóa tên; không kỳ vọng Grafana tự suy ra mapping.

### 4.4. Link giữ time range

Test các tình huống:
1. Mở link khi dashboard đang ở Last 15m.
2. Mở link khi dashboard đang ở Last 24h.
3. Chọn một khoảng thời gian absolute trong incident.
4. Mở link ngay và mở lại sau một khoảng thời gian.
5. Kiểm tra timezone và panel relative time override.
6. Xác minh target panel query nhận cùng khoảng thời gian.

Expected result phải nói rõ link cần giữ time range hay cố ý dùng time range mặc định của dashboard đích.

### 4.5. Data link theo field/series

Ví dụ từ panel errors, click một service để mở Logs dashboard:

```text
/d/checkout-logs/logs?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&from=${__from}&to=${__to}
```

Tên biến field phụ thuộc data frame và visualization. Không copy ví dụ mà không mở **Inspect Data** để xác nhận field/labels thực tế. Nếu field không có `service` hoặc `environment`, link có thể tạo URL hợp lệ nhưng mở dashboard sai.

### 4.6. Security và external links

- Không đặt API tokens, credentials, session IDs hoặc secrets trong URL.
- Không đưa PII/customer identifiers vào link nếu không có phê duyệt.
- External links cần domain/target được review.
- Không tin raw values từ Text box/custom variables nếu ghép vào URL/query mà không kiểm soát escaping.
- Kiểm tra data links dưới Viewer, không chỉ Editor.
- `skipUrlSync` có thể ngăn một variable xuất hiện dưới dạng query parameter, nhưng không thay thế RBAC/backend authorization.

### 4.7. Link test checklist

Với mỗi link, ghi:

| Trường | Câu hỏi |
|---|---|
| Source | Link xuất phát từ dashboard, panel hay field nào? |
| Target | UID/path và organization đích là gì? |
| Identity | User/role nào bấm link? |
| Variables | Tên và giá trị nào phải được truyền? |
| Time range | Relative hay absolute? |
| Datasource | Explore/target có dùng đúng datasource không? |
| Expected | Dữ liệu/panel đích nào phải xuất hiện? |
| Negative | Điều gì xảy ra khi thiếu quyền hoặc value không tồn tại? |

## 5. Đo và kiểm tra hiệu năng ở điều kiện sử dụng thật

Hiệu năng không chỉ là query duration. Người trực cần biết khi nào dashboard có thể sử dụng, panel nào còn loading, và thao tác lọc/link có phản hồi đủ nhanh hay không.

### 5.1. Baseline trước khi test

Ghi:
- Grafana version/edition và datasource plugin versions.
- Dashboard UID/version và số panels.
- Số queries/panel và variable queries.
- Time range, timezone và variable values.
- Refresh interval.
- User role, browser, viewport và network path.
- Số viewers đồng thời hoặc workload giả lập.
- Thời gian mở tới panel quan trọng đầu tiên và tới tất cả panels quan trọng.

Giữ các điều kiện này giống nhau khi so sánh trước/sau.

### 5.2. Đo query, network và browser riêng

**Query/Inspector**
- Mở Panel Inspector/Query Inspector.
- Ghi query duration, số query, rows/series, response và lỗi.
- Xem query đã nội suy variables đúng chưa.
- So sánh panel nặng với panel nhẹ.

**Network**
- Xem request waterfall.
- Ghi TTFB, download time, response size và request count.
- Xác định request chậm thuộc datasource nào.

**Browser**
- Dùng Performance profile trên staging.
- Quan sát scripting, layout, paint và long tasks.
- Kiểm tra tương tác hover, zoom, dropdown và table sorting.
- Quan sát memory khi refresh nhiều lần.

Query nhanh không bảo đảm browser render nhanh. Response lớn có thể làm trình duyệt giật; ngược lại query duration cao thường yêu cầu xem datasource/query/backend.

### 5.3. Các yếu tố cần thử

| Yếu tố | Thử nghiệm | Dấu hiệu rủi ro |
|---|---|---|
| Panel count | Dashboard gọn và dashboard đầy đủ | Nhiều panels cùng query làm chậm |
| Query count | Một query/panel so với nhiều queries | Request/concurrency tăng |
| Refresh | Theo ingest interval và nhu cầu trực | Refresh quá dày tạo tải backend |
| Time range | Last 15m, 1h, 24h, 7d | Range dài trả nhiều dữ liệu |
| Cardinality | Service-level so với pod/route-level | Series/rows tăng mạnh |
| Multi-value | 1, 3 và nhiều services | Query scope/series tăng |
| Repeated panels | 1, 4 và 12 values | Browser render/layout nặng |
| Logs | Selector cụ thể so với rộng | Payload log lớn |
| Traces | Service/trace ID scope so với search rộng | Query/search chậm |
| Viewers | 1 so với nhiều viewers | Datasource concurrency/queue |

### 5.4. Tối ưu đúng lớp

- Filter labels/time range sớm.
- Aggregate series ở datasource trước khi gửi về browser.
- Dùng Top-K khi phù hợp câu hỏi, nhưng nhớ backend vẫn tính biểu thức đầu vào.
- Dùng recording rules cho query lặp và đắt nếu có lợi.
- Chọn Max data points/Min interval theo resolution cần thiết.
- Giảm variable queries và repeated panels không cần thiết.
- Đặt refresh theo nhu cầu và tần suất dữ liệu.
- Giới hạn log lines/trace details.
- Dùng transformations cho presentation/correlation nhỏ; tránh tải dữ liệu quá lớn rồi mới lọc ở browser.
- Chỉ scale Grafana/datasource khi số đo chỉ ra bottleneck đó.

### 5.5. Ví dụ baseline/target của lab

Các số liệu dưới đây chỉ là **mục tiêu giả lập để thực hành**, không phải SLO chung cho Grafana.

| Chỉ số | Baseline giả lập | Mục tiêu lab |
|---|---:|---:|
| Panel Traffic xuất hiện | 4 s | ≤ 3 s |
| Dashboard critical panels sẵn sàng | 9 s | ≤ 6 s |
| Query p95 của panel overview | 2,5 s | ≤ 1,5 s |
| Series trong panel overview | 1.500 | ≤ 100 |
| Logs rows trả về | 5.000 | ≤ 500 |
| Browser interaction sau load | Giật khi hover | Hover/zoom phản hồi ổn định |

Trong production, SLO phải được thống nhất với người dùng, datasource capacity và mạng. Không dùng target ví dụ để tự động reject một hệ thống có workload khác.

## 6. Khả năng đọc và diễn giải đúng dữ liệu

Một dashboard dễ đọc phải giúp người dùng trả lời câu hỏi mà không phải đoán ý nghĩa màu, đơn vị hoặc trạng thái thiếu dữ liệu.

### 6.1. Hierarchy và tiêu đề

- Đặt Traffic, Errors, Latency và SLO ở đầu dashboard theo thứ tự câu hỏi on-call.
- Nhóm panels chi tiết vào Rows/Tabs hoặc dashboard drill-down.
- Panel title phải nói rõ metric, scope và dimension, ví dụ `5xx ratio — checkout-api`.
- Panel description giải thích định nghĩa metric, aggregation, đơn vị và giới hạn.
- Tránh title chung chung như `Panel 1`, `Status`, `Query A`.
- Dùng cùng một cách đặt tên service/environment trên dashboard, links và legend.

### 6.2. Units và number formatting

Ghi đơn vị đúng:
- Request rate: requests/second (req/s).
- Error ratio: percent (%), không nhầm 0.05 với 5%.
- Latency: seconds (s) hoặc milliseconds (ms), thống nhất.
- Bytes: B, KiB/MiB hoặc decimal units theo quy ước.
- Duration: s/ms.
- Count: integer và precision phù hợp.

Kiểm tra decimal places, prefix/suffix, thresholds và null handling. Không hiển thị một số 0.95 mà không giải thích đó là ratio, percentile hay seconds.

### 6.3. Màu sắc và thresholds

- Dùng cùng semantics màu trên các panels.
- Threshold cần có ý nghĩa theo SLO/service contract.
- Không chỉ dựa vào màu đỏ/xanh; thêm label, icon, text hoặc threshold line.
- Kiểm tra cả dark/light theme nếu tổ chức hỗ trợ.
- Chọn palette có độ tương phản đủ trên nền dashboard.
- Tránh quá nhiều màu series khiến legend khó quét.
- Đảm bảo color thresholds không khiến giá trị No data trông giống healthy.

Màu không phải dữ liệu. Luôn giữ số, unit, label và status text để người dùng có thể hiểu khi không phân biệt được màu.

### 6.4. Legend và tooltip

- Legend phải cho biết series tương ứng service/region/status nào.
- Dùng alias/label format ngắn nhưng không làm mất thông tin phân biệt.
- Chọn legend placement phù hợp với số series.
- Test tooltip khi có nhiều series cùng timestamp.
- Không để legend dài che phần đồ thị quan trọng.
- Kiểm tra sort/order để series critical xuất hiện dễ tìm.
- Data links trong tooltip phải hoạt động với Viewer.

### 6.5. No data, null và zero

Ba trạng thái không giống nhau:
- **Zero:** dữ liệu có và giá trị thực bằng 0.
- **Null/missing:** không có sample ở thời điểm đó.
- **No data:** query không trả series/rows.
- **Query error:** datasource/query thất bại.
- **Permission denied:** user không được phép đọc dữ liệu.

Không cấu hình mọi null/no data thành 0 nếu điều đó làm người trực hiểu nhầm “không có traffic” thành “traffic bằng 0”. Kiểm tra Connect null values and No value option theo semantics metric. Với event-based metrics, khoảng trống có thể có nghĩa là không có event, không nhất thiết là healthy.

### 6.6. Table và Logs readability

- Chỉ hiển thị columns phục vụ câu hỏi.
- Sắp xếp theo timestamp/severity/latency phù hợp.
- Giữ các fields quan trọng (time, service, level, message, trace ID).
- Cố định columns nhận diện khi bảng rộng nếu phù hợp.
- Dùng pagination/row limit để không đẩy hàng nghìn rows vào một panel.
- Cắt ngắn stack trace dài nhưng vẫn có đường mở chi tiết.
- Hiển thị timestamp/timezone rõ.
- Kiểm tra sort/filter khi Viewer sử dụng.
- Đảm bảo links từ trace ID mở đúng trace.

### 6.7. Accessibility và khả năng đọc

- Không dùng màu sắc làm tín hiệu duy nhất.
- Chữ/legend đủ lớn ở viewport phổ biến.
- Title và description có ngôn ngữ cụ thể, tránh viết tắt nội bộ không giải thích.
- Không dùng palette gần giống cho các trạng thái quan trọng.
- Kiểm tra keyboard navigation/controls theo khả năng của visualization/plugin.
- Tránh animation/refresh quá dày làm người xem khó tập trung.
- Test với màn hình hẹp, zoom và theme thực tế.

## 7. Kịch bản kiểm thử tích hợp và expected results

Một test case cần kiểm tra nhiều hơn việc panel có render. Ghi rõ **identity, action, context, expected data, expected permission, performance và readability**.

### 7.1. Test matrix tổng hợp

| ID | Persona | Tác vụ | Điều kiện | Kết quả mong đợi |
|---|---|---|---|---|
| INT-01 | On-call Viewer | Mở dashboard qua folder | Được cấp View | Thấy folder và dashboard |
| INT-02 | On-call Viewer | Mở URL trực tiếp | Có View trên folder/dashboard | Mở đúng dashboard |
| INT-03 | Viewer thiếu quyền | Mở URL production | Không có quyền folder | Bị từ chối rõ ràng |
| INT-04 | On-call Viewer | Chỉnh/sửa dashboard | Chỉ có View | Không thể save thay đổi |
| INT-05 | Service Editor | Sửa dashboard Checkout | Edit folder Checkout | Sửa được tài nguyên trong phạm vi |
| INT-06 | Service Editor | Sửa dashboard Team khác | Không có Edit | Bị từ chối |
| INT-07 | On-call Viewer | Query Prometheus | Được phép query datasource | Query trả đúng service/environment |
| INT-08 | On-call Viewer | Mở logs nhạy cảm | Không được cấp datasource/backend access | Không đọc được dữ liệu bị hạn chế |
| INT-09 | On-call Viewer | Bấm dashboard link | Link include variables/time | Target nhận đúng context |
| INT-10 | On-call Viewer | Bấm data link trên series | Field có service/region | Drill-down đúng service/region |
| INT-11 | On-call Viewer | Bấm trace ID | Trace tồn tại và được phép xem | Mở đúng trace |
| INT-12 | On-call Viewer | Chọn multi-value | Hai services | Metrics/logs theo đúng hai services |
| INT-13 | On-call Viewer | Mở dashboard 24h | Range dài | Panels quan trọng vẫn trong target |
| INT-14 | On-call Viewer | Mở dashboard ở laptop | Viewport hẹp hơn desktop | Không mất nội dung quan trọng |
| INT-15 | On-call Viewer | Đọc error panel | Có threshold/unit/legend | Phân biệt được giá trị và trạng thái |
| INT-16 | On-call Viewer | Xem No data | Datasource query hợp lệ nhưng rỗng | Không hiển thị như healthy/zero |
| INT-17 | Nhiều Viewers | Mở dashboard cùng lúc | Concurrent test | Query load và latency trong giới hạn |
| INT-18 | Platform Admin | Kiểm tra permissions | Đã provision folder/dashboard | Quyền thực tế khớp desired state |
| INT-19 | On-call Viewer | Mở lại URL incident | Absolute from/to | Cùng khoảng thời gian được tái lập |
| INT-20 | Auditor | Xem dashboard | Read-only | Đọc được, không sửa được |

### 7.2. Ma trận permission sâu hơn

| Test | Folder | Dashboard | Datasource | Expected |
|---|---|---|---|---|
| P-01 | View | Inherit View | Query allowed | Xem panel có data |
| P-02 | View | Inherit View | Query denied | Dashboard có thể mở nhưng query bị chặn rõ |
| P-03 | None | Direct URL | Query allowed | Không xem dashboard nếu không có resource access |
| P-04 | Edit | Inherit Edit | Query allowed | Editor chỉnh và query được |
| P-05 | Edit folder cha | Child inherits | Query allowed | Quyền kế thừa đúng |
| P-06 | View folder cha | Child inherits View | Query allowed | Child không tự nâng thành Edit |
| P-07 | Viewer basic role | Dashboard View | Datasource restricted (nếu edition hỗ trợ) | Không truy vấn nguồn bị hạn chế |
| P-08 | Other organization | URL từ org khác | Datasource thuộc org hiện tại | Không truy cập chéo ngoài policy |

Lưu ý: ma trận này phải được điều chỉnh theo Grafana edition và cách xác thực datasource. Với datasource permission controls chỉ có ở một số edition, ghi **NOT APPLICABLE** thay vì giả lập một tính năng không có.

### 7.3. Ma trận link

| Link ID | Từ | Đến | Context phải giữ | Negative test |
|---|---|---|---|---|
| L-01 | Dashboard Checkout | Service detail | environment, service, time range | Target thiếu variable |
| L-02 | Panel 5xx | Logs dashboard | service, region, from/to | Viewer không có quyền Loki |
| L-03 | Log row trace_id | Tempo trace | trace ID, time context | Trace hết retention |
| L-04 | Metric series | Explore Prometheus | datasource/query/time | Datasource UID không tồn tại |
| L-05 | Table service cell | Service detail | raw service value | Display label khác raw value |
| L-06 | Multi-value selector | Dashboard khác | lặp var-service | Chỉ nhận một value |
| L-07 | Incident annotation | Incident dashboard | absolute time | Relative range bị trôi |
| L-08 | External runbook | Wiki/ticket | service và incident ID đã duyệt | URL ngoài allowlist |

### 7.4. Ma trận performance và readability

| Test ID | Điều kiện | Đo lường | Đánh giá đọc hiểu |
|---|---|---|---|
| PERF-01 | Last 15m, 1 service | Query/render | Overview dễ đọc |
| PERF-02 | Last 24h, 1 service | Query/response | Resolution đủ cho trend |
| PERF-03 | Last 7d, All services | Query/series/payload | Không quá nhiều series |
| PERF-04 | 4 repeated panels | Load/render | Titles phân biệt |
| PERF-05 | 12 repeated panels | Load/render/scroll | Không làm dashboard unusable |
| PERF-06 | 5 concurrent viewers | Query rate/p95 | Không tạo tải vượt giới hạn |
| READ-01 | Dark theme | Contrast/legend | Status không chỉ dựa màu |
| READ-02 | Laptop viewport | Panel/table fit | Nội dung quan trọng không bị cắt |
| READ-03 | No data/zero/null | Panel state | Người xem hiểu đúng |
| READ-04 | Long service names | Title/legend | Phân biệt được service |

### 7.5. Cách ghi PASS/FAIL

- **PASS:** actual result khớp expected result và có bằng chứng.
- **FAIL:** actual result sai hoặc vi phạm permission/performance/readability criteria.
- **BLOCKED:** thiếu quyền, datasource, test account hoặc fixture để thực hiện.
- **NOT TESTED:** chưa chạy test; không được suy ra PASS.
- **NOT APPLICABLE:** tính năng không có trong edition/configuration đã ghi.

Không dùng “works on my account” làm bằng chứng cho test Viewer hoặc tenant isolation.

## 8. Case study: incident 5xx ở Checkout

### 8.1. Tình huống

Lúc 10:15, hệ thống cảnh báo 5xx tăng ở Checkout production. Người trực mở dashboard, thấy error ratio tăng và p95 latency cao. Cần chuyển từ metrics sang logs và traces để tìm nguyên nhân.

Fixture giả lập:
- environment=production
- region=ap-southeast-1
- service=checkout-api
- Time range 10:00–10:30 UTC
- Error ratio 7%, SLO threshold 1%.
- p95 latency 2,4 s, SLO target 0,5 s.
- Logs có ERROR: payment provider timeout.
- Trace mẫu có service checkout-api và span lỗi gọi payment provider.

Các con số chỉ dùng cho lab, không phải ngưỡng vận hành chung.

### 8.2. Kiểm tra quyền trước khi điều tra

1. On-call Viewer mở folder Checkout.
2. Dashboard mở thành công.
3. Metrics panel trả dữ liệu.
4. Logs link mở Loki dashboard nhưng query bị 403 vì Viewer không được phép đọc datasource/tenant logs nhạy cảm.
5. Người trực không tìm cách dùng URL khác để vượt quyền; ghi nhận đúng permission boundary.
6. Platform Admin xác minh folder View và datasource/backend policy.
7. Nếu tổ chức muốn On-call Viewer được đọc một tập logs đã lọc, platform team cấp quyền phù hợp hoặc tạo datasource/tenant view được phê duyệt.
8. Chạy lại test bằng Viewer.

**Kết quả mong đợi:** dashboard permission và datasource permission được kiểm tra độc lập; lỗi quyền hiển thị rõ, không bị hiểu thành No data.

### 8.3. Kiểm tra link và context

1. Bấm data link từ service series sang Logs dashboard.
2. Kiểm tra service, environment, region, from và to.
3. Xác minh Logs dashboard dùng đúng Loki datasource/tenant.
4. Bấm trace ID từ log row.
5. Xác minh Tempo mở đúng trace và cùng time context.
6. Copy URL và mở lại trong tab mới bằng Viewer.
7. Xác minh link không chứa token/PII.

**Kết quả mong đợi:** người trực không phải tự chọn lại service/time range và không bị đưa sang staging hoặc một trace khác.

### 8.4. Kiểm tra performance

Đo:
- Dashboard critical panels load.
- Prometheus query duration.
- Loki query duration/rows.
- Tempo trace lookup.
- Network response size.
- Browser rendering khi logs table hiển thị nhiều rows.

Nếu Logs panel trả hàng nghìn dòng, giới hạn time range/selector/rows và để người dùng drill-down. Nếu repeated panels tạo nhiều query, chuyển overview sang aggregate và chỉ repeat cho một số services được chọn.

### 8.5. Kiểm tra readability

Người trực phải nhìn thấy:
- Error ratio 7% và threshold 1%.
- p95 2,4 s và unit seconds.
- Service/environment/region ở title hoặc context.
- Logs ERROR khác với No data.
- Trace link có label dễ hiểu.
- Timestamp/timezone của incident.
- Không chỉ dựa vào màu đỏ; có giá trị số và text trạng thái.

### 8.6. Kết luận case study

Dashboard được coi là đạt khi On-call Viewer mở được đúng tài nguyên, chỉ truy vấn được dữ liệu được cấp, link sang logs/traces giữ đúng context, dashboard phản hồi trong target đã thống nhất và các panel diễn giải đúng 5xx/latency/No data. Nếu một lớp fail, ghi owner và regression test cụ thể trước khi release.

## 9. Quy trình thực hành tích hợp

Luồng kiểm thử tổng thể:

```mermaid
flowchart TD
    A[Chọn persona và tenant] --> B{Có quyền xem dashboard?}
    B -->|Không| C[Ghi nhận từ chối đúng phạm vi]
    B -->|Có| D[Đọc dashboard và chọn variables]
    D --> E[Đo query, network và browser]
    E --> F[Kiểm tra units, thresholds và No data]
    F --> G[Đi theo dashboard/data links]
    G --> H{Datasource và target được phép?}
    H -->|Không| I[Kiểm tra RBAC và backend policy]
    H -->|Có| J[Đối chiếu logs và traces]
    I --> K[Regression và release decision]
    J --> K
    C --> K
```

### Bước 1 — Chuẩn bị môi trường

- Grafana sandbox/staging với version/edition đã ghi.
- Folder và dashboard Checkout test.
- Datasource Prometheus; Loki/Tempo nếu có.
- Tài khoản Viewer, Editor và Admin test.
- Dashboard link đích và data links mẫu.
- Bộ dữ liệu fixture có values/expected results.
- Browser và viewport dùng để đo.

Không thay quyền hoặc refresh của dashboard production đang phục vụ incident.

### Bước 2 — Thiết lập permissions

1. Tạo/kiểm tra folder Checkout.
2. Cấp View cho On-call Viewer.
3. Cấp Edit cho Service Editor trong folder đó.
4. Chỉ cấp Admin cho Platform Admin.
5. Kiểm tra quyền inheritance/subfolder.
6. Kiểm tra datasource access theo edition/backend policy.
7. Chạy P-01 đến P-08 bằng đúng identities.
8. Lưu bằng chứng permissions và kết quả query.

### Bước 3 — Thiết lập links

1. Tạo dashboard link sang Service detail.
2. Bật include current time range và variables khi cần.
3. Tạo data link từ metric series sang Logs.
4. Tạo trace link từ log trace ID sang Tempo.
5. Kiểm tra variable names/field values.
6. Test single/multi-value và absolute time range.
7. Mở link bằng Viewer.
8. Chạy L-01 đến L-08.

### Bước 4 — Thiết lập performance baseline

1. Ghi dashboard UID/version, time range và variable values.
2. Đo dashboard với 1 service.
3. Đo với 4 và 12 repeated panels.
4. Mở Query Inspector/Panel Inspector.
5. Ghi query duration, series/rows và response size.
6. Ghi Network waterfall và browser render.
7. Thử refresh interval và workload concurrent trong sandbox.
8. So với target lab đã định nghĩa.

### Bước 5 — Kiểm tra readability

1. Đọc panel titles/descriptions như một Viewer chưa biết dashboard.
2. Xác minh units/number formatting.
3. Kiểm tra thresholds so với service SLO.
4. Kiểm tra legend, tooltip, table fields và sort.
5. Kiểm tra zero/null/No data/query error/403.
6. Test dark/light theme nếu có.
7. Test desktop/laptop/viewport hẹp và zoom.
8. Chạy READ-01 đến READ-04.

### Bước 6 — Chạy kịch bản incident

1. Chọn production Checkout và time range fixture.
2. Xác minh 5xx/latency.
3. Drill-down sang logs.
4. Mở trace.
5. Ghi lại quyền, link context và thời gian từng bước.
6. Kiểm tra người dùng có thể diễn giải kết quả đúng không.
7. Chạy lại với Viewer thiếu quyền để kiểm tra negative case.

### Bước 7 — Sửa và regression

Chỉ sửa những lỗi đã có bằng chứng. Với mỗi thay đổi:
- Ghi lỗi và nguyên nhân.
- Ghi file/dashboard/panel/permission/link đã sửa.
- Chạy lại test case bị ảnh hưởng.
- Chạy thêm các test liền kề có thể regression.
- So sánh performance và readability.
- Giữ lại kết quả trước/sau.

### Bước 8 — Release decision

Dashboard chỉ được bàn giao khi:
- Không có permission leak.
- Links không làm sai environment/service/time range.
- Critical panels đạt performance target đã thống nhất.
- Người trực đọc được unit/threshold/status/No data.
- Viewer hoàn thành incident drill-down.
- Test evidence được lưu và owner chấp nhận.
- Các phần chưa test được ghi rõ BLOCKED/NOT TESTED.

## 10. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| Viewer mở dashboard bị 403 | Thiếu organization/folder/dashboard permission | Kiểm tra role, folder inheritance và direct URL |
| Viewer mở dashboard nhưng panel 403 | Datasource/backend/tenant permission | Kiểm tra query access riêng |
| Editor sửa được dashboard ngoài phạm vi | Quyền kế thừa hoặc organization role quá rộng | Kiểm tra effective permissions |
| As-code folder tạo ra nhưng team không thấy | Permissions chưa được khai báo | Kiểm tra folder permissions thực tế |
| Link sang dashboard nhưng về default service | Variable name không khớp hoặc link không truyền variables | Kiểm tra URL var-* và target variable |
| Link mở sai khoảng thời gian | Không include time range hoặc relative range | Kiểm tra from/to và timezone |
| Data link không có service | Data frame không có field/label dự kiến | Inspect Data |
| Link trace trả 404/No trace | Trace ID sai, retention hoặc permission | Kiểm tra trace ID, datasource và retention |
| Dashboard load nhanh nhưng người trực đọc sai | Units/threshold/No data semantics không rõ | Review title, unit, legend, null/zero |
| Nhiều series cùng màu/legend khó đọc | Cardinality và alias không phù hợp | Aggregate, giới hạn series, cải thiện legend |
| Table logs quá dài | Query trả nhiều rows/stack traces | Scope time range, filter, pagination/limit |
| Dashboard chậm khi 12 services | Repeated panels/query count tăng | Giảm repeats, overview aggregate, drill-down |
| Query duration thấp nhưng browser lag | Payload/transforms/rendering lớn | Network và Performance profile |
| Refresh làm tooltip biến mất | Live refresh quá dày | Tăng interval hoặc tắt live refresh nếu không cần |
| Dashboard 24h chậm hơn 15m | Range/series/points tăng | Min interval, Max data points, aggregation |
| No data bị hiển thị thành zero | Null/No value configuration sai semantics | Kiểm tra raw response và panel options |
| Viewer không thấy dashboard link | Dashboard đích thiếu quyền | Test target URL bằng cùng identity |
| Link hoạt động với Editor nhưng không với Viewer | Quyền target/datasource khác | Chạy cùng test dưới Viewer |
| Dashboard đẹp desktop nhưng vỡ laptop | Panel widths/long labels/table | Test viewport và layout |
| SLO threshold không đồng nhất | Dashboard copy hoặc service policy khác | Kiểm tra SLO contract và owner |
| Chỉ một datasource không hoạt động | Plugin/config/tenant/query riêng | Explore datasource đó và inspect request |

### 10.1. Phân biệt bốn loại lỗi

- **Authorization:** user không có quyền; cần sửa policy hoặc xác nhận từ chối là đúng.
- **Query/data:** quyền có nhưng query/labels/time range không trả dữ liệu mong đợi.
- **Performance:** query/payload/render vượt target nhưng có thể vẫn trả dữ liệu đúng.
- **Readability:** dữ liệu có và đúng nhưng người dùng không diễn giải được.

Một test case có thể gặp nhiều loại lỗi cùng lúc. Ghi từng lỗi riêng để không sửa nhầm tầng.

## 11. Hồ sơ bằng chứng và bàn giao

Mỗi lần chạy test lưu:
- Dashboard UID, version/revision và Grafana edition/version.
- Test ID, persona, role, organization/tenant.
- Folder/dashboard/datasource permissions liên quan.
- Variable values, time range, URL và target.
- Query Inspector/Panel Inspector evidence.
- Network request timing/response size.
- Browser/viewport/theme.
- Ảnh panel/legend/table khi readability fail.
- Expected result, actual result và PASS/FAIL/BLOCKED/NOT TESTED.
- Issue owner, remediation và regression result.

Không lưu token, session cookie, credentials hoặc PII trong evidence. Redact trace/log payload nhạy cảm trước khi đưa vào ticket hoặc tài liệu.

### 11.1. Mẫu test record

| Trường | Giá trị |
|---|---|
| Test ID | INT-10 |
| Dashboard | Checkout Overview / UID đã ghi |
| Persona | On-call Viewer |
| Role | Viewer |
| Folder | Production/Checkout |
| Datasource | Prometheus production |
| Variables | environment=production, service=checkout-api |
| Time range | Absolute UTC interval |
| Action | Click data link trên series 5xx |
| Expected | Logs dashboard mở đúng service/time range |
| Actual | Ghi kết quả thực tế |
| Evidence | URL đã redact + query inspector + screenshot |
| Status | PASS/FAIL/BLOCKED/NOT TESTED |
| Owner | Team chịu trách nhiệm sửa |

## 12. Tiêu chí nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Có persona Viewer, Editor, Admin và negative-test user |
| **AC-02** | Phân biệt organization, folder, dashboard và datasource permissions |
| **AC-03** | Folder permissions và inheritance được kiểm tra |
| **AC-04** | Provisioned/as-code folder có quyền khai báo đúng |
| **AC-05** | Edition/version caveats cho RBAC/datasource permissions được ghi |
| **AC-06** | Viewer mở được dashboard đúng phạm vi |
| **AC-07** | Viewer không thể chỉnh sửa dashboard khi chỉ có View |
| **AC-08** | Editor chỉ chỉnh được tài nguyên trong phạm vi được cấp |
| **AC-09** | Datasource/backend/tenant access được test riêng |
| **AC-10** | Dashboard link giữ đúng variables và time range |
| **AC-11** | Panel link/data link/Explore link được test riêng |
| **AC-12** | Multi-value link truyền đúng các values |
| **AC-13** | Target dashboard variable names được map đúng |
| **AC-14** | Trace/log links mở đúng dữ liệu hoặc từ chối đúng quyền |
| **AC-15** | URL không chứa secrets/PII không được phép |
| **AC-16** | Baseline performance có điều kiện đo tái lập |
| **AC-17** | Query duration, response size và browser render được đo riêng |
| **AC-18** | Panel count, refresh, time range và concurrent viewers được kiểm tra |
| **AC-19** | Critical panels đạt target lab/target đã được owner thống nhất |
| **AC-20** | Units, thresholds, titles và descriptions rõ |
| **AC-21** | Legend, tooltip, colors và status text hỗ trợ diễn giải |
| **AC-22** | Zero/null/No data/query error/403 được phân biệt |
| **AC-23** | Table/logs có fields, limit và timestamp phù hợp |
| **AC-24** | Dashboard đọc được trên viewport và theme mục tiêu |
| **AC-25** | Người dùng hoàn thành incident drill-down theo kịch bản |
| **AC-26** | Có test matrix, expected/actual results và evidence |
| **AC-27** | Regression tests chạy lại sau khi sửa |
| **AC-28** | Các bước chưa test được ghi BLOCKED/NOT TESTED |
| **AC-29** | Owner chấp nhận release decision |

## 13. Checklist trước khi bàn giao dashboard

### Quyền truy cập
- [ ] Viewer/Editor/Admin được test bằng đúng identities.
- [ ] Folder và dashboard permission đúng.
- [ ] Inheritance/subfolder được xác minh.
- [ ] Datasource/backend/tenant permission được test riêng.
- [ ] Negative user bị từ chối đúng phạm vi.
- [ ] As-code/provisioning permissions được xác minh.

### Liên kết
- [ ] Dashboard/panel/data/Explore/trace links được test riêng.
- [ ] Service/environment/region và time range được giữ.
- [ ] Multi-value query parameters hoạt động.
- [ ] Target dashboard variable mapping đúng.
- [ ] Link được test dưới Viewer.
- [ ] URL/evidence không lộ secrets/PII.

### Hiệu năng
- [ ] Có baseline với time range và variables cố định.
- [ ] Query duration/series/rows được kiểm tra.
- [ ] Network payload và browser rendering được đo.
- [ ] Refresh interval phù hợp nhu cầu.
- [ ] Concurrent viewers được xem xét.
- [ ] Long range và repeated panels không làm dashboard quá tải.
- [ ] Target được thống nhất với service owner.

### Khả năng đọc
- [ ] Panel titles/descriptions có ý nghĩa.
- [ ] Units và decimal precision chính xác.
- [ ] Thresholds theo SLO/metric contract.
- [ ] Màu có label/status bổ sung.
- [ ] Legend/tooltip dễ đọc.
- [ ] Zero/null/No data/error được phân biệt.
- [ ] Logs table có cột và timestamp cần thiết.
- [ ] Dashboard hoạt động ở viewport/theme mục tiêu.

### Bàn giao
- [ ] Incident drill-down hoàn thành bằng Viewer.
- [ ] Test record/evidence được lưu an toàn.
- [ ] FAIL đã có owner và remediation.
- [ ] BLOCKED/NOT TESTED được ghi rõ.
- [ ] Release owner đã review.

## 14. Câu hỏi tự kiểm tra

1. Vì sao dashboard View permission không chứng minh datasource query access đã đúng?
2. Folder permission có thể kế thừa xuống những tài nguyên nào?
3. Vì sao folder tạo bằng as-code cần kiểm tra permissions riêng?
4. Grafana OSS và Enterprise/Cloud có khác biệt gì về granular RBAC/datasource controls?
5. Làm thế nào kiểm tra Viewer thực sự không thể sửa dashboard?
6. Vì sao cần test URL trực tiếp bên cạnh navigation?
7. Dashboard link, panel link và data link khác nhau thế nào?
8. Khi nào cần include current time range?
9. Vì sao absolute time range hữu ích khi chia sẻ incident lịch sử?
10. Làm thế nào truyền multi-value variable trong URL?
11. Vì sao target dashboard cần variable name tương ứng?
12. Data link phụ thuộc vào fields/data frames nào?
13. Vì sao link có thể mở đúng path nhưng sai service?
14. Những thông tin nào không nên đưa vào URL?
15. Query duration khác dashboard time-to-usable thế nào?
16. Network waterfall và browser Performance giúp phân biệt gì?
17. Panel count và refresh interval ảnh hưởng backend ra sao?
18. Vì sao concurrent viewers cần có trong performance test?
19. Khi nào nên dùng recording rules hoặc aggregation?
20. Vì sao Max data points/Min interval phải phù hợp câu hỏi?
21. Vì sao query nhanh vẫn có thể làm browser lag?
22. Một panel title tốt cần thể hiện điều gì?
23. Vì sao units và decimal precision quan trọng?
24. Vì sao không nên dùng màu là tín hiệu duy nhất?
25. Zero, null, No data và query error khác nhau thế nào?
26. Table logs cần những columns nào để hỗ trợ incident?
27. Làm thế nào kiểm tra dashboard trên laptop/viewport hẹp?
28. Vì sao Viewer phải là persona chính của readability test?
29. Khi nào một dashboard được coi là đạt release?
30. Bằng chứng tối thiểu cho một test PASS gồm những gì?

## 15. Ghi nhớ

**Quyền phải được kiểm tra theo lớp.** Folder/dashboard View kiểm soát tài nguyên dashboard; datasource, tenant và backend authorization quyết định người dùng thực sự đọc được dữ liệu nào. Edition/version có thể làm thay đổi các khả năng RBAC chi tiết. Kiểm tra bằng đúng Viewer/Editor và một tài khoản negative-test; không dùng Admin thay cho người dùng cuối.

**Links phải giữ context và identity.** Dashboard link, panel link, data link và Explore/trace link có mục đích khác nhau. Kiểm tra variable names, multi-values, time range, organization, datasource và quyền ở đích. URL hợp lệ không đồng nghĩa link đúng dữ liệu hay đúng permission.

**Hiệu năng phải đo từ query tới render.** Ghi query duration, response size, network waterfall, browser render, panel count, refresh và viewers đồng thời. Tối ưu query/series/payload trước khi scale tài nguyên; dùng target dựa trên nhu cầu của người trực.

**Readability là điều kiện vận hành.** Units, thresholds, legend, title, No data/null/zero và bảng logs phải giúp người trực hiểu đúng trạng thái. Không dựa vào màu đơn lẻ; kiểm tra dashboard trên viewport/theme thực tế.

Dashboard được bàn giao khi người dùng đúng vai trò mở được, drill-down đúng context, nhận phản hồi đủ nhanh và diễn giải đúng dữ liệu. Mọi test chưa chạy phải được ghi rõ, không được tính là PASS.

## 16. Tài liệu tham khảo

1. [Grafana Docs — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/): Folder permissions, inheritance, role levels và as-code defaults.
2. [Grafana Docs — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): Folder/dashboard permission và effective access.
3. [Grafana Docs — RBAC overview](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/): Basic roles, custom roles và Enterprise/Cloud availability.
4. [Grafana Docs — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): Datasource permissions, access và edition caveats.
5. [Grafana Docs — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): Dashboard/panel links và current time range/template variables.
6. [Grafana Docs — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): Data link variables, queryparam và multi-value context.
7. [Grafana Docs — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): URL variable names và multi-value parameters.
8. [Grafana Docs — Troubleshoot dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/): Dashboard performance, refresh và null-data display.
9. [Grafana Docs — Troubleshoot queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/troubleshoot-queries/): Query inspector, response và query options.
10. [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Query/data inspection và stats.
11. [Grafana Docs — Create dashboards and layouts](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/): Auto grid, Custom layout và repeat options.
12. [Grafana Docs — Dashboard groupings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/): Rows/Tabs và dashboard organization.
13. [Grafana Docs — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): Titles, descriptions, panel links và options.
14. [Grafana Docs — Configure a legend](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-legend/): Legend visibility, mode, placement và series isolation.
15. [Grafana Docs — Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/): Table header, frozen columns, row height và pagination.
