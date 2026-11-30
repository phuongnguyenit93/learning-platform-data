# Trace metrics, span-based metrics và ảnh hưởng của lấy mẫu

Một trang service báo 10.000 request trong một khoảng, còn tìm traces chỉ thấy một phần nhỏ. Sau khi giảm ingestion sampling, một custom metric tạo từ spans giảm rõ trong khi request rate của service vẫn gần mức cũ. Hai hiện tượng này có thể phù hợp với thiết kế vì những số liệu được tạo từ các tập dữ liệu khác nhau.

Trong Datadog APM, cần phân biệt **trace metrics chuẩn của luồng APM được hỗ trợ**, **span-based metrics được cấu hình từ spans đã ingest**, và **phép đếm trực tiếp tập spans đang tìm kiếm**. Chúng không tự có cùng mẫu số hoặc cùng quan hệ với sampling.

Bài học giải thích điểm tạo metrics, phạm vi dữ liệu và cách đối chiếu. Thông tin cụ thể cần được kiểm tra theo tracer, Agent, đường OpenTelemetry nếu có, cùng phiên bản sản phẩm đang dùng. Không dùng nhãn “APM metric” như một bảo đảm rằng mọi nguồn đều có độ bao phủ giống nhau.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt nguồn của trace metrics, span-based metrics và số đếm trong search.
- Giải thích vì sao giảm trace ingestion có thể không làm trace metrics chuẩn giảm tương ứng.
- Nhận diện trường hợp sampling xảy ra trước điểm tạo thống kê và làm thay đổi độ bao phủ.
- Đọc đúng đơn vị hit, error, span count và duration.
- Phân biệt ingestion sampling với indexed retention.
- Đánh giá sai lệch, lượng mẫu nhỏ và giới hạn của phép nhân ngược theo tỷ lệ.
- Thiết kế metrics từ spans có tag hữu hạn và kiểm tra bằng workload biết trước.

Bạn nên hiểu một request có thể tạo nhiều span và trace được giữ là một tập có chính sách, không mặc định toàn bộ hoạt động ứng dụng.

## 2. Bắt đầu từ câu hỏi: metric được tạo ở đâu?

Một sơ đồ khái niệm:

```mermaid
flowchart TD
    A[Thao tác ứng dụng được instrument] --> B[Thu thập thông tin span và thống kê theo luồng APM]
    B --> C[Trace metrics chuẩn theo cơ chế hỗ trợ]
    B --> D[Quyết định xuất / ingestion sampling]
    D --> E[Spans được ingest vào Datadog]
    E --> F[Span-based metrics theo query đã cấu hình]
    E --> G[Chọn spans để index]
    G --> H[Tìm kiếm tập index còn được giữ]
```

Sơ đồ minh họa việc các thống kê có thể có nhánh riêng trước quyết định giữ raw trace. Nó không khẳng định mọi SDK hoặc collector thực hiện đúng topology này.

### Quy tắc đọc ảnh hưởng sampling

```text
Sampling xảy ra trước điểm tạo metric
→ metric có thể chỉ nhận phần dữ liệu sau sampling,
  trừ khi có cơ chế thống kê hoặc hiệu chỉnh được thiết kế rõ.

Sampling hoặc retention xảy ra sau điểm tạo metric
→ không tự làm phép tạo metric trước đó mất đầu vào.
```

Muốn biết con số có đại diện toàn bộ hoạt động không, phải xác định điểm đó thay vì chỉ nhìn tên metric.

## 3. Trace metrics chuẩn trong luồng Datadog APM

Trace metrics chuẩn là những thống kê APM phục vụ lưu lượng, lỗi và thời lượng của các thao tác thuộc phạm vi được hệ thống đo. Bạn có thể gặp tên theo dạng:

```text
trace.<operation>.hits
trace.<operation>.errors
trace.<operation>.duration
```

`<operation>` là phần mô tả hình dạng tên; tên thực tế do instrumentation cùng cơ chế đặt tên quyết định. Không nhập nguyên placeholder vào query.

