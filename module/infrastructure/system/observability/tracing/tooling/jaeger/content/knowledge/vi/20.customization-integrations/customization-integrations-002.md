# Tùy chỉnh điều hướng, liên kết và các tùy chọn hiển thị trace

## Mục tiêu

Jaeger UI là giao diện để tìm trace, xem timeline, đọc span details và điều tra dependency. Trong môi trường nội bộ, người vận hành thường cần thêm liên kết tới runbook, log explorer hoặc hệ thống deployment; giới hạn khoảng thời gian và số kết quả Search; ưu tiên các tag quan trọng; hoặc nhúng trace view vào portal vận hành. Jaeger v2 hỗ trợ nhiều tùy chọn này thông qua cấu hình UI của Query extension và query parameters cho embedded mode.

Các tùy chỉnh chính gồm:

- Thêm menu và liên kết điều hướng tới tài liệu/runbook/hệ thống nội bộ.
- Tạo link từ process attributes, span tags, logs và trace metadata.
- Bật theme sáng/tối, Monitor, Dependencies và archive controls.
- Giới hạn max lookback và số kết quả Search.
- Điều chỉnh độ dài Trace ID hiển thị, thứ tự tag và critical path visualization.
- Ẩn một số điều khiển và nhúng Search/Trace page vào ứng dụng khác.

Jaeger v2 xây dựng trên OpenTelemetry Collector framework. Các tùy chỉnh giao diện được cấu hình trong `jaeger_query` extension, không phải trong OTLP receiver hoặc storage exporter. UI configuration thay đổi cách hiển thị và điều hướng; nó không thay đổi span đã thu thập, sampling policy, retention hay quyền truy cập dữ liệu ở storage.

Sau bài học, bạn có thể:

- Nạp JSON hoặc JavaScript UI config cho Jaeger Query.
- Thêm menu liên kết và dropdown cho tài liệu vận hành.
- Tạo link từ span metadata sang log/search systems bằng template.
- Chọn tag prefix, Trace ID display length và critical path behavior.
- Giới hạn Search controls theo nhu cầu của người dùng.
- Cấu hình embedded mode cho dashboard hoặc portal.
- Triển khai cấu hình an toàn, kiểm tra link và xử lý lỗi khởi động.

## UI configuration nằm ở đâu trong Jaeger v2?

Jaeger Query extension phục vụ HTTP/gRPC Query APIs và UI frontend. UI config file được chỉ định tại `extensions.jaeger_query.ui.config_file`. File có thể là JSON (`.json`) hoặc JavaScript (`.js`).

Ví dụ cấu hình Query extension:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    ui:
      config_file: /etc/jaeger/config-ui.json
    http:
      endpoint: 0.0.0.0:16686

service:
  extensions: [jaeger_query]
