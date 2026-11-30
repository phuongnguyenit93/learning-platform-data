# Kết hợp RUM, Synthetic test và trace để điều tra lỗi frontend

Một trang checkout có thể tải được nhưng không hiển thị giá, một nút có thể nhận click nhưng không hoàn tất hành trình, và API có thể trả HTTP 200 trong khi người dùng vẫn gặp lỗi. Để điều tra những trường hợp này, cần quan sát cả trạng thái giao diện, các request từ trình duyệt và công việc phía server.

Bài thực hành dùng Datadog RUM, Synthetic browser test và APM trace để đi theo một hành trình cụ thể: mở trang báo giá, bấm tải báo giá, chờ kết quả và xác nhận tổng tiền xuất hiện. Hệ thống minh họa có frontend `shop-web`, backend `quote-api` và môi trường `lab`. Đây là một hành trình đọc dữ liệu giả lập, không thực hiện thanh toán.

Các địa chỉ, phiên bản, mốc thời gian và số liệu trong bài do tình huống học tập đặt ra. Thay chúng bằng giá trị của môi trường thực hành và ghi kết quả quan sát được; không xem ví dụ là bằng chứng về một hệ thống đã triển khai.

## 1. Đặt câu hỏi điều tra và tiêu chí hoàn thành

Ba nguồn dữ liệu phục vụ ba câu hỏi khác nhau:

- RUM: người dùng hoặc phiên trình duyệt nào bị ảnh hưởng, ở trang nào, sau thao tác nào, trên phiên bản nào?
- Synthetic browser test: có tái hiện được một hành trình đã định nghĩa dưới điều kiện kiểm soát hay không, và nó thất bại ở bước nào?
- APM trace: request cụ thể đã đi qua backend như thế nào, mất thời gian ở đâu và có lỗi xử lý nào?

Bài học hoàn thành khi bạn tạo được một chuỗi bằng chứng từ bước thất bại của hành trình đến resource trong trình duyệt và trace backend tương ứng khi request thực sự đến server và có dữ liệu trace khả dụng. Với lỗi thuần frontend hoặc request bị chặn trước server, phải giải thích được vì sao không có trace tương ứng.

Đầu ra gồm cấu hình quan sát đã ghi lại, kịch bản Synthetic có assertion về kết quả giao diện, một baseline thành công, ít nhất hai lượt gây lỗi có kiểm soát, bảng phân loại nguyên nhân và kết quả kiểm chứng bản sửa.

Không đặt mục tiêu “mọi lỗi đều phải có trace”. Một lỗi JavaScript trước khi gửi request và một lỗi CORS ở preflight cần đường điều tra khác với một HTTP 500 đã được backend xử lý.

Mỗi kết luận cần có phạm vi: phiên bản frontend/backend, browser, vị trí chạy, thời gian, test run hoặc RUM session và điều kiện tái hiện. Câu “frontend đang lỗi” chưa đủ để nhóm khác kiểm tra lại.

## 2. Vẽ đường đi của hành trình và các điểm nối

Topology minh họa:

```mermaid
flowchart LR
    U[Trình duyệt người dùng lab] --> W[shop-web]
    S[Synthetic browser test] --> W
    W --> Q[quote-api]
    Q --> D[Kho dữ liệu giả lập]
    U -. RUM events .-> R[RUM]
    S -. Kết quả từng bước .-> T[Synthetic results]
    Q -. APM spans .-> A[APM]
    R -. Resource có context phù hợp .-> A
    T -. Request của test được liên kết .-> A
```

RUM session, Synthetic test run và APM trace không phải cùng một định danh. Một session có nhiều view; một view có nhiều action/resource; một test run có nhiều bước; mỗi bước có thể tạo nhiều request và nhiều trace.

Lập bảng liên kết theo chiều từ lớn đến nhỏ:

| Cấp độ | Thông tin ghi lại | Ý nghĩa |
| --- | --- | --- |
| Hành trình | Tên test, bước và assertion | Điều người dùng cần đạt |
| Phiên trình duyệt | Session, view, action liên quan | Ngữ cảnh trải nghiệm |
| Resource | URL đã chuẩn hóa, method, thời gian, kết quả | Một request hoặc tài nguyên cụ thể |
| Trace | Trace ID và span liên quan | Công việc phía backend của request |
| Triển khai | Frontend version và backend version | Mã nào đang chạy ở mỗi phía |

Trace ID giống nhau giữa một resource và trace là bằng chứng liên kết mạnh hơn việc hai biểu đồ cùng tăng quanh một phút. Tuy nhiên, có liên kết không tự chứng minh backend là nguyên nhân của lỗi giao diện; cần đọc kết quả xử lý và đoạn mã frontend tiếp nhận nó.

Nếu resource có redirect, xác nhận request nào đang xem. Trace của endpoint đầu tiên không nhất thiết giải thích response của endpoint sau redirect. Tương tự, một click có thể gọi nhiều API; chọn đúng request phục vụ kết quả bị lỗi.

## 3. Chuẩn bị môi trường và định danh phiên bản

Dùng một trang lab với dữ liệu cố định, ví dụ:

```text
Frontend: https://shop.lab.example.com/lab/quote
Frontend service: shop-web
Frontend version: web-lab-a
Backend: https://api.lab.example.com/v1/quote
Backend service: quote-api
Backend version: api-lab-a
Environment: lab
Response bình thường:
{"quote":{"total":129000,"currency":"VND"}}
```

Các domain trên là placeholder. Chọn một môi trường mà browser người thực hành và location chạy Synthetic đều truy cập được. Nếu ứng dụng ở mạng riêng, dùng một cách chạy phù hợp với mạng đó; ghi rõ đường đi thực tế thay vì giả định mọi location công cộng đều đến được.