Trong những luồng Datadog tracer/Agent hỗ trợ tạo thống kê tương ứng, trace metrics được thiết kế để phản ánh toàn bộ lưu lượng được instrument thuộc phạm vi đó, thay vì chỉ đếm những traces còn được giữ để xem. Cơ chế có thể tính hoặc chuyển thống kê riêng để việc giảm ingestion sampling tương thích không tự làm request metrics giảm cùng tỷ lệ.

### “Toàn bộ” phải có đối tượng

Cần đọc là lưu lượng được instrument và thuộc loại thao tác được thống kê, không phải mọi gói mạng, người dùng hoặc giao dịch nghiệp vụ ngoài phạm vi đó.

Một thao tác chưa được instrument không tự có trace metrics. Một job không đi qua operation đang chọn cũng không được biến thành HTTP request chỉ vì service có tên giống nhau.

### Không phải mọi span đều tự có cùng bộ metric chuẩn

Việc tạo thống kê có thể liên quan những span cấp service hoặc các span được đánh dấu đo theo cơ chế tracer. Một span nội bộ tùy chỉnh không nên được mặc định có toàn bộ hit/error/duration chuẩn giống request đầu vào.

Kiểm tra operation, loại span, những cờ hoặc cấu hình đo được hỗ trợ và tên metric thực tế. Không bật đo mọi span chỉ để có thêm tên metric mà chưa đánh giá cardinality cùng nhu cầu.

## 4. Tại sao trace search ít hơn request metric?

Giả sử trong năm phút có 10.000 request được instrument đúng. Luồng thống kê APM chuẩn đã được xác nhận bao phủ tập đó. Trace ingestion giữ một phần để điều tra và retention tiếp tục chọn một phần cho tìm lịch sử.

Có thể có:

```text
Trace metric hits: 10.000 request theo cửa sổ cùng cách biểu diễn count.
Spans ingest để quan sát: một phần tập span được tạo.
Spans index để tìm lịch sử: một phần trong tập đã ingest.
```

Không có mâu thuẫn chỉ vì ba con số khác nhau.

Trace metrics trả lời câu hỏi định lượng về hoạt động trong phạm vi thống kê. Trace search giúp mở dữ liệu của những thao tác hoặc lần thực thi thực sự còn sẵn.

### Không so số dòng với một tổng khác đơn vị

Danh sách search có thể hiển thị spans hoặc traces, có giới hạn kết quả hoặc cách nhóm. Một request lại có nhiều spans.

Trước khi đối chiếu, ghi rõ:

- Một hit trong metric đại diện operation nào?
- Một dòng search đại diện cho gì?
- Khoảng thời gian và filter có giống nhau không?
- Có đang đọc rate mỗi giây hay count trong cửa sổ không?
- Tập search là live hay index?

Không lấy số dòng đang thấy chia cho hits để gọi đó là sampling rate chính xác nếu các điều kiện trên chưa được xác nhận.

## 5. Span-based metrics được tạo từ tập đã ingest

Span-based metrics là custom metrics được cấu hình từ query cùng những thuộc tính của spans đã vào ingestion theo khả năng sản phẩm. Chúng có thể phục vụ những câu hỏi vượt phạm vi bộ trace metrics chuẩn.

Ví dụ nhu cầu:

```text
Đếm những span xác nhận thanh toán thuộc một loại kết quả hữu hạn.

Theo dõi phân bố một thuộc tính số trên operation được chọn.

Phân nhóm một thao tác nội bộ theo kênh web, mobile hoặc partner.
```

Chọn đúng kiểu count hoặc phân bố số theo khả năng cấu hình. Không ép một ID thành đại lượng đo chỉ vì field chứa chữ số.

### Tập đầu vào không phải chỉ indexed spans

Trong mô hình span-based metrics từ ingested spans, dữ liệu được tạo từ tập spans ingest phù hợp, không chỉ những spans được retention filter chọn index.

Vì vậy, giảm retention sau ingestion không tự làm metric này giảm nếu mọi yếu tố đầu vào còn như cũ.

