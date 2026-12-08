# Cấu hình UI bằng tệp riêng và tham chiếu trong jaeger_query

Jaeger v2 cho phép tùy biến giao diện Jaeger UI bằng một tệp cấu hình riêng. Tệp này điều khiển các mục như menu điều hướng, giới hạn tìm kiếm, theme sáng/tối, tab Dependencies và Monitor, liên kết từ span sang hệ thống log, cách hiển thị trace ID và một số thành phần dùng khi nhúng UI vào ứng dụng khác.

Tệp UI là cấu hình phía giao diện, tách biệt với YAML cấu hình pipeline của Jaeger. YAML của tiến trình Query chỉ khai báo đường dẫn tới tệp UI thông qua `extensions.jaeger_query.ui.config_file`. Cách tổ chức này giúp nhóm vận hành quản lý cấu hình backend và trải nghiệm giao diện riêng, đồng thời có thể mount cùng một tệp vào nhiều Query replica.

## 1. Hai lớp cấu hình khác nhau

Jaeger v2 sử dụng YAML theo mô hình OpenTelemetry Collector để khai báo receiver, processor, exporter, connector và extension. Trong đó, extension `jaeger_query` chạy HTTP/gRPC Query API và phục vụ giao diện Jaeger UI.

UI có một tệp riêng ở định dạng JSON hoặc JavaScript:

~~~text
Jaeger YAML config
  |
  +-- extensions.jaeger_query
          |
          +-- storage.traces
          |
          +-- ui.config_file ----------------------+
                                                   |
                                                   v
                                      config-ui.json hoặc
                                      config-ui.js
                                                   |
                                                   v
                                           Jaeger UI
~~~

Ví dụ phần khai báo trong cấu hình Jaeger:

~~~yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    ui:
      config_file: /etc/jaeger/ui/config-ui.json

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

`config_file` là đường dẫn mà tiến trình Jaeger Query nhìn thấy bên trong môi trường chạy. Nếu Jaeger chạy trong container, file phải được mount vào đúng đường dẫn trong container. Đặt file ở thư mục của máy host nhưng không mount vào container sẽ khiến Query không đọc được.

Tệp UI không thay thế YAML chính. Nó không khai báo OTLP receiver, storage backend, pipeline hay thông tin xác thực. Những cấu hình đó vẫn thuộc YAML Jaeger v2.

## 2. Chọn JSON hay JavaScript

Jaeger UI chấp nhận hai định dạng:

| Định dạng | Nội dung | Khi nên dùng |
| --- | --- | --- |
| `.json` | Một JSON object chứa trực tiếp các tùy chọn UI | Lựa chọn mặc định cho hầu hết triển khai |
| `.js` | File định nghĩa hàm cấp cao nhất `UIConfig()` và trả về object cấu hình | Khi cần hàm JavaScript, ví dụ custom analytics plugin |

Với JSON, file bắt đầu bằng object cấu hình, không bọc trong khóa `ui` hoặc `config`. Ví dụ:

~~~json
{
  "themes": {
    "enabled": true
  },
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 150
  },
  "monitor": {
    "menuEnabled": false
  },
  "traceIdDisplayLength": 16
}
~~~

Với JavaScript, file phải khai báo hàm `UIConfig()` ở cấp cao nhất và hàm này phải trả về object:

