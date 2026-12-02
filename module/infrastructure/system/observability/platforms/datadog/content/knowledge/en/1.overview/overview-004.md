# Phân biệt monitoring, observability và quy trình điều tra sự cố

Một cảnh báo “độ trễ API tăng cao” cho biết hệ thống cần được chú ý. Nó chưa trả lời được độ trễ ảnh hưởng đến khách hàng nào, phát sinh ở thành phần nào và hành động nào có thể khôi phục dịch vụ. Đó là khoảng chuyển tiếp từ phát hiện điều kiện bất thường sang điều tra hành vi thực tế của hệ thống.

Trong module Datadog, monitoring và observability cùng phục vụ vận hành dựa trên dữ liệu. Metrics giúp nhận biết phạm vi và xu hướng; logs mô tả các sự kiện; APM traces thể hiện những thao tác đã được instrument; dashboard và cảnh báo giúp đưa dữ liệu đến người xử lý. Bài học này tập trung vào cách sử dụng các khả năng đó trong một quy trình điều tra có lập luận.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vai trò của monitoring và observability bằng câu hỏi vận hành cụ thể.
- Mô tả mối liên hệ giữa cảnh báo, điều tra, giảm tác động và xác nhận phục hồi.
- Chuyển một nhận định ban đầu thành giả thuyết có thể kiểm tra.
- Chọn metrics, logs và traces phù hợp với từng câu hỏi điều tra.
- Tránh kết luận nguyên nhân chỉ từ sự trùng thời gian hoặc một mẫu dữ liệu.
- Ghi lại bằng chứng và khoảng trống dữ liệu để cải thiện khả năng quan sát.

Bạn chỉ cần hiểu khái niệm cơ bản về request, dịch vụ và thời gian phản hồi. Các mốc thời gian, số liệu và ngưỡng trong bài đều là ví dụ minh họa, không phải cấu hình khuyến nghị cho mọi hệ thống.

## 2. Monitoring theo dõi điều gì?

Monitoring là hoạt động thu thập và đánh giá các tín hiệu để theo dõi trạng thái hệ thống theo những điều kiện đã xác định. Những điều kiện đó có thể dựa trên ngưỡng cố định, xu hướng, mức nền hoặc logic khác phù hợp với dịch vụ.

Ví dụ:

- Tỷ lệ lỗi của API cao hơn mức đội vận hành chấp nhận.
- Hàng đợi có số lượng công việc tồn đọng tăng liên tục.
- Thời gian xử lý request vượt mục tiêu trong một khoảng đủ dài.
- Một thành phần không còn gửi heartbeat theo dự kiến.

Monitoring giúp trả lời các câu hỏi như “điều kiện này có đang xảy ra không?” hoặc “trạng thái đang thay đổi như thế nào?”. Một monitor trong Datadog là cơ chế đánh giá điều kiện trên dữ liệu sẵn có. Dashboard hiển thị dữ liệu để con người theo dõi và so sánh.

Không phải mọi biểu đồ đều cần tạo cảnh báo. Chỉ nên gửi thông báo cần người phản ứng khi có hành động rõ ràng và mức ưu tiên phù hợp. Một biến động hữu ích cho phân tích xu hướng chưa chắc cần đánh thức người trực.

### Theo dõi triệu chứng và theo dõi thành phần

Có thể phân biệt hai điểm xuất phát:

| Điểm xuất phát | Ví dụ | Giá trị | Hạn chế |
| --- | --- | --- | --- |
| Trải nghiệm hoặc kết quả dịch vụ | Người dùng chờ thanh toán quá lâu | Thể hiện tác động cần xử lý | Chưa chỉ ra thành phần gây vấn đề |
| Trạng thái thành phần | Pool kết nối gần cạn | Giúp phát hiện nguy cơ và định hướng điều tra | Chưa đủ để khẳng định khách hàng đang bị ảnh hưởng |

Một chương trình monitoring tốt thường cần cả hai. Tín hiệu về người dùng giúp xác định mức độ khẩn cấp; tín hiệu thành phần giúp hiểu giới hạn và đường xử lý.

## 3. Observability giúp hỏi sâu hơn như thế nào?

