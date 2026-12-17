# Chọn dự án thể hiện một quyết định nghiệp vụ và vai trò cá nhân

> **Nguyên tắc:** Một dự án portfolio tốt cho người xem thấy bạn đã giúp trả lời một câu hỏi kinh doanh cụ thể, tạo ra bằng chứng có thể kiểm tra và đóng góp phần việc nào. Tên công cụ, số lượng biểu đồ hoặc độ phức tạp của mô hình chỉ có ý nghĩa khi chúng phục vụ câu hỏi đó.

Bài học thuộc chương **Hồ sơ năng lực Data Analyst** của module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Portfolio là nơi trình bày cách bạn đi từ vấn đề đến quyết định, cách kiểm tra chất lượng bằng chứng và phần việc bạn trực tiếp chịu trách nhiệm.

**Phạm vi ví dụ:** Các dự án, tổ chức, số liệu và kết quả minh họa trong bài đều là giả định hoặc dữ liệu tổng hợp. Chúng không mô tả kết quả thực tế của Rental App hay bất kỳ doanh nghiệp nào. Không công khai dữ liệu nội bộ, thông tin khách hàng, thông tin đăng nhập hoặc tài liệu chưa được phép chia sẻ.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích portfolio Data Analyst cần chứng minh điều gì với người tuyển dụng hoặc người quản lý.
2. Chọn dự án bắt đầu từ một quyết định nghiệp vụ có người sử dụng kết quả.
3. Đánh giá các ý tưởng dự án theo độ rõ của quyết định, dữ liệu, chiều sâu phân tích, quyền sở hữu cá nhân và khả năng tái lập.
4. Thu hẹp phạm vi dự án thành câu hỏi, đối tượng, KPI, thời gian và hành động cụ thể.
5. Xác định phần việc cá nhân trong dự án solo hoặc dự án nhóm.
6. Phân biệt kết quả quan sát, ước lượng cơ hội và tác động đã được xác nhận.
7. Chọn bằng chứng và sản phẩm bàn giao phù hợp với câu hỏi.
8. Viết README và câu chuyện dự án ngắn, rõ, có thể kiểm chứng.
9. Bảo vệ phương pháp, giả định và giới hạn khi phỏng vấn.
10. Xây dựng portfolio trung thực, có trách nhiệm và dễ tái tạo.

## 2. Portfolio cần chứng minh điều gì?

Người xem portfolio thường muốn biết liệu bạn có thể thực hiện công việc phân tích trong bối cảnh thực tế hay không. Họ cần thấy nhiều hơn một dashboard đẹp hoặc một notebook chạy được.

Một dự án tốt cho thấy bạn có thể:

- **Hiểu vấn đề:** nhận ra quyết định nào đang bị thiếu thông tin.
- **Đặt câu hỏi:** chuyển yêu cầu chung thành câu hỏi đo lường được.
- **Làm việc với dữ liệu:** xác định nguồn, grain, định nghĩa, chất lượng và giới hạn.
- **Chọn phương pháp:** dùng SQL, Python hoặc R phù hợp với câu hỏi.
- **Lập luận:** giải thích kết quả bằng số liệu, so sánh và kiểm tra độ tin cậy.
- **Đề xuất hành động:** nêu lựa chọn, điều kiện, rủi ro và bước tiếp theo.
- **Nhận trách nhiệm:** chỉ rõ phần việc do chính bạn thực hiện.
- **Tái lập:** cung cấp code, hướng dẫn và metadata đủ để người khác kiểm tra.

Portfolio không cần chứng minh bạn biết mọi thư viện. Nó cần chứng minh bạn biết **khi nào dùng một phương pháp, vì sao dùng nó và kết quả có thể hỗ trợ quyết định đến đâu**.

## 3. Bắt đầu từ quyết định, không bắt đầu từ công cụ

Một ý tưởng như “làm dashboard doanh thu bằng Power BI” mới mô tả sản phẩm kỹ thuật. Nó chưa cho biết ai sẽ dùng dashboard, để quyết định điều gì hoặc điều gì sẽ thay đổi sau khi xem.

Hãy viết một câu quyết định theo cấu trúc:

> **[Người ra quyết định] cần chọn [hành động/lựa chọn] cho [đối tượng/phạm vi] trước [thời điểm], dựa trên [bằng chứng/KPI].**

Ví dụ:

- “Product Manager cần chọn bước trong funnel đặt dịch vụ để ưu tiên cải thiện ở sprint kế tiếp, dựa trên tỷ lệ chuyển đổi của các session đủ điều kiện.”
- “Marketing Lead cần phân bổ ngân sách giữa ba kênh trong tháng tới, dựa trên chi phí, chuyển đổi và giá trị khách hàng; đồng thời xem xét độ bất định của attribution.”
- “Operations Manager cần xác định mức công suất dự phòng cho tuần cao điểm, dựa trên dự báo booking và chi phí thiếu/thừa công suất.”

