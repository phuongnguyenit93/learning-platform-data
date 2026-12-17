# Tối thiểu hóa dữ liệu cá nhân cần dùng cho mục tiêu phân tích

## Mục tiêu học tập

Trong chương **Trách nhiệm với dữ liệu** của module **DATA_ANALYTICS**, một kết quả phân tích có ích không đòi hỏi phải thu thập mọi trường có sẵn. Nhóm phân tích cần xác định dữ liệu nào thực sự cần để trả lời câu hỏi kinh doanh, mức chi tiết nào đủ dùng, ai cần truy cập và khi nào dữ liệu không còn cần thiết.

Câu hỏi trọng tâm của bài:

> **Làm thế nào chỉ sử dụng lượng dữ liệu cá nhân tối thiểu cần thiết để tạo ra kết quả phân tích có ích, có thể kiểm chứng và hạn chế rủi ro cho người dùng?**

Sau bài, người học có thể:

1. Chuyển câu hỏi kinh doanh thành mục đích phân tích, population, đơn vị quan sát và đầu ra cần thiết.
2. Phân biệt dữ liệu định danh trực tiếp, quasi-identifiers, dữ liệu hành vi và thuộc tính nhạy cảm.
3. Đánh giá từng trường dữ liệu theo mức độ cần thiết và giá trị phân tích.
4. Giảm số trường, số bản ghi, độ chính xác, thời gian lưu và phạm vi người truy cập.
5. Chọn thời điểm tổng hợp, loại bỏ hoặc thay thế định danh phù hợp với bài toán.
6. Hiểu giới hạn của pseudonymization, hashing, aggregation và anonymization.
7. Nhận diện rủi ro tái nhận diện qua kết hợp nhiều trường và các truy vấn lặp.
8. Viết SQL/Python/R để chỉ lấy và giữ các biến cần thiết.
9. Cân bằng giảm dữ liệu với chất lượng ước lượng, kiểm soát confounding và đánh giá fairness.
10. Xây dựng quy trình access, retention, deletion và audit cho dữ liệu phân tích.
11. Ghi lại quyết định tối thiểu hóa trong metric/data contract để người khác review.
12. Hoàn thành **24 bài tập có đáp án** về lựa chọn trường, giảm độ chi tiết và kiểm soát rủi ro.

> **Các số liệu và tình huống trong bài đều là giả lập phục vụ học tập**, không phải dữ liệu khách hàng hoặc số liệu vận hành thật. Bài học áp dụng nguyên tắc trách nhiệm với dữ liệu vào công việc phân tích của DATA_ANALYTICS. SPECIAL_NOTE được truyền rỗng; không có ràng buộc bổ sung riêng cho bài này.

## 1. Data minimization là gì?

**Tối thiểu hóa dữ liệu (data minimization)** là nguyên tắc chỉ thu thập, truy cập, xử lý, chia sẻ và lưu giữ những dữ liệu phù hợp, liên quan và cần thiết cho một mục đích đã xác định.

Trong phân tích dữ liệu, nguyên tắc này không chỉ có nghĩa là bỏ cột tên hoặc email. Có thể tối thiểu hóa theo nhiều chiều:

- **Trường dữ liệu:** chỉ chọn những thuộc tính cần cho câu hỏi.
- **Số bản ghi:** chỉ dùng population và khoảng thời gian phù hợp.
- **Độ chi tiết:** dùng tuần thay vì timestamp chính xác, vùng rộng thay vì địa chỉ cụ thể.
- **Khả năng liên kết:** hạn chế join với bảng định danh hoặc nguồn khác.
- **Phạm vi truy cập:** chỉ cấp dữ liệu mức dòng cho người thực sự cần.
- **Thời gian lưu:** xóa hoặc làm giảm khả năng nhận diện khi hết mục đích.
- **Đầu ra:** chia sẻ số liệu tổng hợp thay vì bản ghi cá nhân nếu đủ dùng.

Một câu hỏi kiểm tra đơn giản cho từng trường:

> **Nếu bỏ trường này, mục tiêu phân tích có còn đạt được với chất lượng chấp nhận được không?**

Nếu câu trả lời là có, trường đó có thể không cần thiết. Nếu câu trả lời là không, cần ghi rõ nó hỗ trợ bước nào, ai sử dụng, có thể thay bằng dữ liệu ít chi tiết hơn không và khi nào sẽ loại bỏ.

### 1.1. Data minimization không phải “giữ càng ít càng tốt” một cách máy móc

Bỏ một biến cần thiết có thể làm kết quả sai lệch. Ví dụ, khi đánh giá chênh lệch activation giữa các kênh, nếu channel là biến giải thích chính thì không thể bỏ channel trước khi tính kết quả. Nếu thiết kế nghiên cứu cần điều chỉnh theo cohort hoặc platform để kiểm tra confounding, bỏ các biến đó có thể làm kết luận kém tin cậy.

Mục tiêu là **giảm dữ liệu không cần thiết trong khi giữ đủ thông tin để trả lời câu hỏi một cách hợp lệ**. Cần đánh giá cả giá trị phân tích, rủi ro riêng tư và cách xử lý thay thế.

### 1.2. Phân biệt các hành động

| Hành động | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Data minimization** | Giảm dữ liệu về mức cần thiết | Không lấy email khi chỉ cần tỷ lệ activation |
| **Data aggregation** | Gộp nhiều bản ghi thành nhóm | Đếm activation theo tuần và kênh |
| **Pseudonymization** | Thay định danh bằng mã khác, vẫn có thể liên kết | Dùng account token thay account ID |
| **Anonymization** | Biến đổi để không còn khả năng nhận diện hợp lý trong bối cảnh áp dụng | Công bố thống kê đã kiểm soát nguy cơ tái nhận diện |
| **Access restriction** | Giới hạn ai được xem dữ liệu | Analyst chỉ truy cập bảng đã token hóa |
| **Retention limitation** | Giữ dữ liệu trong thời gian cần thiết | Xóa extract tạm sau khi hoàn tất và kiểm tra |

Các khái niệm này có thể kết hợp nhưng không thay thế nhau. Pseudonymization không tự động làm dữ liệu trở thành anonymous. Một bảng đã aggregate vẫn có thể tiết lộ thông tin nếu nhóm quá nhỏ hoặc có thể đối chiếu với nguồn khác.

## 2. Bắt đầu từ mục đích, không bắt đầu từ danh sách cột

Một yêu cầu như “phân tích hành vi khách hàng” quá rộng để quyết định dữ liệu nào cần dùng. Trước khi truy cập nguồn, analyst nên viết một **purpose statement** cụ thể.

Ví dụ:

> “Ước lượng tỷ lệ account đủ điều kiện hoàn tất activation trong vòng 7 ngày, so sánh theo acquisition channel trong các cohort tuần của quý gần nhất, nhằm xác định kênh cần được điều tra thêm.”

Từ câu này có thể xác định:

- **Population:** account đã đủ điều kiện trong kỳ.
- **Unit of analysis:** một account trong một cohort đủ điều kiện.
- **Outcome:** có hoàn tất activation trong 7 ngày hay không.
- **Time anchor:** thời điểm account đủ điều kiện.
- **Dimensions:** acquisition channel và cohort tuần.
- **Output:** eligible count, activated count và activation rate theo kênh/cohort.
- **Decision:** xác định nơi cần điều tra, chưa tự động kết luận kênh gây ra khác biệt.

Câu hỏi này chưa yêu cầu tên, email, số điện thoại, địa chỉ nhà, ngày sinh chính xác, nội dung chat, toàn bộ lịch sử sự kiện hoặc vị trí GPS.

### 2.1. Viết rõ đầu ra trước khi chọn input

Một đầu ra có thể chỉ cần:

| Cohort week | Channel | Eligible accounts | Activated D7 | Activation rate |
| --- | --- | ---: | ---: | ---: |
| 2026-W05 | Organic | 50 | 25 | 50% |
| 2026-W05 | Paid | 50 | 22 | 44% |
| **Tổng** | **All** | **100** | **47** | **47%** |

Đây là **bảng tổng hợp giả lập**. Nếu đầu ra cuối cùng chỉ là bảng này, việc xuất toàn bộ record cá nhân sang máy analyst thường không cần thiết. Có thể tính toán trong môi trường được kiểm soát rồi chỉ xuất aggregate.

### 2.2. Đặt giới hạn mục đích

Purpose statement cần đủ cụ thể để trả lời:

1. Câu hỏi kinh doanh nào được giải quyết?
2. Ai là người sử dụng kết quả?
3. Kết quả hỗ trợ quyết định nào?
4. Population và khoảng thời gian nào nằm trong phạm vi?
5. Những cách sử dụng nào không thuộc phạm vi?
6. Khi nào mục đích kết thúc hoặc cần review lại?

