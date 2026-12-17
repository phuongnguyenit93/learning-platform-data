# Lựa chọn cập nhật theo lịch, theo sự kiện hoặc gần thời gian thực

## 1. Vì sao phải chọn chiến lược làm mới báo cáo?

Một báo cáo chỉ hữu ích khi dữ liệu đủ mới so với quyết định mà người dùng cần đưa ra. Báo cáo tài chính có thể chỉ cần cập nhật sau khi chốt sổ mỗi ngày; dashboard bán hàng có thể cần cập nhật sau mỗi đợt nạp dữ liệu; bảng theo dõi tồn kho hoặc giao dịch vận hành có thể cần hiển thị thay đổi trong vài giây hoặc vài phút.

Không phải báo cáo nào cũng cần cập nhật liên tục. Refresh quá thường xuyên có thể tăng chi phí truy vấn, tiêu thụ capacity, làm quá tải nguồn dữ liệu và tạo nhiều lần chạy không cần thiết. Refresh quá thưa có thể khiến người dùng ra quyết định dựa trên dữ liệu cũ.

Ba chiến lược phổ biến:

- **Theo lịch (scheduled refresh):** làm mới vào thời điểm hoặc chu kỳ được xác định trước.
- **Theo sự kiện (event-driven refresh):** làm mới khi một sự kiện dữ liệu hoặc quy trình nghiệp vụ xảy ra, chẳng hạn pipeline ETL hoàn tất một batch.
- **Gần thời gian thực (near-real-time):** dữ liệu được đưa tới nơi truy vấn và hiển thị với độ trễ thấp, thường qua streaming, CDC, DirectQuery/live query hoặc cơ chế polling phù hợp.

Ba chiến lược này có thể kết hợp. Một mô hình dữ liệu có thể được cập nhật theo sự kiện sau mỗi batch, dashboard vẫn dùng cache vài phút, còn trang giám sát vận hành truy vấn trực tiếp với chu kỳ ngắn.

Bài này hướng dẫn xác định freshness SLA, chọn chiến lược phù hợp, cấu hình refresh trên các nền tảng BI, xử lý incremental refresh, theo dõi lỗi và xây dựng ví dụ triển khai.

Đây là bài thuộc chương **Cập nhật báo cáo** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt refresh dữ liệu nguồn, refresh semantic model/extract, cache invalidation và refresh visual.
2. Chọn cập nhật theo lịch, theo sự kiện hoặc gần thời gian thực theo nhu cầu nghiệp vụ.
3. Tính freshness end-to-end thay vì chỉ nhìn thời điểm refresh gần nhất.
4. Thiết kế lịch refresh dựa trên thời điểm dữ liệu sẵn sàng, thời lượng xử lý và giới hạn tài nguyên.
5. Xây dựng event-driven refresh có kiểm soát, retry và chống chạy trùng.
6. Phân biệt full refresh với incremental refresh.
7. Xử lý dữ liệu đến trễ, cập nhật bản ghi cũ và xóa dữ liệu.
8. Theo dõi gateway, credentials, lịch chạy, lịch sử refresh và cảnh báo.
9. Thiết kế SLA và runbook vận hành cho báo cáo.

## 2. Phân biệt các lớp làm mới

Từ lúc dữ liệu phát sinh đến lúc người dùng nhìn thấy trên dashboard có thể có nhiều bước. Một lịch refresh chỉ điều khiển một hoặc một vài bước trong chuỗi đó.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Source update | Dữ liệu gốc đã thay đổi chưa? | Đơn hàng mới được ghi vào hệ thống giao dịch |
| Ingestion/ETL | Dữ liệu đã được nạp và xử lý chưa? | Batch dữ liệu được ghi vào warehouse |
| Model/extract refresh | Bản sao hoặc mô hình BI đã cập nhật chưa? | Power BI Import refresh, Tableau extract refresh, PDT rebuild |
| Cache freshness | Kết quả truy vấn cũ còn được phép dùng không? | Query cache hoặc data freshness threshold |
| Visual/page refresh | Biểu đồ đã gửi truy vấn hoặc tải lại chưa? | Power BI Automatic Page Refresh, reload trang dashboard |
| Report delivery | Bản báo cáo đã được gửi tới người nhận chưa? | Scheduled email hoặc subscription |

Ví dụ, trang dashboard được tải lại mỗi phút không có nghĩa dữ liệu nguồn cũng được nạp mỗi phút. Nếu semantic model chỉ refresh mỗi giờ, trang có thể tải lại cùng một bản dữ liệu trong nhiều lần.

Tương tự, refresh extract thành công không bảo đảm người dùng nhìn thấy dữ liệu mới ngay nếu truy vấn vẫn được phục vụ từ cache cũ hoặc report chưa gửi truy vấn mới.

## 3. Xác định freshness SLA

Freshness là độ trễ từ lúc dữ liệu phát sinh hoặc sẵn sàng ở nguồn đến lúc người dùng có thể xem dữ liệu đó trong báo cáo.

Một cách phân rã:

```text
Freshness end-to-end
= source arrival lag
+ ingestion / transformation time
+ wait until refresh starts
+ model or extract refresh duration
+ cache propagation / visual reload delay
```