Sau câu quyết định, đặt câu hỏi phân tích:

- KPI chính là gì?
- Đơn vị phân tích là người dùng, session, đơn hàng hay ngày?
- Nhóm nào được đưa vào và nhóm nào bị loại?
- Thời gian quan sát và cửa sổ chuyển đổi là bao lâu?
- So sánh với baseline hoặc nhóm đối chứng nào?
- Kết quả nào có thể làm người ra quyết định chọn hành động khác?

Một dự án có thể tạo nhiều biểu đồ, nhưng nên có **một quyết định trung tâm**. Các phân tích phụ chỉ nên bổ sung bằng chứng cho quyết định đó.

## 4. Phân biệt dự án, công cụ và sản phẩm bàn giao

| Thành phần | Ví dụ | Nó chứng minh điều gì? |
|---|---|---|
| Dự án | Tìm nguyên nhân tỷ lệ hoàn tất checkout thấp trên mobile | Bạn xử lý một vấn đề nghiệp vụ |
| Công cụ | SQL, pandas, R, Power BI | Bạn có kỹ năng kỹ thuật để thực hiện |
| Phân tích | Funnel, segmentation, cohort, kiểm định | Bạn biết chọn và áp dụng phương pháp |
| Sản phẩm bàn giao | Memo, dashboard, notebook, data model | Người khác có thể sử dụng hoặc kiểm tra kết quả |
| Quyết định | Ưu tiên điều tra lỗi checkout mobile | Bằng chứng dẫn tới hành động cụ thể |

Đừng đặt tên dự án chỉ bằng công nghệ như “Dự án Python nâng cao”. Hãy đặt tên theo câu hỏi hoặc quyết định, ví dụ “Ưu tiên điều tra điểm rơi trong funnel đặt dịch vụ trên mobile”.

## 5. Chọn ý tưởng có dữ liệu và phạm vi khả thi

Một dự án đáng chọn cần có đủ dữ liệu để trả lời câu hỏi trong thời gian bạn có. Ý tưởng hấp dẫn nhưng không có dữ liệu, không có định nghĩa metric hoặc không thể xác minh kết quả sẽ khó trở thành một case study thuyết phục.

Có thể tìm ý tưởng từ các nhóm bài toán sau:

| Nhóm bài toán | Câu hỏi quyết định | Phân tích có thể dùng |
|---|---|---|
| Funnel và conversion | Bước nào cần ưu tiên cải thiện? | Funnel, segmentation, cohort |
| Activation và engagement | Hành vi đầu tiên nào liên hệ với việc tiếp tục sử dụng? | Cohort, descriptive analysis, regression |
| Retention và churn | Nhóm khách hàng nào cần được nghiên cứu hoặc hỗ trợ? | Retention, survival analysis, classification |
| A/B testing | Có nên triển khai thay đổi cho toàn bộ người dùng? | Experiment design, hypothesis testing |
| Revenue và customer value | Nhóm nào đóng góp giá trị và cần phục vụ ra sao? | RFM, cohort, revenue decomposition |
| Marketing channel | Kênh nào cần đánh giá lại ngân sách? | CAC, conversion, attribution, incrementality |
| Forecasting | Cần chuẩn bị nguồn lực ở mức nào? | Time series, backtesting, scenarios |
| Data quality | Nguồn dữ liệu nào cần sửa trước khi tin KPI? | Reconciliation, profiling, anomaly detection |
| Operations | Nút thắt vận hành nào cần xử lý trước? | SLA, throughput, queue, segmentation |

Chọn bài toán mà bạn có thể giải thích bối cảnh, định nghĩa metric và lý do hành động. Một phân tích mô tả được thực hiện tốt có thể thuyết phục hơn một mô hình phức tạp nhưng không gắn với quyết định.

## 6. Chấm điểm và xếp hạng các dự án ứng viên

Khi có nhiều ý tưởng, dùng một rubric nhất quán để tránh chọn theo cảm hứng. Chấm từng tiêu chí từ 1 đến 5:

- 1: yếu hoặc chưa có bằng chứng;
- 2: còn nhiều thiếu hụt;
- 3: khả thi nhưng có giới hạn;
- 4: tốt và có bằng chứng;
- 5: rất rõ, khả thi và có thể kiểm tra.

