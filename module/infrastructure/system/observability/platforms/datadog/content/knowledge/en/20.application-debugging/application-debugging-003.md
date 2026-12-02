# Liên kết lỗi với logs, traces, RUM và source code

Một lỗi trên giao diện có thể bắt nguồn từ code frontend, một request backend, dependency phía sau hoặc cách xử lý response. Để điều tra, cần nối những bằng chứng cụ thể thay vì ghép các màn hình chỉ vì chúng cùng xuất hiện gần thời điểm sự cố.

Bài học thuộc chương **Gỡ lỗi ứng dụng** của module Datadog. Bạn sẽ đi từ một error event hoặc Error Tracking issue tới logs, distributed trace, trải nghiệm người dùng trong RUM và source code của đúng bản phát hành.

Mục tiêu là tạo một chuỗi bằng chứng có thể kiểm tra: người dùng gặp gì, request nào liên quan, backend chạy qua đâu, lỗi được ghi ở bước nào và dòng code nào của artifact đang chạy cần được xem xét.

## 1. Mỗi tín hiệu trả lời một phần câu hỏi

| Tín hiệu | Câu hỏi chính |
| --- | --- |
| Error Tracking | Những lỗi tương tự nào đang lặp lại và cần ưu tiên? |
| RUM | Người dùng ở view/action nào và request phía browser diễn ra thế nào? |
| Trace | Một lần thực thi đi qua service/dependency nào? |
| Logs | Ứng dụng ghi nhận điều kiện, kết quả hoặc exception nào? |
| Source code | Code nào của đúng build/commit tạo ra hành vi cần điều tra? |