Không phải hệ thống nào cũng có đủ telemetry để đo từng thành phần. Tuy nhiên, cần ghi nhận ít nhất thời điểm dữ liệu nguồn sẵn sàng, thời điểm refresh bắt đầu/kết thúc và thời điểm dashboard phản ánh dữ liệu mới.

### 3.1. Ví dụ tính freshness

Giả sử:

- Giao dịch phát sinh lúc 09:00.
- Pipeline nạp dữ liệu hoàn tất lúc 09:08.
- Refresh semantic model bắt đầu lúc 09:10 và kết thúc lúc 09:16.
- Cache hoặc visual được làm mới lúc 09:18.

Độ trễ từ lúc giao dịch phát sinh đến khi người dùng nhìn thấy dữ liệu:

```text
09:18 - 09:00 = 18 phút
```

Nếu SLA yêu cầu dữ liệu mới trong vòng 20 phút, ví dụ này đạt SLA. Nếu chỉ nhìn thời gian chạy refresh là 6 phút, nhóm BI có thể đánh giá thiếu độ trễ 12 phút trước khi refresh bắt đầu và sau khi refresh kết thúc.

### 3.2. Viết SLA rõ ràng

Một SLA freshness nên nêu:

- Đối tượng dữ liệu hoặc dashboard.
- Mốc bắt đầu tính tuổi dữ liệu: event time, source commit time hay batch completion time.
- Mức trễ tối đa, ví dụ p95 dưới 30 phút.
- Cửa sổ vận hành và ngày nghỉ.
- Thời điểm dữ liệu được coi là hoàn tất.
- Cách xử lý khi pipeline hoặc refresh thất bại.
- Ai nhận cảnh báo và thời gian phản hồi.

Không dùng cụm từ “real-time” nếu chưa xác định độ trễ tối đa. Với một hệ thống cập nhật mỗi 5 phút, nên ghi “near-real-time, mục tiêu freshness 5–10 phút” thay vì hứa dữ liệu tức thời.

## 4. Chiến lược cập nhật theo lịch

Scheduled refresh chạy vào thời điểm hoặc chu kỳ cố định, ví dụ mỗi giờ, mỗi ngày hoặc sau giờ chốt dữ liệu.

### 4.1. Khi nào phù hợp?

- Nguồn dữ liệu cập nhật theo batch.
- Người dùng chỉ cần dữ liệu mới ở một số thời điểm.
- Tác vụ refresh tốn tài nguyên và cần tránh giờ cao điểm.
- Dữ liệu được chốt theo ngày, tuần hoặc tháng.
- Nền tảng không có event trigger phù hợp.

Ví dụ:

| Báo cáo | Tần suất gợi ý | Lý do |
|---|---|---|
| Doanh thu điều hành | Mỗi giờ trong giờ làm việc | Hỗ trợ theo dõi hoạt động trong ngày |
| Báo cáo tài chính | Sau khi batch chốt ngày hoàn tất | Tránh đọc dữ liệu chưa đối soát |
| Hiệu quả chiến dịch | Mỗi 4 giờ | Dữ liệu marketing không cần cập nhật từng phút |
| KPI nhân sự | Hằng ngày | Nguồn cập nhật theo batch đêm |
| Báo cáo tháng | Sau khi quy trình đóng kỳ hoàn tất | Dữ liệu cần được kiểm tra và khóa kỳ |

Các tần suất chỉ là ví dụ. Chọn chu kỳ dựa trên tốc độ dữ liệu đến, nhu cầu quyết định, thời lượng refresh và quota của nền tảng.

### 4.2. Cách thiết kế lịch

1. Xác định thời điểm pipeline dữ liệu hoàn tất.
2. Đo thời lượng refresh ở tải bình thường và tải cao.
3. Đặt lịch sau thời điểm dữ liệu sẵn sàng, có khoảng đệm.
4. Rải lịch của các semantic model/extract để tránh chạy đồng loạt.
5. Đảm bảo refresh kết thúc trước thời điểm người dùng cần báo cáo.
6. Kiểm tra timezone, daylight saving time nếu có và lịch nghỉ.
7. Thiết lập thông báo khi refresh thất bại hoặc kéo dài bất thường.

Không đặt lịch đúng vào thời điểm pipeline thường bắt đầu nếu pipeline chưa hoàn tất. Nếu refresh chạy trước khi batch commit, dashboard có thể nhận dữ liệu thiếu rồi phải chờ tới lượt tiếp theo.

### 4.3. Tránh refresh chồng lấn

Giả sử một semantic model thường refresh trong 25 phút nhưng lịch được đặt mỗi 15 phút. Nếu nền tảng cho phép nhiều lần chạy chồng lấn, database và capacity có thể chịu tải không cần thiết; nếu nền tảng xếp hàng, freshness thực tế sẽ tăng.

Nên:

- Đặt chu kỳ lớn hơn thời lượng refresh p95 có headroom.
- Không khởi động lượt mới khi lượt trước chưa hoàn tất nếu hệ thống không hỗ trợ an toàn.
- Gộp nhiều yêu cầu refresh thành một lượt khi chúng cùng phụ thuộc một batch.
- Theo dõi queue time và thời gian hoàn tất, không chỉ lịch dự kiến.

## 5. Chiến lược cập nhật theo sự kiện

Event-driven refresh khởi động khi một sự kiện dữ liệu hoặc quy trình xảy ra. Ví dụ:

- Batch ETL hoàn tất và được đánh dấu thành công.
- Một partition mới được nạp xong.
- Hệ thống đơn hàng chốt giao dịch cuối ngày.
- Một datagroup phát hiện watermark thay đổi.
- Một quy trình kiểm tra chất lượng dữ liệu chuyển sang trạng thái PASS.

### 5.1. Luồng xử lý

```mermaid
flowchart TD
    A["Nguồn phát sinh dữ liệu"] --> B["Pipeline ingest và transform"]
    B --> C["Kiểm tra chất lượng dữ liệu"]
    C --> D{"Batch đã sẵn sàng?"}
    D -->|"Chưa"| E["Ghi lỗi / chờ xử lý"]
    D -->|"Rồi"| F["Phát sự kiện refresh"]
    F --> G["Orchestrator / BI API / datagroup"]
    G --> H["Refresh model hoặc extract"]
    H --> I{"Refresh thành công?"}
    I -->|"Không"| J["Retry có giới hạn và cảnh báo"]
    I -->|"Có"| K["Invalidate cache / cập nhật trạng thái"]
    K --> L["Dashboard hiển thị dữ liệu mới"]
```

Sự kiện nên được phát sau khi dữ liệu đã commit và qua kiểm tra cần thiết. Không kích hoạt refresh chỉ vì pipeline bắt đầu chạy.

### 5.2. Các bước thiết kế

1. Chọn sự kiện có ý nghĩa nghiệp vụ, ví dụ batch_id mới đã hoàn tất.
2. Xác nhận dữ liệu đã commit và có thể đọc nhất quán.
3. Gửi yêu cầu refresh tới nền tảng BI hoặc kích hoạt cơ chế trigger.
4. Theo dõi trạng thái đến khi refresh hoàn tất.
5. Invalidate cache hoặc chờ cơ chế đồng bộ cache của nền tảng.
6. Xác minh dashboard đã phản ánh batch mới.
7. Ghi log, gửi thông báo và lưu kết quả.

### 5.3. Idempotency và chống chạy trùng

Một pipeline có thể phát lại cùng sự kiện sau retry. Nếu mỗi sự kiện đều tạo một lượt refresh mới, hệ thống sẽ lãng phí tài nguyên.

Nên dùng:

- Event ID hoặc batch ID duy nhất.
- Bảng trạng thái ghi nhận batch đã được refresh.
- Khóa chống chạy đồng thời cho cùng một semantic model.
- Debounce hoặc coalesce để gộp nhiều sự kiện đến sát nhau.
- Kiểm tra trạng thái trước khi gửi refresh mới.

Nếu có nhiều batch đến trong lúc refresh đang chạy, có thể ghi nhận batch mới nhất và chạy thêm một lượt sau khi lượt hiện tại hoàn tất. Cách này tránh bỏ sót batch nhưng không tạo một lượt refresh cho từng event nhỏ.

### 5.4. Retry và xử lý lỗi

Không retry vô hạn. Một chính sách retry nên có:

- Số lần thử tối đa.
- Exponential backoff và jitter.
- Phân biệt lỗi tạm thời với lỗi cấu hình.
- Cảnh báo khi vượt số lần thử.
- Hàng đợi hoặc trạng thái để vận hành viên xử lý lại.

Lỗi credentials, schema thay đổi hoặc quyền truy cập thường cần sửa cấu hình trước khi retry. Retry liên tục không khắc phục được lỗi cố định.

## 6. Chiến lược gần thời gian thực

Near-real-time hướng tới độ trễ thấp giữa sự kiện nguồn và dữ liệu hiển thị. Chiến lược này thường cần cả pipeline dữ liệu và lớp truy vấn hỗ trợ cập nhật nhanh.

Các mô hình thường gặp:

- **Streaming ingestion:** sự kiện được đưa vào nền tảng dữ liệu gần như liên tục.
- **Change Data Capture (CDC):** ghi nhận thay đổi từ database transaction log hoặc cơ chế tương đương.
- **DirectQuery/live query:** BI truy vấn dữ liệu nguồn khi người dùng xem hoặc tương tác.
- **Short-interval polling:** dashboard hoặc visual gửi truy vấn định kỳ với chu kỳ ngắn.
- **Push/event subscription:** nền tảng hoặc ứng dụng nhận sự kiện và cập nhật trạng thái hiển thị.

Near-real-time không đồng nghĩa mọi thành phần được cập nhật tức thì. CDC có thể đưa dữ liệu đến warehouse nhanh nhưng dashboard vẫn có cache; visual có thể polling nhanh nhưng nguồn chưa commit dữ liệu; một truy vấn trực tiếp có thể chậm nếu database quá tải.

### 6.1. Khi nào phù hợp?

- Người dùng cần phản ứng nhanh với thay đổi vận hành.
- Độ trễ vài giây hoặc vài phút có giá trị kinh doanh rõ ràng.
- Nguồn có khả năng cung cấp streaming, CDC hoặc truy vấn trực tiếp.
- Database và BI capacity đủ đáp ứng tần suất truy vấn.
- Có thể giám sát end-to-end latency và lỗi.

Ví dụ phù hợp: tồn kho tại điểm bán, trạng thái giao dịch, giám sát hệ thống, hàng đợi xử lý đơn hoặc theo dõi sự cố.

