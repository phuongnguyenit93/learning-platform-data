# Cài Datadog SDK theo ngôn ngữ và runtime

Để thu thập trace, cần đưa Datadog SDK vào đúng tiến trình ứng dụng và kích hoạt instrumentation phù hợp. Chỉ cài Datadog Agent trên máy hoặc thêm một package vào dependency chưa đủ để chứng minh ứng dụng đang tạo span.

Bài này hướng dẫn chọn cách cài theo ngôn ngữ, runtime, hệ điều hành và mô hình triển khai. Các ví dụ chính dùng luồng **ứng dụng có SDK → Datadog Agent → Datadog APM**. Những lệnh bên dưới là hướng dẫn cho lab, chưa được thực thi trong bài.

Mục tiêu sau khi hoàn thành là xác nhận được bốn việc: SDK đúng phiên bản, được nạp đúng lúc, gửi được tới Agent và tạo ra trace có ý nghĩa khi ứng dụng xử lý công việc.

## 1. Phân biệt Agent, SDK và instrumentation

| Thành phần | Vai trò trong luồng học |
|---|---|
| Datadog Agent | Nhận telemetry từ ứng dụng và chuyển theo cấu hình tới Datadog |
| Datadog SDK trong ứng dụng | Tạo và quản lý span, ngữ cảnh trace, cấu hình gửi |
| Instrumentation | Gắn việc tạo span vào framework, thư viện hoặc mã ứng dụng |
| Datadog APM | Hiển thị và hỗ trợ phân tích dữ liệu đã nhận |

Instrumentation tự động có thể tạo span cho những thư viện được hỗ trợ khi SDK được nạp phù hợp. Phần logic riêng cần thêm khả năng quan sát có thể dùng custom instrumentation. [Tài liệu Application Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/)

Ví dụ:

```mermaid
flowchart LR
    R["HTTP request thử"] --> A["Ứng dụng và SDK"]
    A --> G["Agent nhận traces"]
    G --> D["Datadog APM"]
```

Một ứng dụng có thể chạy bình thường dù SDK chưa nạp đúng hoặc không gửi được trace. Vì vậy, kiểm tra chức năng ứng dụng và kiểm tra telemetry là hai bước khác nhau.

### “SDK đã cài” chưa phải “SDK đang hoạt động”

Có thể có các tình huống:

- Package nằm trong môi trường build nhưng không có trong image chạy.
- SDK nằm trong virtual environment khác với Python đang dùng.
- JAR có trên đĩa nhưng JVM chưa nạp bằng javaagent.
- Node.js đã tải framework trước khi khởi tạo tracer.
- Extension PHP chỉ được nạp ở CLI, không ở PHP-FPM.
- .NET chưa bật profiler cho tiến trình phục vụ thật.
- Binary Go chưa được build với instrumentation đã chọn.

Mỗi ngôn ngữ cần một cách chứng minh nạp SDK tương ứng, không có một lệnh chung cho mọi runtime.

## 2. Ghi lại tổ hợp cần hỗ trợ

Trước khi cài, tạo một bản mô tả ngắn:

```text
Ngôn ngữ và phiên bản runtime thực tế
Framework web hoặc worker
Thư viện HTTP, database, cache, messaging
Hệ điều hành và kiến trúc CPU
Nếu Linux: glibc hay musl, khi có thành phần native liên quan
Cách đóng gói: VM, container, Kubernetes, serverless
Lệnh khởi động thật
Cơ chế instrumentation hiện có
Phiên bản Agent và đường kết nối APM
```

Ví dụ:

```text
Runtime: Python của image chạy
Framework: Flask
Nơi chạy: container Linux
Entrypoint: python app.py
Instrumentation hiện tại: chưa có
Trace transport: Agent qua hostname nội bộ
Mục tiêu lab: quan sát một HTTP request tới /work
```

Dùng trang compatibility của đúng ngôn ngữ để đối chiếu runtime, framework và nhánh SDK được hỗ trợ. Không chỉ kiểm tra tên ngôn ngữ. [Tài liệu Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/)

### Phân biệt ba loại phiên bản

| Phiên bản | Câu hỏi |
|---|---|
| Runtime | SDK có hỗ trợ phiên bản Python, Node, JVM hoặc .NET đang chạy không? |
| SDK | Nhánh này còn được hỗ trợ và có tích hợp cần thiết không? |
| Framework hoặc thư viện | Instrumentation có hỗ trợ phiên bản thư viện đang dùng không? |