~~~javascript
function UIConfig() {
  return {
    themes: {
      enabled: true,
    },
    traceIdDisplayLength: 16,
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
~~~

Nếu file `.js` không có hàm `UIConfig()`, Query service không thể nạp cấu hình. Nếu JSON sai cú pháp hoặc đường dẫn không đọc được, UI configuration cũng không thể được nạp đúng. Hãy dùng JSON nếu chỉ cần thay đổi các giá trị; JavaScript chỉ cần thiết khi thực sự cần callback hoặc custom function.

## 3. Tạo tệp JSON và tham chiếu từ Query extension

Một cấu hình mẫu có thể được lưu ở `config-ui.json`:

~~~json
{
  "themes": {
    "enabled": true
  },
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 150
  },
  "monitor": {
    "menuEnabled": false
  },
  "search": {
    "maxLookback": {
      "label": "7 days",
      "value": "7d"
    },
    "maxLimit": 1000
  },
  "menu": [
    {
      "label": "Runbooks",
      "items": [
        {
          "label": "Tracing operations guide",
          "url": "https://docs.example.internal/tracing",
          "anchorTarget": "_blank"
        },
        {
          "label": "Incident dashboard",
          "url": "https://grafana.example.internal/d/tracing",
          "anchorTarget": "_blank"
        }
      ]
    }
  ],
  "linkPatterns": [
    {
      "type": "tags",
      "key": "uniqueId",
      "url": "https://logs.example.internal/search?id=#{uniqueId}&traceId=#{trace.traceID}",
      "text": "Open related logs"
    },
    {
      "type": "traces",
      "url": "https://logs.example.internal/search?traceId=#{traceID}&from=#{startTime | add -60000000 | epoch_micros_to_date_iso}&to=#{endTime | add 60000000 | epoch_micros_to_date_iso}",
      "text": "Open logs for this trace"
    }
  ],
  "traceIdDisplayLength": 16,
  "criticalPathEnabled": true,
  "topTagPrefixes": ["http.", "db.", "rpc."],
  "disableFileUploadControl": true,
  "disableJsonView": false,
  "forbidNewPage": false
}
~~~

Trong YAML Jaeger, tham chiếu file:

~~~yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    ui:
      config_file: /etc/jaeger/ui/config-ui.json
~~~

Tên file và đường dẫn phải trùng khớp chính xác. Có thể dùng một file cấu hình UI cho nhiều Query replica nếu chúng cùng mount nội dung tại một đường dẫn.

## 4. Mount file trong Docker và Kubernetes

Với Docker, mount file cấu hình ở chế độ chỉ đọc:

~~~bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -v ./config.yaml:/jaeger/config.yaml:ro \
  -v ./config-ui.json:/etc/jaeger/ui/config-ui.json:ro \
  jaegertracing/jaeger:2.23.0 \
  --config /jaeger/config.yaml
~~~

Đường dẫn trong `ui.config_file` phải là `/etc/jaeger/ui/config-ui.json`, vì đó là vị trí file trong container. Tham số `--config` vẫn trỏ tới YAML Jaeger chính.

Trong Kubernetes, có thể lưu UI config trong ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-ui-config
data:
  config-ui.json: |
    {
      "themes": {
        "enabled": true
      },
      "search": {
        "maxLookback": {
          "label": "7 days",
          "value": "7d"
        },
        "maxLimit": 1000
      },
      "traceIdDisplayLength": 16,
      "topTagPrefixes": ["http.", "db."]
    }
~~~

Mount ConfigMap vào container Query:

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: jaeger-query
          volumeMounts:
            - name: ui-config
              mountPath: /etc/jaeger/ui
              readOnly: true
      volumes:
        - name: ui-config
          configMap:
            name: jaeger-ui-config
~~~

Trong YAML cấu hình Jaeger của container đó, dùng:

~~~yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/ui/config-ui.json
~~~

ConfigMap phù hợp với cấu hình giao diện không bí mật và được quản lý cùng manifest triển khai. Nếu thay đổi ConfigMap, hãy thực hiện quy trình rollout/restart Query service theo cách vận hành của cluster và xác minh UI đang nhận cấu hình mới. Không giả định file được cập nhật trên node sẽ tự động áp dụng nếu tiến trình chưa nạp lại cấu hình.

## 5. Menu và liên kết điều hướng

Trường `menu` tạo các liên kết tùy chỉnh ở khu vực menu toàn cục phía trên bên phải của UI. Có thể khai báo liên kết đơn hoặc nhóm liên kết dạng dropdown.

Một menu item có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `label` | Nội dung hiển thị |
| `url` | URL đích; tùy chọn |
| `anchorTarget` | Đích mở liên kết: `_self`, `_blank`, `_parent` hoặc `_top` |

Một nhóm menu dùng `label` và mảng `items`. Ví dụ:

~~~json
{
  "menu": [
    {
      "label": "Observability",
      "items": [
        {
          "label": "Runbook",
          "url": "https://docs.example.internal/observability",
          "anchorTarget": "_blank"
        },
        {
          "label": "Grafana",
          "url": "https://grafana.example.internal",
          "anchorTarget": "_blank"
        }
      ]
    },
    {
      "label": "Status page",
      "url": "https://status.example.internal",
      "anchorTarget": "_blank"
    }
  ]
}
~~~

Menu giúp người vận hành chuyển từ Jaeger sang runbook, dashboard hoặc hệ thống nội bộ có liên quan. Hãy dùng URL HTTPS ổn định và chỉ đưa vào những đích mà người dùng Jaeger được phép truy cập. Không đặt token, mật khẩu hoặc thông tin xác thực trong URL vì giá trị menu được gửi tới trình duyệt.

## 6. Giới hạn tìm kiếm trong giao diện

Phần `search` kiểm soát một số giới hạn trên Search page:

- `maxLookback` giới hạn khoảng thời gian tối đa có thể chọn trong Lookback dropdown. Giá trị lớn hơn giới hạn này sẽ không được hiển thị.
- `maxLookback.label` là nhãn thời gian hiển thị; UI tự thêm từ “Last”.
- `maxLookback.value` là giá trị được gửi trong query, ví dụ `6h`, `2d` hoặc `7d`.
- `maxLimit` giới hạn search depth tối đa mà người dùng có thể yêu cầu từ form.

Ví dụ:

~~~json
{
  "search": {
    "maxLookback": {
      "label": "2 days",
      "value": "2d"
    },
    "maxLimit": 1500
  }
}
~~~

Các giới hạn này điều chỉnh form của UI, không thay thế retention policy hoặc quyền truy cập storage. Nếu storage chỉ giữ trace trong 24 giờ, đặt Lookback 7 ngày không làm dữ liệu cũ xuất hiện trở lại. Ngược lại, nếu cần giới hạn tải truy vấn ở cấp hệ thống, cần cấu hình thêm ở backend, gateway hoặc storage.

## 7. Bật/tắt Dependencies, Monitor và theme

Các phần giao diện chính có thể bật/tắt bằng các khối cấu hình:

| Tùy chọn | Mặc định theo tài liệu Jaeger UI | Tác dụng |
| --- | --- | --- |
| `dependencies.menuEnabled` | `true` | Hiển thị nút Dependencies/System Architecture |
| `dependencies.dagMaxNumServices` | `200` | Ngưỡng số service trước khi DAG dependency bị vô hiệu hóa |
| `monitor.menuEnabled` | `false` | Hiển thị tab Monitor |
| `themes.enabled` | `false` | Hiển thị nút đổi theme sáng/tối |

Ví dụ:

~~~json
{
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 120
  },
  "monitor": {
    "menuEnabled": true,
    "docsLink": "https://docs.example.internal/spm",
    "emptyState": {
      "mainTitle": "Service monitoring is not ready",
      "subTitle": "No metrics available",
      "description": "Configure a metrics storage backend and emit RED metrics.",
      "alert": {
        "message": "Monitor requires a metrics storage backend",
        "type": "info"
      }
    }
  },
  "themes": {
    "enabled": true
  }
}
~~~

