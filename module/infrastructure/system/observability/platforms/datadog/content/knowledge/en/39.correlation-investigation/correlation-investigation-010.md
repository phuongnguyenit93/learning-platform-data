# Ghi lại truy vấn, mốc thời gian và giới hạn dữ liệu điều tra

Một người điều tra tìm thấy nhóm request lỗi, chụp biểu đồ rồi gửi link “last 15 minutes”. Hai giờ sau, đồng nghiệp mở link và thấy dữ liệu bình thường. Kết quả ban đầu chưa chắc sai; phạm vi thời gian đã trượt sang khoảng khác. Nếu ghi thêm query, thời gian tuyệt đối, nguồn dữ liệu và cách đếm, nhóm có thể kiểm tra lại lập luận thay vì lặp lại toàn bộ cuộc tìm kiếm.

Ghi chép điều tra là một phần của việc sử dụng Datadog dựa trên dữ liệu. Nó giữ quan hệ giữa câu hỏi, phép truy vấn, quan sát và giới hạn; đồng thời giúp bàn giao giữa người trực ca, phát triển ứng dụng và đội nền tảng. Mục tiêu không phải chép mọi thao tác, mà là giữ đủ thông tin để người khác hiểu vì sao một kết luận được đưa ra và điều gì chưa được chứng minh.

Ví dụ xuyên suốt là `checkout-api` gọi `inventory-api` trong môi trường `prod`, với phản ánh đặt hàng chậm. Mọi thời điểm, ID và số liệu bên dưới là minh họa tự xây, không phải bằng chứng của một hệ thống thật.

## 1. Xác định một bản ghi điều tra cần giữ điều gì

Mỗi bằng chứng quan trọng nên có bốn phần gắn liền nhau:

```mermaid
flowchart LR
    Q["Câu hỏi"] --> S["Nguồn + query + thời gian"]
    S --> O["Quan sát"]
    O --> L["Giới hạn và cách diễn giải"]
    L --> N["Kết luận hiện tại / bước tiếp theo"]
```

Ví dụ câu “inventory gây checkout chậm” chưa đủ để bàn giao. Bản ghi có thể tiến thêm một bước:

| Phần | Nội dung minh họa |
| --- | --- |
| Câu hỏi | Trong request lỗi mẫu, checkout chờ ở đâu? |
| Phạm vi | Một trace đã liên kết với thao tác đặt hàng, env prod |
| Quan sát | Client span gọi inventory chiếm phần lớn khoảng xử lý checkout |
| Giới hạn | Chưa có server span inventory trong trace mẫu |
| Kết luận hiện tại | Ưu tiên kiểm tra đường gọi inventory; chưa xác nhận cơ chế chậm bên trong |
| Bước tiếp theo | Tìm log hoặc trace phía inventory bằng context đã xác minh |

Bản ghi này không chỉ lưu kết quả. Nó cho người tiếp nhận biết kết luận nằm ở mức nào và dữ liệu nào cần bổ sung.

Một gói bàn giao tối thiểu thường cần:

- Phản ánh hoặc mục tiêu điều tra và phạm vi nghiệp vụ.
- Organization/site, application hoặc service, env cùng các lát cắt liên quan.
- Cửa sổ thời gian tuyệt đối, múi giờ và thời điểm thực hiện truy vấn.
- Query chính xác, loại dữ liệu và cách hiển thị/tổng hợp.
- Một vài record hoặc trace mẫu có định danh và link được tạo từ giao diện.
- Quan sát, giả thuyết, kết luận đã xác nhận và những giới hạn riêng biệt.
- Câu hỏi còn mở, người hoặc nhóm tiếp tục và điều kiện kiểm tra tiếp.

Không cần lưu tất cả query thử sai. Giữ những query hỗ trợ một quan sát quan trọng, loại trừ một giả thuyết hoặc giải thích vì sao phạm vi được thay đổi.

## 2. Ghi đầy đủ thời gian, không chỉ ghi “lúc có lỗi”

Có ít nhất ba loại thời điểm cần phân biệt:

| Loại thời điểm | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| Thời điểm sự kiện | Request kết thúc lúc 07:10:31 UTC | Xếp diễn biến của hệ thống |
| Thời điểm dữ liệu đến/được tìm thấy | Record xuất hiện sau khi buffer gửi | Hiểu độ trễ thu thập và kết quả khác nhau giữa các lần đọc |
| Thời điểm người điều tra hành động | Query được chạy lúc 07:18 UTC | Ghi diễn biến của quá trình điều tra |

Không dùng thời điểm người điều tra phát hiện làm thời điểm bắt đầu sự cố nếu chưa có bằng chứng. Tương tự, thao tác rollback bắt đầu và lúc traffic phục hồi là hai mốc khác nhau.