```

Đây là phần minh họa. Trong deployment thực tế, cần khai báo storage extension `primary`, receiver/exporter và các extension khác theo kiến trúc. Mount file UI config vào đúng path trong container và bảo đảm user chạy Jaeger có quyền đọc.

### JSON hay JavaScript?

| Định dạng | Khi nên dùng | Lưu ý |
|---|---|---|
| JSON | Menu, link patterns, theme, search limits và các tùy chọn tĩnh | Dễ review, validate và quản lý bằng ConfigMap |
| JavaScript | Cần custom analytics plugin hoặc logic tạo tracking plugin | Phải định nghĩa hàm top-level `UIConfig()` trả về object |

Với JavaScript config, nếu thiếu hàm `UIConfig()` ở top level, Query service sẽ không nạp được UI config khi khởi động. Chỉ dùng JavaScript khi thật sự cần tính năng mà JSON không đáp ứng.

## Tùy chỉnh menu điều hướng

Trường `menu` thêm liên kết vào global navigation. Các liên kết bổ sung được đặt về phía bên phải thanh điều hướng. Có thể khai báo một link độc lập hoặc nhóm nhiều link trong dropdown.

Ví dụ JSON:

```json
{
  "menu": [
    {
      "label": "Runbooks",
      "url": "https://runbooks.example.internal/observability",
      "anchorTarget": "_blank"
    },
    {
      "label": "Platform docs",
      "items": [
        {
          "label": "Tracing standards",
          "url": "https://docs.example.internal/tracing",
          "anchorTarget": "_blank"
        },
        {
          "label": "Incident process",
          "url": "https://docs.example.internal/incidents",
          "anchorTarget": "_blank"
        }
      ]
    }
  ]
}
```

Các trường thường dùng:

| Trường | Ý nghĩa |
|---|---|
| `label` | Nhãn hiển thị trong menu hoặc dropdown |
| `url` | Đích điều hướng; có thể là URL ngoài hoặc đường dẫn tương đối trong UI |
| `anchorTarget` | Target của link: `_self`, `_blank`, `_parent` hoặc `_top` |
| `items` | Danh sách link con trong một dropdown |

Nếu link dẫn tới hệ thống nội bộ, dùng hostname và path phù hợp với môi trường người dùng có thể truy cập. Không đặt URL localhost nếu trình duyệt của người dùng không chạy dịch vụ đó. Với link mở tab mới, đặt `_blank`; trong embedded mode có thể bật `forbidNewPage` để buộc link điều hướng trong ngữ cảnh hiện tại.

### Bật/tắt các mục điều hướng tích hợp

Một số menu tích hợp có thể bật/tắt bằng UI config:

```json
{
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 200
  },
  "monitor": {
    "menuEnabled": true
  },
  "archiveEnabled": true,
  "themes": {
    "enabled": true
  }
}
```

- `dependencies.menuEnabled`: hiển thị hoặc ẩn mục Dependencies; mặc định bật.
- `dependencies.dagMaxNumServices`: ngưỡng số service tối đa trước khi dependency DAG view bị tắt; mặc định 200.
- `monitor.menuEnabled`: hiển thị hoặc ẩn tab Monitor; mặc định tắt.
- `archiveEnabled`: hiển thị nút archive trace; mặc định tắt và yêu cầu Query service được cấu hình archive storage.
- `themes.enabled`: hiển thị nút chuyển light/dark theme; mặc định tắt.

Archive trace chỉ truy cập trực tiếp theo ID và không thể Search như trace trong primary storage. Bật nút archive mà chưa cấu hình archive storage không tạo ra một nơi lưu trữ mới.

Theme preference được lưu trong local storage của trình duyệt. Nếu chưa có lựa chọn được lưu, UI tôn trọng `prefers-color-scheme` của hệ điều hành. Việc bật theme toggle không thay đổi theme của dữ liệu trace.

## Tạo liên kết từ span metadata

`linkPatterns` tạo link ngay trong các vùng metadata của Jaeger UI. Đây là cách hữu ích để chuyển từ span sang log, release page, deployment record hoặc hệ thống điều tra khác mà không phải sao chép thủ công giá trị tag.

Một link pattern có các trường:

| Trường | Ý nghĩa |
|---|---|
| `type` | Vùng metadata: `process`, `tags`, `logs` hoặc `traces` |
| `key` | Tên attribute/tag/process/log cần biến thành link; không bắt buộc với `type: traces` |
| `url` | URL đích; có thể là URL ngoài hoặc relative path trong Jaeger UI |
| `text` | Tooltip mô tả link |

`url` và `text` hỗ trợ template interpolation dạng `#{field-name}`. UI thay giá trị từ metadata đang hiển thị vào template.

### Link từ tag sang log explorer

Ví dụ span có tag `request.id` hoặc `k8s.pod.name`. Có thể tạo link tới log explorer bằng tag `request.id` và thêm Trace ID của trace hiện tại:

```json
{
  "linkPatterns": [
    {
      "type": "tags",
      "key": "request.id",
      "url": "https://logs.example.internal/search?request_id=#{request.id}&trace_id=#{trace.traceID}",
      "text": "Mở log của request này"
    }
  ]
}
```

`trace.traceID` là trường trace được thêm prefix `trace.` khi dùng trong process/logs/tags pattern. Tag `request.id` phải thực sự tồn tại trong span. Nếu instrumentation không ghi tag đó, link không có dữ liệu cần thay thế.

