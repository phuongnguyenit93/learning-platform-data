# Metrics, logs, traces, profiles và sự kiện thay đổi

Một yêu cầu thanh toán chậm có thể để lại nhiều dấu vết: biểu đồ độ trễ tăng, một dòng log báo timeout, một trace cho thấy truy vấn cơ sở dữ liệu kéo dài, một profile cho thấy thời gian CPU tập trung vào mã hóa dữ liệu và một sự kiện ghi nhận phiên bản vừa được triển khai. Các tín hiệu này cùng mô tả hệ thống nhưng trả lời những câu hỏi khác nhau.

Trong phạm vi học Datadog để quan sát hạ tầng và ứng dụng, điều cần nắm là lựa chọn đúng tín hiệu cho từng câu hỏi, nhận biết giới hạn của nó và nối các tín hiệu thành một cuộc điều tra có căn cứ. Thu thập thật nhiều dữ liệu không tự động tạo ra khả năng quan sát tốt; dữ liệu phải có ngữ cảnh chung, đủ chất lượng và được giữ ở mức chi phí phù hợp.

## 1. Năm loại tín hiệu và vai trò của chúng

| Tín hiệu | Đơn vị thông tin điển hình | Câu hỏi thường trả lời | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| Metrics | Giá trị số theo thời gian, gắn với các chiều phân loại | Hệ thống đang khỏe hay xấu đi? Mức độ và phạm vi ảnh hưởng là bao nhiêu? | Dữ liệu tổng hợp thường không giữ đầy đủ chi tiết của từng yêu cầu |
| Logs | Bản ghi về một hành động, trạng thái hoặc lỗi tại một thời điểm | Trong yêu cầu hoặc thành phần này đã xảy ra chuyện gì? | Có thể thiếu ngữ cảnh, quá nhiều nhiễu hoặc không được ghi ở nhánh cần điều tra |
| Traces | Chuỗi span có quan hệ cha con hoặc quan hệ liên kết | Một công việc đi qua những thành phần nào và thời gian nằm ở đâu? | Phụ thuộc instrumentation, truyền ngữ cảnh và chiến lược lấy mẫu |
| Profiles | Các mẫu thực thi được gom theo hàm hoặc ngăn xếp gọi | Bên trong tiến trình, mã nào tiêu thụ tài nguyên hoặc thời gian? | Chỉ phản ánh tài nguyên, runtime và khoảng thời gian mà profiler thực sự quan sát |
| Sự kiện thay đổi | Bản ghi triển khai, cấu hình, mở rộng tài nguyên hoặc thay đổi vận hành | Có thay đổi nào gần thời điểm hệ thống bắt đầu khác đi? | Trùng thời điểm chưa chứng minh được quan hệ nhân quả |

Có thể nhớ luồng điều tra phổ biến như sau:

> Metrics phát hiện biểu hiện; traces định vị đường đi; logs giải thích tình huống cụ thể; profiles đi sâu vào việc thực thi; sự kiện thay đổi cung cấp bối cảnh vận hành.

Đây là cách phối hợp, không phải thứ tự bắt buộc. Một cảnh báo từ log có thể là điểm bắt đầu. Một thay đổi có rủi ro cao có thể là lý do chủ động mở dashboard trước khi phát sinh cảnh báo.

Trong Datadog, các tín hiệu thường được làm việc qua những khả năng như Metrics, Log Management, APM, Continuous Profiler, dashboard và các góc nhìn sự kiện hoặc triển khai. Việc có thể chuyển từ góc nhìn này sang góc nhìn khác phụ thuộc vào tích hợp, dữ liệu và cấu hình đã bật, không chỉ vào việc chúng cùng nằm trong một sản phẩm.

## 2. Metrics: mô tả trạng thái và xu hướng bằng số

### 2.1. Một metric có ý nghĩa khi có đủ ngữ cảnh

Một điểm dữ liệu có thể được hình dung như sau:

```text
metric: shop.checkout.requests
value: 420
interval: 60 giây
unit: request
labels/tags:
  env:prod
  service:checkout-api
  region:ap-southeast-1
  outcome:success
```

Điểm dữ liệu cho biết có 420 yêu cầu thành công trong khoảng thu thập được mô tả. Nó không tương đương với “420 request mỗi giây”. Đơn vị, khoảng tổng hợp và cách metric được gửi quyết định cách diễn giải giá trị.

Tên metric mô tả đại lượng; tag tạo ra các lát cắt để so sánh. Một metric độ trễ tổng thể có thể chưa chỉ ra vấn đề, nhưng tách theo service, region hoặc phiên bản có thể cho thấy một nhóm đang xấu đi. Ngược lại, thêm mọi thông tin vào tag có thể tạo ra quá nhiều chuỗi thời gian.

### 2.2. Phân biệt các kiểu đại lượng