Không dùng một mục đích rộng như “analytics”, “improve product” hoặc “future research” để biện minh cho việc giữ mọi dữ liệu có thể hữu ích sau này. Nếu xuất hiện câu hỏi mới, đánh giá lại sự cần thiết, quyền truy cập và cơ sở xử lý theo quy trình của tổ chức.

## 3. Xác định đơn vị phân tích và grain trước khi lấy dữ liệu

Một số lượng trường nhỏ không đảm bảo dữ liệu đã tối thiểu nếu mỗi dòng chứa toàn bộ lịch sử cá nhân. Ngược lại, một bảng có nhiều cột kỹ thuật có thể cần thiết trong một bước xử lý giới hạn nhưng không cần được chia sẻ ra ngoài môi trường đó.

Cần nêu rõ **grain**:

- Một dòng mỗi account.
- Một dòng mỗi account/cohort.
- Một dòng mỗi booking.
- Một dòng mỗi event.
- Một dòng mỗi ngày/kênh.
- Một dòng mỗi region/week.

Ví dụ activation D7:

- Nếu cần tỷ lệ account activation, unit là account đủ điều kiện.
- Một account có thể có nhiều activation events; phải deduplicate về account.
- Một account có thể xuất hiện trong nhiều cohort nếu định nghĩa cho phép; cần quyết định unit là account hay account-cohort.
- Nếu chỉ cần so sánh theo channel/week, output không cần giữ account-level identifier sau khi aggregate.

### 3.1. Đừng giữ event-level data nếu câu hỏi chỉ cần cohort totals

Một event table có thể chứa hàng trăm event types cho mỗi account. Nếu câu hỏi chỉ cần activation D7, pipeline có thể:

1. Chọn population đủ điều kiện.
2. Lọc đúng event activation cần thiết.
3. Tính xem event có nằm trong cửa sổ 7 ngày hay không.
4. Tổng hợp về cohort/channel.
5. Loại bỏ event-level rows khỏi lớp output của analyst.

Các event khác như page view, search text, chat content hoặc GPS trace không tự động cần thiết chỉ vì chúng nằm cùng bảng.

## 4. Phân loại dữ liệu trước khi quyết định giữ

Phân loại giúp reviewer thấy vì sao một trường có thể làm tăng nguy cơ riêng tư.

### 4.1. Direct identifiers — định danh trực tiếp

Có thể nhận diện một người hoặc account trực tiếp, tùy ngữ cảnh:

- Họ tên.
- Email.
- Số điện thoại.
- Địa chỉ cụ thể.
- Government/customer identity number.
- Ảnh chân dung hoặc giọng nói có thể nhận diện.
- Account login hoặc identifier có thể tra ngược.

Nếu mục tiêu là tính conversion theo channel, các trường này thường không cần xuất sang analytical dataset.

### 4.2. Quasi-identifiers — thuộc tính có thể nhận diện khi kết hợp

Một trường riêng lẻ có thể không chỉ ra danh tính, nhưng tổ hợp của chúng có thể thu hẹp một người:

- Ngày sinh chính xác hoặc tuổi quá chi tiết.
- Mã bưu chính nhỏ.
- Thời gian sự kiện chính xác đến giây.
- Nghề nghiệp hiếm.
- Region nhỏ kết hợp platform/device.
- Một lịch sử giao dịch đặc thù.
- Một nhóm sản phẩm ít người sử dụng.

Rủi ro tăng khi có thể nối tổ hợp này với dữ liệu công khai hoặc nguồn khác.

### 4.3. Behavioral/event data

Dữ liệu hành vi có thể nhạy cảm dù không có tên:

- Tìm kiếm, clickstream và lịch sử xem.
- Vị trí và hành trình di chuyển.
- Nội dung chat hoặc support ticket.
- Lịch sử giao dịch/booking.
- Hành vi sức khỏe, tài chính hoặc quan hệ.
- Thời điểm hoạt động và thói quen.
- Event payload hoặc free-text.

Không giả định event data là vô danh chỉ vì cột account ID đã bị bỏ.

### 4.4. Sensitive attributes và dữ liệu cần bảo vệ cao

Một số thuộc tính có thể cần kiểm soát chặt hơn theo pháp luật, chính sách và bối cảnh:

- Sức khỏe.
- Tài chính.
- Sinh trắc học.
- Quan điểm/tín ngưỡng hoặc các thuộc tính riêng tư khác.
- Nội dung liên lạc riêng tư.
- Thông tin trẻ em hoặc nhóm dễ bị tổn thương.

Việc phân loại cụ thể cần theo policy và chuyên gia privacy/legal của tổ chức. Analyst không tự gắn nhãn “không nhạy cảm” chỉ vì biến đó hữu ích cho mô hình.

### 4.5. Credentials và secrets

Password, API token, session cookie, private key và access token **không phải biến phân tích**. Không đưa chúng vào notebook, dataset, log, manifest hoặc output. Nếu lộ, xử lý theo quy trình security incident, không chỉ xóa khỏi bảng kết quả.

## 5. Ma trận cần thiết của từng trường

Tạo một data minimization matrix trước khi extract.

| Trường | Vai trò trong câu hỏi activation D7 | Quyết định | Thay thế/biến đổi |
| --- | --- | --- | --- |
| Raw account ID | Dedupe/join account và event | Chỉ dùng trong trusted zone nếu cần | Token hóa thành account key |
| Name | Không cần cho rate | Loại bỏ | Không có |
| Email/phone | Không cần cho rate | Loại bỏ khỏi analytical extract | Không có |
| Exact home address | Không cần cho channel comparison | Loại bỏ | Nếu thật sự cần geography, dùng vùng rộng |
| Eligible timestamp | Xác định cửa sổ D7 | Giữ trong bước tính có kiểm soát | Chuyển thành cohort week sau khi xác định outcome |
| Activation event timestamp | So sánh event với D7 window | Chỉ giữ trong bước tính | Chuyển thành activated_d7 boolean |
| Event payload/free text | Không cần cho activation flag | Không lấy | Chỉ tạo category đã review nếu có mục tiêu riêng |
| Acquisition channel | Dimension cần so sánh | Giữ ở dạng category chuẩn hóa | Gộp unknown/rare categories theo policy |
| Precise GPS | Không cần cho channel rate | Loại bỏ | Không thay bằng tọa độ chi tiết |
| Device model | Không nằm trong câu hỏi hiện tại | Không lấy | Nếu kiểm tracking bias, dùng platform category trong analysis riêng |
| Raw IP address | Không cần cho KPI | Loại bỏ khỏi output phân tích | Chỉ xử lý trong security pipeline có mục đích riêng |
| Account key sau aggregate | Không cần cho bảng report | Loại khỏi output | Chỉ giữ aggregate cohort/channel |

### 5.1. Ghi lý do cho trường được giữ

Một trường chỉ nên được giữ nếu có thể hoàn thành câu:

> “Trường này cần vì nó được dùng ở bước ___ để tính/kiểm ___; không có trường này thì ___; mức chi tiết thấp hơn chưa đủ vì ___; người truy cập là ___; thời gian cần giữ là ___.”

Nếu không thể giải thích rõ, trường cần được xem xét loại bỏ hoặc thay bằng biến tổng hợp.

### 5.2. Conditional use — chỉ lấy khi có câu hỏi riêng

Một số trường không cần cho KPI chính nhưng có thể cần trong investigation:

- Platform category để kiểm tra tracking coverage.
- Region rộng để kiểm tra khác biệt vùng.
- Eligibility rule version để kiểm tra thay đổi định nghĩa.
- Experiment assignment để phân tích treatment.
- Device OS major version để tìm lỗi instrumentation.

Không nên đưa tất cả những trường này vào mọi extract. Tạo một **analysis branch** có mục đích rõ, quyền truy cập và thời hạn riêng; nếu không dùng tới, không lấy.

## 6. Giảm độ chính xác và độ chi tiết

Giảm số cột chưa đủ. Cần xem mức chi tiết của giá trị.

### 6.1. Time granularity

| Mức | Ví dụ | Khi nào dùng |
| --- | --- | --- |
| Millisecond timestamp | 2026-02-05 10:12:43.182 | Chẩn đoán thứ tự event trong phạm vi hạn chế |
| Timestamp đến phút | 2026-02-05 10:12 | Phân tích latency ở độ chi tiết cần thiết |
| Ngày | 2026-02-05 | Cohort daily hoặc SLA theo ngày |
| Tuần | 2026-W05 | Trend/cohort weekly |
| Tháng | 2026-02 | Báo cáo cấp tháng |

Nếu mục tiêu là weekly activation, timestamp chính xác đến millisecond không cần xuất trong báo cáo. Tuy nhiên, pipeline có thể cần timestamp chính xác trong môi trường hạn chế để kiểm cửa sổ D7 trước khi chuyển thành boolean/cohort.

### 6.2. Geographic granularity

- GPS latitude/longitude chính xác.
- Địa chỉ đường/phường.
- District/city.
- Region rộng.
- Quốc gia.