| Tiêu chí | Trọng số | Câu hỏi để chấm |
|---|---:|---|
| Độ rõ của quyết định | 25% | Có người dùng kết quả và hành động cụ thể không? |
| Khả năng tiếp cận dữ liệu | 20% | Có nguồn dữ liệu hợp lệ, đủ chất lượng và đủ phạm vi không? |
| Chiều sâu phân tích | 20% | Có thể thể hiện quy trình từ định nghĩa đến kiểm chứng không? |
| Quyền sở hữu cá nhân | 15% | Bạn có phần việc rõ và có thể giải thích trực tiếp không? |
| Khả năng tái lập | 10% | Có thể lưu code, metadata và hướng dẫn chạy lại không? |
| Sử dụng dữ liệu có trách nhiệm | 10% | Có quyền sử dụng, bảo vệ riêng tư và công bố an toàn không? |

Điểm tổng có thể tính:

\[
\text{Score}=\sum_i \text{Weight}_i
\times \frac{\text{Rating}_i}{5}
\]

Ví dụ minh họa:

| Dự án ứng viên | Quyết định 25 | Dữ liệu 20 | Phân tích 20 | Vai trò 15 | Tái lập 10 | Trách nhiệm 10 | Điểm /100 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Funnel checkout | 5 | 4 | 4 | 5 | 5 | 5 | 92 |
| Dự báo churn | 3 | 3 | 5 | 3 | 3 | 3 | 68 |
| Dashboard KPI tổng quát | 2 | 5 | 2 | 4 | 5 | 5 | 70 |

Điểm chỉ là công cụ so sánh. Trong ví dụ, funnel checkout có điểm cao vì quyết định rõ, dữ liệu giả định có thể tạo hoặc tiếp cận hợp lệ và phần việc cá nhân có thể mô tả cụ thể.

**Điều kiện loại trừ:** Không chọn dự án chỉ vì điểm cao nếu bạn không có quyền dùng dữ liệu, không thể giải thích nguồn gốc kết quả, không biết phần việc của mình hoặc phải tiết lộ thông tin nhạy cảm để trình bày. Các điều kiện này quan trọng hơn điểm tổng.

## 7. Thu hẹp phạm vi để hoàn thành được

Một portfolio có phạm vi quá rộng thường kết thúc bằng nhiều biểu đồ rời rạc và một kết luận chung chung. Hãy khóa phạm vi trước khi phân tích.

| Thành phần | Cần xác định | Ví dụ |
|---|---|---|
| Người dùng kết quả | Ai cần quyết định? | Product Manager |
| Quyết định | Họ sẽ chọn điều gì? | Ưu tiên điều tra checkout mobile |
| Đối tượng | Ai được đưa vào phân tích? | Session có service detail view hợp lệ |
| Grain | Một dòng đại diện cho gì? | Một session |
| KPI chính | Thành công được đo thế nào? | Checkout-to-confirmation conversion |
| Guardrail | Điều gì không được xấu đi? | Duplicate events, payment errors, cancellation |
| Thời gian | Cửa sổ nào được quan sát? | Bốn tuần đã hoàn tất |
| Phân khúc | So sánh nhóm nào? | Mobile và desktop |
| Hành động | Kết quả có thể dẫn tới bước nào? | Kiểm tra tracking và lỗi thanh toán |

Không cần giải quyết mọi câu hỏi trong một lần. Có thể ghi các câu hỏi ngoài phạm vi thành “next steps” để người xem thấy bạn biết giới hạn.

## 8. Tình huống minh họa: chọn dự án phân tích funnel checkout

Giả sử bạn có dữ liệu sự kiện tổng hợp của một ứng dụng đặt dịch vụ. Product Manager muốn biết có nên ưu tiên điều tra checkout trên mobile hay không.

**Quyết định cần hỗ trợ:** Có nên ưu tiên điều tra trải nghiệm checkout mobile trong sprint tới?

**Định nghĩa cho ví dụ:**
- Đơn vị phân tích là session.
- Mỗi session chỉ được tính một lần ở mỗi bước.
- Chỉ lấy session có service detail view hợp lệ.
- Các sự kiện phải theo đúng thứ tự thời gian.
- Mỗi session có một loại thiết bị trong cửa sổ phân tích.
- Hai bảng kết quả dưới đây dùng cùng một tập session và cùng cửa sổ thời gian.
- Tất cả số liệu là dữ liệu tổng hợp để học tập.

### 8.1. Funnel tổng thể

| Bước | Session đạt bước | Tỷ lệ so với bước trước |
|---|---:|---:|
| Service detail view | 10.000 | 100% |
| Checkout start | 6.000 | 60,0% |
| Booking confirmed | 3.576 | 59,6% |

Tỷ lệ từ detail đến confirmation là \(3.576 / 10.000 = 35,76\%\). Tỷ lệ checkout-to-confirmation là \(3.576 / 6.000 = 59,6\%\). Các mẫu số được ghi rõ để người xem không nhầm tỷ lệ giữa các bước.

### 8.2. Phân khúc checkout theo thiết bị

| Thiết bị | Checkout session | Booking confirmed | Checkout-to-confirmation |
|---|---:|---:|---:|
| Mobile | 3.600 | 1.872 | 52,0% |
| Desktop | 2.400 | 1.704 | 71,0% |
| Tổng | 6.000 | 3.576 | 59,6% |

