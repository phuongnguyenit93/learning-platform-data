# Thứ tự filter và khả năng tìm kiếm từng span

Khi cấu hình retention cho Datadog APM, hai quyết định dễ bị nhập làm một: filter nào xử lý một span trước, và sau đó span nào trở thành đối tượng có thể tìm kiếm. Một hệ thống vẫn có thể giữ được trace để mở flame graph nhưng thiếu đúng span mà người trực vận hành muốn dùng làm điều kiện tìm kiếm. Ngược lại, một filter bao quát đặt quá sớm có thể làm filter ưu tiên lỗi phía dưới mất tác dụng.

Bài học này thuộc chương Sampling và retention, tập trung vào cách thiết kế, kiểm tra và vận hành retention filter để phục vụ điều tra lỗi và độ trễ. Các ví dụ dùng hệ thống thanh toán gồm `checkout-api`, `payments-api` và `inventory-api`; mọi tên service, thuộc tính và tỷ lệ đều là dữ liệu minh họa.

## 1. Đầu ra cần đạt trước khi sửa filter

Trước khi chọn tỷ lệ giữ, hãy viết được hai câu riêng biệt:

- “Tôi muốn tìm các span nào bằng truy vấn nào?”
- “Nếu một span khớp nhiều filter, filter nào phải có quyền quyết định trước?”

Ví dụ, yêu cầu “giữ trace checkout lỗi” còn quá rộng. Nó có thể mang một trong ba nghĩa:

| Nhu cầu vận hành | Đối tượng cần tìm | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Liệt kê request checkout bị lỗi | Entry span của `checkout-api` có trạng thái lỗi | Truy vấn trả về đúng entry span |
| Tìm lỗi của nhà cung cấp thanh toán | Span có thuộc tính nhà cung cấp và trạng thái lỗi | Truy vấn trực tiếp trả về span thanh toán |
| Tìm checkout có gọi thanh toán lỗi dù checkout đã phục hồi | Quan hệ giữa ít nhất hai span trong cùng trace | Truy vấn trace dùng đúng nguồn dữ liệu và đúng quan hệ |

Ba nhu cầu có thể cần những lựa chọn indexing khác nhau. Một tên filter giống với yêu cầu nghiệp vụ chưa chứng minh rằng filter đáp ứng được yêu cầu ấy.

## 2. Phân biệt các tập dữ liệu trước khi đọc kết quả

Dùng các thuật ngữ sau trong trao đổi giữa nhóm ứng dụng và nhóm nền tảng:

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| Span được tạo | Instrumentation đã ghi nhận một thao tác |
| Span được ingest | Dữ liệu đã đến tầng tiếp nhận APM của Datadog |
| Span được index | Span có mặt trong tập dữ liệu được giữ để phục vụ tìm kiếm theo retention |
| Span hiển thị trong trace | Span xuất hiện khi mở ngữ cảnh trace, chẳng hạn flame graph |
| Kết quả span query | Các span thỏa điều kiện trong nguồn dữ liệu đang truy vấn |
| Kết quả trace query | Các trace thỏa quan hệ giữa những span query thành phần |

Retention không khôi phục một span chưa từng đến Datadog. Vì vậy, một kiểm tra filter phải bắt đầu từ việc xác nhận dữ liệu đầu vào đã được ingest. Nếu trace context bị đứt giữa hai service, tăng retention của service đầu cũng không tự nối lại quan hệ cha con.