| Kiểu đại lượng | Ý nghĩa | Ví dụ | Lưu ý khi đọc |
| --- | --- | --- | --- |
| Gauge | Giá trị tại thời điểm quan sát | Dung lượng bộ nhớ, số kết nối đang mở | Tổng hoặc trung bình có hợp nghĩa hay không phụ thuộc đại lượng |
| Count | Số lần xảy ra trong một khoảng | Số request, số lỗi, số job hoàn thành | Cần biết khoảng đếm và cách dữ liệu được gửi |
| Rate | Số lần trên một đơn vị thời gian | Request/giây, byte/giây | Không tiếp tục chia cho thời gian nếu giá trị đã là rate |
| Phân bố giá trị | Tập quan sát của một đại lượng | Độ trễ request, kích thước payload | Có thể dùng percentile để thấy phần đuôi phân bố |

Trong Datadog có các kiểu metric và cơ chế tổng hợp như histogram và distribution. Khi dùng chúng, cần kiểm tra phạm vi tổng hợp và khả năng truy vấn của kiểu dữ liệu được chọn. Không giả định hai biểu đồ cùng tên “p95” đều được tính trên cùng tập quan sát.

Giả sử có 100 request: 95 request mất 100 ms, còn 5 request mất 5 giây. Trung bình là 345 ms. Chỉ nhìn trung bình có thể che khuất trải nghiệm rất chậm của một nhóm người dùng. Các percentile như p95 hoặc p99 giúp quan sát phần đuôi, nhưng vẫn phải đọc cùng lưu lượng và kích thước mẫu.

**Không lấy trung bình các p95 của từng máy để gọi đó là p95 toàn hệ thống.** Percentile của tập hợp gộp cần được tính từ thông tin phân bố phù hợp. Tương tự, tỷ lệ lỗi toàn hệ thống phải dựa trên tổng số lỗi và tổng số yêu cầu trong cùng phạm vi, thay vì trung bình không trọng số tỷ lệ của các máy có lưu lượng khác nhau.

```text
error_ratio = failed_requests / total_requests
error_percent = error_ratio × 100
```

Khi xây biểu đồ hoặc cảnh báo, hai vế phải dùng cùng cửa sổ thời gian, cùng môi trường, cùng định nghĩa request và cùng phạm vi dịch vụ. Nếu không có request, cần xác định rõ cách xử lý mẫu số bằng 0 thay vì coi kết quả là tỷ lệ lỗi bằng 0.

### 2.3. Metrics phù hợp với việc gì?

Các nhóm câu hỏi điển hình gồm:

- Lưu lượng tăng hay giảm, bắt đầu từ lúc nào và ở đâu?
- Tỷ lệ lỗi và độ trễ có vượt mức chấp nhận được không?
- CPU, bộ nhớ, I/O, kết nối hoặc hàng đợi có tiến gần giới hạn không?
- Một phiên bản mới có khác phiên bản trước không?
- Tác động có xuất hiện ở nhiều service hay chỉ một vùng triển khai?

Metrics thường là điểm xuất phát tốt cho dashboard, theo dõi xu hướng và cảnh báo. Tuy nhiên, biểu đồ CPU tăng chỉ cho biết một biểu hiện. Nó chưa chỉ ra hàm nào dùng CPU, request nào kích hoạt nó hoặc thay đổi nào gây ra tình trạng đó.

### 2.4. Tần suất và phép tổng hợp có thể làm thay đổi câu chuyện

Một đợt lỗi kéo dài 10 giây có thể bị làm phẳng nếu nhìn dữ liệu theo trung bình 5 phút. Giá trị lớn nhất có thể làm nổi bật đỉnh nhưng không thể hiện thời lượng tác động. Tổng phù hợp với số lượng trong khoảng, nhưng thường không phù hợp để cộng các tỷ lệ phần trăm giữa những máy độc lập.

Khi đọc một widget, hãy kiểm tra cả:

1. Phạm vi tag được lọc.
2. Đại lượng và đơn vị đang hiển thị.
3. Phép tổng hợp giữa các chuỗi dữ liệu.
4. Phép tổng hợp theo thời gian và độ rộng cửa sổ.
5. Ý nghĩa của khoảng trống dữ liệu.

Không có điểm dữ liệu có thể là mất thu thập, thành phần đã dừng, không phát sinh hoạt động hoặc metric không được phát ở khoảng đó. Nó không mặc nhiên có nghĩa là giá trị bằng 0.

## 3. Logs: ghi lại chi tiết của một tình huống

### 3.1. Log có cấu trúc giúp truy vấn và kết nối

Một dòng văn bản như `checkout failed` giúp biết có lỗi nhưng chưa đủ để điều tra. Log có cấu trúc có thể giữ các thuộc tính cần thiết một cách nhất quán:

```json
{
  "timestamp": "2026-11-29T03:12:10.450Z",
  "level": "ERROR",
  "service": "checkout-api",
  "env": "prod",
  "version": "2026.11.29.1",
  "message": "Payment authorization timed out",
  "operation": "authorize_payment",
  "duration_ms": 2100,
  "dependency": "payment-gateway",
  "error_type": "UpstreamTimeout",
  "request_id": "req-example-42"
}
```