### 6.2. Khi nào không nên dùng?

- Dữ liệu nguồn chỉ được cập nhật mỗi giờ hoặc mỗi ngày.
- Người dùng chỉ ra quyết định theo ngày/tuần.
- Chi phí query liên tục lớn hơn giá trị của dữ liệu mới.
- Database không chịu được số truy vấn tăng.
- Dữ liệu phải qua đối soát hoặc kiểm duyệt trước khi công bố.

Trong các trường hợp này, refresh theo lịch hoặc theo sự kiện thường hiệu quả hơn.

## 7. Full refresh và incremental refresh

Chọn lịch hay trigger mới chỉ quyết định **khi nào** refresh. Còn full hay incremental quyết định **bao nhiêu dữ liệu** được xử lý trong một lượt.

| Kiểu | Cách làm | Ưu điểm | Rủi ro |
|---|---|---|---|
| Full refresh | Tải lại toàn bộ tập dữ liệu | Đơn giản, phản ánh đầy đủ thay đổi và xóa | Tốn thời gian, compute và băng thông |
| Incremental refresh | Chỉ nạp phần mới hoặc phần được chọn để xử lý lại | Nhanh hơn với dữ liệu lớn, giảm tải | Có thể bỏ sót cập nhật cũ hoặc bản ghi bị xóa |

### 7.1. Chọn watermark

Incremental refresh thường dựa trên một cột tăng dần:

- created_at.
- updated_at.
- transaction_id.
- batch_id.

Watermark cần phản ánh đúng phần dữ liệu mới hoặc đã thay đổi. Nếu chỉ dùng created_at trong khi giao dịch cũ có thể được sửa, incremental refresh có thể không nhận ra thay đổi.

### 7.2. Xử lý dữ liệu đến trễ

Giả sử pipeline nạp dữ liệu theo ngày nhưng giao dịch ngày hôm qua có thể đến muộn trong vòng 3 ngày. Nếu chỉ lấy ngày lớn hơn watermark cuối cùng, dữ liệu đến trễ sẽ bị bỏ sót.

Một cách xử lý là dùng lookback window:

```text
Mỗi lượt nạp lại 3 ngày gần nhất
và upsert theo khóa giao dịch
```

Lookback cần đủ dài theo phân bố độ trễ thực tế. Sau đó nên chạy đối soát định kỳ hoặc full refresh theo chu kỳ dài hơn để phát hiện sai lệch.

### 7.3. Xử lý bản ghi bị xóa

Incremental append chỉ thêm bản ghi mới không tự phát hiện bản ghi đã bị xóa khỏi nguồn. Cần một trong các cách:

- CDC có delete event.
- Soft-delete flag.
- Tombstone table.
- Reconciliation query.
- Full refresh định kỳ.

Đừng dùng incremental append nếu nghiệp vụ yêu cầu phản ánh chính xác cả cập nhật và xóa mà pipeline không có cơ chế xử lý tương ứng.

## 8. Chọn chiến lược theo yêu cầu nghiệp vụ

| Yêu cầu | Chiến lược gợi ý | Ví dụ |
|---|---|---|
| Dữ liệu chốt sau batch mỗi đêm | Theo lịch sau batch | Báo cáo tài chính ngày |
| Mỗi lần ETL hoàn tất cần cập nhật dashboard | Theo sự kiện | Báo cáo doanh thu sau batch |
| Cần xem trạng thái giao dịch trong vài phút | Near-real-time | Theo dõi vận hành |
| Nguồn cập nhật không đều nhưng có batch completion event | Theo sự kiện | Data warehouse |
| Nguồn chỉ thay đổi ít lần mỗi ngày | Theo lịch | KPI quản trị |
| Cần cập nhật visual liên tục từ DirectQuery | Near-real-time polling | Màn hình điều hành |
| Dữ liệu lớn, chủ yếu phát sinh giao dịch mới | Incremental refresh kết hợp lịch/event | Fact sales |
| Nguồn có nhiều cập nhật và xóa bản ghi cũ | CDC hoặc full reconciliation | Customer master |

Quyết định cần dựa trên SLA freshness, độ tin cậy của sự kiện, khả năng nguồn dữ liệu, chi phí và giới hạn nền tảng.

## 9. Cấu hình trên Power BI

Power BI có nhiều lớp refresh khác nhau. Cần xác định đang nói tới refresh semantic model hay refresh visual của report page.

### 9.1. Import mode: refresh semantic model

Với Import mode, dữ liệu được nạp vào semantic model. Khi nguồn thay đổi, semantic model cần được refresh để lấy dữ liệu mới.

Trong Power BI Service:

1. Mở workspace chứa semantic model.
2. Chọn semantic model.
3. Mở Settings hoặc Refresh > Schedule refresh.
4. Cấu hình credentials và gateway/cloud connection nếu cần.
5. Chọn tần suất, ngày và khung giờ.
6. Lưu cấu hình và chạy thử một lượt refresh.
7. Mở Refresh history để kiểm tra trạng thái, thời lượng và lỗi.

Scheduled refresh phù hợp với Import mode. Với nguồn on-premises, gateway phải online và credentials còn hiệu lực.