Nhưng nếu giảm lượng spans tới ingestion, số đầu vào để tạo metric có thể giảm. Không suy cơ chế thống kê đầy đủ của trace metrics chuẩn sẽ tự áp dụng cho mọi custom metric tạo từ span.

### Một trace có nhiều span phù hợp

Nếu query chọn cả ba attempts thanh toán, count đo ba thao tác, không tự là một đơn hàng thất bại hay một request đầu vào lỗi.

Hợp đồng metric phải ghi rõ đơn vị: span, attempt, batch hoặc thao tác logic đã được instrument.

## 6. Bảng so sánh ba nguồn số liệu

| Nguồn | Tập dữ liệu cần hiểu | Ảnh hưởng điển hình của ingestion sampling | Ảnh hưởng của retention index phía sau |
| --- | --- | --- | --- |
| Trace metrics chuẩn trong luồng hỗ trợ | Thống kê hoạt động được instrument theo phạm vi APM | Có thể được bảo toàn qua cơ chế thống kê tương thích; cần xác nhận đường dùng | Không tự phụ thuộc số raw spans được index |
| Span-based metric từ ingested spans | Những spans ingest khớp query, field và rule | Có thể giảm đầu vào hoặc đổi thành phần tập | Không tự chỉ tính phần đã index |
| Đếm hoặc tổng hợp search trên indexed spans | Tập spans được giữ, còn thời gian lưu và người dùng được xem | Đầu vào đã chịu những quyết định trước đó | Phụ thuộc trực tiếp tập được index và truy vấn |

Bảng là hướng đọc, không cho phép bỏ qua cấu hình thật. Những đường SDK, Agent và collector khác nhau có thể làm một metric không còn thuộc giả định cột đầu.

Khi báo kết quả, nêu loại nguồn thay vì chỉ gọi chung là “số APM”.

## 7. Sampling ở OpenTelemetry SDK có thể xảy ra quá sớm

Một OpenTelemetry SDK có thể quyết định không ghi hoặc không xuất một phần span trước khi collector hoặc Agent có cơ hội tạo thống kê từ chúng.

Nếu không có một nhánh thống kê khác được thiết kế và hỗ trợ để bao phủ phần đó, bộ thu nhận phía sau chỉ biết dữ liệu nó nhận được.

```text
Thao tác thật
→ SDK chọn một phần
→ collector chỉ nhận phần được chọn
→ thống kê tạo tại đây không tự thấy phần chưa từng đến.
```

Không áp câu “trace metrics tính trên toàn bộ lưu lượng” một cách vô điều kiện cho mọi đường có dữ liệu đi tới Datadog.

### Cần xác nhận pipeline cụ thể

Ghi:

- SDK, sampler và phiên bản.
- Agent hoặc collector nhận dữ liệu ở đâu.
- Thành phần nào tạo metrics hoặc thống kê.
- Sampling xảy ra trước hay sau thành phần đó.
- Có nhánh thống kê riêng hay cơ chế điều chỉnh nào được hỗ trợ không?
- Dữ liệu được biểu diễn trong Datadog bằng tên và kiểu nào?

Không dùng biến sampling của Datadog tracer để kỳ vọng một SDK khác tự đổi. Cũng không mặc định một connector thống kê giữ toàn bộ thông tin mà nó chưa nhận.

## 8. Những giới hạn khác cũng làm thay đổi độ bao phủ

Ngay trong một luồng có thống kê tương thích, cần kiểm tra các lỗi ngoài quyết định sampling:

- Tracer chưa được nạp ở một số instance.
- Integration chưa bao phủ route hoặc thao tác.
- Agent hoặc exporter không nhận được dữ liệu thống kê.
- Queue, cap hoặc tài nguyên gây drop ngoài dự kiến.
- Service, env hoặc operation bị đổi tên.
- Bộ lọc bỏ một nhóm nguồn.
- Timestamp hoặc đơn vị không đúng.

