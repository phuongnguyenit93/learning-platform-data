# Cân đối độ mới dữ liệu, tốc độ phản hồi và chi phí vận hành

## 1. Bài toán vận hành báo cáo

Một hệ thống báo cáo tốt phải trả lời được ba câu hỏi cùng lúc:

- Dữ liệu có đủ mới để người dùng ra quyết định không?
- Báo cáo có phản hồi đủ nhanh để người dùng làm việc liên tục không?
- Chi phí để cập nhật, lưu trữ và phục vụ truy vấn có hợp lý không?

Ba mục tiêu này liên quan chặt chẽ nhưng không đồng nhất. Ép dữ liệu cập nhật liên tục có thể làm tăng tải database, số lần refresh, chi phí compute và số truy vấn. Tăng thời gian cache có thể làm báo cáo phản hồi nhanh hơn nhưng dữ liệu cũ hơn. Chuyển sang truy vấn trực tiếp có thể giảm độ trễ cập nhật nhưng làm tăng tải nguồn và thời gian phản hồi.

Vì vậy, không có một cấu hình refresh hoặc cache tối ưu cho mọi báo cáo. Cần bắt đầu từ quyết định mà báo cáo hỗ trợ, mức trễ người dùng chấp nhận được và chi phí của việc dữ liệu cũ.

Bài thuộc chương **Hiệu năng** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt data freshness, data latency, query latency và dashboard render time.
2. Xác định SLA/SLO cho từng nhóm báo cáo.
3. Đo độ trễ từ lúc dữ liệu phát sinh đến khi người dùng nhìn thấy.
4. Chọn batch, micro-batch hoặc streaming theo nhu cầu.
5. Chọn import, extract, live hoặc DirectQuery phù hợp.
6. Thiết kế cache và refresh policy theo thời điểm dữ liệu nguồn sẵn sàng.
7. Ước lượng số chu kỳ refresh và chi phí vận hành.
8. Giảm tải bằng incremental refresh, partition, aggregate và materialization.
9. Theo dõi freshness, P95 latency, lỗi refresh và chi phí.
10. Thiết kế lịch cập nhật, cảnh báo và quy trình xử lý sự cố.
11. Cân đối hiệu năng cho Excel, Power BI, Tableau, Looker và Data Studio.
12. Đề xuất cấu hình theo giá trị kinh doanh thay vì chọn refresh nhanh nhất.

## 2. Phân biệt bốn khái niệm độ trễ

Các nhóm thường gọi mọi vấn đề là “dữ liệu chậm”, nhưng cần phân biệt bốn loại thời gian.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Data freshness | Dữ liệu hiển thị đã được cập nhật gần đây đến mức nào. | Báo cáo hiển thị dữ liệu đến 10:30. |
| Data latency | Thời gian từ lúc sự kiện xảy ra đến lúc sự kiện có mặt trong lớp dữ liệu mà báo cáo sử dụng. | Đơn phát sinh 10:00, vào warehouse 10:12, latency 12 phút. |
| Query latency | Thời gian từ khi gửi truy vấn đến khi nhận kết quả từ semantic model hoặc database. | Người dùng chạy Explore mất 2,4 giây. |
| Render time | Thời gian trình duyệt hoặc ứng dụng vẽ xong biểu đồ và bố cục. | Truy vấn xong sau 2,4 giây nhưng dashboard hiển thị hoàn chỉnh sau 4 giây. |

Một dashboard có thể có query latency thấp nhưng dữ liệu cũ 12 giờ. Ngược lại, dữ liệu có thể được cập nhật mỗi phút nhưng truy vấn mất 40 giây.

Cần đo riêng từng thành phần để tìm đúng nguyên nhân.

### 2.1. Độ tuổi dữ liệu không phải lúc nào cũng là pipeline latency

Giả sử hiện tại là 11:00:

- Sự kiện mới nhất ở nguồn có event time 10:55.
- Pipeline ghi dữ liệu vào warehouse lúc 10:58.
- Semantic model refresh hoàn tất lúc 10:59.
- Dashboard query chạy lúc 11:00.

Có thể tính:

- Source event age: 5 phút.
- Ingestion lag: 3 phút.
- Model refresh lag: 1 phút.
- Query latency: 0,8 giây.

Nếu chỉ hiển thị “Last refreshed 11:00”, người dùng không biết dữ liệu mới nhất thực sự phản ánh sự kiện lúc 10:55 hay chỉ mới chạy refresh.

Nên lưu cả thời điểm dữ liệu nguồn và thời điểm pipeline hoàn thành.

## 3. Đo end-to-end latency

Độ trễ từ sự kiện đến dashboard có thể chia thành:

\[
T_{end-to-end} =
T_{source} + T_{ingestion} + T_{transform} +
T_{model-refresh} + T_{cache} + T_{query} + T_{render}
\]

Trong đó:

- T_source: thời gian hệ thống nguồn ghi nhận hoặc công bố dữ liệu.
- T_ingestion: thời gian chờ và tải dữ liệu vào tầng lưu trữ.
- T_transform: thời gian làm sạch, chuẩn hóa và tổng hợp.
- T_model-refresh: thời gian cập nhật semantic model, extract hoặc bảng vật hóa.
- T_cache: thời gian chờ tới lần cache invalidation/refresh phù hợp nếu có.
- T_query: thời gian thực thi truy vấn.
- T_render: thời gian dựng biểu đồ và giao diện.

Đây là mô hình phân tích. Trong hệ thống thực tế, một số bước có thể chạy song song hoặc được bỏ qua; không phải lúc nào cũng cộng đơn giản mọi thời gian.

### 3.1. Theo dõi watermark và thời điểm hoàn tất

Mỗi pipeline nên công bố ít nhất:

- Source watermark: thời điểm dữ liệu nghiệp vụ mới nhất mà nguồn xác nhận đã sẵn sàng.
- Ingestion completed at: thời điểm tải dữ liệu hoàn tất.
- Transform completed at: thời điểm mô hình dữ liệu hoàn tất.
- Semantic refresh completed at: thời điểm dataset, extract hoặc PDT được cập nhật.
- Report generated at: thời điểm báo cáo hoặc truy vấn được tạo.

Watermark cần phản ánh tính đầy đủ của dữ liệu, không chỉ MAX(event_timestamp). Một giao dịch đến muộn có thể làm thay đổi ngày cũ dù watermark hiện tại vẫn tăng đều.