Đây là ví dụ thiết kế nội dung log, không phải cấu hình tự động bảo đảm Datadog nhận dạng mọi trường. Pipeline tiếp nhận và phân tích cần diễn giải đúng timestamp, mức độ lỗi, service và các thuộc tính liên quan.

Trong Datadog, việc lọc log theo service, môi trường, phiên bản hoặc thuộc tính lỗi có ý nghĩa khi dữ liệu đã được phân tích đúng. Một trường có mặt trong chuỗi JSON nhưng chưa được phân tích theo cách mong muốn có thể không hoạt động như thuộc tính có thể tìm kiếm, phân nhóm hoặc liên kết mà người vận hành kỳ vọng.

### 3.2. Mức độ log cần phản ánh hành động vận hành

- `DEBUG`: chi tiết phục vụ chẩn đoán, thường có khối lượng lớn.
- `INFO`: các mốc hoạt động có giá trị, như job hoàn tất hoặc trạng thái quan trọng đã thay đổi.
- `WARN`: điều kiện bất thường hoặc suy giảm nhưng thao tác có thể vẫn hoàn thành.
- `ERROR`: một thao tác thất bại, cần có thông tin để hiểu và xử lý.

Nếu mọi lần thử lại đều được ghi `ERROR`, cảnh báo có thể phản ánh cả lỗi trung gian đã phục hồi. Nếu chỉ ghi log cuối cùng mà bỏ hết nguyên nhân trước đó, cuộc điều tra có thể thiếu bằng chứng. Chính sách log cần thống nhất về vòng đời thao tác, retry và ý nghĩa của lỗi đối với người dùng.

### 3.3. Nối log với trace

Log thường là nơi chứa thông báo lỗi, mã trả về, trạng thái nghiệp vụ và stack trace. Để đi từ một trace sang đúng log, ứng dụng cần đưa ngữ cảnh trace vào log và pipeline cần nhận diện đúng các trường tương quan. Với cách tích hợp phù hợp, Datadog có thể dùng các định danh trace và span để tạo đường dẫn qua lại.

Các điểm cần kiểm tra gồm:

- Log được ghi trong đúng ngữ cảnh của request hoặc tác vụ.
- Thư viện logging có nhận ngữ cảnh từ tracer hay chưa.
- Tên trường, kiểu biểu diễn và định dạng ID tương thích với tích hợp đang dùng.
- Thông tin service và môi trường nhất quán giữa log và trace.
- Trace hoặc log liên quan còn nằm trong phạm vi lưu giữ và truy cập.

`request_id` do ứng dụng tạo có ích cho truy vết nội bộ, nhưng nó không tự trở thành trace ID. Không chuyển đổi hoặc cắt ngắn ID tùy ý chỉ để hai trường trông giống nhau.

### 3.4. Giới hạn của bằng chứng từ log

Không tìm thấy log không chứng minh rằng thao tác không xảy ra. Có thể nhánh đó không ghi log, mức log bị lọc, agent hoặc đường truyền gặp vấn đề, timestamp sai, dữ liệu chưa đến hoặc bộ lọc tìm kiếm không khớp.

Khối lượng log cũng có thể tăng vì logging thay đổi mà không có thay đổi tương ứng về lưu lượng thực tế. Vì vậy, số dòng log chỉ nên được dùng làm đại diện cho số request khi có quy ước rõ ràng và biết các trường hợp phát sinh nhiều hoặc thiếu dòng.

Tránh ghi mật khẩu, token, khóa bí mật, nội dung thanh toán hoặc dữ liệu cá nhân không cần thiết. Các định danh chi tiết có thể cần cho điều tra, nhưng phải lựa chọn có chủ đích, giới hạn truy cập và tuân theo chính sách lưu giữ dữ liệu.

## 4. Traces: theo dõi một công việc qua nhiều thành phần

### 4.1. Trace và span là gì?

Một trace mô tả việc thực thi của một request hoặc một công việc được theo dõi. Trace gồm các span. Mỗi span thường đại diện cho một thao tác có thời điểm bắt đầu, thời lượng, thuộc tính và quan hệ với các span khác.

```text
Trace: một lần gọi POST /checkout
└─ checkout-api: xử lý yêu cầu
   ├─ kiểm tra giỏ hàng
   ├─ gọi inventory-api
   │  └─ truy vấn kho hàng
   ├─ gọi payment-gateway
   └─ ghi đơn hàng
      └─ truy vấn cơ sở dữ liệu
```

Trace phân tán có thể đi qua nhiều tiến trình và service. Để giữ được liên kết, ngữ cảnh cần được truyền qua HTTP, RPC, hàng đợi hoặc cơ chế giao tiếp khác bằng phương thức phù hợp với thư viện và giao thức đang dùng.