Chọn mức rộng nhất vẫn đủ trả lời câu hỏi. Không giữ GPS để phân tích vùng nếu city/region đã đáp ứng mục tiêu.

### 6.3. Numeric precision và bins

Thay ngày sinh chính xác bằng nhóm tuổi có thể giảm khả năng nhận diện nếu tuổi thực sự cần. Thay thu nhập chính xác bằng khoảng thu nhập có thể đủ cho một phân tích phân khúc. Nhưng binning không tự động làm dữ liệu anonymous; nhóm quá nhỏ vẫn có thể nhận diện.

### 6.4. Category reduction

Một channel hiếm có thể tạo cell chỉ một vài accounts. Có thể gộp thành “Other” nếu hợp lý cho mục tiêu và không che giấu vấn đề kinh doanh quan trọng. Nếu cần điều tra channel hiếm, dùng quy trình restricted access và báo kết quả phù hợp; không tùy tiện gộp để che bias hoặc xóa một nhóm khỏi phân tích.

## 7. Các tầng tối thiểu hóa trong vòng đời dữ liệu

Data minimization nên được áp dụng ở nhiều điểm, không chờ tới lúc xuất CSV.

| Tầng | Cách tối thiểu hóa | Câu hỏi review |
| --- | --- | --- |
| Collection | Chỉ thu thập field/event cần cho mục đích | Có thể không thu field này ngay từ đầu? |
| Ingestion | Lọc nguồn, event type và date range | Có đang ingest toàn bộ payload không? |
| Storage | Tách raw/restricted khỏi analytical tables | Ai cần raw data? |
| Transformation | Tokenize, derive flag, bin, aggregate | Có thể biến đổi sớm hơn không? |
| Analysis | Chỉ chọn population/feature cần thiết | Có cột nào chỉ “để phòng khi cần”? |
| Sharing | Chia sẻ aggregate hoặc output đã giảm chi tiết | Người nhận cần row-level không? |
| Retention | Xóa extract/intermediate khi hết mục đích | Có lịch xóa và owner không? |
| Monitoring | Audit access, export và query patterns | Có phát hiện truy cập bất thường không? |

### 7.1. Giảm càng sớm càng tốt, nhưng không phá nguồn cần thiết

Giữ raw source trong vùng kiểm soát theo policy có thể cần thiết cho audit, incident investigation hoặc nghĩa vụ lưu trữ. Tuy nhiên, analyst không nên sao chép raw source sang workspace cá nhân chỉ để tiện thao tác.

Mẫu kiến trúc thường gặp:

~~~mermaid
flowchart LR
    A["Restricted source zone"] --> B["Purpose-scoped processing"]
    B --> C["Tokenized / derived fields"]
    C --> D["Cohort and aggregate tables"]
    D --> E["Reviewed analytical output"]
    E --> F["Approved report"]
    B -. "Access-controlled only" .-> G["Short-lived diagnostic workspace"]
    G --> H["Delete after approved retention window"]
~~~

Sơ đồ là một pattern khái niệm. Ranh giới hệ thống, quyền và thời hạn cụ thể phải theo policy của tổ chức.


## 8. SQL: tính metric trong vùng kiểm soát, chỉ xuất aggregate

Ví dụ dưới đây minh họa activation D7 theo tuần và channel. Các bảng nguồn đã có account token dùng trong môi trường phân tích được kiểm soát; không lấy tên, email, phone, địa chỉ hay raw IP.

### 8.1. Chỉ chọn population đã đủ maturity

~~~sql
WITH eligible AS (
    SELECT
        account_key,
        eligible_at,
        DATE_TRUNC('week', eligible_at) AS cohort_week,
        acquisition_channel
    FROM restricted.eligible_accounts
    WHERE eligible_at >= :start_at
      AND eligible_at <  :end_at
      AND eligible_at + INTERVAL '7 days' <= :as_of_utc
),
account_outcome AS (
    SELECT
        e.account_key,
        e.cohort_week,
        e.acquisition_channel,
        CASE WHEN EXISTS (
            SELECT 1
            FROM restricted.product_events AS p
            WHERE p.account_key=e.account_key
              AND p.event_name='activation_complete'
              AND p.event_at >= e.eligible_at
              AND p.event_at < e.eligible_at + INTERVAL '7 days'
        ) THEN 1 ELSE 0 END AS activated_d7
    FROM eligible AS e
)
SELECT
    cohort_week,
    acquisition_channel,
    COUNT(*) AS eligible_accounts,
    SUM(activated_d7) AS activated_d7,
    SUM(activated_d7)::DECIMAL
        / NULLIF(COUNT(*),0) AS activation_rate_d7
FROM account_outcome
GROUP BY cohort_week, acquisition_channel
ORDER BY cohort_week, acquisition_channel;
~~~

Các placeholder dạng :start_at, :end_at và :as_of_utc được bind bởi SQL client/BI tool; thay bằng parameter binding an toàn của môi trường chạy, không nối chuỗi đầu vào trực tiếp vào câu query.

Query chỉ dùng account key trong bước deduplicate/join, event type cần thiết và timestamp cần để đánh giá cửa sổ D7. Kết quả cuối chỉ còn cohort, channel và counts/rate. Các dòng account-level không cần xuất cho người xem dashboard.

Trong production, cần kiểm thêm:

- Một dòng eligible cho đúng unit đã định.
- Account token không NULL và không trùng ngoài rule.
- Timezone và snapshot/as-of thống nhất.
- Channel được chuẩn hóa và có bucket unknown.
- Cohort chưa đủ D7 không bị gắn failure.
- Event bị duplicate không làm tăng numerator.
- Source event có thể late-arrive; cần watermark/buffer.
- Người chạy query có quyền và mục đích phù hợp.

### 8.2. Không SELECT * để “đỡ phải sửa query sau”

Cách không nên dùng:

~~~sql
SELECT *
FROM restricted.eligible_accounts AS e
JOIN restricted.product_events AS p
  ON e.account_key=p.account_key;
~~~

Câu query này lấy mọi cột của cả hai bảng, kể cả những trường không liên quan, payload có thể nhạy cảm và các định danh không cần thiết. Nó còn có thể tạo nhiều dòng trên mỗi account do một account phát sinh nhiều events.

Ưu tiên liệt kê rõ các cột cần thiết, lọc population/event ở nguồn và aggregate về grain đầu ra. Một schema mới thêm cột nhạy cảm cũng không nên tự động chảy vào analytical extract chỉ vì query dùng dấu sao.

### 8.3. Output contract

Bảng được chia sẻ có thể chỉ gồm:

| cohort_week | acquisition_channel | eligible_accounts | activated_d7 | activation_rate_d7 |
| --- | --- | ---: | ---: | ---: |
| 2026-W05 | Organic | 50 | 25 | 50% |
| 2026-W05 | Paid | 50 | 22 | 44% |
| 2026-W05 | All | 100 | 47 | 47% |

Nếu bảng chỉ phục vụ dashboard, không cần kèm account key, event timestamp, email hoặc raw event payload. Lưu định nghĩa metric và as-of trong metadata của dataset thay vì thêm thông tin cá nhân vào mỗi row.

## 9. Pseudonymization: giảm lộ danh tính nhưng không coi là anonymization

### 9.1. Vì sao cần pseudonymous key?

Một số phép phân tích cần nối eligibility với activation event hoặc loại duplicate account. Khi đó một khóa giả danh ổn định có thể giúp nối bảng mà không đưa định danh trực tiếp vào môi trường phân tích.

Ví dụ:

- Source zone có account ID và thông tin liên hệ.
- Một tokenization service được kiểm soát tạo account token.
- Bảng eligibility và event được gắn cùng token theo một mục đích được duyệt.
- Mapping token ↔ account ID được giữ riêng, giới hạn quyền truy cập.
- Analyst chỉ thấy token và những biến đã được phê duyệt.
- Sau khi aggregate, token bị loại khỏi output chia sẻ.

### 9.2. Không dùng plain hash của email/phone làm ẩn danh

Email và số điện thoại có không gian giá trị tương đối dễ đoán. Nếu chỉ băm SHA-256(email) mà không có bí mật, người khác có thể tạo danh sách email dự đoán, băm từng giá trị rồi đối chiếu.

Một keyed HMAC hoặc token ngẫu nhiên do dịch vụ quản lý có thể giảm nguy cơ dò ngược, nhưng:

- Khóa bí mật phải được bảo vệ riêng.
- Không ghi key vào notebook/log/code.
- Cần quản lý rotation và access.
- Token ổn định vẫn cho phép liên kết hoạt động của cùng account.
- Nếu có mapping hoặc dữ liệu phụ để nối lại, dữ liệu vẫn có thể là dữ liệu cá nhân.
- Token dùng chung giữa nhiều dự án có thể tạo khả năng liên kết ngoài mục đích.

Không tự triển khai tokenization bằng một hàm hash tùy tiện. Dùng cơ chế đã được security/privacy owner phê duyệt.

