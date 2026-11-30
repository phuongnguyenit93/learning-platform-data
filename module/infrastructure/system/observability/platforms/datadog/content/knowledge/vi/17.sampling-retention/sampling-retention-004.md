# Quy tắc giữ trace lỗi, trace chậm và luồng nghiệp vụ quan trọng

Khi không thể giữ mọi trace chi tiết, cần ưu tiên những trường hợp giúp điều tra và bảo vệ khả năng phục vụ. Trace lỗi cho biết thao tác thất bại thế nào; trace chậm làm rõ thời gian chờ; trace của luồng quan trọng giữ bằng chứng cho những công việc có ảnh hưởng lớn dù chúng chưa được gắn error flag.

Một chính sách tốt không chỉ viết “giữ mọi lỗi và request chậm”. Nó cần định nghĩa lỗi ở cấp nào, ngưỡng chậm áp vào thao tác nào, luồng nào thật sự quan trọng và dữ liệu còn đi đến điểm quyết định không. Các rule cũng cần được thử với phần giao nhau, giới hạn tài nguyên và traffic thực tế.

Trong Datadog, nơi lựa chọn dữ liệu có thể là tracer, Agent/collector hoặc khả năng retention phía nền tảng theo cấu hình hỗ trợ. Bài học thiết kế ý định cùng phương pháp kiểm chứng; không đưa ra một schema rule duy nhất có thể dùng cho mọi tracer, collector và retention filter.

## 1. Giữ bằng chứng cho mục tiêu nào?

| Nhóm | Mục tiêu chẩn đoán | Câu hỏi ví dụ |
| --- | --- | --- |
| Lỗi cuối cùng | Hiểu request/công việc không hoàn tất | Lỗi phát sinh ở đâu, có phụ thuộc nào liên quan? |
| Lỗi đã phục hồi | Hiểu retry/fallback làm tăng chi phí hoặc độ trễ | Vì sao request thành công nhưng phải thử nhiều lần? |
| Chậm | Hiểu đường chặn hoàn thành và phần đuôi latency | Thao tác nào kéo dài request? |
| Luồng quan trọng | Giữ bối cảnh cho kết quả có ý nghĩa vận hành/nghiệp vụ | Bước xác nhận đơn có được hoàn tất theo hợp đồng? |
| Mẫu nền | Có trường hợp bình thường để so sánh | Trace thành công thông thường khác trace lỗi ra sao? |

Các nhóm bổ sung cho nhau. Chỉ giữ lỗi/chậm có thể làm thiếu ví dụ bình thường để đối chiếu và tạo một tập dữ liệu không đại diện toàn traffic.

Không cần mọi luồng quan trọng đều được giữ với cùng tỷ lệ. Mức giữ phải xuất phát từ nhu cầu bằng chứng, traffic, khả năng sản phẩm và phạm vi sử dụng được chấp nhận.

## 2. Xác định điểm quyết định và tập đầu vào

```mermaid
flowchart LR
    A[Ứng dụng tạo spans và ngữ cảnh] --> S[Lựa chọn trước intake nếu có]
    S --> C[Tracer, Agent hoặc collector theo tuyến]
    C --> I[Datadog tiếp nhận dữ liệu phù hợp]
    I --> R[Lựa chọn lưu giữ/tìm kiếm theo khả năng]
    R --> Q[Trace Explorer và điều tra chi tiết]
```

Sơ đồ là mô hình chức năng; cơ chế cụ thể có thể đặt ở những vị trí khác nhau. Với mỗi rule, cần hỏi:

1. Thành phần nào thực thi?
2. Nó nhìn thấy thuộc tính và kết quả nào ở thời điểm đó?
3. Đơn vị được chọn là trace, một tập spans hay span riêng?
4. Dữ liệu nào đã bị loại trước đó?
5. Kết quả còn khả dụng ở đâu và trong khoảng nào?

Một retention filter chỉ có thể chọn từ dữ liệu giai đoạn đó nhận được. Nó không tạo lại trace đã bị một head sampler phía trước loại mà không có cơ chế bổ sung đưa dữ liệu tới.

