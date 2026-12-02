# Ảnh hưởng của sampling đến liên kết logs, RUM và traces

Trong chương **Sampling và retention** của module Datadog, bài này xem xét một hệ quả dễ bị bỏ sót khi giảm lượng dữ liệu thu thập: mỗi tín hiệu vẫn có thể hoạt động riêng, nhưng đường điều tra xuyên từ trải nghiệm người dùng tới backend và logs trở nên ít đầy đủ hơn.

Ví dụ, một người dùng gặp lỗi khi thanh toán. RUM cho biết thao tác nào thất bại; trace cho biết service nào chậm hoặc lỗi; logs cung cấp thông điệp nghiệp vụ và chi tiết xử lý. Để đi xuyên ba tín hiệu, dữ liệu cần được tạo, truyền đúng ngữ cảnh, thu thập và còn sẵn để tìm kiếm tại thời điểm điều tra.

Bài học tập trung vào **Browser RUM, backend APM và logs**. Các tham số cụ thể của mobile SDK có thể khác. Sau bài học, bạn có thể giải thích một liên kết bị thiếu, chọn phép kiểm chứng phù hợp và điều chỉnh sampling với mục tiêu điều tra rõ ràng.

## 1. Liên kết là phép nối dữ liệu có điều kiện

Hãy hình dung một giao dịch checkout:

```text
RUM session
  |
  +--> View: Checkout
        |
        +--> Resource: POST /checkout
                      |
                 HTTP trace context
                      |
                      v
                 checkout-api span
                      |
                      +--> payment span
                      |
                      +--> backend log mang trace context
```

Có ít nhất ba cạnh cần đánh giá riêng:

| Cạnh liên kết | Ngữ cảnh giúp nối | Câu hỏi điều tra |
| --- | --- | --- |
| RUM resource → backend trace | Distributed tracing context | Request trên trình duyệt đã chạy qua đâu? |
| Backend trace → server logs | Trace ID, có thể kèm Span ID | Service đã ghi gì trong lúc xử lý? |
| RUM view/session → browser logs | Ngữ cảnh phiên và view | Trình duyệt đã ghi nhận điều gì? |