Giới hạn số lần scheduled refresh mỗi ngày phụ thuộc license/capacity. Tài liệu Microsoft hiện nêu mức tối đa 8 lần/ngày cho Power BI Pro và tối đa 48 lần/ngày cho PPU hoặc Premium/Fabric capacity; cần kiểm tra giới hạn mới nhất trước khi thiết kế lịch. Thời điểm bắt đầu cũng không phải cam kết đúng từng phút: dịch vụ nhắm tới khởi động trong khoảng 15 phút sau slot đã đặt, nhưng có thể trễ tới một giờ nếu chưa cấp được tài nguyên.

### 9.2. Incremental refresh

Incremental refresh policy xác định khoảng dữ liệu được lưu và phần thời gian cần xử lý lại. Policy thường dùng RangeStart và RangeEnd trong Power Query, cùng cột thời gian phù hợp.

Trước khi triển khai:

- Kiểm tra query folding để filter thời gian được đẩy xuống nguồn khi connector hỗ trợ.
- Chọn cột thời gian phản ánh dữ liệu mới hoặc cập nhật.
- Chọn archive period và refresh period phù hợp.
- Đánh giá dữ liệu đến trễ và cập nhật bản ghi cũ.
- Kiểm tra lần refresh đầu tiên vì có thể phải tạo các partition lịch sử.

Incremental refresh không có nghĩa chỉ thêm dòng mới trong mọi trường hợp; policy có thể làm mới lại một khoảng thời gian gần đây để nhận các cập nhật đến trễ.

### 9.3. DirectQuery: Automatic Page Refresh

Automatic Page Refresh làm mới visual trên một report page khi trang đang được sử dụng. Power BI hỗ trợ hai kiểu:

- Fixed interval: gửi truy vấn cập nhật theo chu kỳ cố định.
- Change detection: kiểm tra một measure và chỉ kích hoạt cập nhật visual khi phát hiện giá trị thay đổi.

DirectQuery là kịch bản chính. Ma trận hỗ trợ hiện hành của Microsoft cũng liệt kê fixed-interval refresh cho Direct Lake trong dedicated capacity và một số LiveConnect scenario; change detection có phạm vi hẹp hơn và khi publish lên service cần workspace thuộc Premium capacity. Khả năng sử dụng, chu kỳ tối thiểu và giới hạn phụ thuộc storage mode, capacity, workspace và thiết lập của administrator. Import mode không dùng Automatic Page Refresh để truy vấn nguồn liên tục.

Không đặt interval ngắn hơn tốc độ dữ liệu đến hoặc khả năng trả kết quả của nguồn. Polling quá dày có thể tăng query load mà không làm dữ liệu mới hơn.

### 9.4. Event-driven trong Power BI

Một pipeline orchestration có thể gọi Power BI REST API hoặc cơ chế tích hợp được hỗ trợ sau khi batch hoàn tất để yêu cầu refresh semantic model. Refresh API trả trạng thái chấp nhận yêu cầu (HTTP 202 Accepted) chứ không có nghĩa model đã refresh xong; orchestrator cần lưu refresh request, kiểm tra trạng thái hoặc refresh history rồi mới xác nhận hoàn tất. Cần kiểm tra API, quyền, loại capacity và giới hạn refresh của workspace trước khi triển khai.

Thiết kế nên có:

- Batch ID để xác định dữ liệu đã sẵn sàng.
- Kiểm tra refresh đang chạy trước khi gửi yêu cầu mới.
- Theo dõi refresh ID và trạng thái hoàn tất.
- Retry có giới hạn.
- Đối soát sau refresh.

Không nhầm việc gọi refresh semantic model với Automatic Page Refresh; một cái cập nhật dữ liệu Import, cái còn lại làm mới visual của trang đang mở.

## 10. Cấu hình trên Tableau

Tableau có thể kết nối Live hoặc dùng Extract. Chiến lược refresh phụ thuộc kiểu kết nối và nguồn dữ liệu.

### 10.1. Live connection

Với Live connection, Tableau gửi truy vấn tới nguồn khi người dùng mở hoặc tương tác với view. Dữ liệu được truy vấn từ nguồn theo thời điểm thực thi, nhưng kết quả vẫn có thể chịu ảnh hưởng của cache và năng lực database.

Live không đồng nghĩa streaming. Nếu dashboard gửi truy vấn mỗi lần người dùng tương tác, dữ liệu mới có thể xuất hiện khi truy vấn tiếp theo được thực hiện; muốn tự động cập nhật liên tục cần thêm cơ chế phù hợp.

### 10.2. Extract refresh

Extract là bản dữ liệu được lưu trong Tableau. Có thể cấu hình:

- Full refresh: thay thế toàn bộ dữ liệu extract.
- Incremental refresh: thêm dữ liệu mới dựa trên cột được chọn, nếu extract được cấu hình hỗ trợ.

Incremental refresh cần được cấu hình trước khi publish extract. Nếu nguồn thay đổi cấu trúc hoặc có cập nhật bản ghi cũ, cần đánh giá full refresh hoặc khoảng thời gian cần nạp lại.

### 10.3. Lịch và refresh thủ công

Trên Tableau Server hoặc Tableau Cloud, người có quyền phù hợp có thể cấu hình lịch refresh cho published extract. Tùy môi trường, lịch có thể theo giờ, ngày, tuần hoặc tháng. Quản trị viên có thể bật thông báo khi refresh thất bại.