### Link từ process metadata sang release page

Process metadata có thể chứa version hoặc deployment attributes. Ví dụ:

```json
{
  "linkPatterns": [
    {
      "type": "process",
      "key": "service.version",
      "url": "https://releases.example.internal/services/#{service.version}",
      "text": "Xem release của service"
    }
  ]
}
```

Trong thực tế, key phải khớp tên process attribute được UI hiển thị. Với OpenTelemetry resource, các giá trị như `service.version`, `service.name` hoặc `deployment.environment.name` có thể được đưa vào resource attributes tùy instrumentation và SDK. Kiểm tra span/process metadata thực tế trước khi tạo link.

### Link từ trace sang log theo thời gian

Pattern loại `traces` không cần `key`, vì template lấy các trường của trace:

```json
{
  "linkPatterns": [
    {
      "type": "traces",
      "url": "https://logs.example.internal/explore?from=#{startTime | add -60000000 | epoch_micros_to_date_iso}&to=#{endTime | add 60000000 | epoch_micros_to_date_iso}&trace_id=#{traceID}",
      "text": "Mở log quanh thời gian trace"
    }
  ]
}
```

Ví dụ mở rộng cửa sổ log thêm 60 giây trước và sau trace. `startTime` và `endTime` được tính bằng microseconds since epoch; formatting function chuyển chúng thành ISO date time để phù hợp với log explorer. Điều chỉnh khoảng đệm theo độ trễ ingest log và độ chính xác clock của hệ thống.

### Trường template của trace

Với `type: traces`, các trường được hỗ trợ gồm:

- `duration`
- `endTime`
- `startTime`
- `traceName`
- `traceID`

Các trường trace này cũng có thể được dùng trong `process`, `logs` hoặc `tags` pattern bằng cách thêm prefix `trace.`; ví dụ `trace.traceID` và `trace.startTime`.

### Formatting functions

Template có thể gọi formatting function theo cú pháp `#{field | function}` và nối nhiều function:

| Function | Tác dụng | Ví dụ |
|---|---|---|
| `epoch_micros_to_date_iso` | Chuyển epoch microseconds thành ISO date time | `#{endTime \| epoch_micros_to_date_iso}` |
| `add` | Cộng số nguyên vào giá trị số | `#{startTime \| add 60000000}` |
| `pad_start` | Đệm ký tự ở đầu chuỗi tới độ dài yêu cầu | `#{traceID \| pad_start 32 0}` |

Có thể chain function, ví dụ `#{startTime | add 60000000 | epoch_micros_to_date_iso}`. Kiểm tra đơn vị trước khi cộng offset; 60.000.000 microseconds tương đương 60 giây, không phải 60 milliseconds.

Link pattern chỉ tạo liên kết điều hướng. Nó không xác thực người dùng với hệ thống đích, không bảo đảm tag đã được ghi và không truyền quyền Jaeger sang log platform. Hệ thống đích vẫn phải có authentication/authorization riêng.

## Tùy chỉnh cách hiển thị trace

Jaeger UI có các tùy chọn để làm trace detail dễ đọc hơn và giúp người vận hành nhanh chóng nhìn thấy metadata quan trọng.

### Độ dài Trace ID hiển thị

`traceIdDisplayLength` điều khiển số ký tự Trace ID được hiển thị trong danh sách hoặc header. Giá trị mặc định là 7. Ví dụ:

```json
{
  "traceIdDisplayLength": 16
}
```

Tùy chọn này chỉ thay đổi phần ID được hiển thị. Nó không rút ngắn Trace ID trong storage, URL hoặc API. Khi cần sao chép ID đầy đủ, dùng chức năng copy hoặc xem ID đầy đủ theo giao diện/phiên bản đang chạy.

### Ưu tiên tag quan trọng

`topTagPrefixes` đưa các tag có prefix tương ứng lên cao hơn trong danh sách span tags:

```json
{
  "topTagPrefixes": ["http.", "db.", "rpc.", "messaging."]
}
```