`dagMaxNumServices` giới hạn độ lớn đồ thị mà trình duyệt phải dựng. Khi số service vượt ngưỡng, Jaeger tắt DAG view để tránh UI trở nên không phản hồi. Chọn ngưỡng theo năng lực trình duyệt và số lượng service thực tế.

Bật `monitor.menuEnabled` chỉ làm tab Monitor xuất hiện. Nó không tự tạo RED metrics hoặc cấu hình metrics storage. Query service vẫn phải có metrics backend và pipeline SPM phù hợp. `monitor.docsLink` cung cấp liên kết trợ giúp; `emptyState` cho phép thay tiêu đề, mô tả và alert khi chưa có dữ liệu.

Theme toggle cho phép người dùng chuyển giữa light và dark mode. Khi tắt `themes.enabled`, UI luôn dùng light theme. Khi bật, lựa chọn của người dùng được lưu trong local storage của trình duyệt; nếu chưa có lựa chọn, UI dùng tùy chọn màu của hệ điều hành.

## 8. Archive trace và điều kiện lưu trữ

`archiveEnabled` bật hoặc tắt nút Archive Trace trong trang chi tiết trace. Mặc định là `false`.

~~~json
{
  "archiveEnabled": true
}
~~~

Chỉ bật tùy chọn này khi Query service đã được cấu hình archive storage. Tùy chọn UI chỉ hiển thị khả năng thao tác; nó không tạo archive backend hoặc chính sách lưu trữ.