### 9.3. Tách mapping khỏi analytical workspace

| Thành phần | Có thể chứa | Ai cần truy cập |
| --- | --- | --- |
| Identity vault | Account ID ↔ token mapping | Dịch vụ/nhóm được ủy quyền rất hạn chế |
| Restricted processing | Token, timestamp cần thiết, event filter | Pipeline hoặc analyst được phê duyệt |
| Analytical aggregate | Cohort, channel, counts, rates | Nhóm sử dụng kết quả |
| Published report | Chỉ tiêu đã review và limitations | Người nhận theo quyền |

Không đưa mapping file vào cùng thư mục với notebook hoặc CSV kết quả. Nếu analyst có thể tự tra token về account bằng một file nằm cạnh dữ liệu, lợi ích của pseudonymization gần như mất đi.

## 10. Aggregation, suppression và nguy cơ tái nhận diện

### 10.1. Aggregation giảm chi tiết nhưng không đảm bảo anonymity

Một bảng tổng hợp theo tuần/kênh thường giảm rủi ro hơn bảng từng account. Tuy nhiên, vẫn có thể tiết lộ thông tin khi:

- Cell chỉ có một hoặc vài cá nhân.
- Một người biết mình là thành viên duy nhất của nhóm.
- Nhiều bảng được công bố có thể nối với nhau.
- Các truy vấn gần giống nhau cho phép lấy hiệu hai tổng.
- Nhóm hiếm có thuộc tính đặc thù.
- Người xem có thông tin nền từ nguồn công khai hoặc nội bộ khác.

Vì vậy cần đánh giá cả **cell size, khả năng liên kết, ngữ cảnh người nhận và số lần truy vấn**.

### 10.2. Small-cell suppression

Giả sử policy nội bộ minh họa yêu cầu không công bố cell có denominator dưới 20. Đây chỉ là **ngưỡng giả định của bài tập**, không phải tiêu chuẩn pháp lý hoặc con số phù hợp cho mọi tổ chức.

| Channel | Eligible | Activated | Rate | Quyết định minh họa |
| --- | ---: | ---: | ---: | --- |
| Organic | 50 | 25 | 50% | Có thể hiển thị sau review |
| Paid | 50 | 22 | 44% | Có thể hiển thị sau review |
| Partner hiếm | 7 | 5 | 71,4% | Suppress |
| All | 107 | 52 | 48,6% | Kiểm disclosure từ các ô bị suppress |

Chỉ ẩn ô nhỏ chưa chắc đủ. Nếu biết tổng All và hai channel còn lại, người xem có thể suy ra cell Partner hiếm. Đây là lý do cần **complementary suppression**: đôi khi phải ẩn thêm một ô khác để ngăn phép trừ ngược.

### 10.3. Differencing attack

Giả sử report A công bố tổng của 20 accounts trong một nhóm. Report B công bố cùng nhóm nhưng loại đúng một account đã biết. Hiệu giữa hai tổng có thể tiết lộ giá trị của account đó.

Để giảm nguy cơ:

- Không cho phép người xem tùy ý tạo mọi bộ lọc gần giống nhau.
- Theo dõi các truy vấn trước đó và kết quả đã công bố.
- Suppress cả ô bổ sung khi cần.
- Giới hạn độ chi tiết và tần suất truy vấn.
- Review dashboard drill-down, export và API.
- Không công bố nhiều bảng aggregate có thể kết hợp để suy ra cell nhỏ.

### 10.4. Ngưỡng cell không phải giải pháp duy nhất

Khi chọn suppression threshold, xem xét:

- Population size và tính hiếm của thuộc tính.
- Sensitivity của outcome.
- Người nhận có thể biết thêm dữ liệu nền nào.
- Các report trước đó đã được công bố.
- Có thể drill-down hoặc export không.
- Hậu quả nếu một cell bị suy ra.
- Mục đích và quyền của người xem.

Không có một ngưỡng số lượng duy nhất thay thế đánh giá bối cảnh.

## 11. Differential privacy và các kỹ thuật nâng cao

**Differential privacy (DP)** là một khuôn khổ toán học nhằm giới hạn mức độ mà đầu ra của một phép phân tích thay đổi khi một cá nhân được thêm hoặc bỏ khỏi dataset, dưới các giả định và cơ chế đã xác định.

Cần hiểu:

- DP không chỉ là “thêm một ít random noise”.
- Phải xác định privacy unit (account, user, household...), query và contribution bounds.
- Cần chọn mechanism, privacy parameters và cách composition.
- Nhiều truy vấn dùng chung dữ liệu tiêu tốn privacy budget.
- Kết quả có trade-off giữa privacy và utility.
- Implementation phải được review và kiểm định; tự thêm noise tùy ý không tạo ra bảo đảm DP.

Nếu dùng DP, cần owner và tài liệu về privacy budget, query accounting, parameters, clipping/contribution limits và release policy. Đây là kỹ thuật chuyên sâu, không phải mặc định cần cho mọi dashboard.

## 12. Python/pandas: chỉ giữ biến cần và xuất bảng tổng hợp

Ví dụ sau dùng **bảng đã được giảm trường và token hóa trong trusted processing**. Không đưa định danh trực tiếp vào DataFrame. Các số liệu là giả lập.

### 12.1. Input tối thiểu cho bài toán activation

~~~python
import pandas as pd

eligible = pd.DataFrame([
    ("tok_001","2026-W05","Organic",1),
    ("tok_002","2026-W05","Organic",0),
    ("tok_003","2026-W05","Organic",1),
    ("tok_004","2026-W05","Organic",0),
    ("tok_005","2026-W05","Paid",1),
    ("tok_006","2026-W05","Paid",0),
    ("tok_007","2026-W05","Paid",1),
    ("tok_008","2026-W05","Paid",0),
], columns=[
    "account_token","cohort_week","channel","activated_d7"
])

assert eligible["account_token"].is_unique
assert eligible["account_token"].notna().all()
assert eligible["activated_d7"].isin([0,1]).all()
assert eligible["channel"].notna().all()

print("INPUT_MINIMIZATION_CONTRACT=PASS")
~~~

Fixture này đã loại name, email, phone, address, raw event payload và precise timestamps. Token chỉ tồn tại để deduplicate/join trong phạm vi được duyệt. Sau bước tổng hợp, token không còn cần thiết.

### 12.2. Aggregate rồi loại token

~~~python
summary = (
    eligible.groupby(
        ["cohort_week","channel"],
        as_index=False
    )
    .agg(
        eligible_accounts=("account_token","nunique"),
        activated_d7=("activated_d7","sum")
    )
)

summary["activation_rate_d7"] = (
    summary["activated_d7"]/summary["eligible_accounts"]
)

assert summary["eligible_accounts"].sum()==8
assert summary["activated_d7"].sum()==4

# Output được phép chia sẻ không có account-level token.
report = summary.copy()

assert "account_token" not in report.columns
assert report["eligible_accounts"].sum()==8
assert report["activated_d7"].sum()==4

print(report)
~~~

Kết quả trên fixture nhỏ: Organic **2/4 = 50%**, Paid **2/4 = 50%**. Đây chỉ là ví dụ code; cell size 4 có thể không đủ điều kiện công bố theo policy. Không lấy việc code đã aggregate làm bằng chứng rằng output tự động an toàn.

### 12.3. Không giữ cột không dùng chỉ để tiện

Một cách rõ ràng là khai báo allowlist trước khi xử lý:

~~~python
# source là DataFrame được đọc từ nguồn đã phê duyệt trong trusted zone.
required_columns = [
    "account_token",
    "cohort_week",
    "channel",
    "activated_d7"
]

analysis_input = source.loc[:,required_columns].copy()

assert list(analysis_input.columns)==required_columns
~~~

Allowlist giúp schema mới thêm một trường cá nhân không tự động chảy vào pipeline. Nếu câu hỏi thay đổi, review và cập nhật allowlist qua change control.


## 13. Base R: tái tạo aggregate mà không xuất account token

Ví dụ R dùng cùng fixture tám account giả lập với phần pandas.

### 13.1. Input đã tối thiểu hóa

~~~r
eligible <- data.frame(
  account_token=paste0("tok_00",1:8),
  cohort_week=rep("2026-W05",8),
  channel=c(
    "Organic","Organic","Organic","Organic",
    "Paid","Paid","Paid","Paid"
  ),
  activated_d7=c(1,0,1,0,1,0,1,0),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(eligible)==8,
  !anyDuplicated(eligible$account_token),
  all(eligible$activated_d7 %in% c(0,1)),
  all(!is.na(eligible$channel))
)
~~~

### 13.2. Tổng hợp và kiểm tra output

~~~r
summary <- aggregate(
  cbind(eligible_accounts=rep(1,nrow(eligible)),
        activated_d7=eligible$activated_d7) ~
    cohort_week + channel,
  data=eligible,
  FUN=sum
)