### Tên rule không quyết định semantics

Một rule tên `keep_all_errors` có thể chỉ khớp một loại span hoặc một service. Không dùng tên làm bằng chứng đã bao phủ mọi lỗi của toàn trace phân tán.

Đọc điều kiện, phạm vi và hành vi thực tế. Khả năng giữ spans phục vụ tìm kiếm và khả năng có đủ cây trace cần được kiểm tra riêng theo sản phẩm.

## 3. Hợp đồng cho mỗi quy tắc

Một bản mô tả cần có:

| Mục | Nội dung |
| --- | --- |
| Mục đích | Câu hỏi điều tra cần giữ khả năng trả lời |
| Phạm vi | Service/env/operation/resource và những chiều đúng với nguồn |
| Đơn vị | Request vào, attempt, tác vụ nghiệp vụ hay một loại span |
| Điều kiện | Lỗi, duration, thuộc tính luồng hoặc tổ hợp |
| Giai đoạn | Điểm quyết định và dữ liệu có thể nhìn thấy |
| Mức chọn | Tỷ lệ/giới hạn theo cơ chế được hỗ trợ |
| Quan hệ chồng lấn | Rule khác có thể cùng khớp không? |
| Phụ thuộc | Trường do instrumentation hoặc pipeline nào cung cấp? |
| Kiểm chứng | Fixture và bằng chứng ở nơi tìm dữ liệu |
| Chủ sở hữu | Ai sửa rule và xem lại khi workload đổi? |

Không dùng một giá trị giả cho field thiếu chỉ để nó đi vào rule quan trọng. Field thiếu là một khoảng trống cần phát hiện.

## 4. Quy tắc cho lỗi: chọn đúng cấp kết quả

### 4.1. Request lỗi cuối cùng

Một ý định:

```text
Giữ dữ liệu phù hợp của thao tác vào checkout khi kết quả cuối
được instrumentation nhận diện là lỗi kỹ thuật theo hợp đồng.
```

Cần biết span nào đại diện kết quả cuối. Root toàn trace có thể ở frontend, trong khi local entry của checkout là một span có parent ở service khác.

Nếu rule chỉ xét global root, nó có thể không chọn đúng đơn vị checkout cần điều tra. Nếu rule xét mọi span của service, có thể bao gồm nhiều thao tác con cho một request.

### 4.2. Child error đã được phục hồi

Ví dụ:

```text
Checkout request: thành công
├─ Payment attempt 1: timeout
├─ Payment attempt 2: thành công
└─ Lưu đơn: thành công
```

Rule “có bất kỳ span lỗi” có thể chọn trace này. Điều đó có thể hữu ích để theo dõi retry, nhưng tập được chọn không phải những request cuối cùng thất bại.

Có thể tách hai mục tiêu:

| Mục tiêu | Điều kiện khái niệm |
| --- | --- |
| Điều tra ảnh hưởng người dùng | Kết quả cuối lỗi của đơn vị request/công việc |
| Điều tra suy giảm được che bởi retry | Attempt lỗi, fallback hoặc số retry theo hợp đồng |

Cần phương thức truy vấn hoặc rule hỗ trợ quan hệ mong muốn. Một query AND trên thuộc tính của cùng span không tự là điều kiện “trace có span A và span B” nếu công cụ không cung cấp semantics đó.

### 4.3. Từ chối nghiệp vụ không luôn là lỗi kỹ thuật

Một thanh toán bị từ chối hợp lệ khác với timeout không xác định được kết quả. Hợp đồng có thể dùng:

```text
outcome = approved
outcome = declined
outcome = technical_error
```

Không đánh dấu mọi declined thành ERROR chỉ để retention rule giữ được nó. Nếu cần giữ declined quan trọng, tạo điều kiện theo outcome phù hợp thay vì làm sai error classification.

### 4.4. Nhóm lỗi phải ổn định

Error type hoặc reason class có thể hữu ích. Toàn bộ exception message thường có giá trị động, nội dung nhạy cảm hoặc không ổn định.

Giữ chi tiết theo chính sách dữ liệu để điều tra, nhưng không dùng mọi message tự do làm tên service, resource hoặc tag metric mới.