Một thư viện tracing chạy được với runtime chưa có nghĩa mọi driver database trong ứng dụng đều có auto instrumentation.

Khi một framework không được hỗ trợ tự động, không coi SDK hoàn toàn vô dụng. Có thể cần integration khác hoặc custom spans, nhưng đó là một thiết kế phải được xác định rõ.

## 3. Chọn một cách đưa SDK vào ứng dụng

Hai hướng phổ biến:

| Hướng | Đặc điểm |
|---|---|
| Single Step Instrumentation | Cài và quản lý SDK qua cơ chế instrumentation được Datadog hỗ trợ cho môi trường |
| Tự quản lý SDK | Ứng dụng hoặc quá trình build quản lý package, JAR, extension, profiler hoặc công cụ build |

Datadog cung cấp Single Step Instrumentation và hướng tự quản lý SDK. Chọn theo môi trường được hỗ trợ và nhu cầu kiểm soát phiên bản. [Tài liệu Application Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/)

Bài dùng hướng tự quản lý để nhìn rõ từng bước, không yêu cầu thay mọi môi trường sang cách đó.

### Tránh hai cơ chế cùng nạp mà chưa kiểm tra

Trước khi thêm package hoặc javaagent, xác nhận ứng dụng có đang được inject SDK qua deployment, admission controller, SSI hoặc một APM khác không.

Một kế hoạch nên ghi:

```text
Ai chịu trách nhiệm nạp SDK?
Phiên bản lấy từ đâu?
Được nạp ở bước build hay lúc start?
Cấu hình môi trường đến từ đâu?
Làm sao biết tiến trình đang dùng đúng bản?
```

Không dùng việc cài thêm như bước xử lý mặc định khi đã có instrumentation nhưng thiếu trace. Có thể vấn đề nằm ở thứ tự nạp, integration hoặc kết nối.

## 4. Chuẩn bị đường tới Agent và danh tính dịch vụ

Trong luồng Agent của bài, ứng dụng cần truy cập được endpoint APM của Agent. Tài liệu mô tả listener HTTP thường dùng cổng 8126 và hỗ trợ cấu hình URL hoặc socket phù hợp từng môi trường. [Tài liệu Add the Datadog SDK](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/)

Cấu hình chung về mặt ý định:

```text
DD_ENV=lab
DD_SERVICE=checkout-api
DD_VERSION=lab-v1
DD_TRACE_AGENT_URL=http://datadog-agent:8126
```

`datadog-agent` chỉ là hostname mẫu. Nếu ứng dụng và Agent cùng host, khác container hoặc dùng Unix domain socket, thay bằng địa chỉ có thể truy cập được từ chính tiến trình ứng dụng theo hướng dẫn SDK tương ứng.

Trong container, `localhost` thường trỏ về container đang chạy, không mặc nhiên là container Agent. Kiểm tra kết nối từ môi trường ứng dụng, không chỉ từ máy cá nhân.

### Giữ env, service và version nhất quán