Backend cần có tracing cho endpoint HTTP đích. Frontend cần RUM đã khởi tạo trước thao tác được quan sát. Chuẩn bị quyền xem đúng RUM application, test results và APM service; đường liên kết có thể tồn tại nhưng người xem thiếu quyền mở phần đích.

Không dùng cùng một chuỗi version để che việc hai bên được phát hành độc lập. Trong báo cáo, ghi riêng `web-lab-a` và `api-lab-a`. Giữ tên `env` nhất quán và service có ý nghĩa ổn định.

Giữ thông tin sau cho từng lượt:

| Nhóm | Dữ liệu tối thiểu |
| --- | --- |
| Trình duyệt | Loại/version, viewport, trạng thái đăng nhập nếu có |
| Mạng | Location, proxy/VPN, đường truy cập API/CDN |
| Ứng dụng | Frontend/backend version, feature flag lab |
| Workload | Một lượt hành trình, số lần lặp đã chốt |
| Thời gian | Bắt đầu/kết thúc bằng UTC tuyệt đối |
| Thu thập | SDK, sampling, replay bật/tắt, cấu hình trace integration |

Tránh mở nhiều SDK RUM riêng biệt chỉ để có dữ liệu cho test. Chốt một cách cài đặt trên ứng dụng và một cấu hình Synthetic RUM rõ ràng; kiểm tra nguồn của từng session khi đọc kết quả.

## 4. Cấu hình RUM cho phiên lab có giới hạn

Khởi tạo Browser SDK sớm trong vòng đời ứng dụng. RUM application cung cấp `applicationId` và `clientToken`; cấu hình `site` phải khớp Datadog site đang sử dụng. [Datadog Browser Monitoring Client-Side Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

Ví dụ cho một lab ít phiên, có thời gian kết thúc xác định:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<RUM_APPLICATION_ID>',
  clientToken: '<RUM_CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'shop-web',
  env: 'lab',
  version: 'web-lab-a',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  trackResources: true,
  trackLongTasks: true,
  trackUserInteractions: true,
  defaultPrivacyLevel: 'mask',
  allowedTracingUrls: [{
    match: (url) => {
      try {
        return new URL(url, window.location.href).origin
          === 'https://api.lab.example.com';
      } catch {
        return false;
      }
    },
    propagatorTypes: ['tracecontext'],
  }],
  traceSampleRate: 100,
  traceContextInjection: 'sampled',
});
```

Đây là cấu hình minh họa, chưa bao gồm mọi nhu cầu của một ứng dụng production. Thay placeholder, kiểm tra phiên bản SDK đang cài và dùng API token của đúng loại. API key phục vụ thao tác quản trị/build phải được giữ ở phía công cụ hoặc CI phù hợp, không đưa vào bundle trình duyệt.

Trong ví dụ, Session Replay được tắt để bước đầu tập trung vào RUM events. Nếu cần replay trong một lượt lab khác, bật có chủ đích, dùng dữ liệu giả lập và kiểm tra nội dung được thu. `sessionReplaySampleRate` áp dụng trong các phiên đã được session sampling chọn; nó không thay thế `sessionSampleRate`. [Datadog Browser Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

`defaultPrivacyLevel: 'mask'` là cấu hình masking cho replay, không phải lời bảo đảm mọi URL hoặc custom context đều đã được làm sạch. Kiểm tra từng trường dữ liệu bạn gửi và tránh đưa token, thông tin thanh toán hay dữ liệu khách hàng vào URL/context. [Datadog Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/?platform=browser).

Với cấu hình lab lấy mẫu cao, giới hạn số phiên và thời gian thử. Sau buổi học, đưa sampling và lịch chạy về ngân sách được chọn cho môi trường.

## 5. Nối RUM resource với backend và kiểm tra CORS

`allowedTracingUrls` xác định những request phù hợp để Browser SDK thêm trace context. Backend phải đọc được propagator tương ứng; ví dụ trên chủ động dùng W3C Trace Context. Việc nối áp dụng cho request được SDK quan sát sau khi khởi tạo, không bao phủ mọi request tải HTML ban đầu. [Datadog Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum).

Hàm match trong ví dụ so sánh origin chính xác sau khi parse URL. Điều này giúp lab tránh ghép nhầm một host chỉ chứa chuỗi tên gần giống. Khi đổi domain/port, sửa cấu hình theo origin thực tế và kiểm tra lại request.

Với API khác origin, xác nhận browser được phép gửi các tracing headers thực sự đang dùng. Ví dụ response CORS cho lab dùng `traceparent`/`tracestate` có thể cần các thành phần sau:

```http
Access-Control-Allow-Origin: https://shop.lab.example.com
Access-Control-Allow-Methods: GET, OPTIONS
Access-Control-Allow-Headers: traceparent, tracestate
Vary: Origin
```

Đây là phần minh họa, không phải toàn bộ cấu hình server. Nếu request dùng thêm header, method hoặc credentials, phải xử lý tương ứng. Kiểm tra request OPTIONS, request thật và response cuối tại đúng lớp proxy/server chịu trách nhiệm CORS. Khi SDK sử dụng các header tracing bổ sung, allowlist phải khớp cấu hình đó. [Datadog Browser SDK Upgrade: APM Integration](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Trong browser developer tools của môi trường thực hành, kiểm tra:

1. Request đích có đúng URL và method không?
2. Có trace context trên request thực sự gửi đi không?
3. OPTIONS có thành công không, và request thật có được gửi tiếp không?
4. Proxy/gateway có giữ trace context đến service không?
5. APM có trace đúng request, thời gian và backend service không?
6. RUM resource có mở được trace tương ứng không?

Đừng tự gõ một trace ID vào custom context rồi coi như đã thiết lập distributed tracing. Trace context phải đi qua request và được backend instrumentation sử dụng.

RUM session sampling, quyết định lấy mẫu trace và khả năng truy vấn trace về sau là các lớp khác nhau. Có một RUM resource không bảo đảm trace của nó luôn được giữ để tìm lại. Ghi cấu hình lấy mẫu và cửa sổ điều tra khi gặp liên kết thiếu.

## 6. Chuẩn bị source maps để đọc lỗi frontend

Một stack minified thường chỉ chỉ về file bundle và cột rất khó giải thích. Chuẩn bị source maps cho đúng bản frontend giúp nối stack trở lại mã nguồn; nó không sửa lỗi và không thay thế bước tái hiện.

Datadog hỗ trợ ghép source map theo debug ID hoặc theo service/version. Trong phương án service/version của lab này, giá trị phải khớp event RUM và đường dẫn bundle phục vụ thực tế. [Datadog Upload JavaScript Source Maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

Ví dụ cú pháp cho một bước build/CI đã được nhóm thiết lập:

```text
datadog-ci sourcemaps upload ./dist
  --service=shop-web
  --release-version=web-lab-a
  --minified-path-prefix=https://shop.lab.example.com/assets