Với xử lý bất đồng bộ, tác vụ nền có thể không nằm gọn trong thời gian sống của request ban đầu. Quan hệ cha con hoặc liên kết giữa các công việc cần phản ánh ngữ nghĩa thực thi, thay vì ép mọi tác vụ thành một chuỗi đồng bộ.

### 4.2. Đọc trace để định vị thời gian

Trong APM, một trace có thể giúp trả lời:

- Request chậm nằm ở service nào?
- Lời gọi cơ sở dữ liệu hoặc dịch vụ bên ngoài chiếm bao nhiêu thời gian?
- Có retry, gọi lặp hoặc quá nhiều lời gọi nhỏ không?
- Lỗi bắt đầu ở đâu và truyền lên những lớp nào?
- Các span thiếu có làm mất một đoạn quan trọng của đường đi không?

Không cộng đơn giản thời lượng của mọi span để suy ra tổng độ trễ. Span cha có thể bao gồm thời gian của span con; nhiều span con cũng có thể chạy song song. Phần ảnh hưởng đến thời gian hoàn thành phụ thuộc đường thực thi và những thao tác đang chặn kết quả.

Ví dụ, hai lời gọi song song mất 300 ms và 500 ms thường không khiến request chờ tổng cộng 800 ms chỉ vì hai con số cộng lại bằng 800. Cần đọc vị trí bắt đầu, kết thúc và quan hệ chờ giữa các thao tác.

### 4.3. Instrumentation quyết định điều gì có thể thấy

Instrumentation tự động có thể tạo span cho các thư viện và framework được hỗ trợ. Span tùy chỉnh có thể làm rõ những đoạn nghiệp vụ mà instrumentation mặc định chưa thể hiện, như tính giá, tổng hợp dữ liệu hoặc chờ một nguồn lực nội bộ.

Tuy nhiên, một span bao ngoài dài 3 giây chỉ cho biết đoạn đó mất 3 giây. Nếu không có thông tin bên trong, không thể khẳng định nguyên nhân là CPU, khóa, I/O hay dịch vụ phụ thuộc.

Chọn tên thao tác và resource ổn định. Chẳng hạn, tuyến `/orders/{order_id}` có tính khái quát hơn `/orders/983724`. Định danh đơn hàng có thể là thuộc tính phục vụ điều tra theo chính sách dữ liệu, nhưng không nên làm cho mỗi request trở thành một tên resource hoàn toàn mới.

### 4.4. Lấy mẫu trace và cách diễn giải

Tracing có thể tạo ra lượng dữ liệu lớn. Hệ thống có thể áp dụng các cơ chế lấy mẫu hoặc lựa chọn trace để tiếp nhận, lập chỉ mục hay lưu giữ. Cơ chế cụ thể phụ thuộc cấu hình và đường thu thập.

Hệ quả vận hành cần nhớ:

- Không thấy trace của một request không đủ để kết luận request không tồn tại.
- Một vài trace chậm minh họa được tình huống, nhưng chưa cho biết bao nhiêu phần trăm request bị ảnh hưởng.
- Tỷ lệ lỗi tính từ danh sách trace được giữ có thể bị lệch nếu tập trace ưu tiên giữ lỗi hoặc request chậm.
- Metrics được tạo từ tracing và danh sách trace có thể được tính ở các giai đoạn xử lý khác nhau; phải kiểm tra nguồn dữ liệu trước khi đối chiếu số lượng.

Dùng metrics phù hợp để đánh giá quy mô ảnh hưởng; dùng các trace đại diện để hiểu đường thực thi. Hai vai trò này bổ sung cho nhau.

## 5. Profiles: nhìn vào hoạt động bên trong tiến trình

### 5.1. Profile quan sát điều gì?

Profiler thu thập các mẫu về quá trình thực thi trong một khoảng thời gian rồi tổng hợp theo hàm hoặc stack gọi. Tùy runtime, bộ thu thập và cấu hình, dữ liệu có thể liên quan đến CPU, thời gian thực trôi qua, cấp phát bộ nhớ, tranh chấp khóa hoặc các loại tài nguyên khác.

Continuous Profiler của Datadog giúp quan sát profile theo thời gian đối với các môi trường và runtime được hỗ trợ. Không nên giả định mọi ngôn ngữ đều có cùng loại profile hoặc mọi loại profile đều được bật mặc định.

Profile có thể trả lời những câu hỏi như:

- Hàm nào chiếm phần lớn CPU trong khoảng sự cố?
- Mã nào cấp phát nhiều bộ nhớ?
- Một thay đổi có làm tăng việc chuyển đổi hoặc sao chép dữ liệu không?
- Phần thời gian thực thi được quan sát tập trung ở những stack nào?

### 5.2. Hiểu flame graph

Flame graph thường biểu diễn các stack đã được tổng hợp. Chiều rộng biểu thị trọng số mẫu hoặc đại lượng đang xem; chiều cao thể hiện độ sâu stack. Nó thường không phải một dòng thời gian từ trái sang phải.