Observability là khả năng suy luận trạng thái và hành vi bên trong hệ thống từ dữ liệu hệ thống phát ra. Trong thực hành vận hành, khả năng này cho phép đặt các câu hỏi mới khi sự cố xuất hiện, thay vì chỉ nhìn các điều kiện đã được thiết kế trước.

Sau một cảnh báo độ trễ, người điều tra có thể hỏi:

- Chậm ở mọi route hay chỉ `POST /orders`?
- Chỉ production bị ảnh hưởng hay cả staging?
- Phiên bản mới có tỷ lệ request chậm cao hơn phiên bản cũ không?
- Thời gian tăng ở xử lý ứng dụng, gọi dịch vụ phụ thuộc hay chờ tài nguyên?
- Những request chậm có đặc điểm chung nào trong dữ liệu đã thu thập?

Khả năng trả lời phụ thuộc vào instrumentation, cấu trúc dữ liệu, tag, chất lượng timestamp, chính sách thu thập và thời gian lưu. Sở hữu nhiều log hoặc nhiều dashboard không tự đảm bảo trả lời được các câu hỏi trên.

### So sánh hai khái niệm

| Khía cạnh | Monitoring | Observability |
| --- | --- | --- |
| Trọng tâm thực hành | Theo dõi trạng thái và đánh giá điều kiện | Hiểu hành vi, phân tách phạm vi và kiểm tra giả thuyết |
| Câu hỏi thường gặp | Điều kiện cần chú ý có xảy ra không? | Vì sao xuất hiện hành vi này và cần kiểm tra gì tiếp? |
| Điểm bắt đầu | Một tín hiệu hoặc quy tắc đã biết | Một câu hỏi điều tra, có thể chưa được dự đoán trước |
| Kết quả hữu ích | Nhận biết và thông báo đúng lúc | Có bằng chứng để thu hẹp nguyên nhân và chọn hành động |
| Điều kiện chất lượng | Tín hiệu phù hợp, logic đánh giá đúng, thông báo có ích | Dữ liệu có ngữ cảnh, có thể kết nối và đủ chi tiết |

Đây là sự phân biệt về mục đích, không phải ranh giới cứng giữa các sản phẩm hay nhóm công việc. Cùng một biểu đồ độ trễ có thể dùng để theo dõi hàng ngày và kiểm tra một giả thuyết trong sự cố.

## 4. Ba lớp cần tách trong lập luận sự cố

Người điều tra thường mắc lỗi khi trộn triệu chứng, cơ chế và nguyên nhân vào cùng một câu. Tách ba lớp giúp biết mình đã chứng minh được điều gì.

### Triệu chứng

Là biểu hiện quan sát được, chẳng hạn P95 độ trễ tăng, tỷ lệ thanh toán thành công giảm hoặc hàng đợi tăng nhanh. Triệu chứng có thể gắn trực tiếp với tác động người dùng.

### Cơ chế gây chậm hoặc lỗi

Là cách hệ thống đi đến kết quả đó, chẳng hạn request phải chờ kết nối, một lời gọi bị timeout rồi retry, hoặc worker xử lý chậm hơn tốc độ nhận việc.

### Điều kiện khởi phát hoặc góp phần

Là những thay đổi hoặc trạng thái dẫn đến cơ chế trên, chẳng hạn cấu hình pool bị giảm, truy vấn mới tăng thời gian giữ kết nối, lưu lượng thay đổi hoặc dịch vụ phụ thuộc bị giới hạn.

Ví dụ:

```text
Triệu chứng:
P95 của API tạo đơn hàng tăng từ 400 ms lên 2.000 ms.

Cơ chế đang xem xét:
Request phải chờ lấy kết nối cơ sở dữ liệu.

Điều kiện khởi phát đang xem xét:
Phiên bản mới giữ kết nối lâu hơn do thêm một thao tác trong transaction.
```

Cả cơ chế và điều kiện khởi phát trong ví dụ đều cần bằng chứng. Một biểu đồ P95 tăng chưa chứng minh được hai nhận định còn lại.

Trong hệ thống phức tạp có thể có nhiều yếu tố góp phần. Việc tìm “một nguyên nhân gốc duy nhất” đôi khi làm bỏ sót các điều kiện như thiếu giới hạn retry, thiếu cảnh báo hoặc thiếu kiểm tra cấu hình.

## 5. Quy trình điều tra sự cố theo vòng lặp

Có thể dùng quy trình sau làm điểm bắt đầu:

```mermaid
flowchart TD
    A[Nhận tín hiệu] --> B[Xác nhận tác động và phạm vi]
    B --> C[Chọn ưu tiên giảm tác động]
    C --> D[Đặt giả thuyết]
    D --> E[Thu thập và đối chiếu bằng chứng]
    E --> F{Bằng chứng có ủng hộ?}
    F -->|Chưa đủ hoặc bác bỏ| D
    F -->|Đủ cho hành động phù hợp| G[Thực hiện hành động theo quy trình]
    G --> H[Xác nhận kết quả]
    H -->|Chưa phục hồi| B
    H -->|Đã phục hồi| I[Ghi nhận và cải thiện]
```

Các bước không nhất thiết diễn ra hoàn toàn tuần tự. Trong sự cố nghiêm trọng, một nhóm có thể giảm tác động trong khi nhóm khác tiếp tục kiểm tra giả thuyết. Mọi hành động thay đổi hệ thống vẫn phải tuân theo quyền hạn và quy trình của tổ chức.

### Bước 1: tiếp nhận và xác thực tín hiệu

Ghi nhận cảnh báo hoặc báo cáo ban đầu:

- Dịch vụ và môi trường được nhắc đến.
- Thời điểm phát hiện và khoảng thời gian có dấu hiệu bất thường.
- Điều kiện nào đã kích hoạt cảnh báo.
- Dashboard, truy vấn hoặc dữ liệu ban đầu đi kèm.

Kiểm tra tín hiệu có thực sự phản ánh hệ thống đang phục vụ người dùng hay không. Một dashboard lọc nhầm môi trường, một metric đổi đơn vị hoặc đường thu thập ngừng hoạt động có thể dẫn tới nhận định sai.

Không chờ có đầy đủ nguyên nhân mới tiếp nhận sự cố. Mục tiêu của bước này là xác nhận có vấn đề cần xử lý và biết phần nào còn chưa rõ.

### Bước 2: xác định tác động và phạm vi

Ưu tiên câu hỏi về kết quả dịch vụ:

- Ai bị ảnh hưởng và thao tác nào bị ảnh hưởng?
- Lỗi hoàn toàn, chậm hơn hay chỉ một phần chức năng suy giảm?
- Bắt đầu từ khi nào, còn tiếp diễn không?
- Ảnh hưởng toàn hệ thống hay một tập con?

Sau đó phân tách theo những chiều có dữ liệu đáng tin cậy: `env`, `service`, `version`, vùng chạy, route hoặc nhóm instance. Không chia nhỏ tùy ý tới mức mỗi nhóm còn quá ít mẫu để so sánh.

Phạm vi đúng giúp tránh hành động quá rộng. Nếu chỉ một phiên bản gặp vấn đề, dữ liệu theo phiên bản có thể hữu ích hơn một biểu đồ tổng toàn dịch vụ.

### Bước 3: cân nhắc giảm tác động sớm

Mục tiêu trước mắt của ứng phó sự cố là giảm ảnh hưởng đến người dùng. Tùy bối cảnh, đội vận hành có thể cân nhắc rollback, chuyển tải, tắt một tính năng, hạn chế công việc ít ưu tiên hoặc các hành động đã có trong runbook.

Trước khi hành động, cần biết:

- Bằng chứng nào khiến hành động này có khả năng giúp ích?
- Phạm vi thay đổi là gì và ai có quyền thực hiện?
- Có thể gây tác động mới nào?
- Dấu hiệu nào cho biết hành động thành công hoặc cần dừng?

Không coi tăng tài nguyên hoặc khởi động lại là phản xạ mặc định. Chúng chỉ phù hợp khi có cơ sở và đánh giá tác động tương ứng.

### Bước 4: đặt giả thuyết có thể kiểm tra

Một giả thuyết tốt gồm nhận định, dự đoán và dữ liệu cần xem.

```text
Nhận định:
Phiên bản 2.4.0 làm tăng thời gian chờ kết nối cơ sở dữ liệu.

Nếu đúng, kỳ vọng thấy:
- Request của phiên bản 2.4.0 có độ trễ cao hơn nhóm so sánh phù hợp.
- Có tín hiệu chờ kết nối hoặc pool chịu áp lực trong cùng khoảng thời gian.
- Traces được instrument phù hợp cho thấy phần thời gian chờ tăng.

Dữ liệu có thể bác bỏ hoặc làm yếu giả thuyết:
- Phiên bản cũ cũng chậm tương tự trong cùng điều kiện.
- Không có áp lực pool trong khi độ trễ nằm ở thao tác khác.
```