Unified Service Tagging sử dụng `env`, `service` và `version` để liên kết cách nhìn giữa traces, metrics và logs. [Tài liệu Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Ví dụ:

| Trường | Giá trị lab | Ý nghĩa |
|---|---|---|
| env | lab | Môi trường thử |
| service | checkout-api | Danh tính dịch vụ ổn định |
| version | lab-v1 | Bản triển khai đang chạy |

Không đưa request ID vào tên service hay version. Những giá trị thay đổi theo từng request làm việc tìm và so sánh dịch vụ khó hơn.

Trong luồng SDK tới Agent, thông tin xác thực và site để Agent gửi ra Datadog được cấu hình ở Agent theo triển khai. Không thêm API key vào ứng dụng chỉ để thử sửa một URL Agent sai. Những chế độ gửi trực tiếp hoặc serverless có hướng dẫn riêng, ngoài luồng ví dụ này.

## 5. Bản đồ cách cài theo hệ sinh thái

| Hệ sinh thái | Artifact hoặc cơ chế tiêu biểu | Điểm cần kiểm tra |
|---|---|---|
| Python | Package `ddtrace`, wrapper khởi động | Đúng interpreter, môi trường và entrypoint |
| Node.js | Package `dd-trace`, preload hoặc init sớm | CommonJS, ESM và bundler |
| Java/JVM | `dd-java-agent.jar` | JVM nạp javaagent trước ứng dụng |
| .NET | Bộ tracer với CLR profiler | OS, kiến trúc, cách host tiến trình |
| Go | Compile-time instrumentation hoặc integration SDK | Binary được build đúng cách |
| Ruby | Gem `datadog` và tích hợp framework | Cấu hình gem và thời điểm require |
| PHP | Extension tracing | Đúng PHP binary, SAPI và file ini |
| Hệ sinh thái khác | Theo trang SDK và compatibility tương ứng | Không áp dụng lệnh của ngôn ngữ khác |

Bảng là định hướng chọn nhánh. Các phần sau cung cấp ví dụ và liên kết chính thức cho từng nhánh, không yêu cầu cài tất cả SDK vào cùng ứng dụng.

## 6. Python: cài đúng môi trường và đổi entrypoint

Datadog hướng dẫn cài package `ddtrace` và dùng `ddtrace-run` trước lệnh khởi động ứng dụng. [Tài liệu Tracing Python Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/python/)

Trong một virtual environment lab đã chọn:

```bash
python -m pip install ddtrace flask
```

Dùng cùng `python` để cài và chạy giúp giảm nhầm môi trường. Khi đưa vào dự án thật, chọn phiên bản đã đối chiếu và ghi vào dependency hoặc lockfile theo công cụ của dự án, thay vì để mọi build tự lấy bản mới bất kỳ.

Một ứng dụng Flask tối thiểu:

```python
from time import sleep
from flask import Flask, jsonify

app = Flask(__name__)

@app.get("/work")
def work():
    sleep(0.05)
    return jsonify(result="ok", scenario="trace-sdk-lab")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
```

Giả định file là `app.py`, biến môi trường đã được cấp cho tiến trình:

```bash
ddtrace-run python app.py
```

Gửi request lab:

```bash
curl http://localhost:8080/work
```

Đây là server thử nghiệm để kiểm tra tracing, không phải cấu hình triển khai Flask production.

### Nếu dùng Gunicorn hoặc process manager

Đổi đúng lệnh start thực tế. Nếu deployment chạy Gunicorn mà bạn chỉ bọc một lệnh `python app.py` trong terminal khác, tiến trình production vẫn chưa được instrument theo cách thử.

Kiểm tra cả:

```text
Entrypoint trong image
Command bị deployment ghi đè
Script wrapper
Virtual environment được activate
Process manager và worker con
```

Có thể dùng:

```bash
ddtrace-run --info
```

Lệnh hỗ trợ đọc thông tin cấu hình, nhưng không phản ánh mọi thay đổi runtime trong code và không thay thế việc chạy request rồi xem trace. [Tài liệu Tracing Python Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/python/)

Đối chiếu nhánh Python SDK, runtime và Agent trước khi nâng major; các nhánh có mức hỗ trợ và yêu cầu Agent khác nhau. [Tài liệu Python Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/python/)

## 7. Node.js: nạp tracer trước module cần instrument

Cài package trong dự án Node lab:

```bash
npm install dd-trace
```

Với CommonJS, có thể preload:

```bash
node --require dd-trace/init app.cjs
```

SDK cần được khởi tạo trước các module cần auto instrumentation; cài dependency nhưng nạp quá muộn có thể tạo trace thiếu hoặc rời rạc. [Tài liệu Tracing Node.js Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/nodejs/)

Ứng dụng lab CommonJS:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url !== "/work") {
    res.writeHead(404);
    res.end("not found");
    return;
  }

  setTimeout(() => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ result: "ok", scenario: "trace-sdk-lab" }));
  }, 50);
});