```

Các dòng trên mô tả tham số của cùng một lần gọi; khi dùng terminal, ghép dòng theo cú pháp shell tương ứng. Thư mục output và prefix phải phản ánh build của bạn. Không chạy upload bằng một bản source map của build khác dù tên service trùng nhau.

Có thể dùng Datadog build plugin để tích hợp upload vào build thay cho bước CLI riêng. Plugin không tự tạo source map nếu bundler chưa tạo nó; chọn một phương án ghép phù hợp thay vì trộn các tham số của hai cách ghép. [Datadog Source Maps Build Plugin](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/build_plugins/source_maps/).

Sau khi có event lỗi lab, xác nhận stack đã hiển thị đường mã mong đợi. Nếu vẫn minified, kiểm tra version trên event, URL bundle thực tế, source map của build và cấu hình ghép. Upload thành công không tự chứng minh event đang xem đã dùng đúng artifact.

Source map hỗ trợ đọc stack JavaScript. Nó không giải thích thay cho network waterfall, không làm xuất hiện request bị browser chặn và không tạo một backend trace còn thiếu.

## 7. Tạo Synthetic browser test kiểm tra kết quả người dùng

Đặt tên test cụ thể, chẳng hạn `lab-quote-displays-total`. Chọn một browser, một viewport và một location trước; mở rộng ma trận sau khi baseline đầu tiên đã ổn định. Ghi rõ test bắt đầu từ trạng thái mới hay có cookie/session sẵn.

Kịch bản đề xuất:

| Bước | Thao tác hoặc assertion | Vì sao cần |
| --- | --- | --- |
| 1 | Mở `/lab/quote` | Đến đúng trang và build |
| 2 | Xác nhận nút “Tải báo giá” hiện và có thể thao tác | Phân biệt trang chưa sẵn sàng |
| 3 | Click nút một lần | Tạo một hành động có kiểm soát |
| 4 | Chờ vùng trạng thái chuyển sang thành công | Không chỉ chờ click được ghi nhận |
| 5 | Xác nhận vùng tổng tiền có nội dung đúng dữ liệu lab | Kiểm tra kết quả nghiệp vụ |
| 6 | Xác nhận trạng thái loading đã kết thúc | Phát hiện giao diện bị kẹt |

Dùng locator ổn định, chẳng hạn thuộc tính test của ứng dụng, thay vì chọn phần tử chỉ bằng vị trí trên màn hình. Khi kiểm tra tiền tệ, chốt locale hoặc chuẩn hóa điều kiện assertion để không thất bại vì khác khoảng trắng/ký hiệu định dạng.

Browser test có thể chạy từ nhiều browser/location và được bổ sung assertion. Datadog khuyến nghị kết thúc hành trình bằng assertion xác nhận trạng thái mong đợi. Trong lab, giữ CORS và CSP hoạt động như browser thông thường; các tùy chọn vô hiệu hóa chúng có thể che đúng lỗi cần tái hiện. [Datadog Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

Không thay assertion cuối bằng một khoảng sleep cố định. Chờ điều kiện của phần tử/trạng thái với timeout được chọn cho hành trình. Ghi timeout đó để khi test thất bại, bạn biết đang vi phạm điều kiện nào.

Chọn số lượt thử, lịch chạy và retry có giới hạn. Giữ lại cả lần thất bại đầu và kết quả sau retry khi đọc báo cáo; một lần retry thành công không làm lần đầu chưa từng xảy ra.

Nếu bổ sung API test cho `/v1/quote`, coi nó là một lớp kiểm tra riêng. API trả đúng dữ liệu chưa chứng minh frontend đã parse và render đúng; browser test có assertion cuối mới kiểm tra phần đó.

## 8. Thiết lập hai đường nối của Synthetic

Có hai cấu hình cần phân biệt:

| Đường nối | Mục đích | Điều cần xác nhận |
| --- | --- | --- |
| Synthetic browser test → APM | Tìm trace của request do test tạo | Endpoint traced, URL được phép thêm integration headers |
| Synthetic browser test → RUM | Xem session, resource, lỗi và replay từ lượt test | Thu RUM cho test được bật và chọn đúng RUM application |

Với APM integration, cho phép đúng URL backend của lab trong Synthetic Integration Settings và kiểm tra endpoint đang được instrument. Đây là cấu hình của Synthetic, khác với `allowedTracingUrls` trong RUM SDK của ứng dụng. Sau một lượt test, mở trace liên kết từ kết quả request và đối chiếu service/thời gian. [Datadog Synthetic APM](https://docs.datadoghq.com/synthetics/platform/apm/).

Không giả định bảng CORS chỉ có W3C headers ở phần trước đủ cho mọi kiểu injection của Synthetic. Xem các headers thực tế của test và cấu hình propagator đang sử dụng; proxy/server phải xử lý đường truyền tương ứng.

Synthetic RUM cho phép bật thu RUM trong cấu hình tích hợp và chọn application khi ghi browser test. Từ chi tiết một test run, dùng RUM widget để mở session hoặc replay tương ứng. [Datadog Synthetic RUM](https://docs.datadoghq.com/synthetics/platform/rum/).

Ghi application nào nhận dữ liệu Synthetic và các service/version thực sự hiện trên session. Không mặc định chúng giống mọi giá trị trong snippet RUM của phiên người dùng. Dùng liên kết trực tiếp từ test run để tránh mở nhầm một session có thời gian gần giống.

Trong RUM, `session.type` phân biệt session người dùng và session Synthetic. Có thể bắt đầu phân tích người dùng bằng `@session.type:user`, hoặc xem dữ liệu Synthetic bằng `@session.type:synthetics`, đồng thời chọn đúng application. [Datadog RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

Không cộng session Synthetic vào mẫu số “người dùng bị ảnh hưởng”. Synthetic cho biết một điều kiện thử có thất bại; RUM người dùng cho biết tác động trên tập phiên được quan sát. Giữ hai nhóm cạnh nhau để so sánh.

Nếu chỉ bật đường test → APM, vẫn có thể điều tra từ test result và trace; ghi thiếu đường test → RUM. Nếu đã có Synthetic RUM nhưng chưa có trace, kiểm tra riêng APM integration. Một cấu hình không tự chứng minh cấu hình còn lại đã hoạt động.

## 9. Chạy baseline và lập sổ liên kết

Chạy một lượt thủ công qua browser lab rồi một lượt Synthetic với response bình thường. Giữ nguyên phiên bản frontend/backend và dữ liệu đầu vào.

Một baseline chỉ được coi là dùng được khi đã xác nhận:

- Giao diện hiển thị tổng tiền và kết thúc loading.
- RUM có view/action/resource tương ứng của phiên thủ công.
- Request API đi đến đúng backend và trả dữ liệu theo hợp đồng lab.
- Trace khả dụng cho request được chọn và khớp định danh liên kết.
- Synthetic đi qua assertion cuối; kết quả có đủ bước để mở lại.
- Nếu đã bật Synthetic RUM, session mở từ test run là đúng session của lượt đó.

Lập sổ liên kết với giá trị thật:

```text
Lượt: baseline-01
Khoảng UTC: <bat-dau> đến <ket-thuc>
Frontend / backend version: <web> / <api>
Browser / viewport / location: <gia-tri>
RUM application / session / view: <dinh-danh>
Action và resource mục tiêu: <lien-ket>
Synthetic test ID / run ID / bước cuối: <dinh-danh>
Trace ID / backend service: <dinh-danh>
Kết quả hiển thị: <gia-tri-da-xac-nhan>
Giới hạn quan sát: <neu-co>
```

So sánh bản chất từng thời lượng, không yêu cầu chúng bằng nhau. Thời gian một bước Synthetic bao gồm chờ và thao tác của test; resource timing thuộc một request; backend span đo một đoạn xử lý server. Chênh lệch giữa chúng là một câu hỏi điều tra, chưa phải lỗi đồng hồ.

Tạo một mốc “baseline đã đủ bằng chứng” trước khi bật lỗi. Nếu chuỗi liên kết chưa hoạt động ở trạng thái tốt, việc không tìm được trace trong trạng thái lỗi sẽ rất khó giải thích.

Giữ mỗi lượt chỉ có một tác nhân thay đổi chính. Dùng tên lượt trong sổ thực hành; tránh nhét một ID ngẫu nhiên mới vào metric tags để liên kết. Các định danh session/test run/trace có sẵn phù hợp cho việc mở sự kiện cụ thể.

## 10. Lượt A: API thành công nhưng frontend render lỗi

Mục tiêu của lượt A là kiểm tra assertion cuối có phát hiện một lỗi thuần frontend hay không. Backend tiếp tục trả:

```json
{"quote":{"total":129000,"currency":"VND"}}
```

Trong một bản frontend lab lỗi có kiểm soát, formatter đọc nhầm cấu trúc:

```javascript
function formatQuote(quote) {
  // Chỉ dùng trong bản lab lỗi: API không có quote.amount.
  return quote.amount.value.toLocaleString('vi-VN') + ' VND';
}
```

Request có thể hoàn tất HTTP 200 và trace backend không có lỗi, nhưng JavaScript thất bại khi đọc `amount.value`. Synthetic phải thất bại ở điều kiện hiển thị thành công; nếu nó vẫn PASS, kiểm tra assertion đang đo đúng kết quả hay chỉ đo sự tồn tại của trang.

Để minh họa xử lý lỗi có chủ đích, phần UI của lab có thể dùng các phần tử sau:

```html
<button id="load-quote" data-testid="load-quote">Tải báo giá</button>
<p id="quote-status" role="status">Chưa tải</p>
<output id="quote-total" data-testid="quote-total"></output>
```

Bộ điều khiển minh họa, đặt trong module sau khi SDK đã được khởi tạo và các phần tử đã có:

```javascript
import { datadogRum } from '@datadog/browser-rum';

