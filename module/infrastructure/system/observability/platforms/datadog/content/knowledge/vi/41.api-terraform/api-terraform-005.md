# Quản lý monitor, dashboard, SLO và log configuration

Cấu hình observability là một phần của hệ thống vận hành. Một thay đổi nhỏ ở query monitor có thể làm mất cảnh báo; thay một filter logs có thể làm mất dữ liệu cần điều tra; thay SLI có thể làm số liệu độ tin cậy mang ý nghĩa khác. Dùng API và Terraform giúp những thay đổi này có định nghĩa, người chịu trách nhiệm và bằng chứng kiểm tra rõ ràng.

Bài học dùng dịch vụ giả lập `checkout-api` trong môi trường `lab` để quản lý bốn nhóm tài nguyên: monitor, dashboard, SLO và cấu hình logs. Các HCL là ví dụ giáo dục cho dự án đã cấu hình provider, credential và phiên bản phù hợp; chúng không được thực thi trong bài. Tên metric giả lập phải được thay bằng tín hiệu thực đã kiểm chứng trước khi dùng trong môi trường riêng.

## 1. Chọn nơi quản lý cấu hình và xác định ownership

API, UI và Terraform đều có thể thay đổi tài nguyên. Nếu cùng một tài nguyên bị nhiều công cụ chỉnh mà không có quy ước, cấu hình dễ bị ghi đè hoặc đổi qua lại.

Một thiết kế vận hành cần trả lời:

- Tài nguyên nào do Terraform quản lý, tài nguyên nào chỉ được đọc hoặc quản lý bằng quy trình khác?
- Repository/workspace và nhóm nào chịu trách nhiệm?
- Khi sửa khẩn cấp qua UI/API, ai cập nhật nguồn cấu hình sau đó?
- ID nào gắn với đối tượng đang vận hành và tài nguyên nào phụ thuộc vào nó?

Không dùng tên hiển thị làm định danh duy nhất. Hai monitor có thể tên gần giống nhau; tạo lại một dashboard cùng tiêu đề không làm các liên kết cũ tự trỏ sang ID mới.

### 1.1. Phân biệt định nghĩa, state và đối tượng ở Datadog

| Thành phần | Vai trò | Không nên suy ra |
| --- | --- | --- |
| HCL hoặc payload dự kiến | Mô tả trạng thái muốn có | Đối tượng từ xa đã giống định nghĩa |
| Terraform state | Ánh xạ resource address với đối tượng được quản lý | Mọi đối tượng trong organization đều đã được quản lý |
| Cấu hình tại Datadog | Trạng thái tài nguyên thực tế | Nó sẽ không bị automation ghi đè sau đó |
| Plan/diff | Thay đổi dự kiến từ lần kiểm tra cụ thể | Hành vi vận hành sau thay đổi chắc chắn đúng |
| Kiểm tra sau triển khai | Bằng chứng cấu hình và tín hiệu hoạt động | Mọi tài nguyên khác đều không bị ảnh hưởng |

### 1.2. Tiếp nhận tài nguyên có sẵn