Các số theo thiết bị cộng khớp với funnel tổng. Chênh lệch quan sát giữa mobile và desktop là 19 điểm phần trăm. Đây là tín hiệu để ưu tiên điều tra, chưa chứng minh thiết bị là nguyên nhân. Có thể còn khác biệt về nguồn traffic, loại khách hàng, trình duyệt, phương thức thanh toán, khu vực hoặc chất lượng tracking.

### 8.3. Quyết định và bước tiếp theo

Một khuyến nghị phù hợp với bằng chứng minh họa:

> Ưu tiên kiểm tra checkout trên mobile trong sprint tới. Trước khi thay đổi giao diện, đối chiếu tracking giữa hai thiết bị, kiểm tra mã lỗi thanh toán, trình duyệt và phương thức thanh toán. Nếu chênh lệch vẫn tồn tại sau khi xác nhận chất lượng đo lường, đề xuất một thử nghiệm có phân nhóm ngẫu nhiên để đánh giá thay đổi checkout. Theo dõi conversion cùng guardrail như lỗi thanh toán, hủy booking và thời gian hoàn tất. Chỉ kết luận tác động của thay đổi sau khi thử nghiệm có thiết kế và phân tích phù hợp.

Dự án này thể hiện được câu hỏi kinh doanh, grain và định nghĩa funnel, phân tích theo phân khúc, phát hiện có thể kiểm tra, giới hạn suy luận quan sát, khuyến nghị và bước xác minh tiếp theo.

## 9. Chọn bằng chứng kỹ thuật phù hợp với câu hỏi

Không cần đưa mọi truy vấn và mọi biểu đồ vào trang đầu. Chọn một số bằng chứng đại diện cho cách bạn làm việc.

Với dự án funnel, bộ bằng chứng có thể gồm:

1. **Data dictionary:** định nghĩa event, session, thiết bị và timestamp.
2. **SQL extraction:** cách tạo bảng session-level và kiểm tra thứ tự sự kiện.
3. **Data quality checks:** duplicate, null, event coverage và event ordering.
4. **Funnel table:** số lượng và tỷ lệ qua từng bước.
5. **Segment comparison:** mobile/desktop, có nêu cỡ mẫu.
6. **Visualization:** biểu đồ funnel và biểu đồ chênh lệch theo thiết bị.
7. **Decision memo:** phát hiện, giới hạn, khuyến nghị và owner.
8. **Reproducibility:** hướng dẫn chạy lại và phiên bản dữ liệu/code.

Một truy vấn minh họa cho việc tổng hợp sự kiện theo session:

```sql
WITH session_steps AS (
    SELECT
        session_id,
        MIN(event_ts) FILTER (
            WHERE event_name = 'service_detail_view'
        ) AS detail_at,
        MIN(event_ts) FILTER (
            WHERE event_name = 'checkout_start'
        ) AS checkout_at,
        MIN(event_ts) FILTER (
            WHERE event_name = 'booking_confirmed'
        ) AS confirmed_at
    FROM product_events
    WHERE event_ts >= :start_ts
      AND event_ts < :end_ts
    GROUP BY session_id
),
valid_sessions AS (
    SELECT
        session_id,
        detail_at,
        checkout_at,
        confirmed_at,
        checkout_at >= detail_at AS reached_checkout,
        confirmed_at >= checkout_at AS reached_confirmation
    FROM session_steps
    WHERE detail_at IS NOT NULL
)
SELECT
    COUNT(*) AS detail_sessions,
    COUNT(*) FILTER (
        WHERE reached_checkout
    ) AS checkout_sessions,
    COUNT(*) FILTER (
        WHERE reached_checkout AND reached_confirmation
    ) AS confirmed_sessions
FROM valid_sessions;
```

Đây là truy vấn khung để minh họa grain và thứ tự bước. Trong hệ thống thật, cần xử lý trường hợp timestamp null trước khi so sánh, quy tắc session timeout, nhiều lần thử checkout, nhiều booking trong một session, bot/internal traffic và session đổi thiết bị. Nếu cần phân tích theo device, nối với dimension session có một device đã được định nghĩa nhất quán; không lấy tùy tiện một giá trị thiết bị từ các event có thể mâu thuẫn.

Không đưa dữ liệu cá nhân hoặc bảng dữ liệu thô nhạy cảm vào repository công khai. Có thể cung cấp schema, dữ liệu giả lập hoặc kết quả tổng hợp đã được phép chia sẻ.

## 10. Trình bày rõ vai trò cá nhân

Trong dự án nhóm, câu “chúng tôi phân tích funnel” không cho người xem biết bạn thực hiện phần nào. Hãy phân biệt đóng góp cá nhân, công việc chung và quyết định của người khác.