### 3.2. Freshness có thể đo theo nhiều cách

Ví dụ:

\[
Data\ Age = Current\ Time - Latest\ Valid\ Source\ Watermark
\]

\[
Ingestion\ Lag = Ingestion\ Completed\ At - Source\ Published\ At
\]

\[
Refresh\ Lag = Semantic\ Refresh\ Completed\ At - Ingestion\ Completed\ At
\]

Cần thống nhất timezone và cách xử lý dữ liệu đến muộn. Không so sánh timestamp UTC với timestamp local nếu chưa quy đổi.

## 4. Bắt đầu từ quyết định và mức trễ chấp nhận được

Không đặt refresh interval trước khi biết báo cáo phục vụ quyết định gì.

Hãy hỏi:

1. Ai sử dụng báo cáo?
2. Họ ra quyết định nào dựa trên số liệu?
3. Nếu dữ liệu chậm 5 phút, 30 phút hoặc một ngày thì thiệt hại là gì?
4. Dữ liệu nguồn có thực sự cập nhật liên tục không?
5. Có cần cập nhật ngoài giờ làm việc không?
6. Ai chịu chi phí database, compute và license?
7. Người dùng cần phản hồi nhanh đến mức nào?

Ví dụ:

- Giám sát giao dịch bất thường có thể cần dữ liệu vài phút.
- Điều phối bán hàng trong ngày có thể chấp nhận 30–60 phút.
- Báo cáo doanh thu ngày có thể chỉ cần sau khi đóng sổ và đối soát.
- Báo cáo chiến lược hàng tháng không cần refresh mỗi phút.

### 4.1. Ví dụ phân tầng SLA

Các mức dưới đây là mẫu khởi đầu để thảo luận, không phải tiêu chuẩn bắt buộc cho mọi tổ chức.

| Nhóm báo cáo | Freshness mục tiêu | P95 phản hồi mục tiêu | Lịch phục vụ |
|---|---|---|---|
| Giám sát vận hành | 5–15 phút | 3–5 giây | Trong thời gian vận hành |
| Sales Operations | 30–60 phút | 5–8 giây | Giờ làm việc |
| Quản trị ngày | Hoàn tất trước 08:00 ngày kế tiếp | 5–10 giây | Hàng ngày |
| Finance close | Sau khi đối soát, theo lịch đóng sổ | 5–10 giây | Theo kỳ |
| Phân tích lịch sử | Hàng ngày hoặc theo lịch xử lý | 10–20 giây | Theo nhu cầu |

Không hứa freshness 5 phút nếu nguồn chỉ cập nhật mỗi 30 phút. Không đặt P95 2 giây nếu truy vấn phân tích quét hàng tỷ dòng mà chưa có aggregate hoặc cache.

## 5. Viết SLA/SLO có thể đo được

SLA là cam kết dịch vụ với người sử dụng hoặc khách hàng. SLO là mục tiêu nội bộ dùng để điều hành và cải thiện dịch vụ.

Một SLO báo cáo nên nêu rõ:

- Population: dashboard, dataset hoặc nhóm người dùng nào thuộc phạm vi.
- Freshness target: dữ liệu phải mới đến đâu.
- Latency target: P95 hoặc P99 query/render time.
- Availability: thời gian dịch vụ có thể truy cập.
- Completeness: dữ liệu đã qua kiểm tra chất lượng hay chưa.
- Measurement window: đo theo giờ, ngày hay tháng.
- Exclusions: thời gian bảo trì hoặc nguồn bên ngoài ngừng hoạt động nếu được thống nhất.

Ví dụ SLO:

> Báo cáo Sales Operations trong giờ làm việc có source watermark không cũ quá 45 phút ở ít nhất 99% khoảng đo trong tháng. P95 thời gian tải trang không vượt 8 giây với bộ lọc mặc định. Nếu pipeline trễ hơn 60 phút, hiển thị cảnh báo dữ liệu cũ và thông báo cho nhóm vận hành.

Cần xác định chính xác cách tính 99%: theo số lần đo, số phút, số phiên hay số ngày. Không dùng phần trăm nếu không định nghĩa mẫu số.

### 5.1. Freshness và availability là hai cam kết riêng

Dashboard có thể truy cập được nhưng dữ liệu cũ. Đây là vấn đề freshness.

Dashboard có thể có dữ liệu mới nhưng người dùng không mở được. Đây là vấn đề availability.

Không gộp hai tình trạng thành một chỉ số “dashboard hoạt động tốt”.

## 6. Chọn batch, micro-batch hay streaming

Cách nạp dữ liệu quyết định một phần lớn độ trễ và chi phí.

| Kiểu nạp | Cách hoạt động | Phù hợp |
|---|---|---|
| Batch | Nạp theo lô, ví dụ mỗi ngày hoặc mỗi giờ. | Báo cáo ngày, đối soát, Finance. |
| Micro-batch | Nạp các lô nhỏ theo chu kỳ vài phút. | Theo dõi vận hành hoặc bán hàng trong ngày. |
| Streaming | Sự kiện được xử lý liên tục hoặc gần liên tục. | Giám sát giao dịch, sự kiện thời gian thực. |

### 6.1. Batch

Ưu điểm:

- Dễ tổ chức và kiểm thử.
- Có thể xử lý lượng dữ liệu lớn trong một lần.
- Dễ đối soát theo batch ID.
- Thường giảm số lần khởi tạo pipeline.

Hạn chế:

- Dữ liệu cũ hơn giữa hai lần chạy.
- Batch lớn có thể kéo dài thời gian hoàn thành.
- Nếu batch lỗi, nhiều dữ liệu có thể bị chậm cùng lúc.

### 6.2. Micro-batch

Ưu điểm:

- Độ trễ thấp hơn batch dài.
- Có thể cập nhật một phần dữ liệu.
- Dễ phù hợp với dashboard vận hành.

Hạn chế:

- Nhiều lần chạy hơn.
- Tăng overhead, log, kết nối và số lần truy vấn.
- Phải xử lý dữ liệu đến muộn và chạy lại an toàn.

### 6.3. Streaming

Ưu điểm:

- Độ trễ thấp khi pipeline được thiết kế đúng.
- Có thể phát hiện sự kiện gần thời gian thực.

Hạn chế:

- Kiến trúc phức tạp hơn.
- Cần xử lý duplicate, out-of-order, late events và replay.
- Chi phí vận hành và giám sát có thể cao.
- Không tự động bảo đảm dashboard hiển thị ngay; cache và query layer vẫn có thể làm chậm.

Không triển khai streaming chỉ vì từ “real-time” nghe hấp dẫn. Hãy chứng minh quyết định kinh doanh cần độ trễ thấp đến mức nào.

## 7. Chọn chế độ truy cập dữ liệu

Các nền tảng BI có nhiều cách truy cập dữ liệu.

| Chế độ | Dữ liệu phục vụ truy vấn | Đặc điểm |
|---|---|---|
| Import | Bản dữ liệu được nạp vào model hoặc bộ nhớ phân tích. | Truy vấn thường nhanh; freshness phụ thuộc refresh. |
| Extract | Bản dữ liệu tách khỏi nguồn, thường tối ưu cho phân tích. | Có thể phản hồi nhanh; cần refresh extract. |
| Live | Truy vấn trực tiếp hoặc gần trực tiếp tới nguồn. | Có thể thấy dữ liệu mới hơn; phụ thuộc nguồn và tải truy vấn. |
| DirectQuery | Semantic model gửi truy vấn đến nguồn khi người dùng tương tác. | Không cần import toàn bộ dữ liệu; tải nguồn tăng theo truy vấn. |
| Cached query | Trả lại kết quả truy vấn đã lưu trong cache khi còn hợp lệ. | Giảm thời gian và tải nguồn; có thể không phản ánh thay đổi mới nhất. |

Không có chế độ nào luôn nhanh nhất hoặc rẻ nhất. Chọn theo SLA, dung lượng, số người dùng đồng thời và khả năng của nguồn.

## 8. Cache: tăng tốc nhưng phải hiểu tuổi dữ liệu

Cache lưu kết quả hoặc dữ liệu trung gian để tránh tính lại mỗi lần người dùng mở báo cáo.

Có thể có nhiều lớp cache:

1. Cache của connector hoặc BI service.
2. Cache kết quả truy vấn.
3. Cache của semantic model hoặc engine.
4. Cache của database.
5. Cache phía trình duyệt hoặc ứng dụng.

Nếu cache không được làm mới đúng lúc, người dùng có thể nhìn thấy kết quả cũ dù warehouse đã có dữ liệu mới.

### 8.1. Cache TTL

TTL (time to live) là khoảng thời gian một kết quả được phép tái sử dụng trước khi cần kiểm tra hoặc tạo mới theo chính sách.

TTL ngắn:

- Kết quả mới hơn.
- Nhiều truy vấn quay về nguồn hơn.
- Có thể tăng tải và chi phí.

TTL dài:

- Tăng khả năng tái sử dụng cache.
- Giảm truy vấn lặp.
- Dữ liệu có thể cũ hơn.

TTL phải dựa trên freshness SLA và nhịp cập nhật của nguồn.

### 8.2. Cache invalidation theo sự kiện

Nếu có thể biết ETL đã hoàn tất, nên đồng bộ cache invalidation với trạng thái pipeline thay vì chỉ dựa vào một TTL cố định.

Ví dụ:

- ETL hoàn tất lúc 06:30.
- Aggregate table được kiểm tra lúc 06:35.
- Cache được làm mới hoặc hết hiệu lực sau khi dữ liệu sẵn sàng.
- Dashboard đọc phiên bản mới sau 06:35.

Không xóa cache trước khi bảng đích hoàn tất nếu việc đó khiến người dùng truy vấn dữ liệu dở dang.

## 9. Chiến lược cache và refresh trong Looker

Looker hỗ trợ cache query và datagroup.

### 9.1. persist_for

Có thể dùng persist_for ở model hoặc Explore để thay đổi thời gian lưu cache query.

Ví dụ:

~~~lookml
explore: orders {
  persist_for: "2 hours"
}
~~~

Cấu hình này đơn giản nhưng không nhất thiết đồng bộ với thời điểm ETL hoàn tất. Nếu ETL chạy lúc 06:00 còn cache được tạo lúc 05:50 và có TTL hai giờ, người dùng vẫn có thể nhận kết quả trước ETL sau khi ETL hoàn tất.

### 9.2. Datagroup

Datagroup phù hợp khi muốn đồng bộ cache hoặc PDT với pipeline dữ liệu.

Ví dụ:

~~~lookml
datagroup: orders_datagroup {
  sql_trigger: SELECT MAX(batch_id) FROM analytics.etl_batch ;;
  max_cache_age: "24 hours"
}

persist_with: orders_datagroup

explore: orders {
  label: "Đơn hàng"
}
~~~

Trong ví dụ, datagroup theo dõi batch ID đã nạp. Khi giá trị trigger thay đổi, Looker có thể kích hoạt quá trình rebuild PDT gắn với datagroup và làm mới cache của các Explore dùng chính sách đó.

Câu SQL trigger phải trả về một hàng, một cột và giá trị phải thay đổi khi dữ liệu mới đã sẵn sàng. Không dùng MAX(batch_id) nếu batch ID không tăng theo thứ tự hoàn tất hoặc không đại diện cho trạng thái publish.

### 9.3. Khi nào dùng persist_for và khi nào dùng datagroup?

| Nhu cầu | Gợi ý |
|---|---|
| Cache theo khoảng thời gian cố định, đơn giản | persist_for |
| Đồng bộ với ETL hoặc batch hoàn tất | datagroup + sql_trigger |
| Cần giới hạn tuổi cache tối đa | datagroup + max_cache_age |
| Nhiều Explore dùng cùng nhịp dữ liệu | Tái sử dụng datagroup |
| Cần PDT rebuild theo dữ liệu mới | datagroup_trigger cho PDT |

Datagroup và cache không thay thế monitoring ETL. Cần kiểm tra batch có đầy đủ và hợp lệ trước khi phát tín hiệu refresh.

## 10. Chiến lược refresh trong Looker Studio (Data Studio)

Data Studio có tùy chọn Data freshness ở cấp data source cho nhiều loại connector.

Cơ chế freshness giúp tái sử dụng kết quả query trong bộ nhớ trong khoảng ngưỡng được cấu hình. Khi ngưỡng hết hạn hoặc có query mới chưa được lưu, hệ thống có thể lấy dữ liệu từ nguồn.

Lựa chọn freshness cần cân đối:

- Độ mới dữ liệu cần thiết.
- Hiệu năng report.
- Chi phí truy vấn hoặc quota của connector.
- Tần suất dữ liệu nguồn thực sự thay đổi.

Một số connector có các mức freshness cố định hoặc khác nhau; không giả định mọi connector cho phép chọn cùng một chu kỳ.

### 10.1. Extracted data source

Extract là bản dữ liệu được lưu riêng. Tùy chọn Data freshness của data source thông thường không áp dụng giống các connector trực tiếp; cần quản lý lịch extract refresh riêng.

### 10.2. Quy tắc thực hành

- Dữ liệu quảng cáo cập nhật chậm thì không đặt report refresh mỗi phút.
- Dữ liệu Google Sheets thay đổi thường xuyên hơn thì cân nhắc freshness phù hợp với quy trình cập nhật.
- Báo cáo lịch sử ít thay đổi có thể dùng freshness dài hơn.
- Dữ liệu dùng cho cảnh báo vận hành cần freshness ngắn và giám sát rõ ràng.

Không nhầm manual refresh của người dùng với lịch nạp dữ liệu từ nguồn. Refresh report không thể tạo ra dữ liệu mà upstream chưa công bố.

## 11. Import, DirectQuery và incremental refresh trong Power BI

Power BI có các cách truy cập dữ liệu với đặc điểm khác nhau.

### 11.1. Import

Dữ liệu được nạp vào semantic model. Người dùng truy vấn model đã import.

Ưu điểm:

- Truy vấn thường phản hồi nhanh.
- Giảm số truy vấn trực tiếp tới nguồn khi người dùng tương tác.
- Có thể tối ưu mô hình và nén dữ liệu.

Hạn chế:

- Dữ liệu mới chỉ xuất hiện sau khi refresh thành công.
- Refresh toàn bộ có thể tốn thời gian và tài nguyên.
- Cần quản lý lịch refresh và lịch sử lỗi.

### 11.2. DirectQuery

DirectQuery gửi truy vấn tới nguồn khi report được sử dụng.

Ưu điểm:

- Có thể phản ánh dữ liệu mới mà không cần import toàn bộ bảng.
- Giảm yêu cầu lưu bản sao dữ liệu trong semantic model.

Hạn chế:

- Nguồn phải chịu tải theo hoạt động người dùng.
- Query phức tạp có thể làm report chậm.
- Cache query và giới hạn capacity vẫn ảnh hưởng đến kết quả và hiệu năng.

DirectQuery không đồng nghĩa mọi visual luôn đọc dữ liệu mới nhất. Power BI có thể cache kết quả query; Automatic Page Refresh có thể được cấu hình cho trang dùng DirectQuery theo khả năng của workspace/capacity.

### 11.3. Incremental refresh

Với bảng fact lớn, incremental refresh có thể chỉ cập nhật các partition gần đây thay vì xử lý toàn bộ lịch sử mỗi lần.

Ví dụ:

- Lưu 5 năm lịch sử.
- Refresh lại 7 ngày gần nhất.
- Các partition cũ hơn được giữ nguyên nếu không có thay đổi.

Cấu hình phải tính đến dữ liệu đến muộn, giao dịch sửa ngược ngày và xóa bản ghi. Nếu dữ liệu cũ có thể thay đổi, cửa sổ refresh phải đủ dài hoặc có cơ chế xử lý partition lịch sử.

Incremental refresh giảm lượng dữ liệu phải xử lý, nhưng lần refresh đầu tiên vẫn có thể tốn nhiều thời gian vì phải tạo và nạp các partition.

## 12. Live connection và Extract trong Tableau

Tableau thường cho phép dùng Live connection hoặc Extract tùy nguồn và thiết kế.

### 12.1. Live connection

Workbook gửi truy vấn đến nguồn khi người dùng tương tác.

Phù hợp khi:

- Nguồn có hiệu năng đủ tốt.
- Cần dữ liệu mới theo khả năng cập nhật của nguồn.
- Có thể kiểm soát số người dùng và truy vấn đồng thời.
- Database được tối ưu cho workload BI.

Rủi ro:

- Nhiều người dùng có thể tạo nhiều truy vấn đồng thời.
- Dashboard nhiều worksheet có thể gửi nhiều truy vấn.
- Database chậm sẽ kéo theo trải nghiệm Tableau chậm.

### 12.2. Extract

Extract lưu bản dữ liệu riêng để phân tích. Extract có thể cải thiện hiệu năng và giảm phụ thuộc vào truy vấn trực tiếp tới nguồn.

Hai cách refresh thường gặp:

- Full refresh: thay toàn bộ dữ liệu extract bằng dữ liệu mới.
- Incremental refresh: thêm dữ liệu mới theo khóa hoặc cột nhận diện.

Incremental refresh chỉ phù hợp nếu có khóa hoặc quy tắc xác định bản ghi mới. Nếu nguồn sửa các dòng cũ, chỉ append dữ liệu mới có thể bỏ sót thay đổi.

Có thể kết hợp incremental refresh với subrange refresh để lấy lại một khoảng dữ liệu gần đây, hoặc định kỳ chạy full refresh để kiểm tra tính đầy đủ.

### 12.3. Chọn Live hay Extract

| Tình huống | Hướng cân nhắc |
|---|---|
| Cần cập nhật liên tục và nguồn đủ mạnh | Live |
| Nguồn yếu, dashboard nhiều người dùng | Extract |
| Dữ liệu lớn, chủ yếu append | Incremental extract |
| Dữ liệu lịch sử có thể được sửa | Incremental có cửa sổ reprocess hoặc full refresh định kỳ |
| Dashboard quản trị ngày | Extract theo lịch sau khi ETL hoàn tất |
| Giám sát giao dịch | Live nếu nguồn và hạ tầng đáp ứng SLA |

Không chọn Live chỉ vì muốn dữ liệu mới. Cần thử tải với số người dùng đồng thời dự kiến.

## 13. Tổ chức refresh trong Excel và Power Query

Excel thường được dùng cho báo cáo phòng ban, đối soát và phân tích linh hoạt.

Với Power Query:

- Chuẩn hóa và làm sạch dữ liệu ở bước query.
- Giảm cột và dòng không cần thiết trước khi nạp.
- Dùng nguồn dữ liệu và credential được quản trị.
- Chọn thời điểm refresh phù hợp với nguồn.
- Tránh nhiều workbook độc lập cùng tải toàn bộ dữ liệu lớn.
- Lưu rõ thời điểm refresh cuối cùng trong báo cáo.