Ví dụ các tag `http.response.status_code`, `db.system.name` hoặc `rpc.method` sẽ được ưu tiên hiển thị hơn các tag không thuộc prefix đã cấu hình. Tùy chọn này chỉ đổi thứ tự hiển thị, không thêm tag, không thay đổi giá trị và không sửa dữ liệu span.

### Critical path visualization

`criticalPathEnabled` bật hoặc tắt phần highlight critical path trong trace view. Mặc định là `true`.

```json
{
  "criticalPathEnabled": true
}
```

Critical path giúp nhận biết các operation góp phần vào tổng duration của trace. Nó hỗ trợ phân tích latency, nhưng không thay thế việc xem span timing, parent-child, links và dependency. Nếu trace có nhiều nhánh song song, không cộng duration của tất cả span để suy ra tổng thời gian request.

### Trace graph memory

Nếu trace graph gặp lỗi GraphViz memory như `Cannot enlarge memory arrays`, có thể điều chỉnh `traceGraph.layoutManagerMemory`. Giá trị nên là lũy thừa của 2; mặc định 16 MB thường đủ cho đa số trace.

```json
{
  "traceGraph": {
    "layoutManagerMemory": 33554432
  }
}
```

Ví dụ đặt 32 MiB. Chỉ tăng khi có bằng chứng lỗi memory của module layout; tăng giá trị không làm giảm số span hoặc đơn giản hóa trace. Trace quá lớn vẫn cần được xử lý bằng cách cải thiện instrumentation hoặc giới hạn góc nhìn điều tra.

## Giới hạn Search controls

UI config cho phép quản trị viên giới hạn các lựa chọn trên Search form:

```json
{
  "search": {
    "maxLookback": {
      "label": "2 Days",
      "value": "2d"
    },
    "maxLimit": 1500
  }
}
```

- `search.maxLookback`: giới hạn thời gian tối đa trong dropdown Lookback; các lựa chọn lớn hơn giá trị này không hiển thị.
- `search.maxLimit`: giới hạn số kết quả tối đa mà người dùng có thể yêu cầu từ Search input.

Đây là giới hạn ở giao diện Search. Không xem chúng là thay thế cho query limits, rate limits, authentication hoặc resource controls ở backend/proxy. Client tự gọi Query API có thể không chịu cùng giới hạn UI; cần cấu hình bảo vệ backend ở tầng phù hợp.

Chọn maxLookback theo retention và nhu cầu điều tra. Nếu storage chỉ giữ trace 7 ngày, cho UI tìm 90 ngày không mang lại dữ liệu. Ngược lại, đặt quá ngắn có thể cản trở incident investigation. Chọn maxLimit đủ cho thao tác thông thường, tránh để người dùng yêu cầu response lớn gây áp lực lên Query và storage.

## Cấu hình Monitor, Dependencies và Archive

### Monitor tab

Monitor tab hiển thị Service Performance Monitoring khi metrics backend và SPM pipeline đã được cấu hình. Có thể bật menu và tùy chỉnh empty state:

```json
{
  "monitor": {
    "menuEnabled": true,
    "docsLink": "https://docs.example.internal/observability/spm",
    "emptyState": {
      "mainTitle": "Service metrics chưa sẵn sàng",
      "subTitle": "Chưa có dữ liệu RED",
      "description": "Kiểm tra Span Metrics connector và metrics backend.",
      "info": "Liên hệ nhóm Observability nếu cấu hình đã đúng.",
      "alert": {
        "message": "Monitor cần metrics storage backend",
        "type": "info"
      }
    }
  }
}
```

`docsLink` thêm link trợ giúp trong Monitor. `emptyState` cho phép tùy chỉnh thông điệp khi không có monitoring data. Nó không tạo metrics backend hoặc tự sửa pipeline.

### Dependencies view

`dependencies.menuEnabled` điều khiển menu Dependencies. `dagMaxNumServices` đặt ngưỡng số service tối đa trước khi DAG view bị tắt. Nếu graph có quá nhiều node, cân nhắc giảm phạm vi truy vấn hoặc tăng ngưỡng sau khi kiểm tra hiệu năng browser và Query.