| Hạng mục | Phần việc cá nhân | Phần việc phối hợp |
|---|---|---|
| Câu hỏi | Chuyển yêu cầu thành câu hỏi funnel và KPI | Product xác nhận quyết định cần hỗ trợ |
| Dữ liệu | Viết SQL tạo session-level table, kiểm tra duplicate | Data Engineering giải thích event pipeline |
| Phân tích | Tính conversion và so sánh thiết bị | Product/Design cung cấp bối cảnh |
| Truyền đạt | Viết memo, tạo chart và nêu giới hạn | Product Manager chọn ưu tiên sprint |
| Theo dõi | Đề xuất metric và guardrail sau thay đổi | Nhóm sản phẩm triển khai/đánh giá thử nghiệm |

Dùng động từ cụ thể:
- “Tôi định nghĩa mẫu số và viết truy vấn…”
- “Tôi kiểm tra event ordering và loại session không hợp lệ…”
- “Tôi tính tỷ lệ theo thiết bị và kiểm tra độ nhạy…”
- “Tôi viết memo đề xuất điều tra…”
- “Nhóm Product quyết định…”
- “Nhóm Engineering triển khai…”

Nếu bạn chỉ phụ trách dashboard, hãy nói rõ. Nếu người khác thiết kế experiment hoặc triển khai thay đổi, không nhận phần đó là thành tích cá nhân.

## 11. Phân biệt kết quả, cơ hội và tác động đã xác nhận

Một portfolio đáng tin cậy cần dùng ngôn ngữ đúng với mức bằng chứng.

| Loại phát biểu | Ví dụ | Điều kiện |
|---|---|---|
| Kết quả quan sát | Mobile có conversion thấp hơn desktop 19 điểm phần trăm trong mẫu minh họa | Có định nghĩa, cỡ mẫu và điều kiện lọc |
| Cơ hội ước tính | Nếu conversion tăng, số booking có thể tăng trong một kịch bản | Nêu giả định và không gọi là kết quả thực tế |
| Tác động được xác nhận | Thay đổi làm conversion tăng theo kết quả thử nghiệm | Có thiết kế, kiểm tra và phân tích nhân quả phù hợp |
| Đề xuất | Nên kiểm tra lỗi thanh toán mobile trước khi thay giao diện | Là khuyến nghị có điều kiện, chưa phải tác động đã xảy ra |

Không viết “tôi tăng conversion 19%” nếu bạn chỉ quan sát chênh lệch giữa hai nhóm thiết bị. Chênh lệch quan sát không chứng minh nguyên nhân và 19 điểm phần trăm cũng không đồng nghĩa tăng tương đối 19%.

Nếu dự án chưa được triển khai, hãy nói “đề xuất”, “ước tính” hoặc “phát hiện từ dữ liệu lịch sử”. Nếu có thử nghiệm, báo rõ nhóm, thời gian, KPI, guardrail, phương pháp và mức bất định. Nếu không có số liệu tác động, không cần tạo một con số ROI để làm dự án trông ấn tượng hơn.

## 12. Sắp xếp sản phẩm bàn giao

Một case study có thể có nhiều file, nhưng nên có cấu trúc dễ tìm và không bắt người xem chạy code mới hiểu được kết quả.

Cấu trúc gợi ý:

```text
portfolio/
└── checkout-funnel-mobile/
    ├── README.md
    ├── docs/
    │   ├── decision-brief.md
    │   ├── metric-definitions.md
    │   ├── data-dictionary.md
    │   └── limitations.md
    ├── sql/
    │   ├── 01_session_events.sql
    │   └── 02_funnel_summary.sql
    ├── notebooks/
    │   └── 01_funnel_analysis.ipynb
    ├── outputs/
    │   ├── funnel_summary.csv
    │   └── device_comparison.csv
    └── visuals/
        ├── funnel.png
        └── device_conversion.png
```

Tên thư mục chỉ là ví dụ. Không đưa file CSV chứa dữ liệu cá nhân, credentials, token, connection string hoặc dữ liệu nội bộ chưa được phép công bố vào repository.

### 12.1. Thành phần nên có trong README

README là trang đầu tiên người xem đọc. Nên có:

1. Tên dự án và một câu mô tả quyết định.
2. Bối cảnh và người dùng kết quả.
3. Câu hỏi phân tích và KPI chính.
4. Nguồn dữ liệu, quyền sử dụng và thời gian quan sát.
5. Grain, định nghĩa metric và các điều kiện lọc.
6. Công cụ và phương pháp.
7. Kết quả quan trọng với bảng/biểu đồ dễ đọc.
8. Khuyến nghị và giới hạn.
9. Phần việc cá nhân và phần việc phối hợp.
10. Hướng dẫn tái tạo kết quả.