Một khối rộng không tự nói rằng hàm đó chậm với từng lần gọi. Nó có thể được gọi rất nhiều, hoặc bao gồm phần công việc của các hàm con. Khi đọc cần phân biệt chi phí tổng cộng bao gồm hàm con với chi phí chỉ thuộc chính hàm đó.

Giả sử một profile CPU cho thấy phần lớn mẫu nằm dưới stack:

```text
handleCheckout
  └─ buildResponse
     └─ serializeLargeObject
        └─ encodeString
```

Đây là bằng chứng đáng chú ý về CPU cho việc tạo phản hồi trong tập dữ liệu quan sát. Nó chưa đủ để kết luận rằng toàn bộ độ trễ của request đều do đoạn này, vì request có thể còn mất nhiều thời gian chờ một dịch vụ ngoài.

### 5.3. CPU time và thời gian chờ khác nhau

Một request mất 2 giây nhưng chỉ dùng 30 ms CPU có thể chủ yếu đang chờ. Profile CPU khi đó có thể không làm lộ nguyên nhân chính của độ trễ. Trace có thể giúp phát hiện lời gọi phụ thuộc kéo dài; loại profile đo thời gian thực hoặc chờ có thể giúp thêm nếu runtime và cấu hình hỗ trợ.

Ngược lại, trace chỉ thể hiện một span xử lý dài có thể chưa chỉ ra hàm tốn CPU bên trong. Profile có thể bổ sung đúng lớp thông tin này.

Khi Datadog và instrumentation hỗ trợ liên kết trace với profile, có thể thu hẹp từ một thao tác sang phần thực thi liên quan. Cần xác nhận phạm vi liên kết: profile của một service trong cả khoảng thời gian không mặc nhiên là profile chỉ của một request.

### 5.4. Dùng profile để so sánh có kiểm soát

So sánh trước và sau thay đổi cần chọn các khoảng có lưu lượng, loại request và tài nguyên tương đương. Nếu lưu lượng tăng gấp đôi, tổng CPU tăng chưa chứng minh mỗi request tốn CPU hơn. Có thể cần đối chiếu thêm CPU trên đơn vị công việc, tỷ lệ loại request và độ trễ.

Profile dựa trên lấy mẫu có độ phân giải và sai số của nó. Những hàm rất ngắn hoặc hiếm xảy ra có thể ít xuất hiện. Không coi một ảnh profile đơn lẻ là bản ghi hoàn chỉnh của mọi lần thực thi.

## 6. Sự kiện thay đổi: đặt dữ liệu vào bối cảnh vận hành

Các thay đổi đáng ghi nhận gồm:

- Triển khai một phiên bản ứng dụng hoặc hoàn nguyên phiên bản.
- Thay đổi cấu hình, feature flag hoặc giới hạn tài nguyên.
- Mở rộng hoặc thu hẹp số lượng instance, pod hay worker.
- Thay đổi hạ tầng, mạng hoặc thành phần phụ thuộc.
- Tác vụ bảo trì và hành động vận hành có thể ảnh hưởng hệ thống.

Trong Datadog, thông tin này có thể đến từ tích hợp, hệ thống triển khai hoặc cơ chế gửi sự kiện phù hợp. Chúng giúp đặt mốc thay đổi cạnh metrics, logs và traces trong quá trình điều tra. Một thay đổi chỉ hiện ra nếu đường cung cấp dữ liệu tương ứng đã được thiết lập.

### 6.1. Một bản ghi thay đổi hữu ích cần gì?

| Thuộc tính | Mục đích |
| --- | --- |
| Thời điểm bắt đầu và kết thúc, nếu có | Phân biệt thời gian triển khai với thời gian phát sinh tác động |
| Service và môi trường | Xác định đúng phạm vi thay đổi |
| Phiên bản hoặc định danh thay đổi | So sánh trước và sau, nối với dữ liệu ứng dụng |
| Loại thay đổi | Phân biệt deploy, config, scale, maintenance |
| Nguồn thực hiện hoặc hệ thống thực hiện | Truy ra quy trình đã phát sinh thay đổi |
| Kết quả và liên kết tham chiếu | Xem chi tiết, xác nhận thành công hoặc thất bại |

Tránh chỉ gửi một thông báo “deploy completed” mà thiếu service, môi trường và phiên bản. Khi nhiều nhóm triển khai cùng lúc, thông báo đó khó liên hệ với dữ liệu bị ảnh hưởng.

### 6.2. Tương quan theo thời gian là điểm bắt đầu

Nếu độ trễ tăng ngay sau một deployment, deployment là một giả thuyết đáng kiểm tra. Cần tìm thêm bằng chứng:

1. Độ trễ có bắt đầu thay đổi sau khi phiên bản thực sự nhận traffic không?
2. Nhóm chạy phiên bản mới có khác nhóm chạy phiên bản cũ không?
3. Tác động có khớp service và chức năng đã thay đổi không?
4. Có thay đổi đồng thời về traffic, cơ sở dữ liệu hay dịch vụ bên ngoài không?
5. Kết quả sau rollback hoặc một thử nghiệm kiểm soát có phù hợp giả thuyết không?