## 5. Quy tắc cho trace chậm

### 5.1. Chậm so với mốc nào?

Một ngưỡng thời lượng cần chỉ rõ:

- Service và môi trường.
- Operation/resource hoặc loại công việc.
- Span nào đo ranh giới cần quan sát.
- Đơn vị và cách diễn giải duration.
- Lý do ngưỡng có ý nghĩa.

Endpoint tra cứu nhanh và tác vụ báo cáo có mục tiêu khác nhau. Một ngưỡng chung có thể giữ quá nhiều tác vụ vốn dài, trong khi bỏ một endpoint tăng gấp nhiều lần nhưng chưa chạm cùng ngưỡng.

### 5.2. Ngưỡng cố định và baseline

Ngưỡng cố định theo mục tiêu phục vụ dễ giải thích. Baseline theo resource giúp nhận ra thay đổi tương đối, nhưng cơ chế tính động và khả năng áp dụng phải được hỗ trợ, không thể suy từ một nhãn rule.

Có thể chọn ngưỡng từ dữ liệu đại diện rồi quản lý cập nhật có chủ đích. Không giả định một retention rule tự biết p95 hiện tại của toàn hệ thống nếu chưa có khả năng đó.

### 5.3. Duration của trace không phải tổng mọi span

Span cha có thể bao gồm con; nhiều span con chạy song song. Cộng mọi duration làm đếm trùng thời gian.

Nếu mục tiêu là request chậm, dùng ranh giới request phù hợp. Nếu cần giữ một database call chậm, đặt tên mục tiêu rõ là thao tác phụ thuộc chậm, không gọi nó tự động là toàn request chậm.

### 5.4. Request chưa kết thúc

Một điều kiện dựa vào duration hoàn tất cần dữ liệu kết thúc hoặc cơ chế đặc biệt tương ứng. Request đang kẹt có thể chưa xuất span hoàn tất ở thời điểm cần điều tra.

Cần tín hiệu khác như số công việc đang xử lý, queue, timeout hoặc runtime diagnostics theo khả năng. Retention của trace hoàn tất không tự bao phủ mọi công việc chưa hoàn tất.

## 6. Quy tắc cho luồng nghiệp vụ quan trọng

### 6.1. Định nghĩa quan trọng bằng danh mục

Các ví dụ có thể là:

| Luồng | Lý do giữ bằng chứng |
| --- | --- |
| Xác nhận đơn sau thanh toán | Cần hiểu quan hệ giữa bước thanh toán và lưu kết quả |
| Hoàn tiền | Có tác động nghiệp vụ cao, có thể cần điều tra cả trường hợp không gắn lỗi |
| Chuyển trạng thái công việc trọng yếu | Kết quả không được mô tả đủ bằng HTTP status |
| Tác vụ định kỳ ít lần | Mẫu ngẫu nhiên nhỏ dễ không có trường hợp đại diện |

Những ví dụ này không yêu cầu mọi tổ chức giữ toàn bộ chúng. Chọn theo hệ thống và chính sách dữ liệu thực tế.

### 6.2. Thuộc tính hữu hạn để chọn luồng

Một schema có thể có:

```text
business.flow = checkout_confirmation
business.outcome = completed
business.importance = high
```

Các tên chỉ là gợi ý thiết kế, không phải tags dành riêng tự kích hoạt tính năng Datadog. Cần instrument, cấp giá trị có kiểm soát và kiểm tra mapping cuối.

Không dùng mã đơn hàng, email hoặc nội dung thanh toán làm cách duy nhất xác định nhóm luồng. Một lớp phân loại ổn định thường đủ để chọn phạm vi.

### 6.3. Nguồn gắn mức quan trọng phải đáng tin cậy

Một header do client tự gửi không nên tự quyết định request nào được coi là luồng đặc biệt nếu không có quy tắc chuẩn hóa. Nếu mọi request có thể tự gắn `high`, lượng giữ có thể tăng ngoài thiết kế.