### 2.1. Lưu cửa sổ tuyệt đối và múi giờ

Một cách ghi rõ ràng:

```text
Ngày: 2026-11-29
Cửa sổ sự cố: 07:05:00Z đến 07:20:00Z
Tương ứng local: 14:05:00+07:00 đến 14:20:00+07:00
Múi giờ tham chiếu: UTC
Cửa sổ so sánh trước đó: 06:50:00Z đến 07:05:00Z
```

Giữ một dạng chuẩn xuyên suốt, chẳng hạn ISO 8601 có `Z` hoặc offset. Có thể thêm giờ địa phương để người trực ca đọc nhanh, nhưng không để hai cách ghi không rõ múi giờ cạnh nhau.

Datadog phân biệt time frame trượt, tăng dần tới hiện tại và cố định. Ở dashboard, query chạy theo UTC còn lựa chọn thời gian gắn với múi giờ trình duyệt; cần kiểm tra thiết lập hiển thị khi chia sẻ. [Custom Time Frames](https://docs.datadoghq.com/dashboards/guide/custom_time_frames/).

“Past hour” phù hợp theo dõi trực tiếp, nhưng một bằng chứng sự cố cần mốc bắt đầu/kết thúc đã dùng tại lúc kiểm tra. Nếu đang quan sát liên tục, ghi cả thời gian chạy query và chuyển bản ghi quan trọng sang cửa sổ cố định trước khi bàn giao.

### 2.2. Tách cửa sổ dữ liệu khỏi thời điểm được xác nhận

Ví dụ lúc 07:12, người điều tra chưa thấy log kết thúc request; lúc 07:16 record mới xuất hiện do trễ chuyển dữ liệu. Không sửa ghi chép cũ thành “record luôn có ở đó”. Ghi bổ sung:

```text
07:12Z — Q2 chưa trả về event kết thúc trong phạm vi đã chọn.
07:16Z — Chạy lại Q2, thấy record có event timestamp 07:10:31Z.
Diễn giải — Kết quả ban đầu chưa đầy đủ do dữ liệu đến trễ; nguyên nhân trễ chưa xác định.
```

Điều này giữ được sự khác biệt giữa trạng thái hệ thống và trạng thái hiểu biết của nhóm.

### 2.3. Ghi độ chính xác của mốc

Một người dùng nói “khoảng 14 giờ” chỉ cho một mốc ước lượng. Graph rollup một phút có thể chỉ cho thấy thay đổi bắt đầu trong một bucket, không cho phép khẳng định giây chính xác. Log có millisecond vẫn có thể chịu clock skew giữa các máy.

| Bằng chứng | Cách ghi phù hợp |
| --- | --- |
| Phản ánh ước lượng | Khoảng 14:00–14:10, chưa có request ID |
| Bucket metrics một phút | Bắt đầu tăng ở bucket 07:08Z, chưa xác định giây |
| Event cụ thể | Timestamp của event, nguồn và ID |
| Hành động vận hành | Thời gian bắt đầu/kết thúc được hệ thống điều phối ghi |

Đừng tạo cảm giác chính xác bằng cách điền giây `00` cho mọi sự kiện rồi coi chúng là thời điểm đo được.

## 3. Giữ query như một phép kiểm tra có ngữ cảnh

Chuỗi query chỉ là một phần của phạm vi. Một người có thể sao chép đúng query nhưng chọn sai loại event, index, service operation hoặc application nên nhận kết quả khác.

Mẫu ghi một query:

```text
Mã tham chiếu: Q1
Câu hỏi: Có những event kết thúc giữ hàng lỗi nào trong cửa sổ sự cố?
Sản phẩm: Logs Explorer
Scope: organization/site đã xác nhận, env prod, service checkout-api
Thời gian: 2026-11-29 07:05:00Z → 07:20:00Z
Query: env:prod service:checkout-api @event:inventory_reservation_failed
Nguồn tìm: tập index đã chọn trong giao diện
Hiển thị: danh sách; sắp xếp theo thời gian tăng dần
Thực hiện lúc: 2026-11-29 07:24:00Z
Kết quả cần ghi: số record trong phạm vi và một log mẫu đã kiểm tra
```

`event` trong ví dụ là attribute do ứng dụng giả định cung cấp, không phải field bắt buộc mọi log tự có. Tên index, số record và link thật phải lấy từ hệ thống đang điều tra; không điền giả để mẫu trông hoàn chỉnh.

### 3.1. Giữ nguyên cú pháp đã chạy

Dùng code block để giữ dấu ngoặc, dấu quote và tên attribute chính xác:

```text
env:prod service:checkout-api @request_id:"req-demo-42"
```

Trong Logs Explorer, reserved attributes và attributes tùy chỉnh có cách tìm khác nhau; full-text và free-text cũng khác phạm vi. Vì vậy lưu đúng sản phẩm và query đã thực thi, không chỉ ghi “tìm timeout ở checkout”. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Nếu phải thay ID bằng placeholder trong tài liệu dùng rộng rãi, nói rõ đây là query mẫu và lưu liên hệ tới bằng chứng gốc ở nơi có quyền phù hợp. Query đã ẩn định danh có thể hữu ích cho runbook nhưng không tự tái tạo đúng một request lịch sử.

### 3.2. Đặt tên query theo câu hỏi

Một nhóm query nhỏ giúp người tiếp nhận hiểu quá trình thu hẹp:

| Mã | Mục đích | Phạm vi minh họa |
| --- | --- | --- |
| Q1 | Tìm event kết thúc lỗi | Service checkout, cửa sổ sự cố, event lỗi cụ thể |
| Q2 | Dựng diễn biến một request | Cùng env/service, ID của log mẫu, bỏ filter mức lỗi |
| Q3 | Kiểm tra dependency liên quan | Service inventory, ID/context đã xác minh, cùng thời gian |
| Q4 | So sánh nhóm bình thường | Cùng operation nhưng kết quả thành công, điều kiện gần tương đương |

Khi đổi query, ghi thay đổi mang ý nghĩa gì. Ví dụ bỏ `status:error` không phải nới lỏng tùy tiện; đó là bước để thấy log info/warn trước và sau lỗi. Chuyển từ một request sang toàn service là mở rộng đơn vị phân tích; không dùng số record của hai query như cùng một phép đếm.

Không cần giữ mọi lần gõ sai. Một query rỗng vẫn nên được lưu nếu nó làm rõ giới hạn, chẳng hạn “không tìm được log dependency bằng ID này; chưa xác nhận ID có được truyền sang dependency”. Điều đó ngăn người sau lặp lại cùng phép thử với kỳ vọng sai.

### 3.3. Ghi cả các bộ lọc ngoài thanh query

Những thành phần sau có thể làm tập dữ liệu khác đi dù chuỗi query giống nhau:

- Application hoặc loại RUM event đang được chọn.
- Log index, storage tier hoặc nguồn tìm kiếm được giao diện chọn.
- Chế độ live hoặc tìm kiếm dữ liệu được lưu của sản phẩm.
- Loại span, service/resource, primary tag và các lựa chọn trên APM.
- Template variables của dashboard/notebook và giá trị cụ thể đã chọn.
- Top N, sort order, group by và điều kiện loại một nhóm khỏi biểu đồ.

Chỉ ghi các lựa chọn thực sự có trong màn hình đang dùng. Không thêm một cấu hình sampling giả định vào ghi chép nếu chưa kiểm tra được; dùng “chưa xác nhận” và nêu ảnh hưởng tới suy luận.

## 4. Ghi cách tổng hợp, đơn vị và mẫu số

Một biểu đồ có tên “latency” chưa đủ để so sánh. Cần biết metric hoặc nguồn nào được đo, aggregation gì, nhóm nào, đơn vị gì và khoảng gộp thời gian.

| Thành phần | Ví dụ câu hỏi cần trả lời |
| --- | --- |
| Đơn vị quan sát | Request, span, log record, session hay user? |
| Không gian tổng hợp | Tổng/avg/max theo tất cả instance hay theo một host? |
| Thời gian tổng hợp | Bucket một phút, năm phút hay giá trị cả cửa sổ? |
| Statistic | Average, p95, count hay rate? |
| Đơn vị | Mili giây, giây, byte, phần trăm hay request/giây? |
| Mẫu số | Lỗi trên toàn service hay chỉ endpoint đặt hàng? |
| Trường hợp thiếu | Điểm không có dữ liệu được hiển thị như nào, có fill không? |

Datadog metric queries có aggregation; rollup xác định cách gộp các điểm theo thời gian và interval biểu diễn. Một cửa sổ rộng hơn có thể có độ phân giải khác. Vì thế lưu query cùng cấu hình tổng hợp, thay vì chỉ giữ hình dạng graph. [Rollup trong Datadog](https://docs.datadoghq.com/dashboards/functions/rollup/).

### 4.1. Ví dụ hai tỷ lệ cùng đúng nhưng khác câu hỏi

Giả sử trong một cửa sổ đã xác nhận:

```text
Toàn service: 10.000 request, trong đó 40 lỗi.
Endpoint đặt hàng: 100 request, trong đó 40 lỗi.
```

Tỷ lệ toàn service là 0,4%, còn tỷ lệ ở endpoint đặt hàng là 40%. Bản ghi cần nói rõ đang dùng mẫu số nào. “Lỗi 40%” mà không có endpoint và nguồn đếm dễ khiến người đọc nghĩ toàn hệ thống bị ảnh hưởng ở mức đó.

Tương tự, 40 log lỗi không tự thành 40 request lỗi. Một request retry có thể tạo nhiều log; một request khác có thể không được giữ log. Khi dùng count, ghi rõ count của cái gì và các điều kiện khiến nó không đại diện cho toàn bộ traffic.

### 4.2. Không so những phép đo khác nhau như một phép đo

Một trace có duration 8 giây là bằng chứng cho thực thi mẫu. P95 của request trong mười phút là mô tả phân bố của một tập dữ liệu. Average của CPU theo nhiều host là tín hiệu tài nguyên khác nữa. Chúng có thể hỗ trợ cùng cuộc điều tra, nhưng không được đổi tên thành “latency” rồi đặt cạnh nhau như các số có cùng ý nghĩa.

Khi so trước/sau, giữ cùng query, scope, đơn vị và cách tổng hợp nếu mục tiêu là so tác động của thời gian. Nếu cần thay scope để điều tra một nhóm cụ thể, ghi rõ thay đổi và đừng coi chênh lệch mới là chỉ do thời gian.

APM trace metrics và tập span tìm kiếm có cơ chế tính khác nhau. Hướng dẫn Datadog cũng lưu ý sampling ở OpenTelemetry SDK có thể ảnh hưởng dữ liệu dùng để tính metrics. Không suy ra mẫu số traffic chỉ từ số trace tìm thấy khi chưa biết đường thu thập. [Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/).

## 5. Xây timeline bằng chứng và timeline hành động

Một bảng timeline chung có thể chứa cả hai loại mốc, miễn là cột loại nêu rõ. Đừng để việc “đã thấy lỗi” bị đọc thành “lỗi bắt đầu”.

| Thời gian UTC | Loại | Nội dung minh họa | Bằng chứng | Giới hạn |
| --- | --- | --- | --- | --- |
| 07:05–07:06 | Quan sát hệ thống | Error rate endpoint bắt đầu tăng trong bucket | Graph với query và rollup đã ghi | Chưa xác định giây đầu tiên |
| 07:08 | Hành động vận hành | Rollout bắt đầu theo dữ liệu deployment | Event/hồ sơ phát hành | Chưa chứng minh rollout gây tăng lỗi trước đó |
| 07:10:31.890 | Quan sát hệ thống | Request mẫu kết thúc timeout | Log mẫu và context | Chỉ một request |
| 07:14 | Hành động điều tra | Q1 được chạy, chọn log mẫu | Bản ghi query | Là lúc kiểm tra, không phải lúc lỗi bắt đầu |
| 07:19 | Nhận định | Ưu tiên xem inventory | Q2/Q3 và trace mẫu | Chưa xác nhận nguyên nhân nội bộ |
| 07:25 | Hành động vận hành | Thay đổi giảm tải theo quy trình | Mã thay đổi hoặc event thực tế | Thời gian bắt đầu khác lúc hiệu quả |

Các mốc ở đây được cố ý dựng để chỉ ra một ràng buộc: error rate đã tăng trước rollout, nên không thể dùng riêng sự gần nhau về thời gian để kết luận rollout khởi phát lỗi. Nếu có nhiều thay đổi liên tiếp, giữ lại trình tự gốc thay vì chỉ lưu thay đổi vừa nhớ nhất.

### 5.1. Ghi các khoảng chưa biết

Có thể dùng khoảng thay cho một timestamp khi bằng chứng chưa cho phép chính xác hơn:

```text
Khởi phát: nằm trong 07:05–07:06Z theo graph 60 giây.
Log đầu tiên đã tìm thấy: 07:05:42.100Z trong tập index hiện tại.
Chưa biết: có lỗi trước mốc log đó nhưng không được giữ hay không.
```

“Log đầu tiên tìm thấy” khác “lỗi đầu tiên xảy ra”. Cách ghi này đặc biệt cần thiết khi query đã lọc theo service hoặc loại lỗi, vì loại khác có thể xuất hiện sớm hơn.

### 5.2. Không xếp mọi thứ thành chuỗi nhân quả

Hai log từ hai máy có timestamp gần nhau chưa đủ để tạo quan hệ A gây B. Trace context, message ID, parent-child relation hoặc một quy tắc điều phối đã biết giúp nối diễn biến. Ghi bằng chứng của phép nối, không chỉ timestamp.

Nếu clock skew chưa được xác nhận, đánh dấu độ bất định khi thứ tự rất sát nhau. Không sửa timestamp gốc để làm timeline “đẹp”; có thể thêm cột thời gian chuẩn hóa hoặc chú thích cách quy đổi mà vẫn giữ thời gian nguồn.

## 6. Lưu link, graph và mẫu dữ liệu đúng vai trò

Bốn hình thức thường bổ sung cho nhau:

| Hình thức | Giá trị | Giới hạn |
| --- | --- | --- |
| Link tới event/trace hoặc query | Cho phép đi sâu và kiểm tra dữ liệu | Phụ thuộc thời gian, quyền và dữ liệu còn được giữ |
| Query kèm scope bằng văn bản | Có thể hiểu và dựng lại cách tìm | Kết quả có thể thay đổi khi dữ liệu đến trễ hoặc hết retention |
| Ảnh/ảnh chụp graph phù hợp | Giữ hình dạng và trạng thái tại lúc xem | Không thay cho query hoặc dữ liệu chi tiết |
| Ghi nhận mẫu có ID và thuộc tính tối thiểu | Giữ bằng chứng được trích dẫn trong lập luận | Chỉ đại diện mẫu, cần phạm vi và nguồn gốc |

Dùng link được tạo từ giao diện thay vì tự ghép một URL chưa kiểm tra. Với trace, Datadog hướng dẫn mở **Open Full Page** để lấy permalink; header có ID và thời gian để đối chiếu. [Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Sau khi lưu, mở lại link và kiểm tra organization, thời gian, query, event cùng những filter quan trọng. Chia sẻ một link không làm thay đổi quyền truy cập của người nhận và không kéo dài retention của dữ liệu.

### 6.1. Saved View không phải bản chụp lịch sử cố định

Saved Views của Logs Explorer giữ query, hiển thị và các facet để quay lại ngữ cảnh. Tài liệu Datadog nêu chúng hướng tới live time ranges; fixed time ranges được chuyển khi lưu. Vì vậy không chỉ lưu tên Saved View để đại diện cho cửa sổ sự cố. [Logs Saved Views](https://docs.datadoghq.com/logs/explorer/saved_views/).

Có thể dùng Saved View làm lối tắt thao tác thường dùng, nhưng bản ghi điều tra vẫn phải có thời gian tuyệt đối và query của quan sát lịch sử. Kiểm tra link thực tế bằng lần mở lại để biết nó đang giữ hay trượt thời gian.

### 6.2. Notebook kết hợp lập luận với graph

Datadog Notebooks hỗ trợ văn bản, code block và graph cho investigation hoặc postmortem. Graph có thể dùng thời gian cục bộ hoặc liên kết thời gian chung của notebook; cần kiểm tra cấu hình này khi đặt nhiều nguồn cạnh nhau. [Datadog Notebooks](https://docs.datadoghq.com/notebooks/).

Ví dụ một bố cục phù hợp là: câu hỏi → scope → graph → quan sát → giới hạn → link mẫu. Nếu hai graph có local time frame khác nhau, phải ghi rõ trước khi so sánh. Một notebook chứa live graphs vẫn không tự trở thành bản sao lưu vĩnh viễn của tất cả record nguồn.

## 7. Ghi giới hạn dữ liệu ngay cạnh kết quả

Một đoạn “có thể chưa đủ dữ liệu” ở cuối tài liệu thường quá mơ hồ. Giới hạn nên nằm cạnh quan sát mà nó ảnh hưởng và nói rõ điều gì không được suy ra.

| Loại giới hạn | Ví dụ cách ghi | Ảnh hưởng tới kết luận |
| --- | --- | --- |
| Sampling | Tập trace tìm kiếm không được xác nhận là toàn bộ traffic | Không suy ra error rate toàn service từ số trace mẫu |
| Retention/indexing | Chỉ tìm trong tập log được lưu ở phạm vi đã chọn | Không xem kết quả rỗng là không từng có log |
| Instrumentation | Client span có, server span dependency chưa có | Chưa giải thích đầy đủ thời gian bên trong dependency |
| Quyền truy cập | Người điều tra chỉ thấy các index được cấp | Chưa kiểm tra phần dữ liệu ngoài quyền hiện tại |
| Parsing | Request ID còn trong message, chưa có attribute tương ứng | Query theo attribute chưa kiểm tra đúng tập mong muốn |
| Thời gian | Hai máy có độ lệch đồng hồ chưa xác nhận | Chưa chốt thứ tự sự kiện cách nhau rất ngắn |
| Cardinality/hiển thị | Bảng đang hiển thị Top N nhóm | Các nhóm không hiển thị chưa được loại trừ |
| Kết quả xuất/tải về | Chỉ giữ một trang hoặc một phần kết quả | Không gọi tập đó là toàn bộ record khớp |

### 7.1. Phân biệt dữ liệu được tạo, được nhận và được giữ

Với tracing, retention filters chọn dữ liệu giữ để tìm kiếm sau ingestion; chúng không thay thế cấu hình ingestion. Khi ghi kết quả trace search, xác nhận phạm vi dữ liệu đang tìm và cơ chế retention có liên quan. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

Một log có trace ID nhưng không có trace để mở có thể do trace không được nhận hoặc không được giữ. Bản ghi nên nói “chưa mở được trace tương ứng trong phạm vi hiện tại”, không viết “ứng dụng không tạo trace” khi chưa kiểm tra nguồn.

Với logs, index có retention và quota riêng. Ghi tập index đã chọn và khoảng lưu giữ được xác minh; không điền một retention mặc định chung cho mọi nguồn. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Nếu chưa xác định chính sách cho thời điểm sự cố, ghi đó là câu hỏi còn mở. Cấu hình hiện tại không luôn chứng minh cấu hình lịch sử; một thay đổi retention sau sự cố cũng không tạo lại dữ liệu chưa từng được giữ.

### 7.2. Phân biệt live stream với dữ liệu lịch sử

Live Tail hiển thị logs đang đi vào Datadog, gồm cả log không được index, và có thể sampling phần hiển thị khi lượng khớp lớn. Quan sát ở Live Tail cần được ghi đúng là một quan sát streaming, không phải phép truy vấn đầy đủ lịch sử. [Live Tail](https://docs.datadoghq.com/logs/explorer/live_tail/).

Ví dụ:

```text
L1 — Live Tail lúc 07:30–07:32Z thấy event dependency_timeout từ checkout-api.
Giới hạn — Chưa xác nhận mọi event trong luồng đều hiển thị; chưa chứng minh dữ liệu 07:10Z còn được lưu.
```

Đây là bằng chứng đường gửi hiện tại có hoạt động với mẫu đã thấy. Nó không phủ định khoảng trống thu thập lúc 07:10Z.

### 7.3. Ghi kết quả rỗng như một phép thử có điều kiện

Cách ghi quá mức:

```text
Inventory không có lỗi.
```

Cách ghi có thể kiểm tra:

```text
Q3 không trả log status:error của inventory-api trong 07:05–07:20Z,
ở tập index và quyền hiện tại. Chưa xác nhận service có ghi mức error
cho loại timeout này, và chưa kiểm tra log ngoài tập index đó.
```

Không cần liệt kê mọi khả năng lý thuyết. Ghi những giới hạn thực sự chưa được kiểm tra và có ảnh hưởng tới câu hỏi. Nếu đã xác nhận logging policy và độ bao phủ, bổ sung bằng chứng rồi thu hẹp giới hạn cho chính xác.

Datadog nêu restriction queries, quyền theo index, quota và timestamp là các nguyên nhân có thể làm log không xuất hiện. Dùng các hướng này để khoanh vùng khi cần, không mặc định một query rỗng là sự cố quyền. [Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/).

### 7.4. Không so số lượng giữa các nguồn có mẫu khác nhau

RUM session, APM request, span và log record là các đơn vị khác nhau. Retention của session chi tiết có thể khác phạm vi metrics được tạo từ dữ liệu nhận; với RUM without Limits, Datadog tách ingestion khỏi indexing. [RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

Một session có thể có nhiều request và mỗi request nhiều logs. Nếu nói “tìm được 20 session và 80 request lỗi”, cần giữ cả hai đơn vị, không đổi thành “100 người bị ảnh hưởng”. Chỉ ước tính phạm vi người dùng khi có phương pháp và dữ liệu phù hợp, kèm giới hạn của phép ước tính.

## 8. Tách quan sát, giả thuyết và quyết định

Ghi chép có thể chứa cả dữ liệu lẫn phán đoán, miễn là người đọc nhận biết được lớp nào đang được nói tới.

| Loại ghi nhận | Ví dụ | Điều cần kèm |
| --- | --- | --- |
| Quan sát | Trace mẫu có hai client spans gọi inventory | ID/link và scope |
| Suy luận | Retry đóng góp vào duration của request mẫu | Timeline và phần thời gian liên quan |
| Giả thuyết | Pool chờ có thể làm inventory phản hồi chậm | Phép kiểm tra tiếp và bằng chứng có thể bác bỏ |
| Quyết định | Chọn kiểm tra pool metrics trước | Người phụ trách và lý do ưu tiên |
| Hành động | Thay đổi cấu hình đã được áp dụng | Mốc thời gian và hồ sơ thay đổi thực tế |
| Kết quả xác minh | Tập request sau thay đổi giảm lỗi trong phạm vi đã xét | Query trước/sau, thời gian và giới hạn |

Nếu giả thuyết bị bác bỏ, giữ lại kết quả đủ ngắn để tránh lặp lại. Ví dụ: “H1 chưa được hỗ trợ: trong cùng region và operation, version cũ cũng có latency tương tự; chuyển sang kiểm tra dependency dùng chung.” Không xóa mọi dấu vết của H1 rồi để người mới thử lại từ đầu.

Khi kết luận thay đổi, ghi thời điểm và bằng chứng mới. Bản ghi trước có thể được đánh dấu đã thay thế, thay vì sửa nó như thể nhóm luôn biết kết quả cuối. Cách này giữ được diễn biến của quyết định và giúp tìm khoảng thiếu dữ liệu đã làm chậm điều tra.

### Phục hồi quan sát được khác nguyên nhân đã xác nhận

Sau một hành động, error rate có thể giảm cùng lúc traffic giảm hoặc một dependency tự hồi phục. Ghi “sau thay đổi, tỷ lệ lỗi giảm trong cửa sổ này” là quan sát; “thay đổi đã sửa nguyên nhân” cần chuỗi bằng chứng mạnh hơn.

Bàn giao phải phân biệt:

```text
Tình trạng hiện tại: tín hiệu tác động đã giảm theo query Q5.
Nguyên nhân: chưa xác nhận hoàn toàn.
Việc còn lại: kiểm tra cơ chế chờ và điều kiện tái diễn.
```

Như vậy nhóm có thể kết thúc phần khẩn cấp mà vẫn giữ công việc điều tra nguyên nhân cần thiết.

## 9. Mẫu bản ghi điều tra có thể dùng lại

Mẫu dưới là cấu trúc nội dung, có thể đưa vào công cụ ghi chép được nhóm sử dụng. Nó không phải payload API hay cấu hình Datadog tự thực thi.

```text
Tên điều tra:
  [triệu chứng + service hoặc luồng nghiệp vụ]

Phạm vi:
  Organization/site:
  Application/service/env:
  Resource, version, region hoặc instance nếu đã xác định:

Thời gian:
  Cửa sổ sự cố tuyệt đối và múi giờ:
  Cửa sổ so sánh:
  Thời điểm cập nhật bản ghi:

Câu hỏi chính:
  [điều cần xác minh]

Bằng chứng E1:
  Nguồn/sản phẩm và loại dữ liệu:
  Query cùng các lựa chọn ngoài thanh tìm kiếm:
  Thời gian đã chọn:
  Aggregation/group by/rollup/đơn vị nếu có:
  Quan sát:
  Link và ID mẫu:
  Giới hạn ảnh hưởng tới quan sát:

Timeline:
  [thời điểm] [loại: sự kiện/hành động/nhận định] [nguồn bằng chứng]

Giả thuyết:
  H1:
  Bằng chứng hỗ trợ:
  Phép kiểm tra hoặc điều có thể bác bỏ:
  Trạng thái hiện tại:

Kết luận:
  Đã xác nhận:
  Chưa xác nhận:
  Phạm vi không được suy rộng:

Bàn giao:
  Câu hỏi/bước tiếp theo:
  Người hoặc nhóm sở hữu:
  Dữ liệu có nguy cơ hết lưu giữ cần xử lý theo quy trình:
```

Một cuộc điều tra nhỏ không cần điền hàng chục trường không liên quan. Có thể gộp scope dùng chung ở đầu rồi chỉ ghi khác biệt trong mỗi bằng chứng. Khi có nhiều service, mỗi service vẫn có version và resource riêng; không dùng scope chung để vô tình áp một version frontend lên backend.

### Ví dụ một kết luận ngắn nhưng đầy đủ

```text
Trong 07:05–07:20Z, ở endpoint đặt hàng của checkout-api/prod,
Q1 tìm thấy nhóm event kết thúc timeout. E1 là một log mẫu, E2 là
trace liên quan đã đối chiếu bằng context. Request mẫu có hai attempt
chờ inventory trước khi thất bại.

Chưa xác nhận server-side diễn biến của inventory vì E2 chưa có server span.
Số log của Q1 không được dùng làm số người dùng lỗi. Bước tiếp theo:
nhóm sở hữu inventory kiểm tra operation tương ứng bằng context đã ghi.
```

Trong thực tế, bổ sung query, mốc thời gian, ID và link ở E1/E2. Đoạn kết luận giữ ngắn vì bằng chứng đã được mô tả ở phần tương ứng; không buộc người nhận đoán từ một ảnh hoặc một tên service.

## 10. Kiểm tra bản ghi trước khi bàn giao

Thực hiện một lần mở lại ở chế độ và quyền phù hợp, rồi kiểm tra khả năng đọc và truy vết. Đây là kiểm tra gói bằng chứng, không phải chạy lại vô hạn toàn bộ điều tra.

| Kiểm tra | Dấu hiệu đạt |
| --- | --- |
| Thời gian | Mở lại vẫn là cửa sổ sự cố đã ghi, múi giờ không mơ hồ |
| Scope | Service/env/application và nguồn tìm đúng |
| Query | Sao chép giữ nguyên cú pháp và thấy rõ field tùy chỉnh |
| Graph | Có đơn vị, statistic, group by và cách gộp cần thiết |
| Mẫu dữ liệu | Link/ID trỏ đúng record được viện dẫn, nếu dữ liệu còn được giữ |
| Lập luận | Quan sát và giả thuyết được phân biệt |
| Giới hạn | Không biến mẫu thành toàn bộ, không xem rỗng là bằng chứng tuyệt đối |
| Tiếp nhận | Bước tiếp theo và owner rõ, không chỉ ghi “tiếp tục theo dõi” |

Khi người nhận không mở được nguồn do quyền, giữ phạm vi chia sẻ theo quy trình của tổ chức. Chia sẻ một trích đoạn tối thiểu phù hợp hoặc đề nghị owner kiểm tra phần dữ liệu đó; không sao chép toàn bộ log nhạy cảm sang một nơi rộng quyền chỉ để vượt giới hạn truy cập.

Bản ghi điều tra thường chỉ cần service, timestamp, định danh kỹ thuật và thuộc tính liên quan. Không đưa API key, token, payload thanh toán hoặc dữ liệu cá nhân không phục vụ lập luận vào ví dụ chia sẻ. Nếu phải ẩn một giá trị, ghi rõ bằng chứng đã được rút gọn để người đọc biết giới hạn tái hiện.

## 11. Bài thực hành: để một người khác mở lại cuộc điều tra

Chọn dữ liệu thực hành hoặc một sự cố lịch sử có quyền truy cập. Không cần gây lỗi mới để thực hành ghi chép.

1. Chọn một câu hỏi hẹp, chẳng hạn một request timeout có retry hay không.
2. Ghi query, scope, thời gian tuyệt đối và thời điểm thực hiện.
3. Chọn một log hoặc trace mẫu, giữ ID cùng link từ giao diện.
4. Thêm một graph liên quan nếu nó giúp xác định phạm vi; ghi đơn vị và cách tổng hợp.
5. Viết một quan sát, một giả thuyết và ít nhất một giới hạn thực sự còn tồn tại.
6. Đổi trình duyệt/tab hoặc nhờ người khác có quyền phù hợp mở lại bằng bản ghi.
7. Ghi phần nào tái hiện được và điều gì khiến kết quả khác.

Thử thêm ba tình huống:

| Tình huống | Điều người học cần phát hiện |
| --- | --- |
| Link dùng last 15 minutes | Thời gian trượt không còn đại diện cửa sổ cũ |
| Graph và log dùng timezone khác | Cần quy đổi, không kết luận thứ tự từ giờ hiển thị mơ hồ |
| Query chỉ giữ error khi tìm timeline | Các bước info/warn bị loại, cần ghi thay đổi scope |

Nếu dữ liệu đã hết retention, mục tiêu không phải ép query cũ có kết quả. Kiểm tra bản ghi có còn cho biết đã quan sát gì, trên nguồn nào, bằng cách nào và kết luận bị giới hạn ra sao. Đây là lý do lập luận bằng văn bản cần đi cùng link.

## 12. Điều kiện hoàn tất việc ghi nhận

Có thể bàn giao khi người đọc hiểu được câu hỏi, dựng lại được phạm vi khi dữ liệu còn có sẵn, tìm được các mẫu được viện dẫn và biết phần nào chưa được xác nhận. Không cần một tài liệu dài nếu các thông tin cốt lõi đã rõ.

Một bản ghi hữu ích giữ đủ dấu vết để nối truy vấn với quan sát và nối quan sát với quyết định. Nó cũng giữ được giới hạn khi sampling, retention, quyền truy cập hoặc instrumentation chưa cho phép trả lời trọn vẹn. Nhờ vậy, điều tra tiếp theo bắt đầu từ bằng chứng đã biết thay vì từ sự tự tin không có nguồn gốc.