Tránh giả thuyết quá rộng như “Datadog có vấn đề” hoặc “database bị chậm”. Những câu này chưa chỉ rõ cần kiểm tra gì hoặc kết quả nào làm thay đổi nhận định.

### Bước 5: chọn tín hiệu theo câu hỏi

| Câu hỏi đang kiểm tra | Tín hiệu nên bắt đầu | Cần đối chiếu thêm |
| --- | --- | --- |
| Mức độ và xu hướng lỗi là gì? | Metrics về lỗi và lưu lượng | Định nghĩa lỗi, đơn vị, mẫu số, phạm vi thời gian |
| Độ trễ tập trung ở bước nào? | APM traces có thao tác liên quan | Tính đại diện của mẫu, phần chưa instrument, dữ liệu tổng hợp |
| Ứng dụng ghi nhận sự kiện gì? | Logs có cấu trúc | Timestamp, dịch vụ, phiên bản, request hoặc trace liên quan |
| Có liên quan tài nguyên không? | Metrics hạ tầng và thành phần | Các instance riêng, giới hạn tài nguyên, thao tác ứng dụng |
| Có trùng với thay đổi không? | Mốc triển khai và dữ liệu theo phiên bản | Thay đổi lưu lượng, phụ thuộc và cấu hình cùng thời điểm |

Không cần mở mọi loại dữ liệu cho mọi giả thuyết. Chọn dữ liệu có khả năng phân biệt giữa các lời giải thích đang cạnh tranh.

### Bước 6: đối chiếu và cập nhật nhận định

Với mỗi bằng chứng, ghi rõ nó đang cho biết điều gì và chưa cho biết điều gì. Một log timeout chứng minh ứng dụng ghi nhận timeout tại một điểm; nó không tự chỉ ra bộ phận nào ở phía dưới đã gây chậm.

Nếu bằng chứng mâu thuẫn, kiểm tra phạm vi trước khi tìm giải thích phức tạp. Có thể metric đang xem toàn bộ production trong khi trace được chọn thuộc staging hoặc một route khác.

Khi dữ liệu không đủ, ghi nhận giới hạn: thiếu span cho thao tác chờ, không có tag phiên bản, logs đã hết thời gian lưu hoặc trace không được giữ lại. Khoảng trống dữ liệu là một kết quả điều tra hữu ích, nhưng chưa phải bằng chứng ủng hộ bất kỳ nguyên nhân nào.

### Bước 7: xác nhận phục hồi bằng cùng thước đo tác động

Sau hành động, kiểm tra lại các tín hiệu từng thể hiện tác động:

- Độ trễ có trở về mức phù hợp không?
- Tỷ lệ hoặc số lỗi có giảm không?
- Lưu lượng có thực sự được xử lý hay chỉ giảm vì người dùng không tiếp tục thử?
- Hàng đợi và các hệ quả tích lũy có được giải quyết không?
- Có phát sinh tác động ở dịch vụ phụ thuộc không?

Một biểu đồ giảm về 0 có thể là phục hồi hoặc mất lưu lượng. Luôn đối chiếu với hoạt động thực tế và độ đầy đủ dữ liệu.

### Bước 8: lưu lại bài học và việc cần cải thiện

Sau khi ổn định, ghi lại chuỗi sự kiện, bằng chứng, hành động và kết quả. Phân biệt rõ điều đã xác nhận, giả thuyết còn mở và yếu tố góp phần.

Các việc cải thiện nên cụ thể và có người phụ trách, chẳng hạn thêm phép đo thời gian chờ pool, thống nhất tag phiên bản, sửa cảnh báo thiếu dữ liệu hoặc bổ sung hướng dẫn rollback. “Cần monitoring tốt hơn” chưa phải một đầu việc có thể xác nhận hoàn thành.

## 6. Kết nối dữ liệu trong Datadog mà không mất ngữ cảnh

Khi chuyển giữa dashboard, logs và APM traces, hãy giữ một “bộ tọa độ” điều tra:

```text
Khoảng thời gian:
Múi giờ:
Môi trường:
Dịch vụ:
Phiên bản hoặc nhóm instance:
Route hoặc loại công việc:
Đơn vị đang sử dụng:
```

Bộ tag `env`, `service`, `version` giúp thống nhất ngữ cảnh khi được áp dụng đúng trên các nguồn liên quan. Tên tag và giá trị phải nhất quán; việc hai nguồn đều có trường `service` chưa đủ nếu chúng đặt tên cùng một dịch vụ theo hai cách khác nhau.

### Thời gian

Logs, metrics và traces có thể có độ trễ tiếp nhận khác nhau. Đồng hồ nguồn sai hoặc cách diễn giải timestamp sai có thể làm sự kiện trông như xảy ra trước hoặc sau thực tế.

Khi chia sẻ bằng chứng, sử dụng mốc thời gian có múi giờ rõ ràng. Một ảnh chụp ghi “15 phút gần nhất” thường khó tái hiện hơn một khoảng thời gian tuyệt đối đã được ghi lại.

### Đơn vị và cách tổng hợp

Độ trễ có thể được biểu diễn bằng giây hoặc mili giây. Số lỗi có thể là tổng số trong cửa sổ hoặc tốc độ theo giây. Nhầm hai dạng biểu diễn sẽ dẫn tới nhận định sai về mức độ tác động.

Khi so sánh các nhóm, kiểm tra mẫu số và quy tắc tổng hợp. Nhóm có ít request có thể có tỷ lệ lỗi cao chỉ vì một số nhỏ sự kiện. Cần xem cả tỷ lệ và số lượng.

### Mức độ bao phủ

Trace chỉ thể hiện phần đã được instrument và thu thập. Logs có thể đã bị lọc. Metrics có thể đã được tổng hợp theo các chiều hạn chế. Cần biết những giới hạn này trước khi kết luận “không có sự kiện” hoặc “không có chậm ở thành phần đó”.

## 7. Tình huống minh họa: API đặt hàng chậm nhưng ít lỗi

Giả sử monitor về độ trễ báo cho nhóm thương mại điện tử. Trong cửa sổ đánh giá, P95 của API đặt hàng tăng từ khoảng 400 ms lên khoảng 2.000 ms. Tỷ lệ lỗi gần như không thay đổi.

### Ghi nhận ban đầu

```text
Tác động quan sát được:
Khách hàng chờ tạo đơn hàng lâu hơn.

Phạm vi hiện biết:
Production, service order-api, route POST /orders.

Điều chưa biết:
Ảnh hưởng mọi phiên bản hay chỉ phiên bản mới?
Thời gian tăng ở ứng dụng hay một dịch vụ phụ thuộc?
```

Việc tỷ lệ lỗi thấp không làm mất tác động của độ trễ. Mục tiêu dịch vụ có thể đã bị vi phạm dù request cuối cùng vẫn thành công.

### Thu hẹp theo phiên bản

Dashboard cho thấy phiên bản mới xuất hiện gần thời điểm độ trễ tăng. Khi phân nhóm, phiên bản mới chậm hơn. Đây là bằng chứng phù hợp với giả thuyết liên quan triển khai, nhưng phải kiểm tra các nhóm có nhận loại lưu lượng tương đương không.

Nếu phiên bản mới đang nhận riêng một nhóm request nặng hơn, chênh lệch độ trễ có thể có lời giải thích khác. Do đó, cần xem thêm route, loại công việc và điều kiện triển khai sẵn có.

### Kết hợp trace và log

Một số trace chậm có span gọi cơ sở dữ liệu dài. Logs cùng phạm vi ghi nhận thông báo chờ kết nối. Tín hiệu pool, nếu được thu thập, cho thấy kết nối thường xuyên được sử dụng hết trong khoảng sự cố.

Tập bằng chứng này làm giả thuyết chờ kết nối đáng tin hơn. Tuy nhiên, một span bao quanh lời gọi cơ sở dữ liệu có thể gộp nhiều loại thời gian. Cần biết instrumentation đo phần nào trước khi kết luận chính xác chờ xảy ra ở đâu.

### Chọn hành động và xác nhận

Nếu quy trình và bằng chứng cho phép, nhóm có thể rollback phiên bản mới. Sau đó kiểm tra độ trễ, lưu lượng, lỗi, pool và công việc tồn đọng.