Không dùng việc metrics chuẩn không phụ thuộc retention để suy rằng chúng không thể bị lỗi thu thập.

### Sampling có chủ đích khác mất dữ liệu do quá tải

Một sampler theo thiết kế có phạm vi cùng cơ chế được hiểu. Drop do quá tải có thể tập trung vào burst, nguồn lớn hoặc thời điểm nhất định, tạo sai lệch khó biết.

Nếu ingestion giảm sau khi queue đầy, không được gọi đó là một lần tối ưu sampling thành công mà chưa kiểm tra độ bao phủ metrics và dữ liệu điều tra.

## 9. Một ví dụ trước và sau thay tỷ lệ

Giả định để tính tay:

- Cùng cửa sổ có 10.000 request đầu vào đã được instrument.
- Mỗi request tạo đúng một server span thuộc operation đang xét.
- Luồng trace metrics chuẩn đã xác nhận bao phủ toàn bộ 10.000.
- Ingestion sampling là lựa chọn đồng đều theo request trong mô hình bài toán.
- Custom span-based count chỉ đếm server spans đó sau ingestion.
- Không có giới hạn hoặc mất dữ liệu khác.

| Tỷ lệ ingest giả định | Hits chuẩn kỳ vọng theo phạm vi đã xác nhận | Đầu vào span-based count kỳ vọng |
| --- | --- | --- |
| 20% | 10.000 | Khoảng 2.000 |
| 5% | 10.000 | Khoảng 500 |

Nếu giữ raw spans để index còn giảm thêm, nó có thể làm tập search lịch sử nhỏ hơn nữa mà không tự thay hai nhánh metrics đã được tạo trước đó.

### Cần đọc kiểu và cửa sổ

10.000 là count trong cửa sổ giả định. Trên biểu đồ rate, giá trị sẽ được biểu diễn theo đơn vị thời gian phù hợp, không nhất thiết hiện nguyên số này tại mỗi điểm.

Các lượng 2.000 và 500 là kỳ vọng dưới mô hình chọn mẫu, không phải bảo đảm mỗi lần thử đúng từng con số.

Ví dụ không khẳng định mọi request luôn tạo một span hoặc mọi custom metric có cùng đơn vị tính mức sử dụng.

## 10. Có thể nhân ngược theo tỷ lệ không?

Trong một mô hình thống kê đơn giản, nếu mỗi sự kiện của tập được quan tâm được chọn độc lập với xác suất biết trước `p > 0`, có thể dùng:

```text
Ước lượng số sự kiện = số mẫu đã chọn / p.
```

Ví dụ 500 mẫu với `p=0,05` cho ước lượng 10.000. Đây là một ước lượng với giả định, không phải sổ ghi đầy đủ.

### Khi không được áp máy móc

- Có nhiều rule với xác suất khác nhau.
- Có cap làm tỷ lệ hiệu dụng thay đổi theo tải.
- Sampling ưu tiên lỗi hoặc độ trễ.
- Có single-span sampling bổ sung.
- Một request tạo số span khác nhau.
- Mất dữ liệu không ngẫu nhiên do queue hoặc mạng.
- Query chỉ xem tập index hoặc top nhóm.

Không mặc định custom span-based metric đã tự nhân ngược bằng một tỷ lệ bạn nhớ từ cấu hình. Nếu một sản phẩm có cơ chế hiệu chỉnh hoặc trọng số cụ thể, phải xác nhận hợp đồng đó.

### Tỷ lệ mục tiêu khác xác suất hiệu dụng đã biết

Một rule đặt 20% không chứng minh từng span trong một tập hỗn hợp có xác suất 0,2. Remote decision, điều kiện khớp, giới hạn và nhiều nguồn có thể thay mô hình.

Đo cùng hiểu điểm quyết định trước khi dùng một con số làm hệ số.

## 11. Khi nào tỷ lệ lỗi có thể gần giữ nguyên trong mẫu?

Nếu mẫu chọn đồng đều, độc lập với lỗi và có đủ quan sát, tỷ lệ lỗi trong mẫu có thể là một ước lượng hữu ích của tỷ lệ thật theo những giả định đó.

