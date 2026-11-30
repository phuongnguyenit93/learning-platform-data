# Phân biệt thu thập, ingestion sampling và retention filtering

Một request đã chạy không có nghĩa bạn sẽ luôn tìm được trace chi tiết của nó. Request có thể chưa được instrument, span có thể chưa đến Datadog, hoặc dữ liệu đã ingest nhưng không được chọn giữ cho tìm kiếm về sau.

Ba khái niệm cần tách là:

- **Thu thập:** tạo và chuyển telemetry từ hoạt động của ứng dụng qua đường thu thập đã cấu hình.
- **Ingestion sampling:** quyết định phần trace hoặc span nào được gửi vào Datadog APM.
- **Retention filtering:** chọn dữ liệu đã ingest để index và giữ cho mục tiêu tìm kiếm, phân tích tương ứng.

Bài này thuộc chương **Sampling và retention**. Mục tiêu là đọc đúng từng lớp, chọn đúng nơi điều chỉnh và tránh kết luận sai khi không tìm thấy một trace. Các số lượng, tỷ lệ và service trong bài là ví dụ minh họa, không phải cấu hình mặc định của Datadog.

## 1. Bắt đầu từ bốn câu hỏi khác nhau

| Câu hỏi | Bằng chứng cần tìm |
|---|---|
| Ứng dụng có xử lý request đó không? | Bằng chứng nghiệp vụ, log hoặc số đo của nguồn |
| Operation có được instrument thành span không? | SDK, integration, custom instrumentation và context |
| Span có được ingest không? | Trạng thái gửi, ingestion configuration, dữ liệu gần đây và usage |
| Span có được index và còn khả dụng khi tìm không? | Retention filter, nguồn tìm kiếm, thời gian và quyền đọc |

Nếu chỉ trả lời câu cuối bằng một kết quả rỗng, bạn chưa biết lớp nào gây thiếu dữ liệu.

Ví dụ:

> Không thấy trace của checkout lúc 10:00.

Có thể cần kiểm tra lần lượt:

```text
Checkout đã xảy ra?
    → SDK có đo operation này?
    → context có truyền đúng?
    → dữ liệu có tới Agent và Datadog?
    → ingestion sampling có chọn?
    → retention có giữ?
    → đang tìm đúng nguồn và thời gian?
```

Thay đổi retention không sửa được một SDK chưa được nạp vào tiến trình.

## 2. Dùng mô hình pipeline mà không nhầm nó với một chuỗi checkbox

Mô hình học:

```mermaid
flowchart LR
    A["Hoạt động ứng dụng"] --> B["Instrumentation và đường thu thập"]
    B --> C["Quyết định ingestion"]
    C --> D["Span đã ingest"]
    D --> E["Tìm kiếm gần thời điểm ingest"]
    D --> F["Retention filtering"]
    F --> G["Span hoặc trace được index"]
    G --> H["Tìm kiếm lịch sử theo dữ liệu còn khả dụng"]
```