### 12.2. Mẫu README rút gọn

Có thể dùng mẫu sau rồi thay bằng thông tin thật của dự án:

```markdown
# Checkout funnel: ưu tiên điều tra trải nghiệm mobile

## Quyết định cần hỗ trợ
Product team cần chọn điểm nghẽn checkout cần điều tra trước sprint tiếp theo.

## Câu hỏi phân tích
Tỷ lệ từ checkout start đến booking confirmed khác nhau thế nào giữa mobile và desktop?

## Dữ liệu và phạm vi
- Nguồn: dữ liệu tổng hợp / nguồn công khai có giấy phép.
- Grain: một session.
- Thời gian: [ngày bắt đầu] đến [ngày kết thúc].
- Quy tắc: mỗi session tính một lần ở mỗi bước; event phải đúng thứ tự.

## Phương pháp
- SQL để tổng hợp event về session.
- Kiểm tra duplicate, missing event và thứ tự timestamp.
- Tính funnel và phân khúc theo device.
- Đánh giá giới hạn của so sánh quan sát.

## Kết quả
[Đưa bảng, biểu đồ và số liệu đã xác minh.]

## Khuyến nghị
[Nêu hành động, bằng chứng, điều kiện và guardrail.]

## Vai trò cá nhân
[Nêu rõ phần việc tự thực hiện và phần phối hợp.]

## Giới hạn
[Nêu nguồn dữ liệu, bias, cỡ mẫu, tracking và điều chưa thể kết luận.]

## Tái tạo
[Nêu môi trường, lệnh chạy, thứ tự SQL/notebook và phiên bản dữ liệu.]
```

Không giữ các số liệu ví dụ trong README như thể chúng là kết quả dự án thật. Chỉ điền kết quả sau khi chạy và kiểm tra trên nguồn dữ liệu được phép sử dụng.

## 13. Viết câu chuyện dự án trong portfolio

Một case study nên giúp người xem hiểu kết quả trong vài phút, sau đó có thể đi sâu vào code nếu muốn.

Cấu trúc kể chuyện:

1. **Bối cảnh:** vấn đề nghiệp vụ và người cần quyết định.
2. **Câu hỏi:** quyết định được chuyển thành KPI và phạm vi nào?
3. **Dữ liệu:** nguồn, grain, thời gian, chất lượng và quyền sử dụng.
4. **Phương pháp:** vì sao chọn SQL, Python/R, funnel, experiment hoặc model?
5. **Bằng chứng:** kết quả nào trả lời câu hỏi?
6. **Khuyến nghị:** hành động nào phù hợp với bằng chứng?
7. **Giới hạn:** điều gì chưa thể kết luận?
8. **Vai trò:** bạn trực tiếp làm gì?
9. **Bước tiếp theo:** cần xác minh hoặc theo dõi điều gì?

Trang đầu nên cho người xem thấy quyết định và kết quả trước, rồi mới dẫn tới chi tiết kỹ thuật. Đặt một biểu đồ chính để giải thích phát hiện; các biểu đồ phụ phải bổ sung một câu hỏi cụ thể.

## 14. Chuẩn bị bảo vệ dự án khi phỏng vấn

Bạn cần giải thích được lựa chọn và giới hạn, không chỉ trình diễn notebook.

Các câu hỏi nên luyện:

- Ai cần kết quả và quyết định nào được hỗ trợ?
- Vì sao chọn KPI này? Mẫu số là gì?
- Grain của bảng phân tích là gì?
- Làm sao xử lý event duplicate hoặc đến trễ?
- Có nguy cơ selection bias hoặc survivorship bias không?
- Vì sao chọn funnel thay vì mô hình dự báo?
- Bạn đã so sánh với baseline nào?
- Kết quả có khác nhau giữa các phân khúc không?
- Điều gì có thể giải thích chênh lệch quan sát?
- Vì sao khuyến nghị phù hợp với bằng chứng?
- Phần nào bạn trực tiếp thực hiện?
- Nếu có thêm một tuần, bạn sẽ kiểm tra điều gì?
- Dữ liệu có thể được công bố hợp lệ không?
- Người khác có thể tái tạo kết quả như thế nào?

Một câu trả lời tốt có thể thừa nhận giới hạn: “Đây là so sánh quan sát. Tôi dùng nó để ưu tiên điều tra và thiết kế thử nghiệm; tôi chưa kết luận thiết bị gây ra chênh lệch.”

## 15. Những lỗi làm portfolio mất độ tin cậy