Không có nghĩa phép chia chắc chắn giữ nguyên trên mọi khoảng nhỏ.

Giả sử có 1.000 request, trong đó 10 lỗi. Với mô hình độc lập `p=0,05`, kỳ vọng có khoảng 50 request và 0,5 request lỗi trong mẫu.

Xác suất không chọn được lỗi nào trong 10 lỗi:

```text
(1 - 0,05)^10 ≈ 0,599.
```

Khoảng 59,9% theo mô hình minh họa. Một tập mẫu có 0 lỗi không tự chứng minh dịch vụ không có lỗi.

### Chọn ưu tiên lỗi làm tỷ lệ thay đổi hẳn

Nếu giữ mọi lỗi nhưng chỉ một phần thành công, tập đó có giá trị tìm lỗi nhưng thiên lệch để tính error rate toàn request.

Không dùng số error spans riêng bổ sung chia cho số server spans đại diện khác để tạo một tỷ lệ mà hai phần không có cùng hợp đồng.

Tỷ lệ cần tử và mẫu cùng đơn vị công việc, cùng phạm vi thời gian và độ bao phủ.

## 12. Duration không được nhân như count

Một span đo 200 ms trong mẫu vẫn là một thao tác đo 200 ms. Với `p=0,1`, nhân duration thành 2.000 ms không khôi phục “thời gian thật” của thao tác.

Sampling giảm số quan sát, không làm mỗi request chạy nhanh hơn theo tỷ lệ.

Những câu hỏi cần tách:

```text
Độ trễ của một thao tác cụ thể.
Trung bình độ trễ của tập quan sát.
Tổng thời lượng của những thao tác trong một phạm vi.
Phân vị của phân bố toàn request.
```

Với mẫu đại diện, trung bình hoặc phân vị có thể được ước lượng nhưng có bất định và yêu cầu dữ liệu phù hợp. Với mẫu chỉ gồm request chậm, chúng mô tả tập chậm được giữ, không tự là toàn service.

### Không trung bình phân vị nhóm

Avg P95 của từng service, instance hoặc bucket không tự là P95 của tập request hợp nhất. Cần dữ liệu phân bố cùng phép tổng hợp hỗ trợ.

Một span-based distribution từ một thuộc tính số giúp phân tích phân bố của tập spans ingest khớp điều kiện. Nó không tự khôi phục các quan sát trước ingestion đã không tới.

## 13. Chọn hit/error/duration đúng loại span

Một request checkout có thể tạo:

```text
Một HTTP server span checkout.
Hai HTTP client attempts tới payment.
Một HTTP server span payment cho mỗi attempt được xử lý.
Nhiều database spans bên trong.
```

Nếu query span-based metric chọn mọi span có `service:checkout-api`, count có thể gồm cả thao tác nội bộ và client theo mô hình naming, không chỉ server request đầu vào.

Ghi rõ:

- Operation hoặc loại span cần chọn.
- Resource logic nếu cần.
- Service cùng environment.
- Field phân loại kết quả.
- Một span đại diện cho attempt, request hay batch.

### Lỗi span con khác lỗi request cha

Attempt đầu thất bại, attempt sau thành công có thể tạo error ở một span nhưng request cha vẫn thành công. Cả hai số đều có giá trị nếu được đặt tên đúng.

Không gọi metric `failed_orders` nếu nó thực chất đếm attempts HTTP lỗi mà chưa xác nhận kết quả logic của đơn hàng.

## 14. Giữ theo service có thể làm thành phần tập thay đổi

Giả sử request đi qua A→B→C. Trace-level decision có thể được truyền từ entry point theo cơ chế hỗ trợ, trong khi một số span ở C được giữ riêng khi trace-level không chọn.

Một span-based metric của C có thể nhận:

```text
Spans từ trace-level phần được giữ.
Cộng phần spans bổ sung khớp single-span rule.
```