Tableau Bridge có thể tham gia làm mới nguồn dữ liệu nằm trong mạng riêng khi cấu hình kết nối yêu cầu. Cần theo dõi trạng thái Bridge, credentials và hàng đợi refresh.

## 11. Cấu hình trên Looker

Looker có thể phối hợp cache, datagroup và Persistent Derived Table (PDT) để đồng bộ với quy trình ETL.

### 11.1. Datagroup trigger

Datagroup có thể theo dõi một giá trị trigger, chẳng hạn batch ID lớn nhất trong bảng kiểm soát ETL:

```lookml
datagroup: sales_etl {
  sql_trigger:
    SELECT MAX(batch_id)
    FROM analytics.etl_control ;;
  max_cache_age: "24 hours"
}
```

Khi giá trị trigger thay đổi, datagroup chuyển sang trạng thái triggered. Looker có thể rebuild PDT dùng datagroup đó; sau khi hoàn tất, Looker chuyển datagroup về ready và invalidate cached results của Explore gắn với datagroup.

### 11.2. Gắn datagroup với Explore

```lookml
explore: orders {
  persist_with: sales_etl
}
```

Khi ETL cập nhật batch ID sau khi dữ liệu đã sẵn sàng, Looker chạy câu SQL trigger theo chu kỳ Datagroup and PDT Maintenance Schedule của database connection. Câu trigger phải trả đúng một hàng và một cột. Khi giá trị thay đổi, Looker rebuild PDT dùng datagroup; sau khi rebuild xong, datagroup chuyển sang ready và cache của Explore liên quan được invalidate. Vì vậy event detection không diễn ra tức thì tại thời điểm ETL commit; độ trễ còn phụ thuộc chu kỳ kiểm tra và thời gian rebuild.

Phân biệt hai tham số:

- sql_trigger hoặc interval_trigger quyết định khi datagroup được kích hoạt.
- max_cache_age chỉ đặt tuổi tối đa của cache. Chỉ khai báo max_cache_age không tự kích hoạt rebuild PDT.

Có thể kết hợp trigger với max_cache_age làm cơ chế dự phòng nếu pipeline không phát hiện batch mới; khi trigger không chạy, cache vẫn hết hạn theo tuổi tối đa đã đặt.

### 11.3. Scheduled delivery

Looker cũng hỗ trợ lập lịch gửi Look hoặc dashboard qua email hoặc destination được cấu hình. Đây là lịch phân phối kết quả, khác với lịch ETL hoặc lịch rebuild PDT. Một scheduled delivery có thể kích hoạt truy vấn và gửi báo cáo, nhưng không thay thế cơ chế cập nhật dữ liệu nguồn.

## 12. Cấu hình trên Data Studio

Data Studio có các cơ chế data freshness và refresh report. Cần phân biệt:

- Data freshness của data source quyết định khoảng thời gian kết quả truy vấn có thể được phục vụ từ bộ nhớ.
- Refresh data thủ công yêu cầu lấy dữ liệu mới và đặt lại freshness window.
- Auto refresh của report làm trang hoặc biểu đồ gửi yêu cầu cập nhật theo thiết lập, nhưng không tự thay đổi freshness policy của data source.

Nếu report auto refresh thường xuyên hơn data freshness threshold, chart có thể tiếp tục nhận kết quả từ memory cache thay vì truy vấn lại nguồn.

Data freshness còn phụ thuộc connector. Ví dụ, một số nguồn BigQuery hoặc database cho phép chọn khoảng phút/giờ; một số connector Google marketing có ngưỡng cố định; extracted data source có cơ chế riêng. Với blend, freshness của nguồn kết hợp bị giới hạn bởi cấu hình freshness của các nguồn thành phần.

Với blended data source, Data Studio dùng ngưỡng freshness ngắn nhất trong các nguồn thành phần. Ví dụ một nguồn Sheets có ngưỡng 15 phút và một nguồn BigQuery có ngưỡng 4 giờ thì blend dùng ngưỡng 15 phút. Refresh thủ công cũng có cooldown một phút; yêu cầu refresh lặp lại trong khoảng này sẽ không tạo một lượt refresh mới.

Vì vậy, không xem Data Studio auto refresh là event-driven pipeline hay bảo đảm near-real-time. Cần kiểm tra data freshness của từng connector và thời điểm dữ liệu nguồn thực sự được cập nhật.

## 13. Thiết kế lịch và trigger có khả năng vận hành

Một chiến lược refresh tốt cần xử lý cả trường hợp bình thường lẫn lỗi.

### 13.1. Lập lịch theo phụ thuộc dữ liệu

Ví dụ pipeline:

1. Nạp dữ liệu đơn hàng.
2. Chuẩn hóa khách hàng và sản phẩm.
3. Tính bảng tổng hợp doanh thu.
4. Kiểm tra chất lượng và đối soát.
5. Refresh semantic model hoặc extract.
6. Xác minh số liệu và cập nhật trạng thái báo cáo.

Không refresh dashboard trước khi các dependency quan trọng hoàn tất. Nếu một bảng dimension cập nhật sau fact, báo cáo có thể hiển thị mã thay vì tên hoặc phân loại chưa mới.

### 13.2. Đặt lịch lệch nhau