Archived trace chỉ có thể được truy xuất trực tiếp bằng ID, không xuất hiện trong kết quả tìm kiếm thông thường. Khi vận hành, hãy phân biệt trace đang nằm trong storage chính với trace đã được archive để tránh nhầm rằng search index bị lỗi.

## 9. Tạo liên kết từ span sang log hoặc hệ thống ngoài

`linkPatterns` tạo liên kết từ dữ liệu hiển thị trong Jaeger UI tới hệ thống bên ngoài, ví dụ Kibana, Grafana hoặc trang nội bộ. Mỗi pattern có:

| Trường | Ý nghĩa |
| --- | --- |
| `type` | Khu vực metadata áp dụng: `process`, `tags`, `logs` hoặc `traces` |
| `key` | Tên attribute/tag/process/log cần chuyển thành link; không cần cho `traces` |
| `url` | URL đích, có thể dùng template |
| `text` | Tooltip của liên kết, cũng có thể dùng template |

Ví dụ, nếu span có tag `uniqueId`, người dùng có thể mở trang log tương ứng:

~~~json
{
  "linkPatterns": [
    {
      "type": "tags",
      "key": "uniqueId",
      "url": "https://logs.example.internal/search?id=#{uniqueId}&traceId=#{trace.traceID}",
      "text": "Open logs for this request"
    }
  ]
}
~~~

Với `type: "traces"`, link gắn với toàn trace và không cần `key`:

~~~json
{
  "linkPatterns": [
    {
      "type": "traces",
      "url": "https://logs.example.internal/search?traceId=#{traceID}",
      "text": "Open logs for this trace"
    }
  ]
}
~~~

Template dùng cú pháp `#{field-name}`. Jaeger thay trường bằng dữ liệu đang hiển thị. Các trường trace-level có thể dùng trong pattern `traces` gồm:

- `duration`
- `endTime`
- `startTime`
- `traceName`
- `traceID`

Với pattern `process`, `tags` hoặc `logs`, các trường trace-level có thể được tham chiếu với tiền tố `trace.`, ví dụ `trace.traceID` và `trace.startTime`.

## 10. Định dạng giá trị trong link template

Jaeger hỗ trợ các formatting function trong template bằng cú pháp `#{field | function}`. Có thể nối nhiều hàm để chuyển đổi giá trị trước khi tạo URL.

| Hàm | Tác dụng | Ví dụ |
| --- | --- | --- |
| `epoch_micros_to_date_iso` | Chuyển timestamp microseconds từ Unix epoch thành ISO date/time | `#{startTime | epoch_micros_to_date_iso}` |
| `add` | Cộng một số nguyên vào giá trị số | `#{startTime | add 60000000}` |
| `pad_start` | Thêm ký tự vào đầu chuỗi đến độ dài yêu cầu | `#{traceID | pad_start 32 0}` |