Khi workbook kết nối nguồn trực tiếp, thời gian refresh phụ thuộc connector, mạng và nguồn. Nếu nhiều người dùng cùng refresh một workbook hoặc nhiều workbook tương tự, tải nguồn có thể tăng.

Với báo cáo Excel định kỳ, nên chuẩn bị bảng dữ liệu đã tổng hợp hoặc semantic model dùng chung khi có nhiều người tiêu thụ cùng KPI. Không nên để mỗi file Excel tự xây dựng lại cùng một phép tính nghiệp vụ.

## 14. Chọn refresh interval theo nhịp dữ liệu

Một nguyên tắc cơ bản:

**Không refresh nhanh hơn tốc độ dữ liệu mới thực sự xuất hiện, trừ khi có lý do kỹ thuật rõ ràng.**

Nếu nguồn chỉ có batch mỗi 30 phút, refresh mỗi phút thường chỉ lặp lại cùng một dữ liệu.

Số chu kỳ refresh dự kiến mỗi ngày:

\[
Refreshes\ per\ day = \frac{1440}{Refresh\ interval\ in\ minutes}
\]

| Refresh interval | Chu kỳ tối đa lý thuyết mỗi ngày |
|---:|---:|
| 5 phút | 288 |
| 15 phút | 96 |
| 30 phút | 48 |
| 60 phút | 24 |
| 4 giờ | 6 |
| 24 giờ | 1 |

Đây là phép tính lịch lý thuyết, không phải số refresh thực tế thành công. Nền tảng có thể giới hạn tần suất, trì hoãn lịch hoặc gộp công việc.

Nếu giảm interval từ 30 xuống 5 phút, số lần kích hoạt theo lịch tăng 6 lần. Chi phí thực tế không nhất thiết tăng đúng 6 lần vì cache, incremental refresh, thời gian chạy và tài nguyên dùng chung có thể khác nhau.

### 14.1. Không đặt lịch trùng với pipeline

Nếu ETL hoàn tất lúc 06:30, refresh semantic model lúc 06:00 sẽ lấy dữ liệu cũ. Nếu refresh bắt đầu đúng 06:30 khi ETL chưa publish xong, kết quả có thể không đầy đủ.

Nên dùng dependency:

1. Source load hoàn tất.
2. Data quality checks đạt.
3. Warehouse publish batch mới.
4. Semantic model hoặc extract refresh.
5. Cache invalidation.
6. Dashboard sẵn sàng.
7. Gửi thông báo hoàn tất.

Nếu không có orchestration theo sự kiện, đặt khoảng đệm đủ lớn và giám sát watermark.

## 15. Ước lượng chi phí vận hành

Chi phí báo cáo có thể gồm:

\[
C_{total} =
C_{ingestion} + C_{transform} + C_{storage} +
C_{refresh} + C_{query} + C_{capacity} + C_{operations}
\]

Trong đó:

- Ingestion: lấy dữ liệu từ nguồn, API, connector.
- Transform: compute cho làm sạch, join, aggregate.
- Storage: warehouse, extract, cache hoặc semantic model.
- Refresh: xử lý import model, extract hoặc PDT.
- Query: compute hoặc lượng dữ liệu quét khi người dùng mở report.
- Capacity: tài nguyên BI, license hoặc workspace.
- Operations: monitoring, alerting, support và xử lý lỗi.

Không dùng một giá trị chi phí duy nhất nếu chưa tách các thành phần. Mức giá phụ thuộc nhà cung cấp, region, edition, capacity, connector và hợp đồng.

### 15.1. Ước lượng tải refresh

Giả sử một bảng lịch sử có 100 GB dữ liệu. Một full refresh mỗi 15 phút đọc lại toàn bộ 100 GB:

\[
96 \times 100GB = 9.6TB/ngày
\]

Nếu incremental refresh chỉ đọc 2 GB thay đổi mỗi lần:

\[
96 \times 2GB = 192GB/ngày
\]

Đây là ví dụ minh họa lượng dữ liệu đọc, không phải báo giá. Thực tế có thể khác do partition pruning, cache, query plan và cách tính phí của nền tảng.

Ví dụ cho thấy tối ưu incremental có thể quan trọng hơn việc chỉ tăng khoảng cách refresh.

### 15.2. Chi phí query theo người dùng

Một dashboard có 12 biểu đồ. Nếu mỗi lần mở trang tạo 12 truy vấn, 100 người dùng cùng mở trang có thể tạo ra khoảng 1.200 lượt truy vấn trước khi tính cache, cross-filter và các thao tác bổ sung.

Không phải mọi visual đều luôn tạo đúng một query, vì nền tảng có thể gộp, cache hoặc phát sinh truy vấn bổ sung. Hãy đo query thực tế bằng log hoặc performance tools.

### 15.3. Chi phí trên mỗi quyết định

Ngoài chi phí hạ tầng, cần tính chi phí do chậm hoặc sai dữ liệu:

- Nhân viên chờ báo cáo.
- Quản lý ra quyết định dựa trên dữ liệu cũ.
- Finance phải đối soát thủ công.
- Nhóm BI xử lý refresh lỗi.
- Người dùng xuất dữ liệu ra Excel vì dashboard quá chậm.

Một báo cáo có compute cost thấp nhưng tạo nhiều thao tác thủ công vẫn có thể đắt về tổng chi phí vận hành.

## 16. Các kỹ thuật giảm tải mà vẫn giữ freshness

### 16.1. Incremental loading

Chỉ nạp dữ liệu mới hoặc phần dữ liệu có thể thay đổi. Cần khóa ổn định, watermark và cơ chế xử lý late-arriving data.

### 16.2. Partition pruning

Tổ chức bảng theo ngày hoặc kỳ phù hợp để truy vấn chỉ đọc partition cần thiết.

### 16.3. Clustering và indexing

Tối ưu cột thường dùng để lọc và join theo đặc điểm database. Không tạo index tùy tiện; cần kiểm tra execution plan và chi phí ghi.

### 16.4. Aggregate tables

Tạo bảng tổng hợp theo ngày, tháng, kênh, khu vực hoặc sản phẩm nếu nhiều dashboard dùng cùng phép tổng hợp.

### 16.5. Materialized views hoặc PDT