const button = document.getElementById('load-quote');
const status = document.getElementById('quote-status');
const output = document.getElementById('quote-total');

button.addEventListener('click', async () => {
  let stage = 'request';
  button.disabled = true;
  status.textContent = 'Đang tải';
  output.textContent = '';

  try {
    const response = await fetch(
      'https://api.lab.example.com/v1/quote',
      { credentials: 'omit' },
    );

    stage = 'http';
    if (!response.ok) {
      throw new Error('QuoteHttpStatus_' + response.status);
    }

    stage = 'parse';
    const payload = await response.json();

    stage = 'render';
    output.textContent = formatQuote(payload.quote);
    status.textContent = 'Thành công';
  } catch (error) {
    datadogRum.addError(error, {
      feature: 'quote',
      stage,
    });
    status.textContent = 'Không tải được báo giá';
  } finally {
    button.disabled = false;
  }
});
```

`addError` cho phép gửi exception đã được ứng dụng xử lý vào RUM cùng context. Với lỗi không được xử lý, SDK có nguồn thu tự động tương ứng; tránh gửi lại cùng một lỗi qua nhiều đường rồi dùng số event như số người bị ảnh hưởng. [Datadog Collecting Browser Errors](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/collecting_browser_errors/).

Trong ví dụ, catch ghi lỗi một lần và không ném lại. `stage` thuộc một tập giá trị nhỏ giúp phân biệt request, HTTP, parse và render. Không đưa response body hay input khách hàng vào error context.

Thu bằng chứng: test run thất bại ở bước nào, resource HTTP 200, trace backend liên kết, error stack đã unminify và version frontend lỗi. Kết luận có thể là “frontend đọc sai hợp đồng dữ liệu trong bước render”, thay vì “backend bình thường nên không có sự cố”.

## 11. Lượt B: backend trả lỗi hoặc phản hồi chậm

Hoàn nguyên formatter về bản hoạt động trước lượt B. Chỉ thay đổi một nhánh backend lab, chẳng hạn trả HTTP 503 cho đúng endpoint giả lập trong một số lượt hữu hạn. Dừng nhánh thử sau số lần đã chốt và ghi version/feature flag của API.

`fetch()` không tự reject chỉ vì nhận HTTP 4xx/5xx. Ứng dụng cần kiểm tra `Response.ok` hoặc status; lỗi mạng có hành vi khác. [MDN: Window.fetch](https://developer.mozilla.org/en-US/docs/Web/API/Window/fetch).

Vì bộ điều khiển ở lượt A đã kiểm tra `response.ok`, HTTP 503 tạo lỗi có `stage: 'http'` và giao diện thông báo thất bại. Đồng thời resource của browser và trace backend cho biết request đã đến server.

Tập bằng chứng mong đợi:

| Nguồn | Điều cần tìm |
| --- | --- |
| Synthetic | Assertion thành công không đạt, bước và thời gian rõ |
| RUM | Resource API và custom error của cùng hành trình |
| APM | Server span tương ứng, status/error và đường gọi xuống dưới |
| Backend logs nếu có | Ngữ cảnh của đúng trace và nhánh thử |
| Cấu hình thử | Mốc bật/tắt, số lần thử, version API |

Resource lỗi và custom error có thể là hai quan sát của cùng một lần thất bại. Không cộng hai event thành “hai request lỗi”. Chọn đơn vị đo: request, action hay session, rồi giữ mẫu số nhất quán.

Một biến thể riêng là backend chậm: thêm độ trễ nhỏ, cố định trong endpoint lab, có giới hạn thời gian và concurrency. Không đổi đồng thời timeout của test. Nếu không thể dựng nhánh delay an toàn trong lab, dùng một lượt trace chậm đã có và đánh dấu đây là phân tích dữ liệu sẵn có.

Đọc critical path của trace. Phân biệt thời gian xử lý ứng dụng với thời gian gọi dependency, hàng chờ hoặc retry. Trace backend dài phù hợp với giả thuyết server góp phần làm hành trình chậm, nhưng vẫn cần đối chiếu request browser và assertion.

Nếu request hoàn tất trong thời gian cho phép nhưng formatter vẫn lỗi, lượt thử đang có nhiều tác nhân. Tách các lỗi ra thành lượt riêng để kết quả có thể giải thích.

## 12. Lượt C: browser chặn request và đường nối bị đứt

Lượt C kiểm tra một sai khác dễ bị che bởi test quá dễ dãi: request từ frontend khác origin bị chặn vì CORS. Chỉ thay đổi cấu hình của endpoint lab hoặc dùng một tình huống đã ghi nhận; ghi rõ điều kiện hoàn nguyên.

Giữ CORS/CSP của Synthetic hoạt động. So sánh request OPTIONS, request thật và console/network error. Những trường hợp cần phân biệt:

| Quan sát | Hướng suy luận |
| --- | --- |
| OPTIONS thất bại, GET không được gửi | Chưa có request nghiệp vụ để tạo server trace GET |
| GET đã đến backend nhưng response thiếu header CORS hợp lệ | Có thể có trace backend dù JavaScript không đọc được response |
| RUM không gửi được về intake | Đường thu telemetry lỗi, khác với API nghiệp vụ lỗi |
| Synthetic PASS khi tắt CORS, người dùng vẫn lỗi | Điều kiện test khác browser thực tế |
| Trace context không được truyền nhưng API vẫn hoạt động | Lỗi correlation; chưa chắc lỗi nghiệp vụ |

Khi browser không cho mã JavaScript đọc response, không mong `response.status` trong code ứng dụng luôn cung cấp nguyên nhân chi tiết. Dùng network/console và cấu hình server để phân biệt với DNS, TLS, CSP hay request bị extension chặn.

Bỏ cấu hình tracing URL khỏi allowlist là một thí nghiệm khác với làm hỏng CORS. Trường hợp đầu có thể mất liên kết mà request vẫn thành công; trường hợp sau có thể làm hành trình thất bại. Không gộp hai tình huống dưới cùng nhãn “không có trace”.

Nếu trace context xuất hiện ở browser nhưng không có ở server, kiểm tra các hop gateway/proxy và propagator của backend. Nếu server có trace nhưng RUM không mở được, kiểm tra scope, thời gian, sampling, dữ liệu còn được truy vấn và quyền truy cập.

Kết thúc lượt C bằng việc hoàn nguyên cấu hình lab rồi chạy lại baseline. Giữ cả kết quả lỗi và hồi phục để chứng minh thay đổi có tác động như giả thuyết.

## 13. Dùng bảng quyết định khi các nguồn dữ liệu không đồng ý

RUM và Synthetic có thể cho kết quả khác nhau vì chúng quan sát những tập điều kiện khác nhau. Bắt đầu bằng câu hỏi “hai bên có đang thực hiện cùng hành trình dưới cùng điều kiện không?” trước khi đánh giá nguồn nào sai.

| Tình huống | Kiểm tra đầu tiên | Giả thuyết cần giữ mở |
| --- | --- | --- |
| Synthetic FAIL, RUM người dùng ít lỗi | Location, tài khoản test, assertion, số phiên người dùng được quan sát | Lỗi cục bộ, test lỗi hoặc traffic người dùng chưa gặp điều kiện |
| Synthetic PASS, RUM người dùng nhiều lỗi | Browser/device, feature flag, input, cache, auth và assertion cuối | Test chưa bao phủ cohort hoặc hành trình bị lỗi |
| RUM có lỗi, trace backend thành công | Stack frontend, hợp đồng response, bước render | Lỗi frontend sau response thành công |
| Synthetic và RUM đều lỗi, trace cũng lỗi | Request liên kết, version API, critical path | Backend hoặc dependency ảnh hưởng hành trình |
| Có test result nhưng không có RUM session | Synthetic RUM bật chưa, application được chọn và quyền xem | Thiếu dữ liệu test → RUM |
| Có RUM resource nhưng không có trace khả dụng | Context, request có đến server, sampling/retention và quyền | Đường nối thiếu, dữ liệu thiếu hoặc không có request server |
| Không có cả RUM lẫn trace cho click | SDK, hành vi UI, network, điều kiện thu thập | Click chưa tạo request hoặc telemetry không được gửi |

Với RUM bị thiếu, ad blocker, cấu hình mạng, VPN hoặc lỗi tải/khởi tạo SDK có thể là nguyên nhân. Kiểm tra đường gửi telemetry riêng với request nghiệp vụ. [Datadog Troubleshooting Browser SDK Issues](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/troubleshooting/).

Một test chạy ở browser mới và cache sạch không mô phỏng đầy đủ tab cũ đang giữ bundle của phiên bản trước. Khi lỗi chỉ xảy ra sau deploy, ghi URL/hash bundle thực tế và version trên event; không dựa riêng vào version backend hiện tại.

Tương tự, Synthetic dùng tài khoản lab có thể không đi qua cùng nhánh tính năng với một nhóm người dùng. Đưa khác biệt vào bảng điều kiện, rồi thêm một test có chủ đích nếu hành trình đó quan trọng và có dữ liệu thử phù hợp.

Nếu chỉ một location thất bại, kiểm tra DNS, routing, CDN, chứng chỉ và khả năng truy cập từ location đó. Không suy rằng toàn bộ người dùng toàn cầu bị ảnh hưởng từ một lần thử duy nhất.

Mục tiêu của bảng quyết định là chọn phép kiểm tra tiếp theo. Nó không thay thế bằng chứng gắn với request, stack hoặc trạng thái cuối của hành trình.

## 14. So sánh latency mà không trộn các đồng hồ

Dựng timeline cho từng lượt. Ví dụ giả lập cho lỗi render:

| Thời điểm UTC | Sự kiện | Nguồn |
| --- | --- | --- |
| 10:00:00.000 | Click tải báo giá | Action/test step |
| 10:00:00.040 | Browser gửi request | Resource |
| 10:00:00.080 | Backend nhận request | Server span |
| 10:00:00.180 | Backend hoàn tất | Trace |
| 10:00:00.240 | Browser đọc response | Resource/code lab |
| 10:00:00.245 | Formatter ném exception | RUM error |
| 10:00:05.000 | Assertion thành công hết thời gian chờ | Synthetic |

Theo ví dụ, test thất bại sau khoảng năm giây không có nghĩa API mất năm giây. Phần lớn thời gian có thể là test chờ một trạng thái mà frontend không bao giờ đạt được.

Không lấy thời lượng resource trừ thời lượng trace rồi gọi toàn bộ phần dư là “network time”. Hai phép đo có thể khác phạm vi, cách đánh dấu đầu/cuối, sampling và thành phần xử lý. Dùng breakdown thực sự có sẵn hoặc ghi phần chênh lệch là chưa được giải thích.

Với một hành trình chậm, tách các đoạn:

1. Người dùng thao tác đến lúc ứng dụng phát request.
2. Request trong browser, gồm các thành phần timing được quan sát.
3. Backend critical path và dependency.
4. Browser tiếp nhận, parse và xử lý dữ liệu.
5. UI cập nhật đến điều kiện assertion thành công.

Một long task gần thời điểm lỗi là dấu hiệu cần xem, chưa chứng minh nó gây ra lỗi. Kiểm tra task có chặn đúng phần tương tác, có lặp lại theo cùng input và có biến mất sau thay đổi mục tiêu không.

Một trang có chỉ số tải ban đầu tốt vẫn có thể lỗi ở thao tác sau đó. Giữ mục tiêu “hành trình báo giá hoàn tất” bên cạnh các chỉ số page performance; mỗi chỉ số trả lời một phần trải nghiệm.

Với retry hoặc nhiều request song song, vẽ từng request quan trọng thay vì cộng mọi span. Hai request cùng chạy có thể chồng thời gian; tổng duration của chúng không phải duration người dùng chờ.

## 15. Sửa lỗi và chạy lại đúng điều kiện đã thất bại

Bản sửa cho formatter minh họa có thể kiểm tra hợp đồng dữ liệu trước khi định dạng:

```javascript
function formatQuote(quote) {
  if (
    !quote ||
    !Number.isFinite(quote.total) ||
    quote.currency !== 'VND'
  ) {
    throw new Error('QuoteSchemaMismatch');
  }

  return new Intl.NumberFormat('vi-VN', {
    style: 'currency',
    currency: 'VND',
    maximumFractionDigits: 0,
  }).format(quote.total);
}
```

Trong hợp đồng lab, `total` là số tiền theo đơn vị đồng và currency là VND. Nếu hệ thống thật dùng minor units hoặc nhiều currency, phải định nghĩa và xử lý theo hợp đồng thật; không áp dụng formatter này một cách máy móc.

Đặt một version frontend mới, upload source maps tương ứng theo phương án đã chọn và xác nhận browser thực sự tải build mới. Ví dụ quy ước cho hồ sơ:

| Vai trò | Frontend | Backend |
| --- | --- | --- |
| Baseline tốt | `web-lab-a` | `api-lab-a` |
| Lỗi render được kiểm soát | `web-lab-bug` | `api-lab-a` |
| Bản sửa render | `web-lab-fix` | `api-lab-a` |

Tên trên chỉ là quy ước minh họa; dùng giá trị triển khai thật. Với lượt backend lỗi, ghi phiên bản hoặc cờ lab của backend riêng.

Chạy lại input và điều kiện đã thất bại, rồi ghi:

- Browser test đạt assertion tổng tiền và kết thúc loading.
- Resource API vẫn có kết quả đúng; liên kết APM vẫn hoạt động khi dữ liệu khả dụng.
- Không còn exception mục tiêu trong chính lượt đã xử lý input cũ.
- Giao diện hiển thị thông báo phù hợp khi API trả lỗi, thay vì kẹt spinner.
- Một response sai schema được xử lý có kiểm soát; test không được hiểu thông báo lỗi là thành công.
- CORS/CSP hoạt động bình thường, không bị tắt để làm test PASS.

Sau đó mở rộng một chiều mỗi lần: browser, viewport, location hoặc dữ liệu. Không cần tạo mọi tổ hợp ngay từ đầu; chọn những cohort mà RUM cho thấy có tác động hoặc hành trình yêu cầu hỗ trợ.

Nếu thêm retry để giảm nhiễu test, vẫn xem lần thất bại đầu. Nếu nới timeout, giải thích thay đổi mục tiêu trải nghiệm; timeout dài hơn có thể làm assertion chờ lâu hơn nhưng chưa sửa một luồng UI sai.

Không thấy lỗi trong một khoảng không có traffic đại diện là bằng chứng yếu. Báo cáo nên nói rõ số lượt đã chạy, điều kiện được kiểm tra và phạm vi chưa bao phủ.

## 16. Tạo dashboard và cảnh báo theo đơn vị trải nghiệm

Dashboard lab nên đặt ba nhóm cạnh nhau:

| Nhóm | Câu hỏi | Phạm vi cần giữ |
| --- | --- | --- |
| Người dùng được RUM quan sát | Bao nhiêu session/action gặp lỗi hoặc không hoàn tất? | Application, user sessions, version, browser |
| Synthetic | Hành trình có đạt assertion, ở location/browser nào? | Test, run, step, retry |
| Backend | Endpoint có lỗi/chậm và ở đường gọi nào? | Service, resource, version, trace |

Trong RUM Explorer, chọn application, event type và khoảng thời gian trước khi lọc. Ví dụ bộ lọc cho phiên người dùng:

```text
env:lab service:shop-web @session.type:user
```

Để xem dữ liệu test, chọn application nhận Synthetic RUM và dùng loại session tương ứng. Cú pháp lọc session người dùng là một phần của hướng dẫn tìm RUM events. [Datadog Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

Khi dựng tỷ lệ lỗi, xác định tử số và mẫu số cùng đơn vị. “Session có ít nhất một lỗi render / session được quan sát trong cùng cohort” khác “số error event / số request”. Một session có nhiều error event không phải nhiều người dùng.

Không trộn Synthetic sessions vào tỷ lệ tác động của người dùng thật. Ngược lại, không dùng tỷ lệ RUM người dùng làm bằng chứng test đã phủ mọi luồng. Giữ nhóm nguồn và điều kiện rõ trong nhãn widget.

Chọn cảnh báo dựa trên hành động có thể thực hiện:

- Hành trình Synthetic không đạt assertion trong điều kiện đã chọn.
- Lỗi frontend mục tiêu tăng trong một version/cohort đủ mẫu.
- Backend lỗi/chậm ở endpoint liên quan, kèm liên kết để mở request.
- Đường telemetry quan trọng bị mất, cần phân biệt với hành trình không có traffic.

Ngưỡng, cửa sổ, số location và retry cần được chọn theo baseline và mức chấp nhận của hệ thống. Đây là các quyết định vận hành của lab, không có một bộ số mặc định phù hợp mọi ứng dụng.

Thông báo cần có tên hành trình, bước thất bại, môi trường, version nếu có, khoảng thời gian, test run hoặc query RUM và hướng mở trace. Tránh gửi chỉ một ảnh chụp mà thiếu định danh để điều tra tiếp.

Theo dõi chi phí khi tăng session sampling, trace sampling, replay hoặc số tổ hợp Synthetic. Số location × browser × lịch chạy × retry có thể làm số lần thực thi tăng nhanh. Chỉ tăng phạm vi khi nó giải quyết một khoảng trống quan sát đã xác định.

## 17. Viết báo cáo từ triệu chứng đến bằng chứng

Báo cáo cần giúp người khác lặp lại điều kiện và đánh giá kết luận. Mẫu ngắn:

```text
Triệu chứng:
Bấm tải báo giá nhưng tổng tiền không xuất hiện.