Ví dụ mở log trong cửa sổ một phút trước và sau trace:

~~~json
{
  "linkPatterns": [
    {
      "type": "traces",
      "url": "https://logs.example.internal/search?from=#{startTime | add -60000000 | epoch_micros_to_date_iso}&to=#{endTime | add 60000000 | epoch_micros_to_date_iso}&traceId=#{traceID}",
      "text": "Open logs around this trace"
    }
  ]
}
~~~

`startTime` và `endTime` trong trace template được biểu diễn bằng microseconds từ Unix epoch; `add` nhận offset dạng số nguyên cùng đơn vị. Ví dụ 60.000.000 microseconds tương đương 60 giây. Dùng formatting function để tạo mốc thời gian dễ đọc thay vì tự chuyển đổi ở hệ thống log.

Khi xây dựng link từ tag, chỉ chọn attribute có giá trị ổn định và phù hợp để đưa vào URL. Không giả định mọi giá trị tag tùy ý đều đã được URL-encode an toàn; tránh dùng trực tiếp nội dung do người dùng kiểm soát, chuỗi có ký tự điều khiển hoặc dữ liệu nhạy cảm làm URL template.

## 11. Điều chỉnh cách hiển thị trace và span

Một số tùy chọn giúp UI phù hợp với quy ước vận hành:

| Tùy chọn | Tác dụng |
| --- | --- |
| `traceIdDisplayLength` | Số ký tự trace ID hiển thị trong danh sách và trang trace; mặc định `7` |
| `criticalPathEnabled` | Bật/tắt tô sáng critical path; mặc định `true` |
| `topTagPrefixes` | Đưa các tag có prefix được chọn lên đầu danh sách tag của span |
| `traceGraph.layoutManagerMemory` | Dung lượng bộ nhớ cho GraphViz khi dựng trace graph; giá trị mặc định 16 MiB và nên là lũy thừa của hai |

Ví dụ:

~~~json
{
  "traceIdDisplayLength": 20,
  "criticalPathEnabled": true,
  "topTagPrefixes": [
    "http.",
    "db.",
    "rpc.",
    "messaging."
  ],
  "traceGraph": {
    "layoutManagerMemory": 16777216
  }
}
~~~

Trace ID ngắn hơn giúp danh sách dễ đọc, nhưng người dùng có thể khó phân biệt các ID có cùng tiền tố. Hãy chọn độ dài đủ để thao tác và vẫn giữ trace ID đầy đủ trong log/API.

`topTagPrefixes` chỉ thay đổi thứ tự hiển thị tag, không thay đổi dữ liệu span hoặc index trong storage. Ví dụ đưa `http.` và `db.` lên đầu giúp người điều tra thấy status code, route và database attributes nhanh hơn.

`criticalPathEnabled` điều khiển phần tô sáng critical path trong trace view. Nếu trace lớn khiến GraphViz báo lỗi không thể mở rộng vùng nhớ, có thể tăng `traceGraph.layoutManagerMemory` theo lũy thừa hai, nhưng chỉ tăng khi có bằng chứng cần thiết vì nó làm tăng bộ nhớ trình duyệt.

## 12. Tắt các điều khiển trong chế độ nhúng

Jaeger UI hỗ trợ chế độ embedded bằng URL query parameter `uiEmbed=v0`. Search page và Trace page có thể được nhúng trong dashboard hoặc ứng dụng nội bộ.

Một số tùy chọn cấu hình UI hữu ích cho embedding:

- `disableFileUploadControl: true`: ẩn nút tải trace JSON từ file.
- `disableJsonView: true`: ẩn lựa chọn JSON view trong trace page.
- `forbidNewPage: true`: hạn chế các link mở tab/cửa sổ mới.

