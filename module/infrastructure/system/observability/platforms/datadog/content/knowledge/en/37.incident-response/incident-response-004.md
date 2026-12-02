# Gắn graphs, logs, traces và thay đổi vào timeline

Một incident timeline hữu ích cho phép người tiếp nhận hiểu được hệ thống đã biểu hiện điều gì, đội ứng phó đã biết gì ở từng thời điểm và vì sao đã chọn một hành động. Chỉ đính kèm nhiều đường dẫn chưa tạo ra một hồ sơ điều tra rõ ràng.

Trong Datadog, timeline ghi lại hoạt động của incident theo thời gian. Responder note có thể chứa graph, link hoặc code; các cập nhật incident và hoạt động tích hợp cũng có loại ô riêng. [Incident Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/).

Bài học này hướng dẫn gắn graphs, logs, traces và thay đổi vào timeline với đủ ngữ cảnh để đọc lại. Tình huống xuyên suốt là checkout-api gặp lỗi khi tạo đơn hàng. Mọi số liệu, định danh và mốc thời gian của tình huống đều là ví dụ giả định; không có thao tác nào ở đây thay đổi một hệ thống thật.

## 1. Xem mỗi mục timeline như một phát biểu có bằng chứng

Một mục timeline tốt có thể trả lời năm câu hỏi:

1. Điều gì đã xảy ra hoặc đã được quan sát?
2. Nó xảy ra khi nào, và người ghi biết điều đó khi nào?
3. Phạm vi nào chịu ảnh hưởng?
4. Bằng chứng nào hỗ trợ phát biểu?
5. Điều gì vẫn chưa được xác nhận hoặc cần kiểm tra tiếp?

Ví dụ thiếu ngữ cảnh:

> Lỗi tăng. Xem dashboard.

Ví dụ có thể sử dụng:

> 09:07 UTC: Trong checkout-api/prod/region-a, tỷ lệ lỗi của thao tác tạo đơn tăng từ khoảng 0,2% lên 4,8% ở cửa sổ 09:02–09:07. Lượng yêu cầu vẫn xấp xỉ baseline. Graph G1 thể hiện tử số, mẫu số và tỷ lệ; chưa xác định nguyên nhân.

Ví dụ thứ hai chưa đưa ra kết luận nguyên nhân. Nó giúp người khác hiểu phát hiện và biết cần mở bằng chứng nào.

Tên G1 trong bài là nhãn do đội tự đặt để tham chiếu. Datadog không bắt buộc một hệ thống mã bằng chứng như vậy. Với incident nhỏ, một tiêu đề mô tả rõ đã đủ; với nhiều người điều tra, nhãn ngắn giúp tránh nhầm lẫn.

## 2. Chọn đúng vai trò cho từng loại bằng chứng

| Bằng chứng | Câu hỏi chính | Thông tin phải đi kèm | Giới hạn thường gặp |
| --- | --- | --- | --- |
| Graph | Biến động lớn đến đâu, bắt đầu khoảng nào? | Query, bộ lọc, cửa sổ, đơn vị, phép tổng hợp | Có thể che khuất khác biệt giữa các nhóm |
| Log | Ứng dụng hoặc thành phần ghi nhận gì? | Timestamp, service, loại lỗi, định danh liên quan | Một log không đại diện cho mọi yêu cầu |
| Trace | Một request đi qua đâu và mất thời gian ở đâu? | Trace ID, thời điểm, đường thực thi, span liên quan | Chỉ mô tả request và phần trace quan sát được |
| Thay đổi | Điều gì trong hệ thống đã được điều chỉnh? | Đối tượng, môi trường, giá trị trước/sau, nguồn | Gần triệu chứng không tự chứng minh nguyên nhân |
| Ghi chú hành động | Đội đã làm gì, tại sao? | Người thực hiện, phạm vi, thời điểm, kết quả | Cần tách dự định với việc đã hoàn tất |

Trong một ca thực tế, các loại này bổ sung nhau:

```text
Graph: tỷ lệ lỗi bắt đầu tăng.
Log: timeout xuất hiện ở thao tác đặt giữ hàng.
Trace: phần lớn thời gian nằm trong lời gọi inventory-api.
Thay đổi: cấu hình timeout được điều chỉnh trước đó.
Ghi chú: đội chọn kiểm tra cấu hình thực sự đang được nạp.
```

Chuỗi trên là một hướng điều tra. Đừng viết thành kết luận “cấu hình timeout gây lỗi” khi chưa xác nhận thời điểm áp dụng, phạm vi và cơ chế.

## 3. Chốt ngữ cảnh chung trước khi thu thập

Nếu bốn bằng chứng đến từ bốn phạm vi khác nhau, chúng có thể tạo ra một câu chuyện hợp lý nhưng sai.

Trong tình huống của bài, chọn ngữ cảnh ban đầu:

```text
Incident học tập: [TEST] Lỗi tạo đơn tăng
Service: checkout-api
Môi trường: prod
Khu vực: region-a
Thao tác: POST /orders
Cửa sổ: 2026-11-29 08:50–09:30 UTC
Múi giờ ghi timeline: UTC
Triệu chứng: lỗi timeout và độ trễ tăng
```

Các tag và tên thao tác ở trên chỉ là ví dụ. Khi làm với dữ liệu thật, sử dụng tên và thuộc tính đang có. Đặc biệt, trường khu vực hoặc tên endpoint có thể khác giữa metrics, logs và traces.

Mỗi lần chuyển sang công cụ khác, đối chiếu lại:

- Service có cùng ý nghĩa và cách đặt tên không?
- Môi trường có còn là production không?
- Khoảng thời gian có còn là cửa sổ cố định không?
- Bộ lọc endpoint hoặc version có bị mất không?
- Có vô tình chuyển từ một region sang toàn hệ thống không?

Nếu cần mở rộng phạm vi, ghi lý do vào timeline. Ví dụ: “Mở rộng sang inventory-api vì trace T1 cho thấy thời gian chờ tập trung ở lời gọi này”. Người đọc sẽ hiểu vì sao bằng chứng tiếp theo thuộc một service khác.

