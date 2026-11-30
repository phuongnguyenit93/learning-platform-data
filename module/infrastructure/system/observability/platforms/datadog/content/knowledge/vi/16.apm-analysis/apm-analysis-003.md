# Đọc flame graph, waterfall và cây span

Khi mở một trace trong Datadog APM, bạn đang xem một lần thực hiện cụ thể của hệ thống. Các thanh thời gian và quan hệ span giúp trả lời request đã đi qua đâu, những bước nào chạy song song và phần nào cần điều tra tiếp.

Ba góc nhìn bổ sung cho nhau:

- **Flame graph của trace** giúp nhìn cấu trúc lồng nhau cùng thời gian.
- **Waterfall** giúp so sánh thời điểm bắt đầu, kết thúc và mức chồng lấn.
- **Cây span** giúp đọc quan hệ parent-child, không nhầm thứ tự hiển thị với quan hệ nhân quả.

Bài dùng một trace checkout giả định để thực hành. Các ID, duration, service và timeline bên dưới là dữ liệu minh họa, không phải trace đã thu thập từ Datadog.

## 1. Bắt đầu bằng phạm vi của trace

Trước khi tìm thanh rộng nhất, đọc thông tin bối cảnh:

```text
Đây là môi trường nào?
Service và resource của operation đầu vào là gì?
Phiên bản ứng dụng nào?
Trace bắt đầu lúc nào?
Kết quả request ra sao?
Đang có những dấu hiệu thiếu dữ liệu nào?
```