Ví dụ:

~~~json
{
  "disableFileUploadControl": true,
  "disableJsonView": true,
  "forbidNewPage": true
}
~~~

Trang trace có thể mở ở embedded mode:

~~~text
https://jaeger.example.internal/trace/<trace-id>?uiEmbed=v0
~~~

Search page cũng hỗ trợ embedded mode với `uiEmbed=v0` và các query parameter như service, time range, limit và lookback. Có thể dùng `uiSearchHideGraph=1` để ẩn scatter plot trên trang search. Với trace page, `uiTimelineCollapseTitle=1`, `uiTimelineHideMinimap=1` và `uiTimelineHideSummary=1` giúp thu gọn giao diện trong panel hẹp.

Embedded mode chỉ điều chỉnh cách trình bày. Nó không thay thế xác thực, phân quyền hoặc bảo vệ Query API. Ứng dụng nhúng vẫn phải kiểm soát ai có thể truy cập Jaeger và trace data.

## 13. Analytics và quyền riêng tư

Phần `tracking` điều khiển analytics của UI:

- `gaID`: Google Analytics tracking ID; giá trị khác `null` sẽ bật Google Analytics tracking.
- `trackErrors`: bật/tắt gửi thông tin lỗi khi có analytics tracker hợp lệ; mặc định là `true`.
- `customWebAnalytics`: factory function cho plugin analytics tùy chỉnh, chỉ sử dụng được trong file JavaScript.

Không bật analytics chỉ để thử nghiệm nếu chưa xác định dữ liệu nào được gửi ra ngoài, ai quản lý tracker và chính sách đồng ý/riêng tư của tổ chức. Không ánh xạ cookie chứa session hoặc token sang analytics dimensions. Tệp UI được gửi tới trình duyệt nên không được chứa secret, API key hay credential.

Nếu không cần analytics, không khai báo `gaID` hoặc custom tracker. Tùy chọn `trackErrors` chỉ có tác dụng khi có tracker hợp lệ.

## 14. Xác minh cấu hình sau khi triển khai

Sau khi mount tệp UI và cập nhật `config_file`, kiểm tra theo thứ tự:

1. Xác nhận file tồn tại trong filesystem của Query container tại đúng đường dẫn.
2. Xác nhận user chạy Jaeger có quyền đọc file.
3. Kiểm tra extension `jaeger_query` đã được khai báo trong `service.extensions`.
4. Kiểm tra YAML có `extensions.jaeger_query.ui.config_file` trỏ đúng file.
5. Xác nhận phần mở rộng `.json` hoặc `.js` đúng với nội dung file.
6. Với JSON, parse file bằng JSON validator trước khi deploy.
7. Với JavaScript, xác nhận có hàm `UIConfig()` cấp cao nhất trả về object.
8. Khởi động/rollout Query service và đọc log nếu file không thể đọc hoặc parse.
9. Mở UI, kiểm tra menu, theme, search limits và link patterns.
10. Kiểm tra các liên kết được tạo có đúng trace/tag và trỏ tới hệ thống đích.