Terraform hỗ trợ import đối tượng đã tồn tại vào workspace; cần ID/identity phù hợp cùng resource address và cấu hình đích. Import không thay cho việc viết/đối chiếu cấu hình mong muốn. [Import resources overview](https://developer.hashicorp.com/terraform/language/import).

Với một monitor đang chạy, trước hết xác định đúng ID và nguồn đang quản lý. Sau khi tiếp nhận, đọc plan để tìm thay đổi ngoài dự kiến. Không tạo resource mới cùng tên rồi xóa tài nguyên cũ để tránh tìm hiểu import, vì có thể làm đứt dashboard, SLO hoặc các runbook đang tham chiếu ID cũ.

## 2. Kiểm kê quan hệ phụ thuộc trước khi sửa

Bốn nhóm tài nguyên liên quan nhau nhưng không thay thế nhau:

| Nhóm | Mục đích chính trong ví dụ | Các yếu tố cần kiểm tra |
| --- | --- | --- |
| Monitor | Phát hiện tỷ lệ lỗi vượt ngưỡng | Query, scope, đơn vị, window, grouping, điều kiện và thông báo |
| Dashboard | Giúp quan sát và điều tra | Query widgets, biến lọc, đơn vị, thời gian và liên kết |
| SLO | Định nghĩa mục tiêu độ tin cậy theo SLI | Loại SLI, good/total hoặc monitor nguồn, target và time window |
| Logs configuration | Xử lý và chọn dữ liệu logs | Pipeline/filter/processors/order, index, exclusions, retention/quota |

Một chuỗi phụ thuộc có thể như sau:

```mermaid
flowchart LR
    A["Nguồn telemetry"] --> B["Metric hoặc log fields được sử dụng"]
    B --> C["Monitor"]
    C --> D["SLO dựa trên monitor nếu chọn loại đó"]
    B --> E["Dashboard"]
    D --> E
    F["Log pipelines / index policies"] --> G["Logs có thể tìm và dùng cho điều tra"]
    G --> E
```

Sơ đồ không nói mọi metric đều được tạo từ logs hoặc mọi SLO đều cần monitor. Nó giúp tìm tài nguyên có thể bị ảnh hưởng khi thay một nguồn hoặc định nghĩa.

Trong hồ sơ thay đổi, ghi tài nguyên trực tiếp và các consumer của nó. Với một monitor, kiểm tra SLO/composite monitor hoặc liên kết liên quan. Với một log processor, kiểm tra query và monitor đang dựa vào field được đổi.

## 3. Một quy trình API có thể kiểm tra và tái hiện

Không cần bắt đầu bằng một script tạo hàng loạt. Trước hết xây quy trình cho một tài nguyên thử:

1. Xác nhận organization/site, API host, credential và quyền của tác vụ.
2. Đọc cấu hình hiện tại theo đúng ID, cùng các quan hệ phụ thuộc cần biết.
3. Chuẩn bị định nghĩa mong muốn theo schema của endpoint.
4. So sánh những thuộc tính có ý nghĩa, chú ý các lists và thứ tự.
5. Kiểm tra payload/query bằng cơ chế được hỗ trợ cho loại tài nguyên đó.
6. Thực hiện thay đổi trong phạm vi được quản lý.
7. Đọc lại cấu hình và xác minh hành vi/tín hiệu cần thiết.
8. Lưu ID, phiên bản định nghĩa và kết quả để lần chạy sau biết update đối tượng nào.

### 3.1. Không sao chép nguyên GET response thành PUT body

Response có thể chứa ID, trạng thái tính toán, timestamp hoặc thuộc tính chỉ đọc. Payload ghi phải theo request schema của endpoint, không phải toàn bộ dữ liệu đã nhận từ GET.

Cũng không mặc định PUT cập nhật từng field giống một thao tác patch. Chẳng hạn API cập nhật log pipeline nêu rõ cấu hình hiện tại bị thay bằng cấu hình mới gửi lên. Nếu payload chỉ mang processor vừa sửa, các phần cấu hình khác có thể không còn như mong muốn. [Update a pipeline](https://docs.datadoghq.com/api/latest/logs-pipelines/update-a-pipeline/).

### 3.2. Tránh tạo trùng khi kết quả request chưa rõ

Nếu request tạo tài nguyên bị timeout, client có thể chưa biết server đã tạo xong chưa. Không retry POST vô hạn rồi coi mỗi lần là cùng một đối tượng. Đối chiếu kết quả, danh sách/ID được quản lý và trạng thái từ xa trước khi quyết định tạo thêm.

Không giả định mọi endpoint hỗ trợ cùng một cơ chế idempotency hoặc điều kiện cập nhật đồng thời. Dùng khả năng được tài liệu endpoint xác nhận; nếu không có, điều phối nguồn ghi và đọc lại trạng thái trước thao tác có phạm vi lớn.

### 3.3. Giữ thay đổi có thể đọc được

Với một lần sửa monitor, ghi query/threshold trước và sau. Với dashboard, ghi widget và scope bị tác động. Với logs, ghi cả thứ tự và tập event đi qua filter. Một payload JSON dài nhưng không cho thấy tác động không phải hồ sơ thay đổi dễ kiểm tra.

## 4. Quản lý monitor: định nghĩa và hành vi cảnh báo

Ví dụ metric giả lập `checkout.error_rate` là gauge có giá trị từ 0 đến 1. Ngưỡng `0.05` nghĩa là 5%, không phải 0,05% hoặc giá trị 5 trên thang 0–100. Đây chỉ là lựa chọn dữ liệu của bài, cần xác nhận đơn vị/tính toán của metric thật.

```hcl
resource "datadog_monitor" "checkout_errors" {
  name    = "[lab] checkout error rate"
  type    = "query alert"
  message = "Lab: kiểm tra tỷ lệ lỗi và đối chiếu logs/traces của checkout-api."

  query = "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:lab} > 0.05"

  monitor_thresholds {
    critical = 0.05
  }

  require_full_window = false
  include_tags        = true
  tags                = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

Resource `datadog_monitor` quản lý cấu hình monitor; query được provider validate trong plan trừ khi tắt validation. Schema và các tùy chọn phụ thuộc phiên bản provider được sử dụng. [datadog_monitor resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/monitor.md).

Ví dụ không có địa chỉ người nhận thật. Khi thiết kế cảnh báo sử dụng thực tế, bổ sung routing đã được xác nhận và thử đúng môi trường; không copy recipient từ một bài mẫu.

### 4.1. Những gì cần đọc trong diff

- Query có đúng service/env, metric và phép tổng hợp không?
- Ngưỡng trong query và cấu hình có nhất quán không?
- Có chuyển từ một điều kiện chung sang nhiều nhóm alert không?
- Cách xử lý thiếu dữ liệu, delay, lịch đánh giá hoặc renotify có thay đổi không?
- Recipient hoặc hướng dẫn điều tra có còn đúng không?

`require_full_window = false` là lựa chọn của ví dụ. Không coi nó là giá trị phù hợp cho mọi metric; quyết định dựa vào cách dữ liệu được gửi và hành vi đánh giá cần có.

### 4.2. Kiểm chứng sau thay đổi

Đọc lại query/ngưỡng/tags của đúng monitor ID. Đối chiếu giá trị bằng cùng scope, aggregation và cửa sổ; một điểm trên dashboard không tự chứng minh điều kiện monitor đã thỏa.

Nếu cần diễn tập alert, dùng tín hiệu và kênh thử đã kiểm soát. Xác minh cả trạng thái monitor và đường nhận thông báo. “Tài nguyên được tạo” và “cảnh báo tới đúng nhóm khi cần” là hai bằng chứng khác nhau.

## 5. Quản lý dashboard: giữ ý nghĩa của query và bộ lọc

Dashboard là cấu hình trình bày dữ liệu. Nó không tạo telemetry chỉ vì widget đã tồn tại. Một dashboard được áp dụng thành công vẫn có thể trống do sai metric, filter, quyền xem hoặc time range.

Ví dụ dưới dùng cùng metric giả lập và scope `lab` với monitor:

```hcl
resource "datadog_dashboard" "checkout" {
  title       = "[lab] checkout operations"
  description = "Dashboard thử cho checkout-api; query cố định ở env:lab."
  layout_type = "ordered"

  widget {
    timeseries_definition {
      title = "Checkout error rate, thang 0–1"

      request {
        formula {
          formula_expression = "error_rate"
        }
        query {
          metric_query {
            data_source = "metrics"
            name        = "error_rate"
            query       = "avg:checkout.error_rate{service:checkout-api,env:lab}"
            aggregator  = "avg"
          }
        }
      }
    }
  }

  tags = ["team:checkout"]
}
```

Cấu trúc `datadog_dashboard` theo API/schema hiện tại. Tài liệu provider hiện chỉ hỗ trợ team tags trên field `tags` của dashboard; không mặc định mọi resource nhận cùng bộ tags. [datadog_dashboard resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/dashboard.md).

### 5.1. Những thay đổi cần kiểm tra ngoài bố cục

Khi đổi một widget, kiểm tra query, formulas, đơn vị, aggregation và các biến template đang tác động. Một biểu đồ hiển thị lỗi giảm sau khi bỏ `env:prod` không chứng minh ứng dụng đã tốt hơn; nó có thể đang trộn thêm các môi trường khác.

Nếu thay một template variable, ghi rõ giá trị mặc định và trường hợp người dùng chọn nhiều giá trị. Giữ cả case truy vấn một service/env cụ thể để người điều tra biết kết quả nào đang được so sánh.

Không dùng layout hoặc tiêu đề widget như bằng chứng về dữ liệu. Tiêu đề “production latency” không đảm bảo query đang lọc production hoặc metric có đơn vị milliseconds.

### 5.2. Tiếp nhận và cập nhật dashboard lớn

Với dashboard đã có nhiều widgets, bắt đầu từ ID và cấu hình hiện tại, sau đó đối chiếu phần muốn quản lý. Tránh viết định nghĩa chỉ chứa widget mới rồi coi nó là bổ sung vào dashboard cũ.

Nếu dùng API, theo request schema của endpoint cập nhật; nếu dùng Terraform, đọc plan toàn bộ widget list và những default/provider changes. Không áp dụng hàng trăm dòng thay đổi không rõ lý do chỉ vì mục tiêu ban đầu là sửa một nhãn.

Sau thay đổi, mở dashboard bằng danh tính người dùng dự kiến, chọn time range có dữ liệu và kiểm tra liên kết tới monitor/SLO còn trỏ đúng ID. Quyền sửa dashboard và quyền đọc dữ liệu widget là những câu hỏi cần được xác minh riêng.

## 6. Quản lý SLO: không làm thay đổi ý nghĩa SLI ngoài dự kiến

Datadog có SLO dựa trên metrics, monitor và time slices. Metric-based SLO dùng tỷ lệ tổng good events trên total events; monitor-based SLO dựa vào uptime của monitor. Chọn loại theo định nghĩa độ tin cậy cần đo, không chọn chỉ vì đã có sẵn một monitor. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

### 6.1. Metric-based SLO minh họa

Giả sử ứng dụng gửi metric count `checkout.requests`, với `outcome:success` cho các request được coi là tốt. Bộ đếm tổng gồm cả những request tốt và không tốt trong cùng scope.

```hcl
resource "datadog_service_level_objective" "checkout_success" {
  name        = "[lab] checkout successful requests"
  type        = "metric"
  description = "Ví dụ: good requests / total requests trong môi trường lab."

  query {
    numerator   = "sum:checkout.requests{service:checkout-api,env:lab,outcome:success}.as_count()"
    denominator = "sum:checkout.requests{service:checkout-api,env:lab}.as_count()"
  }

  thresholds {
    timeframe = "30d"
    target    = 99.9
  }

  timeframe        = "30d"
  target_threshold = 99.9
  tags             = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

`datadog_service_level_objective` hỗ trợ query good/total cho metric SLO và thresholds tương ứng. Nếu chỉ định primary timeframe/target, chúng phải nhất quán với thresholds. [datadog_service_level_objective resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/service_level_objective.md).

Trước khi dùng, kiểm tra numerator là tập con đúng của denominator, cùng service/env và cùng cách đếm. Xác nhận hệ thống không ghi nhận một request hai lần hoặc bỏ sót loại kết quả quan trọng.

Khi không có lưu lượng, không tự gán kết quả 100% thành công trong báo cáo chỉ vì không thấy lỗi. Kiểm tra dữ liệu và hành vi hiển thị/tính toán của loại SLO được chọn.

### 6.2. Monitor-based SLO và quan hệ phụ thuộc

Nếu mục tiêu là đo thời gian monitor ở trạng thái tốt theo định nghĩa SLO, có thể tham chiếu monitor bằng biểu thức Terraform thay vì copy ID vào nhiều chỗ:

```hcl
resource "datadog_service_level_objective" "checkout_monitor_uptime" {
  name        = "[lab] checkout monitor uptime"
  type        = "monitor"
  monitor_ids = [tonumber(datadog_monitor.checkout_errors.id)]

  thresholds {
    timeframe = "30d"
    target    = 99.9
  }

  tags = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

Đây là lựa chọn SLI khác với good/total request SLO ở trên; không coi hai ví dụ là cùng một phép đo. Nếu triển khai cả hai cho bài thực hành, đặt tên và giải thích riêng.

Đổi query, grouping hoặc ngưỡng của monitor nguồn có thể làm định nghĩa “tốt” của SLO khác đi. Vì thế, một PR chỉ thay monitor vẫn cần người sở hữu SLO xem xét tác động.

### 6.3. Thay đổi và xóa SLO

Phân biệt sửa target/time window với sửa nguồn SLI. Lưu định nghĩa trước/sau, lý do và thời điểm để người đọc báo cáo hiểu những kết quả đang được so sánh.

Trước khi xóa, kiểm tra dashboard, SLO alerts và các tài liệu đang tham chiếu ID. Không bật tùy chọn force delete chỉ để vượt một lỗi dependency; trước hết phải giải quyết các consumer đó. Nếu thay bằng SLO mới, chuyển liên kết có kiểm chứng và ghi rõ mốc chuyển đổi, không hứa ID/lịch sử cũ tự được kế thừa.

## 7. Quản lý logs configuration theo từng lớp

“Cấu hình logs” gồm nhiều lớp, không chỉ một pipeline:

| Lớp | Điều khiển trong ví dụ | Tác động cần kiểm tra |
| --- | --- | --- |
| Pipeline và processors | Parse/remap/enrich log fields | Query và correlation sau xử lý |
| Pipeline order | Thứ tự các pipeline xử lý | Field được tạo/ghi lại và pipeline downstream |
| Index filter và index order | Log vào index nào | Tìm kiếm, retention/quota theo index |
| Exclusion filters | Log nào bị loại khỏi indexing | Khối lượng indexed và khả năng điều tra |
| Retention/quota | Cửa sổ lưu và giới hạn đã chọn | Khả năng truy vấn và usage |
| Archive/forwarding nếu có | Những bản sao/đích bổ sung | Quyền, dữ liệu và đường truy hồi riêng |

Một thay đổi tại một lớp không đảm bảo các lớp còn lại tự được cập nhật.

### 7.1. Custom pipeline thử để chuẩn hóa status

Ví dụ giả lập: collector đã cấp tags `service:checkout-api` và `env:lab`; log có field `app_level` với giá trị mức độ hợp lệ. Pipeline thử remap field đó thành status. Cần kiểm tra không có status remapper khác làm kết quả khác kỳ vọng trong topology đang dùng.

```hcl
resource "datadog_logs_custom_pipeline" "checkout" {
  name       = "[lab] checkout status normalization"
  is_enabled = true

  filter {
    query = "service:checkout-api env:lab"
  }

  processor {
    status_remapper {
      name       = "Use app_level as status"
      is_enabled = true
      sources    = ["app_level"]
    }
  }
}
```

Resource custom pipeline định nghĩa một pipeline hoàn chỉnh; thứ tự pipeline được quản lý bằng resource khác. Khi tạo hoặc gỡ pipeline, cần cập nhật quan hệ trong cấu hình thứ tự tương ứng. [datadog_logs_custom_pipeline resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_custom_pipeline.md).

Input giả lập cho phần body log:

```json
{
  "message": "checkout payment failed",
  "app_level": "error",
  "request_id": "demo-req-021"
}
```

Kỳ vọng là event trong scope có status được chuẩn hóa đúng và còn `request_id`/message cần điều tra. Thử thêm event ngoài scope, thiếu `app_level`, có status sẵn và trường hợp đi qua pipeline khác.

Không mặc định mọi processor đều ghi đè theo cùng quy tắc. Tài liệu pipelines mô tả những nhóm hành vi khác nhau, có first-write, last-write hoặc tùy `override_on_conflict` theo processor. Integration pipelines còn có tính chất read-only riêng. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

### 7.2. Pipeline order là cấu hình dùng chung của organization

API `PUT /api/v1/logs/config/pipeline-order` thay thứ tự hiện tại bằng danh sách mới. Logs được xử lý tuần tự, nên đổi order có thể làm nội dung/structure mà pipeline khác nhìn thấy thay đổi. [Update pipeline order](https://docs.datadoghq.com/api/latest/logs-pipelines/update-pipeline-order/).

Với Terraform, tài liệu yêu cầu dùng tối đa một `datadog_logs_pipeline_order` resource cho mỗi organization. Mỗi update thay toàn bộ order và có thể ghi đè cập nhật đồng thời từ UI/automation hoặc lượt Terraform khác. [datadog_logs_pipeline_order resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_pipeline_order.md).

Đừng để mỗi service workspace tự tạo một resource order với danh sách pipeline riêng. Điều phối một owner cho cấu hình dùng chung, đọc danh sách hiện tại và xem ảnh hưởng tới cả pipeline không thuộc service đang sửa.

Một số phiên bản hỗ trợ `ignore_unlisted_pipelines` để quản lý thứ tự tương đối của tập đã liệt kê. Tùy chọn đó không loại bỏ vấn đề cập nhật đồng thời; phải đọc đúng semantics của phiên bản và kiểm tra kết quả cuối.

### 7.3. Index và exclusion filter

Ví dụ index riêng cho phạm vi thử, chỉ sử dụng khi organization cho phép retention tương ứng:

```hcl
resource "datadog_logs_index" "checkout_lab" {
  name           = "checkout-lab"
  retention_days = 7

  filter {
    query = "service:checkout-api env:lab"
  }

  exclusion_filter {
    name       = "Reduce lab debug indexing"
    is_enabled = false

    filter {
      query       = "status:debug"
      sample_rate = 0.90
    }
  }
}
```

Trong schema này, `sample_rate` là tỷ lệ bị loại khi exclusion filter hoạt động: `0.90` là loại 90% phần khớp, không phải giữ 90%. Ví dụ để filter chưa bật để người thực hành kiểm chứng phạm vi trước. Tên index không sửa tại chỗ được; đổi tên có thể tạo index mới theo provider. [datadog_logs_index resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_index.md).

Log vào index đầu tiên có filter khớp, nên tạo index mới chưa chứng minh log đã route tới đó nếu một index trước đó bắt hết. Exclusion khỏi index không đồng nghĩa ngừng ingest: các đường như Live Tail, metrics từ logs hoặc archives còn tùy cấu hình tương ứng. Retention phải phù hợp những giá trị organization được phép sử dụng. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Sau khi bật một exclusion trong môi trường thử, so sánh đúng loại logs và khoảng thời gian, không yêu cầu một mẫu nhỏ có tỷ lệ chính xác tuyệt đối. Kiểm tra log error/critical cần điều tra không vô tình nằm trong phạm vi bị loại.

## 8. Triển khai theo một lần thay đổi có thể kiểm tra

Không dùng một chuỗi apply rộng làm phép thử đầu tiên cho tất cả tài nguyên. Chọn phạm vi lab, có dữ liệu giả lập và mục tiêu xác minh cụ thể.

### 8.1. Chuẩn bị dự án và đầu vào

Dự án cần provider `DataDog/datadog` với phiên bản được kiểm nghiệm, cấu hình API host đúng site và credential được nạp qua cơ chế secret phù hợp. Chọn quyền đọc/ghi theo toàn bộ resources/data sources thực tế; không đưa secret vào HCL, output hoặc log plan.

Kiểm tra định nghĩa metric/attributes trước khi triển khai các query mẫu. Việc Terraform chấp nhận một tên metric không chứng minh metric đó đang có dữ liệu hoặc được đo đúng cách.

Với resource đã tồn tại, tiếp nhận đúng ID vào state thay vì tạo bản sao. Một import block minh họa cho monitor có sẵn:

```hcl
import {
  to = datadog_monitor.checkout_errors
  id = "123456789"
}
```

ID trên chỉ là ví dụ; destination resource phải được định nghĩa và đối chiếu trước khi áp dụng import trong workspace đúng. Không import cùng một đối tượng vào nhiều nơi cùng có ý định quản lý nó. [Import resources overview](https://developer.hashicorp.com/terraform/language/import).

### 8.2. Kiểm tra cấu hình và plan

Một lượt kiểm tra trong dự án thử có thể gồm:

```text
terraform init
terraform fmt -check
terraform validate
terraform plan -out=reviewed.tfplan
```

Các lệnh là trình tự minh họa, không được chạy tự động trong bài. Chúng cần đúng working directory, backend/workspace và credential của môi trường thử.

Theo hành vi mặc định, plan đọc remote objects, so sánh với cấu hình và đề xuất thay đổi; plan không thực hiện những thay đổi được đề xuất. Có thể lưu plan để áp dụng chính tập thay đổi đã kiểm tra. [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

Khi đọc plan, ưu tiên các điểm:

- Có resource nào bị destroy hoặc replace ngoài mục tiêu không?
- ID và workspace có khớp tài nguyên đã kiểm kê không?
- Có query/filter nào mở scope từ một service/env ra toàn organization không?
- Có lists processors/widgets/order bị rút gọn hoặc thay vị trí ngoài dự kiến không?
- Có monitor/SLO dependency bị đổi, mất recipient hoặc thay đơn vị không?
- Có thay retention, exclusions hoặc quota làm khác cửa sổ dữ liệu cần điều tra không?

Nếu plan chứa thay đổi không giải thích được, điều tra nguồn của chúng trước khi áp dụng. Không bỏ qua chỉ vì các resource chính đều hiện “update in-place”. Một update tại chỗ vẫn có thể làm monitor mất cảnh báo hoặc pipeline xử lý sai.

### 8.3. Kiểm tra trước lúc áp dụng

Xác nhận không có thay đổi đồng thời làm kế hoạch đã xem không còn phù hợp, nhất là pipeline order dùng chung. Nếu cần làm lại plan, kiểm tra lại tập thay đổi mới; không dùng nhận xét về một speculative plan cũ làm bằng chứng cho mọi lần chạy sau.

Trong quy trình đã được cho phép triển khai, áp dụng tập thay đổi đã được kiểm tra và lưu kết quả theo resource ID. Nếu có lỗi một phần, kiểm tra những tài nguyên đã thay đổi và trạng thái hiện tại trước lần chạy tiếp theo. Không coi mọi thao tác đã được rollback chỉ vì job trả exit code lỗi.

### 8.4. Đọc lại cấu hình và kiểm chứng dữ liệu

| Tài nguyên | Đọc lại cấu hình | Bằng chứng hành vi |
| --- | --- | --- |
| Monitor | Query, threshold, scope, routing và ID | Điều kiện/trạng thái và notification thử đúng thiết kế |
| Dashboard | Widget list, query, variables, liên kết | Người dùng dự kiến xem được dữ liệu đúng scope/đơn vị |
| SLO | Type, query hoặc monitor IDs, target/window | SLI có dữ liệu và diễn giải đúng với phép đo đã chọn |
| Pipeline | Filter, processors, enabled và order | Bộ log thử có fields đúng, event ngoài scope được giữ như dự kiến |
| Index | Filter, order liên quan, exclusions và retention/quota | Logs vào đúng nơi, tập cần giữ vẫn truy vấn được |

Một plan tiếp theo không có diff giúp phát hiện sự nhất quán cấu hình ở phạm vi provider quản lý. Nó không thay thế các phép kiểm tra hành vi trong bảng.

## 9. Xử lý drift và thay đổi khẩn cấp

Drift là khác biệt giữa cấu hình mong muốn/được quản lý với đối tượng từ xa. Nó có thể đến từ sửa UI, API của công cụ khác, thay default hoặc nâng phiên bản provider.

Không mặc định mọi drift đều phải bị ghi đè. Trước tiên xác định vì sao thay đổi xảy ra: sửa khẩn cấp hợp lệ, thay đổi không chủ đích hay một hệ thống khác đang có quyền quản lý cùng đối tượng.

### 9.1. Khi cần sửa khẩn cấp qua UI/API

Ghi ID, thời gian, actor, cấu hình trước/sau và lý do. Sau khi hệ thống ổn định, đối chiếu nguồn Terraform và cập nhật để giữ thay đổi hợp lệ hoặc hoàn nguyên theo quyết định có owner rõ ràng.

Nếu bỏ qua bước này, lần apply sau có thể đưa cấu hình cũ trở lại. Một monitor được chỉnh đúng trong UI nhưng HCL còn ngưỡng sai vẫn chưa có nguồn cấu hình thống nhất.

Audit Trail và lịch sử CI/CD có thể hỗ trợ nối thay đổi với lần chạy và người chịu trách nhiệm. Giữ các liên kết/bằng chứng thay vì sao chép secret hoặc dữ liệu nhạy cảm vào ghi chú.

### 9.2. Với cấu hình dùng chung

Thứ tự pipelines, indexes và những cấu hình chung cần điều phối ngoài phạm vi một service workspace. Khóa một state không tự giải quyết được một nhóm khác đang sửa qua state khác hoặc UI.

Thiết kế ownership cho danh sách dùng chung và một quy trình cập nhật có đọc lại trạng thái. Nếu chỉ muốn thay pipeline của checkout, tách định nghĩa pipeline khỏi quyền thay thứ tự toàn tổ chức khi kiến trúc/quy trình hỗ trợ.

Không dùng một tùy chọn ignore để che các khác biệt chưa hiểu. Cần biết field nào cố ý được quản lý ngoài Terraform, vì sao và bằng chứng nào đảm bảo cấu hình tổng vẫn đúng.

### 9.3. Nâng phiên bản provider có chủ đích

Ghim phiên bản đã kiểm nghiệm và đọc tài liệu/release notes tương ứng khi nâng cấp. Sau nâng cấp, xem plan đầy đủ cho các resources đang quản lý trước khi gộp với một thay đổi nghiệp vụ lớn.

Một field thay default hoặc cách chuẩn hóa JSON có thể tạo diff rộng. Phân biệt thay đổi biểu diễn với thay đổi có ý nghĩa, nhưng không bỏ toàn bộ diff khi chưa biết phần nào thuộc loại nào.

## 10. Xóa, thay thế và khôi phục

Xóa tài nguyên observability có thể làm mất khả năng phát hiện hoặc truy vết dù ứng dụng vẫn chạy. Trước thao tác, kiểm tra consumer và cách chuyển chúng sang tài nguyên mới nếu cần.

### 10.1. Monitor, dashboard và SLO

Nếu monitor đang được SLO hoặc composite monitor tham chiếu, xử lý những phụ thuộc đó trước. Nếu SLO xuất hiện trên dashboard hoặc có alert liên quan, cập nhật consumer và kiểm tra kết quả khi chuyển đổi.

Tùy chọn force delete không thay cho việc kiểm kê dependency. Một tài nguyên mới có cùng tên không có nghĩa các consumer cũ đã đổi sang ID mới.

Khi revert HCL, đọc plan khôi phục để biết sẽ sửa tại chỗ hay tạo lại đối tượng. Revert code không bảo đảm mọi ID, lịch sử và đường liên kết sẽ được khôi phục như trước.

### 10.2. Logs indexes và dữ liệu

Theo tài liệu Log Indexes, index đã xóa không thể được tạo lại với cùng tên; logs trong index đã xóa không còn khả dụng để truy vấn theo cách mô tả của sản phẩm. Không dùng xóa/tạo lại như một cách đổi cấu hình thông thường. [Delete indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/#delete-indexes).

Đổi exclusion hoặc retention còn ảnh hưởng dữ liệu mà lần điều tra sau có thể tìm thấy. Không giả định revert filter sẽ làm những logs không được index trước đó tự xuất hiện trở lại. Nếu có archive, việc truy hồi là một đường vận hành riêng cần được xác minh.

### 10.3. Giữ đường khôi phục thực tế

Ghi trạng thái trước thay đổi, commit/payload đã dùng, các IDs và owner. Chọn cách khôi phục theo tác động: trả query/ngưỡng, phục hồi thứ tự, chuyển consumer hoặc sửa schema nguồn.

Sau khôi phục, chạy lại bộ kiểm chứng. “API trả thành công” hoặc “apply xong” chưa xác nhận dashboard có dữ liệu, monitor có alert hay log fields đã được chuẩn hóa như trước.

## 11. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Kiểm tra tiếp |
| --- | --- |
| Monitor được tạo nhưng không cảnh báo | Query/đơn vị/window/grouping, dữ liệu, trạng thái, missing data và routing |
| Dashboard tạo được nhưng trống | Metric tồn tại, scope, variables, time range và quyền đọc dữ liệu |
| SLO sai tỷ lệ kỳ vọng | Type, định nghĩa good/total, filter, monitor nguồn và denominator |
| Custom pipeline có ID nhưng log chưa đổi | Enabled, filter, vị trí/order và các processor khác có xung đột |
| Index mới không nhận log | Index nào khớp trước, filter, exclusions/quota và cách tìm đúng khoảng thời gian |
| Apply muốn tạo tài nguyên cùng tên đã có | Đúng org/workspace/state chưa, đã import đúng ID chưa? |
| Pipeline order đổi ngoài mục tiêu | Resource dùng chung có nhiều owner/writer, danh sách đầy đủ và cập nhật đồng thời |
| 403 chỉ ở một loại resource | Endpoint/quyền, credential type, owner và restrictions của tài nguyên |
| 409 hoặc lỗi dependency khi xóa | Những tài nguyên đang tham chiếu, thay đổi đồng thời và điều kiện API |
| Sửa UI xong lần sau bị đưa lại giá trị cũ | Nguồn Terraform/IaC, commit, runner và plan của lần chạy kế tiếp |

Giữ bằng chứng theo resource, request và thời điểm. Không giải quyết một lỗi cấu hình bằng cách tắt validation hoặc mở credential Admin cho mọi job mà chưa xác định endpoint và nguyên nhân.

## 12. Bài thực hành theo một gói cấu hình nhỏ

Trong môi trường riêng, thiết kế một gói gồm monitor thử, dashboard một widget, một loại SLO đã chọn và pipeline/index logs có phạm vi hẹp. Chuẩn bị tín hiệu tổng hợp và logs giả lập để biết trước kết quả cần có.

### Bước 1 — Lập hồ sơ

Ghi organization/site, provider version, credential owner, tài nguyên có sẵn và resource mới. Chọn nguồn quản lý cho từng đối tượng, liệt kê dependency và owner của cấu hình logs dùng chung.

### Bước 2 — Chuẩn bị định nghĩa

Thay metric giả lập bằng dữ liệu lab đã xác minh. Với SLO, chọn metric-based hoặc monitor-based và giải thích vì sao. Với logs, lập input/output cho các case đúng scope, ngoài scope, thiếu field và có field xung đột.

### Bước 3 — Kiểm tra plan và thực hiện trong phạm vi được phép

Kiểm tra schema và plan; giải thích từng create/update/replace/delete. Nếu tiếp nhận tài nguyên có sẵn, import đúng ID rồi kiểm tra diff trước khi thay đổi chức năng.

Khi triển khai trong môi trường thực hành, lưu resource IDs và kết quả từng bước. Với lỗi một phần, đọc trạng thái hiện tại trước khi tiếp tục.

### Bước 4 — Xác minh và tạo một thay đổi nhỏ

Dùng bảng kiểm chứng sau triển khai cho cả bốn nhóm tài nguyên. Sau đó thay đúng một yếu tố, chẳng hạn tiêu đề widget hoặc ngưỡng monitor thử, và quan sát plan chỉ thể hiện thay đổi có thể giải thích được.

Diễn tập một drift có kiểm soát trên tài nguyên thử, đọc plan và quyết định giữ hay trả lại thay đổi. Ghi nguồn cấu hình cuối cùng và xác minh lần chạy sau không đưa hệ thống về trạng thái ngoài ý muốn.

### Hồ sơ bàn giao

Hồ sơ gồm tài nguyên/ID, owner, nguồn quản lý, dependency, phiên bản định nghĩa/provider, phạm vi thay đổi, kết quả cấu hình và bằng chứng hành vi. Với logs, ghi rõ pipeline/index order, exclusions và những đường dữ liệu chưa được thử.

Mục tiêu là người tiếp nhận có thể sửa một tài nguyên mà hiểu các consumer liên quan, đọc được thay đổi dự kiến và xác minh hệ thống sau đó. API và Terraform làm việc quản lý lặp lại được; chất lượng vận hành đến từ định nghĩa đúng tín hiệu, ownership rõ ràng và kiểm tra dữ liệu thực tế.