## 4. Phân biệt thời điểm xảy ra, phát hiện và ghi nhận

Một ghi chú được tạo lúc 09:12 có thể mô tả lỗi bắt đầu từ 09:03. Nếu chỉ thấy 09:12, người đọc có thể hiểu sai thời điểm ảnh hưởng.

Nên phân biệt:

| Thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Thời điểm sự kiện hoặc quan sát | Khi hệ thống tạo ra tín hiệu đang nói tới | Request lỗi lúc 09:03:18 |
| Thời điểm phát hiện | Khi đội hoặc công cụ nhận ra điều đáng chú ý | Người trực thấy graph lúc 09:07 |
| Thời điểm ghi nhận | Khi thông tin được thêm vào incident | Note được nhập lúc 09:12 |
| Thời điểm có hiệu lực | Khi thay đổi bắt đầu tác động | Cấu hình được tiến trình nạp lúc 09:01 |
| Khoảng chưa xác định chính xác | Khi chỉ biết sự kiện xảy ra trong một khoảng | Schema khác giữa hai lần thu |

Datadog cho phép tùy chỉnh timestamp của responder note khi tạo; tác giả có thể chỉnh nội dung, timestamp của note mình viết và sao chép liên kết tới một ô. [Responder notes](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/).

Khi đặt một note về quá khứ, giữ rõ ngữ nghĩa:

```text
Timestamp của mục: 09:03 UTC

Nội dung:
Quan sát hồi cứu, ghi nhận lúc 09:12 UTC.
Graph G1 cho thấy lỗi bắt đầu tăng trong bucket 09:03–09:04.
Chưa xác định chính xác request đầu tiên bị ảnh hưởng.
```

Không chỉnh thời gian để làm cho câu chuyện trông gọn hơn. Nếu chỉ biết theo bucket một phút, ghi độ chính xác đó. Nếu một bản ghi đến muộn, thời điểm tiếp nhận không thay thế thời điểm sự kiện.

Đối với mọi phép so sánh, dùng một múi giờ chính có nhãn rõ. Một thời điểm 16:03 giờ Việt Nam và 09:03 UTC là cùng một thời điểm; để cả hai không nhãn dễ tạo ra một khoảng trễ giả.

## 5. Gắn graph đang chứng minh một điều cụ thể

### 5.1. Chuẩn bị graph trước khi thêm

Chọn graph trả lời một câu hỏi cụ thể. Với lỗi tạo đơn, bộ ba ban đầu có thể là:

| Nhãn | Nội dung | Điều cần đọc |
| --- | --- | --- |
| G1 | Tỷ lệ lỗi cùng số request | Lỗi tăng có đi kèm thay đổi lưu lượng không? |
| G2 | Độ trễ theo endpoint hoặc nhóm phù hợp | Request nào bị chậm? |
| G3 | Thời gian hoặc lỗi tại dependency nghi vấn | Chờ tập trung ở thành phần nào? |

Trước khi thêm, xem lại đơn vị và phép tổng hợp. Một biểu đồ đếm lỗi không phải tỷ lệ lỗi. Một p95 của toàn service không phải p95 của riêng endpoint tạo đơn.

Nếu graph chỉ hiển thị tỷ lệ, hãy thêm thông tin mẫu số trong note hoặc một graph phù hợp đi kèm. Từ 1 lỗi trên 10 request đến 10 lỗi trên 100 request có cùng tỷ lệ nhưng có ý nghĩa khác nhau về khối lượng ảnh hưởng.

### 5.2. Thêm graph vào đúng incident