summary$activation_rate_d7 <- (
  summary$activated_d7/summary$eligible_accounts
)

stopifnot(
  sum(summary$eligible_accounts)==8,
  sum(summary$activated_d7)==4,
  all(summary$activation_rate_d7==0.5)
)

# Chỉ xuất bảng tổng hợp; không đưa account_token vào report.
report <- summary

stopifnot(
  !("account_token" %in% names(report)),
  sum(report$eligible_accounts)==8
)

print(report)
~~~

Kết quả này chỉ xác nhận code với fixture nhỏ. Không suy ra rằng channel rates có thể công bố an toàn; phải kiểm cell-size, disclosure risk và policy trước khi chia sẻ.

## 14. Pseudonymization, tokenization và hashing: chọn đúng cơ chế

### 14.1. So sánh các cách thay định danh

| Cách | Đặc điểm | Rủi ro/giới hạn |
| --- | --- | --- |
| Xóa identifier | Không giữ giá trị định danh trong output | Có thể vẫn tái nhận diện từ quasi-identifiers |
| Random token có mapping riêng | Dùng khóa ngẫu nhiên, mapping được bảo vệ | Mapping bị lộ sẽ cho phép liên kết lại |
| Keyed HMAC | Sinh token xác định với secret key | Lộ key làm tăng nguy cơ; token ổn định cho phép linkability |
| Plain hash | Hash trực tiếp identifier | Dễ dò bằng dictionary với email/phone phổ biến |
| Encryption | Có thể giải mã bằng key | Là bảo vệ dữ liệu khi lưu/truyền, không phải anonymization |
| Aggregation | Giữ counts/statistics thay records | Small cells, differencing và linkage vẫn có thể xảy ra |

### 14.2. Chọn token theo mục đích và phạm vi

Một token dùng cho một project có thể không nên được tái sử dụng trong project khác. Token theo purpose/domain giúp hạn chế việc nối lịch sử của cùng một người qua nhiều hệ thống.

Cần xem:

- Có cần liên kết giữa các bảng không?
- Có cần liên kết qua nhiều kỳ không?
- Có cần một token ổn định hay token theo cohort?
- Ai giữ mapping/secret?
- Có thể tạo token một chiều theo project?
- Khi hết mục đích, token và mapping được xử lý ra sao?
- Có nguồn phụ nào cho phép tái nhận diện không?

Nếu chỉ cần đếm số account trong từng tuần, có thể không cần token ổn định qua nhiều năm. Nếu cần retention cohort, có thể cần một key ổn định trong khoảng thời gian phân tích; hãy giới hạn phạm vi và thời hạn của nó.

### 14.3. Pseudonymous data vẫn cần bảo vệ

Một bảng có account token vẫn có thể được coi là dữ liệu cá nhân hoặc dữ liệu có rủi ro riêng tư tùy khả năng liên kết và bối cảnh. Tiếp tục áp dụng:

- Access controls.
- Encryption in transit/at rest theo policy.
- Retention/deletion.
- Audit logging.
- Purpose limitation.
- Disclosure review.
- Incident handling.

Không đổi tên cột từ account_id thành user_hash rồi tuyên bố dữ liệu đã anonymous.

## 15. Cân bằng data minimization với chất lượng phân tích

### 15.1. Giữ đủ biến để tránh kết luận sai

Nếu mục tiêu là so sánh activation theo channel, cần channel. Nếu cần kiểm tra event coverage khác nhau theo platform, platform category có thể cần trong một analysis branch được phê duyệt.

Bỏ biến có thể làm:

- Mất khả năng kiểm confounding.
- Không phát hiện missingness khác nhau theo nhóm.
- Gộp các population có hành vi khác nhau.
- Không đánh giá được model error theo segment.
- Không kiểm tra fairness hoặc disparate impact.
- Làm kết luận không thể tái lập.

Nguyên tắc là **chỉ giữ biến cần thiết cho câu hỏi và kiểm định được xác định**, không giữ mọi biến có thể hữu ích.

### 15.2. Sensitive attributes và fairness auditing

Một số phân tích fairness cần xem xét thuộc tính nhạy cảm hoặc nhóm được bảo vệ để phát hiện chênh lệch kết quả. Không nên tự động xóa mọi sensitive attributes trước khi kiểm tra fairness; cũng không nên thêm chúng vào mọi analytical extract.

Cách xử lý thận trọng:

1. Xác định mục tiêu fairness audit và quyết định liên quan.
2. Tham vấn privacy/legal và owner phù hợp.
3. Dùng nguồn, population và định nghĩa đã được phê duyệt.
4. Hạn chế quyền truy cập và tách khỏi feature dataset dùng cho quyết định nếu policy yêu cầu.
5. Ưu tiên báo cáo tổng hợp/nhóm đủ lớn.
6. Kiểm bias, missingness và sai số phân loại.
7. Xóa hoặc lưu theo retention policy đã duyệt.

Không suy đoán thuộc tính nhạy cảm từ tên, vị trí hoặc hành vi để lấp dữ liệu thiếu. Nếu không có dữ liệu phù hợp hoặc không được phép sử dụng, ghi rõ giới hạn của fairness analysis.

### 15.3. Causal analysis và confounders

Trong causal analysis, một biến có thể cần để kiểm soát confounding dù không phải output cuối. Nhưng không phải cứ thêm càng nhiều biến càng tốt:

- Chỉ giữ covariates có vai trò trong causal design.
- Không điều chỉnh máy móc cho mediator/collider hoặc biến hậu treatment.
- Xác định treatment, outcome, pre-treatment covariates và estimand.
- Dùng coarse categories nếu đủ cho mục tiêu và không làm sai mô hình.
- Giữ raw variables trong môi trường kiểm soát, xuất coefficients/aggregates khi đủ dùng.

### 15.4. Predictive modeling

Một mô hình dự báo có thể dùng hàng chục features nhưng chỉ một số thực sự đóng góp. Cần:

- Kiểm feature importance/stability và ablation.
- Xem performance theo thời gian và segment.
- Đánh giá incremental value của từng feature.
- Xem rủi ro privacy nếu feature là free text, precise location hoặc detailed behavior.
- Cân nhắc mô hình đơn giản hơn nếu hiệu năng tương đương.
- Không dùng feature nhạy cảm hoặc proxy có rủi ro cao nếu không có mục đích và phê duyệt rõ.

Feature selection không thay thế privacy review; một biến ít predictive vẫn có thể nhạy cảm, và một biến predictive mạnh vẫn có thể không phù hợp để sử dụng.

## 16. Quyền truy cập và chia sẻ dữ liệu

### 16.1. Need-to-know

Quyền truy cập dựa trên công việc cần làm:

- Data engineer có thể cần raw data để duy trì pipeline trong môi trường được kiểm soát.
- Analyst có thể chỉ cần tokenized records hoặc cohort aggregates.
- Product manager có thể chỉ cần dashboard đã review.
- Executive có thể chỉ cần kết luận, uncertainty và limitations.
- External recipient chỉ nhận đúng artifact đã được phê duyệt.

Không cấp quyền raw data chỉ vì một người có thể sử dụng nó sau này.

### 16.2. Chia sẻ theo lớp

| Lớp output | Ví dụ | Mức kiểm soát |
| --- | --- | --- |
| Raw identifiable | Email, phone, account ID, exact location | Rất hạn chế, chỉ theo mục đích cụ thể |
| Pseudonymous row-level | Account token, event dates, features | Hạn chế; vẫn có thể link/re-identify |
| Derived row-level | Activated D7 flag, coarse channel | Chỉ cấp nếu người nhận cần từng account |
| Aggregated | Counts/rates theo cohort/channel | Review cell size, linkage và differencing |
| Published summary | Kết quả và khuyến nghị | Kiểm duyệt disclosure và access |

### 16.3. Export review

Trước khi gửi CSV, spreadsheet, notebook hoặc chart, kiểm:

- Có identifier hoặc quasi-identifier không?
- Có hidden columns, index hoặc sheet ẩn không?
- Có raw event payload/free text không?
- Có file phụ/mapping trong archive không?
- Có cell nhỏ hoặc hiếm không?
- Có metadata, comments hoặc filename tiết lộ thông tin không?
- Người nhận có thực sự cần file mức dòng?
- Link có quyền truy cập quá rộng hoặc không hết hạn?
- Output có thể nối với báo cáo khác để suy ra cá nhân không?

Không gửi raw data qua email/chat hoặc thư mục chia sẻ chung nếu chưa có cơ chế được phê duyệt.

## 17. Retention, deletion và temporary extracts

Dữ liệu nên được giữ trong thời gian cần cho mục đích đã xác định và theo retention policy, nghĩa vụ lưu trữ và legal hold áp dụng. Không tự đặt thời hạn pháp lý.

### 17.1. Lập retention schedule