server.listen(8080);
```

Preload làm tracer được nạp trước đoạn mã ứng dụng này.

### ESM cần đúng cơ chế loader

Không sao chép nguyên cách khởi tạo CommonJS vào mọi ứng dụng ESM. Theo tài liệu, các runtime Node phù hợp có cách nạp kết hợp như:

```bash
node --import dd-trace/initialize.mjs app.mjs
```

Ví dụ này yêu cầu runtime đáp ứng cách nạp được tài liệu mô tả, gồm điều kiện phiên bản Node cho `--import`. Với runtime hoặc framework khác, chọn đúng nhánh hướng dẫn. [Tài liệu ESM của Node.js SDK](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/nodejs/#esm-applications-only-import-the-loader)

### Bundler là một phần của môi trường tracing

Một ứng dụng TypeScript hoặc framework có build bundle có thể không giữ cách load module giống khi chạy source.

Khi kiểm tra:

- Bundle có giữ SDK ở đúng vị trí không?
- Framework có yêu cầu cờ hoặc cách khởi tạo riêng không?
- Native dependency có được đóng gói đúng không?
- Test trên bản build thực tế hay chỉ trên source trong máy phát triển?

Không kết luận “SDK hoạt động” từ một request chạy bằng lệnh khác với entrypoint của artifact sẽ triển khai.

## 8. Java: đưa javaagent vào JVM, không chỉ dependency ứng dụng

Tải artifact `dd-java-agent.jar` từ nguồn chính thức và quản lý phiên bản phù hợp. Tài liệu có đường tải nhanh và repository cho phiên bản cụ thể. [Tài liệu Tracing Java Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/)

Giả sử artifact đã được đặt tại `/opt/datadog/dd-java-agent.jar` và ứng dụng đã build thành `checkout.jar`:

```bash
java -javaagent:/opt/datadog/dd-java-agent.jar -jar checkout.jar
```

`-javaagent` là tùy chọn của JVM, cần đứng trước `-jar`. Không thêm JAR tracer vào classpath như một thư viện ứng dụng thông thường. [Tài liệu Tracing Java Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/)

Sai ví dụ về vị trí:

```text
java -jar checkout.jar -javaagent:/opt/datadog/dd-java-agent.jar
```

Ở dạng này, phần sau JAR có thể được coi là argument của ứng dụng thay vì cấu hình JVM như dự định.

### Kiểm tra đúng JVM phục vụ ứng dụng

Với Tomcat, JBoss hoặc một launcher riêng, tùy chọn JVM cần được đặt vào cơ chế start tương ứng. Việc có một biến trong terminal không bảo đảm service đã nhận nó.

Một hồ sơ lab nên ghi:

```text
JVM thực tế
Đường dẫn artifact tracer
Phiên bản artifact
Tùy chọn javaagent của tiến trình
DD_ENV, DD_SERVICE, DD_VERSION
URL hoặc socket Agent
```

Phân biệt `dd-java-agent.jar` với dịch vụ Datadog Agent chạy trên host. Hai thành phần đều có chữ “agent” nhưng nằm ở hai vị trí khác nhau trong đường trace.

## 9. .NET: kiểm tra profiler, hệ điều hành và cách host

Auto instrumentation của .NET dựa vào CLR Profiling API. Có các cách cài theo máy hoặc theo ứng dụng; cần chọn đúng hướng cho Windows, Linux, IIS, service hoặc container. Chỉ thêm một package API để viết span chưa đủ chứng minh auto instrumentation đã được kích hoạt. [Tài liệu Tracing .NET Core Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/dotnet-core/)

Ví dụ biến thường gặp trong nhánh Linux của hướng dẫn:

```text
CORECLR_ENABLE_PROFILING=1
CORECLR_PROFILER={846F5F1C-F9AE-4B07-969E-05C26BC060D8}
CORECLR_PROFILER_PATH=/opt/datadog/Datadog.Trace.ClrProfiler.Native.so
DD_DOTNET_TRACER_HOME=/opt/datadog
```

Đây là trích đoạn minh họa sau khi đã cài đúng bộ tracer. Đường dẫn, kiến trúc và libc phải khớp artifact thực tế; không áp dụng đường Linux này sang Windows.

Các trường hợp cần tách:

| Cách chạy | Điểm cần xác nhận |
|---|---|
| IIS | Cơ chế nạp và restart đúng theo hướng dẫn IIS |
| Windows service | Tiến trình service nhận đúng môi trường |
| Linux service | Unit hoặc môi trường start có profiler settings |
| Container | Native library có trong image cuối và đường dẫn đúng |
| Ứng dụng đặc biệt như trimmed build | Hỗ trợ và yêu cầu riêng của nhánh SDK |

Không bật hai APM profiler cạnh tranh trong cùng tiến trình mà chưa đánh giá tương thích.

Đối chiếu runtime, OS và kiến trúc trên trang compatibility. Một kết quả chạy được trên máy phát triển không tự chứng minh image Linux hoặc kiến trúc khác được hỗ trợ. [Tài liệu .NET Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/dotnet-core/)

## 10. Go: quyết định instrumentation ở bước build

Go có hướng compile-time instrumentation bằng Orchestrion hoặc hướng SDK với integration trong code. Không dùng mô hình gắn JAR của JVM cho một binary Go. [Tài liệu Tracing Go Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/go/)

Một luồng compile-time theo tài liệu:

```bash
go install github.com/DataDog/orchestrion@latest
orchestrion pin
orchestrion go build .
```

Lệnh đầu là cách bắt đầu được tài liệu trình bày. Trong dự án có quản lý build, chọn và cố định phiên bản tool được kiểm chứng, lưu các thay đổi dependency cần thiết theo quy trình dự án.

Ba điểm cần kiểm tra:

1. Runtime/toolchain đang dùng đáp ứng yêu cầu của công cụ.
2. Lệnh CI thực sự build bằng cách có instrumentation.
3. Image cuối dùng đúng binary vừa build.

Nếu image vẫn copy một binary cũ đã build bằng lệnh thường, các biến môi trường lúc chạy không tự biến binary đó thành artifact đã instrument.

### Nếu chọn SDK và integration thủ công

Cần start tracer, dùng integration phù hợp cho server/client cần quan sát và đóng tracer theo vòng đời ứng dụng như tài liệu của nhánh đang dùng.

Ghi rõ các integration đã thêm. Không coi một lệnh start tracer riêng lẻ là auto instrumentation cho mọi framework và database driver.

Khi trộn compile-time và integration trong code, kiểm tra span trùng hoặc coverage thay đổi sau nâng cấp. Chọn một thiết kế có thể giải thích thay vì thêm nhiều lớp để “chắc chắn có trace”.

## 11. Ruby và PHP: nạp vào đúng runtime phục vụ

### Ruby

Tài liệu hiện tại dùng gem `datadog`. Với Rails hoặc Hanami, một cách khai báo là:

```ruby
gem 'datadog', require: 'datadog/auto_instrument'
```

Sau đó cài bundle và cấu hình theo framework. Với các ứng dụng Ruby khác, thứ tự require cần theo hướng dẫn riêng; không áp dụng quy tắc nạp sớm của Node.js một cách máy móc sang mọi hệ sinh thái. [Tài liệu Tracing Ruby Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/ruby/)

Kiểm tra:

```text
Gem có trong bundle dùng lúc chạy không?
Service manager chạy đúng bundle không?
Framework và thư viện có integration được bật không?
Worker background có nhận cấu hình giống web process không?
```

### PHP

PHP dùng extension tracing với installer và lựa chọn binary tương ứng. Hướng dẫn phân biệt PHP CLI, PHP-FPM và Apache SAPI; sau cài cần áp dụng vòng đời tiến trình phù hợp. [Tài liệu Tracing PHP Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/php/)

Một tình huống dễ nhầm:

```text
php --ri ddtrace
```

Kết quả ở CLI giúp kiểm tra runtime CLI đó. Nó chưa tự chứng minh tiến trình PHP-FPM phục vụ website đã nạp cùng extension và cấu hình.

Cần đối chiếu binary, phiên bản PHP, ini được nạp và process serving thật. Chọn khả năng APM cần dùng; các lựa chọn profiling hoặc bảo vệ ứng dụng là phạm vi tính năng riêng, không cần bật tất cả chỉ để có trace đầu tiên.

## 12. Container và serverless làm thay đổi nơi cài

Trong container, phân biệt build stage với runtime stage:

```text
Stage build:
Resolve dependency, build binary hoặc bundle