Datadog phân biệt cơ chế ingestion trong SDK/Agent với việc giữ dữ liệu sau ingest. Hai lớp đều có thể được quản lý, nhưng phục vụ các quyết định khác nhau. [Tài liệu The Trace Pipeline](https://docs.datadoghq.com/tracing/trace_pipeline/)

Sơ đồ trên là mô hình phân loại. Một quyết định sampling có thể được thực hiện trong SDK ngay từ đầu trace, không nhất thiết đợi mọi span tạo xong rồi mới chạy qua một “hộp sampling” vật lý.

Điều cần giữ trong suy nghĩ là quan hệ dữ liệu:

```text
Không có span được tạo hoặc chuyển phù hợp
    → các lớp sau không tự có span đó để chọn.

Span không được ingest
    → retention filter không thể chọn nó từ dữ liệu chưa có.
```

### Thu thập là một phạm vi công việc rộng

Trong bài, “thu thập” bao gồm việc đưa SDK vào ứng dụng, tạo span cho các operation cần quan sát và cấu hình đường gửi phù hợp.

Nó không có nghĩa một công tắc duy nhất bảo đảm ghi lại mọi hành động của toàn hệ thống.

Một ứng dụng được instrument HTTP có thể vẫn thiếu operation của driver database chưa được hỗ trợ hoặc một worker chưa nạp SDK.

## 3. Lớp thu thập: có gì để quan sát?

Instrumentation tạo span cho framework, thư viện hoặc logic được chọn. SDK tự động có thể cung cấp span cho các integration được hỗ trợ; logic riêng có thể cần custom spans. [Tài liệu Application Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/)

Những điều cần xác nhận trước khi bàn về tỷ lệ sampling:

| Hạng mục | Câu hỏi |
|---|---|
| Tiến trình | Đúng tiến trình phục vụ request có SDK không? |
| Runtime | Phiên bản runtime và SDK có tương thích không? |
| Integration | Framework, client hoặc driver cần đo có được hỗ trợ và bật không? |
| Context | Các bước liên quan có cùng quan hệ trace như thiết kế không? |
| Vòng đời | Span có được kết thúc và gửi theo cơ chế SDK không? |
| Đường truyền | Ứng dụng có gửi được tới nơi nhận đã cấu hình không? |
| Danh tính | service, env và version có đúng không? |

### Không thể lấy mẫu một operation chưa được instrument

Giả sử request checkout có:

```text
HTTP entry
    → kiểm tra giỏ hàng
    → tính thuế trong mã riêng
    → gọi payment
```

Nếu mã tính thuế chưa có span riêng, tăng ingestion lên 100% không tự chia nhỏ bước đó thành span tính thuế. Bạn chỉ có thêm dữ liệu của những operation đang được instrument.

Cũng không thể dùng retention query theo một thuộc tính chưa được ghi lên span để giữ đúng nhóm nghiệp vụ mong muốn.

### Context sai làm “đủ dữ liệu” vẫn khó điều tra

Producer và consumer có thể đều gửi span, nhưng context qua queue bị mất. Khi đó chúng có thể xuất hiện ở các trace khác nhau.

Trace context truyền thông tin định danh và sampling giữa các thành phần theo định dạng SDK hỗ trợ. [Tài liệu Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/)

Một truy vấn “trace checkout có consumer downstream” có thể rỗng dù consumer vẫn hoạt động. Cần kiểm tra quan hệ, không chỉ tổng số span.

## 4. Lớp ingestion sampling: chọn dữ liệu đi vào Datadog APM

Ingestion sampling ảnh hưởng dữ liệu được gửi vào Datadog. Cơ chế có thể nằm trong SDK và Agent. Head-based sampling chọn tại đầu trace rồi truyền quyết định qua context; ngoài ra có các cơ chế giữ error, rare hoặc single spans với phạm vi riêng. [Tài liệu Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

Hai mục tiêu thường cần cân bằng:

```text
Có đủ mẫu để điều tra
và
kiểm soát lượng dữ liệu ingest cùng tài nguyên đường thu thập
```

Không đánh giá mục tiêu chỉ bằng một phần trăm chung. Một nguồn lưu lượng lớn và một endpoint hiếm có nhu cầu quan sát khác nhau.

### Sampling không phải lỗi truyền tải

Phân biệt:

| Trường hợp | Ý nghĩa |
|---|---|
| Dữ liệu không được chọn theo chính sách | Lựa chọn chủ động của cơ chế sampling |
| SDK không nạp | Chưa tạo dữ liệu theo mong muốn |
| Không kết nối được Agent | Lỗi đường gửi |
| Agent quá tải hoặc báo lỗi | Cần điều tra khả năng thu thập/chuyển tiếp |
| Sai service hoặc env khi tìm | Dữ liệu có thể nằm ngoài phạm vi query |

Một chính sách lấy mẫu đúng không cần “sửa” như một lỗi mạng. Một lỗi mạng cũng không được coi là cách sampling hợp lệ để tiết kiệm dữ liệu.

### Tỷ lệ chỉ có nghĩa trong phạm vi đã chọn

“Giữ 20%” cần trả lời:

```text
20% của trace bắt đầu ở đâu?
Theo service, resource hay điều kiện nào?
Có cơ chế khác bổ sung dữ liệu không?
Có giới hạn tốc độ hay điều kiện khác không?
Phiên bản SDK/Agent đang áp dụng gì?
```

Không nhân một tỷ lệ giả định với toàn traffic khi thực tế các nhóm có chính sách khác nhau.

## 5. Giữ trace và giữ một số span là hai mục tiêu khác

Một trace phân tán có thể chứa nhiều span qua nhiều service. Có trường hợp cần giữ đủ ngữ cảnh của request; có trường hợp chỉ cần một operation đặc biệt.

Ví dụ:

```text
checkout-api
├── inventory
└── payment
    └── gateway call
```

Nếu chỉ có span payment được giữ bổ sung, bạn có thể điều tra một phần operation đó. Chưa có cơ sở nói mọi span của checkout đã được ingest đầy đủ.

Các cơ chế error/rare và single-span trong sản phẩm có các điều kiện riêng. Không coi chúng như bảo đảm giữ mọi distributed trace lỗi ở mọi cấu hình. [Tài liệu Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

### “Giữ mọi lỗi” cần được định nghĩa chính xác

Có ít nhất ba câu hỏi:

1. Tạo được span cho mọi operation lỗi cần đo chưa?
2. Ingest đủ dữ liệu lỗi theo cơ chế và giới hạn nào?
3. Giữ dữ liệu lỗi để tìm sau này theo retention nào?

Một retention filter status:error chỉ xử lý lớp thứ ba. Nó không nhận lại những span đã không được ingest.

Cũng cần phân biệt:

```text
Giữ span lỗi
```

với:

```text
Giữ toàn bộ trace chứa span lỗi
```

Hai lựa chọn có lượng dữ liệu và khả năng điều tra khác nhau.

### Đừng xóa bối cảnh khi cố tối ưu một operation

Nếu mục tiêu là hiểu tại sao checkout chậm sau nhiều dependency, chỉ giữ một span payment có thể chưa đủ. Cần cân nhắc độ đầy đủ của trace, đặc biệt với các câu hỏi dựa trên quan hệ nhiều span.

Chọn chính sách theo câu hỏi điều tra rồi kiểm chứng cấu trúc thực tế của dữ liệu còn lại.

## 6. Lớp retention filtering: chọn dữ liệu đã ingest để index

Retention filtering diễn ra trên dữ liệu đã ingest. Query chọn nhóm, rate quyết định phần được index. Cấu hình có thể phân biệt việc giữ span phù hợp với việc giữ thêm toàn trace; thứ tự các custom filter cũng ảnh hưởng kết quả. [Tài liệu Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Retention trong ngữ cảnh này không chỉ là ô “số ngày”:

| Khái niệm | Câu hỏi |
|---|---|
| Retention query | Nhóm span nào thuộc chính sách? |
| Rate | Chọn phần nào của nhóm phù hợp? |
| Phạm vi giữ | Span phù hợp hay cả trace theo khả năng cấu hình? |
| Thời gian khả dụng | Dữ liệu được giữ để tìm trong bao lâu? |
| Thứ tự/chồng lấn | Quy tắc nào quyết định khi nhiều query khớp? |

Không dùng câu “retention 100%” mà thiếu phạm vi. Trong bài, khi nói rate 100%, ý nghĩa là chọn toàn bộ nhóm đủ điều kiện ở lớp retention được chỉ định, không phải toàn hoạt động ứng dụng.

### Retention không giảm dữ liệu đã ingest trước đó

Nếu mục tiêu là giảm lượng ingest, chỉ hạ retention rate không trực tiếp làm những byte đã gửi vào APM biến thành chưa ingest.

Ngược lại, hạ ingestion làm giảm dữ liệu đầu vào mà mọi retention filter có thể chọn. Đó là thay đổi khả năng quan sát, không chỉ thay một tham số chi phí.

### Thay đổi chính sách không phải phục hồi lịch sử

Tạo một retention filter mới không phải một yêu cầu replay để lấy lại các span chưa được chọn hoặc chưa ingest trong quá khứ.

Khi cần một trace lịch sử, kiểm tra nguồn dữ liệu thực tế còn khả dụng. Không hứa khôi phục từ việc cấu hình rate mới.

## 7. Tìm gần thời điểm ingest khác tìm dữ liệu đã index

Trace Explorer phân biệt Live Search trên dữ liệu ingest gần đây với tìm dữ liệu đã index. Theo tài liệu hiện tại, Live Search có cửa sổ trượt 15 phút; thời gian giữ dữ liệu indexed tùy cơ chế retention liên quan. [Tài liệu Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/)

Ví dụ:

```text
10:00: Một span tới Datadog.
10:02: Có thể tìm trong phạm vi Live phù hợp.
Sau đó: Tìm lịch sử cần dữ liệu đã được giữ theo chính sách tương ứng.
```

Nếu thấy span trong Live rồi không tìm được ở lịch sử, đây có thể là khác biệt nguồn dữ liệu. Chưa đủ để gọi là lỗi SDK.

### Kiểm tra trạng thái tìm kiếm trước khi đối chiếu số lượng

Ghi rõ:

```text
Live hay indexed?
Khoảng thời gian tuyệt đối nào?
Span query là gì?
Service, env và version nào?
Đang xét span hay trace?
Có quyền đọc và phạm vi hạn chế nào?
```

Hai ảnh cùng query nhưng khác chế độ tìm kiếm không phải hai phép đo tương đương.

### Một trace xuất hiện không chứng minh toàn nhóm đã được giữ

Một mẫu tìm được là bằng chứng cho mẫu đó. Muốn nói nhóm checkout lỗi luôn được giữ theo thiết kế, cần xem cấu hình, nguồn dữ liệu và kiểm chứng phù hợp.

Đặc biệt với sự kiện hiếm, việc chưa thấy một trace trong một đợt thử nhỏ có thể chỉ là mẫu chưa có, không đủ đánh giá chính xác tỷ lệ.

## 8. Ví dụ số lượng qua từng lớp

Giả định mô hình đơn giản:

- Có 10.000 request cùng loại.
- Instrumentation tạo 5 span cho mỗi request.
- Đường thu thập hoạt động theo giả định.
- Ingestion chọn nguyên 20% trace.
- Mỗi trace trong mẫu vẫn có 5 span.
- Một chính sách retention duy nhất chọn nguyên 10% số trace đã ingest.
- Không có cơ chế bổ sung hoặc filter chồng lấn.

Đây là mô hình toán để phân biệt lớp, không phải mô tả cấu hình mặc định.

| Lớp | Trace theo mô hình | Span theo mô hình |
|---|---:|---:|
| Hoạt động được instrument | 10.000 | 50.000 |
| Ingest sau lấy mẫu 20% | Khoảng 2.000 | Khoảng 10.000 |
| Indexed sau chọn 10% phần ingest | Khoảng 200 | Khoảng 1.000 |

Tỷ lệ tổng trong mô hình:

```text
20% × 10% = 2%
```

Khoảng 2% trace ban đầu được chọn cho tập indexed theo các giả định trên.

### Điều mô hình không cho phép kết luận

Không thể từ đây suy ra:

- Số indexed của hệ thống thật luôn đúng 200.
- Mọi trace thật có cùng số span.
- Mọi cơ chế sampling hoạt động như hai lần chọn độc lập trên trace.
- Số tiền giảm đúng cùng tỷ lệ.
- 98% request không có chỉ số APM.
- Retention rate luôn có thể nhân thẳng với mọi rate đang thấy.

Nếu thực tế giữ thêm error spans hoặc dùng span-level retention, quan hệ số trace và span đã khác mô hình.

### Hai thay đổi khác nhau

Giữ ingestion 20%, tăng retention của mô hình lên 50%:

```text
Ingest vẫn khoảng 2.000 trace.
Indexed tăng từ khoảng 200 lên khoảng 1.000 trace.
```

Giữ retention 10%, tăng ingestion lên 50%:

```text
Ingest tăng lên khoảng 5.000 trace.
Indexed khoảng 500 trace.
```

Hai thay đổi tăng phần có thể tìm lịch sử theo cách khác nhau và ảnh hưởng các lớp dữ liệu khác nhau.

## 9. Tập dữ liệu được ưu tiên có thể làm sai trực giác

Giả sử có 1.000 request:

```text
990 thành công
10 lỗi
```

Tỷ lệ lỗi của tập gốc:

```text
10 / 1.000 = 1%
```

Giả sử một tập được chọn để điều tra giữ:

```text
99 thành công
10 lỗi
```

Tỷ lệ trong tập đó:

```text
10 / 109 ≈ 9,17%
```

Tập ưu tiên lỗi có thể rất có ích để đọc bằng chứng. Nhưng tỷ lệ lỗi tính thẳng từ Count của tập ấy không đại diện cùng dân số với tập gốc.

### Mẫu tốt cho điều tra chưa chắc tốt cho SLI

| Mục tiêu | Điều cần |
|---|---|
| Đọc lỗi hiếm | Có bằng chứng của nhóm lỗi |
| So sánh nhiều kiểu request | Có đủ phạm vi service/resource và thuộc tính |
| Đo tỷ lệ lỗi toàn traffic | Tử số và mẫu số đại diện cùng tập cần đo |
| Phân tích một trace phức tạp | Có bối cảnh span phù hợp |
| Theo dõi chi phí | Usage metric đúng lớp và đúng đơn vị |

Không gọi một query đã lọc status:error là tỷ lệ lỗi toàn dịch vụ chỉ vì mọi dòng kết quả đều là lỗi.

### Đừng tự nhân ngược mọi kết quả

Nếu biết rate 10%, nhân Count với 10 chỉ có thể là ước lượng khi các giả định lấy mẫu thích hợp.

Cách đó không tự:

- Khôi phục từng trace đã bỏ.
- Sửa được ưu tiên khác nhau theo lỗi hoặc latency.
- Tạo lại quan hệ thiếu giữa span.
- Biến unique count thành số chính xác.
- Khôi phục percentile của toàn dữ liệu.
- Bù cho instrumentation không đo một operation.

Trước khi điều chỉnh số, xác định bạn đang muốn đo gì và tập hiện có được tạo ra như thế nào.

## 10. Phân biệt APM trace metrics và custom metrics từ spans

APM trace metrics tiêu chuẩn đo request, error và latency theo các operation được hỗ trợ. Với đường Datadog được tài liệu mô tả, chúng không bị giảm theo trace ingestion sampling. Tuy nhiên, nếu OpenTelemetry SDK đã sampling trước, metrics có thể chỉ được tính từ mẫu còn lại; vị trí sampling trong Collector cũng quan trọng. [Tài liệu Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

“Không bị ingestion sampling ảnh hưởng” không có nghĩa SDK chưa cài hoặc integration thiếu vẫn tự có số liệu. Cần đường thu thập hợp lệ và hiểu operation nào sinh metric.

Custom metrics từ spans là một nguồn khác: chúng dùng spans đã ingest, không phụ thuộc việc span đó được retention filter index hay không. Span bị bỏ trước ingest không có mặt để sinh loại metric này. [Tài liệu Generate Custom Metrics from Spans and Traces](https://docs.datadoghq.com/tracing/trace_pipeline/generate_metrics/)

| Nguồn | Tập đầu vào cần hiểu |
|---|---|
| APM trace metrics tiêu chuẩn | Cơ chế thống kê của đường instrumentation đang dùng |
| Custom span-based metric | Spans được ingest phù hợp query |
| Count trong tìm kiếm indexed | Spans có mặt trong tập indexed và phạm vi query |
| Count trong Live Search | Spans ingest nằm trong cửa sổ được chọn |

### Vì sao hai con số lệch nhau?

Giả sử có 10.000 request đã instrument đúng theo đường thống kê tiêu chuẩn, còn query chi tiết chỉ thấy một mẫu 500 entry spans.

Có thể có:

```text
APM hits: phản ánh hoạt động theo cơ chế metrics
Indexed entry span count: 500 trong tập tìm kiếm
```

Không yêu cầu chúng bằng nhau trước khi xác định nguồn và đơn vị.

Tương tự, một metric tên “requests” do đội ứng dụng tự sinh từ ingested spans không tự trở thành metric APM tiêu chuẩn chỉ vì tên giống.

## 11. Chọn lớp điều chỉnh theo vấn đề

| Vấn đề hoặc nhu cầu | Lớp nên kiểm tra trước |
|---|---|
| Không có span cho framework đang chạy | Instrumentation và SDK |
| Chỉ service A, không thấy service B downstream | Instrumentation, propagation, đường gửi và ingest của B |
| Gửi trace lỗi kết nối | Transport, Agent và cấu hình |
| Lượng dữ liệu ingest quá lớn | Ingestion configuration và nguồn tạo volume |
| Có Live span nhưng không tìm được về sau | Retention và nguồn tìm kiếm |
| Cần giữ ngữ cảnh của nhiều span | Trace-level retention và độ đầy đủ đầu vào |
| Metrics dịch vụ vẫn có nhưng raw trace ít | So sánh cơ chế metrics với tập trace |
| Một nhóm nghiệp vụ không tìm được | Thuộc tính có được ghi và có trong dữ liệu phù hợp không? |

Ingestion Control giúp xem cấu hình theo service, lưu lượng và cơ chế đóng góp ingestion. Dùng nó để kiểm tra điều đang áp dụng trước khi chọn rate mới. [Tài liệu Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/)

### Không chỉnh cả ba lớp cùng lúc

Nếu SDK, ingestion và retention đều thay đổi trong một lần, kết quả sau đó rất khó quy nguyên nhân.

Một vòng có thể kiểm chứng:

```text
Baseline
    → thay một mục tiêu rõ
    → tạo traffic lab có thể nhận diện
    → xem đúng lớp dữ liệu
    → ghi kết quả và giới hạn
```

Khi điều tra một sự cố thu thập, giữ chính sách sampling đã biết ổn định nếu có thể để không thêm biến mới.

## 12. Theo dõi usage đúng đơn vị

Các usage metric liên quan gồm:

```text
datadog.estimated_usage.apm.ingested_bytes
datadog.estimated_usage.apm.ingested_spans
datadog.estimated_usage.apm.indexed_spans
```

Metric ingest theo bytes và indexed theo spans phục vụ hai chiều đo khác nhau. Ingestion reason giúp tìm cơ chế đóng góp dữ liệu. [Tài liệu APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/)

Bắt đầu bằng phân nhóm có ý nghĩa:

```text
Environment
Service hoặc sampling service
Ingestion reason
Khoảng thời gian
```

### Một span không có kích thước cố định

Hai nhóm đều có 1.000 span nhưng một nhóm chứa metadata hoặc stack trace lớn hơn có thể tạo lượng bytes khác.

Vì vậy:

```text
Giảm 50% số span
```

không tự bằng:

```text
Giảm đúng 50% ingested bytes hoặc hóa đơn
```

Cần số đo thực tế và cơ chế tính phí theo hợp đồng. Bài này không đưa giá tiền hoặc coi sampling là một phép dự báo chi phí tuyến tính.

### Indexed volume không chỉ là số trace

Một trace có 5 span và một trace có 500 span tạo tác động khác khi giữ toàn trace.

Nếu thêm trace-level retention cho một nhóm có fan-out lớn, cần xem số indexed spans chứ không chỉ số trace được chọn. Rate thấp trên trace lớn vẫn có thể tạo nhiều span được giữ.

## 13. Kiểm chứng bằng một phiên lab có mục tiêu

Không cần tạo lượng lớn traffic để hiểu các lớp. Cần tập công việc có thể nhận diện và câu hỏi kiểm chứng rõ.

### Chuẩn bị

```text
Service: sampling-lab
Environment: lab
Version: một giá trị cho phiên thử
Operation: một đường đồng bộ đã biết
Một thuộc tính lab.run để nhận diện
Khoảng thời gian tuyệt đối
SDK và Agent version
Các cơ chế sampling hiện có
Các retention filter liên quan
```

Không đưa một ID khác nhau cho từng request vào tên service. Dùng thuộc tính lab phù hợp để tìm mẫu và quản lý dữ liệu thử.

### Kiểm tra thu thập

1. Xác nhận SDK được nạp đúng tiến trình.
2. Chạy đường mã có integration hoặc custom span đã chọn.
3. Xem lỗi SDK/Agent và context.
4. Xác nhận metadata service/env/version.
5. Kiểm tra span của các operation đại diện.

Một request log thành công không thay bằng chứng rằng tracer đã tạo và gửi span.

### Kiểm tra ingestion

Ghi cấu hình hiệu lực và các ingestion reason có dữ liệu. Dùng khoảng gần thời điểm thử để xem nguồn ingest.

Đừng đòi một đợt mười request với rate 10% luôn tạo đúng một trace. Với mẫu nhỏ và cơ chế bổ sung, kỳ vọng đó không đáng tin.

Nếu cần đối soát tỷ lệ, dùng khoảng đo và lượng dữ liệu thích hợp, đồng thời giữ giả định rõ. Không biến việc tăng lượng thử thành một hành động production ngoài mục tiêu lab.

### Kiểm tra retention

Chọn query đủ hẹp để biết loại span nào khớp. Xem filter, rate và phạm vi giữ. Tìm lại trong indexed data theo thời gian phù hợp, ghi đúng cơ chế giữ quan sát được.

Không dùng việc một trace xuất hiện ngay sau khi chỉnh làm bằng chứng dữ liệu sẽ còn ở mọi thời điểm trong tương lai.

## 14. Đọc kết quả không tìm thấy một trace

Một cây quyết định:

```text
Có bằng chứng request đã chạy?
  Không rõ → kiểm tra nguồn nghiệp vụ

Có span được tạo cho đường đó?
  Không rõ → kiểm tra SDK và integration

Có lỗi gửi hoặc đường nhận?
  Có → xử lý lớp transport/receiver

Ingestion có chọn dữ liệu phù hợp?
  Không rõ → xem cấu hình và cơ chế

Đang tìm Live hay indexed?
  Indexed → kiểm tra retention và thời gian

Context có tách operation sang trace khác?
  Có khả năng → kiểm tra propagation

Query và quyền có đúng không?
  Chưa rõ → xác nhận phạm vi trước kết luận
```

Khi chưa đủ bằng chứng, nói:

> Chưa tìm thấy trace trong nguồn, query và cửa sổ đã kiểm tra.

Không nói:

> Request không xảy ra.

### Mẫu báo cáo ngắn

```text
Câu hỏi:
Vì sao không tìm được trace của phiên lab?

Bằng chứng nguồn:
Số công việc và thời gian đã xác nhận

Thu thập:
SDK, integration, lỗi gửi và quan hệ context

Ingestion:
Cấu hình hiệu lực, nguồn dữ liệu và usage

Retention:
Filter liên quan và phạm vi dữ liệu đã index

Phép tìm:
Query, Live/indexed, thời gian, quyền

Kết luận:
Lớp đã xác nhận và phần còn chưa kết luận
```

Khả năng báo cáo đúng giới hạn là một phần của kỹ năng sampling, không phải chỉ biết đặt một rate.

## 15. Những hiểu nhầm cần sửa bằng câu hỏi cụ thể

| Hiểu nhầm | Câu hỏi thay thế |
|---|---|
| Agent chạy nên mọi request có trace | SDK và integration của tiến trình nào đang tạo span? |
| Retention 100% nên mọi request đều tìm được | 100% của tập span nào đã ingest? |
| Ingestion 10% nghĩa mọi số liệu APM còn 10% | Đang đọc raw spans, trace metrics hay custom metric? |
| Giữ error là giữ đủ trace lỗi | Cơ chế giữ span hay toàn trace, có giới hạn gì? |
| Không thấy lịch sử là lỗi SDK | Live và indexed khác nhau ra sao trong lần tìm? |
| Count indexed là traffic toàn hệ thống | Tập đó được chọn và lấy mẫu thế nào? |
| Tăng rate lấy lại dữ liệu cũ | Có nguồn thực tế nào còn dữ liệu không? |
| Thêm nhiều retention filter luôn cộng thêm | Filter có chồng lấn và thứ tự quyết định ra sao? |
| Một trace đủ mọi service chứng minh coverage đầy đủ | Đã kiểm tra các đường mã và mẫu khác chưa? |
| Sampling chỉ là bài toán chi phí | Câu hỏi điều tra và dữ liệu hiếm cần giữ là gì? |

Một thiết kế tốt bắt đầu bằng mục tiêu quan sát:

```text
Cần biết tỷ lệ lỗi tổng thể?
Cần đọc trường hợp hiếm?
Cần truy vấn quan hệ nhiều span?
Cần giữ bối cảnh một workflow dài?
Cần kiểm soát lượng dữ liệu nào?
```

Sau đó mới chọn cơ chế và rate tương ứng.

## 16. Bài tập và câu hỏi tự kiểm tra

### A — retention không sửa thu thập

Worker chưa được cài SDK, nhưng retention filter đã chọn 100% service của worker. Có xuất hiện span mới không?

Không từ filter đó. Cần instrumentation và đường thu thập trước khi lớp retention có dữ liệu để xét.

### B — 100% của phần nào?

Có 1.000 trace được instrument theo mô hình đơn giản. Ingestion chọn nguyên 20%, retention chọn toàn bộ trace ingest. Kỳ vọng indexed là bao nhiêu?

Khoảng 200 theo giả định. Retention 100% không đổi mẫu đầu vào thành 1.000.

### C — cùng số lượng, khác nguồn

APM metrics báo 10.000 hits trong khi query indexed thấy 300 entry spans. Có đủ để kết luận sai metric không?

Chưa. Cần xác nhận cơ chế metrics, tập indexed, sampling, operation và thời gian. Hai nguồn không nhất thiết có cùng đầu vào.

### D — đếm lỗi từ tập ưu tiên

Tập gốc có 990 thành công và 10 lỗi. Tập giữ có 99 thành công và 10 lỗi. Tỷ lệ nào dùng cho toàn traffic?

Tỷ lệ tập gốc là 1%. Tỷ lệ 9,17% thuộc tập được giữ theo giả định, không tự là SLI toàn traffic.

### E — trace lớn

Hai nhóm có cùng số trace được giữ. Nhóm A có 5 span/trace, nhóm B có 100 span/trace. Indexed spans có giống nhau không?

Không khi giữ nguyên toàn trace theo giả định. Cần xem số span và kích thước dữ liệu phù hợp, không chỉ số trace.

### F — OpenTelemetry sampling

OpenTelemetry SDK đã bỏ bớt dữ liệu trước khi đến bước tạo metrics phía sau. Có thể mặc định metrics đó vẫn phản ánh đầy đủ traffic không?

Không. Xác định vị trí tạo metric và vị trí sampling trong đường thu thập đang dùng.

### Tự kiểm tra

1. Thu thập, ingestion và retention trả lời ba quyết định nào?
2. Vì sao sơ đồ ba lớp không có nghĩa sampling luôn xảy ra sau khi span kết thúc?
3. Operation chưa được instrument có được bổ sung bởi tăng rate không?
4. Vì sao context đúng quan trọng với cả hình trace và sampling?
5. Giữ một span khác giữ cả trace như thế nào?
6. Retention query có thể xử lý span chưa ingest không?
7. Live Search khác indexed search ở nguồn dữ liệu nào?
8. Khi nào phép nhân hai rate chỉ là mô hình đơn giản?
9. Trace metrics tiêu chuẩn khác custom metrics từ spans ở đâu?
10. Khi không tìm được trace, cần ghi bằng chứng ở những lớp nào?

Bạn đã nắm được chủ đề khi có thể xác định dữ liệu đang bị giới hạn ở lớp nào, chọn đúng nơi điều chỉnh và diễn giải được điều một kết quả tìm kiếm có hoặc không thể chứng minh.