Tính trước phép join hoặc aggregate tốn kém để người dùng không phải tính lại cho mỗi query. Phải quản lý refresh và tính nhất quán của bảng vật hóa.

### 16.6. Giảm cột và dòng

- Chỉ lấy cột cần dùng.
- Giới hạn lịch sử theo nhu cầu.
- Dùng filter có thể đẩy xuống nguồn.
- Không tải raw event nếu dashboard chỉ cần tổng theo ngày.
- Không tạo join rộng nếu chart không sử dụng field của bảng đó.

### 16.7. Cache có chủ đích

Cache các truy vấn lặp lại nhiều và có SLA freshness phù hợp. Không cache quá lâu các metric biến động mạnh hoặc dữ liệu cần kiểm soát theo quyền người dùng.

## 17. Thiết kế dashboard để giảm thời gian phản hồi

Hiệu năng không chỉ phụ thuộc database.

Các yếu tố phía report:

- Quá nhiều visual trên một trang.
- Nhiều calculated field phức tạp.
- Nhiều filter tương tác và cross-highlighting.
- Bảng chi tiết có quá nhiều dòng.
- Truy vấn không giới hạn khoảng ngày.
- Nhiều chart dùng các metric hoặc join khác nhau.
- Visual tải dữ liệu không cần thiết ngay khi mở trang.

Thực hành:

1. Đặt KPI quan trọng ở phần đầu trang.
2. Chỉ giữ chart phục vụ quyết định chính.
3. Dùng trang drill-through hoặc trang chi tiết riêng.
4. Đặt date range mặc định hợp lý.
5. Hạn chế bảng raw quá dài.
6. Dùng aggregate table cho chart tổng hợp.
7. Tránh tính cùng một KPI bằng nhiều công thức khác nhau.
8. Kiểm tra dashboard với filter mặc định và filter cực đại.

Một dashboard 5 chart đúng mục tiêu có thể hữu ích hơn dashboard 25 chart nhưng tải chậm.

## 18. Theo dõi hiệu năng và freshness

Không thể quản trị SLA nếu không đo lường.

### 18.1. Chỉ số nên theo dõi

| Chỉ số | Cách hiểu |
|---|---|
| Source watermark age | Tuổi của dữ liệu nguồn mới nhất đã được xác nhận. |
| Pipeline duration | Thời gian chạy ingestion và transformation. |
| Refresh duration | Thời gian refresh semantic model, extract hoặc PDT. |
| Refresh success rate | Tỷ lệ lần refresh thành công trên tổng lần thử. |
| Query P50/P95/P99 | Phân vị thời gian truy vấn. |
| Dashboard render time | Thời gian người dùng nhìn thấy trang hoàn chỉnh. |
| Query count | Số truy vấn theo dashboard, người dùng hoặc thời gian. |
| Bytes scanned / compute time | Khối lượng dữ liệu đọc và tài nguyên truy vấn. |
| Cost per refresh | Chi phí ước tính cho một lần cập nhật. |
| Cost per report/user | Chi phí theo report hoặc nhóm người dùng. |

### 18.2. P95 quan trọng hơn chỉ nhìn trung bình

Nếu 95% truy vấn hoàn thành trong 4 giây nhưng 5% còn lại mất 40 giây, người dùng vẫn có thể gặp trải nghiệm rất kém.

P95 giúp thấy nhóm truy vấn chậm ở đuôi phân phối. Với dashboard quan trọng, có thể theo dõi cả P50, P95 và P99.

### 18.3. Phân loại theo nguồn lỗi

Khi dashboard chậm, xác định vấn đề ở:

- Source database.
- Network hoặc gateway.
- ETL/ELT.
- Semantic model hoặc extract refresh.
- Query engine hoặc cache.
- Dashboard design.
- Browser/device.

Không tăng capacity trước khi biết bottleneck nằm ở đâu.

## 19. Cảnh báo và quy trình xử lý sự cố

Một hệ thống tốt cần cảnh báo theo ngưỡng gắn với SLA.

Ví dụ:

| Tình huống | Cảnh báo |
|---|---|
| Watermark cũ hơn 45 phút | Freshness warning cho Sales Operations. |
| ETL thất bại | Thông báo data engineering, giữ trạng thái batch lỗi. |
| Refresh semantic model quá 20 phút | Kiểm tra gateway, nguồn và model. |
| P95 vượt 8 giây liên tục | Điều tra query hoặc dashboard. |
| Cost tăng hơn ngân sách | Phân tích query count, bytes scanned và lịch refresh. |
| Batch thiếu partition | Không công bố dữ liệu chưa đầy đủ. |

### 19.1. Runbook khi dữ liệu cũ

1. Kiểm tra source watermark.
2. Kiểm tra ingestion batch cuối cùng.
3. Kiểm tra data quality status.
4. Kiểm tra transform và partition mới nhất.
5. Kiểm tra semantic model hoặc extract refresh.
6. Kiểm tra cache invalidation.
7. Kiểm tra quyền truy cập và credential.
8. Hiển thị thời điểm dữ liệu cuối cùng thành công.
9. Thông báo phạm vi ảnh hưởng và ETA đã xác nhận.

Không tự động hiển thị số 0 hoặc dữ liệu cũ mà không có nhãn cảnh báo. Người dùng cần biết báo cáo đang thiếu dữ liệu hay thực sự không phát sinh giao dịch.

### 19.2. Runbook khi dashboard chậm

1. Đo thời gian tải trang và từng visual.
2. Kiểm tra query P95.
3. Kiểm tra số visual và số query.
4. Kiểm tra execution plan và bytes scanned.
5. Kiểm tra cache hit/miss.
6. Kiểm tra số người dùng đồng thời.
7. Xác định bottleneck ở source, gateway, capacity hay browser.
8. Thử giảm khoảng ngày hoặc bỏ dimension nặng để xác nhận.
9. Chọn biện pháp tối ưu và đo lại trước/sau.

## 20. Lịch refresh và concurrency

Nếu nhiều dataset refresh cùng thời điểm, chúng có thể tranh chấp:

- Database connection.
- Gateway capacity.
- CPU và memory.
- Warehouse slots hoặc compute.
- Network bandwidth.
- BI capacity.

Nên:

- Stagger các refresh không phụ thuộc nhau.
- Chạy refresh sau khi upstream hoàn tất.
- Ưu tiên dataset phục vụ báo cáo quan trọng.
- Giới hạn số job đồng thời nếu nguồn có quota.
- Không chạy full refresh đồng thời cho nhiều bảng lớn.
- Theo dõi thời gian chờ queue và thời gian thực thi.
- Dùng retry có backoff thay vì retry liên tục.

Đối với dữ liệu phụ thuộc, dùng orchestration theo dependency thay vì chỉ đặt các lịch độc lập cùng một giờ.

## 21. Quy trình thiết kế chính sách freshness-performance-cost

Có thể áp dụng quy trình sau cho mỗi dashboard hoặc semantic model:

1. **Xác định quyết định:** báo cáo phục vụ hành động gì và ai dùng?
2. **Định nghĩa freshness:** dữ liệu cũ tối đa bao lâu vẫn chấp nhận được?
3. **Đo nguồn:** nguồn phát sinh và công bố dữ liệu với nhịp nào?
4. **Đo pipeline:** ingestion và transform mất bao lâu?
5. **Chọn chế độ:** import, extract, live, DirectQuery, cache hay streaming.
6. **Thiết kế refresh:** chu kỳ, incremental/full, trigger và dependency.
7. **Thiết kế truy vấn:** grain, aggregate, partition và filter.
8. **Đặt SLO:** freshness, P95 latency, availability và completeness.
9. **Ước lượng chi phí:** ingestion, refresh, query, storage, capacity và vận hành.
10. **Kiểm thử tải:** số người dùng đồng thời, filter phổ biến và trường hợp lớn nhất.
11. **Theo dõi thực tế:** so sánh số đo với SLO.
12. **Điều chỉnh:** thay đổi một tham số mỗi lần và đo tác động.

Không tối ưu chỉ theo một chỉ số. Giảm query time bằng cách cache 24 giờ có thể làm freshness không đạt yêu cầu. Tăng refresh lên mỗi phút có thể đạt freshness nhưng làm chi phí vượt ngân sách.

## 22. Tình huống thực hành: dashboard Sales Operations

Một doanh nghiệp có:

- ERP phát sinh đơn hàng liên tục.
- Warehouse nhận batch dữ liệu mỗi 15 phút.
- Power BI dùng Import cho semantic model Sales.
- Tableau có một dashboard quản trị vùng dùng Extract.
- Looker có Explore Orders dùng datagroup.
- Data Studio có báo cáo Marketing lấy dữ liệu từ connector quảng cáo.
- 150 người dùng Sales Operations trong giờ làm việc.
- Nhóm quản lý cần dashboard sẵn sàng trước 08:00 mỗi ngày.

Yêu cầu:

- Dashboard vận hành không được hiển thị dữ liệu cũ hơn 45 phút trong ít nhất 99% số lần đo trong giờ làm việc.
- P95 thời gian tải trang không quá 8 giây.
- Báo cáo quản trị ngày hoàn tất sau khi Finance đối soát, mục tiêu trước 08:00.
- Không vượt ngân sách compute và refresh đã được phê duyệt.
- Nếu dữ liệu chưa hoàn tất, phải hiển thị trạng thái cảnh báo.

### 22.1. Phương án thiết kế đề xuất

**Warehouse**

- Ingest theo micro-batch 15 phút.
- Gắn batch ID và source watermark.
- Kiểm tra count, duplicate, null và tổng đối soát.
- Publish batch chỉ sau khi data quality đạt.
- Aggregate Orders theo ngày, cửa hàng và vùng cho dashboard tổng quan.

**Power BI**

- Dùng Import cho semantic model tổng quan.
- Lập lịch refresh sau batch publish.
- Cân nhắc incremental refresh cho fact table lớn.
- Theo dõi refresh history và P95 visual load.
- Chỉ dùng DirectQuery hoặc Automatic Page Refresh cho trang cần dữ liệu gần thời gian thực và nguồn/capacity đáp ứng.

**Tableau**

- Dùng Extract cho dashboard quản trị vùng nếu freshness theo batch 15–30 phút đáp ứng nhu cầu.
- Dùng incremental refresh nếu nguồn chủ yếu append và có khóa phù hợp.
- Reprocess một cửa sổ lịch sử hoặc full refresh định kỳ nếu dữ liệu cũ có thể được sửa.

**Looker**

- Dùng datagroup trigger theo batch ID đã publish.
- Rebuild PDT nếu Explore dùng PDT gắn với datagroup.
- Invalidate query cache sau khi dữ liệu mới sẵn sàng.
- Theo dõi thời gian trigger, rebuild và query.

**Data Studio**

- Chọn Data freshness theo khả năng connector và nhu cầu báo cáo.
- Kiểm tra giới hạn riêng của từng connector.
- Không đặt freshness ngắn hơn nhịp cập nhật nguồn nếu không có lý do.
- Theo dõi freshness của nguồn quảng cáo độc lập với warehouse.

### 22.2. Phân tích refresh interval

Warehouse có batch 15 phút:

- 15 phút tương ứng tối đa 96 batch mỗi ngày.
- 30 phút tương ứng 48 lần refresh theo lịch.
- 60 phút tương ứng 24 lần refresh theo lịch.

Nếu refresh BI mỗi 5 phút, phần lớn lần chạy có thể đọc lại cùng batch. Tăng số lần refresh nhưng không làm dữ liệu mới hơn trước khi batch tiếp theo được publish.

Một lựa chọn hợp lý là refresh sau mỗi batch thành công hoặc theo chu kỳ 15–30 phút tùy SLA và giới hạn capacity, thay vì chạy liên tục mỗi 5 phút.

### 22.3. Kiểm tra freshness SLO

Giả sử trong 100 lần đo:

- 96 lần source watermark age không quá 45 phút.
- 4 lần vượt 45 phút do batch bị trễ.

Freshness compliance:

\[
\frac{96}{100} \times 100 = 96\%
\]

SLO 99% chưa đạt. Cần điều tra bốn lần trễ, không chỉ tăng refresh frequency.

Nếu batch vẫn chưa tới warehouse, refresh BI thường xuyên hơn không thể giải quyết vấn đề.

## 23. Bài tập độc lập: chọn chính sách cho ba dashboard

Một công ty có ba báo cáo:

**A. Giám sát giao dịch**

- Người dùng: đội vận hành.
- Nguồn: sự kiện giao dịch.
- Dữ liệu nguồn đến khoảng mỗi 2 phút.
- Khi phát hiện bất thường, nhóm phải hành động ngay.
- Mục tiêu freshness: không quá 10 phút.
- P95 tải trang: không quá 5 giây.