Error Tracking gom các lỗi tương tự thành issue và hỗ trợ ưu tiên điều tra. Các khả năng hiển thị bổ sung phụ thuộc nguồn lỗi như RUM, Logs hoặc APM. [Nguồn: Error Tracking](https://docs.datadoghq.com/error_tracking/).

Một issue không phải một request. Nó có thể chứa nhiều occurrences qua thời gian. Khi cần nối logs hoặc trace, chọn một occurrence/sample cụ thể trước.

Ngược lại, một trace có thể có nhiều error spans hoặc nhiều logs lỗi. Đếm số log lỗi không tự bằng số người dùng bị ảnh hưởng hoặc số giao dịch thất bại.

## 2. Vẽ chuỗi liên kết trước khi tìm dữ liệu

Một đường điều tra checkout có thể là:

```text
Error occurrence trong RUM
       |
       v
Session / view / action liên quan
       |
       v
Resource: POST /checkout
       |
       | distributed trace context
       v
Backend trace: checkout-api -> payment-api
       |
       +--> log của span/request lỗi
       |
       +--> stack frame -> source code đúng commit

Frontend stack frame
       |
       +--> source map -> file/line gốc
       |
       +--> repository context của frontend build
```

Không phải mọi error event đều có tất cả liên kết trên. Ví dụ, lỗi JavaScript xảy ra trước khi gửi request có thể không có backend trace; một lỗi batch backend có thể không liên quan đến RUM.

Mỗi cạnh cần một kiểu bằng chứng:

| Cạnh | Bằng chứng mạnh |
| --- | --- |
| RUM resource → trace | Trace context/ID được integration nhận diện |
| Trace → log | Trace ID và context của log |
| Error → code | Stack frame, artifact và metadata đúng build |
| Error occurrence → RUM view | Session/view/action context của event |
| Hai symptoms → cùng sự cố nghiệp vụ | Chuỗi request đã xác nhận và ngữ cảnh liên quan |

“Cùng host” hoặc “cách nhau vài giây” là gợi ý để tìm tiếp. Chúng yếu hơn định danh của cùng lần thực thi.

## 3. Issue grouping khác với correlation theo request

Error Tracking tạo fingerprint từ các đặc điểm lỗi như type, message và stack, rồi gom lỗi có fingerprint tương ứng thành issue. Explorer có thể hợp nhất việc xem nguồn lỗi RUM, Logs và APM, nhưng điều đó không biến mọi symptoms xuyên nhiều service thành cùng một execution. [Nguồn: Error Tracking Explorer](https://docs.datadoghq.com/error_tracking/explorer/).

Một sự cố thanh toán có thể tạo:

- Exception trong payment-api.
- Log lỗi tại checkout-api.
- HTTP 500 mà browser nhận được.
- Một JavaScript Error do frontend ghi nhận để báo thao tác thất bại.

Các bản ghi có thể khác type, stack và service. Không ép chúng chung fingerprint chỉ để danh sách issue trông gọn hơn.

Khi xem một issue, ghi rõ:

```text
Issue:
Nguồn error sample:
Occurrence được chọn:
Thời điểm:
Service / env / version:
Error type / message:
Stack frame có ý nghĩa:
Các IDs/context sẵn có:
```

Nếu không có sample chi tiết, kiểm tra data collection và retention trước khi suy rằng issue “không có nguyên nhân”. Dữ liệu tổng hợp về issue và một sample đầy đủ có thể có điều kiện khả dụng khác nhau.

## 4. Chuẩn bị metadata nhất quán nhưng không gán sai service

Một hệ thống có thể dùng:

| Thành phần | Service | Version minh họa |
| --- | --- | --- |
| Frontend web | checkout-web | web-v14 |
| API nhận checkout | checkout-api | api-v28 |
| Dependency payment | payment-api | payment-v9 |

Environment `lab` có thể giống nhau, nhưng service và version của từng thành phần không cần giống nhau. Không gán `checkout-web` cho backend chỉ để bộ lọc dễ dùng.

Đối với source code, mỗi build cần ánh xạ về repository và commit của chính nó. `version` có thể là release label; không mặc định label đó chính là Git SHA.

Một mã lab có kiểm soát có thể được đưa vào các tín hiệu:

```text
lab_case = application-debugging-003
lab_run_id = run-a
```

Đây là dữ liệu bổ sung của bài thử, không phải trường correlation tự động của Datadog. Ứng dụng cần gắn hoặc truyền nó đúng theo thiết kế.

Không dùng mã lab thay Trace ID. Mã run giúp khoanh tập thử; Trace ID giúp nhận diện một lần thực thi đã được tracing instrument.

## 5. Đảm bảo lỗi có dữ liệu phù hợp để điều tra

Một dòng message “request failed” chưa chắc có đủ stack và context cho Error Tracking.

Datadog có yêu cầu theo từng nguồn. Với APM, troubleshooting nêu các trường `error.type`, `error.message`, `error.stack`; với RUM, nguồn lỗi và stack cũng quyết định error có được Error Tracking xử lý hay không. Lỗi nguồn `network` không tự được xử lý như một JavaScript error có stack. [Nguồn: Error Tracking Troubleshooting](https://docs.datadoghq.com/error_tracking/troubleshooting/).

Với error logs, cần kiểm tra service, mức severity và các error attributes đúng schema; `error.kind` và `error.stack` có vai trò trong dữ liệu log lỗi. [Nguồn: Track Backend Error Logs](https://docs.datadoghq.com/error_tracking/backend/logs/).

Một JSON log minh họa:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "version": "api-v28",
  "status": "error",
  "message": "Checkout failed after payment call",
  "dd.trace_id": "<TRACE_ID_DO_TRACER_TAO>",
  "dd.span_id": "<SPAN_ID_DANG_ACTIVE>",
  "error": {
    "kind": "PaymentFailure",
    "message": "Simulated payment dependency failure",
    "stack": "PaymentFailure: Simulated failure\n  at PaymentClient.charge(PaymentClient.java:42)\n  at CheckoutService.submit(CheckoutService.java:78)"
  },
  "lab_case": "application-debugging-003",
  "lab_run_id": "run-a"
}
```

Các IDs và tên file/line trong ví dụ là minh họa cấu trúc. Khi kiểm chứng, dùng event do ứng dụng thật tạo và giữ định danh dưới dạng chuỗi.

Không chỉ nối thêm chữ “error” vào message rồi kỳ vọng hệ thống tự khôi phục stack, active context hoặc dữ liệu đã mất.

## 6. Đi từ error log tới trace

Log cần được ghi trong active tracing context hoặc được bổ sung correlation qua cơ chế SDK hỗ trợ. Các trường phải được encoder xuất và pipeline parse đúng.

Datadog dùng trace/span IDs cùng các trường service/env/version để hỗ trợ logs–traces correlation. Một log có Trace ID vẫn có thể trỏ tới trace không ingest hoặc không được giữ. [Nguồn: Connect Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Quy trình kiểm tra:

1. Tìm log lỗi của đúng service, environment, run và thời gian.
2. Mở event để xác nhận Trace ID đã được nhận diện.
3. Dùng liên kết mở trace.
4. Kiểm tra resource, version, thời gian và service chain.
5. Chọn span liên quan tới log, thay vì chỉ đọc root span.

Nếu cần tìm log khác của cùng execution, dùng Trace ID đã xác nhận. Khi xem Logs trong trace panel, phân biệt chế độ Trace ID với chế độ host/container/pod trong cùng khoảng thời gian. [Nguồn: Correlated Logs in the Trace Panel](https://docs.datadoghq.com/tracing/troubleshooting/correlated-logs-not-showing-up-in-the-trace-id-panel/).

Một log trên cùng host có thể thuộc request khác. Một log cùng Trace ID nhưng khác Span ID có thể thuộc bước khác trong cùng trace và vẫn hữu ích.

## 7. Đi từ RUM tới backend qua đúng resource

RUM giúp nhìn lỗi trong bối cảnh view, action và resource request. Với request cần correlation, Browser SDK phải được cấu hình URL tracing phù hợp; backend cần instrumentation và tiếp nhận distributed context. [Nguồn: Connect RUM and Traces](https://docs.datadoghq.com/tracing/other_telemetry/rum/).

Một quy trình:

1. Chọn error occurrence trong RUM.
2. Xem session/view/action gắn với event.
3. Tìm resource request phù hợp về URL, method, thời gian và ngữ cảnh.
4. Mở backend trace từ resource có correlation.
5. Xác nhận backend nhận đúng request mục tiêu.

Session ID hoặc View ID không phải định danh của một HTTP request. Một view có thể gửi nhiều requests giống URL, kể cả retries hoặc polling.

Cũng không mặc định error JavaScript tùy chỉnh trực tiếp mang Trace ID của request vừa kết thúc. Có thể cần đi qua resource và dùng các bằng chứng bổ sung của ứng dụng.

Ví dụ phản chứng: browser có TypeError do đọc một thuộc tính chưa tồn tại trước khi gọi API. Khi đó, không tìm thấy backend trace cho lỗi này là điều có thể đúng, chứ chưa chứng minh integration hỏng.

## 8. Bài lab frontend ghi nhận lỗi có stack

Giả định trang lab đã cài Browser RUM SDK, đã cấu hình tracing cho `https://api.lab.example` và backend có endpoint lỗi thử nghiệm. Đoạn sau minh họa một lỗi được ghi nhận thủ công:

```javascript
import { datadogRum } from '@datadog/browser-rum';

async function runCheckoutLab() {
  const runId = 'run-a';

  try {
    const response = await fetch(
      'https://api.lab.example/lab/checkout',
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Lab-Run': runId
        },
        body: JSON.stringify({ scenario: 'simulated_failure' })
      }
    );

    if (!response.ok) {
      throw new Error(
        'Checkout lab failed with HTTP ' + response.status
      );
    }
  } catch (error) {
    datadogRum.addError(error, {
      lab_case: 'application-debugging-003',
      lab_run_id: runId
    });
  }
}
```

API `addError` hỗ trợ thêm context cho error event; context giúp khoanh phép thử, còn RUM context cung cấp view/session liên quan. [Nguồn: Browser RUM Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

Các điều kiện của lab cần được chuẩn bị:

- Endpoint có hành vi lỗi đã biết và không tạo tác dụng phụ thật.
- CORS chấp nhận request cùng các headers cần thiết của phép thử.
- Backend tiếp nhận mã run nếu muốn gắn nó vào log/span.
- RUM resource được thu và có distributed tracing context.
- Lỗi được phát sinh sau khi SDK khởi tạo.

Ví dụ cố ý tạo một JavaScript Error khi response không thành công. Nó không có nghĩa mọi HTTP 500 tự biến thành một Error Tracking issue có stack.

Trong ứng dụng thật, định nghĩa rõ khi nào cần báo một lỗi đã được xử lý, tránh ghi lặp cùng error bằng nhiều đường ngoài chủ đích.

## 9. Từ stack trace tới code của đúng build

Source Code Integration giúp liên kết telemetry và stack frames với repository, source snippets và context links. [Nguồn: Source Code Integration](https://docs.datadoghq.com/source_code/).

Để mở đúng code, cần ít nhất một ánh xạ đáng tin cậy giữa:

```text
Telemetry của version đang chạy
        |
        v
Artifact/build
        |
        v
Repository + commit
        |
        v
File path + line/column của frame
```

Datadog có thể đọc Git metadata từ build artifacts và gắn các tags như `git.commit.sha`, `git.repository_url` lên spans theo hướng dẫn SDK. [Nguồn: Service Mapping for Source Code Integration](https://docs.datadoghq.com/source_code/service-mapping/).

Khi mở code, xác nhận commit tương ứng với version tạo event. Không dùng nhánh mặc định hiện tại để giải thích một lỗi từ bản phát hành cũ nếu code đã thay đổi.

Một backend exception có thể được throw lại hoặc wrap qua nhiều lớp. Frame ứng dụng đầu tiên là điểm bắt đầu điều tra, không luôn là dòng tạo ra nguyên nhân gốc.

Nếu source link không xuất hiện, phân biệt thiếu repository mapping, thiếu commit, path không khớp, quyền repository hoặc artifact chưa có metadata. Việc trace đã nối được không tự chứng minh Source Code Integration đã hoàn tất.

## 10. JavaScript minified cần source map phù hợp

Frontend production thường dùng bundle được minify. Stack frame như một dòng trong `app.abc123.js` khó đọc nếu không ánh xạ về source gốc.

Source maps giúp unminify stack traces thành file/line/code gốc; việc liên kết repository lại là một lớp bổ sung. [Nguồn: Upload JavaScript Source Maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

Tài liệu hiện tại có hai phương pháp matching:

| Phương pháp | Điều kiện cần kiểm tra |
| --- | --- |
| Debug ID | Bundle và source map cùng Debug ID, SDK hỗ trợ |
| Service + version | Đúng service/version của events và đường dẫn bundle |

Debug ID được tài liệu khuyến nghị, với yêu cầu SDK tương ứng; Browser RUM cần 7.6.0+ hoặc Browser Logs cần 7.10.0+ cho cách matching được mô tả. [Nguồn: Debug ID source map matching](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/#debug-id-recommended).

Ví dụ các lệnh CI dự kiến cho phương pháp Debug ID:

```bash
datadog-ci sourcemaps inject ./dist
datadog-ci sourcemaps upload ./dist --debug-id
```

Đây là ví dụ cấu hình pipeline, không phải thao tác cần chạy khi đang đọc một incident. Công đoạn inject sửa artifacts; phải triển khai đúng bộ artifacts đã được xử lý và tính các byte-dependent artifacts ở đúng thứ tự build.

Không kết hợp cờ `--debug-id` với các cờ service/version/path của phương pháp khác.

## 11. Matching theo service/version và kiểm chứng source map

Nếu dùng cách service/version, một lệnh minh họa:

```bash
datadog-ci sourcemaps upload ./dist --service checkout-web --release-version web-v14 --minified-path-prefix https://web.lab.example/assets
```

Các giá trị phải khớp events frontend và vị trí bundle được phục vụ. Source map cần tương ứng đúng file minified từ cùng build. [Nguồn: source map matching theo service/version](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/#service-and-version).

Trong bài lab, hãy kiểm tra bằng một error mới sau khi pipeline và deployment đã đúng:

| Dữ liệu | Bằng chứng cần xác nhận |
| --- | --- |
| Event | Thuộc checkout-web/web-v14 hoặc build đang thử |
| Bundle | URL/hash đúng artifact đang được browser tải |
| Source map | Được upload cho matching method đã chọn |
| Stack gốc | File/function/line có ý nghĩa |
| Repository | Mở đúng commit của frontend build |

Upload thành công chưa đủ chứng minh matching đúng. Một mapping sai có thể không unminify được hoặc dẫn người đọc tới artifact khác.

Cũng không dùng source map của backend cho frontend chỉ vì cùng số release của hệ thống. Mỗi bundle/build cần bộ thông tin phù hợp của chính nó.

## 12. Code snippet là bằng chứng vị trí, chưa phải kết luận nguyên nhân

Datadog có thể hiển thị code snippets trong issue và context links để mở file, blame hoặc commit liên quan. [Nguồn: Code Snippets and Context Links](https://docs.datadoghq.com/source_code/snippets-and-links/).

Khi đọc code, đặt các câu hỏi:

- Frame này thuộc app hay dependency?
- Error được tạo tại đây hay chỉ được bắt/throw lại?
- Giá trị đầu vào nào làm nhánh này chạy?
- HTTP error là nguyên nhân hay hậu quả của lỗi sâu hơn?
- Commit có thay đổi phần logic liên quan không?
- Có bằng chứng nào bác bỏ giả thuyết đang xét?

Nhãn Suspected Cause là một phân loại giả thuyết ban đầu; tài liệu mô tả nó nhằm hỗ trợ triage, không thay thế điều tra nguyên nhân. [Nguồn: Suspected Causes](https://docs.datadoghq.com/error_tracking/suspected_causes/).

Tương tự, lỗi bắt đầu sau deployment là bằng chứng thời gian hữu ích nhưng chưa đủ nói commit đó gây lỗi. Traffic, feature flags, dữ liệu đầu vào hoặc dependency cũng có thể thay đổi cùng lúc.

Một kết luận có căn cứ phải nối code với điều kiện thực thi và kiểm chứng trên trường hợp cụ thể.

## 13. Case study: checkout thất bại do dependency

Xét dữ liệu lab giả định:

| Bằng chứng | Quan sát |
| --- | --- |
| RUM error | Người dùng gặp thông báo thao tác checkout thất bại |
| RUM resource | POST /lab/checkout trả 500 |
| Backend trace | checkout-api gọi payment-api, lời gọi đó thất bại |
| Log checkout-api | Ghi PaymentFailure trong cùng Trace ID |
| Stack backend | PaymentClient và CheckoutService trong api-v28 |
| Source frontend | Nhánh xử lý response lỗi trong web-v14 |
| Source backend | Code của commit tương ứng api-v28 |

Chuỗi lập luận phù hợp:

1. Error frontend phản ánh failure mà người dùng nhìn thấy.
2. Resource có correlation xác nhận request backend tương ứng.
3. Trace thu hẹp lỗi vào đường gọi payment-api.
4. Log cung cấp exception/context của bước xử lý.
5. Source code đúng build giúp đặt giả thuyết cụ thể về điều kiện gây lỗi.

Nếu frontend chỉ báo lỗi vì backend trả 500, việc sửa message frontend chưa xử lý nguyên nhân backend. Ngược lại, nếu backend trả 200 nhưng frontend parse sai schema, source frontend có thể mới là điểm cần sửa.

Không cộng một RUM error, ba log errors và hai error spans thành sáu giao dịch thất bại. Chúng có thể là nhiều biểu hiện của cùng một execution.

## 14. Sampling, retention và quyền truy cập tạo khoảng trống

Một số liên kết không mở được vì dữ liệu không còn khả dụng, không phải vì IDs sai.

| Quan sát | Các điều kiện cần phân biệt |
| --- | --- |
| Log có Trace ID, trace thiếu | Trace không ingest/retain hoặc ngoài phạm vi xem |
| Issue có nhưng sample rỗng | Điều kiện giữ dữ liệu chi tiết của nguồn |
| Trace có, RUM không có | Phiên không được thu/giữ hoặc không phải request từ RUM |
| Source link thiếu | Metadata, mapping hoặc quyền repository |
| RUM error có, resource thiếu | Resource collection, thời điểm hoặc code path không gửi request |

Tài liệu troubleshooting Error Tracking lưu ý sample APM trong issue có điều kiện retention riêng; error được xử lý và error sample có thể mở không phải cùng một khẳng định. [Nguồn: Error Tracking — No error samples](https://docs.datadoghq.com/error_tracking/troubleshooting/#no-error-samples-found-for-an-issue).

Khi điều tra, ghi nguồn Live/index hoặc cửa sổ dữ liệu tương ứng. Một liên kết hoạt động ngay khi phát sinh lỗi có thể không còn hoạt động nhiều ngày sau nếu thời hạn lưu giữa các tín hiệu khác nhau.

Đừng tăng sampling mọi tín hiệu ngay khi thiếu một cạnh. Trước hết xác nhận dữ liệu từng tồn tại ở đâu, ID được nhận diện đúng chưa và người xem có đang chọn đúng scope không.

## 15. Bài thực hành: nối một occurrence từ đầu tới code

Chuẩn bị một frontend lab và backend đã instrument, có error logs được thu và một endpoint lỗi thử nghiệm. Source maps và repository integration được thiết lập theo phương pháp mà môi trường hỗ trợ.

### Bước 1 — Ghi baseline build

Lưu service/env/version của frontend, backend và dependency; ghi commit tương ứng. Không điền cùng một version cho tất cả nếu chúng là các artifacts khác nhau.

### Bước 2 — Gây một lỗi có kiểm soát

Dùng một `lab_run_id` mới và thao tác trên browser. Ghi thời điểm, view/action và HTTP result. Nếu dùng code ở mục 8, xác nhận endpoint là dữ liệu lab, không tạo giao dịch thật.

### Bước 3 — Chọn đúng error occurrence

Trong RUM hoặc Error Tracking, lọc env/service/version và mã lab nếu có. Chọn event của lần chạy, ghi issue ID riêng với occurrence/event ID.

### Bước 4 — Xác nhận resource và trace

Từ view/action, tìm resource đúng method/URL/thời gian. Dùng correlation mở trace và đối chiếu mã run nếu backend có ghi.

Không dùng một resource khác cùng URL làm đại diện chỉ vì request mục tiêu không có trace.

### Bước 5 — Nối logs bằng Trace ID

Từ span liên quan, mở log theo Trace ID. Kiểm tra exception, version và thứ tự nghiệp vụ. Đọc toàn bộ stack cần thiết, không chỉ dòng message đầu.

### Bước 6 — Mở source đúng build

Frontend: xác nhận stack đã unminify và map về đúng bundle/build.

Backend: xác nhận repository/commit và file/line của frame. Nếu link tự động thiếu, ghi thiếu điều kiện nào; không mở HEAD rồi coi là code đang chạy.

### Bước 7 — Kiểm chứng với một trường hợp đối chứng

Chọn một trong các trường hợp:

- Lỗi thuần frontend trước khi có HTTP request.
- Backend lỗi nhưng frontend xử lý có chủ đích và không báo thêm JavaScript Error.
- Một build frontend khác với source map/metadata riêng.
- Một run thành công để đối chiếu trace và logs.

Mục tiêu là thấy cạnh nào nên tồn tại và cạnh nào có thể không có trong mỗi tình huống.

### Bước 8 — Lưu bảng bằng chứng

| Phần | Định danh/link hoặc quan sát |
| --- | --- |
| Issue và nguồn | Điền thực tế |
| Occurrence/error event | Điền thực tế |
| RUM session/view/action | Điền thực tế |
| Resource request | Điền thực tế |
| Trace ID và span liên quan | Điền thực tế |
| Log lỗi theo Trace ID | Điền thực tế |
| Frontend bundle/source map | Điền thực tế |
| Backend repository/commit | Điền thực tế |
| Giả thuyết | Điền thực tế |
| Phép kiểm chứng tiếp | Điền thực tế |

Kết thúc traffic lab và giữ lại cấu hình đã được thống nhất cho môi trường thực hành. Không đánh dấu một issue đã sửa chỉ vì hoàn thành phép nối dữ liệu.

## 16. Chẩn đoán nhanh khi chuỗi bị đứt

| Triệu chứng | Kiểm tra ưu tiên |
| --- | --- |
| HTTP 500 không thành RUM Error Tracking issue | Có JavaScript error/stack và nguồn phù hợp không? |
| Error log không vào issue | Severity, service, error attributes và collection settings |
| Log nguồn có ID, Datadog không nhận diện | JSON/parser, kiểu chuỗi và reserved mapping |
| RUM resource không có trace | Allowed tracing URL, headers, backend instrumentation và sampling |
| Có cùng session nhưng không chắc cùng request | Resource context, Trace ID và mã run |
| Stack minified vẫn khó đọc | Matching method, bundle, source map và SDK version |
| Source mở đúng file nhưng sai dòng | Commit/build/path hoặc map không tương ứng |
| Error ở frontend và backend không cùng issue | Grouping theo đặc điểm/service; nối bằng execution context |
| Có issue nhưng không có sample | Retention và điều kiện mẫu của nguồn |
| Dữ liệu đầy đủ nhưng giả thuyết chưa chắc | Đối chứng, input và kiểm thử hành vi |

Bắt đầu từ ranh giới gần nơi dữ liệu còn đúng nhất. Nếu source log đã thiếu ID, sửa mapping phía sau không khôi phục được ID; nếu trace không còn sẵn, đổi source map không giúp mở trace.

## 17. Tự đánh giá

Hãy giải thích được các điểm sau:

1. Issue ID khác Trace ID và error occurrence ID thế nào?
2. Vì sao cùng session/view chưa chứng minh cùng HTTP request?
3. Vì sao source code phải khớp artifact/commit thay vì chỉ cùng repository?
4. Source map và repository integration bổ sung cho nhau ra sao?
5. Một log có Trace ID nhưng không có trace đích có thể là hành vi đúng trong trường hợp nào?
6. Bằng chứng nào cần có trước khi quy lỗi cho một commit?

Bạn đã hoàn thành mục tiêu khi có thể trình bày một lỗi từ trải nghiệm người dùng tới request, log và code bằng các định danh đúng, đồng thời chỉ rõ những cạnh chưa được xác nhận. Chuỗi bằng chứng đó giúp gỡ lỗi ứng dụng có căn cứ và giảm thời gian dò tìm giữa nhiều nguồn dữ liệu.