Datadog dùng trace ID, span ID cùng các trường `env`, `service`, `version` trong logs để hỗ trợ tương quan với APM. Các trường service và environment giúp khoanh phạm vi; định danh trace mới giúp nối vào một lần thực thi cụ thể. [Nguồn: Connect Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Một trace ID trong log là bằng chứng về ngữ cảnh tại lúc ghi log. Nó chưa chứng minh rằng trace tương ứng đã được ingest, được giữ lại, hoặc vẫn còn tìm được nhiều ngày sau.

Tương tự, một trang RUM có lỗi không bảo đảm request backend của trang đó có trace khả dụng. Liên kết chỉ sử dụng dữ liệu thực sự tồn tại ở cả hai đầu và được nhận diện đúng.

## 2. Những lớp sampling tác động khác nhau

Trước khi đọc tỷ lệ, hãy xác định **đơn vị được lấy mẫu** và **vị trí quyết định**:

| Lớp | Đơn vị cần kiểm tra | Ảnh hưởng quan sát được |
| --- | --- | --- |
| RUM session sampling | Phiên người dùng | Có hay thiếu bối cảnh frontend của phiên |
| Browser trace sampling | Request/nhóm request theo cơ chế SDK | Có khả năng nối resource tới backend trace hay không |
| Backend ingestion sampling | Trace hoặc spans theo cơ chế thu thập | Dữ liệu APM nào tới Datadog |
| APM retention/indexing | Dữ liệu APM đã ingest | Có thể tìm lại dữ liệu nào sau đó |
| Browser Logs sampling | Phiên/logs theo cấu hình SDK | Có hay thiếu logs phía trình duyệt |
| Backend log filtering/indexing | Log hoặc nhóm log | Có thể tìm lại chi tiết xử lý nào |

Các lớp này không phải một nút sampling chung. Giảm log index không đồng nghĩa giảm lượng trace ingest; tăng tỷ lệ RUM không tự bảo đảm backend lưu thêm traces.

Để nói chính xác về một thay đổi, hãy viết thành câu cụ thể: “Giảm tỷ lệ phiên được Browser RUM thu thập từ X xuống Y” hoặc “Giảm tỷ lệ index logs thành công trong index lab”. Câu “giảm sampling xuống 10%” chưa đủ để người trực biết điều gì sẽ thiếu khi điều tra.

Với mỗi lớp, cần ghi cả cấu hình, phiên bản SDK, thời điểm áp dụng, phạm vi service và trạng thái lưu/index. Các yếu tố đó giúp phân biệt hành vi dự kiến với lỗi cấu hình.

## 3. Session sampling của RUM làm mất phần nào của bức tranh?

Trong Browser RUM, `sessionSampleRate` điều khiển tỷ lệ phiên được thu thập. Khi một phiên bị loại ở bước này, pageviews và telemetry gắn với phiên không được thu thập. [Nguồn: Browser RUM Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#sampling).

Giả sử trong một bài tập có 1.000 phiên, mỗi phiên thực hiện đúng một lần checkout. Nếu 300 phiên được thu thập, những câu hỏi như “người dùng đã đi qua trang nào trước lỗi?” chỉ có thể được trả lời từ phần dữ liệu RUM còn lại, trừ khi có nguồn bằng chứng khác.

Điều đó không có nghĩa backend ngừng xử lý 700 request còn lại. Backend có thể tiếp tục tạo logs và traces theo cấu hình riêng. Người trực có thể tìm thấy trace nhưng không có chuỗi hành động RUM để giải thích trải nghiệm trước request đó.

Cũng cần phân biệt RUM và Session Replay. `sessionReplaySampleRate` điều khiển tỷ lệ ghi replay trong các phiên RUM được chọn; thiếu bản replay không tự chứng minh thiếu phiên RUM hoặc thiếu backend trace. [Nguồn: Browser RUM and Session Replay Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Vì thế, khi nhận thông báo “không có session”, hãy làm rõ đang nói đến session event, các view/resource của phiên, hay bản replay. Ba cách diễn đạt đó dẫn đến những phép kiểm tra khác nhau.

## 4. Browser trace sampling khác với RUM session sampling

Browser SDK có `traceSampleRate` cho tracing; tham số này không thay thế `sessionSampleRate`. Việc kết nối RUM với APM còn cần URL được phép tracing, backend có instrumentation và khả năng tiếp nhận distributed context. [Nguồn: Connect RUM and Traces](https://docs.datadoghq.com/tracing/other_telemetry/rum/).

Có hai câu hỏi độc lập về ý nghĩa:

- Có thu thập phiên người dùng để quan sát frontend không?
- Có chọn request đó để nối với backend tracing không?

“Độc lập về ý nghĩa” không có nghĩa thuật toán sampling của SDK luôn là những phép tung đồng xu độc lập. Chẳng hạn, hướng dẫn nâng cấp Browser SDK v7 mô tả quyết định tracing xác định dựa trên RUM session ID, nhằm tăng tính nhất quán của dữ liệu tương quan. [Nguồn: Upgrade the RUM Browser SDK](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Do đó, 100 request trong cùng một phiên không nên được coi là 100 lần thử độc lập để suy ra chắc chắn sẽ có 20 trace khi rate là 20%. Hãy kiểm tra nhiều phiên và cơ chế của phiên bản SDK đang chạy.

Khi thay đổi SDK, cần ghi lại phiên bản cùng cấu hình sampling. Một thay đổi về độ phủ liên kết hoặc lượng index có thể đến từ thuật toán mới, ngay cả khi con số cấu hình vẫn giữ nguyên.

## 5. Hiểu đúng traceContextInjection

Tài liệu Browser SDK hiện tại có `traceContextInjection` với giá trị mặc định `sampled`. Khi muốn backend tiếp tục quyết định sampling cho phần request không được browser chọn, dùng chế độ này. `traceSampleRate` được biểu diễn theo phần trăm từ 0 đến 100. [Nguồn: RumInitConfiguration](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.RumInitConfiguration.html).

Ví dụ tài liệu của Datadog phân biệt:

- `all`: browser truyền quyết định sampling cho cả phần được chọn và phần không được chọn.
- `sampled`: browser truyền quyết định cho phần được chọn; phần còn lại được quyết định ở server theo cấu hình backend. [Nguồn: Browser sampling và context injection](https://docs.datadoghq.com/tracing/other_telemetry/rum/#setup-rum).

Xét mô hình minh họa do bài học đặt ra:

```text
100 request đủ điều kiện, mỗi request thuộc một phiên khác nhau
Browser chọn 20 request để giữ
Trong 80 request còn lại, backend chọn 25% theo cấu hình của nó

Với cơ chế sampled và các giả định trên:
20 + 80 × 25% = 40 request có quyết định giữ

Phép tính 100 × 20% × 25% = 5
không mô tả đúng chuỗi quyết định này
```

Đây là mô hình giải thích quyết định, không phải cam kết rằng hệ thống thật luôn ingest đủ 40 trace hoàn chỉnh. Truyền context, instrumentation, cơ chế thu thập bổ sung và khả năng vận chuyển dữ liệu vẫn phải được xác nhận.

Đặc biệt, đừng kết luận rằng `traceSampleRate: 0` cùng chế độ `sampled` là cách tắt mọi backend tracing. Phần request không được browser chọn còn phụ thuộc backend. Nếu mục tiêu là giới hạn lượng APM, hãy theo dõi kết quả ingest thực tế và cấu hình ở đúng tầng.

## 6. Context propagation là điều kiện nối, sampling là điều kiện có dữ liệu

Một request có thể chạy thành công nhưng mất liên kết vì header tracing không tới backend. Những nguyên nhân cần kiểm tra gồm URL không khớp allowlist, CORS không chấp nhận header, proxy loại header hoặc tracer backend không tiếp nhận định dạng tương ứng.

Với cấu hình sử dụng Datadog và W3C propagators, có thể gặp các nhóm header `x-datadog-*`, `traceparent` và `tracestate`. Header cụ thể phụ thuộc propagator đang bật. Kiểm tra request thật trong Network panel và đối chiếu cấu hình backend; đừng tự thêm một trace ID ngẫu nhiên để chữa liên kết. [Nguồn: cách RUM resources được nối với traces](https://docs.datadoghq.com/tracing/other_telemetry/rum/#how-rum-resources-are-linked-to-traces).

Hai trường hợp sau cần cách xử lý khác nhau:

| Trường hợp | Điều đã xảy ra | Hướng điều tra |
| --- | --- | --- |
| Mất propagation | Hai phía không chia sẻ đúng ngữ cảnh | Header, proxy, CORS, propagator, extraction |
| Dữ liệu bị sampling | Có thể đã có context nhưng một đầu không được giữ/thu thập | Sampling decision, ingestion, retention, thời gian |

Một bài kiểm tra tốt dùng một request đã biết: ghi mốc thời gian, nhận diện request trên browser, mở span backend và so sánh bằng cơ chế correlation được SDK hỗ trợ. Các biểu diễn trace ID ở những định dạng khác nhau có thể không giống nhau về chuỗi ký tự; không ép chúng sang số JavaScript để so sánh.

Đừng tăng mọi tỷ lệ lên 100% rồi coi kết quả thành công là bằng chứng duy nhất. Bước đó có thể hữu ích trong lab, nhưng vẫn cần xác nhận đường truyền context trước khi đánh giá sampling.

## 7. Logs có trace ID nhưng trace không tìm thấy

Một log backend minh họa có thể mang cấu trúc sau:

```json
{
  "level": "error",
  "message": "Payment provider timed out",
  "dd": {
    "trace_id": "<TRACE_ID_DO_SDK_TAO>",
    "span_id": "<SPAN_ID_DO_SDK_TAO>",
    "service": "checkout-api",
    "env": "lab",
    "version": "retention-009"
  },
  "lab_case": "sampling-correlation-009",
  "lab_run_id": "run-a"
}
```

Các định danh là placeholder để giải thích cấu trúc, không phải dữ liệu có thể dùng để mở trace. Khi triển khai, ưu tiên chức năng injection của tracer và logger được hỗ trợ.

Ví dụ với Node.js, Datadog hỗ trợ automatic injection cho các structured logger như Winston, Pino và Bunyan; logs phải ở dạng JSON. Tracer cần được khởi tạo đúng thời điểm so với logger. [Nguồn: Correlating Node.js Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/nodejs/).

Nếu log có ID nhưng trace không tìm thấy, có thể kiểm tra lần lượt:

1. ID đã được parse thành trường correlation mà Datadog nhận diện chưa?
2. Log được ghi trong đúng active context hay đã ra ngoài request context?
3. Trace có tới Datadog và có trong nguồn tìm kiếm đang chọn không?
4. Trace có được giữ để tìm lại tại thời điểm điều tra không?
5. Organization, environment, khoảng thời gian và quyền xem có đúng không?

Tăng APM retention không sửa được log đã mất ID khi parse. Ngược lại, sửa pipeline logs không khôi phục được trace chưa từng ingest. Cần xác định đầu dữ liệu bị thiếu trước khi chọn thay đổi.

## 8. Trace còn, logs thiếu: đánh giá chính sách logs riêng

Log indexing có bộ lọc, sampling và thời hạn lưu riêng. Log bị exclusion khỏi index vẫn có thể đi qua Live Tail, và có thể được archive nếu đã cấu hình; điều đó không có nghĩa log sẽ hiện trong truy vấn index thông thường. [Nguồn: Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Giả sử một request tạo năm log:

```text
request received
inventory reserved
payment attempted
payment timed out
response returned
```

Nếu phần lớn log thành công bị lọc nhưng log lỗi được giữ, người trực có thể thấy lỗi cuối cùng và thiếu các bước dẫn tới nó. Đây có thể là hành vi đúng chính sách, dù trace vẫn hiển thị đầy đủ các spans đã thu thập.

Datadog hỗ trợ sampling logs theo một thuộc tính đại diện cho thực thể, chẳng hạn Trace ID, và hướng dẫn phối hợp cùng thuộc tính, tỷ lệ, thứ tự giữa các index để duy trì tính nhất quán. Việc nhận diện Trace ID trong pipeline phải đúng. [Nguồn: sampling logs theo thực thể](https://docs.datadoghq.com/logs/log_configuration/indexes/#sampling-consistently-with-higher-level-entities).

Chọn theo nhóm giúp giữ một phần chuỗi log có ý nghĩa hơn cho một số lần thực thi. Tuy nhiên, dùng chung tên khóa hoặc cùng tỷ lệ ở nhiều sản phẩm không tự bảo đảm tất cả sản phẩm chọn cùng một tập dữ liệu.

Hãy đo trực tiếp: trong những trace điều tra được, bao nhiêu trace có log lỗi cần thiết và bao nhiêu trace có đủ các bước quan trọng? Một tổng số log lớn không trả lời được hai câu hỏi này.

## 9. Browser logs và server logs có những đường nối khác nhau

Browser logs có thể tương quan với RUM session và view. Datadog yêu cầu các cấu hình liên quan giữa Browser RUM SDK và Browser Logs SDK được khớp nhau để correlation hoạt động đúng. [Nguồn: Connect RUM and Logs](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/logs/).

Browser Logs SDK cũng có thể hoạt động mà không có RUM SDK; vì vậy, nhìn thấy một browser log chưa chứng minh phiên RUM tương ứng được thu thập. [Nguồn: Browser Log Collection](https://docs.datadoghq.com/logs/log_collection/javascript/).

Trong bài kiểm tra, hãy tách:

| Dữ liệu đang thiếu | Đường nối cần kiểm tra |
| --- | --- |
| Browser log không xuất hiện trong view | RUM/Logs SDK, session và view context, cấu hình phiên |
| Server log không xuất hiện từ trace | Injection, parse/remap ID, log index và retention |
| RUM resource không mở được trace | Tracing URL, propagation, backend sampling và APM retention |

Tài liệu cross-product correlation cũng phân biệt việc nối browser logs với RUM và việc dùng APM để đi từ frontend tới server logs; không có liên kết trực tiếp mặc định giữa RUM views và server logs. [Nguồn: Ease Troubleshooting with Cross-Product Correlation](https://docs.datadoghq.com/logs/guide/ease-troubleshooting-with-cross-product-correlation/).

Nếu ứng dụng cần dùng một mã lần thử nghiệm để khoanh dữ liệu ở nhiều phía, có thể thêm mã đó theo cơ chế của ứng dụng. Mã nghiệp vụ hoặc request ID chỉ hỗ trợ tìm kiếm; nó không thay thế distributed trace context và không tái tạo một trace đã thiếu spans.

## 10. Retention làm thay đổi liên kết theo thời gian

Một đường nối có thể hoạt động lúc sự cố vừa xảy ra nhưng không hoạt động trong cuộc điều tra vài ngày sau. Vì vậy, cần ghi **thời điểm kiểm tra** bên cạnh kết quả correlation.

Với APM, Live Search cho dữ liệu ingest trong cửa sổ cuộn 15 phút. Tài liệu hiện tại mô tả custom retention giữ 15 ngày và intelligent retention giữ 30 ngày. [Nguồn: Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/).

Intelligent retention có nhánh giữ traces tương quan với 1% phiên RUM đã ingest và có traces ingest, theo quyết định nhất quán dựa trên session ID. Đây là một tập mẫu hỗ trợ điều tra; nó không bảo đảm mọi phiên RUM đều có trace lịch sử. [Nguồn: APM one percent flat sampling](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#one-percent-flat-sampling).

Xét một tình huống giả định:

- Log lỗi được giữ 30 ngày trong index của đội.
- Trace của request chỉ sẵn trong tập dữ liệu ngắn hơn.
- Khi điều tra muộn, log vẫn mang trace ID nhưng đích trace không còn khả dụng.

Đây là chênh lệch thời hạn dữ liệu, không nhất thiết là lỗi injection.

Ngoài thời hạn, còn có khác biệt giữa span được lập chỉ mục để tìm kiếm và span chỉ thấy khi mở ngữ cảnh trace. Nếu bài toán cần tìm quan hệ nhiều spans, phải kiểm tra loại index và tập dữ liệu tương ứng, thay vì chỉ kiểm tra rằng flame graph mở được.

## 11. RUM without Limits và cross-product retention

Nếu tổ chức dùng RUM without Limits, cần kiểm tra thêm RUM retention sau ingestion. Một phiên đã được SDK gửi đi còn phụ thuộc chính sách giữ dữ liệu phía dịch vụ.

Cross-product retention filter có thể index APM traces cho một tỷ lệ phiên được parent RUM filter giữ và **có traces khả dụng**. Tính năng yêu cầu phiên bản SDK phù hợp; tài liệu hiện tại có điều kiện Browser SDK từ 6.5.0. Việc bật nó có thể tăng lượng APM indexed spans. [Nguồn: RUM cross-product retention filters](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/#cross-product-retention-filters).

Điều kiện “có traces khả dụng” rất quan trọng. Chính sách giữ đồng bộ không thể lấy lại một trace chưa tới APM do thiếu instrumentation, hỏng vận chuyển hoặc đã bị loại trước ingestion.

Ví dụ đội checkout muốn giữ các phiên có lỗi thanh toán và trace liên quan. Đặc tả cần nêu:

- Phiên nào được RUM thu thập và giữ?
- Request nào đủ điều kiện nối trace?
- Traces liên quan đã tới Datadog chưa?
- Tỷ lệ cross-product retention áp dụng trên nhóm nào?
- Logs cần cho điều tra còn sẵn trong bao lâu?

Tăng một tỷ lệ ở cuối đường đi chỉ giúp phần dữ liệu đã vượt qua các điều kiện trước đó. Cách đánh giá phù hợp là kiểm tra cả chuỗi bằng những trường hợp đã biết.

## 12. Đo độ phủ liên kết bằng mẫu số rõ ràng

Một chỉ số chung như “70% correlation” rất khó sử dụng nếu thiếu định nghĩa. Hãy viết chỉ số theo câu hỏi vận hành:

| Chỉ số đề xuất | Tử số | Mẫu số |
| --- | --- | --- |
| Resource mở được trace | Resource mục tiêu mở được trace hiện còn khả dụng | RUM resource mục tiêu đã quan sát |
| Trace có log lỗi | Trace lỗi mục tiêu tìm được log lỗi tương ứng | Trace lỗi mục tiêu đã quan sát |
| Chuỗi điều tra đầy đủ | Lần thử có RUM, trace và log cần thiết nối đúng | Các lần thử đủ điều kiện của bài lab |

Đây là định nghĩa do bài học đề xuất; không phải tên metric mặc định của Datadog.

Mô hình xác suất tổng quát có thể viết:

```text
R: dữ liệu RUM mục tiêu sẵn để điều tra
T: trace cần thiết sẵn để điều tra
L: log cần thiết sẵn để điều tra
C: các ID/context được nhận diện và nối đúng

P(chuỗi đầy đủ)
= P(R) × P(T | R) × P(L | R, T) × P(C | R, T, L)
```

Công thức dùng các xác suất có điều kiện, nên không giả định sampling giữa sản phẩm độc lập. Muốn thay các số cấu hình vào đó, bạn phải chứng minh chúng đại diện cho đúng các xác suất tương ứng.

Ví dụ một tập kiểm chứng giả định gồm 1.000 lần checkout, mỗi lần thuộc một phiên riêng:

```text
400 lần có RUM mục tiêu sẵn
Trong 400 lần đó, 150 lần có trace sẵn
Trong 150 lần đó, 100 lần có log cần thiết và nối đúng

Độ phủ chuỗi theo tập kiểm chứng:
100 / 1.000 = 10%

Độ phủ trace trong tập RUM đã có:
150 / 400 = 37,5%
```

Hai tỷ lệ đều đúng nhưng trả lời hai câu hỏi khác nhau. Không gọi 37,5% là tỷ lệ toàn bộ request ứng dụng có trace.

Nếu chưa biết số request thực tế, dùng một nguồn đếm phù hợp hoặc tập lab đã kiểm soát. Không lấy số dòng log làm số request khi một request ghi nhiều log.

## 13. Cấu hình Browser RUM cho một phép thử có giới hạn

Đoạn dưới là mẫu cấu hình dự kiến cho lab đã cài Browser RUM SDK. Thay placeholder và origin bằng giá trị của môi trường thực hành:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'checkout-web',
  env: 'lab',
  version: 'sampling-correlation-009',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  trackResources: true,
  traceSampleRate: 100,
  traceContextInjection: 'all',
  allowedTracingUrls: [
    {
      match: (url) =>
        new URL(url).origin === 'https://api.lab.example',
      propagatorTypes: ['datadog', 'tracecontext']
    }
  ]
});
```

Mẫu này giới hạn origin chính xác để người học xác định request nào nằm trong phép thử. Nó không thay cấu hình CORS, instrumentation backend, log collection hoặc retention.

Các trường tracing được mô tả trong API Browser SDK; hãy đối chiếu với phiên bản package thực tế của dự án trước khi dùng. [Nguồn: Browser RUM configuration API](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.RumInitConfiguration.html).

Nếu dùng Browser Logs SDK, chọn cấu hình session tương thích với RUM trong baseline lab và kiểm tra session/view context thực tế. Không dùng việc đặt cả hai `sessionSampleRate` bằng 100 làm bằng chứng duy nhất rằng browser logs đã được nối.

Các giá trị 100% ở đây phục vụ một lượng dữ liệu lab nhỏ để kiểm tra nền tảng liên kết. Khi chuyển sang chính sách vận hành, chọn lại tỷ lệ dựa trên độ phủ điều tra cần đạt và lượng dữ liệu quan sát được.

## 14. Bài thực hành: thay một quyết định, theo dõi cả chuỗi

Chuẩn bị một môi trường lab được phép thay đổi, có trang web gọi một API đã instrument và có log JSON trong request context. Dùng một endpoint checkout thử nghiệm, kết quả thành công hoặc lỗi có thể chủ động tái hiện.

### Bước 1 — Gắn nhãn cho tập kiểm chứng

Chọn `lab_case=sampling-correlation-009` và `lab_run_id` cho mỗi đợt. Đưa nhãn vào RUM context, span và log bằng cơ chế của ứng dụng, rồi kiểm tra thuộc tính thực tế ở từng phía.

Không giả định một nhãn tự động đi từ RUM sang mọi backend span. Nếu ứng dụng truyền mã lần chạy qua request thử nghiệm, backend cần tiếp nhận và gắn nó theo cách đã thiết kế.

### Bước 2 — Xác nhận baseline

Trong một đợt nhỏ:

1. Mở trang sau khi SDK đã khởi tạo.
2. Gửi request mục tiêu và ghi thời gian.
3. Kiểm tra request có context tracing trong Network panel.
4. Tìm RUM resource tương ứng.
5. Mở trace và xác nhận service, resource, ID.
6. Từ trace, tìm log backend của chính request đó.

Lưu một ví dụ đầy đủ với session/view, trace ID và log. Nếu bước này chưa thành công, xử lý propagation hoặc collection trước khi thử tỷ lệ.

### Bước 3 — Thử thay Browser trace sampling

Tạo run-b, giữ nguyên các yếu tố khác và giảm `traceSampleRate` trong lab. Ghi rõ chế độ `traceContextInjection`, phiên bản SDK, số phiên và request thực tế.

Nếu dùng `sampled`, ghi nhận cả cấu hình backend cho phần request còn lại. Đừng coi mọi trace tìm được là do browser chọn; dùng bằng chứng sampling/ingestion phù hợp để giải thích.

Nếu dùng `all`, kiểm tra quyết định truyền đi trên request và đối chiếu dữ liệu nhận được. Một trace hoặc span vẫn xuất hiện có thể cần xem thêm các cơ chế thu thập đang bật.

### Bước 4 — Thử thay log indexing

Trong một run riêng, áp dụng quy tắc sampling/exclusion chỉ cho dữ liệu lab thuộc quyền của bạn. Xác định quy tắc chọn từng log hay nhóm theo định danh.

So sánh những trace có log cần thiết trước và sau thay đổi. Ghi rõ log vắng trong nguồn index nào; nếu dùng Live Tail hoặc archive làm bằng chứng bổ sung, ghi riêng nguồn đó.

### Bước 5 — Kiểm tra sau cửa sổ Live

Tìm lại cùng một tập ở thời điểm dữ liệu APM đã ra ngoài cửa sổ Live. Giữ nguyên mốc thời gian của request, rồi xác nhận dữ liệu nào còn trong nguồn index tương ứng.

Nếu đường nối chỉ hoạt động ngay sau request, kiểm tra retention APM, RUM và logs. Không quy ngay cho sampling ở SDK khi chưa xác định dữ liệu mất ở giai đoạn nào.

### Bước 6 — Ghi bảng kết quả và kết thúc

| Run | RUM có | Trace có | Log cần thiết có | Nối đúng | Giải thích bằng chứng |
| --- | --- | --- | --- | --- | --- |
| run-a | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Baseline |
| run-b | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Thay Browser trace sampling |
| run-c | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Thay log indexing |
| Kiểm tra muộn | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Xác nhận retention |

Khôi phục cấu hình lab sau thử nghiệm và ghi trạng thái cuối. Các tỷ lệ quan sát từ ít phiên không phải dự báo chắc chắn cho production.

## 15. Phân loại những liên kết bị thiếu

| Triệu chứng | Bằng chứng cần lấy trước | Nhóm nguyên nhân ưu tiên |
| --- | --- | --- |
| RUM có resource, không có trace | Header request, URL allowlist, backend instrumentation | Propagation hoặc sampling/ingestion APM |
| Trace có, không có RUM session | RUM session context và quyết định thu thập | RUM sampling/collection/retention |
| Log có trace ID, mở trace không được | ID đã parse, APM Live/index, thời điểm | Nhận diện ID hoặc dữ liệu đích không còn sẵn |
| Trace có, không thấy log | Log gốc, pipeline, index, exclusion và thời gian | Log collection/indexing |
| Browser log không gắn view | Cấu hình RUM/Logs, session/view context | Liên kết phía browser |
| Chỉ một service rời khỏi trace | Header qua hop đó và active context | Propagation/instrumentation giữa services |
| Hôm nay nối được, tuần sau không | Thời hạn dữ liệu ở từng sản phẩm | Retention không đồng nhất |
| Tỷ lệ thay đổi sau nâng SDK | Phiên bản, thuật toán sampling và volume trước/sau | Thay đổi hành vi SDK |

Không có một phép chữa chung cho mọi hàng. Chẳng hạn, tăng `sessionSampleRate` không sửa được header bị proxy loại; bật injection không sửa được log exclusion; tăng retention không tạo spans cho bước chưa instrument.

Một báo cáo điều tra hữu ích nên ghi rõ điều đã xác nhận và điều còn chưa biết. Câu “log có ID hợp lệ nhưng chưa xác nhận trace từng ingest” giúp người tiếp theo chọn bước kiểm tra hơn câu “correlation bị lỗi”.

## 16. Chọn chính sách theo khả năng điều tra cần giữ

Đội checkout có thể đặt mục tiêu: “Với các ca lỗi thuộc đợt phát hành mới, người trực cần nối được RUM resource, trace backend và log lỗi trong thời gian hỗ trợ đã quy định”.

Từ mục tiêu đó, đánh giá các lựa chọn:

| Nhu cầu | Cách thiết kế cần cân nhắc |
| --- | --- |
| Hiểu trải nghiệm trước lỗi | Giữ đủ phiên/view/resource RUM của nhóm mục tiêu |
| Điều tra đường xử lý backend | Bảo đảm tracing và ingestion của request mục tiêu |
| Tìm lại sau nhiều ngày | Phối hợp retention ở từng sản phẩm |
| Đọc chuỗi sự kiện xử lý | Giữ logs quan trọng với context hợp lệ |
| Giảm dữ liệu ít giá trị | Thu hẹp theo nhóm và đo độ phủ liên kết sau thay đổi |

Cần theo dõi đồng thời lượng dữ liệu và khả năng tìm lại các ca điều tra đã biết. Chính sách tốt phải giải thích được dữ liệu nào được ưu tiên, dữ liệu nào có thể thiếu, người trực còn trả lời được câu hỏi gì và trong khoảng thời gian nào.

Để tự đánh giá, hãy giải thích ba trường hợp bằng bằng chứng cụ thể: log còn nhưng trace mất; trace còn nhưng phiên RUM không có; mọi dữ liệu đều có nhưng không nối được. Nếu xác định đúng tầng sampling, retention hoặc propagation trong từng trường hợp, bạn đã nắm được tác động thực tế của sampling lên quá trình điều tra xuyên logs, RUM và traces.