Đặt thuộc tính từ logic hoặc cấu hình có thẩm quyền với nghĩa rõ. Giữ chi tiết đầu vào chỉ khi cần và được phép, không dùng raw payload để phân loại thuận tiện.

### 6.4. Quan trọng không đồng nghĩa bắt buộc hoàn tất trong một trace

Một workflow bất đồng bộ có thể gồm nhiều traces hoặc spans có liên kết theo cơ chế hỗ trợ. Chỉ chọn span request ban đầu chưa chắc giữ được tác vụ nền sau đó.

Vẽ đơn vị công việc và các ranh giới. Nếu cần giữ nhiều phần, thiết kế điều kiện cho từng tuyến cùng định danh liên hệ phù hợp; không kéo dài root span vô hạn chỉ để có một cây duy nhất.

## 7. Mẫu nền giúp đọc trường hợp bình thường

Giữ thêm một phần traffic không khớp các điều kiện đặc biệt giúp:

- So cấu trúc trace bình thường với lỗi/chậm.
- Phát hiện sự thay đổi chưa được rule đặc biệt nhận diện.
- Kiểm tra schema/resource trên những đường ít lỗi.
- Có bối cảnh cho một số trường hợp thành công.

Tỷ lệ nền cần theo lưu lượng và nhu cầu. Một sample rate nhỏ trên một endpoint cực hiếm có thể không giữ được trường hợp nào trong khoảng quan sát.

Không mặc định mẫu nền tự đại diện toàn traffic khi phía trước đã có sampling khác hoặc khi có rate limit thay đổi giữa nhóm.

## 8. Tính phần chồng lấn giữa các rule

Một trace có thể vừa lỗi, vừa chậm, vừa thuộc luồng quan trọng. Cộng count khớp của từng rule có thể đếm cùng dữ liệu nhiều lần.

Nếu muốn giữ khi khớp bất kỳ rule nào, ý định là hợp các tập, không phải tổng số lần khớp.

```mermaid
flowchart TD
    A[Tập dữ liệu tới điểm quyết định] --> E[Điều kiện lỗi]
    A --> S[Điều kiện chậm]
    A --> B[Điều kiện luồng quan trọng]
    E --> U[Hợp các tập theo semantics được hỗ trợ]
    S --> U
    B --> U
    A --> N[Mẫu nền của phần còn lại theo thiết kế]
    U --> K[Tập được chọn]
    N --> K
```

### Ví dụ theo các nhóm không chồng lấn

Giả sử trong 100.000 đơn vị trace đủ điều kiện:

| Nhóm phân hoạch để ước lượng | Số lượng | Chính sách minh họa |
| --- | --- | --- |
| Có lỗi theo hợp đồng | 1.000 | Giữ theo điều kiện đã chọn |
| Chậm nhưng chưa thuộc nhóm lỗi | 1.800 | Giữ theo điều kiện đã chọn |
| Luồng quan trọng, chưa thuộc hai nhóm trên | 6.000 | Giữ theo điều kiện đã chọn |
| Phần còn lại | 91.200 | Giữ ngẫu nhiên 10% theo mô hình giả định |

Lượng kỳ vọng:

```text
1000 + 1800 + 6000 + 0,1 × 91200 = 17920
```

Đây là ước lượng count trên một mô hình có tập đầu vào đầy đủ, chọn theo ý định và không chạm giới hạn. Nó không phải công thức tính phí hoặc lời hứa runtime sẽ giữ chính xác 17.920 trace.

### Thứ tự và giới hạn phải được đọc theo công cụ

Một triển khai có thể có thứ tự rule, ưu tiên, OR/AND, tỷ lệ hoặc giới hạn riêng. Không lấy bảng trên làm cấu hình rồi giả định mọi sản phẩm áp first-match hoặc cùng cách khử chồng.

Kiểm tra trace khớp nhiều điều kiện và xem thông tin lý do chọn khi công cụ cung cấp.

## 9. Giữ dữ liệu không tự có trace đầy đủ

Một rule có thể chọn một span để tìm kiếm hoặc một tập trace theo cơ chế hỗ trợ. Cần xác nhận những phần đích nào thực sự khả dụng khi mở kết quả.