Đây không còn là một tập mà bạn có thể nhân ngược bằng duy nhất tỷ lệ trace-level mà bỏ qua phần bổ sung.

Tương tự, một cap theo tiến trình và số replica thay đổi có thể làm lượng ingest theo service đổi dù request tổng gần như không đổi.

Xác định những nguồn và quyết định thật sự đóng góp cho metric trước khi so giữa dịch vụ hoặc version.

## 15. Retention thay đổi nhưng metrics đã sinh có thể còn

Một span có thể ra khỏi cửa sổ live hoặc không được index trong thời gian dài, trong khi metric đã tạo từ nó vẫn thuộc vòng đời metrics tương ứng.

Do đó có thể:

```text
Có điểm metric cho thời gian cũ.
Không còn mở được từng span đã đóng góp.
```

Điều đó không tự là lỗi correlation. Dữ liệu tổng hợp không chứa đủ payload để dựng lại từng request.

### Định nghĩa metric mới không tự tạo lịch sử

Khi cấu hình span-based metric mới, kiểm tra thời điểm bắt đầu và khả năng lịch sử mà sản phẩm hỗ trợ. Không mặc định mọi spans cũ đã từng index sẽ được quét lại để tạo dữ liệu metric từ đầu.

Sửa query metric hôm nay cũng không tự diễn giải lại mọi điểm cũ theo hợp đồng mới.

Ghi mốc để phân biệt dữ liệu trước và sau thay đổi.

## 16. Thiết kế span-based metric có hợp đồng rõ

Một ví dụ nhu cầu:

```text
Đếm attempts xác nhận thanh toán đã ingest,
chọn đúng operation payment.confirm,
phân nhóm theo env, service và result.category hữu hạn.
```

Tên có thể phản ánh rõ đây là tập thao tác quan sát, chẳng hạn một namespace nội bộ dành cho metrics tạo từ spans. Không đặt tên hứa đầy đủ mọi giao dịch nếu nguồn chưa có đảm bảo đó.

Với metric số:

```text
Thuộc tính: duration_ms hoặc một đại lượng số đã xác nhận.
Đơn vị: ms.
Tập span: cùng thao tác và ranh giới.
Loại kết quả: phân bố hoặc phép tổng hợp được hỗ trợ.
```

Không dùng request ID, user ID hoặc URL đầy đủ làm chiều mặc định. Những field đó có thể có ích trong trace nhưng tạo số tổ hợp rất lớn khi dùng để sinh metrics.

### Chuẩn hóa resource có ích cho cả phạm vi query

`GET /orders/{order_id}` giúp chọn loại công việc. Nếu mỗi ID là một resource mới, metric hoặc group có thể bị chia vụn và những filter theo tên dự kiến không khớp.

Chuẩn hóa ở đúng cơ chế hỗ trợ và kiểm tra record/span cuối, không chỉ tên được dựng trong mã.

## 17. Quy trình kiểm chứng sampling ảnh hưởng metric nào

### Bước 1: xác định đường thật

Ghi tracer/SDK, Agent/collector, nơi tạo thống kê và những quyết định sampling. Vẽ retention sau ingestion riêng.

### Bước 2: chọn workload lab biết đơn vị

Ví dụ một route tạo một server span và một số child spans cố định theo mô hình đã được kiểm tra. Ghi số request thật từ nguồn phù hợp, không dùng chính tập trace đã chọn làm nguồn sự thật duy nhất.

### Bước 3: ghi baseline

Xem trace metrics chuẩn, span-based metric cùng số liệu ingest theo cùng env/time/operation. Kiểm tra lỗi pipeline không đang tăng.

### Bước 4: đổi một yếu tố

Chỉ thay một chính sách ingestion sampling trong phạm vi được giao. Xác nhận cấu hình có hiệu lực và những instance liên quan đã nhận.

### Bước 5: đối chiếu đúng kỳ vọng

Nếu luồng trace metrics đã được xác nhận có thống kê đầy đủ tương thích, nó nên tiếp tục phản ánh workload theo hợp đồng. Span-based count có thể thay theo phần ingest.