Ngay cả khi rollback giúp hệ thống hồi phục, vẫn cần đọc đúng bối cảnh: traffic có thể cũng giảm hoặc một phụ thuộc vừa hồi phục. Mức độ chắc chắn của kết luận nên tương ứng với bằng chứng.

## 7. Ngữ cảnh chung giúp nối năm tín hiệu

### 7.1. Thống nhất service, môi trường và phiên bản

Datadog sử dụng cách gắn tag thống nhất với các khóa `service`, `env` và `version` để hỗ trợ tương quan dữ liệu. Một quy ước nhất quán có thể là:

```text
service:checkout-api
env:prod
version:2026.11.29.1
```

Các chiều khác như region, cluster hoặc team có thể bổ sung theo nhu cầu. Chọn quy ước phù hợp với tích hợp đang dùng và áp dụng ổn định trên các tín hiệu.

Nếu metrics dùng `service:checkout-api` nhưng logs dùng `service:checkout`, người điều tra có thể lọc sai dữ liệu hoặc mất đường liên kết. Nếu `version` được gán là một giá trị thay đổi ngẫu nhiên ở mỗi lần khởi động, việc so sánh giữa các phiên bản triển khai cũng khó có ý nghĩa.

Không phải mọi tín hiệu đều có toàn bộ ngữ cảnh. Một metric hạ tầng ở cấp host có thể phục vụ nhiều service; một log hệ thống có thể không thuộc request nào. Chỉ gán service khi quan hệ đó có cơ sở, tránh tạo ra liên kết sai.

### 7.2. Đồng hồ và timestamp phải đủ tin cậy

Các tiến trình có thể dùng múi giờ khác nhau hoặc lệch đồng hồ. Thời điểm dữ liệu được tạo, thời điểm được agent tiếp nhận và thời điểm có thể tìm kiếm cũng không nhất thiết trùng nhau.

Cần phân biệt timestamp của sự kiện với thời điểm tiếp nhận. Khi nối tín hiệu, chọn cùng khoảng thời gian và mở rộng cửa sổ một cách có kiểm soát nếu có độ trễ vận chuyển. Với sự cố cần thứ tự chính xác, kiểm tra đồng bộ thời gian và cách pipeline phân tích timestamp.

Một deployment lúc 10:00 và lỗi lúc 09:59 chưa chắc có thứ tự như vậy trong thực tế nếu hai nguồn lệch đồng hồ. Không dùng độ lệch nhỏ để kết luận nhân quả khi chất lượng thời gian chưa được kiểm chứng.

### 7.3. Một mô hình liên kết thực tế

```mermaid
flowchart TD
    M[Metrics: độ trễ và tỷ lệ lỗi] --> T[Traces: đường đi và thao tác chậm]
    T --> L[Logs: lỗi và ngữ cảnh thao tác]
    T --> P[Profiles: hoạt động trong tiến trình]
    E[Sự kiện thay đổi: deploy, config, scale] --> M
    E --> T
    C[Ngữ cảnh chung: service, env, version, thời gian] --> M
    C --> L
    C --> T
    C --> P
    C --> E
```

Mũi tên mô tả hướng điều tra và chia sẻ ngữ cảnh; không có nghĩa mọi liên kết đều được tạo tự động. Những liên kết đến một request cụ thể còn cần định danh và instrumentation phù hợp.

## 8. Ví dụ điều tra: checkout chậm sau triển khai

Giả sử nhóm vận hành nhận thấy khách hàng mất nhiều thời gian hoàn thành thanh toán. Các dữ liệu dưới đây là tình huống minh họa.

### Bước 1: Xác nhận biểu hiện và phạm vi bằng metrics

Trong 10 phút gần nhất, p95 của checkout tăng từ khoảng 400 ms lên 2,5 giây. Lưu lượng gần như không đổi; tỷ lệ lỗi tăng nhẹ. Lọc theo môi trường để xác nhận đây là `prod`, sau đó so sánh theo region và version.

Phiên bản mới có độ trễ cao hơn rõ rệt, nhưng chưa nên kết luận do code mới. Hãy kiểm tra số request và tỷ lệ phân phối traffic ở mỗi nhóm, tránh so sánh một nhóm có vài request với nhóm có hàng nghìn request.

### Bước 2: Đối chiếu sự kiện thay đổi

Một sự kiện triển khai cho thấy phiên bản mới bắt đầu nhận traffic ngay trước khi độ trễ tăng. Sự kiện cung cấp mốc và phạm vi để thu hẹp khoảng điều tra. Đây là bằng chứng bối cảnh, chưa phải bằng chứng về cơ chế gây lỗi.

### Bước 3: Xem trace đại diện

Một số trace chậm cho thấy span gọi `payment-gateway` kéo dài, trong khi truy vấn cơ sở dữ liệu vẫn gần mức thông thường. Tiếp tục kiểm tra nhiều trace và các nhóm request để biết mẫu này có lặp lại hay chỉ là trường hợp riêng lẻ.