Những nguyên nhân thiếu dữ liệu gồm:

- Một service chưa được instrument.
- Propagation đứt giữa các service.
- Sampling trước đó đã loại dữ liệu.
- Một số spans đến muộn hoặc mất vận chuyển.
- Trace lớn hoặc giới hạn runtime ảnh hưởng xử lý.
- Chính sách lưu giữ/quyền khác nhau.

Một child span quan trọng được giữ riêng vẫn có thể hữu ích. Chỉ cần ghi đúng rằng nó chưa tự cung cấp toàn bộ ngữ cảnh parent và các nhánh.

Không đổi mọi service về cùng tên hoặc tự điền parent ID để làm trace trông đầy đủ. Cần sửa nguồn và đường thu.

## 10. Thiết kế giới hạn để không mất kiểm soát

Traffic lỗi hoặc chậm có thể tăng mạnh trong sự cố. Nếu rule giữ nhóm đó, mức sử dụng có thể tăng đúng lúc hệ thống đang chịu áp lực.

Cần đánh giá:

| Nội dung | Câu hỏi |
| --- | --- |
| Traffic bình thường | Những nhóm nào tạo phần lớn lượng giữ? |
| Đợt lỗi diện rộng | Nếu nhiều request cùng khớp, pipeline chịu được không? |
| Trace size | Một trace có nhiều spans/events có chi phí xử lý khác không? |
| Buffer/state | Có giới hạn gì trước khi quyết định/gửi? |
| Giới hạn chọn | Runtime có giới hạn tốc độ hoặc chính sách vượt ngưỡng thế nào? |
| Output | Đích chậm/từ chối ảnh hưởng tập giữ ra sao? |
| Quan sát | Có thấy dữ liệu bị bỏ và lý do không? |

Một giới hạn có thể làm tỷ lệ giữ thực khác giá trị cấu hình. Vì thế, “100% theo rule” cần được đọc trong điều kiện dữ liệu tới, tài nguyên và khả năng sản phẩm, không như một bảo đảm không mất trong mọi sự cố.

### Ưu tiên phải có chủ đích

Nếu cần phân cấp khi không đủ budget, xác định luồng nào cần bằng chứng nhất và cách duy trì mẫu của những nhóm còn lại theo hỗ trợ. Không để một endpoint debug nhiều traffic chiếm hết khả năng quan sát của nguồn trọng yếu.

Không sửa hoặc xóa error flag để làm rule ít khớp hơn. Điều chỉnh chính sách chọn và capacity trong khi giữ đúng nghĩa nguồn.

## 11. Đọc số liệu từ tập được giữ

### Tỷ lệ lỗi

Nếu giữ mọi lỗi và chỉ 10% thành công, count thô trong tập chi tiết không đại diện tỷ lệ lỗi toàn traffic. Cần nguồn metrics/thống kê phù hợp với tập cần đo.

### Latency

Tập ưu tiên request chậm có phân bố duration bị chọn lọc. p95 của nó không tự là p95 toàn service.

### Số luồng nghiệp vụ

Một workflow có nhiều spans, retries hoặc nhiều traces có thể tạo nhiều bản ghi. Không gọi count spans khớp `business.flow` là số giao dịch duy nhất nếu chưa có hợp đồng và phép phân tích phù hợp.

### So trước/sau

Nếu chính sách giữ đổi giữa hai thời kỳ, số trace tìm được hoặc tỷ trọng các loại có thể đổi mà traffic thực không đổi tương ứng.

Ghi mốc thay đổi policy và dùng cùng nguồn thống kê để đối chiếu mức ảnh hưởng.

## 12. Ma trận fixture cho ba nhóm ưu tiên

Dùng thao tác tổng hợp, không có dữ liệu thật:

| Ca thử | Kết quả mong muốn theo ý định |
| --- | --- |
| Nhanh, thành công, luồng thông thường | Thuộc mẫu nền nếu được chọn |
| Request lỗi cuối | Khớp rule lỗi đúng đơn vị |
| Attempt lỗi rồi request thành công | Khớp hoặc không theo mục tiêu phục hồi đã ghi rõ |
| Request chậm không lỗi | Khớp rule chậm theo đúng ranh giới và đơn vị |
| Luồng quan trọng nhanh, thành công | Khớp rule nghiệp vụ nếu đó là ý định |
| Vừa lỗi vừa chậm vừa quan trọng | Kết quả theo semantics chồng lấn đã xác nhận |
| Thiếu outcome hoặc field luồng | Có khoảng trống được thấy, không được gán thành hợp lệ tùy ý |
| Downstream lỗi nhưng root phía trước khác status | Kiểm tra phạm vi span/trace của điều kiện |
| Công việc async hoàn tất muộn | Xem rule có đủ dữ liệu và đúng liên kết không |
| Nhóm vượt giới hạn thử trong lab | Hành vi chọn/drop và telemetry phù hợp khả năng |

Không phải ca nào cũng phải tạo dữ liệu production hoặc tăng tải lớn. Có thể kiểm tra logic bằng công cụ thử hỗ trợ và giới hạn phần runtime theo phạm vi được phép.

## 13. Quy trình cấu hình và kiểm chứng

### Bước 1: kiểm tra instrumentation

Service/env/version, operation/resource, error và business attributes phải có nghĩa trước khi rule dùng chúng. Mở spans mẫu để xác nhận, không chỉ xem cấu hình code.

### Bước 2: chọn đúng cơ chế

Xác định tracer/Agent/collector hoặc retention feature nào thực thi ý định. Ghi phiên bản, quyền, điểm quyết định và tập đầu vào.

Không nhập cú pháp retention của một thành phần vào cấu hình một thành phần khác.

### Bước 3: thử logic với fixture

Kiểm tra cả khớp, không khớp và giao nhiều điều kiện. Xác nhận query đang xét cùng span hay một quan hệ trace được công cụ hỗ trợ.

### Bước 4: triển khai một phạm vi nhỏ

Dùng lab/canary có hoạt động đại diện. Giữ nguồn cấu hình chuẩn và cách khôi phục đã được hiểu.

### Bước 5: xác nhận dữ liệu mới

Ghi thời gian, service/env/version và thao tác thử. Chứng minh một trace/span cụ thể có thể tìm theo đúng tập dữ liệu và quyền.

Không thấy một trace riêng trong mẫu nền ngẫu nhiên chưa đủ kết luận rule hỏng. Với điều kiện xác định, kiểm tra upstream loss và limits nếu kết quả khác kỳ vọng.

### Bước 6: đánh giá lượng và tính hữu ích

Theo dõi tập giữ, các nhóm, giới hạn và số lượng được quan sát. Mở dữ liệu để kiểm tra có đủ ngữ cảnh cho câu hỏi, không chỉ “count đã tăng”.

### Bước 7: mở rộng cùng giám sát

Mở theo nhóm sau khi tiêu chí đạt. Có người theo dõi mức sử dụng và các dấu hiệu thiếu dữ liệu khi traffic thay đổi.

## 14. Quan sát và xem lại chính sách

Những thông tin hữu ích theo khả năng triển khai:

- Phân bố dữ liệu đầu vào theo service/resource/version.
- Lượng được chọn và thông tin cơ chế/lý do chọn khi có.
- Dữ liệu bị bỏ, giới hạn, lỗi gửi và độ trễ.
- Rule không còn khớp sau đổi schema.
- Rule khớp quá rộng hoặc trường quan trọng thiếu.
- Trace size và lượng spans/events.
- Sử dụng intake/tìm kiếm/lưu giữ theo tài khoản.
- Mức độ có ích của traces trong những cuộc điều tra thật.

Có thể xem lại sau deploy lớn, thay tracer, đổi traffic, thêm luồng nghiệp vụ hoặc một sự cố thiếu trace.

Không có một tỷ lệ giữ tốt mãi cho mọi giai đoạn hệ thống. Mẫu rất nhỏ có thể đủ ở service nhiều traffic nhưng không đủ ở job chỉ chạy vài lần.

## 15. Hồ sơ chính sách có thể bàn giao