Nếu cả hai giảm, kiểm tra workload, vị trí sampling và nhánh thống kê trước khi nói sản phẩm hỏng. Nếu custom metric không giảm, kiểm tra có nguồn bổ sung, rule không khớp hoặc một giả định khác sai không.

### Bước 6: kiểm retention riêng

Thay đổi retention ở một phép thử riêng nếu thuộc phạm vi. Kỳ vọng khác giữa tập search index và metrics tạo trước retention cần được ghi rõ.

Không cùng lúc thay sampling, instrumentation và resource naming nếu điều đó làm bạn không biết yếu tố nào tạo khác biệt.

## 18. Những biến số cần giữ khi so trước và sau

| Nhóm | Cần xác nhận |
| --- | --- |
| Workload | Request/job cùng loại và lượng đại diện |
| Nguồn | Số instance, version, những entry point |
| Instrumentation | Operation và số span mỗi công việc |
| Sampling | Rule, remote decision, cap, single-span policy nếu có |
| Pipeline | Lỗi export, Agent, queue và đường chuyển tiếp |
| Metrics | Loại, đơn vị, query, group cùng rollup |
| Search | Live hay index, thời gian, quyền và giới hạn |
| Thời gian | Timestamp, bucket đủ hay đang mở, dữ liệu tới muộn |

Một count giảm ở bucket cuối chưa đầy không đủ chứng minh ảnh hưởng sampling. Một rate từ cửa sổ khác cũng không so trực tiếp với tổng request chưa được quy đổi.

Ghi giả định và phần chưa đo được. Không yêu cầu mọi kết quả phải khớp tuyệt đối một công thức khi còn ranh giới thời gian hoặc chọn mẫu chưa tương đương.

## 19. Bảng khoanh vùng khác biệt số liệu

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Hits chuẩn cao hơn trace search | Phạm vi thống kê so với tập spans được giữ, giới hạn search và đơn vị |
| Span-based count giảm sau ingestion rate giảm | Đầu vào metric từ ingested spans, số workload và những rule khác |
| Span-based metric không đổi khi giảm index retention | Metric được tạo trước quyết định index, cần xác nhận đường thật |
| Trace metrics giảm sau SDK head sampling | Sampling trước nơi tạo thống kê, nguồn SDK/collector và nhánh thống kê riêng |
| Error rate từ search cao hơn service metric | Tập được giữ ưu tiên lỗi hoặc khác loại span |
| Duration rất lớn sau nhân theo tỷ lệ | Nhầm phép hiệu chỉnh count với giá trị thời lượng |
| Số metric tăng nhanh | Tag động, resource không chuẩn hóa hoặc metrics mới sinh |
| Có metric cũ nhưng không mở span được | Vòng đời aggregate khác raw/indexed data |
| Mức sử dụng giảm cùng queue drop tăng | Mất dữ liệu ngoài dự kiến, không chỉ tối ưu có chủ đích |

Mỗi dòng là hướng kiểm tra. Cần bằng chứng theo pipeline cùng phiên bản trước khi xác nhận nguyên nhân.

## 20. Chi phí và quyền dữ liệu

Trace metrics chuẩn và custom span-based metrics có cơ chế dữ liệu cùng mức sử dụng riêng theo sản phẩm. Không xem mọi metric xuất phát từ APM là cùng một loại tài nguyên tính phí.

Những yếu tố cần đánh giá:

```text
Lượng traces hoặc spans ingest.
Phần được index.
Metric mới được tạo và loại metric.
Số tổ hợp tag hoặc chiều.
Phân vị hoặc những cấu hình số liệu được bật.
Tài nguyên tracer, Agent và pipeline liên quan.
```

Không đưa giá hoặc công thức hóa đơn từ một tổ chức khác vào quyết định. Dùng dữ liệu sử dụng cùng điều khoản hiện hành của organization.

