# Đọc và gửi metrics, logs, events qua API phù hợp

API giúp ứng dụng gửi số liệu, ghi lại sự kiện vận hành và đọc dữ liệu quan sát để kiểm chứng hệ thống. Để sử dụng đúng, cần chọn tín hiệu theo ý nghĩa, chọn operation theo tác vụ và kiểm tra kết quả sau khi dữ liệu đi qua các bước xử lý.

Một request được chấp nhận chưa đồng nghĩa dữ liệu đã xuất hiện trong query mong đợi. Một query trả 200 cũng chưa đồng nghĩa nó đã đọc đủ dữ liệu hoặc cùng phạm vi với dashboard.

Bài học dùng một tình huống giả định: service `checkout` trong môi trường `learning` gửi độ sâu hàng đợi, một log minh họa và một change event. Sau đó, ta đọc lại từng tín hiệu bằng API tương ứng. Những đoạn mã tạo dữ liệu mới chỉ dùng trong môi trường và công việc đã được phép.

## 1. Chọn loại tín hiệu theo câu hỏi

| Loại | Dữ liệu phù hợp | Câu hỏi điển hình |
| --- | --- | --- |
| Metric | Giá trị số theo thời gian và các chiều được kiểm soát | Hàng đợi lớn đến mức nào? |
| Log | Bản ghi mô tả chi tiết một hoạt động | Thành phần đã ghi nhận điều gì? |
| Event | Một thay đổi hoặc tình trạng vận hành có ý nghĩa | Có thay đổi cấu hình nào gần thời điểm bất thường? |

Trong ví dụ:

```text
Metric:
learning.checkout.queue_depth = 7
Ý nghĩa: 7 công việc trong hàng đợi tại thời điểm lấy mẫu.

Log:
Một bản ghi học tập mô tả lần lấy mẫu.
Ý nghĩa: thông tin ngữ cảnh, không thay thế chuỗi số liệu.

Change event:
Giới hạn hàng đợi mẫu thay đổi từ 10 thành 12.
Ý nghĩa: mốc thay đổi để đối chiếu.
```

Ba tín hiệu cùng nhắc đến checkout nhưng không phải ba bản sao của một dữ liệu.

Không gửi mọi request thành metric có tag request ID. Không dùng một log tự do thay cho metric cần tổng hợp có định nghĩa rõ. Cũng không tạo một event cho mọi dòng debug nếu nhu cầu chỉ là giữ chi tiết xử lý.

API là phương tiện vận chuyển. Thiết kế tín hiệu vẫn phải phù hợp câu hỏi và cách vận hành.

## 2. Phân biệt gửi, đọc và quản lý cấu hình

Trong cùng một nhóm API có thể có nhiều loại operation:

| Loại tác vụ | Ví dụ | Tác động |
| --- | --- | --- |
| Gửi dữ liệu | Submit metrics, Send logs, Post an event | Tạo dữ liệu quan sát |
| Đọc dữ liệu | Timeseries query, logs search, events search | Truy xuất kết quả theo phạm vi |
| Quản lý cấu hình | Sửa metadata, tag configuration, pipelines | Thay đổi cách hệ thống được cấu hình |

Đọc metadata của metric không phải đọc các điểm dữ liệu của metric. Tạo một cấu hình tag cũng không phải gửi một mẫu mới.