| Data asset | Mục đích | Thời hạn cần thiết | Hành động khi hết hạn | Owner |
| --- | --- | --- | --- | --- |
| Raw event source | Vận hành/đối soát theo policy | Theo policy nguồn | Archive/delete theo quy định | Data owner |
| Tokenized working extract | Tính activation D7 | Trong thời gian xử lý/review | Xóa hoặc tái tạo khi cần | Analyst/data owner |
| Cohort aggregate | Dashboard trend | Theo nhu cầu báo cáo và policy | Giữ hoặc aggregate thêm | Metric owner |
| Identity mapping | Token service | Theo mục đích liên kết đã duyệt | Revoke/delete theo quy trình | Identity service owner |
| Notebook output/cache | Phân tích tạm | Đến khi hoàn tất kiểm tra | Xóa file/cache không cần thiết | Analyst |
| Published report | Quyết định/audit | Theo policy lưu báo cáo | Archive/version/deletion | Report owner |

### 17.2. Temporary extracts là nguồn rủi ro phổ biến

Các file CSV tải về, bản sao notebook, cache, local temp folder, query result và bản export trên máy cá nhân thường bị quên. Cần:

- Dùng workspace được quản lý.
- Đặt tên/metadata có run ID và expiry.
- Không lưu bản sao ngoài approved storage.
- Tự động xóa temporary files khi job hoàn tất nếu an toàn.
- Xác nhận deletion, không chỉ xóa link.
- Xem cả backup, cache và downstream copies theo policy.
- Ghi exception nếu legal hold hoặc audit yêu cầu giữ.

### 17.3. Deletion phải theo vòng đời, không chỉ xóa một bản

Nếu một extract được copy sang ba nơi, xóa file gốc không xóa các bản sao. Data lineage và inventory giúp biết dữ liệu đã đi đâu. Khi có yêu cầu xóa hoặc hết retention, thực hiện theo quy trình tổ chức và kiểm tra downstream copies, mapping và backups trong phạm vi được yêu cầu.

## 18. Data minimization decision record

Một quyết định tối thiểu hóa cần có thể review lại khi mục đích hoặc nguồn thay đổi.

### 18.1. Template

~~~text
Analysis / purpose:
Business question and decision:
Population and unit of analysis:
Metric / outcome / time window:
Input sources and snapshot:
Required fields:
Fields excluded:
Fields transformed or coarsened:
Identifiers / tokenization method:
Join/linkage needed:
Output grain and dimensions:
Small-cell / re-identification review:
Access roles:
Temporary extract location and expiry:
Retention/deletion owner:
Quality / bias / fairness checks:
Approver(s):
Review date and trigger for reassessment:
~~~

### 18.2. Trigger để đánh giá lại

Review lại data minimization khi:

- Câu hỏi kinh doanh hoặc decision thay đổi.
- Thêm metric, segment hoặc model feature.
- Thêm nguồn dữ liệu hoặc join mới.
- Tăng độ chi tiết thời gian/địa lý.
- Chia sẻ với nhóm hoặc đối tác mới.
- Thay đổi retention hoặc cách tokenization.
- Một cell nhỏ hoặc rủi ro re-identification được phát hiện.
- Có incident, policy update hoặc data subject request.
- Model drift làm nhóm đề xuất thêm trường mới.

Không coi một phê duyệt cũ là quyền sử dụng vô thời hạn cho mọi phân tích tương lai.


## 19. Áp dụng theo từng loại bài toán analytics

Không có một schema tối thiểu dùng chung cho mọi bài toán. Bộ dữ liệu cần thiết phụ thuộc metric, unit of analysis và quyết định.

| Bài toán | Có thể cần | Thường không cần trong analytical output |
| --- | --- | --- |
| Activation/funnel | Pseudonymous account key trong bước dedupe, eligible time, event type cần thiết, channel | Name, email, phone, chat content, exact GPS |
| A/B testing | Assignment unit token, variant, eligibility, exposure/outcome window | Contact details, raw identity mapping |
| Retention/cohort | Cohort date, pseudonymous key trong bước tính return, activity flag | Full clickstream nếu chỉ cần retention periods |
| Marketing performance | Campaign/channel code, cost, aggregated conversions | Personal email, full IP, raw device IDs nếu không cần attribution |
| Forecasting | Time series aggregates, calendar/known future drivers | Individual customer histories nếu aggregate đủ dự báo |
| Customer value | Transaction amounts/status, time, token nếu cần dedupe/longitudinal linkage | Name/address, unrelated event payload |
| Text analytics | Text đã được review/redacted hoặc derived categories | Full message archive nếu chỉ cần topic counts |
| Operations | Event counts, service category, time bucket | Direct customer identifiers nếu không phục vụ incident handling |

### 19.1. Funnel analysis

Nếu chỉ cần tỷ lệ chuyển từ step A sang step B theo tuần, có thể tính các flags/step completion trong restricted processing rồi xuất counts. Nếu cần phân tích thứ tự hoặc thời gian giữa các bước, có thể cần timestamps ở bước tính; sau đó chuyển sang duration buckets hoặc quantiles theo nhóm.

Không cần giữ toàn bộ event payload cho mọi event trong hành trình nếu chỉ một số event xác định funnel.

### 19.2. A/B testing

Một test có thể cần assignment token ổn định theo randomization unit, variant và outcome. Contact information không giúp ước lượng treatment effect. Nếu cần chống duplicate assignment, token cần được quản lý trong scope của experiment; mapping về account thật chỉ dùng khi quy trình được phê duyệt yêu cầu.

### 19.3. Retention và customer value

Retention/LTV thường cần liên kết một account qua thời gian. Có thể cần token ổn định trong cửa sổ nghiên cứu, event/transaction time và amounts. Tuy nhiên, output báo cáo có thể là cohort-level retention curve hoặc value distribution; không nhất thiết phải chứa transaction-level customer history.

### 19.4. Forecasting

Nếu dự báo demand theo tuần/kênh, thường có thể dùng time series aggregate, seasonality/calendar và drivers được biết tại forecast origin. Dữ liệu từng người dùng chỉ cần nếu mô hình hoặc câu hỏi thực sự cần granular behavior và đã được review.

### 19.5. Text analytics

Text có thể chứa tên, số điện thoại, địa chỉ, thông tin tài chính/sức khỏe và chi tiết rất riêng. Trước khi phân tích:

- Xác định rõ câu hỏi và sample.
- Chỉ lấy trường văn bản cần thiết.
- Redact/transform direct identifiers theo quy trình đã duyệt.
- Giới hạn access vào text gốc.
- Ưu tiên categories/topics hoặc embeddings đã được kiểm soát nếu đáp ứng mục tiêu.
- Kiểm output để không tái xuất câu trích dẫn có thể nhận diện.
- Xóa working copies theo retention.

Không đưa toàn bộ support conversations vào mô hình chỉ vì “có thể tìm được insight”.

## 20. Checklist thực hành trước khi truy cập dữ liệu

### 20.1. Purpose và necessity

- [ ] Câu hỏi kinh doanh và quyết định được viết cụ thể.
- [ ] Population, unit of analysis và time window đã rõ.
- [ ] Metric/outcome và output grain đã định nghĩa.
- [ ] Mỗi trường có vai trò rõ trong tính toán hoặc kiểm định.
- [ ] Đã xem có thể bỏ, gộp, bin hoặc aggregate trường không.
- [ ] Không lấy trường chỉ vì nguồn có sẵn hoặc có thể hữu ích về sau.
- [ ] Câu hỏi mới sẽ được review riêng.

### 20.2. Privacy risk và linkage

- [ ] Direct identifiers được loại khỏi analytical output nếu không cần.
- [ ] Quasi-identifiers và rare categories được xem xét kết hợp.
- [ ] Behavioral/free-text data có mục đích cụ thể và access phù hợp.
- [ ] Tokenization/mapping được quản lý tách biệt.
- [ ] Không dùng plain hash của email/phone như anonymization.
- [ ] Small cells, differencing và linkage được đánh giá.
- [ ] Sensitive attributes chỉ dùng khi có purpose/approval phù hợp.

### 20.3. Quality và analytical validity

- [ ] Dữ liệu giữ lại đủ để trả lời câu hỏi hợp lệ.
- [ ] Các biến cần để kiểm confounding/missingness/fairness được cân nhắc.
- [ ] Binning/aggregation không phá time window hoặc metric definition.
- [ ] Cohort maturity, missing values và unknown groups được giữ đúng.
- [ ] Có test uniqueness/grain và reconciliation sau transformation.
- [ ] Kết quả không được diễn giải quá mức phạm vi population.

### 20.4. Lifecycle và access

- [ ] Có source owner và approved access path.
- [ ] Không copy raw identifiable data sang workspace không được duyệt.
- [ ] Output được chia sẻ ở mức thấp nhất đủ dùng.
- [ ] Temporary extracts có owner và expiry.
- [ ] Retention/deletion policy và legal hold được tuân thủ.
- [ ] Access/export logs và recipients có thể audit.
- [ ] Data minimization decision được lưu cùng run/metric contract.