### Archive traces

`archiveEnabled: true` hiển thị nút archive trace. Query service phải có archive storage được cấu hình. Archive trace chỉ có thể mở trực tiếp theo Trace ID và không được tìm bằng Search thông thường. Nút UI không thay thế archive storage hoặc retention policy.

## Embedded mode cho dashboard và portal

Jaeger UI có embedded mode để tích hợp Search page hoặc Trace page vào một ứng dụng khác. Thêm query parameter bắt buộc `uiEmbed=v0` vào URL.

Search page:

```text
https://jaeger.example.internal/search?service=checkout-service&uiEmbed=v0
```

Trace page:

```text
https://jaeger.example.internal/trace/4bf92f3577b34da6a3ce929d0e0e4736?uiEmbed=v0
```

Embedded mode loại bỏ một số thành phần điều hướng để UI phù hợp với không gian hạn chế. Có thể kết hợp các query parameters sau:

| Parameter | Tác dụng |
|---|---|
| `uiEmbed=v0` | Bật embedded layout; bắt buộc |
| `uiSearchHideGraph=1` | Ẩn scatter plot phía trên Search results |
| `uiTimelineCollapseTitle=1` | Mặc định thu gọn trace header, ẩn summary và minimap trong trạng thái đầu |
| `uiTimelineHideMinimap=1` | Ẩn minimap hoàn toàn |
| `uiTimelineHideSummary=1` | Ẩn trace summary như số service |

Ví dụ nhúng trace detail với ít thành phần phụ:

```text
https://jaeger.example.internal/trace/{trace-id}?uiEmbed=v0&uiTimelineHideMinimap=1&uiTimelineHideSummary=1
```

Nếu UI config đặt `forbidNewPage: true`, các link target được điều chỉnh để không mở tab/window mới. Embedded mode chỉ thay đổi layout; người dùng vẫn cần quyền truy cập Jaeger và trace storage. Portal không nên coi việc ẩn navigation là cơ chế bảo mật.

## Tùy chỉnh analytics

Jaeger UI hỗ trợ analytics tracking tùy cấu hình:

- `tracking.gaID`: bật Google Analytics khi có tracking ID khác null.
- `tracking.trackErrors`: bật/tắt gửi error events nếu analytics tracker hợp lệ; mặc định true.
- `tracking.customWebAnalytics`: factory function cho custom analytics plugin, chỉ dùng trong JavaScript config.

Ví dụ JavaScript config tối giản:

```javascript
function UIConfig() {
  return {
    themes: {
      enabled: true,
    },
    menu: [
      {
        label: "Runbooks",
        url: "https://runbooks.example.internal/observability",
        anchorTarget: "_blank",
      },
    ],
    tracking: {
      customWebAnalytics: function (config, versionShort, versionLong) {
        return {
          init: function () {},
          isEnabled: function () {
            return true;
          },
          context: true,
          trackPageView: function (pathname, search) {},
          trackError: function (description) {},
          trackEvent: function (category, action, labelOrValue, value) {},
        };
      },
    },
  };
}
```

Đây là skeleton API; cần triển khai phần gọi analytics thực tế trong plugin. Trước khi bật tracking, xác định dữ liệu nào được gửi ra ngoài, chính sách privacy, consent, retention và yêu cầu pháp lý. Trace URL, search query hoặc error description có thể chứa thông tin nhạy cảm; không gửi nguyên payload trace hoặc tag values tới analytics bên thứ ba.

## Tắt điều khiển trong kịch bản embedding

Một số UI controls có thể tắt bằng config:

```json
{
  "disableFileUploadControl": true,
  "disableJsonView": true,
  "forbidNewPage": true
}
```

- `disableFileUploadControl`: ẩn/khóa control upload trace JSON; mặc định false.
- `disableJsonView`: ẩn tùy chọn JSON view trong trace page; mặc định false.
- `forbidNewPage`: ngăn link mở tab/window mới; mặc định false.

Các tùy chọn này giúp làm gọn UI hoặc giới hạn một số hành động trong embedded layout. Chúng không thay thế authentication, authorization, CORS policy, network policy hoặc kiểm soát dữ liệu ở backend.