Ở graph trên dashboard, mở menu Export rồi chọn Add to incident để thêm vào incident đã có. Tùy chọn Declare incident dùng để khai báo incident từ graph; hãy chọn theo công việc đang thực hiện. [Widget graph menus](https://docs.datadoghq.com/dashboards/widgets/configuration/).

Sau khi chọn incident đích, mở timeline để xác nhận graph nằm đúng chỗ. Khi đang xử lý một incident đã được khai báo, việc chọn nhầm thao tác khai báo mới sẽ phân tán bằng chứng sang hai hồ sơ.

Trong note đi kèm, ghi phát hiện thay vì lặp lại tiêu đề widget:

```text
G1 — Lỗi tạo đơn tăng trong region-a

Phạm vi: checkout-api / prod / POST /orders.
Cửa sổ: 08:50–09:15 UTC; quan sát hồi cứu.
Tín hiệu: tỷ lệ lỗi tăng từ khoảng 0,2% lên 4,8%.
Mẫu số: lượng request trong khoảng tăng lỗi vẫn gần baseline.
Diễn giải: xác nhận triệu chứng; chưa quy cho deployment.
```

Graph có thể được thêm thành một ô riêng. Note giải thích có thể đứng cạnh đó và tham chiếu bằng tiêu đề hoặc liên kết ô, không cần giả định mọi giao diện đều đặt nội dung vào cùng một ô.

### 5.3. Chú ý thời gian và bộ lọc riêng của widget

Dashboard có thể chứa widget dùng Global Time và widget có khoảng thời gian riêng. Global time selector chỉ đồng bộ các widget sử dụng Global Time. [Time configuration của widget](https://docs.datadoghq.com/dashboards/widgets/configuration/).

Vì vậy, trước khi so hai graph cạnh nhau, đọc phạm vi thực sự của từng graph. Không dùng vị trí nằm cạnh nhau làm bằng chứng rằng chúng đang hiển thị cùng cửa sổ.

Tương tự, bộ lọc trên dashboard và điều kiện trong query có thể tạo ra phạm vi hẹp hơn điều người xem tưởng. Ghi lại những bộ lọc có ý nghĩa với kết luận thay vì chỉ nói “xem dashboard production”.

## 6. Dùng Clipboard để gom nhiều tín hiệu có chọn lọc

Datadog Clipboard là vùng thu thập cá nhân cho graph và link. Có thể sao chép graph qua menu Copy, mở Clipboard bằng Ctrl/Cmd + Shift + K, thêm URL bằng Add current page rồi xuất lựa chọn sang incident mới hoặc hiện có. Clipboard không tự sao chép query text hay event JSON; giới hạn hiện tại là 20 tín hiệu. [Datadog Clipboard](https://docs.datadoghq.com/dashboards/guide/datadog_clipboard/).

Quy trình dùng trong ca điều tra:

1. Chốt cửa sổ và bộ lọc của graph cần giữ.
2. Sao chép graph có ý nghĩa với phát hiện.
3. Thêm liên kết trang nguồn khi cần mở lại ngữ cảnh rộng hơn.
4. Chọn các tín hiệu cần đưa vào incident.
5. Chọn đúng incident đích và xác nhận kết quả trên timeline.
6. Viết một note giải thích mối liên hệ giữa các tín hiệu.

Clipboard là bước gom tạm. Hồ sơ chung của đội vẫn cần nằm trong incident hoặc tài liệu điều tra được liên kết rõ ràng.

Không gom mọi graph đã mở. Một số graph chỉ phục vụ thử bộ lọc hoặc đã bị loại khỏi giả thuyết. Đưa tất cả vào timeline khiến người đến sau phải lặp lại chính quá trình chọn lọc.

Nếu một bằng chứng bị loại vẫn có ý nghĩa, ghi một note ngắn về kết quả âm tính: “Không thấy mức tăng CPU trong cùng phạm vi; giảm ưu tiên giả thuyết CPU saturation”. Đây là kết quả điều tra, khác với việc lưu toàn bộ thao tác duyệt.

## 7. Gắn log dưới dạng tập kết quả và bản ghi đại diện

Một log riêng giúp đọc chi tiết; một tập kết quả giúp hiểu mẫu lặp lại. Khi có thể, gắn cả hai vai trò với nhãn rõ.

### 7.1. Chuẩn bị truy vấn có thể tái hiện

Ví dụ truy vấn ban đầu trong Log Explorer:

```text
service:checkout-api env:prod status:error
```

Các thuộc tính reserved như `service` và `status` không cần tiền tố `@`; thuộc tính tùy chỉnh có quy tắc truy vấn riêng. Kiểm tra tên trường thực tế trước khi thêm điều kiện cho endpoint hoặc loại exception. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Đặt cửa sổ cố định của ca điều tra. Sau đó thu hẹp theo lỗi đã quan sát, endpoint hoặc định danh liên quan. Không giả định log nào cũng có cùng tên thuộc tính.

Truy vấn rộng có thể trộn lỗi nền vốn có với lỗi mới. Truy vấn quá hẹp có thể bỏ sót lỗi nếu chỉ dùng một chuỗi thông báo đã thay đổi giữa các version. Note cần nói rõ điều kiện đang dùng.

### 7.2. Lưu liên kết view và log tiêu biểu

Log Explorer hỗ trợ Share View cho liên kết đến góc nhìn hiện tại. Một log riêng cũng có thể lưu vào notebook bằng Save to notebook; phần hiển thị dễ đọc được giữ trong notebook ngay cả khi log gốc hết retention. [Export Logs](https://docs.datadoghq.com/logs/explorer/export/).

Có thể dùng liên kết view trong responder note và liên kết tới log tiêu biểu nếu giao diện cung cấp. Nếu dùng notebook để giữ log, liên kết notebook và chỉ rõ ô chứa bằng chứng.

Đừng coi thao tác sao chép ở mọi nơi là cùng loại dữ liệu. Trong log side panel, Copy to clipboard sao chép JSON của log; Share Event là chức năng chia sẻ log cùng view. [Log Side Panel](https://docs.datadoghq.com/logs/explorer/side_panel/).

Khi mục tiêu là thêm bằng chứng vào timeline, xác định bạn đang có URL, JSON hay hình ảnh. Dán một khối JSON dài vào note không tự tạo ra liên kết có thể mở lại Log Explorer.

### 7.3. Mẫu note về log

```text
L1 — Mẫu lỗi timeout khi tạo đơn

Thời điểm log đại diện: 09:03:18 UTC.
Ghi nhận vào incident: 09:09 UTC.
Phạm vi tìm kiếm: checkout-api / prod, 09:00–09:10 UTC.
Truy vấn nền: service:checkout-api env:prod status:error
Bộ lọc bổ sung: theo các trường thực tế đã xác nhận trong Log Explorer.

Quan sát:
- Nhiều bản ghi có cùng nhóm timeout ở lời gọi inventory-api.
- Log đại diện có trace ID để kiểm tra request liên quan.
- Chưa dùng log count làm tổng số request lỗi của service.

Bằng chứng:
- Liên kết view đã cố định thời gian.
- Liên kết log hoặc ô notebook giữ bản ghi đại diện.
```

Một request có thể tạo nhiều log. Retry có thể tạo thêm bản ghi. Nếu cần số request lỗi, phải chọn nguồn đếm phù hợp và nêu định nghĩa thay vì mặc định số log bằng số request.

## 8. Gắn trace để giải thích đường thực thi

Trace View trình bày spans và metadata của một trace. Header có thông tin như trace ID, thời điểm bắt đầu và thời gian toàn trace; Open Full Page cho phép lấy URL trực tiếp để tham chiếu. Flame Graph hỗ trợ xem đường thực thi và nơi thời gian được sử dụng. [Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

### 8.1. Chọn trace có lý do

Một trace lỗi được chọn nên phù hợp với câu hỏi:

- Nằm trong cửa sổ tăng lỗi.
- Thuộc service, môi trường và thao tác đang điều tra.
- Có loại lỗi hoặc độ trễ tương ứng với triệu chứng.
- Có đủ spans để đọc phần đường thực thi liên quan.

Nếu có thể, chọn thêm trace thành công có điều kiện tương đối giống. Hai trace không tạo ra một phép thử thống kê, nhưng giúp hình dung sự khác biệt cần kiểm tra trên phạm vi rộng hơn.

Không chọn trace chỉ vì nó dài nhất rồi gọi nó là “request điển hình”. Hãy mô tả lý do chọn: “mẫu timeout có đường gọi tương tự nhóm lỗi đang quan sát”.

### 8.2. Ghi rõ span nào hỗ trợ phát hiện

Mẫu note:

```text
T1 — Request timeout có thời gian chờ ở inventory-api

Trace bắt đầu: 09:03:18 UTC.
Ngữ cảnh: checkout-api / prod / POST /orders.
Thời gian request quan sát được: 5,2 giây.
Span liên quan: lời gọi inventory-api, khoảng 4,9 giây.

Quan sát:
- Phần lớn thời gian request nằm trong lời gọi này.
- Có retry ở đường xử lý được ghi nhận.
- Chưa xác định inventory-api chậm do xử lý hay chờ dependency khác.

Bằng chứng:
- URL trace ở chế độ full page.
- Định danh span hoặc mô tả rõ span cần xem.
- Liên kết L1 nếu đã xác nhận cùng trace ID.
```

Các giá trị 5,2 và 4,9 giây là số minh họa. Không lấy tổng thời gian mọi span để suy ra thời gian request, vì spans có thể chạy đồng thời hoặc lồng nhau.

### 8.3. Phân biệt trace không tìm thấy với không có lỗi

Log có trace ID nhưng trace liên quan có thể không được ingest hoặc không còn được giữ do sampling. Logs và traces được lấy mẫu độc lập, nên liên kết thiếu không nhất thiết là lỗi cấu hình. [Logs và APM correlation](https://docs.datadoghq.com/logs/explorer/side_panel/).

Khi đó, ghi rõ:

> L1 có trace ID nhưng chưa mở được trace trong phạm vi lưu giữ đang có. Chưa thể xác nhận đường thực thi của request này từ APM.

Tiếp tục điều tra bằng những nguồn còn khả dụng. Không sửa note thành “request không có trace nên không có lỗi” và không dựng đường thực thi từ suy đoán.

## 9. Gắn thay đổi với đầy đủ đối tượng và ý nghĩa thời gian

Một change note cần đủ thông tin để xác định điều gì thực sự đổi:

| Thành phần | Ví dụ trong tình huống |
| --- | --- |
| Đối tượng | inventory-api |
| Môi trường | prod |
| Loại thay đổi | Cấu hình thời gian chờ tới database |
| Giá trị trước/sau | 2 giây → 500 mili giây |
| Nguồn xác nhận | Hệ thống quản lý cấu hình hoặc pipeline |
| Thời điểm thao tác | 09:00 UTC |
| Thời điểm có hiệu lực | Chưa xác nhận đầy đủ ở mọi instance |
| Người hoặc hệ thống thực hiện | Theo bản ghi nguồn |
| Liên kết | Change/event hoặc bản triển khai cụ thể |

Change Tracking có thể đưa thay đổi của service và dependency vào ngữ cảnh điều tra; bấm dấu mốc để mở chi tiết. Các nguồn và điều kiện thu thập khác nhau theo loại thay đổi. [Change Tracking](https://docs.datadoghq.com/change_tracking/), [Tracked Change Types](https://docs.datadoghq.com/change_tracking/change_types/).

Trong note, gắn liên kết tới thay đổi cụ thể nếu nguồn có URL ổn định. Có thể thêm link qua responder note thay vì giả định mọi loại change đều có một nút xuất trực tiếp sang incident.

Mẫu:

```text
C1 — Điều chỉnh timeout của inventory-api

Theo nguồn cấu hình, thao tác được ghi nhận lúc 09:00 UTC.
Phạm vi khai báo: inventory-api / prod / region-a.
Giá trị: 2 giây → 500 mili giây.
Chưa xác nhận thời điểm tất cả instance nạp cấu hình.

Liên quan đang kiểm tra:
- Triệu chứng bắt đầu sau mốc thao tác.
- Trace T1 cho thấy chờ và retry ở lời gọi inventory-api.
- Cần xác nhận giá trị runtime và lỗi phía dependency.

Kết luận hiện tại:
Thay đổi là một giả thuyết cần kiểm tra, chưa phải nguyên nhân đã xác nhận.
```

Nếu chỉ nhìn thấy thời điểm phát hiện qua thu thập định kỳ, ghi như vậy. Một mốc phát hiện không tự thay thế cho thời điểm thao tác hoặc thời điểm có hiệu lực.

## 10. Nối các bằng chứng bằng điều đã xác nhận

Giữa hai bằng chứng có thể có nhiều mức liên hệ:

| Cách nối | Mức liên hệ | Cách ghi |
| --- | --- | --- |
| Cùng trace ID đã xác nhận | Cùng tác vụ được định danh | “L1 thuộc trace T1” |
| Cùng service, endpoint và cửa sổ | Cùng phạm vi điều tra | “L1 phù hợp nhóm lỗi trong G1” |
| Cùng thời gian nhưng khác đối tượng | Gợi ý cần xem xét | “C1 xuất hiện gần triệu chứng; chưa xác nhận đường tác động” |
| Có cơ chế và kết quả can thiệp nhất quán | Hỗ trợ giải thích mạnh hơn | “Kết quả sau hoàn nguyên phù hợp giả thuyết về timeout” |

Đừng dùng cùng một cách diễn đạt cho mọi mức. Hai bản ghi xuất hiện trong một phút không đồng nghĩa chúng thuộc cùng request.

Với dữ liệu có định danh, giữ nguyên giá trị từ nguồn. Không tự rút ngắn trace ID trong truy vấn hoặc tự chuyển dạng số nếu chưa xác nhận cách hệ thống biểu diễn. Trong nội dung note có thể dùng nhãn T1 cho dễ đọc, nhưng liên kết phải trỏ tới đúng bằng chứng gốc.

Nếu hai nguồn không có khóa liên kết chung, diễn đạt phép ghép theo phạm vi:

> Trong cùng service, endpoint và cửa sổ, log timeout tăng cùng tỷ lệ lỗi. Chưa ghép được từng log với từng request lỗi.

Câu này vẫn hữu ích. Nó cho người tiếp nhận biết điều đã quan sát và điều còn thiếu mà không tạo ra một quan hệ giả.

## 11. Ghép một timeline mẫu từ phát hiện đến giảm tác động

Bảng sau minh họa hồ sơ mà đội có thể xây dựng. Cột “Ghi nhận” giữ lại lúc đội có thông tin; cột “Thời điểm nội dung” thể hiện thời gian được mô tả. Đây là cách trình bày học tập, không phải các field bắt buộc của Datadog.

| Thời điểm nội dung UTC | Ghi nhận UTC | Loại | Nội dung ngắn | Bằng chứng |
| --- | --- | --- | --- | --- |
| 09:00 | 09:14 | Thay đổi hồi cứu | Nguồn cấu hình ghi thao tác đổi timeout inventory-api | C1 |
| 09:03–09:04 | 09:07 | Quan sát | Lỗi tạo đơn bắt đầu tăng theo bucket graph | G1 |
| 09:06 | 09:07 | Phát hiện | Monitor cảnh báo cho group đang điều tra | Liên kết monitor |
| 09:07 | 09:07 | Điều phối | Incident học tập được khai báo | Bản ghi incident |
| 09:03:18 | 09:09 | Log hồi cứu | Timeout có định danh liên quan request | L1 |
| 09:03:18 | 09:11 | Trace hồi cứu | Request chờ ở lời gọi inventory-api | T1 |
| 09:15 | 09:15 | Xác nhận bổ sung | Đã xác nhận runtime ở nhóm instance bị ảnh hưởng dùng giá trị mới | Bằng chứng cấu hình runtime phù hợp |
| 09:16 | 09:16 | Quyết định | Chọn hoàn nguyên theo quyền và runbook của môi trường học tập | Note quyết định |
| 09:18 | 09:18 | Hành động | Hoàn nguyên được báo hoàn tất ở phạm vi đã xác định | Bản ghi thực hiện |
| 09:20–09:25 | 09:26 | Kết quả | Lỗi và độ trễ giảm trong khi lượng request còn tương đương | G4 |
| 09:26 | 09:26 | Đánh giá | Chuyển sang theo dõi kết quả, còn việc xác minh cơ chế chi tiết | Note tổng hợp |

Thay đổi lúc 09:00 chỉ được tìm thấy lúc 09:14. Việc bổ sung hồi cứu là bình thường; hãy giữ dấu vết này trong nội dung thay vì viết như thể đội đã biết từ đầu.

Có thể minh họa hai chuỗi song song:

```mermaid
flowchart LR
    C[Cấu hình thay đổi] --> S[Triệu chứng trong dữ liệu]
    S --> M[Monitor phát hiện]
    M --> D[Incident được khai báo]
    D --> L[Tìm log]
    L --> T[Đọc trace]
    T --> H[Kiểm tra giả thuyết]
    H --> A[Hành động theo runbook]
    A --> R[Đo kết quả]

    C -. Phát hiện hồi cứu .-> H
```

Mũi tên trong sơ đồ thể hiện trình tự làm việc của ví dụ. Nó không thay thế việc chứng minh cơ chế giữa thay đổi và triệu chứng.

## 12. Ghi quyết định và hành động để người khác không làm trùng

Giữa “đang cân nhắc hoàn nguyên” và “đã hoàn nguyên” có thể là nhiều phút, nhiều bước và nhiều người. Timeline cần phân biệt rõ các trạng thái đó.

Mẫu note quyết định:

```text
09:16 UTC — Quyết định giảm tác động

Quan sát:
G1 xác nhận lỗi tăng; L1 và T1 cùng hướng tới inventory-api.
C1 đã được đối chiếu với giá trị runtime ở nhóm bị ảnh hưởng.

Giả thuyết được ưu tiên:
Timeout mới có thể làm tăng lỗi và retry ở đường tạo đơn.

Hành động dự kiến:
Hoàn nguyên cấu hình trong phạm vi đã xác nhận, theo runbook được phép.

Người thực hiện:
Theo phân công của incident.

Cách đánh giá:
Theo dõi số request, tỷ lệ lỗi, p95 và lỗi dependency cùng phạm vi.
Chưa coi đây là nguyên nhân gốc cuối cùng.
```

Mẫu note thực hiện:

```text
09:18 UTC — Hoàn nguyên được báo hoàn tất

Đối tượng: inventory-api / prod / region-a trong tình huống học tập.
Giá trị sau hành động: theo bản ghi thực hiện.
Nguồn xác nhận: liên kết thay đổi và xác nhận áp dụng runtime.
Việc tiếp theo: quan sát cửa sổ sau hành động; chưa kết luận phục hồi.
```

Nếu hành động chỉ hoàn tất ở một phần instance, ghi rõ phần đó. Cụm từ “đã rollback” quá rộng có thể khiến người tiếp nhận tưởng toàn bộ fleet đã quay lại trạng thái trước.

Nếu hành động thất bại, giữ kết quả thất bại trong timeline và ghi bước tiếp theo. Đó là thông tin cần thiết để tránh người khác thử lại cùng thao tác mà không biết đã có vấn đề.

## 13. Gắn graph sau hành động để chứng minh kết quả

Hành động hoàn tất không tự chứng minh tác động đã giảm. Cần thêm bằng chứng sau hành động.

Ví dụ số liệu tổng hợp theo các cửa sổ:

| Cửa sổ UTC | Tổng request tạo đơn | Request lỗi | Tỷ lệ lỗi | p95 minh họa |
| --- | ---: | ---: | ---: | ---: |
| 08:55–09:00 | 6.000 | 12 | 0,20% | 450 ms |
| 09:02–09:07 | 6.250 | 300 | 4,80% | 4.800 ms |
| 09:20–09:25 | 6.120 | 18 | Khoảng 0,29% | 520 ms |

Các giá trị của bảng là dữ liệu giả định. Mỗi phân vị là giá trị của chính cửa sổ và phạm vi đang xét; không lấy trung bình các p95 để tạo p95 tổng hợp.

Từ bảng, có thể ghi:

> Trong cửa sổ 09:20–09:25 UTC, tỷ lệ lỗi giảm về khoảng 0,29% với 6.120 request. Độ trễ p95 giảm còn 520 ms. Kết quả phù hợp với việc giảm tác động sau hoàn nguyên; tiếp tục theo dõi để xác nhận độ ổn định.

Không nên ghi “đã hết lỗi” khi vẫn còn 18 lỗi, hoặc “đã trở lại hoàn toàn baseline” khi chỉ có một cửa sổ quan sát và giá trị còn khác trước.

Một graph G4 cho phần sau hành động nên giữ:

- Cùng service, môi trường và endpoint với G1.
- Cửa sổ thể hiện cả trước và sau hành động.
- Mốc hành động được giải thích rõ trong note.
- Lượng request để đánh giá mẫu số.
- Định nghĩa lỗi và phép tổng hợp nhất quán.

Nếu đổi bộ lọc giữa trước và sau, ghi lý do và giới hạn. Một biểu đồ toàn service trước hành động và một biểu đồ chỉ nhóm request thành công sau hành động không tạo ra phép so sánh hợp lệ.

## 14. Giữ timeline ngắn đủ đọc mà vẫn có chiều sâu

Timeline cần diễn biến chính; chi tiết có thể nằm trong graph, trace, notebook hoặc hệ thống nguồn được liên kết.

Một cách tổ chức:

| Nơi lưu | Nội dung phù hợp |
| --- | --- |
| Timeline | Phát hiện, quyết định, hành động và kết quả theo thời gian |
| Graph hoặc explorer | Truy vấn và góc nhìn dữ liệu cần mở lại |
| Trace | Đường thực thi của request được chọn |
| Notebook điều tra | Phân tích dài, nhiều mẫu hoặc phép so sánh |
| Hệ thống thay đổi | Artifact, diff, pipeline và thông tin áp dụng |

Khi một note quá dài, chia theo mục đích. Ví dụ, note đầu nêu quan sát và bằng chứng; note tiếp ghi kết quả kiểm tra giả thuyết. Tránh chia chỉ để tạo nhiều mục nhưng không có thêm thông tin.

Nếu có mười trace giống nhau, một note có thể giải thích mẫu chung và liên kết vài trace đại diện, đồng thời lưu tập truy vấn để mở rộng. Không nhất thiết thêm mười mục riêng làm gián đoạn dòng sự kiện.

Khi một giả thuyết bị loại, thêm lý do:

```text
09:13 UTC — Giảm ưu tiên giả thuyết CPU saturation

Trong cùng service và cửa sổ, chưa thấy mức tăng CPU phù hợp triệu chứng.
T1 tập trung thời gian ở lời gọi dependency.
Tiếp tục kiểm tra timeout và dependency; chưa loại mọi vấn đề tài nguyên.
```

Kết quả âm tính có giá trị khi nó giúp đội tránh điều tra lại một hướng đã được kiểm tra trong cùng điều kiện.

## 15. Hiểu bằng chứng được giữ lại theo hình thức nào

Một liên kết, một hình ảnh và dữ liệu gốc không có cùng khả năng sử dụng.

| Hình thức | Giữ được | Không nên mặc định |
| --- | --- | --- |
| URL tới graph hoặc explorer | Điểm mở lại ngữ cảnh | Dữ liệu gốc tồn tại vô thời hạn |
| Ảnh graph | Hình dạng đã chụp | Có thể drill down như dữ liệu sống |
| URL trace | Định danh và đường mở trace | Trace luôn còn đủ spans |
| Trích log trong notebook | Phần hiển thị được lưu | Toàn bộ chỉ mục và mọi bản ghi liên quan đã được lưu |
| Note tóm tắt | Quan sát và cách diễn giải | Tự thay thế nguồn dữ liệu chi tiết |

Theo tài liệu Datadog, graph cell có tương tác đầy đủ trong 24 giờ sau khi thêm; sau đó được thay bằng ảnh tĩnh. Lưu graph qua share URL phụ thuộc thiết lập tổ chức. Timeline cũng hỗ trợ thêm ảnh. [Graph cells và images](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/).

Vì vậy, ghi lại những thông tin đọc được có ý nghĩa ngay trong note: cửa sổ, bộ lọc, giá trị nổi bật và giới hạn. Đừng để kết luận phụ thuộc hoàn toàn vào thao tác hover sẽ không còn như lúc điều tra.

Nếu lưu ảnh, giữ nhãn trục, đơn vị, chú giải và khoảng thời gian. Một ảnh chỉ chứa đường biểu diễn có thể đẹp nhưng khó hiểu sau vài ngày.

Với log tiêu biểu, có thể dùng tính năng lưu vào notebook khi phù hợp chính sách dữ liệu. Việc giữ một bản ghi đại diện phục vụ phân tích không có nghĩa phải xuất toàn bộ log của một service.

Không đổi cấu hình thu thập hoặc retention chỉ để mọi bằng chứng đều “đẹp”. Nếu dữ liệu cần thiết chưa có, ghi rõ khoảng trống và đề xuất bổ sung có mục tiêu sau khi hiểu câu hỏi.

## 16. Khi một liên kết không mở được

Có nhiều nguyên nhân khác nhau:

- Người xem thiếu quyền đối với nguồn.
- Liên kết trỏ sai site hoặc sai tài nguyên.
- Cửa sổ tương đối đã trôi khỏi thời điểm sự cố.
- Dữ liệu chi tiết đã hết thời gian lưu giữ.
- Truy vấn phụ thuộc bộ lọc không được giữ trong URL.
- Trace không còn được giữ hoặc không có đủ phần dữ liệu cần xem.

Cách ghi vào hồ sơ phụ thuộc điều đã xác nhận:

```text
L1:
Người ghi đã đọc được log lúc 09:09 UTC.
Liên kết hiện không trả về bản ghi trong phạm vi truy cập đang có.
Còn phần trích phù hợp trong notebook N1.
Chưa xác định do retention hay quyền truy cập.
```

Đừng ghi “log đã bị xóa” nếu chưa có bằng chứng về việc xóa. Đừng kết luận “không có sự kiện” chỉ vì một URL không trả kết quả.

Khi người tiếp nhận có quyền khác, note mô tả trở nên quan trọng hơn. Nó cho phép hiểu phát hiện, còn việc cấp quyền hoặc tìm nguồn thay thế được xử lý theo cơ chế của tổ chức.

Trước khi kết thúc phiên điều tra của mình, mở lại liên kết từ timeline để kiểm tra nó trỏ đúng đối tượng và thời gian. Đây là xác nhận khả năng sử dụng của hồ sơ, không phải yêu cầu mỗi người phải tải lại toàn bộ dữ liệu.

## 17. Sửa thông tin sai mà không làm mất quá trình nhận biết

Trong incident đang diễn ra, giả thuyết thay đổi là bình thường. Điều quan trọng là người đọc phân biệt “đội từng nghĩ” với “đội đã xác nhận”.

Ví dụ một note lúc 09:10 ghi:

> Nghi ngờ bản triển khai checkout-api mới gây tăng lỗi.

Sau đó tìm được bằng chứng timeout của inventory-api. Nên thêm mục:

```text
09:15 UTC — Cập nhật giả thuyết

Note lúc 09:10 là giả thuyết ban đầu.
Hiện ưu tiên kiểm tra thay đổi timeout inventory-api vì C1 và T1.
Chưa xác nhận bản triển khai checkout-api là nguyên nhân.
```

Nếu sửa lỗi đánh máy hoặc URL nhầm trong note mình viết, giữ cho nội dung cuối chính xác. Nếu sửa một khẳng định có ý nghĩa với quyết định đã đưa ra, nên mô tả rõ việc đính chính để người đến sau hiểu diễn biến nhận thức.

Không viết lại toàn bộ timeline như thể đội biết nguyên nhân từ phút đầu. Một hồ sơ như vậy làm mất thông tin về phát hiện, phối hợp và lý do các bước trước đó được chọn.

Cũng không dùng timestamp của note để điều chỉnh một cách ngầm định thời gian ảnh hưởng khách hàng. Phát biểu về ảnh hưởng, trạng thái incident và một ghi chú hồi cứu có thể là những khía cạnh khác nhau; mỗi loại cần được cập nhật đúng nơi khi có bằng chứng.

## 18. Ghi nhận dữ liệu tối thiểu đủ cho câu hỏi

Bằng chứng nên đủ chi tiết để điều tra mà không chứa dữ liệu không cần thiết.

Thông tin thường có giá trị:

- Service, env, version và phạm vi hạ tầng liên quan.
- Timestamp, cửa sổ và đơn vị đo.
- Loại lỗi hoặc nhóm thông báo đã được xử lý phù hợp.
- Trace ID hoặc định danh kỹ thuật cần thiết để mở nguồn.
- Link đến cấu hình hoặc artifact có quyền truy cập thích hợp.
- Kết quả kiểm tra và điều chưa xác nhận.

Thông tin thường không giúp cho note về một timeout:

- Token truy cập hoặc thông tin xác thực.
- Toàn bộ request body của khách hàng.
- Payload lớn không liên quan đến đường lỗi.
- Bản sao mọi biến môi trường chỉ để chứng minh một giá trị timeout.
- Nhiều log trùng lặp không bổ sung điều quan sát mới.

Nếu một hình ảnh hoặc log có dữ liệu cần hạn chế, dùng hình thức lưu và truy cập phù hợp quy trình tổ chức. Đừng tạo link công khai chỉ để người khác xem nhanh một graph nội bộ.

Về chi phí quan sát, hãy ưu tiên câu hỏi cụ thể. Nếu cần phân biệt hai đường thực thi, có thể cần một thuộc tính có kiểm soát hoặc một mẫu log đủ ngữ cảnh; không nhất thiết bật log debug cho toàn bộ hệ thống hoặc thêm định danh request làm tag cho mọi metric.

Timeline tốt còn giúp chỉ ra phần dữ liệu nào thực sự được dùng để quyết định. Đây là cơ sở thiết thực để điều chỉnh instrumentation sau sự cố.

## 19. Mẫu note có thể dùng lại

Mẫu dưới đây là quy ước nội dung gợi ý, không phải schema API.

### Mẫu quan sát

```text
[Thời điểm hoặc khoảng] — [Phát hiện]

Ghi nhận lúc:
Phạm vi:
Nguồn:
Bộ lọc và cửa sổ:
Quan sát:
Bằng chứng:
Giới hạn:
Bước tiếp:
```

### Mẫu thay đổi

```text
[Thời điểm] — [Thay đổi ở đối tượng]

Đối tượng và môi trường:
Trạng thái hoặc giá trị trước/sau:
Thời điểm thao tác:
Thời điểm có hiệu lực:
Nguồn xác nhận:
Người hoặc hệ thống thực hiện:
Liên quan đang kiểm tra:
Điều chưa xác nhận:
```

### Mẫu hành động và kết quả

```text
[Thời điểm] — [Dự kiến / bắt đầu / hoàn tất / thất bại]

Mục đích:
Người thực hiện:
Phạm vi:
Thao tác theo runbook:
Nguồn xác nhận:
Thời điểm hoàn tất thực tế:
Tín hiệu cần theo dõi:
Kết quả trong cửa sổ sau hành động:
Hạn chế của kết luận:
```

Không bắt buộc điền mọi dòng cho mỗi note. Chọn các dòng giúp người tiếp nhận hiểu phát biểu. Một mục đơn giản về link trace có thể ngắn; một quyết định ảnh hưởng nhiều service cần thêm ngữ cảnh.

## 20. Những lỗi làm timeline khó sử dụng

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ dán URL không mô tả | Người đọc phải mở từng link mới hiểu | Viết một câu về điều link đang chứng minh |
| Dùng last 15 minutes cho hồ sơ lịch sử | Cửa sổ thay đổi khi mở lại | Cố định thời gian và ghi rõ trong note |
| Gắn graph khác region với log đang xem | Ghép sai phạm vi | Giữ service, env và group nhất quán |
| Ghi tổng số log thành số request lỗi | Sai đơn vị đếm | Nêu nguồn và định nghĩa số liệu |
| Dùng trace dài nhất làm đại diện toàn service | Phóng đại một mẫu | Ghi lý do chọn và đối chiếu số liệu tổng hợp |
| Đặt change gần lỗi thành nguyên nhân chắc chắn | Bỏ qua thay đổi đồng thời | Ghi giả thuyết và bằng chứng phân biệt |
| Ghi “đã xử lý” khi mới giao người thực hiện | Người khác hiểu nhầm trạng thái | Tách dự định, bắt đầu và hoàn tất |
| Ảnh không có trục thời gian hoặc đơn vị | Khó diễn giải sau đó | Giữ chú giải, bộ lọc và cửa sổ |
| Ghi hồi cứu mà không nói lúc phát hiện | Làm sai diễn biến nhận biết | Nêu thời điểm sự kiện và lúc ghi nhận |
| Lưu quá nhiều mục trùng nhau | Che mất quyết định chính | Chọn mẫu đại diện và liên kết phân tích dài |

Một timeline dễ đọc không nhất thiết ngắn tuyệt đối. Nó cần đủ cấu trúc để người đọc lần theo diễn biến mà không phải đoán đâu là quan sát, đâu là diễn giải.

## 21. Thực hành xây dựng một timeline có thể bàn giao

Thực hiện trong môi trường học tập đã được phép sử dụng. Nếu cần incident thật trong Datadog để thực hành giao diện, đặt tên rõ có nhãn TEST theo quy ước của đội, tránh làm người theo dõi hiểu là sự cố sản xuất. Tài liệu bắt đầu của Datadog cũng sử dụng incident TEST cho bài hướng dẫn. [Getting Started with Incident Management](https://docs.datadoghq.com/getting_started/incident_management/).

### Bước 1: Xác định phạm vi

Chọn một service có metrics, logs và traces khả dụng. Ghi môi trường, một thao tác cụ thể và một cửa sổ cố định. Nêu nguồn nào chưa có, thay vì giả định dữ liệu đầy đủ.

### Bước 2: Chọn một graph và một phát hiện

Gắn graph vào incident đích bằng chức năng phù hợp. Viết note có giá trị quan sát, đơn vị, cửa sổ và mẫu số nếu nói về tỷ lệ.

Không cần tạo ra một sự cố để làm bước này. Có thể dùng một biến động đã biết hoặc một tập dữ liệu thử nghiệm.

### Bước 3: Gắn một log và góc nhìn tìm kiếm

Chọn một bản ghi liên quan, giữ liên kết view và mô tả bộ lọc. Nếu cần lưu log trong notebook, ghi rõ đó là bản ghi đại diện, không phải toàn bộ dữ liệu.

### Bước 4: Gắn một trace

Mở trace ở chế độ full page, thêm liên kết và ghi span nào hỗ trợ quan sát. Nếu không tìm được trace, ghi giới hạn thay vì tạo ra mối liên hệ giả.

### Bước 5: Gắn một thay đổi

Chọn thay đổi có nguồn xác nhận. Ghi đối tượng, môi trường, thời điểm thao tác và thời điểm có hiệu lực nếu biết. Nếu thay đổi chỉ nằm gần triệu chứng, nói rõ đó là ứng viên để điều tra.

### Bước 6: Thêm một note tổng hợp

Tách ba phần:

```text
Đã quan sát:
Những điều dữ liệu trực tiếp thể hiện.

Đang giả thuyết:
Giải thích cần kiểm tra.

Bước tiếp:
Phép kiểm tra hoặc hành động được phép, cùng cách đo kết quả.
```

### Bước 7: Thử đọc như người tiếp nhận

Từ timeline, mở lại bằng chứng và xác nhận đúng đối tượng, bộ lọc, thời gian. Xem note có giúp hiểu phát hiện ngay cả trước khi mở link không.

Kết quả bài thực hành nên có ít nhất một graph, một nguồn log, một trace hoặc ghi chú rõ về việc thiếu trace, một thay đổi có nguồn và một note tổng hợp. Chất lượng nằm ở sự liên kết và độ rõ của bằng chứng, không ở số lượng mục.

## 22. Bàn giao bằng một điểm neo trên timeline

Trước khi chuyển người phụ trách, thêm một mục tổng hợp ngắn:

```text
Bàn giao lúc 09:30 UTC

Phạm vi:
checkout-api / prod / region-a / tạo đơn hàng.

Tình trạng quan sát:
G4 cho thấy tỷ lệ lỗi đã giảm trong cửa sổ sau hành động,
lượng request còn tương đương; cần tiếp tục theo dõi.

Bằng chứng chính:
G1: triệu chứng trước hành động.
L1 và T1: timeout và đường thực thi liên quan inventory-api.
C1: thay đổi cấu hình đã được đối chiếu.
G4: kết quả sau hoàn nguyên.

Điều chưa xác nhận:
Cơ chế retry và ảnh hưởng chi tiết của timeout mới.
Chưa kết luận đây là nguyên nhân gốc cuối cùng.

Việc tiếp:
Theo dõi cùng bộ lọc; kiểm tra cơ chế với chủ sở hữu dependency.
Điểm mở lại:
Liên kết các mục timeline và notebook điều tra.
```

Điểm neo này giúp người nhận biết nơi bắt đầu mà vẫn giữ các bằng chứng gốc ở đúng trình tự. Người tiếp nhận có thể đọc từ phát hiện đến quyết định, kiểm tra kết quả và tiếp tục phần chưa xong.

Khi graphs, logs, traces và thay đổi được gắn cùng thời gian, phạm vi và cách diễn giải rõ ràng, timeline trở thành hồ sơ làm việc chung của đội. Nó giữ lại cả dữ liệu và lý do hành động, đủ để điều tra tiếp trong lúc ứng phó và phân tích lại sau đó.