## 21. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Lấy SELECT * | Thu thập cả trường mới/nhạy cảm không cần | Allowlist cột |
| Xem token là anonymous | Có thể link hoặc map ngược | Bảo vệ như dữ liệu cá nhân khi còn khả năng liên kết |
| Hash email không salt | Có thể dictionary attack | Dùng tokenization/HMAC được phê duyệt hoặc bỏ identifier |
| Giữ raw timestamps trong output | Tăng precision và linkage risk | Chuyển sang cohort/time bucket sau khi tính |
| Export row-level vì tiện | Tăng số người và nơi có thể truy cập | Aggregate trong trusted zone |
| Suppress một ô nhưng công bố tổng | Có thể suy ngược cell bị ẩn | Complementary suppression/query controls |
| Bỏ biến cần cho fairness | Không phát hiện chênh lệch theo nhóm | Audit riêng có kiểm soát và mục đích rõ |
| Bỏ confounders cần thiết | Làm ước lượng sai lệch | Giữ covariates cần cho causal design |
| Gộp mọi rare categories | Che vấn đề hoặc thay đổi estimand | Ghi rõ rule, unknown bucket và sensitivity |
| Giữ extracts vô thời hạn | Tạo copies ngoài mục đích | Retention schedule và deletion evidence |
| Dùng một approval cho mọi mục đích | Purpose creep | Review lại khi câu hỏi/nguồn/recipient thay đổi |
| Chỉ kiểm cột mà bỏ kiểm output | Aggregate vẫn có thể tái nhận diện | Review cell size, linkage và repeated queries |

### 21.1. Dấu hiệu purpose creep

Một extract ban đầu được tạo để tính activation D7, sau đó được dùng thêm để:

- Xây model propensity khác.
- Chấm điểm từng cá nhân.
- Kết hợp với support tickets.
- Phân tích một nhóm nhạy cảm.
- Gửi sang đối tác hoặc team mới.
- Giữ lại để “có thể dùng sau”.

Những mục đích này không tự động được bao phủ bởi yêu cầu ban đầu. Dừng và đánh giá lại purpose, field necessity, access, retention và approvals trước khi dùng tiếp.

## 22. Phê duyệt và giới hạn pháp lý/chính sách

Bài học này trình bày nguyên tắc và kỹ thuật phân tích có trách nhiệm, không thay thế tư vấn pháp lý hoặc policy của tổ chức.

Trước khi thu thập/chia sẻ dữ liệu cá nhân, cần theo quy trình phù hợp để xác định:

- Mục đích và cơ sở xử lý được phép.
- Vai trò của data controller/processor hoặc các bên tương ứng nếu áp dụng.
- Thông báo/quyền của cá nhân và yêu cầu liên quan.
- Phân loại dữ liệu và biện pháp bảo vệ.
- Chuyển dữ liệu, lưu trữ, retention và deletion.
- Quy trình xử lý yêu cầu, khiếu nại hoặc incident.
- Yêu cầu đánh giá tác động hoặc phê duyệt chuyên môn nếu policy/pháp luật quy định.

Không suy đoán rằng một phương pháp kỹ thuật như hashing, aggregation hoặc pseudonymization tự động đáp ứng mọi nghĩa vụ pháp lý. Khi chưa rõ, làm việc với privacy/legal và data owner trước khi truy cập hoặc phát hành.


## 23. Bài tập thực hành

**Bài 1–24** sử dụng các ví dụ activation D7 trong bài. Bảng 100 accounts, fixture 8 accounts và ví dụ Partner hiếm là **các tình huống giả lập riêng**, không cộng gộp. Hãy nêu mục đích, unit, trường cần giữ và giới hạn của mỗi câu trả lời.

### Bài 1 — Xác định mục đích

Yêu cầu “phân tích hành vi khách hàng” quá rộng. Viết lại thành một purpose statement cụ thể để đo activation D7 theo acquisition channel.

### Bài 2 — Chọn trường tối thiểu

Từ danh sách: account ID, name, email, phone, eligible timestamp, activation event timestamp, channel, exact GPS, raw IP, free-text chat, hãy chọn những trường cần cho activation D7 theo channel và giải thích.

### Bài 3 — Xác định grain

Mục tiêu là tỷ lệ account đủ điều kiện hoàn tất activation trong 7 ngày. Unit of analysis và grain của bảng eligibility nên là gì? Vì sao không đếm event rows?

### Bài 4 — Tính activation rate tổng hợp

Với 100 eligible accounts, 47 activated trong D7, tính activation rate. Đầu ra cần có numerator và denominator nào?

### Bài 5 — Channel comparison

Bảng tổng hợp có Organic 25/50 và Paid 22/50. Tính rate mỗi channel và overall. Có cần email/phone để tính không?

### Bài 6 — Timestamp granularity

Mục tiêu là báo cáo theo cohort tuần. Trường timestamp chính xác đến millisecond nên được xử lý thế nào? Khi nào vẫn cần timestamp chính xác?

### Bài 7 — Geographic minimization

Câu hỏi chỉ so sánh activation theo channel, không có giả thuyết địa lý. Có cần GPS, địa chỉ hay city không? Nếu sau này cần so sánh vùng, chọn mức dữ liệu nào trước?

### Bài 8 — Direct identifiers và quasi-identifiers

Phân loại name, email, birth date, small postal code, rare job title và exact event time. Vì sao một tổ hợp không có tên vẫn có thể nhận diện?

### Bài 9 — Pseudonymization

Một analyst dùng SHA-256(email) làm account key. Nêu rủi ro và đề xuất cách xử lý phù hợp hơn.

### Bài 10 — Tokenization

Khi cần nối eligibility với activation events, token cần có đặc tính gì? Mapping table nên được đặt ở đâu và ai được truy cập?

### Bài 11 — Aggregation và small cells

Một channel có 7 eligible và 5 activated. Theo ngưỡng minh họa 20 của bài, nên hiển thị trực tiếp không? Cần kiểm thêm điều gì?

### Bài 12 — Complementary suppression

Một bảng chỉ ẩn channel hiếm nhưng vẫn công bố total và các channel còn lại. Vì sao người xem có thể suy ra ô bị ẩn? Nêu một biện pháp.

### Bài 13 — Differencing attack

Một report công bố tổng của 20 accounts; report khác công bố cùng nhóm nhưng loại một account đã biết. Điều gì có thể bị suy ra? Cách hạn chế?

### Bài 14 — Data minimization và fairness

Một analyst bỏ sensitive attributes để “giảm dữ liệu”, nhưng nhóm muốn kiểm tra mô hình có đối xử khác nhau giữa các nhóm hay không. Cần xử lý thế nào?

### Bài 15 — Confounders

Khi ước lượng tác động campaign, channel và cohort là covariates cần thiết theo thiết kế. Có nên loại chúng chỉ để giảm số cột không? Vì sao?

### Bài 16 — Forecasting

Dự báo bookings theo tuần. Nêu một tập trường aggregate tối thiểu có thể đủ dùng và hai loại dữ liệu cá nhân thường không cần.

### Bài 17 — Text analytics

Mục tiêu là đếm số chủ đề trong support tickets. Có nên đưa toàn bộ conversation archive chứa tên, phone và địa chỉ vào notebook analyst? Đề xuất pipeline tối thiểu hóa.

### Bài 18 — Retention

Cần tính retention theo cohort trong 90 ngày. Vì sao có thể cần pseudonymous key ổn định trong thời gian nghiên cứu? Khi nào có thể bỏ key?

### Bài 19 — Access control

Ai trong các vai trò analyst, data engineer, product manager, executive cần raw identity mapping? Đề xuất quyền theo need-to-know.

### Bài 20 — Retention/deletion

Một CSV tokenized được tải xuống để phân tích một lần nhưng sau đó bị copy vào notebook output, local temp và shared folder. Cần xử lý và phòng tránh thế nào?

### Bài 21 — Purpose creep

Một extract activation D7 được đề xuất dùng tiếp để chấm điểm propensity cá nhân. Vì sao không thể tự động dùng tiếp? Cần review những gì?

### Bài 22 — SQL minimization

Giải thích vì sao SELECT * từ eligible_accounts JOIN product_events là không phù hợp. Nêu các trường/điều kiện cần thay thế.

### Bài 23 — Review record

Viết ngắn một data minimization decision record cho activation D7: purpose, unit, required fields, excluded fields, output, access và retention.

### Bài 24 — Khuyến nghị cho dashboard owner

Viết 6–8 câu đề xuất cách tạo dashboard activation theo tuần/kênh mà không xuất account-level personal data. Nêu small-cell review và giới hạn của aggregate.

### Gợi ý tự đối chiếu