## Ví dụ UI config tổng hợp

Ví dụ dưới đây kết hợp menu, link patterns, Search limits và trace display options trong một file JSON:

```json
{
  "themes": {
    "enabled": true
  },
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 200
  },
  "monitor": {
    "menuEnabled": true,
    "docsLink": "https://docs.example.internal/observability/spm"
  },
  "archiveEnabled": false,
  "menu": [
    {
      "label": "Observability",
      "items": [
        {
          "label": "Runbooks",
          "url": "https://runbooks.example.internal/tracing",
          "anchorTarget": "_blank"
        },
        {
          "label": "Service catalog",
          "url": "https://catalog.example.internal/services",
          "anchorTarget": "_blank"
        }
      ]
    }
  ],
  "search": {
    "maxLookback": {
      "label": "7 Days",
      "value": "7d"
    },
    "maxLimit": 500
  },
  "linkPatterns": [
    {
      "type": "tags",
      "key": "request.id",
      "url": "https://logs.example.internal/search?request_id=#{request.id}&trace_id=#{trace.traceID}",
      "text": "Open related logs"
    },
    {
      "type": "traces",
      "url": "https://logs.example.internal/explore?from=#{startTime | add -60000000 | epoch_micros_to_date_iso}&to=#{endTime | add 60000000 | epoch_micros_to_date_iso}",
      "text": "Open logs around this trace"
    }
  ],
  "traceIdDisplayLength": 16,
  "criticalPathEnabled": true,
  "topTagPrefixes": ["http.", "db.", "rpc."],
  "disableFileUploadControl": true,
  "disableJsonView": false,
  "forbidNewPage": false
}
```

Trước khi triển khai, thay toàn bộ domain ví dụ bằng endpoint thực tế, xác nhận tag `request.id` có trong span, và điều chỉnh maxLookback/maxLimit theo retention cùng capacity. Nếu bật archive, cấu hình archive storage riêng. Nếu bật Monitor, bảo đảm metrics backend đã hoạt động.

## Triển khai bằng container hoặc Kubernetes

### Container

Mount file JSON vào container rồi tham chiếu từ Query extension:

```bash
docker run --rm \
  -p 16686:16686 \
  -v ./config-ui.json:/etc/jaeger/config-ui.json:ro \
  -v ./jaeger.yaml:/etc/jaeger/jaeger.yaml:ro \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/jaeger.yaml
```

Ví dụ cần có `jaeger.yaml` hoàn chỉnh với storage và pipeline phù hợp. Dùng read-only mount để cấu hình UI không bị tiến trình Jaeger sửa đổi.

### Kubernetes ConfigMap

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-ui-config
  namespace: observability
data:
  config-ui.json: |
    {
      "themes": { "enabled": true },
      "menu": [
        {
          "label": "Runbooks",
          "url": "https://runbooks.example.internal/tracing",
          "anchorTarget": "_blank"
        }
      ],
      "traceIdDisplayLength": 16,
      "topTagPrefixes": ["http.", "db."]
    }