Nếu span chứa retry, tổng thời gian có thể đến từ nhiều lần gọi nối tiếp. Cần đọc quan hệ và thời gian của từng thao tác trước khi quy toàn bộ độ trễ cho một lần gọi duy nhất.

### Bước 4: Dùng logs để hiểu điều kiện cụ thể

Từ ngữ cảnh trace, tìm log cùng request. Log cho thấy timeout ở lần gọi đầu tiên và thành công ở lần retry. Đối chiếu với phiên bản, cấu hình timeout và đích gọi để hình thành giả thuyết: thay đổi cấu hình kết nối hoặc retry làm tăng thời gian chờ.

Số log timeout có thể lớn hơn số request thất bại cuối cùng vì retry đã phục hồi. Do đó, không dùng số log timeout làm trực tiếp tỷ lệ thất bại của người dùng.

### Bước 5: Dùng profile khi còn câu hỏi về mã bên trong

Nếu metrics cho thấy CPU cũng tăng mạnh và trace có một đoạn xử lý nội bộ kéo dài, xem profile cùng service, version và khoảng thời gian để tìm stack tiêu thụ CPU. Nếu CPU không tăng và trace chỉ rõ phần chờ phụ thuộc, profile CPU có thể cung cấp ít thông tin cho giả thuyết chính.

Không cần mở mọi loại tín hiệu cho mọi sự cố. Chọn tín hiệu có thể kiểm tra câu hỏi chưa được giải đáp.

### Bước 6: Kiểm chứng giả thuyết bằng hành động phù hợp

Sau khi sửa cấu hình hoặc hoàn nguyên theo quy trình vận hành, theo dõi lại độ trễ, tỷ lệ lỗi và lưu lượng. Dùng trace và log mới để xác nhận cơ chế nghi ngờ đã thay đổi. Ghi lại cả bằng chứng ủng hộ lẫn giới hạn của kết luận.

Một kết luận có ích có dạng: “Sau khi phiên bản mới nhận traffic, số lần retry đến payment tăng; trace cho thấy retry kéo dài request, log xác nhận timeout lần đầu; khi hoàn nguyên cấu hình, cả số retry và độ trễ giảm trong điều kiện lưu lượng tương đương.” Cách viết này rõ hơn nhận định chỉ dựa trên một biểu đồ trùng thời điểm.

## 9. Thiết kế thu thập để có dữ liệu hữu ích với chi phí phù hợp

### 9.1. Quản lý cardinality của tag

Cardinality là số lượng giá trị phân biệt của một thuộc tính; với metrics, số tổ hợp tag thực sự xuất hiện góp phần tạo nên số chuỗi thời gian. Chẳng hạn, 3 môi trường × 10 service × 4 region × 5 outcome có thể tạo tối đa 600 tổ hợp nếu mọi tổ hợp đều xuất hiện. Thêm một chiều có hàng triệu định danh request có thể làm số tổ hợp tăng rất mạnh.

Các chiều có tập giá trị ổn định như environment, service hoặc region thường phù hợp để phân nhóm metric. Các giá trị chi tiết như request ID, email, URL chứa tham số riêng hoặc mã đơn hàng cần được cân nhắc theo loại tín hiệu và mục đích sử dụng.

Một trường có giá trị điều tra trong log hoặc trace không có nghĩa là nó nên trở thành tag của mọi metric. Việc lập chỉ mục, tạo facet hoặc cho phép phân tích theo trường cũng cần dựa trên câu hỏi sử dụng cụ thể.

### 9.2. Chọn chính sách theo từng loại tín hiệu

| Tín hiệu | Quyết định cần làm rõ | Ví dụ kiểm soát |
| --- | --- | --- |
| Metrics | Đại lượng nào cần theo dõi, độ phân giải và chiều phân nhóm | Tránh định danh request trong tag, bỏ metric trùng hoặc không có người dùng |
| Logs | Nội dung nào cần ghi, nơi tìm kiếm và thời gian lưu giữ | Giảm log lặp, lấy mẫu có chủ đích đối với log khối lượng lớn khi phù hợp |
| Traces | Phạm vi instrumentation, cơ chế lấy mẫu và lưu giữ | Giữ đủ đại diện cho điều tra; kiểm tra cách ưu tiên lỗi và request chậm |
| Profiles | Runtime, loại profile và tiến trình cần quan sát | Bật loại dữ liệu phục vụ câu hỏi thực tế, theo dõi overhead |
| Sự kiện thay đổi | Thay đổi nào có ý nghĩa vận hành và cách ghi nhận | Gửi deploy/config/scale với service, môi trường và tham chiếu rõ ràng |

Chi phí phụ thuộc sản phẩm, lượng dữ liệu và cấu hình sử dụng thực tế. Không đánh đồng dữ liệu được thu thập, được tiếp nhận, được lập chỉ mục và được lưu giữ; các giai đoạn này có thể có chính sách khác nhau.