Trong Trace Explorer, Live Search và Indexed Data Search dùng các nguồn dữ liệu khác nhau. Live Search hiện cho phép tìm dữ liệu ingest trong cửa sổ gần thời gian thực; tìm dữ liệu indexed chỉ xét những span được giữ. Khi so sánh hai kết quả, ghi rõ chế độ và khoảng thời gian. [Tài liệu Trace Explorer của Datadog](https://docs.datadoghq.com/tracing/trace_explorer/).

Một thao tác tìm kiếm “không có kết quả” chỉ nói rằng truy vấn không tìm được đối tượng trong nguồn dữ liệu và ngữ cảnh hiện tại. Nó chưa đủ để kết luận request không xảy ra.

## 3. Filter khớp trước có quyền quyết định trước

Với các retention filter được áp dụng theo danh sách có thứ tự, span khớp một filter phía trên sẽ được filter đó quyết định giữ hoặc bỏ theo tỷ lệ. Custom filter phía dưới không tiếp tục nhận span đã được xử lý, kể cả khi span không được chọn giữ ở filter trước. Do đó, tỷ lệ của filter dưới không phải một lần “cứu” bổ sung cho phần bị loại ở filter trên. [Tài liệu Trace Retention của Datadog](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

Có thể mô tả ý nghĩa của danh sách custom filter bằng mã giả:

```text
for span in eligible_ingested_spans:
    for filter in enabled_filters_in_execution_order:
        if filter.query_matches(span):
            decision = select_with_filter_rate(span, filter.rate)
            record_decision(filter, span, decision)
            stop_evaluating_this_custom_filter_list(span)
```

Đây là mô hình giải thích thứ tự, không phải mã triển khai của Datadog. Nó cũng không mô phỏng toàn bộ Intelligent Retention, các filter đặc thù sản phẩm hoặc cách chọn mẫu nội bộ.

Hai hệ quả quan trọng khi đọc danh sách:

1. `match` và `retained` là hai sự kiện khác nhau. Span có thể khớp filter nhưng không được giữ do tỷ lệ.
2. Filter bao quát có thể che mất filter cụ thể. Một filter không index thêm span chưa chắc có query sai; các span mục tiêu có thể đã gặp filter trước.

Không suy ra rằng filter có tỷ lệ 0% sẽ xóa mọi bản sao trace khỏi hệ thống. Kết luận đó vượt ra ngoài hành vi của một danh sách custom filter, vì còn các cơ chế retention và lưu dữ liệu khác. Quy tắc giảm indexing cũng không thay thế việc kiểm soát dữ liệu nhạy cảm tại nguồn.

## 4. Ví dụ filter bao quát che filter lỗi

Giả sử nhóm muốn giữ 100% span lỗi của `checkout-api` trong production, đồng thời giữ khoảng 10% span còn lại của service này. Hai query minh họa là:

```text
# Lỗi checkout
service:checkout-api env:prod status:error

# Toàn bộ checkout trong production
service:checkout-api env:prod
```

Nếu đặt như sau:

| Vị trí | Filter | Tỷ lệ giữ span |
| --- | --- | --- |
| 1 | Toàn bộ checkout production | 10% |
| 2 | Lỗi checkout production | 100% |

Mọi span checkout production đều khớp vị trí 1. Lỗi cũng thuộc tập này, nên vị trí 2 không nhận lại những span lỗi bị bỏ ở vị trí 1. Nhãn “giữ lỗi 100%” vẫn có trên màn hình nhưng không có nghĩa mọi lỗi đầu vào được custom filter đó giữ.

Thứ tự phù hợp với ý định trên là:

| Vị trí | Filter | Tỷ lệ giữ span |
| --- | --- | --- |
| 1 | Lỗi checkout production | 100% |
| 2 | Toàn bộ checkout production | 10% |

Trong mô hình minh họa có 100.000 span đủ điều kiện, gồm 1.000 span lỗi và 99.000 span không lỗi:

```text
Thứ tự bao quát trước:
  Span lỗi được giữ kỳ vọng:     1.000 × 10% =    100
  Span không lỗi được giữ:      99.000 × 10% =  9.900
  Tổng kỳ vọng:                                10.000

Thứ tự lỗi trước:
  Span lỗi được giữ:             1.000 × 100% = 1.000
  Span không lỗi được giữ:      99.000 × 10%  = 9.900
  Tổng kỳ vọng:                                10.900
```

Đây là tính toán kỳ vọng của hai custom filter trong ví dụ, chưa cộng các nguồn indexing khác. Không dùng con số này làm cam kết số lượng chính xác cho một khoảng thời gian ngắn hay làm công thức tính hóa đơn. Các span trong cùng trace cũng có thể cùng chịu một quyết định chọn mẫu, nên không nên giả định mỗi span luôn là một phép thử ngẫu nhiên độc lập.

Điều đáng chú ý là đổi thứ tự vừa tăng khả năng điều tra lỗi vừa tăng lượng index kỳ vọng. Thứ tự là một phần của chính sách sử dụng dữ liệu, không phải chi tiết trình bày.

## 5. Thiết kế thứ tự từ mức ưu tiên thực tế

Một danh sách dễ giải thích thường đặt nhóm có ý định giữ đặc biệt trước nhóm bao quát hơn. Tuy nhiên, không có quy tắc máy móc rằng query dài nhất luôn đứng đầu. Cần xem tập giao nhau và mục tiêu vận hành.

Ví dụ chính sách:

| Thứ tự dự kiến | Nhóm span | Mục tiêu |
| --- | --- | --- |
| 1 | Lỗi cuối cùng của checkout production | Đủ mẫu để điều tra sự cố ảnh hưởng người dùng |
| 2 | Checkout production vượt ngưỡng chậm đã thống nhất | Điều tra độ trễ ngoài nhóm lỗi đã xử lý |
| 3 | Span thuộc luồng đối soát quan trọng | Giữ bằng chứng cho một quy trình cụ thể |
| 4 | Checkout production còn lại | Mẫu nền để so sánh hành vi thông thường |

Nếu một span vừa lỗi vừa chậm, nó được tính vào nhánh phía trên trong danh sách này. Không cộng riêng “số span lỗi được giữ” và “số span chậm được giữ” rồi mặc định hai tập không giao nhau.

Với mỗi filter, ghi lại:

- Query và thuộc tính mà query phụ thuộc.
- Loại span mục tiêu: entry span, client span, span nghiệp vụ hoặc toàn bộ trace khi có cơ chế phù hợp.
- Những filter phía trên có thể khớp cùng span.
- Lý do filter được đặt ở vị trí này.
- Người chịu trách nhiệm và thời điểm xem xét lại tỷ lệ.

Một thay đổi nhỏ như thêm `env:prod` vào filter trên có thể chuyển quyền xử lý của hàng nghìn span sang filter dưới. Vì vậy, khi xem xét thay đổi, đọc cả danh sách thực thi cùng trạng thái bật/tắt. Tên filter hoặc một ảnh chụp query riêng lẻ không đủ mô tả cấu hình.

## 6. Tìm kiếm span xét thuộc tính trên đối tượng đang khớp

Xét trace được ứng dụng minh họa phát ra:

```text
Trace T-42
└─ s1  checkout-api   POST /checkout
   ├─ s2  payments-api   charge
   │  └─ s3  payments-api   provider.call
   └─ s4  inventory-api  reserve
```

Các thuộc tính được gắn có chủ ý như sau; đây là fixture học tập, không khẳng định mọi SDK tự sinh các key này:

| Span | Thuộc tính liên quan |
| --- | --- |
| s1 | `service:checkout-api`, `env:prod`, `status:ok`, `business.flow:checkout` |
| s2 | `service:payments-api`, `env:prod`, `status:error`, `payment.provider:bank-a` |
| s3 | `service:payments-api`, `env:prod`, `status:error`, `dependency.kind:external-api` |
| s4 | `service:inventory-api`, `env:prod`, `status:ok`, `inventory.operation:reserve` |

Ví dụ query span:

```text
service:payments-api env:prod status:error @payment.provider:bank-a
```

Nếu s2 có thể tìm trong dataset đang chọn, đây là query phù hợp để tìm s2. Nhưng query sau không diễn đạt “checkout có payment provider bank-a ở một span con”:

```text
service:checkout-api @payment.provider:bank-a
```

Trong fixture, không span nào đồng thời có service `checkout-api` và thuộc tính `payment.provider:bank-a`. Việc hai thuộc tính xuất hiện ở hai vị trí khác nhau trong cùng trace không làm chúng trở thành thuộc tính của cùng một span.

Cú pháp Datadog dùng `@` cho span attribute thông thường; các thuộc tính dành riêng như `service`, `env`, `status` và `resource_name` có cách viết không cần tiền tố đó. Kiểm tra key thực tế trên span trước khi viết query. [Tài liệu Query Syntax](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/).

## 7. Nhìn thấy span trong flame graph chưa chứng minh span đó searchable

Giả sử s1 được index bởi một span-level filter, còn s2, s3 và s4 không có trong tập span indexed đang dùng để tìm kiếm. Người vận hành tìm được s1, mở trace, rồi nhìn thấy các span liên quan trong ngữ cảnh hiển thị. Từ đó không thể suy ra query trực tiếp vào thuộc tính chỉ có trên s2 sẽ trả về s2.

Datadog phân biệt ngữ cảnh hiển thị toàn trace khi mở một span được giữ với tập span được index để tìm kiếm. Vì vậy, “tôi đã nhìn thấy thuộc tính này khi mở trace” và “thuộc tính này nằm trên một span searchable” là hai bằng chứng khác nhau. [Tài liệu về ngữ cảnh hiển thị và tìm kiếm](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

Trong fixture này, ba kiểm tra có thể cho kết quả:

| Thao tác | Kết quả mong đợi theo giả định fixture |
| --- | --- |
| Tìm `service:checkout-api` trong Indexed Data | Có thể tìm s1 |
| Mở trace từ s1 | Có thể xem các span liên quan đã được thu thập |
| Tìm trực tiếp `@payment.provider:bank-a` trong Indexed Data | Không tìm s2 nếu s2 không được index bởi bất kỳ nguồn phù hợp nào |

Phải xác nhận giả định về indexing trước khi dùng fixture. Intelligent Retention hoặc filter khác có thể đã index s2, làm query thứ ba vẫn có kết quả. Điều đó không làm sai sự phân biệt giữa hiển thị và searchable; nó cho thấy có thêm một đường giữ dữ liệu cần được giải thích.

Ngữ cảnh trace cũng bị giới hạn bởi dữ liệu đã thu thập. Một span không được instrument, không truyền đến Datadog hoặc không liên kết đúng trace không tự xuất hiện chỉ vì root span được giữ.

## 8. Chọn span-level hay trace-level theo câu hỏi điều tra

Khi cần truy vấn riêng các lỗi provider, một filter nhắm đúng span mang `payment.provider` có thể đáp ứng yêu cầu. Khi cần đặt câu hỏi qua nhiều service trong cùng trace, hãy xem xét khả năng Trace Queries và nguồn dữ liệu mà tính năng đó hỗ trợ.

Datadog hiện hỗ trợ span-level retention và trace-level retention. Trace-level retention có thể index các span còn lại của trace được chọn; điều này mở rộng khả năng truy vấn nhưng cũng mở rộng lượng dữ liệu index. Trace Queries dùng các trace từ Intelligent Retention và trace-level retention, thay vì mặc định sử dụng mọi span được giữ riêng lẻ. [Tài liệu Trace Queries](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/).

Với T-42, có thể thiết kế câu hỏi dưới dạng:

```text
Span query a:
  service:checkout-api env:prod

Span query b:
  service:payments-api env:prod status:error @payment.provider:bank-a

Traces matching:
  a && b
```

Câu hỏi là: “Trong cùng trace có span checkout và span thanh toán lỗi với provider bank-a hay không?” Nếu cần quan hệ thượng nguồn, sử dụng toán tử quan hệ phù hợp được giao diện hỗ trợ thay vì chỉ kiểm tra cùng tồn tại.

Khi tổng hợp theo `business.flow`, cần chọn span query có thuộc tính này. Trong fixture, `business.flow` nằm trên s1 thuộc query a; nhóm dữ liệu từ query b theo thuộc tính đó sẽ không tự lấy giá trị từ s1. Hãy ghi rõ cả query dùng để chọn trace và nhóm span dùng làm đối tượng tổng hợp.

Không bật giữ toàn trace cho mọi service chỉ để giải quyết một thuộc tính đang đặt sai chỗ. Trước hết xác định câu hỏi cần một span hay nhiều span, rồi mới chọn mức mở rộng indexing tương ứng.

## 9. Đặt thuộc tính ở nơi hỗ trợ đúng truy vấn

Một thuộc tính hữu ích cho tìm kiếm phải xuất hiện trên đúng loại span mà nhóm định tìm. Đó là quyết định instrumentation, không chỉ là quyết định retention.

Ví dụ:

- `business.flow` trên entry span giúp tìm request theo luồng nghiệp vụ.
- `payment.provider` trên span thực hiện thanh toán giúp phân biệt provider khi điều tra lỗi.
- Một thuộc tính phân loại kết quả trên entry span giúp phân biệt request cuối cùng thất bại với request đã retry thành công.

Không mặc định rằng tag đặt ở root sẽ được sao chép sang mọi span con, hay metadata của span con tự xuất hiện trên root. Kiểm tra dữ liệu thực tế sau instrumentation và các bước xử lý đang áp dụng.

Với dữ liệu cần tìm kiếm, xác nhận ba điều:

1. Key có tồn tại trên span mục tiêu không?
2. Kiểu và giá trị có đúng với query không?
3. Span mục tiêu có được index trong dataset muốn sử dụng không?

Tạo facet không thay cho ba điều đó. Facet hỗ trợ cách tổ chức, hiển thị và phân tích thuộc tính; Datadog không yêu cầu tạo facet chỉ để tìm span bằng thuộc tính hoặc dùng thuộc tính trong retention filter. [Tài liệu Span Tags, Attributes, and Facets](https://docs.datadoghq.com/tracing/trace_explorer/span_tags_attributes/).

Chọn nhãn phân loại ổn định, có số lượng giá trị được kiểm soát. Không đưa payload thanh toán, số thẻ hoặc thông tin cá nhân vào span chỉ để làm query thuận tiện hơn. Nếu cần nhận diện một lần chạy thử, dùng mã thử nghiệm không mang dữ liệu thật và giới hạn vòng đời của nó.

## 10. Xây bộ ca kiểm tra theo giao nhau giữa filter

Đánh giá thứ tự bằng các trường hợp đầu vào cụ thể, không chỉ đọc tên filter. Bảng sau dùng chính sách lỗi trước, chậm sau, mẫu nền cuối:

| Ca | Service và môi trường | Trạng thái | Chậm? | Filter phải xử lý trước |
| --- | --- | --- | --- | --- |
| A | Checkout production | Lỗi | Có | Filter lỗi |
| B | Checkout production | Lỗi | Không | Filter lỗi |
| C | Checkout production | Thành công | Có | Filter chậm |
| D | Checkout production | Thành công | Không | Filter mẫu nền |
| E | Checkout staging | Lỗi | Có | Không khớp ba filter production trong fixture |
| F | Payments production | Lỗi | Có | Không khớp filter chỉ nhắm checkout |

Bổ sung các ca về thuộc tính:

| Ca | Dữ liệu thử | Điều cần phát hiện |
| --- | --- | --- |
| G | `payment.provider` chỉ ở span con | Query root kết hợp provider không khớp một span |
| H | Thuộc tính provider bị thiếu trên một nhánh retry | Query và filter phụ thuộc thuộc tính sẽ thiếu nhánh đó |
| I | Span được index riêng nhưng trace chưa thuộc dataset trace query | Tìm span được nhưng câu hỏi qua nhiều span có thể không có dữ liệu |
| J | Span xuất hiện trong Live Search nhưng không còn searchable ở Indexed Data | Cần kiểm tra retention sau khi đã xác nhận ingest |
| K | Filter ưu tiên bị tắt | Quyền xử lý chuyển sang filter enabled tiếp theo có query khớp |
| L | Query bao quát được đưa lên đầu | Ca lỗi/chậm có thể bị chặn trước filter chuyên biệt |

Với filter giữ dưới 100%, một request không được tìm thấy chưa chứng minh filter lỗi. Dùng một tập sự kiện đủ lớn để quan sát tỷ lệ, đồng thời dùng các ca giữ 100% có phạm vi nhỏ khi cần kiểm chứng xác định đường đi. Vẫn phải kiểm tra ingestion và nguồn giữ khác trước khi diễn giải kết quả.

## 11. Quy trình thay đổi có thể kiểm chứng

### Bước 1: Ghi nhận cấu hình và nhu cầu tìm kiếm

Lưu trong quy trình quản lý cấu hình hiện có tên, định danh filter, query, tỷ lệ, trạng thái và thứ tự thực thi. Ghi hai hoặc ba query đại diện mà người trực sự cố thực sự cần dùng.

Datadog có API quản lý retention filter và thao tác riêng để đổi thứ tự thực thi. Nếu tự động hóa, phải đưa thứ tự vào trạng thái cấu hình cần quản lý; tạo đủ filter chưa chứng minh chúng đang chạy theo đúng thứ tự. [Tài liệu API APM Retention Filters](https://docs.datadoghq.com/api/latest/apm-retention-filters/).

### Bước 2: Phân tích phần giao nhau

Với mỗi filter định sửa, liệt kê filter phía trên có thể bắt cùng span. Đặc biệt xem các query rất rộng như chỉ có `env:prod`, một service toàn bộ hoặc một wildcard không được giới hạn.

### Bước 3: Tạo dữ liệu mới có kiểm soát

Phát sinh fixture không chứa dữ liệu thật, đủ phân biệt ca lỗi, chậm, thành công và thuộc tính trên các span khác nhau. Ghi lại thời gian phát sinh cùng trace ID hoặc mã thử nghiệm để tìm lại.

### Bước 4: Kiểm tra đầu vào rồi kiểm tra indexing

Xác nhận span đã được ingest, xem key thực tế và cấu trúc trace. Sau đó kiểm tra trong nguồn Indexed Data đúng thời gian. Không chỉ mở trace từ một đường dẫn đã biết rồi xem đó là bằng chứng truy vấn thuộc tính thành công.

### Bước 5: Đối chiếu quyền xử lý và lượng sử dụng

Xem filter nào thực sự index dữ liệu, lượng tăng/giảm có phù hợp với việc chuyển quyền xử lý dự kiến không. Một filter phía dưới về 0 sau khi thêm filter trên là dấu hiệu cần giải thích, kể cả khi tổng lượng index toàn hệ thống vẫn trông bình thường.

### Bước 6: Xác nhận sau thay đổi và chuẩn bị khôi phục

Dùng trace mới phát sinh sau thời điểm áp dụng. Không kỳ vọng đổi filter sẽ tự index lại lịch sử đã bị bỏ. Giữ bản cấu hình trước đó để có thể trả lại query, tỷ lệ, trạng thái và thứ tự nếu xuất hiện khoảng trống điều tra hoặc lượng sử dụng vượt dự kiến.

## 12. Đọc số lượng theo đúng đơn vị và mẫu số

Không dùng thay thế lẫn nhau ba đơn vị: span, trace và request nghiệp vụ. Một request checkout có thể tạo hàng chục span; một trace có thể chứa nhiều span khớp cùng query; một luồng nghiệp vụ có thể trải qua nhiều trace nếu có bước bất đồng bộ.

Ví dụ hệ thống phát sinh 1.000 request, mỗi request có 20 span. Một thay đổi từ giữ một entry span sang index thêm các span khác của trace có thể tăng số span indexed nhiều lần dù số request điều tra được không tăng tương ứng.

Khi báo cáo, nên ghi rõ:

```text
Khoảng thời gian: 10:00–10:30
Phạm vi: env:prod, checkout-api
Đơn vị lưu lượng đầu vào: span đã ingest
Đơn vị sử dụng retention: span indexed
Đối tượng điều tra: request checkout lỗi
Nguồn truy vấn: Indexed Data, đúng query đã thống nhất
Phiên bản cấu hình filter: bản đã áp dụng trước khi tạo dữ liệu thử
```

Kết quả indexed ưu tiên lỗi và chậm là một mẫu đã được lựa chọn theo mục đích điều tra. Tỷ lệ lỗi trên mẫu này không tự đại diện cho tỷ lệ lỗi của toàn bộ traffic. Dùng nguồn metrics có mẫu số rõ ràng cho sức khỏe tổng thể, và dùng các span được giữ để tìm nguyên nhân cụ thể.

## 13. Các dấu hiệu cần điều tra

| Dấu hiệu | Giả thuyết nên kiểm tra | Bằng chứng cần lấy |
| --- | --- | --- |
| Filter lỗi 100% nhưng ít span lỗi được giữ bởi filter đó | Filter rộng phía trên đã xử lý span | Thứ tự enabled filter và ca giao nhau |
| Tìm được root, tìm thuộc tính con không thấy | Span con chỉ có trong ngữ cảnh hiển thị hoặc ngoài tập indexed | Span ID, thuộc tính thực tế và nguồn indexing |
| Query cùng service có kết quả, thêm thuộc tính là mất hết | Thuộc tính không nằm trên span của service đó hoặc giá trị khác | Chi tiết từng span của một trace mẫu |
| Live Search có dữ liệu, lịch sử không có | Span đã ingest nhưng không được retention chọn | Chế độ truy vấn, khoảng thời gian, cấu hình hiệu lực lúc phát sinh |
| Thêm facet nhưng vẫn không tìm được | Vấn đề nằm ở dữ liệu, query hoặc indexing | Key/kiểu/giá trị, span mục tiêu và nguồn dữ liệu |
| Đổi thứ tự làm lượng index tăng | Ngoại lệ giữ cao đã có quyền xử lý trước filter nền | Số span giao nhau và tỷ lệ của hai nhánh |
| Tìm span thành công nhưng trace query rỗng | Hai cách truy vấn dùng dataset hoặc quan hệ khác nhau | Nguồn trace query và hai span query thành phần |
| Kết quả khác dashboard hoặc monitor | Sản phẩm đang xét tập span hoặc điều kiện khác | Query đầy đủ, nguồn retention, cửa sổ thời gian |

Đừng sửa đồng thời instrumentation, tỷ lệ ingest và toàn bộ danh sách retention khi chưa có giả thuyết rõ. Thay đổi có phạm vi nhỏ giúp xác định nguyên nhân và giảm công sức khôi phục.

## 14. Bài thực hành

Dùng môi trường thử nghiệm để thiết kế ba filter cho checkout: lỗi, chậm và mẫu nền. Chọn một định nghĩa chậm cụ thể cho endpoint thử; đây là ngưỡng của bài tập, không phải ngưỡng phổ quát cho mọi service.

Thực hiện theo trình tự:

1. Vẽ trace qua checkout và payment, ghi thuộc tính trên từng span.
2. Viết query tìm entry span checkout và query riêng tìm payment error.
3. Lập bảng các span khớp một, hai hoặc ba filter.
4. So sánh hai thứ tự: mẫu nền trước và ngoại lệ trước.
5. Dự đoán filter có quyền xử lý từng ca trước khi quan sát.
6. Tạo dữ liệu mới, xác nhận ingest, rồi thử query trong nguồn indexed phù hợp.
7. Mở một trace từ span được tìm thấy và đối chiếu span hiển thị với span searchable.
8. Nếu tài khoản hỗ trợ, thử câu hỏi qua hai span bằng Trace Queries trên dataset tương ứng.
9. Ghi lượng sử dụng thay đổi và giải thích theo đơn vị span, thay vì chỉ đếm số trace nhìn thấy.

Bản ghi thực hành cần trả lời được: filter nào quyết định trước, span nào thực sự searchable, thuộc tính của query nằm ở đâu và chi phí indexing tăng vì lý do gì. Khi bốn câu hỏi này có bằng chứng cụ thể, chính sách retention mới trở thành một cấu hình mà nhóm vận hành có thể giải thích và kiểm chứng.