Phạm vi:
Environment; frontend/backend version; browser/viewport/location.
Khoảng thời gian UTC; RUM application; loại session.

Tái hiện:
Input lab; trạng thái cookie/auth; feature flag.
Tên Synthetic test; run ID; bước/assertion thất bại; retry.

Chuỗi bằng chứng:
RUM session/view/action/resource.
HTTP result và trace liên kết nếu request đến server.
Error stack/source map; trạng thái giao diện.
Khác biệt giữa phiên người dùng và điều kiện test.

Nguyên nhân hoặc giả thuyết:
Cơ chế phù hợp với bằng chứng.
Giả thuyết đã loại và điều chưa thể xác minh.

Thay đổi:
Mã/cấu hình mục tiêu; version sửa; thời điểm áp dụng.

Kiểm chứng:
Các lượt chạy lại; assertion cuối; input từng lỗi.
Cohort được kiểm tra và phạm vi chưa bao phủ.

Theo dõi:
Monitor/dashboard, người phụ trách và hành động tiếp theo.
```

Ví dụ kết luận cho lượt A:

> Request báo giá HTTP 200 có trace của quote-api, nhưng frontend bản lỗi đọc thuộc tính không có trong response. RUM error trỏ đến formatter và Synthetic không đạt assertion hiển thị tổng tiền. Bản sửa đã xử lý cùng input thành công trong các lượt lab đã ghi; chưa kiểm tra toàn bộ browser/location.

Ví dụ kết luận cho lượt C:

> Browser không gửi GET nghiệp vụ sau preflight thất bại. Không tìm trace GET là phù hợp với đường đi đã quan sát. Sau khi hoàn nguyên cấu hình CORS của endpoint lab, request và assertion thành công trở lại.

Nếu GET đã đến server nhưng response bị browser chặn đọc, phải viết kết luận khác. Hai trường hợp cùng có thể hiện “Failed to fetch” ở ứng dụng nhưng vị trí thất bại không giống nhau.

Phân biệt điều quan sát được với suy luận: “resource không có trace mở được” là quan sát; “backend không nhận request” cần bằng chứng mạng/server bổ sung. Giữ liên kết, scope và thời gian để người đọc kiểm tra bước suy luận đó.

## 18. Kết thúc lab và rà lại đường điều tra

Tắt các nhánh gây lỗi/delay, hoàn nguyên CORS/CSP thử nghiệm và xác nhận baseline hoạt động. Dừng lịch Synthetic lab hoặc đưa về lịch được chọn cho môi trường. Đưa sampling/replay về cấu hình cuối cùng có chủ đích.

Kiểm tra không còn nhánh UI chỉ dành cho lab bị lộ trong luồng sử dụng thông thường. Nếu có dữ liệu screenshot, HAR hoặc replay, giữ theo phạm vi truy cập và thời hạn của buổi thực hành; tránh dùng payload thật khi một response giả lập đủ chứng minh cơ chế.

Trước khi bàn giao, trả lời các câu hỏi sau:

1. Assertion cuối đang kiểm tra điều người dùng đạt được hay chỉ kiểm tra trang tải được?
2. Bạn đã phân biệt session người dùng với session Synthetic chưa?
3. Một click tạo bao nhiêu request; trace nào phục vụ kết quả đang lỗi?
4. Browser đã thực sự gửi request nghiệp vụ hay dừng ở preflight?
5. Trace context có đi qua gateway và được backend đọc không?
6. Stack frontend thuộc build nào, source map có khớp build đó không?
7. HTTP 200 có còn cho phép lỗi parse/render xảy ra ở frontend không?
8. Synthetic có tắt CORS/CSP hoặc dùng điều kiện khác người dùng không?
9. Không có trace là do không có request, mất context, lấy mẫu, lưu trữ hay quyền xem?
10. Bản sửa đã chạy lại input và cohort từng thất bại, với version được xác nhận chưa?

Một kết quả thực hành tốt không buộc mọi nguồn phải hiển thị cùng một lỗi. Nó giải thích được nguồn nào quan sát phần nào, các định danh nối nhau ra sao và chỗ nào vẫn thiếu bằng chứng.

Điều tra frontend hiệu quả bắt đầu từ kết quả người dùng cần đạt, rồi đi theo đúng request và phiên bản để kiểm chứng nguyên nhân.