Giả sử các tín hiệu trở lại mức phù hợp sau rollback. Có thể ghi nhận rollback đã đi kèm phục hồi và thay đổi phiên bản là một đầu mối mạnh. Kết luận về đoạn mã giữ kết nối quá lâu vẫn cần kiểm tra mã, cấu hình hoặc thử nghiệm có kiểm soát sau sự cố.

### Timeline ngắn

| Mốc minh họa | Điều quan sát hoặc hành động | Mức độ chắc chắn |
| --- | --- | --- |
| 09:00 UTC | Bắt đầu triển khai phiên bản mới | Có bản ghi triển khai |
| 09:04 UTC | Độ trễ tăng trong dữ liệu production | Có metric theo phạm vi xác định |
| 09:08 UTC | Monitor phát thông báo | Có thông báo ghi nhận |
| 09:12 UTC | Phát hiện nhiều trace chậm và log chờ kết nối | Có mẫu dữ liệu, cần đánh giá tính đại diện |
| 09:18 UTC | Rollback theo quy trình | Có bản ghi hành động |
| 09:24 UTC | Độ trễ và pool trở lại mức phù hợp | Có dữ liệu xác nhận trong cửa sổ theo dõi |

Phải ghi riêng thời điểm vấn đề bắt đầu, thời điểm cảnh báo và thời điểm con người nhận biết. Chúng phục vụ các câu hỏi cải thiện khác nhau.

## 8. Lỗi lập luận thường gặp

### “Xảy ra sau triển khai nên do triển khai”

Thời điểm trùng nhau tạo ra giả thuyết hợp lý. Cần thêm dữ liệu theo phiên bản, thay đổi cấu hình, phụ thuộc hoặc kết quả kiểm chứng để tăng độ chắc chắn.

### “CPU không cao nên hạ tầng không có vấn đề”

Độ trễ có thể liên quan đến chờ I/O, mạng, pool, giới hạn tài nguyên khác hoặc một instance riêng. Giá trị trung bình toàn nhóm có thể che điểm nóng.

### “Một trace chứng minh toàn dịch vụ đều như vậy”

Trace là một quan sát. Sampling, chính sách giữ dữ liệu và cách chọn mẫu có thể làm những trace nhìn thấy khác với toàn bộ lưu lượng. Cần đối chiếu nhiều mẫu và metrics có phạm vi rõ ràng.

### “Không thấy log lỗi nên ứng dụng không lỗi”

Có thể ứng dụng không ghi sự kiện đó, pipeline không nhận, bộ lọc loại bỏ, thời gian tìm sai hoặc dữ liệu hết thời gian lưu. Không có bằng chứng quan sát được không tự biến thành bằng chứng hệ thống khỏe.

### “Restart xong là đã tìm được nguyên nhân”

Restart có thể giảm tác động tạm thời, chẳng hạn giải phóng trạng thái tích lũy. Nó không giải thích đầy đủ vì sao trạng thái đó xuất hiện và có tái diễn hay không.

### “Thu thập thêm mọi thứ sẽ giải quyết lần sau”

Thêm dữ liệu thiếu mục đích có thể tăng chi phí và rủi ro lộ thông tin mà không trả lời câu hỏi còn thiếu. Nên bổ sung telemetry cụ thể gắn với khoảng trống đã phát hiện.

## 9. Chất lượng cảnh báo và khả năng điều tra cần được cải thiện cùng nhau

Nếu chỉ cải thiện cảnh báo, người trực có thể biết sự cố sớm hơn nhưng vẫn khó tìm nguyên nhân. Nếu chỉ bổ sung dữ liệu điều tra mà không có tín hiệu phát hiện phù hợp, tác động có thể kéo dài trước khi có người chú ý.

Một cải tiến có thể được đánh giá qua các câu hỏi:

- Người trực có nhận được cảnh báo khi cần hành động không?
- Thông báo có đúng dịch vụ, môi trường và người phụ trách không?
- Có thể đi từ cảnh báo đến dữ liệu cần thiết mà vẫn giữ đúng phạm vi không?
- Có đủ thông tin để phân biệt các giả thuyết quan trọng không?
- Runbook có giúp chọn hành động và xác nhận kết quả không?