Ví dụ ý định, không phải schema chạy:

```yaml
retention_policy_intent:
  scope:
    service: learning-checkout-api
    env: lab
  owner: checkout-and-observability-teams
  observation_unit: defined_checkout_operation
  priorities:
    final_technical_error: "<DIEU_KIEN_VA_CO_CHE_DA_XAC_NHAN>"
    recovered_retry: "<GIU_KHI_CO_MUC_DICH>"
    slow_request: "<RANH_GIOI_VA_NGUONG_THEO_RESOURCE>"
    important_flow: "<DANH_MUC_DUOC_QUAN_LY>"
    baseline: "<QUY_TAC_CHON_VA_GIOI_HAN>"
  overlap_semantics: "<HANH_VI_THUC_TE>"
  upstream_selection: "<DU_LIEU_NAO_TOI_DIEM_QUYET_DINH>"
  verification: "<FIXTURE_VA_QUERY>"
```

Ghi thêm phiên bản/cấu hình hiệu lực, mốc thay đổi và cách đọc dữ liệu trước/sau. Không ghi bí mật hoặc nội dung request thật vào tài liệu rule.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Giữ mọi error span được gọi là mọi request lỗi | Sai đơn vị và tác động | Tách final outcome với child/attempt error |
| Declined bị đánh ERROR để rule khớp | Làm sai dữ liệu nguồn | Điều kiện nghiệp vụ riêng có nghĩa |
| Một ngưỡng chậm cho mọi resource | Giữ quá nhiều hoặc bỏ regression quan trọng | Ranh giới và mục tiêu theo loại thao tác |
| Tổng mọi duration làm latency | Đếm trùng/lồng và song song | Dùng span/đường đo phù hợp |
| Nhãn important do nguồn tùy ý tự gắn | Phạm vi tăng ngoài kiểm soát | Danh mục và nguồn cấp đáng tin cậy |
| Cộng count từng rule làm tổng giữ | Đếm trùng phần giao | Đọc hợp tập và semantics thật |
| Retention được kỳ vọng khôi phục dữ liệu đã bỏ | Không có bằng chứng quá khứ | Lập bản đồ upstream và ghi giới hạn |
| Tập ưu tiên lỗi được dùng tính error rate traffic | Tỷ lệ lệch | Nguồn thống kê có hợp đồng phù hợp |
| Rule khớp được coi là trace đầy đủ | Thiếu parent/child không được phát hiện | Kiểm tra nội dung và quan hệ thực tế |
| Không xem lại sau schema/tracer đổi | Rule âm thầm thiếu tác dụng | Fixture và kiểm tra định kỳ theo thay đổi |

## 17. Bài thực hành thiết kế quy tắc giữ dữ liệu

Trong môi trường được phép hoặc với một mô hình có thể xem xét:

1. Chọn service/env cùng đơn vị request/công việc cần giữ.
2. Định nghĩa final error, recovered retry và outcome nghiệp vụ.
3. Chọn ngưỡng chậm theo resource và nêu lý do.
4. Lập danh mục luồng quan trọng cùng nguồn cấp thuộc tính.
5. Vẽ điểm quyết định, dữ liệu đã bị chọn trước và đơn vị thực sự được giữ.
6. Thiết kế mẫu nền cùng cách hiểu tính đại diện.
7. Ước lượng lượng giữ bằng các nhóm không chồng lấn, ghi giả định.
8. Thử fixture có cả giao nhiều điều kiện và field thiếu.
9. Xác nhận dữ liệu mới đủ ngữ cảnh để điều tra và giới hạn có thể làm mất.
10. Viết hồ sơ chính sách, chủ sở hữu, mức sử dụng cần theo dõi và điều kiện xem lại.

Bài học hoàn tất khi người học giải thích được vì sao một trace/span được giữ và những câu hỏi tập đó còn trả lời được. Quy tắc ưu tiên lỗi, chậm và luồng nghiệp vụ trong Datadog tạo giá trị khi đi cùng hợp đồng nguồn, giới hạn chọn, mẫu nền và bằng chứng kiểm chứng thay vì chỉ một danh sách filter.