1. **Không có quyết định:** dự án chỉ liệt kê biểu đồ và mô hình.
2. **Phạm vi quá rộng:** nhiều câu hỏi nhưng không câu nào được trả lời đủ sâu.
3. **Chọn công cụ trước:** dùng mô hình phức tạp mà không có lý do nghiệp vụ.
4. **Metric không rõ:** thiếu grain, mẫu số, cửa sổ thời gian hoặc điều kiện lọc.
5. **Chỉ trình bày kết quả thuận lợi:** bỏ qua missing data, bias hoặc kết quả không như kỳ vọng.
6. **Không có baseline:** không biết phương pháp có cải thiện so với cách đơn giản.
7. **Nhầm tương quan với nhân quả:** tuyên bố thay đổi gây ra kết quả từ dữ liệu quan sát.
8. **Phóng đại thành tích:** nhận công việc của nhóm hoặc tuyên bố tác động chưa đo.
9. **Không nêu vai trò:** dùng “chúng tôi” cho mọi phần việc.
10. **Không có hướng dẫn chạy lại:** người xem không thể xác minh kết quả.
11. **Công bố dữ liệu nhạy cảm:** để lộ thông tin khách hàng, nội bộ hoặc bí mật truy cập.
12. **Dashboard quá nhiều chỉ số:** không dẫn tới câu trả lời hay hành động.
13. **Chỉ có notebook:** không có tóm tắt cho người ra quyết định.
14. **Không ghi giới hạn:** tạo cảm giác kết quả chắc chắn hơn bằng chứng.

## 16. Bài tập thực hành

Dùng ba ý tưởng dự án giả định dưới đây. Các mô tả không phải dự án hoặc số liệu thực tế.

- **A — Funnel checkout:** có event giả lập theo session, câu hỏi là bước nào cần ưu tiên điều tra; bạn tự làm phần SQL, kiểm tra dữ liệu và memo.
- **B — Churn prediction:** có dữ liệu công khai hoặc tổng hợp, có thể thử nhiều mô hình phân loại; chưa xác định ai dùng điểm churn hoặc hành động nào sẽ được thực hiện.
- **C — Dashboard KPI:** có dữ liệu bán hàng được phép sử dụng, có thể xây dashboard theo tháng; yêu cầu ban đầu chưa xác định người dùng, câu hỏi hoặc quyết định cụ thể.

**Bài 1 — Viết quyết định.** Viết lại ý tưởng A theo cấu trúc người ra quyết định, hành động, phạm vi và bằng chứng.

**Bài 2 — Chấm rubric.** Dùng sáu tiêu chí ở mục 6 để giải thích vì sao A có thể được ưu tiên hơn B hoặc C. Nêu điều kiện nào có thể khiến lựa chọn thay đổi.

**Bài 3 — Xác định grain.** Chọn grain phù hợp cho funnel checkout và giải thích vì sao không nên đếm event row như số người dùng.

**Bài 4 — Định nghĩa KPI.** Viết định nghĩa cho checkout-to-confirmation conversion gồm tử số, mẫu số, cửa sổ thời gian và điều kiện event order.

**Bài 5 — Giới hạn suy luận.** Nếu mobile conversion thấp hơn desktop, hãy nêu ít nhất ba yếu tố khác ngoài thiết bị có thể giải thích chênh lệch.

**Bài 6 — Vai trò cá nhân.** Viết ba câu bắt đầu bằng “Tôi đã…” mô tả phần việc bạn trực tiếp chịu trách nhiệm trong A.

**Bài 7 — Vai trò nhóm.** Viết hai câu phân biệt đóng góp của Data Engineering, Product Manager và cá nhân phân tích.

**Bài 8 — Bằng chứng.** Chọn năm sản phẩm bàn giao giúp người xem kiểm tra dự án A.

**Bài 9 — Tác động.** Viết lại câu “Tôi tăng conversion mobile 19 điểm phần trăm” khi bạn mới chỉ quan sát chênh lệch giữa hai thiết bị.

**Bài 10 — Quyền sử dụng dữ liệu.** Bạn có dữ liệu nội bộ chứa customer ID và lịch sử giao dịch. Cần làm gì trước khi công khai portfolio?

**Bài 11 — Tái lập.** Liệt kê thông tin cần có để người khác chạy lại phân tích.

**Bài 12 — Trình bày.** Tạo dàn ý 5 phút gồm bối cảnh, quyết định, dữ liệu, phương pháp, bằng chứng, khuyến nghị, giới hạn và vai trò cá nhân.

## 17. Đáp án tham khảo và checklist cuối

### 17.1. Đáp án tham khảo