Khi có nhiều Query replica, tất cả replica phải dùng cùng phiên bản cấu hình hoặc cùng ConfigMap revision. Nếu một replica mount file cũ, người dùng có thể thấy giao diện khác nhau tùy request được load balancer chuyển tới đâu.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| UI không áp dụng tùy chỉnh | `config_file` sai đường dẫn hoặc không được mount | Kiểm tra đường dẫn bên trong Query container |
| Log báo không đọc được UI config | File không tồn tại hoặc user không có quyền đọc | Sửa volume mount, tên file và permission |
| Log báo không parse được JSON | Thiếu dấu phẩy, dấu ngoặc hoặc giá trị JSON không hợp lệ | Validate JSON trước khi deploy |
| File `.js` không nạp | Thiếu hàm cấp cao nhất `UIConfig()` | Khai báo hàm và trả về object |
| Menu không hiển thị link | Sai cấu trúc `menu`, thiếu `label` hoặc URL | Kiểm tra item và nhóm `items` |
| Link từ tag mở sai trang | `type`, `key` hoặc tên tag không khớp dữ liệu span | Mở trace và đối chiếu tag thực tế |
| Link thời gian sai lệch | Dùng nhầm milliseconds thay cho microseconds hoặc offset sai | Kiểm tra đơn vị và chuỗi formatting |
| Monitor xuất hiện nhưng không có dữ liệu | Chỉ bật menu UI, chưa cấu hình metrics storage/SPM | Kiểm tra metrics backend và RED pipeline |
| Dependencies trống | Chưa có dependency aggregation hoặc storage chưa có dữ liệu graph | Kiểm tra dữ liệu dependency và quy trình tổng hợp |
| Archive button lỗi | UI bật archive nhưng Query chưa có archive storage | Cấu hình archive backend hoặc tắt `archiveEnabled` |
| Một số replica hiển thị khác nhau | Replica mount ConfigMap revision khác nhau | Đồng bộ rollout và cấu hình trên mọi replica |

Không dùng tùy chọn UI để che giấu lỗi backend. Ví dụ, ẩn tab Monitor không sửa được metrics storage; bật tab Monitor cũng không tạo metrics. Tương tự, menu link chỉ điều hướng người dùng, không xác minh quyền truy cập ở hệ thống đích.

## 16. Bài thực hành

Triển khai Jaeger v2 với Query service và một file `config-ui.json` riêng.

Thực hiện:

1. Tạo JSON config bật theme toggle, giữ Dependencies và giới hạn Search lookback ở 2 ngày.
2. Thêm một dropdown menu có liên kết tới runbook và Grafana.
3. Cấu hình `jaeger_query.ui.config_file` trỏ tới file đã tạo.
4. Mount file vào container hoặc Kubernetes ConfigMap ở chế độ chỉ đọc.
5. Khởi động Query service và xác nhận các tùy chọn hiển thị trong UI.
6. Thêm link pattern từ tag `uniqueId` sang hệ thống log.
7. Thêm trace-level link dùng `traceID`, `startTime`, `endTime` và `epoch_micros_to_date_iso`.
8. Bật `traceIdDisplayLength` và `topTagPrefixes` để thay đổi cách trình bày trace.
9. Thử bật Monitor nhưng chưa cấu hình metrics storage; quan sát trạng thái UI và giải thích vì sao tab không có dữ liệu.
10. Cấu hình archive storage trong môi trường lab rồi bật `archiveEnabled`; xác minh archived trace chỉ truy xuất trực tiếp bằng ID.
11. Tạo một file JSON sai cú pháp và một file JS thiếu `UIConfig()` để đọc log lỗi.
12. Thử embedded mode với `uiEmbed=v0` và các tùy chọn ẩn thành phần.

Người học hoàn thành khi phân biệt được YAML cấu hình Jaeger với UI config file, tham chiếu đúng `config_file`, chọn được JSON hoặc JavaScript, cấu hình được menu/link patterns/search limits và giải thích được các tùy chọn UI nào cần backend hỗ trợ.

## 17. Tài liệu tham khảo

- [Jaeger v2.23 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/): schema UI config, JSON/JavaScript, themes, Dependencies, Monitor, menu, search limits, link patterns và embedded mode.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình YAML, `jaeger_query` extension và `ui.config_file`.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): chạy Jaeger bằng file cấu hình và mount file trong container.
- [Jaeger UI – Configuration Types](https://github.com/jaegertracing/jaeger-ui/blob/main/packages/jaeger-ui/src/types/config.ts): các kiểu cấu hình menu, link patterns, tracking, search, monitor và UI controls.