Stage runtime:
Artifact ứng dụng, SDK/native library cần thiết,
biến môi trường và entrypoint thật
```

Các lỗi đóng gói phổ biến:

| Lỗi | Hậu quả |
|---|---|
| SDK chỉ có ở build stage | Tiến trình cuối không load được |
| Native artifact sai kiến trúc | Không nạp được profiler hoặc extension |
| Base image đổi glibc/musl | Artifact cũ có thể không còn phù hợp |
| Dependency bị đưa vào nhóm dev rồi prune | Mất package cần lúc chạy |
| Kubernetes ghi đè command | Wrapper tracing trong Dockerfile không được dùng |
| App và Agent khác namespace mạng | URL localhost sai |
| Secret hoặc environment chỉ đặt cho Agent | Ứng dụng không nhận cấu hình SDK cần thiết |

Mọi biến cấu hình phải tới đúng tiến trình. Không cần đặt mọi biến giống nhau trên tất cả container; cần đặt theo vai trò và hướng dẫn của SDK.

Với Lambda, Azure Functions và các môi trường serverless khác, dùng hướng dẫn tương ứng của Datadog thay vì áp dụng nguyên sơ đồ host có Agent truyền thống. Trang thêm SDK dẫn tới các nhánh môi trường được hỗ trợ. [Tài liệu Add the Datadog SDK](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/)

## 13. Kiểm chứng cài đặt theo bốn lớp

### Lớp 1 — artifact có trong môi trường chạy

Xác nhận tên package, version đã resolve và artifact trong runtime.

Ví dụ các câu hỏi:

```text
Python nào đang chạy?
npm package có trong node_modules cuối không?
JVM đọc được đúng JAR không?
.NET load native profiler từ đâu?
PHP-FPM dùng extension nào?
Binary Go có được build đúng pipeline không?
```

### Lớp 2 — SDK thực sự được nạp

Xem startup logs hoặc công cụ chẩn đoán của SDK. Startup logs có thể cho biết cấu hình áp dụng, version và lỗi kết nối tùy ngôn ngữ. Không giả định mọi SDK xuất cùng một tên trường hay vị trí log. [Tài liệu Tracer Startup Logs](https://docs.datadoghq.com/tracing/troubleshooting/tracer_startup_logs/)

Ghi lại:

```text
SDK version
Runtime version
Service/env/version hiệu lực
Endpoint Agent hiệu lực
Integration cần kiểm tra
Lỗi hoặc cảnh báo khởi động
```

### Lớp 3 — đường truyền tới Agent

Nếu có lỗi kết nối, kiểm tra từ môi trường ứng dụng: hostname, port, socket, quyền truy cập và listener của Agent.

Một kết nối TCP mở chỉ chứng minh được một phần mạng, chưa chứng minh tracer tạo đúng payload hoặc Agent chuyển được dữ liệu ra Datadog.

Tài liệu connection errors cung cấp chẩn đoán theo ngôn ngữ, chẳng hạn công cụ tạo sample trace của Java. Một sample chẩn đoán kết nối không thay thế request qua framework thật của ứng dụng. [Tài liệu APM Connection Errors](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/)

### Lớp 4 — trace cho công việc thực tế

Chạy một số request lab qua endpoint được instrument. Sau đó xem đúng môi trường, service và cửa sổ thời gian trong APM.

Tiêu chí mẫu:

| Tiêu chí | Bằng chứng cần xem |
|---|---|
| Có span cho request | Span gốc hoặc entry span phù hợp |
| Đúng service/env/version | Metadata hiệu lực trên dữ liệu |
| Đúng endpoint | Resource/route phù hợp instrumentation |
| Độ trễ có nghĩa | So với tác vụ thử và các bước quan sát được |
| Không trùng rõ ràng | Không có nhiều span cùng nghĩa do nạp chồng |
| Không có lỗi gửi | Startup/runtime diagnostics phù hợp |

Không dùng health endpoint không chạy qua framework mong muốn làm bằng chứng duy nhất cho coverage của API nghiệp vụ.

## 14. Khi có trace nhưng chưa đủ dữ liệu

Trace đầu tiên chỉ xác nhận một đường hoạt động. Nó chưa xác nhận mọi database call, background job hay downstream request đã được quan sát.

Một ma trận kiểm tra hữu ích:

| Luồng | Cách kích hoạt thử | Cần quan sát |
|---|---|---|
| HTTP vào | Gọi /work | Server span của framework |
| HTTP ra | Request tới dịch vụ thử | Client span nếu integration hỗ trợ |
| Database | Thao tác với database lab | Span driver tương ứng |
| Background task | Tạo một job thử | Entry span và ngữ cảnh phù hợp |
| Logic riêng | Chạy đường mã cần đo | Custom span khi đã thiết kế |

Nếu một cột thiếu, quay về compatibility, integration và cách nạp trước khi thay đổi sampling.

Không kết luận “SDK không cài được” chỉ vì một integration chưa xuất span. Cũng không kết luận “đã bao phủ mọi thứ” từ một HTTP server span duy nhất.

### Giới hạn về số lượng trace

Dữ liệu có thể chịu sampling và retention theo cấu hình. Một request không xuất hiện trong cửa sổ tìm chưa đủ chứng minh SDK không chạy.

Dùng đồng thời startup diagnostics, trạng thái Agent và request lab có thể nhận diện để xác định lỗi ở lớp nào. Không yêu cầu số trace hiển thị luôn bằng số request đã gửi nếu chưa xác nhận các chính sách liên quan.

## 15. Quản lý phiên bản và nâng cấp có thể đối chiếu

Một cài đặt có thể lặp lại cần ghi:

```text
Runtime
OS/CPU và image nền
SDK version
Framework và integration chính
Cách nạp SDK
Entrypoint
Agent version
Đường truyền
Service/env/version
Kết quả kiểm chứng của các luồng đại diện
```

Với dependency package, lưu phiên bản theo cơ chế quản lý dependency của dự án. Với JAR, extension hoặc native tracer, giữ artifact và version đủ rõ để build lại.

Khi nâng cấp:

1. Đọc compatibility và migration guide của nhánh mới.
2. Tách nâng major SDK khỏi những thay đổi runtime lớn nếu có thể.
3. Build artifact cuối cùng.
4. Chạy lại các luồng đại diện.
5. Đối chiếu service naming, span, lỗi và hiệu năng ứng dụng.
6. Ghi các khác biệt có chủ đích.
7. Triển khai theo quy trình vận hành của tổ chức.

Không dùng “lệnh cài latest chạy thành công” làm kiểm chứng tương thích. Dependency manager cài được một package chưa chứng minh mọi đường mã ứng dụng hoạt động đúng với instrumentation.

Cũng không bật hàng loạt khả năng ngoài tracing để xử lý việc chưa thấy trace. Giữ mục tiêu đầu tiên đủ hẹp: SDK được nạp và luồng đại diện tạo dữ liệu có nghĩa.

## 16. Bài tập và tự kiểm tra

### Bài tập A — Python sai môi trường

Đã cài ddtrace ở Python trên host nhưng ứng dụng chạy trong container. Trước khi cài lại lần nữa, cần kiểm tra gì?

Kiểm tra image runtime, interpreter, dependency và entrypoint của container. Cài trên host không chứng minh môi trường bên trong có SDK.

### Bài tập B — Node nạp muộn

Ứng dụng import framework trước rồi mới gọi tracer init. Server vẫn trả HTTP 200 nhưng trace thiếu route hoặc span thư viện.

Hướng điều tra là kiểm tra thứ tự nạp, module system và entrypoint build. Không bắt đầu bằng việc gán một API key vào ứng dụng.

### Bài tập C — Java đặt sai argument

Lệnh sau có vấn đề gì?

```text
java -jar checkout.jar -javaagent:/opt/datadog/dd-java-agent.jar
```

Tùy chọn javaagent cần ở vị trí JVM option trước `-jar`, như mẫu trong bài.

### Bài tập D — Go build không instrument

CI có cài Orchestrion nhưng lệnh build cuối vẫn tạo binary bằng đường khác. Runtime có DD_SERVICE đúng. Có đủ để nói binary được instrument không?

Không. Cần xác nhận lệnh build và artifact thực tế; biến runtime không thay thế bước instrumentation ở compile time.

### Bài tập E — .NET hoặc PHP khác runtime phục vụ

Công cụ chẩn đoán trong shell cho thấy tracer có mặt nhưng website không có trace. Cần đối chiếu tiến trình nào?

Tiến trình phục vụ thật, môi trường được nó nhận, artifact native hoặc extension và cơ chế restart/host tương ứng. Shell và service có thể dùng cấu hình khác nhau.

### Câu hỏi tự kiểm tra

1. Agent và SDK nằm ở đâu trong đường thu thập trace?
2. Compatibility cần xét ngoài tên ngôn ngữ những gì?
3. SSI khác tự quản lý SDK ở trách nhiệm nào?
4. Vì sao một package có trên đĩa chưa đủ chứng minh đang nạp?
5. Python wrapper, Node preload và Java javaagent khác nhau thế nào?
6. CommonJS và ESM có thể cần cách nạp khác nhau ra sao?
7. Vì sao .NET và PHP phải đối chiếu runtime phục vụ thật?
8. Instrumentation của Go có thể phụ thuộc bước build như thế nào?
9. Startup logs và trace thực tế bổ sung cho nhau ra sao?
10. Những thông tin nào cần giữ để lần nâng cấp sau có thể đối chiếu?

Bạn đã nắm được chủ đề khi có thể chọn đúng nhánh cài đặt cho một ứng dụng cụ thể, nạp SDK bằng cơ chế phù hợp và kiểm chứng trace từ tiến trình thực sự phục vụ công việc.