Nếu 20 semantic model cùng refresh lúc 08:00, hệ thống có thể tạo một đỉnh tải lớn. Hãy chia lịch theo nhóm, độ ưu tiên hoặc dependency. Báo cáo quan trọng có thể chạy trước; báo cáo ít dùng chạy sau.

### 13.3. Giới hạn concurrency

Nếu nền tảng cho phép, giới hạn số refresh đồng thời để tránh làm quá tải nguồn. Cần theo dõi queue và thời gian hoàn tất; giới hạn quá thấp có thể khiến nhiều job bị trễ.

### 13.4. Không refresh khi dữ liệu chưa ổn định

Một batch có thể ghi nhiều bảng trong nhiều transaction. Trigger chỉ nên được phát khi tất cả bảng cần thiết đã commit và kiểm tra chất lượng hoàn tất. Có thể dùng trạng thái batch như:

```text
PENDING -> LOADING -> VALIDATING -> READY -> CONSUMED
```

Chỉ phát sự kiện refresh khi batch chuyển sang READY. Sau khi BI refresh và đối soát xong, có thể ghi nhận CONSUMED hoặc trạng thái tương đương.

## 14. Giám sát refresh và freshness

Các chỉ số cần theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Last successful refresh | Lần refresh thành công gần nhất |
| Refresh duration | Thời gian chạy mỗi lượt |
| Refresh queue time | Thời gian chờ trước khi chạy |
| Failure rate | Tỷ lệ refresh thất bại |
| Retry count | Số lần retry |
| Source watermark | Mốc dữ liệu mới nhất đã nạp |
| Model watermark | Mốc dữ liệu mới nhất trong model/extract |
| Report freshness | Độ trễ thực tế người dùng nhìn thấy |
| Schedule lag | Chênh lệch giữa giờ dự kiến và giờ bắt đầu thực tế |
| Resource consumption | CPU, memory, capacity, query bytes hoặc compute cost |

### 14.1. Cảnh báo

Nên tạo cảnh báo khi:

- Refresh thất bại.
- Refresh chạy lâu hơn ngưỡng.
- Không có lần refresh thành công trong cửa sổ SLA.
- Source watermark mới hơn model watermark quá lâu.
- Queue tăng liên tục.
- Credentials hết hạn hoặc gateway offline.
- Refresh hoàn tất nhưng số dòng hoặc tổng kiểm soát sai.

Một cảnh báo “refresh success” chưa đủ để xác nhận dữ liệu đúng. Cần kiểm tra thêm watermark, row count, totals và trạng thái kiểm tra chất lượng.

### 14.2. Runbook khi refresh thất bại

1. Xác định job, semantic model/extract và batch liên quan.
2. Kiểm tra lỗi và thời điểm bắt đầu/kết thúc.
3. Xác minh nguồn đã sẵn sàng chưa.
4. Kiểm tra gateway, network, credentials và quyền.
5. Kiểm tra schema hoặc kiểu dữ liệu có thay đổi không.
6. Kiểm tra query timeout, quota và capacity.
7. Sửa nguyên nhân trước khi retry.
8. Chạy lại refresh và xác minh dữ liệu.
9. Cập nhật freshness và thông báo cho người dùng nếu SLA bị vi phạm.

Không xóa lịch sử hoặc tạo nhiều lượt retry thủ công khi chưa xác định nguyên nhân. Việc đó có thể làm tăng tải và khiến khó truy vết.

## 15. Ví dụ thực hành: chọn refresh cho báo cáo bán hàng

**Tình huống giả định riêng:** hệ thống bán hàng có pipeline nạp dữ liệu mỗi 15 phút. Sau mỗi batch, pipeline ghi batch ID và trạng thái hoàn tất vào bảng kiểm soát. Dashboard doanh thu được quản lý kinh doanh sử dụng trong ngày; báo cáo tài chính chỉ được công bố sau khi đối soát cuối ngày; màn hình theo dõi tồn kho cần cập nhật trong vài phút.

### 15.1. Nhiệm vụ

1. Đề xuất chiến lược refresh cho dashboard doanh thu.
2. Đề xuất chiến lược refresh cho báo cáo tài chính cuối ngày.
3. Đề xuất kiến trúc cho màn hình tồn kho gần thời gian thực.
4. Xác định thời điểm phát event refresh sau mỗi batch.
5. Thiết kế cách chống refresh trùng khi pipeline retry cùng batch ID.
6. Chọn full hay incremental refresh cho bảng fact lớn.
7. Xác định cách xử lý giao dịch đến trễ trong 3 ngày.
8. Viết SLA freshness cho từng báo cáo.
9. Liệt kê chỉ số cần theo dõi và cảnh báo.
10. Thiết kế runbook cho trường hợp refresh thất bại do gateway hoặc credentials.

### 15.2. Gợi ý tự đối chiếu

| Báo cáo | Chiến lược phù hợp | Lý do |
|---|---|---|
| Dashboard doanh thu trong ngày | Event-driven sau batch READY, có thể kết hợp cache ngắn | Cập nhật sau khi dữ liệu đã nạp và kiểm tra |
| Báo cáo tài chính cuối ngày | Scheduled sau khi quy trình chốt và đối soát hoàn tất | Không công bố số liệu chưa khóa |
| Tồn kho vận hành | CDC/streaming kết hợp DirectQuery hoặc polling ngắn | Cần độ trễ thấp và dữ liệu cập nhật liên tục |