Một thuộc tính span nhạy cảm vẫn cần được bảo vệ dù chỉ dùng để tạo số liệu. Không gửi token hoặc dữ liệu cá nhân chỉ để lấy một nhóm thống kê. Metric đầu ra dạng số không có nghĩa dữ liệu nguồn chưa từng được xử lý.

## 21. Mẫu hợp đồng nguồn thống kê

```text
Câu hỏi vận hành:
Metric / kiểu / đơn vị:

Loại: trace metric chuẩn / span-based metric / tổng hợp search
SDK/tracer và phiên bản:
Agent hoặc collector:
Điểm tạo metric:
Một hit hoặc một quan sát đại diện cho:
Operation / service / env / resource:

Sampling trước điểm tạo:
Nhánh thống kê đầy đủ nếu có và bằng chứng:
Single-span sampling hoặc giới hạn khác:
Retention sau điểm tạo:
Độ bao phủ còn thiếu:

Query, group và rollup:
Workload kiểm chứng cùng thời gian UTC:
Kết quả trước và sau:
Giới hạn thống kê hoặc ước lượng:
Tag và mức sử dụng:
Mốc thay đổi cùng người phụ trách:
```

Mẫu là ghi chú kiểm chứng, không phải schema cấu hình Datadog. Không điền credential hoặc payload thật không cần thiết.

## 22. Bài tập thực hành tư duy

Một dịch vụ nhận 10.000 request, mỗi request có một server span và nhiều child spans. Trace metrics chuẩn trong luồng đã được xác nhận bao phủ server requests. Ingestion sampling giảm từ 20% xuống 5%. Một custom metric đếm server spans ingest giảm, còn người vận hành tính error rate từ tập index ưu tiên lỗi và dùng giá trị đó làm tỷ lệ toàn service.

Hãy trả lời:

1. Hits chuẩn và đầu vào custom metric có kỳ vọng khác nhau ra sao?
2. Vì sao không đếm mọi child spans như request đầu vào?
3. Giảm retention index có làm nhánh span-based metrics từ ingest tự mất đầu vào không?
4. Error rate tính từ tập ưu tiên lỗi có thể bị lệch như thế nào?
5. Nếu một OpenTelemetry SDK lấy mẫu trước collector tạo thống kê, cần xác nhận lại giả định nào?
6. Khi nào phép count chia cho `p` chỉ là ước lượng và khi nào không có đủ cơ sở áp dụng?
7. Vì sao không nhân duration từng span với `1/p`?
8. Những yếu tố nào cần giữ tương đương trong phép thử trước và sau?

Bài làm đạt yêu cầu khi xác định đúng điểm tạo số liệu, đơn vị quan sát cùng tập được chọn, thay vì dùng cùng một lời giải “sampling không ảnh hưởng metrics” cho mọi đường.

## 23. Tự kiểm tra

1. Trace metrics chuẩn khác span-based metrics ở tập đầu vào và cơ chế thống kê nào?
2. Vì sao “toàn bộ lưu lượng” phải gắn với phạm vi instrumentation cùng operation?
3. Sampling xảy ra trước điểm tạo metric có thể làm gì mà retention sau đó không làm?
4. Những điều kiện nào có thể khiến SDK hoặc collector không còn giả định thống kê đầy đủ?
5. Vì sao trace search và service metrics không nhất thiết có cùng số lượng?
6. Một tỷ lệ lấy mẫu đồng đều còn có bất định gì với lỗi hiếm?
7. Single-span sampling cùng rate limit có thể làm một hệ số hiệu chỉnh chung sai ra sao?
8. Metric đã tạo có thể còn trong khi span gốc không còn tìm được như thế nào?
9. Những bằng chứng nào xác nhận vừa kiểm soát ingestion vừa giữ số liệu vận hành có ý nghĩa?

Hãy trả lời bằng đường dữ liệu, thời điểm tạo metrics và đơn vị công việc. Khi ba phần đó rõ, bạn có thể dùng trace metrics để định lượng, span-based metrics để trả lời câu hỏi tùy chỉnh và traces để điều tra mà không trộn những tập dữ liệu khác nhau.