**B. Báo cáo Sales ngày**

- Người dùng: quản lý bán hàng.
- Nguồn: ERP và CRM.
- Warehouse hoàn tất batch mỗi 30 phút.
- Người dùng cần xem số đơn và doanh thu trong ngày.
- Mục tiêu freshness: không quá 60 phút.
- P95 tải trang: không quá 8 giây.

**C. Báo cáo Finance tháng**

- Người dùng: Finance và Ban điều hành.
- Nguồn: ledger và invoice.
- Dữ liệu được đối soát sau khi đóng sổ.
- Báo cáo cần hoàn tất trước ngày làm việc thứ hai của kỳ tiếp theo.
- Mục tiêu là tính đúng và có thể audit.
- P95 tải trang: không quá 10 giây.

### 23.1. Yêu cầu

1. Phân loại batch, micro-batch hoặc streaming cho từng báo cáo.
2. Đề xuất Import, Extract, Live hoặc DirectQuery.
3. Đề xuất freshness SLA và query latency SLO.
4. Chọn cache TTL hoặc trigger strategy.
5. Xác định có cần incremental refresh hay không.
6. Nêu nguồn chi phí chính.
7. Đề xuất chỉ số monitoring và cảnh báo.
8. Nêu cách xử lý late-arriving data.
9. Giải thích vì sao không dùng cùng một refresh interval cho cả ba báo cáo.
10. Đề xuất cách công bố trạng thái dữ liệu cũ hoặc chưa đối soát.

### 23.2. Gợi ý tự đối chiếu

| Báo cáo | Hướng thiết kế hợp lý |
|---|---|
| Giám sát giao dịch | Micro-batch hoặc streaming tùy khả năng nguồn; Live/DirectQuery nếu nguồn đáp ứng tải; cache ngắn; cảnh báo freshness rõ. |
| Sales ngày | Micro-batch 30 phút; Import hoặc Extract; incremental refresh nếu fact lớn; cache đồng bộ batch. |
| Finance tháng | Batch theo quy trình close; Import hoặc Extract sau đối soát; trigger theo trạng thái close; giữ audit và lịch sử phiên bản. |

Finance cần ưu tiên tính đầy đủ và khả năng tái lập hơn refresh mỗi vài phút. Giám sát giao dịch cần độ trễ thấp hơn, nhưng phải thử tải và đo nguồn thực tế.

## 24. Checklist nghiệm thu

### Freshness và SLA

- [ ] Đã xác định quyết định mà dashboard hỗ trợ.
- [ ] Đã xác định nhóm người dùng và giờ sử dụng.
- [ ] Đã thống nhất freshness SLA.
- [ ] Đã phân biệt source watermark, ingestion lag và refresh lag.
- [ ] Đã thống nhất timezone.
- [ ] Đã định nghĩa late-arriving data và correction window.
- [ ] Đã quy định cách hiển thị dữ liệu cũ hoặc chưa đầy đủ.

### Hiệu năng

- [ ] Đã đo P50 và P95 query latency.
- [ ] Đã đo dashboard render time.
- [ ] Đã thử số người dùng đồng thời dự kiến.
- [ ] Đã kiểm tra query plan hoặc performance recording.
- [ ] Đã kiểm tra số visual và truy vấn trên một trang.
- [ ] Đã thử filter mặc định và filter có phạm vi lớn.
- [ ] Đã có ngưỡng cảnh báo khi P95 vượt SLO.

### Chi phí và vận hành

- [ ] Đã ước lượng ingestion, transform, storage, refresh và query cost.
- [ ] Đã tính số chu kỳ refresh theo ngày.
- [ ] Đã đánh giá incremental refresh hoặc aggregate.
- [ ] Đã kiểm tra cache TTL và cơ chế invalidation.
- [ ] Đã sắp lịch tránh cạnh tranh tài nguyên.
- [ ] Đã cấu hình retry và thông báo lỗi.
- [ ] Đã có owner cho từng pipeline và dashboard.
- [ ] Đã ghi nhận data freshness và thời điểm refresh thành công.
- [ ] Đã có runbook cho stale data và dashboard chậm.
- [ ] Đã review ngân sách và SLA định kỳ.

## 25. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu nhà cung cấp hiện hành khi thiết kế refresh, cache và extract:

1. [Manage data freshness — Data Studio](https://docs.cloud.google.com/data-studio/manage-data-freshness) — data freshness, cache, connector-specific refresh options.
2. [Caching queries and datagroups — Looker](https://docs.cloud.google.com/looker/docs/caching-and-datagroups) — query cache, datagroup, max_cache_age, persist_with và PDT rebuild.
3. [persist_for — Looker](https://docs.cloud.google.com/looker/docs/reference/param-model-persist-for) — thay đổi thời gian lưu query cache và các giới hạn.
4. [Configure scheduled refresh — Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh) — lịch refresh semantic model và giới hạn theo capacity/license.
5. [Incremental refresh and real-time data — Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/incremental-refresh-overview) — partition, incremental refresh và DirectQuery cho dữ liệu mới.
6. [Automatic page refresh — Power BI](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-automatic-page-refresh) — refresh visual, change detection và tải nguồn.
7. [Extract Your Data — Tableau](https://help.tableau.com/current/pro/desktop/en-us/extracting_data.htm) — extract, full refresh, incremental refresh và giảm dung lượng.
8. [Refresh Extracts — Tableau](https://help.tableau.com/current/pro/desktop/en-us/extracting_refresh.htm) — full, incremental và subrange refresh.
9. [Optimize for Extracts — Tableau Server](https://help.tableau.com/current/server/en-us/perf_optimize_extracts.htm) — giảm dung lượng và tối ưu lịch extract.

**Ghi nhớ:** Freshness là dữ liệu mới đến đâu; latency là mất bao lâu để dữ liệu và báo cáo sẵn sàng; cost là tài nguyên phải trả để đạt được mức dịch vụ đó. Hãy bắt đầu từ quyết định kinh doanh, đo từng đoạn của pipeline, chọn nhịp refresh phù hợp với nguồn, dùng cache và incremental processing có chủ đích, rồi theo dõi P95 và chi phí thực tế. Refresh thường xuyên hơn chỉ có ích khi dữ liệu mới đã sẵn sàng và người dùng thực sự cần nó.