Tài liệu Metrics API phân biệt gửi dữ liệu, truy vấn và quản lý tags/metadata. [Metrics API](https://docs.datadoghq.com/api/latest/metrics/).

Vì vậy, câu “gọi API metrics” chưa đủ để người review biết automation đang làm gì. Ghi tên operation, method, host, path và tác động mong đợi.

Một POST cũng có thể là thao tác đọc: các API tìm kiếm dùng JSON body cho điều kiện phức tạp. Không suy ra mọi POST đều tạo tài nguyên hay mọi GET đều là phép kiểm tra không có dữ liệu nhạy cảm.

## 3. Ghép đúng host với operation

Ví dụ dưới đây chọn EU1 cho organization học tập. Nếu organization nằm ở site khác, dùng endpoint được tài liệu operation liệt kê cho site đó.

| Tín hiệu | Gửi | Đọc trong bài |
| --- | --- | --- |
| Metrics | `POST https://api.datadoghq.eu/api/v2/series` | `POST https://api.datadoghq.eu/api/v2/query/timeseries` |
| Logs | `POST https://http-intake.logs.datadoghq.eu/api/v2/logs` | `POST https://api.datadoghq.eu/api/v2/logs/events/search` |
| Events | `POST https://event-management-intake.datadoghq.eu/api/v2/events` | `POST https://api.datadoghq.eu/api/v2/events/search` |

Nguồn: [Submit Metrics](https://docs.datadoghq.com/api/latest/metrics/submit-metrics/), [Timeseries Query](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-data-across-multiple-products/), [Logs API](https://docs.datadoghq.com/api/latest/logs/) và [Events API](https://docs.datadoghq.com/api/latest/events/).

Điểm dễ nhầm là **host gửi và host đọc không luôn giống nhau**. Không dùng host search để gửi logs hoặc tự nối events intake vào API base chung.

Tài liệu Post an event v2 hiện chỉ rõ host `event-management-intake`; các client cũ có thể gửi tới endpoint đã deprecated trên host `api`. Khi dùng SDK, kiểm tra phiên bản hỗ trợ endpoint hiện hành. [Post an Event](https://docs.datadoghq.com/api/latest/events/post-an-event/).

Chọn đúng site còn phải đi cùng đúng organization và credentials. Không đổi site chỉ để tìm một host chấp nhận key.

## 4. Chuẩn bị ngữ cảnh trước khi chạy ví dụ

Cần có:

- Organization và site đích đã xác định.
- Một môi trường học tập hoặc phạm vi được phép ghi dữ liệu.
- Phương thức xác thực được operation và công cụ hỗ trợ.
- Quyền đọc các tín hiệu sẽ kiểm chứng.
- Quy ước tên và tags không lẫn với dữ liệu sản xuất.
- Nơi ghi kết quả kiểm tra không chứa secret hoặc raw payload nhạy cảm.

Các đoạn PowerShell dưới đây minh họa phương thức cặp key. `DD_API_KEY` và `DD_APP_KEY` phải được cung cấp qua cơ chế secret của phiên làm việc; không chép giá trị thật vào tài liệu.

Datadog hiện khuyến nghị Personal Access Token hoặc Service Access Token cho tích hợp mới thay cho application key; chọn phương thức phù hợp operation và công cụ. Những ví dụ key-based không có nghĩa mọi tích hợp mới phải tạo cặp key. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/#application-keys).

Đối với một phương thức khác, thay phần xác thực theo tài liệu; giữ đúng nội dung operation, site và schema. Không gửi token vào header API key để thử.

Phần chuẩn bị dùng chung:

```powershell
$ddApiBase = 'https://api.datadoghq.eu'
$ddLogsIntakeBase = 'https://http-intake.logs.datadoghq.eu'
$ddEventsIntakeBase = 'https://event-management-intake.datadoghq.eu'

if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY) -or
    [string]::IsNullOrWhiteSpace($env:DD_APP_KEY)) {
    throw 'Missing credentials for this key-based exercise'
}

$ddApiKeyHeaders = @{
    Accept = 'application/json'
    'DD-API-KEY' = $env:DD_API_KEY
}

$ddApiAppHeaders = $ddApiKeyHeaders.Clone()
$ddApiAppHeaders['DD-APPLICATION-KEY'] = $env:DD_APP_KEY

$ddStartedAt = [DateTimeOffset]::UtcNow
$ddMetricName = 'learning.checkout.queue_depth'
$ddTags = @(
    'env:learning'
    'service:checkout'
    'version:lab-1'
    'exercise:api-roundtrip'
)
```

Không in các hashtable headers ra console.

Ví dụ yêu cầu cả hai key vì gồm nhiều operation gửi và đọc. Điều đó không có nghĩa mọi request gửi telemetry đều cần application key.

## 5. Dùng một hàm gửi JSON nhỏ, không trộn schema

Hàm sau chỉ chuẩn bị HTTP POST với JSON. Payload vẫn do từng operation quyết định:

```powershell
function Invoke-DatadogJson {
    param(
        [Parameter(Mandatory)]
        [uri] $Uri,

        [Parameter(Mandatory)]
        [hashtable] $Headers,

        [Parameter(Mandatory)]
        [object] $Payload
    )

    $ddJson = ConvertTo-Json -InputObject $Payload -Depth 16 -Compress

    $ddInvoke = @{
        Method = 'Post'
        Uri = $Uri
        Headers = $Headers
        ContentType = 'application/json'
        Body = [System.Text.Encoding]::UTF8.GetBytes($ddJson)
        ErrorAction = 'Stop'
    }

    Invoke-RestMethod @ddInvoke
}
```

`-InputObject` giúp biểu diễn trực tiếp object/array được truyền vào. Dùng đủ JSON depth để các object lồng nhau không bị biến thành chuỗi biểu diễn của PowerShell.

Hàm này chưa triển khai retry, batching, persistence hoặc cơ chế vận hành hoàn chỉnh. Nó giữ ví dụ tập trung vào sự khác biệt giữa payload và endpoint.

Chỉ truyền các URL đích đã xác định. Không để một đầu vào tùy ý chọn host nhận headers có secret.

Các lời gọi dưới đây gán response vào biến. Không thêm lệnh in toàn bộ response như một bước mặc định trong CI.

## 6. Gửi metric: giữ đúng kiểu và ý nghĩa

Submit metrics v2 nhận danh sách `series`; mỗi series có tên, type và các point có timestamp/value. Timestamp gửi metric dùng Unix epoch **seconds**; type `3` là gauge. Nếu dùng count/rate, cần xác định interval theo schema. [Submit Metrics](https://docs.datadoghq.com/api/latest/metrics/submit-metrics/).

Trong bài, độ sâu hàng đợi là trạng thái tại thời điểm lấy mẫu, nên dùng gauge:

```powershell
$ddMetricAt = [DateTimeOffset]::UtcNow

$ddMetricPayload = @{
    series = @(
        @{
            metric = $ddMetricName
            type = 3
            points = @(
                @{
                    timestamp = $ddMetricAt.ToUnixTimeSeconds()
                    value = 7.0
                }
            )
            tags = $ddTags
        }
    )
}

$ddMetricAccepted = Invoke-DatadogJson -Uri "$ddApiBase/api/v2/series" -Headers $ddApiKeyHeaders -Payload $ddMetricPayload
```

Một số lựa chọn cần được quyết định trước khi nhân rộng:

| Thành phần | Quyết định trong ví dụ |
| --- | --- |
| Tên | Namespace `learning`, không ghi đè nghĩa metric có sẵn |
| Type | Gauge vì đo trạng thái tức thời |
| Value | Số, không phải chuỗi `"7 jobs"` |
| Timestamp | Thời điểm lấy mẫu, dùng đơn vị endpoint yêu cầu |
| Tags | Môi trường/service/phiên bản ổn định |
| Resources | Chỉ thêm khi có quan hệ tài nguyên phù hợp |

Không đổi metric type chỉ để làm request hết lỗi. Gauge, count và rate có ý nghĩa khác nhau khi tổng hợp.

Nếu một batch job đếm 120 tác vụ trong một cửa sổ, cần thiết kế loại metric và interval phù hợp; không tự coi 120 là “120 tác vụ mỗi giây”.

Đừng thêm customer ID, request ID hoặc UUID của từng lần chạy vào tags metric chỉ để tìm lại mẫu. Điều đó có thể tạo nhiều tổ hợp series mà không giúp câu hỏi vận hành.

## 7. Đọc metric bằng timeseries query

Timeseries query v2 dùng cấu trúc `data.attributes`, các named queries và formulas. Khoảng `from`/`to` của operation này dùng Unix epoch **milliseconds**, khác đơn vị timestamp gửi metric ở ví dụ trước. Operation yêu cầu quyền `timeseries_query`. [Query Timeseries Data](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-data-across-multiple-products/).

Tạo query đọc metric học tập:

```powershell
$ddMetricReadAt = [DateTimeOffset]::UtcNow

$ddMetricReadPayload = @{
    data = @{
        type = 'timeseries_request'
        attributes = @{
            from = $ddStartedAt.AddMinutes(-1).ToUnixTimeMilliseconds()
            to = $ddMetricReadAt.ToUnixTimeMilliseconds()
            queries = @(
                @{
                    data_source = 'metrics'
                    name = 'queue'
                    query = "avg:${ddMetricName}{env:learning,service:checkout}"
                }
            )
            formulas = @(
                @{
                    formula = 'queue'
                }
            )
        }
    }
}

$ddMetricRead = Invoke-DatadogJson -Uri "$ddApiBase/api/v2/query/timeseries" -Headers $ddApiAppHeaders -Payload $ddMetricReadPayload

[pscustomobject]@{
    Metric = $ddMetricName
    ResponseSeries = @($ddMetricRead.data.attributes.series).Count
}
```

Query `avg:` ở đây là lựa chọn minh họa. Khi có nhiều series, aggregation phải phù hợp câu hỏi: lấy trung bình độ sâu của các hàng đợi không có cùng ý nghĩa với cộng tổng độ sâu của chúng.

Đọc response theo schema, gồm series, timestamps và values tương ứng; không chỉ đếm response series rồi khẳng định đã nhận đúng giá trị.

Nếu ngay sau khi gửi chưa thấy dữ liệu, ghi lại thời điểm gửi, chờ trong phạm vi kiểm chứng đã chọn và thử lại có giới hạn. Mỗi lần đọc lại cần cập nhật `to` để cửa sổ phản ánh thời điểm thực tế.

Không lặp gửi metric liên tục chỉ để chờ graph xuất hiện. Điều đó trộn việc chẩn đoán đọc với việc tạo thêm dữ liệu.

## 8. Không trộn đơn vị thời gian giữa các operation

Trong cùng một bài đã có:

| Vị trí | Biểu diễn |
| --- | --- |
| Metric point gửi v2 | Epoch seconds |
| Cửa sổ timeseries query v2 | Epoch milliseconds |
| Cửa sổ logs/events search trong bài | Date math như `now-15m`, `now` |
| Timestamp change event trong bài | ISO 8601 có timezone |

Đơn vị do field và operation quyết định, không chỉ do số version.

Một quy ước tên biến có ích:

```text
sample_epoch_seconds
query_from_epoch_milliseconds
query_to_epoch_milliseconds
event_timestamp_iso8601
```

Khi dữ liệu không xuất hiện, kiểm tra thời gian trước khi mở rộng query hoặc quyền:

1. Đồng hồ nguồn có hợp lý không?
2. Thời điểm ghi nhận có nằm trong giới hạn nhận dữ liệu của API không?
3. Cửa sổ đọc có bao gồm thời điểm đó không?
4. Timezone có rõ không?
5. Có dùng nhầm seconds và milliseconds không?

API gửi dữ liệu không nên được mặc định là công cụ backfill tùy ý. Mỗi intake có giới hạn thời gian riêng; đọc tài liệu trước khi gửi dữ liệu cũ.

Một response accepted không phải bằng chứng rằng query đang nhìn đúng thời gian.

## 9. Gửi logs: dữ liệu có cấu trúc và host intake

Send logs v2 nhận logs qua host HTTP intake. Các trường reserved như `message`, `service`, `ddsource` và `ddtags` có vai trò riêng; `ddtags` trong payload là chuỗi tags. [Send Logs](https://docs.datadoghq.com/api/latest/logs/send-logs/).

Ví dụ gửi một log giả:

```powershell
$ddLogPayload = @(
    @{
        message = 'LEARNING_API_DEMO: queue depth sample recorded'
        service = 'checkout'
        ddsource = 'api-learning'
        ddtags = 'env:learning,version:lab-1,exercise:api-roundtrip'
    }
)

$ddLogAccepted = Invoke-DatadogJson -Uri "$ddLogsIntakeBase/api/v2/logs" -Headers $ddApiKeyHeaders -Payload $ddLogPayload
```

`ddsource` nên mô tả nguồn thực tế. Không đặt thành một integration quen thuộc chỉ để làm giao diện đẹp hơn nếu log không thuộc định dạng đó.

Trước khi gửi log thật, xác định nội dung được phép thu thập. Không dùng API như đường đi tắt để gửi raw request body, authorization headers hoặc dữ liệu khách hàng chưa được chuẩn bị.

Nếu log có cấu trúc, giữ tên trường nhất quán với quy ước của tổ chức. Nhiều cách đặt tên cho cùng ý nghĩa làm query và liên kết khó duy trì. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/).

Ví dụ không chứa timestamp trong message để tránh người đọc nhầm text thời gian với field timestamp đã được cấu hình xử lý. Với hệ thống thật, chọn cách nhận diện thời gian và parser phù hợp nguồn log.

## 10. Tìm logs bằng API search

Logs search dùng API host, không dùng logs intake. Operation trả kết quả có phân trang và yêu cầu quyền `logs_read_data`. [Search Logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/).

Ví dụ đọc một trang nhỏ:

```powershell
$ddLogReadPayload = @{
    filter = @{
        query = 'service:checkout env:learning "LEARNING_API_DEMO"'
        from = 'now-15m'
        to = 'now'
    }
    sort = '-timestamp'
    page = @{
        limit = 5
    }
}

$ddLogRead = Invoke-DatadogJson -Uri "$ddApiBase/api/v2/logs/events/search" -Headers $ddApiAppHeaders -Payload $ddLogReadPayload

[pscustomobject]@{
    Signal = 'logs'
    ReturnedInThisPage = @($ddLogRead.data).Count
}
```

Đây là phép đọc có giới hạn, không phải công cụ đếm toàn bộ logs phù hợp hoặc xuất cả organization.

Khi kiểm chứng, đọc các trường cần thiết trong môi trường phù hợp để xác nhận service, tags và message đã được xử lý đúng. Không chỉ thấy một log bất kỳ của checkout rồi kết luận bản gửi mẫu đã thành công.

Nếu response rỗng, lần lượt kiểm tra:

- Đúng site và organization chưa?
- Query có dùng đúng service/env đã gửi không?
- Cửa sổ có bao gồm thời điểm nhận/xử lý log không?
- Log đã đi qua pipeline nào?
- Index/storage và quyền đọc có phù hợp không?
- Có cơ chế loại bỏ hoặc thay đổi nội dung liên quan không?

Không mở query thành `*` trên mọi dữ liệu chỉ để chứng minh kết nối. Một marker giả và phạm vi nhỏ giúp kiểm chứng rõ hơn.


## 11. Gửi một change event có nội dung đủ để đối chiếu

Post an event v2 có các category `change` và `alert`, với attributes theo category. Ví dụ change dưới đây mô tả một thay đổi cấu hình; không dùng payload event v1 để gửi nguyên xi vào endpoint v2. [Post an Event v2](https://docs.datadoghq.com/api/latest/events/post-an-event/).

```powershell
$ddEventAt = [DateTimeOffset]::UtcNow

$ddEventPayload = @{
    data = @{
        type = 'event'
        attributes = @{
            category = 'change'
            integration_id = 'custom-events'
            title = 'LEARNING_API_DEMO: queue limit changed'
            message = 'Configuration change for the API learning exercise'
            timestamp = $ddEventAt.ToString('o')
            tags = $ddTags
            attributes = @{
                changed_resource = @{
                    name = 'checkout.learning.queue_limit'
                    type = 'configuration'
                }
                impacted_resources = @(
                    @{
                        name = 'checkout'
                        type = 'service'
                    }
                )
                prev_value = @{
                    limit = 10
                }
                new_value = @{
                    limit = 12
                }
            }
        }
    }
}

$ddEventAccepted = Invoke-DatadogJson -Uri "$ddEventsIntakeBase/api/v2/events" -Headers $ddApiAppHeaders -Payload $ddEventPayload

[pscustomobject]@{
    Signal = 'events'
    EventUid = $ddEventAccepted.data.attributes.attributes.evt.uid
}
```

Ví dụ dùng API key cùng application key theo phương thức cặp key được tài liệu operation minh họa. Không suy từ việc đây là intake rằng nó có cùng yêu cầu với metrics hoặc logs intake.

Giữ nội dung event theo đúng điều đã xảy ra:

| Thành phần | Ý nghĩa trong ví dụ |
| --- | --- |
| Title | Mô tả ngắn thay đổi mẫu |
| Timestamp | Thời điểm thay đổi, có timezone |
| Changed resource | Cấu hình đã thay đổi |
| Previous/new value | Hai trạng thái liên quan |
| Impacted service | Service liên quan trong tình huống |
| Tags | Phạm vi môi trường và bài thực hành |

Không biến message thành kết luận “thay đổi này đã gây lỗi” nếu mới chỉ biết hai việc xảy ra gần nhau.

Change Tracking dùng các mốc thay đổi để hỗ trợ đối chiếu với hoạt động của service. Sự xuất hiện trên timeline là bằng chứng về thay đổi được ghi nhận, còn quan hệ nguyên nhân cần điều tra tiếp. [Change Tracking](https://docs.datadoghq.com/change_tracking/).

Nếu response cung cấp UID, giữ định danh cần thiết theo schema để đối chiếu. Không mặc định mọi API tạo dữ liệu trả cùng field `id` ở cấp cao nhất.

## 12. Đọc events bằng search API

Events search v2 dùng API host và yêu cầu quyền `events_read`; kết quả có phân trang. [Search Events](https://docs.datadoghq.com/api/latest/events/search-events/).

```powershell
$ddEventReadPayload = @{
    filter = @{
        query = 'service:checkout env:learning exercise:api-roundtrip'
        from = 'now-15m'
        to = 'now'
    }
    sort = '-timestamp'
    page = @{
        limit = 5
    }
}

$ddEventRead = Invoke-DatadogJson -Uri "$ddApiBase/api/v2/events/search" -Headers $ddApiAppHeaders -Payload $ddEventReadPayload

[pscustomobject]@{
    Signal = 'events'
    ReturnedInThisPage = @($ddEventRead.data).Count
}
```

Events search dùng cú pháp tìm kiếm cho tags/facets theo `key:value` và attributes theo tiền tố `@`. [Events Search Syntax](https://docs.datadoghq.com/service_management/events/explorer/searching/).

Kiểm chứng event bằng nội dung phù hợp: category, tiêu đề, resource thay đổi, service, thời điểm và định danh nếu có. Một event khác cùng tag không chứng minh event mẫu đã tới.

Mẫu query dùng tags ổn định để tìm phạm vi nhỏ. Khi một bài thực hành đã chạy nhiều lần, đối chiếu thêm timestamp hoặc UID và nội dung để phân biệt các lần gửi.

Không dùng số lượng một trang event để tính tỷ lệ lỗi của hệ thống. Event thay đổi cấu hình không phải mẫu số request và không có cùng ý nghĩa với metric error count.

## 13. Accepted, được xử lý và tìm thấy là ba mốc khác nhau

Các operation gửi metrics, logs và event v2 trong ví dụ có response 202 theo tài liệu tương ứng. Đây là phản hồi tiếp nhận, không phải kết quả của query đọc lại. [Metrics Intake](https://docs.datadoghq.com/api/latest/metrics/submit-metrics/), [Logs Intake](https://docs.datadoghq.com/api/latest/logs/send-logs/), [Event Intake](https://docs.datadoghq.com/api/latest/events/post-an-event/).

Một mô hình kiểm chứng:

```text
Producer chuẩn bị payload
→ HTTP request tới đúng intake
→ request được tiếp nhận
→ các bước xử lý liên quan
→ dữ liệu khả dụng cho đường query phù hợp
→ query đúng phạm vi
→ người kiểm chứng diễn giải kết quả
```

Bài học không giả định ba loại tín hiệu có cùng pipeline hoặc cùng độ trễ xử lý.

Tách kết quả ghi nhận:

| Mốc | Bằng chứng |
| --- | --- |
| Đã gửi request | Client có thời điểm, đích và kết quả HTTP |
| Được tiếp nhận | Status/body phù hợp hợp đồng intake |
| Đã tìm thấy | API đọc trả dữ liệu mẫu phù hợp |
| Đúng ngữ nghĩa | Tags, thời gian, giá trị và nội dung khớp thiết kế |
| Đủ dữ liệu cho nhiệm vụ | Phân trang/cửa sổ/phạm vi đã đáp ứng nhu cầu |

Nếu chỉ có 202, ghi “đã được intake tiếp nhận” thay vì “dữ liệu đã hiển thị đúng trên dashboard”.

Nếu tìm thấy dữ liệu nhưng sai tags, việc vận chuyển có thể đã hoạt động trong khi thiết kế hoặc xử lý nội dung vẫn cần sửa.

Đối với logs, tài liệu mô tả trường hợp log quá lớn có thể bị cắt dù được chấp nhận. Vì vậy, status thành công không tự chứng minh toàn bộ nội dung dài đã được giữ nguyên. [Log Size and Truncation](https://docs.datadoghq.com/api/latest/logs/send-logs/).

## 14. Thiết kế một vòng gửi–đọc có giới hạn

Một lần kiểm chứng không nên biến thành vòng lặp tạo telemetry không dừng.

Cách tổ chức:

1. Ghi thời điểm bắt đầu và phạm vi bài thực hành.
2. Chuẩn bị payload nhỏ, giả lập và có tên/tags rõ.
3. Gửi số lượng đã xác định.
4. Lưu status cùng metadata cần thiết.
5. Đọc lại bằng query nhỏ theo thời gian và scope.
6. Nếu chưa thấy, chẩn đoán rồi thử đọc lại có giới hạn.
7. Ghi kết quả và dừng producer tạm thời nếu có.

Một phiếu kết quả:

```text
Signal:
Target site/organization:
Operation gửi:
Thời điểm và số mẫu gửi:
Kết quả tiếp nhận:
Operation đọc:
Cửa sổ/query:
Kết quả tìm thấy:
Trường đã đối chiếu:
Giới hạn/chưa kiểm chứng:
```

Không đặt một UUID mới vào tên metric cho mỗi lần thử. Với metrics, giữ namespace và tập tags được kiểm soát. Với logs/events, có thể sử dụng định danh thử nghiệm phù hợp nếu thật sự cần đối chiếu, trong khi vẫn quản lý dữ liệu đó theo chính sách.

Khi truy vấn lại, giữ phép kiểm tra có thể giải thích. Ví dụ chỉ đổi cửa sổ thời gian sau khi xác định thời điểm gửi, không đồng thời thay host, credentials, service và query.

Một vòng kiểm chứng đạt yêu cầu cần tìm được dữ liệu đúng, không chỉ tạo đủ request.

## 15. Giữ tags nhất quán nhưng không giả định tự liên kết mọi thứ

Unified Service Tagging dùng `env`, `service` và `version` để kết nối telemetry như metrics, logs và traces. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Trong bài:

```text
env:learning
service:checkout
version:lab-1
```

là ngữ cảnh được chọn nhất quán. Event còn có thông tin impacted service theo schema của nó.

Điều này giúp đặt các tín hiệu cạnh nhau để điều tra, nhưng không tự tạo trace hoặc span. Một log có tag service cũng không tự trở thành một APM trace.

Khi hệ thống có tracing, cần cơ chế truyền và ghi nhận trace context phù hợp nếu muốn liên kết tới một request cụ thể. Đừng bịa một trace ID để tạo cảm giác các tín hiệu đã liên thông.

Cần kiểm tra sau xử lý:

| Câu hỏi | Lý do |
| --- | --- |
| Service có cùng tên không? | Tránh tách một service thành nhiều cách viết |
| Environment có thống nhất không? | Tránh trộn learning với production |
| Version phản ánh điều gì? | Tránh dùng một nhãn không có ý nghĩa |
| Tags có còn sau pipeline không? | Kiểm tra đầu ra thực tế |
| Event gắn đúng resource/service không? | Không suy ra từ title |
| Có trường nào chứa dữ liệu ngoài nhu cầu không? | Giữ nội dung phù hợp |

Nhất quán không có nghĩa nhồi mọi tag vào mọi tín hiệu. Chọn các chiều cần cho câu hỏi và phù hợp đặc tính của từng loại dữ liệu.

## 16. Cardinality, dung lượng và phạm vi query là các chi phí khác nhau

Một thiết kế API có thể đúng về cú pháp nhưng tạo lượng dữ liệu không cần thiết.

Với custom metrics, tổ hợp tên metric và giá trị tags góp phần xác định các metric/series liên quan; thay đổi liên tục các chiều có thể làm tăng số tổ hợp. [Custom Metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

Ví dụ tránh:

```text
learning.checkout.queue_depth
tags:
  request_id:<new id every request>
  raw_url:<path containing customer id>
  user_email:<email>
```

Các chiều đó không cần để trả lời câu hỏi tổng hợp độ sâu hàng đợi trong bài.

Với logs, quan tâm số lượng bản ghi, kích thước và đường xử lý/lưu trữ. Với events, quan tâm tần suất các mốc có ý nghĩa; không tạo event cho mọi thao tác nhỏ nếu không có người sử dụng thông tin đó.

Với các API đọc, quan tâm phạm vi và tần suất query:

| Yếu tố | Cách thu hẹp có ý nghĩa |
| --- | --- |
| Thời gian | Chọn cửa sổ phục vụ nhiệm vụ |
| Tài nguyên | Lọc service/environment cần thiết |
| Kết quả | Chọn trang nhỏ cho kiểm tra kết nối |
| Chiều nhóm | Chỉ group theo câu hỏi |
| Tần suất | Không polling nhanh hơn nhu cầu |
| Output | Chỉ lưu dữ liệu thực sự cần |

Không đánh giá chi phí chỉ từ số HTTP requests. Một request lớn và một request nhỏ có thể tạo tác động khác nhau.

Đồng thời, đừng cắt scope đến mức kết quả không còn trả lời câu hỏi. Một error count chỉ có ích khi biết phạm vi và có mẫu số phù hợp nếu cần tính tỷ lệ.

## 17. Batching phải theo giới hạn của từng intake

Metrics, logs và events không có cùng payload envelope hoặc giới hạn. Không xây một batch chung trộn ba loại rồi gửi tới một endpoint bất kỳ.

Quy trình đóng batch:

```text
Chọn signal
→ gom các phần tử tương thích
→ kiểm tra schema và kích thước
→ gửi đúng intake
→ xử lý response theo hợp đồng
→ ghi trạng thái batch
```

Đối với logs, một array của các log là hình thức được API hỗ trợ. Đối với metrics, danh sách series có nhiều points theo schema. Đối với event minh họa, payload là một object `data` của operation đã chọn.

Khi triển khai producer thật:

- Đặt giới hạn số phần tử và số bytes theo endpoint.
- Không chỉ đếm ký tự nếu giới hạn tính bytes.
- Chọn thời gian flush phù hợp độ trễ mong muốn.
- Có cơ chế xử lý khi một phần tử không hợp lệ.
- Không khai báo compression header khi body chưa được nén.
- Tính kích thước theo yêu cầu nén/giải nén mà endpoint công bố.

Ví dụ học tập cố ý gửi ít dữ liệu; không dùng nó như cấu hình thông lượng sản xuất.

Khi cần throughput lớn, đánh giá collector, Agent, integration hoặc client có khả năng batching/buffering phù hợp trước khi tự xây mọi chức năng trong ứng dụng.

## 18. Retry không được làm sai ý nghĩa dữ liệu

Một request timeout không tự chứng minh server chưa tiếp nhận dữ liệu. Nếu gửi lại, có thể phát sinh bản ghi hoặc điểm dữ liệu lặp theo ngữ nghĩa của endpoint.

Tách tình huống:

| Loại | Hướng xử lý |
| --- | --- |
| Lỗi schema rõ ràng | Sửa payload; không lặp nguyên request vô hạn |
| Sai authentication/quyền | Sửa cấu hình phù hợp; không retry nhanh |
| Payload quá lớn | Chia đúng giới hạn |
| Rate limiting | Dùng thông tin response để giảm tần suất/chờ |
| Lỗi tạm thời hoặc timeout | Retry có giới hạn và xem xét khả năng lặp |
| Query trả rỗng hợp lệ | Kiểm tra scope/thời gian/xử lý, không coi là lỗi transport |

Datadog mô tả rate limits và các response headers liên quan; cần đối chiếu operation thay vì áp một quota cố định cho mọi API. [API Rate Limits](https://docs.datadoghq.com/api/latest/rate-limits/).

Một producer cần biết nó đang cam kết điều gì: chấp nhận khả năng mất mẫu, chấp nhận khả năng lặp, hay có cơ chế khác để đối soát. Không gọi mọi pipeline là “exactly once” chỉ vì client retry.

Nếu có field phục vụ correlation hoặc aggregation của một loại event, đọc đúng ngữ nghĩa field đó. Không tự xem nó như một idempotency key bảo đảm chống mọi lần gửi trùng của cả API.

Với công việc học tập, ghi số lần gửi thực tế. Khi tìm thấy hai logs giống nhau, kiểm tra liệu script đã chạy hai lần trước khi kết luận intake đã nhân đôi dữ liệu.

## 19. Phân trang và dữ liệu lớn khi đọc

Logs search và events search có cơ chế phân trang. Dùng cursor trả về theo schema để tiếp tục; không giả định tăng time range là cách thay cho đọc các trang còn lại. [Logs Search Pagination](https://docs.datadoghq.com/api/latest/logs/search-logs-post/), [Events Search Pagination](https://docs.datadoghq.com/api/latest/events/search-events/).

Một vòng đọc có kiểm soát cần xác định:

```text
Query và cửa sổ cố định:
Giới hạn trang/số phần tử/thời gian chạy:
Cursor hiện tại:
Điều kiện dừng theo endpoint:
Cách lưu kết quả:
Phần đã đọc và phần chưa đọc:
```

Nếu mỗi trang lại dùng một cửa sổ tương đối trượt theo hiện tại, việc đối soát có thể khó hơn. Với export hoặc công việc tái hiện, chọn cửa sổ cố định và quản lý trạng thái đọc.

Không viết một vòng lặp đơn giản với điều kiện “có data thì tiếp tục” mà bỏ qua cursor và điều kiện kết thúc. Nếu server trả cùng trang, vòng lặp đó có thể không tiến triển.

Timeseries query có cấu trúc và giới hạn riêng; không áp mô hình cursor logs vào mọi response metrics.

Nếu mục tiêu là lưu trữ logs dài hạn, xem cơ chế archive phù hợp thay vì tự coi list API là hệ thống archive. Tài liệu logs search cũng hướng người dùng tới khả năng archive cho nhu cầu đó. [Logs Search — Archiving Note](https://docs.datadoghq.com/api/latest/logs/search-logs-post/).

## 20. Chẩn đoán khi đã gửi nhưng chưa đọc được

Một trình tự có thể sử dụng:

```text
Đã gửi đúng operation?
→ đúng site/org?
→ request được tiếp nhận?
→ timestamp và cửa sổ đúng?
→ xử lý nội dung/tags đúng?
→ đường lưu/query đúng?
→ danh tính đọc có quyền?
→ response được parser đọc đúng?
```

Ví dụ cụ thể:

| Tình huống | Kiểm tra trước |
| --- | --- |
| Metric không thấy | Tên/type/tags, timestamp gửi và cửa sổ đọc |
| Metric có giá trị khác dự kiến | Aggregation, rollup, nhiều series và kiểu metric |
| Log accepted nhưng search rỗng | Query, time range, pipeline, index/storage và quyền |
| Log hiện nhưng thiếu phần cuối | Kích thước và hành vi xử lý/cắt nội dung |
| Event gửi lỗi | Host intake, phiên bản client, category và attributes bắt buộc |
| Event search thấy bản khác | Timestamp, tags, UID và nội dung thay đổi |
| API đọc trả 403 | Phương thức xác thực và quyền đọc cụ thể |
| Response có data nhưng script báo 0 | Schema và cách đọc field |
| API trả HTML | Host/redirect/proxy thay vì chỉ sửa JSON parser |

Giữ nguyên các phần đã có bằng chứng đúng để giảm số giả thuyết.

Nếu logs search trả 403, gửi thêm logs không giải quyết quyền đọc. Nếu metric gửi nhầm milliseconds, mở query ra nhiều năm không sửa được payload đã sai.

Khi cần hỗ trợ, cung cấp host, operation, status, thời điểm và mô tả payload đã loại dữ liệu nhạy cảm. Không gửi secret trong ảnh hoặc bản sao command.

## 21. API trực tiếp cần trách nhiệm vận hành của producer

Tự gửi HTTP có thể phù hợp với batch job, công cụ đặc thù hoặc một điểm tích hợp nhỏ. Nó cũng đặt trách nhiệm mới lên người xây producer:

| Trách nhiệm | Cần quyết định |
| --- | --- |
| Schema | Ai duy trì khi hợp đồng hoặc yêu cầu thay đổi? |
| Buffering | Khi mạng lỗi, giữ hay bỏ dữ liệu ở đâu? |
| Flush | Bao lâu gửi và khi nào kết thúc? |
| Retry | Giới hạn, backoff và tác động lặp |
| Credentials | Nguồn secret, scope và vòng đời |
| Data quality | Type, tags, timestamp và dữ liệu nhạy cảm |
| Cost | Số series, số bản ghi và tần suất |
| Quan sát producer | Gửi lỗi thì ai biết? |

Không nhất thiết gọi HTTP trực tiếp từ mọi request của ứng dụng. Chọn cách thu thập phù hợp tải và yêu cầu; Agent, SDK, integration hoặc collector có thể đáp ứng phần việc đó theo khả năng được hỗ trợ.

Tách lỗi telemetry khỏi nghiệp vụ theo thiết kế của hệ thống. Một điểm gọi API quan sát không nên vô tình tạo vòng chờ vô hạn trong luồng xử lý chính.

Nếu producer ghi log cho mọi lần gửi log, hãy tránh cơ chế tự thu lại chính log lỗi rồi gửi lặp không dừng. Ghi metadata và giới hạn thông báo theo nhu cầu vận hành.

## 22. Ghép các tín hiệu để trả lời câu hỏi điều tra

Sau khi đọc lại thành công, vẫn cần diễn giải:

```text
Metric:
Độ sâu hàng đợi thay đổi theo thời gian thế nào?

Log:
Có bản ghi liên quan trong cùng phạm vi không?

Change event:
Cấu hình nào được ghi nhận là đã thay đổi?
```

Không kết luận event thay đổi cấu hình gây ra độ sâu 7 chỉ vì cả hai xuất hiện gần nhau. Có thể cần thêm mẫu trước/sau, lưu lượng, cấu hình thực tế và dữ liệu của các thành phần liên quan.

Một ghi nhận tốt:

```text
Quan sát:
Đã đọc được metric học tập, log marker và change event.

Phạm vi:
Service checkout, env learning, cửa sổ đã ghi.

Giới hạn:
Đây là dữ liệu giả để kiểm chứng luồng API.
Chưa có bằng chứng về tác động của thay đổi lên hệ thống thật.
```

Mục đích là nối dữ liệu có thể kiểm chứng. Số lượng request API thành công không thay thế chất lượng kết luận vận hành.

## 23. Bài thực hành với sáu operation

Thực hiện trong môi trường được phép. Không cần chạy producer lâu dài hoặc tạo số lượng lớn để hoàn thành bài.

### Phần A — Lập bản đồ

Điền bảng cho site của môi trường:

| Signal | Operation gửi | Operation đọc | Đặc điểm cần giữ |
| --- | --- | --- | --- |
| Metrics | Submit metrics | Timeseries query | Type, tags, đơn vị thời gian |
| Logs | Send logs | Search logs | Intake/search, message, scope |
| Events | Post an event | Search events | Category, schema, change context |

Ghi cả host và path, không chỉ số phiên bản.

### Phần B — Chuẩn bị dữ liệu nhỏ

Dùng:

- Một gauge với tên học tập và tags ổn định.
- Một log có marker giả.
- Một change event của cấu hình học tập.

Không sử dụng secret, PII hoặc customer payload để làm nội dung kiểm tra.

### Phần C — Gửi và đọc lại

Với mỗi tín hiệu:

1. Ghi thời điểm và số lượng dự kiến.
2. Gửi một payload đúng schema.
3. Ghi kết quả HTTP theo công cụ sử dụng.
4. Đọc lại trong phạm vi nhỏ.
5. Đối chiếu các trường quan trọng.
6. Phân biệt accepted với found và verified.

Nếu chưa có quyền ghi, hoàn thành payload và phép kiểm tra dự kiến; không dùng organization khác chỉ để lấy một response thành công.

### Phần D — Giải thích một kết quả chưa đạt

Chọn một tình huống giả:

```text
A. Metric gửi được tiếp nhận nhưng query rỗng.
B. Log search trả 403.
C. Event client vẫn gọi host cũ.
D. Logs có nhiều hơn một trang.
```

Viết nguyên nhân cần kiểm tra và bước tiếp theo có thể phân biệt các giả thuyết. Không sửa nhiều lớp cấu hình cùng lúc nếu chưa có bằng chứng.

### Phần E — Kết thúc

Dừng các vòng gửi tạm thời nếu đã tạo. Ghi tên metric, tags, cửa sổ, số mẫu và nơi lưu kết quả theo phạm vi học tập.

Không giả định dừng producer tự xóa telemetry đã gửi. Việc lưu giữ dữ liệu tuân theo cơ chế của tín hiệu và organization.

Bài thực hành đạt mục tiêu khi sáu operation được chọn đúng, các payload được hiểu theo ý nghĩa và kết quả đọc được đối chiếu rõ ràng với dữ liệu đã gửi.