Với dữ liệu đến trễ trong 3 ngày, incremental refresh cần lookback window ít nhất bao phủ khoảng thời gian nghiệp vụ đã xác nhận, đồng thời upsert theo khóa giao dịch. Cần đối soát định kỳ để phát hiện thay đổi hoặc xóa ngoài cửa sổ lookback.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nhầm page refresh với data refresh | Dashboard tải lại nhưng dữ liệu vẫn cũ | Kiểm tra từng lớp freshness |
| Lên lịch trước khi ETL hoàn tất | Báo cáo thiếu dữ liệu | Trigger sau trạng thái READY |
| Refresh mọi mô hình cùng một thời điểm | Queue và tải nguồn tăng đột biến | Rải lịch theo dependency và ưu tiên |
| Refresh quá dày | Tăng chi phí, quota và tải database | Chọn chu kỳ theo source cadence và SLA |
| Dùng event không có batch ID | Refresh lặp và khó truy vết | Dùng event ID/watermark |
| Retry vô hạn | Tạo tải và che lấp lỗi cố định | Retry có giới hạn, backoff và cảnh báo |
| Incremental chỉ dựa trên created_at | Bỏ sót cập nhật bản ghi cũ | Dùng updated_at, CDC hoặc lookback |
| Không xử lý delete | Dữ liệu đã xóa vẫn tồn tại trong báo cáo | CDC delete, tombstone hoặc full reconciliation |
| Dùng DirectQuery để polling quá ngắn | Nguồn bị quá tải | Đo query load và chọn interval hợp lý |
| Tin rằng refresh success đồng nghĩa dữ liệu đúng | Dashboard có thể đã nạp dữ liệu thiếu/sai | Kiểm tra watermark, row count và totals |
| Không theo dõi gateway/credentials | Refresh thất bại kéo dài | Giám sát trạng thái và hạn dùng credentials |
| Không công bố thời điểm dữ liệu | Người dùng hiểu sai độ mới | Hiển thị last refresh và freshness SLA |

## 17. Checklist trước khi phát hành

- [ ] Đã xác định freshness SLA theo từng báo cáo.
- [ ] Đã phân biệt source update, ingestion, model/extract, cache và visual refresh.
- [ ] Đã xác định thời điểm dữ liệu nguồn thực sự sẵn sàng.
- [ ] Đã chọn scheduled, event-driven hoặc near-real-time theo nhu cầu.
- [ ] Lịch refresh có khoảng đệm sau pipeline.
- [ ] Các job đã được rải lịch để tránh burst.
- [ ] Đã xác định full hay incremental refresh.
- [ ] Watermark phản ánh đúng dữ liệu mới và dữ liệu được cập nhật.
- [ ] Đã có chiến lược late-arriving data và delete.
- [ ] Event trigger có event ID/batch ID và chống chạy trùng.
- [ ] Retry có giới hạn, backoff và cảnh báo.
- [ ] Gateway, credentials, network và quyền đã được xác minh.
- [ ] Đã kiểm tra queue, duration, quota và capacity.
- [ ] Đã đối soát row count, totals và watermark sau refresh.
- [ ] Có dashboard hoặc log theo dõi last successful refresh.
- [ ] Có runbook xử lý lỗi và owner nhận cảnh báo.
- [ ] Người dùng biết thời điểm cập nhật gần nhất và giới hạn freshness.

## 18. Tài liệu tham khảo

- Microsoft Power BI: [Configure scheduled refresh](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh)
- Microsoft Power BI: [Data refresh in Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-data)
- Microsoft Power BI: [Automatic page refresh](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-automatic-page-refresh)
- Microsoft Power BI: [Refresh Dataset REST API](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/refresh-dataset)
- Microsoft Power BI: [Configure incremental refresh and real-time data](https://learn.microsoft.com/en-us/power-bi/connect-data/incremental-refresh-overview)
- Tableau: [Refresh data on a schedule](https://help.tableau.com/current/server/en-us/schedule_add.htm)
- Tableau: [Refresh extracts](https://help.tableau.com/current/pro/desktop/en-us/extracting_refresh.htm)
- Google Cloud Looker: [Datagroup parameter](https://docs.cloud.google.com/looker/docs/reference/param-model-datagroup)
- Google Cloud Looker: [Caching queries and rebuilding PDTs with datagroups](https://docs.cloud.google.com/looker/docs/caching-and-datagroups)
- Google Cloud Data Studio: [Manage data freshness](https://docs.cloud.google.com/data-studio/manage-data-freshness)

**Kết luận:** Chọn refresh theo lịch khi dữ liệu đến theo chu kỳ và nhu cầu cập nhật có thể dự đoán; chọn event-driven khi cần làm mới sau một mốc dữ liệu đã hoàn tất; chọn near-real-time khi quyết định thực sự cần độ trễ thấp và nguồn cùng nền tảng đủ năng lực. Luôn đo freshness end-to-end, phân biệt refresh dữ liệu với refresh visual/cache, xử lý dữ liệu đến trễ và giám sát trạng thái sau mỗi lượt chạy. Chiến lược tốt là chiến lược đáp ứng SLA với chi phí và độ phức tạp vận hành phù hợp.