1. “Product Manager cần chọn điểm nghẽn checkout cần ưu tiên điều tra trong sprint kế tiếp, dựa trên tỷ lệ từ checkout start đến booking confirmed của các session hợp lệ, phân tích theo thiết bị.”
2. A có quyết định cụ thể, dữ liệu phù hợp với câu hỏi, có quy trình SQL/validation, phần việc cá nhân rõ và có thể tái lập. B có chiều sâu mô hình nhưng thiếu người dùng và hành động; C có dữ liệu nhưng câu hỏi quyết định chưa rõ. Nếu A không có dữ liệu hợp lệ hoặc không được phép công bố, phải đổi nguồn hoặc chọn dự án khác.
3. Một session đủ điều kiện là một đơn vị; event row là từng sự kiện nên một session có thể phát nhiều event ở nhiều bước. Đếm event row sẽ phóng đại số đối tượng.
4. Tử số: số session đủ điều kiện có checkout start và booking confirmed theo đúng thứ tự trong cửa sổ quy định. Mẫu số: số session đủ điều kiện có checkout start. Phải chốt cửa sổ chuyển đổi, timezone, sessionization và cách xử lý nhiều lần thử.
5. Nguồn traffic, khách mới/cũ, trình duyệt, phương thức thanh toán, vùng địa lý, campaign, tốc độ mạng hoặc sai khác tracking.
6. Ví dụ: “Tôi xác định grain session và định nghĩa KPI. Tôi viết SQL tổng hợp event và kiểm tra duplicate/thứ tự timestamp. Tôi phân tích funnel theo thiết bị và viết memo đề xuất bước xác minh.”
7. Data Engineering giải thích hoặc hỗ trợ chất lượng pipeline; Product Manager xác định quyết định và chọn ưu tiên; cá nhân phân tích định nghĩa metric, truy vấn, kiểm tra và diễn giải bằng chứng nếu đó là phần việc thực tế của mình.
8. Metric definition/data dictionary; SQL session-level; data quality checks; funnel summary; memo hoặc chart có giới hạn và khuyến nghị. Có thể thêm notebook và hướng dẫn tái lập.
9. “Trong tập session được quan sát, tỷ lệ checkout-to-confirmation trên mobile thấp hơn desktop 19 điểm phần trăm. Đây là chênh lệch quan sát, chưa chứng minh thiết bị gây ra khác biệt.”
10. Kiểm tra quyền sử dụng và chính sách công bố; xin phê duyệt phù hợp; không đưa dữ liệu thô hoặc định danh vào repo; dùng dữ liệu tổng hợp/đã được phép chia sẻ và kiểm tra nguy cơ tái nhận diện.
11. Nguồn và quyền dữ liệu, schema/grain, định nghĩa metric, khoảng thời gian, điều kiện lọc, phiên bản code/dependency, seed nếu dữ liệu tổng hợp, thứ tự chạy, cách tạo output và giới hạn.
12. Một dàn ý tốt dành phần đầu cho quyết định và bối cảnh; phần giữa giải thích dữ liệu, phương pháp và bằng chứng; phần cuối nêu khuyến nghị, giới hạn, vai trò cá nhân và bước tiếp theo.

### 17.2. Checklist trước khi đưa dự án vào portfolio

- [ ] Tên dự án nói lên câu hỏi hoặc quyết định.
- [ ] Người dùng kết quả và hành động được xác định.
- [ ] Phạm vi, grain, KPI và cửa sổ thời gian được định nghĩa.
- [ ] Nguồn dữ liệu và quyền sử dụng được ghi rõ.
- [ ] Data quality checks và giả định quan trọng được trình bày.
- [ ] Phương pháp phù hợp với câu hỏi và có baseline khi cần.
- [ ] Kết quả có số liệu, đơn vị, mẫu số và phân khúc phù hợp.
- [ ] Khuyến nghị phản ánh đúng mức bằng chứng.
- [ ] Tương quan không bị trình bày thành nhân quả.
- [ ] Vai trò cá nhân và phần phối hợp được phân biệt.
- [ ] Không phóng đại impact hoặc nhận công việc của người khác.
- [ ] Dữ liệu nhạy cảm, credentials và tài liệu nội bộ được bảo vệ.
- [ ] README giúp người xem hiểu dự án trong vài phút.
- [ ] Code, metadata và hướng dẫn đủ để tái tạo.
- [ ] Giới hạn và bước tiếp theo được nêu rõ.

### 17.3. Ghi nhớ

- Chọn dự án theo **quyết định cần hỗ trợ**, không theo công cụ muốn trình diễn.
- Một case study có phạm vi rõ, bằng chứng tốt và vai trò cá nhân cụ thể có giá trị hơn nhiều dự án rời rạc.
- Chấm điểm ý tưởng giúp so sánh, nhưng quyền dữ liệu, khả năng giải thích và trách nhiệm công bố là điều kiện bắt buộc.
- Nêu rõ grain, metric, mẫu số, thời gian và chất lượng dữ liệu.
- Phân biệt kết quả quan sát, cơ hội ước tính và tác động được xác nhận.
- Ghi đúng phần việc của mình; không nhận thành tích của cả nhóm.
- Portfolio phải giúp người xem hiểu quyết định, kiểm tra bằng chứng và tái tạo phân tích.