1. **Bài 1:** Ví dụ: “Ước lượng tỷ lệ account đủ điều kiện hoàn tất activation trong 7 ngày theo acquisition channel ở các cohort tuần trong quý gần nhất để xác định kênh cần điều tra.” Nêu population, outcome, window, dimensions và decision; tránh mục đích chung chung như “hiểu hành vi”.
2. **Bài 2:** Cần account key/token trong bước dedupe/join; eligible timestamp; activation event timestamp hoặc derived flag; channel. Chỉ giữ exact timestamp trong trusted processing nếu cần kiểm D7. Loại name/email/phone/GPS/IP/chat khỏi extract cho câu hỏi này.
3. **Bài 3:** Unit là eligible account (hoặc account-cohort nếu định nghĩa cohort cho phép lặp); grain eligibility là một dòng mỗi unit. Event rows có thể nhiều trên một account, nên đếm events sẽ làm numerator/denominator sai.
4. **Bài 4:** \(47/100=\boxed{47\%}\). Output cần activated numerator và eligible denominator, kèm cohort/as-of/metric definition.
5. **Bài 5:** Organic \(25/50=\boxed{50\%}\); Paid \(22/50=\boxed{44\%}\); overall \(47/100=\boxed{47\%}\). Không cần email/phone; channel là dimension cần thiết.
6. **Bài 6:** Dùng timestamp chính xác trong restricted processing để so event với eligible_at + 7 days; sau đó chuyển thành activated_d7 flag và cohort_week trước khi export. Timestamp chính xác vẫn cần cho event ordering/latency hoặc cửa sổ chính xác, nếu mục đích được duyệt.
7. **Bài 7:** Không cần GPS/địa chỉ/city nếu câu hỏi không có mục tiêu địa lý. Nếu cần geography, bắt đầu bằng region rộng nhất đủ phân biệt; chỉ tăng chi tiết nếu có lý do phân tích cụ thể.
8. **Bài 8:** Name/email là direct identifiers; birth date, small postal code, rare job title, exact event time là quasi-identifiers hoặc có thể trở thành quasi-identifiers. Kết hợp ngày sinh + vùng nhỏ + nghề hiếm có thể chỉ tới một người ngay cả khi không có tên.
9. **Bài 9:** Email có thể đoán được; plain hash có thể bị dictionary attack. Dùng tokenization service hoặc keyed HMAC được phê duyệt, bảo vệ key/mapping riêng, giới hạn token theo purpose và không tuyên bố anonymous.
10. **Bài 10:** Token cần ổn định trong scope/thời gian join đã duyệt, không tiết lộ account ID, quản lý key và chống linkability ngoài mục đích. Mapping ở identity vault/restricted service; chỉ service/nhóm được ủy quyền truy cập.
11. **Bài 11:** Không hiển thị trực tiếp theo ngưỡng minh họa 20 vì denominator 7 nhỏ hơn ngưỡng. Cần xem numerator, rare attributes, các bảng đã công bố, drill-down, linkage và disclosure context; ngưỡng này chỉ là ví dụ policy.
12. **Bài 12:** Nếu biết total và mọi cell trừ một cell, có thể lấy hiệu để suy ra cell ẩn. Dùng complementary suppression, ẩn thêm một ô hoặc giới hạn các truy vấn/filter có thể kết hợp.
13. **Bài 13:** Hiệu giữa hai tổng có thể tiết lộ đóng góp của account bị loại. Hạn chế truy vấn gần giống nhau, theo dõi query history, suppression bổ sung và giới hạn access/export.
14. **Bài 14:** Không tự động xóa nếu fairness audit cần thuộc tính đó và việc sử dụng được phê duyệt. Tách mục tiêu audit, quyền truy cập, dữ liệu/outputs tổng hợp và retention; không nhất thiết đưa thuộc tính này vào feature dataset.
15. **Bài 15:** Không nên loại covariates cần cho thiết kế chỉ vì giảm số cột. Giữ biến cần để kiểm confounding/stratification; xác định pre-treatment status và không điều chỉnh máy móc mediator/collider.
16. **Bài 16:** Có thể dùng week, channel, eligible/booking counts, booking totals, calendar/holiday và các drivers đã biết tại forecast origin. Thường không cần name/email, phone, exact GPS hoặc từng user event nếu aggregate đủ dự báo.
17. **Bài 17:** Không. Xác định sample và text fields cần; xử lý/redact identifiers trong restricted environment; tạo topic/category counts; giới hạn access vào text gốc; review trích dẫn/output; xóa working copies theo retention.
18. **Bài 18:** Retention cần biết cùng một account có quay lại ở các kỳ sau, nên token ổn định trong cửa sổ 90 ngày có thể cần cho dedupe/linkage. Sau khi tạo cohort-level retention curve, có thể bỏ key khỏi output nếu không còn nhu cầu row-level.
19. **Bài 19:** Analyst thường chỉ cần tokenized rows/aggregates; data engineer có thể cần raw access theo nhiệm vụ vận hành được duyệt; product manager/executive thường chỉ cần aggregate/report. Mapping chỉ cấp cho identity service hoặc nhóm được ủy quyền rõ ràng.
20. **Bài 20:** Xác định mọi bản sao và recipients; xóa/expire theo policy, xử lý cache/notebook outputs/shared folder và backup theo quy trình; ghi deletion evidence. Phòng tránh bằng managed workspace, expiry, export controls và không lưu raw output trong notebook.
21. **Bài 21:** Propensity scoring là mục đích mới và có thể ảnh hưởng quyết định cá nhân. Cần review purpose/legal basis/policy, features và sensitivity, fairness, access, retention, model governance và approvals trước khi reuse.
22. **Bài 22:** SELECT * lấy cột không cần và cột mới có thể nhạy cảm, join event-level có thể fanout. Thay bằng allowlist: account token, eligible_at, channel và event name/time cần cho D7; filter population/time/event; aggregate về account/cohort; chỉ export aggregate.
23. **Bài 23:** Ví dụ: purpose activation D7 theo channel; unit eligible account; fields token, eligible_at, qualifying activation timestamp/flag, channel, cohort; excluded name/email/phone/address/GPS/chat/IP; output weekly channel counts/rates; access analyst restricted compute và dashboard readers; retention extract đến hết review rồi xóa, aggregate theo policy.
24. **Bài 24:** “Dashboard chỉ cần tỷ lệ activation D7 theo cohort tuần và channel. Pipeline dùng account token trong môi trường được kiểm soát để deduplicate và nối eligible với qualifying activation event. Timestamp chính xác chỉ dùng để kiểm cửa sổ 7 ngày, sau đó chuyển thành flag và aggregate. Output chỉ gồm cohort, channel, eligible count, activated count và rate; không xuất account token hay contact details. Trước khi hiển thị, kiểm cell size, rare channels, complementary suppression và khả năng differencing qua các bộ lọc. Nếu một channel quá nhỏ, gộp hoặc suppress theo policy và ghi rõ ảnh hưởng tới interpretation. Aggregate vẫn cần review vì có thể bị liên kết với nguồn khác; dashboard phải ghi metric definition, as-of và limitations.”

## 24. Kết luận

**Tối thiểu hóa dữ liệu cá nhân cần dùng cho mục tiêu phân tích** bắt đầu từ việc xác định đúng câu hỏi, population, unit of analysis và đầu ra cần thiết. Sau đó, đánh giá từng trường theo giá trị phân tích và rủi ro; giảm số trường, số bản ghi, độ chính xác, khả năng liên kết, phạm vi truy cập và thời gian lưu. Dùng token hoặc pseudonymous key chỉ khi cần nối dữ liệu; aggregate và suppress khi đầu ra không cần row-level records; đánh giá quasi-identifiers, small cells và repeated queries trước khi chia sẻ.

Trong ví dụ activation D7, bảng báo cáo chỉ cần cohort, channel, eligible count, activated count và rate. Account token có thể cần trong bước deduplicate/join nhưng được loại sau aggregation; name, email, phone, address, raw IP và free text không phục vụ câu hỏi này. Việc giảm dữ liệu phải giữ đủ covariates cần cho kiểm định hợp lệ, confounding và fairness audit theo mục đích được phê duyệt. Pseudonymization không đồng nghĩa anonymization, aggregation không loại bỏ mọi nguy cơ tái nhận diện, và một phê duyệt cũ không tự bao phủ mục đích mới.

Một quy trình có trách nhiệm ghi rõ **vì sao cần từng trường, ai truy cập, mức chi tiết nào được dùng, output nào được chia sẻ và khi nào dữ liệu được xóa hoặc đánh giá lại**. Kết hợp purpose limitation, access controls, retention, testing và privacy review giúp DATA_ANALYTICS tạo ra kết quả hữu ích mà không thu thập hoặc lưu giữ dữ liệu cá nhân vượt quá nhu cầu. Mục tiêu cuối cùng là đưa ra **khuyến nghị kinh doanh có căn cứ, đồng thời tôn trọng quyền riêng tư và giảm rủi ro cho người dùng**.