Giảm dữ liệu cần giữ lại khả năng trả lời câu hỏi vận hành. Nếu loại bỏ toàn bộ thông tin về một lỗi hiếm nhưng nghiêm trọng, biểu đồ chi phí có thể đẹp hơn trong khi khả năng điều tra xấu đi.

### 9.3. Chất lượng thu thập cũng cần được theo dõi

Một dashboard xanh có thể do hệ thống khỏe, cũng có thể do mất dữ liệu. Theo dõi tình trạng agent, lỗi vận chuyển, dữ liệu bị loại, độ trễ tiếp nhận và các nguồn không còn phát tín hiệu giúp phân biệt hai tình huống.

Khi một đường tương quan không hoạt động, hãy kiểm tra từ nguồn đến đích: ứng dụng có phát dữ liệu, ngữ cảnh có được truyền, pipeline có phân tích đúng, bộ lọc có khớp và dữ liệu có còn trong thời gian lưu giữ hay không.

## 10. Những cách đọc sai thường gặp

| Cách đọc sai | Vì sao dễ dẫn đến kết luận sai | Cách xử lý phù hợp |
| --- | --- | --- |
| CPU cao đồng nghĩa người dùng đang bị ảnh hưởng | Có thể là công việc nền hoặc vẫn còn đủ tài nguyên | Đối chiếu độ trễ, lỗi, throughput và phạm vi service |
| Không có log lỗi nghĩa là không có lỗi | Logging có thể thiếu, bị lọc hoặc dữ liệu chưa tới | Kiểm tra thu thập và đối chiếu metrics, traces |
| Trace chậm nhất đại diện cho mọi request | Trace đó có thể là trường hợp hiếm hoặc được ưu tiên giữ | Dùng phân bố metric để đo mức phổ biến |
| Cộng mọi span để lấy tổng độ trễ | Có span lồng nhau và span chạy song song | Đọc quan hệ thời gian và thao tác chặn hoàn thành |
| Flame graph là timeline | Thường là các stack được tổng hợp theo trọng số | Đọc loại profile, ý nghĩa chiều rộng và phạm vi thời gian |
| Deployment gần sự cố chắc chắn là nguyên nhân | Có thể có thay đổi đồng thời hoặc lệch đồng hồ | Kiểm tra phạm vi, cơ chế và kết quả đối chứng |
| Mọi dữ liệu có cùng service sẽ tự liên kết | Có thể thiếu ID, khác môi trường hoặc sai định dạng | Xác minh tag chung, timestamp và ngữ cảnh request |
| Lấy trung bình p95 sẽ ra p95 tổng | Percentile không cộng gộp theo cách đó | Dùng dữ liệu phân bố và phép tổng hợp phù hợp |

## 11. Bài thực hành định hướng trong Datadog

Chọn một service thử nghiệm có quyền quan sát và một khoảng thời gian ngắn, có lưu lượng đã biết. Ghi lại câu trả lời cho từng nhiệm vụ:

1. **Metrics:** xác định một metric lưu lượng, một metric lỗi và một metric độ trễ. Ghi rõ đơn vị, cửa sổ thời gian, phạm vi tag và phép tổng hợp đang xem.
2. **Logs:** tìm một log của thao tác đã chọn. Xác định timestamp, service, env, mức độ và thuộc tính giúp hiểu thao tác. Kiểm tra nội dung có đủ cấu trúc để lọc hay chưa.
3. **Traces:** tìm một trace liên quan nếu dữ liệu có sẵn. Vẽ lại các span chính, chỉ ra thao tác dài và giải thích tại sao không cộng mọi span.
4. **Profiles:** nếu profiler được hỗ trợ và đã bật, chọn đúng service, version, khoảng thời gian rồi xác định loại profile. Nêu một stack nổi bật và giới hạn của kết luận từ profile đó.
5. **Thay đổi:** tìm một sự kiện deploy hoặc cấu hình trong cùng khoảng quan sát. Xác định các thuộc tính đủ để nối nó với service và phiên bản.
6. **Tương quan:** thử chuyển giữa hai tín hiệu của cùng thao tác. Nếu không nối được, ghi chính xác mắt xích thiếu: ID, tag, instrumentation, timestamp, dữ liệu lưu giữ hay quyền truy cập.
7. **Chi phí và chất lượng:** chọn một trường có cardinality cao và giải thích nên dùng nó ở đâu. Xác định một tín hiệu cho biết quá trình thu thập vẫn hoạt động.

Kết quả đạt yêu cầu không phải là mở đủ năm màn hình. Người học cần giải thích được mỗi tín hiệu bổ sung bằng chứng gì, dữ liệu nào chưa có và kết luận nào vẫn chỉ là giả thuyết. Khi nắm được cách phối hợp này, dashboard và cảnh báo trong Datadog sẽ trở thành điểm vào của một quá trình điều tra có phương pháp, thay vì những màn hình dữ liệu rời rạc.