Một trace là tập span mô tả các operation liên quan. Service định danh thành phần ứng dụng; resource thường đại diện endpoint, query hoặc job. [Tài liệu APM Terms and Concepts](https://docs.datadoghq.com/tracing/glossary/)

Không coi mọi trace có tên service giống nhau là cùng một loại request. GET /health, POST /checkout và một background job có mục tiêu, tải và thời gian bình thường khác nhau.

### Một trace chưa đại diện toàn hệ thống

Trace Explorer có các phạm vi tìm kiếm dữ liệu ingest và dữ liệu được index/retained. Chính sách thu thập và giữ dữ liệu ảnh hưởng tập trace có thể chọn để đọc. [Tài liệu Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/)

Một trace rất chậm cho biết một trường hợp chậm có tồn tại trong dữ liệu quan sát. Để biết mức phổ biến, cần xem thêm trace, phân bố hoặc chỉ số tương ứng.

Ngược lại, một trace nhanh không chứng minh dịch vụ không có lỗi.

## 2. Đọc một span như một operation có thời gian

| Thành phần | Câu hỏi trả lời |
|---|---|
| Trace ID | Span thuộc trace nào? |
| Span ID | Operation cụ thể nào? |
| Parent ID | Operation nào là parent trực tiếp? |
| Service | Thành phần nào phát sinh span theo cấu hình? |
| Operation name | Đang đo loại công việc gì? |
| Resource | Endpoint, query hoặc tác vụ nào? |
| Start time | Khi nào operation bắt đầu? |
| Duration | Khoảng thời gian operation mở |
| Error/status/tags | Kết quả và ngữ cảnh gì đã được ghi? |

Công thức:

```text
End = Start + Duration
```

Duration thường bao gồm cả thời gian chờ trong operation được instrument. Nó không mặc nhiên là CPU time, thời gian tính toán thuần hay thời gian xử lý ở một server ngoài.

Ví dụ, span HTTP client 300 ms có thể gồm thời gian kết nối, gửi, chờ và đọc phản hồi theo cách thư viện được instrument. Cần đọc loại span và integration trước khi diễn giải.

### Parent ID khác thứ tự dòng

Nếu span C hiển thị sau span B, điều đó chưa chứng minh B gọi C.

Quan hệ parent-child phải dựa trên cấu trúc tracing. Timeline cho biết quan hệ thời gian; cây cho biết quan hệ parent đã được ghi. Hai loại thông tin cần đọc cùng nhau.

## 3. Trace mẫu có hai nhánh song song

Giả định request đồng bộ bắt đầu tại mốc 0 ms và hoàn tất ở 500 ms.

Ứng dụng kiểm tra đầu vào, khởi chạy inventory và payment song song, chờ cả hai, serialize phản hồi rồi kết thúc request. Đây là hành vi đã biết của ví dụ, không phải điều tự suy ra chỉ từ vị trí thanh.

| ID | Parent | Service | Operation/resource | Start | End | Duration |
|---|---|---|---|---:|---:|---:|
| A | — | checkout-api | POST /checkout | 0 | 500 | 500 ms |
| B | A | checkout-api | validate | 10 | 40 | 30 ms |
| C | A | inventory | reserve | 40 | 240 | 200 ms |
| D | A | payment | authorize | 40 | 390 | 350 ms |
| E | D | payment | HTTP gateway call | 60 | 370 | 310 ms |
| F | A | checkout-api | serialize_response | 390 | 450 | 60 ms |

Cây span:

```text
A checkout-api: POST /checkout [0, 500]
├── B checkout-api: validate [10, 40]
├── C inventory: reserve [40, 240]
├── D payment: authorize [40, 390]
│   └── E payment: HTTP gateway call [60, 370]
└── F checkout-api: serialize_response [390, 450]
```

Các mốc đều tính bằng mili giây từ lúc A bắt đầu.

Những điều xác định được:

- C và D cùng là con trực tiếp của A.
- E là con của D.
- C và D chồng lấn về thời gian.
- F bắt đầu khi D kết thúc.
- A bao phủ các span còn lại trong trace mẫu.

## 4. Đọc flame graph của trace

Trong Trace View, flame graph đặt các span trên timeline, thể hiện quan hệ lồng nhau và màu theo cách nhóm đang chọn. [Tài liệu Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/)

Cách đọc có trình tự:

1. Nhìn trục thời gian và toàn khoảng đang xem.
2. Xác định operation đầu vào.
3. Theo các tầng để thấy parent và child.
4. Tìm nhánh có thời gian dài hoặc nhiều span lặp.
5. Chọn span để đọc chi tiết.
6. Đối chiếu waterfall khi cần phân biệt chồng lấn.

A rộng nhất vì bao trùm request. Việc nó rộng 500 ms không chỉ ra đoạn mã nào dùng 500 ms CPU.

D và E gần như phủ cùng một phần thời gian. E không phải một khoảng 310 ms để cộng thêm lên 350 ms của D; nó nằm bên trong D.

### Đọc màu theo legend

Nếu đang tô màu theo service, hai span cùng màu có thể chỉ là cùng service. Màu khác cũng không tự thể hiện lỗi.

Khi cần tìm error, dùng trạng thái và chi tiết error, không chỉ nhìn màu thanh. Độ sâu cũng không xếp hạng mức nghiêm trọng: một nhánh sâu có thể do nhiều wrapper, còn một nhánh nông vẫn có thể chứa một lời gọi rất chậm.

### Phân biệt với CPU profile

Trong trace view, chiều ngang thể hiện timeline của span. CPU profiling có thể dùng flame graph để biểu diễn mẫu CPU theo call stack, với ý nghĩa khác. [Tài liệu Profile Visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/)

Trước khi đọc “thanh này rộng”, xác định đang xem trace hay profile và đại lượng của trục ngang.

## 5. Dùng waterfall để đọc thứ tự và chồng lấn

Waterfall hiển thị mỗi span thành một dòng cùng khoảng thời gian và thông tin operation. Nó hữu ích khi cần tập trung vào một số span và so sánh thời điểm. [Tài liệu Trace View: Waterfall](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/#trace-visualizations)

Với trace mẫu:

| Giai đoạn | Span hiện diện | Cách đọc |
|---|---|---|
| 0–10 | A | Chưa có child span trong dữ liệu mẫu |
| 10–40 | A, B | Validation |
| 40–60 | A, C, D | Inventory và payment bắt đầu song song |
| 60–240 | A, C, D, E | Inventory chồng lấn với gateway call |
| 240–370 | A, D, E | Inventory đã xong, payment còn mở |
| 370–390 | A, D | Payment hoàn tất phần còn lại |
| 390–450 | A, F | Serialize phản hồi |
| 450–500 | A | Phần cuối chưa có child span |

Hai thanh chồng theo chiều ngang nghĩa là các khoảng span mở chồng lấn. Điều đó không chứng minh hai CPU core cùng thực thi liên tục trong khoảng đó. Một operation có thể đợi I/O trong khi operation khác hoạt động.

### Bắt đầu trước không có nghĩa kết thúc trước

C và D cùng bắt đầu ở 40 ms:

```text
C kết thúc: 240 ms
D kết thúc: 390 ms
```

D có thể quyết định thời điểm join hoàn tất trong hành vi đã cho. Nếu chỉ đọc thứ tự bắt đầu, dễ bỏ qua khác biệt này.

### Cùng duration nhưng khác tác động

Hai call tuần tự:

```text
X: 0–200 ms
Y: 200–400 ms
```

khác hai call song song:

```text
X: 0–200 ms
Y: 0–200 ms
```

Cả hai có tổng duration là 400 ms. Khoảng timeline được bao phủ là 400 ms ở trường hợp đầu và 200 ms ở trường hợp sau.

## 6. Không cộng mọi span thành độ trễ request

Tổng duration trong ví dụ:

```text
A + B + C + D + E + F
= 500 + 30 + 200 + 350 + 310 + 60
= 1450 ms
```

Request hoàn tất sau 500 ms.

Hai lý do tổng lớn hơn:

1. Span cha bao gồm thời gian span con.
2. Các nhánh song song chồng lấn.

Cả hai đều gây đếm trùng thời gian nếu cộng thẳng.

### Client span và server span

Một lời gọi sang service khác có thể xuất hiện cả span client và span server. Chúng đo hai góc của một lần giao tiếp, không phải hai khoản latency độc lập.

Hỏi:

```text
Client đo từ đâu tới đâu?
Server đo từ đâu tới đâu?
Các mốc chồng lấn thế nào?
Có phần kết nối, queue hoặc network chưa nằm trong server span không?
```

Không cộng client duration và server duration để gọi là tổng thời gian request.

### Root duration và end-to-end duration

Trong ví dụ đồng bộ, A bắt đầu sớm nhất và kết thúc muộn nhất, nên duration A bằng khoảng end-to-end của mẫu.

Không áp dụng mặc định cho mọi trace. Background operation có thể tiếp tục sau span khởi phát; dữ liệu quan sát cũng có thể thiếu một phần. Đối chiếu header, mốc thời gian và mô hình operation trước khi dùng một giá trị làm độ trễ người dùng.

## 7. Hiểu phần không có child span

Trong A:

```text
0–10 ms: 10 ms
450–500 ms: 50 ms
Tổng phần không được child trực tiếp bao phủ: 60 ms
```

Phép tính dùng **hợp các khoảng thời gian** của child.

Các child trực tiếp:

```text
B: [10, 40]
C: [40, 240]
D: [40, 390]
F: [390, 450]
```

Hợp là:

```text
[10, 450] → 440 ms
500 - 440 = 60 ms
```

C nằm trong phần đã được D bao phủ về thời gian nên không cộng thêm 200 ms vào hợp.

Cách tính sai:

```text
500 - (30 + 200 + 350 + 60) = -140 ms
```

Kết quả âm cho thấy đã trừ trùng phần chồng lấn.

### Phần còn lại chưa phải CPU time

60 ms có thể gồm công việc ứng dụng chưa có child span, chờ lock, scheduling, middleware, I/O chưa được instrument hoặc dữ liệu span thiếu.

Cần log, runtime metric, profiling hoặc instrumentation phù hợp để phân biệt.

### Exec Time của Datadog có quy tắc riêng

Datadog mô tả execution time theo phần span được coi là active và phân bổ thời gian chồng lấn khi child đồng thời. Không mặc định cột Exec Time bằng phép “duration trừ tổng child” tự viết. [Datadog Glossary: execution time](https://docs.datadoghq.com/glossary/#execution-time)

Phép tính 60 ms chỉ giải thích khoảng timeline của A chưa được child trực tiếp bao phủ. Nó không thay thế định nghĩa hoặc phép phân bổ của mọi cột trong giao diện.

## 8. Ưu tiên nhánh ảnh hưởng thời điểm hoàn tất

Trong ví dụ, ứng dụng đợi cả inventory và payment rồi mới serialize.

```text
Inventory kết thúc: 240 ms
Payment kết thúc: 390 ms
Join hoàn tất: 390 ms
```

Payment là nhánh cần xem trước nếu mục tiêu là giảm thời điểm kết thúc đoạn join.

### Giảm inventory chưa chắc giảm request duration

Giảm C từ 200 xuống 100 ms, start vẫn 40 ms:

```text
Inventory kết thúc mới: 140 ms
Payment vẫn kết thúc: 390 ms
```

Join vẫn chờ payment. Trong giả định không có tương tác khác, request chưa nhanh hơn.

Inventory nhanh hơn có thể giảm tài nguyên hoặc cải thiện trường hợp khác, nhưng không tự tạo mức giảm latency cho request này.

### Giảm gateway call trong mô hình

Nếu E giảm 100 ms và các phần khác giữ nguyên:

```text
D kết thúc ở 290 ms thay vì 390 ms
C vẫn kết thúc ở 240 ms
F bắt đầu ở 290 ms, kéo dài 60 ms
Phần cuối A vẫn 50 ms
A có thể kết thúc ở 400 ms
```

Mức giảm:

```text
500 - 400 = 100 ms
100 / 500 = 20%
```

Đây là mô hình giả định, không phải cam kết tối ưu. Thay đổi có thể làm lộ điểm nghẽn khác hoặc ảnh hưởng concurrency.

### Cây chưa thể hiện mọi điều kiện chờ

Hai span cùng parent chưa chứng minh parent phải chờ cả hai. Cần hiểu code, framework hoặc log.

Một tác vụ có thể được kích hoạt nhưng không tham gia điều kiện hoàn tất request. Trước khi nói nhánh nào quyết định latency, xác nhận logic await, join và operation completion.

## 9. Theo cây để xác định phạm vi điều tra

Trong D:

```text
D payment authorize: 40–390 ms
└── E HTTP gateway call: 60–370 ms
```

Có 20 ms trước E và 20 ms sau E.

Ghi nhận có cơ sở:

> Phần lớn duration của authorize chồng với lời gọi gateway đã được instrument.

Kết luận chưa đủ bằng chứng:

> Payment dùng CPU 350 ms.

Hoặc:

> Gateway server chắc chắn xử lý 310 ms.

E là client span. Nó có thể gồm thời gian ngoài xử lý server; cần dữ liệu phía gateway hoặc chi tiết client để tách tiếp.

### Đọc metadata đúng span

Khi chọn E, xem:

```text
Service và resource
Loại operation
Peer hoặc đích gọi nếu có
HTTP status hoặc error
Thông tin timeout
Retry attempt nếu có
Environment và version
```

Không suy từ tên “gateway” rằng phía đó đã được instrument đầy đủ. Có thể bạn chỉ thấy dependency từ phía client.

Resource là nhãn theo quy ước, không nhất thiết chứa mọi tham số request hoặc toàn query.

## 10. Đọc error cùng kết quả request

Error span cho biết một operation được ghi nhận lỗi. Nó không tự chứng minh request cuối cùng thất bại.

Ví dụ:

```text
checkout.process
├── payment attempt 1: timeout, error
├── payment attempt 2: thành công
└── serialize_response: thành công
```

Root có thể thành công sau retry nhưng người dùng vẫn chịu latency tăng.

| Câu hỏi | Bằng chứng |
|---|---|
| Operation nào lỗi? | Error và chi tiết span |
| Lỗi có được xử lý không? | Span sau, status root, log và code |
| Có retry không? | Attempt và thời gian |
| Lỗi làm latency tăng ra sao? | Timeline và phụ thuộc |
| Mẫu này phổ biến không? | Nhiều trace hoặc dữ liệu tổng hợp |

Không coi error đầu tiên trên màn hình là nguyên nhân đầu tiên về thời gian hoặc nhân quả.

### Hình dạng có thể gợi ý timeout

Nhiều client call lặp duration gần cùng ngưỡng có thể gợi ý timeout cấu hình. Đây là giả thuyết cần kiểm tra.

Đối chiếu duration nhiều attempt, error type/message, cấu hình timeout, log và trạng thái dependency. Một trace 1000 ms chưa đủ chứng minh timeout đặt 1 giây.

## 11. Nhiều span ngắn cũng có thể gây chậm

Ví dụ:

```text
20 database calls tuần tự
Mỗi call 15 ms
Tổng phần gọi tuần tự ≈ 300 ms
```

Nếu chỉ tìm span trên 100 ms, bạn sẽ bỏ qua mẫu này.

Kiểm tra:

- Call cùng resource hay khác nhau?
- Tuần tự hay song song?
- Số lượng tăng theo số item không?
- Có lặp cùng dữ liệu không?
- Có một call ban đầu rồi nhiều call phụ thuộc không?

Query giống nhau chưa tự chứng minh N+1, nhưng là hướng điều tra hợp lý khi đối chiếu code và đầu vào.

### Dùng Span List để chọn nhóm

Span List giúp nhóm resource và đọc số lượng, duration cùng các giá trị thời gian. Nó hữu ích khi trace có quá nhiều span để đọc từng thanh. [Tài liệu Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/)

Chọn nhóm đáng quan tâm rồi quay lại waterfall để hiểu thứ tự và chồng lấn.

Nhiều span nhất không đồng nghĩa ảnh hưởng latency lớn nhất. Một nhóm nhiều thao tác ngắn chạy song song khác một nhóm tuần tự.

## 12. Khoảng trống và span thiếu

Trace không có database span chưa chứng minh ứng dụng không gọi database.

Các khả năng:

| Khả năng | Hướng kiểm tra |
|---|---|
| Thư viện hoặc version chưa instrument | Compatibility và integration |
| SDK nạp sai thời điểm | Entrypoint và startup |
| Context không qua task/queue | Propagation |
| Thành phần không gửi hoặc không được giữ | Lỗi gửi và chính sách dữ liệu |
| Giao diện đang lọc | Query và trạng thái hiển thị |
| Operation thuộc trace khác | Context hoặc span links |

Bắt đầu bằng việc xác nhận operation đã xảy ra qua code path hoặc log, rồi kiểm tra lớp instrumentation tương ứng.

### Quan hệ thời gian bất thường

Mốc không khớp kỳ vọng có thể liên quan tác vụ async, context sai, đồng hồ host, span start/finish sai hoặc dữ liệu thiếu.

Không sửa duration bằng tay để cây trông hợp lý. Xác nhận instrumentation và mô hình thực thi trước.

### Span links khác child thông thường

Queue hoặc batch có thể dùng links cho quan hệ ngoài cây cha-con. Datadog hỗ trợ links trong cùng trace hoặc giữa các trace. [Tài liệu Span Links](https://docs.datadoghq.com/tracing/trace_collection/span_links/)

Nếu consumer ở trace khác theo thiết kế, xem link và ID liên quan thay vì kết luận consumer đã biến mất.

## 13. So sánh trace phù hợp

Giữ hoặc ghi rõ:

```text
Service và endpoint
Environment
Version
Loại request và đặc điểm đầu vào
Kết quả thành công/lỗi
Region hoặc instance khi liên quan
Giai đoạn tải
```

Bảng giả định độc lập để học cách so sánh:

| Thành phần | Trace nền | Trace chậm | Câu hỏi |
|---|---:|---:|---|
| Root | 200 ms | 500 ms | Phần tăng nằm ở đâu? |
| Số gateway call | 1 | 1 | Không tăng attempt trong mẫu |
| Gateway client call | 80 ms | 310 ms | Vì sao call kéo dài? |
| Số database call | 2 | 2 | Xem duration từng call |
| Serialize | 50 ms | 60 ms | Có tăng nhưng chưa giải thích toàn bộ |
| Error | Không | Không | Chậm không nhất thiết có error |

Không yêu cầu các duration cộng thành root. Trace chậm cùng shape nhưng dependency rộng hơn gợi ý khác trace có thêm 50 query.

### Không cộng percentile của các span

p95 của database, payment và serialize có thể thuộc các request khác nhau. Cộng chúng không tạo p95 của tổng request.

Đọc trace để hiểu quan hệ thời gian; dùng tổng hợp phù hợp để đánh giá phân bố và mức phổ biến.

Một hình flame graph giải thích một mẫu, không thay thế thống kê toàn service.

## 14. Quy trình đọc một trace

1. Xác nhận service, resource, env, version và thời gian.
2. Đọc kết quả request và dấu hiệu thiếu dữ liệu.
3. Nhìn shape tổng quan, nhánh dài và nhóm lặp.
4. Chọn nhánh cần giải thích thay vì chỉ chọn root.
5. Dùng waterfall đọc start/end, tuần tự và chồng lấn.
6. Theo parent-child để xác nhận cấu trúc.
7. Mở metadata và error của span liên quan.
8. Đối chiếu logs và runtime trong phạm vi phù hợp.
9. So với các trace khác.
10. Viết giả thuyết và bước xác minh tiếp.

Ghi nhận cho trace mẫu:

> Request checkout hoàn tất trong 500 ms. Inventory và payment chồng lấn; ứng dụng chờ cả hai trước serialize. Payment kết thúc muộn hơn. Trong payment, gateway client span kéo dài 310 ms trên tổng 350 ms. Cần log và dữ liệu phía dependency để giải thích phần chờ.

Nhận định này chọn hướng điều tra, không gán nguyên nhân cho hệ thống ngoài chỉ bằng tên thanh.

Một nhận định thiếu căn cứ:

> Payment tốn 350 ms CPU nên cần tăng CPU.

Trace mẫu chưa đo CPU. Cần dữ liệu tài nguyên và workload trước khi chọn giải pháp đó.

## 15. Bài thực hành trên trace mẫu

### A — Tổng duration

Tại sao tổng sáu span là 1450 ms nhưng request là 500 ms?

Vì cha-con và các nhánh song song làm thời gian được đếm lại. Các duration không tạo thành những phần không chồng lấn.

### B — Phần A chưa được child trực tiếp bao phủ

```text
Hợp child: [10, 450] = 440 ms
Phần còn lại: 500 - 440 = 60 ms
```

Chưa được gán 60 ms cho CPU hay nguyên nhân cụ thể.

### C — Tối ưu inventory

Giảm C 100 ms có tự làm request giảm 100 ms không?

Không theo hành vi đã cho: payment vẫn kết thúc ở 390 ms và join vẫn chờ nó.

### D — Gateway call

E là client span 310 ms. Có thể nói gateway server xử lý đúng 310 ms không?

Chưa. Client span có thể bao cả thời gian ngoài server processing.

### E — Error được xử lý

Attempt đầu lỗi, attempt sau thành công, root trả thành công. Cần xem gì?

Nguyên nhân attempt lỗi, cách retry và tác động latency. Root thành công không làm error trước đó mất ý nghĩa.

### F — Nhiều call nhỏ

Hai trace cùng có 30 call 10 ms; một trace tuần tự, một trace chồng lấn gần toàn bộ. Vì sao tác động khác?

Thời gian tuần tự cộng dồn, còn song song chồng lấn. Cần mốc start/end và điều kiện chờ để xác định thời điểm hoàn tất.

## 16. Tự kiểm tra và bàn giao

1. Trục ngang trace flame graph khác CPU profile ra sao?
2. Màu span đang thể hiện service hay error?
3. Parent ID cho biết gì mà thứ tự dòng không cho biết?
4. Vì sao root rộng nhất chưa phải hướng tối ưu tốt nhất?
5. Tại sao không cộng client và server duration?
6. Khi child song song, cần dùng hợp khoảng thế nào?
7. Exec Time khác phép trừ child đơn giản ra sao?
8. Vì sao khoảng không có child chưa phải CPU time?
9. Cần logic gì để nói nhánh nào quyết định latency?
10. Khi nào error không đồng nghĩa request thất bại?
11. Thiếu database span chứng minh được gì?
12. Span links có thể nối workflow qua nhiều trace thế nào?

Hồ sơ điều tra nên có:

```text
Trace ID hoặc permalink
Service, resource, env, version
Thời điểm và khoảng thời gian
Operation được xem
Các start/end/duration quan trọng
Quan hệ tuần tự, song song hoặc async
Error và số lần lặp
Giả thuyết
Bằng chứng còn thiếu
Bước xác minh tiếp
```

Bạn đã nắm được chủ đề khi có thể đọc trace theo cấu trúc và timeline, giải thích thời gian chồng lấn và chọn hướng điều tra mà không biến duration thành kết luận nguyên nhân thiếu bằng chứng.