```

Mount ConfigMap vào path được khai báo trong `jaeger_query.ui.config_file`. Khi cập nhật ConfigMap, kiểm tra xem Query service có tự reload config hay cần restart/rollout; không giả định mọi phiên bản tự động hot reload. Dùng rollout có kiểm soát và xác nhận UI mới sau khi pod sẵn sàng.

Nếu file JavaScript config chứa custom analytics logic, quản lý nó như application code: review, versioning và kiểm tra trước rollout. Không nhúng secret vào UI config vì nội dung được gửi tới trình duyệt.

## Kiểm thử tùy chỉnh

Trước khi phát hành config cho toàn bộ người dùng:

1. Khởi động Jaeger Query với file config trong môi trường staging.
2. Kiểm tra log khởi động để xác nhận UI config được nạp.
3. Xác nhận menu link và dropdown hiển thị đúng.
4. Mở trace có tag/process metadata tương ứng để kiểm tra linkPatterns.
5. Kiểm tra URL template được thay giá trị đúng và thời gian được chuyển đổi đúng đơn vị.
6. Thử Search với lookback và limit lớn hơn ngưỡng cấu hình để xác nhận UI giới hạn input.
7. Kiểm tra theme toggle, Monitor, Dependencies và Archive theo cấu hình.
8. Mở embedded Search/Trace URL trong portal và kiểm tra layout.
9. Xác nhận các link ngoài không đưa dữ liệu nhạy cảm vào query string.
10. Thực hiện rollout và kiểm tra lại sau restart/pod replacement.

Một số tùy chọn chỉ ảnh hưởng UI. Ví dụ `traceIdDisplayLength` không thay ID trong API; `topTagPrefixes` không sửa span; `search.maxLimit` không thay thế backend query limits; `disableJsonView` không bảo vệ dữ liệu khỏi người đã có quyền gọi API trực tiếp.

## Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Query service không khởi động | JavaScript config thiếu `UIConfig()` hoặc JSON sai cú pháp | Kiểm tra log startup và validate file |
| UI không có menu tùy chỉnh | Sai `config_file` path, mount lỗi hoặc Query không nạp config | Kiểm tra container filesystem và extension config |
| Link pattern không xuất hiện | `type`/`key` không khớp metadata đang hiển thị | Mở span details và xác nhận attribute key thực tế |
| Link mở sai URL | Template field sai hoặc formatting function dùng sai đơn vị | Kiểm tra field, Trace ID và timestamp microseconds |
| Link sang log không tìm được bản ghi | Log chưa có cùng request ID hoặc time window quá hẹp | Kiểm tra propagation, log labels và offset thời gian |
| Trace ID hiển thị ngắn gây nhầm | `traceIdDisplayLength` chỉ rút gọn phần hiển thị | Lấy Trace ID đầy đủ từ trace detail/API |
| Tag quan trọng không lên đầu | Prefix không khớp tên tag hoặc cấu hình chưa được nạp | So sánh `topTagPrefixes` với tag keys |
| Critical path không hiển thị | `criticalPathEnabled` bị tắt hoặc trace thiếu timing/context cần thiết | Kiểm tra UI config và trace spans |
| Monitor tab không xuất hiện | `monitor.menuEnabled` false hoặc UI config cũ | Kiểm tra config và rollout Query |
| Monitor tab có nhưng không có dữ liệu | Metrics backend/SPM pipeline chưa hoạt động | Kiểm tra Span Metrics connector và metrics storage |
| Archive button không hoạt động | Chưa cấu hình archive storage trong Query | Kiểm tra Query storage archive backend |
| Search input không bị giới hạn như mong đợi | UI config chưa nạp hoặc client cache | Kiểm tra config path, restart/rollout và hard refresh |
| Embedded page vẫn có nút điều hướng mới | Thiếu `uiEmbed=v0` hoặc chưa bật `forbidNewPage` | Kiểm tra URL và UI controls config |
| Graph view lỗi memory | GraphViz memory limit quá thấp với trace/graph lớn | Kiểm tra lỗi và cân nhắc `traceGraph.layoutManagerMemory` |

Quy trình khoanh vùng:

1. Xác nhận Query extension đang đọc đúng `ui.config_file`.
2. Kiểm tra JSON/JavaScript syntax và quyền đọc file.
3. Đọc log Query service sau startup hoặc rollout.
4. Xác nhận metadata thực tế của span trước khi sửa link pattern.
5. Kiểm tra URL template, field prefix và formatting functions.
6. Kiểm tra các backend phụ thuộc riêng như metrics hoặc archive storage.
7. Kiểm tra query parameters embedded mode và proxy base path.
8. Thử trên một trace có dữ liệu đã biết trước khi mở rộng rollout.

## Thực hành có hướng dẫn

### Bài 1: thêm menu runbook

1. Tạo file JSON với một link Runbooks và một dropdown Platform Docs.
2. Nạp file qua `extensions.jaeger_query.ui.config_file`.
3. Khởi động Jaeger trong môi trường test.
4. Xác nhận menu hiển thị ở global navigation và link mở đúng đích.
5. Thử `anchorTarget` `_blank` và `_self`.

### Bài 2: link span sang log explorer

1. Instrument một service để ghi tag `request.id`.
2. Tạo link pattern `type: tags` cho key đó.
3. Mở trace và chọn span có tag.
4. Bấm link, xác nhận request ID và Trace ID được thay vào URL.
5. Thử trace không có tag để hiểu behavior khi thiếu metadata.

### Bài 3: tinh chỉnh trace detail

1. Đặt `traceIdDisplayLength` thành 16.
2. Đặt `topTagPrefixes` cho `http.` và `db.`.
3. Bật critical path.
4. Mở trace có HTTP và database spans.
5. Xác nhận thứ tự tag và highlight thay đổi mà span data không đổi.

### Bài 4: nhúng trace vào portal

1. Tạo URL `/trace/{trace-id}?uiEmbed=v0`.
2. Thử `uiTimelineHideMinimap=1` và `uiTimelineHideSummary=1`.
3. Tạo URL Search với `uiEmbed=v0&uiSearchHideGraph=1`.
4. Nhúng URL vào dashboard/portal trong môi trường test.
5. Bật `forbidNewPage` nếu portal yêu cầu không mở tab mới.
6. Xác nhận authentication và quyền truy cập vẫn được áp dụng.

**Kết quả mong đợi:** người dùng có thể đi từ trace sang runbook/log nhanh hơn, nhìn thấy tag quan trọng và mở trace trong portal với layout phù hợp.

## Checklist trước khi triển khai

- [ ] UI config được tham chiếu từ đúng `extensions.jaeger_query.ui.config_file`.
- [ ] JSON hoặc JavaScript config hợp lệ; JavaScript có `UIConfig()`.
- [ ] Menu links dùng URL mà trình duyệt người dùng truy cập được.
- [ ] Dropdown có ít nhất một item và nhãn rõ ràng.
- [ ] Link patterns dùng đúng `type` và metadata `key`.
- [ ] Template field và `trace.` prefix được kiểm tra trên trace thật.
- [ ] Timestamp template được xử lý theo microseconds.
- [ ] Link ngoài không làm lộ token hoặc dữ liệu nhạy cảm.
- [ ] `traceIdDisplayLength` không bị nhầm với ID đầy đủ trong storage/API.
- [ ] `topTagPrefixes` khớp với semantic attributes đang instrument.
- [ ] Search maxLookback/maxLimit phù hợp retention và capacity.
- [ ] Monitor/Dependencies/Archive chỉ bật khi backend tương ứng sẵn sàng.
- [ ] Embedded URLs có `uiEmbed=v0` và query parameters đúng.
- [ ] UI controls ẩn không bị xem là cơ chế bảo mật.
- [ ] ConfigMap/file mount có quyền đọc và rollout được kiểm soát.
- [ ] Đã kiểm thử menu, link, Search và trace view sau restart.

## Nguyên tắc ghi nhớ

Jaeger v2 tùy chỉnh giao diện qua `extensions.jaeger_query.ui.config_file`. Dùng `menu` để thêm điều hướng, `linkPatterns` để biến process/tags/logs/trace metadata thành liên kết động, và các trường như `traceIdDisplayLength`, `topTagPrefixes`, `criticalPathEnabled` để điều chỉnh trace view. `search.maxLookback` và `search.maxLimit` giới hạn các lựa chọn trong Search UI. Embedded mode dùng `uiEmbed=v0` cùng các query parameters để ẩn thành phần không cần thiết. Những thay đổi này chỉ điều chỉnh giao diện; authentication, quyền truy cập, storage, sampling và retention vẫn phải được cấu hình riêng.

## Tài liệu tham khảo

- [Jaeger v2 Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/) — JSON/JavaScript UI config, menu, linkPatterns, themes, search limits, trace display và embedded mode.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình `jaeger_query` extension và `ui.config_file`.
- [Jaeger v2 Features](https://www.jaegertracing.io/docs/2.23/features/) — trace view, service graphs và embedded UI.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — span attributes, events, resource metadata và trace identifiers.