Khi theo dõi thời gian phát hiện, tiếp nhận hoặc phục hồi, cần thống nhất định nghĩa điểm bắt đầu và kết thúc. Ví dụ, “thời gian phục hồi” có thể được tính từ lúc tác động bắt đầu đến khi trải nghiệm đạt mức chấp nhận được. Nếu các nhóm dùng định nghĩa khác nhau, việc so sánh các con số sẽ không có ý nghĩa rõ ràng.

Các chỉ số thời gian nên được đọc cùng mức độ tác động và bối cảnh. Một con số giảm chưa chắc chứng minh năng lực ứng phó tốt hơn nếu tập sự cố được so sánh đã khác.

## 10. Ghi chú điều tra có thể tái hiện

Một bản ghi ngắn nhưng có cấu trúc giúp người khác tiếp tục công việc và giảm việc lặp lại các giả thuyết đã kiểm tra.

```text
Tín hiệu ban đầu:
Tác động người dùng:
Dịch vụ / môi trường:
Khoảng thời gian và múi giờ:

Giả thuyết đang kiểm tra:
Dự đoán nếu giả thuyết đúng:
Bằng chứng ủng hộ:
Bằng chứng mâu thuẫn:
Khoảng trống dữ liệu:

Hành động đã thực hiện:
Người thực hiện / thời điểm:
Kết quả theo thước đo tác động:
Bước tiếp theo / người phụ trách:
```

Không đưa bí mật hoặc dữ liệu cá nhân không cần thiết vào ghi chú, log hay tag. Ưu tiên liên kết tới dữ liệu có kiểm soát quyền truy cập và ghi đủ ngữ cảnh để tái hiện phép xem.

Cũng cần phân biệt dữ liệu thực với diễn giải. Ví dụ, “P95 của nhóm A cao hơn nhóm B trong cửa sổ X” là quan sát; “nhóm A có lỗi trong thuật toán” là giả thuyết cần bằng chứng khác.

## 11. Bài tập thực hành tư duy

Bạn nhận được một cảnh báo rằng tỷ lệ gửi email thành công giảm. Hệ thống gồm API tiếp nhận yêu cầu, hàng đợi và worker gửi email. Dashboard CPU của worker vẫn bình thường.

Hãy viết một kế hoạch điều tra ngắn:

1. Định nghĩa rõ “thành công”: tiếp nhận yêu cầu hay email đã được nhà cung cấp chấp nhận?
2. Chỉ ra những câu hỏi xác định tác động và phạm vi cần trả lời đầu tiên.
3. Đặt hai giả thuyết có thể kiểm tra bằng dữ liệu, chẳng hạn hàng đợi tích lũy hoặc nhà cung cấp từ chối request.
4. Với mỗi giả thuyết, nêu dự đoán, tín hiệu cần xem và dữ liệu có thể làm giả thuyết yếu đi.
5. Chọn một hành động giảm tác động có điều kiện áp dụng và cách xác nhận kết quả.
6. Ghi một khoảng trống telemetry có thể cản trở điều tra.

Một bài làm đạt yêu cầu phải phân biệt được số yêu cầu đầu vào với kết quả gửi thực tế; không dùng CPU bình thường làm lý do loại bỏ mọi vấn đề ở worker; và có cách kiểm tra rằng hệ thống đã xử lý được công việc tồn đọng sau phục hồi.

## 12. Tự kiểm tra

1. Một dashboard và một monitor khác nhau ở vai trò sử dụng như thế nào?
2. Vì sao monitoring và observability cần được phát triển cùng nhau?
3. Đâu là khác biệt giữa triệu chứng, cơ chế và điều kiện khởi phát?
4. Cần giữ những ngữ cảnh nào khi chuyển từ metric sang log hoặc trace?
5. Vì sao cần ghi cả bằng chứng mâu thuẫn với giả thuyết?
6. Khi rollback đi kèm phục hồi, điều gì có thể kết luận và điều gì vẫn cần kiểm chứng?
7. Sau sự cố, làm thế nào biến “thiếu khả năng quan sát” thành một đầu việc cụ thể?

Khi trả lời, hãy sử dụng một dịch vụ quen thuộc để minh họa. Câu trả lời có giá trị vận hành khi nêu được dữ liệu cần xem, giới hạn của dữ liệu đó và quyết định tiếp theo mà bằng chứng có thể hỗ trợ.
